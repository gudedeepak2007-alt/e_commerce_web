
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from database import db, User, Product, Order, OrderItem
from functools import wraps

app = Flask(__name__)

app.config["SECRET_KEY"] = "shopease-secret-key-change-later"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///shop.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(function):
    @wraps(function)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != "admin":
            flash("Admin access required.")
            return redirect(url_for("home"))
        return function(*args, **kwargs)
    return decorated_function


def get_cart_details():
    cart_items = session.get("cart", {})
    items = []
    total = 0

    for product_id, quantity in cart_items.items():
        product = db.session.get(Product, int(product_id))

        if product and quantity > 0:
            subtotal = product.price * quantity
            items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": subtotal
            })
            total += subtotal

    return items, total


@app.route("/")
def home():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    query = Product.query

    if search:
        query = query.filter(Product.name.ilike(f"%{search}%"))

    if category:
        query = query.filter_by(category=category)

    products = query.order_by(Product.id.desc()).all()

    categories = [
        row[0] for row in
        db.session.query(Product.category).distinct().all()
        if row[0]
    ]

    return render_template(
        "index.html",
        products=products,
        categories=categories
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or len(password) < 8:
            flash("Enter valid details. Password must have at least 8 characters.")
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("Email already registered.")
            return redirect(url_for("register"))

        user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
            role="user"
        )

        db.session.add(user)
        db.session.commit()

        flash("Account created successfully. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            flash("Login successful!")

            if user.role == "admin":
                return redirect(url_for("admin"))

            return redirect(url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    session.pop("cart", None)
    flash("You have been logged out.")
    return redirect(url_for("home"))


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = db.get_or_404(Product, product_id)
    return render_template("product.html", product=product)


@app.route("/add-to-cart/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    product = db.get_or_404(Product, product_id)

    try:
        quantity = int(request.form.get("quantity", 1))
    except (ValueError, TypeError):
        flash("Invalid quantity.")
        return redirect(url_for("product_detail", product_id=product.id))

    if quantity < 1:
        flash("Quantity must be at least 1.")
        return redirect(url_for("product_detail", product_id=product.id))

    cart_items = session.get("cart", {})
    current_quantity = int(cart_items.get(str(product_id), 0))

    if current_quantity + quantity > product.stock:
        flash("Not enough stock available.")
        return redirect(url_for("product_detail", product_id=product.id))

    cart_items[str(product_id)] = current_quantity + quantity
    session["cart"] = cart_items
    session.modified = True

    flash("Product added to your cart successfully!")
    return redirect(url_for("cart"))


@app.route("/cart")
def cart():
    items, total = get_cart_details()
    return render_template("cart.html", items=items, total=total)


@app.route("/update-cart/<int:product_id>", methods=["POST"])
def update_cart(product_id):
    product = db.get_or_404(Product, product_id)

    try:
        quantity = int(request.form.get("quantity", 1))
    except (ValueError, TypeError):
        flash("Invalid quantity.")
        return redirect(url_for("cart"))

    cart_items = session.get("cart", {})

    if quantity <= 0:
        cart_items.pop(str(product_id), None)
    elif quantity > product.stock:
        flash("Requested quantity is not available.")
    else:
        cart_items[str(product_id)] = quantity

    session["cart"] = cart_items
    return redirect(url_for("cart"))


@app.route("/remove-from-cart/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart_items = session.get("cart", {})
    cart_items.pop(str(product_id), None)
    session["cart"] = cart_items

    flash("Product removed from cart.")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items, total = get_cart_details()

    if not items:
        flash("Your cart is empty.")
        return redirect(url_for("cart"))

    if request.method == "POST":
        for item in items:
            product = db.session.get(Product, item["product"].id)

            if not product or product.stock < item["quantity"]:
                flash("Some products are no longer available.")
                return redirect(url_for("cart"))

        order = Order(
            user_id=current_user.id,
            total_amount=total,
            status="Pending"
        )

        db.session.add(order)
        db.session.flush()

        for item in items:
            product = db.session.get(Product, item["product"].id)

            order_item = OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=item["quantity"],
                price=product.price
            )

            product.stock -= item["quantity"]
            db.session.add(order_item)

        db.session.commit()
        session["cart"] = {}

        flash("Your order has been placed successfully!")
        return redirect(url_for("orders"))

    return render_template("checkout.html", items=items, total=total)


@app.route("/orders")
@login_required
def orders():
    user_orders = Order.query.filter_by(
        user_id=current_user.id
    ).order_by(Order.created_at.desc()).all()

    return render_template("orders.html", orders=user_orders)


@app.route("/admin")
@admin_required
def admin():
    products = Product.query.order_by(Product.id.desc()).all()
    all_orders = Order.query.order_by(Order.created_at.desc()).all()
    users = User.query.order_by(User.id.desc()).all()

    return render_template(
        "admin.html",
        products=products,
        orders=all_orders,
        users=users
    )


@app.route("/admin/products/add", methods=["GET", "POST"])
@admin_required
def add_product():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        image = request.form.get("image", "").strip()

        try:
            price = float(request.form.get("price", 0))
            stock = int(request.form.get("stock", 0))
        except (ValueError, TypeError):
            flash("Enter valid price and stock values.")
            return redirect(url_for("add_product"))

        if not name or price <= 0 or stock < 0:
            flash("Enter valid product information.")
            return redirect(url_for("add_product"))

        product = Product(
            name=name,
            description=description,
            category=category,
            price=price,
            stock=stock,
            image=image
        )

        db.session.add(product)
        db.session.commit()

        flash("Product added successfully!")
        return redirect(url_for("admin"))

    return render_template("add_product.html")


@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
@admin_required
def edit_product(product_id):
    product = db.get_or_404(Product, product_id)

    if request.method == "POST":
        try:
            price = float(request.form.get("price", 0))
            stock = int(request.form.get("stock", 0))
        except (ValueError, TypeError):
            flash("Enter valid price and stock values.")
            return redirect(url_for("edit_product", product_id=product.id))

        name = request.form.get("name", "").strip()

        if not name or price <= 0 or stock < 0:
            flash("Enter valid product information.")
            return redirect(url_for("edit_product", product_id=product.id))

        product.name = name
        product.description = request.form.get("description", "").strip()
        product.category = request.form.get("category", "").strip()
        product.price = price
        product.stock = stock
        product.image = request.form.get("image", "").strip()

        db.session.commit()

        flash("Product updated successfully!")
        return redirect(url_for("admin"))

    return render_template("edit_product.html", product=product)


@app.route("/admin/products/delete/<int:product_id>", methods=["POST"])
@admin_required
def delete_product(product_id):
    product = db.get_or_404(Product, product_id)

    if OrderItem.query.filter_by(product_id=product.id).first():
        flash("This product has order history and cannot be deleted.")
        return redirect(url_for("admin"))

    db.session.delete(product)
    db.session.commit()

    flash("Product deleted successfully!")
    return redirect(url_for("admin"))


@app.route("/admin/orders/update/<int:order_id>", methods=["POST"])
@admin_required
def update_order_status(order_id):
    order = db.get_or_404(Order, order_id)

    allowed_statuses = [
        "Pending",
        "Processing",
        "Shipped",
        "Delivered",
        "Cancelled"
    ]

    status = request.form.get("status", "")

    if status not in allowed_statuses:
        abort(400)

    if order.status == "Cancelled" and status != "Cancelled":
        flash("Cancelled orders cannot be reopened.")
        return redirect(url_for("admin"))

    if status == "Cancelled" and order.status != "Cancelled":
        for item in order.items:
            product = db.session.get(Product, item.product_id)
            if product:
                product.stock += item.quantity

    order.status = status
    db.session.commit()

    flash("Order status updated successfully!")
    return redirect(url_for("admin"))


@app.cli.command("create-admin")
def create_admin():
    import getpass

    username = input("Admin username: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass.getpass("Admin password (minimum 8 characters): ")

    if not username or not email or len(password) < 8:
        print("Invalid details.")
        return

    if User.query.filter_by(email=email).first():
        print("This email is already registered.")
        return

    admin_user = User(
        username=username,
        email=email,
        password=generate_password_hash(password),
        role="admin"
    )

    db.session.add(admin_user)
    db.session.commit()

    print("Admin account created successfully!")


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=True)
