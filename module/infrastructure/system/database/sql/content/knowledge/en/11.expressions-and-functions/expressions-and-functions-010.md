# Date/Time Arithmetic, Intervals, and Time Differences in SQL

Date and time values appear in almost every data system: when a customer places an order, payment due dates, support ticket resolution time, account age, delivery schedules, or total equipment downtime. SQL lets you **add or subtract a duration**, **compute the difference between two points in time**, and **extract date/time components** directly inside queries.

However, the phrase "add one day" can mean two different things: *tomorrow at the same local wall-clock time* or *exactly 24 hours later*. "One month" does not have a fixed length, and "the difference between two timestamps" may need to be measured in **actual elapsed seconds**, **calendar days**, or **date boundary crossings**. Picking the wrong operation commonly causes bugs at month-end, leap years, near midnight, and across daylight saving time transitions.

This lesson belongs to the **Expressions and Functions** chapter of Database SQL, showing how to determine the right data types and semantics before performing temporal arithmetic. **PostgreSQL** is used for the primary hands-on section; MySQL, SQL Server, and SQLite syntax are compared separately because temporal arithmetic is not uniform across systems.

## 1. Three Questions to Clarify Before Computing

For every requirement involving dates and times, answer three questions:

1. **What does the value represent?** A calendar date (`DATE`), a clock time (`TIME`), a local date-time (`TIMESTAMP`), or an exact point on the global timeline (`TIMESTAMPTZ`)?
2. **What does the added/subtracted interval mean?** Calendar days, calendar months, exactly N hours/minutes/seconds, or **business days** per a company calendar?
3. **In what unit is the result expected?** A new date/deadline, an `INTERVAL` duration, total seconds, whole days, or calendar months/years?

Example of different requirements starting from the same timestamp:

| Requirement | Interpretation to Choose | Suitable Calculation |
|---|---|---|
| "Expires exactly 48 hours after creation" | 48 real hours | Creation instant `+ INTERVAL '48 hours'` |
| "Reschedule 7 days later" | Clarify 7 calendar days vs. 168 hours | Calendar date `+ 7` or instant `+ INTERVAL '168 hours'` |
| "Bill on the same day next month" | Calendar month arithmetic | Date or timestamp `+ INTERVAL '1 month'`, with month-end rule |
| "How long did it take to close the ticket?" | Duration between end and start instants | `closed_at - opened_at` |
| "How many orders on June 1 in Vietnam?" | Day boundaries in Vietnam time zone | Two local-midnight instants, filtered with `>=` and `<` |
| "Add 3 business days" | Skip weekends/holidays per company calendar | Working calendar and business rules, not just `INTERVAL '3 days'` |

The most important word here is **semantics**: SQL can calculate accurately according to its own rules, yet the query will still be wrong if those rules differ from business intent.

## 2. Distinguishing Temporal Data Types

PostgreSQL has the following common types:

| Type | Example | Meaning |
|---|---|---|
| `DATE` | `DATE '2026-06-01'` | A calendar date, no time |
| `TIME WITHOUT TIME ZONE` | `TIME '09:30:00'` | Time of day, without date or zone |
| `TIMESTAMP WITHOUT TIME ZONE` | `TIMESTAMP '2026-06-01 09:30:00'` | Wall-clock date and time without specifying a time zone |
| `TIMESTAMP WITH TIME ZONE` (`TIMESTAMPTZ`) | `TIMESTAMPTZ '2026-06-01 09:30:00+07'` | An absolute instant; displayed in the session time zone |
| `INTERVAL` | `INTERVAL '2 days 3 hours'` | A span/duration to add/subtract or represent time differences |

**Do not confuse PostgreSQL `TIMESTAMP` with `TIMESTAMPTZ`.** A zone-less `2026-06-01 09:30:00` can refer to many different real instants across regions. A `TIMESTAMPTZ` value identifies an instant via the offset/zone given on input; PostgreSQL may display it with a different hour depending on the session `TimeZone`.

```sql
-- PostgreSQL: inspect the actual types of expressions.
SELECT
    pg_typeof(DATE '2026-06-01') AS date_type,
    pg_typeof(TIMESTAMP '2026-06-01 09:30') AS timestamp_type,
    pg_typeof(TIMESTAMPTZ '2026-06-01 09:30+07') AS instant_type,
    pg_typeof(INTERVAL '2 days') AS interval_type;
```

`pg_typeof()` is PostgreSQL-specific. In other systems, type names and temporal interpretations differ, so conversion examples must be adapted to the target platform.

### 2.1. Instants vs. Local Wall Times

Consider the same instant:

```text
2026-06-01 09:00:00+07  in Asia/Ho_Chi_Minh
             │
             └── same instant ── 2026-06-01 02:00:00+00 in UTC
```

Two different representations **do not mean two different events**. When computing elapsed time between real-world events, use consistent instant representations. When computing "next Monday at 09:00 in a specific city", preserve local date-time semantics and the business time zone.

### 2.2. `INTERVAL` Is Not a Point in Time

`DATE` and `TIMESTAMPTZ` represent **points/dates**, whereas `INTERVAL` represents an **offset/duration**.

```sql
SELECT
    INTERVAL '2 days'             AS two_days,
    INTERVAL '3 hours 15 minutes' AS work_duration,
    INTERVAL '1 month'            AS one_calendar_month;
```

You cannot ask how many **exact seconds** `INTERVAL '1 month'` equals in all situations, because months have 28, 29, 30, or 31 days. Similarly, with zoned instants, "1 calendar day" can differ from "24 elapsed hours" in regions with daylight saving time.

## 3. Date Arithmetic (`DATE`)

### 3.1. Adding or Subtracting Integer Days

In PostgreSQL, `DATE + INTEGER` returns a `DATE`:

```sql
SELECT
    DATE '2026-06-01' + 7 AS one_week_later,
    DATE '2026-06-01' - 3 AS three_days_earlier;
```

Results are `2026-06-08` and `2026-05-29`, respectively. This shifts by **calendar days**, matching questions like "due in seven calendar days".

```sql
SELECT DATE '2026-12-31' + 1 AS next_date;
-- 2027-01-01.
```

PostgreSQL handles month and year rollovers in calendar arithmetic; you never need to hand-code days-per-month logic.

### 3.2. Adding an `INTERVAL` to a `DATE`

```sql
SELECT
    DATE '2026-06-01' + INTERVAL '2 days'   AS after_two_days,
    DATE '2026-06-01' + INTERVAL '3 hours'  AS after_three_hours;
```

In PostgreSQL, adding an `INTERVAL` to a `DATE` generally produces a **`TIMESTAMP`**, because an interval can contain hours/minutes/seconds. The second example evaluates to `2026-06-01 03:00:00`, starting from the beginning of the day. Therefore:

- Use `date_col + 7` when you want to add **seven days and keep a `DATE`**.
- Use `date_col + INTERVAL '7 days'` when you need to work with a date-time timestamp.
- If a `DATE` is needed after adding an `INTERVAL`, cast explicitly: `CAST(... AS DATE)`.

```sql
SELECT CAST(
    DATE '2026-06-01' + INTERVAL '1 month'
    AS DATE
) AS next_month_date;
-- 2026-07-01.
```

The result type choice must match the target column's meaning. If a payment due column stores only a calendar date, converting back to `DATE` makes sense; if the deadline includes an exact time of day, do not discard the time component.

### 3.3. Leap Years and February 29

```sql
SELECT
    DATE '2024-02-28' + 1 AS leap_year_next_day,
    DATE '2025-02-28' + 1 AS common_year_next_day;
```

In leap year 2024, the day after `02-28` is `02-29`; in common year 2025, the day after `02-28` is `03-01`. Database date types save you from assuming fixed month lengths.

### 3.4. Difference Between Two `DATE` Values

In PostgreSQL:

```sql
SELECT DATE '2026-06-10' - DATE '2026-06-01' AS days_between;
-- 9, type INTEGER.
```

`DATE - DATE` returns the **integer number of days between two dates**, without counting the start date itself as an elapsed day. From June 1 to the start of June 10 is 9 days.

If a business report needs to **count calendar days involved inclusively (both start and end dates)**, the rule differs:

```sql
SELECT (DATE '2026-06-10' - DATE '2026-06-01') + 1
       AS inclusive_calendar_day_count;
-- 10 calendar days.
```

Never add `+1` unconditionally: many metrics such as "days overdue" or "elapsed span" do not count inclusively on both ends.

## 4. `TIMESTAMP` Arithmetic with `INTERVAL`

### 4.1. Adding Hours, Minutes, and Seconds

With zone-less `TIMESTAMP`:

```sql
SELECT
    TIMESTAMP '2026-06-01 09:30:00' + INTERVAL '2 hours'
        AS after_two_hours,
    TIMESTAMP '2026-06-01 09:30:00' + INTERVAL '45 minutes'
        AS after_forty_five_minutes,
    TIMESTAMP '2026-06-01 09:30:00' - INTERVAL '90 seconds'
        AS ninety_seconds_earlier;
```

Results:

| Expression | Result |
|---|---|
| `09:30 + 2 hours` | `2026-06-01 11:30:00` |
| `09:30 + 45 minutes` | `2026-06-01 10:15:00` |
| `09:30 - 90 seconds` | `2026-06-01 09:28:30` |

An `INTERVAL` can combine multiple units:

```sql
SELECT TIMESTAMP '2026-06-01 09:30:00'
       + INTERVAL '1 day 2 hours 15 minutes' AS shifted_time;
-- 2026-06-02 11:45:00.
```

In PostgreSQL, `INTERVAL '90 minutes'` is valid syntax; other DBMSs may use functions like `DATEADD` or `DATE_ADD`.

### 4.2. Subtracting a Duration

```sql
SELECT TIMESTAMP '2026-06-02 08:00:00'
       - INTERVAL '12 hours' AS previous_evening;
-- 2026-06-01 20:00:00.
```

This shifts a timestamp into the past. When the source is a zone-less `TIMESTAMP`, SQL cannot know whether any local hour was skipped or repeated by DST; arithmetic operates purely on naive date-time values.

### 4.3. Negative Intervals

```sql
SELECT
    TIMESTAMP '2026-06-01 09:00:00'
        + INTERVAL '-2 hours' AS two_hours_before,
    TIMESTAMP '2026-06-01 09:00:00'
        - INTERVAL '2 hours' AS also_before;
```

Both operations are equivalent in this simple case. Negative intervals also appear when **end precedes start**, a state that must be distinguished from valid processing durations.

## 5. Difference Between Two `TIMESTAMP` Values

### 5.1. End Timestamp Minus Start Timestamp

In PostgreSQL, `TIMESTAMP - TIMESTAMP` returns an `INTERVAL`:

```sql
SELECT
    TIMESTAMP '2026-06-01 11:45:30'
    - TIMESTAMP '2026-06-01 09:15:00'
    AS processing_duration;
-- 02:30:30.
```

Read as "end time minus start time", so the result is **2 hours, 30 minutes, 30 seconds**.

```sql
SELECT
    TIMESTAMP '2026-06-03 01:00:00'
    - TIMESTAMP '2026-06-02 23:30:00'
    AS overnight_duration;
-- 01:30:00.
```

Subtracting values containing **both date and time** naturally handles durations crossing midnight. Using `TIME` alone can produce negative numbers or wrong context because it lacks date information.

### 5.2. When You Only Have `TIME`, You Need the Accompanying Date

```sql
SELECT TIME '01:00:00' - TIME '23:30:00' AS clock_difference;
-- -22:30:00 in PostgreSQL when treated as two times on the same day.
```

If an employee starts a shift at 23:30 and finishes at 01:00 **the next day**, you must store start and end dates or have an explicit overnight-shift rule. The database cannot infer from two bare time values that one belongs to tomorrow.

**Good data modeling:** store `started_at` and `finished_at` using temporal types that include the date; do not try to infer elapsed duration from two date-less `TIME` columns.

### 5.3. Negative Intervals and Out-of-Order Data

```sql
SELECT
    TIMESTAMP '2026-06-01 08:00:00'
    - TIMESTAMP '2026-06-01 10:00:00'
    AS unexpected_duration;
-- -02:00:00.
```

A negative result is valid in calendar arithmetic, but for "ticket resolution time" it usually signals **reversed timestamps** or bad input data. Validate before calculating:

```sql
SELECT
    ticket_id,
    opened_at,
    closed_at,
    CASE
        WHEN closed_at IS NULL THEN 'OPEN'
        WHEN closed_at < opened_at THEN 'INVALID_ORDER'
        ELSE 'CLOSED'
    END AS record_state
FROM support_tickets;
```

This query assumes table `support_tickets` has the corresponding columns. Never blindly use `ABS(closed_at - opened_at)` to turn negative intervals positive without investigating the root cause, as that hides upstream data bugs.

## 6. `INTERVAL` and Units: Components vs. Total Duration

An `INTERVAL` value can store months, days, and sub-day time components. Especially in PostgreSQL, months and days carry calendar semantics, so they cannot always be converted into a single fixed number of seconds without changing meaning.

### 6.1. Extracting Components with `EXTRACT`

```sql
SELECT
    EXTRACT(HOUR FROM INTERVAL '1 day 2 hours 30 minutes') AS hour_component,
    EXTRACT(MINUTE FROM INTERVAL '1 day 2 hours 30 minutes') AS minute_component,
    EXTRACT(DAY FROM INTERVAL '1 day 2 hours 30 minutes') AS day_component;
```

The results are **2**, **30**, and **1**, respectively. `EXTRACT(HOUR FROM duration)` asks for the **hour component**, not total hours across the entire duration. A span of 1 day 2 hours has 26 hours if days are treated as 24 hours, yet the `HOUR` component is still 2.

### 6.2. Total Seconds of Difference Between Two Instants

In PostgreSQL, you can get total seconds from subtracting two `TIMESTAMPTZ` values:

```sql
SELECT EXTRACT(
    EPOCH FROM (
        TIMESTAMPTZ '2026-06-01 11:45:30+00'
        - TIMESTAMPTZ '2026-06-01 09:15:00+00'
    )
) AS elapsed_seconds;
-- 9030 seconds.
```

9030 seconds = 2 hours × 3600 + 30 minutes × 60 + 30 seconds. This is useful for measuring processing times, SLA metrics, or computing averages in seconds.

Converting seconds to minutes or hours:

```sql
WITH durations AS (
    SELECT
        TIMESTAMPTZ '2026-06-01 11:45:30+00'
        - TIMESTAMPTZ '2026-06-01 09:15:00+00'
        AS elapsed
)
SELECT
    EXTRACT(EPOCH FROM elapsed) AS seconds_total,
    EXTRACT(EPOCH FROM elapsed) / 60 AS minutes_total,
    EXTRACT(EPOCH FROM elapsed) / 3600 AS hours_total
FROM durations;
```

The results are **9030 seconds**, **150.5 minutes**, and **2.508333… hours**. If the application needs whole minutes, specify whether to **round**, **truncate**, or **round up**; do not rely on arbitrary casting since fractional truncation differs across DBMSs.

### 6.3. Do Not Default "One Month" to Seconds

```sql
SELECT
    DATE '2026-02-01' + INTERVAL '1 month' AS after_february,
    DATE '2026-07-01' + INTERVAL '1 month' AS after_july;
```

The span from Feb 1 to Mar 1, 2026 is **28 days**, whereas Jul 1 to Aug 1, 2026 is **31 days**. Both are "add one calendar month".

Functions extracting `EPOCH` from an `INTERVAL` use a convention approximating months as a fixed number of days to represent them in seconds. That approximation **cannot replace real differences between two concrete timestamps** when exact elapsed duration is required. Add the month to a concrete start timestamp first, and then subtract the two timestamps if actual seconds are needed.

## 7. Adding Months and Years: Month-End and Leap Years

### 7.1. One Month Is Not 30 Days

```sql
SELECT
    DATE '2026-01-15' + INTERVAL '1 month' AS plus_one_month,
    DATE '2026-01-15' + INTERVAL '30 days' AS plus_thirty_days;
```

The results are `2026-02-15 00:00:00` and `2026-02-14 00:00:00`, respectively. **"One month"** differs from **"thirty days"**.

### 7.2. Month-End Dates Can Be Clamped

```sql
SELECT
    DATE '2026-01-31' + INTERVAL '1 month' AS after_one_month,
    DATE '2024-01-31' + INTERVAL '1 month' AS leap_year_case;
```

In PostgreSQL, the results are `2026-02-28 00:00:00` and `2024-02-29 00:00:00`. Because day 31 does not exist in the target month, calendar month addition clamps to the last valid day of the target month.

If business logic specifically requires **"the last day of next month"**, express that rule explicitly instead of merely adding one month to an arbitrary date:

```sql
-- Get the last day of the month following 2026-01-15.
SELECT CAST(
    DATE_TRUNC('month', DATE '2026-01-15')
    + INTERVAL '2 months'
    - INTERVAL '1 day'
    AS DATE
) AS last_day_of_next_month;
-- 2026-02-28.
```

`DATE_TRUNC` is a standard PostgreSQL function. Other systems may require dedicated end-of-month functions like `LAST_DAY` or `EOMONTH`.

### 7.3. Stepwise Addition Can Differ from Combined Addition

Because months have varying lengths, order of addition matters:

```sql
SELECT
    (
        DATE '2026-01-30' + INTERVAL '1 month'
    ) + INTERVAL '1 day' AS month_then_day,
    (
        DATE '2026-01-30' + INTERVAL '1 day'
    ) + INTERVAL '1 month' AS day_then_month;
```

Under PostgreSQL rules, `month_then_day` gives **2026-03-01 00:00:00**, while `day_then_month` gives **2026-02-28 00:00:00**. That is because "Jan 30 + one month" clamps to Feb 28 (since Feb has no day 30) before adding one day.

**Never assume calendar interval addition is commutative** like ordinary arithmetic. When designing installment or recurring billing schedules, define the anchor rule clearly:

- Always the **15th** of each month.
- Always the **last day** of each month.
- Or add **one month to the previous cycle date**, accepting step-by-step clamping.

All three rules can produce different payment sequences from the same vague phrase "once a month".

### 7.4. Adding One Year Around February 29

```sql
SELECT DATE '2024-02-29' + INTERVAL '1 year' AS next_year;
-- PostgreSQL: 2025-02-28 00:00:00.
```

For anniversaries, birthdays, or renewal dates, choosing Feb 28 vs. Mar 1 in a non-leap year is a **business rule**; there is no single universally right automatic answer for every product.

## 8. Differences in Years and Months: `AGE` vs. Elapsed Duration

### 8.1. `AGE` Expresses Calendar Difference

PostgreSQL provides `AGE()`:

```sql
SELECT AGE(
    TIMESTAMP '2026-06-15 00:00:00',
    TIMESTAMP '2024-04-10 00:00:00'
) AS calendar_age;
-- 2 years 2 mons 5 days.
```

`AGE(later, earlier)` formats the span in **years, months, and days**, suited for questions like "how many calendar years, months, and days have passed?". It differs from a fixed number of seconds.

```sql
SELECT
    AGE(
        TIMESTAMP '2026-06-15',
        TIMESTAMP '2024-04-10'
    ) AS calendar_difference,
    TIMESTAMP '2026-06-15'
        - TIMESTAMP '2024-04-10'
        AS elapsed_interval;
```

Both values have type `INTERVAL`, yet represent differences for different goals: `AGE` highlights **calendar year/month** components, whereas timestamp subtraction gives elapsed days and hours between the two values.

### 8.2. Computing "Age in Completed Years" Requires Explicit Rules

Given a valid birth date, one way to calculate **completed calendar years** in PostgreSQL is:

```sql
SELECT EXTRACT(
    YEAR FROM AGE(DATE '2026-11-14', DATE '2000-12-20')
) AS completed_years;
-- 25.
```

Someone born on 2000-12-20 has **not yet reached their 26th birthday** on 2026-11-14, so the result is 25. You cannot simply compute `2026 - 2000 = 26` and treat it as completed age in years.

Feb 29 birthdays and legal definitions of age in non-leap years may need specific legal/business specifications. `AGE` is a computational helper, not an automatic specification of every legal age rule.

### 8.3. "Month Difference" Has Multiple Definitions

Between `2026-01-31` and `2026-02-01`:

- **Calendar month boundaries** crossed: 1.
- **Full months** elapsed: roughly 0.
- Actual duration: just 1 day.

Therefore, never ask for "month difference" without defining whether you mean calendar period count, full completed months, or fractional months. PostgreSQL example counting **calendar month index difference**:

```sql
SELECT
    (
        EXTRACT(YEAR FROM DATE '2026-02-01')
      - EXTRACT(YEAR FROM DATE '2026-01-31')
    ) * 12
    + (
        EXTRACT(MONTH FROM DATE '2026-02-01')
      - EXTRACT(MONTH FROM DATE '2026-01-31')
    ) AS calendar_month_boundary_difference;
-- 1.
```

The result does **not** mean a full month has elapsed. It is simply the difference between `(year, month)` indices.

## 9. Time Zones and Daylight Saving Time: "One Day" Can Differ from "24 Hours"

### 9.1. With `TIMESTAMPTZ`, Instants Must Be Understood by Region

When computing differences between real instants, subtract two `TIMESTAMPTZ` values with explicit offsets:

```sql
SELECT EXTRACT(
    EPOCH FROM (
        TIMESTAMPTZ '2026-06-01 10:00:00+07'
        - TIMESTAMPTZ '2026-06-01 08:00:00+07'
    )
) / 3600 AS hours_elapsed;
-- 2 hours.
```

An instant may display differently after `SET TIME ZONE`, yet subtracting two **resolved instants** always reflects the true elapsed duration between them.

### 9.2. Daylight Saving Time Creates 23-Hour or 25-Hour Days

PostgreSQL example with `America/New_York`: March 8, 2026 is the spring-forward DST transition day in New York. Adding **one calendar day** to 12:00 the day before keeps local time at 12:00; yet only **23 real hours** elapse.

```sql
SET TIME ZONE 'America/New_York';

SELECT
    TIMESTAMPTZ '2026-03-07 12:00:00-05'
        + INTERVAL '1 day' AS next_calendar_day,
    TIMESTAMPTZ '2026-03-07 12:00:00-05'
        + INTERVAL '24 hours' AS exactly_24_hours_later;
```

Results in New York time:

| Expression | Result |
|---|---|
| `+ INTERVAL '1 day'` | `2026-03-08 12:00:00-04` |
| `+ INTERVAL '24 hours'` | `2026-03-08 13:00:00-04` |

Because the offset shifts from `-05` to `-04`, **tomorrow at the same local time** arrives 1 real hour earlier. If an SLA specifies "exact 24 hours", add **elapsed hours**. If an appointment is "tomorrow at the same local time in New York", add **local calendar days** with the proper time zone.

```sql
RESET TIME ZONE;
```

`RESET TIME ZONE` restores the session's default setting, which is not necessarily UTC.

### 9.3. DST Rules Do Not Apply Uniformly Everywhere

`Asia/Ho_Chi_Minh` uses UTC+07 across these example dates with no seasonal DST shift like New York. However, **never assume every region or every historical period has 24 hours in every local day**.

When a user schedules in a region, store the **IANA zone name** (such as `Asia/Ho_Chi_Minh` or `America/New_York`) when regional time rules apply. Storing only a numeric offset like `+07:00` or `-05:00` is insufficient for seasonal and historical changes.

### 9.4. Filtering a "Vietnam Calendar Day" Using a Half-Open Interval

Suppose `events` has `occurred_at TIMESTAMPTZ`. To retrieve events on **2026-06-01 in Vietnam's calendar**, use:

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-06-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-06-02 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

Both bounds are **local start-of-day** converted to instants. Using `[start, next_start)` captures every second and sub-second of the day without including the start of the next day.

Do not write:

```sql
-- Does not cover the full day when the column includes time:
-- WHERE occurred_at BETWEEN DATE '2026-06-01'
--                       AND DATE '2026-06-01';
```

For columns storing timestamps, comparing against equal `DATE` bounds fails to cover all hours of the day. With time zones, implicit `DATE` boundary interpretation can also depend on session settings. Explicit half-open intervals with target time zones prevent both bugs.

## 10. Current Date, Current Time, and Measurement Timing

In PostgreSQL:

```sql
SELECT
    CURRENT_DATE AS today_in_session,
    CURRENT_TIMESTAMP AS transaction_time,
    NOW() AS also_transaction_time,
    STATEMENT_TIMESTAMP() AS statement_started_at,
    CLOCK_TIMESTAMP() AS wall_clock_time;
```

These values do not share the same evaluation timing:

| PostgreSQL Expression | Meaning |
|---|---|
| `CURRENT_DATE` | Session's calendar date, dependent on current time zone |
| `CURRENT_TIMESTAMP`, `NOW()` | Start instant of the current transaction; stable throughout the transaction |
| `STATEMENT_TIMESTAMP()` | Start instant of the current statement |
| `CLOCK_TIMESTAMP()` | Wall-clock time at call; can advance within a single SQL statement |

### 10.1. Computing Data Age

For example, finding orders created **more than 24 hours ago**:

```sql
SELECT order_id, created_at
FROM orders
WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '24 hours';
```

Assume `created_at` is `TIMESTAMPTZ`. Using `CURRENT_TIMESTAMP` gives a consistent reference across the transaction, but "now" here is **transaction start**, not a live ticking clock. In a very long transaction, this reference may lag behind real time.

For workflows measuring real-time latency second by second, the application or PostgreSQL may need a fresher clock like `CLOCK_TIMESTAMP()`. That is a choice driven by measurement goals, not a blanket rule to "always replace NOW with CLOCK_TIMESTAMP".

### 10.2. Measuring SQL Execution Time vs. Business Duration

`CLOCK_TIMESTAMP()` lets you observe wall-clock progress between calls, but manually measuring query performance in SQL is less reliable than tracing tools and `EXPLAIN ANALYZE`. Moreover, system clocks can jump due to time adjustments. For application benchmarking, a **monotonic** clock is preferred for elapsed intervals; SQL `TIMESTAMPTZ` is meant for recording event instants and database temporal analytics.

## 11. Calculating SLAs, Processing Time, and Response Deadlines

Suppose a customer support system needs to know how long a ticket took to resolve and whether it breached SLA.

### 11.1. Sample Data

A `support_tickets` table has:

| ticket_id | opened_at | closed_at | Meaning |
|---:|---|---|---|
| 1 | 2026-06-01 09:00 | 2026-06-01 10:30 | Closed after 90 minutes |
| 2 | 2026-06-02 23:30 | 2026-06-03 01:00 | Closed after 90 minutes, overnight |
| 3 | 2026-06-03 08:15 | `NULL` | Still open |
| 4 | 2026-06-04 16:00 | 2026-06-05 16:00 | Closed after 24 hours |
| 5 | 2026-06-05 10:00 | 2026-06-05 10:00 | Closed immediately, 0 difference |

In this exercise, `opened_at` and `closed_at` are zone-less `TIMESTAMP` values understood in one local reference frame **with no DST transitions in the sample data**. Production systems should choose `TIMESTAMPTZ` when columns store **absolute event instants**.

### 11.2. Duration of Closed Tickets

```sql
SELECT
    ticket_id,
    opened_at,
    closed_at,
    closed_at - opened_at AS processing_interval,
    EXTRACT(EPOCH FROM closed_at - opened_at) / 60
        AS processing_minutes
FROM support_tickets
WHERE closed_at IS NOT NULL
ORDER BY ticket_id;
```

Minute results for closed tickets: `1 → 90`, `2 → 90`, `4 → 1440`, `5 → 0`.

Subtracting `closed_at - opened_at` returns an `INTERVAL`; `EXTRACT(EPOCH FROM ...) / 60` converts to **minutes**. Never use `EXTRACT(MINUTE FROM ...)` when total minutes are needed, because the minute component of `1 day` is 0 whereas total minutes is 1440.

### 11.3. Handling Open Tickets

When `closed_at IS NULL`, subtraction:

```sql
SELECT closed_at - opened_at
FROM support_tickets
WHERE ticket_id = 3;
```

returns `NULL`, because there is no closing timestamp. **Never automatically treat `NULL` as 0 duration.**

To calculate **open age so far**, express a separate metric:

```sql
-- Conceptual example when opened_at is TIMESTAMPTZ in production:
SELECT
    ticket_id,
    EXTRACT(EPOCH FROM CURRENT_TIMESTAMP - opened_at) / 60
        AS minutes_open_so_far
FROM support_tickets
WHERE closed_at IS NULL;
```

Open age grows as query time advances, whereas **completed resolution time** is only defined once a closing timestamp exists. Do not merge both metrics into one column without documenting their definitions.

### 11.4. "Within 2 Hours" SLA vs. "Before End of Day" SLA

For an SLA of exactly 2 hours from opening:

```sql
SELECT
    ticket_id,
    opened_at,
    opened_at + INTERVAL '2 hours' AS due_at
FROM support_tickets;
```

If an SLA requires closing before "end of next day in Vietnam time", that is a **calendar day rule**: determine the local date, the next date, and the end boundary in that time zone. You cannot derive an exact timestamp from "end of day" without deciding whether 00:00 of the following day is included. Usually it is defined as "before the start of the second following day" with an exclusive upper bound to avoid guessing the last fraction of a second.

If an SLA is based on **business hours** (e.g., 08:00–17:00 Monday to Friday, excluding holidays), `+ INTERVAL '8 hours'` is unsuitable. You need a business calendar, holiday table, and shift-clipping rules.

## 12. Distinguishing Calendar Days, Elapsed Hours, and Business Days

Three calculations all use the word "day" yet can return three different answers:

| Duration Type | Definition | Typical SQL Tools |
|---|---|---|
| **Calendar days** | Shift from one calendar date to another | `DATE + n`, `INTERVAL 'n days'` in calendar context |
| **Elapsed hours** | Real seconds between two instants | Subtract two `TIMESTAMPTZ`, convert via `EXTRACT(EPOCH)` |
| **Business days/hours** | Count only time the business considers working time | Calendar tables and joins/filters/aggregations by shift and holiday |

### 12.1. Weekend Example

Friday `2026-06-05` plus 3 **calendar days**:

```sql
SELECT DATE '2026-06-05' + 3 AS three_calendar_days_later;
-- 2026-06-08, Monday.
```

However, "3 **business days** after Friday" (assuming Saturday, Sunday, and no other holidays are non-working) is typically **Wednesday, 2026-06-10** when the start day is not counted. Adding 3 to a `DATE` lacks any knowledge of working calendars to compute this.

A practical design is a `business_calendar(calendar_date DATE, is_workday BOOLEAN, ...)` table, optionally adding region, shift, or department-specific holidays.

### 12.2. Separating Completion Date from Duration

"Order completed within 2 days" can mean:

- Duration less than or equal to **48 elapsed hours**.
- Completed **before 00:00 of the third day** in the business time zone.
- Completed within **two business days**.

Do not lump all three interpretations into `closed_at - opened_at <= INTERVAL '2 days'` without locking down the contract. That condition is right only when the temporal model and interval semantics match the chosen business rule.

## 13. Rounding, Truncating, and Boundary Counting

### 13.1. How Many Minutes Is 90 Seconds?

If **exact minutes** are required, the result is `1.5`:

```sql
SELECT EXTRACT(EPOCH FROM INTERVAL '90 seconds') / 60
       AS exact_minutes;
-- 1.5.
```

If a billing contract states **every started minute is billed as a full minute**, round up:

```sql
SELECT CEIL(
    EXTRACT(EPOCH FROM INTERVAL '90 seconds') / 60
) AS billed_minutes;
-- 2.
```

If you only want completed whole minutes, use `FLOOR(...)` when duration is non-negative:

```sql
SELECT FLOOR(
    EXTRACT(EPOCH FROM INTERVAL '90 seconds') / 60
) AS whole_minutes;
-- 1.
```

`CEIL`, `FLOOR`, and `ROUND` behave differently at boundaries and on negative values; use them strictly according to billing or measurement specs.

### 13.2. Calendar Date Crossings vs. Elapsed Days

Example:

```sql
SELECT
    DATE '2026-06-02' - DATE '2026-06-01' AS date_boundary_days,
    EXTRACT(EPOCH FROM (
        TIMESTAMP '2026-06-02 00:00:00'
        - TIMESTAMP '2026-06-01 23:59:59'
    )) AS seconds_elapsed;
```

The calendar date difference is **1 day**, while elapsed time between the two timestamps is **1 second**. Both numbers are right because they answer **two different questions**.

With zoned types, extracting `DATE` from `TIMESTAMPTZ` also requires specifying which time zone defines the calendar date.

## 14. Generating Date Series to Aggregate and Spot Missing Days

PostgreSQL provides `generate_series()` to generate date/time sequences. Example displaying every day from June 1 to June 7, 2026, including days with zero orders:

```sql
SELECT
    CAST(day_value AS DATE) AS report_date
FROM generate_series(
    TIMESTAMP '2026-06-01 00:00:00',
    TIMESTAMP '2026-06-07 00:00:00',
    INTERVAL '1 day'
) AS calendar_days(day_value)
ORDER BY report_date;
```

This query returns **7 days**, inclusive of both endpoints in `generate_series`. Notice the distinction: **`generate_series` includes its upper bound**, whereas temporal data filters should generally use an **exclusive** upper bound.

To aggregate order data per day, join each generated day using a half-open interval:

```sql
WITH days AS (
    SELECT day_value
    FROM generate_series(
        TIMESTAMP '2026-06-01 00:00:00',
        TIMESTAMP '2026-06-07 00:00:00',
        INTERVAL '1 day'
    ) AS generated(day_value)
)
SELECT
    CAST(d.day_value AS DATE) AS report_date,
    COUNT(o.order_id) AS order_count
FROM days AS d
LEFT JOIN orders AS o
    ON o.created_at >= d.day_value
   AND o.created_at < d.day_value + INTERVAL '1 day'
GROUP BY d.day_value
ORDER BY d.day_value;
```

This example assumes `orders.created_at` is a zone-less `TIMESTAMP`. With `TIMESTAMPTZ`, define the report's time zone and build each day's start instant in that zone. `LEFT JOIN` keeps days with no orders; `COUNT(o.order_id)` returns 0 when no matching rows exist, whereas `COUNT(*)` would count the null-padded row kept by `LEFT JOIN`.

## 15. Differences Between PostgreSQL, MySQL, SQL Server, and SQLite

Temporal arithmetic is one area of SQL with substantial syntax differences across DBMSs.

| Need | PostgreSQL | MySQL | SQL Server | SQLite |
|---|---|---|---|---|
| Add 7 days to a date | `DATE '2026-06-01' + 7` | `DATE_ADD('2026-06-01', INTERVAL 7 DAY)` | `DATEADD(day, 7, CAST('2026-06-01' AS date))` | `date('2026-06-01', '+7 days')` |
| Add 2 hours to timestamp | `ts + INTERVAL '2 hours'` | `DATE_ADD(ts, INTERVAL 2 HOUR)` | `DATEADD(hour, 2, ts)` | `datetime(ts, '+2 hours')` |
| Calendar day difference | `date_b - date_a` | `DATEDIFF(date_b, date_a)` | `DATEDIFF(day, date_a, date_b)` | `julianday(date_b) - julianday(date_a)` |
| Difference in specific units | `EXTRACT(EPOCH FROM end_ts - start_ts)` for seconds | `TIMESTAMPDIFF(SECOND, start_ts, end_ts)` | `DATEDIFF_BIG(second, start_ts, end_ts)` | `(julianday(end_ts) - julianday(start_ts)) * 86400` |
| Add by month | `date + INTERVAL '1 month'` | `DATE_ADD(date, INTERVAL 1 MONTH)` | `DATEADD(month, 1, date)` | `date(date_value, '+1 month')` (verify month-end rules) |

**Watch out for semantic differences, not just function names.**

### 15.1. MySQL: `DATE_ADD`, `DATE_SUB`, `DATEDIFF`, `TIMESTAMPDIFF`

```sql
-- MySQL:
SELECT DATE_ADD('2026-06-01 09:30:00', INTERVAL 2 HOUR)
       AS two_hours_later;

SELECT DATE_SUB('2026-06-01', INTERVAL 7 DAY)
       AS seven_days_earlier;

SELECT DATEDIFF('2026-06-10', '2026-06-01')
       AS calendar_days;
-- 9.

SELECT TIMESTAMPDIFF(
    MINUTE,
    '2026-06-01 09:00:00',
    '2026-06-01 10:30:00'
) AS minutes_between;
-- 90.
```

`DATEDIFF()` in MySQL returns the **difference in days between the date parts** of two values, ignoring time-of-day details. `TIMESTAMPDIFF(unit, start, end)` calculates the difference in the requested unit, generally returning an integer in that unit. When second or sub-second precision is needed, pick appropriate units and data types.

### 15.2. SQL Server: `DATEADD` and `DATEDIFF` Count Boundaries

```sql
-- SQL Server:
SELECT DATEADD(day, 7, CAST('2026-06-01' AS date))
       AS seven_days_later;

SELECT DATEDIFF(
    day,
    '2026-06-01T23:59:59',
    '2026-06-02T00:00:00'
) AS days_crossed;
-- 1.
```

In SQL Server, `DATEDIFF(day, start, end)` counts **how many date boundaries were crossed**, not full 24-hour periods. In the example above, only **1 second** elapsed, yet midnight was crossed once, so `DATEDIFF(day,...) = 1`.

If second-level difference is needed, use `DATEDIFF(second, ...)` or `DATEDIFF_BIG` for wide ranges; keep in mind it still **counts boundary crossings of the chosen unit**. For high-precision durations, choose types like `datetime2`/`datetimeoffset` and suitable units.

### 15.3. SQLite: Modifiers and `julianday`

SQLite lacks PostgreSQL's dedicated temporal type system; date/time values are typically stored as TEXT/REAL/INTEGER and manipulated via date/time functions.

```sql
-- SQLite:
SELECT date('2026-06-01', '+7 days') AS seven_days_later;

SELECT datetime('2026-06-01 09:30:00', '+2 hours')
       AS two_hours_later;

SELECT julianday('2026-06-10') - julianday('2026-06-01')
       AS days_between;
-- 9.0.
```

Subtracting `julianday` uses floating-point numbers, which can introduce tiny rounding errors at second resolution. When using Unix epochs for seconds, verify precision and SQLite version; never assume SQLite date/time strings and functions behave identically to PostgreSQL `TIMESTAMPTZ`.

In particular, **month-end shifting rules can differ** between SQLite and PostgreSQL. When porting between systems, test Feb 29, the 30th/31st, and month-end billing dates.

## 16. Performance: Filter Temporal Columns Directly with Appropriate Bounds

### 16.1. Do Not Cast Every Row to `DATE` When Filtering a Day Range

Suppose `orders` has a `TIMESTAMP` column `created_at` with a B-tree index on it:

```sql
-- May prevent direct use of a standard index on created_at:
SELECT order_id
FROM orders
WHERE CAST(created_at AS DATE) = DATE '2026-06-01';
```

Express the same day range on zone-less `TIMESTAMP` as:

```sql
SELECT order_id
FROM orders
WHERE created_at >= TIMESTAMP '2026-06-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-06-02 00:00:00';
```

The second approach leaves the column raw and supplies two clear bounds. With a regular index on `created_at`, the optimizer has a much better chance of choosing an index range scan. Do not assume every cast on a column is slow, though; some engines support expression indexes or specialized optimizations.

### 16.2. Express "Older Than 24 Hours" Against a Reference Timestamp

Instead of computing the age of every row before comparing:

```sql
-- Expresses the right meaning, but puts computation on the column:
SELECT order_id
FROM orders
WHERE CURRENT_TIMESTAMP - created_at > INTERVAL '24 hours';
```

if `created_at` is `TIMESTAMPTZ`, write:

```sql
SELECT order_id
FROM orders
WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '24 hours';
```

The right-hand side evaluates to a constant reference timestamp for comparison; the column stays unwrapped so indexes can be leveraged. This condition means "older than 24 real hours". If the requirement is "before yesterday in the local calendar", compute the start-of-day instant in the business zone rather than mechanically substituting 24 hours.

### 16.3. Arithmetic and Indexes Do Not Replace Business Definitions

`EXPLAIN` or `EXPLAIN ANALYZE` reveals query plans and costs, but you should only optimize after clearly defining **month/day/elapsed hours/business days**. A fast query that checks the wrong boundary or wrong time zone still fails the requirement.

## 17. Common Pitfalls and How to Fix Them

| Symptom | Common Cause | Fix |
|---|---|---|
| "Add 1 month" does not equal "add 30 days" | Months vary in length | Use calendar month arithmetic when business rules say "month" |
| Jan 31 plus 1 month becomes Feb 28 | Target month has no day 31 | Define month-end clamping or anchor-day rules |
| Adding 1 day differs from adding 24 hours in some regions | Daylight saving time shifts | Distinguish local calendar days from elapsed hours |
| Subtracting two `TIME` columns across midnight yields huge negative value | Missing date information | Store full date and time for start and end |
| `EXTRACT(MINUTE FROM duration)` gives 30 for 2h30 | Extracts the minute component, not total minutes | `EXTRACT(EPOCH FROM duration) / 60` |
| Date difference is 1 while duration is 1 second | Counting calendar boundary crossings instead of elapsed seconds | Pick the right unit and definition |
| `closed_at - opened_at` is `NULL` | Missing closing timestamp | Separate open tickets from closed tickets |
| Negative durations "fixed" with `ABS()` | Input timestamps may be reversed | Validate timestamp order before computing |
| Filtering a whole month using `BETWEEN` up to 23:59:59 | Drops sub-second values after :59 | Use half-open intervals up to start of next month |
| `NOW()` does not advance inside a long transaction | PostgreSQL pins `NOW()` to transaction start | Decide whether `STATEMENT_TIMESTAMP()` or `CLOCK_TIMESTAMP()` is needed |
| Using `DATE + 3` to add three business days | Ignores holidays and work schedules | Use a business calendar table with explicit rules |
| Ported SQL fails or miscounts on `DATEDIFF` | Parameter order and boundary-counting rules differ | Check target DBMS docs and boundary examples |
| Daily reports vary across connections | Session time zone differs | Fix the business time zone and convert both boundaries explicitly |

## 18. Practice in PostgreSQL with a Temporary Table

You can run the entire initialization and query script below in a PostgreSQL test database. `temporal_lab_tickets` is a **temporary table**, automatically dropped when the session ends.

```sql
CREATE TEMP TABLE temporal_lab_tickets (
    ticket_id INTEGER PRIMARY KEY,
    opened_at TIMESTAMP NOT NULL,
    closed_at TIMESTAMP NULL,
    ticket_status VARCHAR(20) NOT NULL
);

INSERT INTO temporal_lab_tickets
    (ticket_id, opened_at, closed_at, ticket_status)
VALUES
    (1, TIMESTAMP '2026-06-01 09:00:00',
        TIMESTAMP '2026-06-01 10:30:00', 'CLOSED'),
    (2, TIMESTAMP '2026-06-02 23:30:00',
        TIMESTAMP '2026-06-03 01:00:00', 'CLOSED'),
    (3, TIMESTAMP '2026-06-03 08:15:00',
        NULL, 'OPEN'),
    (4, TIMESTAMP '2026-06-04 16:00:00',
        TIMESTAMP '2026-06-05 16:00:00', 'CLOSED'),
    (5, TIMESTAMP '2026-06-05 10:00:00',
        TIMESTAMP '2026-06-05 10:00:00', 'CLOSED');

-- Inspect intervals between timestamps.
SELECT
    ticket_id,
    opened_at,
    closed_at,
    closed_at - opened_at AS duration_interval
FROM temporal_lab_tickets
ORDER BY ticket_id;

-- Convert intervals to total minutes for closed tickets.
SELECT
    ticket_id,
    EXTRACT(EPOCH FROM closed_at - opened_at) / 60
        AS processing_minutes
FROM temporal_lab_tickets
WHERE closed_at IS NOT NULL
ORDER BY ticket_id;

-- Select only tickets taking more than 2 real hours.
SELECT ticket_id, opened_at, closed_at
FROM temporal_lab_tickets
WHERE closed_at IS NOT NULL
  AND closed_at - opened_at > INTERVAL '2 hours'
ORDER BY ticket_id;

-- Compute 2-hour SLA due timestamp from opening.
SELECT
    ticket_id,
    opened_at,
    opened_at + INTERVAL '2 hours' AS due_at
FROM temporal_lab_tickets
ORDER BY ticket_id;
```

In the sample data, ticket **4** took 24 hours and is the only closed ticket exceeding 2 hours. Ticket **3** has no `closed_at`, so it must not be treated as closed on time or overdue; measuring SLA for open tickets requires evaluating open age against a defined reference timestamp.

### 18.1. Aggregating Durations

```sql
SELECT
    COUNT(*) AS closed_ticket_count,
    SUM(EXTRACT(EPOCH FROM closed_at - opened_at)) / 60
        AS total_minutes,
    AVG(EXTRACT(EPOCH FROM closed_at - opened_at)) / 60
        AS avg_minutes
FROM temporal_lab_tickets
WHERE closed_at IS NOT NULL;
```

There are **4 closed tickets**. Total duration is `90 + 90 + 1440 + 0 = 1620 minutes`; the average is **405 minutes/ticket**. Each expression's unit is explicitly stated to avoid confusing "minute component" with "total minutes".

### 18.2. Counting Opened Tickets by Calendar Date

With this lesson's `opened_at TIMESTAMP` column:

```sql
SELECT
    CAST(opened_at AS DATE) AS opened_date,
    COUNT(*) AS number_of_tickets
FROM temporal_lab_tickets
GROUP BY CAST(opened_at AS DATE)
ORDER BY opened_date;
```

Each day from June 1 to June 5 has one ticket. This demonstrates **grouping by date**; when filtering a single day on a large table with an index on `opened_at`, prefer comparing against `>=` and `<` bounds rather than casting every row in `WHERE`.

## 19. Self-Practice Exercises

Predict data types, units, and results before running the queries. Exercises use PostgreSQL and the temporary table from Section 18.

### Exercise 1 — Calendar Dates

Compute:

```sql
SELECT
    DATE '2026-06-01' + 10 AS after_ten_days,
    DATE '2026-06-15' - DATE '2026-06-01' AS day_difference;
```

What date and how many days result? Why does the day difference not require `INTERVAL`?

### Exercise 2 — Adding 90 Minutes

An appointment starts at `2026-06-01 23:15:00` and lasts 90 minutes. Write a SQL statement computing the end timestamp. On which date does the appointment end?

### Exercise 3 — Computing Total Minutes Instead of Minute Component

Given `INTERVAL '1 day 2 hours 30 minutes'`, compare `EXTRACT(MINUTE FROM ...)` with `EXTRACT(EPOCH FROM ...)/60`. Why do the two numbers differ?

### Exercise 4 — Month-End Dates

In PostgreSQL, what date does `DATE '2026-01-31' + INTERVAL '1 month'` return? If the requirement is **the end of the next month** starting from any date in January, write an expression using `DATE_TRUNC`.

### Exercise 5 — Leap Years

Compute:

```sql
SELECT
    DATE '2024-02-28' + 1 AS leap_result,
    DATE '2025-02-28' + 1 AS normal_result;
```

Explain the difference.

### Exercise 6 — Tickets Breaching SLA

Using `temporal_lab_tickets`, write a query listing `ticket_id` and elapsed minutes for closed tickets taking **more than 120 minutes**. Predict the output.

### Exercise 7 — Filtering a Month with a Half-Open Interval

Suppose `created_at TIMESTAMP` stores sub-second precision. Write a condition selecting all of June 2026 without using `23:59:59`.

### Exercise 8 — DST and Different Addition Behaviors

Given `TIMESTAMPTZ '2026-03-07 12:00:00-05'` in New York, contrast `+ INTERVAL '1 day'` with `+ INTERVAL '24 hours'` when the session uses `America/New_York`. Which fits an appointment "tomorrow at 12:00 local time", and which fits a 24-hour SLA?

### Exercise 9 — Distinguishing Two Month Definitions

Between `DATE '2026-01-31'` and `DATE '2026-02-01'`, how many **month boundaries** are crossed? How many **actual days** lie between them? Why can one number not substitute for the other?

### Exercise 10 — Paginating Reports by Date and Time Zone

Table `events(event_id, occurred_at TIMESTAMPTZ)` requires a report of events on June 1, 2026 in Vietnam. Write a SQL filter using two bounds in `Asia/Ho_Chi_Minh`. Explain why `CAST(occurred_at AS DATE) = DATE '2026-06-01'` can change results when the session time zone changes.

<details>
<summary>Suggested solutions</summary>

**Exercise 1:** `2026-06-11` and `14` days. In PostgreSQL, `DATE + INTEGER` keeps type `DATE`; `DATE - DATE` returns an integer day count of type `INTEGER`.

**Exercise 2:**

```sql
SELECT TIMESTAMP '2026-06-01 23:15:00'
       + INTERVAL '90 minutes' AS appointment_end;
-- 2026-06-02 00:45:00.
```

**Exercise 3:** `EXTRACT(MINUTE ...)` returns only **30**, whereas total duration in minutes is `(24 + 2) * 60 + 30 = 1590` minutes:

```sql
SELECT
    EXTRACT(MINUTE FROM INTERVAL '1 day 2 hours 30 minutes')
        AS minute_component,
    EXTRACT(EPOCH FROM INTERVAL '1 day 2 hours 30 minutes') / 60
        AS total_minutes;
```

Because the sample interval contains no months and is unattached to DST, converting days to 24 hours serves for illustration.

**Exercise 4:** `2026-02-28` (as a `TIMESTAMP` when adding `INTERVAL` to `DATE`). To get **the end of the next month** from a January date:

```sql
SELECT CAST(
    DATE_TRUNC('month', DATE '2026-01-15')
    + INTERVAL '2 months'
    - INTERVAL '1 day'
    AS DATE
) AS next_month_end;
```

**Exercise 5:** 2024 has Feb 29; 2025 does not, producing `2024-02-29` and `2025-03-01` respectively.

**Exercise 6:**

```sql
SELECT
    ticket_id,
    EXTRACT(EPOCH FROM closed_at - opened_at) / 60
        AS duration_minutes
FROM temporal_lab_tickets
WHERE closed_at IS NOT NULL
  AND closed_at - opened_at > INTERVAL '120 minutes'
ORDER BY ticket_id;
-- Ticket 4, 1440 minutes.
```

**Exercise 7:**

```sql
WHERE created_at >= TIMESTAMP '2026-06-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-07-01 00:00:00'
```

**Exercise 8:** `+ 1 day` yields `2026-03-08 12:00:00-04`, whereas `+ 24 hours` yields `2026-03-08 13:00:00-04`. One calendar day suits a local-time appointment; 24 hours suits a strict 24-hour SLA.

**Exercise 9:** **1 month boundary** crossed, yet only **1 day** separates the dates. If the question is "has a full month elapsed?", the answer differs; choose the business definition.

**Exercise 10:**

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-06-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-06-02 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

Casting `TIMESTAMPTZ` to `DATE` without specifying a zone relies on the session time zone to determine the calendar date; explicit local bounds converted to instants are unambiguous.

</details>

## 20. Self-Check Workflow for Temporal Expressions

Before placing date/time arithmetic into an application or report, state the query in plain words:

1. **Source:** is the column `DATE`, `TIMESTAMP`, `TIMESTAMPTZ`, or a string to parse?
2. **Goal:** do you need a due date, due instant, `INTERVAL`, total seconds, calendar days, or calendar months?
3. **Arithmetic rule:** does "1 day" mean tomorrow at the same local time or 24 real hours? How does "1 month" handle month-end?
4. **Time zone:** does local-day calculation use the right IANA zone and convert boundaries properly?
5. **Missing/invalid data:** how are `NULL`, end-before-start, overnight times, and malformed inputs handled?
6. **Result unit:** is `EXTRACT(HOUR/MINUTE)` a **component**, or do you need total hours/minutes via `EPOCH`?
7. **Performance:** can the raw column be compared directly against properly typed boundary timestamps instead of running functions per row?

Remember these three PostgreSQL patterns in particular:

```sql
-- Add calendar days, returning DATE.
SELECT DATE '2026-06-01' + 7;

-- Compute real elapsed duration between two instants, in seconds.
SELECT EXTRACT(EPOCH FROM (
    TIMESTAMPTZ '2026-06-01 11:00:00+07'
    - TIMESTAMPTZ '2026-06-01 09:00:00+07'
));

-- Filter one day with an inclusive start and exclusive next-day start.
SELECT event_id
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-06-01' AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-06-02' AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

**Temporal arithmetic in SQL always has two parts: the operation and the meaning of the operation.** Once you specify the data types, units, time zones, and calendar-interval rules, you can compute durations, deadlines, and periodic reports in a way that is both explainable and verifiable.
