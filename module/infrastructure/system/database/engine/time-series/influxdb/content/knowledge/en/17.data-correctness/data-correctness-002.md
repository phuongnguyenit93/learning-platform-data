# Choosing Windows by Business Logic and Avoiding Double Counting at Boundaries

> **Chapter:** Data Correctness  
> **Scope:** Selecting the right time window type for operational or business questions; defining inclusive/exclusive boundaries; aligning windows to calendars, work shifts, and timezones; handling late-arriving data, data rewrites, and duplicate points. The content focuses on result correctness when partitioning and aggregating time series in InfluxDB 1.x, 2.x, and 3.x.
>
> **Expected Outcomes:** Explain why the same set of points can yield different results when changing windows; design non-overlapping intervals; recognize intentional overlap cases; test points lying exactly on boundaries; and avoid confusing query-induced duplicates with write-induced duplicate points.

## 1. A Time Window Is a Data Classification Rule

A time window determines which set of points is computed together. When querying metrics, sensors, or events, a point is typically assigned to a window based on its timestamp.

Suppose we have temperature points:

| Timestamp UTC | temperature_c |
| --- | ---: |
| 08:00:00 | 25.0 |
| 08:04:59 | 25.2 |
| 08:05:00 | 25.4 |
| 08:09:59 | 25.6 |
| 08:10:00 | 25.8 |

If divided into consecutive 5-minute windows, the point at exactly 08:05:00 must belong to the window starting at 08:05:00. It must not be counted in both the 08:00–08:05 window and the 08:05–08:10 window.

A window must be defined by at least four decisions:

1. **Length:** 1 minute, 5 minutes, 1 hour, one day, or one calendar month?
2. **Alignment anchor:** top of the UTC hour, local midnight, shift start, or a business-defined reference?
3. **Movement pattern:** consecutive non-overlapping windows or sliding windows with intersecting parts?
4. **Finalization cutoff:** how long are late-arriving data allowed to update results?

A window is not merely a technical parameter. Choosing the wrong window can distort request counts, production output, energy totals, alert counts, or SLA violation durations.

---

## 2. Choosing Windows Based on the Business Question

Do not choose a 5-minute or 1-hour interval simply because it is a familiar default. Start from the question the user needs to answer.

| Question | Appropriate Window | Example |
| --- | --- | --- |
| How is the system performing right now? | Rolling window | Average CPU over the last 5 minutes |
| How many requests occurred in each reporting interval? | Fixed tumbling window | Total requests per 5-minute period |
| Is the rate continuously exceeding a threshold? | Sliding window | Check 5-minute average, updated every minute |
| Output report by workday | Calendar/business window | 07:00 today to 07:00 tomorrow |
| Reconciliation by production shift | Shift window | Morning shift, afternoon shift, night shift |
| Count active sessions separated by idle time | Session window | A session ends when the device emits no events for 20 minutes |
| Check whether data arrives on cadence | Expected-cadence window | Each device must send at least one sample per minute |

### 2.1. Fixed Non-Overlapping Windows (Tumbling)

Tumbling windows have a fixed length and follow consecutively. Each timestamp belongs to exactly one window within the same reference frame.

Example of 5-minute windows:

- [08:00, 08:05)
- [08:05, 08:10)
- [08:10, 08:15)

This is the right choice for:

- Total requests per interval.
- Event counts generated every 5 minutes.
- Average temperature every 15 minutes.
- Hourly or per-shift output.
- Downsampling to reduce the number of displayed points.

If the goal is cumulative reporting, tumbling windows are generally easy to verify because intervals do not share data points.

### 2.2. Sliding Windows

A sliding window can be longer than the interval between evaluations. For example: compute the average of 5 minutes of data, updated every minute.

The windows:

- [08:00, 08:05)
- [08:01, 08:06)
- [08:02, 08:07)
- [08:03, 08:08)

A point at 08:03 can appear in multiple windows. This is intentional behavior when continuous evaluation is needed, but results across windows **are not independent parts to be summed together**.

Sliding windows are suitable for:

- Alerts that need re-evaluation every minute over 5 minutes of data.
- Moving averages to smooth signals.
- Detecting trends or sustained conditions.
- Monitoring SLAs with a continuous lookback interval.

Do not sum counts from sliding windows to produce a reporting-period total. A single event may already be counted across multiple windows.

### 2.3. Calendar Windows

Calendar windows follow hour, day, week, or month boundaries:

- Each hour from minute 00.
- Each day from 00:00 in the business timezone.
- Each week starting on Monday or a designated day.
- Each month from the first day of the month to the first day of the next month.

Calendar windows are suited for revenue, output, energy, on-call schedule, and reconciliation reports.

The calendar's timezone must be specified explicitly. The day 2026-12-06 in Vietnam starts at 2026-12-05T17:00:00Z. Using UTC midnight would shift the report by 7 hours relative to the local day.

### 2.4. Shift or Business-Anchor Windows

Production shifts do not necessarily start at midnight. For example, a factory has three shifts:

| Shift | Local Time | UTC Boundary in Vietnam |
| --- | --- | --- |
| Morning shift | 07:00–15:00 | 00:00–08:00Z |
| Afternoon shift | 15:00–23:00 | 08:00–16:00Z |
| Night shift | 23:00–07:00 next day | 16:00–00:00Z next day |

For reconciliation, store shift rules including timezone, start time, duration, and date-rollover handling. Do not take 8-hour windows starting at 00:00 UTC and label them morning/afternoon/night shifts if actual boundaries do not match.

For overnight shifts spanning midnight, the shift code or production date may be based on the shift start date, not the calendar date at end time. This rule must be agreed upon at the business layer.

### 2.5. Session Windows

A session window groups events into a session based on periods of silence between two events. For example, if a device emits no events for 20 minutes, the session is considered ended.

This is a data-driven window based on an inactivity rule, not equivalent to GROUP BY time(20m):

- time(20m) partitions time into fixed segments with deterministic start anchors.
- A session window starts with the first event and ends when the gap between two events exceeds the threshold.

Fixed time-window functions in InfluxQL, Flux aggregateWindow(), and SQL DATE_BIN() do not automatically turn a fixed interval into a session window. If business logic requires sessionization, you must build a gap-detection step using queries/processing suited to the version or handle it at the application layer.

---

## 3. Boundary Rules: Use Half-Open Intervals

### 3.1. Definition of [start, stop)

The recommended convention for adjacent intervals is:

- Include points with timestamp equal to start.
- Exclude points with timestamp equal to stop.

Written as:

~~~sql
WHERE time >= start_time
  AND time < stop_time
~~~

Example:

| Interval | Condition | Point 08:05:00 |
| --- | --- | --- |
| Window A | time >= 08:00 AND time < 08:05 | Not included |
| Window B | time >= 08:05 AND time < 08:10 | Included |
| Window C | time >= 08:10 AND time < 08:15 | Not included |

When windows are consecutive, each point lying exactly on a boundary is accepted only by the window that starts at that timestamp.

### 3.2. Why Not Make Both Ends Inclusive?

If querying both intervals using BETWEEN or <= stop, the point at exactly 08:05:00 is returned in both queries:

- A: 08:00 <= time <= 08:05
- B: 08:05 <= time <= 08:10

When summing the two results, the boundary point is double-counted.

With nanosecond data, do not fix this by subtracting one nanosecond from stop. That forces the application to depend on timestamp precision and easily breaks when precision changes. Use half-open conditions to express intent clearly.

### 3.3. Partitioning a Day into Consecutive Windows

A UTC day is partitioned into 24 hourly windows:

| Window | Start | Stop |
| --- | --- | --- |
| 1 | 00:00 | 01:00 |
| 2 | 01:00 | 02:00 |
| 3 | 02:00 | 03:00 |
| ... | ... | ... |
| 24 | 23:00 | 00:00 next day |

The final window must use the next day as stop. When stitching multi-day data together, always generate continuous and consistent start/stop pairs.

### 3.4. Points Exactly on Boundaries Are Mandatory Test Cases

Suppose you need to aggregate [08:00, 09:00). Test at least these timestamps:

| Timestamp | Expectation |
| --- | --- |
| 07:59:59.999999999 | Exclude |
| 08:00:00.000000000 | Include |
| 08:59:59.999999999 | Include |
| 09:00:00.000000000 | Exclude |
| 09:00:00.000000001 | Exclude |

This test suite catches bugs such as using > instead of >=, using <= on stop, or wrong precision.

---

## 4. Aligning Windows to the Right Time Anchor

A 5-minute window does not automatically start from when the query runs. Many InfluxDB functions align windows to an origin epoch or preset boundaries.

For example, querying from 08:02 to 08:17 with 5-minute windows may return window labels 08:00, 08:05, 08:10, and 08:15. However, points before 08:02 are still excluded by the time predicate; the 08:00 label does not mean the query read data prior to 08:02.

Distinguish between:

- **Query range:** constrains which raw points are allowed to participate in the computation.
- **Window boundary:** determines which points belong to the same group.
- **Output timestamp:** the label representing the window; can be start or stop depending on the language/function.

### 4.1. Choosing Origin

When business logic requires windows to start at a custom anchor, configure origin/offset rather than shifting each point's timestamp yourself.

For example, 15-minute windows starting at 07:00 local Vietnam time. This anchor corresponds to 00:00 UTC. If 8-hour windows start at 07:00 local time, the subsequent boundaries are 00:00Z, 08:00Z, and 16:00Z.

Do not manually add an offset to the time column before grouping if the only goal is changing boundaries. Shifting timestamps can distort the original event time.

### 4.2. Timezones and Calendar Days

A fixed 24-hour window and a calendar day are not always equivalent in regions with daylight saving time (DST). A calendar day can be 23 or 25 hours long when local clocks change.

For local-calendar reports:

- Select a timezone name, not just a fixed offset, if the region observes DST.
- Generate boundaries in the local calendar and convert them to UTC to filter data.
- Test DST transition days and local hours that do not exist or occur twice.
- Do not assume every calendar day always has exactly 86,400 seconds.

Vietnam currently uses a stable UTC+07:00, but systems aggregating across multiple countries must handle each location's timezone rules.

---

## 5. Implementing Windows in InfluxDB 3 SQL

### 5.1. DATE_BIN Creates Fixed Windows

In InfluxDB 3 SQL, DATE_BIN(interval, time[, origin]) snaps timestamps to the nearest bin start according to the chosen interval. The default origin is the Unix epoch.

Example summing requests per 5 minutes:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS window_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-12-06T08:00:00Z'
    AND time < TIMESTAMP '2026-12-06T09:00:00Z'
GROUP BY window_start, service
ORDER BY window_start, service;
~~~

window_start is the window start label. The WHERE condition determines the raw data range included in aggregation. If a query starts mid-bin, the first bin may carry a label earlier than the query start time while containing only points within the time range.

### 5.2. Using Origin to Align Shifts

Suppose a shift starts at 07:00 Vietnam time, corresponding to 00:00 UTC. With 8-hour bins, you can pass the corresponding origin:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '8 hours',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS shift_start_utc,
    device_id,
    SUM(production_count) AS units_produced
FROM production_metrics
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
GROUP BY shift_start_utc, device_id
ORDER BY shift_start_utc, device_id;
~~~

In this example, the windows start at 00:00Z, 08:00Z, and 16:00Z, corresponding to 07:00, 15:00, and 23:00 in Vietnam.

If the shift anchor does not align with the default origin, pass the origin explicitly. Do not infer shifts from UTC date labels.

### 5.3. Using DATE_BIN_GAPFILL When Rows for Empty Windows Are Needed

DATE_BIN_GAPFILL() generates rows for bins without points, with aggregate values initially set to null. The function requires time bounds in WHERE.

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-06T08:00:00Z'
    AND time < TIMESTAMP '2026-12-06T09:00:00Z'
GROUP BY window_start, device_id
ORDER BY window_start, device_id;
~~~

An empty bin means there were no matching observations in that interval. It does not automatically mean the temperature was 0, the device was off, or the sensor sent a normal value.

LOCF (last observation carried forward) or INTERPOLATE() can be used to fill gaps when business logic allows:

- LOCF can make sense for a gauge that holds its state until a new reading, but the hold duration should be bounded.
- INTERPOLATE can make sense for a continuously varying signal where linear assumptions hold.
- Do not use either method to fabricate events or requests that never occurred.
- Do not replace null with 0 for counters, errors, output, or transaction counts without a confirmed business rule.

In InfluxDB 3 Core, DATE_BIN_GAPFILL currently supports intervals up to weeks; month, year, and century intervals are not supported by this function. Check the documentation for your running edition/release before relying on gapfill features.

### 5.4. Local-Time Windows in SQL

If you need bins aligned to local wall-clock time rather than UTC boundaries, InfluxDB 3 Core provides DATE_BIN_WALLCLOCK(). This function uses the timezone of the input timestamp to compute boundaries.

Example aggregating by Vietnam day:

~~~sql
SELECT
    DATE_BIN_WALLCLOCK(
        INTERVAL '1 day',
        tz(time, 'Asia/Ho_Chi_Minh')
    ) AS local_day,
    device_id,
    AVG(temperature_c) AS avg_temperature
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-05T17:00:00Z'
    AND time < TIMESTAMP '2026-12-06T17:00:00Z'
GROUP BY local_day, device_id
ORDER BY local_day, device_id;
~~~

DATE_BIN_WALLCLOCK() supports intervals from nanoseconds to weeks; it does not support months, years, or centuries. In regions with DST, local clock boundaries may jump or repeat. Test DST transition days if reports require local calendar alignment.

---

## 6. Implementing Windows in InfluxDB 2.x Flux

### 6.1. range() Creates Half-Open Input Bounds

In Flux, range(start:, stop:) includes timestamps equal to start and excludes timestamps equal to stop. It also adds _start and _stop to the group key so windowing steps know the query bounds.

~~~flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-06T08:00:00Z,
        stop: 2026-12-06T09:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
~~~

Use the same half-open rule when splitting queries into consecutive batches. Do not use the previous batch's stop as an inclusive endpoint.

### 6.2. aggregateWindow() for Tumbling Windows

Example summing requests every 5 minutes:

~~~flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-06T08:00:00Z,
        stop: 2026-12-06T09:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> aggregateWindow(
        every: 5m,
        period: 5m,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

every is the interval between window starts. period is the window length. When period equals every, windows are consecutive and non-overlapping.

aggregateWindow() defaults to using _stop as the output timestamp source and writes it to _time. If dashboards require window-start labels, set timeSrc: "_start". Keep labeling consistent across queries; if one query uses window start and another uses window stop, joining on _time will be misaligned.

### 6.3. Sliding Windows with every Smaller Than period

Example computing the 5-minute sum, updated every minute:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> aggregateWindow(
        every: 1m,
        period: 5m,
        fn: sum,
        createEmpty: false,
        timeSrc: "_stop",
    )
~~~

Each new window starts one minute after the previous one but covers five minutes of data. A single request can participate in five consecutive results. This is valid for producing sliding alert signals, but those results must not be summed to get a 30-minute total.

If you need a non-overlapping per-minute request total report, set every: 1m and period: 1m.

### 6.4. period Smaller Than every Creates Gaps

If every: 5m but period: 2m, only the first two minutes of each cycle are included in the aggregate; the remaining three minutes do not belong to any window. This may be intentional for some workloads, but is usually a misconfiguration when continuous reporting is intended.

| every | period | Result |
| --- | --- | --- |
| 5m | 5m | Tumbling, non-overlapping |
| 1m | 5m | Sliding, overlapping windows |
| 5m | 2m | Uncounted time gaps exist |
| 5m | 10m | 5-minute overlap between windows |

### 6.5. offset and location Align Boundaries

Flux aggregateWindow() supports offset to shift boundaries and location to specify the timezone when computing calendar windows.

Example of weeks starting on Monday instead of Thursday (the default Unix epoch week anchor):

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> aggregateWindow(
        every: 1w,
        offset: -3d,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

If local-timezone windows are required:

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "factory_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) => r._measurement == "production_metrics")
    |> aggregateWindow(
        every: 1d,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

location affects window boundaries according to the timezone; timestamps in _time are still expressed in UTC. When comparing results across systems, align both timezone and origin/offset.

### 6.6. createEmpty Does Not Fabricate Zero Measurements

createEmpty: true can generate empty tables for windows with no data. Aggregate functions can preserve empty tables; selector functions are designed to drop empty tables.

Do not infer that a device produced zero errors just because a window is empty. You must distinguish:

- No samples arrived.
- Samples arrived with value equal to 0.
- Samples arrived but the field of interest was null/absent.
- The device was inactive or unmonitored.

---

## 7. Implementing Windows in InfluxQL

### 7.1. GROUP BY time() Uses Preset Boundaries

InfluxQL uses GROUP BY time(interval[, offset]) to aggregate data into time windows.

~~~sql
SELECT
    SUM("request_count")
FROM "http_requests"
WHERE
    time >= '2026-12-06T08:00:00Z'
    AND time < '2026-12-06T09:00:00Z'
GROUP BY time(5m), "service";
~~~

Window boundaries are aligned to preset time anchors, independent of the WHERE start time. Thus if a query starts at 08:02, the first window may be labeled 08:00 while containing only points from 08:02 onward.

The returned timestamp is the start of the window. Do not mistake the 08:00 label for the query having read data before 08:02.

### 7.2. offset Shifts Window Boundaries

offset can be used to align windows to shifts or business calendars:

~~~sql
SELECT
    SUM("production_count")
FROM "production_metrics"
WHERE
    time >= '2026-12-06T00:00:00Z'
    AND time < '2026-12-07T00:00:00Z'
GROUP BY time(8h, 0h), "device_id";
~~~

For Vietnam daily reports, local midnight corresponds to 17:00 UTC the previous day. Daily windows can be aligned using a 17-hour offset:

~~~sql
SELECT
    SUM("production_count")
FROM "production_metrics"
WHERE
    time >= '2026-12-05T17:00:00Z'
    AND time < '2026-12-06T17:00:00Z'
GROUP BY time(1d, 17h), "device_id";
~~~

InfluxQL offset shifts UTC boundaries; it is not a timezone-aware mechanism for all DST rules. For regions with daylight saving time, use the system's calendar/timezone support rather than hard-coding one offset year-round.

### 7.3. fill() Changes How Empty Windows Are Represented

Example:

~~~sql
SELECT
    COUNT("request_id")
FROM "http_requests"
WHERE
    time >= '2026-12-06T08:00:00Z'
    AND time < '2026-12-06T09:00:00Z'
GROUP BY time(5m), "service" fill(null);
~~~

fill(null) explicitly preserves intervals without data. Options like fill(0) or fill(previous) change the interpretation:

- fill(0) is only valid if no point truly means a count of 0.
- fill(previous) only makes sense for certain gauges/states that hold until the next update.
- Do not use fill to turn connectivity loss or missing telemetry into a valid business value.

---

## 8. Late-Arriving Data and Backfilling Old Data

### 8.1. Event Time Differs from Arrival Time

A point's timestamp usually represents when the event/measurement occurred. The time the system receives or writes the point can be later.

Example:

- Sensor measures at 08:04:58.
- Gateway loses connectivity and resends at 08:12:00.
- The point still has event time 08:04:58.

When querying by time, the point belongs to the 08:00–08:05 window even though it was written to the system later. Therefore, historical window results can change after late data arrives.

If you need to measure ingestion lag, store arrival time separately, such as a received_at field, or emit a separate audit event. Do not overwrite event timestamps with arrival times just to make data appear "fresher"; doing so corrupts the event occurrence time.

### 8.2. Setting a Grace Period Before Finalizing Reports

If telemetry can arrive up to 3 minutes late, a reporting system can wait a grace period before treating a window as complete.

Example query processing only points older than 3 minutes from current time:

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    host,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= NOW() - INTERVAL '30 minutes'
    AND time < NOW() - INTERVAL '3 minutes'
GROUP BY window_start, host
ORDER BY window_start, host;
~~~

Three minutes is only an example. The real value must be based on measured latency distributions, retry capabilities, and report latency requirements.

InfluxDB stores and queries by point timestamp; how soon a report is considered "finalized" by business logic is an application/pipeline rule. If the system allows late points to update reports, re-run or recompute the affected windows.

### 8.3. Do Not Inspect Only the Open Window

A job that queries only the current minute will miss late points from the previous minute. A safer operational pattern is:

1. Determine typical ingestion latency and maximum acceptable lateness.
2. On each run, re-read a historical region with sufficient overlap.
3. Recompute full aggregates for the windows in that region.
4. Write results idempotently or replace them in a controlled manner.
5. Monitor late-point counts and adjusted window counts.

Intentionally re-reading a historical region does not mean double counting. Double counting occurs when results from multiple runs are accumulated without a clear key or replacement rule.

### 8.4. Out-of-Order Points

Data can arrive in an order different from its timestamps:

- Point A has event time 08:05, arrives at 08:06.
- Point B has event time 08:03, arrives at 08:07.

When computing by event time, B still precedes A. Do not treat arrival order as event order if sources can retry or buffer.

For counters, gauges, and events, select aggregations matching the data's semantics. A late-arriving counter cannot be added as a new delta if it is merely an old snapshot.

---

## 9. Duplicate Points on Write Differ from Window Double Counting

Two issues are often confused:

- **Window overlap:** the same valid point appears in multiple query windows due to sliding window design.
- **Duplicate point:** multiple writes share the same point identity in storage.

Solving one issue does not automatically solve the other.

### 9.1. Point Identity

In InfluxDB line protocol, a point is identified by:

- Measurement/table.
- Entire tag set.
- Timestamp.

Field key/value does not give a point a new identity. Adding field version=2 does not create a distinct point if measurement, tag set, and timestamp remain identical.

Example of two writes with the same identity:

~~~text
http_requests,host=edge-01,service=checkout request_count=10i 1796544000000000000
http_requests,host=edge-01,service=checkout error_count=1i 1796544000000000000
~~~

These are two writes with the same point identity. They are not two independent events simply because the fields differ.

### 9.2. InfluxDB 1.x and 2.x

In InfluxDB 1.x/2.x, if you rewrite a point with the same measurement, tag set, and timestamp:

- The new field set is merged with the old field set.
- Non-conflicting field keys are preserved.
- If the same field key appears in both writes, the newer write's value takes precedence per documented duplicate point behavior.

This is helpful for retrying a point or appending fields, but can cause errors if two independent events accidentally share the same timestamp and tag set.

### 9.3. InfluxDB 3 Core

In InfluxDB 3 Core, points with the same table, tag set, and timestamp also merge their field sets. However, if writes conflict on the same field key, the retained value **is not guaranteed to be the value from the later write**.

Do not use duplicate overwrites as an upsert mechanism to maintain "latest value" in InfluxDB 3 Core. Choose an append-only write model or design a different identity per product documentation.

Do not infer the behavior of every InfluxDB 3 edition solely from Core docs; verify the exact product and release deployed.

### 9.4. Retries and Replays Must Have Idempotency Rules

When a client does not receive a write response, it may retry. If the first write succeeded, retrying the same payload encounters the same point identity again.

Before enabling retries/replays, determine:

- Is the timestamp stable across retries?
- Is the tag set stable?
- Is the payload identical?
- Is a replay restoring the same data or creating a new event?
- If the same field changes between two writes, how does the InfluxDB version resolve conflicts?

For InfluxDB 3 Core, do not rely on write order to resolve field conflicts. Across all versions, do not treat adding an event_id field as creating a distinct point because fields do not participate in identity.

### 9.5. Preserving Two Genuinely Different Events

Suppose two independent alerts occur at the exact same timestamp, measurement, and tag set. To store both, they must have distinct identities.

Consider:

- Adding an event identifier tag if query requirements and cardinality allow.
- Using sufficiently precise timestamps to distinguish if the two events actually occurred at different times.
- Using a dedicated event store if event ID cardinality is very high or pristine audit storage is required.

Do not artificially increment timestamps by one nanosecond just to avoid duplicates if that distorts business ordering/timing. Do not add random tags to every metric without evaluating cardinality impact.

### 9.6. Telegraf Dedup Processor Is Not an Event ID Deduplicator

Telegraf has a dedup processor to filter out metrics whose field values repeat identically compared to the previous value. The plugin can persist state across runs if a state file is configured.

It is useful for reducing transmission of unchanged gauges, but is not equivalent to an event deduplicator by event ID:

- Two distinct events with identical field values can still both be valid events.
- A gauge repeating its value may be a periodic observation needed to prove the sensor is still active.
- Filtering unchanged data can lose cadence and freshness information.

Enable dedup only after verifying the metric type and observability goals.

---

## 10. Aggregating Across Multiple Windows Without Double Counting

### 10.1. Do Not Sum Sliding Window Results

Suppose a request occurs at 08:03 and 5-minute windows are evaluated every minute. That request can appear in the results for 08:00–08:05, 08:01–08:06, 08:02–08:07, 08:03–08:08, and 08:04–08:09.

If you sum those five results, one request is counted five times. Sliding window results are overlapping views, not parts to combine into a total.

### 10.2. Do Not Average Averages While Ignoring Sample Counts

Suppose:

- Window A has 100 samples, average 20.
- Window B has 10 samples, average 80.

The average of the two averages is 50, whereas the true average across all 110 samples is:

**(100 × 20 + 10 × 80) / 110 = 25.45**

To merge multiple windows, keep both sum and sample count (sum/count), or recompute from raw data. Do not take the average of averages if sample counts differ across windows.

### 10.3. COUNT and COUNT DISTINCT Have Different Semantics

- COUNT(*) counts queried rows/points.
- COUNT(field) counts non-null field values per SQL semantics.
- COUNT(DISTINCT device_id) counts unique device identifiers within the window scope.

If a device appears in multiple windows, summing COUNT(DISTINCT device_id) results does not yield the unique device count for the entire period. You must compute distinct over the full period or merge identifier sets before counting.

### 10.4. Counter Snapshots Are Not Deltas

A field like requests_total is a cumulative snapshot. Do not sum snapshots across samples to get total requests; doing so repeatedly adds requests already counted in prior samples.

You must convert snapshots into deltas between valid samples, handle resets/rollovers, and then aggregate deltas over business windows. If a window starts between two samples, determine whether the sample preceding the window can be used as a baseline.

### 10.5. Gapfill Does Not Turn Gaps into Real Data

When using fill, LOCF, INTERPOLATE, or gapfill, preserve the ability to distinguish:

- Real observation present.
- No observation present.
- Inferred value present.

If downstream consumers sum or count filled values without knowing their origin, reports can turn missing telemetry into fabricated output or events.

---

## 11. End-to-End Example: Hourly Requests and Late Data

Suppose a system needs to report total requests for the checkout service per UTC hour. The reporting range is December 6, from 00:00 to 24:00 UTC.

### 11.1. Hourly Query in InfluxDB 3 SQL

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
    AND service = 'checkout'
GROUP BY hour_start, service
ORDER BY hour_start;
~~~

A point at exactly 01:00:00 belongs to the 01:00–02:00 window. The 00:00–01:00 window excludes points at exactly 01:00.

### 11.2. Same Goal in Flux

~~~flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-06T00:00:00Z,
        stop: 2026-12-07T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> aggregateWindow(
        every: 1h,
        period: 1h,
        fn: sum,
        createEmpty: false,
        timeSrc: "_start",
    )
~~~

Use _start as the output timestamp so hourly labels denote the window start. If using the default _stop, remember _time will carry the window end anchor.

### 11.3. Same Goal in InfluxQL

~~~sql
SELECT SUM("request_count")
FROM "http_requests"
WHERE
    "service" = 'checkout'
    AND time >= '2026-12-06T00:00:00Z'
    AND time < '2026-12-07T00:00:00Z'
GROUP BY time(1h);
~~~

InfluxQL aligns windows to preset boundaries; the query range only determines which raw points are included. A window label can precede the query start time if the query starts mid-bin.

### 11.4. Handling Late Requests

A request has event time 00:59:58 but is only sent to InfluxDB at 01:04. It belongs to the 00:00–01:00 hour, not the 01:00–02:00 hour.

If the 00:00–01:00 hourly report ran at 01:01, the initial result may miss this request. The system must:

1. Choose a grace period based on measured ingestion latency.
2. Re-read recent windows after the grace period.
3. Recompute each window's total rather than adding retries to the old total.
4. Write recomputed results keyed by window/service or maintain versioned result tables.
5. Track late-record counts to tune the grace period.

---

## 12. Correctness Verification Workflow

Before deploying a windowed query to a dashboard, alert, or report, check in order:

1. **Identify the counted entity:** point, event, request, snapshot, delta, or unique device?
2. **Choose window type:** tumbling, sliding, calendar, shift, or session.
3. **Lock down timezone and origin:** UTC, local, shift start, or custom anchor?
4. **Lock down boundaries:** start inclusive, stop exclusive.
5. **Check first/last windows:** does a mid-bin start create an earlier label; are out-of-range points properly excluded?
6. **Check overlap:** if period > every, is each point appearing multiple times intentionally?
7. **Check output timestamp:** is the label start or stop?
8. **Check missing data:** do null, zero, LOCF, and interpolation match the metric's semantics?
9. **Check late arrival:** can old points be re-sent; are historical windows recomputed?
10. **Check duplicate points:** do retries share measurement/table, tag set, and timestamp?
11. **Check version semantics:** especially field conflicts on duplicate writes in InfluxDB 3 Core.
12. **Cross-check against raw data:** manually compute a few small windows, including points right before, exactly on, and right after boundaries.

### 12.1. Minimum Boundary Test Suite

For window [08:00, 08:05), create test data with timestamps:

- 07:59:59.999999999 — must be excluded.
- 08:00:00.000000000 — must be included.
- 08:04:59.999999999 — must be included.
- 08:05:00.000000000 — must be excluded from this window.
- 08:05:00.000000000 — must be included in the next window.

Then run the query for two consecutive windows and verify that the sum of point counts across the two results equals the raw point count in [08:00, 08:10), assuming no sliding overlap.

### 12.2. Late Data and Retry Test Suite

- Write a point whose event time belongs to a past window.
- Run the query before writing and record the result.
- Write the late point.
- Re-run the query for the same time range and verify the old window updates.
- Send a retry with the same payload to verify version-specific behavior.
- Send two payloads with the same identity but conflicting field values to test policy; do not rely on last-write-wins in InfluxDB 3 Core.

---

## 13. Selection Matrix by InfluxDB Version

| Platform | Windowing Mechanism | Alignment | Notes |
| --- | --- | --- | --- |
| InfluxDB 1.x InfluxQL | GROUP BY time(interval[, offset]) | Preset boundaries and offset | WHERE bounds raw points; output time is window start |
| InfluxDB 2.x Flux | aggregateWindow() or window() | every, period, offset, location | range() start inclusive, stop exclusive; output timestamp configurable |
| InfluxDB 2.x InfluxQL compatibility | GROUP BY time() | Preset boundaries and offset | Requires proper database/retention policy mapping |
| InfluxDB 3 Core SQL | DATE_BIN() | Interval and origin | Output is bin start; default origin is Unix epoch |
| InfluxDB 3 Core SQL gapfill | DATE_BIN_GAPFILL() | Interval and origin | Requires time bounds; empty rows initially null |
| InfluxDB 3 Core SQL local wall-clock | DATE_BIN_WALLCLOCK() | Timestamp timezone and origin | Watch DST and interval unit limits |
| InfluxDB 3 Core InfluxQL | GROUP BY time() | Preset boundaries and offset | Do not mix SQL syntax with InfluxQL |

Examples in this lesson are templates by language and product. Before implementation, verify the exact endpoint, edition, version, and supported features.

---

## 14. Lab Exercise: Reconciling Shift Output and Hourly Requests

Suppose bucket factory_metrics contains:

- Measurement production_metrics, field production_count, tag device_id.
- Measurement http_requests, field request_count, tag service, host.
- Measurement device_events, field event_code, tag device_id.

### Step 1 — Choose Business Boundaries

The factory runs three 8-hour shifts starting at 07:00, 15:00, and 23:00 Vietnam time. Convert to UTC and state explicitly:

- Shift 1: [00:00Z, 08:00Z)
- Shift 2: [08:00Z, 16:00Z)
- Shift 3: [16:00Z, 00:00Z next day)

Explain why using [start, stop) ensures a point at exactly 08:00Z belongs only to Shift 2.

### Step 2 — Hourly Aggregation with SQL 3.x

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    service,
    SUM(request_count) AS total_requests
FROM http_requests
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
GROUP BY hour_start, service
ORDER BY hour_start, service;
~~~

Verify which window receives a point at 01:00:00.

### Step 3 — Create a Sliding Window for Alerting

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> aggregateWindow(
        every: 1m,
        period: 5m,
        fn: sum,
        createEmpty: false,
        timeSrc: "_stop",
    )
~~~

Explain why consecutive results overlap and why you must not sum them to get a 30-minute total.

### Step 4 — Test Late-Arriving Points

Write a point whose event time belongs to a previous window but arrives after the reporting timestamp. Re-run the query for the same time range and confirm the historical aggregate changes.

Propose a grace period based on latency data rather than picking an arbitrary duration and treating it as a guarantee.

### Step 5 — Test Duplicate Points

Write two lines with the same measurement/table, tag set, and timestamp but different fields. Check the behavior of your InfluxDB version. Do not assume InfluxDB 3 Core always keeps the later write's value.

### Completion Criteria

- [ ] Able to select window type based on the business question.
- [ ] Distinguish tumbling and sliding windows.
- [ ] Use half-open intervals for consecutive periods.
- [ ] Explain origin/offset and output labels.
- [ ] Distinguish event time and arrival time.
- [ ] Have rules for grace period and recomputing past windows.
- [ ] Distinguish duplicate points from window overlap.
- [ ] State the difference in duplicate field conflicts between InfluxDB 1.x/2.x and 3 Core.
- [ ] Test points before, right on, and after boundaries.

---

## 15. Production Checklist

### Window Design

- [ ] Identified the business question before choosing an interval.
- [ ] Selected appropriate tumbling, sliding, calendar, shift, or session window.
- [ ] Defined timezone and origin.
- [ ] Defined every and period if using Flux.
- [ ] Checked offset if using InfluxQL or Flux.
- [ ] Defined whether the output timestamp is window start or end.

### Boundaries and Aggregation

- [ ] Used start inclusive, stop exclusive.
- [ ] Avoided BETWEEN for consecutive partitions unless duplicate endpoints are handled.
- [ ] Have tests for timestamps right before, exactly at, and right after boundaries.
- [ ] Did not sum sliding window results.
- [ ] Did not average averages while ignoring sample counts.
- [ ] Did not sum counter snapshots as if they were deltas.

### Late Data and Duplicates

- [ ] Distinguished event time from ingestion time.
- [ ] Configured a grace period matching actual latency.
- [ ] Have a workflow to recompute windows when old data arrives late.
- [ ] Retries/replays have stable identities and payloads.
- [ ] Did not rely on an event_id field to create a new point identity.
- [ ] Verified duplicate point behavior for the InfluxDB version.
- [ ] Did not use Telegraf Dedup to drop events solely because field values repeat.

**Key Takeaway:** A correct window must answer the right business question, use consistent boundaries, and have a policy for late-arriving data. Half-open intervals allow tumbling periods to stitch cleanly without double counting. Sliding windows are allowed to overlap, but results cannot be summed as independent parts. Duplicate points are an identity issue on write; field conflict handling also depends on the InfluxDB generation.

## Official References

1. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN, DATE_BIN_GAPFILL, DATE_BIN_WALLCLOCK, and origin.
2. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/) — filtering timestamps with time conditions.
3. [InfluxDB 3 Core — InfluxQL GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/) — preset boundaries, offset, and fill of GROUP BY time().
4. [InfluxDB 1.x — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — GROUP BY time() and offset syntax.
5. [Flux — range()](https://docs.influxdata.com/flux/v0/stdlib/universe/range/) — start inclusive and stop exclusive.
6. [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — every, period, offset, location, timeSrc, timeDst, and createEmpty.
7. [Flux — window()](https://docs.influxdata.com/flux/v0/stdlib/universe/window/) — record partitioning, _start, _stop, and overlapping windows.
8. [Flux — timezone.location()](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/) — specifying location for timezone-aware window boundaries.
9. [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — field set union and preserving points with the same identity.
10. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — point identity, duplicate points, and non-deterministic overwrite warning.
11. [Telegraf — Dedup processor plugin](https://docs.influxdata.com/telegraf/v1/processor-plugins/dedup/) — filtering metrics with repeating field values.
12. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — SQL syntax and supported time functions.
