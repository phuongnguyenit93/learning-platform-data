# Dual-Write, Drift Tracking, and Determining the Cutover Milestone

> **Chapter:** Version Migration. **Scope:** designing the parallel-run phase between an existing InfluxDB system and a target system; monitoring each write path, measuring data and query drift, running shadow reads, and determining a controllable, reversible cutover milestone. Examples focus on migrating from InfluxDB 1.x/2.x to InfluxDB 3, though the principles apply to other version or endpoint transitions.

Dual-write is not a one-click migration button. During parallel operation, two databases can receive the same event yet have different buffers, retries, schemas, timestamp precisions, and error handling. One side may succeed while the other rejects; queries can return differing results even when both receive writes; or one output can accumulate backlog while dashboards appear normal.

The objective of this phase is to prove three things prior to cutover:

1. **Coverage:** every protected event reaches both targets, or is explicitly logged in a queue for compensating delivery.
2. **Parity:** data and query results on the new target match the source under defined comparison rules.
3. **Recoverability:** if defects appear after switching reads/writes, operations can revert to the source without an uncontrolled data-loss window.

Do not treat HTTP 2xx on one side as proof both sides committed. Do not treat matching total point counts as proof all data is identical. The cutover milestone is chosen only when measured metrics, drained backlogs, and rollback conditions are clear.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish dual-write, backfill, shadow read, canary read, and cutover.
2. Choose where to fan out data: application, message broker, Telegraf, or intermediate pipeline.
3. Design idempotency and handle retries when one target succeeds and the other fails.
4. Align schemas, tags/fields, timestamp precision, and retention across InfluxDB generations.
5. Understand differences between v1/v2 compatibility write APIs and the native v3 API.
6. Build drift checks across time, measurements/tables, tag dimensions, and aggregates.
7. Convert Flux queries to SQL/InfluxQL and verify semantics.
8. Set alert thresholds for write errors, buffer backlogs, lag, and data mismatches.
9. Execute shadow reads, canary reads, and staged endpoint cutovers.
10. Define stop triggers, rollback procedures, and when to turn off dual-write.

## 2. Terminology and Roles in Migration

| Concept | Meaning | Purpose |
|---|---|---|
| Backfill | Loading historical data prior to a defined milestone into the new target | Bring target up to near source state |
| Dual-write | Each new event is sent to both source and target | Keep both sides receiving live data |
| Shadow read | Run queries against target without serving results to users | Verify query parity and performance |
| Canary read | Shift a small group of users/applications to read from target | Validate behavior under limited real traffic |
| Cutover | Switch primary read/write role to target | Complete endpoint transition |
| Drift | Differences in data, schema, timestamps, query results, or latency between the two sides | Detect incomplete parity |
| Watermark/checkpoint | Marker identifying data snapshotted, processed, or verified | Connect backfill to live stream and detect gaps |
| Rollback | Return traffic to source or a verified state | Restore service when target misses criteria |

Backfill and dual-write cover two different time periods. Backfill moves historical data to the target; dual-write keeps new data synchronized while backfill and testing proceed. Shadow reads verify queries; canary reads verify live behavior; cutover switches the primary serving system.

## 3. Identifying the Source of Truth and Designing Fan-Out Paths

Before enabling dual-write, explicitly designate:

- **System of record:** which side is considered the authoritative data source during each phase.
- **Event identity:** how a unique event is identified, such as an application event ID or composite business key.
- **Event time:** when the event occurred, distinct from when the database received the write.
- **Checkpoint:** message broker offset, sequence number, or reproducible watermark.
- **Retry owner:** component responsible for retrying and tracking per-target delivery outcomes.
- **Cutover owner:** person authorized to approve traffic switching based on agreed metrics.

There are three common fan-out patterns:

| Fan-out approach | Suitable when | Risks to control |
|---|---|---|
| Application writes directly to two databases | Few applications, client code can be modified and per-write state tracked | Partial request success; must manage retries and idempotency directly |
| Message broker/event stream fans out to two consumers | System already has Kafka or durable queues needing replay and checkpoints | Must manage offsets, retention, consumer lag, and event ordering |
| Telegraf with multiple outputs | Data is collected/normalized via Telegraf | Each output has an independent buffer; no shared transaction across databases |

Prefer a durable, replayable event source if applications must guarantee zero lost events. If using direct dual-write, never send one request to source, wait for response, then send to target without persisting per-target state: the process can crash between the two requests with no record of what needs compensating delivery.

## 4. Dual-Write with Telegraf

Telegraf lets you declare multiple output plugins within a single agent, including multiple instances of the same plugin. Each output receives metrics passing its own filters and delivers independently to its destination. This is a straightforward way to send identical telemetry to InfluxDB 2.x and InfluxDB 3 during validation.

Example agent writing simultaneously to an InfluxDB 2.x bucket and an InfluxDB 3 database:

```toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 5000
  metric_buffer_limit = 100000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffers"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  alias = "source-v2"
  urls = ["https://influx-v2.example.net:8086"]
  token = "$INFLUX_V2_TOKEN"
  organization = "operations"
  bucket = "telemetry"

[[outputs.influxdb_v3]]
  alias = "target-v3"
  urls = ["https://influx-v3.example.net:8181"]
  token = "$INFLUX_V3_TOKEN"
  database = "telemetry"
```

For an InfluxDB 1.x source, you can use `outputs.influxdb` with the appropriate database/retention policy and credentials. For a v3 target, use `outputs.influxdb_v3` for new workloads; when keeping legacy clients, v1/v2 compatibility endpoints allow staged transitions.

### 4.1 Per-Output Buffers and Failures

Each output maintains its own buffer. When one destination becomes unreachable, batches for that output are retained and retried on subsequent flush cycles. By default buffers reside in memory; when full, Telegraf drops the oldest metrics to accept newer ones. If Telegraf stops, in-memory buffers are lost.

You can set `buffer_strategy = "disk"` so each output writes its buffer to a write-ahead log inside `buffer_directory`. After restarting, Telegraf flushes persisted entries before sending new metrics. However, disk buffer capacity is not automatically capped; monitor directory disk usage, inodes, growth rate, and alert before disk exhaustion.

One output can continue writing to the source while the target output is retrying, or vice versa. This keeps the system running during a partial outage, yet introduces temporary drift. Monitor separately:

- Output alias and destination health.
- Batch write successes/failures and retries.
- Buffer size and oldest buffered metric age.
- Disk usage of `buffer_directory`.
- Dropped/rejected metrics if reported by the plugin.
- Time for the target to catch up after an outage.

Telegraf provides no distributed commit across two outputs. Disk buffers also do not replace a message broker or event ledger when you must prove every event was acknowledged by both destinations. If the input source is a queue, evaluate input tracking/acknowledgment settings to avoid acking events before outputs persist durably.

### 4.2 Intentional Use of Filters

By default, every output receives all metrics matching its filters. If one output configures `namepass`, `namedrop`, `tagpass`, `tagdrop`, `fieldinclude`, or `tagexclude`, the two targets may receive different datasets. This can be intentional during canarying, but must be documented in the migration manifest. When checking parity, do not compare two outputs with differing filters and conclude a database dropped data.

In the initial phase, keep identical pipeline processors, aggregators, and metric filters for both outputs. If schema transformation is needed for the target, perform it in a versioned pipeline and test separately; do not alter processors mid-drift-measurement without re-establishing baselines.

## 5. Application-Layer Dual-Write: Outbox and Per-Target State

If applications write directly to two databases, persist delivery state per destination. A request can succeed on source and fail on target. Retrying the entire request can double-write source; skipping retries leaves target missing data.

Transactional outbox pattern:

1. Within the business transaction, save the event to an outbox table with an event ID and payload.
2. A worker reads the outbox and dispatches the event to source, target, or both.
3. Record success state independently per destination.
4. Mark the event complete only when the defined acknowledgment policy is met.
5. Retry failed destinations with backoff; store attempt count, last error, and success timestamp.
6. Provide a dead-letter path and an audited replay tool.

Example status table:

| event_id | source_status | target_status | next_action |
|---|---|---|---|
| evt-1001 | delivered | delivered | Complete |
| evt-1002 | delivered | retrying | Retry target |
| evt-1003 | retrying | delivered | Retry source |
| evt-1004 | failed | failed | Dead-letter/review |

An outbox does not turn two databases into an atomic distributed transaction. It creates a durable log enabling retries and reconciliation. With a message broker, apply the same principle using separate consumer groups, separate offsets/checkpoints per target, and sufficient retention to replay when one consumer falls behind.

### 5.1 Idempotency and Retries

Every event needs a stable identifier at the application or event-stream layer. Do not use timestamp alone as an event ID: multiple events can share a timestamp, and precision may be converted across APIs.

In InfluxDB, point identity relies on measurement/table, tag set, and timestamp. InfluxDB 1.x/2.x and InfluxDB 3 do not behave identically when rewriting duplicate points. In InfluxDB 3, duplicate points merge field sets; if two writes set the same field to different values, you cannot rely on send order to guarantee last-write-wins. Therefore, retries must resend immutable payloads; never use overwrites at the same timestamp to update latest values. If per-event auditing is required, keep event IDs in the source ledger or design append-only records with suitable keys/timestamps—do not arbitrarily add UUID tags to every point if that causes excessive cardinality.

## 6. Aligning Schemas and Write Semantics Across Generations

Dual-write is meaningful only when both targets interpret the same payload under the same conventions. Before sending data, establish a schema contract specifying measurement/table, tag keys, field keys, field types, timestamp source, precision, retention, and late-data handling rules.

### 6.1 Concept Mapping

| InfluxDB 1.x/2.x | InfluxDB 3 | What to verify |
|---|---|---|
| Database + retention policy (v1) | Database | How retention and namespace naming map |
| Bucket (v2) | Database | Bucket ID/name, retention, and target database |
| Measurement | Table | Name/casing, special characters, and schema |
| Tag | Tag column | Tag keys, string type, ordering/primary key |
| Field | Field column | Numeric/string/boolean types and null behavior |
| Timestamp | `time` column | Event time, UTC, and precision |

InfluxDB 3 uses a database/table/column model. A v2 bucket corresponds to a v3 database; a v1/v2 measurement corresponds to a v3 table. However, name mapping does not imply identical legacy semantics. Retention, query APIs, schema evolution, and duplicate handling must be verified individually.

### 6.2 Tags and Fields in InfluxDB 3

Tag columns in an InfluxDB 3 table are immutable once the table is created. A new tag key cannot simply be appended to an existing table the same way as legacy schemas. Tag keys and field keys also cannot share the same name in a table.

Consequently:

- Finalize all tag keys before starting dual-write.
- Create tables using a payload/schema with consistent tag key ordering.
- Never let Telegraf or apps send `site` sometimes as a tag and sometimes as a field.
- Verify consistent field types: integer, unsigned integer, float, string, or boolean.
- Keep tag and field names distinct; do not convert field `status` into tag `status` within the same table.
- If a new schema is needed, evaluate creating a new table/database or schema migration per the exact product/version capabilities.

Example schema contract:

| Table | Tags | Fields | Timestamp |
|---|---|---|---|
| `env_sensor` | `site`, `device_id`, `firmware` | `temperature_c: float`, `humidity_pct: float`, `battery_mv: integer` | UTC nanosecond |
| `machine_state` | `plant`, `machine_id` | `state: string`, `rpm: float`, `alarm: boolean` | UTC nanosecond |

### 6.3 Timestamp Precision and Event Time

Choose one common precision for payloads and configure it explicitly on both outputs. InfluxDB 1.x/v2-compatible endpoints require explicit precision or fall back to API defaults; native v3 `/api/v3/write_lp` defaults to auto-detect by magnitude. During dual-write, do not rely on auto-detect because small timestamps or test values can be misread as seconds/milliseconds/microseconds unintentionally.

Principles:

- Preserve original event time; never substitute Telegraf flush time or database ingest time.
- Normalize timezones to UTC.
- Choose precision suited to devices and data sources; do not artificially inflate precision if sources only provide milliseconds.
- Check min/max timestamps post-write to catch order-of-magnitude errors.
- Use identical time windows and boundaries during reconciliation.
- Define late-arriving data and the grace period before finalizing drift checks.

For example, millisecond timestamps must be sent with `precision=ms` to v1/v2-compatible APIs; native v3 can use `precision=millisecond`. Even though v3 stores timestamps internally as nanoseconds, millisecond payloads do not magically gain nanosecond resolution.

### 6.4 Write Endpoints and Partial Success

InfluxDB 3 provides three line protocol endpoints:

| Endpoint | Purpose | Batch with one invalid line |
|---|---|---|
| `/write` | v1 client compatibility | Rejects entire batch |
| `/api/v2/write` | v2 client / Telegraf `outputs.influxdb_v2` compatibility | Rejects entire batch |
| `/api/v3/write_lp` | Native v3 write API | Default accepts valid lines and returns errors for rejected lines (`accept_partial=true`) |

With the native v3 API, you can set `accept_partial=false` to reject the entire batch. By default, partial writes create a situation returning HTTP 400 while some points were already persisted. Do not treat 400 as meaning zero points were written; parse the error body and count accepted/rejected lines.

Conversely, v3's v1/v2 compatibility endpoints are all-or-nothing. If one line is invalid, the entire batch is rejected and `accept_partial` has no effect. Pick consistent APIs and policies; log status, rejected lines, batch IDs, and retries. Avoid blindly retrying partial batches because already accepted lines would be re-sent.

**Distinguish target products:** InfluxDB 3 Core, Enterprise, and Cloud single-tenant expose the native v3 write API; InfluxDB Cloud Serverless uses v1/v2 compatibility endpoints and does not expose native `/api/v3/write_lp`. Before configuring output plugins or clients, verify the API surface of the exact product/edition rather than inferring from the "InfluxDB 3" label.

## 7. Backfill and Checkpoints: Connecting Historical Data to Live Data

Dual-write does not transfer history. Prior to cutover, the target must hold both historical data required by queries and live data produced during migration. Design checkpoints to leave no gap between backfill and the live stream.

### 7.1 Prefer Replayable Checkpoints

Ideally, use a message broker offset/sequence or event log as the checkpoint. General procedure:

1. Establish checkpoint `C` at a consistent point in time.
2. Create a source snapshot/export representing data committed up to `C`.
3. Start or verify the dual-write consumer is processing all events after `C` to both destinations.
4. Import the snapshot to target in bounded batches.
5. Replay from checkpoint `C` honoring source ordering rules.
6. Use event IDs to detect duplicates and log replay outcomes.
7. Wait for consumer lag to reach 0 or below an approved threshold before running drift checks.

Snapshot and stream must have an unambiguous checkpoint relationship. If the snapshot includes event `C` while consumer replay also sends `C`, deduplication rules are required. If the snapshot ends before `C` while replay starts after `C`, data in between can be lost. Explicitly document inclusive/exclusive offset or sequence bounds.

### 7.2 When Only Timestamp Watermarks Exist

If the source lacks log offsets, timestamp watermarks can be used, provided late-arriving data and clock skew are accounted for. A sensor may send today a sample carrying yesterday's event time; filtering solely `time > T0` misses late samples.

Practical approach:

- Choose an overlap window larger than observed ingest latency.
- Export snapshots with fixed time boundaries.
- Run dual-write continuously during backfill.
- Reconcile event/point identity within the overlap zone.
- Finalize the watermark only after the late-data window closes and source backlogs clear.

Do not treat timestamps as sequence numbers. If zero-loss guarantees are required, add a durable event log or briefly pause ingest to lock a consistent snapshot/checkpoint.

### 7.3 Preventing Backfill from Starving Live Writes

Backfill can generate far higher load than steady-state ingest. Run by time partition or measurement/table, throttle batch size/concurrency, and watch target write latency, WAL, compaction, CPU, object storage, and query SLOs. If live writes slow down, throttle or pause backfill; never let historical jobs delay live telemetry.

Separate backfill metrics from live dual-write metrics. Record completed partitions, points read, points written, rejected counts, retries, and checksums. Re-run a partition only after retry policies and duplicate semantics have been verified.

## 8. Tracking Drift: Measuring Both Completeness and Correctness

Drift takes several forms. Distinguish **delivery lag** (target hasn't caught up), **data loss** (target is missing required records), **schema drift** (differing structure), **semantic drift** (queries return different meanings), and **performance drift** (new target is slower or more error-prone).

### 8.1 Checks by Dimension

| Check dimension | How to measure | Defects detected |
|---|---|---|
| Delivery | Buffer age, queue lag, last successful write | One output falling behind |
| Completeness | Counts per table/measurement and time window | Missing points or entire partitions |
| Distribution | Counts per site/device/firmware/tag | Data loss isolated to a specific subset |
| Time coverage | Min/max timestamps, counts per bucket | Wrong precision, gaps, late data |
| Values | Min/max/mean/sum and partition checksums | Fields cast or altered |
| Schema | Tables/measurements, tag keys, field keys/types | Tags turned into fields or columns rejected |
| Query parity | Row counts, group keys, aggregates, null behavior | Queries translated with wrong semantics |
| Performance | Write p95/p99, query p95/p99, errors | Target under-provisioned |

Never compare only total counts. If one device drops 100 points while another device duplicates 100 points, totals still match. Always break down by time window and meaningful business dimensions.

### 8.2 Defining Drift Metrics

For each partition (e.g., measurement/table + site + 5-minute window), record:

- `source_count`, `target_count`.
- `source_min_time`, `target_min_time`.
- `source_max_time`, `target_max_time`.
- Field aggregates: count, min, max, sum, mean.
- Observed tag values and field columns.
- Write rejections, retries, and backlogs.
- Inspection timestamp and watermark status.

Absolute count discrepancy:

\[
\Delta count = |target\_count - source\_count|
\]

Drift ratio:

\[
drift\_ratio =
\frac{|target\_count - source\_count|}
{\max(source\_count, 1)}
\]

Set separate thresholds for settled data vs. data still within the late-arrival window. Settled data typically requires zero count mismatch; open windows allow bounded lag with an explicit wait duration.

### 8.3 Comparing Numeric Values

For floating-point aggregates, apply absolute and relative tolerances instead of string equality:

\[
|target - source| \leq absolute\_tol +
relative\_tol \times |source|
\]

Tolerances must derive from source precision, data types, and business requirements. Never loosen tolerances just to make tests pass.

## 9. Query Parity When Moving from InfluxQL/Flux to SQL

Part of drift stems not from missing data but from changed query semantics. The same dashboard might use a different range, fill policy, timezone, or aggregate after changing languages. Before comparing performance, prove both queries ask the same question.

### 9.1 Example Comparing Aggregates by Site

Suppose we compare sample counts and mean temperatures on `env_sensor` over one UTC hour. Use identical fixed start/stop bounds, start-inclusive and stop-exclusive.

**InfluxDB 2.x Source — Flux:**

```flux
from(bucket: "telemetry")
  |> range(
      start: 2026-12-01T00:00:00Z,
      stop: 2026-12-01T01:00:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> group(columns: ["site"])
  |> mean()
```

Run an additional `count()` query on the same pipeline if verifying sample counts. When moving to InfluxDB 3, Flux is not supported; convert the pipeline to SQL or InfluxQL and re-verify results.

**InfluxDB 1.x Source — InfluxQL:**

```sql
SELECT
  COUNT("temperature_c") AS "sample_count",
  MEAN("temperature_c") AS "mean_temperature_c"
FROM "env_sensor"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z'
GROUP BY "site"
```

**InfluxDB 3 Target — SQL:**

```sql
SELECT
  site,
  COUNT(temperature_c) AS sample_count,
  AVG(temperature_c) AS mean_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
GROUP BY site
ORDER BY site
```

These queries express identical per-site aggregations. For Flux sources, `mean()` and `count()` must run separately or be combined in a pipeline sharing the same grouping. When comparing outputs, canonicalize group key order before diffing; do not assume databases return rows in identical order without `ORDER BY`.

### 9.2 Comparing Time-Window Aggregates

Flux `aggregateWindow`, InfluxQL `GROUP BY time()`, and SQL `date_bin()` have different parameters and fill rules. When comparing buckets:

- Use the same interval length and origin/offset.
- Use the same start/stop, timezone, and boundaries.
- Explicitly configure `createEmpty` in Flux, `fill()` in InfluxQL, and gap-fill behavior in SQL.
- Compare bucket start timestamps, not only bucket counts.
- Never compare a query using `fill(0)` against one omitting empty buckets.

v3 SQL example grouping by 5-minute windows:

```sql
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  COUNT(temperature_c) AS sample_count,
  AVG(temperature_c) AS mean_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
GROUP BY 1, site
ORDER BY window_start, site
```

If the source uses `GROUP BY time(5m)` or `aggregateWindow(every: 5m)`, verify bucket boundaries using a small dataset containing points just before, exactly on, and just after boundaries. A one-bucket shift can make dashboards look like data is missing even when total hourly counts match.

### 9.3 Query Differences to Verify

- **Flux:** unsupported in InfluxDB 3; must rewrite in SQL or InfluxQL. Do not mistake write API compatibility for Flux compatibility.
- **InfluxQL:** has a v1-compatible `/query` API, though certain InfluxQL features on the v3 engine are still being re-implemented; verify feature support on the target version.
- **SQL:** primary query language of InfluxDB 3; supports joins, unions, window functions, and DataFusion SQL features, though it does not automatically mirror every Flux pipeline.
- **Fill/null:** distinguish missing buckets from rows with null fields; verify `fill`, `createEmpty`, `date_bin_gapfill`, `locf`, or `interpolate`.
- **Time semantics:** lock UTC, range boundaries, offsets, and late-data handling.
- **Types/casts:** verify integer/float/string/boolean types, nulls, and post-migration casts.
- **Ordering:** require row order only when queries include `ORDER BY`; otherwise canonicalize before comparing.

Store query IDs, query texts, parameters, languages, expected row counts, and tolerances in a migration test suite. After every query edit, re-run the correctness suite before reporting latency benchmarks.

## 10. Shadow Reads and Canary Reads

### 10.1 Shadow Reads: Querying Target Without Serving Users

In shadow reads, the application or query gateway dispatches one query to the source to serve users and an equivalent query to the target for comparison. Target results are logged for analysis and not returned to users initially.

To make shadow reads meaningful:

- Use identical time ranges, filters, grouping, timezones, and query variables.
- Query the same data snapshot or record source/target lag at execution time.
- Compare row counts, group keys, bucket timestamps, aggregates, and null/fill behavior.
- Record latency, error rates, timeouts, and bytes returned on both sides.
- Do not double production query load beyond provisioned capacity.
- Mask or hash sensitive data in query logs; never log tokens.

If the target has incomplete historical backfill or still lags, shadow queries will return fewer points. Distinguish mismatches due to catch-up lag from mismatches caused by wrong query translation. Only compare time windows past the late-arrival window with confirmed watermarks.

### 10.2 Canary Reads: Shifting a Small Group to Target

Once shadow reads pass criteria, switch a small group of users, dashboards, or applications to the target. Choose a group that is independently observable and easy to revert rapidly. You can start with an internal dashboard, a single tenant, or a low-criticality service group.

Monitor:

- Query successes/errors and timeouts.
- p50/p95/p99 latency.
- Row counts, aggregates, and business outcomes.
- Retry rates and connection errors.
- Target impact as concurrency climbs.
- Canary user feedback and application logs.

Increase canary traffic percentage only while metrics remain within defined thresholds. Never ramp traffic based solely on a few sample queries succeeding.

### 10.3 Avoiding Skewed Measurements

Shadow/canary traffic increases query load on the target. If the target slows down because shadow traffic exceeds capacity, you cannot extrapolate production performance directly; conversely, running a single sequential query does not prove production readiness under load. Record shadow query counts, concurrency, and traffic percentages in every phase.

## 11. Defining Cutover Gates and Switching Traffic

Cutover is an evidence-driven decision, not a calendar deadline. Before switching traffic, agree on gates and approvers.

### 11.1 Mandatory Gates

| Gate | Condition to satisfy | Evidence |
|---|---|---|
| Data coverage | Backfill complete to checkpoint; live stream has no gaps | Manifest, watermark, partition report |
| Delivery | Neither output/consumer has backlog exceeding threshold | Buffer age, queue lag, retries |
| Write correctness | Zero unresolved rejected lines; stable schemas/types | API responses, error logs, accepted/rejected counts |
| Drift | Counts/time coverage/aggregates within tolerance | Drift dashboard and query outputs |
| Query parity | Critical queries converted and semantics matched | Query suite, shadow read report |
| Performance | Target meets SLOs under expected concurrency | p95/p99, throughput, resources |
| Operations | Backups, alerting, runbooks, and on-call ready | Restore drill, alert test, owners |
| Rollback | Source retains sufficient data or replay plan to revert | Tested rollback procedure |

Specific thresholds are set per system. For example, settled data may demand zero count mismatch; active late-data windows may allow lag under one ingest cycle. Do not apply a single threshold blindly across all measurements or event types.

### 11.2 Recommended Cutover Sequence

1. **Freeze migration config:** freeze schema contract, query suite, endpoints, and token policies.
2. **Drain backlog:** wait for Telegraf output buffers, broker lag, and outbox pending counts to drop to 0 or approved thresholds.
3. **Lock final watermark:** record checkpoint and verify target has processed up to that mark.
4. **Run final drift:** compare counts, timestamp coverage, aggregates, and query suite on settled partitions.
5. **Switch reads:** shift canary read gateway/applications to target, then ramp incrementally.
6. **Switch primary writes:** once target is stable, point primary write endpoints to target. If rapid rollback is still required, retain dual-write to source during the defined rollback window.
7. **Observe:** watch write/query SLOs, drift, errors, and backlogs throughout the observation period.
8. **Stop legacy writes:** turn off source output only after the rollback window ends and any target-only replay plan for reverting is ready.
9. **Archive:** save manifests, metrics, drift reports, query versions, and cutover timestamps.

Do not turn off source writes immediately when switching reads. If the target accepts new data that the source no longer receives, rolling reads back to source will miss data after the dual-write cutoff. Reverting after that point requires reverse replication or replaying target-only events to source; without that, rollback restores old traffic without preserving recent data.

## 12. Rollback: Controlled Reversion

### 12.1 Rollback Triggers

Define triggers prior to cutover. Examples:

- Target write error/rejection rate exceeds threshold or partial batches remain unreconciled.
- Buffer age/consumer lag exceeds RPO or continues rising.
- Count or aggregate drift exceeds tolerance after the late-arrival window.
- Critical queries drop groups/buckets or produce wrong business results.
- Query p95/p99, timeouts, or error rates breach SLO.
- Target suffers schema rejections, catalog/storage issues, or capacity exhaustion.
- Telegraf disk buffers near exhaustion or agent dropping metrics.
- Alerting, backups, or runbooks fail to operate as tested.

Do not roll back over a brief spike inside warning thresholds; use predefined evaluation windows and severity criteria. However, data loss, wrong timestamps, or widespread schema rejections require immediate rollout halt.

### 12.2 Rollback While Dual-Write Remains Active

If source still receives all live writes:

1. Halt canary ramp-up and route read traffic back to source.
2. Keep source as primary; do not delete target or buffers.
3. Identify target defects and preserve error/batch IDs.
4. Retry or replay target once issues are fixed.
5. Reconcile source and target up to the new watermark.
6. Record rollback timestamp and data needing re-backfill.

This is the simplest rollback state because the source already holds all recent data.

### 12.3 Rollback After Target-Only Writes

If source stopped receiving live writes, you cannot simply revert URLs to source and declare rollback complete. Source may lack every event since dual-write stopped.

You need one of these paths:

- Replay event logs/outbox from the last checkpoint source acknowledged.
- Reverse-write from target to source via a controlled job checking duplicate/type semantics.
- Restore source from snapshot then replay new events.
- If replay is impossible, document the exact data-loss window and obtain sign-off via incident/business continuity procedures.

Do not assume exporting from InfluxDB 3 and importing back to TSM always preserves schemas and semantics. Check data types, tags/fields, retention, timestamp precision, duplicate point behavior, and query dependencies before relying on reverse migration.

### 12.4 Protecting Data During Rollback

Keep source clearly read-only or write-enabled by policy; avoid letting both systems act as primary simultaneously receiving unordered updates. In InfluxDB 3, duplicate overwrites on the same point identity do not guarantee last-write-wins. If business logic needs latest state, use append-only events or a versioned/sequenced state source instead of overwriting old timestamps.

## 13. Dashboards and Alerting for the Dual-Write Phase

A migration dashboard should display source and target side by side, filterable by measurement/table, destination, environment, and time window.

| Metric group | What to monitor | Alert when |
|---|---|---|
| Write delivery | Requests, accepted/rejected batches, retry counts per destination | Errors/rejections climb or zero successes over expected interval |
| Telegraf | Buffer size/age, dropped metrics, disk buffer usage, output health | Buffer age climbs steadily, buffers full, or disk nearly full |
| Broker/outbox | Consumer lag, pending events, oldest event age, dead-letter count | Lag exceeds RPO or dead-letters increase |
| Backfill | Partitions completed, read/write counts, retries, throughput | Partitions stall, checksums mismatch, or live writes degrade |
| Drift | Count delta, drift ratio, min/max time, aggregate delta | Exceeds tolerance past late-arrival window |
| Query | Shadow query success, p95/p99 latency, row count mismatches | Critical queries fail or exceed latency SLO |
| Capacity | CPU, memory, disk/WAL, object storage, connections | Saturation or un-draining backlogs |
| Cutover | Active read/write destination, canary percentage, watermark | Endpoint config mismatch or unplanned traffic spikes |

Every alert must include destination, query/measurement, time window, watermark, batch ID, or relevant event offset. An alert merely saying "InfluxDB write failed" does not tell on-call engineers whether to retry source or target.

### 13.1 Auditable Drift Reports

Each reconciliation run should store:

- Migration run ID and source/target versions.
- Start/stop UTC and watermark/checkpoint.
- Query ID, language, and query text/version.
- Partition key and compared dimensions.
- Source count, target count, absolute delta, and ratio.
- Source/target aggregates, tolerances, and pass/fail.
- Accepted/rejected writes, retries, and backlogs.
- Operator, execution timestamp, and outcome.

Do not save only dashboard screenshots. Save tabular/JSON/CSV outputs that can be re-compared later and linked to raw logs.

## 14. Example Plan: Migrating from InfluxDB 2.x to InfluxDB 3

Suppose Telegraf writes device metrics to bucket `telemetry` in InfluxDB 2.x. Target is database `telemetry` on InfluxDB 3. Applications have Flux dashboards, and source experiences up to 10 minutes of late data.

### Phase A — Preparation

1. Establish schema contract for `env_sensor`, `site`, `device_id`, `firmware`, fields, and timestamp precision.
2. Provision target database, dedicated token, and v3 API endpoint.
3. Convert critical Flux queries to SQL or InfluxQL; run unit/correctness tests.
4. Create Telegraf config with two outputs; enable disk buffering and monitor buffer directory.
5. Build dashboard showing output health, buffer age, write errors, and drift.
6. Select watermark/checkpoint. Without event offsets, use bounded snapshots/exports with an overlap window exceeding the late-arrival window.

### Phase B — Backfill and Dual-Write

1. Enable target output and verify both source and target receive identical metrics.
2. Record migration start time, output aliases, and config version.
3. Export historical data up to watermark; import by partition with rate limiting.
4. Continue dual-writing live metrics; avoid pausing ingest unnecessarily.
5. Reconcile backfilled partitions and overlap regions; inspect rejected lines and buffer age.
6. Run drift checks by site/device and settled time windows.

### Phase C — Shadow/Canary

1. Shadow dashboard queries against target.
2. Compare row counts, bucket timestamps, mean/count, and null/fill behavior.
3. Switch one internal dashboard to target; monitor p95/p99 and feedback.
4. Gradually expand canary groups as gates pass.
5. Run burst/soak tests and simulate a target outage to verify Telegraf buffering/retries.

### Phase D — Cutover and Closure

1. Wait for buffers/consumer lag to drop to 0 or approved threshold.
2. Lock final watermark and run full drift report.
3. Switch primary read traffic to target.
4. Switch primary writes to target while retaining dual-write to source during the rollback window.
5. After the rollback window closes, confirm target stability and stop the source output.
6. Keep source read-only per retention plan; archive backups, manifests, query suites, and drift reports.
7. Revoke legacy tokens after confirming no clients still hit the source endpoint.

### 14.1 Sample Migration Manifest

```yaml
migration:
  id: influx-v2-to-v3-telemetry-2026-12
  source:
    product: influxdb-oss
    version: "2.x"
    bucket: telemetry
  target:
    product: influxdb-3
    version: "3.x"
    database: telemetry

write:
  mode: dual
  source_output: source-v2
  target_output: target-v3
  timestamp_precision: ns
  target_api: /api/v3/write_lp
  accept_partial: false
  durability: synchronous

checkpoint:
  type: event_offset
  value: "partition-0:offset-918273"
  late_arrival_window: 10m

validation:
  group_by: [table, site, device_id, time_window]
  count_mismatch_tolerance: 0
  aggregate_tolerance:
    absolute: 0.0001
    relative: 0.00001
  shadow_queries: 18
  canary_percent: 5

cutover:
  read_switch_approved: false
  write_switch_approved: false
  rollback_window: 24h
```

The manifest is only a structural example. `accept_partial`, precision, durability, tolerances, and checkpoints must match actual APIs, workloads, and SLOs. Never place tokens/passwords in manifests; store secret references in your secrets management system.

## 15. Common Mistakes in Dual-Write and Cutover

1. **Treating dual-write as an atomic transaction.** Independent outputs can succeed/fail independently; track per-target status.
2. **Checking only total point counts.** Losses on one device can be masked by duplicates on another; partition by dimensions and time windows.
3. **Using timestamps as event IDs.** Multiple events can share timestamps; use event identities or checkpoints from the producer.
4. **Blindly retrying when v3 partial write returns HTTP 400.** Part of the batch may already be written; parse error bodies and retry only rejected lines.
5. **Relying on overwrites to update latest values in v3.** Duplicate point identities do not guarantee last-write-wins; use append-only or versioned events.
6. **Letting v3 schemas form randomly from the first write.** Tag columns are immutable; lock tag keys and column names before dual-write.
7. **Turning a tag into a field mid-flight.** Colliding tag/field names in one table cause column conflicts; create a new schema intentionally.
8. **Ignoring timestamp precision.** Milliseconds interpreted as nanoseconds or vice versa create wrong time ranges.
9. **Comparing Flux directly against a v3 target.** Flux is unsupported on InfluxDB 3; rewrite to SQL/InfluxQL and verify semantics.
10. **Comparing queries over windows still receiving late data.** Wait for watermarks/late-arrival windows or classify mismatches as transient.
11. **Forgetting buffered backlogs when turning off legacy outputs.** Unsent metrics in buffers can be lost when stopping agents or deleting configs.
12. **Switching reads and stopping source writes simultaneously.** Leaves no fresh source to roll back to if target fails; keep dual-write during the rollback window or prepare replay.
13. **Lacking a reverse/replay plan.** After target-only writes, reverting URLs to source will not recover events the source missed.
14. **Letting backfill compete with live writes.** Target overloads, buffers grow, and drift widens; rate-limit backfill.
15. **Failing to pin query/config/versions.** Drift results become irreproducible if schemas, Telegraf, or queries change between checks.

## 16. Pre-Cutover Checklist

- [ ] Identified system of record and cutover owner.
- [ ] Identified source/target products, editions, versions, and API endpoints.
- [ ] Locked schema contract: database/bucket, measurement/table, tags, fields, and types.
- [ ] Locked timestamp source, timezone, precision, and late-arrival window.
- [ ] Verified tag immutability and absence of tag/field name collisions on InfluxDB 3.
- [ ] Selected fan-out path: application outbox, broker, or Telegraf.
- [ ] Verified each destination has independent buffers, retries, and error accounting.
- [ ] Configured and monitored Telegraf disk buffers if needed.
- [ ] Verified no unintended differences in metric filters.
- [ ] Established replayable event IDs or checkpoints.
- [ ] Defined gap-free backfill snapshots and watermarks.
- [ ] Defined overlap/late-data handling.
- [ ] Rate-limited backfill so live writes are unaffected.
- [ ] Agreed on partial-write vs. all-or-nothing handling per API.
- [ ] Agreed on retry/idempotency without relying on v3 last-write-wins.
- [ ] Built equivalent query suite across Flux/InfluxQL/SQL.
- [ ] Fixed query time ranges, timezones, fills, and bucket boundaries.
- [ ] Implemented drift checks by table, time window, and tag dimensions.
- [ ] Approved tolerances for floating-point aggregates.
- [ ] Built dashboards tracking buffers, lag, rejections, drift, and latency.
- [ ] Shadow reads achieved query parity over settled data windows.
- [ ] Canary reads met SLOs with acceptable feedback.
- [ ] Documented cutover gates and rollback thresholds.
- [ ] Tested rollback both during dual-write and after target-only writes.
- [ ] Retained source for rollback window or prepared reverse/replay plan.
- [ ] Backups, restores, secrets, alerting, and on-call runbooks ready.
- [ ] Obtained approvals for read switch and write switch.
- [ ] Archived migration manifest, watermarks, drift reports, and raw evidence.
- [ ] Disabled legacy output only once backlogs hit 0/threshold and the rollback window closed.

## 17. Conclusion

Dual-write is a verification phase, not automatic proof that two InfluxDB instances are equivalent. Choose observable, replayable fan-out paths; monitor per-destination buffers/consumers; lock schemas, timestamps, and write APIs; backfill history by checkpoint; measure drift across partitions and dimensions; convert Flux/InfluxQL queries to SQL/InfluxQL with verified semantics; and only then run shadow reads, canaries, and cutover.

Cross-generation differences must be engineered directly into the process. InfluxDB 3 provides v1/v2 compatibility write endpoints without supporting Flux; the native v3 write API has different partial-write behavior than v1/v2 compatibility endpoints. Tag columns in v3 tables are immutable, and duplicate overwrites on the same field do not guarantee last-write-wins. Ignoring these differences lets retries or schema drift corrupt data while total counts still look plausible.

Cut over only when the target has caught up to the checkpoint, drift is within tolerances, critical queries achieve parity, performance meets SLOs, and rollback has a clear data path. Keep the source receiving writes during the rollback window if rapid reversion is needed; after switching to target-only writes, maintain reverse replication or a replay plan. Archive manifests and raw evidence so cutover decisions remain auditable.

### Official References

- [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — The data pipeline, buffering and delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [InfluxDB 3 Core — Migrate from InfluxDB v1 or v2](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/).
- [InfluxDB 3 Enterprise — Migrate from InfluxDB v1 or v2](https://docs.influxdata.com/influxdb3/enterprise/get-started/migrate-from-influxdb-v1-v2/).
- [InfluxDB 3 Core — Compatibility APIs and client libraries](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Query data with SQL and InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/).
- [InfluxDB 3 Core — SQL date_bin time windows](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 — Which product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [Flux — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/).
