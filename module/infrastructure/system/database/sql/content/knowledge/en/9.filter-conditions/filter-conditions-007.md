# Filtering Date and Time Data with Time Ranges in SQL

When working with databases, you frequently need to answer questions such as: "Which orders were created on November 14?", "How many transactions occurred this month?", "Which events happened in the last 24 hours?", or "Which records fall between two timestamps?" All of these are **time-range filtering problems**.

Crucially, a time range has a **start boundary**, an **end boundary**, **rules on whether boundary instants are included or excluded**, and sometimes a **time zone**. Misunderstanding any of these factors can cause a query to miss records at the end of a day, double-count records across two periods, or pull in data from another day.

This lesson uses **PostgreSQL** to illustrate practical syntax while noting adjustments needed for MySQL, SQL Server, or SQLite. The main focus is writing `WHERE` conditions to **filter date/time ranges accurately and in an optimizer-friendly way**.

## 1. Time ranges: start, end, and inclusivity

A time range must clearly specify its boundaries:

| Mathematical notation | SQL condition | Meaning |
|---|---|---|
| `[start, end]` | `value >= start AND value <= end` | Includes both endpoints |
| `[start, end)` | `value >= start AND value < end` | Includes start, excludes end |
| `(start, end]` | `value > start AND value <= end` | Excludes start, includes end |
| `(start, end)` | `value > start AND value < end` | Excludes both endpoints |

Square brackets `[`/`]` mean **inclusive**, while parentheses `(`/`)` mean **exclusive**.

In many reporting queries, the best choice is the **half-open interval `[start, end)`**:

```sql
WHERE created_at >= :start_time
  AND created_at <  :end_time
```

The names `:start_time` and `:end_time` are **illustrative parameter placeholders**, not literal syntax accepted by every DBMS. In real applications, the API/driver replaces them with properly typed temporal parameters.

### Why is a half-open interval useful?

Suppose we split data into consecutive days:

```text
Nov 14                              Nov 15
00:00 -------------------- 00:00 -------------------- 00:00
       [Nov 14)                           [Nov 15)
       >= Nov 14 00:00                    >= Nov 15 00:00
       <  Nov 15 00:00                    <  Nov 16 00:00
```

With `[start, end)` partitioning, a record occurring at **exactly 00:00 on Nov 15** belongs solely to Nov 15 and is not counted in Nov 14. Two consecutive intervals **neither overlap nor leave a gap at the boundary**.

This rule also handles fractional seconds cleanly: there is no need to guess whether "end of day" is `23:59:59`, `23:59:59.999`, or `23:59:59.999999`.

## 2. Preparing the practice table

In PostgreSQL, create a table simulating an event log. Run these table-creation and insert statements once in a **practice database**.

```sql
CREATE TABLE lesson120_events (
    event_id INTEGER PRIMARY KEY,
    event_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ,
    due_on DATE
);

INSERT INTO lesson120_events (
    event_id,
    event_name,
    created_at,
    due_on
)
VALUES
    (
        1,
        'Before Nov 14',
        TIMESTAMPTZ '2026-11-13 23:59:59+07',
        DATE '2026-11-13'
    ),
    (
        2,
        'Exact start of Nov 14',
        TIMESTAMPTZ '2026-11-14 00:00:00+07',
        DATE '2026-11-14'
    ),
    (
        3,
        'Morning of Nov 14',
        TIMESTAMPTZ '2026-11-14 09:15:30.125+07',
        DATE '2026-11-14'
    ),
    (
        4,
        'Near end of Nov 14',
        TIMESTAMPTZ '2026-11-14 23:59:59.999999+07',
        DATE '2026-11-14'
    ),
    (
        5,
        'Exact start of Nov 15',
        TIMESTAMPTZ '2026-11-15 00:00:00+07',
        DATE '2026-11-15'
    ),
    (
        6,
        'Missing timestamp',
        NULL,
        NULL
    ),
    (
        7,
        'Morning of Nov 15',
        TIMESTAMPTZ '2026-11-15 10:00:00+07',
        DATE '2026-11-15'
    );
```

Explanation of the two temporal columns:

- `created_at TIMESTAMPTZ` stores the **instant the event occurred**, comparable on a shared timeline even if clients use different time zones.
- `due_on DATE` stores a **calendar date**, without hours, minutes, or a separate time zone.

The data above uses the `+07` offset to represent Vietnam time on the example dates. You can view `TIMESTAMPTZ` values in Vietnam local time with:

```sql
SELECT
    event_id,
    event_name,
    created_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS vietnam_local_time,
    due_on
FROM lesson120_events
ORDER BY event_id;
```

Sorting by `event_id` makes it easy to inspect cases at **start of day**, **end of day**, **next day**, and **NULL values**.

## 3. Filtering a single day when the column is DATE

For `DATE`, if you want exactly Nov 14, 2026, use equality comparison:

```sql
SELECT
    event_id,
    event_name,
    due_on
FROM lesson120_events
WHERE due_on = DATE '2026-11-14'
ORDER BY event_id;
```

With the sample data, the result is events **2, 3, and 4**.

Because `DATE` has no time component, these two conditions also express that day:

```sql
WHERE due_on >= DATE '2026-11-14'
  AND due_on <  DATE '2026-11-15'
```

However, when checking **one specific day on a DATE column**, `= DATE '...'` is easier to read. Half-open intervals become very helpful when filtering **multiple days, a month, a quarter, or a year**:

```sql
-- Dates from Nov 14 through end of Nov 20, 2026.
SELECT event_id, event_name, due_on
FROM lesson120_events
WHERE due_on >= DATE '2026-11-14'
  AND due_on <  DATE '2026-11-21'
ORDER BY due_on, event_id;
```

You can use `BETWEEN DATE '2026-11-14' AND DATE '2026-11-20'` for this same **DATE** set because `BETWEEN` includes both ends. The key distinction is between `DATE` and types that include **time of day**.

## 4. Filtering a single day when the column is TIMESTAMP or TIMESTAMPTZ

For a column storing both date and time, `created_at = DATE '2026-11-14'` **does not select every instant during that day**: comparison or implicit casting typically resolves to a **start-of-day** instant in context, missing records after 00:00.

The clear phrasing is a range from **start of the target day** to **start of the next day**, excluding the end instant.

### 4.1. Half-open interval for Nov 14 in Vietnam time

```sql
SELECT
    event_id,
    event_name,
    created_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS vietnam_local_time
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
ORDER BY created_at;
```

Result:

| event_id | event_name | Vietnam Time |
|---|---|---|
| 2 | Exact start of Nov 14 | 2026-11-14 00:00:00 |
| 3 | Morning of Nov 14 | 2026-11-14 09:15:30.125 |
| 4 | Near end of Nov 14 | 2026-11-14 23:59:59.999999 |

Why:

- Event **1** is before `start` and excluded.
- Event **2** is right at `start` and **included**.
- Event **4** has fractional seconds yet is still less than `end`, so it is **included**.
- Event **5** is right at `end` and **excluded**.
- Event **6** has `created_at IS NULL`, so comparison returns `UNKNOWN` and it is excluded.
- Event **7** is after `end` and excluded.

This day-filtering pattern works for timestamp precision down to seconds, milliseconds, or microseconds without guessing "the last instant still inside the day."

### 4.2. Do not use 23:59:59 as the end of day

A pattern that easily loses data:

```sql
-- Not recommended when the column has fractional seconds.
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at BETWEEN
      TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND TIMESTAMPTZ '2026-11-14 23:59:59+07';
```

`BETWEEN` includes the end bound, yet **the end bound here is only 23:59:59.000000**. Event 4 occurs at `23:59:59.999999` and gets missed.

Do not patch it with an assumed value like `23:59:59.999` either: the DBMS or column may store microsecond/nanosecond precision or round differently. The semantically reliable approach is **start of the next day with `<`**.

### 4.3. Why is BETWEEN often unsuitable for consecutive periods?

The syntax:

```sql
WHERE created_at BETWEEN :start_time AND :end_time
```

is semantically equivalent to:

```sql
WHERE created_at >= :start_time
  AND created_at <= :end_time
```

That means **both endpoints are included**. If reports for Nov 14 and Nov 15 both use `BETWEEN` sharing `11/15 00:00` as the end/start boundary, an event at that exact instant appears **in both reports**.

Choose `BETWEEN` when the domain genuinely requires **including the end bound**, such as checking a numeric interval or a well-defined closed end instant. For partitioning data by day/month and aggregating reports, `>= start AND < end` is usually preferred.

## 5. Filtering multiple days, months, quarters, and years

The half-open principle extends naturally to any calendar period.

### 5.1. Multi-day range

To select all events from the start of Nov 14 **through the end of Nov 16** in Vietnam time:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-17 00:00:00+07'
ORDER BY created_at;
```

Why is the end bound `11/17 00:00`? Because we need to **include all of Nov 16**, then exclude the start instant of Nov 17.

### 5.2. One month

Filtering **November 2026** in Vietnam time:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY created_at;
```

No need to determine whether the month ends on 28, 29, 30, or 31; just compute the **start of the next month**.

### 5.3. One quarter

Filtering **Q4 2026**:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
ORDER BY created_at;
```

### 5.4. One year

Filtering **year 2026**:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
ORDER BY created_at;
```

The "start of current period to start of next period" rule makes queries independent of fractional-second precision and period length.

## 6. Filtering by hours within a day

Suppose you want events **from 09:00 to before 10:00 on Nov 14** in Vietnam time:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 09:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-14 10:00:00+07'
ORDER BY created_at;
```

In the sample data, only event **3** falls in this window.

If you only want to filter **time of day regardless of calendar date**, recognize that as a different problem. PostgreSQL example:

```sql
SELECT
    event_id,
    event_name
FROM lesson120_events
WHERE (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::time
          >= TIME '09:00:00'
  AND (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::time
          <  TIME '10:00:00'
ORDER BY event_id;
```

The second approach finds events in **09:00–10:00 across every day** in Vietnam time. It must convert each row's timestamp to inspect the `TIME` part, which can be less friendly to a standard index on `created_at`. When the actual problem already knows **a specific date**, direct boundary conditions on the timestamp column are clearer and easier to optimize.

### 6.1. Overnight shifts crossing midnight

For "from 22:00 on Nov 14 to before 06:00 on Nov 15", write **two full timestamps**:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-14 22:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 06:00:00+07'
```

You cannot express an overnight span correctly with `time >= '22:00' AND time < '06:00'`, because no clock time is simultaneously greater than 22:00 and less than 06:00. If you truly want **every recurring night shift across all dates**, use an `OR` condition on local time or an appropriate shift schedule model.

## 7. Time zone defines the boundaries of a "day"

The question "find data on Nov 14" is incomplete if the column stores an **absolute instant** and users span multiple time zones.

For instance, an event occurring at:

```text
2026-11-14 00:30:00+07  (Vietnam time)
2026-11-13 17:30:00+00  (UTC time)
```

is the **exact same instant**, yet belongs to **two different calendar dates**. A UTC daily report places it in **Nov 13**, while a Vietnam-time report places it in **Nov 14**.

### 7.1. Comparing TIMESTAMPTZ using bounds with explicit offsets

The query in section 4 used:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
```

These two bounds are equivalent to:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-13 17:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-14 17:00:00+00'
```

In PostgreSQL `TIMESTAMPTZ`, comparisons between values with different offsets are evaluated by their **underlying instant**, not by comparing formatted text strings.

### 7.2. Regional time zones and varying UTC offsets

- `+07:00` is a **fixed offset** from UTC.
- `Asia/Ho_Chi_Minh` is a **time zone region name** carrying local time rules.
- `America/New_York` can use `-05:00` or `-04:00` depending on the time of year because of Daylight Saving Time (DST).

When filtering **a calendar date in a region**, build both bounds from **local date + time zone region name**, especially where DST applies. PostgreSQL example for events on **March 8, 2026 in New York time**:

```sql
SELECT *
FROM lesson120_events
WHERE created_at >= (
          TIMESTAMP '2026-03-08 00:00:00'
          AT TIME ZONE 'America/New_York'
      )
  AND created_at < (
          TIMESTAMP '2026-03-09 00:00:00'
          AT TIME ZONE 'America/New_York'
      );
```

In New York, March 8, 2026 is a spring-forward DST transition day, so the span from **local midnight to the next local midnight lasts only 23 actual hours**. Blindly adding a fixed `24 hours` to the start bound would not represent **one local calendar day** accurately.

### 7.3. Do not rely unconsciously on the session time zone

PostgreSQL example:

```sql
WHERE created_at::date = DATE '2026-11-14'
```

When casting `TIMESTAMPTZ` to `DATE` in PostgreSQL, the date is determined by the **session's time zone setting**. If a client connects with a different time zone, the result set can change.

If the domain is **Vietnam date**, specify `Asia/Ho_Chi_Minh` or the matching UTC instants explicitly, rather than assuming server and application always share one fixed time zone.

## 8. Dynamic time windows: today, last N days, and last N hours

Reports often need a time range **relative to query execution time**. You must distinguish **"calendar days"** from **"elapsed hours."**

### 8.1. Today in the PostgreSQL session time zone

Once you have confirmed the session time zone matches the business time zone, you can write:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= CURRENT_DATE
  AND created_at <  CURRENT_DATE + 1
ORDER BY created_at;
```

In PostgreSQL, when comparing against `TIMESTAMPTZ`, date boundaries are interpreted in the **session time zone**. If the application uses UTC while the report requires Vietnam dates, do not use this without normalizing the session time zone or constructing region-based bounds.

To avoid relying on session time zone when selecting **today in Vietnam**, construct boundaries directly with the region name:

```sql
WITH local_day AS (
    SELECT
        (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS business_date
)
SELECT
    e.event_id,
    e.event_name,
    e.created_at
FROM lesson120_events AS e
CROSS JOIN local_day AS d
WHERE e.created_at >= (
          d.business_date::timestamp
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
  AND e.created_at < (
          (d.business_date + 1)::timestamp
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
ORDER BY e.created_at;
```

`CURRENT_TIMESTAMP` determines the current instant per PostgreSQL semantics; `AT TIME ZONE` converts that instant to local date/time, then converts **start of the local day** back to an instant for filtering. For scheduled reports, you can also precompute these boundaries in application code and pass them as SQL parameters.

### 8.2. Last 24 hours

This is a **duration** window, independent of midnight boundaries:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= CURRENT_TIMESTAMP - INTERVAL '24 hours'
  AND created_at <  CURRENT_TIMESTAMP
ORDER BY created_at;
```

For example, if the query runs at 10:00, it selects data from 10:00 yesterday to before 10:00 today, rather than all of "yesterday" or "today."

PostgreSQL `CURRENT_TIMESTAMP` reflects **the start time of the current transaction**. In a long-running transaction, this value does not advance continuously with the wall clock. If you need boundaries based on exact wall-clock execution time, PostgreSQL provides `clock_timestamp()`; to ensure both bounds use the exact same "now", compute that single instant once in the application or in a query CTE/subquery.

### 8.3. Last 7 calendar days, including today

If you need **7 calendar days** (today and the prior 6 days) in the session time zone:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= CURRENT_DATE - 6
  AND created_at <  CURRENT_DATE + 1
ORDER BY created_at;
```

This window differs from:

```sql
WHERE created_at >= CURRENT_TIMESTAMP - INTERVAL '7 days'
  AND created_at <  CURRENT_TIMESTAMP
```

The second query is anchored to the current instant, not aligned to day boundaries. In DST regions, **7 calendar days** and **168 actual hours** can also differ in length. Choose the exact semantics your report needs.

### 8.4. Current month

In PostgreSQL, with the session time zone aligned to the business:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE created_at >= DATE_TRUNC('month', CURRENT_TIMESTAMP)
  AND created_at <  DATE_TRUNC('month', CURRENT_TIMESTAMP)
                   + INTERVAL '1 month'
ORDER BY created_at;
```

`DATE_TRUNC` truncates the current instant to the **start of the month**. Adding `INTERVAL '1 month'` produces the start of the next month. For a report targeting a specific time zone independently of the session, the application should compute **both calendar boundaries in that region** and pass them into `WHERE`.

## 9. Time-range queries and NULL values

Standard comparisons with `NULL` do not evaluate to `TRUE`, so range conditions automatically exclude records missing a timestamp:

```sql
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07';
```

Event **6** has `created_at = NULL`, so it does not appear. If a report requires including records with undetermined timestamps, state it **explicitly**:

```sql
SELECT event_id, event_name, created_at
FROM lesson120_events
WHERE (
       created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
   AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
)
OR created_at IS NULL
ORDER BY event_id;
```

Wrap the range part in parentheses so `OR created_at IS NULL` does not alter logic when combined with other conditions. Only include `NULL` when the report definition truly calls for it; "missing timestamp" normally cannot be assigned to a specific date.

## 10. Combining time ranges with other conditions

Suppose a real transactions table has a `status` column. To retrieve **completed orders in November**, combine the date filter with `AND`:

```sql
-- Illustrative example assuming an orders(created_at, status, ...) table exists.
SELECT order_id, created_at, status
FROM orders
WHERE status = 'COMPLETED'
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY created_at, order_id;
```

Both boundary conditions must **apply to the same row**. If selecting multiple statuses, use clear parentheses or `IN`:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE status IN ('COMPLETED', 'PAID')
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

Do not write the following unless you want to accidentally include `COMPLETED` orders outside November:

```sql
-- Wrong when the intent is that both COMPLETED and PAID must fall in the month.
WHERE status = 'COMPLETED'
   OR status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
```

Because `AND` has higher precedence than `OR`, that snippet can return **every `COMPLETED` order regardless of timestamp**. Group statuses using `IN` or parentheses.

## 11. Comparing against `[valid_from, valid_to)` validity intervals

Beyond "creation time falls within a period", another common task is **whether a record is active during a time period**. For example, a subscriptions table has two columns:

- `valid_from`: start of validity, inclusive.
- `valid_to`: end of validity, exclusive; may be `NULL` if open-ended.

### 11.1. Checking validity at a single instant

Assume `subscriptions(valid_from, valid_to, ...)` exists:

```sql
SELECT subscription_id, valid_from, valid_to
FROM subscriptions
WHERE valid_from <= TIMESTAMPTZ '2026-11-14 10:00:00+07'
  AND (
       valid_to > TIMESTAMPTZ '2026-11-14 10:00:00+07'
       OR valid_to IS NULL
  );
```

This retrieves subscriptions that have started and not yet ended at the target instant. Because `valid_to` **excludes** the end bound, a subscription ending at exactly 10:00 is no longer active at 10:00.

### 11.2. Finding overlapping intervals

Suppose we need every validity interval overlapping the query window `[query_start, query_end)`. When both intervals are half-open and have positive length, the standard overlap condition is:

```text
record_start < query_end
AND record_end > query_start
```

SQL example:

```sql
SELECT subscription_id, valid_from, valid_to
FROM subscriptions
WHERE valid_from < TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND (
       valid_to > TIMESTAMPTZ '2026-11-01 00:00:00+07'
       OR valid_to IS NULL
  );
```

A subscription starting right at the **start of December** does not overlap November; one ending right at the **start of November** does not overlap either. This is **interval-overlap** matching, distinct from checking whether a single **point in time** falls inside a range.

PostgreSQL also provides **range types** such as `tstzrange` and the overlap operator `&&`:

```sql
SELECT
    tstzrange(
        TIMESTAMPTZ '2026-11-14 08:00:00+07',
        TIMESTAMPTZ '2026-11-14 10:00:00+07',
        '[)'
    )
    &&
    tstzrange(
        TIMESTAMPTZ '2026-11-14 09:00:00+07',
        TIMESTAMPTZ '2026-11-14 11:00:00+07',
        '[)'
    ) AS periods_overlap;
```

The result is `TRUE` because the two intervals overlap from 09:00 to before 10:00. Range-type syntax is **PostgreSQL-specific**, not universal SQL. For fundamental `WHERE` filtering, comparing the two endpoints remains the foundation.

## 12. Performance: filtering directly on the temporal column

In large tables, time-range queries generally benefit from an index when the DBMS can compare **the column directly against two boundary values**.

PostgreSQL example:

```sql
CREATE INDEX lesson120_events_created_at_idx
    ON lesson120_events (created_at);
```

The filter:

```sql
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07';
```

can use the B-tree index on `created_at` when appropriate. However, the sample table has only 7 rows, so the optimizer may choose a sequential scan; that is completely normal.

### 12.1. Avoid wrapping the column in functions when range filtering

PostgreSQL example:

```sql
-- Readable but may hinder regular index use on created_at.
WHERE (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          = DATE '2026-11-14'
```

This **converts every row's value** into a Vietnam date before comparing. With a regular index on `created_at`, the DBMS may not be able to use the index as effectively as with direct range bounds.

Common alternative:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
```

Compute or pass **the two boundaries in the proper data type** and keep the column expression bare. Some DBMSs support **expression indexes** or **indexed computed/generated columns** to optimize cases that must group or filter by local date; that design requires checking workload and expression-immutability constraints.

### 12.2. Cast parameters instead of bulk-casting the column

If the column is `TIMESTAMPTZ`, pass parameters with timestamp-with-time-zone / instant semantics. Avoid converting the column to strings to compare:

```sql
-- Avoid: changes comparison semantics and can lose index benefit.
WHERE TO_CHAR(created_at, 'YYYY-MM-DD') = '2026-11-14'
```

This also depends on time zone context and turns temporal types into text. In `WHERE`, comparing **temporal values against temporal values** is usually the right choice.

### 12.3. Using EXPLAIN in the right environment

In PostgreSQL:

```sql
EXPLAIN
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07';
```

`EXPLAIN` shows the optimizer's estimated plan; output depends on table size, statistics, and indexes. `EXPLAIN ANALYZE` **actually runs the query to measure real timings**, so use it only when you know the query is safe and the environment is appropriate.

## 13. Passing time ranges from a Java application

In applications, start/end dates usually come from the UI. Instead of concatenating date strings into SQL, use a **prepared statement**.

Suppose the user selects **November 14, 2026 in Vietnam time**. The application can compute:

- `start` = start of Nov 14 in `Asia/Ho_Chi_Minh`.
- `end` = start of Nov 15 in `Asia/Ho_Chi_Minh`.

Then pass both temporal values into the `[start, end)` query.

Java example with JDBC and PostgreSQL (assuming `Connection conn` already exists):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;

public class EventFilter {
    public static void queryDay(Connection conn) throws SQLException {
        LocalDate selectedDay = LocalDate.of(2026, 11, 14);
        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

        // atStartOfDay(zone) accounts for each date's time zone rules.
        OffsetDateTime start = selectedDay
                .atStartOfDay(businessZone)
                .toOffsetDateTime();

        OffsetDateTime end = selectedDay
                .plusDays(1)
                .atStartOfDay(businessZone)
                .toOffsetDateTime();

        String sql = """
                SELECT event_id, event_name, created_at
                FROM lesson120_events
                WHERE created_at >= ?
                  AND created_at <  ?
                ORDER BY created_at
                """;

        try (PreparedStatement statement = conn.prepareStatement(sql)) {
            statement.setObject(1, start);
            statement.setObject(2, end);

            try (ResultSet results = statement.executeQuery()) {
                while (results.next()) {
                    System.out.println(results.getInt("event_id")
                            + ": " + results.getString("event_name"));
                }
            }
        }
    }
}
```

This example uses Java text blocks (`"""`, Java 15+) and the PostgreSQL JDBC driver's support for `OffsetDateTime` on `TIMESTAMPTZ` columns. With other databases/drivers, the appropriate JDBC parameter type may be `LocalDateTime`, `Timestamp`, or a vendor-specific type; check your driver's API.

**Why compute `end` using `selectedDay.plusDays(1).atStartOfDay(zone)`?** Because that gives the **start of the next local day**, which is not always `start.plusHours(24)` in regions observing DST. This calculation accurately expresses "the entire calendar day for the user."

For a SQL `DATE` column, you can pass `LocalDate`:

```java
LocalDate selectedDay = LocalDate.of(2026, 11, 14);

try (PreparedStatement statement = conn.prepareStatement(
        "SELECT event_id FROM lesson120_events WHERE due_on = ?")) {
    statement.setObject(1, selectedDay);
    // Call executeQuery() and process ResultSet as in the example above.
}
```

Prepared statements also prevent date-format mismatches between client and DBMS and reduce SQL injection risk from concatenating UI input.

## 14. Differences across PostgreSQL, MySQL, SQL Server, and SQLite

Basic syntax like `>=`, `<`, `AND`, `BETWEEN`, and `WHERE` is familiar across systems, yet **temporal data types and time zone interpretations differ**.

| DBMS | Common date/time types | Notes when range-filtering |
|---|---|---|
| PostgreSQL | `DATE`, `TIMESTAMP`, `TIMESTAMPTZ` | `TIMESTAMPTZ` is an instant; session time zone affects display and `::date` casts |
| MySQL/MariaDB | `DATE`, `DATETIME`, `TIMESTAMP` | `TIMESTAMP` converts by session time zone; `DATETIME` does not inherently represent an instant like PostgreSQL `TIMESTAMPTZ` |
| SQL Server | `date`, `datetime2`, `datetimeoffset` | `datetimeoffset` carries an offset, `datetime2` does not; `timestamp` is `rowversion`, not date/time |
| SQLite | Typically stored as `TEXT`, `INTEGER`, or `REAL` by convention | Storage and comparison format must be consistent; strings with different offsets must not be lexically compared as instants |

### 14.1. MySQL: range-filtering DATETIME

Suppose `created_at` is `DATETIME` stored by convention in local Vietnam time:

```sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= '2026-11-14 00:00:00'
  AND created_at <  '2026-11-15 00:00:00';
```

If the column uses `TIMESTAMP`, interpretation and display depend on the **MySQL session time zone**; align both boundaries and application time zone to avoid period drift. Never treat `DATETIME` and `TIMESTAMP` as two names for the same type.

MySQL provides `DATE_ADD` to compute the next bound:

```sql
-- Example end bound using the start of the next day.
SELECT DATE_ADD('2026-11-14', INTERVAL 1 DAY);
```

### 14.2. SQL Server: datetime2 and datetimeoffset

For a `datetime2` `created_at` column following local-time convention:

```sql
SELECT order_id, created_at
FROM dbo.orders
WHERE created_at >= '2026-11-14T00:00:00'
  AND created_at <  '2026-11-15T00:00:00';
```

If data represents instants with `datetimeoffset`, build typed boundaries with explicit offsets and use proper conversions:

```sql
SELECT order_id, created_at
FROM dbo.orders
WHERE created_at >= CAST('2026-11-14T00:00:00+07:00' AS datetimeoffset)
  AND created_at <  CAST('2026-11-15T00:00:00+07:00' AS datetimeoffset);
```

SQL Server has `DATEADD`, `DATEDIFF`, and `AT TIME ZONE` for handling boundaries and time zones. Never use SQL Server's `timestamp` type to store dates/times: it is a legacy synonym for `rowversion`.

### 14.3. SQLite: normalize data before comparing

SQLite lacks a dedicated date/time storage class. If an application stores timestamps as **UTC strings in a fixed format** such as `YYYY-MM-DD HH:MM:SS`, consistent string comparison can reflect chronological order:

```sql
SELECT event_id, created_at
FROM events
WHERE created_at >= '2026-11-13 17:00:00'
  AND created_at <  '2026-11-14 17:00:00';
```

Those two bounds are the UTC instants corresponding to Nov 14 in Vietnam. This condition is meaningful **only if every `created_at` value in the column is stored in UTC, with identical formatting and precision conventions**. Mixing strings with different timezone offsets, differing lengths, or numeric timestamps alongside strings breaks lexicographical comparison.

SQLite also provides `date()`, `datetime()`, `julianday()`, and `unixepoch()` to transform temporal values. However, applying functions per row can still impact standard index usage.

## 15. Common mistakes when filtering date and time data

### Mistake 1: Using BETWEEN up to 23:59:59

```sql
WHERE created_at BETWEEN '2026-11-14 00:00:00'
                     AND '2026-11-14 23:59:59'
```

On columns with fractional seconds, events after `23:59:59.000000` can be excluded. Use **start of the next day with `<`**.

### Mistake 2: Using equality to a date on a column with time

```sql
-- Does not represent "the entire day" if created_at includes time.
WHERE created_at = DATE '2026-11-14'
```

Equality does not cover instants from `00:00:00` up to before `00:00:00` the next day. Filter with boundary comparisons.

### Mistake 3: Comparing dates in server time zone when the report uses another time zone

```sql
-- Result depends on PostgreSQL session time zone.
WHERE created_at::date = DATE '2026-11-14'
```

Determine the business time zone and convert both endpoints into instants for comparison.

### Mistake 4: Confusing "last 24 hours" with "today"

- "Last 24 hours" starts at **current time minus 24 hours**.
- "Today" starts at **00:00 of the current local date** and ends at **00:00 of the next date**.

These two windows rarely coincide. Never substitute one for the other.

### Mistake 5: Using `<=` at the end of two consecutive periods

```sql
-- Period 1 also includes 11/15 00:00.
WHERE created_at >= :day_14_start
  AND created_at <= :day_15_start
```

If Period 2 also uses `>= :day_15_start`, a record right on the boundary is counted **twice**. Use `< :day_15_start` for Period 1.

### Mistake 6: Wrapping the column in a function and expecting index usage

```sql
WHERE DATE(created_at) = '2026-11-14'
```

Aside from DBMS-dependent time zone/semantic issues, wrapping the column in a function can reduce regular index usability. When filtering a specific date, prefer comparing **the column directly against two compatibly typed boundaries**.

### Mistake 7: Forgetting NULL values or parentheses when combining conditions

`NULL` does not satisfy range comparisons; `OR created_at IS NULL` must be added **intentionally**. When mixing `AND` and `OR`, always use parentheses to enforce the intended condition grouping.

### Mistake 8: Assuming a day is always exactly 24 hours

In DST regions, the span from local midnight to the next midnight can last **23 or 25 hours**. When filtering by local calendar date, construct both bounds from **time zone name and calendar date**, rather than blindly adding 24 hours to the start bound.

### Mistake 9: Inconsistent parameter data types

Comparing `TIMESTAMPTZ` against a date/time string without an offset can make the DBMS interpret it in the session time zone. Pass proper `OffsetDateTime`/instant parameters or cast explicitly per DBMS instead of letting the engine guess.

## 16. Practice exercises with solutions

The following exercises use the `lesson120_events` table created in section 2. Predict the output yourself before checking the answers.

### Exercise 1: Filtering Nov 14 events in Vietnam time

**Requirement:** Return `event_id` and `event_name` of events with `created_at` on Nov 14, 2026 in Vietnam time.

```sql
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
ORDER BY event_id;
```

**Answer:** `event_id` **2, 3, 4**.

### Exercise 2: Finding events between 09:00 and 10:00

**Requirement:** Retrieve events occurring from 09:00 to before 10:00 on Nov 14 in Vietnam time.

```sql
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-14 09:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-14 10:00:00+07';
```

**Answer:** only event **3**.

### Exercise 3: Filtering by DATE

**Requirement:** Select events with `due_on` from Nov 14 through the end of Nov 15.

```sql
SELECT event_id, event_name, due_on
FROM lesson120_events
WHERE due_on >= DATE '2026-11-14'
  AND due_on <  DATE '2026-11-16'
ORDER BY due_on, event_id;
```

**Answer:** `event_id` **2, 3, 4, 5, 7**. Event **6** has `due_on NULL` and does not appear.

### Exercise 4: Spotting the BETWEEN gap

**Requirement:** Why does the query below fail to return event 4?

```sql
SELECT event_id
FROM lesson120_events
WHERE created_at BETWEEN
      TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND TIMESTAMPTZ '2026-11-14 23:59:59+07';
```

**Answer:** event 4 occurred at `23:59:59.999999+07`, which is greater than the upper limit `23:59:59+07`. Change the end bound to **the start of Nov 15** and use `<`:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-11-14 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-15 00:00:00+07'
```

### Exercise 5: Filtering in UTC instead of Vietnam time

**Requirement:** Rewrite the Nov 14 Vietnam-time range using **two UTC instants**.

```sql
SELECT event_id, event_name
FROM lesson120_events
WHERE created_at >= TIMESTAMPTZ '2026-11-13 17:00:00+00'
  AND created_at <  TIMESTAMPTZ '2026-11-14 17:00:00+00'
ORDER BY event_id;
```

**Answer:** still **2, 3, 4** because both ranges describe the exact same set of instants.

### Exercise 6: Counting events with and without timestamps

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(created_at) AS rows_with_created_at,
    COUNT(*) - COUNT(created_at) AS rows_missing_created_at
FROM lesson120_events;
```

**Answer:** `all_rows = 7`; `rows_with_created_at = 6`; `rows_missing_created_at = 1`. Normal time filters do not automatically place rows missing timestamps into any period.

### Exercise 7: Finding overlapping intervals

Given a validity interval `[2026-11-14 08:00, 2026-11-14 10:00)` and a query interval `[2026-11-14 10:00, 2026-11-14 12:00)` in the same time zone, do the two intervals overlap?

**Answer:** **No**. The 10:00 instant is the **start of the second interval** yet is **excluded from the first interval**. The overlap condition `record_start < query_end AND record_end > query_start` evaluates to false when `record_end = query_start`.

### Exercise 8: 24-hour window vs. calendar date

A report runs at 10:00 on Nov 15 in Vietnam.

1. When does "the last 24 hours" start?
2. When does "all of Nov 14" start and end?
3. Why are they not the same?

**Answer:**

1. From **10:00 on Nov 14** to before **10:00 on Nov 15**.
2. From **00:00 on Nov 14** to before **00:00 on Nov 15**.
3. The first window measures **elapsed duration backward from execution time**; the second aligns to **calendar date boundaries**.

### Exercise 9: Combining status conditions

Suppose a `status` column is added to an orders table. Requirement: retrieve orders in `PAID` or `COMPLETED` status **during November 2026** in Vietnam time.

```sql
SELECT order_id, status, created_at
FROM orders
WHERE status IN ('PAID', 'COMPLETED')
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

**Explanation:** both the status filter and the time-range filter must hold simultaneously; avoid loose `OR` chaining that would match one status across all dates. This example uses a hypothetical `orders` table, not the `lesson120_events` sample data.

## 17. Quick reference table

| Goal | Suitable pattern | Watch out for |
|---|---|---|
| Match one exact day on `DATE` | `due_on = DATE '2026-11-14'` | `DATE` has no time component |
| Match an entire day on a timestamp column | `created_at >= start AND created_at < next_day_start` | Compute start of day in the right time zone |
| Match an entire month | `>= first_day AND < first_day_of_next_month` | No need to guess end-of-month hours |
| Match elapsed 24 hours | `>= now - 24 hours AND < now` | Differs from calendar day |
| Match 7 calendar days including today | `>= today - 6 days AND < tomorrow` | Depends on business time zone/date |
| Match one exact instant | `created_at = exact_timestamp` | Not equivalent to matching the full day |
| Find records missing a timestamp | `created_at IS NULL` | `WHERE created_at >= ...` excludes NULL |
| Find validity intervals overlapping a report period | `valid_from < query_end AND (valid_to > query_start OR valid_to IS NULL)` | Both intervals follow `[start, end)` convention |
| Help the filter use a temporal index | Compare the column directly with two bounds | Avoid wrapping the column in functions unnecessarily |

**The single most important principle:** for columns storing both date and time, define an **inclusive start instant**, an **exclusive end instant**, and **the time zone in which a day is defined**. Then write `WHERE timestamp_column >= start AND timestamp_column < end` using two properly typed temporal parameters. This keeps filtering by day, hour, week, month, and consecutive periods clear, free of boundary errors, and generally friendly to query optimization.
