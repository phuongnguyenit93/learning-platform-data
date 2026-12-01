# Reconciling Row Counts Before and After Each JOIN

A query can return more rows than expected even without any duplicate records in the source tables. The cause is usually a JOIN matching one left-hand row to multiple right-hand rows. Conversely, an `INNER JOIN` can drop rows that find no match. Looking only at the final row count makes it very hard to tell which JOIN introduced the change.

When testing and debugging SQL, treat each JOIN as a transformation step on a dataset. Before adding a JOIN, record the row count and keys of the input set. After the JOIN, record the row count, distinct key count, unmatched row count, and match multiplicity per key. Repeating this for every JOIN pinpoints exactly where rows are dropped or multiplied.

For example, suppose `customers` has 4 rows and `orders` has 5 rows. When joining `customers` with `orders`, `INNER JOIN` may return 5 rows and `LEFT JOIN` may return 7 rows. The number 7 is not necessarily a bug: customers with multiple orders generate multiple result rows, while orderless customers still appear once.

This lesson belongs to the **Database SQL** module, **Testing and Debugging** chapter, topic **"Reconciling Row Counts Before and After Each JOIN"**. The focus is on verifying cardinality, detecting fan-out, identifying dropped rows, and safeguarding report accuracy.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Measure row counts and distinct key counts before and after each JOIN.
2. Explain why `INNER JOIN` can decrease or increase row counts.
3. Distinguish 1:1, 1:N, and N:M relationships via JOIN keys.
4. Detect duplicate keys on the right-hand side causing fan-out.
5. Check unmatched rows using `LEFT JOIN`, `NOT EXISTS`, and anti-joins.
6. Distinguish `COUNT(*)`, `COUNT(column)`, and `COUNT(DISTINCT key)`.
7. Understand the impact of NULLs, `ON` vs. `WHERE` conditions, and post-JOIN filters.
8. Catch inflated sums or `COUNT`s caused by one-to-many JOINs.
9. Use CTEs to split a query into inspectable stages.
10. Verify whether keys, constraints, and indexes truly reflect data relationships.
11. Combine row-count diagnostics with execution plans and test data.
12. Build regression tests for multi-JOIN queries.

## 2. Why Reconcile After Every JOIN?

Suppose a query joins four tables:

~~~sql
SELECT
    c.id,
    o.id,
    oi.id,
    p.name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id
JOIN order_items AS oi
    ON oi.order_id = o.id
JOIN products AS p
    ON p.id = oi.product_id;
~~~

If the result is missing customers, possible causes include:

- The customer has no orders and was dropped by `INNER JOIN`.
- The order has no detail lines and was dropped by the next JOIN.
- A detail line references a nonexistent product.
- The JOIN condition uses the wrong column or incompatible types.
- `WHERE` filtered out rows after the JOIN.
- Data contains NULLs or inconsistent keys.
- An earlier JOIN multiplied rows, skewing counts and aggregates.

If the result has too many rows, possible causes include:

- The right-hand JOIN column is not unique.
- The JOIN omits part of a composite key.
- Two independent same-level child tables were JOINed, creating a Cartesian product.
- The join predicate is too broad or joined on the wrong column.
- A bridge table legitimately holds multiple relationships while the query counts entities as if each entity had one row.

**Principle:** do not compare only total row counts. Also compare the identifying keys of the entities the query is meant to represent.

## 3. Sample Practice Dataset

Examples use PostgreSQL syntax; most diagnostic statements work across common DBMSs with minor dialect adjustments.

### 3.1. Create Tables

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL,
    amount NUMERIC(12,2) NOT NULL
);

CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
~~~

### 3.2. Sample Data

~~~sql
INSERT INTO customers (id, name) VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO orders (id, customer_id, status, amount) VALUES
    (101, 1, 'PAID', 100000),
    (102, 1, 'NEW',   50000),
    (103, 2, 'PAID', 200000),
    (104, 2, 'NEW',   70000),
    (105, 2, 'PAID',  30000);

INSERT INTO products (id, name) VALUES
    (10, 'Keyboard'),
    (11, 'Mouse'),
    (12, 'Monitor');

INSERT INTO order_items
    (id, order_id, product_id, quantity, unit_price)
VALUES
    (201, 101, 10, 1, 100000),
    (202, 101, 11, 2,  20000),
    (203, 102, 11, 1,  25000),
    (204, 103, 12, 1, 200000),
    (205, 103, 10, 1, 100000),
    (206, 103, 11, 1,  20000),
    (207, 105, 10, 1,  30000);
~~~

The dataset contains:

- 4 customers.
- 5 orders: customer 1 has 2 orders, customer 2 has 3 orders, customers 3 and 4 have no orders yet.
- 7 detail lines: order 101 has 2 lines, 102 has 1, 103 has 3, 104 has none, 105 has 1.
- 3 products; a product can appear in multiple detail lines.

### 3.3. Baseline Before JOIN

~~~sql
SELECT COUNT(*) AS customer_rows FROM customers;
SELECT COUNT(*) AS order_rows FROM orders;
SELECT COUNT(*) AS item_rows FROM order_items;
SELECT COUNT(*) AS product_rows FROM products;
~~~

| Table | COUNT(*) |
|---|---:|
| customers | 4 |
| orders | 5 |
| order_items | 7 |
| products | 3 |

The baseline is your reference point. If data mutates during inspection, counts across separate statements may see different snapshots depending on isolation level. When consistency is needed, use an appropriate transaction/snapshot or a fixture isolated from concurrent writers.

## 4. Counting Rows and Counting Entities Are Two Different Things

~~~sql
SELECT
    c.id AS customer_id,
    o.id AS order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

The result has 5 rows because there are 5 orders, yet only 2 distinct customers appear.

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT c.id) AS distinct_customers,
    COUNT(DISTINCT o.id) AS distinct_orders
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

| joined_rows | distinct_customers | distinct_orders |
|---:|---:|---:|
| 5 | 2 | 5 |

If the goal is counting customers with orders, use `COUNT(DISTINCT c.id)`. If the goal is counting result rows, use `COUNT(*)`. Never substitute one metric for the other.

### 4.1. Defining the Query's Grain

*Grain* is the meaning of one result row: what does a single row represent?

Examples:

- One row per customer.
- One row per order.
- One row per order item.
- One row per customer-product pair.
- One row per customer per month.

Before JOINing, write down the intended grain. After each JOIN, ask whether the grain changed. If a query needs one row per order but JOINs `order_items`, the grain shifts to one row per item.

## 5. Basic Cardinality Formulas

Suppose the left relation has $N$ rows. For each left row $i$, let $m_i$ be the number of right-hand rows matching the JOIN condition.

### 5.1. INNER JOIN

Result row count:

\[
R_{inner} = \sum_{i=1}^{N} m_i
\]

Left rows with 0 matches are dropped. Left rows with 1 match contribute 1 row. Left rows with 3 matches contribute 3 rows.

Because $m_i$ can be 0, 1, or greater than 1, `INNER JOIN` can shrink, preserve, or expand the row count relative to the left table.

### 5.2. LEFT JOIN

Result row count:

\[
R_{left} = \sum_{i=1}^{N} \max(1,m_i)
\]

Every left row appears at least once. If there is no match, right-side columns are NULL. If there are multiple matches, the left row repeats according to the match count.

Thus `LEFT JOIN` does not guarantee that output row count equals left-table row count. It only guarantees every left row is represented at least once.

### 5.3. RIGHT JOIN

Symmetric to `LEFT JOIN`, preserving right-hand rows. In multi-table queries, reordering tables to use `LEFT JOIN` is usually clearer to read.

### 5.4. FULL OUTER JOIN

`FULL OUTER JOIN` keeps matched rows as well as unmatched rows on both sides. Total rows include:

- Matched combinations, potentially multiple rows when keys repeat.
- Each unmatched left row preserved once.
- Each unmatched right row preserved once.

You cannot infer `FULL JOIN` row count simply by taking the larger of the two table sizes.

### 5.5. CROSS JOIN

If the left has $L$ rows and the right has $R$ rows:

\[
R_{cross} = L \times R
\]

`CROSS JOIN` produces every pair. This is a Cartesian product; sometimes intentional (calendar × dimension), yet often a symptom of a missing JOIN condition.

## 6. Cardinality of the customers → orders Example

### 6.1. INNER JOIN

~~~sql
SELECT
    c.id AS customer_id,
    o.id AS order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.id
ORDER BY c.id, o.id;
~~~

| customer_id | order_id |
|---:|---:|
| 1 | 101 |
| 1 | 102 |
| 2 | 103 |
| 2 | 104 |
| 2 | 105 |

There are 5 rows, 2 distinct customers, and 5 distinct orders.

- Input customers: 4.
- `INNER JOIN` output: 5.
- Dropped customers: 3 and 4.
- Row count grew from 4 to 5 because customers 1 and 2 have multiple orders.

This is not a bug. The result grain is one row per order.

### 6.2. LEFT JOIN

~~~sql
SELECT
    c.id AS customer_id,
    o.id AS order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
ORDER BY c.id, o.id;
~~~

| customer_id | order_id |
|---:|---:|
| 1 | 101 |
| 1 | 102 |
| 2 | 103 |
| 2 | 104 |
| 2 | 105 |
| 3 | NULL |
| 4 | NULL |

There are 7 rows: 5 matched rows plus 2 preserved rows for customers without orders. Row count exceeds 4 due to the one-to-many relationship. Distinct customer count remains 4.

### 6.3. Counting Customers Without Orders

Option 1 — `LEFT JOIN` and check the right-side key:

~~~sql
SELECT c.id, c.name
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE o.id IS NULL;
~~~

Option 2 — `NOT EXISTS`:

~~~sql
SELECT c.id, c.name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.id
);
~~~

Both return customers 3 and 4. `NOT EXISTS` directly expresses "has no related rows" and avoids duplicating left rows when multiple matches exist.

## 7. Reconciling Before and After Each JOIN

Do not lump the entire query into one long statement while diagnosing. Run stage by stage.

### 7.1. Stage 0 — Base Table

~~~sql
SELECT COUNT(*) AS rows_before
FROM customers;
~~~

Result: 4.

### 7.2. Stage 1 — After JOIN orders

~~~sql
SELECT COUNT(*) AS rows_after_orders
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

Result: 5.

Check grain:

~~~sql
SELECT
    COUNT(*) AS rows_after_orders,
    COUNT(DISTINCT c.id) AS customer_count,
    COUNT(DISTINCT o.id) AS order_count
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

### 7.3. Stage 2 — After JOIN order_items

~~~sql
SELECT COUNT(*) AS rows_after_items
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id
JOIN order_items AS oi
    ON oi.order_id = o.id;
~~~

Result: 7 rows. Order 104 has no items and is dropped by `INNER JOIN`.

### 7.4. Stage 3 — After JOIN products

~~~sql
SELECT COUNT(*) AS rows_after_products
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id
JOIN order_items AS oi
    ON oi.order_id = o.id
JOIN products AS p
    ON p.id = oi.product_id;
~~~

Result remains 7 because every `product_id` in items matches exactly one product.

### 7.5. Reconciliation Table

| Stage | Transformation | Row Count |
|---|---|---:|
| 0 | customers | 4 |
| 1 | customers INNER JOIN orders | 5 |
| 2 | plus INNER JOIN order_items | 7 |
| 3 | plus INNER JOIN products | 7 |

If the real query produces 70,000 rows at stage 2 when 7 were expected, investigate `orders → order_items` before inspecting the `products` JOIN. The stage where counts diverge anomalously isolates the cause.

### 7.6. Using CTEs to Measure Every Stage in One Statement

~~~sql
WITH
base_customers AS (
    SELECT id
    FROM customers
),
after_orders AS (
    SELECT c.id AS customer_id, o.id AS order_id
    FROM base_customers AS c
    JOIN orders AS o ON o.customer_id = c.id
),
after_items AS (
    SELECT
        ao.customer_id,
        ao.order_id,
        oi.id AS item_id,
        oi.product_id
    FROM after_orders AS ao
    JOIN order_items AS oi ON oi.order_id = ao.order_id
),
after_products AS (
    SELECT ai.customer_id, ai.order_id, ai.item_id, p.id AS product_id
    FROM after_items AS ai
    JOIN products AS p ON p.id = ai.product_id
)
SELECT '0 customers' AS stage, COUNT(*) AS row_count FROM base_customers
UNION ALL
SELECT '1 orders', COUNT(*) FROM after_orders
UNION ALL
SELECT '2 items', COUNT(*) FROM after_items
UNION ALL
SELECT '3 products', COUNT(*) FROM after_products;
~~~

Results are 4, 5, 7, 7. CTEs label each transformation step. The optimizer may inline or materialize CTEs depending on the DBMS; the goal here is organizing logic and reconciliation, not assuming each CTE is a physical table.

## 8. Measuring Matches per Key

Total row counts show size, not which keys cause multiplication. Count right-hand rows per left-hand key.

~~~sql
SELECT
    c.id AS customer_id,
    COUNT(o.id) AS matching_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
GROUP BY c.id
ORDER BY c.id;
~~~

| customer_id | matching_orders |
|---:|---:|
| 1 | 2 |
| 2 | 3 |
| 3 | 0 |
| 4 | 0 |

This is a direct cardinality diagnostic:

- 0: no matches.
- 1: single match.
- Greater than 1: one-to-many relationship or duplicate key depending on intended grain.

### 8.1. Finding Keys with More Than One Match

~~~sql
SELECT
    customer_id,
    COUNT(*) AS matching_rows
FROM orders
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

Output shows customers 1 and 2 have multiple orders. This may be completely valid per the data model.

If a query assumed each customer has at most one order, this result proves either the assumption is wrong or data violates a business rule.

### 8.2. Checking Right-Side Uniqueness

When a JOIN expects at most one right-hand row per key:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS key_count
FROM customer_profile
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

If this returns rows, `customer_id` is not unique. A JOIN on `customer_id` will multiply rows.

To enforce uniqueness in the database when required by the domain, add a `UNIQUE` constraint/index:

~~~sql
ALTER TABLE customer_profile
ADD CONSTRAINT uq_customer_profile_customer
UNIQUE (customer_id);
~~~

Only add the constraint after cleaning existing duplicates and confirming business rules. A regular index is not synonymous with a unique index.

## 9. Distinguishing 1:1, 1:N, and N:M

### 9.1. One-to-One (1:1)

For example, `customer` and `profile` when `profile.customer_id` is `UNIQUE`:

~~~sql
SELECT c.id, cp.id
FROM customers AS c
LEFT JOIN customer_profile AS cp
    ON cp.customer_id = c.id;
~~~

Each customer has at most one profile. `LEFT JOIN` does not increase row count relative to `customers`, though profile columns may be NULL.

### 9.2. One-to-Many (1:N)

Customer with multiple orders:

~~~text
customers.id = orders.customer_id
~~~

Each customer can generate multiple result rows. This is the classic cause of repeated `COUNT(customer)` or `SUM(customer-level amount)`.

### 9.3. Many-to-Many (N:M)

For example, `students` and `courses` via `enrollments`:

~~~text
students 1 ─── N enrollments N ─── 1 courses
~~~

One student enrolls in many courses; one course has many students. When JOINed through the bridge table, rows represent **student-course pairs**, no longer students or courses.

~~~sql
SELECT
    s.id AS student_id,
    c.id AS course_id
FROM students AS s
JOIN enrollments AS e
    ON e.student_id = s.id
JOIN courses AS c
    ON c.id = e.course_id;
~~~

To count students, use `COUNT(DISTINCT s.id)`; to count enrollments, use `COUNT(*)` or `COUNT(e.id)` depending on schema.

### 9.4. Missing Part of a Composite Key

Suppose `order_items` has logical composite key `(order_id, line_no)`, and `shipment_lines` uses both columns too. JOINing solely on `order_id` matches every item of an order with every shipment line of that order.

Wrong:

~~~sql
ON oi.order_id = sl.order_id
~~~

Right when business requires line-level matching:

~~~sql
ON oi.order_id = sl.order_id
AND oi.line_no = sl.line_no
~~~

If an order has 4 items and 3 shipment lines, omitting `line_no` generates 12 pairs instead of the intended 3.

## 10. Detecting Fan-Out from Duplicate Keys

Fan-out happens when one input row generates multiple output rows because multiple right-side rows match.

Suppose we have:

~~~sql
CREATE TABLE customer_tags (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    tag VARCHAR(30) NOT NULL
);
~~~

One customer can have multiple tags. JOINing `customers → customer_tags` expands rows per tag. That is correct if the query asks for customer-tag pairs.

However, if `customer_profile` is expected to have one row per customer yet holds multiple rows, those duplicates cause bugs.

### 10.1. Counting Duplicate Keys

~~~sql
SELECT
    customer_id,
    COUNT(*) AS duplicate_count
FROM customer_profile
GROUP BY customer_id
HAVING COUNT(*) > 1;
~~~

### 10.2. Inspecting Duplicate Rows in Detail

~~~sql
WITH duplicate_keys AS (
    SELECT customer_id
    FROM customer_profile
    GROUP BY customer_id
    HAVING COUNT(*) > 1
)
SELECT cp.*
FROM customer_profile AS cp
JOIN duplicate_keys AS d
    ON d.customer_id = cp.customer_id
ORDER BY cp.customer_id, cp.id;
~~~

Do not rush to slap `DISTINCT` on to mask duplicates. Trace the source: duplicate imports, missing `UNIQUE`, wrong JOIN, multi-version history, or missing active-record filter.

### 10.3. Selecting One Record by Business Rule

If a table stores profile history and only the latest version is needed, use a window function:

~~~sql
WITH ranked_profiles AS (
    SELECT
        cp.*,
        ROW_NUMBER() OVER (
            PARTITION BY cp.customer_id
            ORDER BY cp.updated_at DESC, cp.id DESC
        ) AS rn
    FROM customer_profile AS cp
)
SELECT *
FROM ranked_profiles
WHERE rn = 1;
~~~

Define a deterministic tie-breaker. Picking an arbitrary row with `MIN(id)` or `MAX(id)` does not always equate to "the right record."

## 11. Separating Dropped Rows from Multiplied Rows

With `LEFT JOIN`, you can count matched vs. unmatched rows:

~~~sql
SELECT
    COUNT(*) AS output_rows,
    COUNT(o.id) AS matched_order_rows,
    SUM(CASE WHEN o.id IS NULL THEN 1 ELSE 0 END)
        AS unmatched_customer_rows
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
~~~

| output_rows | matched_order_rows | unmatched_customer_rows |
|---:|---:|---:|
| 7 | 5 | 2 |

Note: `unmatched_customer_rows` here counts unmatched output rows. If the left side was already multiplied at an earlier stage, this counts the same entity multiple times. When you need distinct entity counts, count distinct left keys or check the base table directly.

### 11.1. Finding Unmatched Left Rows

~~~sql
SELECT c.id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.id
);
~~~

### 11.2. Finding Orphan Right Rows

When there is no foreign key or when auditing imported data:

~~~sql
SELECT o.id, o.customer_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.id = o.customer_id
);
~~~

Enforced foreign keys prevent most orphans, yet legacy data, unvalidated constraints, out-of-band imports, or FK-less schemas can still harbor orphans.

### 11.3. Checking FULL OUTER JOIN

When reconciling two datasets:

~~~sql
SELECT
    a.id AS left_id,
    b.id AS right_id,
    CASE
        WHEN a.id IS NULL THEN 'RIGHT_ONLY'
        WHEN b.id IS NULL THEN 'LEFT_ONLY'
        ELSE 'MATCHED'
    END AS match_status
FROM source_a AS a
FULL OUTER JOIN source_b AS b
    ON b.id = a.id;
~~~

Count each category:

~~~sql
SELECT
    SUM(CASE WHEN a.id IS NOT NULL AND b.id IS NOT NULL
             THEN 1 ELSE 0 END) AS matched_rows,
    SUM(CASE WHEN a.id IS NOT NULL AND b.id IS NULL
             THEN 1 ELSE 0 END) AS left_only_rows,
    SUM(CASE WHEN a.id IS NULL AND b.id IS NOT NULL
             THEN 1 ELSE 0 END) AS right_only_rows
FROM source_a AS a
FULL OUTER JOIN source_b AS b
    ON b.id = a.id;
~~~

If the DBMS lacks `FULL OUTER JOIN`, combine two `LEFT JOIN`s with `UNION ALL`; exclude already matched rows properly on the second branch to avoid double-counting.

## 12. COUNT(*), COUNT(column), and COUNT(DISTINCT)

These are three distinct counts.

### 12.1. COUNT(*)

Counts every result row, including outer-join rows with NULL columns:

~~~sql
SELECT COUNT(*)
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
~~~

On the sample data, the result is 7.

### 12.2. COUNT(column)

Counts rows where the expression/column is non-NULL:

~~~sql
SELECT
    COUNT(*) AS output_rows,
    COUNT(o.id) AS rows_with_order
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
~~~

Results: 7 and 5. Use the right-side primary key to count matches; do not use a nullable business column because a matched row might legitimately have that column NULL.

### 12.3. COUNT(DISTINCT key)

Counts distinct non-NULL key values:

~~~sql
SELECT
    COUNT(DISTINCT c.id) AS customer_count,
    COUNT(DISTINCT o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id;
~~~

Results: 4 and 5.

### 12.4. COUNT(DISTINCT) Is Not a Cure for a Bad JOIN

If a query generates 100 rows from a broken join, `COUNT(DISTINCT customer_id)` may still return 4. That does not make the other columns in the result correct.

`DISTINCT` only alters the count or deduplicates output rows over the selected columns. It never fixes broken JOIN conditions or restores the intended grain.

### 12.5. Composite Keys

For multi-column keys, `COUNT(DISTINCT col1, col2)` syntax differs across DBMSs. A clearer, more portable approach is deduplicating in a subquery:

~~~sql
SELECT COUNT(*) AS distinct_pairs
FROM (
    SELECT DISTINCT tenant_id, external_id
    FROM imported_records
) AS pairs;
~~~

## 13. ON vs. WHERE: Common Trap with OUTER JOIN

Consider the goal: fetch every customer and join only `PAID` orders if any exist.

### 13.1. Condition in ON

~~~sql
SELECT c.id, o.id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
   AND o.status = 'PAID';
~~~

Customers without `PAID` orders still appear, with NULL order columns.

### 13.2. Condition in WHERE

~~~sql
SELECT c.id, o.id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

The `WHERE` filter drops rows where `o.status` is NULL. Effectively, customers without `PAID` orders disappear; the query behaves like an `INNER JOIN` for that predicate.

### 13.3. How to Reason About It

- `ON` defines which rows qualify as a match during the JOIN.
- `WHERE` filters rows after the JOIN relation is formed.
- For `INNER JOIN`, many predicates move between `ON` and `WHERE` with identical logical results.
- For `OUTER JOIN`, moving predicates changes which rows are preserved.

When row counts shift unexpectedly after adding a filter, check whether the predicate is in the right clause.

### 13.4. Pre-Filtering with a CTE

~~~sql
WITH paid_orders AS (
    SELECT id, customer_id, amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT c.id, po.id
FROM customers AS c
LEFT JOIN paid_orders AS po
    ON po.customer_id = c.id;
~~~

This clarifies the right-hand set being joined while preserving customers without `PAID` orders.

## 14. NULLs in JOIN Conditions

Under standard equality:

~~~sql
ON a.external_id = b.external_id
~~~

NULL does not equal NULL. When both sides are NULL, the condition is UNKNOWN (not TRUE), so no match occurs.

### 14.1. Count NULL Keys Before JOINing

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN external_id IS NULL THEN 1 ELSE 0 END)
        AS null_key_rows
FROM source_a;
~~~

Do the same for the right-hand table.

### 14.2. Should NULLs Match One Another?

Normally NULL means missing or unknown, not a shared identifier. Joining NULLs to each other via null-safe equality can trigger massive fan-out when many rows have NULL keys.

PostgreSQL supports:

~~~sql
ON a.external_id IS NOT DISTINCT FROM b.external_id
~~~

MySQL has the null-safe equality operator `<=>`. For portable SQL, clarify business intent first rather than blindly equating NULL keys.

### 14.3. NULLs in Foreign Keys

Nullable foreign keys generally allow child rows without a parent when the FK is NULL (depending on configuration and constraint type). `INNER JOIN` drops those child rows; `LEFT JOIN` starting from the child table keeps them with NULL parent columns.

## 15. JOINing Multiple One-to-Many Tables Multiplies Rows Crosswise

A subtle bug: joining two independent child tables onto the same parent table.

Suppose an order has 3 `order_items` and 2 `payments`.

~~~sql
SELECT
    o.id,
    oi.id AS item_id,
    pay.id AS payment_id
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.id
LEFT JOIN payments AS pay
    ON pay.order_id = o.id;
~~~

For an order with 3 items and 2 payments, the result produces 3 × 2 = 6 rows. Every item repeats twice, and every payment repeats three times. This is double fan-out.

### 15.1. Why Do Totals Get Inflated?

~~~sql
SELECT
    o.id,
    SUM(oi.quantity * oi.unit_price) AS item_total,
    SUM(pay.amount) AS paid_total
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.id
LEFT JOIN payments AS pay
    ON pay.order_id = o.id
GROUP BY o.id;
~~~

With 3 items and 2 payments, each item repeats twice and each payment repeats three times. Both sums are inflated.

### 15.2. Aggregate Each Child Table Before JOINing

~~~sql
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
        SUM(amount) AS paid_total
    FROM payments
    GROUP BY order_id
)
SELECT
    o.id AS order_id,
    COALESCE(it.item_total, 0) AS item_total,
    COALESCE(pt.paid_total, 0) AS paid_total
FROM orders AS o
LEFT JOIN item_totals AS it
    ON it.order_id = o.id
LEFT JOIN payment_totals AS pt
    ON pt.order_id = o.id;
~~~

Each CTE has at most one row per order. Subsequent JOINs cannot cross-multiply items with payments.

### 15.3. SUM(DISTINCT amount) Is Not a General Fix

If two legitimate payments share the same amount `100.000`, `SUM(DISTINCT amount)` adds `100.000` only once, undercounting revenue. `DISTINCT` on values never substitutes for aggregating on the right key.

## 16. JOIN and GROUP BY: Determine Grain Before Aggregating

Suppose we want revenue per customer.

If `amount` lives on `orders` and one order has multiple items:

~~~sql
SELECT
    c.id,
    SUM(o.amount) AS revenue
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id
JOIN order_items AS oi
    ON oi.order_id = o.id
GROUP BY c.id;
~~~

`o.amount` repeats for each item. Total revenue is inflated.

If you only need order revenue, do not JOIN `order_items`:

~~~sql
SELECT
    c.id,
    SUM(o.amount) AS revenue
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id
GROUP BY c.id;
~~~

If item metrics are also needed, pre-aggregate items or compute each metric at its own grain.

### 16.1. Verify Grain Using Keys

~~~sql
SELECT
    COUNT(*) AS rows_after_join,
    COUNT(DISTINCT o.id) AS distinct_orders
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.id;
~~~

If `rows_after_join` exceeds `distinct_orders`, the query has multiple rows per order. That is normal at item grain, yet wrong if order-level `amount` is summed directly.

### 16.2. Pre-Aggregate Before JOIN

~~~sql
WITH order_item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.id,
    o.amount,
    i.item_total
FROM orders AS o
LEFT JOIN order_item_totals AS i
    ON i.order_id = o.id;
~~~

After `GROUP BY`, the CTE holds at most one row per order, preserving order grain.

## 17. Checking Whether JOIN Conditions Include All Key Columns

A proper JOIN connects keys defining an explicit business relationship. If tables carry `tenant_id`, `organization_id`, or a partition key, joining on `id` alone can match across tenants.

Wrong:

~~~sql
ON a.customer_id = b.customer_id
~~~

If `customer_id` is only unique within each tenant, write:

~~~sql
ON a.tenant_id = b.tenant_id
AND a.customer_id = b.customer_id
~~~

The same holds for composite keys, data versions, record types, effective dates, or source systems.

### 17.1. Detecting Cross-Tenant Matches

~~~sql
SELECT
    a.tenant_id AS left_tenant,
    b.tenant_id AS right_tenant,
    COUNT(*) AS bad_matches
FROM a
JOIN b
    ON a.customer_id = b.customer_id
WHERE a.tenant_id <> b.tenant_id
GROUP BY a.tenant_id, b.tenant_id;
~~~

If this returns rows, the JOIN condition may be missing a tenant key. Do not inspect only row counts; verify identifying attributes and data scope.

### 17.2. Temporal Joins

Some models join by effective time ranges:

~~~sql
ON fact.customer_id = dim.customer_id
AND fact.event_time >= dim.valid_from
AND fact.event_time < dim.valid_to
~~~

If effective ranges overlap, a single event matches multiple dimension versions. Count dimension matches per fact to detect overlaps:

~~~sql
SELECT
    fact.id,
    COUNT(dim.version_id) AS matching_versions
FROM facts AS fact
LEFT JOIN customer_dimension AS dim
    ON dim.customer_id = fact.customer_id
   AND fact.event_time >= dim.valid_from
   AND fact.event_time < dim.valid_to
GROUP BY fact.id
HAVING COUNT(dim.version_id) <> 1;
~~~

Zero matches or more than one match must be investigated per data rules. Never blindly take `MAX(version_id)` without a defined rule.

## 18. Using DISTINCT and GROUP BY Appropriately

### 18.1. DISTINCT Masks Output Duplicates

~~~sql
SELECT DISTINCT c.id, c.name
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

The query returns each customer once only because the two selected columns collapse identical pairs. Adding `o.id` produces separate rows per order again.

### 18.2. GROUP BY Creates an Aggregated Grain

~~~sql
SELECT
    c.id,
    COUNT(o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
GROUP BY c.id;
~~~

One row per customer. This is an intentional shift from order/customer pairs to customer grain.

### 18.3. Never Use GROUP BY Merely to Hide Fan-Out

If a broken JOIN expands rows and `GROUP BY` collapses them back to one row, aggregated sums may already be inflated. Fix the JOIN relationship or aggregate at the proper grain beforehand.

## 19. Checking Keys and Constraints

Row-count diagnostics expose issues, while constraints prevent bad data from recurring.

### 19.1. Primary Key

`PRIMARY KEY` guarantees non-NULL uniqueness within the table. When the right-hand JOIN column is a PK, each left row matches at most one right row under full-key equality.

### 19.2. Unique Constraint

When a 1:1 relationship must be enforced:

~~~sql
ALTER TABLE customer_profile
ADD CONSTRAINT uq_customer_profile_customer
UNIQUE (customer_id);
~~~

A unique constraint protects the invariant in the database, even under concurrent writes across applications.

### 19.3. Foreign Key

~~~sql
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id);
~~~

Foreign keys ensure every non-NULL `customer_id` on an order references an existing customer when enforced. They do not restrict a customer to one order.

### 19.4. Indexes Do Not Equal Uniqueness

Regular indexes speed up lookups. Non-`UNIQUE` indexes still allow multiple rows with the same key and do not stop fan-out.

### 19.5. Constraints May Be Unvalidated or Disabled

When auditing legacy data, inspect constraint status on the DBMS. A disabled, unvalidated, or unsupported constraint may not protect current rows.

## 20. Execution Plans and Cardinality Estimates

After pinpointing which stage changes row counts, examine the execution plan to see how the DBMS executes the JOIN.

### 20.1. PostgreSQL

~~~sql
EXPLAIN
SELECT ...
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

`EXPLAIN ANALYZE` executes the query to collect actual row counts and timings:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.id;
~~~

Only use `ANALYZE` when running the query is acceptable. For `SELECT`, it executes and consumes resources; for DML, exercise extreme caution because it modifies data.

### 20.2. MySQL

MySQL provides `EXPLAIN` and `EXPLAIN ANALYZE` in supporting versions. Check estimated rows, actual rows, access type, and join order.

### 20.3. SQL Server

Use estimated/actual execution plans or `SET STATISTICS IO/TIME` per environment. Actual plans report real row counts per operator.

### 20.4. Oracle

Use `EXPLAIN PLAN` and `DBMS_XPLAN` to inspect plans; collect actual row statistics per available privileges and settings.

### 20.5. SQLite

`EXPLAIN QUERY PLAN` shows access strategy and index usage. Actual row-count reporting differs from large server DBMSs.

### 20.6. Estimated Rows vs. Actual Rows

Optimizers estimate row counts to pick join algorithms and join orders. Large gaps between estimated and actual rows often stem from stale statistics, data skew, correlated columns, or complex JOIN predicates.

- **Actual rows spike unexpectedly:** investigate duplicate keys and fan-out.
- **Actual rows lower than expected:** investigate unmatched keys, filters, and NULLs.
- **Estimates far off:** inspect statistics, histograms, indexes, and predicates.

Execution plans explain how a query runs; they do not replace checking logic and data grain.

## 21. Indexes and Performance Do Not Fix Logic Bugs

A JOIN can run blazingly fast and still return the wrong answer. Indexing a JOIN key speeds up lookups without turning a one-to-many relationship into one-to-one.

~~~sql
CREATE INDEX ix_orders_customer_id
ON orders(customer_id);
~~~

This index speeds up access by `customer_id`, while still allowing customers to have many orders. To allow at most one profile per customer, use a `UNIQUE` constraint, not a plain index.

When tuning:

1. Confirm JOIN conditions are right.
2. Confirm grain and cardinality are right.
3. Inspect actual row counts.
4. Inspect access paths and indexes.
5. Only then tune indexes or query plans.

## 22. Comparing Counts Within a Consistent Snapshot

If you run separate `COUNT` statements while writers are active, counts may mismatch because concurrent transactions insert, delete, or update rows in between.

Example:

1. Counting `orders` yields 100.
2. Another transaction inserts an order.
3. Counting the JOIN yields 101.
4. The tester mistakenly assumes the JOIN added an extra row.

For accurate comparisons:

- Use an appropriate transaction and isolation level.
- Run stage counts inside a single statement when possible.
- Use fixed fixtures for tests.
- On live systems, note the timestamp/snapshot of each measurement.

Snapshot semantics differ across DBMSs; never assume the same isolation level name gives identical behavior everywhere.

## 23. General Diagnostic Query

A useful template for `LEFT JOIN`:

~~~sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT l.id) AS distinct_left_keys,
    COUNT(DISTINCT r.id) AS distinct_right_keys,
    COUNT(r.id) AS matched_right_rows,
    SUM(CASE WHEN r.id IS NULL THEN 1 ELSE 0 END)
        AS unmatched_left_rows
FROM left_table AS l
LEFT JOIN right_table AS r
    ON r.left_id = l.id;
~~~

Substitute your actual table and key names.

Interpretation:

- `joined_rows`: rows after `LEFT JOIN`.
- `distinct_left_keys`: left entities present.
- `distinct_right_keys`: right entities matched.
- `matched_right_rows`: output rows with non-NULL right key; if right key is PK, this equals matched right rows.
- `unmatched_left_rows`: unmatched output rows; if the left side was already multiplied earlier, this may exceed distinct unmatched left entities.

### 23.1. Counting Unmatched Entities Accurately

~~~sql
SELECT COUNT(*) AS unmatched_left_entities
FROM left_table AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM right_table AS r
    WHERE r.left_id = l.id
);
~~~

This counts left rows with no matches without multiplying by multiple matches.

### 23.2. Counting Fan-Out per Key

~~~sql
SELECT
    l.id,
    COUNT(r.id) AS match_count
FROM left_table AS l
LEFT JOIN right_table AS r
    ON r.left_id = l.id
GROUP BY l.id
HAVING COUNT(r.id) > 1
ORDER BY match_count DESC, l.id;
~~~

This is usually the very first query to run when a JOIN returns too many rows.

## 24. Debugging a Real Query Step by Step

Suppose a report needs one row per customer, showing total order amount and total item quantity purchased.

### Step 1 — Write Down Output Grain

One row = one customer. Thus final row count must not exceed the number of customers in the report's scope.

### Step 2 — Count Baseline

~~~sql
SELECT COUNT(*) FROM customers;
~~~

Also count scoped customers if filtered.

### Step 3 — Inspect customer → orders JOIN

~~~sql
SELECT
    c.id,
    COUNT(o.id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
GROUP BY c.id;
~~~

Verify 0, 1, or multiple orders per customer.

### Step 4 — Inspect orders → items JOIN

~~~sql
SELECT
    o.id,
    COUNT(oi.id) AS item_count
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.id
GROUP BY o.id;
~~~

Verify whether orders without items should be kept or dropped per domain rules.

### Step 5 — Inspect items → products JOIN

~~~sql
SELECT
    oi.id,
    COUNT(p.id) AS product_matches
FROM order_items AS oi
LEFT JOIN products AS p
    ON p.id = oi.product_id
GROUP BY oi.id
HAVING COUNT(p.id) <> 1;
~~~

If this returns rows, an item has a missing product or `product_id` is not unique in `products`.

### Step 6 — Aggregate Before Joining Back to Customer

~~~sql
WITH order_totals AS (
    SELECT
        customer_id,
        SUM(amount) AS total_order_amount,
        COUNT(*) AS order_count
    FROM orders
    GROUP BY customer_id
),
item_totals AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity) AS total_item_quantity
    FROM orders AS o
    JOIN order_items AS oi
        ON oi.order_id = o.id
    GROUP BY o.customer_id
)
SELECT
    c.id AS customer_id,
    COALESCE(ot.order_count, 0) AS order_count,
    COALESCE(ot.total_order_amount, 0) AS total_order_amount,
    COALESCE(it.total_item_quantity, 0) AS total_item_quantity
FROM customers AS c
LEFT JOIN order_totals AS ot
    ON ot.customer_id = c.id
LEFT JOIN item_totals AS it
    ON it.customer_id = c.id;
~~~

Each CTE holds at most one row per customer. The two final `LEFT JOIN`s preserve customer grain without multiplying order sums by item counts.

### Step 7 — Check Invariants

~~~sql
SELECT
    COUNT(*) AS report_rows,
    COUNT(DISTINCT customer_id) AS distinct_customers
FROM (
    -- place report query here
) AS report;
~~~

If the report requires one row per customer, both numbers must match and equal the scoped customer count.

## 25. Regression Testing for Cardinality

A query can pass on today's data yet fail when a customer gets 10 orders or an order gets multiple payments. Build fixtures covering:

- A left row with 0 matches.
- A left row with exactly 1 match.
- A left row with multiple matches.
- Multiple right rows sharing one key.
- NULL keys if permitted by schema.
- Orphan rows when testing FK-less systems.
- Multiple one-to-many child tables JOINed together.
- Duplicates in columns not declared unique.

### 25.1. Grain Assertion

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_order_count
FROM (
    -- query under test
) AS q;
~~~

Assert both numbers match when the query must return one row per order.

### 25.2. Unmatched Row Assertion

If every order must have a customer:

~~~sql
SELECT COUNT(*) AS orphan_orders
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.id = o.customer_id
);
~~~

Assert the result equals 0. Even with active FKs, this check remains useful for auditing imported data or inconsistent environments.

### 25.3. At-Most-One Match Assertion

If every item must reference exactly one product:

~~~sql
SELECT oi.id
FROM order_items AS oi
LEFT JOIN products AS p
    ON p.id = oi.product_id
GROUP BY oi.id
HAVING COUNT(p.id) <> 1;
~~~

Assert zero rows returned.

### 25.4. Independent Amount Cross-Check

To verify the report did not multiply amounts:

~~~sql
SELECT SUM(amount) AS source_total
FROM orders;
~~~

Compare against the sum of order amounts in the report under the same scope and snapshot. Never take the reference sum from a query already JOINed to `order_items` without proving each order appears once.

## 26. DBMS Differences to Watch When Counting

Basic `COUNT` and `JOIN` concepts apply broadly, though syntax and type details vary:

- PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, and SQLite all support standard `INNER`/`LEFT JOIN`.
- `FULL OUTER JOIN` is absent in MySQL; emulate it with two `LEFT JOIN`s and `UNION ALL`.
- SQLite added `RIGHT`/`FULL OUTER JOIN` in version 3.39.0; older runtimes require alternatives.
- Identifier quoting and schema/database naming differ.
- `COUNT` return types vary by driver; SQL Server `COUNT` returns `int` while `COUNT_BIG` returns `bigint`. PostgreSQL `COUNT` returns `bigint`.
- Aggregate `FILTER` syntax varies in support; `CASE WHEN` inside aggregates is more portable.
- Null-safe equality syntax differs by DBMS.
- `EXPLAIN`/actual execution plans differ in presentation and detail.

### 26.1. FULL OUTER JOIN Workaround for MySQL

An emulation pattern:

~~~sql
SELECT
    a.id AS left_id,
    b.id AS right_id
FROM source_a AS a
LEFT JOIN source_b AS b
    ON b.id = a.id

UNION ALL

SELECT
    a.id AS left_id,
    b.id AS right_id
FROM source_b AS b
LEFT JOIN source_a AS a
    ON a.id = b.id
WHERE a.id IS NULL;
~~~

The first branch keeps all left rows including matches. The second branch adds only unmatched right rows. Use `UNION ALL` to avoid deduplication overhead and avoid collapsing meaningful duplicate rows.

## 27. Common Pitfalls

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| JOIN returns more rows than left table | 1:N relationship or right-side duplicate key | COUNT matches per key |
| INNER JOIN drops rows | No match, NULL, filter, or wrong condition | LEFT JOIN + WHERE right.pk IS NULL |
| LEFT JOIN still drops left rows | Right-side predicate placed in WHERE | Check ON vs. WHERE |
| COUNT(*) exceeds COUNT(DISTINCT id) | One entity produces multiple output rows | Clarify grain |
| SUM(amount) is inflated | JOINed to detail table | Aggregate child before JOIN |
| Row count grows as 3×2 product | Two 1:N child tables JOINed together | Count cardinality per child table |
| One key has far too many matches | Duplicate key or missing composite key column | GROUP BY/HAVING and check predicate |
| Some rows fail to match despite matching IDs | Data types, whitespace, collation, or tenant | Compare raw values, casts, scope |
| NULL does not match NULL | Standard SQL equality semantics | Decide if null-safe join fits domain |
| Results change between two counts | Active writes or different snapshots | Transactions/isolation |
| Query is right but slow | Indexes/statistics/plan | EXPLAIN actual plan |
| DISTINCT gives right row count but wrong sum | DISTINCT hides output duplicates | Check aggregates and grain |

## 28. Checklist Before Declaring a JOIN Correct

1. What is the output grain: one row per which entity, pair, or detail?
2. What is the baseline row count of each input table?
3. What is the row count after each JOIN?
4. How do distinct key counts change before and after?
5. Is the right-hand JOIN key `UNIQUE`/`PRIMARY KEY`?
6. Is the true relationship 1:1, 1:N, or N:M?
7. Are any composite key, tenant key, or temporal columns missing?
8. Are there duplicate keys or historical versions needing active-row selection?
9. Are there unmatched rows on either side?
10. Are NULLs handled per business rules?
11. Is each predicate properly placed in `ON` vs. `WHERE`?
12. Are two 1:N child tables causing cross-multiplication fan-out?
13. Is `COUNT(*)` being confused with `COUNT(DISTINCT entity_key)`?
14. Are aggregates computed at the proper grain?
15. Is `DISTINCT` masking a bug instead of fixing the root cause?
16. Do constraints actually enforce uniqueness and referential integrity?
17. Were all counts taken within a consistent data snapshot?
18. Are actual row counts in the execution plan close to estimates?
19. Are there test fixtures for 0, 1, and multiple matches?
20. Does the final query assert grain/uniqueness?

## 29. Practice Exercises with Solutions

Use the sample dataset from Section 3 unless specified otherwise.

### Exercise 1. Count Baselines

**Prompt:** How many rows do `customers`, `orders`, and `order_items` have?

**Solution:** 4, 5, and 7 respectively.

### Exercise 2. How Many Rows in INNER JOIN customers and orders?

~~~sql
SELECT COUNT(*)
FROM customers c
JOIN orders o ON o.customer_id = c.id;
~~~

**Solution:** 5 rows. Customer 1 has 2 orders, customer 2 has 3 orders; customers 3 and 4 are dropped.

### Exercise 3. How Many Rows in LEFT JOIN customers and orders?

**Solution:** 7 rows. Five matches plus one row each for orderless customers 3 and 4.

### Exercise 4. How Many Distinct Customers in LEFT JOIN?

~~~sql
SELECT COUNT(DISTINCT c.id)
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id;
~~~

**Solution:** 4.

### Exercise 5. How Many Orders Match?

**Solution:** `COUNT(o.id)` equals 5 since `o.id` is a non-NULL primary key.

### Exercise 6. Find Customers Without Orders

~~~sql
SELECT c.id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM orders o
    WHERE o.customer_id = c.id
);
~~~

**Solution:** customers 3 and 4.

### Exercise 7. Which Order Has No Items?

~~~sql
SELECT o.id
FROM orders o
WHERE NOT EXISTS (
    SELECT 1 FROM order_items oi
    WHERE oi.order_id = o.id
);
~~~

**Solution:** order 104.

### Exercise 8. How Many Rows in INNER JOIN orders and order_items?

**Solution:** 7. Order 104 has no items and is dropped.

### Exercise 9. How Many Rows in LEFT JOIN orders and order_items?

**Solution:** 8. Seven matched items plus one preserved row for order 104.

### Exercise 10. COUNT(*) and COUNT(oi.id) in LEFT JOIN orders/items?

**Solution:** `COUNT(*)` = 8; `COUNT(oi.id)` = 7 because order 104's row has NULL `oi.id`.

### Exercise 11. Find Customers with More Than Two Orders

~~~sql
SELECT customer_id, COUNT(*)
FROM orders
GROUP BY customer_id
HAVING COUNT(*) > 2;
~~~

**Solution:** customer 2 has 3 orders.

### Exercise 12. Why Did JOINing profile Multiply Rows?

**Prompt:** Query `customers LEFT JOIN customer_profile` on `customer_id`. One customer has 3 profile rows.

**Solution:** one customer row matched 3 right rows, yielding 3 output rows. Check for duplicate keys and select the active profile or add `UNIQUE` if the relationship is truly 1:1.

### Exercise 13. Why Don't Plain Indexes Prevent Duplicates?

**Solution:** plain indexes only speed up lookups. Without `UNIQUE`, multiple rows sharing the same value remain permitted.

### Exercise 14. Placing status in WHERE Dropped Customers Without PAID Orders. Why?

**Solution:** `o.status` on unmatched rows is NULL; `WHERE o.status = 'PAID'` drops those rows. Move the filter into `ON` or pre-filter `orders` in a CTE to preserve all customers.

### Exercise 15. JOINing Items and Payments Yielded 6 Rows for an Order with 3 Items and 2 Payments. Why?

**Solution:** two independent one-to-many relationships create a `3 × 2` product. Pre-aggregate each child table by `order_id` before JOINing.

### Exercise 16. Should SUM(DISTINCT payment.amount) Fix Inflated Totals?

**Solution:** no. Two valid payments with identical amounts would only be counted once. Fix the grain and join fan-out instead.

### Exercise 17. COUNT(DISTINCT customer_id) Returns 4. Does That Prove the Query Is Right?

**Solution:** no. It only proves 4 distinct customer keys appear; other columns and aggregates can still be multiplied or mismatched.

### Exercise 18. Missing Composite Key

**Prompt:** items and shipment lines must join on `order_id` and `line_no`, yet the query uses only `order_id`.

**Solution:** each item matches every shipment line on the same order. Add `line_no` to the JOIN condition.

### Exercise 19. Does NULL = NULL Match?

**Solution:** no in standard SQL equality because the result is UNKNOWN. Use null-safe equality only when the business treats two NULLs as the same group.

### Exercise 20. Count Orphan Orders

~~~sql
SELECT COUNT(*)
FROM orders o
WHERE NOT EXISTS (
    SELECT 1 FROM customers c
    WHERE c.id = o.customer_id
);
~~~

**Solution:** if FKs are enforced, the result is 0; still useful when auditing legacy data or constraint-free environments.

### Exercise 21. Why Count After Every JOIN?

**Solution:** to isolate the very first stage that drops or multiplies rows, rather than staring at the final count and guessing.

### Exercise 22. What Is the Grain of the customer-order JOIN?

**Solution:** one row per matched customer-order pair, equivalent to one row per order when each order belongs to exactly one customer.

### Exercise 23. What Is the Grain of the order-order_item JOIN?

**Solution:** one row per matched order item; orders with multiple items produce multiple rows.

### Exercise 24. How Do You Verify a Query Returns One Row per Order?

**Solution:** wrap the query in a subquery and compare `COUNT(*)` with `COUNT(DISTINCT order_id)`. Both must be equal when `order_id` is non-NULL and the grain is strictly one row per order.

### Exercise 25. Why Use a Consistent Snapshot When Counting?

**Solution:** data can change between statements. If baseline and post-JOIN counts read different snapshots, discrepancies can come from concurrent writes rather than the JOIN itself.

## 30. Summary

Reconciling row counts before and after every JOIN is a simple yet highly effective testing technique. It reveals where a query drops rows, multiplies rows, or shifts grain.

- **Count both rows and distinct keys:** `COUNT(*)` gives output row count; `COUNT(DISTINCT key)` gives distinct entities/pairs.
- **INNER JOIN can shrink, preserve, or grow row counts.** `LEFT JOIN` preserves left rows yet can still expand row counts via multiple matches.
- **Inspect cardinality per key:** `GROUP BY`/`HAVING` catches duplicate keys and fan-out.
- **Define grain before JOINing:** one row per customer differs from one row per order and one row per `order_item`.
- **Place predicates in the right clause:** `ON` and `WHERE` produce different outcomes on `OUTER JOIN`s.
- **Aggregate at the proper grain:** joining two 1:N child tables cross-multiplies rows and inflates `SUM`/`COUNT`.
- **Enforce invariants with constraints:** `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` prevent recurring data bugs.
- **Count in a consistent snapshot and check actual execution plans:** separate data mutations, true cardinality, and optimizer estimates.
- **Test 0, 1, and multiple matches:** a query passing on current data can fail once relationships grow.

When debugging, walk the sequence **baseline → first JOIN → next JOIN → per-key match counts → grain check → aggregates → invariant reconciliation**. This pinpoints the exact JOIN causing the discrepancy and keeps report outputs faithful to data semantics.
