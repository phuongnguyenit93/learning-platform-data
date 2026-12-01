# Filtering Window Function Results with an Outer Query or QUALIFY

## 1. The Problem: Ranks Are Computed, How Do We Keep Only the Rows We Need?

Suppose a sales table contains many sales reps across multiple teams. We want the **top two sales reps by sales amount in each team**. The `ROW_NUMBER()` window function can number rows in descending sales order within each team:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) AS rn
FROM sales_reps;
~~~

However, when trying to **keep only rows where `rn <= 2`**, many developers attempt:

~~~sql
-- INVALID in PostgreSQL, SQL Server, MySQL, and standard SQL:
SELECT
    team_code,
    rep_id,
    sales_amount,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) AS rn
FROM sales_reps
WHERE rn <= 2;
~~~

This query fails because **`WHERE` cannot see the result of a window function computed at the same query level**. Even if you replace the alias `rn` with the full `ROW_NUMBER() OVER (...)` expression inside `WHERE`, mainstream DBMSs still disallow window functions in that position.

There are two main solutions:

1. **Outer query**: compute the window function inside a **CTE or derived table**, then filter the resulting column in the outer query's `WHERE` clause. This is the most common and highly portable pattern.
2. **`QUALIFY`**: in DBMSs that support it, write a filter condition evaluated **after the window function stage** right inside the same `SELECT`, serving a role analogous to `HAVING` for grouped results, except for window results.

### Two Patterns to Remember

**Pattern A — CTE + outer WHERE:**

~~~sql
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, sales_amount
FROM ranked
WHERE rn <= 2;
~~~

**Pattern B — QUALIFY in supporting DBMSs:**

~~~sql
SELECT
    team_code,
    rep_id,
    sales_amount
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2;
~~~

Both patterns express the same intent: **rank all reps within each team first, then return only the top two rows per team**. However, do not assume every SQL engine supports the `QUALIFY` keyword, or that `QUALIFY` and an outer query always yield the exact same execution plan.

This lesson uses concrete datasets to examine logical query processing order, both approaches, tie-handling scenarios, filtering before vs. after window evaluation, latest-row-per-group queries, running totals, differences across DBMSs, and common pitfalls.

## 2. First Sample Dataset: Sales by Team

### 2.1. Creating the Table

~~~sql
CREATE TABLE sales_reps (
    rep_id       INTEGER PRIMARY KEY,
    rep_name     VARCHAR(60) NOT NULL,
    team_code    VARCHAR(20) NOT NULL,
    sales_amount DECIMAL(12, 2) NOT NULL,
    rep_status   VARCHAR(20) NOT NULL,
    CONSTRAINT chk_sales_amount
        CHECK (sales_amount >= 0)
);
~~~

Inserting 10 sales reps:

~~~sql
INSERT INTO sales_reps (
    rep_id, rep_name, team_code, sales_amount, rep_status
)
VALUES
    (101, 'An',    'North',   1200.00, 'ACTIVE'),
    (102, 'Binh',  'North',   1100.00, 'INACTIVE'),
    (103, 'Chi',   'North',   1100.00, 'ACTIVE'),
    (104, 'Dung',  'North',    900.00, 'ACTIVE'),
    (201, 'Ha',    'South',   1500.00, 'ACTIVE'),
    (202, 'Lan',   'South',   1200.00, 'ACTIVE'),
    (203, 'Minh',  'South',   1200.00, 'ACTIVE'),
    (204, 'Nam',   'South',    800.00, 'INACTIVE'),
    (301, 'Hoa',   'Central', 1000.00, 'ACTIVE'),
    (302, 'Linh',  'Central',  700.00, 'ACTIVE');
~~~

Data ordered by descending sales amount:

| Team | Rep ID | Name | Sales Amount | Status |
| --- | ---: | --- | ---: | --- |
| North | 101 | An | 1200 | ACTIVE |
| North | 102 | Binh | 1100 | INACTIVE |
| North | 103 | Chi | 1100 | ACTIVE |
| North | 104 | Dung | 900 | ACTIVE |
| South | 201 | Ha | 1500 | ACTIVE |
| South | 202 | Lan | 1200 | ACTIVE |
| South | 203 | Minh | 1200 | ACTIVE |
| South | 204 | Nam | 800 | INACTIVE |
| Central | 301 | Hoa | 1000 | ACTIVE |
| Central | 302 | Linh | 700 | ACTIVE |

The table intentionally includes **tied sales amounts**:

- Binh and Chi both have `1100` in North.
- Lan and Minh both have `1200` in South.
- Two `INACTIVE` reps demonstrate the difference between **filtering before** and **filtering after** ranking.

### 2.2. Ranking Before Filtering

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id ASC
    ) AS rn
FROM sales_reps
ORDER BY team_code, rn;
~~~

Result:

| Team | rep_id | Name | Sales Amount | rn |
| --- | ---: | --- | ---: | ---: |
| Central | 301 | Hoa | 1000 | 1 |
| Central | 302 | Linh | 700 | 2 |
| North | 101 | An | 1200 | 1 |
| North | 102 | Binh | 1100 | 2 |
| North | 103 | Chi | 1100 | 3 |
| North | 104 | Dung | 900 | 4 |
| South | 201 | Ha | 1500 | 1 |
| South | 202 | Lan | 1200 | 2 |
| South | 203 | Minh | 1200 | 3 |
| South | 204 | Nam | 800 | 4 |

`PARTITION BY team_code` tells the engine to **restart numbering from 1 for each team**. `ORDER BY sales_amount DESC` puts higher sales first. `rep_id ASC` breaks ties between reps with equal sales so `ROW_NUMBER` produces deterministic results on unchanged data.

This differs from `RANK`: `ROW_NUMBER()` always assigns a distinct integer to each row, whereas `RANK()` assigns the **same rank** to rows tied across the entire sort key.

## 3. Why Cannot Window Functions Be Filtered Directly in WHERE?

### 3.1. Logical Processing Order of a Query

To understand where window functions fit, use the following **conceptual logical order**:

~~~text
FROM / JOIN / ON
        |
        v
      WHERE               -- Filter source rows
        |
        v
   GROUP BY + aggregate   -- Form groups / aggregates if present
        |
        v
      HAVING              -- Filter aggregated groups
        |
        v
  WINDOW functions        -- ROW_NUMBER, RANK, SUM OVER, ...
        |
        v
      QUALIFY             -- Only in supporting DBMSs
        |
        v
     DISTINCT
        |
        v
     ORDER BY             -- Sort final output
        |
        v
   LIMIT / FETCH / TOP    -- Limit output rows per dialect
~~~

This is a **conceptual model for reasoning about semantics**, not a claim that the physical optimizer literally executes each step in that strict order. The exact evaluation point of `SELECT`/expressions, alias scoping, set operations, and other clauses vary in detail across dialects.

Three decisive points stand out:

1. `WHERE` filters rows **before** window functions are computed within the same query level.
2. `HAVING` filters **groups** after aggregation, **not `ROW_NUMBER` values** at the same level.
3. `QUALIFY`, in systems supporting it, runs **after window functions are computed**, so it can filter on newly calculated ranks.

Invalid example:

~~~sql
-- Error: using a window function inside WHERE.
SELECT rep_id, team_code, sales_amount
FROM sales_reps
WHERE ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2;
~~~

If using an alias:

~~~sql
-- Error: the alias rn cannot be referenced in the same-level WHERE either.
SELECT
    rep_id,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) AS rn
FROM sales_reps
WHERE rn <= 2;
~~~

Different DBMSs report different errors: column `rn` does not exist, window functions are not allowed in `WHERE`, or similar messages. The underlying error is always **filtering at the wrong stage**.

### 3.2. Why Cannot HAVING Replace It Either?

Another attempt:

~~~sql
-- Invalid as a way to filter ROW_NUMBER.
SELECT
    team_code,
    rep_id,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) AS rn
FROM sales_reps
HAVING rn <= 2;
~~~

`HAVING` filters **groups produced by `GROUP BY`/aggregation**. It is not a general-purpose place to filter window results evaluated after the grouping phase. Some systems allow aggregate aliases in `HAVING`, but that does not grant permission to reference window aliases in `HAVING`.

The right pattern is to lift the window output **to an outer query level**, or use `QUALIFY` in supporting systems.

## 4. First Approach: CTE and WHERE in an Outer Query

### 4.1. Common, Readable Pattern

~~~sql
WITH ranked_reps AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id ASC
        ) AS rn
    FROM sales_reps
)
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount
FROM ranked_reps
WHERE rn <= 2
ORDER BY team_code, rn;
~~~

Result:

| Team | rep_id | Name | Sales Amount |
| --- | ---: | --- | ---: |
| Central | 301 | Hoa | 1000 |
| Central | 302 | Linh | 700 |
| North | 101 | An | 1200 |
| North | 102 | Binh | 1100 |
| South | 201 | Ha | 1500 |
| South | 202 | Lan | 1200 |

That gives **6 rows**: at most 2 rows for each of the 3 teams.

Two **logical** steps:

1. `ranked_reps` computes `rn` across **every rep in each team**.
2. The outer query treats `rn` as a **column of the `ranked_reps` source**, making `WHERE rn <= 2` a standard predicate.

`rn` does not have to appear in the final output list, yet it remains usable in the outer query's `WHERE` and `ORDER BY`.

### 4.2. Using a Derived Table Instead of a CTE

The same logic can be written as a subquery in `FROM`:

~~~sql
SELECT
    q.team_code,
    q.rep_id,
    q.rep_name,
    q.sales_amount
FROM (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
) AS q
WHERE q.rn <= 2
ORDER BY q.team_code, q.rn;
~~~

In this pattern:

- The inner query produces a **derived relation** `q`.
- The outer query sees `q.rn` as an ordinary column of `q`.
- `WHERE q.rn <= 2` is valid.

CTEs are usually cleaner with multi-step queries; derived tables work nicely when only a single wrapper layer is needed. **There is no universal rule that a CTE is always faster or slower than a derived table**: optimizers may inline, materialize, or rewrite either depending on version and execution plan.

### 4.3. Why Can rn Be Filtered in the Outer Query?

At the outer query level, the `ROW_NUMBER` calculation **is no longer inside the same `WHERE` expression**. It has become column `rn` of a relational input:

~~~text
sales_reps
    |
    |  SELECT ROW_NUMBER() OVER (...) AS rn
    v
ranked_reps: exposes column rn
    |
    |  WHERE rn <= 2
    v
top 2 rows per team
~~~

This diagram shows **logical scoping and column visibility**. It does not mean the CTE must be persisted as a physical table on disk. If pushing a predicate down would alter window semantics, the DBMS must preserve correctness during plan transformations.

### 4.4. CTEs Remain Useful with Multiple Window Columns

For example, computing both a **row number** and a **tie-preserving rank**:

~~~sql
WITH measured AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn,
        RANK() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC
        ) AS sales_rank
    FROM sales_reps
)
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    rn,
    sales_rank
FROM measured
WHERE sales_rank <= 2
ORDER BY team_code, sales_rank, rep_id;
~~~

Here `rn` and `sales_rank` **intentionally use different `ORDER BY` keys**:

- `ROW_NUMBER` needs `rep_id` as a tie-breaker to assign **a unique sequential number to each row**.
- `RANK` orders only by `sales_amount` so **reps with identical sales receive the same rank**.

Filtering `sales_rank <= 2` can return **more than two rows per team** when second place is tied.

## 5. Second Approach: QUALIFY in Supporting DBMSs

### 5.1. What Is QUALIFY For?

`QUALIFY` is a clause that filters rows based on **window function results** at the same query level. It avoids wrapping a `SELECT` inside a CTE or derived table when you simply want to keep rows matching a rank or window condition.

Example in BigQuery, Snowflake, DuckDB, and other supporting engines/versions:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

The result is still **6 rows** with IDs:

~~~text
Central: 301, 302
North:   101, 102
South:   201, 202
~~~

Here `QUALIFY` evaluates the predicate **after `ROW_NUMBER()` has been computed** over the query's remaining rows.

### 5.2. Can You Declare an Alias and Filter on It in QUALIFY?

Many dialects supporting `QUALIFY` allow referencing a window expression alias defined in the `SELECT` list. Example:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) AS rn
FROM sales_reps
QUALIFY rn <= 2
ORDER BY team_code, rn;
~~~

BigQuery, Snowflake, and DuckDB support alias references here according to each product's scoping rules. However, **alias visibility, name collision handling, and alias usage inside `QUALIFY` are not governed by a single universal contract across every DBMS**. For portability across `QUALIFY` dialects, write the window expression directly inside `QUALIFY`:

~~~sql
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2
~~~

or fall back to the CTE + `WHERE` pattern.

In some engines such as BigQuery, `QUALIFY` requires at least one window function in `SELECT` or inside `QUALIFY` itself. Do not use `QUALIFY` simply to replace an ordinary `WHERE` clause when no window logic is involved.

### 5.3. QUALIFY Is Not Universal SQL Syntax

**Not every DBMS supports the `QUALIFY` keyword.** Known supporting platforms include **BigQuery, Snowflake, DuckDB, Amazon Redshift, Teradata**, and several other analytics engines, depending on version.

In widely used versions of PostgreSQL, MySQL 8.x, SQL Server, and SQLite, default to **CTE/derived table + `WHERE`** instead of copying `QUALIFY` verbatim. For Oracle and newer releases of other DBMSs, check the documentation for the **exact deployed version** before deciding whether `QUALIFY` is available.

Example:

~~~sql
-- Highly portable pattern:
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, sales_amount
FROM ranked
WHERE rn <= 2;
~~~

You do not need `QUALIFY` to solve top-N-per-group queries.

### 5.4. Comparison Table of Both Approaches

| Criterion | Outer Query / CTE | QUALIFY |
| --- | --- | --- |
| Purpose | Filters on window column materialized at inner level | Filters on window expression at the same level |
| Portability | Broad across DBMSs supporting window functions | DBMS/version dependent |
| SQL verbosity | Longer due to two query levels | More concise |
| Reusing intermediate results | Strong; can name multiple CTEs | Best suited for compact single-block filtering |
| Alias scoping | CTE aliases become columns in outer query | Dialect-specific alias scoping rules |
| Performance | Depends on optimizer and plan | Also depends on optimizer and plan |
| Filter placement | `WHERE` at **outer level** | `QUALIFY` at **window function level** |

**Do not conclude that `QUALIFY` is automatically faster than a CTE** just because the text is shorter. Many optimizers compile both forms into identical or very similar plans.

## 6. Top N per Group: ROW_NUMBER vs. RANK and DENSE_RANK

### 6.1. ROW_NUMBER: At Most N Rows per Partition

When the requirement says "**pick at most 2 people per team**", use `ROW_NUMBER()` with an appropriate tie-breaker:

~~~sql
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id ASC
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, rep_name, sales_amount
FROM ranked
WHERE rn <= 2
ORDER BY team_code, rn;
~~~

Each team has at least two members in the sample dataset, so the output returns **exactly 2 rows per team**.

If a team has fewer than 2 people, the query simply returns **as many people as exist** without fabricating rows. If two people tie on sales, `rep_id` resolves order deterministically based on an explicit secondary criterion.

### 6.2. RANK: Keep Tied Rows at the Boundary

If the policy states "**get all reps ranked 1 or 2 in sales, including ties**":

~~~sql
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        RANK() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC
        ) AS sales_rank
    FROM sales_reps
)
SELECT team_code, rep_id, rep_name, sales_amount, sales_rank
FROM ranked
WHERE sales_rank <= 2
ORDER BY team_code, sales_rank, rep_id;
~~~

Result:

| Team | Rep | Sales Amount | sales_rank |
| --- | --- | ---: | ---: |
| Central | Hoa | 1000 | 1 |
| Central | Linh | 700 | 2 |
| North | An | 1200 | 1 |
| North | Binh | 1100 | 2 |
| North | Chi | 1100 | 2 |
| South | Ha | 1500 | 1 |
| South | Lan | 1200 | 2 |
| South | Minh | 1200 | 2 |

Total **8 rows**: North and South each have 3 reps due to ties at rank 2.

Equivalent `QUALIFY` version in supporting engines:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount
FROM sales_reps
QUALIFY RANK() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC
) <= 2
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

### 6.3. DENSE_RANK: Pick Top N Distinct Sales Tiers

`DENSE_RANK()` does not skip rank numbers after ties. In our sample data, North and South have rank 1, rank 2 (tied), and then rank 3 at the lower tier. Thus `DENSE_RANK() <= 2` happens to return the same 8 rows as `RANK() <= 2`.

However, the two functions do not always match. Suppose descending scores are:

~~~text
1200, 1100, 1100, 900, 800

RANK():       1, 2, 2, 4, 5
DENSE_RANK(): 1, 2, 2, 3, 4
~~~

With `<= 3`:

- `RANK() <= 3` keeps only `1200, 1100, 1100`.
- `DENSE_RANK() <= 3` also includes `900`.

Therefore, before writing `WHERE rank_col <= N` or `QUALIFY ... <= N`, clarify whether you want **N people**, **N rank positions with gaps**, or **N distinct value tiers**.

### 6.4. Mistake: Adding a Tie-Breaker to RANK

If you write:

~~~sql
RANK() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id ASC
)
~~~

then because `rep_id` is unique, two reps with equal sales **no longer tie across the full `ORDER BY` key**. They receive different ranks. If business logic requires **ties on equal sales**, include only `sales_amount` (and attributes genuinely defining equality) inside `RANK`'s window.

To sort tied rows deterministically in the final output, place `rep_id` in the **final query `ORDER BY`**, not in the window ordering used to compute the rank.

## 7. Filtering Before vs. After the Window: Same Predicate, Different Result

This is one of the most critical points in the entire lesson.

Suppose the request is: "Get the top two **active** reps by sales in each team." There are two easily confused interpretations:

- **A — Rank only among ACTIVE reps:** exclude INACTIVE reps first, then compute `ROW_NUMBER` over the remaining reps.
- **B — Rank across all reps:** compute `ROW_NUMBER` across everyone, then show only ACTIVE reps who landed in the top two spots.

The two produce **different results**.

### 7.1. Filtering Before ROW_NUMBER

~~~sql
WITH ranked_active AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        rep_status,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
    WHERE rep_status = 'ACTIVE'
)
SELECT team_code, rep_id, rep_name, sales_amount
FROM ranked_active
WHERE rn <= 2
ORDER BY team_code, rn;
~~~

Result:

| Team | Rep | Sales Amount |
| --- | --- | ---: |
| Central | Hoa | 1000 |
| Central | Linh | 700 |
| North | An | 1200 |
| North | Chi | 1100 |
| South | Ha | 1500 |
| South | Lan | 1200 |

In North, INACTIVE Binh is excluded **before ranking**. An takes position 1 and ACTIVE Chi takes position 2.

Equivalent `QUALIFY` pattern:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount
FROM sales_reps
WHERE rep_status = 'ACTIVE'
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

`WHERE` filters to ACTIVE first; `QUALIFY` keeps the top two rows within that filtered population.

### 7.2. Filtering After ROW_NUMBER

~~~sql
WITH ranked_all AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        rep_status,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, rep_name, sales_amount
FROM ranked_all
WHERE rn <= 2
  AND rep_status = 'ACTIVE'
ORDER BY team_code, rn;
~~~

Result:

| Team | Rep | Sales Amount |
| --- | --- | ---: |
| Central | Hoa | 1000 |
| Central | Linh | 700 |
| North | An | 1200 |
| South | Ha | 1500 |
| South | Lan | 1200 |

Total **5 rows**. North keeps only An because Binh held #2 overall across **all reps**, yet Binh is INACTIVE and gets dropped **after** ranking; Chi has `rn = 3` and is not "promoted" to #2.

In engines supporting `QUALIFY`, one way to write this is:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    rep_status
FROM sales_reps
QUALIFY
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) <= 2
    AND rep_status = 'ACTIVE'
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

`rep_status = 'ACTIVE'` inside **`QUALIFY`** applies after ranks have been calculated across INACTIVE reps as well, matching the clause's post-window semantics.

### 7.3. A Filter Can Change the Underlying Calculation Population

Mental model:

~~~text
Approach A — filter before:

sales_reps
   |
WHERE rep_status = 'ACTIVE'
   |
ROW_NUMBER() over ACTIVE reps
   |
keep only rn <= 2


Approach B — filter after:

sales_reps
   |
ROW_NUMBER() over all reps
   |
keep only rn <= 2 and ACTIVE
~~~

The question must specify: **"top within which population?"**

The exact same principle applies to `RANK`, `DENSE_RANK`, `NTILE`, `PERCENT_RANK`, `CUME_DIST`, `LAG`, `LEAD`, and window aggregates. Pre-window filtering changes the rows the function sees; post-window filtering preserves calculations made over the original population.

### 7.4. Does Filtering by Team Differ from Filtering by Status?

If the window uses `PARTITION BY team_code`, then:

~~~sql
WHERE team_code = 'North'
~~~

placed before the window **does not alter rankings within North**, because teams are already independent partitions. It simply discards unnecessary partitions.

By contrast:

~~~sql
WHERE rep_status = 'ACTIVE'
~~~

changes **the rows inside the North partition itself**, which can change the `ROW_NUMBER` values assigned to the remaining reps.

That is why optimizers can safely push predicates **on the entire partition key** below a window operator without changing semantics, whereas arbitrary row filters cannot be pushed down blindly.

## 8. Second Sample Dataset: Finding Each Customer's Latest Order

Top-N per group is one common use case. Another is **fetching the single latest row per key** (*latest row per group*).

### 8.1. Creating the Orders Table

~~~sql
CREATE TABLE orders (
    order_id     INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL,
    ordered_at   TIMESTAMP NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);

INSERT INTO orders (
    order_id, customer_id, ordered_at, order_status, total_amount
)
VALUES
    (501, 1, TIMESTAMP '2026-07-01 09:00:00', 'PAID',       120.00),
    (502, 1, TIMESTAMP '2026-07-03 10:00:00', 'PENDING',    150.00),
    (503, 1, TIMESTAMP '2026-07-03 10:00:00', 'PAID',       200.00),
    (504, 2, TIMESTAMP '2026-07-02 08:00:00', 'PAID',        70.00),
    (505, 2, TIMESTAMP '2026-07-04 08:00:00', 'CANCELLED',   90.00),
    (506, 3, TIMESTAMP '2026-07-01 11:00:00', 'PAID',        40.00),
    (507, 3, TIMESTAMP '2026-07-05 11:00:00', 'PAID',        60.00),
    (508, 4, TIMESTAMP '2026-07-03 16:00:00', 'PENDING',     30.00);
~~~

Each customer has between one and three orders. Customer 1 has two orders sharing `ordered_at`, requiring a **tie-breaker** when picking the latest order.

In this example, `ordered_at` is the timestamp used for sorting; in real systems, make sure **timezones, clock precision, and timestamp origin** are well-defined when recording orders. When two orders share a timestamp, `order_id DESC` here is an illustrative tie-breaker, not a claim that a higher ID always happened later chronologically if IDs are not monotonically time-ordered.

### 8.2. Fetching Exactly One Latest Order per Customer

CTE pattern:

~~~sql
WITH newest_orders AS (
    SELECT
        order_id,
        customer_id,
        ordered_at,
        order_status,
        total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT
    customer_id,
    order_id,
    ordered_at,
    order_status,
    total_amount
FROM newest_orders
WHERE rn = 1
ORDER BY customer_id;
~~~

Result:

| customer_id | order_id | order_status | total_amount |
| ---: | ---: | --- | ---: |
| 1 | 503 | PAID | 200 |
| 2 | 505 | CANCELLED | 90 |
| 3 | 507 | PAID | 60 |
| 4 | 508 | PENDING | 30 |

Customer 1 has two orders at the same timestamp, and `order_id DESC` selects order 503 over 502.

Equivalent `QUALIFY` in supporting systems:

~~~sql
SELECT
    customer_id,
    order_id,
    ordered_at,
    order_status,
    total_amount
FROM orders
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at DESC, order_id DESC
) = 1
ORDER BY customer_id;
~~~

### 8.3. "Latest Paid Order" vs. "Latest Order If It Is Paid"

**Question A: What is each customer's latest PAID order?**

Filter to `PAID` before computing `ROW_NUMBER`:

~~~sql
WITH ranked_paid AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders
    WHERE order_status = 'PAID'
)
SELECT customer_id, order_id, total_amount
FROM ranked_paid
WHERE rn = 1
ORDER BY customer_id;
~~~

Result:

| customer_id | order_id | total_amount |
| ---: | ---: | ---: |
| 1 | 503 | 200 |
| 2 | 504 | 70 |
| 3 | 507 | 60 |

Customer 4 has no PAID orders. Customer 2 gets order 504 because the newer order 505 was excluded upfront for being CANCELLED.

**Question B: Is each customer's latest overall order PAID?**

Determine the latest order across **all statuses**, then filter:

~~~sql
WITH ranked_all AS (
    SELECT
        customer_id,
        order_id,
        order_status,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT customer_id, order_id
FROM ranked_all
WHERE rn = 1
  AND order_status = 'PAID'
ORDER BY customer_id;
~~~

Result includes only:

| customer_id | order_id |
| ---: | ---: |
| 1 | 503 |
| 3 | 507 |

Customer 2 does **not** appear because their latest order is 505 CANCELLED. Customer 4's latest order is PENDING.

A `QUALIFY` version for Question B:

~~~sql
SELECT
    customer_id,
    order_id,
    order_status
FROM orders
QUALIFY
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at DESC, order_id DESC
    ) = 1
    AND order_status = 'PAID'
ORDER BY customer_id;
~~~

**When to use which?** Question A belongs to "pick the latest record from a **pre-filtered valid set**"; Question B belongs to "pick the latest record **across all data**, then check a property of that winning record." Filter placement dictates meaning.

## 9. Filtering Results of Window Aggregates

`ROW_NUMBER`/`RANK` are not the only window outputs you filter on. Aggregates like `SUM(...) OVER (...)`, `AVG(...) OVER (...)`, and `COUNT(...) OVER (...)` are frequently used as filter criteria too.

### 9.1. Finding Reps Outperforming Their Team Average

Example:

~~~sql
WITH measured AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        AVG(sales_amount) OVER (
            PARTITION BY team_code
        ) AS team_avg
    FROM sales_reps
)
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    team_avg
FROM measured
WHERE sales_amount > team_avg
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

Team averages across all reps:

| Team | Total Sales | Headcount | Average |
| --- | ---: | ---: | ---: |
| Central | 1700 | 2 | 850 |
| North | 4300 | 4 | 1075 |
| South | 4700 | 4 | 1175 |

Reps with sales **strictly above their team average**:

| Team | Rep | Sales Amount | team_avg |
| --- | --- | ---: | ---: |
| Central | Hoa | 1000 | 850 |
| North | An | 1200 | 1075 |
| North | Binh | 1100 | 1075 |
| North | Chi | 1100 | 1075 |
| South | Ha | 1500 | 1175 |
| South | Lan | 1200 | 1175 |
| South | Minh | 1200 | 1175 |

Linh, Dung, and Nam are omitted because their sales fall below their respective team averages.

`QUALIFY` pattern in supporting dialects:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount
FROM sales_reps
QUALIFY sales_amount > AVG(sales_amount) OVER (
    PARTITION BY team_code
)
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

`AVG(...) OVER (...)` differs from non-windowed `AVG(...)`: every individual rep row is preserved while attaching the team's average alongside it for comparison.

### 9.2. Filtering ACTIVE First Also Changes the Average

Example:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    AVG(sales_amount) OVER (
        PARTITION BY team_code
    ) AS active_team_avg
FROM sales_reps
WHERE rep_status = 'ACTIVE';
~~~

Here `AVG` only sees `ACTIVE` reps, no longer reflecting the average of the **entire** team. North now has sales 1200, 1100, 900; the average is `3200/3 ≈ 1066.67` instead of 1075.

If the requirement is to show only ACTIVE reps **while still comparing them against the whole-team average**, compute the window first and filter ACTIVE afterward:

~~~sql
WITH team_measures AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        rep_status,
        AVG(sales_amount) OVER (
            PARTITION BY team_code
        ) AS team_avg_all
    FROM sales_reps
)
SELECT *
FROM team_measures
WHERE rep_status = 'ACTIVE'
  AND sales_amount > team_avg_all
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

In engines with `QUALIFY`, you can write:

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount,
    rep_status
FROM sales_reps
QUALIFY
    rep_status = 'ACTIVE'
    AND sales_amount > AVG(sales_amount) OVER (
        PARTITION BY team_code
    );
~~~

The key point is that **`ACTIVE` sits after the window stage**, leaving the population used for the average unchanged.

## 10. Filtering by Running Totals

A common financial reporting scenario:

> For each customer, return orders starting from the point where **cumulative spending exceeds 250**.

Using the `orders` table from section 8. First compute the running total per customer ordered by timestamp/ID:

~~~sql
WITH running AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        total_amount,
        SUM(total_amount) OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at ASC, order_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS running_total
    FROM orders
)
SELECT
    customer_id,
    order_id,
    total_amount,
    running_total
FROM running
WHERE running_total > 250
ORDER BY customer_id, ordered_at, order_id;
~~~

For customer 1, orders in ascending sequence are:

| order_id | total_amount | running_total |
| ---: | ---: | ---: |
| 501 | 120 | 120 |
| 502 | 150 | 270 |
| 503 | 200 | 470 |

Filtering `running_total > 250` across the entire table leaves only **orders 502 and 503** of customer 1. Other customers never exceed 250 cumulatively in the sample data.

`QUALIFY` version:

~~~sql
SELECT
    customer_id,
    order_id,
    ordered_at,
    total_amount
FROM orders
QUALIFY SUM(total_amount) OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at ASC, order_id ASC
    ROWS BETWEEN UNBOUNDED PRECEDING
             AND CURRENT ROW
) > 250
ORDER BY customer_id, ordered_at, order_id;
~~~

### Why Spell Out ROWS Explicitly?

When computing running totals, there are two common frame behaviors:

- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`: accumulates over **physical rows in the defined order**.
- `RANGE ...`: can include all rows **tied on the `ORDER BY` value** in the same frame, depending on syntax and dialect.

Orders 502 and 503 share the same `ordered_at`. Including `order_id` in `ORDER BY` and specifying `ROWS` makes the accumulation unambiguous: 502 is summed before 503 in ascending ID order.

Do not write:

~~~sql
-- Wrong meaning: filters individual order amount, not cumulative total.
WHERE total_amount > 250
~~~

because in this dataset **not a single order** has `total_amount > 250`, even though customer 1's cumulative spending crosses the threshold.

## 11. Filtering Based on LAG or LEAD

`LAG` and `LEAD` compare each row against its predecessor or successor in the **window ordering**. To keep only rows matching a comparison against the previous row, you must also filter **after computing** `LAG`.

Example: find orders whose amount is **larger than the same customer's previous order**:

~~~sql
WITH compared AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        total_amount,
        LAG(total_amount) OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at ASC, order_id ASC
        ) AS previous_amount
    FROM orders
)
SELECT
    customer_id,
    order_id,
    total_amount,
    previous_amount
FROM compared
WHERE total_amount > previous_amount
ORDER BY customer_id, ordered_at, order_id;
~~~

Result:

| customer_id | order_id | total_amount | previous_amount |
| ---: | ---: | ---: | ---: |
| 1 | 502 | 150 | 120 |
| 1 | 503 | 200 | 150 |
| 2 | 505 | 90 | 70 |
| 3 | 507 | 60 | 40 |

Customer 4 has only one order so `LAG` returns `NULL`, and `total_amount > NULL` does not evaluate to `TRUE` in `WHERE`.

In engines with `QUALIFY`:

~~~sql
SELECT
    customer_id,
    order_id,
    ordered_at,
    total_amount
FROM orders
QUALIFY total_amount > LAG(total_amount) OVER (
    PARTITION BY customer_id
    ORDER BY ordered_at ASC, order_id ASC
)
ORDER BY customer_id, ordered_at, order_id;
~~~

Here the query compares **consecutive orders regardless of status**. If you only want to compare consecutive PAID orders, you must filter `order_status = 'PAID'` **before** `LAG`; filtering `PAID` afterward still lets `LAG` look back at an earlier PENDING or CANCELLED order. Two different business rules require different SQL.

## 12. Multi-Stage Windows: When Do You Need Another CTE?

A window function does not make its alias available to **another window function inside the same `SELECT` level** in most DBMSs.

Suppose a requirement has two steps:

1. Compute cumulative spending per customer.
2. Rank rows **by that computed cumulative total**.

Do not nest window functions directly:

~~~sql
-- Invalid pattern in most DBMSs:
SELECT
    order_id,
    RANK() OVER (
        ORDER BY SUM(total_amount) OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at, order_id
        ) DESC
    )
FROM orders;
~~~

A clean approach uses two CTE stages:

~~~sql
WITH running AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        total_amount,
        SUM(total_amount) OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at, order_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS running_total
    FROM orders
),
ranked_running AS (
    SELECT
        customer_id,
        order_id,
        running_total,
        ROW_NUMBER() OVER (
            ORDER BY running_total DESC, customer_id, order_id
        ) AS global_running_rank
    FROM running
)
SELECT
    customer_id,
    order_id,
    running_total,
    global_running_rank
FROM ranked_running
WHERE global_running_rank <= 3
ORDER BY global_running_rank;
~~~

With the sample dataset, the top two values are 470 (order 503) and 270 (order 502) for customer 1; the third is 160 (order 505) for customer 2. The query returns those three rows under the ordering above.

**Why two stages?** Because the second stage needs the **output column of the first window stage** as its input data. `QUALIFY` filters a window computed at the same level, but it is **not** a way to arbitrarily nest one window function inside another.

## 13. GROUP BY, HAVING, WINDOW, and QUALIFY

Sometimes the requirement asks:

> Compute **total sales for each team**, then keep only the **top two teams by total sales**.

Here you must first change the **data granularity** from individual reps to teams before ranking.

### 13.1. Portable Pattern: Aggregate, Rank, Then Filter

~~~sql
WITH team_totals AS (
    SELECT
        team_code,
        SUM(sales_amount) AS total_sales
    FROM sales_reps
    GROUP BY team_code
),
ranked_teams AS (
    SELECT
        team_code,
        total_sales,
        ROW_NUMBER() OVER (
            ORDER BY total_sales DESC, team_code
        ) AS rn
    FROM team_totals
)
SELECT team_code, total_sales
FROM ranked_teams
WHERE rn <= 2
ORDER BY total_sales DESC, team_code;
~~~

Team totals:

| Team | total_sales |
| --- | ---: |
| South | 4700 |
| North | 4300 |
| Central | 1700 |

Top 2 teams are **South, North**.

### 13.2. Combining GROUP BY and QUALIFY

In dialects supporting `QUALIFY`, you can write:

~~~sql
WITH team_totals AS (
    SELECT
        team_code,
        SUM(sales_amount) AS total_sales
    FROM sales_reps
    GROUP BY team_code
)
SELECT
    team_code,
    total_sales
FROM team_totals
QUALIFY ROW_NUMBER() OVER (
    ORDER BY total_sales DESC, team_code
) <= 2
ORDER BY total_sales DESC, team_code;
~~~

Notice the input granularity seen by `QUALIFY`: `team_totals` has **one row per team**, so the window ranks **teams**, not reps.

Some dialects also allow putting an aggregate directly inside a window `ORDER BY` in the same `GROUP BY` query, but the CTE pattern above is easier to read and prevents confusion between **group-level** metrics and raw row-level columns.

### 13.3. HAVING Filters Groups, QUALIFY Filters Window Results

If the question asks to "keep **teams with total sales above 4000**":

~~~sql
SELECT
    team_code,
    SUM(sales_amount) AS total_sales
FROM sales_reps
GROUP BY team_code
HAVING SUM(sales_amount) > 4000
ORDER BY total_sales DESC;
~~~

`HAVING` fits directly: it filters based on **each team's aggregated total**.

If the question asks for "the **two teams with the highest total sales**", you need a **ranking across teams**, because the condition is not a fixed threshold but a relative position after comparing totals. `ROW_NUMBER() OVER (ORDER BY total_sales DESC)` + outer query or `QUALIFY` expresses this directly.

Never pick `HAVING` merely because a requirement says "after"; always determine whether filtering happens **after grouping** or **after window calculation**.

## 14. QUALIFY with DISTINCT, ORDER BY, and LIMIT

### 14.1. QUALIFY Usually Runs Before DISTINCT

In the logical processing order of engines supporting `QUALIFY` such as BigQuery and Snowflake, the relevant sequence is usually:

~~~text
WINDOW → QUALIFY → DISTINCT → ORDER BY → LIMIT
~~~

This means `QUALIFY` filters **the windowed rows**, and `DISTINCT` subsequently removes duplicates across the selected output columns.

Example:

~~~sql
SELECT DISTINCT team_code
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2
ORDER BY team_code;
~~~

`QUALIFY` retains up to two top reps per team, yet `SELECT DISTINCT team_code` afterward reduces the output to **one code per team**. The final result has **3 rows**: Central, North, South—not 6.

Do not conflate `QUALIFY` with `DISTINCT`; they solve **two distinct problems**. Final output granularity depends on the **`SELECT` columns** and whether `DISTINCT` is applied.

### 14.2. ORDER BY Inside OVER Does Not Dictate Output Row Order

~~~sql
SELECT
    team_code,
    rep_id,
    sales_amount
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2;
~~~

The query returns the right **set** of six reps, but without a final `ORDER BY`, presentation order is **not guaranteed**.

When formatting a report:

~~~sql
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

Remember too that `ORDER BY` inside a window can differ from the final `ORDER BY`: one defines the calculation order, while the other defines result presentation order.

### 14.3. LIMIT 2 Is Not Top 2 per Team

~~~sql
-- Returns only 2 rows from the entire result set, not 2 rows per team.
SELECT
    team_code,
    rep_id,
    sales_amount
FROM sales_reps
ORDER BY sales_amount DESC, rep_id
LIMIT 2;
~~~

`LIMIT 2` in dialects supporting `LIMIT` caps the output to **2 rows globally across the whole dataset**, without partitioning into North/South/Central.

To return two rows **per team**, you need:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
)
~~~

followed by `rn <= 2` in an outer query or `QUALIFY`. Other dialects use `TOP` or `FETCH FIRST` instead of `LIMIT`, yet a final row limit still never behaves as a **per-partition** cap on its own.

## 15. Dialects Supporting QUALIFY and Portable Alternatives

The `QUALIFY` keyword has roots in analytical data platforms and has been adopted in more engines over time, though it is **not uniformly present in every SQL engine**.

| DBMS | Recommended Approach |
| --- | --- |
| Google BigQuery | Supports `QUALIFY`; commonly used with direct window expressions or supported aliases |
| Snowflake | Supports `QUALIFY`; supports referencing SELECT aliases per Snowflake rules |
| DuckDB | Supports `QUALIFY`; supports both direct expressions and window aliases |
| Amazon Redshift | Supports `QUALIFY`; watch relation alias requirements in certain syntax positions |
| Teradata | Supports `QUALIFY` within the Teradata dialect |
| Databricks SQL / other analytics platforms | May support `QUALIFY` depending on product and version; check specific docs |
| PostgreSQL | Portable pattern: `WITH`/subquery plus outer `WHERE` |
| Microsoft SQL Server | Portable pattern: CTE/derived table plus outer filter; `QUALIFY` is not standard T-SQL |
| MySQL 8.x | Supports window functions, not `QUALIFY` in standard MySQL syntax; use outer query |
| SQLite with window functions | Use CTE/derived table plus outer `WHERE` |
| Oracle | Verify release and actual support; outer-query pattern works broadly |

### Brief Dialect Examples

**BigQuery — direct QUALIFY:**

~~~sql
SELECT
    team_code,
    rep_id,
    sales_amount
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

**Redshift — table alias when needed to disambiguate QUALIFY after FROM:**

~~~sql
SELECT
    s.team_code,
    s.rep_id,
    s.sales_amount
FROM sales_reps AS s
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY s.team_code
    ORDER BY s.sales_amount DESC, s.rep_id
) <= 2
ORDER BY s.team_code, s.sales_amount DESC, s.rep_id;
~~~

**PostgreSQL / SQL Server / MySQL / SQLite — two query levels:**

~~~sql
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, sales_amount
FROM ranked
WHERE rn <= 2
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

SQL Server can also use `TOP` with `CROSS APPLY`/`OUTER APPLY` or alternative strategies for some top-N-per-group cases, though CTE + `ROW_NUMBER` remains clear and widely understood. PostgreSQL also offers `DISTINCT ON` for fetching **one row per key**, which is a PostgreSQL-specific syntax and not a general replacement for `ROW_NUMBER` and `QUALIFY`.

### Pragmatic Guidelines for Multi-Engine SQL

- If targeting **one fixed DBMS** that supports `QUALIFY`, use `QUALIFY` where it keeps the query concise.
- If the SQL must run across **multiple DBMSs**, prefer **CTE/derived table + `WHERE`**.
- If SQL is generated by an ORM or query builder, verify whether it supports generating dialect-specific `QUALIFY`.
- Do not switch `WHERE` to `QUALIFY` just to "filter later": only use it when **post-window semantics** actually match the requirement.

## 16. Performance: Is QUALIFY Faster Than a CTE?

### 16.1. Shorter Syntax Does Not Imply Lower Execution Cost

Both queries return top 2 per team:

~~~sql
-- CTE:
WITH ranked AS (
    SELECT
        team_code, rep_id, sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, sales_amount
FROM ranked
WHERE rn <= 2;
~~~

~~~sql
-- QUALIFY:
SELECT team_code, rep_id, sales_amount
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2;
~~~

Optimizers may implement this with sort/window operators, per-partition top-N pushdowns, index scans, or other techniques depending on engine and version. There is no blanket guarantee that `QUALIFY` performs **fewer operations** simply because it omits a CTE wrapper in SQL text.

Some engines recognize `ROW_NUMBER <= N` predicates and apply dedicated top-N optimizations; whether such an optimization triggers, when it applies, and how ties are handled **all depend on the engine**. Never assume rows past position N are automatically skipped without verification.

### 16.2. Indexes Supporting Window Ordering

When the table is large and frequently ranks reps by team and sales amount:

~~~sql
CREATE INDEX idx_sales_reps_team_amount
ON sales_reps (
    team_code,
    sales_amount DESC,
    rep_id
);
~~~

This is a well-matched **index candidate** for:

~~~sql
PARTITION BY team_code
ORDER BY sales_amount DESC, rep_id
~~~

A properly ordered index **can** lower access and sorting costs in certain plans, though it is never guaranteed to be chosen or eliminate all sorts. Consider table size, selectivity, extra columns fetched, write-maintenance overhead, and DBMS behavior.

For the `orders` table and latest-order lookups:

~~~sql
CREATE INDEX idx_orders_customer_latest
ON orders (
    customer_id,
    ordered_at DESC,
    order_id DESC
);
~~~

This index can help when fetching latest orders per `customer_id`. Further optimization should be guided by the actual workload rather than a single sample query.

### 16.3. Inspecting Execution Plans

In PostgreSQL:

~~~sql
EXPLAIN
WITH ranked AS (
    SELECT
        rep_id,
        team_code,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT rep_id, team_code
FROM ranked
WHERE rn <= 2;
~~~

You can run `EXPLAIN (ANALYZE, BUFFERS)` on controlled `SELECT` queries; `ANALYZE` executes the statement to gather actual runtime measurements. In BigQuery, Snowflake, or Redshift, consult their respective query plan/profiling views.

Check for:

- How many rows enter the window operator?
- Are there large sorts, disk spills, or heavy data shuffles between worker nodes?
- Does the plan leverage matching indexes, clustering, or sort keys?
- Is the CTE materialized or inlined?
- Can any predicates be pushed **before** the window while preserving semantics?
- If multiple windows specify different `ORDER BY` clauses, how many distinct sort stages are executed?

### 16.4. A CTE Is Not Automatically a Materialization Fence

A common misconception is that "a CTE definitely materializes into a temporary table before `WHERE` runs." Many DBMSs **inline** or fold CTEs into a unified execution plan; some expose hints or explicit materialization controls.

What you rely on is **SQL semantics**: when applying `WHERE rn <= 2` at the outer level, the result must match evaluating `rn` over the inner query's row set. Optimizers are free to rewrite the plan as long as they **preserve logical equivalence**, without executing every query block via an isolated physical loop.

## 17. Edge Cases to Check When Using QUALIFY

### 17.1. Alias Colliding with a Real Column Name

If the source table already contains a column named `rn` and the `SELECT` list declares `ROW_NUMBER(...) AS rn`, dialects can follow different **name-resolution precedence** rules when evaluating `QUALIFY rn = 1`. The query may fail with ambiguity or silently resolve to the wrong column.

One way to avoid confusion:

~~~sql
SELECT
    s.team_code,
    s.rep_id,
    s.sales_amount
FROM sales_reps AS s
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY s.team_code
    ORDER BY s.sales_amount DESC, s.rep_id
) = 1;
~~~

Or use a CTE with a distinctive alias such as `window_row_num` and qualify source columns in the outer level.

### 17.2. Window Functions Must Specify the Exact Population

`QUALIFY` does not inherently understand "within each team", "within each month", or "within each category." Those belong inside:

~~~sql
PARTITION BY ...
ORDER BY ...
~~~

Omitting `PARTITION BY team_code` makes `ROW_NUMBER() <= 2` keep only **two rows for the whole table**, instead of two rows per team.

### 17.3. Do Not Mechanically Push Post-Window Conditions into WHERE

Suppose you have:

~~~sql
QUALIFY
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) <= 2
    AND rep_status = 'ACTIVE'
~~~

If a developer moves `rep_status = 'ACTIVE'` into `WHERE` to "optimize", the result can shift from **5 rows** to **6 rows**, as shown in section 7. That changes **business semantics**, not just query conciseness.

### 17.4. QUALIFY Is Not an Exception Guard

Having a filter in `QUALIFY` does not shield risky expressions in earlier evaluation stages from cast errors, division by zero, out-of-domain math errors, or invalid aggregates.

Keep data conversions and expressions safe where they are evaluated; `QUALIFY` is strictly a **row filter on window analysis results**.

### 17.5. Watch Determinism When Data Changes

With `ROW_NUMBER`, if the `ORDER BY` key is non-unique, tied rows can change order whenever the execution plan, data layout, or configuration changes. Whenever business rules ask to "pick exactly one record," supply a **stable tie-breaker** such as a unique ID.

Even with deterministic ordering, a newly inserted record with higher sales shifts existing ranks. That reflects real data updates rather than a bug in `QUALIFY` or CTEs. On live dashboards, clarify point-in-time consistency and refresh rules.

## 18. Pre-Query Design Checklist Before Filtering a Window Function

Before writing a query that filters on `ROW_NUMBER`, `RANK`, `LAG`, or any `... OVER (...)` expression, check:

1. **What is the output granularity?** One row per customer, per team, per transaction, or per product?
2. **What is the window population?** All rows, only ACTIVE reps, only PAID orders, or a filtered date range?
3. **What is the partitioning?** `PARTITION BY customer_id`, `team_code`, or unpartitioned?
4. **What is the ordering?** Descending or ascending; earliest first or latest first?
5. **How should ties behave?** `ROW_NUMBER` with a tie-breaker, `RANK` preserving ties, or `DENSE_RANK` by value tiers?
6. **Is the predicate filtering source rows or window outputs?** Pre-window `WHERE` vs. `QUALIFY` or outer `WHERE` post-window.
7. **Is same-level filtering valid?** Window functions cannot be placed directly in same-level `WHERE`.
8. **Does the DBMS support `QUALIFY`?** If not, or for portability, use a CTE or derived table.
9. **Are there multiple window layers?** If so, split into chained CTEs instead of illegally nesting window functions.
10. **Does the output need deterministic order?** Include a final `ORDER BY` and tie-breakers where needed.
11. **Are input row counts and partitions large?** Check indexes, statistics, valid pre-filtering, and the execution plan.
12. **Are there `NULL`s, empty groups, or edge values?** Specify explicit handling instead of relying on engine defaults.

## 19. Common Mistakes

| Mistake / Misconception | Consequence | Appropriate Fix |
| --- | --- | --- |
| Using `WHERE ROW_NUMBER() OVER (...) <= 2` at the same level | Window values do not exist during `WHERE` evaluation | Use CTE/derived table or `QUALIFY` |
| Using `WHERE rn <= 2` with alias `rn` in the same SELECT | Alias is not yet visible to `WHERE` | Filter `rn` in an outer query |
| Replacing `WHERE` with `HAVING` to filter `ROW_NUMBER` | `HAVING` belongs to grouping/aggregation | Use `QUALIFY` or an outer query |
| Putting `WHERE rep_status='ACTIVE'` before the window when wanting global ranks | Alters ranks and changes which rows qualify | Compute window first, filter status afterward |
| Putting status in `QUALIFY` when wanting ranks among ACTIVE only | Ranks INACTIVE reps too without promoting others | Place `WHERE ACTIVE` before `QUALIFY` |
| Forgetting `PARTITION BY team_code` | Returns global top 2 instead of top 2 per team | Add the appropriate partition key |
| Omitting a tie-breaker for `ROW_NUMBER` | Selected row among ties becomes non-deterministic | Use `ORDER BY amount DESC, id` |
| Adding an ID to `RANK`'s `ORDER BY` while expecting sales ties | Breaks ties | Include only tie-defining columns |
| Assuming `LIMIT 2` returns top 2 per team | Limits total query rows globally | Partition with `ROW_NUMBER` then filter |
| Assuming `QUALIFY` works in every DBMS | Syntax error | Check dialect or use a CTE |
| Assuming `QUALIFY` is always faster than a CTE | Unverified claim about execution plan | Inspect the execution plan |
| Mixing `ROW_NUMBER` and `DISTINCT` without tracking granularity | Can collapse rows or return unexpected counts | Clarify what one output row represents |
| Computing running totals but filtering `WHERE amount > threshold` | Filters individual order amount instead of cumulative sum | Filter `running_total` in outer query/`QUALIFY` |
| Computing `LAG` after filtering out unwanted rows | Changes which row counts as "previous" | Decide the input set and ordering carefully |
| Wrapping a window function directly inside another window at the same level | Fails due to illegal window nesting | Split into sequential CTEs |
| Assuming CTEs always materialize | Misunderstands optimizer behavior | Rely on SQL semantics and inspect the plan |
| Omitting a final `ORDER BY` | Unstable display order | Add an outermost `ORDER BY` |

## 20. Practice Exercises

Use the `sales_reps` and `orders` tables from sections 2 and 8. If you modified any rows, recreate the sample data before checking results. Suggested solutions and expected outputs follow each exercise.

### Exercise 1 — Top 2 per Team Using a CTE

Write a query returning `team_code`, `rep_id`, `rep_name`, and `sales_amount` for the **top two reps by sales in each team**, using `ROW_NUMBER` and an outer `WHERE`.

**Solution:**

~~~sql
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        rep_name,
        sales_amount,
        ROW_NUMBER() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC, rep_id
        ) AS rn
    FROM sales_reps
)
SELECT team_code, rep_id, rep_name, sales_amount
FROM ranked
WHERE rn <= 2
ORDER BY team_code, rn;
~~~

Result: Central `301, 302`; North `101, 102`; South `201, 202`.

### Exercise 2 — Rewrite Using QUALIFY

Convert Exercise 1 to `QUALIFY` for a DBMS that supports it.

**Solution:**

~~~sql
SELECT
    team_code,
    rep_id,
    rep_name,
    sales_amount
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

Produces the same six rows as Exercise 1. If practicing on PostgreSQL/MySQL/SQL Server/SQLite without `QUALIFY`, execute the CTE version instead.

### Exercise 3 — Fix a Broken WHERE Query

What is wrong with this query?

~~~sql
SELECT
    rep_id,
    ROW_NUMBER() OVER (
        PARTITION BY team_code
        ORDER BY sales_amount DESC, rep_id
    ) AS rn
FROM sales_reps
WHERE rn = 1;
~~~

**Solution:** `rn` is an alias for a same-level window expression, which cannot be referenced in `WHERE` at that stage. Move `ROW_NUMBER` into a CTE/derived table and filter `WHERE rn = 1` in the outer query, or use `QUALIFY ROW_NUMBER() OVER (...) = 1`.

### Exercise 4 — Distinguish Two Ways of Filtering ACTIVE

Predict the result specifically for team North:

A. `WHERE rep_status = 'ACTIVE'` before `ROW_NUMBER`, then filter `rn <= 2`.

B. Compute `ROW_NUMBER` across all of North, then filter `rn <= 2 AND rep_status = 'ACTIVE'`.

**Solution:** A returns **An and Chi**. B returns only **An**, because INACTIVE Binh takes rank 2 while Chi takes rank 3 before filtering. This illustrates the semantic difference between pre-window and post-window filtering.

### Exercise 5 — Keep Tied Reps

To select reps with **sales rank 1 or 2** in each team while keeping everyone tied at the same sales amount, which function should you use?

**Solution:** `RANK()` ordered solely by `sales_amount DESC`, then filter `sales_rank <= 2`.

~~~sql
WITH ranked AS (
    SELECT
        team_code,
        rep_id,
        sales_amount,
        RANK() OVER (
            PARTITION BY team_code
            ORDER BY sales_amount DESC
        ) AS sales_rank
    FROM sales_reps
)
SELECT team_code, rep_id, sales_amount, sales_rank
FROM ranked
WHERE sales_rank <= 2
ORDER BY team_code, sales_rank, rep_id;
~~~

Produces **8 rows** because Binh/Chi tie for #2 in North and Lan/Minh tie for #2 in South.

### Exercise 6 — Get Each Customer's Latest Order

Write SQL returning exactly one order per customer by `ordered_at DESC`; if timestamps tie, pick the higher `order_id`.

**Solution:**

~~~sql
WITH latest AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        order_status,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT customer_id, order_id, order_status
FROM latest
WHERE rn = 1
ORDER BY customer_id;
~~~

Result: customer 1 → `503`; customer 2 → `505`; customer 3 → `507`; customer 4 → `508`.

### Exercise 7 — Latest PAID Order vs. Latest Order Being PAID

How do these two requirements differ?

1. Get each customer's **latest PAID order**.
2. Get each customer's **latest order**, keeping the customer only if that order has status PAID.

**Solution:** Requirement 1 puts `WHERE order_status='PAID'` **before the window**, returning `503, 504, 507`. Requirement 2 evaluates the window **across all orders** and filters status afterward, returning `503, 507`. Customer 2's latest order is CANCELLED, so customer 2 is excluded from Requirement 2.

### Exercise 8 — Filter Reps Above Team Average

Write SQL returning reps whose `sales_amount > AVG(sales_amount)` for their team.

**Solution:**

~~~sql
WITH measured AS (
    SELECT
        team_code,
        rep_id,
        sales_amount,
        AVG(sales_amount) OVER (
            PARTITION BY team_code
        ) AS team_avg
    FROM sales_reps
)
SELECT team_code, rep_id, sales_amount, team_avg
FROM measured
WHERE sales_amount > team_avg
ORDER BY team_code, sales_amount DESC, rep_id;
~~~

Result has **7 reps**: Hoa, An, Binh, Chi, Ha, Lan, and Minh.

### Exercise 9 — Running Total Exceeding 250

Using `orders`, compute each customer's running total in ascending date/ID order. Return only rows where the running total exceeds `250`.

**Solution:**

~~~sql
WITH running AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        SUM(total_amount) OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at, order_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS running_total
    FROM orders
)
SELECT customer_id, order_id, running_total
FROM running
WHERE running_total > 250
ORDER BY customer_id, ordered_at, order_id;
~~~

Result: `(1, 502, 270)` and `(1, 503, 470)`.

### Exercise 10 — Contrast LIMIT with Top N per Group

Why does:

~~~sql
SELECT *
FROM sales_reps
ORDER BY sales_amount DESC
LIMIT 2;
~~~

not solve "top 2 per team"?

**Solution:** `LIMIT 2` returns only **2 rows across the entire result set**, without resetting rankings per `team_code`. You must partition by `team_code` in a window function and filter `ROW_NUMBER` via a CTE or `QUALIFY`.

### Exercise 11 — Filtering After LAG

To find orders whose `total_amount` exceeds the same customer's immediately preceding order, where must you filter?

**Solution:** Compute `LAG(total_amount) OVER (PARTITION BY customer_id ORDER BY ordered_at, order_id)` inside a CTE, then filter `total_amount > previous_amount` in the outer query; or use `QUALIFY` directly. On the sample dataset this returns orders `502, 503, 505, 507`.

### Exercise 12 — Aggregate Before Ranking

Write a query returning the two teams with the highest **total sales**, not the two highest-selling individuals.

**Solution:**

~~~sql
WITH totals AS (
    SELECT
        team_code,
        SUM(sales_amount) AS total_sales
    FROM sales_reps
    GROUP BY team_code
),
ranked AS (
    SELECT
        team_code,
        total_sales,
        ROW_NUMBER() OVER (
            ORDER BY total_sales DESC, team_code
        ) AS rn
    FROM totals
)
SELECT team_code, total_sales
FROM ranked
WHERE rn <= 2
ORDER BY rn;
~~~

Result: **South 4700**, **North 4300**. The `GROUP BY` step shifts granularity to one row per team prior to ranking.

### Exercise 13 — Why Can QUALIFY + DISTINCT Yield Fewer Rows Than Expected?

Consider:

~~~sql
SELECT DISTINCT team_code
FROM sales_reps
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_code
    ORDER BY sales_amount DESC, rep_id
) <= 2;
~~~

Why does the result contain three rows instead of six?

**Solution:** `QUALIFY` keeps up to two reps per team, but `SELECT DISTINCT team_code` afterward retains only **one distinct team code** in the output. Output granularity has become **team**, no longer rep.

### Exercise 14 — Semantic Design for Reporting

A manager says: "Find the top 2 ACTIVE salespeople in each team; if the #2 rep overall has left the company, automatically pick the next ACTIVE rep." Decide whether `WHERE ACTIVE` goes before or after the window.

**Suggested solution:** You must **filter ACTIVE before the window**, then compute `ROW_NUMBER` over ACTIVE reps per team and filter `rn <= 2` afterward. Filtering ACTIVE after global team ranking would leave the third ACTIVE rep unpromoted into the top 2.

### Exercise 15 — Choosing a Portable Approach

A project must run the same top-1-per-`customer_id` logic across PostgreSQL, SQL Server, and an analytics warehouse that supports `QUALIFY`. Which pattern should serve as the shared SQL baseline?

**Suggested solution:** Use a **CTE or derived table with `ROW_NUMBER`**, then filter `rn = 1` in the outer query. This pattern is portable across all three systems where window functions are supported. If the project maintains dialect-specific SQL layers, you can optionally offer a `QUALIFY` variant for engines that support it.

## 21. Conclusion

**Filtering window function results** requires clearly separating two stages:

- **Filter source rows before calculation** using `WHERE` in the same query. This changes the population, ranks, totals/averages, and neighboring rows seen by the window function.
- **Filter window values after calculation** using `WHERE` in an **outer query** or `QUALIFY` in supporting DBMSs. This preserves analytical metrics computed over that level's original row set before selecting which rows to display.

Whether working with `ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`, `SUM(...) OVER (...)`, `AVG(...) OVER (...)`, or `LAG()`, **CTE/derived table + outer `WHERE`** is the foundational, broadly portable technique. `QUALIFY` expresses the same idea more concisely where supported, though it **should neither be assumed universal syntax nor assumed faster by default**.

Always ask: **"Does this condition decide which rows participate in the window calculation, or does it select rows after the window has already been computed?"** Keeping those two meanings distinct lets you write accurate top-N-per-group queries, latest-record lookups, running-total/average filters, and consistent SQL across DBMSs.
