# GROUPING to Distinguish Data NULLs from Subtotal NULLs

When aggregating data with `GROUP BY`, `NULL` values in grouping columns typically indicate **missing or unknown values** in the source data. Yet when using `ROLLUP`, `CUBE`, or `GROUPING SETS` to produce summary levels, SQL also displays `NULL` in place of **a grouping dimension that was rolled up and omitted**.

These two `NULL`s look identical, yet their meanings are completely different:

- **Source-data `NULL`:** a real sales row that lacks a region or has an unspecified sales channel.
- **Subtotal / grand-total `NULL`:** the DBMS intentionally omitted that grouping dimension to aggregate across all its values.

If you rely solely on `IS NULL` or `COALESCE` to detect total rows, reports can **mislabel rows, double-count totals, or filter out the wrong data**. The **`GROUPING(expression)`** function exists specifically to solve this problem.

This lesson explains how `GROUPING` works with `ROLLUP`, `CUBE`, and `GROUPING SETS`; how to read `0`/`1` flags and multi-dimensional bitmasks; how to label, filter, and sort results; and differences across SQL dialects. Main examples use **PostgreSQL** for consistent syntax and output.

## 1. Why Are There Multiple Kinds of NULL in Aggregation Results?

First, consider standard grouping:

```sql
SELECT region, SUM(amount) AS revenue
FROM sales
GROUP BY region;
```

If some rows have `region IS NULL`, SQL places them into **an unknown-region group** and computes its sum. In this case, `NULL` in `region` represents a grouping value originating from the data.

However, when you want a report showing both **revenue per region** and **total revenue across all regions**, you can write:

```sql
SELECT region, SUM(amount) AS revenue
FROM sales
GROUP BY ROLLUP (region);
```

The output can contain two rows with `region = NULL`:

1. Total revenue **of rows lacking a region**.
2. Total revenue **across all regions**—the grand total row.

Both show `NULL` in the `region` column, yet they are certainly not the same group.

### 1.1. Looking at the Output Table Alone Is Not Enough

Suppose the data has:

| region | amount |
| --- | ---: |
| Bắc | 100 |
| Bắc | 50 |
| Nam | 80 |
| `NULL` | 20 |

A `ROLLUP(region)` query produces:

| region | revenue | Actual meaning |
| --- | ---: | --- |
| Bắc | 150 | Revenue for Bắc region |
| Nam | 80 | Revenue for Nam region |
| `NULL` | 20 | Revenue of rows **without a region** |
| `NULL` | 250 | **Grand total revenue** |

If you apply `WHERE region IS NULL` to an aggregated result, or label every `NULL` as `'GRAND TOTAL'`, readers cannot tell the **20** row apart from the **250** row.

**Solution:** add `GROUPING(region)` to see whether `region` was **omitted from the grouping column set** for that result row.

## 2. What Does GROUPING Return?

Conceptually, `GROUPING(column_or_expression)` returns:

| Return value | Meaning |
| ---: | --- |
| `0` | The expression **is present** in the grouping column set for this result row. The displayed value may still be a real `NULL` from the data. |
| `1` | The expression **is absent** from the grouping column set for this result row; it was rolled out to form a subtotal/grand total. `NULL` in that position is an aggregation marker. |

The most important rule:

> **`GROUPING(column) = 1` does not mean "the column contains NULL." It means "the column was rolled out at this aggregation level."**

Conversely, `GROUPING(column) = 0` does not guarantee the column value is non-`NULL`. It only confirms that the column remains a grouping dimension on the current row.

### 2.1. A Short Example

```sql
-- PostgreSQL, SQL Server, Oracle, and DBMSs supporting GROUPING/ROLLUP.
SELECT
    region,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region
FROM sales
GROUP BY ROLLUP (region)
ORDER BY GROUPING(region), region;
```

On the small dataset in Section 1:

| region | revenue | g_region |
| --- | ---: | ---: |
| Bắc | 150 | 0 |
| Nam | 80 | 0 |
| `NULL` | 20 | 0 |
| `NULL` | 250 | 1 |

The last two rows match in `region` yet differ in `g_region`:

- `(NULL, 20, 0)` is the group of records genuinely missing a region.
- `(NULL, 250, 1)` is the grand total, because the region column was rolled out.

Across DBMSs, default `NULL` sort placement may differ; the table above illustrates content. If you need deterministic order, explicitly sort by grouping flags and required keys.

## 3. Creating Sample Data with Real NULLs

Use a sales table with two analytical dimensions:

- `region`: sales region.
- `channel`: sales channel.

Both are **nullable** because data may arrive from multiple sources without complete classification.

PostgreSQL example:

```sql
CREATE TABLE sales_demo (
    sale_id INTEGER PRIMARY KEY,
    region VARCHAR(30),
    channel VARCHAR(30),
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO sales_demo (sale_id, region, channel, amount)
VALUES
    (1, 'Bắc', 'Online', 100),
    (2, 'Bắc', NULL,       40),
    (3, 'Bắc', 'Store',    60),
    (4, 'Nam', 'Online',   80),
    (5, 'Nam', NULL,      20),
    (6, NULL,  'Online',   30),
    (7, NULL,  NULL,       10);
```

Source data:

| sale_id | region | channel | amount |
| ---: | --- | --- | ---: |
| 1 | Bắc | Online | 100 |
| 2 | Bắc | `NULL` | 40 |
| 3 | Bắc | Store | 60 |
| 4 | Nam | Online | 80 |
| 5 | Nam | `NULL` | 20 |
| 6 | `NULL` | Online | 30 |
| 7 | `NULL` | `NULL` | 10 |

Totals we can compute by hand:

- **Bắc** region: `100 + 40 + 60 = 200`.
- **Nam** region: `80 + 20 = 100`.
- **Unknown region** group: `30 + 10 = 40`.
- **Grand total across all data**: `200 + 100 + 40 = 340`.

By channel only:

- **Online**: `100 + 80 + 30 = 210`.
- **Store**: `60`.
- **Unknown channel**: `40 + 20 + 10 = 70`.

This table intentionally includes both `region IS NULL` and `channel IS NULL` to expose every situation easily confused with summary rows.

## 4. Standard GROUP BY: NULL Is Just a Group Value

Before using `ROLLUP`, run a two-dimensional query:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY region, channel
ORDER BY region NULLS LAST, channel NULLS LAST;
```

The output has seven groups:

| region | channel | revenue |
| --- | --- | ---: |
| Bắc | Online | 100 |
| Bắc | Store | 60 |
| Bắc | `NULL` | 40 |
| Nam | Online | 80 |
| Nam | `NULL` | 20 |
| `NULL` | Online | 30 |
| `NULL` | `NULL` | 10 |

In standard `GROUP BY`, rows sharing the same grouping key combination are collected together. `NULL` values in grouping columns are placed in the same group under SQL grouping semantics, even though `NULL = NULL` in ordinary comparisons yields `UNKNOWN`.

Look at the final row:

```text
region  = NULL
channel = NULL
revenue = 10
```

This is **not** a grand total. It is the revenue of row `sale_id = 7`, where both region and channel are unknown.

If you call `GROUPING` in a grouping context where both dimensions are always retained, the corresponding flags are all `0`. `GROUPING` is not a variant of `IS NULL`.

## 5. ROLLUP: Generating Hierarchical Subtotals

`ROLLUP` produces additional summary levels by successively **dropping dimensions from right to left** in the grouping list.

For example:

```sql
GROUP BY ROLLUP (region, channel)
```

creates the grouping sets:

| Level | Grouping key set | Meaning |
| --- | --- | --- |
| Detail | `(region, channel)` | Revenue for each region/channel combination. |
| Regional subtotal | `(region)` | Revenue across all channels within each region. |
| Grand total | `()` | Revenue across all regions and all channels. |

With two dimensions, `ROLLUP(region, channel)` produces **three levels**, not four. It does not generate standalone channel totals across all regions; for that level, use `CUBE` or `GROUPING SETS`.

### 5.1. ROLLUP Query with GROUPING Flags

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY ROLLUP (region, channel)
ORDER BY
    GROUPING(region),
    region NULLS LAST,
    GROUPING(channel),
    channel NULLS LAST;
```

Results arranged by region:

| region | channel | revenue | g_region | g_channel |
| --- | --- | ---: | ---: | ---: |
| Bắc | Online | 100 | 0 | 0 |
| Bắc | Store | 60 | 0 | 0 |
| Bắc | `NULL` | 40 | 0 | 0 |
| Bắc | `NULL` | 200 | 0 | 1 |
| Nam | Online | 80 | 0 | 0 |
| Nam | `NULL` | 20 | 0 | 0 |
| Nam | `NULL` | 100 | 0 | 1 |
| `NULL` | Online | 30 | 0 | 0 |
| `NULL` | `NULL` | 10 | 0 | 0 |
| `NULL` | `NULL` | 40 | 0 | 1 |
| `NULL` | `NULL` | 340 | 1 | 1 |

The result has **11 rows**:

- **7 detail rows** from `(region, channel)`.
- **3 regional subtotal rows** from `(region)`: Bắc, Nam, and the genuinely unknown region.
- **1 grand total row** from `()`.

### 5.2. Analyzing the Rows Where Both region and channel Are NULL

In the table above, **three rows** all display:

```text
region  = NULL
channel = NULL
```

Yet their revenues and flags differ:

| revenue | g_region | g_channel | Meaning |
| ---: | ---: | ---: | --- |
| 10 | 0 | 0 | **Detail row:** both region and channel are missing in the source data. |
| 40 | 0 | 1 | **Unknown-region subtotal:** combines all channels for `region IS NULL` rows. |
| 340 | 1 | 1 | **Table grand total:** both dimensions were rolled out. |

In this `ROLLUP` result there are actually **three** rows where both columns are `NULL`; `(NULL, Online, 30)` does not have both columns `NULL`. The flags on those three identical-looking rows pinpoint their exact meanings.

> When reading `ROLLUP` results, read **the group values alongside the `GROUPING` flags**, never just the displayed `region` or `channel` strings.

### 5.3. Interpreting Flags at Each Level

| g_region | g_channel | Level in `ROLLUP(region, channel)` |
| ---: | ---: | --- |
| 0 | 0 | Region and channel detail; any `NULL` comes from the source data group. |
| 0 | 1 | Regional subtotal; channel was rolled out. |
| 1 | 1 | Grand total; both region and channel were rolled out. |

The combination `(1, 0)` **is not generated by `ROLLUP(region, channel)`**. It appears when using `CUBE(region, channel)` or a grouping set containing `(channel)`.

## 6. Labeling Properly: GROUPING First, IS NULL Second

A common practical requirement is replacing `NULL` cells in a report with readable labels:

- All regions total → `ALL REGIONS`.
- Region missing in data → `UNKNOWN REGION`.
- All channels total → `ALL CHANNELS`.
- Channel missing in data → `UNKNOWN CHANNEL`.

**Never rely solely on `COALESCE(region, 'ALL REGIONS')`**, because it turns real data `NULL`s into the grand-total label.

### 6.1. The Right Way with CASE

```sql
SELECT
    CASE
        WHEN GROUPING(region) = 1 THEN 'ALL REGIONS'
        WHEN region IS NULL THEN 'UNKNOWN REGION'
        ELSE region
    END AS region_label,
    CASE
        WHEN GROUPING(channel) = 1 THEN 'ALL CHANNELS'
        WHEN channel IS NULL THEN 'UNKNOWN CHANNEL'
        ELSE channel
    END AS channel_label,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY ROLLUP (region, channel)
ORDER BY
    GROUPING(region),
    region NULLS LAST,
    GROUPING(channel),
    channel NULLS LAST;
```

Example key rows:

| region_label | channel_label | revenue | g_region | g_channel |
| --- | --- | ---: | ---: | ---: |
| Bắc | UNKNOWN CHANNEL | 40 | 0 | 0 |
| Bắc | ALL CHANNELS | 200 | 0 | 1 |
| UNKNOWN REGION | UNKNOWN CHANNEL | 10 | 0 | 0 |
| UNKNOWN REGION | ALL CHANNELS | 40 | 0 | 1 |
| ALL REGIONS | ALL CHANNELS | 340 | 1 | 1 |

**Check order matters:** evaluate `GROUPING(...) = 1` first to catch subtotals/grand totals, and only then check `IS NULL` to label missing data.

### 6.2. Why Plain COALESCE Fails

The following query **lacks information**:

```sql
SELECT
    COALESCE(region, 'ALL REGIONS') AS region_label,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region);
```

It assigns the exact same label to:

- The undeclared region group, revenue `40`.
- The grand total across all regions, revenue `340`.

If fed into a chart, readers see two rows with identical labels without knowing why, or the charting tool may mistakenly merge the two rows.

**Principle:** `COALESCE` is useful for substituting `NULL` when you already know its meaning; it **does not know why `NULL` appeared**. `GROUPING` supplies that distinction in multi-level aggregations.

## 7. Multi-Argument GROUPING and Bitmasks

In PostgreSQL, `GROUPING` can take **multiple expressions**:

```sql
GROUPING(region, channel)
```

The result is an **integer bitmask**. Each expression corresponds to one bit:

- Bit `0` if the expression remains in the current row's grouping set.
- Bit `1` if the expression was rolled out.

The **rightmost** argument corresponds to the least significant bit (weight `1`), and arguments to the left carry higher powers of 2.

With two expressions:

```text
GROUPING(region, channel)
            |       |
            |       +-- lowest bit: 1 if channel is omitted
            +---------- next bit: 2 if region is omitted
```

Thus:

| GROUPING(region) | GROUPING(channel) | GROUPING(region, channel) | Level |
| ---: | ---: | ---: | --- |
| 0 | 0 | 0 | Detail `(region, channel)` |
| 0 | 1 | 1 | Regional subtotal `(region)` |
| 1 | 0 | 2 | Channel subtotal `(channel)` |
| 1 | 1 | 3 | Grand total `()` |

`ROLLUP(region, channel)` produces only codes **0**, **1**, and **3**; code **2** appears with `CUBE` or `GROUPING SETS` containing `(channel)`.

### 7.1. Querying Individual Flags and the Mask Together

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel,
    GROUPING(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY ROLLUP (region, channel)
ORDER BY
    GROUPING(region),
    region NULLS LAST,
    GROUPING(channel),
    channel NULLS LAST;
```

Representative rows:

| region | channel | revenue | g_region | g_channel | grouping_mask |
| --- | --- | ---: | ---: | ---: | ---: |
| Bắc | Online | 100 | 0 | 0 | 0 |
| Bắc | `NULL` | 40 | 0 | 0 | 0 |
| Bắc | `NULL` | 200 | 0 | 1 | 1 |
| `NULL` | `NULL` | 10 | 0 | 0 | 0 |
| `NULL` | `NULL` | 40 | 0 | 1 | 1 |
| `NULL` | `NULL` | 340 | 1 | 1 | 3 |

Code `0` **does not mean all values are non-`NULL`**. It only means every analytical dimension remains in the grouping set. Row `(NULL, NULL, 10)` still has code `0`.

### 7.2. What About Three Dimensions?

With three dimensions:

```sql
GROUPING(region, channel, product_type)
```

the bit weights are:

| Argument | Weight when omitted |
| --- | ---: |
| `region` | 4 |
| `channel` | 2 |
| `product_type` | 1 |

Examples:

- Code `0`: all three dimensions kept.
- Code `1`: only `product_type` omitted.
- Code `3`: both `channel` and `product_type` omitted.
- Code `7`: all three dimensions omitted.

Pay attention to **argument order**: `GROUPING(channel, region)` reverses the bit weights compared with `GROUPING(region, channel)`.

### 7.3. GROUPING vs. GROUPING_ID

SQL Server and Oracle provide **`GROUPING_ID(...)`** specifically to return a multi-expression level code. PostgreSQL uses **`GROUPING(expr1, expr2, ...)`** to produce a multi-dimensional bitmask.

Do not copy:

```sql
GROUPING_ID(region, channel)
```

verbatim into PostgreSQL assuming it exists there. In PostgreSQL, the equivalent expression is:

```sql
GROUPING(region, channel)
```

Dialect syntax and multi-argument support must always be checked against the target DBMS.

## 8. CUBE: Producing All Four Row Types Across Two Dimensions

`ROLLUP` creates hierarchical totals. `CUBE` creates every combination of keeping or omitting the grouping dimensions.

With:

```sql
GROUP BY CUBE (region, channel)
```

the grouping sets are:

| Grouping set | Explanation | GROUPING(region, channel) |
| --- | --- | ---: |
| `(region, channel)` | Two-dimensional detail | 0 |
| `(region)` | Regional subtotal | 1 |
| `(channel)` | Channel subtotal | 2 |
| `()` | Grand total | 3 |

### 8.1. CUBE Example with GROUPING Flags

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel,
    GROUPING(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY CUBE (region, channel)
ORDER BY
    GROUPING(region),
    GROUPING(channel),
    region NULLS LAST,
    channel NULLS LAST;
```

On the sample dataset, `CUBE` generates:

- **7 detail rows** `(region, channel)`.
- **3 regional subtotal rows** `(region)`.
- **3 channel subtotal rows** `(channel)`.
- **1 grand total row** `()`.

Total: **14 rows**. These are summary rows at different levels, **not 14 new records** inserted into `sales_demo`.

### 8.2. Rows with Two NULL Columns in CUBE

Most notably, `CUBE` emits **four rows** where both `region` and `channel` display `NULL`:

| region | channel | revenue | g_region | g_channel | grouping_mask | Meaning |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `NULL` | `NULL` | 10 | 0 | 0 | 0 | Detail: both dimensions missing in source data |
| `NULL` | `NULL` | 40 | 0 | 1 | 1 | Subtotal of **unknown-region group** |
| `NULL` | `NULL` | 70 | 1 | 0 | 2 | Subtotal of **unknown-channel group** |
| `NULL` | `NULL` | 340 | 1 | 1 | 3 | Grand total across all regions and channels |

This table is the clearest illustration of the difference between:

- **`NULL` as a real grouping value from the data**.
- **`NULL` as a placeholder where an analytical dimension was rolled out**.

Looking solely at `region` and `channel`, it is impossible to tell which row belongs to which level. `GROUPING` flags or the `GROUPING(region, channel)` bitmask resolve this ambiguity completely.

### 8.3. A Channel Subtotal Row with NULL Region and Non-NULL Channel

For example, `CUBE` produces:

```text
region  = NULL
channel = Online
revenue = 210
g_region = 1
g_channel = 0
grouping_mask = 2
```

This means **Online revenue across all regions**:

```text
100 (Bắc)
+ 80 (Nam)
+ 30 (unknown region)
= 210
```

It is not "Online revenue only for rows with `region IS NULL`," because that group's total is **30** with `g_region = 0`.

## 9. GROUPING SETS: Picking Exact Levels to Display

When you need only specific summary levels, use `GROUPING SETS` instead of a full `CUBE`.

Example:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY GROUPING SETS (
    (region, channel),
    (region),
    ()
);
```

These three grouping sets generate the same **levels** as:

```sql
GROUP BY ROLLUP (region, channel)
```

Whereas if you want:

- Detail by region and channel.
- Cross-region totals by channel.
- Grand total.

You can write:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY GROUPING SETS (
    (region, channel),
    (channel),
    ()
)
ORDER BY
    GROUPING(region, channel),
    region NULLS LAST,
    channel NULLS LAST;
```

This query produces codes **0**, **2**, and **3**, omitting code **1** because no standalone regional subtotals were requested.

### 9.1. GROUPING SETS Is Not Just a Replacement for ROLLUP

`GROUPING SETS` shines when a report needs **a specific subset of levels**, such as:

```sql
GROUP BY GROUPING SETS (
    (region, channel),
    (region),
    (channel),
    ()
)
```

This combination matches the levels of `CUBE(region, channel)` in our two-dimensional example. With more dimensions, `GROUPING SETS` lets you pick only the levels truly needed, avoiding an explosion of unwanted grouping sets.

### 9.2. A Single Level Needs No GROUPING SETS

For example, if you only need total revenue per channel:

```sql
SELECT
    channel,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY channel;
```

There is no need for `GROUPING SETS` or `GROUPING` when there are no mixed aggregation levels and no subtotal `NULL`s to disambiguate. Pick the simplest tool that solves the problem cleanly.

## 10. Filtering Subtotal Rows Using HAVING and GROUPING

A common need is computing multiple summary levels and then retaining only one row type.

Key point on logical SQL processing order:

- `WHERE` filters **source data rows** before aggregation.
- `GROUP BY`/`ROLLUP`/`CUBE` build groups and summary levels.
- `HAVING` filters **groups/aggregated results**.
- `ORDER BY` on the final query determines return order.

Because `GROUPING(...)` describes the **group level**, it is typically used in `SELECT` and `HAVING`, or filtered by computed flag columns in an outer query.

### 10.1. Keeping Only Detail Rows

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region) = 0
   AND GROUPING(channel) = 0
ORDER BY region NULLS LAST, channel NULLS LAST;
```

Result: **7 detail rows**. Rows with real `region IS NULL` or `channel IS NULL` are preserved because their `GROUPING` flags are `0`.

### 10.2. Keeping Only Regional Subtotals, Excluding Grand Total

```sql
SELECT
    region,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region) = 0
   AND GROUPING(channel) = 1
ORDER BY region NULLS LAST;
```

Result:

| region | revenue | g_region | g_channel |
| --- | ---: | ---: | ---: |
| Bắc | 200 | 0 | 1 |
| Nam | 100 | 0 | 1 |
| `NULL` | 40 | 0 | 1 |

Row `(NULL, 40, 0, 1)` is the **subtotal of the unknown-region group**, not the grand total across all regions.

### 10.3. Keeping Only the Grand Total

```sql
SELECT
    SUM(amount) AS revenue,
    GROUPING(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region) = 1
   AND GROUPING(channel) = 1;
```

Result:

| revenue | grouping_mask |
| ---: | ---: |
| 340 | 3 |

When you only need total revenue, the shorter query is:

```sql
SELECT SUM(amount) AS revenue
FROM sales_demo;
```

Yet when building a multi-level report, `GROUPING` cleanly isolates the grand total row inside the same aggregation structure.

### 10.4. Keeping Only Rows with a Real NULL Channel

Completely different from fetching subtotals:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region) = 0
   AND GROUPING(channel) = 0
   AND channel IS NULL
ORDER BY region NULLS LAST;
```

Result:

| region | channel | revenue |
| --- | --- | ---: |
| Bắc | `NULL` | 40 |
| Nam | `NULL` | 20 |
| `NULL` | `NULL` | 10 |

The two `GROUPING(...)=0` conditions lock in **detail level**, while `channel IS NULL` selects records truly missing a channel.

Writing only:

```sql
HAVING channel IS NULL
```

would also pull in subtotal rows where `channel` was rolled out, because those display `NULL` too.

### 10.5. Filtering Outside a CTE Using Computed Flags

Sometimes it is cleaner to compute the flags once:

```sql
WITH grouped_sales AS (
    SELECT
        region,
        channel,
        SUM(amount) AS revenue,
        GROUPING(region) AS g_region,
        GROUPING(channel) AS g_channel
    FROM sales_demo
    GROUP BY ROLLUP (region, channel)
)
SELECT
    region,
    revenue
FROM grouped_sales
WHERE g_region = 0
  AND g_channel = 1
ORDER BY region NULLS LAST;
```

Here, `WHERE` in the **outer query** filters summary rows already produced by the CTE. That differs from placing `WHERE` directly on `sales_demo` before `GROUP BY`.

## 11. Why Can WHERE column IS NULL Corrupt Totals?

Consider this query:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(channel) AS g_channel
FROM sales_demo
WHERE channel IS NULL
GROUP BY ROLLUP (region, channel);
```

`WHERE channel IS NULL` runs before aggregation, retaining only the **three source rows** missing a channel:

| sale_id | region | channel | amount |
| ---: | --- | --- | ---: |
| 2 | Bắc | `NULL` | 40 |
| 5 | Nam | `NULL` | 20 |
| 7 | `NULL` | `NULL` | 10 |

Thus **the grand total of this query is only 70**, not the source table's total of 340.

This is not "selecting subtotal rows whose channel is NULL"; it is **filtering source data before computing totals**.

If you want regional subtotals across **all channels**, use:

```sql
HAVING GROUPING(channel) = 1
   AND GROUPING(region) = 0
```

or filter the flags after running `ROLLUP` in a CTE.

### 11.1. Three Questions Corresponding to Three Different Queries

| What you want to know | Approach |
| --- | --- |
| Revenue of records **without a declared channel** | `WHERE channel IS NULL` before aggregation, or filter detail rows with `GROUPING(channel)=0 AND channel IS NULL` |
| Revenue across **all channels per region** | `ROLLUP(region,channel)` then select `GROUPING(region)=0 AND GROUPING(channel)=1` |
| **Grand total revenue across all regions and channels** | Select row with `GROUPING(region)=1 AND GROUPING(channel)=1`, or `SUM(amount)` over the whole table |

If a report shows all three metrics, give them **distinct names**. Simply displaying `NULL` in a column never means they share the same meaning.

## 12. COUNT(*), COUNT(column), and NULLs in Summary Rows

`GROUPING` identifies the **aggregation level**; it does not alter how aggregate functions calculate.

On our sample table, examine:

```sql
SELECT
    region,
    channel,
    COUNT(*) AS source_rows,
    COUNT(channel) AS non_null_channel_rows,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY ROLLUP (region, channel)
ORDER BY
    GROUPING(region),
    region NULLS LAST,
    GROUPING(channel),
    channel NULLS LAST;
```

Notable rows:

| Level/group | source_rows | non_null_channel_rows | revenue |
| --- | ---: | ---: | ---: |
| Detail Bắc / Online | 1 | 1 | 100 |
| Detail Bắc / real `NULL` channel | 1 | 0 | 40 |
| Subtotal Bắc / all channels | 3 | 2 | 200 |
| Subtotal Nam / all channels | 2 | 1 | 100 |
| Subtotal real `NULL` region / all channels | 2 | 1 | 40 |
| Grand total | 7 | 4 | 340 |

**Why does the Bắc subtotal have `COUNT(channel)=2` while `COUNT(*)=3`?** Because Bắc has three sales rows, and one has `channel IS NULL`, which `COUNT(channel)` ignores.

Do not look at `channel = NULL` on the subtotal row and assume `COUNT(channel)` should be 0. `channel` is rolled out in the output; `COUNT(channel)` still evaluates over the `channel` values in **the group's source rows**, skipping source `NULL`s.

### 12.1. COUNT(DISTINCT ...) Does Not Replace GROUPING Either

`COUNT(DISTINCT channel)` counts distinct channel values and ignores `NULL`. It does not tell you whether `channel` on the current row is a real `NULL` or a subtotal placeholder.

For example, Bắc's subtotal has two known channels (Online and Store), so `COUNT(DISTINCT channel) = 2`. Yet `GROUPING(channel)=1` is still needed to identify the row as a subtotal.

### 12.2. SUM on Empty Sets vs. Subtotal NULLs

`SUM(amount)` can return `NULL` in certain cases, such as a group with no non-`NULL` values, while `COUNT(*)` returns 0. That is an **aggregate-value `NULL`**, different from a dimension-column `NULL` produced by `ROLLUP`.

In our sample dataset, `amount` is `NOT NULL` and rows exist, so all displayed sums are numbers. In real systems, distinguish:

- `NULL` in a **grouping column**.
- `NULL` in a **`SUM` result**.
- `1` from **`GROUPING`** when a dimension is rolled out.

These three concepts are not interchangeable.

## 13. Using Group-Level Codes to Build Clearly Labeled Reports

When multiple groups can hold real `NULL`s, a practical pattern keeps all of:

- Raw dimension values.
- `GROUPING` flags or group mask.
- Display labels.
- Aggregated measures.

Example:

```sql
WITH report_rows AS (
    SELECT
        region,
        channel,
        SUM(amount) AS revenue,
        GROUPING(region) AS g_region,
        GROUPING(channel) AS g_channel,
        GROUPING(region, channel) AS grouping_mask
    FROM sales_demo
    GROUP BY ROLLUP (region, channel)
)
SELECT
    CASE
        WHEN g_region = 1 THEN 'ALL REGIONS'
        WHEN region IS NULL THEN 'UNKNOWN REGION'
        ELSE region
    END AS region_label,
    CASE
        WHEN g_channel = 1 THEN 'ALL CHANNELS'
        WHEN channel IS NULL THEN 'UNKNOWN CHANNEL'
        ELSE channel
    END AS channel_label,
    CASE grouping_mask
        WHEN 0 THEN 'DETAIL'
        WHEN 1 THEN 'REGION_SUBTOTAL'
        WHEN 3 THEN 'GRAND_TOTAL'
        ELSE 'OTHER_LEVEL'
    END AS row_type,
    revenue,
    grouping_mask
FROM report_rows
ORDER BY
    g_region,
    region NULLS LAST,
    g_channel,
    channel NULLS LAST;
```

Useful properties of this output:

- `row_type = 'DETAIL'`: detail row, even when real `NULL`s exist.
- `row_type = 'REGION_SUBTOTAL'`: regional subtotal.
- `row_type = 'GRAND_TOTAL'`: overall table total.
- `grouping_mask`: machine-readable code for filtering, styling, or validation.
- `region_label` and `channel_label`: human-readable strings.

Returning `grouping_mask` or flags in the payload ensures the frontend **never has to guess row types from text labels**. This design is especially valuable for Excel exports, JSON APIs, and chart feeds.

### 13.1. Do Not Use Display Labels Alone as Identifying Keys

If the source data ever had a real region named `'ALL REGIONS'`, the label could collide with the report-generated string. Even if rare, applications should use **group level + raw value** to identify rows, never display strings alone.

Similarly, two regions might share the same display name while having different IDs. Whenever possible, group by stable identifier keys and attach names for display.

## 14. Selecting Group Levels with GROUPING for Charts and KPIs

Suppose you want to feed `ROLLUP` results into two UI widgets:

1. A detail table by region/channel.
2. Three KPI cards for total revenue per region.

Never pass **all 11 rows** into a single revenue breakdown chart and let the chart sum values: subtotals and the grand total already contain the detail rows, so revenue gets **double-counted**.

### 14.1. Extracting Detail Rows Only

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region, channel) = 0
ORDER BY region NULLS LAST, channel NULLS LAST;
```

These rows partition source revenue into seven non-overlapping `(region, channel)` groups. Their sum is **340**.

### 14.2. Extracting Regional Subtotals Only

```sql
SELECT
    region,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region, channel) = 1
ORDER BY region NULLS LAST;
```

Subtotals: Bắc `200`, Nam `100`, missing region `40`. The sum of these three **same-level** rows is also **340**.

### 14.3. Extracting the Grand Total KPI Only

```sql
SELECT SUM(amount) AS revenue
FROM sales_demo;
-- 340
```

Or if reading from a `ROLLUP` output, filter `GROUPING(region, channel)=3`. That works well when one multi-level query serves multiple UI widgets.

**Reporting note:** the sum of **all rows from ROLLUP** is not source revenue. With two dimensions in this example, each sales row contributes to a detail row, a regional subtotal row, and the grand total row, so summing `revenue` across all 11 rows gives **1,020** (`340 × 3`). That is an inherent property of multi-level reports, not tripled source data.

## 15. Dimension Order in ROLLUP Determines Subtotal Levels

Compare:

```sql
GROUP BY ROLLUP (region, channel)
```

against:

```sql
GROUP BY ROLLUP (channel, region)
```

The first generates:

```text
(region, channel)  → detail
(region)           → total by region
()                 → grand total
```

The second generates:

```text
(channel, region)  → detail
(channel)          → total by channel
()                 → grand total
```

Example:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY ROLLUP (channel, region)
ORDER BY
    GROUPING(channel),
    channel NULLS LAST,
    GROUPING(region),
    region NULLS LAST;
```

At the channel subtotal level:

| region | channel | revenue | g_region | g_channel |
| --- | --- | ---: | ---: | ---: |
| `NULL` | Online | 210 | 1 | 0 |
| `NULL` | Store | 60 | 1 | 0 |
| `NULL` | `NULL` | 70 | 1 | 0 |

Row `(NULL, NULL, 70)` is the **unknown-channel subtotal across all regions**, whereas row `(NULL, NULL, 40)` from `ROLLUP(region, channel)` was the **unknown-region subtotal across all channels**.

`GROUPING` always tells you **which dimension is rolled out** on each result row, regardless of dimension order in `ROLLUP`.

## 16. GROUPING with Expressions, Not Just Column Names

Sometimes you group by **an expression**, such as the year of an order date:

```sql
-- PostgreSQL, given an orders table with an order_date column:
SELECT
    EXTRACT(YEAR FROM order_date) AS order_year,
    SUM(amount) AS revenue,
    GROUPING(EXTRACT(YEAR FROM order_date)) AS g_year
FROM orders
GROUP BY ROLLUP (EXTRACT(YEAR FROM order_date));
```

In PostgreSQL, `GROUPING`'s argument must **match the grouping expression**. If you group by `EXTRACT(YEAR FROM order_date)`, you cannot arbitrarily pass the raw `order_date` column to `GROUPING` and expect the same meaning.

In many cases, to avoid repeating expressions and keep metadata clean, compute the grouping expression in a CTE first:

```sql
WITH normalized_orders AS (
    SELECT
        EXTRACT(YEAR FROM order_date) AS order_year,
        amount
    FROM orders
)
SELECT
    order_year,
    SUM(amount) AS revenue,
    GROUPING(order_year) AS g_year
FROM normalized_orders
GROUP BY ROLLUP (order_year);
```

This illustrates a query when an `orders` table has appropriate `order_date` and `amount` columns; it **does not require** `sales_demo` to contain those columns.

### 16.1. Why Isn't GROUPING(year) Equal to IS NULL?

If `order_date IS NULL`, `EXTRACT(YEAR FROM order_date)` evaluates to `NULL` in the source data. When producing the grand total, `order_year` is rolled out. You still need `GROUPING(order_year)` to distinguish:

- Unknown year in source data (`g_year = 0`).
- Total across all years (`g_year = 1`).

The mechanism is identical to region/channel: a grouping dimension can be a **computed expression**, not just a raw column.

## 17. Empty Datasets and Aggregate Functions

When a source dataset has zero rows, detail grouping levels and the empty grouping set `()` follow distinct SQL semantics:

- Real-value groups produce no rows when there are no source rows.
- The **dimensionless grand total** `()` can still produce one summary row over the empty input.
- In that summary row, `COUNT(*)` is `0`, while `SUM(amount)` typically returns `NULL` because there are no values to sum.

Demonstrating in PostgreSQL:

```sql
SELECT
    COUNT(*) AS source_rows,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region
FROM sales_demo
WHERE 1 = 0
GROUP BY ROLLUP (region);
```

The grand-total level `()` is represented with `g_region = 1` even when there is no data. This shows that `GROUPING` reflects **the chosen grouping level**, not how many source rows existed or what `SUM` returned.

When displaying a "0 revenue" KPI, decide whether `COALESCE(SUM(amount), 0)` aligns with business rules. A `NULL` total due to no rows can be formatted as 0 for reporting, yet that is a **display/arithmetic rule** and does not change the meaning of `GROUPING` flags.

## 18. Differences Across SQL Database Systems

Not every DBMS supports the same syntax for `ROLLUP`, `CUBE`, `GROUPING SETS`, and `GROUPING`.

| DBMS | Related capabilities | Notes |
| --- | --- | --- |
| **PostgreSQL** | `ROLLUP`, `CUBE`, `GROUPING SETS`, multi-argument `GROUPING(...)` | Main examples in this lesson; `GROUPING(...)` returns a bitmask. |
| **SQL Server** | `ROLLUP`, `CUBE`, `GROUPING SETS`, `GROUPING(expr)`, `GROUPING_ID(...)` | `GROUPING_ID` returns the multi-dimensional level code. |
| **Oracle Database** | `ROLLUP`, `CUBE`, `GROUPING SETS`, `GROUPING(expr)`, `GROUPING_ID(...)` | Supports multi-level aggregation with its own syntax/type rules. |
| **MySQL 8.x** | `WITH ROLLUP` and `GROUPING(...)` in supporting versions | `WITH ROLLUP` is standard there; do not assume all `CUBE`/`GROUPING SETS` features match PostgreSQL. |
| **SQLite** | No built-in `ROLLUP`/`CUBE`/`GROUPING` in core SQL | Can emulate levels using `UNION ALL` and manual flags. |

When porting SQL across systems, check **both feature support and version**. Sharing a function name does not guarantee every expression form or sort syntax behaves identically.

### 18.1. PostgreSQL

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY ROLLUP (region, channel);
```

PostgreSQL supports both multi-level grouping syntax and multi-argument `GROUPING`. Flags can be used in `SELECT`, `HAVING`, and `ORDER BY` according to grouping context.

### 18.2. SQL Server

T-SQL example:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel,
    GROUPING_ID(region, channel) AS grouping_mask
FROM dbo.sales_demo
GROUP BY ROLLUP (region, channel);
```

`GROUPING_ID(region, channel)` returns the level code corresponding to the `GROUPING` flags. Note that `dbo.sales_demo` simply illustrates schema-qualified naming in SQL Server; the Section 3 table was written for PostgreSQL, so do not assume it already exists on SQL Server.

### 18.3. MySQL

In MySQL 8.x with `GROUPING` support, the common subtotal syntax is:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel
FROM sales_demo
GROUP BY region, channel WITH ROLLUP;
```

`GROUPING` availability and argument limits depend on the MySQL version. Older MySQL versions support `WITH ROLLUP` without modern `GROUPING()` support, making it harder to tell source `NULL`s from subtotal `NULL`s in that single query.

Never use `region IS NULL` to detect total rows in MySQL if data can contain real `NULL`s: **the semantic trap is identical**.

### 18.4. Oracle Database

Oracle supports `GROUPING_ID`:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel,
    GROUPING_ID(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY ROLLUP (region, channel);
```

You can use flags to relabel or isolate report levels. Pay attention to string types, `NULL` presentation, and DBMS syntax when porting examples from PostgreSQL to Oracle.

### 18.5. SQLite: Emulating with UNION ALL

SQLite lacks built-in `GROUPING` and `ROLLUP` in core SQL. To produce a report equivalent to `ROLLUP(region, channel)`, **compute each level separately** and combine them with `UNION ALL`.

```sql
-- SQLite: assumes sales_demo has been created with similar data.
SELECT region, channel, SUM(amount) AS revenue,
       0 AS g_region, 0 AS g_channel
FROM sales_demo
GROUP BY region, channel

UNION ALL

SELECT region, NULL AS channel, SUM(amount) AS revenue,
       0 AS g_region, 1 AS g_channel
FROM sales_demo
GROUP BY region

UNION ALL

SELECT NULL AS region, NULL AS channel, SUM(amount) AS revenue,
       1 AS g_region, 1 AS g_channel
FROM sales_demo;
```

The `0`/`1` flags here are **assigned manually per level**, not returned by a `GROUPING` function.

**Why `UNION ALL` instead of `UNION`?** Because rows at different levels can share identical displayed values. `UNION` removes duplicate rows and can drop desired levels if distinguishing flags/levels are missing; `UNION ALL` directly concatenates the grouping sets and preserves every row.

This is a workaround for engines lacking native multi-level aggregation, and is not necessarily optimized like a built-in `ROLLUP`.

## 19. Cost and Multi-Level Report Design

`ROLLUP`, `CUBE`, and `GROUPING SETS` are great for generating multiple summary levels from one source. Still, keep dimension count in mind.

With `n` dimensions:

- `ROLLUP(a, b, c, ...)` generates a prefix chain of **n + 1 grouping sets** in simple column lists.
- `CUBE` over `n` dimensions generates **2^n grouping sets**.
- `GROUPING SETS` lets you list only the required levels explicitly.

For instance, a 2D `CUBE` has 4 grouping sets; a 5D `CUBE` has 32 grouping sets. The number of **result rows** can be far larger because each grouping set generates groups based on actual data values.

### 19.1. Avoid Generating Unused Levels

If a dashboard needs only:

- Revenue by region/channel.
- Regional totals.
- Grand total.

then `ROLLUP(region, channel)` is the natural choice. There is no need to use `CUBE` and generate channel totals if the screen does not display them.

When you need a non-hierarchical subset of levels, `GROUPING SETS` lets you specify them precisely.

### 19.2. Never Sum Rows Across Different Levels

On our sample dataset, source revenue is `340`. Yet summing all 11 `revenue` rows from `ROLLUP(region, channel)` yields `1,020` because each source row contributes to three report levels.

To obtain the true total:

- Pick the **single grand-total row**.
- Or sum rows from **one single grouping level** forming a non-overlapping partition, such as the detail rows.
- Never blindly sum detail + subtotal + grand total.

`GROUPING` flags are invaluable for preventing this double-counting bug in reporting code.

### 19.3. Indexes and Execution Plans

Performance depends on data volume, indexes, the optimizer, and the requested summary levels. One `ROLLUP` query can be cleaner than multiple separate queries, though there is no universal guarantee it is always faster than every alternative.

Prioritize getting the grouping levels and `NULL` semantics right first, then inspect execution plans (`EXPLAIN` in PostgreSQL or equivalent) against realistic data.

## 20. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Treating every `NULL` in `ROLLUP` as a grand total | `NULL` can come from source records | Use `GROUPING(column)` |
| Using `COALESCE(region, 'TOTAL')` for labeling | Merges missing-region label with all-regions total | `CASE WHEN GROUPING(region)=1 ... WHEN region IS NULL ...` |
| Assuming `GROUPING(column)=0` means no `NULL` values | `0` only means the dimension is still grouped | Check `column IS NULL` separately when needed |
| Using `WHERE channel IS NULL` to select subtotal rows | `WHERE` filters source rows before totals are built | Use `HAVING GROUPING(channel)=1` or filter a CTE |
| Using `HAVING channel IS NULL` without checking flags | Matches both real `NULL` details and rolled-up subtotals | Combine with `GROUPING(channel)` |
| Thinking `ROLLUP(region, channel)` includes channel totals | `ROLLUP` uses prefixes, so it only builds regional totals | Use `CUBE`, reorder `ROLLUP`, or use `GROUPING SETS` |
| Reading bitmasks without checking argument order | Bit weights shift when arguments are reordered | Document the `GROUPING(region,channel)` order |
| Summing all rows of a `ROLLUP` output | Each source row is counted at multiple levels | Filter to one level using grouping flags |
| Assuming `COUNT(channel)=COUNT(*)` on subtotal rows | `COUNT(channel)` skips source `NULL`s | Choose the counting expression matching the question |
| Copying `GROUPING_ID` from SQL Server to PostgreSQL | Function names differ | PostgreSQL uses multi-argument `GROUPING(...)` |
| Omitting `ORDER BY` on the final result | Level and row order is not guaranteed | Sort by grouping flags and dimension keys |
| Confusing `SUM`'s `NULL` with dimension `NULL`s | They have different causes and meanings | Inspect aggregate behavior and grouping flags separately |

## 21. Practice Exercises and Solutions

Use the `sales_demo` table created in Section 3. Exercises 1 through 9 demonstrate PostgreSQL syntax.

### Exercise 1. Find the Detail Row Where Both Dimensions Are Real NULLs

**Requirement:** From `ROLLUP(region, channel)`, retrieve only the row where both `region` and `channel` are `NULL` in the source data.

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region, channel) = 0
   AND region IS NULL
   AND channel IS NULL;
```

**Answer:** one row with `revenue = 10`. `GROUPING(...)=0` proves both dimensions are still active grouping keys.

### Exercise 2. Why Are There Two Rows for Bắc / NULL?

Examine `ROLLUP(region, channel)`:

| region | channel | revenue |
| --- | --- | ---: |
| Bắc | `NULL` | 40 |
| Bắc | `NULL` | 200 |

**Question:** Which row is the subtotal?

**Answer:** the `200` row has `GROUPING(channel)=1`, combining Online, Store, and unknown channel. The `40` row has `GROUPING(channel)=0` and is the real `NULL`-channel data group.

### Exercise 3. Reading Bitmasks

With `GROUPING(region, channel)`, explain codes `0`, `1`, `2`, and `3`.

**Answer:**

- `0`: detail across both dimensions.
- `1`: regional subtotal (channel omitted).
- `2`: channel subtotal (region omitted).
- `3`: overall grand total.

`ROLLUP(region, channel)` never generates code `2`; `CUBE` generates all four codes.

### Exercise 4. Retrieve Exactly the Three Regional Subtotals

```sql
SELECT region, SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region) = 0
   AND GROUPING(channel) = 1
ORDER BY region NULLS LAST;
```

**Answer:** Bắc `200`, Nam `100`, real `NULL` region `40`.

### Exercise 5. Retrieve the Grand Total 340 from ROLLUP

```sql
SELECT SUM(amount) AS revenue
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region, channel) = 3;
```

**Answer:** one row, `revenue = 340`.

### Exercise 6. Retrieve the Unknown-Channel Subtotal in CUBE

**Requirement:** Select revenue of records with `channel IS NULL` across **all regions** from `CUBE(region, channel)`.

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region, channel) AS grouping_mask
FROM sales_demo
GROUP BY CUBE (region, channel)
HAVING GROUPING(region) = 1
   AND GROUPING(channel) = 0
   AND channel IS NULL;
```

**Answer:** `region = NULL` (region rolled out), `channel = NULL` (genuinely unknown channel), `revenue = 70`, group mask `2`.

If you changed `GROUPING(channel)=0` to `1`, you would select the **table grand total** instead of the missing-channel group.

### Exercise 7. Distinguish the Four NULL/NULL Rows in CUBE

**Requirement:** Fill in the level name for these four rows:

| revenue | grouping_mask | Level to identify |
| ---: | ---: | --- |
| 10 | 0 | ? |
| 40 | 1 | ? |
| 70 | 2 | ? |
| 340 | 3 | ? |

**Answer:**

- `10`: detail where both region and channel are unknown.
- `40`: unknown-region subtotal, all channels.
- `70`: unknown-channel subtotal, all regions.
- `340`: grand total across all regions and channels.

### Exercise 8. Labeling with CASE

**Requirement:** When `region` is `NULL`, label:

- `ALL REGIONS` if it is the grand total.
- `UNKNOWN` if it comes from real data.

```sql
SELECT
    CASE
        WHEN GROUPING(region) = 1 THEN 'ALL REGIONS'
        WHEN region IS NULL THEN 'UNKNOWN'
        ELSE region
    END AS region_label,
    SUM(amount) AS revenue,
    GROUPING(region) AS g_region
FROM sales_demo
GROUP BY ROLLUP (region)
ORDER BY GROUPING(region), region NULLS LAST;
```

**Answer:** label `UNKNOWN` accompanies total `40`; label `ALL REGIONS` accompanies total `340`.

### Exercise 9. Count Source Rows of the Bắc Subtotal Row

```sql
SELECT
    region,
    COUNT(*) AS row_count,
    COUNT(channel) AS known_channel_count
FROM sales_demo
GROUP BY ROLLUP (region, channel)
HAVING GROUPING(region) = 0
   AND GROUPING(channel) = 1
   AND region = 'Bắc';
```

**Answer:** `row_count = 3` while `known_channel_count = 2`, because one Bắc row has `channel IS NULL`.

### Exercise 10. What If the DBMS Lacks GROUPING?

**Requirement:** Explain how to emulate `ROLLUP(region, channel)` levels in SQLite.

**Suggested answer:** Use three queries:

1. `GROUP BY region, channel` with flags `(0,0)`.
2. `GROUP BY region` with flags `(0,1)`.
3. Total without `GROUP BY` with flags `(1,1)`.

Combine them with `UNION ALL`, keeping the flags in the output. Never look at `IS NULL` to guess summary levels.

## 22. Checklist to Never Confuse Data NULLs with Subtotal NULLs

When writing multi-level reports, answer these in order:

1. **Could this `NULL` already exist in the source data?** If the grouping column is nullable, the answer is yes.
2. **Which grouping set does this row belong to?** `GROUPING(column)=0` means the dimension participates in grouping; `1` means it was rolled out.
3. **Do you want detail, subtotal, or grand total?** Use `GROUPING` flags or multi-dimensional bitmasks to filter accurately.
4. **Do you need display labels?** Use `CASE` checking `GROUPING` first, then `IS NULL` for real values.
5. **Are numbers double-counted by mixing summary levels?** Never sum all rows from `ROLLUP`/`CUBE` to get the table grand total.
6. **Which SQL dialect are you running?** PostgreSQL has multi-argument `GROUPING(...)`; SQL Server and Oracle have `GROUPING_ID`; MySQL typically uses `WITH ROLLUP`; SQLite requires manual emulation if unsupported.

**Core principle:** `GROUPING(column)` **does not check whether a value is `NULL`**. It checks whether the grouping dimension was **rolled out at the current aggregation level**. By clearly distinguishing `GROUPING(column)=0` from `GROUPING(column)=1`, you can build accurate summary reports, interpret `NULL` rows properly, and avoid mislabeling missing data as subtotals or grand totals.
