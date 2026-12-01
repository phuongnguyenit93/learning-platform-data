# Finding the Greatest Row per Group and Handling Ties

In data reporting, a very common requirement is **finding the record with the maximum value in each group**. For example: which sale has the highest amount in each region, which transaction is the latest for each customer, which price update is the newest for each product, or which employee earns the highest salary in each department.

The challenge is not merely computing **`MAX`**. When you need **all columns of the record achieving that maximum**, you have to retrieve the matching row itself. Furthermore, **two or more rows can share the exact same maximum value** (*ties*). In that case, "get the greatest row per group" has at least two distinct interpretations:

- **Keep all ties:** return every row that achieves the group's maximum value.
- **Pick a single representative row:** add tie-breaking rules—such as latest date, then largest record ID—so the result is deterministic.

These two interpretations are not equivalent. Correct SQL must reflect the **business rule** before picking an implementation technique.

This lesson belongs to the **Subqueries** chapter of the **Database SQL** module. It focuses on **correlated subqueries**, **aggregated subqueries combined with JOIN**, and **`NOT EXISTS`**, then compares them against **window functions** (`ROW_NUMBER`, `RANK`, `DENSE_RANK`) and PostgreSQL's `DISTINCT ON`. The main examples run on **PostgreSQL 15 or newer**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **a group's `MAX`** from **the row containing a group's `MAX`**.
2. Write a correlated subquery to find all rows achieving the maximum.
3. Build a **per-group `MAX`** result and `JOIN` it back to the detail table.
4. Write **`NOT EXISTS`** to find rows not beaten by any other row in the same group.
5. Distinguish **`ROW_NUMBER`**, **`RANK`**, and **`DENSE_RANK`** when ties occur.
6. Select a single row using a **stable, deterministic** tie-breaking order.
7. Handle **`NULL`**, all-`NULL` groups, and groups with zero records.
8. Evaluate performance, indexes, and syntax differences across SQL dialects.

## 2. Standalone Practice Data

To avoid depending on tables from any other lesson, we create two **temporary tables** in PostgreSQL:

- **`top_group_sales`:** sales transactions containing sale ID, region, seller, sale date, amount, and status.
- **`top_group_regions`:** list of regions to report on, including a region that has no sales yet.

~~~sql
CREATE TEMP TABLE top_group_sales (
    sale_id       INTEGER PRIMARY KEY,
    region        TEXT NOT NULL,
    seller_id     INTEGER NOT NULL,
    sold_on       DATE NOT NULL,
    amount_vnd    NUMERIC(12, 2),
    sale_status   TEXT NOT NULL
);

CREATE TEMP TABLE top_group_regions (
    region TEXT PRIMARY KEY
);

INSERT INTO top_group_regions(region)
VALUES
    ('Bac'),
    ('Nam'),
    ('Trung'),
    ('Tay'),
    ('Hai dao');

INSERT INTO top_group_sales
    (sale_id, region, seller_id, sold_on, amount_vnd, sale_status)
VALUES
    ( 1, 'Bac',   10, '2026-04-01', 500000, 'paid'),
    ( 2, 'Bac',   11, '2026-04-02', 900000, 'paid'),
    ( 3, 'Bac',   12, '2026-04-03', 900000, 'paid'),
    ( 4, 'Bac',   13, '2026-04-04', 300000, 'pending'),
    ( 5, 'Bac',   14, '2026-04-05', NULL,   'paid'),
    ( 6, 'Nam',   20, '2026-04-01', 750000, 'paid'),
    ( 7, 'Nam',   21, '2026-04-03', 600000, 'paid'),
    ( 8, 'Nam',   22, '2026-04-05', 750000, 'paid'),
    ( 9, 'Nam',   23, '2026-04-07', 100000, 'pending'),
    (10, 'Trung', 30, '2026-04-04', 400000, 'paid'),
    (11, 'Trung', 31, '2026-04-06', 400000, 'paid'),
    (12, 'Trung', 32, '2026-04-10', 200000, 'paid'),
    (13, 'Tay',   40, '2026-04-01', NULL,   'paid'),
    (14, 'Tay',   41, '2026-04-05', NULL,   'pending');
~~~

Run a query to inspect the data:

~~~sql
SELECT sale_id, region, seller_id, sold_on,
       amount_vnd, sale_status
FROM top_group_sales
ORDER BY region, sale_id;
~~~

Characteristics deliberately built into the dataset:

| Region | Transactions | Highest known amount | `sale_id`s tied at maximum |
| --- | ---: | ---: | --- |
| Bac | 5 | 900000 | **2, 3** |
| Nam | 4 | 750000 | **6, 8** |
| Trung | 3 | 400000 | **10, 11** |
| Tay | 2 | **NULL** | No known amount values |
| Hai dao | 0 | **NULL** | No transaction records |

**Tay** has two transactions, both missing an amount; **Hai dao** has zero transactions. These are two distinct situations even though `MAX` returns `NULL` for both.

> Region names are merely illustrative codes. Temporary tables exist only for the current connection session. To recreate them in the same session, drop those two temporary tables first or open a new session. Never modify any production business table.

## 3. Per-Group MAX Does Not Return the Detail Row

First, use `GROUP BY` and `MAX` to find the **maximum amount** in each region:

~~~sql
SELECT
    region,
    MAX(amount_vnd) AS max_amount_vnd
FROM top_group_sales
GROUP BY region
ORDER BY region;
~~~

Result:

| region | max_amount_vnd |
| --- | ---: |
| Bac | 900000 |
| Nam | 750000 |
| Tay | NULL |
| Trung | 400000 |

The query returns **one row per `region` present in the sales table**. It does not tell you **`sale_id`**, **`seller_id`**, or **`sold_on`** of the record that achieved the maximum.

### 3.1. Why Can't You Just Add `sale_id` to SELECT?

Invalid under PostgreSQL's strict `GROUP BY` rules:

~~~sql
-- Wrong: sale_id is neither in GROUP BY nor inside an aggregate function.
SELECT region, sale_id, MAX(amount_vnd)
FROM top_group_sales
GROUP BY region;
~~~

A region can have many transactions. The database has no way of knowing **which `sale_id`** you want next to `MAX(amount_vnd)`. Even if an engine or SQL mode permits selecting ungrouped columns in certain cases, **never assume an arbitrarily picked `sale_id` belongs to the maximum-amount row**.

### 3.2. MAX of Two Columns Does Not Mean the Same Row

~~~sql
SELECT
    region,
    MAX(amount_vnd) AS max_amount_vnd,
    MAX(sold_on) AS latest_date
FROM top_group_sales
GROUP BY region
ORDER BY region;
~~~

In Bac:

- **`MAX(amount_vnd) = 900000`**, from transactions 2 and 3.
- **`MAX(sold_on) = 2026-04-05`**, from transaction 5, which has **`amount_vnd = NULL`**.

Putting those two `MAX` values side by side and concluding there was a **900,000 VND sale on 2026-04-05** fabricates a non-existent record from **two independent column maxima**.

**The greatest-row-per-group problem** must preserve the link between the maximum value and **all columns of that exact row**.

### 3.3. MAX Ignores NULL

In standard SQL engines, `MAX(amount_vnd)` ignores `NULL` values:

- Bac has a `NULL` transaction, yet `MAX` is still **900000**.
- Tay has only `NULL` values, so `MAX` is **`NULL`**.
- If the input has zero rows, `MAX` over an empty set also returns `NULL`.

`NULL` means unknown value, **not 0**. Do not wrap with `COALESCE(amount_vnd, 0)` unless a business rule explicitly treats missing amounts as 0.

## 4. Method 1 — Correlated Subquery with MAX

A **correlated subquery** uses a value from the current outer row. To find every transaction matching the maximum amount **within its own region**, write:

~~~sql
SELECT
    s.sale_id,
    s.region,
    s.seller_id,
    s.sold_on,
    s.amount_vnd
FROM top_group_sales AS s
WHERE s.amount_vnd = (
    SELECT MAX(x.amount_vnd)
    FROM top_group_sales AS x
    WHERE x.region = s.region
)
ORDER BY s.region, s.sale_id;
~~~

Reading from the inside out:

1. Inspect an outer row **`s`**.
2. The subquery computes `MAX(amount_vnd)` across **all rows `x` with `x.region = s.region`**.
3. The outer query keeps row `s` only if **`s.amount_vnd` equals that `MAX`**.
4. If multiple rows achieve the same `MAX`, **all of them satisfy the predicate**.

Result:

| sale_id | region | seller_id | sold_on | amount_vnd |
| ---: | --- | ---: | --- | ---: |
| 2 | Bac | 11 | 2026-04-02 | 900000 |
| 3 | Bac | 12 | 2026-04-03 | 900000 |
| 6 | Nam | 20 | 2026-04-01 | 750000 |
| 8 | Nam | 22 | 2026-04-05 | 750000 |
| 10 | Trung | 30 | 2026-04-04 | 400000 |
| 11 | Trung | 31 | 2026-04-06 | 400000 |

There are **6 rows**, not 3. This is the exact desired behavior when **keeping all tied transactions**.

### 4.1. Role of the Correlation Predicate

The condition:

~~~sql
WHERE x.region = s.region
~~~

ensures `MAX` is computed **within the same region** as outer row `s`. If you drop it:

~~~sql
-- Wrong for "per group": finds only the table-wide MAX.
WHERE s.amount_vnd = (
    SELECT MAX(x.amount_vnd)
    FROM top_group_sales AS x
)
~~~

you only find transactions equal to **900000**—the **table-wide** maximum—instead of each region's maximum.

### 4.2. Correlated vs. Uncorrelated Subqueries

In the main example, the subquery references **`s.region`** from the outer query, making it **correlated**. In the table-wide `MAX` example, the subquery uses no outer column, making it **uncorrelated**.

This describes the **logical relationship** between the two query levels—**not a claim that PostgreSQL mechanically executes the subquery once per row**. The optimizer can transform the plan whenever beneficial.

### 4.3. Why Does Tay Not Appear?

In Tay, `MAX(amount_vnd)` is `NULL`, and `s.amount_vnd` is also `NULL`. Yet:

~~~sql
NULL = NULL
~~~

evaluates to **`UNKNOWN`**, not `TRUE`. `WHERE` retains only `TRUE`, so **no Tay transaction** appears in the output.

This is sensible if "maximum" requires a **known monetary amount**. If the business still wants a representative row for an all-`NULL` region, use one of the strategies covered later.

## 5. Method 2 — GROUP BY MAX Then JOIN Back to Detail Rows

A very common approach uses a **derived table** to compute `MAX` per group, then **JOINs** back to the detail table:

~~~sql
SELECT
    s.sale_id,
    s.region,
    s.seller_id,
    s.sold_on,
    s.amount_vnd
FROM top_group_sales AS s
JOIN (
    SELECT region, MAX(amount_vnd) AS max_amount_vnd
    FROM top_group_sales
    GROUP BY region
) AS m
    ON s.region = m.region
   AND s.amount_vnd = m.max_amount_vnd
ORDER BY s.region, s.sale_id;
~~~

The query splits into two logical steps:

~~~text
top_group_sales
       |
       +--> GROUP BY region + MAX(amount_vnd)
       |                 |
       |           (region, max_amount_vnd)
       |                 |
       +---------------- JOIN on region and amount
                             |
                       Maximum rows
~~~

Derived table `m` has **one row per `region`** present in the data:

| m.region | m.max_amount_vnd |
| --- | ---: |
| Bac | 900000 |
| Nam | 750000 |
| Trung | 400000 |
| Tay | NULL |

Joining back, both maximum-value transactions in Bac **match the single `m` row for Bac**, and similarly for Nam and Trung. The result is still the **6 transactions: 2, 3, 6, 8, 10, 11**.

### 5.1. Can Be Written with a CTE

For readability:

~~~sql
WITH maximum_per_region AS (
    SELECT region, MAX(amount_vnd) AS max_amount_vnd
    FROM top_group_sales
    GROUP BY region
)
SELECT
    s.sale_id, s.region, s.seller_id,
    s.sold_on, s.amount_vnd
FROM top_group_sales AS s
JOIN maximum_per_region AS m
    ON s.region = m.region
   AND s.amount_vnd = m.max_amount_vnd
ORDER BY s.region, s.sale_id;
~~~

A CTE **does not alter the semantics**: we still build a per-region `MAX` set and join back for detail columns.

### 5.2. Never Forget Both the Group Key and the MAX Value

Joining on amount alone:

~~~sql
-- Insufficient condition: another group's maximum could happen to match this amount.
ON s.amount_vnd = m.max_amount_vnd
~~~

can mismatch across regions if two regions happen to share the same `MAX`, or match a non-maximal row in one region against another region's `MAX`. The join must require **same region** and **same `MAX` amount for that region**.

Conversely, joining on `region` alone without checking amount returns **every transaction in the region**, not just the highest ones.

### 5.3. Do Not Confuse Valid Ties with JOIN Duplication

When Bac returns two transactions, that is because **two distinct source rows achieved the maximum**. Never slap on `SELECT DISTINCT` to force one row: they have different `sale_id`, `seller_id`, and `sold_on`.

If the requirement calls for **one row per region**, define a **representative row selection rule**, not arbitrary deduplication.

## 6. Method 3 — NOT EXISTS: Finding Unbeaten Rows

Another perspective: **a maximum row** is a row for which **no other row in the same group has a strictly greater value**.

You can express this directly with **`NOT EXISTS`**:

~~~sql
SELECT
    s.sale_id,
    s.region,
    s.seller_id,
    s.sold_on,
    s.amount_vnd
FROM top_group_sales AS s
WHERE s.amount_vnd IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM top_group_sales AS x
      WHERE x.region = s.region
        AND x.amount_vnd > s.amount_vnd
  )
ORDER BY s.region, s.sale_id;
~~~

Explanation:

- Consider only rows `s` with a **known `amount_vnd`**.
- If another row `x` in the same region has **`amount_vnd > s.amount_vnd`**, then `s` cannot be the greatest.
- If **no** greater row `x` exists, `s` is one of the maximum rows.
- Two tied rows do not eliminate each other because the comparison uses **`>`**, not `>=`.

The result is still **2, 3, 6, 8, 10, 11**.

### 6.1. Why Is IS NOT NULL Required?

If you omit:

~~~sql
WHERE s.amount_vnd IS NOT NULL
~~~

then a row `s` with `amount_vnd = NULL` finds no `x` satisfying **`x.amount_vnd > NULL`**, because that comparison is always `UNKNOWN`. The subquery yields zero rows, **`NOT EXISTS` evaluates to `TRUE`**, and a row missing its amount gets falsely promoted as a maximum.

Therefore, when defining "greatest actual amount," **exclude `NULL` or handle it via an explicit rule**. If `amount_vnd` is declared `NOT NULL` in the schema, the extra check is redundant; in this example, `amount_vnd` is deliberately nullable.

### 6.2. When Is NOT EXISTS Convenient?

`NOT EXISTS` is especially clean when "best" means **no row dominates it** under a multi-factor comparison—for instance, finding rows where no peer in the group has a higher score.

However, with multiple criteria that **do not form a total order**, multiple rows may be unbeaten without sharing any single maximum value. That becomes a **non-dominated rows** (*skyline*) problem rather than a single-column `MAX`. Always formalize what "beats" means before writing `NOT EXISTS`.

## 7. Three Subquery Methods: Same Goal, Different Expression

| Method | Idea | Keeps all ties? | NULL caveat |
| --- | --- | --- | --- |
| **Correlated MAX** | `s.amount = MAX(group's amount)` | Yes | All-`NULL` group gives `MAX = NULL` ⇒ `= NULL` is not `TRUE` |
| **GROUP BY MAX + JOIN** | Compute per-group `MAX` table, then `JOIN` to details | Yes | `JOIN` equality on `NULL` does not match |
| **`NOT EXISTS`** | No row in the same group is greater than `s` | Yes when using `>` | Must exclude `s.amount IS NULL` for numeric maxima |

No single method is **always fastest** on every dataset. The optimizer, indexes, group cardinality, and row counts determine the actual execution plan.

In production SQL, pick the method with the **clearest semantics**, easiest correctness proof, and best maintainability for your team—then measure performance.

## 8. Ties: Keep All or Pick Just One?

In our sample data, Bac has **two transactions at 900,000**, Nam has **two at 750,000**, and Trung has **two at 400,000**.

If the sales team asks: **"list all sellers who achieved the highest single-transaction sale in each region,"** you must return **both winners per region**. Correlated `MAX`, `MAX + JOIN`, or `NOT EXISTS` fit cleanly.

If a UI card asks: **"show one featured transaction per region,"** you must define a tie-breaker. For example:

1. Prefer the **highest amount**.
2. On equal amount, prefer the **more recent sale date**.
3. On equal date too, prefer the **larger `sale_id`** so exactly one row is always picked.

Those three criteria select:

| region | Selected sale | Reason |
| --- | ---: | --- |
| Bac | **3** | 900,000 VND, Apr 03 is newer than sale 2 |
| Nam | **8** | 750,000 VND, Apr 05 is newer than sale 6 |
| Trung | **11** | 400,000 VND, Apr 06 is newer than sale 10 |
| Tay | **14** if picking a rep despite `NULL` amounts | Both amounts `NULL`; Apr 05 is newer |

**Never conflate the two goals:** a tie-breaking query returning one row **deliberately drops other tied rows**. Never claim it "listed all tied winners."

## 9. Method 4 — Correlated Subquery Selecting One `sale_id`

Still using a subquery, instead of comparing amount to `MAX`, **pick the top `sale_id` under an explicit ordering**:

~~~sql
SELECT
    s.sale_id,
    s.region,
    s.seller_id,
    s.sold_on,
    s.amount_vnd
FROM top_group_sales AS s
WHERE s.sale_id = (
    SELECT x.sale_id
    FROM top_group_sales AS x
    WHERE x.region = s.region
    ORDER BY
        x.amount_vnd DESC NULLS LAST,
        x.sold_on DESC,
        x.sale_id DESC
    LIMIT 1
)
ORDER BY s.region;
~~~

In PostgreSQL, **`LIMIT 1`** guarantees the subquery returns at most one `sale_id`; because **`sale_id` is `PRIMARY KEY`**, ordering all the way down to `sale_id` yields a unique deterministic winner. Result has four rows:

| region | sale_id | amount_vnd | sold_on |
| --- | ---: | ---: | --- |
| Bac | 3 | 900000 | 2026-04-03 |
| Nam | 8 | 750000 | 2026-04-05 |
| Tay | 14 | NULL | 2026-04-05 |
| Trung | 11 | 400000 | 2026-04-06 |

For Tay, it picks sale 14 because **`NULLS LAST`** prioritizes known amounts whenever available; since Tay is all `NULL`, the **latest date** breaks the tie. That **does not mean sale 14 has the highest known amount**—it is simply the **representative row under the declared sort order**.

If you only want rows with a known amount, add `IS NOT NULL` in both the subquery and outer query:

~~~sql
SELECT s.sale_id, s.region, s.sold_on, s.amount_vnd
FROM top_group_sales AS s
WHERE s.amount_vnd IS NOT NULL
  AND s.sale_id = (
      SELECT x.sale_id
      FROM top_group_sales AS x
      WHERE x.region = s.region
        AND x.amount_vnd IS NOT NULL
      ORDER BY x.amount_vnd DESC,
               x.sold_on DESC,
               x.sale_id DESC
      LIMIT 1
  )
ORDER BY s.region;
~~~

Now only **Bac, Nam, Trung** appear; Tay has no qualifying rows.

### Why Must ORDER BY Include a Unique Tie-Breaker?

If you write only **`ORDER BY amount_vnd DESC LIMIT 1`**, when two sales tie at 900,000, PostgreSQL **has no obligation** to pick `sale_id` 2 or 3 consistently. Different runs or query plans can return different winners.

Adding **`sold_on DESC`** clarifies recency preference; adding **`sale_id DESC`** breaks any remaining tie since `sale_id` is unique. Without a unique tie-breaker column, "pick exactly one" remains underspecified.

## 10. Method 5 — Window Functions: ROW_NUMBER, RANK, and DENSE_RANK

**Window functions** are a very clean way to find the greatest row per group. Unlike `GROUP BY` which collapses rows, window functions **attach a rank to each row** while keeping all detail columns intact.

Define a window partitioned by region:

~~~sql
PARTITION BY region
ORDER BY amount_vnd DESC NULLS LAST
~~~

Here:

- **`PARTITION BY region`** divides rows into regional groups for independent ranking.
- **`ORDER BY amount_vnd DESC NULLS LAST`** ranks higher amounts first and pushes `NULL`s last.

Three standard ranking functions:

| Function | When two rows have the same rank score | Example sequence |
| --- | --- | --- |
| **`ROW_NUMBER()`** | Assigns distinct consecutive integers to every row | 1, 2, 3, 4 |
| **`RANK()`** | Tied rows share the same rank, leaving gaps | 1, 1, 3, 4 |
| **`DENSE_RANK()`** | Tied rows share the same rank, with no gaps | 1, 1, 2, 3 |

### 10.1. Observing All Three Rankings on Priced Rows

~~~sql
SELECT
    region,
    sale_id,
    amount_vnd,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY amount_vnd DESC, sold_on DESC, sale_id DESC
    ) AS row_num,
    RANK() OVER (
        PARTITION BY region
        ORDER BY amount_vnd DESC
    ) AS amount_rank,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY amount_vnd DESC
    ) AS amount_dense_rank
FROM top_group_sales
WHERE amount_vnd IS NOT NULL
ORDER BY region, amount_vnd DESC, sold_on DESC, sale_id DESC;
~~~

For Bac, we get:

| sale_id | amount_vnd | row_num | amount_rank | amount_dense_rank |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 900000 | 1 | 1 | 1 |
| 2 | 900000 | 2 | 1 | 1 |
| 1 | 500000 | 3 | 3 | 2 |
| 4 | 300000 | 4 | 4 | 3 |

**`ROW_NUMBER`** includes date and ID for a deterministic total order; **`RANK`** and **`DENSE_RANK`** deliberately sort only by **`amount_vnd`** so both 900,000 sales tie on amount.

### 10.2. Picking Exactly One Row with ROW_NUMBER

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY
                amount_vnd DESC NULLS LAST,
                sold_on DESC,
                sale_id DESC
        ) AS rn
    FROM top_group_sales AS s
)
SELECT sale_id, region, seller_id, sold_on, amount_vnd
FROM ranked
WHERE rn = 1
ORDER BY region;
~~~

Result: **3, 8, 14, 11**—one transaction per region **present in the sales table**. You can exclude Tay when only known amounts are valid by adding **`WHERE amount_vnd IS NOT NULL`** inside the `ranked` CTE.

**Why is a CTE needed?** In PostgreSQL, you cannot filter directly on a window function's `ROW_NUMBER` output inside `WHERE` at the same query level. The CTE (or derived table) computes the rank first; the outer query filters **`rn = 1`**.

### 10.3. Keeping All Tied Winners with RANK

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        RANK() OVER (
            PARTITION BY region
            ORDER BY amount_vnd DESC
        ) AS amount_rank
    FROM top_group_sales AS s
    WHERE amount_vnd IS NOT NULL
)
SELECT sale_id, region, seller_id, sold_on, amount_vnd
FROM ranked
WHERE amount_rank = 1
ORDER BY region, sale_id;
~~~

This returns the **six transactions 2, 3, 6, 8, 10, 11**: every tied maximum across the three priced regions.

Without **`amount_vnd IS NOT NULL`** in the CTE, Tay has two `NULL` rows. Under window ordering, both `NULL` rows tie for **`RANK = 1`**, even though no numeric maximum exists. Always decide `NULL` policy upfront.

### 10.4. DENSE_RANK and "Top N Price Levels"

With **`DENSE_RANK`**, selecting:

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        DENSE_RANK() OVER (
            PARTITION BY region
            ORDER BY amount_vnd DESC
        ) AS price_level
    FROM top_group_sales AS s
    WHERE amount_vnd IS NOT NULL
)
SELECT region, sale_id, amount_vnd, price_level
FROM ranked
WHERE price_level <= 2
ORDER BY region, price_level, sale_id;
~~~

retrieves the **top two distinct price levels per region**, retaining all sales at each level:

- Bac: sales **2, 3** at 900,000 and sale **1** at 500,000.
- Nam: sales **6, 8** at 750,000 and sale **7** at 600,000.
- Trung: sales **10, 11** at 400,000 and sale **12** at 200,000.

Using **`ROW_NUMBER <= 2`** caps each region at **at most two rows**, which could take only the two tied 900,000 sales and miss the second distinct price level.

Using **`RANK <= 2`** leaves a gap after a two-way tie for rank 1 (next rank is 3), so **the second price level gets dropped**. Understand that "top N rows," "top N ranks," and "top N distinct price levels" are three distinct requirements.

### 10.5. Do Not Accidentally Break Ties in RANK

If you write:

~~~sql
RANK() OVER (
    PARTITION BY region
    ORDER BY amount_vnd DESC, sale_id DESC
)
~~~

then two sales with the same `amount_vnd` yet **different `sale_id`s** no longer tie across the full `ORDER BY` list. Because `sale_id` is unique, every row gets its own rank and **`RANK = 1` returns only one row**.

When the goal is **keeping every row with the maximum amount**, the `RANK` window must order strictly by **the criteria defining a tie**—e.g., `amount_vnd` alone.

## 11. Method 6 — PostgreSQL's DISTINCT ON

PostgreSQL offers the **`DISTINCT ON`** clause, which is very concise for keeping **the first row per group**:

~~~sql
SELECT DISTINCT ON (region)
    region,
    sale_id,
    seller_id,
    sold_on,
    amount_vnd
FROM top_group_sales
ORDER BY
    region,
    amount_vnd DESC NULLS LAST,
    sold_on DESC,
    sale_id DESC;
~~~

The result is **one row per region with sales**, in deterministic order: `sale_id` **3, 8, 14, 11** for Bac, Nam, Tay, Trung respectively.

**`DISTINCT ON (region)`** means "after sorting by `ORDER BY`, keep the first row of each `region`." In PostgreSQL, the `DISTINCT ON` expressions must match the **leftmost expressions of `ORDER BY`**, which is why the query begins with **`ORDER BY region, ...`**.

To exclude groups without known amounts:

~~~sql
SELECT DISTINCT ON (region)
    region, sale_id, sold_on, amount_vnd
FROM top_group_sales
WHERE amount_vnd IS NOT NULL
ORDER BY region,
         amount_vnd DESC,
         sold_on DESC,
         sale_id DESC;
~~~

This keeps only **3, 8, 11**.

**`DISTINCT ON` does not keep ties.** It picks strictly **one row** per group according to the sort order; without a full tie-breaker, the chosen row can be unstable.

This is **PostgreSQL-specific syntax**, not portable verbatim to MySQL, SQL Server, or SQLite. For cross-dialect SQL, **`ROW_NUMBER`** or correlated subqueries port much more cleanly.

## 12. Groups with Zero Records and All-NULL Groups

So far we grouped directly from **`top_group_sales`**. Consequently, **`Hai dao`** never appeared in `GROUP BY`: it has no sales rows to form a group in that table.

If a report must display **every configured region**, even with zero sales, start from **`top_group_regions`**.

### 12.1. Showing MAX Even for Regions with Zero Sales

~~~sql
SELECT
    r.region,
    COUNT(s.sale_id) AS sale_count,
    COUNT(s.amount_vnd) AS known_amount_count,
    MAX(s.amount_vnd) AS max_amount_vnd
FROM top_group_regions AS r
LEFT JOIN top_group_sales AS s
    ON s.region = r.region
GROUP BY r.region
ORDER BY r.region;
~~~

Result:

| region | sale_count | known_amount_count | max_amount_vnd |
| --- | ---: | ---: | ---: |
| Bac | 5 | 4 | 900000 |
| Hai dao | 0 | 0 | NULL |
| Nam | 4 | 4 | 750000 |
| Tay | 2 | 0 | NULL |
| Trung | 3 | 3 | 400000 |

**Hai dao** has `sale_count = 0` (no sales at all). **Tay** has `sale_count = 2` yet `known_amount_count = 0` (**sales exist, amounts unknown**). Both show `MAX = NULL`, with very different meanings.

**`COUNT(s.sale_id)`** is used instead of `COUNT(*)` because `LEFT JOIN` emits one `NULL`-padded row for unmatched regions; `COUNT(*)` for Hai dao would return 1 instead of the true count 0.

### 12.2. Returning One Representative Row per Region with LEFT JOIN LATERAL

PostgreSQL supports **`LATERAL`**, allowing a subquery in `FROM` to reference rows from preceding sources. Pairing it with **`LEFT JOIN LATERAL`** preserves all five regions while picking at most one top sale:

~~~sql
SELECT
    r.region,
    s.sale_id,
    s.seller_id,
    s.sold_on,
    s.amount_vnd
FROM top_group_regions AS r
LEFT JOIN LATERAL (
    SELECT
        x.sale_id,
        x.seller_id,
        x.sold_on,
        x.amount_vnd
    FROM top_group_sales AS x
    WHERE x.region = r.region
    ORDER BY
        x.amount_vnd DESC NULLS LAST,
        x.sold_on DESC,
        x.sale_id DESC
    LIMIT 1
) AS s ON TRUE
ORDER BY r.region;
~~~

Result has **five rows**:

| region | sale_id | amount_vnd | Meaning |
| --- | ---: | ---: | --- |
| Bac | 3 | 900000 | Highest amount, tie broken by date |
| Hai dao | NULL | NULL | Zero transactions |
| Nam | 8 | 750000 | Highest amount, tie broken by date |
| Tay | 14 | NULL | Representative sale chosen, amount unknown |
| Trung | 11 | 400000 | Highest amount, tie broken by date |

Thanks to **`LEFT JOIN`**, Hai dao still gets a row even though the subquery yields nothing. For Tay, the subquery finds two rows and picks the latest date.

If policy requires **identifying a maximum only when a known amount exists**, add:

~~~sql
AND x.amount_vnd IS NOT NULL
~~~

to the `WHERE` **inside `LATERAL`**. Then both Tay and Hai dao show `sale_id = NULL`, while a separate control report using `sale_count`/`known_amount_count` can still distinguish the two causes.

### 12.3. Do Not Blindly Treat NULL Equals NULL in JOIN MAX

Some developers try replacing:

~~~sql
s.amount_vnd = m.max_amount_vnd
~~~

with null-safe equality:

~~~sql
s.amount_vnd IS NOT DISTINCT FROM m.max_amount_vnd
~~~

In PostgreSQL, that causes **both Tay sales with `amount = NULL`** to match `max_amount = NULL`. That is merely a **convention treating two missing values as indistinguishable**, **not** proof that those sales share a real numeric maximum.

If the goal is "greatest known amount," filter **`IS NOT NULL`** cleanly. If you genuinely want all rows from all-`NULL` groups included, state that as an explicit rule and document it clearly.

## 13. "Latest per Group" and Timestamp Ties

Not every maximum-per-group problem involves money. Example: **the most recent transaction in each region**.

To **keep all transactions sharing the latest date**, use a correlated subquery:

~~~sql
SELECT
    s.region, s.sale_id, s.sold_on, s.amount_vnd
FROM top_group_sales AS s
WHERE s.sold_on = (
    SELECT MAX(x.sold_on)
    FROM top_group_sales AS x
    WHERE x.region = s.region
)
ORDER BY s.region, s.sale_id;
~~~

On our current data:

| region | sale_id | sold_on |
| --- | ---: | --- |
| Bac | 5 | 2026-04-05 |
| Nam | 9 | 2026-04-07 |
| Tay | 14 | 2026-04-05 |
| Trung | 12 | 2026-04-10 |

This returns the **latest date**, not the **largest amount**. In Bac, the latest sale is 5 with `amount = NULL`, while the highest-amount sales are 2 and 3.

If multiple sales occur on that latest date, the query returns **all of them**. For strictly one latest row, use `ROW_NUMBER`:

~~~sql
WITH latest AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY sold_on DESC, sale_id DESC
        ) AS rn
    FROM top_group_sales AS s
)
SELECT region, sale_id, sold_on, amount_vnd
FROM latest
WHERE rn = 1
ORDER BY region;
~~~

Here the larger `sale_id` acts as the **tie-breaker if two records share the same date**.

### Never Combine MAX(amount) and MAX(date) to Pick One Transaction

When you need **the highest-amount transaction, breaking ties by latest date**, sort by:

~~~sql
ORDER BY amount_vnd DESC NULLS LAST, sold_on DESC, sale_id DESC
~~~

Never write:

~~~sql
-- Does NOT identify a single transaction achieving two independent maxima.
SELECT region, MAX(amount_vnd), MAX(sold_on)
FROM top_group_sales
GROUP BY region;
~~~

Tie-breaking rules must apply **within the rows that tied on the primary criterion**, not by independently grabbing column-wise maxima.

## 14. Grouping by Multiple Columns

Many reports need the maximum for **each `(region, sale_status)` pair**, not `region` alone. The mechanics are identical, as long as every grouping key appears in the correlation or `JOIN` predicates.

### 14.1. Correlated Subquery with Composite Key

~~~sql
SELECT
    s.region,
    s.sale_status,
    s.sale_id,
    s.amount_vnd
FROM top_group_sales AS s
WHERE s.amount_vnd = (
    SELECT MAX(x.amount_vnd)
    FROM top_group_sales AS x
    WHERE x.region = s.region
      AND x.sale_status = s.sale_status
)
ORDER BY s.region, s.sale_status, s.sale_id;
~~~

Each **`(region, sale_status)`** pair has its own `MAX`:

- Bac/paid has max **900000** (`sale_id` **2, 3**).
- Bac/pending has max **300000** (`sale_id` **4**).
- Nam/paid has max **750000** (`sale_id` **6, 8**).
- Nam/pending has max **100000** (`sale_id` **9**).

All-`NULL` groups emit no rows under `= MAX`.

### 14.2. Joining a Two-Column MAX Table

~~~sql
WITH maxima AS (
    SELECT
        region,
        sale_status,
        MAX(amount_vnd) AS max_amount_vnd
    FROM top_group_sales
    GROUP BY region, sale_status
)
SELECT
    s.region,
    s.sale_status,
    s.sale_id,
    s.amount_vnd
FROM top_group_sales AS s
JOIN maxima AS m
    ON m.region = s.region
   AND m.sale_status = s.sale_status
   AND m.max_amount_vnd = s.amount_vnd
ORDER BY s.region, s.sale_status, s.sale_id;
~~~

Joining on `region` while omitting **`sale_status`** could compare a `pending` row against a `paid` maximum, or multiply rows across status groups. Matching **all grouping keys** is mandatory.

### 14.3. ROW_NUMBER with Multi-Column PARTITION BY

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY region, sale_status
            ORDER BY amount_vnd DESC NULLS LAST,
                     sold_on DESC,
                     sale_id DESC
        ) AS rn
    FROM top_group_sales AS s
)
SELECT region, sale_status, sale_id, amount_vnd
FROM ranked
WHERE rn = 1
ORDER BY region, sale_status;
~~~

This returns **one transaction per `(region, sale_status)` combination present in the table**, per the tie-breaker. If you want **all ties**, switch to `RANK` on **`amount_vnd`** and specify `NULL` handling.

## 15. Valid Subset Only: Filter Before Computing MAX

Suppose sales leadership wants the **largest paid transaction** per region. Pending transactions must be excluded **from the comparison set itself**, not just filtered out after computing `MAX`.

Correlated subquery:

~~~sql
SELECT
    s.region, s.sale_id, s.amount_vnd, s.sale_status
FROM top_group_sales AS s
WHERE s.sale_status = 'paid'
  AND s.amount_vnd IS NOT NULL
  AND s.amount_vnd = (
      SELECT MAX(x.amount_vnd)
      FROM top_group_sales AS x
      WHERE x.region = s.region
        AND x.sale_status = 'paid'
  )
ORDER BY s.region, s.sale_id;
~~~

Both **`sale_status = 'paid'`** predicates matter:

1. Outer `WHERE`: outputs only `paid` sales.
2. Inner `WHERE`: computes `MAX` **over the `paid` subset**, not across all statuses in the region.

In our sample data, the winning rows happen not to change. Yet if a `pending` sale ever exceeded every `paid` sale, omitting the inner filter would make **zero `paid` sales equal the all-status `MAX`**, causing the entire region to vanish from the output.

A clean way to keep both sides aligned is defining the eligible population **once** in a CTE:

~~~sql
WITH eligible_sales AS (
    SELECT *
    FROM top_group_sales
    WHERE sale_status = 'paid'
      AND amount_vnd IS NOT NULL
),
maxima AS (
    SELECT region, MAX(amount_vnd) AS max_amount_vnd
    FROM eligible_sales
    GROUP BY region
)
SELECT
    s.region, s.sale_id, s.amount_vnd
FROM eligible_sales AS s
JOIN maxima AS m
    ON m.region = s.region
   AND m.max_amount_vnd = s.amount_vnd
ORDER BY s.region, s.sale_id;
~~~

The CTE guarantees **the `MAX` input** and **the detail-lookup input** obey the exact same eligibility criteria.

## 16. Distinguishing "Top 1," "Top N," and "Top N with Ties"

Before writing SQL, verify which of these outputs the question asks for:

| Requirement | Appropriate tool | Result when two rows tie at the top |
| --- | --- | --- |
| **The `MAX` value** of each group | `GROUP BY + MAX` | One numeric value per group |
| **All rows equal to `MAX`** | Correlated `MAX`, `MAX + JOIN`, `NOT EXISTS`, `RANK = 1` | Keeps **both** |
| **One representative row** per group | `ROW_NUMBER = 1`, `DISTINCT ON`, subquery `ORDER BY LIMIT 1` | Picks **one** via tie-breaker |
| **Exactly top N rows** per group | `ROW_NUMBER <= N` | At most N rows; may split ties |
| **Top N ranks** with ties | `RANK <= N` | Can return fewer or more than N rows |
| **Top N distinct price levels** | `DENSE_RANK <= N` | Can return more than N rows |

For example, given amounts **900, 900, 500, 300**:

- **`ROW_NUMBER <= 2`:** takes the first two rows—both 900.
- **`RANK <= 2`:** also takes only the two 900 rows, because the next rank is 3.
- **`DENSE_RANK <= 2`:** takes **three rows**—two 900 rows and one 500 row.

Asking for "top 2 price levels" while simultaneously capping at 2 rows is **contradictory under ties**. Decide whether row count or keeping complete ties wins.

### FETCH FIRST ... WITH TIES Does Not Partition by Group

Some engines support **`FETCH FIRST n ROWS WITH TIES`** or an equivalent clause. Applied at the outer query level, it keeps ties at the **boundary of the global `ORDER BY`**, **never resetting `n` per region**.

Thus you cannot solve **greatest row per group** with a single table-wide `FETCH FIRST 1 ROW WITH TIES`. To rank per region, use **`PARTITION BY`** or a per-group subquery.

## 17. Performance and Indexes

Different SQL formulations can produce identical logical results while differing in execution plans depending on data scale and indexes.

### 17.1. Index Supporting Per-Region Top Sale Lookups

In PostgreSQL, you can create:

~~~sql
CREATE INDEX idx_top_group_sales_region_amount
    ON top_group_sales (
        region,
        amount_vnd DESC NULLS LAST,
        sold_on DESC,
        sale_id DESC
    );
~~~

Why each column:

- **`region`** is the group key for filtering to one region.
- **`amount_vnd DESC NULLS LAST`** matches descending non-`NULL` amount order.
- **`sold_on DESC, sale_id DESC`** matches the single-row tie-breakers.

A query like:

~~~sql
SELECT sale_id, sold_on, amount_vnd
FROM top_group_sales
WHERE region = 'Bac'
ORDER BY amount_vnd DESC NULLS LAST,
         sold_on DESC,
         sale_id DESC
LIMIT 1;
~~~

can be served efficiently by that composite index on a large table. It can assist other query shapes too, though **there is no guarantee every `MAX`/`NOT EXISTS`/window query uses that index identically**.

On our 14-row sample table, PostgreSQL will likely pick a **sequential scan** because it is cheapest. That does not mean the index is useless; test plans on representative data volumes.

### 17.2. Comparing with EXPLAIN

~~~sql
EXPLAIN
SELECT s.sale_id, s.region, s.amount_vnd
FROM top_group_sales AS s
WHERE s.amount_vnd = (
    SELECT MAX(x.amount_vnd)
    FROM top_group_sales AS x
    WHERE x.region = s.region
);
~~~

Or:

~~~sql
EXPLAIN
WITH maxima AS (
    SELECT region, MAX(amount_vnd) AS max_amount_vnd
    FROM top_group_sales
    GROUP BY region
)
SELECT s.sale_id, s.region, s.amount_vnd
FROM top_group_sales AS s
JOIN maxima AS m
    ON m.region = s.region
   AND m.max_amount_vnd = s.amount_vnd;
~~~

**`EXPLAIN`** prints the estimated plan. **`EXPLAIN ANALYZE`** executes the query to capture actual timings, so use caution on data-modifying or heavy production queries. Examples here are pure `SELECT`s.

Do not assume "correlated subqueries are always slow because they run once per row." Optimizers can rewrite them or exploit indexes; conversely, even concise syntax can scan huge volumes if poorly indexed. Measure rather than guess.

### 17.3. Many Groups with Few Rows per Group

**`GROUP BY MAX + JOIN`** works well when computing `MAX` once across many groups and returning all tied maxima.

**`ROW_NUMBER`** is convenient when returning one row with detail columns and tie-breakers.

**`LEFT JOIN LATERAL ... LIMIT 1`** works nicely when you have an explicit list of groups and want one row per group—especially with an index supporting fast top-1 lookup per group key. Actual efficiency depends on group count, skew, and plan choices.

### 17.4. Correctness First, Speed Second

A blazingly fast query that **silently drops ties** or **treats `NULL` as a maximum** is still wrong. Always lock down exact expected output—especially around **ties, missing data, empty groups, and eligibility filters**—before optimizing.

## 18. SQL Dialect Differences

The core idea of **per-group `MAX` + detail retrieval** works everywhere, while top-row syntax and `NULL` sort ordering vary.

| DBMS | MAX + subquery / JOIN | ROW_NUMBER, RANK | Top-row limiting syntax | Notes |
| --- | --- | --- | --- | --- |
| **PostgreSQL 15+** | Yes | Yes | `LIMIT`, `FETCH`; PostgreSQL-specific **`DISTINCT ON`** | Supports **`NULLS FIRST/LAST`**, `LATERAL` |
| **MySQL 8.0** | Yes | Yes (window functions in 8.0) | `LIMIT` | No `DISTINCT ON`; `NULL` sort order in `ORDER BY` differs |
| **SQL Server** | Yes | Yes | `TOP`, `OFFSET ... FETCH` | Uses **`CROSS/OUTER APPLY`** for per-group subqueries |
| **SQLite 3.25+** | Yes | Window functions supported | `LIMIT` | No `DISTINCT ON`; verify SQLite version |
| **Oracle Database** | Yes | Yes | `FETCH FIRST ... ROWS`; engine-specific top-N patterns | Do not copy PostgreSQL `LIMIT` verbatim |

### 18.1. ROW_NUMBER Is Often the Most Portable Choice

A widely portable pattern across modern RDBMSs:

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY amount_vnd DESC, sold_on DESC, sale_id DESC
        ) AS rn
    FROM sales AS s
)
SELECT *
FROM ranked
WHERE rn = 1;
~~~

Still, decide **`NULL` placement in `ORDER BY`**. In PostgreSQL, **`DESC` places `NULL`s first by default**, whereas other engines may place them differently. To push `NULL`s last portably across engines without `NULLS LAST`, sort via `CASE`:

~~~sql
ORDER BY
    CASE WHEN amount_vnd IS NULL THEN 1 ELSE 0 END ASC,
    amount_vnd DESC,
    sold_on DESC,
    sale_id DESC
~~~

This forces `NULL` amounts after priced rows without relying on `NULLS LAST`. Depending on the engine and optimizer, that expression can affect index usage, so check plans if performance is critical.

### 18.2. SQL Server: TOP and OUTER APPLY

When SQL Server needs one representative sale per region from a regions catalog table, **`OUTER APPLY`** fits well:

~~~sql
-- SQL Server example, assuming dbo.regions and dbo.sales exist.
SELECT
    r.region,
    s.sale_id,
    s.sold_on,
    s.amount_vnd
FROM dbo.regions AS r
OUTER APPLY (
    SELECT TOP (1)
        x.sale_id, x.sold_on, x.amount_vnd
    FROM dbo.sales AS x
    WHERE x.region = r.region
    ORDER BY
        CASE WHEN x.amount_vnd IS NULL THEN 1 ELSE 0 END,
        x.amount_vnd DESC,
        x.sold_on DESC,
        x.sale_id DESC
) AS s;
~~~

**`OUTER APPLY`** corresponds closely to PostgreSQL's **`LEFT JOIN LATERAL`**: it retains regions with zero sales. Syntax and plans are SQL Server-specific and do not run verbatim in PostgreSQL.

### 18.3. MySQL 8.0 and SQLite: Subqueries or Windows

Example keeping ties with `RANK`:

~~~sql
WITH ranked AS (
    SELECT
        s.*,
        RANK() OVER (
            PARTITION BY region
            ORDER BY amount_vnd DESC
        ) AS amount_rank
    FROM sales AS s
    WHERE amount_vnd IS NOT NULL
)
SELECT region, sale_id, amount_vnd
FROM ranked
WHERE amount_rank = 1;
~~~

In MySQL 8.0 and SQLite with window functions, this pattern applies cleanly to the corresponding schema. On older SQLite releases lacking window functions, use **correlated `MAX`**, **`MAX + JOIN`**, or **`NOT EXISTS`**.

### 18.4. DISTINCT ON Is PostgreSQL-Specific

~~~sql
SELECT DISTINCT ON (region) *
FROM top_group_sales
ORDER BY region, amount_vnd DESC NULLS LAST,
         sold_on DESC, sale_id DESC;
~~~

This is not portable to MySQL, SQL Server, or SQLite. When porting, replace it with `ROW_NUMBER()` using `PARTITION BY` and filtering `rn = 1`.

## 19. Common Mistakes

| Misconception or bad pattern | Consequence | Fix |
| --- | --- | --- |
| `SELECT region, sale_id, MAX(amount) GROUP BY region` | Cannot determine which `sale_id` belongs to `MAX`, or rejected by DBMS | Use a subquery, `JOIN`, or window function for detail rows |
| Treating `MAX(amount)` and `MAX(date)` as the same record | Combines two independent maxima into a phantom row | Rank rows using multi-criteria ordering |
| Omitting `x.region = s.region` in the subquery | Computes table-wide `MAX` instead of per-group `MAX` | Include the correlation key explicitly |
| Joining the `MAX` table on `amount` alone | Cross-matches across groups sharing the same amount | Join on both group key and `MAX` value |
| Using `ROW_NUMBER = 1` to list **all tied winners** | Drops tied top rows | Use `RANK = 1`, `MAX + JOIN`, or correlated `MAX` |
| Using `RANK ORDER BY amount, sale_id` while wanting ties on `amount` | Unique `sale_id` breaks every tie | `RANK` only on the columns defining a tie |
| `ORDER BY amount DESC LIMIT 1` without tie-breakers | Unstable winner when amounts tie | Add date and unique primary key to `ORDER BY` |
| Ignoring `NULL` in `NOT EXISTS` | `NULL`-amount row has nothing beating it and poses as maximum | Filter `IS NOT NULL` or define missing-data policy |
| Treating `NULL = NULL` as `TRUE` in `JOIN MAX` | Confuses all-`NULL` groups with true numeric maxima | Clarify `NULL` semantics before using null-safe equality |
| Forgetting groups with zero sales | Missing regions vanish from `GROUP BY` on facts | Start from catalog table with `LEFT JOIN`/`LATERAL` |
| Using `COUNT(*)` after `LEFT JOIN` to count facts | Empty groups get counted as 1 | Use `COUNT(fact_key)` |
| Filtering status outside while `MAX` runs over all statuses | Misses winners within the eligible subset | Filter the same population in both places (e.g., via CTE) |
| Using `DENSE_RANK <= 2` expecting at most two rows | Can return more than two rows under ties | Distinguish top N rows vs. top N price levels |
| Using table-wide `FETCH FIRST 1 WITH TIES` for per-group top 1 | Applies globally, does not reset per group | Use `PARTITION BY` or per-group subquery |
| Forgetting `NULLS LAST` on `DESC` in PostgreSQL | `NULL` can sort ahead of real numbers | Add `NULLS LAST` or a `CASE` expression |
| Slapping `DISTINCT` on to collapse valid ties | Hides legitimate tied records | Keep all rows or define a tie-breaker |
| Confusing optimization with correctness | Fast query returning wrong rows | Nail down ties, `NULL`s, and logic first, then run `EXPLAIN` |

## 20. Practice Exercises

Use **`top_group_sales`** and **`top_group_regions`** from Section 2 in PostgreSQL.

1. Compute `MAX(amount_vnd)` by `region`. Why is Tay's `MAX = NULL`? Why does Hai dao not appear in `GROUP BY` on sales?
2. Use a **correlated subquery** to fetch all sales whose `amount_vnd` equals their region's `MAX`. Record the six `sale_id`s returned.
3. Rewrite Exercise 2 using a **per-group `MAX` CTE + `JOIN`**. Explain why both `region` and `amount_vnd` must be joined.
4. Rewrite Exercise 2 using **`NOT EXISTS`**: no sale in the same region has a larger amount. Add the proper `NULL` guard.
5. Remove `s.amount_vnd IS NOT NULL` from Exercise 4's `NOT EXISTS` query. Explain why a `NULL`-amount sale falsely appears as a maximum.
6. Write `ROW_NUMBER() OVER (PARTITION BY region ORDER BY amount_vnd DESC NULLS LAST, sold_on DESC, sale_id DESC)`. Filter `rn = 1` and explain why sales **3, 8, 11, 14** are selected.
7. Use `RANK` ordered by **`amount_vnd DESC`** (non-`NULL` amounts only) and filter `rank = 1`. Compare the row count with `ROW_NUMBER`.
8. Build a ranking table for Bac showing `ROW_NUMBER`, `RANK`, and `DENSE_RANK`. Explain the sequences **1,2,3,4**, **1,1,3,4**, and **1,1,2,3**.
9. Use `DENSE_RANK <= 2` to get the top two **distinct price levels** per region; compare with `ROW_NUMBER <= 2`.
10. Add `sale_id` to `RANK`'s `ORDER BY` and filter `rank = 1`. Why does the number of tied rows drop?
11. Use PostgreSQL's **`DISTINCT ON (region)`** to pick one sale per region. Include `ORDER BY` to make the result deterministic.
12. `LEFT JOIN` from **`top_group_regions`** to sales, computing **`COUNT(sale_id)`**, **`COUNT(amount_vnd)`**, and `MAX`. Contrast Tay and Hai dao.
13. Use **`LEFT JOIN LATERAL ... ORDER BY ... LIMIT 1`** to display all five regions including Hai dao; explain the `NULL` `sale_id`.
14. Write a query retrieving the **sale with the latest `sold_on`** per region. Compare with the highest-`amount_vnd` sales.
15. Use correlated `MAX` with **two grouping keys `(region, sale_status)`**. Why are both correlation conditions required?
16. Insert a huge **`pending`** sale into a separate practice region, then demonstrate why "maximum `paid` sale" must filter `paid` **inside the `MAX` calculation**.
17. Write a query selecting one row only in regions with known `amount_vnd`; if a region is all-`NULL`, return no representative sale.
18. Create the index `(region, amount_vnd DESC NULLS LAST, sold_on DESC, sale_id DESC)` and run `EXPLAIN` on a top-1 query.
19. Convert a `DISTINCT ON` query into `ROW_NUMBER` form so it works on another SQL engine.
20. Write a one-row-per-group query for SQL Server using `ROW_NUMBER` or `OUTER APPLY + TOP (1)`.

### Self-Check

**Q1:** Does `MAX(amount_vnd)` grouped by region automatically return the `sale_id` of the row achieving `MAX`?

**A:** **No.** `MAX` returns an aggregate value; to retrieve `sale_id` and other columns, look up matching rows via subquery/`JOIN` or rank detail rows.

**Q2:** Bac has two sales of 900,000. How many rows does `s.amount_vnd = Bac's MAX` return?

**A:** **Two rows**: `sale_id` 2 and 3.

**Q3:** Is `ROW_NUMBER = 1` suitable for listing all tied maximum rows?

**A:** **No.** It keeps strictly one row per group. Use `RANK = 1` when you want every row tied at the top ranking criterion.

**Q4:** With `ORDER BY amount_vnd DESC LIMIT 1` alone, is the chosen `sale_id` guaranteed deterministic on ties?

**A:** **No.** You need tie-breakers, ideally ending in a unique column such as `sale_id`.

**Q5:** Why must `NOT EXISTS` guard against `s.amount_vnd IS NULL`?

**A:** Because `x.amount_vnd > NULL` never evaluates to `TRUE`; without the guard, a `NULL`-amount row passes `NOT EXISTS` even though it has no known amount.

**Q6:** Why do both Tay and Hai dao show `MAX = NULL` yet mean different things?

**A:** Tay **has two sales missing amounts**; Hai dao **has zero sales**. `COUNT(sale_id)` and `COUNT(amount_vnd)` separate the two cases.

**Q7:** For "top two price levels," do `RANK` and `DENSE_RANK` always give the same output?

**A:** **No.** When the top price ties, `RANK` leaves a gap while `DENSE_RANK` does not, so `DENSE_RANK <= 2` includes the second distinct price level.

## 21. Key Takeaways

**Finding the greatest value per group** is not the same as **finding the row containing that greatest value**. To retrieve all maximum rows, you can use a **correlated subquery with `MAX`**, **`GROUP BY MAX` joined back to the table**, or **`NOT EXISTS`** to select rows beaten by none. All three methods return **multiple rows per group on ties**.

When you need **strictly one row per group**, define tie-breakers—such as **highest amount → latest date → largest `sale_id`**—then use **`ROW_NUMBER = 1`**, PostgreSQL's **`DISTINCT ON`**, or an **`ORDER BY ... LIMIT 1`** subquery. When you want to **keep all ties**, use **`RANK = 1`** ordered strictly by the tie criterion.

Always handle **`NULL`**, **all-`NULL` groups**, **empty groups**, **composite keys**, and **eligibility filters** explicitly. Finally, verify performance on your real DBMS with indexes and execution plans, and **never trade result correctness for shorter syntax or unmeasured speed**.
