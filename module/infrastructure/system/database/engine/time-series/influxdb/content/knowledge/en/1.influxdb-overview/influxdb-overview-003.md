# Role of InfluxDB in Monitoring, IoT, and Event Analytics

> **Chapter:** InfluxDB Overview  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Objective:** Understand why InfluxDB fits metrics, sensor data, and certain event workloads; know how to design data points with `tags`, `fields`, and `timestamp`, and choose the right collection, query, retention, and alerting approach for the **actual InfluxDB version**.

## 1. The Problem InfluxDB Solves

Imagine a system of 1,000 servers, each reporting CPU, memory, and latency every 10 seconds. Even counting **one multi-field point per server per sample**, the system produces `1,000 × 6 × 60 × 24 = 8,640,000` points/day, or roughly **259.2 million points in 30 days**. If each point carries three fields, that equals about 25.92 million field values per day—before even counting sensors, application services, or events.

Such data arrives continuously over time, is typically appended rather than historically updated, requires **time-range** queries, and needs aggregation by minute, hour, or day. Operators ask: "What is each host's average CPU over the last 5 minutes?", "Which device temperatures crossed the threshold?", "When did payment errors start spiking?". These are the workloads a time-series database (*TSDB*) is optimized to serve.

**InfluxDB** acts as the storage and query layer for timestamped data: accepting data points, organizing them by timestamp and grouping attributes, and serving results to dashboards, trend analytics, or alerting systems. Depending on the product generation, InfluxDB uses different models and query engines; the name "InfluxDB" does not mean all commands or APIs behave identically across 1.x, 2.x, and 3.x.

### What Does InfluxDB Do Well, and What Does It Not Replace?

| Need | Suitable Role for InfluxDB | Boundaries to Remember |
| --- | --- | --- |
| Infrastructure / app monitoring | Store CPU, RAM, error rates, latency, request counts over time; build graphs and troubleshoot incidents | Collection, visualization, and notification delivery often rely on dedicated components like Telegraf, Grafana, or version-specific alerting mechanisms |
| IoT and industrial | Record temperature, pressure, power, and sensor status with `device_id` and measurement timestamps | Disconnected devices, duplicate messages, clock skew, and late data must be handled at the collection layer |
| Structured event analytics | Count errors, state transitions, and alert triggers over time and by group | Should not be used as an arbitrary text log store or sole event ledger requiring replayability, strict ordering, and absolute event identity |
| Trend reporting | Compute averages, maxima, percentiles, and occurrence counts over time windows | Multi-month/year reporting depends on retention policies, rollups, and query limits of the deployed **edition** |

InfluxDB complements relational databases (business records), logging systems (detailed log messages), queues/event streams such as MQTT or Kafka (transport and replay), and visualization tools. For instance, an order and its canonical payment state belong in a transactional database; InfluxDB can store *failed payments per minute* to detect anomalies.

## 2. Where Does InfluxDB Sit in the Architecture?

```mermaid
flowchart LR
    A[Servers / applications] --> B[Telegraf or collectors]
    C[IoT sensors] --> D[MQTT broker / gateway]
    D --> B
    E[Business events] --> F[App / processing pipeline]
    F --> B
    B --> G[InfluxDB: ingest and store time series]
    G --> H[Dashboards / charts]
    G --> I[Queries, statistics, anomaly detection]
    I --> J[Alert evaluator / notifications]
    G --> K[Retention / aggregation / export]
```

The diagram shows **logical roles**; not every system must route through Telegraf: applications can write directly via client libraries or HTTP APIs, while an MQTT broker needs a consumer or gateway to convert payloads into InfluxDB points. A dashboard typically queries InfluxDB, though InfluxDB itself does not always include a complete dashboard UI and notification dispatcher.

1. **Collection:** agents running near data sources sample via OS plugins, HTTP, Prometheus, or MQTT; apps can push events directly. Determine sampling cadence and point-loss tolerance during network outages.
2. **Normalization:** standardize measurement/table names, units, tags, field types, and timestamps. Distinguish *when an event occurred* from *when the server received it*.
3. **Ingestion:** data is typically sent via **line protocol**; batching and compression reduce overhead. Endpoints and tokens must match the InfluxDB generation.
4. **Storage and querying:** choose raw retention length, *downsampling* strategy, and needed aggregations; filter by time and tags before processing large sets.
5. **Consumption:** dashboards, alerting tools, and analytics apps execute queries. Detection rules must also handle **absent new points** so silence is not mistaken for healthy operation.

## 3. From Messages to Time Series: Measurement, Tags, Fields, and Timestamp

In line protocol, a point has the form:

```text
<measurement>,<tag_key>=<tag_value> <field_key>=<field_value> <timestamp>
```

Illustrative examples (fixed Unix **nanosecond** timestamps for reading comprehension, not current wall-clock time):

```text
device_telemetry,site=hn01,device_id=pump07 temperature_c=38.7,pressure_bar=3.2,battery_pct=87i,alarm=false 1735689600000000000
http_request,service=checkout,region=ap_southeast_1 status_code=503i,latency_ms=218.4 1735689600000000000
device_event,site=hn01,device_id=pump07,event_type=overheat severity=2i,event_id="evt-001",message="Temperature exceeded threshold" 1735689600000000000
```

| Component | Example | Purpose | Common Pitfalls |
| --- | --- | --- | --- |
| **Measurement** (1.x/2.x); typically maps to **table** in 3.x | `device_telemetry`, `http_request` | Groups observations with shared semantics | Mixing metrics of unrelated units and structures into a hard-to-query bucket |
| **Tag** | `site=hn01`, `service=checkout` | String labels for dimensional filtering/grouping | Putting unique `request_id`, `event_id`, or `user_id` into tags in 1.x/2.x, causing series explosion |
| **Field** | `temperature_c=38.7`, `status_code=503i` | Observed values for computation/aggregation; numeric, boolean, or string | Storing numbers as strings, breaking `AVG`, `MAX`, or numeric comparisons |
| **Timestamp** | `1735689600000000000` | Time attached to observation; defaults to ingest time if omitted | Confusing seconds with nanoseconds; using ingest time instead of sensor measurement time |

Notation must be read accurately: `87i` and `503i` are integers, `38.7` is a float, `false` is a boolean, and string fields must be double-quoted. Tags are always strings and are not quoted like field values. Displayed time follows the dashboard's time zone; in distributed systems, write standard UTC timestamps and convert time zones at presentation.

### Tags and Series Set Size

In InfluxDB 1.x/2.x, a **series** is defined primarily by measurement and tag combinations; adding tags with massive unique value counts inflates *series cardinality*, impacting index cost and performance. For example, `region` (a few values) makes a good tag; `request_id` changing per request does not fit normal metrics tags. `device_id` can be a tag if querying "one device over time" is a real requirement, provided you estimate device counts and tag combinations. Do not mechanically multiply all possible tag values if many combinations never occur.

In InfluxDB 3, the storage and query engine changed, so 1.x/2.x index limits should not be applied blindly. Still, query dimensions, distinct value counts, data density, and column counts affect speed, memory, and cost. The practical rule remains: **create tags only for filtering, grouping, and routing; use fields for measured values or granular identifiers not needed as query dimensions**.

### Timestamps, Duplicates, and Independent Events

In 1.x/2.x, writing duplicate **measurement + tag set + timestamp** merges fields, and colliding field names take the newer value. Consequently, two distinct events arriving within the same second whose timestamps are truncated do not automatically remain two separate records. Use appropriate time precision and design dedicated IDs or a separate source event store when complete counting, replay, and auditing are required. Never shove `event_id` into a tag solely to work around timestamp collisions without evaluating cardinality impact.

For IoT, distinguish three cases: **late-arriving** points carrying original timestamps, **duplicate** points from retries, and **missing-point** intervals when devices drop offline. Never interpolate gaps to `0` when `0` is a valid physical reading. If sources cannot supply reliable timestamps, document that ingest time is being recorded and track source-to-destination lag separately.

## 4. Three Typical Deployment Scenarios

### 4.1. Infrastructure Monitoring and SRE

Each service emits request counts, error counts, and latency; each host exports CPU, RAM, disk, and network. Telegraf or another collector gathers metrics, InfluxDB stores series by `host`, `service`, and `region`, and dashboards plot per-minute charts. When 5xx error rates exceed targets over a sustained window, an alert evaluator pages on-call engineers.

**Operational questions:** "Over the last 15 minutes, which hosts had CPU > 85% for at least 5 minutes?", "In which region did `checkout` 5xx errors rise?", "How did p95 latency change after a deploy?". Reliable answers require proper aggregation semantics: CPU is a gauge that can be averaged per window; cumulative counters must be converted to rates and handle process restarts; p95 latency cannot be derived by averaging per-host p95 values without weights or underlying distributions.

**InfluxDB's value:** high-resolution recent history to isolate incidents and aggregated long-term trends for capacity planning. Metrics tell **what** is abnormal; logs and traces are usually needed to explain **why**.

### 4.2. IoT, Factories, and Edge Devices

Pump sensors emit temperature, pressure, and battery status over MQTT. Gateways normalize units, attach `device_id`, `site`, and measurement timestamp, and convert to line protocol to write to InfluxDB. Operators monitor per-device temperatures against normal ranges and receive alerts on breaches. During failure analysis, pressure and temperature can be compared across the same time span.

**Pain points:** flaky connectivity causing gaps and post-reconnect bursts; skewed sensor clocks; large numbers of devices or labels; duplicate event messages due to QoS or retries. Gateways should provide buffering and bounded retry policies, validate units and timestamp quality, and record delivery lag. High-frequency raw retention is typically shorter than hourly rollups.

**Example questions:** "At `site=hn01`, which devices had `MAX(temperature_c) > 80` over 5 minutes?", "How much energy was consumed each hour?", "Which devices sent no points for over 2 minutes?". The last question checks **data absence**, which is not equivalent to querying `temperature_c = 0`.

### 4.3. Structured Event Analytics

An e-commerce application emits `payment_failed`, `payment_succeeded`, or `retry_started` events. InfluxDB analyzes event counts per minute, service, and region for dashboards and spike detection. Metrics like "failed payments per minute" are classic time series; detailed payloads, transaction ordering, and legal audit histories belong in an appropriate source-of-truth system.

If events may arrive twice, explicitly decide whether to count **deliveries** or **unique events**, deduplicating upstream if needed. Also record `event_time` rather than defaulting to system ingest time; if data arrives late, recent-window query results can shift retroactively. Distinguish **event analytics** (time-based statistics) from **event sourcing** (storing an immutable event log to reconstruct state), as their requirements differ.

## 5. Choosing the Right InfluxDB Generation and Query Language

| Characteristic | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Data namespace | `database` + `retention policy` | `organization` + `bucket` (buckets carry retention policies) | `database`, containing tables |
| Primary query language | **InfluxQL** | **Flux**; InfluxQL usable via DBRP/compatibility mapping | **SQL** (DataFusion) and **InfluxQL**; **Flux is not supported** |
| Typical write API | `POST /write?db=...` | `POST /api/v2/write?org=...&bucket=...` | Native `POST /api/v3/write_lp?db=...`; v1/v2 write compatibility APIs available |
| Telegraf pipeline | `[[outputs.influxdb]]` | `[[outputs.influxdb_v2]]` | `[[outputs.influxdb_v3]]` with Telegraf **1.38+**; v1/v2 outputs usable via compatibility API |
| Data retention | Database retention policy | Bucket retention | Database-level retention, infinite by default unless set; policies and mutability depend on edition/version |
| Common alerting setup | External tools or Kapacitor in the TICK stack | Checks, notification rules/endpoints, and Flux tasks | Processing engine/plugins or external alerting depending on deployment; **do not reuse 2.x check/task configs verbatim** |

**Important note on InfluxDB 3 Core:** product documentation describes a **per-query time-range limit of roughly 72 hours**, even when querying a historical slice. This is a query limit, **not** a default 72-hour data deletion policy. If you need direct analysis over multi-week/month windows, check edition limits and design rollups or an alternate analytical path; do not assume `retention = 30d` lets a single SQL query scan 30 days on Core.

### Same Question, Three Different Syntaxes

Suppose Telegraf has collected measurement/table `cpu`, tag `cpu=cpu-total`, tag `host`, and float field `usage_idle` (idle CPU percentage). We want per-minute average idle CPU over the last 15 minutes:

**InfluxDB 1.x — InfluxQL** (executed against the selected database):

```sql
SELECT MEAN("usage_idle") AS "mean_idle"
FROM "cpu"
WHERE time > now() - 15m AND "cpu" = 'cpu-total'
GROUP BY time(1m), "host" fill(null)
```

**InfluxDB 2.x — Flux** (example bucket `ops_raw`):

```flux
from(bucket: "ops_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> filter(fn: (r) => r.cpu == "cpu-total")
  |> group(columns: ["host"])
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "mean_idle")
```

**InfluxDB 3 Core — SQL** (executed against the selected database):

```sql
SELECT
  DATE_BIN(INTERVAL '1 minute', time,
           '1970-01-01T00:00:00Z'::TIMESTAMP) AS minute_start,
  host,
  AVG(usage_idle) AS mean_idle
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
  AND cpu = 'cpu-total'
GROUP BY 1, host
ORDER BY minute_start DESC;
```

All three examples share the same goal, yet **their syntaxes cannot be interchanged**. In SQL v3, `time` is the timestamp column and `host`, `cpu` are tag columns; in Flux v2, `_measurement`, `_field`, and `_value` belong to the Flux query model. These averages return `usage_idle`; to get busy CPU, compute `100 - mean_idle` and verify the source metric definition. Minutes without samples should be represented as missing data, not coerced to 0%.

## 6. Mini Lab: From Telegraf to Querying on InfluxDB 3 Core

This example **applies only to InfluxDB 3 Core** running at `http://localhost:8181`, with a generated token, the `influxdb3` CLI, and **Telegraf 1.38 or later**. InfluxDB 1.x/2.x users should use the matching configurations from the table above rather than copying the v3 output plugin. The commands below use **PowerShell**, and the token environment variable persists only for the current terminal session.

### Step 1 — Create a Database with Retention

```powershell
$env:INFLUXDB3_AUTH_TOKEN = '<ISSUED_TOKEN>'
$env:INFLUX_TOKEN = $env:INFLUXDB3_AUTH_TOKEN
influxdb3 create database --retention-period 30d ops_demo
```

Database creation only needs to run once. The example sets a **30-day** retention to manage data lifecycle; even with longer retention, keep Core's query range limit in mind. Never store real tokens in docs or Git.

### Step 2 — Configure an Input and an Output

Example `telegraf.conf`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ops_demo"
```

`inputs.cpu` samples CPU metrics every 10 seconds; `outputs.influxdb_v3` writes to database `ops_demo` over the native v3 API. Telegraf adds source tags like `host` and, for total CPU, `cpu=cpu-total`. Verify input collection before writing with:

```powershell
telegraf --config .\telegraf.conf --test
```

`--test` prints collected metrics to validate config and **does not continuously write** to the output. Once you see measurement `cpu` and fields like `usage_idle`, run the agent normally:

```powershell
telegraf --config .\telegraf.conf
```

For IoT workloads, you can replace or add an MQTT input; the example below **assumes devices already publish InfluxDB line protocol payloads** to topics, not arbitrary JSON:

```toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://broker.internal:1883"]
  topics = ["sensors/+/metrics"]
  data_format = "influx"
```

A valid payload on topic `sensors/pump07/metrics` is:

```text
device_telemetry,site=hn01,device_id=pump07 temperature_c=38.7,pressure_bar=3.2
```

Because the payload omits a timestamp, InfluxDB assigns the ingest/write time; in systems needing true sensor measurement times, gateways should include timestamps and specify matching precision. `broker.internal` is illustrative; replace it with your real MQTT broker along with appropriate auth/TLS settings.

### Step 3 — Read Data Back

Once Telegraf has written at least a few samples, query via **InfluxDB 3 Core** SQL:

```powershell
influxdb3 query --database ops_demo "SELECT time, host, cpu, usage_idle FROM cpu WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 10"
```

Another query retrieving **per-minute average busy CPU percentage by host**:

```sql
SELECT
  DATE_BIN(INTERVAL '1 minute', time,
           '1970-01-01T00:00:00Z'::TIMESTAMP) AS minute_start,
  host,
  100.0 - AVG(usage_idle) AS cpu_used_pct
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
  AND cpu = 'cpu-total'
GROUP BY 1, host
ORDER BY minute_start DESC;
```

To check abnormal temperatures—only once table `device_telemetry` actually exists—you can run on the same database:

```sql
SELECT device_id, MAX(temperature_c) AS max_temp_c
FROM device_telemetry
WHERE time >= now() - INTERVAL '5 minutes'
GROUP BY device_id
HAVING MAX(temperature_c) > 80;
```

Query results serve as **input to alerting logic**; they do not automatically send emails or pages. You need a periodic query runner, alert state storage, and a notification output. Without sensor data, the last query has nothing to return; the CPU portion can be practiced independently.

### If Your System Runs InfluxDB 2.x

Replace only the output section with the v2 plugin and values configured in **InfluxDB OSS 2.x**:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "demo-org"
  bucket = "ops_raw"
```

Query using **Flux** from section 5; do not point `influxdb3 query` or native v3 endpoints at a 2.x server. InfluxDB 1.x uses `outputs.influxdb`, database/retention policy, and InfluxQL. Having v1/v2 write compatibility APIs on **InfluxDB 3 Core** does **not** turn it into an InfluxDB 1.x/2.x server for query languages or operational features.

## 7. Data Retention, Downsampling, and Operational Cost

A practical architecture usually tiers resolution:

| Data Tier | Illustration | Purpose | Decision Points |
| --- | --- | --- | --- |
| Raw | 10-second samples for 7–30 days | Detailed incident investigation, rapid change detection | Ingest volume, write cost, retention |
| 1-minute rollup | Mean, max, sample count per minute for several months | Monitoring dashboards and shift/day comparisons | Retain `count`/`max` when needed; averages hide spikes |
| 1-hour/day rollup | Sums, quality stats, properly computed percentiles | Capacity forecasting and long-term reporting | Accuracy and edition-specific query range limits |

With 1,000 hosts sampling every 10 seconds, raw generates about **8.64 million points/day**. Storing one rollup point per minute per host yields about **1.44 million/day**, a 6x reduction in point count (though not a guaranteed 6x reduction in byte size due to field layout, indexing, and compression). Keeping both raw and rollups increases total storage; cost calculations must include field width, series count, compaction, and headroom.

In **1.x**, retention policies and periodic aggregation mechanisms match the version used; in **2.x**, bucket retention and Flux tasks or external pipelines generate aggregates; in **3 Core**, choose database retention and processing paths suited to Core's query limits, potentially aggregating upstream before write or in another system. Never copy a 1.x retention command to 3.x. Notably, 3 Core docs use `none` for infinite retention; never assume `0d` means forever as in older versions.

### Operational Checklist Tied to System Goals

1. **Measure accurately:** define metrics, units, time zone, numeric types, source timestamps, cadence, retry counts, and validity criteria.
2. **Control cardinality:** list planned tags, count actual values; avoid request/event IDs as query dimensions for metrics unless explicitly required.
3. **Monitor the ingest path:** points sent/received, HTTP 4xx/5xx errors, batch retries, full queues/buffers, data lag, and host clocks; verify token permissions, TLS, endpoints, and bucket/database names.
4. **Constrain heavy queries:** always filter time ranges and relevant groups, avoid unbounded raw queries on dashboards, and match resolution to the displayed window.
5. **Stateful alerting:** thresholds, sustained durations, deduplication, recovery, missing data, and recipients; define silent-device handling explicitly.
6. **Lifecycle governance:** retention, rollups, backup/restore, least-privilege access, and edition/version upgrade plans; verify historical queryability before committing to reporting SLAs.

### Alert Design: Avoiding Noisy Instantaneous Thresholds

Suppose a pump sensor has an 80°C high-temperature threshold and samples every 10 seconds. A sound operational rule might transition to **ALERT** only if temperature stays above 80°C over at least a 2-minute window, and transition back to **OK** only after staying below 75°C long enough (hysteresis). In parallel, a **NO_DATA** rule fires if no new sample arrives for over 2 minutes. These three rules require **stateful processing logic**; a single SQL query `MAX(temp) > 80` does not constitute a complete alert.

On **InfluxDB OSS 2.x**, checks → notification rules → notification endpoints provide a built-in workflow; on **1.x**, Kapacitor or an external alert engine can be used; on **InfluxDB 3 Core**, check processing/plugin capabilities in the running edition or integrate external alerting systems. Grafana/Alertmanager is a valid architectural option, provided datasources, periodic evaluation, and notification channels are configured end-to-end.

## 8. Diagnosing "Missing" Data or Wrong Numbers

| Symptom | Common Cause | Concrete Check |
| --- | --- | --- |
| Telegraf appears to run, no points appear | Running `--test` only; misconfigured output; insufficient token permissions; wrong bucket/database | Run agent normally, inspect output logs, verify URL/token/org/bucket or database per version |
| Data appears in "1970" or far future | Wrong timestamp unit: s, ms, µs, ns | Compare raw timestamp digits against the write API's precision parameter |
| Event count lower than received messages | Colliding points on measurement + tags + timestamp; upstream deduplication; late arrivals | Inspect timestamp/ID generation, precision, retry path; verify canonical event source |
| Dashboard shows 0 when devices go offline | Interpolating gaps as 0, missing NO_DATA alert | Treat null/absence properly; track last-seen timestamp per device |
| Queries slow and resource-heavy | Overly wide time span, high tag cardinality, too many fields/columns, missing rollups | Narrow time range, inspect tag distribution, query appropriate aggregated data |
| 30-day retention set, yet 3 Core cannot query 30 days at once | Confusing retention with **query time-range limit** | Check docs for running edition, split analytical/rollup strategy, or pick an edition meeting requirements |

## 9. Self-Assessment Scenario

A factory has **2,000 devices**, each emitting temperature and pressure every **5 seconds** over MQTT. Raw data must be retained for **14 days**; dashboards must display **hourly trends over 6 months**; alerts must fire on sustained high temperature and silent devices. Operations wants to use InfluxDB 3 Core.

Design a solution by answering:

1. What should the measurement/table be named? Which tags (`site`, `device_id`, `type`...), which fields (`temperature_c`, `pressure_bar`...), and how should timestamps be determined?
2. How many **raw points/day** are produced if one point holds both fields? The system generates roughly `2,000 × (60/5) × 60 × 24 = 34,560,000` points/day, excluding events, retries, and auxiliary data. How much data needs buffering during MQTT outages?
3. With Telegraf, which input handles MQTT? For InfluxDB 3 Core, which output plugin, minimum Telegraf version, and token management approach should be used?
4. Is keeping only 14 days of raw data sufficient for a 6-month dashboard? If hourly rollups are needed, which statistics must each hour retain so spikes are not lost? How does InfluxDB 3 Core's query time-range limit affect the 6-month reporting design?
5. How do the rules for "sustained high temperature" and "lost signal" differ? How do you prevent alert storms when consecutive points exceed the threshold?

A passing design must clearly present **the data flow, point schema, relative capacity math, retention, long-term query path, and alerting system**. Without answering these points, choosing InfluxDB solely because it stores timestamped samples is insufficient.

## 10. Official Documentation for Version Lookup

- [InfluxDB OSS v1: line protocol and writing points](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — syntax and duplicate point handling.
- [InfluxDB OSS v2: line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) and [querying data v2](https://docs.influxdata.com/influxdb/v2/get-started/query/) — tags/fields/timestamp, Flux, and conditional InfluxQL.
- [InfluxDB OSS v2: monitor and alert](https://docs.influxdata.com/influxdb/v2/monitor-alert/) — checks, notification rules, and notification endpoints.
- [InfluxDB 3 Core: write APIs and endpoint selection](https://docs.influxdata.com/influxdb3/core/write-data/) — native v3 and v1/v2 compatibility APIs, precision levels.
- [InfluxDB 3 Core: SQL and InfluxQL queries](https://docs.influxdata.com/influxdb3/core/get-started/query/) — Flux not supported, plus Core query range limits.
- [InfluxDB 3 Core: Telegraf `influxdb_v3`](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) — Telegraf 1.38+ requirement and output examples.
- [InfluxDB 3 Core: data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — data lifecycle vs. query scope.

**Practical takeaway:** InfluxDB is built to organize, store, and query *time-based observations*. Real-world effectiveness depends on point quality, collection pipelines, tag/field and timestamp choices, retention/rollups, alerting processors, and **exact syntax for the deployed version**.
