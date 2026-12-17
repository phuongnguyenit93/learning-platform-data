# NOW, INTERVAL, and Time Expressions

> **Chapter:** Time-Series SQL (3.x)  
> **Scope:** Using the current timestamp with **NOW()**, representing durations with **INTERVAL**, and combining them with the **time** column to query by relative windows, absolute timestamps, and calendar days. This lesson also explains UTC timestamps, time zones, time boundaries, and grouping timestamps with **DATE_TRUNC()** or **DATE_BIN()**.
>
> **Learning Outcomes:** Write dynamic and fixed time predicates for InfluxDB 3 SQL; distinguish "the last 24 hours" from "yesterday"; properly handle timestamps, intervals, Unix epochs, and time zones; avoid dropping or duplicating records at query boundaries.

## 1. Three Fundamental Components of a Time Query

A time-series query typically requires three components:

1. **Timestamp:** a specific point in time, for example `2026-12-07T08:00:00Z`.
2. **Interval:** the duration between two timestamps, for example 15 minutes, 6 hours, or 7 days.
3. **NOW:** the current point in time determined when the query executes.

~~~mermaid
flowchart TD
    A["NOW(): current UTC timestamp"] --> B["INTERVAL: duration length"]
    C["Timestamp literal: absolute point in time"] --> D["Time expression"]
    B --> D
    D --> E["WHERE time >= start AND time < stop"]
    E --> F["Points within the range to read"]
~~~

For example, retrieving data from the last hour:

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= NOW() - INTERVAL '1 hour'
    AND time < NOW()
ORDER BY time;
~~~

In this example, `NOW()` determines the current timestamp in UTC; `INTERVAL '1 hour'` represents one hour; subtraction produces the start boundary; and the condition on `time` restricts data to the defined window.

InfluxDB 3 SQL is built on Apache Arrow DataFusion. Its syntax shares many familiar elements with relational SQL, but you should use the data types and time functions supported by InfluxDB 3.

---

## 2. Timestamps in InfluxDB 3 SQL

### 2.1. The time Column Represents a Point in Time

In InfluxDB 3 SQL, a measurement is exposed as a table; tags, fields, and timestamps are queried as columns. The `time` column has the `TIMESTAMP` type with nanosecond precision.

The corresponding Arrow type is `Timestamp(Nanosecond, None)`: the timestamp does not carry a time zone offset in the data type itself. Stored points in time are represented in UTC.

This means:

- Two identical local clock strings in different time zones do not necessarily represent the same instant in time.
- A timestamp with a `Z` suffix indicates UTC.
- A timestamp with an offset such as `+07:00` or `-04:00` carries offset information in the literal.
- When displaying results to users, the representation can be converted to a local time zone without altering the underlying instant in time.

### 2.2. Timestamp Literals

InfluxDB 3 SQL supports RFC3339 timestamps and several RFC3339-like formats. For example:

~~~sql
SELECT *
FROM sensor_reading
WHERE
    time >= TIMESTAMP '2026-12-01T00:00:00Z'
    AND time < TIMESTAMP '2026-12-02T00:00:00Z';
~~~

Casting can also be used:

~~~sql
SELECT
    '2026-12-01T08:30:00Z'::TIMESTAMP AS event_time;
~~~

Common timestamp literal formats:

| Literal | Meaning |
| --- | --- |
| '2026-12-01T08:30:00Z' | UTC instant |
| '2026-12-01T08:30:00+07:00' | Instant with `+07:00` offset |
| '2026-12-01 08:30:00' | Timestamp without an explicit offset |
| TIMESTAMP '2026-12-01T08:30:00Z' | Explicitly typed timestamp literal |

**Best practice:** For absolute timestamps, prefer RFC3339 with `Z` or an explicit offset. Avoid entering local wall-clock times without a time zone and assuming the server knows where the caller is located.

### 2.3. Unix Epoch and Time Units

A Unix epoch value is the number of time units elapsed since `1970-01-01T00:00:00Z`. The unit must be explicit:

- Epoch seconds: seconds.
- Epoch milliseconds: milliseconds.
- Epoch microseconds: microseconds.
- Epoch nanoseconds: nanoseconds.

In SQL, an integer epoch can be cast to `TIMESTAMP`. In InfluxDB 3 SQL, integer timestamps cast as nanoseconds:

~~~sql
SELECT
    1796112000000000000::TIMESTAMP AS event_time;
~~~

Do not confuse an epoch value in seconds with an epoch value in nanoseconds. Passing `1796112000` (seconds) into a nanosecond cast produces a timestamp near the epoch instead of the year 2026.

If the input is Unix seconds, use `from_unixtime()`:

~~~sql
SELECT
    from_unixtime(1796112000) AS event_time;
~~~

`from_unixtime()` accepts an integer Unix timestamp in seconds. If the source provides milliseconds or nanoseconds, convert to the correct unit before converting; do not pass an integer into the function hoping the system will guess the unit.

### 2.4. Check Types Before Comparing

Comparing the `time` column against an explicitly typed value helps prevent confusion between strings, integers, and timestamps:

~~~sql
SELECT
    time,
    temperature_c
FROM sensor_temperature
WHERE
    time >= '2026-12-01T00:00:00Z'::TIMESTAMP
    AND time < '2026-12-02T00:00:00Z'::TIMESTAMP;
~~~

If a query receives timestamps from an application, normalize the input to RFC3339 or pass properly typed parameters instead of performing unvalidated string concatenation.

---

## 3. NOW(): The Query's Current Timestamp

### 3.1. Value and Time Zone

`NOW()` returns the current timestamp in UTC. The function is evaluated at query time and keeps the same value throughout the entire query plan, regardless of when the execution engine evaluates it in downstream steps.

`CURRENT_TIMESTAMP` is an alias for `NOW()`.

Example:

~~~sql
SELECT *
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '15 minutes'
    AND time < NOW();
~~~

This window shifts with the clock on each execution. If run again five minutes later, both the start and end boundaries shift forward by five minutes.

### 3.2. NOW() Is Consistent Within a Single Query

Suppose a query uses `NOW()` in both predicates:

~~~sql
SELECT *
FROM sensor_temperature
WHERE
    time >= NOW() - INTERVAL '1 day'
    AND time < NOW();
~~~

Both calls to `NOW()` in the same query rely on the same query-time value. As a result, the window stays consistent and does not stretch or shrink due to the function being evaluated at two different execution moments.

This is useful when:

- Retrieving data from the last 15 minutes.
- Computing metrics over the last hour.
- Checking events over the last 24 hours.
- Building self-updating dashboards without manually changing timestamp literals.

### 3.3. NOW() Differs from CURRENT_DATE()

`CURRENT_DATE()` returns the current UTC date, not a timestamp with hours/minutes/seconds. InfluxDB 3 documentation specifies the return type of `CURRENT_DATE()` as `DATE32`; this type is not directly supported by InfluxDB as a column storage value. When using it in an InfluxDB query, cast the result to `TIMESTAMP` or `STRING`.

Example:

~~~sql
SELECT
    CURRENT_DATE()::TIMESTAMP AS utc_day_start;
~~~

Do not use `CURRENT_DATE()` as if it were a nanosecond-precision timestamp. When you need the start-of-day boundary, you can use `DATE_TRUNC('day', NOW())`.

---

## 4. INTERVAL: Representing Time Durations

### 4.1. Literal Syntax

SQL uses the `INTERVAL` keyword followed by a duration description string:

~~~sql
INTERVAL '15 minutes'
INTERVAL '1 hour'
INTERVAL '7 days'
INTERVAL '1 month'
INTERVAL '2 days 1 hour 31 minutes'
~~~

Supported units include:

| Unit | Example |
| --- | --- |
| Nanosecond | INTERVAL '500 nanoseconds' |
| Microsecond | INTERVAL '10 microseconds' |
| Millisecond | INTERVAL '250 milliseconds' |
| Second | INTERVAL '30 seconds' |
| Minute | INTERVAL '5 minutes' |
| Hour | INTERVAL '2 hours' |
| Day | INTERVAL '3 days' |
| Week | INTERVAL '2 weeks' |
| Month | INTERVAL '1 month' |
| Year | INTERVAL '1 year' |
| Century | INTERVAL '1 century' |

Multiple units can be combined in the same literal:

~~~sql
SELECT
    NOW() - INTERVAL '2 days 3 hours 15 minutes' AS range_start;
~~~

### 4.2. Adding and Subtracting Intervals with Timestamps

| Expression | Meaning |
| --- | --- |
| NOW() - INTERVAL '1 hour' | One hour ago |
| NOW() - INTERVAL '24 hours' | 24 hours ago |
| NOW() - INTERVAL '7 days' | Seven days ago |
| NOW() + INTERVAL '15 minutes' | 15 minutes after the current timestamp |
| TIMESTAMP '2026-12-01T00:00:00Z' + INTERVAL '1 day' | Same time on the next day via timestamp arithmetic |
| TIMESTAMP '2026-12-01T00:00:00Z' - INTERVAL '30 minutes' | 30 minutes before a fixed timestamp |

Example retrieving data from the last 6 hours:

~~~sql
SELECT
    time,
    host,
    memory_used
FROM system_memory
WHERE
    time >= NOW() - INTERVAL '6 hours'
    AND time < NOW();
~~~

### 4.3. Distinguishing 24 Hours from a Calendar Day

`INTERVAL '24 hours'` represents a 24-hour duration. `INTERVAL '1 day'` represents a 1-day unit in the interval type. In UTC queries, they typically yield the same elapsed duration in ordinary cases, but you should not equate "the last 24 hours" with "yesterday's calendar day".

These are two different questions:

- **Last 24 hours:** starts 24 hours back from the current instant.
- **Yesterday:** from 00:00 yesterday to 00:00 today in the chosen calendar time zone.

For daily business reporting, use calendar boundaries. For real-time monitoring, rolling windows such as 15 minutes, 1 hour, or 24 hours are typically used.

### 4.4. A Month Is Not Always 30 Days

`INTERVAL '1 month'` and `INTERVAL '30 days'` have different meanings:

- A month is a calendar unit; the number of days depends on the month.
- 30 days is a duration of 30 days.
- A calendar year is not always 365 days.

If the requirement is "since the same date last month" or "the current calendar month", use month units and appropriate date functions. If the requirement is "the last 720 hours", express it in fixed hours or days rather than calendar months.

### 4.5. Do Not Confuse SQL INTERVAL with InfluxQL Durations

In InfluxDB 3, both SQL and InfluxQL can be used through their respective query interfaces. Their syntaxes are not identical:

~~~sql
-- SQL
SELECT *
FROM cpu
WHERE time >= NOW() - INTERVAL '7 days';
~~~

~~~sql
-- InfluxQL
SELECT *
FROM cpu
WHERE time >= now() - 7d;
~~~

Do not copy InfluxQL's `7d` literal into an SQL `INTERVAL` expression assuming both languages share the same grammar. This lesson uses InfluxDB 3 SQL.

---

## 5. Relative Time Expressions

### 5.1. Querying Recent Time Ranges

Common query patterns:

~~~sql
-- Last 15 minutes
SELECT *
FROM http_requests
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND time < NOW();

-- Last 6 hours
SELECT *
FROM cpu
WHERE time >= NOW() - INTERVAL '6 hours'
  AND time < NOW();

-- Last 24 hours
SELECT *
FROM sensor_temperature
WHERE time >= NOW() - INTERVAL '1 day'
  AND time < NOW();

-- Last 7 days
SELECT *
FROM device_events
WHERE time >= NOW() - INTERVAL '7 days'
  AND time < NOW();
~~~

These ranges are rolling windows. Every time the query runs, `NOW()` is re-evaluated to the new query execution timestamp.

### 5.2. Querying a Historical Range Relative to Now

For example, retrieving data from seven days ago up to six days ago:

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= NOW() - INTERVAL '7 days'
    AND time < NOW() - INTERVAL '6 days';
~~~

This pattern is useful when inspecting a historical window relative to when the query runs. Both boundaries are anchored to the same `NOW()` value within the query.

### 5.3. Combining Time Predicates with Tags and Fields

For example, retrieving only requests for the `checkout` service on host `edge-01` in the last 30 minutes:

~~~sql
SELECT
    time,
    host,
    service,
    request_count
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '30 minutes'
    AND time < NOW()
    AND service = 'checkout'
    AND host = 'edge-01'
ORDER BY time;
~~~

The time predicate limits the data region to read; tag/field predicates narrow down the content returned.

### 5.4. Limitations of Queries Without a Time Predicate

You can run:

~~~sql
SELECT *
FROM cpu;
~~~

However, queries without time boundaries can return massive amounts of data, run slowly, or have results truncated. With time-series data, proactively specify a time range when the goal is to analyze a specific period.

---

## 6. Absolute Time Expressions

### 6.1. Using Fixed Timestamps for Reproducible Results

When comparing results across runs, investigating incidents, or generating auditable reports, use absolute timestamps:

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= TIMESTAMP '2026-12-01T08:00:00Z'
    AND time < TIMESTAMP '2026-12-01T09:00:00Z'
ORDER BY time;
~~~

Advantages:

- The same query has identical time boundaries across runs.
- Easy to correlate with incidents, releases, or maintenance schedules.
- The query and its time parameters can be archived in reports.

### 6.2. Using Half-Open start/stop Pairs

Prefer the interval pattern:

~~~sql
WHERE time >= start_time
  AND time < stop_time
~~~

This is a **half-open** interval: inclusive of the point exactly at `start`, exclusive of the point exactly at `stop`.

For example, two consecutive shifts:

- Shift A: `[08:00, 09:00)`
- Shift B: `[09:00, 10:00)`

A point with timestamp exactly `09:00` belongs only to Shift B. As a result, when stitching consecutive intervals together, boundary points are not double-counted.

If `<= stop_time` is used for both intervals, a point exactly on the boundary can appear in both queries.

### 6.3. Be Careful with BETWEEN

`BETWEEN` in SQL is inclusive of both endpoints. For example:

~~~sql
WHERE time BETWEEN
    TIMESTAMP '2026-12-01T08:00:00Z'
    AND TIMESTAMP '2026-12-01T09:00:00Z'
~~~

This predicate includes points at both `08:00` and `09:00`. For reports that stitch adjacent windows together, use `>= start AND < stop` to avoid duplicate boundary records.

---

## 7. Calendar Days, DATE_TRUNC, and Reporting Boundaries

### 7.1. Rolling Windows vs. Calendar Windows

Retrieving data from the last 24 hours:

~~~sql
SELECT *
FROM device_events
WHERE
    time >= NOW() - INTERVAL '24 hours'
    AND time < NOW();
~~~

Retrieving data for yesterday's UTC calendar day:

~~~sql
SELECT *
FROM device_events
WHERE
    time >= DATE_TRUNC('day', NOW() - INTERVAL '1 day')
    AND time < DATE_TRUNC('day', NOW());
~~~

These two queries are not equivalent:

- The first starts exactly 24 hours before the current instant.
- The second starts at `00:00 UTC` yesterday and ends at `00:00 UTC` today.

### 7.2. DATE_TRUNC() Truncates Down to Calendar Boundaries

`DATE_TRUNC(precision, expression)` truncates a timestamp to the start of the chosen calendar unit.

Common precisions:

- `year`
- `month`
- `week`
- `day`
- `hour`
- `minute`
- `second`

Example:

~~~sql
SELECT
    DATE_TRUNC('hour', NOW()) AS current_hour_start,
    DATE_TRUNC('day', NOW()) AS current_day_start,
    DATE_TRUNC('month', NOW()) AS current_month_start;
~~~

If `NOW()` is `08:43 UTC`, `DATE_TRUNC('hour', NOW())` returns `08:00 UTC`; `DATE_TRUNC('day', NOW())` returns the start of the UTC day.

### 7.3. Hourly Reporting

~~~sql
SELECT
    DATE_TRUNC('hour', time) AS hour_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= NOW() - INTERVAL '24 hours'
    AND time < NOW()
GROUP BY hour_start, host
ORDER BY hour_start, host;
~~~

`DATE_TRUNC('hour', time)` generates start-of-hour labels. Points within the same hour are aggregated into the same group.

### 7.4. Weekly or Monthly Reporting

~~~sql
SELECT
    DATE_TRUNC('week', time) AS week_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-10-01T00:00:00Z'
    AND time < TIMESTAMP '2026-12-01T00:00:00Z'
GROUP BY week_start, service
ORDER BY week_start, service;
~~~

~~~sql
SELECT
    DATE_TRUNC('month', time) AS month_start,
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-01-01T00:00:00Z'
    AND time < TIMESTAMP '2027-01-01T00:00:00Z'
GROUP BY month_start, device_id
ORDER BY month_start, device_id;
~~~

Use `DATE_TRUNC` when you want calendar-aligned boundaries such as start of hour, start of day, start of week, or start of month.

---

## 8. DATE_BIN(): Grouping Timestamps into Uniform Intervals

### 8.1. Difference Between DATE_TRUNC and DATE_BIN

`DATE_TRUNC()` truncates a timestamp to a calendar boundary. `DATE_BIN()` maps a timestamp to the start of an interval (bin) of a chosen length.

For example, with a 15-minute interval, the timestamp `08:18:18` is mapped to the bin starting at `08:15:00`.

| Function | Purpose |
| --- | --- |
| DATE_TRUNC('hour', time) | Calendar start of hour |
| DATE_TRUNC('day', time) | Calendar start of day |
| DATE_BIN(INTERVAL '15 minutes', time) | Start of 15-minute bin |
| DATE_BIN(INTERVAL '1 day', time) | Start of 1-day bin |

### 8.2. Syntax

~~~sql
DATE_BIN(interval, timestamp_expression[, origin_timestamp])
~~~

- `interval`: length of each bin.
- `timestamp_expression`: timestamp column or expression to bin.
- `origin_timestamp`: optional anchor timestamp used to determine bin boundaries; defaults to the Unix epoch.

### 8.3. Computing Average CPU in 15-Minute Bins

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= NOW() - INTERVAL '6 hours'
    AND time < NOW()
GROUP BY window_start, host
ORDER BY window_start, host;
~~~

Each host gets one result row for each 15-minute bin that contains data. `window_start` is the timestamp at the start of the bin, not the timestamp of any raw sample.

### 8.4. Choosing an Origin to Align Windows

By default, bin boundaries are aligned to the Unix epoch. You can pass `origin_timestamp` when a different alignment anchor is needed:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '15 minutes',
        time,
        TIMESTAMP '2026-12-01T00:00:00Z'
    ) AS window_start,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-01T00:00:00Z'
    AND time < TIMESTAMP '2026-12-02T00:00:00Z'
GROUP BY window_start
ORDER BY window_start;
~~~

Specify an explicit origin when windows must match operational schedules, production shifts, or the start of a measurement campaign. If different queries use different origins, bin boundaries may not align with each other.

---

## 9. Time Zones: Filtering by Local Time While Storing in UTC

### 9.1. Why Do Time Zones Matter?

InfluxDB represents timestamps in UTC. A report for "December 6 in Vietnam" does not match the UTC day of December 6.

Vietnam uses the `Asia/Ho_Chi_Minh` time zone (`UTC+07:00`). The local day `2026-12-06` starts at:

- Local time: `2026-12-06 00:00:00 +07:00`
- Equivalent UTC: `2026-12-05 17:00:00Z`

Therefore, if you use `2026-12-06T00:00:00Z` as the boundary, you are querying from 07:00 AM in Vietnam rather than local midnight.

### 9.2. Filtering by Local Day with AT TIME ZONE

Write a timestamp without an offset as local wall-clock time, then attach the time zone using `AT TIME ZONE`:

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= '2026-12-06 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AND time < '2026-12-07 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
ORDER BY time;
~~~

This boundary pair represents the full calendar day of December 6 in Vietnam time. The predicates still compare against InfluxDB's `time` column, which is stored in UTC.

### 9.3. Displaying Local Time with tz()

If you want to view both the UTC timestamp and its Vietnam local representation:

~~~sql
SELECT
    time AS time_utc,
    tz(time, 'Asia/Ho_Chi_Minh') AS time_vietnam,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= NOW() - INTERVAL '1 hour'
    AND time < NOW()
ORDER BY time;
~~~

`tz()` converts a timestamp to the specified time zone for display or local-time processing. The original `time` column can still be kept as the UTC reference.

### 9.4. AT TIME ZONE and tz() Are Not Identical

The two behave differently when the input is a timestamp without a time zone:

- `AT TIME ZONE` on a timezone-naive timestamp interprets that clock value as wall-clock time in the specified time zone.
- `tz()` converts a timestamp to the target time zone; if the input has no time zone, the function assumes the input is in UTC.

Example:

~~~sql
-- Interpret 00:00 as Los Angeles local time
SELECT
    '2024-01-01 00:00:00'::TIMESTAMP
        AT TIME ZONE 'America/Los_Angeles';

-- Convert 00:00 UTC timestamp to Los Angeles time
SELECT
    tz('2024-01-01 00:00:00'::TIMESTAMP, 'America/Los_Angeles');
~~~

These two statements serve different purposes. When constructing time boundaries for local reports, determine whether the input is local wall-clock time or a UTC instant before choosing the operator.

### 9.5. Avoid Hardcoding Fixed Offsets in Calendar Queries

Adding `INTERVAL '7 hours'` can seem handy when converting a UTC timestamp to a `UTC+07` display. However, you should not use fixed offsets instead of time zone names across systems:

- Some regions have daylight saving time rules.
- Offsets can change historically or by local regulation.
- Calendar reports should use region names such as `Asia/Ho_Chi_Minh` or `America/Los_Angeles` when time zone semantics are needed.

Vietnam currently uses a stable `UTC+07`, yet using the time zone name still makes the query's intent explicit.

---

## 10. Operational Time Query Patterns

### 10.1. Real-Time Monitoring: Last 5 Minutes

~~~sql
SELECT
    time,
    host,
    cpu_usage,
    memory_used
FROM system_metrics
WHERE
    time >= NOW() - INTERVAL '5 minutes'
    AND time < NOW()
ORDER BY time DESC;
~~~

Used for real-time dashboards or quick host health checks.

### 10.2. Trend Analysis: Last 7 Days

~~~sql
SELECT
    time,
    service,
    request_count,
    error_count
FROM service_metrics
WHERE
    time >= NOW() - INTERVAL '7 days'
    AND time < NOW()
ORDER BY time;
~~~

Used for trend analysis over a rolling seven-day window.

### 10.3. Yesterday's UTC Daily Report

~~~sql
SELECT
    time,
    device_id,
    energy_total_kwh
FROM power_meter
WHERE
    time >= DATE_TRUNC('day', NOW() - INTERVAL '1 day')
    AND time < DATE_TRUNC('day', NOW())
ORDER BY time;
~~~

Used when reports are defined by UTC calendar days.

### 10.4. Vietnam Local Daily Report

~~~sql
SELECT
    time,
    device_id,
    energy_total_kwh
FROM power_meter
WHERE
    time >= '2026-12-06 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AND time < '2026-12-07 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
ORDER BY time;
~~~

Used when reporting follows business days or production schedules in Vietnam.

### 10.5. Aggregating Every 15 Minutes

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '24 hours'
    AND time < NOW()
GROUP BY window_start, service
ORDER BY window_start, service;
~~~

Use `DATE_BIN` when you need fixed-length windows and want a timestamp representing the start of each window.

### 10.6. Inspecting Data Around a Deployment

~~~sql
SELECT
    time,
    host,
    cpu_usage,
    memory_used
FROM system_metrics
WHERE
    time >= TIMESTAMP '2026-12-06T09:30:00Z'
    AND time < TIMESTAMP '2026-12-06T10:30:00Z'
ORDER BY time;
~~~

Use absolute timestamps to compare metrics before and after a release, deployment, or configuration change.

---

## 11. Common Time-Related Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Query returns no data | Wrong UTC/local time or time range | Verify literal timestamps, offsets, and time zone |
| Results shifted by 7 hours | Local time passed as if it were UTC | Use `AT TIME ZONE 'Asia/Ho_Chi_Minh'` for local time boundaries |
| Timestamp lands near 1970 | Epoch seconds cast as nanoseconds | Check unit; use `from_unixtime()` if input is in seconds |
| Query misses the ending point | Using `< stop` while assuming `stop` is included | Clarify half-open semantics and choose the appropriate `stop` |
| Two adjacent reports share duplicate points | Both use `<= stop` | Use `>= start AND < stop` |
| "Yesterday" returns the wrong span | Using `NOW() - INTERVAL '24 hours'` | Use `DATE_TRUNC()` for calendar day boundaries |
| "One month" differs from expectation | Confusing calendar month with 30 days | Choose `INTERVAL '1 month'` or `INTERVAL '30 days'` per business logic |
| Aggregation windows misaligned with shifts | `DATE_BIN` using an unsuitable default origin | Pass an explicit `origin_timestamp` |
| Query is slow or returns too much data | Missing `time` filter in `WHERE` | Add appropriate time boundaries |
| Report results change on every run | Using `NOW()` for reproducible reports | Use absolute timestamps and record query parameters |

### 11.1. Check Each Component When Results Are Off

When a query returns unexpected results, check in order:

1. Is the filtered column `time` of type timestamp or a different text field?
2. Does the timestamp literal include `Z` or an explicit offset?
3. Are epoch values entered in seconds, milliseconds, or nanoseconds?
4. Is `NOW()` interpreted as UTC, or was the author thinking in local time?
5. Is the interval a fixed duration (hours/days) or a calendar unit (month/year)?
6. Should the `stop` boundary be inclusive or exclusive?
7. Does `DATE_BIN()` need a custom `origin`?
8. Are you comparing a calendar day against a rolling window?

Do not patch an offset by adding or subtracting hours until you have confirmed the semantics of the input timestamps.

---

## 12. Hands-On Exercise: Querying Metrics and Sensors Over Time

Assume the `factory` database has the following tables:

- `cpu`: field `cpu_usage`, tag `host`.
- `sensor_temperature`: field `temperature_c`, tags `device_id`, `site`.
- `http_requests`: field `request_count`, tags `service`, `host`.
- `power_meter`: field `energy_total_kwh`, tag `meter_id`.

### Step 1 — Retrieve CPU for the Last 30 Minutes

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= NOW() - INTERVAL '30 minutes'
    AND time < NOW()
ORDER BY time;
~~~

Explain why this window shifts on every execution.

### Step 2 — Retrieve Sensor Data Over an Absolute Interval

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
ORDER BY time;
~~~

Determine whether these two boundaries represent a UTC day or a local day.

### Step 3 — Compare Rolling 24 Hours with Yesterday

~~~sql
-- Rolling 24 hours
SELECT COUNT(*) AS point_count
FROM sensor_temperature
WHERE time >= NOW() - INTERVAL '24 hours'
  AND time < NOW();
~~~

~~~sql
-- Previous UTC calendar day
SELECT COUNT(*) AS point_count
FROM sensor_temperature
WHERE
    time >= DATE_TRUNC('day', NOW() - INTERVAL '1 day')
    AND time < DATE_TRUNC('day', NOW());
~~~

Explain why the two point counts can differ.

### Step 4 — Query a Report by Vietnam Local Day

~~~sql
SELECT
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= '2026-12-06 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AND time < '2026-12-07 00:00:00'::TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'
GROUP BY device_id
ORDER BY device_id;
~~~

Explain why the UTC start boundary corresponds to 17:00 on the previous day in Vietnam.

### Step 5 — Aggregate Requests in 15-Minute Windows

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '6 hours'
    AND time < NOW()
GROUP BY window_start, service
ORDER BY window_start, service;
~~~

Identify the role of `DATE_BIN` and why each window needs a timestamp representing the start of the window.

### Step 6 — Verify Epoch Seconds and Nanoseconds

~~~sql
SELECT
    from_unixtime(1796112000) AS from_seconds,
    1796112000000000000::TIMESTAMP AS from_nanoseconds;
~~~

Both expressions must represent the same instant in time. If the results differ, recheck the epoch unit used.

### Completion Criteria

- [ ] Write rolling-window queries using `NOW()` and `INTERVAL`.
- [ ] Write absolute-window queries using timestamp literals.
- [ ] Distinguish a rolling 24-hour window from yesterday's calendar day.
- [ ] Explain UTC timestamps and how to apply `Asia/Ho_Chi_Minh`.
- [ ] Distinguish epoch seconds from epoch nanoseconds.
- [ ] Use `DATE_TRUNC` for calendar boundaries and `DATE_BIN` for uniform windows.
- [ ] Use half-open intervals to avoid duplicate data at boundaries.

---

## 13. Pre-Production Checklist for Time Queries

### Timestamps and Time Zones

- [ ] The filtered column is `time` with timestamp type.
- [ ] Timestamp literals use RFC3339 with `Z` or an explicit offset.
- [ ] Confirmed whether timestamps are interpreted as UTC or local time.
- [ ] Appropriate time zone names are used when business logic requires local days.
- [ ] Offsets are not manually added/subtracted before confirming input semantics.

### NOW and INTERVAL

- [ ] `NOW()` is used for dynamic windows.
- [ ] Fixed timestamps are used for reproducible reports.
- [ ] Intervals have explicit units.
- [ ] Rolling days/hours are distinguished from calendar units.
- [ ] SQL `INTERVAL '7 days'` is not confused with InfluxQL duration shorthand.

### Boundaries and Time Grouping

- [ ] `time >= start AND time < stop` is used for half-open intervals.
- [ ] Boundary points are not inadvertently double-counted.
- [ ] `DATE_TRUNC` is used for calendar start of hour/day/week/month.
- [ ] `DATE_BIN` is used for fixed-length windows.
- [ ] `origin_timestamp` is specified if bins need alignment to operational schedules.
- [ ] Queries include a time predicate to bound the data read.

**Key Takeaway:** `NOW()` provides the current UTC timestamp for a query; `INTERVAL` represents a duration; timestamp literals identify specific instants. `DATE_TRUNC` handles calendar boundaries, while `DATE_BIN` groups data into uniform windows. When building reports, explicitly define rolling vs. calendar windows, UTC vs. local time, and boundary inclusion/exclusion rules.

## Official References

1. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `NOW()`, `CURRENT_TIMESTAMP`, `DATE_TRUNC()`, `DATE_BIN()`, `tz()`, and date/time functions.
2. [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — querying by relative timestamps, absolute timestamps, and time zones.
3. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — `TIMESTAMP` type, nanosecond precision, `INTERVAL`, and timestamp literals.
4. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/) — filtering by time, yesterday, and rolling 24 hours.
5. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — literals, quoting, duration units, and SQL syntax.
6. [InfluxDB 3 Core — InfluxQL time and time zones](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/) — reference document for InfluxQL-specific time syntax.
