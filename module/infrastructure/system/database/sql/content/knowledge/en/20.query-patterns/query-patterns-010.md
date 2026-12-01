# Pivoting Rows to Columns with Conditional Aggregation

In **Database SQL**, transactional data is typically stored with **one row per event**: an order, a sale, a receipt, or a status log entry. Reports, however, often require **one row per entity and one column per metric category**—for example, one row per region with three revenue columns: `ONLINE`, `STORE`, and `PARTNER`.

The technique that transforms **values across multiple rows into report columns** is called **pivoting**. One widely used, readable, and broadly portable approach is **conditional aggregation**: combining `GROUP BY` with `SUM(CASE WHEN ...)`, `COUNT(CASE WHEN ...)`, `AVG(CASE WHEN ...)`, or other aggregate functions.

This lesson belongs to the **Query Patterns** category: it not only shows working SQL queries, but also explains how to choose the right grouping grain, handle missing values, avoid inflating numbers during `JOIN`s, distinguish pre- vs. post-aggregation filtering, and know when to use DBMS-specific `PIVOT` syntax.

## 1. From Long Format to Wide Format

Suppose raw sales data looks like:

| region | channel | amount |
| --- | --- | ---: |
| North | ONLINE | 100 |
| North | STORE | 200 |
| North | ONLINE | 150 |
| South | ONLINE | 80 |
| South | STORE | 120 |
| South | STORE | 60 |
| Central | ONLINE | 90 |

This is **long format**: the sales channel sits inside a single `channel` column, with one transaction per row.

The report needs:

| region | online_amount | store_amount | total_amount |
| --- | ---: | ---: | ---: |
| North | 250 | 200 | 450 |
| South | 80 | 180 | 260 |
| Central | 90 | 0 | 90 |

This is **wide format**: the values `ONLINE` and `STORE` become column names. We want SQL to:

1. Group transactions of the same region into one **group**.
2. Within each group, sum only `ONLINE` channel amounts into `online_amount`.
3. Sum only `STORE` channel amounts into `store_amount`.
4. Sum all transactions in the group into `total_amount`.

Concept:

```text
Long data                        Conditional aggregation
region  channel   amount          GROUP BY region
North   ONLINE       100                  |
North   STORE        200                  v
North   ONLINE       150       North | ONLINE = 100+150
South   ONLINE        80             | STORE  = 200
South   STORE        120
South   STORE         60       South | ONLINE = 80
                                     | STORE  = 120+60
```

**Pivoting with conditional aggregation does not dynamically invent new columns.** Target column names generally must be **listed explicitly in SQL**. This is a *static pivot*, well suited when the set of reporting channels, statuses, or months is known upfront.

## 2. Core Formula: SUM Combined with CASE WHEN

Foundational pattern:

```sql
SELECT
    group_key,
    SUM(CASE WHEN category = 'A' THEN amount ELSE 0 END) AS amount_a,
    SUM(CASE WHEN category = 'B' THEN amount ELSE 0 END) AS amount_b,
    SUM(amount) AS total_amount
FROM source_table
GROUP BY group_key;
```

How to read it:

- `GROUP BY group_key` produces one output row per distinct group value.
- `CASE WHEN category = 'A' THEN amount ELSE 0 END` produces a per-row value on **each source row**: actual amount for A, `0` otherwise.
- `SUM(...)` sums those values **within the current group**.
- A parallel expression handles B.
- `AS amount_a` and `AS amount_b` name the report columns; aliases do not mean the database alters physical table columns.

General SQL example:

```sql
SELECT
    region,
    SUM(CASE WHEN channel = 'ONLINE'
             THEN amount ELSE 0 END) AS online_amount,
    SUM(CASE WHEN channel = 'STORE'
             THEN amount ELSE 0 END) AS store_amount,
    SUM(amount) AS total_amount
FROM sales
GROUP BY region
ORDER BY region;
```

If a region has multiple `ONLINE` transactions, all of them are summed into the same `online_amount` cell.

### Why Is GROUP BY Required?

Without `GROUP BY`:

```sql
SELECT
    SUM(CASE WHEN channel = 'ONLINE'
             THEN amount ELSE 0 END) AS online_amount,
    SUM(CASE WHEN channel = 'STORE'
             THEN amount ELSE 0 END) AS store_amount
FROM sales;
```

the result is **one grand-total row for the entire table** after filters, not one row per region.

Adding `GROUP BY region` changes the **output row grain** to **one region**. Grouping by `region, sold_on` changes the grain to **one region on one day**. Choosing the wrong `GROUP BY` columns alters the pivot output even when every `SUM(CASE...)` expression is written accurately.

## 3. CASE Produces Per-Row Values; SUM Performs Aggregation

Consider only the rows for the North region:

| channel | amount | `CASE ... ONLINE ... ELSE 0` | `CASE ... STORE ... ELSE 0` |
| --- | ---: | ---: | ---: |
| ONLINE | 100 | 100 | 0 |
| STORE | 200 | 0 | 200 |
| ONLINE | 150 | 150 | 0 |

After evaluating `CASE` on each row:

```text
online_amount = SUM(100, 0, 150) = 250
store_amount  = SUM(0, 200, 0)   = 200
total_amount  = SUM(100,200,150) = 450
```

`CASE` does not sum data on its own. `CASE` merely **selects an expression per row**, while `SUM` combines the values across the group.

Nor does `SUM` magically know `'ONLINE'` should become a column name: the SQL author specifies the alias `AS online_amount` and the condition `channel = 'ONLINE'`.

### Order of Conditional Branches

When conditions belong to mutually exclusive categories, each output column typically uses its own separate `CASE`. Do not write:

```sql
-- Fails to produce three separate columns:
SUM(CASE
      WHEN channel = 'ONLINE' THEN amount
      WHEN channel = 'STORE' THEN amount
      ELSE 0
    END)
```

That sums both `ONLINE` and `STORE` amounts **into a single number**, rather than creating two columns. To get two columns, you need **two separate aggregate expressions**.

## 4. How ELSE 0, Omitting ELSE, and COALESCE Differ

This detail determines what “no data” means.

### Option A: SUM(CASE ... THEN amount ELSE 0 END)

```sql
SUM(CASE WHEN channel = 'ONLINE'
         THEN amount ELSE 0 END) AS online_amount
```

Within a group **having at least one row**, non-matching rows evaluate to `0`. If there are no `ONLINE` rows yet rows from other channels exist, the sum is **0**.

### Option B: SUM(CASE ... THEN amount END)

```sql
SUM(CASE WHEN channel = 'ONLINE'
         THEN amount END) AS online_amount
```

Without `ELSE`, `CASE` implicitly returns `NULL` on non-matching rows. `SUM` ignores `NULL`s, and if no non-NULL numeric values exist to sum, `SUM` normally returns **`NULL`**, not `0`.

### Option C: COALESCE Wrapping SUM

```sql
COALESCE(
    SUM(CASE WHEN channel = 'ONLINE' THEN amount END),
    0
) AS online_amount
```

This explicitly converts a `NULL` aggregate result to `0` for presentation.

| Situation | `SUM(CASE ... ELSE 0 END)` | `SUM(CASE ... END)` | `COALESCE(SUM(CASE ... END),0)` |
| --- | --- | --- | --- |
| Group has an `ONLINE` row of 100 | 100 | 100 | 100 |
| Group has rows, none `ONLINE` | 0 | `NULL` | 0 |
| No input group exists for `GROUP BY` | No output row | No output row | No output row |
| Has `ONLINE` row with `amount NULL`, no other numeric amounts | Can be `NULL` if all `CASE` values are `NULL` | `NULL` | 0 |

**One caveat:** when `amount` allows `NULL`, `ELSE 0` does not replace `NULL` inside the `THEN amount` branch. If missing amounts must count as `0`, state that policy explicitly and use `COALESCE(amount,0)`—noting that doing so **loses the distinction between unrecorded and true zero**.

**Having no rows in a group** differs from **a group having rows yet zero values for one channel**. If a region has zero transactions altogether, `GROUP BY region` on the transactions table emits no row for that region. To still show that region, join from a **regions dimension table** (Section 9).

## 5. Conditional COUNT: Counting Rows of Each Type

Pivoting is not limited to revenue. You can also count transactions by channel:

```sql
SELECT
    region,
    COUNT(CASE WHEN channel = 'ONLINE' THEN 1 END) AS online_count,
    COUNT(CASE WHEN channel = 'STORE' THEN 1 END) AS store_count,
    COUNT(CASE WHEN channel = 'PARTNER' THEN 1 END) AS partner_count
FROM sales
GROUP BY region;
```

`COUNT(expression)` counts **non-`NULL` values**. Thus `CASE WHEN ... THEN 1 END` yields `1` on matches and `NULL` otherwise; `COUNT` returns the exact number of matching rows.

A common equivalent:

```sql
SELECT
    region,
    SUM(CASE WHEN channel = 'ONLINE' THEN 1 ELSE 0 END)
        AS online_count
FROM sales
GROUP BY region;
```

One nuance to remember: `COUNT(CASE...)` returns **`0`** when no non-NULL values match, whereas `SUM(CASE...)` over an empty input set can return `NULL`; for non-empty groups, both agree when written properly.

### The COUNT(CASE ... ELSE 0 END) Mistake

```sql
-- WRONG if the goal is counting only ONLINE:
COUNT(CASE WHEN channel = 'ONLINE' THEN 1 ELSE 0 END)
```

This counts **every row** because both `1` and `0` are non-NULL. If you want `ELSE 0`, use `SUM`, not `COUNT`.

### Counting Non-NULL Values vs. Counting Events

```sql
COUNT(CASE WHEN channel = 'ONLINE' THEN customer_id END)
```

counts only `ONLINE` rows where `customer_id IS NOT NULL`. By contrast:

```sql
COUNT(CASE WHEN channel = 'ONLINE' THEN 1 END)
```

counts all `ONLINE` transactions, even when `customer_id IS NULL`.

For **distinct customers per channel**:

```sql
COUNT(DISTINCT CASE
    WHEN channel = 'ONLINE' THEN customer_id
END) AS online_unique_customers
```

`DISTINCT` deduplicates IDs **within the `ONLINE` subset** and skips `NULL`. Summing unique customers across channels **does not necessarily equal** total unique customers across the region, since one person can buy across multiple channels.

## 6. AVG, MIN, and MAX in Pivot Tables

Depending on the metric, you don't always use `SUM`.

### Average Transaction Value by Channel

```sql
SELECT
    region,
    AVG(CASE WHEN channel = 'ONLINE' THEN amount END)
        AS avg_online_amount,
    AVG(CASE WHEN channel = 'STORE' THEN amount END)
        AS avg_store_amount
FROM sales
GROUP BY region;
```

**Omitting `ELSE 0`** is crucial: `AVG` averages only amounts from the selected channel. Non-matching rows yield `NULL` from `CASE` and are excluded from the denominator.

If you write:

```sql
-- Usually WRONG for "average of ONLINE transactions".
AVG(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
```

the denominator includes **every row in the region**, artificially dragging down the `ONLINE` average.

For example, North has five paid transactions, two of which are `ONLINE` for 100 and 150. The true `ONLINE` average is:

\[
(100 + 150) / 2 = 125
\]

Using `AVG(CASE ... ELSE 0 END)` divides 250 across all 5 transactions, giving **50**—answering the wrong question.

If a channel has zero transactions, `AVG(CASE ... END)` returns `NULL`; that accurately represents “no sample to average”, rather than `0`.

### Maximum / Minimum Value by Category

```sql
SELECT
    region,
    MAX(CASE WHEN channel = 'ONLINE' THEN amount END)
        AS largest_online_sale,
    MIN(CASE WHEN channel = 'STORE' THEN amount END)
        AS smallest_store_sale
FROM sales
GROUP BY region;
```

`MAX` finds the largest amount among `ONLINE` sales; `MIN` finds the smallest among `STORE` sales. Without matching rows, both return `NULL`.

### MAX(CASE ...) to Pivot Text Values into Cells

When data guarantees **at most one row per type within each group**, you can write:

```sql
SELECT
    customer_id,
    MAX(CASE WHEN contact_type = 'EMAIL' THEN contact_value END)
        AS email,
    MAX(CASE WHEN contact_type = 'PHONE' THEN contact_value END)
        AS phone
FROM customer_contacts
GROUP BY customer_id;
```

This is illustrative only; `customer_contacts` has not been created. If a customer has **multiple emails**, `MAX` picks the lexicographically greatest string, **not automatically the primary or latest email**. When you need the “latest value”, order by date/ID, deduplicate, and select a single row before pivoting.

## 7. Preparing a PostgreSQL Dataset Covering Edge Cases

This hands-on section uses **PostgreSQL** in a practice database. Both tables use the `sql256_` prefix to avoid colliding with production tables. There are four regions, three sales channels, and three order statuses; one region has zero **`PAID`** transactions.

### 7.1. Creating the Dimension and Fact Tables

```sql
CREATE TABLE sql256_regions (
    region_code VARCHAR(2) PRIMARY KEY,
    region_name VARCHAR(30) NOT NULL
);

CREATE TABLE sql256_sales (
    sale_id INTEGER PRIMARY KEY,
    region_code VARCHAR(2) NOT NULL
        REFERENCES sql256_regions(region_code),
    channel VARCHAR(12) NOT NULL,
    sold_on DATE NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    status VARCHAR(12) NOT NULL,
    customer_id INTEGER
);
```

`amount` is declared `NOT NULL` in the practice table to keep totals unambiguous. In real systems where amounts can be `NULL`, review the rules in Section 4.

### 7.2. Inserting Data

```sql
INSERT INTO sql256_regions (region_code, region_name)
VALUES
    ('B', 'North'),
    ('N', 'South'),
    ('T', 'Central'),
    ('W', 'West');

INSERT INTO sql256_sales
    (sale_id,region_code,channel,sold_on,amount,status,customer_id)
VALUES
    ( 1,'B','ONLINE', DATE '2026-01-03',100.00,'PAID',1),
    ( 2,'B','STORE', DATE '2026-01-06',200.00,'PAID',2),
    ( 3,'B','ONLINE', DATE '2026-02-02',150.00,'PAID',1),
    ( 4,'B','PARTNER',DATE '2026-02-15', 50.00,'PAID',3),
    ( 5,'B','ONLINE', DATE '2026-02-20', 25.00,'CANCELLED',4),
    ( 6,'N','ONLINE', DATE '2026-01-07', 80.00,'PAID',5),
    ( 7,'N','STORE', DATE '2026-01-15',120.00,'PAID',5),
    ( 8,'N','STORE', DATE '2026-03-05', 60.00,'PAID',6),
    ( 9,'N','PARTNER',DATE '2026-03-12', 40.00,'PENDING',NULL),
    (10,'T','ONLINE', DATE '2026-01-20', 90.00,'PAID',7),
    (11,'T','ONLINE', DATE '2026-03-11', 30.00,'PAID',NULL),
    (12,'B','STORE', DATE '2026-03-19', 70.00,'PAID',2),
    (13,'W','STORE', DATE '2026-03-22',999.00,'CANCELLED',8);
```

Verify:

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_rows,
    SUM(amount) FILTER (WHERE status = 'PAID') AS paid_amount
FROM sql256_sales;
```

The results are **13**, **10**, and **950.00**. `FILTER` is PostgreSQL-supported syntax; a later section shows more portable `CASE` equivalents.

## 8. Pivoting Paid Amounts by Region and Channel

Here is the core query of the lesson:

```sql
SELECT
    s.region_code,
    SUM(CASE WHEN s.channel = 'ONLINE' THEN s.amount ELSE 0 END)
        AS online_amount,
    SUM(CASE WHEN s.channel = 'STORE' THEN s.amount ELSE 0 END)
        AS store_amount,
    SUM(CASE WHEN s.channel = 'PARTNER' THEN s.amount ELSE 0 END)
        AS partner_amount,
    SUM(s.amount) AS total_amount,
    COUNT(*) AS paid_sale_count
FROM sql256_sales AS s
WHERE s.status = 'PAID'
GROUP BY s.region_code
ORDER BY s.region_code;
```

Result:

| region_code | online_amount | store_amount | partner_amount | total_amount | paid_sale_count |
| --- | ---: | ---: | ---: | ---: | ---: |
| B | 250.00 | 270.00 | 50.00 | 570.00 | 5 |
| N | 80.00 | 180.00 | 0.00 | 260.00 | 3 |
| T | 120.00 | 0.00 | 0.00 | 120.00 | 2 |

In North (`B`):

- ONLINE: `100 + 150 = 250`.
- STORE: `200 + 70 = 270`.
- PARTNER: `50`.
- Paid total: `250 + 270 + 50 = 570`.

In South (`N`), the `PENDING` `PARTNER` order is excluded by `WHERE status = 'PAID'`. In West (`W`), the `STORE` transaction is `CANCELLED`, so **no West group appears** in output from the filtered sales table.

**Do not confuse an absent West row with West revenue being `NULL` or 0.** In this `GROUP BY`, West **does not exist in the output**, because zero rows passed `WHERE` to form a group. Section 9 handles displaying regions with no qualifying revenue.

### Checking Total Consistency

If the valid channel set consists strictly of these three channels, every `PAID` row belongs to exactly one channel, so the three channel columns sum to `total_amount`.

However, if `channel = 'MOBILE'` appears in the future, `total_amount` will include `MOBILE`, while the three pivot columns still sum only `ONLINE`/`STORE`/`PARTNER`. Then the sum of the three columns will be **less than the true total**. Update the report's channel list, add an `other_amount` column, or raise an uncategorized-channel alert; never silently assume all values are covered.

## 9. Preserving Groups Without Transactions via LEFT JOIN

An executive report may require showing **all regions**, even those with zero `PAID` transactions. Start from `sql256_regions` (the dimension table) and `LEFT JOIN` matching sales.

### Right Way: Filter PAID in ON

```sql
SELECT
    r.region_code,
    r.region_name,
    SUM(CASE WHEN s.channel = 'ONLINE' THEN s.amount ELSE 0 END)
        AS online_amount,
    SUM(CASE WHEN s.channel = 'STORE' THEN s.amount ELSE 0 END)
        AS store_amount,
    SUM(CASE WHEN s.channel = 'PARTNER' THEN s.amount ELSE 0 END)
        AS partner_amount,
    COALESCE(SUM(s.amount), 0) AS total_amount,
    COUNT(s.sale_id) AS paid_sale_count
FROM sql256_regions AS r
LEFT JOIN sql256_sales AS s
  ON s.region_code = r.region_code
 AND s.status = 'PAID'
GROUP BY r.region_code, r.region_name
ORDER BY r.region_code;
```

The result now includes:

| region_code | region_name | online_amount | store_amount | partner_amount | total_amount | paid_sale_count |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| B | North | 250 | 270 | 50 | 570 | 5 |
| N | South | 80 | 180 | 0 | 260 | 3 |
| T | Central | 120 | 0 | 0 | 120 | 2 |
| W | West | 0 | 0 | 0 | 0 | 0 |

West is kept because it exists in `regions`. With no matching `PAID` sale, `LEFT JOIN` produces a row whose `s` columns are `NULL`:

- `CASE WHEN s.channel = 'ONLINE' THEN s.amount ELSE 0 END` returns `0` because the condition fails.
- `COUNT(s.sale_id)` returns `0` because `s.sale_id` is `NULL`.
- `SUM(s.amount)` returns `NULL`, so `COALESCE(SUM(s.amount),0)` displays `0`.

### Common Mistake: Putting Status Condition in WHERE

```sql
-- WRONG if regions without PAID orders must be preserved:
SELECT r.region_code, COUNT(*) AS row_count
FROM sql256_regions AS r
LEFT JOIN sql256_sales AS s
  ON s.region_code = r.region_code
WHERE s.status = 'PAID'
GROUP BY r.region_code;
```

`WHERE s.status = 'PAID'` eliminates rows where `s` was padded with `NULL`, so West disappears. Conditions in `ON` and conditions in `WHERE` **are not equivalent** when preserving the left side of an `OUTER JOIN`.

### COUNT(*) Warning on LEFT JOIN

```sql
-- Wrong if trying to count real transactions:
COUNT(*)
```

West still has one `LEFT JOIN` output row padded with `NULL`s for `s`; `COUNT(*)` therefore returns **1**, not 0. Use `COUNT(s.sale_id)` on a non-NULL key to count only real sales.

### Alternative: Pre-Aggregate Then LEFT JOIN

If multiple parts of a report share the same regional totals, aggregate inside a CTE:

```sql
WITH paid_pivot AS (
    SELECT
        region_code,
        SUM(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
            AS online_amount,
        SUM(CASE WHEN channel = 'STORE' THEN amount ELSE 0 END)
            AS store_amount,
        SUM(CASE WHEN channel = 'PARTNER' THEN amount ELSE 0 END)
            AS partner_amount,
        SUM(amount) AS total_amount,
        COUNT(*) AS sale_count
    FROM sql256_sales
    WHERE status = 'PAID'
    GROUP BY region_code
)
SELECT
    r.region_code,
    r.region_name,
    COALESCE(p.online_amount, 0) AS online_amount,
    COALESCE(p.store_amount, 0) AS store_amount,
    COALESCE(p.partner_amount, 0) AS partner_amount,
    COALESCE(p.total_amount, 0) AS total_amount,
    COALESCE(p.sale_count, 0) AS paid_sale_count
FROM sql256_regions AS r
LEFT JOIN paid_pivot AS p ON p.region_code = r.region_code
ORDER BY r.region_code;
```

This clarifies the **two logical stages**: pivot the `PAID` transactions, then fill in missing regions. `COALESCE` in the outer query handles the absence of a matching row in `paid_pivot`.

## 10. Filtering the Whole Source vs. Filtering Inside CASE

Three patterns are easy to confuse:

**A. Use only PAID transactions for every metric:**

```sql
SELECT region_code,
       SUM(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
           AS online_amount,
       SUM(amount) AS total_amount
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY region_code;
```

**B. Keep all transactions as input, yet count only PAID per column:**

```sql
SELECT region_code,
       SUM(CASE WHEN status = 'PAID' AND channel = 'ONLINE'
                THEN amount ELSE 0 END) AS paid_online_amount,
       SUM(CASE WHEN status = 'PAID'
                THEN amount ELSE 0 END) AS total_paid_amount,
       COUNT(*) AS all_sale_rows
FROM sql256_sales
GROUP BY region_code;
```

**C. Filter transactions by channel first, then count remaining rows:**

```sql
SELECT region_code,
       COUNT(*) AS online_rows
FROM sql256_sales
WHERE channel = 'ONLINE'
GROUP BY region_code;
```

A and B yield the same `PAID` amounts in regions with sales, yet **group counts and other metrics** differ:

- A **drops West** because West has no `PAID` sales.
- B still returns West with `total_paid_amount = 0` because West has one `CANCELLED` transaction.
- B can simultaneously count all transactions via `all_sale_rows`.
- C counts only `ONLINE`, across all statuses unless `status` is also added to `WHERE`.

**Rule:** `WHERE` removes rows from **every aggregate in the query**; conditions inside `CASE` control only **contribution to one specific cell/metric**, without excluding rows from other aggregates.

## 11. Counts, Revenue, and Unique Customers on the Same Row

A pivot table can hold multiple metric families simultaneously.

```sql
-- PostgreSQL:
SELECT
    s.region_code,
    SUM(CASE WHEN s.channel = 'ONLINE' THEN s.amount ELSE 0 END)
        AS online_amount,
    COUNT(CASE WHEN s.channel = 'ONLINE' THEN 1 END)
        AS online_sale_count,
    COUNT(DISTINCT CASE
        WHEN s.channel = 'ONLINE' THEN s.customer_id
    END) AS online_unique_customers,
    COUNT(*) AS paid_sale_count,
    COUNT(DISTINCT s.customer_id) AS paid_unique_customers
FROM sql256_sales AS s
WHERE s.status = 'PAID'
GROUP BY s.region_code
ORDER BY s.region_code;
```

For North (`B`):

- `online_amount = 250`.
- `online_sale_count = 2` (sales 1 and 3).
- `online_unique_customers = 1` (both sales belong to customer 1).
- `paid_sale_count = 5`.
- `paid_unique_customers = 3` (customers 1, 2, 3).

For Central (`T`), there are two `ONLINE` transactions yet one row lacks `customer_id`; hence `online_sale_count = 2` and `online_unique_customers = 1`.

Separating **event counts** from **unique entities** prevents misreading `COUNT(DISTINCT ...)` as transaction count. One person with many transactions counts only once in the unique total.

## 12. Monthly Pivot: Adding Time to the Column List

To report January, February, and March 2026, build three monthly columns via date conditions:

```sql
SELECT
    s.region_code,
    SUM(CASE WHEN s.sold_on >= DATE '2026-01-01'
              AND s.sold_on <  DATE '2026-02-01'
             THEN s.amount ELSE 0 END) AS jan_amount,
    SUM(CASE WHEN s.sold_on >= DATE '2026-02-01'
              AND s.sold_on <  DATE '2026-03-01'
             THEN s.amount ELSE 0 END) AS feb_amount,
    SUM(CASE WHEN s.sold_on >= DATE '2026-03-01'
              AND s.sold_on <  DATE '2026-04-01'
             THEN s.amount ELSE 0 END) AS mar_amount,
    SUM(s.amount) AS total_paid_amount
FROM sql256_sales AS s
WHERE s.status = 'PAID'
  AND s.sold_on >= DATE '2026-01-01'
  AND s.sold_on <  DATE '2026-04-01'
GROUP BY s.region_code
ORDER BY s.region_code;
```

Result:

| region_code | jan_amount | feb_amount | mar_amount | total_paid_amount |
| --- | ---: | ---: | ---: | ---: |
| B | 300 | 200 | 70 | 570 |
| N | 200 | 0 | 60 | 260 |
| T | 90 | 0 | 30 | 120 |

Grand total across all three months = `590 + 200 + 160 = 950`.

Advantages of **`>= month_start` and `< next_month_start`**:

- Distinguishes **years**; never merges January of different years.
- Works cleanly for both `DATE` and properly typed `TIMESTAMP` bounds.
- With a contiguous outer range filter, the DBMS can better leverage indexes on the date column rather than evaluating functions on every row, depending on the execution plan.

### Using EXTRACT When Appropriate

In PostgreSQL, you can write:

```sql
SUM(CASE WHEN EXTRACT(YEAR FROM sold_on) = 2026
          AND EXTRACT(MONTH FROM sold_on) = 1
         THEN amount ELSE 0 END) AS jan_amount
```

This is readable, yet you must **pair year with month**. `EXTRACT(MONTH FROM sold_on) = 1` alone sums January across all years. For `TIMESTAMPTZ` columns, date/month grouping also depends on the **business time zone**; the same instant can fall in different months in UTC vs. local time.

### When Should Months Be Rows vs. Columns?

Pivoting into twelve columns works well for fixed annual reports. If users pick arbitrary multi-year ranges or flexible period counts, long format:

```sql
SELECT
    DATE_TRUNC('month', sold_on::timestamp)::date AS month_start,
    region_code,
    SUM(amount) AS paid_amount
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY DATE_TRUNC('month', sold_on::timestamp)::date, region_code
ORDER BY month_start, region_code;
```

may be easier for the frontend or BI layer to pivot dynamically. Choose output shape according to consumption needs rather than forcing every pivot into SQL.

## 13. PostgreSQL FILTER: Concise Syntax for CASE

PostgreSQL supports per-aggregate filtering with `FILTER (WHERE ...)`:

```sql
SELECT
    region_code,
    COALESCE(SUM(amount) FILTER (WHERE channel = 'ONLINE'), 0)
        AS online_amount,
    COALESCE(SUM(amount) FILTER (WHERE channel = 'STORE'), 0)
        AS store_amount,
    COALESCE(SUM(amount) FILTER (WHERE channel = 'PARTNER'), 0)
        AS partner_amount,
    COUNT(*) FILTER (WHERE channel = 'ONLINE') AS online_count,
    COUNT(*) AS paid_sale_count
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY region_code
ORDER BY region_code;
```

Here, `FILTER` applies independently to each aggregate function, while the outer `WHERE status = 'PAID'` still filters source rows for **all** metrics.

Equivalence:

| `CASE` | PostgreSQL `FILTER` |
| --- | --- |
| `SUM(CASE WHEN cond THEN amount END)` | `SUM(amount) FILTER (WHERE cond)` |
| `COALESCE(SUM(CASE WHEN cond THEN amount END),0)` | `COALESCE(SUM(amount) FILTER (WHERE cond),0)` |
| `COUNT(CASE WHEN cond THEN 1 END)` | `COUNT(*) FILTER (WHERE cond)` |
| `COUNT(DISTINCT CASE WHEN cond THEN id END)` | `COUNT(DISTINCT id) FILTER (WHERE cond)` |
| `AVG(CASE WHEN cond THEN amount END)` | `AVG(amount) FILTER (WHERE cond)` |

**Do not assume `FILTER` exists in every DBMS.** Modern SQLite also supports aggregate `FILTER`; MySQL/MariaDB and SQL Server typically use `CASE`. When writing portable SQL, `CASE WHEN` is more universally supported.

### When FILTER and CASE Differ on NULL

`SUM(CASE WHEN cond THEN amount ELSE 0 END)` on a non-empty group returns `0` when nothing matches; `SUM(amount) FILTER (WHERE cond)` returns `NULL` when no values match. To display `0`, wrap `FILTER` with `COALESCE` as shown above. Never swap the two syntaxes mechanically without accounting for this difference.

## 14. Two-Dimensional Pivot: GROUP BY Multiple Keys

You can produce one row per **region and year**, with channels as columns:

```sql
SELECT
    region_code,
    EXTRACT(YEAR FROM sold_on)::int AS sale_year,
    SUM(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
        AS online_amount,
    SUM(CASE WHEN channel = 'STORE' THEN amount ELSE 0 END)
        AS store_amount
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY region_code, EXTRACT(YEAR FROM sold_on)
ORDER BY region_code, sale_year;
```

Our sample only has 2026, yet as new years arrive, each region gets one row per year.

If you also group by `region_code, channel`:

```sql
GROUP BY region_code, channel
```

each channel becomes **its own row** within each region, defeating the “one row per region” channel pivot. The columns in `GROUP BY` define **the key of each report row**. Pick them from the business question rather than blindly copying every column from the source `SELECT`.

### Multiple Conditions Can Define Each Pivot Column

To get two columns—**ONLINE paid in January** and **ONLINE paid in February**:

```sql
SELECT
    region_code,
    SUM(CASE
          WHEN status = 'PAID'
           AND channel = 'ONLINE'
           AND sold_on >= DATE '2026-01-01'
           AND sold_on < DATE '2026-02-01'
          THEN amount ELSE 0
        END) AS jan_online_amount,
    SUM(CASE
          WHEN status = 'PAID'
           AND channel = 'ONLINE'
           AND sold_on >= DATE '2026-02-01'
           AND sold_on < DATE '2026-03-01'
          THEN amount ELSE 0
        END) AS feb_online_amount
FROM sql256_sales
GROUP BY region_code;
```

This is still conditional aggregation. Any pivot column can combine **multiple conditions** with `AND`, provided each matches the metric definition.

## 15. Row-Multiplying JOINs: Risk of Summing Revenue Multiple Times

Suppose a sale row is joined to a notes table where one transaction can have multiple notes:

```sql
-- RISKY PATTERN: overcounts if each sale has multiple notes.
SELECT
    s.region_code,
    SUM(CASE WHEN s.channel = 'ONLINE'
             THEN s.amount ELSE 0 END) AS online_amount
FROM sales AS s
JOIN sale_notes AS n ON n.sale_id = s.sale_id
GROUP BY s.region_code;
```

If an `ONLINE` sale of 100 has **three notes**, the join creates **three rows**, and `SUM` adds 100 **three times**. Conditional aggregation sums whatever rows it receives; it does not detect that a sale was duplicated by a join.

Mitigations:

1. If you only need to filter “transactions **having at least one note**”, use `EXISTS` to keep **each sale once**.
2. If you need both revenue and note counts, aggregate notes **separately by `sale_id`** first, then join the one-row-per-sale result.
3. If the joined table is one-to-one, declare/verify `UNIQUE` to guarantee no row multiplication.
4. Compare `COUNT(*)` against `COUNT(DISTINCT s.sale_id)` after the join to detect unexpected row multiplication.

Conceptual example with `EXISTS`:

```sql
-- Run only if sales/sale_notes tables exist with a matching structure.
SELECT
    s.region_code,
    SUM(CASE WHEN s.channel = 'ONLINE' THEN s.amount ELSE 0 END)
        AS online_amount
FROM sales AS s
WHERE EXISTS (
    SELECT 1
    FROM sale_notes AS n
    WHERE n.sale_id = s.sale_id
)
GROUP BY s.region_code;
```

`EXISTS` only tests existence; it does not multiply `sales` rows by note count.

**Do not arbitrarily “fix” this with `SUM(DISTINCT s.amount)`.** Two independent transactions with the same amount of 100 must still sum to 200; `SUM(DISTINCT amount)` could collapse them into 100, undercounting revenue.

## 16. Pivoting Values Not Listed in Columns

A static pivot knows only the explicitly listed categories:

```sql
SUM(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END) AS online_amount,
SUM(CASE WHEN channel = 'STORE' THEN amount ELSE 0 END) AS store_amount,
SUM(CASE WHEN channel = 'PARTNER' THEN amount ELSE 0 END) AS partner_amount
```

If a new `APP` channel appears, it **does not automatically become an `app_amount` column**. To keep totals reconcilable, you can add an "other" column:

```sql
SELECT
    region_code,
    SUM(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
        AS online_amount,
    SUM(CASE WHEN channel = 'STORE' THEN amount ELSE 0 END)
        AS store_amount,
    SUM(CASE WHEN channel = 'PARTNER' THEN amount ELSE 0 END)
        AS partner_amount,
    SUM(CASE WHEN channel NOT IN ('ONLINE','STORE','PARTNER')
             THEN amount ELSE 0 END) AS other_amount,
    SUM(amount) AS total_amount
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY region_code;
```

With the practice table, `other_amount = 0`. In real systems, if `channel` can be `NULL` and should count as “other”, add `OR channel IS NULL`; because `NULL NOT IN (...)` evaluates to UNKNOWN, not TRUE.

### Checking Column Totals

If channel conditions are **mutually exclusive and cover all valid values**, you expect:

```text
online_amount + store_amount + partner_amount + other_amount
= total_amount
```

If they do not match, check for uncategorized channels, `NULL`s, missing amounts, overlapping condition logic, or a row-multiplying `JOIN`. This check is especially helpful as products expand category sets over time.

## 17. Dynamic Pivot: When the Column List Varies

When a table has hundreds of channels/tags and users can choose which columns to display, hand-writing:

```sql
SUM(CASE WHEN channel = 'A' THEN amount ELSE 0 END) AS a,
SUM(CASE WHEN channel = 'B' THEN amount ELSE 0 END) AS b,
...
```

becomes impractical.

A **dynamic pivot** first determines the list of category values and then **generates an SQL structure with a variable number of columns**. Unlike `WHERE` filter values, **output column names are part of SQL syntax** and generally cannot be substituted via a standard `?` bind parameter placeholder.

A safe workflow:

1. Fetch valid channels from a **trusted catalog table/allowlist**, or from a controlled `SELECT DISTINCT channel` query.
2. Enforce limits on column count and SQL statement length.
3. Generate each aggregate expression with a **sanitized/dialect-properly-quoted alias**.
4. Bind all data values via **prepared statements** whenever possible.
5. Never concatenate user-supplied channel strings directly into column names, conditions, or raw SQL without proper sanitization.
6. Keep column ordering rules and output schema clear for clients.

For APIs with a fixed schema, keeping results in **long format** is sometimes cleaner:

```sql
SELECT
    region_code,
    channel,
    SUM(amount) AS paid_amount
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY region_code, channel
ORDER BY region_code, channel;
```

The frontend or reporting library can pivot the long result into a wide table using a dynamic column list, while SQL retains **three stable columns**: `region_code`, `channel`, `paid_amount`.

**Choosing between a static pivot and a dynamic pivot is a data-interface design decision**, not merely an SQL syntax choice.

## 18. Native PIVOT and DBMS Differences

Conditional aggregation with `CASE` is the most portable option. Some DBMSs also provide dedicated syntax such as `PIVOT`.

| DBMS | Common Approach | Notes |
| --- | --- | --- |
| **PostgreSQL** | `SUM(CASE ...)`, `FILTER (WHERE ...)`; `tablefunc/crosstab` extension when appropriate | `crosstab` requires column category and result type definitions; not a drop-in standard `PIVOT` operator |
| **MySQL/MariaDB** | `SUM(CASE ...)`, `COUNT(CASE ...)` | Do not assume native SQL Server–style `PIVOT` operator exists |
| **SQL Server** | `CASE` or `PIVOT` | `PIVOT` requires listing value names becoming columns in `IN (...)` |
| **SQLite** | `CASE`; aggregate `FILTER` on supported versions | Does not natively support SQL Server–style `PIVOT`; extensions/external tools are installation-dependent |
| **Oracle Database** | `CASE` or `PIVOT` | Oracle's `PIVOT` syntax and value aliasing differ slightly from SQL Server |

### SQL Server: Native PIVOT

Example with a table containing `region_code`, `channel`, `amount`, `status`:

```sql
-- SQL Server:
SELECT
    p.region_code,
    COALESCE(p.[ONLINE], 0) AS online_amount,
    COALESCE(p.[STORE], 0) AS store_amount,
    COALESCE(p.[PARTNER], 0) AS partner_amount
FROM (
    SELECT region_code, channel, amount
    FROM dbo.sales
    WHERE status = 'PAID'
) AS src
PIVOT (
    SUM(amount)
    FOR channel IN ([ONLINE], [STORE], [PARTNER])
) AS p
ORDER BY p.region_code;
```

The names in `IN` are **output columns generated by `PIVOT`**, not ordinary bound string parameters. Subquery `src` keeps only columns genuinely needed for the pivot; carrying extra unwanted detail columns can cause SQL Server `PIVOT` to group differently than intended.

### Oracle Database: Native PIVOT

Oracle example following the same idea:

```sql
-- Oracle Database:
SELECT
    region_code,
    NVL(online_amount, 0) AS online_amount,
    NVL(store_amount, 0) AS store_amount,
    NVL(partner_amount, 0) AS partner_amount
FROM (
    SELECT region_code, channel, amount
    FROM sales
    WHERE status = 'PAID'
)
PIVOT (
    SUM(amount)
    FOR channel IN (
        'ONLINE' AS online_amount,
        'STORE' AS store_amount,
        'PARTNER' AS partner_amount
    )
)
ORDER BY region_code;
```

`NVL` is Oracle's familiar `NULL`-replacement function. When porting to PostgreSQL/MySQL/SQL Server, use `COALESCE` where appropriate. Verify Oracle's post-`PIVOT` column naming rules on the exact version used by your project.

### Shorter Doesn't Mean PIVOT Always Beats CASE

Additional conditions such as `status='PAID'`, monthly ranges, distinct buyer counts, or an `OTHER` column often make `SUM(CASE ...)` clearer and more flexible. Native `PIVOT` is convenient for fixed cross-tabulations, yet support, optimization behavior, and column-naming rules vary by dialect.

In particular, queries designed to run across **multiple DBMSs** typically favor conditional aggregation over proprietary `PIVOT` syntax.

## 19. Performance: Group Count, Column Count, Filters, and Indexes

Conditional aggregation is still aggregation. The DBMS must read qualifying rows, assign them to groups, and compute aggregate expressions per group.

Factors worth watching:

- **Input row count:** use an appropriate `WHERE` clause to scan only needed time ranges/statuses.
- **Group count:** one region differs greatly from one region–customer–day; too many groups can increase hash/sort aggregate cost.
- **Pivot column count:** each column adds a conditional expression to evaluate.
- **JOINs:** one-to-many relationships can multiply rows, corrupting metrics and inflating data volume.
- **Data types:** monetary `NUMERIC/DECIMAL` needs sufficient precision/scale to avoid overflow or rounding issues.
- **Indexes:** filters on `status`, `sold_on`, and `region_code` can benefit from suitable indexes depending on workload, though no single index “automatically speeds up every `SUM(CASE)`” under all plans.
- **Data distribution:** if most transactions are `PAID`, a single-column index on `status` may have poor selectivity; if the time window is narrow, a date index may help more.

PostgreSQL example:

```sql
CREATE INDEX ix_sql256_sales_status_date_region
ON sql256_sales (status, sold_on, region_code);
```

Only create indexes in practice after confirming no equivalent structure exists and understanding write overhead. On a 13-row learning table, PostgreSQL may choose a **sequential scan** over an index because it is cheaper; that does not mean indexes are useless on large tables.

Using `EXPLAIN`:

```sql
EXPLAIN
SELECT
    region_code,
    SUM(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
        AS online_amount
FROM sql256_sales
WHERE status = 'PAID'
GROUP BY region_code;
```

PostgreSQL `EXPLAIN` shows the estimated plan. `EXPLAIN (ANALYZE, BUFFERS)` on a `SELECT` query reports actual execution measurements, so run it only in an appropriate environment. Never assume **multiple `CASE` columns** are always slower than multiple separate queries: computing several metrics in one pass often avoids repeatedly scanning the source table, though you should still benchmark on real workloads.

## 20. Common Mistakes and How to Check Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| Result still has multiple rows per region | `GROUP BY` includes `channel` or detail columns | Group only by the one-row report key |
| A channel with no data returns `NULL` instead of 0 | `SUM(CASE ... END)`/`FILTER` has no values to sum | Wrap with `COALESCE` if 0 is business-correct |
| Region with no transactions disappears | `GROUP BY` on fact table only, or `WHERE` drops rows after `LEFT JOIN` | Put dimension table on left; filter `PAID` in `ON` or CTE |
| Region with no sales reports count = 1 | `COUNT(*)` on `NULL`-padded `LEFT JOIN` row | Use `COUNT(s.sale_id)` on a non-NULL key |
| Channel `COUNT` equals total row count | `COUNT(CASE ... ELSE 0 END)` | Use `COUNT(CASE ... THEN 1 END)` or `SUM(CASE ... THEN 1 ELSE 0 END)` |
| Channel average is way too low | `AVG(CASE ... ELSE 0 END)` includes other channels in denominator | Use `AVG(CASE ... THEN amount END)` |
| Channel columns don't sum to grand total | Unlisted categories, `NULL` values, or incomplete conditions | Add `OTHER`/`NULL` condition and run completeness checks |
| Revenue doubles after a `JOIN` | One sale joins multiple child rows | Pre-aggregate / use `EXISTS` / enforce one-to-one join |
| `SUM(DISTINCT amount)` drops valid revenue | Two legitimate sales share the same amount | Don't deduplicate by amount; use transaction keys for duplicate handling |
| Monthly pivot merges data across multiple years | Condition checks only month number | Include year or use full date bounds |
| `AVG` or `MAX` returns `NULL` when no transactions exist | Empty statistical sample | Keep `NULL` when meaning “undefined”; only `COALESCE` if reporting requires |
| Dynamic pivot errors or risks injection | Concatenating user input into identifiers/SQL | Use an allowlist, quote identifiers per dialect, bind data |
| SQL Server `PIVOT` returns extra unintended rows | Source subquery retains unnecessary columns, altering implicit grouping keys | `SELECT` only grouping keys, category, and measure |
| Different DBMSs return varying money types/column names | Differences in numeric types, collation, aliases, native `PIVOT` syntax | Cast explicitly and test on the target engine version |

## 21. Practice Exercises

These exercises use `sql256_regions` and `sql256_sales` from Section 7. Keep the tables until you finish all exercises.

### Exercise 1 — Three-Channel Pivot

Write a query returning one row per `region_code` with columns `online_amount`, `store_amount`, `partner_amount`, counting only `status='PAID'`. Why must you `GROUP BY region_code` instead of grouping by `channel`?

### Exercise 2 — Two Ways to Conditionally Count

Write two equivalent expressions to count `PAID` `STORE` sales per region: one using `COUNT(CASE...)` and one using `SUM(CASE...)`. Explain the bug if you write `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)`.

### Exercise 3 — Keeping the West Region

Why does `SELECT region_code ... FROM sql256_sales WHERE status='PAID' GROUP BY region_code` have no row for West? Write a query starting with `sql256_regions LEFT JOIN sql256_sales` to include West with `PAID` total equal to 0.

### Exercise 4 — Revenue and Unique Customers

On `PAID` orders in North, compute `online_sale_count`, `online_unique_customers`, and `online_amount`. Explain why sale count and unique customer count differ.

### Exercise 5 — Average with the Right Denominator

In North, two paid `ONLINE` transactions have amounts 100 and 150, out of five total `PAID` transactions. Compute the results of:

```sql
AVG(CASE WHEN channel = 'ONLINE' THEN amount END)
AVG(CASE WHEN channel = 'ONLINE' THEN amount ELSE 0 END)
```

when both are run with `WHERE status='PAID'`, `GROUP BY region_code`. Which one gives the average **of `ONLINE` sales only**?

### Exercise 6 — Monthly Pivot

Write three columns for `PAID` revenue in January, February, and March 2026 by region. Why shouldn't you use only `EXTRACT(MONTH FROM sold_on)=1` if the dataset spans multiple years?

### Exercise 7 — Filtering in WHERE vs. CASE

Compare two queries: (A) `WHERE status='PAID'` then aggregate; (B) keep all sales but `SUM(CASE WHEN status='PAID' THEN amount ELSE 0 END)`. Which region can appear in B yet disappear in A? How does `COUNT(*)` differ in meaning between the two queries?

### Exercise 8 — LEFT JOIN and COUNT

Explain why a region with zero `PAID` sales in a `LEFT JOIN` can yield `COUNT(*)=1` yet `COUNT(s.sale_id)=0`.

### Exercise 9 — Multiple Transactions with Identical Amounts

Two distinct sales from the same customer both have amount 100. When computing revenue, why can `SUM(DISTINCT amount)` be wrong? How should duplicate **transactions** be identified instead?

### Exercise 10 — Dynamic Pivot

A system may add an `APP` channel without prior notice. Propose two designs: (1) a fixed-column report with `other_amount`; (2) a long-format result pivoted by the frontend. State pros/cons and security notes when generating dynamic SQL.

### Exercise 11 — SQL Server PIVOT

Describe the minimum columns required in the source subquery of SQL Server `PIVOT (SUM(amount) FOR channel IN ([ONLINE],[STORE],[PARTNER]))` so each region yields one row. Why shouldn't you carry `sale_id` in the source subquery if you don't want transaction-level grouping?

### Exercise 12 — Reconciling Totals

From the practice dataset, compute total `PAID` revenue across all three channels and per channel. Write a check verifying whether the sum of the three pivot columns equals `SUM(amount)` over the same `PAID` set; what change to channel data would break that check?

## 22. Suggested Answers

**Exercise 1:**

```sql
SELECT
    region_code,
    SUM(CASE WHEN channel='ONLINE' THEN amount ELSE 0 END) AS online_amount,
    SUM(CASE WHEN channel='STORE' THEN amount ELSE 0 END) AS store_amount,
    SUM(CASE WHEN channel='PARTNER' THEN amount ELSE 0 END) AS partner_amount
FROM sql256_sales
WHERE status='PAID'
GROUP BY region_code
ORDER BY region_code;
```

Grouping by `channel` splits the same region across multiple rows instead of producing “one row per region”.

**Exercise 2:**

```sql
COUNT(CASE WHEN channel='STORE' THEN 1 END)
SUM(CASE WHEN channel='STORE' THEN 1 ELSE 0 END)
```

Use after `WHERE status='PAID'` or include the `PAID` condition inside `CASE`. `COUNT(... ELSE 0)` counts non-`STORE` rows as well.

**Exercise 3:** West has no `PAID` sales, so it has no group after `WHERE`. Solution:

```sql
SELECT
    r.region_code,
    COALESCE(SUM(s.amount),0) AS paid_amount,
    COUNT(s.sale_id) AS paid_sale_count
FROM sql256_regions AS r
LEFT JOIN sql256_sales AS s
  ON s.region_code = r.region_code AND s.status = 'PAID'
GROUP BY r.region_code
ORDER BY r.region_code;
```

West has `paid_amount=0` and `paid_sale_count=0`.

**Exercise 4:** North: `online_sale_count=2`; `online_unique_customers=1`; `online_amount=250`. Both sale 1 and sale 3 belong to customer 1.

**Exercise 5:** `AVG(CASE ... THEN amount END) = 125`; `AVG(CASE ... THEN amount ELSE 0 END) = 50` across five `PAID` sales in North. The first is right when measuring average amount **across `ONLINE` transactions**.

**Exercise 6:** Use each month's date range, e.g., `sold_on >= DATE '2026-01-01' AND sold_on < DATE '2026-02-01'` inside `CASE`. Amounts by `(B,N,T)`: Jan `(300,200,90)`, Feb `(200,0,0)`, Mar `(70,60,30)`. Filtering solely by month merges January across multiple years.

**Exercise 7:** West can appear in B with `PAID` total = 0 because it has a `CANCELLED` sale, yet disappears in A. `COUNT(*)` in A counts `PAID` sales; in B without an outer filter it counts **all sales**.

**Exercise 8:** `LEFT JOIN` retains the left region row despite no matching sale, producing a row with `NULL` sale columns; `COUNT(*)` counts that row, while `COUNT(s.sale_id)` ignores `NULL`.

**Exercise 9:** Two valid sales of 100 each must yield revenue 200; `SUM(DISTINCT amount)` counts 100 only once. To deduplicate transactions, use `sale_id` or the appropriate business event key to identify true duplicates.

**Exercise 10:** Static reports need SQL updates for new channels; `other_amount` preserves amounts lacking dedicated columns. Long format scales easily for the frontend but pushes column generation to the UI. Dynamic SQL requires an allowlist, identifier quoting, column limits, and bound parameters.

**Exercise 11:** Only `region_code`, `channel`, and `amount` belong in the `PIVOT` source when one report row equals one region. Including `sale_id` makes the engine treat it as an unpivoted grouping column, returning multiple rows per region.

**Exercise 12:** ONLINE = **450**, STORE = **450**, PARTNER = **50**; total `PAID` = **950**. Check totals per region or overall:

```sql
WITH p AS (
    SELECT
        region_code,
        SUM(CASE WHEN channel='ONLINE' THEN amount ELSE 0 END) AS online_amt,
        SUM(CASE WHEN channel='STORE' THEN amount ELSE 0 END) AS store_amt,
        SUM(CASE WHEN channel='PARTNER' THEN amount ELSE 0 END) AS partner_amt,
        SUM(amount) AS total_amt
    FROM sql256_sales
    WHERE status='PAID'
    GROUP BY region_code
)
SELECT
    region_code,
    online_amt + store_amt + partner_amt AS pivot_sum,
    total_amt,
    (online_amt + store_amt + partner_amt = total_amt) AS totals_match
FROM p
ORDER BY region_code;
```

On the sample dataset, `totals_match` is `TRUE` for all rows. Once an `APP` channel or `channel IS NULL` appears without a pivot column, the sum of channel columns becomes smaller than `total_amt`.

## 23. Cleaning Up Practice Data

Run only if **you created** these two tables in a test environment and no longer need them:

```sql
DROP TABLE sql256_sales;
DROP TABLE sql256_regions;
```

The sales table holds a foreign key referencing regions, so drop sales first. Never run `DROP TABLE` on production tables or shared databases.

## 24. Conclusion

**Pivoting rows to columns with conditional aggregation** rests on two ideas: **`GROUP BY` defines one output row**, while **each `SUM/COUNT/AVG/MAX(CASE WHEN...)` defines one metric column**. This pattern works well for channel revenue reports, status counts, monthly summaries, cross-tabs, and many static pivot needs.

To ensure accurate reporting, verify: **the grouping grain**, **which conditions belong in `WHERE` versus `CASE`**, **whether zero differs from missing data**, **whether `LEFT JOIN` preserves empty groups**, and **whether `JOIN`s multiply transaction rows**. When categories change continuously, consider returning long format or safely generating dynamic pivots rather than assuming fixed columns will cover every new category automatically.
