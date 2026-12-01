# Covering Empty Tables, Single Rows, Multiple Rows, and Duplicates

An SQL query can work properly on sample data with a handful of clean records, yet fail when a table is empty, contains only one row, contains many rows, or holds duplicate records. This is a very common class of bugs in database testing: code implicitly assumes there is always a result, always only one result, or that every searched key appears at most once.

In SQL, row counts and duplication affect how queries behave. A JOIN can multiply rows; a subquery used as a scalar value can error when returning multiple rows; an aggregate over an empty set can return NULL instead of 0; and an incomplete `ORDER BY` can cause tied rows to shift order across runs.

This lesson belongs to the **Testing and Debugging** chapter of **Database SQL**. We build a dataset covering **0 rows, 1 row, multiple rows, and duplicates**, then use it to test `SELECT`, `JOIN`, aggregates, subqueries, window functions, `UPDATE`/`DELETE`, `UNIQUE`, `UPSERT`, and pagination. The goal is to turn assumptions about row counts into repeatable, verifiable test cases.

> **Principle:** every query must be tested with an empty result set, a single row, multiple rows, and duplicate data whenever those cases are possible in the domain. Do not just verify that SQL executes without errors; verify **row counts, values, uniqueness, ordering, and data mutations**.

## 1. Four Data Shapes to Cover

Suppose an application has an orders table and a query looking up orders by customer.

### 1.1. Empty Table — 0 Rows

An empty table is a valid table with structure but no records yet:

~~~sql
SELECT order_id, customer_id, total_amount
FROM sales_orders
WHERE customer_id = 42;
~~~

If there are no matching orders, the result is an empty set. The `SELECT` query still succeeds. The application must handle having no rows to read.

Fragile assumptions:

- There is always at least one row.
- A helper fetching the first row always returns data.
- The sum of an empty set is 0 across all aggregate functions.
- An `UPDATE` always affects at least one row.
- The first page always contains data.

### 1.2. Single Row — Exactly 1 Row

When exactly one order matches:

~~~sql
SELECT order_id, customer_id, total_amount
FROM sales_orders
WHERE customer_id = 42;
~~~

the query returns one row. This case often exposes unchecked result access, NULL handling bugs, or code accidentally assuming multiple rows.

### 1.3. Multiple Rows — 2 or More Rows

A customer can have multiple orders:

~~~sql
SELECT order_id, customer_id, total_amount
FROM sales_orders
WHERE customer_id = 42;
~~~

The application must iterate through the entire result set, not just read the first row. Some bugs only surface when the result has more than one row—such as scalar subqueries, JOINs, grouping, or pagination.

### 1.4. Duplicates — Multiple Rows with Matching Values

Two rows can share values in some or all queried columns:

~~~text
order_id | customer_id | status
---------+-------------+--------
7001     | 42          | PAID
7002     | 42          | PAID
~~~

Two rows have the same status but are two distinct orders. If `SELECT` only fetches `status`, the result has two `PAID` rows. That is the right behavior when `DISTINCT` is not used.

Duplicates must be understood in context:

- **Duplicate business key:** two rows sharing the same email, external code, or transaction ID that should be unique.
- **Duplicate single-column value:** multiple rows sharing the same status, category, or amount; typically completely valid.
- **Duplicate across all projected columns:** two rows differ in an unselected column, so the output looks like two identical rows.
- **Duplicate caused by JOIN:** one left-hand row matches multiple right-hand rows, multiplying the output.
- **Duplicate caused by unintended repeated data:** the same event ingested twice or a job running twice.

Not every pair of identical-looking rows is corrupt data. Identify the keys and business rules before adding `DISTINCT` or a `UNIQUE` constraint.

## 2. Creating an Intentional Practice Dataset

We use PostgreSQL as the primary example. The sample schema has customers, orders, and detail lines. Data is arranged to include:

- Customers with no orders.
- Customers with exactly one order.
- Customers with multiple orders.
- Multiple orders with the same status.
- Multiple detail lines with the same `product_id`.
- One order with multiple detail lines.
- One product appearing across multiple orders.

### 2.1. Create Tables

~~~sql
DROP TABLE IF EXISTS order_items_lab;
DROP TABLE IF EXISTS sales_orders_lab;
DROP TABLE IF EXISTS customers_lab;

CREATE TABLE customers_lab (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    email TEXT NOT NULL
);

CREATE TABLE sales_orders_lab (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers_lab(customer_id),
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_items_lab (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES sales_orders_lab(order_id),
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
);
~~~

### 2.2. Load Customers

~~~sql
INSERT INTO customers_lab
    (customer_id, customer_name, email)
VALUES
    (1, 'An', 'an@example.test'),
    (2, 'Binh', 'binh@example.test'),
    (3, 'Chi', 'chi@example.test'),
    (4, 'Dung', 'dung@example.test'),
    (5, 'Ha', 'ha@example.test');
~~~

### 2.3. Load Orders

~~~sql
INSERT INTO sales_orders_lab
    (order_id, customer_id, status, total_amount, created_at)
VALUES
    (101, 2, 'PAID', 120.00, '2025-01-01 08:00:00+00'),
    (102, 3, 'NEW',   80.00, '2025-01-02 08:00:00+00'),
    (103, 3, 'PAID', 200.00, '2025-01-03 08:00:00+00'),
    (104, 3, 'PAID', 200.00, '2025-01-03 08:00:00+00'),
    (105, 4, 'CANCELLED', 50.00, '2025-01-04 08:00:00+00');
~~~

Meaning:

| Customer | Order Count | Scenario |
|---|---:|---|
| An (1) | 0 | No orders |
| Binh (2) | 1 | Single row |
| Chi (3) | 3 | Multiple rows |
| Dung (4) | 1 | Single row with different status |
| Ha (5) | 0 | Another empty case |

Orders 103 and 104 share the same customer, status, amount, and timestamp, yet have different `order_id`s. These are **distinct rows with many identical values**, not primary-key duplicates.

### 2.4. Load Detail Lines

~~~sql
INSERT INTO order_items_lab
    (item_id, order_id, product_id, quantity, unit_price)
VALUES
    (1, 101, 900, 1, 120.00),
    (2, 102, 901, 1,  80.00),
    (3, 103, 900, 1, 100.00),
    (4, 103, 902, 2,  50.00),
    (5, 104, 900, 1, 100.00),
    (6, 104, 902, 2,  50.00),
    (7, 104, 902, 1,  50.00),
    (8, 105, 903, 1,  50.00);
~~~

Product 900 appears in multiple orders. Product 902 appears twice in order 104. If a query only projects `order_id` and `product_id`, those two lines look identical.

## 3. Testing Exact Row Counts of SELECT

### 3.1. Query Finding No Rows

~~~sql
SELECT order_id, status
FROM sales_orders_lab
WHERE customer_id = 1;
~~~

Result: **0 rows**.

What to verify:

- No exception is thrown just because there are no results.
- The application returns an empty list or not-found status per API contract.
- Columns are not read from an empty `ResultSet`.
- "No orders" is not turned into a "database error."

### 3.2. Query Returning Exactly One Row

~~~sql
SELECT order_id, status
FROM sales_orders_lab
WHERE customer_id = 2;
~~~

Result: one row, `order_id` 101.

What to verify:

- Code reads the row accurately.
- Status and values map to the right types.
- If the API expects a single unique result, it does not merely read the first row while ignoring extra rows.

### 3.3. Query Returning Multiple Rows

~~~sql
SELECT order_id, status
FROM sales_orders_lab
WHERE customer_id = 3
ORDER BY order_id;
~~~

Result has three rows: 102, 103, 104.

What to verify:

- All three rows are read.
- Loops do not terminate after the first row.
- Earlier results are not overwritten instead of accumulated into a list.
- Ordering is specified with `ORDER BY` when ordering is part of the contract.

### 3.4. Multiple Rows with Repeated Values

~~~sql
SELECT status
FROM sales_orders_lab
WHERE customer_id = 3
ORDER BY order_id;
~~~

Result:

~~~text
NEW
PAID
PAID
~~~

If the application receives two `PAID` values, that matches the query. Do not silently deduplicate them just because their `status` column matches.

### 3.5. Counting Rows in the Result

~~~sql
SELECT COUNT(*) AS row_count
FROM sales_orders_lab
WHERE customer_id = 3;
~~~

The result is 3. For `customer_id` 1, `COUNT(*)` returns **one row containing the value 0**, not an empty result set. This is a critical distinction between:

- Regular query with no matching rows: 0-row result set.
- Aggregate query without `GROUP BY`: typically still returns one summary row; `COUNT(*)` has value 0.

## 4. Distinguishing an Empty Result Set from One Row with a NULL Value

The following two results are not the same.

### 4.1. Zero Rows

~~~sql
SELECT order_id
FROM sales_orders_lab
WHERE order_id = -1;
~~~

No rows are returned. The application cannot read a NULL `order_id` from a row that does not exist.

### 4.2. One Row with a NULL Column

~~~sql
SELECT NULL::INTEGER AS order_id;
~~~

The result has **one row**, in which `order_id` is NULL.

### 4.3. Checking at the Application Layer

When reading a JDBC `ResultSet`:

~~~java
if (rs.next()) {
    int value = rs.getInt("some_value");
    boolean wasNull = rs.wasNull();
    // Row exists; column value may be NULL.
} else {
    // No row.
}
~~~

Never rely on the default primitive value returned by a driver to infer whether data exists. In JDBC, `getInt` on SQL NULL returns 0; check `wasNull()` when you need to distinguish real 0 from NULL.

## 5. SQL Uses Bag Semantics: Duplicate Rows Are Preserved

Standard SQL does not automatically deduplicate rows. Most operations follow **multiset/bag semantics**: a value may appear multiple times.

### 5.1. SELECT Without DISTINCT Preserves Duplicates

~~~sql
SELECT status
FROM sales_orders_lab
WHERE customer_id = 3;
~~~

The result has two `PAID` rows. Adding `DISTINCT`:

~~~sql
SELECT DISTINCT status
FROM sales_orders_lab
WHERE customer_id = 3;
~~~

The result has only `NEW` and `PAID`.

Two different answers for two different questions:

- Without `DISTINCT`: how many orders exist and what is the status of each?
- With `DISTINCT`: which distinct statuses does the customer have?

### 5.2. DISTINCT Does Not Modify Source Data

~~~sql
SELECT DISTINCT status
FROM sales_orders_lab;
~~~

only removes duplicates from **the query result set**. It does not delete duplicate orders from the table, create a `UNIQUE` constraint, or prevent duplicate data from being inserted later.

### 5.3. DISTINCT Across Multiple Columns

~~~sql
SELECT DISTINCT status, total_amount
FROM sales_orders_lab
ORDER BY status, total_amount;
~~~

The database eliminates duplicates across **the entire combination of selected columns**. Two rows with the same status but different amounts remain two distinct combinations.

### 5.4. COUNT(*) and COUNT(DISTINCT ...)

~~~sql
SELECT
    COUNT(*) AS order_rows,
    COUNT(DISTINCT status) AS distinct_statuses,
    COUNT(DISTINCT customer_id) AS customers_with_orders
FROM sales_orders_lab;
~~~

On the sample dataset:

| order_rows | distinct_statuses | customers_with_orders |
|---:|---:|---:|
| 5 | 3 | 3 |

`COUNT(*)` counts rows. `COUNT(DISTINCT status)` counts distinct non-NULL status values. `COUNT(DISTINCT customer_id)` counts customers with at least one order in the input set.

## 6. JOINs Can Multiply Rows

A common misconception is seeing duplicates after a JOIN and blaming the database for duplicating data. Usually that is the expected consequence of a one-to-many relationship.

### 6.1. One Customer with Three Orders

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers_lab AS c
JOIN sales_orders_lab AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_id = 3
ORDER BY o.order_id;
~~~

The result has three rows, repeating customer name `Chi` three times. One customer row matches three order rows.

### 6.2. LEFT JOIN Preserves Customers Without Orders

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers_lab AS c
LEFT JOIN sales_orders_lab AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
~~~

Result:

- Customer 1: one row with `order_id` NULL.
- Customer 2: one row with `order_id` 101.
- Customer 3: three rows with `order_id` 102, 103, 104.
- Customer 4: one row with `order_id` 105.
- Customer 5: one row with `order_id` NULL.

Total **7 result rows**, even though `customers_lab` has 5 rows and `sales_orders_lab` has 5 rows.

### 6.3. COUNT(*) After LEFT JOIN Can Miscount Intent

~~~sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS actual_order_count
FROM customers_lab AS c
LEFT JOIN sales_orders_lab AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Result:

| customer_id | joined_rows | actual_order_count |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 1 | 1 |
| 3 | 3 | 3 |
| 4 | 1 | 1 |
| 5 | 1 | 0 |

For customers without orders, `LEFT JOIN` creates a placeholder row with NULL order columns. Thus `COUNT(*)` is 1, while `COUNT(o.order_id)` is 0.

### 6.4. JOINing Two Child Tables Together Can Create a Product

Suppose an order has 2 detail lines and 3 payment records. JOINing both `order_items` and `payments` on `order_id` produces 2 × 3 = 6 rows for that order.

If you only want total item amount and total payment amount, do not sum directly after JOINing two one-to-many relationships because each item line repeats per payment record. Aggregate each child table first, then JOIN the aggregated results:

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items_lab
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    i.item_total,
    p.paid_total
FROM sales_orders_lab AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
    ON p.order_id = o.order_id;
~~~

In this example, the `payments` table only illustrates the relational pattern; create that table if you want to run the entire query. The lesson is to **aggregate each one-to-many side before joining** when the goal is one row per order.

### 6.5. EXISTS Does Not Multiply Parent Rows

If you only need to know whether a customer has orders, use `EXISTS`:

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers_lab AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders_lab AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Each customer appears at most once in the result, regardless of whether they have one or many orders. This differs from a direct JOIN.

## 7. Subqueries: 0, 1, and Multiple Rows Mean Different Things

A scalar subquery is a subquery used where a single value is expected.

### 7.1. Scalar Subquery Returning 0 Rows

~~~sql
SELECT
    c.customer_id,
    (
        SELECT o.total_amount
        FROM sales_orders_lab AS o
        WHERE o.customer_id = c.customer_id
          AND o.order_id = -1
    ) AS amount
FROM customers_lab AS c
WHERE c.customer_id = 1;
~~~

In PostgreSQL, a scalar subquery returning no rows evaluates to NULL.

### 7.2. Scalar Subquery Returning Exactly 1 Row

~~~sql
SELECT
    c.customer_id,
    (
        SELECT o.total_amount
        FROM sales_orders_lab AS o
        WHERE o.order_id = 101
    ) AS amount
FROM customers_lab AS c
WHERE c.customer_id = 2;
~~~

The result `amount` is 120.00.

### 7.3. Scalar Subquery Returning Multiple Rows

~~~sql
SELECT
    c.customer_id,
    (
        SELECT o.total_amount
        FROM sales_orders_lab AS o
        WHERE o.customer_id = 3
    ) AS amount
FROM customers_lab AS c
WHERE c.customer_id = 3;
~~~

In PostgreSQL, this query errors because the scalar subquery returned more than one row. The database does not silently pick the first row.

If the business needs a single value, specify the rule:

- `MAX(total_amount)` if the maximum value is needed.
- `MIN(created_at)` if the earliest timestamp is needed.
- `ORDER BY ... LIMIT 1` if the latest record by an explicit criterion is needed.
- `UNIQUE` constraint if the relationship is supposed to have at most one row.

Do not slap `LIMIT 1` on merely to hide the fact that data has multiple rows violating your assumption.

### 7.4. Use IN When Multiple Rows Are Acceptable

~~~sql
SELECT customer_id, customer_name
FROM customers_lab
WHERE customer_id IN (
    SELECT customer_id
    FROM sales_orders_lab
    WHERE status = 'PAID'
)
ORDER BY customer_id;
~~~

`IN` accepts a subquery returning multiple values. Duplicates in the subquery set do not cause a customer to repeat in the outer query output.

### 7.5. EXISTS and IN

`EXISTS` answers whether at least one matching row exists. `IN` checks whether a value belongs to the result set. When child data has duplicates, both generally preserve each outer row once because the condition is a predicate, though NULLs can affect `NOT IN` logic.

Specifically:

~~~sql
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM sales_orders_lab AS o
)
~~~

if the subquery set contains NULL, `NOT IN` can evaluate to UNKNOWN for all rows. For non-existence checks, `NOT EXISTS` is usually easier to express correctly:

~~~sql
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders_lab AS o
    WHERE o.customer_id = c.customer_id
)
~~~

## 8. Aggregates Over Empty Sets and Multiple Rows

Aggregate functions do not share the same return behavior on empty inputs.

### 8.1. COUNT Returns 0

~~~sql
SELECT COUNT(*) AS order_count
FROM sales_orders_lab
WHERE customer_id = 1;
~~~

The result is one row: `order_count = 0`.

### 8.2. SUM, AVG, MIN, MAX Over an Empty Set

~~~sql
SELECT
    COUNT(*) AS n,
    SUM(total_amount) AS total,
    AVG(total_amount) AS average,
    MIN(total_amount) AS minimum,
    MAX(total_amount) AS maximum
FROM sales_orders_lab
WHERE customer_id = 1;
~~~

In PostgreSQL and many DBMSs:

| n | total | average | minimum | maximum |
|---:|---|---|---|---|
| 0 | NULL | NULL | NULL | NULL |

`COUNT` returns 0; the remaining aggregates usually return NULL when there are no input values. Never assume `SUM` over an empty set is 0.

### 8.3. COALESCE When Business Rules Want 0

~~~sql
SELECT
    COALESCE(SUM(total_amount), 0) AS total_amount
FROM sales_orders_lab
WHERE customer_id = 1;
~~~

The result is 0.00. `COALESCE` expresses a business decision: treat the sum of an empty set as 0 in this report.

### 8.4. GROUP BY Does Not Create Groups for Missing Keys

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM sales_orders_lab
GROUP BY customer_id
ORDER BY customer_id;
~~~

Only `customer_id`s present in `sales_orders_lab` appear. Customers 1 and 5 have no group.

If a report needs all customers, including those without orders, start from `customers` and `LEFT JOIN`:

~~~sql
SELECT
    c.customer_id,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_amount
FROM customers_lab AS c
LEFT JOIN sales_orders_lab AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
~~~

Count `COUNT(o.order_id)`, not `COUNT(*)`, so orderless customers get counted as 0.

### 8.5. DISTINCT Aggregates Change Semantics

~~~sql
SELECT
    COUNT(*) AS rows_count,
    COUNT(DISTINCT total_amount) AS distinct_amounts,
    SUM(total_amount) AS sum_all_orders,
    SUM(DISTINCT total_amount) AS sum_distinct_amounts
FROM sales_orders_lab
WHERE customer_id = 3;
~~~

For customer 3, with three orders of 80, 200, 200:

- `rows_count` = 3.
- `distinct_amounts` = 2.
- `sum_all_orders` = 480.
- `sum_distinct_amounts` = 280.

`SUM(DISTINCT total_amount)` is usually **not** total revenue if two valid orders share the same value. Only use `DISTINCT` when the business asks for the sum of distinct price levels.

## 9. Testing GROUP BY, HAVING, and Duplicates

### 9.1. Groups with Multiple Rows

~~~sql
SELECT
    customer_id,
    status,
    COUNT(*) AS order_count
FROM sales_orders_lab
GROUP BY customer_id, status
ORDER BY customer_id, status;
~~~

Customer 3 has two `PAID` rows in the same group, so `order_count` is 2.

### 9.2. HAVING Filtering by Count

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM sales_orders_lab
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
~~~

Only customer 3 is returned. This query should be tested with:

- Zero groups meeting the condition.
- Exactly one group meeting the condition.
- Multiple groups meeting the condition.
- One group right at the threshold and one above it.

### 9.3. Duplicates Can Skew COUNT After JOIN

If a child table has multiple matching rows, `COUNT(*)` after JOIN counts matched row pairs. If you need unique orders:

~~~sql
COUNT(DISTINCT o.order_id)
~~~

If you need detail-line count:

~~~sql
COUNT(i.item_id)
~~~

Name aliases after what is being counted to avoid confusing "joined rows" with "orders" or "customers."

## 10. Window Functions and Tied Rows

Window functions usually operate over multiple rows while preserving every input row.

### 10.1. ROW_NUMBER

~~~sql
SELECT
    order_id,
    customer_id,
    total_amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC, order_id DESC
    ) AS row_num
FROM sales_orders_lab
ORDER BY customer_id, row_num;
~~~

For customer 3, three rows are numbered 1, 2, 3. Include `order_id` in `ORDER BY` so numbering is deterministic when `created_at` values tie.

### 10.2. RANK and DENSE_RANK

If two orders share `created_at`:

~~~sql
SELECT
    order_id,
    customer_id,
    created_at,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC
    ) AS rnk,
    DENSE_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY created_at DESC
    ) AS dense_rnk
FROM sales_orders_lab
WHERE customer_id = 3
ORDER BY created_at DESC, order_id;
~~~

Orders 103 and 104 share the same timestamp:

- `RANK` gives both rank 1 and skips to rank 3 for the next row.
- `DENSE_RANK` gives both rank 1 and uses rank 2 for the next row.

If you add `order_id` to `RANK`'s `ORDER BY`, the two rows no longer tie. So the columns in the window `ORDER BY` must match the business question: rank by timestamp or assign a unique sequence per row?

### 10.3. Window Functions on an Empty Set

If `WHERE` filters out all rows, a window query returns 0 rows. Window functions do not synthesize a summary row the way an ungrouped aggregate does.

## 11. Testing UPDATE and DELETE with 0, 1, and Multiple Rows

Not only `SELECT` needs cardinality coverage. DML also has three key cases.

### 11.1. UPDATE Matching Zero Rows

~~~sql
UPDATE sales_orders_lab
SET status = 'REVIEW'
WHERE order_id = -1
RETURNING order_id, status;
~~~

The `RETURNING` output has 0 rows. The affected row count is 0. This is not necessarily an SQL error; the target may not exist or the predicate may not match.

The application must decide:

- Return 404 when updating a nonexistent resource.
- Return a no-op result for batch updates.
- Report an optimistic locking conflict when a version mismatches.

### 11.2. UPDATE Matching Exactly One Row

~~~sql
UPDATE sales_orders_lab
SET status = 'SHIPPED'
WHERE order_id = 101
RETURNING order_id, status;
~~~

One row returned. Verify both the new value and the affected row count.

### 11.3. UPDATE Matching Multiple Rows

~~~sql
UPDATE sales_orders_lab
SET status = 'REVIEW'
WHERE customer_id = 3
RETURNING order_id, status;
~~~

Three rows returned. If application code reads only the first row from `RETURNING`, it silently misses the other two even though the database updated all three.

### 11.4. Using Transactions to Test DML Safely

Data-mutating lab examples should run inside a transaction:

~~~sql
BEGIN;

UPDATE sales_orders_lab
SET status = 'REVIEW'
WHERE customer_id = 3
RETURNING order_id, status;

ROLLBACK;
~~~

`ROLLBACK` restores data to its pre-transaction state. In real applications, commit or rollback depends on business outcomes and errors—not always rollback.

### 11.5. DELETE 0/1/N

~~~sql
BEGIN;

DELETE FROM sales_orders_lab
WHERE order_id = -1
RETURNING order_id;

DELETE FROM sales_orders_lab
WHERE order_id = 101
RETURNING order_id;

DELETE FROM sales_orders_lab
WHERE customer_id = 3
RETURNING order_id;

ROLLBACK;
~~~

These three statements delete 0, 1, and 3 rows respectively inside a transaction and then roll back. Check affected row counts and effects on child tables with FKs. If `ON DELETE CASCADE` is configured, child deletions must also be understood and tested.

## 12. UNIQUE Constraints and Testing Duplicates

If an attribute must be unique, enforce it in the database rather than relying solely on application checks.

### 12.1. UNIQUE on Email

~~~sql
ALTER TABLE customers_lab
ADD CONSTRAINT uq_customers_lab_email UNIQUE (email);
~~~

Try inserting an existing email:

~~~sql
INSERT INTO customers_lab
    (customer_id, customer_name, email)
VALUES
    (6, 'An copy', 'an@example.test');
~~~

The database rejects it due to duplicate email. Tests should verify:

- No new row is inserted.
- The error maps to an appropriate conflict/validation response.
- Transaction state is handled cleanly after the error.
- The application does not return a false success response.

### 12.2. Multi-Column Unique

If external codes only need to be unique per tenant:

~~~sql
CREATE TABLE external_records_lab (
    record_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    external_code TEXT NOT NULL,
    UNIQUE (tenant_id, external_code)
);
~~~

Two tenants can use the same `external_code`, but the same tenant cannot have two rows with the same pair.

Testing:

~~~sql
INSERT INTO external_records_lab VALUES
    (1, 10, 'EXT-100'),
    (2, 20, 'EXT-100');
~~~

Both rows are valid because the tenants differ. Trying to insert `(3, 10, 'EXT-100')` must be rejected.

### 12.3. NULL and UNIQUE

`UNIQUE` rules for NULL vary in detail across DBMSs and versions. By default, PostgreSQL allows multiple NULLs in a `UNIQUE` column because NULLs are not considered equal under standard uniqueness rules; PostgreSQL also offers `NULLS NOT DISTINCT` in supporting versions.

If the business requires every row to have a unique, non-NULL value, use both:

~~~sql
email TEXT NOT NULL UNIQUE
~~~

Do not only test two identical non-NULL values; also test NULL according to your DBMS rules and actual constraints.

### 12.4. Duplicates Outside Unique Keys Remain Valid

Two orders sharing `total_amount` do not violate `PRIMARY KEY` or `UNIQUE(order_id)`. Do not add `UNIQUE(total_amount)` merely because sample data happens to have duplicate values.

## 13. UPSERT: Testing Fresh Inserts and Conflicts

PostgreSQL supports `INSERT ... ON CONFLICT`.

### 13.1. Inserting a New Record

~~~sql
CREATE TABLE inventory_lab (
    product_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL
);

INSERT INTO inventory_lab (product_id, quantity)
VALUES (900, 5)
ON CONFLICT (product_id)
DO UPDATE SET quantity = EXCLUDED.quantity
RETURNING product_id, quantity;
~~~

The first time, there is no conflict; the row is inserted.

### 13.2. Re-Running with the Same Key

~~~sql
INSERT INTO inventory_lab (product_id, quantity)
VALUES (900, 8)
ON CONFLICT (product_id)
DO UPDATE SET quantity = EXCLUDED.quantity
RETURNING product_id, quantity;
~~~

The second time, the key already exists; the row is updated to `quantity` 8. The `RETURNING` output still has one row.

### 13.3. Not Every Conflict Should UPDATE

If the same external key is sent again with a different payload, the application must decide:

- Is this an idempotent retry that preserves or updates data per rule?
- Is this a business conflict that must raise an error?
- Is this a duplicate record that must be logged for investigation?

`ON CONFLICT DO UPDATE` is a technical mechanism, not an automatic business-semantics decision. Test fresh inserts, no-op conflicts, mutating conflicts, and other constraints not handled by the conflict target.

## 14. Testing EXISTS, NOT EXISTS, and Duplicate Data

`EXISTS` only cares whether at least one matching row exists:

~~~sql
SELECT c.customer_id
FROM customers_lab AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders_lab AS o
    WHERE o.customer_id = c.customer_id
);
~~~

Whether customer 3 has three orders or three hundred, they still appear once in the outer result.

`NOT EXISTS`:

~~~sql
SELECT c.customer_id
FROM customers_lab AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders_lab AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Result: 1 and 5.

The test suite should include:

- Zero child rows.
- One child row.
- Multiple child rows.
- Multiple child rows with identical compared values.
- NULL values if allowed by schema.

Duplicates in the child table do not multiply parent rows in `EXISTS`, though they can affect `JOIN`, `COUNT`, and `NOT IN`.

## 15. Pagination with Tied Rows and Duplicates

### 15.1. Incomplete ORDER BY Creates Non-Deterministic Order

~~~sql
SELECT order_id, created_at
FROM sales_orders_lab
ORDER BY created_at DESC;
~~~

Orders 103 and 104 share the same `created_at`. The database makes no ordering guarantee between them without an additional tie-breaker.

Add a tie-breaker:

~~~sql
SELECT order_id, created_at
FROM sales_orders_lab
ORDER BY created_at DESC, order_id ASC;
~~~

### 15.2. Pagination Can Repeat or Skip Rows

If two requests fetch consecutive pages using a non-unique `ORDER BY`, rows sharing the same sort key can swap positions between runs. When using `OFFSET`, rows inserted or deleted between requests can also shift row positions.

Verify:

- The first page has the exact page size.
- The last page has fewer rows or is empty.
- No rows repeat across pages within the defined snapshot/test condition.
- No rows are skipped when data is unchanged.
- Rows tied on the sort key are ordered by the tie-breaker.
- Rules for handling new data between requests are specified.

### 15.3. Keyset Pagination

With `created_at DESC, order_id ASC`, the previous page's cursor can hold both `created_at` and `order_id`:

~~~sql
SELECT order_id, created_at, total_amount
FROM sales_orders_lab
WHERE (created_at, order_id) < ($1, $2)
ORDER BY created_at DESC, order_id ASC
LIMIT $3;
~~~

Note: the tuple comparison above is illustrative and needs its comparison operators adjusted to match each column's sort direction. When sort directions are mixed, an explicit lexicographic predicate typically takes the form:

~~~sql
WHERE created_at < $1
   OR (created_at = $1 AND order_id > $2)
~~~

The cursor must include enough columns to form a total unique ordering and must handle NULLs consistently with `ORDER BY`.

## 16. Testing Duplicates Caused by JOINs

A query can yield more rows than expected without any duplicate records existing in the source tables.

### 16.1. Inspect Row Counts Before and After JOIN

~~~sql
SELECT COUNT(*) AS order_count
FROM sales_orders_lab;

SELECT COUNT(*) AS item_join_rows
FROM sales_orders_lab AS o
JOIN order_items_lab AS i
    ON i.order_id = o.order_id;
~~~

The orders table has 5 rows; JOINing with order lines produces 8 rows because each order has a different number of detail lines.

### 16.2. Detecting One-to-Many Relationships

~~~sql
SELECT order_id, COUNT(*) AS item_count
FROM order_items_lab
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY order_id;
~~~

Order 103 has 2 lines; order 104 has 3 lines. This is not a bug if an order can contain multiple products/lines.

### 16.3. When One Row per Order Is Needed

Aggregate detail lines first:

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS calculated_total,
        COUNT(*) AS line_count
    FROM order_items_lab
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.total_amount,
    i.calculated_total,
    i.line_count
FROM sales_orders_lab AS o
LEFT JOIN item_totals AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id;
~~~

The `item_totals` CTE has at most one row per `order_id` due to `GROUP BY`. JOINing that result preserves one row per order.

### 16.4. Do Not Use DISTINCT to Mask JOIN Bugs

If totals were multiplied by JOINing two child tables, adding `DISTINCT` to `SELECT` may make the output look less duplicated without fixing the wrong arithmetic. Determine the cardinality of each relationship and aggregate properly before JOINing.

## 17. Testing Repositories and the Application Layer

Correct SQL does not guarantee that application code reads the result properly. Test the entire path from repository to returned objects.

### 17.1. Repository Returning a List

A method like `findOrdersByCustomer` should normally return a list:

~~~java
List<Order> findOrdersByCustomer(long customerId);
~~~

The `List` contract allows:

- An empty list when no rows match.
- One element.
- Multiple elements.

Tests should assert size and contents, not merely `assertNotNull(list)`.

### 17.2. Repository Returning Optional

A lookup by unique key can return:

~~~java
Optional<Order> findById(long orderId);
~~~

`Optional` fits when the result can be 0 or 1 row. It is not a safe way to handle a query that might return multiple rows. If the query is not guaranteed unique and code just grabs the first row, duplicates stay hidden.

### 17.3. Repository Returning a Single Object

If a method is defined as a unique lookup by external code:

~~~java
Order findUniqueByExternalCode(String code);
~~~

it needs an appropriate `UNIQUE` constraint in the database or explicit checking logic. Using `LIMIT 1` alone does not guarantee uniqueness.

### 17.4. Checking Affected Row Count

JDBC:

~~~java
int affected = ps.executeUpdate();

if (affected == 0) {
    // No matching rows or no changes per driver semantics.
} else if (affected == 1) {
    // One row.
} else {
    // Multiple rows: verify this is the expected outcome.
}
~~~

Reported row counts can depend on the DBMS/driver and statement type. For an `UPDATE` setting a column to its current value, some systems report matched rows while others have specific rules for actually changed rows. Know your driver/database contract.

## 18. Cardinality Test Matrix

Not every query needs every case in the exact same way. Choose tests from the matrix based on possible cardinalities and query risk.

| Case | Prepared Data | What to Verify |
|---|---|---|
| 0 rows | No matching records | Empty list, COUNT = 0, no bogus row reads |
| 1 row | One matching record | Accurate mapping, NULL values handled |
| N rows | Multiple matching records | All read, none dropped, proper ordering |
| Two rows with same value | Same status/amount | Duplicates kept unless DISTINCT |
| Two rows with identical projection | Different keys, same SELECT columns | Understand DISTINCT and bag semantics |
| Parent with no children | LEFT JOIN | Parent kept, COUNT(child.key) = 0 |
| Parent with one child | 1:1 case | One result row |
| Parent with many children | 1:N relationship | Expected row multiplication |
| Multiple parents, many children | Multiple grouped relations | Aggregates not multiplied incorrectly |
| NULL data | Nullable columns | COUNT(col), SUM, NOT IN, sorting |
| Duplicate key | UNIQUE violation | Database rejects or UPSERT works |
| Multiple rows with same sort key | Tied timestamps/amounts | Tie-breaker and stable pagination |

### 18.1. Choosing Tests by Query Contract

- Lookup by `PRIMARY KEY`: focus on 0 and 1; multiple rows must be prevented by the constraint.
- Lookup by non-unique email: test 0, 1, and multiple rows until data rules enforce uniqueness.
- `GROUP BY` reports: test empty source, one group, multiple groups, and groups with duplicates.
- 1:N `JOIN`: test zero children, one child, and multiple children.
- Keyed `UPDATE`: test 0/1; batch `UPDATE`: test 0/1/N.
- Pagination: test 0, fewer than page size, exact page size, multiple pages, and tied rows.

## 19. Fixtures: Test Data Must Be Reproducible

A fixture is deliberately prepared data enabling a test to run against a known database state.

### 19.1. Build Small, Understandable Fixtures

A good fixture:

- Has stable, readable keys.
- Has each row serving a specific scenario.
- Does not depend on leftover data from previous tests.
- Can be reloaded repeatedly.
- Avoids current timestamps unless needed.
- Does not assume physical table ordering.

The dataset in Section 2 is an example: customers 1/5 have no orders; customers 2/4 have one order; customer 3 has three orders; orders 103/104 share many identical values.

### 19.2. Test Isolation

Common approaches:

- Run each test inside a transaction and roll back if supported by the framework.
- Use a dedicated schema/database for the test suite.
- Create and tear down fixtures via migrations/test setup.
- Use ephemeral database containers for integration tests.

Never run destructive tests on shared or production databases.

### 19.3. Avoid Order-Dependent Tests

A test must not require another test to run first to create its data. Each test or test group must establish its own required state.

### 19.4. Do Not Rely on INSERT Order

Databases do not guarantee `SELECT` returns rows in `INSERT` order. If assertions require a specific order, the query must have `ORDER BY`.

## 20. Assertions: Checking Counts and Contents

### 20.1. Asserting an Empty List

~~~java
assertNotNull(result);
assertTrue(result.isEmpty());
~~~

If the contract returns `Optional`, assert `Optional.empty()`. If the API returns a page, check empty content and corresponding metadata.

### 20.2. Asserting One Row

~~~java
assertEquals(1, result.size());
assertEquals(101L, result.get(0).id());
assertEquals("PAID", result.get(0).status());
~~~

### 20.3. Asserting Multiple Rows

~~~java
assertEquals(3, result.size());
assertEquals(
    Set.of(102L, 103L, 104L),
    result.stream()
        .map(Order::id)
        .collect(Collectors.toSet())
);
~~~

If ordering is part of the contract:

~~~java
assertEquals(
    List.of(104L, 103L, 102L),
    result.stream().map(Order::id).toList()
);
~~~

If ordering is not part of the contract, compare by keys or sets instead of coupling tests to unguaranteed ordering.

### 20.4. Asserting Duplicates

~~~java
assertEquals(
    List.of("NEW", "PAID", "PAID"),
    result.stream().map(Order::status).toList()
);
~~~

This assertion verifies that duplicate `PAID` values are preserved. If the test only checked `Set.of("NEW", "PAID")`, it would miss bugs that drop multiplicity.

### 20.5. Asserting Affected Row Counts

~~~java
assertEquals(0, repository.updateStatus(-1L, "PAID"));
assertEquals(1, repository.updateStatus(101L, "PAID"));
assertEquals(3, repository.updateStatusForCustomer(3L, "REVIEW"));
~~~

This demonstrates all three cardinalities. Tests should also inspect post-`UPDATE` data to ensure both affected counts and updated values are accurate.

## 21. Property-Based Testing and Invariants

Beyond fixed fixtures, you can check properties that must hold across many automatically generated datasets.

### 21.1. Row Count Equals Element Count

For a set of unique `order_id`s:

~~~sql
SELECT COUNT(*) FROM sales_orders_lab;
~~~

must equal the number of fixture rows inserted.

### 21.2. Sum of Group Sums Equals Global Sum

If every order belongs to exactly one customer:

~~~sql
SELECT SUM(customer_total)
FROM (
    SELECT customer_id, SUM(total_amount) AS customer_total
    FROM sales_orders_lab
    GROUP BY customer_id
) AS grouped;
~~~

must equal `SUM(total_amount)` on the source table, provided filters and NULL semantics remain consistent.

### 21.3. JOIN and EXISTS Do Not Change the Parent Key Set

The set of customers with at least one order:

~~~sql
SELECT customer_id
FROM customers_lab c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders_lab o
    WHERE o.customer_id = c.customer_id
);
~~~

must match the set of `DISTINCT customer_id` from the orders table in the sample data. `JOIN` may repeat `customer_id`, yet `DISTINCT` over the JOIN result must yield the exact same key set.

### 21.4. UNIQUE Invariant

After any valid write, no two rows share the same unique key. You can check with:

~~~sql
SELECT email, COUNT(*)
FROM customers_lab
GROUP BY email
HAVING COUNT(*) > 1;
~~~

The result must be empty if `email` is unique. Better yet, let a `UNIQUE` constraint enforce the invariant even under concurrent writes.

### 21.5. Operation Idempotency

If an API has a "mark order as PAID" operation, running it twice can yield the same final state. By contrast, "increment quantity by 1" is not idempotent if run twice.

Retry tests should verify:

- Is the same request ID processed once?
- Does a unique idempotency key prevent duplicate rows?
- Does `UPSERT` avoid unintended overwrites?
- Can a retry after timeout trigger duplicate side effects?

## 22. Concurrency Testing and Mutating Data State

A cardinality test suite should also consider data changing between check and write.

### 22.1. Race Between Existence Check and INSERT

Unsafe pattern:

~~~sql
SELECT 1
FROM customers_lab
WHERE email = 'new@example.test';

-- If not found, the application then INSERTs.
~~~

Two transactions can both observe no matching email, and then both `INSERT`. If email must be unique, a `UNIQUE` constraint is the final line of defense.

### 22.2. Conditional UPDATE No Longer Matches

One session reads status `NEW`, then another transaction updates it to `PAID`. When the first session executes an `UPDATE` requiring `status = 'NEW'`, affected rows may be 0.

~~~sql
UPDATE sales_orders_lab
SET status = 'CANCELLED'
WHERE order_id = 101
  AND status = 'NEW';
~~~

A 0-row result can signify an optimistic concurrency conflict. Do not treat every 0-row `UPDATE` as a system crash.

### 22.3. Isolation Levels Affect Read Counts

Inside a transaction, the rows visible to a query depend on isolation level and snapshot timing. When testing concurrency:

- Specify the isolation level.
- Use two separate connections.
- Synchronize read/write points using barriers or controlled locks.
- Verify final state and affected row counts.
- Avoid fixed `sleep` delays to coordinate tests when better synchronization primitives exist.

### 22.4. Duplicates During Retries

If a worker emits the same event twice, the database can end up with two identical rows unless a unique event key exists. Create a unique constraint on `event_id` or an idempotency key when the business requires once-only recording.

## 23. Using EXPLAIN When Debugging Unexpected Row Counts

`EXPLAIN` shows how the database plans to execute a query; `EXPLAIN ANALYZE` executes the query and reports actual row counts per plan node.

PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.customer_id,
    o.order_id
FROM customers_lab AS c
JOIN sales_orders_lab AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_id = 3;
~~~

When investigating row counts:

- Compare estimated rows against actual rows.
- Check whether `JOIN` nodes expand rows in line with relationship cardinality.
- Check whether filters drop more rows than expected.
- Check whether JOIN conditions are missing key columns.
- Check whether a right-hand relation has unexpected duplicate keys.

`EXPLAIN ANALYZE` executes the statement. For `UPDATE`/`DELETE`/`INSERT`, it mutates data; use transactions and `ROLLBACK` in test environments.

## 24. Debugging Workflow When Row Counts Are Wrong

When an API returns 0, 1, or N rows unexpectedly, inspect in order:

1. **Count sources:** how many matching rows actually exist in parent and child tables?
2. **Inspect predicates:** does any `WHERE` condition drop rows unexpectedly?
3. **Inspect NULLs:** could any comparison evaluate to UNKNOWN?
4. **Inspect JOIN keys:** do JOIN conditions include all key columns?
5. **Inspect cardinality:** is the relationship 1:1, 1:N, or N:N?
6. **Inspect duplicates:** do duplicates exist in source data or arise from a JOIN?
7. **Inspect aggregates:** are `COUNT(*)` vs. `COUNT(column)` and `DISTINCT` semantically right?
8. **Inspect ORDER BY:** is ordering deterministic when paginating?
9. **Inspect transactions:** did snapshots or concurrent writes alter the data?
10. **Inspect application layer:** is `ResultSet`/list/`Optional` being read or mapped incorrectly?

Helpful diagnostic queries:

~~~sql
-- Total source rows.
SELECT COUNT(*) FROM sales_orders_lab;

-- Count by grouping key.
SELECT customer_id, COUNT(*)
FROM sales_orders_lab
GROUP BY customer_id
ORDER BY customer_id;

-- Find keys with multiple rows.
SELECT customer_id, COUNT(*)
FROM sales_orders_lab
GROUP BY customer_id
HAVING COUNT(*) > 1;

-- Find parent rows with repeated foreign keys in child table.
SELECT order_id, COUNT(*)
FROM order_items_lab
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

These queries help separate source-data duplicates from JOIN-induced duplicates.

## 25. Common Pitfalls

### Pitfall 1 — Only Testing Non-Empty Tables

Queries may succeed with multiple rows while failing on empty results. Always include no-result tests when allowed by business rules.

### Pitfall 2 — Assuming SELECT Always Returns One Row

A search predicate can return 0 or N rows. Use `List`, `Optional`, or an API matching the true cardinality.

### Pitfall 3 — Using Optional to Hide Multi-Row Queries

`Optional` only models 0 or 1 value. If a query can return multiple rows, use `List` or enforce uniqueness via constraints.

### Pitfall 4 — Using LIMIT 1 to Hide Duplicates

`LIMIT 1` does not fix duplicate data and picks an arbitrary row without `ORDER BY`. Define a deterministic selection rule or enforce `UNIQUE`.

### Pitfall 5 — Thinking SELECT Automatically Deduplicates Rows

SQL retains duplicates via bag semantics. Only `DISTINCT` or specific operations alter multiplicity.

### Pitfall 6 — Using DISTINCT to Fix a Broken JOIN

`DISTINCT` hides symptoms without fixing Cartesian multiplication from missing JOIN predicates or bad aggregates.

### Pitfall 7 — COUNT(*) After LEFT JOIN to Count Child Rows

Placeholder rows are counted by `COUNT(*)`. Use `COUNT` on a non-NULL child key.

### Pitfall 8 — Confusing COUNT(column) with COUNT(*)

`COUNT(column)` skips NULL; `COUNT(*)` counts rows. They diverge when columns contain NULL or outer joins introduce placeholders.

### Pitfall 9 — Assuming SUM Over an Empty Set Is 0

`SUM` generally returns NULL when there are no values. Use `COALESCE` when the business wants 0.

### Pitfall 10 — Assuming GROUP BY Creates Groups for Missing Keys

`GROUP BY` only forms groups from input rows. To include every customer, start from `customers` and `LEFT JOIN`.

### Pitfall 11 — Scalar Subquery Returning Multiple Rows

In PostgreSQL, a multi-row scalar subquery throws an error. Use an aggregate, an explicit selection rule, or a unique constraint.

### Pitfall 12 — NOT IN Encountering NULL

NULL in the subquery set can turn `NOT IN` into UNKNOWN. `NOT EXISTS` usually expresses non-existence checks more safely.

### Pitfall 13 — JOINing Two Child Tables Multiplying Totals

Two 1:N relationships create a row product. Pre-aggregate each child table before JOINing when one row per parent is needed.

### Pitfall 14 — Treating Two Rows with the Same Status as Bad Duplicates

Status is usually not unique. Identify business keys before deleting rows or adding constraints.

### Pitfall 15 — Not Testing UNIQUE Under Concurrency

Application-level existence checks do not stop two concurrent transactions from `INSERT`ing. Rely on database `UNIQUE` constraints as the safeguard.

### Pitfall 16 — Only Testing UNIQUE with Non-NULL Values

NULL has special rules that vary across DBMSs/versions. Test exact semantics and pair with `NOT NULL` when required.

### Pitfall 17 — Treating 0-Row UPDATE as Always Successful

Applications must distinguish not-found, conflict, no-op, and unmatched batch updates.

### Pitfall 18 — Multi-Row UPDATE Reading Only One RETURNING Row

The database may have updated N rows. Applications must consume the full result or check affected row counts per contract.

### Pitfall 19 — Pagination Missing a Tie-Breaker

Rows sharing the sort key can reorder unpredictably. Add a unique key to `ORDER BY`.

### Pitfall 20 — Tests Depending on Physical Row Order

Without `ORDER BY`, result order is not guaranteed. Assertions must match the actual contract.

### Pitfall 21 — Tests Relying on Leftover Data

An earlier test can change outcomes for a later test. Use isolated fixtures, transaction rollbacks, or dedicated databases.

### Pitfall 22 — Checking Size Without Checking Contents

A list of three rows can still hold the wrong three IDs. Assert keys, values, and ordering when relevant.

### Pitfall 23 — Converting a List to a Set and Losing Duplicates

Sets discard duplicates. If multiplicity matters, compare a `List` or multiset.

### Pitfall 24 — Failing to Distinguish 0 Rows from One NULL Row

A `ResultSet` with one row containing a NULL column differs from an empty `ResultSet`. Check `next()` and `wasNull()` properly.

### Pitfall 25 — Running EXPLAIN ANALYZE DML on Real Data

`ANALYZE` executes the statement. DML mutates data; use transactions/rollbacks in test environments.

## 26. Practice Exercises with Answers

Exercises use the dataset from Section 2 unless stated otherwise.

### Exercise 1 — Customer Without Orders

Write a query finding orders for customer 1.

~~~sql
SELECT *
FROM sales_orders_lab
WHERE customer_id = 1;
~~~

**Answer:** 0 rows.

### Exercise 2 — Customer with One Order

Find orders for customer 2.

**Answer:** one row, `order_id` 101.

### Exercise 3 — Customer with Multiple Orders

Find orders for customer 3, ordered by `order_id`.

**Answer:** three rows, `order_id` 102, 103, 104.

### Exercise 4 — Duplicates in Projection

~~~sql
SELECT status
FROM sales_orders_lab
WHERE customer_id = 3
ORDER BY order_id;
~~~

**Answer:** `NEW`, `PAID`, `PAID`. Both `PAID` values must be kept because `DISTINCT` is absent.

### Exercise 5 — Removing Duplicate Values

Add `DISTINCT` to the query in Exercise 4. How many rows?

**Answer:** two rows: `NEW` and `PAID`.

### Exercise 6 — Counting Total Orders

~~~sql
SELECT COUNT(*)
FROM sales_orders_lab
WHERE customer_id = 1;
~~~

**Answer:** one result row containing 0.

### Exercise 7 — SUM Over an Empty Set

Run `SUM(total_amount)` for customer 1. What is the result?

**Answer:** NULL in PostgreSQL; use `COALESCE` if 0 is desired.

### Exercise 8 — LEFT JOIN

`LEFT JOIN` customers with orders. How many result rows does customer 1 produce?

**Answer:** one placeholder row with NULL order columns.

### Exercise 9 — COUNT After LEFT JOIN

For customer 1, compare `COUNT(*)` and `COUNT(o.order_id)`.

**Answer:** `COUNT(*)` = 1; `COUNT(o.order_id)` = 0.

### Exercise 10 — EXISTS

Find customers with at least one order using `EXISTS`.

**Answer:** customers 2, 3, 4. Each customer appears once even though customer 3 has three orders.

### Exercise 11 — NOT EXISTS

Find customers without orders.

**Answer:** customers 1 and 5.

### Exercise 12 — Empty Scalar Subquery

What does a scalar subquery returning 0 rows evaluate to in PostgreSQL?

**Answer:** NULL.

### Exercise 13 — Multi-Row Scalar Subquery

What happens when a scalar subquery fetches `total_amount` for customer 3?

**Answer:** an error because it returns more than one row.

### Exercise 14 — IN and Duplicates

A subquery of `customer_id`s for PAID orders has duplicates. Does `IN` cause customer 3 to appear three times?

**Answer:** No. The `IN` predicate does not multiply outer rows; the outer result lists each customer once without another JOIN.

### Exercise 15 — COUNT DISTINCT

Count the distinct statuses among customer 3's orders.

**Answer:** 2.

### Exercise 16 — SUM and SUM DISTINCT

For customer 3 with amounts 80, 200, 200, what are the two sums?

**Answer:** `SUM` = 480; `SUM(DISTINCT)` = 280.

### Exercise 17 — JOINing Detail Lines

How many rows result from JOINing all orders with `order_items_lab`?

**Answer:** 8 rows because there are 8 detail lines.

### Exercise 18 — Finding Multi-Line Orders

Use `GROUP BY order_id HAVING COUNT(*) > 1`.

**Answer:** order 103 has 2 lines; order 104 has 3 lines.

### Exercise 19 — Unmatched UPDATE

How many rows are affected by `UPDATE` where `order_id = -1`?

**Answer:** 0.

### Exercise 20 — UPDATE for Customer 3

How many rows are affected by `UPDATE`ing status for customer 3?

**Answer:** 3 rows.

### Exercise 21 — UNIQUE Email

Insert email `an@example.test` a second time after creating the `UNIQUE` constraint. Result?

**Answer:** the database rejects it due to a unique violation.

### Exercise 22 — Multi-Column UNIQUE

Are two rows with different tenants and the same `external_code` valid under `UNIQUE(tenant_id, external_code)`?

**Answer:** Yes. Only the pair of values must be unique.

### Exercise 23 — ROW_NUMBER

Why should `order_id` be added to `ROW_NUMBER`'s `ORDER BY` when `created_at` values can tie?

**Answer:** to make row numbering stable and deterministic.

### Exercise 24 — RANK and DENSE_RANK

Two orders tie for first place with the same timestamp. What is the next rank?

**Answer:** `RANK` jumps to 3; `DENSE_RANK` is 2.

### Exercise 25 — Pagination

A table has multiple rows sharing `created_at`. Is `ORDER BY created_at` alone enough for stable pagination?

**Answer:** No. Add a unique key such as `order_id` as a tie-breaker.

### Exercise 26 — Does DISTINCT Modify Data?

Does `SELECT DISTINCT status` delete duplicates in the table?

**Answer:** No. It only eliminates duplicates in the query result set.

### Exercise 27 — COUNT(*) and COUNT(column)

An outer join produces a placeholder row with NULL `order_id`. How do the two `COUNT`s differ?

**Answer:** `COUNT(*)` counts the placeholder row; `COUNT(order_id)` skips NULL.

### Exercise 28 — JOIN-Induced Duplicates

JOINing two child tables of 2 rows and 3 rows on the same `order_id` can produce how many pairs?

**Answer:** 2 × 3 = 6 rows.

### Exercise 29 — Finding Duplicate Keys

Write a query detecting emails that appear multiple times.

~~~sql
SELECT email, COUNT(*)
FROM customers_lab
GROUP BY email
HAVING COUNT(*) > 1;
~~~

**Answer:** empty result if the `UNIQUE` constraint is enforced.

### Exercise 30 — Fixtures

List the minimum scenarios for a query finding orders by customer.

**Answer:** customer with no orders, one order, multiple orders, and multiple orders sharing status/amount when duplicates are permitted.

## 27. Quick Reference Table

| Scenario | Result / Thing to Remember |
|---|---|
| SELECT matches no rows | 0 rows |
| SELECT matches one row | 1 row |
| SELECT matches N rows | N rows; must read all |
| Multiple rows share values | SQL keeps duplicates without DISTINCT |
| SELECT DISTINCT | Removes duplicates across entire projection |
| COUNT(*) on empty set without GROUP BY | One row with value 0 |
| SUM/AVG/MIN/MAX on empty set | Typically NULL |
| GROUP BY on empty source | Zero groups |
| LEFT JOIN with no child rows | One placeholder row |
| COUNT(*) after LEFT JOIN | Counts placeholder |
| COUNT(child.key) | Counts child rows with non-NULL key |
| Scalar subquery 0 rows | NULL |
| Scalar subquery 1 row | That value |
| Scalar subquery multiple rows | Error in PostgreSQL |
| EXISTS | Only checks if matching row exists |
| 1:N JOIN | Parent row repeats per child row |
| UPDATE/DELETE | Test 0, 1, and N affected rows |
| UNIQUE | Database blocks duplicates on declared key |
| Non-unique ORDER BY | Order of ties is unguaranteed |
| Fixture | Reproducible, isolated, execution-order independent |

## Conclusion

**Covering empty tables, single rows, multiple rows, and duplicates exposes faulty assumptions about cardinality and uniqueness.** A query can legitimately return an empty set, exactly one row, multiple rows, or multiple rows sharing values across some columns. Both the application and database must handle every case per the business contract.

When testing:

- **Test 0, 1, and N rows** for `SELECT`, DML, and repository APIs whenever permitted by the domain.
- **Distinguish an empty result set from one row containing NULL**; verify `COUNT`, `SUM`, and NULL semantics properly.
- **Understand SQL bag semantics**: duplicates are preserved without `DISTINCT`. Only apply `UNIQUE` when business keys genuinely require uniqueness.
- **Verify JOIN cardinality**: 1:N relationships repeat parent rows; JOINing multiple child tables can multiply rows and corrupt aggregates.
- **Test scalar subqueries, `EXISTS`, `GROUP BY`, and window functions** with empty, single-row, multi-row, and tied data.
- **Verify affected row counts of `UPDATE`/`DELETE`**, `UNIQUE` constraints, `UPSERT`, and retries.
- **Use isolated fixtures and meaningful assertions**: row counts, keys, values, multiplicity, and ordering when required.

When you know clearly how many rows a query is allowed to return, which rows can repeat, and how empty results are handled, SQL testing becomes far more reliable. It also provides the foundation for debugging miscalculated report totals, row-multiplying JOINs, pagination skipping records, and updates affecting unexpected row counts.
