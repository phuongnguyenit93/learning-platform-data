# Ordering in Subqueries, Outer Queries, and Final Results

Consider an SQL query nested across two levels:

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC
) AS ranked_orders;
```

Many people expect the result to be **guaranteed** to appear sorted by descending `total_amount`, because there is an `ORDER BY` inside. That expectation is not a safe rule across all database management systems (DBMSs): **`ORDER BY` inside a subquery does not automatically guarantee the row order returned by the outermost query**.

When the final output must be sorted, place `ORDER BY` at **the query level that produces the final result**. Conversely, `ORDER BY` inside a subquery still plays a crucial role when paired with `LIMIT`, `FETCH FIRST`, or `TOP` to **select the right rows** before the outer query continues processing.

This lesson examines ordering across three scopes: **subquery**, **outer query**, and **final result**, while showing the impact on pagination, `JOIN`, `GROUP BY`, `DISTINCT`, `UNION`, CTEs, and window functions. Primary examples use PostgreSQL; important differences in MySQL, SQLite, SQL Server, and Oracle are noted explicitly.

## 1. Fundamental Principle: SQL Query Results Have No Inherent Order

An SQL table represents a relation in which **physical order or insertion order is not a guaranteed semantic property of query results**. Without an appropriate `ORDER BY` on the outermost query, the DBMS may return rows in various orders, even between two runs of the exact same statement.

Example:

```sql
SELECT order_id, total_amount
FROM sales_order;
```

You cannot assume rows will come back in `order_id` order, insertion order, or index order. During execution, the DBMS can choose table scans, indexes, parallel execution, or revised query plans.

To specify order:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC;
```

Here:

- `total_amount DESC`: sort total amount descending.
- `order_id ASC`: when total amounts tie, sort by ascending order ID.

Adding `order_id`—assuming it is the primary key—makes the ordering rule **fully deterministic** across rows.

### 1.1. Two Distinct Roles of ORDER BY

| `ORDER BY` location | Primary job | Guarantees final display order? |
| --- | --- | --- |
| Outermost `SELECT` query | Sorts rows of the returned result | **Yes**, by declared keys; if keys tie, order among tied rows remains undefined |
| Subquery with `LIMIT`/`FETCH`/`TOP` | Decides which rows are kept during top-N selection | **No**, if the outer query processes further without its own `ORDER BY` |
| Subquery with `ORDER BY` alone, no limit or order-dependent operator | May be accepted or rejected by the DBMS; never rely on it to order outer results | **No** |
| Inside a window function's `OVER (ORDER BY ...)` | Defines logical order to compute row numbers, ranks, or window frames | **No** |
| Inside an ordered aggregate, such as `STRING_AGG(... ORDER BY ...)` | Controls the order in which values are combined into the aggregate | **No** |
| `ORDER BY` after `UNION`/`UNION ALL` | Sorts the result of the entire set operation | **Yes**, when it is the `ORDER BY` of the overall query |

The critical distinction is that **selecting rows based on an order** and **returning rows in an order** are not the same requirement.

### 1.2. Diagram of Ordering Scopes

```mermaid
flowchart TB
    A["Data source: sales_order"] --> B["Subquery"]
    B --> C["ORDER BY amount DESC, id ASC"]
    C --> D["LIMIT 3: select three rows"]
    D --> E["Outer query"]
    E --> F["ORDER BY id DESC"]
    F --> G["Final result: three rows sorted by id DESC"]
```

In this diagram, ordering at `C` decides **which three orders** are selected. Ordering at `F` decides **how those three orders are displayed**.

## 2. Creating a Consistent Sample Dataset

To test the examples, create the `sales_order` table in a sandbox PostgreSQL database:

```sql
CREATE TABLE sales_order (
    order_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(50) NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

INSERT INTO sales_order
    (order_id, customer_name, total_amount, created_at)
VALUES
    (101, 'An',   300.00, '2026-10-01 09:00:00'),
    (102, 'Bình', 100.00, '2026-10-01 09:00:00'),
    (103, 'Chi',  300.00, '2026-10-02 08:00:00'),
    (104, 'Dung', 200.00, '2026-10-02 08:00:00'),
    (105, 'Hà',   500.00, '2026-10-03 10:00:00'),
    (106, 'Lan',  200.00, '2026-10-04 12:00:00'),
    (107, 'Minh', 500.00, '2026-10-05 11:00:00'),
    (108, 'Nhi',  400.00, '2026-10-05 11:00:00');
```

The dataset includes duplicate `total_amount` and `created_at` values to demonstrate **ties**.

The reference table below is listed by `order_id` for readability; this is **not a guarantee of physical table storage order**.

| order_id | customer_name | total_amount | created_at |
| ---: | --- | ---: | --- |
| 101 | An | 300.00 | 2026-10-01 09:00 |
| 102 | Bình | 100.00 | 2026-10-01 09:00 |
| 103 | Chi | 300.00 | 2026-10-02 08:00 |
| 104 | Dung | 200.00 | 2026-10-02 08:00 |
| 105 | Hà | 500.00 | 2026-10-03 10:00 |
| 106 | Lan | 200.00 | 2026-10-04 12:00 |
| 107 | Minh | 500.00 | 2026-10-05 11:00 |
| 108 | Nhi | 400.00 | 2026-10-05 11:00 |

To view rows in descending amount order, run:

```sql
SELECT order_id, customer_name, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC;
```

Result:

| order_id | customer_name | total_amount |
| ---: | --- | ---: |
| 105 | Hà | 500.00 |
| 107 | Minh | 500.00 |
| 108 | Nhi | 400.00 |
| 101 | An | 300.00 |
| 103 | Chi | 300.00 |
| 104 | Dung | 200.00 |
| 106 | Lan | 200.00 |
| 102 | Bình | 100.00 |

This order will be used when analyzing `LIMIT` and pagination.

## 3. Outermost ORDER BY Determines Result Order

### 3.1. A Standard SELECT Query

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE total_amount >= 300
ORDER BY total_amount DESC, order_id ASC;
```

Result:

| order_id | total_amount |
| ---: | ---: |
| 105 | 500.00 |
| 107 | 500.00 |
| 108 | 400.00 |
| 101 | 300.00 |
| 103 | 300.00 |

Here `WHERE` selects orders with total amount 300 or higher, while `ORDER BY` defines the display order of the result.

### 3.2. Outermost ORDER BY Is Needed, Plus a Tie-Breaker for Ties

If you write only:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC;
```

the DBMS returns amounts in descending order, yet **does not guarantee relative order** between the two 500.00 orders or the two 300.00 orders. Row `105` could appear before or after `107` within the 500.00 group.

To give the result a total order on the sample dataset:

```sql
ORDER BY total_amount DESC, order_id ASC
```

Because `order_id` is unique, no two rows tie across the full sort-key list.

### 3.3. Row Order Cannot Be Inferred from SELECT Column Order

```sql
SELECT total_amount, order_id
FROM sales_order
ORDER BY order_id DESC;
```

The output is sorted by `order_id`, **not** by `total_amount` simply because `total_amount` is listed first in `SELECT`. The expression list in `SELECT` determines **the order of result columns**, whereas `ORDER BY` determines **the order of result rows**.

## 4. Subquery ORDER BY Does Not Guarantee Outer Order

### 4.1. Subquery with ORDER BY but No Row Limit

PostgreSQL or MySQL example:

```sql
SELECT q.order_id, q.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
) AS q;
```

The subquery has `ORDER BY`, yet the outer query **does not**. In practice, some execution plans happen to preserve the order while other plans alter it. **There is no guaranteed stability an application can rely on**.

Proper way to write it when the goal is simply sorting the output:

```sql
SELECT q.order_id, q.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
) AS q
ORDER BY q.total_amount DESC, q.order_id ASC;
```

Or more simply:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC;
```

If the subquery has no distinct job such as top-N selection, pre-computation, or grouping, drop it to keep the SQL easier to read.

### 4.2. SQL Server Also Has Syntax Restrictions

In SQL Server (T-SQL), `ORDER BY` inside a derived table, CTE, view, or inline table-valued function is generally **disallowed** unless paired with a supporting construct such as `TOP`, `OFFSET/FETCH`, or corresponding `FOR XML`/`FOR JSON` clauses.

Therefore, an example like:

```sql
-- SQL Server: this form is normally rejected.
SELECT q.order_id
FROM (
    SELECT order_id
    FROM sales_order
    ORDER BY total_amount DESC
) AS q;
```

should not be treated as portable SQL.

Even when adding `TOP` or `OFFSET` to make the statement syntactically valid, sorting inside the derived table **does not guarantee row order in the outermost SELECT**. Add an outer `ORDER BY` when ordered output is required.

### 4.3. Why Can the DBMS Ignore Inner Ordering?

Suppose the outer query performs additional operations:

```sql
SELECT q.total_amount, COUNT(*) AS order_count
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC
) AS q
GROUP BY q.total_amount;
```

The outer query groups rows into amount levels; the order of individual inner rows imposes no requirement on final group order. The optimizer may use a hash/sort aggregation algorithm, change scan order, or discard a sort step unnecessary for query semantics.

To display groups in descending order:

```sql
SELECT q.total_amount, COUNT(*) AS order_count
FROM (
    SELECT order_id, total_amount
    FROM sales_order
) AS q
GROUP BY q.total_amount
ORDER BY q.total_amount DESC;
```

**Rule:** an `ORDER BY` governs output order only when it sits at the query level producing that output; operations outside a subquery can completely alter the observed order.

## 5. Inner ORDER BY with LIMIT: Pick the Right Rows First, Re-Sort Later

This is where an inner `ORDER BY` **is semantically required**: it determines which rows get chosen when limiting row count.

### 5.1. Selecting the Three Highest-Value Orders

On PostgreSQL, MySQL, and SQLite:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

Results are sorted by `total_amount DESC, order_id ASC`:

| order_id | total_amount |
| ---: | ---: |
| 105 | 500.00 |
| 107 | 500.00 |
| 108 | 400.00 |

`ORDER BY` defines the **priority order**, and `LIMIT 3` picks up to three rows.

### 5.2. Putting the Top-3 Query Inside FROM

```sql
SELECT picked.order_id, picked.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked;
```

**The set of rows** received by the outer query is orders `105`, `107`, `108`. However, because the outer query has no `ORDER BY`, **the display order of those three rows is not guaranteed**.

Simply add an outer `ORDER BY` to guarantee output order:

```sql
SELECT picked.order_id, picked.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
ORDER BY picked.order_id DESC;
```

Result:

| order_id | total_amount |
| ---: | ---: |
| 108 | 400.00 |
| 107 | 500.00 |
| 105 | 500.00 |

**Explanation:** the subquery selects **the three highest-value orders**; the outer query displays **those three orders by descending ID**. The outer order does not alter which three orders were selected.

### 5.3. Swapping the Two ORDER BY Positions Changes Meaning

Compare:

**A — Select the three highest-value orders, then sort by descending ID**

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS top_orders
ORDER BY order_id DESC;
```

Selected orders: `105`, `107`, `108`.

**B — Select the three orders with the largest IDs, then sort by descending amount**

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY order_id DESC
    LIMIT 3
) AS recent_ids
ORDER BY total_amount DESC, order_id ASC;
```

B's subquery picks `108`, `107`, `106`. The outer result will be:

| order_id | total_amount |
| ---: | ---: |
| 107 | 500.00 |
| 108 | 400.00 |
| 106 | 200.00 |

Both queries have two `ORDER BY`s and one `LIMIT`, yet **different row sets**. To solve the problem accurately, ask first: “Which rows should be selected?” and only then ask: “In what order should they be displayed?”.

## 6. Ordering When the Outer Query Also Filters Data

Another trap is placing `WHERE` **outside** an already-limited query.

### 6.1. Filter First or Limit First?

**Query A — Select the three largest orders among those with total amount 300 or higher**

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE total_amount >= 300
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

Result: `105`, `107`, `108`.

**Query B — Select the three largest orders table-wide, then keep only those over 450**

```sql
SELECT picked.order_id, picked.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
WHERE picked.total_amount > 450
ORDER BY picked.total_amount DESC, picked.order_id ASC;
```

Result: `105` and `107` — only **two rows**, because the third selected order `108` had total amount 400.

If you genuinely want “up to three orders with total amount over 450”, place the filter **before** applying `LIMIT`:

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE total_amount > 450
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

On the current sample data there are still only two rows, yet on larger datasets the two approaches yield different row sets. To see the difference clearly, change the condition to `order_id <> 107`: filtering **after** top 3 leaves only `105` and `108`; filtering **before** top 3 picks `101` as the next replacement row.

### 6.2. Example Condition Making Both Queries Return Different Sets

**Filter first, take top 3:**

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE order_id <> 107
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
-- Selected: 105, 108, 101.
```

**Take top 3 first, then filter:**

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
WHERE order_id <> 107
ORDER BY total_amount DESC, order_id ASC;
-- Selected: 105, 108.
```

**Filter then limit** produces a different result from **limit then filter**. Subquery scope is part of business semantics.

## 7. WITH/CTE: Does It Preserve Internal Ordering?

A **Common Table Expression (CTE)** declares a named result set at the top of an SQL query:

```sql
WITH high_value_orders AS (
    SELECT order_id, total_amount
    FROM sales_order
    WHERE total_amount >= 300
)
SELECT order_id, total_amount
FROM high_value_orders
ORDER BY total_amount DESC, order_id ASC;
```

The outermost `ORDER BY` is what guarantees the output is sorted by descending amount.

### 7.1. A CTE with ORDER BY but No LIMIT

In PostgreSQL, a CTE like this is syntactically valid:

```sql
WITH sorted_orders AS (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC
)
SELECT order_id, total_amount
FROM sorted_orders;
```

Even though the CTE is named `sorted_orders`, the outer query **has no obligation to preserve that order**. A CTE is not an ordering guarantee for display. The optimizer may inline or materialize CTEs depending on version, settings, and query shape; **materialization does not replace an outer `ORDER BY` either**.

How to write it for deterministic output order:

```sql
WITH source_orders AS (
    SELECT order_id, total_amount
    FROM sales_order
)
SELECT order_id, total_amount
FROM source_orders
ORDER BY total_amount DESC, order_id ASC;
```

### 7.2. CTE Selects Top N, Outer Query Displays by Another Key

```sql
WITH top_three AS (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
)
SELECT order_id, total_amount
FROM top_three
ORDER BY order_id DESC;
```

Here, `ORDER BY` inside the CTE **is required** to choose the three orders; the outermost `ORDER BY` **is required** to display them by descending ID.

In SQL Server, you can use `TOP (3)` inside the CTE and a corresponding outer `ORDER BY`:

```sql
-- SQL Server (T-SQL):
WITH top_three AS (
    SELECT TOP (3) order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
)
SELECT order_id, total_amount
FROM top_three
ORDER BY order_id DESC;
```

Do not copy `LIMIT` into SQL Server or `TOP` into PostgreSQL expecting identical syntax.

### 7.3. Views Have No “Stored Internal Order” Either

A `VIEW` defines a named query. When reading:

```sql
SELECT *
FROM some_view;
```

never rely on an `ORDER BY` hidden inside the view definition to dictate output order. Some DBMSs restrict `ORDER BY` in view definitions; where permitted (for instance paired with `TOP` or `OFFSET`), it still **does not guarantee** the order of a query reading from that view.

For example, the `TOP (100) PERCENT ... ORDER BY ...` trick in SQL Server views **is not a valid way to force outer queries to keep order**; the optimizer can discard sorting that has no semantic effect on the result.

## 8. ORDER BY Inside Window Functions vs. Result ORDER BY

A **window function** uses `OVER (ORDER BY ...)` to compute row numbers, ranks, running totals, or values from preceding/following rows.

Example for PostgreSQL, SQL Server, MySQL 8+, and modern SQLite:

```sql
SELECT
    order_id,
    total_amount,
    ROW_NUMBER() OVER (
        ORDER BY total_amount DESC, order_id ASC
    ) AS position_in_ranking
FROM sales_order;
```

The output contains accurate sequence numbers per `OVER`, yet **you cannot assume rows will be returned in `position_in_ranking` order** if the outer query has no `ORDER BY`.

To display in rank order:

```sql
SELECT
    order_id,
    total_amount,
    ROW_NUMBER() OVER (
        ORDER BY total_amount DESC, order_id ASC
    ) AS position_in_ranking
FROM sales_order
ORDER BY position_in_ranking;
```

Result:

| order_id | total_amount | position_in_ranking |
| ---: | ---: | ---: |
| 105 | 500.00 | 1 |
| 107 | 500.00 | 2 |
| 108 | 400.00 | 3 |
| 101 | 300.00 | 4 |
| 103 | 300.00 | 5 |
| 104 | 200.00 | 6 |
| 106 | 200.00 | 7 |
| 102 | 100.00 | 8 |

### 8.1. Filtering by Rank Using an Outer Query

Window functions generally cannot be filtered directly via `WHERE ROW_NUMBER() ...` in the same `SELECT` level due to SQL evaluation phases. Use a CTE or subquery:

```sql
WITH numbered AS (
    SELECT
        order_id,
        total_amount,
        ROW_NUMBER() OVER (
            ORDER BY total_amount DESC, order_id ASC
        ) AS rn
    FROM sales_order
)
SELECT order_id, total_amount, rn
FROM numbered
WHERE rn <= 3
ORDER BY rn;
```

This returns `105`, `107`, `108` for `rn` 1 through 3.

There are **two independent operations** here:

1. `ORDER BY` inside `OVER` assigns ranks.
2. `ORDER BY rn` in the outer query sorts the displayed rows.

Omitting `ORDER BY rn` still gives the right `rn` values, yet rows may appear out of order.

### 8.2. Do Not Rank with Non-Unique Keys When Deterministic Results Are Needed

```sql
ROW_NUMBER() OVER (ORDER BY total_amount DESC)
```

does not determine whether order `105` or `107` receives rank 1 when both are 500.00. For stable pagination, add a unique tie-breaker:

```sql
ROW_NUMBER() OVER (ORDER BY total_amount DESC, order_id ASC)
```

`ROW_NUMBER()`, `RANK()`, and `DENSE_RANK()` also handle ties differently. If equal-amount orders should **share the same rank**, consider `RANK()` or `DENSE_RANK()`; if you want **strictly N rows in a total order**, `ROW_NUMBER()` with a unique tie-breaker is usually easier to control.

### 8.3. PARTITION BY: Independent Ordering Within Each Group

An example ranking per **order date**:

```sql
SELECT
    order_id,
    created_at,
    total_amount,
    ROW_NUMBER() OVER (
        PARTITION BY CAST(created_at AS DATE)
        ORDER BY total_amount DESC, order_id ASC
    ) AS rank_in_day
FROM sales_order
ORDER BY CAST(created_at AS DATE), rank_in_day;
```

`PARTITION BY` splits rows into daily groups, resetting numbering at 1 in each group. `ORDER BY` inside `OVER` only ranks **within each group**, while the outermost `ORDER BY` sets the display order of dates and rows.

## 9. ORDER BY in UNION, UNION ALL, and Set Operations

When combining results from multiple `SELECT` statements with `UNION` or `UNION ALL`, the branch order **is not the final order**.

Example:

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE order_id IN (101, 103)

UNION ALL

SELECT order_id, total_amount
FROM sales_order
WHERE order_id IN (102, 104)

ORDER BY total_amount DESC, order_id ASC;
```

Result of the entire `UNION ALL`:

| order_id | total_amount |
| ---: | ---: |
| 101 | 300.00 |
| 103 | 300.00 |
| 104 | 200.00 |
| 102 | 100.00 |

The trailing `ORDER BY` applies to **the entire combined result**, not just the second branch. `UNION ALL` retains duplicates if any; `UNION` deduplicates per set semantics while still offering no order guarantee on its own.

### 9.1. To Take Top N per Branch, Limit Inside Each Branch

If the requirement is “take the top two orders from group A and the top two orders from group B, then combine and sort them”, express **each top-N selection** in an independent subquery using syntax allowed by your DBMS.

PostgreSQL example:

```sql
SELECT group_name, order_id, total_amount
FROM (
    SELECT
        'A' AS group_name,
        order_id,
        total_amount
    FROM sales_order
    WHERE order_id <= 104
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 2
) AS group_a

UNION ALL

SELECT group_name, order_id, total_amount
FROM (
    SELECT
        'B' AS group_name,
        order_id,
        total_amount
    FROM sales_order
    WHERE order_id > 104
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 2
) AS group_b

ORDER BY group_name ASC, total_amount DESC, order_id ASC;
```

The two subqueries select top 2 for each group; the final `ORDER BY` sorts **the four combined rows**. Putting `ORDER BY ... LIMIT ...` after `UNION ALL` without scoping would apply `LIMIT` to **the entire union**, not each branch.

### 9.2. Column Rules for ORDER BY After Set Operations

Some DBMSs require sort expressions after `UNION`/`UNION ALL` to reference column names or positions present in the set output; arbitrary expressions may not be supported at that level.

For cleaner, more portable SQL, use explicit column names across branches, or wrap the union in an outer query and sort on its columns.

## 10. Do JOIN, GROUP BY, and DISTINCT Preserve Subquery Order?

### 10.1. JOIN Can Change Row Reading Order

Consider this idea:

```sql
SELECT picked.order_id, picked.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
CROSS JOIN (
    SELECT 'TOP' AS category
) AS tag;
```

The subquery selects three orders `105`, `107`, `108`. The `CROSS JOIN` here attaches a label from a single-row source. In more complex queries, a `JOIN` can alter row processing order or multiply rows per match.

**Never rely on pre-JOIN ordering to display post-JOIN results.** If needed, sort in the outer query:

```sql
SELECT picked.order_id, picked.total_amount, tag.category
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
CROSS JOIN (
    SELECT 'TOP' AS category
) AS tag
ORDER BY picked.total_amount DESC, picked.order_id ASC;
```

### 10.2. GROUP BY Does Not Mean Results Are Sorted by the Grouping Column

```sql
SELECT total_amount, COUNT(*) AS order_count
FROM sales_order
GROUP BY total_amount;
```

Without an outer `ORDER BY`, the order of `total_amount` groups **is not guaranteed**. Regardless of whether the DBMS chooses sort aggregation or hash aggregation, an application should never rely on incidental order.

To show the largest amounts first:

```sql
SELECT total_amount, COUNT(*) AS order_count
FROM sales_order
GROUP BY total_amount
ORDER BY total_amount DESC;
```

### 10.3. DISTINCT Does Not Sort Data Automatically

```sql
SELECT DISTINCT total_amount
FROM sales_order;
```

This produces a deduplicated set of amounts with no order guarantee. To sort:

```sql
SELECT DISTINCT total_amount
FROM sales_order
ORDER BY total_amount DESC;
```

`DISTINCT` may use a sort or hash in its execution plan; never infer output ordering from internal optimization choices.

### 10.4. Ordering Inside an Aggregate Function Is a Separate Scope

In PostgreSQL:

```sql
SELECT
    STRING_AGG(customer_name, ', ' ORDER BY order_id ASC)
        AS customers_by_id
FROM sales_order;
```

`ORDER BY order_id` sits **inside the `STRING_AGG` call**, so it governs the concatenation order of names within **a single string value**. It does not mean that multiple grouped result rows would themselves be sorted by `order_id`.

To sort grouped result rows, add a separate outer `ORDER BY`. Ordered string-aggregation syntax varies across PostgreSQL, MySQL, SQL Server, and Oracle.

## 11. Scalar Subqueries and ORDER BY to Pick One Value

A **scalar subquery** must return at most one row and one column to be used as an expression value. If the goal is “get the highest total amount”, you can use an aggregate function:

```sql
SELECT
    (SELECT MAX(total_amount) FROM sales_order) AS max_amount;
-- 500.00
```

No `ORDER BY` is needed because `MAX` directly expresses the selection rule.

If you want “the ID of the highest-amount order, breaking ties by smallest ID”, use top 1 with an explicit order:

```sql
-- PostgreSQL/MySQL/SQLite:
SELECT (
    SELECT order_id
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 1
) AS highest_value_order_id;
-- 105
```

`ORDER BY` inside the scalar subquery selects **the single returned value**, rather than sorting an outer row set.

In SQL Server, use `TOP (1)`; in Oracle 12c+, use `FETCH FIRST 1 ROW ONLY` per supported syntax.

### 11.1. A Subquery with ORDER BY but No Limit Can Fail as a Scalar

```sql
-- PostgreSQL: can error when used as scalar if multiple rows return.
SELECT (
    SELECT order_id
    FROM sales_order
    ORDER BY total_amount DESC
) AS one_order_id;
```

The subquery returns multiple rows, whereas a scalar slot requires at most one row. `ORDER BY` **does not turn multiple rows into one row**. For top 1, add `LIMIT 1`, `FETCH FIRST 1 ROW ONLY`, or `TOP (1)` depending on the dialect.

## 12. ORDER BY and Pagination with LIMIT/OFFSET

Pagination is where ordering mistakes cause immediate visible bugs: rows can repeat or disappear across pages.

### 12.1. A Non-Unique Order Causes Unstable Pagination

Example:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC
LIMIT 3 OFFSET 0;
```

and:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC
LIMIT 3 OFFSET 3;
```

Both statements sort by descending `total_amount`, yet multiple rows share the same amount. When tied rows are ordered differently across executions, a record can appear on two pages or be skipped.

For stable pagination on **an unchanging data state**, use a total order:

```sql
ORDER BY total_amount DESC, order_id ASC
```

Because `order_id` is unique, every row has an unambiguous position when data does not change.

### 12.2. Offset Pagination with a Total Order

**Page 1 — up to three highest-amount orders:**

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC
LIMIT 3 OFFSET 0;
```

Result: `105`, `107`, `108`.

**Page 2 — skip the first three rows, take the next three:**

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC
LIMIT 3 OFFSET 3;
```

Result: `101`, `103`, `104`.

**Page 3:**

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC
LIMIT 3 OFFSET 6;
```

Result: `106`, `102`.

Summary table:

| Page | Order IDs in sequence |
| --- | --- |
| 1 | 105, 107, 108 |
| 2 | 101, 103, 104 |
| 3 | 106, 102 |

### 12.3. Putting LIMIT in a Subquery and OFFSET in the Outer Query Is Not Normal Pagination

Consider:

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS first_three
ORDER BY total_amount DESC, order_id ASC
LIMIT 3 OFFSET 3;
```

The subquery keeps only **three rows**, and then the outer query skips the first three rows of that set. The result will be **empty**, not page 2 of the base table.

To fetch page 2, place `ORDER BY` + `LIMIT` + `OFFSET` **at the same query level that paginates over the full target set**:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC
LIMIT 3 OFFSET 3;
```

If a business rule specifically asks to select the top 100 first and then paginate inside that top 100, nesting is intentional—just be clear about each limiting clause's scope.

### 12.4. Outermost ORDER BY Does Not Solve Concurrent Modifications

Even when sorting by `(total_amount DESC, order_id ASC)`, OFFSET pages executed **at different times** can still shift if rows are inserted, deleted, or have sort values updated.

For example, if an order of 600 is inserted before the user opens page 2, current row positions shift, so `OFFSET 3` no longer points to the same place in the snapshot seen when opening page 1.

Distinguish:

- **Deterministic order:** within a fixed dataset, every row has an unambiguous position.
- **Stable pages over time:** consecutive queries must either observe consistent snapshot data or use an appropriate pagination strategy.

When multiple pages must reflect the exact same snapshot, use transactions/snapshot mechanisms matching your DBMS isolation level. A unique `ORDER BY` alone does not create a snapshot across separate requests.

## 13. Keyset Pagination: Using Sort Keys to Fetch the Next Page

When datasets are large and users step forward sequentially, **keyset pagination** (*seek pagination*) avoids skipping large row counts like `OFFSET`.

Suppose page 1 under `total_amount DESC, order_id ASC` returns:

| order_id | total_amount |
| ---: | ---: |
| 105 | 500.00 |
| 107 | 500.00 |
| 108 | 400.00 |

The last row on the page is `(total_amount = 400.00, order_id = 108)`. The next page should fetch only rows **coming after** that key tuple in the exact mixed order.

```sql
-- PostgreSQL/MySQL/SQLite:
SELECT order_id, total_amount
FROM sales_order
WHERE total_amount < 400.00
   OR (total_amount = 400.00 AND order_id > 108)
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

Result: `101`, `103`, `104`.

Rule breakdown:

- Under `total_amount DESC`, amounts smaller than 400 come **after**.
- When amounts equal 400, `order_id ASC` puts IDs greater than 108 **after** 108.

When multiple columns share the same direction, tuple comparisons can sometimes be used. Here, however, with **one descending key and one ascending key**, the seek condition must match each key's direction; never use tuple comparison mechanically.

### 13.1. When Can Keyset Pagination Still Shift?

Keyset avoids direct dependence on numeric offsets when new rows are inserted ahead of the cursor. Still, it **does not freeze data automatically**: if an older row's `total_amount` changes or a row is deleted, page results can still shift.

Pick a strategy based on requirements:

- Scrolling a live list while tolerating updates: keyset usually fits well.
- Requiring a fixed dataset across an entire session or report: use snapshots or data versioning.
- Jumping directly to page 50: OFFSET is sometimes simpler to implement, with corresponding cost and stability trade-offs.

Common thread: **both OFFSET and keyset require an exact ordering definition**.

## 14. Tied Rows and WITH TIES

`LIMIT 3` normally takes at most three rows; under a non-unique order, if the third row sits in a tie group, which row from that group gets chosen is undefined without a tie-breaker.

Some DBMSs support **`FETCH FIRST ... WITH TIES`** or `TOP ... WITH TIES` to include extra rows tying with the last row on the `ORDER BY` keys.

PostgreSQL 13+ example:

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC
FETCH FIRST 4 ROWS WITH TIES;
```

The first four positions under `total_amount DESC` cover two 500 orders, one 400 order, and one 300 order. Because another order also has 300, `WITH TIES` returns **five rows**:

| order_id | total_amount |
| ---: | ---: |
| 105 or 107 | 500.00 |
| 107 or 105 | 500.00 |
| 108 | 400.00 |
| 101 or 103 | 300.00 |
| 103 or 101 | 300.00 |

**Order inside each tie group is undefined** when sorting solely by `total_amount`. If you add `order_id` as a tie-breaker in `ORDER BY`, rows no longer tie on **the full key list**, so `WITH TIES` will not retain extra rows.

These are two distinct requirements:

- “Fetch **strictly four rows** with a deterministic selection rule” → add a unique tie-breaker, use standard row limiting.
- “Fetch **the top four positions plus all rows tied with the last rank on amount**” → `WITH TIES` on `total_amount`, allowing more than four rows and sorting within groups outside if needed.

SQL Server uses `TOP (4) WITH TIES ... ORDER BY total_amount DESC`; Oracle provides `FETCH ... WITH TIES` variants depending on version.

## 15. Sorting by Time, NULLs, and Collation Rules

### 15.1. Timestamp Columns Can Have Ties

The sample table has two orders `107` and `108` sharing `created_at = '2026-10-05 11:00:00'`. Writing:

```sql
SELECT order_id, created_at
FROM sales_order
ORDER BY created_at DESC
LIMIT 3;
```

leaves those two same-timestamp orders with no guaranteed relative order. To pick the three newest orders deterministically:

```sql
SELECT order_id, created_at
FROM sales_order
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Result: `108`, `107`, `106`.

If you then need to display those three orders from lowest to highest amount:

```sql
SELECT latest.order_id, latest.total_amount, latest.created_at
FROM (
    SELECT order_id, total_amount, created_at
    FROM sales_order
    ORDER BY created_at DESC, order_id DESC
    LIMIT 3
) AS latest
ORDER BY latest.total_amount ASC, latest.order_id ASC;
```

Result:

| order_id | total_amount |
| ---: | ---: |
| 106 | 200.00 |
| 108 | 400.00 |
| 107 | 500.00 |

Once again: **the subquery selects by time**, while **the outer query presents by amount**.

### 15.2. NULL Placement Differs by DBMS

For a nullable column:

```sql
ORDER BY nullable_value ASC
```

may put `NULL` first or last depending on dialect. PostgreSQL supports:

```sql
ORDER BY nullable_value ASC NULLS LAST
```

When you need near-universal compatibility across DBMSs, use an expression to specify `NULL` placement:

```sql
ORDER BY
    CASE WHEN nullable_value IS NULL THEN 1 ELSE 0 END,
    nullable_value ASC,
    id ASC
```

This puts non-`NULL` values first and `NULL`s last; `id` orders tied values. Always check types and syntax for your specific DBMS.

### 15.3. Collation Affects String Ordering

`ORDER BY customer_name` is also governed by **collation**: rules for case sensitivity, diacritics, and locale. Names like `An`, `Bình`, `Hà`, `Lan` can sort differently across configurations.

For name-based pagination, specify:

1. Which collation or normalization rule is used.
2. A unique secondary key, such as `order_id`, to distinguish identical or collation-equivalent names.
3. For keyset pagination, ensure cursor comparisons use **the exact same collation** as `ORDER BY`, or page boundaries may break.

## 16. Dialect Differences When Selecting Top N in a Subquery

DBMSs differ in row-limiting syntax; keep the roles “select rows with inner order” and “sort output with outer order” clear.

### 16.1. PostgreSQL, MySQL, and SQLite: LIMIT

```sql
SELECT selected.order_id, selected.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS selected
ORDER BY selected.order_id DESC;
```

Here `LIMIT 3` belongs to the subquery. The outer query can add its own `WHERE`, `JOIN`, or `ORDER BY`.

### 16.2. SQL Server: TOP

```sql
SELECT selected.order_id, selected.total_amount
FROM (
    SELECT TOP (3) order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
) AS selected
ORDER BY selected.order_id DESC;
```

`TOP (3)` and `ORDER BY` at the same level decide which three rows are picked. The outer `ORDER BY` re-sorts them. Using `TOP` without an inner `ORDER BY` leaves SQL Server unaware of which “first three rows” business intends.

### 16.3. Oracle 12c+: FETCH FIRST

```sql
SELECT selected.order_id, selected.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    FETCH FIRST 3 ROWS ONLY
) selected
ORDER BY selected.order_id DESC;
```

`FETCH FIRST 3 ROWS ONLY` is supported in Oracle starting in 12c. PostgreSQL also supports `FETCH FIRST` per its syntax; MySQL and SQLite normally use `LIMIT`.

### 16.4. Legacy Oracle: Ordering and ROWNUM

A classic Oracle trap:

```sql
-- Legacy Oracle: NOT how to pick the three highest-amount orders.
SELECT order_id, total_amount
FROM sales_order
WHERE ROWNUM <= 3
ORDER BY total_amount DESC;
```

In legacy Oracle semantics, `ROWNUM` is assigned as rows are fetched; the query above can pick three arbitrary rows first and only then sort those three. It **does not guarantee selecting the table-wide top 3**.

The right pattern puts sorting in a subquery and limits in the outer query:

```sql
-- Traditional Oracle:
SELECT picked.order_id, picked.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
) picked
WHERE ROWNUM <= 3
ORDER BY picked.total_amount DESC, picked.order_id ASC;
```

`ORDER BY` in the subquery defines the order used to select the top 3 in this model; the outermost `ORDER BY` defines the returned output order. On modern Oracle, `FETCH FIRST` is usually clearer and easier to read.

### 16.5. Quick Comparison

| DBMS | Limit top 3 in subquery | Final order |
| --- | --- | --- |
| PostgreSQL | `ORDER BY ... LIMIT 3` or `FETCH FIRST 3 ROWS ONLY` | Outermost SELECT's `ORDER BY` |
| MySQL | `ORDER BY ... LIMIT 3` | Outermost SELECT's `ORDER BY` |
| SQLite | `ORDER BY ... LIMIT 3` | Outermost SELECT's `ORDER BY` |
| SQL Server | `SELECT TOP (3) ... ORDER BY ...` | Outermost SELECT's `ORDER BY` |
| Oracle 12c+ | `ORDER BY ... FETCH FIRST 3 ROWS ONLY` | Outermost SELECT's `ORDER BY` |
| Legacy Oracle | `ORDER BY` in subquery, `ROWNUM <= 3` at limiting level | Outermost `ORDER BY` when output order matters |

**Note:** a query accepted by one DBMS may be rejected by another; SQL Server in particular restricts `ORDER BY` inside CTEs/derived tables unless paired with a qualifying clause.

## 17. ORDER BY Does Not Force Physical Sorting in Exact Written Order

When explaining SQL, people often say “filter rows, sort, then take N rows”. That is a **mental model of logical result semantics**, not a literal prescription for the physical execution plan.

The optimizer may:

- Use a matching sorted index to skip a separate sort step.
- Choose a top-N heapsort algorithm tracking only the leading candidates instead of sorting all rows.
- Execute `JOIN`s or aggregations in ways that do not preserve input order.
- Inline CTEs or rewrite subqueries whenever semantics are preserved.
- Run parallel scans and merge streams; tied rows can shift positions without a tie-breaker.

**What an application should rely on is SQL's ordering contract**, not an incidental layout produced by today's execution plan.

To inspect the cost of `ORDER BY`, `LIMIT`, and indexes, check the query plan using `EXPLAIN` in PostgreSQL or the equivalent tool in your DBMS. A plan without an explicit Sort node does not negate the outermost `ORDER BY`'s guarantee.

## 18. Common Mistakes

| Mistake | Consequence | Proper pattern or understanding |
| --- | --- | --- |
| Believing `ORDER BY` in a derived table always carries outside | Order may change or syntax may fail | Sort in the outermost SELECT |
| Using `LIMIT 3` in a subquery without `ORDER BY` | Chosen three rows are arbitrary | Specify order at the same level as the limit |
| Sorting solely by a duplicate-prone column before `LIMIT/OFFSET` | Ties can scramble pages | Append a unique tie-breaker |
| Changing `ORDER BY` inside top-N as a mere display tweak | Can change **which rows** are selected | Separate selection order from display order |
| Putting `WHERE` outside top-N while expecting full N valid rows | May return fewer than N rows | Decide whether to filter before or after top-N |
| Putting `ORDER BY` in a CTE and omitting outer ORDER BY | Result order is not guaranteed | Put ORDER BY at the final query level |
| Assuming `ROW_NUMBER() OVER (ORDER BY ...)` sorts the output | Ranks are right, yet rows may print out of order | Add outer ORDER BY, e.g. by `rn` |
| Assuming `GROUP BY` or `DISTINCT` sorts the output | Hash vs. sort plans change output order | Add ORDER BY after grouping or DISTINCT |
| Assuming `UNION ALL` keeps branch-1-before-branch-2 order | No overall order guarantee | Put ORDER BY after the entire union |
| Using Oracle `ROWNUM <= N` and `ORDER BY` at the same level | May pick N rows before sorting | Sort in subquery and limit outside, or use FETCH |
| Relying on primary key/index to guess default order | Scan order can change when plan changes | Add outermost ORDER BY |
| Assuming ORDER BY + OFFSET solves all pagination churn | New/updated rows still shift page boundaries | Consider keyset or snapshots per requirements |

## 19. Practice Exercises

Use the `sales_order` table created in Section 2 and predict results before running each query. `LIMIT` queries use PostgreSQL/MySQL/SQLite syntax.

### Exercise 1. Is an Inner ORDER BY Enough?

```sql
SELECT q.order_id, q.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC
) AS q;
```

**Question:** Can you guarantee the outermost result will always appear sorted by descending amount?

**Answer:** No. To guarantee output order, write:

```sql
SELECT q.order_id, q.total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
) AS q
ORDER BY q.total_amount DESC, q.order_id ASC;
```

### Exercise 2. Pick Top 3, Then Reverse Display Order

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
ORDER BY order_id DESC;
```

**Result:** IDs `108`, `107`, `105`.

**Explanation:** inner query selects the top 3 by amount; outer query re-sorts those three rows by descending ID.

### Exercise 3. Changing Inner Query Order

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY order_id DESC
    LIMIT 3
) AS picked
ORDER BY total_amount DESC, order_id ASC;
```

**Result:** `107` (500), `108` (400), `106` (200), because the three largest IDs are `108`, `107`, and `106`.

### Exercise 4. Filter Before vs. Filter After Top N

**A — Filter before:**

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE order_id <> 107
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

**Result A:** `105`, `108`, `101`.

**B — Filter after:**

```sql
SELECT order_id, total_amount
FROM (
    SELECT order_id, total_amount
    FROM sales_order
    ORDER BY total_amount DESC, order_id ASC
    LIMIT 3
) AS picked
WHERE order_id <> 107
ORDER BY total_amount DESC, order_id ASC;
```

**Result B:** `105`, `108`.

**Explanation:** B filters only within the three rows already selected before applying `order_id <> 107`.

### Exercise 5. Compute Rank, Then Display by Rank

```sql
WITH ranked AS (
    SELECT
        order_id,
        total_amount,
        ROW_NUMBER() OVER (
            ORDER BY total_amount DESC, order_id ASC
        ) AS rn
    FROM sales_order
)
SELECT order_id, total_amount, rn
FROM ranked
WHERE rn BETWEEN 3 AND 5
ORDER BY rn;
```

**Result:**

| order_id | total_amount | rn |
| ---: | ---: | ---: |
| 108 | 400.00 | 3 |
| 101 | 300.00 | 4 |
| 103 | 300.00 | 5 |

Fetching ranks 3 through 5 needs no `OFFSET`, yet still needs an outer `ORDER BY` to display rows in rank order.

### Exercise 6. Counting by Amount Level

```sql
SELECT total_amount, COUNT(*) AS number_of_orders
FROM sales_order
GROUP BY total_amount
ORDER BY total_amount DESC;
```

**Expected result:**

| total_amount | number_of_orders |
| ---: | ---: |
| 500.00 | 2 |
| 400.00 | 1 |
| 300.00 | 2 |
| 200.00 | 2 |
| 100.00 | 1 |

Without `ORDER BY total_amount DESC`, never rely on group ordering.

### Exercise 7. Second Page at Three Rows per Page

```sql
SELECT order_id, total_amount
FROM sales_order
ORDER BY total_amount DESC, order_id ASC
LIMIT 3 OFFSET 3;
```

**Result:** `101`, `103`, `104`.

**Follow-up:** Why not just write `ORDER BY total_amount DESC`? Because multiple orders share the same amount, so `order_id` is needed as a tie-breaker to fix positions.

### Exercise 8. Fetching Orders After Page 1's Cursor

Suppose page 1's last row is `(400.00, 108)`. Seek query:

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE total_amount < 400.00
   OR (total_amount = 400.00 AND order_id > 108)
ORDER BY total_amount DESC, order_id ASC
LIMIT 3;
```

**Result:** `101`, `103`, `104`.

### Exercise 9. Fixing the ROWNUM Trap on Legacy Oracle

Statement:

```sql
SELECT order_id, total_amount
FROM sales_order
WHERE ROWNUM <= 3
ORDER BY total_amount DESC;
```

**Question:** Does this guarantee the three highest-amount orders?

**Answer:** No. The query can limit three rows before sorting. Use a subquery sorting by total amount first and limit with `ROWNUM` outside, or use `FETCH FIRST 3 ROWS ONLY` on Oracle 12c+ with proper ordering.

### Exercise 10. How Does Ordering Inside an Aggregate Differ from Outer Result Ordering?

In PostgreSQL:

```sql
SELECT
    CAST(created_at AS DATE) AS sale_day,
    STRING_AGG(customer_name, ', ' ORDER BY order_id) AS customers
FROM sales_order
GROUP BY CAST(created_at AS DATE)
ORDER BY sale_day DESC;
```

**Answer:** `ORDER BY order_id` inside `STRING_AGG` governs the order of names inside **each day's string**. The outermost `ORDER BY sale_day DESC` governs the order of **the daily result rows**. The two `ORDER BY` clauses operate on different scopes.

## 20. Checklist for Designing Multi-Level Queries

Before writing an SQL query with subqueries, CTEs, top N, or pagination, ask yourself:

1. **At which level is the dataset selected?** `WHERE` and `JOIN`/`GROUP BY` at that level determine the input rows.
2. **Is top-N selection needed?** If so, place `ORDER BY` at the same level as `LIMIT`, `FETCH`, or `TOP` to define **which rows** are chosen.
3. **Does the outer query filter, group, join, or aggregate further?** Those operations can change both the row set and observed order.
4. **By which keys must the final result be displayed?** Put `ORDER BY` at the outermost query returning results.
5. **Do the sort keys define a total order?** When limiting or paginating, append a unique tie-breaker if needed.
6. **Can data change between pages?** If yes, evaluate keyset pagination and snapshot consistency per requirements.
7. **Which SQL dialect is running?** PostgreSQL/MySQL/SQLite typically use `LIMIT`; SQL Server uses `TOP` or `OFFSET/FETCH`; modern Oracle supports `FETCH`, whereas legacy Oracle commonly uses `ROWNUM` with a subquery.

**Core principle:** `ORDER BY` inside a subquery helps decide **which rows are selected** when paired with a row limit, or controls the evaluation order of a window/aggregate function. Yet **the row order of the final output must always be specified by the outermost query's `ORDER BY`**. Separating these two purposes and adding stable tie-breakers prevents subtle top-N and pagination bugs.
