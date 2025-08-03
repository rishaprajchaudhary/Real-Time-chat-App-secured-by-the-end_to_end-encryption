# Secure Real-Time Chat Application

A secure real-time chat application with end-to-end encryption, built with Python Flask and WebSockets.

## Features

- **End-to-End Encryption**: Messages are encrypted using ECDH key exchange and AES-GCM encryption
- **Real-Time Communication**: Instant messaging using WebSockets
- **User Authentication**: Secure registration and login with bcrypt password hashing
- **Online Presence**: See who's online in real-time
- **Modern UI**: Clean, responsive interface with mobile support
- **Persistent Storage**: Messages and encryption keys stored securely

## Security Features

- **End-to-End Encryption**: Only sender and recipient can read messages
- **Public Key Cryptography**: ECDH (Elliptic Curve Diffie-Hellman) for key exchange
- **AES-GCM Encryption**: Industry-standard symmetric encryption for messages
- **Secure Key Storage**: Private keys never leave the client browser
- **Session Management**: JWT tokens for secure authentication
- **Password Hashing**: Bcrypt for secure password storage

## Technology Stack

### Backend
- **Python Flask**: Web framework
- **Flask-SocketIO**: Real-time WebSocket communication
- **SQLite**: Database for user data and message storage
- **bcrypt**: Password hashing
- **PyJWT**: JSON Web Token handling

### Frontend
- **HTML5/CSS3**: Modern responsive design
- **JavaScript ES6+**: Client-side logic
- **Web Crypto API**: Browser-native cryptography
- **IndexedDB**: Client-side persistent storage
- **Socket.IO**: Real-time communication

## Setup Instructions

### Prerequisites
- Python 3.7 or higher
- Modern web browser with Web Crypto API support (Chrome, Firefox, Safari, Edge)

## Quick Start

### Option 1: Using Startup Scripts (Recommended)

**Windows:**
```bash
start.bat
```

**macOS/Linux:**
```bash
chmod +x start.sh
./start.sh
```

### Option 2: Manual Setup

1. **Create a virtual environment (recommended)**
   ```bash
   python -m venv venv
   
   # On Windows
   venv\Scripts\activate
   
   # On macOS/Linux
   source venv/bin/activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the server**
   ```bash
   python server_simple.py
   ```

4. **Open the application**
   - Open your web browser
   - Navigate to `http://localhost:5000`
   - You'll see the welcome page with options to Sign In or Sign Up

### First Time Setup

1. **Create an account**
   - Click "Sign up here" on the login page
   - Enter a username and password (minimum 6 characters)
   - Click "Create Account"

2. **Login**
   - Enter your username and password
   - Click "Sign In"

3. **Start chatting**
   - The application will automatically generate encryption keys
   - Select a contact from the sidebar to start chatting
   - All messages are automatically encrypted end-to-end

## How It Works

### Authentication Flow
1. User registers with username/password
2. Password is hashed with bcrypt and stored
3. On login, server verifies credentials and issues JWT token
4. Token is used for all subsequent API calls and WebSocket connection

### Encryption Process
1. **Key Generation**: Each user generates an ECDH key pair (public/private)
2. **Key Exchange**: Public keys are shared via the server
3. **Shared Secret**: Users derive a shared secret using their private key and the other user's public key
4. **Message Encryption**: Messages are encrypted with AES-GCM using the shared secret
5. **Transmission**: Only encrypted data is sent to the server
6. **Decryption**: Recipients decrypt messages using their copy of the shared secret

### Real-Time Communication
- WebSocket connection established on login
- Server tracks online users and broadcasts presence updates
- Encrypted messages are relayed to recipients in real-time
- Server cannot read message content (only encrypted data)

## File Structure

```
Real time chat using Tcp_ip model/
├── server_simple.py       # Main Flask application (simplified version)
├── server.py              # Advanced Flask application (with complex WebSocket handling)
├── requirements.txt       # Python dependencies
├── index.html            # Welcome/landing page
├── login.html            # User login interface
├── register.html         # User registration interface
├── chat.html             # Main chat interface
├── crypto.js             # End-to-end encryption implementation
├── start.bat             # Windows startup script
├── start.sh              # macOS/Linux startup script
├── README.md             # This file
└── chat_app.db           # SQLite database (created automatically)
```

## Database Schema

### Users Table
- `id`: Primary key
- `username`: Unique username
- `hashed_password`: Bcrypt-hashed password
- `public_key`: User's public key for encryption
- `created_at`: Account creation timestamp

### Messages Table
- `id`: Primary key
- `sender_id`: Foreign key to users table
- `recipient_id`: Foreign key to users table
- `encrypted_message`: Base64-encoded encrypted message
- `timestamp`: Message timestamp

## Security Considerations

### What's Protected
- ✅ Messages are encrypted end-to-end
- ✅ Private keys never leave the client
- ✅ Passwords are securely hashed
- ✅ Session tokens have expiration
- ✅ Real-time presence indicators

### Production Recommendations
- Change the Flask secret key in `server.py`
- Use HTTPS in production
- Implement rate limiting
- Add input validation and sanitization
- Use a production database (PostgreSQL, MySQL)
- Implement message history encryption
- Add file sharing capabilities
- Implement group chat functionality

## Troubleshooting

### Common Issues

1. **"Network error" when trying to login/register**
   - Make sure the server is running (`python server.py`)
   - Check that you're accessing `http://localhost:5000`

2. **"Invalid token" errors**
   - Clear browser localStorage and login again
   - Check browser console for errors

3. **Messages not being encrypted/decrypted**
   - Ensure you're using a modern browser with Web Crypto API support
   - Check browser console for cryptographic errors
   - Clear IndexedDB data and refresh

4. **Can't see other users online**
   - Make sure both users are connected to WebSocket
   - Check browser console for connection errors

### Browser Support
- Chrome 37+
- Firefox 34+
- Safari 7+
- Edge 79+

## Development

### Adding New Features
1. **Group Chat**: Extend the encryption to support multiple recipients
2. **File Sharing**: Implement encrypted file transfer
3. **Message History**: Add server-side encrypted message storage
4. **Push Notifications**: Add browser notifications for new messages
5. **Voice/Video Chat**: Integrate WebRTC for multimedia communication

### Code Structure
- `server.py`: All backend logic including authentication, WebSocket handlers, and database operations
- `chat.html`: Main chat interface with WebSocket client code
- `crypto.js`: Cryptographic functions using Web Crypto API
- `login.html` & `register.html`: Authentication interfaces

## License

This project is provided as an educational example. Use at your own risk and ensure proper security auditing before production use.

## Contributing

This is an educational project demonstrating secure chat implementation. Feel free to fork and extend for learning purposes.
