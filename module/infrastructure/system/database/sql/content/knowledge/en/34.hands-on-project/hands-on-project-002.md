# Loading Sample Data with NULLs, Duplicates, and Missing Relationships

## 1. Lab Objectives

When loading data from CSV files, APIs, legacy systems, or multiple disparate sources, data is rarely clean. A good sample dataset should include both normal cases and edge cases to test how the application handles:

- Optional columns with SQL NULL;
- Exact duplicate records;
- Same business key with conflicting contents;
- Missing (blank/NULL) foreign keys;
- Reference codes missing from the parent table;
- Nonexistent product SKUs;
- Invalid quantities or unit prices;
- Child records referencing a parent record that was excluded from loading.

This lesson builds a small lab involving customers, products, orders, and order lines. Input data is loaded into staging tables so that even invalid rows are preserved. Afterward, we classify NULLs, detect duplicates, identify missing relationships, select canonical valid records, and promote them into target tables protected by PK/FK/UNIQUE/CHECK constraints.

The goal is not to delete every anomalous row. The goal is to **identify, maintain an audit trail, process according to documented rules, and verify the results**.

~~~text
CSV / API / legacy source
             |
             v
       STAGING TABLES
       - NULL
       - duplicate
       - missing key
       - orphan reference
       - invalid values
             |
             v
       DATA PROFILING
       - counts
       - duplicate groups
       - NULL checks
       - anti-joins
             |
             v
       CLASSIFY / QUARANTINE
       - valid
       - duplicate superseded
       - missing relation
       - invalid value
             |
             v
       CLEAN + PROMOTE
       - choose canonical row
       - load parent first
       - load child next
             |
             v
       TARGET TABLES
       PK / FK / UNIQUE / CHECK
             |
             v
       VERIFY COUNTS + INTEGRITY
~~~

The statements use standard SQL. Certain data types and how foreign keys are enabled depend on the DBMS; the final section covers key differences.

## 2. Lab Data Rules

Model:

- A customer can have multiple orders.
- An order belongs to one customer.
- An order has multiple order lines.
- Each order line references one product.
- One SKU identifies one product.
- Email and phone are optional fields.
- An order is accepted only if it has an order code, a valid customer, and a status within the allowed domain.
- An order line is accepted only if it has a valid order, a valid product, a positive quantity, and a non-negative unit price.

~~~text
customers 1 -------- N orders
                         |
                         | 1
                         |
                         N
                     order_items
                         N
                         |
                         | 1
                         |
                      products
~~~

| Case | Example | Meaning |
| --- | --- | --- |
| Optional NULL | email = NULL | Email not available or not provided |
| NULL business key | customer_code = NULL | Cannot identify customer by source code |
| Exact duplicate | Two rows with same code and same content | A single event imported twice |
| Conflicting duplicate | Same code but different email/status | Needs canonical selection rule or review |
| Missing relation key | order.customer_code = NULL | No customer code provided to link |
| Orphan reference | customer_code = C999 with no C999 | Code is present but parent table lacks the record |
| Invalid value | quantity = 0 or NULL | Violates order line rules |
| Downstream orphan | Line belonging to an unloaded order | Child relation missing because parent was rejected |

**NULL and missing relationships are not the same.** NULL means no reference key was provided. An orphan means a reference value was provided, but no matching parent record exists.

## 3. Creating the Constrained Target Schema

The target tables store accepted data. Use primary keys, foreign keys, unique keys, and check constraints so the database protects integrity.

~~~sql
CREATE TABLE customers (
    customer_id BIGINT NOT NULL,
    customer_code VARCHAR(30) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NULL,
    phone VARCHAR(30) NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_code UNIQUE (customer_code)
);

CREATE TABLE products (
    product_id BIGINT NOT NULL,
    sku VARCHAR(30) NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_price CHECK (unit_price >= 0)
);

CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    order_code VARCHAR(30) NOT NULL,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT uq_orders_code UNIQUE (order_code),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (order_status IN ('NEW', 'PENDING', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    item_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (item_id),
    CONSTRAINT uq_order_items_line UNIQUE (order_id, line_no),
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id),
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id)
        REFERENCES products(product_id),
    CONSTRAINT ck_items_line CHECK (line_no > 0),
    CONSTRAINT ck_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_items_price CHECK (unit_price >= 0)
);
~~~

Purpose:

- **PRIMARY KEY:** each target row has a unique identifier.
- **UNIQUE:** prevents two customers from sharing customer_code, two products from sharing SKU, or two lines from sharing line_no within one order.
- **FOREIGN KEY:** prevents order lines from pointing to nonexistent orders or products.
- **NOT NULL:** forbids missing values in required columns.
- **CHECK:** restricts value domains.

The DDL above is a near-standard SQL logical template. Oracle typically uses NUMBER(19) instead of BIGINT and VARCHAR2 instead of VARCHAR; SQLite uses type affinity and requires enabling foreign key enforcement; SQL Server/MySQL have version-specific data type and constraint rules. Adjust physical types for your target DBMS.

## 4. Creating Staging Tables to Retain Source Data

Staging tables intentionally omit foreign keys, business unique keys, or check constraints. Placing an FK directly on staging would reject rows referencing C999 or nonexistent SKUs before we can inspect and report on them.

Each staging row gets its own `source_row_id` so duplicate source rows are not lost.

~~~sql
CREATE TABLE stg_customers (
    source_row_id BIGINT NOT NULL PRIMARY KEY,
    source_customer_id BIGINT NULL,
    customer_code VARCHAR(30) NULL,
    full_name VARCHAR(100) NULL,
    email VARCHAR(255) NULL,
    phone VARCHAR(30) NULL,
    source_version INTEGER NULL
);

CREATE TABLE stg_orders (
    source_row_id BIGINT NOT NULL PRIMARY KEY,
    source_order_id BIGINT NULL,
    order_code VARCHAR(30) NULL,
    customer_code VARCHAR(30) NULL,
    order_status VARCHAR(20) NULL,
    source_version INTEGER NULL
);

CREATE TABLE stg_order_lines (
    source_row_id BIGINT NOT NULL PRIMARY KEY,
    source_item_id BIGINT NULL,
    order_code VARCHAR(30) NULL,
    line_no INTEGER NULL,
    sku VARCHAR(30) NULL,
    quantity INTEGER NULL,
    unit_price DECIMAL(12, 2) NULL,
    source_version INTEGER NULL
);
~~~

`source_version` is a version number supplied by the source in this lab. If a real source provides a reliable update timestamp, that can be used instead. When two records share a business key, we select the latest version; `source_row_id` serves as a tie-breaker so the result is always deterministic.

Staging preserves NULLs and rows with nonexistent references. Do not use `source_row_id` as a business key; it only identifies each row's occurrence in the import batch.

## 5. Loading Sample Data

### 5.1. Customer Data

The dataset includes an exact duplicate customer, a customer with two versions, and a row missing the customer code.

~~~sql
INSERT INTO stg_customers
(source_row_id, source_customer_id, customer_code, full_name, email, phone, source_version)
VALUES (1, 1, 'C001', 'An Nguyen', 'an@example.test', '0901000001', 1);

INSERT INTO stg_customers
(source_row_id, source_customer_id, customer_code, full_name, email, phone, source_version)
VALUES (2, 2, 'C002', 'Binh Tran', NULL, '0901000002', 1);

INSERT INTO stg_customers
(source_row_id, source_customer_id, customer_code, full_name, email, phone, source_version)
VALUES (3, 3, 'C003', 'Chi Le', 'chi@example.test', NULL, 1);

INSERT INTO stg_customers
(source_row_id, source_customer_id, customer_code, full_name, email, phone, source_version)
VALUES (4, 1, 'C001', 'An Nguyen', 'an@example.test', '0901000001', 1);

INSERT INTO stg_customers
(source_row_id, source_customer_id, customer_code, full_name, email, phone, source_version)
VALUES (5, 2, 'C002', 'Binh Tran', 'binh.new@example.test', '0901000002', 2);

INSERT INTO stg_customers
(source_row_id, source_customer_id, customer_code, full_name, email, phone, source_version)
VALUES (6, 4, NULL, 'Missing Code', NULL, NULL, 1);
~~~

Observations:

- C001 appears twice with identical contents.
- C002 appears twice; version 2 has a new email.
- C003 has no phone; this is a valid NULL because phone is optional.
- Row 6 lacks `customer_code`, so it cannot yet be mapped to a customer business key.

### 5.2. Valid Product Data

In this lab, the product catalog is already verified from another authoritative source and loaded directly into the target table:

~~~sql
INSERT INTO products
(product_id, sku, product_name, unit_price)
VALUES (10, 'SKU-A', 'Keyboard', 10.00);

INSERT INTO products
(product_id, sku, product_name, unit_price)
VALUES (11, 'SKU-B', 'Mouse', 25.00);

INSERT INTO products
(product_id, sku, product_name, unit_price)
VALUES (12, 'SKU-C', 'Monitor', 100.00);
~~~

Order lines with an SKU outside this catalog will be treated as missing product references.

### 5.3. Order Data

~~~sql
INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (1, 100, 'O-100', 'C001', 'PAID', 1);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (2, 101, 'O-101', 'C002', 'PENDING', 1);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (3, 102, 'O-102', 'C999', 'PAID', 1);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (4, 103, 'O-103', NULL, 'NEW', 1);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (5, 100, 'O-100', 'C001', 'PAID', 1);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (6, 101, 'O-101', 'C002', 'CANCELLED', 2);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (7, 104, 'O-104', 'C003', 'NEW', 1);

INSERT INTO stg_orders
(source_row_id, source_order_id, order_code, customer_code, order_status, source_version)
VALUES (8, 105, 'O-105', 'C003', 'UNKNOWN', 1);
~~~

Cases included:

- O-100 is duplicated identically.
- O-101 has two status versions; version 2 is CANCELLED.
- O-102 has `customer_code` C999, but customer C999 does not exist.
- O-103 has `customer_code` NULL.
- O-105 has an out-of-domain status.

### 5.4. Order Line Data

~~~sql
INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (1, 1001, 'O-100', 1, 'SKU-A', 2, 10.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (2, 1002, 'O-100', 2, 'SKU-B', 1, 25.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (3, 1003, 'O-101', 1, 'SKU-A', 1, 10.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (4, 1003, 'O-101', 1, 'SKU-A', 1, 10.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (5, 1004, 'O-100', 3, 'SKU-X', 1, 50.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (6, 1005, 'O-999', 1, 'SKU-A', 1, 10.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (7, 1006, 'O-100', 4, 'SKU-B', NULL, 25.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (8, 1007, 'O-102', 1, 'SKU-C', 1, 100.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (9, 1008, 'O-100', 5, NULL, 1, 10.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (10, 1009, 'O-100', 6, 'SKU-A', 0, 10.00, 1);

INSERT INTO stg_order_lines
(source_row_id, source_item_id, order_code, line_no, sku, quantity, unit_price, source_version)
VALUES (11, 1010, 'O-100', 7, 'SKU-A', 1, NULL, 1);
~~~

We have:

- O-101 line 1 is an exact duplicate.
- SKU-X does not exist in products.
- O-999 does not exist in orders.
- O-102 will not be loaded because it references nonexistent customer C999; therefore O-102's child line cannot be loaded either.
- One line is missing quantity, one is missing SKU, one has quantity 0, and one is missing unit_price.

## 6. Overview Checks Before Cleaning

### 6.1. Counting Staging Rows

~~~sql
SELECT 'customers' AS source_name, COUNT(*) AS row_count
FROM stg_customers
UNION ALL
SELECT 'orders', COUNT(*)
FROM stg_orders
UNION ALL
SELECT 'order_lines', COUNT(*)
FROM stg_order_lines;
~~~

Expected result:

| Source | Row Count |
| --- | ---: |
| stg_customers | 6 |
| stg_orders | 8 |
| stg_order_lines | 11 |

Counting before processing provides reconciliation figures after loading. Never look solely at the final row count without knowing how many rows were kept, excluded, merged, or quarantined.

### 6.2. Counting NULLs by Column

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN customer_code IS NULL THEN 1 ELSE 0 END)
        AS missing_customer_code,
    SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END)
        AS missing_email,
    SUM(CASE WHEN phone IS NULL THEN 1 ELSE 0 END)
        AS missing_phone
FROM stg_customers;
~~~

Counting NULLs in order lines:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN order_code IS NULL THEN 1 ELSE 0 END)
        AS missing_order_code,
    SUM(CASE WHEN sku IS NULL THEN 1 ELSE 0 END)
        AS missing_sku,
    SUM(CASE WHEN quantity IS NULL THEN 1 ELSE 0 END)
        AS missing_quantity,
    SUM(CASE WHEN unit_price IS NULL THEN 1 ELSE 0 END)
        AS missing_unit_price
FROM stg_order_lines;
~~~

`COUNT(column)` counts only non-NULL values. It can be used to cross-check:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(email) AS rows_with_email,
    COUNT(phone) AS rows_with_phone
FROM stg_customers;
~~~

In this lab, NULL email and NULL phone are not necessarily errors. You must rely on business rules: identifier keys and names are mandatory; email/phone are optional.

### 6.3. NULL Is Not an Empty String

To check for NULL, use:

~~~sql
SELECT *
FROM stg_customers
WHERE email IS NULL;
~~~

Do not use `email = NULL`. Standard comparison with NULL yields UNKNOWN.

PostgreSQL, MySQL, SQL Server, and SQLite distinguish empty strings from NULL; Oracle treats zero-length character strings as NULL across standard character types. Therefore, if empty string checks are needed, consider the target DBMS semantics. This lab uses explicit NULLs and does not rely on empty strings.

## 7. Detecting Duplicates

### 7.1. Finding Duplicates by Business Key

Customers are identified by `customer_code`:

~~~sql
SELECT
    customer_code,
    COUNT(*) AS source_rows
FROM stg_customers
WHERE customer_code IS NOT NULL
GROUP BY customer_code
HAVING COUNT(*) > 1;
~~~

Orders use `order_code`:

~~~sql
SELECT
    order_code,
    COUNT(*) AS source_rows
FROM stg_orders
WHERE order_code IS NOT NULL
GROUP BY order_code
HAVING COUNT(*) > 1;
~~~

Order lines use the pair `order_code + line_no`:

~~~sql
SELECT
    order_code,
    line_no,
    COUNT(*) AS source_rows
FROM stg_order_lines
WHERE order_code IS NOT NULL
  AND line_no IS NOT NULL
GROUP BY order_code, line_no
HAVING COUNT(*) > 1;
~~~

These results only show repeated keys. They do not yet reveal whether the rows are identical or conflicting.

### 7.2. Distinguishing Exact Duplicates from Conflicting Duplicates

To find customer groups that match identically across all business attributes:

~~~sql
SELECT
    customer_code,
    source_customer_id,
    full_name,
    email,
    phone,
    source_version,
    COUNT(*) AS copies
FROM stg_customers
WHERE customer_code IS NOT NULL
GROUP BY
    customer_code,
    source_customer_id,
    full_name,
    email,
    phone,
    source_version
HAVING COUNT(*) > 1;
~~~

GROUP BY groups NULLs together in most DBMSs. Thus two rows with NULL email and identical remaining fields are grouped together.

To inspect every version of a key:

~~~sql
SELECT *
FROM stg_customers
WHERE customer_code IN (
    SELECT customer_code
    FROM stg_customers
    WHERE customer_code IS NOT NULL
    GROUP BY customer_code
    HAVING COUNT(*) > 1
)
ORDER BY customer_code, source_version, source_row_id;
~~~

How to interpret:

- C001 has two rows with identical contents: exact duplicate.
- C002 shares `customer_code` but differs in email/version: conflicting duplicate on the business key.
- Sharing the same code does not mean rows can be arbitrarily deleted.

### 7.3. Selecting the Canonical Row with a Deterministic Rule

In this lab, the source guarantees a higher `source_version` is a newer update. If versions tie, pick the higher `source_row_id` as a tie-breaker.

~~~sql
SELECT
    source_row_id,
    source_customer_id,
    customer_code,
    full_name,
    email,
    phone,
    source_version,
    ROW_NUMBER() OVER (
        PARTITION BY customer_code
        ORDER BY source_version DESC, source_row_id DESC
    ) AS row_rank
FROM stg_customers
WHERE customer_code IS NOT NULL;
~~~

The row with `row_rank = 1` is the canonical candidate. Rows with higher ranks are older duplicates under the defined policy.

Apply the same logic to orders:

~~~sql
SELECT
    source_row_id,
    order_code,
    customer_code,
    order_status,
    source_version,
    ROW_NUMBER() OVER (
        PARTITION BY order_code
        ORDER BY source_version DESC, source_row_id DESC
    ) AS row_rank
FROM stg_orders
WHERE order_code IS NOT NULL;
~~~

And order lines:

~~~sql
SELECT
    source_row_id,
    order_code,
    line_no,
    sku,
    quantity,
    unit_price,
    ROW_NUMBER() OVER (
        PARTITION BY order_code, line_no
        ORDER BY source_version DESC, source_row_id DESC
    ) AS row_rank
FROM stg_order_lines
WHERE order_code IS NOT NULL
  AND line_no IS NOT NULL;
~~~

ROW_NUMBER is available in modern versions of PostgreSQL, MySQL 8+, SQL Server, Oracle, and SQLite 3.25+. If older engines must be supported, an alternative strategy is needed.

**Do not use ROW_NUMBER to silently drop conflicts.** Picking the latest record is valid only if `source_version` is meaningful and guaranteed by the source. Without a trustworthy source rule, send the entire conflicting duplicate group to review/quarantine. Exact duplicates can be collapsed by key and content; conflicting duplicates require a business decision.

## 8. Detecting Missing Relationships and Orphans

### 8.1. Orders Missing customer_code

~~~sql
SELECT *
FROM stg_orders
WHERE customer_code IS NULL;
~~~

This is a missing relationship key. There is no code to look up the customer.

### 8.2. Orders Referencing Nonexistent Customers

~~~sql
SELECT s.*
FROM stg_orders AS s
WHERE s.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_code = s.customer_code
  );
~~~

This query checks against the loaded customer catalog. C999 is an orphan reference because a code exists with no corresponding customer.

Checking the target after canonical selection also reveals cases where a parent record was excluded due to another error.

### 8.3. Order Lines Referencing Nonexistent Orders

~~~sql
SELECT l.*
FROM stg_order_lines AS l
WHERE l.order_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.order_code = l.order_code
  );
~~~

O-999 does not exist in orders. O-102 is also absent from the target because that order referenced nonexistent customer C999.

This is a critical example: a child record may point to a parent code that appeared in the source file, yet the parent was never loaded into the target table.

### 8.4. Order Lines Referencing Nonexistent SKUs

~~~sql
SELECT l.*
FROM stg_order_lines AS l
WHERE l.sku IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM products AS p
      WHERE p.sku = l.sku
  );
~~~

SKU-X is not in products. This row cannot be promoted into `order_items` with a valid FK.

### 8.5. Using LEFT JOIN to Inspect Missing Relationships Clearly

~~~sql
SELECT
    l.source_row_id,
    l.order_code,
    o.order_id,
    l.sku,
    p.product_id
FROM stg_order_lines AS l
LEFT JOIN orders AS o
    ON o.order_code = l.order_code
LEFT JOIN products AS p
    ON p.sku = l.sku
ORDER BY l.source_row_id;
~~~

NULL values in `o.order_id` or `p.product_id` indicate no matching row was found. However, if the source key itself was NULL, distinguish that from a non-NULL key failing to match.

### 8.6. LEFT JOIN and Filtering in WHERE

A common bug is:

~~~sql
SELECT l.*
FROM stg_order_lines AS l
LEFT JOIN orders AS o
    ON o.order_code = l.order_code
WHERE o.order_status = 'PAID';
~~~

The WHERE condition filters out rows where `o.order_status` is NULL, turning the result into the equivalent of an INNER JOIN. If you want to retain unmatched order lines and flag their status, place the condition in the ON clause or use a CASE expression.

## 9. Checking Invalid Values

### 9.1. Checking Order Statuses

~~~sql
SELECT *
FROM stg_orders
WHERE order_status IS NULL
   OR order_status NOT IN ('NEW', 'PENDING', 'PAID', 'CANCELLED');
~~~

O-105 has status UNKNOWN and will not be loaded into the target.

### 9.2. Checking quantity and unit_price

~~~sql
SELECT *
FROM stg_order_lines
WHERE quantity IS NULL
   OR quantity <= 0
   OR unit_price IS NULL
   OR unit_price < 0;
~~~

Comparing NULL in `quantity <= 0` yields UNKNOWN; therefore `IS NULL` must be checked explicitly. A CHECK constraint on the target table also does not replace NOT NULL: CHECK typically does not reject UNKNOWN caused by NULL.

### 9.3. Checking Missing Keys

~~~sql
SELECT *
FROM stg_order_lines
WHERE order_code IS NULL
   OR line_no IS NULL
   OR sku IS NULL
   OR source_item_id IS NULL;
~~~

Every missing key must receive a clear reason code. Never replace NULLs with 0 or empty strings just to force an insert through.

## 10. Creating a Quarantine Table to Record Exclusion Reasons

Do not delete invalid rows from staging as soon as they are detected. Record the source entity, row ID, and reason:

~~~sql
CREATE TABLE data_quarantine (
    source_entity VARCHAR(30) NOT NULL,
    source_row_id BIGINT NOT NULL,
    reason_code VARCHAR(50) NOT NULL,
    CONSTRAINT pk_data_quarantine
        PRIMARY KEY (source_entity, source_row_id, reason_code)
);
~~~

A single row can have multiple errors, so the primary key consists of entity, source row, and reason code.

| Entity | Reason code | Meaning |
| --- | --- | --- |
| stg_customers | MISSING_CUSTOMER_CODE | Missing business key |
| stg_customers | DUPLICATE_SUPERSEDED | Older version superseded by canonical row |
| stg_customers | INVALID_CANONICAL_ROW | Latest version missing ID or name |
| stg_orders | MISSING_ORDER_CODE | Missing order code |
| stg_orders | MISSING_CUSTOMER_CODE | Missing customer code |
| stg_orders | CUSTOMER_NOT_FOUND | Customer code does not exist |
| stg_orders | INVALID_STATUS | Status outside allowed domain |
| stg_orders | DUPLICATE_SUPERSEDED | Older version superseded |
| stg_order_lines | MISSING_ORDER_CODE | Missing order code |
| stg_order_lines | ORDER_NOT_LOADED | Order does not exist in target |
| stg_order_lines | MISSING_SKU | Missing product SKU |
| stg_order_lines | PRODUCT_NOT_FOUND | SKU not found in products |
| stg_order_lines | INVALID_QUANTITY | Quantity is NULL or non-positive |
| stg_order_lines | INVALID_UNIT_PRICE | Unit price is NULL or negative |
| stg_order_lines | DUPLICATE_SUPERSEDED | Duplicate line handled |

Quarantine serves as the load's audit trail. In production systems, you can add `batch_id`, `imported_at`, `raw_payload`, `source_file`, and `operator`.

## 11. Recording Superseded Duplicates

### 11.1. Customers

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_customers', ranked.source_row_id, 'DUPLICATE_SUPERSEDED'
FROM (
    SELECT
        source_row_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_code
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_customers
    WHERE customer_code IS NOT NULL
) AS ranked
WHERE ranked.row_rank > 1;
~~~

### 11.2. Orders

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_orders', ranked.source_row_id, 'DUPLICATE_SUPERSEDED'
FROM (
    SELECT
        source_row_id,
        ROW_NUMBER() OVER (
            PARTITION BY order_code
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_orders
    WHERE order_code IS NOT NULL
) AS ranked
WHERE ranked.row_rank > 1;
~~~

### 11.3. Order Lines

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', ranked.source_row_id, 'DUPLICATE_SUPERSEDED'
FROM (
    SELECT
        source_row_id,
        ROW_NUMBER() OVER (
            PARTITION BY order_code, line_no
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_order_lines
    WHERE order_code IS NOT NULL
      AND line_no IS NOT NULL
) AS ranked
WHERE ranked.row_rank > 1;
~~~

These statements pick exactly one canonical row per key. If the source does not guarantee `source_version` represents the latest version, replace this policy by quarantining the entire conflict group for an authorized reviewer to resolve.

## 12. Recording NULLs and Relationship Errors

### 12.1. Customers Missing Code

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_customers', source_row_id, 'MISSING_CUSTOMER_CODE'
FROM stg_customers
WHERE customer_code IS NULL;
~~~

### 12.2. Canonical Customer Rows Missing Required Fields

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_customers', ranked.source_row_id, 'INVALID_CANONICAL_ROW'
FROM (
    SELECT
        source_row_id,
        source_customer_id,
        full_name,
        customer_code,
        ROW_NUMBER() OVER (
            PARTITION BY customer_code
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_customers
    WHERE customer_code IS NOT NULL
) AS ranked
WHERE ranked.row_rank = 1
  AND (
      ranked.source_customer_id IS NULL
      OR ranked.full_name IS NULL
  );
~~~

### 12.3. Orders Missing Order Code or Customer Code

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_orders', source_row_id, 'MISSING_ORDER_CODE'
FROM stg_orders
WHERE order_code IS NULL;

INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_orders', source_row_id, 'MISSING_CUSTOMER_CODE'
FROM stg_orders
WHERE customer_code IS NULL;
~~~

### 12.4. Orders Referencing Nonexistent Customers

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_orders', s.source_row_id, 'CUSTOMER_NOT_FOUND'
FROM stg_orders AS s
WHERE s.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_code = s.customer_code
  );
~~~

### 12.5. Orders with Invalid Status

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_orders', ranked.source_row_id, 'INVALID_STATUS'
FROM (
    SELECT
        source_row_id,
        order_status,
        ROW_NUMBER() OVER (
            PARTITION BY order_code
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_orders
    WHERE order_code IS NOT NULL
) AS ranked
WHERE ranked.row_rank = 1
  AND (
      ranked.order_status IS NULL
      OR ranked.order_status NOT IN (
          'NEW', 'PENDING', 'PAID', 'CANCELLED'
      )
  );
~~~

Evaluate status only on the canonical row. If the latest version is invalid, do not automatically fall back to an older version when `source_version` is designated as the authoritative update sequence. Quarantine the latest version and handle it per source policy.

### 12.6. Order Lines Missing Order Code or Order Not Found

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', source_row_id, 'MISSING_ORDER_CODE'
FROM stg_order_lines
WHERE order_code IS NULL;

INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', l.source_row_id, 'ORDER_NOT_LOADED'
FROM stg_order_lines AS l
WHERE l.order_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.order_code = l.order_code
  );
~~~

### 12.7. Order Lines Missing SKU or Product Not Found

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', source_row_id, 'MISSING_SKU'
FROM stg_order_lines
WHERE sku IS NULL;

INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', l.source_row_id, 'PRODUCT_NOT_FOUND'
FROM stg_order_lines AS l
WHERE l.sku IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM products AS p
      WHERE p.sku = l.sku
  );
~~~

### 12.8. Order Lines with Invalid Quantity or Unit Price

~~~sql
INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', source_row_id, 'INVALID_QUANTITY'
FROM stg_order_lines
WHERE quantity IS NULL OR quantity <= 0;

INSERT INTO data_quarantine
(source_entity, source_row_id, reason_code)
SELECT 'stg_order_lines', source_row_id, 'INVALID_UNIT_PRICE'
FROM stg_order_lines
WHERE unit_price IS NULL OR unit_price < 0;
~~~

A single row can accumulate multiple reason codes. For example, if both `order_code` and SKU are missing, both errors are recorded.

## 13. Promoting Valid Data in Relationship Order

Rule: load parent tables before child tables. In this model:

1. customers;
2. products (already loaded);
3. orders;
4. order_items.

Each step selects only canonical rows satisfying all business rules.

### 13.1. Loading Canonical Customers

~~~sql
INSERT INTO customers
(customer_id, customer_code, full_name, email, phone)
SELECT
    ranked.source_customer_id,
    ranked.customer_code,
    ranked.full_name,
    ranked.email,
    ranked.phone
FROM (
    SELECT
        source_row_id,
        source_customer_id,
        customer_code,
        full_name,
        email,
        phone,
        ROW_NUMBER() OVER (
            PARTITION BY customer_code
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_customers
    WHERE customer_code IS NOT NULL
) AS ranked
WHERE ranked.row_rank = 1
  AND ranked.source_customer_id IS NOT NULL
  AND ranked.full_name IS NOT NULL;
~~~

Result:

| customer_id | customer_code | full_name | email |
| ---: | --- | --- | --- |
| 1 | C001 | An Nguyen | an@example.test |
| 2 | C002 | Binh Tran | binh.new@example.test |
| 3 | C003 | Chi Le | chi@example.test |

C002's email comes from version 2. C003's NULL phone is preserved because it is an optional field.

### 13.2. Loading Orders with Valid Customers

~~~sql
INSERT INTO orders
(order_id, order_code, customer_id, order_status)
SELECT
    ranked.source_order_id,
    ranked.order_code,
    c.customer_id,
    ranked.order_status
FROM (
    SELECT
        source_row_id,
        source_order_id,
        order_code,
        customer_code,
        order_status,
        ROW_NUMBER() OVER (
            PARTITION BY order_code
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_orders
    WHERE order_code IS NOT NULL
) AS ranked
JOIN customers AS c
    ON c.customer_code = ranked.customer_code
WHERE ranked.row_rank = 1
  AND ranked.source_order_id IS NOT NULL
  AND ranked.order_status IN (
      'NEW', 'PENDING', 'PAID', 'CANCELLED'
  );
~~~

The INNER JOIN accepts only orders whose `customer_code` matches a loaded customer. Rows with NULL or C999 `customer_code` fail the join. O-105 fails the status filter.

Result:

| order_id | order_code | customer_id | order_status |
| ---: | --- | ---: | --- |
| 100 | O-100 | 1 | PAID |
| 101 | O-101 | 2 | CANCELLED |
| 104 | O-104 | 3 | NEW |

O-101 uses version 2, so its canonical status is CANCELLED.

### 13.3. Loading Order Lines with Valid Orders and Products

~~~sql
INSERT INTO order_items
(item_id, order_id, line_no, product_id, quantity, unit_price)
SELECT
    ranked.source_item_id,
    o.order_id,
    ranked.line_no,
    p.product_id,
    ranked.quantity,
    ranked.unit_price
FROM (
    SELECT
        source_row_id,
        source_item_id,
        order_code,
        line_no,
        sku,
        quantity,
        unit_price,
        ROW_NUMBER() OVER (
            PARTITION BY order_code, line_no
            ORDER BY source_version DESC, source_row_id DESC
        ) AS row_rank
    FROM stg_order_lines
    WHERE order_code IS NOT NULL
      AND line_no IS NOT NULL
) AS ranked
JOIN orders AS o
    ON o.order_code = ranked.order_code
JOIN products AS p
    ON p.sku = ranked.sku
WHERE ranked.row_rank = 1
  AND ranked.source_item_id IS NOT NULL
  AND ranked.line_no > 0
  AND ranked.quantity > 0
  AND ranked.unit_price IS NOT NULL
  AND ranked.unit_price >= 0;
~~~

Result:

| item_id | order_code | line_no | SKU | quantity | unit_price |
| ---: | --- | ---: | --- | ---: | ---: |
| 1001 | O-100 | 1 | SKU-A | 2 | 10.00 |
| 1002 | O-100 | 2 | SKU-B | 1 | 25.00 |
| 1003 | O-101 | 1 | SKU-A | 1 | 10.00 |

The duplicate O-101 line 1 is selected only once. Rows with nonexistent orders, missing SKUs, NULL/0 quantities, or NULL unit_prices are excluded from promotion and can be traced in staging/quarantine.

## 14. Verifying Data After Loading

### 14.1. Counting Records per Table

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM customers
UNION ALL
SELECT 'products', COUNT(*)
FROM products
UNION ALL
SELECT 'orders', COUNT(*)
FROM orders
UNION ALL
SELECT 'order_items', COUNT(*)
FROM order_items;
~~~

Expected result:

| Table | Row Count |
| --- | ---: |
| customers | 3 |
| products | 3 |
| orders | 3 |
| order_items | 3 |

### 14.2. Checking for NULLs in Mandatory Fields

~~~sql
SELECT *
FROM customers
WHERE customer_id IS NULL
   OR customer_code IS NULL
   OR full_name IS NULL;

SELECT *
FROM orders
WHERE order_id IS NULL
   OR order_code IS NULL
   OR customer_id IS NULL
   OR order_status IS NULL;

SELECT *
FROM order_items
WHERE item_id IS NULL
   OR order_id IS NULL
   OR line_no IS NULL
   OR product_id IS NULL
   OR quantity IS NULL
   OR unit_price IS NULL;
~~~

These queries must return 0 rows if the schema and promotion succeeded properly.

### 14.3. Checking Orphans via Anti-Join

~~~sql
SELECT oi.*
FROM order_items AS oi
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id = oi.order_id
);
~~~

~~~sql
SELECT oi.*
FROM order_items AS oi
WHERE NOT EXISTS (
    SELECT 1
    FROM products AS p
    WHERE p.product_id = oi.product_id
);
~~~

Both must return 0 rows.

### 14.4. Checking Duplicate Business Keys in Target

~~~sql
SELECT customer_code, COUNT(*) AS copies
FROM customers
GROUP BY customer_code
HAVING COUNT(*) > 1;

SELECT order_code, COUNT(*) AS copies
FROM orders
GROUP BY order_code
HAVING COUNT(*) > 1;

SELECT order_id, line_no, COUNT(*) AS copies
FROM order_items
GROUP BY order_id, line_no
HAVING COUNT(*) > 1;
~~~

These queries must return 0 rows. Unique constraints protect against this as well, but verification queries help catch issues if constraints were omitted or disabled during loading.

### 14.5. Reviewing Quarantine by Reason

~~~sql
SELECT
    source_entity,
    reason_code,
    COUNT(*) AS affected_rows
FROM data_quarantine
GROUP BY source_entity, reason_code
ORDER BY source_entity, reason_code;
~~~

Inspecting quarantined row details:

~~~sql
SELECT *
FROM data_quarantine
ORDER BY source_entity, source_row_id, reason_code;
~~~

In production systems, join `source_row_id` back to the corresponding staging table to show the original payload to operators.

## 15. Handling Conflicting Duplicates Properly

The `source_version DESC` rule in this lab is safe only because we assume the source guarantees higher versions are authoritative updates. Without that guarantee, never automatically pick the row with the largest `source_row_id` just because it appeared later in a file.

How to detect conflict groups:

~~~sql
SELECT customer_code, COUNT(*) AS copies
FROM stg_customers
WHERE customer_code IS NOT NULL
GROUP BY customer_code
HAVING COUNT(*) > 1;
~~~

Next, query the full contents of these groups and classify them:

- **Exact duplicate:** all business attributes match; keep one row and audit the count of collapsed rows.
- **Newer version:** source provides a reliable version/timestamp; pick the latest version per policy.
- **Conflicting duplicate:** unclear which row is correct; quarantine the entire group for review.
- **Duplicates due to normalization differences:** e.g. codes `C001` vs `c001`, or trailing whitespace; define normalization/collation rules before deciding whether keys match.

Never use `MAX(source_row_id)` as a business rule if the source row ID is merely an import sequence number. Appearance order does not prove which record is newer.

## 16. Transactions and Re-runnability

### 16.1. Running Promotion Inside a Transaction

When the DBMS and operation permit, wrap promotion steps in a single transaction:

~~~sql
-- Pseudocode transaction control:
-- BEGIN TRANSACTION;

-- Promote customers.
-- Promote orders.
-- Promote order_items.
-- Run integrity checks.

-- COMMIT;
-- If any mandatory step fails: ROLLBACK.
~~~

In JDBC:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        promoteCustomers(connection);
        promoteOrders(connection);
        promoteOrderItems(connection);
        verifyTarget(connection);

        connection.commit();
    } catch (SQLException | RuntimeException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
~~~

Do not hold a transaction open while waiting for manual human review. Separate review into its own workflow, then run promotion inside a short transaction.

### 16.2. Making Batches Re-runnable

The INSERT statements in the example are not automatically idempotent. Re-running them may trigger primary key or unique constraint errors. There are two approaches:

1. Use a dedicated lab database and clear data in dependency order before each seed;
2. Use `batch_id` and processing state so each batch loads once, paired with a clear upsert strategy.

For a dedicated lab, reset child tables before parent tables:

~~~sql
DELETE FROM order_items;
DELETE FROM orders;
DELETE FROM customers;
DELETE FROM products;

DELETE FROM data_quarantine;
DELETE FROM stg_order_lines;
DELETE FROM stg_orders;
DELETE FROM stg_customers;
~~~

**Only run resets on a dedicated lab database.** Never run these DELETE statements on a database containing user data or a shared environment.

Do not mechanically add `ON CONFLICT DO NOTHING` or equivalent syntax just to mask errors. If a batch runs twice, you must know whether it is a valid retry or conflicting source data.

### 16.3. Tracking batch_id in Production Systems

When operating recurring loads, track:

- unique `batch_id`;
- `source_file`/`source_system`;
- `imported_at`;
- rows read;
- valid rows;
- duplicate rows;
- orphan rows;
- invalid rows;
- batch status: RECEIVED, VALIDATED, PROMOTED, FAILED;
- user or service initiating the batch.

This enables data lineage tracing and safe re-execution of specific batches without mixing import runs.

## 17. DBMS Differences to Keep in Mind

### 17.1. Data Types

| DBMS | Large Integer | String | Decimal |
| --- | --- | --- | --- |
| PostgreSQL | BIGINT | VARCHAR/TEXT | NUMERIC/DECIMAL |
| MySQL | BIGINT | VARCHAR/TEXT | DECIMAL |
| SQL Server | BIGINT | VARCHAR/NVARCHAR | DECIMAL |
| Oracle | NUMBER(19) | VARCHAR2 | NUMBER |
| SQLite | INTEGER | TEXT | NUMERIC affinity |

SQLite uses type affinity and dynamic typing. Do not assume `VARCHAR(30)` enforces a strict 30-character limit as in other DBMSs; validation is still required.

### 17.2. Multi-row INSERT

The lab uses single-row INSERT statements for readability and broad compatibility. PostgreSQL, MySQL, SQL Server, and SQLite support multiple VALUES tuples in one INSERT. Oracle can use `INSERT ALL` or separate INSERT statements depending on requirements/version.

### 17.3. Window Functions

ROW_NUMBER is supported in modern versions of:

- PostgreSQL;
- MySQL 8+;
- SQL Server;
- Oracle;
- SQLite 3.25+.

If older engines must be supported, use staging and resolve canonical rows in the application or write an appropriate anti-join strategy. Always include a unique tie-breaker in ORDER BY so results are deterministic.

### 17.4. Foreign Key Enforcement

SQLite requires enabling:

~~~sql
PRAGMA foreign_keys = ON;
~~~

This setting must be applied per connection as appropriate for your driver. MySQL should use an engine supporting foreign keys such as InnoDB. Some systems temporarily disable constraints during bulk loads; afterward, orphan checks must pass and constraints must be re-enabled before finishing.

Never disable FKs to load dirty data and forget to re-enable them. Unconstrained staging tables are the proper place to retain raw input.

### 17.5. CHECK Constraints

MySQL enforces CHECK constraints only starting from version 8.0.16. On older versions, add supplementary validation or an alternative constraint mechanism. Verify the actual version instead of assuming accepted DDL means the constraint is active.

### 17.6. Case Sensitivity and Collation

Codes `C001` and `c001` may be treated as equal or distinct depending on collation. Before detecting duplicates, define whether business keys are case-sensitive. If case-insensitive, normalize codes in a consistent layer and create an appropriate unique index.

## 18. Operational Checklist for a Data Load

**Before loading**

1. Identify source, `batch_id`, and expected row counts.
2. Define the business key for each record type.
3. Identify mandatory vs. nullable fields.
4. Determine which source is authoritative when version conflicts occur.
5. Load raw rows into staging without dropping duplicates during import.

**During inspection**

6. Count total rows and NULLs per column.
7. Distinguish exact duplicates from conflicting duplicates.
8. Find missing keys and orphan references.
9. Check value domains, precision/scale, and formatting.
10. Write reason codes into quarantine.

**During promotion**

11. Select canonical rows via deterministic rules.
12. Load parent tables before child tables.
13. Use PK/FK/UNIQUE/CHECK to protect target tables.
14. Run short transactions and roll back if mandatory steps fail.

**After promotion**

15. Reconcile staging, target, and quarantine row counts.
16. Check for NULLs in mandatory fields.
17. Check for duplicate business keys.
18. Check for orphans via anti-joins.
19. Persist batch logs and reason codes.
20. Mark the batch complete only after all required checks pass.

## 19. Hands-on Exercises with Answers

### Exercise 1 — Distinguishing NULL and Orphan

An order has `customer_code` NULL. Is this an orphan or a missing key?

**Answer:** missing key. There is no value to look up the customer. An orphan occurs when a code exists, such as C999, yet no matching customer exists.

### Exercise 2 — Duplicate Business Key

Write a query to find `customer_code` values appearing more than once in staging.

**Answer:**

~~~sql
SELECT customer_code, COUNT(*) AS copies
FROM stg_customers
WHERE customer_code IS NOT NULL
GROUP BY customer_code
HAVING COUNT(*) > 1;
~~~

### Exercise 3 — Exact Duplicate

Why is `GROUP BY customer_code` alone insufficient to conclude two rows are exact duplicates?

**Answer:** because the same business key may contain different names, emails, or phone numbers. You must compare business attributes or review the full group.

### Exercise 4 — Selecting the Newer Version

Use ROW_NUMBER to select the customer row with the highest `source_version`, breaking ties by highest `source_row_id`.

**Answer:**

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY customer_code
    ORDER BY source_version DESC, source_row_id DESC
)
~~~

Keep rows with rank 1, provided `source_version` genuinely reflects ordering.

### Exercise 5 — Finding Nonexistent Customers

Write a query to find orders that have a `customer_code` missing from `customers`.

**Answer:**

~~~sql
SELECT s.*
FROM stg_orders AS s
WHERE s.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_code = s.customer_code
  );
~~~

### Exercise 6 — Finding Nonexistent Orders

Find order lines referencing an `order_code` missing from `orders`.

**Answer:**

~~~sql
SELECT l.*
FROM stg_order_lines AS l
WHERE l.order_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.order_code = l.order_code
  );
~~~

### Exercise 7 — Finding SKUs Missing from Catalog

**Answer:**

~~~sql
SELECT l.*
FROM stg_order_lines AS l
WHERE l.sku IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM products AS p
      WHERE p.sku = l.sku
  );
~~~

### Exercise 8 — NULL and Comparisons

Why does `quantity <= 0` fail to find rows where `quantity` is NULL?

**Answer:** comparing with NULL yields UNKNOWN, not TRUE. Use `quantity IS NULL OR quantity <= 0`.

### Exercise 9 — Checking Quantity

**Answer:**

~~~sql
SELECT *
FROM stg_order_lines
WHERE quantity IS NULL OR quantity <= 0;
~~~

### Exercise 10 — Checking Status

Find orders whose status is outside NEW, PENDING, PAID, CANCELLED, while also catching NULLs.

**Answer:**

~~~sql
SELECT *
FROM stg_orders
WHERE order_status IS NULL
   OR order_status NOT IN ('NEW', 'PENDING', 'PAID', 'CANCELLED');
~~~

### Exercise 11 — Why Does Staging Omit FKs?

**Answer:** to retain raw rows with missing relationships so they can be analyzed and quarantined before promotion. Target tables enforce the FKs.

### Exercise 12 — Why Load Parents Before Children?

**Answer:** child rows must reference existing parent keys. Loading customers before orders, and orders and products before order_items, ensures FKs are satisfied.

### Exercise 13 — Why Was O-102 Not Loaded?

**Answer:** O-102 references C999, yet `customers` has no `customer_code` C999. The INNER JOIN against `customers` excludes this order; consequently, O-102's order line cannot be promoted either.

### Exercise 14 — Why Does O-101 Have Status CANCELLED?

**Answer:** two records share `order_code` O-101; `source_version` 2 is higher than version 1, and the lab specifies that the higher version is the latest record.

### Exercise 15 — Conflicting Duplicates

If two rows share `customer_code` but have different emails and no trustworthy `source_version` exists, what should you do?

**Answer:** quarantine the conflict group for review or apply an approved business rule. Never arbitrarily pick the last row in the file.

### Exercise 16 — ROW_NUMBER Tie-Breaker

Why include `source_row_id` in the `ORDER BY` of `ROW_NUMBER`?

**Answer:** when `source_version` ties, the tie-breaker makes ordering deterministic and results reproducible.

### Exercise 17 — Unique Key

Why does the target table still need `UNIQUE(customer_code)` even after deduplicating staging?

**Answer:** so the database enforces the final invariant against code bugs, concurrent imports, or alternative write paths.

### Exercise 18 — NULL in Email

Is a NULL email always an error?

**Answer:** no, if email is optional. You must distinguish valid nullable fields from NULLs in keys or mandatory fields.

### Exercise 19 — Multiple Quarantine Reasons

An order line is missing its SKU and has quantity 0. Can two reason codes be recorded?

**Answer:** yes. The quarantine key consists of `source_entity`, `source_row_id`, and `reason_code`, allowing multiple errors per row.

### Exercise 20 — LEFT JOIN and WHERE

Why does adding `WHERE parent.id IS NOT NULL` after a `LEFT JOIN` cause rows with missing relationships to disappear?

**Answer:** the WHERE condition filters out rows whose parent columns are NULL, making the result effectively equivalent to an INNER JOIN.

### Exercise 21 — Checking Orphans After Promotion

**Answer:**

~~~sql
SELECT oi.*
FROM order_items AS oi
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id = oi.order_id
);
~~~

### Exercise 22 — CHECK and NULL

Does `CHECK(quantity > 0)` automatically block NULL quantities?

**Answer:** not always; UNKNOWN from NULL is generally not rejected by CHECK. Pair it with NOT NULL.

### Exercise 23 — Re-running Batches

Why should you avoid blindly re-running seed INSERTs?

**Answer:** primary key/unique constraints may fail with duplicates or insert duplicate data if unkeyed. Use `batch_id`/idempotency or dedicated resets in single-use labs.

### Exercise 24 — Reset DELETE Order

When resetting target tables with FKs, which tables are deleted first?

**Answer:** delete child tables first: `order_items`, then `orders`, then `customers` and `products`. Perform this only on a lab database.

### Exercise 25 — Oracle Empty String

Can empty strings be used to distinguish “not provided” from NULL on Oracle `VARCHAR2`?

**Answer:** no. Oracle treats zero-length character strings as NULL. If you need to distinguish them, store an explicit status flag.

### Exercise 26 — SQLite Foreign Keys

What is required for SQLite to enforce FKs?

**Answer:** enable `PRAGMA foreign_keys = ON` on the relevant connection; never assume constraints are enforced unless enabled.

### Exercise 27 — MySQL CHECK

Can you assume CHECK constraints are enforced on every MySQL version?

**Answer:** no. MySQL enforces CHECK starting from 8.0.16; always verify the minimum version.

### Exercise 28 — Row Count Reconciliation

Staging has 11 order lines, while target has 3. Can you conclude data was lost?

**Answer:** not yet. You must reconcile promoted rows, superseded duplicates, missing relations, and invalid values. Every row must have a clear processing state or reason.

## 20. Summary

Loading sample data containing NULLs, duplicates, and missing relationships requires an explainable, verifiable pipeline:

- **Staging** preserves raw source data, including NULLs, duplicates, and orphans.
- **Profiling** counts rows, NULLs, and duplicate groups prior to cleaning.
- **Deduplication** must rely on business keys and authoritative canonical selection rules.
- **Anti-join/NOT EXISTS** finds missing relationships; distinguish NULL keys from nonexistent reference codes.
- **Quarantine** retains source rows and reason codes for traceability.
- **Promotion** loads parent tables before child tables, using PK/FK/UNIQUE/CHECK to protect the target.
- **Verification** reconciles row counts, NULLs, duplicates, and orphans after loading.
- **Transactions and `batch_id`** provide rollback safety, auditing, and safe re-runnability.

Core principle: **never delete bad data before understanding it, never guess how to resolve conflicting duplicates, and never ignore missing relationships just to make an INSERT succeed**. A proper data load must account for why every single row was accepted, merged, quarantined, or rejected.
