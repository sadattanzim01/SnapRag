import os
import sqlite3
from datetime import datetime

import psycopg
from psycopg.rows import dict_row

# SQLite file used when DATABASE_URL is not set
DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'snaprag.db'))


def using_postgres():
    # Tests always run on SQLite, never on the hosted database
    return bool(os.environ.get('DATABASE_URL')) and 'PYTEST_CURRENT_TEST' not in os.environ


def get_connection():
    if using_postgres():
        return psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row)

    conn = sqlite3.connect(DB_PATH)
    # Rows can be read by column name, like row['filename']
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the tables if they don't exist yet."""
    id_column = 'SERIAL PRIMARY KEY' if using_postgres() else 'INTEGER PRIMARY KEY AUTOINCREMENT'

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(f'''
        CREATE TABLE IF NOT EXISTS documents (
            id {id_column},
            filename TEXT NOT NULL,
            file_type TEXT NOT NULL,
            extracted_text TEXT,
            chunk_count INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # The embedding is stored as JSON text
    cursor.execute(f'''
        CREATE TABLE IF NOT EXISTS document_chunks (
            id {id_column},
            document_id INTEGER REFERENCES documents(id),
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_chunks_document
        ON document_chunks(document_id)
    ''')

    conn.commit()
    conn.close()
    print('Database initialized')


def _to_postgres(query):
    # Postgres uses %s for parameters, and a literal % must be doubled
    return query.replace('%', '%%').replace('?', '%s')


def _to_dict(row):
    # Timestamps become plain strings, matching what SQLite returned
    return {
        key: value.strftime('%Y-%m-%d %H:%M:%S') if isinstance(value, datetime) else value
        for key, value in dict(row).items()
    }


def execute_query(query, params=None, fetch=True):
    """
    fetch=True: run a SELECT and return a list of dicts.
    fetch=False: run an INSERT/UPDATE/DELETE, commit, and return the new row id for inserts.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()

        if using_postgres():
            is_insert = query.lstrip().upper().startswith('INSERT')
            if is_insert and not fetch:
                query = query.rstrip().rstrip(';') + ' RETURNING id'
            cursor.execute(_to_postgres(query), params or ())

            if fetch:
                return [_to_dict(row) for row in cursor.fetchall()]

            new_id = cursor.fetchone()['id'] if is_insert else None
            conn.commit()
            return new_id

        cursor.execute(query, params or ())

        if fetch:
            return [_to_dict(row) for row in cursor.fetchall()]

        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()