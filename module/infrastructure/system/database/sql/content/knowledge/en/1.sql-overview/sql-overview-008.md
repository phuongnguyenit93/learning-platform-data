# Roadmap from Basic Queries to Advanced Data Processing

SQL (*Structured Query Language*) is a language for describing what data to retrieve, how to combine data, and how to modify data in a relational database. When learning SQL, the goal is not merely memorizing `SELECT`, `JOIN`, or `GROUP BY` syntax, but translating a business question into a query that is **semantically accurate, numerically exact, readable, and sufficiently performant**.

This lesson lays out a continuous progression: reading a single table → combining multiple tables → aggregating metrics → analyzing by group and time → handling complex scenarios → safely updating data and tuning queries. Examples use **PostgreSQL**; concepts like `SELECT`, `JOIN`, `GROUP BY`, `HAVING`, subqueries, and window functions exist across many other management systems, though syntax for date/time handling, pagination, type casting, and execution plan tools may differ.

## 1. Destination of the Roadmap

Picture a retail system with customers, orders, products, and order items. Questions of increasing difficulty will be:

1. Which orders were paid in January?
2. Who placed those orders, and which products does each order contain?
3. What is revenue by customer or by month?
4. Which orders have a value higher than the average?
5. What is each customer's most recent paid order? How does cumulative revenue evolve?
6. How do we keep results accurate in the presence of `NULL`, customers with no purchases, cancelled orders, duplicate data, or large record volumes?

Each question demands a new layer of skill. Therefore, it helps to learn in dependency order rather than jumping straight into a long query packed with `JOIN`s and CTEs.

| Stage | Core Skills | Target Capability |
| --- | --- | --- |
| 1. Reading data | `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, `NULL` | Find the exact rows and columns needed from a single table |
| 2. Understanding relationships | Primary keys, foreign keys, `INNER JOIN`, `LEFT JOIN` | Combine tables without accidentally dropping or multiplying results |
| 3. Aggregation | `COUNT`, `SUM`, `AVG`, `GROUP BY`, `HAVING` | Answer questions about counts, revenue, and average values |
| 4. Decomposing problems | Subqueries, `EXISTS`, CTEs (`WITH`) | Write multi-step queries that are easy to explain and maintain |
| 5. Advanced analytics | Window functions, temporal processing, `CASE` | Rank records, find latest entries, compute running totals and trends |
| 6. Safe operations | Transactions, constraints, indexes, `EXPLAIN` | Modify data under control and diagnose slow queries |

## 2. Sample Data and How to Think About Each Table

Before writing a query, you must know **what each row represents** (*grain*): one row in `customers` is one customer; one row in `orders` is one order; one row in `order_items` is one product appearing in one order. Confusing the *grain* is a common reason counts or revenue get multiplied after joining tables.

Relationships in the example:

```mermaid
erDiagram
    customers ||--o{ orders : places
    orders ||--|{ order_items : contains
    products ||--o{ order_items : appears_in
```

- `customers.customer_id`, `products.product_id`, and `orders.order_id` are **primary keys**, uniquely identifying a record.
- `orders.customer_id`, `order_items.order_id`, and `order_items.product_id` are **foreign keys**, linking tables together.
- `order_items` has a composite primary key `(order_id, product_id)`: in this illustrative model, a product appears on at most one line per order.
- `products.list_price` is the current catalog price; `order_items.unit_price` is the **price at the time of purchase**. Compute revenue from `unit_price` so transaction history does not shift when catalog prices are updated.

You can run the following statements in a PostgreSQL database used for practice. Use a dedicated test database, never a live production database.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(200) UNIQUE NOT NULL
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    list_price NUMERIC(12, 2) NOT NULL CHECK (list_price >= 0)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    placed_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('pending', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);

INSERT INTO customers (customer_id, full_name, email) VALUES
    (1, 'An',   'an@example.test'),
    (2, 'Binh', 'binh@example.test'),
    (3, 'Chi',  'chi@example.test'),
    (4, 'Dung', 'dung@example.test');

INSERT INTO products (product_id, product_name, list_price) VALUES
    (10, 'Sach SQL', 50.00),
    (11, 'Khoa hoc SQL', 100.00),
    (12, 'So tay', 40.00);

INSERT INTO orders (order_id, customer_id, placed_at, status) VALUES
    (101, 1, TIMESTAMP '2025-01-03 10:00:00', 'paid'),
    (102, 1, TIMESTAMP '2025-01-07 11:00:00', 'cancelled'),
    (103, 2, TIMESTAMP '2025-01-08 09:00:00', 'paid'),
    (104, 3, TIMESTAMP '2025-02-02 14:00:00', 'paid'),
    (105, 1, TIMESTAMP '2025-02-10 08:00:00', 'paid'),
    (106, 2, TIMESTAMP '2025-02-11 16:00:00', 'paid');

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
    (101, 10, 2, 50.00), (101, 11, 1, 100.00),
    (102, 12, 1, 40.00),
    (103, 10, 1, 50.00), (103, 12, 3, 40.00),
    (104, 11, 1, 100.00),
    (105, 12, 2, 40.00),
    (106, 11, 1, 100.00);
```

To keep reporting semantics consistent, assume **only `status = 'paid'` orders count toward revenue**; cancelled orders generate no revenue. An order's total equals `SUM(quantity * unit_price)` across that order's line items. For example, order `101` has a value of `2 × 50 + 1 × 100 = 200`.

## 3. Stage 1 — Basic Queries: Selecting, Filtering, Sorting

### 3.1. Selecting Needed Columns and Naming Clearly

```sql
SELECT order_id, customer_id, placed_at, status
FROM orders;
```

`SELECT` declares the columns to retrieve; `FROM` specifies the source. In queries for reports or applications, list the columns actually needed instead of defaulting to `SELECT *`: returned data is explicit and avoids coupling to columns added later.

You can compute expressions and assign aliases:

```sql
SELECT product_name, list_price, list_price * 1.10 AS estimated_price
FROM products;
```

The expression above only computes a display value; it **does not update** the `products` table.

### 3.2. Filtering Conditions with Proper Data Types

```sql
SELECT order_id, placed_at
FROM orders
WHERE status = 'paid'
  AND placed_at >= TIMESTAMP '2025-01-01 00:00:00'
  AND placed_at <  TIMESTAMP '2025-02-01 00:00:00'
ORDER BY placed_at ASC, order_id ASC;
```

This retrieves paid orders in January 2025. Use a **left-closed, right-open** interval (`>=` period start, `<` next period start) to cover all instants in the month without guessing the end of a day (`23:59:59.999...`). The two matching orders are `101` and `103`.

Common operators:

| Syntax | Meaning | Example |
| --- | --- | --- |
| `=`, `<>`, `>`, `>=`, `<`, `<=` | Comparisons | `quantity >= 2` |
| `AND`, `OR`, `NOT` | Combine conditions | `status = 'paid' AND customer_id = 1` |
| `IN (...)` | Membership in a set of values | `status IN ('paid', 'pending')` |
| `LIKE` | String pattern matching (`%`: zero or more chars; `_`: one char) | `full_name LIKE 'A%'` |
| `IS NULL`, `IS NOT NULL` | Check for missing values | `email IS NOT NULL` |
| `BETWEEN a AND b` | Range **inclusive of both endpoints** | `quantity BETWEEN 1 AND 3` |

With `NULL`, `column = NULL` does not work like a normal comparison: the logical result is *unknown*. Use `IS NULL` or `IS NOT NULL`. Also remember `WHERE` keeps only rows where the condition evaluates to **true**; both **false** and **unknown** are filtered out.

### 3.3. Sorting, Limiting, and Deduplicating

```sql
SELECT order_id, placed_at
FROM orders
WHERE status = 'paid'
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

`ORDER BY` defines order; `DESC` is descending, `ASC` is ascending. `LIMIT 3` takes the first three rows of **the specified ordering**. When multiple rows share the same timestamp, add `order_id` as a tie-breaker for deterministic output.

```sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'paid';
```

`DISTINCT` removes duplicate rows in the projected output. It does not alter stored data and should never be used to mask a buggy `JOIN` that inflates row counts.

### 3.4. Understanding Logical Query Processing Order

In the SQL mental model, clauses are processed logically roughly in this sequence:

```text
FROM / JOIN
    ↓
WHERE
    ↓
GROUP BY
    ↓
HAVING
    ↓
SELECT (and applicable window expressions)
    ↓
DISTINCT
    ↓
ORDER BY
    ↓
LIMIT / OFFSET
```

This is a **logical order for understanding results**, not a promise about the physical execution order used by the optimizer. It explains why `WHERE` filters records **before** grouping whereas `HAVING` filters **after** grouping, and why `SELECT` aliases generally cannot be referenced directly in a same-level `WHERE` clause.

**Stage 1 milestone:** Able to write queries finding paid orders in a date range, sort deterministically, and explain differences among `NULL`, an empty string, and numeric `0`.

## 4. Stage 2 — Combining Data: `JOIN` and Post-Join Row Counts

### 4.1. `INNER JOIN`: Retrieving Matching Related Pairs

```sql
SELECT o.order_id, c.full_name, o.placed_at
FROM orders AS o
INNER JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'paid'
ORDER BY o.order_id;
```

`INNER JOIN` retains only orders that have a corresponding customer record. Foreign keys already help ensure this in the sample dataset. Aliases `o` and `c` make shared column names like `customer_id` unambiguous.

### 4.2. Joining a One-to-Many Relationship Increases Row Count

```sql
SELECT o.order_id, p.product_name, oi.quantity, oi.unit_price,
       oi.quantity * oi.unit_price AS line_amount
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE o.order_id = 101;
```

Order `101` produces **two result rows**, because it has two rows in `order_items`. Consequently, `COUNT(*)` after joining orders with order items counts **product line items**, no longer **orders**. If you need to count orders in a joined result, use an appropriate method such as `COUNT(DISTINCT o.order_id)` or group by `order_id` first.

### 4.3. `LEFT JOIN`: Preserving Customers Without Transactions

```sql
SELECT c.customer_id, c.full_name,
       COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

The result includes customer `Dung` with `paid_order_count = 0`. The condition `o.status = 'paid'` stays in `ON` to **retain all customers** on the left side; moving it into `WHERE` would drop customers with no matching orders because the right-side columns are `NULL`.

Here `COUNT(o.order_id)` counts **non-`NULL`** order ID values. Using `COUNT(*)` would count the row preserved by `LEFT JOIN` for a customer with no orders, yielding a count of `1`.

To compute revenue by customer, join order items as well and control the aggregation level:

```sql
SELECT c.customer_id, c.full_name,
       COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS revenue
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'paid'
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.full_name
ORDER BY revenue DESC, c.customer_id;
```

`SUM` over a group with no valid line-item rows returns `NULL`, so `COALESCE(..., 0)` converts it to `0` for reporting. On the sample data, revenue for `An`, `Binh`, `Chi`, and `Dung` is `280`, `270`, `100`, and `0`, respectively.

**Stage 2 milestone:** For any relationship, identify whether it is one-to-one or one-to-many; know when to use `INNER JOIN`/`LEFT JOIN`; predict row counts and avoid mistakenly counting line items as orders.

## 5. Stage 3 — Aggregating Metrics: `GROUP BY` and `HAVING`

Aggregate functions operate across a set of rows: `COUNT` counts, `SUM` totals, `AVG` averages, `MIN`/`MAX` find smallest/largest values.

```sql
SELECT o.order_id,
       SUM(oi.quantity * oi.unit_price) AS order_total
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY o.order_id
ORDER BY o.order_id;
```

Each `order_id` group becomes one result row. Totals for orders `101`, `103`, `104`, `105`, and `106` are `200`, `170`, `100`, `80`, and `100`, respectively. You cannot arbitrarily select a column that is neither grouped nor aggregated: for example, one order can contain multiple `product_id` values, so a single `product_id` is not uniquely determined per `order_id` group.

### How Does `WHERE` Differ from `HAVING`?

```sql
SELECT c.customer_id, c.full_name,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY c.customer_id, c.full_name
HAVING SUM(oi.quantity * oi.unit_price) > 200
ORDER BY revenue DESC;
```

`WHERE` excludes unpaid orders **before** summing; `HAVING` keeps **customer groups** with revenue above `200` **after** summing. The result contains `An` and `Binh`. You cannot directly replace `HAVING SUM(...) > 200` with `WHERE SUM(...) > 200` at the same query level.

### Aggregating by Month

```sql
SELECT DATE_TRUNC('month', o.placed_at)::date AS month_start,
       COUNT(DISTINCT o.order_id) AS paid_orders,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'paid'
GROUP BY DATE_TRUNC('month', o.placed_at)::date
ORDER BY month_start;
```

`DATE_TRUNC` and the `::date` cast operator here are PostgreSQL syntax. Sample result:

| Month | Paid Orders | Revenue |
| --- | ---: | ---: |
| 2025-01-01 | 2 | 370.00 |
| 2025-02-01 | 3 | 280.00 |

Total revenue is `650.00`. The order count column uses `COUNT(DISTINCT o.order_id)` because an order can contain multiple products. If you want **average order value**, sum per *individual order* first and then apply `AVG` to the set of order totals; `AVG(oi.quantity * oi.unit_price)` only yields the average of **line items**.

Further distinctions: `COUNT(*)` counts rows; `COUNT(column)` skips `NULL` values; `COUNT(DISTINCT column)` counts distinct non-`NULL` values. `SUM` and `AVG` also skip `NULL` values, so clarify conventions for missing data before building reports.

**Stage 3 milestone:** Able to build revenue reports by order, customer, and month; explain whether each metric is computed at the **line-item**, **order**, or **customer** level.

## 6. Stage 4 — Multi-Step Problems: Subqueries, `EXISTS`, CTEs

A hard question often involves several chained transformations. Rather than cramming everything into one monolithic query, split it into named intermediate datasets with clear purposes.

### 6.1. Finding Orders Greater Than Average

```sql
WITH paid_order_totals AS (
    SELECT o.order_id, o.customer_id,
           SUM(oi.quantity * oi.unit_price) AS order_total
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id
)
SELECT order_id, customer_id, order_total
FROM paid_order_totals
WHERE order_total > (
    SELECT AVG(order_total)
    FROM paid_order_totals
)
ORDER BY order_total DESC, order_id;
```

`paid_order_totals` is a **common table expression** (CTE), a named temporary result set scoped to the query. It produces exactly **one row per paid order**. The subquery `(SELECT AVG(...))` computes the average threshold of those orders; the outer query compares each order against that threshold. The average is `650 / 5 = 130`, so orders `101` and `103` exceed the average.

CTEs help express processing steps clearly and reuse result sets within a query. However, a CTE does not automatically make SQL run faster; performance still depends on the DBMS, statistics, and execution plan.

### 6.2. Finding Customers Who Have Never Had a Paid Order

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'paid'
)
ORDER BY c.customer_id;
```

`EXISTS` simply checks whether at least one matching row exists. `NOT EXISTS` fits **"never had"** questions well. On the sample data, `Dung` is the customer with no paid orders. `NOT EXISTS` is also generally easier to reason about than `NOT IN (subquery)` when the subset might contain `NULL`.

### 6.3. When to Choose Which Approach?

- **Scalar subquery:** when you need a single value as a comparison threshold, such as average revenue.
- **`EXISTS` / `NOT EXISTS`:** when you only care about the presence or absence of related records, avoiding unnecessary row multiplication.
- **CTE (`WITH`):** when you want clear names for each step, such as `paid_order_totals` or `customer_monthly_revenue`.
- **Temporary tables or pre-aggregated summary tables:** when real data pipelines need to reuse results across multiple statements or runs; requires managing lifecycle and data freshness.

**Stage 4 milestone:** Able to break a problem into steps, clearly specify the input/output of each CTE, and avoid taking averages at the wrong level of granularity.

## 7. Stage 5 — Window Functions: Ranking, Latest Records, Running Totals

`GROUP BY` **collapses multiple rows** into one row per group. *Window functions* compute over a "window" of related rows **while keeping every input row**. The signature syntax is `OVER (PARTITION BY ... ORDER BY ...)`.

### 7.1. Each Customer's Most Recent Paid Order

```sql
WITH ranked_orders AS (
    SELECT o.order_id, o.customer_id, o.placed_at,
           ROW_NUMBER() OVER (
               PARTITION BY o.customer_id
               ORDER BY o.placed_at DESC, o.order_id DESC
           ) AS row_num
    FROM orders AS o
    WHERE o.status = 'paid'
)
SELECT customer_id, order_id, placed_at
FROM ranked_orders
WHERE row_num = 1
ORDER BY customer_id;
```

`PARTITION BY customer_id` divides rows by customer, while `ORDER BY` determines the newest order within each partition. `ROW_NUMBER()` assigns `1, 2, 3, ...`. On the sample data, the latest order per customer is `105` (An), `106` (Binh), and `104` (Chi). Customers with no paid orders do not appear because the query starts from `orders`.

When handling ties, distinguish:

| Function | When Two Rows Tie on Ranking Criteria |
| --- | --- |
| `ROW_NUMBER()` | Still assigns distinct numbers; needs tie-breakers for deterministic selection |
| `RANK()` | Assigns the same rank and **skips numbers** after ties (e.g., `1, 1, 3`) |
| `DENSE_RANK()` | Assigns the same rank and **does not skip numbers** (e.g., `1, 1, 2`) |

### 7.2. Cumulative Revenue by Customer

```sql
WITH paid_order_totals AS (
    SELECT o.order_id, o.customer_id, o.placed_at,
           SUM(oi.quantity * oi.unit_price) AS order_total
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
    GROUP BY o.order_id, o.customer_id, o.placed_at
)
SELECT customer_id, order_id, placed_at, order_total,
       SUM(order_total) OVER (
           PARTITION BY customer_id
           ORDER BY placed_at, order_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS running_revenue
FROM paid_order_totals
ORDER BY customer_id, placed_at, order_id;
```

For `An`, cumulative revenue goes from `200` (order `101`) to `280` (order `105`). The clause `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` explicitly specifies that the window spans all rows from the start of the partition up to the current row. Specifying `ROWS` avoids confusion with peer-row grouping in certain default frames based on `RANGE`.

Other advanced functions worth learning after mastering `ROW_NUMBER` and `SUM OVER`: `LAG`/`LEAD` for comparing with previous/next periods, `FIRST_VALUE`, share of group total, moving averages, and percentiles. For any time-ordered calculation, explicitly define tie-breaking order when two events share the same timestamp.

**Stage 5 milestone:** Able to pick the latest order per customer and build a running revenue column without losing individual order details.

## 8. Stage 5 Extended — Intentional Data Cleaning and Transformation

In production systems, data is rarely as clean as sample tables. You must identify and apply business rules properly before analyzing.

### 8.1. Classifying with `CASE` and Handling Missing Values with `COALESCE`

```sql
SELECT order_id, status,
       CASE status
           WHEN 'paid' THEN 'Paid'
           WHEN 'cancelled' THEN 'Cancelled'
           ELSE 'Unpaid'
       END AS status_label
FROM orders
ORDER BY order_id;
```

`CASE` builds a conditional classification column without modifying source data. `COALESCE(a, b, ...)` returns the first non-`NULL` value. Replace `NULL` with `0` only when business logic justifies it: **unknown revenue** and **genuinely zero revenue** do not always mean the same thing.

### 8.2. Data Types and Time

`CAST(value AS type)` performs explicit type conversion; `TRIM(text)` strips leading/trailing whitespace; other string functions vary by DBMS. For money, choose an exact decimal type like `NUMERIC(12, 2)` instead of binary floating-point when exact monetary addition is required.

If data stores timestamps with time zones, standardize how they are recorded and displayed. PostgreSQL offers `TIMESTAMP WITH TIME ZONE` (`timestamptz`); grouping by "local Vietnam day" versus "UTC day" can produce different reports near midnight boundaries. The sample schema uses timezone-naive `TIMESTAMP` to keep the example simple, but production systems must clearly define storage and reporting time zones.

### 8.3. Duplicates and Input Quality

For data ingested from files or external systems, check business keys, missing fields, duplicate rows, and invalid values. You can use `ROW_NUMBER() OVER (PARTITION BY business_key ORDER BY updated_at DESC, id DESC)` to **flag** the preferred record when a key appears multiple times. Deleting duplicates requires confirmed rules, preservation of source lineage, and recoverability; never casually `DELETE` merely because two rows look alike.

An analytics pipeline typically follows this flow:

```text
Source data → validate types/keys/statuses → filter scope
            → JOIN on proper keys → aggregate at desired grain
            → analyze trends/rankings → reconcile and publish results
```

**Milestone for this stage:** Able to distinguish missing data from zero, specify report time zones, and clearly define rules for handling duplicate records.

## 9. Stage 6 — Modifying Data Safely and Understanding Transactions

`SELECT` reads data; `INSERT`, `UPDATE`, and `DELETE` can modify stored data. An update or delete without `WHERE` can affect **the entire table**.

```sql
-- Read and confirm the exact record to update first.
SELECT order_id, status
FROM orders
WHERE order_id = 102;

-- Example testing a change inside a transaction, then rolling back the test.
BEGIN;

UPDATE orders
SET status = 'pending'
WHERE order_id = 102 AND status = 'cancelled';

SELECT order_id, status
FROM orders
WHERE order_id = 102;

ROLLBACK;
```

`BEGIN` starts a transaction; `COMMIT` confirms changes; `ROLLBACK` cancels uncommitted changes inside the transaction. The example uses `ROLLBACK` so the sample data returns to its original state. In a production system, the application should verify updated row counts, valid state transitions, access permissions, and errors before calling `COMMIT`.

Transactions relate to **ACID** properties:

- **Atomicity:** operations inside a transaction succeed or are rolled back as a single unit.
- **Consistency:** data constraints must remain satisfied when a transaction completes.
- **Isolation:** governs how concurrent transactions see and affect one another.
- **Durability:** `COMMIT`ted changes must be persisted by the management system according to its storage guarantees.

`PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `UNIQUE`, and `CHECK` constraints prevent many errors right inside the database. Under concurrency, understand *isolation levels*, locks, blocking, and deadlocks; correctness cannot rest solely on queries running fast.

In applications, user-supplied values must be passed via **parameterized statements** (*prepared/parameterized statements*), never concatenated directly into SQL strings. Parameter markers like `$1`, `?`, or `:name` vary by library and DBMS. This is essential for mitigating SQL injection and separating data from statement structure.

**Stage 6 milestone (safety):** Knows how to scope `UPDATE`/`DELETE`, uses transactions for multi-step operations, and explains why keys, constraints, and query parameterization matter.

## 10. Stage 6 Extended — Evidence-Based Query Optimization

As row counts grow, a SQL query that returns the right result can still become slow. Optimization starts by inspecting rows read, join methods, filters, and **indexes**, not writing the shortest syntax.

### 10.1. Writing Index-Friendly Filters

Instead of applying a function to every row to filter by year:

```sql
-- Easy to read, but can prevent standard index usage on placed_at.
SELECT order_id
FROM orders
WHERE EXTRACT(YEAR FROM placed_at) = 2025;
```

Express the range explicitly:

```sql
SELECT order_id
FROM orders
WHERE placed_at >= TIMESTAMP '2025-01-01 00:00:00'
  AND placed_at <  TIMESTAMP '2026-01-01 00:00:00';
```

The second approach is generally friendlier to an index on `placed_at`, while aligning with the half-open interval principle. Actual effectiveness still depends on statistics, selectivity, and the execution plan.

### 10.2. Inspecting the Execution Plan Before Creating an Index

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, placed_at
FROM orders
WHERE status = 'paid'
  AND placed_at >= TIMESTAMP '2025-01-01 00:00:00'
  AND placed_at <  TIMESTAMP '2025-02-01 00:00:00';
```

In PostgreSQL, `EXPLAIN` shows the estimated plan; `EXPLAIN ANALYZE` **actually runs** the statement to record real timings and row counts, and `BUFFERS` adds buffer-access metrics. For small tables, a `Seq Scan` (sequential scan) can be completely reasonable. For large tables and frequent recurring query patterns, consider an index:

```sql
CREATE INDEX idx_orders_status_placed_at
    ON orders (status, placed_at);
```

Indexes help certain queries read less data, yet they consume disk space and add maintenance overhead on writes. Do not index every column. Base decisions on real query patterns, index column order, selectivity, and before/after measurements.

Questions to check when a query is slow: do filter predicates eliminate many rows early; are join keys appropriate; does a `JOIN` multiply row counts excessively; do `ORDER BY`/`GROUP BY` process huge datasets; are pagination or batching used sensibly; do statistics reflect current data?

**Optimization milestone:** Able to read basic signals in `EXPLAIN`, distinguish correctness from execution cost, and propose indexes only after identifying which queries need tuning.

## 11. Capstone Problem: Monthly Revenue Report and Customer Ranking

Requirement: For **paid orders** from January through the end of February 2025, display each month and customer with paid order count, revenue, average order value, and revenue rank within that month. Two customers with the same revenue share the same rank. The report lists only customers who **generated revenue** in that month.

This is where the stages come together: filtering by date range, joining tables, aggregating **by order first**, aggregating **by customer/month next**, and finally using a window function to rank.

```sql
WITH paid_order_totals AS (
    SELECT o.order_id, o.customer_id, o.placed_at,
           SUM(oi.quantity * oi.unit_price) AS order_total
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status = 'paid'
      AND o.placed_at >= TIMESTAMP '2025-01-01 00:00:00'
      AND o.placed_at <  TIMESTAMP '2025-03-01 00:00:00'
    GROUP BY o.order_id, o.customer_id, o.placed_at
),
customer_monthly AS (
    SELECT customer_id,
           DATE_TRUNC('month', placed_at)::date AS month_start,
           COUNT(*) AS paid_order_count,
           SUM(order_total) AS revenue,
           ROUND(AVG(order_total), 2) AS average_order_value
    FROM paid_order_totals
    GROUP BY customer_id, DATE_TRUNC('month', placed_at)::date
)
SELECT cm.month_start, c.full_name,
       cm.paid_order_count, cm.revenue, cm.average_order_value,
       DENSE_RANK() OVER (
           PARTITION BY cm.month_start
           ORDER BY cm.revenue DESC
       ) AS revenue_rank
FROM customer_monthly AS cm
JOIN customers AS c ON c.customer_id = cm.customer_id
ORDER BY cm.month_start, revenue_rank, cm.customer_id;
```

Reading the query from the inside out:

1. `paid_order_totals`: produces **one row per paid order**, filtering out cancelled orders and restricting the date range.
2. `customer_monthly`: produces **one row per customer per month**. Because its input already has one row per order, `COUNT(*)` here is the exact order count and `AVG(order_total)` is the average **order value**, not the average line-item value.
3. Final query: joins customer names and uses `DENSE_RANK()` to rank within each month. In February, `Binh` and `Chi` both have revenue `100` so they share rank `1`; `An` with revenue `80` takes rank `2`.

Result derived from the sample data:

| Month | Customer | Paid Orders | Revenue | Avg/Order | Rank in Month |
| --- | --- | ---: | ---: | ---: | ---: |
| 2025-01-01 | An | 1 | 200.00 | 200.00 | 1 |
| 2025-01-01 | Binh | 1 | 170.00 | 170.00 | 2 |
| 2025-02-01 | Binh | 1 | 100.00 | 100.00 | 1 |
| 2025-02-01 | Chi | 1 | 100.00 | 100.00 | 1 |
| 2025-02-01 | An | 1 | 80.00 | 80.00 | 2 |

If the report had to show **every customer in every month including 0 revenue**, the problem changes: you would generate the month set, build all month–customer pairs (for example using `CROSS JOIN`), then `LEFT JOIN` the aggregated revenue results and `COALESCE` per reporting rules. You cannot simply switch to `LEFT JOIN customers` in the query above and expect zero-order pairs to appear automatically.

## 12. Practice Exercises by Level

Work through these sequentially on the sample data; try stating the *grain* of the result before writing SQL.

| Level | Exercise | Hint |
| --- | --- | --- |
| Basic | Fetch the three newest paid orders with deterministic ordering on timestamp ties | `WHERE`, `ORDER BY placed_at DESC, order_id DESC`, `LIMIT` |
| Joining tables | List customers and their paid order count, including customers with 0 orders | `LEFT JOIN`, status condition in `ON`, `COUNT(o.order_id)` |
| Aggregation | Compute revenue per product from paid orders | `orders` → `order_items` → `products`; group by `product_id` |
| Multi-step queries | Find orders whose total exceeds the average of paid orders | CTE for per-order totals, then compare against `AVG` |
| Analytics | Select each customer's latest paid order and cumulative revenue | `ROW_NUMBER`, `SUM(...) OVER` |
| Advanced | Build a customer/month report with order count, revenue, average, and rank; include customers with zero orders per the extended requirement | Two levels of `GROUP BY`, `DENSE_RANK`, add customer–month grid when needed |

Cross-check a few reference figures yourself: cancelled order `102` must not add to revenue; `Dung` must have `0` paid orders in the customer count exercise; revenue from paid orders for products `10`, `11`, and `12` is `150`, `300`, and `200`, respectively. Spot-checking a few cases by hand quickly catches wrong *grain*, filter bugs, or `JOIN` row multiplication.

## 13. Study Method to Move from Syntax to Data-Processing Thinking

For any SQL problem, answer five questions before writing a query: **(1)** What does each result row represent? **(2)** Which tables and keys produce it? **(3)** Which rows are included and which must be excluded? **(4)** Do we need to aggregate by order, customer, or time before calculating further? **(5)** How can we verify the result against a small data sample?

Practice on the same dataset in ascending order: first write short single-table `SELECT`s; next add `JOIN`s and watch row counts; then check aggregations at each level; next split queries with CTEs; finally add time-based analytics, transactions, and execution plan measurements. Whenever you hit wrong numbers, step back to the intermediate queries and check each step rather than throwing in `DISTINCT` by guesswork.

Once you master this roadmap, you can advance to normalized schema design, deeper index analysis, concurrent transactions, materialized views, partitioning, ETL/ELT pipelines, and analytical data modeling. All of those topics grow from the exact same foundation: **accurately understanding each row of data, relationships across tables, and the business semantics of every calculation**.
