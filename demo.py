import pyodbc
from Similarity_Engine import find_similar_products


conn = pyodbc.connect(
    "DRIVER={SQL Server};"
    "SERVER=YOUR_SERVER;"
    "DATABASE=YOUR_DATABASE;"
    "Trusted_Connection=yes;"
)


results = find_similar_products(
    conn,
    product_id=7
)

for r in results:
    print("-------------------------")
    print("Product:", r.title)
    print("Score:", r.score)
    print("Matched:", r.matched)
    print("Not Matched:", r.not_matched)