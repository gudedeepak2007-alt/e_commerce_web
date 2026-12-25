
from app import app
from database import db, Product

products = [
    Product(
        name="Wireless Headphones",
        description="Enjoy clear sound and comfortable listening.",
        price=1499,
        category="Electronics",
        stock=20,
        image="https://placehold.co/400x300?text=Headphones"
    ),
    Product(
        name="Smart Watch",
        description="A stylish smartwatch for everyday use.",
        price=2499,
        category="Accessories",
        stock=15,
        image="https://placehold.co/400x300?text=Smart+Watch"
    ),
    Product(
        name="Running Shoes",
        description="Comfortable shoes for daily activities.",
        price=1999,
        category="Fashion",
        stock=25,
        image="https://placehold.co/400x300?text=Running+Shoes"
    ),
    Product(
        name="Bluetooth Speaker",
        description="Portable speaker with powerful sound.",
        price=999,
        category="Electronics",
        stock=30,
        image="https://placehold.co/400x300?text=Speaker"
    ),
    Product(
        name="Laptop Backpack",
        description="A practical backpack for college and travel.",
        price=1299,
        category="Accessories",
        stock=18,
        image="https://placehold.co/400x300?text=Backpack"
    ),
    Product(
        name="Sunglasses",
        description="Modern sunglasses for everyday style.",
        price=799,
        category="Fashion",
        stock=22,
        image="https://placehold.co/400x300?text=Sunglasses"
    )
]

with app.app_context():
    if Product.query.count() == 0:
        db.session.add_all(products)
        db.session.commit()
        print("Sample products added successfully!")
    else:
        print("Products already exist. No duplicates added.")
