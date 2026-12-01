# GROUP BY Single Column, Multiple Columns, and Expressions

In a database, each row typically describes **a specific event or entity**: an order, a login attempt, a payment. Yet business questions often require looking at data at a more summarized level: **how many orders per region**, **revenue by region and sales channel**, or **total transaction value by month**.

`GROUP BY` transforms detail rows into **groups of rows sharing a grouping key**, and then combines with aggregate functions such as `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX` to produce **one row per group**.

This lesson belongs to the **Data Aggregation** chapter of Database SQL and focuses on three ways to define groups:

1. **Single column:** e.g., `GROUP BY region`.
2. **Multiple columns:** e.g., `GROUP BY region, sales_channel`.
3. **One or more expressions:** e.g., grouping by month derived from `ordered_at`, or by a normalized value of a column.

What matters is not merely memorizing syntax. You must clearly determine **what a single result row represents**, know which columns are allowed in `SELECT`, and avoid duplicating rows before summing. The examples primarily use **PostgreSQL**; notable differences across DBMSs are noted explicitly.

## 1. Running Sample Dataset

Suppose a store has a `sales_orders` table. **Each row in the table is one order**, uniquely identified by `order_id`.

| order_id | customer_id | region | sales_channel | ordered_at | status | amount (VND) |
|---:|---:|---|---|---|---|---:|
| 1001 | 1 | Hà Nội | Online | 2026-06-01 | PAID | 120000 |
| 1002 | 2 | Hà Nội | Store | 2026-06-01 | PAID | 80000 |
| 1003 | 3 | TP.HCM | Online | 2026-06-02 | PAID | 200000 |
| 1004 | 1 | Hà Nội | Online | 2026-06-02 | CANCELLED | 50000 |
| 1005 | 4 | TP.HCM | Store | 2026-06-03 | PAID | 150000 |
| 1006 | 5 | Đà Nẵng | Online | 2026-06-04 | PAID | 90000 |
| 1007 | 1 | Hà Nội | Online | 2026-07-01 | PAID | 220000 |
| 1008 | 3 | TP.HCM | Online | 2026-07-02 | PENDING | 70000 |
| 1009 | 5 | Đà Nẵng | Store | 2026-07-03 | PAID | 110000 |
| 1010 | 3 | TP.HCM | Online | 2026-07-04 | PAID | 300000 |
| 1011 | 2 | Hà Nội | Store | 2026-07-04 | PAID | 60000 |
| 1012 | 3 | TP.HCM | Online | 2026-07-05 | PAID | 200000 |

From this table:

- There are **12 orders** in total.
- There are **10 orders** with status `PAID`; order `1004` is cancelled, and `1008` is pending.
- The total `amount` of `PAID` orders is **1,530,000 VND**.
- There are three `region` values, two `sales_channel` values, and two months in the data.

When the question asks for "paid revenue," our examples use the convention of counting only `PAID` orders. In a real system, revenue may also depend on refunds, discounts, and accounting rules; this lesson uses a small model to focus on `GROUP BY`.

## 2. Thinking About Result Grain

**Grain** answers the question: **which entity or group does each row represent?**

```text
Source table: each row = one order
                  │
                  ├── GROUP BY region
                  │      each result row = one region
                  │
                  ├── GROUP BY region, sales_channel
                  │      each result row = one (region, channel) pair
                  │
                  └── GROUP BY month(ordered_at)
                         each result row = one month
```

Without `GROUP BY`, the statement:

```sql
SELECT order_id, region, sales_channel, amount
FROM sales_orders
WHERE status = 'PAID'
ORDER BY order_id;
```

returns **10 rows**, where each row is one paid order.

By contrast:

```sql
SELECT region, COUNT(*) AS paid_order_count
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

returns **3 rows**, where each row is one region. The detail rows for each region have been collapsed into one group to be counted.

> `GROUP BY` changes the grain of the result. Before writing `SELECT`, state aloud: "Should each result row represent **one region**, **one region–channel**, or **one month**?"

## 3. General Syntax and Logical Processing Order

Common syntax:

```sql
SELECT
    group_expression_1,
    group_expression_2,
    AGGREGATE_FUNCTION(measure_column) AS measure
FROM source_table
WHERE row_condition
GROUP BY group_expression_1, group_expression_2
HAVING group_condition
ORDER BY sort_expression;
```

Where:

| Component | Role |
|---|---|
| `FROM` | Identifies the data source |
| `WHERE` | Retains **source rows** matching the condition |
| `GROUP BY` | Creates groups based on the values of one or more expressions |
| `COUNT`/`SUM`/`AVG`/`MIN`/`MAX` | Computes aggregate values **within each group** |
| `HAVING` | Filters **groups** after aggregation |
| `SELECT` | Chooses the grouping keys and aggregated measures to output |
| `ORDER BY` | Specifies the order of **result rows** |

You can read it as an approximate logical processing flow:

```text
FROM / JOIN
      ↓
WHERE                   filters individual rows
      ↓
GROUP BY                partitions into groups
      ↓
Aggregate functions     COUNT, SUM, AVG...
      ↓
HAVING                  filters individual groups
      ↓
SELECT                  produces output columns
      ↓
ORDER BY                sorts the returned groups
```

This is a **semantic mental model**, not a fixed physical execution order. The database optimizer may choose different execution algorithms while still preserving the exact query semantics.

## 4. Single-Column `GROUP BY`

### 4.1. Counting Orders per Region

Requirement: "How many **paid orders** are there in each region?"

```sql
SELECT
    region,
    COUNT(*) AS paid_order_count
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

Result (sort order may vary depending on collation):

| region | paid_order_count |
|---|---:|
| Hà Nội | 4 |
| TP.HCM | 4 |
| Đà Nẵng | 2 |

A group is formed from **all `PAID` orders sharing the same `region`**. The Hà Nội group contains orders `1001`, `1002`, `1007`, and `1011`, so `COUNT(*) = 4`.

You do not need—and should not write—application loops to count each region separately when the database can perform grouped aggregation directly.

### 4.2. Summing Amounts per Region

```sql
SELECT
    region,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY total_paid DESC, region ASC;
```

| region | paid_order_count | total_paid (VND) |
|---|---:|---:|
| TP.HCM | 4 | 850000 |
| Hà Nội | 4 | 480000 |
| Đà Nẵng | 2 | 200000 |

The `WHERE status = 'PAID'` condition is applied **before grouping**. Consequently, cancelled and pending orders are **not added** to the totals.

`SUM(amount)` does not "sum the whole table's column" by default: in a query with `GROUP BY region`, it sums **the remaining rows inside each region group**.

### 4.3. Common Aggregate Functions

```sql
SELECT
    region,
    COUNT(*) AS number_of_orders,
    SUM(amount) AS total_amount,
    AVG(amount) AS average_amount,
    MIN(amount) AS smallest_order,
    MAX(amount) AS largest_order
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

For TP.HCM: the four amounts are `200000`, `150000`, `300000`, and `200000`, giving a sum of `850000`, average `212500`, minimum `150000`, and maximum `300000`.

All functions in one `SELECT` operate on **the same post-`WHERE` row set and the same group structure**, though each function applies its own calculation rules.

## 5. Multi-Column `GROUP BY`: Each Value Combination Is a Group

Now the requirement changes: "Paid revenue by **each region and each sales channel**."

```sql
SELECT
    region,
    sales_channel,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, sales_channel
ORDER BY region, sales_channel;
```

The result has six groups:

| region | sales_channel | paid_order_count | total_paid (VND) |
|---|---|---:|---:|
| Hà Nội | Online | 2 | 340000 |
| Hà Nội | Store | 2 | 140000 |
| TP.HCM | Online | 3 | 700000 |
| TP.HCM | Store | 1 | 150000 |
| Đà Nẵng | Online | 1 | 90000 |
| Đà Nẵng | Store | 1 | 110000 |

**The grouping key here is a `(region, sales_channel)` pair**, not "group by region separately and then by channel separately." For instance, `(Hà Nội, Online)` includes orders `1001` and `1007`, distinct from `(Hà Nội, Store)` which includes orders `1002` and `1011`.

```text
PAID rows
├── Hà Nội
│   ├── Online → 1001, 1007
│   └── Store  → 1002, 1011
├── TP.HCM
│   ├── Online → 1003, 1010, 1012
│   └── Store  → 1005
└── Đà Nẵng
    ├── Online → 1006
    └── Store  → 1009
```

### 5.1. Adding Grouping Columns Changes the Grain

Compare:

```sql
-- One group per region.
GROUP BY region

-- One group per (region, channel) pair.
GROUP BY region, sales_channel

-- One group per (region, channel, status) triple.
GROUP BY region, sales_channel, status
```

Overall, adding columns to the grouping key makes groups **finer-grained**. Given the same input rows, the number of groups never decreases when you add a grouping expression, because existing groups can split into smaller subgroups.

However, **every possible combination does not necessarily appear**. If a region has no `Store` orders, `GROUP BY` does not invent a `Store` group with `COUNT = 0`. It creates groups only for combinations that **actually occur** after filtering.

### 5.2. `GROUP BY a, b` Does Not Generate Subtotals for `a`

```sql
SELECT region, sales_channel, SUM(amount)
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, sales_channel;
```

This query produces figures only for each pair. It **does not automatically append** a "Hà Nội Total" or "Grand Total" row.

If you need regional totals, write a separate query:

```sql
SELECT region, SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region;
```

Or consider `ROLLUP`/`GROUPING SETS` when studying subtotals and multi-level reporting. Do not assume `GROUP BY region, sales_channel` is an automatic hierarchical rollup command.

### 5.3. Group Order Is Not Guaranteed Without `ORDER BY`

`GROUP BY region, sales_channel` **does not promise** to return rows sorted by those two columns. The DBMS may use *hash aggregation*, sorting, or another execution strategy.

If the report needs a specific order:

```sql
ORDER BY region ASC, sales_channel ASC
```

If you want the highest-revenue region first, sort by the aggregated measure:

```sql
ORDER BY SUM(amount) DESC, region ASC, sales_channel ASC
```

The trailing columns act as tie-breakers when two groups have equal totals. In many DBMSs, you can also reference the aggregate expression's alias in `ORDER BY`, such as `ORDER BY total_paid DESC`.

## 6. `GROUP BY` Expressions: Defining Groups by Computed Values

A grouping key does not have to be a raw column. It can be an **expression** computed from the input data, such as:

- Extracting month/year from an order date.
- Normalizing region codes with `LOWER` and `TRIM`.
- Bucketing amounts into small/medium/large tiers with `CASE`.
- Classifying by string length, prefix, or value range.

The common rule: **rows that evaluate to the same grouping expression value go into the same group**.

### 6.1. Grouping by Month with `DATE_TRUNC` in PostgreSQL

Requirement: "Total paid amount by month."

```sql
SELECT
    DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY DATE_TRUNC('month', ordered_at::timestamp)::date
ORDER BY month_start;
```

Result:

| month_start | paid_order_count | total_paid (VND) |
|---|---:|---:|
| 2026-06-01 | 5 | 640000 |
| 2026-07-01 | 5 | 890000 |

`DATE_TRUNC('month', ordered_at::timestamp)` maps dates within the same month to **the start of that month**. Casting with `::date` formats a representative date like `2026-06-01`; every day in June shares the same grouping key.

In this example, `ordered_at` is a `DATE`, making the query relatively simple. When using a `TIMESTAMPTZ` column, determining "which month" requires specifying **the report's time zone**, because a timestamp near midnight can fall into two different months in UTC versus Vietnam time.

### 6.2. Grouping by Year and Month with `EXTRACT`

Another approach is extracting year and month separately:

```sql
SELECT
    EXTRACT(YEAR FROM ordered_at) AS order_year,
    EXTRACT(MONTH FROM ordered_at) AS order_month,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY
    EXTRACT(YEAR FROM ordered_at),
    EXTRACT(MONTH FROM ordered_at)
ORDER BY order_year, order_month;
```

**Do not group only by month number 1–12** if the dataset spans multiple years:

```sql
-- Wrong if the goal is each month of each year:
SELECT EXTRACT(MONTH FROM ordered_at), COUNT(*)
FROM sales_orders
GROUP BY EXTRACT(MONTH FROM ordered_at);
```

That query mixes **June 2025** and **June 2026** into the same group 6 if data spans multiple years. You must group by **both year and month**, or use a "month-start date" key that includes the year.

### 6.3. Grouping by Day of Week

For example, counting orders by day of the week:

```sql
-- PostgreSQL: ISODOW returns 1=Monday ... 7=Sunday.
SELECT
    EXTRACT(ISODOW FROM ordered_at) AS weekday_number,
    COUNT(*) AS order_count
FROM sales_orders
GROUP BY EXTRACT(ISODOW FROM ordered_at)
ORDER BY weekday_number;
```

This groups by **day of the week**, not by **specific calendar date**. All Mondays across multiple weeks collapse into one group. Choose the grouping key based on whether the question asks for "orders by weekday" or "orders by calendar date."

### 6.4. Grouping by a String-Normalization Expression

Suppose a system ingests channel names from multiple sources containing `Online`, ` online `, and `ONLINE`. If the business treats them as the same channel:

```sql
SELECT
    LOWER(BTRIM(sales_channel)) AS normalized_channel,
    COUNT(*) AS order_count
FROM sales_orders
GROUP BY LOWER(BTRIM(sales_channel))
ORDER BY normalized_channel;
```

`BTRIM` strips leading and trailing spaces in PostgreSQL; `LOWER` converts to lowercase according to locale rules. Records with **the same post-normalization result** land in one group.

Note: our sample channel names are already uniform, so this query only demonstrates the technique. In real data, it is better to normalize/validate on ingestion and store **canonical channel codes**, rather than having every report guess string-equivalence rules.

### 6.5. Grouping by `CASE`: Creating Value Bands

Requirement: "Count paid orders across three amount bands: under 100,000, from 100,000 to under 200,000, and 200,000 or more."

```sql
SELECT
    CASE
        WHEN amount < 100000 THEN 'under_100k'
        WHEN amount < 200000 THEN '100k_to_under_200k'
        ELSE '200k_or_more'
    END AS amount_band,
    COUNT(*) AS paid_order_count
FROM sales_orders
WHERE status = 'PAID'
GROUP BY
    CASE
        WHEN amount < 100000 THEN 'under_100k'
        WHEN amount < 200000 THEN '100k_to_under_200k'
        ELSE '200k_or_more'
    END
ORDER BY amount_band;
```

On the sample dataset:

| amount_band | paid_order_count |
|---|---:|
| `under_100k` | 3 |
| `100k_to_under_200k` | 3 |
| `200k_or_more` | 4 |

The buckets do not overlap: a value of exactly 100,000 falls into the second bucket; exactly 200,000 falls into the third bucket.

In this lesson, `amount` is declared `NOT NULL`. If the column were nullable, `ELSE '200k_or_more'` would accidentally place missing values into the largest tier. In that case, add a `WHEN amount IS NULL THEN 'unknown'` branch **before** the comparison conditions.

### 6.6. Avoiding Long Expression Repetition with a CTE

Repeating the same `CASE` expression in `SELECT` and `GROUP BY` can be hard to maintain. You can precompute the derived column in a CTE (`WITH`):

```sql
WITH classified AS (
    SELECT
        order_id,
        CASE
            WHEN amount < 100000 THEN 'under_100k'
            WHEN amount < 200000 THEN '100k_to_under_200k'
            ELSE '200k_or_more'
        END AS amount_band
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT amount_band, COUNT(*) AS paid_order_count
FROM classified
GROUP BY amount_band
ORDER BY amount_band;
```

Here the CTE gives the expression a clear name so the aggregation query is easier to read. It **does not automatically guarantee** faster execution: how CTEs are optimized depends on the DBMS, version, and query structure.

## 7. Combining Multiple Columns and Expressions

Question: "In each region, what is the monthly revenue?"

```sql
SELECT
    region,
    DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY
    region,
    DATE_TRUNC('month', ordered_at::timestamp)::date
ORDER BY region, month_start;
```

Result:

| region | month_start | paid_order_count | total_paid |
|---|---|---:|---:|
| Hà Nội | 2026-06-01 | 2 | 200000 |
| Hà Nội | 2026-07-01 | 2 | 280000 |
| TP.HCM | 2026-06-01 | 2 | 350000 |
| TP.HCM | 2026-07-01 | 2 | 500000 |
| Đà Nẵng | 2026-06-01 | 1 | 90000 |
| Đà Nẵng | 2026-07-01 | 1 | 110000 |

Each row is **a `(region, month_start)` pair**. A group does not represent "all months for the region" or "all regions for the month," but rather that specific combination.

If you add `sales_channel`:

```sql
GROUP BY
    region,
    sales_channel,
    DATE_TRUNC('month', ordered_at::timestamp)::date
```

the grain becomes **one region × one channel × one month**, producing more granular groups. Add grouping keys only when the output requires that level of breakdown; otherwise, report figures become overly fragmented.

### 7.1. A Sign of Wrong Grain

Suppose the prompt asks for **revenue per region**, yet the query writes:

```sql
SELECT region, customer_id, SUM(amount)
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, customer_id;
```

The result is no longer one row per region; each customer within a region gets their own group. The SQL is syntactically valid, yet it **does not return the structure the prompt requires**.

Before writing `GROUP BY`, state the grouping keys in one complete sentence:

> "Each result row is **one region**" → group by region only.

> "Each result row is **one region in one month**" → group by region and the month expression.

## 8. Rules for `SELECT` Columns When Using `GROUP BY`

A common question: why is this query invalid in PostgreSQL?

```sql
-- Invalid in PostgreSQL:
SELECT region, order_id, SUM(amount)
FROM sales_orders
GROUP BY region;
```

One region group can contain **multiple `order_id` values**. When returning a single row representing the region, the DBMS does not know which `order_id` to place in the result. Under SQL aggregation rules, an expression in `SELECT` must generally be one of:

1. **A grouping key expression** or an expression functionally determined by the grouping keys per the DBMS's rules.
2. **An aggregate expression** such as `COUNT(*)`, `SUM(amount)`, or `MIN(order_id)`.
3. **A constant or an expression independent of detail rows**.

Fix the query to match the intended meaning:

```sql
-- Want one row per region, so do not select individual order_id values.
SELECT region, COUNT(*) AS order_count, SUM(amount) AS total_amount
FROM sales_orders
GROUP BY region;
```

Or if **each row must represent a region–order**:

```sql
SELECT region, order_id, SUM(amount) AS total_amount
FROM sales_orders
GROUP BY region, order_id;
```

However, this second query effectively groups at the order grain because `order_id` is unique, so `SUM(amount)` for each group is just that single order's amount. That usually does not satisfy "total per region."

### 8.1. Functional Dependencies and DBMS Exceptions

Some DBMSs allow selecting a column not explicitly listed in `GROUP BY` when that column is **functionally dependent** on the grouping key. For example, PostgreSQL can recognize functional dependency when grouping by **the primary key of the base table**. Still, functional dependency detection varies across PostgreSQL, MySQL, subqueries, and other DBMSs.

When learning or writing portable SQL, the straightforward rule is to **group by all non-aggregated attributes you need to display**, unless you intentionally rely on a schema- and DBMS-backed exception. Do not rely on permissive MySQL modes that pick an arbitrary ungrouped value, as the output becomes non-deterministic.

### 8.2. `SELECT *` Is Generally Incompatible with Grouping

```sql
-- Invalid / semantically wrong for GROUP BY region:
SELECT *
FROM sales_orders
GROUP BY region;
```

`SELECT *` asks for every detail column, yet a grouped row has no single value for `order_id`, `customer_id`, `ordered_at`, and so on. Always explicitly list **the grouping keys and aggregated measures**.

### 8.3. Aliases in `GROUP BY`

PostgreSQL allows referencing a `SELECT` expression alias in `GROUP BY` in certain contexts:

```sql
SELECT
    DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
    COUNT(*) AS orders_count
FROM sales_orders
GROUP BY month_start;
```

However, alias support and how **name collisions with source columns** are resolved differ across engines. Repeating the expression or factoring it into a CTE is clearer for portable lessons. `GROUP BY 1` (grouping by the first column position in `SELECT`) is also supported by some engines, though it is error-prone when output columns are reordered.

## 9. `WHERE` and `HAVING`: Filter Rows or Filter Groups?

Suppose the requirement is: "Which regions have **at least 400,000 VND in `PAID` total**?"

```sql
SELECT
    region,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
HAVING SUM(amount) >= 400000
ORDER BY total_paid DESC;
```

Result:

| region | total_paid |
|---|---:|
| TP.HCM | 850000 |
| Hà Nội | 480000 |

`WHERE` removes non-`PAID` **orders** before summing. `HAVING` removes **regions** whose sum is below 400,000 after summing.

### 9.1. Do Not Put Aggregate Functions Directly in `WHERE`

```sql
-- Wrong:
SELECT region, SUM(amount)
FROM sales_orders
WHERE SUM(amount) >= 400000
GROUP BY region;
```

`WHERE` executes before groups exist, so it cannot filter using a group's `SUM(amount)` value at that stage.

### 9.2. Similar-Sounding Questions with Different Results

**Question A:** "Regions with `PAID` total of 400,000 or more."

```sql
WHERE status = 'PAID'
GROUP BY region
HAVING SUM(amount) >= 400000
```

**Question B:** "Regions with at least two paid **large orders of 200,000 or more**."

```sql
SELECT region, COUNT(*) AS large_paid_orders
FROM sales_orders
WHERE status = 'PAID'
  AND amount >= 200000
GROUP BY region
HAVING COUNT(*) >= 2;
```

In Question B, **each individual order** is checked against the 200,000 threshold *before counting the group*. That is not the same as "regions with 200,000 in total revenue."

**Question C:** "Regions with **more than three `PAID` orders**."

```sql
SELECT region, COUNT(*) AS paid_order_count
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
HAVING COUNT(*) > 3;
```

The result is Hà Nội and TP.HCM, each having 4 `PAID` orders. Checking whether a condition applies "per row" or "per group" ensures each predicate goes in the right clause.

## 10. `COUNT(*)`, `COUNT(column)`, and `COUNT(DISTINCT ...)`

### 10.1. Three Counts with Different Meanings

| Expression | What does it count? |
|---|---|
| `COUNT(*)` | Every row in the group, including rows with `NULL` columns |
| `COUNT(column)` | Rows where `column` is **not `NULL`** |
| `COUNT(DISTINCT column)` | Number of **distinct, non-`NULL` values** of the column in the group |

Example: "number of distinct customers who bought in each region":

```sql
SELECT
    region,
    COUNT(*) AS paid_order_count,
    COUNT(DISTINCT customer_id) AS distinct_buyers
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

Result:

| region | paid_order_count | distinct_buyers |
|---|---:|---:|
| Hà Nội | 4 | 2 |
| TP.HCM | 4 | 2 |
| Đà Nẵng | 2 | 1 |

Hà Nội has 4 **orders**, but only 2 **customers** (`customer_id` 1 and 2). TP.HCM has 4 orders, but only 2 customers (3 and 4). Đà Nẵng has two orders from the same customer 5.

If the question asks for "number of buyers," `COUNT(*)` after grouping by region **does not magically become a buyer count**. You must recognize that the source grain is orders and use `COUNT(DISTINCT customer_id)` to count unique customers.

### 10.2. `SUM(DISTINCT amount)` Is Not a Fix for Duplicated Orders

Suppose two distinct orders both have `amount = 200000`. `SUM(DISTINCT amount)` adds **the value 200000 only once** per group, even though two genuine orders share that amount.

```sql
SELECT
    SUM(amount) AS actual_total,
    SUM(DISTINCT amount) AS distinct_amount_values_total
FROM sales_orders
WHERE status = 'PAID'
  AND region = 'TP.HCM';
```

On the sample data:

- `SUM(amount) = 850000`: sums all four TP.HCM orders.
- `SUM(DISTINCT amount) = 650000`: sums only the **distinct monetary values** `150000 + 200000 + 300000`.

Thus, `DISTINCT` inside `SUM` does not mean "sum each order once"; it means "sum each **amount value** once."

## 11. `NULL` in Grouping Keys and in Aggregated Measures

### 11.1. Rows with a `NULL` Grouping Key Are Grouped Together

If `sales_orders` also contained orders where `region IS NULL`, `GROUP BY region` would collect all rows missing a region into **one group with key `NULL`**. Even though standard `NULL = NULL` comparisons yield `UNKNOWN`, SQL grouping semantics treat `NULL` values as belonging to the same group for aggregation.

```sql
SELECT
    region,
    COUNT(*) AS order_count
FROM sales_orders
GROUP BY region;
```

If there are multiple rows with `region = NULL`, they contribute to a single result row with `region = NULL`. This **does not mean** `NULL` is an actual geographic region.

### 11.2. Displaying a Label for the Missing Group

```sql
SELECT
    COALESCE(region, 'Unspecified') AS region_label,
    COUNT(*) AS order_count
FROM sales_orders
GROUP BY COALESCE(region, 'Unspecified')
ORDER BY region_label;
```

The `COALESCE` expression generates a display label for the missing group. However, if `'Unspecified'` can also be a **real value** stored in `region`, grouping by `COALESCE` merges the two cases together. When you need to preserve the distinction, group by the raw `region` column first and apply display labels afterward.

### 11.3. Aggregate Functions and `NULL`

For standard measures:

- `COUNT(*)` counts rows even if columns are `NULL`.
- `COUNT(amount)` counts only rows where `amount` is not `NULL`.
- `SUM(amount)`, `AVG(amount)`, `MIN(amount)`, and `MAX(amount)` ignore `NULL` values in the source column.
- If a group has no non-`NULL` `amount` values, `SUM(amount)` and `AVG(amount)` return `NULL`, while `COUNT(amount)` returns 0.

```sql
SELECT
    region,
    COUNT(*) AS all_rows,
    COUNT(amount) AS rows_with_amount,
    SUM(amount) AS total_known_amount
FROM sales_orders
GROUP BY region;
```

In our sample table, `amount` is `NOT NULL`, so `COUNT(*)` and `COUNT(amount)` are equal; the explanation above applies to real datasets where fields may be missing.

Do not blindly replace every `NULL` with 0 before computing `AVG`: if 0 means **zero revenue**, it belongs in the average; if `NULL` means **unknown**, substituting 0 corrupts the denominator.

## 12. `GROUP BY` with `JOIN`: Avoiding Row Multiplication When Summing

One of the most dangerous mistakes is **changing the data grain during a join** and still summing as if each row were one order.

Suppose we add an `order_items` table where each order has multiple item rows:

| order_id | item_id | quantity |
|---:|---:|---:|
| 1001 | 1 | 1 |
| 1001 | 2 | 2 |
| 1002 | 3 | 1 |

In `sales_orders`, order `1001` is **one row** with `amount = 120000`. After:

```sql
SELECT
    o.order_id,
    o.amount,
    i.item_id
FROM sales_orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id;
```

order `1001` spans **two rows** because it has two items. Then, the following query is **wrong if the goal is to sum each order's amount once**:

```sql
-- Wrong grain if the goal is summing order amounts:
SELECT
    o.region,
    SUM(o.amount) AS total_amount
FROM sales_orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.region;
```

`SUM(o.amount)` adds order `1001`'s `120000` **twice**. Using `SUM(DISTINCT o.amount)` does not fix the total either, because two legitimate orders with the same amount would be collapsed into one value.

### 12.1. Pick the Source at the Right Grain

If the monetary amount already lives on the **orders** table and no product-level filter is needed, aggregate `sales_orders` directly:

```sql
SELECT region, SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region;
```

### 12.2. When a `JOIN` Is Required, Aggregate at the Proper Grain First

If pricing data lives in the detail table, compute the total **once per order** before aggregating by region. Assume `order_items` has a `line_amount` column representing the value of **one line item**:

```sql
WITH per_order_amount AS (
    SELECT
        order_id,
        SUM(line_amount) AS order_amount
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.region,
    SUM(p.order_amount) AS total_paid
FROM sales_orders AS o
JOIN per_order_amount AS p
    ON p.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.region;
```

`per_order_amount` returns one row per `order_id`, so joining it with the orders table (one row per order) no longer multiplies amounts by item count. This example illustrates query design when `order_items` has `line_amount`; that table is not included in the sample setup script at the end of the lesson.

### 12.3. `LEFT JOIN` and `COUNT(*)`

Suppose we need "the number of paid orders for **each customer**, including those with no orders." Putting `customers` on the left side of a `LEFT JOIN` keeps a row for every unmatched customer with `NULL`s on the order side.

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.amount), 0) AS total_paid
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Key takeaways:

1. `COUNT(o.order_id)` counts only actual matching orders; a customer with no `PAID` orders gets 0.
2. `COUNT(*)` in a `LEFT JOIN` would return 1 for an unmatched customer because the customer row is preserved.
3. Placing `o.status = 'PAID'` in `ON` preserves customers without paid orders; moving it to `WHERE` would filter out unmatched rows.
4. `COALESCE(SUM(o.amount), 0)` displays 0 when there are no matching orders, per this example's business rule.

In this scenario, `customers` is assumed to have primary key `customer_id` and column `full_name`, though you do not need to create it to run the `GROUP BY` examples on `sales_orders`.

## 13. Missing Groups, Empty Sets, and Whole-Table Totals

`GROUP BY` builds groups from **keys that appear** in the input. If no rows survive `WHERE`:

```sql
SELECT region, COUNT(*) AS n
FROM sales_orders
WHERE status = 'UNKNOWN_STATUS'
GROUP BY region;
```

the query returns **0 rows**, because there are no regions to group.

However, aggregation **without `GROUP BY`** returns a single row representing **the entire input**, even when the input is empty:

```sql
SELECT
    COUNT(*) AS n,
    SUM(amount) AS total_amount
FROM sales_orders
WHERE status = 'UNKNOWN_STATUS';
```

In PostgreSQL, this returns **one row**: `n = 0`, `total_amount = NULL`. `COUNT(*)` on an empty set is 0, while `SUM` with no values to add returns `NULL`.

When a report requires 0:

```sql
SELECT
    COUNT(*) AS n,
    COALESCE(SUM(amount), 0) AS total_amount
FROM sales_orders
WHERE status = 'UNKNOWN_STATUS';
```

Use 0 only when reporting conventions treat "no transactions" as zero amount; for missing or unknown data, `NULL` carries a distinct meaning.

### 13.1. Showing Groups Without Transactions Requires an Independent Group Source

If the store wants a report listing **every registered region**, including regions with no orders yet, grouping directly on the orders table cannot produce regions that never appear.

Instead, start from a regions dimension table (`regions`) and `LEFT JOIN`, or define a fixed set of region values:

```sql
WITH regions(region) AS (
    VALUES ('Hà Nội'), ('TP.HCM'), ('Đà Nẵng'), ('Cần Thơ')
)
SELECT
    r.region,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.amount), 0) AS total_paid
FROM regions AS r
LEFT JOIN sales_orders AS o
    ON o.region = r.region
   AND o.status = 'PAID'
GROUP BY r.region
ORDER BY r.region;
```

The result includes `Cần Thơ` with 0 orders and 0 total. The `VALUES` CTE is illustrative; in a real system, the region catalog should be maintained as authoritative reference data.

## 14. `GROUP BY` vs. `DISTINCT` and Window Functions

### 14.1. Only Need a List of Unique Values?

If you just want to know which regions exist:

```sql
SELECT DISTINCT region
FROM sales_orders
ORDER BY region;
```

This is a **deduplication** query requiring no aggregation. You could also write:

```sql
SELECT region
FROM sales_orders
GROUP BY region
ORDER BY region;
```

Both queries return the same list of regions. Yet `DISTINCT` communicates "unique values" more clearly, whereas `GROUP BY` is suited when you need **per-group calculations**.

### 14.2. `GROUP BY` Reduces Row Count; Window Functions Preserve Grain

Suppose you want to show **each order** alongside the total `PAID` amount of **that order's region**. Using `GROUP BY region` collapses the individual order rows. Instead, use a window function:

```sql
SELECT
    order_id,
    region,
    amount,
    SUM(amount) OVER (PARTITION BY region) AS region_total
FROM sales_orders
WHERE status = 'PAID'
ORDER BY region, order_id;
```

This query still returns **one row per `PAID` order**, while repeating the region's total next to each order. `PARTITION BY region` groups rows for the **window calculation** without collapsing the output to one row per region.

Distinction:

| Query | Output grain |
|---|---|
| `GROUP BY region` + `SUM(amount)` | One row per region |
| `SUM(amount) OVER (PARTITION BY region)` | One row per input order |

Choose `GROUP BY` or a window function based on **the desired output grain**, not merely because both can compute a regional total.

## 15. Grouping by Time and Time Zones

With real-world `TIMESTAMPTZ` data (PostgreSQL), a timestamp near midnight UTC may fall into **a different month** in Vietnam. If the requirement is "monthly revenue in Vietnam," the monthly grouping key must be computed **after converting to the business time zone**.

Suppose a `payments` table has columns `paid_at TIMESTAMPTZ`, `amount`, and `status`:

```sql
SELECT
    DATE_TRUNC(
        'month',
        paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS vietnam_month_start,
    COUNT(*) AS paid_count,
    SUM(amount) AS paid_total
FROM payments
WHERE status = 'PAID'
GROUP BY DATE_TRUNC(
    'month',
    paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
)::date
ORDER BY vietnam_month_start;
```

`paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh'` produces a local Vietnam `TIMESTAMP` from an instant in time; `DATE_TRUNC('month', ...)` truncates it to the start of the month in the Vietnam calendar. Thus, monthly grouping does not depend on the SQL session's `TimeZone` setting.

If the column is a `DATE` already storing the intended business date, you can group by day/month without this time-zone conversion step.

### 15.1. Calendar Days and Calendar Months Are Not Fixed Second Intervals

Do not divide a Unix timestamp by an "average month" number of seconds and call it a month, because months have 28–31 days. When the business requires grouping by **calendar month**, use year/month extraction or `DATE_TRUNC` on timestamps in the proper time zone.

### 15.2. Timestamps and Grouping Keys

Choosing a time-based grouping key requires specifying:

- **Which date?** UTC or a specific zone like `Asia/Ho_Chi_Minh`?
- **Which granularity?** Day, week, month, quarter, year, or 15-minute bucket?
- **When does a week start?** ISO standard or company policy?
- **Is data late-arriving?** Should an order placed yesterday and recorded today be grouped by event date or ingestion date?

These choices directly affect numbers even when the aggregation syntax is completely valid.

## 16. Performance: Indexes, Expressions, and Group Cardinality

`GROUP BY` can use several execution strategies, such as **hash aggregation** or **sort/group aggregation**. The DBMS chooses based on statistics, data volume, memory, indexes, and query predicates.

### 16.1. Filter Early with Clear Semantics

If a report only covers June `PAID` orders:

```sql
SELECT
    region,
    SUM(amount) AS paid_total
FROM sales_orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-06-01'
  AND ordered_at <  DATE '2026-07-01'
GROUP BY region;
```

`WHERE` eliminates other statuses and other months **before grouping**, typically reducing the number of rows to aggregate. The half-open date range `[2026-06-01, 2026-07-01)` also expresses June cleanly and translates safely to timestamp columns with time components.

### 16.2. Grouping by Expressions Has Its Own Cost

```sql
GROUP BY DATE_TRUNC('month', ordered_at::timestamp)::date
```

The DBMS must evaluate the month expression to build grouping keys. For large tables and frequently repeated reports, you might consider a generated column (if supported by the DBMS and valid for the expression), an expression index, or a summary table updated by clear rules.

Do not preemptively create lots of summary columns or indexes just because you have a `GROUP BY`. First verify **the right grain**, run `EXPLAIN`/`EXPLAIN ANALYZE`, and inspect real data behavior.

### 16.3. Number of Groups Drives Output Size

Grouping millions of orders by `region` may yield only a handful of groups. Grouping by a nearly unique key like `order_id` yields nearly as many groups as source rows. Adding high-cardinality columns not only changes the report, it also changes memory and resource requirements during aggregation.

### 16.4. Use the Right Data Types from the Start

If monetary amounts are stored as `TEXT`, every report must cast before `SUM`, risking invalid-data errors and conversion overhead. If dates are stored as inconsistent strings, monthly grouping becomes error-prone. Design `amount` with an appropriate `NUMERIC` type and `ordered_at` with a semantically accurate temporal type from the start.

## 17. Common Mistakes When Using `GROUP BY`

| Symptom | Cause | How to fix |
|---|---|---|
| `GROUP BY region` while selecting `order_id` | One region has many order IDs; column is neither grouped nor aggregated | Remove detail column or change output grain |
| Wanting regional totals but also grouping by `customer_id` | Splits each region into per-customer groups | Group by the exact business key |
| Interpreting `GROUP BY region, channel` as two separate reports | Confusing tuple grouping with independent groupings | Each row is a **region–channel pair** |
| Counting cancelled orders in paid revenue | Forgot `WHERE status = 'PAID'` | Filter rows before aggregation |
| Writing `WHERE SUM(amount) > ...` | `WHERE` cannot filter groups | Use `HAVING SUM(amount) > ...` |
| Grouping by `MONTH(date)` without year | Mixes same-numbered months across years | Group by both year and month, or month-start date |
| Expecting regions with zero orders to appear | `GROUP BY` creates groups only from existing input rows | Start from a region dimension table and `LEFT JOIN` |
| `SUM(amount)` spikes unexpectedly after `JOIN` | One-to-many join duplicates order amounts | Aggregate at the proper grain before joining |
| Using `SUM(DISTINCT amount)` to fix duplicated rows | Two valid orders can have the same amount | Fix the JOIN relationship and grain |
| `COUNT(*)` on `LEFT JOIN` gives 1 when no orders exist | Left-side row is preserved | Use `COUNT(right_table.primary_key)` |
| Interpreting `COUNT(*)` as unique buyer count | Source table grain is orders, not customers | Use `COUNT(DISTINCT customer_id)` |
| Treating a `NULL` group as a real category value | `NULL`s are grouped together | Distinguish missing groups from real catalog values |
| Assuming results are sorted without `ORDER BY` | Query output order is not guaranteed | Add `ORDER BY` on the final output |
| Grouping `TIMESTAMPTZ` by day yields shifts across machines | Different session time zones | Pin the business time zone in the grouping expression |
| Wanting all detail rows plus group totals | `GROUP BY` collapses source rows | Consider window functions with `OVER (PARTITION BY ...)` |

## 18. Script to Create Sample Data in PostgreSQL

To run the earlier queries, you can create a **temporary table** `sales_orders` in an isolated PostgreSQL session. Temporary tables vanish automatically when the connection closes. If your database already has a real table with the same name, a temp table of that name can take precedence in unqualified queries; run in a practice environment or rename it to `group_by_lab_orders`.

```sql
CREATE TEMP TABLE sales_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    region VARCHAR(100) NOT NULL,
    sales_channel VARCHAR(20) NOT NULL,
    ordered_at DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO sales_orders (
    order_id, customer_id, region, sales_channel,
    ordered_at, status, amount
) VALUES
    (1001, 1, 'Hà Nội',  'Online', DATE '2026-06-01', 'PAID',      120000),
    (1002, 2, 'Hà Nội',  'Store',  DATE '2026-06-01', 'PAID',       80000),
    (1003, 3, 'TP.HCM',  'Online', DATE '2026-06-02', 'PAID',      200000),
    (1004, 1, 'Hà Nội',  'Online', DATE '2026-06-02', 'CANCELLED',  50000),
    (1005, 4, 'TP.HCM',  'Store',  DATE '2026-06-03', 'PAID',      150000),
    (1006, 5, 'Đà Nẵng','Online', DATE '2026-06-04', 'PAID',       90000),
    (1007, 1, 'Hà Nội',  'Online', DATE '2026-07-01', 'PAID',      220000),
    (1008, 3, 'TP.HCM',  'Online', DATE '2026-07-02', 'PENDING',    70000),
    (1009, 5, 'Đà Nẵng','Store',  DATE '2026-07-03', 'PAID',      110000),
    (1010, 3, 'TP.HCM',  'Online', DATE '2026-07-04', 'PAID',      300000),
    (1011, 2, 'Hà Nội',  'Store',  DATE '2026-07-04', 'PAID',       60000),
    (1012, 3, 'TP.HCM',  'Online', DATE '2026-07-05', 'PAID',      200000);
```

### 18.1. Running Exploratory Queries

```sql
-- Total source rows and PAID order count.
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders
FROM sales_orders;

-- Single grouping column.
SELECT region, COUNT(*) AS paid_count, SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY total_paid DESC, region;

-- Two grouping columns.
SELECT region, sales_channel, SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, sales_channel
ORDER BY region, sales_channel;

-- Grouping by month expression.
SELECT
    DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
    SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY DATE_TRUNC('month', ordered_at::timestamp)::date
ORDER BY month_start;
```

`FILTER (WHERE ...)` inside aggregate functions is PostgreSQL-supported syntax. The first query simply verifies counts in the sample dataset; on engines without `FILTER`, you can use `SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END)` or a separate count query.

## 19. Self-Practice Exercises

Use the `sales_orders` table from Section 18. Before each exercise, write out the sentence: **"Each result row represents ..."** and predict the number of groups.

### Exercise 1 — Single Grouping Column

Count **orders per status** (`PAID`, `PENDING`, `CANCELLED`) without filtering statuses beforehand. Sort by order count descending, then status ascending.

### Exercise 2 — Two Grouping Columns

Count **`PAID` orders by region and channel**. For each pair, output `region`, `sales_channel`, and `paid_order_count`.

### Exercise 3 — Grouping by Month

Sum `amount` of `PAID` orders by month, grouping by an expression returning **the first day of the month** from `ordered_at`. Predict the June and July totals.

### Exercise 4 — Grouping by Month and Region

Calculate `PAID` revenue for each **region in each month**. State what Hà Nội's June and July totals are.

### Exercise 5 — `HAVING`

Find regions with **at least 4 `PAID` orders**; output the region name, order count, and total value. Explain why `COUNT(*) >= 4` belongs in `HAVING`, not `WHERE`.

### Exercise 6 — Counting Unique Customers

Count distinct `customer_id` values among `PAID` orders in each region. Compare the result with `COUNT(*)`.

### Exercise 7 — Bucketing by Order Value

Count `PAID` orders across three amount bands: `[0,100000)`, `[100000,200000)`, and `[200000,+∞)`. You may use a CTE to avoid repeating the `CASE` expression.

### Exercise 8 — Spotting Wrong Grain

A query needs "one row per region" but is written as:

```sql
SELECT region, ordered_at, SUM(amount)
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, ordered_at;
```

Does this query meet the requirement? Why or why not? Fix it to return one row per region.

### Exercise 9 — Aggregation When No Rows Match

Compare the results of:

```sql
SELECT region, SUM(amount)
FROM sales_orders
WHERE status = 'NOT_A_REAL_STATUS'
GROUP BY region;
```

against:

```sql
SELECT COUNT(*), SUM(amount)
FROM sales_orders
WHERE status = 'NOT_A_REAL_STATUS';
```

Which query outputs 0 rows, and which outputs 1 row? Why?

### Exercise 10 — Region Without Orders

Suppose we want a report covering four regions: Hà Nội, TP.HCM, Đà Nẵng, and Cần Thơ, even though the sample data has no orders in Cần Thơ. Propose a query so that Cần Thơ still appears with a `PAID` order count of 0.

<details>
<summary>Solution Hints</summary>

**Exercise 1:** `PAID = 10`, `CANCELLED = 1`, `PENDING = 1`.

```sql
SELECT status, COUNT(*) AS order_count
FROM sales_orders
GROUP BY status
ORDER BY order_count DESC, status ASC;
```

**Exercise 2:** There are six groups. Hà Nội Online 2, Hà Nội Store 2, TP.HCM Online 3, TP.HCM Store 1, Đà Nẵng Online 1, Đà Nẵng Store 1.

```sql
SELECT region, sales_channel, COUNT(*) AS paid_order_count
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, sales_channel
ORDER BY region, sales_channel;
```

**Exercise 3:** June has `640000`, July has `890000`.

```sql
SELECT DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
       SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY DATE_TRUNC('month', ordered_at::timestamp)::date
ORDER BY month_start;
```

**Exercise 4:** Hà Nội in June is `200000`, and in July is `280000`.

```sql
SELECT region,
       DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
       SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region, DATE_TRUNC('month', ordered_at::timestamp)::date
ORDER BY region, month_start;
```

**Exercise 5:** Hà Nội and TP.HCM, each with 4 orders; totals `480000` and `850000`, respectively.

```sql
SELECT region, COUNT(*) AS paid_order_count, SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
HAVING COUNT(*) >= 4
ORDER BY region;
```

**Exercise 6:** Hà Nội has 2 customers, TP.HCM has 2, Đà Nẵng has 1; corresponding order counts are 4, 4, 2.

```sql
SELECT region, COUNT(*) AS paid_order_count,
       COUNT(DISTINCT customer_id) AS distinct_buyers
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region
ORDER BY region;
```

**Exercise 7:** Order counts across the three bands are `3`, `3`, and `4`, respectively.

```sql
WITH classified AS (
    SELECT CASE
        WHEN amount < 100000 THEN 'under_100k'
        WHEN amount < 200000 THEN '100k_to_under_200k'
        ELSE '200k_or_more'
    END AS amount_band
    FROM sales_orders
    WHERE status = 'PAID'
)
SELECT amount_band, COUNT(*) AS paid_order_count
FROM classified
GROUP BY amount_band
ORDER BY amount_band;
```

**Exercise 8:** Incorrect, because each `(region, ordered_at)` pair creates its own group. For one row per region:

```sql
SELECT region, SUM(amount) AS total_paid
FROM sales_orders
WHERE status = 'PAID'
GROUP BY region;
```

**Exercise 9:** The query with `GROUP BY region` returns **0 rows** because no region keys exist after filtering. The aggregate query without `GROUP BY` returns **1 row** with `COUNT(*) = 0` and `SUM(amount) = NULL`.

**Exercise 10:** Use a catalog table or CTE of regions on the left side of a `LEFT JOIN`:

```sql
WITH regions(region) AS (
    VALUES ('Hà Nội'), ('TP.HCM'), ('Đà Nẵng'), ('Cần Thơ')
)
SELECT r.region,
       COUNT(o.order_id) AS paid_order_count
FROM regions AS r
LEFT JOIN sales_orders AS o
    ON o.region = r.region
   AND o.status = 'PAID'
GROUP BY r.region
ORDER BY r.region;
```

</details>

## 20. Principles to Carry into Subsequent Aggregation Queries

A sound `GROUP BY` query starts with the question **"what key defines each result row's group?"**. If grouping by one column, each value of that column is a group. If grouping by multiple columns, each **combination of values** is a group. If grouping by an expression, rows yielding **the same expression value** go into the same group.

Remember these foundational patterns:

```sql
-- One row per region.
SELECT region, SUM(amount)
FROM sales_orders
GROUP BY region;

-- One row per region and channel pair.
SELECT region, sales_channel, SUM(amount)
FROM sales_orders
GROUP BY region, sales_channel;

-- One row per month in PostgreSQL.
SELECT DATE_TRUNC('month', ordered_at::timestamp)::date AS month_start,
       SUM(amount)
FROM sales_orders
GROUP BY DATE_TRUNC('month', ordered_at::timestamp)::date;
```

Before trusting the results, verify **the source grain after `JOIN`**, row filters in `WHERE`, group filters in `HAVING`, `NULL` behavior, and calendar/time-zone handling when grouping by dates. Finally, add `ORDER BY` whenever the report requires a specific sort order.

`GROUP BY` is not just boilerplate paired with `SUM` or `COUNT`: it is how you **define each unit of analysis in your data**. When you choose the right grouping keys and the right measures, an aggregation query becomes a clear, verifiable description that scales cleanly to more complex reporting.
