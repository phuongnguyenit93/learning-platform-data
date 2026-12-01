# SUM, AVG, and COUNT Over Windows

In SQL reporting, sometimes we want to see **the entire region's total revenue** right beside **each individual transaction**; or view a **running total**, **moving average of the last three transactions**, or **row count per group** **without collapsing transactions into a single row**.

`GROUP BY` can aggregate data, yet it typically **reduces many rows to one row per group**. Window aggregates (*window aggregate* functions) solve a different need: evaluating `SUM`, `AVG`, and `COUNT` over a **window of related rows**, while **preserving every row of the input result**.

Three classic forms:

```sql
SUM(amount)  OVER (PARTITION BY region)
AVG(amount)  OVER (PARTITION BY region)
COUNT(*)     OVER (PARTITION BY region)
```

This lesson belongs to the **Window Functions** chapter of Database SQL. The main examples use **PostgreSQL** and emphasize three decisions that directly determine the result:

1. **`PARTITION BY`**: which rows is each row grouped with for comparison?
2. **`ORDER BY` inside `OVER`**: in what sequence are rows examined?
3. **Window frame**: from the partitioned and ordered set, which exact rows enter the aggregation for the current row?

In particular, we must distinguish **whole-partition** sums from **running** totals, averages across **all transactions** from **sliding-window** averages, and `COUNT(*)` from `COUNT(column)` when data contains `NULL`.

## 1. Starting from the problem: viewing each row alongside totals

Suppose a sales table contains transactions in regions North and South. A screen needs to display:

| Transaction | Region | Transaction amount | Region total |
| ---: | --- | ---: | ---: |
| 1 | North | 100 | 600 |
| 2 | North | 200 | 600 |
| 3 | North | 50 | 600 |
| … | … | … | … |
| 8 | South | 80 | 500 |
| 9 | South | 120 | 500 |

Transaction amounts vary, yet the **region total** repeats alongside every transaction belonging to that region. If you use:

```sql
SELECT region, SUM(amount)
FROM sales
GROUP BY region;
```

you only get one row for North and one row for South, losing the list of individual transactions. One alternative is computing totals and `JOIN`ing back to the base table; the more direct approach is:

```sql
SELECT
    sale_id,
    region,
    amount,
    SUM(amount) OVER (PARTITION BY region) AS region_total
FROM sales;
```

`OVER` turns regular `SUM` into a **window aggregate**. Every source row remains present, while carrying an extra value computed across rows in the same partition.

### 1.1. A window is not another table

In this context, a "window" is the **set of rows used to compute a value for the current row**. It can be:

- All rows sharing the same `region`.
- Rows appearing **from the start of the partition up to the current row**.
- The last three rows under an explicit ordering.
- Rows within a time range no more than two days prior to the current date.
- Rows sharing the same sort key values (*peers*).

A window is **not** a table created with DDL, nor is it implicitly a time range. `SUM`, `AVG`, and `COUNT` can inspect different sets of rows depending on the `OVER` specification.

## 2. Practice dataset

Run the following SQL statements in a PostgreSQL session. The temporary table is purely for learning examples and does not touch application tables.

```sql
CREATE TEMP TABLE demo_sales_window (
    sale_id       INTEGER PRIMARY KEY,
    sold_on       DATE NOT NULL,
    region        TEXT NOT NULL,
    salesperson   TEXT NOT NULL,
    amount        NUMERIC(12, 2),
    status        TEXT NOT NULL
        CHECK (status IN ('paid', 'pending', 'cancelled')),
    CHECK (amount IS NULL OR amount >= 0)
);

INSERT INTO demo_sales_window
    (sale_id, sold_on, region, salesperson, amount, status)
VALUES
    ( 1, DATE '2025-05-01', 'North', 'An',   100.00, 'paid'),
    ( 2, DATE '2025-05-01', 'North', 'Binh', 200.00, 'paid'),
    ( 3, DATE '2025-05-02', 'North', 'An',    50.00, 'paid'),
    ( 4, DATE '2025-05-03', 'North', 'Binh',   NULL, 'paid'),
    ( 5, DATE '2025-05-03', 'North', 'An',   150.00, 'paid'),
    ( 6, DATE '2025-05-04', 'North', 'An',    90.00, 'pending'),
    ( 7, DATE '2025-05-05', 'North', 'Binh', 100.00, 'paid'),
    ( 8, DATE '2025-05-01', 'South', 'Chi',   80.00, 'paid'),
    ( 9, DATE '2025-05-02', 'South', 'Dung', 120.00, 'paid'),
    (10, DATE '2025-05-02', 'South', 'Chi',   40.00, 'paid'),
    (11, DATE '2025-05-03', 'South', 'Dung',  60.00, 'paid'),
    (12, DATE '2025-05-04', 'South', 'Chi',  110.00, 'cancelled'),
    (13, DATE '2025-05-05', 'South', 'Dung', 100.00, 'paid'),
    (14, DATE '2025-05-06', 'South', 'Chi',  100.00, 'paid'),
    (15, DATE '2025-05-07', 'South', 'Dung',   NULL, 'paid');
```

In this lesson, "revenue" is defined as **the sum of `amount` for `paid` rows with a recorded monetary value**. The two `paid` transactions with `amount = NULL` represent **unknown amounts**, not automatically converted to 0. `pending` and `cancelled` transactions do not contribute to paid revenue.

### 2.1. The paid dataset

```sql
SELECT sale_id, sold_on, region, salesperson, amount
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

| `sale_id` | `sold_on` | `region` | `salesperson` | `amount` |
| ---: | --- | --- | --- | ---: |
| 1 | 2025-05-01 | North | An | 100 |
| 2 | 2025-05-01 | North | Binh | 200 |
| 3 | 2025-05-02 | North | An | 50 |
| 4 | 2025-05-03 | North | Binh | `NULL` |
| 5 | 2025-05-03 | North | An | 150 |
| 7 | 2025-05-05 | North | Binh | 100 |
| 8 | 2025-05-01 | South | Chi | 80 |
| 9 | 2025-05-02 | South | Dung | 120 |
| 10 | 2025-05-02 | South | Chi | 40 |
| 11 | 2025-05-03 | South | Dung | 60 |
| 13 | 2025-05-05 | South | Dung | 100 |
| 14 | 2025-05-06 | South | Chi | 100 |
| 15 | 2025-05-07 | South | Dung | `NULL` |

Total **paid rows** = 13. Among them, 11 rows have non-`NULL` `amount`.

### 2.2. Key reference numbers

North has 6 paid rows, 5 with amounts:

```text
100 + 200 + 50 + 150 + 100 = 600
AVG(amount) = 600 / 5 = 120
```

South has 7 paid rows, 6 with amounts:

```text
80 + 120 + 40 + 60 + 100 + 100 = 500
AVG(amount) = 500 / 6 ≈ 83.3333
```

Overall:

```text
Total paid revenue               = 600 + 500 = 1,100
Paid row count                   = 6 + 7 = 13
Paid rows with non-NULL amount   = 5 + 6 = 11
Average of known amounts         = 1,100 / 11 = 100
```

These numbers clarify why `COUNT(*)` and `COUNT(amount)` differ and why `AVG(amount)` does not divide by all 13 rows.

## 3. Recapping SUM, AVG, COUNT with GROUP BY

First, summarize the paid data using regular `GROUP BY`:

```sql
SELECT
    region,
    SUM(amount) AS revenue,
    AVG(amount) AS average_known_amount,
    COUNT(*) AS paid_rows,
    COUNT(amount) AS known_amount_rows
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
ORDER BY region;
```

Result:

| `region` | `revenue` | `average_known_amount` | `paid_rows` | `known_amount_rows` |
| --- | ---: | ---: | ---: | ---: |
| North | 600.00 | 120.00 | 6 | 5 |
| South | 500.00 | approx. 83.33 | 7 | 6 |

This query returns **2 rows**, since the paid set splits into two groups. It works great for a regional KPI summary, but cannot display each individual `sale_id`.

**A different question**: "For each transaction, show me the total amount and paid transaction count of its region." That is the job of window aggregates.

## 4. SUM(...) OVER(PARTITION BY ...): partition total

```sql
SELECT
    sale_id,
    region,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
    ) AS region_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

For North, `region_revenue` is **600** across all six rows. For South, it is **500** across all seven rows.

Partial output:

| `sale_id` | `region` | `amount` | `region_revenue` |
| ---: | --- | ---: | ---: |
| 1 | North | 100 | 600 |
| 2 | North | 200 | 600 |
| 3 | North | 50 | 600 |
| 4 | North | `NULL` | 600 |
| 5 | North | 150 | 600 |
| 7 | North | 100 | 600 |
| 8 | South | 80 | 500 |
| … | South | … | 500 |

### 4.1. How does PARTITION BY differ from GROUP BY?

Both clauses divide rows by columns, yet serve different purposes:

| Comparison point | `GROUP BY region` | `SUM(amount) OVER (PARTITION BY region)` |
| --- | --- | --- |
| Output row count | One row per region | Preserves every row of the input set |
| Region total value | One value on the summary row | Repeated on every row within the region |
| Keeps individual `sale_id`? | Cannot select freely unless grouped/aggregated | Yes |
| Can extend to ordered running totals? | Requires extra query constructs | Can add `ORDER BY` and frame inside `OVER` |
| When to use? | When only a group-level report is needed | When group metrics must sit next to each detail row |

`PARTITION BY` is **optional**. Omitting it places the entire window input set into **a single partition**.

### 4.2. Global total using OVER()

```sql
SELECT
    sale_id,
    region,
    amount,
    SUM(amount) OVER () AS overall_paid_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

`SUM(amount) OVER ()` returns **1100** on all 13 rows. It aggregates over all rows surviving `WHERE status = 'paid'`, not just one region.

The `OVER` keyword is the key distinction:

- `SUM(amount)` without `OVER` is a **regular aggregate**.
- `SUM(amount) OVER (...)` is a **window aggregate**.

## 5. AVG(...) OVER(...): average of non-NULL values

```sql
SELECT
    sale_id,
    region,
    amount,
    ROUND(
        AVG(amount) OVER (PARTITION BY region),
        2
    ) AS region_average
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

`region_average` results:

- North: **120.00** on every North row.
- South: **83.33** on every South row.

### 5.1. AVG's denominator is not necessarily the row count

Semantically for an aggregate:

\[
\operatorname{AVG}(x)
=
\frac{\operatorname{SUM}(x)}
{\operatorname{COUNT}(x)}
\]

over rows where `x IS NOT NULL`. This formula applies whenever at least one non-`NULL` value exists.

North has six paid rows, yet transaction 4 lacks an amount. Therefore:

```text
AVG(amount) = 600 / 5 = 120
not 600 / 6 = 100
```

`AVG` **ignores `NULL` values** rather than treating `NULL` as 0.

### 5.2. What if business rules require treating missing amounts as 0 in averages?

You can write:

```sql
SELECT
    sale_id,
    region,
    ROUND(
        AVG(COALESCE(amount, 0)) OVER (
            PARTITION BY region
        ),
        2
    ) AS average_with_missing_as_zero
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sale_id;
```

For North, this yields `600 / 6 = 100`; for South, `500 / 7 ≈ 71.43`.

**However, this is a different metric.** `NULL` means "unknown" in our sample dataset. Converting it to 0 is only appropriate if the business genuinely treats unknown-amount transactions as 0 in averages. Never use `COALESCE` merely to make a report "look cleaner" without documenting the rule.

## 6. COUNT(*) and COUNT(column) over windows

`COUNT` is a very common window function, with two easily confused forms:

- `COUNT(*) OVER (...)`: counts **every row** in the window.
- `COUNT(amount) OVER (...)`: counts rows in the window where **`amount IS NOT NULL`**.

Example:

```sql
SELECT
    sale_id,
    region,
    amount,
    COUNT(*) OVER (
        PARTITION BY region
    ) AS paid_rows_in_region,
    COUNT(amount) OVER (
        PARTITION BY region
    ) AS known_amounts_in_region,
    SUM(amount) OVER (
        PARTITION BY region
    ) AS region_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

Values repeated on each row:

| Region | `COUNT(*)` | `COUNT(amount)` | `SUM(amount)` |
| --- | ---: | ---: | ---: |
| North | 6 | 5 | 600 |
| South | 7 | 6 | 500 |

When computed across the whole paid set:

```sql
SELECT
    sale_id,
    COUNT(*) OVER () AS total_paid_rows,
    COUNT(amount) OVER () AS total_known_amount_rows,
    SUM(amount) OVER () AS total_revenue,
    AVG(amount) OVER () AS overall_average
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY sale_id;
```

Each row returns:

```text
total_paid_rows         = 13
total_known_amount_rows = 11
total_revenue           = 1100
overall_average         = 100
```

### 6.1. Does COUNT(1) differ from COUNT(*)?

With a guaranteed non-`NULL` literal `1`:

```sql
COUNT(1) OVER (PARTITION BY region)
```

typically produces the exact same count as `COUNT(*) OVER (PARTITION BY region)`. Still, `COUNT(*)` expresses most clearly that you are counting **rows**, while `COUNT(amount)` expresses most clearly that you are counting **known amount values**.

### 6.2. Is COUNT DISTINCT allowed inside a window?

Some DBMSs permit syntax like `COUNT(DISTINCT salesperson) OVER (PARTITION BY region)`, but **PostgreSQL does not support `DISTINCT` inside window aggregate calls in this way**.

The following query is **intentionally invalid in PostgreSQL**:

```sql
-- PostgreSQL: DISTINCT is not supported inside window aggregates.
SELECT
    region,
    COUNT(DISTINCT salesperson) OVER (
        PARTITION BY region
    ) AS distinct_sellers
FROM demo_sales_window;
```

To get the number of distinct salespeople per region, compute it separately with `GROUP BY` and join back to each row:

```sql
WITH paid AS (
    SELECT *
    FROM demo_sales_window
    WHERE status = 'paid'
),
seller_counts AS (
    SELECT
        region,
        COUNT(DISTINCT salesperson) AS seller_count
    FROM paid
    GROUP BY region
)
SELECT
    p.sale_id,
    p.region,
    p.salesperson,
    s.seller_count
FROM paid AS p
JOIN seller_counts AS s
  ON s.region = p.region
ORDER BY p.region, p.sale_id;
```

In our sample data, both North and South have **2 salespeople**. If the grouping key can be `NULL`, inspect the `=` join condition carefully because two `NULL`s do not match; here `region` is `NOT NULL`, so the join is safe.

## 7. How does a window without ORDER BY differ from one with ORDER BY?

This is a small syntax change with a major semantic difference.

**Without `ORDER BY` inside `OVER`:**

```sql
SUM(amount) OVER (PARTITION BY region)
```

Every North row sees **all six paid transactions of North** → total 600.

**With `ORDER BY` inside `OVER`:**

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
)
```

In PostgreSQL, when a window aggregate has `ORDER BY` without an explicit frame, the usual default frame is:

```sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

This typically yields a **running total from the start of the partition up to the current row**, while also including **rows tied on `ORDER BY` keys** (*peers*). Because `ORDER BY sold_on, sale_id` includes unique `sale_id`, each row occupies a unique sort position, so the running total increments row by row.

If you want the **entire partition even when `ORDER BY` is present**, write an explicit frame:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
)
```

The sum is once again 600 for all North rows and 500 for all South rows. `ORDER BY` sets the sequence while the frame spans the full partition.

**Rule to remember:** `PARTITION BY` answers "which groups to split into", whereas `ORDER BY` and the **frame** decide "for each row, which subset of the group to aggregate".

## 8. Running totals with SUM and ROWS

Requirement: "For each paid transaction, show the total amount of paid transactions in the **same region**, from the start of the period up through that transaction."

```sql
SELECT
    sale_id,
    sold_on,
    region,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

Here:

- `PARTITION BY region`: resets the running total whenever the region changes.
- `ORDER BY sold_on, sale_id`: orders by date; on ties, by ID for deterministic sequencing.
- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`: sums from the **first row of the partition** through the **current row**, inclusive.

### 8.1. North results

| `sale_id` | Date | `amount` | `running_revenue` |
| ---: | --- | ---: | ---: |
| 1 | 05-01 | 100 | 100 |
| 2 | 05-01 | 200 | 300 |
| 3 | 05-02 | 50 | 350 |
| 4 | 05-03 | `NULL` | 350 |
| 5 | 05-03 | 150 | 500 |
| 7 | 05-05 | 100 | 600 |

Step-by-step trace:

```text
Transaction 1: 100
Transaction 2: 100 + 200 = 300
Transaction 3: 300 + 50 = 350
Transaction 4: 350 + NULL → SUM stays 350
Transaction 5: 350 + 150 = 500
Transaction 7: 500 + 100 = 600
```

### 8.2. South results

| `sale_id` | Date | `amount` | `running_revenue` |
| ---: | --- | ---: | ---: |
| 8 | 05-01 | 80 | 80 |
| 9 | 05-02 | 120 | 200 |
| 10 | 05-02 | 40 | 240 |
| 11 | 05-03 | 60 | 300 |
| 13 | 05-05 | 100 | 400 |
| 14 | 05-06 | 100 | 500 |
| 15 | 05-07 | `NULL` | 500 |

South's running total resets to 80 on South's first row rather than **continuing** from North's 600.

### 8.3. Why is a tiebreaker required when using ROWS?

North transactions 1 and 2 share the same date 2025-05-01. If you write only:

```sql
ORDER BY sold_on
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

SQL leaves the order **between two rows with the same `sold_on`** unspecified, so transaction 1 is not guaranteed to be summed before transaction 2. The end-of-day total is still 300, yet the **per-transaction** running values can vary.

When business logic needs a **per-transaction** running total, supply a complete sort key, e.g.:

```sql
ORDER BY sold_on, sale_id
```

`sale_id` is the primary key, so no two transactions tie across this pair.

## 9. Running counts and running averages

The exact same frame can be applied to `SUM`, `COUNT(*)`, `COUNT(amount)`, and `AVG(amount)`.

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_paid_rows,
    COUNT(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_known_amounts,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue,
    ROUND(
        AVG(amount) OVER (
            PARTITION BY region
            ORDER BY sold_on, sale_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS running_average
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

Partial North output:

| `sale_id` | Paid rows so far | Known amounts | Running total | Running AVG |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 100 | 100.00 |
| 2 | 2 | 2 | 300 | 150.00 |
| 3 | 3 | 3 | 350 | 116.67 |
| 4 | 4 | 3 | 350 | 116.67 |
| 5 | 5 | 4 | 500 | 125.00 |
| 7 | 6 | 5 | 600 | 120.00 |

At transaction 4, `COUNT(*)` rises from 3 to 4, while `COUNT(amount)` stays at 3 and `AVG(amount)` does not change because `amount` is `NULL`.

This is a useful data-quality check: comparing **records processed** against **records with populated values** over time.

## 10. Trap of the default frame: RANGE and same-day rows

Suppose you write:

```sql
SELECT
    sale_id,
    sold_on,
    region,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
    ) AS running_by_date
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

Notice `OVER` has **no explicit frame** and `ORDER BY` uses only `sold_on`.

In PostgreSQL, the default frame with `ORDER BY` is `RANGE UNBOUNDED PRECEDING ... CURRENT ROW`, which includes **all peers of the current row**. Two rows on the same date share the same `sold_on` value and therefore belong to the same peer group.

For North:

| `sale_id` | Date | `amount` | `ROWS` cumulative by date + ID | Default `RANGE` frame by date |
| ---: | --- | ---: | ---: | ---: |
| 1 | 05-01 | 100 | 100 | 300 |
| 2 | 05-01 | 200 | 300 | 300 |
| 3 | 05-02 | 50 | 350 | 350 |
| 4 | 05-03 | `NULL` | 350 | 500 |
| 5 | 05-03 | 150 | 500 | 500 |
| 7 | 05-05 | 100 | 600 | 600 |

Differences appear on dates with multiple transactions:

- 05-01 has 100 and 200. `RANGE` treats both as having the same date key and returns **300 for both**.
- 05-03 has `NULL` and 150. `RANGE` returns **500 for both**, even on transaction 4 whose amount is unknown.

### 10.1. What does "peer" mean?

Two rows are **peers** when they have identical values across **all `ORDER BY` expressions of the window**.

With `ORDER BY sold_on`, same-date transactions are peers.

With `ORDER BY sold_on, sale_id`, because `sale_id` is unique, no two distinct rows are peers. Thus the default `RANGE` frame produces the same numbers as row-by-row accumulation on our sample data.

Still, write `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` explicitly whenever the business rule is **record-by-record accumulation**. It saves readers from guessing DBMS defaults or checking key uniqueness.

### 10.2. RANGE does not always mean "recent days"

`RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` with `ORDER BY sold_on` spans **from the start of the partition to the current date**, not the last one, two, or seven days.

`RANGE` can express a value interval relative to the current row, but that requires an explicit **frame offset**, such as `INTERVAL '2 days' PRECEDING`.

## 11. Sliding ROWS frame: moving average of the last three transactions

A common requirement:

> For each paid transaction, compute the average amount of **at most the last three paid transactions in the same region**, including the current transaction.

Syntax:

```sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
```

It selects **two preceding rows + the current row** in `OVER (ORDER BY ...)` order.

```sql
SELECT
    sale_id,
    sold_on,
    region,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_rows_sum,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_rows_count,
    COUNT(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_known_amounts,
    ROUND(
        AVG(amount) OVER (
            PARTITION BY region
            ORDER BY sold_on, sale_id
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS last_3_rows_average
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

### 11.1. North results

| `sale_id` | Amounts in frame | SUM | COUNT(*) | COUNT(amount) | AVG |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | [100] | 100 | 1 | 1 | 100.00 |
| 2 | [100, 200] | 300 | 2 | 2 | 150.00 |
| 3 | [100, 200, 50] | 350 | 3 | 3 | 116.67 |
| 4 | [200, 50, `NULL`] | 250 | 3 | 2 | 125.00 |
| 5 | [50, `NULL`, 150] | 200 | 3 | 2 | 100.00 |
| 7 | [`NULL`, 150, 100] | 250 | 3 | 2 | 125.00 |

At `sale_id = 4`, the window has **three rows** yet only **two known amounts**, so:

```text
SUM = 200 + 50 = 250
AVG = 250 / 2 = 125
```

Not `250 / 3`.

### 11.2. "Last three transactions" vs "last three days"

Data may have multiple transactions on one day. `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` selects at most **three transaction rows** regardless of how many calendar days they span.

For instance, at North transaction 5 on 05-03, the last three rows in order are transactions 3, 4, and 5; not necessarily all transactions across 05-01–05-03.

If the problem calls for "revenue over the last three calendar days", use a **date-interval frame** or aggregate by day first. Both options are compared in the next section.

### 11.3. ROWS does not skip rows with NULL

A `ROWS` frame selects rows purely by position. A row with `amount IS NULL` **still occupies one slot** among the last three rows. Afterward:

- `SUM(amount)` ignores the `NULL` amount.
- `AVG(amount)` ignores the `NULL` amount and excludes it from the denominator.
- `COUNT(*)` still counts that row.
- `COUNT(amount)` does not count that row.

That is why you must not describe `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` as "the last three non-NULL amounts". It is **the last three rows**, and then the aggregate applies its own `NULL` rules.

## 12. ROWS, RANGE, and GROUPS: three ways to define a frame

Three frame modes in PostgreSQL:

| Frame mode | Defined by | Behavior on duplicate dates |
| --- | --- | --- |
| `ROWS` | Number of **rows** before/after in window order | Can split two same-date transactions into different frames |
| `RANGE` | **`ORDER BY` key value** and allowed value interval | Includes all transactions within the same date/interval |
| `GROUPS` | Number of **peer groups** before/after | Each group of rows sharing sort keys counts as one unit |

### 12.1. ROWS: strictly three rows

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

At North transaction `5`: takes transactions `3, 4, 5` → total **200**.

### 12.2. RANGE: three calendar days by date value

Use a single temporal sort key in `ORDER BY` for an offset-based `RANGE` frame:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on::timestamp
        RANGE BETWEEN INTERVAL '2 days' PRECEDING
                  AND CURRENT ROW
    ) AS last_3_calendar_days_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

When `sold_on = 2025-05-03`, the frame captures transactions from **05-01 through 05-03**, because the temporal boundary runs from 05-03 minus two days (05-01) up through the current row's peer group.

In North, at transaction `4` or `5`:

```text
05-01: 100 + 200
05-02: 50
05-03: NULL + 150
Total = 500
```

At transaction `7` on 05-05, the window spans 05-03–05-05:

```text
05-03: NULL + 150
05-04: no paid transactions in North
05-05: 100
Total = 250
```

A `RANGE` frame operates on **time values**, not a fixed count of three rows. It can cover 0, 1, 2, or many transactions per day.

**DBMS note:** `RANGE` frame syntax with `INTERVAL` varies across engines; this example uses PostgreSQL. Casting `sold_on::timestamp` makes the sort column a timestamp type compatible with `INTERVAL` offsets.

### 12.3. GROUPS: two consecutive date groups present in the data

`GROUPS` is supported in PostgreSQL. Example:

```sql
SELECT
    sale_id,
    sold_on,
    region,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS current_and_previous_date_group
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

Rows sharing the same `sold_on` form one **peer group**.

In North on 05-03:

- Current peer group (05-03): `NULL` and 150.
- Previous peer group (05-02): 50.
- Sum of both groups: **200**.

In North on 05-05:

- Current group: 100.
- Immediately preceding date group with paid data: 05-03 with 150 and `NULL`.
- Sum: **250**.

`GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` selects **two distinct date groups occurring in the data**, not necessarily two consecutive calendar days. If days are skipped, the previous group can be several days earlier.

### 12.4. Comparing all three results side by side

At North transaction `5` on 05-03, over paid data:

| Frame | Rows/events included | `SUM(amount)` |
| --- | --- | ---: |
| `ROWS 2 PRECEDING` by date + ID | IDs 3, 4, 5 | 200 |
| `RANGE INTERVAL '2 days' PRECEDING` | All transactions 05-01–05-03 | 500 |
| `GROUPS 1 PRECEDING` by date | All transactions on 05-02 and 05-03 | 200 |

Two frames may happen to produce the same number on a particular day while having completely different meanings. Choose based on whether the requirement counts **rows**, **calendar interval**, or **peer groups**.

## 13. Expanding frames, future-looking frames, and empty frames

General frame syntax in PostgreSQL:

```sql
ROWS BETWEEN <start_bound> AND <end_bound>
```

Common bounds:

| Bound | Meaning |
| --- | --- |
| `UNBOUNDED PRECEDING` | Start of partition |
| `N PRECEDING` | N rows/groups/units prior, depending on frame mode |
| `CURRENT ROW` | Current row; involves peer groups for `RANGE`/`GROUPS` |
| `N FOLLOWING` | N rows/groups/units after |
| `UNBOUNDED FOLLOWING` | End of partition |

### 13.1. Symmetric window including before and after

Example computing the average of the **previous row, current row, and next row**:

```sql
AVG(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
)
```

At the start or end of a partition, the frame is clipped to the actual partition boundaries. No out-of-bounds synthetic rows are added.

This pattern is useful for smoothing series, though it **incorporates data from future rows**. If a report means "as of this point in time" and must never peek at future events, restrict frames to `PRECEDING` and `CURRENT ROW`.

### 13.2. Sum from current row to end of partition

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
)
```

For North:

- Transaction 1: remaining sum including itself = **600**.
- Transaction 2: **500**.
- Transaction 3: **300**.
- Transaction 4: **250** (ignoring its own `NULL` amount).
- Transaction 5: **250**.
- Transaction 7: **100**.

This is a **partition tail** sum, not a running total from the start.

### 13.3. Empty frames and all-NULL frames

`COUNT(*)`, `SUM`, and `AVG` behave differently on an empty frame:

- `COUNT(*)` on an empty frame returns **0**.
- `COUNT(amount)` on an empty frame returns **0**.
- `SUM(amount)` on an empty frame returns **NULL**.
- `AVG(amount)` on an empty frame returns **NULL**.

A frame **containing rows where every `amount IS NULL`** also yields `COUNT(amount)=0`, `SUM(amount)=NULL`, and `AVG(amount)=NULL`, even though `COUNT(*)` is greater than 0.

Standalone example:

```sql
WITH values_example(n, amount) AS (
    VALUES
        (1, NULL::numeric),
        (2, NULL::numeric)
)
SELECT
    n,
    COUNT(*) OVER (
        ORDER BY n
        ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING
    ) AS rows_before,
    SUM(amount) OVER (
        ORDER BY n
        ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING
    ) AS sum_before
FROM values_example
ORDER BY n;
```

Result:

| `n` | `rows_before` | `sum_before` |
| ---: | ---: | --- |
| 1 | 0 | `NULL` |
| 2 | 1 | `NULL` |

On row 1, the frame has no preceding row. On row 2, the frame contains row 1, whose amount is `NULL`. Both yield `sum_before = NULL`, while `rows_before` distinguishes them.

**Never replace every empty/unknown `SUM` with 0 automatically** without clarifying the business meaning of missing data.

## 14. Multiple PARTITION BY columns: finer-grained partitions

We can partition by **region and salesperson**:

```sql
SELECT
    sale_id,
    region,
    salesperson,
    amount,
    SUM(amount) OVER (
        PARTITION BY region, salesperson
    ) AS salesperson_revenue,
    COUNT(*) OVER (
        PARTITION BY region, salesperson
    ) AS salesperson_paid_rows,
    COUNT(amount) OVER (
        PARTITION BY region, salesperson
    ) AS salesperson_known_amount_rows
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, salesperson, sale_id;
```

Partition-level summary:

| Region | Salesperson | Paid revenue | Paid rows | Known amounts |
| --- | --- | ---: | ---: | ---: |
| North | An | 300 | 3 | 3 |
| North | Binh | 300 | 3 | 2 |
| South | Chi | 220 | 3 | 3 |
| South | Dung | 280 | 4 | 3 |

An's 300 in North comes from IDs `1,3,5`. Binh's 300 in North comes from IDs `2,4,7`, where ID 4 is `NULL`, so only two values were summed.

### 14.1. PARTITION BY does not produce summary rows

The query above still returns **13 paid rows**, not four grouped rows like `GROUP BY region, salesperson`. The figures in the table above are **repeated across every row in each partition**.

If you want a summary table with one row per salesperson/region, use `GROUP BY`. If you want transaction details alongside salesperson KPIs, use window aggregates.

### 14.2. NULL in partition keys

If a `region` or `salesperson` column is nullable, rows sharing the same partition key values under partitioning rules (including corresponding `NULL` values) are grouped into the same partition.

Do not confuse `PARTITION BY region` with `WHERE region = NULL` — `= NULL` in SQL does not find rows missing a region. To filter missing values, use `IS NULL`. In our sample dataset, both `region` and `salesperson` are declared `NOT NULL` so the main examples focus on `NULL` in `amount`.

## 15. Calculating transaction share of overall revenue

Because window aggregates preserve each row, you can include total system revenue directly in percentage calculations.

```sql
SELECT
    sale_id,
    region,
    amount,
    SUM(amount) OVER () AS overall_revenue,
    ROUND(
        100 * amount
        / NULLIF(SUM(amount) OVER (), 0),
        2
    ) AS pct_of_overall_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sale_id;
```

Examples:

- Transaction 1: `100 / 1100 × 100 ≈ 9.09%`.
- Transaction 2: `200 / 1100 × 100 ≈ 18.18%`.
- Transaction 8: `80 / 1100 × 100 ≈ 7.27%`.
- Transactions 4 and 15 have `amount = NULL`, so their share is `NULL`, not an assumed 0.

`NULLIF(total, 0)` prevents division by zero if total revenue is 0. If the denominator is `NULL` because no amounts are known, the percentage result is also `NULL`.

### 15.1. Share within region

```sql
SELECT
    sale_id,
    region,
    amount,
    ROUND(
        100 * amount
        / NULLIF(
            SUM(amount) OVER (PARTITION BY region),
            0
        ),
        2
    ) AS pct_within_region
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sale_id;
```

For transaction 1, `100/600 × 100 ≈ 16.67%` of North. Transaction 8 is `80/500 × 100 = 16%` of South.

### 15.2. Never sum group-level shares repeated across rows

If you compute:

```sql
SUM(amount) OVER (PARTITION BY region) AS region_revenue
```

and take `region_revenue / overall_revenue`, North's **54.55%** repeats on all six North transactions. Never sum those six repeated percentages to claim "total share".

A group-level metric repeated on detail rows is purely **contextual information per row**. If you want one row per region, aggregate with `GROUP BY` first and compute shares at the group level.

## 16. Combining GROUP BY with window aggregates: two-level aggregation

Window aggregates can also run **on top of `GROUP BY` results**.

Requirement: "One row per region, showing region revenue and its percentage of overall revenue."

```sql
SELECT
    region,
    COUNT(*) AS paid_rows,
    COUNT(amount) AS known_amount_rows,
    SUM(amount) AS region_revenue,
    SUM(SUM(amount)) OVER () AS overall_revenue,
    ROUND(
        100 * SUM(amount)
        / NULLIF(SUM(SUM(amount)) OVER (), 0),
        2
    ) AS pct_of_overall_revenue
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
ORDER BY region;
```

Result:

| `region` | `paid_rows` | `known_amount_rows` | `region_revenue` | `overall_revenue` | `pct_of_overall_revenue` |
| --- | ---: | ---: | ---: | ---: | ---: |
| North | 6 | 5 | 600 | 1100 | 54.55 |
| South | 7 | 6 | 500 | 1100 | 45.45 |

### 16.1. Why write SUM(SUM(amount)) OVER()?

There are two levels:

1. Inner `SUM(amount)` aggregates each region per `GROUP BY region`.
2. Outer `SUM( ... ) OVER ()` sums those regional revenues **across the grouped region rows**.

```text
13 paid transactions
      │
      └── GROUP BY region, SUM(amount)
               │
               ├── North: 600
               └── South: 500
                       │
            SUM(SUM(amount)) OVER ()
                       │
                 600 + 500 = 1100
```

Do not confuse this with `SUM(amount) OVER ()` in the same `GROUP BY region` query block. After `GROUP BY`, the raw `amount` column can no longer be referenced unaggregated unless it is in the grouping key.

### 16.2. COUNT(*) OVER() after GROUP BY counts groups, not transactions

```sql
SELECT
    region,
    COUNT(*) AS transactions_in_region,
    COUNT(*) OVER () AS group_rows_in_result,
    SUM(COUNT(*)) OVER () AS all_paid_transactions
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
ORDER BY region;
```

Result:

| `region` | `transactions_in_region` | `group_rows_in_result` | `all_paid_transactions` |
| --- | ---: | ---: | ---: |
| North | 6 | 2 | 13 |
| South | 7 | 2 | 13 |

Because window functions process the **already-grouped rows**, `COUNT(*) OVER()` here counts **two group rows**, not the 13 raw transactions.

To get the total paid transaction count, use `SUM(COUNT(*)) OVER()`, which sums the per-group counts.

### 16.3. AVG of group totals is not AVG of transactions

Given two group rows with revenues 600 and 500:

```sql
AVG(SUM(amount)) OVER ()
```

is the **average revenue per region = (600+500)/2 = 550**.

It is **not** the average `amount` per transaction, which is **1100/11 = 100** after skipping the two `NULL`s.

To get the overall known-amount average across groups inside a `GROUP BY` query, write:

```sql
SELECT
    region,
    SUM(amount) AS region_revenue,
    COUNT(amount) AS region_known_amounts,
    SUM(SUM(amount)) OVER ()
      / NULLIF(SUM(COUNT(amount)) OVER (), 0)
      AS overall_known_amount_average
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
ORDER BY region;
```

Each row returns `overall_known_amount_average = 100`.

This follows the **weighted average** principle: never take a simple unweighted average of two regional `AVG` values when each region has a different observation count.

## 17. Running totals after daily aggregation

A sales record does not necessarily correspond one-to-one with a day. If you want **daily cumulative revenue** and a **three-active-day moving average**, first collapse the data to **one row per region–day**.

```sql
WITH daily_paid AS (
    SELECT
        region,
        sold_on,
        COUNT(*) AS paid_rows,
        COUNT(amount) AS known_amount_rows,
        SUM(amount) AS day_revenue
    FROM demo_sales_window
    WHERE status = 'paid'
    GROUP BY region, sold_on
)
SELECT
    region,
    sold_on,
    paid_rows,
    known_amount_rows,
    day_revenue,
    SUM(day_revenue) OVER (
        PARTITION BY region
        ORDER BY sold_on
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_daily_revenue,
    ROUND(
        AVG(day_revenue) OVER (
            PARTITION BY region
            ORDER BY sold_on
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS avg_last_3_active_days
FROM daily_paid
ORDER BY region, sold_on;
```

### 17.1. North results

| `sold_on` | Paid rows | Daily revenue | Cumulative by day | AVG of at most 3 latest paid days |
| --- | ---: | ---: | ---: | ---: |
| 2025-05-01 | 2 | 300 | 300 | 300.00 |
| 2025-05-02 | 1 | 50 | 350 | 175.00 |
| 2025-05-03 | 2 | 150 | 500 | 166.67 |
| 2025-05-05 | 1 | 100 | 600 | 100.00 |

On 05-03, the average of the three **daily revenues** is:

```text
(300 + 50 + 150) / 3 = 166.666...
```

On 05-05, the last three days **with paid transactions** are 05-02, 05-03, and 05-05:

```text
(50 + 150 + 100) / 3 = 100
```

05-04 had no paid rows in North, so it **does not appear** in `daily_paid` and occupies no slot in the frame.

### 17.2. "Three active days" vs "three calendar days"

If the true requirement is the average of the **last three calendar days**, including days with no transactions, generate a calendar series and left-join the aggregated data.

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` over `daily_paid` picks **three populated daily rows** without inserting missing dates.

In PostgreSQL, you can use `generate_series` to build the calendar:

```sql
WITH calendar AS (
    SELECT gs::date AS sold_on
    FROM generate_series(
        TIMESTAMP '2025-05-01',
        TIMESTAMP '2025-05-05',
        INTERVAL '1 day'
    ) AS gs
),
north_daily AS (
    SELECT
        sold_on,
        SUM(amount) AS day_revenue
    FROM demo_sales_window
    WHERE status = 'paid'
      AND region = 'North'
    GROUP BY sold_on
),
completed_days AS (
    SELECT
        c.sold_on,
        COALESCE(n.day_revenue, 0::numeric) AS day_revenue
    FROM calendar AS c
    LEFT JOIN north_daily AS n
      ON n.sold_on = c.sold_on
)
SELECT
    sold_on,
    day_revenue,
    ROUND(
        AVG(day_revenue) OVER (
            ORDER BY sold_on
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS avg_last_3_calendar_days
FROM completed_days
ORDER BY sold_on;
```

On 05-05, the three calendar days are 05-03, 05-04, and 05-05, so:

```text
(150 + 0 + 100) / 3 = 83.33
```

Here `COALESCE(day_revenue, 0)` **explicitly defines days with zero paid transactions as 0 revenue**. On days that do have paid rows whose amounts are all unknown (like South on 05-07), `SUM(amount)` is also `NULL`; whether to convert that to 0 is a separate data rule to clarify before applying broadly.

## 18. WHERE filters before the window; FILTER only filters an aggregate's input

This distinction matters greatly when a report must **display all statuses** while **summing only paid transactions**.

### 18.1. WHERE removes rows from every window function's input

```sql
SELECT
    sale_id,
    region,
    status,
    SUM(amount) OVER (
        PARTITION BY region
    ) AS region_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sale_id;
```

The output contains only the 13 paid rows; pending `6` and cancelled `12` **are absent**. Every window sees only rows surviving `WHERE`.

### 18.2. FILTER keeps all rows while summing only matching values

PostgreSQL supports `FILTER (WHERE ...)` on window aggregate functions:

```sql
SELECT
    sale_id,
    region,
    status,
    amount,
    SUM(amount) FILTER (
        WHERE status = 'paid'
    ) OVER (
        PARTITION BY region
    ) AS paid_revenue_in_region,
    COUNT(*) FILTER (
        WHERE status = 'paid'
    ) OVER (
        PARTITION BY region
    ) AS paid_rows_in_region
FROM demo_sales_window
ORDER BY region, sale_id;
```

This query returns **all 15 rows**, including pending and cancelled, while feeding only paid rows into the filtered `SUM` and `COUNT`.

- Every North row, including pending `6`, sees `paid_revenue_in_region = 600` and `paid_rows_in_region = 6`.
- Every South row, including cancelled `12`, sees `paid_revenue_in_region = 500` and `paid_rows_in_region = 7`.

### 18.3. FILTER with a running total

```sql
SELECT
    sale_id,
    sold_on,
    region,
    status,
    amount,
    SUM(amount) FILTER (
        WHERE status = 'paid'
    ) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_paid_revenue
FROM demo_sales_window
ORDER BY region, sold_on, sale_id;
```

In North:

- After paid transaction `5`, the running total is 500.
- At pending transaction `6`, the total **stays 500** because its amount of 90 is excluded.
- After paid transaction `7`, the total rises to 600.

However, pending transaction `6` still **occupies a slot** in the `ROWS` frame. With a sliding window like "last three rows", keeping non-paid rows in the frame yields different results from filtering `WHERE status='paid'` first and taking three rows. Distinguish **last three source rows, summing paid only** from **last three paid transactions**.

### 18.4. If the DBMS does not support FILTER

You can write conditional aggregation using `CASE`:

```sql
SUM(
    CASE WHEN status = 'paid'
         THEN amount
         ELSE NULL
    END
) OVER (PARTITION BY region)
```

For counting paid rows:

```sql
SUM(
    CASE WHEN status = 'paid'
         THEN 1
         ELSE 0
    END
) OVER (PARTITION BY region)
```

For any partition with at least one row, summing `CASE` 1/0 equals the count of paid rows in that partition. `COUNT(CASE WHEN status = 'paid' THEN 1 END) OVER (...)` is another common idiom. If you write `SUM(CASE ... THEN amount ELSE 0 END)`, note that the `0` fallback alters semantics for groups with no known amounts compared to `SUM` returning `NULL`.

## 19. At which stage of a query are window functions evaluated?

Logically, window functions are evaluated over the rows remaining **after `FROM`, `WHERE`, `GROUP BY`, and `HAVING`** at that query level. They may appear in `SELECT` and `ORDER BY` of that level; they cannot be placed directly in same-level `WHERE`/`GROUP BY`/`HAVING`.

### 19.1. Wrong: putting SUM OVER directly in WHERE

```sql
-- INTENTIONALLY INVALID in PostgreSQL:
SELECT
    sale_id,
    amount
FROM demo_sales_window
WHERE SUM(amount) OVER (
    PARTITION BY region
) > 550;
```

`WHERE` filters rows before the window stage, so window expressions cannot be used there.

### 19.2. Right: using a CTE or subquery

```sql
WITH paid_with_region_total AS (
    SELECT
        sale_id,
        region,
        amount,
        SUM(amount) OVER (
            PARTITION BY region
        ) AS region_revenue
    FROM demo_sales_window
    WHERE status = 'paid'
)
SELECT sale_id, region, amount, region_revenue
FROM paid_with_region_total
WHERE region_revenue > 550
ORDER BY sale_id;
```

The result is **North's six transactions**; South is filtered out because its region total of 500 does not exceed 550.

This structure also keeps reasoning clear:

1. Compute region totals across the **full paid set**.
2. In the outer query, filter rows whose region total exceeds 550.

### 19.3. HAVING changes which groups the window sees

```sql
SELECT
    region,
    SUM(amount) AS region_revenue,
    SUM(SUM(amount)) OVER () AS total_of_visible_groups
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
HAVING SUM(amount) > 500
ORDER BY region;
```

After `HAVING`, only North (600) remains, because South's 500 was eliminated. `SUM(SUM(amount)) OVER ()` now returns **600**, not 1100, because the window aggregate sees only the surviving group rows.

If business logic needs **share across all regions** before hiding smaller regions, compute over all groups in a CTE first, then filter in the outer query. Placing `HAVING` or `WHERE` can change a **KPI's denominator**.

### 19.4. LIMIT does not turn COUNT(*) OVER() into page row count

```sql
SELECT
    sale_id,
    region,
    amount,
    COUNT(*) OVER () AS total_paid_rows
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY sale_id
LIMIT 5;
```

The output has only **5 rows**, yet `total_paid_rows` on every row equals **13**. The window evaluated over all 13 paid rows before the final `LIMIT` truncated display rows.

This is a convenient way to return a paginated list alongside total post-filter row count. Note, however, that if an `OFFSET` goes past the end and returns **0 rows**, no row is returned to carry `total_paid_rows`; an application may need a separate count query in that case.

## 20. Naming repeated window specifications with WINDOW

When `SUM`, `AVG`, and `COUNT` share the exact same partition, order, and frame, repeating the window specification makes queries verbose and error-prone.

PostgreSQL supports the `WINDOW` clause:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER running_rows AS running_sum,
    ROUND(
        AVG(amount) OVER running_rows,
        2
    ) AS running_avg,
    COUNT(*) OVER running_rows AS running_row_count,
    COUNT(amount) OVER running_rows AS running_known_count
FROM demo_sales_window
WHERE status = 'paid'
WINDOW running_rows AS (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
ORDER BY region, sold_on, sale_id;
```

`running_rows` is a window name, **not a table name**. All four window aggregates share one specification.

### 20.1. Why is WINDOW useful?

- One glance tells you which frame all metrics use.
- Prevents accidentally writing `ORDER BY sold_on` on one metric and `ORDER BY sold_on, sale_id` on another.
- Makes comparing `SUM`, `AVG`, and `COUNT` over the exact same row set straightforward.
- Reduces maintenance cost on long SQL queries.

While `WINDOW` can help optimizers recognize compatible windows, it is **not a guarantee that every DBMS computes it once or always runs faster**. Inspect the actual execution plan.

## 21. ORDER BY inside OVER does not guarantee display order

The two `ORDER BY` clauses serve distinct roles:

```sql
SELECT
    sale_id,
    region,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region DESC, sold_on DESC, sale_id DESC;
```

- `ORDER BY sold_on, sale_id` **inside `OVER`** defines the accumulation order: earliest to latest transaction.
- `ORDER BY region DESC, sold_on DESC, sale_id DESC` **at the end** defines how rows are **finally presented**: region and date descending.

Thus, a UI can show the newest transactions first while every row still carries its chronological ascending running total.

If the outer `ORDER BY` is omitted, SQL makes no guarantee about output order, even when windows contain `ORDER BY`.

## 22. Common errors with SUM, AVG, and COUNT over windows

| Error-prone pattern or reasoning | Why it is wrong or confusing | How to clarify |
| --- | --- | --- |
| Assuming `OVER (PARTITION BY region)` drops rows | Confuses window aggregates with `GROUP BY` | Windows keep every row; `GROUP BY` collapses rows |
| Adding `ORDER BY` to `OVER` without checking the frame | Default frame can turn a full-partition sum into a running total | Specify `ROWS ...` or `UNBOUNDED FOLLOWING` explicitly |
| `ORDER BY sold_on` with multiple same-day transactions | Peers give `RANGE` and `ROWS` different meanings | Decide between date-level vs row-by-row policy |
| Interpreting `ROWS 2 PRECEDING` as two days ago | `ROWS` counts rows, not days | Use `RANGE` on date intervals or a daily summary table |
| Assuming `AVG(amount) = SUM(amount) / COUNT(*)` | False when `amount` contains `NULL` | Use `COUNT(amount)` or `AVG(amount)` directly |
| Using `COUNT(amount)` to count all transactions | Skips transactions where `amount` is `NULL` | Use `COUNT(*)` |
| Using `COALESCE(amount, 0)` without a business rule | Turns missing data into zero | Use only when confirmed by business logic |
| Using `COUNT(*) OVER()` after `GROUP BY` to count raw transactions | It counts **group rows** | Use `SUM(COUNT(*)) OVER()` or compute at raw grain |
| Using `AVG(SUM(amount)) OVER()` for transaction average | That is the average of group totals | Divide total sum by total known-amount count |
| Filtering `WHERE status='paid'` while still needing pending rows | `WHERE` removes rows before windowing | Use `FILTER`/`CASE` inside the aggregate |
| Filtering a window aggregate directly in `WHERE` | Disallowed at same query level in PostgreSQL | Compute in a CTE, filter in the outer query |
| Using `HAVING` to drop groups before computing shares of total | Denominator reflects only surviving groups | Compute across all groups first, filter later |
| Assuming `ORDER BY` inside `OVER` sorts the output | It governs window calculation order | Add an outermost `ORDER BY` |
| Assuming the last three rows always have three known amounts | Frames can contain `NULL`s | Compare `COUNT(*)` and `COUNT(amount)` |
| Writing `COUNT(DISTINCT col) OVER (...)` in PostgreSQL | Not directly supported | Aggregate distinct values first, then `JOIN` |
| Summing repeated regional totals across detail rows | Counts the same region total multiple times | Pick the right aggregation grain before summing |
| Using `LIMIT`/`OFFSET` expecting it to restrict window input | Outer `LIMIT` runs after windows | Wrap limited rows in a CTE if truly wanting page-only windows |
| Running totals without a tiebreaker sort key | Ties yield non-deterministic per-row values | End `ORDER BY` with a unique key when needed |

## 23. Performance and index selection

Window aggregates typically require **partitioning**, possibly **sorting**, and managing frames of related rows. Cost depends on data volume, partition count, partition sizes, number of windows, and frame types.

### 23.1. Index aligned with PARTITION BY and ORDER BY

The running total query:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue
FROM demo_sales_window
WHERE status = 'paid';
```

can benefit from an index supporting both ordering and filtering, e.g. in PostgreSQL:

```sql
CREATE INDEX idx_demo_sales_window_paid_order
ON demo_sales_window (region, sold_on, sale_id)
INCLUDE (amount)
WHERE status = 'paid';
```

This partial covering index stores paid rows ordered by `region, sold_on, sale_id`, carrying `amount` as an `INCLUDE` payload column rather than a sort key.

**Yet there is no guarantee the database will use the index.** On a table with a dozen rows, a sequential scan plus sort is cheaper. Even with huge partitions or complex frames, significant window processing work may still remain after reading the index.

### 23.2. EXPLAIN and WindowAgg

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS moving_sum
FROM demo_sales_window
WHERE status = 'paid';
```

In PostgreSQL, plans can show `WindowAgg` nodes alongside scan/sort nodes. `EXPLAIN ANALYZE` **actually executes** the query to gather runtime statistics. Our example here only reads temporary data.

Inspect row counts flowing through the window, partition counts, sort/I/O, timing, and memory. Never conclude that a `ROWS` frame is always faster than a `RANGE` frame across every dataset or DBMS version.

### 23.3. Multiple windows with different orderings

If a single query contains both:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
)
```

and:

```sql
SUM(amount) OVER (
    PARTITION BY salesperson
    ORDER BY amount DESC
)
```

the two specifications require completely different partitioning and sorting. The database may perform multiple sort/window passes.

Avoid piling on extra window functions just because they "don't drop rows"; every metric should justify its business value and execution cost.

### 23.4. Restrict input data when appropriate

If a dashboard only displays May 2025 paid revenue, `WHERE` can shrink the rows entering the window:

```sql
WHERE status = 'paid'
  AND sold_on >= DATE '2025-05-01'
  AND sold_on <  DATE '2025-06-01'
```

However, if you only want to **display May while computing a year-to-date running total**, do not filter out prior months **before computing the running sum**. Compute from the start of the year in a CTE, then filter display dates at the outer level.

Filter placement affects **both semantics and performance**.

## 24. Differences across SQL database systems

`SUM(...) OVER (...)`, `AVG(...) OVER (...)`, and `COUNT(...) OVER (...)` are core constructs of analytical SQL, yet feature limits and frame syntax vary across DBMSs.

| DBMS | General support | Points to watch |
| --- | --- | --- |
| **PostgreSQL** | Window aggregates, `PARTITION BY`, `ORDER BY`, `ROWS`, `RANGE`, `GROUPS`, `FILTER` | Main example engine; does not support `COUNT(DISTINCT ...) OVER (...)` directly |
| **SQL Server** | `SUM`/`AVG`/`COUNT` with `OVER`; `PARTITION BY`, `ORDER BY`, and supported frames | Check `RANGE` limits; no PostgreSQL-style `FILTER (WHERE ...)`; use `CASE` instead |
| **MySQL 8.0+** | Supports window aggregates and multiple frame modes | Check `RANGE` offset syntax/limits and function support in your version; `FILTER` is not standard MySQL syntax |
| **Oracle Database** | Analytic `SUM`/`AVG`/`COUNT` and Oracle-syntax frames | Has specific rules for `RANGE`/`ROWS`, peers, and expression restrictions |
| **SQLite 3.25.0+** | Supports window functions, with additions in later versions | Check exact version for `GROUPS`/`FILTER` and extended features |
| **BigQuery** | Analytic aggregates with `OVER`; supports `QUALIFY` in many scenarios | Frame/time-offset syntax differs from PostgreSQL; `QUALIFY` filters window results in the same query block |

### 24.1. Do not assume default frames when switching DBMSs

Even when two engines both accept:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on
)
```

verify default frame rules on the target engine, especially when **dates can tie**. To keep code portable and readable, specify the frame explicitly when needing **row-by-row** or **whole-partition** evaluation.

### 24.2. Converting FILTER to CASE

A `FILTER` expression:

```sql
SUM(amount) FILTER (
    WHERE status = 'paid'
) OVER (PARTITION BY region)
```

can be written portably with `CASE` across most engines:

```sql
SUM(
    CASE WHEN status = 'paid' THEN amount END
) OVER (PARTITION BY region)
```

For non-paid rows, `CASE` without `ELSE` evaluates to `NULL`, which `SUM` ignores. Check data types and `NULL` handling in your target DBMS for edge cases.

### 24.3. PostgreSQL does not support standard QUALIFY

In PostgreSQL, filtering by `running_sum` or `region_total` typically requires a CTE or subquery. Some analytical engines offer `QUALIFY` for brevity, but never copy `QUALIFY` into PostgreSQL without checking.

## 25. Practice exercises and answers

The exercises below use `demo_sales_window` from Section 2. Predict results from the paid table by hand before running the SQL.

### Exercise 1 — Regional revenue on every transaction

```sql
SELECT
    sale_id,
    region,
    SUM(amount) OVER (
        PARTITION BY region
    ) AS region_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sale_id;
```

**Answer:** North = 600 across all six North rows; South = 500 across all seven South rows. Total remains 13 rows rather than collapsing to two rows like `GROUP BY`.

### Exercise 2 — Global paid sum and average

```sql
SELECT
    sale_id,
    SUM(amount) OVER () AS all_revenue,
    AVG(amount) OVER () AS all_average
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY sale_id;
```

**Answer:** Every row carries `all_revenue = 1100` and `all_average = 100`. The two `NULL` amounts are ignored by both `SUM` and `AVG`.

### Exercise 3 — Row count vs amount count

```sql
SELECT
    region,
    COUNT(*) OVER (PARTITION BY region) AS n_rows,
    COUNT(amount) OVER (PARTITION BY region) AS n_known
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sale_id;
```

**Answer:** North has `n_rows=6`, `n_known=5`; South has `n_rows=7`, `n_known=6`.

### Exercise 4 — North's running total at sale_id = 5

Query:

```sql
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue
FROM demo_sales_window
WHERE status = 'paid'
ORDER BY region, sold_on, sale_id;
```

**Answer:** At North `sale_id=5`, running total = `100+200+50+150 = 500`. Transaction 4 has `NULL`, so it adds nothing to the sum.

### Exercise 5 — Running COUNT at North transaction 4

With the same cumulative frame:

```sql
COUNT(*) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

and the corresponding `COUNT(amount)`, what are their values?

**Answer:** `COUNT(*)=4`, `COUNT(amount)=3`, because transaction 4 has `NULL`.

### Exercise 6 — What does default RANGE do on same-date transactions?

```sql
SELECT
    sale_id,
    sold_on,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
    ) AS running_by_date
FROM demo_sales_window
WHERE status = 'paid'
  AND region = 'North'
ORDER BY sold_on, sale_id;
```

**Answer:** IDs 1 and 2 on 05-01 both show `300`; IDs 4 and 5 on 05-03 both show `500`. This is the peer-group behavior of PostgreSQL's default `RANGE` frame.

### Exercise 7 — Moving average of last three rows at sale_id = 4

```sql
AVG(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

**Answer:** The frame contains amounts `[200,50,NULL]`, so `AVG = (200+50)/2 = 125`. The frame's `COUNT(*)` is 3, and `COUNT(amount)` is 2.

### Exercise 8 — Moving average of last three rows at sale_id = 7

**Answer:** North's frame contains `[NULL,150,100]`, so `AVG = 125` and `SUM = 250`; there are three rows with two non-`NULL` amounts.

### Exercise 9 — Three calendar days in North on 05-03

With:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on::timestamp
    RANGE BETWEEN INTERVAL '2 days' PRECEDING
              AND CURRENT ROW
)
```

what is the value at `sale_id=5`?

**Answer:** 500. The 05-01–05-03 window spans amounts 100, 200, 50, `NULL`, 150. This is not the sum of the last three rows, which is 200.

### Exercise 10 — COUNT(*) OVER() in a GROUP BY query

```sql
SELECT
    region,
    COUNT(*) AS paid_count,
    COUNT(*) OVER () AS groups_count,
    SUM(COUNT(*)) OVER () AS total_paid_count
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
ORDER BY region;
```

**Answer:** `groups_count=2` on both region rows; `total_paid_count=13`; `paid_count` is 6 for North and 7 for South.

### Exercise 11 — Two regional shares

```sql
SELECT
    region,
    SUM(amount) AS revenue,
    ROUND(
        100 * SUM(amount)
        / NULLIF(SUM(SUM(amount)) OVER (), 0),
        2
    ) AS pct
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region
ORDER BY region;
```

**Answer:** North `54.55%`; South `45.45%`, since total paid revenue = 1100.

### Exercise 12 — Filtering after computing SUM OVER

Requirement: keep transactions belonging to regions whose paid revenue is **greater than 550**. Correct query:

```sql
WITH totals AS (
    SELECT
        sale_id,
        region,
        SUM(amount) OVER (
            PARTITION BY region
        ) AS region_total
    FROM demo_sales_window
    WHERE status = 'paid'
)
SELECT sale_id, region, region_total
FROM totals
WHERE region_total > 550
ORDER BY sale_id;
```

**Answer:** Only North's six transactions. Do not place `SUM(...) OVER (...)` directly inside the inner query's `WHERE`.

### Exercise 13 — Summing paid while keeping pending/cancelled rows

```sql
SELECT
    sale_id,
    status,
    region,
    SUM(amount) FILTER (
        WHERE status = 'paid'
    ) OVER (
        PARTITION BY region
    ) AS region_paid_revenue
FROM demo_sales_window
ORDER BY region, sale_id;
```

**Answer:** Returns **15 rows**, including pending ID 6 and cancelled ID 12. Regional paid revenue remains 600 in North and 500 in South.

### Exercise 14 — Active-day moving AVG vs calendar-day moving AVG

North's `daily_paid` set has daily revenues:

```text
05-01 = 300
05-02 = 50
05-03 = 150
05-05 = 100
```

Find the average of the last three **paid days** at 05-05 and the last three **calendar days** when 05-04 is filled with 0.

**Answer:** Last three paid days: `(50+150+100)/3 = 100`. Last three calendar days 05-03–05-05: `(150+0+100)/3 = 83.33`.

### Exercise 15 — Why does GROUP BY followed by AVG(SUM(amount)) yield 550?

Explain:

```sql
SELECT
    region,
    AVG(SUM(amount)) OVER () AS avg_region_revenue
FROM demo_sales_window
WHERE status = 'paid'
GROUP BY region;
```

**Answer:** After `GROUP BY`, there are two regional revenue rows: North 600 and South 500. The outer `AVG` averages **the two regional totals**: 550. It does not compute the average amount of the 11 transactions with amounts (100).

### Exercise 16 — Difference between filtering rows vs filtering the aggregate

Do these two statements always produce the same result for "last three paid transactions"?

**Query A:** `WHERE status='paid'`, then `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`.

**Query B:** Keep all statuses, then `SUM(amount) FILTER(WHERE status='paid') OVER(...ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`.

**Answer:** No. Query A selects the last **three paid rows**; Query B selects the last **three rows regardless of status**, then sums only the paid ones among those three. Pending/cancelled rows occupy slots inside Query B's frame.

### Exercise 17 — An all-NULL frame

```sql
WITH t(n, amount) AS (
    VALUES (1, NULL::numeric), (2, NULL::numeric)
)
SELECT
    n,
    COUNT(*) OVER (
        ORDER BY n ROWS BETWEEN UNBOUNDED PRECEDING
                            AND CURRENT ROW
    ) AS rows_seen,
    COUNT(amount) OVER (
        ORDER BY n ROWS BETWEEN UNBOUNDED PRECEDING
                            AND CURRENT ROW
    ) AS known_values,
    SUM(amount) OVER (
        ORDER BY n ROWS BETWEEN UNBOUNDED PRECEDING
                            AND CURRENT ROW
    ) AS total
FROM t
ORDER BY n;
```

**Answer:** Row 1: `rows_seen=1`, `known_values=0`, `total=NULL`. Row 2: `rows_seen=2`, `known_values=0`, `total=NULL`. `SUM` does not convert `NULL` to 0.

### Exercise 18 — Choosing frames for three requirements

Pick the appropriate construct:

1. Paid total of **all transactions in the same region**, independent of date.
2. Paid total **from the first transaction up to the current transaction** in the region.
3. Average amount of **at most the last three paid transactions** in the region.

**Suggested answer:**

```sql
-- (1) Full partition:
SUM(amount) OVER (
    PARTITION BY region
)

-- (2) Row-by-row running total:
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)

-- (3) Average of last three rows:
AVG(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

Place `WHERE status='paid'` on the enclosing query appropriately if calculating strictly over the paid set.

## 26. Workflow for choosing SUM, AVG, and COUNT over windows

When asked for an aggregate metric while keeping detail rows, answer these questions in order:

1. **What does one result row represent?** A transaction, a day, a customer, or a region? Pick the right grain before computing.
2. **Must every row be preserved?** If yes, consider window aggregates; if only one row per group is needed, `GROUP BY` is often clearer.
3. **Which metric is needed?** Sum of values → `SUM`; average of known values → `AVG`; row count → `COUNT(*)`; non-`NULL` value count → `COUNT(column)`.
4. **How should rows be partitioned?** Whole table with `OVER()`, by `region`, or by `region, salesperson`?
5. **Is ordering involved?** For running or sliding metrics, define `ORDER BY` inside `OVER`; add a tiebreaker when per-row reproducibility matters.
6. **What is the exact frame?** Whole partition, start-to-current, three rows, three calendar days, or two active date groups?
7. **Can `ORDER BY` keys tie?** Check peers and differences between `ROWS`, `RANGE`, and `GROUPS`.
8. **What is the `NULL` handling policy?** `SUM`/`AVG` ignore missing values while `COUNT(*)` counts rows; never silently convert missing values to 0.
9. **What are `WHERE`, `HAVING`, and `FILTER` removing?** Pre-window filters change input rows; `FILTER` only restricts which rows feed one aggregate.
10. **Is there a `GROUP BY` before the window?** Then the window sees grouped rows; `COUNT(*) OVER()` counts groups, and `SUM(SUM(...)) OVER()` sums group totals.
11. **Do you need to filter on the window output?** In PostgreSQL, compute in a CTE/subquery and filter in the outer query.
12. **Does the output need a display order or pagination?** Add an outer `ORDER BY`; do not confuse it with `ORDER BY` inside `OVER`.
13. **Does the DBMS support the exact syntax?** Verify `RANGE` offsets, `GROUPS`, `FILTER`, and `DISTINCT` inside window aggregates for your version.
14. **Have edge cases been tested?** Test two same-date transactions, a `NULL` amount, a date with zero transactions, a single-row partition, and an empty frame.

Conclusion: **`SUM`, `AVG`, and `COUNT` over windows are not merely regular aggregates with `OVER` tacked on.** Their results depend directly on the **post-filter row set**, **partition**, **ordering**, **window frame**, and **`NULL` semantics**. Once those five elements are clearly defined, you can accurately compute regional totals, running totals, moving averages, counts, and shares while keeping every detail row intact for analysis and reconciliation.
