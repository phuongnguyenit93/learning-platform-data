# Late-Arriving, Out-of-Order Data, and Skewed Device Clocks

> **Chapter: Time-Series Foundations — InfluxDB.** This lesson belongs to `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, focusing on storing and querying metrics, sensor readings, and events over time. A measurement point can be written to InfluxDB *long after* it was generated; points can arrive out of order; and device clocks can run fast or slow. Without distinguishing these scenarios, dashboards, alerts, and aggregated numbers can easily produce wrong results even when the write API reports success.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **event time**, **receive time**, **InfluxDB ingest/write time**, and **processing/aggregation time**.
2. Identify when a point is **late-arriving**, **out-of-order**, or carries a **wrong timestamp due to clock skew/drift**; understand why these three phenomena can occur independently or together.
3. Design line protocol with accurate timestamps and precision, sensible tags and fields, without conflating arrival time with event time.
4. Query, backfill, and aggregate late-arriving data using **InfluxQL (1.x)**, **Flux (2.x OSS)**, and **SQL (3 Core)**; avoid assuming historical writes automatically fix all materialized rollups/alerts.
5. Configure Telegraf to extract sensor timestamps from payloads and manage clock skew, ingestion lag, event ordering, retention, and alert correctness.

## 2. One Measurement, Multiple Kinds of Time

Suppose sensor `s01` measures temperature every 10 seconds, pushing over cellular → MQTT broker → Telegraf → InfluxDB. We must distinguish:

| Symbol | Name | Meaning |
|---|---|---|
| `t_event` | **Event time / measurement time** | When the measurement actually occurred, according to a verified source clock. |
| `t_receive` | **Receive/arrival time** | When the gateway/collector received the message. This belongs to the receiving system and does not necessarily match database write time. |
| `t_ingest` | **Ingest/commit time** | When the server accepted/committed the point into the write path per the API contract. Do not assume it always equals Telegraf arrival time. |
| `t_process` | **Processing/aggregation time** | When a job, dashboard, or alert evaluates available data. |
| `t_display` | **Display time** | When a user actually sees the panel; can lag due to refresh intervals or caching. |

Example: the sensor measures at 10:00:10, loses connectivity for one minute, the gateway receives it at 10:01:10, InfluxDB accepts it at 10:01:11, and the dashboard renders it at 10:01:20. Preserving the original timestamp places the point on the chart at **10:00:10**, even though it only surfaced after **10:01**.

Observed lag:

```text
observed_lag = t_receive - t_event
ingest_lag   = t_ingest - t_event
pipeline_lag = t_ingest - t_receive
```

This is a subtraction between **two clocks**. Only when both clocks are synchronized within known error bounds does `observed_lag` approximate transit and buffering delay. If the sensor clock runs three minutes fast, `observed_lag` can be negative even when network transit took one second. Never treat negative lag as "packets traveling backward in time".

### 2.1. A Timeline Where Arrival Order Differs from Occurrence Order

All timestamps below are UTC on 2026-12-01; gateway and server clocks are accurate.

| Arrival Order at Gateway | `sequence` | `t_event` | `t_receive` | Measured Lag | Notes |
|---:|---:|---|---|---|---|
| 1 | 100 | 10:00:00 | 10:00:01 | +1 second | Normal |
| 2 | 102 | 10:00:20 | 10:00:22 | +2 seconds | Packet 101 has not arrived yet |
| 3 | 101 | 10:00:10 | 10:01:10 | +60 seconds | **Late-arriving and out-of-order** |

```mermaid
sequenceDiagram
    participant S as Sensor s01
    participant N as Network / Buffer
    participant G as Gateway / Telegraf
    participant I as InfluxDB
    S->>N: seq 100, event 10:00:00
    N->>G: seq 100, arrival 10:00:01
    G->>I: write timestamp 10:00:00
    S->>N: seq 101, event 10:00:10
    Note over N: seq 101 temporarily held in buffer
    S->>N: seq 102, event 10:00:20
    N->>G: seq 102, arrival 10:00:22
    G->>I: write timestamp 10:00:20
    N-->>G: seq 101, arrival 10:01:10
    G->>I: write timestamp 10:00:10
```

**Three key observations:**

- **Measurement order:** 100 → 101 → 102. **Arrival order:** 100 → 102 → 101.
- Packet 101 does not have a wrong timestamp; it was delayed by the network/buffer. Sorting by `t_event` restores measurement order.
- If a dashboard treats "most recently arrived sample" as "latest sample in time", when packet 101 arrives after 102 it could revert displayed temperature to an older reading. Querying properly by event time keeps 102 at 10:00:20 as the latest point.

## 3. Distinguishing Late Arrival, Out-of-Order, and Clock Skew/Drift

### 3.1. Late Arrival — Delayed Data

A point arrives late when it reaches the ingest/processing tier past the application's **expected deadline**. For example, the system expects updates within 5 seconds, yet a packet takes 60 seconds. "Late" is evaluated against an **SLA or lateness window**, not necessarily an InfluxDB error.

Common causes:

- Connectivity outage with local buffering and subsequent backfill.
- MQTT client reconnect draining queued messages; broker/consumer backlog.
- Telegraf/agent buffering, periodic batch flushing, or retries during transient server unavailability.
- Source pause followed by historical replay/backfill.
- High variance in network transport latency.

A stream can be **late-arriving yet still in order**, for example when the entire sequence 100, 101, 102 is delayed by 60 seconds and arrives sequentially.

### 3.2. Out-of-Order — Points Arriving Out of Event Sequence

A point is out-of-order within stream `device_id=s01` when it arrives after an already-received point that has a larger `t_event`. This definition must apply to **the same entity/stream**, not by comparing timestamps across unrelated devices.

For instance, packet 102 arriving before 101 is out-of-order. However, packet 101's lag might be only 2 seconds if 102 traveled unusually fast and 101 was slightly slower; thus "out-of-order" does not automatically mean "exceeded late-arrival SLA".

Do not confuse this with a **sequence gap**: receiving seq 100 then 102 indicates 101 has not been seen yet, not proof of permanent packet loss. Wait for the grace period, retries, or source confirmation before declaring loss.

### 3.3. Clock Offset and Clock Drift — Devices Reporting Wrong Time

- **Clock offset/skew:** device clock differs from true UTC at a given instant. If at true 10:00:00, sensor s01 displays 10:03:00, the offset is roughly **+180 seconds**.
- **Clock drift:** clock error changes over time, e.g., gaining 200 ms per hour. Even right after syncing, a device cannot stay accurate forever.
- **Clock step:** NTP or manual adjustment jumps the clock forward or backward; consecutive timestamps may become non-monotonic.
- **Wrong timezone/DST:** an event at 10:00 local time is parsed as 10:00 UTC, creating a fixed multi-hour shift; this is usually a **timezone parsing bug**, not hardware drift.
- **Wrong epoch unit:** sending 13-digit milliseconds while the server parses nanoseconds places points near 1970; sending nanoseconds labeled as seconds pushes timestamps out of bounds.

**Skew example:** trusted gateway receive time is 10:00:02 while payload reports 10:03:00. `observed_lag ≈ -178 seconds`. This can stem from a fast clock, a buggy payload timestamp, or gateway clock drift. Investigate and quantify the offset rather than blindly subtracting 178 seconds from all points without evidence.

| Phenomenon | Signal | Can It Happen Even on a Healthy Network? | Primary Remediation |
|---|---|---|---|
| Late arrival | Large positive lag; points for older windows arrive later | Yes, due to buffering/replay | Buffering, grace periods, replay, and rollup recomputation |
| Out-of-order | `t_event` or `seq` goes backward within the same source | Yes, due to parallel processing | Sort by event time/sequence, dedup, watermarks |
| Clock skew | Negative lag or one device consistently shifted vs. trusted peers | Yes | NTP/PTP/RTC sync, offset detection, quarantine |
| Clock drift | Error grows steadily over hours/days | Yes | Periodic resync, drift & uncertainty tracking |
| Timezone bug | Multi-hour offset; may vary on DST | Yes | Store UTC, parse explicit offsets |
| Precision bug | Timestamps in 1970, far future, or rejected out-of-range | Yes | Configure explicit `precision` and validate epochs |

## 4. Which Timestamp Does InfluxDB Store on Write?

In line protocol, a point has the structure:

```text
measurement,tag1=x,tag2=y field1=number,field2=123i [timestamp]
```

Using the three points from the timeline above sent in **arrival order** 100, 102, 101 while keeping measurement timestamps:

```text
sensor_samples,site=hcm,device_id=s01 temperature_c=28.0,sequence=100i,observed_lag_ms=1000i 1796119200000000000
sensor_samples,site=hcm,device_id=s01 temperature_c=29.5,sequence=102i,observed_lag_ms=2000i 1796119220000000000
sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i,observed_lag_ms=60000i 1796119210000000000
```

Timestamps in those lines are Unix nanoseconds corresponding to **2026-12-01T10:00:00Z**, **10:00:20Z**, and **10:00:10Z**. `observed_lag_ms` is computed by the gateway when clocks are trustworthy; `sequence` is stored as a field for ordering analysis; `device_id` and `site` are tags for filtering/grouping. Keep field types consistent (decimals for floats, `i` suffix for integers).

**If the timestamp is omitted**, InfluxDB assigns the current time from the receiving server's clock (UTC). This is acceptable for telemetry needing *server observation time*, but if a sensor disconnects for 30 minutes and replays, all old messages get "compressed" into new timestamps and corrupt history. Clearly decide where to use **event time** vs. **trusted receive time**.

### 4.1. Precision Compatibility Across InfluxDB Generations

| Version/Endpoint | Example Using Epoch **Seconds** | Notes |
|---|---|---|
| InfluxDB 1.x OSS, HTTP v1 | `POST /write?db=sensors&precision=s` | `s` means seconds; v1 defaults to nanoseconds. |
| InfluxDB 2.x OSS, HTTP v2 | `POST /api/v2/write?org=my-org&bucket=sensors&precision=s` | Requires matching token/org/bucket; defaults to nanoseconds. |
| InfluxDB 3 Core, v2-compatible | `POST /api/v2/write?bucket=sensors&precision=s` | `bucket` maps to a Core database, not a v2 managed bucket. |
| InfluxDB 3 Core, native v3 | `POST /api/v3/write_lp?db=sensors&precision=second` | Native v3 uses `second`, `millisecond`, `microsecond`, `nanosecond`, or `auto`. |

**InfluxDB 3 Core** supports `precision=auto` (default on native v3) based on timestamp magnitude, yet for testing and replays you should **declare units explicitly**. On Core's v1/v2-compatible APIs, never assume unit auto-detection. In the `curl` examples below, substitute host, token, and database for your environment.

```bash
# Same event 2026-12-01T10:00:10Z, formatted as epoch seconds.
# InfluxDB 2.x OSS (bucket sensors and org factory-org already exist):
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i 1796119210'

# InfluxDB 3 Core, native write; database sensors and token already exist:
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-binary 'sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i 1796119210'
```

**Do not send both commands against the same production dataset** unless intentionally dual-writing two stores. These illustrate two independent write paths for two versions. Example timestamps are fixed historical dates, so `now() - 15m` queries on another day will not return them.

### 4.2. Where Are Late-Arriving Records Stored?

InfluxDB indexes and stores points by **the point's timestamp**, not by HTTP request arrival order:

- In **InfluxDB 1.x/2.x (TSM)**, historical points write into older time shards. Large backfills can touch or create many shards and increase compaction/write overhead; plan capacity accordingly.
- In **InfluxDB 3 Core (IOx)**, documentation notes that Core **accepts writes for any time period**, while being optimized for recent data. Old data can be ingested, though historical queries do not necessarily match the performance or capabilities of a dedicated historical warehouse.
- **Retention is enforced on event timestamps**. If a point is older than retention, it may be unqueryable even right after replay; in Core, expired data is filtered out at query time before physical compaction completes.

Thus, a late point is **not automatically rejected by InfluxDB merely for arriving out of order**, though it can still hit schema errors, auth failures, timestamp bounds, retention rules, or resource limits. "Write succeeded" does not mean "visible on the dashboard".

## 5. How Do Late Data Affect Queries and Aggregations?

### 5.1. "Latest by Measurement Time" vs. "Most Recently Received by Server"

From the timeline in Section 2:

- The **last point to arrive** is seq 101 (`t_event=10:00:10`, temperature 28.4°C).
- The point with the **largest event time** is seq 102 (`t_event=10:00:20`, temperature 29.5°C).

If asked for "most recent measured temperature" among ingested data, the right answer is **29.5°C** from seq 102. If asked "last packet received from gateway", the answer is seq 101—InfluxDB does not automatically store a separate arrival timestamp per point unless your application adds metadata.

If device s01 has +3 minutes of clock skew, `MAX(time)` can point to a **future** sample, causing "latest" queries to reflect a faulty clock. Validating `event time` must precede `LAST` queries.

### 5.2. InfluxDB 1.x OSS — InfluxQL Querying History by Event Time

```sql
-- InfluxQL 1.x, database sensors and measurement sensor_samples.
-- Uses a fixed range covering the example dataset.
SELECT "temperature_c", "sequence"
FROM "sensor_samples"
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:03:00Z'
  AND "device_id" = 's01'
ORDER BY time ASC
```

Timestamp order returns seq **100, 101, 102** even though write order was 100, 102, 101. `ORDER BY time ASC` orders by stored event time, not HTTP receipt time.

Aggregating per minute:

```sql
SELECT MEAN("temperature_c")
FROM "sensor_samples"
WHERE time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:02:00Z'
  AND "device_id" = 's01'
GROUP BY time(1m) fill(none)
```

Suppose at 10:00:30 only seq 100 and 102 exist; the mean for `[10:00, 10:01)` is `(28.0 + 29.5) / 2 = 28.75°C`. When seq 101 arrives at 10:01:10, **re-running the same query** changes the older window's mean to `(28.0 + 28.4 + 29.5) / 3 ≈ 28.633°C`. The underlying dataset changed even though the query window did not.

A **Continuous Query (CQ) in 1.x** materializes aggregated results: a basic CQ misses points arriving after it executes. With **advanced CQs**, use `RESAMPLE EVERY ... FOR ...` to recompute recent windows:

```sql
-- InfluxDB 1.x: example for live real-time data, not 2026-12-01 backfill.
-- Requires sensors database and RP matching your system setup.
CREATE CONTINUOUS QUERY "cq_temp_mean_1m" ON "sensors"
RESAMPLE EVERY 1m FOR 10m
BEGIN
  SELECT MEAN("temperature_c") INTO "sensor_temp_1m"
  FROM "sensor_samples"
  GROUP BY time(1m), "device_id"
END
```

`FOR 10m` re-evaluates the trailing 10 minutes at CQ execution time, which still does not fix points arriving more than 10 minutes late. Older backfills require an explicit **aggregation backfill job** (e.g., `SELECT ... INTO` over the target range) and reconciliation.

### 5.3. InfluxDB 2.x OSS — Flux Queries and Tasks

```flux
// Flux for InfluxDB 2.x OSS; bucket sensors.
from(bucket: "sensors")
  |> range(
    start: 2026-12-01T10:00:00Z,
    stop: 2026-12-01T10:02:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_samples" and
    r._field == "temperature_c" and
    r.device_id == "s01"
  )
  |> aggregateWindow(
    every: 1m,
    fn: mean,
    createEmpty: false
  )
```

Flux queries `_time` (InfluxDB's event time), not when records arrived. Once a late write is stored, re-running the same query updates `mean`. However, **a Flux task that already wrote rollup rows** does not automatically re-evaluate all historical windows.

InfluxDB 2.x tasks support an `offset` option to **delay execution** while keeping the original window schedule, waiting for expected late arrivals:

```flux
// Skeleton header of an InfluxDB 2.x Flux task.
option task = {
  name: "temperature_rollup",
  every: 1m,
  offset: 2m
}

// Production pipeline body must select windows, target bucket,
// and overwrite/dedup rules per design.
```

`offset=2m` is not a magic watermark: points arriving after 2 minutes still miss the materialized rollup. When historical recomputation is needed, run a backfill task/job with controlled window overwrites.

### 5.4. InfluxDB 3 Core — Querying by Timestamp with SQL

```sql
-- InfluxDB 3 Core SQL; NOT runnable in InfluxQL 1.x.
SELECT time, device_id, temperature_c, sequence
FROM sensor_samples
WHERE time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:03:00Z'
  AND device_id = 's01'
ORDER BY time ASC
```

Fetch the sample with the largest timestamp:

```sql
SELECT time, device_id, temperature_c, sequence
FROM sensor_samples
WHERE device_id = 's01'
  AND time >= '2026-12-01T09:59:00Z'
  AND time <  '2026-12-01T10:03:00Z'
ORDER BY time DESC
LIMIT 1
```

**InfluxDB 3 Core does not support Flux**. These SQL queries target **Core** via `/api/v3/query_sql` or SQL/Flight clients; they cannot run directly on InfluxDB 1.x/2.x OSS. InfluxDB 3 Core offers the Processing Engine/triggers for scheduled or data-driven processing, yet **recalculation logic for late windows must still be explicitly designed**; never assume SQL queries update previously finalized rollups.

### 5.5. Watch Boundaries and Time Zones During Aggregation

Define intervals as **half-open** `[start, stop)`. For example, `[10:00:00, 10:01:00)` includes 10:00:00, 10:00:10, and 10:00:20 while **excluding** exact 10:01:00. If one pipeline uses `<= stop` and another uses `< stop`, boundary points get double-counted.

InfluxDB normally stores timestamps in UTC; UI tools convert display to user time zones. A point at 10:00 UTC displays as 17:00 in Vietnam (UTC+07)—not 7 hours of late arrival.

## 6. Two Dangerous Mistakes When Re-Writing Data

### 6.1. Never Use *Retry* Time as a New Measurement Time

Suppose a sensor measures 28.4°C at 10:00:10 and retries at 10:01:10:

**Semantically wrong:**

```text
# Missing timestamp: server assigns receive time near 10:01:10.
sensor_samples,site=hcm,device_id=s01 temperature_c=28.4
```

Point 10:00:10 gets shifted to 10:01:10; charts falsely claim "temperature at 10:01:10 was 28.4°C" when the device did not measure then.

**Correct when event timestamp is trustworthy:**

```text
# Measurement timestamp 10:00:10 is preserved across all retries.
sensor_samples,site=hcm,device_id=s01 temperature_c=28.4,sequence=101i 1796119210000000000
```

If no trustworthy source clock exists, you may stamp initial gateway receive time, provided you **document the timestamp's meaning** and store data-quality status so consumers know its limitations. Never fabricate event precision the source cannot provide.

### 6.2. Duplicate Points Are Not "Safe Arrival-Order Updates"

InfluxDB identifies a point by measurement/table, **tag set**, and **timestamp**—not by a `sequence` field.

**InfluxDB 1.x/2.x (TSM):** writing a duplicate point identity merges field sets; for matching field keys, the later write overwrites the earlier value. This does not provide exactly-once guarantees or business-level revision tracking.

**InfluxDB 3 Core:** when a field receives two different values at the same table/tags/time, **"last write wins" is not guaranteed**; the surviving value can depend on flush/compaction timing. Never rely on retries at the same timestamp to patch values.

```text
# Same point identity: sensor_samples + device_id=s01,site=hcm + time
# Two writes differing only in temperature_c (field):
sensor_samples,device_id=s01,site=hcm temperature_c=28.4,sequence=101i 1796119210000000000
sensor_samples,device_id=s01,site=hcm temperature_c=28.9,sequence=101i 1796119210000000000
```

**Separate two scenarios:**

- **Retry of the same event with the same payload:** causes duplicate delivery; enforce application-level idempotency/deduplication when counting events. Never treat "successful HTTP requests" as unique point counts.
- **Corrected data:** if both original and corrected records must be kept, use an **append-only** schema for a dedicated correction/revision table (timestamp = correction time, storing `original_event_time`, event ID, and revision) or keep revision history in the source system. Avoid overwriting old points in Core.

Adding `event_id` or `revision` as tags to force uniqueness raises cardinality (especially on TSM 1.x/2.x); if chosen, measure volume and query impact rather than using it blindly. Separating raw events from canonical rollups via external processing is often easier to govern.

## 7. Watermarks, Grace Periods, and Late-Data Handling Strategies

InfluxDB is a time-series store and **does not automatically enforce streaming event-time watermarks across all writes and queries**. If your workload needs closing/reopening windows by lateness, implement that in Kafka Streams, Flink, an application service, or a scheduled processor.

### 7.1. A Simple Watermark

Per device or partition, define:

```text
max_event_time_seen = largest event timestamp observed so far
allowed_lateness    = 2 minutes
watermark           = max_event_time_seen - allowed_lateness
```

Once the highest observed event time reaches **10:05**, the watermark stands at **10:03**. Suppose the pipeline finalizes 1-minute windows with `window_end <= watermark`; windows ending by 10:03 can be closed. If an event at 10:02:40 arrives afterward, it is **past the watermark**; the system must explicitly choose a behavior (drop from real-time rollup, route to correction stream, or recompute and update).

This is a **data-driven watermark**, not ground truth about device clocks; if +3 minutes of clock skew injects an event time of 10:08, the watermark leaps ahead and prematurely closes windows. Multi-rate streams typically need per-partition watermarks, idle-source detection, and skew bounding.

### 7.2. Choosing Policies by Use Case

| Requirement | Handling Strategy | Trade-off |
|---|---|---|
| Near-real-time dashboard | Ingest points on arrival, query recent windows by event time; mark "provisional" | Values for recent minutes may still change. |
| Latency-sensitive alerts | Separate "device offline", "sensor over threshold", and "stale/late data"; track freshness | Waiting too long delays alerts. |
| Auditable rollup reports | Keep windows open per lag quantiles and backfill/recompute late windows | Higher compute cost; published numbers may be restated. |
| Audit log / business events | Append-only source of truth, unique IDs, revisions, reconciliation rules | Cannot rely solely on TSDB duplicate-point semantics. |
| Untrusted source clocks | Store trusted `receive_time` plus raw `device_time` for investigation | Loses sub-lag measurement-time accuracy until calibrated. |

**Recommended steps:**

1. Define event windows (e.g., 1 minute), retention, and latency SLAs.
2. Measure lag quantiles after filtering out badly skewed devices; inspect p50/p95/p99 and over-threshold rates.
3. Set `allowed_lateness` to cover most traffic—e.g., 2 minutes if most packets arrive within 90 seconds.
4. Keep raw points long enough to recompute after outages.
5. Build backfill/recompute jobs for post-deadline arrivals; track rollup revisions and suppress duplicate alerts during replays.
6. Display `last_updated_at` and "incomplete data" banners on dashboards when lag can affect decisions.

### 7.3. Do Not Confuse Two Ways of Computing Aggregates

- **Query-time (on-demand):** `SELECT MEAN(...)`, Flux `aggregateWindow()`, SQL `AVG(...)` run over currently stored raw points and automatically reflect late points **while raw points remain queryable and inside the range**.
- **Materialized aggregates:** 1.x CQs, 2.x Flux tasks, 3 Core triggers/jobs, and warehouse rollups wrote **a snapshot at execution time**; they need resampling/replay schedules or update logic to reflect late arrivals.

Once raw points exceed retention or carry severely corrupted timestamps, re-running queries cannot conjure "accurate data" out of thin air.

## 8. Clock Synchronization and Timestamp Normalization

### 8.1. Synchronize Clocks and Still Measure Uncertainty

Operational practices:

- Run NTP/chrony on networked gateways and servers; use PTP where higher precision is needed and hardware supports it. Long-offline devices need stable RTCs and sync-state telemetry.
- Emit `clock_offset_ms` or `time_uncertainty_ms` in **gateway/device telemetry** when reliably measurable.
- Check clock offset before/after reconnects, power cycles, and firmware updates; detect sudden `time` jumps.
- Never treat a `timezone offset` as a "fix for clock drift". Time-zone offsets reformat an instant, whereas drift is clock rate error.
- Use UTC (RFC3339 with `Z` or explicit offset) for event time; apply local time zones in the display tier.

### 8.2. Strategies When Sources Lack Sufficiently Accurate Clocks

Three distinct options, each requiring explicit documentation in the schema:

**A. Trusted event time:** devices have synchronized timestamps, preserved by the gateway. Use when historical/latency accuracy is needed.

**B. Trusted receive time:** devices lack reliable clocks, so the gateway assigns initial receipt timestamps; keep `device_reported_time` (if any) as a raw field for diagnostics. Reports "when the gateway observed data", without claiming exact physical measurement time.

**C. Corrected event time:** source offset is measured against a reference clock with known uncertainty. The gateway computes `corrected_time = device_time - estimated_offset` while preserving original timestamp, offset, and algorithm version. Use only when technically justified and auditable.

Example gateway record:

```json
{
  "device_id": "s01",
  "device_time": "2026-12-01T10:03:00Z",
  "gateway_received_at": "2026-12-01T10:00:02Z",
  "estimated_clock_offset_ms": 180000,
  "corrected_event_time": "2026-12-01T10:00:00Z",
  "clock_quality": "ntp_verified"
}
```

This is **illustrative data** after a reliable offset measurement, not a blind rule to assume "gateway received − 2 seconds" for every network. When offset cannot be measured, tag `clock_quality="unknown"` and quarantine or flag records per policy.

## 9. Configuring Telegraf to Preserve Sensor Timestamps

Suppose a device publishes MQTT JSON (Unix milliseconds, UTC):

```json
{
  "device_id": "s01",
  "site": "hcm",
  "measured_at_ms": 1796119210000,
  "temperature_c": 28.4,
  "sequence": 101
}
```

Illustrative config using `mqtt_consumer` input and `json_v2` parser:

```toml
# Telegraf MQTT input config; substitute broker, topics, and credentials.
[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/readings"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_samples"
    timestamp_path = "measured_at_ms"
    timestamp_format = "unix_ms"
    timestamp_timezone = "UTC"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "device_id"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "sequence"
      type = "int"

# Use only one output matching your target version, e.g., InfluxDB 2.x OSS:
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "sensors"
```

Key details:

1. `timestamp_path` extracts **measurement time** from the payload; `timestamp_format="unix_ms"` specifies milliseconds instead of falling back to receipt time.
2. Unix epochs are UTC; never apply `Asia/Ho_Chi_Minh` to standard Unix milliseconds. `timestamp_timezone` matters when parsing strings lacking offsets; for standard Unix milliseconds, timezone does not alter the epoch.
3. Keep `measurement_name` stable, `device_id`/`site` as tags, and `temperature_c`/`sequence` as fields.
4. The v2 output targets **InfluxDB 2.x OSS**; for InfluxDB 3 Core, use `influxdb_v3` (supported in Telegraf 1.38+) or Core's v2 compatibility path; never leave 2.x org/token configs unchanged expecting Core to accept them.
5. Telegraf cannot verify whether timestamps are **physically accurate**. If a sensor sends a skewed clock, the parser still writes the skewed timestamp; offset verification belongs in the device/gateway/validation pipeline.

**Testing parsing:** `telegraf --config telegraf.conf --test --test-wait 10` lets service inputs receive messages and print line protocol. Test mode does not write to outputs; to verify end-to-end storage, send a test point and query it back. Because MQTT is a service input, `--test-wait` must be long enough for a message to arrive during the test window.

### 9.1. String Timestamp Payloads

If the payload is:

```json
{"measured_at":"2026-12-01T17:00:10+07:00","temperature_c":28.4}
```

then **17:00:10 +07:00 = 10:00:10 UTC**. In `json_v2`, configure:

```toml
[[inputs.mqtt_consumer.json_v2]]
  measurement_name = "sensor_samples"
  timestamp_path = "measured_at"
  timestamp_format = "2006-01-02T15:04:05Z07:00"
```

Go reference time syntax requires the exact layout `"2006-01-02T15:04:05Z07:00"`, not Java patterns like `yyyy-MM-dd HH:mm:ss`. Strings with explicit offsets normalize to UTC. For strings without offsets (such as `2026-12-01 17:00:10`), you must know the device's true timezone to parse accurately.

### 9.2. When Telegraf Receives Out-of-Order Packets

The JSON parser reads each message's timestamp individually; it **does not reorder or wait for missing sequence numbers** before flushing to InfluxDB. If strict ordering and gap detection are required, use a gateway/consumer or stream processor to:

- Track `(device_id, sequence)` or event IDs, handling sequence resets/rollovers after reboots.
- Record duplicates, gaps, out-of-order arrivals, and wait times.
- Buffer briefly or write raw immediately and recompute aggregates late.
- Manage queues/buffers and retries; retain raw messages long enough for replay.

## 10. Retention, Alerts, and Data "Freshness"

### 10.1. Retention Must Account for Maximum Lag and Backfill

Suppose raw points have 24-hour retention while a gateway goes offline for 48 hours. Upon recovery, replaying 48-hour-old measurements sends timestamps already expired by **event time**. Depending on version/settings, points may be rejected or invisible to queries; **never expect "just written" points to stay alive for 24 hours from write time**.

InfluxDB generations manage retention differently:

| InfluxDB Family | Retention Scope | Late-Arrival Note |
|---|---|---|
| InfluxDB 1.x OSS | Database retention policy (RP) | Shards/RPs and point timestamps determine placement; backfills must target an appropriate RP. |
| InfluxDB 2.x OSS | Bucket retention | Points older than retention may not remain queryable; check bucket retention settings. |
| InfluxDB 3 Core | Database retention (infinite by default if unset) | Expired data is filtered from **queries** by timestamp even before physical compaction deletes it. |

Common design pattern: **raw retention long enough** to cover maximum replay horizons plus operational buffer; **longer rollup retention** for reporting; archive long-term compliance data in object/warehouse storage. Never tweak retention as a "fix" for wrong device clocks.

### 10.2. Value Alerts and Stale-Data Alerts Are Two Different Problems

An alert for "temperature > 38°C over the last 5 minutes" faces three distinct cases:

1. Device is truly overheating with valid real-time data → fire temperature alert.
2. Device went offline, leaving only stale values → fire **no-data / stale-data alert**; never treat missing points as normal temperature.
3. A 10:00 reading of 39°C arrives late at 10:20 → log a "historical threshold crossed" incident per policy; **do not fire an alert claiming it is currently 39°C at 10:20**.

If clock skew injects future timestamps, checking "max event time" can fool monitors into believing the device already has fresh future data. Monitor separately:

- `last_receive_time` at the gateway using a trusted clock.
- `last_event_time` from validated source timestamps.
- `observed_lag_ms` and fraction of negative/anomalous lags.
- Missing sequence rates, duplicates/replays, queue backlogs, and write success rates.
- Events quarantined for out-of-bounds timestamps.

**Do not assume InfluxDB 1.x/2.x/3 Core alerting engines share identical behavior.** In 2.x, Checks/Notification Rules/Flux tasks follow their own model; 3 Core provides the Processing Engine/triggers without Flux. Always test late-window alert rules on your actual target engine.

### 10.3. Practical Timestamp Quality Rules

Example rule at an ingest gateway (with a trusted clock):

```text
now_utc = gateway_receive_time

if event_time > now_utc + 30 seconds:
    quarantine("future timestamp / suspected clock skew")
else if event_time < now_utc - 48 hours:
    quarantine_or_archive("too old for realtime retention")
else:
    ingest_raw_point_with_event_time()
    update_receive_time_monitor()
```

Thresholds **30 seconds** and **48 hours** are illustrative assumptions. Tune them to clock accuracy, network delays, sensor type, retention, and reporting needs. A 49-hour-old event can be completely valid for a planned backfill; avoid discarding valuable data just because it fails real-time bounds—route it to a controlled archive/replay path.

## 11. Designing a Pipeline Resilient to Late, Out-of-Order, and Skewed Data

```mermaid
flowchart LR
    D["Sensor: value, seq, device_time"]
    G["Gateway: trusted receive time"]
    V{"Valid timestamp?"}
    Q["Quarantine / investigate offset"]
    B["Raw buffer + event-id dedup"]
    I[("InfluxDB raw data")]
    W["Window / watermark / backfill"]
    R[("Rollup / dashboard")]
    A["Alerts: threshold + freshness"]
    D --> G --> V
    V -- "No" --> Q
    V -- "Yes" --> B --> I
    I --> W --> R
    G --> A
    W --> A
    Q --> A
```

**Sound implementation order:**

1. **At the source:** emit timestamps with explicit offsets/epochs, sequence/event IDs where possible, firmware version, and clock status; avoid reusing sequence numbers without a boot/session ID.
2. **At the gateway:** attach trusted receive timestamps, compare event time vs. receive time, track skew/lag, quarantine outliers, and record reasons for missing timestamps.
3. **In the ingestion path:** use durable buffers and controlled retries; log per-batch line errors; never turn retries into new events.
4. **In InfluxDB:** keep raw event times, stable tags/fields, explicit timestamp precision, and retention matching replay horizons.
5. **In processing:** deduplicate by ID/sequence, track per-source watermarks, mark provisional vs. final outputs, and support recomputation.
6. **In dashboards/alerts:** separate "latest sample by event time" from "last packet received"; display freshness, queue backlogs, and expired writes.
7. **In operations:** run failure drills for outages, clock jumps, duplicate replays, retention-exceeding backfills, and parser rollbacks.

### 11.1. Metrics for Monitoring Latency and Ordering

Assuming lag measurements have reliable clocks, collect:

| Metric | Meaning | Usage |
|---|---|---|
| `ingest_lag_ms` | Difference between write time and event time | p95/p99 tracks pipeline health; filter `clock_bad` points first. |
| `clock_offset_ms` | Estimated source clock offset | Track drift; alert when exceeding device limits. |
| `out_of_order_count` | Events with backward time/seq per source | Detect reordering after reconnects or parallel workers. |
| `late_beyond_watermark_count` | Events arriving after window closure | Gauge backfill/correction load. |
| `time_future_count` | Points exceeding gateway time excessively | Catch fast clocks or wrong time zones. |
| `oldest_buffered_event_age_s` | Age of oldest queued event | Warn on retention-expiry risk and backlog growth. |
| `last_receive_age_s` | Elapsed time since gateway last received a packet | Fire no-data alerts independent of sensor clocks. |

**Caution:** p95 of `t_receive - t_event` is distorted if multiple devices suffer clock skew. Measure `clock_offset` reliably or separate "observed lag" from "network + buffering delay" to avoid wrong conclusions.

## 12. Practice Exercises and Answers

### Exercise 1 — Classifying Phenomena

A sensor produces this sequence:

| Packet | seq | Event Time | Receive Time |
|---|---:|---|---|
| A | 201 | 08:00:00 | 08:00:01 |
| B | 203 | 08:00:20 | 08:00:21 |
| C | 202 | 08:00:10 | 08:00:35 |
| D | 204 | 08:04:00 | 08:01:00 |

**Questions:**

1. Which packet is out-of-order relative to arrival order?
2. Which packet has negative observed lag and what are possible causes?
3. If the lateness threshold is 10 seconds, which packet exceeds it?
4. At 08:00:36, if asked for "latest sample by received event time", which seq wins? Once D arrives at 08:01:00, what must be verified before trusting it as "latest"?

**Answers:**

1. C, because seq 202 / event 08:00:10 arrived after seq 203 / event 08:00:20.
2. D: event 08:04:00 yet received at 08:01:00, lag **−180 seconds**; likely a fast clock or wrong payload timestamp/timezone. It cannot be blamed on a fast network.
3. C has a **25-second** lag (08:00:35 − 08:00:10), exceeding 10 seconds; A and B do not. D is a time anomaly requiring inspection.
4. At 08:00:36, seq 203 has the latest event time among A/B/C. When D arrives, **verify `clock_quality`** so a future timestamp does not corrupt dashboards and watermarks.

### Exercise 2 — Recomputing Mean on Late Point Arrival

Window `[10:00, 10:01)` receives 28.0°C and 29.5°C before 10:01. Later, a 28.4°C sample arrives whose event time falls in that window.

**Calculations:**

- Before late point: `(28.0 + 29.5)/2 = 28.75°C`.
- After late point: `(28.0 + 29.5 + 28.4)/3 = 28.633...°C`.

**Explanation:** Direct queries over raw points update automatically once the late point is stored. If `28.75` was already materialized into a rollup, you need a resample/backfill job or a data contract defining prior rollups as provisional.

### Exercise 3 — Identifying Timestamp Errors

A device logs an event at `2026-12-01T10:00:10Z` with Unix milliseconds `1796119210000`. The client sends this number to InfluxDB's v2 endpoint with `precision=ns`.

**Error:** the server reads `1796119210000` as nanoseconds since epoch, landing near 1970 instead of 2026-12-01. **Fix:** pass `precision=ms` on v1/v2 endpoints, or multiply by 1,000,000 to convert milliseconds → nanoseconds. On native InfluxDB 3 Core v3, specify `precision=millisecond` when sending milliseconds.

### Exercise 4 — Can Watermarks Fix Skewed Clocks?

The highest seen event time is 10:05 with `allowed_lateness` = 2 minutes. A newly connected device with a clock 5 minutes fast sends `time=10:10` when real time is 10:05.

**Answer:** The watermark `max_event_time_seen - 2m` jumps to 10:08 and prematurely closes windows. Validate timestamp bounds and quarantine/correct skewed points before updating watermarks. Simply increasing `allowed_lateness` does not fix a bad source clock.

### Exercise 5 — Choosing Write Paths by Version

- **InfluxDB 1.x:** preserve event timestamp and write via `/write?db=...&precision=s` for epoch seconds.
- **InfluxDB 2.x OSS:** preserve event timestamp, configure bucket/org/token, query with Flux; task `offset` only covers bounded lateness per design.
- **InfluxDB 3 Core:** preserve event timestamp, use native `/api/v3/write_lp?db=...&precision=second` for epoch seconds; query with SQL or InfluxQL (never Flux); remember duplicate overwrites are non-deterministic.

**Follow-up question:** If retention is 24 hours and a sensor was offline for 48 hours, should you push retries directly into the real-time bucket/database? **Not by default.** Verify retention policies and route to a backfill/archive path or extend retention per requirements before sending.

## 13. Production Deployment Checklist

- [ ] Define timestamp semantics: sensor event time or gateway receive time?
- [ ] Payloads include timezone/offset or epoch + explicit unit; never mix milliseconds and nanoseconds.
- [ ] Monitor clock sync, clock offset/drift, and future-dated records.
- [ ] Never replace original timestamps with retry times.
- [ ] Include IDs/sequences to detect duplicates and out-of-order packets.
- [ ] InfluxQL/Flux/SQL queries specify version, consistent `[start, stop)` windows, and time zones.
- [ ] Alerts distinguish stale data, no-data, and future timestamps.
- [ ] Raw retention covers late-arrival/replay windows; expired backfills are tested.
- [ ] Rollups define grace periods (`allowed_lateness`) and update/recompute policies.
- [ ] Telegraf parser extracts payload timestamps accurately; verified via live query readback.
- [ ] Tested against outages, gateway reboots, clock jumps, DST, duplicate retries, and backfills.

**Key takeaway:** InfluxDB stores and queries points by timestamp; **it cannot verify whether a device's clock is truthful, nor automatically update previously published analytical snapshots**. A dependable time-series pipeline defines time provenance, validates skew, retains raw points, handles lateness, and aligns retention and alerting to each InfluxDB generation.

## Official Reference Documentation

1. InfluxDB 1.x — Line protocol and time synchronization: https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/
2. InfluxDB 1.x — Continuous Queries, `RESAMPLE EVERY/FOR`, and backfill: https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/
3. InfluxDB 2.x — Writing historical data, shards, and timestamps: https://docs.influxdata.com/influxdb/v2/reference/faq/
4. InfluxDB 2.x — Handle duplicate points: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/
5. InfluxDB 2.x — Task `offset` for late-arriving data: https://docs.influxdata.com/influxdb/v2/process-data/task-options/
6. InfluxDB 3 Core — Line protocol, timestamps, and duplicate points: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
7. InfluxDB 3 Core — Write API and timestamp precision by endpoint: https://docs.influxdata.com/influxdb3/core/api/write-data/
8. InfluxDB 3 Core — Query-time timestamp-based retention: https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
9. InfluxDB 3 Core — Writing data for any time period, optimized for recent data: https://docs.influxdata.com/influxdb3/core/get-started/write/
10. InfluxDB 3 Core — Processing Engine/triggers: https://docs.influxdata.com/influxdb3/core/get-started/process/
11. Telegraf — JSON v2 parser `timestamp_path`, `unix_ms`: https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/
12. Telegraf — Parsing timestamps/timezones and testing service inputs: https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/