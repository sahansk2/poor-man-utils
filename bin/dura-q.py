import sys
import os
import argparse
import sqlite3

def initialize_db(db_path: str):
    """Create the DB and table if not exists, with UNIQUE constraint on line."""
    conn = sqlite3.connect(db_path)
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                line TEXT UNIQUE NOT NULL
            )
        """)
    conn.close()

def insert_lines(db_path: str, lines):
    """Insert lines ignoring duplicates."""
    conn = sqlite3.connect(db_path)
    with conn:
        for line in lines:
            try:
                conn.execute("INSERT OR IGNORE INTO queue(line) VALUES (?)", (line,))
            except sqlite3.Error as e:
                sys.stderr.write(f"SQLite insert error: {e}\n")
    conn.close()

def peek_line(db_path: str):
    """Return the oldest line (FIFO) without removing it, or None if empty."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT id, line FROM queue ORDER BY id ASC LIMIT 1")
    row = cur.fetchone()
    conn.close()
    return row  # (id, line) or None

def delete_line(db_path: str, line_id):
    """Delete a line by its ID."""
    conn = sqlite3.connect(db_path)
    with conn:
        conn.execute("DELETE FROM queue WHERE id = ?", (line_id,))
    conn.close()

def queue_has_lines(db_path: str):
    """Check if queue has any lines."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT EXISTS(SELECT 1 FROM queue LIMIT 1)")
    (exists,) = cur.fetchone()
    conn.close()
    return bool(exists)

def main():
    parser = argparse.ArgumentParser(description="Durable queue processor using SQLite checkpoint.")
    parser.add_argument("checkpoint", help="Path to SQLite checkpoint database file")
    args = parser.parse_args()

    db_path = args.checkpoint
    initialize_db(db_path)

    if not queue_has_lines(db_path):
        # No existing checkpoint lines: read stdin, insert unique lines
        lines = sys.stdin.readlines()
        insert_lines(db_path, lines)

    # Process lines: peek -> print -> delete
    while True:
        entry = peek_line(db_path)
        if entry is None:
            break
        line_id, line = entry
        try:
            print(line, end='', flush=True)
        except Exception as e:
            sys.stderr.write(f"Error writing line to STDOUT: {e}\n")
            break
        delete_line(db_path, line_id)

if __name__ == "__main__":
    main()

