/**
 * CryptoManager - Handles end-to-end encryption using Web Crypto API
 * Uses ECDH for key exchange and AES-GCM for message encryption
 */
class CryptoManager {
    constructor(userId) {
        this.userId = userId;
        this.keyPairs = new Map(); // Store key pairs for different users
        this.sharedKeys = new Map(); // Store derived shared keys
        this.publicKeys = new Map(); // Cache of other users' public keys
        this.dbName = `crypto_${userId}`;
        this.db = null;
    }

    async init() {
        // Initialize IndexedDB for persistent storage
        await this.initDB();
        
        // Load or generate our key pair
        await this.loadOrGenerateKeyPair();
        
        // Upload public key to server
        await this.uploadPublicKey();
    }

    async initDB() {
        return new Promise((resolve, reject) => {
            const request = indexedDB.open(this.dbName, 1);
            
            request.onerror = () => reject(request.error);
            request.onsuccess = () => {
                this.db = request.result;
                resolve();
            };
            
            request.onupgradeneeded = (event) => {
                const db = event.target.result;
                
                // Store for our key pairs
                if (!db.objectStoreNames.contains('keyPairs')) {
                    db.createObjectStore('keyPairs', { keyPath: 'id' });
                }
                
                // Store for shared keys with other users
                if (!db.objectStoreNames.contains('sharedKeys')) {
                    db.createObjectStore('sharedKeys', { keyPath: 'userId' });
                }
                
                // Store for cached public keys
                if (!db.objectStoreNames.contains('publicKeys')) {
                    db.createObjectStore('publicKeys', { keyPath: 'userId' });
                }
            };
        });
    }

    async loadOrGenerateKeyPair() {
        try {
            // Try to load existing key pair
            const storedKeyPair = await this.getFromDB('keyPairs', 'main');
            
            if (storedKeyPair) {
                // Import the stored keys
                this.privateKey = await window.crypto.subtle.importKey(
                    'jwk',
                    storedKeyPair.privateKey,
                    {
                        name: 'ECDH',
                        namedCurve: 'P-256'
                    },
                    true,
                    ['deriveKey']
                );
                
                this.publicKey = await window.crypto.subtle.importKey(
                    'jwk',
                    storedKeyPair.publicKey,
                    {
                        name: 'ECDH',
                        namedCurve: 'P-256'
                    },
                    true,
                    []
                );
                
                console.log('Loaded existing key pair');
            } else {
                // Generate new key pair
                await this.generateKeyPair();
            }
        } catch (error) {
            console.error('Error loading key pair, generating new one:', error);
            await this.generateKeyPair();
        }
    }

    async generateKeyPair() {
        try {
            const keyPair = await window.crypto.subtle.generateKey(
                {
                    name: 'ECDH',
                    namedCurve: 'P-256'
                },
                true,
                ['deriveKey']
            );
            
            this.privateKey = keyPair.privateKey;
            this.publicKey = keyPair.publicKey;
            
            // Export and store the keys
            const privateKeyJwk = await window.crypto.subtle.exportKey('jwk', this.privateKey);
            const publicKeyJwk = await window.crypto.subtle.exportKey('jwk', this.publicKey);
            
            await this.saveToDB('keyPairs', {
                id: 'main',
                privateKey: privateKeyJwk,
                publicKey: publicKeyJwk
            });
            
            console.log('Generated new key pair');
        } catch (error) {
            console.error('Error generating key pair:', error);
            throw error;
        }
    }

    async uploadPublicKey() {
        try {
            const publicKeyJwk = await window.crypto.subtle.exportKey('jwk', this.publicKey);
            const publicKeyString = JSON.stringify(publicKeyJwk);
            
            const response = await fetch('http://localhost:5000/public-key', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                body: JSON.stringify({ public_key: publicKeyString })
            });
            
            if (response.ok) {
                console.log('Public key uploaded successfully');
            } else {
                console.error('Failed to upload public key');
            }
        } catch (error) {
            console.error('Error uploading public key:', error);
        }
    }

    async getPublicKey(userId) {
        // Check cache first
        if (this.publicKeys.has(userId)) {
            return this.publicKeys.get(userId);
        }
        
        // Check IndexedDB
        const cached = await this.getFromDB('publicKeys', userId);
        if (cached) {
            const publicKey = await window.crypto.subtle.importKey(
                'jwk',
                cached.publicKey,
                {
                    name: 'ECDH',
                    namedCurve: 'P-256'
                },
                true,
                []
            );
            this.publicKeys.set(userId, publicKey);
            return publicKey;
        }
        
        // Fetch from server
        try {
            const response = await fetch(`http://localhost:5000/public-key/${userId}`, {
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                const publicKeyJwk = JSON.parse(data.public_key);
                
                const publicKey = await window.crypto.subtle.importKey(
                    'jwk',
                    publicKeyJwk,
                    {
                        name: 'ECDH',
                        namedCurve: 'P-256'
                    },
                    true,
                    []
                );
                
                // Cache the key
                this.publicKeys.set(userId, publicKey);
                await this.saveToDB('publicKeys', {
                    userId: userId,
                    publicKey: publicKeyJwk
                });
                
                return publicKey;
            } else {
                throw new Error('Failed to fetch public key');
            }
        } catch (error) {
            console.error('Error fetching public key:', error);
            throw error;
        }
    }

    async deriveSharedKey(userId) {
        try {
            const otherPublicKey = await this.getPublicKey(userId);
            
            const sharedKey = await window.crypto.subtle.deriveKey(
                {
                    name: 'ECDH',
                    public: otherPublicKey
                },
                this.privateKey,
                {
                    name: 'AES-GCM',
                    length: 256
                },
                true,
                ['encrypt', 'decrypt']
            );
            
            // Store the shared key
            this.sharedKeys.set(userId, sharedKey);
            
            // Export and save to IndexedDB for persistence
            const sharedKeyJwk = await window.crypto.subtle.exportKey('jwk', sharedKey);
            await this.saveToDB('sharedKeys', {
                userId: userId,
                sharedKey: sharedKeyJwk
            });
            
            return sharedKey;
        } catch (error) {
            console.error('Error deriving shared key:', error);
            throw error;
        }
    }

    async getSharedKey(userId) {
        // Check memory cache
        if (this.sharedKeys.has(userId)) {
            return this.sharedKeys.get(userId);
        }
        
        // Check IndexedDB
        const stored = await this.getFromDB('sharedKeys', userId);
        if (stored) {
            const sharedKey = await window.crypto.subtle.importKey(
                'jwk',
                stored.sharedKey,
                {
                    name: 'AES-GCM',
                    length: 256
                },
                true,
                ['encrypt', 'decrypt']
            );
            this.sharedKeys.set(userId, sharedKey);
            return sharedKey;
        }
        
        // Derive new shared key
        return await this.deriveSharedKey(userId);
    }

    async ensureSharedKey(userId) {
        if (!this.sharedKeys.has(userId)) {
            await this.getSharedKey(userId);
        }
    }

    async encryptMessage(recipientId, message) {
        try {
            const sharedKey = await this.getSharedKey(recipientId);
            
            // Generate a random IV
            const iv = window.crypto.getRandomValues(new Uint8Array(12));
            
            // Encrypt the message
            const encoder = new TextEncoder();
            const data = encoder.encode(message);
            
            const encryptedData = await window.crypto.subtle.encrypt(
                {
                    name: 'AES-GCM',
                    iv: iv
                },
                sharedKey,
                data
            );
            
            // Combine IV and encrypted data
            const result = new Uint8Array(iv.length + encryptedData.byteLength);
            result.set(iv);
            result.set(new Uint8Array(encryptedData), iv.length);
            
            // Convert to base64 for transmission
            return btoa(String.fromCharCode(...result));
        } catch (error) {
            console.error('Error encrypting message:', error);
            throw error;
        }
    }

    async decryptMessage(senderId, encryptedMessage) {
        try {
            const sharedKey = await this.getSharedKey(senderId);
            
            // Decode from base64
            const encryptedData = new Uint8Array(
                atob(encryptedMessage).split('').map(char => char.charCodeAt(0))
            );
            
            // Extract IV and encrypted data
            const iv = encryptedData.slice(0, 12);
            const data = encryptedData.slice(12);
            
            // Decrypt the message
            const decryptedData = await window.crypto.subtle.decrypt(
                {
                    name: 'AES-GCM',
                    iv: iv
                },
                sharedKey,
                data
            );
            
            // Convert back to string
            const decoder = new TextDecoder();
            return decoder.decode(decryptedData);
        } catch (error) {
            console.error('Error decrypting message:', error);
            throw error;
        }
    }

    // IndexedDB helper methods
    async saveToDB(storeName, data) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readwrite');
            const store = transaction.objectStore(storeName);
            const request = store.put(data);
            
            request.onerror = () => reject(request.error);
            request.onsuccess = () => resolve(request.result);
        });
    }

    async getFromDB(storeName, key) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readonly');
            const store = transaction.objectStore(storeName);
            const request = store.get(key);
            
            request.onerror = () => reject(request.error);
            request.onsuccess = () => resolve(request.result);
        });
    }

    async deleteFromDB(storeName, key) {
        return new Promise((resolve, reject) => {
            const transaction = this.db.transaction([storeName], 'readwrite');
            const store = transaction.objectStore(storeName);
            const request = store.delete(key);
            
            request.onerror = () => reject(request.error);
            request.onsuccess = () => resolve(request.result);
        });
    }

    // Clear all stored data (for logout)
    async clearAllData() {
        try {
            const storeNames = ['keyPairs', 'sharedKeys', 'publicKeys'];
            
            for (const storeName of storeNames) {
                const transaction = this.db.transaction([storeName], 'readwrite');
                const store = transaction.objectStore(storeName);
                await new Promise((resolve, reject) => {
                    const request = store.clear();
                    request.onerror = () => reject(request.error);
                    request.onsuccess = () => resolve();
                });
            }
            
            this.keyPairs.clear();
            this.sharedKeys.clear();
            this.publicKeys.clear();
        } catch (error) {
            console.error('Error clearing data:', error);
        }
    }
}
