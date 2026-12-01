# Ranking Products, Computing Cumulative Totals, and Month-over-Month Comparisons

Sales reports frequently need to answer several questions at once: which product sells best in each category, what is the cumulative revenue up to the current day, did this month rise or fall compared to last month, and which products ranked in the top 3 each month? This problem space is a natural fit for **window functions** combined with aggregation, date series generation, and JOINs.

The critical point is choosing the right grain before computing metrics. If the source table holds one row per sale line, ranking products requires summing revenue per product first. Computing daily cumulative totals usually requires aggregating to one row per day before running `SUM() OVER`. Comparing consecutive months requires deciding whether a month with no transactions counts as **0** or **no data**, and generating all calendar months when you need to compare against the immediately preceding calendar month.

This lesson uses PostgreSQL as the hands-on environment and explains how to port the same steps to MySQL 8+, SQL Server, Oracle, and SQLite versions that support window functions. Key topics:

- Ranking products overall and within each category using `ROW_NUMBER`, `RANK`, and `DENSE_RANK`.
- Fetching top-N items with or without keeping ties.
- Computing cumulative revenue per product, per category, and across the entire system.
- Distinguishing `ROWS` and `RANGE` window frames.
- Computing rolling totals and monthly cumulative totals.
- Performing Month-over-Month (MoM) and Year-over-Year (YoY) comparisons, absolute differences, and percentage changes.
- Handling zero-transaction months, NULLs, zero denominators, timezones, and numeric precision.
- Testing results, optimizing indexes, and reading execution plans.

> **Principle:** aggregate to the right grain first, then rank or compute running totals; use `PARTITION BY` to define reset boundaries; use `ORDER BY` with tie-breakers when deterministic ordering is required; and generate calendar rows whenever comparisons require every month.

## 1. Three Problem Types and Three Mental Models

### 1.1. Ranking

Ranking answers the question: where does each product stand by revenue, units sold, or profit?

Example aggregated data:

| Product | Category | Revenue |
| --- | --- | ---: |
| Laptop | Electronics | 3,900 |
| Phone | Electronics | 4,350 |
| Headphones | Electronics | 740 |
| Desk | Furniture | 1,220 |
| Chair | Furniture | 300 |

We can rank:
- Across all products.
- Within each category.
- Separately per month.
- By multiple criteria, such as revenue descending followed by units sold descending.

### 1.2. Cumulative (Running) Totals

A running total accumulates from the start of a window up to the current row in a defined order:

| Date | Daily Revenue | Cumulative Revenue |
| --- | ---: | ---: |
| 01/01 | 1,000 | 1,000 |
| 02/01 | 500 | 1,500 |
| 03/01 | 250 | 1,750 |
| 04/01 | 800 | 2,550 |

Running totals can reset:
- Per product.
- Per category.
- Per customer.
- Per month or per year.
- Never reset, across the entire system.

### 1.3. Period-over-Period Comparisons

MoM compares a month against the immediately preceding month:

\[
\text{MoM change} = \text{Current month} - \text{Previous month}
\]

\[
\text{MoM \%} =
\frac{\text{Current} - \text{Previous}}{\text{Previous}}\times 100
\]

For example, March revenue is 1,200 and February revenue is 1,000:

- Absolute difference: `+200`.
- Percentage change: `+20%`.

If the previous month equals 0, the percentage change is undefined under the standard formula. Define how to display this explicitly rather than dividing by zero or assigning an arbitrary percentage.

## 2. Preparing PostgreSQL Data

The examples use `TEMP` tables, which exist for the lifetime of the session that creates them. Run the entire setup and queries inside **the same PostgreSQL connection/session**. If practicing via JDBC or an application that opens separate connections, create the lab data on that connection or switch to a dedicated lab schema.

### 2.1. Creating Product and Sales Tables

Each row in `demo_product_sales` represents one product sale line. A product can appear multiple times in the same day or month.

```sql
CREATE TEMP TABLE demo_products (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TEMP TABLE demo_product_sales (
    sale_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id INTEGER NOT NULL
        REFERENCES demo_products(product_id),
    sold_at TIMESTAMPTZ NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0
        CHECK (discount_amount >= 0),
    status TEXT NOT NULL CHECK (
        status IN ('COMPLETED', 'CANCELED')
    )
);
```

### 2.2. Inserting Products

```sql
INSERT INTO demo_products
    (product_id, product_name, category, active)
VALUES
    (1, 'Laptop', 'Electronics', TRUE),
    (2, 'Phone', 'Electronics', TRUE),
    (3, 'Headphones', 'Electronics', TRUE),
    (4, 'Desk', 'Furniture', TRUE),
    (5, 'Chair', 'Furniture', TRUE),
    (6, 'Lamp', 'Furniture', TRUE),
    (7, 'Notebook', 'Stationery', TRUE),
    (8, 'Pen', 'Stationery', TRUE);
```

Product `Lamp` has no valid sales. This is a useful case for testing `LEFT JOIN`, zero revenue, and ranking.

### 2.3. Inserting Transactions from January to April

```sql
INSERT INTO demo_product_sales
    (product_id, sold_at, quantity, unit_price, discount_amount, status)
VALUES
    (1, '2026-01-05 09:00:00+07', 2, 1000.00, 100.00, 'COMPLETED'),
    (1, '2026-01-15 10:00:00+07', 1, 1000.00,  50.00, 'COMPLETED'),
    (2, '2026-01-10 11:00:00+07', 3,  500.00,   0.00, 'COMPLETED'),
    (3, '2026-01-12 12:00:00+07', 5,   80.00,   0.00, 'COMPLETED'),
    (4, '2026-01-20 13:00:00+07', 1,  300.00,   0.00, 'COMPLETED'),

    (1, '2026-02-02 09:00:00+07', 1, 1000.00,   0.00, 'COMPLETED'),
    (2, '2026-02-03 10:00:00+07', 2,  500.00,   0.00, 'COMPLETED'),
    (2, '2026-02-15 11:00:00+07', 1,  500.00,  50.00, 'COMPLETED'),
    (3, '2026-02-20 12:00:00+07', 2,   80.00,   0.00, 'COMPLETED'),
    (5, '2026-02-21 13:00:00+07', 4,   50.00,   0.00, 'COMPLETED'),

    (1, '2026-03-01 09:00:00+07', 1, 1000.00,   0.00, 'COMPLETED'),
    (2, '2026-03-02 10:00:00+07', 1,  500.00,   0.00, 'COMPLETED'),
    (4, '2026-03-08 11:00:00+07', 2,  300.00,   0.00, 'COMPLETED'),
    (5, '2026-03-11 12:00:00+07', 2,   50.00,   0.00, 'COMPLETED'),
    (7, '2026-03-14 13:00:00+07', 10,   5.00,   0.00, 'COMPLETED'),

    (1, '2026-04-01 09:00:00+07', 1, 1100.00,   0.00, 'COMPLETED'),
    (2, '2026-04-02 10:00:00+07', 3,  450.00,   0.00, 'COMPLETED'),
    (3, '2026-04-03 11:00:00+07', 2,   90.00,   0.00, 'COMPLETED'),
    (4, '2026-04-10 12:00:00+07', 1,  320.00,   0.00, 'COMPLETED'),
    (8, '2026-04-12 13:00:00+07', 20,   2.00,   0.00, 'COMPLETED'),

    (6, '2026-04-15 14:00:00+07', 5,  100.00,   0.00, 'CANCELED');
```

These transactions are chosen to cover:
- Multiple products in the same category.
- Multiple transactions for the same product within a month.
- Some products with zero sales in certain months.
- One product with zero valid sales ever.
- One canceled transaction that must be excluded from revenue.
- Multiple dates and revenue levels.

### 2.4. Inspecting Source Data

```sql
SELECT
    p.category,
    p.product_id,
    p.product_name,
    COUNT(s.sale_id) AS sale_rows,
    COALESCE(
        SUM(s.quantity * s.unit_price - s.discount_amount)
            FILTER (WHERE s.status = 'COMPLETED'),
        0
    ) AS revenue
FROM demo_products AS p
LEFT JOIN demo_product_sales AS s
    ON s.product_id = p.product_id
GROUP BY p.category, p.product_id, p.product_name
ORDER BY p.category, p.product_id;
```

Notes:
- `COUNT(s.sale_id)` returns 0 for products with no transactions.
- `COUNT(*)` after a `LEFT JOIN` would count the placeholder row of an unsold product as 1.
- `FILTER` is PostgreSQL syntax; replace with `SUM(CASE WHEN ... THEN ... ELSE 0 END)` for greater portability.

## 3. Identifying the Right Grain Before Ranking

**Grain** is the meaning of a single row in the result set.

The source table in this lab has a grain of one sale line. Yet the requirement “rank products by revenue” calls for a grain of **one row per product**.

Do not rank individual sale rows directly:

```sql
SELECT
    product_id,
    quantity * unit_price - discount_amount AS line_revenue,
    RANK() OVER (
        ORDER BY quantity * unit_price - discount_amount DESC
    ) AS sale_rank
FROM demo_product_sales
WHERE status = 'COMPLETED';
```

That query ranks individual transaction lines, not total product revenue. A product with 10 small sales would rank behind a product with one large sale even if its total revenue is higher.

### 3.1. Aggregate First, Rank Second

```sql
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COALESCE(
            SUM(s.quantity * s.unit_price - s.discount_amount),
            0
        ) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
       AND s.status = 'COMPLETED'
    GROUP BY p.product_id, p.product_name, p.category
)
SELECT *
FROM product_revenue
ORDER BY revenue DESC, product_id;
```

Now every product has exactly one row, including unsold products.

### 3.2. Why Does the Status Condition Go in ON?

We want to retain products that have zero completed transactions. If you write:

```sql
FROM demo_products AS p
LEFT JOIN demo_product_sales AS s
    ON s.product_id = p.product_id
WHERE s.status = 'COMPLETED'
```

products with no sales are dropped because `s.status` is NULL. The `WHERE` predicate makes `LEFT JOIN` behave like an `INNER JOIN` for that filter.

Placing `s.status = 'COMPLETED'` inside `ON` preserves every product while matching only valid sales.

### 3.3. CTEs Create Readable Pipeline Steps

An analytical query often follows a pipeline:

```text
Transaction table
     |
     v
Filter time and status
     |
     v
Aggregate by product/month/day
     |
     v
Window function: rank / cumulative / lag
     |
     v
Filter top-N or compute ratios
     |
     v
Final ORDER BY
```

CTEs (`WITH`) give each grain a clear name. The optimizer may inline or materialize CTEs depending on DBMS, version, and conditions; a CTE is not automatically a physical temporary table.

## 4. Three Essential Ranking Functions

Suppose product revenues are already aggregated:

| Product | Revenue |
| --- | ---: |
| Phone | 4,350 |
| Laptop | 3,900 |
| Desk | 900 |
| Headphones | 740 |
| Chair | 300 |
| Notebook | 50 |
| Pen | 40 |
| Lamp | 0 |

Three functions:

- `ROW_NUMBER()`: assigns sequential numbers 1, 2, 3…; never produces ties.
- `RANK()`: tied rows receive the same rank, leaving gaps afterward.
- `DENSE_RANK()`: tied rows receive the same rank, with no gaps afterward.

### 4.1. Example with Ties

Suppose revenues are:

| Product | Revenue | ROW_NUMBER | RANK | DENSE_RANK |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 1 | 1 | 1 |
| B | 90 | 2 | 2 | 2 |
| C | 90 | 3 | 2 | 2 |
| D | 80 | 4 | 4 | 3 |
| E | 70 | 5 | 5 | 4 |

The difference shows on row D:
- `ROW_NUMBER`: 4 because every row gets a distinct position.
- `RANK`: 4 because B and C tie at rank 2, skipping rank 3.
- `DENSE_RANK`: 3 because it counts distinct value levels.

### 4.2. Ranking Across All Products

```sql
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COALESCE(
            SUM(s.quantity * s.unit_price - s.discount_amount),
            0
        ) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
       AND s.status = 'COMPLETED'
    GROUP BY p.product_id, p.product_name, p.category
)
SELECT
    product_id,
    product_name,
    category,
    revenue,
    ROW_NUMBER() OVER (
        ORDER BY revenue DESC, product_id ASC
    ) AS row_number_rank,
    RANK() OVER (
        ORDER BY revenue DESC
    ) AS competition_rank,
    DENSE_RANK() OVER (
        ORDER BY revenue DESC
    ) AS dense_rank
FROM product_revenue
ORDER BY revenue DESC, product_id ASC;
```

Notes:
- `ROW_NUMBER` includes `product_id` as a tie-breaker so the result is deterministic.
- `RANK` and `DENSE_RANK` sort only by `revenue` so products with equal revenue genuinely tie.
- Adding `product_id` into the `ORDER BY` of `RANK` would make rows with equal revenue and different IDs no longer peers, breaking ties.

### 4.3. Ranking Within Each Category Using PARTITION BY

```sql
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COALESCE(
            SUM(s.quantity * s.unit_price - s.discount_amount),
            0
        ) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
       AND s.status = 'COMPLETED'
    GROUP BY p.product_id, p.product_name, p.category
)
SELECT
    product_id,
    product_name,
    category,
    revenue,
    DENSE_RANK() OVER (
        PARTITION BY category
        ORDER BY revenue DESC
    ) AS category_rank
FROM product_revenue
ORDER BY category, category_rank, product_id;
```

`PARTITION BY category` splits rows into independent groups. Ranks reset to 1 in each category. It does not collapse rows like `GROUP BY`.

### 4.4. PARTITION BY Differs from GROUP BY

- `GROUP BY category` yields one row per category when selecting category and aggregates.
- `PARTITION BY category` preserves every product row and computes ranks or totals across that category partition.

This is the fundamental difference between aggregate functions and window functions.

## 5. Fetching Top-N Products

Window functions are evaluated after `WHERE` and `GROUP BY` at the same query level. Consequently, you cannot filter `WHERE rank <= 3` directly in the same `SELECT` block that defines the rank alias. Use a CTE or subquery.

### 5.1. Top 3 Products per Category: Strictly at Most 3 Rows

```sql
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COALESCE(SUM(
            CASE WHEN s.status = 'COMPLETED'
                 THEN s.quantity * s.unit_price - s.discount_amount
                 ELSE 0
            END
        ), 0) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
    GROUP BY p.product_id, p.product_name, p.category
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY category
            ORDER BY revenue DESC, product_id
        ) AS rn
    FROM product_revenue
)
SELECT product_id, product_name, category, revenue
FROM ranked
WHERE rn <= 3
ORDER BY category, rn;
```

`ROW_NUMBER <= 3` guarantees at most three rows per category. If revenues tie at the top-3 boundary, the `product_id` tie-breaker decides which row is picked.

### 5.2. Top 3 Ranks, Retaining Ties at the Boundary

```sql
WITH product_revenue AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COALESCE(SUM(
            CASE WHEN s.status = 'COMPLETED'
                 THEN s.quantity * s.unit_price - s.discount_amount
                 ELSE 0
            END
        ), 0) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
    GROUP BY p.product_id, p.product_name, p.category
),
ranked AS (
    SELECT
        *,
        RANK() OVER (
            PARTITION BY category
            ORDER BY revenue DESC
        ) AS rnk
    FROM product_revenue
)
SELECT *
FROM ranked
WHERE rnk <= 3
ORDER BY category, rnk, product_id;
```

This can return more than three rows if multiple products tie. Because `RANK` skips numbers, ranks 1, 1, 3 still satisfy `rnk <= 3`.

### 5.3. Top 3 Distinct Revenue Levels

```sql
DENSE_RANK() OVER (
    PARTITION BY category
    ORDER BY revenue DESC
)
```

Filtering `dense_rank <= 3` returns all products belonging to the **three highest distinct revenue levels** in each category. If 10 products share the third-highest revenue level, all 10 are returned.

### 5.4. Choosing the Right Top-N Definition

| Business Requirement | Function |
| --- | --- |
| Strictly at most N products, with tie-breaker | `ROW_NUMBER()` |
| Top N positions, keeping ties with gaps | `RANK()` |
| Top N distinct value tiers, no gaps | `DENSE_RANK()` |

Never pick a function merely because its name sounds right. Clarify whether users want “three rows”, “three positions”, or “three revenue tiers”.

## 6. Ranking Products Within Each Month

First aggregate by month and product:

```sql
WITH monthly_product_sales AS (
    SELECT
        date_trunc(
            'month',
            s.sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        p.category,
        p.product_id,
        p.product_name,
        SUM(s.quantity * s.unit_price - s.discount_amount) AS revenue
    FROM demo_product_sales AS s
    JOIN demo_products AS p
        ON p.product_id = s.product_id
    WHERE s.status = 'COMPLETED'
      AND s.sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND s.sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY
        date_trunc(
            'month',
            s.sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date,
        p.category,
        p.product_id,
        p.product_name
),
ranked AS (
    SELECT
        *,
        DENSE_RANK() OVER (
            PARTITION BY month_start, category
            ORDER BY revenue DESC
        ) AS category_month_rank
    FROM monthly_product_sales
)
SELECT *
FROM ranked
WHERE category_month_rank <= 3
ORDER BY month_start, category, category_month_rank, product_id;
```

Here:
- `PARTITION BY month_start, category` resets rankings for every month and category.
- `ORDER BY revenue DESC` places higher revenue first.
- Products with no sales in a month do not appear in the CTE. If unsold products must still appear with revenue 0 and be ranked, generate a `month × product` grid and `LEFT JOIN` as shown in the MoM section.

### 6.1. Ranking Only Products with Sales

This is usually the contract for leaderboards: rank only products that actually sold during the month.

### 6.2. Ranking Including Zero-Revenue Products

Useful when dashboards must display the entire catalog. Note that if all unsold products have revenue 0, they will tie. Consider displaying “no sales” separately instead of treating them as competing in the leaderboard.

## 7. Window SUM for Cumulative Totals

Window aggregation syntax:

```sql
SUM(expression) OVER (
    PARTITION BY ...
    ORDER BY ...
    ROWS BETWEEN ...
)
```

Example cumulative revenue across all transactions ordered chronologically:

```sql
SELECT
    sale_id,
    sold_at,
    quantity * unit_price - discount_amount AS sale_revenue,
    SUM(quantity * unit_price - discount_amount) OVER (
        ORDER BY sold_at, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_revenue
FROM demo_product_sales
WHERE status = 'COMPLETED'
ORDER BY sold_at, sale_id;
```

### 7.1. Meaning of the Window Frame

- `UNBOUNDED PRECEDING`: start at the first row in the partition.
- `CURRENT ROW`: end at the current row.
- `ROWS`: count physical rows in window order.
- `BETWEEN ... AND ...`: define the range of rows aggregated.

With `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, each row sums all preceding rows plus itself.

### 7.2. Cumulative Totals Resetting per Product

```sql
SELECT
    product_id,
    sale_id,
    sold_at,
    quantity * unit_price - discount_amount AS sale_revenue,
    SUM(quantity * unit_price - discount_amount) OVER (
        PARTITION BY product_id
        ORDER BY sold_at, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS product_cumulative_revenue
FROM demo_product_sales
WHERE status = 'COMPLETED'
ORDER BY product_id, sold_at, sale_id;
```

`PARTITION BY product_id` restarts the cumulative sum for each product.

### 7.3. Cumulative Totals per Category

```sql
SELECT
    p.category,
    s.sale_id,
    s.sold_at,
    s.quantity * s.unit_price - s.discount_amount AS sale_revenue,
    SUM(s.quantity * s.unit_price - s.discount_amount) OVER (
        PARTITION BY p.category
        ORDER BY s.sold_at, s.sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS category_cumulative_revenue
FROM demo_product_sales AS s
JOIN demo_products AS p
    ON p.product_id = s.product_id
WHERE s.status = 'COMPLETED'
ORDER BY p.category, s.sold_at, s.sale_id;
```

### 7.4. ORDER BY Inside OVER vs. Final Query ORDER BY

`ORDER BY` inside `OVER` controls the order in which the window accumulates. The query's outer `ORDER BY` controls the presentation order of the returned rows.

For example, you can compute cumulative totals ordered by `sold_at, sale_id` yet display final output ordered by `product_id, sold_at`. Both `ORDER BY` clauses serve distinct roles.

## 8. ROWS vs. RANGE: Avoiding Wrong Running Totals on Ties

If you simply write:

```sql
SUM(amount) OVER (ORDER BY sold_at)
```

in many dialects the DBMS defaults to a frame with `RANGE` semantics when `ORDER BY` is present. Rows sharing the same sort key are peers and can all receive the cumulative sum through the end of the peer group.

Example:

| sale_id | sold_at | amount |
| ---: | --- | ---: |
| 1 | 09:00 | 10 |
| 2 | 09:00 | 20 |
| 3 | 10:00 | 5 |

With a `RANGE` frame on `sold_at`, both 09:00 rows can receive a cumulative sum of 30. With `ROWS` and an ordering tie-breaker, sequential results are 10 and then 30.

### 8.1. ROWS: Row-by-Row in Order

```sql
SUM(amount) OVER (
    ORDER BY sold_at, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Use when balances or cumulative sums should increment after each individual transaction.

### 8.2. RANGE: By Sort Value and Peer Groups

```sql
SUM(amount) OVER (
    ORDER BY sold_at
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Use when rows sharing the same sort value should be treated as a single timestamp group. `RANGE` syntax and offset support across data types vary by DBMS.

### 8.3. GROUPS

Some DBMSs, including modern PostgreSQL, support `GROUPS` frames, counting by peer groups rather than physical rows or value intervals. This is an advanced feature and not portable across all engines.

### 8.4. Always Write Explicit Frames When Logic Matters

Do not rely on default frames if financial totals or balances must be accurate row-by-row. Explicitly specify:
- Sort keys.
- Tie-breakers.
- `ROWS`/`RANGE`/`GROUPS`.
- Start/end frame bounds.

## 9. Daily Cumulative Totals

Source data can have multiple transactions on the same day. To get one row per day, aggregate first:

```sql
WITH daily_sales AS (
    SELECT
        (sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS sale_day,
        SUM(quantity * unit_price - discount_amount) AS daily_revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY (sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
)
SELECT
    sale_day,
    daily_revenue,
    SUM(daily_revenue) OVER (
        ORDER BY sale_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_revenue
FROM daily_sales
ORDER BY sale_day;
```

This returns only days that had sales. To display zero-revenue days as well, generate a calendar day series and `LEFT JOIN`.

### 9.1. Generating a Complete Daily Calendar

```sql
WITH calendar AS (
    SELECT d::date AS sale_day
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-04-30',
        INTERVAL '1 day'
    ) AS g(d)
),
daily_sales AS (
    SELECT
        (sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS sale_day,
        SUM(quantity * unit_price - discount_amount) AS daily_revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY (sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
),
daily_grid AS (
    SELECT
        c.sale_day,
        COALESCE(d.daily_revenue, 0::numeric) AS daily_revenue
    FROM calendar AS c
    LEFT JOIN daily_sales AS d USING (sale_day)
)
SELECT
    sale_day,
    daily_revenue,
    SUM(daily_revenue) OVER (
        ORDER BY sale_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_revenue
FROM daily_grid
ORDER BY sale_day;
```

Now every calendar day has one row. Days with no sales show daily revenue 0, and cumulative revenue carries forward unchanged from the previous day.

### 9.2. Calendars and Timezones

In this example, calendar days are determined in `Asia/Ho_Chi_Minh`. If the business uses another timezone, change the timezone. For `TIMESTAMPTZ`, convert local date boundaries accurately to instants when filtering. Use half-open `[start, end)` intervals to avoid end-of-day and precision bugs.

## 10. Monthly Cumulative Totals and Rolling Totals

After aggregating to one row per month, compute the cumulative sum:

```sql
WITH monthly_sales AS (
    SELECT
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY 1
)
SELECT
    month_start,
    revenue,
    SUM(revenue) OVER (
        ORDER BY month_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_revenue
FROM monthly_sales
ORDER BY month_start;
```

### 10.1. Rolling 3-Month Sum

```sql
WITH monthly_sales AS (
    SELECT
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
    GROUP BY 1
)
SELECT
    month_start,
    revenue,
    SUM(revenue) OVER (
        ORDER BY month_start
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_3_rows_revenue
FROM monthly_sales
ORDER BY month_start;
```

The alias `rolling_3_rows_revenue` intentionally highlights that this sums the last three rows. If a month had zero transactions, that query omits the month; the last three rows represent the last three months with data, not three consecutive calendar months.

### 10.2. Rolling 3 Calendar Months Requires a Dense Month Grid

For `ROWS BETWEEN 2 PRECEDING` to mean three calendar months, generate every calendar month before applying the window:

```sql
WITH months AS (
    SELECT g::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-04-01',
        INTERVAL '1 month'
    ) AS g
),
monthly_sales AS (
    SELECT
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY 1
),
dense_months AS (
    SELECT
        m.month_start,
        COALESCE(s.revenue, 0::numeric) AS revenue
    FROM months AS m
    LEFT JOIN monthly_sales AS s USING (month_start)
)
SELECT
    month_start,
    revenue,
    SUM(revenue) OVER (
        ORDER BY month_start
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_3_calendar_month_revenue
FROM dense_months
ORDER BY month_start;
```

## 11. Monthly Revenue Comparison Using LAG

`LAG(value, offset)` retrieves a value from a preceding row in the window order without requiring a self-join.

### 11.1. System-Wide Total Monthly Revenue

```sql
WITH monthly_sales AS (
    SELECT
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY 1
),
with_previous AS (
    SELECT
        month_start,
        revenue,
        LAG(revenue) OVER (
            ORDER BY month_start
        ) AS previous_month_revenue
    FROM monthly_sales
)
SELECT
    month_start,
    revenue,
    previous_month_revenue,
    revenue - previous_month_revenue AS revenue_change,
    CASE
        WHEN previous_month_revenue IS NULL THEN NULL
        WHEN previous_month_revenue = 0 THEN NULL
        ELSE ROUND(
            100.0 * (revenue - previous_month_revenue)
            / previous_month_revenue,
            2
        )
    END AS mom_change_percent
FROM with_previous
ORDER BY month_start;
```

### 11.2. LAG Sees Only Rows Present in the Input

If the data contains January, February, and April but no March, `LAG` on April reads February. It does not automatically realize March is missing.

This is a critical distinction:
- **Previous observed row**: the immediately preceding row in the query input.
- **Previous calendar month**: the immediately preceding calendar month, even if it had zero transactions.

If you need the exact previous calendar month, build a dense calendar before calling `LAG`.

## 12. Generating All Months and Comparing Exact MoM

### 12.1. Creating a Calendar Month Series

```sql
WITH months AS (
    SELECT g::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-04-01',
        INTERVAL '1 month'
    ) AS g
)
SELECT *
FROM months
ORDER BY month_start;
```

Result has four rows: the first day of months 1, 2, 3, and 4.

### 12.2. Monthly Revenue by Product

```sql
WITH monthly_sales AS (
    SELECT
        product_id,
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY product_id, 2
)
SELECT *
FROM monthly_sales
ORDER BY product_id, month_start;
```

Product 3 has no sales in March. Calling `LAG` directly on this CTE would compare April against February for Product 3, not March.

### 12.3. Dense Product × Month Grid

```sql
WITH months AS (
    SELECT g::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-04-01',
        INTERVAL '1 month'
    ) AS g
),
monthly_sales AS (
    SELECT
        product_id,
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY product_id, 2
),
product_month_grid AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        m.month_start,
        COALESCE(ms.revenue, 0::numeric) AS revenue
    FROM demo_products AS p
    CROSS JOIN months AS m
    LEFT JOIN monthly_sales AS ms
        ON ms.product_id = p.product_id
       AND ms.month_start = m.month_start
    WHERE p.active = TRUE
),
with_previous AS (
    SELECT
        *,
        LAG(revenue) OVER (
            PARTITION BY product_id
            ORDER BY month_start
        ) AS previous_month_revenue
    FROM product_month_grid
)
SELECT
    product_id,
    product_name,
    category,
    month_start,
    revenue,
    previous_month_revenue,
    revenue - previous_month_revenue AS revenue_change,
    CASE
        WHEN previous_month_revenue IS NULL THEN NULL
        WHEN previous_month_revenue = 0 THEN NULL
        ELSE ROUND(
            100.0 * (revenue - previous_month_revenue)
            / previous_month_revenue,
            2
        )
    END AS mom_change_percent
FROM with_previous
ORDER BY product_id, month_start;
```

Now every product has all four months. Zero-transaction months are represented with revenue 0. Therefore, `LAG` fetches the exact immediately preceding calendar month.

### 12.4. Grids Can Grow Large

The grid row count is:

\[
\text{Number of products} \times \text{Number of months}
\]

With 100,000 products and 120 months, the grid has 12 million rows. Scope products and time windows, or maintain a summary table / materialized view if dashboards query it frequently.

## 13. Computing MoM Percentages and Handling Zero

Formula:

\[
\text{MoM \%} =
\frac{current - previous}{previous} \times 100
\]

Cases:

| Previous | Current | Absolute Change | Typical Percentage |
| ---: | ---: | ---: | --- |
| 100 | 120 | +20 | +20% |
| 100 | 80 | -20 | -20% |
| 100 | 0 | -100 | -100% |
| 0 | 50 | +50 | Undefined |
| 0 | 0 | 0 | Undefined by formula |
| NULL | 50 | NULL | No prior period |

### 13.1. Do Not Use NULLIF and Forget Its Meaning

```sql
(revenue - previous_revenue)
    / NULLIF(previous_revenue, 0)
```

`NULLIF` prevents division by zero by returning NULL when the denominator is 0. Yet the API or report must still interpret NULL:
- First month?
- Zero revenue in the previous month?
- Missing historical data?
- Percentage cannot be computed?

Include an explicit status column:

```sql
CASE
    WHEN previous_month_revenue IS NULL THEN 'NO_PREVIOUS_MONTH'
    WHEN previous_month_revenue = 0 AND revenue = 0 THEN 'ZERO_TO_ZERO'
    WHEN previous_month_revenue = 0 THEN 'NEW_FROM_ZERO'
    ELSE 'COMPARABLE'
END AS comparison_status
```

The business may define `ZERO_TO_ZERO` as 0% or N/A. That is a reporting policy choice, not a fixed SQL rule.

### 13.2. Growth When the Prior Month Is Negative

If a metric can be negative (such as profit), standard percentage change becomes counterintuitive or flips signs unexpectedly. Define the business formula explicitly—using absolute differences, dividing by absolute baseline, or reporting loss-to-profit transitions separately. Do not blindly apply positive-revenue growth formulas to every metric.

### 13.3. Numeric Precision

Use `NUMERIC`/`DECIMAL` for money. Avoid converting revenue to `FLOAT`/`DOUBLE` and rounding at the end if exact decimals are required. Choose scale carefully so `quantity × price` and discounts retain sufficient precision.

## 14. Year-over-Year (YoY) Comparisons

YoY compares the current month against the same month of the previous year:

\[
\text{YoY \%} =
\frac{\text{Current month} - \text{Same month previous year}}
{\text{Same month previous year}} \times 100
\]

When the calendar grid has contiguous months, use:

```sql
LAG(revenue, 12) OVER (
    PARTITION BY product_id
    ORDER BY month_start
)
```

`12` means 12 rows back. It means 12 calendar months back only if the grid contains **exactly one row per month**.

### 14.1. Never Use LAG(12) on Sparse Monthly Data

If a product only had transactions in months 1, 2, 4, and 5, `LAG(revenue, 12)` counts 12 observed rows back, not 12 calendar months back. Build a dense month grid first.

### 14.2. Using a Self-Join by Month Offset

You can compare across months by joining the current month to `month - 12 months`, especially when the dataset has a clean unique grain:

```sql
SELECT
    current.product_id,
    current.month_start,
    current.revenue AS current_revenue,
    previous.revenue AS previous_year_revenue
FROM monthly_sales AS current
LEFT JOIN monthly_sales AS previous
    ON previous.product_id = current.product_id
   AND previous.month_start =
       (current.month_start - INTERVAL '1 year')::date;
```

This snippet assumes `monthly_sales` is already defined with one row per product/month. Self-joins require unique grain and supporting indexes/keys.

## 15. Monthly Ranking Combined with MoM

You can combine these steps:
1. Build monthly product revenue.
2. Build a dense grid if needed.
3. Compute MoM via `LAG`.
4. Rank products within each month using `RANK`/`DENSE_RANK`.
5. Filter top-N in the outer query.

```sql
WITH months AS (
    SELECT g::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-04-01',
        INTERVAL '1 month'
    ) AS g
),
monthly_sales AS (
    SELECT
        product_id,
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
      AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY product_id, 2
),
grid AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        m.month_start,
        COALESCE(s.revenue, 0::numeric) AS revenue
    FROM demo_products AS p
    CROSS JOIN months AS m
    LEFT JOIN monthly_sales AS s
        ON s.product_id = p.product_id
       AND s.month_start = m.month_start
    WHERE p.active
),
metrics AS (
    SELECT
        *,
        LAG(revenue) OVER (
            PARTITION BY product_id
            ORDER BY month_start
        ) AS previous_revenue,
        SUM(revenue) OVER (
            PARTITION BY product_id
            ORDER BY month_start
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_revenue,
        DENSE_RANK() OVER (
            PARTITION BY month_start, category
            ORDER BY revenue DESC
        ) AS category_rank
    FROM grid
)
SELECT
    product_id,
    product_name,
    category,
    month_start,
    revenue,
    previous_revenue,
    revenue - previous_revenue AS mom_change,
    cumulative_revenue,
    category_rank
FROM metrics
WHERE category_rank <= 3
ORDER BY month_start, category, category_rank, product_id;
```

This is a complete analytical pipeline. In production, you may split CTEs or materialize summaries for optimization, while keeping grain logic clear.

## 16. Filter Before or After Window Functions?

SQL's logical evaluation order matters greatly.

For example, to rank all products yet display only the top 3:
- Aggregate.
- Compute ranks.
- Filter `rank <= 3` in the outer query.

If you filter `WHERE revenue > 0` before ranking, zero-revenue products do not participate in ranking. Depending on the contract, that may be right or wrong.

### 16.1. WHERE Filters Input Before the Window

```sql
SELECT
    product_id,
    revenue,
    RANK() OVER (ORDER BY revenue DESC) AS rnk
FROM monthly_product_revenue
WHERE month_start = DATE '2026-04-01';
```

The window sees only April rows.

### 16.2. Filtering After the Window

```sql
WITH ranked AS (
    SELECT
        product_id,
        revenue,
        RANK() OVER (ORDER BY revenue DESC) AS rnk
    FROM monthly_product_revenue
    WHERE month_start = DATE '2026-04-01'
)
SELECT *
FROM ranked
WHERE rnk <= 3;
```

The outer `WHERE` filters already-ranked rows.

### 16.3. HAVING Filters Groups Before the Window

```sql
SELECT
    product_id,
    SUM(quantity * unit_price) AS revenue,
    RANK() OVER (
        ORDER BY SUM(quantity * unit_price) DESC
    ) AS rnk
FROM demo_product_sales
WHERE status = 'COMPLETED'
GROUP BY product_id
HAVING SUM(quantity * unit_price) > 0;
```

`HAVING` filters groups after aggregation and before the window stage. Products totaling 0 do not participate in ranking.

## 17. Total Units Sold vs. Total Revenue: Two Different Rankings

One product might sell high unit volume at low prices; another might sell fewer units at high prices.

```sql
WITH product_metrics AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COALESCE(SUM(
            CASE WHEN s.status = 'COMPLETED'
                 THEN s.quantity
                 ELSE 0
            END
        ), 0) AS units_sold,
        COALESCE(SUM(
            CASE WHEN s.status = 'COMPLETED'
                 THEN s.quantity * s.unit_price - s.discount_amount
                 ELSE 0
            END
        ), 0) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
    GROUP BY p.product_id, p.product_name, p.category
)
SELECT
    *,
    DENSE_RANK() OVER (
        ORDER BY revenue DESC
    ) AS revenue_rank,
    DENSE_RANK() OVER (
        ORDER BY units_sold DESC
    ) AS units_rank
FROM product_metrics
ORDER BY revenue_rank, product_id;
```

Do not use `COUNT(*)` to count units sold when source rows are sale lines and each line can have multiple units. `SUM(quantity)` gives the actual units sold in this model.

## 18. Share Ranking and Distribution

Beyond basic ranks, other analytic functions are useful:

### 18.1. Revenue Share Within a Category

```sql
WITH product_revenue AS (
    SELECT
        p.category,
        p.product_id,
        p.product_name,
        COALESCE(SUM(
            CASE WHEN s.status = 'COMPLETED'
                 THEN s.quantity * s.unit_price - s.discount_amount
                 ELSE 0
            END
        ), 0) AS revenue
    FROM demo_products AS p
    LEFT JOIN demo_product_sales AS s
        ON s.product_id = p.product_id
    GROUP BY p.category, p.product_id, p.product_name
)
SELECT
    *,
    SUM(revenue) OVER (
        PARTITION BY category
    ) AS category_revenue,
    CASE
        WHEN SUM(revenue) OVER (PARTITION BY category) = 0
            THEN NULL
        ELSE ROUND(
            100.0 * revenue
            / SUM(revenue) OVER (PARTITION BY category),
            2
        )
    END AS category_share_percent
FROM product_revenue
ORDER BY category, revenue DESC, product_id;
```

Individual percentages do not necessarily sum to exactly 100.00 after per-row rounding; minor rounding differences are normal.

### 18.2. PERCENT_RANK and CUME_DIST

- `PERCENT_RANK()` expresses relative rank position in the range 0 to 1; for a single-row partition, the result is 0.
- `CUME_DIST()` expresses the fraction of partition rows with sort values less than or equal to the current row under the specified ordering; results are strictly greater than 0 and at most 1.

Both are useful for percentiles and relative standing, though you must pay attention to `ORDER BY` direction. If high revenue is good, `ORDER BY revenue DESC` puts top products first, and percentile interpretation follows that direction.

### 18.3. NTILE

```sql
NTILE(4) OVER (
    PARTITION BY category
    ORDER BY revenue DESC, product_id
)
```

Divides rows into four buckets of roughly equal row counts. `NTILE(4)` does not guarantee each bucket has equal total revenue or equal revenue width. It buckets by row count, not equal-width numeric bins.

## 19. Moving Averages and Rolling Metrics

Moving averages smooth out short-term fluctuations over time:

```sql
AVG(revenue) OVER (
    ORDER BY month_start
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
) AS moving_avg_3_rows
```

For a 3-calendar-month moving average, every calendar month must exist in the input. With missing months, the last three rows represent three non-contiguous observed periods.

### 19.1. Rolling Average Including the Current Month

`2 PRECEDING AND CURRENT ROW` includes two preceding rows plus the current row, totaling at most three rows. For the first one or two rows of a series, the frame contains fewer than three rows.

If business rules require displaying the rolling average only when three full months are available, check:

```sql
COUNT(*) OVER (
    ORDER BY month_start
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
) = 3
```

or filter `month_start` from the first period with sufficient history.

### 19.2. Weighted Average vs. Average of Monthly Averages

When months have differing transaction counts, the unweighted average of monthly averages does not equal the overall transaction average. Clarify whether you want:
- Monthly average (equal weight per month).
- Transaction average (equal weight per transaction).
- Unit-weighted average (weighted by units sold).

Never take `AVG` of an aggregate without checking weights.

## 20. Monthly Comparisons Using Self-Joins

`LAG` is concise when fetching a prior row in a sorted sequence. Self-joins are useful when:
- Comparing to a specific period, such as the same month last year.
- Pulling multiple attributes from the comparison period.
- Working with sparse data where exact period-key matching is desired.
- Comparing across non-fixed offsets.

Example comparing current month against previous month after building a monthly summary:

```sql
WITH monthly_sales AS (
    SELECT
        product_id,
        date_trunc(
            'month',
            sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(quantity * unit_price - discount_amount) AS revenue
    FROM demo_product_sales
    WHERE status = 'COMPLETED'
    GROUP BY product_id, 2
)
SELECT
    current.product_id,
    current.month_start,
    current.revenue AS current_revenue,
    previous.revenue AS previous_revenue,
    current.revenue - previous.revenue AS revenue_change
FROM monthly_sales AS current
LEFT JOIN monthly_sales AS previous
    ON previous.product_id = current.product_id
   AND previous.month_start =
       (current.month_start - INTERVAL '1 month')::date
ORDER BY current.product_id, current.month_start;
```

On sparse data, April gets NULL for `previous_revenue` when March is absent. This matches exact calendar month keys, unlike `LAG` over sparse observed rows (which would grab the prior non-empty month). To treat zero-sale months as 0, `COALESCE` after `LEFT JOIN` or use a dense grid.

## 21. Product and Category Cumulative Totals in the Same Query

You can compute multiple window metrics over the same daily product revenue dataset:

```sql
WITH daily_product AS (
    SELECT
        p.category,
        s.product_id,
        (s.sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS sale_day,
        SUM(s.quantity * s.unit_price - s.discount_amount) AS daily_revenue
    FROM demo_product_sales AS s
    JOIN demo_products AS p
        ON p.product_id = s.product_id
    WHERE s.status = 'COMPLETED'
    GROUP BY
        p.category,
        s.product_id,
        (s.sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
)
SELECT
    category,
    product_id,
    sale_day,
    daily_revenue,
    SUM(daily_revenue) OVER (
        PARTITION BY product_id
        ORDER BY sale_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS product_running_total,
    SUM(daily_revenue) OVER (
        PARTITION BY category
        ORDER BY sale_day, product_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS category_running_total
FROM daily_product
ORDER BY category, sale_day, product_id;
```

`product_running_total` resets per product. `category_running_total` resets per category and progresses by day and product. When multiple products sell on the same day, `product_id` breaks ties for a sequential category running total. If the business requires every product on the same day to share the same cumulative category daily total, aggregate up to category/day before applying the window.

## 22. Per-Transaction vs. Per-Day Cumulative Totals

Two reports can use the same underlying sales yet operate at different grains.

**Per transaction:** one row per sale line; cumulative total updates after every sale. Requires a unique tie-breaker like `sale_id`.

**Per day:** one row per day; cumulative total updates once per day. Requires aggregating sale lines to daily totals first.

Example of same-day sales:
- 09:00: 100.
- 10:00: 200.

Per transaction, cumulative totals are 100 and then 300.
Per day, daily revenue is 300 and end-of-day cumulative increases by 300.

If a dashboard only displays daily numbers, computing cumulative totals on raw sale lines and picking the last row per day makes the query needlessly complex and error-prone; aggregating daily first is much clearer.

## 23. Time Windows and Timezones

When bucketing by month, decide which timezone defines a month:
- UTC.
- Business headquarters timezone.
- Customer local timezone.
- Store/branch timezone.

A transaction at `2026-03-31 17:30:00Z` falls in March under UTC yet in April under an eastern timezone.

### 23.1. Filtering with Half-Open Intervals

Recommended:

```sql
WHERE sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND sold_at <  TIMESTAMPTZ '2026-02-01 00:00:00+07'
```

Avoid:

```sql
WHERE sold_at BETWEEN
    TIMESTAMPTZ '2026-01-01 00:00:00+07'
    AND TIMESTAMPTZ '2026-01-31 23:59:59+07'
```

`BETWEEN` is inclusive on both ends; stopping at `.59` seconds can drop fractional-second rows. `[start, end)` intervals chain cleanly across consecutive periods without overlap.

### 23.2. Avoid Wrapping Columns in WHERE When Index Range Scans Are Needed

A predicate like:

```sql
WHERE date_trunc('month', sold_at) = DATE '2026-01-01'
```

makes it harder for the database to use a standard B-tree index on `sold_at` without a matching expression index. Prefer range predicates on the raw column:

```sql
WHERE sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND sold_at <  TIMESTAMPTZ '2026-02-01 00:00:00+07'
```

Once filtered, apply `date_trunc` in `SELECT`/`GROUP BY`.

### 23.3. Daylight Saving Time

In timezones with DST, local calendar days can be 23 or 25 hours long. Compute day/month boundaries using proper timezone libraries/databases; never assume every day is exactly 24 hours when converting local boundaries to instants.

## 24. Common Logical Mistakes in Reporting

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Ranking individual sale lines instead of product totals | Wrong grain | `GROUP BY product` first |
| Omitting `PARTITION BY category` | Ranks globally instead of per group | Add proper partition |
| Adding `product_id` into `RANK()`'s `ORDER BY` | Breaks ties | Put tie-breakers only in `ROW_NUMBER`/outer `ORDER BY` |
| Filtering rank in `WHERE` at the same query level | Window/alias not yet evaluated at `WHERE` | Use CTE/subquery |
| Getting top 3 with global `LIMIT 3` | Returns top 3 overall only | Partitioned `ROW_NUMBER`/`RANK` |
| Using `RANK` when strictly 3 rows are wanted | Ties can return > 3 rows | Use `ROW_NUMBER` |
| Using `ROW_NUMBER` when ties must be kept | Picks arbitrarily among ties | Use `RANK`/`DENSE_RANK` |
| Cumulative total without `ORDER BY` | No defined accumulation order | Add `ORDER BY` |
| Cumulative total with ties and no tie-breaker | Row-by-row order is nondeterministic | Add unique key or aggregate peers |
| Relying on default frame | `RANGE` peers share the same total | Write explicit `ROWS`/`RANGE` |
| `LAG` on sparse months | Fetches previous observed row, not calendar month | Dense calendar or self-join on period key |
| Dividing by `previous = 0` | Error/undefined | `NULLIF` and status policy |
| `COALESCE` every NULL to 0 | Blurs no-data vs. zero | Define meaning of each NULL |
| Summing canceled sales | Inflates revenue | Filter valid status |
| `COUNT(*)` after `LEFT JOIN` | Counts placeholder rows | `COUNT(child key)` |
| Grouping in UTC when business uses local month | Misassigns boundary transactions | Explicit timezone conversion |
| `BETWEEN` up to `23:59:59` | Misses fractional seconds | Half-open interval |
| Calling rolling 3 rows “3 calendar months” | Skips zero-sale months | Dense calendar |
| Averaging monthly averages without weights | Distorts metric | Weight by proper grain |
| Windowing over joined detail tables | Row multiplication inflates sums | Pre-aggregate each source |
| Filtering at wrong layer relative to rank | Changes ranked cohort | Distinguish pre- vs. post-window filters |
| Checking only top few rows | Misses ties and zero-sales edge cases | Boundary fixtures and full-partition checks |

## 25. Indexes and Performance

Window functions often require sorting by `PARTITION BY` and `ORDER BY`. Suitable indexes can sometimes reduce sort work or supply ordered scans, though optimizers are not guaranteed to use an index for every query.

### 25.1. Indexes by Time and Product

```sql
CREATE INDEX idx_demo_sales_status_time_product
ON demo_product_sales (status, sold_at, product_id);
```

Potentially helpful for queries filtering `status` and time ranges and then grouping by `product_id`. Column order depends on workload; if `status` has low selectivity, another column order may perform better.

### 25.2. Indexes by Product and Time

```sql
CREATE INDEX idx_demo_sales_product_time
ON demo_product_sales (product_id, sold_at);
```

Supports queries keyed by product and time, such as per-product monthly series. No single index is optimal for every filter pattern.

### 25.3. Partial Index for Completed Transactions

PostgreSQL:

```sql
CREATE INDEX idx_demo_sales_completed_time_product
ON demo_product_sales (sold_at, product_id)
WHERE status = 'COMPLETED';
```

If most reporting queries target completed sales and the completed subset is selective enough, a partial index is smaller than a full-table index. The planner must be able to prove the query predicate implies the partial index predicate.

### 25.4. EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    product_id,
    SUM(quantity * unit_price - discount_amount) AS revenue
FROM demo_product_sales
WHERE status = 'COMPLETED'
  AND sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
GROUP BY product_id
ORDER BY revenue DESC;
```

Inspect:
- Actual rows vs. estimated rows.
- Scan type.
- Sort/HashAggregate nodes.
- Buffers read/hit.
- Execution time.
- Temporary files / sort spills if any.

Small lab tables may choose a Seq Scan even when an index exists. That does not mean the index is useless on production data volumes.

### 25.5. Window Sorts and Memory

`ROW_NUMBER`, `RANK`, `LAG`, and running `SUM` generally require inputs sorted by partition and order keys. Large datasets may require heavy sorting or disk spills. Reduce rows before windowing where the contract permits, pick sensible date ranges, and aggregate at the right grain.

Never drop required rows just to make a sort smaller and end up returning wrong numbers.

## 26. Syntax Differences Across DBMSs

Core window functions are widely supported across DBMSs, while date generation, date truncation, and interval syntax vary.

| Need | PostgreSQL | MySQL 8+ | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Row number | `ROW_NUMBER()` | `ROW_NUMBER()` | `ROW_NUMBER()` | `ROW_NUMBER()` | `ROW_NUMBER()` |
| Rank | `RANK()` | `RANK()` | `RANK()` | `RANK()` | `RANK()` |
| Dense rank | `DENSE_RANK()` | `DENSE_RANK()` | `DENSE_RANK()` | `DENSE_RANK()` | `DENSE_RANK()` |
| Previous value | `LAG()` | `LAG()` | `LAG()` | `LAG()` | `LAG()` |
| Running sum | `SUM() OVER(...)` | Yes | Yes | Yes | Yes |
| Month truncation | `date_trunc` | `DATE_FORMAT`/month expressions | `DATETRUNC` in supported versions or `DATEFROMPARTS` | `TRUNC(date,'MM')` | `strftime` |
| Calendar series | `generate_series` | recursive CTE/calendar table | calendar table/recursive CTE | calendar table/CONNECT BY | recursive CTE |
| NULL sort control | `NULLS FIRST/LAST` | Expression/order rules | CASE expression | `NULLS FIRST/LAST` | Expression/order rules |

### 26.1. MySQL 8+

Window functions arrived in MySQL 8.0. Example monthly key:

```sql
DATE_FORMAT(sold_at, '%Y-%m-01')
```

Works for monthly grouping, though the return type is a string; cast to a date type if needed. Calendar series typically use a recursive CTE or a calendar table.

### 26.2. SQL Server

Provides `DATEFROMPARTS(YEAR(sold_at), MONTH(sold_at), 1)` for month starts across supported versions. `DATETRUNC(month, sold_at)` is available in newer SQL Server versions; check your version before using it. `LAG`, `ROW_NUMBER`, `RANK`, and `SUM OVER` are broadly supported.

### 26.3. Oracle

Provides `TRUNC(sold_at, 'MM')` for month starts; calendar series can use a calendar table or `CONNECT BY LEVEL`. Window functions support `OVER` and corresponding frames. Verify `DATE`/`TIMESTAMP`/`TIMESTAMP WITH TIME ZONE` types.

### 26.4. SQLite

SQLite supports window functions starting from 3.25.0. Group months using `strftime('%Y-%m-01', sold_at)`, noting that timezone/date storage depends on application conventions. `generate_series` is not built into all builds by default; use a recursive CTE or calendar table.

### 26.5. Do Not Copy PostgreSQL SQL Verbatim to Other Dialects

Elements requiring translation:
- `TIMESTAMPTZ`.
- `AT TIME ZONE`.
- `date_trunc`.
- `generate_series`.
- `INTERVAL`.
- `FILTER (WHERE ...)`.
- `::date`, `::numeric`.
- `NULLS LAST`.

Preserve grain logic, partitioning, ranking, and comparison semantics while adapting syntax.

## 27. Testing Ranking and Cumulative Results

Good tests check more than just the top few rows. Build fixtures covering edge cases:

### 27.1. Ranking
- Two products with identical revenue.
- Three products tied right at the top-N cutoff.
- A category with only one product.
- A category with multiple zero-revenue products.
- Products with zero transactions.
- Canceled transactions.
- Negative revenue if returns/refunds exist in the model.

### 27.2. Cumulative
- Two transactions with identical timestamps.
- Two transactions on the same day.
- Products starting sales mid-period.
- Days with zero transactions.
- New partitions resetting properly.
- Canceled sales excluded from totals.
- Decimals with differing scales.

### 27.3. MoM/YoY
- First month with no previous period.
- Previous month equal to 0.
- Current month equal to 0.
- Zero-transaction months.
- Missing intermediate months.
- January compared against December of the prior year.
- Timezone boundary shifts near month-end.
- Historical data changes after a report was already run.

### 27.4. Testing Against Expected Tables

Create small expected summary tables and compare using:
- Bag comparison when ordering is not part of the contract.
- Sequence comparison when `ORDER BY` is guaranteed.
- Exact-precision numeric comparisons.
- Per partition, category, and product checks.
- Row counts and multiplicities.

Do not convert results to a Set when duplicate rows are valid.

## 28. Complete Integrated Report Template

Example monthly top-products report featuring revenue, rank, cumulative revenue, and MoM comparisons. This is a complete template on the lab dataset:

```sql
WITH months AS (
    SELECT g::date AS month_start
    FROM generate_series(
        DATE '2026-01-01',
        DATE '2026-04-01',
        INTERVAL '1 month'
    ) AS g
),
monthly_sales AS (
    SELECT
        s.product_id,
        date_trunc(
            'month',
            s.sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(s.quantity * s.unit_price - s.discount_amount) AS revenue,
        SUM(s.quantity) AS units_sold
    FROM demo_product_sales AS s
    WHERE s.status = 'COMPLETED'
      AND s.sold_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
      AND s.sold_at <  TIMESTAMPTZ '2026-05-01 00:00:00+07'
    GROUP BY
        s.product_id,
        date_trunc(
            'month',
            s.sold_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date
),
grid AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        m.month_start,
        COALESCE(ms.revenue, 0::numeric) AS revenue,
        COALESCE(ms.units_sold, 0::bigint) AS units_sold
    FROM demo_products AS p
    CROSS JOIN months AS m
    LEFT JOIN monthly_sales AS ms
        ON ms.product_id = p.product_id
       AND ms.month_start = m.month_start
    WHERE p.active = TRUE
),
metrics AS (
    SELECT
        *,
        LAG(revenue) OVER (
            PARTITION BY product_id
            ORDER BY month_start
        ) AS previous_revenue,
        SUM(revenue) OVER (
            PARTITION BY product_id
            ORDER BY month_start
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_revenue,
        DENSE_RANK() OVER (
            PARTITION BY month_start, category
            ORDER BY revenue DESC
        ) AS category_rank
    FROM grid
)
SELECT
    product_id,
    product_name,
    category,
    month_start,
    revenue,
    units_sold,
    previous_revenue,
    revenue - previous_revenue AS mom_change,
    CASE
        WHEN previous_revenue IS NULL THEN NULL
        WHEN previous_revenue = 0 THEN NULL
        ELSE ROUND(
            100.0 * (revenue - previous_revenue) / previous_revenue,
            2
        )
    END AS mom_percent,
    cumulative_revenue,
    category_rank
FROM metrics
WHERE category_rank <= 3
ORDER BY month_start, category, category_rank, product_id;
```

### 28.1. Reading the Pipeline

1. `months`: generates calendar reporting periods.
2. `monthly_sales`: aggregates transactions to one row per product/month.
3. `grid`: builds the full `product × month` matrix and assigns 0 revenue when no sales occurred.
4. `metrics`: computes previous month, cumulative revenue, and rank.
5. Final query: filters top 3 ranks and formats output.

### 28.2. Adapting to Real Requirements

- To rank only products with sales, omit the grid or add a filter.
- To return strictly at most three rows, use `ROW_NUMBER`.
- To return the top three revenue tiers, use `DENSE_RANK`.
- To return the top three positions keeping ties, use `RANK`.
- If revenue can be negative, revisit ranking and MoM percentage rules.
- For YoY, add `LAG(revenue, 12)` over a grid covering at least 12 prior months.
- In multi-tenant setups, include `tenant_id` in keys, `GROUP BY`, `JOIN`, and `PARTITION BY` so tenants never mix.

## 29. Practice Exercises

PostgreSQL exercises use `demo_products` and `demo_product_sales` in the same session where the tables were created. For exercises needing ties, NULLs, or missing months, add separate fixtures without altering the earlier base data.

### Exercise 1 — Grain
The sales table has one row per sale line. Write a query aggregating revenue by product. Explain why ranking raw sale lines does not rank products.

### Exercise 2 — Revenue
Compute `revenue = quantity × unit_price − discount` for `COMPLETED` transactions. Exclude `CANCELED`. Verify unsold products still appear with revenue 0.

### Exercise 3 — ROW_NUMBER
Rank all products system-wide by revenue descending, `product_id` ascending. Why is a tie-breaker needed?

### Exercise 4 — RANK
Create two products with identical revenue. Use `RANK` and explain the rank gap.

### Exercise 5 — DENSE_RANK
Run `DENSE_RANK` on the same fixture. Compare the rank of the row immediately following the tied group.

### Exercise 6 — Category Ranking
Use `PARTITION BY category`. Verify ranks reset across Electronics, Furniture, and Stationery.

### Exercise 7 — Top 3 Strictly Three Rows
Use `ROW_NUMBER` to get at most three products per category. Create a tie at third place and define the tie-breaker.

### Exercise 8 — Top 3 Ranks
Use `RANK <= 3`. Create multiple tied products at the cutoff. Count the returned rows.

### Exercise 9 — Top 3 Revenue Levels
Use `DENSE_RANK <= 3`. Compare with top 3 rows and top 3 ranks.

### Exercise 10 — Monthly Ranking
Aggregate by product/month and rank within each month/category. Check whether unsold products appear in the month.

### Exercise 11 — System-Wide Cumulative Total
Compute cumulative revenue ordered by `sold_at, sale_id`. Use an explicit `ROWS` frame.

### Exercise 12 — Product Cumulative Total
`PARTITION BY product_id`. Confirm totals reset when switching to the next product.

### Exercise 13 — Category Cumulative Total
Join `products`, `PARTITION BY category`. Choose a tie-breaker when multiple products sell at the same timestamp.

### Exercise 14 — ROWS vs. RANGE
Create two sale rows with identical `sold_at`. Compare cumulative totals under `ROWS` and `RANGE`. Why can peers receive the same sum under `RANGE`?

### Exercise 15 — Daily Aggregation
Aggregate multiple sale lines into daily revenue and compute a running total. Compare against a per-sale-line cumulative total.

### Exercise 16 — Calendar Days
Generate a series from Jan 1 to Apr 30. `LEFT JOIN` daily totals, assigning 0 to non-sale days. Compute cumulative revenue per day.

### Exercise 17 — Monthly Aggregation
Compute system-wide revenue by month. Use a half-open time interval.

### Exercise 18 — Monthly Cumulative Total
Use `SUM OVER` on the monthly summary. Verify cumulative revenue rises across months.

### Exercise 19 — Rolling 3 Rows
Compute a 3-row rolling sum. Drop one month from the dataset and observe why it no longer covers 3 calendar months.

### Exercise 20 — Dense Monthly Grid
Build a `product × month` grid. Compute a rolling 3-calendar-month sum using `ROWS 2 PRECEDING`.

### Exercise 21 — MoM via LAG
Compute revenue, previous revenue, absolute change, and percentage. Handle the first month.

### Exercise 22 — Missing Months
Product 3 has no transactions in March. Run `LAG` on sparse monthly rows and on a dense grid. Compare which previous month gets picked.

### Exercise 23 — Zero Denominator
Create a product with previous month revenue 0 and current month revenue 100. Design `comparison_status` and `mom_percent`.

### Exercise 24 — YoY
Create 24 months of data and a dense calendar. Use `LAG(12)`. Why might `LAG(12)` on sparse data not equal the same month last year?

### Exercise 25 — Ranking + MoM
Combine a dense grid, `LAG`, and `DENSE_RANK`. Return the top 3 revenue tiers per category/month.

### Exercise 26 — Share
Compute each product's revenue share within its category. Handle category totals equal to 0.

### Exercise 27 — NTILE
Split products into 4 buckets within each category. Why does each bucket have nearly equal row counts while total revenue per bucket is not necessarily equal?

### Exercise 28 — Timezone
Create a sale near UTC midnight and convert it to the business timezone. Check which month/day bucket it falls into. Compare against UTC filtering.

### Exercise 29 — Execution Plan
Create indexes on status/time/product. Run `EXPLAIN ANALYZE` on monthly aggregation and ranking. Inspect sort, aggregate, buffers, and actual rows.

### Exercise 30 — Integrated Report
Build a product/month report containing revenue, units, category rank, cumulative revenue, MoM change, and status. Test ties, missing months, unsold products, canceled sales, tenant scoping, timezones, and the first month.

## 30. Pre-Release Report Checklist

### Grain and Data
- [ ] Does every query step have an explicit grain?
- [ ] Did you aggregate before ranking or running totals?
- [ ] Are sale statuses, discounts, returns, and revenue rules accurate?
- [ ] Are products with zero sales handled intentionally?
- [ ] Do JOINs avoid multiplying sale rows?

### Ranking
- [ ] Is ranking global or partitioned?
- [ ] Does `ROW_NUMBER`/`RANK`/`DENSE_RANK` match the top-N definition?
- [ ] Are ties preserved properly?
- [ ] Do `ROW_NUMBER` and final output have deterministic tie-breakers?
- [ ] Is rank filtering placed in an outer query level?

### Cumulative Totals
- [ ] Does `PARTITION BY` match the reset scope?
- [ ] Does `ORDER BY` reflect business sequence?
- [ ] Is the `ROWS`/`RANGE`/`GROUPS` frame specified explicitly?
- [ ] Are tied timestamps handled properly?
- [ ] Is the grain per sale, per day, or per month?
- [ ] Do rolling periods include all calendar rows?

### Monthly Comparisons
- [ ] Are calendar months generated when the previous calendar month is needed?
- [ ] Are zero-transaction months 0 or NULL per contract?
- [ ] Is the first month flagged cleanly?
- [ ] Are zero denominators handled?
- [ ] Do MoM/YoY compare the right periods?
- [ ] Are timezone and `[start, end)` boundaries exact?
- [ ] Are decimal precision and rounding accurate?

### Performance and Testing
- [ ] Can range filters use indexes?
- [ ] Do window sorts and aggregates spill to disk?
- [ ] Is the `product × month` grid size under control?
- [ ] Do fixtures cover ties, missing months, zeros, and canceled sales?
- [ ] Are results compared under proper set/bag/order semantics?
- [ ] Have `EXPLAIN`/`ANALYZE` and realistic workloads been reviewed?

## 31. Summary Diagram

```text
                   TRANSACTION DATA
                          |
                          v
             Filter status + time range
                          |
                          v
                 Identify target grain
                    /           \
               Product         Day/Month
                  |                |
                  v                v
             SUM revenue      SUM revenue
                  |                |
                  v                v
           RANK / DENSE_RANK   SUM OVER
                  |                |
                  v                v
              Top-N          Running/Rolling
                                   |
                                   v
                         Full calendar?
                           /          \
                         Yes           No
                         |              |
                         v              v
                     LAG MoM/YoY   Previous observed row
                         |
                         v
                 Handle NULL / zero
                         |
                         v
             Output + ORDER BY + tie-breaker
                         |
                         v
                  Test + EXPLAIN
```

## 32. Summary

Ranking, cumulative totals, and monthly comparisons all hinge on getting the row set and its ordering right. To rank products, aggregate revenue to one row per product first; use `ROW_NUMBER` when you need strictly N rows, `RANK` when keeping positional ties, and `DENSE_RANK` when selecting the top N distinct tiers. `PARTITION BY` defines where ranks or running totals reset.

Running totals require an explicit `ORDER BY` and window frame. `ROWS` counts physical rows in order, whereas `RANGE` treats peers sharing a sort value as a group; when sequential balances are needed, add a tie-breaker and specify a `ROWS` frame explicitly. For rolling three-calendar-month metrics, ensure one row exists for every month, even months with zero sales.

MoM uses `LAG`, yet `LAG` only inspects the preceding row in the input set. When a month is missing, the previous observed month differs from the previous calendar month. Generate a month series, cross-join with products, and assign 0 or NULL per contract before computing `LAG`. When calculating percentages, handle the first month and zero denominators explicitly; keep money in decimal types and pin down period boundary timezones.

A reliable report always makes its grain, filters, partitions, sorting, tie policy, calendar semantics, and NULL/zero rules crystal clear. Only then optimize with indexes, summaries, or materialization, and test with fixtures containing ties, missing months, unsold products, and canceled transactions. When those decisions are encoded cleanly in SQL, ranking, cumulative, and monthly comparison results stay consistent, explainable, and testable as data scales.
