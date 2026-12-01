# Dates, Times, Timezones, and Interval Arithmetic

In **Database SQL**, dates and times appear in orders, payments, appointments, system logs, financial transactions, contract deadlines, and daily reports. A seemingly simple column like `created_at` can represent very different concepts: a calendar date, a local wall-clock time, a unique point on the timeline, or an elapsed duration.

Confusing these concepts can shift reports onto the wrong day, misalign appointments, expire deadlines early or late, or miscalculate SLAs. This lesson focuses on **data types, timezones, conversions, and interval arithmetic in cross-database SQL**. PostgreSQL is used as the primary example, followed by comparisons with SQL Server, Oracle, MySQL/MariaDB, and SQLite.

## 1. First, Define What the Data Means

Concepts to distinguish:

- **Calendar date:** November 14, 2026, not necessarily tied to a specific instant.
- **Time of day:** 09:30, without specifying which day or timezone.
- **Instant:** a unique point on the timeline, expressible in UTC or with an offset.
- **Local wall time:** 09:30 at a physical location, governed by that location's timezone rules.
- **Duration:** an amount of elapsed time, such as 90 minutes.
- **Calendar interval:** one day, one month, or one year on the calendar; actual elapsed length varies.

| Business Case | Meaning | Appropriate Model |
| --- | --- | --- |
| Date of birth | Calendar date | `DATE` |
| Store opens at 09:00 | Local time of day | `TIME` + store's zone |
| Payment confirmed | Instant | Timestamp with timezone or explicit UTC convention |
| Appointment at 10:00 in Hanoi | Local datetime + zone ID | Local timestamp + zone ID, optionally plus resolved instant |
| Job runs after 15 minutes | Duration | Interval or seconds/milliseconds count |
| Contract expires after 1 month | Calendar arithmetic | Date/instant + month-addition rules |

Ask yourself: **if two people in two different countries look at this value, should they see the exact same clock hour?** For an instant, the displayed clock hour differs; for a store's opening hour, 09:00 stays fixed at the store's location; for a birth date, the date must never shift because of the viewer's timezone.

## 2. DATE, TIME, TIMESTAMP, and Timezone-Aware Types

DBMSs use different type names, though common concepts map as follows:

| Concept | Meaning |
| --- | --- |
| `DATE` | Year, month, day; Oracle `DATE` also stores hour/minute/second |
| `TIME` | Hour, minute, second, optionally with fractional seconds |
| `TIMESTAMP` | Date and time, usually without timezone metadata |
| `TIMESTAMP WITH TIME ZONE` | Instant/zoned point in time with offset/zone per DBMS semantics |
| `TIMESTAMP WITH LOCAL TIME ZONE` | Normalized on storage and displayed in the session timezone (on some DBMSs) |
| `INTERVAL` / duration | Elapsed duration or calendar interval |

Never look at the word `TIMESTAMP` and assume two DBMSs store and convert it identically:

- PostgreSQL distinguishes `timestamp without time zone` and `timestamp with time zone`.
- SQL Server provides `datetime2` and `datetimeoffset`.
- Oracle provides `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, and `TIMESTAMP WITH LOCAL TIME ZONE`.
- MySQL provides `DATETIME` and `TIMESTAMP` with different timezone behaviors.
- SQLite has no dedicated native date/time types; it commonly uses `TEXT`, `REAL`, or `INTEGER`.

Choose types by business meaning, not familiar type names.

## 3. Instant, Offset, and Time Zone Are Three Distinct Concepts

### 3.1. Instant

An instant is a single point on the timeline. The exact same instant can be displayed as:

```text
UTC:          2026-11-14 02:30
UTC+07:       2026-11-14 09:30
UTC-05:       2026-11-13 21:30
```

The underlying instant does not change; only its display representation changes.

### 3.2. Offset

An offset is the difference from UTC at a given moment, such as `+07:00`, `-05:00`, or `+05:30`. It describes the conversion at that moment, not the full historical and future rules of a geographic region.

### 3.3. Time Zone ID

Names such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, or `America/New_York` refer to a region's full set of timekeeping rules. Those rules can change over history or through legislation.

Two regions may share the same offset today yet follow different rules on another date. Hence `+07:00` is not completely equivalent to `Asia/Ho_Chi_Minh`. If business logic schedules future or recurring local times, store the appropriate zone ID rather than just the current offset.

## 4. UTC and ISO 8601

UTC is the standard reference scale for exchanging instants. Examples in ISO 8601:

```text
Date:                  2026-11-14
Local datetime:        2026-11-14T09:30:00
With offset:           2026-11-14T09:30:00+07:00
UTC:                   2026-11-14T02:30:00Z
```

`Z` denotes UTC. The `+07:00` offset indicates local time is 7 hours ahead of UTC. The two timestamps with offsets above represent the exact same instant.

Avoid ambiguous strings such as `03/04/2026`, which mean April 3 or March 4 depending on locale. Prefer ISO 8601 and typed driver parameters.

**Note:** `TIMESTAMP WITHOUT TIME ZONE` does not become UTC merely because an input string ends with `Z`. In PostgreSQL, casting into `timestamp without time zone` drops the zone info. Choose types and conversions explicitly.

## 5. Store an Instant or a Local Datetime?

**Store an instant when an event already occurred:** payment confirmed, request received, email sent, button clicked, or transaction recorded. This is a concrete point on the timeline.

**Store a local datetime when meaning is tied to a local wall clock:** store opens at 09:00, class starts at 07:30, appointment at 10:00 at a venue, or recurring job running at 08:00 local time.

For future appointments, you may need to store:
- The local date/time selected by the user.
- The venue's time zone ID.
- The resolved instant under current rules (if precomputed).
- A policy for when timezone rules change.

If you store only the instant, a legal timezone change can shift the displayed local clock hour away from what the user scheduled. If you store only local time without a zone, you cannot determine a unique instant.

## 6. Daylight Saving Time (DST)

Some regions adjust clocks seasonally. When Daylight Saving Time begins, clocks may jump from 01:59:59 to 03:00:00, making 02:00–02:59 **nonexistent**. When DST ends, clocks fall back, making an hour occur **twice**.

```text
DST begins:
01:59:59 -> 03:00:00
02:30 does not exist

DST ends:
01:59:59 -> 01:00:00
01:30 occurs twice
```

Two edge cases arise:

- **Nonexistent local time:** the local wall time entered by the user does not exist on that date.
- **Ambiguous local time:** the same local datetime corresponds to two distinct instants.

When accepting schedules, applications need an explicit policy: reject nonexistent times; adjust per documented rules; or require the user to disambiguate occurrence/offset during overlaps. Never let silent parsing decide an important appointment without knowing your DBMS's policy.

Vietnam currently has no seasonal DST transitions under existing rules, yet systems serving users across regions must still handle this distinction.

## 7. IANA Timezones and Vendor Timezone Names

Many systems use the IANA Time Zone Database (`tzdb`) with names like `Asia/Ho_Chi_Minh` and `America/Los_Angeles`. Some DBMSs use OS- or vendor-specific names:

- SQL Server on Windows commonly uses Windows timezone names such as `SE Asia Standard Time`.
- Oracle maintains its own timezone region list.
- PostgreSQL uses IANA names when built/configured with `tzdata`.
- MySQL requires loaded timezone tables to resolve named zones.
- SQLite's built-in date/time functions do not ship a full IANA zone database for arbitrary region queries.

Never assume `Asia/Ho_Chi_Minh` works verbatim in every DBMS. Cross-database systems can maintain a mapping between canonical product zone IDs and target-DBMS zone names.

`tzdata` updates can change future conversions. Long-horizon scheduling systems need update and recomputation policies aligned with business requirements.

## 8. PostgreSQL: Date and Time Types

PostgreSQL supports:

| Type | Meaning |
| --- | --- |
| `date` | Calendar date |
| `time` / `time without time zone` | Time of day, no zone |
| `time with time zone` (`timetz`) | Time with offset; rarely suitable for long-term local schedules |
| `timestamp` / `timestamp without time zone` | Date + local wall time, no zone attached |
| `timestamptz` | Alias for `timestamp with time zone`; represents an instant |
| `interval` | Elapsed duration or calendar interval |

PostgreSQL timestamps support up to microsecond precision (6 fractional digits); lower precision can be declared, e.g., `timestamp(3)`.

### 8.1. TIMESTAMP WITHOUT TIME ZONE

```sql
CREATE TABLE local_appointments (
    appointment_id BIGINT PRIMARY KEY,
    local_start TIMESTAMP NOT NULL,
    zone_name TEXT NOT NULL
);
```

`local_start` stores only the wall-clock date and time. `zone_name` is separate metadata validated against the application's supported zone list.

Never name a `timestamp without time zone` column `created_at_utc` unless a strict convention enforces UTC on every write; that name misleads readers into thinking the column type tracks timezones.

### 8.2. TIMESTAMP WITH TIME ZONE

```sql
CREATE TABLE payment_events (
    payment_id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

PostgreSQL stores a normalized instant; **it does not retain the caller's original input timezone name**. On read, values display according to the session's `TimeZone` setting.

These two inputs represent the exact same instant:

```sql
SELECT
    TIMESTAMPTZ '2026-11-14 02:30:00+00',
    TIMESTAMPTZ '2026-11-14 09:30:00+07';
```

If you need to know which zone the user picked, store the zone ID separately. `timestamptz` alone cannot distinguish `Asia/Ho_Chi_Minh` from another zone sharing the same offset.

## 9. PostgreSQL: AT TIME ZONE

`AT TIME ZONE` converts in two directions depending on the input type.

### 9.1. Local Timestamp to Instant

```sql
SELECT
    TIMESTAMP '2026-11-14 09:30:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh' AS instant_value;
```

Meaning: interpret 09:30 as wall time in `Asia/Ho_Chi_Minh`, and determine the corresponding instant. The result is `timestamptz`.

### 9.2. Instant to Local Timestamp

```sql
SELECT
    TIMESTAMPTZ '2026-11-14 02:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_value;
```

The result is `timestamp without time zone` representing wall-clock time in that zone.

| Left-Side Type | Result | Meaning |
| --- | --- | --- |
| `timestamp without time zone` | `timestamptz` | Interprets local time in the zone to produce an instant |
| `timestamptz` | `timestamp without time zone` | Displays the instant in that zone's local wall clock |

Never reverse these two meanings in your head. One attaches a zone to a local datetime; the other projects an instant onto a local wall clock.

## 10. PostgreSQL: Session TimeZone Affects Display

Check session setting:

```sql
SHOW TimeZone;
```

Change it:

```sql
SET TIME ZONE 'UTC';
SET TIME ZONE 'Asia/Ho_Chi_Minh';
```

Reading the same `timestamptz` under two sessions can display two different clock strings while the underlying instant remains unchanged.

```sql
SELECT TIMESTAMPTZ '2026-11-14 02:30:00+00' AS event_time;
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT TIMESTAMPTZ '2026-11-14 02:30:00+00' AS event_time;
```

For consistent APIs, enforce an explicit session timezone or format outputs with explicit offsets/UTC. Never let a connection pool return timestamps formatted according to uncontrolled session state.

## 11. PostgreSQL: CURRENT_TIMESTAMP, now(), and clock_timestamp()

Different "current time" functions:

| Function | Meaning |
| --- | --- |
| `CURRENT_TIMESTAMP` | Start time of the current transaction |
| `now()` | Synonym for transaction timestamp |
| `transaction_timestamp()` | Start time of the current transaction |
| `statement_timestamp()` | Start time of the current statement |
| `clock_timestamp()` | Actual wall clock at call time; can advance within the same statement |

Example:

```sql
BEGIN;

SELECT
    CURRENT_TIMESTAMP AS transaction_time,
    statement_timestamp() AS statement_time,
    clock_timestamp() AS wall_clock_time;

SELECT pg_sleep(1);

SELECT
    CURRENT_TIMESTAMP AS transaction_time,
    statement_timestamp() AS second_statement_time,
    clock_timestamp() AS later_wall_clock_time;

COMMIT;
```

Both `CURRENT_TIMESTAMP` calls inside the transaction return the same timestamp. `clock_timestamp()` advances because real time elapsed.

Choose according to need: transaction time for records created in the same unit of work; statement timestamp for per-statement markers; clock timestamp for live wall-clock reads. When measuring elapsed durations in applications, prefer monotonic clocks since system wall clocks can be adjusted.

## 12. PostgreSQL: Basic Addition and Subtraction

```sql
SELECT DATE '2026-11-14' + 7 AS next_week;
SELECT DATE '2026-11-14' - 3 AS three_days_before;

SELECT
    TIMESTAMP '2026-11-14 09:00:00'
    + INTERVAL '90 minutes' AS later_time;

SELECT
    TIMESTAMP '2026-11-14 10:30:00'
    - TIMESTAMP '2026-11-14 09:00:00' AS elapsed_interval;
```

Operations:

- `DATE + integer` → `DATE`.
- `DATE - integer` → `DATE`.
- `TIMESTAMP + INTERVAL` → `TIMESTAMP`.
- `TIMESTAMP - TIMESTAMP` → `INTERVAL`.

Subtracting two `timestamptz` instants yields the real elapsed duration between them. Subtracting two `timestamp without time zone` values computes only the difference between local wall-clock numbers; if they belong to different zones or cross a DST transition without zone info, the result may not reflect true elapsed time.

## 13. INTERVAL: A Calendar Day Differs From 24 Hours

PostgreSQL `interval` stores separate month, day, and time components:

```sql
SELECT
    INTERVAL '1 year 2 months 3 days 04:05:06',
    INTERVAL '90 minutes',
    INTERVAL '24 hours';
```

In regions with DST, a calendar day does not always last exactly 24 real hours. On `timestamptz`, adding `INTERVAL '1 day'` preserves the same local clock hour on the next day; adding `INTERVAL '24 hours'` adds 24 elapsed hours. The two results diverge across DST transitions.

Illustrative example in a DST region:

```sql
SET TIME ZONE 'America/New_York';

SELECT
    TIMESTAMPTZ '2026-03-07 12:00:00 America/New_York'
        + INTERVAL '1 day' AS same_local_time_next_day,
    TIMESTAMPTZ '2026-03-07 12:00:00 America/New_York'
        + INTERVAL '24 hours' AS exactly_24_hours_later;
```

Test with real DST transition dates from your environment's `tzdata`; transition dates vary across regions and years. Vietnam currently has no DST, yet global systems must handle it.

## 14. Calendar Intervals vs. Real Durations

Two distinct requirements:

- "What date is 1 month after January 31?" is calendar arithmetic. The next month has no 31st day, so the DBMS applies month-end clamping rules.
- "Exactly 30 × 24 hours after this instant" is a fixed duration independent of month length or calendar boundaries.

Example:

```sql
-- PostgreSQL: calendar month addition
SELECT DATE '2024-01-31' + INTERVAL '1 month';

-- Fixed 720-hour duration
SELECT TIMESTAMPTZ '2024-01-31 09:00:00+00'
       + INTERVAL '720 hours';
```

Never substitute 30 days for `1 month` when business rules specify monthly terms. A contract expiring "at the end of next month" differs from a subscription lasting "30 days after activation."

## 15. EXTRACT and DATE_PART

Use `EXTRACT` to pull date/time components:

```sql
SELECT
    EXTRACT(YEAR FROM TIMESTAMP '2026-11-14 09:30:45') AS year_part,
    EXTRACT(MONTH FROM TIMESTAMP '2026-11-14 09:30:45') AS month_part,
    EXTRACT(DAY FROM TIMESTAMP '2026-11-14 09:30:45') AS day_part,
    EXTRACT(HOUR FROM TIMESTAMP '2026-11-14 09:30:45') AS hour_part,
    EXTRACT(MINUTE FROM TIMESTAMP '2026-11-14 09:30:45') AS minute_part,
    EXTRACT(SECOND FROM TIMESTAMP '2026-11-14 09:30:45') AS second_part;
```

`date_part('field', source)` is a PostgreSQL convenience function returning floating-point numbers. You can extract epoch seconds for an elapsed interval:

```sql
SELECT EXTRACT(
    EPOCH FROM (
        TIMESTAMPTZ '2026-11-14 03:00:00+00'
        - TIMESTAMPTZ '2026-11-14 02:30:00+00'
    )
) AS elapsed_seconds;
```

Result: 1800 seconds. Never treat the month component of a calendar interval as a fixed number of seconds; month lengths vary.

## 16. Age, Months, and Days

There is no single universal definition of "years between two dates":

- Dividing days by 365 is only an approximation.
- Dividing by 365.25 is also an approximation, not exact calendar age.
- Calendar age depends on birth month/day and reference date.
- Completed months differ from month boundaries crossed.

PostgreSQL `age()` returns a calendar-style interval:

```sql
SELECT age(
    DATE '2026-11-14',
    DATE '2000-11-20'
) AS calendar_age;
```

For elapsed calendar days, subtract `DATE` values:

```sql
SELECT DATE '2026-11-14' - DATE '2026-11-01' AS day_count;
```

For elapsed hours or minutes, subtract two instants and extract epoch/appropriate units. Always state explicitly whether you mean **calendar days**, **completed months**, or **actual elapsed time**.

## 17. Start of Month and End of Month

PostgreSQL uses `date_trunc`:

```sql
SELECT date_trunc(
    'month',
    TIMESTAMP '2026-11-14 09:30:00'
) AS month_start;
```

First day of next month:

```sql
SELECT
    (date_trunc('month', DATE '2026-11-14')
     + INTERVAL '1 month')::date AS next_month_start;
```

Last day of the month:

```sql
SELECT
    (date_trunc('month', DATE '2026-11-14')
     + INTERVAL '1 month'
     - INTERVAL '1 day')::date AS month_end;
```

When computing for timezone-aware timestamps, decide which timezone defines the start of the month before converting to an instant.

## 18. Filtering Timestamps by Day: Half-Open Intervals

A common pattern:

```sql
WHERE created_at::date = DATE '2026-11-14'
```

Casting the column can prevent a B-tree index on `created_at` from being used directly, depending on DBMS and expression indexes.

A better approach is a **half-open interval**:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+00'
```

The lower bound is inclusive; the upper bound is exclusive. This works regardless of whether timestamps have second, millisecond, or microsecond precision.

Never use `BETWEEN start AND '23:59:59'` for an entire day; values like `23:59:59.500000` get dropped. Adjacent `[start, next_start)` intervals tile seamlessly with zero overlap or gaps.

## 19. Filtering a Local Day in PostgreSQL

Suppose `created_at` is `timestamptz`, and a report needs all events on November 14, 2026 in `Asia/Ho_Chi_Minh`. Compute two consecutive local midnight boundaries and convert each to an instant:

```sql
WITH bounds AS (
    SELECT
        (DATE '2026-11-14'::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS start_at,
        ((DATE '2026-11-14' + 1)::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS end_at
)
SELECT e.*
FROM app.events AS e
CROSS JOIN bounds AS b
WHERE e.created_at >= b.start_at
  AND e.created_at <  b.end_at;
```

Key points:

- `DATE + 1` advances one calendar day.
- Both local midnights convert independently to `timestamptz`.
- In DST regions, the instant span of one local calendar day may be 23 or 25 hours.
- Never add a fixed 24 hours to the start-of-day instant when querying a full local calendar day in a DST zone.

Keeping the predicate as a plain range on the column preserves index eligibility.

## 20. Sargability and Time Indexes

For large event tables:

```sql
CREATE INDEX ix_events_created_at
ON app.events(created_at);
```

A range query:

```sql
SELECT event_id, created_at
FROM app.events
WHERE created_at >= $1
  AND created_at < $2
ORDER BY created_at;
```

can use an index range scan depending on selectivity and plan cost. Casting the column inside `WHERE` can block direct index usage. If querying by derived local date is frequent, consider expression indexes or a well-defined local date column.

Do not assume an index is always chosen: if the time window covers most of the table, a sequential scan may be cheaper. Run `EXPLAIN` on representative data.

## 21. SLAs and Processing Time

An SLA may define:

- Real elapsed time between intake and resolution.
- Business hours only, excluding weekends and holidays.
- Customer local business hours.
- A 2-calendar-day deadline.
- A 48-real-hour deadline.

These are distinct rules.

Elapsed duration:

```sql
SELECT
    EXTRACT(EPOCH FROM (finished_at - started_at))
        AS elapsed_seconds
FROM app.jobs;
```

For business-hours SLAs, subtracting two timestamps is insufficient. You need working schedules, weekends, timezones, shifts, and holiday calendars—often modeled with `calendar`/`business_hours` tables and interval intersections.

Never use `DATEDIFF(day, start, end)` or `DATE` subtraction to measure second-level SLAs requiring exact elapsed time.

## 22. Recurring Schedules: Store Local Time and Zone ID

A schedule like "every day at 08:30 in Paris" must not store only the first run's instant. Suggested structure:

```sql
CREATE TABLE scheduled_jobs (
    job_id BIGINT PRIMARY KEY,
    local_time TIME NOT NULL,
    zone_name TEXT NOT NULL,
    start_date DATE NOT NULL,
    recurrence_rule TEXT NOT NULL
);
```

`recurrence_rule` can be normalized into weekday columns, periods, or schedule expressions per product design. Do not invent a free-form scheduling language when fixed options suffice.

When a scheduled day arrives:

1. Determine the local calendar date from the schedule.
2. Combine local date with `local_time`.
3. Resolve in `zone_name`.
4. Handle nonexistent/ambiguous times per policy.
5. Produce the run instant.
6. Track execution state / idempotency keys to avoid duplicate runs.

If the user changes zones or regional rules change, the system must decide whether to preserve the local wall-clock hour or keep the previously resolved instant.

## 23. MySQL/MariaDB: DATE, TIME, DATETIME, and TIMESTAMP

Common types:

| Type | Meaning |
| --- | --- |
| `DATE` | Calendar date |
| `TIME` | Time of day or duration-like value; may be negative or exceed 24h within type limits |
| `DATETIME` | Date and time without automatic session-timezone conversion |
| `TIMESTAMP` | Converts between session timezone and UTC on write/read per MySQL semantics |
| `YEAR` | Dedicated year type, less common in general models |

`DATETIME` suits local datetimes whose wall-clock digits must stay unchanged. `TIMESTAMP` is commonly used for instants, though you must manage session timezones and version-dependent value ranges (such as the 2038 limit in older implementations).

MySQL/MariaDB support fractional seconds up to microseconds (precision up to 6) for temporal types.

### 23.1. Session Time Zone

```sql
SELECT @@session.time_zone, @@global.time_zone;
SET time_zone = '+00:00';
```

`TIMESTAMP` converts via the session timezone on read/write; `DATETIME` does not. Hence two columns displaying identical strings in one session still carry different semantics.

### 23.2. Conversions and Arithmetic

Common functions:

- `UTC_TIMESTAMP()`: current UTC instant.
- `NOW()` / `CURRENT_TIMESTAMP`: current time in the session timezone.
- `CONVERT_TZ(dt, from_tz, to_tz)`: converts datetimes between zones.
- `DATE_ADD` / `DATE_SUB`: adds/subtracts calendar intervals.
- `TIMESTAMPDIFF(unit, start, end)`: integer difference in the specified unit.
- `DATEDIFF(date1, date2)`: day difference ignoring time-of-day parts.

```sql
SELECT
    UTC_TIMESTAMP() AS utc_now,
    NOW() AS session_now,
    CONVERT_TZ(
        '2026-11-14 02:30:00',
        '+00:00',
        '+07:00'
    ) AS vietnam_local;

SELECT TIMESTAMPDIFF(
    MINUTE,
    '2026-11-14 09:00:00',
    '2026-11-14 10:30:00'
) AS elapsed_minutes;

SELECT DATEDIFF(
    '2026-11-15 01:00:00',
    '2026-11-14 23:00:00'
) AS calendar_day_difference;
```

With named zones like `Asia/Ho_Chi_Minh`, MySQL's timezone tables must be populated and updated; otherwise `CONVERT_TZ` returns `NULL`. `TIMESTAMPDIFF` returns a truncated integer count of full units. MariaDB provides similar features—verify version and engine behavior.

## 24. SQL Server: Date and Time Types

SQL Server offers:

| Type | Meaning |
| --- | --- |
| `date` | Calendar date |
| `time(n)` | Time of day |
| `datetime2(n)` | Date + time, no offset |
| `datetimeoffset(n)` | Date + time with offset |
| `datetime` | Legacy type with coarser precision and rounding quirks |
| `smalldatetime` | Legacy type with minute precision |

For new applications, prefer `date`, `time`, `datetime2`, or `datetimeoffset` over legacy `datetime` where appropriate.

`datetimeoffset` stores the numeric offset alongside the date/time to identify an instant, yet **does not store the geographic zone name** such as `America/New_York`. Store the zone ID separately when future local-schedule rules are required.

### 24.1. Current Time Functions

```sql
SELECT
    GETDATE() AS server_local_datetime,
    SYSDATETIME() AS high_precision_local_datetime,
    SYSDATETIMEOFFSET() AS server_datetime_with_offset,
    GETUTCDATE() AS utc_datetime,
    SYSUTCDATETIME() AS high_precision_utc;
```

Local functions depend on the server environment; UTC functions return UTC instants. Choose based on reference frame and required precision.

### 24.2. AT TIME ZONE

SQL Server uses Windows timezone names:

```sql
DECLARE @localTime datetime2 = '2026-11-14T09:30:00';

SELECT
    @localTime AT TIME ZONE 'SE Asia Standard Time'
        AS vietnam_datetimeoffset;
```

An offset-aware instant can convert to another zone:

```sql
DECLARE @event datetimeoffset =
    '2026-11-14T02:30:00+00:00';

SELECT
    @event AT TIME ZONE 'SE Asia Standard Time'
        AS local_event;
```

Query available zone names:

```sql
SELECT name, current_utc_offset, is_currently_dst
FROM sys.time_zone_info;
```

Windows names do not necessarily match IANA IDs. `AT TIME ZONE` applies zone rules, including SQL Server's handling of missing/ambiguous DST intervals. Test critical schedules around DST transition dates.

## 25. SQL Server: DATEADD, DATEDIFF, and DATEDIFF_BIG

Adding time:

```sql
SELECT DATEADD(day, 7, CAST('2026-11-14' AS date)) AS next_week;

SELECT DATEADD(month, 1, CAST('2024-01-31' AS date))
    AS next_month;
```

Measuring differences:

```sql
SELECT DATEDIFF(
    minute,
    '2026-11-14T09:00:00',
    '2026-11-14T10:30:00'
) AS minute_boundaries;

SELECT DATEDIFF_BIG(
    second,
    '2026-11-14T09:00:00',
    '2026-11-14T10:30:00'
) AS second_boundaries;
```

**`DATEDIFF` counts unit boundaries crossed**, not exact elapsed duration with fractional truncation. Two timestamps separated by a fraction of a second across a minute boundary return 1 minute.

`DATEDIFF_BIG` widens the integer return range without changing boundary-counting semantics. Pick a sufficiently fine unit and precision if exact elapsed duration is needed.

## 26. Oracle: DATE, TIMESTAMP, and Timezones

Oracle has a notorious gotcha: its `DATE` type **stores year, month, day, hour, minute, and second**, not just a calendar date.

| Type | Meaning |
| --- | --- |
| `DATE` | Date and time to the second, no timezone |
| `TIMESTAMP(p)` | Date and time with fractional seconds |
| `TIMESTAMP WITH TIME ZONE` | Timestamp with offset or timezone region |
| `TIMESTAMP WITH LOCAL TIME ZONE` | Normalized on storage and displayed in session timezone |
| `INTERVAL YEAR TO MONTH` | Year/month interval |
| `INTERVAL DAY TO SECOND` | Day/hour/minute/second interval |

Example:

```sql
CREATE TABLE events (
    event_id NUMBER PRIMARY KEY,
    event_date DATE NOT NULL,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

If using Oracle `DATE` for pure calendar dates like birth dates, enforce midnight (00:00:00) via application conventions or constraints. Never assume Oracle `DATE` holds no time component.

### 26.1. Current Time Functions

```sql
SELECT
    SYSDATE,
    SYSTIMESTAMP,
    CURRENT_DATE,
    CURRENT_TIMESTAMP,
    LOCALTIMESTAMP,
    DBTIMEZONE,
    SESSIONTIMEZONE
FROM dual;
```

Overview:

- `SYSDATE`: database server OS date/time as `DATE`.
- `SYSTIMESTAMP`: timestamp with fractional seconds and server timezone.
- `CURRENT_DATE`: date/time in session timezone as `DATE`.
- `CURRENT_TIMESTAMP`: timestamp in session timezone.
- `LOCALTIMESTAMP`: local timestamp in session timezone without zone attached.
- `DBTIMEZONE`: database timezone.
- `SESSIONTIMEZONE`: session timezone.

Do not assume these functions return the same value across all sessions.

### 26.2. FROM_TZ, AT TIME ZONE, and INTERVAL

```sql
SELECT FROM_TZ(
    TIMESTAMP '2026-11-14 09:30:00',
    'Asia/Ho_Chi_Minh'
) AS zoned_value
FROM dual;

SELECT
    FROM_TZ(
        TIMESTAMP '2026-11-14 02:30:00',
        '+00:00'
    ) AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_value
FROM dual;
```

Oracle adds days directly to `DATE`:

```sql
SELECT
    DATE '2026-11-14' + 7 AS next_week,
    DATE '2026-11-14' - DATE '2026-11-01' AS days_between
FROM dual;
```

With `TIMESTAMP` and `INTERVAL`:

```sql
SELECT
    TIMESTAMP '2026-11-14 09:00:00'
        + INTERVAL '90' MINUTE AS later_time,
    NUMTODSINTERVAL(90, 'MINUTE') AS ninety_minutes,
    NUMTOYMINTERVAL(2, 'MONTH') AS two_months
FROM dual;
```

`ADD_MONTHS` applies Oracle's month-end rules; `MONTHS_BETWEEN` has its own semantics and can return fractional months. Do not treat it as "completed whole months" if business logic defines something different.

## 27. SQLite: No Dedicated Native Date/Time Type

SQLite uses core storage classes `NULL`, `INTEGER`, `REAL`, `TEXT`, and `BLOB`. Dates and times typically use one of three representations:

1. **TEXT:** ISO 8601 strings, e.g., `2026-11-14 09:30:00`.
2. **REAL:** Julian day numbers.
3. **INTEGER:** Unix epoch, commonly in seconds.

Example:

```sql
CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    occurred_at TEXT NOT NULL
);

CREATE TABLE event_epochs (
    event_id INTEGER PRIMARY KEY,
    occurred_at_epoch INTEGER NOT NULL
);
```

Keep one consistent representation per column. Never mix local text, UTC text, Unix seconds, and Unix milliseconds without explicit unit metadata.

### 27.1. Date/Time Functions

| Function | Result |
| --- | --- |
| `date(...)` | Date as `YYYY-MM-DD` |
| `time(...)` | Time as `HH:MM:SS` |
| `datetime(...)` | Date + time as text |
| `julianday(...)` | Floating-point Julian day |
| `unixepoch(...)` | Unix timestamp in seconds |
| `strftime(format, ...)` | Formatted string / extracted components |

```sql
SELECT
    date('2026-11-14') AS date_value,
    time('2026-11-14 09:30:00') AS time_value,
    datetime('2026-11-14 09:30:00', '+90 minutes')
        AS later_time,
    unixepoch('2026-11-14 09:30:00') AS epoch_seconds;

SELECT
    julianday('2026-11-14')
    - julianday('2026-11-01') AS day_difference;
```

`julianday` returns floating-point days. For high-precision durations, prefer integer epochs in an explicit unit and guard against overflow and precision loss.

### 27.2. Timezones and Limits

SQLite supports modifiers such as `utc`, `localtime`, `unixepoch`, and offsets in strings. However, built-in functions are **not a full IANA timezone engine** for arbitrary region conversions.

- `localtime` depends on the host OS's local timezone where SQLite runs.
- Offsets in strings can be parsed during conversion.
- Do not expect PostgreSQL's `AT TIME ZONE 'Asia/Ho_Chi_Minh'` syntax.
- For regional schedules, DST, and historical rules, use an application-layer timezone library or a controlled extension.

## 28. Quick Cross-DBMS Comparison

| Topic | PostgreSQL | SQL Server | Oracle | MySQL/MariaDB | SQLite |
| --- | --- | --- | --- | --- | --- |
| Calendar date | `date` | `date` | `DATE` (includes time to second) | `DATE` | `TEXT`/`INTEGER`/`REAL` |
| Time of day | `time` | `time` | `TIMESTAMP`/`DATE` per design | `TIME` (also duration) | `TEXT`/representation |
| Local datetime | `timestamp` | `datetime2` | `TIMESTAMP` or `DATE` | `DATETIME` | `TEXT`/representation |
| Instant with offset | `timestamptz` | `datetimeoffset` | `TIMESTAMP WITH TIME ZONE` | `TIMESTAMP` via session timezone | Usually UTC text/epoch |
| Session timezone | `TimeZone` | Per type and `AT TIME ZONE` | `SESSIONTIMEZONE` | `time_zone` | No equivalent |
| Add interval | `INTERVAL` | `DATEADD` | `INTERVAL`/`DATE` arithmetic | `DATE_ADD` | Modifiers |
| Difference | Subtraction, `EXTRACT EPOCH` | `DATEDIFF[_BIG]` | Subtraction, interval, `MONTHS_BETWEEN` | `TIMESTAMPDIFF`, `DATEDIFF` | `julianday`, `unixepoch` |

This table compares concepts and common functions; it does not imply identical syntax or edge-case equivalence. Versions, session settings, and timezone databases all influence results.

## 29. DATEDIFF Does Not Share Semantics Across DBMSs

Identical function names do not produce identical results:

- SQL Server `DATEDIFF` counts unit boundaries crossed.
- MySQL `DATEDIFF` drops time parts and computes day differences; `TIMESTAMPDIFF` takes an explicit unit and returns an integer.
- PostgreSQL commonly uses subtraction, `age()`, and `EXTRACT`.
- Oracle `DATE` subtraction returns numeric days; timestamps use intervals and `MONTHS_BETWEEN`.
- SQLite uses `julianday()`/`unixepoch()`.

Consider two timestamps just 0.2 seconds apart across midnight:

```text
2026-11-14 23:59:59.900
2026-11-15 00:00:00.100
```

Elapsed time is 0.2 seconds, yet the calendar date changed. A boundary-counting function returns 1. When porting DBMSs, port the **business definition**, not merely the function name.

## 30. Precision, Rounding, and Clocks

Temporal types support varying precisions:

- PostgreSQL timestamps support up to microseconds.
- SQL Server `datetime2` supports up to 7 fractional second digits (100ns).
- Oracle `TIMESTAMP` supports fractional seconds up to declared precision.
- MySQL/MariaDB temporal types support up to 6 fractional digits.
- SQLite depends on representation and functions.

Sources may send nanoseconds while columns store milliseconds; drivers may round or truncate fractional parts; clocks across servers can drift. Two distinct events can share identical timestamps.

If unique event ordering is needed, never rely solely on timestamps; add an ID, sequence, log offset, or tie-breaker. Timestamps alone do not guarantee strict global commit order across machines.

## 31. Display Formatting Differs From Storage

PostgreSQL:

```sql
SELECT to_char(
    TIMESTAMP '2026-11-14 09:30:00',
    'DD/MM/YYYY HH24:MI:SS'
);
```

`to_char` produces a display string. Never store formatted strings as your primary temporal column if you still need comparisons, arithmetic, and indexing.

Other DBMSs provide their own formatters: SQL Server `FORMAT`, Oracle `TO_CHAR`, MySQL `DATE_FORMAT`, SQLite `strftime`. Rules:

- Store using proper temporal types/representations.
- Pass typed parameters via drivers.
- Format only at the presentation layer or reporting boundary.
- Never parse ambiguous locale-dependent date strings.
- Use ISO 8601 when exchanging data between systems.

## 32. NULL in Temporal Data

`NULL` can mean unknown timestamp, not applicable, unconfirmed, ongoing, or missing upstream data. Never substitute sentinel dates like `1970-01-01` or `1900-01-01` without an explicit business contract; sentinels risk being mistaken for real events.

Example of an ongoing interval:

```sql
CREATE TABLE subscriptions (
    subscription_id BIGINT PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);
```

`ended_at IS NULL` means no end time has occurred yet under the contract. To filter subscriptions active at a reference instant:

```sql
started_at <= :as_of
AND (ended_at IS NULL OR ended_at > :as_of)
```

Define clearly whether interval endpoints are inclusive or exclusive.

## 33. Overlapping Time Intervals

For half-open intervals `[start, end)`, two intervals A and B overlap if and only if:

```text
A.start < B.end
AND
B.start < A.end
```

SQL:

```sql
SELECT a.booking_id, b.booking_id
FROM bookings AS a
JOIN bookings AS b
  ON a.booking_id < b.booking_id
 AND a.start_at < b.end_at
 AND b.start_at < a.end_at;
```

A booking ending at 10:00 and the next starting at exactly 10:00 do not overlap. PostgreSQL supports range types and exclusion constraints to enforce non-overlap rules directly. Relying solely on a pre-`INSERT` `SELECT` check introduces a race condition under concurrent transactions; use proper constraints, locks, or isolation levels.

## 34. Business Hours and Holidays

"Resolve within 8 business hours" differs from "resolve within 8 continuous hours." For example, working hours:

- Monday–Friday.
- 08:30–12:00 and 13:00–17:30.
- Excluding public holidays.
- In the support team's local timezone.

This often requires `business_calendars`, `business_calendar_days`, `business_hours`, and `holidays` tables. SLA calculation intersects the event interval with active working intervals and sums the overlapping durations. Plain timestamp subtraction counts nights, weekends, and break hours.

When calendar rules are complex, encapsulate logic in a thoroughly tested service/domain layer or dedicated function rather than cramming brittle arithmetic into an unreadable one-liner.

## 35. PostgreSQL Practice Schema

Create a practice schema `sql405` to test instants, local schedules, and durations. Run only in a test database:

```sql
CREATE SCHEMA sql405;

CREATE TABLE sql405.event_log (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    source_zone TEXT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_sql405_event_log_occurred
ON sql405.event_log(occurred_at);

CREATE TABLE sql405.appointments (
    appointment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    local_start TIMESTAMP NOT NULL,
    zone_name TEXT NOT NULL,
    resolved_start TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'SCHEDULED'
        CHECK (status IN ('SCHEDULED', 'CANCELLED', 'DONE'))
);

CREATE TABLE sql405.job_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    CHECK (finished_at IS NULL OR finished_at >= started_at)
);
```

Meaning:

- `event_log.occurred_at`: instant of the event.
- `source_zone`: origin zone if tracking where the event occurred is needed.
- `received_at`: timestamp when the database recorded the row.
- `appointments.local_start` + `zone_name`: intended local wall-clock time.
- `resolved_start`: resolved instant per zone and policy.
- `job_runs.started_at`/`finished_at`: start/end bounds; `NULL` `finished_at` means the job is still running.

Production systems may also track a canonical timezone table, DST resolution status, `tzdata` version, and idempotency keys.

## 36. Inserting and Converting Sample Data

### 36.1. Recording an Instant

```sql
INSERT INTO sql405.event_log (
    event_type, occurred_at, source_zone
)
VALUES (
    'PAYMENT_CONFIRMED',
    TIMESTAMPTZ '2026-11-14 09:30:00+07',
    'Asia/Ho_Chi_Minh'
)
RETURNING event_id, occurred_at;
```

The stored value is an instant. `source_zone` is extra business metadata; PostgreSQL does not retain or infer it from `timestamptz`.

### 36.2. Comparing Identical Instants

```sql
SELECT
    TIMESTAMPTZ '2026-11-14 09:30:00+07'
    =
    TIMESTAMPTZ '2026-11-14 02:30:00+00'
    AS same_instant;
```

Result: `TRUE`.

### 36.3. Saving a Local Appointment

```sql
INSERT INTO sql405.appointments (
    local_start, zone_name, resolved_start
)
VALUES (
    TIMESTAMP '2026-11-15 10:00:00',
    'Asia/Ho_Chi_Minh',
    TIMESTAMP '2026-11-15 10:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
RETURNING *;
```

`local_start` preserves the intent "10:00 local time"; `resolved_start` stores the instant for that zone. In DST regions, check for ambiguous or nonexistent local times before writing per application policy.

### 36.4. Computing Job Duration

```sql
INSERT INTO sql405.job_runs (started_at, finished_at)
VALUES (
    TIMESTAMPTZ '2026-11-14 02:00:00+00',
    TIMESTAMPTZ '2026-11-14 02:03:45+00'
);

SELECT
    run_id,
    finished_at - started_at AS elapsed_interval,
    EXTRACT(EPOCH FROM (finished_at - started_at))
        AS elapsed_seconds
FROM sql405.job_runs;
```

Expected: 225 seconds. If a job is still running (`finished_at` is `NULL`), do not report a completed duration; you may measure elapsed time up to a reference clock via `COALESCE(finished_at, clock_timestamp())` per reporting contract.

## 37. Reporting by Local Day and Indexing

Querying events on November 14, 2026 in Vietnam:

```sql
WITH bounds AS (
    SELECT
        (DATE '2026-11-14'::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS start_at,
        ((DATE '2026-11-14' + 1)::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS end_at
)
SELECT e.event_id, e.event_type, e.occurred_at
FROM sql405.event_log AS e
CROSS JOIN bounds AS b
WHERE e.occurred_at >= b.start_at
  AND e.occurred_at < b.end_at
ORDER BY e.occurred_at;
```

This filters directly on `occurred_at`, keeping range index scans eligible. Inspect the execution plan:

```sql
EXPLAIN (ANALYZE, BUFFERS)
WITH bounds AS (
    SELECT
        (DATE '2026-11-14'::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS start_at,
        ((DATE '2026-11-14' + 1)::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS end_at
)
SELECT event_id
FROM sql405.event_log AS e
CROSS JOIN bounds AS b
WHERE e.occurred_at >= b.start_at
  AND e.occurred_at < b.end_at;
```

Because the lab table has few rows, the planner may pick a sequential scan. That does not mean the index is useless; test with realistic data volume and selectivity.

## 38. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Storing instants in timezone-naive `timestamp` without convention | Ambiguous which zone values belong to | Use instant types or enforce explicit UTC |
| Storing offsets instead of zone IDs for recurring schedules | Misses future DST transitions | Store zone ID and local schedule |
| Assuming one day equals 24 hours | Drifts across DST transitions | Distinguish calendar days from elapsed durations |
| Assuming one month equals 30 days | Wrong monthly contract deadlines | Use calendar month arithmetic |
| Using `BETWEEN` with end-of-day `23:59:59` | Misses sub-second timestamps | Use half-open intervals |
| Casting timestamp columns in `WHERE` | Can prevent direct index usage | Compute bounds first, filter raw column |
| Using `DATEDIFF` to measure elapsed time | Counts boundaries per DBMS semantics | Subtract instants or compute exact duration |
| Treating Oracle `DATE` as date-only | Time portion can still exist | Enforce midnight or choose another model |
| Treating MySQL `DATETIME` as an instant | Does not convert across session timezones | Use `TIMESTAMP` or explicit UTC convention |
| Mixing `TEXT`/epoch seconds/epoch ms in SQLite | Unit calculation bugs | Enforce one consistent representation |
| Storing only `timestamptz` when user's zone is needed | Cannot recover original zone | Store zone ID separately |
| Using timestamps as unique keys | Collisions or wrong ordering | Use IDs, sequences, or tie-breakers |
| Using plain subtraction for business-hours SLAs | Counts nights and weekends | Model calendars and working hours |

## 39. Testing Dates, Times, and Timezones

A test suite should cover:

1. Year-end rollover to new year.
2. Month-end dates and leap-year February.
3. Adding one month to the 29th, 30th, and 31st.
4. Exact midnight timestamps.
5. Two events with identical timestamps.
6. DST start and end dates.
7. Nonexistent and ambiguous local wall times.
8. Half-hour/quarter-hour offsets like `+05:30`.
9. Identical instants formatted with two different offsets.
10. Session timezone changes.
11. Long transactions using `CURRENT_TIMESTAMP`.
12. Fractional seconds across input and column precision.
13. `NULL` start/end values.
14. Equal, adjacent, and overlapping intervals.
15. Holidays and working hours per zone.
16. `tzdata` updates altering future schedules.
17. Driver serialization/deserialization of temporal types.
18. Cross-DBMS migrations preserving zones and precision.

In particular, test real DST transition dates for target zones using an up-to-date timezone database and log the zone ID and `tzdata` version when outcomes depend on those rules.

## 40. Practice Exercises

### Exercise 1 — Classifying Temporal Data

Choose `DATE`, `TIME`, local timestamp, or instant for: date of birth; store opening at 08:00; payment confirmation time; appointment at 09:30 at a specific venue; 12-minute job duration. Explain why a single timestamp column cannot represent all of them well.

### Exercise 2 — Equivalent Instants

Do `2026-11-14 09:30:00+07` and `2026-11-14 02:30:00+00` represent the same instant? Write the PostgreSQL comparison.

### Exercise 3 — AT TIME ZONE

Explain the result types of:

```sql
TIMESTAMP '2026-11-14 09:30:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'

TIMESTAMPTZ '2026-11-14 02:30:00+00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
```

### Exercise 4 — Current Timestamps

Inside a PostgreSQL transaction with two `SELECT`s separated by 5 seconds, compare `CURRENT_TIMESTAMP`, `statement_timestamp()`, and `clock_timestamp()`. Which stays constant throughout the transaction?

### Exercise 5 — Durations vs. Calendar Intervals

Why can adding `INTERVAL '1 day'` differ from `INTERVAL '24 hours'` on a `timestamptz` in a DST zone?

### Exercise 6 — Calendar Months

Does adding 1 month to `2024-01-31` become `2024-02-30`? Why are month-end clamping rules needed?

### Exercise 7 — Filtering a UTC Day

Write a condition matching all events on `2026-11-14` using a half-open interval. Why avoid `BETWEEN 00:00 AND 23:59:59`?

### Exercise 8 — Filtering a Local Day

Write a PostgreSQL query selecting events on `2026-11-14` in `Asia/Ho_Chi_Minh` using `occurred_at TIMESTAMPTZ`.

### Exercise 9 — Indexing

Why can `WHERE occurred_at::date = DATE '2026-11-14'` fail to use a timestamp index like a range predicate? Provide the alternative.

### Exercise 10 — Oracle DATE

Why is Oracle `DATE` not equivalent to PostgreSQL `DATE`? What convention is needed when using Oracle `DATE` for birth dates?

### Exercise 11 — SQL Server DATEDIFF

Why can two timestamps 0.2 seconds apart across midnight return `DATEDIFF(day, ...) = 1`?

### Exercise 12 — MySQL TIMESTAMP vs. DATETIME

Compare timezone conversions for `TIMESTAMP` and `DATETIME`. When should each be used?

### Exercise 13 — SQLite

Name the three SQLite date/time representations and write a day-difference expression using `julianday`.

### Exercise 14 — Recurring Schedules

A job runs daily at 08:30 New York local time. Which fields should be stored? Why is storing only the first run's UTC instant insufficient?

### Exercise 15 — Ambiguous DST Times

A user books an appointment at 01:30 on the day clocks fall back one hour. Why can two instants exist? What policy should the system enforce?

### Exercise 16 — Business-Hours SLA

An SLA is 8 business hours, Monday–Friday 08:30–17:30 with lunch break 12:00–13:00. Why is subtracting two timestamps insufficient? What data is required?

### Exercise 17 — Overlapping Intervals

Write the condition for two half-open intervals `[start, end)` overlapping. Why do two adjacent bookings not count as overlapping?

### Exercise 18 — Cross-DBMS Migration

When migrating PostgreSQL to SQL Server, list at least four areas to review regarding timestamp types, timezones, `DATEDIFF`, and precision.

## 41. Suggested Answers

**Exercise 1.** Birth date uses `DATE`; store opening uses `TIME` plus store zone; payment uses instant; appointment uses local datetime + zone ID (and optionally resolved instant); duration uses interval or standard units. Each carries distinct semantics.

**Exercise 2.** Yes, they are the same instant:

```sql
SELECT
    TIMESTAMPTZ '2026-11-14 09:30:00+07'
    =
    TIMESTAMPTZ '2026-11-14 02:30:00+00';
```

Result: `TRUE`.

**Exercise 3.** The first takes a zoneless timestamp, interprets it in `Asia/Ho_Chi_Minh`, and returns `timestamptz`. The second takes an instant and returns `timestamp without time zone` showing local wall time in that zone.

**Exercise 4.** `CURRENT_TIMESTAMP`/`now()` keeps transaction start time; `statement_timestamp()` changes per statement; `clock_timestamp()` reflects the live wall clock when called.

**Exercise 5.** A calendar day preserves local wall-clock hour on the next day, whereas 24 hours is a fixed elapsed duration. When DST creates a 23- or 25-hour day, the resulting instants differ.

**Exercise 6.** No. DBMSs apply calendar month-end rules, clamping to the target month's last valid day when the original day does not exist.

**Exercise 7.**

```sql
WHERE occurred_at >= TIMESTAMPTZ '2026-11-14 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-11-15 00:00:00+00'
```

Half-open intervals are precision-independent and never drop sub-second fractions.

**Exercise 8.**

```sql
WITH bounds AS (
    SELECT
        (DATE '2026-11-14'::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS start_at,
        ((DATE '2026-11-14' + 1)::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh') AS end_at
)
SELECT e.*
FROM app.events AS e
CROSS JOIN bounds AS b
WHERE e.occurred_at >= b.start_at
  AND e.occurred_at < b.end_at;
```

**Exercise 9.** Casting or calling functions on the column prevents direct B-tree index usage. Precompute `start` and `end` bounds and compare the raw column against them.

**Exercise 10.** Oracle `DATE` stores hours, minutes, and seconds; PostgreSQL `DATE` is calendar-date-only. For birth dates in Oracle, standardize on midnight and enforce via constraints or application logic.

**Exercise 11.** SQL Server `DATEDIFF` counts date boundaries crossed, not elapsed 24-hour periods. Crossing midnight increments the day boundary count by 1.

**Exercise 12.** MySQL `TIMESTAMP` converts via session timezone and UTC on storage/read; `DATETIME` keeps wall-clock digits without automatic session conversion. `TIMESTAMP` suits instants under controlled session policies; `DATETIME` suits local datetimes or explicit conventions.

**Exercise 13.** ISO 8601 `TEXT`, `REAL` Julian day, `INTEGER` Unix epoch. Example:

```sql
SELECT julianday('2026-11-14') - julianday('2026-11-01');
```

**Exercise 14.** Store `local_time` 08:30, zone ID `America/New_York`, recurrence rule, and start date; optionally cache the next resolved instant. The first instant cannot represent future runs once DST shifts.

**Exercise 15.** When clocks fall back, the same local time happens twice with different offsets. Prompt the user to choose the occurrence/offset or apply a clearly documented policy.

**Exercise 16.** Plain subtraction includes nights, weekends, and break hours. You need calendars, zones, workdays, shift windows, holidays, and rules for out-of-hours start/end times.

**Exercise 17.**

```sql
a.start_at < b.end_at
AND b.start_at < a.end_at
```

If A ends exactly when B begins, strict `<` fails, so adjacent intervals do not overlap.

**Exercise 18.** Review `timestamp` without/with timezone mapping to `datetime2`/`datetimeoffset`; IANA vs. Windows zone names; `AT TIME ZONE` semantics; `DATEDIFF` boundary counting; `datetime2` precision; driver offset binding; DST rules and session timezones.

## 42. Cleaning Up Practice Data

After finishing and confirming `sql405` holds only lesson objects, you can drop it in the test database:

```sql
-- PostgreSQL: run only in a confirmed lab/learning database.
DROP SCHEMA sql405 CASCADE;
```

This drops all tables, indexes, and dependent objects per PostgreSQL rules. Never run it against shared or production schemas without checking dependencies.

## 43. Conclusion

Sound temporal design starts by distinguishing **calendar dates, local wall times, instants, and durations**. Use `DATE` for calendar dates; `TIME` for time of day; appropriate timestamp types for local datetimes vs. instants; store zone IDs separately when regional rules matter; and use intervals or standard units for explicitly defined durations.

During calculations, distinguish **calendar days from 24 hours**, **calendar months from 30 days**, **unit boundaries crossed from elapsed time**, and **display strings from instants**. For daily queries, prefer half-open intervals `[start, next_start)`; for local-day reporting, convert both local calendar boundaries into instants in the target zone. This preserves exact semantics while keeping timestamp indexes sargable.

Each DBMS has its own types and functions: PostgreSQL `timestamptz`/`AT TIME ZONE`/`INTERVAL`; SQL Server `datetime2`/`datetimeoffset`/`DATEADD`/`DATEDIFF`; Oracle `DATE`/`TIMESTAMP WITH TIME ZONE`/`INTERVAL`; MySQL/MariaDB `DATETIME`/`TIMESTAMP`/`CONVERT_TZ`; SQLite `TEXT`/`REAL`/`INTEGER` and date functions. When migrating engines, preserve the **business definition** and test DST, precision, session timezones, month-end rules, and interval boundaries rather than merely swapping SQL function names.
