# DATE_BIN for Time Bucketing and Boundary Alignment

> **Chapter:** Time-Series SQL (3.x). **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how to use the `DATE_BIN` SQL function in InfluxDB 3 to group timestamps into fixed-length time windows, downsample time series, and align window boundaries with `origin_timestamp`. The focus is on how the function determines the start of a bin, the effect of the default Unix epoch origin, choosing an origin for reporting schedules or operational shifts, combining `DATE_BIN` with `GROUP BY` and aggregates, and common pitfalls when filtering time ranges, using weeks/months, or handling time zones.

## 1. Objectives and Scope

Metrics are often collected at high resolution: every second, every 10 seconds, or every minute. Dashboards and reports, however, may require one representative point per 5 minutes, 15 minutes, hour, or day. Querying every raw sample yields overly dense results and consumes unnecessary resources; averaging the entire range loses the trend over time.

`DATE_BIN` solves the step of dividing the time axis into uniform windows. SQL then uses `GROUP BY` along with aggregates or selectors to compute one result per window and tag group—for example, 15-minute average temperature per sensor or hourly total energy per plant.

After this lesson, you will be able to:

1. Write the exact syntax `DATE_BIN(interval, expression[, origin_timestamp])`.
2. Understand how input timestamps map to the start timestamp of the containing bin.
3. Explain the default Unix epoch origin and how a custom origin shifts bin boundaries.
4. Choose an appropriate origin for 5-minute, 15-minute, hourly, daily, and weekly windows.
5. Combine `DATE_BIN` with `GROUP BY`, aggregates, selectors, and tags.
6. Avoid confusing the source `time` column with a `DATE_BIN` expression alias in `GROUP BY`.
7. Properly handle time ranges, partial edge bins, UTC timestamps, and calendar intervals.
8. Distinguish `DATE_BIN` from `DATE_TRUNC` and gap filling.

**Version scope:** Examples are based on **InfluxDB 3 Core** SQL per current documentation. Syntax, limits, and additional features may vary across Core, Enterprise, Cloud, and release versions; verify against your target edition/version before automating. This lesson focuses on binning and origin alignment, without covering all aggregate functions, window functions, or retention design in depth.

## 2. What Is Binning in Time-Series Data?

### 2.1. From Raw Timestamps to Representative Timestamps

Suppose a sensor sends one temperature sample per minute:

| Raw Timestamp | Sensor | Temperature |
| --- | --- | ---: |
| 08:00:12 | th-07 | 26.1 |
| 08:01:09 | th-07 | 26.2 |
| 08:02:44 | th-07 | 26.4 |
| 08:03:20 | th-07 | 26.3 |
| 08:04:51 | th-07 | 26.5 |
| 08:05:08 | th-07 | 26.6 |

To view the average every 5 minutes, samples from `08:00` to before `08:05` must be grouped into one window, and samples from `08:05` to before `08:10` into the next window.

`DATE_BIN` computes the time label for each sample:

| Raw Timestamp | 5-Minute Bin (origin 08:00) |
| --- | --- |
| 08:00:12 | 08:00:00 |
| 08:01:09 | 08:00:00 |
| 08:02:44 | 08:00:00 |
| 08:03:20 | 08:00:00 |
| 08:04:51 | 08:00:00 |
| 08:05:08 | 08:05:00 |

Then `GROUP BY` on the bin label and sensor creates one group per sensor in each window. `AVG(temp)` computes the average of the samples in that group.

### 2.2. A Bin Is Not a New Point Written to the Database

`DATE_BIN` returns the representative start timestamp of the window in query results. The function does not:

- Modify source timestamps in the table.
- Write new points into the database.
- Automatically generate rows for windows with no data.
- Automatically compute average, min, max, or sum unless the query calls an aggregate/selector.
- Align different sensors onto the same collection cadence.

This is a query-time transformation. Underlying raw data remains untouched; persisting downsampled results as new data requires a separate write process.

### 2.3. Binning Differs from Sparse Sampling

Taking every 5th sample only keeps one point by sequence order. Binning groups all samples falling into the same window and computes a statistic or picks a representative value. For example, `AVG`, `MIN`, `MAX`, `SUM`, `COUNT`, or a selector can be computed per bin.

For metrics, binning-based downsampling generally preserves summary information better than arbitrarily dropping samples, provided the chosen aggregate matches the data semantics. Do not use `AVG` on cumulative counters when you need the total amount generated; determine field semantics beforehand.

## 3. DATE_BIN Syntax and Three Parameters

### 3.1. Syntax

~~~sql
DATE_BIN(interval, expression[, origin_timestamp])
~~~

| Parameter | Meaning | Example |
| --- | --- | --- |
| `interval` | Width of each bin | `INTERVAL '15 minutes'` |
| `expression` | Timestamp to bin; can be a column, constant, or time expression | `time` |
| `origin_timestamp` | Anchor timestamp used to define bin boundaries | `TIMESTAMP '1970-01-01 00:00:00Z'` |

The third parameter is optional. If omitted, the default origin is **Unix epoch: 1970-01-01 00:00:00 UTC**.

### 3.2. Return Value

The function returns the start timestamp of the bin containing the input timestamp. For example, with 15-minute bins and the default origin:

| Input Timestamp | DATE_BIN Timestamp |
| --- | --- |
| 2023-01-01 18:00:00Z | 2023-01-01 18:00:00Z |
| 2023-01-01 18:08:18Z | 2023-01-01 18:00:00Z |
| 2023-01-01 18:14:59Z | 2023-01-01 18:00:00Z |
| 2023-01-01 18:15:00Z | 2023-01-01 18:15:00Z |
| 2023-01-01 18:29:59Z | 2023-01-01 18:15:00Z |
| 2023-01-01 18:30:00Z | 2023-01-01 18:30:00Z |

A point lying exactly on a boundary belongs to the bin starting at that boundary. Think of bins as half-open intervals `[start, end)`: inclusive of the start timestamp, exclusive of the end timestamp.

### 3.3. Supported Interval Units

Current InfluxDB 3 Core documentation lists the following units:

- Nanoseconds, microseconds, milliseconds.
- Seconds, minutes, hours.
- Days, weeks.
- Months, years, century.

Literal examples:

~~~sql
INTERVAL '10 seconds'
INTERVAL '15 minutes'
INTERVAL '2 hours'
INTERVAL '1 day'
INTERVAL '1 week'
INTERVAL '1 month'
~~~

Interval units must be explicit and match reporting goals. Do not replace `INTERVAL '1 month'` with `INTERVAL '30 days'` if the business requirement genuinely needs calendar months; months vary in length.

### 3.4. Timestamp Type and UTC

In InfluxDB SQL, `TIMESTAMP` has nanosecond precision and represents a UTC instant. `time` is the table's timestamp column. Timestamp literals can use RFC3339:

~~~sql
TIMESTAMP '2026-12-07T08:00:00Z'
~~~

When writing an explicit origin, use a timestamp literal with `Z` to denote UTC. Do not pass epoch seconds or milliseconds into a timestamp position without casting or normalizing to the correct type and unit.

## 4. Origin: The Anchor Determining Bin Boundaries

### 4.1. Default Origin Is the Unix Epoch

When only two arguments are passed:

~~~sql
DATE_BIN(INTERVAL '15 minutes', time)
~~~

InfluxDB uses the Unix epoch as the origin. For a 15-minute interval, boundaries fall on minutes `:00`, `:15`, `:30`, and `:45` of each UTC hour. For a 1-hour interval, boundaries fall on the start of each UTC hour.

This default is useful when multiple dashboards, queries, and services need the same standard bin grid regardless of when a query begins.

### 4.2. Custom Origin Shifts the Bin Schedule

The third argument allows choosing a different anchor timestamp:

~~~sql
DATE_BIN(
  INTERVAL '15 minutes',
  time,
  TIMESTAMP '1970-01-01 00:07:00Z'
)
~~~

With a 15-minute interval and origin `00:07 UTC`, boundaries become `:07`, `:22`, `:37`, and `:52` of every hour. Timestamp `00:21:59` falls into the bin starting at `00:07`; timestamp `00:22:00` falls into the bin starting at `00:22`.

The origin does not need to fall within the queried time range. It is a mathematical anchor defining the entire bin grid.

### 4.3. Formula Intuition

For fixed-length intervals, it can be conceptualized as:

~~~text
bin_start = origin
          + floor((timestamp - origin) / interval) * interval
~~~

Where:

- `origin` is the anchor timestamp.
- `interval` is the bin width.
- `floor` moves the relative position back to the preceding or exact bin start.

This formula illustrates how the origin shifts all boundaries. For calendar intervals such as month or year, do not hardcode a fixed number of seconds; rely on SQL interval semantics.

### 4.4. Origin Is Not the Query Start Time

Three concepts must be kept separate:

| Component | Role |
| --- | --- |
| `WHERE time >= ...` | Selects which source points enter the query |
| `DATE_BIN(interval, time, origin)` | Assigns each point to a bin on the boundary grid |
| `GROUP BY` | Groups points sharing the same bin label and tag groups |

Changing the origin does not change which source rows `WHERE` reads; it only changes the bin labels and bin membership.

## 5. Aligning Bins to Operational Needs

### 5.1. 5-Minute Windows Aligned to the UTC Clock

No origin argument is needed if you want standard epoch-aligned bins:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS time,
  host,
  AVG(usage_active) AS avg_usage
FROM cpu
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY 1, host
ORDER BY host, 1;
~~~

Bins start at `08:00`, `08:05`, `08:10`, continuing every 5 minutes. All hosts are aligned onto the same UTC grid.

### 5.2. 15-Minute Windows Starting at Minute 7

A system might report along boundaries `00:07`, `00:22`, `00:37`, and `00:52`:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '15 minutes',
    time,
    TIMESTAMP '1970-01-01 00:07:00Z'
  ) AS _time,
  sensor,
  AVG(temperature_c) AS avg_temp_c,
  MIN(temperature_c) AS min_temp_c,
  MAX(temperature_c) AS max_temp_c
FROM environment
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY _time, sensor
ORDER BY sensor, _time;
~~~

The alias `_time` differs from the source column name `time`, so `_time` can be referenced directly in `GROUP BY`. If `AS time` is used instead, use `GROUP BY 1` to refer to the first result column.

### 5.3. Daily Windows Starting at 08:05 UTC

An operational report might define a workday from `08:05 UTC` to `08:05 UTC` the next day:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 day',
    time,
    TIMESTAMP '1970-01-01 08:05:00Z'
  ) AS day_start,
  site,
  SUM(energy_wh) AS energy_wh
FROM power
WHERE
  time >= '2026-12-01T08:05:00Z'
  AND time <  '2026-12-04T08:05:00Z'
GROUP BY day_start, site
ORDER BY site, day_start;
~~~

Bins start at `08:05 UTC`. This aligns to a fixed UTC timestamp; it does not automatically convert to local time or handle DST rules.

### 5.4. Aligning Weeks to Start on Monday

The default Unix epoch origin falls on a Thursday. To start UTC weeks on Monday, choose a Monday origin:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 week',
    time,
    TIMESTAMP '1970-01-05 00:00:00Z'
  ) AS week_start,
  device,
  COUNT(*) AS sample_count
FROM device_metrics
WHERE
  time >= '2026-12-01T00:00:00Z'
  AND time <  '2027-01-01T00:00:00Z'
GROUP BY week_start, device
ORDER BY device, week_start;
~~~

The origin is Monday, 1970-01-05 UTC, so subsequent weekly boundaries fall on Mondays. If your organization starts weeks on Sunday, pick an appropriate Sunday origin.

## 6. Combining DATE_BIN with GROUP BY and Aggregates

### 6.1. Standard Downsampling Query Pattern

A downsampling query typically has four parts:

1. `WHERE` restricts the source timestamp range.
2. `DATE_BIN` computes the bin label for each point.
3. Aggregate/selector computes the representative value for the group.
4. `GROUP BY` groups by bin and any tags that must remain separated.

Example:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp,
  MIN(temp) AS min_temp,
  MAX(temp) AS max_temp,
  COUNT(temp) AS sample_count
FROM home
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY 1, room
ORDER BY room, 1;
~~~

Each result row represents one hour for one room. `AVG`, `MIN`, `MAX`, and `COUNT` are calculated over the samples actually present in that bin.

### 6.2. Why Group by Tags?

If you `GROUP BY` only the bin, data from every sensor is merged into one group per window. When separate results per sensor are needed, include `sensor`:

~~~sql
SELECT
  DATE_BIN(INTERVAL '10 minutes', time) AS _time,
  site,
  sensor,
  AVG(temperature_c) AS avg_temp
FROM environment
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, sensor
ORDER BY site, sensor, 1;
~~~

Include only meaningful grouping tags in `GROUP BY`. Adding a very high-cardinality tag like `request_id` splits each bin into too many tiny groups and defeats the purpose of downsampling.

### 6.3. Choosing Aggregates by Field Semantics

| Data Type | Commonly Used Aggregates | Notes |
| --- | --- | --- |
| Gauge: temperature, CPU %, humidity | AVG, MIN, MAX | Often needs both average and bounds |
| Monotonic counter: bytes, requests | MAX or counter-model delta calculation | `SUM` of raw counter values is usually meaningless |
| Event: alerts, errors | COUNT, time-based selector | `COUNT` is event count, not state |
| State value | First/last selector | Requires explicit timestamp and ordering |
| Interval energy | SUM if each point is energy generated per interval | Distinguish from instantaneous power |

`DATE_BIN` only defines the window; the choice of aggregate determines the meaning of the grouped data.

### 6.4. Selectors Within Each Bin

When you need the maximum or minimum value along with the timestamp at which it was selected, you can use a selector function:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  SELECTOR_MAX(temp, time)['value'] AS max_temp,
  SELECTOR_MAX(temp, time)['time'] AS max_temp_time
FROM home
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, room
ORDER BY room, 1;
~~~

The selector returns a struct containing `time` and `value`; bracket notation extracts the desired attribute. This tells you both the peak value in the bin and when that sample occurred.

## 7. GROUP BY: time Alias vs. Ordinal Reference

This is an important InfluxDB SQL pitfall.

### 7.1. GROUP BY time Can Reference the Source Column

In InfluxDB 3 Core, the identifier `time` in `GROUP BY` always refers to the source table's `time` column. Therefore, if `SELECT` writes:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp
FROM home
GROUP BY time, room;
~~~

then `GROUP BY time` groups by the raw timestamps instead of the binned timestamps. Results are no longer aggregated into hourly buckets as intended.

### 7.2. Approach 1: Use Ordinal 1

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp
FROM home
GROUP BY 1, room
ORDER BY room, 1;
~~~

`1` refers to the first expression in `SELECT`—namely, the `DATE_BIN` output. This is the pattern used in InfluxDB documentation.

### 7.3. Approach 2: Use an Alias Other Than time

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS _time,
  room,
  AVG(temp) AS avg_temp
FROM home
GROUP BY _time, room
ORDER BY room, _time;
~~~

The alias `_time` does not collide with the source column name, so it can be referenced directly in `GROUP BY`.

### 7.4. Which Approach to Choose?

- Use `GROUP BY 1` when you want to keep the output column named `time` with a concise, stable `SELECT`.
- Use an alias like `_time` or `hour_start` for better readability or when there are multiple time expressions.
- Avoid `GROUP BY time` whenever `SELECT` aliases `DATE_BIN(...) AS time`, as it easily groups by the source column by mistake.

## 8. WHERE and Edge Bins of the Query Range

### 8.1. WHERE Filters Source Timestamps Before Aggregation

Example:

~~~sql
SELECT
  DATE_BIN(INTERVAL '15 minutes', time) AS _time,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2026-12-07T08:07:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY _time
ORDER BY _time;
~~~

Because data starts at `08:07` while standard epoch-aligned bins start at `08:00`, the first row carries the label `_time = 08:00`. This bin only contains samples from `08:07` to before `08:15`, excluding the `08:00–08:06` samples filtered out by `WHERE`.

That is a **partial leading bin**, not a `DATE_BIN` bug.

### 8.2. Align Time Ranges to Bin Boundaries

If a report requires full 15-minute windows, align `start`/`end` to the desired bin boundaries. For example, with the epoch origin:

~~~sql
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
~~~

If custom `08:07` boundaries are required, use the matching custom origin in `DATE_BIN` and set `WHERE` to `08:07`, `08:22`, `08:37`, etc. The `WHERE` clause does not adjust automatically to the origin.

### 8.3. Use Half-Open Intervals

For consecutive series of queries, follow the convention:

~~~text
[start, end)
~~~

meaning `time >= start AND time < end`. When running two consecutive queries, a point exactly at the previous query's `end` boundary belongs to the next query, preventing double counting at boundaries.

### 8.4. A Bin Label Can Precede the WHERE Start Time

When a query starts mid-bin, `DATE_BIN` still returns the start of the bin containing that timestamp. Thus, the first bin label can be earlier than the `WHERE` start timestamp. If downstream systems interpret that label as "having complete data from the start of the bin", pass the query range metadata alongside or filter out edge bins per business rules.

## 9. Origins for Daily, Weekly, and Business Schedules

### 9.1. Align to the Unix Epoch for a Shared Standard Grid

To keep dashboards across multiple services consistent, stick to the default origin or a shared standard origin. If each query picks a different origin, the same timestamp can be assigned to bins with different labels, making charts impossible to compare directly.

### 9.2. Aligning to Work Shifts

Suppose a plant splits shifts in UTC time:

- Morning shift starts at `06:00`.
- Afternoon shift starts at `14:00`.
- Night shift starts at `22:00`.

To create 8-hour bins starting at `06:00`, use a `06:00 UTC` origin:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '8 hours',
    time,
    TIMESTAMP '1970-01-01 06:00:00Z'
  ) AS shift_start,
  machine,
  SUM(good_parts) AS good_parts
FROM production
WHERE
  time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-08T06:00:00Z'
GROUP BY shift_start, machine
ORDER BY machine, shift_start;
~~~

The `06:00` origin produces boundaries at `06:00`, `14:00`, `22:00`, and repeats cyclically. Be explicit about the business time zone; this example uses UTC.

### 9.3. Months and Years Are Calendar Intervals

`DATE_BIN` supports month, year, and century intervals. Use calendar intervals when the question asks for "monthly" or "yearly":

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 month', time) AS month_start,
  site,
  SUM(energy_wh) AS energy_wh
FROM power
WHERE
  time >= '2026-01-01T00:00:00Z'
  AND time <  '2027-01-01T00:00:00Z'
GROUP BY month_start, site
ORDER BY site, month_start;
~~~

Do not replace monthly intervals with 30 days. Months have 28, 29, 30, or 31 days; years can have 365 or 366 days. Calendar intervals preserve calendar semantics, whereas a fixed day count represents a different duration.

### 9.4. Choose a Stable Origin for Scheduled Reports

If a weekly or monthly report runs daily, the origin must remain stable across runs. Do not set the origin to the current query timestamp or each request's start time if bin labels need to align across days. A dynamic origin shifts boundaries from run to run and causes data from the same period to be bucketed differently.

## 10. UTC, Time Zones, and Local Time Boundaries

### 10.1. DATE_BIN Operates on the UTC Timestamp Axis

Timestamps in InfluxDB are represented in UTC. `DATE_BIN` aligns boundaries based on the timestamp and origin; it does not infer a local time zone from the client machine or browser.

For example, `INTERVAL '1 day'` with the epoch origin produces bins at UTC boundaries. If a dashboard displays Vietnam time (`UTC+7`), UTC midnight and `00:00` Vietnam time differ by 7 hours. Choose an appropriate origin if business logic requires local days.

### 10.2. Aligning a Fixed UTC+7 Local Day

Vietnam uses `UTC+7`. If you want daily windows starting at `00:00` Vietnam time—equivalent to `17:00 UTC` the previous day—anchor the origin to the corresponding UTC timestamp:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 day',
    time,
    TIMESTAMP '1970-01-01 17:00:00Z'
  ) AS local_day_start_utc,
  sensor,
  AVG(temperature_c) AS avg_temp
FROM environment
WHERE
  time >= '2026-12-06T17:00:00Z'
  AND time <  '2026-12-07T17:00:00Z'
GROUP BY local_day_start_utc, sensor
ORDER BY sensor, local_day_start_utc;
~~~

Returned labels remain UTC timestamps. When displaying to users, convert to `UTC+7` on the client or clearly label the column `local_day_start_utc`. This fixed-anchor approach works for time zones with constant offsets such as Vietnam.

### 10.3. Daylight Saving Time (DST)

In regions with DST, a local day can be 23 or 25 hours long. `DATE_BIN(INTERVAL '1 day', time, origin)` on the UTC axis does not automatically create variable-length local days.

InfluxDB 3 Core provides the related function `DATE_BIN_WALLCLOCK` to bin according to the local wall-clock time of a timezone-aware timestamp. This function has specific rules for skipped or repeated times during DST transitions. If reports must strictly follow local calendar schedules in DST regions, consult the `DATE_BIN_WALLCLOCK` documentation and avoid placing bin boundaries on time zone discontinuities.

## 11. DATE_BIN Does Not Fill Data Gaps

### 11.1. No Points Means No Group

If a sensor sends no data during a 15-minute window, standard `DATE_BIN` does not generate a row for that window. The query only returns groups that contain actual points. Consequently, charts may skip timestamps or show gaps.

Do not interpret "no row" as a value of `0`. It could mean connection loss, a powered-off sensor, a filtered data type, or no scheduled sample.

### 11.2. DATE_BIN_GAPFILL Is a Related Function

InfluxDB 3 Core provides `DATE_BIN_GAPFILL` to generate rows for empty bins within a time range. This function requires time bounds in `WHERE`; grouped columns are populated, and aggregate columns in empty bins are `NULL`. It can be paired with `INTERPOLATE` or `LOCF` as needed.

This is a separate function with its own semantics. `DATE_BIN` only assigns existing points to bins; it neither gap-fills nor interpolates. In particular, `DATE_BIN_GAPFILL` has different interval limits: current Core documentation lists support up to weeks, without month, year, or century.

## 12. Lab: Downsampling Metrics and Aligning Origins

This lab uses the `home` table containing columns `time`, `room`, `temp`, and `hum` in a test InfluxDB 3 Core database. Run read-only queries; do not modify data.

### Step 1. Inspect Source Timestamps

~~~sql
SELECT time, room, temp
FROM home
WHERE
  time >= '2022-01-01T08:00:00Z'
  AND time <  '2022-01-01T12:00:00Z'
ORDER BY room, time
LIMIT 30;
~~~

Note the actual timestamps and spacing between samples.

### Step 2. Aggregate Hourly Averages per Room

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2022-01-01T08:00:00Z'
  AND time <  '2022-01-01T12:00:00Z'
GROUP BY 1, room
ORDER BY room, 1;
~~~

The result has one row per room and per bin with data. Compare the row count against the source query.

### Step 3. Test a Custom Origin

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    TIMESTAMP '1970-01-01 00:30:00Z'
  ) AS _time,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2022-01-01T08:00:00Z'
  AND time <  '2022-01-01T12:00:00Z'
GROUP BY _time, room
ORDER BY room, _time;
~~~

Compare bin labels with Step 2. The `00:30` origin shifts hourly boundaries to minute 30. Source data does not change—only grouping and bin labels change.

### Step 4. Observe a Partial Leading Bin

~~~sql
SELECT
  DATE_BIN(INTERVAL '15 minutes', time) AS _time,
  room,
  COUNT(*) AS samples
FROM home
WHERE
  time >= '2022-01-01T08:07:00Z'
  AND time <  '2022-01-01T09:00:00Z'
GROUP BY _time, room
ORDER BY room, _time;
~~~

If samples exist between `08:07` and `08:15`, the first bin label will be `08:00`. Note that the sample count of this bin reflects only the remaining data after the start filter.

### Step 5. Test Monday-Aligned Weekly Binning

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 week',
    time,
    TIMESTAMP '1970-01-05 00:00:00Z'
  ) AS week_start,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2022-01-01T00:00:00Z'
  AND time <  '2022-02-01T00:00:00Z'
GROUP BY week_start, room
ORDER BY room, week_start;
~~~

Cross-check `week_start` against the weekly calendar. Replace the origin with a Sunday timestamp if your organization uses Sunday-start weeks.

### Step 6. Completion Criteria

- Write `DATE_BIN` with two and three arguments.
- Explain why the default origin produces Unix-epoch-aligned bins.
- Demonstrate that a custom origin shifts boundaries without modifying source data.
- Use `GROUP BY` with an ordinal or an alias other than `time`.
- Identify leading/trailing bins that may be partial due to `WHERE`.
- Choose an origin matching reporting schedules or operational shifts.

## 13. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Bin boundaries do not start at local 00:00 | Default origin is Unix epoch UTC | Choose an origin matching the schedule or use wall-clock functions for time zones |
| Each query produces different bin labels | Origin varies per request/start time | Use a fixed origin shared across queries |
| GROUP BY produces too many rows | Using `GROUP BY time` while `SELECT` aliases `DATE_BIN` as `time` | Use `GROUP BY 1` or an alias like `_time` |
| Leading bin has fewer samples | `WHERE` starts mid-bin | Align `WHERE` to bin boundaries or flag edge bins |
| Trailing bin lacks samples | End time does not match a boundary or data arrives late | Use half-open intervals and define a data-arrival grace policy |
| Missing rows for windows without samples | `DATE_BIN` does not create empty bins | Use `DATE_BIN_GAPFILL` if gap-filling is required |
| Averages merge multiple sensors | Missing tag in `GROUP BY` | Add the appropriate `sensor`/`site`/`device` tag to `GROUP BY` |
| Weekly results start on Thursday | Default epoch origin fell on a Thursday | Anchor origin to an appropriate Monday or Sunday |
| Daily report shifted by 7 hours | UTC and `UTC+7` have different day boundaries | Anchor to the corresponding UTC origin and convert labels on display |
| Daily bins drift during DST | Using UTC bins for local wall-clock reports | Check `DATE_BIN_WALLCLOCK` and DST rules |
| Using `30 days` for a month | Confusing fixed duration with calendar month | Use `INTERVAL '1 month'` |
| Mean values are semantically wrong | Aggregate does not match field type | Identify gauge/counter/event before picking `AVG`/`SUM`/`COUNT`/selector |

## 14. DATE_BIN Design Checklist

- [ ] Verified target InfluxDB 3 edition/version and SQL support.
- [ ] Selected interval with the proper unit and semantics (fixed vs. calendar interval).
- [ ] Decided between default origin and custom origin.
- [ ] Origin is consistent across dashboards, reports, and queries to be compared.
- [ ] Timestamp literals and origins explicitly specify UTC when using UTC.
- [ ] `WHERE` filters the source `time` column with appropriate bounds.
- [ ] Decided how to handle partial leading/trailing bins.
- [ ] `SELECT` contains `DATE_BIN` and appropriate aggregates/selectors.
- [ ] `GROUP BY` references the bin expression accurately via ordinal or non-`time` alias.
- [ ] Added required distinguishing tags to `GROUP BY`.
- [ ] Avoided adding unnecessary high-cardinality tags.
- [ ] Decided whether empty bins should be omitted or gap-filled.
- [ ] Considered time zones and DST if reporting in local time.
- [ ] Verified bin labels and output on a sample data range.

## 15. Self-Check Questions

1. **What does `DATE_BIN` return?** The start timestamp of the bin containing the input timestamp.
2. **How many parameters are in the syntax?** Two required parameters (`interval` and `expression`); `origin_timestamp` is optional.
3. **What is the default origin?** Unix epoch `1970-01-01 00:00:00 UTC`.
4. **Does changing the origin modify source data?** No; it only shifts bin boundaries and labels in the query output.
5. **With a 15-minute interval and epoch origin, which bin does `18:14:59` belong to?** The bin starting at `18:00`.
6. **Which bin does `18:15:00` belong to?** The new bin starting at `18:15`.
7. **Why use `GROUP BY 1`?** To group by the first `DATE_BIN` expression in `SELECT` rather than the source `time` column.
8. **Why add `sensor` to `GROUP BY`?** To avoid merging data from different sensors into the same bin.
9. **Does `DATE_BIN` create rows for intervals with no points?** No; a gap-fill function is required if empty rows are needed.
10. **Should `30 days` replace `1 month`?** No, if the goal is calendar months.
11. **Can a `17:00 UTC` origin align to `00:00` Vietnam time?** Yes, because Vietnam is `UTC+7`; returned labels remain UTC timestamps.
12. **When should you look at `DATE_BIN_WALLCLOCK`?** When bins must follow local wall-clock time and DST rules.

## 16. Official References

- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): `DATE_BIN` syntax, interval units, default origin, `DATE_BIN_GAPFILL`, and wall-clock bins.
- [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/): downsampling with `DATE_BIN`, aggregates/selectors, `GROUP BY` ordinals, and aliases.
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): nanosecond `TIMESTAMP`, `INTERVAL`, and timestamp literals.
- [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): time bounds, `NOW()`, UTC timestamps, and unbounded query limits.
- [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/): SQL guide, aggregations, downsampling, and gap filling.

**Key Takeaway:** `DATE_BIN` assigns each timestamp to a window and returns the start of that window. `interval` determines the width; `origin_timestamp` determines the boundary grid; `GROUP BY` with aggregates/selectors produces downsampled results per bin and tag. Use a fixed origin, filter on source timestamps, reference the bin expression accurately in `GROUP BY`, and distinguish UTC from local time so reports align consistently.
