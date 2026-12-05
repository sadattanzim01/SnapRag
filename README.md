# SnapRAG

Chat with your documents. Upload PDFs and images, ask questions, and get answers with the exact sources they came from. Ask for a new document (a summary, a study guide, a comparison) and it opens as a PDF next to the chat.

**Live demo:** https://snap-rag.vercel.app

The backend runs on Render's free tier and sleeps when idle, so the first request after a quiet period can take about 50 seconds.

<img width="1502" height="721" alt="Screenshot 2026-12-04 at 8 26 42 PM" src="https://github.com/user-attachments/assets/041338a4-c94d-44c7-b88c-db4178cd72bb">


---

## What It Does

1. You upload PDFs or images
2. Text is pulled out of each file (images are read by Claude vision)
3. The text is split into chunks and turned into embeddings
4. When you ask a question, the most relevant chunks are found by similarity search
5. Claude answers using only those chunks and cites them as `[Source 1]`, `[Source 2]`
6. If you ask for a new document, Claude writes it and it opens as a PDF on the right

Claude is told to use only the document excerpts. If the answer isn't in your files, it says so instead of guessing.

<img width="2988" height="1440" alt="image" src="https://github.com/user-attachments/assets/a2888bc2-bd34-412c-a122-1ec16cf66a17">

---

## Features

- **PDF and image upload** with drag and drop, multiple files at once
- **Image understanding with Claude vision**: posters, screenshots and photos are transcribed and described, with Tesseract OCR as a fallback if the call fails
- **Scanned PDFs**: pages with no text layer are read with OCR automatically
- **Sources on every answer**, with the file name, a preview, and a similarity score. Weak matches are hidden
- **Choose which documents to chat with** using the checkboxes in the sidebar
- **Conversation memory**: the last 6 messages are sent along, so follow-ups like "make it shorter" work
- **Document generation**: ask for a summary, report or study guide and it opens as a downloadable PDF
- **Original file viewer**: open any uploaded PDF or image beside the chat
- **Resizable panels**: drag any divider, and the layout is remembered
- **Clear error messages** from the server, shown in the UI

<img width="3008" height="1438" alt="image" src="https://github.com/user-attachments/assets/64f257a9-1473-4421-85d9-872ee35a2ec8">

<img width="1568" height="753" alt="image" src="https://github.com/user-attachments/assets/126b3f2d-431d-433e-a44c-e3d190f96055">


---

## Architecture

```
Upload a PDF or image
        |
        v
Flask saves the file and extracts text
  - PDF: pdfplumber (OCR for scanned pages)
  - Image: Claude vision (OCR fallback)
        |
        v
Text is split into 200-word chunks with 50 words of overlap
        |
        v
Each chunk is embedded with Voyage AI (voyage-4-lite)
and stored in Postgres (Neon)
        |
        v
Question arrives -> embed it -> cosine similarity
against the chunks -> keep the top 8
        |
        v
Claude gets the excerpts + the last 6 messages
and answers with [Source N] citations
        |
        v
React shows the answer, the sources, and any generated
document as a PDF (html2pdf.js)
```

---

## Tech Stack

### Backend
| Tool | Purpose |
|---|---|
| **Python 3.12** | Server language |
| **Flask** | Web framework and API routes (organized with blueprints) |
| **Neon Postgres (psycopg)** | Stores documents, chunks, and embeddings in production. SQLite is used locally and in tests |
| **pdfplumber** | Reads the text layer of PDFs |
| **Tesseract + pytesseract** | OCR for scanned pages and the image fallback |
| **Pillow** | Image handling (rotation, resizing, format conversion) |
| **Voyage AI SDK** | Embeddings with voyage-4-lite |
| **Anthropic SDK** | Claude for answers, documents, and image reading |
| **pytest** | Backend test suite |
| **gunicorn** | Production WSGI server |
| **Docker** | Container image for deployment, includes Tesseract |

### Frontend
| Tool | Purpose |
|---|---|
| **React + TypeScript** | UI |
| **Tailwind CSS** | Styling, with the typography plugin for formatted answers |
| **react-resizable-panels** | Draggable, resizable layout |
| **react-markdown** | Renders formatted answers and documents |
| **html2pdf.js** | Turns a generated document into a PDF |
| **axios** | Calls the Flask API |
| **lucide-react** | Icons |

### AI
| Tool | Purpose |
|---|---|
| **Claude (claude-sonnet-4-6)** | Answers questions, writes documents, reads images |
| **Voyage AI (voyage-4-lite)** | Turns text into embeddings for search |

### Hosting
| Tool | Purpose |
|---|---|
| **Vercel** | Hosts the React frontend |
| **Render** | Hosts the Flask API as a Docker container (free tier) |
| **Neon** | Serverless Postgres database |

---

## How the Main Parts Work

### Extraction
PDFs are read page by page with pdfplumber. If a page has no text layer it is treated as a scan and read with Tesseract. Images are sent to Claude with a prompt to transcribe all visible text and add a short description, without guessing. If that call fails, Tesseract reads the image instead, so an upload never fails because of the API.

### Chunking and embeddings
Text is split into chunks of 200 words that share 50 words with the next chunk, so sentences at the edges are not lost. Chunks are embedded in batches of 64 with Voyage AI and stored as JSON text in Postgres (SQLite when running locally).

### Retrieval
The question is embedded the same way, then compared with every chunk using cosine similarity. The top 8 chunks go to Claude. If you have ticked specific documents, only their chunks are searched.

### Answering
Claude receives the excerpts labelled `[Source 1]`, `[Source 2]`, and so on, plus the recent conversation. The system prompt tells it to use only those excerpts, cite them, and leave out anything that isn't in them, including inside generated documents.

### Generated documents
When you ask for a new document, Claude wraps it in `<document title="...">` tags. The server splits it from the chat reply, and the frontend renders it on a hidden white page, converts that to a PDF (citations removed), and shows it in the right panel.

---

## API

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/documents/upload` | Upload a file, extract text, embed it |
| `GET` | `/api/documents` | List all documents |
| `GET` | `/api/documents/<id>/file` | Get the original file for the viewer |
| `DELETE` | `/api/documents/<id>` | Delete a document, its chunks, and its file |
| `POST` | `/api/chat/ask` | Ask a question or request a document |

`POST /api/chat/ask` takes `question`, an optional list of `document_ids`, and an optional `history`. It returns `answer`, `sources`, and `document` (or `null`).

---

## Testing

The backend has 44 tests covering uploads, deletes, retrieval, chat, document generation, and image reading. They run against a temporary SQLite database, a fake Claude client, and fake embeddings, so they are fast, free, need no API keys, and never touch real data.

```bash
cd server
source venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -v
```

<img width="1672" height="1442" alt="image" src="https://github.com/user-attachments/assets/4be3e3f8-9c3d-470b-8122-1298c5dc6c5e">

---

## Local Development

### Prerequisites
- Python 3.12
- Node.js 20+
- [Tesseract](https://github.com/tesseract-ocr/tesseract) (`brew install tesseract` on macOS)
- An Anthropic API key
- A Voyage AI API key

### Setup

```bash
# Clone the repo
git clone https://github.com/sadattanzim01/SnapRag.git
cd SnapRag

# Backend
cd server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Frontend
cd ../client
npm install
```

### Environment variables

Create `server/.env`:

```
ANTHROPIC_API_KEY=your_anthropic_key
VOYAGE_API_KEY=your_voyage_key
# Optional: use Postgres instead of the local SQLite file
DATABASE_URL=your_postgres_connection_string
```

Without `DATABASE_URL`, data is stored in a local SQLite file.

Optional: set `REACT_APP_API_URL` in `client/.env` if the backend is not at `http://127.0.0.1:5001/api`.

### Run

```bash
# Terminal 1: backend (port 5001)
cd server
source venv/bin/activate
python app.py

# Terminal 2: frontend (port 3000)
cd client
npm start
```

Without DATABASE_URL, data is stored in a local SQLite file.

---

## Deployment

Live at **https://snap-rag.vercel.app**

- **Frontend:** React app on Vercel (root directory `client`), pointed at the API with `REACT_APP_API_URL`
- **Backend:** Flask API in a Docker container on Render, served by gunicorn. The image includes Tesseract for the OCR fallback
- **Database:** Neon Postgres, used automatically when `DATABASE_URL` is set
- **Embeddings and LLM:** Voyage AI and the Anthropic API
- **Secrets** live in each host's environment settings and are never committed
- **CORS** is limited to the Vercel domain through `CORS_ORIGINS`

---

## Project Structure

```
SnapRag/
├── server/
│   ├── app.py                 # Flask app setup
│   ├── routes/
│   │   ├── documents.py       # Upload, list, delete, serve files
│   │   └── chat.py            # Retrieval + Claude answers
│   ├── services/
│   │   ├── db.py              # Postgres/SQLite connection and tables
│   │   ├── extractor.py       # PDF text, OCR, Claude vision
│   │   └── embedder.py        # Chunking, embeddings, search
│   ├── tests/                 # pytest suite
│   └── Dockerfile             # Container image for Render
└── client/
    └── src/
        ├── App.tsx            # Layout and document list
        ├── api.ts             # Calls to the Flask API
        └── components/
            ├── UploadZone.tsx
            ├── Chat.tsx
            ├── DocViewer.tsx
            └── GeneratedPdf.tsx
```

---

## Known Limitations and Next Steps

- Similarity search runs in Python over every chunk, which is fine for a personal library but would need a vector database to scale
- Generated documents are not saved, so they disappear on refresh
- Scanned PDF pages use Tesseract, not Claude vision
- The free Render instance sleeps when idle, so the first request can take about 50 seconds
- Uploaded original files are stored on Render's ephemeral disk and reset on redeploy. Documents and chunks persist in Neon, but opening an old original file may fail
- Voyage's free tier is rate limited to 3 requests per minute
- Moving similarity search into Postgres with pgvector is the next step for scaling

---

## Why This Project

Most "chat with your PDF" demos stop at pasting text into a prompt. SnapRAG covers the whole pipeline: extraction (including images and scans), chunking, embeddings, retrieval, grounded answers with citations, and document generation. It also has guardrails against made-up facts, a clean full-stack interface, and a test suite.

---

## Author

**Sadat Tanzim**
Honours Computer Science (Co-op) student at the University of Windsor

[GitHub](https://github.com/sadattanzim01) · [LinkedIn](https://www.linkedin.com/in/sadattanzim01/)
