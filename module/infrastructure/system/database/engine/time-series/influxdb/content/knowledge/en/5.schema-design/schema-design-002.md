# Choosing Tags vs. Fields by Identity, Filter Conditions, and Computations

> **Chapter:** Schema Design  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Designing tags, fields, and timestamps in InfluxDB for collecting metrics, sensors, and events; accounting for cardinality, computations, queries, and differences across InfluxDB 1.x, 2.x, and 3.x.

## 1. Practical Problem: Where Should an Attribute Be Stored?

A factory has 10,000 devices, each reporting temperature every 10 seconds. A dashboard needs to display 5-minute averages by factory, list devices exceeding 85 °C, and find devices that have stopped sending data. Each point may contain `site`, `device_id`, `temperature_c`, and the measurement time. However, these components **do not play the same role**:

- **Tags** describe identity, source, and context commonly used for filtering and grouping: factory, host, device, service, environment.
- **Fields** hold measured values or event details to be read/computed: temperature, power, CPU, latency, counters, recorded status.
- **Timestamp** is the observation time. It is stored in InfluxDB's native time structure and does not need to be turned into a date tag or a field just for range filtering.

This decision affects filtering speed, query shape, series cardinality, storage cost, and alert accuracy. In particular, a rule for **InfluxDB 1.x/2.x using TSM** may need adjustment when deploying **InfluxDB 3 using a columnar engine**.

After this lesson, learners should be able to explain why an ID should be a tag or a field; choose attributes according to `WHERE`, `GROUP BY`, and computations; estimate cardinality; write line protocol; and apply these decisions in InfluxQL 1.x, Flux 2.x, and SQL 3.x.

## 2. Identifying Tags, Fields, and Timestamps in Line Protocol

Consider an environmental point:

```text
environment,site=hn_plant,line=l02,device_id=s07 temperature_c=28.5,humidity_pct=61.0,battery_v=3.72 1735689600000000000
```

| Part | Value | Meaning |
|---|---|---|
| Measurement (1.x/2.x) or table (3.x) | `environment` | Groups data of the same signal family |
| Tag set | `site=hn_plant,line=l02,device_id=s07` | String context/identity |
| Field set | `temperature_c=28.5,humidity_pct=61.0,battery_v=3.72` | Measured values, floats here |
| Timestamp | `1735689600000000000` | Unix nanoseconds: 2025-01-01 00:00:00 UTC |

General syntax:

```text
<measurement_or_table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Spaces separate the three sections; commas separate tags and fields. A point **must have at least one field**. Measurement/table and tag/field keys should be stable schema names; do not embed dynamic data in names. A point can contain multiple fields if they are measured from the same source, with the same tag set and timestamp.

Distinguishing types:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,sample_count=4i,healthy=true,note="calibrated" 1735689600000000000
```

`temperature_c=28.5` is a float; `sample_count=4i` is an integer; `healthy=true` is a boolean; `note="calibrated"` is a **string field**. Tag `device_id=s07` is a string; tag `site=001` is still a **string** even though it looks numeric. InfluxDB 3 also supports unsigned integers in its field types. Timestamp is a dedicated structure, not a tag.

**Important:** A tag value does not become numeric just because it contains digits. If you write `temperature_c=28.5` in the tag set instead of the field set, the engine treats `28.5` as a categorical string. Computing AVG/MIN/MAX on a tag does not behave like numeric field calculations and also creates extra series combinations on TSM whenever the value changes continuously.

## 3. Three Decision Questions

### 3.1. Does the Attribute Describe Source/Context or a Measured Value?

Attributes that typically act as **tags**: `site`, `device_id`, `host`, `region`, `zone`, `service`, `environment`, `route_template`, `sensor_model`. These values determine which group a point belongs to.

Attributes that typically act as **fields**: `temperature_c`, `humidity_pct`, `pressure_kpa`, `cpu_usage_pct`, `latency_ms`, `energy_kwh`, `request_count`. These are numeric values requiring aggregation or threshold checks.

**Do not apply a naive rule "strings are tags, numbers are fields."** HTTP status code `503` can be represented as a string tag if the primary goal is grouping by status code, or as an integer field if numeric representation is needed. A `note` or `request_id` can be a string field. Base the decision on **query role and engine**, then consider data type.

### 3.2. Do You Frequently Filter, Compare, or Group by This Value?

| Usage Question | Candidate Tags | Fields to Read |
|---|---|---|
| "Average temperature by site?" | `site`, `device_id` if grouping down to each device | `temperature_c` |
| "Per-host CPU over 15 minutes?" | `host`, `dc` | `usage_idle` or `usage_busy` |
| "5xx error rate by service and route?" | `service`, `route_template`, `status_class` | `request_count` |
| "Which machines vibrate above 12 mm/s?" | `site`, `machine_id` | `vibration_mm_s` |
| "Energy consumption by production line?" | `line`, `meter_id` | `energy_kwh` |
| "Events for a specific request-id?" | Depends on version and workload | `request_id` can be a string field |

In **InfluxDB 1.x/2.x TSM/TSI**, tags are **indexed** to select series; field values are not indexed in the same way, so queries filtering on fields may have to read many points within the selected tag/time scope. In **InfluxDB 3**, tags are columns tied to the primary/sort key, the storage engine is different, and SQL filters fields normally. Do not apply TSM index descriptions verbatim to 3.x.

**The condition `temperature_c > 85` does not make temperature a tag.** Keep it as a numeric field and use tags/time to narrow the scan range. If an alert needs a finite classification like `alarm_level=critical`, you can add a tag derived from explicit rules, but consider whether thresholds change across devices and over time.

### 3.3. Do You Need Computations on the Value?

Operations such as `AVG`, `SUM`, `MIN`, `MAX`, rate of change, percentiles, window functions, and threshold comparisons should use **numeric fields**. Field names should convey units and semantics to avoid calculation errors.

- `temperature_c`: measured at an instant, suitable for min/max/avg.
- `power_kw`: instantaneous power; do not arbitrarily sum snapshots and call it energy.
- `energy_kwh`: cumulative counter; compute differences and handle resets/rollovers to get consumption.
- `requests_total`: counter; compute growth/rate and handle resets before comparing.
- `latency_ms`: a sample or aggregate with specific semantics; to get system-wide p95, use an appropriate distribution/histogram, **do not average per-host p95 values**.

Tags only select groups. Whether a number is meaningful still depends on **field type, unit, and aggregation formula**.

## 4. Tag/Field Selection Matrix by Scenario

| Attribute | Starting Decision | Rationale | Exceptions / Risks |
|---|---|---|---|
| `site`, `region`, `zone` | Tag | Stable dimensions for filtering/grouping | Standardize region names, avoid synonyms |
| `host`, `device_id`, `sensor_id` | Tag | Distinguishes measurement sources | Host/device count and ID churn affect cardinality |
| `service`, `environment` | Tag | Dashboard/alert dimensions | Keep `prod`/`production` definitions consistent |
| `route_template` | Tag | Groups endpoints by pattern, e.g., `/orders/:id` | Avoid raw URLs containing dynamic order IDs |
| `status_class` (2xx/4xx/5xx) | Tag | Finite values for error aggregation | Requires accurate derivation logic |
| `status_code` 503 | String tag or integer field | Depends on GROUP BY and math needs | Do not treat tag `"503"` as an integer |
| `temperature_c`, `humidity_pct` | Float field | Measurement and numeric aggregation | Units/types must remain stable |
| `cpu_usage_pct`, `latency_ms` | Float field | Latency/saturation math | Be careful with percentile semantics |
| `request_count`, `sample_count` | Integer field | Count/rate | Distinguish counters from gauges |
| `energy_kwh` | Float field | Counter value | Differences, resets, rollovers |
| `machine_state` (running/stopped) | Tag or string field | Depends on grouping by state vs. recording status | Do not confuse state-change events with continuous samples |
| `request_id`, `event_id`, `trace_id` | Usually field on TSM; can be tag on 3.x | Nearly unique ID per event | Evaluate exact-lookup needs and cardinality |
| `order_id`, `user_id` | Use-case dependent; usually not a default metrics dimension | High-value-count business IDs | Index/key cost, data permissions, source system |
| Observation time | Native timestamp | Time-range filtering | UTC, precision, backfill, and clock sync |

Do not blindly convert every low-cardinality attribute into a tag. Conversely, do not make `site` a field just because it is a string: if you frequently filter/group by site, a tag is the clearer model.

## 5. Cardinality: Why Do 1.x/2.x and 3.x Lead to Different Choices?

**Series cardinality** is not the number of points over time. Suppose 1,000 devices each have a stable `site` and `device_id`, and write one point containing two fields (temperature/humidity) every 10 seconds.

- The number of tag-set combinations is about **1,000**, assuming no device changes site/ID during the measurement period.
- In the series concept of **InfluxDB 1.x** documentation, measurement + tag set + **field key** distinguish series; with two fields this can be viewed as roughly **2,000 field series**.
- Daily point count is `1,000 × (86,400 / 10) = 8,640,000` points, assuming one point contains both fields.
- 8.64 million points **does not** mean 8.64 million tag sets or new measurements.

If you add a `request_id` tag where every point has its own ID, tag-set cardinality can grow by millions of values per day. This is a major source of risk on **InfluxDB 1.x/2.x TSM/TSI**: index/memory overhead, read/write speed, and series management. Therefore, on these versions, per-request unique IDs are usually placed in a string field or stored in a dedicated log/trace system, unless measured and justified for tag filtering.

**InfluxDB 3 differs:** according to InfluxData documentation, 3 Core's columnar engine supports very high tag-value cardinality, avoiding the TSM/TSI style of performance degradation; using `event_id` as a tag can make sense if exact-ID filtering is a key workload. However, that **does not mean infinite physical resources**: tag key count, key width, column count, point size, and query shapes still consume resources. Benchmark on the actual Core/Enterprise/Cloud deployment in use.

| Characteristic | InfluxDB 1.x/2.x TSM | InfluxDB 3 Core/Enterprise |
|---|---|---|
| Tag | String metadata, indexed for series selection | String metadata, part of identity/sort key |
| Field | Measured value, field values not indexed like tags | Typed column for SQL queries/computations |
| Unique ID per event as tag | Can explode cardinality/index | May be acceptable; measure keys/columns/queries |
| Primary risks | Series cardinality, dynamic tags/measurements, index RAM | Keys with too many tags, wide/sparse tables, tag order, scan/query cost |
| Where retention applies | RP in 1.x; bucket in 2.x | Corresponding database/product mechanism |
| Common query languages | InfluxQL 1.x; Flux 2.x | SQL and InfluxQL; Flux not supported |

### 5.1. Process for Evaluating an ID Before Making It a Tag

1. Does the ID represent a stable device/host, or a continuously generated event/request?
2. Do users truly need `WHERE id = ...`, or just a click-through link to traces/logs from a dashboard?
3. How many **new ID values/day** are produced, and how many remaining tag combinations exist?
4. Is the version 1.x/2.x TSM or the 3.x engine?
5. Does the ID need to be part of point identity, or only stored for business correlation?

For example, `device_id=s07` is usually a tag across all three generations. `request_id=req-123` can be a field on TSM to avoid growing series, whereas on 3.x it can be considered as a tag when exact lookup is the dominant query.

## 6. Factory Schema Design: Good and Not So Good

Three points following a good model:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=dn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3 1735689600000000000
```

The group name is `environment`, tags identify the device/plant, float measurements are in fields, and the timestamp is the exact sensor reading time. This design serves filtering by `site` and `device_id`, 5-minute averages, and overheating alerts.

**Mistake 1 — Making temperature a tag:**

```text
environment,site=hn_plant,device_id=s07,temperature_c=28.5 humidity_pct=61.0 1735689600000000000
```

`temperature_c` has become a string tag; it is no longer a numeric field for expected `AVG` calculations, and on TSM each new value can spawn a new series.

**Mistake 2 — Embedding dynamic IDs into the group name:**

```text
environment_s07_hn_plant temperature_c=28.5,humidity_pct=61.0 1735689600000000000
```

Each device creates a new measurement/table, forcing dashboards to match name patterns instead of filtering by tag. Use one group per signal family and make `device_id` a tag.

**Mistake 3 — Packing multiple dimensions into one tag value:**

```text
environment,sensor=hn_plant-line02-s07 temperature_c=28.5 1735689600000000000
```

Filtering individually by site/line/device requires string parsing or pattern matching. Split them instead:

```text
environment,site=hn_plant,line=line02,device_id=s07 temperature_c=28.5 1735689600000000000
```

One tag key should represent one attribute, and each tag value should hold the value of that attribute alone.

### 6.1. Choosing Fields Also Requires Considering Sampling Cadence

If `temperature_c` and `humidity_pct` are measured at the same time, putting both into **one point** is natural. If one value updates every 5 seconds and the other every 10 minutes, forcing them into the same row with different timestamps creates empty `NULL` columns in InfluxDB 3. In that case, consider separate tables by signal group/cadence or a meaningful synchronization pipeline. Do not duplicate an old value as a "new measurement" if doing so misrepresents device reality.

## 7. Correct Query Examples for InfluxDB 1.x: InfluxQL

Assume database `factory` is selected and measurement `environment` holds corresponding data. Compute 5-minute average temperature per sensor over a fixed hour:

```sql
-- InfluxQL on InfluxDB 1.x
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY time(5m), "device_id" fill(none)
```

Here `"site"` and `"device_id"` are tags, and `"temperature_c"` is a field. `time` filters the range. To find values greater than 85 °C:

```sql
SELECT "temperature_c", "humidity_pct"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND "device_id" = 's07'
  AND "temperature_c" > 85
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
```

**Field filtering is valid** even though field values are not indexed like tags on TSM. Therefore, narrow early using tags and time ranges. Turning `temperature_c` into a tag solely to filter breaks its numeric type and calculation semantics.

Some 1.x versions have syntax to disambiguate when a tag and field share a key name; do not rely on that as a schema standard. Give tags and fields distinct names from the pipeline onward.

## 8. Correct Examples for InfluxDB 2.x: Flux

In InfluxDB 2.x OSS TSM, suppose measurement `environment` is in bucket `factory_raw`. Query average temperature:

```flux
from(bucket: "factory_raw")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T01:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "avg_temperature_c")
```

Flux uses `_measurement` to filter measurements, `_field` for the field name, `_value` for the field value, and `_time` for the timestamp. Tags such as `site` and `device_id` appear as columns/group keys in the output. Each Flux result table does not imply a separate measurement.

Finding overheating points:

```flux
from(bucket: "factory_raw")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-02T00:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant" and
    r.device_id == "s07"
  )
  |> filter(fn: (r) => r._value > 85.0)
```

Note that `r._value > 85.0` filters on the numeric value already selected via `r._field == "temperature_c"`. Do not confuse `_field` (field name) with the field value.

If you want to display temperature and humidity side by side in a query, you can use Flux `pivot()`; that only **reshapes the query result**, without turning fields into tags or altering stored data. **Do not run Flux directly on InfluxDB 3 Core.**

## 9. InfluxDB 3: SQL, Point Keys, Cardinality, and Schema

InfluxDB 3 Core/Enterprise uses **table** instead of the 1.x/2.x term measurement. Tags are string columns, fields are typed columns, and `time` is the time column. Over the same `environment` data, SQL can be written as:

```sql
-- SQL on InfluxDB 3 Core/Enterprise
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY window_start, site, device_id
ORDER BY window_start, site, device_id;
```

To filter on a field threshold, use standard SQL:

```sql
SELECT time, site, device_id, temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND device_id = 's07'
  AND temperature_c > 85.0
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
ORDER BY time;
```

SQL does not turn InfluxDB 3 tables into PostgreSQL-style OLTP tables. Understand its specific constraints:

1. **Point key:** table + tag set + timestamp determines point identity. If a tag changes, the point identity is different. Fields do not participate in the point key.
2. **Tag and field column names must not collide:** if one producer writes `status` as a tag and another writes `status` as a field in the same table, a schema conflict error can occur.
3. **Keep field types consistent:** do not write `temperature_c=29.8` today and `temperature_c="unknown"` to the same field tomorrow.
4. **First-write tag order:** per InfluxDB 3 Core guidance, place frequently filtered tags first when creating the table via line protocol; ordering affects column layout and query performance.
5. **Avoid overly wide/sparse tables:** many tag keys create complex keys; many non-co-occurring fields produce `NULL`s and consume query resources.
6. **Do not rely on overwrites:** if you write the same table + tag set + timestamp with a different value for the same field, InfluxDB 3 Core does not guarantee last-write-wins. To store revision history, use an append-only model with a rule to select the valid record.

For example, an event ID can be chosen as a tag on 3.x if exact ID filtering is needed:

```text
api_event,service=checkout,event_id=e-10001 duration_ms=73.2,status_code=503i 1735689600000000000
```

On 1.x/2.x TSM, a unique `event_id` per request usually inflates the index too much; on 3.x, such a tag may be reasonable, though you should still evaluate whether the data belongs in metrics or a trace/log store. Support for high tag cardinality **is not a reason to automatically make every ID a tag**.

## 10. Frequently Debated Data Classifications

### 10.1. Should HTTP Status Code Be a Tag or a Field?

If you want to count error rates by class `2xx`/`4xx`/`5xx`, a `status_class=5xx` tag has a finite domain and is very useful in `GROUP BY`. If you need the detailed code treated as a number, add field `status_code=503i`. Use both only when there is a clear purpose and the pipeline generates them consistently:

```text
http_requests,service=checkout,route_template=/orders/:id,status_class=5xx request_count=1i,status_code=503i,latency_ms=112.7 1735689600000000000
```

However, if each request is written as one point, computing an accurate p95 requires storing a distribution/histogram or sufficiently detailed data; do not average per-host p95 values.

### 10.2. Should Machine State Be a Tag or a Field?

`state=running` can be a tag if you frequently filter/group by state; `state="running"` can be a string field if it is an observed event/status. How long a machine remained in the running state cannot be inferred solely from point counts if the machine only reports on **state changes**; you must account for each event's validity interval.

### 10.3. Business IDs and Query Permissions

`order_id`, `user_id`, and `session_id` can have very high cardinality. If the goal is request counts per service, these IDs usually do not belong in time-series metrics. If exact transaction lookup is needed, a transactional/log/trace system may fit better. If exact-ID filtering in InfluxDB 3 is still required, benchmark on real data and establish data protection controls.

### 10.4. Auto-Generated Labels

`pod_uid`, `container_id`, `build_sha`, and `request_path` can churn rapidly. Prefer stable dimensions such as `service`, `namespace`, `route_template`, and `environment` when building aggregated metrics. On TSM, do not ignore the impact of tags that generate unbounded new values; on 3.x, watch key width and query cost.

## 11. Collecting with Telegraf and Preserving the Schema Contract

Telegraf converts data from input plugins into measurements, tags, fields, and timestamps before writing to InfluxDB. Example configuration **specifically for InfluxDB 2.x** when sensors publish MQTT payloads in line protocol format:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt-broker:1883"]
  topics = ["factory/+/environment"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "example-org"
  bucket = "factory_raw"
```

Sample MQTT payload:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
```

The token is passed via an environment variable; in production, configure authentication/TLS for MQTT and InfluxDB, buffering/retries, and least-privilege write permissions. The example only illustrates mapping and does not assume the broker or bucket is already provisioned.

Write paths: **1.x** typically uses `outputs.influxdb`; **2.x** uses `outputs.influxdb_v2`; **3.x** uses `outputs.influxdb_v3` on supporting Telegraf versions or the corresponding compatibility API. Endpoints, tokens, org/bucket/database settings, and plugin capabilities vary by version. Do not simply change the port number and treat a v2 config as native v3.

### 11.1. Collector Checklist

- `site` and `device_id` are consistent string tags; avoid mixing `deviceId` and `device_id` simultaneously.
- `temperature_c`/`humidity_pct` are always float fields; never send `"N/A"` into a numeric field.
- Sent timestamps reflect **when the sensor measured**, in UTC with explicit precision; backfills must not assign all times to ingestion time.
- Do not put `message_uuid` into a TSM tag if it is new on every point and never filtered on.
- On 3.x, point/table keys, tag order, column names, and typed fields must be consistent from the very first write.
- When firmware changes schema, have a versioning/migration plan and monitor ingest errors rather than silently dropping points.

## 12. Impact on Retention, Alerting, and Operations

**Retention:** whether an attribute is a tag or a field **does not determine its retention period**. InfluxDB 1.x uses retention policies within a database; 2.x uses bucket retention; 3.x uses mechanisms tied to the database/product. To keep raw data for 14 days and hourly aggregates for 1 year, configure corresponding retention/downsampling pipelines—do not add a `retention=14d` tag.

**Alerting:** query by `site`/`device_id`, use numeric `temperature_c` to evaluate thresholds and durations, and include a rule detecting missing data. Define whether "above threshold for 5 minutes" means all samples, the average, or a fraction of samples; each yields a different alert. Telegraf/InfluxDB and the alerting stack must align with version capabilities: do not assume 1.x, 2.x, and 3.x share the same check/notification engine.

**Operations:** monitor points/s, fields/point, memory and series cardinality (especially TSM), tag/field column counts and schema sparsity (3.x), query p95 latency over 1h/24h windows, data-type error rates, ingestion lag, and index/sort efficiency. Performance must be measured with realistic queries and data shapes, not decided solely by tag count.

## 13. Verifiable Design Workflow

```mermaid
flowchart TD
    A["List actual measurements, queries, and alerts"] --> B{"Is the attribute the observation time?"}
    B -- "Yes" --> T["Use native timestamp"]
    B -- "No" --> C{"Needs computation or is a measured value?"}
    C -- "Yes" --> F["Field with explicit type/unit"]
    C -- "No" --> D{"Identity, metadata, filter/group dimension?"}
    D -- "No" --> F
    D -- "Yes" --> E{"1.x/2.x TSM and nearly unique ID?"}
    E -- "Yes" --> H["Evaluate field or log/trace, benchmark cardinality"]
    E -- "No" --> G["Tag; stable key/value"]
    F --> Q["Test line protocol and version-specific queries"]
    T --> Q
    G --> Q
    H --> Q
    Q --> R{"Meets correctness, latency, and cost?"}
    R -- "Not yet" --> A
    R -- "Passes" --> Z["Finalize schema, collector, retention, and alerts"]
```

**Execution steps:**

1. List queries: filter `site`, group `device_id`, average `temperature_c`, threshold alert.
2. Name the measurement/table after the **signal family**, without dynamic IDs.
3. Choose tags for context/identity, fields for computable values, and timestamp for observation time.
4. Check engine version: 1.x/2.x TSM focuses on series/index; 3.x focuses on tag order, keys, and wide/sparse schemas.
5. Build a sample dataset including missing/late/duplicate points; verify queries and calculations.
6. Benchmark ingestion/queries, observe series or column counts, then lock the schema contract and upgrade path.

### Review Checklist

- [ ] Tag keys represent single meaningful dimensions with uniform values and do not embed multiple attributes.
- [ ] Computable fields have numeric types and consistent units.
- [ ] Timestamps come from observation time with correct precision and timezone.
- [ ] Any high-cardinality ID has been evaluated against the engine and query patterns.
- [ ] No tag/field name collisions exist within the same InfluxDB 3 table.
- [ ] The schema does not create dynamic, overly wide, or overly sparse measurements/tables.
- [ ] Example queries match InfluxQL 1.x, Flux 2.x, or SQL 3.x syntax.
- [ ] Retention, downsampling, and no-data alerts are designed independently.
- [ ] Field-type error tests and benchmarks on production-like data are included.

## 14. Worked Exercises

### Exercise 1 — HVAC Sensor

Input data:

```json
{
  "site": "HCM_A",
  "room": "lab_01",
  "sensor_id": "s_125",
  "temperature_c": 29.8,
  "humidity_pct": 63.5,
  "timestamp_ns": 1735689600000000000
}
```

**Task:** choose tags, fields, and timestamp, and write the line protocol.

**Solution:**

```text
environment,site=HCM_A,room=lab_01,sensor_id=s_125 temperature_c=29.8,humidity_pct=63.5 1735689600000000000
```

`site`, `room`, and `sensor_id` are for filtering and grouping; `temperature_c` and `humidity_pct` are floats for calculation; the timestamp represents measurement time. To query this fixed 2025 sample point later, select a 2025 time range rather than `now() - 1h` at the current time.

### Exercise 2 — API and Request ID

A request has `service=checkout`, URL `/orders/918273`, `request_id=req-0019234`, `status_code=503`, `latency_ms=112.7`. Design for InfluxDB 2.x TSM and state how 3 Core differs.

**Solution:** use tags `service=checkout`, `route_template=/orders/:id`, and optionally `status_class=5xx`. Use fields `latency_ms=112.7` and `status_code=503i`; on 2.x TSM, consider `request_id="req-0019234"` as a string field or store the ID in tracing/logs to avoid high tag cardinality:

```text
http_requests,service=checkout,route_template=/orders/:id,status_class=5xx latency_ms=112.7,status_code=503i,request_id="req-0019234" 1735689600000000000
```

On InfluxDB 3 Core, `request_id` **can** be a tag when exact lookup is critical, but you must still verify with real data, evaluate key/schema width, and assess whether a log/trace store is a better fit. Do not default to making an ID a tag across all versions just because it is a string.

### Exercise 3 — Vibration Alert

A vibration sensor has `site`, `device_id`, and `vibration_mm_s`. Goal: alert when exceeding 12 mm/s for a full 3 minutes, and also alert if data stops arriving for 2 minutes.

**Solution:** `site` and `device_id` are tags; `vibration_mm_s` is a float field. A rule checking only `vibration_mm_s > 12` is insufficient: you must specify consecutive samples vs. window average over 3 minutes, plus a separate rule for **zero samples** in 2 minutes. Account for device clocks, backfilled data, and per-sensor thresholds.

### Self-Check Questions

1. **Should numeric values always be fields?** No. Finite category codes can be string tags when primarily used for grouping; values needing numeric computations are typically fields.
2. **Should string values always be tags?** No. Notes, messages, or event IDs can be string fields.
3. **Do you need a tag to filter `temperature_c > 85`?** No. Filtering on fields is valid; tag/time conditions reduce the data TSM must scan.
4. **Does 10 million points mean 10 million series?** No. Points over time and series from tag/field combinations are distinct concepts.
5. **Why is `request_id` evaluated differently between 2.x and 3.x?** Because TSM's index/cardinality behavior differs from InfluxDB 3's columnar engine.
6. **Can `status_class=5xx` replace all information from `status_code=503i`?** No; one describes the error class while the other holds the detailed code.
7. **Do InfluxDB 3 tags participate in point identity?** Yes. Table + tag set + timestamp forms the point key.
8. **Does InfluxDB 3 Core support Flux?** No. Use SQL or InfluxQL according to product capabilities.

## 15. InfluxData References by Version

- [InfluxDB 1.x — Key concepts: field, tag, series](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/).
- [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB 2.x — Schema design: tags, fields, cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB 2.x — Line protocol and data types](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB 3 Core — Schema design, tag order, high cardinality, wide/sparse schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Line protocol, point key, duplicate writes](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).

**Takeaway:** Tags are for identity/context used in filtering or grouping; fields are for measured values needing computation with consistent types and units; timestamp is for observation time. Then evaluate exceptions against workload and version: **tags on 1.x/2.x are indexed but subject to cardinality pressure; tags on 3.x act as key/sort columns and are backed by a different engine**. Decisions must be verified using real data and the actual queries the system will run.
