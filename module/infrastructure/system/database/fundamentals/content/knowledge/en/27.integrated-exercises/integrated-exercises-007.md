# Writing Read, Join, Aggregation, and Result Verification Queries

An online store needs revenue reports by customer, top-selling product lookups, order detail views, and detection of orders where recorded payments do not match the item total. The data lives across multiple tables: customers, products, orders, order items, and payments. A single standalone `SELECT` cannot fulfill these requirements; the author must understand table relationships, select the right `JOIN` type, aggregate at the proper grain, and verify results before publishing any report.

This practical exercise walks learners through a complete workflow: **read requirements → understand schema → load sample data → write queries → join tables → aggregate → check discrepancies → explain results**. All queries operate on the same dataset so runs can be repeated and compared. Certain data rows are intentionally crafted to illustrate common pitfalls, such as a customer with no orders, an unpopulated city, an order with multiple payments, and an order with mismatched payment totals.

This lesson belongs to the **Integrated Exercises** chapter of the **DATABASE_FUNDAMENTALS** module. Examples use PostgreSQL and the relational model. The focus is on writing read queries, `JOIN`, `GROUP BY`, `HAVING`, and verifying output against business rules.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Read a schema and identify primary keys, foreign keys, and relationships across tables.
2. Use `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, and calculated expressions to read data.
3. Choose `INNER JOIN`, `LEFT JOIN`, and `NOT EXISTS` based on business requirements.
4. Aggregate data using `COUNT`, `SUM`, `AVG`, `GROUP BY`, and `HAVING`.
5. Recognize row multiplication (fan-out) when joining multiple child tables.
6. Pre-aggregate at each data grain before joining to avoid double-counting or double-summing.
7. Handle `NULL` and distinguish missing related records from a column containing `NULL`.
8. Write data-validation and reconciliation queries.
9. Interpret results, explain assumptions, and spot unreasonable figures.
10. Structure multi-step queries using CTEs for readability and maintainability.

## 2. Business Context and Calculation Rules

The store has the following main entities:

- **Customer:** buyer.
- **Product:** item sold.
- **Order:** order placed by a customer.
- **Order item:** each product line within an order.
- **Payment:** payment attempt associated with an order.

Core relationships:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    ORDERS ||--o{ PAYMENTS : receives
    CUSTOMERS {
        bigint customer_id PK
        text full_name
        text city
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        numeric unit_price
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
        text category
        numeric unit_price
    }
    PAYMENTS {
        bigint payment_id PK
        bigint order_id FK
        numeric amount
        text payment_status
    }
```

A customer can have many orders. An order has many line items and may have many payment attempts. A product can appear in many order lines.

### 2.1. Business Rules Used in This Exercise

To make results verifiable, we standardize on the following rules:

- Line item value = `quantity × unit_price` stored on the order line.
- Order item total = sum of all line item values.
- Only orders with status `PAID` or `SHIPPED` count toward confirmed merchandise revenue reports in this lesson.
- Only payments with status `SUCCEEDED` count toward collected amounts.
- `FAILED` or `REFUNDED` payments are excluded from collected amounts.
- An order may have multiple payments; successful payments must be summed before comparing against the item total.
- Shipping fees, taxes, and discounts are not modeled in this dataset. Therefore, item total serves as the baseline for payment comparison in this example.
- Data for order `1004` is intentionally created with a `50,000` VND discrepancy to practice reconciliation queries.

These rules are exercise assumptions. In a real system, confirm revenue recognition, refunds, taxes, fees, and partial payments with business stakeholders.

## 3. Preparing the Schema and Sample Data

Run the script in a dedicated learning database. The schema is named `integrated_lab_007` to isolate practice data from other tables. The script creates a new schema; if it already exists, use a fresh lab database or drop only a schema you created yourself after verifying no needed data resides inside.

### 3.1. Creating the Schema and Tables

```sql
CREATE SCHEMA integrated_lab_007;

SET search_path TO integrated_lab_007, public;

CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    city TEXT,
    created_at DATE NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE payments (
    payment_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    paid_at TIMESTAMPTZ NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    payment_status TEXT NOT NULL
        CHECK (payment_status IN ('SUCCEEDED', 'FAILED', 'REFUNDED'))
);
```

### 3.2. Loading Customers and Products

```sql
INSERT INTO customers
    (customer_id, full_name, email, city, created_at)
VALUES
    (1, 'An Nguyen', 'an@example.com', 'Ho Chi Minh City', DATE '2025-10-01'),
    (2, 'Binh Tran', 'binh@example.com', 'Ha Noi', DATE '2025-10-05'),
    (3, 'Chi Le', 'chi@example.com', 'Da Nang', DATE '2025-11-12'),
    (4, 'Dung Pham', 'dung@example.com', NULL, DATE '2025-12-01'),
    (5, 'Em Vo', 'em@example.com', 'Can Tho', DATE '2025-12-15');

INSERT INTO products
    (product_id, product_name, category, unit_price, is_active)
VALUES
    (101, 'Keyboard', 'Accessories', 500000.00, TRUE),
    (102, 'Mouse', 'Accessories', 200000.00, TRUE),
    (103, 'Monitor', 'Display', 3500000.00, TRUE),
    (104, 'USB Hub', 'Accessories', 300000.00, TRUE),
    (105, 'Laptop Stand', 'Accessories', 450000.00, TRUE),
    (106, 'Old Webcam', 'Camera', 0.00, FALSE);
```

Customer Dung has no `city` value. Customer Em has no orders. Product Old Webcam has never appeared in an order line. These cases are used in the `LEFT JOIN`, `IS NULL`, and `NOT EXISTS` sections.

### 3.3. Loading Orders and Line Items

```sql
INSERT INTO orders
    (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 1, TIMESTAMPTZ '2026-01-03 09:00:00+07', 'PAID'),
    (1002, 1, TIMESTAMPTZ '2026-01-04 10:30:00+07', 'SHIPPED'),
    (1003, 2, TIMESTAMPTZ '2026-01-05 14:00:00+07', 'CANCELLED'),
    (1004, 3, TIMESTAMPTZ '2026-01-06 11:15:00+07', 'PAID'),
    (1005, 4, TIMESTAMPTZ '2026-01-07 16:45:00+07', 'PENDING'),
    (1006, 2, TIMESTAMPTZ '2026-01-08 08:20:00+07', 'PAID');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 101, 1, 500000.00),
    (1001, 2, 102, 2, 200000.00),
    (1002, 1, 103, 1, 3500000.00),
    (1002, 2, 104, 1, 300000.00),
    (1003, 1, 102, 1, 200000.00),
    (1004, 1, 104, 2, 300000.00),
    (1004, 2, 105, 1, 450000.00),
    (1005, 1, 102, 1, 200000.00),
    (1006, 1, 101, 1, 500000.00);
```

### 3.4. Loading Payments

```sql
INSERT INTO payments
    (payment_id, order_id, paid_at, amount, payment_status)
VALUES
    (1, 1001, TIMESTAMPTZ '2026-01-03 09:05:00+07', 900000.00, 'SUCCEEDED'),
    (2, 1002, TIMESTAMPTZ '2026-01-04 10:35:00+07', 2000000.00, 'SUCCEEDED'),
    (3, 1002, TIMESTAMPTZ '2026-01-04 10:40:00+07', 1800000.00, 'SUCCEEDED'),
    (4, 1003, TIMESTAMPTZ '2026-01-05 14:10:00+07', 200000.00, 'REFUNDED'),
    (5, 1004, TIMESTAMPTZ '2026-01-06 11:20:00+07', 1000000.00, 'SUCCEEDED'),
    (6, 1005, TIMESTAMPTZ '2026-01-07 16:50:00+07', 200000.00, 'FAILED'),
    (7, 1006, TIMESTAMPTZ '2026-01-08 08:25:00+07', 500000.00, 'SUCCEEDED');
```

Order `1002` has two successful payments. Order `1004` has an item total of `1,050,000` VND but only `1,000,000` VND in successful payments. Order `1005` has one failed payment. These scenarios test aggregation and reconciliation.

### 3.5. Verifying Loaded Data

```sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM customers
UNION ALL
SELECT 'products', COUNT(*) FROM products
UNION ALL
SELECT 'orders', COUNT(*) FROM orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL
SELECT 'payments', COUNT(*) FROM payments;
```

Expected result:

| Table | Row Count |
|---|---:|
| customers | 5 |
| products | 6 |
| orders | 6 |
| order_items | 9 |
| payments | 7 |

If the counts do not match, check whether the script ran partially, ran twice, or targeted the wrong schema. Do not proceed to query comparisons until input data is verified.

## 4. Reading Data with `SELECT`, `WHERE`, and `ORDER BY`

Before joining tables, inspect individual tables to understand the data and verify filters.

### 4.1. Selecting Required Columns

```sql
SELECT
    product_id,
    product_name,
    category,
    unit_price,
    is_active
FROM products
ORDER BY category, product_name;
```

In application queries, select only the needed columns rather than defaulting to `SELECT *`. This clarifies results and avoids unnecessary data transfer.

### 4.2. Filtering with Multiple Conditions

```sql
SELECT
    product_id,
    product_name,
    unit_price
FROM products
WHERE is_active = TRUE
  AND unit_price >= 300000
ORDER BY unit_price DESC, product_id;
```

The `WHERE` clause filters rows before returning output. `ORDER BY` determines row order; for stable pagination, include a unique key as a tiebreaker.

### 4.3. Creating Calculated Expressions

```sql
SELECT
    order_id,
    line_no,
    product_id,
    quantity,
    unit_price,
    quantity * unit_price AS line_total
FROM order_items
ORDER BY order_id, line_no;
```

`line_total` is computed from the quantity and unit price stored on the order line. In this lesson, use the unit price captured at order placement so current product price edits never alter history.

### 4.4. Limiting Results

```sql
SELECT product_id, product_name, unit_price
FROM products
WHERE is_active = TRUE
ORDER BY unit_price DESC, product_id
LIMIT 3;
```

`LIMIT` caps the number of rows returned. For deep pagination, consider keyset pagination and appropriate indexes; `LIMIT` does not automatically make an expensive filter or sort cheap.

## 5. Joining Tables to Inspect Order Details

`JOIN` combines rows from multiple tables based on matching conditions. Clarify the business question before picking the join type.

### 5.1. `INNER JOIN` for Orders with Line Items

Requirement: view the lines of order `1001` along with customer name and product name.

```sql
SELECT
    o.order_id,
    o.ordered_at,
    c.full_name,
    p.product_name,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_total
FROM orders o
JOIN customers c
    ON c.customer_id = o.customer_id
JOIN order_items oi
    ON oi.order_id = o.order_id
JOIN products p
    ON p.product_id = oi.product_id
WHERE o.order_id = 1001
ORDER BY oi.line_no;
```

Expected result:

| order_id | full_name | product_name | quantity | unit_price | line_total |
|---:|---|---|---:|---:|---:|
| 1001 | An Nguyen | Keyboard | 1 | 500.000 | 500.000 |
| 1001 | An Nguyen | Mouse | 2 | 200.000 | 400.000 |

`INNER JOIN` keeps only rows with matching records on both sides. It is the right choice when a report needs only orders with line items and foreign keys guarantee referenced rows exist.

### 5.2. `LEFT JOIN` to Keep Customers Without Orders

Requirement: count orders for every customer, including those who have never placed an order.

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Expected result:

| customer_id | full_name | order_count |
|---:|---|---:|
| 1 | An Nguyen | 2 |
| 2 | Binh Tran | 2 |
| 3 | Chi Le | 1 |
| 4 | Dung Pham | 1 |
| 5 | Em Vo | 0 |

Crucial point: use `COUNT(o.order_id)`, not `COUNT(*)`. For a customer with no orders, `LEFT JOIN` still produces one result row with `NULL`s in all columns from `orders`. `COUNT(*)` counts that result row and returns `1`; `COUNT(o.order_id)` skips `NULL` and returns `0`.

### 5.3. Finding Customers Who Have Never Ordered

You can use `LEFT JOIN` and check for `NULL` on the right-hand key:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

Or use `NOT EXISTS`:

```sql
SELECT
    c.customer_id,
    c.full_name
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

Both queries return `Em Vo`. `NOT EXISTS` directly expresses "no order exists" and often scales more cleanly as conditions grow complex.

### 5.4. Finding Products Never Sold

If you only need products that do not appear in any order line item:

```sql
SELECT
    p.product_id,
    p.product_name
FROM products p
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items oi
    WHERE oi.product_id = p.product_id
)
ORDER BY p.product_id;
```

Expected result is `Old Webcam`. If the business only cares about products absent from non-cancelled orders, join `orders` and filter status inside the subquery.

## 6. Aggregating with `GROUP BY`, `COUNT`, and `SUM`

`GROUP BY` collapses rows into groups. Every column in `SELECT` must either be grouped or aggregated using functions like `COUNT`, `SUM`, `AVG`, `MIN`, or `MAX`.

### 6.1. Counting Orders by Status

```sql
SELECT
    status,
    COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;
```

Expected result:

| status | order_count |
|---|---:|
| CANCELLED | 1 |
| PAID | 3 |
| PENDING | 1 |
| SHIPPED | 1 |

### 6.2. Computing Total Item Value per Order

```sql
SELECT
    o.order_id,
    o.status,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.status
ORDER BY o.order_id;
```

Expected result:

| order_id | status | item_total |
|---:|---|---:|
| 1001 | PAID | 900.000 |
| 1002 | SHIPPED | 3.800.000 |
| 1003 | CANCELLED | 200.000 |
| 1004 | PAID | 1.050.000 |
| 1005 | PENDING | 200.000 |
| 1006 | PAID | 500.000 |

### 6.3. Using `HAVING` to Filter Groups

`WHERE` filters rows before grouping; `HAVING` filters groups after aggregation.

Example: find customers with at least two orders:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers c
JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(o.order_id) >= 2
ORDER BY order_count DESC, c.customer_id;
```

The result is `An Nguyen` and `Binh Tran`, each with two orders.

Example: find products with total units sold across `PAID`/`SHIPPED` orders of two or more:

```sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold
FROM products p
JOIN order_items oi
    ON oi.product_id = p.product_id
JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY p.product_id, p.product_name
HAVING SUM(oi.quantity) >= 2
ORDER BY units_sold DESC, p.product_id;
```

Expected result:

| product_name | units_sold |
|---|---:|
| USB Hub | 3 |
| Keyboard | 2 |
| Mouse | 2 |

Mice in the cancelled and pending orders are excluded because `WHERE` retains only `PAID`/`SHIPPED`.

### 6.4. Computing Revenue by Customer

Pre-aggregate line item totals per order first, then join to customers:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
)
SELECT
    c.customer_id,
    c.full_name,
    COALESCE(SUM(ot.item_total), 0) AS confirmed_sales
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status IN ('PAID', 'SHIPPED')
LEFT JOIN order_totals ot
    ON ot.order_id = o.order_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Expected result:

| customer_id | full_name | confirmed_sales |
|---:|---|---:|
| 1 | An Nguyen | 4.700.000 |
| 2 | Binh Tran | 500.000 |
| 3 | Chi Le | 1.050.000 |
| 4 | Dung Pham | 0 |
| 5 | Em Vo | 0 |

The status condition sits inside `ON` so `LEFT JOIN` still preserves customers without `PAID`/`SHIPPED` orders. Placing this condition inside `WHERE` would filter out customers with no matching orders.

Here, `COALESCE` replaces a `NULL` sum for customers without confirmed orders with `0` for revenue reporting. That is a specific reporting rule; it does not mean every `NULL` in a database should become `0`.

### 6.5. Aggregating Sales by Product

```sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold,
    SUM(oi.quantity * oi.unit_price) AS gross_sales
FROM products p
JOIN order_items oi
    ON oi.product_id = p.product_id
JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY p.product_id, p.product_name
ORDER BY gross_sales DESC;
```

Expected result:

| product_name | units_sold | gross_sales |
|---|---:|---:|
| Monitor | 1 | 3.500.000 |
| Keyboard | 2 | 1.000.000 |
| USB Hub | 3 | 900.000 |
| Laptop Stand | 1 | 450.000 |
| Mouse | 2 | 400.000 |

Actual descending order by `gross_sales`: Monitor, Keyboard, USB Hub, Laptop Stand, Mouse. The table illustrates the figures; rely on your query's `ORDER BY` to verify exact ordering when executed.

## 7. Join Fan-Out Errors Multiplying Rows and Totals

This is a very common error when joining multiple child tables that have one-to-many relationships.

### 7.1. Why Does It Happen?

Order `1002` has two line items and two successful payments. Joining `orders` to `order_items` and then to `payments` produces every pair matching across the two subsets:

- Line item 1 paired with payment 1.
- Line item 1 paired with payment 2.
- Line item 2 paired with payment 1.
- Line item 2 paired with payment 2.

The intermediate result has four rows for a single order. Running `SUM` directly over line amounts or payment amounts on this joined set double-counts each value.

### 7.2. Common Broken Query

```sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS item_total,
    SUM(
        CASE
            WHEN p.payment_status = 'SUCCEEDED' THEN p.amount
            ELSE 0
        END
    ) AS paid_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
LEFT JOIN payments p
    ON p.order_id = o.order_id
WHERE o.order_id = 1002
GROUP BY o.order_id;
```

Incorrect result for order `1002`:

| order_id | item_total | paid_total |
|---:|---:|---:|
| 1002 | 7.600.000 | 7.600.000 |

Both totals are doubled. This is not a bug in `SUM`; the cause is row multiplication from the `JOIN`.

### 7.3. Never Fix This with `SUM(DISTINCT ...)`

`SUM(DISTINCT amount)` is not a general fix. If two legitimate payments have the same amount, `DISTINCT` discards one payment and undercounts the total. Similarly, two line items with equal `line_total` are still distinct business lines.

Fix the query structure to match the proper data grain.

### 7.4. Pre-Aggregating Each Child Table Before Joining

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(it.item_total, 0) AS item_total,
    COALESCE(pt.paid_total, 0) AS paid_total
FROM orders o
LEFT JOIN item_totals it
    ON it.order_id = o.order_id
LEFT JOIN payment_totals pt
    ON pt.order_id = o.order_id
WHERE o.order_id = 1002;
```

Correct result:

| order_id | item_total | paid_total |
|---:|---:|---:|
| 1002 | 3.800.000 | 3.800.000 |

Each CTE returns at most one row per `order_id`. Joining pre-aggregated results by `order_id` prevents child tables from multiplying one another.

**Rule:** before joining multiple one-to-many tables, identify the target grain of your report. If the report has one row per order, aggregate each child source down to one row per order before joining.

## 8. Checking `NULL` and Missing Related Records

### 8.1. Finding Customers Without a City

```sql
SELECT
    customer_id,
    full_name
FROM customers
WHERE city IS NULL;
```

Result is `Dung Pham`. Never write `city = NULL`, because that comparison yields `UNKNOWN`.

### 8.2. Distinguishing No Orders from No Successful Payment

Find customers with no orders:

```sql
SELECT c.customer_id, c.full_name
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

Find orders without a successful payment:

```sql
SELECT o.order_id, o.status
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM payments p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'SUCCEEDED'
)
ORDER BY o.order_id;
```

Result includes orders `1003` and `1005`. Order `1003` has a `REFUNDED` payment; order `1005` has a `FAILED` payment. Neither has a successful payment per the exercise rules.

### 8.3. Using `LEFT JOIN` to Detect Missing Data

```sql
SELECT
    o.order_id,
    o.status,
    p.payment_id,
    p.payment_status
FROM orders o
LEFT JOIN payments p
    ON p.order_id = o.order_id
   AND p.payment_status = 'SUCCEEDED'
WHERE p.payment_id IS NULL
ORDER BY o.order_id;
```

The status condition sits inside `ON` to match only successful payments while retaining orders without one. A `NULL` `payment_id` in the output means no qualifying payment matched, not necessarily that the `payments` table lacks any rows for that order.

## 9. Reconciliation and Sanity-Checking Results

A reporting query must do more than run cleanly. The author must prove results align with business rules and catch discrepancies.

### 9.1. Comparing Item Totals with Successful Payments

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.status,
    it.item_total,
    COALESCE(pt.paid_total, 0) AS paid_total,
    it.item_total - COALESCE(pt.paid_total, 0) AS difference
FROM orders o
JOIN item_totals it
    ON it.order_id = o.order_id
LEFT JOIN payment_totals pt
    ON pt.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
  AND it.item_total <> COALESCE(pt.paid_total, 0)
ORDER BY o.order_id;
```

Expected result:

| order_id | status | item_total | paid_total | difference |
|---:|---|---:|---:|---:|
| 1004 | PAID | 1.050.000 | 1.000.000 | 50.000 |

Order `1004` has payments `50,000` VND lower than its item total. This is the planted discrepancy in the sample data. In a real system, check partial payment, discount, tax, fee, and refund rules before concluding it is a bug.

### 9.2. Checking for Orders Without Line Items

```sql
SELECT
    o.order_id,
    o.status
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM order_items oi
    WHERE oi.order_id = o.order_id
)
ORDER BY o.order_id;
```

No rows are returned in the sample dataset because every order has at least one line item. Still, this is a valuable check when imports or migrations could produce empty orders.

### 9.3. Checking Paid Orders Missing a Successful Payment

```sql
SELECT
    o.order_id,
    o.status
FROM orders o
WHERE o.status IN ('PAID', 'SHIPPED')
  AND NOT EXISTS (
      SELECT 1
      FROM payments p
      WHERE p.order_id = o.order_id
        AND p.payment_status = 'SUCCEEDED'
  );
```

In this dataset, the query returns zero rows because all four `PAID`/`SHIPPED` orders have a successful payment. However, order `1004` is still flagged by the amount reconciliation query because its successful payment is short by `50,000` VND. The two checks answer two different questions.

### 9.4. Cross-Checking Total Revenue Across Levels

Total item value of `PAID`/`SHIPPED` orders:

```sql
SELECT
    SUM(oi.quantity * oi.unit_price) AS confirmed_item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED');
```

Expected result is `6,250,000` VND.

Summing the per-customer totals from Section 6.4 must yield the exact same `6,250,000` VND. If the two figures disagree, check:

- Whether status filters match.
- Whether any orders were dropped by an `INNER JOIN`.
- Whether a child table multiplied rows.
- Whether `NULL` values or missing lines exist.
- Whether `HAVING` dropped any groups.
- Whether current product prices were mistakenly used instead of historical line prices.

### 9.5. Checking Foreign Key References

Foreign keys prevent invalid references during inserts. In systems lacking constraints or when validating externally imported data, check using anti-joins:

```sql
SELECT oi.*
FROM order_items oi
LEFT JOIN products p
    ON p.product_id = oi.product_id
WHERE p.product_id IS NULL;
```

Similarly, check for order items lacking a parent order:

```sql
SELECT oi.*
FROM order_items oi
LEFT JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.order_id IS NULL;
```

In this lab schema, both queries must return 0 rows due to `FOREIGN KEY` constraints. These represent data validation checks when constraints are absent or when staging external loads before inserting into production tables.

## 10. Structuring Queries with CTEs

CTEs (Common Table Expressions) let you name intermediate result sets using `WITH`. They separate logical steps and make queries easier to read.

Example customer sales report:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
customer_sales AS (
    SELECT
        o.customer_id,
        SUM(ot.item_total) AS sales_total
    FROM orders o
    JOIN order_totals ot
        ON ot.order_id = o.order_id
    WHERE o.status IN ('PAID', 'SHIPPED')
    GROUP BY o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COALESCE(cs.sales_total, 0) AS sales_total
FROM customers c
LEFT JOIN customer_sales cs
    ON cs.customer_id = c.customer_id
ORDER BY c.customer_id;
```

How to read it:

1. `order_totals` computes the total item value per order.
2. `customer_sales` sums qualifying orders per customer.
3. The final query preserves all customers and fills `0` for customers with no confirmed revenue per reporting rules.

CTEs are a logical structuring tool and do not automatically make queries faster. Inspect execution plans whenever performance matters.

## 11. Checking Performance and Indexes

When queries start running on large datasets, measure execution plans rather than just reading the SQL text.

### 11.1. Creating Workload-Based Indexes

Sample indexes supporting the workload in this lesson:

```sql
CREATE INDEX orders_customer_date_idx
ON orders (customer_id, ordered_at DESC);

CREATE INDEX order_items_product_idx
ON order_items (product_id, order_id);

CREATE INDEX payments_order_status_idx
ON payments (order_id, payment_status);
```

Indexes incur storage overhead and increase the cost of `INSERT`/`UPDATE`/`DELETE`. Create indexes based on frequent queries and measured plans; never index every column indiscriminately.

### 11.2. Viewing Execution Plans

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
WHERE o.customer_id = 1
  AND o.status IN ('PAID', 'SHIPPED')
GROUP BY o.order_id;
```

`EXPLAIN ANALYZE` executes the query and measures actual timings. `BUFFERS` reports buffer activity. On live production systems, exercise caution with resource-intensive queries and run only with proper authorization, scope, and timing.

With this exercise's tiny dataset, PostgreSQL may pick a sequential scan over an index scan; that is not necessarily a bug. The planner chooses plans based on estimated costs and table size.

## 12. Workflow for Solving an Aggregation Query Problem

When receiving a reporting request, follow this sequence:

1. **Restate the business question:** one row per customer, order, or product?
2. **Determine data grain:** how many rows does each table have per result key?
3. **Define scope:** statuses, date ranges, tenants, and filters.
4. **Pick the driving table:** usually the table representing the complete list of entities required.
5. **Select `JOIN`s:** `INNER` when only matching pairs are wanted; `LEFT` when unmatched entities must remain; `NOT EXISTS` for non-existence questions.
6. **Pre-aggregate before joining:** if multiple one-to-many child tables exist, aggregate each down to the target grain.
7. **Pick aggregate functions:** `COUNT`, `SUM`, `AVG`, `MIN`, or `MAX`; understand their `NULL` behavior.
8. **Place conditions properly:** `WHERE` filters rows, `ON` specifies join matching, `HAVING` filters groups.
9. **Verify output:** row counts, control totals, missing groups, duplicates, and invariants.
10. **Measure performance:** run `EXPLAIN` when data and workload are sufficiently large.

## 13. Integrated Practice Exercises

Use the schema and data created in Section 3. Write your own queries before viewing the solutions.

### Exercise 1. Order List

Display `order_id`, placement timestamp, customer name, and status; sort newest first.

**Verification check:** Are there exactly six orders? Does each order have exactly one customer name?

### Exercise 2. Details of One Order

Display products, quantities, unit prices, and line totals for order `1002`.

**Verification check:** Are there two line items summing to `3,800,000` VND?

### Exercise 3. Counting Orders for Every Customer

Display all customers and their order counts, including customers with no purchases.

**Verification check:** Does customer Em have `order_count` equal to `0`?

### Exercise 4. Customers Who Never Placed an Order

Find customers with no orders using `NOT EXISTS`.

**Verification check:** Is the result strictly `Em Vo`?

### Exercise 5. Order Count by Status

Use `GROUP BY` to count orders by `status`.

**Verification check:** Do the group counts sum to six?

### Exercise 6. Customers with Two or More Orders

Use `GROUP BY` and `HAVING`.

**Verification check:** Are `An Nguyen` and `Binh Tran` returned?

### Exercise 7. Products Selling at Least Two Units

Count only `PAID`/`SHIPPED` orders. Sum quantities by product and filter with `HAVING`.

**Verification check:** Does USB Hub have 3 units, and Keyboard and Mouse 2 units each?

### Exercise 8. Revenue by Customer

Calculate total item value for `PAID`/`SHIPPED` orders. Retain customers with zero confirmed revenue.

**Verification check:** Does total revenue across all customers equal `6,250,000` VND?

### Exercise 9. Orders Without Successful Payment

Find orders lacking a `SUCCEEDED` payment. Distinguish orders with no payments from orders with failed or refunded payments.

**Verification check:** Are orders `1003` and `1005` found?

### Exercise 10. Reconciling Item Totals and Collected Amounts

Compute `item_total` and `paid_total` per `PAID`/`SHIPPED` order. Return only orders with a discrepancy.

**Verification check:** Is order `1004` flagged with a `50,000` VND difference?

### Exercise 11. Detecting Join Fan-Out

Directly join `order_items` and `payments` and run `SUM` for order `1002`. Explain why results double. Rewrite using two aggregating CTEs.

**Verification check:** The corrected query must return `3,800,000` VND for both `item_total` and `paid_total`.

### Exercise 12. Monthly Report

Compute total item value by order placement month, including only `PAID`/`SHIPPED`.

```sql
SELECT
    date_trunc('month', o.ordered_at) AS order_month,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi
    ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY date_trunc('month', o.ordered_at)
ORDER BY order_month;
```

**Verification check:** Dataset contains only January 2026, totaling `6,250,000` VND.

## 14. Reference Solutions for Practice Exercises

### Solution 1. Order List

```sql
SELECT
    o.order_id,
    o.ordered_at,
    c.full_name,
    o.status
FROM orders o
JOIN customers c
    ON c.customer_id = o.customer_id
ORDER BY o.ordered_at DESC, o.order_id DESC;
```

### Solution 2. Details of Order `1002`

```sql
SELECT
    oi.line_no,
    p.product_name,
    oi.quantity,
    oi.unit_price,
    oi.quantity * oi.unit_price AS line_total
FROM order_items oi
JOIN products p
    ON p.product_id = oi.product_id
WHERE oi.order_id = 1002
ORDER BY oi.line_no;
```

### Solution 3. Counting Orders for Every Customer

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

### Solution 4. Customers Who Never Placed an Order

```sql
SELECT c.customer_id, c.full_name
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

### Solution 5. Order Count by Status

```sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;
```

### Solution 6. Customers with at Least Two Orders

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(*) AS order_count
FROM customers c
JOIN orders o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(*) >= 2
ORDER BY c.customer_id;
```

### Solution 7. Products Selling at Least Two Units

```sql
SELECT
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS units_sold
FROM products p
JOIN order_items oi
    ON oi.product_id = p.product_id
JOIN orders o
    ON o.order_id = oi.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY p.product_id, p.product_name
HAVING SUM(oi.quantity) >= 2
ORDER BY units_sold DESC, p.product_id;
```

### Solution 8. Revenue by Customer

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
)
SELECT
    c.customer_id,
    c.full_name,
    COALESCE(SUM(ot.item_total), 0) AS confirmed_sales
FROM customers c
LEFT JOIN orders o
    ON o.customer_id = c.customer_id
   AND o.status IN ('PAID', 'SHIPPED')
LEFT JOIN order_totals ot
    ON ot.order_id = o.order_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

### Solution 9. Orders Without Successful Payment

```sql
SELECT o.order_id, o.status
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM payments p
    WHERE p.order_id = o.order_id
      AND p.payment_status = 'SUCCEEDED'
)
ORDER BY o.order_id;
```

### Solution 10. Payment Reconciliation

```sql
WITH item_totals AS (
    SELECT order_id, SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    it.item_total,
    COALESCE(pt.paid_total, 0) AS paid_total,
    it.item_total - COALESCE(pt.paid_total, 0) AS difference
FROM orders o
JOIN item_totals it ON it.order_id = o.order_id
LEFT JOIN payment_totals pt ON pt.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
  AND it.item_total <> COALESCE(pt.paid_total, 0);
```

### Solution 11. Avoiding Join Fan-Out

```sql
WITH item_totals AS (
    SELECT order_id, SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) FILTER (
            WHERE payment_status = 'SUCCEEDED'
        ) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    it.item_total,
    COALESCE(pt.paid_total, 0) AS paid_total
FROM orders o
LEFT JOIN item_totals it ON it.order_id = o.order_id
LEFT JOIN payment_totals pt ON pt.order_id = o.order_id
WHERE o.order_id = 1002;
```

### Solution 12. Monthly Report

```sql
SELECT
    date_trunc('month', o.ordered_at) AS order_month,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY date_trunc('month', o.ordered_at)
ORDER BY order_month;
```

## 15. Self-Checking Results Before Delivering a Query

A query can execute without errors yet still be wrong for the business. Before delivering results to reports or applications, verify:

- **Data grain:** does each output row represent a customer, an order, or a line item?
- **Row count:** is the number of rows reasonable for the scope and join type?
- **Control totals:** do group totals sum back to the overall total?
- **Multiplication:** is any one-to-many child table unintentionally inflating row counts?
- **Missing data:** were `NULL`s accidentally converted to `0` or dropped from results?
- **Statuses:** were `PAID`/`SHIPPED`/`FAILED`/`REFUNDED` filters applied correctly?
- **Time boundaries:** are timezones, date ranges, and month boundaries clear?
- **Precision:** does money use `NUMERIC` and maintain the right scale?
- **Traceability:** can a report row be traced back to source records?
- **Performance:** are indexes, limits, or execution plan optimizations needed?

Useful verification checks:

```sql
-- Total order count
SELECT COUNT(*) FROM orders;

-- Total line item count
SELECT COUNT(*) FROM order_items;

-- Total value of confirmed orders
SELECT SUM(oi.quantity * oi.unit_price)
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status IN ('PAID', 'SHIPPED');

-- Sum of per-customer revenue must match overall total
WITH per_customer AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS sales_total
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status IN ('PAID', 'SHIPPED')
    GROUP BY o.customer_id
)
SELECT SUM(sales_total)
FROM per_customer;
```

The revenue totals in the last two queries must match under the same scope definition. If they differ, check joins, filters, and aggregation grain.

## 16. Self-Check Knowledge Exercises

### Exercise 1. Choosing `INNER JOIN` vs. `LEFT JOIN`

Need to list all customers, including those without orders.

**Answer:** Use `LEFT JOIN` from `customers` to `orders`. `INNER JOIN` would drop customers without orders.

### Exercise 2. `COUNT` in `LEFT JOIN`

Why can `COUNT(*)` return `1` for a customer with no orders?

**Answer:** `LEFT JOIN` still outputs one row with `NULL`s in the `orders` columns. `COUNT(*)` counts that row; `COUNT(o.order_id)` ignores `NULL` and returns `0`.

### Exercise 3. `WHERE` vs. `HAVING`

Need to filter `PAID` orders before summing, and return only customers with totals of at least one million VND.

**Answer:** Put the `status` condition in `WHERE` before `GROUP BY`; use `HAVING SUM(...) >= 1000000` to filter groups after aggregation.

### Exercise 4. Joining Two Child Tables

An order has three line items and two payments. Joining both child tables directly produces at most how many rows for that order?

**Answer:** Six rows (`3 × 2`) if all rows match. Pre-aggregate each table by `order_id` before joining to avoid fan-out.

### Exercise 5. `SUM(DISTINCT)`

Why is `SUM(DISTINCT amount)` not a valid fix for fan-out?

**Answer:** Two distinct payments can legitimately share the same amount. `DISTINCT` removes duplicate values and undercounts the true total.

### Exercise 6. `NULL` in `NOT IN`

A subquery inside `NOT IN` contains `NULL`. How can the exclusion condition be affected?

**Answer:** Comparing against `NULL` yields `UNKNOWN`; unmatched rows may fail to be retained. `NOT EXISTS` usually expresses non-existence more reliably.

### Exercise 7. Placing Filters in `ON`

Why is putting `payment_status = 'SUCCEEDED'` in `ON` different from putting it in `WHERE` when using `LEFT JOIN`?

**Answer:** Placing it in `ON` restricts which payments match while still retaining orders lacking successful payments. Placing it in `WHERE` filters out rows where payment columns are `NULL`, defeating `LEFT JOIN`'s row preservation.

### Exercise 8. `GROUP BY`

If a report requires one row per product, which columns must you group by?

**Answer:** Group by the product key and any display attributes needed, such as `product_id` and `product_name`. Do not group by individual `order_items` lines when the goal is product-level totals.

### Exercise 9. `HAVING`

Can you write `WHERE SUM(quantity) >= 2` at the same `SELECT` level?

**Answer:** No. `WHERE` filters rows prior to aggregation. Use `HAVING` to filter groups by `SUM` results.

### Exercise 10. Reconciliation

Order `1004` has `item_total` `1,050,000` and `paid_total` `1,000,000`.

**Question:** What is the difference under `item_total - paid_total`?

**Answer:** `50,000` VND. This represents the shortfall under the exercise assumption of no taxes, fees, or discounts.

### Exercise 11. Total Revenue

What is the total item value of `PAID`/`SHIPPED` orders in the dataset?

**Answer:** `6,250,000` VND, covering orders `1001`, `1002`, `1004`, and `1006`.

### Exercise 12. Multiple Choice

Which statement is most accurate when writing a report joining `orders`, `order_items`, and `payments`?

A. `JOIN` all tables first and `SUM` every column; the database automatically prevents double-counting.

B. Use `SUM(DISTINCT amount)` for all monetary fields to eliminate duplicated rows.

C. Determine the report's grain, pre-aggregate each child table to that grain before joining, and then reconcile the results.

D. Always use `INNER JOIN` to make queries faster.

**Answer:** **C**. This controls fan-out and preserves aggregation meaning. A and B can corrupt figures; D can drop entities lacking related rows.

## 17. Summary

Writing read and aggregation queries requires combining schema knowledge, relationships, join types, aggregate functions, and business rules. Writing syntactically valid SQL is only the first step; results must be verified for row counts, monetary totals, missing data, and traceability.

- **Start from the business question and the grain** each output row represents.
- **Use `INNER JOIN` or `LEFT JOIN` intentionally;** use `NOT EXISTS` when finding entities lacking related records.
- **`WHERE` filters rows, `HAVING` filters groups;** `GROUP BY` defines the aggregation grain.
- **Pre-aggregate child tables before joining** whenever multiple one-to-many relationships could cause fan-out.
- **Understand `NULL` and `COUNT`:** `COUNT(*)` counts rows, `COUNT(column)` skips `NULL`s.
- **Reconcile using control totals and invariants**, not just whether the query ran without errors.
- **Use CTEs to break queries into readable steps**, then inspect with `EXPLAIN` when performance matters.

Following this workflow enables learners to build reliable multi-table queries, explain the numbers produced, and detect discrepancies before results reach reports or applications.
