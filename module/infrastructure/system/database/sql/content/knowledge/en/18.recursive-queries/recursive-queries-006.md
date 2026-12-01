# Generating Number Sequences or Date Calendars When Appropriate with SQL Recursive Queries

The data you need to query is not always already stored row by row in a table. A report may require **every day of the month**, including days with no transactions; a test may need a **sequence of numbers from 1 to N**; or a calculation may need checkpoints **every 7 days** to split periods.

SQL can generate such sets directly inside a query. One key technique is a **recursive CTE (`WITH RECURSIVE`)**: start from an initial value, generate the next value by rule, and repeat until a termination condition is reached. When used properly, it builds **number sequences, date sequences, and time slots** that join with real data to find missing dates, fill in zeros, or analyze contiguous windows.

However, **recursion should not be used in every case**. PostgreSQL provides `generate_series`, several DBMSs have dedicated sequence generators, and recurring business calendars are often better served by a **calendar/date dimension table**. This lesson explains both **how to do it** and **when each approach fits**.

Examples primarily target **PostgreSQL**. Comparison sections highlight differences in SQL Server, MySQL, SQLite, and Oracle Database.

## 1. Why Generate Sequences Instead of Reading Existing Data?

Suppose you have an orders table:

| Date | Paid orders |
|---|---:|
| 2026-11-10 | 3 |
| 2026-11-13 | 1 |
| 2026-11-14 | 1 |
| 2026-11-16 | 1 |

If you run `GROUP BY ordered_on` directly on the orders table, **Nov 11, Nov 12, and Nov 15**—which have no paid orders—will **not appear**.

Yet a report for "order count **per day from Nov 10 to Nov 16**" usually needs:

| Date | Order count |
|---|---:|
| Nov 10 | 3 |
| Nov 11 | **0** |
| Nov 12 | **0** |
| Nov 13 | 1 |
| Nov 14 | 1 |
| Nov 15 | **0** |
| Nov 16 | 1 |

To ensure all seven days appear, you need **a set of dates independent of order data**. Then `LEFT JOIN` it with the aggregated metrics; any day without a matching row displays `0` per reporting rules.

Similarly, to produce `1, 2, 3, ..., 10` without a numbers table, you can use a recursive query.

### 1.1. When Is Sequence Generation Useful?

- Building a **complete date calendar**, including days with no activity.
- Detecting **gaps** in daily activity.
- Analyzing **windows of three, seven, or thirty consecutive calendar days**.
- Generating **weekly/monthly boundary markers** for reports.
- Generating sequence numbers or small, bounded simulation steps.
- Creating finite test datasets without inserting rows manually.

**Do not** generate millions of dates or numbers on the fly just because SQL allows it. Consider a dedicated series-generating function or an indexed tally/calendar table when ranges are large or queried frequently.

## 2. Structure of a Recursive CTE

Common pattern in PostgreSQL:

```sql
WITH RECURSIVE sequence(n) AS (
    -- Anchor member: initial value.
    SELECT 1

    UNION ALL

    -- Recursive member: generate next step.
    SELECT n + 1
    FROM sequence
    WHERE n < 10
)
SELECT n
FROM sequence
ORDER BY n;
```

Result:

```text
n
--
1
2
3
4
5
6
7
8
9
10
```

There are three core components:

1. **Anchor member:** `SELECT 1` produces the first row without referencing the CTE itself.
2. **Recursive member:** `SELECT n + 1 FROM sequence ...` uses the row produced in the previous step to generate the next row.
3. **Termination condition:** `WHERE n < 10` stops generating rows after 10 is produced.

`UNION ALL` combines the anchor result with results from subsequent iterations. In PostgreSQL, recursive queries are evaluated iteratively using a working table; SQL uses recursive syntax, not a Java-style function call stack.

### 2.1. Step-by-Step Generation Trace

| Iteration | Current value `n` | Condition `n < 10` | New value |
|---:|---:|---|---:|
| Anchor | None | Not applicable | **1** |
| 1 | 1 | TRUE | 2 |
| 2 | 2 | TRUE | 3 |
| … | … | … | … |
| 8 | 8 | TRUE | 9 |
| 9 | 9 | TRUE | 10 |
| 10 | 10 | FALSE | Nothing generated |

The condition is evaluated against the **input value to the recursive branch**, so `WHERE n < 10` still lets that branch produce `10`.

If you change it to `WHERE n <= 10`, the sequence also generates **11**. This is a classic **off-by-one** mistake.

### 2.2. Why Is `UNION ALL` Normally Used?

`UNION ALL` **does not deduplicate**; it keeps every row produced at each step. For a strictly monotonic sequence with a clear stopping point, each value appears once, making `UNION ALL` ideal.

`UNION` (without `ALL`) deduplicates rows across all output columns. While useful in some graph traversals:

- It incurs deduplication overhead.
- It does not replace a proper termination condition.
- If you include an ever-increasing `step_no` column, every row differs even if business values repeat; `UNION` can still run forever.

**To generate number/date sequences, design a step that advances toward a bound with an explicit termination condition.** Never rely on `UNION` to "rescue" a broken recursive query.

## 3. Generating Number Sequences with an Upper Bound

### 3.1. Generating Numbers from 0 to 6

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 0
    UNION ALL
    SELECT n + 1
    FROM numbers
    WHERE n < 6
)
SELECT n
FROM numbers
ORDER BY n;
```

The result is `0, 1, 2, 3, 4, 5, 6` — **7 numbers**.

Two common ways to express bounds:

| Goal | Anchor | Condition on current value |
|---|---:|---|
| `[0, 6]` (inclusive of 6) | 0 | `n < 6` |
| `[0, 7)` (excluding 7) | 0 | `n + 1 < 7` |

The second directly expresses an **exclusive upper bound**:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 0
    UNION ALL
    SELECT n + 1
    FROM numbers
    WHERE n + 1 < 7
)
SELECT n
FROM numbers
ORDER BY n;
```

The result is still `0` through `6`.

### 3.2. Starting from a Value Other Than 1

To generate integers from 5 to 12:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 5
    UNION ALL
    SELECT n + 1
    FROM numbers
    WHERE n < 12
)
SELECT n
FROM numbers
ORDER BY n;
```

Result: `5, 6, 7, 8, 9, 10, 11, 12`.

No internal logic needs to change across values; just choose the right **start** and **stop** bounds.

### 3.3. Generating a Sequence with a Step Greater Than 1

To get `2, 5, 8, 11, 14, 17`, incrementing by 3 each time:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 2
    UNION ALL
    SELECT n + 3
    FROM numbers
    WHERE n + 3 <= 17
)
SELECT n
FROM numbers
ORDER BY n;
```

Here `n + 3 <= 17` ensures the **next value to be generated** does not exceed the upper bound. Output stops at 17.

If instead you wrote `WHERE n < 17`:

```sql
-- Incorrect if you want to cap at 17:
SELECT n + 3
FROM numbers
WHERE n < 17;
```

the final iteration with `n = 17` does not run, while `n = 14` validly generates 17. Here it happens to stop cleanly because 17 falls on the step grid. With a bound like 16, `n < 16` would allow `14 + 3 = 17` to **overshoot the bound**. Checking the newly generated value helps avoid this bug.

### 3.4. Descending Sequences

```sql
WITH RECURSIVE countdown(n) AS (
    SELECT 10
    UNION ALL
    SELECT n - 2
    FROM countdown
    WHERE n - 2 >= 0
)
SELECT n
FROM countdown
ORDER BY n DESC;
```

Result: `10, 8, 6, 4, 2, 0`.

General rules:

- Ascending sequence: **positive step** and **upper-bound** check.
- Descending sequence: **negative step** and **lower-bound** check.
- A zero step or wrong-direction step risks **never reaching the termination condition**.

### 3.5. Avoiding Anchor Emission When the Requested Range Is Empty

A drawback of `SELECT start UNION ALL ...` is that **the anchor always emits one row**, even when `start > end`.

For instance, requesting a range from 10 up to (excluding) 5 should return **an empty set**, not a row containing 10.

Use a parameter CTE and check the range right in the anchor:

```sql
WITH RECURSIVE
params AS (
    SELECT
        10::INTEGER AS start_n,
        5::INTEGER AS end_exclusive
),
numbers(n) AS (
    SELECT p.start_n
    FROM params AS p
    WHERE p.start_n < p.end_exclusive

    UNION ALL

    SELECT n.n + 1
    FROM numbers AS n
    CROSS JOIN params AS p
    WHERE n.n + 1 < p.end_exclusive
)
SELECT n
FROM numbers
ORDER BY n;
```

Result: **0 rows**.

Changing `start_n = 4` and `end_exclusive = 9` in `params` produces `4, 5, 6, 7, 8`.

Checking for an empty range in the anchor is especially important when inputs come from **application parameters**. Never let an invalid user-supplied range turn into an out-of-range row.

## 4. Termination Conditions: Risks to Understand Before Using

A recursive query **can run very slowly or never stop** if it does not progress toward a bound.

### 4.1. Example of a Query with No Stopping Point

```sql
-- WARNING: do not execute; this is an example of infinite recursion.
WITH RECURSIVE numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM numbers
)
SELECT COUNT(*)
FROM numbers;
```

The recursive branch has no bounding `WHERE`. The outer `COUNT(*)` must read the entire source, yet the source **never ends**.

Some DBMSs enforce recursion iteration limits; others consume resources until canceled or hitting resource caps. **Never rely on a default execution limit in place of termination logic.**

### 4.2. Capping by Step Count When Bounds Are Dynamic

Suppose a tool is allowed to generate at most **366 days** per call:

```sql
WITH RECURSIVE days(day_value, step_no) AS (
    SELECT DATE '2026-11-10', 1

    UNION ALL

    SELECT day_value + 1, step_no + 1
    FROM days
    WHERE day_value < DATE '2026-12-31'
      AND step_no < 366
)
SELECT day_value, step_no
FROM days
ORDER BY day_value;
```

Here two constraints apply:

- **Business bound:** `day_value < DATE '2026-12-31'`.
- **Defensive cap:** `step_no < 366` to avoid generating too many rows if date bounds change.

Understand that a step cap **silently truncates results** if the requested range exceeds the allowed steps. For a production API, it is better to **validate range length and return an explicit error** when exceeded rather than silently returning an incomplete calendar.

### 4.3. An Outer LIMIT Is Not a General Safety Mechanism

You may see examples like:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM numbers
)
SELECT n FROM numbers LIMIT 10;
```

In some cases PostgreSQL only needs the first few rows, so the query above **might** finish once enough rows are pulled. However, this is **unsafe to rely on**, because an outer `ORDER BY`, `JOIN`, `COUNT`, or other operation can force evaluating far more rows, and other DBMSs behave differently.

**Always place the termination condition inside the recursive member**, and validate input limits as well.

### 4.4. Data Types Also Need Sufficient Range

If you keep incrementing an `INTEGER`, `n + 1` can overflow. For large ranges, choose `BIGINT` or another suitable type in both the anchor and recursive member. Still, switching to `BIGINT` does not fix a recursive query lacking a stopping point.

## 5. Generating a Date Calendar with WITH RECURSIVE

The `DATE` type in PostgreSQL represents a **calendar date** without time-of-day or timezone. You can advance by one day via `day_value + 1`.

### 5.1. Generating a Calendar from Nov 10 Through Nov 16, 2026

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'

    UNION ALL

    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

Result:

```text
2026-11-10
2026-11-11
2026-11-12
2026-11-13
2026-11-14
2026-11-15
2026-11-16
```

**Why 7 rows?** The anchor emits Nov 10; the recursive branch emits Nov 11, 12, 13, 14, 15, and 16 in turn. Once the current value is Nov 16, `day_value < DATE '2026-11-16'` is false, so it stops.

### 5.2. Half-Open Intervals `[start, end)`

In production reporting, the rule **include period start, exclude next period start** is often cleaner. For example, all days from Nov 10 up to (excluding) Nov 17:

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'

    UNION ALL

    SELECT day_value + 1
    FROM calendar
    WHERE day_value + 1 < DATE '2026-11-17'
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

The result matches the previous query: Nov 10–16.

However, if `start >= end`, the anchor above still emits the start date. To handle **empty ranges** properly, check the anchor too.

### 5.3. Parameterized Calendar Preserving Empty-Range Rules

```sql
WITH RECURSIVE
bounds AS (
    SELECT
        DATE '2026-11-10' AS start_day,
        DATE '2026-11-17' AS end_exclusive
),
calendar(day_value) AS (
    SELECT b.start_day
    FROM bounds AS b
    WHERE b.start_day < b.end_exclusive

    UNION ALL

    SELECT c.day_value + 1
    FROM calendar AS c
    CROSS JOIN bounds AS b
    WHERE c.day_value + 1 < b.end_exclusive
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

Here `bounds` is **also a CTE**, used to name the two boundaries. Both branches of the recursive CTE reference it.

If you change `start_day = DATE '2026-11-17'` and `end_exclusive = DATE '2026-11-17'`:

- The anchor emits no rows because `start_day < end_exclusive` is FALSE.
- The recursive branch has no input rows to step from.
- The result is an **empty set**, matching `[start, end)` semantics.

In an application, replace date literals with **`DATE`-typed parameters** bound by your driver. Never concatenate user input strings directly into SQL.

## 6. Generating Every Day in a Month, Including Leap Months

To generate a month's calendar, never hardcode "every month has 30 days." Use **start of current month** and **start of next month**.

Example for leap-year February **2024**:

```sql
WITH RECURSIVE
bounds AS (
    SELECT
        DATE '2024-02-01' AS month_start,
        DATE '2024-03-01' AS next_month_start
),
calendar(day_value) AS (
    SELECT month_start
    FROM bounds
    WHERE month_start < next_month_start

    UNION ALL

    SELECT c.day_value + 1
    FROM calendar AS c
    CROSS JOIN bounds AS b
    WHERE c.day_value + 1 < b.next_month_start
)
SELECT
    day_value,
    EXTRACT(ISODOW FROM day_value)::INTEGER AS iso_weekday
FROM calendar
ORDER BY day_value;
```

The result has **29 days**, including **2024-02-29**.

- `EXTRACT(ISODOW FROM day_value)` in PostgreSQL returns **1 = Monday** through **7 = Sunday**.
- The `::INTEGER` cast is PostgreSQL syntax; use `CAST(... AS INTEGER)` for more portable SQL.

Changing the bounds to `2025-02-01` and `2025-03-01` yields **28 days**, as 2025 is not a leap year.

### 6.1. Selecting Only Weekdays (Monday to Friday)

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT
    day_value
FROM calendar
WHERE EXTRACT(ISODOW FROM day_value) BETWEEN 1 AND 5
ORDER BY day_value;
```

For Nov 10–16, 2026, this returns **Nov 10, 11, 12, 13, 16**, excluding **Saturday Nov 14** and **Sunday Nov 15**.

**Do not assume "Monday through Friday" always equals "actual business days"**: public holidays, make-up days, store-specific schedules, and shift calendars require a **business calendar table** with dedicated attributes. A recursive CTE generates dates, not your company's holiday schedule.

### 6.2. Generating Weekly Checkpoints Instead of Daily Rows

Example generating the start date of every 7-day period:

```sql
WITH RECURSIVE week_starts(day_value) AS (
    SELECT DATE '2026-11-02'

    UNION ALL

    SELECT day_value + 7
    FROM week_starts
    WHERE day_value + 7 < DATE '2026-12-01'
)
SELECT day_value AS week_start
FROM week_starts
ORDER BY day_value;
```

Result: `2026-11-02`, `2026-11-09`, `2026-11-16`, `2026-11-23`, `2026-11-30`.

If a problem requires **ISO weeks**, define the Monday week start and cross-month/cross-year boundaries explicitly. Stepping by 7 days merely produces **7-day intervals from the anchor**, which does not automatically align with every business's weekly calendar.

## 7. Practice Dataset: Daily Orders

Create a table with order date, store, status, and amount. The dataset is designed to have **days with no PAID orders**, even when orders in other statuses exist.

Run these table-creation and insert statements **once in a practice database**.

```sql
CREATE TABLE lesson227_orders (
    order_id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL,
    ordered_on DATE NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);

INSERT INTO lesson227_orders (
    order_id,
    store_id,
    ordered_on,
    order_status,
    amount
)
VALUES
    (1, 1, DATE '2026-11-10', 'PAID',     100000.00),
    (2, 1, DATE '2026-11-10', 'PAID',      50000.00),
    (3, 1, DATE '2026-11-12', 'PENDING',   70000.00),
    (4, 1, DATE '2026-11-13', 'PAID',      40000.00),
    (5, 2, DATE '2026-11-10', 'PAID',      80000.00),
    (6, 2, DATE '2026-11-14', 'PAID',     120000.00),
    (7, 2, DATE '2026-11-14', 'REFUNDED',  30000.00),
    (8, 2, DATE '2026-11-16', 'PAID',      90000.00),
    (9, 1, DATE '2026-11-17', 'PAID',      60000.00);
```

In the period **from Nov 10 through Nov 16, 2026**, rows matching `order_status = 'PAID'` are orders **1, 2, 4, 5, 6, 8**:

| Date | PAID orders | Order count | Revenue |
|---|---|---:|---:|
| Nov 10 | 1, 2, 5 | 3 | 230,000 |
| Nov 11 | None | 0 | 0 |
| Nov 12 | None (order 3 is PENDING) | 0 | 0 |
| Nov 13 | 4 | 1 | 40,000 |
| Nov 14 | 6 (order 7 is REFUNDED) | 1 | 120,000 |
| Nov 15 | None | 0 | 0 |
| Nov 16 | 8 | 1 | 90,000 |

Total: **6 PAID orders, 480,000** in this period. Order 9 on Nov 17 is **outside the period** and excluded.

## 8. Why GROUP BY Alone Does Not Produce Missing Dates

Querying the table directly:

```sql
SELECT
    ordered_on,
    COUNT(*) AS paid_order_count,
    SUM(amount) AS paid_amount
FROM lesson227_orders
WHERE order_status = 'PAID'
  AND ordered_on >= DATE '2026-11-10'
  AND ordered_on <  DATE '2026-11-17'
GROUP BY ordered_on
ORDER BY ordered_on;
```

The result has only **4 rows**, for Nov 10, 13, 14, and 16. SQL does not invent groups for days **that have no PAID rows**.

To produce groups for Nov 11, 12, and 15, we must **generate the calendar**, then join it with the aggregated set.

### 8.1. Calendar CTE and Order Aggregation CTE

```sql
WITH RECURSIVE
calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
),
paid_daily AS (
    SELECT
        ordered_on,
        COUNT(*) AS paid_order_count,
        SUM(amount) AS paid_amount
    FROM lesson227_orders
    WHERE order_status = 'PAID'
      AND ordered_on >= DATE '2026-11-10'
      AND ordered_on <  DATE '2026-11-17'
    GROUP BY ordered_on
)
SELECT
    c.day_value,
    COALESCE(p.paid_order_count, 0) AS paid_order_count,
    COALESCE(p.paid_amount, 0) AS paid_amount
FROM calendar AS c
LEFT JOIN paid_daily AS p
    ON p.ordered_on = c.day_value
ORDER BY c.day_value;
```

Result:

| day_value | paid_order_count | paid_amount |
|---|---:|---:|
| 2026-11-10 | 3 | 230000 |
| 2026-11-11 | 0 | 0 |
| 2026-11-12 | 0 | 0 |
| 2026-11-13 | 1 | 40000 |
| 2026-11-14 | 1 | 120000 |
| 2026-11-15 | 0 | 0 |
| 2026-11-16 | 1 | 90000 |

### 8.2. Distinct Roles of the Two CTEs

- `calendar`: guarantees **one row per day** in the period, independent of orders.
- `paid_daily`: aggregates **only PAID orders**, at most one row per day with orders.
- `LEFT JOIN`: preserves **every day** from `calendar`, even when `paid_daily` has no row for that day.
- `COALESCE`: turns missing post-`LEFT JOIN` values into 0 per display rules.

`calendar` is the **complete date key set**; `paid_daily` is the **potentially sparse actual metrics set**.

### 8.3. Why Filter Placement Matters

If you write:

```sql
-- Wrong if you want to retain every day in the calendar.
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1 FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT
    c.day_value,
    COUNT(o.order_id)
FROM calendar AS c
LEFT JOIN lesson227_orders AS o
    ON o.ordered_on = c.day_value
WHERE o.order_status = 'PAID'
GROUP BY c.day_value;
```

`WHERE o.order_status = 'PAID'` discards rows where `LEFT JOIN` padded `NULL` for orderless days. Nov 12, which has only a `PENDING` order, is also dropped. The result is no longer a complete calendar.

A direct correct alternative places the status filter inside `ON`:

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1 FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT
    c.day_value,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.amount), 0) AS paid_amount
FROM calendar AS c
LEFT JOIN lesson227_orders AS o
    ON o.ordered_on = c.day_value
   AND o.order_status = 'PAID'
GROUP BY c.day_value
ORDER BY c.day_value;
```

On the sample data, this matches `calendar LEFT JOIN paid_daily`. When a report combines multiple metrics or joins additional one-to-many tables, **pre-aggregating each source** generally gives better control against accidental row multiplication.

## 9. Watch Out for `COUNT(*)` After `LEFT JOIN`

A common buggy query:

```sql
SELECT
    c.day_value,
    COUNT(*) AS rows_after_join
FROM calendar AS c
LEFT JOIN paid_daily AS p
    ON p.ordered_on = c.day_value
GROUP BY c.day_value;
```

Here `calendar` and `paid_daily` refer to the CTEs from the previous example; the snippet just illustrates counting behavior.

Days without a `paid_daily` match are still retained by `LEFT JOIN` as **one row with `NULL` right-side columns**, so `COUNT(*)` evaluates to **1**, not 0.

When joining directly against `orders` to count orders, use:

```sql
COUNT(o.order_id)
```

because `COUNT(column)` ignores `NULL` values on the orders side. When using pre-aggregated `paid_daily` (one row per day), use:

```sql
COALESCE(p.paid_order_count, 0)
```

without re-counting already-aggregated rows.

**Calendar generation solves missing dates; choosing the right count expression remains an independent decision.**

## 10. Finding Days with No PAID Orders

Sometimes you do not need the entire calendar—just **the empty days** within the range.

Use a recursive calendar with `NOT EXISTS`:

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT c.day_value
FROM calendar AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson227_orders AS o
    WHERE o.ordered_on = c.day_value
      AND o.order_status = 'PAID'
)
ORDER BY c.day_value;
```

Result:

```text
2026-11-11
2026-11-12
2026-11-15
```

`NOT EXISTS` directly asks: **"Are there zero PAID orders on this day?"**

Nov 12 counts as empty under the **PAID order** definition even though it has a `PENDING` order. If the requirement is "days with zero orders of any status," remove `AND o.order_status = 'PAID'` from the subquery; Nov 12 then disappears from the empty-day list.

### 10.1. Alternative with `LEFT JOIN`

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1 FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT c.day_value
FROM calendar AS c
LEFT JOIN lesson227_orders AS o
    ON o.ordered_on = c.day_value
   AND o.order_status = 'PAID'
WHERE o.order_id IS NULL
ORDER BY c.day_value;
```

This likewise returns **Nov 11, 12, and 15**.

The condition `o.order_status = 'PAID'` must sit in `ON` to define **which PAID rows qualify as matches**. `WHERE o.order_id IS NULL` then keeps only days **with no matching PAID order**.

Because `o.order_id` is a non-`NULL` primary key, `IS NULL` accurately indicates **no matching row on the right side**.

## 11. Generating a Per-Store Calendar: Intentional CROSS JOIN

A real requirement might ask: "For **each store**, show PAID revenue for **each day** of the period, including days with no orders."

Now you need the **Cartesian skeleton**:

\[
\text{Stores} \times \text{Days}.
\]

Our sample data has stores 1 and 2; let us add store 3 **with no orders in the table** to illustrate zeros. The store list is defined in the `stores` CTE, independent of whether a store has orders.

```sql
WITH RECURSIVE
stores(store_id) AS (
    VALUES (1), (2), (3)
),
calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
),
paid_by_store_day AS (
    SELECT
        store_id,
        ordered_on,
        COUNT(*) AS paid_orders,
        SUM(amount) AS paid_amount
    FROM lesson227_orders
    WHERE order_status = 'PAID'
      AND ordered_on >= DATE '2026-11-10'
      AND ordered_on <  DATE '2026-11-17'
    GROUP BY store_id, ordered_on
)
SELECT
    s.store_id,
    c.day_value,
    COALESCE(p.paid_orders, 0) AS paid_orders,
    COALESCE(p.paid_amount, 0) AS paid_amount
FROM stores AS s
CROSS JOIN calendar AS c
LEFT JOIN paid_by_store_day AS p
    ON p.store_id = s.store_id
   AND p.ordered_on = c.day_value
ORDER BY s.store_id, c.day_value;
```

There are **3 stores × 7 days = 21 rows**. Store 3 appears on all seven days with zero metrics. Notable rows:

| store_id | Date | PAID orders | Amount |
|---:|---|---:|---:|
| 1 | Nov 10 | 2 | 150,000 |
| 1 | Nov 12 | 0 | 0 |
| 1 | Nov 13 | 1 | 40,000 |
| 2 | Nov 10 | 1 | 80,000 |
| 2 | Nov 14 | 1 | 120,000 |
| 2 | Nov 16 | 1 | 90,000 |
| 3 | Every day in period | 0 | 0 |

This is an **intentional `CROSS JOIN`**: we want every store–day combination before attaching metrics.

### 11.1. Be Careful with Large Combinations

With **10,000 stores × 3,650 days**, you generate **36.5 million combinations** before applying any further filters. If you only need active stores or the last 30 days, narrow the store set and date range upfront.

In systems with many stores, combine the calendar with a **store table filtered by active dates**, or use another reporting strategy, to avoid generating unnecessary rows.

## 12. Using a Complete Calendar for Consecutive-Day Windows

Window functions like `SUM(...) OVER (...)` are powerful, but remember **`ROWS` counts present rows**.

If the orders table only has rows on Nov 10, 13, 14, and 16, "two preceding rows" does not mean "two preceding calendar days."

Build **one row per calendar day** before computing a three-day window:

```sql
WITH RECURSIVE
calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
),
paid_daily AS (
    SELECT
        ordered_on,
        SUM(amount) AS paid_amount
    FROM lesson227_orders
    WHERE order_status = 'PAID'
      AND ordered_on >= DATE '2026-11-10'
      AND ordered_on <  DATE '2026-11-17'
    GROUP BY ordered_on
),
full_daily AS (
    SELECT
        c.day_value,
        COALESCE(p.paid_amount, 0) AS paid_amount
    FROM calendar AS c
    LEFT JOIN paid_daily AS p
        ON p.ordered_on = c.day_value
)
SELECT
    day_value,
    paid_amount,
    SUM(paid_amount) OVER (
        ORDER BY day_value
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS revenue_last_up_to_3_days
FROM full_daily
ORDER BY day_value;
```

Result:

| Date | Daily revenue | Sum over up to 3 most recent calendar days |
|---|---:|---:|
| Nov 10 | 230,000 | 230,000 |
| Nov 11 | 0 | 230,000 |
| Nov 12 | 0 | 230,000 |
| Nov 13 | 40,000 | 40,000 |
| Nov 14 | 120,000 | 160,000 |
| Nov 15 | 0 | 160,000 |
| Nov 16 | 90,000 | 210,000 |

Explaining **Nov 16**: the window covers **Nov 14, 15, and 16**, so the sum is `120000 + 0 + 90000 = 210000`.

At the **start of the series**, the window does not yet have three days in the generated set: Nov 10 sees only one row, and Nov 11 sees two rows. If business logic needs a **full three-day window** starting on Nov 10, generate Nov 8 and Nov 9 as lookback data before computing the window, then filter display rows from Nov 10 onward.

**Warning:** the same `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` over a set containing **only days with revenue** computes three **days with data**, not three **consecutive calendar days**. Filling the calendar first resolves this discrepancy.

## 13. Parameterized Calendars and Application-Side Range Guards

In applications, start and end dates are typically chosen by users. A safe strategy is:

1. Parse inputs into **`DATE`** at the application/driver layer.
2. Define explicit **`start_day`** and **`end_exclusive`** boundaries.
3. Validate `start_day < end_exclusive` and ensure the span is not excessive.
4. Bind properly typed parameters; never concatenate strings into SQL.
5. Generate dates only within the validated bounds.

PostgreSQL example with hypothetical parameters `:start_day` and `:end_exclusive` (application-layer binding notation, **not literal syntax to paste directly into `psql`**):

```sql
WITH RECURSIVE
bounds AS (
    SELECT
        CAST(:start_day AS DATE) AS start_day,
        CAST(:end_exclusive AS DATE) AS end_exclusive
),
calendar(day_value) AS (
    SELECT b.start_day
    FROM bounds AS b
    WHERE b.start_day < b.end_exclusive

    UNION ALL

    SELECT c.day_value + 1
    FROM calendar AS c
    CROSS JOIN bounds AS b
    WHERE c.day_value + 1 < b.end_exclusive
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

In PostgreSQL JDBC `PreparedStatement`, the standard placeholder is `?`. When writing real JDBC SQL, use `?` and pass `LocalDate`/`java.sql.Date` rather than assuming driver support for named `:start_day`.

### 13.1. Java Example Validating Period Start and End

```java
import java.time.LocalDate;

LocalDate startDay = LocalDate.of(2026, 11, 10);
LocalDate endExclusive = LocalDate.of(2026, 11, 17);

if (!startDay.isBefore(endExclusive)) {
    throw new IllegalArgumentException(
            "Start date must be before end date"
    );
}

long dayCount =
        java.time.temporal.ChronoUnit.DAYS.between(
                startDay, endExclusive);

if (dayCount > 366) {
    throw new IllegalArgumentException(
            "Date range exceeds report limit"
    );
}
```

This is **application-side validation** before sending the query to the DBMS; it does not depend on how PostgreSQL evaluates recursion. When business rules allow an empty range to return 0 rows instead of throwing an error, handle it per your API contract.

### 13.2. Why Range Validation Matters

A reporting tool allowing any range from 1900 to 2100 can generate over 73,000 date rows. That alone is modest, yet **joining every date with thousands of stores, products, or customer segments** produces a massive row count.

Enforcing bounds inside the recursive query and **capping business inputs** manages resources far more cleanly than waiting for the DBMS to abort.

## 14. DATE, TIMESTAMP, and Time Zones: What Is "One Day"?

**Generating `DATE` sequences** and **generating `TIMESTAMPTZ` instants** are two different problems.

- `DATE '2026-11-14'` represents a **calendar date** with no timezone.
- `TIMESTAMP '2026-11-14 00:00:00'` is a date-time without timezone.
- `TIMESTAMPTZ` in PostgreSQL represents an **instant on the timeline**, typically formatted in the session timezone.

If a report asks for "Nov 14 in Vietnam time," that is the **interval between two midnights in `Asia/Ho_Chi_Minh`**, not automatically UTC date Nov 14.

### 14.1. One Instant Can Fall on Two Different Dates

```sql
SELECT
    TIMESTAMPTZ '2026-11-13 17:30:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS vietnam_time,
    TIMESTAMPTZ '2026-11-13 17:30:00+00'
        AT TIME ZONE 'UTC' AS utc_time;
```

The two displayed values are:

- Vietnam time: **2026-11-14 00:30:00**.
- UTC time: **2026-11-13 17:30:00**.

Thus, the same event can belong to Nov 14 in a Vietnam report while belonging to Nov 13 in a UTC report.

### 14.2. Using a DATE Calendar Skeleton and Converting Daily Bounds to Instants

Suppose you have `events(event_id, happened_at TIMESTAMPTZ, status)` and need **daily counts in Vietnam time**, including days with zero events.

Query pattern:

```sql
-- Design example: requires an events table with the specified columns.
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT
    c.day_value,
    COUNT(e.event_id) AS event_count
FROM calendar AS c
LEFT JOIN events AS e
    ON e.happened_at >= (
           c.day_value::TIMESTAMP
           AT TIME ZONE 'Asia/Ho_Chi_Minh'
       )
   AND e.happened_at < (
           (c.day_value + 1)::TIMESTAMP
           AT TIME ZONE 'Asia/Ho_Chi_Minh'
       )
   AND e.status = 'CONFIRMED'
GROUP BY c.day_value
ORDER BY c.day_value;
```

Each `c.day_value` is converted into **two instants**:

1. Local midnight at the start of the day.
2. Local midnight at the start of the next day.

The condition `>= start AND < end` ensures an event falling exactly on midnight **is never counted in two days**.

In PostgreSQL, applying `AT TIME ZONE 'Asia/Ho_Chi_Minh'` to a `TIMESTAMP` interprets that local wall-clock time as a `TIMESTAMPTZ`, matching the type of `happened_at`.

### 14.3. Do Not Assume Every Local Day Lasts Exactly 24 Hours

In regions observing daylight saving time (DST), such as `America/New_York`, a local calendar day can last **23 or 25 elapsed hours**.

When building a local-date calendar, increment **`DATE` by one day**, then convert **each local midnight** to an instant. Never take a `TIMESTAMPTZ` and blindly add `INTERVAL '24 hours'` to represent the start of the next day in all time zones.

A date-generating recursive CTE produces **local calendar dates in order**; timezone semantics are then applied when matching timestamped events to each day.

## 15. When PostgreSQL Has `generate_series`: Often Simpler Than Recursion

In PostgreSQL, `generate_series` directly produces number or timestamp sequences. When you only need an **evenly spaced sequence with a fixed step**, it is usually **shorter, clearer, and more suitable** than writing a recursive CTE.

### 15.1. Generating Number Sequences

```sql
SELECT n
FROM generate_series(1, 10, 1) AS g(n)
ORDER BY n;
```

Result: numbers `1` through `10`.

Parameters:

1. `start`: starting value.
2. `stop`: **end value, included if it lands on the step grid**.
3. `step`: increment/decrement step.

`generate_series(2, 17, 3)` returns `2, 5, 8, 11, 14, 17`.

When `start > stop` with a positive step, the function returns an **empty set**. With a negative step, it generates a descending sequence:

```sql
SELECT n
FROM generate_series(10, 0, -2) AS g(n)
ORDER BY n DESC;
```

Result: `10, 8, 6, 4, 2, 0`.

Never pass step `0`; PostgreSQL raises an error for a zero step.

### 15.2. Generating Date Sequences

`generate_series` has a timestamp overload taking an `INTERVAL` step; cast bounds to `TIMESTAMP` and cast output back to `DATE`:

```sql
SELECT
    g.day_timestamp::DATE AS day_value
FROM generate_series(
    TIMESTAMP '2026-11-10 00:00:00',
    TIMESTAMP '2026-11-16 00:00:00',
    INTERVAL '1 day'
) AS g(day_timestamp)
ORDER BY day_value;
```

This also produces Nov 10–16, 2026.

The function takes an **inclusive upper bound**. If your application uses `[start_day, end_exclusive)`, subtract one day from the end date **when inputs are `DATE`**, after verifying the range is non-empty.

Example for November 2026:

```sql
SELECT g.dt::DATE AS day_value
FROM generate_series(
    TIMESTAMP '2026-11-01 00:00:00',
    TIMESTAMP '2026-11-30 00:00:00',
    INTERVAL '1 day'
) AS g(dt)
ORDER BY day_value;
```

To avoid computing the last day of the month manually, derive bounds from `DATE`:

```sql
WITH bounds AS (
    SELECT
        DATE '2026-11-01' AS month_start,
        DATE '2026-12-01' AS next_month_start
)
SELECT g.dt::DATE AS day_value
FROM bounds AS b
CROSS JOIN LATERAL generate_series(
    b.month_start::TIMESTAMP,
    (b.next_month_start - 1)::TIMESTAMP,
    INTERVAL '1 day'
) AS g(dt)
ORDER BY day_value;
```

This is **non-recursive** in PostgreSQL and returns all 30 days of November.

### 15.3. Quick Comparison of Both Approaches

| Criterion | `WITH RECURSIVE` | PostgreSQL `generate_series` |
|---|---|---|
| Generating numbers 1..100 | Write anchor, `UNION ALL`, termination condition | `generate_series(1,100)` |
| Generating daily dates | Increment `DATE + 1` | Timestamp overload + `INTERVAL '1 day'` |
| Fixed step | Yes | Yes; usually shorter |
| Next step depends on previous state/calculation | **More flexible** | Usually less suitable |
| Custom termination condition | Must manage explicitly | Function boundary behavior is built-in |
| Cross-DBMS portability | Based on recursive CTE pattern, adjust syntax | Engine-specific function, not portable |
| Large or frequent sequences | Can incur recursion overhead | Often a strong choice |
| Calendars with company holidays/workdays | Needs external data | Also needs external data |

**Practical choice in PostgreSQL:** if you only need an evenly spaced number or date sequence, **consider `generate_series` first**. Learning recursive CTEs remains essential because they express state-dependent generation and generalize to richer problems.

## 16. When Should You Use a Calendar Table Instead of Regenerating?

A **calendar table** pre-stores every date along with attributes shared across many reports:

```text
calendar_date
-------------
day_date
iso_weekday
iso_week_number
month_number
quarter_number
year_number
is_weekend
is_business_day
is_public_holiday
fiscal_period
...
```

Design example:

```sql
CREATE TABLE lesson227_calendar_dimension (
    day_date DATE PRIMARY KEY,
    is_business_day BOOLEAN NOT NULL,
    fiscal_year INTEGER,
    fiscal_period INTEGER
);
```

In production systems, the calendar table must be **populated and maintained according to business rules**. This lesson does not automatically populate holidays or fiscal years into this illustrative table.

### 16.1. A Calendar Table Is Useful When

- Many reports share the same daily, weekly, and monthly periods.
- You need **public holidays**, **compensatory off-days**, or **regional workdays**.
- You need custom fiscal calendars, retail weeks, or fiscal years misaligned with calendar years.
- You need to join date attributes against large fact tables in analytics systems.
- Calendars vary by **region or organizational unit** with rule/version management.

### 16.2. When Is a Calendar Table Unnecessary?

If you only need a quick ad-hoc query over 7 days, creating and maintaining a permanent table is overkill. `generate_series` or a recursive CTE is enough.

### 16.3. Do Not Assume Holidays Are Just `EXTRACT(DOW)`

`EXTRACT(ISODOW ...) BETWEEN 1 AND 5` only checks **Monday–Friday**; it does not account for:

- Public holidays falling on weekdays.
- Observed/compensatory days off.
- Special weekend working days.
- Store-specific special closures.

A curated business calendar table with authoritative data and an owner responsible for updates is far better than weekday arithmetic.

## 17. Tally Tables (Numbers Tables) as Another Option

Besides calendar tables, many systems maintain a reusable **table of consecutive integers**, commonly called a *numbers table* or *tally table*.

A tally table stores:

```text
n
--
0
1
2
3
4
5
...
```

From it you can derive dates:

```sql
-- Design example; assumes a numbers(n) table exists.
SELECT
    DATE '2026-11-10' + n AS day_value
FROM numbers
WHERE n BETWEEN 0 AND 6
ORDER BY n;
```

A tally table requires no runtime recursion once populated and maintained. However:

- You must ensure the sequence is contiguous with no gaps.
- Its maximum number must cover the required range.
- For small applications, adding such a table may be unnecessary.

One advantage of a tally table is supporting **many kinds of sequences**: dates, weeks, character positions in strings, combinatorial patterns, and more. In PostgreSQL, however, `generate_series` usually meets these needs conveniently without storing a separate numbers table.

## 18. Generating Time Intervals: Hours and Minutes

Recursive thinking can also generate hourly slots, provided you specify the **temporal type** and **step unit**.

Example generating hourly slots within a day using timezone-less `TIMESTAMP`:

```sql
WITH RECURSIVE hourly_slots(slot_start) AS (
    SELECT TIMESTAMP '2026-11-14 08:00:00'

    UNION ALL

    SELECT slot_start + INTERVAL '1 hour'
    FROM hourly_slots
    WHERE slot_start + INTERVAL '1 hour'
          < TIMESTAMP '2026-11-14 13:00:00'
)
SELECT slot_start
FROM hourly_slots
ORDER BY slot_start;
```

Result: `08:00`, `09:00`, `10:00`, `11:00`, `12:00` — five slots, each representing `[slot_start, slot_start + 1 hour)`.

### 18.1. Half-Open Intervals Prevent Boundary Double-Counting

If shifts are:

- `[08:00,09:00)`
- `[09:00,10:00)`
- `[10:00,11:00)`

then an event at exactly `09:00` belongs only to the second shift, never counted twice.

### 18.2. Time-Zone-Aware Shifts

In DST zones, some local hours **do not exist** or occur **twice** during transitions. If the goal is elapsed hours on the physical timeline, design around `TIMESTAMPTZ` instants and explicit timezone rules; if the goal is **fixed local shift times**, define explicit transition-day handling.

Never blindly "add exactly one hour" for all shift calendars across DST transitions. For daily calendars, generating `DATE` first and converting each local midnight to an instant in the target timezone is much clearer.

## 19. Syntax Comparison Across Database Management Systems

Not every DBMS writes `WITH RECURSIVE` or date addition like PostgreSQL.

| DBMS | Recursive CTE syntax | Notes |
|---|---|---|
| **PostgreSQL** | `WITH RECURSIVE` | `DATE + 1` advances one day; `generate_series` is very handy |
| **MySQL 8.0+** | `WITH RECURSIVE` | Typically uses `DATE_ADD(..., INTERVAL 1 DAY)`; depth capped by `cte_max_recursion_depth` |
| **SQLite** | `WITH RECURSIVE` | Commonly stores ISO text dates and uses `date(value, '+1 day')` |
| **SQL Server** | `WITH` (no `RECURSIVE` keyword) | `DATEADD(day,1,...)`; optional `OPTION (MAXRECURSION n)`; `GENERATE_SERIES` in compatible versions |
| **Oracle Database** | Recursive subquery factoring via `WITH` in many versions | Own syntax and limits; also has alternative sequence methods |

### 19.1. MySQL 8.0+

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 10
)
SELECT n
FROM numbers
ORDER BY n;
```

Generating dates:

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE('2026-11-10')

    UNION ALL

    SELECT DATE_ADD(day_value, INTERVAL 1 DAY)
    FROM calendar
    WHERE day_value < DATE('2026-11-16')
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

MySQL enforces `cte_max_recursion_depth` to limit recursion steps (commonly **1000** by default in MySQL 8.0). Do not treat it as a business condition; for longer ranges, adjust it thoughtfully or pick another generation strategy.

### 19.2. SQL Server

In T-SQL, recursive CTEs use `WITH` **without the `RECURSIVE` keyword**:

```sql
WITH numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM numbers
    WHERE n < 10
)
SELECT n
FROM numbers
ORDER BY n
OPTION (MAXRECURSION 100);
```

Advancing dates uses `DATEADD`:

```sql
WITH calendar(day_value) AS (
    SELECT CAST('2026-11-10' AS date)

    UNION ALL

    SELECT DATEADD(day, 1, day_value)
    FROM calendar
    WHERE day_value < CAST('2026-11-16' AS date)
)
SELECT day_value
FROM calendar
ORDER BY day_value
OPTION (MAXRECURSION 100);
```

In SQL Server, the default recursion limit is typically **100**, adjustable within valid bounds via `OPTION (MAXRECURSION n)`. `MAXRECURSION 0` removes that cap, which **does not guarantee termination**; keep proper stopping conditions.

Recent SQL Server versions provide `GENERATE_SERIES` (introduced in SQL Server 2022, under compatible database compatibility levels) for generating number sequences without a recursive CTE.

### 19.3. SQLite

SQLite commonly represents dates as ISO strings `YYYY-MM-DD` and provides `date` to compute the next day:

```sql
WITH RECURSIVE calendar(day_value) AS (
    VALUES ('2026-11-10')

    UNION ALL

    SELECT date(day_value, '+1 day')
    FROM calendar
    WHERE day_value < '2026-11-16'
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

String comparison works as **calendar date** comparison here only because every value uses normalized ISO `YYYY-MM-DD` formatting. Mixing `DD/MM/YYYY`, timestamps with varying offsets, or unpadded strings breaks chronological lexicographical order.

### 19.4. Oracle Database

Oracle supports recursive subquery factoring in `WITH`, with syntax differing slightly from PostgreSQL. Illustrative number sequence on supported versions:

```sql
WITH numbers(n) AS (
    SELECT 1 FROM dual

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 10
)
SELECT n
FROM numbers
ORDER BY n;
```

Oracle also has its own idioms for generating sequences, such as hierarchical queries with `CONNECT BY LEVEL`; do not copy PostgreSQL's `WITH RECURSIVE` syntax mechanically into every Oracle version.

## 20. Performance: Sequence Generation Cost and Report JOIN Cost

Generating 7 or 30 days is trivial. Still, watch out for:

1. **Row count generated:** 30 days differs vastly from 30 million numbers.
2. **Step size:** 1-second steps across 10 years produce hundreds of millions of rows.
3. **Group count multiplied by calendar:** 1,000 stores × 365 days = 365,000 combinations.
4. **JOIN pattern:** joining every day directly to a huge event table can trigger many lookups.
5. **Source filtering:** filtering status and date ranges early avoids scanning unnecessary data.
6. **Indexes:** date, store, and status columns may need indexes aligned with your workload.

Illustrative index in PostgreSQL:

```sql
CREATE INDEX lesson227_orders_status_day_idx
    ON lesson227_orders (order_status, ordered_on);
```

If reports frequently filter by **store and date**, consider an index on `(store_id, ordered_on)` or another suitable composite key. Base index choices on real queries, selectivity, and write overhead.

### 20.1. Using EXPLAIN to Inspect the Query Plan

```sql
EXPLAIN
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT
    c.day_value,
    COUNT(o.order_id)
FROM calendar AS c
LEFT JOIN lesson227_orders AS o
    ON o.ordered_on = c.day_value
   AND o.order_status = 'PAID'
GROUP BY c.day_value
ORDER BY c.day_value;
```

The plan may include recursive steps, source scans, joins, and aggregation; PostgreSQL can display nodes such as `Recursive Union` or `WorkTable Scan`. Index usage depends on row counts and statistics; on a tiny 9-row table, a sequential scan is expected and faster.

`EXPLAIN ANALYZE` **actually executes the query** to measure timings. Use it only when safe and when you understand the query's side effects and cost.

### 20.2. Not Every Sequence Query Benefits Most from a Recursive CTE

Recursive CTEs shine when **the next step depends on the previous step's result**, whereas for fixed-step date sequences, `generate_series` or a calendar table is often simpler and lower-overhead.

A simple rule of thumb:

- **Short, simple sequence:** use your DBMS's clearest idiom.
- **PostgreSQL and regular sequence:** consider `generate_series` first.
- **Complex, state-dependent generation rule:** a recursive CTE fits well.
- **Repeated business calendar with extra attributes:** a calendar dimension table usually wins.

## 21. Common Mistakes When Generating Sequences and Calendars

### Mistake 1. Missing Termination Condition

```sql
-- Do not execute: may not terminate.
WITH RECURSIVE n(x) AS (
    SELECT 1
    UNION ALL
    SELECT x + 1 FROM n
)
SELECT COUNT(*) FROM n;
```

**Fix:** define an explicit end value and bounding predicate in the recursive member.

### Mistake 2. Off-by-One Boundary Error

```sql
-- Generates the 17th as well, even though the goal is only through the 16th:
WHERE day_value < DATE '2026-11-17'
```

With `SELECT day_value + 1`, testing current value `< 17` allows **16 + 1 = 17**. Fix it to `day_value < DATE '2026-11-16'`, or test the next value `day_value + 1 < DATE '2026-11-17'`.

### Mistake 3. Anchor Emits a Row Despite an Empty Range

```sql
WITH RECURSIVE n(x) AS (
    SELECT 10
    UNION ALL
    SELECT x + 1 FROM n WHERE x < 5
)
SELECT x FROM n;
```

Returns **10**, even though `[10,5)` should be empty. Check `start < end_exclusive` in the anchor as well.

### Mistake 4. Recursive Branch Makes No Progress Toward the Bound

```sql
-- Dangerous: n always stays 1, condition is always true.
WITH RECURSIVE n(x) AS (
    SELECT 1
    UNION ALL
    SELECT x FROM n WHERE x < 10
)
SELECT COUNT(*) FROM n;
```

With no progression, the query may never terminate. Ensure a clear step moving in the right direction and guard against loops.

### Mistake 5. Relying on Outer LIMIT to "Prevent Infinite Loops"

An outer `LIMIT` is not safe in the presence of `ORDER BY`, `JOIN`, `COUNT`, or different optimizer choices. Always put the stopping condition in the recursive member.

### Mistake 6. Assuming GROUP BY Invents Zero-Activity Dates

`GROUP BY ordered_on` only creates groups for **dates present in the data**. To show zero-count dates, generate an independent calendar and `LEFT JOIN`.

### Mistake 7. Using INNER JOIN with the Calendar and Losing Empty Dates

```sql
FROM calendar AS c
JOIN paid_daily AS p
    ON p.ordered_on = c.day_value
```

`INNER JOIN` keeps only dates with data. For a full calendar, use `LEFT JOIN` with `calendar` on the left.

### Mistake 8. Filtering Right-Side Columns in WHERE

```sql
-- May drop days without PAID orders.
FROM calendar AS c
LEFT JOIN lesson227_orders AS o
    ON o.ordered_on = c.day_value
WHERE o.order_status = 'PAID'
```

This null-rejecting predicate discards rows that became `NULL` after `LEFT JOIN`. To preserve the full calendar, put the status filter in `ON` or inside a pre-aggregation CTE before joining.

### Mistake 9. Using `COUNT(*)` to Count Orders After `LEFT JOIN`

Empty days still retain one row from the calendar, so `COUNT(*)` returns 1. Use `COUNT(o.order_id)` or pre-aggregated counts from a CTE.

### Mistake 10. Using `ROWS` Before Filling Missing Dates

The window `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` counts **rows**, not **calendar days**. If the table only has active days, "3 rows" can span many calendar days. Build a contiguous daily calendar first.

### Mistake 11. Confusing a Calendar Day with 24 Elapsed Hours

Especially in DST zones, local days can be 23 or 25 hours long. Generate a `DATE` calendar and convert each midnight boundary into an instant in the reporting timezone.

### Mistake 12. Creating an Oversized Store × Date Combination

`CROSS JOIN` is useful for reporting every store–day, but row count equals the product of both sets. Filter ranges appropriately and check scalability.

### Mistake 13. Forcing a Recursive CTE When the DBMS Has a Dedicated Function

In PostgreSQL, `generate_series(1, 100)` is shorter and clearer than a multi-line recursive CTE. Pick the right tool rather than treating recursion as mandatory.

### Mistake 14. Treating Generation Order as Guaranteed Display Order

Even when generated values increase from 1 to N, always add when displaying results:

```sql
ORDER BY n;
```

Do not rely on internal recursive evaluation order as a guarantee of result order. The outermost `ORDER BY` defines the order consumers receive.

## 22. Practice Exercises with Solutions

Exercises use PostgreSQL and the `lesson227_orders` table from section 7 whenever `FROM lesson227_orders` appears. Predict the output before reading the answer.

### Exercise 1. Generate Numbers 1 to 8

**Task:** use `WITH RECURSIVE` to generate eight rows from `1` to `8`.

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM numbers
    WHERE n < 8
)
SELECT n
FROM numbers
ORDER BY n;
```

**Answer:** `1, 2, 3, 4, 5, 6, 7, 8`. Anchor 1 counts as the first row.

### Exercise 2. Generate Multiples of 5 Not Exceeding 30

```sql
WITH RECURSIVE multiples(n) AS (
    SELECT 5
    UNION ALL
    SELECT n + 5
    FROM multiples
    WHERE n + 5 <= 30
)
SELECT n
FROM multiples
ORDER BY n;
```

**Answer:** `5, 10, 15, 20, 25, 30`. Checking the **new value** prevents exceeding 30.

### Exercise 3. Count Days in a Leap Month

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2024-02-01'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value + 1 < DATE '2024-03-01'
)
SELECT
    COUNT(*) AS days_in_month,
    MAX(day_value) AS last_day
FROM calendar;
```

**Answer:** `days_in_month = 29`, `last_day = 2024-02-29`.

### Exercise 4. Why Does This Query Also Generate Nov 17?

```sql
WITH RECURSIVE calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1
    FROM calendar
    WHERE d < DATE '2026-11-17'
)
SELECT d FROM calendar ORDER BY d;
```

**Answer:** when `d = 2026-11-16`, `d < '2026-11-17'` is still TRUE, so it generates **2026-11-17**. To stop at Nov 16, use `WHERE d < DATE '2026-11-16'` or `WHERE d + 1 < DATE '2026-11-17'`.

### Exercise 5. Complete Seven-Day PAID Calendar

**Task:** generate the 7 days Nov 10–16, count PAID orders; empty days must show 0.

```sql
WITH RECURSIVE calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1 FROM calendar
    WHERE d < DATE '2026-11-16'
)
SELECT
    c.d,
    COUNT(o.order_id) AS paid_order_count
FROM calendar AS c
LEFT JOIN lesson227_orders AS o
    ON o.ordered_on = c.d
   AND o.order_status = 'PAID'
GROUP BY c.d
ORDER BY c.d;
```

**Answer:** `3, 0, 0, 1, 1, 0, 1` respectively; total **6 orders**.

### Exercise 6. Why Is `COUNT(*)` Wrong in Daily Reports?

If you replace `COUNT(o.order_id)` in Exercise 5 with `COUNT(*)`, what count does Nov 11 (which has no orders) get?

**Answer:** `1`, because `LEFT JOIN` produces a calendar row with `NULL` order columns. `COUNT(*)` counts that row; `COUNT(o.order_id)` ignores `NULL` and returns `0`.

### Exercise 7. Days Without PAID Orders

```sql
WITH RECURSIVE calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1 FROM calendar
    WHERE d < DATE '2026-11-16'
)
SELECT d
FROM calendar
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson227_orders AS o
    WHERE o.ordered_on = d
      AND o.order_status = 'PAID'
)
ORDER BY d;
```

**Answer:** **Nov 11, 12, and 15, 2026**.

### Exercise 8. Finding Days with Zero Orders of Any Status

**Task:** keep the date range from Exercise 7 but consider **all statuses**.

```sql
WITH RECURSIVE calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1 FROM calendar
    WHERE d < DATE '2026-11-16'
)
SELECT c.d
FROM calendar AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson227_orders AS o
    WHERE o.ordered_on = c.d
)
ORDER BY c.d;
```

**Answer:** **Nov 11 and Nov 15, 2026**. Nov 12 has a `PENDING` order, so it is not an orderless day.

### Exercise 9. Daily Revenue Report

```sql
WITH RECURSIVE calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1 FROM calendar
    WHERE d < DATE '2026-11-16'
),
daily AS (
    SELECT
        ordered_on,
        SUM(amount) AS paid_amount
    FROM lesson227_orders
    WHERE order_status = 'PAID'
      AND ordered_on >= DATE '2026-11-10'
      AND ordered_on <  DATE '2026-11-17'
    GROUP BY ordered_on
)
SELECT
    c.d,
    COALESCE(p.paid_amount, 0) AS paid_amount
FROM calendar AS c
LEFT JOIN daily AS p
    ON p.ordered_on = c.d
ORDER BY c.d;
```

**Answer:** `230000, 0, 0, 40000, 120000, 0, 90000`. Total equals **480000**.

### Exercise 10. Counting Days Without PAID Orders

Use the day list from Exercise 7 and count instead of listing:

```sql
WITH RECURSIVE calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1 FROM calendar
    WHERE d < DATE '2026-11-16'
)
SELECT COUNT(*) AS no_paid_days
FROM calendar AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson227_orders AS o
    WHERE o.ordered_on = c.d
      AND o.order_status = 'PAID'
);
```

**Answer:** **3 days** (Nov 11, 12, 15).

### Exercise 11. Per-Store Calendar

**Task:** generate every `(store_id, day)` pair for stores 1, 2 and dates Nov 10–16, including days with zero revenue.

```sql
WITH RECURSIVE
stores(store_id) AS (
    VALUES (1), (2)
),
calendar(d) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT d + 1 FROM calendar
    WHERE d < DATE '2026-11-16'
),
daily AS (
    SELECT
        store_id,
        ordered_on,
        SUM(amount) AS revenue
    FROM lesson227_orders
    WHERE order_status = 'PAID'
      AND ordered_on >= DATE '2026-11-10'
      AND ordered_on <  DATE '2026-11-17'
    GROUP BY store_id, ordered_on
)
SELECT
    s.store_id,
    c.d,
    COALESCE(p.revenue, 0) AS revenue
FROM stores AS s
CROSS JOIN calendar AS c
LEFT JOIN daily AS p
    ON p.store_id = s.store_id
   AND p.ordered_on = c.d
ORDER BY s.store_id, c.d;
```

**Answer:** **14 rows** (`2 × 7`). Total revenue in the period for store 1 = `100000 + 50000 + 40000 = 190000`; store 2 = `80000 + 120000 + 90000 = 290000`.

### Exercise 12. Three-Calendar-Day Sum on Nov 16

On the gap-filled data, revenues on Nov 14, 15, and 16 are `120000`, `0`, and `90000` respectively. Compute:

```sql
SUM(paid_amount) OVER (
    ORDER BY day_value
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

on Nov 16.

**Answer:** **210000**. Without calendar filling, "three rows" would mean three **days with transactions**, yielding a different number.

### Exercise 13. Generating a Calendar from an Empty Range

```sql
WITH RECURSIVE
bounds AS (
    SELECT
        DATE '2026-11-17' AS first_day,
        DATE '2026-11-17' AS end_exclusive
),
calendar(d) AS (
    SELECT first_day
    FROM bounds
    WHERE first_day < end_exclusive

    UNION ALL

    SELECT c.d + 1
    FROM calendar AS c
    CROSS JOIN bounds AS b
    WHERE c.d + 1 < b.end_exclusive
)
SELECT d FROM calendar;
```

**Answer:** **0 rows** because `first_day = end_exclusive` and the anchor validates against an empty range.

### Exercise 14. Rewriting 1..10 with `generate_series`

```sql
SELECT n
FROM generate_series(1, 10) AS g(n)
ORDER BY n;
```

**Answer:** ten integers from 1 to 10. In PostgreSQL, this is usually **simpler** than a recursive CTE when you only need a uniform sequence.

### Exercise 15. Choosing the Right Tool

Choose **recursive CTE**, **`generate_series`**, or **calendar table** for each scenario:

1. Generating 30 days of one month in a simple PostgreSQL report.
2. Tracking regional public holidays, custom fiscal years, and branch working days shared across hundreds of reports.
3. Generating a sequence where each checkpoint depends on the previous step's computed result, without a fixed additive step.
4. Generating numbers 1 to 100 to seed small test data in PostgreSQL.

**Suggested answers:**

1. `generate_series` is usually cleanest; a recursive CTE also works.
2. **Business calendar table** with curated data and region/branch attributes if needed.
3. **Recursive CTE**, with a clear transition step and termination condition.
4. `generate_series(1,100)` is usually simplest without building a recursive CTE.

The key is choosing the tool based on **data characteristics and requirements**, rather than forcing recursion for every sequence or date problem.

## 23. Cheat Sheet

| Requirement | Pattern or note |
|---|---|
| Generate 1..N recursively in PostgreSQL | `WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x < N)` |
| Generate `DATE` sequence | Anchor `DATE '...'`, branch `day_value + 1` |
| Include end date | `WHERE current_day < last_day` when branch emits `current_day + 1` |
| Half-open `[start,end)` | Check `next_day < end_exclusive`; anchor also checks `start < end_exclusive` |
| Prevent infinite loops | Advancing step, termination condition, range validation |
| Generate zero-data days | Independent calendar + `LEFT JOIN` aggregated data |
| Count orders safely after `LEFT JOIN` | `COUNT(o.order_id)`, not `COUNT(*)` |
| Find days with no data | Calendar + `NOT EXISTS` or `LEFT JOIN ... IS NULL` |
| Per-store daily report | `stores CROSS JOIN calendar`, then `LEFT JOIN` data |
| Three-calendar-day window | Generate one row per day before using `ROWS` |
| Timezone-aware calendar | Generate `DATE` then convert regional midnight bounds to instants |
| Simple regular sequence in PostgreSQL | `generate_series` is usually handier |
| Reusable holidays / fiscal calendar | Calendar dimension table |
| SQL Server | Recursive CTE uses `WITH`, `DATEADD` for dates, has `MAXRECURSION` |
| MySQL | `WITH RECURSIVE`, `DATE_ADD`, watch `cte_max_recursion_depth` |
| SQLite | `WITH RECURSIVE`, `date(value,'+1 day')` on ISO strings |
| Performance | Bound generated rows, avoid huge cross-joins, inspect `EXPLAIN` |

## 24. Conclusion

**Recursive CTEs let you generate number sequences or date calendars by defining an initial value, a step rule, and a termination condition.** For daily reporting, the biggest payoff is usually not generating 1..N, but building a **complete time skeleton** so zero-activity days appear accurately with counts or revenue of 0.

A concise pattern worth remembering:

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2026-11-10'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2026-11-16'
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

Whenever you use this pattern, answer four questions:

1. **What set am I generating?** Integers, calendar dates, local hours, or instants?
2. **Where does it stop?** Is the upper bound inclusive, and how are empty ranges handled?
3. **What is the generated set used for?** Gap filling, gap detection, store–day skeletons, or sliding windows?
4. **Is there a better tool?** `generate_series` for uniform sequences in PostgreSQL, or a calendar table for reusable business rules.

If you only need an evenly spaced sequence, pick your DBMS's **simplest and most efficient built-in**. If each step depends on the prior step's computed state, a recursive CTE is a powerful tool. Either way, **precise boundary definitions and scale limits** ensure your query returns complete, accurate, and safe numbers.

## References

- [PostgreSQL — WITH Queries, Recursive Queries](https://www.postgresql.org/docs/current/queries-with.html): anchor, recursive member, working table, and recursive query processing notes.
- [PostgreSQL — Set Returning Functions](https://www.postgresql.org/docs/current/functions-srf.html): `generate_series` for numbers and timestamps.
- [PostgreSQL — Date/Time Functions and Operators](https://www.postgresql.org/docs/current/functions-datetime.html): date arithmetic, `EXTRACT`, time zones, and temporal functions.
- [SQL Server — Recursive CTE](https://learn.microsoft.com/en-us/sql/t-sql/queries/recursive-common-table-expression-transact-sql): recursive `WITH` syntax and `MAXRECURSION`.
- [MySQL — Recursive Common Table Expressions](https://dev.mysql.com/doc/refman/8.4/en/with.html): syntax and recursion limits.
- [SQLite — The WITH Clause](https://www.sqlite.org/lang_with.html): recursive queries and CTE forms.
