from flask import Flask, render_template, request, redirect, url_for, flash, session,jsonify
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "tailored-crochet-local-secret-key"

DATABASE = os.path.join(app.root_path, 'database', 'database.db')


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)

    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    columns = [
        row['name']
        for row in connection.execute("PRAGMA table_info(users)").fetchall()
    ]

    if 'role' not in columns:
        connection.execute("""
            ALTER TABLE users
            ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'
        """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS custom_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            product_type TEXT NOT NULL,
            color TEXT NOT NULL,
            size TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            description TEXT NOT NULL,
            status TEXT DEFAULT 'Pending'
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            image TEXT,
            description TEXT NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'Pending',
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS wishlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            UNIQUE(user_id, product_id)
        )
    """)

    connection.commit()
    connection.close()

@app.route('/')
def home():

    connection = get_db_connection()

    products = connection.execute(
        "SELECT * FROM products ORDER BY id DESC"
    ).fetchall()
    print("PRODUCTS FROM DATABASE:", [dict(product) for product in products])

    connection.close()

    return render_template('index.html', products=products)

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not name or not email or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for('register'))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for('register'))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for('register'))

        password_hash = generate_password_hash(password)

        connection = get_db_connection()

        try:
            connection.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, password_hash)
            )
            connection.commit()
            flash("Registration successful! Please log in.")
            return redirect(url_for('login'))

        except sqlite3.IntegrityError:
            flash("This email is already registered.")

        finally:
            connection.close()

        return redirect(url_for('register'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        connection = get_db_connection()
        user = connection.execute(
        "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        connection.close()

        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']

            flash("Welcome back, " + user['name'] + "!")

            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))

            return redirect(url_for('home'))

        flash("Invalid email or password.")
        return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/custom-order', methods=['POST'])
def custom_order():

    customer_name = request.form.get('customer_name', '').strip()
    customer_email = request.form.get('customer_email', '').strip()
    product_type = request.form.get('product_type', '').strip()
    color = request.form.get('color', '').strip()
    size = request.form.get('size', '').strip()
    description = request.form.get('description', '').strip()

    try:
        quantity = int(request.form.get('quantity', 0))
    except ValueError:
        flash("Please enter a valid quantity.")
        return redirect(url_for('home'))

    if not all([customer_name, customer_email, product_type,
                color, size, description]):
        flash("Please complete all the required fields.")
        return redirect(url_for('home'))

    if quantity < 1 or quantity > 20:
        flash("Quantity must be between 1 and 20.")
        return redirect(url_for('home'))

    connection = get_db_connection()

    connection.execute("""
        INSERT INTO custom_orders
        (customer_name, customer_email, product_type,
         color, size, quantity, description)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (customer_name, customer_email, product_type,
          color, size, quantity, description))

    connection.commit()
    connection.close()

    flash("Your custom order request has been submitted successfully!")

    return redirect(url_for('home'))

@app.route('/admin/dashboard')
def admin_dashboard():

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied. Admin login required.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    # Total Products
    total_products = connection.execute(
        "SELECT COUNT(*) FROM products"
    ).fetchone()[0]

    # Total Customers
    total_customers = connection.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'customer'"
    ).fetchone()[0]

    # Total Product Orders
    total_product_orders = connection.execute(
        "SELECT COUNT(*) FROM orders"
    ).fetchone()[0]

    # Total Orders (Product + Custom)
    total_orders = connection.execute("""
        SELECT
            (SELECT COUNT(*) FROM orders) +
            (SELECT COUNT(*) FROM custom_orders)
    """).fetchone()[0]

    # Pending Orders
    pending_orders = connection.execute("""
        SELECT
            (SELECT COUNT(*) FROM orders WHERE status = 'Pending') +
            (SELECT COUNT(*) FROM custom_orders WHERE status = 'Pending')
    """).fetchone()[0]

    # Completed Orders
    completed_orders = connection.execute("""
        SELECT
            (SELECT COUNT(*) FROM orders WHERE status = 'Completed') +
            (SELECT COUNT(*) FROM custom_orders WHERE status = 'Completed')
    """).fetchone()[0]

    # Total Sales Revenue (Product Purchases)
    total_sales = connection.execute(
        "SELECT COALESCE(SUM(total_amount), 0) FROM orders"
    ).fetchone()[0]

    connection.close()

    return render_template(
        'admin/dashboard.html',
        total_products=total_products,
        total_customers=total_customers,
        total_product_orders=total_product_orders,
        total_orders=total_orders,
        pending_orders=pending_orders,
        completed_orders=completed_orders,
        total_sales=total_sales
    )

@app.route('/admin/store-overview')
def store_overview():

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied. Admin login required.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    total_products = connection.execute(
        "SELECT COUNT(*) FROM products"
    ).fetchone()[0]

    total_customers = connection.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'customer'"
    ).fetchone()[0]

    total_orders = connection.execute("""
        SELECT
            (SELECT COUNT(*) FROM orders) +
            (SELECT COUNT(*) FROM custom_orders)
    """).fetchone()[0]

    total_sales = connection.execute(
        "SELECT COALESCE(SUM(total_amount), 0) FROM orders"
    ).fetchone()[0]

    connection.close()

    return render_template(
        'admin/store_overview.html',
        total_products=total_products,
        total_customers=total_customers,
        total_orders=total_orders,
        total_sales=total_sales
    )

@app.route('/admin/orders')
def admin_orders():

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied. Admin login required.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    # Custom Orders
    orders = connection.execute(
        "SELECT * FROM custom_orders ORDER BY id DESC"
    ).fetchall()

    # Normal Product Orders
    product_orders = connection.execute("""
        SELECT orders.*, users.name AS customer_name,
               users.email AS customer_email
        FROM orders
        JOIN users ON orders.user_id = users.id
        ORDER BY orders.id DESC
    """).fetchall()

    product_order_details = []

    for order in product_orders:

        items = connection.execute("""
            SELECT * FROM order_items
            WHERE order_id = ?
        """, (order['id'],)).fetchall()

        product_order_details.append({
            'order': order,
            'items': items
        })

    connection.close()

    return render_template(
        'admin/orders.html',
        orders=orders,
        product_order_details=product_order_details
    )

@app.route('/admin/update-order/<int:order_id>', methods=['POST'])
def update_order_status(order_id):

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied. Admin login required.")
        return redirect(url_for('login'))

    new_status = request.form.get('status')

    allowed_statuses = ['Pending', 'Accepted', 'Completed', 'Rejected']

    if new_status not in allowed_statuses:
        flash("Invalid order status.")
        return redirect(url_for('admin_orders'))

    connection = get_db_connection()

    connection.execute(
        "UPDATE custom_orders SET status = ? WHERE id = ?",
        (new_status, order_id)
    )

    connection.commit()
    connection.close()

    flash("Order status updated successfully!")

    return redirect(url_for('admin_orders'))

@app.route('/admin/update-product-order/<int:order_id>', methods=['POST'])
def update_product_order_status(order_id):

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied. Admin login required.")
        return redirect(url_for('login'))

    new_status = request.form.get('status')

    if new_status not in ['Pending', 'Accepted', 'Completed', 'Rejected']:
        flash("Invalid order status.")
        return redirect(url_for('admin_orders'))

    connection = get_db_connection()

    connection.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        (new_status, order_id)
    )

    connection.commit()
    connection.close()

    flash("Product order status updated successfully!")

    return redirect(url_for('admin_orders'))


@app.route('/admin/products')
def admin_products():

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied. Admin login required.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    products = connection.execute(
        "SELECT * FROM products ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return render_template('admin/products.html', products=products)


@app.route('/admin/add-product', methods=['POST'])
def add_product():

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied.")
        return redirect(url_for('login'))

    name = request.form.get('name', '').strip()
    category = request.form.get('category', '').strip()
    description = request.form.get('description', '').strip()
    image = request.form.get('image', '').strip()

    try:
        price = float(request.form.get('price', 0))
    except ValueError:
        flash("Enter a valid price.")
        return redirect(url_for('admin_products'))

    if not name or not category or not description or price <= 0:
        flash("Please enter valid product details.")
        return redirect(url_for('admin_products'))

    connection = get_db_connection()

    connection.execute("""
        INSERT INTO products (name, category, price, image, description)
        VALUES (?, ?, ?, ?, ?)
    """, (name, category, price, image, description))

    connection.commit()
    connection.close()

    flash("Product added successfully!")
    return redirect(url_for('admin_products'))


@app.route('/admin/delete-product/<int:product_id>', methods=['POST'])
def delete_product(product_id):

    if 'user_id' not in session or session.get('user_role') != 'admin':
        flash("Access denied.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    connection.execute(
        "DELETE FROM products WHERE id = ?",
        (product_id,)
    )

    connection.commit()
    connection.close()

    flash("Product deleted successfully!")
    return redirect(url_for('admin_products'))

@app.route('/checkout', methods=['POST'])
def checkout():

    if 'user_id' not in session:
        return jsonify({
            "login_required": True
        })

    if session.get('user_role') != 'customer':
        return jsonify({
            "success": False,
            "message": "Only customers can place orders."
        })

    data = request.get_json(silent=True) or {}
    cart_items = data.get('cart', [])

    if not isinstance(cart_items, list) or not cart_items:
        return jsonify({
            "success": False,
            "message": "Your cart is empty."
        })

    connection = get_db_connection()

    try:
        order_products = []
        total_amount = 0

        for item in cart_items:

            name = item.get('name', '').strip()

            try:
                quantity = int(item.get('quantity', 0))
            except (ValueError, TypeError):
                quantity = 0

            if not name or quantity < 1 or quantity > 20:
                return jsonify({
                    "success": False,
                    "message": "Invalid product or quantity."
                })

            product = connection.execute(
                "SELECT * FROM products WHERE name = ?",
                (name,)
            ).fetchone()

            if product is None:
                return jsonify({
                    "success": False,
                    "message": name + " is no longer available."
                })

            price = product['price']
            total_amount += price * quantity

            order_products.append(
                (product['id'], product['name'], price, quantity)
            )

        cursor = connection.execute("""
            INSERT INTO orders (user_id, total_amount)
            VALUES (?, ?)
        """, (session['user_id'], total_amount))

        order_id = cursor.lastrowid

        for product_id, name, price, quantity in order_products:
            connection.execute("""
                INSERT INTO order_items
                (order_id, product_id, product_name, price, quantity)
                VALUES (?, ?, ?, ?, ?)
            """, (order_id, product_id, name, price, quantity))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Order placed successfully! Your Order ID is " + str(order_id)
        })

    except Exception as error:
        connection.rollback()

        print("CHECKOUT ERROR:",error)

        return jsonify({
            "success": False,
            "message": "Unable to place your order. Please try again."
        })

    finally:
        connection.close()

@app.route('/my-orders')
def my_orders():

    if 'user_id' not in session:
        flash("Please log in to view your orders.")
        return redirect(url_for('login'))

    if session.get('user_role') != 'customer':
        return redirect(url_for('admin_dashboard'))

    connection = get_db_connection()

    orders = connection.execute("""
        SELECT * FROM orders
        WHERE user_id = ?
        ORDER BY order_date DESC
    """, (session['user_id'],)).fetchall()

    order_details = []

    for order in orders:
        items = connection.execute("""
            SELECT * FROM order_items
            WHERE order_id = ?
        """, (order['id'],)).fetchall()

        order_details.append({
            'order': order,
            'items': items
        })

    connection.close()

    return render_template(
        'my_orders.html',
        order_details=order_details
    )

@app.route('/profile', methods=['GET', 'POST'])
def profile():

    if 'user_id' not in session:
        flash("Please log in to access your profile.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()

        if not name or not email:
            flash("Name and email are required.")
        else:
            try:
                connection.execute("""
                    UPDATE users
                    SET name = ?, email = ?
                    WHERE id = ?
                """, (name, email, session['user_id']))

                connection.commit()
                session['user_name'] = name
                flash("Profile updated successfully!")

            except sqlite3.IntegrityError:
                flash("This email address is already registered.")

    user = connection.execute(
        "SELECT * FROM users WHERE id = ?",
        (session['user_id'],)
    ).fetchone()

    connection.close()

    return render_template('profile.html', user=user)

@app.route('/change-password', methods=['GET', 'POST'])
def change_password():

    if 'user_id' not in session:
        flash("Please log in first.")
        return redirect(url_for('login'))

    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        connection = get_db_connection()

        user = connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (session['user_id'],)
        ).fetchone()

        if not check_password_hash(user['password_hash'], current_password):
            flash("Current password is incorrect.")

        elif len(new_password) < 8:
            flash("New password must contain at least 8 characters.")

        elif new_password != confirm_password:
            flash("New passwords do not match.")

        else:
            hashed_password = generate_password_hash(new_password)

            connection.execute("""
                UPDATE users
                SET password_hash = ?
                WHERE id = ?
            """, (hashed_password, session['user_id']))

            connection.commit()
            flash("Password changed successfully!")

        connection.close()

    return render_template('change_password.html')

@app.route('/wishlist')
def wishlist():

    if 'user_id' not in session:
        flash("Please log in to view your wishlist.")
        return redirect(url_for('login'))

    if session.get('user_role') != 'customer':
        return redirect(url_for('admin_dashboard'))

    connection = get_db_connection()

    products = connection.execute("""
        SELECT wishlist.id AS wishlist_id,
               products.*
        FROM wishlist
        JOIN products ON wishlist.product_id = products.id
        WHERE wishlist.user_id = ?
    """, (session['user_id'],)).fetchall()

    connection.close()

    return render_template('wishlist.html', products=products)


@app.route('/wishlist/add/<int:product_id>', methods=['POST'])
def add_to_wishlist(product_id):

    if 'user_id' not in session or session.get('user_role') != 'customer':
        flash("Please log in as a customer.")
        return redirect(url_for('login'))

    connection = get_db_connection()

    product = connection.execute(
        "SELECT id FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    if product:
        connection.execute("""
            INSERT OR IGNORE INTO wishlist (user_id, product_id)
            VALUES (?, ?)
        """, (session['user_id'], product_id))

        connection.commit()

    connection.close()

    return redirect(url_for('wishlist'))


@app.route('/wishlist/remove/<int:wishlist_id>', methods=['POST'])
def remove_from_wishlist(wishlist_id):

    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    connection = get_db_connection()

    connection.execute("""
        DELETE FROM wishlist
        WHERE id = ? AND user_id = ?
    """, (wishlist_id, session['user_id']))

    connection.commit()
    connection.close()

    return redirect(url_for('wishlist'))

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for('home'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)