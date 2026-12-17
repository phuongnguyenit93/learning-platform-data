# Creating Structures, Loading Sample Data, and Testing Constraint Violations

In this practical exercise, learners build a small retail database using PostgreSQL. The exercise starts with table design, choosing data types, and declaring keys/constraints; next, it loads sample data, runs queries to verify relationships, and intentionally attempts invalid operations. Each failure is traced back to the constraint protecting the data.

The goal is to understand how foundational DBMS components work together: schemas, tables, data types, primary keys, foreign keys, `UNIQUE`, `NOT NULL`, `CHECK`, `DEFAULT`, transactions, and indexes. Learners also practice reading error messages, inspecting system catalogs, and explaining why an operation was rejected.

This lesson uses PostgreSQL and plain SQL so every step can run in `psql` or any compatible PostgreSQL client. Identity syntax, PL/pgSQL, and certain catalog queries may differ in other DBMSs. If using MySQL, SQL Server, or Oracle, translate the corresponding syntax and do not assume all constraint behaviors are identical to PostgreSQL.

## 1. Learning Objectives

After completing this exercise, learners will be able to:

1. Create a schema and tables following a simple relational model.
2. Choose appropriate data types for identifiers, text, monetary amounts, quantities, and timestamps.
3. Declare `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, and `DEFAULT`.
4. Explain single-column keys, composite keys, and one-to-many relationships.
5. Load sample data respecting dependency order across tables.
6. Run `JOIN` and aggregation queries to verify loaded data.
7. Trigger constraint violations intentionally and recognize their corresponding `SQLSTATE` codes.
8. Distinguish syntax errors, data type errors, and data integrity errors.
9. Test `ON DELETE RESTRICT` and `ON DELETE CASCADE` behaviors.
10. Use transactions to ensure related operations commit or roll back together.
11. Inspect constraint and index definitions in PostgreSQL catalogs.
12. Explain the limitations of `CHECK` and identify rules requiring transactions or business-layer handling.

## 2. Context and Data Requirements

An online store needs to store:

- Customers with full name, email, and phone number.
- Products with SKU, name, current price, and stock quantity.
- Orders belonging to a customer.
- Order line items, each referencing a product, quantity, and unit price at purchase time.

Basic business rules:

1. Each customer has a unique identifier.
2. Customer email cannot be blank and cannot be duplicated.
3. Each product has a unique SKU, non-negative price, and non-negative stock.
4. Every order must belong to an existing customer.
5. Order status may only accept values from a defined list.
6. Every line item must belong to an existing order and an existing product.
7. Line item quantity must be greater than 0; unit price at order placement must be non-negative.
8. A product appears only once per order in this simplified model; quantity is stored on that line.
9. Do not delete customers who still have orders or products that are still referenced.
10. Deleting an order deletes the line items belonging directly to that order.

## 3. Relational Model

### 3.1. Tables and Relationships

| Table | Primary Key | Relationship |
|---|---|---|
| `customers` | `customer_id` | A customer has many orders |
| `products` | `product_id` | A product can appear in many order items |
| `orders` | `order_id` | Each order belongs to one customer |
| `order_items` | `(order_id, product_id)` | Each line links one order with one product |

Relationship diagram:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        text full_name
        text email UK
        text phone
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text order_no UK
        text status
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        numeric unit_price
        integer stock_qty
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        bigint product_id PK, FK
        integer quantity
        numeric unit_price_at_order
    }
~~~

### 3.2. Why Does `order_items` Use a Composite Key?

The primary key `(order_id, product_id)` prevents the same product from appearing as two separate lines within the same order. If the business allows multiple lines for the same product with different variants, batches, or discount levels, the model may require a dedicated `order_item_id` and additional distinguishing attributes.

### 3.3. Why Store `unit_price_at_order`?

The `products` table stores the current price. Product prices can change after a customer makes a purchase. Therefore, `order_items` stores a snapshot of the unit price at placement time so historical order totals do not change when catalog prices are updated.

This is an example of storing data in its transactional context. Never recalculate historical order totals by joining to current prices in `products`.

### 3.4. Exercise Scope

This exercise focuses on relational structure and constraints. It does not build full payment processing, discounts, returns, or concurrent stock updates. Multi-table or multi-step rules are identified and discussed in the extension section.

## 4. Environment Setup

### 4.1. Requirements

- A PostgreSQL database where learners have permission to create schemas and tables.
- `psql` or a SQL tool such as pgAdmin, DBeaver, or an equivalent IDE.
- An account with `CREATE` privilege in the test database.

Never run this exercise in a production database or any database containing real data.

### 4.2. Creating the Lab Schema

The complete script below uses a dedicated schema named `db_fundamentals_lab`. To start cleanly from scratch, the script drops this schema if it exists and recreates it. Run this reset only inside a controlled learning database; `DROP SCHEMA CASCADE` deletes every object inside the named schema.

~~~sql
DROP SCHEMA IF EXISTS db_fundamentals_lab CASCADE;

CREATE SCHEMA db_fundamentals_lab;

SET search_path TO db_fundamentals_lab, public;
~~~

If you do not want to drop an existing schema, use a fresh test database or rename the schema throughout the exercise. Never ignore warnings about `CASCADE`.

## 5. Creating Table Structures

### 5.1. `customers` Table

~~~sql
CREATE TABLE db_fundamentals_lab.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers
        PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email
        UNIQUE (email),
    CONSTRAINT ck_customers_full_name_not_blank
        CHECK (BTRIM(full_name) <> '')
);
~~~

Explanation:

- `BIGINT` fits numeric identifiers that may grow over time.
- `IDENTITY` lets PostgreSQL generate values automatically.
- `NOT NULL` mandates full name and email.
- `UNIQUE(email)` prevents two rows from sharing the same email.
- `CHECK` rejects whitespace-only strings.
- `DEFAULT CURRENT_TIMESTAMP` auto-populates creation time if `INSERT` omits `created_at`.

`UNIQUE` on `TEXT` is case-sensitive depending on the active collation and comparison semantics. In production designs, if emails are case-insensitive, normalize emails on write or use an appropriate type/index configuration; a simple `UNIQUE(email)` does not automatically canonicalize casing variants.

### 5.2. `products` Table

~~~sql
CREATE TABLE db_fundamentals_lab.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    stock_qty INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_products
        PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku
        UNIQUE (sku),
    CONSTRAINT ck_products_name_not_blank
        CHECK (BTRIM(product_name) <> ''),
    CONSTRAINT ck_products_price_nonnegative
        CHECK (unit_price >= 0),
    CONSTRAINT ck_products_stock_nonnegative
        CHECK (stock_qty >= 0)
);
~~~

`NUMERIC(12, 2)` stores exact decimals suited for money within the exercise scope. Avoid `REAL` or `DOUBLE PRECISION` for monetary values requiring exact arithmetic.

### 5.3. `orders` Table

~~~sql
CREATE TABLE db_fundamentals_lab.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_no TEXT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'PENDING',
    notes TEXT,

    CONSTRAINT pk_orders
        PRIMARY KEY (order_id),
    CONSTRAINT uq_orders_order_no
        UNIQUE (order_no),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES db_fundamentals_lab.customers (customer_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,
    CONSTRAINT ck_orders_status
        CHECK (status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED'))
);
~~~

Foreign key `fk_orders_customer` requires `customer_id` to exist in `customers`. `ON DELETE RESTRICT` prevents deleting a customer who still has referencing orders.

### 5.4. `order_items` Table

~~~sql
CREATE TABLE db_fundamentals_lab.order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_at_order NUMERIC(12, 2) NOT NULL,

    CONSTRAINT pk_order_items
        PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id)
        REFERENCES db_fundamentals_lab.orders (order_id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id)
        REFERENCES db_fundamentals_lab.products (product_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,
    CONSTRAINT ck_order_items_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price_nonnegative
        CHECK (unit_price_at_order >= 0)
);
~~~

The composite primary key ensures at most one row per `(order_id, product_id)` pair. `ON DELETE CASCADE` on `order_id` means deleting an order deletes its child line items. `ON DELETE RESTRICT` on `product_id` prevents deleting a product used in existing orders.

### 5.5. Creating Indexes for Query Paths

PostgreSQL automatically creates indexes for `PRIMARY KEY` and `UNIQUE` constraints. However, PostgreSQL does not automatically create indexes on the referencing column side of every `FOREIGN KEY`. We create indexes for queries frequently filtering by customer and product:

~~~sql
CREATE INDEX idx_orders_customer_id
    ON db_fundamentals_lab.orders (customer_id);

CREATE INDEX idx_order_items_product_id
    ON db_fundamentals_lab.order_items (product_id);
~~~

The composite key `(order_id, product_id)` already creates an index leading with `order_id`, supporting queries filtered by `order_id`. A separate index on `product_id` supports finding orders containing a specific product.

### 5.6. Creating an Order Summary View

~~~sql
CREATE VIEW db_fundamentals_lab.v_order_summary AS
SELECT
    o.order_id,
    o.order_no,
    c.customer_id,
    c.full_name AS customer_name,
    o.ordered_at,
    o.status,
    COALESCE(SUM(oi.quantity * oi.unit_price_at_order), 0)::NUMERIC(14, 2)
        AS total_amount,
    COALESCE(SUM(oi.quantity), 0)::BIGINT AS total_items
FROM db_fundamentals_lab.orders AS o
JOIN db_fundamentals_lab.customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN db_fundamentals_lab.order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_no,
    c.customer_id,
    c.full_name,
    o.ordered_at,
    o.status;
~~~

The view does not persist a duplicate copy of order totals; it computes them from line items at query time. `COALESCE` returns `0` for orders with no line items yet.

## 6. Loading Sample Data

### 6.1. Loading Customers

~~~sql
INSERT INTO db_fundamentals_lab.customers
    (full_name, email, phone)
VALUES
    ('Nguyen An', 'an@example.test', '0901000001'),
    ('Tran Binh', 'binh@example.test', '0901000002'),
    ('Le Chi', 'chi@example.test', NULL);
~~~

Phone number is optional, so `NULL` is allowed. Email is mandatory because it is declared `NOT NULL`.

### 6.2. Loading Products

~~~sql
INSERT INTO db_fundamentals_lab.products
    (sku, product_name, unit_price, stock_qty)
VALUES
    ('KB-001', 'Ban phim co', 650000.00, 25),
    ('MS-001', 'Chuot khong day', 250000.00, 40),
    ('MN-001', 'Man hinh 24 inch', 3200000.00, 12),
    ('CB-001', 'Cap USB-C', 90000.00, 100);
~~~

### 6.3. Loading Orders

Do not guess `customer_id`; look up the customer using the known email:

~~~sql
INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-2026-001', customer_id, 'PAID', 'Da thanh toan'
FROM db_fundamentals_lab.customers
WHERE email = 'an@example.test';

INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-2026-002', customer_id, 'PENDING', 'Cho xac nhan'
FROM db_fundamentals_lab.customers
WHERE email = 'binh@example.test';

INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-2026-003', customer_id, 'SHIPPED', 'Dang giao hang'
FROM db_fundamentals_lab.customers
WHERE email = 'an@example.test';
~~~

### 6.4. Loading Order Items

Line items join on `order_no` and `SKU` to look up DBMS-generated keys:

~~~sql
INSERT INTO db_fundamentals_lab.order_items
    (order_id, product_id, quantity, unit_price_at_order)
SELECT o.order_id, p.product_id, v.quantity, v.price
FROM (
    VALUES
        ('ORD-2026-001', 'KB-001', 1, 650000.00),
        ('ORD-2026-001', 'MS-001', 2, 250000.00),
        ('ORD-2026-001', 'MN-001', 1, 3200000.00),
        ('ORD-2026-002', 'CB-001', 3, 90000.00),
        ('ORD-2026-003', 'MS-001', 1, 240000.00)
) AS v(order_no, sku, quantity, price)
JOIN db_fundamentals_lab.orders AS o
    ON o.order_no = v.order_no
JOIN db_fundamentals_lab.products AS p
    ON p.sku = v.sku;
~~~

Note that order `ORD-2026-003` has a unit price at purchase time of `240,000`, whereas the current price of `MS-001` is `250,000`. This illustrates why historical unit prices live in `order_items`.

### 6.5. Verifying Row Counts

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM db_fundamentals_lab.customers
UNION ALL
SELECT 'products', COUNT(*)
FROM db_fundamentals_lab.products
UNION ALL
SELECT 'orders', COUNT(*)
FROM db_fundamentals_lab.orders
UNION ALL
SELECT 'order_items', COUNT(*)
FROM db_fundamentals_lab.order_items
ORDER BY table_name;
~~~

Expected result:

| table_name | row_count |
|---|---:|
| customers | 3 |
| order_items | 5 |
| orders | 3 |
| products | 4 |

If any count differs, inspect `INSERT` errors and verify whether the `JOIN` conditions matched the right customer, order, and SKU.

## 7. Querying to Verify Data

### 7.1. Viewing Customers and Orders

~~~sql
SELECT
    c.customer_id,
    c.full_name,
    c.email,
    o.order_no,
    o.status
FROM db_fundamentals_lab.customers AS c
LEFT JOIN db_fundamentals_lab.orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_no;
~~~

`LEFT JOIN` includes customers who have not placed any orders yet. Using `INNER JOIN` would exclude customers with zero orders.

### 7.2. Viewing Line Item Details

~~~sql
SELECT
    o.order_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_at_order,
    oi.quantity * oi.unit_price_at_order AS line_total
FROM db_fundamentals_lab.order_items AS oi
JOIN db_fundamentals_lab.orders AS o
    ON o.order_id = oi.order_id
JOIN db_fundamentals_lab.products AS p
    ON p.product_id = oi.product_id
ORDER BY o.order_no, p.sku;
~~~

### 7.3. Viewing Order Totals

~~~sql
SELECT
    order_no,
    customer_name,
    status,
    total_items,
    total_amount
FROM db_fundamentals_lab.v_order_summary
ORDER BY order_no;
~~~

Expected result:

| order_no | customer_name | status | total_items | total_amount |
|---|---|---|---:|---:|
| ORD-2026-001 | Nguyen An | PAID | 4 | 4350000.00 |
| ORD-2026-002 | Tran Binh | PENDING | 3 | 270000.00 |
| ORD-2026-003 | Nguyen An | SHIPPED | 1 | 240000.00 |

### 7.4. Total Revenue by Status

~~~sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM db_fundamentals_lab.v_order_summary
GROUP BY status
ORDER BY status;
~~~

This calculates total order value by current status in the sample data. In production systems, explicitly define which statuses count as recognized revenue; never treat `PENDING` or `CANCELLED` as revenue by default.

### 7.5. Checking for Line Items Missing an Order or Product

With foreign keys enabled, the following query must return 0 rows:

~~~sql
SELECT oi.*
FROM db_fundamentals_lab.order_items AS oi
LEFT JOIN db_fundamentals_lab.orders AS o
    ON o.order_id = oi.order_id
LEFT JOIN db_fundamentals_lab.products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id IS NULL
   OR p.product_id IS NULL;
~~~

If this query returns rows, investigate whether constraints were disabled, data was loaded via a mechanism bypassing constraints, or the schema differs from the design.

## 8. Testing Constraint Violations

### 8.1. Running Error Tests Safely

In PostgreSQL, a SQL error inside a transaction marks the transaction as aborted; it must roll back before proceeding. To run multiple tests sequentially and verify expected errors, this lesson uses a PL/pgSQL `DO` block with an inner `EXCEPTION` block. The inner block acts as a subtransaction: failing statements roll back within that block while subsequent tests continue running.

Each test below catches only the specific expected error type. If the `INSERT` unexpectedly succeeds or raises a different error, the test fails and requires investigation.

### 8.2. `UNIQUE` Violation – Duplicate Email

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.customers (full_name, email)
        VALUES ('Khach hang trung email', 'an@example.test');

        RAISE EXCEPTION 'TEST FAILED: email duplicate was accepted';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate email was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. The `SQLSTATE` for `unique_violation` is `23505`. Constraint `uq_customers_email` prevents creating two customers with the same email.

### 8.3. `NOT NULL` Violation – Missing Email

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.customers (full_name)
        VALUES ('Khach hang thieu email');

        RAISE EXCEPTION 'TEST FAILED: NULL email was accepted';
    EXCEPTION
        WHEN not_null_violation THEN
            RAISE NOTICE 'PASS: missing email was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. `SQLSTATE` is `23502`. `NOT NULL` differs from `CHECK`: it forbids SQL `NULL`, whereas `CHECK` evaluates an expression against supplied values.

### 8.4. `CHECK` Violation – Negative Product Price

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.products
            (sku, product_name, unit_price, stock_qty)
        VALUES
            ('BAD-PRICE', 'Gia khong hop le', -100.00, 1);

        RAISE EXCEPTION 'TEST FAILED: negative price was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: negative price was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. `SQLSTATE` is `23514`. `ck_products_price_nonnegative` ensures `unit_price` is non-negative.

### 8.5. `CHECK` Violation – Zero Quantity

~~~sql
DO $lab$
DECLARE
    v_order_id BIGINT;
    v_product_id BIGINT;
BEGIN
    SELECT order_id INTO v_order_id
    FROM db_fundamentals_lab.orders
    WHERE order_no = 'ORD-2026-001';

    SELECT product_id INTO v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'CB-001';

    BEGIN
        INSERT INTO db_fundamentals_lab.order_items
            (order_id, product_id, quantity, unit_price_at_order)
        VALUES
            (v_order_id, v_product_id, 0, 90000.00);

        RAISE EXCEPTION 'TEST FAILED: zero quantity was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: zero quantity was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. `ck_order_items_quantity_positive` requires `quantity > 0`.

### 8.6. `FOREIGN KEY` Violation – Order Referencing Non-Existent Customer

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.orders
            (order_no, customer_id, status)
        VALUES
            ('ORD-BAD-CUSTOMER', 999999999, 'PENDING');

        RAISE EXCEPTION 'TEST FAILED: unknown customer was accepted';
    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: unknown customer was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. `SQLSTATE` is `23503`. `fk_orders_customer` requires `customer_id` to exist in `customers`.

### 8.7. `CHECK` Violation – Invalid Order Status

~~~sql
DO $lab$
DECLARE
    v_customer_id BIGINT;
BEGIN
    SELECT customer_id INTO v_customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'an@example.test';

    BEGIN
        INSERT INTO db_fundamentals_lab.orders
            (order_no, customer_id, status)
        VALUES
            ('ORD-BAD-STATUS', v_customer_id, 'DELIVERED_NOW');

        RAISE EXCEPTION 'TEST FAILED: unknown order status was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: unknown order status was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. `ck_orders_status` permits only `PENDING`, `PAID`, `SHIPPED`, or `CANCELLED`.

### 8.8. Composite Primary Key Violation – Duplicate Line Item

~~~sql
DO $lab$
DECLARE
    v_order_id BIGINT;
    v_product_id BIGINT;
BEGIN
    SELECT order_id INTO v_order_id
    FROM db_fundamentals_lab.orders
    WHERE order_no = 'ORD-2026-001';

    SELECT product_id INTO v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'KB-001';

    BEGIN
        INSERT INTO db_fundamentals_lab.order_items
            (order_id, product_id, quantity, unit_price_at_order)
        VALUES
            (v_order_id, v_product_id, 2, 650000.00);

        RAISE EXCEPTION 'TEST FAILED: duplicate order/product pair was accepted';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate composite key was rejected';
    END;
END
$lab$;
~~~

Expected result: `NOTICE PASS`. The `(order_id, product_id)` pair already exists, so composite primary key `pk_order_items` rejects the second line.

### 8.9. `UNIQUE` Violation – Duplicate SKU

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.products
            (sku, product_name, unit_price, stock_qty)
        VALUES
            ('KB-001', 'Ban phim khac', 500000.00, 5);

        RAISE EXCEPTION 'TEST FAILED: duplicate SKU was accepted';
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'PASS: duplicate SKU was rejected';
    END;
END
$lab$;
~~~

### 8.10. `CHECK` Violation – Whitespace-Only Name

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.customers (full_name, email)
        VALUES ('   ', 'blank-name@example.test');

        RAISE EXCEPTION 'TEST FAILED: blank name was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: blank name was rejected';
    END;
END
$lab$;
~~~

### 8.11. `CHECK` Violation – Negative Stock

~~~sql
DO $lab$
BEGIN
    BEGIN
        INSERT INTO db_fundamentals_lab.products
            (sku, product_name, unit_price, stock_qty)
        VALUES
            ('BAD-STOCK', 'Ton kho am', 1000.00, -1);

        RAISE EXCEPTION 'TEST FAILED: negative stock was accepted';
    EXCEPTION
        WHEN check_violation THEN
            RAISE NOTICE 'PASS: negative stock was rejected';
    END;
END
$lab$;
~~~

## 9. Testing Foreign Key Delete Behaviors

### 9.1. Cannot Delete a Customer Who Has Orders

Foreign key `orders.customer_id` uses `ON DELETE RESTRICT`. The following test must be rejected:

~~~sql
DO $lab$
DECLARE
    v_customer_id BIGINT;
BEGIN
    SELECT customer_id INTO v_customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'an@example.test';

    BEGIN
        DELETE FROM db_fundamentals_lab.customers
        WHERE customer_id = v_customer_id;

        RAISE EXCEPTION 'TEST FAILED: customer with orders was deleted';
    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: customer with orders cannot be deleted';
    END;
END
$lab$;
~~~

The customer remains in the table. If a customer must be deleted, the business must decide how to handle related orders; never auto-delete order history merely to make `DELETE` succeed.

### 9.2. Deleting an Order Deletes Its Line Items

To test `ON DELETE CASCADE`, create a dedicated test order, insert a line item, and then delete the order. Use separate variables for the customer key and order key to avoid confusion:

~~~sql
DO $lab$
DECLARE
    v_customer_id BIGINT;
    v_order_id BIGINT;
    v_product_id BIGINT;
    v_remaining_items BIGINT;
BEGIN
    SELECT customer_id INTO STRICT v_customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'chi@example.test';

    INSERT INTO db_fundamentals_lab.orders
        (order_no, customer_id, status)
    VALUES
        ('ORD-CASCADE-TEST-2', v_customer_id, 'PENDING')
    RETURNING order_id INTO v_order_id;

    SELECT product_id INTO STRICT v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'CB-001';

    INSERT INTO db_fundamentals_lab.order_items
        (order_id, product_id, quantity, unit_price_at_order)
    VALUES
        (v_order_id, v_product_id, 1, 90000.00);

    DELETE FROM db_fundamentals_lab.orders
    WHERE order_id = v_order_id;

    SELECT COUNT(*) INTO v_remaining_items
    FROM db_fundamentals_lab.order_items
    WHERE order_id = v_order_id;

    IF v_remaining_items <> 0 THEN
        RAISE EXCEPTION 'TEST FAILED: child rows remain after deleting order';
    END IF;

    RAISE NOTICE 'PASS: child rows were deleted by ON DELETE CASCADE';
END
$lab$;
~~~

After running the test, querying `order_items` for the created `order_id` yields zero rows. In production applications, deleting orders and handling line items must obey business retention and audit policies.

### 9.3. Cannot Delete a Referenced Product

~~~sql
DO $lab$
DECLARE
    v_product_id BIGINT;
BEGIN
    SELECT product_id INTO v_product_id
    FROM db_fundamentals_lab.products
    WHERE sku = 'KB-001';

    BEGIN
        DELETE FROM db_fundamentals_lab.products
        WHERE product_id = v_product_id;

        RAISE EXCEPTION 'TEST FAILED: referenced product was deleted';
    EXCEPTION
        WHEN foreign_key_violation THEN
            RAISE NOTICE 'PASS: referenced product cannot be deleted';
    END;
END
$lab$;
~~~

## 10. Understanding `NULL`, `UNIQUE`, and `CHECK` Correctly

### 10.1. `NULL` Is Not an Empty String

- `NULL` represents an absent or unknown value according to column semantics.
- An empty string `''` is a text value of length 0.
- A whitespace-only string is still a text value.

In this schema, `phone` allows `NULL`; `full_name` disallows `NULL`, and `CHECK` rejects whitespace-only strings.

### 10.2. `UNIQUE` and `NULL`

In PostgreSQL, `UNIQUE` by default treats `NULL` values as distinct, so a nullable column can hold multiple `NULL`s. Starting in PostgreSQL 15, if the business wants `NULL`s treated as duplicates, you can declare `UNIQUE NULLS NOT DISTINCT`. Syntax and support vary by version; never apply it mechanically to other DBMSs.

`email` in this exercise is both `NOT NULL` and `UNIQUE`, so the multiple-`NULL` rule does not apply here.

### 10.3. `CHECK` Can Accept `UNKNOWN`

`CHECK` rejects rows only when the expression evaluates to `FALSE`. If the expression evaluates to `UNKNOWN` because an operand is `NULL`, PostgreSQL considers the `CHECK` satisfied. Therefore `quantity` is declared both `NOT NULL` and `CHECK (quantity > 0)`; `CHECK` alone is insufficient to forbid `NULL`.

### 10.4. `CHECK` Does Not Replace `FOREIGN KEY`

`CHECK` suits single-row checks such as non-negative prices or positive quantities. It is not the mechanism to guarantee a `customer_id` exists in another table; that requires `FOREIGN KEY`.

A `CHECK` should also not be used to verify stock in `products` when inserting into `order_items`. The rule `quantity <= stock_qty` depends on another table and can change concurrently; it requires a transaction with appropriate locking/concurrency control, a carefully designed trigger, or appropriate business logic.

## 11. Practicing Transactions with Multiple Related Operations

### 11.1. Creating an Order and Line Items in the Same Transaction

An order should not commit if its required line items fail to write. Group the operations in a transaction:

~~~sql
BEGIN;

INSERT INTO db_fundamentals_lab.orders
    (order_no, customer_id, status, notes)
SELECT
    'ORD-TX-001', customer_id, 'PENDING', 'Tao trong transaction'
FROM db_fundamentals_lab.customers
WHERE email = 'chi@example.test';

INSERT INTO db_fundamentals_lab.order_items
    (order_id, product_id, quantity, unit_price_at_order)
SELECT
    o.order_id, p.product_id, 2, p.unit_price
FROM db_fundamentals_lab.orders AS o
CROSS JOIN db_fundamentals_lab.products AS p
WHERE o.order_no = 'ORD-TX-001'
  AND p.sku = 'MS-001';

COMMIT;
~~~

If adding the line item errors, the transaction enters an aborted state and requires `ROLLBACK`. The newly inserted order is then undone as well. In applications, verify that every `INSERT`/`UPDATE` affects the expected row count before calling `COMMIT`.

### 11.2. Testing `ROLLBACK`

~~~sql
SELECT sku, stock_qty
FROM db_fundamentals_lab.products
WHERE sku = 'KB-001';

BEGIN;

UPDATE db_fundamentals_lab.products
SET stock_qty = stock_qty - 1
WHERE sku = 'KB-001'
  AND stock_qty > 0;

SELECT sku, stock_qty
FROM db_fundamentals_lab.products
WHERE sku = 'KB-001';

ROLLBACK;

SELECT sku, stock_qty
FROM db_fundamentals_lab.products
WHERE sku = 'KB-001';
~~~

`stock_qty` after `ROLLBACK` must return to its pre-transaction value. This demonstrates that uncommitted changes can be reverted.

### 11.3. Updating Inventory Safely Under Concurrent Requests

When multiple transactions buy the same product simultaneously, reading stock and updating it separately risks a race condition. Use a single conditional `UPDATE`:

~~~sql
UPDATE db_fundamentals_lab.products
SET stock_qty = stock_qty - 2
WHERE sku = 'KB-001'
  AND stock_qty >= 2
RETURNING product_id, stock_qty;
~~~

If one row is returned, two units were deducted. If zero rows are returned, either the SKU does not exist or stock is insufficient; the application should distinguish these two cases if needed. When this runs as part of order creation, it must sit inside the same transaction as writing `orders` and `order_items`. If any step fails, roll back everything.

This conditional update pattern lets the DBMS evaluate and modify inventory in one atomic statement. For more complex flows, lock rows via `SELECT ... FOR UPDATE` and execute subsequent steps inside the transaction.

## 12. Inspecting Structures and Constraints in PostgreSQL

### 12.1. Viewing Columns and Data Types

~~~sql
SELECT
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default,
    is_identity,
    identity_generation
FROM information_schema.columns
WHERE table_schema = 'db_fundamentals_lab'
ORDER BY table_name, ordinal_position;
~~~

Observe which columns are `NOT NULL`, which are nullable, and which have `DEFAULT`/identity generation.

### 12.2. Viewing Constraint Definitions

~~~sql
SELECT
    t.relname AS table_name,
    c.conname AS constraint_name,
    CASE c.contype
        WHEN 'p' THEN 'PRIMARY KEY'
        WHEN 'f' THEN 'FOREIGN KEY'
        WHEN 'u' THEN 'UNIQUE'
        WHEN 'c' THEN 'CHECK'
        WHEN 'x' THEN 'EXCLUSION'
        ELSE c.contype::TEXT
    END AS constraint_type,
    pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint AS c
JOIN pg_class AS t
    ON t.oid = c.conrelid
JOIN pg_namespace AS n
    ON n.oid = t.relnamespace
WHERE n.nspname = 'db_fundamentals_lab'
ORDER BY t.relname, c.conname;
~~~

Common `contype` codes in PostgreSQL: `p` for primary key, `f` for foreign key, `u` for unique, `c` for check, and `x` for exclusion constraint.

### 12.3. Viewing Indexes

~~~sql
SELECT
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'db_fundamentals_lab'
ORDER BY tablename, indexname;
~~~

Identify which indexes were created automatically by `PRIMARY KEY`/`UNIQUE` and which were created explicitly for foreign keys or query patterns.

### 12.4. Observing Query Plans

~~~sql
EXPLAIN
SELECT order_id, order_no, status
FROM db_fundamentals_lab.orders
WHERE customer_id = (
    SELECT customer_id
    FROM db_fundamentals_lab.customers
    WHERE email = 'an@example.test'
);
~~~

`EXPLAIN` shows the estimated plan. On tiny sample tables, PostgreSQL may choose a sequential scan instead of an index scan because reading the whole table is cheaper; that does not mean the index is useless. Use sufficiently large data and `EXPLAIN (ANALYZE, BUFFERS)` in a test environment to compare actual costs. `EXPLAIN ANALYZE` executes the statement; be especially careful with `UPDATE`/`DELETE`.

## 13. Reading Errors and Troubleshooting in the Lab

| SQLSTATE | PostgreSQL Error Name | Common Cause in Lab |
|---|---|---|
| `23502` | `not_null_violation` | Omitting mandatory `email` or `quantity` |
| `23503` | `foreign_key_violation` | Referencing non-existent customer/order/product or deleting referenced row |
| `23505` | `unique_violation` | Duplicate `email`, `SKU`, `order_no`, or composite key |
| `23514` | `check_violation` | Negative price, negative stock, non-positive quantity, or invalid status |
| `22P02` | `invalid_text_representation` | Casting invalid string to numeric/boolean type |
| `22003` | `numeric_value_out_of_range` | Value exceeds declared numeric precision/scale |

When encountering an error:

1. Read the `SQLSTATE` and constraint name in the error message.
2. Identify the affected table/column or row.
3. Check the input data and business rules.
4. Never delete constraints simply to make an `INSERT` pass.
5. Fix the data or statement and rerun inside a clean transaction.
6. If a transaction is aborted, `ROLLBACK` before continuing.

Error message text can vary across versions, drivers, and tools. `SQLSTATE` is a much more stable code for applications to classify error conditions.

## 14. Extension Exercises

Complete the following tasks inside schema `db_fundamentals_lab`:

1. Add a `categories` table with `category_id` as `PRIMARY KEY` and `category_name` as `UNIQUE`, `NOT NULL`.
2. Add `category_id` to `products` as a `FOREIGN KEY` referencing `categories`. Choose an appropriate `ON DELETE` behavior and explain why.
3. Insert a category named `'Phu kien'` and assign it to products `KB-001`, `MS-001`, and `CB-001`.
4. Write a query listing each category, product count, and total stock quantity.
5. Attempt to insert two categories with the same name and explain the error.
6. Attempt to delete a category that still has products and observe the foreign key behavior.
7. Create a product omitting `stock_qty` to verify `DEFAULT 0`.
8. Create a customer with `phone` set to `NULL` and confirm `INSERT` succeeds.
9. Write a query finding customers who have no orders.
10. Write a query finding products that have never appeared in `order_items`.
11. Update the price of `MS-001` and verify whether the historical total of `ORD-2026-003` changes.
12. Design a transaction to create an order, insert line items, and deduct inventory; if stock is insufficient, the entire operation must roll back.

### Verification Hints

- `PRIMARY KEY` and `UNIQUE` prevent duplicate IDs/category names.
- `FOREIGN KEY` prevents products from referencing non-existent categories.
- `ON DELETE RESTRICT` protects categories currently in use.
- `DEFAULT 0` applies when `INSERT` omits `stock_qty`.
- `phone NULL` is valid because the column is not declared `NOT NULL`.
- `LEFT JOIN` combined with `IS NULL` finds entities with no related rows.
- `unit_price_at_order` preserves historical prices when `products.unit_price` changes.
- The transaction must verify the affected row count of the inventory `UPDATE` before `COMMIT`.

## 15. Self-Check Questions and Answers

### Question 1. Why does `customers.customer_id` need a `PRIMARY KEY`?

**Answer:** So every customer has a unique, non-null identifier that other tables can reference reliably.

### Question 2. How does `UNIQUE` differ from `PRIMARY KEY`?

**Answer:** A table has only one `PRIMARY KEY` (which may span multiple columns), whereas it can have multiple `UNIQUE` constraints. `PRIMARY KEY` is always `NOT NULL`; `UNIQUE` has DBMS-specific default semantics for `NULL`s.

### Question 3. Why is `orders.customer_id` both `NOT NULL` and a `FOREIGN KEY`?

**Answer:** `FOREIGN KEY` ensures any supplied value references an existing customer; `NOT NULL` ensures every order must belong to a customer.

### Question 4. Why does `quantity` need both `NOT NULL` and `CHECK`?

**Answer:** `CHECK (quantity > 0)` lets `UNKNOWN` pass when `quantity` is `NULL`. `NOT NULL` eliminates that case.

### Question 5. Why is `orders.total_amount` not stored in this exercise?

**Answer:** Total amount is computed from `quantity` and `unit_price_at_order` in `order_items` via a view, avoiding redundant derived values and drift when line items change. Production systems may persist snapshot totals for performance/audit, provided synchronization rules exist.

### Question 6. Why does `order_items` have a composite primary key?

**Answer:** So each product appears at most once per order per the exercise rules. The composite key also pairs the two foreign keys forming the many-to-many relationship between `orders` and `products`.

### Question 7. Is `ON DELETE CASCADE` appropriate for all foreign keys?

**Answer:** No. Use it only when child rows depend strictly on the parent's lifecycle and deleting the parent is permitted to delete children. Never cascade from `customers` to `orders` when transaction history must be retained.

### Question 8. Why can an index on a foreign key column be necessary?

**Answer:** It speeds up `JOIN`s and filter queries on the referencing key, and helps the DBMS check parent row deletes/updates. PostgreSQL does not automatically create indexes on referencing columns in every case.

### Question 9. Why can an `INSERT` fail even when SQL syntax is valid?

**Answer:** The data may violate `NOT NULL`, `UNIQUE`, `CHECK`, or `FOREIGN KEY`. Valid syntax does not mean valid data.

### Question 10. When a transaction is aborted due to an error, why is `ROLLBACK` required?

**Answer:** PostgreSQL rejects normal commands inside a failed transaction. `ROLLBACK` closes the transaction and clears the aborted state.

### Question 11. If `products.unit_price` changes, why shouldn't `order_items.unit_price_at_order` automatically update?

**Answer:** It represents the price agreed upon at purchase time and must remain fixed so order history and historical totals do not change.

### Question 12. Can `CHECK` guarantee sufficient stock when inserting order items?

**Answer:** It is unsuitable for inspecting another table's data and cannot prevent race conditions. You need a transaction with conditional `UPDATE` or row locking, committing or rolling back the entire workflow.

## 16. Summary and Completion Checklist

The lab is complete when:

- [ ] Schema `db_fundamentals_lab` and all four tables have been created.
- [ ] `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, and `DEFAULT` have been declared.
- [ ] Required indexes have been created and explained.
- [ ] Sample data contains 3 customers, 4 products, 3 orders, and 5 line items.
- [ ] `JOIN` queries and the summary view return expected results.
- [ ] `UNIQUE`, `NOT NULL`, `CHECK`, and `FOREIGN KEY` tests fail with the right error types.
- [ ] Composite primary key and `DELETE RESTRICT`/`CASCADE` tests behave correctly.
- [ ] `COMMIT`/`ROLLBACK` has been tested and atomicity explained.
- [ ] System catalogs have been queried to inspect constraints and indexes.
- [ ] Questions regarding `NULL`, historical pricing, and `CHECK` limitations have been answered.

Key points to remember: table structures describe how data is organized; keys identify and link rows; constraints enforce integrity rules; transactions group multiple changes into one atomic unit; indexes accelerate access. Intentionally testing invalid data confirms how the DBMS enforces those rules.

## 17. References

1. [PostgreSQL – CREATE TABLE](https://www.postgresql.org/docs/current/sql-createtable.html): creating tables, data types, and constraints.
2. [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, and `NOT NULL`.
3. [PostgreSQL – Data Types](https://www.postgresql.org/docs/current/datatype.html): PostgreSQL data types.
4. [PostgreSQL – INSERT](https://www.postgresql.org/docs/current/sql-insert.html): inserting data and `RETURNING`.
5. [PostgreSQL – Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): `BEGIN`, `COMMIT`, and `ROLLBACK`.
6. [PostgreSQL – System Catalogs](https://www.postgresql.org/docs/current/catalogs.html): querying database metadata.
