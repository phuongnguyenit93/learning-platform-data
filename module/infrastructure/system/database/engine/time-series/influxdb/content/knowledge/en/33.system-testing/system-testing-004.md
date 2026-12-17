# Testing Duplicate Points, Late Data, and Counter Resets

> **Chapter:** System Testing. **Scope:** building and running correctness tests for three scenarios that commonly corrupt time-series data: duplicate writes of the same point, receiving data with old or out-of-order event times, and cumulative counters resetting when a process or device restarts. Content applies to InfluxDB 1.x, 2.x, and 3; query examples distinguish InfluxQL, Flux, and SQL according to each generation's capabilities.

A time-series system can return HTTP success yet store results differently from what the application expects. Retries after timeouts can resend the same point; disconnected devices can backfill samples from hours ago; exporter restarts can reset a counter from millions back to zero. If tests only check that an endpoint returns 2xx or that row counts increase, these bugs easily slip through.

Testing must define **point identity**, **event time**, **arrival time**, **retention boundary**, and **counter reset policy** precisely. Each test needs reproducible input data, expected outcomes tailored to the exact product/version, and independent verification queries. In particular, do not apply TSM duplicate overwrite expectations to InfluxDB 3: the same point identity behaves differently across generations.

## 1. Testing Objectives

After this lesson, you can:

1. Determine when two line protocol records share the same point identity.
2. Verify whether retries/replays create duplicates or alter fields unexpectedly.
3. Distinguish duplicates with the same identity from two valid events occurring close together.
4. Test late-arriving samples, out-of-order samples, and wrong timestamp precision.
5. Verify late data inside the retention window versus data past retention.
6. Distinguish monotonic counters from gauges that can naturally rise and fall.
7. Test counter resets due to restarts, manual resets, or wraparound.
8. Compute deltas/rates accurately per InfluxQL, Flux, SQL, or Prometheus semantics.
9. Catch bugs caused by query ranges, grouping, fill, or partition keys.
10. Define pass/fail criteria that can be automated in CI or staging.

## 2. Data Model and Terminology

### 2.1 Point Identity

A line protocol point consists of measurement/table, tag set, field set, and timestamp. The field set carries the recorded values; it is not part of point identity.

| Component | Role in Point Identification | Example |
|---|---|---|
| Measurement (v1/v2) or table (v3) | Point namespace | `cpu`, `http_requests` |
| Tag set | Dimension/series group | `host=api-01,region=ap-southeast` |
| Timestamp | Observation instant | `1735689600000000000` |
| Field set | Point payload data | `usage=0.7,requests=100i` |

Two records with the same measurement/table, tag set, and timestamp share a duplicate identity regardless of whether their field sets match or differ. Adding a new field does not make a point a different point. Changing a tag or timestamp creates a different identity.

### 2.2 Event Time and Arrival Time

- **Event time:** when the event actually occurred at the sensor, host, or application.
- **Arrival time:** when the agent, broker, or InfluxDB received the event.
- **Processing time:** when the pipeline processed or finished writing the batch.

When a device goes offline and backfills later, arrival time might be 14:00 while event time is 09:00. InfluxDB indexes and queries time-series by the point's timestamp; if a client omits the timestamp, the server assigns the current time and loses the original event time. Tests must track both concepts, at least in the test harness or delivery logs.

### 2.3 Counters and Gauges

| Metric Type | Value Rules | Example | How to Test |
|---|---|---|---|
| Counter | Cumulative, generally non-decreasing; may reset on process restart or wrap | Total HTTP requests, bytes sent | Increases, resets, missing samples, wraparound |
| Gauge | Current value can rise or fall naturally | CPU utilization, temperature, queue depth | Normal rises/falls, spikes, missing samples |

Never apply counter-reset handling to gauges. A temperature dropping from 80 to 30 is not a counter reset; it can be completely valid data.

## 3. Preparing Test Fixtures and Environments

### 3.1 Lock the Contract Before Running

Record in the test manifest:

- InfluxDB product/edition/version and storage engine.
- Database/bucket, measurement/table, and retention.
- Tag keys, field keys, and data types.
- Timestamp source, timezone, and precision.
- API endpoint and write options.
- Query language and query version.
- Expected behavior for duplicates, late writes, resets, and wraparound.
- Visibility wait window before data becomes queryable after write.

Do not reuse the exact same fixture across all generations without adjusting expected results. InfluxDB 1.x/2.x TSM and InfluxDB 3 have different duplicate conflict semantics.

### 3.2 Stable Test Data

Use a dedicated tag such as `test_run=run-20261207-a` or a dedicated database for data isolation. Do not assign a fresh random tag value on every retry, because then each retry creates a different series/point and the test no longer verifies duplicate identity.

Example line protocol for a sensor metric:

```text
sensor_reading,device_id=sensor-01,site=lab temperature_c=23.5,humidity_pct=61.2 1765101600000000000
```

The example timestamp is in Unix nanoseconds. If using seconds/milliseconds timestamps, pass the matching precision to the API. InfluxDB 3 Core can infer precision by magnitude on its native write API; tests should specify precision explicitly so small fixtures are not misinterpreted.

### 3.3 Clocks and Ordering

Synchronize the data generator's clock via NTP or a controlled time source. In tests, generate fixed timestamps rather than calling `now()` across multiple places; if testing clock skew, intentionally offset the clock in the fixture and record the offset. When querying, always include `ORDER BY time` or `ORDER BY time, tag` as appropriate. Do not infer storage ordering from HTTP request submission order.

### 3.4 Isolation and Cleanup

Prefer a dedicated test database/bucket. If using a shared namespace, every fixture must include a test-identifying tag and run timestamp. Clean up scoped data after archiving evidence; avoid broad `DROP`/delete commands that could wipe real telemetry. Do not use delete operations to reset state if the test itself is evaluating retention or duplicate behavior.

## 4. Duplicate Points: Semantics Differ by Generation

### 4.1 InfluxDB 1.x and 2.x (TSM)

In InfluxDB 1.x/2.x, point identity is defined by measurement, tag set, and timestamp. When writing a point with a duplicate identity:

- New field keys are merged with existing field keys.
- If a field key collides, the value from the newer write overwrites the old value.
- Fields omitted in the new write are retained from the prior point.
- Rewriting the identical payload is generally idempotent regarding final field state, though you should still check series counts, shards, and query output.

Example:

```text
# Write 1
cpu,host=api-01 usage=0.70,idle=0.30 1765101600000000000

# Write 2: same measurement, tags and timestamp
cpu,host=api-01 usage=0.75 1765101600000000000
```

After the second write, the point has `usage=0.75` and still keeps `idle=0.30`. Tests must verify both the overwritten field and the non-resent field.

### 4.2 InfluxDB 3

InfluxDB 3 also identifies points by table, tag set, and timestamp; field sets of duplicate writes are merged. However, when multiple writes set the same field to different values, InfluxDB 3 does not guarantee which value is kept. Queries may return any of the versions depending on buffers, snapshots, compaction, write rate, and ingest nodes in a cluster.

Therefore, tests on InfluxDB 3 **must not assert that the second write always wins**. Proper assertions are:

- Point identity is resolved as expected.
- Field sets are merged per product semantics.
- No last-write-wins assumption is made on conflicting fields.
- The application does not rely on duplicate overwrites to represent latest state.

If all changes must be preserved, use append-only points with unique timestamps and query the latest point. If you need to know when a change occurred, store an extra `last_change_timestamp` field or event sequence from the business source.

### 4.3 Expected Behavior Table

| Test Case | InfluxDB 1.x/2.x | InfluxDB 3 |
|---|---|---|
| Same identity, identical field set | One point; values unchanged | One identity; field set merged |
| Same identity, additional new field | New field unioned into point | New field merged |
| Same identity, same field key with different value | Newer write wins | Final value non-deterministic |
| Same measurement/table, different tag set | Separate point | Separate point |
| Same measurement/table, different timestamp | Separate point | Separate point |
| Same identity plus extra `version` field | Still a duplicate | Still a duplicate |

## 5. Reproducible Duplicate and Retry Tests

### 5.1 Identity Test Suite

Create the following lines with matching tags and timestamp:

```text
# A: initial point
cpu,host=api-01,test_run=dup-01 usage=0.70,idle=0.30 1765101600000000000

# B: exact replay of payload A
cpu,host=api-01,test_run=dup-01 usage=0.70,idle=0.30 1765101600000000000

# C: same identity, additional field
cpu,host=api-01,test_run=dup-01 usage=0.75,temperature=48.2 1765101600000000000

# D: same identity, conflicting usage field
cpu,host=api-01,test_run=dup-01 usage=0.80 1765101600000000000

# E: different tag
cpu,host=api-02,test_run=dup-01 usage=0.80 1765101600000000000

# F: different timestamp
cpu,host=api-01,test_run=dup-01 usage=0.80 1765101600000000001
```

Execute line by line or in batches per scenario. To test write ordering, send the next request only after the previous request receives a success response; on InfluxDB Cloud (TSM), wait for data visibility before concluding a query is missing points, as writes can be eventually consistent.

### 5.2 Expected Assertions

| Assertion | InfluxDB 1.x/2.x | InfluxDB 3 |
|---|---|---|
| A then B | Replay leaves field values unchanged | Replay produces same identity, field values unchanged |
| A then C | `idle` remains, `usage` matches C, `temperature` added | Field set merged; do not assert conflicting value if present |
| A then D | `usage=0.80`, `idle` remains | `usage` may be any of the conflicting values; do not assert last-write-wins |
| E | Separate point due to different tag | Separate point due to different tag |
| F | Separate point due to different timestamp | Separate point due to different timestamp |

Do not mechanically compare `COUNT(*)` against submission count. Duplicate identities typically do not create extra independent points; however, queries counting field rows or grouping by fields may return differing counts. Verify by reading individual fields, tag sets, and timestamps.

### 5.3 Verification Queries

**InfluxQL (InfluxDB 1.x or compatibility API):**

```sql
SELECT "usage", "idle", "temperature"
FROM "cpu"
WHERE "host" = 'api-01'
  AND "test_run" = 'dup-01'
  AND time >= '2025-12-07T10:00:00Z'
  AND time <  '2025-12-07T10:00:00.000000001Z'
```

**Flux (InfluxDB 2.x):**

```flux
from(bucket: "telemetry")
  |> range(
      start: 2025-12-07T09:59:59Z,
      stop: 2025-12-07T10:00:01Z
  )
  |> filter(fn: (r) =>
      r._measurement == "cpu" and
      r.host == "api-01" and
      r.test_run == "dup-01"
  )
  |> pivot(
      rowKey: ["_time"],
      columnKey: ["_field"],
      valueColumn: "_value"
  )
```

**SQL (InfluxDB 3):**

```sql
SELECT time, host, usage, idle, temperature
FROM cpu
WHERE host = 'api-01'
  AND test_run = 'dup-01'
  AND time >= '2025-12-07T10:00:00Z'
  AND time <  '2025-12-07T10:00:00.000000001Z'
ORDER BY time
```

The v3 example uses a one-nanosecond range to isolate the timestamp. When writing fixtures with another precision, adjust the range to match the actual timestamp and submitted precision.

### 5.4 Testing Idempotency on Retry After Timeout

Simulate the case where the server accepted the write but the client lost the response:

1. Send batch A.
2. Intentionally disconnect or time out the client before it records the response.
3. Resend exact payload A with the same tags and timestamps.
4. Query back and compare against expected product behavior.
5. Verify the agent/broker did not generate new timestamps or new tags on retry.

For TSM, retrying the same identity keeps the final field state reproducible if the payload is immutable. For InfluxDB 3, replaying identical payloads is safer than replaying conflicting versions; never use retries as a way to update values at the same timestamp.

## 6. Testing Late Data and Out-of-Order Writes

### 6.1 Three Scenarios to Keep Separate

- **Late arrival:** event occurred at T1 but reaches the database at T3.
- **Out-of-order arrival:** sending event time T3 before T1, then sending T2.
- **Historical backfill:** writing a known past time range, usually in batches/partitions.

All three involve timestamps older than receive time, but their causes and risks differ. Tests must record `event_time`, `arrival_time`, `batch ID`, and emitter source to identify which samples arrived late.

### 6.2 Out-of-Order Fixture

Assume a sensor samples every minute. Send in the following arrival order:

```text
# Arrival 1: event time 10:03
sensor_reading,device_id=sensor-01,test_run=late-01 temperature_c=23.8 1765101780000000000

# Arrival 2: event time 10:01 (late)
sensor_reading,device_id=sensor-01,test_run=late-01 temperature_c=23.1 1765101660000000000

# Arrival 3: event time 10:02 (late)
sensor_reading,device_id=sensor-01,test_run=late-01 temperature_c=23.4 1765101720000000000
```

Once all three writes succeed and become queryable, results under `ORDER BY time` must be 10:01, 10:02, 10:03 with their corresponding values. Arrival order must neither alter event timestamps nor cause the test harness to pre-sort payloads before sending.

### 6.3 Late Data and Retention

A write with an old timestamp is not necessarily rejected. What matters is whether the timestamp lies within the retention window and whether the product allows querying that data.

| Generation | Behavior to Test |
|---|---|
| InfluxDB 1.x/2.x TSM | Points belong to shards by timestamp; retention enforcement drops expired shard groups periodically, not necessarily at the exact expiry instant |
| InfluxDB 3 Core | May accept writes at any timestamp; database retention filters expired points out at query time, even though files may remain in storage until cleanup |
| InfluxDB 3 Enterprise/Clustered | Verify database/table retention and garbage collection for the exact edition; expired data is no longer queryable even if physical cleanup happens later |

In InfluxDB 2.x, retention enforcement runs periodically by default; data in a shard group remains queryable until the shard group is dropped. In InfluxDB 3 Core, retention is applied at query time; the retention period is configured at database creation and cannot be changed afterward. Therefore, do not use physical file deletion timing as a shared assertion across versions.

### 6.4 Testing Retention Boundaries

Create a test database/bucket with a known retention, such as 24 hours. Create three points:

- `inside`: current timestamp minus 23 hours.
- `boundary`: timestamp right at or near current minus 24 hours.
- `expired`: current timestamp minus 25 hours.

Write all three and query them individually. Expect `inside` to be queryable and `expired` not queryable when beyond retention. For `boundary`, document inclusive/exclusive rules and clock drift; avoid boundary-hugging timestamps unless clocks are synchronized. Re-run queries after the TSM retention enforcement cycle to verify shard group deletion.

In InfluxDB 3 Core, expired points can be filtered from queries even while underlying objects remain briefly. Test query visibility and physical cleanup as two separate assertions.

## 7. Testing Timestamps, Late Arrivals, and Precision

### 7.1 Writing Data with Old Event Times

In tests, send line protocol with timestamps older than the newest point yet still within the retention window. After writing, query the entire time span and verify the point appears at its event time, not arrival time.

Example writing to InfluxDB OSS 2.x:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=ORG&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary @late-points.lp
```

Example writing to InfluxDB 3 Core native API:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-binary @late-points.lp
```

Use explicit timestamps and matching payload precision. If using InfluxDB 3 v1/v2 compatibility endpoints, follow those APIs' precision syntax; do not mechanically apply native v3 precision names.

### 7.2 Assertions for Late Data

- Points with old timestamps inside retention remain queryable.
- Queries sort by event time regardless of request order.
- Late-arriving samples fall into the time bucket containing their event time, not arrival time.
- A late point sharing measurement/table, tags, and timestamp with an existing point must be classified as a duplicate, not a new event.
- Points outside retention must not appear in queries per product semantics.
- Write responses and query visibility are checked separately if the service uses eventual consistency.

For InfluxDB 2.x, Cloud and OSS do not share identical read-after-write timing: Cloud documentation describes asynchronous writes and eventual consistency; in Cloud tests, wait for read-after-write under a defined condition rather than querying once immediately and claiming missing data. On self-managed OSS, the write API processes synchronously and returns 2xx once points are committed.

### 7.3 Timestamp Precision Collisions

If a source emits two distinct samples in the same series but the client writes timestamps at too coarse a resolution, both samples can round to the same timestamp and become duplicate identities.

For example, a device samples 200 microseconds apart while the client writes at millisecond precision. Depending on rounding, two samples may collide onto the same timestamp. Tests should:

1. Generate two events with event times closer than the chosen precision.
2. Write with coarse precision and check whether their identities collide.
3. Rewrite with sufficiently fine precision and compare.
4. Check queried point/field values per version semantics.
5. Select the coarsest precision that still preserves uniqueness for observations that must remain distinct.

Do not artificially inflate precision if the source lacks that accuracy. If two genuinely distinct business events share the same timestamp, the source system needs an event sequence/identity; never inject high-cardinality tags solely to evade duplicates.

### 7.4 Late Data and Time-Window Aggregates

Tests must not check only raw points. If a pipeline downsamples or queries use time windows, write a late point into a past bucket and verify that the bucket's aggregate updates according to system policy.

- Run the aggregate before sending the late point and save the baseline result.
- Send the late point into the same time window.
- Re-run the aggregate once the write becomes queryable.
- Verify count/sum/mean update accurately.
- Check whether tasks/continuous queries/rollups re-run or support historical backfill.

InfluxDB does not automatically ensure every external downsampling pipeline recomputes old buckets. If an application uses tasks or jobs that process only the latest window, specifically test late-data correction and backfill for that job.

## 8. Testing Monotonic Counters and Resets

### 8.1 Defining the Reset Policy

A counter is a cumulative value from a starting point. When a service restarts, the counter may return to 0 or an initial value. A sample pair with a negative delta may indicate:

- Counter reset due to process restart.
- Counter wraparound upon reaching a finite counter limit.
- Out-of-order data.
- Overwritten or corrected point.
- Instrumentation bug causing an invalid counter decrease.

Do not automatically treat every negative delta as a valid reset. When possible, record process start time, boot ID, or a reset event to distinguish restarts from corrupt data. Keep series identity stable by host/instance; putting boot ID into a tag creates a brand-new series on every restart, forcing queries to aggregate across those series.

### 8.2 Counter Fixture

Use one host with an increasing request counter that resets on process restart:

```text
http_counter,host=api-01,test_run=counter-01 requests=1000i,process_start_time=1765098000i 1765101600000000000
http_counter,host=api-01,test_run=counter-01 requests=1250i,process_start_time=1765098000i 1765101660000000000
http_counter,host=api-01,test_run=counter-01 requests=1600i,process_start_time=1765098000i 1765101720000000000
http_counter,host=api-01,test_run=counter-01 requests=50i,process_start_time=1765101780i 1765101780000000000
http_counter,host=api-01,test_run=counter-01 requests=300i,process_start_time=1765101780i 1765101840000000000
```

At the fourth sample, `process_start_time` changes and `requests` drops from 1600 to 50. This is the restart signal in the fixture. The next sample rises from 50 to 300.

### 8.3 Mandatory Counter Test Cases

| Case | Data | Expected |
|---|---|---|
| Monotonic | 100 → 150 → 240 | Deltas 50 and 90 |
| Reset to zero | 100 → 150 → 0 → 20 | Mark reset; do not emit negative delta |
| Reset to non-zero initial | 100 → 150 → 5 → 25 | Use reset metadata or chosen policy |
| 32-bit wraparound | 4,294,967,290 → 3 | Delta across wrap is 9 if counter is unsigned 32-bit |
| Missing sample | 100 → 130 → 210 | Deltas 30 and 80; rate uses actual elapsed time between samples |
| Out of order | 100@T1, 210@T3, 130@T2 | Sort by event time before computing deltas |
| Two hosts | Host A and Host B have separate counters | Never use Host A's previous value for Host B |
| Gauge decrease | 80 → 30 | Preserve negative delta if measuring a gauge; do not apply reset logic |

## 9. Verification Queries for Counters by Query Engine

### 9.1 InfluxDB 3 SQL: LAG and GREATEST

InfluxDB 3 SQL has no direct built-in equivalent to Flux `increase()` or InfluxQL `NON_NEGATIVE_DIFFERENCE()`. Documentation demonstrates using the `LAG` window function to retrieve the previous sample and `GREATEST` to clamp negative deltas.

```sql
WITH ordered AS (
  SELECT
    time,
    host,
    requests,
    LAG(requests) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS prev_requests
  FROM http_counter
  WHERE test_run = 'counter-01'
)
SELECT
  time,
  host,
  requests,
  prev_requests,
  GREATEST(requests - prev_requests, 0) AS non_negative_delta
FROM ordered
ORDER BY host, time
```

With fixture 1000, 1250, 1600, 50, 300, deltas under this policy are NULL/0, 250, 350, 0, and 250 respectively. The reset sample `50` yields `0`; the query does not count the increase from 0 to 50. This is an “ignore reset transition” policy, not always the true total requests.

### 9.2 Reset-to-Zero Policy When Confirmed Counter Restarts from 0

If instrumentation confirms a process restart and the counter starts from 0, post-reset increment can be counted using the current value. Use `process_start_time` or a reset marker to confirm restarts:

```sql
WITH ordered AS (
  SELECT
    time,
    host,
    requests,
    process_start_time,
    LAG(requests) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS prev_requests,
    LAG(process_start_time) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS prev_start_time
  FROM http_counter
  WHERE test_run = 'counter-01'
)
SELECT
  time,
  host,
  requests,
  CASE
    WHEN prev_requests IS NULL THEN NULL
    WHEN process_start_time <> prev_start_time THEN requests
    WHEN requests < prev_requests THEN requests
    ELSE requests - prev_requests
  END AS requests_increase
FROM ordered
ORDER BY host, time
```

With the fixture above, deltas are NULL, 250, 350, 50, 250. The `process_start_time` branch signals restarts; the `requests < prev_requests` branch acts as a fallback reset detector when metadata is incomplete. Use this branch only when counters reset to 0 or a known reset baseline. If resets start at a non-zero value, subtract the actual reset baseline.

### 9.3 Wraparound with a Known Maximum

If a counter is unsigned 32-bit and wraps after 4,294,967,295, the delta across wraparound is calculated as:

```text
delta = (4294967295 - previous) + 1 + current
```

For example, with `previous = 4,294,967,290` and `current = 3`, delta is 9. Do not apply this formula if the counter is actually 64-bit, signed, or resetting on restart; first verify the counter's width and instrumentation limits.

### 9.4 Flux on InfluxDB 2.x

Flux provides `increase()`, returning the cumulative sum of non-negative differences between consecutive values. This is how counter resets/wraps are tested under Flux semantics:

```flux
from(bucket: "telemetry")
  |> range(
      start: 2025-12-07T09:59:00Z,
      stop: 2025-12-07T10:05:00Z
  )
  |> filter(fn: (r) =>
      r._measurement == "http_counter" and
      r._field == "requests" and
      r.host == "api-01"
  )
  |> sort(columns: ["_time"])
  |> increase()
```

Verify the exact Flux version and grouping before adding to a test suite. `increase()` is a cumulative transformation; do not compare it directly against individual SQL deltas—compare at the same aggregation level (per-sample delta or cumulative total).

### 9.5 InfluxQL on InfluxDB 1.x

InfluxQL provides `NON_NEGATIVE_DIFFERENCE()` and `NON_NEGATIVE_DERIVATIVE()` to compute non-negative differences or rates between consecutive samples. Example:

```sql
SELECT NON_NEGATIVE_DIFFERENCE("requests")
FROM "http_counter"
WHERE time >= '2025-12-07T09:59:00Z'
  AND time <  '2025-12-07T10:05:00Z'
  AND "host" = 'api-01'
```

To test rates, verify units against the actual interval and how the query groups time windows. Do not assume `NON_NEGATIVE_DIFFERENCE`, Flux `increase`, and SQL `GREATEST` yield identical outputs at reset points; they have distinct semantics and must be compared per the chosen policy.

### 9.6 Prometheus Counter Semantics

If data comes from a Prometheus exporter or is cross-checked against PromQL, verify with:

```promql
increase(http_requests_total{instance="api-01"}[5m])
rate(http_requests_total{instance="api-01"}[5m])
resets(http_requests_total{instance="api-01"}[5m])
```

Prometheus `rate()`/`increase()` automatically adjust for counter resets and extrapolate to time range boundaries; `increase` results can be floats even when counters increment by integers. Do not demand exact equality with raw delta sums when windows, scrape intervals, or extrapolation differ. Use identical raw samples and time windows when comparing.

### 9.7 Avoiding Skew from LAG Missing Pre-Window Samples

If you filter the time range too early before calling `LAG`, the first sample in the window lacks a previous value for comparison. In SQL, compute `LAG` over a dataset containing at least one sample prior to the start time, then filter results in an outer query. In tests, place a sample right before the boundary to verify first-window calculations.

## 10. Comprehensive System Test Matrix

The matrix below helps ensure no critical combinations are missed. Each test should run on the exact deployed product/version, and duplicate conflicts must run separately per generation.

| ID | Scenario | Action | Main Assertion |
|---|---|---|---|
| DUP-01 | Exact payload replay | Write twice with same identity and field values | One identity; values unchanged |
| DUP-02 | Merge fields | Write second time with new field key | Field set unioned per semantics |
| DUP-03 | Field conflict on TSM | Write same identity, new field value | Newer write wins |
| DUP-04 | Field conflict on v3 | Write same identity, different field value | Do not assert winning value; confirm app does not rely on overwrite |
| DUP-05 | Different tag | Change host/device tag | Different point identity |
| DUP-06 | Different timestamp | Keep tags, change timestamp | Different point identity |
| DUP-07 | Timestamp precision collision | Write two close events with coarse precision | Collision detected or absence verified |
| LATE-01 | Out-of-order | Send T3, T1, T2 | Time query returns T1, T2, T3 |
| LATE-02 | Late within retention | Write old event time still within limit | Point queryable at event time |
| LATE-03 | Past retention | Write timestamp outside retention | Absent from query per product semantics |
| LATE-04 | Retention boundary | Write near expiry boundary | Matches boundary and clock rules |
| LATE-05 | Late into past aggregate | Backfill point into older bucket | Rollup/aggregate query updates or backfill runs |
| CNT-01 | Steady counter | Write monotonic sequence | Deltas/rates accurate |
| CNT-02 | Reset to 0 | Counter drop with restart marker | Reset recognized; no negative delta |
| CNT-03 | Reset without marker | Counter drop lacking metadata | Classified as anomaly; not assumed restart |
| CNT-04 | Wraparound | Exceed finite counter max | Delta matches known modulus |
| CNT-05 | Missing sample | Time gap present | Deltas accurate; rate uses real elapsed time |
| CNT-06 | Multi-host | Interleave samples from multiple hosts | `LAG` partitioned separately, series not mixed |
| CNT-07 | Gauge decrease | Gauge naturally drops | Decrease preserved, not suppressed by reset filter |
| CNT-08 | Out-of-order samples | Counter arrives out of order | Deltas computed by event time after sorting |

Do not merge all tests into a single fixture. When a test fails, you must know whether the bug lies in duplicate identity, timestamps, retention, or counter semantics.

## 11. Organizing the Test Harness

### 11.1 Each Test Case Needs Data and an Oracle

An automated test case should specify:

- ID and objective.
- Product/version/API.
- Database/bucket and measurement/table.
- Line protocol fixture and send order.
- Timestamp precision and timezone.
- Expected point identities.
- Expected field values or non-deterministic policy.
- Verification query.
- Timeout/wait condition for read-after-write.
- Cleanup scope.

For InfluxDB 3 duplicate field conflicts, the oracle must express “value non-deterministic / must not rely on” rather than expecting a literal value. The right test here verifies the application does not use overwrites to maintain latest state.

### 11.2 Execution Sequence

1. Create test namespace and record version/retention/config.
2. Write baseline fixture; save payload hash and response.
3. Send duplicate/replay or late/counter fixtures in the exact arrival order.
4. Record every response status and response body, including warnings/partial rejections.
5. Wait until query visibility is reached; poll with a timeout rather than a fixed sleep.
6. Run verification queries with fixed time ranges.
7. Canonicalize results by tag set and timestamp before comparing.
8. Evaluate expected results per product/version.
9. Save PASS/FAIL report, raw query outputs, and logs.
10. Clean up the test namespace once evidence is saved.

If a write returns HTTP 400, inspect the body to determine whether the entire batch was rejected or partially written. Do not blindly retry a partial batch, as that resends already-accepted points.

### 11.3 Duplicate Test Pseudocode

```text
given fixture A with identity (measurement, tags, timestamp)
write A
wait until A is queryable
write A again
wait until write visibility is confirmed
actual = query point by exact identity
assert actual identity exists
assert actual fields match version-specific duplicate semantics
record request IDs, responses, query result and version
```

### 11.4 Late-Arrival Test Pseudocode

```text
given points P1@T1, P2@T2, P3@T3 where T1 < T2 < T3
send P3 first
send P1 second
send P2 third
wait until all writes are queryable
actual = query [T1, T3] ORDER BY time
assert timestamps(actual) == [T1, T2, T3]
assert values(actual) == [value1, value2, value3]
assert arrival order did not replace event time
```

### 11.5 Counter Reset Test Pseudocode

```text
given one host with counter samples 1000, 1250, 1600, 50, 300
mark process restart between 1600 and 50
write samples with event timestamps
query ordered samples and previous values
calculate delta using the selected reset policy
assert no negative delta is counted as a normal increase
assert post-reset increase matches policy (0 or 50)
assert host partitions are independent
```

## 12. End-to-End Testing Through Telegraf and Ingest Pipelines

If data passes through Telegraf, a broker, or a processor before reaching InfluxDB, tests must run at both levels: directly against the database and end-to-end across the pipeline. A fixture valid when sent directly may have its timestamp altered, field type changed, or points filtered/aggregated before reaching the output.

### 12.1 Verifying Telegraf Preserves Identity

- Verify measurement/table, tags, and timestamps after processors.
- Verify every retry keeps original event time and tag sets intact.
- Verify collecting the same event twice does not inject random tags.
- Check that field types do not change across scrapes.
- Check output buffers, retries, and dropped metrics when the destination is temporarily unreachable.
- If using aggregators, document whether they convert counters into deltas or reset state between flushes.

In tests, capture the line protocol right before output if the pipeline allows safe debugging. Compare this payload against the raw fixture to spot changes made by processors or serializers.

### 12.2 Simulating Restarts and Outages

1. Start sending an increasing counter through the agent.
2. Restart the service/exporter and verify the counter reset marker or `process_start_time` changes.
3. Temporarily break network connectivity to InfluxDB while the source continues emitting metrics.
4. Restore connectivity and verify the agent backfills with original timestamps.
5. Compare raw samples before and after the outage to catch duplicates, gaps, or newly assigned timestamps.
6. Check that buffers do not overflow or drop older data.
7. Query counter increase once the backlog finishes draining.

If an agent restart wipes an in-memory buffer, tests must detect the gap and report the exact durability limit. Do not expect the database to recover samples the client never sent.

### 12.3 Verifying Retries Do Not Change Timestamps

A common bug is a client generating a fresh timestamp on every retry. Then the two requests no longer share a point identity, and duplicate tests miss the replay. Event IDs, payloads, and timestamps must be generated once at the producer and kept identical across all retries.

## 13. Evidence, Logs, and Result Reporting

A PASS result must be reproducible. Store at minimum:

| Evidence | Contents |
|---|---|
| Environment | Product/edition/version, build, storage engine |
| Test identity | Run ID, test ID, database/bucket, measurement/table |
| Fixture | Line protocol, timestamp precision, payload hash |
| Delivery | Request ID, arrival order, HTTP status, response body, retries |
| Query | Query language, query text/version, time range |
| Result | Rows/points, fields, tags, timestamps, aggregates |
| Policy | Duplicate semantics, retention, counter reset/wrap policy |
| Timing | Event time, arrival time, query-visible time, duration |
| Outcome | PASS/FAIL, expected vs actual, defect link, owner |

Never write API tokens or secrets into logs or test reports. If a response body contains sensitive line protocol, redact per policy before archiving artifacts.

### 13.1 Sample Test Report

```yaml
test_run:
  id: influx-system-test-2026-12-07-01
  product: influxdb-3-core
  version: "3.x"
  database: telemetry_test
  timestamp_precision: nanosecond

cases:
  - id: DUP-01
    scenario: exact-replay
    expected: same-point-identity
    result: PASS

  - id: DUP-04
    scenario: conflicting-field-overwrite
    expected: non-deterministic-value
    result: PASS

  - id: LATE-02
    scenario: late-write-inside-retention
    expected: queryable-at-event-time
    result: PASS

  - id: CNT-02
    scenario: counter-reset-to-zero
    reset_policy: count-current-after-confirmed-restart
    expected_delta: 50
    result: PASS
```

The template above illustrates structure only. Actual results must come from real test runs, never copied default PASS values. For non-deterministic conflict tests on InfluxDB 3, PASS means the system does not depend on a specific overwrite value and preserves business behavior by design.

## 14. Failure Injection and Negative Tests

Alongside normal fixtures, inject intentional faults in test environments:

- **Timeout after server receives write:** retry same payload and confirm identity stays unchanged.
- **Outage before server receives write:** verify retry/backoff and zero gaps after recovery.
- **Partial batch rejection:** send a batch with one invalid line; check response body, accepted/rejected counts, and targeted retry.
- **Wrong timestamp precision:** send millisecond timestamps while declaring nanoseconds; detect skewed times.
- **Clock skew:** shift event clock by several minutes; check late/future data alerts.
- **Retention boundary:** send points just inside and just outside retention.
- **Counter restart without marker:** create a negative delta without `process_start_time`; test must flag anomaly rather than assuming restart.
- **Counter wrap:** verify modulus matches counter width.
- **Field type conflict:** write counter sometimes as integer, sometimes as float/string; verify errors are caught rather than silently skewing queries.
- **Duplicate within same batch:** send two lines with the same identity in one payload; verify API/version semantics and error handling.

Negative tests must verify errors are observed and classified. Do not merely assert non-2xx responses; determine which data was written, which was rejected, and whether retries are safe.

## 15. System Acceptance Criteria

Use the following gates before releasing a pipeline:

1. Duplicate replays are handled per product/version semantics; no last-write-wins assumptions where unguaranteed.
2. Tag/timestamp changes produce distinct identities as expected; field set unions are verified.
3. Late data within retention appears at exact event time.
4. Data past retention does not appear in queries; physical cleanup is checked separately per version.
5. Timestamp precision does not cause unintended collisions.
6. Monotonic counters produce accurate deltas/rates; resets and wraparounds are classified per chosen policy.
7. Gauge drops are not treated as counter resets.
8. `LAG`/window queries partition properly by host/device and include pre-window samples when needed.
9. Telegraf/broker retries preserve event timestamps and do not silently drop buffers.
10. All test evidence includes version, fixture, query, and expected policy for reproducibility.

If any gate fails, hold the rollout; fix instrumentation, ingest path, retention, or queries and re-run the relevant tests. Never relax expected results simply to turn a test PASS.

## 16. Common Testing Mistakes

1. **Counting only requests or HTTP 2xx.** Write success does not prove point identity and field values are right.
2. **Treating the field set as part of identity.** Adding a field does not create a new point; matching measurement/table, tags, and timestamp remains a duplicate.
3. **Applying TSM expectations to InfluxDB 3.** TSM conflicts favor newer writes; v3 conflicts are non-deterministic.
4. **Retrying with a fresh timestamp.** Every retry creates a new identity and can duplicate data.
5. **Adding a random tag per attempt.** Tests accidentally turn duplicates into distinct series.
6. **Sending timestamps with a mismatched precision declaration.** Data can land years away from reality.
7. **Using arrival time instead of event time.** Late data lands in the current bucket and corrupts history.
8. **Concluding a late write was lost because an immediate query missed it.** Cloud/TSM can be eventually consistent; use proper read-after-write waits.
9. **Ignoring retention during historical writes.** Writes may succeed while out-of-retention points remain unqueryable.
10. **Waiting for physical file deletion to test retention.** TSM drops shard groups periodically; v3 can filter at query time prior to cleanup.
11. **Treating negative deltas as counter increases.** Restarts/wraps need explicit policies; negative gauge moves are not errors.
12. **Using `GREATEST(delta, 0)` and claiming full post-reset accounting.** This discards the counter value at the reset sample; counting from zero requires reset markers and a different policy.
13. **Aggregating multiple hosts before computing rates.** Reset detection must run per series before aggregation.
14. **Filtering time ranges before calling `LAG`.** The first sample in the window lacks a previous value.
15. **Comparing Prometheus `increase` directly against SQL deltas.** Prometheus extrapolates ranges; SQL deltas compare sample pairs—semantics differ.
16. **Failing to save raw fixtures and response bodies.** Partial writes or retry failures become irreproducible.

## 17. Checklist for Testing Duplicate Points, Late Data, and Counter Resets

- [ ] Recorded InfluxDB product, edition, version, and storage engine.
- [ ] Identified database/bucket, measurement/table, and retention.
- [ ] Defined point identity by measurement/table, tag set, and timestamp.
- [ ] Kept fixture tag sets and timestamps fixed across retries.
- [ ] Tested exact payload replay.
- [ ] Tested duplicates adding new fields and field set union.
- [ ] Tested same-field conflicts per version semantics.
- [ ] Avoided asserting last-write-wins for InfluxDB 3.
- [ ] Verified different tags and different timestamps create distinct identities.
- [ ] Tested timestamp precision collisions.
- [ ] Distinguished event time from arrival/processing time.
- [ ] Sent out-of-order fixtures and queried ordered by timestamp.
- [ ] Tested late points inside the retention window.
- [ ] Tested points right at retention boundaries.
- [ ] Tested points outside retention and verified query visibility.
- [ ] Separated query visibility from physical cleanup.
- [ ] Tested late points updating past aggregates/rollups.
- [ ] Distinguished counters from gauges.
- [ ] Tested monotonically increasing counters.
- [ ] Tested resets with restart markers/`process_start_time`.
- [ ] Tested resets without markers and classified anomalies.
- [ ] Tested wraparound with exact maximum values.
- [ ] Tested missing samples and rates over actual elapsed time.
- [ ] Tested multiple hosts/devices to ensure independent partitions.
- [ ] Tested InfluxQL/Flux/SQL/PromQL per their exact semantics.
- [ ] Verified Telegraf/broker retries preserve event timestamps.
- [ ] Saved response statuses/bodies, fixture hashes, and query outputs.
- [ ] Produced test reports recording product/version, policy, and results.
- [ ] Defined PASS/FAIL criteria and rerun workflows on failures.

## 18. Conclusion

Duplicate testing must be grounded in point identity, not request counts. InfluxDB 1.x/2.x TSM merges field sets and lets newer writes win on conflicting field keys; InfluxDB 3 merges fields without guaranteeing which conflicting value is retained. Retries must therefore keep payloads immutable, while stateful records require append-only writes or an explicit version/event model.

Late-data testing must separate event time from arrival time and verify timestamp precision, retention, and query windows. Old points may still be accepted while remaining unqueryable if outside retention; physical deletion timing differs by engine. Counter testing must handle resets, wraparound, and missing samples via metadata and policy, without applying counter logic to gauges. SQL `LAG`, Flux `increase`, InfluxQL `NON_NEGATIVE_DIFFERENCE`, and Prometheus `increase`/`rate` do not share identical semantics, so expected results must be written per query engine.

A solid system test suite keeps fixtures fixed, runs against the exact target version, archives raw evidence, and verifies both write paths and query outputs. When these tests pass under real retries, late arrivals, restarts, and retention conditions, operations teams gain trustworthy foundations for dashboards, alerts, and business reports.

### Official References

- [InfluxDB 1.x — Line protocol reference and duplicate points](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — FAQ: timestamp precision and historical data](https://docs.influxdata.com/influxdb/v2/reference/faq/).
- [InfluxDB OSS 2.x — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Core — Compare values and handle counter resets with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/compare-values/).
- [Flux — increase() function](https://docs.influxdata.com/flux/v0/stdlib/universe/increase/).
- [Prometheus — Query functions: increase(), rate(), resets()](https://prometheus.io/docs/prometheus/latest/querying/functions/).
