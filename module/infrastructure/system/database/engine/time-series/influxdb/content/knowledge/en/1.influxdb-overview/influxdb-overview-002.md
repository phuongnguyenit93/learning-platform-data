# Relationship Between Data Sources, Data Points, Time Series, and Queries

> **Chapter:** InfluxDB Overview  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, Telegraf, retention, alerting, and operational optimization.

## 1. From Real-World Observations to Questions That Need Answers

Imagine a building with temperature and humidity sensors across multiple rooms. Every minute, sensors send measurements to a monitoring system. Operators ask: **"In the past 15 minutes, what was the average temperature per room in Hanoi?"**. To answer this, the system must properly organize source, time, value, and context:

1. **Data source:** the sensor, application, host, network device, service, or collector producing observations.
2. **Data point:** an observation containing a measurement/table, tags, at least one field, and a timestamp.
3. **Time series:** multiple measurements belonging to the same context, ordered over time; each field can form a value sequence to analyze.
4. **Query:** select time, select source, select field, then compute aggregates or detect notable events.

```mermaid
flowchart LR
    A["Sources: sensors / hosts / apps"] --> B["Telegraf / SDK / HTTP"]
    B --> C["Points in line protocol"]
    C --> D["InfluxDB: database / bucket"]
    D --> E["Query: time + tags + fields"]
    E --> F["Charts and reports"]
    E --> G["Threshold checks and alerts"]
```

**A source is not synonymous with a measurement or a series.** One host can emit multiple measurements such as CPU, RAM, and network; one `environment` measurement can hold readings from thousands of sensors. A point's schema is what connects physical sources to business queries.

After this lesson, you should be able to explain: (1) what constitutes a point; (2) when two points belong to the same series; (3) what filters and aggregations a business question translates into; (4) why the same data has different query syntax across InfluxDB 1.x, 2.x, and 3.

## 2. Anatomy of a Point in Line Protocol

InfluxDB ingests data using **line protocol**, where each line describes one point:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

A fixed example for analysis:

```text
environment,site=hn,room=A temperature_c=24.0,humidity_pct=60i 1735689600000000000
environment,site=hn,room=A temperature_c=26.0,humidity_pct=58i 1735689660000000000
environment,site=hn,room=B temperature_c=30.0,humidity_pct=55i 1735689600000000000
environment,site=hcm,room=A temperature_c=28.0,humidity_pct=63i 1735689600000000000
```

The first two timestamps correspond to **2025-01-01T00:00:00Z** and **2025-01-01T00:01:00Z** at nanosecond precision. The 2025 epoch is used solely so calculations can be verified by hand; when practicing, consider your retention and active storage window.

| Component | First-Line Example | Meaning |
| --- | --- | --- |
| **Measurement** (1.x/2.x); **table** (3.x) | `environment` | Groups observations of the same type |
| **Tag set** | `site=hn,room=A` | Context for identification and grouping |
| **Field set** | `temperature_c=24.0,humidity_pct=60i` | Measured values: float temperature and integer humidity |
| **Timestamp** | `1735689600000000000` | UTC observation time, expressed as epoch nanoseconds |
| **Point** | Entire line | One observation; can carry multiple fields |

### Tags, Fields, and Timestamps Have Distinct Roles

- **Tags:** string key–value pairs, e.g., `site=hn`, `room=A`, `host=web-01`. In InfluxDB 1.x/2.x using TSM, tags are indexed, making them suitable for filtering and grouping; however, tags with too many distinct values increase series cardinality.
- **Fields:** metrics or values to analyze, e.g., temperature, humidity, CPU usage, request count. Line protocol data types include float (`24.0`), integer (`60i`), boolean (`true`), and string (`"ok"`). In 1.x/2.x TSM, field values are not indexed like tags.
- **Timestamp:** describes *when the measurement occurred*. Late-arriving data should preserve the actual observation time when available. When sending timestamps in seconds (`s`), milliseconds (`ms`), microseconds (`us`), or nanoseconds (`ns`), declare the matching precision in the write command/API; do not let seconds be misinterpreted as nanoseconds.

Examples of data types and escaping:

```text
environment,site=hn,room=A temperature_c=24.5 1735689600000000000
environment,site=hn,room=A samples=3i,healthy=true,status="ok" 1735689660000000000
environment,site=ho\ chi\ minh,room=Lab\ 1 temperature_c=27.1 1735689720000000000
```

In line protocol, `3i` is an integer while `3` without a suffix is a float; string fields require double quotes, and spaces in tag values must be escaped with `\ `. Every point requires **at least one field**. Omitting the timestamp causes the server to assign the ingest time: convenient for testing the ingest pipeline, but potentially semantically wrong when source data arrives late.

**An absent field is different from a field with value 0.** If a sensor only sends `temperature_c` in a given minute, never implicitly assume `humidity_pct=0`. This directly affects averages, gap detection, and missing-data alerts.

## 3. How Do Points Form a Time Series?

The four example lines contain **three distinct measurement + tag set combinations**:

| Series Key under InfluxDB 2.x TSM | Present Timestamps | `temperature_c` Field Sequence |
| --- | --- | --- |
| `environment,site=hn,room=A` | 00:00 and 00:01 UTC | `[24.0, 26.0]` |
| `environment,site=hn,room=B` | 00:00 UTC | `[30.0]` |
| `environment,site=hcm,room=A` | 00:00 UTC | `[28.0]` |

The two lines for Hanoi room A share the same series key but have different timestamps; they form the temperature series `(00:00, 24.0) → (00:01, 26.0)`. The humidity field in the same two points forms another sequence: `(00:00, 60) → (00:01, 58)`. Thus, distinguish **point count**, **tag combination count**, and **per-field value streams**:

- Four line protocol lines are **four points**.
- There are **three series keys** under the InfluxDB 2.x TSM definition (measurement + tag set).
- There are **six field streams** when tracking `temperature_c` and `humidity_pct` separately for each tag set.

> **Note on terminology differences between 1.x and 2.x:** InfluxDB 1.x defines a *series* as measurement + tag set **+ field key** (six field series in the example); InfluxDB 2.x TSM describes a *series key* as measurement + tag set (three keys in the example). When reporting cardinality or comparing versions, state which definition is being used. InfluxDB 3 organizes tables/columns differently from TSM, so do not extrapolate 1.x/2.x indexing algorithms onto 3.x.

### Duplicate Timestamps and Retries

A point is identified by **measurement/table + tag set + timestamp**; differing field values do not make a point "new" if this identity key matches. Two messages resent after a network failure may share the same key:

- **InfluxDB 1.x/2.x TSM:** merges field sets of points with matching keys; on field-name collision, the later write's value replaces the earlier value.
- **InfluxDB 3 Core:** may merge fields, but **does not guarantee last-write-wins** when both key and field collide. Overwrite outcomes can be non-deterministic; do not build state-update features by overwriting the same timestamp in 3 Core.

If two distinct observations fall into the same second because the source only emits second-level timestamps, they risk key collisions. Choose a precision matching the device's actual resolution, control retries/deduplication, and use an **append-only** model (a new timestamp for each new change) when storing state events.

## 4. Schema Design Starts from Query Questions

For the problem "average temperature per minute for each room in Hanoi over the last 15 minutes," each part of the query maps directly to the point model:

| Question to Answer | Data Component | Example |
| --- | --- | --- |
| What kind of observation? | Measurement/table | `environment` |
| At which site? | Tag filter | `site = 'hn'` |
| Grouped by what? | Grouping tag | `room` |
| Which value to compute? | Field to read | `temperature_c` |
| Over which span? | Time range | Last 15 minutes |
| At what chart resolution? | Aggregation window | Every 1 minute, using `mean/avg` |

Across the entire **00:00–00:02 UTC** range, the average temperature of Hanoi room A is **(24 + 26) / 2 = 25°C**; room B is **30°C**. When aggregated into **1-minute** windows, room A produces two points—**24°C and 26°C**—rather than a single 25°C point. **Changing window width** alters the chart output without modifying the underlying raw data.

Structures to avoid:

| Poor Schema Choice | Consequence | Better Model |
| --- | --- | --- |
| Measurement `temperature_room_A_hn` | Hard to query multiple rooms or sites together | Measurement `environment`, tags `room` and `site` |
| Tag `temperature=24.013245` | Explodes new tag values; TSM cardinality spikes rapidly | Float field `temperature_c` |
| New `request_id` tag per request | Bloats TSM index/series | Depending on need, use a field or a log/event system; evaluate separately for InfluxDB 3 |
| Fields `host_01_usage`, `host_02_usage` | Schema grows columns with host count, hard to group | Tag `host` and field `usage` |
| Server receipt time as timestamp despite late sensors | Shifts analysis windows | Use event timestamp and monitor clock skew |

In InfluxDB 3, tags and fields are table columns; tag and field names must not collide. InfluxDB 3 has a different architecture from TSM, yet you should still avoid overly wide tables, excessive columns, or dimension values that do not serve queries.

## 5. Same Data Model, Query Syntax Changes Across Generations

| Property | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Storage container | `database` + retention policy | `organization` + `bucket` (with retention) | `database`, database-level retention |
| Point group name | Measurement | Measurement | Table |
| Query language in lesson | **InfluxQL** | **Flux** (InfluxQL compatibility available when configured) | **SQL** or **InfluxQL**; **Flux is not supported** |
| Typical field shape in results | Columns named by field | `_field` / `_value` | Dedicated field columns in table |
| Telegraf output | `outputs.influxdb` | `outputs.influxdb_v2` | `outputs.influxdb_v3` (Telegraf ≥ 1.38), or compatible API |

For direct comparison, the three queries below all ask for **average temperature per room in Hanoi during 00:00–00:02 UTC on 2025-01-01**. Assume the sample data has been loaded into the respective container and has not expired.

### 5.1. InfluxDB 1.x: InfluxQL

Assume database `building` is selected and contains measurement `environment`:

```sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:02:00Z'
  AND "site" = 'hn'
GROUP BY "room"
```

Group `room=A` yields **25°C**, `room=B` yields **30°C**. For per-minute results, replace the room-only grouping with `GROUP BY time(1m), "room" fill(none)`. In InfluxQL, the field name appears directly inside `MEAN()`, unlike Flux's field selection model.

### 5.2. InfluxDB 2.x: Flux

Assume data is written to bucket `building`:

```flux
from(bucket: "building")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:02:00Z)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r._field == "temperature_c")
  |> group(columns: ["room"])
  |> mean()
  |> yield(name: "avg_temperature_c")
```

Flux filters the field via `_field == "temperature_c"` and computes over `_value`. `group(columns: ["room"])` groups across filtered site values; in this example only `site=hn` exists. To build a per-minute chart, replace `group(...) |> mean()` with `aggregateWindow(every: 1m, fn: mean, createEmpty: false)`; keep the `room` tag in the default group key if you want rooms separated.

### 5.3. InfluxDB 3 Core: SQL

Assume database `building` where line protocol has created table `environment`:

```sql
SELECT room, AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time < TIMESTAMP '2025-01-01T00:02:00Z'
  AND site = 'hn'
GROUP BY room
ORDER BY room;
```

InfluxDB 3 SQL references the `temperature_c` column directly. To get **per-minute averages** by room:

```sql
SELECT DATE_BIN(INTERVAL '1 minute', time) AS minute,
       room,
       AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time < TIMESTAMP '2025-01-01T00:02:00Z'
  AND site = 'hn'
GROUP BY 1, room
ORDER BY minute, room;
```

`DATE_BIN` produces the start timestamp of each window, and `GROUP BY 1` refers to the first `SELECT` expression. The 00:00 bucket has A=24 and B=30; the 00:01 bucket has only A=26. Do not treat B's missing point at 00:01 as B=0.

**Note on InfluxDB 3 Core limits:** under default query configuration, a single query's time range is typically bounded to roughly **72 hours** based on the number of Parquet files accessible (exact limits depend on configuration and file layout). This is **not** a 72-hour data deletion rule: database retention is a separate mechanism. You can query a short historical slice if the data is still retained; long-history workloads must evaluate edition limits and resource costs before increasing configuration limits.

## 6. Collecting Real Data with Telegraf

Telegraf is a metric collection and forwarding agent following the **input → processor/aggregator (optional) → output** pipeline. Inputs connect to sources; outputs write to InfluxDB; the emitted metric structure determines measurements, tags, and fields. A single system can combine CPU, Docker, HTTP, MQTT, or SNMP inputs and send to one or more outputs.

### 6.1. Host Experiment: Telegraf → InfluxDB 2.x

Assume InfluxDB 2.x OSS is running at `http://localhost:8086`, with organization `ops`, bucket `ops_metrics`, a write token, and Telegraf installed. Minimal `telegraf.conf`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldpass = ["usage_idle", "usage_user", "usage_system"]

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops"
  bucket = "ops_metrics"
```

The `inputs.cpu` plugin produces measurement `cpu`; with `percpu=false` and `totalcpu=true`, tag `cpu=cpu-total` represents aggregate CPU; fields like `usage_idle` are percentages. Telegraf reads the token from the `INFLUX_TOKEN` **environment variable**—never commit real tokens to files.

Run `telegraf --config telegraf.conf --test` to inspect whether the input generates metrics; test mode mainly validates inputs and **does not prove DB writes succeeded**. Next, start the write stream via `telegraf --config telegraf.conf` or the host's Telegraf service. Check logs to confirm outputs have no connection, token, or batch write errors.

Query to inspect the **latest data** in InfluxDB 2.x:

```flux
from(bucket: "ops_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> filter(fn: (r) => r.cpu == "cpu-total")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

This flow illustrates the practical relationships: the **host** is the source; each collection is a **point**; `cpu=cpu-total` points link into a **series**; Flux filters the `usage_idle` field and aggregates by minute for charting.

### 6.2. When Using InfluxDB 3 Core

Keep the same CPU input config and replace the **output block** above with the following when running InfluxDB 3 Core at `http://localhost:8181`:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ops_metrics"
```

The `outputs.influxdb_v3` plugin uses InfluxDB 3 Core's native write API and **requires Telegraf 1.38 or later**. For older Telegraf versions, InfluxDB 3 Core also supports the v2-compatible write API; configure `outputs.influxdb_v2` with `organization = ""` and `bucket = "ops_metrics"` (bucket maps to the InfluxDB 3 Core database). Always choose the configuration matching your deployed variant and version.

SQL query to view the same CPU series in InfluxDB 3 Core:

```sql
SELECT DATE_BIN(INTERVAL '1 minute', time) AS minute,
       cpu,
       AVG(usage_idle) AS avg_usage_idle
FROM cpu
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND cpu = 'cpu-total'
GROUP BY 1, cpu
ORDER BY minute;
```

In InfluxDB 1.x, the corresponding Telegraf output is `outputs.influxdb` with the appropriate `database` and URL; InfluxQL can query similarly:

```sql
SELECT MEAN("usage_idle")
FROM "cpu"
WHERE time >= now() - 15m AND "cpu" = 'cpu-total'
GROUP BY time(1m), "cpu" fill(none)
```

**Empty query results should be traced backward along the pipeline:** (1) Does Telegraf input produce metrics? (2) Does output log HTTP/token/timeout errors? (3) Is the bucket or database name correct? (4) Do written points fall within the query's time range and active retention? (5) Do measurement, tag, and field names match the actual data? This separates ingestion bugs from query bugs so you don't rewrite queries while the source isn't sending data.

## 7. Sensors, Metrics, and Events: Same Structure, Different Questions

| Source Type | What One Point Represents | Example Tags | Example Fields | Query Questions |
| --- | --- | --- | --- | --- |
| Environmental sensors | One sensor reading | `site`, `room`, `device` | `temperature_c`, `humidity_pct` | Averages, high/low peaks, signal loss |
| Host/service metrics | One resource sample | `host`, `service`, `env` | `cpu_usage_pct`, `memory_used_bytes` | Trends, p95 (if metric type supports it), threshold breaches |
| Application events | One timestamped state transition/event | `service`, `status` | `duration_ms`, `message` | Error rates, latest events, state transitions |

An event example can be represented as:

```text
job_event,service=billing,status=failed duration_ms=201i,message="timeout" 1735689600000000000
job_event,service=billing,status=success duration_ms=115i,message="ok" 1735689660000000000
```

Here `status` has a small, stable value set, making it suitable as a tag if frequently filtered by status; `duration_ms` is a numeric field for averages or percentiles. For events with near-unique IDs, do not blindly turn `event_id` into a tag in InfluxDB 1.x/2.x TSM. Also distinguish **when the event occurred** from **when the collector received it**; the two timestamps can diverge under unstable networks.

## 8. Series-Based Retention, Aggregation, and Alerting

Operational telemetry architectures rarely keep full detail forever. For example, raw 10-second data helps short-term incident debugging; 5-minute/1-hour averages, max, min, or counts fit long-term reporting. Before aggregating, preserve units, semantics, and grouping dimensions: **per-room average temperature** differs from **average across all rooms**.

| Generation | Retention Management Unit | Notes |
| --- | --- | --- |
| InfluxDB 1.x | Database-bound retention policy | Data older than `DURATION` can be dropped per policy |
| InfluxDB 2.x | Bucket retention | A bucket represents both storage location and retention period |
| InfluxDB 3 Core | Database retention | Infinite by default if unconfigured; expired points are hidden from queries before physical cleanup completes |

Never copy retention syntax mechanically across generations. Specifically in **InfluxDB 3 Core**, `none` means infinite retention; `0d` does **not** mean keep forever as commonly understood in 1.x/2.x—instead it expires data at query time. **Retention** also differs from the **per-query time-range limit** noted in section 5.

### How Do Queries and Alerts Relate?

Alert rules typically evaluate query results periodically:

```text
New point -> Stored by timestamp -> Query/aggregate (e.g., 5 min)
                                 -> Compare threshold and duration
                                 -> Send notification, store history
```

**Business logic** example (not product syntax): "Alert if a room's 5-minute average temperature exceeds 30°C for three consecutive evaluation cycles," and "alert on connection loss if no new point arrives from a sensor for more than 3 minutes." These two conditions must be separated because **missing data ≠ 0°C**. Pending durations or hysteresis should also be used so oscillating values near the threshold do not fire hundreds of alerts.

**InfluxDB 2.x OSS** provides the `Checks → Notification Rules → Notification Endpoints` alerting pipeline: checks run queries and write statuses, and notification rules turn statuses into alerts. For **1.x**, Kapacitor or external monitoring platforms can be used. For **InfluxDB 3**, alerting mechanisms/integrations depend on the specific product and edition; external alerting systems can query InfluxDB. Do not assume all generations share the same built-in alerting UI or features.

## 9. Performance and Common Modeling Mistakes

1. **Filter by time early.** Scanning full history is I/O-heavy; restrict to 15 minutes, 1 hour, or a specific reporting interval before computing.
2. **Choose meaningful dimensions as tags.** In 1.x/2.x TSM, tags are indexed, useful for filtering/grouping, but too many combinations cause high cardinality. With InfluxDB 3, consider column counts, table width, and query shapes rather than copying all TSM assumptions verbatim.
3. **Select only relevant fields.** Temperature and humidity have different units and cannot be averaged together simply because they share a point.
4. **Downsample purposefully.** To plot one month of 10-second data, use window aggregations such as Flux `aggregateWindow()`, InfluxQL `GROUP BY time()`, or InfluxDB 3 SQL `DATE_BIN()`.
5. **Keep types and units consistent.** Names like `temperature_c` or `bytes_used` prevent mixing °C/°F or bytes/MB; never switch a field from float to string across writes.
6. **Monitor freshness and the write path.** Watch Telegraf errors, timeouts, tokens, queues, source clock skew, disk, and memory. A query can be valid yet still return incomplete results due to ingestion failures.
7. **Do not use duplicate point keys as update records.** Especially on InfluxDB 3 Core, field overwrite precedence is not guaranteed; state-change events should be written as new points.

## 10. Self-Check Practical Exercise

A sensor sends temperature every **10 seconds**, measuring continuously for **1 hour** starting at 00:00 and ending before 01:00. Data goes into measurement/table `environment`, tags `site=hn,room=A`, field `temperature_c`. Answer and verify with a query matching your version:

1. **How many points?** Assuming no lost samples, there are `3600/10 = 360` points in 1 hour.
2. **How many series?** Under InfluxDB 2.x TSM, one series key (measurement + two fixed tags); under 1.x's per-field view, one `temperature_c` series. Adding `humidity_pct` to the same point keeps the point count at 360 while adding one field stream.
3. **What is needed to plot a 5-minute average?** Filter a 1-hour time range, filter `site` and `room`, select `temperature_c`; group into 5-minute windows and compute `mean/avg`. With 360 samples, each window has 30 measurements and the full span yields 12 aggregated points if data is uniform.
4. **How to alert on a silent sensor?** Check the latest point's timestamp against evaluation time; if more than 3 minutes pass with no new point, emit a missing-data signal. Never turn gaps into 0.
5. **What if two distinct points share a timestamp due to rounding to seconds?** They can collide on key. Maintain appropriate timestamp resolution or redesign event identification; do not rely on overwrites to preserve the last value in 3 Core.
6. **What changes when migrating from InfluxDB 2.x to 3 Core?** Preserve tags/fields/time semantics but rewrite Flux into supported SQL or InfluxQL; verify column schema, retention, ingest capability, and target query limits.

## 11. Key Takeaways

- A **source** emits observations; a **point** packages context and values at a timestamp; a **series** links values over time; a **query** answers questions by filtering and aggregating points.
- **Tags** describe objects/groups, **fields** hold measurements, and **timestamps** specify when. Choose them according to filter, group, and aggregation needs.
- **InfluxDB 1.x: InfluxQL; 2.x OSS: Flux; 3 Core: SQL/InfluxQL.** Flux is not used directly in InfluxDB 3.
- **Telegraf, retention, and alerting** are continuations of the same data model: valid inputs, accurate timestamps, and well-formed queries are all required for trustworthy charts and alerts.

### Official References

- [InfluxDB 1 OSS — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/): measurements, series, tags, fields, retention policies.
- [InfluxDB 2 OSS — Data elements](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/) and [Query fields and tags with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/): series keys, buckets, `_field` / `_value`.
- [InfluxDB 2 OSS — Monitoring and alerting](https://docs.influxdata.com/influxdb/v2/monitor-alert/): checks, notification rules, and notification endpoints.
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) and [Query with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/): tables, timestamps, data types, duplicate points, and SQL.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) and [Retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): SQL/InfluxQL, query limits, and Core retention behavior.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) and [Configure Telegraf for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): choosing the version-appropriate output.
