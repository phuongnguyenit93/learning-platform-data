# PIVOT, UNPIVOT, and Dialect Alternatives

In SQL reporting, transactional data is typically stored in **long format** (*long/tidy format*): each row represents a transaction, a metric, or a period–value pair. Report readers, however, often prefer **wide format** (*wide format*): months, quarters, statuses, or product types become **side-by-side columns**.

For example, from these rows:

| Region | Month | Sales |
| --- | --- | ---: |
| North | 2026-01 | 100 |
| North | 2026-01 | 40 |
| North | 2026-02 | 80 |
| South | 2026-01 | 50 |

we want one row per region:

| Region | Month 01 | Month 02 |
| --- | ---: | ---: |
| North | 140 | 80 |
| South | 50 | `NULL` |

This transformation is called **PIVOT**: turning **categorical values in rows** into **column names**, usually requiring **aggregation** such as `SUM`, `COUNT`, or `MAX`. The reverse direction is **UNPIVOT**: converting multiple columns into rows of the form `(metric_name, metric_value)`.

However, SQL does not have one uniform `PIVOT`/`UNPIVOT` syntax supported identically across every DBMS. **SQL Server** and **Oracle** provide dedicated operators; **DuckDB** offers convenient pivot/unpivot syntax; **PostgreSQL** typically uses conditional aggregation or the `tablefunc.crosstab` utility; **MySQL** and **SQLite** typically rely on `CASE`/`GROUP BY` or `UNION ALL`. Behavior for `NULL`, column naming, grouping keys, and aggregation can also differ.

This lesson belongs to **Database SQL → Query Patterns → PIVOT, UNPIVOT, and Dialect Alternatives**. The goal is to understand **data shape and semantics before syntax**, then write queries suited to your target DBMS without duplicating numbers or losing information.

## 1. Long Format vs. Wide Format

### Long format

A long table might look like:

```text
region | month_start | amount
-------+-------------+--------
North  | 2026-01-01  | 100
North  | 2026-01-01  | 40
North  | 2026-02-01  | 80
South  | 2026-01-01  | 50
```

Here, `month_start` is a **column value**, not multiple separate column names. One region in one month can have multiple transactions.

### Wide format

```text
region | jan_total | feb_total
-------+-----------+----------
North  | 140       | 80
South  | 50        | NULL
```

Month category values have moved into column names. To produce `140` for North–January, we must **sum the two transactions** `100 + 40`.

### Two Transformation Directions

```text
LONG FORMAT                         WIDE FORMAT

region | month | amount             region | Jan | Feb | Mar
-------+-------+-------            -------+-----+-----+-----
North  | Jan   | 100     ───────▶   North  | 140 |  80 |  60
North  | Jan   |  40       PIVOT    South  |  50 | 100 |   0
North  | Feb   |  80
North  | Mar   |  60
South  | Jan   |  50
South  | Feb   |  75
South  | Feb   |  25
South  | Mar   |   0
                                    │
                                    │ UNPIVOT
                                    ▼
                             region | month | total
                             North  | Jan   | 140
                             North  | Feb   |  80
                             ...
```

**PIVOT followed by UNPIVOT does not necessarily restore the original transaction table.** North–January transactions were aggregated from two rows into a single cell `140`. Once aggregated, you can no longer recover the original two transactions `100` and `40` unless extra detail is retained.

### Three Components of a PIVOT

Before writing SQL, identify:

1. **Output row key** (*row/grain key*): e.g., `region`. Each target region gets one row.
2. **Values becoming columns** (*pivot key/category*): e.g., `month_start` for months 01, 02, 03.
3. **Aggregation and value expression** (*measure/aggregation*): e.g., `SUM(amount)`.

In short:

```text
PIVOT = group by row key
      + split by category
      + aggregate measure
      + name category columns
```

Skipping any of these three components easily corrupts your metrics.

## 2. PostgreSQL Practice Dataset

Create two temporary tables:

- `sales_long_257`: transactional data in long format with regions, months, sales channels, and amounts.
- `metrics_wide_257`: business metrics in wide format for practicing UNPIVOT.

Run the statements in the same **practice PostgreSQL** session. Temporary tables exist only for the current session. If tables with those names already exist, open a new session or rename them before re-running.

### 2.1. Long-Format Sales Table

```sql
CREATE TEMP TABLE sales_long_257 (
    sale_id      INTEGER PRIMARY KEY,
    region       TEXT NOT NULL,
    month_start  DATE NOT NULL,
    channel      TEXT NOT NULL,
    amount       NUMERIC(12, 2)
);

INSERT INTO sales_long_257 (
    sale_id, region, month_start, channel, amount
)
VALUES
    (1,  'North', DATE '2026-01-01', 'Online', 100.00),
    (2,  'North', DATE '2026-01-01', 'Store',   40.00),
    (3,  'North', DATE '2026-02-01', 'Online',  80.00),
    (4,  'North', DATE '2026-02-01', 'Store',     NULL),
    (5,  'North', DATE '2026-03-01', 'Store',   60.00),

    (6,  'South', DATE '2026-01-01', 'Online',  50.00),
    (7,  'South', DATE '2026-02-01', 'Store',   75.00),
    (8,  'South', DATE '2026-02-01', 'Online',  25.00),
    (9,  'South', DATE '2026-03-01', 'Online',   0.00),
    (10, 'South', DATE '2026-03-01', 'Store',     NULL),

    (11, 'East',  DATE '2026-01-01', 'Online',  30.00),
    (12, 'East',  DATE '2026-03-01', 'Store',     NULL);

SELECT sale_id, region, month_start, channel, amount
FROM sales_long_257
ORDER BY region, month_start, sale_id;
```

This dataset highlights three important states:

- **North–January:** two valid rows that should aggregate to `140`.
- **East–February:** **no transactions at all** in that month.
- **East–March:** **one transaction, but `amount = NULL`**.

Meanwhile, South–March has two transactions, `0` and `NULL`, so the sum of **known** amounts is **0**, not `NULL`.

### 2.2. Wide-Format Metrics Table

```sql
CREATE TEMP TABLE metrics_wide_257 (
    region   TEXT PRIMARY KEY,
    revenue  NUMERIC(12, 2),
    cost     NUMERIC(12, 2),
    refunds  NUMERIC(12, 2)
);

INSERT INTO metrics_wide_257 (region, revenue, cost, refunds)
VALUES
    ('North', 240.00, 180.00, NULL),
    ('South', 190.00, 130.00, 0.00),
    ('East',   30.00,   NULL, NULL);

SELECT *
FROM metrics_wide_257
ORDER BY region;
```

| region | revenue | cost | refunds |
| --- | ---: | ---: | ---: |
| East | 30 | `NULL` | `NULL` |
| North | 240 | 180 | `NULL` |
| South | 190 | 130 | 0 |

This table illustrates **three metric types** rather than three time periods. UNPIVOT applies to both cases: month columns and metric columns.

## 3. PIVOT via Conditional Aggregation: Most Portable Approach

When output columns are known upfront, the standard pattern is:

```sql
SELECT row_key,
       AGG(
           CASE WHEN category = 'A' THEN measure END
       ) AS column_a,
       AGG(
           CASE WHEN category = 'B' THEN measure END
       ) AS column_b
FROM source
GROUP BY row_key;
```

Here, `AGG` is `SUM`, `COUNT`, `MAX`, or whichever function fits the business metric.

### PostgreSQL: SUM and CASE

```sql
SELECT
    region,
    SUM(
        CASE
            WHEN month_start = DATE '2026-01-01' THEN amount
        END
    ) AS jan_total,
    SUM(
        CASE
            WHEN month_start = DATE '2026-02-01' THEN amount
        END
    ) AS feb_total,
    SUM(
        CASE
            WHEN month_start = DATE '2026-03-01' THEN amount
        END
    ) AS mar_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

Result:

| region | jan_total | feb_total | mar_total |
| --- | ---: | ---: | ---: |
| East | 30 | `NULL` | `NULL` |
| North | 140 | 80 | 60 |
| South | 50 | 100 | 0 |

Meaning:

- `GROUP BY region` defines **each output row**.
- Each `CASE` passes only one month's amounts into its `SUM`.
- When `WHEN` fails and there is no `ELSE`, `CASE` returns `NULL`.
- `SUM` ignores `NULL` inputs.
- A cell is `NULL` if that month has **no rows** or **rows whose `amount` values are all `NULL`**.

### Why Is GROUP BY Required?

If you omit `GROUP BY region` while still selecting `region` and `SUM(...)`, PostgreSQL raises an error because `region` is neither aggregated nor grouped.

In this sample, the grouping key is `region`. In a multi-tenant system, the right key may need to be `(tenant_id, region)`. Grouping solely by `region` would combine numbers across tenants that share the same region name.

**Every PIVOT cell must belong to a clearly defined data grain**; you cannot simply “flip rows and columns” without defining the level of aggregation.

## 4. PostgreSQL: PIVOT with FILTER

PostgreSQL supports `FILTER (WHERE ...)` on aggregate functions. It is often cleaner to read than multiple nested `CASE` expressions inside `SUM`.

```sql
SELECT
    region,
    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-01-01'
    ) AS jan_total,
    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-02-01'
    ) AS feb_total,
    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-03-01'
    ) AS mar_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

The output matches the `SUM(CASE...)` query in Section 3.

Read:

```sql
SUM(amount) FILTER (WHERE month_start = DATE '2026-01-01')
```

as: “Feed only January amounts into **this `SUM` call**, without changing the row set seen by other aggregates.”

### FILTER for Multiple Metrics in One Report

```sql
SELECT
    region,

    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-03-01'
    ) AS mar_total,

    COUNT(*) FILTER (
        WHERE month_start = DATE '2026-03-01'
    ) AS mar_sales_rows,

    COUNT(amount) FILTER (
        WHERE month_start = DATE '2026-03-01'
    ) AS mar_known_amount_rows

FROM sales_long_257
GROUP BY region
ORDER BY region;
```

| region | mar_total | mar_sales_rows | mar_known_amount_rows |
| --- | ---: | ---: | ---: |
| East | `NULL` | 1 | 0 |
| North | 60 | 1 | 1 |
| South | 0 | 2 | 1 |

In East–March, there is **one actual row** with a missing amount; in South–March, there is one real `0` and one missing value. Using `COUNT(*)` alongside `COUNT(amount)` distinguishes data completeness.

### FILTER Is Not Universal Across Every DBMS

PostgreSQL and supported SQLite versions implement aggregate `FILTER`. SQL Server and MySQL do not commonly support `SUM(x) FILTER (WHERE ...)`. When porting there, place `CASE` inside the aggregate function:

```sql
SUM(CASE WHEN category = 'A' THEN measure END)
```

For date examples, date literal syntax must also be adapted to the target dialect.

## 5. NULL: No Rows, All NULL, and Zero

PIVOT generates columns from a category list, while each column's aggregation still follows standard `NULL` rules.

### Three Situations in the Dataset

| region–month pair | Source Data State | `SUM(amount)` |
| --- | --- | ---: |
| East–2026-02 | No rows | `NULL` |
| East–2026-03 | One row, `amount = NULL` | `NULL` |
| South–2026-03 | Two rows, `amount = 0` and `NULL` | 0 |

**Looking only at the pivoted `SUM` column cannot distinguish “no rows” from “all `NULL`”.**

### Post-Aggregation COALESCE

If business rules dictate that every missing total should **display** as 0:

```sql
SELECT
    region,
    COALESCE(
        SUM(amount) FILTER (
            WHERE month_start = DATE '2026-01-01'
        ), 0::NUMERIC
    ) AS jan_display,
    COALESCE(
        SUM(amount) FILTER (
            WHERE month_start = DATE '2026-02-01'
        ), 0::NUMERIC
    ) AS feb_display,
    COALESCE(
        SUM(amount) FILTER (
            WHERE month_start = DATE '2026-03-01'
        ), 0::NUMERIC
    ) AS mar_display
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

Both East–February and East–March now display **0**, even though their underlying source semantics differ. This is a display policy, not a way to make incomplete data complete.

### Inner COALESCE Can Differ from Outer COALESCE

These two expressions:

```sql
COALESCE(SUM(amount) FILTER (WHERE p), 0)
```

and:

```sql
SUM(CASE WHEN p THEN COALESCE(amount, 0) END)
```

are not always identical.

- If **no rows** match `p`, the first returns `0`, while the second returns `NULL`.
- If **rows exist** matching `p` with all amounts `NULL`, both may return `0`, yet the second **turns missing data into zero before summing**.
- With `AVG`, turning `NULL` into `0` before aggregation also alters the **denominator**.

Apply `COALESCE` at the layer that matches your data policy.

## 6. Another PIVOT Pattern: Aggregating by Status or Channel

You don't have to pivot only by month. You can turn `channel` into columns:

```sql
SELECT
    region,
    SUM(amount) FILTER (
        WHERE channel = 'Online'
    ) AS online_total,
    SUM(amount) FILTER (
        WHERE channel = 'Store'
    ) AS store_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

Result:

| region | online_total | store_total |
| --- | ---: | ---: |
| East | 30 | `NULL` |
| North | 180 | 100 |
| South | 75 | 75 |

North totals: Online = 100 + 80 = 180; Store = 40 + 60 + one `NULL` = 100. South: Online = 50 + 25 + 0 = 75; Store = 75 + `NULL` = 75.

**To pivot by both month and channel**, columns represent combinations such as `jan_online`, `jan_store`, `feb_online`:

```sql
SELECT
    region,
    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-01-01'
          AND channel = 'Online'
    ) AS jan_online,

    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-01-01'
          AND channel = 'Store'
    ) AS jan_store,

    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-02-01'
          AND channel = 'Online'
    ) AS feb_online,

    SUM(amount) FILTER (
        WHERE month_start = DATE '2026-02-01'
          AND channel = 'Store'
    ) AS feb_store
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

Each cell corresponds to **one condition combination**. As multi-dimensional categories grow, column count explodes quickly; keeping long format for analysis or a dedicated BI tool is often cleaner.

## 7. Counting, Ratios, and MAX Instead of SUM

PIVOT does not always mean `SUM`. Choose the aggregate that matches the measurement.

### 7.1. Counting Transactions

```sql
SELECT
    region,
    COUNT(*) FILTER (
        WHERE month_start = DATE '2026-01-01'
    ) AS jan_transactions,
    COUNT(*) FILTER (
        WHERE month_start = DATE '2026-02-01'
    ) AS feb_transactions,
    COUNT(*) FILTER (
        WHERE month_start = DATE '2026-03-01'
    ) AS mar_transactions
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

Result:

| region | jan_transactions | feb_transactions | mar_transactions |
| --- | ---: | ---: | ---: |
| East | 1 | 0 | 1 |
| North | 2 | 2 | 1 |
| South | 1 | 2 | 2 |

`COUNT(*) FILTER` returns `0` when no rows in the region group satisfy the filter.

### 7.2. Counting Transactions with Known Amounts

```sql
COUNT(amount) FILTER (
    WHERE month_start = DATE '2026-03-01'
)
```

differs from `COUNT(*) FILTER` on rows where `amount = NULL`.

### 7.3. MAX When Each Group Has at Most One Value

If the source already guarantees at most one value per `(region, month)`, you can write:

```sql
MAX(CASE
    WHEN month_start = DATE '2026-01-01' THEN amount
END) AS jan_value
```

In our transactional table, however, North–January has **100 and 40**:

- `SUM` returns **140**.
- `MAX` returns **100**.
- `AVG` returns **70**.

No single function is “right” for every model. If the requirement is **total revenue**, choose `SUM`; if it is **largest transaction**, choose `MAX`.

If you want the *latest* status chronologically, `MAX(status)` picks **alphabetically**, not necessarily the latest record. Select the winning record by timestamp or priority before pivoting.

### 7.4. Don't Use DISTINCT to Patch a Broken Grain

`SUM(DISTINCT amount)` sums **distinct monetary values**, not distinct transactions. If two valid sales both have amount 100, `SUM(DISTINCT amount)` counts 100 only once.

When pivoted totals double, inspect join relationships and grouping keys instead of reaching for `DISTINCT`.

## 8. PIVOT Before or After JOIN? Beware Source Row Multiplication

Suppose one sale joins multiple detail rows, such as multiple promotion codes. If you write:

```sql
FROM sales AS s
JOIN sale_promotions AS p
  ON p.sale_id = s.sale_id
```

and one `sale_id` matches three `promotion` rows, that sale's amount gets repeated **three times** before entering the pivot `SUM`.

This is a **`JOIN` cardinality** bug, not a bug in the PIVOT operator.

One fix is to aggregate at the proper grain first:

```sql
-- Illustrative pattern with hypothetical tables
WITH sales_at_grain AS (
    SELECT s.sale_id,
           s.region,
           s.month_start,
           s.amount
    FROM sales AS s
),
monthly_sales AS (
    SELECT region,
           month_start,
           SUM(amount) AS month_total
    FROM sales_at_grain
    GROUP BY region, month_start
)
SELECT
    region,
    SUM(month_total) FILTER (
        WHERE month_start = DATE '2026-01-01'
    ) AS jan_total
FROM monthly_sales
GROUP BY region;
```

This illustrates **preserving the transaction grain before aggregating**; in simple cases, the `sales_at_grain` CTE isn't needed. When pulling columns from a one-to-many child table, decide how to select or pre-aggregate from it without duplicating parent events.

### Checking Grain Uniqueness

```sql
SELECT region, month_start, COUNT(*) AS source_rows
FROM sales_long_257
GROUP BY region, month_start
HAVING COUNT(*) > 1
ORDER BY region, month_start;
```

This finds `(region, month_start)` pairs with multiple rows. For **transactional data**, this is normal and PIVOT must aggregate. For a **table supposedly pre-aggregated by month**, multiple rows indicate a data issue worth investigating.

## 9. Static PIVOT vs. Dynamic PIVOT

### Static PIVOT: Known Column List

For three months:

```text
jan_total, feb_total, mar_total
```

Columns are hardcoded in SQL. This suits fixed-period reports or strict API contracts.

**Pros:** stable metadata, clean mapping to Java DTOs, ORMs, reports, type safety, and easy maintenance.

**Limit:** when a new month or category appears, you must update the query or generate new columns.

### Dynamic PIVOT: Data-Driven Columns

If you want “every month present in the data to automatically become a column”, a simple static `SELECT` cannot change its column list dynamically across standard DBMSs. Column names belong to SQL result structure and generally must be fixed when the query is parsed.

Common approaches:

1. In the application tier, query allowed categories, **generate SQL** with matching columns, and run it safely.
2. Use dynamic SQL or DBMS dynamic PIVOT features where available.
3. Return a **JSON object** or map/array of category→value pairs behind a fixed column schema.
4. Return **long data**, letting the BI/frontend layer pivot it.

### PostgreSQL: Returning JSONB Instead of Generating Dozens of Columns

```sql
WITH monthly_totals AS (
    SELECT
        region,
        TO_CHAR(month_start, 'YYYY-MM') AS month_key,
        SUM(amount) AS month_total
    FROM sales_long_257
    GROUP BY region, TO_CHAR(month_start, 'YYYY-MM')
)
SELECT
    region,
    JSONB_OBJECT_AGG(
        month_key, month_total ORDER BY month_key
    ) AS totals_by_month
FROM monthly_totals
GROUP BY region
ORDER BY region;
```

Sample output shape:

```json
{
  "region": "North",
  "totals_by_month": {
    "2026-01": 140.00,
    "2026-02": 80.00,
    "2026-03": 60.00
  }
}
```

For East:

- No February transactions → key `"2026-02"` **is absent** from JSON.
- March has a transaction whose sum is `NULL` → key `"2026-03"` holds JSON `null`.

This preserves a useful distinction between **missing key** and **key with null value** that static pivot tables often blur into a single `NULL` cell.

### Safety When Generating Dynamic SQL

Column and object identifiers **cannot be substituted via ordinary value bind parameters** like `WHERE region = ?`. If building an identifier list in dynamic SQL:

- Source categories from trusted data or a defined **allowlist**.
- Use **DBMS-specific identifier quoting**: e.g., `QUOTENAME` in SQL Server or `format('%I', identifier)` in PostgreSQL.
- Never interpolate raw user strings directly into column lists.
- Bind **filter values** with parameters instead of string concatenation.
- Cap column count, identifier length, and category count to prevent oversized queries.
- Define collision resolution if category normalization produces duplicate column names.

Dynamic SQL can be helpful, yet it is a **query-design and security problem**, not just string concatenation in a loop.

## 10. SQL Server: Native PIVOT Syntax

SQL Server supports the `PIVOT` operator in `FROM`. On an equivalently structured table in SQL Server:

```sql
-- SQL Server: SQL Server-specific syntax
SELECT
    p.region,
    p.[2026-01] AS jan_total,
    p.[2026-02] AS feb_total,
    p.[2026-03] AS mar_total
FROM (
    SELECT
        region,
        CONVERT(CHAR(7), month_start, 120) AS month_key,
        amount
    FROM sales_long_257
) AS src
PIVOT (
    SUM(amount)
    FOR month_key IN (
        [2026-01],
        [2026-02],
        [2026-03]
    )
) AS p
ORDER BY p.region;
```

**This is SQL Server code; it does not run verbatim on PostgreSQL.**

Explanation:

- Source query `src` projects only `region`, `month_key`, `amount`.
- `SUM(amount)` is the aggregate.
- `FOR month_key IN (...)` lists values becoming columns.
- `[2026-01]` is a **SQL Server quoted column identifier**, not subtraction.
- The outer `SELECT` aliases those columns to cleaner names: `jan_total`, `feb_total`, `mar_total`.

### Why Trim the Source to Only Required Columns?

A common SQL Server `PIVOT` mistake is keeping extra columns like `sale_id` or `channel` inside `src`:

```sql
-- Breaks the one-row-per-region goal:
SELECT sale_id, region, month_key, amount
FROM ...
```

SQL Server `PIVOT` implicitly groups by all remaining columns not used as the pivot or aggregate column. Keeping `sale_id` causes the output to **split into multiple rows per region** instead of one summary row.

Therefore, inside the `PIVOT` source subquery, **select only the row key, pivot key, and measure**. For one row per region, the right source has just three columns: `region`, `month_key`, and `amount`.

### Dynamic PIVOT in SQL Server

A common workflow:

1. Query distinct `month_key` values.
2. Wrap each value safely as an identifier via `QUOTENAME(month_key)`.
3. Join quoted names into an `IN (...)` list.
4. Build the dynamic `PIVOT` statement and execute via `sp_executesql`.
5. Restrict the column list to permitted reporting periods.

Example safely building the column list in modern SQL Server:

```sql
-- SQL Server: illustrates only building the identifier list
SELECT STRING_AGG(
           QUOTENAME(month_key), ','
       ) AS pivot_column_list
FROM (
    SELECT DISTINCT
        CONVERT(CHAR(7), month_start, 120) AS month_key
    FROM sales_long_257
) AS m;
```

Resulting string:

```text
[2026-01],[2026-02],[2026-03]
```

To guarantee column ordering, use an ordered aggregation mechanism (such as `WITHIN GROUP (ORDER BY ...)` where supported). This snippet is only the **preparation step**, not complete dynamic SQL.

Never pull `month_key` from untrusted input and concatenate it unescaped into a query.

## 11. Oracle: PIVOT with Explicit Value List

Oracle Database also supports `PIVOT`. Assuming a table with the same semantics and Oracle types:

```sql
-- Oracle Database
SELECT
    region,
    jan_total,
    feb_total,
    mar_total
FROM (
    SELECT region, month_start, amount
    FROM sales_long_257
)
PIVOT (
    SUM(amount)
    FOR month_start IN (
        DATE '2026-01-01' AS jan_total,
        DATE '2026-02-01' AS feb_total,
        DATE '2026-03-01' AS mar_total
    )
)
ORDER BY region;
```

Here, `DATE '2026-01-01'` matches against `month_start`, and `AS jan_total` names the output column.

One strength of native `PIVOT` is making the **aggregation → pivot key → column list** structure explicit, though you still must watch implicit grouping keys, duplicate keys, and `NULL` semantics.

### Oracle PIVOT Supports Multiple Aggregates

When you need both total amount and known count:

```sql
-- Oracle: multi-aggregate syntax example
SELECT *
FROM (
    SELECT region, month_start, amount
    FROM sales_long_257
)
PIVOT (
    SUM(amount) AS total,
    COUNT(amount) AS known_count
    FOR month_start IN (
        DATE '2026-01-01' AS jan,
        DATE '2026-02-01' AS feb
    )
);
```

Output columns combine **category alias** and **aggregate alias**, e.g. `JAN_TOTAL` and `JAN_KNOWN_COUNT` under Oracle naming rules.

Oracle also supports variants like `PIVOT XML` for dynamic categories, though its XML/metadata output and consumption model differ from static relational columns. Do not assume `PIVOT XML` automatically turns arbitrary categories into fixed SQL columns.

## 12. PostgreSQL: crosstab from tablefunc

PostgreSQL **has no native `PIVOT ... FOR ... IN ...` operator** like SQL Server/Oracle. Besides `FILTER` and `CASE`, PostgreSQL provides `crosstab` in the `tablefunc` extension.

This section is an **optional advanced topic**: the extension might not be installed or enabled, or your practice role may lack permission to create extensions. Earlier `FILTER` examples **do not require** this extension.

### 12.1. Enabling tablefunc If Permitted

```sql
-- PostgreSQL: run only if permitted in your practice environment
CREATE EXTENSION IF NOT EXISTS tablefunc;
```

If you lack privileges, do not attempt it on a production account. Continue practicing PIVOT with `SUM(...) FILTER` or `SUM(CASE...)`.

### 12.2. Two-Query crosstab

```sql
-- PostgreSQL, requires tablefunc extension
SELECT *
FROM crosstab(
    $source$
        SELECT
            region,
            TO_CHAR(month_start, 'YYYY-MM') AS month_key,
            SUM(amount)::NUMERIC AS month_total
        FROM sales_long_257
        GROUP BY region, TO_CHAR(month_start, 'YYYY-MM')
        ORDER BY 1, 2
    $source$,
    $category$
        SELECT UNNEST(
            ARRAY['2026-01', '2026-02', '2026-03']::TEXT[]
        )
    $category$
) AS pivot_result(
    region    TEXT,
    jan_total NUMERIC,
    feb_total NUMERIC,
    mar_total NUMERIC
)
ORDER BY region;
```

Explanation:

1. The first query supplies **row key** (`region`), **category** (`month_key`), and **measure** (`month_total`).
2. Since transactional data has multiple rows per region–month, we **`SUM` first** so each pair yields one value.
3. The second query lists categories in the **desired column order**.
4. `AS pivot_result(...)` declares **output column names and types**, required because `crosstab` returns generic `record`.
5. Missing categories for a row key produce `NULL` cells.

### crosstab Is Not a Substitute for GROUP BY

If the `crosstab` source still contains multiple rows for the same `(region, month_key)`, it won't guess whether to sum or count them according to business logic. Always **pre-aggregate first**, as shown above.

Also note:

- Category lists must align with output column order and types.
- Source measure types must match declared output column types.
- Mismatched or missing categories can drop or blank out cells.
- `crosstab` syntax and extension permissions aren't convenient in every environment.

For reports with three or a handful of fixed columns, `FILTER` is usually simpler and easier to maintain.

## 13. MySQL and SQLite: PIVOT with CASE

MySQL lacks a native SQL Server–style `PIVOT ... FOR ... IN ...` operator. The practical approach is `SUM(CASE...)`:

```sql
-- MySQL 8+: table with month_start of type DATE
SELECT
    region,
    SUM(
        CASE WHEN month_start = '2026-01-01'
             THEN amount END
    ) AS jan_total,
    SUM(
        CASE WHEN month_start = '2026-02-01'
             THEN amount END
    ) AS feb_total,
    SUM(
        CASE WHEN month_start = '2026-03-01'
             THEN amount END
    ) AS mar_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

`'2026-01-01'` converts cleanly in MySQL when compared against a `DATE` column; in production code, use properly typed parameters or dialect-appropriate date handling.

### SQLite with ISO TEXT Dates

SQLite does not have PostgreSQL's native `DATE` storage class. If `month_start` is stored as ISO `YYYY-MM-DD` text:

```sql
-- SQLite: assumes month_start is TEXT formatted as YYYY-MM-DD
SELECT
    region,
    SUM(CASE
        WHEN month_start = '2026-01-01' THEN amount
    END) AS jan_total,
    SUM(CASE
        WHEN month_start = '2026-02-01' THEN amount
    END) AS feb_total,
    SUM(CASE
        WHEN month_start = '2026-03-01' THEN amount
    END) AS mar_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

SQLite also supports `FILTER` in modern versions, though `SUM(CASE...)` remains the easiest pattern to keep portable across engines.

### Don't Blindly Copy Date Literals Across Dialects

Some engines support `DATE '2026-01-01'`, while others use different functions or casting rules. Moreover, when the source column is `TIMESTAMP`, comparing equal to the first day of the month **misses** all transactions later in the month. Define the full period:

```sql
-- PostgreSQL: when source has timestamp column sold_at
WHERE sold_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND sold_at <  TIMESTAMP '2026-02-01 00:00:00'
```

Or normalize input timestamps:

```sql
-- PostgreSQL
DATE_TRUNC('month', sold_at)::DATE AS month_start
```

mindful of time zones when the source column is `TIMESTAMPTZ`.

**Monthly PIVOT starts by defining the month boundary and normalizing periods**, then turning categories into columns.

## 14. DuckDB: Analytical PIVOT Syntax

DuckDB provides convenient `PIVOT` syntax tailored for analytics. On an equivalent table:

```sql
-- DuckDB, not PostgreSQL:
PIVOT sales_long_257
ON strftime(month_start, '%Y-%m')
IN ('2026-01', '2026-02', '2026-03')
USING sum(amount)
GROUP BY region;
```

Meaning:

- `ON ...` specifies the category becoming columns.
- `IN (...)` lists target categories.
- `USING sum(amount)` selects the aggregate.
- `GROUP BY region` defines each row per region.

DuckDB also supports a shorter form where categories can be inferred directly from data in suitable situations. This is a **DuckDB dialect feature**, not a universal SQL capability.

Despite concise syntax, concerns around **duplicate keys**, `NULL`s, category counts, and post-pivot reversibility remain the same.

## 15. Quick Comparison of PIVOT Approaches

| DBMS | Common Approach | Notes |
| --- | --- | --- |
| **PostgreSQL** | `SUM(CASE...)`; `SUM(...) FILTER (WHERE ...)` | Readable, static columns; `tablefunc.crosstab` available if extension enabled |
| **SQL Server** | `PIVOT (SUM(...) FOR category IN (...))` | `PIVOT` source should contain only row key, category, and measure to avoid unintended groups |
| **Oracle Database** | `PIVOT (SUM(...) FOR category IN (...))` | Supports multiple aggregates and advanced variants like `PIVOT XML` |
| **MySQL** | `SUM(CASE...)` | Dynamic column lists usually need dynamic SQL or application-side pivoting |
| **SQLite** | `SUM(CASE...)`, `FILTER` in supported versions | Date storage and dynamic typing rules differ from PostgreSQL |
| **DuckDB** | `PIVOT ... ON ... USING ... GROUP BY ...` | Convenient for analytics, with built-in dynamic pivot options |

**Conditional aggregation** is generally the most portable baseline. Yet “rewritable with `CASE`” doesn't mean every function, type system, and edge behavior matches identically across DBMSs.

---

## 16. UNPIVOT: Turning Columns into Rows

UNPIVOT reverses PIVOT at the **data-shape** level.

From:

| region | revenue | cost | refunds |
| --- | ---: | ---: | ---: |
| North | 240 | 180 | `NULL` |
| South | 190 | 130 | 0 |

to:

| region | metric_name | metric_value |
| --- | --- | ---: |
| North | revenue | 240 |
| North | cost | 180 |
| North | refunds | `NULL` |
| South | revenue | 190 |
| South | cost | 130 |
| South | refunds | 0 |

Each source column produces:

- **Metric name:** `'revenue'`, `'cost'`, `'refunds'`.
- **Metric value:** value from the corresponding column.

In UNPIVOT, distinguish **keeping `NULL`s** vs. **dropping `NULL`s**. Native `UNPIVOT` operators often **drop `NULL` cells by default**, whereas `UNION ALL` or `VALUES` preserves them unless explicitly filtered.

### Don't Assume UNPIVOT Is Only for Months

UNPIVOT is useful for:

- Survey tables with `answer_q1`, `answer_q2`, `answer_q3`.
- Metrics tables with `revenue`, `cost`, `refunds`.
- Skill/score tables with columns per subject.
- Legacy reporting tables with `jan`, `feb`, `mar`.
- Configuration tables flattening attributes into key–value pairs.

Still, not every wide table should be unpivoted. If columns hold incompatible types (dates, numbers, booleans, JSON), forcing them into one shared `metric_value` column sacrifices schema strictness.

## 17. PostgreSQL: UNPIVOT via CROSS JOIN LATERAL (VALUES ...)

PostgreSQL lacks a SQL Server/Oracle-style `UNPIVOT` operator, yet you can expand each wide row into multiple rows with `CROSS JOIN LATERAL`:

```sql
SELECT
    m.region,
    v.metric_name,
    v.metric_value
FROM metrics_wide_257 AS m
CROSS JOIN LATERAL (
    VALUES
        ('revenue'::TEXT, m.revenue),
        ('cost'::TEXT,    m.cost),
        ('refunds'::TEXT, m.refunds)
) AS v(metric_name, metric_value)
ORDER BY m.region, v.metric_name;
```

Each row `m` emits **three `v` rows**:

- `('revenue', m.revenue)`.
- `('cost', m.cost)`.
- `('refunds', m.refunds)`.

Result has all nine rows:

| region | metric_name | metric_value |
| --- | --- | ---: |
| East | cost | `NULL` |
| East | refunds | `NULL` |
| East | revenue | 30 |
| North | cost | 180 |
| North | refunds | `NULL` |
| North | revenue | 240 |
| South | cost | 130 |
| South | refunds | 0 |
| South | revenue | 190 |

**LATERAL** lets expressions inside `VALUES` reference columns from the preceding `m` table in `FROM`.

### Is the LATERAL Keyword Always Required?

In PostgreSQL, certain functions and constructs in `FROM` allow correlation by special rules. Writing `CROSS JOIN LATERAL (VALUES ...)` is **explicit and readable**, clearly stating: “for each row `m`, emit these name–value pairs”.

### Dropping NULL Cells

```sql
SELECT m.region, v.metric_name, v.metric_value
FROM metrics_wide_257 AS m
CROSS JOIN LATERAL (
    VALUES
        ('revenue'::TEXT, m.revenue),
        ('cost'::TEXT,    m.cost),
        ('refunds'::TEXT, m.refunds)
) AS v(metric_name, metric_value)
WHERE v.metric_value IS NOT NULL
ORDER BY m.region, v.metric_name;
```

Result drops to **5 rows**:

- East: revenue 30.
- North: revenue 240, cost 180.
- South: revenue 190, cost 130, refunds 0.

South's `refunds = 0` **is retained** because `0` is not `NULL`.

### UNPIVOT with Mixed Column Types

Here, all three columns are `NUMERIC(12,2)`, so `metric_value` keeps a single numeric type. If one column is `TEXT` and another is `DATE`, `VALUES` must find a compatible common type or raise a type error.

You can cast all values to `TEXT` for display-only output:

```sql
SELECT m.region,
       v.attribute_name,
       v.attribute_text
FROM metrics_wide_257 AS m
CROSS JOIN LATERAL (
    VALUES
        ('revenue', m.revenue::TEXT),
        ('cost',    m.cost::TEXT),
        ('refunds', m.refunds::TEXT)
) AS v(attribute_name, attribute_text);
```

Once monetary values are cast to `TEXT`, do not sum that column without validating and casting back. For analytical pipelines needing arithmetic, preserve `NUMERIC` whenever possible.

## 18. UNPIVOT via UNION ALL: High Portability

Without native `UNPIVOT` or `LATERAL`, select each column separately and combine with `UNION ALL`:

```sql
SELECT region,
       'revenue' AS metric_name,
       revenue AS metric_value
FROM metrics_wide_257

UNION ALL

SELECT region,
       'cost' AS metric_name,
       cost AS metric_value
FROM metrics_wide_257

UNION ALL

SELECT region,
       'refunds' AS metric_name,
       refunds AS metric_value
FROM metrics_wide_257

ORDER BY region, metric_name;
```

Output matches the `LATERAL VALUES` example: **9 rows**, including `NULL` cells.

### Why UNION ALL Instead of UNION?

`UNION ALL` keeps **every generated row** from all columns. `UNION` also deduplicates across **all output columns**.

With distinct metric names here, equal values wouldn't collide; yet if data or naming produces two identical output rows, `UNION` silently drops one. Normally **UNPIVOT is not deduplication**, so `UNION ALL` expresses the intent accurately and avoids unnecessary deduplication overhead.

### Dropping NULLs with UNION ALL

Use a CTE:

```sql
WITH long_metrics AS (
    SELECT region, 'revenue' AS metric_name, revenue AS metric_value
    FROM metrics_wide_257

    UNION ALL

    SELECT region, 'cost', cost
    FROM metrics_wide_257

    UNION ALL

    SELECT region, 'refunds', refunds
    FROM metrics_wide_257
)
SELECT region, metric_name, metric_value
FROM long_metrics
WHERE metric_value IS NOT NULL
ORDER BY region, metric_name;
```

Filtering outside improves readability and avoids repeating `WHERE <column> IS NOT NULL` in every branch.

### Source Scan Cost

Depending on the DBMS and plan, a three-branch `UNION ALL` may scan the source table multiple times. `CROSS JOIN LATERAL VALUES` or row-generation constructs express scanning each row once and expanding it. Measure actual performance rather than assuming one form is universally faster.

## 19. SQL Server: Native UNPIVOT Syntax

SQL Server supports `UNPIVOT`:

```sql
-- SQL Server:
SELECT
    u.region,
    u.metric_name,
    u.metric_value
FROM (
    SELECT region, revenue, cost, refunds
    FROM metrics_wide_257
) AS src
UNPIVOT (
    metric_value
    FOR metric_name IN ([revenue], [cost], [refunds])
) AS u
ORDER BY u.region, u.metric_name;
```

Meaning:

- `metric_value` is the unpivoted value column.
- `metric_name` holds the **source column name**.
- `IN ([revenue], [cost], [refunds])` lists columns to convert into rows.
- `region` is retained as the entity identifier.

### SQL Server UNPIVOT Drops NULLs by Default

On our sample dataset, SQL Server `UNPIVOT` discards `NULL` cells. It returns **5 rows**, not 9 like unfiltered PostgreSQL `UNION ALL` or `LATERAL VALUES`.

This matters if a `NULL` cell means “metric missing and requires inspection”, and the report needs **the missing metric's name** listed.

### Keeping NULLs in SQL Server

A straightforward alternative is `CROSS APPLY (VALUES ...)`:

```sql
-- SQL Server: preserves NULL values
SELECT
    m.region,
    v.metric_name,
    v.metric_value
FROM metrics_wide_257 AS m
CROSS APPLY (
    VALUES
        ('revenue', m.revenue),
        ('cost',    m.cost),
        ('refunds', m.refunds)
) AS v(metric_name, metric_value)
ORDER BY m.region, v.metric_name;
```

This emits all 9 name–value pairs with `NULL`s preserved. To exclude them, add `WHERE v.metric_value IS NOT NULL`.

**Don't swap `UNPIVOT` for `CROSS APPLY` while ignoring data types:** values inside `VALUES` must share compatible types under SQL Server type-precedence rules.

## 20. Oracle: UNPIVOT INCLUDE NULLS and EXCLUDE NULLS

Oracle provides native `UNPIVOT` and lets you explicitly choose `NULL` retention.

### Keeping NULL Cells

```sql
-- Oracle Database
SELECT
    region,
    metric_name,
    metric_value
FROM metrics_wide_257
UNPIVOT INCLUDE NULLS (
    metric_value FOR metric_name IN (
        revenue AS 'revenue',
        cost    AS 'cost',
        refunds AS 'refunds'
    )
)
ORDER BY region, metric_name;
```

With `INCLUDE NULLS`, output contains one row per listed column per region, even when values are `NULL`.

### Dropping NULL Cells

```sql
-- Oracle Database
SELECT
    region,
    metric_name,
    metric_value
FROM metrics_wide_257
UNPIVOT EXCLUDE NULLS (
    metric_value FOR metric_name IN (
        revenue AS 'revenue',
        cost    AS 'cost',
        refunds AS 'refunds'
    )
)
ORDER BY region, metric_name;
```

`EXCLUDE NULLS` explicitly specifies discarding missing cells. In Oracle, `UNPIVOT` defaults to excluding `NULL`s unless `INCLUDE NULLS` is specified.

This contrast proves that even when two engines share the `UNPIVOT` keyword, you **cannot skip checking `NULL` retention/filtering rules**.

## 21. DuckDB: Concise UNPIVOT Syntax

DuckDB supports syntax like:

```sql
-- DuckDB, not PostgreSQL:
UNPIVOT metrics_wide_257
ON revenue, cost, refunds
INTO
    NAME metric_name
    VALUE metric_value;
```

Output adds two columns:

- `metric_name`: names of unpivoted columns.
- `metric_value`: values from each column.

`region` remains as the identifying column.

When strict `NULL` preservation or fine-grained type coercion is required, verify your DuckDB version's `NULL` rules. `UNION ALL` remains straightforward whenever exact row-generation semantics matter.

## 22. MySQL and SQLite: UNPIVOT via UNION ALL

MySQL and SQLite typically use `UNION ALL` to turn fixed columns into rows:

```sql
-- MySQL or SQLite: assumes a matching metrics_wide_257 table
SELECT region, 'revenue' AS metric_name, revenue AS metric_value
FROM metrics_wide_257

UNION ALL

SELECT region, 'cost', cost
FROM metrics_wide_257

UNION ALL

SELECT region, 'refunds', refunds
FROM metrics_wide_257

ORDER BY region, metric_name;
```

To exclude missing values:

```sql
SELECT region, metric_name, metric_value
FROM (
    SELECT region, 'revenue' AS metric_name, revenue AS metric_value
    FROM metrics_wide_257
    UNION ALL
    SELECT region, 'cost', cost
    FROM metrics_wide_257
    UNION ALL
    SELECT region, 'refunds', refunds
    FROM metrics_wide_257
) AS u
WHERE metric_value IS NOT NULL
ORDER BY region, metric_name;
```

**Note:** table schemas and data types depend on your actual DBMS. The SQL above shows the transformation pattern—it does not mean the PostgreSQL temp tables from Section 2 exist in MySQL or SQLite.

## 23. PIVOT Then UNPIVOT: When Is It Reversible and When Not?

Trace the pipeline:

```text
sales_long_257
    │
    │ GROUP BY region + month, SUM(amount)
    ▼
wide_monthly_sales
    │
    │ unpivot jan/feb/mar into rows
    ▼
region | month | monthly_total
```

The final result has **one row per retained region–month pair**, **not the individual transactions**.

For North–January:

```text
Original transactions:
  sale 1: 100
  sale 2:  40

After PIVOT:
  jan_total = 140

After UNPIVOT:
  region = North, month = 2026-01, monthly_total = 140
```

Not enough information remains to recover `sale_id = 1, 2` or the separate amounts `100` and `40`.

### Single Query Doing Both Steps in PostgreSQL

```sql
WITH wide AS (
    SELECT
        region,
        SUM(amount) FILTER (
            WHERE month_start = DATE '2026-01-01'
        ) AS jan_total,
        SUM(amount) FILTER (
            WHERE month_start = DATE '2026-02-01'
        ) AS feb_total,
        SUM(amount) FILTER (
            WHERE month_start = DATE '2026-03-01'
        ) AS mar_total
    FROM sales_long_257
    GROUP BY region
)
SELECT
    w.region,
    u.month_key,
    u.monthly_total
FROM wide AS w
CROSS JOIN LATERAL (
    VALUES
        ('2026-01'::TEXT, w.jan_total),
        ('2026-02'::TEXT, w.feb_total),
        ('2026-03'::TEXT, w.mar_total)
) AS u(month_key, monthly_total)
ORDER BY w.region, u.month_key;
```

Because `wide` has three regions and `VALUES` has three months, output has **9 rows** without `NULL` filtering.

- East–February becomes a row with `monthly_total = NULL` despite having zero February transactions.
- East–March also gets `monthly_total = NULL` despite having one transaction with a missing amount.
- South–March becomes a row with `monthly_total = 0`.

**UNPIVOT cannot tell why a cell is `NULL` once PIVOT collapsed distinct scenarios into the same `NULL`.**

### When Can It Be Considered “Reversible”?

If every `(row_key, pivot_key)` pair has **at most one value**, needed values are not dropped by `NULL` policies, no categories are truncated, no data types are degraded, and no aggregation merges multiple rows, then pivot→unpivot preserves **key–value pairs** informationally (ignoring row order, since relational tables are unordered).

For transactional tables with multiple rows per category, however, treat PIVOT as a **lossy aggregation + reshape**, not a purely reversible rotation.

## 24. Handling Missing Categories and Empty Rows

A PIVOT query driven solely by the transactions table returns **only row keys present in the source**. If `West` has zero transactions yet, it won't appear after:

```sql
FROM sales_long_257
GROUP BY region
```

even though all month columns are listed.

If the report requires showing `West`, start from a **regions dimension table** or an independent list of regions.

PostgreSQL example:

```sql
WITH regions(region) AS (
    VALUES
        ('North'::TEXT),
        ('South'::TEXT),
        ('East'::TEXT),
        ('West'::TEXT)
),
monthly_totals AS (
    SELECT
        region,
        month_start,
        SUM(amount) AS month_total
    FROM sales_long_257
    GROUP BY region, month_start
)
SELECT
    r.region,
    SUM(m.month_total) FILTER (
        WHERE m.month_start = DATE '2026-01-01'
    ) AS jan_total,
    SUM(m.month_total) FILTER (
        WHERE m.month_start = DATE '2026-02-01'
    ) AS feb_total,
    SUM(m.month_total) FILTER (
        WHERE m.month_start = DATE '2026-03-01'
    ) AS mar_total
FROM regions AS r
LEFT JOIN monthly_totals AS m
  ON m.region = r.region
GROUP BY r.region
ORDER BY r.region;
```

Output includes `West` with `NULL` monthly totals because there are no transactions. If reporting rules dictate displaying `0` for inactive regions, apply `COALESCE` **after aggregation** and keep a count column to distinguish zero activity.

### Don't Put Right-Table Filters in WHERE When Preserving All Regions

This loses `West`:

```sql
-- Anti-pattern when preserving all regions:
...
FROM regions AS r
LEFT JOIN monthly_totals AS m
  ON m.region = r.region
WHERE m.month_start >= DATE '2026-01-01'
...
```

When `r` has no matching `m` row, `m.month_start` is `NULL`; the `WHERE` predicate evaluates to UNKNOWN and eliminates `West`. Move date conditions into `ON` or filter `monthly_totals` prior to joining.

## 25. Why Can't CASE Dynamically Generate Columns on Its Own?

An expression:

```sql
CASE WHEN month_start = DATE '2026-01-01'
     THEN amount
END
```

produces **values for one fixed column** in the output. It cannot rename or invent output columns from data at runtime.

Pivoting a dynamic month list into physical columns faces three requirements:

1. **Fixed column names:** e.g., January, February, March.
2. **Known column types:** e.g., `NUMERIC`.
3. **Stable result metadata per execution:** clients must know which fields to read.

Dynamic SQL solves this by **generating a fresh SQL statement** from the category list before execution. JSON/map columns solve it by holding **a dynamically structured column** instead of varying the relational result columns.

### API Design Choices

If your API returns:

```json
{
  "region": "North",
  "janTotal": 140,
  "febTotal": 80,
  "marTotal": 60
}
```

a static schema works cleanly for a fixed three-month report.

If users can select arbitrary multi-month windows:

```json
{
  "region": "North",
  "monthlyTotals": {
    "2026-01": 140,
    "2026-02": 80,
    "2026-03": 60
  }
}
```

a JSON map or list of `(month, total)` pairs is often far more flexible than dynamically generating dozens of varying SQL columns.

**Database-side PIVOT isn't always the best layer.** When BI tools support crosstabs natively, returning long format from SQL is often simpler and safer.

## 26. Column Names, Identifiers, and Name Collisions

Category values can look like:

- `'2026-01'`: contains a hyphen; usually needs quoting if used verbatim as a column name.
- `'Premium Customer'`: contains whitespace.
- `'A/B'`: contains special characters.
- `'Revenue'` and `'revenue'`: may collide depending on DBMS identifier case sensitivity.

Therefore, **map categories to safe aliases**:

```text
category value     column alias
--------------     ------------
2026-01            jan_total
2026-02            feb_total
2026-03            mar_total
```

In SQL Server, `[2026-01]` quotes an identifier containing a hyphen. In PostgreSQL, `"2026-01"` can be double-quoted if strictly required, though `jan_total` is far friendlier.

In SQL:

- Single quotes like `'2026-01'` denote **string literals**.
- Identifier quoting syntax is dialect-specific.
- Aliases should remain distinct after normalization so no ambiguous columns are produced.

Intentional naming and clear output contracts make queries much easier to consume across Java, DTOs, BI tools, and CSV exports.

## 27. Where to Pivot: SQL vs. Application Layer?

| Criterion | Pivot in SQL | Pivot in App / BI |
| --- | --- | --- |
| Aggregating large datasets | Can shrink row count leaving the database | May transfer more long-format rows |
| Fixed category set | Ideal fit | Also works, though sometimes extra app code |
| Frequently changing categories | Often needs dynamic SQL or JSON | Typically more flexible |
| Fixed API schema required | Fits pre-designed columns | Must define custom output contract |
| Diverse display customizations | Can grow wide and hard to maintain | Easier in BI/frontend |
| Drilling into individual transactions | PIVOT aggregation hides detail | Long format retains detail better |
| Optimizing network/payload size | Helpful if pivoting greatly shrinks rows | Depends on row count and serialization |
| Multi-DBMS portability | Conditional aggregation is fairly portable | Centralizing pivot logic unifies handling |

A practical hybrid pattern: let SQL **filter and aggregate** to `(region, month)`, then let the app pivot months into UI columns. That cuts transaction volume without needing dynamic SQL.

## 28. Common Mistakes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| North–January shows 100 instead of 140 | Used `MAX` instead of `SUM` across two sales | Pick the right aggregate function |
| Totals double after PIVOT | Prior `JOIN` multiplied source rows | Verify grain and row counts after `JOIN` |
| SQL Server `PIVOT` returns multiple rows per region | Extra `sale_id` or `channel` left in `PIVOT` source | Project only row key, pivot key, and measure |
| East–February is `NULL` | Zero transactions in February | Add a count column if distinguishing empty months |
| East–March is `NULL` | One transaction with missing amount | Use `COUNT(*)` alongside `COUNT(amount)` |
| South–March equals 0 | Real `0` plus a `NULL` | Don't equate with completely missing data |
| `COALESCE` turns all `NULL` cells into 0 | Display override masks missing-data meaning | Keep status/count columns or coalesce only by policy |
| West is missing from report | `GROUP BY` only sees regions in sales table | Start from dimension table + `LEFT JOIN` |
| West vanishes after `LEFT JOIN` | Filtering right-side column in `WHERE` | Move filter to `ON` or pre-join subquery |
| SQL Server/Oracle `UNPIVOT` omits `NULL` cells | Native operators drop `NULL` by default | Use Oracle `INCLUDE NULLS` or `VALUES`/`UNION ALL` |
| `UNPIVOT` returns too many rows | Each selected column emits a row per row key | Select only target columns and filter appropriately |
| `UNION` drops rows instead of `UNION ALL` | `UNION` deduplicates identical output rows | Use `UNION ALL` when unpivoting columns to rows |
| One value column rejects numbers, dates, and text | Incompatible column types | Cast intentionally or separate by type |
| New column fails to appear for new category | Static PIVOT lists fixed categories only | Update SQL, use dynamic SQL/JSON, or pivot in BI |
| Dynamic PIVOT breaks or risks SQL injection | Concatenating unvalidated user input as column names | Use allowlist, dialect identifier quoting, and value binds |
| PIVOT→UNPIVOT fails to recover `sale_id` | Aggregation merged multiple transactions | Keep granular data in source if traceability needed |
| Monthly totals wrong due to timestamps | Comparing `=` to first of month misses later timestamps | Normalize periods or use half-open date ranges |
| Oracle `PIVOT` query fails in PostgreSQL | Dialect-specific syntax | Use PostgreSQL `FILTER`/`CASE` or DBMS adapter |

## 29. Self-Practice Exercises

Use the two PostgreSQL tables created in Section 2. For each exercise, identify **row key**, **category**, **measure**, **aggregate function**, and **`NULL` policy** before writing SQL.

### Exercise 1. Monthly Sales PIVOT with CASE

Return one row per `region` with columns `jan_total`, `feb_total`, `mar_total`. Use `SUM(CASE WHEN ... THEN amount END)`.

Predict East's result.

### Exercise 2. Rewrite with FILTER

Rewrite Exercise 1 using `SUM(amount) FILTER (WHERE ...)`. Compare the outputs.

### Exercise 3. Counting Transactions by Month

Create `jan_rows`, `feb_rows`, `mar_rows` using `COUNT(*) FILTER`. How many transactions does East–March have?

### Exercise 4. Distinguishing NULL and 0

For March in each region, return:

- Sum of known amounts.
- Transaction count.
- Count of transactions with `amount IS NOT NULL`.

Explain the difference between East and South.

### Exercise 5. Pivoting by Online/Store Channel

Return `online_total` and `store_total` per `region`. What is North's Online total? If East Store only has a `NULL` value, what does the Store column return?

### Exercise 6. Is MAX Appropriate?

Replace `SUM` with `MAX` for January. What value does North get? In what business scenario is `MAX` the right aggregate?

### Exercise 7. UNPIVOT Keeping All NULL Cells

Use `CROSS JOIN LATERAL (VALUES ...)` to turn `revenue`, `cost`, `refunds` into `metric_name`/`metric_value` pairs. How many rows does the query return?

### Exercise 8. UNPIVOT Dropping NULL Cells

Rewrite Exercise 7 keeping only `metric_value IS NOT NULL`. How many rows remain? Is South's `refunds = 0` kept?

### Exercise 9. UNPIVOT via UNION ALL

Write three `SELECT` branches combined with `UNION ALL` to produce the same 9 rows as Exercise 7. Why avoid `UNION` when the goal is preserving every name–value pair?

### Exercise 10. PIVOT Then UNPIVOT

Use a CTE to create three monthly total columns with `FILTER`, then use `LATERAL VALUES` to turn them back into three rows per region.

Question: can this reverse step recover sale 1 and sale 2 of North–January?

### Exercise 11. Including a Region with No Transactions

Build a source `VALUES ('North'), ('South'), ('East'), ('West')` and `LEFT JOIN` monthly totals. Ensure `West` appears in the output.

### Exercise 12. JSON for Dynamic Month Lists

Return one `JSONB` object per `region` with `YYYY-MM` keys and monthly totals as values. For East, how do February and March differ?

### Exercise 13. Explaining SQL Server PIVOT

Given source `src` with `region`, `month_key`, `amount`, write SQL Server `PIVOT SUM(amount) FOR month_key IN ([2026-01],[2026-02],[2026-03])`. What happens if `sale_id` is added to the source?

### Exercise 14. Preserving NULLs in Oracle UNPIVOT

Write `UNPIVOT INCLUDE NULLS` for `revenue`, `cost`, `refunds`. If `INCLUDE NULLS` is omitted and the engine defaults to excluding `NULL`s, how does the expected row count change?

### Exercise 15. Choosing Architecture

A dashboard lets users select any 1–36 months, each displayed as a column. Compare three options:

- Dynamic SQL PIVOT.
- Returning a JSON month→total map.
- Returning pre-aggregated long monthly data and pivoting on the frontend.

Cover metadata handling, column limits, `NULL` semantics, and security.

## 30. Suggested Solutions

### Exercise 1

```sql
SELECT region,
       SUM(CASE
           WHEN month_start = DATE '2026-01-01' THEN amount
       END) AS jan_total,
       SUM(CASE
           WHEN month_start = DATE '2026-02-01' THEN amount
       END) AS feb_total,
       SUM(CASE
           WHEN month_start = DATE '2026-03-01' THEN amount
       END) AS mar_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

East yields `jan_total = 30`, `feb_total = NULL`, `mar_total = NULL`.

### Exercise 2

```sql
SELECT region,
       SUM(amount) FILTER (
           WHERE month_start = DATE '2026-01-01'
       ) AS jan_total,
       SUM(amount) FILTER (
           WHERE month_start = DATE '2026-02-01'
       ) AS feb_total,
       SUM(amount) FILTER (
           WHERE month_start = DATE '2026-03-01'
       ) AS mar_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

On this dataset, output matches Exercise 1.

### Exercise 3

```sql
SELECT region,
       COUNT(*) FILTER (
           WHERE month_start = DATE '2026-01-01'
       ) AS jan_rows,
       COUNT(*) FILTER (
           WHERE month_start = DATE '2026-02-01'
       ) AS feb_rows,
       COUNT(*) FILTER (
           WHERE month_start = DATE '2026-03-01'
       ) AS mar_rows
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

East–March has **1** transaction.

### Exercise 4

```sql
SELECT region,
       SUM(amount) FILTER (
           WHERE month_start = DATE '2026-03-01'
       ) AS mar_total,
       COUNT(*) FILTER (
           WHERE month_start = DATE '2026-03-01'
       ) AS mar_rows,
       COUNT(amount) FILTER (
           WHERE month_start = DATE '2026-03-01'
       ) AS mar_known_values
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

East returns `(NULL, 1, 0)`; South returns `(0, 2, 1)`. South has a known `0` whereas East lacks every amount.

### Exercise 5

```sql
SELECT region,
       SUM(amount) FILTER (
           WHERE channel = 'Online'
       ) AS online_total,
       SUM(amount) FILTER (
           WHERE channel = 'Store'
       ) AS store_total
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

North Online = **180**. East Store = `NULL` because it has only a `NULL` amount.

### Exercise 6

```sql
SELECT region,
       MAX(amount) FILTER (
           WHERE month_start = DATE '2026-01-01'
       ) AS jan_largest_sale
FROM sales_long_257
GROUP BY region
ORDER BY region;
```

North receives **100**, the largest January transaction, not the `140` revenue total.

### Exercise 7

```sql
SELECT m.region, v.metric_name, v.metric_value
FROM metrics_wide_257 AS m
CROSS JOIN LATERAL (
    VALUES
        ('revenue'::TEXT, m.revenue),
        ('cost'::TEXT, m.cost),
        ('refunds'::TEXT, m.refunds)
) AS v(metric_name, metric_value)
ORDER BY m.region, v.metric_name;
```

Three regions × three metric columns = **9 rows**, including `NULL`s.

### Exercise 8

```sql
SELECT m.region, v.metric_name, v.metric_value
FROM metrics_wide_257 AS m
CROSS JOIN LATERAL (
    VALUES
        ('revenue'::TEXT, m.revenue),
        ('cost'::TEXT, m.cost),
        ('refunds'::TEXT, m.refunds)
) AS v(metric_name, metric_value)
WHERE v.metric_value IS NOT NULL
ORDER BY m.region, v.metric_name;
```

Returns **5 rows**. South–refunds = 0 is retained because it is not `NULL`.

### Exercise 9

```sql
SELECT region, 'revenue' AS metric_name, revenue AS metric_value
FROM metrics_wide_257
UNION ALL
SELECT region, 'cost', cost
FROM metrics_wide_257
UNION ALL
SELECT region, 'refunds', refunds
FROM metrics_wide_257
ORDER BY region, metric_name;
```

`UNION ALL` does not deduplicate generated rows, matching the goal of preserving every column–value pair from the source.

### Exercise 10

```sql
WITH wide AS (
    SELECT region,
           SUM(amount) FILTER (
               WHERE month_start = DATE '2026-01-01'
           ) AS jan_total,
           SUM(amount) FILTER (
               WHERE month_start = DATE '2026-02-01'
           ) AS feb_total,
           SUM(amount) FILTER (
               WHERE month_start = DATE '2026-03-01'
           ) AS mar_total
    FROM sales_long_257
    GROUP BY region
)
SELECT w.region, v.month_key, v.total_amount
FROM wide AS w
CROSS JOIN LATERAL (
    VALUES
        ('2026-01'::TEXT, w.jan_total),
        ('2026-02'::TEXT, w.feb_total),
        ('2026-03'::TEXT, w.mar_total)
) AS v(month_key, total_amount)
ORDER BY w.region, v.month_key;
```

Individual transactions `sale_id = 1, 2` and their amounts `100, 40` cannot be recovered from the total `140`.

### Exercise 11

```sql
WITH regions(region) AS (
    VALUES ('North'::TEXT), ('South'), ('East'), ('West')
),
monthly_totals AS (
    SELECT region, month_start,
           SUM(amount) AS monthly_amount
    FROM sales_long_257
    GROUP BY region, month_start
)
SELECT r.region,
       SUM(m.monthly_amount) FILTER (
           WHERE m.month_start = DATE '2026-01-01'
       ) AS jan_total,
       SUM(m.monthly_amount) FILTER (
           WHERE m.month_start = DATE '2026-02-01'
       ) AS feb_total,
       SUM(m.monthly_amount) FILTER (
           WHERE m.month_start = DATE '2026-03-01'
       ) AS mar_total
FROM regions AS r
LEFT JOIN monthly_totals AS m
  ON m.region = r.region
GROUP BY r.region
ORDER BY r.region;
```

West appears with three `NULL` monthly totals. Displaying `0` requires a `COALESCE` display policy.

### Exercise 12

```sql
WITH monthly_totals AS (
    SELECT region,
           TO_CHAR(month_start, 'YYYY-MM') AS month_key,
           SUM(amount) AS month_total
    FROM sales_long_257
    GROUP BY region, TO_CHAR(month_start, 'YYYY-MM')
)
SELECT region,
       JSONB_OBJECT_AGG(month_key, month_total) AS monthly_values
FROM monthly_totals
GROUP BY region
ORDER BY region;
```

East omits key `2026-02`, yet includes key `2026-03` with JSON value `null`.

### Exercise 13

```sql
-- SQL Server
SELECT region,
       [2026-01], [2026-02], [2026-03]
FROM (
    SELECT region,
           CONVERT(CHAR(7), month_start, 120) AS month_key,
           amount
    FROM sales_long_257
) AS src
PIVOT (
    SUM(amount)
    FOR month_key IN ([2026-01], [2026-02], [2026-03])
) AS p;
```

Adding `sale_id` to the source causes SQL Server `PIVOT` to group by `sale_id`, splitting one region across multiple rows. Choose the exact output row key.

### Exercise 14

```sql
-- Oracle
SELECT region, metric_name, metric_value
FROM metrics_wide_257
UNPIVOT INCLUDE NULLS (
    metric_value FOR metric_name IN (
        revenue AS 'revenue',
        cost AS 'cost',
        refunds AS 'refunds'
    )
);
```

`INCLUDE NULLS` retains **9 rows**. With `EXCLUDE NULLS` or default `NULL` exclusion, the example shrinks to **5 rows**.

### Exercise 15

A sensible evaluation covers:

- **Dynamic SQL PIVOT:** appropriate when true tabular columns are needed and category counts are bounded. Must safely quote/generate column names, control types, cap column counts, and handle changing metadata.
- **JSON map:** SQL/API schema stays fixed while categories vary flexibly. Must define missing-key vs. `null`-value semantics and standardize sorting in the application.
- **Pre-aggregated long data:** SQL returns `region, month_key, monthly_total`; frontend/BI builds time columns dynamically. Easily scales across 1–36 months, works across DBMSs, and keeps data structure clean.

The choice depends on dataset size, CSV/Excel export needs, API shape, and presentation tooling.

## 31. Checklist for Designing PIVOT/UNPIVOT in Real Projects

An error-resistant workflow:

1. **Identify source row grain:** a transaction, an order, a customer, or a monthly summary?
2. **Identify output row key:** e.g., `(tenant_id, region)`, not necessarily a single column.
3. **Select categories becoming columns:** months, statuses, channels, or metrics.
4. **Select measure and aggregate:** `SUM` for totals, `COUNT` for row counts, `MAX` for peak values; never substitute arbitrarily.
5. **Check `(row key, category)` duplicates:** when multiple rows exist, decide how to aggregate or pick one record.
6. **Define `NULL` and zero semantics:** missing transactions, transactions with missing amounts, or true zero totals.
7. **Determine category list:** fixed, dynamic, or sourced from a dimension table.
8. **Choose dialect implementation:** PostgreSQL `FILTER/CASE`, SQL Server/Oracle `PIVOT`, DuckDB `PIVOT`, or BI layer.
9. **When unpivoting, decide whether to keep or drop `NULL`s:** native operators and manual patterns differ significantly.
10. **Set a shared value column type after UNPIVOT:** avoid mixing numbers, dates, and text if downstream arithmetic is needed.
11. **Don't discard detail if needed later:** PIVOT aggregation can permanently hide granular records.
12. **Tune performance after verifying correctness:** inspect query plans, indexes, category counts, and result size.

**Conclusion:** PIVOT and UNPIVOT are **data-reshaping patterns**, yet PIVOT usually involves **aggregating at a target grain**, while UNPIVOT forces an explicit choice between **keeping or dropping `NULL` cells**. Syntax varies across PostgreSQL, SQL Server, Oracle, MySQL, SQLite, and DuckDB, yet the core reasoning stays identical: define the **row key, category, value, aggregate function, `NULL` policy, and output contract** before writing SQL.
