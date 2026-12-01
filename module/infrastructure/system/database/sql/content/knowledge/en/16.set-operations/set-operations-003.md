# INTERSECT to Find the Set Intersection

## 1. What question does set intersection answer?

In set mathematics, the **intersection of two sets** is the set of elements **present in both sets**. If:

~~~text
Set A = {1, 2, 3, 4, 6}
Set B = {1, 3, 5, 6}

A ∩ B = {1, 3, 6}
~~~

then `1`, `3`, and `6` are the shared elements. In SQL, the **`INTERSECT`** operator returns the intersection between **two query results**:

~~~sql
SELECT customer_id
FROM web_orders

INTERSECT

SELECT customer_id
FROM store_orders;
~~~

Meaning: retrieve the customer IDs that **purchased on the website** and **also purchased at a physical store**.

Set intersection in SQL is not limited to a single identifier. You can intersect two sets of **value pairs** such as `(customer_id, product_id)` or multi-column rows. In that case, a row belongs to the intersection only if **corresponding values across all columns** are considered equal under set operation semantics.

Key points to keep in mind from the start:

- `INTERSECT` combines the **results of two `SELECT` statements**; it does not join individual rows by key like `JOIN`.
- By default, `INTERSECT` uses **set semantics**, so duplicate rows in the intersection appear only **once**.
- Both sides must have the **same number of columns**, and data types at **matching positions** must be comparable under the DBMS's rules.
- `INTERSECT` does not guarantee **row ordering**; for deterministic output, place `ORDER BY` at the end of the set expression.
- If you need to preserve the multiplicity of each row, some DBMSs support the `INTERSECT ALL` variant; this variant is not always available.

This lesson belongs to the **Set Operations** section in SQL and focuses on `INTERSECT`: syntax, output, `NULL` handling, differences from `JOIN`/`EXISTS`, portability, and common mistakes.

## 2. Sample dataset: customers buying via website and store

To make results easy to verify visually, we use two transaction tables:

- `web_orders`: website transactions.
- `store_orders`: in-store transactions.

Each transaction in this illustrative dataset is associated with **one customer** and **one product**. This is a minimal model for learning intersection; real sales systems typically have separate orders and order-line-items tables to hold multiple products per order.

### 2.1. Create tables

The following statements use standard SQL syntax suitable for practicing on PostgreSQL and other DBMSs supporting `INTERSECT`, adjusting DDL syntax if necessary.

~~~sql
CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

CREATE TABLE products (
    product_id   INTEGER PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL
);

CREATE TABLE web_orders (
    web_order_id INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL,
    product_id   INTEGER NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (product_id)  REFERENCES products(product_id)
);

CREATE TABLE store_orders (
    store_order_id INTEGER PRIMARY KEY,
    customer_id    INTEGER NOT NULL,
    product_id     INTEGER NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (product_id)  REFERENCES products(product_id)
);
~~~

In both transaction tables, `customer_id` is **not unique**: a customer can make multiple purchases. Similarly, `product_id` can repeat when multiple transactions buy the same product. Foreign key constraints ensure non-`NULL` IDs reference existing parent records; in this example, both transaction ID columns are declared `NOT NULL`.

### 2.2. Insert sample data

~~~sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi'),
    (4, 'Dung'),
    (5, 'Ha'),
    (6, 'Lan'),
    (7, 'Minh');

INSERT INTO products (product_id, product_name)
VALUES
    (10, 'Notebook'),
    (20, 'Ballpoint pen'),
    (30, 'Keyboard'),
    (40, 'Mouse');

INSERT INTO web_orders (web_order_id, customer_id, product_id)
VALUES
    (101, 1, 10),
    (102, 1, 20),
    (103, 2, 10),
    (104, 3, 20),
    (105, 4, 30),
    (106, 6, 10);

INSERT INTO store_orders (store_order_id, customer_id, product_id)
VALUES
    (201, 1, 10),
    (202, 1, 10),
    (203, 3, 30),
    (204, 5, 10),
    (205, 6, 10),
    (206, 6, 40);
~~~

Transactions:

| Channel | Transaction ID | Customer | Product |
| --- | ---: | --- | --- |
| Website | 101 | 1 — An | 10 — Notebook |
| Website | 102 | 1 — An | 20 — Ballpoint pen |
| Website | 103 | 2 — Binh | 10 — Notebook |
| Website | 104 | 3 — Chi | 20 — Ballpoint pen |
| Website | 105 | 4 — Dung | 30 — Keyboard |
| Website | 106 | 6 — Lan | 10 — Notebook |
| Store | 201 | 1 — An | 10 — Notebook |
| Store | 202 | 1 — An | 10 — Notebook |
| Store | 203 | 3 — Chi | 30 — Keyboard |
| Store | 204 | 5 — Ha | 10 — Notebook |
| Store | 205 | 6 — Lan | 10 — Notebook |
| Store | 206 | 6 — Lan | 40 — Mouse |

Customer IDs appearing per transaction:

~~~text
web_orders:   1, 1, 2, 3, 4, 6
store_orders: 1, 1, 3, 5, 6, 6

Distinct customers on web:    {1, 2, 3, 4, 6}
Distinct customers in store:  {1, 3, 5, 6}
Customers present in both:    {1, 3, 6}
~~~

The dataset intentionally includes **duplicate IDs** within each channel. That lets us observe how `INTERSECT` handles deduplication.

## 3. Basic syntax of INTERSECT

Common form:

~~~sql
SELECT <col_1>, <col_2>, ...
FROM <source_A>
WHERE <condition_A>

INTERSECT

SELECT <matching_col_1>, <matching_col_2>, ...
FROM <source_B>
WHERE <condition_B>;
~~~

`INTERSECT` operates on the **output row sets of two `SELECT` operands**. The two queries can read different tables, different views, or different filtered subsets of the same table.

### 3.1. Finding customers who purchased in both channels

~~~sql
SELECT customer_id
FROM web_orders

INTERSECT

SELECT customer_id
FROM store_orders

ORDER BY customer_id;
~~~

Result:

| customer_id |
| ---: |
| 1 |
| 3 |
| 6 |

Only three rows are returned, even though customer An appears twice in each transaction table and Lan appears twice in `store_orders`.

Read the SQL statement in **semantic** steps:

1. `SELECT customer_id FROM web_orders` produces a list of IDs from website transactions.
2. `SELECT customer_id FROM store_orders` produces a list of IDs from store transactions.
3. `INTERSECT` keeps **rows whose values appear in both results**, removing duplicates by default.
4. `ORDER BY customer_id` sorts the rows **of the final result** by ID ascending.

These steps are a conceptual model for understanding the output, **not a mandatory physical execution sequence** forced on the DBMS. The optimizer may choose hashing, sorting, or other plan transformations.

### 3.2. Interpreting the result in business terms

`customer_id = 1` is present in both channels and is kept. The same holds for `3` and `6`.

`customer_id = 2` and `4` only have web transactions, so they are not in the intersection. `customer_id = 5` only has a store transaction, so it is also excluded. Customer `7` has no transactions in either table and therefore belongs to neither set.

**`INTERSECT` does not return customer names in this example** because both `SELECT`s only select `customer_id`. To retrieve names, join the intersection with `customers` in a separate step (see Section 11).

## 4. INTERSECT removes duplicate rows by default

### 4.1. Identical rows appear only once

Under common semantics and standard SQL, `INTERSECT` defaults to **`INTERSECT DISTINCT`**: each distinct row in the intersection appears only once.

With our sample data:

~~~text
Website:  [1, 1, 2, 3, 4, 6]
Store:    [1, 1, 3, 5, 6, 6]

INTERSECT: [1, 3, 6]
~~~

Specifically:

- ID `1` appears twice on web and twice in store, yet the output contains only **one row `1`**.
- ID `3` appears once on each side; the output has one row `3`.
- ID `6` appears once on web and twice in store; the output has one row `6`.

Therefore, the following query is usually **unnecessary** merely to guarantee deduplicated `INTERSECT` output:

~~~sql
SELECT DISTINCT customer_id
FROM web_orders

INTERSECT

SELECT DISTINCT customer_id
FROM store_orders;
~~~

It produces the exact same **distinct result set** as the version without `DISTINCT` on both sides. Adding `DISTINCT` to each `SELECT` can make the query longer and introduce redundant computation steps, depending on how the DBMS optimizer handles it.

### 4.2. INTERSECT ALL preserves occurrence counts by a different rule

Some DBMSs, including PostgreSQL, support:

~~~sql
SELECT customer_id
FROM web_orders

INTERSECT ALL

SELECT customer_id
FROM store_orders

ORDER BY customer_id;
~~~

`INTERSECT ALL` uses **multiset (bag) semantics**. If a row value `x` appears `a` times in the left result and `b` times in the right result, the number of times `x` appears in the intersection is:

\[
\min(a,b)
\]

Applying this:

| customer_id | Count on web | Count in store | `INTERSECT` | `INTERSECT ALL` |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 2 | 1 | 2 |
| 2 | 1 | 0 | 0 | 0 |
| 3 | 1 | 1 | 1 | 1 |
| 4 | 1 | 0 | 0 | 0 |
| 5 | 0 | 1 | 0 | 0 |
| 6 | 1 | 2 | 1 | 1 |

Hence `INTERSECT ALL` returns **4 rows**, sorted as `1, 1, 3, 6`. Default `INTERSECT` returns **3 rows**: `1, 3, 6`.

This is purely the **occurrence count of the same value across two results**, not a pairing of corresponding transactions. An's two website orders are not automatically “matched one-to-one” with An's two store receipts.

**Portability note:** `INTERSECT ALL` is not supported by every DBMS or every version. If the requirement is simply to find the **set of common customers**, default `INTERSECT` is simpler and more appropriate.

## 5. Multi-column intersection: matching the entire row

### 5.1. Intersecting by customer–product pairs

A different question from Section 3:

> Which **customer and product** pairs appear in transactions across both channels?

We must compare **two columns at once**:

~~~sql
SELECT customer_id, product_id
FROM web_orders

INTERSECT

SELECT customer_id, product_id
FROM store_orders

ORDER BY customer_id, product_id;
~~~

Result:

| customer_id | product_id | Meaning |
| ---: | ---: | --- |
| 1 | 10 | An bought Notebook in both channels |
| 6 | 10 | Lan bought Notebook in both channels |

**Why isn't customer Chi (ID 3) included?**

Chi has a web transaction for product `20` and a store transaction for product `30`. Chi **appears in both channels**, but the **pair `(3, product_id)` does not match** across the two sides:

~~~text
Web:     (3, 20)
Store:   (3, 30)

These two rows differ; they are not in the pair-wise intersection.
~~~

Two business questions yield two different results:

| Question | Columns forming the set | Result |
| --- | --- | --- |
| Which customers bought in both channels? | `customer_id` | 1, 3, 6 |
| Which customers bought the **same product** in both channels? | `customer_id, product_id` | (1,10), (6,10) |

Choosing **which columns participate in the intersection** is part of defining the problem itself, not merely a display choice.

### 5.2. Matching is positional, not by column name

Set operations compare values according to the **listed order of columns**. The following example has two numeric columns on both sides but **wrong semantics**:

~~~sql
-- Logic error: column order in the right query is swapped.
SELECT customer_id, product_id
FROM web_orders

INTERSECT

SELECT product_id, customer_id
FROM store_orders;
~~~

The DBMS may still accept this because both columns have compatible numeric types. However, position 1 on web (customer ID) is being compared against position 1 in store (product ID), and vice versa. This is a **semantic error** even though the SQL does not necessarily raise a syntax error.

Always ensure:

~~~text
Left column 1  ↔ Right column 1  (same meaning)
Left column 2  ↔ Right column 2  (same meaning)
...
~~~

### 5.3. A row matches only when all corresponding columns match

If you select three columns:

~~~sql
SELECT customer_id, product_id, web_order_id
FROM web_orders

INTERSECT

SELECT customer_id, product_id, store_order_id
FROM store_orders;
~~~

the SQL compares **three components**, including the **transaction ID** in the last position. `web_order_id` and `store_order_id` come from two different numbering sequences and have no reason to be treated as the same entity merely because both are integers. The query will likely return an **empty set** on the sample data.

To find intersections by customer and product, **do not include transaction IDs** in the `SELECT` list participating in `INTERSECT`. If transaction details must be displayed after finding the intersection, define separate selection/joining rules.

## 6. Structural compatibility rules between two SELECTs

For a standard `INTERSECT`, both sides must meet these basic requirements:

| Requirement | Valid example | Error-prone example |
| --- | --- | --- |
| **Same column count** | One column on both sides | One side selects one column, the other selects two |
| **Positional type compatibility** | Both customer IDs are `INTEGER` | One side is numeric, the other is text with no valid comparison |
| **Semantically aligned column order** | Both `customer_id, product_id` | One side `customer_id, product_id`, the other swapped |
| **Same unit/meaning** | Customer ID with customer ID | Customer ID with department ID despite both being numbers |
| **Consistent result granularity** | Distinct customer ID list | One side is detailed transactions, the other is a monthly summary |

Column count error example:

~~~sql
-- One-column query INTERSECT two-column query: invalid.
SELECT customer_id
FROM web_orders

INTERSECT

SELECT customer_id, product_id
FROM store_orders;
~~~

Fix by selecting one column on both sides:

~~~sql
SELECT customer_id
FROM web_orders

INTERSECT

SELECT customer_id
FROM store_orders;
~~~

The DBMS determines result types based on **set operator type compatibility/coercion rules**. These rules can differ among PostgreSQL, SQL Server, Oracle, SQLite, and MySQL/MariaDB. If one side uses `INTEGER` and the other uses a `VARCHAR` containing digits, do not rely on implicit casting.

When normalization is genuinely needed, cast explicitly **with validation**:

~~~sql
-- Structural example if two sources store IDs in different types:
SELECT CAST(customer_id AS BIGINT) AS customer_id
FROM web_orders

INTERSECT

SELECT CAST(customer_id AS BIGINT) AS customer_id
FROM store_orders;
~~~

In our sample data, both columns are already `INTEGER`, so this is unnecessary. In production data, handle non-convertible values and precision loss before writing a cast.

### Where do result column names come from?

Typically, **output column names/labels of a set operation** are determined by the first `SELECT` list, with minor details varying by DBMS.

~~~sql
SELECT customer_id AS shared_customer_id
FROM web_orders

INTERSECT

SELECT customer_id AS store_customer_id
FROM store_orders

ORDER BY shared_customer_id;
~~~

The expected output label is `shared_customer_id`, not two separate columns `shared_customer_id` and `store_customer_id`. Set intersection returns **a single column** per corresponding position.

Do not use aliases on the right-hand side expecting them to change output column order or meaning. In applications, define stable aliases on the first branch or wrap the set query in a CTE and select the desired names outside.

## 7. NULL in INTERSECT: different from standard equality

This is a very common point of confusion once learners know:

~~~sql
SELECT NULL = NULL;
-- Logical result is UNKNOWN/NULL in most DBMSs, not TRUE.
~~~

In ordinary comparisons, `NULL` represents a missing or unknown value; `NULL = NULL` **does not return `TRUE`**.

However, when set operations like `INTERSECT` identify duplicate and common rows, `NULL` values at matching positions are handled under **set-level equivalence rules**: two `NULL` cells are treated as **not distinct** when determining whether a row appears in both results.

Example on PostgreSQL and DBMSs supporting `INTERSECT`:

~~~sql
SELECT CAST(NULL AS INTEGER) AS code

INTERSECT

SELECT CAST(NULL AS INTEGER) AS code;
~~~

The result is **one row** with `code = NULL`.

Conversely:

~~~sql
SELECT CAST(NULL AS INTEGER) AS code
WHERE CAST(NULL AS INTEGER) IN (
    SELECT CAST(NULL AS INTEGER)
);
~~~

on DBMSs supporting `FROM`-less `SELECT` like PostgreSQL returns **zero rows**, because `NULL IN {NULL}` evaluates to `UNKNOWN`, and `WHERE` only keeps rows where the condition evaluates to `TRUE`.

**Conclusion:** `INTERSECT` and `IN` both relate to set membership, but **do not share the same `NULL` semantics** in every case.

### 7.1. Multi-column intersection containing NULL

If both sides return `(NULL, 10)`, that row can appear once in default `INTERSECT`. However, `(NULL, 10)` and `(NULL, 20)` are **two different rows** because the second column differs.

~~~sql
SELECT
    CAST(NULL AS INTEGER) AS customer_id,
    10 AS product_id

INTERSECT

SELECT
    CAST(NULL AS INTEGER) AS customer_id,
    10 AS product_id;
-- One row: (NULL, 10)
~~~

In real systems, treating two unknown values as “equal” under set semantics **does not prove** they belong to the same actual customer. When matching customers by identity, it is best to use non-`NULL`, properly constrained keys.

### 7.2. INTERSECT ALL with NULL

In DBMSs supporting `INTERSECT ALL`, `NULL` rows have their occurrence counts computed by taking **the smaller count between the two sides**, just like non-`NULL` rows. Thus, if one side has two `NULL` rows and the other has three `NULL` rows, `INTERSECT ALL` returns **two `NULL` rows**.

This differs from `JOIN ... ON a.code = b.code`: a standard `=` does not match two `NULL`s together. When rewriting `INTERSECT` as `JOIN` or `EXISTS` over nullable columns, decide whether you need to preserve intersection's `NULL`-matching semantics.

## 8. WHERE inside each branch of INTERSECT

Each `SELECT` is an independent query and can have its own filters.

Example:

> Find customers who bought **Notebook (ID 10)** on both the website and in store.

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 10

INTERSECT

SELECT customer_id
FROM store_orders
WHERE product_id = 10

ORDER BY customer_id;
~~~

On web for product 10, customer IDs are `1, 2, 6`. In store for product 10, IDs are `1, 1, 5, 6`. The distinct intersection is:

| customer_id |
| ---: |
| 1 |
| 6 |

This is not the question “bought on web and once bought product 10 in store”. Filtering product 10 in **both `SELECT`s** requires the customer ID to appear in **each product-10-filtered set**.

If you filter by product on only one side:

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 10

INTERSECT

SELECT customer_id
FROM store_orders

ORDER BY customer_id;
~~~

on the sample data it also outputs `1, 6`, but the **business rule is different**: the customer must have bought product 10 on web and bought **any product** in store. As data changes, the two queries can return different results.

### 8.1. Conditions on the two sources need not be identical

For example, find customers who **bought a Ballpoint pen on web** and **bought a Keyboard in store**:

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 20

INTERSECT

SELECT customer_id
FROM store_orders
WHERE product_id = 30

ORDER BY customer_id;
~~~

The web query returns `1, 3`; store for product 30 returns `3`. The intersection is **customer 3 — Chi**.

This demonstrates `INTERSECT`'s expressiveness: the two sources can represent **two different conditions**, and the intersection yields entities satisfying **both conditions**.

### 8.2. When conditions require filtering on another table

If you only want customers belonging to a specific business segment, filter via `JOIN` or `WHERE` in each branch. For instance, find customers with IDs `1` through `5` who bought in both channels:

~~~sql
SELECT customer_id
FROM web_orders
WHERE customer_id BETWEEN 1 AND 5

INTERSECT

SELECT customer_id
FROM store_orders
WHERE customer_id BETWEEN 1 AND 5

ORDER BY customer_id;
-- 1, 3
~~~

An alternative is to compute the full intersection first, then **filter the intersection result** in an outer query. That approach can be more readable when a uniform condition applies to the final result (see Section 11).

## 9. Subqueries and CTEs for reusing an intersection

An intersection is often an **intermediate set**. You can place it inside a Common Table Expression (`WITH`) and query it further.

### 9.1. Retrieving names of customers who bought in both channels

~~~sql
WITH customers_in_both_channels AS (
    SELECT customer_id
    FROM web_orders

    INTERSECT

    SELECT customer_id
    FROM store_orders
)
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
JOIN customers_in_both_channels AS both
    ON both.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

Result:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |
| 3 | Chi |
| 6 | Lan |

We do not place `customer_name` inside the two transaction queries because transaction tables **do not need to store customer names**. They only need to return the **shared key** `customer_id`; after finding the intersection, join with `customers` to retrieve names.

If an order table stores denormalized customer names that may change over time, including names alongside IDs in `INTERSECT` can cause truly matching customer IDs to miss the intersection because their stored names differ. Intersect on **entity-identifying keys**, then enrich display attributes in an outer layer.

### 9.2. Using CTEs to name each set

~~~sql
WITH
web_customers AS (
    SELECT customer_id
    FROM web_orders
    WHERE product_id = 10
),
store_customers AS (
    SELECT customer_id
    FROM store_orders
    WHERE product_id = 10
)
SELECT customer_id
FROM web_customers

INTERSECT

SELECT customer_id
FROM store_customers

ORDER BY customer_id;
-- 1, 6
~~~

This style shines when each set needs complex predicates or is referenced multiple times. CTEs give names to **data selection rules**, though they do not force the DBMS to materialize each set in that order; the optimizer may inline them or execute a different plan.

### 9.3. Filtering the intersection in an outer query

~~~sql
WITH common_customers AS (
    SELECT customer_id FROM web_orders
    INTERSECT
    SELECT customer_id FROM store_orders
)
SELECT customer_id
FROM common_customers
WHERE customer_id < 6
ORDER BY customer_id;
-- 1, 3
~~~

The predicate `customer_id < 6` applies to the **intersection result**, not separately to web or store alone.

## 10. How does INTERSECT differ from UNION and EXCEPT?

The three set operators answer three distinct questions:

| Operator | Set meaning | Example question | Customer ID result on sample data |
| --- | --- | --- | --- |
| `UNION` | Present in **at least one** side | Who ever bought on web **or** in store? | 1, 2, 3, 4, 5, 6 |
| `INTERSECT` | Present in **both** sides | Who bought on web **and** in store? | 1, 3, 6 |
| `EXCEPT` | Present on the left but **not** on the right | Who bought on web but has not bought in store? | 2, 4 |

### UNION: union of two results

~~~sql
SELECT customer_id FROM web_orders
UNION
SELECT customer_id FROM store_orders
ORDER BY customer_id;
-- 1, 2, 3, 4, 5, 6
~~~

`UNION` deduplicates by default. If `UNION ALL` is used, transactions sharing a customer ID across both sides cause that ID to appear multiple times; that is a multiset result, not a set of unique customer IDs.

### INTERSECT: intersection

~~~sql
SELECT customer_id FROM web_orders
INTERSECT
SELECT customer_id FROM store_orders
ORDER BY customer_id;
-- 1, 3, 6
~~~

### EXCEPT: difference

~~~sql
SELECT customer_id FROM web_orders
EXCEPT
SELECT customer_id FROM store_orders
ORDER BY customer_id;
-- 2, 4
~~~

`EXCEPT` is **directional**: swapping the two sides changes the meaning.

~~~sql
SELECT customer_id FROM store_orders
EXCEPT
SELECT customer_id FROM web_orders
ORDER BY customer_id;
-- 5
~~~

By contrast, `INTERSECT` is commutative with respect to **element membership**: A intersect B equals B intersect A, assuming matching semantic columns and compatible types. However, **output column names** can still be influenced by the first `SELECT`, so swapping sides can still change column labels/metadata.

## 11. INTERSECT is not the same as INNER JOIN

### 11.1. INNER JOIN produces matched row pairs

If you `JOIN` on customer ID:

~~~sql
SELECT
    w.customer_id,
    w.web_order_id,
    s.store_order_id
FROM web_orders AS w
INNER JOIN store_orders AS s
    ON s.customer_id = w.customer_id
ORDER BY
    w.customer_id,
    w.web_order_id,
    s.store_order_id;
~~~

Result:

| customer_id | web_order_id | store_order_id |
| ---: | ---: | ---: |
| 1 | 101 | 201 |
| 1 | 101 | 202 |
| 1 | 102 | 201 |
| 1 | 102 | 202 |
| 3 | 104 | 203 |
| 6 | 106 | 205 |
| 6 | 106 | 206 |

There are **7 rows**:

- Customer `1` has two web transactions and two store transactions → **2 × 2 = 4 pairs**.
- Customer `3` has one transaction per channel → **1 pair**.
- Customer `6` has one web transaction and two store transactions → **2 pairs**.

`INNER JOIN` produces **every pair of rows satisfying the join condition**, whereas single-column `INTERSECT` on `customer_id` produces **one row per distinct shared ID**.

### 11.2. Emulating intersection with JOIN and DISTINCT

~~~sql
SELECT DISTINCT
    w.customer_id
FROM web_orders AS w
INNER JOIN store_orders AS s
    ON s.customer_id = w.customer_id
ORDER BY w.customer_id;
-- 1, 3, 6
~~~

Given the **non-`NULL`** customer keys in this example, this query returns the same set of IDs as `INTERSECT`. However, it requires `DISTINCT` to eliminate duplicates generated by `JOIN`.

Do not assume `JOIN` can always replace `INTERSECT` without changing semantics:

- `JOIN` can pull columns from **both source rows** (web transaction and store receipt).
- `INTERSECT` only returns **shared value rows** common to both `SELECT`s.
- `JOIN` with standard `=` **does not match two `NULL` values**, whereas `INTERSECT` treats them as indistinct when computing the intersection.
- `JOIN` can multiply rows per key when each side has multiple transactions.

If the question simply asks **“Which values are common to both sets?”**, `INTERSECT` usually expresses it more directly.

## 12. INTERSECT vs. IN and EXISTS

The same question of customers who bought in both channels can be written using `EXISTS`:

~~~sql
SELECT DISTINCT
    w.customer_id
FROM web_orders AS w
WHERE EXISTS (
    SELECT 1
    FROM store_orders AS s
    WHERE s.customer_id = w.customer_id
)
ORDER BY w.customer_id;
-- 1, 3, 6
~~~

Or using `IN`:

~~~sql
SELECT DISTINCT
    w.customer_id
FROM web_orders AS w
WHERE w.customer_id IN (
    SELECT s.customer_id
    FROM store_orders AS s
)
ORDER BY w.customer_id;
-- 1, 3, 6
~~~

On the sample data, all three approaches return the same distinct set:

1. `INTERSECT`.
2. `SELECT DISTINCT ... WHERE EXISTS`.
3. `SELECT DISTINCT ... WHERE ... IN (subquery)`.

### 12.1. Why do the latter two require DISTINCT?

`EXISTS` and `IN` are **filter predicates** on rows of `web_orders`. An has two rows on web, so when both satisfy the predicate, without `DISTINCT` ID `1` would appear twice.

`INTERSECT` removes duplicate rows from the intersection by default, so no extra `DISTINCT` is needed.

### 12.2. Why not always choose EXISTS?

`EXISTS` is appropriate when:

- The relationship between the two sources is **more complex than exact equality of the selected columns**.
- You need to express “at least one row on the other side satisfies a correlated condition”.
- You want to keep columns from one source in the output and filter by existence.
- The target DBMS does not support `INTERSECT`, or you need explicit control over `NULL` logic.

`INTERSECT` is appropriate when:

- Two queries naturally produce **the same row structure**.
- You want **rows appearing in both results**, without needing extra columns from matched records.
- Row-level deduplication fits the goal.
- You want a concise, readable set expression.

Regarding **performance**, there is no universal rule that `INTERSECT` is always faster than `EXISTS` or `JOIN`. Optimizers may choose semi-joins, sort/hash set operations, or other plans. Use `EXPLAIN` and representative data whenever performance matters.

### 12.3. NULL subtleties when rewriting

If both sets contain `NULL`, `INTERSECT` can keep one `NULL` row in the intersection. However:

~~~sql
WHERE s.customer_id = w.customer_id
~~~

does not evaluate `NULL = NULL` as `TRUE`, so the `EXISTS` version above does not match two `NULL` values.

If business logic **requires preserving `INTERSECT`'s set-equality semantics** in a rewrite, on supporting DBMSs you can write:

~~~sql
WHERE s.customer_id IS NOT DISTINCT FROM w.customer_id
~~~

or the condition:

~~~sql
WHERE s.customer_id = w.customer_id
   OR (
       s.customer_id IS NULL
       AND w.customer_id IS NULL
   )
~~~

and still keep `DISTINCT` in the outer query if distinct rows are required. Only use the null-safe form when treating two unknown IDs as a match is **semantically valid for the business**.

## 13. Combining INTERSECT with multiple set operations

A complex query may mix `UNION`, `INTERSECT`, and `EXCEPT`. The key concerns are **operator precedence** and the scope of `ORDER BY`.

Many SQL engines, including PostgreSQL, give `INTERSECT` **higher precedence** than `UNION` and `EXCEPT`. If you write:

~~~text
A UNION B INTERSECT C
~~~

it may be interpreted as:

~~~text
A UNION (B INTERSECT C)
~~~

rather than:

~~~text
(A UNION B) INTERSECT C
~~~

The notation above illustrates set semantics, **not directly runnable SQL**.

To avoid confusion and dialect differences, **group explicitly** using parentheses if your DBMS supports the syntax, or use CTEs:

~~~sql
WITH any_channel AS (
    SELECT customer_id
    FROM web_orders

    UNION

    SELECT customer_id
    FROM store_orders
)
SELECT customer_id
FROM any_channel

INTERSECT

SELECT customer_id
FROM customers
WHERE customer_id <= 3

ORDER BY customer_id;
-- 1, 2, 3
~~~

In this example:

- `any_channel` contains IDs `1, 2, 3, 4, 5, 6`.
- Customers with ID `<= 3` are `1, 2, 3`.
- The final intersection contains `1, 2, 3`.

If you wanted only customers who bought in **both channels** and have ID `<= 3`, it must be written differently:

~~~sql
WITH both_channels AS (
    SELECT customer_id FROM web_orders
    INTERSECT
    SELECT customer_id FROM store_orders
)
SELECT customer_id
FROM both_channels
WHERE customer_id <= 3
ORDER BY customer_id;
-- 1, 3
~~~

Changing operator grouping changes the result. CTEs help document what each **intermediate set** represents, especially when queries grow long or involve multiple filters.

### Where does ORDER BY go?

An `INTERSECT` produces an **unordered result by default**. To sort the entire intersection:

~~~sql
SELECT customer_id
FROM web_orders

INTERSECT

SELECT customer_id
FROM store_orders

ORDER BY customer_id DESC;
-- 6, 3, 1
~~~

A trailing `ORDER BY` applies to the **set operation result**. Do not place `ORDER BY` inside an individual `SELECT` expecting the intersection to preserve one side's ordering. Syntax rules and restrictions for `ORDER BY` and `LIMIT`/`FETCH` inside set-operation operands also vary across DBMSs.

If you need to **limit the rows of each set before intersecting**, wrap each operand clearly in a subquery/CTE with appropriate predicates and ordering. If you only need to **limit rows after intersecting**, place the limit at the very end after `ORDER BY`.

## 14. Can INTERSECT apply to data within the same table?

Yes. Both sides of `INTERSECT` do not have to read different tables.

For example, since `web_orders` contains `product_id`, we can ask:

> Which customers bought both **Notebook (10)** and **Ballpoint pen (20)** on the website?

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 10

INTERSECT

SELECT customer_id
FROM web_orders
WHERE product_id = 20

ORDER BY customer_id;
~~~

Web has product 10 for customers `1, 2, 6`; product 20 for customers `1, 3`. The intersection is:

| customer_id |
| ---: |
| 1 |

Only An bought both products on the website in the sample dataset.

A semantically equivalent approach is grouping by customer and checking that both products are present:

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id IN (10, 20)
GROUP BY customer_id
HAVING COUNT(DISTINCT product_id) = 2
ORDER BY customer_id;
-- 1
~~~

The `GROUP BY` approach fits well when checking **multiple item conditions on the same table** or counting how many required types match. However, you must use `DISTINCT` inside `COUNT` if a customer can buy the same product multiple times; two Notebook purchases do not equal buying both a Notebook and a Ballpoint pen.

`INTERSECT` directly expresses the intersection of two sets, whereas `GROUP BY ... HAVING` expresses a condition on group/category counts. Choose between them based on clarity and performance.

## 15. Result cardinality and set intersection formula

### 15.1. Default result row count

Let `A` be the **set of distinct rows** produced by the left query, and `B` be the set of distinct rows produced by the right query.

Under default `INTERSECT`:

\[
|A \cap B| \leq \min(|A|, |B|)
\]

This means the **number of distinct rows** in the intersection cannot exceed the distinct row count of either side.

In our sample data:

~~~text
A = {1, 2, 3, 4, 6},  |A| = 5
B = {1, 3, 5, 6},     |B| = 4

A ∩ B = {1, 3, 6},    |A ∩ B| = 3
~~~

Clearly distinguish the **transaction record count** of a source table from the **count of distinct customer values**. Both tables have six transaction rows, yet that does not mean each distinct customer set has six elements.

### 15.2. The intersection can be empty

If we look for customers who bought product 20 on web and product 40 in store:

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 20

INTERSECT

SELECT customer_id
FROM store_orders
WHERE product_id = 40;
~~~

Web has customers `1, 3`; store for product 40 only has customer `6`. No ID is shared, so the query is **valid and returns 0 rows**.

An empty result **is not an SQL error**. It means that, given the conditions and current data, no row belongs to both sets.

### 15.3. Changing the number of columns changes distinct element counts

With one column `customer_id`, An contributes only **one value `1`** after deduplication.

With two columns `(customer_id, product_id)`, An produces distinct rows `(1,10)` and `(1,20)` on web. When intersected with store, only `(1,10)` remains.

Thus **adding a column to `SELECT` does not just widen the output** — it changes the very **unit being compared and deduplicated**.

## 16. Performance: what happens at large data volumes?

For tables with millions of transactions, `INTERSECT` must identify rows appearing in both results and, by default, remove duplicates. The DBMS can execute this by:

- Sorting data and comparing value groups.
- Hashing rows to locate shared values.
- Other plan transformations depending on the optimizer, data types, and row counts.

Never assume `INTERSECT` is always faster than every alternative. Queries with selective filters and suitable indexes can be fast; queries generating two huge intermediate sets with wide columns or high duplication can consume significant memory/CPU.

### 16.1. Select only the columns needed for the intersection

If you only need shared customer IDs:

~~~sql
SELECT customer_id FROM web_orders
INTERSECT
SELECT customer_id FROM store_orders;
~~~

Do not drag in `web_order_id`, `store_order_id`, `product_id`, or large columns that do not belong to the **intersection definition**. Extra columns can corrupt semantics and increase comparison/deduplication cost.

### 16.2. Filter as selectively as appropriate

Suppose you only care about product 10; place the predicate in each source:

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 10

INTERSECT

SELECT customer_id
FROM store_orders
WHERE product_id = 10;
~~~

When only a fraction of transactions involve product 10, filtering reduces the volume entering the set operation. Optimizers may push predicates down or apply other rewrites, but **writing accurate business filters** remains step one.

### 16.3. Indexes supporting source queries

If you frequently filter by product and read customer IDs, you might consider:

~~~sql
CREATE INDEX idx_web_orders_product_customer
    ON web_orders (product_id, customer_id);

CREATE INDEX idx_store_orders_product_customer
    ON store_orders (product_id, customer_id);
~~~

The `(product_id, customer_id)` order suits queries with `WHERE product_id = ...` reading `customer_id`. If queries mainly intersect **all customers without product filters**, an index leading with `customer_id` may be a different option depending on volume and plans.

**Indexes do not make `INTERSECT` free.** The DBMS still has to compute the intersection and deduplicate. Adding indexes also adds write overhead and storage cost; do not blindly create indexes based solely on example syntax.

### 16.4. Inspecting execution plans

In PostgreSQL:

~~~sql
EXPLAIN
SELECT customer_id FROM web_orders
INTERSECT
SELECT customer_id FROM store_orders;
~~~

You can use `EXPLAIN (ANALYZE, BUFFERS)` to measure actual execution. For `SELECT`, this runs a read query; be cautious of side effects on write statements. Our sample dataset is tiny, so the DBMS will likely choose sequential scans; do not extrapolate that plan to large tables.

When tuning, verify **semantic correctness first**, then benchmark `INTERSECT`, `EXISTS`/`JOIN`, and candidate indexes. The fastest query that drops `NULL` semantics or turns output into transaction pairs when distinct keys were required is **incorrect**.

## 17. Portability across DBMSs

`INTERSECT` is a well-known SQL set operator, but **support and syntax details can vary by product and version**.

| DBMS | Basic `INTERSECT` | Notes |
| --- | --- | --- |
| PostgreSQL | Yes | Supports `INTERSECT` and `INTERSECT ALL`; has precedence/parenthesis rules for set operations |
| SQL Server | Yes | `ORDER BY` integration, column types, and execution plans follow T-SQL; check data type restrictions |
| Oracle | Yes | Set syntax and data type formatting follow Oracle; `ALL` variant support depends on version |
| SQLite | Yes | Supports basic `INTERSECT`, though compound SELECT restrictions and rules have quirks |
| MySQL / MariaDB | Version-dependent | Do not assume `UNION` support means your running version also supports `INTERSECT` and `ALL` |

Things to verify when porting queries:

1. **Does the product and version support `INTERSECT`?**
2. **Is `INTERSECT ALL` supported?** If not, use default `INTERSECT` or design an alternative multiplicity calculation.
3. **What are the positional type compatibility rules?**
4. **How does collation** affect string comparisons? Two names differing in case or accents may be considered equal depending on collation and DBMS.
5. **How are `NULL`s handled?** Set operations follow set equivalence, whereas `JOIN`/`IN` rewrites require explicit handling.
6. **What is the syntax for `ORDER BY`, `LIMIT`/`FETCH`/`TOP`,** and parentheses around operand queries?
7. Are hash/sort plans and performance acceptable on production data?

If you need a fallback for intersecting customer IDs when a DBMS lacks `INTERSECT`, you can write:

~~~sql
SELECT DISTINCT w.customer_id
FROM web_orders AS w
WHERE EXISTS (
    SELECT 1
    FROM store_orders AS s
    WHERE s.customer_id = w.customer_id
)
ORDER BY w.customer_id;
~~~

With the two `customer_id NOT NULL` columns in our example, this returns the exact `1, 3, 6`. If used on nullable columns or multi-column intersections, adjust the predicate to match intersection semantics rather than copying this template verbatim and assuming complete equivalence.

## 18. Common mistakes and misconceptions

| Mistake or misconception | Problem | How to fix |
| --- | --- | --- |
| “`INTERSECT` pairs individual transactions like `JOIN`.” | It extracts **shared value rows**, not source pairs | Use `JOIN` when details from matched transaction pairs are needed |
| “An has two orders on each side, so `INTERSECT` returns two An rows.” | Deduplicates by default | Use `INTERSECT ALL` only when multiplicity is desired and supported |
| Selecting one column on the left, two on the right | Mismatched column count | Select the same number of columns |
| Swapping `customer_id` and `product_id` on the right | May run but compares wrong positional meanings | Keep identical order and compatible types |
| Including transaction ID in a customer–product intersection | Compares an extra column outside the intersection criteria | Select only columns that define the intersection |
| Thinking `NULL INTERSECT NULL` returns empty because `NULL = NULL` isn't `TRUE` | Confusing comparison logic with set equality | Remember `NULL`s are treated as indistinct in set operations |
| Rewriting with `JOIN` and forgetting `DISTINCT` | Multiplies rows by matching pairs | Use `INTERSECT` or `DISTINCT` matching desired grain |
| Using `IN (SELECT ...)` and assuming equivalence when `NULL`s exist | `IN` uses three-valued logic | Verify `NULL` behavior and business rules |
| Putting `ORDER BY` inside each operand to sort the intersection | Does not guarantee final output order | Place `ORDER BY` on the outermost query |
| Mixing `UNION`/`INTERSECT`/`EXCEPT` without explicit grouping | Risk of misreading operator precedence | Use CTEs or explicit parentheses |
| Mechanically adding `DISTINCT` to both sources | Can add redundant work without changing default output | Only use when clearly needed |
| Treating an empty result set as an SQL error | Intersection of two sets can validly be empty | Handle 0-row results gracefully in the application |
| Comparing string IDs across sources with differing collations | Can yield unexpected intersections | Standardize types/collations and data rules |
| Assuming `INTERSECT ALL` works in every SQL dialect | Support varies | Verify DBMS/version before using |
| Optimizing with `JOIN` without checking statistical meaning | Easily introduces fanout | Verify grain first, then benchmark plans |

## 19. Practice exercises

Use the sample data from Section 2 without modifying the tables during the exercises. Each exercise includes a reference answer; predict the result before checking.

### Exercise 1 — Customer ID intersection across two channels

Write an SQL query finding customer IDs who purchased on **both the website and in store**, sorted ascending.

**Answer:**

~~~sql
SELECT customer_id FROM web_orders
INTERSECT
SELECT customer_id FROM store_orders
ORDER BY customer_id;
~~~

Result: **1, 3, 6**. Duplicate customer IDs within each channel do not increase the default `INTERSECT` row count.

### Exercise 2 — Customer and product intersection

Write an SQL query finding **customer–product pairs** present in both channels.

**Answer:**

~~~sql
SELECT customer_id, product_id FROM web_orders
INTERSECT
SELECT customer_id, product_id FROM store_orders
ORDER BY customer_id, product_id;
~~~

Result: **(1, 10)** and **(6, 10)**. Customer Chi (ID 3) appears in both channels but bought **two different products**, so Chi does not appear in the pair intersection.

### Exercise 3 — Counting rows of INTERSECT ALL

Without changing data, if your DBMS supports `INTERSECT ALL`, how many rows does the single-column `customer_id` intersection return?

**Answer:** **4 rows**, consisting of `1, 1, 3, 6` when sorted ascending. For ID 1, the count is `min(2, 2) = 2`; for ID 6, it is `min(1, 2) = 1`.

### Exercise 4 — Different filters on each side

Find customers who bought **Ballpoint pen (20) on web** and **Keyboard (30) in store**.

**Answer:**

~~~sql
SELECT customer_id
FROM web_orders
WHERE product_id = 20
INTERSECT
SELECT customer_id
FROM store_orders
WHERE product_id = 30
ORDER BY customer_id;
~~~

Result: **3 — Chi**.

### Exercise 5 — Empty intersection

Predict the result of:

~~~sql
SELECT customer_id FROM web_orders WHERE product_id = 20
INTERSECT
SELECT customer_id FROM store_orders WHERE product_id = 40;
~~~

**Answer:** **0 rows**, because web customers buying Ballpoint pen are `1` and `3`, while store sales of Mouse (ID 40) only involve customer `6`. The two sets have no common elements.

### Exercise 6 — Finding customers who bought both products in the same channel

Find customers who bought both **Notebook (10)** and **Ballpoint pen (20)** on the website using `INTERSECT` between two queries on the same table.

**Answer:**

~~~sql
SELECT customer_id FROM web_orders WHERE product_id = 10
INTERSECT
SELECT customer_id FROM web_orders WHERE product_id = 20
ORDER BY customer_id;
~~~

Result: **1 — An**.

### Exercise 7 — Comparing against INNER JOIN

Why does:

~~~sql
SELECT w.customer_id, w.web_order_id, s.store_order_id
FROM web_orders AS w
JOIN store_orders AS s
    ON s.customer_id = w.customer_id;
~~~

return **7 rows**, while:

~~~sql
SELECT customer_id FROM web_orders
INTERSECT
SELECT customer_id FROM store_orders;
~~~

returns **3 rows**?

**Answer:** `JOIN` generates **every pair of transactions sharing a customer ID**, giving An `2 × 2 = 4` pairs and Lan `1 × 2 = 2` pairs. Single-column `INTERSECT` keeps only **distinct shared customer IDs**: `1`, `3`, `6`.

### Exercise 8 — Intersection and NULL

Predict the row count of:

~~~sql
SELECT CAST(NULL AS INTEGER) AS code
INTERSECT
SELECT CAST(NULL AS INTEGER) AS code;
~~~

Then explain why this does not contradict `NULL = NULL` not returning `TRUE`.

**Answer:** one `NULL` row. Set operations apply a rule treating **corresponding `NULL` cells as indistinct** when identifying common rows. Standard `=` belongs to three-valued logic and behaves differently.

### Exercise 9 — Enriching with customer names after intersection

Write a query returning IDs and names of customers who bought in both channels, without putting customer names inside the two `INTERSECT` branches.

**Answer:**

~~~sql
WITH common_customers AS (
    SELECT customer_id FROM web_orders
    INTERSECT
    SELECT customer_id FROM store_orders
)
SELECT c.customer_id, c.customer_name
FROM customers AS c
JOIN common_customers AS x
    ON x.customer_id = c.customer_id
ORDER BY c.customer_id;
~~~

Result: **(1, An)**, **(3, Chi)**, **(6, Lan)**.

### Exercise 10 — Distinguishing UNION, INTERSECT, and EXCEPT

Predict the results of the three queries:

~~~sql
-- A
SELECT customer_id FROM web_orders
UNION
SELECT customer_id FROM store_orders;

-- B
SELECT customer_id FROM web_orders
INTERSECT
SELECT customer_id FROM store_orders;

-- C
SELECT customer_id FROM web_orders
EXCEPT
SELECT customer_id FROM store_orders;
~~~

**Answer:** A yields **1, 2, 3, 4, 5, 6**; B yields **1, 3, 6**; C yields **2, 4**. Without `ORDER BY`, **display ordering is not guaranteed**.

### Exercise 11 — Spotting column-order bugs

Both sides of the following query have the same column count and both are numeric:

~~~sql
SELECT customer_id, product_id FROM web_orders
INTERSECT
SELECT product_id, customer_id FROM store_orders;
~~~

Why should this not be used to find shared customer–product pairs?

**Answer:** set operations match **positionally**, so `customer_id` on the left is compared against `product_id` on the right. The right-hand order must be fixed to `customer_id, product_id`.

### Exercise 12 — Designing an alternative query

If your current DBMS does not support `INTERSECT`, write a query returning the exact shared customers **on the sample data** using `EXISTS`.

**Answer:**

~~~sql
SELECT DISTINCT w.customer_id
FROM web_orders AS w
WHERE EXISTS (
    SELECT 1
    FROM store_orders AS s
    WHERE s.customer_id = w.customer_id
)
ORDER BY w.customer_id;
~~~

Result: **1, 3, 6**. `DISTINCT` is necessary because a customer can have multiple `web_orders`. If the participating column allows `NULL` and intersection's `NULL`-matching semantics must be preserved, use a `NULL`-aware equivalence condition supported by your DBMS.

## 20. Summary

**`INTERSECT` finds rows present in both `SELECT` results**. In its default form, it returns **each distinct row once**, even when sources contain duplicate rows. With multiple columns, intersection compares the **entire tuple of values in exact column order**, not just a single key.

When using it, verify five points:

1. **What is the shared entity?** Customer, product, or customer–product pair?
2. **Do both sides have the same column count, order, and compatible types?**
3. **Do you need to preserve multiplicity?** If so, verify whether `INTERSECT ALL` is supported by your DBMS and fits the semantics.
4. **Are `NULL`s involved?** Set operation row matching differs from standard `=` and from naive `IN`/`JOIN` rewrites.
5. **Does the result need sorting or downstream enrichment?** Place `ORDER BY` at the final output; use CTEs or subqueries to attach attributes from other tables.

For the question **“Which values appear in both datasets?”**, `INTERSECT` is usually the cleanest and most semantically direct expression. If you need **pairs of related rows**, use `JOIN`; if you just need to test **whether a matching row exists**, `EXISTS` may fit better. Choose the operator based on **output granularity and semantics** first, then evaluate tuning options on real data.
