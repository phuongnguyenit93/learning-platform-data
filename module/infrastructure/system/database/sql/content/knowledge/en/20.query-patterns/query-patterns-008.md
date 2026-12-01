# Filling Missing Dates with a Calendar Table and Outer Joins

A daily revenue report is typically written with `GROUP BY`. However, if a day has **no transactions**, the aggregated output simply **has no row for that day**. Charts may skip empty days, moving averages may misinterpret “the last three calendar days” as “the last three active days”, and monitoring tables can create the impression of lost data.

To make a report show **every single day in a range**, you must proactively supply a reference set of dates—commonly called a **calendar table**, **date dimension**, or **date spine**—and then use a **left outer join** (`LEFT JOIN`) from the calendar onto the aggregated data.

This lesson belongs to the **Query Patterns** chapter of Database SQL. Primary examples use **PostgreSQL**, with a dataset rich enough to distinguish three very different scenarios:

1. Days that truly have **no transactions at all**.
2. Days that **have transactions**, yet none meeting the reporting filter, such as `status = 'paid'`.
3. Days that **have `paid` transactions**, yet whose amount is unrecorded (`NULL`).

Filling missing dates properly is not just about emitting one row per day: it must also preserve the **true meaning of zero, missing values, filters, aggregation grain, and time zones**.

## 1. Why Does GROUP BY Automatically Omit Days Without Data?

Suppose you have a table:

| Date | Revenue |
| --- | ---: |
| 06/01 | 100 |
| 06/01 | 50 |
| 06/02 | 70 |
| 06/04 | 60 |

The query:

```sql
SELECT sold_on, SUM(amount) AS revenue
FROM sales
GROUP BY sold_on
ORDER BY sold_on;
```

returns:

| Date | Revenue |
| --- | ---: |
| 06/01 | 150 |
| 06/02 | 70 |
| 06/04 | 60 |

**06/03 does not appear** because no input row carries that date. `GROUP BY` forms groups only for values actually encountered in the data.

If the requirement is “display 06/01 through 06/04, including days with no sales”, the desired report needs:

| Date | Revenue |
| --- | ---: |
| 06/01 | 150 |
| 06/02 | 70 |
| 06/03 | 0 |
| 06/04 | 60 |

The solution is not adding `COALESCE` to `SUM` in the old query: **`COALESCE` cannot conjure a row that never existed**.

You must start from a source containing all four dates and join revenue onto it:

```text
Calendar table (all dates)           Daily summary (dates with data)
06/01                                06/01 → 150
06/02                                06/02 →  70
06/03                                06/04 →  60
06/04

           LEFT JOIN by date
                     ↓
06/01 → 150
06/02 →  70
06/03 → no matching row → 0 per display rule
06/04 →  60
```

**The calendar table must be on the left side of `LEFT JOIN`** when the goal is preserving every calendar date.

## 2. General Pattern Overview

The date-filling pattern has three steps:

1. **Build a complete calendar:** one row for every required date.
2. **Aggregate the event table at the right grain:** one row per day (or per day–region–channel) where data exists.
3. **`LEFT JOIN` from calendar to aggregated results:** preserve every date, then map “no data” cases to the appropriate display value.

Structure:

```sql
WITH daily_fact AS (
    SELECT event_date, SUM(value) AS daily_value
    FROM fact_table
    WHERE ...
    GROUP BY event_date
)
SELECT
    cal.calendar_date,
    COALESCE(f.daily_value, 0) AS daily_value
FROM calendar_table AS cal
LEFT JOIN daily_fact AS f
    ON f.event_date = cal.calendar_date
WHERE cal.calendar_date >= :start_date
  AND cal.calendar_date <  :end_exclusive
ORDER BY cal.calendar_date;
```

This is a **conceptual template**: `fact_table`, `calendar_table`, and named parameters are not yet real tables/variables in the examples below.

In simple cases, `COALESCE(f.daily_value,0)` works if `NULL` only arises from **no matching row**. Yet if a day has a transaction with `amount = NULL`, `SUM(amount)` can also return `NULL` because **the amount is unknown**, not because there were no transactions.

This lesson builds a version that keeps those two cases distinct.

## 3. Preparing the PostgreSQL Practice Dataset

We use two temporary tables: transactions table `demo_orders_254` and calendar table `demo_calendar_254`. Fixed dates allow hand verification regardless of when you run the queries.

### 3.1. Creating the Transactions Table

```sql
CREATE TEMP TABLE demo_orders_254 (
    order_id    INTEGER PRIMARY KEY,
    ordered_on  DATE NOT NULL,
    region      TEXT NOT NULL,
    channel     TEXT NOT NULL,
    status      TEXT NOT NULL
        CHECK (status IN ('paid', 'pending', 'cancelled')),
    amount      NUMERIC(12, 2),
    CHECK (amount IS NULL OR amount >= 0)
);

INSERT INTO demo_orders_254
    (order_id, ordered_on, region, channel, status, amount)
VALUES
    ( 1, DATE '2025-06-01', 'North', 'Online', 'paid',      100.00),
    ( 2, DATE '2025-06-01', 'North', 'Online', 'paid',       50.00),
    ( 3, DATE '2025-06-01', 'South', 'Store',  'paid',       80.00),
    ( 4, DATE '2025-06-02', 'North', 'Store',  'paid',       70.00),
    ( 5, DATE '2025-06-02', 'South', 'Online', 'paid',      120.00),
    ( 6, DATE '2025-06-03', 'North', 'Online', 'pending',   200.00),
    ( 7, DATE '2025-06-03', 'South', 'Store',  'cancelled',  90.00),
    ( 8, DATE '2025-06-04', 'North', 'Online', 'paid',       60.00),
    ( 9, DATE '2025-06-04', 'South', 'Online', 'paid',       40.00),
    (10, DATE '2025-06-04', 'South', 'Store',  'paid',       30.00),
    (11, DATE '2025-06-05', 'North', 'Online', 'paid',         NULL),
    (12, DATE '2025-06-06', 'South', 'Store',  'paid',      110.00),
    (13, DATE '2025-06-06', 'North', 'Store',  'paid',       90.00),
    (14, DATE '2025-06-07', 'North', 'Online', 'paid',      130.00),
    (15, DATE '2025-06-07', 'South', 'Online', 'paid',       70.00);
```

Three important edge cases:

- **06/03:** has `pending` and `cancelled` orders, yet **zero `paid` orders**.
- **06/05:** has one `paid` order, yet `amount IS NULL` — the amount is **unknown**, not confirmed zero.
- **06/08:** has zero orders in the source table.

In addition, 06/01 and 06/04 have multiple transactions on the same day, illustrating row multiplication if you join the calendar directly to transactions without aggregating carefully.

### 3.2. Checking Overall Totals from the Transactions Table First

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'paid') AS paid_orders,
    COUNT(amount) FILTER (WHERE status = 'paid')
        AS paid_orders_with_known_amount,
    SUM(amount) FILTER (WHERE status = 'paid')
        AS known_paid_revenue
FROM demo_orders_254;
```

Result:

| `all_orders` | `paid_orders` | `paid_orders_with_known_amount` | `known_paid_revenue` |
| ---: | ---: | ---: | ---: |
| 15 | 13 | 12 | 950 |

Known revenue of `paid` orders:

```text
06/01: 100 + 50 + 80 = 230
06/02: 70 + 120      = 190
06/03: no paid orders
06/04: 60 + 40 + 30  = 130
06/05: one paid order with amount NULL
06/06: 110 + 90      = 200
06/07: 130 + 70      = 200
06/08: no orders
---------------------------
Known amount total   = 950
```

Because `SUM` skips `NULL`, the total 950 is the **sum of known amounts**, not guaranteed to be final revenue if 06/05's amount is filled in later.

### 3.3. Creating the Calendar Table from 06/01 to 06/08

```sql
CREATE TEMP TABLE demo_calendar_254 (
    calendar_date DATE PRIMARY KEY,
    iso_weekday   SMALLINT NOT NULL,
    is_weekend    BOOLEAN NOT NULL
);

INSERT INTO demo_calendar_254
    (calendar_date, iso_weekday, is_weekend)
SELECT
    g.day_ts::date AS calendar_date,
    EXTRACT(ISODOW FROM g.day_ts)::smallint AS iso_weekday,
    EXTRACT(ISODOW FROM g.day_ts) IN (6, 7) AS is_weekend
FROM generate_series(
    TIMESTAMP '2025-06-01 00:00:00',
    TIMESTAMP '2025-06-08 00:00:00',
    INTERVAL '1 day'
) AS g(day_ts);
```

Inspect the calendar table:

```sql
SELECT calendar_date, iso_weekday, is_weekend
FROM demo_calendar_254
ORDER BY calendar_date;
```

The calendar table has **8 rows**, regardless of whether transactions exist. PostgreSQL's `ISODOW` numbers Monday as 1, Saturday as 6, and Sunday as 7.

| `calendar_date` | `iso_weekday` | `is_weekend` |
| --- | ---: | --- |
| 2025-06-01 | 7 | true |
| 2025-06-02 | 1 | false |
| 2025-06-03 | 2 | false |
| 2025-06-04 | 3 | false |
| 2025-06-05 | 4 | false |
| 2025-06-06 | 5 | false |
| 2025-06-07 | 6 | true |
| 2025-06-08 | 7 | true |

A production calendar table usually spans many years—one row per day—and includes week, month, quarter, fiscal year, and workday attributes. This temporary table is just enough to practice the date-filling pattern.

## 4. Seeing the Problem: GROUP BY Returns Only Days with Paid Orders

```sql
SELECT
    ordered_on,
    COUNT(*) AS paid_orders,
    COUNT(amount) AS known_amounts,
    SUM(amount) AS revenue
FROM demo_orders_254
WHERE status = 'paid'
GROUP BY ordered_on
ORDER BY ordered_on;
```

Result:

| Date | `paid_orders` | `known_amounts` | `revenue` |
| --- | ---: | ---: | ---: |
| 06/01 | 3 | 3 | 230 |
| 06/02 | 2 | 2 | 190 |
| 06/04 | 3 | 3 | 130 |
| 06/05 | 1 | 0 | `NULL` |
| 06/06 | 2 | 2 | 200 |
| 06/07 | 2 | 2 | 200 |

There are **6 daily rows**. **06/03** and **06/08** are absent.

Note: 06/05 **has a row**, yet `SUM(amount)` returns `NULL` because every amount in that group is `NULL`. Without distinguishing this from a day with no orders, reports easily draw wrong conclusions.

## 5. Standard Pattern: Aggregate First, LEFT JOIN Calendar Second

Here is the core pattern:

```sql
WITH daily_paid AS (
    SELECT
        ordered_on,
        COUNT(*) AS paid_orders,
        COUNT(amount) AS known_amounts,
        SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
)
SELECT
    c.calendar_date,
    COALESCE(d.paid_orders, 0) AS paid_orders,
    COALESCE(d.known_amounts, 0) AS known_amounts,
    CASE
        WHEN d.ordered_on IS NULL THEN 0::numeric
        ELSE d.revenue
    END AS revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_paid AS d
    ON d.ordered_on = c.calendar_date
ORDER BY c.calendar_date;
```

The result contains **all eight days**:

| Date | `paid_orders` | `known_amounts` | `revenue` |
| --- | ---: | ---: | ---: |
| 06/01 | 3 | 3 | 230 |
| 06/02 | 2 | 2 | 190 |
| 06/03 | 0 | 0 | 0 |
| 06/04 | 3 | 3 | 130 |
| 06/05 | 1 | 0 | `NULL` |
| 06/06 | 2 | 2 | 200 |
| 06/07 | 2 | 2 | 200 |
| 06/08 | 0 | 0 | 0 |

### 5.1. Why Does the Calendar Go on the Left?

```sql
FROM demo_calendar_254 AS c
LEFT JOIN daily_paid AS d
    ON d.ordered_on = c.calendar_date
```

`LEFT JOIN` preserves **all rows from the left side**. 06/03 and 06/08 survive because they exist in `c`; columns from `d` become `NULL` when no paid date matches.

Reversing the order:

```sql
FROM daily_paid AS d
LEFT JOIN demo_calendar_254 AS c
    ON c.calendar_date = d.ordered_on
```

preserves `daily_paid`—the six-day table. The two missing days still never appear.

### 5.2. Why Aggregate Transactions Before Joining?

We want **one row per day**. `daily_paid` already has one row per `ordered_on` that has paid transactions. Joining to a calendar keyed by date matches each calendar day to **at most one summary row**.

This helps:

- Prevent multiplying report rows on a single date.
- Keep all aggregates (`COUNT`, `SUM`, `AVG`) at the exact right grain.
- Centralize paid filtering inside a single CTE.
- Cleanly separate a day with no group from a day with a group whose value is `NULL`.

You can `LEFT JOIN` raw transactions directly and `GROUP BY` calendar date, but you must carefully watch row expansion, count expressions, and downstream joins. **Aggregate first, join second** is usually cleaner and easier to extend.

### 5.3. How CASE Differs from COALESCE for NULLs

The common expression:

```sql
COALESCE(d.revenue, 0) AS revenue
```

displays **0 in all three situations**:

- 06/03 has no paid orders.
- 06/05 has a paid order with `NULL` amount.
- 06/08 has no orders at all.

In our sample data, that would **erase the signal that order 11 is missing its amount**.

Therefore, the primary query uses:

```sql
CASE
    WHEN d.ordered_on IS NULL THEN 0::numeric
    ELSE d.revenue
END
```

If **no summary row matched**, return 0. If **a summary row matched**, keep `SUM(amount)` intact—even when `NULL`. When business rules guarantee paid amounts are always `NOT NULL` or explicitly treat missing amounts as 0, plain `COALESCE` is acceptable.

## 6. COUNT(*) in LEFT JOIN: The Phantom-Row Trap

Suppose you skip pre-aggregation and join the calendar directly to paid orders:

```sql
SELECT
    c.calendar_date,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS paid_orders,
    COUNT(o.amount) AS known_amounts,
    SUM(o.amount) AS paid_revenue
FROM demo_calendar_254 AS c
LEFT JOIN demo_orders_254 AS o
    ON o.ordered_on = c.calendar_date
   AND o.status = 'paid'
GROUP BY c.calendar_date
ORDER BY c.calendar_date;
```

On a day without paid orders such as 06/03 or 06/08:

- `LEFT JOIN` still emits **one output row** for the calendar date with `NULL` in all `o` columns.
- `COUNT(*)` counts that row and returns **1**.
- `COUNT(o.order_id)` returns **0** because `o.order_id` is `NULL`.
- `COUNT(o.amount)` returns **0**.
- `SUM(o.amount)` returns `NULL`.

Example:

| Date | `COUNT(*)` | `COUNT(o.order_id)` | `COUNT(o.amount)` |
| --- | ---: | ---: | ---: |
| 06/01 | 3 | 3 | 3 |
| 06/03 | 1 | 0 | 0 |
| 06/05 | 1 | 1 | 0 |
| 06/08 | 1 | 0 | 0 |

**Never use `COUNT(*)` after `LEFT JOIN` to count right-side records**, because it counts unmatched placeholder rows too. Always count a right-side column **guaranteed non-NULL on real rows**, typically the primary key `o.order_id`.

When pre-aggregating in a CTE before joining, you can use `COALESCE(d.paid_orders,0)`, because `paid_orders` was counted inside the event table and its `NULL` signifies no matching group.

## 7. The Trap of Filtering in WHERE After LEFT JOIN

A classic bug:

```sql
-- WRONG if the goal is keeping all calendar dates:
SELECT
    c.calendar_date,
    COUNT(o.order_id) AS paid_orders
FROM demo_calendar_254 AS c
LEFT JOIN demo_orders_254 AS o
    ON o.ordered_on = c.calendar_date
WHERE o.status = 'paid'
GROUP BY c.calendar_date
ORDER BY c.calendar_date;
```

The predicate:

```sql
WHERE o.status = 'paid'
```

runs **after the join**. For dates with no matching right-side row, `o.status` is `NULL`, so the condition fails and the date is dropped.

Even 06/03—which has `pending`/`cancelled` orders—gets dropped. Output shrinks back to six days, defeating the date-filling goal.

### 7.1. Fix A: Put the Right-Table Filter in ON

```sql
SELECT
    c.calendar_date,
    COUNT(o.order_id) AS paid_orders,
    SUM(o.amount) AS paid_revenue
FROM demo_calendar_254 AS c
LEFT JOIN demo_orders_254 AS o
    ON o.ordered_on = c.calendar_date
   AND o.status = 'paid'
GROUP BY c.calendar_date
ORDER BY c.calendar_date;
```

`ON` decides which right-side rows **match**, while `LEFT JOIN` still preserves every left-side date. Then apply your 0/`NULL` display rule.

### 7.2. Fix B: Filter and Aggregate the Right Table First

```sql
WITH paid_by_day AS (
    SELECT
        ordered_on,
        COUNT(*) AS paid_orders,
        SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
)
SELECT
    c.calendar_date,
    COALESCE(p.paid_orders, 0) AS paid_orders,
    CASE
        WHEN p.ordered_on IS NULL THEN 0::numeric
        ELSE p.revenue
    END AS revenue
FROM demo_calendar_254 AS c
LEFT JOIN paid_by_day AS p
    ON p.ordered_on = c.calendar_date
ORDER BY c.calendar_date;
```

This is the preferred pattern for multi-metric reports: each step has **one clear responsibility**.

### 7.3. Should You Use `WHERE o.status='paid' OR o.order_id IS NULL`?

Do not rely on this as a general fix:

```sql
-- Fails when a day has non-paid orders and zero paid orders:
WHERE o.status = 'paid'
   OR o.order_id IS NULL
```

On 06/03, `LEFT JOIN` on **date** already matched two real rows (`pending` and `cancelled`), so **no `NULL`-padded row was generated**. Both real rows fail `WHERE`, so 06/03 still vanishes.

The reliable fix is defining “matching paid orders” inside `ON` or before joining.

## 8. Distinguishing Four Concepts: Empty Day, Non-Paid Orders, Unknown Amount, and Zero Amount

A clear report explains what each value means:

| Case | Orders in Source? | Paid Orders? | Paid `SUM(amount)` | Interpretation |
| --- | --- | --- | --- | --- |
| 06/03 | Yes | No | `NULL` if aggregating only paid (no group) | Day had activity, paid revenue is 0 by convention |
| 06/05 | Yes | Yes, one order | `NULL` | Paid transaction exists, amount unknown |
| 06/08 | No | No | No group | Day had no transactions; can display revenue 0 |
| Day with paid order `amount = 0` | Yes | Yes | 0 | Revenue genuinely recorded as 0 |

`NULL` does not inherently mean 0 in SQL:

- `NULL` can mean **unknown**, unavailable, or not applicable.
- `0` is a **definite numeric value**.
- “No row” is a question of **record existence**, not yet a numeric value.

### 8.1. Pattern Preserving Richer Information

To see whether a day had **any orders**, how many were paid, and how many paid orders had recorded amounts, aggregate **across all statuses**:

```sql
WITH daily_all AS (
    SELECT
        ordered_on,
        COUNT(*) AS all_orders,
        COUNT(*) FILTER (
            WHERE status = 'paid'
        ) AS paid_orders,
        COUNT(amount) FILTER (
            WHERE status = 'paid'
        ) AS known_amounts,
        SUM(amount) FILTER (
            WHERE status = 'paid'
        ) AS paid_revenue
    FROM demo_orders_254
    GROUP BY ordered_on
)
SELECT
    c.calendar_date,
    COALESCE(d.all_orders, 0) AS all_orders,
    COALESCE(d.paid_orders, 0) AS paid_orders,
    COALESCE(d.known_amounts, 0) AS known_amounts,
    CASE
        WHEN COALESCE(d.paid_orders, 0) = 0
            THEN 0::numeric
        ELSE d.paid_revenue
    END AS paid_revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_all AS d
    ON d.ordered_on = c.calendar_date
ORDER BY c.calendar_date;
```

Result:

| Date | All Orders | Paid Orders | Paid with Known Amount | Paid Revenue |
| --- | ---: | ---: | ---: | ---: |
| 06/01 | 3 | 3 | 3 | 230 |
| 06/02 | 2 | 2 | 2 | 190 |
| 06/03 | 2 | 0 | 0 | 0 |
| 06/04 | 3 | 3 | 3 | 130 |
| 06/05 | 1 | 1 | 0 | `NULL` |
| 06/06 | 2 | 2 | 2 | 200 |
| 06/07 | 2 | 2 | 2 | 200 |
| 06/08 | 0 | 0 | 0 | 0 |

This clearly distinguishes:

- 06/03: **two orders**, zero paid.
- 06/08: **zero orders**.
- 06/05: **one paid order with unknown amount**.

### 8.2. Adding a Missing-Data Flag

```sql
WITH daily_all AS (
    SELECT
        ordered_on,
        COUNT(*) FILTER (WHERE status = 'paid') AS paid_orders,
        COUNT(amount) FILTER (WHERE status = 'paid') AS known_amounts,
        SUM(amount) FILTER (WHERE status = 'paid') AS paid_revenue
    FROM demo_orders_254
    GROUP BY ordered_on
)
SELECT
    c.calendar_date,
    COALESCE(d.paid_orders, 0) AS paid_orders,
    COALESCE(d.known_amounts, 0) AS known_amounts,
    COALESCE(d.paid_orders, 0)
       > COALESCE(d.known_amounts, 0) AS has_unknown_paid_amount,
    CASE
        WHEN COALESCE(d.paid_orders, 0) = 0
            THEN 0::numeric
        ELSE d.paid_revenue
    END AS paid_revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_all AS d
    ON d.ordered_on = c.calendar_date
ORDER BY c.calendar_date;
```

`has_unknown_paid_amount` is `TRUE` only on **06/05** in this dataset. In production, data quality flags keep dashboards from displaying incomplete data as a definite zero.

## 9. Generating a Calendar Inline with `generate_series`

You don't always need a physical calendar table. PostgreSQL provides `generate_series` to generate a series of values:

```sql
SELECT g.day_ts::date AS calendar_date
FROM generate_series(
    TIMESTAMP '2025-06-01',
    TIMESTAMP '2025-06-08',
    INTERVAL '1 day'
) AS g(day_ts)
ORDER BY calendar_date;
```

This yields eight dates from 06/01 to 06/08, **inclusive on both ends**.

You can use a CTE as the date spine:

```sql
WITH
date_spine AS (
    SELECT g.day_ts::date AS calendar_date
    FROM generate_series(
        TIMESTAMP '2025-06-01',
        TIMESTAMP '2025-06-08',
        INTERVAL '1 day'
    ) AS g(day_ts)
),
daily_paid AS (
    SELECT
        ordered_on,
        COUNT(*) AS paid_orders,
        SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
)
SELECT
    d.calendar_date,
    COALESCE(f.paid_orders, 0) AS paid_orders,
    CASE
        WHEN f.ordered_on IS NULL THEN 0::numeric
        ELSE f.revenue
    END AS revenue
FROM date_spine AS d
LEFT JOIN daily_paid AS f
    ON f.ordered_on = d.calendar_date
ORDER BY d.calendar_date;
```

Same result as Section 5, without needing `demo_calendar_254`.

### 9.1. Physical Calendar Table vs. Dynamic Generation?

| Approach | Advantages | When Appropriate |
| --- | --- | --- |
| **Prebuilt calendar table** | Reusable; can store months, fiscal periods, holidays, workdays, display labels | Reports and BI sharing standardized calendar rules |
| **`generate_series` CTE** | Concise; no table maintenance; flexible bounds | Ad-hoc queries, simple dashboards, SQL testing |
| **Recursive date CTE** | Available in DBMSs lacking `generate_series` | Engines supporting recursive CTEs |
| **Numbers/tally table** | Generates dates by adding integer offsets to start date | Systems with a tally table or tight recursive CTE limits |

Choose according to your needs. For organizations with **fiscal calendars**, operating schedules, or country-specific holidays, a centrally managed calendar dimension guarantees consistent rules.

### 9.2. Generating a Calendar from Start and End Parameters

```sql
WITH params AS (
    SELECT
        DATE '2025-06-01' AS start_date,
        DATE '2025-06-08' AS end_date
)
SELECT g.day_ts::date AS calendar_date
FROM params AS p
CROSS JOIN LATERAL generate_series(
    p.start_date::timestamp,
    p.end_date::timestamp,
    INTERVAL '1 day'
) AS g(day_ts)
ORDER BY calendar_date;
```

With a positive one-day step, if `start_date > end_date`, `generate_series` emits zero rows. Applications should validate date bounds upfront to distinguish **an intentional empty range** from **swapped input parameters**.

Generated row counts can grow large; cap date spans at the API layer so a request cannot accidentally generate centuries of dates and cross-join them with multiple dimensions.

## 10. Date Boundary Rule: Left-Closed, Right-Open Intervals

On a table with a `DATE` column, filter:

```sql
WHERE ordered_on >= DATE '2025-06-01'
  AND ordered_on <  DATE '2025-06-09'
```

This spans **06/01 through the end of 06/08**.

Diagram:

```text
2025-06-01                                   2025-06-09
    [---------------------------------------------)
    includes start point             excludes end point
```

To report from day A through day B **inclusive**, use `>= A` and `< B + 1 day` where types and business rules allow. This half-open pattern is especially valuable for `TIMESTAMP`s with fractional seconds, avoiding guessing whether “end of day” is `23:59:59` or `23:59:59.999999`.

### 10.1. Filtering Fact Data Within the Calendar Window

```sql
WITH daily_paid AS (
    SELECT ordered_on, SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
      AND ordered_on >= DATE '2025-06-01'
      AND ordered_on <  DATE '2025-06-09'
    GROUP BY ordered_on
)
SELECT
    c.calendar_date,
    CASE
        WHEN d.ordered_on IS NULL THEN 0::numeric
        ELSE d.revenue
    END AS revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_paid AS d
    ON d.ordered_on = c.calendar_date
WHERE c.calendar_date >= DATE '2025-06-01'
  AND c.calendar_date <  DATE '2025-06-09'
ORDER BY c.calendar_date;
```

Filters on the **calendar** define which dates appear. Filters on the **fact** table reduce the rows entering aggregation, aiding performance when placed properly. Never apply fact filters after `LEFT JOIN` in a way that drops unmatched calendar dates.

### 10.2. Avoid Casting TIMESTAMP to DATE in Filter Predicates Unnecessarily

Suppose a real table has `ordered_at TIMESTAMP`. Writing:

```sql
WHERE ordered_at::date = DATE '2025-06-01'
```

applies a transformation to the timestamp column, making it harder for the query to use a standard index on `ordered_at` compared to:

```sql
WHERE ordered_at >= TIMESTAMP '2025-06-01 00:00:00'
  AND ordered_at <  TIMESTAMP '2025-06-02 00:00:00'
```

Actual index usage depends on the optimizer and existing indexes, yet range predicates on the raw column are usually a strong starting point. After filtering, convert `ordered_at` to a date in `SELECT`/`GROUP BY` according to the desired time semantics.

## 11. TIMESTAMPTZ Data and Business Time Zones

When events are stored as `TIMESTAMPTZ` (absolute instants), a “day” depends on the **reporting time zone**. The exact same instant can fall on 05/31 in UTC yet 06/01 in Vietnam time.

Example:

```sql
SELECT
    TIMESTAMPTZ '2025-05-31 18:00:00+00'
        AT TIME ZONE 'UTC' AS utc_local_time,
    TIMESTAMPTZ '2025-05-31 18:00:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS vietnam_local_time;
```

Meaningful result:

| Time Zone | Date & Time |
| --- | --- |
| UTC | 2025-05-31 18:00 |
| Asia/Ho_Chi_Minh | 2025-06-01 01:00 |

If the report runs on Vietnam dates, this event belongs to **06/01**, not 05/31.

### 11.1. Sample Dataset with Absolute Instants

```sql
CREATE TEMP TABLE demo_events_tz_254 (
    event_id    INTEGER PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    amount      NUMERIC(12, 2) NOT NULL
);

INSERT INTO demo_events_tz_254
    (event_id, occurred_at, amount)
VALUES
    (1, TIMESTAMPTZ '2025-05-31 18:00:00+00', 10),
    (2, TIMESTAMPTZ '2025-06-01 16:30:00+00', 20),
    (3, TIMESTAMPTZ '2025-06-01 17:30:00+00', 30);
```

In Vietnam time:

- Event 1: **06/01 01:00**.
- Event 2: **06/01 23:30**.
- Event 3: **06/02 00:30**.

### 11.2. Filtering Using Local Boundaries Converted to Instants

```sql
WITH daily_local AS (
    SELECT
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS local_date,
        SUM(amount) AS revenue
    FROM demo_events_tz_254
    WHERE occurred_at >= (
        TIMESTAMP '2025-06-01 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
      AND occurred_at < (
        TIMESTAMP '2025-06-09 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
    GROUP BY
        (occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
)
SELECT
    c.calendar_date,
    COALESCE(d.revenue, 0::numeric) AS revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_local AS d
    ON d.local_date = c.calendar_date
ORDER BY c.calendar_date;
```

Result:

| Date in Vietnam Time | Total Amount |
| --- | ---: |
| 06/01 | 30 |
| 06/02 | 30 |
| 06/03–06/08 | 0 each day |

`demo_events_tz_254.amount` is declared `NOT NULL`, so here `COALESCE(d.revenue,0)` can safely show 0 for days without events without hiding unknown amounts.

### 11.3. Why Not Rely on the Connection's Default Time Zone?

If you write only:

```sql
occurred_at::date
```

in PostgreSQL, the resulting date depends on the **session time zone**. Two sessions reading the exact same `TIMESTAMPTZ` can assign events to different dates if their time zones differ.

Specifying the business time zone explicitly:

```sql
(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
```

keeps reports consistent. For global reports, you may need **per-user or per-region time zones**; in that case, a single fixed UTC window cannot represent the same “local date” across regions.

### 11.4. Calendar Dates and DST

In regions observing **Daylight Saving Time**, a local day can span **23 or 25 real hours**. Therefore, with `TIMESTAMPTZ` data, construct **local midnight** boundaries for each day and convert them to instants rather than assuming every day equals exactly 24 UTC hours.

The example uses `Asia/Ho_Chi_Minh`, which does not observe modern DST, yet multi-country apps must account for local rules and time zone database versions.

## 12. Filling Dates Across Multiple Dimensions: Region × Channel

A daily-only report has **8 rows**. However, a dashboard might need one row for **each day, each region, and each channel**:

```text
8 days × 2 regions × 2 channels = 32 rows
```

If you only run `GROUP BY ordered_on, region, channel` on the transactions table, combinations with **no orders** still vanish. Joining by date alone is not enough when filling multi-dimensional combinations.

We need a **complete scaffold (dense grid)**:

```text
Dates        ×      Regions        ×      Channels
8 rows              North, South          Online, Store
                       ↓ CROSS JOIN
                 32 date–region–channel keys
                       ↓ LEFT JOIN
                 Paid aggregate on all three keys
```

### 12.1. Building the Grid with CROSS JOIN

```sql
WITH
regions(region) AS (
    VALUES ('North'::text), ('South'::text)
),
channels(channel) AS (
    VALUES ('Online'::text), ('Store'::text)
),
grid AS (
    SELECT
        c.calendar_date,
        r.region,
        h.channel
    FROM demo_calendar_254 AS c
    CROSS JOIN regions AS r
    CROSS JOIN channels AS h
)
SELECT *
FROM grid
ORDER BY calendar_date, region, channel;
```

The grid has exactly **32 rows**, including zero-activity combinations such as **North–Store on 06/01** or **South–Online on 06/06**.

### 12.2. Aggregating and LEFT JOINing on All Three Keys

```sql
WITH
regions(region) AS (
    VALUES ('North'::text), ('South'::text)
),
channels(channel) AS (
    VALUES ('Online'::text), ('Store'::text)
),
grid AS (
    SELECT c.calendar_date, r.region, h.channel
    FROM demo_calendar_254 AS c
    CROSS JOIN regions AS r
    CROSS JOIN channels AS h
),
daily_paid AS (
    SELECT
        ordered_on,
        region,
        channel,
        COUNT(*) AS paid_orders,
        COUNT(amount) AS known_amounts,
        SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on, region, channel
)
SELECT
    g.calendar_date,
    g.region,
    g.channel,
    COALESCE(d.paid_orders, 0) AS paid_orders,
    COALESCE(d.known_amounts, 0) AS known_amounts,
    CASE
        WHEN d.ordered_on IS NULL THEN 0::numeric
        ELSE d.revenue
    END AS revenue
FROM grid AS g
LEFT JOIN daily_paid AS d
    ON d.ordered_on = g.calendar_date
   AND d.region = g.region
   AND d.channel = g.channel
ORDER BY g.calendar_date, g.region, g.channel;
```

The query joins on **all three keys**. Dropping `d.region = g.region` or `d.channel = g.channel` misattributes data across groups or multiplies rows.

### 12.3. Sample Output for Selected Days

| Date | Region | Channel | Paid Orders | Revenue |
| --- | --- | --- | ---: | ---: |
| 06/01 | North | Online | 2 | 150 |
| 06/01 | North | Store | 0 | 0 |
| 06/01 | South | Online | 0 | 0 |
| 06/01 | South | Store | 1 | 80 |
| 06/03 | North | Online | 0 | 0 |
| 06/03 | North | Store | 0 | 0 |
| 06/03 | South | Online | 0 | 0 |
| 06/03 | South | Store | 0 | 0 |
| 06/05 | North | Online | 1 | `NULL` |
| 06/05 | North | Store | 0 | 0 |
| 06/06 | North | Store | 1 | 90 |
| 06/06 | South | Store | 1 | 110 |
| 06/07 | North | Online | 1 | 130 |
| 06/07 | South | Online | 1 | 70 |

### 12.4. Reconciling Totals Across Dimensions

Known paid totals by pair:

| Region | Channel | Known Amount Total |
| --- | --- | ---: |
| North | Online | 340 |
| North | Store | 160 |
| South | Online | 230 |
| South | Store | 220 |
| **Total** | | **950** |

Reconciliation checks:

```text
North:  340 + 160 = 500
South:  230 + 220 = 450
Online: 340 + 230 = 570
Store:  160 + 220 = 380

Overall: 500 + 450 = 570 + 380 = 950
```

When summing, `SUM` skips the `NULL` on 06/05. Reports should also include the count of orders with unknown amounts so readers do not assume 950 is final.

## 13. You Should Not Always Generate Every Dimension Combination

`CROSS JOIN` forms a Cartesian product: row count grows by the **product of cardinalities across every dimension**.

Example:

```text
365 days × 100 regions × 50 channels × 500 products
= 912,500,000 combinations
```

If a dashboard does not truly require nearly a billion rows, generating that grid is massive waste.

### 13.1. Use Valid Registered Pairs Instead of a Full CROSS JOIN

Suppose only registered active region–channel pairs should appear. A pair catalog table:

```sql
CREATE TEMP TABLE demo_active_region_channels_254 (
    region  TEXT NOT NULL,
    channel TEXT NOT NULL,
    PRIMARY KEY (region, channel)
);

INSERT INTO demo_active_region_channels_254
    (region, channel)
VALUES
    ('North', 'Online'),
    ('North', 'Store'),
    ('South', 'Online'),
    ('South', 'Store');
```

Then build the grid:

```sql
SELECT
    c.calendar_date,
    rc.region,
    rc.channel
FROM demo_calendar_254 AS c
CROSS JOIN demo_active_region_channels_254 AS rc
ORDER BY c.calendar_date, rc.region, rc.channel;
```

In our tiny sample that still gives 32 rows, yet in real systems it restricts output to **valid, meaningful combinations**. Never replace the dimension table with `SELECT DISTINCT region,channel FROM fact` if you need to display combinations that have never had a transaction.

### 13.2. Pairs Active Only During a Specific Window

A store may open on 06/05. Never mark revenue before opening as “0 from zero sales” if the report distinguishes **not yet operating** from **operating with zero orders**.

A production catalog table can store:

```text
(region, channel, active_from, active_to)
```

When building the grid, keep only dates within the active interval. Conceptual join condition:

```sql
ON c.calendar_date >= rc.active_from
AND (
    rc.active_to IS NULL
    OR c.calendar_date < rc.active_to
)
```

Document clearly that `active_to` is **exclusive**. “No row because not yet operating” and “row with 0 because zero sales” are two distinct business states.

### 13.3. Do You Need to Pad Every Product?

With 100,000 products, a 365-day × product report generates 36.5 million rows, even if only a few thousand ever sold.

Considerations:

- Restrict to tracked catalog items.
- Limit to products active during the period.
- Fill dates only after the user filters to a specific product group.
- Pre-aggregate at day–category grain rather than day–SKU if the report is category-level.
- Return sparse series to the chart layer when the UI can fill zeros against an explicit date axis.

Date padding is a **reporting grain decision**, not a mandate to materialize every imaginable combination.

## 14. Creating a Reusable Reference Calendar Table

In analytics systems, a persistent calendar table can be pre-populated with date keys and attributes:

```sql
-- Simple structure for real schema design:
CREATE TABLE dim_calendar (
    calendar_date DATE PRIMARY KEY,
    calendar_year INTEGER NOT NULL,
    calendar_month INTEGER NOT NULL,
    iso_weekday INTEGER NOT NULL,
    is_weekend BOOLEAN NOT NULL
);
```

You can add centrally governed fields:

- `iso_week`, `iso_year` for ISO weekly reporting.
- `quarter`, `month_start`, `week_start`.
- `fiscal_year`, `fiscal_period` per company fiscal calendar.
- `is_business_day`, `is_public_holiday` by country/region.
- `business_day_number_in_month` or `prior_business_day` for banking workflows.
- Month, weekday, and period display labels for BI.

**Holidays**, **fiscal years**, and **working days** cannot always be derived from simple date arithmetic; they require curated data and approved rules.

### 14.1. One Row per Date

The `calendar_date` primary key ensures no two calendar rows share the same date:

```sql
CREATE TABLE dim_calendar (
    calendar_date DATE PRIMARY KEY,
    ...
);
```

If a calendar table ever has two rows for the same date, a `LEFT JOIN` doubles that day's totals. Date uniqueness is a foundational invariant of the model.

### 14.2. The Calendar Must Cover the Entire Query Range

If users query through Dec 31 yet the calendar table stops at Nov 30, December dates still go missing—this time the bug is in the **calendar**, not the fact table.

Operationally, run scheduled jobs extending the calendar each year, validate min/max coverage, and monitor for gaps in the calendar dimension. Treat a well-maintained calendar table as shared data infrastructure.

## 15. Pad Dates Before Computing Running Totals or Moving Averages

A major benefit of a date spine is letting window functions run over **one row per calendar day**, including empty days.

First build the padded daily series, then compute window metrics:

```sql
WITH daily_paid AS (
    SELECT
        ordered_on,
        COUNT(*) AS paid_orders,
        SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
),
filled_days AS (
    SELECT
        c.calendar_date,
        COALESCE(d.paid_orders, 0) AS paid_orders,
        CASE
            WHEN d.ordered_on IS NULL THEN 0::numeric
            ELSE d.revenue
        END AS revenue
    FROM demo_calendar_254 AS c
    LEFT JOIN daily_paid AS d
      ON d.ordered_on = c.calendar_date
)
SELECT
    calendar_date,
    paid_orders,
    revenue,
    SUM(revenue) OVER (
        ORDER BY calendar_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_known_revenue,
    ROUND(
        AVG(revenue) OVER (
            ORDER BY calendar_date
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS avg_recent_3_calendar_days
FROM filled_days
ORDER BY calendar_date;
```

Result:

| Date | Revenue | Known Running Total | Avg of Up to 3 Recent Calendar Days |
| --- | ---: | ---: | ---: |
| 06/01 | 230 | 230 | 230.00 |
| 06/02 | 190 | 420 | 210.00 |
| 06/03 | 0 | 420 | 140.00 |
| 06/04 | 130 | 550 | 106.67 |
| 06/05 | `NULL` | 550 | 65.00 |
| 06/06 | 200 | 750 | 165.00 |
| 06/07 | 200 | 950 | 200.00 |
| 06/08 | 0 | 950 | 133.33 |

Explaining selected rows:

- 06/03, first three days: `(230+190+0)/3 = 140`.
- 06/04, three days 06/02–06/04: `(190+0+130)/3 ≈ 106.67`.
- 06/05, three days 06/03–06/05 contain `[0,130,NULL]`; `AVG` ignores `NULL` and returns `130/2 = 65`.
- 06/06, three days 06/04–06/06 contain `[130,NULL,200]` so `AVG = 330/2 = 165`.
- 06/08, three days 06/06–06/08 contain `[200,200,0]` so `AVG ≈ 133.33`.

**Semantic warning:** `SUM` and `AVG` here skip 06/05's `NULL`. They describe **known revenue**, not proof of a complete final total.

### 15.1. Tracking Incomplete Data in Running Totals

To know whether the running total has encountered any day with an unknown amount:

```sql
WITH daily_paid AS (
    SELECT ordered_on, COUNT(*) AS paid_orders,
           SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
),
filled AS (
    SELECT
        c.calendar_date,
        CASE
            WHEN d.ordered_on IS NULL THEN 0::numeric
            ELSE d.revenue
        END AS revenue
    FROM demo_calendar_254 AS c
    LEFT JOIN daily_paid AS d
      ON d.ordered_on = c.calendar_date
)
SELECT
    calendar_date,
    SUM(revenue) OVER (
        ORDER BY calendar_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS known_running_total,
    COUNT(*) FILTER (
        WHERE revenue IS NULL
    ) OVER (
        ORDER BY calendar_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS unknown_days_so_far
FROM filled
ORDER BY calendar_date;
```

`unknown_days_so_far` is **0** through 06/04 and **1** from 06/05 onward, alerting readers that subsequent running totals are incomplete.

### 15.2. Need Exactly “Three Days” at the Start of the Series?

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` has only **one row** on 06/01 and **two rows** on 06/02, so `AVG` divides by 1 or 2 at the start of the window.

If business rules require **three full days** before showing an average, check the frame row count and `NULL` handling, or load two extra prior days before the display start date so the window has full history.

Padding dates only within the **display range** may not provide enough history for metrics that look back before the start of the period.

## 16. Counting Active Days, Zero-Paid Days, and Activity Rates

Once a complete date series is built, you can count days rather than just transactions.

### 16.1. Two Kinds of “Empty Days” to Distinguish

Using `daily_all` from Section 8:

```sql
WITH daily_all AS (
    SELECT
        ordered_on,
        COUNT(*) AS all_orders,
        COUNT(*) FILTER (WHERE status = 'paid') AS paid_orders
    FROM demo_orders_254
    GROUP BY ordered_on
),
filled AS (
    SELECT
        c.calendar_date,
        COALESCE(d.all_orders, 0) AS all_orders,
        COALESCE(d.paid_orders, 0) AS paid_orders
    FROM demo_calendar_254 AS c
    LEFT JOIN daily_all AS d
      ON d.ordered_on = c.calendar_date
)
SELECT
    COUNT(*) AS calendar_days,
    COUNT(*) FILTER (WHERE all_orders = 0) AS days_without_any_order,
    COUNT(*) FILTER (WHERE paid_orders = 0) AS days_without_paid_order,
    COUNT(*) FILTER (WHERE paid_orders > 0) AS days_with_paid_order
FROM filled;
```

Result:

| Calendar Days | Days Without Any Order | Days Without Paid Order | Days with Paid Order |
| ---: | ---: | ---: | ---: |
| 8 | 1 | 2 | 6 |

06/08 had **zero orders of any kind**. 06/03 and 06/08 are two days **without paid orders**. The other six days had at least one paid order, even though 06/05 had an unknown amount.

### 16.2. Percentage of Days with at Least One Paid Order

```sql
WITH daily_paid AS (
    SELECT ordered_on, COUNT(*) AS paid_orders
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
)
SELECT
    COUNT(*) AS days_in_period,
    COUNT(d.ordered_on) AS days_with_paid_orders,
    ROUND(
        100.0 * COUNT(d.ordered_on)
        / NULLIF(COUNT(*), 0),
        2
    ) AS paid_day_rate_pct
FROM demo_calendar_254 AS c
LEFT JOIN daily_paid AS d
    ON d.ordered_on = c.calendar_date;
```

Result: **6 paid days out of 8 days**, or **75.00%**.

Without a date spine, counting dates directly from paid rows sees only six days and doesn't know **the denominator must be eight**. That is a key reason date spines matter for day-rate KPIs.

### 16.3. Working Days vs. Calendar Days?

`demo_calendar_254` includes `is_weekend`, so a report can focus solely on weekdays:

```sql
SELECT calendar_date
FROM demo_calendar_254
WHERE NOT is_weekend
ORDER BY calendar_date;
```

Under a “Monday to Friday” rule, the working days are **06/02–06/06**, five days total.

However, “business day” in an organization does not always mean “non-weekend”: there are public holidays, observed days off, operating shifts, and country calendars. Production reports should use a calendar dimension reflecting true **business schedules**, not just `EXTRACT(ISODOW)`.

## 17. Finding Exact Dates Missing Data

Sometimes the goal is not filling zeros for a chart, but **listing dates with missing records** to audit ingestion.

### 17.1. Days Without Any Transactions

```sql
SELECT c.calendar_date
FROM demo_calendar_254 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_254 AS o
    WHERE o.ordered_on = c.calendar_date
)
ORDER BY c.calendar_date;
```

Result: **06/08**.

`NOT EXISTS` expresses an **anti-join**: finding calendar dates with no corresponding transaction rows.

### 17.2. Days Without Paid Transactions

```sql
SELECT c.calendar_date
FROM demo_calendar_254 AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders_254 AS o
    WHERE o.ordered_on = c.calendar_date
      AND o.status = 'paid'
)
ORDER BY c.calendar_date;
```

Result: **06/03 and 06/08**.

06/03 still has `pending`/`cancelled` orders, yet meets “no paid orders”. This is a different question from “no transactions at all”.

### 17.3. Days with Paid Orders Where All Amounts Are Missing

```sql
SELECT
    ordered_on,
    COUNT(*) AS paid_orders,
    COUNT(amount) AS known_amounts
FROM demo_orders_254
WHERE status = 'paid'
GROUP BY ordered_on
HAVING COUNT(*) > 0
   AND COUNT(amount) = 0
ORDER BY ordered_on;
```

Result: **06/05**.

This query needs no calendar table because it finds **date groups that actually have paid transactions**, yet zero known amounts. Separating this data-quality defect from zero-transaction days helps pinpoint root causes.

### 17.4. `LEFT JOIN ... IS NULL` Instead of `NOT EXISTS`

```sql
SELECT c.calendar_date
FROM demo_calendar_254 AS c
LEFT JOIN demo_orders_254 AS o
    ON o.ordered_on = c.calendar_date
   AND o.status = 'paid'
WHERE o.order_id IS NULL
ORDER BY c.calendar_date;
```

Also returns **06/03 and 06/08**. Because `o.order_id` is the primary key, it is never `NULL` on real rows; `IS NULL` therefore signals no matching right-side row.

When you only want the list of missing dates, `NOT EXISTS` states the intent directly. When you want to display **all dates with metrics**, `LEFT JOIN` fits better.

## 18. Do Not Generate Dates from the Table Being Padded

A common mistake is running:

```sql
SELECT DISTINCT ordered_on
FROM demo_orders_254;
```

and treating that list as the “calendar”. It will **omit 06/08**, because that date had no transactions. Filtering to paid orders would also **lose 06/03**.

The date spine must come from an **independent source**:

- A complete calendar table.
- `generate_series` between two boundary dates.
- A bounded recursive CTE.
- A tally table or system date reference table.

**Never expect a date list extracted from sparse data to contain the dates missing from that sparse data.**

### 18.1. MIN(date) and MAX(date) Can Miss Boundary Dates

A common shortcut:

```sql
SELECT MIN(ordered_on), MAX(ordered_on)
FROM demo_orders_254;
```

In our sample data: min is 06/01, max is 06/07. Generating a spine between min and max still **drops 06/08**, even though the report asked through 06/08.

Both ends of a date spine must come from **reporting period parameters**, not inferred from the first/last observed transaction—unless the business explicitly wants only the observed span.

### 18.2. Should Future Dates Be Filled with 0?

In a month-to-date report, generating a spine through month-end creates dates that **have not occurred yet**. Filling future revenue as 0 artificially drags down daily averages and conversion rates.

Clarify:

- Does the report run through **the last completed day** or **today**?
- Should future dates be **hidden**, **shown separately as not yet elapsed**, or actually treated as 0?
- Which time zone defines “today”?
- Does ingestion lag leave recent past days incomplete?

Use an explicit `report_date` or `as_of_date` parameter determined at report runtime instead of blindly treating all future dates as zero sales.

## 19. Avoid Multiplying Amounts When Joining Multiple Tables

Even with a complete calendar table, totals go wrong if the event side experiences **row multiplication** from joins before aggregation.

Suppose `orders` has one row per order, while `order_items` has three line items for the same order. Writing:

```sql
-- Structural example; order_items does not exist in the sample dataset:
SELECT
    o.ordered_on,
    SUM(o.amount) AS wrong_revenue
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.ordered_on;
```

adds `o.amount` (the **order total**) **three times** for a three-item order. Joining to the calendar afterward still shows all dates, yet revenue is wrong.

Design according to grain:

- If `o.amount` is the order total, aggregate from **one row per order** without multiplying through line items.
- If revenue comes from line items, use `SUM(oi.line_amount)` at line-item grain with verified cardinality.
- If filtering for “orders containing product X”, use `EXISTS` to filter orders without multiplying rows per matching item.
- Whenever joining, verify keys and row multiplicity before summing.

### 19.1. Different Dimensions Can Create Overlapping Totals

If one order is attributed to two marketing campaigns, joining orders to campaigns and summing by campaign puts that order's amount into **both groups**. That may be intentional for “revenue touched by each campaign”, yet **does not** mean summing across all campaigns equals total order revenue.

Date padding cannot fix a metric-grain error. First define **what each row represents**, then build the calendar join.

## 20. Monthly, Weekly, or Hourly Data

A date spine is one specific form of a **time-axis scaffold**. The same idea applies to weeks, months, or hours, provided boundaries and padding rules are explicit.

### 20.1. Months: Generate Month Starts

In PostgreSQL:

```sql
SELECT g.month_start::date AS month_start
FROM generate_series(
    TIMESTAMP '2025-01-01',
    TIMESTAMP '2025-12-01',
    INTERVAL '1 month'
) AS g(month_start)
ORDER BY month_start;
```

This yields 12 month-start dates. Aggregate transactions by:

```sql
DATE_TRUNC('month', ordered_on::timestamp)::date
```

and join onto the spine's `month_start`.

To avoid unexpected date shifts when adding months to the 29th, 30th, or 31st, always build monthly spines from the **first day of the month**.

### 20.2. Weeks: Define Week Start and Week-Year

PostgreSQL's `DATE_TRUNC('week', timestamp)` returns the week start according to its engine convention. Business reports may instead use Sunday-start weeks or custom fiscal weeks.

When using **ISO weeks**, also track the **ISO year**, because an ISO week at the start of January can belong to the prior ISO year. A prebuilt calendar dimension avoids pitfalls compared to combining calendar year with week number.

### 20.3. Hours: More Time Zone and DST Pitfalls

Generating a spine in UTC hours is straightforward, yet when converting to local hours:

- A spring-forward DST day **skips one local hour**.
- A fall-back DST day **repeats one local hour**.
- A wall-clock label like `2025-... 01:00` is ambiguous if that hour occurs twice at two different offsets.

For hourly reports, key by absolute UTC instants or include explicit timezone offsets. Never copy `DATE`-level padding patterns blindly to hourly windows without addressing DST.

## 21. Equivalents Across SQL DBMSs

The **complete calendar + `LEFT JOIN` to daily aggregate** pattern is portable, though **how you generate the calendar** differs across engines.

### 21.1. PostgreSQL: `generate_series`

```sql
WITH date_spine AS (
    SELECT g.day_ts::date AS calendar_date
    FROM generate_series(
        TIMESTAMP '2025-06-01',
        TIMESTAMP '2025-06-08',
        INTERVAL '1 day'
    ) AS g(day_ts)
)
SELECT calendar_date
FROM date_spine
ORDER BY calendar_date;
```

Concise in PostgreSQL. With a stored calendar, swap the CTE for the calendar dimension table.

### 21.2. SQL Server: Recursive CTE

```sql
-- SQL Server:
WITH date_spine(calendar_date) AS (
    SELECT CONVERT(date, '2025-06-01')

    UNION ALL

    SELECT DATEADD(day, 1, calendar_date)
    FROM date_spine
    WHERE calendar_date < CONVERT(date, '2025-06-08')
)
SELECT calendar_date
FROM date_spine
ORDER BY calendar_date
OPTION (MAXRECURSION 100);
```

SQL Server uses `WITH` for recursive CTEs without the `RECURSIVE` keyword. `OPTION (MAXRECURSION 100)` is a safeguard cap, not a replacement for the CTE's termination `WHERE` clause. Very long spans require higher limits or a tally/calendar table.

### 21.3. MySQL 8.0+: Recursive CTE

```sql
-- MySQL 8.0+:
WITH RECURSIVE date_spine AS (
    SELECT DATE('2025-06-01') AS calendar_date

    UNION ALL

    SELECT DATE_ADD(calendar_date, INTERVAL 1 DAY)
    FROM date_spine
    WHERE calendar_date < DATE('2025-06-08')
)
SELECT calendar_date
FROM date_spine
ORDER BY calendar_date;
```

MySQL enforces recursion limits such as `cte_max_recursion_depth`; check version and server configuration for long date spans.

### 21.4. SQLite: Recursive CTE

```sql
-- SQLite:
WITH RECURSIVE date_spine(calendar_date) AS (
    VALUES ('2025-06-01')

    UNION ALL

    SELECT date(calendar_date, '+1 day')
    FROM date_spine
    WHERE calendar_date < '2025-06-08'
)
SELECT calendar_date
FROM date_spine
ORDER BY calendar_date;
```

SQLite stores dates more flexibly than engines with strict `DATE` types. Here ISO `YYYY-MM-DD` strings align lexicographic order with chronological order; keep formatting consistent.

### 21.5. Oracle Database: `CONNECT BY`

```sql
-- Oracle Database:
SELECT DATE '2025-06-01' + LEVEL - 1 AS calendar_date
FROM dual
CONNECT BY LEVEL <= 8
ORDER BY calendar_date;
```

`LEVEL` starts at 1; adding `LEVEL - 1` yields 06/01 through 06/08. This is one Oracle idiom; a physical calendar table or recursive subquery factoring also works.

### 21.6. Quick Comparison

| DBMS | Common Calendar Generation Method | Things to Check |
| --- | --- | --- |
| PostgreSQL | `generate_series`, calendar table | `timestamp`/`timestamptz` types, timezone, interval |
| SQL Server | Recursive CTE, tally/numbers table, calendar dimension | `MAXRECURSION`, `date`/`datetime` types |
| MySQL 8.0+ | `WITH RECURSIVE`, calendar dimension | Recursion depth limit, `DATE_ADD` syntax |
| SQLite | Recursive CTE, date table | ISO date representation, CTE limits |
| Oracle | `CONNECT BY LEVEL`, recursive subquery factoring, date table | `DATE`/`TIMESTAMP` syntax and formats |
| Analytical warehouses | Calendar dimension or array/sequence generators | Engine-specific generator functions and expansion cost |

**Never port PostgreSQL syntax verbatim to another engine without testing**, especially date casts, time zones, recursive CTEs, and `FILTER (WHERE ...)` on aggregates. The core pattern `LEFT JOIN calendar → daily aggregate` remains universal.

## 22. Performance: Filter Scope, Right Grain, Bounded Grids

### 22.1. Aggregate Only the Needed Date Range

For tables with millions of transactions:

```sql
WITH daily_paid AS (
    SELECT ordered_on, SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
      AND ordered_on >= DATE '2025-06-01'
      AND ordered_on <  DATE '2025-06-09'
    GROUP BY ordered_on
)
SELECT ...
```

Time filters shrink the rows entering `GROUP BY`. With `TIMESTAMP` columns, filter via explicit half-open bounds rather than applying functions to the column in `WHERE`.

### 22.2. Indexes for Calendar and Fact Tables

Primary key:

```sql
calendar_date DATE PRIMARY KEY
```

guarantees one row per date and creates a matching unique index.

For large transaction tables filtered by date and status, consider:

```sql
CREATE INDEX idx_demo_orders_254_date_status
ON demo_orders_254 (ordered_on, status);
```

Or if queries predominantly filter `status='paid'` in PostgreSQL:

```sql
CREATE INDEX idx_demo_orders_254_paid_date
ON demo_orders_254 (ordered_on)
WHERE status = 'paid';
```

Depending on queries and selectivity, `(status, ordered_on)` may also fit well. No single column order is optimal for every filter. On a 15-row sample table, sequential scan is cheaper; inspect plans at production-like scale.

### 22.3. EXPLAIN on a Date-Filling Query

```sql
EXPLAIN (ANALYZE, BUFFERS)
WITH daily_paid AS (
    SELECT ordered_on, SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
)
SELECT c.calendar_date, d.revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_paid AS d
    ON d.ordered_on = c.calendar_date
ORDER BY c.calendar_date;
```

In PostgreSQL, the plan typically shows aggregate nodes and a join method such as hash join or nested loop depending on statistics. `EXPLAIN ANALYZE` **actually executes** the read query to gather timings; weigh load before running on production.

### 22.4. Estimate Row Counts Before Building Grids

Quick math:

```text
Single date spine rows = number of days

Date × region × channel rows
= days × regions × channels

Using valid active pairs only:
= days × valid pairs
```

If regions/channels have start and end dates, actual row count is smaller than the full product. Estimate upfront instead of accidentally pushing tens of millions of empty rows into a dashboard.

### 22.5. Daily Summary Tables Can Be Precomputed

If multiple dashboards compute daily revenue from hundreds of millions of orders, maintain a summary table at grain:

```text
(order_date, region, channel) → paid_orders, known_amounts, revenue
```

Then `LEFT JOIN` the calendar or grid onto that summary table.

Manage **late-arriving transactions, status changes, cancellations, refunds, and backfilled amounts**. Precomputed summary tables grow stale if pipelines only append new orders without handling source edits or deletions.

## 23. Common Mistakes

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| `GROUP BY date` + `COALESCE(SUM(...),0)` expecting all days | `COALESCE` cannot invent absent rows | Build independent calendar then `LEFT JOIN` |
| Generating calendar from `SELECT DISTINCT date FROM fact` | Missing dates don't exist in fact | Use calendar dimension or `generate_series` |
| Using fact `MIN(date)`/`MAX(date)` as default bounds | Misses unpopulated leading/trailing period dates | Take start/end from report parameters |
| Placing fact table on left side of `LEFT JOIN` | Preserves the sparse table instead | Put calendar on the left |
| Putting `fact.status='paid'` in `WHERE` after `LEFT JOIN` | Drops calendar rows without paid orders | Filter in `ON` or pre-aggregate in CTE |
| Using `WHERE status='paid' OR fact_id IS NULL` after raw join | Days with only pending/cancelled have no `NULL`-padded row | Filter paid before joining |
| Using `COUNT(*)` after `LEFT JOIN` to count orders | Unmatched days still have 1 placeholder row | `COUNT(fact.order_id)` or count inside CTE |
| Blindly applying `COALESCE(SUM(amount),0)` everywhere | Turns days with paid orders & missing amounts into 0 | Distinguish no group from group with `amount NULL` |
| Joining calendar to multi-line detail table then `SUM(order.amount)` | Multiplies order total by line item count | Aggregate at proper grain first |
| Joining only on date for day–region–channel reports | Dimensions multiply or mismatch | Join on all grain keys |
| Unbounded `CROSS JOIN` across all dimensions | Row count explodes by product of cardinalities | Filter to valid active pairs and bounds |
| Calling `ROWS 2 PRECEDING` on gapped dates “three calendar days” | Actually takes three **days with rows** | Pad calendar before window `ROWS` |
| Unconditionally padding future dates as 0 | Unelapsed days look like zero-sales days | Add `as_of` cutoff / period status |
| Grouping `timestamptz::date` without explicit timezone | Dates shift with session timezone | Specify business timezone explicitly |
| Using `BETWEEN ... 23:59:59` for timestamps | Drops fractional-second end-of-day events | Use half-open `>= start AND < next_day` |
| Assuming a day without fact rows means true 0 revenue | Could be late ingestion or failed pipeline | Include completeness flags & QA checks |
| Calendar table contains duplicate dates | `LEFT JOIN` duplicates daily numbers | Enforce primary key on `calendar_date` |

## 24. Practice Exercises with Answers

Exercises use `demo_orders_254` and `demo_calendar_254` unless noted otherwise. Predict each answer by hand before running the SQL.

### Exercise 1 — How Many Daily Rows Does GROUP BY Return?

```sql
SELECT ordered_on, COUNT(*) AS paid_orders
FROM demo_orders_254
WHERE status = 'paid'
GROUP BY ordered_on
ORDER BY ordered_on;
```

**Answer:** **6 daily rows**, for 06/01, 06/02, 06/04, 06/05, 06/06, and 06/07. 06/03 and 06/08 have no paid orders and form no groups.

### Exercise 2 — How Many Days Are in the Calendar?

```sql
SELECT COUNT(*) FROM demo_calendar_254;
```

**Answer:** **8** days, from 06/01 to 06/08.

### Exercise 3 — Two Days Without Paid Orders

```sql
SELECT c.calendar_date
FROM demo_calendar_254 AS c
WHERE NOT EXISTS (
    SELECT 1 FROM demo_orders_254 AS o
    WHERE o.ordered_on = c.calendar_date
      AND o.status = 'paid'
)
ORDER BY c.calendar_date;
```

**Answer:** **06/03 and 06/08**.

### Exercise 4 — Days Without Any Orders at All

Change the `NOT EXISTS` in Exercise 3 to match only by date without filtering status.

**Answer:** Only **06/08**. 06/03 has two non-paid orders.

### Exercise 5 — Why Does COUNT(*) After LEFT JOIN Return 1 on Empty Days?

```sql
SELECT
    c.calendar_date,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS actual_paid_orders
FROM demo_calendar_254 AS c
LEFT JOIN demo_orders_254 AS o
    ON o.ordered_on = c.calendar_date
   AND o.status = 'paid'
GROUP BY c.calendar_date
ORDER BY c.calendar_date;
```

**Answer:** 06/03 and 06/08 have `joined_rows=1` yet `actual_paid_orders=0`. `COUNT(*)` counts the preserved calendar row padded with `NULL` order columns; `COUNT(o.order_id)` counts only real orders.

### Exercise 6 — Is 06/05 Confirmed Zero Revenue?

**Answer:** No. 06/05 has paid order `order_id=11` with `amount=NULL`. `SUM(amount)` for that group returns `NULL`. Blindly `COALESCE`ing to 0 hides the missing amount.

### Exercise 7 — Fill Missing Dates While Preserving Unknown Amounts

**Suggested Answer:**

```sql
WITH daily_paid AS (
    SELECT ordered_on, COUNT(*) AS paid_orders,
           SUM(amount) AS revenue
    FROM demo_orders_254
    WHERE status = 'paid'
    GROUP BY ordered_on
)
SELECT
    c.calendar_date,
    COALESCE(d.paid_orders, 0) AS paid_orders,
    CASE
        WHEN d.ordered_on IS NULL THEN 0::numeric
        ELSE d.revenue
    END AS revenue
FROM demo_calendar_254 AS c
LEFT JOIN daily_paid AS d
    ON d.ordered_on = c.calendar_date
ORDER BY c.calendar_date;
```

06/03 and 06/08 are filled with 0; 06/05 preserves `NULL`.

### Exercise 8 — Compute Known Revenue Total

From the padded daily table, what is `SUM(revenue)`?

**Answer:** **950**, because `SUM` skips 06/05's `NULL`. This is known revenue, not an assertion that all paid amounts are complete.

### Exercise 9 — Fill Dates Across Regions and Channels

There are 8 days, 2 regions (North/South), and 2 channels (Online/Store). Generating all combinations produces how many rows?

**Answer:** `8 × 2 × 2 = 32` rows. Build the date × region × channel grid, then `LEFT JOIN` aggregates on all three keys.

### Exercise 10 — Totals Across the Four Region–Channel Pairs

**Answer:**

| Group | Known Paid Amount Total |
| --- | ---: |
| North–Online | 340 |
| North–Store | 160 |
| South–Online | 230 |
| South–Store | 220 |

Sum of the four groups is **950**. North–Online also has one paid order missing an amount on 06/05.

### Exercise 11 — Three-Calendar-Day Average on 06/04

From the padded table, 06/02, 06/03, and 06/04 have revenues `190, 0, 130`.

**Answer:** `(190+0+130)/3 ≈ 106.67`. On an unpadded summary table, the three **most recent rows with paid orders** up to 06/04 would be 06/01, 06/02, and 06/04 (`230, 190, 130`)—a different metric.

### Exercise 12 — Three-Calendar-Day Average on 06/05

Values for 06/03, 06/04, 06/05 are `[0, 130, NULL]`.

**Answer:** `AVG(revenue) = (0+130)/2 = 65` under SQL's `NULL`-skipping semantics. Never divide by 3 or replace `NULL` with 0 without an explicit data rule.

### Exercise 13 — Percentage of Days with Paid Orders

Across the eight calendar days, how many days have at least one paid order and what is the percentage?

**Answer:** **6 days**, or `6/8 × 100 = 75%`.

### Exercise 14 — Dates Missed by Fact MIN/MAX

```sql
SELECT MIN(ordered_on), MAX(ordered_on)
FROM demo_orders_254;
```

**Answer:** Min **06/01**, max **06/07**. Using this span as a calendar omits **06/08**, even though the reporting window includes 06/08.

### Exercise 15 — WHERE Filter After LEFT JOIN

Why doesn't this query return all eight days?

```sql
SELECT c.calendar_date, COUNT(o.order_id)
FROM demo_calendar_254 AS c
LEFT JOIN demo_orders_254 AS o
    ON o.ordered_on = c.calendar_date
WHERE o.status = 'paid'
GROUP BY c.calendar_date;
```

**Answer:** The `WHERE` predicate drops non-paid rows and `NULL`-padded rows, making 06/03 and 06/08 disappear. Move `o.status='paid'` into `ON` or filter/aggregate the fact table before the `LEFT JOIN`.

### Exercise 16 — Date in Vietnam Time Zone

An event has `occurred_at = 2025-05-31 18:00:00+00`. Which date does it fall on in `Asia/Ho_Chi_Minh`?

**Answer:** **2025-06-01**, at 01:00 Vietnam time. Grouping by UTC date vs. Vietnam date therefore produces different daily totals.

### Exercise 17 — Zero-Order Days vs. Pre-Opening Days

A new store opened on 06/05, yet a reporting grid generates rows starting 06/01. Should 06/01–06/04 automatically show “operating store with 0 revenue”?

**Answer:** No, if the business needs to distinguish **not yet open**. Restrict store–date rows by active validity bounds or emit a separate status; fill 0 only for zero-sales days within the operating window.

### Exercise 18 — Cumulative Total and Missing-Data Flag

From 06/01–06/08, what is the cumulative **known** paid revenue on 06/08? Can it be considered complete?

**Answer:** **950**, yet **it cannot be confirmed complete** because one paid order on 06/05 is missing its amount. Accompany it with a flag or count of unknown values.

## 25. Date-Padding Implementation Checklist

Before finalizing a report, confirm:

1. **Display date range:** start date, end date, whether end is inclusive, and whether future dates are excluded?
2. **Business time zone:** UTC date, Vietnam date, or per-customer/per-store local date?
3. **Report grain:** one row/day, day–region, day–product, or day–region–channel?
4. **Calendar source:** persistent calendar dimension or parameterized date spine?
5. **Calendar completeness and uniqueness:** primary key enforced and date span maintained?
6. **Fact pre-aggregated at the right grain:** avoiding row multiplication across 1:N joins?
7. **`LEFT JOIN` oriented properly:** calendar or scaffold grid on the preserved side?
8. **Status predicates placed properly:** right-side filters inside `ON` or pre-aggregation CTE, not stripping rows in outer `WHERE`?
9. **Right count expression:** `COUNT(*)` after outer join counts padded rows; `COUNT(fact_id)` counts real records?
10. **`NULL` semantics defined:** no orders, no paid orders, unknown amount, and true zero are kept distinct?
11. **Valid dimension combinations:** active pairs/catalog tables used instead of unbounded `CROSS JOIN`?
12. **Downstream window calculations:** padded calendar before moving averages/rolling counts when calendar days are required?
13. **Late-arriving data handling:** days without facts yet may be unclosed rather than definite zeros?
14. **Totals reconciled against source:** known amounts, paid order counts, and unknown-amount counts match across levels?
15. **Scale and indexing reviewed:** bounded date windows, index-friendly predicates, and plans checked on realistic volumes?

Conclusion: **The calendar table supplies every required date; `LEFT JOIN` preserves them; the pre-aggregated summary supplies values where data exists.** When you align aggregation grain, filter placement, and `NULL`/0 rules, you get a complete daily series ready for charting, cumulative metrics, activity rates, and missing-data audits without distorting source semantics.
