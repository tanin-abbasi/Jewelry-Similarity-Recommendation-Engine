# This line imports two tools from Python
# dataclasses : a decorator that automatically generates common class methods used mainly to store data.
from dataclasses import dataclass, field 

# It is used in type hints to indicate that a variable can be either a specific type or None.
from typing import Optional

# connecting Python to databases
import pyodbc

# assigns importance (score points) to product attributes
WEIGHTS = { 
    "gold_color": 15, 
    "stone_type": 10, 
    "style": 5
}
# score added when two products are in the same subcategory.
SUBCATEGORY_WEIGHT = 30 

# base score given if products are in the same category.
CATEGORY_BASE_SCORE = 40 

# ID that represents “unisex” gender, used to make gender matching flexible.
UNISEX_VALUE_ID = 18

# Attribute id in Attributes 
ATTR_ID = { 
    "gold_color": 1, 
    "stone_type": 2, 
    "style": 3, 
    "gender": 4, 
    "size": 5
}

# minimum similarity score a product must have to appear in results.
DEFAULT_MIN_SCORE = 40 

# default maximum number of similar products returned.
DEFAULT_TOP_N = 20

# ----------------------------------------------------------------
# Data Structure
#-------------------------------------------------------------------

@dataclass 
class ProductProfile: 
    product_id: int 
    shop_id: int
    category_id: int 
    subcategory_id: int 
    title: str
    weight: float 
    price: int
    main_image: Optional[str]

    # Creates an empty dictionary for attributes by default for every new ProductProfile object.
    # default_factory=dict is used so each product gets its own separate dictionary.
    attributes: dict = field(default_factory=dict)


    # This is a helper method that returns the value of a product attribute.
    # name → attribute name (like "gold_color"). 
    # ATTR_ID[name] → converts name to its ID.
    # self.attributes.get(...) → fetches value from dictionary.
    def attr(self, name:str) -> Optional[int]:   
        return self.attributes.get(ATTR_ID[name])

# This defines the structure of the final output result for a similar-products system.
# It stores information about a product plus its similarity score.
@dataclass 
class SimilarResult: 
    product_id: int 
    shop_id: int 
    title: str 
    weight: float 
    price: int 
    main_image: Optional[str] 

    # similarity score (0–100)
    score: int 

    # list of attributes that matched. 
    matched: list[str] 

    # list of attributes that did NOT match
    not_matched: list[str] 

#-------------------------------------------------------------------
# Database Function (internal)
# -------------------------------------------------------------------

# This function loads a full product profile from the database.
# Queries Products table + main image from ProductsImages.
# If product does not exist → returns None 
# Creates a ProductProfile object with basic product info. 
# Then loads all attributes from ProductAttributes. 
#Stores attributes in a dictionary inside the product
# Returns the complete ProductProfile

# cursor : database cursor used to run SQL queries. 
# ID of the product to load. 
# The function uses the cursor to get product data from the database.
def _load_profile(cursor: pyodbc.Cursor, product_id: int) -> Optional[ProductProfile]: 

    # This SQL query loads the main information of one product from the database.
    # Gets product data from Products. 
    # Uses LEFT JOIN to also get the main image from ProductsImages. 
    # img.is_main = 1 → only the main image. 
    # WHERE p.id = ? → loads only the product with that specific ID. 
    # fetches one product + its main image from DB.
    cursor.execute(
        """
        SELECT
            p.id, 
            p.shop_id, 
            p.category_id, 
            p.subcategory_id, 
            p.title, 
            p.weight, 
            p.price, 
            img.image_url
        FROM Products p 
        LEFT JOIN ProductsImages img 
            ON img.product_id = p.id 
            AND img.is_main = 1 
        WHERE p.id = ?
        """, product_id)
    
    # gets one row (the product data) from the SQL result.
    row = cursor.fetchone() 
    # if product does not exist, return None
    if not row: 
        return None 
    
    # creates a product object using database values.
    # Converts one database row into a Python product object.
    profile = ProductProfile( 
        product_id=row[0], shop_id=row[1], 
        category_id=row[2], subcategory_id=row[3], 
        title=row[4], weight=row[5], price=row[6], 
        main_image=row[7]
    )

    # Executes an SQL query to load all attributes of a specific product from the ProductAttributes table.
    # Used to load product features like color, stone type, style, gender, etc.
    # WHERE product_id = ? means only attributes of that product are fetched.
    cursor.execute(
        """
        SELECT attribute_id, attribute_value_id
        FROM ProductAttributes 
        WHERE product_id = ? 
        """, product_id) 
    

    # Loops through all fetched product attributes and stores them in the product’s attributes dictionary.
    # attr_id → attribute type. 
    # val_id → attribute value
    for attr_id, val_id in cursor.fetchall(): 
        profile.attributes[attr_id] = val_id

    return profile

# This is the function definition (signature) for loading candidate products.
# _load_candidates is a private function (because of _). 
# It takes: cursor: database connection cursor, source: the main product (ProductProfile) we compare against.
# It returns: a list of ProductProfile objects. 
def _load_candidates( 
        cursor: pyodbc.Cursor, 
        source: ProductProfile) -> list[ProductProfile]: 
    cursor.execute(
        """
        SELECT 
            p.id, 
            p.shop_id, 
            p.category_id, 
            p.subcategory_id, 
            p.title, 
            p.weight, 
            p.price, 
            img.image_url
        FROM Products p 
        LEFT JOIN ProductsImages img 
            ON img.product_id = p.id 
            AND img.is_main = 1 
        WHERE p.category_id = ? 
            AND p.id != ? 
        """, source.category_id, source.product_id)
    
    candidates : list[ProductProfile] = [] 
    # Fetches all rows returned from SQL. 
    for row in cursor.fetchall(): 
        # Converts raw database data into a clean Python object.
        # Adds that product into the candidates list.
        candidates.append(ProductProfile(
            product_id=row[0], shop_id=row[1], 
            category_id=row[2], subcategory_id=row[3], 
            title=row[4], weight=row[5], price=row[6], 
            main_image=row[7]
        ))
    if not candidates: 
        return [] 
    
    # Fetch all candidate attributes efficiently in one SQL query.
    # Collects all candidate product IDs into a list.
    ids = [c.product_id for c in candidates] 
    # Creates SQL placeholders.
    placeholders = ','.join("?" * len(ids)) 
    # Loads attributes for all products in one query.
    cursor.execute(f"""
        SELECT product_id, attribute_id, attribute_value_id 
        FROM ProductAttributes 
        WHERE product_id IN ({placeholders})
        """, ids) 

    # Creates an empty dictionary for product attributes.
    attr_map : dict[int, dict] = {}
    # Reads all product attributes from SQL. 
    for prod_id , attr_id, val_id in cursor.fetchall(): 
        # Creates a nested dictionary and stores attributes.
        attr_map.setdefault(prod_id, {})[attr_id] = val_id

    for c in candidates: 
        # Attaches attributes to each candidate product.
        c.attributes = attr_map.get(c.product_id, {})

    return candidates

# -------------------------------------------------------------------
# Scoring logic
# ---------------------------------------------------------------------
def _gender_ok(source: ProductProfile, candidate: ProductProfile) -> bool: 

    # Hard gender filter. 
    # Gets gender values of source and candidate products. 
    sg = source.attr('gender')
    cg = candidate.attr('gender')

    # If gender is missing, they are considered compatible.
    if sg is None or cg is None: 
        return True 
    # If one product is unisex, they are compatible.
    if sg == UNISEX_VALUE_ID or cg == UNISEX_VALUE_ID: 
        return True
    # Otherwise, genders must match exactly. 
    return sg == cg

# Calculate similarity score between two products.
# Main function for product similarity scoring.
def _calculate_score(source : ProductProfile, candidate: ProductProfile) -> tuple[int, list[str], list[str]]:

    # starts score from 40 because category already matches. 
    total = CATEGORY_BASE_SCORE 

    # matched features.
    matched: list[str] = [] 

    # unmatched features.
    not_matched: list[str] = []

    # Check subcategory similarity.
    # Checks whether both products have the same subcategory.
    if source.subcategory_id == candidate.subcategory_id: 

        # If matched, adds 30 score points.
        total += SUBCATEGORY_WEIGHT

        # Stores that subcategory matched.
        matched.append('subcategory') 
    else: 
        # If not matched, stores it in unmatched list.
        not_matched.append('subcategory') 

    # Loops through all attributes
    for attr_name, weight in WEIGHTS.items(): 

        # Gets attribute values from both products.
        src_val = source.attr(attr_name)
        cnd_val = candidate.attr(attr_name)

        # Checks if both values match.
        if src_val is not None and cnd_val is not None and src_val == cnd_val:
            total += weight 
            matched.append(attr_name) 
        else: 
            not_matched.append(attr_name)

    return total, matched, not_matched

#--------------------------------------------------------------
# Public Function - Main recommendation function
# Runs when the user clicks the lens/search-similar button.
# -------------------------------------------------------------

def find_similar_products( 
        # conn : Database connection.
        conn: pyodbc.Connection, 
        # Selected product ID.
        product_id: int, 
        # Maximum number of results.
        top_n: int = DEFAULT_TOP_N,
        # Minimum acceptable similarity score. 
        min_score: int = DEFAULT_MIN_SCORE
        # Sorted list of similar products.
) -> list[SimilarResult]: 
    
    # Creates a database cursor from the connection.
    # execute SQL queries.
    # fetch query results.
    cursor = conn.cursor()

    # Loads the main selected product from database.
    source = _load_profile(cursor, product_id)
    # If product does not exist → returns empty list.
    if source is None: 
        cursor.close() 
        return []
    
    # Loads all same-category candidate products.
    candidates = _load_candidates(cursor, source)
    cursor.close()

    if not candidates:
        return []
    results: list[SimilarResult] = []

    # Loops through all candidates.
    for candidate in candidates: 
        # Skips incompatible genders.
        if not _gender_ok(source, candidate): 
            continue
        # Calculates similarity score.
        score, matched, not_matched = _calculate_score(source, candidate)
        # Removes low-score products. 
        if score < min_score: 
            continue
        # Stores valid similar products.
        results.append(SimilarResult( 
            product_id=candidate.product_id,
            shop_id=candidate.shop_id, 
            title=candidate.title, 
            weight=candidate.weight,
            price=candidate.price, 
            main_image=candidate.main_image, 
            score=score, 
            matched=matched, 
            not_matched=not_matched,
        ))
    # Sorts results by highest score.
    results.sort(key=lambda r : r.score, reverse=True)
    # Returns top similar products only.
    return results[:top_n]