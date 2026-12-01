# LATERAL or APPLY for Per-Row Dependent Queries

When joining tables in SQL, many problems require more than combining two independent datasets. You often want to run **a small query that depends on each row of the preceding table**. For example:

- For **each customer**, find their **most recent order**.
- For **each product**, retrieve its **two most recent transactions**.
- For **each employee**, compute a metric strictly within that employee's department.
- For **each JSON document**, expand an embedded array into rows.
- For **each record**, retrieve rows from a function parameterized by values from that record.

In SQL, this is expressed directly using **`LATERAL`** (PostgreSQL, supported versions of MySQL, Oracle, and some other DBMSs) or **`CROSS APPLY` / `OUTER APPLY`** (SQL Server and Oracle). These constructs allow a table expression on the right to reference columns already available from the left side of the `FROM` clause.

This lesson explains the semantics, concrete examples with outputs, how to choose between inner and outer lateral joins, handling unmatched rows, per-group top-N pagination, comparisons with correlated subqueries and window functions, and differences across SQL dialects.

## 1. The Problem with Regular JOINs

Suppose you have a `customers` table containing customers and a `customer_orders` table containing their orders. You want to display **one row per customer**, along with information about their **latest order** if one exists.

A regular join:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.ordered_at
FROM customers AS c
LEFT JOIN customer_orders AS o
    ON o.customer_id = c.customer_id;
```

does not solve the requirement "only retrieve the latest order per customer." If a customer has three orders, the `LEFT JOIN` output contains three rows for that customer.

What you need is **a separate limit per customer**, not a single `LIMIT 1` over the entire result set.

### 1.1. Why Is LIMIT 1 at the End of the Statement Not Enough?

```sql
-- PostgreSQL/MySQL/SQLite: incorrect example for "per customer".
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.ordered_at
FROM customers AS c
LEFT JOIN customer_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY o.ordered_at DESC
LIMIT 1;
```

`LIMIT 1` at the end returns only **one row for the entire result set**, not one order for **each** customer.

The actual requirement is:

1. Take a customer `c`.
2. Find the orders where `customer_id = c.customer_id`.
3. Sort those orders by timestamp and order ID.
4. Pick the first order.
5. Pair that result with customer `c`.
6. Continue with the next customer.

`LATERAL` or `APPLY` expresses this "right side parameterized by the left row" relationship directly inside `FROM`.

## 2. What Is LATERAL?

In PostgreSQL, a normal subquery in `FROM` cannot freely reference columns from sibling tables outside it in the same `FROM` clause.

Invalid form:

```sql
-- PostgreSQL: subquery in FROM references c without LATERAL.
SELECT c.customer_id, recent.order_id
FROM customers AS c
JOIN (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE;
```

Inside the derived table `recent`, the alias `c` of `customers` is not in scope when written this way. The subquery cannot read `c.customer_id` unless it is declared as a dependent (lateral) join.

Adding **`LATERAL`**:

```sql
-- PostgreSQL
SELECT c.customer_id, recent.order_id
FROM customers AS c
JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE;
```

Now the subquery `recent` is allowed to reference `c.customer_id`.

### 2.1. An Easy-to-Remember Definition

**`LATERAL`** allows a trailing table expression to reference columns from data sources **that appeared before it** in the corresponding `FROM` scope.

You can visualize it as:

```mermaid
flowchart TD
    A["Current customer row c"] --> B["LATERAL query uses c.customer_id"]
    B --> C["Find orders for c"]
    C --> D["ORDER BY ... LIMIT 1"]
    D --> E["Result: 0 or 1 order"]
    E --> F["Combine with customer row"]
    F --> G["Proceed to next customer row semantically"]
```

This diagram is a **mental model of the result**. The DBMS is not required to physically execute step-by-step in that exact order; the optimizer may rewrite the plan as long as it preserves semantics.

### 2.2. Where Is the "Per-Row Dependency"?

The key lies in the condition:

```sql
WHERE o.customer_id = c.customer_id
```

`o.customer_id` belongs to the orders table **inside** the subquery. `c.customer_id` belongs to the customers table **outside, appearing before** the `LATERAL` expression.

Without `c.customer_id`, the subquery is just a standalone dataset. With that reference, it receives context from each row on the left.

### 2.3. Must a LATERAL Query Always Reference Left-Side Columns?

Not necessarily. A `LATERAL` expression can omit referencing any left-side column; however, in that case it offers no per-row dependency benefit and can usually be written as a normal derived table.

**The purpose of `LATERAL`** is to allow the right-hand query or function to **be able to** use values from preceding sources. It is not a directive to "execute N times in every physical plan."

## 3. Creating Sample Data for Practice

The main examples use **PostgreSQL**.

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE customer_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMP NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    order_status VARCHAR(20) NOT NULL
);

INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO customer_orders (
    order_id, customer_id, ordered_at, amount, order_status
)
VALUES
    (101, 1, '2026-10-01 09:00:00', 1200000, 'PAID'),
    (102, 1, '2026-10-10 10:00:00',  300000, 'NEW'),
    (103, 2, '2026-10-05 15:00:00',  500000, 'PAID'),
    (104, 2, '2026-10-05 15:00:00',  700000, 'PAID'),
    (105, 2, '2026-10-16 11:00:00',  900000, 'NEW'),
    (106, 3, '2026-10-12 08:00:00',  100000, 'PAID'),
    (107, 3, '2026-10-12 08:00:00',  100000, 'NEW');
```

Customers table:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dung |

Orders table, sorted by `order_id` purely for readability:

| order_id | customer_id | ordered_at | amount | order_status |
| ---: | ---: | --- | ---: | --- |
| 101 | 1 | 2026-10-01 09:00 | 1200000 | PAID |
| 102 | 1 | 2026-10-10 10:00 | 300000 | NEW |
| 103 | 2 | 2026-10-05 15:00 | 500000 | PAID |
| 104 | 2 | 2026-10-05 15:00 | 700000 | PAID |
| 105 | 2 | 2026-10-16 11:00 | 900000 | NEW |
| 106 | 3 | 2026-10-12 08:00 | 100000 | PAID |
| 107 | 3 | 2026-10-12 08:00 | 100000 | NEW |

The dataset includes key edge cases:

- **An** has two orders.
- **Bình** has three orders; two share the **same timestamp**.
- **Chi** has two orders that also share the **same timestamp**.
- **Dung** has no orders yet.

These cases clarify the difference between `CROSS JOIN LATERAL` and `LEFT JOIN LATERAL`, and show why a secondary tie-breaker key is needed when selecting "latest."

## 4. CROSS JOIN LATERAL: Keep Left Rows Only When Right Rows Exist

In PostgreSQL, you can write:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id,
    recent.ordered_at,
    recent.amount
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT
        o.order_id,
        o.ordered_at,
        o.amount
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_id | ordered_at | amount |
| ---: | --- | ---: | --- | ---: |
| 1 | An | 102 | 2026-10-10 10:00 | 300000 |
| 2 | Bình | 105 | 2026-10-16 11:00 | 900000 |
| 3 | Chi | 107 | 2026-10-12 08:00 | 100000 |

**Dung does not appear** because the subquery for `customer_id = 4` finds no orders and returns **0 rows**.

### 4.1. Why Does Chi Pick Order 107 Instead of 106?

Chi's two orders share `ordered_at = '2026-10-12 08:00:00'`. We added:

```sql
ORDER BY o.ordered_at DESC, o.order_id DESC
```

When timestamps tie, `order_id DESC` picks the higher order ID first. Hence order `107` comes first in Chi's set.

If you only wrote:

```sql
ORDER BY o.ordered_at DESC
LIMIT 1
```

the query still finds an order with the latest timestamp, but **does not deterministically guarantee** picking `106` or `107` on a tie. Adding a unique secondary sort key makes the rule deterministic.

### 4.2. Why Is It Called CROSS JOIN?

`CROSS JOIN LATERAL` can produce **0, 1, or many right-side rows** per left-side row:

- If the right side produces **0 rows**, the left row is dropped.
- If the right side produces **1 row**, 1 combined row is produced.
- If the right side produces **n rows**, n combined rows are produced.

In our example there is `LIMIT 1`, so each customer gets at most one selected order row. However, **`CROSS JOIN LATERAL` itself does not restrict output to one row**; the one-row bound comes from `LIMIT 1` inside.

In PostgreSQL, the syntax:

```sql
FROM customers AS c
JOIN LATERAL (...) AS recent ON TRUE
```

is often used for the same inner join semantics as `CROSS JOIN LATERAL` in this example when no extra outer join condition is needed. The correlation dependency already lives inside the subquery's `WHERE` clause.

## 5. LEFT JOIN LATERAL: Preserving Customers Without Orders

If the business requires displaying **every customer**, including those who have not purchased yet, use **`LEFT JOIN LATERAL`**:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id,
    recent.ordered_at,
    recent.amount
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT
        o.order_id,
        o.ordered_at,
        o.amount
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_id | ordered_at | amount |
| ---: | --- | ---: | --- | ---: |
| 1 | An | 102 | 2026-10-10 10:00 | 300000 |
| 2 | Bình | 105 | 2026-10-16 11:00 | 900000 |
| 3 | Chi | 107 | 2026-10-12 08:00 | 100000 |
| 4 | Dung | `NULL` | `NULL` | `NULL` |

**Dung is preserved**. Because the subquery returns zero rows for Dung, columns from `recent` are padded with `NULL` per left outer join semantics.

### 5.1. What Does ON TRUE Mean?

In PostgreSQL, the form:

```sql
LEFT JOIN LATERAL (...) AS recent ON TRUE
```

typically uses `ON TRUE` because **the customer–order link is already inside the subquery**:

```sql
WHERE o.customer_id = c.customer_id
```

`ON TRUE` allows every row returned by the subquery to be treated as matched at the join step. If the subquery returns zero rows, `LEFT JOIN` still preserves the left row with `NULL` values on the right side.

`ON TRUE` does not mean "skip filtering orders": the correlation condition inside the subquery's `WHERE` clause still applies.

### 5.2. Comparison Table

| Scenario | `CROSS JOIN LATERAL` | `LEFT JOIN LATERAL ... ON TRUE` |
| --- | --- | --- |
| Subquery returns 2 rows for a left row | 2 combined rows | 2 combined rows |
| Subquery returns 1 row | 1 combined row | 1 combined row |
| Subquery returns 0 rows | No result row for that left row | Keeps left row with `NULL` right side |
| Used to find each customer's latest order | Only customers with orders | Includes customers without orders |
| Used with `LIMIT 1` inside | Up to 1 order per customer with orders | Up to 1 order, or a `NULL`-padded row if none |

Choose the join type based on **whether unmatched left rows must be kept**, not on which SQL syntax looks shorter.

## 6. SQL Server's APPLY: CROSS APPLY and OUTER APPLY

Microsoft SQL Server uses **`APPLY`** syntax to express a right-hand source dependent on each left-hand row.

### 6.1. CROSS APPLY Corresponds in Purpose to CROSS JOIN LATERAL

Example in SQL Server (assuming the corresponding tables exist in schema `dbo`):

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id,
    recent.ordered_at,
    recent.amount
FROM dbo.customers AS c
CROSS APPLY (
    SELECT TOP (1)
        o.order_id,
        o.ordered_at,
        o.amount
    FROM dbo.customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
) AS recent
ORDER BY c.customer_id;
```

SQL Server uses **`TOP (1)`** instead of `LIMIT 1`. The result includes An/Bình/Chi and excludes Dung, because the right side returns no rows for Dung.

### 6.2. OUTER APPLY Corresponds in Purpose to LEFT JOIN LATERAL

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id,
    recent.ordered_at,
    recent.amount
FROM dbo.customers AS c
OUTER APPLY (
    SELECT TOP (1)
        o.order_id,
        o.ordered_at,
        o.amount
    FROM dbo.customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
) AS recent
ORDER BY c.customer_id;
```

`OUTER APPLY` preserves Dung with `NULL` values in `recent`.

### 6.3. Dialect Syntax Comparison Across the Two Families

| Intent | PostgreSQL | SQL Server |
| --- | --- | --- |
| Right depends on each row, drop left if no match | `CROSS JOIN LATERAL (...) AS x` | `CROSS APPLY (...) AS x` |
| Right depends on each row, keep left if no match | `LEFT JOIN LATERAL (...) AS x ON TRUE` | `OUTER APPLY (...) AS x` |
| Pick one row inside each subquery | `ORDER BY ... LIMIT 1` | `SELECT TOP (1) ... ORDER BY ...` |
| Pick two rows per subquery | `ORDER BY ... LIMIT 2` | `SELECT TOP (2) ... ORDER BY ...` |
| Sort overall result | Outer `ORDER BY` | Outer `ORDER BY` |

This is a **comparison of common usage intent**; SQL Server also supports `APPLY` with table-valued functions and has its own optimizer specifics. Do not assume swapping a few keywords guarantees complex queries will port across DBMSs automatically.

## 7. Top N per Customer

A common task: retrieve the **two most recent orders** for **each** customer.

### 7.1. PostgreSQL: LIMIT 2 Placed Inside LATERAL

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id,
    recent.ordered_at,
    recent.amount
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT
        o.order_id,
        o.ordered_at,
        o.amount
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 2
) AS recent
ORDER BY
    c.customer_id,
    recent.ordered_at DESC,
    recent.order_id DESC;
```

Result:

| customer_id | customer_name | order_id | amount |
| ---: | --- | ---: | ---: |
| 1 | An | 102 | 300000 |
| 1 | An | 101 | 1200000 |
| 2 | Bình | 105 | 900000 |
| 2 | Bình | 104 | 700000 |
| 3 | Chi | 107 | 100000 |
| 3 | Chi | 106 | 100000 |

Dung has no orders and therefore does not appear with `CROSS JOIN LATERAL`.

### 7.2. LEFT JOIN LATERAL for Top 2

If replaced with:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.ordered_at
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 2
) AS recent ON TRUE
ORDER BY
    c.customer_id,
    recent.ordered_at DESC NULLS LAST,
    recent.order_id DESC NULLS LAST;
```

the query adds **Dung / `NULL`** as a single placeholder row. It does not add **two** `NULL` rows for Dung; a left join only pads one missing right-side row when nothing matches.

### 7.3. At Which Level Must LIMIT Appear?

Place `LIMIT 2` **inside the LATERAL subquery** to select up to two rows **per customer**.

If you put `LIMIT 2` **at the outermost query**, it limits the entire final result to two rows total, not two orders per customer.

### 7.4. Why Are Both Inner and Outer ORDER BY Needed?

```sql
ORDER BY o.ordered_at DESC, o.order_id DESC
LIMIT 2
```

in the **subquery** selects the right two newest orders per customer. However, after joining across multiple customers, final output row ordering is **not automatically guaranteed** by the subquery's `ORDER BY`.

Therefore the outer query includes:

```sql
ORDER BY c.customer_id,
         recent.ordered_at DESC,
         recent.order_id DESC
```

to guarantee presentation grouped by customer and ordered by recency.

## 8. Finding the Highest-Amount Order per Customer

`LATERAL` is not limited to timestamps. Suppose you want the **highest-value order** for each customer, breaking amount ties by picking the smallest order ID.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    expensive.order_id,
    expensive.amount
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.amount
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.amount DESC, o.order_id ASC
    LIMIT 1
) AS expensive ON TRUE
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_id | amount |
| ---: | --- | ---: | ---: |
| 1 | An | 101 | 1200000 |
| 2 | Bình | 105 | 900000 |
| 3 | Chi | 106 | 100000 |
| 4 | Dung | `NULL` | `NULL` |

Chi's two orders `106` and `107` both have amount `100000`, so `order_id ASC` picks order `106`.

**Important:** "Latest" order and "highest-amount" order are two different requirements; `LATERAL` is just the expression mechanism, while `WHERE` and `ORDER BY` must follow the exact business rule.

## 9. Combining Business Filters Inside LATERAL

For example, retrieve each customer's **most recent paid order**.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    paid.order_id,
    paid.ordered_at,
    paid.amount
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT
        o.order_id,
        o.ordered_at,
        o.amount
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'PAID'
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS paid ON TRUE
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_id | amount |
| ---: | --- | ---: | ---: |
| 1 | An | 101 | 1200000 |
| 2 | Bình | 104 | 700000 |
| 3 | Chi | 106 | 100000 |
| 4 | Dung | `NULL` | `NULL` |

For Bình, orders `103` and `104` share the same timestamp and are both `PAID`; `order_id DESC` selects `104`.

### 9.1. Put the Condition Inside or Outside LATERAL?

Compare these two forms.

**A — Find the most recent paid order:**

```sql
LEFT JOIN LATERAL (
    SELECT o.order_id, o.order_status, o.ordered_at
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'PAID'
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
```

**B — Find the most recent order regardless of status, then keep it only if it is PAID:**

```sql
LEFT JOIN LATERAL (
    SELECT o.order_id, o.order_status, o.ordered_at
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON recent.order_status = 'PAID'
```

The two forms are **not equivalent**:

- For An, A finds order `101` because it is the most recent `PAID` order, even though newer order `102` has status `NEW`.
- For An, B picks order `102` first; because `102` is not `PAID`, the `ON` condition fails, so An is kept with `recent` columns set to `NULL`. B **does not fall back** to order `101`.

When you want to **pick from rows already filtered by status**, place the filter inside the subquery **before `ORDER BY ... LIMIT 1`**.

### 9.2. An Outer WHERE Can Turn a LEFT JOIN Into Match-Only Filtering

```sql
SELECT c.customer_id, recent.order_id
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.order_status
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
WHERE recent.order_status = 'PAID';
```

This `WHERE` drops rows where `recent.order_status` is `NULL` (such as Dung), because `NULL = 'PAID'` does not evaluate to `TRUE`.

If you must **preserve customers without orders**, avoid filtering right-side columns in `WHERE` when doing so eliminates `NULL`-padded left join rows. Place each condition according to whether you mean "filter before picking top N," "filter joined pairs," or "filter final output rows."

## 10. LATERAL Combined with Conditional Aggregation

The right side does not have to return an individual order row. It can return **one summary row** dependent on the customer.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    s.order_count,
    s.total_spend
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS order_count,
        COALESCE(SUM(o.amount), 0) AS total_spend
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
) AS s
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_count | total_spend |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 1500000 |
| 2 | Bình | 3 | 2100000 |
| 3 | Chi | 2 | 200000 |
| 4 | Dung | 0 | 0 |

**Why does Dung still appear under CROSS JOIN LATERAL?**

Because the subquery contains `COUNT(*)` and `SUM(...)` **without `GROUP BY`**. A scalar aggregate query like this always produces **one result row** even when zero source rows match:

- `COUNT(*) = 0`.
- `SUM(amount) = NULL` when there are no values to sum.
- `COALESCE(SUM(amount), 0) = 0`.

`CROSS JOIN LATERAL` only drops a left row when **the right side returns 0 rows**. In this aggregate query, the right side produces **1 row** for Dung, so Dung is kept.

### 10.1. Difference from an Aggregate with GROUP BY

If the subquery adds `GROUP BY o.customer_id`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    s.order_count
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT COUNT(*) AS order_count
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    GROUP BY o.customer_id
) AS s
ORDER BY c.customer_id;
```

Dung **does not appear**, because no order rows exist to form an `o.customer_id` group. The right side returns 0 rows for Dung.

This is a critical pitfall: **whether the left row is kept depends on how many rows the subquery returns**, not merely on whether the keyword `COUNT` appears.

### 10.2. Can Also Be Solved with GROUP BY and LEFT JOIN

Order counting can be written more simply as:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count,
    COALESCE(SUM(o.amount), 0) AS total_spend
FROM customers AS c
LEFT JOIN customer_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

`LATERAL` is not mandatory for every parent-level aggregation. `JOIN + GROUP BY` is often easier to read when you just need straightforward metrics across all customers.

## 11. Chained LATERAL Sources Can Depend on Each Other

A later `LATERAL` source can reference columns produced by earlier sources on the left, including columns produced by a preceding `LATERAL` source.

Example: compute order statistics per customer, then derive a **segment** from total spend.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    s.order_count,
    s.total_spend,
    segment.customer_segment
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS order_count,
        COALESCE(SUM(o.amount), 0) AS total_spend
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
) AS s
CROSS JOIN LATERAL (
    SELECT CASE
        WHEN s.total_spend >= 2000000 THEN 'VIP'
        WHEN s.total_spend > 0 THEN 'ACTIVE'
        ELSE 'NEW'
    END AS customer_segment
) AS segment
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | order_count | total_spend | customer_segment |
| ---: | --- | ---: | ---: | --- |
| 1 | An | 2 | 1500000 | ACTIVE |
| 2 | Bình | 3 | 2100000 | VIP |
| 3 | Chi | 2 | 200000 | ACTIVE |
| 4 | Dung | 0 | 0 | NEW |

The second source `segment` references `s.total_spend` provided by the first `LATERAL` source.

### 11.1. When Should You Chain LATERAL?

This style works nicely when each step has **clear semantics**:

1. Step one computes statistics.
2. Step two derives labels from those statistics.
3. The final projection returns the output.

However, for a very simple `CASE` expression, a CTE or ordinary derived table may be enough. Avoid overusing deeply nested `LATERAL` chains that make the SQL hard to follow.

### 11.2. Left-to-Right Scoping

A `LATERAL` source can use data already exposed by preceding items in the `FROM` scope. It **cannot freely reference an alias defined later to its right**.

Incorrect concept:

```sql
-- Invalid: "next_source" does not yet exist on the left.
SELECT *
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT next_source.some_value
) AS first_source
CROSS JOIN LATERAL (
    SELECT 123 AS some_value
) AS next_source;
```

Valid form:

```sql
SELECT *
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT 123 AS some_value
) AS first_source
CROSS JOIN LATERAL (
    SELECT first_source.some_value * 2 AS doubled_value
) AS next_source;
```

Reference visibility also obeys the join type and scoping rules of your DBMS; in complex queries, use explicit aliases and keep dependencies flowing cleanly from left to right.

## 12. Set-Returning Functions: A Classic Use Case for LATERAL

`LATERAL` applies not only to subqueries; it also fits naturally when calling a **table-valued or set-returning function** with arguments taken from each left-hand row.

PostgreSQL JSONB example:

```sql
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    tags JSONB
);

INSERT INTO products (product_id, product_name, tags)
VALUES
    (1, 'Áo',     '["thời trang", "mùa hè"]'::jsonb),
    (2, 'Sách',   '["giáo dục"]'::jsonb),
    (3, 'Bút',    '[]'::jsonb),
    (4, 'Vở',     NULL);
```

To turn each element in the `tags` array into its own row:

```sql
SELECT
    p.product_id,
    p.product_name,
    tag.value AS tag_name
FROM products AS p
CROSS JOIN LATERAL jsonb_array_elements_text(
    COALESCE(p.tags, '[]'::jsonb)
) AS tag(value)
ORDER BY p.product_id, tag.value;
```

Result:

| product_id | product_name | tag_name |
| ---: | --- | --- |
| 1 | Áo | mùa hè |
| 1 | Áo | thời trang |
| 2 | Sách | giáo dục |

`Bút` has an empty array and `Vở` has `NULL` (replaced with an empty array), so the function returns **0 elements** and `CROSS JOIN LATERAL` excludes those two products.

### 12.1. Preserving Products Without Tags Using LEFT JOIN LATERAL

```sql
SELECT
    p.product_id,
    p.product_name,
    tag.value AS tag_name
FROM products AS p
LEFT JOIN LATERAL jsonb_array_elements_text(
    COALESCE(p.tags, '[]'::jsonb)
) AS tag(value) ON TRUE
ORDER BY p.product_id, tag.value NULLS LAST;
```

The result additionally includes:

| product_id | product_name | tag_name |
| ---: | --- | --- |
| 3 | Bút | `NULL` |
| 4 | Vở | `NULL` |

This applies the exact same **inner versus outer** semantics as finding the latest order per customer.

### 12.2. PostgreSQL Can Implicitly Assume LATERAL for Functions in FROM

When a function takes a column from a preceding source as an argument, PostgreSQL allows omitting the `LATERAL` keyword in many cases:

```sql
-- PostgreSQL: LATERAL can be implicit for table functions.
SELECT p.product_id, tag.value
FROM products AS p
CROSS JOIN jsonb_array_elements_text(
    COALESCE(p.tags, '[]'::jsonb)
) AS tag(value);
```

However, for a **subquery in `FROM`** referencing a preceding source's column, `LATERAL` must be stated explicitly as shown earlier. Do not assume that because functions allow implicit lateral references, derived tables do too.

### 12.3. SQL Server with Table-Valued Functions

SQL Server supports `APPLY` for calling table-valued functions based on a column from the left row. For example, with a comma-separated string column:

```sql
-- SQL Server: assumes dbo.products has an NVARCHAR column tags_csv.
SELECT
    p.product_id,
    tag.value AS tag_name
FROM dbo.products AS p
CROSS APPLY STRING_SPLIT(p.tags_csv, N',') AS tag;
```

`STRING_SPLIT` is a SQL Server-specific function that accepts each product's string and returns the split elements. Output element order **should not be assumed** to match input string position; if order matters, use the ordinal option on supported versions and `ORDER BY` in the outer query.

`OUTER APPLY` can be used to keep products that return zero split elements, padding the right side with `NULL`.

## 13. LATERAL vs. Correlated Scalar Subqueries

Before `LATERAL`/`APPLY` existed, or when queries are very simple, you could use a **correlated scalar subquery** directly in `SELECT`.

Example fetching the latest order ID:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT o.order_id
        FROM customer_orders AS o
        WHERE o.customer_id = c.customer_id
        ORDER BY o.ordered_at DESC, o.order_id DESC
        LIMIT 1
    ) AS latest_order_id
FROM customers AS c
ORDER BY c.customer_id;
```

The result has the same `latest_order_id` column as `LEFT JOIN LATERAL`; Dung gets `NULL`.

### 13.1. Strengths and Limitations

| Criterion | Scalar correlated subquery | LATERAL/APPLY |
| --- | --- | --- |
| Typical placement | An expression in `SELECT` or predicates | Relational table source in `FROM` |
| Return shape | One column, at most one row per expression | Can return multiple columns and multiple rows |
| No matching row | Scalar expression typically returns `NULL` | `CROSS` drops left row; `LEFT/OUTER` keeps with `NULL` right side |
| Need multiple attributes from one order | May require multiple scalar subqueries or workarounds | One subquery returns `order_id`, `ordered_at`, `amount` together |
| Top N (`N > 1`) | Cannot be expressed directly as a single scalar value | Natural: `ORDER BY ... LIMIT N` / `TOP (N)` |

If a scalar subquery returns **more than one row** where a scalar value is expected, it raises a runtime error. `LATERAL` is a **table source**, so returning 0, 1, or many rows is completely valid depending on the join type.

### 13.2. Avoid Duplicating Multiple Similar Scalar Subqueries

For example, wanting both latest order ID and amount:

```sql
-- Can duplicate work: shown for illustration, not recommended.
SELECT
    c.customer_id,
    (SELECT o.order_id
     FROM customer_orders AS o
     WHERE o.customer_id = c.customer_id
     ORDER BY o.ordered_at DESC, o.order_id DESC
     LIMIT 1) AS latest_order_id,
    (SELECT o.amount
     FROM customer_orders AS o
     WHERE o.customer_id = c.customer_id
     ORDER BY o.ordered_at DESC, o.order_id DESC
     LIMIT 1) AS latest_order_amount
FROM customers AS c;
```

Both expressions repeat the same predicate and ordering. A single `LEFT JOIN LATERAL` reads much more cleanly because it retrieves **multiple columns from the same chosen row**:

```sql
SELECT
    c.customer_id,
    recent.order_id AS latest_order_id,
    recent.amount AS latest_order_amount
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.amount
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE;
```

Do not assume two scalar subqueries are **always** slower: optimizers employ various rewrite strategies. However, for **clarity and consistency of columns coming from one selected row**, `LATERAL` is usually preferable.

## 14. LATERAL vs. Window Function ROW_NUMBER

The "latest order per customer" problem can also be solved with window functions.

### 14.1. Assigning Ranks Across the Entire Orders Table

```sql
WITH ranked_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.ordered_at,
        o.amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM customer_orders AS o
)
SELECT
    c.customer_id,
    c.customer_name,
    r.order_id,
    r.ordered_at,
    r.amount
FROM customers AS c
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

The result matches `LEFT JOIN LATERAL ... LIMIT 1`.

**Watch the placement of `r.rn = 1`:** put it in `ON` so customers without orders are preserved. Moving it to `WHERE r.rn = 1` eliminates Dung because the outer-joined row has `r.rn = NULL`.

### 14.2. Comparing the Two Approaches

**LATERAL/APPLY:**

- Starts from each customer in the left source.
- Expresses the per-customer dependent query directly.
- Can use `ORDER BY ... LIMIT 1` to pick just one order.
- Often convenient when **the customer table is filtered down to a small set** and a supporting index exists for per-customer top-N lookup.

**Window function:**

- Computes `ROW_NUMBER()` over orders partitioned by `customer_id`.
- Filters to `rn = 1`.
- Often well suited when processing **all or a large portion** of the orders table and ranking every group.
- Can make multi-level ranking or additional window metrics straightforward.

There is no universal rule that `LATERAL` is always faster than `ROW_NUMBER()` or vice versa. Choose based on outer filters, customer count, order count, available indexes, and execution plans.

### 14.3. Top 2 Using ROW_NUMBER

```sql
WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM customer_orders AS o
)
SELECT
    c.customer_id,
    c.customer_name,
    r.order_id,
    r.rn
FROM customers AS c
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn <= 2
ORDER BY c.customer_id, r.rn NULLS LAST;
```

This retrieves up to two orders per customer while keeping customers with no orders. In PostgreSQL, `NULLS LAST` puts missing ranks in the desired position.

## 15. Be Careful with Plain JOIN Plus MAX

Another common attempt:

```sql
SELECT
    customer_id,
    MAX(ordered_at) AS latest_time
FROM customer_orders
GROUP BY customer_id;
```

This is a valid way to find the **latest timestamp**, but it does not identify **which order** has that timestamp. For Chi, both `106` and `107` share the latest time; for Bình, `MAX(ordered_at)` corresponds to `105`.

If you join back to find orders matching `MAX(ordered_at)`, you may get **multiple orders** for one customer on timestamp ties:

```sql
WITH latest_time AS (
    SELECT customer_id, MAX(ordered_at) AS max_time
    FROM customer_orders
    GROUP BY customer_id
)
SELECT o.customer_id, o.order_id, o.ordered_at
FROM customer_orders AS o
JOIN latest_time AS t
    ON t.customer_id = o.customer_id
   AND t.max_time = o.ordered_at;
```

In our sample data, Chi produces **two rows**. If the business needs **exactly one order**, you must add a tie-breaker — typically via `ROW_NUMBER()` or `LATERAL ... ORDER BY ... LIMIT 1`.

Nor is `MAX(order_id)` automatically equivalent to "latest by `ordered_at`" unless order IDs are guaranteed monotonic with business timestamps. Never swap one sort key for another merely because they happen to align in sample data.

## 16. LATERAL Can Replace Clunky Multi-Step Pipelines

Task: for each customer, show:

1. Latest order ID and timestamp.
2. Total order revenue.
3. Revenue-based segment.

You can write:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    latest.order_id AS latest_order_id,
    latest.ordered_at AS latest_order_at,
    stats.order_count,
    stats.total_spend,
    CASE
        WHEN stats.total_spend >= 2000000 THEN 'VIP'
        WHEN stats.total_spend > 0 THEN 'ACTIVE'
        ELSE 'NEW'
    END AS customer_segment
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id, o.ordered_at
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS latest ON TRUE
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS order_count,
        COALESCE(SUM(o.amount), 0) AS total_spend
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
) AS stats
ORDER BY c.customer_id;
```

Result:

| customer_id | latest_order_id | order_count | total_spend | customer_segment |
| ---: | ---: | ---: | ---: | --- |
| 1 | 102 | 2 | 1500000 | ACTIVE |
| 2 | 105 | 3 | 2100000 | VIP |
| 3 | 107 | 2 | 200000 | ACTIVE |
| 4 | `NULL` | 0 | 0 | NEW |

One `LATERAL` source computes **top 1 order**, another computes **statistics**, and `CASE` uses those statistics to classify the customer.

This structure can be very readable when the application needs multiple per-customer metrics. Note, however, that it logically looks up `customer_orders` **twice** per customer (once for top 1, once for aggregates). On large tables, inspect the execution plan to decide whether an alternative structure is better.

## 17. Correlation Predicates and NULL

In these examples, `customers.customer_id` is a `NOT NULL` primary key and `customer_orders.customer_id` is a `NOT NULL` foreign key. Therefore:

```sql
o.customer_id = c.customer_id
```

has unambiguous behavior.

If a matching column is nullable, `NULL = NULL` **does not yield `TRUE`** in standard SQL logic. A `LATERAL` join using ordinary equality will **not** match rows merely because both columns are `NULL`.

Example:

```sql
-- PostgreSQL: if both columns can be NULL and business rules
-- treat two NULL values as equivalent.
WHERE child.optional_code IS NOT DISTINCT FROM parent.optional_code
```

`IS NOT DISTINCT FROM` is a null-safe comparison in PostgreSQL and other supporting DBMSs. Still, treating two `NULL`s as matching **must reflect an explicit business rule**, never a blind default.

### 17.1. Did NULL Come From Left Join Padding or From Data?

With `LEFT JOIN LATERAL`, a right-side column can be `NULL` because:

1. No right-side row existed, so the left join padded with `NULL`.
2. A right-side row existed, but that specific column happened to store `NULL`.

If you need to know **whether a real right-side row was found**, also project a non-nullable column from the right row, usually its primary key:

```sql
SELECT
    c.customer_id,
    recent.order_id,
    CASE
        WHEN recent.order_id IS NULL THEN 0
        ELSE 1
    END AS has_order
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE;
```

In our sample table, `order_id` is a non-null primary key, so `recent.order_id IS NULL` reliably detects the absence of a match. Checking a nullable column like `notes` could misclassify real orders with empty notes.

## 18. Row Count and Ordering Pitfalls

### 18.1. No LIMIT Means Potentially Multiple Rows per Customer

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT order_id
    FROM customer_orders
    WHERE customer_id = c.customer_id
) AS o
ORDER BY c.customer_id, o.order_id;
```

This produces **seven rows** on the sample data, not four. A customer with three orders produces three rows because `CROSS JOIN LATERAL` joins with **every row** the subquery returns.

**LATERAL does not automatically cap output to one row**. To guarantee at most one row, use `LIMIT 1`/`TOP (1)` or write a subquery structurally limited to one row, such as an ungrouped scalar aggregate.

### 18.2. Inner ORDER BY Present, Outer ORDER BY Missing

```sql
SELECT c.customer_id, recent.order_id
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT o.order_id, o.ordered_at
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 2
) AS recent;
```

The inner `ORDER BY` picks the right two orders per customer, yet **does not guarantee final sort order** across the overall output. When results must appear sorted by customer and timestamp, add an `ORDER BY` at the outermost query.

### 18.3. Outermost LIMIT Caps Total Result Rows Only

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT order_id, ordered_at
    FROM customer_orders
    WHERE customer_id = c.customer_id
    ORDER BY ordered_at DESC, order_id DESC
) AS o
ORDER BY c.customer_id, o.ordered_at DESC, o.order_id DESC
LIMIT 2;
```

This returns at most **two rows across the entire query** (on the sample data, likely An's two orders), not two orders **per** customer. Where you place `LIMIT` changes the semantics completely.

### 18.4. Keep Aliases and Column Qualifications Explicit

Inside `LATERAL`, multiple tables often share names like `customer_id`, `created_at`, or `status`. Write:

```sql
WHERE o.customer_id = c.customer_id
```

rather than omitting aliases, avoiding ambiguity or accidentally comparing a column to itself. Specifically, inside a subquery:

```sql
WHERE customer_id = customer_id
```

may simply compare the inner table's column to itself, breaking correlation with the outer customer table altogether.

## 19. Dialect Differences Across Database Systems

### 19.1. PostgreSQL

PostgreSQL supports `LATERAL` on subqueries and table expressions in `FROM`. Common forms:

```sql
CROSS JOIN LATERAL (
    SELECT ...
    WHERE child.foreign_id = parent.id
    ORDER BY ...
    LIMIT 1
) AS x
```

and:

```sql
LEFT JOIN LATERAL (
    SELECT ...
) AS x ON TRUE
```

PostgreSQL also lets table functions in `FROM` reference columns from preceding sources without always requiring the `LATERAL` keyword.

### 19.2. SQL Server

SQL Server uses:

```sql
CROSS APPLY (
    SELECT TOP (1) ...
    WHERE child.foreign_id = parent.id
    ORDER BY ...
) AS x
```

and:

```sql
OUTER APPLY (
    SELECT TOP (1) ...
    WHERE child.foreign_id = parent.id
    ORDER BY ...
) AS x
```

`CROSS APPLY` acts like an inner lateral join, while `OUTER APPLY` acts like a left outer lateral join. T-SQL also lets you use `APPLY` with many table-valued functions.

### 19.3. Oracle Database

Starting in **12c**, Oracle supports related constructs such as `LATERAL`, `CROSS APPLY`, and `OUTER APPLY`. The same problem can be written as:

```sql
-- Oracle 12c+: example using APPLY syntax
SELECT
    c.customer_id,
    recent.order_id
FROM customers c
OUTER APPLY (
    SELECT o.order_id, o.ordered_at
    FROM customer_orders o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    FETCH FIRST 1 ROW ONLY
) recent
ORDER BY c.customer_id;
```

`FETCH FIRST 1 ROW ONLY` is Oracle's row-limiting syntax supported since 12c. Exact syntax rules and interactions between `LATERAL`, join types, or analytic functions can have version-specific restrictions in Oracle; verify against your target environment before deploying.

### 19.4. MySQL

**MySQL 8.0.14+** supports `LATERAL` for correlated derived tables in `FROM`.

```sql
-- MySQL 8.0.14+
SELECT
    c.customer_id,
    c.customer_name,
    recent.order_id
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
ORDER BY c.customer_id;
```

Older MySQL versions do not support this syntax in the same way. MySQL also has its own scoping rules and derived-table limitations, as well as `JSON_TABLE` which exhibits lateral behavior in supported versions.

Do not assume **MariaDB** and MySQL support `LATERAL` identically or use the same syntax across versions; verify against the actual DBMS.

### 19.5. SQLite

Mainstream SQLite does not provide `LATERAL`/`APPLY` syntax like PostgreSQL/SQL Server in core SQL. For per-group top-1 problems, common options include:

- A correlated scalar subquery in `SELECT` if only one value is needed.
- `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` if the SQLite version supports window functions.
- Appropriate join and aggregation alternatives.

SQLite example using `ROW_NUMBER()`:

```sql
WITH ranked_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM customer_orders AS o
)
SELECT
    c.customer_id,
    c.customer_name,
    r.order_id
FROM customers AS c
LEFT JOIN ranked_orders AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

What matters is understanding the **per-group dependency requirement**, then picking syntax supported by your DBMS; not every engine requires `LATERAL` to solve the problem.

### 19.6. Dialect Summary Table

| DBMS | Common way to express dependent relations | Top-N limit syntax |
| --- | --- | --- |
| PostgreSQL | `JOIN LATERAL`, `CROSS JOIN LATERAL`, `LEFT JOIN LATERAL` | `LIMIT N` or `FETCH FIRST` |
| SQL Server | `CROSS APPLY`, `OUTER APPLY` | `TOP (N)` or `OFFSET/FETCH` |
| Oracle 12c+ | `LATERAL` and `CROSS APPLY`/`OUTER APPLY` | `FETCH FIRST N ROWS ONLY` |
| MySQL 8.0.14+ | `LATERAL` derived table | `LIMIT N` |
| Common SQLite | Scalar subquery, window function, equivalent `JOIN` | `LIMIT N` in the applicable form |

## 20. Performance: Why Can LATERAL Pair So Well with Indexes?

Suppose a system has many orders, yet only needs the latest order for a filtered subset of customers. The query:

```sql
SELECT c.customer_id, recent.order_id
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
WHERE c.customer_id IN (1, 3, 4);
```

can work very efficiently when `customer_orders` has an index:

```sql
-- PostgreSQL: example supporting index for the query.
CREATE INDEX idx_customer_orders_latest
ON customer_orders (
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

### 20.1. Why Does This Index Column Order Make Sense?

The correlation predicate:

```sql
WHERE o.customer_id = c.customer_id
```

searches by `customer_id` first. Then:

```sql
ORDER BY o.ordered_at DESC, o.order_id DESC
LIMIT 1
```

wants the first order in that defined timestamp/ID order.

An index leading with the lookup key `customer_id`, followed by the sort keys, allows the DBMS to retrieve the top matching row(s) directly without resorting all orders for that customer.

**There is no guarantee an index will always be used.** On small tables, few rows, or skewed distributions, the optimizer may pick a sequential scan or another plan. Always check `EXPLAIN` or the relevant execution plan tool.

### 20.2. LATERAL Does Not Guarantee One Fast Seek per Customer at Any Scale

If the outer query reads millions of customers and each triggers an expensive lookup on the right, total cost can be high. A `ROW_NUMBER()` pass over the entire orders table, or a join/aggregation plan, might perform better.

Conversely, if you only need the latest order for a few filtered customers, `LATERAL` backed by the right index is often well worth considering.

### 20.3. The Optimizer Can Transform the Query

`LATERAL` expresses **logical dependency**, without forcing the DBMS into a literal nested loop matching your mental diagram. The DBMS can reuse results, push predicates, or choose different join algorithms whenever semantics are preserved.

Never use the outer table's row count to predict the exact physical execution count of a subquery or function.

### 20.4. Optimize Only After Semantics Are Correct

Verify these questions first:

1. Which column defines the "latest" order?
2. On timestamp ties, which ID wins?
3. Should customers without orders be kept?
4. Do you need top 1 or top N?
5. Should statuses be filtered before picking top N?
6. Can data change between queries?

Once those are answered, evaluate indexes, plans, and data scale.

## 21. Practice Exercises

Exercises use the `customers` and `customer_orders` tables from Section 3 with PostgreSQL syntax unless noted otherwise.

### Exercise 1. Find the Latest Order for Customers Who Have Orders

**Requirement:** Return only customers with at least one order, and one latest order per customer.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    latest.order_id
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS latest
ORDER BY c.customer_id;
```

**Answer:** `(1, An, 102)`, `(2, Bình, 105)`, `(3, Chi, 107)`. Dung is omitted.

### Exercise 2. Keep All Customers

Replace `CROSS JOIN LATERAL` with `LEFT JOIN LATERAL ... ON TRUE`:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    latest.order_id
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS latest ON TRUE
ORDER BY c.customer_id;
```

**Answer:** adds `(4, Dung, NULL)`.

### Exercise 3. Rewrite Using SQL Server OUTER APPLY

**Requirement:** Convert Exercise 2 to T-SQL.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    latest.order_id
FROM dbo.customers AS c
OUTER APPLY (
    SELECT TOP (1) o.order_id
    FROM dbo.customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
) AS latest
ORDER BY c.customer_id;
```

**Answer:** produces the same customer set as Exercise 2 given equivalent data, using `TOP (1)` instead of `LIMIT 1` and `OUTER APPLY` instead of `LEFT JOIN LATERAL`.

### Exercise 4. Get the Two Most Recent Orders per Customer

```sql
SELECT c.customer_id, recent.order_id
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT o.order_id, o.ordered_at
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 2
) AS recent
ORDER BY c.customer_id, recent.ordered_at DESC, recent.order_id DESC;
```

**Answer:**

| customer_id | order_id |
| ---: | ---: |
| 1 | 102 |
| 1 | 101 |
| 2 | 105 |
| 2 | 104 |
| 3 | 107 |
| 3 | 106 |

### Exercise 5. Find the Most Recent Paid Order

```sql
SELECT c.customer_id, recent.order_id
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.order_status = 'PAID'
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
ORDER BY c.customer_id;
```

**Answer:** An `101`; Bình `104`; Chi `106`; Dung `NULL`.

### Exercise 6. Compute Total Spend per Customer

```sql
SELECT
    c.customer_id,
    stats.order_count,
    stats.total_spend
FROM customers AS c
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS order_count,
        COALESCE(SUM(o.amount), 0) AS total_spend
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
) AS stats
ORDER BY c.customer_id;
```

**Answer:** order count and total spend per customer:

- An: `2` and `1500000`.
- Bình: `3` and `2100000`.
- Chi: `2` and `200000`.
- Dung: `0` and `0`.

**Question:** Why does Dung still appear with `CROSS JOIN LATERAL`? Because an aggregate subquery without `GROUP BY` always returns **one row** with `COUNT(*) = 0`.

### Exercise 7. Identify Where to Place Conditions

Consider two requirements:

- **A:** "Find the most recent `PAID` order; if none exists, return `NULL`."
- **B:** "Find the most recent order regardless of status, and display it only if it is `PAID`."

**Answer:**

- A: `WHERE order_status = 'PAID'` **inside** the subquery, before `ORDER BY ... LIMIT 1`.
- B: pick top 1 first, then apply the status condition to that chosen order, e.g., in the `ON` condition of `LEFT JOIN LATERAL`.

For An, A returns `101`, whereas B returns `NULL` on the right side because An's newest order `102` is `NEW`.

### Exercise 8. Create a Has-Order Flag

```sql
SELECT
    c.customer_id,
    CASE
        WHEN recent.order_id IS NULL THEN 0
        ELSE 1
    END AS has_order
FROM customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.ordered_at DESC, o.order_id DESC
    LIMIT 1
) AS recent ON TRUE
ORDER BY c.customer_id;
```

**Answer:** customers 1, 2, 3 have `has_order = 1`; customer 4 has `0`.

### Exercise 9. Compare with ROW_NUMBER

**Requirement:** Rewrite Exercise 2 using a window function.

```sql
WITH ranked AS (
    SELECT
        o.customer_id,
        o.order_id,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.ordered_at DESC, o.order_id DESC
        ) AS rn
    FROM customer_orders AS o
)
SELECT c.customer_id, c.customer_name, r.order_id
FROM customers AS c
LEFT JOIN ranked AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

**Answer:** returns the same row set as Exercise 2. `AND r.rn = 1` belongs in `ON` so customers without orders are preserved.

### Exercise 10. Explain the Scope Error When LATERAL Is Missing

```sql
SELECT c.customer_id, recent.order_id
FROM customers AS c
JOIN (
    SELECT o.order_id
    FROM customer_orders AS o
    WHERE o.customer_id = c.customer_id
    LIMIT 1
) AS recent ON TRUE;
```

**Answer:** In PostgreSQL, derived table `recent` cannot reference `c.customer_id` in this scope unless marked `LATERAL`. Fix it to `JOIN LATERAL (...) AS recent ON TRUE`, and add a deterministic `ORDER BY` if the business rule needs the latest order.

### Exercise 11. Choose a Supporting Index

**Requirement:** Propose an index for querying the latest order by `customer_id`, `ordered_at DESC`, `order_id DESC`.

```sql
CREATE INDEX idx_customer_orders_latest
ON customer_orders (
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

**Explanation:** the leading key supports lookup per customer; the trailing keys match the top-1/top-N sort order. Having an index does not guarantee the optimizer will always choose it.

## 22. Common Mistakes and How to Avoid Them

| Mistake | Why it is wrong | How to handle it |
| --- | --- | --- |
| Putting `LIMIT 1` at the end of a `JOIN` when wanting one order per customer | Caps the **entire result**, not each group | Put `LIMIT 1` inside `LATERAL` or use `ROW_NUMBER()` |
| Forgetting `LATERAL` on a derived table referencing a left alias | Out of scope in PostgreSQL | Add `LATERAL` |
| Using `CROSS JOIN LATERAL` when customers without orders must stay | 0 right-side rows drops the customer | Use `LEFT JOIN LATERAL ... ON TRUE` |
| Using `OUTER APPLY` but putting `WHERE right.status=...` outside | Drops `NULL`-padded left rows | Place the filter inside the subquery or `ON` clause |
| Omitting a tie-breaker key when picking top 1 with duplicate timestamps | Nondeterministic tie selection | `ORDER BY ordered_at DESC, order_id DESC` |
| Assuming an inner `ORDER BY` sorts the final query output | Outer result order is not guaranteed | Add an outer `ORDER BY` |
| Assuming `LATERAL` always returns one row | Right side can return 0, 1, or many rows | Use `LIMIT` or scalar aggregates appropriately |
| Assuming `COUNT(*)` returns 0 rows on no match | Ungrouped aggregate still returns one row with `COUNT=0` | Distinguish subquery row count from `COUNT` value |
| Using `MAX(ordered_at)` to fetch one unique order | Multiple orders can share the latest timestamp | Break ties using a unique key |
| Checking a nullable right-side column to detect a match | The column may be `NULL` even when a row matched | Check a non-nullable key from the right row |
| Writing `CROSS APPLY` verbatim in PostgreSQL | SQL Server dialect syntax | Use `CROSS JOIN LATERAL` |
| Writing `LIMIT` verbatim in SQL Server | T-SQL does not use PostgreSQL `LIMIT` | Use `TOP (N)` |
| Assuming `LATERAL` is always faster than window functions | Cost depends on data size, indexes, and plan | Measure with `EXPLAIN`/execution plans |
| Picking display order while placing `LIMIT` at the wrong nesting level | Changes which subset of rows is selected | Separate subquery selection order from outer presentation order |

## 23. Checklist for Choosing LATERAL or APPLY Properly

A quick decision checklist when you need per-row dependent queries:

1. **Does the right side need columns from the left row?** If yes and you want the right side as a `FROM` source, consider `LATERAL` or `APPLY`.
2. **How many right rows can each left row produce?** The subquery can return 0, 1, or many rows; `LATERAL` does not cap it automatically.
3. **Should unmatched left rows be preserved?** Drop them: `CROSS JOIN LATERAL`/`CROSS APPLY`; keep them: `LEFT JOIN LATERAL ... ON TRUE`/`OUTER APPLY`.
4. **Are you taking top N per group?** Put `ORDER BY ... LIMIT N` or `TOP (N) ... ORDER BY ...` **inside** the dependent query.
5. **Can ties occur?** Add a unique tie-breaker key to make selection deterministic.
6. **Do you need to filter statuses or business conditions?** Decide whether to filter before picking top N or after picking.
7. **Is there a simpler form?** For a single scalar value, a correlated scalar subquery may suffice; for whole-table totals, `GROUP BY`; for multi-group top N, `ROW_NUMBER()` is also a strong option.
8. **What syntax does your DBMS support?** PostgreSQL uses `LATERAL`; SQL Server uses `APPLY`; Oracle supports both forms from supported releases; MySQL requires a version supporting `LATERAL`.
9. **Need performance tuning?** Align indexes with correlation and sort keys, then inspect the execution plan against real data.

**Core principle:** `LATERAL` and `APPLY` turn a right-side query or function into a **data source that can depend on each row from the left side**. `CROSS`/`INNER` drops left rows when the right returns nothing; `LEFT`/`OUTER` preserves left rows and pads with `NULL`. Combined properly with deterministic `ORDER BY`, row limits, and supporting indexes, they provide a natural tool in SQL for **top-N per group**, fetching the latest related record, and expanding per-row data.
