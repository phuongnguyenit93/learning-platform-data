# What Is InfluxDB and the Time-Series Data Storage Problem

> **Lesson Scope:** Overview of InfluxDB under *database engine / time-series*. This lesson explains why a time-series database is needed, how to represent data using measurements/tables, tags, fields, and timestamps, how to choose between InfluxDB 1.x, 2.x, and 3.x, along with a small hands-on exercise on writing, querying, and collecting metrics. Configuration steps explicitly state the version to avoid using the wrong syntax.
>
> **Objectives:** After this lesson, you will be able to (1) identify which data fits InfluxDB; (2) read and design a line protocol line; (3) explain time-range queries and window aggregations; (4) distinguish InfluxQL, Flux, and SQL by version; (5) outline a Telegraf → InfluxDB → dashboard/alerting pipeline with a data retention policy.

## 1. Scenario: Data Arrives Continuously and Questions Always Have a Time Dimension

Suppose a factory has **1,000 sensors**, each sending temperature and humidity every **10 seconds**. In one day:

```text
1,000 sensors × (86,400 seconds / 10 seconds) = 8,640,000 data points/day
30 days ≈ 259,200,000 data points (excluding other data)
```

Operators do not only want to know the *current* temperature. They also ask:

- In the **last 15 minutes**, what is the average temperature of each zone?
- Which sensors continuously exceeded **30°C for 5 minutes**, rather than just having a single spike?
- How many data gaps occurred this week, and when did the system start behaving abnormally?
- After 30 days, do we need to keep every 10-second point, or only hourly averages/percentiles?

A server monitoring system faces a similar problem with CPU, memory, latency, requests/second, and errors/minute; an IoT application has temperature, pressure, power, and GPS; an event system may need to count events over time intervals. The common thread is that **data has a timestamp and most questions are bounded by a time range**.

A **Time-series database (TSDB)** is a database designed for sequences of timestamped observations, typically appended continuously and read using operations such as time-range filtering, retrieving the latest point, grouped statistics, and time-window aggregation (*windowing/downsampling*). InfluxDB is a TSDB focused on modeling and querying this type of data.

A TSDB is not automatically suitable for all data. For customer profiles and transactions requiring multi-table constraints and updates to multiple related records under ACID transactions, a relational database is usually a more natural choice. For long text logs requiring full-text search, a dedicated log-processing tool may be better. InfluxDB is useful when **observation timestamps and analyzing changes over time are central to the problem**.

### 1.1. Signs You Should Consider InfluxDB

| Workload Characteristic | Example | Expected Benefit |
| --- | --- | --- |
| Continuous writes from many sources | Telegraf collecting CPU across hundreds of machines | Ingest and store sequences of data points over time |
| Recent-window queries | Average CPU every 1 minute over 2 hours | Filter and aggregate points by timestamp |
| Tracking latest values or trends | Current temperature, rate of increase over 10 minutes | Retrieve recent observations, analyze trends |
| Older data loses detailed value | Keep raw data for 7 days, hourly stats for 1 year | Design retention and aggregation pipelines |
| Data has many stable measurement sources | `device_id`, `site`, `rack` | Group by source attributes |

Conversely, think carefully if the workload involves heavy editing/deleting of historical data, complex business joins, or retrieving unstructured content via full-text search. You can combine InfluxDB with PostgreSQL, a data warehouse, or a logging system instead of forcing one technology to handle every data type.

## 2. Data Model: What Makes Up a Data Point?

Conceptually, a point has:

1. **Measurement** (InfluxDB 1.x/2.x), corresponding to a **table** in InfluxDB 3 Core: groups observations of the same type, such as `sensor_reading` or `cpu`.
2. **Tag set:** *key = string value* pairs describing the source/context, such as `device_id=s01`, `site=plant_a`.
3. **Field set:** measured values or attributes of the observation, such as `temperature_c=23.5`, `humidity_pct=61.2`; at least one field must have a value.
4. **Timestamp:** the time the observation occurred; InfluxDB stores time at high precision, represented in Unix time and typically displayed in UTC.

A common way to write data to InfluxDB is **line protocol**:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Example of a sensor data point (timestamp 1,704,067,200,000,000,000 nanoseconds = `2024-01-01T00:00:00Z`):

```text
sensor_reading,device_id=s01,site=plant_a temperature_c=23.5,humidity_pct=61.2,battery_pct=92i,ok=true 1704067200000000000
```

| Part | Value in Example | Meaning |
| --- | --- | --- |
| Measurement/table | `sensor_reading` | Data type |
| Tags | `device_id=s01`, `site=plant_a` | Which sensor, where |
| Fields | `temperature_c=23.5`, `humidity_pct=61.2` | Float-typed measured values |
| Integer field | `battery_pct=92i` | Integers require the `i` suffix |
| Boolean field | `ok=true` | Measurement status |
| Timestamp | `1704067200000000000` | Nanoseconds since Unix epoch, in UTC |

**Syntax notes:**

- **Commas** join tags or fields; **spaces** separate measurement/tags, fields, and timestamp. In line protocol, whitespace is syntactically significant.
- Tag values are always **strings**; field values can be float, integer, unsigned integer (depending on generation), string, or boolean. String fields must be enclosed in double quotes, e.g. `status="healthy"`. `count=10` is a float, whereas `count=10i` is an integer.
- If no timestamp is passed, the system uses the time of receipt/write. For IoT devices with delayed delivery, send the **observation timestamp** instead of defaulting to the server receipt time.
- If sending timestamps in seconds/milliseconds, you must specify `precision` for the v1/v2 API; the native v3 API can auto-infer precision, but in production systems you should still specify it explicitly to avoid ambiguity.
- Names/tags containing spaces, commas, or equals signs must be escaped according to line protocol rules. Establish a simple `snake_case` naming convention to reduce errors.
- Use NTP to synchronize clocks between senders and receivers. Storing UTC timestamps does not mean dashboards must display UTC; the frontend can convert to the user's time zone.

### 2.1. Choosing Tags or Fields?

Ask: "Is this value **used to identify/filter/group the observation source** or is it a **measured quantity**?"

| Attribute | Should Be | Explanation |
| --- | --- | --- |
| `device_id`, `site`, `machine` | Tag | Identify and filter the measurement source |
| `temperature_c`, `pressure_bar` | Field | Numeric values for calculating min, max, average |
| `voltage_v`, `battery_pct` | Field | Quantities that change over time |
| `status="running"` | Field or tag depending on queries | Field if treated as a measured state; tag if it is a stable grouping dimension suited to the model |
| Long log content / large JSON | Usually not a tag | Unsuitable as a time-series filtering dimension |

In **InfluxDB 1.x/2.x**, a large number of series combinations (often caused by tags with unbounded unique values like `request_id`, `trace_id`) can consume memory, increase index cost, and degrade performance. Therefore, **series cardinality**—the number of series identifier combinations under the version's model—must be controlled.

In **InfluxDB 3 Core**, the new storage engine handles high-cardinality tags significantly better than the legacy engine. Do not mechanically apply the 1.x/2.x rule that "high-cardinality tags are always forbidden" to 3.x; however, overly wide schemas, large data volumes, and queries scanning too many rows still consume resources. In particular, each table has a column count limit, and tag keys and field keys within the same table must have distinct names.

### 2.2. When Are Two Data Points Considered Duplicates?

Consider two writes with the same `measurement/table + tag set + timestamp`:

```text
sensor_reading,device_id=s01 temperature_c=23.5 1704067200000000000
sensor_reading,device_id=s01 temperature_c=24.0 1704067200000000000
```

This is the **same point identity**, not two distinct measurements. In InfluxDB 1.x/2.x, fields are merged, and when field keys collide, the newer written value can replace the older one. **InfluxDB 3 Core does not guarantee last-write-wins when fields collide**; do not design business logic relying on "overwrite at the exact same timestamp." For events/state changes, create new observations with distinct timestamps following an *append-only* approach.

### 2.3. Distinguishing Point, Series, Sampling, and Window

- **Point:** a single observation at one timestamp; a point can carry multiple fields.
- **Series:** a sequence of observations belonging to the same dimensional identifier. The exact definition and indexing details vary across InfluxDB engines; do not equate a series with "one row" or "one field" across all versions.
- **Sampling interval:** the interval between collections (e.g., 10 seconds). Too short an interval increases data volume and cost.
- **Aggregation window:** the time interval used to group observations (e.g., 5-minute average). It affects answer resolution and **does not automatically change the device's sampling interval**.
- **Retention:** how long data is kept before expiring; **not synonymous** with automatically creating aggregated data.

## 3. Why Do Time-Series Workloads Differ from Transactional Workloads?

Compare two questions:

- Transactional: "Update the customer's address and ensure related tables remain consistent."
- Time-series: "In each 5-minute interval over the past 24 hours, what were the average and peak temperatures of each production line?"

Time-series problems typically have the following characteristics.

**First, high and regular write volume.** Many points arrive from sensors and agents, mostly *append*. Optimizing the write path, batching, and compression yields practical benefits.

**Second, time is the primary filter condition.** A practical dashboard needs to answer within `[t_start, t_end)`. Looking at a machine at a point in time without a time range can cause the number of scanned records to grow very rapidly.

**Third, data requires multiple resolutions.** Raw data for recent investigations; averages/percentiles by minute, hour, and day for long-term trends. For example, an hourly average can hide a 30-second temperature spike. Thus, the same system may store **mean, max, and count** simultaneously rather than only a single mean value.

**Fourth, "missing data" carries business meaning.** Having no points for 5 minutes may mean a sensor lost power, the network failed, or the collection pipeline stalled. Never auto-interpolate `0` and treat it as an actual temperature of 0°C.

**Fifth, late-arriving data and clock skew.** An IoT gateway may go offline and backfill later; ingest timestamp and observation timestamp differ. When designing alerts, define requirements for late data handling, deduplication rules, and evaluation timing.

### 3.1. Typical Processing Flow

```mermaid
flowchart LR
    A["Sources: server / sensor / application"] --> B["Collector: Telegraf / SDK / gateway"]
    B --> C["Write: line protocol + API"]
    C --> D["InfluxDB: write, store, query by time"]
    D --> E["Dashboard / reports"]
    D --> F["Threshold evaluation and alerting"]
    D --> G["Aggregation, retention, data export"]
```

Application example: **cold-storage warehouse sensors**. Gateways send `sensor_reading` with `site` and `device_id` as tags and `temperature_c` as a field. Dashboards show the latest point, a 24-hour chart, and threshold breaches above 8°C. Operations keep detailed data for 30 days for investigation; hourly aggregates can be kept longer in appropriate storage. A rule for exceeding 8°C for 5 minutes must be evaluated over the **window and actual point count**, avoiding alerts triggered by a single faulty point.

## 4. InfluxDB 1.x, 2.x, 3.x: Same Goal, Different Mechanisms

There is no single CLI/query syntax that works verbatim across all generations. When reading documentation, **select the exact version and deployment form** (OSS, Core, Enterprise, or Cloud service) before following examples.

| Aspect | InfluxDB 1.x (OSS/Enterprise) | InfluxDB 2.x OSS | InfluxDB 3 Core / Enterprise |
| --- | --- | --- | --- |
| Data organization | Database → retention policy → measurement | Organization → bucket → measurement | Database → table |
| Common write format | Line protocol, `/write` API | Line protocol, `/api/v2/write` API | Line protocol, native `/api/v3/write_lp` API; v1/v2 compatibility APIs available |
| Primary query language | **InfluxQL** | **Flux**; some environments support InfluxQL via DBRP mapping | **SQL** and **InfluxQL**; **Flux is not supported** |
| Storage engine | TSM (with WAL/shards) | TSM (OSS 2.x) | New architecture using Parquet, Arrow/DataFusion, WAL; should not be treated as TSM |
| Setting retention duration | Retention policy | Bucket retention period | Database retention period (distinguish Core/Enterprise) |
| Common metrics collector | Telegraf `outputs.influxdb` | Telegraf `outputs.influxdb_v2` | Telegraf `outputs.influxdb_v3` (Telegraf ≥ 1.38), or compatible output |
| Alerting/aggregation | Often paired with Kapacitor/CQ | Checks, notification rules, Flux tasks | Processing Engine plugins/triggers or external alerting systems |

Key pitfalls to avoid:

1. **A 2.x bucket is not identical to a 1.x `CREATE DATABASE` statement.** A bucket serves as a container holding data and retention in 2.x. A 3 Core "database" is the write target unit of the v3 API.
2. **3 Core SQL is not Flux.** The `from(bucket:) |> ...` syntax runs with Flux in 2.x; InfluxDB 3 Core does not support Flux.
3. **Compatibility APIs do not mean identical features.** For example, InfluxDB 3 Core allows using the v2 write API with a `bucket` parameter, but that parameter actually names a *3 Core database*.
4. **Performance rules depend on the engine.** High-cardinality tag limits from TSM cannot be applied to the Parquet engine with the same formula.
5. **Retention and query limits are two different concepts.** According to current documentation, InfluxDB 3 **Core** limits the time span of each query to around **72 hours** (which can be a historical slice, not only the newest data). This limit does not mean data automatically expires after 72 hours. Check deployment policies/editions when long-range queries are needed.

### 4.1. Equivalent Queries in Different Languages

Assume `sensor_reading` with tag `site=plant_a` and field `temperature_c`.

**InfluxQL — for InfluxDB 1.x** (or environments providing InfluxQL compatibility):

```sql
SELECT MEAN("temperature_c") AS "mean_temp"
FROM "sensor_reading"
WHERE "site" = 'plant_a' AND time >= now() - 1h
GROUP BY time(5m)
```

- `MEAN` aggregates points in each 5-minute window.
- `WHERE time >= ...` bounds the time range, avoiding unnecessary data scans.
- In 2.x, if you want to use InfluxQL, you must configure **DBRP mapping** for the bucket as required by the environment.

**Flux — for InfluxDB 2.x OSS** (assuming bucket `iot_raw` has been created):

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r._field == "temperature_c" and
    r.site == "plant_a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "mean_temp_5m")
```

In Flux's result model, `_measurement` and `_field` identify the measurement/field, `_time` is the timestamp, and `_value` is the selected value. `aggregateWindow` produces windowed aggregates; by default, the result timestamp may be the window end time.

**SQL — for InfluxDB 3 Core/Enterprise** (assuming the database has table `sensor_reading`):

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS mean_temp,
  MAX(temperature_c) AS max_temp,
  COUNT(*) AS point_count
FROM sensor_reading
WHERE site = 'plant_a'
  AND time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY window_start;
```

In 3 Core, the table has a `time` column and columns for each tag/field. `DATE_BIN` bins timestamps to the start of each window, and `AVG`, `MAX`, `COUNT` aggregate each group. You can query via `influxdb3 query`, the `/api/v3/query_sql` API, or supported clients.

**Choose tools based on the actual deployment, not the generic "InfluxDB" name.** A Flux query that works on OSS 2.x cannot be copied verbatim to InfluxDB 3 Core.

## 5. Minimal Hands-On Lab: Writing and Reading Data on InfluxDB 3 Core

This section uses **InfluxDB 3 Core** and the `influxdb3` CLI, run after you have installed and started the server with an **admin token**. By Core default, the local server is typically at `http://127.0.0.1:8181`. Do not use this URL for a service running on another host; use your actual URL.

**Step 1 — Set connection and token.** The commands below use bash/zsh; replace the token with your installation's value. In production, load tokens from a secret manager rather than hardcoding them in scripts or committing them to Git.

```bash
export INFLUXDB3_HOST_URL="http://127.0.0.1:8181"
export INFLUXDB3_AUTH_TOKEN="YOUR_ADMIN_TOKEN"
```

**Step 2 — Create a database with a 30-day retention period.**

```bash
influxdb3 create database --retention-period 30d iot_lab
```

This is **InfluxDB 3 Core** syntax, not 2.x's `influx bucket create`. In **3 Core**, the retention period is set when creating the database and **cannot be edited directly afterward**; to change it, create a new database and migrate the data. In Enterprise, retention management capabilities differ from Core.

**Step 3 — Write three current observations.** The commands below intentionally **omit timestamps** so the server assigns the write time. This is convenient for an immediate demo on a freshly installed system; in production, devices should usually send the actual measurement time.

```bash
influxdb3 write --database iot_lab \
  'sensor_reading,device_id=s01,site=plant_a temperature_c=23.5,humidity_pct=61.2'
influxdb3 write --database iot_lab \
  'sensor_reading,device_id=s02,site=plant_a temperature_c=29.1,humidity_pct=58.8'
influxdb3 write --database iot_lab \
  'sensor_reading,device_id=s03,site=plant_b temperature_c=25.0,humidity_pct=56.4'
```

The points have tags `device_id`, `site`, and fields `temperature_c` and `humidity_pct`. In InfluxDB 3 Core, the table `sensor_reading` is created from the ingested data (default implicit schema).

**Step 4 — Retrieve points from the last 1 hour:**

```bash
influxdb3 query --database iot_lab \
  "SELECT time, device_id, site, temperature_c
   FROM sensor_reading
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"
```

Verification: you should expect to see three `device_id`s with their corresponding temperatures (assuming the writes succeeded and data has not expired). The ordering of rows with identical timestamps should not be assumed based solely on tags.

**Step 5 — Compute average by site:**

```bash
influxdb3 query --database iot_lab \
  "SELECT site, COUNT(*) AS observations,
          AVG(temperature_c) AS avg_temp
   FROM sensor_reading
   WHERE time >= now() - INTERVAL '1 hour'
   GROUP BY site
   ORDER BY site"
```

With exactly the three points from step 3 and no older points in `iot_lab`, the result contains:
- `plant_a`: two points, average temperature **26.3°C** = (23.5 + 29.1) / 2.
- `plant_b`: one point, average temperature **25.0°C**.

If the result differs, check whether Telegraf or another application is writing additional points into the database.

### 5.1. What Differs When Deploying InfluxDB 2.x?

The example below is **only for InfluxDB 2.x OSS**, assuming an instance at `http://localhost:8086`, organization `factory`, bucket `iot_raw`, an API token with write permission, and `INFLUX_TOKEN` exported. Create a 30-day bucket using a configured CLI:

```bash
influx bucket create --name iot_raw --org factory --retention 720h
```

Write a current point via the v2 API (without a timestamp, the ingest time is used):

```bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=factory&bucket=iot_raw" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_reading,device_id=s01,site=plant_a temperature_c=23.5,humidity_pct=61.2'
```

Query with **Flux** as in section 4.1 using `from(bucket: "iot_raw")`. Do not use 3 Core's `influxdb3 query`/`SQL` to query a 2.x OSS server directly.

### 5.2. What Differs When Maintaining InfluxDB 1.x?

Example **strictly for InfluxDB 1.x**, executed in the `influx` shell or an InfluxQL-capable tool with appropriate admin privileges:

```sql
CREATE DATABASE iot_lab;
CREATE RETENTION POLICY "thirty_days" ON "iot_lab"
DURATION 30d REPLICATION 1 DEFAULT;
```

Write via the `/write?db=iot_lab` endpoint (adding authentication credentials depending on configuration). Query with **InfluxQL** as in section 4.1. This is not database/bucket creation syntax for 2.x or 3 Core.

## 6. Collecting Metrics with Telegraf

Calling the API directly fits custom-built applications, but for CPU, RAM, disk, MQTT, devices, and hundreds of metric sources, an agent like **Telegraf** collects and forwards data via configuration:

- **Input plugin:** reads metric sources (e.g., `inputs.cpu`, `inputs.mem`, `inputs.mqtt_consumer`).
- **Processor/aggregator** (optional): filters, adds tags, transforms, or aggregates.
- **Output plugin:** writes to a destination (InfluxDB or another system).

Example **Telegraf version 1.38 or later → InfluxDB 3 Core**. Create/edit `telegraf.conf`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "iot_lab"
```

When running Telegraf, the `INFLUXDB3_AUTH_TOKEN` environment variable must hold a valid value; token interpolation here is handled by **Telegraf**. Database `iot_lab` already exists from section 5. Run `telegraf --config telegraf.conf --test` to verify sample collection (test mode does not send data to outputs), then run `telegraf --config telegraf.conf` to collect and ship metrics continuously. After a few cycles, query the `cpu` table, for example:

```bash
influxdb3 query --database iot_lab \
  "SELECT time, cpu, usage_user, usage_system
   FROM cpu
   WHERE time >= now() - INTERVAL '10 minutes'
   ORDER BY time DESC
   LIMIT 10"
```

Output column names depend on the input plugin and configuration options; with standard `inputs.cpu`, fields `usage_user`/`usage_system` and tag `cpu` represent CPU metrics/sources.

**Match the output plugin to the version:**

| Write Target | Telegraf Output | Notes |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | Uses 1.x-compatible API |
| InfluxDB 2.x OSS | `[[outputs.influxdb_v2]]` | Configure `urls`, `token`, `organization`, `bucket` |
| InfluxDB 3 Core, Telegraf ≥ 1.38 | `[[outputs.influxdb_v3]]` | Configure `urls`, `token`, `database` |
| InfluxDB 3 Core, older Telegraf | `[[outputs.influxdb_v2]]` or `[[outputs.influxdb]]` | Uses compatible endpoint; v2 output `bucket` is the **3 Core database** name, `organization=""` |

In production, tune `interval` and `flush_interval` according to latency requirements, batch size, and resources. Avoid logging secrets; set appropriate timeouts, buffers, and bounded retries. Extended network outages require an external queue/buffer strategy if metric loss is unacceptable.

## 7. Retention, Aggregation, and Alerting: Turning Records into Operational Value

### 7.1. Data Retention Policies

Suppose each sensor sends 1 point/10 seconds, with 1,000 sensors:

| Dataset | Resolution | Illustrative Retention | Purpose |
| --- | --- | --- | --- |
| `iot_raw` | One point/10 seconds | 7–30 days | Investigate recent anomalies |
| `iot_5m` | Avg, max, count every 5 minutes | 90 days | Dashboards and shift analysis |
| `iot_hourly` | Avg, max, count every hour | 1–3 years | Trends, long-term reporting |

These intervals are **design examples**, not defaults or optimal settings for every system. You must assess query needs, retention obligations, cost, resolution, and recovery strategies when deciding.

- **InfluxDB 1.x:** uses *retention policies*; can use *continuous queries* (CQ) or external pipelines to build summary tables.
- **InfluxDB 2.x:** retention belongs to a *bucket*; can use *Flux tasks* to periodically aggregate and write to another bucket.
- **InfluxDB 3 Core:** retention belongs to a *database*; when created with `--retention-period 30d`, data expires according to policy. In **Core**, retention cannot be changed directly after database creation. Use *Processing Engine plugins/triggers* or external jobs for aggregation; do not assume Flux tasks exist.
- **Enterprise/Cloud editions:** features and limits may differ from OSS/Core; always check the exact deployment documentation.

An `AVG` query over raw data **only returns aggregated results at query time**—it does not automatically persist results as a new series. To retain aggregated data long-term, you must design a job that writes output, along with its destination, schedule, and retention policy.

### 7.2. Good Alerts Pay Attention to Time Windows and Missing Data

For example, the condition "temperature above 30°C" is ambiguous. It has at least three interpretations:

1. **Any single point** > 30°C: reacts quickly but is prone to false positives from noise.
2. **5-minute average** > 30°C: smooths noise but hides brief spikes.
3. **All or most points within 5 minutes** > 30°C: closer to "continuously," but requires checking a minimum sample count.

For safe deployment, also define evaluation interval, severity, pending duration, hysteresis (e.g., trigger at 30°C, resolve below 28°C), late-data handling, and **no-data** handling. If a gateway loses connectivity, "no points" must be detected separately rather than inferred as a safe temperature.

**Distinguish mechanisms by version:** 2.x OSS has *checks → notification rules → endpoints*; 3 Core has *Processing Engine plugins/triggers* or can feed external alerting systems like Grafana/custom apps. InfluxDB 1.x typically pairs with Kapacitor or external alerting systems. A SQL `AVG` query alone does not send alerts; a component must evaluate conditions and dispatch notifications.

### 7.3. Operational Optimization by Root Cause

| Symptom | What to Check | Approach |
| --- | --- | --- |
| Slow dashboard queries | Query scanning too long a time span, too many sources, too many columns | Narrow time range, filter tags, select only needed columns, use aggregated data |
| Slow ingestion / dropped points | Burst writes, batching, timeouts, connections, queues, 4xx/5xx errors | Monitor logs and throughput, inspect retries/buffers, balance intervals |
| Rising storage cost | Sampling frequency, long retention, unused fields | Measure points/day, design retention and downsampling |
| Anomalous historical values | Wrong precision, device clock skew, time zones, backfilled data | Inspect timestamps in UTC and API precision |
| Difficult-to-query schema | Inconsistent tags/fields, column name conflicts, too many columns | Standardize naming and field types upfront |
| Legacy system OOM from series | High tag cardinality in TSM 1.x/2.x | Inspect tag combination counts, drop unnecessary unique-value tags |
| Unpredictable overwrites on 3 Core | Duplicate writes with same table+tags+time | Use distinct timestamps for distinct events; avoid assuming last-write-wins |

For InfluxDB 3 Core, data passes through the **write-ahead log (WAL)**, query buffer/cache, and durable **Parquet** files. When reviewing durability, understand the deployment's WAL sync and backup policies. Async write options that reduce response latency may trade off durability guarantees; do not enable them merely for faster benchmarks. The detailed mechanisms of InfluxDB 1.x/2.x based on TSM differ from 3.x.

## 8. Common Conceptual Mistakes

**"InfluxDB is a SQL system identical to PostgreSQL."** — False. InfluxDB 3 supports SQL for time-series workloads, but its model, storage, transactional features, and update operations are not like a general-purpose RDBMS.

**"Tags and fields only differ in syntax."** — False. Tags describe data dimensions; fields carry observed values. Choosing wrongly makes queries awkward and, especially in TSM 1.x/2.x, can hurt performance.

**"Timestamps don't matter because the server assigns them."** — Only temporarily acceptable for demos/live metrics at write time. For sensors that go offline and backfill, measurement time must be preserved.

**"A 30-day retention automatically gives 5-minute averages after 30 days."** — False. Retention deletes expired data; aggregation requires a separate step.

**"Flux can be used on every version."** — False. Flux is tied to 2.x and corresponding products; InfluxDB 3 Core uses SQL/InfluxQL.

**"A v2 API on a 3 Core server proves the server is InfluxDB 2.x."** — False. Compatibility endpoints can exist on a different engine.

**"Rewriting the same timestamp to fix a field always keeps the new value."** — False for InfluxDB 3 Core; writing duplicate fields can yield non-deterministic results.

## 9. Self-Check Exercises

**Exercise 1 — Schema design.** You need to store per-minute power consumption for 200 meters across three buildings. Propose measurement/table, tags, fields, and timestamp. Hint: `power_usage`; tags `meter_id`, `building`; fields `power_kw`, `energy_kwh`; timestamp is the sampling time. Clarify whether `energy_kwh` is a cumulative reading or interval consumption before deciding to take an average or a difference.

**Exercise 2 — Data volume check.** If 200 meters send one point every 60 seconds, how many points are generated in 7 days? Answer: `200 × 60 × 24 × 7 = 2,016,000` points (excluding retransmitted or missing points).

**Exercise 3 — Precision bug analysis.** A device sends `1704067200` (seconds) to the v2 API but omits `precision=s`. If the endpoint defaults to nanoseconds, the timestamp resolves near the Unix epoch, causing "last 1 hour" queries to return no data. Native v3 API has auto-detection, but passing precision explicitly is still recommended.

**Exercise 4 — Alert definition.** The goal is to alert when warehouse temperature stays > 8°C continuously for 5 minutes. Write at least three check conditions: a 5-minute window, sufficient sample count relative to expected cadence, and handling of missing points. Discuss the trade-off between `MAX`, `AVG`, and counting the fraction of points exceeding the threshold.

**Exercise 5 — Choosing version-appropriate queries.** For InfluxDB 2.x OSS, start with `from(bucket:...)` in Flux; for InfluxDB 3 Core, use `SELECT ... FROM ... WHERE time ...` in SQL; for 1.x, use InfluxQL. Explain why copying queries across versions can fail even when field names stay the same.

## 10. Core Knowledge Summary

InfluxDB solves **continuous write and time-based query** problems for metrics, sensor data, and structured event streams. Good design starts from the **questions to answer**, sampling frequency, **tag/field** classification, and true timestamps. Every operational query should specify a **time range**; aggregation reveals trends but must retain appropriate statistics so anomalous spikes are not hidden. Retention reduces storage cost, while downsampling and alerting must be organized into explicit processing pipelines.

In real deployments, the first deciding factor is **whether you are running InfluxDB 1.x, 2.x, or 3 Core/Enterprise**. From there, choose the right database/bucket/table model, InfluxQL/Flux/SQL language, write endpoint, Telegraf output, and retention policy. The learning goal of this overview is to grasp the concepts and choose the right tools; subsequent lessons delve into schema design, query optimization, retention policies, Telegraf, and alerting.

## Official References

The links below correspond to specific versions; always verify against the running version when configuring production systems.

1. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — points, tags/fields/time, duplicate writes.
2. [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — schema, cardinality, tags/fields.
3. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/write-data/) — v3 API, v1/v2 compatibility, and precision.
4. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) and [SQL time functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — SQL, InfluxQL, `DATE_BIN`, and query limits.
5. [InfluxDB 3 Core — Create database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — retention and Core limitations.
6. [InfluxDB 3 Core — Telegraf configuration](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) — v3/v2/v1 outputs and Telegraf versions.
7. [InfluxDB 2.x OSS — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/flux/), and [Buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — 2.x model and syntax.
8. [InfluxDB 2.x OSS — Monitoring and alerting](https://docs.influxdata.com/influxdb/v2/monitor-alert/) — checks and notification rules.
9. [InfluxDB 1.x OSS — Line protocol](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) and [Retention policies](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — 1.x fundamentals.
