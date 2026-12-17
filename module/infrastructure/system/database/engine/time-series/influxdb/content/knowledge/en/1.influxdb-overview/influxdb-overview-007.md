# Prerequisites and Learning Path from Data Modeling to Operations

> **Scope:** InfluxDB Overview in module **DATABASE_ENGINE_TIME_SERIES_INFLUXDB**. This lesson covers how to organize and query time-series data for metrics, sensors, and events; distinguish InfluxDB generations and query languages; practice collection with Telegraf; and manage retention, alerting, and operational tuning.

## 1. Competencies to Achieve

After this lesson, learners should be able to demonstrate six verifiable skills:

1. **Design data points:** understand measurement/table, tags, fields, and timestamp; express a reading in line protocol with accurate data types and time precision.
2. **Identify the version:** determine whether you are running InfluxDB 1.x, OSS 2.x, or InfluxDB 3 Core/Enterprise; use the corresponding InfluxQL, Flux, or SQL.
3. **Collect and read back:** write data from a sample source or Telegraf, and query back the expected measurements, labels, units, and timestamps.
4. **Perform time analysis:** filter by time range and tags, retrieve latest values, compute windowed mean/max, and recognize intervals with missing data.
5. **Manage data lifecycle:** specify retention for raw and aggregated data, historical query limits, and backup/restore requirements.
6. **Operate reliably:** spot write errors, data loss, ingest/query lag, noisy alerts, permission issues, and diagnose layer by layer.

End-to-end learning flow:

~~~mermaid
flowchart LR
    A["Sources: metrics, sensors, events"] --> B["Collection: Telegraf/SDK"]
    B --> C["Normalize measurement, tags, fields, time"]
    C --> D["Write API + auth"]
    D --> E["Storage / retention / downsampling"]
    E --> F["Queries: InfluxQL / Flux / SQL"]
    F --> G["Dashboards + alerts"]
    G --> H["Monitoring, tuning, recovery"]
    H -. "design feedback" .-> C
~~~

**Learning principle:** progress from one small real measurement to a complete pipeline. Every stage has a verifiable read-back check; a single successful write command does not guarantee dashboards will work.

## 2. Foundational Knowledge Before Using InfluxDB

### 2.1. What Is Time-Series Data?

A measurement typically answers four questions: **what was measured**, **at which source**, **what value**, and **when**. For example, sensor th-07 at station hn-01 reads 26.7 °C temperature and 74.2% humidity at 10:00 UTC. Time-series systems continuously ingest new readings, retain history, and query over time intervals—unlike transactional tables storing only the "latest state."

Master these concepts: Unix timestamps, UTC storage vs. display time zones, sampling schedules, 1-minute/5-minute windows, device clock drift, duplicate points, late arrivals, missing samples, min/max/mean, rate of change, and percentiles.

| Signal Type | Example | Appropriate Processing |
| --- | --- | --- |
| **Gauge** | Temperature 26.7 °C, RAM used 63% | Min/max/mean over time windows. |
| **Counter** | Total HTTP requests since startup: 125,000 | Compute delta or rate; account for counter resets. |
| **Event** | Device disconnected, door opened, deployment succeeded | Store timestamp, type, and context; do not mechanically average an event stream. |

For example, a counter dropping from 9,980 to 12 after a restart **does not** mean "minus 9,968 requests"; it likely reflects a counter reset. Similarly, an absent temperature sample must be distinguished from a temperature reading of 0.

### 2.2. Minimum System Prerequisites

Learners should be able to read TOML and JSON; understand HTTP methods, URLs, headers, tokens, and status codes; work with CLIs and logs; and distinguish ports, HTTPS/TLS, and DNS. Basic SQL (SELECT/WHERE/GROUP BY) helps with InfluxQL and InfluxDB 3; understanding pipelines and functions helps with Flux in 2.x. You do not need a massive monitoring stack to start: one InfluxDB server of a known version, a sample source, a compatible Telegraf agent, and a query tool are enough.

## 3. Data Model: Learn Before Designing the Agent

Example data point in **InfluxDB line protocol**:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2,battery_v=3.81,healthy=true 1704067200000000000
~~~

This timestamp represents **2024-01-01T00:00:00Z** when interpreted as **nanoseconds**. It is a syntax illustration, not a timestamp to use in live labs with short retention.

| Component | Example Value | Meaning |
| --- | --- | --- |
| **Measurement** (table in InfluxDB 3) | weather | Groups measurements sharing semantics and schema. |
| **Tag** | site=hn-01, sensor=th-07 | String labels identifying source/context, commonly used for filtering and grouping. |
| **Field** | temperature_c=26.7, humidity_pct=74.2, battery_v=3.81, healthy=true | Measured values: float, integer, string, or boolean. |
| **Timestamp** | 1704067200000000000 | Observation time; not implicitly when a user opens a dashboard. |

Before the first space sits the measurement and tag set; between the first and second spaces sits the field set; the trailing part is an optional timestamp. One point can carry multiple fields. **12i** is an integer, **12.0** is a float, and **true** is a boolean; string field values require double quotes, e.g., state="open". Measurements and tags are not quoted; special characters such as spaces, commas, and equals signs must be escaped per line protocol rules.

When writing identical measurement, tag set, and timestamp, review your version's field merge/overwrite rules and never assume "re-sending creates an independent event." Choosing an identifier for events differs from choosing keys for periodic sensor samples.

### 3.1. Rules for Choosing Tags vs. Fields

Ask: is this attribute relatively stable identifying context that users frequently filter or group by? If yes, a tag usually fits; if it is a measured number, changing status, or variable payload, choose a field.

| Attribute | Recommendation | Reason |
| --- | --- | --- |
| site, region, host, sensor_id | Tag if commonly filtered/grouped | Distinguishes measurement sources. |
| temperature_c, humidity_pct, cpu_usage | Field | Values needing statistics and varying over time. |
| random request_id, trace_id per request | Avoid mass use as tags, especially in 1.x/2.x | Tag combinations can grow explosively. |
| error_message, detailed payload | Field or dedicated log/event store | Long, constantly changing content rarely used to group chart lines. |
| event_type with few values | Can be a tag | Useful for filtering events by type when schema is standardized. |

**Cardinality** reflects the count of distinct identifying series. In the **TSM** engine of 1.x/2.x, measurement, tag set, and field keys affect the series/index count to manage; high cardinality strains memory and latency. InfluxDB 3 uses a different architecture with broader support for high cardinality, yet tables, columns, data/files, and queries still consume resources. Do not turn every randomly generated value into a tag simply because you are on 3.x.

**Lock down schema early:** include units in field names (temperature_c) and enforce consistent types. Sending temperature_c=26.7 (float) and later temperature_c="26.7" (string) can trigger type errors or schema conflicts. Never reuse the same name as both a tag and a field.

### 3.2. Precision and Time

Representing the same instant 2024-01-01T00:00:00Z:

| Precision | Unix Timestamp |
| --- | --- |
| s | 1704067200 |
| ms | 1704067200000 |
| ns | 1704067200000000000 |

Mismatched precision places points in wildly wrong dates/years or causes rejections. For **live demos**, omitting the timestamp lets the server apply ingest time; for **real sensors**, preserve source timestamps to reflect measurement time even across delayed networks. Standardize on UTC at storage/query layers and convert time zones at display. Define policies for late arrivals, clock drift, and missing-sample gaps.

### 3.3. Estimating Scale with Numbers

Assume **2,000 sensors**, each sending **one three-field point** every **10 seconds**:

~~~text
Points/sec  = 2,000 / 10                  = 200 points/s
Points/day  = 200 x 86,400                = 17,280,000 points/day
7 days      = 17,280,000 x 7              = 120,960,000 points
~~~

Three fields on one point do not mean three write requests. These figures only estimate **point count**: actual disk usage depends on tags, series count, compression, engine, retention, indexes, and backups. Benchmark throughput and footprint on representative workloads before production sizing.

## 4. Map of Versions and Query Languages

| Component | InfluxDB 1.x OSS/Enterprise | InfluxDB OSS 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Organization | **Database + retention policy** | **Organization + bucket** with retention | **Database + table**, database-level retention |
| Query | **InfluxQL**; Flux only in some 1.8+ builds when enabled | **Flux**, **InfluxQL** via DBRP compatibility | **SQL**, **InfluxQL**; **Flux is not supported** |
| Storage | TSM | TSM | 3rd-gen engine, Arrow/DataFusion and Parquet/object storage |
| Writing data | Line protocol via v1 API, Telegraf influxdb output | /api/v2/write API, Telegraf influxdb_v2 output | Native v3 and v1/v2 compatible write APIs; Telegraf influxdb_v3 output in newer versions |
| Default self-hosted port | 8086 | 8086 | 8181 |
| Alerting direction | Kapacitor/external systems common | Checks, Tasks, notification rules | Processing Engine/external systems per edition |

**Never infer version solely from port numbers.** Admins can change ports or expose compatibility APIs. Also distinguish InfluxDB OSS 2.x from Cloud (TSM), Cloud Serverless/Dedicated, 3 Cloud, 3 Core, and 3 Enterprise, as limits and features differ.

Choose the right learning track:

- Maintaining **1.x**: master databases, retention policies, InfluxQL, and existing integrations before considering migration.
- Using **OSS 2.x**: master organizations, buckets, tokens, Flux, DBRP mappings, and Tasks.
- Using **3 Core/Enterprise**: learn databases/tables, SQL, InfluxQL, the new storage architecture, and edition limits; do not carry over 2.x Flux Tasks verbatim.

## 5. Learning Sequence from Data Modeling to Operations

| Stage | Core Question | Hands-On Task | Exit Criteria |
| --- | --- | --- | --- |
| **0. Identify environment** | Which version, endpoint, and permissions are active? | Document version, URL, auth method; never record token values. | Connected and referencing the matching product docs. |
| **1. Design schema** | How are tags, fields, timestamps, and units chosen? | Design weather and three line protocol lines. | Can decode every point and spot precision/cardinality errors. |
| **2. Write and read** | How is write API success verified? | Send one point, query without aggregation. | Read back the exact newly written point. |
| **3. Time-series queries** | How to filter, group by 5 minutes, and handle gaps? | Run a query with time range, tag filter, mean/max. | Can explain returned windows and numbers. |
| **4. Continuous collection** | How do inputs, outputs, buffering, and retries behave? | Configure Telegraf for CPU or MQTT sending steadily. | New rows arrive automatically and sample loss conditions are understood. |
| **5. Retention management** | How long to keep raw, summaries, and backups? | Choose durations, downsampling, test historical query. | Separate retention, query limits, and backups cleanly. |
| **6. Alerting** | Anomaly conditions, missing data, noise reduction? | Design two alerts and simulate them. | Observe FIRING, RESOLVED, and actionable alert context. |
| **7. Operations** | Is the pipeline healthy, and which layer failed? | Build ops dashboard, simulate token/source loss, write runbook. | Identify root cause from evidence. |

Do not swap the schema and collection stages: an agent will happily run even when labels or timestamps are wrong, and fixing bad source data is far costlier than fixing a query.

## 6. Lab Connecting Line Protocol to Queries

The three branches below represent **separate environments**. Run only the example matching your actual version; standard SQL, Flux, and InfluxQL are not syntactically interchangeable.

### 6.1. Branch A — InfluxDB OSS 2.x

Assumptions: organization **training**, bucket **iot_raw**, a valid token, and server at http://localhost:8086. Set **INFLUX_TOKEN** in the lab environment; never copy live tokens into repos or logs. The command uses cURL in a Bash-style shell:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=iot_raw&precision=ns" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2,battery_v=3.81'
~~~

Omitting the timestamp lets the server attach write time. **HTTP 204** indicates acceptance; always **query to read back** to rule out writing to the wrong bucket, tag filter mismatches, or time-window offsets.

Example **Flux on OSS 2.x** computing 5-minute average temperature over the past hour:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "weather" and
    r._field == "temperature_c" and
    r.site == "hn-01" and
    r.sensor == "th-07"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_mean_5m")
~~~

**from** picks the bucket; **range** bounds time; **filter** selects measurement, field, and tags; **aggregateWindow** bins points and computes the mean. Flux outputs typically contain _time, _measurement, _field, and _value. **createEmpty: false** drops empty windows, so output presence does not prove continuous sensor reporting.

When suspecting a write succeeded but data isn't visible, inspect raw points first:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "weather")
  |> limit(n: 20)
~~~

After 15 minutes, the newly written point drops out of -15m. Write a fresh point or widen the range within active retention.

### 6.2. Branch B — InfluxDB 1.x

Assume 1.x **database iot** contains measurement weather with the same schema. **InfluxQL** 5-minute mean:

~~~sql
SELECT MEAN("temperature_c") AS "mean_c"
FROM "weather"
WHERE time >= now() - 1h AND "site" = 'hn-01'
GROUP BY time(5m), "sensor"
fill(none)
~~~

This is **InfluxQL**, neither standard SQL nor Flux. InfluxDB OSS 2.x also supports InfluxQL via compatibility APIs with a proper **DBRP mapping**; you cannot simply swap database for bucket and expect it to work. In 1.x, database and retention policy management are mandatory operational steps.

### 6.3. Branch C — InfluxDB 3 Core

Assume 3 Core runs at http://localhost:8181 with **INFLUXDB3_AUTH_TOKEN** set (admin token for creating databases). CLI commands to create a 30-day retention database, write a point, and read back:

~~~bash
influxdb3 create database --retention-period 30d iot_raw

influxdb3 write --database iot_raw \
  'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2,battery_v=3.81'

influxdb3 query --database iot_raw \
  "SELECT time, site, sensor, temperature_c
   FROM weather
   ORDER BY time DESC
   LIMIT 10"
~~~

In 3 Core, measurement weather is queried as table weather. Windowed SQL aggregation:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  sensor,
  AVG(temperature_c) AS mean_c
FROM weather
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn-01'
  AND sensor = 'th-07'
GROUP BY 1, site, sensor
ORDER BY window_start;
~~~

Run via CLI **influxdb3 query --database iot_raw** (defaults to SQL), or a compatible endpoint/query UI. 3 Core also offers **--language influxql** for InfluxQL compatibility; **Flux is not supported**.

**Important note on 3 Core:** per documentation, query time spans are typically bounded to **roughly 72 hours** under the default query file-count limit, even when older data is retained longer. **30-day retention does not mean arbitrary 30-day queries on 3 Core.** For long historical analysis, evaluate InfluxDB 3 Enterprise, Parquet readers, or supplementary architectures. Raising file scan limits can slow queries and risk OOM.

### 6.4. Self-Check Questions

1. Why are two points with identical timestamps but different sensor tags treated as distinct measurement sources?
2. Does a 5-minute mean accurately reflect a 2-second temperature spike? When should max be used?
3. If a sensor sends nothing for 20 minutes, what does a query dropping empty windows show? Which alert type must be added?
4. Why do port 8086 or endpoint /api/v2/write alone not prove a server is running OSS 2.x?

## 7. Continuous Collection with Telegraf

**Telegraf** is a plugin-driven agent: **inputs** collect metrics from CPU, RAM, MQTT, HTTP, and services; **processors/aggregators** transform them; **outputs** ship data. Running in practice requires at least one input and one output.

Example **Telegraf → InfluxDB OSS 2.x**, config file **telegraf.conf**:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "training"
  bucket = "iot_raw"
~~~

Set `INFLUX_TOKEN` in Telegraf's runtime environment and protect the token. Verify inputs first, then run a single write pass:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

**--test** collects and prints to stdout **without writing** to outputs. **--once** executes one full cycle including outputs, sending metrics to InfluxDB. For continuous operation, run **telegraf --config telegraf.conf** under a service manager. Verify with Flux (2.x):

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and r._field == "usage_idle"
  )
  |> limit(n: 20)
~~~

**When collecting into InfluxDB 3 Core:** with **Telegraf 1.38+**, the **influxdb_v3** output uses the native write API—swap only the output block while keeping the CPU input:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "iot_raw"
~~~

If using an older Telegraf, **influxdb_v2** output can write via 3 Core's compatibility API; set **organization = ""** and **bucket = "iot_raw"** as the v3 database name, rather than OSS 2.x's organization `training`.

When connecting real MQTT/sensors, define input payloads, timestamp assignment, sampling cadence, batching, retries, buffering, sample loss after network outages, and late-data ordering. If the input does not produce valid metrics yet, do not start by debugging SQL.

## 8. Retention, Aggregation, and Recovery

Set retention based on usage:

| Tier | Data | Resolution | Example Retention | Purpose |
| --- | --- | --- | --- | --- |
| raw | weather per reading | 10 seconds | 7 days | Investigating short-lived phenomena and checking sensors. |
| summary_5m | min/max/mean/count | 5 minutes | 90 days | Daily/weekly dashboards and reports. |
| summary_1h | min/max/sum/count | 1 hour | 1 year | Seasonal trends and long-term metrics. |

Version-specific governance:

1. **InfluxDB 1.x:** retention policies belong to databases; understand shards, durations, and management rules for your running version.
2. **InfluxDB OSS 2.x:** retention belongs to **buckets**; **Flux Tasks** or external pipelines can downsample into another bucket, while monitoring failed tasks, duplicate runs, and late arrivals.
3. **InfluxDB 3 Core:** retention is set on the **database** at creation; in Core, retention cannot be changed directly afterward, usually requiring a new database and data migration. Expired points may become unqueryable before physical deletion completes. Core's historical query limit is a **separate** concern from retention.

When aggregating, verify whether statistics remain mathematically composable. **An AVG of AVGs** is only accurate when sample weights are equal; store **sum/count** to compute weighted means. To catch sudden temperature spikes, retain **max**, not just mean. For events, consider separate history retention rather than purging alongside raw metrics.

**Retention is not backup.** Define backup destinations, RPO (maximum acceptable data loss), RTO (recovery time), restore permissions, test schedules, and read verification after restore. Commands/snapshots/backups differ across OSS, Cloud, Core, and Enterprise; consult docs for your exact edition before deploying.

## 9. Alerting: Both Threshold Breaches and Missing Data

Create at least **two** types of alerts:

| Signal | Illustrative Condition | Noise Reduction | Action |
| --- | --- | --- | --- |
| **High temperature** | max(temperature_c) over 5 minutes > 35 °C | Verify units; require 2 consecutive windows; recovery threshold lower than trigger (hysteresis). | Inspect raw data and equipment safety. |
| **Silence / dropped samples** | No new points from critical sensors for > 3 expected intervals | Account for jitter, maintenance windows, and valid source pauses. | Check agent, network, token, write errors, and device. |

Thresholds are illustrative and must be tuned per device. With 10s/sample sensors, 3 intervals equal roughly 30 seconds before jitter. Missing-data alerts must never depend on aggregate results with **createEmpty: false**, since dropping empty windows hides silence.

In **OSS 2.x**, the common flow is **Check → status in _monitoring → Notification Rule → Notification Endpoint**, or custom checks/Flux Tasks. On 1.x, Kapacitor or external systems are common; on 3.x, use the Processing Engine or external alerting depending on edition. Never assume the OSS 2.x alerting UI exists identically in 3 Core.

A solid operational alert includes: clear name, affected source, query and window, trigger and recovery thresholds, no-data handling, severity, anti-flap dampening, endpoint, linked dashboard, owner, and runbook. Verify both **FIRING** and **RESOLVED** transitions in a lab environment.

## 10. Observability and Operational Tuning

| Category | Metrics to Track | Diagnostic Questions |
| --- | --- | --- |
| **Ingestion** | Points/s, write errors, retries, lag from event timestamp to queryable visibility | Did input stop, buffer fill, token expire, or server reject? |
| **Query** | p50/p95 latency, timeouts, data/files scanned | Are time/tag filters applied early enough; are summaries needed? |
| **Storage** | Disk growth, data age, downsample/retention lag | Are raw and summaries duplicated or kept too long? |
| **Data quality** | Missing/duplicate samples, future timestamps, field type changes, wrong units | Is device clock skewed or mapping wrong? |
| **Security/recovery** | Auth errors, overly broad tokens, TLS, restore test outcomes | Can data and access controls be restored within SLA? |

Logical optimization order:

1. **Fix source schema and units:** stable field names, essential tags; avoid random labels inflating cardinality on TSM.
2. **Reduce scanned data:** explicit time ranges and tag filters, bounded limits. Never scan full history to draw 24 hours.
3. **Use matching resolution:** 12-month dashboards do not need every 10-second sample; downsample while keeping min/max/count as needed.
4. **Tune write path:** sensible batch sizes, retry/backoff, compression where helpful, monitoring buffers and disconnect impact.
5. **Measure before and after changes:** compare p95 query latency, points/s, ingest lag, RAM/CPU, storage, and data accuracy.

**Core-specific caveat:** per-query Parquet file caps can limit query range; blindly raising limits risks slow queries and memory exhaustion. For long historical analytics or production, evaluate edition requirements and storage architecture.

### 10.1. Three Runbook Scenarios

**A. Telegraf runs yet dashboard shows no data:** run `--test` to inspect input and `--once` to test writes; inspect logs and HTTP status codes; verify URL, token, org/bucket/database; query the last 15 minutes **without aggregation**; finally check timestamp/precision, time zone, and retention.

**B. Queries suddenly slow down:** inspect time span and filters, cardinality/series, table/file counts, and CPU/RAM/I/O load; narrow the time range and use summary tiers; measure p95 before/after. On 3 Core, check history and file limits before raising config caps.

**C. Dashboard shows wrong numbers:** inspect raw points for the exact sensor; verify units, UTC, field types, late arrivals, and formulas (counter rates, weighted means, windowed max). Never mask source bugs by tweaking chart display curves.

## 11. Capstone Exercise: From Sensors to Operations

**Scenario:** a factory has **500 temperature sensors** across **20 stations**, each sending one sample every **15 seconds**. Technicians need raw data for **14 days**, **5-minute** aggregated charts for **90 days**, and alerts on sustained temperatures above 35 °C or silent stations. Choose **one specific InfluxDB product** and state its exact version in your proposal.

**Deliverables:**

1. **Schema contract:** measurement/table, tags/fields, °C unit, value types, source timestamp; justify choosing `sensor_id` and `station_id`.
2. **Sizing:** 500/15 ≈ **33.3 points/s**; 33.3 × 86,400 ≈ **2,880,000 points/day** if each sensor sends one point per interval. Distinguish point count from field count and physical disk footprint.
3. **Write–read proof:** one line protocol line, matching API or Telegraf config; raw query and 5-minute aggregate query in the chosen version's language.
4. **Lifecycle:** 14-day raw, 90-day 5-minute summary, retaining min/max and sum/count if needed, handling failed pipeline runs or late-arriving data.
5. **Two alerts and runbook:** high temperature and missing data; windows, severity, recipients, test trigger and recovery.
6. **Operational monitoring:** points/s, ingest lag, errors, query latency, storage, backup/restore; reconciling expected vs. received sample counts.

**Evaluation hints:** `site`/`station_id`/`sensor_id` are reasonable tags when filtering by source; `temperature_c` is a numeric field. Never substitute server time for device measurement time without considering network outages. No-data alerts are independent from temperature alerts. If picking 3 Core, clearly address the ~72-hour query limit and how 90-day reporting will work.

## 12. Self-Assessment Before Advancing to Specialized Topics

- [ ] Identify measurement/table, tags, fields, timestamp, and precision in a line protocol line.
- [ ] Explain why temperature is a field and why random `request_id` values inflate cardinality in TSM 1.x/2.x.
- [ ] Verify the product/version and run the matching supported query language.
- [ ] Successfully write a point, then **read back** the exact value with a time filter.
- [ ] Distinguish gauge, counter, and event; mean/max/rate; empty windows vs. 0-value samples.
- [ ] Run Telegraf `--test` and `--once`, understanding which actually sends output.
- [ ] Distinguish 1.x retention policies, 2.x bucket retention, and 3 Core database retention; know retention is not backup.
- [ ] Implement alerts for both **bad values** and **disappearing data**.
- [ ] Diagnose the **source → Telegraf → API → storage → query → dashboard** pipeline.

Meet these criteria before moving on to advanced schemas, gap filling, high cardinality, multi-source ingestion, monitoring integrations, and load-tested incident drills.

## 13. Version-Specific Reference Sources

The links below help verify syntax, limits, and APIs for your exact product during deployment:

- [Identifying InfluxDB versions](https://docs.influxdata.com/platform/identify-version/): distinguish OSS, Cloud, Core, Enterprise, and common ports.
- [InfluxDB OSS 2.x: Write API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/) and [Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/flux/): org, bucket, token, windowed queries.
- [InfluxDB OSS 2.x: Alerting](https://docs.influxdata.com/influxdb/v2/monitor-alert/): checks, notification rules, endpoints.
- [InfluxDB 3 Core: Schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) and [SQL/InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/): table model and query limits.
- [InfluxDB 3 Core: Databases and retention](https://docs.influxdata.com/influxdb3/core/admin/databases/) and [Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/): retention options, native/compatibility outputs.
- [Telegraf: Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): distinguishing `--test` and `--once`.

**End-of-lesson outcome:** learners can explain how a measurement travels from creation to visualization, why it can go wrong, how long it is kept, and when the system must alert. That is the foundation for mastering the rest of InfluxDB.
