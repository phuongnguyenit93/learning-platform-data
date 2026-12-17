# Evaluating a Project by Data Correctness, Recoverability, and Performance Targets

> **Chapter:** End-to-End Practice  
> **Course Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Running Scenario:** Build a telemetry platform for a multi-zone cold storage facility. Sensors report temperature, humidity, and door state; Telegraf collects over MQTT and writes to InfluxDB; operations queries dashboards, detects invalid/missing data, verifies backups, and rehearses recovery. This guide focuses on accepting a project via measurable evidence across data correctness, recovery, and performance rather than merely confirming services started.

## 1. Project Acceptance Objectives

An InfluxDB project is production-ready only when three questions have measurable answers:

1. **Is the data accurate and complete?** Do points reflect exact devices, units, data types, and timestamps, with checks for missing, duplicate, late, or out-of-range values?
2. **Is it recoverable?** Upon node loss, volume corruption, object-storage failures, or operator mistakes, can the team restore data and service within committed RPO/RTO targets?
3. **Does it meet performance targets?** Does the system sustain peak ingest, serve concurrent queries, and retain resource headroom within SLOs?

All three pillars must be tested individually and tied together end to end. For example, an HTTP 204 from a write API proves only that the request was accepted per endpoint semantics; it does not prove zero missing points, accurate timestamps, verified backups, or dashboard query latency compliance.

Acceptance deliverables should include:

- Architecture description, version/edition, and deployment configuration.
- Data contract alongside a reproducible standard dataset.
- Reconciliation results comparing source data against InfluxDB.
- Query and dashboard results under representative workloads.
- Backup records, test restore reports, and measured RPO/RTO timings.
- Write load, concurrent query, resource utilization, and saturation test reports.
- Remaining open risks, owners, and pre-go-live action items.

## 2. Cold Storage Project Scenario

Suppose an enterprise runs 20 cold warehouses, each housing 50 sensors. Each sensor emits one reading every 10 seconds with temperature, humidity, and door state. Additionally, the system ingests events such as door open/close, disconnects, and low battery.

| Component | Design Assumption |
| --- | --- |
| Warehouses | 20 |
| Sensors per warehouse | 50 |
| Total sensors | 1,000 |
| Telemetry interval | 10 seconds |
| Fields per telemetry point | `temperature_c`, `humidity_pct`, `door_open` |
| Event data | Door open/close, offline/online, low battery |
| Detailed retention | 30 days, adjusted per enterprise policy |
| Dashboard consumers | Warehouse ops, central monitoring, engineering |
| Data path | Sensor → MQTT broker → Telegraf → InfluxDB → query/dashboard/alert |

Average telemetry ingest load:

~~~text
points_per_interval = 20 warehouses × 50 sensors = 1,000 points
interval_seconds = 10
average_ingest = 1,000 / 10 = 100 points/second
~~~

Each point holds three fields, yielding roughly 300 field values per second, while point throughput remains 100 points/s. Never confuse point rate with field-value rate or HTTP request rate.

For capacity planning, factor peak scenarios such as mass reconnects after outages, delayed replay bursts, and sensor expansion. For instance, a 5x burst multiplier produces 500 points/s. These are exercise assumptions; real projects must derive figures from source telemetry and operational history.

## 3. Architecture and Component Responsibilities

~~~text
Sensors / PLCs
    |
    | MQTT telemetry + events
    v
MQTT broker
    |
    | QoS / retained sessions / reconnects
    v
Telegraf agents
    |
    | parse, tag, batch, retry
    v
InfluxDB write API
    |
    +--> Time-series storage / WAL / compaction
    |
    +--> Query API
             |
             +--> Dashboards
             +--> Alert evaluation
             +--> Data quality reconciliation
    |
    +--> Backup target / restore environment
~~~

| Component | Responsibility | Acceptance Evidence Required |
| --- | --- | --- |
| Sensor/PLC | Measure and stamp source event time | Device ID, sequence, timestamp, units, and firmware |
| MQTT broker | Receive, persist, and forward messages | QoS, sessions, retained policy, queue depth, and message loss |
| Telegraf | Parse, normalize tags/fields, batch, and ship | Config version, input/output errors, buffers, retries |
| InfluxDB | Persist and query time series | Version, API, auth, storage engine, write/query metrics |
| Dashboard/alert | Turn data into operational signals | Valid queries, alert thresholds, detection latency |
| Backup target | Store independent copies | Backup ID, timestamps, checksum/inventory, access controls |
| Recovery environment | Prove recoverability | Restore logs, data reconciliation, recovery duration |

Designs must specify TLS termination points, credential storage, network boundaries, and retry ownership. A multi-component pipeline lacking clear owners for queues, backups, and alerts is difficult to accept reliably.

## 4. Defining SLO, RPO, and RTO Before Deployment

Never pick thresholds after seeing benchmark numbers. Project owners and operations must agree on targets up front.

Illustrative starter criteria for this exercise:

| Objective | Illustrative Target | How to Measure |
| --- | --- | --- |
| Ingest availability | ≥ 99.9% per monthly window | Ratio of successful write requests and outage minutes |
| Write latency | p95 ≤ 500 ms at target load | Client-measured batch send to response arrival |
| Dashboard queries | p95 ≤ 2s, p99 ≤ 5s | Fixed query suite at defined concurrent user count |
| Data completeness | ≥ 99.99% per acceptance window | Reconcile expected source sequences against queried points |
| Timestamp correctness | Skew ≤ 2s on NTP-synced sources | Compare event time against reference clock |
| RPO | ≤ 5 minutes | Latest point recoverable after an incident |
| RTO | ≤ 30 minutes | Elapsed time from incident start until service and data pass validation |
| Recovery validation | 100% of critical test cases pass | Queries, counts, ranges, aggregates, and checksums |

These figures are examples for building acceptance tests, not default InfluxDB SLAs. RPO/RTO must match backup cadence, durability mode, topology, storage providers, and operational execution capability.

**Distinction:** RPO bounds acceptable data loss in time; RTO bounds time until service resumes acceptable operation. Hourly backups never guarantee a 1-hour RPO if backups are inconsistent or untested.

## 5. Data Contract and Time-Series Model

### 5.1. Standardizing Measurement, Tags, Fields, and Timestamp

Sample telemetry:

~~~text
coldroom,site=HCM-01,warehouse=WH-01,device=sensor-007 temperature_c=4.2,humidity_pct=65.0,door_open=false 1735689600000000000
~~~

- Measurement: `coldroom`.
- Tags: `site`, `warehouse`, `device`; identifiers/attributes used for filtering and grouping.
- Fields: `temperature_c`, `humidity_pct`, `door_open`; measured values.
- Timestamp: Unix epoch nanoseconds in the example.

Data contracts must document name, type, unit, valid domain, nullability, and source for every field. For example, `temperature_c` is float in °C, `humidity_pct` is float in %, and `door_open` is boolean.

Never store continuously changing serials or message UUIDs as tags unless filtering by them is required; rising tag cardinality inflates index and storage costs. When unique event auditing is mandatory, design event identity deliberately and budget for its cardinality.

### 5.2. Timestamp Rules

- Use sensor-generated event time rather than defaulting to Telegraf receive time.
- Synchronize sensor/gateway clocks via NTP or an equivalent mechanism.
- Normalize timezones at ingest; Unix epochs carry no timezone offset.
- Specify explicit precision on HTTP API writes.
- Flag far-future/stale timestamps, zero timestamps, and ms/ns unit mismatches.
- Establish policies for late-arriving and replayed data.

InfluxDB point identity rests on measurement/table, tag set, and timestamp. In InfluxDB 1.x/2.x, writing the same identity merges field sets; colliding field keys overwrite with the newer value. In InfluxDB 3, field sets also merge, yet colliding field keys have no guaranteed overwrite ordering; never reuse the same timestamp/tag set to update latest state. Resending the same identity does not produce two independent events. To preserve every state change, use an append-only pattern with unique timestamps or a unique identifier tag and accept the cardinality cost; merely adding an `event_id` field does not differentiate point identity.

### 5.3. Data Type Rules

Fields must never change types across devices or firmware versions. For example, `temperature_c` alternating between float and string `"4.2"` triggers parse or schema/type conflicts depending on engine/version.

Contracts must specify:

| Field | Type | Unit | Validation Example |
| --- | --- | --- | --- |
| `temperature_c` | Float | °C | Within agreed physical range |
| `humidity_pct` | Float | % | 0–100 |
| `door_open` | Boolean | None | `true`/`false` |
| `battery_pct` | Agreed float or integer | % | 0–100 |
| `sequence_no` | Integer | None | Monotonically increasing per device |

Never coerce bad data to `0` just to "have a point." Missing readings, parse errors, and out-of-range values must be logged or quarantined separately for triage.

## 6. Collecting via Telegraf over MQTT

### 6.1. Payload and Topics

Topics can follow:

~~~text
sensors/HCM-01/WH-01/sensor-007/telemetry
sensors/HCM-01/WH-01/sensor-007/events
~~~

Line protocol telemetry payload:

~~~text
coldroom,site=HCM-01,warehouse=WH-01,device=sensor-007 temperature_c=4.2,humidity_pct=65.0,door_open=false 1735689600000000000
~~~

Telegraf `inputs.mqtt_consumer` parses line protocol payloads using `data_format = "influx"`. You may preserve the topic as a tag to trace message provenance; avoid keeping topics containing random values or tokens.

### 6.2. Configuring Telegraf for InfluxDB 3

Telegraf 1.38+ includes `outputs.influxdb_v3` to write directly to InfluxDB 3 Core/Enterprise. Minimal example:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt-broker:1883"]
  topics = ["sensors/#"]
  client_id = "telegraf-coldchain-01"
  data_format = "influx"
  qos = 1

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "${INFLUX_TOKEN}"
  database = "coldchain"
  sync = true
~~~

Adjust this configuration for broker TLS, QoS, agent counts, and retry policies. Never commit real tokens to version control. Use environment variables or a secret store; in production enforce TLS and scope tokens to the exact target database.

`sync = true` waits for WAL persistence before output acknowledgement per plugin/server semantics. Setting `sync = false` lowers latency while weakening response durability guarantees; do not enable it in durability acceptance tests without explicit risk sign-off.

### 6.3. Telegraf for InfluxDB 1.x and 2.x

Match the output plugin to your server generation:

| Server | Telegraf Output | Routing Configuration |
| --- | --- | --- |
| InfluxDB 1.x | `outputs.influxdb` | URL, database, retention policy, and v1 auth |
| InfluxDB 2.x | `outputs.influxdb_v2` | URL, token, organization, and bucket |
| InfluxDB 3.x | `outputs.influxdb_v3` | URL, token, and database; requires Telegraf 1.38+ |

For InfluxDB 3, older Telegraf releases can use v1/v2 outputs via compatibility APIs. When pointing `outputs.influxdb_v2` at InfluxDB 3 Core, leave `organization` empty and set `bucket` to the database name. For new projects, prefer the native v3 output when Telegraf supports it.

### 6.4. Validating Configuration Before Running

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

`--test` shows parsed metrics; service inputs like MQTT require a live broker and may not emit metrics under `--test`. Use `--once` or run the agent in staging according to plugin behavior. Then inspect output logs, buffers, retries, and received message counts.

## 7. Preparing InfluxDB and Distinguishing Version APIs

| Version | Default Port | Common Write API | Query Language |
| --- | ---: | --- | --- |
| InfluxDB 1.x | 8086 | `POST /write?db=...` | InfluxQL |
| InfluxDB 2.x | 8086 | `POST /api/v2/write?org=...&bucket=...` | Flux; InfluxQL via compatibility API |
| InfluxDB 3 Core/Enterprise | 8181 | `POST /api/v3/write_lp?db=...` | SQL and InfluxQL |

Never mix URLs, ports, or tokens across generations without verifying compatibility mode. Check `/ping` for version, then test the exact API and token permissions.

### 7.1. Smoke-Testing Writes

InfluxDB 3:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=coldchain&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'coldroom,site=HCM-01,warehouse=WH-01,device=sensor-007 temperature_c=4.2,humidity_pct=65.0,door_open=false 1735689600000000000'
~~~

InfluxDB 3 `/api/v3/write_lp` supports `accept_partial`. By default it writes valid lines even when some fail; responses may return HTTP 400 detailing partial-write errors. For golden-dataset acceptance, pass `accept_partial=false` so the entire batch rejects on any invalid line, exposing bugs immediately. This is for validation runs; production workloads must choose partial-write policies per ingest requirements.

InfluxDB 2.x:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=$INFLUX_ORG&bucket=$INFLUX_BUCKET&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @telemetry.lp
~~~

InfluxDB 1.x:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=coldchain&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @telemetry.lp
~~~

HTTP `204 No Content` indicates the API accepted the batch; follow up with queries and reconciliation to prove data accuracy.

### 7.2. Timestamp Precision

InfluxDB 1.x/2.x require precision matching sent timestamps. InfluxDB 3's native write API supports `precision=auto` plus explicit units `second`, `millisecond`, `microsecond`, and `nanosecond`. During acceptance tests, specify precision explicitly instead of relying on auto-detection. Sending millisecond timestamps as nanoseconds lands data in an unexpected year/era.

## 8. Building the Golden Dataset and Reconciliation Rules

### 8.1. Golden Dataset

Create a small dataset with precomputed expected outcomes:

| Device | UTC Time | Temperature | Humidity | Door |
| --- | --- | ---: | ---: | --- |
| `sensor-007` | 2025-01-01 00:00:00 | 4.2 | 65.0 | `false` |
| `sensor-007` | 2025-01-01 00:00:10 | 4.3 | 64.8 | `false` |
| `sensor-007` | 2025-01-01 00:00:20 | 8.5 | 66.1 | `true` |
| `sensor-008` | 2025-01-01 00:00:00 | 3.9 | 61.0 | `false` |

Store the golden dataset with a manifest stating line count, device count, time range, expected per-measurement counts, and expected aggregates. Maintain an immutable copy to replay after config or version changes.

### 8.2. Reconciling Completeness

Reconcile per time window and per device:

~~~text
expected_points = active_devices × expected_samples_per_device
observed_unique_points = count_distinct(device, timestamp, measurement)
missing_points = max(0, expected_points - observed_unique_points)
completeness = observed_unique_points / expected_points × 100%
~~~

`observed_unique_points` must count distinct point identities rather than raw ingested line counts during replays. Track `duplicate_count` separately; if observed counts exceed expected, never report completeness above 100%. Never treat database-wide totals as sole proof. One sensor can go completely silent while extra traffic from another masks the gap in totals. Reconcile by device, interval, and source sequence to pinpoint losses.

### 8.3. Checking Duplicates and Replays

For every device, inspect sequence numbers and timestamps:

- Repeated sequences point to broker redelivery or Telegraf retries.
- Sequence gaps indicate dropped messages or intermittent sources.
- Repeated timestamps can be legitimate during exact sample replays, yet should not spawn duplicate logical points when identities match.
- Identical timestamps carrying differing values require investigating clock resets, corrections, or overwrites. On InfluxDB 3, never depend on overwrites to preserve the newest value since duplicate resolution is non-deterministic.

Define replay policy explicitly: keep first, keep latest, or record audited corrections. InfluxDB does not automatically provide an immutable event ledger merely because data arrives as line protocol.

### 8.4. Checking Ranges and Invariants

Verify:

- Temperatures outside declared sensor/equipment ranges.
- Humidity outside 0–100%.
- Boolean fields stored as strings `"true"`/`"false"` instead of booleans.
- Timestamps too far in the future or older than accepted windows.
- Decommissioned devices still transmitting.
- Devices changing site/warehouse without matching tag updates.
- Firmware/schema upgrades mutating field types.

Out-of-range values need not always be discarded; retain raw evidence or quarantine them per design for root-cause triage. Never turn errors into valid-looking numbers via silent casting.

## 9. Verification Queries by Generation

### 9.1. InfluxDB 1.x — InfluxQL

~~~sql
SELECT COUNT(temperature_c), MIN(temperature_c), MAX(temperature_c)
FROM coldroom
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
  AND site = 'HCM-01'
GROUP BY device
~~~

Compare sample counts and ranges per device. Verify retention policies and shard time ranges whenever query windows approach retention limits.

### 9.2. InfluxDB 2.x — Flux

~~~flux
from(bucket: "coldchain")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-02T00:00:00Z)
  |> filter(fn: (r) => r._measurement == "coldroom")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "HCM-01")
  |> group(columns: ["device"])
  |> count()
~~~

Flux group keys control how counts and aggregates compute. Keep identical group columns across test runs.

### 9.3. InfluxDB 3 — SQL

~~~sql
SELECT
  device,
  COUNT(temperature_c) AS sample_count,
  MIN(temperature_c) AS min_temp,
  MAX(temperature_c) AS max_temp,
  AVG(temperature_c) AS avg_temp
FROM coldroom
WHERE time >= TIMESTAMP '2025-01-01 00:00:00'
  AND time < TIMESTAMP '2025-01-02 00:00:00'
  AND site = 'HCM-01'
GROUP BY device
ORDER BY device;
~~~

Confirm timestamp types and SQL dialect details for your version. Apply identical time boundaries, filters, fields, and grouping semantics across generations for fair comparisons.

### 9.4. Independent Reconciliation

Never rely solely on an InfluxDB self-query to prove data accuracy. Cross-check at least two independent sources:

1. Publisher/MQTT test harness manifests and sequences.
2. Query outputs from InfluxDB.
3. Telegraf and broker logs/metrics explaining any gaps.

Matching grand totals with wrong values, shifted timestamps, or mismatched tags still fails validation. Sample points by device/time and compare field-by-field against source records.

## 10. Dashboards and Alerts in Project Acceptance

Dashboards are not screenshots; every panel must answer an operational question with verifiable queries.

| Panel | Question | What to Verify |
| --- | --- | --- |
| Latest temperature by warehouse | Which warehouse approaches/breaches thresholds? | Latest value, accurate device/site and timestamp |
| 1-hour temperature trend | When did temperature climb rapidly? | Windowed aggregation and timezone alignment |
| Sensor last-seen | Which devices went silent? | Compare last timestamp against `now` |
| Door-open events | Where are doors left open abnormally long? | Event counts and durations |
| Telegraf delivery | Which agents are buffering/retrying? | Output errors, buffer fill, and messages received |
| InfluxDB health | Is the server ready for writes/queries? | Health status, write errors, query latency, resources |

Define alerts with explicit thresholds, durations, severities, owners, and actions. For example: alert when a sensor misses samples for 60 seconds; temperature stays over threshold for 5 continuous minutes; or Telegraf output errors rise across three consecutive windows. Thresholds must align with warehouse policies and stored goods rather than treating exercise defaults as food-safety standards.

Test alerts with labeled synthetic data, recording condition trigger time, rule evaluation time, notification delivery time, and response time. Never fire live operational alerts without notifying on-call teams of the drill.

## 11. End-to-End Performance Testing

### 11.1. Defining the Workload

From the 1,000-sensor / 10-second baseline (100 points/s), add:

- Reconnect/replay bursts: 5× average load for a bounded span.
- Concurrent dashboards: latest lookups, 1-hour trends, 24-hour aggregates, and last-seen queries.
- Broad site-level scans alongside narrow single-device lookups.
- Late arrivals and batch retries after broker reconnects.

### 11.2. Phased Execution

1. Baseline: zero ingest, measure idle query latency and baseline resources.
2. Write-only: ramp writers/batches up to target load.
3. Read-only: step query concurrency upward.
4. Mixed: peak ingest alongside dashboard queries.
5. Burst: simulate simultaneous mass reconnects.
6. Soak: sustain representative load long enough to expose compaction/backlogs.
7. Recovery: stop load and measure time for queues/backlogs to return to baseline.

Record throughput, p50/p95/p99, error/retry rates, CPU, RSS, disk IOPS/latency, network, and WAL/compaction or object-store metrics. Monitor load generators so clients never become hidden bottlenecks.

### 11.3. Pass Criteria

- Ingest throughput hits agreed peak targets.
- Write p95/p99 and dashboard query p95/p99 meet SLOs.
- Data loss stays strictly within RPO bounds.
- Errors/retries never enter infinite loops.
- WAL/compaction/object-store backlogs do not climb unboundedly.
- CPU, RAM, disk, and network maintain defined headroom.
- Post-burst backlogs drain to baseline within target recovery times.

Never drive production to failure just to locate saturation limits. Test in bounded staging environments with quotas and pre-approved abort criteria.

## 12. Backup and Restore Testing

Backups have operational value only after test restores pass data reconciliation.

### 12.1. InfluxDB 1.x

InfluxDB 1.x offers `influxd backup` and `influxd restore`; portable format spans versions 1.5–1.13. Example portable backup:

~~~bash
influxd backup -portable /backup/coldchain-$(date +%Y%m%d-%H%M)
~~~

Restores require compatible target versions and adherence to portable/legacy rules. Example portable restore executed per verified service state and version rules:

~~~bash
influxd restore -portable /backup/coldchain-20250101-1200
~~~

v1 backups omit WALs and in-memory caches; understand consistency points and potential loss of recent un-snapshotted writes before committing RPOs.

### 12.2. InfluxDB 2.x

Run `influx backup` with a root/operator token:

~~~bash
influx backup /backup/coldchain-v2 -t "$INFLUX_OPERATOR_TOKEN"
~~~

Restore into an isolated instance using `influx restore`; when full metadata recovery is required, use `--full` per matching CLI/server instructions. Example with an operator token:

~~~bash
influx restore --full --operator-token "$INFLUX_OPERATOR_TOKEN" /backup/coldchain-v2
~~~

Since InfluxDB OSS 2.9.0, token hashing is enabled by default. Full backups may lack plaintext operator tokens; restoring with a compatible CLI requires supplying `--operator-token`. Capture and manage recovery tokens ahead of upgrades—never assume plaintext tokens can be extracted from backup archives.

### 12.3. InfluxDB 3 Core

InfluxDB 3 Core currently provides no built-in backup/restore CLI command. Core persists data and metadata in object storage; manual backups must copy components in strict consistency order:

**Backup order:**

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

**Restore order:**

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Execute during downtime or low-traffic windows per official docs, preserving node IDs and object paths. Restores overwrite existing target state; execute only in approved environments with alternate backups and rollback plans. Writes occurring after the final snapshot may be absent if WAL segments were omitted per backup timing.

### 12.4. InfluxDB 3 Enterprise

Enterprise provides dedicated backup/restore workflows using `influxdb3` CLI commands. Example initiating a restore:

~~~bash
influxdb3 create restore --backup base
influxdb3 status restore
influxdb3 show restores
~~~

Enterprise restore is a point-in-time rollback per backup semantics, not an additive merge. Execute only on matching topology/version clusters per Enterprise documentation and change approvals.

### 12.5. Backup Acceptance Criteria

- Backups reside outside the primary storage failure domain.
- Inventory/manifests, timestamps, versions, and checksums/integrity checks exist.
- Encryption, access controls, retentions, and owners are assigned.
- Restores succeed in an isolated environment.
- Databases/tables/buckets, schemas, required tokens/metadata, and time ranges verify cleanly.
- Counts, min/max timestamps, aggregates, and sample points match the golden dataset.
- Measured RPO/RTO satisfy objectives.

Never treat replication or object-store versioning as a standalone backup; both propagate corrupted data and accidental deletions.

## 13. Incident and Recovery Drills

Run each fault scenario independently in staging:

| Scenario | What to Observe | Recovery Criterion |
| --- | --- | --- |
| MQTT broker disconnect | Queue/session/reconnect, message redelivery | Post-reconnect data within RPO and ordered per policy |
| Telegraf stop | Broker backlog, agent restart, retries | Agent recovers and catches up cleanly |
| InfluxDB restart | Client retries, write errors, readiness | Service recovers and acknowledged data is queryable |
| Disk near full | WAL/compaction errors, write rejections | Capacity expanded and backlog drains |
| Object store slow/rejecting | PUT/GET/LIST latency, retries | Storage recovers and WAL/compaction progress |
| Node/host loss | Failover or restore workflow | Service meets RTO and data meets RPO |
| Backup restore | Metadata/data consistency | Queries, counts, and samples match expected outputs |

Never delete live WAL, TSM, Parquet, or catalog files intentionally to simulate faults. Inject faults at network, service availability, or isolated test buckets while protecting real data.

### 13.1. Recovery Runbook

1. Record incident timestamp, blast radius, and source state.
2. Pause or throttle producers if ongoing writes fuel unbounded backlogs.
3. Preserve logs, metrics, broker queues, and storage evidence.
4. Confirm engine/version and corresponding recovery procedure.
5. Select the backup point meeting RPO and verify integrity.
6. Restore onto target per version-specific ordering/commands.
7. Start services and verify health/readiness.
8. Reconcile golden dataset, time ranges, counts, sequences, and aggregates.
9. Re-enable ingest gradually while watching backlogs.
10. Document measured RPO/RTO, any missing data, and preventive actions.

## 14. Project Acceptance Matrix

| Area | Test Case | Evidence | PASS When |
| --- | --- | --- | --- |
| Data correctness | Golden dataset | Counts, ranges, sample comparisons | Matches expected |
| Data completeness | All devices/time windows | Sequence reconciliation | Completeness meets SLO |
| Duplicate/replay | Resend identical batches | Identities and query results | Matches replay policy |
| Timestamp | UTC, precision, late data | Event-time comparisons | Skew within limits |
| Schema | Field types/units/tag sets | Schema contract and queries | No unintended conflicts |
| Ingest | Peak write load | Throughput/latency/errors | Meets SLO |
| Query | Dashboard query mix | p95/p99/timeouts | Meets SLO |
| Resource | CPU/RAM/disk/network | Test-window metrics | Headroom preserved |
| Alert | Sensor offline / high temp | Alert event timeline | Accurate rules and timing |
| Backup | Backup artifacts/inventory | Logs and manifests | Consistent copies exist |
| Restore | Isolated target restore | Reconciliation report | Data and metadata accurate |
| Recovery | Fault scenarios | RPO/RTO stopwatch | Targets satisfied |
| Security | Tokens/TLS/access | Config review and auth tests | Least privilege, zero leaked secrets |

Every test case requires an ID, executor, timestamp, environment, input data, expected result, actual result, evidence link, and status. An unexecuted test cannot be marked PASS.

## 15. Day-by-Day Comprehensive Practice Schedule

### Day 1 — Lock Requirements and Data Contract

- Choose version/edition and storage backend.
- Lock SLO, RPO, RTO, retention, and peak load.
- Define measurements, tags, fields, types, units, and timestamp policies.
- Generate golden dataset and expected manifest.

### Day 2 — Build the Ingest Pipeline

- Configure MQTT topics and Telegraf inputs.
- Pick the output plugin matching server version.
- Configure least-privilege tokens and TLS.
- Run `telegraf --test`, send test writes, and verify with queries.

### Day 3 — Verify Data and Dashboards

- Reconcile counts by device/time.
- Check duplicates, missing intervals, timestamps, and value ranges.
- Build queries for latest, trend, aggregate, and last-seen panels.
- Test alerts with synthetic data.

### Day 4 — Backup and Restore

- Take backups per exact engine/version.
- Restore into an isolated environment.
- Reconcile golden dataset, metadata, and time ranges.
- Record measured RPO/RTO and any gaps.

### Day 5 — Performance and Fault Testing

- Run write-only, read-only, mixed, burst, and soak tests.
- Monitor CPU, RAM, disk, network, and storage backends.
- Rehearse MQTT outage, Telegraf restart, InfluxDB restart, and object-store interruption.
- Evaluate backlog recovery and make the go-live decision.

## 16. Acceptance Report Template

~~~text
PROJECT:
ENVIRONMENT:
INFLUXDB_VERSION:
EDITION:
STORAGE_ENGINE:
TELEGRAF_VERSION:
OUTPUT_PLUGIN:
DATASET_ID:

DATA_CORRECTNESS:
  expected_points:
  observed_points:
  completeness_percent:
  duplicate_count:
  missing_sequence_count:
  invalid_value_count:
  timestamp_out_of_range_count:
  sample_comparison:

PERFORMANCE:
  average_ingest_points_per_second:
  peak_ingest_points_per_second:
  write_p95_ms:
  write_p99_ms:
  query_p95_ms:
  query_p99_ms:
  concurrent_queries:
  error_rate_percent:
  cpu_peak_percent:
  memory_peak_bytes:
  disk_latency_ms:
  backlog_recovery_seconds:

RECOVERY:
  backup_id:
  backup_time:
  restore_test_time:
  measured_rpo:
  measured_rto:
  restored_point_count:
  reconciliation_result:

DECISION:
  data_correctness: PASS/FAIL
  recovery: PASS/FAIL
  performance: PASS/FAIL
  security: PASS/FAIL
  go_live: APPROVED/NOT_APPROVED
OPEN_RISKS:
OWNERS:
NEXT_ACTIONS:
~~~

Never place tokens, passwords, private keys, or sensitive personal data in reports. Reference evidence paths/IDs behind access controls.

## 17. Go-Live Criteria and Post-Acceptance Operations

Recommend go-live only when:

- Data contracts are approved by data owners.
- Golden dataset, completeness, and timestamp validations pass.
- Ingest/query SLOs hold under representative and peak loads.
- Backups restore cleanly; measured RPO/RTO meet targets.
- Dashboards and alerts have assigned owners, escalation paths, and triage steps.
- Secrets, TLS, and access controls pass review.
- Runbooks exist for broker, Telegraf, InfluxDB, storage, and restore.
- Capacity headroom and growth plans are established.
- Open risks have owners, deadlines, and explicit acceptance.

Post go-live, monitor ingest trends, missing samples, write/query p95/p99, WAL/compaction or object-store backlogs, disk/bucket growth, backup age, and recurring restore drills. Re-run validation after major changes to versions, schemas, Telegraf plugins, retentions, storage backends, or workloads.

## 18. Official Verification References

1. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): output configuration and failure handling.
2. [Telegraf — MQTT Consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/): MQTT topics, payload parsers, QoS, and tracking metrics.
3. [Telegraf — InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/): v3 plugin, Telegraf 1.38+ requirement, and `sync` option.
4. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): native v3 output and v1/v2 compatibility outputs.
5. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/): write endpoints, timestamp precision, partial writes, and response codes.
6. [InfluxDB 1 OSS — Backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable backups, restores, and WAL/cache behavior.
7. [InfluxDB 2 OSS — Backup and restore](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/): CLI backup/restore and metadata.
8. [InfluxDB 2 OSS — Backup data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): operator tokens and token hashing from 2.9.0.
9. [InfluxDB 3 Core — Backup and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object structure and backup/restore ordering.
10. [InfluxDB 3 Enterprise — Backup and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): Enterprise backup/restore workflow.
11. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity, duplicate writes, and non-deterministic overwrite warnings.
12. [InfluxDB 2 OSS — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/): field-set merging and handling duplicate points.

**Takeaway:** Project acceptance must prove data accuracy from source to query, recoverability through an actual test restore, and SLO compliance under representative workloads. Lock down data contracts and golden datasets, measure layer by layer, follow engine/version-exact backup procedures, and approve go-live only when correctness, recovery, and performance are all proven by evidence.
