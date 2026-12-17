# Historical Backfilling and Handling Late-Arriving Points

> **Chapter: Data Ingestion — InfluxDB.** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, focusing on time-series data for metrics, sensors, and events. It guides organizing a **historical backfill** and operating **late-arriving points** flows: source preparation, chunking, writing data with event times, checkpointing, retries, reconciliation, and recomputing aggregated data. The lesson concentrates on ingestion workflows; line protocol syntax and timestamp conversion are referenced only as needed to ensure accurate writes.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **backfill**, **replay**, **late arrival**, **retry**, and **reprocessing** in a time-series pipeline.
2. Plan historical loads around time ranges, data sources, retention, storage capacity, write rates, and recoverability.
3. Split data into bounded batches/chunks, manage checkpoints, and resume after errors without skipping intervals.
4. Select appropriate write APIs for InfluxDB 1.x, 2.x OSS, and 3 Core; verify actual stored data instead of relying solely on HTTP status codes.
5. Implement backoff retries, classify errors, and control duplicates during replay.
6. Handle points arriving after aggregation windows have run: re-query raw data, recompute rollups, and publish corrected results.
7. Monitor freshness, backlogs, late-point ratios, loaded point counts, and discrepancies against original sources.

## 2. Terminology and problem boundaries

The following concepts are often lumped together as "importing data", yet each addresses a distinct scenario:

| Concept | Meaning | Example |
|---|---|---|
| **Historical backfill** | Loading past data that never existed in the target InfluxDB | Migrating 30 days of CSV/Parquet files or a legacy system into a new bucket. |
| **Replay** | Re-emitting a set of events that previously passed through the pipeline | Re-reading logs from a message broker after a consumer outage. |
| **Late arrival** | A point written later than expected whose event timestamp belongs to an older window | A sensor measured at 10:00, and the gateway could not send it until 10:20. |
| **Retry** | Resending a batch/request after a transient error | An HTTP timeout or 503 forces the collector to resend. |
| **Reprocessing** | Re-running transformations/aggregations over raw data | Recomputing 5-minute averages after missing historical points arrive. |
| **Correction** | Appending or replacing published results under a controlled process | Updating the 10:00–10:05 rollup once missing samples arrive. |

A late-arriving point is not necessarily bad data; it may be a valid measurement held in a buffer during a network outage. Conversely, a timely arriving point can still carry an invalid timestamp. **Receive time and event time are two separate attributes**; backfill pipelines must preserve trustworthy event times from the source.

### 2.1. Separating real-time and historical flows

```mermaid
flowchart LR
    A["Sensors / apps / legacy systems"] --> B["Data source or durable queue"]
    B --> C["Real-time ingestion"]
    B --> D["Backfill / replay worker"]
    C --> E["Validate + normalize"]
    D --> E
    E --> F["Batch writer"]
    F --> G[("InfluxDB raw bucket / RP / database")]
    G --> H["Queries / dashboards"]
    G --> I["Recompute rollups"]
    I --> J[("Aggregated bucket / RP / table")]
    J --> H
```

Both flows may share the same schema and storage target, yet require separate controls:

- **Real-time:** prioritizes low latency, small continuous batches, and spotting stale updates.
- **Backfill:** prioritizes completeness, rate-limited throughput, range-based checkpoints, resumability, and reconciliation.
- **Late points:** may enter via real-time retries or backfill workers; consistent event timestamps and rollup update rules are critical.

Never let a massive backfill saturate write bandwidth and cause real-time Telegraf agents to time out. Allocate a dedicated throughput budget or cap concurrency for historical workers.

## 3. Preparing before a historical load

A reliable backfill starts with **data contracts and source scoping**, not by shoving an enormous file straight into the HTTP API.

### 3.1. Inventory the data source

Before starting, verify:

- Whether the source is line protocol, CSV, Parquet, legacy databases, message brokers, or application APIs.
- Target time span: e.g., `[start, stop)`, using half-open intervals so adjacent chunks never double-process boundary points.
- Whether source timestamps represent event time or export/receive time; verify epoch units and timezones.
- Whether measurement/table, tags, fields, data types, and units align with the target schema.
- Whether event IDs or sequences exist to spot duplicates or gaps.
- Whether records change post-export, and whether the source provides a consistent snapshot.
- Line count, point count, file size, generation rate, and total historical days.

**Never fabricate fresh timestamps for historical data just to make writes easier.** When sources provide reliable measurement timestamps, carry them untouched across export, transformation, retries, and writes.

### 3.2. Check retention before loading

Backfilling requires a target capable of retaining the point timestamps. If historical points are older than the target's retention policy, resending them does not make them new.

| InfluxDB family | Retention setting | What to check before backfill |
|---|---|---|
| InfluxDB 1.x OSS | Database retention policy (RP) | Target RP, shard groups, and historical timestamp span. |
| InfluxDB 2.x OSS | Bucket retention | Whether bucket retention covers both event times and replay horizon. |
| InfluxDB 3 Core | Database retention | Queries filter by timestamp; expired points may vanish from queries even before physical cleanup finishes. |

If data must be kept for 2 years while the real-time bucket retains 30 days, select an appropriate target before importing. You can use a dedicated historical raw bucket/database, provided query paths and retention rules align. **Do not alter production retention solely for a one-off backfill** without assessing storage capacity and retention policies.

### 3.3. Create a load manifest

A manifest is the pipeline's coordination ledger, stored outside InfluxDB or inside an orchestrator. Example:

| Field | Example | Purpose |
|---|---|---|
| `job_id` | `backfill-sensor-2026-12` | Identifies the run. |
| `source` | `archive/sensor-dec-01.lp` | Source lineage. |
| `target` | `sensors_raw` | Identifies target bucket/RP/database. |
| `start_time`, `stop_time` | 10:00–13:00 UTC | Half-open range to load. |
| `chunk_id` | `2026-12-01T10:00Z` | Identifier per chunk. |
| `input_lines` | 5,000 | Source line count in chunk. |
| `status` | pending/running/verified/failed | Processing state. |
| `attempts` | 2 | Attempt count. |
| `checksum` | SHA-256 of chunk | Verifies file integrity. |
| `verified_points` | 4,998 | Reconciled point count. |

The manifest reveals exactly **which chunks completed**, which need retries, and which data is verified. Never rely on a naive scalar "last timestamp" variable when multiple devices or out-of-order streams exist: one device may reach 13:00 while another still holds 10:15 data.

## 4. Choosing how to batch and chunk

### 4.1. Chunk by time and by source

A file spanning months should never go in one giant request. Partition along two dimensions:

- **Time chunk:** day, hour, or 15 minutes depending on density and processing limits.
- **Source partition:** site, device group, host group, or broker partition key.

Example: backfilling 3 hours for 300 sensors sampling every 10 seconds:

```text
3 hours × 60 minutes/hour × 60 seconds/minute ÷ 10 seconds/sample
= 1,080 samples / sensor

1,080 × 300 sensors = 324,000 data points (assuming one point per sample).
```

Splitting into 15-minute slices yields 12 time chunks (~27,000 points per chunk across all 300 sensors). You can subdivide further by site/device group to cap batch sizes. If each point holds many fields, line protocol line count remains one line/point, while field value counts and bytes must be estimated separately.

### 4.2. There is no universal optimal batch size

Start with a few thousand line protocol lines per request (e.g., **5,000 lines** as a test baseline), then measure:

- Request byte size, not just line count.
- p50/p95 response latency.
- CPU, RAM, WAL/flush, or object-store latency.
- 4xx/5xx rates, timeouts, retries, and backlogs.
- Impact on concurrent real-time writes.

A 5,000-line batch may be tiny with short numeric fields yet huge with many string tags/fields. Reverse proxy, load balancer, and server limits may sit below application limits. Size batches by **both line count and bytes**.

### 4.3. Bounded concurrency

Never launch hundreds of concurrent requests out of the gate. Scale concurrency gradually (e.g., 1 → 2 → 4 workers), measuring throughput and latency to find a stable sweet spot. Reserve headroom for real-time ingestion and dashboard queries.

When multiple workers write to the same device/time range, duplicate conflicts increase and reconciliation grows harder. Partition chunks so each chunk has clear ownership by source or time slice.

## 5. Writing history with line protocol and version-specific APIs

The examples below share the same historical reading: sensor `s01` measured 28.4°C at `2026-12-01T10:00:00Z`. The epoch seconds value is `1796119200`. This section mentions precision only as needed for requests; see the timestamp/precision lesson for deep unit coverage.

### 5.1. InfluxDB 1.x OSS — v1 write endpoint

```bash
# InfluxDB 1.x OSS; database sensors and RP raw already exist.
curl -i -X POST \
  "http://localhost:8086/write?db=sensors&rp=raw&precision=s" \
  -H "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

`/write` takes database/RP and line protocol. If authentication is enabled, supply matching credentials. Never omit timestamps during historical imports, or the server stamps current receive time.

### 5.2. InfluxDB 2.x OSS — v2 write endpoint

```bash
# InfluxDB 2.x OSS; bucket sensors_raw and write token already created.
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors_raw&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

The native v2 path routes directly by organization/bucket. Using v1-compatible clients requires DBRP mappings, which follow a different routing path. Never hand an admin token to a backfill worker that only needs write access to one bucket.

### 5.3. InfluxDB 3 Core — native v3 write endpoint

```bash
# InfluxDB 3 Core; database sensors_raw and appropriate token already exist.
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors_raw&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

Native v3 uses long precision names like `second`. If calling Core's v1/v2 compatibility endpoints, follow those endpoints' precision syntax. Never mechanically swap a v2 URL for v3 while keeping all query parameters unchanged.

### 5.4. Sending line protocol files by chunk

Example `chunk-0001.lp` holding lines of uniform precision:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
sensor_temperature,site=hcm,device_id=s02 value_c=29.1 1796119200
sensor_temperature,site=hcm,device_id=s01 value_c=28.5 1796119210
```

With InfluxDB 2.x:

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors_raw&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary @chunk-0001.lp
```

Use `--data-binary` to transmit raw file bytes without altering newlines or encodings. In production, workers read manifests to locate files/chunks and mark completion only after verifying responses and readback/reconciliation.

## 6. Orchestrating backfills: checkpoints, retries, and resuming after failure

### 6.1. Chunk lifecycle states

Each chunk should transition through observable states:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Validating
    Validating --> Ready: schema/time/count valid
    Validating --> Rejected: invalid data
    Ready --> Writing
    Writing --> Submitted: HTTP succeeded
    Writing --> RetryWait: transient error
    Writing --> Failed: data/auth error
    RetryWait --> Writing: bounded retry
    Submitted --> Verifying
    Verifying --> Verified: reconciliation passed
    Verifying --> RetryWait: missing data / uncertain
    Verified --> [*]
    Rejected --> [*]
    Failed --> [*]
```

**Checkpoints must be durably persisted** in the orchestrator, not solely in worker RAM. If a worker is killed after the server accepts the request but before the manifest records `Verified`, the chunk may be re-sent. Design for **at-least-once delivery** with explicit duplicate handling.

### 6.2. Retries by error category

| Condition | Handling | Retry whole batch? |
|---|---|---|
| Timeout / network reset | Backoff wait, check target state if needed, resend per idempotency rules | Possible, if batch has stable point identities and duplicate rules are accounted for. |
| HTTP 429 / rate limit | Honor `Retry-After` if present, cut concurrency | Yes, after wait period. |
| HTTP 500/502/503/504 | Backoff with jitter, bounded attempts, alert on exhaustion | Usually yes, after considering whether the server may have received it. |
| HTTP 413 / payload too large | Split batch into smaller chunks | Never resend the same oversized batch. |
| HTTP 400 / line protocol or schema error | Save error body, locate bad lines/fields, fix source | Do not retry unchanged batch. |
| HTTP 401/403 | Fix token, permissions, or auth | Do not retry continuously. |
| HTTP 404 | Check endpoint, database/bucket, or API path | Do not retry blindly. |

Example backoff: 1s → 2s → 4s → 8s, plus random **jitter** and a hard cap. Numbers are initial settings; tune for real timeouts, rate limits, and SLOs. Never create infinite retry loops where one bad batch permanently ties up a worker.

### 6.3. Distinguish "request succeeded" from "chunk verified"

HTTP 204 from a write API generally means the server accepted the request per endpoint contract. It does not prove:

- Points landed in the intended database/bucket/RP.
- Timestamps were interpreted with the intended precision.
- Every line in the batch was accepted under the version/endpoint's partial-write rules.
- Rollups or dashboards updated.
- Data will remain queryable under retention.

Therefore, manifests should track distinct fields:

- `submitted_at` and `http_status`.
- `response_error` or rejected line count if returned by the API.
- `verified_at`, readback point count, and delta against source.
- `attempts`, `next_retry_at`, and `last_error`.

Never mark a chunk `verified` solely because `curl` returned HTTP 204.

## 7. Duplicate points and safe replay

Retries and backfills may resend points already stored. InfluxDB identifies a point by **measurement/table + tag set + timestamp**; lines sharing this identity do not create separate rows as in an OLTP table.

### 7.1. Differences between TSM and InfluxDB 3 Core

| Product family | When rewriting the same point identity |
|---|---|
| InfluxDB 1.x/2.x OSS (TSM) | Field sets merge; if the same field key appears on the newer point, the newer value overwrites the older value. |
| InfluxDB 3 Core | No "last write wins" guarantee when conflicting values hit the same field; outcomes can depend on flush/compaction. |

Therefore:

- **Retry with same payload, timestamp, and tags:** generally easier to control, though manifests and checks remain necessary.
- **Replaying two distinct events sharing timestamp/tag set:** they may merge into one point; do not rely on a TSDB for exact event deduplication.
- **Corrections with updated values:** do not assume resending the same point updates cleanly across all versions, especially Core.

### 7.2. Designing replay

1. Keep event IDs/sequences at the source or durable queue to deduplicate before writing.
2. Use stable event timestamps; retries must never mint fresh timestamps simply because send time changed.
3. Persist manifests/checkpoints per chunk, supporting re-verification after ambiguous timeouts.
4. If revisions must be tracked, design a separate correction measurement/table or maintain revisions in a controlled source rather than overwriting conflicting points.
5. Avoid making unique event IDs tags by default on TSM due to series cardinality spikes; choose ID placement according to query needs and scale.

**At-least-once** is the typical reality: pipelines can resend. Accurate totals require dedup/aggregation rules in the application or streaming layer rather than relying purely on HTTP retries.

## 8. Handling late-arriving points and recomputing rollups

A point whose event time falls inside an older window can still land in raw storage after that window was already aggregated. Direct queries against raw data will see the point once saved; however, previously **materialized rollups** do not recompute automatically just because a late raw point arrives.

Example window `10:00–10:05 UTC`:

- At 10:05, the system had 29/30 samples, recording a provisional mean of 28.6°C.
- At 10:12, the 30th sample arrives late at 29.4°C.
- The true 30-sample mean differs from the rollup saved at 10:05.

Decide explicitly whether published outputs are **provisional** (subject to revision) or **final** (locked after allowed lateness). When late points arrive past the cutoff, trigger a controlled correction/recomputation instead of silently ignoring them.

### 8.1. InfluxDB 1.x — backfilling rollups with InfluxQL

In InfluxDB 1.x, `SELECT ... INTO` can recompute a historical range from a raw measurement into a target measurement. Example assuming database `telemetry` with RPs `raw` and `rollup`:

```sql
-- InfluxDB 1.x OSS; run only after confirming target RP and recompute range.
SELECT MEAN("value_c") AS "mean_value_c"
INTO "telemetry"."rollup"."sensor_temperature_5m"
FROM "raw"."sensor_temperature"
WHERE time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T11:00:00Z'
GROUP BY time(5m), "site", "device_id"
```

Test the statement on a narrow slice and verify results first. If old rollups already exist at the target, define replacement/overwrite rules beforehand; do not assume `SELECT INTO` automatically deletes stale incorrect entries. Continuous Queries can use `RESAMPLE EVERY ... FOR ...` to recalculate recent windows, yet `FOR` covers only its configured span and does not replace full historical backfills.

### 8.2. InfluxDB 2.x OSS — backfilling with Flux

A Flux query can read a historical raw slice, aggregate, and write to a rollup bucket:

```flux
// InfluxDB 2.x OSS; run manually for a defined backfill range.
from(bucket: "sensors_raw")
  |> range(
    start: 2026-12-01T10:00:00Z,
    stop: 2026-12-01T11:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
  |> to(bucket: "sensors_5m")
```

Prerequisites: token has read access to `sensors_raw` and write access to `sensors_5m`; target bucket retention covers the dates. Test a single window, inspect rollup timestamps and field names, and apply your defined correction policy if overwriting existing windows.

A Flux task `offset` delays scheduled runs to wait for expected stragglers. However, `offset` **does not automatically re-run arbitrary historical windows**. Old backfills still require executing queries with explicit `range(start, stop)`.

### 8.3. InfluxDB 3 Core — SQL to read, write pipeline to materialize

InfluxDB 3 Core uses SQL for analytics. Example computing 5-minute averages:

```sql
-- SQL on InfluxDB 3 Core; queries a specific historical range.
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(value_c) AS mean_value_c,
  COUNT(value_c) AS sample_count
FROM sensor_temperature
WHERE time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T11:00:00Z'
GROUP BY 1, 2, 3
ORDER BY window_start, site, device_id
```

Query results can be exported via client/CSV or handled by a worker that converts each row to line protocol for a rollup database/table and writes via the v3 API. Illustrative output line:

```text
sensor_temperature_5m,site=hcm,device_id=s01 mean_value_c=28.7,sample_count=30i 1796119200000000000
```

**Do not mistake a SQL query for a rollup write operation:** the SQL above is purely a read/aggregation query. Use a worker or supported processing mechanism in your Core edition to serialize results and write through the write API. InfluxDB 3 Core **does not support Flux**, so 2.x Flux pipelines cannot backfill Core.

## 9. Retention and backfill boundaries

Retention is a critical boundary for historical ingestion. A pipeline can succeed in sending requests yet find points unqueryable because event timestamps exceed retention age.

### 9.1. Calculating the replay horizon

Suppose:
- Sensors can stay offline up to 48 hours.
- Workers may take 6 hours to replay the backlog.
- Operations needs a 24-hour buffer for incident handling.

The replay horizon needs at least `48h + 6h + 24h = 78h`, before factoring in longer dashboard retention needs. Raw retention must satisfy both the replay horizon and business needs, not just normal ingestion intervals.

### 9.2. Resending does not reset retention age

A point stamped 20 days ago resent today still carries an **event time 20 days old**. If the target keeps only 7 days, resending does not make it fresh data. Choose a bucket/RP/database with adequate retention, or route to an archive path.

In InfluxDB 3 Core, retention is evaluated by timestamp at query time; expired data may be excluded from results prior to physical deletion. In 1.x/2.x, retention policies/buckets also age out data by point timestamps and shard/engine mechanics. Always test a sample point against your exact target version in staging.

## 10. Operational example: 3-hour sensor outage

A factory runs 300 sensors measuring every 10 seconds. The gateway goes offline for 3 hours and then backfills the gap. Target is InfluxDB 2.x OSS:

- Raw bucket: `sensors_raw`, 30-day retention.
- Rollup bucket: `sensors_5m`, 365-day retention.
- Source timestamps are UTC event times.
- Each point carries `site`, `device_id`, `value_c`.

### 10.1. Estimate volume and chunking

```text
1 sensor: 3 × 60 × 60 / 10 = 1,080 samples
300 sensors: 1,080 × 300 = 324,000 points
At 5,000 lines per batch: ~65 batches
```

This is an initial estimate. Before running the full load, test 1–2 small chunks and measure bytes, write latency, error rates, CPU/storage, and real-time impact.

### 10.2. Prepare batches and manifest

Example `sensor-20261201-1000-1015.lp` covering a 15-minute window:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
sensor_temperature,site=hcm,device_id=s01 value_c=28.5 1796119210
sensor_temperature,site=hcm,device_id=s02 value_c=29.1 1796119200
```

The manifest records `chunk_id`, `start`, `stop`, line count, checksum, and status. The next chunk begins exactly at the prior chunk's `stop` to prevent overlaps or gaps.

### 10.3. Write chunk

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors_raw&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary @sensor-20261201-1000-1015.lp
```

Raise worker concurrency only after small batches verify cleanly. On ambiguous timeouts, hold the chunk in `submitted_unknown` and reconcile/retry under duplicate policy rather than marking verified prematurely.

### 10.4. Reconcile raw data

Verify the loaded window using Flux:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2026-12-01T10:00:00Z,
    stop: 2026-12-01T10:15:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c"
  )
  |> group(columns: ["site", "device_id"])
  |> count()
```

Compare per-device counts against valid source line counts. Never check only a site-wide total: 100 missing points on one sensor can be masked by 100 duplicate points on another.

### 10.5. Recompute rollups and verify dashboards

Once raw chunks are verified, run the Flux backfill from section 8.2 over the matching range. Then read `sensors_5m` and verify expected sample counts per 5-minute window. Dashboards should show both the historical points and updated rollup values.

If backfills run concurrently with real-time Flux tasks, partition time ranges or coordinate locks so two jobs do not race on the same window. If running concurrently anyway, predefine duplicate/correction handling.

## 11. Reconciliation: how do you know enough was loaded?

Reconciliation must compare **source against destination** across identical ranges, filters, and counting rules.

| Check | Method | Signal to investigate |
|---|---|---|
| Total valid source lines | Count post-validation/transform | Differs from submitted batch counts. |
| Target point count | Query by time range and tags | Fewer or more than source. |
| Min/max timestamps | Compare source and target bounds | Wrong precision, timezone, or chunk boundaries. |
| Per-device count | Group by `device_id` | One device's data loss hidden by grand totals. |
| Min/max/mean | Compare chunk summary statistics | Wrong field type/unit or transform bug. |
| Missing intervals | Check sequence or expected sample cadence | Backfill skipped a slice. |
| Duplicate events | Dedup by source event ID/sequence | Repeated retries or replays. |
| Late-point ratio | Distribution of receive time minus event time | Queue backlog or slow network. |

Not every system can rely on InfluxDB `COUNT` to prove event uniqueness: events sharing point identity merge. Reconciling **event** counts requires source event IDs or an authoritative event store.

### 11.1. Chunk completion rules

Mark `verified` when:

- Write requests succeeded under the exact API/endpoint semantics.
- Zero unresolved line errors remain.
- Readback queries succeed against the target time range and destination.
- Partition counts/statistics match within reconciliation tolerances.
- Manifest stores response metadata, checksum, source line count, and verified point count.

If the API returns a generic error or partial-write response, inspect errors and query stored data before retrying. Never assume total batch failure or total batch success solely from status codes.

## 12. Monitoring ingestion and coordinating with real-time traffic

A backfill is not judged purely by speed. Operational metrics to monitor:

| Metric / Signal | Meaning | How to use |
|---|---|---|
| `backfill_points_submitted` | Total points sent | Track ingestion progress. |
| `backfill_points_verified` | Total points reconciled | Track true completion progress. |
| `backfill_chunk_retry_total` | Retry count | Spot source/target instability. |
| `backfill_oldest_pending_age_seconds` | Age of oldest pending chunk | Alert on stalled backlogs. |
| `ingest_write_latency_ms` | Write API latency | Tune batching/concurrency. |
| `late_points_total` | Points arriving outside SLA | Assess collection path health. |
| `rollup_recompute_total` | Windows recalculated | Track corrections. |
| `realtime_write_error_rate` | Write errors on live streams | Ensure backfill does not disrupt active collectors. |

Operational guardrails might state "backfill must not push real-time p95 write latency above 2× baseline" or "halt concurrency increases if 5xx exceeds 1%". Those figures are examples; measure real baselines before setting SLOs.

### 12.1. Safe scheduling practices

- Run backfills off-peak when sharing resources.
- Cap worker concurrency and batch bytes.
- Prioritize real-time writes when dashboards/alerts depend on freshness.
- Pause load increases whenever disk/object-store latency or query latency spikes.
- Persist resume checkpoints so interrupted runs continue without restarting from zero.
- After completion, run reconciliation and rollup recomputation before publishing final reports.

## 13. Playbook for handling a late-arriving point

Suppose an event stamped `10:02:30` arrives at `10:17:00`:

1. **Validate source:** check event ID, device ID, timestamp, and payload validity; verify event time is plausible.
2. **Check ingestion:** inspect queues/buffers for backlogs or retries; verify whether the point was already sent.
3. **Check retention:** confirm the raw bucket/RP still retains `10:02:30`.
4. **Write raw:** use original event timestamp and appropriate batching; optionally log arrival metadata for lag analysis.
5. **Reconcile:** query the `10:02:30` window and confirm point identity/value.
6. **Identify affected rollups:** locate summary windows covering that event time, e.g., `10:00–10:05`.
7. **Recompute/correct:** re-run the narrowest practical slice; record update version or timestamp.
8. **Protect alerts/dashboards:** avoid firing stale real-time alerts merely from replaying historical data; separate historical alerts from live status.
9. **Update manifest:** mark the chunk/late event verified with reason and modified summary metrics.

## 14. Practice exercises with solutions

### Exercise 1 — Sizing a backfill

500 devices emit one point every 15 seconds; 2 hours must be backfilled.

**Solution:**

```text
2 × 60 × 60 / 15 = 480 points/device
480 × 500 = 240,000 points
```

At 4,000 lines per batch, this requires ~60 batches. This is an initial estimate; recalculate using post-transform valid lines and actual payload bytes.

### Exercise 2 — Choosing retry behavior

A worker sends a chunk and hits a timeout. The server may have accepted the request, yet the worker got no response.

**Question:** Can you mark the manifest `failed` and immediately resend?

**Solution:** Do not mark definitively failed. Record **submitted unknown**, inspect target data for that timestamp/partition range if possible, and retry per idempotency policy. On retry, apply version-specific duplicate rules: TSM 1.x/2.x merges field sets with later writes winning on matching keys; Core gives no last-write-wins guarantee on conflicting fields.

### Exercise 3 — Points older than retention

A bucket retains 7 days, and a worker tries to load data with event times 20 days old.

**Solution:** Do not treat today's write as refreshing point age. Select a bucket/database with long enough retention or an archive path; verify readability by timestamp on the target version. If data was already expired by retention, raising current retention will not resurrect deleted data.

### Exercise 4 — Late point alters a rollup

A 5-minute window had 29/30 samples when the scheduled task recorded `AVG`. The 30th sample arrives late.

**Solution:** Raw queries will reflect all 30 points once stored, yet the materialized rollup retains the old average unless recomputed. Run a backfill query for that window: InfluxQL `SELECT INTO` on 1.x, Flux `range()` + `aggregateWindow()` + `to()` on 2.x, or SQL query + worker writing line protocol on Core.

### Exercise 5 — Why total count matches while one device is missing data

The source holds 100,000 points and the target query returns 100,000 points, yet sensor `s01` is missing 100 points and `s02` has 100 extra points from duplicate/replay writes.

**Solution:** Global totals hide per-partition discrepancies. Reconcile grouped by `site/device_id`, time slices, and source event IDs/sequences. InfluxDB point `COUNT` does not prove original event counts if events can share point identities.

### Exercise 6 — Choosing backfill tools by version

| Version | Historical write path | Rollup recomputation method |
|---|---|---|
| InfluxDB 1.x OSS | `/write?db=...&rp=...` with line protocol | InfluxQL `SELECT INTO`, CQ `RESAMPLE` for recent windows |
| InfluxDB 2.x OSS | `/api/v2/write?org=...&bucket=...` | Flux query/task, `aggregateWindow()`, and `to()` |
| InfluxDB 3 Core | `/api/v3/write_lp?db=...` | SQL read/aggregate; worker/processing pipeline serializes and writes rollup via v3 API |

## 15. Pre-completion backfill checklist

- [ ] Data source, `[start, stop)` span, and event-time semantics verified.
- [ ] Schema, field types, units, and timestamp precision verified.
- [ ] Target retention covers the full historical span.
- [ ] Files/chunks have checksums, line counts, and manifests.
- [ ] Batches bounded by both line count and bytes; concurrency avoids starving real-time streams.
- [ ] Retries use backoff/jitter, attempt caps, and error classification.
- [ ] Durable checkpoints; timeouts never treated as definitive failures.
- [ ] Duplicate/replay rules match the exact InfluxDB engine.
- [ ] Every chunk verified via query/readback and reconciled per partition.
- [ ] Late points affecting rollups trigger recomputation or corrections.
- [ ] Dashboards/alerts separate historical corrections from current live status.
- [ ] Manifests, final counts, and unresolved errors archived.

## 16. Conclusion

Historical ingestion is an **orchestrated workflow**, not simply pushing a huge file to a write API. A solid backfill defines clear boundaries, preserves event timestamps, chunks and batches safely, checkpoints durably, limits retries, controls duplicates, and reconciles against sources. Late-arriving points belong in raw storage at their true event time; whenever they land inside already-aggregated windows, pipelines must recompute or publish corrections.

Implementation changes by engine: InfluxDB 1.x uses databases/RPs and InfluxQL; 2.x uses orgs/buckets, write API v2, and Flux; 3 Core uses databases, native v3 writes, and SQL for queries. **Never apply a single retry, duplicate, or rollup policy blindly across all editions.** Test against the target endpoint/engine, verify persisted data, and mark completion only when manifests and readback both pass.

## Official InfluxData references

1. InfluxDB 1.x — *Write data / HTTP API*: https://docs.influxdata.com/influxdb/v1/api/write/
2. InfluxDB 1.x — *Continuous Queries*, `RESAMPLE EVERY/FOR`: https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/
3. InfluxDB 1.x — *SELECT INTO*: https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-into-clause
4. InfluxDB 2.x — *Write data / HTTP API*, batching and precision: https://docs.influxdata.com/influxdb/v2/api/write-data/
5. InfluxDB 2.x — *Flux aggregateWindow*: https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/
6. InfluxDB 2.x — *Flux to() function*: https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/to/
7. InfluxDB 2.x — *Task options*, including `offset`: https://docs.influxdata.com/influxdb/v2/process-data/task-options/
8. InfluxDB 2.x — *Handle duplicate points*: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/
9. InfluxDB 3 Core — *Write line protocol with HTTP API*: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
10. InfluxDB 3 Core — *Line protocol reference and duplicate points*: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
11. InfluxDB 3 Core — *SQL time and date functions*, `date_bin`: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
12. InfluxDB 3 Core — *Data retention*: https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/
