# Extracting Date and Time Components with EXTRACT or Equivalent Functions

In **Database SQL**, temporal data often packs multiple pieces of information into a single value: year, month, day, hour, minute, second, and sometimes time zone. When you need to report monthly revenue, filter morning events, aggregate orders by year, or determine the day of the week, you need to **extract a component of a date/time value**.

SQL provides the familiar syntax `EXTRACT(field FROM expression)`. However, not all DBMSs support the exact same field names, date/time types, or syntax. PostgreSQL and MySQL/MariaDB support `EXTRACT`; SQL Server commonly uses `DATEPART`; SQLite commonly uses `strftime`; Oracle supports `EXTRACT` but strictly separates which fields can be extracted from `DATE` vs. `TIMESTAMP`.

This lesson explains the meaning of temporal components, how to use `EXTRACT` and equivalent functions, easily overlooked issues such as **ISO weeks**, **time zones**, **NULL values**, and **second precision**, as well as how to filter date ranges to leverage indexes.

## 1. Date/Time Values and Extracted Components

A value such as:

```text
2026-04-05 14:27:36.250
YYYY-MM-DD HH:mm:ss.fff
```

has these components:

| Component | Example Value | Meaning |
| --- | ---: | --- |
| `YEAR` | 2026 | Year |
| `MONTH` | 4 | Month, typically 1 to 12 |
| `DAY` | 5 | Day of month, typically 1 to 28/29/30/31 |
| `HOUR` | 14 | Hour of day in the represented time, typically 0–23 |
| `MINUTE` | 27 | Minute within the hour, typically 0–59 |
| `SECOND` | 36.250 | Seconds within the minute, may include fractional part |

Distinguish **component extraction** from **text formatting**:

- Extracting the month from `2026-04-05` yields the number `4`, suitable for grouping or comparison.
- Formatting the month as `'04'` yields a zero-padded text string, suitable for display.
- Extracting the day with `DAY` yields the number `5`, **not** the full date `2026-04-05`.
- Extracting the hour yields the number `14`, **not** a complete `TIME` value.

All hour examples must be understood in the context of the **data type and time zone** in use. The exact same absolute instant can have different hours and dates when represented in UTC vs. Vietnam time.

## 2. DATE, TIME, TIMESTAMP, and TIMESTAMP WITH TIME ZONE

Before calling `EXTRACT`, know the type of the input expression.

| Conceptual Type | What It Stores/Represents | Meaningful Components |
| --- | --- | --- |
| `DATE` | A calendar date | Year, month, day |
| `TIME` | A time of day | Hour, minute, second |
| `TIMESTAMP` or `DATETIME` without time zone | Local/nominal date and time without explicit time zone | Year, month, day, hour, minute, second |
| `TIMESTAMP WITH TIME ZONE` or offset/instant types | Instant with time zone or offset semantics; storage varies by DBMS | Components of the **instant's representation in a given time zone** |
| `INTERVAL` or duration | Length/span between instants | Days, hours, minutes, seconds; sometimes years/months depending on interval type |

Type names and details differ across DBMSs. For example, in **PostgreSQL**, `TIMESTAMP` without time zone is a "naive" date-time; `TIMESTAMPTZ` represents an instant displayed in the session time zone. In **MySQL**, `TIMESTAMP` and `DATETIME` differ in time zone conversion; in **SQL Server**, `DATETIMEOFFSET` stores offset info; in **SQLite**, temporal values are commonly stored as TEXT, REAL, or INTEGER under format conventions.

Never assume that **every column named `created_at` is stored in UTC**. Check the column type, connection configuration, and application policy.

### A DATE Value Contains No Time

In PostgreSQL:

```sql
SELECT EXTRACT(YEAR FROM DATE '2026-04-05') AS year_value,
       EXTRACT(MONTH FROM DATE '2026-04-05') AS month_value,
       EXTRACT(DAY FROM DATE '2026-04-05') AS day_value;
```

The results are `2026`, `4`, `5`. To extract **time-of-day** components, pass an appropriate `TIME` or `TIMESTAMP` expression:

```sql
SELECT EXTRACT(HOUR FROM TIME '14:27:36.250') AS hour_value,
       EXTRACT(MINUTE FROM TIME '14:27:36.250') AS minute_value,
       EXTRACT(SECOND FROM TIME '14:27:36.250') AS second_value;
```

In PostgreSQL, `SECOND` in this example may return `36.250000` or an equivalent decimal depending on client formatting. **Fractional seconds can be preserved**; do not blindly cast `SECOND` to an integer if milliseconds or microseconds matter.

## 3. EXTRACT Syntax in SQL

General form:

```sql
EXTRACT(field FROM datetime_expression)
```

Where:

- `field` is a **date/time component name** recognized by the DBMS, such as `YEAR`, `MONTH`, `DAY`, `HOUR`, `MINUTE`, `SECOND`.
- `datetime_expression` is a valid date/time or interval expression.
- The result is usually a **numeric value**, though exact type and decimal digits depend on DBMS, extracted field, and input type.

These standalone **PostgreSQL** examples can run directly:

```sql
SELECT
    EXTRACT(YEAR   FROM TIMESTAMP '2026-04-05 14:27:36.250') AS year_value,
    EXTRACT(MONTH  FROM TIMESTAMP '2026-04-05 14:27:36.250') AS month_value,
    EXTRACT(DAY    FROM TIMESTAMP '2026-04-05 14:27:36.250') AS day_value,
    EXTRACT(HOUR   FROM TIMESTAMP '2026-04-05 14:27:36.250') AS hour_value,
    EXTRACT(MINUTE FROM TIMESTAMP '2026-04-05 14:27:36.250') AS minute_value,
    EXTRACT(SECOND FROM TIMESTAMP '2026-04-05 14:27:36.250') AS second_value;
```

The results are year `2026`, month `4`, day `5`, hour `14`, minute `27`, and second `36.250`, in order.

In `SELECT`, assign clear aliases:

```sql
SELECT
    order_id,
    created_at,
    EXTRACT(YEAR FROM created_at) AS order_year,
    EXTRACT(MONTH FROM created_at) AS order_month
FROM orders;
```

`order_year` is only an **output column alias**; it does not add a new column to the table or alter `created_at`.

### EXTRACT Returns a Component, Not the Start of the Day/Month

Consider:

```sql
SELECT
    EXTRACT(MONTH FROM TIMESTAMP '2026-04-05 14:27:36') AS month_number,
    DATE_TRUNC('month', TIMESTAMP '2026-04-05 14:27:36') AS month_start;
```

In PostgreSQL:

- `EXTRACT(MONTH ...)` returns the number `4`.
- `DATE_TRUNC('month', ...)` returns a **date/time value at the start of the month**, here `2026-04-01 00:00:00`.

These are two different operations. `EXTRACT` extracts a single numeric field; `DATE_TRUNC` produces a **representative bucket timestamp** at a chosen granularity.

## 4. Less Obvious Components: Quarters, Weeks, and Days of Week

Some systems support extracting additional fields:

| Component | Typical Meaning | Notes |
| --- | --- | --- |
| `QUARTER` | Quarter 1–4 | Not every DBMS supports this directly inside `EXTRACT` |
| `WEEK` | Week number of the year | Must confirm week-start and first-week conventions |
| `DOW` | Day of week | Numbering conventions vary across DBMSs |
| `ISODOW` | ISO day of week | ISO specifies Monday = 1, Sunday = 7 |
| `ISOYEAR` | ISO week-numbering year | Can differ from calendar `YEAR` around year boundaries |
| `DOY` | Day of year | 1–365 or 1–366 |
| `EPOCH` | Seconds since epoch or total seconds in an interval | Meaning depends on expression type |

In **PostgreSQL**:

```sql
SELECT
    EXTRACT(QUARTER FROM DATE '2026-04-05') AS quarter_value,
    EXTRACT(DOY FROM DATE '2026-04-05') AS day_of_year,
    EXTRACT(DOW FROM DATE '2026-04-05') AS day_of_week,
    EXTRACT(ISODOW FROM DATE '2026-04-05') AS iso_day_of_week,
    EXTRACT(WEEK FROM DATE '2026-04-05') AS iso_week_number,
    EXTRACT(ISOYEAR FROM DATE '2026-04-05') AS iso_week_year;
```

**PostgreSQL `DOW`** returns Sunday = 0, Monday = 1, ..., Saturday = 6. Meanwhile **`ISODOW`** returns Monday = 1, ..., Sunday = 7. Never mix the two conventions when building calendars or weekly reports.

### An ISO Week Can Belong to a Different Year Than the Calendar Year

**2021-01-01** was a Friday, belonging to **ISO week 53 of ISO year 2020**:

```sql
-- PostgreSQL:
SELECT
    EXTRACT(YEAR FROM DATE '2021-01-01') AS calendar_year,
    EXTRACT(ISOYEAR FROM DATE '2021-01-01') AS iso_year,
    EXTRACT(WEEK FROM DATE '2021-01-01') AS iso_week;
```

Results:

| `calendar_year` | `iso_year` | `iso_week` |
| ---: | ---: | ---: |
| 2021 | 2020 | 53 |

If you build a weekly report combining `EXTRACT(YEAR ...)` with `EXTRACT(WEEK ...)` in PostgreSQL, weeks near year boundaries get **assigned to the wrong year**. When using ISO weeks, group by **`ISOYEAR` + `WEEK`**.

**Do not apply this convention directly to all DBMSs.** MySQL has multiple week-numbering modes, SQL Server has distinct rules for `WEEK` vs. `ISO_WEEK`, and SQLite and Oracle have their own formatting/parameter mechanisms. Before comparing weekly reports across systems, document **which day starts the week** and **how the week's year is determined**.

## 5. DATEPART and Equivalent Functions Across DBMSs

The same requirement—"get the month of an order date"—is written differently across dialects.

| DBMS | Get Year | Get Month | Get Day | Get Hour |
| --- | --- | --- | --- | --- |
| **PostgreSQL** | `EXTRACT(YEAR FROM ts)` | `EXTRACT(MONTH FROM ts)` | `EXTRACT(DAY FROM ts)` | `EXTRACT(HOUR FROM ts)` |
| **MySQL / MariaDB** | `YEAR(ts)` or `EXTRACT(YEAR FROM ts)` | `MONTH(ts)` | `DAYOFMONTH(ts)` | `HOUR(ts)` |
| **SQL Server** | `YEAR(ts)` or `DATEPART(year, ts)` | `MONTH(ts)` | `DAY(ts)` | `DATEPART(hour, ts)` |
| **SQLite** | `CAST(strftime('%Y', ts) AS INTEGER)` | `CAST(strftime('%m', ts) AS INTEGER)` | `CAST(strftime('%d', ts) AS INTEGER)` | `CAST(strftime('%H', ts) AS INTEGER)` |
| **Oracle Database** | `EXTRACT(YEAR FROM dt)` | `EXTRACT(MONTH FROM dt)` | `EXTRACT(DAY FROM dt)` | `EXTRACT(HOUR FROM CAST(dt AS TIMESTAMP))` |

In the table above, `ts` is a valid date/time expression in that system; `dt` is a `DATE` or compatible expression. Function names alone do not guarantee every example works identically across all versions or column types.

### PostgreSQL

PostgreSQL supports standard `EXTRACT` as well as `date_part`:

```sql
SELECT
    EXTRACT(YEAR FROM TIMESTAMP '2026-04-05 14:27:36') AS year_value,
    DATE_PART('month', TIMESTAMP '2026-04-05 14:27:36') AS month_value;
```

Note: return types of `EXTRACT` and `date_part` can differ (in modern PostgreSQL, `EXTRACT` typically returns `numeric` while `date_part` returns `double precision`). When extracting for labels or application mapping, `CAST` to an appropriate numeric type if needed; avoid dropping fractional seconds unintentionally.

### MySQL and MariaDB

Both systems support `YEAR()`, `MONTH()`, `DAYOFMONTH()`, `HOUR()`, `MINUTE()`, `SECOND()`, and `EXTRACT` for many components:

```sql
-- MySQL / MariaDB:
SELECT
    YEAR('2026-04-05 14:27:36') AS year_value,
    MONTH('2026-04-05 14:27:36') AS month_value,
    DAYOFMONTH('2026-04-05 14:27:36') AS day_value,
    HOUR('2026-04-05 14:27:36') AS hour_value,
    MINUTE('2026-04-05 14:27:36') AS minute_value,
    SECOND('2026-04-05 14:27:36') AS second_value;

SELECT EXTRACT(YEAR FROM '2026-04-05 14:27:36') AS extracted_year;
```

In real applications, use temporal columns or properly typed bind parameters rather than relying on implicit string parsing. To get **microseconds**, MySQL/MariaDB provides `MICROSECOND()`. Do not assume `SECOND()` includes fractional digits like PostgreSQL's `EXTRACT(SECOND FROM ...)`.

**Day of week:** MySQL `DAYOFWEEK()` uses Sunday = 1 through Saturday = 7; `WEEKDAY()` uses Monday = 0 through Sunday = 6. Those are two different numbering schemes within the same DBMS. `WEEK()` is also affected by week mode; for ISO week reports, pick the matching calculation along with the matching week-year.

### SQL Server

T-SQL uses `DATEPART(part, expression)` to return an integer for the temporal component:

```sql
-- SQL Server:
SELECT
    DATEPART(year, CAST('2026-04-05T14:27:36' AS datetime2)) AS year_value,
    DATEPART(month, CAST('2026-04-05T14:27:36' AS datetime2)) AS month_value,
    DATEPART(day, CAST('2026-04-05T14:27:36' AS datetime2)) AS day_value,
    DATEPART(hour, CAST('2026-04-05T14:27:36' AS datetime2)) AS hour_value,
    DATEPART(minute, CAST('2026-04-05T14:27:36' AS datetime2)) AS minute_value,
    DATEPART(second, CAST('2026-04-05T14:27:36' AS datetime2)) AS second_value;
```

T-SQL also provides convenient shorthand functions:

```sql
-- SQL Server:
SELECT
    YEAR(CAST('2026-04-05' AS date)) AS year_value,
    MONTH(CAST('2026-04-05' AS date)) AS month_value,
    DAY(CAST('2026-04-05' AS date)) AS day_value;
```

For `DATEPART(weekday, ...)`, the returned number depends on `SET DATEFIRST`. To inspect the SQL Server session setting:

```sql
SELECT @@DATEFIRST AS first_day_of_week;
```

SQL Server has `DATEPART(iso_week, ...)` for ISO weeks. When an **ISO year** is needed, do not assume a built-in `iso_year` part equivalent to PostgreSQL exists; design the calculation or calendar table per ISO rules and test year-boundary dates.

### SQLite

SQLite has no dedicated mandatory date/time storage type like server DBMSs. Date/time functions operate on valid **time-values**, such as ISO-8601 strings, Julian days, or Unix timestamps with appropriate modifiers.

`strftime(format, time-value, ...)` returns **text (TEXT)**:

```sql
-- SQLite:
SELECT
    strftime('%Y', '2026-04-05 14:27:36') AS year_text,
    strftime('%m', '2026-04-05 14:27:36') AS month_text,
    strftime('%d', '2026-04-05 14:27:36') AS day_text,
    strftime('%H', '2026-04-05 14:27:36') AS hour_text,
    strftime('%M', '2026-04-05 14:27:36') AS minute_text,
    strftime('%S', '2026-04-05 14:27:36') AS second_text;
```

The text outputs are `'2026'`, `'04'`, `'05'`, `'14'`, `'27'`, and `'36'`. If numeric types are needed for comparison or arithmetic, cast explicitly:

```sql
SELECT
    CAST(strftime('%Y', '2026-04-05 14:27:36') AS INTEGER) AS year_number,
    CAST(strftime('%m', '2026-04-05 14:27:36') AS INTEGER) AS month_number;
```

`strftime('%w', value)` in SQLite returns day of week with Sunday = 0 through Saturday = 6. For data stored as **integer Unix timestamps**, use a modifier like `'unixepoch'` matching your storage convention:

```sql
-- SQLite: only use 'unixepoch' if the column stores valid Unix seconds.
SELECT strftime('%Y', 1712327256, 'unixepoch') AS year_from_epoch;
```

Never pass a **millisecond** Unix timestamp to a function expecting **seconds**. If a SQLite value cannot be parsed as a valid date, date/time functions may return `NULL`.

### Oracle Database

Oracle supports `EXTRACT` for fields such as `YEAR`, `MONTH`, `DAY` from `DATE`:

```sql
-- Oracle Database:
SELECT
    EXTRACT(YEAR FROM DATE '2026-04-05') AS year_value,
    EXTRACT(MONTH FROM DATE '2026-04-05') AS month_value,
    EXTRACT(DAY FROM DATE '2026-04-05') AS day_value
FROM DUAL;
```

**Common trap:** even though Oracle's `DATE` stores hour/minute/second components, `EXTRACT` treats `DATE` like an **ANSI DATE** regarding allowed fields; `EXTRACT(HOUR FROM date_column)` is not the right way to extract the hour from an Oracle `DATE` column. Cast to `TIMESTAMP` first:

```sql
-- Oracle Database:
SELECT
    EXTRACT(HOUR FROM CAST(SYSDATE AS TIMESTAMP)) AS hour_value,
    EXTRACT(MINUTE FROM CAST(SYSDATE AS TIMESTAMP)) AS minute_value
FROM DUAL;
```

Or use `TO_CHAR` to format time fields:

```sql
-- Oracle: TO_CHAR returns text; wrap with TO_NUMBER if numeric output is needed.
SELECT
    TO_CHAR(SYSDATE, 'HH24') AS hour_text,
    TO_CHAR(SYSDATE, 'MI') AS minute_text,
    TO_CHAR(SYSDATE, 'SS') AS second_text
FROM DUAL;
```

`SYSDATE` is the current time per Oracle server semantics, so its output **is not fixed**. For reproducible examples, use a `TIMESTAMP '2026-04-05 14:27:36'` literal or fixed value.

### Same Meaning, Different Return Types

SQLite's `strftime('%m', ...)` returns `TEXT` like `'04'`; MySQL's `MONTH()` and SQL Server's `DATEPART(month, ...)` return integer `4`. When passing results to an application:

- Do not expect `'04'` to behave as a number in arithmetic.
- Do not expect `4` to display as `'04'` without formatting.
- Do not use SQL Server's `DATEPART(second, ...)` to represent total elapsed seconds from a start point: it returns **seconds within the minute**, not elapsed duration.

## 6. Extracting Year/Month for Filtering and Grouping

Suppose table `orders` has a `TIMESTAMP` column `created_at` and `total_amount`. To retrieve **orders from April 2026**, you can express the intent directly with both components:

```sql
-- PostgreSQL:
SELECT order_id, created_at, total_amount
FROM orders
WHERE EXTRACT(YEAR FROM created_at) = 2026
  AND EXTRACT(MONTH FROM created_at) = 4;
```

`MONTH = 4` **alone** matches April across **every year**, not just 2026. When building monthly filters, always verify whether a year filter is also required.

### Grouping by Year and Month

```sql
-- PostgreSQL:
SELECT
    EXTRACT(YEAR FROM created_at)::int AS order_year,
    EXTRACT(MONTH FROM created_at)::int AS order_month,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_revenue
FROM orders
GROUP BY
    EXTRACT(YEAR FROM created_at),
    EXTRACT(MONTH FROM created_at)
ORDER BY order_year, order_month;
```

`::int` is PostgreSQL casting syntax; for portable SQL, use `CAST(EXTRACT(YEAR FROM created_at) AS INTEGER)`.

**Why group by both year and month?** `GROUP BY EXTRACT(MONTH FROM created_at)` merges **April 2025** and **April 2026** into a single month-4 group. That only makes sense when comparing all Aprils across years, not when reporting monthly revenue year over year.

### Grouping by Start of Month Instead of Year/Month Pairs

In PostgreSQL, you can use:

```sql
SELECT
    DATE_TRUNC('month', created_at) AS month_start,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_revenue
FROM orders
GROUP BY DATE_TRUNC('month', created_at)
ORDER BY month_start;
```

`DATE_TRUNC('month', ...)` returns the start-of-month timestamp, e.g., `2026-04-01 00:00:00`, so **no manual year+month pairing is needed**. However, this differs from `EXTRACT` because it returns a timestamp rather than a numeric component.

If reports must output data in the user's time zone, decide **which time zone defines the day/month buckets** before picking either approach: a transaction near midnight UTC can fall in a different day/month in Vietnam.

## 7. Why Time-Range Filtering Usually Outperforms EXTRACT Filtering

Writing `EXTRACT(YEAR FROM created_at) = 2026` in `WHERE` is readable, but wrapping a column in a function can prevent a **standard B-tree index on `created_at`** from being used directly for range scans, depending on DBMS and execution plan.

To filter **all of April 2026**, a half-open interval is usually better:

```sql
-- PostgreSQL: column created_at is TIMESTAMP WITHOUT TIME ZONE.
SELECT order_id, created_at, total_amount
FROM orders
WHERE created_at >= TIMESTAMP '2026-04-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-05-01 00:00:00';
```

Advantages of this condition:

- Does not extract year/month from every row just to test range membership.
- Can utilize a B-tree index on `created_at`, depending on data and optimizer plans.
- Captures every instant in April, including fractional seconds.
- Never accidentally includes `2026-05-01 00:00:00`.
- Easily generalizes to any arbitrary time window.

Never write the end of the range as `2026-04-30 23:59:59`, because values like `23:59:59.250` or `23:59:59.999999` would be missed, and maximum timestamp precision varies by DBMS. Using **`>= start` and `< next_start`** is much safer for temporal types.

### Filtering a Single Day

```sql
-- PostgreSQL, data stored in local date-time under a known convention:
SELECT *
FROM orders
WHERE created_at >= TIMESTAMP '2026-04-05 00:00:00'
  AND created_at <  TIMESTAMP '2026-04-06 00:00:00';
```

This condition is generally preferable to forcing the DBMS to convert every `created_at` to a date in `WHERE`. If the column is `DATE` (no time component), compare directly with `DATE '2026-04-05'`. If the column stores zoned instants, compute start and next-day boundaries **in the business time zone** and convert them properly to instants.

### Expression Indexes Still Exist

Some DBMSs support **expression indexes**, computed/generated columns, or function-based indexes. When a query frequently filters by `EXTRACT(YEAR ...)`, a system can maintain an index supporting that expression. However, adding indexes affects write speed, storage, and maintenance. By default, start with **range filtering on the raw temporal column**, then inspect `EXPLAIN` / execution plans on realistic data to decide if anything else is needed.

## 8. Time Zones: Same Instant, Different Year/Month/Hour

Suppose an event occurs at **23:30 UTC on 2025-12-31**. In Vietnam (UTC+07:00 at that time), it is **06:30 on 2026-01-01**. Therefore:

| Time Zone Used for Representation | Local Date and Time | Extracted Year |
| --- | --- | ---: |
| UTC | 2025-12-31 23:30 | 2025 |
| Asia/Ho_Chi_Minh | 2026-01-01 06:30 | 2026 |

Both represent **one instant**. If a report aggregates by year in Vietnam, numbers can differ from a UTC-year report, especially for events near midnight, month-end, and year-end.

### PostgreSQL with TIMESTAMPTZ

In PostgreSQL, `EXTRACT` on `TIMESTAMPTZ` uses the **connection session's time zone** to determine calendar fields like year, month, day, and hour. You can make the target time zone explicit using `AT TIME ZONE`:

```sql
-- PostgreSQL: same instant, two time zone representations.
SELECT
    EXTRACT(YEAR FROM (
        TIMESTAMPTZ '2025-12-31 23:30:00+00'
            AT TIME ZONE 'UTC'
    )) AS year_utc,
    EXTRACT(YEAR FROM (
        TIMESTAMPTZ '2025-12-31 23:30:00+00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )) AS year_vietnam,
    EXTRACT(HOUR FROM (
        TIMESTAMPTZ '2025-12-31 23:30:00+00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )) AS hour_vietnam;
```

Example results: `year_utc = 2025`, `year_vietnam = 2026`, and `hour_vietnam = 6`.

If you write directly:

```sql
-- PostgreSQL: HOUR result depends on session TimeZone.
SELECT EXTRACT(HOUR FROM TIMESTAMPTZ '2026-01-01 00:30:00+00');

SHOW TimeZone;
```

do not document a fixed hour output without stating the session time zone. `AT TIME ZONE` must be understood according to its **input type**: in PostgreSQL, applying it to `TIMESTAMPTZ` produces a zone-less local `TIMESTAMP`; applying it to a **zone-less** `TIMESTAMP` interprets that wall time in the specified zone to produce a `TIMESTAMPTZ` instant.

### Time Zones and Daylight Saving Time (DST)

Many regions shift UTC offsets seasonally (DST). A local calendar day can be **23 or 25 hours** long, and some local times can be skipped or occur twice. Therefore, when filtering reports by "local day":

1. Specify the business time zone by **zone name**, such as `Asia/Ho_Chi_Minh` or another supported IANA zone.
2. Compute **local start of day** and **local start of the next day in that same zone**.
3. Convert both boundaries to instants via engine/application support.
4. Filter with `>= start_instant` and `< next_start_instant`.

Never assume a day always equals `24 * 60 * 60` seconds when business logic uses calendar days in DST regions. Nor assume a fixed offset like `+07:00` fits **all regions and all dates**.

### A Zone-Less TIMESTAMP Does Not Automatically Mean UTC

A `TIMESTAMP WITHOUT TIME ZONE` column holding `2026-01-01 00:30:00` does not by itself say whether that is 00:30 UTC or 00:30 Vietnam time. The application must establish a **storage convention**. Calling `EXTRACT(HOUR FROM value)` on that column only returns the stored hour, proving nothing about the real instant without time zone context.

## 9. SECOND, Milliseconds, Microseconds, and Elapsed Time

Extracting `SECOND` returns the **seconds component within the minute**, usually including fractional seconds if supported by the type. It is **not** "seconds since midnight" or "total seconds between two timestamps".

PostgreSQL example:

```sql
SELECT
    EXTRACT(HOUR FROM TIMESTAMP '2026-04-05 14:27:36.250') AS hh,
    EXTRACT(MINUTE FROM TIMESTAMP '2026-04-05 14:27:36.250') AS mm,
    EXTRACT(SECOND FROM TIMESTAMP '2026-04-05 14:27:36.250') AS ss;
```

The results are `14`, `27`, and `36.250`. Rounding or casting `SECOND` to `INTEGER` can lose fractional data.

### Duration Differs from a Clock Component

In PostgreSQL:

```sql
SELECT
    EXTRACT(MINUTE FROM INTERVAL '2 hours 30 minutes') AS minute_component,
    EXTRACT(EPOCH FROM INTERVAL '2 hours 30 minutes') / 60 AS total_minutes;
```

`minute_component` is `30`, whereas `total_minutes` is `150`. `EXTRACT(MINUTE FROM interval)` does **not** convert the two hours into minutes.

To compute elapsed minutes between two timestamps in PostgreSQL:

```sql
SELECT
    EXTRACT(EPOCH FROM (
        TIMESTAMP '2026-04-05 16:57:36'
        - TIMESTAMP '2026-04-05 14:27:36'
    )) / 60 AS elapsed_minutes;
```

This example returns `150` minutes. When the two values are zoned instants, use types/expressions representing instants properly; subtracting two naive local wall times can disagree with true elapsed time across DST transitions.

**EPOCH in PostgreSQL:** extracted from `TIMESTAMPTZ`, it relates to seconds since the Unix epoch; extracted from `INTERVAL`, it gives the total interval length in seconds per engine rules. Never confuse `EXTRACT(EPOCH FROM timestamp)` with `EXTRACT(SECOND FROM timestamp)`.

## 10. NULL and Invalid Date/Time Values

In many DBMSs, `EXTRACT` or component functions return `NULL` when input is `NULL`:

```sql
-- PostgreSQL:
SELECT
    EXTRACT(YEAR FROM CAST(NULL AS TIMESTAMP)) AS year_missing,
    EXTRACT(MONTH FROM CAST(NULL AS DATE)) AS month_missing;
```

Both values are `NULL`. When filtering:

```sql
SELECT order_id
FROM orders
WHERE EXTRACT(YEAR FROM paid_at) = 2026;
```

rows with `paid_at IS NULL` are excluded because the comparison yields `UNKNOWN`, not `TRUE`.

To include unpaid statuses in grouping, use `CASE`:

```sql
-- PostgreSQL:
SELECT
    CASE
        WHEN paid_at IS NULL THEN 'Unpaid'
        ELSE CAST(EXTRACT(YEAR FROM paid_at) AS text)
    END AS payment_year_label,
    COUNT(*) AS order_count
FROM orders
GROUP BY
    CASE
        WHEN paid_at IS NULL THEN 'Unpaid'
        ELSE CAST(EXTRACT(YEAR FROM paid_at) AS text)
    END
ORDER BY payment_year_label;
```

Casting to text in this example is purely for creating a **report label**, not turning year into a string attribute in the source schema.

### Malformed Inputs Do Not Automatically Become NULL

For instance, `'2026-02-30'` is not a valid calendar date. Passing this string into a temporal function:

- Some DBMSs/casts will **raise an error**.
- Some functions/engines may **return NULL**.
- Some systems have special settings or behaviors for zero-dates, partial dates, or casts.

Do not assume all date parsing errors follow one universal SQL rule. For reliability, store data in **native temporal column types** supported by the DBMS, validate inputs at application boundaries, and use explicit casts.

If a table stores dates as **arbitrary text**, `EXTRACT` on that column requires a `CAST`; behavior depends on format and session settings. Never rely on ambiguous strings like `'04/05/2026'` (May 4 or April 5?) without a defined input format.

## 11. PostgreSQL Practice: Creating Data and Extracting Components

This walkthrough targets **PostgreSQL** in a practice database. Create a separate `sql_extract_lab` table; if a table with that name exists, use another schema or table name. Column `occurred_at` intentionally uses `TIMESTAMP WITHOUT TIME ZONE` so hour-extraction checks **do not depend on session time zone**.

### 11.1. Creating the Sample Table

```sql
CREATE TABLE sql_extract_lab (
    event_id    INTEGER PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL,
    paid_at     TIMESTAMP,
    amount      NUMERIC(12, 2) NOT NULL
);

INSERT INTO sql_extract_lab (event_id, occurred_at, paid_at, amount)
VALUES
    (1, TIMESTAMP '2025-12-31 23:45:12.500', NULL,                                150.00),
    (2, TIMESTAMP '2026-01-01 00:05:08.250', TIMESTAMP '2026-01-01 00:15:00',     200.00),
    (3, TIMESTAMP '2026-01-04 09:30:00',     NULL,                                 75.00),
    (4, TIMESTAMP '2026-02-28 23:59:59',     TIMESTAMP '2026-03-01 00:00:01',      40.00),
    (5, TIMESTAMP '2026-03-01 12:10:00',     TIMESTAMP '2026-03-02 09:00:00',     300.00),
    (6, TIMESTAMP '2026-12-31 20:45:00',     NULL,                                 20.00),
    (7, TIMESTAMP '2027-01-01 01:00:00',     NULL,                                 99.00);
```

`occurred_at` represents event time under the **stored local time convention of this test table**. Since it is a zone-less `TIMESTAMP`, the example does not assert whether these values are UTC or a specific region's time. `paid_at` is nullable to illustrate `NULL`.

### 11.2. Extracting Year, Month, Day, Hour, Minute, and Second

```sql
SELECT
    event_id,
    occurred_at,
    EXTRACT(YEAR FROM occurred_at)::int AS event_year,
    EXTRACT(MONTH FROM occurred_at)::int AS event_month,
    EXTRACT(DAY FROM occurred_at)::int AS event_day,
    EXTRACT(HOUR FROM occurred_at)::int AS event_hour,
    EXTRACT(MINUTE FROM occurred_at)::int AS event_minute,
    EXTRACT(SECOND FROM occurred_at) AS event_second
FROM sql_extract_lab
ORDER BY event_id;
```

Row `event_id = 1` produces `event_year = 2025`, `event_month = 12`, `event_day = 31`, `event_hour = 23`, `event_minute = 45`, and `event_second = 12.500`. Row `event_id = 2` produces `event_second = 8.250`.

**Note:** `EXTRACT(SECOND)` retains fractional digits; casting `::int` is applied only to fields meant to be displayed as integers.

### 11.3. Filtering Events in One Month Using EXTRACT

```sql
SELECT event_id, occurred_at, amount
FROM sql_extract_lab
WHERE EXTRACT(YEAR FROM occurred_at) = 2026
  AND EXTRACT(MONTH FROM occurred_at) = 1
ORDER BY occurred_at, event_id;
```

The results are `event_id = 2` and `3`. Omitting the year condition filters **every January** in the dataset, including other years.

The equivalent range filter on this sample data, which is friendly to standard indexes:

```sql
SELECT event_id, occurred_at, amount
FROM sql_extract_lab
WHERE occurred_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-02-01 00:00:00'
ORDER BY occurred_at, event_id;
```

### 11.4. Aggregating by Year and Month

```sql
SELECT
    EXTRACT(YEAR FROM occurred_at)::int AS event_year,
    EXTRACT(MONTH FROM occurred_at)::int AS event_month,
    COUNT(*) AS event_count,
    SUM(amount) AS total_amount
FROM sql_extract_lab
GROUP BY
    EXTRACT(YEAR FROM occurred_at),
    EXTRACT(MONTH FROM occurred_at)
ORDER BY event_year, event_month;
```

Expected results:

| Year | Month | Event Count | Total Amount |
| ---: | ---: | ---: | ---: |
| 2025 | 12 | 1 | 150.00 |
| 2026 | 1 | 2 | 275.00 |
| 2026 | 2 | 1 | 40.00 |
| 2026 | 3 | 1 | 300.00 |
| 2026 | 12 | 1 | 20.00 |
| 2027 | 1 | 1 | 99.00 |

`GROUP BY MONTH` alone would merge January 2026 with January 2027, failing to report **each month of each year**.

### 11.5. Filtering by Hour of Day

```sql
-- Example: events occurring from 09:00 up to before 12:00,
-- regardless of date, using the hour stored in TIMESTAMP.
SELECT event_id, occurred_at, amount
FROM sql_extract_lab
WHERE EXTRACT(HOUR FROM occurred_at) >= 9
  AND EXTRACT(HOUR FROM occurred_at) < 12
ORDER BY occurred_at, event_id;
```

With the sample data, `event_id = 3` is selected. `HOUR >= 9 AND HOUR < 12` matches times in hours 9, 10, and 11 across **all dates**, not one specific date. If the column were `TIMESTAMPTZ` and the requirement were "business hours in Vietnam", convert to local time before calling `EXTRACT(HOUR ...)`.

### 11.6. Day of Week and ISO Week

```sql
SELECT
    event_id,
    occurred_at::date AS event_date,
    EXTRACT(DOW FROM occurred_at)::int AS dow_sunday_zero,
    EXTRACT(ISODOW FROM occurred_at)::int AS iso_monday_one,
    EXTRACT(ISOYEAR FROM occurred_at)::int AS iso_year,
    EXTRACT(WEEK FROM occurred_at)::int AS iso_week
FROM sql_extract_lab
ORDER BY event_id;
```

`2026-01-04` is a **Sunday**, so PostgreSQL returns `DOW = 0` and `ISODOW = 7`. Pairing `ISOYEAR` and `WEEK` matters around the December/January boundary when grouping by week.

### 11.7. NULL for Unpaid Rows

```sql
SELECT
    event_id,
    paid_at,
    EXTRACT(YEAR FROM paid_at) AS paid_year,
    CASE
        WHEN paid_at IS NULL THEN 'Unpaid'
        ELSE 'Paid'
    END AS payment_status
FROM sql_extract_lab
ORDER BY event_id;
```

Rows with `paid_at IS NULL` return `paid_year = NULL`. Never substitute missing values with "year 0" or "current year", as that was not recorded.

### 11.8. Elapsed Duration from Creation to Payment

```sql
SELECT
    event_id,
    occurred_at,
    paid_at,
    EXTRACT(EPOCH FROM (paid_at - occurred_at)) / 60
        AS minutes_until_paid
FROM sql_extract_lab
WHERE paid_at IS NOT NULL
ORDER BY event_id;
```

For `event_id = 2`, the span from `00:05:08.250` to `00:15:00` is **9 minutes 51.75 seconds**, or `9.8625` minutes. Row `event_id = 4` has a gap of **2 seconds** even though the two timestamps fall on **two different calendar dates**. This shows why extracting `DAY`, `HOUR`, or `MINUTE` separately cannot replace **computing elapsed time**.

### 11.9. Inspecting the Query Plan with an Index

To observe index planning on a temporal column:

```sql
CREATE INDEX ix_sql_extract_lab_occurred_at
ON sql_extract_lab (occurred_at);

EXPLAIN
SELECT event_id, occurred_at
FROM sql_extract_lab
WHERE occurred_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2027-01-01 00:00:00';
```

This sample table is tiny, so PostgreSQL **may choose a sequential scan** despite the index. That is a cost-based optimizer decision. Never use a 7-row test to claim an index is helpful or useless on a large production table.

### 11.10. Cleaning Up the Practice Table

```sql
-- Only drop the practice table you created:
DROP TABLE sql_extract_lab;
```

Run this only when you no longer need the table for the exercises below. Never run `DROP TABLE` on shared or production tables.

## 12. Combining EXTRACT with Business Conditions

### Quarterly Statistics

PostgreSQL supports `EXTRACT(QUARTER FROM ...)`:

```sql
SELECT
    EXTRACT(YEAR FROM occurred_at)::int AS event_year,
    EXTRACT(QUARTER FROM occurred_at)::int AS event_quarter,
    COUNT(*) AS event_count
FROM sql_extract_lab
GROUP BY
    EXTRACT(YEAR FROM occurred_at),
    EXTRACT(QUARTER FROM occurred_at)
ORDER BY event_year, event_quarter;
```

If you dropped the table in Section 11.10, recreate it before running. `QUARTER` syntax and direct support in `EXTRACT` vary by DBMS; SQL Server commonly uses `DATEPART(quarter, ts)`, while MySQL has `QUARTER(ts)`.

### Counting Orders by Hour of Day

```sql
SELECT
    EXTRACT(HOUR FROM occurred_at)::int AS hour_of_day,
    COUNT(*) AS event_count
FROM sql_extract_lab
GROUP BY EXTRACT(HOUR FROM occurred_at)
ORDER BY hour_of_day;
```

This report groups **the same hour across all days**: 09:00 on day 1 and 09:00 on day 2 combine into hour 9. That is appropriate for analyzing "which hours events typically happen", but wrong if you need hourly counts for **each specific day**. For the latter, group by date as well or use `DATE_TRUNC('hour', occurred_at)` in PostgreSQL.

### Grouping by Day of Week

```sql
-- PostgreSQL:
SELECT
    EXTRACT(ISODOW FROM occurred_at)::int AS iso_weekday,
    COUNT(*) AS event_count
FROM sql_extract_lab
GROUP BY EXTRACT(ISODOW FROM occurred_at)
ORDER BY iso_weekday;
```

Results `1` through `7` correspond to Monday through Sunday. With `DOW`, Sunday would be `0`. When exporting data to a UI or API, name columns and document the convention clearly to avoid off-by-one weekday bugs.

## 13. Common Pitfalls

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `EXTRACT(MONTH)` returns `4` when the UI wants `'04'` | Extracting a numeric component differs from text formatting | Format in the presentation layer or use an appropriate formatting function |
| `GROUP BY MONTH` merges multiple years | Missing year component in the grouping key | Group by year + month or start-of-month timestamp |
| Week number "belongs to the wrong year" | Mixing calendar year with ISO week | Pair `ISOYEAR` with `WEEK` for ISO reports |
| Day of week is off by one | Mixing `DOW`, `ISODOW`, `DAYOFWEEK`, `WEEKDAY`, `DATEPART(weekday)` | Document the numbering convention for each function/DBMS |
| Hour differs between two connections | `TIMESTAMPTZ` displays in session time zone | Specify target time zone before extracting |
| Late-month UTC events shift into the next month | Report uses local time zone | Use month boundaries in the business time zone |
| `EXTRACT(HOUR FROM date_col)` fails in Oracle | Oracle `DATE` has specific EXTRACT field restrictions | `CAST(date_col AS TIMESTAMP)` or `TO_CHAR(..., 'HH24')` |
| `strftime('%m', ...)` returns `'04'`, not integer `4` | SQLite returns text | `CAST(... AS INTEGER)` when a number is needed |
| Invalid date input raises error or returns `NULL` | Malformed date string rejected by parser | Validate inputs and store in proper temporal types |
| Extracting `MINUTE` from a 2h30 interval gives 30, not 150 | Extracts minute component instead of total duration | Compute time difference and convert to total seconds/minutes |
| `WHERE EXTRACT(YEAR FROM column)` is slow on big tables | Function on column inhibits index range scans | Use `>= start AND < next_start`, inspect execution plan |
| `WHERE EXTRACT(YEAR FROM paid_at)=2026` drops unpaid rows | `NULL` evaluates to UNKNOWN | Handle `IS NULL` if business logic requires unpaid rows |
| Results differ between PostgreSQL and SQL Server | Different dialects, field names, time zones, and result types | Specify DBMS + version + column type + relevant settings |

### Three Questions to Answer Before Any Temporal Report

1. **Report granularity:** year, month, day, hour, or week?
2. **Applicable time zone:** UTC, a specific local time zone, or zone-less data?
3. **Output format:** numeric value (`4`), formatted text (`'04'`), or bucket timestamp (`2026-04-01 00:00:00`)?

Without answering these three questions, a syntactically valid `EXTRACT` query can still produce a business-incorrect report.

## 14. Practice Exercises

### Exercise 1 — Identify Components

Given timestamp `2026-12-31 23:59:58.750`, write a PostgreSQL `SELECT` extracting `YEAR`, `MONTH`, `DAY`, `HOUR`, `MINUTE`, and `SECOND`. How does `SECOND` change if cast to an integer?

### Exercise 2 — Filter April 2026

Table `orders` has `order_id` and `created_at` of type `TIMESTAMP WITHOUT TIME ZONE`. Write two ways to filter orders in April 2026:

1. Using `EXTRACT(YEAR)` and `EXTRACT(MONTH)`.
2. Using an index-friendly half-open time range.

Explain why you should not use `<= '2026-04-30 23:59:59'` as the end of the month.

### Exercise 3 — Aggregating by Year and Month

Given dates `2025-04-10`, `2026-04-05`, `2026-05-01`, why does `GROUP BY EXTRACT(MONTH FROM created_at)` produce only two groups instead of three? Write the complete grouping key.

### Exercise 4 — ISO Week and Calendar Year

For `2021-01-01`, determine PostgreSQL's `EXTRACT(YEAR)`, `EXTRACT(ISOYEAR)`, and `EXTRACT(WEEK)`. If a summary table groups by `YEAR` + `WEEK`, what problem can occur?

### Exercise 5 — Cross-DBMS Day of Week

Suppose the date under consideration is a Sunday. Compare the typical results of:

- PostgreSQL `DOW` and `ISODOW`.
- MySQL `DAYOFWEEK` and `WEEKDAY`.
- SQLite `strftime('%w', ...)`.

Why should you not map all these numbers directly to the same application weekday enum?

### Exercise 6 — Porting to SQL Server and SQLite

Port "extract year, month, and hour of `created_at`" from PostgreSQL:

```sql
SELECT
    EXTRACT(YEAR FROM created_at),
    EXTRACT(MONTH FROM created_at),
    EXTRACT(HOUR FROM created_at)
FROM events;
```

to SQL Server and SQLite. In SQLite, if the application needs integers instead of text, what must be added?

### Exercise 7 — Time Zones and Year Boundaries

An event occurs at `2025-12-31 23:30:00+00`. What year is it in UTC, and what year is it in `Asia/Ho_Chi_Minh`? Write a PostgreSQL query using `AT TIME ZONE` to check both results.

### Exercise 8 — Time Component vs. Total Duration

An interval is 2 hours and 30 minutes long. In PostgreSQL, what does `EXTRACT(MINUTE FROM interval)` return? Write how to get **total minutes**.

### Suggested Answers

1. `EXTRACT(YEAR FROM ts) = 2026`, `MONTH = 12`, `DAY = 31`, `HOUR = 23`, `MINUTE = 59`, `SECOND = 58.750`. If `CAST` to `INTEGER`, fractional digits are no longer preserved; watch DBMS rounding/truncation rules on casts.
2. `EXTRACT(YEAR FROM created_at)=2026 AND EXTRACT(MONTH FROM created_at)=4`; or `created_at >= TIMESTAMP '2026-04-01' AND created_at < TIMESTAMP '2026-05-01'`. The `23:59:59` cutoff misses timestamps with fractional seconds after it.
3. Both month `4` values from the two years are merged; use `GROUP BY EXTRACT(YEAR FROM created_at), EXTRACT(MONTH FROM created_at)` or group by start of month.
4. Calendar year `2021`, ISO year `2020`, ISO week `53`. Pairing calendar year with ISO week can assign that week to the wrong year.
5. PostgreSQL `DOW=0`, `ISODOW=7`; MySQL `DAYOFWEEK=1`, `WEEKDAY=6`; SQLite `%w='0'`. The functions differ in starting index and sometimes return type.
6. SQL Server: `DATEPART(year, created_at)`, `DATEPART(month, created_at)`, `DATEPART(hour, created_at)`. SQLite: `strftime('%Y', created_at)`, `strftime('%m', created_at)`, `strftime('%H', created_at)`; wrap with `CAST(... AS INTEGER)` when integers are needed.
7. In UTC it falls in `2025`; in Vietnam time it is `06:30 on 2026-01-01`, so year `2026`. Use `EXTRACT(YEAR FROM (TIMESTAMPTZ '2025-12-31 23:30:00+00' AT TIME ZONE 'UTC'))` and replace `'UTC'` with `'Asia/Ho_Chi_Minh'`.
8. `EXTRACT(MINUTE FROM INTERVAL '2 hours 30 minutes') = 30`; total minutes is `EXTRACT(EPOCH FROM INTERVAL '2 hours 30 minutes') / 60 = 150`.

The core takeaway is: **`EXTRACT` retrieves a single component of a date/time value—it does not return a full date, an elapsed duration, or a formatted label**. To write accurate temporal queries, know the column type, week/day numbering rules, time zone, second precision, and target DBMS. When filtering contiguous date/time ranges on large tables, prefer half-open intervals for both unambiguous boundaries and index-friendly execution.
