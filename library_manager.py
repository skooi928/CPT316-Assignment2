import sys
import json
import sqlite3
from datetime import datetime
import os

# Get the directory where this script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(SCRIPT_DIR, 'library.db')

def init_database():
    """Initialize the database with books table and sample data"""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Create books table (one copy per book)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            isbn TEXT UNIQUE,
            available TEXT DEFAULT 'yes',
            added_date TEXT NOT NULL
        )
    ''')
    
    # Create borrow_records table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS borrow_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            user_id TEXT NOT NULL,
            borrow_date TEXT NOT NULL,
            return_date TEXT,
            status TEXT DEFAULT 'borrowed',
            FOREIGN KEY (book_id) REFERENCES books (id)
        )
    ''')
    
    # Check if books table is empty and add sample data
    cursor.execute('SELECT COUNT(*) FROM books')
    count = cursor.fetchone()[0]
    
    if count == 0:
        # Add sample books
        now = datetime.now().isoformat()
        sample_books = [
            ('Python Programming', 'John Smith', '978-0134444321', 'yes', now),
            ('Data Structures', 'Jane Doe', '978-0262033848', 'yes', now),
            ('Web Development', 'Bob Johnson', '978-1491952023', 'yes', now),
            ('Machine Learning', 'Alice Williams', '978-1491950357', 'yes', now),
            ('Database Systems', 'Charlie Brown', '978-0321884497', 'yes', now)
        ]
        
        cursor.executemany('''
            INSERT INTO books (title, author, isbn, available, added_date)
            VALUES (?, ?, ?, ?, ?)
        ''', sample_books)
    
    conn.commit()
    conn.close()

def add_book(data):
    """Add a new book to the library database"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        title = data.get('title', '').strip()
        author = data.get('author', '').strip()
        isbn = data.get('isbn', '').strip()
        
        if not title or not author:
            conn.close()
            return {'success': False, 'error': 'Title and author are required'}
        
        now = datetime.now().isoformat()
        
        # Insert new book (one copy, available by default)
        cursor.execute('''
            INSERT INTO books (title, author, isbn, available, added_date)
            VALUES (?, ?, ?, ?, ?)
        ''', (title, author, isbn if isbn else None, 'yes', now))
        
        conn.commit()
        book_id = cursor.lastrowid
        conn.close()
        
        return {
            'success': True,
            'message': 'Book added successfully',
            'book_id': book_id,
            'title': title,
            'author': author
        }
    except sqlite3.IntegrityError:
        return {'success': False, 'error': 'Book with this ISBN already exists'}
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def remove_book(data):
    """Remove a book from the library database"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        book_id = data.get('id')
        
        if not book_id:
            conn.close()
            return {'success': False, 'error': 'Book ID is required'}
        
        # Check if book is borrowed
        cursor.execute('SELECT available, title FROM books WHERE id = ?', (book_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return {'success': False, 'error': f'Book with ID {book_id} not found'}
        
        available, book_title = result
        
        if available == 'no':
            conn.close()
            return {'success': False, 'error': 'Cannot remove book - currently borrowed'}
        
        # Delete the book
        cursor.execute('DELETE FROM books WHERE id = ?', (book_id,))
        
        conn.commit()
        conn.close()
        
        return {
            'success': True,
            'message': f'Book "{book_title}" removed successfully'
        }
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def borrow_book(data):
    """Borrow a book from the library"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        book_id = data.get('book_id')
        user_id = data.get('user_id', '').strip()
        
        if not book_id or not user_id:
            conn.close()
            return {'success': False, 'error': 'Book ID and User ID are required'}
        
        # Check if book exists and is available
        cursor.execute('SELECT title, available FROM books WHERE id = ?', (book_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return {'success': False, 'error': f'Book with ID {book_id} not found'}
        
        book_title, available = result
        
        if available == 'no':
            conn.close()
            return {'success': False, 'error': f'Book "{book_title}" is already borrowed'}
        
        # Update book availability
        cursor.execute('UPDATE books SET available = ? WHERE id = ?', ('no', book_id))
        
        # Create borrow record
        now = datetime.now().isoformat()
        cursor.execute('''
            INSERT INTO borrow_records (book_id, user_id, borrow_date, status)
            VALUES (?, ?, ?, ?)
        ''', (book_id, user_id, now, 'borrowed'))
        
        conn.commit()
        conn.close()
        
        return {
            'success': True,
            'message': f'Book "{book_title}" borrowed successfully',
            'book_title': book_title,
            'user_id': user_id,
            'borrow_date': now
        }
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def return_book(data):
    """Return a borrowed book to the library"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        book_id = data.get('book_id')
        user_id = data.get('user_id', '').strip()
        
        if not book_id:
            conn.close()
            return {'success': False, 'error': 'Book ID is required'}
        
        # Check if book exists and is borrowed
        cursor.execute('SELECT title, available FROM books WHERE id = ?', (book_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return {'success': False, 'error': f'Book with ID {book_id} not found'}
        
        book_title, available = result
        
        if available == 'yes':
            conn.close()
            return {'success': False, 'error': f'Book "{book_title}" is not currently borrowed'}
        
        # Get the active borrow record
        if user_id:
            cursor.execute('''
                SELECT id FROM borrow_records 
                WHERE book_id = ? AND user_id = ? AND status = 'borrowed'
                ORDER BY borrow_date DESC LIMIT 1
            ''', (book_id, user_id))
        else:
            cursor.execute('''
                SELECT id FROM borrow_records 
                WHERE book_id = ? AND status = 'borrowed'
                ORDER BY borrow_date DESC LIMIT 1
            ''', (book_id,))
        
        record = cursor.fetchone()
        
        if not record:
            conn.close()
            return {'success': False, 'error': 'No active borrow record found'}
        
        record_id = record[0]
        
        # Update book availability
        cursor.execute('UPDATE books SET available = ? WHERE id = ?', ('yes', book_id))
        
        # Update borrow record
        now = datetime.now().isoformat()
        cursor.execute('''
            UPDATE borrow_records 
            SET return_date = ?, status = 'returned'
            WHERE id = ?
        ''', (now, record_id))
        
        conn.commit()
        conn.close()
        
        return {
            'success': True,
            'message': f'Book "{book_title}" returned successfully',
            'book_title': book_title,
            'return_date': now
        }
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def search_book(data):
    """Search for books by title, author, or ISBN"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        query = data.get('query', '').strip()
        
        if not query:
            conn.close()
            return {'success': False, 'error': 'Search query is required'}
        
        # Search in title, author, and ISBN
        cursor.execute('''
            SELECT id, title, author, isbn, available, added_date
            FROM books
            WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ?
            ORDER BY title
        ''', (f'%{query}%', f'%{query}%', f'%{query}%'))
        
        books = []
        for row in cursor.fetchall():
            books.append({
                'id': row[0],
                'title': row[1],
                'author': row[2],
                'isbn': row[3] if row[3] else '',
                'available': row[4],
                'added_date': row[5]
            })
        
        conn.close()
        
        return {
            'success': True,
            'count': len(books),
            'books': books,
            'query': query
        }
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def list_books(data):
    """List all books in the library database"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Get all books with borrower info if borrowed
        cursor.execute('''
            SELECT b.id, b.title, b.author, b.isbn, b.available, b.added_date,
                   br.user_id, br.borrow_date
            FROM books b
            LEFT JOIN borrow_records br ON b.id = br.book_id AND br.status = 'borrowed'
            ORDER BY b.title
        ''')
        
        books = []
        for row in cursor.fetchall():
            book_data = {
                'id': row[0],
                'title': row[1],
                'author': row[2],
                'isbn': row[3] if row[3] else '',
                'available': row[4],
                'added_date': row[5]
            }
            
            if row[6]:  # If borrowed
                book_data['borrowed_by'] = row[6]
                book_data['borrow_date'] = row[7]
            
            books.append(book_data)
        
        conn.close()
        
        return {
            'success': True,
            'count': len(books),
            'books': books
        }
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def get_borrow_history(data):
    """Get borrow history for a book or user"""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        book_id = data.get('book_id')
        user_id = data.get('user_id')
        
        if book_id:
            cursor.execute('''
                SELECT br.id, b.id, b.title, br.user_id, br.borrow_date, br.return_date, br.status
                FROM borrow_records br
                JOIN books b ON br.book_id = b.id
                WHERE br.book_id = ?
                ORDER BY br.borrow_date DESC
            ''', (book_id,))
        elif user_id:
            cursor.execute('''
                SELECT br.id, b.id, b.title, br.user_id, br.borrow_date, br.return_date, br.status
                FROM borrow_records br
                JOIN books b ON br.book_id = b.id
                WHERE br.user_id = ?
                ORDER BY br.borrow_date DESC
            ''', (user_id,))
        else:
            cursor.execute('''
                SELECT br.id, b.id, b.title, br.user_id, br.borrow_date, br.return_date, br.status
                FROM borrow_records br
                JOIN books b ON br.book_id = b.id
                ORDER BY br.borrow_date DESC
            ''')
        
        records = []
        for row in cursor.fetchall():
            records.append({
                'record_id': row[0],
                'book_id': row[1],
                'book_title': row[2],
                'user_id': row[3],
                'borrow_date': row[4],
                'return_date': row[5] if row[5] else 'Not returned',
                'status': row[6]
            })
        
        conn.close()
        
        return {
            'success': True,
            'count': len(records),
            'records': records
        }
    except Exception as e:
        return {'success': False, 'error': f'Database error: {str(e)}'}

def main():
    """Main function to handle command line input from Node-RED"""
    try:
        # Initialize database (creates table and sample data if needed)
        init_database()
        
        # Try to get input from command line argument first, then stdin
        input_data = None
        
        if len(sys.argv) > 1:
            # Input from command line argument
            input_data = sys.argv[1]
            
            # Fix malformed JSON from Windows command line
            import re
            
            # Replace empty values with empty string
            input_data = re.sub(r':([,}])', r':""\1', input_data)
            # Add quotes around non-empty values (words followed by comma, closing brace)
            input_data = re.sub(r':([^",\s{}][^,}]*?)([,}])', r':"\1"\2', input_data)
            # Add quotes around keys (words followed by colon)
            input_data = re.sub(r'([{,]\s*)(\w+):', r'\1"\2":', input_data)
            # Replace single quotes with double quotes if any
            input_data = input_data.replace("'", '"')
            # Clean up any double quotes around already quoted strings
            input_data = re.sub(r'""([^"]*?)""', r'"\1"', input_data)
            
        else:
            # Input from stdin
            input_data = sys.stdin.read().strip()
        
        if not input_data:
            print(json.dumps({'success': False, 'error': 'No input data received'}))
            return
        
        # Parse JSON input
        request = json.loads(input_data)
        action = request.get('action')
        data = request.get('data', {})
        
        # Execute appropriate action
        if action == 'add':
            result = add_book(data)
        elif action == 'remove':
            result = remove_book(data)
        elif action == 'search':
            result = search_book(data)
        elif action == 'list':
            result = list_books(data)
        elif action == 'borrow':
            result = borrow_book(data)
        elif action == 'return':
            result = return_book(data)
        elif action == 'history':
            result = get_borrow_history(data)
        else:
            result = {'success': False, 'error': f'Unknown action: {action}'}
        
        # Output JSON result to stdout
        print(json.dumps(result))
        
    except json.JSONDecodeError as e:
        print(json.dumps({'success': False, 'error': f'Invalid JSON input: {str(e)}', 'received': input_data}))
    except Exception as e:
        print(json.dumps({'success': False, 'error': f'Unexpected error: {str(e)}'}))

if __name__ == '__main__':
    main()