# Dates, Times, Timestamps, and Intervals in SQL

Databases frequently need to store birth dates, payment dates, opening hours, order placement timestamps, processing deadlines, meeting durations, or intervals between two events. All of these values relate to time, yet they **do not share the same meaning**. Choosing the wrong data type can lead to wrong date filters, miscalculated hours, or shifted time zones.

This lesson distinguishes four temporal data groups: **dates (`DATE`)**, **times of day (`TIME`)**, **timestamps (`TIMESTAMP`/`DATETIME`)**, and **intervals (`INTERVAL`/duration)**. Practical examples use **PostgreSQL**; comparison sections highlight what to watch out for when switching to MySQL, SQL Server, and SQLite.

## 1. Four Questions to Answer Before Choosing a Data Type

| Information to Store | Question the Value Answers | Example | Usually Suitable Type |
|---|---|---|---|
| Birth date, holiday | **Which calendar date?** | `2026-11-14` | `DATE` |
| Store opening hour | **What time of day?** | `09:30:00` | `TIME` |
| When a transaction happened | **When did the event occur** on the timeline? | `2026-11-14T09:30:00+07:00` | A time-zone-aware timestamp type, depending on DBMS |
| Meeting duration | **How long did it last?** | 1 hour 45 minutes | `INTERVAL` or an appropriate numeric unit count |

The most important distinction is between:

- **Local calendar date/time (civil time):** e.g., "meeting at 09:00 on 14/11 in Hanoi." This describes how humans read clocks and calendars in a particular locality.
- **Absolute point in time (instant):** e.g., "the system received the order at 02:00 UTC." That event may be displayed as 09:00 in Vietnam, yet it remains **the exact same instant**.
- **Duration:** e.g., "90 minutes," distinct from a calendar day or month. Notably, "1 month" does not always equal "30 days," and a local calendar day is not always 24 hours long where Daylight Saving Time applies.

Choose types by **business semantics**, rather than merely by the shape of the string entered in the UI.

## 2. Representing Dates and Times in SQL

### 2.1. Standardizing Formats to Avoid Ambiguity

Familiar formats that exchange cleanly across systems:

| Value | Preferred Format | Example |
|---|---|---|
| Date | `YYYY-MM-DD` | `2026-11-14` |
| Time | `HH:MM:SS` | `09:30:00` |
| Date + time | `YYYY-MM-DD HH:MM:SS` | `2026-11-14 09:30:00` |
| Date + time + UTC offset | ISO 8601 with `Z` or `±HH:MM` | `2026-11-14T09:30:00+07:00` |
| Time with fractional seconds | `HH:MM:SS.fff` | `09:30:00.125` |

A format like `14/11/2026` is intuitive for readers in Vietnam, yet it can be misinterpreted by machines or apps expecting month/day/year. When sending data to a DBMS, use **properly typed query parameters**; in handwritten SQL examples, prefer the `YYYY-MM-DD` format.

In PostgreSQL, you can construct values using typed literals:

```sql
SELECT
    DATE '2026-11-14' AS event_date,
    TIME '09:30:00' AS local_time,
    TIMESTAMP '2026-11-14 09:30:00' AS local_datetime,
    TIMESTAMPTZ '2026-11-14 09:30:00+07' AS event_instant;
```

`DATE`, `TIME`, `TIMESTAMP`, and `TIMESTAMPTZ` play distinct roles. Specifically, `TIMESTAMPTZ` is PostgreSQL's shorthand for `TIMESTAMP WITH TIME ZONE`; support for this syntax in other DBMSs must be checked separately.

### 2.2. Date and Time Values Must Still Be Valid

A date may look like a plain string, yet the `DATE` type does not accept arbitrary strings:

```sql
SELECT DATE '2024-02-29'; -- Leap year: valid.
```

```sql
-- Invalid example: 2025 has no February 29.
SELECT DATE '2025-02-29';
```

When a date is invalid, the DBMS raises an error instead of storing garbage in a properly typed date column. Using a text column like `VARCHAR` forfeits validation checks and date/time arithmetic, so never store timestamps as strings just for display convenience.

## 3. DATE: Calendar Dates Without Time of Day

The `DATE` type represents **a calendar date** without hour, minute, second, or dedicated time zone information. Suitable use cases include:

- Birth dates and anniversaries.
- Semester start dates.
- Public holidays for a specified region or country.
- "Settlement date" under a business policy when the exact second of execution is not needed.

Example holiday table:

```sql
CREATE TABLE holidays (
    holiday_date DATE PRIMARY KEY,
    holiday_name VARCHAR(100) NOT NULL
);

INSERT INTO holidays (holiday_date, holiday_name)
VALUES (DATE '2026-11-14', 'SQL Practice Day');

SELECT holiday_date, holiday_name
FROM holidays
WHERE holiday_date = DATE '2026-11-14';
```

Writing `DATE '2026-11-14'` does not mean "exactly 00:00 UTC"; it represents **November 14, 2026 on the calendar**. If you need the instant that day begins in a locality, you also need **that locality's time zone**.

### 3.1. Arithmetic on Dates

In PostgreSQL:

```sql
SELECT
    DATE '2026-11-14' + 7 AS seven_days_later,
    DATE '2026-11-21' - DATE '2026-11-14' AS day_difference;
```

Adding an integer to a PostgreSQL `DATE` shifts it by that many days; subtracting two `DATE` values returns the day difference. For "add one month," never replace it with a fixed `+ 30` because months have different lengths.

## 4. TIME: Time of Day Without a Specific Date

`TIME WITHOUT TIME ZONE`, commonly written `TIME`, describes **hours, minutes, and seconds within a day**:

```sql
SELECT
    TIME '08:00:00' AS opening_time,
    TIME '17:30:00' AS closing_time;
```

Example weekly office hours:

```sql
CREATE TABLE office_hours (
    weekday_number SMALLINT PRIMARY KEY
        CHECK (weekday_number BETWEEN 1 AND 7),
    opens_at TIME NOT NULL,
    closes_at TIME NOT NULL,
    CHECK (closes_at > opens_at)
);

INSERT INTO office_hours (weekday_number, opens_at, closes_at)
VALUES
    (1, TIME '08:00:00', TIME '17:30:00'),
    (2, TIME '08:00:00', TIME '17:30:00');
```

Assumption in the example: `1` is Monday and `7` is Sunday. This table models shifts that **end on the same day**; `CHECK (closes_at > opens_at)` does not fit overnight shifts such as 22:00 to 06:00 the next day. For overnight shifts, model end dates or explicit next-day spillover rules.

**Never use `TIME` alone to store the exact instant of an event**, because `09:30` does not say which date or locality. Some DBMSs offer `TIME WITH TIME ZONE`, yet without a date, seasonal DST rules are ambiguous; hence it is not a good substitute for storing real event instants.

**MySQL note:** MySQL's `TIME` type can also store elapsed durations and negative values beyond a 24-hour clock; this differs from PostgreSQL's `TIME` semantics. Always read your DBMS's type documentation before using `TIME` as a duration.

## 5. TIMESTAMP/DATETIME: Combining Date and Time

A value like `2026-11-14 09:30:00` contains both date and time. However, you must distinguish **local wall-clock time without a time zone** from **an instant comparable across time zones**.

### 5.1. TIMESTAMP WITHOUT TIME ZONE

In PostgreSQL, `TIMESTAMP` without `WITH TIME ZONE` means `TIMESTAMP WITHOUT TIME ZONE`:

```sql
SELECT TIMESTAMP '2026-11-14 09:30:00' AS appointment_wall_time;
```

This value stores year, month, day, hour, minute, and second, yet **specifies neither locality nor UTC offset**. It fits when the system needs to record "09:30 on the local clock" alongside a separate location/time-zone field, or when the entire domain context is fixed to a single region.

For example, a class schedule "every Monday at 09:00 in `Asia/Ho_Chi_Minh`" is a local-time rule. Storing a single `TIMESTAMP` is insufficient to capture the recurrence rule and region; you normally need both the time zone name and recurrence rule.

In PostgreSQL, do not assume a string containing `+07` turns a `TIMESTAMP WITHOUT TIME ZONE` literal into a time-zone-aware value:

```sql
-- PostgreSQL: the literal type is explicitly TIMESTAMP without time zone.
-- The +07 offset in the input string does not change the resulting type.
SELECT TIMESTAMP '2026-11-14 09:30:00+07';
```

To store an instant, pick the right **data type and conversion**.

### 5.2. TIMESTAMP WITH TIME ZONE / TIMESTAMPTZ

In PostgreSQL, `TIMESTAMPTZ` represents **an instant comparable on a global timeline**:

```sql
SELECT
    TIMESTAMPTZ '2026-11-14 09:30:00+07' AS vietnam_time,
    TIMESTAMPTZ '2026-11-14 02:30:00+00' AS utc_time;
```

Both values in the example denote **the exact same instant**: 09:30 at UTC+07 equals 02:30 UTC.

PostgreSQL normalizes `TIMESTAMPTZ` values onto the timeline and renders them in the **session's time zone**. It **does not store the original time zone name or offset** inside the value itself. Thus, two sessions with different time zone settings see different formatted clocks even though the underlying instant is unchanged.

Example in PostgreSQL:

```sql
SET TIME ZONE 'UTC';

SELECT TIMESTAMPTZ '2026-11-14 09:30:00+07' AS event_time;
-- Displayed in UTC: 2026-11-14 02:30:00+00.

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT TIMESTAMPTZ '2026-11-14 09:30:00+07' AS event_time;
-- Displayed in UTC+07: 2026-11-14 09:30:00+07.
```

`SET TIME ZONE` changes the SQL session setting; it does not rewrite stored instants. If the application needs to preserve the **original region name**, such as `Asia/Ho_Chi_Minh` or `America/New_York`, store the time zone name in a separate column alongside the instant.

### 5.3. A Time Zone Is More Than a UTC Offset

- `+07:00` is a **fixed offset** from UTC at a given moment.
- `Asia/Ho_Chi_Minh` is a **regional time zone identifier** in the time zone database, encoding historical rules and local policies.
- `America/New_York` is an example where the UTC offset shifts seasonally, so you cannot assume it is always `-05:00` or always `-04:00`.

Where **Daylight Saving Time (DST)** applies, a local clock hour may **never occur** when clocks spring forward, or may **occur twice** when clocks fall back. A local string like "01:30" or "02:30" lacks context or becomes ambiguous without a date and regional rule.

If an appointment is scheduled in the future in local time, store the **IANA region name** so time zone rule updates can be applied accurately, rather than storing only today's offset.

### 5.4. SQL TIMESTAMP Is Different from a Unix Timestamp

The word "timestamp" is also used for **Unix epoch time**, typically seconds or milliseconds elapsed since `1970-01-01 00:00:00 UTC`. That is a **numeric encoding of an instant**, not SQL's `TIMESTAMP` data type.

For instance, an API may pass `epoch_millis` as an integer while the DBMS stores `TIMESTAMPTZ`. When integrating systems, verify whether numbers represent **seconds or milliseconds**; mixing units produces timestamps decades or centuries off.

## 6. INTERVAL: Time Spans and Addition/Subtraction

`INTERVAL` in PostgreSQL describes an amount of time that can include **months, days, and hour/minute/second components**. It differs from `DATE` and `TIMESTAMP` because it is **not a point in time**.

Examples:

```sql
SELECT
    INTERVAL '2 hours 30 minutes' AS meeting_duration,
    INTERVAL '7 days' AS one_week,
    INTERVAL '1 month' AS calendar_month;
```

### 6.1. Adding or Subtracting Intervals

```sql
SELECT
    TIMESTAMP '2026-11-14 09:00:00'
        + INTERVAL '90 minutes' AS meeting_ends_at;

SELECT
    TIMESTAMP '2026-11-14 10:30:00'
        - TIMESTAMP '2026-11-14 09:00:00' AS elapsed_time;
```

The first returns 10:30 on the same day. The second returns an interval of 1 hour 30 minutes in PostgreSQL.

Computing an expiration instant:

```sql
SELECT
    TIMESTAMPTZ '2026-11-14 09:00:00+07'
        + INTERVAL '48 hours' AS expires_at;
```

Saying "expires in exactly 48 hours" specifies **elapsed duration**. If the business rule says "same clock time two calendar days later in local time," account for **calendar days and time zones**, especially where DST exists.

### 6.2. "One Month" Does Not Equal "30 Days"

Month lengths vary. PostgreSQL example:

```sql
SELECT
    DATE '2024-01-31' + INTERVAL '1 month' AS plus_one_month,
    DATE '2024-01-31' + INTERVAL '30 days' AS plus_thirty_days;
```

Because February 2024 has 29 days, adding one **calendar month** clamps to the last valid day of February; adding **30 days** advances a fixed number of days and yields a different date. Adding one year can also differ from adding 365 days across leap years.

Similarly, in time zones with DST, adding `INTERVAL '1 day'` by **local calendar day** and adding `INTERVAL '24 hours'` by **exact elapsed hours** can produce two different instants in PostgreSQL across a DST transition. Clarify whether the business wants "same time tomorrow" or "exactly 24 hours later."

### 6.3. Intervals for Age Calculation

"Age in calendar years/months/days" differs from "elapsed seconds lived." PostgreSQL provides the `age` function for calendar-component differences:

```sql
SELECT age(DATE '2026-11-14', DATE '2000-05-20') AS calendar_age;
```

Never subtract dates and divide by a fixed `365` for legal or business age calculations, as leap years and birthday anniversaries change the result.

## 7. Practice with an Events Table in PostgreSQL

To store events with true start and end instants, use `TIMESTAMPTZ`. The examples below assume permissions to create tables in a practice database.

### 7.1. Creating the Table

```sql
CREATE TABLE events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_name VARCHAR(150) NOT NULL,
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    CHECK (ends_at > starts_at)
);
```

Each event has a name, start instant, and end instant. The `CHECK` constraint prevents an end time that is not strictly after the start time. Using `TIMESTAMPTZ` keeps instant comparisons independent of how timestamps are formatted for display.

### 7.2. Inserting Data

```sql
INSERT INTO events (event_name, starts_at, ends_at)
VALUES
    (
        'SQL Team Meeting',
        TIMESTAMPTZ '2026-11-14 09:00:00+07',
        TIMESTAMPTZ '2026-11-14 10:30:00+07'
    ),
    (
        'Sync with UTC Team',
        TIMESTAMPTZ '2026-11-14 03:00:00+00',
        TIMESTAMPTZ '2026-11-14 04:00:00+00'
    );
```

The second event starts at **10:00 in Vietnam**, even though it was entered as **03:00 UTC**. The two events overlap in real time.

### 7.3. Displaying in Vietnam Time and Calculating Duration

```sql
SELECT
    event_id,
    event_name,
    starts_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_start,
    ends_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_end,
    ends_at - starts_at AS duration
FROM events
ORDER BY starts_at;
```

In PostgreSQL, applying `AT TIME ZONE 'Asia/Ho_Chi_Minh'` to a `TIMESTAMPTZ` yields a **local date/time without time zone** for display or grouping. The underlying `starts_at` and `ends_at` columns remain globally comparable instants.

You can also compute minutes from elapsed seconds:

```sql
SELECT
    event_name,
    EXTRACT(EPOCH FROM (ends_at - starts_at)) / 60 AS duration_minutes
FROM events
ORDER BY event_id;
```

For the sample rows, durations are **90 minutes** and **60 minutes**, respectively.

### 7.4. Finding Events Within a Local Date Range

Requirement: find events starting in **November 2026 in Vietnam time**.

```sql
SELECT
    event_id,
    event_name,
    starts_at
FROM events
WHERE starts_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND starts_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY starts_at;
```

This condition uses a **half-open** interval: it includes every instant from the start of November and **excludes** the exact start of December. This pattern is far more reliable than:

```sql
-- Discouraged: misses fractional seconds after 23:59:59.
WHERE starts_at BETWEEN
    TIMESTAMPTZ '2026-11-01 00:00:00+07'
    AND TIMESTAMPTZ '2026-11-30 23:59:59+07'
```

In multinational apps, construct the start and end boundaries in the **target business time zone** and convert them to instants for comparison. When a region uses DST, never assume the start of every month has the same fixed UTC offset.

Another benefit: comparing **directly on the `starts_at` column** is generally friendlier to B-tree index usage than wrapping each row in a conversion expression like `starts_at::date`; actual optimization still depends on the query plan and indexes.

### 7.5. Grouping by Local Date

```sql
SELECT
    (starts_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS local_date,
    COUNT(*) AS event_count
FROM events
GROUP BY (starts_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
ORDER BY local_date;
```

The same instant can fall on **different calendar dates in UTC vs. Vietnam**. For example, `2026-11-14 00:30:00+07` equals `2026-11-13 17:30:00+00`. Grouping `TIMESTAMPTZ` by date without specifying the business time zone can produce unexpected reports.

## 8. Common Date and Time Functions

Most DBMSs provide functions to get the current time, extract components, and perform date/time arithmetic; however, function names and behavior vary.

### 8.1. Getting the Current Date and Time

PostgreSQL example:

```sql
SELECT
    CURRENT_DATE AS today,
    CURRENT_TIME AS current_clock_with_zone,
    CURRENT_TIMESTAMP AS current_instant,
    LOCALTIMESTAMP AS local_datetime;
```

- `CURRENT_DATE` returns today's date in the **session time zone**.
- `CURRENT_TIME` in PostgreSQL is the current time of day with time zone offset.
- `CURRENT_TIMESTAMP` is the current instant as `TIMESTAMPTZ`.
- `LOCALTIMESTAMP` is the session's local date and time **without time zone** in its return type.

In PostgreSQL, `CURRENT_TIMESTAMP` and `now()` reflect the **start time of the current transaction**. If you need the advancing real-time clock inside a long transaction, PostgreSQL offers `clock_timestamp()`:

```sql
SELECT
    now() AS transaction_start_time,
    clock_timestamp() AS current_wall_clock;
```

Never assume "current time" functions in all DBMSs freeze at transaction start.

### 8.2. Extracting Year, Month, Day, and Hour

```sql
SELECT
    EXTRACT(YEAR FROM TIMESTAMP '2026-11-14 09:30:45') AS year_value,
    EXTRACT(MONTH FROM TIMESTAMP '2026-11-14 09:30:45') AS month_value,
    EXTRACT(DAY FROM TIMESTAMP '2026-11-14 09:30:45') AS day_value,
    EXTRACT(HOUR FROM TIMESTAMP '2026-11-14 09:30:45') AS hour_value;
```

Results: year `2026`, month `11`, day `14`, hour `9`.

You can use `DATE_TRUNC` to truncate a date/time to the start of a unit in PostgreSQL:

```sql
SELECT DATE_TRUNC(
    'month',
    TIMESTAMP '2026-11-14 09:30:45'
) AS month_start;
```

The result is `2026-11-01 00:00:00` as a `TIMESTAMP`.

### 8.3. Type Conversion and Formatting for Output

PostgreSQL example:

```sql
SELECT
    CAST('2026-11-14' AS DATE) AS parsed_date,
    CAST(TIMESTAMP '2026-11-14 09:30:45' AS DATE) AS only_date;
```

When formatting for display, PostgreSQL provides `TO_CHAR`:

```sql
SELECT TO_CHAR(
    TIMESTAMP '2026-11-14 09:30:45',
    'DD/MM/YYYY HH24:MI'
) AS display_value;
```

The displayed output is the string `14/11/2026 09:30`; **the result type is text**, not `TIMESTAMP`. In real applications, locale-specific formatting usually belongs in the presentation layer while the database retains typed temporal values.

### 8.4. Converting Between Local Date/Time and Instants

`AT TIME ZONE` in PostgreSQL performs **two opposite conversions** depending on the input type:

```sql
-- From a local time in a known region to an instant.
SELECT
    TIMESTAMP '2026-11-14 09:30:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS event_instant;

-- From an instant to a local date/time for display.
SELECT
    TIMESTAMPTZ '2026-11-14 02:30:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_datetime;
```

The first **interprets** 09:30 as local Vietnam time and returns `TIMESTAMPTZ`. The second **converts** the 02:30 UTC instant to 09:30 local time and returns `TIMESTAMP WITHOUT TIME ZONE`. Never swap these two directions when handling schedules.

## 9. Important Differences Across DBMSs

Although the concepts of date, time, and instant are similar, **type names and time zone conversions differ across systems**.

| DBMS | Date | Time of Day | Date + Time / Instant | Interval Arithmetic |
|---|---|---|---|---|
| PostgreSQL | `DATE` | `TIME` | `TIMESTAMP` without time zone, `TIMESTAMPTZ` for instants | Dedicated `INTERVAL` type with direct `+`/`-` operators |
| MySQL | `DATE` | `TIME` (also used for durations) | `DATETIME` and `TIMESTAMP` have different time zone semantics | `DATE_ADD`, `DATE_SUB`, `INTERVAL n DAY` expressions…; no general `INTERVAL` column type equivalent to PostgreSQL |
| SQL Server | `date` | `time` | `datetime2`, `datetimeoffset` | `DATEADD`, `DATEDIFF`, and variants |
| SQLite | No dedicated storage class for date | No dedicated storage class for time | Usually stored as `TEXT`, `REAL`, or `INTEGER` by convention | `date()`, `time()`, `datetime()`, `julianday()`, `strftime()` with modifiers |

### 9.1. MySQL: Distinguishing DATETIME and TIMESTAMP

In MySQL, `DATETIME` represents a date/time value that **does not automatically shift with session time zone** like `TIMESTAMP`. By contrast, MySQL converts `TIMESTAMP` from the session time zone to UTC on write and back to the session time zone on read. Both types also have **different supported date ranges**, depending on version and precision settings.

Example adding seven days in MySQL:

```sql
SELECT DATE_ADD('2026-11-14', INTERVAL 7 DAY) AS next_week;
```

Never assume MySQL `TIMESTAMP` shares the exact range and behavior of PostgreSQL `TIMESTAMPTZ`.

### 9.2. SQL Server: TIMESTAMP Does Not Mean Date/Time

In SQL Server, the data type named `timestamp` (a synonym for `rowversion`) **does not store dates or times**. It is a binary value tracking row version changes and cannot represent a transaction timestamp.

For temporal data, SQL Server typically uses:

- `date` for calendar dates;
- `time` for times of day;
- `datetime2` for date and time without an offset;
- `datetimeoffset` for date and time with a UTC offset.

Example:

```sql
SELECT
    DATEADD(day, 7, CAST('2026-11-14' AS date)) AS next_week,
    DATEDIFF(day, CAST('2026-11-14' AS date),
                  CAST('2026-11-21' AS date)) AS days_between;
```

SQL Server's `DATEDIFF` counts **the number of specified unit boundaries crossed**, rather than dividing exact elapsed duration by unit seconds. For instance, `DATEDIFF(day, ...)` can return 1 for two timestamps separated by only a few seconds if they span midnight.

### 9.3. SQLite: Dates and Times Use General Storage Classes

SQLite has no dedicated temporal storage types like PostgreSQL. Time values are typically stored in one of three conventions: ISO 8601 strings in `TEXT`, Julian day numbers in `REAL`, or Unix timestamps in `INTEGER`.

Example:

```sql
SELECT
    date('2026-11-14', '+7 days') AS next_week,
    datetime('2026-11-14 09:00:00', '+90 minutes') AS meeting_end;
```

When using SQLite, **enforce one consistent storage format** per column; mixing multiple text formats in a single column breaks chronological sorting and range filtering.

### 9.4. More Than Just Function Names Differ

Beyond type and function names, DBMSs also differ in:

- Supported year ranges and fractional-second precision.
- Rounding vs. truncation of fractional seconds and cast rules.
- Behavior when parsing input strings without a time zone.
- Daylight saving time and session time zone handling.
- Whether `INTERVAL` can be a column type and how calendar day/month addition behaves.
- Formatting and display rules in drivers, terminals, and GUIs.

When porting SQL across DBMSs, check **type semantics**, not just function syntax to make a query run.

## 10. Designing Temporal Data to Fit Business Requirements

Typical choices:

| Requirement | Usually Suitable Design | Why |
|---|---|---|
| Employee birth date | `DATE` | No time of day or instant needed |
| Daily opening hours | `TIME` + weekday/branch info | Describes local wall-clock hours |
| When an order was created | `TIMESTAMPTZ` (PostgreSQL) | Needs timeline comparison of events |
| Appointment at 09:00 in a region | Explicit instant + region time zone name if local rules must be preserved | Pinpoints the instant while reconstructing local intent |
| Recurring schedule "Mondays at 09:00" | Day of week + `TIME` + time zone name + recurrence rule | A single fixed timestamp cannot describe a series |
| Processing latency in milliseconds | Millisecond count or interval, per needs | Represents duration, not a calendar timestamp |
| Monthly reporting period | Inclusive start date + exclusive end date, plus business time zone | Avoids boundary and fractional-second ambiguity |

### 10.1. Fractional Precision and NULL Values

Some timestamp types support fractional-second precision, e.g., in PostgreSQL:

```sql
CREATE TABLE sensor_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    measured_at TIMESTAMPTZ(3) NOT NULL,
    recorded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
```

`TIMESTAMPTZ(3)` in PostgreSQL specifies **millisecond** precision. Other DBMSs may support different precision bounds or rounding behavior. Pick only the precision your business requires.

When a timestamp is unknown or has not occurred yet, consider `NULL` instead of sentinel dates like `1900-01-01`. Query `NULL` with:

```sql
SELECT *
FROM sensor_events
WHERE recorded_at IS NULL;
```

Because `recorded_at` in the example has a `DEFAULT` without `NOT NULL`, the application can still explicitly insert `NULL`. If a value must always exist, add `NOT NULL` as required.

### 10.2. Habits That Prevent Bugs

1. **Store instants in a type with clear semantics.** In PostgreSQL, prefer `TIMESTAMPTZ` for transactions, events, and logs.
2. **Keep calendar dates as `DATE`.** Never convert a birth date into 00:00 UTC without a business reason.
3. **Know the time zone of incoming data.** A string like `2026-11-14 09:30:00` cannot be converted to an instant unless you know where that clock is located.
4. **Filter time ranges with half-open intervals.** Use `>=` start of period and `<` start of next period when filtering by day or month.
5. **Never compute on dates stored as strings.** Convert to proper temporal types before adding, subtracting, or comparing.
6. **Distinguish elapsed duration from calendar units.** "24 hours later," "tomorrow at 09:00," and "plus one month" follow different rules.
7. **Verify session time zones and drivers.** Correctly stored instants can still render shifted if the application assumes the wrong time zone.
8. **Never concatenate date/time values into SQL strings in application code.** Use typed parameters to avoid formatting, casting, and SQL injection errors.

## 11. Self-Check Exercises

### Exercise 1: Choosing Data Types

For each field below, pick the most suitable PostgreSQL data type:

- `birth_date`: date of birth.
- `daily_opening_time`: regular store opening hour.
- `payment_confirmed_at`: moment payment was confirmed.
- `processing_duration`: time taken to process a request.

**Suggested answer:** respectively `DATE`, `TIME`, `TIMESTAMPTZ`, and `INTERVAL` (or integer milliseconds if the system standardizes durations that way).

### Exercise 2: Do These Two Strings Represent the Same Instant?

```text
2026-11-14 09:00:00+07:00
2026-11-14 02:00:00+00:00
```

**Answer:** Yes. Both correspond to 02:00 UTC. The UTC offset only changes how the clock time of that same instant is displayed.

### Exercise 3: Finding Events on a Single Day in Vietnam Time

Write a PostgreSQL query retrieving events starting on **November 14, 2026 in Vietnam time**.

**One solution:**

```sql
SELECT
    event_id,
    event_name,
    starts_at
FROM events
WHERE starts_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND starts_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
ORDER BY starts_at;
```

When adapting this to a time zone with seasonal shifts, construct both boundaries using the region name and corresponding calendar dates.

### Exercise 4: Calculating Duration

Write PostgreSQL SQL to calculate the number of minutes between 09:15 and 10:45 on November 14, 2026.

```sql
SELECT EXTRACT(
    EPOCH FROM (
        TIMESTAMP '2026-11-14 10:45:00'
        - TIMESTAMP '2026-11-14 09:15:00'
    )
) / 60 AS minutes_elapsed;
```

**Answer:** `90` minutes.

### Exercise 5: Why Is Storing Only an Offset Often Not Enough?

A team schedules weekly Monday meetings at 09:00 New York time for the entire upcoming year. If they only store `-05:00`, what can go wrong?

**Answer:** New York uses `-04:00` during parts of the year. A fixed offset fails to capture seasonal time zone transitions. Store the **region name** `America/New_York` and the local schedule rule, then compute each occurrence's instant using the region's rules on that event date.

## 12. Key Takeaways

- `DATE` stores **calendar dates**, `TIME` stores **wall-clock times**, timestamp/datetime stores **date plus time**, and interval/duration stores **time spans**.
- `TIMESTAMP WITHOUT TIME ZONE` is merely a local date/time value; it **does not identify an instant by itself**. In PostgreSQL, `TIMESTAMPTZ` is better suited for storing absolute instants.
- A **named region time zone** differs from a **UTC offset**. When business logic involves future schedules or local wall-clock time, retain enough context to handle time zone rule changes.
- Arithmetic with **calendar days/months** can differ from **elapsed hours/minutes/seconds**.
- Use unambiguous date/time formats, typed query parameters, and **[start, end)** half-open ranges to minimize data and boundary bugs.
- Type names and temporal conversion syntax depend on the DBMS. Notably, **SQL Server's `timestamp` is `rowversion`, not a date/time type**.

When designing a temporal column, answer three questions precisely: **is this a calendar date, local wall-clock time, or absolute instant; is time zone context needed; and should arithmetic follow calendar units or elapsed duration?** Those answers determine the right data type and query patterns.
