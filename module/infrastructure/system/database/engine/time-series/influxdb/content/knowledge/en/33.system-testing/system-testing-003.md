# Testing Time Boundaries, Missing Data, and Irregular Series

> **Chapter:** System Testing  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Building deterministic tests for time-series data: points at the start/end of query ranges, timestamp precision, timezones, aggregation windows, missing measurements, empty windows, late-arriving data, and series with irregular sampling cadences. Examples distinguish InfluxQL, Flux on InfluxDB 2.x, and SQL/InfluxQL on InfluxDB 3.

## 1. Purpose of Time-Series Testing

A query returning data does not mean the data is complete or placed at the right point in time. In metrics, sensor, and event systems, timing bugs are often hard to spot because charts still draw a continuous line after aggregation or gap-filling queries.

A good test suite must answer:

- Is a point exactly at the start time included?
- Is a point exactly at the end time excluded per interval conventions?
- Do two adjacent intervals double-count or drop boundary points?
- Are timestamps written and read with the same precision?
- Is UTC data mistakenly interpreted as local time?
- Are windows with no points distinguished from measured zero values?
- Is a series actually losing samples, or does it naturally emit events irregularly?
- Does late-arriving data appear in historical queries and aggregations?
- Do fill/interpolation functions fabricate values that distort alerts?

Tests must be grounded in the source data contract. A temperature sensor configured to emit every 10 seconds can be checked for coverage on that cadence. Login logs or payment events have no fixed cadence; quiet periods do not automatically indicate missing data.

## 2. Distinguishing Types of “Missing Data”

Do not lump every absence of a value into a single failure:

| Case | Symptom | Test Question |
|---|---|---|
| Missing point | No record at an expected timestamp | Was the source obligated to emit a sample at that timestamp? |
| Missing field | Point exists but lacks the inspected field | Did the producer drop the field, change schema, or send the wrong type? |
| Empty window | Aggregation interval contains no points | Does the query emit an empty window and represent it accurately? |
| Missing entire series | No points for a device/tag in the range | Is the device in inventory and expected to be active? |
| Zero value | Point exists and field holds value 0 | Is zero a real measurement or a stand-in for missing? |
| Late-arriving data | Point has an older event time but was written later | Does the system accept late arrivals and update historical results? |
| Intentionally irregular cadence | Intervals between events vary naturally | Are fixed-cadence metrics rules misapplied to an event stream? |

**No point** is different from **a point with field value 0**. A sensor failing to send samples for 30 seconds is a loss of observation; a temperature of 0°C is a valid observation. Replacing missing with 0 can cause dashboards to plot fake temperature drops and trigger false alerts.

Similarly, having no rows for a device differs from an empty window within a known series. Gap-fill functions typically generate missing rows within already-identified groups; they do not inherently know which devices ought to exist. To detect a completely silent device, you need an inventory, heartbeat, or expected-series list as a reference source.

## 3. Defining a Time Contract Before Writing Tests

Each data type needs an explicit time contract:

| Attribute | Example | Why Needed |
|---|---|---|
| Event time | Time the sensor performs measurement | Business timestamp of the observation |
| Ingest/received time | Time the collector receives data | Measures latency and detects late arrivals |
| Expected cadence | 10 seconds/sample | Determines when data ought to exist |
| Allowed jitter | ±2 seconds | Avoids false missing alerts on minor schedule drift |
| Timestamp precision | Millisecond | Defines testable time resolution |
| Timezone | UTC at rest | Prevents reinterpreting timestamps in host timezone |
| Late-arrival window | 5 minutes | Defines how long historical data remains accepted |
| Retention | 30 days | Defines how far back history is expected |
| Aggregation window | 10 seconds, epoch-aligned | Defines bucketing and representative timestamps |

In InfluxDB, a point's timestamp is the observation time sent by the producer. If you need to measure when the collector received the data, record an extra field such as `received_at_ns` or `ingest_delay_ms` per an agreed schema. Never infer ingest time from the point's timestamp.

For periodic sensors, the contract must specify cadence by device type. A sensor emitting every 10 seconds and one emitting every 60 seconds cannot share the same missing-point threshold. For event streams, test latency, ordering, duplicates, and completeness via event IDs or sequences rather than forcing events onto a uniform time grid.

## 4. Creating Fixed-Time Fixtures

Boundary testing requires absolute timestamps and reproducible synthetic data. Never rely on `now()` or test execution time because results change with the server clock.

Example selection:

- `t0 = 2025-01-01T00:00:00Z`
- `t1 = 2025-01-01T00:01:00Z`
- Expected cadence: 10 seconds.
- Test interval: `[t0, t1)`.
- Device: `sensor-A`.
- Intentionally omit sample at `t0 + 20s`.

Nanosecond Line Protocol fixture:

~~~text
temperature,device=sensor-A value=19.9 1735689599999999999
temperature,device=sensor-A value=20.0 1735689600000000000
temperature,device=sensor-A value=20.1 1735689610000000000
temperature,device=sensor-A value=20.3 1735689630000000000
temperature,device=sensor-A value=20.4 1735689640000000000
temperature,device=sensor-A value=20.5 1735689650000000000
temperature,device=sensor-A value=20.6 1735689660000000000
~~~

Meaning of each line:

| Timestamp | UTC Instant | Role |
| ---: | --- | --- |
| 1735689599999999999 | 2024-12-31T23:59:59.999999999Z | 1 ns before start, must be excluded |
| 1735689600000000000 | 2025-01-01T00:00:00Z | Exact start, must be included |
| 1735689610000000000 | 00:00:10Z | Expected sample |
| — | 00:00:20Z | Intentionally missing sample |
| 1735689630000000000 | 00:00:30Z | Sample after gap |
| 1735689640000000000 | 00:00:40Z | Expected sample |
| 1735689650000000000 | 00:00:50Z | Last sample in interval |
| 1735689660000000000 | 00:01:00Z | Exact stop, must be excluded from `[t0,t1)` |

For a raw query over `[t0,t1)`, the expected result has 5 points: 00:00, 00:00:10, 00:00:30, 00:00:40, and 00:00:50. The pre-start point and the exact-stop point must not appear. The 00:00:20 sample is intentionally missing.

The fixture can add device `sensor-B` with all six samples to verify tag grouping. If a query accidentally merges the two devices, the point count and average will diverge from expected results.

**Principle:** a fixture must contain at least one point at each boundary type the test aims to verify; without a point at exact stop, the test cannot prove stop is exclusive.

## 5. Half-Open Intervals [start, stop) and Non-Overlapping Boundary Tests

A half-open interval includes start and excludes stop:

\[
[start, stop)
\]

Corresponding predicate:

~~~sql
time >= start AND time < stop
~~~

The benefit is that two adjacent intervals can be concatenated without duplicating boundary points:

- Interval A: `[00:00:00, 00:01:00)`.
- Interval B: `[00:01:00, 00:02:00)`.
- A point at exact 00:01:00 belongs to B, not A.
- The union of A and B neither drops nor double-counts the boundary point.

Run this test for each query API:

1. Write a point right before start.
2. Write a point at exact start.
3. Write a point right before stop according to the precision in use.
4. Write a point at exact stop.
5. Query A and B independently.
6. Confirm the boundary point appears only in B.
7. Compare the union of A+B results against querying the full range.

With nanosecond precision, “right before stop” can be stop minus 1 ns. With millisecond precision, the adjacent unit is 1 ms. Do not use a finer granularity than the producer's actual precision.

## 6. Timestamp Precision and Time-Shift Errors

InfluxDB stores timestamps internally at nanosecond precision, but write APIs accept other units. If producer and API disagree on precision, points can land far from their intended time.

| Write API | Default Precision | Specifiable Precisions |
| --- | --- | --- |
| InfluxDB 1.x `/write` | Nanosecond | `ns`, `u/µ`, `ms`, `s`, `m`, `h` |
| InfluxDB 2.x `/api/v2/write` | Nanosecond | `ns`, `us`, `ms`, `s` |
| InfluxDB 3 Core `/api/v3/write_lp` | `auto`, inferred by magnitude | `nanosecond`, `microsecond`, `millisecond`, `second` |
| InfluxDB 3 Core compatibility `/write` or `/api/v2/write` | Nanosecond | Per v1/v2 contract; does not use v3 native auto-detection |

The InfluxDB 3 Core native write API infers units when precision is unspecified: timestamps below 5×10⁹ are treated as seconds; below 5×10¹² as milliseconds; below 5×10¹⁵ as microseconds; larger values as nanoseconds. While convenient, tests should specify precision explicitly to avoid magnitude dependencies.

Common mistakes:
- Producer sends Unix seconds, but v1/v2 endpoint interprets them as nanoseconds: points appear near 1970.
- Producer sends nanoseconds, but declares seconds precision: timestamps are misinterpreted and may fall outside retention or range queries.
- Producer sends milliseconds, but configures microseconds: timestamps shift by a factor of 1,000.
- Two distinct measurements collapse onto the same timestamp because the chosen precision is too coarse.

### 6.1. Testing Precision Conversion

Pick a fixed instant and write the same moment using seconds, milliseconds, microseconds, and nanoseconds across supported endpoints. When queried back, all must represent the exact same UTC instant within the chosen precision's resolution.

With v1/v2 APIs, always declare the precision parameter matching the integer in Line Protocol. With InfluxDB 3 native writes, pass `precision=second`, `precision=millisecond`, `precision=microsecond`, or `precision=nanosecond` rather than leaving it on auto in regression tests.

### 6.2. Testing Timestamp Collisions

Point identity in InfluxDB is based on measurement/table, tag set, and timestamp. If precision is coarsened so that two measurements share the same timestamp and tag set, they cease to be independent points. Fields with identical names may be updated/overwritten per write semantics; distinct fields may be merged into the same point.

Therefore:
- Do not test two 100 ms samples using seconds precision.
- Build fixtures with timestamps spaced farther apart than the write resolution.
- Retry writing the same point identity to verify version-specific merge/overwrite behavior.
- Do not use query row count as a counter for HTTP write requests.

## 7. Timezones, UTC, and Daylight Saving Time

InfluxDB stores timestamps as UTC instants. RFC3339 strings with offsets such as `2025-01-01T07:00:00+07:00` and `2025-01-01T00:00:00Z` represent the same instant.

Tests should cover:
- Two different timezone representations of the same instant must query back as the same point.
- Timestamps with missing offsets or rejected formats must be caught at the producer/validation layer.
- Local time conversions must never alter the stored instant.
- Daylight saving time (DST) transition days must test both skipped hours and repeated hours if the system operates in DST regions.

In InfluxQL, `tz('Area/Location')` changes the offset displayed in result timestamps; underlying data remains stored in UTC. Do not use display timezones as a substitute for absolute time range predicates.

In InfluxDB 3 Core SQL:
- `date_bin()` groups by intervals relative to an origin timestamp, defaulting to the Unix epoch.
- `date_bin_wallclock()` groups by wall-clock hours in the expression's timezone.
- DST transitions can produce missing or repeated intervals. Test the specific timezone, interval, and origin; avoid origins that place windows across DST discontinuities.

For infrastructure metrics, UTC bins are usually easier to compare and reproduce. Use wall-clock bins only when business logic genuinely requires local-time aggregation, such as factory shifts or business-day reporting.

## 8. Testing Aggregation Windows and Boundary Alignment

A 10-second window does not necessarily start at the query start time. Many engines align windows to the epoch or a predefined origin. Thus, querying from 00:00:05 to 00:00:35 may return buckets labeled 00:00:00, 00:00:10, 00:00:20, and 00:00:30.

Check separately:
- Raw point filtering interval in `WHERE` or `range()`.
- How the engine aligns aggregation windows.
- Representative timestamp assigned to each window (start, stop, or other).
- Whether offset/origin shifts the windows.
- Whether partially populated first and last windows are computed as required.

In InfluxQL, `GROUP BY time(interval)` uses preset time boundaries independent of the time conditions in `WHERE`. The resulting timestamp is typically the window start; it can be earlier than the query start time even though out-of-range raw points were excluded. Use an offset when buckets must align to business boundaries.

In Flux, `aggregateWindow()` uses `every`, `period`, `offset`, `timeSrc`, and `timeDst` to define windows and output timestamps. By default, `timeSrc` is `_stop` and `timeDst` is `_time`. Tests must check the timestamp assigned to the aggregate, not just the mean value.

In InfluxDB 3 SQL, `date_bin(interval, time, origin)` constructs buckets relative to `origin`. If `origin` is omitted, the Unix epoch is used. Test with timestamps immediately on both sides of boundaries to catch bucket shifts.

## 9. Testing Missing Windows in InfluxQL

InfluxQL supports `GROUP BY time()` and `fill()` to represent intervals without data.

Example query for 10-second averages:

~~~sql
SELECT MEAN("value")
FROM "temperature"
WHERE "device" = 'sensor-A'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
GROUP BY time(10s) fill(null)
~~~

With the fixture above, the 00:00:20 window has no point. `fill(null)` keeps a null value in the empty bucket; this is a good choice for checking completeness without turning absence into a measurement.

Common fill modes:

| Syntax | Result | When to Use |
| --- | --- | --- |
| Unspecified / `fill(null)` | Empty bucket returns timestamp with null value | Verifying completeness |
| `fill(none)` | Returns no timestamp/value for empty buckets | Only populated buckets are needed |
| `fill(0)` | Replaces empty buckets with 0 | Event counts where no events truly means 0 |
| `fill(previous)` | Uses the previous bucket's value | Gauges representing state that holds steady between readings |
| `fill(linear)` | Linearly interpolates between populated buckets | Continuous quantities where business rules allow interpolation |

Do not use `fill(0)` for temperature, pressure, humidity, or CPU usage just to avoid chart gaps. Do not use `fill(previous)` for monotonically increasing counters or event counts if carrying old values forward alters semantics. For disconnect alerts, holding the last value can mask a sensor stopping transmissions.

### 9.1. Testing InfluxQL Bucket Alignment

Run two queries with the same duration but start times shifted by a few seconds. Compare:
- Which raw points fall into each bucket.
- Returned bucket timestamps.
- Whether first/last buckets are clipped by `WHERE`.
- Whether offsets produce the expected window boundaries.

Do not write tests asserting merely “there are six rows.” Verify each bucket's timestamp and the point count/aggregate inside each bucket. InfluxQL documentation illustrates how preset boundaries can cause the first bucket's timestamp to precede the `WHERE` start.

## 10. Testing Empty Windows in Flux on InfluxDB 2.x

Flux `range()` has explicit boundary rules:
- `start` is inclusive: a point at exact start is kept.
- `stop` is exclusive: a point at exact stop is excluded.

Example:

~~~flux
from(bucket: "qa")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:01:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r.device == "sensor-A" and
        r._field == "value",
    )
    |> sort(columns: ["_time"])
~~~

For aggregation:

~~~flux
from(bucket: "qa")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:01:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r.device == "sensor-A" and
        r._field == "value",
    )
    |> aggregateWindow(
        every: 10s,
        fn: mean,
        createEmpty: true,
    )
~~~

`aggregateWindow(createEmpty: true)` emits empty tables for empty windows when using aggregate functions. Selector functions are designed to drop empty tables. Consequently, `mean` tests and `last`/`max` tests must not assume identical result shapes for empty buckets.

A common point of confusion: Flux `fill()` only replaces null values in existing rows; it does not materialize rows for completely empty time windows. `fill(usePrevious: true)` also cannot create rows if the window is not already represented as a row in the input. If you need a dense timeline, construct the expected time grid and compare externally, or use SQL gap-filling supported in InfluxDB 3 Core.

Example replacing existing nulls:

~~~flux
data
    |> fill(usePrevious: true)
~~~

The first value remains null if no prior non-null value exists in the table. Tests must include null cases at the start, middle, and end of a series.

## 11. Testing Gap-Fill in InfluxDB 3 Core SQL

InfluxDB 3 Core SQL provides `date_bin_gapfill()` to generate rows for windows lacking data. The function requires time bounds in `WHERE`. Aggregate columns in inserted buckets hold null values; you can combine `interpolate()` or `locf()` to fill values.

Example generating 10-second buckets:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '10 seconds', time) AS _time,
    device,
    AVG(value) AS avg_value
FROM temperature
WHERE
    time >= TIMESTAMP '2025-01-01T00:00:00Z'
    AND time < TIMESTAMP '2025-01-01T00:01:00Z'
GROUP BY _time, device
ORDER BY device, _time
~~~

With the `sensor-A` fixture, the result contains buckets from 00:00:00 to 00:00:50. The 00:00:20 bucket appears with `avg_value` as null. This is an explicit representation of a missing window.

Using LOCF (last observation carried forward):

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '10 seconds', time) AS _time,
    device,
    locf(AVG(value)) AS avg_value
FROM temperature
WHERE
    time >= TIMESTAMP '2025-01-01T00:00:00Z'
    AND time < TIMESTAMP '2025-01-01T00:01:00Z'
GROUP BY _time, device
ORDER BY device, _time
~~~

Using interpolation:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '10 seconds', time) AS _time,
    device,
    interpolate(AVG(value)) AS avg_value
FROM temperature
WHERE
    time >= TIMESTAMP '2025-01-01T00:00:00Z'
    AND time < TIMESTAMP '2025-01-01T00:01:00Z'
GROUP BY _time, device
ORDER BY device, _time
~~~

With the example data, LOCF carries the preceding observed value into the empty bucket; `interpolate` computes values between adjacent observations. Both transformations synthesize derived data and do not recover lost measurements. Keep raw/null results separate when auditing, calculating coverage, or detecting outages.

`date_bin_gapfill()` only generates buckets for groups identified by the query from input data. If a device has zero points in the range, do not assume the function will fabricate the entire series for that device. Use inventory/heartbeats to test completely silent devices.

## 12. Testing Irregular Series and Gap Detection

For fixed-cadence series, sort timestamps per series and compute intervals between consecutive samples:

\[
\Delta t_i = t_i - t_{i-1}
\]

If expected cadence is `10s` and allowed jitter is `±2s`:
- `8s ≤ Δt ≤ 12s`: acceptable.
- `Δt > 12s`: investigate gap.
- `Δt < 8s`: possible burst, close duplicate, or misconfigured producer cadence.

Thresholds must come from the producer's SLA, not arbitrarily inferred from the median of the broken series itself. If the entire sensor stopped emitting, the observed median will not reflect intended cadence.

An InfluxDB 3 Core SQL query can use `LAG()` to compare with the previous timestamp:

~~~sql
WITH ordered AS (
    SELECT
        device,
        time,
        LAG(time) OVER (
            PARTITION BY device
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= TIMESTAMP '2025-01-01T00:00:00Z'
        AND time < TIMESTAMP '2025-01-01T00:01:00Z'
)
SELECT
    device,
    previous_time,
    time,
    time - previous_time AS observed_gap
FROM ordered
WHERE
    previous_time IS NOT NULL
    AND time - previous_time > INTERVAL '12 seconds'
ORDER BY device, time
~~~

The query must partition by the series-identifying tag such as `device`. Without `PARTITION BY device`, points from `sensor-A` can be compared against points from `sensor-B`, creating false gaps or hiding real ones.

With Flux, you can use `elapsed()` after filtering and sorting per series to compute durations between consecutive records. Inspect group keys to ensure calculations do not cross device boundaries. With InfluxQL, aggregate by bucket and check counts/fill; never infer full cadence from a single `mean`.

### 12.1. Classifying Gaps

| Observed Pattern | Possible Interpretation | Additional Checks |
| --- | --- | --- |
| Gap equals 2× cadence | Possibly one lost sample | Check collector retries and heartbeat |
| Large gap followed by a burst | Buffer/retry flushing in bulk | Compare event time and receive time |
| Decreasing timestamps | Out-of-order data or clock skew | Check clock source, producer ID, event sequence |
| Multiple points at same timestamp | Too-coarse precision or duplicate write | Check timestamp unit and point identity |
| One device loses entire series | Device offline, bad filter, or inventory mismatch | Check heartbeat, tags, and device registry |
| Variable spacing on events | May be natural behavior | Use event count/sequence or SLA instead of fixed cadence |

For event streams, a 3-second gap followed by a 20-minute gap may be completely normal. Tests should verify event IDs/sequences, business ordering, and delivery latency. Never insert synthetic events automatically to make an event stream uniform.

## 13. Late-Arriving, Out-of-Order Data and Receive Time

Data can be written to InfluxDB after the event occurred. For example, a sensor loses connectivity for 2 minutes, buffers locally, and backfills later. Queries by event time will find the point appearing in history once the batch is written.

Test designs should track at least three timestamps:
- `event_time`: when the event actually occurred.
- `received_at`: when the collector received it.
- `queried_at`: when the system queried the data.

From there, calculate:

\[
ingest\_delay = received\_at - event\_time
\]

Tests:
1. Write a batch with older event times but recent receive time.
2. Query the historical range containing the event times before and after the batch write.
3. Verify the historical result updates.
4. Verify aggregations reflect the late point per engine/query behavior.
5. Check whether the retention policy permits writing that old timestamp.
6. Measure ingest delay and check against late-arrival thresholds.

Never use the write-request time as the event timestamp when the producer provides a reliable event time. Writing with ingest time makes charts falsely show timely arrival even when events actually occurred long ago.

For out-of-order data, do not assume network send order equals timestamp order. Raw queries in tests must sort by time; gap-detection logic must sort by event time within each series.

## 14. Testing Duplicates and Point Identity

A retry can resend the same point. InfluxDB does not necessarily store two independent rows for the same measurement/table, tag set, and timestamp. Identical field names may be updated or merged per write semantics.

Tests must isolate:
- Retry with identical payload, timestamp, and tag set.
- Retry that generates a new timestamp.
- Two producers writing the same point identity with different field values.
- Two devices at the same timestamp with different tags.
- Coarse precision causing distinct samples to collide.

Assertions should not check only HTTP request counts. Query raw points and verify point identity, field values, and timestamps. If business logic needs event deduplication by event ID, a dedicated ID mechanism is required; timestamps alone do not replace event IDs.

## 15. Minimum Test Suite and Expected Assertions

A baseline test suite can follow this table:

| Test Case | Prepared Data | Expected Assertion |
| --- | --- | --- |
| T01 — Start inclusive | Points right before start and at exact start | Only the exact-start point is included |
| T02 — Stop exclusive | Points right before stop and at exact stop | The exact-stop point is excluded |
| T03 — Adjacent ranges | Point right on boundary between A and B | Appears only in B |
| T04 — Precision seconds | Write epoch seconds with precision `s` | Query instant matches |
| T05 — Precision mismatch | Send seconds while declaring `ns` | Test detects timestamp skew |
| T06 — Empty window | Omit one sample in fixed cadence | Empty/null bucket represented accurately |
| T07 — Zero vs missing | One point with `value=0` and one empty bucket | The two cases are not conflated |
| T08 — Irregular cadence | Intervals 10s, 10s, 20s, 10s | 20s gap exceeding threshold is detected |
| T09 — Entire series absent | Inventoried device emits no points | Monitoring detects silent series |
| T10 — Late arrival | Write older event-time point after initial query | Subsequent historical query finds the point |
| T11 — Out-of-order | Write timestamps in reversed order | Query sort and gap detection remain accurate |
| T12 — Duplicate identity | Rewrite the same point identity | Result follows merge semantics, not counted as two independent points |
| T13 — Timezone offset | Same instant under `Z` and `+07:00` | Both timestamps normalize to the same instant |
| T14 — DST transition | Points before/after DST shift | No duplicated or lost UTC instants |
| T15 — Window origin | Points on both sides of bucket boundary | Bucket timestamps and membership match origin/offset |
| T16 — Fill policy | Null, previous, linear, and zero | Results match policy without hiding raw missing state |

Assertions should simultaneously verify:
- Raw point count.
- First and last timestamps.
- Expected set of timestamps, not just counts.
- Series/tag groups.
- Window count and window timestamps.
- Empty bucket count.
- Null/zero/filled values.
- Maximum gap and cadence violations.
- Event-time-to-ingest-time delay.
- Duplicate point identity.
- Re-run repeatability with the same fixture.

## 16. Integration Testing Workflow with InfluxDB

Use a dedicated test database/bucket. Never write fixtures to production and never delete production data to set up tests.

Workflow:
1. Select the exact InfluxDB version/edition and query language to be deployed.
2. Create a database or bucket with suitable test retention.
3. Write fixtures with absolute timestamps, explicit precision, and fixed tags.
4. Wait for writes to complete per the environment's durability mode.
5. Query raw points and verify timestamps/fields before testing aggregates.
6. Run boundary tests.
7. Run missing-window/fill tests.
8. Run irregular cadence, late-arrival, and duplicate tests.
9. Archive expected/actual results along with server and client versions.
10. Clean up test resources via a separate procedure after assertions are saved.

### 16.1. Writing Fixtures to InfluxDB 1.x

Example using v1 endpoint and nanosecond precision:

~~~bash
curl -i --request POST \
  "http://localhost:8086/write?db=qa&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @fixture.lp
~~~

### 16.2. Writing Fixtures to InfluxDB OSS 2.x

Example using v2 endpoint:

~~~bash
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=qa-org&bucket=qa-bucket&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary @fixture.lp
~~~

### 16.3. Writing Fixtures to InfluxDB 3 Core

Specify precision explicitly and disable partial acceptance in tests so an invalid batch is not partially written while tests proceed:

~~~bash
curl -i --request POST \
  "http://localhost:8181/api/v3/write_lp?db=qa&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary @fixture.lp
~~~

In InfluxDB 3 Core, native `/api/v3/write_lp` supports auto-precision by magnitude; tests use explicit precision for determinism. Compatibility `/write` and `/api/v2/write` follow legacy precision semantics and must not be assumed to inherit native v3 auto-detection.

## 17. Testing Telegraf and Collection Pipelines

When testing end-to-end through Telegraf, data sources and the agent can introduce jitter before points reach InfluxDB. Separate scheduler/collector errors from query/storage errors.

Test design:
- Use an input plugin with deterministic data or a custom generator.
- Set explicit collection intervals and jitter in the test config.
- Verify whether timestamps are assigned at the source or at collection time.
- Record batch/flush intervals and send times.
- Output to a test database/bucket.
- Compare raw timestamps in InfluxDB against the expected schedule.
- Briefly stop and restart the collector to observe buffering/retries.
- Send a delayed batch to verify whether event time is preserved.

If the collector flushes batches every 10 seconds while each point carries its collection timestamp, the spacing between HTTP write requests is not the data cadence. Do not use InfluxDB access logs instead of point timestamps to evaluate missing sensor data.

## 18. Testing Series Quality by Data Type

| Series Type | Expectation | Appropriate Tests | Missing Handling |
| --- | --- | --- | --- |
| Gauge: temperature, pressure, CPU | Relatively stable cadence | Missing slots, jitter, max gap, range | Keep null to detect; LOCF/interpolate only if business permits |
| Counter: total bytes, requests | Increases over time; may reset | Resets, wrap, duplicates, deltas | Do not arbitrarily fill zero/previous; detect resets and compute rates |
| Event: login, order, alert | Triggered per event | Event ID, sequence, ordering, delay | Do not fabricate events; use heartbeats or activity SLAs |
| Heartbeat | Clear periodicity | Missing heartbeats and outage duration | Emit offline state based on threshold |
| State transition | Recorded only on state change | State hold duration, transition order | LOCF can legitimately build state intervals, while retaining raw transitions |
| Batch telemetry | Sent in batches; event time may be old | Batch boundaries, partial writes, late data | Measure coverage by event time, not request time |

One fill policy cannot fit all data types. For continuous gauges, short interpolation may help visualization while retaining missing flags. For counters, filling can distort deltas and rates. For events, missingness is typically identified only via sequences, heartbeats, or business contracts.

## 19. Repeatability and Property-Based Testing

Beyond fixed fixtures, you can randomly generate timestamp sequences governed by rules:
- Fixed base cadence.
- Random jitter within allowed bounds.
- Sample drop probability.
- Some late or out-of-order points.
- Some duplicate points.
- Multiple series with distinct tags.
- Varying precisions and display timezones.

Invariants to maintain:
1. Query `[A,B)` never returns points with `time < A` or `time >= B`.
2. Queries on two adjacent intervals have no intersection at the boundary timestamp.
3. Changing display timezone does not alter UTC instants.
4. Sorting by time within each series yields deterministic gap detection results.
5. Every missing slot is determined from the cadence contract and jitter tolerance.
6. Fill/interpolation does not alter the raw point count.
7. Re-running the same fixture on the same version produces the exact same timestamps and expected results.
8. One series never bleeds into another when grouping/partitioning by tags.
9. When a late point arrives, historical raw queries reflect it within retention bounds.
10. Timestamp precision coarser than cadence can erase sample distinction; tests must detect collisions.

Save random seeds, InfluxDB versions, query texts, fixtures, and expected outputs to reproduce bugs. When a property test finds a failure, shrink the fixture to the minimal case and add it to the regression suite.

## 20. Common Mistakes in Time Testing

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Missing point at exact start | Used `>` instead of `>=` | Standardize boundary contract and test start point |
| Stop point appears twice across two batches | Used inclusive stop in both intervals | Use half-open `[start, stop)` |
| Points appear in 1970 | Seconds interpreted as nanoseconds | Declare correct precision |
| Two samples collapse into one point | Too-coarse precision caused timestamp collision | Use adequate precision and test point identity |
| First bucket timestamp precedes `WHERE` start | Windows aligned to preset boundary/origin | Check raw membership and bucket labels separately |
| Dashboard shows no row for gap | Query omits empty windows or selector drops empty tables | Use proper gap-fill semantics; check expected grid |
| Flux `fill` does not create missing rows | Flux `fill` only replaces nulls in existing rows | Use proper gap-fill or build external time grid |
| Zero treated as missing | Producer uses 0 as a sentinel | Distinguish null, absent point, and numeric 0 |
| Silent sensor triggers no alert | Querying only series that already have points | Cross-check inventory/heartbeat |
| False gaps across multiple sensors | Computing `elapsed`/`LAG` across series | Group/partition by identifying tag |
| Days with 23/25 hours | DST changes local clock | Use UTC or test wall-clock timezones explicitly |
| Late point does not appear | Wrong event-time range, retention, or write rejected | Inspect write response, retention, and event/receive times |
| Test results change every run | Using `now()` or dynamic production data | Absolute fixtures, isolated database, clock contract |
| Fill suppresses alerts | LOCF/interpolation hides outage | Keep raw nulls and measure staleness separately |

## 21. Acceptance Checklist

| Item | Question | Pass Criterion |
| --- | --- | --- |
| Contract | Are event time, cadence, and jitter defined? | Contract exists per series type |
| Fixture | Are points right before/at start and before/at stop included? | Boundaries proven |
| Range | Does query apply inclusive/exclusive bounds as intended? | No overlap between adjacent ranges |
| Precision | Is write precision declared and verified? | Timestamps match expected instants |
| Collision | Are two points rounded to the same timestamp tested? | Detects overly coarse precision |
| UTC | Are timestamps normalized to UTC? | No timezone skew |
| DST | Are DST transition regions tested if relevant? | Repeated/skipped hours handled explicitly |
| Window | Are origin, offset, and bucket labels verified? | Expected window timestamps match |
| Missing point | Are dropped samples tested? | Coverage/gaps accurate |
| Empty window | Are null, zero, and no-row distinguished? | Missingness not turned into measurement |
| Entire series | Is inventory/heartbeat cross-checked? | Silent devices detected |
| Fill | Is LOCF/interpolation semantically valid? | Raw data preserved |
| Irregular | Are gaps calculated per series? | Tag groups not mixed |
| Late data | Are older event times arriving later tested? | Historical queries update properly |
| Duplicate | Are retries with the same point identity tested? | Merge semantics understood |
| Query engine | Do InfluxQL/Flux/SQL match the version? | No misused features |
| Telegraf | Are collection time and flush time distinguished? | Cadence measured from event time |
| Repeatability | Are fixtures, versions, and seeds saved? | Regressions reproducible |
| Isolation | Do tests use dedicated buckets/databases? | No production impact |

## 22. Practice Exercises with Answers

**Exercise 1 — Boundary.** Querying from 00:00 to 00:01. Should a point at exact 00:01 appear if the contract is `[start, stop)`?

**Answer:** No. Start is inclusive, stop is exclusive. The 00:01 point belongs to the next interval.

**Exercise 2 — Precision.** A producer sends `1735689600` while InfluxDB v2 interprets timestamps as nanoseconds. What happens?

**Answer:** The timestamp is interpreted as an instant near the 1970 epoch instead of 2025. Send seconds precision or convert the timestamp to nanoseconds and declare nanosecond precision.

**Exercise 3 — Missing vs Zero.** A sensor fails to emit a sample at 00:00:20. Should `value=0` be written to keep six buckets?

**Answer:** No. 0 could be a real measurement. Keep the bucket null/missing and detect outages via cadence.

**Exercise 4 — Flux fill.** After `aggregateWindow(createEmpty: true)`, `fill(usePrevious: true)` does not generate rows for empty windows. Why?

**Answer:** Flux `fill` only replaces nulls in existing rows; it does not materialize rows for empty windows. A different gap-fill or time-grid approach is needed.

**Exercise 5 — InfluxQL fill.** When `GROUP BY time(10s)` has an empty bucket, how do `fill(null)` and `fill(previous)` differ?

**Answer:** `fill(null)` keeps the empty bucket with a null value; `fill(previous)` copies the previous bucket's value. Choose based on field semantics.

**Exercise 6 — Event stream.** A device emits events 2 seconds, 5 minutes, then 30 seconds apart. Can missing data be flagged against a 10-second cadence?

**Answer:** No, if the event stream does not have a 10-second cadence. Use event IDs, sequences, heartbeats, or business SLAs.

**Exercise 7 — Gap detection.** Two consecutive timestamps of `sensor-A` are 30 seconds apart, with 10-second cadence and ±2-second jitter. How many expected slots are missing in between?

**Answer:** Two slots, assuming the schedule aligns to a 10-second cadence and no late arrivals occur. Verify late data before declaring an outage.

**Exercise 8 — DST.** A local-time report has a repeated hour when DST ends. Why should you not rely solely on the `01:00` hour label?

**Answer:** Two distinct UTC instants share the same local hour label. Retain offsets/timezones or UTC instants to distinguish them.

**Exercise 9 — Late arrival.** A point has event time 00:00:20 but is written at 00:02. Can a historical query over 00:00–00:01 after the write see the point?

**Answer:** Yes, if the write was accepted and retention is still active. Queries filter by the point's event timestamp, not when the HTTP request arrived.

**Exercise 10 — Silent series.** `date_bin_gapfill` creates empty buckets for `sensor-A` but emits no rows for `sensor-C`, which sent zero points in the range. Why?

**Answer:** Gap-fill does not replace inventory. An expected-device list or heartbeat is needed to detect completely absent series.

## 23. Official References for Lookup

1. [InfluxDB 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — time syntax, preset boundaries, `GROUP BY time()`, and `fill()`.
2. [InfluxDB 1.x — Time zone clause](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-time-zone-clause) — UTC storage and timezone offsets in results.
3. [InfluxDB OSS 2.x — Flux range()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/range/) — inclusive start, exclusive stop.
4. [InfluxDB OSS 2.x — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — `createEmpty`, window offset, `timeSrc`/`timeDst`, and aggregate vs selector differences.
5. [InfluxDB OSS 2.x — Fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/) — `fill()` replaces nulls without creating empty windows.
6. [InfluxDB OSS 2.x — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/) — timestamp precision and choosing the right precision.
7. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/) — v1/v2/v3 precision, auto-detection, and partial writes.
8. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `date_bin`, `date_bin_gapfill`, `interpolate`, `locf`, and `date_bin_wallclock`.
9. [InfluxDB 3 Core — Fill gaps in data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/) — creating empty buckets and filling gaps in SQL.
10. [InfluxDB 3 Core — SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — time aggregation, `LAG()`, and gap-filling.

> **Testing Principle:** build fixtures with absolute timestamps, define precision and cadence by contract, use `[start, stop)` intervals for contiguous slices, verify raw points before testing aggregates, and keep missing state separate from filled values. A series is considered complete only after checking individual points, windows, and series that ought to exist.
