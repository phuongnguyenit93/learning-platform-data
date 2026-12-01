# Comparing the Current Period with the Previous Period

One of the most widely used SQL query patterns in reporting is **comparing a metric for the current period against the immediately preceding period**: whether this month's sales are higher or lower than last month's, how much this week's order count changed compared to last week, or whether today's active users rose or fell compared to yesterday. In business analytics, these common comparisons are known as **MoM** (*month over month*), **WoW** (*week over week*), **DoD** (*day over day*), **QoQ** (*quarter over quarter*), and **YoY** (*year over year*).

This is not merely a matter of subtracting two numbers. A correct query must also define **what constitutes a period**, **which period is the previous period**, **whether data is complete**, **how to handle periods with no activity**, **what percentage change means**, and **whether two equivalent time spans are being compared**.

This lesson belongs to the **Query Patterns** chapter of the **Database SQL** module. Examples run on **PostgreSQL**, though the requirements analysis applies across other SQL engines. We will build a report from granular records to period-level metrics, then perform comparisons using `LAG()`, self-joins on period keys, full month calendars, and techniques suited to each scenario.

## 1. Understanding “Current Period vs. Previous Period” Precisely

Suppose paid order sales are aggregated by month:

| Month | `PAID` Order Value (thousand VND) |
|---|---:|
| 2026-01 | 1,000 |
| 2026-02 | 1,200 |
| 2026-03 | 900 |
| 2026-04 | 0 |
| 2026-05 | 1,500 |
| 2026-06 | 1,600 |
| 2026-07 | 1,250 |

For July 2026:

- **Current period** is July, value **1,250** thousand VND.
- **Previous period** is June, value **1,600** thousand VND.
- **Absolute change** is `1250 - 1600 = -350` thousand VND.
- **Percentage change** is `(1250 - 1600) / 1600 × 100% = -21.875%`, typically displayed as **-21.88%**.

Saying “down 350 thousand VND compared to last month” and “down about 21.88%” express **two different units of measurement** for the exact same comparison.

### 1.1. Different Interpretations of “Previous Period”

| Requirement | Current Period | Comparison Period |
|---|---|---|
| DoD | One calendar day | Immediately preceding calendar day |
| WoW | One calendar week by convention | Immediately preceding week |
| MoM | One calendar month | Immediately preceding month |
| QoQ | One calendar quarter | Immediately preceding quarter |
| YoY | One month/quarter/year | **Same period in the prior year** |
| MTD vs. prior month MTD | Start of month up to a cutoff | Start of prior month up to **matching cutoff** |
| Last 7 days vs. prior 7 days | Rolling 7-day window | Immediately preceding non-overlapping 7-day window |

**“Last month” differs from “same month last year”.** For July 2026, last month is **June 2026**, whereas the same month last year is **July 2025**. Your SQL must reflect the exact baseline requested by the report.

### 1.2. Lock Down Four Factors Before Writing SQL

1. **Metric**: order count, gross value, net revenue, unique customers, conversion rate, or balance?
2. **Period calendar**: day/month in UTC or business time zone, week starting Monday or Sunday, calendar quarter or fiscal quarter?
3. **Grain**: company-wide, by region, by product, by sales channel, or by rep?
4. **Comparison rule**: immediately preceding calendar period, most recent row with data, same period last year, or an equivalent elapsed window?

Without fixing these four factors, a syntactically valid SQL query can still produce the wrong report.

## 2. Difference and Percentage Change Formulas

Let:

- \(C\): metric value for the *current period*.
- \(P\): metric value for the *previous period*.

**Absolute difference**:

\[
\Delta = C-P
\]

**Relative percentage change** when \(P \ne 0\):

\[
\mathrm{ChangePct} = \frac{C-P}{P}\times 100\%
\]

Example comparing February to January:

```text
C = 1200
P = 1000
Δ = 1200 - 1000 = +200 thousand VND
% change = 200 / 1000 × 100 = +20%
```

March compared to February:

```text
C = 900
P = 1200
Δ = -300 thousand VND
% change = -300 / 1200 × 100 = -25%
```

### 2.1. Percentage Change Is Not Percentage-Point Difference

When the metric itself is a **rate**, such as conversion rate rising from **5%** to **7%**:

- **Percentage-point difference**: `7% - 5% = +2 percentage points`.
- **Relative change**: `(7% - 5%) / 5% × 100 = +40%`.

Never say “increased by 2%” when you mean **+2 percentage points**. When building dashboards, column labels should state units explicitly.

### 2.2. Safe Calculation Pattern in PostgreSQL

```sql
SELECT
    1250::numeric AS current_value,
    1600::numeric AS previous_value,
    1250::numeric - 1600::numeric AS absolute_change,
    ROUND(
        100.0 * (1250::numeric - 1600::numeric)
        / NULLIF(1600::numeric, 0),
        2
    ) AS change_pct;
```

`NULLIF(previous_value, 0)` returns `NULL` when the denominator is 0, preventing division-by-zero errors. Here `ROUND(..., 2)` rounds the **percentage in `%` units**, such as `-21.88`, not the ratio `-0.2188`.

**Important:** when the previous period is 0, percentage change is generally **undefined**. Avoid arbitrarily substituting `100%` or `0%` without an explicit business rule.

## 3. Sample Data: Orders Across Multiple Months

We use the `period_lab_orders` table. Each row represents **one order**, with order timestamp, region, status, and amount.

| Column | Meaning |
|---|---|
| `order_id` | Primary key, unique per order |
| `ordered_at` | Order timestamp of type `TIMESTAMPTZ` |
| `region` | Region `North` or `South` |
| `status` | `PAID`, `PENDING`, `CANCELLED` |
| `amount_k_vnd` | Order value in **thousand VND**, exact numeric type |

Throughout this lesson, the **sample metric** is:

> **Total value of orders currently with `status = 'PAID'`, grouped by order month in the `Asia/Ho_Chi_Minh` time zone.**

This is a **paid-order value metric by order month**, not automatically synonymous with **recognized accounting revenue**. Real systems may need to account for payment timestamps, refunds, taxes, discounts, and status transitions over time.

### 3.1. PostgreSQL Temporary Table Script

Run in a dedicated practice session:

```sql
CREATE TEMP TABLE period_lab_orders (
    order_id INTEGER PRIMARY KEY,
    ordered_at TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL,
    status TEXT NOT NULL,
    amount_k_vnd NUMERIC(12, 2) NOT NULL
);

INSERT INTO period_lab_orders
    (order_id, ordered_at, region, status, amount_k_vnd)
VALUES
    (1,  TIMESTAMPTZ '2025-05-05 09:00+07', 'North', 'PAID',       250),
    (2,  TIMESTAMPTZ '2025-05-20 09:00+07', 'South', 'PAID',       250),
    (3,  TIMESTAMPTZ '2025-06-10 09:00+07', 'North', 'PAID',       300),
    (4,  TIMESTAMPTZ '2025-06-25 09:00+07', 'South', 'PAID',       500),
    (5,  TIMESTAMPTZ '2025-07-05 09:00+07', 'North', 'PAID',       400),
    (6,  TIMESTAMPTZ '2025-07-24 09:00+07', 'South', 'PAID',       500),

    (7,  TIMESTAMPTZ '2026-01-05 09:00+07', 'North', 'PAID',       600),
    (8,  TIMESTAMPTZ '2026-01-25 09:00+07', 'South', 'PAID',       400),
    (9,  TIMESTAMPTZ '2026-02-06 09:00+07', 'North', 'PAID',       700),
    (10, TIMESTAMPTZ '2026-02-21 09:00+07', 'South', 'PAID',       500),
    (11, TIMESTAMPTZ '2026-03-06 09:00+07', 'North', 'PAID',       400),
    (12, TIMESTAMPTZ '2026-03-22 09:00+07', 'South', 'PAID',       500),

    -- April has no PAID orders: only one CANCELLED order.
    (13, TIMESTAMPTZ '2026-04-15 09:00+07', 'North', 'CANCELLED', 600),

    (14, TIMESTAMPTZ '2026-05-05 09:00+07', 'North', 'PAID',      1000),
    (15, TIMESTAMPTZ '2026-05-18 09:00+07', 'South', 'PAID',       500),
    (16, TIMESTAMPTZ '2026-06-05 09:00+07', 'North', 'PAID',      1000),
    (17, TIMESTAMPTZ '2026-06-25 09:00+07', 'South', 'PAID',       600),
    (18, TIMESTAMPTZ '2026-07-05 09:00+07', 'North', 'PAID',       700),
    (19, TIMESTAMPTZ '2026-07-24 09:00+07', 'South', 'PAID',       550),

    -- Two non-PAID orders: excluded from the report metric.
    (20, TIMESTAMPTZ '2026-07-10 09:00+07', 'South', 'PENDING',   300),
    (21, TIMESTAMPTZ '2026-06-10 09:00+07', 'North', 'CANCELLED', 400);

SELECT order_id, ordered_at, region, status, amount_k_vnd
FROM period_lab_orders
ORDER BY order_id;
```

The sample timestamps explicitly specify `+07`. PostgreSQL stores `TIMESTAMPTZ` as exact instants in time and displays them in the session time zone. When aggregating by **Vietnam date/month**, we convert to `Asia/Ho_Chi_Minh` in the period-key expression.

### 3.2. Expected Summary Table

The **`PAID` orders** yield monthly totals:

| Period | North | South | Total (thousand VND) |
|---|---:|---:|---:|
| 2025-05 | 250 | 250 | 500 |
| 2025-06 | 300 | 500 | 800 |
| 2025-07 | 400 | 500 | 900 |
| 2026-01 | 600 | 400 | 1,000 |
| 2026-02 | 700 | 500 | 1,200 |
| 2026-03 | 400 | 500 | 900 |
| 2026-04 | — | — | **0** if the period is closed with no `PAID` orders |
| 2026-05 | 1,000 | 500 | 1,500 |
| 2026-06 | 1,000 | 600 | 1,600 |
| 2026-07 | 700 | 550 | 1,250 |

Notice **April has no `PAID` rows**, so a `GROUP BY` directly on `PAID` orders will **not generate a row for April**. This causes bugs when using `LAG()` for “previous month”.

In real-world data, **no orders** and **data not yet ingested** are two different states. This lesson's April example **assumes the period is finalized with complete data and zero `PAID` orders**, so we explicitly represent it as 0 when building the period calendar.

## 4. Building the Right Period Key: First Day of Month in Business Time Zone

In PostgreSQL, you can get the **start of the month** with `DATE_TRUNC('month', ...)`.

```sql
SELECT
    order_id,
    ordered_at,
    DATE_TRUNC(
        'month',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS month_start
FROM period_lab_orders
WHERE status = 'PAID'
ORDER BY order_id;
```

Breakdown:

1. `ordered_at` is a `TIMESTAMPTZ`, an exact point in time.
2. `AT TIME ZONE 'Asia/Ho_Chi_Minh'` yields the **local date and time in Vietnam** for that instant, as a `TIMESTAMP` without time zone.
3. `DATE_TRUNC('month', ...)` maps every timestamp in that month to the **first day of the month**.
4. `::date` gives a `DATE` period key that is easy to group, join, and display.

Thus, orders placed on June 5 and June 25 both receive `month_start = DATE '2026-06-01'`.

### 4.1. Why Not Extract Just the Month Number?

```sql
EXTRACT(MONTH FROM ordered_at)
```

only yields a number from 1 to 12. Grouping by that expression **merges July 2025 and July 2026 into the same group**, corrupting period reporting.

The `month_start` key includes **both year and month**, so `2025-07-01` and `2026-07-01` are distinct keys. Another option is grouping by both `EXTRACT(YEAR ...)` and `EXTRACT(MONTH ...)`.

### 4.2. “One Month” Is Not 30 Days

To compare March against February, subtracting `INTERVAL '30 days'` does not reliably yield the start of the previous month. Months have 28, 29, 30, or 31 days.

When the period key is always the **first day of the month**, you can shift cleanly by calendar:

```sql
SELECT
    DATE '2026-07-01' AS current_month,
    (DATE '2026-07-01' - INTERVAL '1 month')::date AS previous_month,
    (DATE '2026-07-01' - INTERVAL '1 year')::date AS same_month_last_year;
-- 2026-07-01, 2026-06-01, 2025-07-01.
```

Normalizing keys to the **start of the month** also avoids month-arithmetic traps on days 29, 30, and 31 when the target month is shorter.

## 5. Step One: Aggregating Detail Data by Period

Before calculating differences, we need **one row per period**.

```sql
SELECT
    DATE_TRUNC(
        'month',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS month_start,
    COUNT(*) AS paid_order_count,
    SUM(amount_k_vnd) AS paid_value_k_vnd
FROM period_lab_orders
WHERE status = 'PAID'
GROUP BY
    DATE_TRUNC(
        'month',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date
ORDER BY month_start;
```

The query returns **only months that actually have `PAID` orders**. In the sample data, that gives May, June, July 2025 and Jan, Feb, Mar, May, June, July 2026—**without April 2026**.

`COUNT(*)` counts **the number of `PAID` orders**, and `SUM(amount_k_vnd)` is their total value. `CANCELLED` and `PENDING` orders are filtered out by `WHERE status = 'PAID'`.

### 5.1. Why Must We Aggregate Before `LAG`?

`LAG()` operates over **the input rows of the window**. Calling it directly on the orders table:

```sql
SELECT
    order_id,
    ordered_at,
    amount_k_vnd,
    LAG(amount_k_vnd) OVER (ORDER BY ordered_at) AS previous_order_amount
FROM period_lab_orders;
```

returns the **amount of the previous order**, not **last month's sales**. Because the input grain is **one order**, “previous row” means “previous order”.

To compare month over month, first `GROUP BY` to obtain **one row per month**, and only then apply `LAG()` on the monthly summary.

## 6. `LAG()`: Reading the Value of the Preceding Row

The `LAG()` window function reads a value from a row **preceding the current row** in the order specified inside `OVER`.

Common syntax:

```sql
LAG(value_expression, offset, default_value)
OVER (
    PARTITION BY group_key
    ORDER BY period_key
)
```

| Component | Meaning |
|---|---|
| `value_expression` | Value to retrieve from the prior row, e.g., `paid_value_k_vnd` |
| `offset` | Number of rows to look back; defaults to **1** |
| `default_value` | Fallback value when no prior row exists at that offset; defaults to `NULL` |
| `PARTITION BY` | Independent scope, e.g., per region |
| `ORDER BY` | Ordering defining which row is “previous”; typically period start date |

Minimal example:

```sql
WITH monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
      AND ordered_at >= (
          TIMESTAMP '2026-01-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND ordered_at < (
          TIMESTAMP '2026-08-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    GROUP BY 1
)
SELECT
    month_start,
    paid_value_k_vnd,
    LAG(paid_value_k_vnd) OVER (
        ORDER BY month_start
    ) AS previous_visible_month_value
FROM monthly
ORDER BY month_start;
```

In this result **without gap-filling**, March 2026 sits directly before **May 2026**. Hence:

```text
2026-01 → 1000 → LAG NULL
2026-02 → 1200 → LAG 1000
2026-03 →  900 → LAG 1200
2026-05 → 1500 → LAG  900  ← not April!
2026-06 → 1600 → LAG 1500
2026-07 → 1250 → LAG 1600
```

**`LAG()` knows “the previous row”, not “the previous calendar month”.** If the data omits April, `LAG` grabs March. A plausible-looking query can falsely report that May grew `1500 - 900 = 600` over “last month”, when in reality it is comparing **May to March**.

This is the single biggest trap in period-comparison queries.

## 7. Building a Full Calendar Spine Before Using `LAG`

When the requirement truly means **compared to the immediately preceding calendar month**, a reliable solution is generating **all months in the reporting range** and left-joining the aggregated data onto that spine.

PostgreSQL provides `generate_series()`:

```sql
SELECT g.month_ts::date AS month_start
FROM generate_series(
    TIMESTAMP '2026-01-01 00:00:00',
    TIMESTAMP '2026-07-01 00:00:00',
    INTERVAL '1 month'
) AS g(month_ts)
ORDER BY month_start;
```

The result has **7 rows**: from January 1 through July 1, **inclusive on both ends** of `generate_series`.

### 7.1. Joining the Calendar Spine with Monthly Totals

```sql
WITH months AS (
    SELECT g.month_ts::date AS month_start
    FROM generate_series(
        TIMESTAMP '2026-01-01 00:00:00',
        TIMESTAMP '2026-07-01 00:00:00',
        INTERVAL '1 month'
    ) AS g(month_ts)
),
paid_monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd,
        COUNT(*) AS paid_orders
    FROM period_lab_orders
    WHERE status = 'PAID'
      AND ordered_at >= (
          TIMESTAMP '2026-01-01'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND ordered_at < (
          TIMESTAMP '2026-08-01'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    GROUP BY 1
)
SELECT
    m.month_start,
    COALESCE(p.paid_value_k_vnd, 0::numeric) AS paid_value_k_vnd,
    COALESCE(p.paid_orders, 0) AS paid_order_count,
    (p.month_start IS NULL) AS no_paid_rows
FROM months AS m
LEFT JOIN paid_monthly AS p
    ON p.month_start = m.month_start
ORDER BY m.month_start;
```

`months` is the **monthly calendar spine**. `paid_monthly` holds **actual figures only for months with orders**. `LEFT JOIN` keeps **every month on the calendar**, so April still gets a row.

In April:

- `p.month_start IS NULL` is `TRUE`, indicating **no matching `PAID` group**.
- `COALESCE(p.paid_value_k_vnd, 0)` sets the value to **0 per the practice rule**.
- `paid_order_count` is **0**.

**Do not apply `COALESCE` blindly.** If April's data has not been ingested yet, turning `NULL` into 0 causes the report to claim “sales were zero” when the truth is “unknown”. Production systems should track **period data completeness**, such as a period calendar table with `is_closed` / `is_complete`, to decide whether missing rows represent 0.

### 7.2. Why Use a Half-Open Time Interval?

In `paid_monthly`:

```sql
ordered_at >= start_of_january
AND ordered_at < start_of_august
```

The range `[start of Jan, start of Aug)` covers **all instants across Jan–Jul** without guessing the “last second” of July. This works cleanly with fractional seconds and plays well with indexes on `ordered_at`.

Both bounds are interpreted in **Vietnam time**, rather than depending on the session time zone.

## 8. Complete Pattern: MoM with `LAG()` and Percentage Change

We combine three steps:

```text
Order-level records
      ↓ GROUP BY month
Totals for months that have PAID orders
      ↓ LEFT JOIN full calendar spine
One row per month, empty months set to 0 when valid
      ↓ LAG(1) OVER (ORDER BY month_start)
Previous month's value
      ↓ current - previous, % change
MoM report
```

### 8.1. Runnable SQL Query

```sql
WITH months AS (
    SELECT g.month_ts::date AS month_start
    FROM generate_series(
        TIMESTAMP '2026-01-01',
        TIMESTAMP '2026-07-01',
        INTERVAL '1 month'
    ) AS g(month_ts)
),
monthly_paid AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
      AND ordered_at >= (
          TIMESTAMP '2026-01-01'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND ordered_at < (
          TIMESTAMP '2026-08-01'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    GROUP BY 1
),
filled AS (
    SELECT
        m.month_start,
        COALESCE(p.paid_value_k_vnd, 0::numeric)
            AS current_paid_value,
        (p.month_start IS NULL) AS no_paid_rows
    FROM months AS m
    LEFT JOIN monthly_paid AS p
        ON p.month_start = m.month_start
),
with_previous AS (
    SELECT
        month_start,
        current_paid_value,
        no_paid_rows,
        LAG(current_paid_value) OVER (
            ORDER BY month_start
        ) AS previous_paid_value
    FROM filled
)
SELECT
    month_start,
    current_paid_value,
    previous_paid_value,
    current_paid_value - previous_paid_value AS change_k_vnd,
    ROUND(
        100.0 * (current_paid_value - previous_paid_value)
        / NULLIF(previous_paid_value, 0),
        2
    ) AS change_pct,
    no_paid_rows
FROM with_previous
ORDER BY month_start;
```

### 8.2. Expected Output

| Month | Current | Previous Month | Change | Change (%) | No `PAID` Rows? |
|---|---:|---:|---:|---:|---|
| 2026-01 | 1,000 | `NULL` | `NULL` | `NULL` | No |
| 2026-02 | 1,200 | 1,000 | +200 | +20.00 | No |
| 2026-03 | 900 | 1,200 | -300 | -25.00 | No |
| 2026-04 | 0 | 900 | -900 | -100.00 | Yes |
| 2026-05 | 1,500 | 0 | +1,500 | `NULL` | No |
| 2026-06 | 1,600 | 1,500 | +100 | +6.67 | No |
| 2026-07 | 1,250 | 1,600 | -350 | -21.88 | No |

All monetary values are in **thousand VND**.

### 8.3. Two `NULL` Cases in the Report Have Different Meanings

**January:** there is no **December 2025** inside the Jan–Jul 2026 spine used for `LAG`. Hence `previous_paid_value = NULL`. You cannot claim January grew from 0 without December's data or a rule stating December was 0.

**May:** the previous period (April) was modeled as **0**, so the absolute change is `+1500`, yet **percentage change is undefined** due to the zero denominator. Never call that “+100%”.

Both cases yield `change_pct = NULL`, but they need **different status labels** in a dashboard:

```text
No comparison period → Insufficient data to compute MoM.
Baseline period = 0  → Absolute increase exists; % rate is undefined.
```

### 8.4. Why Not Write `LAG(current_paid_value, 1, 0)`?

PostgreSQL allows:

```sql
LAG(current_paid_value, 1, 0) OVER (ORDER BY month_start)
```

The `0` argument is the **default value when no prior row exists**. However, when January is the first row in the report, `0` makes it look as if it is being compared against a December value of 0, even though we have no such data.

**Only use a default of 0 when the business genuinely confirms that an absent prior period must be treated as 0.** In variance reporting, keeping `NULL` for a missing baseline is usually safer.

## 9. Comparing via Self-`JOIN` on the Period Key

`LAG` is very convenient when the month series is **contiguous**. An alternative is joining the summary table to **itself** via the prior period key, regardless of whether that month appears in the result.

```sql
WITH monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
    GROUP BY 1
)
SELECT
    cur.month_start,
    cur.paid_value_k_vnd AS current_value,
    prev.paid_value_k_vnd AS previous_value,
    cur.paid_value_k_vnd - prev.paid_value_k_vnd AS change_value
FROM monthly AS cur
LEFT JOIN monthly AS prev
    ON prev.month_start = (
        cur.month_start - INTERVAL '1 month'
    )::date
WHERE cur.month_start >= DATE '2026-01-01'
  AND cur.month_start < DATE '2026-08-01'
ORDER BY cur.month_start;
```

For May, the expression:

```sql
prev.month_start = DATE '2026-04-01'
```

finds no row in `monthly` because April has no `PAID` orders, so `previous_value = NULL`. The query **does not accidentally grab March**, unlike `LAG` on a gapped series.

### 9.1. Monthly `JOIN` Does Not Turn Empty Months into 0

A self-`JOIN` identifies the **calendar previous period** accurately, yet if the prior month has no row, the baseline value remains `NULL`.

If the problem specifies that April is closed with no orders and must count as 0, either:

- Build a full calendar spine as in Section 7 and left-join data onto it, or
- Use a monthly dimension/snapshot table carrying data completeness status and confirmed zeros.

**Do not assume `COALESCE(prev.paid_value_k_vnd, 0)` is always right**, because a month missing due to an ingestion failure is not a zero-sales month.

### 9.2. Choosing `LAG` vs. Period-Key `JOIN`

| Criterion | `LAG()` | Prior-Month `JOIN` |
|---|---|---|
| Semantics | Grabs preceding row in order | Matches exact key of immediately preceding month |
| If a month is missing from series | Can accidentally grab an earlier month | No match, safely returns `NULL` |
| If full calendar spine already exists | Very convenient | Also accurate |
| Comparing 12 months back | `LAG(12)` on a complete monthly spine | `JOIN` on `month_start - INTERVAL '1 year'` |
| With multiple breakdown dimensions | Use `PARTITION BY` | Join on both period key and dimension keys |
| Needing multiple baseline types | Can add multiple `LAG` expressions | Can join multiple summary aliases |

Both approaches are valid when built properly. What matters is **defining the prior period by calendar**, not merely picking the shorter syntax.

## 10. Comparing by Region: `PARTITION BY`

Requirement: “Each region gets its own MoM variance.”

You cannot use:

```sql
LAG(paid_value_k_vnd) OVER (ORDER BY month_start)
```

on data with **multiple regions per month**, because the preceding row might belong to **another region** or the same month. You need:

```sql
LAG(paid_value_k_vnd) OVER (
    PARTITION BY region
    ORDER BY month_start
)
```

`PARTITION BY region` makes `LAG` operate **independently for North and South**.

### 10.1. Generating All Month × Region Combinations

If a region has no orders in a given month, it also needs a **confirmed 0 row** when compared against the previous month. You can generate a grid of months and regions:

```sql
WITH
months AS (
    SELECT g.month_ts::date AS month_start
    FROM generate_series(
        TIMESTAMP '2026-03-01',
        TIMESTAMP '2026-05-01',
        INTERVAL '1 month'
    ) AS g(month_ts)
),
regions AS (
    SELECT DISTINCT region
    FROM period_lab_orders
),
monthly AS (
    SELECT
        region,
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
    GROUP BY region, 2
),
complete_grid AS (
    SELECT
        r.region,
        m.month_start,
        COALESCE(p.paid_value_k_vnd, 0::numeric) AS current_value
    FROM regions AS r
    CROSS JOIN months AS m
    LEFT JOIN monthly AS p
        ON p.region = r.region
       AND p.month_start = m.month_start
),
with_previous AS (
    SELECT
        region,
        month_start,
        current_value,
        LAG(current_value) OVER (
            PARTITION BY region
            ORDER BY month_start
        ) AS previous_value
    FROM complete_grid
)
SELECT
    region,
    month_start,
    current_value,
    previous_value,
    current_value - previous_value AS change_value,
    ROUND(
        100.0 * (current_value - previous_value)
        / NULLIF(previous_value, 0),
        2
    ) AS change_pct
FROM with_previous
ORDER BY region, month_start;
```

Value output:

| Region | Month | Current | Previous | Change |
|---|---|---:|---:|---:|
| North | 2026-03 | 400 | `NULL` | `NULL` |
| North | 2026-04 | 0 | 400 | -400 |
| North | 2026-05 | 1,000 | 0 | +1,000 |
| South | 2026-03 | 500 | `NULL` | `NULL` |
| South | 2026-04 | 0 | 500 | -500 |
| South | 2026-05 | 500 | 0 | +500 |

In this example `regions` is derived from existing rows. If a valid region has **never had any orders**, it will **not appear in `SELECT DISTINCT region`**. For full catalog coverage, use an official `regions` dimension table or business-managed region list.

### 10.2. Partition Keys Can Have Multiple Columns

If each period row is a `(region, channel, month_start)` combination:

```sql
LAG(paid_value_k_vnd) OVER (
    PARTITION BY region, channel
    ORDER BY month_start
)
```

When building a full spine, generate **all required dimension combinations** and months, rather than just a global month spine that ignores region/channel.

However, `CROSS JOIN`ing multiple large dimensions can explode row count. Restrict to valid or business-relevant combinations rather than creating meaningless cross-products.

## 11. Filter Before or After `LAG`?

Because `LAG` reads rows present **at the window's input**, where you place a filter affects the baseline period.

Suppose a table `monthly_complete` already holds all 7 months of 2026 and their values.

### 11.1. Filtering from February Before Computing `LAG`

```sql
-- Illustrative if monthly_complete already exists:
SELECT
    month_start,
    paid_value_k_vnd,
    LAG(paid_value_k_vnd) OVER (
        ORDER BY month_start
    ) AS previous_value
FROM monthly_complete
WHERE month_start >= DATE '2026-02-01';
```

January is excluded **before `LAG` executes**, leaving February with no January row to compare against: `previous_value = NULL`.

### 11.2. Computing `LAG` First, Then Filtering Output

```sql
WITH compared AS (
    SELECT
        month_start,
        paid_value_k_vnd,
        LAG(paid_value_k_vnd) OVER (
            ORDER BY month_start
        ) AS previous_value
    FROM monthly_complete
)
SELECT *
FROM compared
WHERE month_start >= DATE '2026-02-01'
ORDER BY month_start;
```

February retains January's `previous_value` because January was still in the set evaluated by `LAG`.

**Best practice:** if users want a report starting in February while still comparing February to January, include **enough baseline periods** in the window computation stage, and filter the **display range** in the outer query.

Note: `monthly_complete` is merely an illustrative relation name in this section; to run standalone, replace it with the `filled` CTE from Section 8 or a real monthly summary table.

## 12. Same Period Last Year — YoY

MoM uses the immediately preceding month. YoY for a month uses **the same month in the prior year**.

Example:

```text
July 2025:  900 thousand VND
July 2026: 1250 thousand VND

YoY change = 1250 - 900 = +350 thousand VND
YoY rate   = 350 / 900 × 100 = +38.89%
```

### 12.1. Using `JOIN` on the Same-Month-Last-Year Key

```sql
WITH monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
    GROUP BY 1
)
SELECT
    cur.month_start AS current_month,
    cur.paid_value_k_vnd AS current_value,
    prev.paid_value_k_vnd AS same_month_last_year,
    cur.paid_value_k_vnd - prev.paid_value_k_vnd AS yoy_change,
    ROUND(
        100.0 * (cur.paid_value_k_vnd - prev.paid_value_k_vnd)
        / NULLIF(prev.paid_value_k_vnd, 0),
        2
    ) AS yoy_pct
FROM monthly AS cur
LEFT JOIN monthly AS prev
    ON prev.month_start = (
        cur.month_start - INTERVAL '1 year'
    )::date
WHERE cur.month_start = DATE '2026-07-01';
```

The result is `2026-07-01, 1250, 900, +350, +38.89`.

### 12.2. Why `LAG(12)` Is Not Always YoY

If there is **one row for every single calendar month**, sorted chronologically, then:

```sql
LAG(paid_value_k_vnd, 12) OVER (
    ORDER BY month_start
)
```

fetches the value **12 month-rows earlier**, corresponding to the same month last year. However, if any month is missing, 12 **rows** may not equal 12 **calendar months**.

In our sample dataset—which lacks several months in late 2025 as well as April 2026—`LAG(12)` over non-empty groups **cannot substitute for joining on `month_start - INTERVAL '1 year'`**.

To use `LAG(12)`, you need a **gap-free monthly calendar spine**, while properly handling periods with missing data or ineligible reporting status.

### 12.3. YoY by Region

To compare July 2026 North against July 2025 North, the `JOIN` condition must also include **region**:

```sql
ON prev.region = cur.region
AND prev.month_start = (
    cur.month_start - INTERVAL '1 year'
)::date
```

Without `prev.region = cur.region`, one current row could join to **multiple regions in the prior year**, multiplying rows and comparing mismatched groups.

On the July sample data:

| Region | 07/2025 | 07/2026 | Change | YoY (%) |
|---|---:|---:|---:|---:|
| North | 400 | 700 | +300 | +75.00 |
| South | 500 | 550 | +50 | +10.00 |
| **Total** | **900** | **1,250** | **+350** | **+38.89** |

The overall percentage is **not** the simple average of 75% and 10%. It must be computed from **total change divided by total baseline**: `350 / 900 ≈ 38.89%`.

## 13. Month-in-Progress: Don't Compare a Partial Month Against a Full Prior Month

Suppose a report is cut off for **completed days through 2026-07-15**. The exclusive upper bound is:

```text
2026-07-16 00:00:00 Vietnam time.
```

The current period is:

```text
[2026-07-01 00:00, 2026-07-16 00:00)
```

covering 15 days from July 1 through the end of July 15.

Comparing the **first 15 days of July** against **all 30 days of June** would unfairly conclude “July dropped sharply”: July simply hasn't had as many days yet.

### 13.1. MTD vs. Corresponding Prior-Month MTD

We compare:

```text
Current period:  [2026-07-01 00:00, 2026-07-16 00:00)
Previous period: [2026-06-01 00:00, 2026-06-16 00:00)
```

Both ranges cover **15 completed calendar days**.

In the sample data:

- July 1–15: North order on July 5, value **700**.
- June 1–15: North order on June 5, value **1000**.
- Orders on July 24 and June 25 fall outside the chosen MTD windows.

Result: `700 - 1000 = -300`, rate **-30.00%**.

### 13.2. MTD SQL Query with Fixed Cutoffs

```sql
WITH boundaries AS (
    SELECT
        (
            TIMESTAMP '2026-07-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS current_start,
        (
            TIMESTAMP '2026-07-16 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS current_end,
        (
            TIMESTAMP '2026-06-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS previous_start,
        (
            TIMESTAMP '2026-06-16 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS previous_end
),
totals AS (
    SELECT
        COALESCE(
            SUM(o.amount_k_vnd) FILTER (
                WHERE o.ordered_at >= b.current_start
                  AND o.ordered_at < b.current_end
            ),
            0::numeric
        ) AS current_mtd,
        COALESCE(
            SUM(o.amount_k_vnd) FILTER (
                WHERE o.ordered_at >= b.previous_start
                  AND o.ordered_at < b.previous_end
            ),
            0::numeric
        ) AS previous_mtd
    FROM boundaries AS b
    LEFT JOIN period_lab_orders AS o
        ON o.status = 'PAID'
       AND (
            (
                o.ordered_at >= b.current_start
                AND o.ordered_at < b.current_end
            )
            OR (
                o.ordered_at >= b.previous_start
                AND o.ordered_at < b.previous_end
            )
       )
)
SELECT
    current_mtd,
    previous_mtd,
    current_mtd - previous_mtd AS change_k_vnd,
    ROUND(
        100.0 * (current_mtd - previous_mtd)
        / NULLIF(previous_mtd, 0),
        2
    ) AS change_pct
FROM totals;
-- 700 | 1000 | -300 | -30.00
```

`FILTER (WHERE ...)` inside `SUM` is PostgreSQL syntax for computing **multiple conditional aggregates in a single query**. In engines without `FILTER`, use `SUM(CASE WHEN condition THEN amount ELSE 0 END)` with appropriate `NULL` handling.

### 13.3. When You Need an Exact “As Of Now” Timestamp

In production systems, the cutoff may be passed via an `:as_of` parameter. However, “as of now” requires clarifying:

- Is there ingestion lag? Should the cutoff be end of **yesterday** rather than the current second?
- Compare against last month up to **the same day of month**, **the same number of completed days**, or **the same elapsed seconds**?
- If the prior month is shorter and days 30/31 do not exist, what is the cutoff rule?
- In time zones with Daylight Saving Time, a local calendar day may not equal exactly 24 hours.

Using fixed cutoffs makes examples **reproducible** and avoids depending on machine clock time. In real products, record/expose `as_of` or `data_watermark`.

## 14. “Full Month” vs. “Month-to-Date” Answer Two Different Questions

On the sample dataset:

| Comparison Type | Current Period | Previous Period | Change | % |
|---|---:|---:|---:|---:|
| **Full July** vs **Full June** | 1,250 | 1,600 | -350 | -21.88 |
| **Jul 1–15** vs **Jun 1–15** | 700 | 1,000 | -300 | -30.00 |

Both approaches can be useful, yet **must never be mixed up**.

If a report is viewed on July 16 when July 24 has not happened yet, “July total = 1,250” can only come from **simulated completed data** or a later snapshot. It must never be presented as an MTD number known on July 16.

In this lab, all data is preloaded to demonstrate both **full-month** and **partial-month** comparisons. In operational reporting, clearly separate **the simulated evaluation point** from **the data actually available at that time**.

### 14.1. Closed Period vs. Open Period

A trustworthy dashboard should record or derive:

```text
period_start
period_end_exclusive
is_complete
as_of_timestamp
metric_value
comparison_period_start
comparison_metric_value
```

If a period is still open, display **MTD/QTD/YTD** or mark it **provisional**. Never state “this month dropped vs. last month” when the two periods do not share equivalent completeness.

## 15. Comparing by Day, Week, and Quarter

The general pattern stays the same: define the **period key**, aggregate the metric, fill a calendar spine if needed, and fetch the prior period.

### 15.1. Daily Comparison — DoD

```sql
SELECT
    (ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS day_start,
    COUNT(*) AS paid_orders,
    SUM(amount_k_vnd) AS paid_value_k_vnd
FROM period_lab_orders
WHERE status = 'PAID'
GROUP BY 1
ORDER BY day_start;
```

To compare **today vs. yesterday** accurately, generate every day from a **date calendar** or `generate_series(..., INTERVAL '1 day')`, then run `LAG` on the filled calendar. Using only days that had orders makes “previous day row” mean **most recent day with an order**, not yesterday.

### 15.2. Weekly Comparison — WoW

PostgreSQL:

```sql
SELECT
    DATE_TRUNC(
        'week',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS week_start,
    SUM(amount_k_vnd) AS paid_value_k_vnd
FROM period_lab_orders
WHERE status = 'PAID'
GROUP BY 1
ORDER BY week_start;
```

In PostgreSQL, `DATE_TRUNC('week', ...)` starts weeks on **Monday**. Not every business uses Monday as the start of the week; some use Sunday or custom **fiscal weeks**.

**Common mistake:** grouping by week number (`EXTRACT(WEEK ...)`) without pairing the appropriate **ISO week-year** can mix years, especially around year boundaries. A concrete `week_start` date key is usually safer and easier to handle.

### 15.3. Quarterly Comparison — QoQ

```sql
SELECT
    DATE_TRUNC(
        'quarter',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS quarter_start,
    SUM(amount_k_vnd) AS paid_value_k_vnd
FROM period_lab_orders
WHERE status = 'PAID'
  AND ordered_at >= (
      TIMESTAMP '2026-01-01'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
GROUP BY 1
ORDER BY quarter_start;
```

In the sample dataset:

- **Q1/2026**: Jan + Feb + Mar = `1000 + 1200 + 900 = 3100`.
- **Q2/2026**: Apr + May + Jun = `0 + 1500 + 1600 = 3100`.
- **Q3/2026**: only July is present in the sample data (`1250`); **incomplete quarter** for a full-quarter comparison.

Q2 vs. Q1 shows a difference of `0` and `0%` in this sample. Comparing an incomplete Q3 against a full Q2 would mislead readers unless cutoffs are stated clearly.

### 15.4. Rolling Windows Are Not Calendar Periods

“Last 7 days” is not always “this week”, since a 7-day span can begin mid-week. In that case, compare two **adjacent half-open intervals**:

```text
Current:  [as_of - INTERVAL '7 days', as_of)
Previous: [as_of - INTERVAL '14 days', as_of - INTERVAL '7 days')
```

If a report specifies “this week vs. last week”, use the agreed **calendar week boundaries** rather than substituting two 7×24-hour blocks without checking requirements.

## 16. Rates and Non-Additive Metrics Across Periods

Not every metric can be computed by **`SUM`ming daily values to form monthly totals**.

### 16.1. Counting Unique Customers

Suppose a customer orders on both Day 1 and Day 2:

```text
Day 1: customers A, B → 2 unique customers
Day 2: customers A, C → 2 unique customers
Both days combined: A, B, C → 3 unique customers, not 4
```

To compare **unique customers per month**, compute from **the entire month's** orders/events:

```sql
-- Assumes a real table with customer_id.
SELECT
    DATE_TRUNC(
        'month',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS month_start,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM orders_with_customer
WHERE status = 'PAID'
GROUP BY 1;
```

Never sum daily `COUNT(DISTINCT customer_id)` numbers and treat that as monthly unique customers. `orders_with_customer` is an **illustrative schema** not created in this lesson's script.

### 16.2. Conversion Rates Must Be Computed from Numerator and Denominator

Suppose current period:

```text
120 orders / 2000 visits = 6%
```

Previous period:

```text
100 orders / 2000 visits = 5%
```

The difference is **+1 percentage point**, and relative change is **+20%**.

Across multiple days, do not take a **simple average of daily conversion rates** when daily traffic varies:

```text
Period rate = SUM(conversions) / SUM(eligible_visits)
```

Then compare the two period rates. That gives a **denominator-weighted rate**, rather than an unweighted `AVG(daily_conversion_rate)`.

### 16.3. Balances Are Point-in-Time Stock Metrics, Not Flows

Sales and orders are **flow** metrics, usually aggregated with `SUM` over a period. By contrast, **account balances and ending inventory** are **point-in-time stock/snapshot** metrics.

Never use:

```text
End-of-month balance = SUM(daily_balance)
```

as that repeatedly sums the same state. Pick the **snapshot at period end**, or the last valid record before the cutoff, and compare the two periods' snapshots:

```sql
-- Illustrative schema: account_snapshots(account_id, snapshot_at,
--                                         snapshot_id, balance).
WITH chosen AS (
    SELECT
        account_id,
        DATE_TRUNC('month', snapshot_at)::date AS month_start,
        balance,
        ROW_NUMBER() OVER (
            PARTITION BY account_id, DATE_TRUNC('month', snapshot_at)::date
            ORDER BY snapshot_at DESC, snapshot_id DESC
        ) AS rn
    FROM account_snapshots
)
SELECT
    account_id,
    month_start,
    balance AS end_of_month_balance,
    LAG(balance) OVER (
        PARTITION BY account_id
        ORDER BY month_start
    ) AS previous_snapshot_balance
FROM chosen
WHERE rn = 1;
```

This illustrates selecting the **latest available snapshot within each month**. In real operations, verify that the snapshot is **sufficiently close to month-end**, uses the right time zone, and passes data quality checks; if a month is missing, `LAG` can still accidentally compare against an earlier month's snapshot.

## 17. Zero or Negative Baselines

### 17.1. From 0 to a Positive Number

```text
Previous = 0
Current  = 1500
Absolute change = +1500
Relative change = (1500 - 0) / 0 → undefined
```

Never conclude **+100%**. `100%` represents doubling from 100 to 200 or 150 to 300, **not division by zero**.

In UI displays, you can show:

```text
Previous period: 0
Current period:  1,500 thousand VND
Change:          +1,500 thousand VND
Rate:            N/A (zero baseline)
```

### 17.2. From a Positive Number to 0

```text
Previous = 900
Current  = 0
Absolute change = -900
Relative change = -100%
```

Here the percentage is well-defined, completely different from going from 0 to positive.

### 17.3. What If the Baseline Value Is Negative?

Metrics such as **net profit**, **net cash flow**, or **adjustment balances** can be negative. The formula:

\[
\frac{C-P}{P}\times100\%
\]

can yield counterintuitive signs when \(P<0\).

For example, profit improving from `-100` to `+50`:

```text
Absolute change: +150
By (C-P)/P:      -150%
```

`-150%` looks like a decline, even though profit actually **improved from a loss to a gain**. Some systems divide by `ABS(P)` to preserve direction:

```sql
SELECT
    (50::numeric - (-100::numeric)) AS absolute_change,
    100.0 * (50::numeric - (-100::numeric))
        / NULLIF(ABS(-100::numeric), 0) AS relative_to_absolute_base;
-- +150; +150%.
```

However, this is a **different ratio definition**, not a silent replacement for the standard MoM formula. For metrics that can go negative, publish the calculation method, improvement/decline labels, and sign-flip handling.

## 18. `NULL` Differs from 0; Missing Periods Differ from Closed Periods

Three situations may all lack rows in a detail query, yet have completely different meanings:

| State | Example | How to Represent |
|---|---|---|
| **Closed period, zero activity** | April 2026 had no `PAID` orders | **0**, if the metric is a transaction sum and data is confirmed complete |
| **Period not yet loaded or data lost** | April pipeline failed | **Unknown** (`NULL` or explicit status), never 0 |
| **No prior baseline within analysis scope** | January row when data has no prior December | **No baseline**, leave as `NULL` |

Suppose an operational summary table has:

```text
period_metrics(
    period_start,
    paid_value,
    data_status      -- OPEN / COMPLETE / FAILED / MISSING
)
```

You can define:

```sql
CASE
    WHEN data_status = 'COMPLETE'
         AND paid_value IS NULL THEN 0
    WHEN data_status = 'COMPLETE'
         THEN paid_value
    ELSE NULL
END AS reportable_value
```

Note that this holds only if `NULL` in a `COMPLETE` period genuinely means “zero transactions” rather than missing row-level fields. This is a **business and data quality rule** to specify explicitly, not something `COALESCE` can decide on its own.

### 18.1. Adding a Comparison Status Column

A report is easier to interpret with `comparison_status`:

```sql
CASE
    WHEN previous_value IS NULL THEN 'NO_BASELINE'
    WHEN previous_value = 0 THEN 'ZERO_BASELINE'
    WHEN current_value IS NULL THEN 'CURRENT_NOT_AVAILABLE'
    ELSE 'COMPARABLE'
END AS comparison_status
```

This is only an **illustrative priority order**; adjust if both periods are missing or if data-error flags should take precedence over “no baseline”.

Crucially, **never coerce all `NULL`s to 0** and run a division that misleads readers into thinking every period had complete data.

## 19. Comparing Two Periods with `CASE` or `FILTER` for Single-Row Output

If a dashboard only needs **one current KPI** and **one prior-period KPI**, you do not necessarily need to aggregate a series of months and apply `LAG`.

### 19.1. Conditional Aggregation

Example comparing **full July** vs. **full June** using `FILTER` in PostgreSQL:

```sql
WITH sums AS (
    SELECT
        COALESCE(
            SUM(amount_k_vnd) FILTER (
                WHERE ordered_at >= (
                    TIMESTAMP '2026-07-01'
                    AT TIME ZONE 'Asia/Ho_Chi_Minh'
                )
                AND ordered_at < (
                    TIMESTAMP '2026-08-01'
                    AT TIME ZONE 'Asia/Ho_Chi_Minh'
                )
            ), 0::numeric
        ) AS current_value,
        COALESCE(
            SUM(amount_k_vnd) FILTER (
                WHERE ordered_at >= (
                    TIMESTAMP '2026-06-01'
                    AT TIME ZONE 'Asia/Ho_Chi_Minh'
                )
                AND ordered_at < (
                    TIMESTAMP '2026-07-01'
                    AT TIME ZONE 'Asia/Ho_Chi_Minh'
                )
            ), 0::numeric
        ) AS previous_value
    FROM period_lab_orders
    WHERE status = 'PAID'
      AND ordered_at >= (
          TIMESTAMP '2026-06-01'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND ordered_at < (
          TIMESTAMP '2026-08-01'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
)
SELECT
    current_value,
    previous_value,
    current_value - previous_value AS change_k_vnd,
    ROUND(
        100.0 * (current_value - previous_value)
        / NULLIF(previous_value, 0),
        2
    ) AS change_pct
FROM sums;
-- 1250 | 1600 | -350 | -21.88
```

The input `WHERE` range bounds the scan to two months; each `FILTER` defines that period's contribution. On large tables, direct predicates on `ordered_at` can utilize indexes when the optimizer deems it beneficial.

### 19.2. Equivalent Using `SUM(CASE WHEN ...)`

In engines without `FILTER`:

```sql
SUM(
    CASE
        WHEN ordered_at >= current_start
         AND ordered_at < current_end
        THEN amount_k_vnd
        ELSE 0
    END
) AS current_value
```

Place this expression inside a query where `current_start` and `current_end` are declared via CTE, parameters, or a `boundaries` table.

**Which approach to choose?**

- Want a **multi-month trend table**: group by period, then use `LAG` or a period-key `JOIN`.
- Want a **single KPI card for two fixed ranges**: `SUM(...) FILTER` or `SUM(CASE...)` is usually concise.
- Want **complex comparison windows** with many dimensions and completeness rules: consider a calendar/snapshot table and well-named CTEs.

## 20. Comparing This Year vs. Last Year When a Period Is Incomplete

YoY can also fall into the **partial current period** trap.

For example, viewing a report on July 16, 2026 involves at least two distinct questions:

1. **Full July 2026 vs. full July 2025** — only valid once July 2026 is complete or using labeled forecasts.
2. **July 1–15, 2026 vs. July 1–15, 2025** — MTD comparison across equal completed day counts.

On the sample data:

```text
Jul 1–15, 2026: 700
Jul 1–15, 2025: 400
Δ = +300
YoY MTD = +75%
```

Whereas **full July** is `1250` vs. `900`, or `+38.89%`.

Both figures are accurate against the lesson's dataset, yet they compare **two different scopes**.

### 20.1. February 29 and Shorter Months

If an MTD period ends after February 28 in a leap year while the comparison year is non-leap, “same elapsed calendar days” cannot simply swap the **year** on a date without checking the calendar.

Options include:

- Compare **same day of month** when that date exists in both years.
- Compare **same count of completed days**, adjusted for shorter months.
- Compare **same fraction of period length**, e.g., 50% of days in the month.
- Compare **same day of week**, when weekly seasonality dominates.

No single rule automatically fits all reports. When handling Feb 29 or 4-4-5 fiscal calendars, use a business calendar table with an explicit **comparison period** mapping column.

### 20.2. Day-Count and Day-of-Week Effects

February sales usually cannot be compared directly to March on raw totals without accounting for month length. MoM **total sales** remains a valid metric, yet conclusions about **daily selling pace** require an additional metric such as:

```text
Average sales per calendar day
    = full-month sales / calendar days in that month
```

or **per business day**, if the company tracks working/holiday schedules. Never estimate business days using `EXTRACT(DAY FROM month_end)`; excluding weekends, holidays, and branch closures requires a **working calendar table**.

## 21. Period Comparisons on Fiscal Calendars, Not Just Gregorian

Many organizations use:

- Fiscal quarters starting in a month other than January.
- Weeks starting on Sunday.
- 4-4-5 week fiscal calendars for reporting periods.
- Promotional windows or academic terms with arbitrary start/end dates.

In such cases:

```sql
DATE_TRUNC('month', ordered_at ...)
```

no longer suffices to define every “business period”. One design pattern is a `reporting_calendar` table:

```text
calendar_date
period_id
period_sequence
period_start
period_end_exclusive
fiscal_year
fiscal_quarter
is_closed
comparison_period_id
```

When aggregating by `period_id`, you can join via **`comparison_period_id`** or use `period_sequence - 1` to locate the exact comparison period defined by the business.

```sql
-- Pseudocode SQL: reporting_calendar / period_metrics are
-- illustrative schemas, not created in the practice script.
SELECT
    cur.period_id,
    cur.metric_value AS current_value,
    prev.metric_value AS previous_value
FROM period_metrics AS cur
JOIN reporting_periods AS p
    ON p.period_id = cur.period_id
LEFT JOIN period_metrics AS prev
    ON prev.period_id = p.comparison_period_id;
```

This is more general than “subtract exactly one month”, because the controlled period table itself dictates **the comparison period**.

## 22. When Historical Data Changes After Closing a Report

An MoM report can change even if the current month receives no new orders whenever historical data is modified.

For example:

- A June order that was `PAID` gets refunded later.
- A May order arrives late on the day July's report runs.
- A record has its `ordered_at` or `region` edited, moving between buckets.
- Finance changes revenue recognition rules.

Then running the exact same SQL at two points in time yields **two different “last month” numbers**.

### 22.1. “Current Data State” vs. “Point-in-Time Snapshot”

There are two valid models:

1. **Recomputed history**: each report run recomputes full history from current data state. Easily reflects corrections, though old numbers shift.
2. **Frozen snapshot**: stores finalized figures at an `as_of` / `snapshot_version`, along with status/methodology. Easy to reproduce published reports, though restatements require an explicit process.

If you need to explain “why does last month today differ from the report sent last month?”, you must know which model was chosen. `LAG` and `JOIN` by themselves **do not solve** post-close data mutation.

### 22.2. Retaining Metadata on Report Output

At minimum, preserve:

```text
metric_name
metric_definition_version
period_start / period_end_exclusive
comparison_period_start / comparison_period_end_exclusive
business_timezone
as_of / data_watermark
is_complete
current_value
previous_value
absolute_change
change_pct
```

Not every field needs to appear on a chart, yet a sound analytics system should be able to trace them to explain reported figures.

## 23. Performance of Period-Comparison Queries

At large scale, the main cost typically lies in **scanning and aggregating detail records**, not in running `LAG()` over a few dozen aggregated monthly rows.

### 23.1. Filtering Time with Two Bounds on the Raw Column

With a B-tree index on `ordered_at`, the predicate:

```sql
WHERE ordered_at >= (
    TIMESTAMP '2026-01-01'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND ordered_at < (
    TIMESTAMP '2026-08-01'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
```

keeps `ordered_at` untransformed and allows range scans.

Conversely:

```sql
WHERE DATE_TRUNC(
    'month',
    ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
) = TIMESTAMP '2026-07-01'
```

evaluates an expression on the column for every row; a standard index on `ordered_at` does not automatically accelerate that expression filter. Expression indexes or special optimizations may exist depending on the engine, but the **half-open range** pattern is generally simpler and clearer.

### 23.2. Indexes and Partitioning

On production tables, consider:

```sql
CREATE INDEX idx_period_lab_orders_status_time
ON period_lab_orders (status, ordered_at);
```

This is an example index for queries commonly filtering by `status` and timestamp. On a temporary table of a couple dozen rows, the database may choose a sequential scan even if the index exists; never treat that as proof of a bad query.

On very large datasets, architecture may also use **time partitioning**, **materialized views**, or **period summary tables**, depending on update patterns, latency SLAs, and dimensionality.

### 23.3. Aggregate Once, Compare Multiple Periods

Instead of re-running `SUM(amount)` per month in application code:

1. Aggregate all months in scope with a single `GROUP BY`.
2. Build a full calendar spine if needed.
3. Compute `LAG` or `JOIN` over the aggregated dataset.

Example once a contiguous monthly spine exists:

```sql
SELECT
    month_start,
    paid_value_k_vnd,
    LAG(paid_value_k_vnd, 1) OVER (
        ORDER BY month_start
    ) AS previous_month_value,
    LAG(paid_value_k_vnd, 12) OVER (
        ORDER BY month_start
    ) AS same_month_previous_year_value
FROM monthly_complete
ORDER BY month_start;
```

Here `monthly_complete` is an illustrative table/CTE that must have **exactly one row per month** and at least 12 months of history for `LAG(12)` to represent YoY.

### 23.4. Do Not Optimize by Changing the Question

Replacing MoM with “compared to the most recent row with data” may shorten SQL, yet it is **semantically wrong** when the prior month had no activity. Likewise, replacing 15-day MTD with the full prior month just because it is easier to filter produces an apples-to-oranges comparison.

**Get period definitions and data quality right first; optimize execution second.**

## 24. Differences Across SQL DBMSs

The concept **build period key → aggregate → fetch comparison period → compute difference** is universal. Syntax for each step varies.

| Need | PostgreSQL | SQL Server | MySQL 8+ | Modern SQLite |
|---|---|---|---|---|
| Month-start key | `DATE_TRUNC('month', ts)` | `DATETRUNC(month, ts)` on supported versions, or `DATEFROMPARTS` expression | `DATE_FORMAT(ts, '%Y-%m-01')` with appropriate cast | `date(ts, 'start of month')` |
| Previous month | `period - INTERVAL '1 month'` | `DATEADD(month, -1, period)` | `DATE_SUB(period, INTERVAL 1 MONTH)` | `date(period, '-1 month')`; check month-end dates |
| Prior row value | `LAG(...) OVER (...)` | `LAG(...) OVER (...)` | `LAG(...) OVER (...)` | `LAG(...) OVER (...)` |
| Generate month spine | `generate_series` with timestamps | Calendar table, recursive CTE, or series function where supported | Calendar table or recursive CTE | Calendar table or recursive CTE |
| Conditional sum | `SUM(x) FILTER (WHERE...)` | `SUM(CASE WHEN ... THEN x ELSE 0 END)` | `SUM(CASE WHEN ... THEN x ELSE 0 END)` | `FILTER` supported in modern versions |
| Time zones | `AT TIME ZONE` with IANA zone name | `AT TIME ZONE` with platform zone names | `CONVERT_TZ` with configured time zone tables | Application/ingestion-side conversion rules |

**Never copy time zone syntax verbatim across engines.** Zone names, timestamp types, DST rules, and type inference can differ; test dates near midnight and your business time zone.

### 24.1. A MySQL 8+ Pattern with `LAG`

Assuming `monthly_metrics(month_start DATE, paid_value DECIMAL(12,2))` already contains **all months**:

```sql
SELECT
    month_start,
    paid_value,
    LAG(paid_value) OVER (
        ORDER BY month_start
    ) AS previous_value
FROM monthly_metrics
ORDER BY month_start;
```

`LAG` works similarly to PostgreSQL. Building the full calendar spine, converting time zones, casting `DECIMAL`, and tracking period completeness require MySQL-appropriate constructs.

### 24.2. SQL Server with `DATEADD`

If `monthly_metrics` has `period_start DATE`:

```sql
SELECT
    cur.period_start,
    cur.paid_value AS current_value,
    prev.paid_value AS previous_value
FROM monthly_metrics AS cur
LEFT JOIN monthly_metrics AS prev
    ON prev.period_start = DATEADD(month, -1, cur.period_start);
```

With month-start keys, subtracting one month avoids 31st-of-month clamping issues when finding the prior period. On versions supporting `DATETRUNC`, you can also normalize the period key directly during aggregation.

### 24.3. SQLite and Calendar Generation

Modern SQLite supports window functions such as `LAG`, though its date/time model differs from PostgreSQL. When `month_start` is an ISO date string formatted `YYYY-MM-01`, you can compute the prior month via:

```sql
date(month_start, '-1 month')
```

Because values are always **the first of the month**, month-end adjustment rules do not affect subtraction as they do for days 29/30/31. Keep `YYYY-MM-DD` formatting and time zone normalization consistent.

## 25. Common Mistakes in Period Comparisons

| Mistake | Consequence | Fix |
|---|---|---|
| Using `LAG` directly on orders | Compares to **previous order**, not previous period | Aggregate to one row per period first |
| Using `LAG` only on months with data | Skips empty months, grabbing **most recent active month** | Build a calendar spine or `JOIN` by period key |
| Forgetting `PARTITION BY region` | Mixes periods across different regions | Partition `LAG` by all reporting dimensions |
| `GROUP BY EXTRACT(MONTH...)` | Merges the same month across multiple years | Use month-start date or both year and month |
| Coercing every absent period to `0` | Hides missing/unloaded data errors | Distinguish complete vs. unknown periods |
| Using `LAG(...,1,0)` to “avoid NULL” | First period falsely appears to have a 0 baseline | Leave `NULL` when no baseline exists |
| Computing `(C-P)/P` when `P=0` | Division by zero or fabricated rate | Use `NULLIF`, display N/A per policy |
| Calling growth from 0 to 1500 “+100%” | Invalid percentage definition | Report +1500 absolute, % undefined |
| Comparing 15-day MTD against full 30-day prior month | Unequal time exposure | Compare equivalent elapsed windows |
| Comparing an open quarter against a closed quarter | Misleading artificial drop | Use matching QTD or provisional label |
| Using `LAG(12)` on a gapped calendar | Not actually same period last year | Use contiguous spine or `JOIN` minus one year |
| Omitting region in YoY `JOIN` | Multiplies rows and mismatches groups | Join on both region and period key |
| Grouping Vietnam months using UTC timestamps | Near-midnight orders fall into wrong month | Convert `TIMESTAMPTZ` to business time zone |
| Using `BETWEEN` up to 23:59:59 | Drops records with fractional seconds | Use `[period_start, next_start)` |
| Averaging regional % to get company-wide % | Unweighted average ignores base size | Recompute from total C and total P |
| Summing daily `COUNT(DISTINCT customer_id)` for monthly total | Double-counts repeat customers across days | Compute distinct count over full period |
| Summing daily snapshot balances for monthly balance | Repeatedly sums stock state | Select period-end snapshot |
| Placing `WHERE` after `LAG` carelessly | Can strip baseline rows from window | Separate window calculation and display filtering |
| Adding indexes before finalizing period definitions | Fast query returning wrong business numbers | Finalize metric and calendar first |
| Failing to store `as_of` cutoff | Cannot reproduce historical numbers | Record data watermark or snapshot version |

## 26. Guided Practice

Run the script from Section 3 before trying the exercises below.

### 26.1. Guided Lab A — Getting Exact Full-Month Totals for July and June

```sql
SELECT
    DATE_TRUNC(
        'month',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS month_start,
    SUM(amount_k_vnd) AS paid_value_k_vnd
FROM period_lab_orders
WHERE status = 'PAID'
  AND ordered_at >= (
      TIMESTAMP '2026-06-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
  AND ordered_at < (
      TIMESTAMP '2026-08-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
GROUP BY 1
ORDER BY month_start;
```

Result:

```text
2026-06-01 → 1600
2026-07-01 → 1250
```

July `PENDING` and June `CANCELLED` orders are excluded.

### 26.2. Guided Lab B — Using `LAG` for Two Months

```sql
WITH monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
      AND ordered_at >= (
          TIMESTAMP '2026-06-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND ordered_at < (
          TIMESTAMP '2026-08-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    GROUP BY 1
)
SELECT
    month_start,
    paid_value_k_vnd,
    LAG(paid_value_k_vnd) OVER (
        ORDER BY month_start
    ) AS previous_value
FROM monthly
ORDER BY month_start;
```

Because both June and July are present, July receives `previous_value = 1600` accurately.

### 26.3. Guided Lab C — Exposing the Missing-April Bug

```sql
WITH monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value_k_vnd
    FROM period_lab_orders
    WHERE status = 'PAID'
      AND ordered_at >= (
          TIMESTAMP '2026-01-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND ordered_at < (
          TIMESTAMP '2026-08-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    GROUP BY 1
)
SELECT
    month_start,
    paid_value_k_vnd,
    LAG(paid_value_k_vnd) OVER (
        ORDER BY month_start
    ) AS previous_visible_month
FROM monthly
ORDER BY month_start;
```

Observe: May's row shows `previous_visible_month = 900` from **March**, not April. Revisit the full pattern in Section 8 to see that with April on the calendar, May's `previous_paid_value` is **0**.

### 26.4. Guided Lab D — July YoY Comparison

Run the self-`JOIN` query from Section 12.1. Current period `2026-07-01`, comparison period `2025-07-01`: **1250** and **900** respectively. Result: **+350**, **+38.89%**.

### 26.5. Guided Lab E — 15-Day MTD Comparison

Run the `FILTER` query from Section 13.2. Result:

```text
current_mtd = 700
previous_mtd = 1000
change_k_vnd = -300
change_pct = -30.00
```

Changing the prior period to full June yields a different number, but is no longer comparing **two completed 15-day spans**.

## 27. Practice Exercises

All exercises use `period_lab_orders` from Section 3. Before writing SQL for each exercise, identify **what each output row represents** and **what exact range defines the comparison period**.

### Exercise 1 — From Detail Records to Months

Write SQL computing `paid_value_k_vnd` per month in `Asia/Ho_Chi_Minh`, counting only `status='PAID'`. Why does April 2026 not appear when only running `GROUP BY` on source rows?

### Exercise 2 — Reading MoM Numbers

Compute the absolute and percentage change of February 2026 vs. January 2026; then March vs. February. State the units of your results.

### Exercise 3 — The Empty-Month Trap

Run `LAG()` over `PAID` groups from Jan to Jul 2026 **without building a month calendar**. Which month gets compared against the wrong “calendar previous month”? Which month does it actually compare against?

### Exercise 4 — Building a Period Calendar

Write a `months` CTE using `generate_series()` for all **7 months** from Jan to Jul 2026. `LEFT JOIN` to the monthly summary and represent closed months without orders as 0.

### Exercise 5 — Zero Baseline

April has value 0 and May has 1500. What is the absolute change? Why must we not call this “+100%”? Write the SQL expression handling a zero denominator.

### Exercise 6 — Fetching the Exact Prior Month via `JOIN`

Write a self-`JOIN` on the monthly summary table using:

```text
prev.month_start = current.month_start - 1 calendar month
```

For May, if April has no row in the summary table, what should `previous_value` be before applying any zero-fill policy?

### Exercise 7 — Comparing by Region

Write `LAG` partitioned by region. Given June North = 1000, July North = 700, June South = 600, July South = 550, compute the variance for each region.

### Exercise 8 — July YoY

Write a query comparing July 2026 `PAID` total against July 2025 using the **month-start key**. Compute the difference and YoY percentage.

### Exercise 9 — YoY by Region

Compute July YoY for North and South. Why must `region` be included in the join condition to the prior year?

### Exercise 10 — MTD as of July 16

Suppose the cutoff is **00:00 on 2026-07-16** Vietnam time. Compare Jul 1–15 against **Jun 1–15**. Use half-open ranges and predict the totals, difference, and percentage.

### Exercise 11 — Filter Dropping the Baseline

Why can a query with `WHERE month_start >= '2026-02-01'` at the **same query level** as `LAG` cause February to receive `NULL` instead of 1000? Write a CTE approach that keeps January for the calculation phase and displays only from February onward.

### Exercise 12 — Quarter-in-Progress

Based on the sample data, compute Q1 and Q2/2026 totals. Should you directly compare Q3 (which only has July) against full three-month Q2 to conclude quarterly growth/decline? Why?

### Exercise 13 — Conversion Rate

Prior period had 100 orders from 2000 visits; current period has 120 orders from 2000 visits. Compute each period's rate, **percentage-point** difference, and **relative** change.

### Exercise 14 — Missing Values vs. Zero

Two situations: (A) April data is closed with no `PAID` orders; (B) April had a pipeline ingestion failure so order counts are unknown. Should `paid_value_k_vnd` be recorded as `0` in each situation? Why?

### Exercise 15 — End-of-Month Stock Metrics

You are asked to compare “end-of-month inventory” vs. “prior end-of-month inventory”. Why shouldn't you use `SUM(stock_balance)` across snapshots in the month? Describe how to pick one valid snapshot per month and compare them.

<details>
<summary>Answer Key and Explanations</summary>

**Exercise 1:** Group by `DATE_TRUNC('month', ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date`, filter `PAID`, and compute `SUM(amount_k_vnd)`. April does not appear because there are no `PAID` rows; `GROUP BY` only forms groups from keys actually present in the input.

```sql
SELECT
    DATE_TRUNC(
        'month',
        ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS month_start,
    SUM(amount_k_vnd) AS paid_value_k_vnd
FROM period_lab_orders
WHERE status = 'PAID'
GROUP BY 1
ORDER BY month_start;
```

**Exercise 2:** February vs. January is `1200-1000=+200` thousand VND, `+20%`. March vs. February is `900-1200=-300` thousand VND, `-25%`.

**Exercise 3:** **May** gets compared against **March** (`900`) because April has no `PAID` group. The data needs an April row (0 if closed) or a join on the prior-month key leaving `NULL` when absent.

**Exercise 4:** Calendar CTE:

```sql
WITH months AS (
    SELECT g.month_ts::date AS month_start
    FROM generate_series(
        TIMESTAMP '2026-01-01',
        TIMESTAMP '2026-07-01',
        INTERVAL '1 month'
    ) AS g(month_ts)
),
monthly AS (
    SELECT
        DATE_TRUNC(
            'month',
            ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        SUM(amount_k_vnd) AS paid_value
    FROM period_lab_orders
    WHERE status = 'PAID'
    GROUP BY 1
)
SELECT
    m.month_start,
    COALESCE(x.paid_value, 0::numeric) AS paid_value
FROM months AS m
LEFT JOIN monthly AS x ON x.month_start = m.month_start
ORDER BY m.month_start;
```

In this sample, April gets 0 under the assumption that the period is closed.

**Exercise 5:** Absolute change is `+1500` thousand VND. The ratio `(1500-0)/0` is undefined:

```sql
ROUND(
    100.0 * (current_value - previous_value)
    / NULLIF(previous_value, 0),
    2
)
```

**Exercise 6:** Join `prev.month_start = (cur.month_start - INTERVAL '1 month')::date`. If the summary table lacks April, May's `previous_value` is **`NULL`** and must not pull March. Any rule turning `NULL` into 0 must depend on April's data status.

**Exercise 7:** Window:

```sql
LAG(paid_value_k_vnd) OVER (
    PARTITION BY region
    ORDER BY month_start
)
```

North: `700-1000=-300`, or `-30%`. South: `550-600=-50`, or about `-8.33%`.

**Exercise 8:** July 2026 has `1250`; July 2025 has `900`. Difference `+350`, YoY `+38.89%`. Use:

```sql
prev.month_start = (
    cur.month_start - INTERVAL '1 year'
)::date
```

on the `monthly` summary CTE as in Section 12.

**Exercise 9:** North: `700` vs. `400`, up `+300` or `+75%`. South: `550` vs. `500`, up `+50` or `+10%`. You must join on both `region` and `month_start`; joining only on month would match July 2026 North against both North and South of July 2025.

**Exercise 10:** Use `[2026-07-01,2026-07-16)` and `[2026-06-01,2026-06-16)` in Vietnam time. Current result `700`, previous `1000`, change `-300`, rate `-30%`.

**Exercise 11:** `WHERE` drops January before computing the window function, leaving February without a prior row. Correct pattern:

```sql
WITH compared AS (
    SELECT
        month_start,
        paid_value_k_vnd,
        LAG(paid_value_k_vnd) OVER (
            ORDER BY month_start
        ) AS previous_value
    FROM monthly_complete
)
SELECT *
FROM compared
WHERE month_start >= DATE '2026-02-01'
ORDER BY month_start;
```

`monthly_complete` is a filled monthly table or CTE containing January prior to display filtering.

**Exercise 12:** Q1 = `1000+1200+900=3100`; Q2 = `0+1500+1600=3100`, so Q2 vs. Q1 QoQ is `0%`. Q3 only contains July in the data and is an **incomplete quarter**, so never use it to draw **full-quarter** growth/decline conclusions.

**Exercise 13:** Previous `100/2000=5%`; current `120/2000=6%`. Up **1 percentage point** and up **20% relative** from the 5% base.

**Exercise 14:** (A) can be recorded as **0** once the period is confirmed closed with zero `PAID` orders; (B) must stay **unknown/NULL**—an ingestion failure cannot be treated as 0.

**Exercise 15:** Inventory is a point-in-time state; summing snapshots repeatedly counts the same stock. Pick the **last valid snapshot before each period's cutoff** with clear rules for missing snapshots and time zones, then compare against the prior period's ending snapshot via `LAG` on a full spine or period-key `JOIN`.

</details>

## 28. Reference Patterns and Closing Principles

Mental checklist for **MoM**:

```text
1. Lock down metric, timezone, grain, and open/closed period rules.
2. Aggregate detail records into one row per (dimension, month).
3. Generate all months (and dimension combinations) needed for comparison.
4. Convert NULL to 0 only when period data completeness is confirmed.
5. Use LAG(1) PARTITION BY dimension ORDER BY month
   or JOIN on key (month - 1 month).
6. Δ = current - previous.
7. % = 100 × Δ / NULLIF(previous, 0).
8. Expose baseline, period status, and cutoff metadata in outputs.
```

Mental checklist for **YoY**:

```text
1. Use the exact same metric definition and dimensions as current period.
2. Match against period_key - 1 year, or LAG(12) on a complete monthly spine.
3. Ensure both periods have equivalent completeness.
4. Distinguish full periods from YTD/MTD/QTD.
5. Handle missing periods, zero baselines, seasonality, and length differences.
```

**Three most important rules:**

1. **`LAG` reads the preceding row; for true “prior calendar period” comparisons, ensure a gap-free calendar or join on period key.**
2. **0 differs from `NULL`: closed periods with no activity can be 0, whereas missing-data periods must remain unknown.**
3. **Comparisons are meaningful only when both periods share the same metric definition, grain, and comparable time span.**

When you follow all three rules, “current period vs. previous period” queries become a reliable analytical tool: showing not just how much a number rose or fell, but **compared to what**, **from which data**, and **under what comparison conditions**.
