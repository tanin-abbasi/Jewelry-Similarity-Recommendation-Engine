# Jewelry-Similarity-Recommendation-Engine

A rule-based jewelry recommendation engine built with Python and SQL Server.

This project finds similar jewelry products based on category, subcategory, and product attributes such as gold color, stone type, and style.

---

# Features

- Rule-based similarity scoring
- Product recommendation system
- SQL Server integration using pyodbc
- Configurable scoring weights
- Hard and soft filtering logic
- Optimized attribute loading
- Similarity score from 0 to 100

---

# Similarity Logic

## Hard Filters

The following conditions must match:

- Category
- Gender compatibility

Products with incompatible gender are excluded completely.

---

## Soft Scoring

| Condition     | Score |
|----------------|-------|
| Category Base  | 40    |
| Subcategory    | 30    |
| Gold Color     | 15    |
| Stone Type     | 10    |
| Style          | 5     |

Maximum score: 100

---

# Project Structure

```text
project/
│
├── similarity_engine.py
├── demo.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

# Database Tables

The engine uses the following tables:

- Products
- ProductsImages
- ProductAttributes
- Attributes
- AttributeValues

---

# Example Usage

```python
results = find_similar_products(
    conn,
    product_id=7
)

for r in results:
    print(r.title, r.score)
```

---

# Example Output

```text
Diamond Ring      95
Classic Necklace  85
Luxury Bracelet   70
```

---
# Technologies Used

- Python
- SQL Server
- pyodbc
- Dataclasses
