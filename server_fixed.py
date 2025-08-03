import sqlite3
import bcrypt
import jwt
import json
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit, disconnect
from flask_cors import CORS
import os
import uuid

app = Flask(__name__, static_folder='.')
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
CORS(app, origins="*")

# Use threading mode instead of eventlet for Python 3.13 compatibility
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Dictionary to track online users: {user_id: session_id}
online_users = {}
# Dictionary to map session_id to user_id
session_to_user = {}

class Database:
    def __init__(self, db_path='chat_app.db'):
        self.db_path = db_path
        self.init_db()
    
    def init_db(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                public_key TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Messages table (for storing encrypted messages)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL,
                recipient_id INTEGER NOT NULL,
                encrypted_message TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sender_id) REFERENCES users (id),
                FOREIGN KEY (recipient_id) REFERENCES users (id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def create_user(self, username, password):
        """Create a new user with hashed password"""
        try:
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute(
                'INSERT INTO users (username, hashed_password) VALUES (?, ?)',
                (username, hashed_password)
            )
            
            user_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return user_id
        except sqlite3.IntegrityError:
            return None  # Username already exists
    
    def authenticate_user(self, username, password):
        """Authenticate user and return user data if valid"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            'SELECT id, username, hashed_password FROM users WHERE username = ?',
            (username,)
        )
        
        user = cursor.fetchone()
        conn.close()
        
        if user and bcrypt.checkpw(password.encode('utf-8'), user[2]):
            return {'id': user[0], 'username': user[1]}
        
        return None
    
    def get_user_by_id(self, user_id):
        """Get user by ID"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            'SELECT id, username, public_key FROM users WHERE id = ?',
            (user_id,)
        )
        
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return {'id': user[0], 'username': user[1], 'public_key': user[2]}
        
        return None
    
    def get_all_users(self):
        """Get all users (for contact list)"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, username FROM users')
        users = cursor.fetchall()
        conn.close()
        
        return [{'id': user[0], 'username': user[1]} for user in users]
    
    def store_public_key(self, user_id, public_key):
        """Store user's public key"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            'UPDATE users SET public_key = ? WHERE id = ?',
            (public_key, user_id)
        )
        
        conn.commit()
        conn.close()
    
    def get_public_key(self, user_id):
        """Get user's public key"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT public_key FROM users WHERE id = ?', (user_id,))
        result = cursor.fetchone()
        conn.close()
        
        return result[0] if result else None
    
    def store_message(self, sender_id, recipient_id, encrypted_message):
        """Store encrypted message"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute(
            'INSERT INTO messages (sender_id, recipient_id, encrypted_message) VALUES (?, ?, ?)',
            (sender_id, recipient_id, encrypted_message)
        )
        
        conn.commit()
        conn.close()

# Initialize database
db = Database()

def generate_token(user_id, username):
    """Generate JWT token for user authentication"""
    payload = {
        'user_id': user_id,
        'username': username,
        'exp': datetime.utcnow() + timedelta(hours=24)
    }
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')

def verify_token(token):
    """Verify JWT token and return user data"""
    try:
        payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

# Static file routes
@app.route('/')
def index():
    """Serve the index page"""
    return send_from_directory('.', 'index.html')

@app.route('/<path:filename>')
def static_files(filename):
    """Serve static files"""
    return send_from_directory('.', filename)

# Authentication Routes
@app.route('/register', methods=['POST'])
def register():
    """User registration endpoint"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters long'}), 400
    
    user_id = db.create_user(username, password)
    
    if user_id:
        token = generate_token(user_id, username)
        return jsonify({
            'message': 'User created successfully',
            'token': token,
            'user_id': user_id,
            'username': username
        }), 201
    else:
        return jsonify({'error': 'Username already exists'}), 409

@app.route('/login', methods=['POST'])
def login():
    """User login endpoint"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    
    user = db.authenticate_user(username, password)
    
    if user:
        token = generate_token(user['id'], user['username'])
        return jsonify({
            'message': 'Login successful',
            'token': token,
            'user_id': user['id'],
            'username': user['username']
        }), 200
    else:
        return jsonify({'error': 'Invalid username or password'}), 401

@app.route('/users', methods=['GET'])
def get_users():
    """Get all users for contact list"""
    print("DEBUG: /users endpoint called")
    token = request.headers.get('Authorization')
    print(f"DEBUG: Token received: {token}")
    
    if not token:
        print("DEBUG: No token provided")
        return jsonify({'error': 'Token required'}), 401
    
    # Remove 'Bearer ' prefix if present
    if token.startswith('Bearer '):
        token = token[7:]
    
    user_data = verify_token(token)
    print(f"DEBUG: Token verification result: {user_data}")
    
    if not user_data:
        print("DEBUG: Invalid token")
        return jsonify({'error': 'Invalid token'}), 401
    
    users = db.get_all_users()
    print(f"DEBUG: Retrieved users from DB: {users}")
    
    # Add online status to each user
    for user in users:
        user['online'] = user['id'] in online_users
    
    print(f"DEBUG: Final users with online status: {users}")
    print(f"DEBUG: Current online users: {online_users}")
    
    return jsonify({'users': users}), 200

@app.route('/public-key', methods=['POST'])
def store_public_key():
    """Store user's public key"""
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Token required'}), 401
    
    if token.startswith('Bearer '):
        token = token[7:]
    
    user_data = verify_token(token)
    if not user_data:
        return jsonify({'error': 'Invalid token'}), 401
    
    data = request.get_json()
    public_key = data.get('public_key')
    
    if not public_key:
        return jsonify({'error': 'Public key required'}), 400
    
    db.store_public_key(user_data['user_id'], public_key)
    
    return jsonify({'message': 'Public key stored successfully'}), 200

@app.route('/public-key/<int:user_id>', methods=['GET'])
def get_public_key(user_id):
    """Get user's public key"""
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({'error': 'Token required'}), 401
    
    if token.startswith('Bearer '):
        token = token[7:]
    
    user_data = verify_token(token)
    if not user_data:
        return jsonify({'error': 'Invalid token'}), 401
    
    public_key = db.get_public_key(user_id)
    
    if public_key:
        return jsonify({'public_key': public_key}), 200
    else:
        return jsonify({'error': 'Public key not found'}), 404

# WebSocket Events
@socketio.on('connect')
def handle_connect(auth):
    """Handle client connection"""    
    print(f"🔌 WebSocket connection attempt received")
    print(f"Auth data: {auth}")
    
    token = None
    
    # Try to get token from auth parameter
    if auth and isinstance(auth, dict) and 'token' in auth:
        token = auth['token']
        print(f"Token extracted from auth: {token[:20]}..." if token else "No token in auth")
    
    if not token:
        print("❌ No token provided - rejecting connection")
        return False  # Reject connection
    
    user_data = verify_token(token)
    if not user_data:
        print("❌ Invalid token - rejecting connection")
        return False  # Reject connection
    
    user_id = user_data['user_id']
    username = user_data['username']
    
    # Use a different approach to get session ID
    # Generate a unique session ID for tracking
    session_id = str(uuid.uuid4())
    
    online_users[user_id] = session_id
    session_to_user[session_id] = user_id
    
    print(f"✅ User {username} (ID: {user_id}) connected with session {session_id}")
    print(f"📊 Total online users: {len(online_users)}")
    
    # Broadcast user online status to all clients
    socketio.emit('user_online', {
        'user_id': user_id,
        'username': username
    })
    
    # Send current online users to the newly connected client
    online_user_list = []
    for uid in online_users.keys():
        user = db.get_user_by_id(uid)
        if user:
            online_user_list.append({
                'user_id': uid,
                'username': user['username']
            })
    
    print(f"📤 Sending online users list: {[u['username'] for u in online_user_list]}")
    emit('online_users', {'users': online_user_list})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    # For now, we'll handle disconnection through explicit events
    print("Client disconnected")

@socketio.on('user_disconnect')
def handle_user_disconnect(data):
    """Handle explicit user disconnection"""
    user_id = data.get('user_id')
    if user_id and user_id in online_users:
        session_id = online_users[user_id]
        user = db.get_user_by_id(user_id)
        
        # Remove user from online users
        del online_users[user_id]
        if session_id in session_to_user:
            del session_to_user[session_id]
        
        if user:
            print(f"User {user['username']} (ID: {user_id}) disconnected")
            
            # Broadcast user offline status to all clients
            socketio.emit('user_offline', {
                'user_id': user_id,
                'username': user['username']
            })

@socketio.on('private_message')
def handle_private_message(data):
    """Handle private message between users"""
    sender_id = data.get('sender_id')
    recipient_id = data.get('recipient_id')
    encrypted_message = data.get('encrypted_message')
    
    if not sender_id or not recipient_id or not encrypted_message:
        emit('error', {'message': 'Sender ID, recipient ID and encrypted message are required'})
        return
    
    # Store the message in database
    db.store_message(sender_id, recipient_id, encrypted_message)
    
    # Get sender info
    sender = db.get_user_by_id(sender_id)
    
    # Send message to all clients (they'll filter on the client side)
    socketio.emit('private_message', {
        'sender_id': sender_id,
        'recipient_id': recipient_id,
        'sender_username': sender['username'] if sender else 'Unknown',
        'encrypted_message': encrypted_message,
        'timestamp': datetime.now().isoformat()
    })
    
    # Send confirmation to sender
    emit('message_sent', {
        'recipient_id': recipient_id,
        'timestamp': datetime.now().isoformat()
    })

if __name__ == '__main__':
    print("🔒 Starting Secure Chat Server...")
    print("=" * 50)
    print("📡 Server URL: http://localhost:5000")
    print("🔐 End-to-end encryption enabled")
    print("🌐 Open your browser and navigate to the URL above")
    print("⏹️  Press Ctrl+C to stop the server")
    print("=" * 50)
    
    try:
        socketio.run(app, debug=False, host='0.0.0.0', port=5000)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}")
