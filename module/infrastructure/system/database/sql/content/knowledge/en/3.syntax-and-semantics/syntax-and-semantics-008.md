# Logical Processing Order of SELECT and How It Differs from Execution Plans

An SQL query is usually **written** starting with `SELECT`, yet to understand its results, learners must picture data being **logically processed** in a different order: identifying data sources, joining tables, filtering rows, grouping, filtering groups, computing output expressions, deduplicating, sorting, and limiting results. When actually running the SQL statement, the database management system (DBMS) also has the freedom to choose a **physical execution plan** that differs from that illustrative sequence in order to save CPU, I/O, memory, and latency.

Three perspectives should be separated from the outset:

| Perspective | Question Answered | Example |
| --- | --- | --- |
| **Syntactic order** | In what order does the programmer write the clauses? | `SELECT → FROM → WHERE → GROUP BY → HAVING → ORDER BY → LIMIT` |
| **Logical processing order** | Which dataset does each clause act upon to determine the result? | `FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → DISTINCT → ORDER BY → LIMIT` |
| **Physical execution plan** | Which algorithms does the DBMS actually use to read, filter, join, aggregate, and sort? | `Index Scan → Hash Join → HashAggregate → Sort → Limit`, or another plan |

**Core point:** logical processing order is a **model explaining query semantics**, not a promise that the DBMS reads every row or evaluates every expression in a rigid step-by-step sequence. Optimizer transformations must preserve SQL semantics, except where the query itself leaves behavior unspecified—such as output order when `ORDER BY` is omitted.

Examples in this lesson use **PostgreSQL** syntax. SQL shares a common standard, yet differences across PostgreSQL, MySQL, SQL Server, Oracle, and other systems can appear in `LIMIT`/`FETCH`/`TOP`, column names allowed in `GROUP BY`/`HAVING`, window functions, plan display formats, and `NULL` sorting rules.

## 1. Why You Cannot Reason from SQL Writing Order

Look at this statement:

~~~sql
SELECT customer_id, COUNT(*) AS number_of_orders
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY number_of_orders DESC;
~~~

If `SELECT` were processed in strict textual order, **`COUNT(*)`** would have to be computed before knowing which table supplies the data, which rows have `status = 'PAID'`, or how rows are grouped by `customer_id`. That interpretation is impossible.

Instead, interpret it as:

1. **FROM** designates the `orders` row set.
2. **WHERE** keeps only rows with status `PAID`.
3. **GROUP BY** partitions the filtered rows by `customer_id`.
4. **HAVING** keeps only groups with at least two rows.
5. **SELECT** produces the two result columns: `customer_id` and order count.
6. **ORDER BY** sorts the result rows by count descending.

This makes it easy to explain why **`WHERE COUNT(*) >= 2`** is invalid in the same `SELECT` block: `WHERE` filters *rows before grouping*, whereas `COUNT(*)` here is an aggregate result over *groups*.

## 2. Common Logical Processing Order Diagram

A typical query:

~~~sql
WITH candidate_orders AS (...)
SELECT DISTINCT expression_1, expression_2, ...
FROM source_a
JOIN source_b ON join_condition
WHERE row_condition
GROUP BY grouping_expression
HAVING group_condition
ORDER BY sort_expression
OFFSET 10 ROWS
FETCH NEXT 20 ROWS ONLY;
~~~

For the clauses involved, you can follow this model:

~~~mermaid
flowchart TD
    A["WITH: name auxiliary queries, if present"] --> B["FROM: build row source"]
    B --> C["JOIN / ON: combine sources and determine matching rows"]
    C --> D["WHERE: filter individual rows"]
    D --> E["GROUP BY: form groups, compute aggregates as needed"]
    E --> F["HAVING: filter groups"]
    F --> G["SELECT expressions and window functions: produce output columns"]
    G --> H["DISTINCT: remove duplicate output rows"]
    H --> I["ORDER BY: sort output order"]
    I --> J["OFFSET / FETCH / LIMIT: choose how many rows to return"]
~~~

| Logical Stage | Target Operated On | Key Outcome |
| --- | --- | --- |
| **WITH**, if present | Defines auxiliary query names (CTEs) | Provides referenceable data sources; not guaranteed to materialize as an intermediate table |
| **FROM / JOIN / ON** | Row sources and join conditions | Combined row set; `LEFT`/`RIGHT`/`FULL JOIN` apply unmatched-row padding rules |
| **WHERE** | Individual rows after `FROM`/`JOIN` | Eliminates rows whose condition does not evaluate to `TRUE` |
| **GROUP BY** | Remaining rows | Forms groups; aggregate functions operate per group |
| **HAVING** | Individual groups after `GROUP BY` | Eliminates groups that do not satisfy the condition |
| **SELECT**, including window functions if present | Remaining rows/groups | Evaluates expressions and projects output columns |
| **DISTINCT**, if present | Output rows | Eliminates duplicate output rows |
| **ORDER BY**, if present | Result rows | Establishes output ordering by sort keys |
| **OFFSET / FETCH / LIMIT**, if present | Ordered results | Skips or limits to the requested number of rows |

This is a **simplified learning model for a single `SELECT` block**. Real statements may include subqueries, set operations (`UNION`/`INTERSECT`/`EXCEPT`), `LATERAL`, `DISTINCT ON`, `GROUPING SETS`, or DBMS-specific extensions, which add semantic layers. Likewise, aggregate and window functions are not guaranteed to compute sequentially at the exact diagram position: the optimizer may relocate, merge, or eliminate computations when transformations remain valid.

Some references treat **WINDOW** as a separate stage between `HAVING` and `SELECT`. A compatible interpretation is: **window functions see the row set after `WHERE`/`GROUP BY`/`HAVING` and are evaluated before `DISTINCT`, outer `ORDER BY`, and `LIMIT`**; their values feed into `SELECT` or `ORDER BY` expressions per DBMS rules.

## 3. End-to-End Example with Practice Data

Suppose there are three customers and seven orders. For a self-contained example, create two temporary tables in a PostgreSQL session:

~~~sql
CREATE TEMP TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES demo_customers(customer_id),
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    created_at DATE NOT NULL
);

INSERT INTO demo_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Binh'),
    (3, 'Chi');

INSERT INTO demo_orders
    (order_id, customer_id, status, total_amount, created_at)
VALUES
    (101, 1, 'PAID',     200.00, DATE '2026-03-01'),
    (102, 1, 'PAID',     150.00, DATE '2026-03-02'),
    (103, 1, 'CANCELED', 900.00, DATE '2026-03-03'),
    (104, 2, 'PAID',     300.00, DATE '2026-03-04'),
    (105, 2, 'PAID',      75.00, DATE '2026-03-05'),
    (106, 3, 'PAID',     120.00, DATE '2026-03-06'),
    (107, 2, 'PENDING',   50.00, DATE '2026-03-07');
~~~

Task: **find the customer with at least two paid orders from 2026-03-01 onward, ranked by total revenue descending, returning only the top customer**.

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM demo_customers AS c
INNER JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= DATE '2026-03-01'
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(*) >= 2
ORDER BY revenue DESC, c.customer_id ASC
LIMIT 1;
~~~

### 3.1. Tracing Rows Through Each Stage

**Step 1 — FROM + INNER JOIN + ON.** Each order matches its customer via `customer_id`. There are 7 combined rows, still including `CANCELED` and `PENDING`. `INNER JOIN` keeps only pairs where the `ON` condition is `TRUE`.

**Step 2 — WHERE.** The `o.status = 'PAID'` and date threshold conditions filter down to 5 rows: 101, 102, 104, 105, 106. Orders 103 and 107 are eliminated before counting and summing.

**Step 3 — GROUP BY.** The five rows are grouped into three groups:

| Customer | PAID Orders in Group | COUNT(*) | SUM(total_amount) |
| --- | --- | ---: | ---: |
| An | 101, 102 | 2 | 350.00 |
| Binh | 104, 105 | 2 | 375.00 |
| Chi | 106 | 1 | 120.00 |

**Step 4 — HAVING.** The condition `COUNT(*) >= 2` retains An and Binh, and eliminates Chi.

**Step 5 — SELECT.** Results are projected under column names `customer_id`, `customer_name`, `paid_order_count`, and `revenue`. `SUM` aggregation applies to the post-`WHERE` groups.

**Step 6 — ORDER BY.** Binh with revenue `375.00` comes before An with `350.00`. The secondary criterion `customer_id ASC` breaks ties if revenues are equal.

**Step 7 — LIMIT.** Only one row remains:

| customer_id | customer_name | paid_order_count | revenue |
| ---: | --- | ---: | ---: |
| 2 | Binh | 2 | 375.00 |

An important point: this sequence is a way to **prove why the result is correct**. You cannot conclude from this example that the DBMS must physically construct all 7 joined rows before applying the `status` filter at runtime.

## 4. FROM, JOIN, ON, and WHERE: Where Are They Similar, and Where Do They Differ?

`FROM` establishes the input set. `JOIN` determines how sources combine; `ON` specifies the join condition. `WHERE` filters the rows produced after the join.

With an **`INNER JOIN`**, a condition on the right-hand table can often be moved equivalently between `ON` and `WHERE`. With an **`OUTER JOIN`**, moving it can change the result because an outer join generates `NULL`-padded rows for unmatched sides.

Suppose you want to show **every customer**, including customers without any `PAID` orders.

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_order_count
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
~~~

The status condition sits inside **`ON`**: customers without `PAID` orders still appear, with `NULL` in `o`'s columns. `COUNT(o.order_id)` counts non-`NULL` values, yielding `0` for customers with no matching orders. **`COUNT(*)`** in this scenario would return `1` because the `NULL`-padded row is still a row produced by `LEFT JOIN`.

If instead you write:

~~~sql
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
~~~

`WHERE` discards rows where `o.status` is `NULL` (the comparison evaluates to `UNKNOWN`). Customers with no `PAID` orders vanish from the result, defeating the purpose of `LEFT JOIN` preserving every customer for this requirement.

In the demo dataset all three customers happen to have `PAID` orders, so to observe the difference clearly, imagine adding a fourth customer with zero orders. Then placing the condition in `ON` vs. `WHERE` produces different results even with identical `SELECT` and `GROUP BY`.

### 4.1. SQL Filters Use Three-Valued Logic

In SQL, a condition can evaluate to **TRUE**, **FALSE**, or **UNKNOWN** (commonly arising from `NULL`). `WHERE` and `HAVING` retain rows/groups only when the condition is `TRUE`.

~~~sql
-- Wrong way to find NULL values:
WHERE some_column = NULL

-- Correct:
WHERE some_column IS NULL
~~~

The expression `NULL = NULL` yields `UNKNOWN`, not `TRUE`. Ignoring three-valued logic when reasoning about `JOIN`, `WHERE`, and `HAVING` easily leads to wrong row counts.

## 5. WHERE, GROUP BY, and HAVING: Rows First, Groups After

These three clauses handle three distinct responsibilities:

| Clause | Purpose | Can Reference Current Group's COUNT/SUM? |
| --- | --- | --- |
| WHERE | Selects qualifying source rows to feed into grouping | No |
| GROUP BY | Defines the grouping keys | Forms the groups |
| HAVING | Selects qualifying groups, typically based on aggregates | Yes |

Example:

~~~sql
SELECT customer_id, SUM(total_amount) AS paid_revenue
FROM demo_orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) >= 300;
~~~

`WHERE` excludes unpaid orders before summing revenue. `HAVING` keeps only **customers whose paid total is at least 300**.

Counter-example:

~~~sql
-- Semantically wrong and invalid in the same SELECT block:
SELECT customer_id, COUNT(*)
FROM demo_orders
WHERE COUNT(*) >= 2
GROUP BY customer_id;
~~~

Moving `COUNT(*)` to `HAVING` makes it valid:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM demo_orders
GROUP BY customer_id
HAVING COUNT(*) >= 2;
~~~

Conditions depending purely on source rows, such as `status = 'PAID'`, generally belong in `WHERE` to state pre-group filtering intent directly. Conditions on aggregates belong in `HAVING`. An optimizer may occasionally push a predicate from `HAVING` into an earlier filter step when equivalence is proven, yet SQL authors should not rely on that optimization to explain query results.

### 5.1. After GROUP BY, Not Every Column Can Be Arbitrarily Selected

In an aggregate query, a source column appearing in the output normally must:

- Be listed in the `GROUP BY` keys;
- Or appear inside an aggregate function such as `COUNT`, `SUM`, `MIN`, `MAX`;
- Or be accepted by the DBMS via a proven functional dependency on the grouping keys (exact capability and rules vary by DBMS).

~~~sql
-- Invalid under standard aggregation semantics:
SELECT customer_id, order_id, COUNT(*)
FROM demo_orders
GROUP BY customer_id;
~~~

Each customer has multiple `order_id`s; SQL has no basis to pick one representative `order_id`. You can add `order_id` to `GROUP BY` if each order should be a group, or use `MIN(order_id)`/`MAX(order_id)` if that matches business intent.

When `GROUP BY` is omitted yet an aggregate function appears in `SELECT`, the entire post-`WHERE` row set is treated as **a single group**. `COUNT(*)` returns `0` if there are no rows; `SUM` over no valid values typically returns `NULL`, so keep the difference between `COUNT` and `SUM` in mind.

### 5.2. Joining Before GROUP BY Can Multiply Figures

If you join `orders` with `order_items` and then compute `SUM(orders.total_amount)`, each order with multiple line items gets summed repeatedly. That is a semantic bug caused by row multiplication after the `JOIN`, not a flaw in `SUM`.

The proper approach is to establish the right **data granularity** (whether one row represents an order, line item, or customer) before aggregating. Pre-aggregate child tables to the matching granularity before joining, or aggregate directly on the appropriate source table; slapping `DISTINCT` onto sums usually hides a modeling mistake.

## 6. SELECT, Aliases, and Reference Scope

`SELECT` produces output columns and can name them with **`AS`**:

~~~sql
SELECT
    customer_id,
    total_amount * 1.10 AS amount_with_fee
FROM demo_orders;
~~~

Because `WHERE` is evaluated logically before `SELECT` aliases exist, PostgreSQL disallows the following:

~~~sql
-- Cannot use a SELECT alias in same-level WHERE:
SELECT
    total_amount * 1.10 AS amount_with_fee
FROM demo_orders
WHERE amount_with_fee >= 300;
~~~

You can repeat the expression or wrap it in a subquery:

~~~sql
SELECT x.order_id, x.amount_with_fee
FROM (
    SELECT
        order_id,
        total_amount * 1.10 AS amount_with_fee
    FROM demo_orders
) AS x
WHERE x.amount_with_fee >= 300;
~~~

In PostgreSQL, **`ORDER BY`** can reference output aliases:

~~~sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM demo_orders
GROUP BY customer_id
ORDER BY revenue DESC;
~~~

Using `SELECT` aliases in `GROUP BY` and `HAVING` varies substantially across DBMSs; some allow certain references while others restrict them. For portable SQL, reference source columns explicitly or repeat the aggregate expression in `HAVING`:

~~~sql
HAVING SUM(total_amount) >= 300
~~~

Logical order is also not a promise that `SELECT` expressions are computed **exactly once**, or that `AND`/`OR` operands execute in textual order. The optimizer can rewrite expressions, simplify predicates, or evaluate them at a different stage when valid. To prevent division by zero, handle invalid data explicitly—such as with `NULLIF(denominator, 0)`—rather than assuming "the left condition definitely runs first."

## 7. Where Do Window Functions Fit?

Aggregate functions like `SUM` with `GROUP BY` **collapse multiple rows into fewer rows**. By contrast, window functions like `ROW_NUMBER`, `RANK`, and `SUM(...) OVER (...)` compute over a window of rows while **preserving each source row**.

Example finding the newest `PAID` order for **each customer**:

~~~sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        total_amount,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM demo_orders
    WHERE status = 'PAID'
)
SELECT
    order_id,
    customer_id,
    total_amount,
    created_at
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id;
~~~

In the inner `SELECT` block:

1. `WHERE` keeps only `PAID` orders.
2. `ROW_NUMBER` numbers rows within each `customer_id` by date descending, then `order_id` descending.
3. `SELECT` outputs `rn` as part of the CTE result set.

In the **outer `SELECT` block**, `rn` is already a column from `ranked_orders`, so `WHERE rn = 1` is valid. You cannot place `WHERE rn = 1` inside the same block where `ROW_NUMBER` is computed, because `WHERE` runs before the window-function stage and cannot see `rn` yet.

Some DBMSs offer a **`QUALIFY`** clause to filter window function results after they are computed. PostgreSQL does not support `QUALIFY` as a general `SELECT` clause; CTEs or subqueries are the standard idiom in PostgreSQL.

Window functions can also operate on **already-grouped results**. Example:

~~~sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue,
    RANK() OVER (
        ORDER BY SUM(total_amount) DESC
    ) AS revenue_rank
FROM demo_orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY revenue_rank, customer_id;
~~~

Here each customer has already been collapsed into one revenue row; `RANK` ranks **the groups**, not the seven original orders.

**`ORDER BY` inside `OVER`** specifies ordering for the window function only. It does not guarantee final display order. For deterministic output order, you still need an **outer `ORDER BY`**.

## 8. DISTINCT, ORDER BY, and LIMIT/FETCH

### 8.1. DISTINCT Deduplicates After Projecting Result Columns

~~~sql
SELECT DISTINCT status
FROM demo_orders;
~~~

The result contains each unique `status` value once. `DISTINCT` inspects output rows formed by `SELECT` expressions; it does not magically infer "pick one newest order per customer."

When applying `SELECT DISTINCT` across multiple columns, a row is considered a duplicate only if **the entire combination of output columns** matches under `DISTINCT` rules. The following query does not limit output to one row per customer:

~~~sql
SELECT DISTINCT customer_id, order_id
FROM demo_orders;
~~~

Because `order_id` is already unique, no rows are removed. PostgreSQL provides `DISTINCT ON` to pick one row per key, yet that is a dialect feature requiring matching `ORDER BY`; do not confuse it with standard `DISTINCT`.

### 8.2. ORDER BY Must Sit at the Query Level Being Sorted

~~~sql
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC;
~~~

This explicitly specifies result ordering. Without an **outermost `ORDER BY`**, the DBMS may return rows in any order; an order observed in one run or matching a primary key is never guaranteed.

Never assume that an `ORDER BY` inside a CTE, view, or subquery preserves ordering for the parent query. A subquery's `ORDER BY` may be needed to pick rows for `LIMIT`/`FETCH` or compute a window function, yet only the **outermost `ORDER BY`** governs final return order.

When multiple rows tie on every `ORDER BY` key, their relative order is undefined. For pagination or top-N queries, add a **unique tie-breaker key** (such as `order_id`) to keep results deterministic when `created_at` values match.

### 8.3. LIMIT Without ORDER BY Does Not Mean "The First Rows"

~~~sql
-- Undefined which three orders will be returned:
SELECT order_id
FROM demo_orders
LIMIT 3;

-- Deterministically selects the three newest orders:
SELECT order_id
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
~~~

In the logical model, `LIMIT`/`FETCH` applies after ordering is established. The optimizer can scan an index in the desired order and **stop early** once three rows are collected, avoiding sorting the entire dataset.

`OFFSET` skips a number of sorted rows before returning results. Large `OFFSET` values can force the DBMS to walk through many rows; for deep pagination, **keyset pagination** using the sort key and the last record from the previous page is often worth considering.

`LIMIT` is common syntax in PostgreSQL and MySQL. Standard SQL uses **`OFFSET ... ROWS FETCH FIRST/NEXT ... ROWS ONLY`**; SQL Server also has `TOP` and `OFFSET`/`FETCH` with its own rules. With `FETCH ... WITH TIES` on engines that support it, returned rows may exceed the limit to include tied rows.

## 9. Logical Order Is Not the Physical Execution Plan

Return to the revenue query in Section 3. Semantically, it performs `JOIN`, then `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, and `LIMIT`. Yet PostgreSQL may choose to:

- Scan **demo_orders** and apply the `PAID`/date filters while reading, prior to performing the `JOIN`;
- Use an index to fetch only potentially matching rows;
- Choose **Hash Join**, **Nested Loop**, or **Merge Join** based on table sizes, data distribution, and indexes;
- Use **HashAggregate** or **GroupAggregate** to group rows;
- Exploit pre-ordered inputs or execute a **Sort**;
- Use a **top-N** heap sort to retrieve a few rows without sorting the entire intermediate result;
- Execute operations in batches or in parallel if supported by the engine and plan.

These choices belong to the **query planner/optimizer**. Algorithms change how execution happens while remaining forbidden from violating the SQL statement's result semantics.

### 9.1. An Illustrative Plan Tree

The tree below merely **simulates operator types you might encounter**, not actual `EXPLAIN` output measured on the demo data:

~~~text
Limit
  Sort (revenue DESC, customer_id ASC)
    HashAggregate (GROUP BY customer_id, customer_name)
      Filter at aggregate level (COUNT(*) >= 2)
        Hash Join (orders.customer_id = customers.customer_id)
          Scan demo_orders (filter status, created_at)
          Scan demo_customers
~~~

In real PostgreSQL plans, a `HAVING` filter often appears as a **Filter** property on the `Aggregate` node rather than a separate child node. The indented layout above lets you trace from the top operator down to the data-feeding scans below.

When reading text plan trees, **child operators feed rows to parent operators**, but do not think of every child finishing 100% before its parent starts. Many operators stream rows one by one (pipelining), whereas `Sort` or certain `Aggregate` modes must accumulate inputs before emitting rows. A `Hash Join` builds a hash table on one side and probes from the other. Real plans can look quite different from the illustrative tree.

### 9.2. Relationship Between Logical Clauses and Execution Operators

| Logical Meaning | Possible PostgreSQL Execution Operators | What to Note |
| --- | --- | --- |
| FROM | Seq Scan, Index Scan, Index Only Scan, Bitmap Heap Scan | Table access method depends on expected row count and data layout |
| JOIN/ON | Nested Loop, Hash Join, Merge Join | One logical join supports multiple physical algorithms |
| WHERE | Scan Filter, Index Cond, Join Filter | Predicates may be pushed down to cut row counts early |
| GROUP BY and aggregates | HashAggregate, GroupAggregate, Partial/Finalize Aggregate | Can aggregate via hashing, sorted streams, or parallel workers |
| HAVING | Filter on Aggregate node | Groups are discarded once required aggregate values are computed |
| SELECT | Projection across nodes, Result when appropriate | Does not require a dedicated `SELECT` plan node |
| DISTINCT | Unique, HashAggregate, or equivalent operator | May exploit existing uniqueness guarantees |
| ORDER BY | Sort, Incremental Sort, or ordered index scan | Not every query with `ORDER BY` needs a `Sort` node |
| LIMIT/FETCH | Limit, top-N sort when appropriate | Can stop reading early when the plan permits |

Operator names in this table are PostgreSQL-specific examples, not a mandatory universal taxonomy across all DBMSs.

### 9.3. Valid Optimizer Transformations

**Predicate pushdown.** The condition `o.status = 'PAID'` in the `WHERE` clause of an `INNER JOIN` can be applied immediately while scanning `demo_orders`, avoiding passing unnecessary rows into the `JOIN`.

**Join reordering.** With multiple `INNER JOIN`s, the DBMS can often join tables in a cheaper order than written in `FROM`. However, `OUTER JOIN`s, `LATERAL`, correlated dependencies, or special expressions can restrict reordering.

**Projection pruning.** If the output needs only `customer_id` and `SUM(total_amount)`, the DBMS can avoid carrying unused columns along.

**Merging or eliminating redundant operators.** Given unique keys or constraints, the optimizer can recognize when `DISTINCT`, `SORT`, or a `JOIN` is unnecessary for the result.

**CTE inlining/materialization.** `WITH` names an auxiliary query—it does not automatically mean running separately and storing the full result; PostgreSQL follows inlining/materialization rules based on CTE properties, reference counts, and `MATERIALIZED`/`NOT MATERIALIZED` hints. Exact rules differ by engine and version.

**`ORDER BY` + `LIMIT` optimization.** With a matching index, the DBMS can read in order and stop after `N` rows; otherwise, it may use a sort or top-N sort. However, when `GROUP BY` and `SUM` are present, the DBMS must still compute all groups that could affect ranking unless another provably safe transformation applies.

### 9.4. Reorderings That Produce Wrong Results

Learners sometimes assume that because the optimizer "reorders" work, they can swap clauses around freely themselves. That is false.

| Change | Why Is It Not Equivalent? |
| --- | --- |
| Moving `LIMIT 1` before `ORDER BY revenue DESC` | Picks an arbitrary customer before finding the highest-revenue customer |
| Moving `o.status = 'PAID'` from `ON` to `WHERE` in a `LEFT JOIN` keeping all customers | Eliminates customers who have no `PAID` orders |
| Putting `SUM(total_amount) >= 300` in same-block `WHERE` | `WHERE` does not filter on group aggregates |
| Pushing `HAVING COUNT(*) >= 2` down to a per-row check | Individual rows lack group row-count information |
| Summing orders before/after joining a line-item table without checking granularity | Duplicates order totals across line items |
| Using `DISTINCT` to pick "one newest order per customer" | `DISTINCT` knows nothing about "newest" without ranking/selection logic |

The optimizer may only apply transformations that preserve all meaningful properties of the query. When `NULL`s, duplicates, `OUTER JOIN`s, `LIMIT`, or order dependencies are involved, proving equivalence requires extra care.

## 10. Using EXPLAIN to Inspect Execution Plans

In PostgreSQL, `EXPLAIN` displays the plan the optimizer expects to run:

~~~sql
EXPLAIN
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.created_at >= DATE '2026-03-01'
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(*) >= 2
ORDER BY revenue DESC, c.customer_id
LIMIT 1;
~~~

Plain `EXPLAIN` shows the **estimated** plan without executing the `SELECT` query. In PostgreSQL, you can also run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM demo_orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

With `ANALYZE`, PostgreSQL **actually executes the query** to gather timings and processed row counts; `BUFFERS` adds shared/local buffer access and related I/O metrics. Run it only in appropriate environments and datasets. If `EXPLAIN ANALYZE` is run on `UPDATE`/`DELETE`/`INSERT`, those mutations will execute too; never run it carelessly against production data. Even `SELECT` can consume heavy resources or trigger functions with side effects if the query calls them.

### 10.1. What to Read in a Plan?

Key fields worth inspecting:

| Property | Analytical Meaning |
| --- | --- |
| Node type | How did the DBMS choose to scan, join, aggregate, or sort? |
| `cost` and `estimated rows` | Planner's estimated cost and row count; cost is in relative units, not milliseconds |
| `actual time` and `actual rows` | Runtime measurements collected with `ANALYZE` |
| `loops` | Number of times the node executed; high loop counts can amplify cost |
| `Filter` / `Index Cond` / `Join Filter` | Where in the plan is each condition applied? |
| `Rows Removed by Filter` | How many rows failed the condition at that node? |
| `Buffers` | Data access via shared/local/temp buffers, helping spot memory and I/O pressure |
| `Sort Method`, `Disk`, `Memory` | Sorting algorithm and signs of disk spill if reported |

Seeing a `Seq Scan` does not automatically mean "missing index." On tiny tables like the demo dataset, scanning the whole table is often the cheapest option. An index may also be skipped when a predicate is not selective or statistics show an index scan costs more.

**Comparing estimated rows against actual rows** is a critical starting point: large discrepancies can cause the DBMS to pick a suboptimal join method, memory allocation, or join order. Investigate table statistics, data skew, column correlations, and actual parameter values.

### 10.2. Why Can the Same SQL Statement Have Different Plans?

- **Scale:** a 7-row table and a 70-million-row table usually warrant different access strategies.
- **Indexes:** adding or dropping an index changes available access paths.
- **Statistics:** freshly loaded data, skewed distributions, or stale statistics distort estimates.
- **Parameter values:** filtering a rare `customer_id` differs from a `customer_id` with millions of orders; generic plans and custom plans can differ.
- **Environment conditions:** planner settings, memory, parallelism, storage speed, concurrent load, and DBMS version.
- **Fetch goal:** `LIMIT 10` differs from reading the full result set; presence or absence of `ORDER BY` can shift index choices.

An execution plan is the product of **query + schema/indexes + statistics + parameters + configuration + runtime conditions**. There is no single "fixed execution order" across all SQL `SELECT` queries.

## 11. When Is the Logical Model Useful, and When Should You Check the Plan?

| Situation | Check with Logical Order | Check with Execution Plan |
| --- | --- | --- |
| Total revenue is unexpectedly high | Did a `JOIN` duplicate rows before `SUM`? Did `WHERE` filter `status` properly? | Which `JOIN` multiplied rows, and what are actual row counts per node? |
| A customer vanished | Did `WHERE` eliminate `NULL`-padded rows from a `LEFT JOIN`? | Where are `Filter`/`Join Filter` applied, and is outer-join semantics preserved? |
| Alias reported as "does not exist" | Was a `SELECT` alias misused in same-block `WHERE`? | No `EXPLAIN` needed if the query fails parsing/semantic analysis |
| History page is intermittently slow or inconsistent | Does `LIMIT` have an `ORDER BY` with deterministic tie-breakers? | Which index or sort is used, and does concurrency/load affect latency? |
| Query is valid but slow | Did you filter before grouping? Are extra rows/columns fetched? | Check scans, joins, sorts, aggregates, misestimates, buffers/I/O, and timings |
| A count returns `1` instead of `0` | Is `COUNT(*)` counting a `NULL`-padded row from `LEFT JOIN`? | The plan only confirms operators; the root cause is `COUNT` semantics |

An effective diagnostic workflow:

1. **Confirm the business question:** which orders count, what dimensions are grouped, and should unmatched records stay?
2. **Trace the SQL through the logical pipeline:** track the row set after `FROM`/`JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, `DISTINCT`, and `ORDER`/`LIMIT`.
3. **Test boundary cases:** `NULL`s, multiple child rows, tied sort values, empty groups, and unmatched `JOIN` rows.
4. **Once results are correct, inspect the plan:** use `EXPLAIN` and measurements on representative data.
5. **Optimize with measurement:** tune queries, indexes, statistics, or data models, then compare real latency and read/write cost.

## 12. Practice Scenarios

### Scenario A — Filter Before or After Grouping?

Write two queries on `demo_orders`: (1) count `PAID` orders per customer; (2) find customers with two or more `PAID` orders. Explain why `status = 'PAID'` belongs in `WHERE` while `COUNT(*) >= 2` belongs in `HAVING`.

Hint: the first query uses `WHERE` + `GROUP BY`; the second adds `HAVING COUNT(*) >= 2`. Never place `COUNT(*)` inside `WHERE`.

### Scenario B — Customer Who Has Never Placed an Order

Add a new customer with zero rows in `demo_orders`. Compare two `LEFT JOIN` queries: `status = 'PAID'` placed in `ON` vs. in `WHERE`. Predict whether the new customer appears, and why `COUNT(o.order_id)` differs from `COUNT(*)` when `o`'s columns are `NULL`-padded.

### Scenario C — Selecting the Newest Order

Each customer has multiple orders, potentially with tied `created_at` dates. Write a query returning the single newest `PAID` order per customer. Distinguish:

- `ORDER BY` inside `ROW_NUMBER() OVER (...)`, used to order within each customer partition;
- `WHERE rn = 1` in the outer query;
- The outermost `ORDER BY`, used to sort the returned results.

### Scenario D — Same Logical SQL, Different Plans

Suppose `demo_orders` grows to 10 million rows. Run a query fetching the 20 most recent orders for a `customer_id`. Propose a candidate index and describe two possible plans: scanning then sorting, or scanning an index matching the predicate and order. What should you inspect in `EXPLAIN (ANALYZE, BUFFERS)` to decide?

Candidate index example in PostgreSQL:

~~~sql
CREATE INDEX idx_demo_orders_customer_created_id
ON demo_orders (customer_id, created_at DESC, order_id DESC);
~~~

Evaluate on a sufficiently large, representative dataset. Having an index does not guarantee the planner will always pick it; indexes also add storage and write-maintenance overhead.

### Scenario E — Mistake with LIMIT

Do these two queries have the same meaning?

~~~sql
-- Query 1: get the 10 newest orders across the system.
SELECT order_id, created_at
FROM demo_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 10;

-- Query 2: pick up to 10 orders before sorting them.
SELECT order_id, created_at
FROM (
    SELECT order_id, created_at
    FROM demo_orders
    LIMIT 10
) AS chosen_orders
ORDER BY created_at DESC, order_id DESC;
~~~

Not equivalent. In Query 2, the inner 10-row subset is selected **without `ORDER BY`**, so it does not determine the 10 newest orders; the outer `ORDER BY` merely sorts whatever 10 rows happened to be picked. This is a correctness bug, not just a performance difference.

## 13. Takeaways for Reading and Writing SELECT Accurately

The familiar writing order is:

~~~sql
SELECT ...
FROM ...
JOIN ... ON ...
WHERE ...
GROUP BY ...
HAVING ...
ORDER BY ...
LIMIT ...;
~~~

When reasoning about results, use the logical model:

~~~text
Sources and JOINs
    → filter rows (WHERE)
    → form groups and aggregate (GROUP BY)
    → filter groups (HAVING)
    → output expressions and window functions (SELECT / OVER)
    → deduplicate output (DISTINCT)
    → sort (ORDER BY)
    → paginate / limit (OFFSET, FETCH, LIMIT)
~~~

When explaining **why a query runs fast or slow**, switch to the concrete execution plan: scans, indexes, join algorithms, aggregates, sorts, limits, statistics, and runtime measurements.

**Two complementary perspectives:** logical order ensures the query *returns the right data*, while the execution plan reveals *how the DBMS fetches that data and at what resource cost*. An SQL author who masters semantics avoids `WHERE`/`HAVING`, `LEFT JOIN`, `DISTINCT`, and `LIMIT` bugs; someone who can read `EXPLAIN` knows how to verify and tune performance without altering business results.
