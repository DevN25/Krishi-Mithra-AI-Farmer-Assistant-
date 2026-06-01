import mysql.connector
from mysql.connector import errorcode
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
from decimal import Decimal
from datetime import datetime

# --- Configuration ---
# 1. Initialize the Flask App
# We tell Flask where to find static files like index.html
app = Flask(__name__, static_url_path='', static_folder='.')

# 2. Enable CORS (Cross-Origin Resource Sharing)
CORS(app)

# 3. MySQL Database Configuration
db_config = {
    'user': 'root',
    'password': '@mb@d!25', 
    'host': '127.0.0.1', 
    'database': 'krishi_mitra_db' 
}

# --- Database Connection Helper ---
def get_db_connection():
    try:
        conn = mysql.connector.connect(**db_config)
        return conn
    except mysql.connector.Error as err:
        if err.errno == errorcode.ER_ACCESS_DENIED_ERROR:
            print("Something is wrong with your user name or password")
        elif err.errno == errorcode.ER_BAD_DB_ERROR:
            print("Database does not exist")
        else:
            print(f"Database connection error: {err}")
        return None

# --- Database Initializer ---
def init_db():
    print("Attempting to initialize database...")
    conn = get_db_connection()
    if not conn:
        print("Database connection failed. Cannot initialize.")
        return
    
    cursor = conn.cursor()
    try:
        # Use snake_case (crop_name) to match SQL conventions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS crop_listings (
                listing_id INT AUTO_INCREMENT PRIMARY KEY,
                crop_name VARCHAR(100) NOT NULL,
                quantity INT NOT NULL,
                price DECIMAL(10, 2) NOT NULL,
                contact VARCHAR(20) NOT NULL,
                seller_name VARCHAR(100) NOT NULL,
                posted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        print("Table 'crop_listings' checked/created successfully.")
    except mysql.connector.Error as err:
        print(f"Failed to create table: {err}")
    finally:
        cursor.close()
        conn.close()
    print("Database check complete.")

# --- API Endpoints (Routes) ---

# --- Route 1: Serve the main index.html file ---
@app.route('/')
def serve_index():
    # This serves 'index.html' from the same directory as app.py
    return send_from_directory('.', 'index.html')

# --- Route 2: Endpoint to GET all listings ---
@app.route('/api/listings', methods=['GET'])
def get_listings():
    conn = get_db_connection()
    if not conn:
        return jsonify([]), 500 # Send empty list on DB connection failure
    
    cursor = conn.cursor(dictionary=True)
    try:
        # Use snake_case (crop_name) to query the database
        query = "SELECT listing_id, crop_name, quantity, price, contact, posted_at FROM crop_listings"
        cursor.execute(query)
        raw_listings = cursor.fetchall()
        
        # --- FIX: Manually convert Decimal and Timestamp to be JSON-safe ---
        listings = []
        for row in raw_listings:
            # Safely convert price, handling None
            price_val = 0.0
            if row['price'] is not None and isinstance(row['price'], Decimal):
                price_val = float(row['price'])
            
            # Safely convert timestamp, handling None
            posted_at_val = None
            if row['posted_at'] is not None and isinstance(row['posted_at'], datetime):
                posted_at_val = row['posted_at'].isoformat()

            listings.append({
                # Use camelCase (cropName) in the JSON response to match index.html
                'listing_id': row['listing_id'], # <-- ADD THIS ID
                'cropName': row['crop_name'], 
                'quantity': row['quantity'],
                'price': price_val,
                'contact': row['contact'],
                'posted_at': posted_at_val
            })
        # ------------------------------------------------------------------
            
        return jsonify(listings), 200
    except mysql.connector.Error as err:
        # --- ADD LOUDER ERROR LOGGING ---
        print("\n" + "--- !!! DATABASE SELECT ERROR !!! ---")
        print(f"Failed to fetch listings.")
        print(f"MySQL Error: {err}")
        print("--- !!! ------------------------- !!! ---" + "\n")
        # ----------------------------------
        return jsonify([]), 500
    except Exception as e:
        # Catch other errors, like conversion errors
        print("\n" + "--- !!! PYTHON PROCESSING ERROR !!! ---")
        print(f"Failed to process listings.")
        print(f"Error: {e}")
        print("--- !!! ----------------------------- !!! ---" + "\n")
        return jsonify([]), 500
    finally:
        cursor.close()
        conn.close()

# --- Route 3: Endpoint to CREATE a new listing ---
@app.route('/api/listings', methods=['POST'])
def create_listing():
    data = request.json
    
    # --- ADD THIS LINE FOR DEBUGGING ---
    print(f"--- POST request received: {data}")
    # -----------------------------------

    # Use camelCase (cropName) to get data from index.html's JSON
    crop_name = data.get('cropName')
    quantity = data.get('quantity')
    price = data.get('price')
    contact = data.get('contact')
    seller_name = data.get('sellerId') # 'sellerId' from JSON is 'seller_name' in DB

    if not all([crop_name, quantity, price, contact, seller_name]):
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection failed'}), 500
    
    cursor = conn.cursor()
    try:
        # Use snake_case (crop_name, seller_name) for the SQL query
        query = """
            INSERT INTO crop_listings (crop_name, quantity, price, contact, seller_name)
            VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(query, (crop_name, quantity, price, contact, seller_name))
        conn.commit()
        return jsonify({'success': True, 'message': 'Listing created successfully!'}), 201
    except mysql.connector.Error as err:
        conn.rollback()
        # --- MAKE ERROR LOGGING LOUDER ---
        print("\n" + "--- !!! DATABASE INSERT ERROR !!! ---")
        print(f"Failed to insert data: {data}")
        print(f"MySQL Error: {err}")
        print("--- !!! ------------------------- !!! ---" + "\n")
        # -------------------------------------
        return jsonify({'success': False, 'message': f'Database error: {err}'}), 500
    finally:
        cursor.close()
        conn.close()

# --- NEW Route 4: Endpoint to DELETE a listing ---
@app.route('/api/listings/<int:listing_id>', methods=['DELETE'])
def delete_listing(listing_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection failed'}), 500
    
    cursor = conn.cursor()
    try:
        query = "DELETE FROM crop_listings WHERE listing_id = %s"
        cursor.execute(query, (listing_id,))
        conn.commit()
        
        if cursor.rowcount > 0:
            return jsonify({'success': True, 'message': 'Listing deleted.'}), 200
        else:
            return jsonify({'success': False, 'message': 'Listing not found.'}), 404
    except mysql.connector.Error as err:
        conn.rollback()
        print(f"--- !!! DATABASE DELETE ERROR !!! --- \n {err} \n ---")
        return jsonify({'success': False, 'message': f'Database error: {err}'}), 500
    finally:
        cursor.close()
        conn.close()


# --- Run the Server ---
if __name__ == '__main__':
    print("\n" + "--- Starting Krishi Mitra Backend ---")
    # 1. Initialize the database (checks/creates table)
    init_db()
    
    # 2. Print debug info
    db_info = db_config.get('database', 'N/A')
    user_info = db_config.get('user', 'N/A')
    host_info = db_config.get('host', 'N/A')
    print(f"\nDatabase config: {user_info}@{host_info}/{db_info}\n")
    print(f"Starting Flask server at http://127.0.0.1:5000")
    print("---------------------------------------" + "\n")
    
    # 3. Run the app
    # debug=True automatically restarts the server when you save changes.
    app.run(debug=True, port=5000)

