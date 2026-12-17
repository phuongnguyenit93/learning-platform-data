# Detecting and Handling Missing, Duplicate, and Late-Arriving Data

> **Chapter:** Data Correctness  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Identifying missing, duplicate, and late-arriving data in time-series pipelines; distinguishing event time from ingestion time; understanding point identity by InfluxDB generation; detecting gaps, measuring latency, handling retries, backfilling, and controlling data quality.

## 1. Three Common Anomalies

A sensor sending data every 10 seconds can lose connectivity for 5 minutes. A gateway can resend a batch after a timeout even though the server already wrote it. An offline device can send historical samples when connectivity returns. These three situations manifest differently:

| Issue | Symptom | Risk |
|---|---|---|
| **Missing data** | No points in an interval where data should exist | Charts have gaps, incorrect aggregates and alerts |
| **Duplicate data** | An event or point is sent multiple times | Double-counting events or erroneously overwriting/merging values |
| **Late-arriving data** | Old event time but received later by the system | Finalized aggregates miss data, wrong processing order |

Distinguish **out-of-order** from duplicate. If a collector receives an event with timestamp 10:00:20 before an event at 10:00:10, these are two different events arriving out of order, not duplicates.

A reliable pipeline must know the emission schedule, preserve event timestamps, have stable event identifiers, and track writes/retries. Never assume every point always arrives on time, exactly once, and in order.

## 2. Event Time and Ingestion Time

### 2.1. Event Time Is When the Observation Occurred

Event time is the timestamp of the measurement or event at the source: when the sensor sampled temperature, the machine counted an item, a door opened, or a request completed. In InfluxDB, this is the point's timestamp and becomes the time column when querying SQL on InfluxDB 3.

Example: a sensor measures 29.4°C at 08:00:00 UTC, but the gateway loses connectivity. The gateway resends the sample at 08:00:30. The true measurement time remains 08:00:00. Replacing event time with send time makes the data appear 30 seconds late and distorts correlation with other sources.

### 2.2. Ingestion Time Is When the System Received the Data

Ingestion time answers "when did the system receive the data?". When measuring late arrival is needed, retain both timestamps:

- **time:** event time, used for time-series queries.
- **received_at_ns:** arrival time, stored as a nanosecond integer field.
- **ingest_lag_ms:** delay between arrival time and event time, computable at the producer.

Line protocol example:

```text
sensor_events,event_id=evt-104,device_id=s07 event_type="door_open",value=1i,received_at_ns=1735689630000000000i,ingest_lag_ms=30000i 1735689600000000000
```

The timestamp at the end of the line is the event time 2025-01-01T00:00:00Z; the received_at_ns field corresponds to 2025-01-01T00:00:30Z. The lag is 30,000 ms. On write, timestamp precision must match the endpoint/client used.

### 2.3. Omitting Timestamp Causes InfluxDB to Use Ingestion Time

Line protocol allows omitting the timestamp. When omitted, InfluxDB uses the host server's UTC time at write time. This is unsuitable for historical batches, gateway retries, or devices catching up on buffered data.

If event time matters, pass an explicit timestamp. Synchronize device, gateway, and server clocks using NTP or an equivalent mechanism; a syntactically valid timestamp can still be semantically wrong if the source clock drifts.

### 2.4. Checking Precision and Clock Skew

A Unix timestamp can represent seconds, milliseconds, microseconds, or nanoseconds. If a producer sends milliseconds but the API interprets them as nanoseconds, points land near the 1970 epoch. If precision is declared too large, timestamps can jump far into the future.

Before ingestion, verify producer timestamp units, endpoint precision, timezone, clock synchronization, and valid time bounds. InfluxDB 3 Core has auto-detect mode on the v3 write API; v1/v2 compatibility APIs have their own rules. In production, explicit precision prevents client changes from shifting all data.

## 3. Detecting Missing Data

### 3.1. Establish the Emission Schedule Before Alerting

Not every gap is data loss. A sensor sending every 10 seconds can be expected to generate 360 samples/hour. A device emitting only on state changes can stay silent for 30 minutes normally.

Determine:

- Collection cadence or event emission conditions.
- List of active expected devices/series.
- Maintenance windows and intentional shutdown periods.
- Normal network latency and retry levels.
- Retention policies that may remove old data from queries.

Only with an expected schedule can you distinguish "no event occurred" from "data should have arrived but is missing".

### 3.2. Common Causes

| Cause | Signs to Check |
|---|---|
| Sensor lost power or network | Multiple devices on the same gateway stop sending |
| Collector/Telegraf stopped | Multiple measurements lose data simultaneously |
| Buffer full or batches dropped | Retry logs, queue overflow, or dropped metrics |
| API rejected write | HTTP status and response body listing rejected lines |
| Wrong timestamp precision | Points appear far away from present time |
| Schema/type conflict | Part of the points rejected due to field type |
| Wrong query filter | Data exists but falls outside time range/tag filter |
| Retention expired | Old points are no longer queryable |

Do not conclude a sensor is dead just because a query is empty. Check the source, queues, write responses, and independent time-based queries.

### 3.3. Using date_bin_gapfill on InfluxDB 3 Core

The SQL function date_bin_gapfill creates uniform time windows. If a window has no rows, the function adds a row with the window start timestamp and NULL aggregate columns. It requires time bounds in WHERE.

Example for a sensor expected every 10 seconds, inspected in 5-minute windows:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS window_start,
    device_id,
    COUNT(temp_c) AS sample_count
FROM sensor_readings
WHERE time >= TIMESTAMP '2026-12-07T00:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T01:00:00Z'
GROUP BY window_start, device_id
ORDER BY device_id, window_start;
```

A 5-minute window has about 30 samples at a 10-second cadence. How to interpret:

- sample_count near 30: data is nearly complete per schedule.
- sample_count low: partial sample loss, lateness, or irregular send schedule.
- sample_count NULL: gapfilled bucket with no aggregated data.
- No rows for a device_id across the entire range: the device may have zero samples or not belong to the generated groups.

Gapfill only creates windows for groups inferable from input data. If a device is completely silent, cross-check against inventory/heartbeats; the database does not automatically know that device must exist.

### 3.4. Approaches in InfluxDB 1.x and 2.x

| Generation | Approach |
|---|---|
| InfluxDB 1.x | InfluxQL GROUP BY time() and fill(null) |
| InfluxDB 2.x OSS/TSM | Flux aggregateWindow() with createEmpty: true for suitable aggregates |
| InfluxDB 3 Core | SQL date_bin_gapfill() with time bounds and GROUP BY |

InfluxQL example:

```sql
SELECT COUNT("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY time(5m), "device_id" fill(null);
```

Flux 2.x example:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 5m, fn: count, createEmpty: true)
```

Empty-window behavior depends on series structure, group key, function type, and engine version. Verify output on the running version. For sensors with zero data in the range, cross-check against the expected device list.

### 3.5. Do Not Turn Inferred Values into Original Measurements

In InfluxDB 3, interpolate() can interpolate between two values; locf() carries the nearest prior value forward. These create continuous series for analysis/display, not recovery of lost measurements.

- Preserve original raw data and flag interpolated/carried values.
- Do not write inferred values into raw tables as if the sensor measured them.
- Set an age limit on LOCF; overly old values must show stale/missing.
- Report missing bucket count and filled bucket count separately.

LOCF can make sense for a slowly changing gauge, but can mask incidents on vibration, pulse, current sensors, or event counts. Do not interpolate counters or discrete events without an explicit business rule.

## 4. Duplicate Data and Point Identity

### 4.1. Points Are Identified by Table/Measurement, Tag Set, and Timestamp

In InfluxDB, a point is identified by measurement/table, tag set, and timestamp. The field set describes the point's values and does not participate in identity.

```text
cpu,host=api-01 usage_user=21.4,usage_idle=78.6 1735689600000000000
cpu,host=api-01 usage_user=21.4,usage_idle=78.6 1735689600000000000
```

Both lines above share the same identity. InfluxDB does not keep two separate records simply because they were sent in two different requests.

Two valid measurements landing on the same timestamp due to coarse precision can also be treated as duplicates. To distinguish them, design proper event identity and timestamps before ingestion.

### 4.2. Causes of Duplicates

- Client times out after server already wrote and retries the same batch.
- Gateway resends a message because no ACK was received.
- Two collectors scrape the same source.
- Replay/backfill re-runs over the same time range.
- Timestamps are rounded, collapsing multiple samples of the same series onto one timestamp.
- Producer reuses an event ID or sequence number erroneously.

Retries are a normal reliability mechanism, but require stable event IDs and understanding the duplicate semantics of the InfluxDB version.

### 4.3. Duplicate Field Conflicts Differ by Generation

| Behavior | InfluxDB 1.x/2.x OSS (TSM) | InfluxDB 3 Core |
|---|---|---|
| Identity | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Resending same identity | Merges old and new field sets | Merges field sets of duplicate writes |
| Same field key with different value | Later write value wins | No guarantee which value is kept |
| Does adding a version field create a new point? | No | No |
| Using overwrite to fix history | Has last-write-wins semantics, though write order must still be managed | No; overwrite result is non-deterministic |

In InfluxDB 3 Core, do not rely on waiting a few seconds before rewriting to force the new version to win. Buffers, snapshots, compaction, and write-handling nodes can make the outcome non-deterministic. When edit history is required, use an append-only model.

### 4.4. Field event_id Does Not Make a Point Unique

The following two lines still share the same identity because event_id is a field:

```text
machine_events,device_id=s07 event_id="evt-104",value=1i 1735689600000000000
machine_events,device_id=s07 event_id="evt-104",value=0i 1735689600000000000
```

Adding or changing field event_id, version, or delivery_count does not create a new point identity. In InfluxDB 3 Core, conflicting values of value also lack reliable last-write-wins semantics.

If event ID needs to identify a point in InfluxDB 3, place it in the tag set or use a distinct appropriate timestamp. In InfluxDB 1.x/2.x, very high tag cardinality can increase index overhead; consider a dedup ledger in the message broker or transactional database.

### 4.5. Idempotent Retry and Auditing Every Delivery Are Different Requirements

- **Idempotent retry:** resending the same event with the same identity does not create another logical event. Use stable event IDs at producer/consumer and a dedup ledger or pre-write check.
- **Auditing every delivery:** needs to store each delivery to investigate retries and latency. Each delivery must have its own identity, such as a distinct delivery_id; when querying, group by event_id.

Line protocol example in InfluxDB 3 Core when storing every delivery attempt:

```text
machine_events,event_id=evt-104,device_id=s07,delivery_id=try-001 event_type="door_open",value=1i 1735689600000000000
machine_events,event_id=evt-104,device_id=s07,delivery_id=try-002 event_type="door_open",value=1i 1735689600000000000
```

The two rows differ because delivery_id is in the tag set. Checking delivery counts:

```sql
SELECT event_id, COUNT(*) AS delivery_count
FROM machine_events
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-02T00:00:00Z'
GROUP BY event_id
HAVING COUNT(*) > 1;
```

If two retries reuse the same delivery_id, they share the same identity again and get merged. For TSM 1.x/2.x, consider tag cardinality and prefer an external dedup ledger when delivery IDs grow unboundedly.

### 4.6. Duplicates Cannot Always Be Detected After Write

If two sends share the same identity and InfluxDB has merged them into one point, normal queries only see the processed point. It does not keep a counter of how many requests were sent. In InfluxDB 3 Core, same-field conflicts are also non-deterministic, so you cannot reconstruct which payload won solely from query results.

To audit duplicates, record before or during ingestion:

- Stable event ID from the source.
- Delivery/attempt ID if each delivery needs counting.
- `duplicate_delivery_total` counter at the collector/consumer.
- Logs of request ID, batch ID, and ACK/retry outcomes.
- Dedup ledger with an appropriate TTL if the broker delivers at-least-once.

You cannot use COUNT(*) after data has been merged to accurately infer the original number of duplicate writes.

## 5. Late-Arriving and Out-of-Order Data

### 5.1. Late Arrival Does Not Mean Wrong Data

A sensor can buffer samples in memory during a network outage and flush them when connectivity recovers. A sample with event time 08:00 and ingestion time 08:07 is 7-minute late-arriving data. If the event timestamp is accurate and data is valid, it remains an observation that must be kept.

Out-of-order only describes ingestion order: a point with an older event time arrives after a point with a newer event time. It does not prove the older point is wrong, duplicate, or should be dropped.

### 5.2. Measuring Ingest Lag

If the producer stores ingest_lag_ms, you can query events arriving more than 60 seconds late on InfluxDB 3 Core:

```sql
SELECT
    time,
    event_id,
    device_id,
    ingest_lag_ms
FROM machine_events
WHERE time >= now() - INTERVAL '7 days'
  AND ingest_lag_ms > 60000
ORDER BY ingest_lag_ms DESC
LIMIT 100;
```

This query finds events whose producer-calculated lag exceeds one minute. To compute lag accurately, you need both arrival time and event time, synchronized clocks, and matching units. Do not subtract event time from current query time as a substitute for ingestion time: that calculation includes the age of the data after storage.

### 5.3. Does InfluxDB Automatically Reject All Old Timestamps?

Do not assume so. InfluxDB 3 Core is designed for recent data but accepts writes across many historical timestamps. However, there are configuration and retention limits:

- Database retention makes points with timestamps older than the retention period unqueryable.
- The Write API can return 400 Bad Request for points outside retention or invalid; a batch can write partially and reject the remainder.
- Some InfluxDB 3 configurations impose limits on timestamps too far in the past/future; if enabled, writes beyond the threshold are rejected.
- In InfluxDB 1.x/2.x, retention policy/bucket retention and shard-based storage also affect queryability of old data.

When backfilling history, check retention and write responses first. "Server accepted request" does not always mean every line in the batch was written; read the status and response body.

### 5.4. Watermark and Allowed Lateness Are Pipeline Policies

**Watermark** is the marker a stream processor uses to estimate that most events prior to that time have arrived. **Allowed lateness** is the additional time window the system continues accepting late events before finalizing a window.

These are policies of the stream processor or ingestion/analytics application; InfluxDB does not automatically enforce watermarks on every measurement.

Example:

- Sensor sends every 10 seconds.
- Dashboard aggregates in 5-minute windows.
- System allows maximum lateness of 2 minutes.
- Window 10:00–10:05 is only marked complete after 10:07.
- An event arriving at 10:06:30 is still included in window 10:00–10:05.
- An event arriving after 10:07 is recorded as late-beyond-watermark and handled per backfill or quarantine policy.

Base allowed lateness on actual latency distributions (p95/p99), not arbitrarily. If cellular networks routinely delay 90 seconds, setting a 10-second threshold creates false alerts and forces constant backfills.

### 5.5. Provisional Windows and Finalized Windows

| State | Meaning | Action |
|---|---|---|
| Open | Data is still arriving in normal time | Continuously update results |
| Waiting for lateness | Event-time window ended but allowed lateness has not expired | Do not finalize results yet |
| Finalized | Watermark passed window end plus allowed lateness | Publish final results |
| Corrected | Late event arrived after finalization | Recompute affected part, store revision/audit |
| Quarantined | Data too old, wrong timestamp, or unverifiable | Hold for investigation, do not mix into standard results |

InfluxDB stores points by timestamp; deciding whether an aggregate is final or must be recomputed belongs to the application generating the aggregate. When querying raw data directly, valid late points appear in subsequent query results once ingested.

## 6. Fixing Bad Data Without Destroying History

### 6.1. Do Not Fix by Overwriting the Same Identity in InfluxDB 3 Core

In InfluxDB 1.x/2.x, rewriting the same measurement/tag set/timestamp merges field sets; conflicting field values from the newer write win per TSM semantics. This can be used for some point-correction workflows, provided write order and audit are controlled.

In InfluxDB 3 Core, overwriting the same table/tag set/time is non-deterministic. Do not use it as an upsert mechanism to update latest state or fix historical values. Waiting longer between two writes does not make overwrites deterministic either.

### 6.2. Use Append-Only for Auditable Changes

When change history must be preserved, write each revision as a new point with its own identity. Use the actual event timestamp if each change is a distinct event; if multiple revisions share the same event time, add an appropriate revision/event identity tag or store corrections in an external audit system.

Example of a device changing state at three different timestamps:

```text
device_status,device_id=sensor01 status="active",temperature=72.5 1735689600000000000
device_status,device_id=sensor01 status="active",temperature=73.1 1735689900000000000
device_status,device_id=sensor01 status="inactive",temperature=73.1 1735690200000000000
```

These states are separate events with distinct timestamps. Retrieve the latest state with SQL:

```sql
SELECT device_id, status, temperature, time
FROM device_status
WHERE device_id = 'sensor01'
  AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 1;
```

If you need to filter "business changes occurring from time X" while points arrive late, add a `last_change_timestamp` or `received_at_ns` field as appropriate. Do not swap event time with ingestion time.

### 6.3. Backfill in Small, Repeatable Ranges

A safe backfill workflow should:

1. Identify missing/wrong time ranges and the authoritative data source.
2. Record checkpoints, source file/batch IDs, and expected record counts.
3. Normalize timestamps and precision before writing.
4. Check event IDs/sequences to prevent unwanted replays.
5. Split into batches of moderate time range/volume.
6. Write and inspect every response; do not ignore partial writes or rejected lines.
7. Read back record counts and verification metrics after each batch.
8. Log revision/backfill run IDs for traceability.
9. Re-run gap/duplicate/lateness checks after completion.

For InfluxDB 3 Core, do not backfill by overwriting points with the same identity and different values. Use append-only revisions or controlled table/aggregate rebuilds according to product capabilities. For InfluxDB 1.x/2.x, even though field conflicts follow last-write-wins, keep provenance and audit trails for correction batches.

### 6.4. Do Not Distort Event Time to Avoid Collisions

A commonly abused trick is adding 1 nanosecond to timestamps whenever a collision occurs. This creates a different identity but falsifies the event time and can break correlation with data from other systems.

Adjust timestamps only when it is a deliberate modeling decision and the original timestamp is preserved in a separate field. If two genuinely distinct events occur at the exact same timestamp, prefer an appropriate event ID/tag or store raw events in a system with dedicated transaction keys.

## 7. Behavior Comparison Across InfluxDB Generations

| Topic | InfluxDB 1.x OSS | InfluxDB 2.x OSS/TSM | InfluxDB 3 Core |
|---|---|---|---|
| Common query language | InfluxQL | Flux and v1-compatible InfluxQL | SQL, InfluxQL/Flight per supported APIs |
| Point timestamp | Timestamp in line protocol | Timestamp in line protocol | Timestamp in line protocol |
| Point identity | Measurement + tag set + timestamp | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Duplicate field conflict | Newly written field wins | Newly written field wins | Non-deterministic for same identity |
| Gap detection | GROUP BY time() and fill() | Flux window with empty-window semantics | date_bin_gapfill() and SQL aggregates |
| Late events | Write historical timestamps within retention/shard limits | Write historical timestamps within bucket retention | Core accepts wide time ranges; retention/config guards can still block |
| Window close / late policy | Application or stream system | Application/Flux task/stream processor | Application or stream processor |

Do not apply a blanket rule like "InfluxDB always keeps the last write" across all generations. Duplicate conflict handling in InfluxDB 3 Core differs from TSM 1.x/2.x; failing to verify the version can break data correction workflows.

## 8. Monitoring Data Quality in Operations

### 8.1. Metrics to Collect

| Metric | Interpretation | Purpose |
|---|---|---|
| expected_samples | Expected sample count per schedule | Denominator for completeness |
| received_samples | Actually observed sample count | Compare against schedule |
| missing_windows | Number of windows with zero data | Detect silent collectors/sensors |
| partial_windows | Windows with fewer samples than expected | Detect intermittent sample drops |
| duplicate_delivery_total | Repeated deliveries deduplicated at ingest | Measure retries or buggy producers |
| late_event_total | Events exceeding lateness threshold | Measure network/collector quality |
| ingest_lag_ms | Delay between arrival and event time | Track p50/p95/p99 |
| write_rejected_total | Count of rejected points | Detect schema, precision, retention, or auth errors |
| clock_skew_ms | Source clock offset from reference | Detect wrong timestamps |

Computing completeness:

\[
completeness = \frac{received\_samples}{expected\_samples} \times 100\%
\]

For example, if 360 samples/hour are expected and 342 are received, completeness is 95%. Compute per device/measurement and exclude declared maintenance windows; do not lump all sensors into one global ratio where an over-reporting sensor hides a silent sensor.

### 8.2. Contextual Alerting

A data quality alert should report affected device/site/measurement, start time of missing range, expected vs. received sample counts, last received timestamp, ingest lag p95/p99, related collector/gateway, rejected write count, and maintenance status.

Example: "sensor s07 has no samples for 3 consecutive cycles and is not in a maintenance window". This is far more useful than alerting every time a 5-minute bucket has fewer than 30 samples without considering operational schedules.

### 8.3. Reading Write Responses and Partial Batches

In InfluxDB 3 Core, the write API can return 204 No Content when the entire batch is ingested, or 400 Bad Request when part or all of the data is rejected. The response body contains details on rejected lines; read the body and record success/failure counts.

Do not treat sending an HTTP request successfully as fully written data. When a write fails:

- Inspect the response body and rejected lines.
- Check for field type conflicts.
- Check timestamp precision.
- Check database retention and timestamp bounds.
- Retry with backoff for transient errors; do not endlessly retry schema-invalid data.

For buffered collectors, monitor queue length, retry counts, dropped metrics, and buffer dwell time. A full buffer can delay or drop data even while InfluxDB itself is healthy.

## 9. Incident Troubleshooting Workflow

### 9.1. When Missing Data Is Detected

1. Verify the device is in the expected list and within its active schedule.
2. Check the device's heartbeat and last timestamp.
3. Check the collector, gateway, queue, and retry buffer.
4. Check write API status/body, schema, and precision.
5. Check retention and query filters.
6. If local storage exists, backfill using event time and checkpoints.
7. Re-run gapfill/completeness checks to confirm the gap is closed.

### 9.2. When Duplicates Are Detected

1. Determine whether duplicates share the same event ID, same payload, or only the same timestamp.
2. Check identity: table/measurement + tag set + timestamp.
3. Check retries, batch IDs, producer, and consumer ACKs.
4. Check InfluxDB version for field conflict semantics.
5. If auditing is needed, inspect the dedup ledger or separately stored delivery IDs.
6. Prevent duplicates at producer/consumer; do not rely on queries to recover merged records.
7. Fix downstream aggregates if events were double-counted.

### 9.3. When Late / Out-of-Order Data Is Detected

1. Compare event time with received time.
2. Check source clocks, timezone, and precision.
3. Determine whether the late event is still within allowed lateness or past the watermark.
4. Check retention and write timestamp guards.
5. If still within the waiting window, update provisional aggregates.
6. If the window is finalized, run an audited correction/backfill or quarantine per policy.
7. Monitor ingest lag after fixing the collector/network.

## 10. Hands-On Exercise: Dropped Samples, Retries, and Backfill

### 10.1. Scenario

Sensor s07 sends temperature every 10 seconds. The gateway disconnects from 00:01 to 00:03 UTC. Upon reconnecting, the gateway backfills one historical sample and sends one new sample. Meanwhile, an earlier batch timed out, causing the producer to resend event evt-104.

Goal: find windows missing samples, distinguish event time and received time, identify an event delivered multiple times, and process backfill data without corrupting history.

### 10.2. Sample Line Protocol Data

```text
sensor_readings,device_id=s07 temp_c=28.1,received_at_ns=1735689600000000000i,ingest_lag_ms=0i 1735689600000000000
sensor_readings,device_id=s07 temp_c=28.2,received_at_ns=1735689610000000000i,ingest_lag_ms=0i 1735689610000000000
sensor_readings,device_id=s07 temp_c=28.4,received_at_ns=1735689840000000000i,ingest_lag_ms=180000i 1735689660000000000
sensor_readings,device_id=s07 temp_c=28.5,received_at_ns=1735689850000000000i,ingest_lag_ms=0i 1735689850000000000
```

The third line is a historical sample sent approximately 3 minutes late. Event time remains in the trailing timestamp; received time is recorded separately. Illustrative data can be used in a lab environment once the bucket/table is created and precision is specified properly.

### 10.3. Checking Missing Windows on InfluxDB 3 Core

```sql
SELECT
    date_bin_gapfill(INTERVAL '1 minute', time) AS minute_start,
    device_id,
    COUNT(temp_c) AS sample_count
FROM sensor_readings
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:05:00Z'
GROUP BY minute_start, device_id
ORDER BY device_id, minute_start;
```

If 6 samples per minute are expected, compare sample_count with 6. Empty windows have null aggregates; windows with fewer than 6 samples are partial. Cross-check against inventory to detect sensors with zero records across the whole interval.

### 10.4. Checking Late Events

```sql
SELECT time, device_id, temp_c, received_at_ns, ingest_lag_ms
FROM sensor_readings
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:05:00Z'
  AND ingest_lag_ms > 60000
ORDER BY ingest_lag_ms DESC;
```

The results identify which points arrived more than one minute late. Without storing received_at_ns or ingest_lag_ms at ingest time, exact latency cannot be reconstructed later solely from the event timestamp.

### 10.5. Checking Repeated Deliveries

In an InfluxDB 3 lab environment, suppose table machine_events stores event_id and delivery_id as tags:

```sql
SELECT event_id, COUNT(*) AS delivery_count
FROM machine_events
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-02T00:00:00Z'
GROUP BY event_id
HAVING COUNT(*) > 1;
```

The result lists event IDs with multiple delivery identities. If event ID were only a field and duplicate-identity writes had merged, this query could not recount delivery attempts.

### 10.6. Wrapping Up Results

Record the count of completely missing windows, count of partial windows, max/p95 ingest lag, count of events with multiple delivery IDs, count of rejected/partial writes, count of successful backfill points, and count of windows needing recomputation. Do not fill in expected numbers without actually running the queries on lab data.

## 11. Common Design Errors and Misconceptions

| Misconception | Reality | How to Avoid |
|---|---|---|
| No rows means the sensor is dead | Could be time range, tag filter, retention, or wrong query | Check source, write responses, queries, and inventory |
| Late-arriving data is bad data | An old event time can be completely valid | Keep event time and received time separate |
| Out-of-order is duplicate | Two different events can arrive out of order | Use event ID/sequence to distinguish |
| Retry always creates a new row | Same point identity usually gets merged | Use idempotency keys and understand duplicate semantics |
| Adding a version field creates a new record | Fields are not part of point identity | Use append-only identity/tags or an audit store |
| InfluxDB 3 always keeps the last write | Same-field conflicts are non-deterministic | Do not rely on overwrites; use append-only |
| fill()/locf() recovers lost data | They generate values for analysis/display | Flag inferred values, keep raw data |
| Gapfill queries find all sensors | Devices with zero records may not create groups | Cross-check inventory/heartbeat |
| Omitting timestamp preserves event time | Server uses host time at write | Send explicit timestamps for historical data |
| Write request 400 means nothing was written | Batch may be partially written | Read response body and handle partial writes |
| Waiting a few seconds ensures the new write wins on v3 Core | Buffers/compaction make overwrites non-deterministic | Use append-only |
| Faking timestamps to dodge collisions is harmless | Corrupts event time and correlation | Keep original timestamps, design separate event identity |

## 12. Data Quality Checklist Before Publishing Dashboards

- [ ] Defined emission cadence or trigger conditions for each source.
- [ ] Maintained expected device/series list and maintenance windows.
- [ ] Producer sends explicit event timestamps when data can arrive late.
- [ ] Timestamp precision, timezone, and source clocks verified.
- [ ] Mechanism in place to record ingestion time or ingest lag if measuring lateness.
- [ ] Stable event IDs and deduplication mechanism prior to aggregation.
- [ ] Verified duplicate behavior for the exact InfluxDB version.
- [ ] Configured gap/missing-window queries and heartbeat alerts.
- [ ] Interpolated/LOCF values flagged, not treated as raw observations.
- [ ] Allowed-lateness policy and post-watermark handling workflow defined.
- [ ] Backfills have checkpoints, batch results, and audit trails.
- [ ] Write responses, partial rejects, and schema conflicts monitored.
- [ ] Dashboards display stale/missing states instead of holding old values indefinitely.

## 13. Exercises and Solutions

### Exercise 1 — Distinguishing Two Types of Time

A sensor measures at 09:00:00 but the gateway sends at 09:02:30. Which timestamp should `time` be?

**Answer:** `time` is 09:00:00 (event time). Record 09:02:30 in a received/ingest time field to compute the 150-second lag. Do not replace event time with send time.

### Exercise 2 — Detecting Missing Samples

A sensor sends every 10 seconds. A 5-minute window has 24 samples. How many samples are missing compared to the ideal schedule?

**Answer:** 30 samples expected; 6 samples missing, completeness is 24/30 × 100 = 80%. Before alerting, verify the device was active throughout the window and not in a maintenance window.

### Exercise 3 — Does Same Timestamp Guarantee Duplicate?

Two lines share the same measurement and timestamp, but have different `device_id`s.

**Answer:** not the same point identity if `device_id` is a tag, because the tag sets differ. If `device_id` is only a field, it does not distinguish identity; check the actual tag set.

### Exercise 4 — Does Adding a version Field Create a New Point?

Two writes share the same table, tag set, and timestamp; the second adds a `version` field.

**Answer:** no. The `version` field is not part of identity. In InfluxDB 3 Core, conflicting field values are also non-deterministic; use an appropriate append-only identity if revisions must be kept.

### Exercise 5 — Data Arriving After Window Finalization

Window 10:00–10:05 is finalized with allowed lateness of 2 minutes. Event time 10:04:30 arrives at 10:09.

**Answer:** the event exceeded the watermark. Record as late-beyond-watermark, then backfill/recompute aggregates per policy or quarantine. Do not silently assume finalized results remain complete.

### Exercise 6 — Why Didn't the Query Find a Device Silent for an Hour?

The query uses `date_bin_gapfill()` and only has data from other devices.

**Answer:** gapfill generates empty intervals for groups inferable from the input; it does not automatically know the entire sensor inventory. Cross-check against the expected device list or heartbeats to find sensors with zero rows.

### Exercise 7 — Handling a Batch Write Returning 400 on InfluxDB 3 Core

A batch has 100 lines, returns 400 Bad Request, and the body indicates several rejected lines.

**Answer:** do not blindly retry the whole batch. Read the response body, identify valid ingested lines and rejected lines; fix the root cause (precision, type conflict, retention, or syntax), and then replay only what is needed per idempotency policy.

### Self-Check Questions

1. **What is missing data?** Missing observations compared to a defined schedule or emission contract.
2. **What comprises duplicate point identity?** Measurement/table, tag set, and timestamp.
3. **Do fields participate in identity?** No.
4. **How does event time differ from ingestion time?** One records when the event occurred; the other records when the system received it.
5. **What happens if line protocol omits the timestamp?** InfluxDB uses the host server's UTC time at write time.
6. **Is out-of-order the same as duplicate?** No; it means arrival order differs from event-time order.
7. **How does InfluxDB 1.x/2.x handle field conflicts on duplicates?** Newly written field wins per TSM semantics.
8. **How does InfluxDB 3 Core handle field conflicts on duplicates?** No guarantee which value is kept.
9. **Does adding a version field create a new point?** No.
10. **What is date_bin_gapfill() used for?** Generating rows for time buckets without data and returning null aggregates.
11. **Why are time bounds required in WHERE when using date_bin_gapfill()?** The function requires time limits to generate buckets within a defined range.
12. **Do interpolate() and locf() recover original measurements?** No; they synthesize inferred values for analysis/display.
13. **Is watermark an automatic InfluxDB feature?** No; it is an application or stream processor policy.
14. **What should be done with late events past the watermark?** Audited backfill/recomputation or quarantine per policy.
15. **Why is an ingestion timestamp needed?** To measure lag and distinguish late-occurring events from late-received events.
16. **Does a Write API 400 response mean the entire batch was not written?** Not necessarily; InfluxDB 3 Core may partially ingest a batch.
17. **How can repeated deliveries be counted if points were merged?** You need a delivery ID/ledger/metric recorded before deduplication; querying merged raw points cannot recover write counts.
18. **When should a missing alert fire?** When exceeding defined missed cycles/allowed delay while the device is expected to emit data.

## 14. Official References

- [InfluxDB 3 Core — Line protocol reference and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB OSS 2.x — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 1.x — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB 3 Core — SQL time and date functions: date_bin_gapfill](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — Query data with SQL and fill gaps](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Core — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Recommended schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).

**Key Takeaway:** missing data must be evaluated against emission schedules and inventory; duplicate data must be understood via table/measurement + tag set + timestamp identity; late-arriving data requires keeping event time separate from ingestion time with an allowed-lateness policy. Duplicate conflict handling differs between TSM 1.x/2.x and InfluxDB 3 Core, so verify the version before correcting data. Gapfill, interpolation, and backfill aid analysis and recovery, but never replace original data sources, event IDs, and audit trails.
