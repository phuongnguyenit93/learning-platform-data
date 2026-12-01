# CUBE and GROUPING SETS for Multiple Grouping Combinations

In SQL reporting, a standard `GROUP BY` query returns results for **one combination of grouping columns**. For instance, `GROUP BY region, channel` gives revenue for each *region–channel* pair. Yet a dashboard often needs revenue **by region**, **by channel**, and the **system-wide total** within the same result set.

You could write four separate `GROUP BY` queries and combine them with `UNION ALL`. However, SQL also provides two tools designed specifically for multi-level aggregation:

- **`GROUPING SETS`**: explicitly lists **the exact grouping combinations** the report needs.
- **`CUBE`**: generates **every possible grouping combination** from the specified dimensions, including the empty set `()` representing the grand total.

This lesson belongs to the **Data Aggregation** chapter of Database SQL. Practice examples use PostgreSQL, focusing on how to read and predict results across grouping levels, use `GROUPING()` to identify subtotals and grand totals, handle true `NULL`s in the data, prevent double-counting totals, and choose the right construct for multi-dimensional reporting.

## 1. What Does Each Report Row Represent?

Before writing an aggregation query, distinguish **input data grain** from **output result grain**.

For example, a transactions table has one row per sale:

| `sale_id` | `region` | `channel` | `amount` |
| ---: | --- | --- | ---: |
| 1 | North | Online | 100 |
| 2 | North | Store | 80 |
| 3 | South | Online | 120 |

With `GROUP BY region, channel`, each result row represents one **region and channel pair**. With `GROUP BY region`, each row represents **one region**, regardless of channel. When combining both levels into one report, you must know which rows are **pair details**, which are **single-dimension subtotals**, and which is the **grand total**.

One way to visualize it:

```text
Source transactions
    │
    ├── By (region, channel) ──> each region/channel pair
    ├── By (region) ───────────> total per region
    ├── By (channel) ──────────> total per channel
    └── By () ────────────────> system-wide grand total
```

**These results overlap in their underlying source data.** The same transaction contributes to multiple summary levels, so you must never blindly sum all rows of the report as if they were independent transactions.

## 2. Creating a Practice Dataset You Can Verify by Hand

Run the following in a PostgreSQL session for study. The temporary table `demo_sales_cube` exists only for the current session.

```sql
CREATE TEMP TABLE demo_sales_cube (
    sale_id       INTEGER PRIMARY KEY,
    sale_date     DATE NOT NULL,
    region        TEXT,
    channel       TEXT NOT NULL,
    product_group TEXT NOT NULL,
    amount        NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status        TEXT NOT NULL
        CHECK (status IN ('paid', 'cancelled'))
);

INSERT INTO demo_sales_cube
    (sale_id, sale_date, region, channel,
     product_group, amount, status)
VALUES
    ( 1, DATE '2025-05-01', 'North', 'Online', 'Books', 100.00, 'paid'),
    ( 2, DATE '2025-05-01', 'North', 'Store',  'Books',  80.00, 'paid'),
    ( 3, DATE '2025-05-02', 'South', 'Online', 'Books', 120.00, 'paid'),
    ( 4, DATE '2025-05-02', 'South', 'Store',  'Tech',  200.00, 'paid'),
    ( 5, DATE '2025-05-03', 'North', 'Online', 'Tech',  150.00, 'paid'),
    ( 6, DATE '2025-05-03', 'South', 'Online', 'Tech',   90.00, 'paid'),
    ( 7, DATE '2025-05-04', NULL,    'Online', 'Books', 50.00, 'paid'),
    ( 8, DATE '2025-05-04', 'North', 'Store',  'Tech',   70.00, 'paid'),
    ( 9, DATE '2025-05-05', 'South', 'Store',  'Books',  60.00, 'cancelled'),
    (10, DATE '2025-05-05', 'South', 'Online', 'Books',  30.00, 'paid'),
    (11, DATE '2025-05-06', NULL,    'Store',  'Tech',   40.00, 'paid'),
    (12, DATE '2025-05-06', 'North', 'Online', 'Books',  25.00, 'cancelled');
```

The dataset has **12 transactions**: **10 paid** and **2 cancelled**. `region = NULL` on transactions `7` and `11` means **unknown region**, not a summary row. They are included deliberately to expose a very common mistake when reading `CUBE` outputs.

In this lesson, "revenue" is defined as the **sum of `amount` for `paid` transactions**. `cancelled` transactions do not count toward revenue. This is a convention for the example, not a replacement for a real system's revenue-recognition policy.

### 2.1. Filtered Set for Revenue Calculation

```sql
SELECT sale_id, region, channel, product_group, amount
FROM demo_sales_cube
WHERE status = 'paid'
ORDER BY sale_id;
```

Values used:

| `sale_id` | `region` | `channel` | `product_group` | `amount` |
| ---: | --- | --- | --- | ---: |
| 1 | North | Online | Books | 100 |
| 2 | North | Store | Books | 80 |
| 3 | South | Online | Books | 120 |
| 4 | South | Store | Tech | 200 |
| 5 | North | Online | Tech | 150 |
| 6 | South | Online | Tech | 90 |
| 7 | `NULL` | Online | Books | 50 |
| 8 | North | Store | Tech | 70 |
| 10 | South | Online | Books | 30 |
| 11 | `NULL` | Store | Tech | 40 |

Total paid amount:

```text
100 + 80 + 120 + 200 + 150 + 90 + 50 + 70 + 30 + 40
= 930
```

This is our **baseline total** throughout the lesson.

### 2.2. Computing Separate Totals Before Learning CUBE

| Grouping level | Group value | Total paid `amount` |
| --- | --- | ---: |
| Region | North | 400 |
| Region | South | 440 |
| Region | `NULL` (unknown) | 90 |
| Channel | Online | 540 |
| Channel | Store | 390 |
| Product group | Books | 380 |
| Product group | Tech | 550 |
| System-wide | All | 930 |

Verification:

```text
400 + 440 + 90 = 930  (sum across regions)
540 + 390      = 930  (sum across channels)
380 + 550      = 930  (sum across product groups)
```

These are additions **within a single partitioning level**, not additions across different types of subtotals.

## 3. Reviewing Standard GROUP BY

First, aggregate by region–channel pair:

```sql
SELECT
    region,
    channel,
    COUNT(*) AS paid_sales,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region, channel
ORDER BY region NULLS LAST, channel;
```

The result has **6 groups**:

| `region` | `channel` | `paid_sales` | `revenue` |
| --- | --- | ---: | ---: |
| North | Online | 2 | 250 |
| North | Store | 2 | 150 |
| South | Online | 3 | 240 |
| South | Store | 1 | 200 |
| `NULL` | Online | 1 | 50 |
| `NULL` | Store | 1 | 40 |

`SUM(amount)` sums within each group formed by `GROUP BY`. For North–Online, the two transactions are 100 and 150, so group revenue is 250.

Three key observations:

1. `GROUP BY region, channel` produces one row per **distinct combination** of the two columns.
2. Rows with `region IS NULL` still get grouped by the remaining columns; `NULL` does not automatically drop data from `GROUP BY`.
3. The result **does not yet include** North's total of 400, Online's total of 540, or the grand total of 930. Obtaining those levels requires additional aggregation.

### 3.1. Three Separate GROUP BY Queries for Three Views

By region:

```sql
SELECT region, SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region
ORDER BY region NULLS LAST;
```

By channel:

```sql
SELECT channel, SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY channel
ORDER BY channel;
```

System-wide:

```sql
SELECT SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid';
```

Corresponding results:

- By region: North 400, South 440, unknown region 90.
- By channel: Online 540, Store 390.
- System-wide: 930.

`GROUPING SETS` lets you request all of these levels in **a single aggregation query**.

## 4. GROUPING SETS: Specifying Exact Grouping Levels

General syntax:

```sql
SELECT dimension_columns, aggregate_functions
FROM source
WHERE ...
GROUP BY GROUPING SETS (
    (dimension_a, dimension_b),
    (dimension_a),
    (dimension_b),
    ()
);
```

Each item inside `GROUPING SETS` is a separate **set of grouping columns**. Using our practice example:

```sql
SELECT
    region,
    channel,
    COUNT(*) AS paid_sales,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS (
    (region, channel),  -- Each region/channel pair
    (region),           -- Total by region
    (channel),          -- Total by channel
    ()                  -- Grand total
)
ORDER BY region NULLS LAST, channel NULLS LAST;
```

Logically, this computes **four types of groups**:

| Grouping set | Grouping columns | Result level | Rows on sample data |
| --- | --- | --- | ---: |
| `(region, channel)` | Region and channel | Pair detail | 6 |
| `(region)` | Region | Region subtotal | 3 |
| `(channel)` | Channel | Channel subtotal | 2 |
| `()` | No grouping columns | Grand total | 1 |
| **Total** | | | **12** |

There are 12 **report** rows, even though the source table has only 10 paid transactions. This is completely normal: a single transaction contributes to multiple summary levels.

### 4.1. What Does the Empty Grouping Set `()` Mean?

`()` has no dimensions to split rows into multiple groups. When input rows exist, it creates **a single group encompassing all filtered rows**.

```sql
SELECT SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS (());
```

The result is 930, identical to an ordinary aggregation query without `GROUP BY` over the same dataset.

Be careful to distinguish:

- `()` inside `GROUPING SETS` is **an aggregation level**.
- `NULL` in a data column is **an unknown/missing value in a source row**.

Both can display as `NULL` in the report output, yet they carry completely different meanings.

### 4.2. GROUPING SETS Corresponds to UNION ALL Queries

Conceptually, the four-level example above is equivalent to combining:

```sql
-- PostgreSQL: illustrates expressing this via separate SELECTs.
SELECT region, channel, 'detail'::text AS level_name,
       SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region, channel

UNION ALL

SELECT region, NULL::text, 'region_total',
       SUM(amount)
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region

UNION ALL

SELECT NULL::text, channel, 'channel_total',
       SUM(amount)
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY channel

UNION ALL

SELECT NULL::text, NULL::text, 'grand_total',
       SUM(amount)
FROM demo_sales_cube
WHERE status = 'paid';
```

`UNION ALL` preserves rows from each level, even when rows share identical displayed values. In practice, `GROUPING SETS` is more concise and gives the optimizer an opportunity to compute multiple aggregation levels in one plan; there is no guarantee it is always faster than every `UNION ALL` formulation on every DBMS and dataset.

In the `UNION ALL` example, we manually added the `level_name` string to identify the grouping level. With `GROUPING SETS`, the database provides `GROUPING()` to do this **without manually attaching strings in every branch**.

## 5. The Biggest Pitfall: Real NULL vs. Omitted-Column NULL?

In `GROUPING SETS` output, columns **not belonging to the current grouping set** are displayed as `NULL`. Yet the source table can also contain real `NULL`s.

Consider three cases:

| Observed result | Could mean |
| --- | --- |
| `region = NULL, channel = Online, revenue = 50` | Detail: transaction with unknown region, sold Online |
| `region = NULL, channel = Online, revenue = 540` | Subtotal: **all regions**, Online channel |
| `region = NULL, channel = NULL, revenue = 930` | System-wide grand total |

Looking solely at `region` and `channel`, it is very easy to confuse an unknown-region detail row with the Online subtotal. Moreover, `(NULL, NULL)` appears for both the **unknown-region subtotal** (revenue 90) and the **grand total** (revenue 930).

**Never use `region IS NULL` alone to conclude a row is the all-regions total.** In this example, `region IS NULL` also represents real data.

## 6. GROUPING(): Detecting Columns Omitted from the Grouping Set

PostgreSQL supports `GROUPING(...)` in queries with `GROUPING SETS`, `ROLLUP`, or `CUBE`.

- `GROUPING(region) = 0`: the `region` expression **is present** in the current grouping set.
- `GROUPING(region) = 1`: the `region` expression **was omitted** from the current grouping set.
- The same holds for `channel` and other dimensions.

This function identifies the **aggregation level**, rather than checking the data column's value. Therefore, a row with a true source `region IS NULL` still has `GROUPING(region) = 0` when grouping by region.

### 6.1. Query with Full GROUPING Flags

```sql
SELECT
    region,
    channel,
    GROUPING(region) AS g_region,
    GROUPING(channel) AS g_channel,
    GROUPING(region, channel) AS group_code,
    COUNT(*) AS paid_sales,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS (
    (region, channel),
    (region),
    (channel),
    ()
)
ORDER BY
    group_code,
    region NULLS FIRST,
    channel NULLS FIRST;
```

Expected result, grouped by `group_code` for clarity:

| `region` | `channel` | `g_region` | `g_channel` | `group_code` | `revenue` |
| --- | --- | ---: | ---: | ---: | ---: |
| North | Online | 0 | 0 | 0 | 250 |
| North | Store | 0 | 0 | 0 | 150 |
| South | Online | 0 | 0 | 0 | 240 |
| South | Store | 0 | 0 | 0 | 200 |
| `NULL` | Online | 0 | 0 | 0 | 50 |
| `NULL` | Store | 0 | 0 | 0 | 40 |
| North | `NULL` | 0 | 1 | 1 | 400 |
| South | `NULL` | 0 | 1 | 1 | 440 |
| `NULL` | `NULL` | 0 | 1 | 1 | 90 |
| `NULL` | Online | 1 | 0 | 2 | 540 |
| `NULL` | Store | 1 | 0 | 2 | 390 |
| `NULL` | `NULL` | 1 | 1 | 3 | 930 |

With the exact `ORDER BY` in the query, within `group_code = 0` the two `NULL` region rows appear before North and South; the table above is **arranged by semantic group** for readability. Content and row counts are identical.

Two key points to remember:

1. `group_code = 0` includes every detail group, including groups with a **real `NULL` region**.
2. `group_code = 3` is the grand total, regardless of whether source data contains `NULL`s.

### 6.2. How the Bitmask of GROUPING(a, b) Is Computed

In PostgreSQL, `GROUPING(region, channel)` combines flags in argument order. With two columns:

```text
GROUPING(region, channel)
    = 2 * GROUPING(region) + GROUPING(channel)
```

| `GROUPING(region)` | `GROUPING(channel)` | Binary | `group_code` | Meaning |
| ---: | ---: | --- | ---: | --- |
| 0 | 0 | `00` | 0 | By `region, channel` |
| 0 | 1 | `01` | 1 | By `region` |
| 1 | 0 | `10` | 2 | By `channel` |
| 1 | 1 | `11` | 3 | Grand total `()` |

**The rightmost argument is the least significant bit.** If you swap the arguments to `GROUPING(channel, region)`, the numeric codes for the single-dimension subtotals swap accordingly. The group code is not a "global group ID"; it is interpreted strictly according to the **order of expressions passed to `GROUPING`**.

With three dimensions `(region, channel, product_group)`, the weights from left to right are **4, 2, 1**:

```text
GROUPING(region, channel, product_group)
 = 4 * GROUPING(region)
 + 2 * GROUPING(channel)
 + 1 * GROUPING(product_group)
```

Code 7 (binary `111`) is the grand total; code 0 is the three-dimensional detail group. Code 1 means **product_group was omitted**, while region and channel remain in the grouping key.

### 6.3. Assigning Clear Aggregation-Level Labels

```sql
SELECT
    CASE
        WHEN GROUPING(region) = 1 THEN 'ALL REGIONS'
        WHEN region IS NULL THEN '(Unknown region)'
        ELSE region
    END AS region_label,
    CASE
        WHEN GROUPING(channel) = 1 THEN 'ALL CHANNELS'
        ELSE channel
    END AS channel_label,
    CASE GROUPING(region, channel)
        WHEN 0 THEN 'detail'
        WHEN 1 THEN 'region_total'
        WHEN 2 THEN 'channel_total'
        WHEN 3 THEN 'grand_total'
    END AS level_name,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
ORDER BY
    GROUPING(region, channel),
    region NULLS LAST,
    channel NULLS LAST;
```

With this approach:

- `(Unknown region) / Online` with revenue 50 is clearly **the unknown-region data group**, not the Online subtotal.
- `ALL REGIONS / Online` with revenue 540 is the **channel subtotal**.
- `ALL REGIONS / ALL CHANNELS` with revenue 930 is the **grand total**.

These labels are strictly for presentation. It is best to keep **raw key columns and `level_name`/`group_code` separate**, rather than overwriting raw keys with display strings that hinder further processing.

### 6.4. GROUPING() Is Neither GROUP BY Nor a Counting Function

Names can be misleading:

- `GROUP BY`: forms the groups.
- `GROUPING(...)`: reports whether a grouping expression was **omitted from the current grouping set**; with multiple arguments, returns a bitmask.
- `COUNT(*)`: counts source rows in the group.
- `SUM(amount)`: sums values in the group.

`GROUPING(region) = 1` does **not** mean the group has one region, and `GROUPING(region) = 0` does **not** mean zero rows. It is an aggregation-level structural flag.

## 7. CUBE: Generating Every Grouping Combination from Dimensions

Syntax:

```sql
GROUP BY CUBE (region, channel)
```

is equivalent in requested grouping sets to:

```sql
GROUP BY GROUPING SETS (
    (region, channel),
    (region),
    (channel),
    ()
)
```

With **n dimensions**, a full `CUBE` produces **2ⁿ grouping sets**, because each dimension has two possibilities: **included** or **omitted**.

| Dimensions | CUBE grouping sets |
| ---: | ---: |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1,024 |

This is the number of **grouping levels**, not the number of output rows. Each level can produce thousands or millions of groups if a dimension has high cardinality.

### 7.1. Two Dimensions: Region and Channel

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue,
    GROUPING(region, channel) AS group_code
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
ORDER BY
    group_code,
    region NULLS LAST,
    channel NULLS LAST;
```

This returns the same 12 rows listed in the `GROUPING SETS` section. For two dimensions, `CUBE` is concise shorthand when you genuinely want **all four levels**.

### 7.2. Three Dimensions: Region, Channel, and Product Group

```sql
SELECT
    region,
    channel,
    product_group,
    SUM(amount) AS revenue,
    GROUPING(region, channel, product_group) AS group_code
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel, product_group)
ORDER BY
    group_code,
    region NULLS LAST,
    channel NULLS LAST,
    product_group NULLS LAST;
```

This query requests eight grouping sets:

| Binary code | Numeric code | Grouping set | Report level |
| --- | ---: | --- | --- |
| `000` | 0 | `(region, channel, product_group)` | Full three-dimensional detail |
| `001` | 1 | `(region, channel)` | Total per region–channel pair |
| `010` | 2 | `(region, product_group)` | Total per region–product group |
| `011` | 3 | `(region)` | Total per region |
| `100` | 4 | `(channel, product_group)` | Total per channel–product group |
| `101` | 5 | `(channel)` | Total per channel |
| `110` | 6 | `(product_group)` | Total per product group |
| `111` | 7 | `()` | System-wide grand total |

Examples:

- `group_code = 0`, North–Online–Books: revenue 100.
- `group_code = 1`, North–Online–`NULL`: revenue 250 (both Books and Tech).
- `group_code = 2`, North–`NULL`–Books: revenue 180 (100 Online + 80 Store).
- `group_code = 3`, North–`NULL`–`NULL`: revenue 400.
- `group_code = 6`, `NULL`–`NULL`–Books: revenue 380.
- `group_code = 7`, `NULL`–`NULL`–`NULL`: revenue 930.

The `NULL`s in this example must be read alongside `group_code` to tell which column was omitted. When a region is genuinely unknown, `NULL` also appears in groups that retain `region`.

### 7.3. Why Can High-Dimensional CUBE Become Huge?

Suppose there are four dimensions: region (10 values), channel (4), product group (100), and month (24). Just the finest detail level across **all four dimensions** can have up to `10 × 4 × 100 × 24 = 96,000` populated groups, depending on source data distribution. `CUBE` adds 15 more aggregation levels on top of that.

The **actual** number of rows depends on combinations present in the data and `WHERE` filters; `CUBE` does not invent combinations absent from the detail data. Even so, the number of levels grows exponentially by powers of two, causing compute, sorting, and network transfer costs to escalate rapidly.

If a dashboard needs only 5 out of 16 combinations, use `GROUPING SETS` to pick those exact 5 levels rather than building a 4-dimensional `CUBE` and discarding most of its output.

## 8. Comparing CUBE, ROLLUP, and GROUPING SETS

These three constructs often appear side by side yet serve different needs.

| Construct | How grouping sets are generated | Best for |
| --- | --- | --- |
| `GROUP BY region, channel` | Only `(region, channel)` | One fixed detail level |
| `ROLLUP(region, channel)` | `(region, channel)`, `(region)`, `()` | Hierarchy: region → channel → total |
| `CUBE(region, channel)` | `(region, channel)`, `(region)`, `(channel)`, `()` | All two-dimensional combinations |
| `GROUPING SETS((region,channel),(channel),())` | Exactly the three listed levels | Reports needing specific combinations |

### 8.1. ROLLUP Follows Dimension Order

```sql
SELECT region, channel, SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY ROLLUP (region, channel);
```

With two columns, `ROLLUP(region, channel)` generates:

```text
(region, channel)
(region)
()
```

It does **not** generate standalone `(channel)`. Reversing the order:

```sql
GROUP BY ROLLUP (channel, region)
```

produces:

```text
(channel, region)
(channel)
()
```

Now subtotals exist for channel, not region. `ROLLUP` fits when dimensions form **an ordered hierarchy**. `CUBE` fits when dimensions are independent perspectives and you need every combination.

### 8.2. Three Dimensions: ROLLUP Produces n + 1 Levels, CUBE Produces 2ⁿ Levels

For `(region, channel, product_group)`:

```text
ROLLUP:
(region, channel, product_group)
(region, channel)
(region)
()
=> 4 levels

CUBE:
(region, channel, product_group)
(region, channel)
(region, product_group)
(region)
(channel, product_group)
(channel)
(product_group)
()
=> 8 levels
```

For a "country → province → district" hierarchy, `ROLLUP` is the natural choice. When you want flexible slicing across region, channel, and product category, `CUBE` fits, provided you watch output size.

### 8.3. GROUPING SETS Combines Levels Flexibly

To get only region–channel, region–product group, product group, and grand total:

```sql
SELECT
    region,
    channel,
    product_group,
    GROUPING(region, channel, product_group) AS group_code,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS (
    (region, channel),
    (region, product_group),
    (product_group),
    ()
)
ORDER BY
    group_code,
    region NULLS LAST,
    channel NULLS LAST,
    product_group NULLS LAST;
```

This query **does not** request `(channel)`, `(region)`, or `(channel, product_group)`. That selectivity is a major advantage when a dashboard needs only specific combinations.

Expected row counts:

- By `(region, channel)`: 6 groups.
- By `(region, product_group)`: 6 groups.
- By `(product_group)`: 2 groups.
- Grand total `()`: 1 group.

Total: **15 result rows** when each grouping set appears once on this dataset.

In PostgreSQL, you can combine grouping constructs like `GROUPING SETS` with `ROLLUP` or `CUBE` inside `GROUP BY` according to supported syntax. However, mixing multiple grouping items can produce a **Cartesian product of sets** or duplicate grouping sets; for complex reports, listing each grouping set explicitly is easier to control.

## 9. GROUPING SETS with One Dimension Always Kept

Sometimes every output row must belong to **a specific region**, while showing channel breakdowns and the regional subtotal within each region.

PostgreSQL syntax:

```sql
SELECT
    region,
    channel,
    GROUPING(channel) AS channel_omitted,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region,
         GROUPING SETS (
             (channel),
             ()
         )
ORDER BY
    region NULLS LAST,
    GROUPING(channel),
    channel;
```

Equivalent to:

```sql
GROUP BY GROUPING SETS (
    (region, channel),
    (region)
)
```

`region` stays in every grouping set; only `channel` toggles between "included" and "omitted."

Example for North:

| `region` | `channel` | `channel_omitted` | `revenue` |
| --- | --- | ---: | ---: |
| North | Online | 0 | 250 |
| North | Store | 0 | 150 |
| North | `NULL` | 1 | 400 |

There is no 930 grand total and no 540/390 channel totals, because no grouping set omits `region`.

This works well when users view a report with "region as the root level and channel as the sub-level," while **not wanting cross-region channel totals**.

## 10. Using GROUPING() to Filter Levels Instead of Guessing from NULL

A `CUBE` report may generate multiple levels while a UI wants only regional subtotals and the grand total. You can filter by **aggregation-level code** using `HAVING`:

```sql
SELECT
    region,
    channel,
    GROUPING(region, channel) AS group_code,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
HAVING GROUPING(region, channel) IN (1, 3)
ORDER BY group_code, region NULLS LAST;
```

The output contains:

- Code 1: North 400, South 440, unknown region 90.
- Code 3: grand total 930.

Total: 4 rows.

### 10.1. WHERE and HAVING Do Not Replace Each Other

`WHERE` filters **source rows before aggregation**:

```sql
WHERE status = 'paid'
  AND channel = 'Online'
```

If you add `channel = 'Online'` before `GROUP BY CUBE(region,channel)`, the grand total becomes **Online revenue = 540**, not system-wide revenue 930.

`HAVING` filters **groups after aggregation**:

```sql
HAVING GROUPING(region, channel) = 3
```

returns only the grand total of the source rows selected by `WHERE`. The two clauses serve different purposes.

### 10.2. Filtering by Aggregate Value Can Drop Rows Across Different Levels

```sql
SELECT
    region,
    channel,
    GROUPING(region, channel) AS group_code,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
HAVING SUM(amount) >= 200;
```

This predicate applies to **every grouping set**. For instance, North–Online (250) is kept, North–Store (150) is dropped, yet the North subtotal (400) is still kept. There is no contradiction: those rows belong to **different grouping levels**.

If a dashboard wants only "region–channel pairs with revenue at least 200," add a level filter:

```sql
HAVING GROUPING(region, channel) = 0
   AND SUM(amount) >= 200
```

Result: only detail groups meeting the threshold: North–Online 250, South–Online 240, South–Store 200.

### 10.3. Avoid Inferring Levels from NULL Positions

The following condition is **semantically wrong** for finding the grand total:

```sql
-- WRONG: can match real NULL data groups and other subtotals.
HAVING region IS NULL AND channel IS NULL
```

On our sample table, `(NULL,NULL)` rows represent both the unknown-region subtotal (90) and the grand total (930). Use `GROUPING(region, channel) = 3` to pinpoint the grand total accurately.

## 11. Multiple Metrics in One Report: COUNT, SUM, AVG, and FILTER

`GROUPING SETS`/`CUBE` only define **grouping levels**. Within each level, you can compute multiple different aggregates:

```sql
SELECT
    region,
    channel,
    GROUPING(region, channel) AS group_code,
    COUNT(*) AS all_transactions,
    COUNT(*) FILTER (WHERE status = 'paid') AS paid_transactions,
    COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled_transactions,
    COALESCE(
        SUM(amount) FILTER (WHERE status = 'paid'),
        0::numeric
    ) AS paid_revenue
FROM demo_sales_cube
GROUP BY CUBE (region, channel)
ORDER BY
    group_code,
    region NULLS LAST,
    channel NULLS LAST;
```

This uses PostgreSQL's `FILTER (WHERE ...)` on aggregates. At the grand total level (`group_code = 3`), the result is:

| `all_transactions` | `paid_transactions` | `cancelled_transactions` | `paid_revenue` |
| ---: | ---: | ---: | ---: |
| 12 | 10 | 2 | 930 |

Notes:

- `COUNT(*)` counts every row in the group, including cancelled.
- `COUNT(*) FILTER (WHERE status = 'paid')` counts only paid.
- `SUM(amount) FILTER (WHERE status = 'paid')` sums only paid amounts.
- `COALESCE(..., 0)` here specifies that groups **with zero paid transactions** display 0 revenue. Under other business rules, missing data may need to stay `NULL`.

This lets a dashboard show both total transaction count and paid revenue without restricting the entire input via `WHERE status='paid'` for every metric.

### 11.1. Interpret AVG at the Right Level

`AVG(amount)` computes the **average transaction amount** in the group, not the average of regional or channel revenues. As the grouping level changes, the row set entering the average changes too.

For example, total paid revenue is 930 across 10 transactions, so:

```text
AVG(amount) across all paid transactions = 930 / 10 = 93
```

This is not the "average revenue per region":

```text
(400 + 440 + 90) / 3 = 310
```

Both numbers are meaningful, yet they are not equivalent. To get the average of **regional totals**, aggregate by region first and then compute `AVG` over the appropriate regional subtotals.

### 11.2. COUNT(DISTINCT ...) and Data Grain

If the source table has one row per **product line**, yet you want to count **orders**, `COUNT(*)` inside `CUBE` counts product lines, not orders. Use `COUNT(DISTINCT order_id)` inside each grouping set, or build a dataset normalized to the report's proper grain.

Conceptual example:

```sql
-- Assume order_lines has multiple rows per order.
SELECT
    region,
    channel,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(line_amount) AS revenue
FROM order_lines
GROUP BY CUBE (region, channel);
```

`order_lines` is an illustrative table **not included in our sample dataset**. If a single order spans multiple channels or product groups in the source data, that same order can be counted in multiple detail groups. Summing `COUNT(DISTINCT order_id)` across subtotals will not necessarily equal the grand total due to entity overlap across dimensions.

Know **what entity each source row represents** before choosing `COUNT(*)`, `COUNT(DISTINCT ...)`, or monetary sums.

## 12. Avoid Re-Summing Subtotals: Each Level Views the Same Data

With two dimensions, `CUBE(region, channel)` generates four grouping sets. Each paid transaction in this lesson is counted:

1. Once in `(region, channel)`.
2. Once in `(region)`.
3. Once in `(channel)`.
4. Once in `()`.

Therefore, summing the **entire `revenue` column across all 12 `CUBE` rows** produces:

```text
region + channel level: 930
region level:           930
channel level:          930
grand total level:      930
--------------------------------
Sum of all rows:      3,720
```

`3,720` is **not the store's revenue**; it is the result of adding four overlapping views of the exact same 930 units of revenue.

Misleading query example:

```sql
WITH summary AS (
    SELECT
        region,
        channel,
        SUM(amount) AS revenue
    FROM demo_sales_cube
    WHERE status = 'paid'
    GROUP BY CUBE (region, channel)
)
SELECT SUM(revenue) AS wrong_total
FROM summary;
-- 3720.00 on the sample dataset
```

To get the system-wide total from `CUBE`, **select the grand total row explicitly**:

```sql
WITH summary AS (
    SELECT
        region,
        channel,
        GROUPING(region, channel) AS group_code,
        SUM(amount) AS revenue
    FROM demo_sales_cube
    WHERE status = 'paid'
    GROUP BY CUBE (region, channel)
)
SELECT revenue
FROM summary
WHERE group_code = 3;
-- 930.00
```

Or compute directly from the source table:

```sql
SELECT SUM(amount)
FROM demo_sales_cube
WHERE status = 'paid';
```

### 12.1. Do Not Sum Subtotals and Call It the Grand Total When Groups Overlap

In multi-dimensional reports, regional subtotals and channel subtotals both cover the entire dataset. Summing both yields **1,860**, counting the same data twice.

Even if you sum only rows that look like "totals" (`region IS NULL` or `channel IS NULL`), you still double-count or mix in real `NULL` regions. Use `group_code` or `level_name` to select **one single partition level** before summing.

### 12.2. When Does the Sum of Groups Equal the Grand Total?

For an **additive** metric like `SUM(amount)`, if groups within a single grouping set form a **disjoint partition** of the source set, the sum of those groups equals the grand total.

For example, by region:

```text
North 400 + South 440 + Unknown 90 = 930
```

Similarly, by channel:

```text
Online 540 + Store 390 = 930
```

Never sum **two different partitions** together. For non-additive metrics or distinct counts across dimensions, evaluate overlap carefully.

## 13. ORDER BY: Presenting Subtotals Next to Detail Rows

`GROUPING SETS` and `CUBE` do not guarantee output order without `ORDER BY`. Rows with `NULL` in particular can make default ordering hard to read.

If you want the table ordered as:

1. Each region.
2. Channels within that region.
3. Regional subtotal right after its channels.
4. System-wide channel subtotals.
5. Grand total last.

Write:

```sql
SELECT
    region,
    channel,
    GROUPING(region) AS region_omitted,
    GROUPING(channel) AS channel_omitted,
    GROUPING(region, channel) AS group_code,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
ORDER BY
    GROUPING(region) ASC,
    region ASC NULLS LAST,
    GROUPING(channel) ASC,
    channel ASC NULLS LAST;
```

How the sort keys work:

- `GROUPING(region) = 0` first: levels retaining `region` stay at the top.
- `region ... NULLS LAST`: North, South, then the unknown-region detail group.
- `GROUPING(channel) = 0` first: per-channel details appear before the region subtotal.
- When `GROUPING(region) = 1`, channel totals appear before the grand total because `GROUPING(channel) = 0` precedes `1`.

When returning results to an API or report export, keep the level-flag columns in the payload even if the UI only uses them for styling.

### 13.1. Avoid Using Display Labels as Grouping Keys

Do not rely on `CASE WHEN region IS NULL THEN 'ALL'`, because true `NULL` values get turned into the grand-total label. Build grouping sets using raw keys and grouping flags **first**, and **only then** generate display labels based on `GROUPING`.

If an input table ever had a real region named `'ALL REGIONS'`, using raw display strings would collide with business data. `group_code` or boolean flags let software distinguish them reliably.

## 14. Grouping by Month and Multiple Dimensions

Many reports aggregate by **time + region + channel**. For example, monthly paid revenue across two dimensions plus monthly totals:

```sql
WITH sales_in_month AS (
    SELECT
        DATE_TRUNC('month', sale_date::timestamp)::date AS month_start,
        region,
        channel,
        amount
    FROM demo_sales_cube
    WHERE status = 'paid'
)
SELECT
    month_start,
    region,
    channel,
    GROUPING(region, channel) AS level_code,
    SUM(amount) AS revenue
FROM sales_in_month
GROUP BY month_start,
         GROUPING SETS (
             (region, channel),
             (region),
             (channel),
             ()
         )
ORDER BY
    month_start,
    level_code,
    region NULLS LAST,
    channel NULLS LAST;
```

Here `month_start` is **always kept in every group**, while region and channel are included or omitted per grouping set. Since the sample data only contains May 2025, every total carries `month_start = 2025-05-01`.

If replaced with:

```sql
GROUP BY CUBE (month_start, region, channel)
```

some grouping sets **omit month too**, creating totals across all months. That is a different requirement: useful for multi-month rollups, but wrong if every row must belong to a specific month.

### 14.1. Expression-Based Grouping Requires Clear Scope

`GROUPING()` in PostgreSQL accepts expressions appearing in the grouping specification, subject to expression-matching rules. When grouping by an expression such as `DATE_TRUNC('month', ...)`, defining `month_start` in a CTE first and grouping by the new column name is clearer and less error-prone:

```sql
WITH prepared AS (
    SELECT
        DATE_TRUNC('month', sale_date::timestamp)::date
            AS month_start,
        amount
    FROM demo_sales_cube
)
SELECT
    month_start,
    GROUPING(month_start) AS month_omitted,
    SUM(amount) AS revenue
FROM prepared
GROUP BY GROUPING SETS (
    (month_start),
    ()
);
```

The output contains one monthly total row and one grand-total row for `prepared`. Because this query **does not filter `status = 'paid'`**, it includes both cancelled transactions; if you want paid revenue per our earlier convention, add the filter inside the CTE.

### 14.2. GROUPING SETS Does Not Synthesize Empty Months

If June has zero transactions, `GROUP BY month_start` does not create a June row with revenue 0. `CUBE` and `GROUPING SETS` compute **aggregation levels over existing data**, not a calendar generator or Cartesian catalog of unobserved combinations.

To report every month including months with zero transactions, you typically need:

1. The target set of months/periods (calendar table or `generate_series` in PostgreSQL).
2. Monthly aggregated results.
3. `LEFT JOIN` from the calendar set to the aggregated results.
4. Explicit `NULL`/0 display rules.

Similarly, if a channel never occurred in a region, that pair will not appear with 0 revenue automatically. To display a "full region × channel grid," use a proper dimension/combination catalog and join against it.

## 15. GROUPING SETS in Real-World Multi-Dimensional Reporting

Suppose a manager wants these four breakdowns in **a single data fetch**:

- Revenue by `region, channel` to track channel performance per region.
- Revenue by `region, product_group` to see product mix per region.
- Revenue by `product_group` for overall product totals.
- Grand total to reconcile system-wide revenue.

This requirement **does not need all levels** of a 3D `CUBE`, so use explicit grouping sets:

```sql
WITH paid_sales AS (
    SELECT
        region,
        channel,
        product_group,
        amount
    FROM demo_sales_cube
    WHERE status = 'paid'
),
report AS (
    SELECT
        region,
        channel,
        product_group,
        GROUPING(region, channel, product_group) AS group_code,
        COUNT(*) AS sale_count,
        SUM(amount) AS revenue
    FROM paid_sales
    GROUP BY GROUPING SETS (
        (region, channel),
        (region, product_group),
        (product_group),
        ()
    )
)
SELECT
    CASE group_code
        WHEN 1 THEN 'region_channel'
        WHEN 2 THEN 'region_product'
        WHEN 6 THEN 'product'
        WHEN 7 THEN 'grand_total'
    END AS report_level,
    region,
    channel,
    product_group,
    sale_count,
    revenue
FROM report
ORDER BY
    group_code,
    region NULLS LAST,
    channel NULLS LAST,
    product_group NULLS LAST;
```

Code breakdown:

| Grouping set | Omitted dimensions | Binary | `group_code` |
| --- | --- | --- | ---: |
| `(region, channel)` | product_group | `001` | 1 |
| `(region, product_group)` | channel | `010` | 2 |
| `(product_group)` | region, channel | `110` | 6 |
| `()` | all three dimensions | `111` | 7 |

For the `region_product` level, specific groups are:

| `region` | `product_group` | `revenue` |
| --- | --- | ---: |
| North | Books | 180 |
| North | Tech | 220 |
| South | Books | 150 |
| South | Tech | 290 |
| `NULL` (unknown) | Books | 50 |
| `NULL` (unknown) | Tech | 40 |

Sum of `region_product` groups:

```text
180 + 220 + 150 + 290 + 50 + 40 = 930
```

The `product` level returns Books 380 and Tech 550; grand total returns 930. These totals **reconcile with one another**, yet must never be added together into a single revenue figure.

### 15.1. What Extra Metadata Should Be Returned to a Dashboard?

Besides dimension keys and aggregates, a multi-level reporting API should consider returning:

| Field | Meaning |
| --- | --- |
| `group_code` | Identifies which dimensions were omitted |
| `report_level` | Clear name of the aggregation level |
| `region` / `channel` / `product_group` | Raw dimension keys, possibly containing real `NULL`s |
| `revenue` | Computed metric for the current level |
| `sale_count` | Number of transactions contributing to the current level |
| `as_of` or `period_start/end` | Consistent reporting time window |
| `currency_code` if needed | Currency unit to prevent summing across currencies |

Labels like `ALL REGIONS` or `Unknown region` are presentation concerns; level codes and raw keys are what let system components distinguish semantics reliably.

## 16. Subtle Edge Cases

### 16.1. Two Identical Grouping Sets Can Produce Duplicate Rows

Example of duplicate grouping levels:

```sql
SELECT region, SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS (
    (region),
    (region)
);
```

In PostgreSQL, duplicate grouping sets produce duplicate result rows for each region value. This differs from a plain `GROUP BY region`.

Do not assume `GROUPING SETS` automatically deduplicates repeated levels. When combining `ROLLUP`, `CUBE`, and other grouping items, watch out for accidentally generating the same grouping key set multiple times. If duplicates are unwanted, specify unique levels or use the DBMS's deduplication syntax where supported.

### 16.2. GROUPING() Cannot Be Used Arbitrarily Like a Row Function

`GROUPING(region)` is meaningful only inside an appropriate grouping context. You cannot replace `GROUPING()` with `IS NULL`, nor call it on an arbitrary expression not declared in the grouping clause per PostgreSQL's rules.

Valid example:

```sql
SELECT
    region,
    GROUPING(region) AS region_omitted,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS ((region), ());
```

Queries passing mismatched grouping expressions are rejected by PostgreSQL; using a CTE alias when grouping by complex computed expressions helps avoid mismatches.

### 16.3. An Empty Grouping Set Still Follows Empty-Input Aggregate Behavior

With a `WHERE` matching zero rows:

```sql
SELECT
    COUNT(*) AS row_count,
    SUM(amount) AS amount_sum
FROM demo_sales_cube
WHERE status = 'paid'
  AND sale_date < DATE '2000-01-01'
GROUP BY GROUPING SETS (());
```

The grand-total group `()` still returns **one row** with `COUNT(*) = 0` and `SUM(amount) = NULL`, per empty-set aggregate semantics. Column-based grouping sets have no keys present, so they emit zero detail rows.

This is why you must distinguish:

- **0 rows in output**: no groups formed at that level.
- **1 summary row with `COUNT(*) = 0`**: the empty grouping set `()` was emitted.
- **`SUM(amount) = NULL`**: no numeric values to sum under `SUM` rules; never assume 0 without an explicit display rule.

### 16.4. DISTINCT Is Not a Fix for Duplicate Grouping Results

If a query produces duplicate rows from repeated grouping sets, `SELECT DISTINCT` collapses them without explaining **why** they duplicated. Worse, rows from **different levels** can happen to share the same displayed keys and amounts (especially with true `NULL`s or single-channel regions), so `DISTINCT` can accidentally erase a needed reporting level without distinguishing metadata.

The right fix is specifying **the exact desired grouping sets** and retaining `GROUPING`/`group_code` flags. Use `DISTINCT` only when the business genuinely wants deduplication across the selected columns.

### 16.5. Presentation Guardrails in BI Tools

If a BI tool receives `CUBE` output without knowing which row is the grand total, it may re-aggregate rows and report inflated numbers. Always pass explicit **level metadata** and restrict downstream aggregation to one level at a time.

For example, never feed all 12 `CUBE` rows into a bar chart and let the tool compute `SUM(revenue)` for "All"; the figure will be multiplied. Instead, filter `group_code = 0` for a pair chart, `group_code = 1` for a region chart, `group_code = 2` for a channel chart, or `group_code = 3` for the grand-total KPI card.

## 17. Performance and Scalability

`CUBE` and `GROUPING SETS` express multi-level logic concisely, yet they are not free. Cost depends on:

- Number of grouping sets generated.
- Actual cardinality of value combinations at each level.
- Number of source rows and selectivity of `WHERE`.
- Number of aggregates, especially memory-heavy ones like `COUNT(DISTINCT ...)`.
- Intermediate data size, sort/hash aggregation memory, and disk spill potential.
- How the DBMS optimizes and executes grouping sets.

### 17.1. Avoid CUBE Over Too Many Unneeded Dimensions

A 10-dimensional `CUBE` generates 1,024 grouping sets. If a report uses only 3 predetermined combinations, `GROUPING SETS` with 3 items matches the requirement directly and avoids wasted work.

A common pattern:

```sql
-- Selective set of levels:
GROUP BY GROUPING SETS (
    (month_start, region, channel),
    (month_start, region),
    (month_start),
    ()
)
```

Instead of:

```sql
-- May generate many unused levels:
GROUP BY CUBE (month_start, region, channel, product_group, seller_id)
```

The first provides four clear levels. The second creates 32 grouping sets across 5 dimensions, including many unrequested subtotals.

### 17.2. Filter Early When Business Logic Allows

If a report covers only paid 2025 orders, narrow the source set upfront:

```sql
WITH filtered AS (
    SELECT region, channel, amount
    FROM demo_sales_cube
    WHERE status = 'paid'
      AND sale_date >= DATE '2025-01-01'
      AND sale_date <  DATE '2026-01-01'
)
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM filtered
GROUP BY CUBE (region, channel);
```

This filter trims data before all grouping levels run. However, if the report needs **both cancelled count and paid revenue**, filtering `status='paid'` early would erase cancelled rows; in that case use per-metric `FILTER` as shown earlier.

"Filter early" is valid only when it matches **the data scope of every metric in the query**.

### 17.3. Never Assume an Index Always Makes GROUPING SETS Fast

An index on `(region, channel)` can help specific filters or scans, yet `CUBE` requires grouping combinations in different orders. The optimizer may pick various sort or hash plans. Adding an index does not guarantee every grouping set speeds up.

To inspect the plan of a PostgreSQL `SELECT`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    region,
    channel,
    SUM(amount)
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel);
```

`EXPLAIN ANALYZE` executes the query to measure row counts and timing; here the query is read-only. In production or on expensive queries, test in an appropriate environment with limits and inspect memory, I/O, timing, and returned group counts.

### 17.4. When to Pre-Aggregate

When transaction tables hold hundreds of millions of rows and dashboards only report by month and region, consider:

1. Aggregating transactions into an **intermediate summary table at the right grain** (e.g., one row per day–region–channel–product group).
2. Running `GROUPING SETS` over that smaller intermediate table for faster subtotals.
3. Managing incremental updates, late-arriving events, edits/deletes, and source reconciliation.

Pre-aggregation is safe only for metrics that remain additive across higher levels. `SUM(amount)` is additive; `COUNT(DISTINCT customer_id)` across intermediate groups is **not additive** when the same customer appears in multiple groups.

## 18. Distinguishing Multi-Dimensional SQL from GROUP BY Over JOINs

Reports often must `JOIN` a transactions table with region, product, or seller tables before aggregating.

For instance, suppose each transaction row is one product sale, while a category-labels table holds multiple description versions per product. If the `JOIN` lacks a predicate picking **exactly one label version** per transaction, a single sale can duplicate into two rows before entering `CUBE`.

Then revenue at **every aggregation level** gets doubled. `GROUPING SETS` cannot fix that bug.

Follow this design sequence:

```text
Identify source data grain
    ↓
JOIN dimension tables at matching grain without unintended row multiplication
    ↓
Filter transactions per business rules
    ↓
Compute metrics at the proper source grain
    ↓
GROUPING SETS or CUBE
    ↓
Attach level flags and display labels
    ↓
Reconcile each level against source totals
```

When an invoice has multiple lines and you need **unique invoice counts**, be extra careful with `COUNT(DISTINCT ...)` and overlapping groups. Never treat a matching grand total as sole proof of correctness; overcounting and undercounting bugs can cancel each other out.

## 19. Differences Across SQL Database Systems

DBMSs do not support all grouping constructs identically.

| DBMS | Capabilities and notes |
| --- | --- |
| **PostgreSQL** | Supports `GROUPING SETS`, `ROLLUP`, `CUBE`, and `GROUPING(...)`; bitmask is determined by argument order. Main examples use PostgreSQL syntax. |
| **SQL Server** | Supports `GROUPING SETS`, `ROLLUP`, `CUBE`, `GROUPING`, and `GROUPING_ID`; consult SQL Server docs for code calculation and output rules. |
| **Oracle Database** | Supports `ROLLUP`, `CUBE`, `GROUPING SETS`, and `GROUPING`/`GROUPING_ID` for multi-dimensional reporting. |
| **MySQL** | Supports `WITH ROLLUP`/`ROLLUP` depending on syntax and version; does not natively provide full PostgreSQL-style `CUBE`/`GROUPING SETS` by default. Multiple `GROUP BY`s with `UNION ALL` may be needed. |
| **SQLite** | No PostgreSQL-equivalent `CUBE`/`GROUPING SETS` syntax; multi-level aggregation can be written as separate `GROUP BY` queries combined with `UNION ALL`. |

Analytical engines like BigQuery, DuckDB, and cloud data warehouses also support multi-dimensional grouping in their respective versions/configurations, though syntax and limits vary. When deploying across systems, verify features against your **running DBMS version** rather than copying a query verbatim.

### 19.1. UNION ALL Workaround When GROUPING SETS Is Unavailable

On SQL engines supporting only standard `GROUP BY`:

```sql
SELECT
    region,
    channel,
    'detail' AS level_name,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region, channel

UNION ALL

SELECT
    region,
    NULL AS channel,
    'region_total' AS level_name,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region

UNION ALL

SELECT
    NULL AS region,
    NULL AS channel,
    'grand_total' AS level_name,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid';
```

This snippet selects **three levels**: detail, region total, and grand total. To include channel totals, add a corresponding `GROUP BY channel` branch.

When using `UNION ALL`, declare and cast `NULL` types consistently if required by your DBMS, and include `level_name` or a level code so true `NULL`s are never confused with omitted columns. Never casually replace `UNION ALL` with `UNION`: `UNION` deduplicates rows across the output column list, which can erase desired reporting levels if distinguishing metadata is absent.

## 20. Practice Exercises with Solutions

These exercises use `demo_sales_cube` from Section 2. Predict the grouping levels and totals from the paid dataset before running the SQL.

### Exercise 1 — Count Detail Groups

```sql
SELECT region, channel, SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region, channel;
```

**Question:** How many rows are returned, and what is the sum of revenues across these same-level groups?

**Answer:** There are 6 detail rows: North–Online 250, North–Store 150, South–Online 240, South–Store 200, Unknown–Online 50, Unknown–Store 40. The sum at this **single detail grouping level** is 930.

### Exercise 2 — Which Levels Does GROUPING SETS Include?

```sql
SELECT region, channel, SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY GROUPING SETS (
    (region, channel),
    (region),
    ()
);
```

**Answer:** Three levels: region–channel pairs (6 rows), regions (3 rows), and grand total (1 row). **10 rows** total. There are no system-wide channel subtotals because `(channel)` was not listed.

### Exercise 3 — Which Level Does CUBE Add Beyond ROLLUP?

```sql
GROUP BY CUBE (region, channel)
```

versus:

```sql
GROUP BY ROLLUP (region, channel)
```

**Answer:** `CUBE` adds the `(channel)` grouping set that `ROLLUP` omits. On our sample data, that adds Online 540 and Store 390. Thus `CUBE` returns 12 rows while `ROLLUP` returns 10 rows when filtering for `paid`.

### Exercise 4 — Real NULL or Subtotal?

Suppose one result row has:

```text
region = NULL
channel = Online
revenue = 50
```

and another row has:

```text
region = NULL
channel = Online
revenue = 540
```

**Answer:** The row with 50 is a detail group whose real region is unknown: `GROUPING(region, channel) = 0`. The row with 540 is the Online subtotal across **all regions**: `GROUPING(region, channel) = 2`. Checking `region IS NULL` alone cannot distinguish them.

### Exercise 5 — Meaning of GROUPING Codes

For `GROUPING(region, channel)`, explain codes 0, 1, 2, and 3.

**Answer:**

- 0: both region and channel are in the group.
- 1: channel omitted, region kept.
- 2: region omitted, channel kept.
- 3: both omitted, grand total.

The rightmost argument of `GROUPING` corresponds to the least significant bit.

### Exercise 6 — Retrieve Only Channel Totals

Write a query extracting Online and Store from `CUBE`, excluding details, regional subtotals, and grand total.

```sql
SELECT
    channel,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
HAVING GROUPING(region, channel) = 2
ORDER BY channel;
```

**Answer:** Online 540, Store 390. Code 2 means region was omitted while channel remained in the group.

### Exercise 7 — Why Is the Sum of All CUBE Rows 3,720?

```sql
WITH report AS (
    SELECT region, channel, SUM(amount) AS revenue
    FROM demo_sales_cube
    WHERE status = 'paid'
    GROUP BY CUBE (region, channel)
)
SELECT SUM(revenue) FROM report;
```

**Answer:** Every paid transaction is counted once in each of the **four grouping sets**. `930 × 4 = 3,720`. This is overlapping addition, not actual revenue. To get total revenue, select the row with `GROUPING(region, channel) = 3`.

### Exercise 8 — Totals by Region and Product Group

```sql
SELECT
    region,
    product_group,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY region, product_group
ORDER BY region NULLS LAST, product_group;
```

**Answer:** North–Books 180, North–Tech 220, South–Books 150, South–Tech 290, Unknown–Books 50, Unknown–Tech 40. There are 6 rows. Their same-level sum is 930.

### Exercise 9 — Pick Specific Grouping Sets Instead of a 3D CUBE

Requirement: four levels `(region,channel)`, `(region,product_group)`, `(product_group)`, `()`. Write the `GROUP BY` clause.

**Answer:**

```sql
GROUP BY GROUPING SETS (
    (region, channel),
    (region, product_group),
    (product_group),
    ()
)
```

This generates 15 rows on the sample data (6 + 6 + 2 + 1), avoiding unrequested levels.

### Exercise 10 — HAVING vs. WHERE

To report **all paid transactions** while displaying only `region/channel` detail groups with revenue at least 200, write:

```sql
SELECT
    region,
    channel,
    SUM(amount) AS revenue
FROM demo_sales_cube
WHERE status = 'paid'
GROUP BY CUBE (region, channel)
HAVING GROUPING(region, channel) = 0
   AND SUM(amount) >= 200
ORDER BY region NULLS LAST, channel;
```

**Answer:** North–Online 250; South–Online 240; South–Store 200. Using `HAVING SUM(amount) >= 200` without the level code would also return qualifying subtotals and the grand total.

### Exercise 11 — COUNT(*) Differs from Paid Revenue

```sql
SELECT
    GROUPING(region, channel) AS group_code,
    COUNT(*) AS all_count,
    COUNT(*) FILTER (WHERE status = 'paid') AS paid_count,
    SUM(amount) FILTER (WHERE status = 'paid') AS paid_amount
FROM demo_sales_cube
GROUP BY CUBE (region, channel)
HAVING GROUPING(region, channel) = 3;
```

**Answer:** One grand-total row: `all_count = 12`, `paid_count = 10`, and `paid_amount = 930`. `COUNT(*)` does not filter out cancelled rows automatically; per-metric filtering lives in `FILTER`.

### Exercise 12 — How Many Grouping Sets for Ten Dimensions?

A query uses:

```sql
GROUP BY CUBE (
    dim1, dim2, dim3, dim4, dim5,
    dim6, dim7, dim8, dim9, dim10
)
```

**Answer:** `2^10 = 1,024` grouping sets. You cannot determine the exact output row count without knowing the cardinalities and actual data combinations. If the report needs only a few levels, specify `GROUPING SETS` explicitly.

### Exercise 13 — Does GROUPING SETS Synthesize Months with Zero Sales?

June has zero transactions. Does `GROUP BY month_start, GROUPING SETS((region),())` generate a row for June?

**Answer:** No. Grouping sets aggregate only groups present in the input data; to show June as 0, use a calendar/month set and `LEFT JOIN` to the aggregated results, substituting 0 for `NULL` where appropriate.

### Exercise 14 — A Grouping Set Listed Twice

```sql
GROUP BY GROUPING SETS (
    (region),
    (region)
)
```

**Answer:** In PostgreSQL, repeated levels produce duplicate result rows; they do not automatically represent two different regions. Fix the grouping sets list to request `(region)` only once when duplicates are not wanted.

## 21. Multi-Level Report Design Workflow

When tasked with a multi-dimensional summary report, follow this order:

1. **Identify the source data grain.** Is one row a transaction, line item, order, or customer? Do `JOIN`s alter the grain?
2. **Define metrics first.** Which statuses count as revenue, at what level, and are there `NULL`s, refunds, or multiple currencies?
3. **List the exact reporting levels needed.** Write out lists like `(region,channel)`, `(region)`, `(channel)`, `()` on paper.
4. **Pick the construct.** Single level: `GROUP BY`; hierarchy: `ROLLUP`; all combinations: `CUBE`; selective levels: `GROUPING SETS`.
5. **Attach level metadata.** Use `GROUPING(...)` to identify omitted columns; never guess from `IS NULL`.
6. **Handle true NULL values.** Distinguish unknown-value groups from subtotals; generate display labels only after identifying the level.
7. **Reconcile every level with the source.** Each full partition must match the grand total for additive metrics; never sum overlapping subtotals.
8. **Control filtering.** `WHERE` filters input to all groups; `HAVING` filters summary rows; `FILTER` defines each aggregate's contributing subset.
9. **Sort output intentionally.** Use `ORDER BY` with `GROUPING`/level codes and dimension keys rather than relying on default order.
10. **Evaluate size and performance.** `CUBE` levels scale as `2^n`; use `GROUPING SETS` when only a few combinations are needed, inspect execution plans, and consider grain-aligned pre-aggregation.

The essence of **`GROUPING SETS`** is allowing multiple definitions of "a group" to coexist in one result; the essence of **`CUBE`** is generating every combination of keeping or omitting the given dimensions. When you clearly understand **aggregation levels**, **`GROUPING` flags**, **true `NULL`s**, and **subtotal overlap**, you can build multi-dimensional reports that are explainable and reconcilable without ever counting the same data twice.
