# Tag keys, tag values, and the role of identifying attributes

> **Chapter:** Data Model  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing and querying time-series data in InfluxDB for system metrics, sensors, and events. This lesson focuses on **tag keys, tag values, and identifying attributes**, then applies them to Telegraf ingestion, version-specific queries, retention, dashboards, and operational monitoring.

## 1. Objectives and real-world problem

Imagine a factory with many sensors. At 10:00, the system receives two temperature readings:

- Sensor **s-17** at **plant-a** measures **26.4°C**.
- Sensor **s-18** at **plant-a** measures **31.2°C**.

If we only store **temperature_c=26.4** and **temperature_c=31.2**, queries cannot tell which device each value belongs to. If stored at the same timestamp without distinguishing labels, points can also **collide in identity** within a measurement/table. Tags solve this by attaching **identifying and classification context** to measured values.

After this lesson, learners can:

1. Distinguish **tag key**, **tag value**, **tag set**, **field**, **timestamp**, **measurement** (InfluxDB 1.x/2.x), and **table** (InfluxDB 3).
2. Identify which attributes describe the **measurement source**, **measurement context**, and **actual measurement**; choose tag vs. field based on query patterns and stability.
3. Explain how **measurement/table + tag set + timestamp** identifies a point; distinguish **physical identity** from **data identity**.
4. Calculate/estimate **series cardinality** and recognize how a volatile tag causes series explosion on the TSM engine.
5. Design consistent tag names and values, prevent site/device data mix-ups, and avoid **case-sensitivity**, empty-value, escaping, and tag/field name-collision bugs.
6. Write sample data using **line protocol**, inspect labels with **InfluxQL (1.x)**, **Flux (OSS 2.x)**, and **SQL (3 Core)**; demonstrate how Telegraf forwards tags into InfluxDB.
7. Understand the limits of tags for multi-tenancy, access control, retention, alerting, and device traceability.

A simple rule of thumb: **fields answer "what value was measured?", tags answer "whose/where/in what context is that value?", and timestamp answers "when?"**. This is a starting rule, not a silver bullet for every case.

## 2. Reading tag keys and tag values directly in line protocol

### 2.1. Structure of a point

Example of sensor data using InfluxDB line protocol:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2 1735689600000000000
~~~

The line has four parts:

| Component | Value | Meaning |
| --- | --- | --- |
| **Measurement** (v1/v2) or **table** (v3) | **environment** | Environmental data group with a unified schema |
| **Tag key** | **device**, **site** | Metadata attribute name distinguishing source/context |
| **Tag value** | **s-17**, **plant-a** | String value corresponding to the tag key |
| **Field set** | **temperature_c=26.4**, **humidity_pct=64.2** | Actual measured values, usable in calculations |
| **Timestamp** | **1735689600000000000** | Unix nanoseconds of **2025-01-01T00:00:00Z** |

General syntax:

~~~text
<measurement-or-table>[,<tag_key>=<tag_value>,...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

- The comma immediately after **environment** begins the tag list; tag pairs are joined by commas.
- The **=** sign binds a tag key to a tag value. **device=s-17** is **a tag**, not a field.
- The first **unescaped** space separates the measurement/tags section from the field set; the next space separates the field set from the timestamp.
- Every point must have **at least one field**; tags are optional.
- Timestamp is not a tag. It represents measurement time and should normally be preserved from the device/gateway rather than assigned on ingest if data can arrive late.

Here **device** and **site** are tag keys; **s-17** and **plant-a** are tag values. **device** is not a measurement name; **plant-a** is not a field value; an identifying attribute can be a tag without automatically being a **relational table primary key**.

### 2.2. A tag key names the attribute; a tag value is just one value of it

Suppose there are three points:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,site=plant-a temperature_c=26.8 1735689660000000000
environment,device=s-18,site=plant-a temperature_c=31.2 1735689600000000000
~~~

Across these three lines:

- **device** appears three times but is **one tag key name** in the schema; it has **two distinct values**, **s-17** and **s-18**.
- **site** has one distinct value, **plant-a**.
- Both points for **s-17** at two timestamps belong to the same **tag set**.
- The point for **s-18** at the same timestamp as the first point belongs to a different tag set, so it is still uniquely identified.

**Tag set** is the full set of `key=value` pairs attached to a point, for example:

~~~text
{device=s-17, site=plant-a}
{device=s-18, site=plant-a}
~~~

The logical order of pairs in a tag set does not alter the meaning "device s-17 at plant-a." However, **how tags are ordered when sending line protocol can affect performance and physical schema depending on the engine**; section 7 explains this in detail.

### 2.3. Tag values are strings, even when they look like numbers or booleans

~~~text
machine_status,device=17,enabled=true,site=plant-a status_code=2i,is_healthy=true 1735689600000000000
~~~

Here:

| Expression | Data type | Why? |
| --- | --- | --- |
| **device=17** | String tag value **"17"** | Positioned before the space separating the field set |
| **enabled=true** | String tag value **"true"** | Tags do not carry boolean types |
| **status_code=2i** | Integer field | Positioned in the field set, **i** suffix |
| **is_healthy=true** | Boolean field | Positioned in the field set, unquoted |

Do not perform direct arithmetic on tags as if they were numeric measurements. To aggregate temperature, pressure, request counts, or capacity, put those values in **fields**. Tags primarily serve **filtering, grouping, series partitioning, and classification**.

## 3. What are identifying attributes?

### 3.1. Source identity, contextual identity, and measured values

In IoT systems, we typically distinguish:

| Attribute | Example | Role | Common modeling |
| --- | --- | --- | --- |
| **device_id** | s-17 | Identifies the device generating data | Tag |
| **site** | plant-a | Location of the device at measurement time | Tag if frequently filtered by site |
| **line** | line-2 | Production line | Tag if bounded number of groups |
| **sensor_type** | temperature | Source type / measurement type | Tag or split measurement, depending on workload |
| **temperature_c** | 26.4 | Continuous value requiring AVG/MAX | Field |
| **battery_pct** | 82.0 | Quantitative value that can change | Field |
| **firmware_version** | 2.8.1 | Version attribute changing over time | Tag if comparing release cohorts; field if only tracking status/history |
| **request_id** | Nearly unique ID per event | Per-request tracing | Usually field or stored in logs/tracing on v1/v2 |
| **received_at** | 2025-01-01T00:00:02Z | Time the pipeline received the message | Ingest tracking metadata, does not replace measurement timestamp |

**device_id** is the measurement source identity. **site** and **line** describe **context that can change when a device is relocated**. Both can serve as tags if historical filtering/comparison is needed. However, when **site** changes, the tag set changes, so from a time-series standpoint there will be **two distinct series**, even though the hardware is still s-17.

### 3.2. Distinguishing asset identity from point identity

Do not conflate three identity levels:

- **Asset identity:** the physical sensor s-17, regardless of battery replacements or plant relocation. Can be a stable **device_id** from a registry.
- **Series identity:** a measurement/table plus the **entire tag set**. For example **environment,device=s-17,site=plant-a**.
- **Point identity:** series identity plus **timestamp**, for example s-17's point at plant-a at **2025-01-01T00:00:00Z**.

One device can produce multiple series: when its site changes, when firmware is stored in tags, or when a source emits multiple measurements split across measurements/tables. One series holds countless points across timestamps. **Tags do not guarantee a device is written only once**, and the same **device_id** can appear across multiple tables/buckets/databases.

~~~mermaid
flowchart LR
    A["Asset ID: device s-17"] --> B["From 01/01: site plant-a"]
    A --> C["From 02/01: site plant-b"]
    B --> D["Series A: environment + device=s-17, site=plant-a"]
    C --> E["Series B: environment + device=s-17, site=plant-b"]
    D --> F["Points over timestamps"]
    E --> G["Points over timestamps"]
~~~

If the goal is to **count unique physical devices in a month**, do not raw-count series; a sensor relocated between plants would be counted as two series. Define "where a device is active at a given time" and query distinct by `device_id` or reconcile against an asset registry.

### 3.3. Identity must be stable and unique within a defined scope

Before making **device_id** a tag, verify:

1. **Uniqueness scope:** is **s-17** globally unique across the enterprise or only unique within a site? If only per-site unique, identity needs to combine **site+device** or assign a global **asset_id**.
2. **Reusability:** do not reassign an old `device_id` to a different device if continuous historical analysis is needed; if reuse is unavoidable, include a valid version/epoch ID.
3. **Stability over time:** do not generate a new `device_id` on every restart or batch if it is still the same source.
4. **Character normalization:** decide on **s-17** vs. **S-17**, whitespace trimming or not; InfluxDB is case-sensitive.
5. **Historical context:** when relocating sites, the `site` tag should reflect the **site at the time the measurement occurred**, rather than overwriting history with the current site and distorting historical maps.

An ID in tags should be an ID **verified by the source system**, not a mutable display name like **"2nd Floor Compressor"**. Display names can be looked up from a registry in dashboards or stored in a field if business rules require historical tracking.

## 4. Tag or field: decision criteria

### 4.1. Questions to ask before adding a tag

Evaluate an attribute in this order:

1. **Does the attribute describe source/context metadata?** If it is a quantitative measurement needing computation, prefer a field.
2. **Do users frequently filter/group by this attribute?** If yes, a tag is usually most convenient, especially on InfluxDB OSS 1.x/2.x.
3. **Is the value stable over the span of a series?** Frequent changes can generate many series when placed in a tag.
4. **How large will the value count and combination count grow?** Calculate across the full tag set, not just one tag's distinct count.
5. **Is the attribute sensitive or personal data (PII)?** Tags are not an access-control mechanism; avoid putting secrets/PII in labels, especially labels exposed in logs, diagnostics, or query URLs.

There is no rule that **every ID-like attribute must be a field** or **every ID must be a tag**. **device_id** identifying a continuous source fits well as a tag; **request_id**, nearly unique per measurement, can cause unacceptable overhead in the TSM engine even though it is also an "ID".

### 4.2. Illustrative decisions

| Attribute | Typical choice in OSS 2.x sensor systems | Explanation |
| --- | --- | --- |
| **site=plant-a** | Tag | Few values, frequently filtered in dashboards and alerts |
| **device=s-17** | Tag | Need per-sensor curves; sensor count is manageable |
| **room=lab-1** | Tag if frequently filtered; otherwise field/registry | Consider tag-set combinations and context churn |
| **temperature_c=26.4** | Field | Requires MIN/MAX/AVG, continuous measurement |
| **battery_pct=82** | Field | Value changes with every measurement |
| **request_id=...** | Field/log trace | Nearly unique per point, explodes cardinality on TSM |
| **error_code=E17** | Tag if few codes and frequently filtered; field if diverse | Depends on distribution and workload |
| **firmware_version=2.8.1** | Decide by need | Tag to analyze by release; field if changing constantly or unfiltered |
| **tenant_id=org-42** | *Conditional* tag, requires separate authorization design | Classification labels do not automatically isolate tenant data |

Example of points that **should not** be modeled like this on TSM when a new ID is generated per event:

~~~text
# AVOID with very high cardinality:
http_requests,host=web-1,request_id=a1b2c3 latency_ms=12.4
http_requests,host=web-1,request_id=d4e5f6 latency_ms=18.7
http_requests,host=web-1,request_id=g7h8i9 latency_ms=9.8
~~~

For latency dashboards by host and status, use instead:

~~~text
http_requests,host=web-1,method=GET,status_class=2xx latency_ms=12.4,request_id="a1b2c3"
http_requests,host=web-1,method=GET,status_class=2xx latency_ms=18.7,request_id="d4e5f6"
http_requests,host=web-1,method=GET,status_class=2xx latency_ms=9.8,request_id="g7h8i9"
~~~

When fast per-request lookup by ID is required, a **logs/traces system indexed for request IDs** may be more appropriate than repeatedly scanning string fields in InfluxDB. The pattern above illustrates schema selection, not a claim that querying the `request_id` field will be fast on TSM.

## 5. Tag set, series key, point identity, and duplicate points

### 5.1. On InfluxDB OSS 1.x/2.x using TSM

A **series key** is defined by **measurement + tag set**. Field values and timestamps **do not belong to the series key**. A **point** is identified by **measurement + tag set + timestamp** within its data container scope.

Example:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,site=plant-a humidity_pct=64.2 1735689600000000000
environment,device=s-18,site=plant-a temperature_c=31.2 1735689600000000000
~~~

The first two lines share the **same measurement, same tag set, and same timestamp**, hence the same point identity. In InfluxDB 1.x/2.x TSM, writing additional field sets to the same point performs a **field merge**; if the same field key is overwritten, the **later write** wins per product-documented behavior. The third line has **device=s-18**, belonging to a different series despite the identical timestamp. Do not carry TSM overwrite rules over to InfluxDB 3.

A dangerous mistake is accidentally dropping the **device** tag:

~~~text
environment,site=plant-a temperature_c=26.4 1735689600000000000
environment,site=plant-a temperature_c=31.2 1735689600000000000
~~~

Two measurements from different sensors now share the same point identity. The system no longer has enough information to keep the two sensor streams separate. This shows why **source identification** is a **data correctness** requirement, not just a query-speed optimization.

### 5.2. On InfluxDB 3 Core

InfluxDB 3 Core uses **database → table → tag columns, field columns, time**. Documentation describes **a row's key within a table** as **tag set + timestamp**; the table name scopes the rows. Tags appear as string columns (and can be null when absent).

InfluxDB 3 merges duplicate points, but **does not guarantee deterministic "last write wins" outcomes for conflicting fields with the same key** as data is processed/flushed. Do not build current-state update logic by repeatedly writing the **same table, tag set, and timestamp** expecting the new value to always win. For changing state, write points with new event timestamps; if you need a transactional/updatable source of truth, manage state in an appropriate system and export metrics/time series to InfluxDB.

**Key takeaway:** Across all versions, the tag set is not just a display label. **Even a small change to a tag value changes the series/point key and how data is aggregated.**

## 6. Cardinality: the cost of identifying attributes

### 6.1. Distinguishing tag value cardinality and series cardinality

- **Tag value cardinality:** number of distinct values for **one tag key**, e.g., **site** has 4 values.
- **Series cardinality:** number of distinct **measurement + tag set** pairs within the scoped data container. On TSM, this is a major factor in index/memory footprint and ingest/query speed.
- **Point count:** number of samples over time. One series sampled every 10 seconds has **8,640 timestamps per day**, yet remains **one series** if tags stay constant.

Suppose there are **4 sites**, each site has **25 devices**, and each device reports **3 measurement groups** corresponding to three separate measurements. If every device belongs to exactly one site and emits all three measurements:

~~~text
Physical devices = 4 × 25 = 100
Tag sets (device, site) = 100
Series = 100 × 3 measurements = 300
Points if each series samples every 10 seconds for 1 day
       = 300 × 8640 = 2,592,000
~~~

This example states its assumptions explicitly. When tags can combine freely, the **product of each tag's distinct count is only an approximate upper bound** on combinations; actual series depend on combinations that actually occur. Never blindly multiply **sites × all devices** if each device belongs to only one site, or you will overcount.

### 6.2. When a new ID appears on every point

Still using **100 devices**, each emitting **one point every 10 seconds**. If every point adds a unique **request_id** tag:

~~~text
100 devices × 6 points/minute × 60 minutes × 24 hours
= 864,000 distinct request_id values/day
≈ 864,000 distinct tag sets/day
≈ 864,000 series for a single measurement, if each request_id is truly unique
~~~

Meanwhile, without **request_id**, there are only around **100 series** for that measurement when tags are stable. Daily point volume **is unchanged**, yet the **series/index** burden on TSM can increase roughly **8,640×**. Exact impact should be measured in a real environment; this example shows how cardinality balloons when identity is placed at the wrong level.

### 6.3. Differences between TSM and InfluxDB 3 Core

| Aspect | OSS 1.x/2.x with TSM | InfluxDB 3 Core |
| --- | --- | --- |
| Tags and queries | Tags are indexed separately; filtering by tag is usually faster than filtering field values | Tags are string columns participating in the row key, sorted/filtered by the columnar storage engine |
| Impact of cardinality | High series cardinality increases index/RAM overhead and slows operations | Engine is designed to support very large tag-value/series cardinality; **does not share the same TSM index bottleneck** |
| Design considerations | Limit high-churn tags; monitor series count, index size, and query latency | Avoid too many columns/tags, huge strings, sparse schemas, and queries returning too many rows |
| Tag priority | Pick tags for filtering and grouping; manage cardinality tightly | Pick tags representing identity/context; plan column/tag order on the **first write** |

InfluxDB 3 Core documentation describes support for **very high tag-value cardinality without TSM-style limits**. That **does not mean unlimited tags are free**: row width, file sizes, storage, query memory, sort overhead, and result size still grow with volume and schema. Avoid blindly copying TSM cardinality thresholds onto InfluxDB 3 Core, yet also avoid adding dozens of tags just because the new engine allows it.

## 7. Naming rules, characters, consistency, and tag order

### 7.1. Case-sensitivity: differing by one character makes a different value

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4
environment,device=S-17,site=plant-a temperature_c=26.8
environment,device=s-17,site=Plant-A temperature_c=27.1
~~~

InfluxDB distinguishes **s-17** from **S-17**, and **plant-a** from **Plant-A**. All three lines have different tag sets. One application sending **device_id** while another sends **deviceId** also creates **two distinct tag keys**, causing filtered queries to miss data. Pick a naming convention like **snake_case** for keys, canonical lowercase for IDs if appropriate, and enforce it at the source/Telegraf processor.

### 7.2. Escaping and quotes

In line protocol, **tag keys and tag values are always strings**; do not wrap tag values in double quotes to indicate string type. Quotes placed in tags may be interpreted as **part of the value**, corrupting identity.

~~~text
# Valid: value is "plant a" (space escaped)
environment,device=s-17,site=plant\ a temperature_c=26.4

# Valid: value is "plant,a" (comma escaped)
environment,device=s-17,site=plant\,a temperature_c=26.4

# Valid: value is "a=b" (equal sign escaped)
environment,device=s-17,site=a\=b temperature_c=26.4

# Wrong for intended semantics: quotes can become part of the tag value
environment,device=s-17,site="plant-a" temperature_c=26.4
~~~

These examples assume standard line protocol escaping rules. **String fields** follow different rules: wrap in double quotes, e.g., **model="thermometer-v2"**. Avoid **tag keys sharing the same name as field keys** in the same measurement/table. On InfluxDB 3 Core, duplicate names trigger a **column conflict** and can reject writes; on TSM they cause confusing query behavior.

### 7.3. Missing values, empty values, and schema changes

**An empty tag value differs semantically from an absent tag**, and InfluxDB 3 Core **disallows empty tag values in line protocol**; **omit the tag from the line** when no real value exists. Null/absent in model 3 is not treated as identical to the literal string **"unknown"**.

Do not automatically assign **device=unknown** for all devices missing an ID: points can collide in identity if remaining tags and timestamps match. If an unidentified bucket is needed, use explicit ingestion rules and track **unknown_device_count** separately. For devices lacking an ID, **quarantine** them or enrich a trusted ID at the gateway before writing.

Avoid key names based on dynamic values, for example:

~~~text
# BAD DESIGN: each sensor creates a new tag key
environment,sensor_17=on temperature_c=26.4
environment,sensor_18=on temperature_c=31.2

# GOOD DESIGN: one stable tag key, tag value varies systematically
environment,device=s-17 temperature_c=26.4
environment,device=s-18 temperature_c=31.2
~~~

In InfluxDB 3, each new tag key can become a **new schema column**. Uncontrolled column growth causes a **wide schema** and hits version/config column limits, which is distinct from tag-value cardinality.

### 7.4. Tag ordering has different operational effects by engine

- **InfluxDB OSS 1.x/2.x TSM:** line protocol docs recommend **sorting tag keys lexicographically by bytes** before sending to optimize write throughput/normalization.
- **InfluxDB 3 Core:** physical column order is established upon the first write to a table, affecting filter/sort performance. Schema design docs recommend placing the most frequently queried tags **first** when shaping the schema on initial write. For example, if queries commonly filter by **site** then **device**, plan that order when creating the table on first write.

These two optimization tips apply to **two different engines**; do not view them as contradictory rules within the same version. For InfluxDB 3 Core, check version-specific docs before attempting to "reorder columns" of an existing table; order is fixed on first write and may require recreating the table when redesigning.

## 8. Collection pipeline: attaching the right identity from the start

### 8.1. Should tags be attached at the sensor, gateway, or Telegraf?

There are three sources of metadata:

| Where the tag originates | Suitable for | Risk to prevent |
| --- | --- | --- |
| **Sensor/application** | Hardware `device_id`, application code, service name | IDs can be spoofed or altered by firmware |
| **Gateway/MQTT broker** | Deployment-verified `site`/`line`, tenant/site mapping | Gateway misassigns site, corrupting historical records |
| **Telegraf processors / agent config** | `env`, `region`, `cluster`, shared deployment metadata | Applying the same default tag across devices in different sites |

Correctness of **device_id** and **site** should be guaranteed by a data contract. Do not blindly trust payloads from unauthenticated sources; the gateway can map authenticated device identities to canonical IDs and deployment locations.

### 8.2. Example: MQTT → Telegraf → InfluxDB OSS 2.x

Assumptions: MQTT broker at **127.0.0.1:1883**, InfluxDB OSS 2.x at **127.0.0.1:8086**, organization **plant-ops**, bucket **env_raw** already exist; **INFLUX_TOKEN** has write permissions.

**Payload from sensor/gateway** (line protocol):

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
~~~

No timestamp is included in this test payload, so time will be assigned during parse/ingest per component behavior. For production data that may arrive late, the source should emit a valid **event timestamp** with explicit precision.

**Illustrative Telegraf configuration**:

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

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

**Publish a test message** when the broker does not require authentication:

~~~bash
mosquitto_pub -h 127.0.0.1 -t factory/line-2/environment \
  -m 'environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2'
~~~

In this configuration:

1. **inputs.mqtt_consumer** subscribes to topic **factory/+/environment** and parses payloads with **data_format = "influx"**; it does not guess tag names from the topic string.
2. **device** and **site** are already in the line protocol payload; Telegraf preserves tag semantics when writing to InfluxDB.
3. **outputs.influxdb_v2** uses OSS 2.x organization/bucket/token; do not reuse this config verbatim for native InfluxDB 3 Core.
4. If the agent adds a default **host tag** or **global tags**, inspect the final tag set after ingest: an unintended tag alters series identity and raises cardinality.
5. MQTT QoS, buffering, and retries reduce sample loss but do not by default provide end-to-end exactly-once delivery from device to database. If the same tag set + timestamp is replayed, understand your engine's duplicate-point semantics.

When the system encodes **line** in the MQTT topic while the payload lacks a **line** tag, attach metadata at the gateway or via a verified Telegraf processor mapping. Do not assume Telegraf automatically extracts **line-2** from the MQTT topic and turns it into a tag unless a parser/config explicitly declares it.

### 8.3. When the target is InfluxDB 3 Core

Telegraf versions supporting **outputs.influxdb_v3** can write natively to InfluxDB 3 Core. Point tag key/value semantics are preserved, but output configuration uses **database** and the native v3 API rather than v2's organization/bucket.

Example output block **replacing** the output above for a 3 Core instance with a compatible plugin:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "$INFLUXDB3_AUTH_TOKEN"
  database = "env_prod"
~~~

Assume database **env_prod** exists, the token is valid, and Telegraf supports the plugin. If a Telegraf version uses **outputs.influxdb_v2** against InfluxDB 3 Core's compatibility API, that is **endpoint compatibility**, not a sign that Core uses OSS 2.x bucket/organization structures.

## 9. Querying tags by version: three equivalent examples

Shared business requirement: **measure 5-minute average temperature, only for site plant-a, broken down by device over the last 1 hour**. Queries use continuous **environment** data written as in section 8.

### 9.1. InfluxDB OSS 1.x — InfluxQL

Select the appropriate database and retention policy before querying:

~~~sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
GROUP BY time(5m), "device"
fill(none);
~~~

**WHERE "site" = 'plant-a'** filters by tag value; **GROUP BY "device"** groups by sensor identifier. Inspect tag keys/values on a measurement with InfluxQL:

~~~sql
SHOW TAG KEYS FROM "environment";
SHOW TAG VALUES FROM "environment" WITH KEY = "site";
~~~

This is **InfluxQL** syntax for 1.x; do not paste it verbatim into Flux Data Explorer expecting compatibility.

### 9.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "env_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "plant-a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "mean_by_device")
~~~

In Flux, tags appear as **columns** and form part of the **group key** of input series tables. Filtering **r.site** selects the site; series per **device** stay separated through **aggregateWindow** via the default group key. If the pipeline uses **group(columns: ...)**, re-verify the group key: merging all devices into one table before computing AVG can silently erase the "one line per device" meaning.

To retrieve distinct device IDs instead of computing AVG, you can use **schema.tagValues** in Flux scoped to the selected bucket, tag, and time filter; always bound the time range to avoid scanning all history unnecessarily.

### 9.3. InfluxDB 3 Core — SQL

Select the appropriate database when connecting to InfluxDB 3 Core:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  device,
  AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE time >= NOW() - INTERVAL '1 hour'
  AND site = 'plant-a'
GROUP BY 1, device
ORDER BY window_start, device;
~~~

In InfluxDB 3 Core, **device** and **site** are string columns. **GROUP BY device** preserves device identity; omitting `device` from `GROUP BY` yields an aggregate average across all sensors in `plant-a`. To list devices observed recently:

~~~sql
SELECT DISTINCT device
FROM environment
WHERE time >= NOW() - INTERVAL '1 day'
  AND site = 'plant-a'
ORDER BY device;
~~~

Do not treat **Flux** as a native language of InfluxDB 3 Core: Core supports **SQL and InfluxQL**, and does not run OSS 2.x Flux Tasks/Queries natively.

## 10. Designing dashboards and alerts around identifying attributes

### 10.1. A useful dashboard preserves proper grouping

For a factory with **plant-a** and **plant-b**, dashboards should offer a **site** filter, a site-dependent **device** variable (if `device_id` is only per-site unique), and panels for:

- **Latest temperature per device**, alongside the timestamp of the newest sample.
- **Windowed MAX or AVG** per device; use AVG for trends, MAX to catch spikes.
- **Active device count per site** based on devices reporting within the last 2 minutes, not series counts in place of asset counts when devices change tags historically.
- **Devices with missing data** by comparing the expected active device registry against devices that actually sent samples. Querying only series with points allows silent devices to vanish from dashboards without alerting.

Distinct counts are meaningful **only within a time range and tag filter**. **COUNT(*)** counts points, not devices; **COUNT(DISTINCT device)** can differ from series count, especially when a device moved sites or changed firmware tags.

### 10.2. Never use tags as an access-control mechanism

Tag **tenant_id=acme** is helpful for partitioning data, yet **does not automatically guarantee tenant A users only see tenant A data**. Access control belongs to authentication/authorization layers, buckets/databases, APIs, data sources, or proxy services. In multi-tenant environments needing strong isolation, design partitioning/authorization per your InfluxDB product rather than relying on a convention that users "remember to add WHERE tenant_id."

Tags containing **emails, phone numbers, sensitive internal IPs, or personal identifiers** can surface in logs, query errors, diagnostics, or dashboard label lists. Store only necessary identifiers with explicit retention/visibility policies; map to pseudonymous IDs when business rules allow.

### 10.3. Retention and tag churn

Retention governs **how long data is kept**, not merging series for a sensor. If s-17 moves **plant-a → plant-b**, historical points retain the old `site` tag until expired by retention; dashboards showing **history for one device** should filter by **device_id** (when globally unique) across all sites and display `site` over time.

For alerting systems, the tag set serves as **alert routing labels**: alerts should include device, site, threshold, unit, and timestamp. If a source switches from **device=s-17** to **device=S-17**, the system treats it as a different label; alerts on the old device can stop or trigger "no data." Standardize tags early to maintain operational continuity.

## 11. Schema design for two concrete scenarios

### 11.1. Factory temperature monitoring

**Requirements:** filter by site, track each device, compute 5-minute MAX temperature, store 7 days raw and 90 days aggregated.

**Proposal:**

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
environment,device=s-18,site=plant-a temperature_c=31.2,humidity_pct=59.1
environment,device=s-25,site=plant-b temperature_c=24.9,humidity_pct=67.7
~~~

- One measurement/table **environment** supports slicing by device/site; only split into multiple measurements/tables if sensor schemas diverge sharply.
- **device** and **site** are tags, **temperature_c** and **humidity_pct** are fields; this schema is clear and usable across InfluxDB 1/2/3 via appropriate endpoints.
- Store **raw** and **rollup** under retention policies using version-appropriate features: TSM 1.x uses CQs/retention policies, OSS 2.x uses Tasks/buckets, InfluxDB 3 Core uses SQL/Processing Engine/external jobs and database retention.
- As device count grows, track actual cardinality (especially on TSM), missing-tag rates, duplicate device IDs, and ingest latency.

### 11.2. API latency monitoring

**Requirements:** analyze request latency by service, route template, and status class; occasionally trace a specific request.

**Proposal:**

~~~text
http_requests,service=orders,route=/orders/{id},status_class=2xx latency_ms=15.3,request_id="abc123"
http_requests,service=orders,route=/orders/{id},status_class=5xx latency_ms=245.2,request_id="xyz987"
~~~

- **service**, **route template** (not raw URLs with real UUIDs), and **status_class** have bounded cardinalities, making them suitable tags.
- **latency_ms** is a field for p95/p99/mean statistics (ensure appropriate functions and aggregation types).
- **request_id** stays in a field or trace store; never put it in a TSM tag when every request gets a fresh ID.
- If the company has dynamic routes like **/orders/786215**, never put the raw URL in a tag: every order ID creates a new tag value, whereas **/orders/{id}** stays stable.

These two examples show that tag design must stem from **query questions** and **identity semantics**, not blindly splitting by column name "ID vs. non-ID."

## 12. Schema validation and troubleshooting

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Dashboard shows two curves for one sensor | **s-17** vs. **S-17**; changing site/tags; extra host tag | List distinct tag values and sample tag sets |
| Two sensors' data collapses into one curve | Missing **device** tag in part of the data | Inspect raw line protocol payloads/queries by timestamp |
| Sudden spike in series count | Putting **request_id**, transaction ID, or dynamic URLs in tags | Count cardinality by tag set and compare against expected device count |
| Site filter returns empty | Wrote **Plant-A** but queried **plant-a**, or different tag key spelling | Compare both tag keys and tag values verbatim |
| Too many same-named devices at one site | Device ID is only locally unique | Normalize a global `asset_id` or group by `site+device` |
| Write returns schema error on InfluxDB 3 | Duplicate tag/field key, column limit exceeded, inconsistent column type | Inspect write error, fix schema, test on a fresh table if needed |
| Queries by device are slow | Overly wide time window, excessive cardinality, filtering field instead of tag | Bound time ranges and pick engine-appropriate labels |
| Points fail to appear despite write response | Wrong timestamp/precision, retention expired, wrong tag filter | Verify timestamp and point identity |
| Alert misses disconnected sensor | Evaluating only devices with data in the window | Compare active registry IDs against reporting IDs |
| Two points at the same time unexpectedly overwrite | Same measurement/table + tag set + timestamp | Add real source labels or accurate timestamps; check retries |

**Point inspection checklist:**

1. Copy the exact line protocol entry and identify measurement/table, tag keys, tag values, fields, and timestamp.
2. Verify whether the **tag set uniquely distinguishes all sources in the same measurement at the same timestamp**.
3. Check tag keys/values for **case, whitespace, escaping, and canonical source**.
4. Query raw data over an **absolute time range** wide enough to catch the point before running aggregations.
5. Reconcile physical device count against distinct IDs and series counts to avoid confusing points/series/assets.
6. Verify Telegraf's final output, write permissions, retention, server errors, and physical schema on the target version.

## 13. Applied exercises with solutions

**Exercise 1 — Identify tag keys and tag values**

~~~text
cpu,host=web-01,region=ap-southeast-1 usage_idle=91.2,cores=8i 1735689600000000000
~~~

**Answer:** Tag keys are **host** and **region**; corresponding tag values are **web-01** and **ap-southeast-1**. Fields are **usage_idle** (float) and **cores** (integer). Timestamp is Unix ns. **cpu** is a measurement in OSS 1.x/2.x or a table in v3.

**Exercise 2 — Do two points share the same identity?**

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,site=plant-a,device=s-17 humidity_pct=64.2 1735689600000000000
~~~

**Answer:** They share the **same measurement, same tag set, and same timestamp**. Reordering tags does not create a new logical identity. On TSM 1.x/2.x, the two field sets are merged; on InfluxDB 3 Core, follow Core's duplicate-point rules, especially when fields conflict.

**Exercise 3 — Count series**

A measurement has **3 sites**, each site has **20 devices**, each device emits **1 point/second** for one hour; tags are only **site** and **device** with stable IDs. How many series and points?

**Answer:** **60 series** (3 × 20) and **216,000 points** (60 × 3,600), assuming each device belongs to exactly one site and no samples are dropped. If a **unique per-point request_id** is added to the tag set, nearly all 216,000 points will belong to 216,000 distinct series.

**Exercise 4 — Tag design for HTTP metrics**

An API receives **100,000 requests/day** across only **12 route templates**, and needs p95 latency alerts by route. Should we use tag **route=/orders/{id}** or **path=/orders/784219**?

**Answer:** Use **route template** so the value count stays bounded for easy grouping and alerting; **path** containing order IDs will explode cardinality on TSM. Latency remains a **field**, not a tag.

**Exercise 5 — Device relocated between plants**

Sensor **s-17** operates at **plant-a** on Jan 1 and at **plant-b** on Jan 2. Are both days the same series if **site** is a tag? Should `device_id` change?

**Answer:** **Two different series** because the tag set changed. **Do not change `device_id`** if it is still the same physical sensor; when viewing device history, filter by the stable `device_id`, and when reporting by location keep the `site` at measurement time.

**Exercise 6 — Choosing tag vs. field for an ID**

An event carries a new **trace_id** on every request, but dashboards only need error rates by **service** and **status_class**. What is a sensible design on OSS 2.x?

**Answer:** **service** and **status_class** are tags; **trace_id** is a string field or stored in a tracing system. This avoids creating a new series per request while supporting the required error grouping.

## 14. Summary and official documentation

**Tag keys** name identifying/classifying attributes; **tag values** are strings representing values of those attributes. The **tag set** aggregates those pairs and participates in defining series and point identity alongside measurement/table and timestamp. For metrics, sensors, and events, tag choices must simultaneously satisfy **identity correctness**, **target queries**, **tag combination count**, and **the behavior of your InfluxDB version**.

Official references to verify details before applying:

1. [InfluxDB OSS 2.x — Data elements: tags, series, point](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/).
2. [InfluxDB OSS 2.x — Tags versus fields and schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
3. [InfluxDB OSS 1.x — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/).
4. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
5. [InfluxDB OSS 1.x — Duplicate points FAQ](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
6. [InfluxDB 3 Core — Schema design, primary key, and query priority](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
7. [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
8. [Flux — range, filter, and aggregateWindow](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
9. [Telegraf — MQTT Consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/).
10. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

> **Design principle:** Before adding a new tag, answer three questions: **what source or group does this value distinguish**, **how many tag sets can it generate in real operation**, and **how will dashboards/alerts filter or group by it**. If you cannot answer these yet, revisit the tag's purpose before writing to production.
