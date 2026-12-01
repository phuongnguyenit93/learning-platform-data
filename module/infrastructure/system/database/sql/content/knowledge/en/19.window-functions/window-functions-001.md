# Distinguishing Window Functions from GROUP BY and Subqueries

When learning SQL, readers often encounter three ways of writing queries that appear to solve the same problem:

- `GROUP BY` to calculate total amount per customer.
- `SUM(amount) OVER (PARTITION BY customer_id)` to calculate total amount per customer.
- A subquery such as `(SELECT SUM(amount) FROM orders WHERE ...)` to retrieve the total amount of the current customer.

All three can produce **the same number**, yet they differ significantly in **the number of result rows, evaluation scope, ability to preserve detail data, condition handling, and where they are allowed in a SQL statement**.

For example, customer An has three orders worth 100, 200, and 200. `GROUP BY`, a window function, and a correlated subquery can all compute a total of `500`. However:

- `GROUP BY customer_id` typically produces **one aggregated row** for An.
- `SUM(amount) OVER (PARTITION BY customer_id)` produces **three order rows** for An, each augmented with the total `500`.
- A correlated scalar subquery returns **one value `500` for each row of the outer query**; if the outer query iterates over An's three orders, that value repeats three times, whereas if the outer query iterates over one customer row, it appears only once.

This lesson clarifies these differences using a unified dataset. The main examples use **PostgreSQL**, then compare against SQL Server, MySQL, Oracle, and SQLite. The goal is not to memorize a single "best" syntax, but to choose the right tool based on **the granularity of the result** and **the business question**.

## 1. Quick overview: three tools answering three types of questions

| Tool | Typical question | Typical output row count | Key point |
| --- | --- | --- | --- |
| `GROUP BY` + aggregate | "What is the total revenue **per customer**?" | One row per **group** | Detail rows are collapsed into groups. |
| Window function `... OVER (...)` | "Which customer does each order belong to, what is **that customer's total**, and what is **the order's rank**?" | Preserves rows from the **window input set** | Adds calculations over a group/window without collapsing rows. |
| Scalar subquery | "For the current row, what is a **related value**?" | One value per outer row; the subquery must satisfy scalar requirements | Can be correlated with the outer row or uncorrelated. |
| `EXISTS`/`IN` subquery | "Does the current row have a related record or belong to that set?" | Filters outer rows without multiplying rows per match | Selects rows by existence or set membership. |
| Derived table/CTE | "I want to build **an intermediate source** and query it further." | Depends on the inner query and outer joins | A query organization construct; can contain `GROUP BY` and/or window functions. |

**Short rule:** `GROUP BY` changes the **granularity** of the result set; a window function computes **additional information over existing rows**; a subquery provides **an expression or another data source** for the outer query to use.

Do not equate all subqueries with scalar subqueries. A subquery in `FROM` can return multiple rows and multiple columns; a subquery in `EXISTS` only checks whether any row exists.

## 2. Sample dataset for verification

We will use two tables: customers and orders. There is a customer **with no orders**, multiple orders with the same amount, and orders with the same timestamp to clearly show tied-rank cases.

In PostgreSQL in the practice database:

```sql
CREATE TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

CREATE TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers(customer_id),
    ordered_at TIMESTAMP NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    order_status VARCHAR(20) NOT NULL
);

INSERT INTO demo_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO demo_orders
    (order_id, customer_id, ordered_at, amount, order_status)
VALUES
    (101, 1, '2026-10-01 09:00:00', 100, 'PAID'),
    (102, 1, '2026-10-05 10:00:00', 200, 'PAID'),
    (103, 1, '2026-10-05 10:00:00', 200, 'NEW'),
    (104, 2, '2026-10-02 08:00:00', 300, 'PAID'),
    (105, 2, '2026-10-03 09:00:00', 100, 'NEW'),
    (106, 2, '2026-10-08 12:00:00', 100, 'PAID'),
    (107, 3, '2026-10-04 16:00:00', 150, 'PAID');
```

The orders table is displayed in `order_id` order for readability:

| order_id | customer_id | ordered_at | amount | order_status |
| ---: | ---: | --- | ---: | --- |
| 101 | 1 | 2026-10-01 09:00 | 100 | PAID |
| 102 | 1 | 2026-10-05 10:00 | 200 | PAID |
| 103 | 1 | 2026-10-05 10:00 | 200 | NEW |
| 104 | 2 | 2026-10-02 08:00 | 300 | PAID |
| 105 | 2 | 2026-10-03 09:00 | 100 | NEW |
| 106 | 2 | 2026-10-08 12:00 | 100 | PAID |
| 107 | 3 | 2026-10-04 16:00 | 150 | PAID |

Key totals to remember:

| customer_id | customer_name | Order count | Total amount |
| ---: | --- | ---: | ---: |
| 1 | An | 3 | 500 |
| 2 | Bình | 3 | 500 |
| 3 | Chi | 1 | 150 |
| 4 | Dung | 0 | No order group |

**Total across the entire orders table = 1,150.** When a report needs customer Dung to have a total amount of `0`, we will explicitly handle the no-order case using `LEFT JOIN` and `COALESCE` or an appropriate `COUNT`.

## 3. GROUP BY: shifting from detail rows to aggregated rows

A typical query:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Result:

| customer_id | order_count | total_amount |
| ---: | ---: | ---: |
| 1 | 3 | 500 |
| 2 | 3 | 500 |
| 3 | 1 | 150 |

From **seven input order rows**, SQL produces **three group rows** — one row per customer who has orders.

### 3.1. GROUP BY does not preserve arbitrary detail columns

The following SQL statement is **invalid in PostgreSQL**:

```sql
SELECT
    customer_id,
    order_id,
    SUM(amount) AS total_amount
FROM demo_orders
GROUP BY customer_id;
```

Reason: a customer group can contain multiple `order_id` values. After grouping, the DBMS has no basis for picking an arbitrary `order_id` to attach to the summary row unless an explicit rule or aggregate function is used.

To pick a representative value, you must define it explicitly:

```sql
SELECT
    customer_id,
    MAX(order_id) AS highest_order_id,
    SUM(amount) AS total_amount
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

However, `MAX(order_id)` only means **the largest order ID**; it does not automatically mean "the order with the largest amount" or "the newest order by timestamp" unless the data guarantees that relationship.

### 3.2. GROUP BY to return one row per group

Use `GROUP BY` when the natural goal is:

- One row **per customer**, with order totals.
- One row **per day**, with total revenue.
- One row **per product**, with units sold.
- One row **per department**, with employee count.

A window function is unnecessary when the user only wants results at the **group level**.

## 4. Window functions: adding metrics while preserving order rows

A window function has the general form:

```sql
function_name(...) OVER (
    [PARTITION BY expression_1, ...]
    [ORDER BY expression_2, ...]
    [ROWS | RANGE | GROUPS ...]
)
```

Example using `SUM` as a window function:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM demo_orders
ORDER BY customer_id, order_id;
```

Result:

| order_id | customer_id | amount | customer_total |
| ---: | ---: | ---: | ---: |
| 101 | 1 | 100 | 500 |
| 102 | 1 | 200 | 500 |
| 103 | 1 | 200 | 500 |
| 104 | 2 | 300 | 500 |
| 105 | 2 | 100 | 500 |
| 106 | 2 | 100 | 500 |
| 107 | 3 | 150 | 150 |

**There are seven output rows, matching the number of input order rows.**

`PARTITION BY customer_id` divides the rows into **partitions** based on customer ID to compute `SUM`. It **does not collapse** An's three orders into one row the way `GROUP BY` does.

### 4.1. Visualizing both approaches

```mermaid
flowchart TB
    A["7 order rows in demo_orders"] --> B["GROUP BY customer_id"]
    A --> C["SUM(amount) OVER (PARTITION BY customer_id)"]
    B --> D["3 summary rows by customer"]
    C --> E["7 order rows + customer_total column"]
```

With the same data and `SUM` operation:

- `GROUP BY` shifts from **order granularity** to **customer granularity**.
- A window function keeps **order granularity** and attaches information from the **customer group**.

### 4.2. PARTITION BY is not GROUP BY under another name

Both clauses may list `customer_id`, but their semantics differ:

```sql
GROUP BY customer_id
```

creates groups that serve as the unit of **output rows**.

```sql
OVER (PARTITION BY customer_id)
```

defines the scope of **rows used when evaluating the window function** for each current result row.

If the goal requires keeping `order_id` and `amount` intact, a window function is a very natural fit.

## 5. One sum, three ways to write it

### 5.1. Approach A — GROUP BY

```sql
SELECT customer_id, SUM(amount) AS customer_total
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Output: **3 rows**, one row for each customer with orders.

### 5.2. Approach B — window function

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM demo_orders
ORDER BY customer_id, order_id;
```

Output: **7 rows**, each order preserved with its customer total.

### 5.3. Approach C — scalar correlated subquery

```sql
SELECT
    o.order_id,
    o.customer_id,
    o.amount,
    (
        SELECT SUM(i.amount)
        FROM demo_orders AS i
        WHERE i.customer_id = o.customer_id
    ) AS customer_total
FROM demo_orders AS o
ORDER BY o.customer_id, o.order_id;
```

Output: **7 rows**, with the same `customer_total` values as Approach B.

Here:

- Alias `o`: the current order in the outer query.
- Alias `i`: the orders scanned inside the subquery.
- Condition `i.customer_id = o.customer_id`: the subquery is **correlated** with each outer row.
- `SUM(i.amount)` without `GROUP BY`: returns a single aggregated value.

### 5.4. Same result does not mean same execution plan

The semantics of the three approaches differ, though a DBMS can rewrite or optimize parts of the plan. You cannot conclude that `SUM(...) OVER (...)` is **always faster** than a scalar correlated subquery, or that `GROUP BY` is **always fastest**, without considering filters, indexes, row counts, and the execution plan.

To choose how to write a query, start from the **desired result shape**, then evaluate performance.

## 6. GROUP BY followed by JOIN back to preserve detail rows

A common pattern before or instead of window functions is to **aggregate by customer in a derived table/CTE, then join back to the orders table**.

```sql
WITH customer_totals AS (
    SELECT
        customer_id,
        SUM(amount) AS customer_total
    FROM demo_orders
    GROUP BY customer_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.amount,
    t.customer_total
FROM demo_orders AS o
JOIN customer_totals AS t
    ON t.customer_id = o.customer_id
ORDER BY o.customer_id, o.order_id;
```

The result also has seven rows, just like `SUM(...) OVER (PARTITION BY customer_id)`.

### 6.1. Why do we have to JOIN back?

The `GROUP BY` step **lost the individual order detail rows** in the intermediate result. The `JOIN` uses the `customer_id` key to attach the corresponding total back to each order.

A window function can perform that attachment **in a single SELECT level**, without explicitly expressing a self-join to an aggregated set.

### 6.2. When is GROUP BY + JOIN a good choice?

- When you need an aggregated data source with **one row per key** to reuse across multiple parts of a query.
- When you want to combine multiple tables and control the grouping granularity before joining.
- When the aggregated set can be reused for other purposes, including views.
- When the execution plan shows this pattern suits the data distribution and indexes.

A key requirement is that the aggregated set must have the **right cardinality**. If the right side contains two rows with the same `customer_id` and you join back to orders, each order can be duplicated.

### 6.3. A CTE is an organizational construct, not a rival to window functions

`WITH customer_totals AS (...)` is a way to **name an intermediate query**. Inside a CTE you can use `GROUP BY`, a window function, or both; in the outer query you can also add more window functions.

The accurate comparison is between **how rows are transformed** (`GROUP BY` vs `OVER`), rather than treating "CTE" and "window function" as mutually exclusive alternatives.

## 7. Correlated subqueries: dependent on outer rows

The following subquery counts orders for each customer in the customers table:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT COUNT(*)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM demo_customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_count |
| ---: | --- | ---: |
| 1 | An | 3 |
| 2 | Bình | 3 |
| 3 | Chi | 1 |
| 4 | Dung | 0 |

The output has **4 rows** because **the outer query has 4 customer rows**. The scalar subquery only adds **one value** per outer row.

### 7.1. Output row count depends on the outer query

If the outer query switches to `demo_orders`, the count repeats per order:

```sql
SELECT
    o.order_id,
    (
        SELECT COUNT(*)
        FROM demo_orders AS i
        WHERE i.customer_id = o.customer_id
    ) AS orders_of_customer
FROM demo_orders AS o
ORDER BY o.order_id;
```

The result has **7 rows**, not 4. Therefore, you cannot say "a scalar subquery always returns one row in the entire result" — it returns **one scalar expression value for each row processed in the outer query**.

### 7.2. Scalar subqueries with 0, 1, and multiple rows

In a scalar (single-value) position, a subquery must generally return **at most one row and one column** in PostgreSQL:

- **0 rows:** the scalar expression evaluates to `NULL`.
- **1 row:** the expression receives the selected value.
- **Multiple rows:** PostgreSQL raises an error.

Example:

```sql
-- Invalid in PostgreSQL if customer 1 has three orders.
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE customer_id = 1
) AS one_amount;
```

To get a **sum**, use `SUM`. To get **one specific order**, use `ORDER BY ... LIMIT 1`. Do not add `LIMIT 1` without ordering criteria, because the chosen row may be non-deterministic.

### 7.3. Scalar aggregates when there is no matching data

```sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count,
    (
        SELECT SUM(o.amount)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS total_amount
FROM demo_customers AS c
ORDER BY c.customer_id;
```

For Dung:

- `COUNT(*)` returns **0**.
- `SUM(amount)` returns **`NULL`**, not 0 automatically.

An aggregate without `GROUP BY` produces one aggregated result row even when there are zero source rows. If you want to display 0, use `COALESCE` when it matches the business meaning.

## 8. LEFT JOIN + GROUP BY and the zero-orders case

When you need **one row for every customer**, including Dung, `GROUP BY` can be placed after a `LEFT JOIN`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.amount), 0) AS total_amount
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_count | total_amount |
| ---: | --- | ---: | ---: |
| 1 | An | 3 | 500 |
| 2 | Bình | 3 | 500 |
| 3 | Chi | 1 | 150 |
| 4 | Dung | 0 | 0 |

### 8.1. Why is COUNT(*) wrong here?

`LEFT JOIN` creates **a placeholder row** for Dung even with no orders:

```text
c.customer_id = 4
o.order_id    = NULL
o.amount      = NULL
```

If you use `COUNT(*)` after `LEFT JOIN`, Dung gets **1** because it counts the joined result row, not the number of existing orders.

Use `COUNT(o.order_id)` because the order key is non-`NULL` in real order rows, so Dung receives `0`.

### 8.2. Window functions over LEFT JOIN results also hit the COUNT(*) trap

```sql
SELECT
    c.customer_id,
    o.order_id,
    COUNT(*) OVER (
        PARTITION BY c.customer_id
    ) AS joined_row_count,
    COUNT(o.order_id) OVER (
        PARTITION BY c.customer_id
    ) AS actual_order_count
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

For Dung:

| customer_id | order_id | joined_row_count | actual_order_count |
| ---: | --- | ---: | ---: |
| 4 | `NULL` | 1 | 0 |

**Window functions do not automatically fix the wrong data granularity.** They operate on the rows produced by `FROM`/`JOIN` and filters. An outer-join placeholder row is a row in the window input set.

## 9. PARTITION BY: partitioning to compute, not to return one row

`PARTITION BY` can include one or more columns:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id, order_status
    ) AS status_total_for_customer
FROM demo_orders
ORDER BY customer_id, order_status, order_id;
```

Key result:

| customer_id | order_status | order_id | amount | status_total_for_customer |
| ---: | --- | ---: | ---: | ---: |
| 1 | NEW | 103 | 200 | 200 |
| 1 | PAID | 101 | 100 | 300 |
| 1 | PAID | 102 | 200 | 300 |
| 2 | NEW | 105 | 100 | 100 |
| 2 | PAID | 104 | 300 | 400 |
| 2 | PAID | 106 | 100 | 400 |
| 3 | PAID | 107 | 150 | 150 |

The same customer can have **multiple partitions** by status. Yet each `order_id` is still preserved.

### 9.1. What if there is no PARTITION BY?

```sql
SELECT
    order_id,
    amount,
    SUM(amount) OVER () AS total_all_orders
FROM demo_orders
ORDER BY order_id;
```

`OVER ()` treats **all rows in the window input set** as a single partition. Each of the seven orders gets `total_all_orders = 1150`.

Compare with:

```sql
SELECT SUM(amount) AS total_all_orders
FROM demo_orders;
```

An aggregate query without `GROUP BY` returns only **one row with 1150**.

### 9.2. A single query can use multiple windows

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER () AS grand_total,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS customer_order_count
FROM demo_orders
ORDER BY customer_id, order_id;
```

On each order, we simultaneously know the **table-wide total**, the **customer total**, and the **customer order count** without collapsing the order rows.

## 10. ORDER BY inside OVER differs from ORDER BY at the end of the SQL statement

This is a fundamental distinction:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at DESC, order_id DESC
)
```

`ORDER BY` inside `OVER` specifies **the logical order used for numbering** within each partition.

Whereas:

```sql
ORDER BY customer_id, order_id
```

at the end of the SQL statement specifies **the display order of the result rows**.

Example:

```sql
SELECT
    order_id,
    customer_id,
    ordered_at,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at DESC, order_id DESC
    ) AS newest_first
FROM demo_orders
ORDER BY customer_id, order_id;
```

Result:

| customer_id | order_id | newest_first |
| ---: | ---: | ---: |
| 1 | 101 | 3 |
| 1 | 102 | 2 |
| 1 | 103 | 1 |
| 2 | 104 | 3 |
| 2 | 105 | 2 |
| 2 | 106 | 1 |
| 3 | 107 | 1 |

Even though `newest_first` for An appears as **3, 2, 1** in the display order, the calculation is completely accurate: it ranks newer orders first within the window, and then the outer query displays rows in ascending ID order.

**Do not rely on `ORDER BY` inside `OVER` to guarantee the final output order.** If the application needs rows sorted by rank, add `ORDER BY customer_id, newest_first` at the end.

## 11. ROW_NUMBER, RANK, and DENSE_RANK: more than just SUM

Window functions also handle tasks that are hard to express concisely with a single-level `GROUP BY`, such as **numbering and ranking individual rows**.

Query:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC, order_id ASC
    ) AS rn,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS amount_rank,
    DENSE_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS amount_dense_rank
FROM demo_orders
ORDER BY customer_id, amount DESC, order_id;
```

Result:

| customer_id | order_id | amount | rn | amount_rank | amount_dense_rank |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 102 | 200 | 1 | 1 | 1 |
| 1 | 103 | 200 | 2 | 1 | 1 |
| 1 | 101 | 100 | 3 | 3 | 2 |
| 2 | 104 | 300 | 1 | 1 | 1 |
| 2 | 105 | 100 | 2 | 2 | 2 |
| 2 | 106 | 100 | 3 | 2 | 2 |
| 3 | 107 | 150 | 1 | 1 | 1 |

### 11.1. The three ranking functions are not identical

- `ROW_NUMBER()`: assigns **1, 2, 3 ...** sequentially to each row in a deterministic order. Here `order_id ASC` breaks ties between orders with the same amount.
- `RANK()`: rows with the same amount receive the **same rank**; subsequent ranks can skip numbers. For An: `1, 1, 3`.
- `DENSE_RANK()`: ties share a rank **without gaps**. For An: `1, 1, 2`.

**Important detail:** `RANK() OVER (ORDER BY amount DESC, order_id ASC)` treats orders `102` and `103` as having different sort keys, so they **no longer tie**. If you want ties based on **amount**, use only `amount` in `RANK`'s `ORDER BY`; a unique tiebreaker can be reserved for `ROW_NUMBER`.

### 11.2. Can GROUP BY replace RANK?

`GROUP BY customer_id` returns one row per customer and no longer has individual order rows to rank separately.

You could write complex subqueries counting how many orders have a larger amount than the current order, but when the goal is ranking across a set of rows, `RANK`/`DENSE_RANK` express the intent far more directly.

## 12. Top 1 or top N per group

To get **each customer's highest-amount order**, select rows with `rn = 1`. You cannot filter directly using a window function in a same-level `WHERE` clause in PostgreSQL:

```sql
-- Invalid in PostgreSQL:
SELECT *
FROM demo_orders
WHERE ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY amount DESC, order_id ASC
) = 1;
```

Compute the rank in a CTE first, then filter in the outer query:

```sql
WITH ranked AS (
    SELECT
        order_id,
        customer_id,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id ASC
        ) AS rn
    FROM demo_orders
)
SELECT
    customer_id,
    order_id,
    amount
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

Result:

| customer_id | order_id | amount |
| ---: | ---: | ---: |
| 1 | 102 | 200 |
| 2 | 104 | 300 |
| 3 | 107 | 150 |

### 12.1. Why not use MAX(amount) + GROUP BY to get order_id?

```sql
SELECT customer_id, MAX(amount) AS max_amount
FROM demo_orders
GROUP BY customer_id;
```

This query only gives **the maximum value**:

| customer_id | max_amount |
| ---: | ---: |
| 1 | 200 |
| 2 | 300 |
| 3 | 150 |

It **does not uniquely identify `order_id`**. For An, there are two orders with `amount = 200`: `102` and `103`.

If you join the `MAX(amount)` set back to the orders table, An receives **two rows**, not one. `ROW_NUMBER` with a tiebreaker can select exactly one order according to an explicit policy.

### 12.2. Top 2 per customer

```sql
WITH ranked AS (
    SELECT
        order_id,
        customer_id,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id ASC
        ) AS rn
    FROM demo_orders
)
SELECT customer_id, order_id, amount, rn
FROM ranked
WHERE rn <= 2
ORDER BY customer_id, rn;
```

The result contains six rows: An `102`, `103`; Bình `104`, `105`; Chi `107`. Chi only has one order, so no synthetic row is added to make two.

### 12.3. Exactly N rows or all tied rows?

- **At most N rows per customer:** `ROW_NUMBER()` and filter `rn <= N`, with a tiebreaker for deterministic order.
- **All orders within the N highest distinct amounts:** `DENSE_RANK()` and filter `dense_rank <= N`.
- **Rows with a competition rank in the top N:** `RANK()` and filter by the corresponding rank.

These requirements can return **different row counts** when orders have duplicate amounts. Do not pick a ranking function solely based on the phrase "top N".

## 13. Top N using a correlated subquery or LATERAL

Window functions are not mandatory. In PostgreSQL, `LEFT JOIN LATERAL` can pick one order per customer:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    best.order_id,
    best.amount
FROM demo_customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.amount
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.amount DESC, o.order_id ASC
    LIMIT 1
) AS best ON TRUE
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_id | amount |
| ---: | --- | ---: | ---: |
| 1 | An | 102 | 200 |
| 2 | Bình | 104 | 300 |
| 3 | Chi | 107 | 150 |
| 4 | Dung | `NULL` | `NULL` |

### 13.1. Comparison with ROW_NUMBER

- `ROW_NUMBER` in a CTE is convenient when you need to **rank the entire order set** and then select the top N.
- `LATERAL ... ORDER BY ... LIMIT 1` fits well when you have a **left-side customer set** and want to look up one or a few orders for **each customer**, especially when customers are filtered down to a small set and supported by an index.
- Both require a **tiebreaker** if you want an exact single order.
- `LEFT JOIN LATERAL` preserves customers **with no orders**; with a window function, you must combine a `LEFT JOIN` with the ranked set and place the rank filter in the `ON` clause if you want to keep Dung.

In SQL Server, the common equivalent pattern is `OUTER APPLY (SELECT TOP (1) ...)`. On systems without `LATERAL`, a scalar subquery or window function may be the right option.

### 13.2. Correlated subqueries to compute ranks can get complex

Another idea is, for each order, to count how many orders for the same customer **have a higher amount**. However, expressing `ROW_NUMBER` requires handling tiebreakers and equal-amount cases. `RANK` has yet another tie rule.

Window functions package these rules into standard functions that are easier to read and less error-prone than rewriting them with multiple correlated subqueries.

## 14. Running total: GROUP BY cannot directly produce the same result shape

A **running total** over time is a classic window function example. For each order, we want the sum of amounts for orders **of the same customer that do not come after the current order** in the defined order.

```sql
SELECT
    order_id,
    customer_id,
    ordered_at,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at ASC, order_id ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM demo_orders
ORDER BY customer_id, ordered_at, order_id;
```

Result:

| customer_id | order_id | amount | running_total |
| ---: | ---: | ---: | ---: |
| 1 | 101 | 100 | 100 |
| 1 | 102 | 200 | 300 |
| 1 | 103 | 200 | 500 |
| 2 | 104 | 300 | 300 |
| 2 | 105 | 100 | 400 |
| 2 | 106 | 100 | 500 |
| 3 | 107 | 150 | 150 |

### 14.1. Components of the window

- `PARTITION BY customer_id`: accumulate **separately per customer**.
- `ORDER BY ordered_at ASC, order_id ASC`: defines the **accumulation order**.
- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`: frame from the **first row of the partition to the current row**.
- `SUM(amount)`: sum of the rows within the frame.

Because `order_id` is a unique key, the relative order between rows sharing the same timestamp is deterministic.

### 14.2. Why is GROUP BY per customer insufficient?

`GROUP BY customer_id` only produces An's final total of `500`, not the three cumulative milestones `100`, `300`, `500` across the three orders.

It is possible to do this via a self-join or correlated subquery comparing timestamp/order ID order, but a window function expresses it directly and is usually much shorter.

## 15. ROWS and RANGE: same SUM, potentially different results

In PostgreSQL, when using a window aggregate with `ORDER BY` and **no explicit frame**, the common default is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, whose semantics include **rows tied on the ORDER BY keys** (*peers*).

For An, orders `102` and `103` share the same `ordered_at`.

### 15.1. Using ORDER BY on timestamp only, without declaring ROWS

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at
    ) AS running_by_time
FROM demo_orders
WHERE customer_id = 1
ORDER BY ordered_at, order_id;
```

Result in PostgreSQL:

| order_id | amount | running_by_time |
| ---: | ---: | ---: |
| 101 | 100 | 100 |
| 102 | 200 | 500 |
| 103 | 200 | 500 |

Because `102` and `103` have the same timestamp, they are **peers** under `ORDER BY ordered_at`; with the default frame, both rows are evaluated at the same point.

### 15.2. Using ROWS with a tiebreaker

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_by_row
FROM demo_orders
WHERE customer_id = 1
ORDER BY ordered_at, order_id;
```

Result:

| order_id | amount | running_by_row |
| ---: | ---: | ---: |
| 101 | 100 | 100 |
| 102 | 200 | 300 |
| 103 | 200 | 500 |

### 15.3. Nature of the difference

- `ROWS` defines the frame by **physical row positions** in the window order.
- `RANGE` defines it by **sort key values** and peer/frame rules, depending on the form and DBMS.
- `GROUPS`, where supported, defines the frame by **peer groups**.

If the business logic requires "after **each transaction**", `ROWS` with a unique tiebreaker is usually clearer. If the business logic requires "after **each timestamp**", including all transactions at the same timestamp together may be the desired behavior.

**Never add or remove `ROWS` purely as a performance tweak**: changing the frame can change the business result itself.

## 16. LAG and LEAD: accessing the preceding or following row

`LAG` and `LEAD` are window functions used to compare rows across an ordering.

Example: comparing each order with **the previous order of the same customer**.

```sql
SELECT
    customer_id,
    order_id,
    amount,
    LAG(order_id) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ) AS previous_order_id,
    LAG(amount) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
    ) AS previous_amount
FROM demo_orders
ORDER BY customer_id, ordered_at, order_id;
```

Result:

| customer_id | order_id | amount | previous_order_id | previous_amount |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 101 | 100 | `NULL` | `NULL` |
| 1 | 102 | 200 | 101 | 100 |
| 1 | 103 | 200 | 102 | 200 |
| 2 | 104 | 300 | `NULL` | `NULL` |
| 2 | 105 | 100 | 104 | 300 |
| 2 | 106 | 100 | 105 | 100 |
| 3 | 107 | 150 | `NULL` | `NULL` |

### 16.1. "Previous" requires a well-defined order

If two orders have the same `ordered_at`, a tiebreaker such as `order_id` is needed to determine which came first. Without a tiebreaker, `LAG` can return a non-deterministic "previous" row within a tied timestamp group.

### 16.2. Can this be done with a correlated subquery?

Yes, by writing a subquery that finds orders with a smaller `(ordered_at, order_id)` tuple than the current order, sorting descending, and taking `LIMIT 1`. However, it is usually more verbose:

```sql
-- PostgreSQL: find the immediately preceding order_id by (ordered_at, order_id).
SELECT
    o.order_id,
    (
        SELECT p.order_id
        FROM demo_orders AS p
        WHERE p.customer_id = o.customer_id
          AND (
              p.ordered_at < o.ordered_at
              OR (
                  p.ordered_at = o.ordered_at
                  AND p.order_id < o.order_id
              )
          )
        ORDER BY p.ordered_at DESC, p.order_id DESC
        LIMIT 1
    ) AS previous_order_id
FROM demo_orders AS o
ORDER BY o.customer_id, o.ordered_at, o.order_id;
```

`LAG` expresses the intent "previous row in an ordering" far more concisely.

## 17. FIRST_VALUE and LAST_VALUE: watch out for the default frame

A common pitfall: `LAST_VALUE` does not automatically mean "the value of the last row in the **entire partition**" if the frame ends at the current row.

For example, to attach the **most recent order ID by time** to every order of the same customer:

```sql
SELECT
    customer_id,
    order_id,
    LAST_VALUE(order_id) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at ASC, order_id ASC
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
    ) AS latest_order_id
FROM demo_orders
ORDER BY customer_id, order_id;
```

Result:

| customer_id | order_id | latest_order_id |
| ---: | ---: | ---: |
| 1 | 101 | 103 |
| 1 | 102 | 103 |
| 1 | 103 | 103 |
| 2 | 104 | 106 |
| 2 | 105 | 106 |
| 2 | 106 | 106 |
| 3 | 107 | 107 |

`UNBOUNDED FOLLOWING` extends the end of the frame to **the last row of the partition**. If you omit this frame and rely on the default ending at the current row/peers, `LAST_VALUE` may return a different value than you expect.

Similarly, `FIRST_VALUE` and `NTH_VALUE` must be evaluated with an appropriate `ORDER BY` and frame.

## 18. WHERE filters before window functions are evaluated

Consider a question:

> For each `PAID` order, how many `PAID` orders does the same customer have?

Query:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS paid_order_count
FROM demo_orders
WHERE order_status = 'PAID'
ORDER BY customer_id, order_id;
```

Result:

| customer_id | order_id | order_status | paid_order_count |
| ---: | ---: | --- | ---: |
| 1 | 101 | PAID | 2 |
| 1 | 102 | PAID | 2 |
| 2 | 104 | PAID | 2 |
| 2 | 106 | PAID | 2 |
| 3 | 107 | PAID | 1 |

Here `WHERE order_status = 'PAID'` removes `NEW` orders **before** the window function is computed over the remaining rows.

### 18.1. Want to keep all orders while counting only PAID?

Use a conditional sum inside the window:

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    SUM(
        CASE
            WHEN order_status = 'PAID' THEN 1
            ELSE 0
        END
    ) OVER (
        PARTITION BY customer_id
    ) AS paid_order_count
FROM demo_orders
ORDER BY customer_id, order_id;
```

The result contains **all seven orders**, and `paid_order_count` is:

- All orders of An: `2`.
- All orders of Bình: `2`.
- Order of Chi: `1`.

This differs from filtering with `WHERE` because it **does not drop `NEW` rows from the result**.

### 18.2. PostgreSQL FILTER clause

PostgreSQL supports the syntax:

```sql
COUNT(*) FILTER (
    WHERE order_status = 'PAID'
) OVER (
    PARTITION BY customer_id
)
```

The `FILTER` clause expresses conditional aggregates concisely, but not every DBMS supports the same syntax. `SUM(CASE WHEN ... THEN 1 ELSE 0 END) OVER (...)` is generally more portable.

## 19. WHERE, GROUP BY, HAVING, and window functions in SQL logical order

A **conceptual** way to think about it is:

1. `FROM` / `JOIN` builds the input row set.
2. `WHERE` filters rows.
3. `GROUP BY` groups rows if used.
4. `HAVING` filters groups.
5. **Window functions** are evaluated over the remaining grouped or ungrouped rows.
6. `SELECT` produces result expressions/columns.
7. Outermost `ORDER BY` specifies the output sort order.
8. `LIMIT`/`OFFSET` or the equivalent limiting clause selects the final range per DBMS rules.

This is a **semantic order for reasoning**, not a guarantee that the engine physically executes each step strictly in this order.

### 19.1. Window functions cannot be used directly in same-level WHERE/HAVING

PostgreSQL example:

```sql
-- Invalid in PostgreSQL:
SELECT order_id, customer_id
FROM demo_orders
WHERE ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY amount DESC
) = 1;
```

You need a CTE or derived table to compute the rank first, then filter in the outer query:

```sql
SELECT order_id, customer_id
FROM (
    SELECT
        order_id,
        customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id ASC
        ) AS rn
    FROM demo_orders
) AS x
WHERE x.rn = 1
ORDER BY customer_id;
```

Some database systems provide a **`QUALIFY`** clause to filter on window function results in the same query block, but **PostgreSQL does not support `QUALIFY` in standard syntax**. Do not assume every DBMS supports `QUALIFY`.

### 19.2. Why can't you put a window function in GROUP BY?

`GROUP BY` determines the grouped rows **before** windows are evaluated. Window functions are computed over **result rows that have already passed the grouping step**. Therefore, you cannot use a same-level `ROW_NUMBER()` result directly as a grouping key in DBMSs like PostgreSQL.

If you need to group by a computed rank, compute the rank in a CTE and then group in the outer query.

## 20. Combining GROUP BY and OVER in the same SQL query

This is a common point of confusion: **`GROUP BY` and window functions are not mutually exclusive**. You can group orders into one row per customer, and then **rank those aggregated rows**.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(SUM(o.amount), 0) AS customer_total,
    RANK() OVER (
        ORDER BY COALESCE(SUM(o.amount), 0) DESC
    ) AS spending_rank
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY spending_rank, c.customer_id;
```

Result:

| customer_id | customer_name | customer_total | spending_rank |
| ---: | --- | ---: | ---: |
| 1 | An | 500 | 1 |
| 2 | Bình | 500 | 1 |
| 3 | Chi | 150 | 3 |
| 4 | Dung | 0 | 4 |

### 20.1. Two levels of meaning

- `GROUP BY c.customer_id, c.customer_name`: turns the joined result into **one row per customer**.
- `SUM(o.amount)`: calculates the total amount **per group**.
- `RANK() OVER (ORDER BY COALESCE(SUM(o.amount),0) DESC)`: ranks the **four group rows** by total amount.
- Final `ORDER BY spending_rank, c.customer_id`: sorts the output rows so readers can follow the ranking.

This is no longer ranking **orders**, but ranking **customers by total spending**.

### 20.2. Using a CTE to separate the two steps clearly

```sql
WITH customer_totals AS (
    SELECT
        c.customer_id,
        c.customer_name,
        COALESCE(SUM(o.amount), 0) AS customer_total
    FROM demo_customers AS c
    LEFT JOIN demo_orders AS o
        ON o.customer_id = c.customer_id
    GROUP BY c.customer_id, c.customer_name
)
SELECT
    customer_id,
    customer_name,
    customer_total,
    RANK() OVER (
        ORDER BY customer_total DESC
    ) AS spending_rank
FROM customer_totals
ORDER BY spending_rank, customer_id;
```

This approach can be easier to read because it separates:

1. Computing **each customer's total amount**.
2. Ranking **customers by total amount**.

Here the CTE is an **organizational mechanism**, while `GROUP BY` and `RANK() OVER` are **two data transformations**.

## 21. Distinguishing aggregate COUNT from window COUNT

These two SQL queries are not equivalent in row count:

```sql
-- One row per customer who has orders.
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM demo_orders
GROUP BY customer_id;
```

```sql
-- Each order remains one row.
SELECT
    order_id,
    customer_id,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS order_count
FROM demo_orders;
```

Another mistake is confusing:

```sql
COUNT(*) OVER ()
```

with:

```sql
COUNT(*) OVER (PARTITION BY customer_id)
```

The first form counts **all rows in the window input set**: `7` on every order. The second counts per customer: `3` or `1`.

### 21.1. When GROUP BY has already occurred, COUNT(*) OVER () counts group rows

```sql
SELECT
    customer_id,
    SUM(amount) AS total_amount,
    COUNT(*) OVER () AS number_of_customer_groups
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

Result:

| customer_id | total_amount | number_of_customer_groups |
| ---: | ---: | ---: |
| 1 | 500 | 3 |
| 2 | 500 | 3 |
| 3 | 150 | 3 |

Here `COUNT(*) OVER ()` counts the **3 grouped result rows**, not the 7 original orders.

This demonstrates that a window function operates **on the data level produced by the current query**.

## 22. Revenue share of each order: a natural fit for window functions

Suppose each order needs its percentage contribution to its customer's revenue.

```sql
SELECT
    order_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    100.0 * amount /
        NULLIF(
            SUM(amount) OVER (
                PARTITION BY customer_id
            ),
            0
        ) AS pct_of_customer_total
FROM demo_orders
ORDER BY customer_id, order_id;
```

Approximate result:

| customer_id | order_id | amount | customer_total | pct_of_customer_total |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 101 | 100 | 500 | 20.00 |
| 1 | 102 | 200 | 500 | 40.00 |
| 1 | 103 | 200 | 500 | 40.00 |
| 2 | 104 | 300 | 500 | 60.00 |
| 2 | 105 | 100 | 500 | 20.00 |
| 2 | 106 | 100 | 500 | 20.00 |
| 3 | 107 | 150 | 150 | 100.00 |

### 22.1. Why use NULLIF?

If the partition total is 0, direct division can trigger a division-by-zero error or undesirable behavior. `NULLIF(total,0)` returns `NULL` when the denominator is 0; in that case the percentage evaluates to `NULL`, indicating the ratio is undefined.

`100.0` steers the calculation toward decimal arithmetic in DBMSs that distinguish integer division. Exact types and rounding behavior depend on the DBMS and driver.

### 22.2. Can also be computed with GROUP BY + JOIN

You could aggregate `customer_total` by customer and then JOIN back to orders to divide. When you need the ratio on **each order row**, a window function avoids writing a separate aggregation and re-join step.

## 23. NULL in window functions and GROUP BY

Our main dataset has `amount NOT NULL` so the examples are easy to calculate by hand. In practice, numeric values or partition keys can be `NULL`.

### 23.1. SUM and AVG ignore NULL inputs

In standard SQL:

- `SUM(amount)` ignores `amount IS NULL` values.
- `AVG(amount)` also ignores `NULL` values.
- `COUNT(amount)` counts non-`NULL` `amount` values.
- `COUNT(*)` counts **every row** in the group or frame, even when `amount IS NULL`.

These rules apply identically when aggregates are used as **window aggregates**:

```sql
SUM(amount) OVER (PARTITION BY customer_id)
COUNT(amount) OVER (PARTITION BY customer_id)
COUNT(*) OVER (PARTITION BY customer_id)
```

Thus, in a partition with 3 rows where only 2 `amount` values are non-`NULL`, the last two counts will differ.

### 23.2. PARTITION BY can form a partition for NULL keys

If `customer_id` in a source table is nullable, rows with an unknown customer typically belong to the same partition under `PARTITION BY customer_id`, just as `GROUP BY customer_id` places them in one group.

However, that **does not mean `NULL = NULL` in `JOIN` or `WHERE` conditions**. A standard equality comparison with `NULL` yields `UNKNOWN`. When combining with a correlated scalar subquery, you must be explicit about how `NULL` values are matched.

### 23.3. Empty frames or no valid values

A window/frame may contain no valid non-`NULL` values for `SUM`, in which case the result can be `NULL`. `COUNT` can return 0 for an empty frame. Never assume every window aggregate returns 0.

### 23.4. NULL from LEFT JOIN must be understood differently from NULL in the base table

For Dung, `LEFT JOIN` adds a row with no order; `o.order_id` is `NULL` because **there was no matching row**. If a nullable column on real order rows can also be `NULL`, checking a nullable column is not enough to detect "no order".

When counting orders, rely on a non-`NULL` primary key on the orders side.

## 24. DISTINCT, GROUP BY, and window functions are not interchangeable

`DISTINCT` removes duplicate rows across the **selected expressions**:

```sql
SELECT DISTINCT customer_id
FROM demo_orders
ORDER BY customer_id;
```

Result: `1, 2, 3`.

`GROUP BY customer_id` can also return these three IDs, but is typically used to compute per-group aggregates.

If you compute `customer_total` with a window and then want one row per customer:

```sql
SELECT DISTINCT
    customer_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM demo_orders
ORDER BY customer_id;
```

In PostgreSQL, this query produces three rows `(1,500)`, `(2,500)`, `(3,150)`. However, that is **`DISTINCT` applied after evaluating the result expressions**, not `SUM OVER` collapsing rows on its own.

### 24.1. Why shouldn't DISTINCT be used as an arbitrary patch?

If you add `order_id` to `SELECT DISTINCT`, the order rows have different IDs, so the result reverts to seven rows:

```sql
SELECT DISTINCT
    order_id,
    customer_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM demo_orders
ORDER BY customer_id, order_id;
```

Use `DISTINCT` when you **genuinely need unique tuples of values**; if the goal is one row per customer with a total, `GROUP BY` expresses it more directly.

### 24.2. COUNT(DISTINCT ...) OVER can have limitations

Not every DBMS supports:

```sql
COUNT(DISTINCT amount) OVER (
    PARTITION BY customer_id
)
```

Common versions of PostgreSQL have restrictions on `DISTINCT` inside window aggregates. If you need to count distinct order amounts per customer, you can:

1. Compute `COUNT(DISTINCT amount)` in a CTE using `GROUP BY customer_id`.
2. JOIN the result back to the orders table if individual orders must be preserved.

Do not assume every standard aggregate syntax can simply have `OVER` appended without checking DBMS limitations.

## 25. Multiple one-to-many tables: avoid row multiplication before using OVER

Suppose each customer has multiple orders and multiple shipping addresses. If you `JOIN` both orders and addresses by customer, each order may be repeated by the number of addresses.

For example, customer An has:

- 3 orders.
- 2 addresses.

Joining both child tables can generate **3 × 2 = 6 rows** for An.

If after that join you write:

```sql
SUM(o.amount) OVER (
    PARTITION BY c.customer_id
)
```

the window function will sum over the **6 joined rows**, not the three source orders. The total can be doubled to **1,000** instead of **500**.

### 25.1. Window functions do not automatically deduplicate rows multiplied by JOIN

Some people see `PARTITION BY customer_id` and assume the DBMS will automatically know to "count each order once". That is false. The partition operates on the row set **present** at that query level, and that set may already be multiplied before reaching the window function.

### 25.2. Safe design approach

If you need total amount per customer, aggregate at the proper `demo_orders` level:

```sql
WITH order_totals AS (
    SELECT
        customer_id,
        SUM(amount) AS total_amount
    FROM demo_orders
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.total_amount, 0) AS total_amount
FROM demo_customers AS c
LEFT JOIN order_totals AS t
    ON t.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Then, if you also need to join the addresses table, clarify whether the desired output is **one row per customer** or **one row per address**, and structure the query around the correct cardinality.

**Principle:** before using `GROUP BY`, `OVER`, or a scalar subquery, identify **what a single current row represents**.

## 26. Performance: no single tool is always fastest

Consider the three ways to compute total amount per customer on each order:

1. `SUM(amount) OVER (PARTITION BY customer_id)`.
2. `GROUP BY customer_id` then `JOIN` back to orders.
3. Scalar correlated subquery with `SUM`.

They can return the same values in our example, but cost depends on:

- Number of customers and orders per customer.
- Whether only a few customers are filtered or the entire table is scanned.
- Indexes on `customer_id`, `ordered_at`, `order_id`.
- Whether a very large dataset must be sorted or partitioned.
- Whether the optimizer transforms a correlated subquery into an appropriate join/aggregation.
- Memory, parallelism, and how the DBMS executes windows.
- Whether multiple windows share the same `PARTITION BY`/`ORDER BY` so work can be shared.
- Selectivity of `WHERE` and placement of `JOIN`s.
- How many times an intermediate source is reused.

### 26.1. Window functions do not have a fixed cost

`SUM(...) OVER (PARTITION BY customer_id)` may need to process partitions and can leverage pre-sorted or indexed data, depending on the engine.

`ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY ordered_at DESC,order_id DESC)` requires a logical ordering within partitions. A suitable index can help, though not every plan is guaranteed to avoid a sort step.

### 26.2. Scalar correlated subqueries can fit small outer row sets

If you only inspect a few customers and have an index on `demo_orders(customer_id)`, a correlated subquery can look up related rows efficiently.

If you must return millions of orders and each row executes a complex aggregate subquery, check whether the plan performs repeated work. Do not assume the engine strictly runs the subquery N times, because optimizers can rewrite it.

### 26.3. GROUP BY can save output data volume

If a report requires strictly **one row per customer**, using `GROUP BY` avoids returning every order only to deduplicate in the application layer. Network transfer and UI row processing are part of performance too, not just database CPU time.

### 26.4. Illustrative index

In PostgreSQL, an index for queries finding orders by customer and time:

```sql
CREATE INDEX idx_demo_orders_customer_time
ON demo_orders (
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

This can be useful for queries finding a customer's top recent orders, or certain plans sorting by customer/time. However, index usability differs for `ORDER BY amount DESC`, ascending running totals, `GROUP BY`, and specific filter predicates.

Do not add an index just because an example uses `PARTITION BY` — check `EXPLAIN` and actual query frequency.

### 26.5. Inspecting the execution plan

```sql
EXPLAIN
SELECT
    order_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM demo_orders;
```

You can compare this with the plans for `GROUP BY + JOIN` and the scalar subquery on the same data and business output. `EXPLAIN ANALYZE` actually executes the statement in PostgreSQL; use it cautiously with side-effecting statements and production data.

## 27. SQL dialect differences

Most modern relational DBMSs support `OVER`, though functions, frames, filter clauses, and limits differ.

| DBMS | Window functions | Notes |
| --- | --- | --- |
| PostgreSQL | `SUM/COUNT/AVG OVER`, `ROW_NUMBER`, `RANK`, `LAG`, `LEAD`, frames | Main example engine; supports `FILTER` on aggregates and multiple frame types. |
| SQL Server | Rich window aggregates, ranking, and offset functions | Does not use `LIMIT` like PostgreSQL; uses `TOP` and `OFFSET/FETCH`; frame/function support varies by version. |
| MySQL 8.0+ | Window functions including aggregate/ranking/navigation | MySQL 5.x lacks equivalent window feature set; verify version. |
| Oracle Database | Very rich analytic/window functions | Has its own rules for frame syntax, null handling, and row limiting; analytic functions are idiomatic. |
| SQLite 3.25+ | Supports window functions | Certain features expanded across versions; do not assume older SQLite releases have `OVER`. |

### 27.1. Top-N syntax varies

When using a `ROW_NUMBER` CTE, filtering `rn <= 2` is generally portable across DBMSs that support window functions.

If using a correlated scalar subquery or `LATERAL` for top N:

- PostgreSQL/MySQL/SQLite typically use `LIMIT N`.
- SQL Server typically uses `TOP (N)`.
- Oracle 12c+ has `FETCH FIRST N ROWS ONLY`.

These differences belong to **SQL dialects**, not a conceptual difference between `GROUP BY` and `OVER`.

### 27.2. QUALIFY is not universal SQL syntax

Some analytical engines support `QUALIFY` to filter after the window function step:

```sql
-- Illustrative example on a DBMS supporting QUALIFY:
SELECT
    customer_id,
    order_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC, order_id ASC
    ) AS rn
FROM demo_orders
QUALIFY rn = 1;
```

**Do not run this verbatim in PostgreSQL** as standard syntax. In PostgreSQL, use a CTE or derived table and then `WHERE rn=1` at the outer level.

### 27.3. NULLS FIRST/LAST and tied rows

`NULL` ordering in `ORDER BY` can vary by DBMS, and not every engine supports `NULLS FIRST`/`NULLS LAST` with the same syntax.

When selecting top N or using `ROW_NUMBER` on a nullable column, specify `NULL` placement explicitly and add a unique tiebreaker if you need deterministic results.

### 27.4. Not all aggregates work identically with OVER

An aggregate may be supported in `GROUP BY` yet restricted when used with `OVER` or `DISTINCT`. Check your DBMS documentation for the specific function and frame rather than assuming every aggregate has an equivalent window form.

## 28. Common mistakes matrix

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `GROUP BY customer_id` and selecting an arbitrary `order_id` | A group has multiple orders; which order is undefined | Use window ranking or an explicit row-selection rule |
| Thinking `PARTITION BY` collapses to one row | `OVER` preserves rows of the input set | Use `GROUP BY` if one row per group is needed |
| Thinking a scalar subquery always returns one outer row | Outer row count is determined by the outer query | Check cardinality and source at the outer level |
| Using a scalar subquery selecting `amount` when a customer has multiple orders | Multiple rows are invalid for a scalar in PostgreSQL | Aggregate or select top 1 with explicit order |
| Using `MAX(amount)` and treating it as the largest order's ID | A maximum value does not identify a row | `ROW_NUMBER` with a tiebreaker or row-selection query |
| Using `COUNT(*)` after `LEFT JOIN` to count orders | Dung's placeholder row still gets counted | `COUNT(o.order_id)` |
| Using `SUM OVER` after a multiplying JOIN | The window sums over already-multiplied rows | Aggregate at the proper granularity before JOIN |
| Using `ROW_NUMBER` directly in same-level `WHERE` | Windows are semantically evaluated after `WHERE` | CTE/derived table; `QUALIFY` only where supported |
| Assuming `ORDER BY` inside `OVER` sorts the output | It governs window computation, not final output order | Add an outermost `ORDER BY` |
| Missing a tiebreaker for `ROW_NUMBER` | Ordering among peers is non-deterministic | Add a unique ID to `ORDER BY` |
| Adding an ID to `RANK` while still expecting ties on amount | Peers are determined by all keys in `OVER` | Order `RANK` only by amount |
| Using `RANK <= N` when wanting exactly N rows | Ties can produce a different row count | `ROW_NUMBER <= N` with a total order |
| Using `SUM OVER (ORDER BY time)` without understanding frames | Default `RANGE` can merge peers | Specify `ROWS`/`RANGE` appropriately |
| Using `LAST_VALUE` without specifying a frame | Default frame can stop at the current row/peer | Declare `UNBOUNDED FOLLOWING` when targeting partition end |
| Adding `WHERE status='PAID'` while still wanting to see `NEW` | `WHERE` removes rows before window calculation | Conditional aggregate inside `OVER` |
| Believing a CTE makes a window automatically faster | A CTE only structures SQL; speed depends on the plan | Inspect `EXPLAIN` |
| Using `DISTINCT` to patch every row-multiplication bug | Can drop real transactions or fail to remove duplicates | Design around proper row granularity and keys |

## 29. Practice exercises and solutions

Use the `demo_customers` and `demo_orders` tables from Section 2. Statements below are written in PostgreSQL.

### Exercise 1. Count orders per customer using GROUP BY

**Requirement:** One row per customer **with orders**, customer name not needed.

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

**Answer:** customer 1 has 3 orders, customer 2 has 3 orders, customer 3 has 1 order. Dung does not appear because she has no rows in `demo_orders` to form a group.

### Exercise 2. Count orders while keeping all order rows

```sql
SELECT
    order_id,
    customer_id,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS order_count
FROM demo_orders
ORDER BY customer_id, order_id;
```

**Answer:** seven rows, where `order_count` is `3,3,3,3,3,3,1` across order IDs 101–107. Both An and Bình have three orders.

### Exercise 3. Calculate customer total on each order using a correlated subquery

```sql
SELECT
    o.order_id,
    o.customer_id,
    (
        SELECT SUM(i.amount)
        FROM demo_orders AS i
        WHERE i.customer_id = o.customer_id
    ) AS customer_total
FROM demo_orders AS o
ORDER BY o.order_id;
```

**Answer:** the total on An's three orders is 500, on Bình's three orders is 500, and on Chi's one order is 150. The outer query returns seven rows.

### Exercise 4. How much does each customer, including Dung, have in total?

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.amount), 0) AS customer_total
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

**Answer:** An (3,500), Bình (3,500), Chi (1,150), Dung (0,0).

### Exercise 5. Rank order amounts within each customer

```sql
SELECT
    customer_id,
    order_id,
    amount,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS amount_rank
FROM demo_orders
ORDER BY customer_id, amount DESC, order_id;
```

**Answer:** An has ranks 1,1,3; Bình has 1,2,2; Chi has rank 1.

### Exercise 6. Pick one highest-amount order per customer

```sql
WITH ranked AS (
    SELECT
        customer_id,
        order_id,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id ASC
        ) AS rn
    FROM demo_orders
)
SELECT customer_id, order_id, amount
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

**Answer:** An order 102 (200), Bình order 104 (300), Chi order 107 (150). Dung is absent because `ranked` is built from the orders table.

### Exercise 7. Keep Dung in the top-1 result

```sql
WITH ranked AS (
    SELECT
        order_id,
        customer_id,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY amount DESC, order_id ASC
        ) AS rn
    FROM demo_orders
)
SELECT
    c.customer_id,
    c.customer_name,
    r.order_id,
    r.amount
FROM demo_customers AS c
LEFT JOIN ranked AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

**Answer:** includes Dung with `order_id` and `amount` as `NULL`. If `r.rn=1` were placed in the outer `WHERE` clause, Dung's placeholder row would be filtered out.

### Exercise 8. An's running total

```sql
SELECT
    order_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at, order_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM demo_orders
WHERE customer_id = 1
ORDER BY ordered_at, order_id;
```

**Answer:** order 101 → 100, 102 → 300, 103 → 500.

### Exercise 9. Why can omitting ROWS produce 500 immediately on order 102?

```sql
SELECT
    order_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at
    ) AS running_total
FROM demo_orders
WHERE customer_id = 1
ORDER BY ordered_at, order_id;
```

**Answer:** the default `RANGE` mode in PostgreSQL includes **peers** sharing the same `ordered_at`. Orders 102 and 103 have the same timestamp, so both get a running total of 500.

### Exercise 10. Rank customers by total amount

```sql
WITH totals AS (
    SELECT
        c.customer_id,
        COALESCE(SUM(o.amount), 0) AS total_amount
    FROM demo_customers AS c
    LEFT JOIN demo_orders AS o
        ON o.customer_id = c.customer_id
    GROUP BY c.customer_id
)
SELECT
    customer_id,
    total_amount,
    RANK() OVER (
        ORDER BY total_amount DESC
    ) AS customer_rank
FROM totals
ORDER BY customer_rank, customer_id;
```

**Answer:** An and Bình total 500 tied at rank 1; Chi totals 150 at rank 3; Dung totals 0 at rank 4. Here `GROUP BY` produces **customer granularity**, and then `RANK` ranks the **customer rows**.

### Exercise 11. Keep NEW orders while counting PAID per customer

```sql
SELECT
    order_id,
    customer_id,
    order_status,
    SUM(
        CASE
            WHEN order_status = 'PAID' THEN 1
            ELSE 0
        END
    ) OVER (
        PARTITION BY customer_id
    ) AS paid_count
FROM demo_orders
ORDER BY customer_id, order_id;
```

**Answer:** all seven orders are preserved; `paid_count` is 2 for An, 2 for Bình, and 1 for Chi.

### Exercise 12. Counting group rows or source rows?

```sql
SELECT
    customer_id,
    COUNT(*) AS orders_in_group,
    COUNT(*) OVER () AS groups_in_result
FROM demo_orders
GROUP BY customer_id
ORDER BY customer_id;
```

**Answer:** `orders_in_group` is 3,3,1; `groups_in_result` is 3 on all three rows because the window is counting **the rows after GROUP BY**, not the seven original orders.

### Exercise 13. Scalar subquery selecting amount without aggregation

```sql
SELECT
    c.customer_id,
    (
        SELECT amount
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS amount
FROM demo_customers AS c;
```

**Question:** Is this query safe in PostgreSQL?

**Answer:** No. The subquery for An and Bình returns multiple rows. For a sum use `SUM`; for the newest or largest order use `ORDER BY` + `LIMIT 1` with a tiebreaker; for multiple orders use a relational/`JOIN` query.

### Exercise 14. When to choose GROUP BY over a window?

**Requirement:** A report only needs `customer_id` and total amount, one row per customer **with orders**.

**Answer:** `GROUP BY customer_id` is the most natural choice. Using `SUM OVER` followed by `DISTINCT` can produce the same output here, but it is roundabout and easily changes row count if detail columns are added.

### Exercise 15. When to choose a window over GROUP BY?

**Requirement:** An order detail table must show `order_id`, `amount`, `customer_total`, amount rank, and the previous order.

**Answer:** Use `SUM OVER`, `RANK/ROW_NUMBER OVER`, and `LAG OVER` on each order. A plain `GROUP BY customer_id` would collapse the order rows needed to compute those ordered attributes.

## 30. Practical workflow for choosing a tool

When approaching a data analysis question, follow this sequence:

1. **Identify the unit of one output row.** An order, a customer, a day, a product, or a related record?
2. **If each output row is a group**, start with `GROUP BY` and aggregates.
3. **If each detail row must be kept**, while needing totals/ranks/running totals/previous-row values, start with window functions.
4. **If each outer row needs a single value from a related source**, consider a scalar correlated subquery; if you need multiple related columns or rows, consider a derived table, JOIN, or LATERAL/APPLY.
5. **If using a CTE**, remember it is a way to name a query step; it does not determine row count on its own and does not replace `GROUP BY` or `OVER`.
6. **Verify JOIN cardinality.** One row after a `LEFT JOIN` is not guaranteed to be a child record; a many-to-many JOIN can multiply rows.
7. **Check 0-row and `NULL` cases.** `COUNT(*)`, `COUNT(column)`, and `SUM` behave differently when data is missing.
8. **If using ranking/top N**, define the exact order, handle ties, and choose `ROW_NUMBER`, `RANK`, or `DENSE_RANK` according to the goal.
9. **If using running totals or LAST_VALUE**, specify the window frame explicitly whenever the default frame does not match the business logic.
10. **If filtering on window results**, compute them in a CTE/derived table and filter at the outer level on DBMSs that do not support `QUALIFY`.
11. **Optimize last.** Compare execution plans and costs at the same output data granularity, rather than choosing based on assumptions about which tool is "always faster".

**Conclusion:** `GROUP BY` **collapses multiple rows into one row per group**; `OVER` window functions **compute metrics, ranks, or inter-row relationships without collapsing existing rows**; and subqueries **supply a dependent result or an intermediate source to the outer query**. All three can work together in the same SQL statement. By always starting with the question **"what does one result row represent?"**, you will choose the right tool, keep the right granularity, and avoid subtle aggregation, row-multiplication, tie-handling, and filtering bugs.
