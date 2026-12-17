# Data Flow from Collection to Storage, Processing, and Visualization

> **Chapter:** InfluxDB Overview  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Context:** InfluxDB organizes and queries time-series data for system metrics, sensors, and events. This lesson traces a data point from its origin to dashboards and alerts, while highlighting differences across InfluxDB 1.x, 2.x, and 3 Core/Enterprise.

## 1. Objectives and Big Picture

After this lesson, learners will be able to:

- Describe the **data source → collection → normalization → ingestion → storage → query/processing → visualization/alerting** path, along with points where data loss can occur.
- Distinguish **measurement/table, tag, field, and timestamp**, deciding which attributes serve as filter labels and which are measured values.
- Choose the appropriate write method, storage model, and query language for the running InfluxDB version.
- Configure an example **Telegraf → InfluxDB OSS 2.x** pipeline and understand how to switch the output to **InfluxDB 3 Core**.
- Design retention, downsampling, dashboards, alerts, and pipeline reliability metrics.

A temperature reading taken at 10:00 does not magically appear as a line on a dashboard. The sensor must emit a measurement event; a gateway or agent must read it; the data must be converted into a valid format; InfluxDB must accept, store, and answer queries; finally, a charting tool renders it. Each stage has its own latency, input format, and error-handling behavior.

~~~mermaid
flowchart LR
    A["Sources: sensors, apps, servers"] --> B["Gateway / MQTT / HTTP / exporter"]
    B --> C["Telegraf: input plugins"]
    C --> D["Parse, filter, attach tags, timestamp"]
    D --> E["Telegraf output / client HTTP API"]
    E --> F["InfluxDB: bucket (v2) or database (v3)"]
    F --> G["Queries: Flux (v2), SQL/InfluxQL (v3)"]
    G --> H["Dashboards: InfluxDB UI / Grafana"]
    G --> I["Threshold and missing-data rules"]
    I --> J["Notifications: email / webhook / on-call"]
    F --> K["Retention, aggregation, purge expired data"]
    K --> G
~~~

The diagram shows a **logical flow**. Not every system needs MQTT, Telegraf, or a dedicated processing stage. Applications can write directly via client libraries or HTTP APIs. Kafka or a message queue may sit between sources and agents for spike buffering or replay, as InfluxDB does not inherently provide durable queuing for all upstream sources.

| Stage | Incoming Data | Outgoing Output | What to Observe |
| --- | --- | --- | --- |
| Generation | Temperature, CPU usage, app events | Values and measurement timestamps | Clock drift, missing samples, wrong units |
| Collection | MQTT, HTTP, OS, logs | Metrics received by agent | Disconnects, overloaded agent, format errors |
| Normalization | Raw metrics | Standard measurement, tags, fields, timestamp | Field type changes, missing tags, unit mix-ups |
| Ingestion | Batched line protocol | HTTP 2xx or error response | 4xx, 429, 5xx, retries, full buffers |
| Storage | Written points | Time-queryable data | Retention, disk usage, visibility latency |
| Query/Processing | Raw series | Filtering, window aggregation, rollups | Scanning too many series, wrong grouping, late data |
| Display/Alerting | Query results | Charts, statuses, notifications | Refresh lag, noisy thresholds, missing data |

## 2. Data Model Across the Pipeline

### 2.1. How Is a Data Point Represented?

InfluxDB accepts data in **line protocol** format. The example below illustrates a record with a fixed timestamp:

~~~text
environment,site=plant-a,device=s-17 temperature_c=26.4,humidity_pct=64.2,ok=true 1735689600000000000
~~~

The first comma separates the measurement name from tags; the first space separates the tag set from the field set; the final space separates fields from the timestamp. Epoch **1735689600000000000** is **2025-01-01 00:00:00 UTC** at nanosecond (ns) precision.

| Component | In Example | Role |
| --- | --- | --- |
| Measurement (v1/v2), table (v3) | **environment** | Groups semantically related data: environmental readings |
| Tag | **site=plant-a**, **device=s-17** | String labels for filtering, grouping, and series identity |
| Field | **temperature_c=26.4**, **humidity_pct=64.2**, **ok=true** | Observed values used for computation or display |
| Timestamp | **1735689600000000000** | **Time the measurement occurred**, stored and queried along the time axis |

Line protocol rules:

- Float fields are written like **26.4**, integers take the **i** suffix (e.g., **count=7i**), booleans use **true/false**, and string fields are enclosed in double quotes (e.g., **state="running"**).
- Tags are always string values; do not wrap tag values in double quotes as if they were string fields. Measurement/tag/field names containing spaces, commas, or equals signs must be escaped according to line protocol rules.
- The timestamp can be omitted, in which case the ingesting system assigns the current time. This is handy for quick tests, but loses the true **event time** when data delivery is delayed.
- When sending integer timestamps, explicitly specify the matching **precision** on the write API. Default precision on the v2 endpoint is **ns**; the native v3 endpoint has auto-detection, yet explicit configuration remains safer.

**Tag or field?** For temperature sensors, **site** and **device** are usually tags because you plot per zone or filter by device. **temperature_c** and **humidity_pct** are fields because they feed AVG, MAX, and MIN. **event_id**, request IDs, or strings unique to nearly every sample should not casually become tags in v1/v2 because they explode series counts. In InfluxDB 3, storage layout differs, yet column counts, string sizes, and query costs still require consideration.

### 2.2. Event Time, Ingest Time, and Display Time

A sensor measures temperature at **10:00:00**, the gateway loses network connectivity, and forwards the sample at **10:02:30**. If the payload includes the sensor's timestamp, the point appears on the chart at **10:00:00**; if omitted, it can appear at ingest time. This directly affects alerts and windowed statistics.

In real deployments, synchronize clocks via NTP or equivalent, write consistently in UTC, and convert time zones only in the UI. Track the delay from measurement time to queryable visibility in InfluxDB to detect pipeline bottlenecks. When implementing windowed processing, define **how long late data is allowed** before a window is considered complete.

### 2.3. Duplicate Points Are Not Always New Events

A line protocol point is identified by measurement/table, tag set, and timestamp. Pushing the same identity multiple times may merge fields; collision handling for identical fields depends on the product. Specifically, **InfluxDB 3 Core does not guarantee deterministic outcomes when overwriting the same point**. Therefore, rewriting the same timestamp must not be treated as an ordered state update. For event logs or state transitions, design **append-only** records with distinct event timestamps and upstream deduplication if needed.

## 3. Three Generations of InfluxDB: Choosing the Right Write and Query Path

The name "InfluxDB" spans multiple versions and cloud products. Identify the **running product** before copying configurations or commands.

| Aspect | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Primary data namespace | Database + retention policy | Organization + bucket | Database containing tables |
| Time-series data object | Measurement, tags, fields, time | Measurement, tags, fields, time | Table, tags, fields, time |
| Common write path | **/write** endpoint, v1 clients, Telegraf **outputs.influxdb** | **/api/v2/write** endpoint, token, org/bucket, Telegraf **outputs.influxdb_v2** | Native **/api/v3/write_lp**, Telegraf **outputs.influxdb_v3**; v1/v2 compatibility endpoints supported |
| Preferred query language | **InfluxQL** | **Flux** with buckets/tasks; InfluxQL via appropriate compatibility | **SQL** or **InfluxQL**; **Flux is not supported** in 3 Core |
| Periodic processing | Continuous Queries (CQ), or components like Kapacitor | **Tasks** running Flux | Processing Engine plugins / external jobs, depending on product and need |
| Typical storage | TSM engine | TSM engine (OSS v2) | Write buffer, WAL, Parquet on object storage; columnar query architecture |

**Do not conflate cloud products:** InfluxDB Cloud (TSM), Cloud Serverless, Cloud Dedicated, and InfluxDB 3 Core do not share identical feature sets. For example, a cloud offering might list Flux among its query capabilities, whereas **InfluxDB 3 Core does not support Flux**. If project docs mention a **bucket** while the actual server runs InfluxDB 3 Core, read the **v2 compatibility API** docs; the "bucket" parameter on the compatible endpoint maps to a v3 **database**, without turning v3 into a v2 product.

**Note for 3 Core:** queries in InfluxDB 3 Core have an effective time-span limit, defaulting to roughly **72 hours per query** depending on file/config limits. This is a **query scope limit**, not a 72-hour storage cap or 72-hour retention. Long-term historical analysis requires rollups, chunked queries, or choosing an appropriate product/architecture.

## 4. Data Collection: From Sensors to Telegraf

### 4.1. Choosing an Ingestion Method

- **Host metrics:** Telegraf gathers OS stats via plugins (CPU, RAM, disk, network), or applications expose metrics on an HTTP endpoint.
- **IoT sensors:** Devices/gateways publish to MQTT; Telegraf uses **inputs.mqtt_consumer** to subscribe to topics, parse payloads, and write to InfluxDB.
- **Application metrics:** SDKs or services format line protocol and call the HTTP API directly; Telegraf is optional.
- **Business events:** Clarify whether the goal is time-based measurement or storing full transactional details. InfluxDB excels at time-ordered aggregation, not replacing transactional systems requiring relational integrity and complex updates.

Telegraf follows **input → parser → processors/aggregators (if configured) → output**. Inputs can poll periodically (CPU every 10s) or listen continuously (MQTT consumer). Processors filter or transform data, aggregators summarize samples over intervals, and outputs batch writes. Telegraf does not automatically convert arbitrary JSON payloads into sensible tags and fields without specifying a parser format or mapping rules.

### 4.2. Hands-On: MQTT → Telegraf → InfluxDB OSS 2.x

**Assumed environment:** InfluxDB OSS 2.x at **http://127.0.0.1:8086**, organization **plant-ops**, a write token, an MQTT broker at **127.0.0.1:1883**, Telegraf, and (for publishing test samples) **mosquitto_pub**. This example is **specifically for 2.x**. Adjust addresses and names to match your setup.

**Step 1 — Create a bucket for raw data.** Create via the InfluxDB UI or authenticated CLI:

~~~bash
influx bucket create --name env_raw --org plant-ops --retention 168h
~~~

This sets a **7-day** retention, so data older than 7 days falls outside the bucket's retention window. The bucket and organization must exist with proper permissions; do not run this command on 3 Core.

**Step 2 — Configure Telegraf** (example **telegraf.conf**):

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  omit_hostname = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  qos = 1
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

Explanation:

1. **inputs.mqtt_consumer** subscribes to **factory/+/environment**; the MQTT **+** wildcard matches one topic level. Payloads must be **line protocol** because **data_format = "influx"**.
2. **outputs.influxdb_v2** connects to the InfluxDB OSS 2.x API. Pass tokens via environment variables or a secret store rather than storing them in repositories.
3. **flush_interval**, **metric_batch_size**, and **metric_buffer_limit** balance HTTP request frequency and write buffering. Buffers are bounded; if the destination stays down long enough, the buffer fills and drops metrics. MQTT QoS handles delivery acknowledgment per level, but does not by itself provide end-to-end "exactly once" semantics across the pipeline.
4. The MQTT plugin is a **service input**: the agent's **interval** does not cause MQTT to poll only every 10 seconds, and running **telegraf --test** may miss messages arriving later; run the live agent and publish a message to verify.

**Step 3 — Supply the token and run the agent.** Bash example:

~~~bash
export INFLUX_TOKEN='REPLACE_WITH_WRITE_TOKEN'
telegraf --config telegraf.conf
~~~

In PowerShell, set the environment variable via **$env:INFLUX_TOKEN = "..."** before launching Telegraf. Variable names must match the config reference.

**Step 4 — Publish a test reading with the current time:**

~~~bash
mosquitto_pub -h 127.0.0.1 -t factory/line-1/environment \
  -m 'environment,site=plant-a,device=s-17 temperature_c=26.4,humidity_pct=64.2,ok=true'
~~~

Because the message omits a timestamp, time is assigned upon parsing/receipt. In real sensor deployments, **include the measurement timestamp** provided by a trusted device/gateway. The test command assumes an unauthenticated broker; if auth/TLS is enabled, configure both publisher and Telegraf accordingly.

**Step 5 — Verify a point traveled through the pipeline.** Open the OSS 2.x Data Explorer UI, choose bucket **env_raw**, and filter measurement **environment**. You can run the Flux query from section 6 to inspect mean temperature. If no data appears, verify MQTT connectivity, Telegraf logs, token permissions, bucket name, and dashboard time range before debugging the query.

### 4.3. If the Target Is InfluxDB 3 Core

With **Telegraf 1.38 or later**, the native **outputs.influxdb_v3** plugin writes via the v3 endpoint. First create the database (e.g., 30-day retention) and replace the **entire 2.x output** with the v3 output:

~~~bash
influxdb3 create database --retention-period 30d plant_env
~~~

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "$INFLUX_TOKEN"
  database = "plant_env"
~~~

The MQTT input config can stay unchanged. The CLI command assumes connection, admin privileges, and token setup for InfluxDB 3 Core. **Do not use organization/bucket as native v3 fields.** For older Telegraf versions, 3 Core docs also support **outputs.influxdb_v2** via the compatibility endpoint: set **organization = ""**, **bucket = "plant_env"**, port **8181**, and a v3 token. That uses the **compatibility API**, not native v3 configuration.

## 5. Ingestion and Storage: What Happens After the HTTP Request?

### 5.1. The Write Lifecycle

Conceptually, clients batch multiple line protocol lines and send them to the write API. The server validates token, syntax, data types, timestamps, schema rules, and write permissions. Once accepted, records enter the storage path and become queryable. A success response must be interpreted according to **product and endpoint guarantees**—it does not automatically mean an already-loaded dashboard or every replica reflects the point instantaneously.

In **InfluxDB 3 Core**, validated data passes through the **write buffer**, **write-ahead log (WAL)**, and queryable memory/cache before being persisted as **Parquet** files in object storage. WAL and sync behavior govern durability; non-sync write options (such as **no_sync**) lower latency at the cost of higher data-loss risk on server crash. This architecture differs from OSS 1.x/2.x's TSM engine.

### 5.2. Retention and Downsampling Are Two Distinct Decisions

**Retention** answers: "How long do we keep this data?". **Downsampling** answers: "At what resolution does it remain useful?". For instance, temperature emitted every 10 seconds needs full resolution for live alerting, whereas quarterly dashboards may only need **mean, min, and max every 5 minutes**.

An illustrative tiered policy:

| Data Tier | Resolution | Suggested Retention | Used For |
| --- | --- | --- | --- |
| **env_raw** | Every 10 seconds | 7 days | Incident debugging, spike inspection, near-real-time alerting |
| **env_5m** | Mean + min/max every 5 minutes | 90 days | Operational dashboards, shift/day comparisons |
| **env_daily** | Daily aggregates | 1–2 years if required | Long-term trends, capacity planning |

These numbers are **design examples**; replace them based on traceability needs, cost, compliance rules, and access frequency. Storing only averages can hide brief dangerous temperature spikes; preserve **max** or threshold-breach counts alongside means.

In **InfluxDB OSS 2.x**, create separate buckets for raw and rollups with matching retention; use **Flux Tasks** or external jobs to compute and write aggregates before raw expires. In **InfluxDB 1.x**, combine retention policies and **Continuous Queries**. In **InfluxDB 3 Core**, configure retention at database creation, while aggregation can use SQL, Processing Engine plugins, or external jobs depending on deployment capabilities. Note that 3 Core's SQL support **does not mean** it runs 2.x Flux Tasks.

### 5.3. Estimating Load Before Sizing Resources

With **500 sensors**, each sending **1 point every 10 seconds**:

- Average ingest rate: **500 / 10 = 50 points/second**.
- Daily volume: **50 × 86,400 = 4,320,000 points/day**.
- 30-day volume: **129,600,000 points** before accounting for retention, compression, fields, tags, and indexes.

Point count **does not** translate directly into GB: disk size depends on field count, tag distribution, string fields, compression, file count, and InfluxDB product. Use these estimates to plan batching, buffers, storage, downsampling cadence, and load testing. Note that 500 sensors firing simultaneously at the top of every minute produce a very different peak load than 500 sensors staggered evenly over time.

## 6. Querying and Processing: Each Version Has Its Own Syntax

Same business request: **plot 5-minute average temperature split by device in plant-a over the last 1 hour**. The queries below assume continuous ingestion like the MQTT example in section 4; if you only wrote a sample point with a 2025 timestamp, a "last 1 hour" query will not see that historical sample.

### 6.1. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "env_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "plant-a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_5m")
~~~

Flux models data as tables with **_time**, **_measurement**, **_field**, **_value**, and tag columns. **filter** selects the desired measurement and field. **aggregateWindow** bins points into 5-minute windows and calculates the mean; tables/series remain grouped by tags in the group key, keeping distinct **device** streams separate under standard series structure. If custom grouping or pivoting is needed for dashboards, inspect group keys and output table schemas.

To persist long-term results, an aggregation query can become a **Flux Task** writing to a rollup bucket via **to()**. Design schedules, aggregation intervals, late-sample tolerances, and idempotent re-runs carefully; simply setting **range(start: -task.every)** without checking offsets can process incomplete windows.

### 6.2. InfluxDB 3 Core — SQL

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS time,
  device,
  AVG(temperature_c) AS temp_avg_c
FROM environment
WHERE time >= NOW() - INTERVAL '1 hour'
  AND site = 'plant-a'
GROUP BY 1, device
ORDER BY time, device;
~~~

This is SQL for **InfluxDB 3 Core**, targeting database **plant_env** in your client or CLI. **DATE_BIN** floors timestamps into 5-minute buckets; **GROUP BY 1, device** groups by the binned timestamp and device; **AVG** emits one aggregated point per group. Via CLI, you can verify raw data with:

~~~bash
influxdb3 query --database plant_env --language sql \
  "SELECT time, device, temperature_c FROM environment WHERE time >= NOW() - INTERVAL '1 hour' LIMIT 20"
~~~

The CLI command assumes server/credentials are configured or exported in environment variables and returns a small slice to verify raw data before building dashboards. Do not port 2.x Flux pipelines verbatim to 3 Core: **Flux is not supported in 3 Core**.

### 6.3. InfluxDB 1.x — InfluxQL

In selected database **plant**, the equivalent query is:

~~~sql
SELECT MEAN("temperature_c") AS "temp_avg_c"
FROM "environment"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
GROUP BY time(5m), "device"
fill(none);
~~~

In v1.x, time predicates and **GROUP BY time(5m)** are written in InfluxQL. When using InfluxQL against newer products via a compatibility layer, verify how database and retention policy names map first.

### 6.4. Distinguishing Processing Types

| Processing Type | Where It Runs | Example | Pitfalls |
| --- | --- | --- | --- |
| **At source/ingest** | Gateway, Telegraf parser/processor | Convert °F → °C, normalize tag names, drop invalid samples | Unrecoverable raw loss if dropped too aggressively |
| **At query time (on demand)** | Flux/SQL/InfluxQL | 5-min AVG, site filter, find MAX | Scanning too many points without a time range |
| **Scheduled/rollup writes** | v1 CQ, v2 Task, v3 plugin/job | Write aggregates to long-term storage tier | Late data, duplicate runs, incomplete windows |
| **Alerting** | Check/rule engine or Grafana | MAX temp > 32°C, missing heartbeat | False alarms from single samples or treating "no data" as "OK" |

For monotonically increasing counters (request count, bytes sent), compute **rate/increase** appropriately rather than averaging raw cumulative values as requests per second. For gauges like temperature or CPU usage, window averages are meaningful, yet MIN/MAX should be included when extremes matter.

## 7. Visualization: Turning Queries into Action

An operational dashboard might include:

1. **Per-device temperature time series:** X-axis is time, Y-axis is °C, one line per **device**; use 5-minute AVG for overview panels and raw points when zooming in to debug.
2. **Latest temperature stat:** shows the most recent reading per site along with its sample timestamp; avoid displaying "current" if a device has been silent for 2 hours.
3. **Active reporting device count:** counts devices emitting points in a recent window; source outages are easy to miss if dashboards only render active devices.
4. **MAX and breach-count chart:** exposes events masked by average lines.

**InfluxDB OSS 2.x** includes a built-in Data Explorer and dashboards, and connects to **Grafana** using the InfluxDB data source configured for Flux. With **InfluxDB 3 Core**, Grafana can query via **SQL/InfluxQL**; select the proper product type, URL/port, database, and credentials in the Grafana plugin. SQL support depends on the Grafana/plugin versions in use, so verify both sets of documentation.

A typical visualization workflow: select data source → confirm query returns rows → map time and value columns → split series by **device** → configure time range and refresh → set unit to °C → cross-check against raw points. Never alter raw data merely to "beautify" a chart; label panels clearly to indicate whether they show mean, max, or latest values.

## 8. Alerting: Same Data Stream, Different Criteria from Dashboards

Suppose safe temperature is below **32°C**. A dashboard may plot a 5-minute AVG for visual smoothness, whereas an alert should evaluate **MAX or recent samples** over a short window—for example, "temperature exceeds 32°C continuously or repeatedly within 3 minutes." A separate rule monitors **missing data**: device **s-17** has zero points for 2 minutes despite a normal 10-second cadence. Thresholds, confirmation windows, and recovery rules must fit the physical system.

- **InfluxDB OSS 2.x:** use **Checks** (threshold, deadman), **Notification Rules**, and notification endpoints, or Grafana Alerting. Checks evaluate conditions and write status records; notification rules dispatch alerts based on status transitions.
- **InfluxDB 1.x:** use monitoring/alerting tools such as Kapacitor or Grafana depending on the installed stack.
- **InfluxDB 3 Core:** use **Grafana Alerting**, Processing Engine plugins, or custom workers depending on environment. Do not look for OSS v2's Flux Check/Task UI inside v3 Core.

An actionable operational alert needs full context: **site**, **device**, value and unit, threshold, last sample time, evaluation time, dashboard link, and owner/recipient team. Monitor both **silent sources** and **failing ingest pipelines**; alerting only on new high-temperature points leaves the system blind when connectivity fails.

## 9. End-to-End Pipeline Reliability, Performance, and Security

### 9.1. Controlling Sample Loss

- Document expected source rates, e.g., each sensor should produce roughly **6 points/minute**. Count actual points per site/device to catch drops.
- When InfluxDB returns **401/403**, check tokens/permissions; **400** usually indicates payload, schema, or precision errors; **429/5xx** requires bounded retry/backoff and buffer monitoring. Do not infinitely retry all 4xx errors, as malformed payloads will spin forever.
- Enable batching and compression as supported by client/output; keep buffers bounded and expose dropped-metric counters. If zero data loss is required across prolonged outages, place a **durable queue at the gateway/broker** instead of relying solely on agent RAM buffers.
- During recovery or replay, watch for **duplicate points** and late arrivals. Avoid fabricating distinct timestamps for the same sensor reading merely due to retries, which can double-count charts and aggregates.

### 9.2. Controlling Query and Storage Cost

- Always bound the **time range** and filter relevant measurements/tables and tags before rendering charts.
- Avoid putting request IDs, random UUIDs, stringified timestamps, or unstable full paths into tags on v1/v2 systems; excessive series cardinality consumes memory and index capacity.
- Keep schemas clean: one consistent unit per field, never mixing floats and strings in the same field; use explicit names like **temperature_c** and **humidity_pct**.
- Design downsampling before raw data expires. Retain MAX/percentiles appropriately if SLAs require capturing short spikes.
- Enforce TLS and least-privilege tokens; avoid hardcoding credentials in committed configs. For multi-tenant/multi-site setups, separate read and write permissions as supported by the product.

### 9.3. Empty Dashboard Troubleshooting Checklist

| Symptom | First Check | How to Verify |
| --- | --- | --- |
| MQTT receives messages, no metrics emitted | Subscribed topic, MQTT credentials, **data_format** | Inspect payload and Telegraf input logs |
| Agent collects metrics, write fails 401/403 | Token, organization/bucket or database | Check error code and version-specific write permissions |
| Write succeeds, query finds nothing | Time range, timestamp precision, retention | Query raw data with the right time window |
| Query returns rows, chart stays blank | Time column type, field selection, tag variables, data source format | Run a minimal query returning time + single value |
| Device visible, values are stale | Source stopped or pipeline backlog | Compare latest sample timestamp to current time |
| Temperature appears suspiciously "low" | Averaging instead of MAX | Compare raw points against MAX in the same window |
| Queries slow / resource-heavy | Wide time range, high-cardinality group-by | Restrict time range, use rollups, reduce cardinality |
| Cannot read long v3 Core history in one query | Core query scope limit | Split into smaller ranges or use a suitable historical store |

When dashboards and alerts disagree, verify **identical source, field, tag filters, time zone, window, and aggregation function** before concluding the data is wrong.

## 10. Reference Design for a Production Sensor System

Suppose a factory has **3 zones and 500 sensors**, sending temperature and humidity every 10 seconds. Gateways publish line protocol over MQTT; Telegraf subscribes by zone, parses messages, and batch-writes to InfluxDB. Operations needs latest temperatures, 24-hour graphs, per-shift MAX, device offline alerts, and 90-day history.

A sound implementation plan:

1. **At the source:** synchronize clocks, attach measurement-time timestamps, standardize **temperature_c** and **humidity_pct**. Choose tags like **site** and **device** for filtering.
2. **At ingest:** authenticate brokers, log parse failures, bound buffers, and measure drop/retry rates. Track end-to-end event lag from sensor to queryable state.
3. **At storage:** retain raw for 7 days, generate 5-minute rollups with AVG/MIN/MAX for 90 days; organize buckets/databases per version.
4. **At query time:** fast dashboards read the rollup tier for long ranges; incident panels inspect recent raw points. Use Flux on 2.x; SQL or InfluxQL on 3 Core.
5. **At alerting:** sustained high-temperature alerts, missing-heartbeat alerts, and ingest-failure alerts. Every alert must be traceable back to source records and timestamps.

The key takeaway is **designing the entire pipeline around business goals**. Persisting one point is just one link: wrong timestamps, misfiltered tags, spike-hiding downsampling, or silence-blind alerts render the final output unreliable even when InfluxDB itself is healthy.

## 11. Version-Specific Reference Documentation

Verify syntax against the official pages below before production deployment:

- [Identifying InfluxDB versions and products](https://docs.influxdata.com/platform/identify-version/)
- [InfluxDB 3 Core line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [Telegraf MQTT Consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/)
- [Configure Telegraf for InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/no-code/use-telegraf/manual-config/)
- [Configure Telegraf for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)
- [InfluxDB OSS 2.x: Tasks and data processing](https://docs.influxdata.com/influxdb/v2/process-data/)
- [InfluxDB OSS 2.x: Checks and Notifications](https://docs.influxdata.com/influxdb/v2/monitor-alert/)
- [InfluxDB 3 Core: SQL and DATE_BIN](https://docs.influxdata.com/influxdb3/core/query-data/sql/)
- [InfluxDB 3 Core: write path, WAL, Parquet](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/)
- [InfluxDB 3 Core: retention and limits](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)
- [InfluxDB 3 Core: visualize data with Grafana](https://docs.influxdata.com/influxdb3/core/visualize-data/grafana/)

> **Operational reminder:** Always identify the exact InfluxDB version, select matching APIs and query languages, verify data end-to-end from measurement time to dashboard, and treat retention, downsampling, and alerting as core ingestion design—not afterthoughts added after data is already flowing.
