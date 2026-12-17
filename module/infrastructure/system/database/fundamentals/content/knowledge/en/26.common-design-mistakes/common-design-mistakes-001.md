# Storing Multiple Values or Identifier Lists in a Single Column

> **Chapter:** Common Design Mistakes  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexing, connectivity, and data warehouse operations.  
> **Illustrative DBMS:** PostgreSQL.

A table can look tidy when it stores a list of products in a single column such as `'P-101,P-205,P-310'`, stores multiple phone numbers in `phone_numbers` separated by semicolons, or stores a list of IDs as a JSON string. This approach often appears when an application receives an array from the UI and joins its elements into a string to store in the database.

Problems begin when each element in the list needs to be searched, updated, validated, linked to another table, or aggregated independently. The database only sees a single column value; it does not inherently understand that each code inside the string is a separate relationship. Foreign keys, UNIQUE, CHECK, and standard indexes also cannot protect individual elements the way they can when each element is a row.

This lesson analyzes this design mistake, shows when a one-to-many child table or many-to-many junction table is needed, how to use keys and constraints to protect data, how to migrate legacy data safely, and when arrays or JSONB remain appropriate if the list is genuinely part of an aggregate document.

## 1. Learning Objectives

After this lesson, you can:

1. Identify columns containing multiple values or lists of identifiers encoded as strings.
2. Explain issues related to searching, updating, validation, and referential integrity.
3. Distinguish a composite value from an attribute with multiple independent values.
4. Analyze one-to-many and many-to-many relationships to choose an appropriate table structure.
5. Design child tables and junction tables with primary keys, foreign keys, UNIQUE, and CHECK constraints.
6. Understand why repeated columns such as `phone1`, `phone2`, and `phone3` are also signs of a weak design.
7. Write JOIN, EXISTS, GROUP BY, and aggregate queries on normalized data.
8. Choose indexes for child tables and junction tables.
9. Distinguish lists in the UI from storage representation in the database.
10. Know when array or JSONB is an appropriate choice and understand their limitations.
11. Plan data migration from delimiter-separated strings to relational tables.
12. Avoid data loss, duplicate data, and concurrency errors during migration.
13. Evaluate denormalization when backed by performance evidence.
14. Build a design review checklist before deploying a schema to production.

## 2. Identifying the Anti-Pattern: Multiple Elements in One Cell

Suppose a sales system stores a list of product codes on an order:

~~~sql
CREATE TABLE legacy_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    product_codes TEXT NOT NULL
);
~~~

Data:

| order_id | customer_id | product_codes |
|---:|---:|---|
| 1001 | 42 | P-101,P-205,P-310 |
| 1002 | 43 | P-205,P-410 |
| 1003 | 44 | P-101 |

Each `product_codes` cell contains multiple codes. A single `legacy_orders` row therefore represents both an order and a set of order-product relationships at the same time.

If product codes have a `products` table, the database cannot declare a standard foreign key from each code inside the string to `products.product_code`. Nor can it apply UNIQUE or CHECK individually to each element in a natural way.

### 2.1. Common Variants

- Lists of IDs separated by commas, semicolons, or pipes.
- Multiple emails or phone numbers concatenated in a `TEXT` column.
- Role lists such as `'admin,editor,viewer'`.
- JSON strings storing IDs of other rows without foreign key relationships.
- An `items` column containing item codes and quantities joined by special characters.
- Repeated columns `phone1`, `phone2`, `phone3` to cap the number of elements.

Column names or formats differ, but the common flaw is that multiple independent entities or values are crammed into a single attribute.

### 2.2. Not Every Delimited String Is Wrong

A text string such as a display address, description, or note content may contain commas while still being a single text value. The design mistake occurs when the application needs to treat the parts inside the string as distinct members with their own lifecycles and integrity rules, yet the database only stores an unstructured string.

## 3. Why Storing Lists as Strings Causes Problems

### 3.1. Inaccurate Searching

Searching for code `P-10` using:

~~~sql
SELECT *
FROM legacy_orders
WHERE product_codes LIKE '%P-10%';
~~~

can also match `P-101`, `P-100`, or other strings containing that substring. Adding delimiters to the `LIKE` condition is also error-prone when there is whitespace, escape characters, empty values, or inconsistent normalization rules.

### 3.2. Updates Require Parsing and Concatenating Strings

To remove `P-205` from an order, the application must read the string, split elements, remove the code, handle duplicates, and join it back together. Two requests updating the same list concurrently can overwrite each other's changes if there is no proper concurrency control mechanism.

### 3.3. No Referential Integrity for Individual Codes

If `P-999` does not exist in the products table, the database can still accept a string containing that code. When a product is deleted or its code changes, there is no foreign key to detect and handle affected relationships.

### 3.4. Hard to Prevent Duplicate Elements

The string `P-101,P-101,P-205` could be an input error, or it could mean a quantity of two items. Without a clear model, the database cannot enforce a UNIQUE rule or quantity per element.

### 3.5. Hard to Aggregate and Analyze

Questions such as "how many orders contain each product?", "what is the total quantity per product?", or "which customers bought this product?" require splitting strings, type casting, and handling duplicate data. Queries become complex, hard to optimize, and error-prone.

### 3.6. Hard to Control Permissions and History

If each element needs independent authorization, auditing, or updates, a column containing the entire list provides no clear operation boundary. It is difficult to tell which element changed and who changed it.

## 4. Comparing Storage Approaches

| Design | Element Search | Foreign Key per Element | Independent Update | Aggregation / JOIN |
|---|---|---|---|---|
| Delimited string | Hard and prone to false matches | Not directly available | Must split/join strings | Complex |
| Repeated columns | Must check multiple columns | FK can be declared per column, but cumbersome | Hard to extend | Multiple UNION/OR branches |
| Array | Has operators and GIN index | No standard FK per element | Updates the array, not independent like rows | Can unnest; JOIN is more complex |
| JSONB | Has operators and GIN index | No standard FK per internal ID | Updates path/JSON | Can be queried, but requires structure handling |
| Child / junction table | Natural via JOIN/EXISTS | Yes | Yes | Natural and easy to constrain |

Not every array/JSONB column is an anti-pattern. The decision depends on whether each element is an independent relational object or simply part of an aggregate document.

## 5. Distinguishing Composite Values from Multi-Valued Attributes

It is necessary to identify the true nature of the data before splitting tables.

### 5.1. Composite Values

An address may consist of a street number, street, ward, city, and postal code. These components describe the same address. They can be stored in separate columns for searching/filtering, or in a structured type/document if the application handles it as a single unit.

A composite value is not automatically a list of multiple entities.

### 5.2. Multi-Valued Attributes

A customer may have multiple phone numbers. Each number can have a type, verification status, and start and end timestamps. These are multiple values belonging to one customer that may need independent management.

An appropriate model is usually a `customer_phones` table, with each phone number as a row.

### 5.3. Questions to Distinguish

Ask:

- Can each element have its own attributes?
- Does each element need to be validated individually?
- Does it need to reference a row in another table?
- Can one element be added, deleted, or modified without changing the remaining elements?
- Is there a need to search, count, authorize, or keep history for individual elements?

If several answers are yes, consider a one-row-per-element model.

## 6. Why `phone1`, `phone2`, `phone3` Columns Are Also Poor Design

One way to avoid a list string is to create fixed columns:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    phone1 TEXT,
    phone2 TEXT,
    phone3 TEXT
);
~~~

This design still has problems:

- Arbitrary limit on the number of phone numbers; adding a fourth number requires a schema change.
- Cannot create a simple constraint ensuring all columns are non-duplicate.
- Querying a phone number requires writing conditions across multiple columns.
- Each number cannot easily have its own metadata such as type, verification status, or expiration date.
- The same phone number may end up stored in different columns across different rows.

Split into a child table:

~~~sql
CREATE TABLE customer_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    phone_number TEXT NOT NULL,
    phone_type TEXT NOT NULL
        CHECK (phone_type IN ('mobile', 'home', 'work')),
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, phone_number)
);
~~~

Each phone number has its own identity and can be searched and updated independently. If business rules allow the same number to appear multiple times across historical periods, replace the current `UNIQUE` constraint with a rule suited for effective time ranges.

## 7. Choosing the Relational Model by Cardinality

Not every list needs the same kind of table. Determine the cardinality.

### 7.1. One-to-Many (1:N)

One customer has many phone numbers; each phone number belongs to one customer. Place the foreign key in the child table:

~~~sql
CREATE TABLE customer_contacts (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    contact_value TEXT NOT NULL
);
~~~

`customer_contacts.customer_id` points to one customer. One customer can have many contact rows.

### 7.2. Many-to-Many (M:N)

One student can enroll in many courses, and one course has many students. A junction table is needed:

~~~sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL
        REFERENCES students(student_id),
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'enrolled',
    PRIMARY KEY (student_id, course_id)
);
~~~

The `enrollments` table represents the student-course relationship. Attributes belong to the relationship itself, such as enrollment date or study status.

### 7.3. Conversion Diagram from List to Relational

~~~mermaid
flowchart TD
    A["orders.product_codes = 'P-101,P-205,P-310'"] --> B["Split each code into an element"]
    B --> C["Check for invalid codes and data types"]
    C --> D["Create one row per order-product relationship"]
    D --> E["order_items.order_id"]
    D --> F["order_items.product_id"]
    E --> G["PRIMARY KEY / FOREIGN KEY / CHECK"]
    F --> G
~~~

## 8. Designing a Child Table for an Order's Product List

Suppose `orders` and `products` tables already exist:

~~~sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL
);
~~~

The illustrative queries below assume both tables already contain sample data and the referenced keys exist. In a real application, retrieve keys from `INSERT ... RETURNING` or query by business code; do not assume auto-generated IDs will always be a fixed number.

Replace the `product_codes` column with the `order_items` table:

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Each row is one product line on the order. `line_no` identifies the line position within the order; the same product can appear on multiple lines if business rules allow.

### 8.1. Why Use `line_no` Instead of `PRIMARY KEY (order_id, product_id)`?

An order may contain the same product on two separate lines due to promotions, batches, applied prices, or different fulfillment sources. The key `(order_id, line_no)` allows that case.

If business rules dictate that each product may appear only once per order, you can use:

~~~sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_items_product
UNIQUE (order_id, product_id);
~~~

Only add this constraint after confirming the business rule and resolving existing duplicate data.

### 8.2. Why Is `quantity` a Separate Column?

If a string stores `P-101:2,P-205:1`, the application has to parse codes and quantities itself. In the child table, `product_id` and `quantity` are two columns with explicit types and constraints. You can enforce `quantity > 0`, sum total quantities, and update a single line without parsing strings.

### 8.3. Storing the Unit Price at Order Time

Current product prices can change. If an order needs to preserve the finalized price, store a `unit_price` snapshot on `order_items`:

~~~sql
ALTER TABLE order_items
ADD COLUMN unit_price NUMERIC(14, 2)
CHECK (unit_price >= 0);
~~~

The snapshot price is an attribute of the order line at transaction time and should not always be recalculated by joining to the product's current price.

## 9. Querying Normalized Data

### 9.1. Getting Products of an Order

~~~sql
SELECT
    oi.order_id,
    oi.line_no,
    p.product_code,
    p.product_name,
    oi.quantity
FROM order_items AS oi
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = 1001
ORDER BY oi.line_no;
~~~

`JOIN` expresses the relationship clearly without splitting strings.

### 9.2. Finding Orders Containing a Product

~~~sql
SELECT o.order_id, o.customer_id
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS oi
    JOIN products AS p
        ON p.product_id = oi.product_id
    WHERE oi.order_id = o.order_id
      AND p.product_code = 'P-101'
);
~~~

### 9.3. Counting Orders per Product

~~~sql
SELECT
    p.product_id,
    p.product_code,
    p.product_name,
    COUNT(DISTINCT oi.order_id) AS order_count,
    SUM(oi.quantity) AS units_sold
FROM products AS p
LEFT JOIN order_items AS oi
    ON oi.product_id = p.product_id
GROUP BY p.product_id, p.product_code, p.product_name
ORDER BY units_sold DESC NULLS LAST;
~~~

### 9.4. Aggregating Into a String Only for Presentation

If the UI needs to display a list of product codes on one line, you can aggregate at `SELECT` time:

~~~sql
SELECT
    oi.order_id,
    string_agg(p.product_code, ', ' ORDER BY oi.line_no) AS product_list
FROM order_items AS oi
JOIN products AS p
    ON p.product_id = oi.product_id
GROUP BY oi.order_id;
~~~

`string_agg` serves result presentation. The underlying data still resides in individual rows with clear keys and relationships. There is no need to store the aggregated string back as the primary data source.

## 10. Junction Tables for Many-to-Many Relationships

A post has many tags, and a tag can be attached to many posts. You should not store `tag_ids = '3,7,9'` in the posts table if tags need to be managed independently.

~~~sql
CREATE TABLE posts (
    post_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE tags (
    tag_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tag_name TEXT NOT NULL UNIQUE
);

CREATE TABLE post_tags (
    post_id BIGINT NOT NULL
        REFERENCES posts(post_id) ON DELETE CASCADE,
    tag_id BIGINT NOT NULL
        REFERENCES tags(tag_id) ON DELETE RESTRICT,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (post_id, tag_id)
);

CREATE INDEX idx_post_tags_tag_id
ON post_tags(tag_id);
~~~

The composite primary key prevents the same tag from being attached twice to the same post. The reverse index supports finding posts by tag.

### 10.1. Finding Posts by Tag

~~~sql
SELECT p.post_id, p.title
FROM posts AS p
JOIN post_tags AS pt
    ON pt.post_id = p.post_id
JOIN tags AS t
    ON t.tag_id = pt.tag_id
WHERE t.tag_name = 'database';
~~~

### 10.2. Removing a Relationship

~~~sql
DELETE FROM post_tags
WHERE post_id = 100
  AND tag_id = 7;
~~~

This statement only deletes the relationship between the post and the tag. It does not delete the post or the shared tag.

### 10.3. Junction Tables Can Carry Their Own Attributes

A course enrollment relationship can store `enrolled_at`, `status`, `grade`; a group membership relationship can store `joined_at`, `role`. When the relationship has its own data, the junction table becomes an explicit relational entity.

## 11. Data Integrity When Splitting Tables

When each element becomes a row, the database can enforce rules at the right data granularity.

| Rule | Mechanism |
|---|---|
| Every line must have an identity | PRIMARY KEY |
| Line must belong to an existing order | FOREIGN KEY |
| Product must exist | FOREIGN KEY |
| Quantity must be positive | CHECK |
| No duplicate relationship | UNIQUE or composite primary key |
| Required values must not be missing | NOT NULL |
| Handle child rows when parent is deleted | ON DELETE CASCADE/RESTRICT/SET NULL per business rules |

### 11.1. Choosing `ON DELETE` Intentionally

- `CASCADE`: deletes child rows when the parent row is deleted; suitable for dependent data that cannot exist independently.
- `RESTRICT` / `NO ACTION`: prevents deleting the parent row while references remain; suitable when history must be protected.
- `SET NULL`: sets the foreign key to `NULL` if the relationship can become unattached; the column must allow `NULL`.

Orders that have already generated transactions usually need to be retained; do not choose `CASCADE` merely for convenience. In the example, `order_items` depends on the lifecycle of `orders`, while `products` uses `RESTRICT` to prevent deleting products that are still referenced.

### 11.2. Foreign Keys Do Not Automatically Index the Referencing Column

PostgreSQL creates indexes for `PRIMARY KEY` and `UNIQUE`, but does not automatically create an index on the referencing side of every foreign key. Review actual queries and create necessary indexes, for example:

~~~sql
CREATE INDEX idx_order_items_product_id
ON order_items(product_id);
~~~

The primary key `(order_id, line_no)` already supports queries by `order_id` thanks to the leading column of the B-tree index. The `product_id` index supports reverse lookups and certain check/delete operations on referenced products.

### 11.3. Constraints Matter More Than UI Checks

The UI can validate a product before adding it to an order, but other requests, import scripts, or workers can still write data. Foreign keys and `CHECK` constraints in the database protect every write path executed through the database.

## 12. Transactions and Updating Lists

When an order has multiple lines, inserting the lines should usually be executed in the same transaction as the related business operation.

~~~sql
BEGIN;

INSERT INTO orders(customer_id)
VALUES (42)
RETURNING order_id;

-- Assume the returned order_id is 1001.
INSERT INTO order_items(order_id, line_no, product_id, quantity)
VALUES
    (1001, 1, 101, 2),
    (1001, 2, 205, 1);

COMMIT;
~~~

If a `product_id` does not exist, the foreign key causes the operation to fail; the transaction can roll back to avoid leaving the order in a partial state according to business logic.

In the application, use `RETURNING order_id` to retrieve the newly generated key and pass that value into child `INSERT` statements via parameter binding. Do not assume the next ID will be a fixed number.

### 12.1. Avoiding Lost Updates While Still Using List Strings

If two requests read the same old string, each modifies part of it, and then each writes back the entire new string, the later write can overwrite the earlier request's changes. Splitting into child rows enables adding/removing a specific relationship; transactions, unique constraints, and concurrency error handling are still required.

### 12.2. Preventing Duplicate Inserts on Retry

If a client retries after a timeout, an operation to add a row might be sent again. Use an idempotency key or a `UNIQUE` constraint aligned with business rules to detect duplicate operations. Do not rely solely on a `SELECT` check before `INSERT`, because two transactions can check concurrently and both write.

## 13. Querying with `EXISTS`, `IN`, and `JOIN`

Junction tables allow choosing clear query patterns depending on the goal.

Find customers who have at least one order containing a specific product:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    JOIN products AS p ON p.product_id = oi.product_id
    WHERE o.customer_id = c.customer_id
      AND p.product_code = 'P-101'
);
~~~

Get the list of product IDs for an order:

~~~sql
SELECT array_agg(product_id ORDER BY line_no) AS product_ids
FROM order_items
WHERE order_id = 1001;
~~~

Here the array is constructed in the query result to serve an API or UI. The relational source of truth remains the rows in `order_items`.

## 14. Why Not Replace Strings with an Array Column in Every Case?

PostgreSQL supports arrays:

~~~sql
CREATE TABLE order_snapshots (
    order_id BIGINT PRIMARY KEY,
    product_ids BIGINT[] NOT NULL
);
~~~

Elements can be queried:

~~~sql
SELECT order_id
FROM order_snapshots
WHERE product_ids @> ARRAY[101]::BIGINT[];
~~~

A GIN index can be created for certain array operators:

~~~sql
CREATE INDEX idx_order_snapshots_product_ids
ON order_snapshots USING GIN(product_ids);
~~~

The containment operator `@>` in the example query belongs to the group of operators that can leverage a GIN array index with an appropriate operator class. Not every way of writing array conditions, such as `= ANY(array)`, uses the same index access path.

Arrays are useful when the list is a small aggregate value with a stable structure that is read and written together and does not require managing each element as an independent relational entity.

However, arrays do not replace junction tables when individual IDs need standard foreign keys, their own metadata, relationship-level uniqueness, independent updates, auditing, or frequent joins. PostgreSQL does not provide a standard foreign key that automatically applies to each element of an array.

### 14.1. Arrays Are Not a Solution for Every List

A `product_ids` column of type `BIGINT[]` can contain IDs that do not exist in `products`. You could use triggers or application logic to validate them, but you would be rebuilding part of the integrity mechanism that a foreign key on a child table already provides.

### 14.2. When Arrays Are Appropriate

For example, a small configuration such as a set of enabled days of the week, or a set of numeric flags that do not reference an independent table, may fit an array. You still need to specify element types, limits, `NULL` values, and indexes based on actual queries.

## 15. JSONB: Flexible Document or Foreign Key List?

PostgreSQL `JSONB` fits document-like data with flexible structures:

~~~sql
CREATE TABLE device_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id BIGINT NOT NULL,
    payload JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Example payload:

~~~json
{
  "temperature": 28.4,
  "unit": "C",
  "firmware": "2.1.0",
  "measurements": [
    {"channel": "north", "value": 27.9},
    {"channel": "south", "value": 28.7}
  ]
}
~~~

If `payload` is a device event stored as a document and its elements do not require independent FKs or CRUD, `JSONB` can be appropriate.

Conversely, if `payload.product_ids` contains product IDs whose existence the system must guarantee, join against, assign separate permissions to, or update independently, consider a junction table.

### 15.1. JSONB Supports Indexing, Not Automatic Referential Integrity

You can create a GIN index:

~~~sql
CREATE INDEX idx_device_events_payload
ON device_events USING GIN(payload);
~~~

The index makes certain containment/path queries more efficient. It does not automatically create foreign key relationships to individual ID values inside `JSONB`, nor does it automatically enforce uniqueness per relationship element.

### 15.2. Validating JSONB Structure

You can use `CHECK` constraints to protect certain document shapes, such as requiring `payload` to be an object:

~~~sql
ALTER TABLE device_events
ADD CONSTRAINT ck_payload_object
CHECK (jsonb_typeof(payload) = 'object');
~~~

This checks document shape; it does not replace foreign keys or child tables when elements are relational entities.

## 16. Normalization and the 1NF Principle

Relational design generally aims for each attribute in a row to represent a single value from a defined domain, with repeating groups factored out into appropriate relations. This is the practical spirit of First Normal Form (1NF).

1NF should not be interpreted mechanically as a rule that every column may only hold a simple character string. A column can store a date, an address, a JSON document, or a composite data type depending on the model. What matters is whether the elements inside are truly independent relational values that the system must manage individually.

If a column contains a list of product codes and the application frequently has to split each code to join with `products`, then from a business perspective, that list represents a relational group not yet modeled as rows.

### 16.1. Normalization Reduces Update Anomalies

Splitting out a child table helps:

- Add a product to an order without editing a large string.
- Delete a line without reconstructing the entire list.
- Update line metadata without affecting other elements.
- Protect references to products.
- Aggregate quantities and relationships using standard SQL.

### 16.2. Normalization Does Not Mean Splitting Everything Into Separate Tables

There is no need to create a separate table for every string or minor structure. If an attribute is a single value according to business rules and its internal parts do not need independent management, over-splitting can make the schema harder to understand.

The goal is to properly model the entities, attributes, and relationships that need to be managed, not to maximize table count.

## 17. Data Migration Process from Strings to Relational Tables

Migrating from a string column to a child table requires planning. Do not drop the old column immediately after creating the new table.

Suppose a legacy table has `order_id` and `product_codes` formatted like `P-101,P-205`.

### Step 1 — Back Up and Define Rules

First:

- Back up the database and verify that it can be restored.
- Identify the delimiter, encoding, whitespace handling, and case-sensitivity rules.
- Decide whether duplicate tokens represent separate lines, quantities, or erroneous data.
- Determine how to handle empty codes, non-existent codes, and whitespace.
- Determine how the application continues writing during the transition period.

Do not arbitrarily choose a deduplication rule if it could alter quantities or order semantics.

### Step 2 — Find Empty Tokens

~~~sql
SELECT
    o.order_id,
    t.ordinality,
    t.token
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(COALESCE(o.product_codes, ''), ',')
    WITH ORDINALITY AS t(token, ordinality)
WHERE NULLIF(btrim(t.token), '') IS NULL;
~~~

The results must be reviewed. For instance, the string `P-101,,P-205` produces an empty token in the middle; it should not be silently ignored if source reconciliation is needed.

### Step 3 — Find Non-Existent Codes

~~~sql
SELECT
    o.order_id,
    t.ordinality,
    btrim(t.token) AS product_code
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(COALESCE(o.product_codes, ''), ',')
    WITH ORDINALITY AS t(token, ordinality)
WHERE NULLIF(btrim(t.token), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM products AS p
      WHERE p.product_code = btrim(t.token)
  );
~~~

Mismatched codes must be resolved before adding foreign keys. Do not use a `JOIN` in the migration `INSERT` statement and silently drop unmatched tokens without reporting them, as that can quietly lose rows.

### Step 4 — Check for Duplicate Elements

~~~sql
SELECT
    o.order_id,
    btrim(t.token) AS product_code,
    count(*) AS occurrences
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(COALESCE(o.product_codes, ''), ',')
    WITH ORDINALITY AS t(token, ordinality)
WHERE NULLIF(btrim(t.token), '') IS NOT NULL
GROUP BY o.order_id, btrim(t.token)
HAVING count(*) > 1;
~~~

Cross-check against business rules: duplicates may be bad data, or they may represent multiple units of an item. If they represent quantity, convert them intentionally.

### Step 5 — Create the Child Table

This example assumes every `order_id` in `legacy_orders` already has a corresponding row in `orders` and every valid `product_code` exists uniquely in `products`. The `order_items` table uses foreign keys so the database verifies both conditions during loading.

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_order_items_product_id
ON order_items(product_id);
~~~

Choose data types and constraints matching your actual schema. If IDs, parent tables, or code types differ from the example, adjust accordingly.

### Step 6 — Load Data After Resolving Errors

Example converting each token into a row, preserving original position via `WITH ORDINALITY`:

~~~sql
INSERT INTO order_items(order_id, line_no, product_id, quantity)
SELECT
    o.order_id,
    t.ordinality::INTEGER,
    p.product_id,
    1
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(o.product_codes, ',')
    WITH ORDINALITY AS t(token, ordinality)
JOIN products AS p
    ON p.product_code = btrim(t.token)
WHERE NULLIF(btrim(t.token), '') IS NOT NULL;
~~~

The example above assumes each token represents one line with quantity equal to 1 and all tokens have already been validated. If the list contains duplicates, the tokens will become separate rows in their original order; if business rules require merging them into `quantity`, a separate `GROUP BY` rule and reconciliation must be used.

### Step 7 — Reconcile Before Switching the Application

Verify the number of loaded rows per order:

~~~sql
SELECT
    o.order_id,
    cardinality(string_to_array(o.product_codes, ',')) AS legacy_token_count,
    count(oi.line_no) AS migrated_line_count
FROM legacy_orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.product_codes
ORDER BY o.order_id;
~~~

This count is a preliminary check; empty strings, `NULL`, empty tokens, and duplicates need to be handled according to agreed-upon rules. Reconcile individual codes, quantities, total amounts, and anomalous data patterns as well.

### Step 8 — Cut Over Read/Write Flows

A typical rollout workflow includes:

1. Create the new table and backfill historical data.
2. Sync changes occurring during migration (controlled dual-write, CDC, or a maintenance window).
3. Reconcile old and new data.
4. Switch the application to read/write the child table.
5. Monitor errors and business outcomes.
6. Drop the old column only after confirming no dependent consumers remain and having a rollback plan.

Do not run the example migration in production without adapting it to your actual schema, keys, live data, and deployment plan.

## 18. When Should You Use Array or JSONB Instead of a Child Table?

A list may be a component of an aggregate document rather than a relationship to entities requiring independent management.

Array/JSONB may be reasonable when:

- Elements are small, bounded in number, and typically read/written alongside the parent.
- Individual elements do not need separate foreign keys.
- Elements do not need independent updates, auditing, or authorization.
- The structure belongs to an external payload and needs to remain close to its source form.
- Queries primarily fetch the whole document; filtering by elements is a secondary need.
- The system has measured performance and has appropriate indexes.

A child table is usually more appropriate when:

- Each element references another row.
- Elements have their own attributes.
- Per-element uniqueness or constraints are required.
- Frequent `JOIN`, `GROUP BY`, filtering, or pagination by element is needed.
- Multiple requests update distinct elements concurrently.
- Separate auditing, access control, or retention is required.

### 18.1. Decide by Lifecycle, Not by Syntax

The fact that PostgreSQL supports `ANY`, `unnest`, JSON paths, or GIN indexes does not by itself prove array/JSONB is the best model. Look at who owns each element, who updates it, which invariants must hold, and how the data is queried throughout its lifecycle.

## 19. Controlled Denormalization

There can be performance reasons to additionally store an aggregate, cache, or snapshot. For instance, an API might want to return concatenated `product_codes` to reduce client-side processing.

A safer approach:

- The `order_items` table is the canonical data source.
- The aggregated string is generated in a query, view, or cache.
- If storing a snapshot, clearly define update timing and the source of truth.
- Have a rebuild mechanism when source data changes.
- Measure benefits against realistic workloads before maintaining copies.

Do not let an aggregated string become the sole write source if elements require relational integrity. Denormalization should be a measured, verifiable decision with a synchronization path.

## 20. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing `id1,id2,id3` in `TEXT` | No FK per ID | Child table or junction table |
| Searching with `LIKE '%id%'` | False matches on IDs with shared prefixes | `JOIN`/`EXISTS` on keys |
| Using `phone1`, `phone2`, `phone3` | Arbitrary limits, multi-column queries | Phone child table |
| Storing `code:quantity` in a string | Parsing bugs, no `CHECK` | `product_id` and `quantity` columns |
| Using an array for a list of foreign keys | No standard FK per element | Junction table |
| Using `JSONB` to avoid relational design | Hard to enforce uniqueness/FK | Separate relational entities |
| Using a migration `JOIN` and dropping bad tokens | Silent data loss | Report invalid tokens first |
| Deduplicating without consulting business rules | Can lose quantities | Clarify what duplicates mean |
| No PK on a junction table | Duplicate relationships can be inserted | Composite PK/UNIQUE |
| Not indexing child-side FK columns | Queries/parent deletes can be slow | Index according to workload |
| Overwriting the whole list in one `UPDATE` | Lost updates across requests | Child rows, transactions, and constraints |
| Storing aggregated string as canonical source | Hard to reconcile and sync | Store canonical relations, aggregate on read |

## 21. Practice Exercises with Answers

### Exercise 1 — Identifying the Anti-Pattern

The column `product_ids = '12,18,25'` is used to link to the `products` table. What is the main problem?

**Answer:** Multiple product relationships are encoded in a single value; the database cannot enforce standard foreign keys per ID, and join queries have to split the string.

### Exercise 2 — Searching with `LIKE`

Why can the condition `product_ids LIKE '%12%'` return wrong results?

**Answer:** It can match `12`, `120`, or any string containing the substring `12`; it is not an identity-based element comparison.

### Exercise 3 — Phone Numbers

A customer has personal, work, and backup phone numbers. Should you use `phone1`, `phone2`, `phone3` or a child table?

**Answer:** A child table is more suitable if phone numbers can increase/decrease or require separate types, verification, or history.

### Exercise 4 — One-to-Many

An order has many line items, each belonging to exactly one order. Where should the foreign key reside?

**Answer:** In the child table `order_items`, with the `order_id` column referencing `orders.order_id`.

### Exercise 5 — Many-to-Many

A student can take many courses and a course has many students. Which model is needed?

**Answer:** A junction table `enrollments` containing `student_id` and `course_id`, usually using a composite primary key or a surrogate key with `UNIQUE`.

### Exercise 6 — Composite Primary Key

Why is `PRIMARY KEY (post_id, tag_id)` useful in the `post_tags` table?

**Answer:** It prevents the same tag from being attached repeatedly to the same post.

### Exercise 7 — Relationship Metadata

Does the course enrollment date belong to `students`, `courses`, or `enrollments`?

**Answer:** It belongs to `enrollments`, because the enrollment date describes the relationship between a student and a course.

### Exercise 8 — Quantity

How should the string `P-101:3,P-205:1` be modeled?

**Answer:** Each row in `order_items` has separate `product_id` and `quantity` columns, along with `CHECK (quantity > 0)`.

### Exercise 9 — Foreign Key

If product `P-999` does not exist, how can `order_items` prevent that reference?

**Answer:** Foreign key `product_id REFERENCES products(product_id)`.

### Exercise 10 — `ON DELETE`

Should `CASCADE` be used to delete a product from all historical orders?

**Answer:** Usually no. Orders are transaction history; you should prevent deleting referenced products or use an appropriate archiving strategy.

### Exercise 11 — Indexing

Does PostgreSQL automatically create an index on the referencing foreign key column?

**Answer:** No. PK/UNIQUE create indexes on the referenced table; FK columns on the child table need separate indexes if required by the workload.

### Exercise 12 — Arrays

Can `BIGINT[]` be indexed with GIN?

**Answer:** Yes, GIN supports certain array operators; however, GIN does not automatically provide standard foreign keys for individual elements.

### Exercise 13 — JSONB

A device payload contains multiple measurements stored as-is and is usually read as a whole document. Could JSONB be appropriate?

**Answer:** Yes, if the measurements do not need to be managed as independent relational entities and do not require per-element FKs or CRUD.

### Exercise 14 — 1NF

Can we conclude that every `JSONB` column violates 1NF?

**Answer:** Do not draw mechanical conclusions. Consider semantics and how internal parts are managed. The issue covered in this lesson is lists of independent relationships stuffed into a single value.

### Exercise 15 — `string_agg`

Can `string_agg` be used to display a list of products on a single line?

**Answer:** Yes. Aggregate at query time for presentation while keeping source data stored in relational rows.

### Exercise 16 — Migrating Empty Tokens

Before converting strings into a child table, why check for empty tokens?

**Answer:** Strings with consecutive delimiters or leading/trailing delimiters can create empty elements; they must be handled explicitly rather than silently ignored.

### Exercise 17 — Non-Existent Codes

If a migration uses an `INNER JOIN` with `products`, what happens to codes that are not found?

**Answer:** Those tokens are excluded from the `INSERT` result. Therefore, non-existent codes must be queried and resolved before loading, otherwise data is silently lost.

### Exercise 18 — Duplicates

Must two tokens with the same product code always be deduplicated?

**Answer:** No. They might represent quantity or two separate business lines. Their meaning must be confirmed before conversion.

### Exercise 19 — Concurrency

Why is a `SELECT` checking "row does not exist yet" before `INSERT` insufficient to prevent duplicates?

**Answer:** Two concurrent transactions can both observe that the row does not exist and both `INSERT`. `UNIQUE`/`PRIMARY KEY` enforces the invariant in the database.

### Exercise 20 — Denormalization

If an API needs a product list string for display, must that string be stored as the primary source?

**Answer:** No. You can use `string_agg`, a view, or a cache built from the child table; the relational table remains the canonical data source.

## 22. Multi-Valued Column Review Checklist

1. Does a column contain a delimiter-separated list of IDs or codes?
2. Does a column store multiple independent emails, phone numbers, or roles?
3. Are there repeated columns such as `item1`, `item2`, `item3`?
4. Does each element have its own attributes such as `quantity`, `type`, `status`, or `timestamp`?
5. Are foreign keys needed for individual elements?
6. Is duplicate prevention needed per parent and element?
7. Is the relationship one-to-many or many-to-many?
8. Is a child/junction table with PK and FK needed?
9. Was `ON DELETE` chosen according to historical semantics?
10. Have indexes been added for queries in both directions of the relationship?
11. Do queries frequently use `LIKE` or string splitting?
12. Is array/JSONB genuinely an aggregate document or is it hiding relationships?
13. If using JSONB/array, are additional validation and GIN indexes needed?
14. Has the migration checked for empty tokens, invalid codes, and duplicates?
15. Is there agreement on whether duplicates convert to `quantity` or separate lines?
16. Have row counts, individual codes, and total quantities been reconciled?
17. Is there a strategy to sync writes during migration?
18. Have rollback and backup restore been tested?
19. Is aggregated data derived from the canonical source and rebuildable?
20. Have concurrency and retries been tested to avoid lost updates and duplicates?

## 23. Core Takeaways

**If each element in a list needs to be searched, validated, linked, updated, or aggregated independently, model it as a row in a child table or junction table.** A comma-separated string is just text; the database does not treat each token as a keyed relationship.

In PostgreSQL, remember:

- 1:N relationships usually use a foreign key in the child table.
- M:N relationships usually use a junction table with a composite primary key or `UNIQUE`.
- Use `NOT NULL`, `CHECK`, `FOREIGN KEY`, and `UNIQUE` to protect individual elements.
- Create indexes on the referencing side when queries and operations require them.
- Use `JOIN`, `EXISTS`, and `GROUP BY` for searching and aggregation.
- `string_agg` can produce strings for UI display without altering the storage model.
- Array/JSONB suits aggregates or structured payloads when elements do not need independent relational integrity.
- Migrations must check for empty tokens, invalid codes, duplicates, reconciliation, and write synchronization.
- Denormalization should only be applied intentionally, based on measurements, and with a canonical data source.

A good schema helps the database understand each entity and relationship, enforces rules right at the storage layer, and enables the application to query data accurately as the system grows.
