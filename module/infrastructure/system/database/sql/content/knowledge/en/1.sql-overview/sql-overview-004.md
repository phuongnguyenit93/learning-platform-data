# Set-Based Thinking and Describing Results with SQL

SQL (Structured Query Language) is a language used to **describe a result set to retrieve or modify in a relational database**. When starting out in programming, we are often used to thinking procedurally: take one row, check a condition, accumulate a total, then move to the next row. With SQL, a more effective starting point is asking: **Which rows belong in the result? Which columns does the result need? By what rules are rows combined and aggregated?**

This lesson builds set-based thinking using an end-to-end retail scenario. The focus is on turning business questions into clear SQL expressions, properly controlling the meaning of each result row, and avoiding common mistakes when working with sets of rows.

## 1. From Row-by-Row Processing to Describing Results

Suppose a store wants to know the **total amount of paid orders per customer**.

With sequential thinking, we might picture it like this:

```text
Initialize total amount for each customer = 0
Loop over each order:
    If the order is paid:
        Add the order amount to the corresponding customer's total
Return the list of customers and their totals
```

The algorithm above describes *how to execute*: loop order, accumulator variables, and step-by-step updates. SQL lets us describe the *desired result*:

```sql
SELECT
    customer_id,
    SUM(total_amount) AS total_paid
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

A faithful reading of its meaning is: "Among orders with status `PAID`, group the orders sharing the same `customer_id`, then return the customer ID and the sum of `total_amount` for each group." The database decides how to access, filter, and group the data to fulfill that request.

This is the **declarative** nature of SQL: the query author specifies the conditions and output shape, while the database management system builds the execution plan. This does not mean we can ignore performance; it means we should first establish the right *result semantics* before optimizing how to retrieve it.

## 2. Sample Data: One Scenario for Many Questions

Consider two tables in a retail system:

**`customers` — list of customers**

| customer_id | full_name | city |
|---:|---|---|
| 1 | An | Hà Nội |
| 2 | Bình | TP.HCM |
| 3 | Chi | Hà Nội |
| 4 | Dũng | Đà Nẵng |
| 5 | Hạnh | TP.HCM |

**`orders` — list of orders**

| order_id | customer_id | ordered_at | status | total_amount (VND) |
|---:|---:|---|---|---:|
| 101 | 1 | 2026-05-01 | PAID | 500000 |
| 102 | 1 | 2026-05-03 | CANCELLED | 80000 |
| 103 | 2 | 2026-05-05 | PAID | 200000 |
| 104 | 3 | 2026-05-07 | PAID | 120000 |
| 105 | 3 | 2026-06-01 | PAID | 300000 |
| 106 | 4 | 2026-06-02 | PENDING | 100000 |
| 107 | 2 | 2026-06-10 | PAID | 150000 |

Here:

- One row in `customers` represents **one customer**; `customer_id` is the primary key distinguishing customers.
- One row in `orders` represents **one order**; `order_id` is the primary key, and `customer_id` links the order to the corresponding customer.
- A customer can have many orders or none at all. `CANCELLED` and `PENDING` orders are not considered paid.
- `total_amount` is the total value of one order, not a customer's cumulative spending.

Most importantly, know the **grain** of the data: "what entity does a single row talk about?" If a query returns one row per order rather than one row per customer, counts and sums carry completely different meanings.

> The examples use standard SQL syntax, with `DATE 'YYYY-MM-DD'` date literals matching ANSI SQL and PostgreSQL. Some management systems have different date literal syntax or row-limiting clauses; the result-set concepts remain unchanged.

## 3. Relations, Sets, and SQL's "Bag" Reality

In the relational model, a table can be viewed as a **relation** consisting of tuples. Relational operations do not need to rely on the physical order of rows. We often say "set of rows", but we must distinguish accurately:

1. **A mathematical set** has no duplicate elements.
2. **Ordinary SQL results can contain duplicate rows**, commonly called a *multiset* or *bag*. `SELECT` does not remove duplicates automatically by default.
3. **Result rows have no guaranteed order** without `ORDER BY`, even if the current tool happens to display them in a predictable order.

Example:

```sql
SELECT city
FROM customers;
```

The query returns 5 rows, because there are 5 customers. The value `Hà Nội` appears twice and `TP.HCM` also appears twice. If the requirement is **distinct cities that currently have customers**, we specify it explicitly:

```sql
SELECT DISTINCT city
FROM customers;
```

Now the result has 3 values: `Hà Nội`, `TP.HCM`, `Đà Nẵng` (in no specified order). `DISTINCT` applies to the **entire combination of columns in `SELECT`**, not just one arbitrary column.

If an ordering is required, it must be explicitly specified:

```sql
SELECT customer_id, full_name
FROM customers
ORDER BY customer_id ASC;
```

Do not infer a default order from the primary key, insertion order, or the result of a previous run.

## 4. Translating Natural Questions into SQL Structure

Before writing a query, you can frame the output using six questions:

| Question | Decision to Make | Common SQL Clauses |
|---|---|---|
| What does each result row represent? | One customer, one order, or one group? | `FROM`, `JOIN`, `GROUP BY` |
| Which sources provide the data? | Which tables, linked by which keys? | `FROM`, `JOIN ... ON` |
| Which rows qualify? | Status, date range, location? | `WHERE` |
| What information should be displayed? | Raw columns or calculated expressions? | `SELECT`, `AS` |
| Are group aggregation/filtering needed? | Counts, sums, averages, thresholds? | `GROUP BY`, `HAVING` |
| Does the result need deduplication and sorting? | Deduplicate, rank, limit? | `DISTINCT`, `ORDER BY`, `FETCH`/`LIMIT` |

Example question: "List the order ID and amount of **paid orders worth at least 200,000 VND**, from oldest to newest."

- Grain: **one row per order**.
- Source: `orders`, no need for the customers table.
- Conditions: `status = 'PAID'` and `total_amount >= 200000`.
- Output: order ID, amount.
- Ordering: order date ascending; add `order_id` as a tie-breaker if multiple orders share the same date.

```sql
SELECT order_id, total_amount
FROM orders
WHERE status = 'PAID'
  AND total_amount >= 200000
ORDER BY ordered_at ASC, order_id ASC;
```

| order_id | total_amount |
|---:|---:|
| 101 | 500000 |
| 103 | 200000 |
| 105 | 300000 |

Request only the output columns you need; columns used for filtering and sorting **do not have to appear in `SELECT`** in ordinary queries. When a query uses `DISTINCT` or grouping, some management systems impose additional constraints on `ORDER BY` expressions.

## 5. Core Set Operations

### 5.1. Filtering Rows with `WHERE`: Keeping Rows That Match Conditions

```sql
SELECT order_id, customer_id, total_amount
FROM orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-06-01'
  AND ordered_at < DATE '2026-07-01';
```

This is the set of paid orders in June 2026: orders **105** and **107**. Every row is evaluated against the same condition; we do not write a manual loop.

The half-open date range pattern `>= start_date AND < next_start_date` is especially useful if the column stores both date and time (*timestamp*), because you do not have to guess the exact last instant of the day.

### 5.2. Selecting Columns and Expressions with `SELECT`

```sql
SELECT
    order_id,
    total_amount,
    total_amount * 0.10 AS illustrative_tax
FROM orders
WHERE status = 'PAID';
```

`SELECT` defines the output shape; calculated expressions do not alter the underlying data. `illustrative_tax` is merely an illustrative 10% calculation and does not represent real tax rules. Use `AS` to give expressions meaningful names for human readers or consuming programs.

### 5.3. Combining Related Row Sets with `JOIN`

"List customer names and each of their paid orders" requires information from two tables:

```sql
SELECT
    c.full_name,
    o.order_id,
    o.total_amount
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

The result has **5 paid-order rows**, not 3 customer rows, because a customer can have multiple orders. `JOIN` combines rows that satisfy the relationship condition; it can **increase the row count** of a table when one row matches multiple rows on the other side.

| full_name | order_id | total_amount |
|---|---:|---:|
| An | 101 | 500000 |
| Bình | 103 | 200000 |
| Bình | 107 | 150000 |
| Chi | 104 | 120000 |
| Chi | 105 | 300000 |

If the question changes to "customers who have placed a paid order", the desired result becomes **one row per customer**. In that case, `EXISTS` shown later usually expresses the intent better than `JOIN` followed by fixing duplicated rows with `DISTINCT`.

### 5.4. Grouping and Aggregating with `GROUP BY`

"How many orders has each customer paid for, and what is the total amount?"

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS total_paid
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY customer_id;
```

| customer_id | paid_order_count | total_paid |
|---:|---:|---:|
| 1 | 1 | 500000 |
| 2 | 2 | 350000 |
| 3 | 2 | 420000 |

`WHERE` removes unpaid orders **before grouping**. `GROUP BY customer_id` creates one group for each remaining customer ID. `COUNT(*)` counts rows in each group, while `SUM(total_amount)` sums values within that group.

Customers 4 and 5 do not appear because the filtered orders table contains no rows belonging to them. That is the right result for **"customers with paid orders"**, but it would be incomplete for **"all customers, including those who have not paid yet"**.

### 5.5. Filtering Groups with `HAVING`

"Only retrieve customers with at least two paid orders":

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY customer_id;
```

The result is customers **2 (Bình)** and **3 (Chi)**, each with 2 paid orders. `WHERE` applies conditions to **individual rows before grouping**; `HAVING` applies conditions to **each group after aggregation**.

For instance, you cannot replace `HAVING COUNT(*) >= 2` with `WHERE COUNT(*) >= 2`, because during row filtering, groups have not yet been formed according to the logical semantics of the query.

## 6. Choosing the Right Grain When Combining `JOIN` and Aggregation

Problem: "List **all customers**, including those without any paid orders, along with their paid order count and total amount paid."

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.total_amount), 0) AS total_paid
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| customer_id | full_name | paid_order_count | total_paid |
|---:|---|---:|---:|
| 1 | An | 1 | 500000 |
| 2 | Bình | 2 | 350000 |
| 3 | Chi | 2 | 420000 |
| 4 | Dũng | 0 | 0 |
| 5 | Hạnh | 0 | 0 |

How to read it:

1. **Start from all rows of `customers`**: that is the set of entities that must be preserved.
2. `LEFT JOIN` matches only orders with the same customer **and** status `PAID`.
3. If a customer has no matching orders, SQL still keeps the customer row; columns from `orders` receive `NULL`.
4. `COUNT(o.order_id)` counts only non-`NULL` order IDs, so it returns `0` for customers with no matching orders.
5. `SUM` over a group with no matching order values returns `NULL`; `COALESCE(..., 0)` converts it to `0` to represent the total paid.

**Condition placement in a `LEFT JOIN` changes the meaning of the question.** Compare the correct query above with the following query:

```sql
SELECT c.customer_id, COUNT(o.order_id)
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id;
```

Placing `o.status = 'PAID'` in `WHERE` causes customer rows without paid orders to be filtered out, because comparisons against `NULL` fail the `WHERE` condition. Thus this query only keeps customers 1, 2, and 3.

Another trap is using `COUNT(*)` with a `LEFT JOIN`: even with no matching orders, the customer row still exists so `COUNT(*)` can equal **1** instead of **0**. Count a non-`NULL` column from the joined side, such as the primary key `o.order_id`, when you need to count actual matched rows.

### When a Join Can Double-Count Money

If an `order_items` table is added later (each order has multiple product lines), joining `orders` with `order_items` produces **one row per product line**, no longer one row per order. Then:

```sql
-- Wrong if the goal is total order revenue: each order can be multiplied.
SELECT SUM(o.total_amount)
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id;
```

If an order has 3 product lines, that order's `o.total_amount` appears 3 times after the join. To avoid errors, first identify the grain to compute at: **compute from the orders table when summing order totals**, or **aggregate product line data down to one row per order before joining**. Applying `DISTINCT` indiscriminately does not fix all duplicate additions, especially when different orders happen to have the same amount.

## 7. Expressing "Has" and "Does Not Have" with `EXISTS` and `NOT EXISTS`

In many questions, we care about the **existence of matching rows**, without needing to retrieve all of those rows.

### 7.1. Customers with at Least One Paid Order

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result: **An, Bình, Chi** — exactly one row per person. `EXISTS` asks whether the subquery returns **at least one row**. `SELECT 1` is a readable convention because the selected value does not affect the existence check. The condition `o.customer_id = c.customer_id` correlates the subquery with the customer currently being evaluated (*correlated subquery*).

Writing this with `JOIN` can also work if row counts are controlled via `DISTINCT`, but `EXISTS` directly expresses the meaning "there exists at least one".

### 7.2. Customers Without a Paid Order

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

The result is **Dũng** (only has a `PENDING` order) and **Hạnh** (has no orders). These are two different situations in the data, yet both satisfy the same question "no `PAID` order exists".

Distinguish this from "customers who have **never placed an order**": that second question must check `NOT EXISTS` across **all orders**, without the `status = 'PAID'` condition; then only **Hạnh** remains.

### 7.3. When to Use `IN`?

```sql
SELECT customer_id, full_name
FROM customers
WHERE customer_id IN (
    SELECT customer_id
    FROM orders
    WHERE status = 'PAID'
);
```

`IN` expresses "this value belongs to that set of values"; in this example the result is also An, Bình, Chi. `EXISTS` expresses "a row exists satisfying the relation". Both are useful; choose the construct that states intent clearly and inspect the execution plan when optimization is needed.

Be especially careful with `NOT IN` if the subquery can possibly return `NULL`: due to three-valued logic, the result can be unexpected. `NOT EXISTS` is usually a clearer, safer way to express "no related row exists". In the sample data, `orders.customer_id` is designed as non-`NULL`, yet the habit of recognizing this risk remains crucial in real systems.

## 8. Combining Result Sets: `UNION`, `UNION ALL`, `INTERSECT`, `EXCEPT`

Sometimes a question is formed from **two result sets sharing the same column structure**. Set operators let you combine them.

Suppose we want customer IDs who had a `PAID` order in **May or June 2026**:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-05-01'
  AND ordered_at < DATE '2026-06-01'

UNION

SELECT customer_id
FROM orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-06-01'
  AND ordered_at < DATE '2026-07-01';
```

`UNION` removes **result rows duplicated across all columns**, so the returned set of IDs is `{1, 2, 3}`. `UNION ALL` preserves all duplicates: in the sample data, ID `1` appears once, `2` twice, and `3` twice. To express the simple requirement "orders in either of two consecutive months", a single `WHERE` with a date range from May 1 to before July 1 can also be more concise.

Two other operators commonly found in standard SQL are:

| Operator | Default Meaning (without `ALL`) | Example Expression |
|---|---|---|
| `UNION` | In at least one of the two results | Customers with a paid order in May **or** June |
| `INTERSECT` | In both results | Customers with paid orders **in both months** (Bình, Chi) |
| `EXCEPT` | In the first result but not the second | Customers with a paid order in May **but not** in June (An) |
| `UNION ALL` | Concatenates rows and keeps duplicates | Preserves every occurrence of customer IDs |

Branches of a set operator must have matching column counts and compatible data types. The overall result only has a deterministic order when `ORDER BY` is placed outside the combined expression. Different management systems or versions vary in their support for set operators.

## 9. `NULL`: Missing Value Does Not Mean Zero or Empty String

`NULL` represents a value that is **absent or unknown** in the data context. In SQL, comparison conditions can evaluate to three outcomes: `TRUE`, `FALSE`, or `UNKNOWN`.

```sql
-- Incorrect: comparing with NULL never returns TRUE.
WHERE some_column = NULL

-- Correct: check for missing values with IS NULL.
WHERE some_column IS NULL
```

`WHERE` keeps only rows where the condition evaluates to `TRUE`. Rows evaluating to `FALSE` **or** `UNKNOWN` are both excluded. That is why a condition placed on a `NULL`-able right-side column of a `LEFT JOIN` can eliminate customer rows meant to be preserved.

When aggregating:

- `COUNT(*)` counts rows, including rows with `NULL` columns.
- `COUNT(column_name)` counts rows where `column_name` is **not** `NULL`.
- `SUM(column_name)` and `AVG(column_name)` ignore `NULL` values; if there are no non-`NULL` values to sum, `SUM` returns `NULL`.
- `COALESCE(value, fallback)` takes the first non-`NULL` value; replace with `0` only when the business logic genuinely intends that meaning.

For example: "no amount recorded" can mean **the amount is not yet known**, not "a 0 VND order". Automatically turning every `NULL` into `0` can distort the data's meaning.

## 10. Logical Order for Reading and Checking Queries

SQL is typically **written** starting with `SELECT`, but to understand the result accurately, read it along its approximate logical flow:

```text
FROM / JOIN ... ON   → identify sources and combine rows
WHERE              → filter individual rows
GROUP BY           → group rows into buckets
HAVING             → filter groups
SELECT             → produce output columns/expressions
DISTINCT           → remove duplicate result rows
ORDER BY           → sort the result
FETCH / LIMIT      → take the requested number of rows
```

This is a **mental model of semantics**, not the physical order the database is forced to execute. The query optimizer can reorder operations, use indexes, and pick join or aggregation algorithms while preserving equivalent results.

From this model, several rules become clear:

- Aggregations like `COUNT(*)` belong in `SELECT`/`HAVING`, not row-level filters in `WHERE`.
- If you want to filter orders by status and then count, put the status in `WHERE`; if you want to filter customers by order count, put the count condition in `HAVING`.
- Do not rely on an `ORDER BY` inside a subquery to guarantee the ordering of the outer result; apply sorting at the outer layer actually being returned.
- `ORDER BY total_paid DESC, customer_id ASC` explicitly defines tie-breaking when two customers have the same total amount.

## 11. From a Business Question to a Complete Query

**Prompt:** "Find the top three customers with the highest total value of paid orders, showing their name, number of paid orders, and total amount. In case of ties in total amount, prefer the smaller customer ID."

### Step 1: Lock Down What a Single Result Row Represents

Each row must be **one customer**, not one order. Customers with multiple `PAID` orders need to be grouped before ranking.

### Step 2: Identify Source Sets and Sets to Preserve

Sources include `customers` (name) and `orders` (status, amount). Only count `PAID` orders, yet retain customers with no orders since the prompt asks for "three customers" across the full customer list. In the sample data, they have a total of 0 and do not make the top 3.

### Step 3: Split the Computation into Two Semantic Layers

A CTE (`WITH`) lets us name the intermediate result set "revenue by customer", then take the top 3 from that set:

```sql
WITH customer_paid AS (
    SELECT
        c.customer_id,
        c.full_name,
        COUNT(o.order_id) AS paid_order_count,
        COALESCE(SUM(o.total_amount), 0) AS total_paid
    FROM customers AS c
    LEFT JOIN orders AS o
        ON o.customer_id = c.customer_id
       AND o.status = 'PAID'
    GROUP BY c.customer_id, c.full_name
)
SELECT
    customer_id,
    full_name,
    paid_order_count,
    total_paid
FROM customer_paid
ORDER BY total_paid DESC, customer_id ASC
FETCH FIRST 3 ROWS ONLY;
```

| customer_id | full_name | paid_order_count | total_paid |
|---:|---|---:|---:|
| 1 | An | 1 | 500000 |
| 3 | Chi | 2 | 420000 |
| 2 | Bình | 2 | 350000 |

`FETCH FIRST 3 ROWS ONLY` is standard SQL syntax supported by many DBMSs; PostgreSQL also supports `LIMIT 3`. If the requirement is "retrieve **all** customers tied for third place", we must redefine the top-N rule and use an appropriate ranking method, such as the `RANK()` window function covered in an advanced lesson; a fixed 3-row limit does not have tie-aware semantics.

### Step 4: Read the Query Back Like a Specification

"Take all customers. Attach matching `PAID` orders, group into one row per customer, count orders and sum amounts. Finally sort by total amount descending, by ID ascending on ties, then select the first three rows."

If you cannot read the SQL back as an accurate sentence like that, chances are the grain, conditions, or join logic do not yet match the requirement.

## 12. Common Pitfalls in Set-Based Thinking

| Symptom | Why It Is Wrong or Incomplete | How to Fix It |
|---|---|---|
| More rows after `JOIN` than customers | A one-to-many relationship spawns multiple rows per customer | Decide whether an output row represents a customer or an order; use `EXISTS` or `GROUP BY` as needed |
| Using `DISTINCT` to fix a multiplied sum | Deduplicating results does not repair the grain of the prior addition | Aggregate at the right grain before joining |
| `LEFT JOIN` loses customers without orders | A right-table condition was placed in `WHERE` | Put the matching condition in `ON`; understand when `WHERE` is appropriate |
| Counting customers without orders as 1 | `COUNT(*)` counts the row preserved by `LEFT JOIN` | Count a non-`NULL` key from the joined table |
| Using `WHERE COUNT(*) > 1` | `WHERE` does not filter aggregated groups | Use `HAVING COUNT(*) > 1` |
| Result order changes across runs | No output ordering rule specified | Add `ORDER BY` and tie-breaking columns as needed |
| Missing rows due to `NULL` comparison | `NULL = ...` evaluates to `UNKNOWN` | Use `IS NULL`, `IS NOT NULL`, and account for three-valued logic |
| Monthly range misses end-of-day records | Using `<=` boundary inappropriately with timestamps | Use a half-open interval: `>= start AND < next_start` |

Set-based thinking also helps you prefer a single unified query over loading many rows into the application to loop row by row. However, "writing one SQL statement" does not automatically mean "fastest": performance still depends on data volume, indexes, statistics, `JOIN` strategies, and execution plans. On large datasets, inspect `EXPLAIN` or an equivalent tool, but only after confirming the semantics to be returned.

## 13. Practice Exercises

Use the two sample tables in Section 2. Before writing a query, explicitly write down "what does one result row represent" and predict the returned values.

**Exercise 1 — Filtering:** Retrieve the order ID and amount of `PAID` orders in May 2026, sorted by order ID ascending.

**Exercise 2 — Aggregation:** For each city, calculate the current number of customers. Sort by customer count descending, then city name ascending.

**Exercise 3 — Non-existence:** List customers who have never had any order, regardless of order status.

**Exercise 4 — Conditional Aggregation:** Find customers whose total `PAID` order amount is at least 400,000 VND; return customer ID and total amount, sorted by total amount descending.

<details>
<summary>Solution hints and expected results</summary>

**Exercise 1:** One row per qualifying order; results are orders `101`, `103`, `104`.

```sql
SELECT order_id, total_amount
FROM orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-05-01'
  AND ordered_at < DATE '2026-06-01'
ORDER BY order_id;
```

**Exercise 2:** One row per city; Hà Nội: 2, TP.HCM: 2, Đà Nẵng: 1. The relative order of the two cities with 2 customers depends on the DBMS's string sorting/collation rules.

```sql
SELECT city, COUNT(*) AS customer_count
FROM customers
GROUP BY city
ORDER BY customer_count DESC, city ASC;
```

**Exercise 3:** One row per customer with no orders; the result contains only **Hạnh (5)**.

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

**Exercise 4:** One row per customer whose `PAID` total meets the threshold; **An: 500000** and **Chi: 420000**.

```sql
SELECT customer_id, SUM(total_amount) AS total_paid
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) >= 400000
ORDER BY total_paid DESC;
```

</details>

## 14. Appendix: SQL to Create Sample Data for Practice

The following statements are compatible with PostgreSQL. You can run them in a separate test database to verify the examples yourself.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    city VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    ordered_at DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 0) NOT NULL
);

INSERT INTO customers (customer_id, full_name, city) VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'TP.HCM'),
    (3, 'Chi',  'Hà Nội'),
    (4, 'Dũng', 'Đà Nẵng'),
    (5, 'Hạnh', 'TP.HCM');

INSERT INTO orders (order_id, customer_id, ordered_at, status, total_amount) VALUES
    (101, 1, DATE '2026-05-01', 'PAID',      500000),
    (102, 1, DATE '2026-05-03', 'CANCELLED',  80000),
    (103, 2, DATE '2026-05-05', 'PAID',      200000),
    (104, 3, DATE '2026-05-07', 'PAID',      120000),
    (105, 3, DATE '2026-06-01', 'PAID',      300000),
    (106, 4, DATE '2026-06-02', 'PENDING',   100000),
    (107, 2, DATE '2026-06-10', 'PAID',      150000);
```

## 15. Principles to Carry Forward into Subsequent SQL Lessons

When given a new requirement, express the result in words first: **what is each row; where does it come from; which rows are kept; do we need to join, group, aggregate, or check existence; do we need deduplication and sorting**. Then map each decision to `FROM`/`JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, `EXISTS`, `DISTINCT`, and `ORDER BY`.

This way of thinking applies far beyond retail examples: counting students per class, finding products with no transactions, identifying active accounts in a month, aggregating daily visits, or comparing two data groups. SQL becomes easier to read when every query is a **verifiable description of a result set**, rather than a vague sequence of operations on individual rows.
