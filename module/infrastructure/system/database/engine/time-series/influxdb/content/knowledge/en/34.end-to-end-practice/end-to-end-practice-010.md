# Explaining Schema Choices, Version Selection, and Operational Trade-Offs

> **Chapter:** End-to-End Practice  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Running Problem:** Design a telemetry platform for a factory with numerous sensors, device events, operational dashboards, and long-term aggregated data. This guide compares InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core, while clearly distinguishing Core from Enterprise for production deployment decisions.

## 1. The Problem to Solve

An enterprise operates three manufacturing sites, 24 production lines, and roughly 600 environmental sensors. Every device reports temperature, humidity, pressure, and battery voltage every 10 seconds. Alongside periodic readings, devices emit events such as disconnects, threshold crossings, unexpected door openings, and battery replacements.

Operations needs:

- Near-real-time dashboards filterable by site, line, and device.
- Historical views over 15 minutes, 24 hours, and 30 days for root-cause analysis.
- Comparisons of means, maxima, and sample counts by production line.
- Event lookups by type, severity, and timestamp.
- Raw data retention for 30 days and 5-minute rollups for roughly 13 months.
- Room to add sensors, add sites, and integrate Telegraf.
- Explicit availability targets, recoverability, storage costs, and operational effort.

If each device sends one point with four fields every 10 seconds, the average ingest rate is:

~~~text
600 devices / 10 seconds = 60 points/second
60 * 86,400 = 5,184,000 points/day
5,184,000 * 30 = 155,520,000 raw points/30 days
~~~

This estimates points only, excluding events, retries, replicas, indexes, WAL, Parquet, metadata, or storage overhead. For real sizing, measure point size and throughput on a representative workload.

The key design principle is choosing the schema and InfluxDB generation together. A schema tuned for TSM 1.x/2.x may run on Core 3 without taking full advantage of column ordering or the new query model. Conversely, an unconstrained tag design made for Core 3 can trigger severe series cardinality if moved back onto TSM.

## 2. Locking Down Requirements Before Choosing a Version

Never begin by asking "which version is fastest?" First define your workload and non-negotiable constraints.

| Requirement Group | Questions to Answer | Design Impact |
|---|---|---|
| Ingest | Points/second, peak bursts, payload size? | Batch size, WAL, buffers, network |
| Query | Filter by site, line, device, or event ID? | Tags/fields, tag order, table layout |
| Latency | What dashboard p95 is needed? | Indexes, caches, query shape, edition |
| Cardinality | How many devices and dynamic dimensions? | Series count in TSM; primary key/tag layout in Core |
| Retention | How long are raw data and rollups kept? | Databases/buckets/RPs and rollup schedules |
| Availability | Need multi-node, replicas, failover? | Single-node Core vs. Enterprise/managed |
| History | Querying months/years with stable latency? | Compaction, Parquet, edition, and storage tiers |
| Query language | Team already using InfluxQL, Flux, or SQL? | Dashboard, task, and app migration cost |
| Compliance | Audit, support, or certification requirements? | Edition, deployment model, and security policy |
| Operations | On-call staffing, backup/restore, upgrades, capacity? | Total cost of ownership, not just compute |

Separate requirements into three tiers:

1. **Mandatory:** e.g., HA, RPO, RTO, retention spans, security.
2. **Preferred:** e.g., SQL, Grafana integration, long historical queries.
3. **Flexible:** e.g., bucket names, rollup schedules, batch sizes.

Select the version based on mandatory requirements first. A single-node system may satisfy ingest throughput yet fail HA requirements; adding CPU never provides replication or automatic failover.

## 3. Designing Schemas from Real Queries

### 3.1. Rules for Choosing Tags, Fields, and Timestamps

- **Measurement/table:** groups points sharing identical semantics and data shape.
- **Tag:** metadata identifying the source or context, frequently used in filters and grouping.
- **Field:** measured values, states, or attributes that vary per point.
- **Timestamp:** time when the event occurred, captured at the source and normalized to UTC.

Example:

~~~text
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.7,humidity_pct=44.2,pressure_kpa=100.8,battery_v=3.6 1796601600000000000
~~~

In this example:

- `environment` is a measurement in 1.x/2.x and a table in Core 3.
- `site`, `line`, `device_id`, and `sensor_kind` are tags.
- `temperature_c`, `humidity_pct`, `pressure_kpa`, and `battery_v` are fields.
- Timestamp is Unix nanoseconds UTC.

Tag values are strings. Fields can be floats, integers, unsigned integers, booleans, or strings depending on version. Never send numeric measurements as strings if arithmetic calculations are required.

### 3.2. Which Attributes Should Be Tags?

Use tags for attributes describing source or context that regularly appear in `WHERE` filters or `GROUP BY` clauses:

| Attribute | Suggested Role | Reason |
|---|---|---|
| `site` | Tag | Few values, routinely filtered by plant |
| `line` | Tag | Used to group dashboards by production line |
| `device_id` | Conditional tag | Useful for single-device lookups; evaluate cardinality on TSM |
| `sensor_kind` | Tag | Groups sensor types with a bounded value set |
| `firmware_version` | Tag if queried often | Adds new series whenever versions change |
| `temperature_c` | Field | Varying numeric value |
| `humidity_pct` | Field | Varying numeric value |
| `battery_v` | Field | Varying numeric value |
| `sample_count` | Integer field | Count data |
| `online` | Boolean field | Status at point timestamp |
| `request_id` | Usually field or external store | Near-unique values, rarely grouped in time series |
| `event_id` | Field or dedicated lookup store | Unique per event; as a tag can explode TSM cardinality |

There is no universal rule that "every ID must be a tag" or "IDs are always fields." The choice depends on version and queries. In TSM 1.x/2.x, tags are indexed; excessive unique tag values cause high series cardinality and memory pressure. In Core 3, the engine handles far higher tag/series cardinality, yet every tag forms part of the primary key; too many tags complicate keys and sorting. Pick tags based on actual queries, not a desire to index every column.

### 3.3. Estimating Cardinality for TSM

In TSM, a series key combines measurement and tag set. Actual series count equals the number of distinct tag-set combinations observed, not total row count.

Multiply per-tag cardinalities to estimate an upper bound:

~~~text
series_upper_bound ≈
  measurements
  * cardinality(site)
  * cardinality(line)
  * cardinality(device_id)
  * cardinality(sensor_kind)
~~~

Example for one measurement:

- `site`: 3 values.
- `line`: 24 values.
- `device_id`: 600 values.
- `sensor_kind`: 2 values.

The theoretical upper bound is 86,400 combinations. However, if each device belongs to only one site, one line, and one `sensor_kind`, actual series count stays close to the device count. Measure series cardinality on real data rather than treating the theoretical upper bound as exact.

Avoid placing near-unique values in TSM tags unless fast tag filtering is mandatory: UUIDs, trace IDs, request IDs, session IDs, hashes, emails, or free-form text. Store them in fields or a more suitable store when querying by them is not a core workload.

### 3.4. How Core 3 Changes Tag Evaluation

InfluxDB 3 Core uses databases, tables, and columns. Rows are identified by timestamp and tag set. Core documentation states its storage engine supports very high tag-value/series cardinality, avoiding TSM's high-cardinality memory pressure.

Even so, do not turn every field into a tag:

- Tags remain part of the primary key.
- More tags complicate the primary key.
- Leading column order impacts how data is physically organized and queried.
- Wide or sparse schemas still raise resource and query overhead.
- Table and column count limits still apply.

In Core, `device_id` makes a sensible tag if queries frequently filter by device. `event_id` should be a tag only if point lookups by event ID are genuinely critical and worth adding to the primary key. If event IDs are merely displayed after filtering by time/site, a string field suffices.

### 3.5. Never Create One Measurement/Table per Device

Avoid creating:

~~~text
temperature_device_0001
temperature_device_0002
temperature_device_0003
~~~

This makes schemas and queries unwieldy and scales measurement/table counts linearly with devices. Use one measurement/table per data shape and use tags to distinguish sources:

~~~text
environment,site=north,device_id=env-0001 temperature_c=21.7 1796601600000000000
environment,site=north,device_id=env-0002 temperature_c=22.1 1796601600000000000
~~~

Split measurements/tables when data structure or cadence genuinely differs, such as `environment`, `device_event`, and `environment_5m`. Never split merely because each device has an ID.

## 4. Proposed Schema for the Factory Problem

### 4.1. Raw Data Table: `environment`

| Component | Details |
|---|---|
| Measurement/table | `environment` |
| Tags | `site`, `line`, `device_id`, `sensor_kind` |
| Fields | `temperature_c`, `humidity_pct`, `pressure_kpa`, `battery_v` |
| Timestamp | UTC sample time |
| Cadence | 10 seconds |
| Target retention | 30 days |

Each point packs fields measured at the same sample time. This produces complete rows instead of sparse rows caused by writing each field at slightly different timestamps.

Example:

~~~text
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.7,humidity_pct=44.2,pressure_kpa=100.8,battery_v=3.6 1796601600000000000
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.8,humidity_pct=44.1,pressure_kpa=100.7,battery_v=3.6 1796601610000000000
environment,site=south,line=L07,device_id=env-0198,sensor_kind=climate temperature_c=24.3,humidity_pct=51.0,pressure_kpa=99.9,battery_v=3.4 1796601600000000000
~~~

### 4.2. Events Table: `device_event`

Events differ in cadence and schema from periodic measurements, so separate them into a dedicated measurement/table.

| Component | Details |
|---|---|
| Measurement/table | `device_event` |
| Tags | `site`, `line`, `device_id`, `event_type` |
| Fields | `severity`, `event_code`, `message`, `event_id` |
| Timestamp | Event occurrence time |
| Example `event_type` values | `threshold_crossed`, `disconnected`, `door_open` |

Example:

~~~text
device_event,site=north,line=L02,device_id=env-0042,event_type=threshold_crossed severity=2i,event_code="TEMP_HIGH",message="temperature exceeded limit",event_id="evt-90817" 1796601620000000000
device_event,site=north,line=L02,device_id=env-0042,event_type=disconnected severity=3i,event_code="DEVICE_OFFLINE",message="heartbeat missed",event_id="evt-90818" 1796601630000000000
~~~

`event_type` is a tag because event categories are bounded and commonly filtered. `message` is a field because text is free-form. `event_id` is stored as a field here to avoid inflating TSM series cardinality. If ultra-low-latency lookups by `event_id` are required, evaluate a dedicated lookup store/index or a controlled tag design in Core.

Never replace event timestamp with ingest time. If a device uploads buffered data after an outage, source timestamps place points accurately in history. Store ingest timestamps separately in the pipeline or another field when tracking delivery lag.

### 4.3. Rollup Table: `environment_5m`

Aggregated data has a distinct schema and retention from raw readings. Separate it into its own measurement/table:

| Component | Details |
|---|---|
| Measurement/table | `environment_5m` |
| Tags | `site`, `line`, `device_id`, `sensor_kind` |
| Fields | `avg_temperature_c`, `max_temperature_c`, `min_temperature_c`, `avg_humidity_pct`, `sample_count` |
| Timestamp | Start of the 5-minute window |
| Target retention | Roughly 13 months |

Example:

~~~text
environment_5m,site=north,line=L02,device_id=env-0042,sensor_kind=climate avg_temperature_c=21.6,max_temperature_c=22.1,min_temperature_c=21.2,avg_humidity_pct=44.4,sample_count=30i 1796601600000000000
~~~

A 5-minute window holds 30 samples at a 10-second cadence with zero loss. `sample_count` distinguishes complete averages from averages calculated over partial data. Never assume every window has 30 samples; inspect counts and flag data quality if needed.

### 4.4. Why Not Combine Everything into One Table?

Merging metrics, events, and rollups into one wide table creates numerous null columns and prevents distinct retentions. For example, temperature rows lack `event_code`, `message`, or `event_id`; event rows lack `humidity` or `pressure`. Sparse schemas inflate storage and query overhead.

Separate by data semantics:

- `environment`: periodic samples, numeric fields, steady cadence.
- `device_event`: irregular events, messages/codes, and severities.
- `environment_5m`: aggregated data, fewer points, longer retention.

Do not split into hundreds of tiny tables if they share identical structure and query patterns. Every extra table adds metadata, governance overhead, and in Core can increase object-store PUTs during persistence.

## 5. Schema Differences Across InfluxDB 1.x, 2.x, and 3 Core

### 5.1. InfluxDB OSS 1.x — Databases, Retention Policies, and Measurements

Storage model:

- Databases partition data areas.
- Retention policies (RPs) define data lifespan, replication, and shard group behavior.
- Measurements group points sharing structure.
- Tags and fields reside in points.
- TSM engine indexes measurements and tags; field values are not indexed like tags.

Example layout:

~~~text
database: factory
  retention policy: raw_30d
    measurement: environment
    measurement: device_event
  retention policy: rollup_13m
    measurement: environment_5m
~~~

Strengths:

- InfluxQL fits classic time-series workloads cleanly.
- RPs and Continuous Queries (CQs) provide familiar retention and rollup management.
- Legacy ecosystems using Kapacitor, Chronograf, or InfluxQL continue running with minimal changes.

Trade-offs:

- TSM is sensitive to high series cardinality; overly diverse tag sets increase memory/index pressure.
- Field types within a shard must stay consistent; never treat shard boundaries as a schema migration strategy.
- OSS 1.x is not the default choice for new deployments needing modern engine capabilities.
- HA, clustering, and operations depend on edition/architecture; never assume single-node OSS provides automatic failover.

### 5.2. InfluxDB OSS 2.x — Organizations, Buckets, and Measurements

Storage model:

- Organizations contain resources and access controls.
- Buckets store time-series data paired with retention durations.
- Measurements, tags, fields, and timestamps retain the TSM model.
- Tokens grant scoped permissions.
- Flux is the primary native query language; InfluxQL remains usable via compatibility APIs and DBRP mappings.

Example layout:

~~~text
organization: operations
  bucket: factory_raw_30d
    measurement: environment
    measurement: device_event
  bucket: factory_rollup_13m
    measurement: environment_5m
~~~

Strengths:

- Scoped access control via organizations, buckets, and tokens.
- Flux enables flexible pipeline transformations, grouping, joins, and step-by-step data shaping.
- Tasks/checks fit processing and alerting workflows inside the 2.x ecosystem.
- InfluxQL compatibility persists for existing apps once DBRP mappings are configured.

Trade-offs:

- Still shares TSM cardinality constraints; avoid making every unique ID a tag.
- Flux applications may require conversion when moving to InfluxDB 3.
- InfluxQL over buckets requires DBRP mappings because InfluxQL expects the legacy database/RP model.
- Never conflate InfluxDB Cloud (TSM) behavior with OSS 2.x when evaluating durability, queues, and query latencies.

### 5.3. InfluxDB 3 Core — Databases, Tables, and Columns

Storage model:

- Databases contain tables.
- Tables correspond to measurements in 1.x/2.x.
- Columns represent `time`, tags, and fields.
- Tag values are strings; fields can be integer, unsigned integer, float, string, or boolean.
- Row identity combines timestamp and tag set.
- Data persists via Parquet/object storage; WAL supports ingest durability and recovery.

In Core, a database corresponds to a 2.x bucket in data organization. Databases also merge 1.x's database + retention policy into a single database with a retention period. InfluxQL remains available, though legacy DB/RP models map onto Core's database/table structure.

Decisions to lock down before the very first write:

1. Choose which tag columns the table will use.
2. Order tags by query priority in the first Line Protocol write.
3. Keep tag and field names mutually distinct.
4. Keep table schemas uniform; avoid wide/sparse tables.
5. Define stable field types.

In Core, tag column definitions are immutable in the table schema. Never switch a column name from tag to field or vice versa; tag and field names within a table must be unique. To change semantics, introduce a new column name or a new table and migrate queries deliberately.

In Core, the first write fixes physical column order; columns appearing earlier gain filtering/access advantages. That order cannot be rearranged afterward; tags added later append at the end of the column order. Use query workloads to choose tag order before production writes begin.

For example, if queries commonly filter `site` and then `device_id`, order tags in the initial write as `site, line, device_id, sensor_kind`:

~~~text
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.7,humidity_pct=44.2 1796601600000000000
~~~

Strengths:

- SQL via Apache Arrow DataFusion and InfluxQL suit teams skilled in SQL/time series.
- Object storage and Parquet suit modern storage architectures.
- High tag cardinality avoids TSM-style memory exhaustion.
- Compatible v1/v2 write APIs ease adoption for existing clients.

Trade-offs:

- Core is a single-node open-source edition; suited for edge, non-critical, or single-node-viable workloads.
- Core does not replace Enterprise when production requires HA, multi-node, replicas, or long-range historical queries/compaction.
- Wide schemas still consume resources; excessive tags bloat primary keys and slow sorting.
- Core enforces database, table, and column limits; check limits for your exact version/edition.
  - Current InfluxDB 3 Core docs at the time of writing state limits of up to 5 databases, 2,000 tables instance-wide, and 500 columns per table (including the `time` column, leaving 499 tag/field columns). These are Core limits and should not be extrapolated to Enterprise or managed services; verify exact release docs before designing near limits.
- Database, table, and retention names no longer map one-to-one with legacy v1 concepts.

### 5.4. Quick Comparison Matrix

| Concept | OSS 1.x | OSS 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Data container | Database | Organization + bucket | Database |
| Point group | Measurement | Measurement | Table |
| Retention | Retention policy | Bucket retention | Database retention period |
| Tags/fields | Tag + field | Tag + field | Tag/field columns |
| Primary query | InfluxQL | Flux; InfluxQL via DBRP | SQL and InfluxQL |
| Engine/storage | TSM + WAL | TSM + WAL | WAL + Parquet/object storage |
| Cardinality | High series cardinality increases memory pressure | Similar to TSM | Higher cardinality supported; still bound tag counts and schema width |
| Rollups | Continuous Queries | Tasks | Processing/scheduled pipeline per edition/config or external system |
| Best fit | Legacy stacks, InfluxQL/Kapacitor | Existing TSM stacks, Flux | Edge/single-node/non-critical; Enterprise for higher production demands |

## 6. Choosing a Version Based on Operational Requirements

### 6.1. When to Stay on InfluxDB 1.x

Continuing on 1.x makes sense when:

- The system is stable with high migration cost.
- Dashboards, Kapacitor tasks, and apps rely heavily on InfluxQL.
- Workloads are measured and cardinality stays within operational limits.
- The team maintains battle-tested runbooks for backup, restore, upgrades, and monitoring.
- No mandatory requirement demands next-generation features.

Never stay on 1.x solely because "it has run for years." Audit dependency age, binary versions, security patches, support windows, HA, and scalability before deciding to stay.

### 6.2. When to Choose OSS 2.x

OSS 2.x fits when:

- You want TSM paired with organization, bucket, and scoped token models.
- The team relies on existing Flux queries, tasks, and checks.
- Applications and client libraries target the v2 API.
- Single-node OSS satisfies availability requirements, or HA is explicitly engineered elsewhere.
- Migration effort to Core/Enterprise is not yet justified by workload needs.

Never view 2.x as merely 1.x with a fresh UI. Bucket retentions, token scopes, Flux, and the API model alter operations substantially.

### 6.3. When to Choose InfluxDB 3 Core

Core fits when:

- You want the v3 engine, SQL/InfluxQL, and Parquet/object storage architecture.
- Edge or non-critical workloads accept single-node operation.
- One node meets throughput, storage, and availability targets.
- You have plans to manage object storage, retention, and WALs.
- The team is ready for query language and schema model shifts.

Core is not the default choice for production systems needing HA or multi-node resilience. InfluxData recommends InfluxDB 3 Enterprise for new production workloads; Core is positioned for single-node, edge, or non-production use. If HA, multi-node, replicas, or long-range historical queries/compaction are required, evaluate Enterprise or a managed offering.

### 6.4. When Enterprise or a Managed Service Is Needed

Choose InfluxDB 3 Enterprise or a managed product when requirements include:

- High availability and multi-node clusters.
- Read replicas or separated ingest/query roles across cluster topology.
- Long-term historical queries and compaction.
- Commercial support, certifications, or organizational security mandates.
- Offloading control-plane and infrastructure management.

Compare total costs including licenses/services, object storage, compute, network, backups, on-call effort, and migration—never just binary cost or node count.

### 6.5. Decision Matrix

| Scenario | Initial Direction | Must Verify |
|---|---|---|
| Stable 1.x stack with deep InfluxQL/Kapacitor investment | Stay on 1.x with a plan | Support lifecycle, cardinality, HA, backups, and roadmap |
| Needs Flux tasks/checks while TSM performs well | OSS 2.x | Flux dependencies, bucket retention, tokens, and HA |
| Single-node edge gateway, non-critical workload | InfluxDB 3 Core | Disk/object store, restarts, retention, and capacity |
| New production needing HA/multi-node | InfluxDB 3 Enterprise or managed | RPO/RTO, replicas, compaction, security, cost |
| On 2.x needing SQL/Parquet/high cardinality | Evaluate migrating to 3 | Query conversion, schema, APIs, retention, and rollback |
| Complex relational SQL joins or multi-table transactions | Evaluate pairing with relational/analytics DB | InfluxDB does not replace OLTP or general data warehouses |

## 7. How Query Workloads Drive Schema Design

### 7.1. Query A — Dashboard by Site and Line

Question: mean temperature per production line over the past hour.

`site` filtering and `line` grouping occur constantly, so `site` and `line` are tags. `temperature_c` is a numeric field.

InfluxQL:

~~~sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= now() - 1h
  AND "site" = 'north'
GROUP BY time(5m), "line" fill(null);
~~~

Flux in OSS 2.x:

~~~flux
from(bucket: "factory_raw_30d")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "north"
    )
    |> group(columns: ["line"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

SQL in Core:

~~~sql
SELECT
    time,
    line,
    device_id,
    temperature_c
FROM environment
WHERE time >= '2026-12-07T00:00:00Z'
  AND time < '2026-12-07T01:00:00Z'
  AND site = 'north'
ORDER BY time DESC
LIMIT 1000;
~~~

This Core example returns raw samples for dashboard/query-layer aggregation. For in-database aggregations, verify time-bucketing functions and SQL syntax supported by your exact Core release.

### 7.2. Query B — Single-Device Lookup

Question: what were temperature and battery readings for `env-0042` over the past 30 minutes?

Making `device_id` a tag enables equality filtering. On TSM, tags are indexed, requiring series cardinality evaluation. On Core, `device_id` becomes part of the primary key and works well when per-device queries are frequent.

InfluxQL:

~~~sql
SELECT "temperature_c", "battery_v"
FROM "environment"
WHERE time >= now() - 30m
  AND "device_id" = 'env-0042'
ORDER BY time DESC;
~~~

Flux:

~~~flux
from(bucket: "factory_raw_30d")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r.device_id == "env-0042" and
        (r._field == "temperature_c" or r._field == "battery_v")
    )
    |> sort(columns: ["_time"], desc: true)
~~~

SQL Core:

~~~sql
SELECT time, temperature_c, battery_v
FROM environment
WHERE device_id = 'env-0042'
  AND time >= '2026-12-07T00:30:00Z'
  AND time < '2026-12-07T01:00:00Z'
ORDER BY time DESC;
~~~

If IDs are random, unbounded, and not an analytical query dimension, never blindly promote them to TSM tags. Keep them in fields or external lookup stores if queries by ID are rare.

### 7.3. Query C — Event Analysis

Question: high-severity `threshold_crossed` events at `site = 'north'` in the past 24 hours.

InfluxQL:

~~~sql
SELECT "severity", "event_code", "message", "event_id"
FROM "device_event"
WHERE time >= now() - 24h
  AND "site" = 'north'
  AND "event_type" = 'threshold_crossed'
  AND "severity" >= 2
ORDER BY time DESC;
~~~

Flux:

~~~flux
from(bucket: "factory_raw_30d")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_event" and
        r.site == "north" and
        r.event_type == "threshold_crossed" and
        r._field == "severity"
    )
    |> filter(fn: (r) => r._value >= 2)
    |> sort(columns: ["_time"], desc: true)
~~~

SQL Core:

~~~sql
SELECT time, device_id, severity, event_code, message, event_id
FROM device_event
WHERE site = 'north'
  AND event_type = 'threshold_crossed'
  AND severity >= 2
  AND time >= '2026-12-06T01:00:00Z'
  AND time < '2026-12-07T01:00:00Z'
ORDER BY time DESC;
~~~

`event_id` is a field here; if direct point lookups by `event_id` become essential, evaluate a dedicated index/store. Never sacrifice cardinality or primary key efficiency for rare ID lookups.

## 8. Choosing Query Languages and Compatibility

### 8.1. InfluxQL

InfluxQL fits when:

- Existing apps rely on `SELECT`, `WHERE`, `GROUP BY time`, and retention policies.
- Grafana dashboards already contain InfluxQL queries.
- The team prefers classic InfluxDB 1.x-style time-series syntax.

InfluxQL assumes the v1 database + retention policy model. When querying OSS 2.x buckets, DBRP mappings translate buckets into database/RP pairs. In Core 3, databases and tables reflect the new model; do not assume legacy resource names carry over unchanged.

### 8.2. Flux

Flux is common in InfluxDB OSS 2.x for multi-step transformation pipelines:

- `filter` and `range`.
- `group`, `aggregateWindow`.
- Stream joins.
- `pivot`, `map`, and step-by-step data shaping.
- Tasks and Flux-driven workflows.

The trade-off is maintaining Flux expertise and accounting for conversion costs when migrating to version 3. Never assume a Flux script runs natively on Core 3; rewrite and test results.

### 8.3. SQL in InfluxDB 3

Core 3 SQL runs on Apache Arrow DataFusion. SQL suits teams fluent in `SELECT`, `WHERE`, `GROUP BY`, and SQL expressions. InfluxQL remains supported for time-series query compatibility.

Having SQL does not turn Core into a full OLTP database. Check documentation for exact edition support around joins, transactions, updates/deletes, constraints, and query semantics. Never pick InfluxDB simply because it speaks SQL if the true workload is relational transactions.

### 8.4. Query Language Selection Table

| Version | Preferred Query | Compatibility Notes |
|---|---|---|
| OSS 1.x | InfluxQL | TICKscript/Kapacitor and legacy clients |
| OSS 2.x | Flux | InfluxQL requires DBRP mapping |
| InfluxDB 3 Core | SQL or InfluxQL | Do not assume Flux pipelines carry over automatically |
| InfluxDB 3 Enterprise/managed | SQL or InfluxQL per edition | Check product-specific APIs, features, and licensing |

## 9. Retention, Rollups, and Storage Cost

### 9.1. Separating Data by Lifecycle

An example policy:

| Data | Granularity | Retention | Purpose |
|---|---|---:|---|
| `environment` raw | 10 seconds | 30 days | Debugging, recent dashboards |
| `device_event` | Per event | 400 days | Operational auditing and incident analysis |
| `environment_5m` | 5 minutes | 13 months | Trends and reporting |
| `environment_1h` | 1 hour | 3–5 years if needed | Long-term reporting, compliance |

These are illustrative business targets. Confirm regulatory mandates, cost budgets, and accuracy needs before locking retentions.

In Core, newly created databases retain data indefinitely unless retention is specified; current docs cite a 1-hour practical minimum retention period. Because retention is database-scoped, you cannot store 30-day raw data and 400-day events in the same database and expect tables to expire independently.

### 9.2. Implementation by Version

- **1.x:** database + retention policies; Continuous Queries or external jobs build rollups.
- **2.x:** separate buckets per retention/access tier; Tasks or external pipelines build rollups.
- **3 Core:** databases with retention periods; databases replace 2.x buckets and merge 1.x databases/RPs. Because retention is database-scoped, separate databases when raw, events, and rollups require different lifetimes.

Core example:

~~~bash
influxdb3 create database \
  --retention-period 30d \
  factory_raw
~~~

Creating a rollup database:

~~~bash
influxdb3 create database \
  --retention-period 400d \
  factory_rollup
~~~

Creating an events database:

~~~bash
influxdb3 create database \
  --retention-period 400d \
  factory_events
~~~

Check database limits before splitting. InfluxDB 3 Core enforces database, table, and column limits per current documentation; never create a separate database per site or per device.

### 9.3. Quantifying Rollup Savings

Raw data yields 600 points every 10 seconds, or 5,184,000 points/day. Rolling up to one point per device every 5 minutes yields:

~~~text
600 devices * 288 five-minute windows/day = 172,800 points/day
~~~

Rollups cut point counts roughly 30x compared to raw in this example. Actual savings vary by field count, encodings, tags, compression, and query mix. Never purge raw data before confirming rollups capture full sample counts, accurate timezones, and zero missing windows.

### 9.4. Commonly Overlooked Costs

- TSM index/series metadata and RAM usage.
- Object-storage PUT/GET API and request overhead in Core.
- WAL, caches, compaction, and scratch disk.
- Replicas/HA, backups, and cross-region replication.
- Network egress and query concurrency.
- Compute cost of rollup and backfill jobs.
- On-call time, upgrades, migrations, and restore drills.

Many narrow tables help Core isolate schemas and prune files, yet increase object-storage PUT operations. Overly wide tables weigh down persistence and queries. Optimization balances these factors for your workload.

## 10. Key Schema Trade-Offs

### 10.1. One Wide Measurement/Table vs. Many Narrow Tables

| Option | Pros | Cons |
|---|---|---|
| Single wide table | Easy unified queries, fewer tables | Many columns, nulls, hard-to-govern schema |
| Multiple tables by semantic shape | Focused schemas, strong query pruning | More metadata and object-store operations |
| One table per device | Easy per-device isolation | Table explosion, painful cross-device aggregation, operational sprawl |

For the factory workload, three tables—`environment`, `device_event`, and `environment_5m`—provide a balanced starting point. Split further only when cadence, data shape, access control, or query patterns diverge significantly.

### 10.2. Tag Cardinality vs. Query Speed

In TSM, tag indexes speed up filtering, yet every unique tag combination creates a series. Rising cardinality drives up RAM, index size, and compaction cost. Reserve tags for frequently queried dimensions; put high-variance values and rarely filtered unique IDs in fields.

In Core, high tag cardinality scales far better, yet tag sets form the primary key. Excessive tags complicate sorting. Never treat relaxed cardinality limits as license for unbounded schemas.

### 10.3. Wide Schemas vs. Sparse Schemas

Wide schemas carry too many tag/field columns. Sparse schemas carry heavy nulls because unrelated row shapes mix or fields arrive at mismatched timestamps.

In Core, keep table schemas uniform. Write related fields from the same measurement at the same timestamp to form dense rows. When an event type introduces completely different columns, split it into a separate table. Avoid tables with hundreds of columns that rarely appear together.

### 10.4. Field Types and Units

Never allow the same field to change types across producers:

- `temperature_c` is always float.
- `sample_count` is always integer.
- `online` is always boolean.
- `event_code` is always string.
- Timestamps are always UTC at the agreed precision.

Encode units in field names or explicit metadata. Never mix Celsius and Fahrenheit inside `temperature_c`. When changing semantics, introduce a new field or run a controlled migration.

### 10.5. Tag Ordering in Core 3

The first write fixes physical column order. If queries filter `site`, then `line`, then `device_id`, place tags in that order on the table's very first point. Once a table accepts data, changing tag order in producers cannot reorder existing columns.

Run a schema review before enabling production ingestion. Sending a test point missing certain tags can initialize the schema differently than expected.

## 11. Operations and Capacity Planning

### 11.1. Metrics to Monitor

| Category | Metrics |
|---|---|
| Ingest | Points/s, bytes/s, batch size, write latency, write errors |
| Producer | Telegraf buffer usage, dropped metrics, retry counts |
| Query | p50/p95/p99, query concurrency, timeouts, scanned data |
| TSM | Series cardinality, memory, WAL, caches, compaction, free disk |
| Core | WAL flush latency, object-store errors, Parquet persistence, query latency, table/column limits |
| Retention | Raw/rollup volume, expiration rate, backfill lag |
| Availability | Node health, readiness, restart counts, failover times |
| Data quality | Missing sequences, stale devices, null rates, `sample_count`, duplicate events |

Alert against SLOs and baselines. For example, rising write latency at constant ingest rates can point to disk, WAL, network, or cardinality—never assume CPU is the culprit automatically.

### 11.2. Capacity Estimation

Estimate at a minimum:

1. Points/s and peak bursts.
2. Serialized bytes/point.
3. Raw retention and rollup retention.
4. Series/tag-set counts in TSM.
5. Table/column counts in Core.
6. WAL/buffer capacity and headroom during compaction or backfill.
7. Backup/restore bandwidth and RTO.

Never estimate disk usage from point counts alone. Measure compression ratios on real samples; long string fields, large tag sets, and varying cardinalities alter storage needs dramatically.

### 11.3. Telegraf and the Ingest Boundary

Telegraf excels at collecting host, network, database, and sensor metrics. Normalize tags/fields at the pipeline boundary:

- Enrich `site`, `line`, and `device_id` from a trusted inventory.
- Standardize field names and units.
- Never promote random values or free-form messages into tags.
- Validate timestamps and precision.
- Size batches/buffers to survive expected outage windows.
- Monitor dropped metrics and retries.
- Split outputs across buckets/databases when retentions or permissions differ.

Never let Telegraf blindly turn every JSON property into a tag without a schema contract. An unchecked new tag can explode TSM cardinality or bloat Core table schemas unexpectedly.

### 11.4. Backup, Restore, and DR

Your version dictates backup workflows:

- TSM 1.x/2.x: test database/bucket backups, metadata, WAL considerations, and exact version restore procedures.
- Core 3: understand object storage, WAL/catalog consistency, and edition-specific backup/restore steps.
- Enterprise/managed: validate snapshots, replicas, and product SLAs.

A successful backup never proves a successful restore. Run restore drills, reconcile counts/sequences, and measure RPO/RTO. Never extrapolate backup compatibility across versions without verification.

### 11.5. Availability and Blast Radius

- A single node may handle throughput while remaining a single point of failure.
- HA requires more than two processes; it demands replication, quorum/consistency semantics, and fencing.
- Separating raw and rollups by permissions and retention limits blast radius.
- Avoid over-fragmenting databases when editions cap database counts.
- When choosing Core, explicitly accept single-node constraints or deploy Core at the edge replicating upward into an HA central tier.

## 12. Migration Path from 1.x/2.x to 3

Never mistake API compatibility for a complete data migration. v1/v2 clients can write into Core, yet compatibility APIs do not automatically migrate retention, queries, schemas, or operational semantics.

### Phase 1 — Inventory

Gather:

- Databases, retention policies, buckets, and organizations.
- Measurements, tag key/value cardinalities, and field keys/types.
- Series cardinality, ingest rates, bursts, and query latencies.
- InfluxQL, Flux, CQs, Tasks, Kapacitor scripts, dashboards, and client libraries.
- Retention, backup, restore, security, and token setups.
- Integrations relying on specific endpoints or behaviors.

### Phase 2 — Schema Mapping

| Source 1.x/2.x | Target Core 3 | Work Required |
|---|---|---|
| Database + RP (1.x) | Database | Unify retention semantics |
| Bucket (2.x) | Database | Map retention and access |
| Measurement | Table | Review naming and schema |
| Tag | Tag column | Order by query priority |
| Field | Field column | Preserve types and names |
| CQ/Task | Processing/scheduled pipeline | Rewrite and test |
| Flux query | SQL or InfluxQL | Convert and reconcile outputs |

Migration is more than renaming measurements to tables. Audit tag ordering, tag/field naming collisions, timestamps, types, sparse schemas, and retention.

### Phase 3 — Pilot

Pick one site or representative device group:

1. Create target databases/tables.
2. Write sample data.
3. Inspect schema and column ordering.
4. Run critical dashboard queries.
5. Reconcile aggregates against source.
6. Test retention and backup/restore.
7. Measure ingest/query/cost over a meaningful window.

### Phase 4 — Dual-Write or Replay

Dual-write helps compare systems side by side, though it adds load and risks drift from timestamps, precision, or retries. Prefer replaying from a single canonical source—such as a message log or queue—into both targets during pilots.

Write identical source timestamps, schema versions, and run IDs. Reconcile by window, tag set, sequence, min/max/avg, and event count. Never compare grand totals alone, as duplicate identities can skew counts.

### Phase 5 — Cutover and Rollback

- Schedule a cutover window and pause/freeze producers cleanly.
- Drain backlogs and replay lag to zero.
- Verify queries/dashboards, alerts, retentions, and backups.
- Switch write endpoints.
- Monitor write errors, query latency, missing sequences, and object storage.
- Keep the legacy system read-only for the agreed rollback window.
- Decommission the legacy system only after data owners sign off on reconciliation.

Rollbacks require an explicit write plan. If both systems receive live writes without a canonical event stream, rolling back risks missing or duplicated data.

## 13. Decision Exercises for the Factory Workload

### Exercise 1 — 600 Devices, 10-Second Cadence

Should you create 600 separate measurements?

**Answer:** No. Use measurement/table `environment` with tag `device_id`. Separate by data shape or schema, never per device.

### Exercise 2 — Is `device_id` a Tag?

The system has 600 fixed devices, and dashboards routinely filter by `device_id`. Decision?

**Answer:** Making it a tag makes sense. On TSM, factor 600 values into series cardinality; on Core, `device_id` becomes part of the primary key and should be ordered by query priority.

### Exercise 3 — Per-Request Unique `request_id`

Should `request_id` be a tag in TSM?

**Answer:** Generally no. Cardinality grows roughly linearly with requests. Use a field or a dedicated trace/log store for ID lookups.

### Exercise 4 — Free-Form Event `message`

Should `message` be a tag?

**Answer:** No. Messages have high variance and are not stable grouping dimensions. Store as a string field.

### Exercise 5 — Bounded `event_type`

`event_type` only takes `threshold_crossed`, `disconnected`, `door_open`. Can it be a tag?

**Answer:** Yes, because its value set is tiny and frequently filtered. Still verify overall query patterns and tag counts.

### Exercise 6 — 5-Minute Rollup

A day has 600 devices and 288 five-minute windows. How many rollup points are produced if each device emits one point per window?

**Answer:** 600 × 288 = 172,800 points/day.

### Exercise 7 — Raw and Rollups with Different Retentions

Should they share one bucket/database?

**Answer:** Only if retention and access match. When retentions differ, split buckets in 2.x; split RPs in 1.x; split databases in Core 3 because retention binds at the database level.

### Exercise 8 — Existing InfluxQL and Kapacitor Stack

Should you jump straight to Core?

**Answer:** No. Inventory dependencies and evaluate query/alert rewrite costs first. Stay on 1.x if justified or run a structured pilot toward Enterprise/Core depending on requirements.

### Exercise 9 — Team Relies on Flux Joins and Tasks

Which version minimizes disruption?

**Answer:** InfluxDB OSS 2.x continues supporting Flux workloads. Migrating to v3 requires rewriting Flux pipelines into SQL/InfluxQL or compatible processing pipelines and testing thoroughly.

### Exercise 10 — Production Requires HA

Does single-node Core suffice?

**Answer:** No—single-node Core alone does not satisfy HA/multi-node requirements. Evaluate InfluxDB 3 Enterprise or a managed service.

### Exercise 11 — Core Table with Many Divergent Fields

A table has 450 columns, many rarely populated. What is the risk?

**Answer:** Wide, sparse schemas add resource and query overhead, and Core enforces per-version column limits. Split divergent field groups by schema/cadence.

### Exercise 12 — Tag Ordering in Core

Queries routinely filter `site` before `device_id`. What should you do?

**Answer:** Place `site` before `device_id` in the very first write. Core fixes physical column order on initial write and cannot reorder existing columns later.

### Exercise 13 — Retaining Events 400 Days and Raw 30 Days

How should Core organize this?

**Answer:** Use separate databases for raw and events, each configured with its matching retention. Factor this against Core's database limit.

### Exercise 14 — Switching APIs Without Migrating Logic

A v2 client successfully writes into Core. Does that mean Flux dashboards work unchanged?

**Answer:** No. Write API compatibility never guarantees query language, retention, task, or operational compatibility.

### Exercise 15 — Final Version Selection

A new plant requires HA, SQL, long historical queries, and commercial support. What do you choose?

**Answer:** Evaluate InfluxDB 3 Enterprise or an appropriate managed offering. Single-node Core fits edge/non-critical workloads, not HA production requirements.

## 14. Pre-Lockdown Checklist for Schema and Version

### Schema

- [ ] Every measurement/table represents one consistent data structure.
- [ ] Tags hold only metadata used for filtering/grouping or source identity.
- [ ] Fields hold measured values and varying data.
- [ ] No unbounded free-form tag values like messages, hashes, or request IDs unless justified.
- [ ] Field types and units are standardized.
- [ ] Timestamps reflect event time and use UTC.
- [ ] No per-device measurement/table proliferation.
- [ ] Events and rollups separated where cadence/retention/schema differ.
- [ ] For TSM, series cardinality is estimated and measured.
- [ ] For Core, tag order, primary key, wide/sparse schemas, and column limits are verified.

### Version and Edition

- [ ] HA, replica, RPO, and RTO requirements defined.
- [ ] Query language selected around existing dependencies.
- [ ] Version-specific retention semantics verified.
- [ ] OSS 2.x distinguished from Cloud TSM.
- [ ] Single-node Core distinguished from Enterprise/managed.
- [ ] Database/table/column limits verified for exact edition/version.
- [ ] Backup, restore, upgrade, and rollback paths defined.

### Operations

- [ ] Ingest rate, bursts, query latency, and bytes/point measured.
- [ ] Retentions assigned for raw, events, and rollups.
- [ ] Buffers, WAL, disk/object storage, and headroom sized.
- [ ] Telegraf schema/serializer configured deterministically.
- [ ] Alerts configured for write errors, dropped metrics, buffers, storage, and query latency.
- [ ] Restore drill completed.
- [ ] Dashboards/alerts verified post-migration.
- [ ] Manifest maintained for pre/post-cutover reconciliation.

## 15. Technical Conclusion

No single schema fits every InfluxDB generation optimally. In TSM 1.x/2.x, tag indexes accelerate dimensional filters while high series cardinality drives up RAM and operational costs. In Core 3, high cardinality scales better, yet tag sets form the primary key; leading column order, tag counts, schema width, and sparsity still matter deeply.

Pick the version matching workload and operational constraints:

- Stay on 1.x where legacy systems have clear justification and mature operations.
- Use OSS 2.x when buckets/tokens/Flux are required and TSM handles the workload.
- Use Core 3 for edge, non-critical, or single-node workloads.
- Use Enterprise/managed when production demands HA, multi-node, replicas, historical compaction, or commercial support.

For the factory workload, three schemas—`environment`, `device_event`, and `environment_5m`—establish crisp boundaries across measurements, events, and rollups. Split raw/events/rollups by retention and access rules. Then measure cardinality, ingest, query latency, and storage costs on representative data before locking deployment.

## 16. Official References

- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
- [InfluxDB 1.x — Retention policies](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
- [InfluxDB OSS 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB OSS 2.x — Query with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [InfluxDB OSS 2.x — Query with InfluxQL and DBRP mapping](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).
- [InfluxDB 3 — Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [InfluxDB 3 Core — Get started and data model](https://docs.influxdata.com/influxdb3/core/get-started/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Manage databases and retention](https://docs.influxdata.com/influxdb3/core/admin/databases/).
- [InfluxDB 3 Core — Query with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- [InfluxDB 3 Core — Query with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/influxql/).

**Takeaway:** Start from operational and analytical queries before choosing tags/fields, measurements/tables, retention, and versions. Good schemas lower query, ingest, and migration costs. Edition choices must match HA, historical query, support, and budget realities; API compatibility alone never implies full schema and application compatibility.
