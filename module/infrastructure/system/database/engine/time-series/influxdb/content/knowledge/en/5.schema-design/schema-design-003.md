# Designing Measurements for Sensor, Server, and Application Data

> **Chapter: Schema Design — InfluxDB.** In module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, InfluxDB is used to organize and query time-series data for metrics, sensors, and events. This lesson guides designing **measurements** (InfluxDB 1.x/2.x) or **tables** (InfluxDB 3 Core) across three source groups: sensor devices, servers/infrastructure, and applications. The focus is on choosing measurements, tags, fields, and timestamps based on query questions; controlling cardinality, wide/sparse schemas, data types, retention, Telegraf collection, and alerting. Examples are clearly separated by version and query language.

## 1. Learning Objectives

After this lesson, learners can:

1. Design separate measurements/tables for groups of measurements sharing the same semantics, source, and sampling rate; fully specify **tags, fields, timestamp**, and units.
2. Explain why **values frequently filtered/grouped** belong in tags while **time-varying measurements** belong in fields; recognize edge cases requiring trade-offs.
3. Estimate series cardinality on InfluxDB 1.x/2.x TSM, and distinguish cardinality risk from **wide/sparse schemas** and tag ordering in InfluxDB 3 Core.
4. Produce practical schemas for environmental sensors, host CPU/RAM/disk/network, and HTTP/application metrics; avoid dynamic measurement names, field names, and URL paths.
5. Write line protocol and queries in the right language: **InfluxQL 1.x**, **Flux 2.x OSS**, and **SQL 3 Core**; understand how a good schema serves writes, queries, and alerting together.
6. Apply Telegraf, retention, timestamp normalization, readback testing, and safe schema change workflows.

## 2. Start from Query Questions, Not Input JSON

A system has three data sources:

- **Sensors**: read temperature, humidity, and battery per device every 10 seconds; need plant-level averages and alerts for overheating sensors.
- **Servers**: collect CPU, RAM, disk I/O, and network throughput every 10 seconds; need to compare hosts in a cluster and alert on high CPU.
- **Applications**: collect request counts, errors, and total processing time by service/route/status every minute; need to spot which service has a dropping success rate.

Dumping everything into one measurement named `metrics` with hundreds of source-specific fields makes querying and administration harder. Instead, create **measurement groups that are consistent in semantics and schema**.

A schema is considered fit when it clearly answers:

| Design Question | Example Answer |
|---|---|
| What event does one row/point represent? | "One temperature and humidity measurement from sensor s01 at 10:00:00 UTC." |
| Which dimensions will operators filter/group by? | `site`, `sensor_id`, sometimes `environment`. |
| Which quantities need aggregation? | `temperature_c`, `humidity_pct`. |
| Which clock provides the timestamp? | Synchronized device measurement time; gateway records receive time separately if needed. |
| Do fields share the same sampling rate? | Temperature and humidity share the 10-second packet; low-battery events may differ. |
| How long is raw data needed? | 14 days raw, perhaps 180 days of hourly rollups (example only). |
| Which InfluxDB version will run? | 2.x OSS uses TSM/Flux; 3 Core has tables/SQL and different schema limits. |

**Recommended workflow:** list 5–10 critical queries/dashboards/alerts → group data by semantics and sampling cadence → choose tags/fields → calculate cardinality, column count, and point volume → write sample line protocol → run real queries → then roll out fully.

## 3. Common Structure: Measurement/Table, Tags, Fields, Timestamp

Line protocol looks like:

```text
measurement,tag_key=tag_value,tag_key2=tag_value2 field_a=1.23,field_b=42i 1796119200000000000
```

The example timestamp `1796119200000000000` is Unix **nanoseconds**, equivalent to `2026-12-01T10:00:00Z`. If the timestamp is omitted, the server assigns its current ingestion time; for backfilled sensor data, this can corrupt history.

| Component | Characteristics | Good Examples | What to Avoid |
|---|---|---|---|
| Measurement (1.x/2.x), table (3 Core) | Groups data of the same kind | `sensor_environment`, `host_cpu`, `app_http_1m` | `sensor_s01_temperature` creating new names per ID; stuffing all sources into `metrics`. |
| Tag | **String** metadata useful for filtering/grouping | `site=hcm-a`, `device_id=s01`, `service=checkout` | Rapidly changing values like temperature; unbounded unique request IDs on TSM. |
| Field | Values to measure/aggregate; float, integer, string, boolean… | `temperature_c=28.4`, `count=42i`, `healthy=true` | Writing `temperature_c="28.4"` as a string and expecting `MEAN`. |
| Timestamp | Observation time in UTC with declared precision | Unix ns, or seconds with matching `precision` | Confusing milliseconds with nanoseconds; separate timestamps per field of the same sample. |

Valid point example:

```text
sensor_environment,site=hcm-a,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0,battery_v=3.74 1796119200000000000
```

Here `site` and `sensor_id` identify the source; `temperature_c`, `humidity_pct`, and `battery_v` are numeric measurements; `time` marks when they were measured. Fields measured **at the same time** are written in **one point**, avoiding sparse rows (especially in InfluxDB 3).

**Line protocol syntax:** there is **one space** between measurement/tags and fields, and one space between the field set and timestamp; integers take suffix `i`, floats are written as `28.4`, booleans as `true`, and strings are enclosed in double quotes. Spaces, commas, and equals signs in keys/tags have escaping rules; prefer simple keys like `temperature_c` to avoid escaping. The sample timestamp is in nanoseconds; sending seconds requires declaring precision on the API.

### 3.1. One Point Is Not a Transactional Row

Across both engine families, point identity involves measurement/table + tag set + timestamp. Writing two points with the same identity can merge field sets. InfluxDB 1.x/2.x TSM uses the newer value for an overlapping field; **InfluxDB 3 Core does not guarantee last-write-wins** on conflicting field values. Therefore, schemas for orders, payments, and updates requiring atomicity belong in an OLTP system rather than relying on TSDB point overwrites.

## 4. Naming Rules and Splitting Measurements

### 4.1. Group by Observed Entity and Row Shape

Measurement/table names should describe points with **the same semantics, data types, and similar write cadence**. Some options:

| Source | Proposed Measurement/Table | Suggested Tags | Suggested Fields |
|---|---|---|---|
| Air sensor | `sensor_environment` | `site`, `sensor_id` | `temperature_c`, `humidity_pct`, `battery_v` |
| Machine vibration | `machine_vibration` | `site`, `machine_id`, `axis` | `rms_mm_s`, `peak_mm_s` |
| Host CPU | `host_cpu` | `environment`, `host`, `cpu` | `usage_user`, `usage_system`, `usage_idle` |
| Host RAM | `host_memory` | `environment`, `host` | `available_bytes`, `used_percent` |
| Disk I/O | `host_diskio` | `host`, `device` | `read_bytes`, `write_bytes` |
| Per-minute HTTP rollup | `app_http_1m` | `environment`, `service`, `route`, `method`, `status_class` | `requests`, `duration_sum_ms` |

These are **designer-proposed schemas**, not the default measurement names emitted by Telegraf. Telegraf `inputs.cpu` emits `cpu` by default and `inputs.mem` emits `mem`. To standardize on `host_cpu`/`host_memory`, configure `name_override` or an explicit processor.

### 4.2. Do Not Hide Data Inside Measurement or Field Names

```text
# NOT RECOMMENDED: each sensor and site creates a new measurement name
sensor_hcm_s01_temperature value=28.4 1796119200000000000
sensor_hcm_s02_temperature value=28.7 1796119200000000000

# NOT RECOMMENDED: field key varies by device ID
sensor_environment s01_temperature_c=28.4,s02_temperature_c=28.7 1796119200000000000

# RECOMMENDED: fixed names, metadata in tags, measurements in fields
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4 1796119200000000000
sensor_environment,site=hcm,sensor_id=s02 temperature_c=28.7 1796119200000000000
```

The first two anti-patterns make filtering by site hard, proliferate measurement/column names, and turn schema into data. Put **each attribute into a tag/field with a stable name**, and keep varying data inside **values**.

### 4.3. Merge Fields or Split Measurements?

**Merge fields** when they describe the same observation, share the same classification dimensions and timestamp, and are usually queried together: temperature + humidity in one packet.

**Split measurements/tables** when they differ in sampling cadence, units, tag granularity, retention, access permissions, or are typically queried independently: 1 kHz vibration data vs. 5-minute battery readings; per-core host CPU vs. host-level memory; error event logs vs. aggregated metrics.

In **InfluxDB 3 Core**, a table with many columns where most rows lack values becomes a **sparse schema**; a table with too many columns is a **wide schema**. Both incur storage and read overhead. Do not force CPU, MQTT sensors, and HTTP requests into one table just because all have `time`.

In InfluxDB 1.x/2.x, creating too many measurements or tag combinations also impacts metadata/series indexes. Thus, **one measurement per entity** and **one measurement for the entire universe** are both extremes to avoid.

## 5. Complete Design for Sensor Data

### 5.1. Scenario and Query Questions

A factory has 300 environmental sensors across 3 sites; each sensor sends temperature and humidity every 10 seconds, and battery voltage every 60 seconds. Operators ask:

1. What is the 5-minute average temperature at the HCM site?
2. Which sensors measured temperatures above 38°C for 2 minutes?
3. Which sensors have not sent data for 3 minutes?
4. Which sensors have low battery, and does low battery affect data quality?
5. Do we need to plot history after a device goes offline and backfills?

Baseline schema:

| Component | Recommendation | Rationale |
|---|---|---|
| Measurement | `sensor_environment` | Groups environmental measurements only. |
| Tags | `site`, `sensor_id` | Filter/group by site and device. |
| Fields | `temperature_c`, `humidity_pct` | Float values for AVG/MIN/MAX aggregation. |
| Timestamp | `measured_at` normalized to UTC | Preserves measurement time even on late delivery. |
| Separate table/measurement if needed | `sensor_battery` | Battery is sampled less often; avoids sparse rows from different timestamps. |

Line protocol examples at the same measurement time:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
sensor_environment,site=hcm,sensor_id=s02 temperature_c=29.1,humidity_pct=65.1 1796119200000000000
sensor_battery,site=hcm,sensor_id=s01 battery_v=3.74,low_battery=false 1796119200000000000
```

**Why use a separate `sensor_battery`:** if battery is only reported once a minute, do not fabricate `battery_v` for the other nine 10-second samples. However, if the 10-second payload already includes battery every time, merging `battery_v` into `sensor_environment` is reasonable; let the actual data shape guide you.

Do not store `sensor_location="VN/HCM/Line1/Air"` and rely on regexes to find the site. Use structured tags `site=hcm`, `zone=line1` when `zone` is actually queried; avoid adding unused tags.

### 5.2. When Devices Move or Hardware Is Replaced

- `sensor_id` should be a **stable physical or well-defined logical device identifier**. When hardware is replaced, decide whether to keep the measurement identity or create a new one.
- `site`/`zone` reflects state over time; when a device moves sites, new points carry the new site while old points retain the old site. **Do not** expect a one-time metadata update to rewrite historical tags.
- Long descriptive metadata (maintenance logs, detailed serial numbers, owners, machine diagrams) belongs in an asset registry/RDBMS. Do not copy entire device config JSON blobs into dozens of tags.
- If per-`sensor_id` series exceed TSM cardinality limits, consider grouping by `site`/group or a different architecture; do not arbitrarily drop `sensor_id` if queries require per-sensor detail.

### 5.3. Schema Design Against Timestamp Skew

With sensor data, there are at least two timestamps: **event time** when measured and **receive time** when the gateway receives it. InfluxDB uses `time` for the chosen timestamp; if the client omits it, the server assigns receive time.

Designs should preserve trustworthy measurement timestamps and optionally include quality metadata:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0,clock_offset_ms=12i 1796119200000000000
```

Only include `clock_offset_ms` when the gateway can genuinely measure the offset. Some devices without reliable clocks may have to use gateway receive time accompanied by a label like "source timestamp unknown." A good schema cannot automatically fix an already corrupted timestamp.

## 6. Designing Measurements for Server Metrics

### 6.1. Do Not Mix Host-Level and CPU-Core-Level Metrics

CPU can be measured **host-wide** and **per core**, while RAM is **host-level**. Combining them into one measurement where `cpu` tag exists for CPU rows but is absent for RAM rows complicates `GROUP BY` queries and creates sparse schemas. Split them:

```text
# Normalized system example; Telegraf defaults to cpu/mem.
host_cpu,environment=prod,host=web-01,cpu=cpu-total usage_user=11.2,usage_system=7.1,usage_idle=81.7 1796119200000000000
host_cpu,environment=prod,host=web-01,cpu=cpu0 usage_user=13.5,usage_system=8.2,usage_idle=78.3 1796119200000000000
host_memory,environment=prod,host=web-01 available_bytes=8589934592i,used_percent=62.4 1796119200000000000
```

**If you only need total host CPU**, collect `cpu-total` and disable `percpu` to reduce series count, write volume, and query cost. If you must detect a single overloaded core, keep per-core data and define how dashboards aggregate it.

### 6.2. Recommended Metric Groups

| Measurement | Granularity | Recommended Tags | Fields / Semantics |
|---|---|---|---|
| `host_cpu` | Per host or core | `environment,host,cpu` | `usage_user`, `usage_system`, `usage_idle` as percentages over the measurement interval. |
| `host_memory` | Per host | `environment,host` | `available_bytes`, `used_percent`. |
| `host_diskio` | Per disk device | `environment,host,device` | `read_bytes`, `write_bytes` as cumulative counters if emitted that way by the source. |
| `host_network` | Per interface | `environment,host,interface` | `bytes_recv`, `bytes_sent` counters; compute rate at query/processing time. |
| `host_disk_usage` | Per filesystem/mount | `environment,host,mount` | `free_bytes`, `used_percent`. |

**Semantic boundary:** CPU usage (an interval gauge) differs from `bytes_recv` (a monotonically increasing counter). Do not take `MEAN(bytes_recv)` and call it bandwidth! Bandwidth approximates `delta(bytes_recv)/delta(time)`, accounting for counter resets across reboots and counter wraps.

**Volatile labels:** hosts managed by container orchestration can change names or IDs frequently. `host`, `cluster`, and `environment` are useful tags, whereas `container_id`/`pod_uid` grow series count over deployment lifecycles. On TSM, deciding whether to keep these IDs as tags or move them to logs/traces must be based on query needs and capacity.

### 6.3. Names and Units Must Be Consistent

`used_percent` on a **0–100** scale vs. `usage_fraction` on **0–1** must have distinct names. `available_bytes` is in bytes and `available_gib` is in GiB; never mix both units in the same field. Standardize on well-documented SI/IEC base units and convert at the presentation tier.

If hosts have different CPU core counts, never simply add or average per-core percentages across hosts as a cluster-wide percentage. Define and document a weighted average formula.

## 7. Designing Measurements for Applications

### 7.1. Observing HTTP Requests from Services

Application teams need:

- Request rate (RPS) by service, route, and method.
- Error rate by status class (2xx/4xx/5xx).
- Average and p95/p99 latency by route and time.
- Post-deployment shifts and alerts when error rates rise.

At high traffic, writing **one InfluxDB point per request** is not always necessary. You can emit **1-minute rollups** per tag combination:

```text
app_http_1m,environment=prod,service=checkout,route=/orders/{id},method=POST,status_class=2xx requests=320i,duration_sum_ms=47200.0 1796119200000000000
app_http_1m,environment=prod,service=checkout,route=/orders/{id},method=POST,status_class=5xx requests=8i,duration_sum_ms=3410.0 1796119200000000000
```

These are **two distinct points** because `status_class` differs. The timestamp represents the **start of the 1-minute window** (e.g., 10:00:00 UTC), not individual request times; all services must follow the same bucketing rule.

Aggregated fields:

- `requests`: number of requests in the window; integer.
- `duration_sum_ms`: sum of processing durations in the group; float.
- You may add `duration_count`, `duration_max_ms`, and `error_count` if consistently defined; do not emit equivalent quantities under different names across services.

From the two sample points: total requests = `320 + 8 = 328`, 5xx count = 8, 5xx error rate ≈ `8/328 ≈ 2.44%`. If 4xx does not appear in the data, do not automatically assume 0 without checking filter conditions and collection pipelines.

**Note on p95:** Do not average per-service/per-route p95 values to estimate system-wide p95. Percentiles do not aggregate via simple averaging. If accurate or approximate aggregated p95 is needed, use histogram buckets/distributions with a uniform schema and proper algorithm, or retain raw samples in an analytics store sized for the volume.

### 7.2. Use Route Templates, Not Concrete URLs in Tags

```text
# AVOID: every ID creates a new tag value
app_http_1m,route=/orders/10001 requests=1i 1796119200000000000
app_http_1m,route=/orders/10002 requests=1i 1796119200000000000

# PREFER: normalized router/HTTP framework route
app_http_1m,service=checkout,route=/orders/{id},method=GET,status_class=2xx requests=145i 1796119200000000000
```

`route=/orders/{id}` keeps label count bounded and enables error-rate computation per endpoint. Do not put `request_id`, `trace_id`, `user_id`, email, or full URLs with query strings into tags on TSM if they grow without bound. Trace IDs belong in a tracing system; for correlation, you can store an exemplar field or trace reference in logs per data policy.

In **InfluxDB 3 Core**, high cardinality is handled much better than in TSM, but that **does not require** making unique IDs tags for every request. Only do so when queries genuinely filter by ID, data volume is known, and real load testing has been done. Many tags also complicate sort keys.

### 7.3. Avoid Ambiguity Between Request Events and Aggregated Data

If a measurement named `app_http_1m` represents **per-minute** metrics, do not also write individual request events into it. Single request events belong in `app_http_events` (if raw event storage is truly needed) or in logs/traces. The two shapes have different granularities, retentions, and deduplication rules.

**Do not overwrite a same-timestamp point to increment `requests` from 1 → 2 → 3.** InfluxDB does not perform atomic increments on fields like an OLTP counter. Clients must aggregate properly before writing or manage window idempotency/recomputation; notably, InfluxDB 3 Core does not guarantee "last write wins" on overlapping field writes.

## 8. Tags, Fields, and Cardinality by Version

### 8.1. InfluxDB 1.x/2.x TSM: Series Cardinality Is a Core Design Cost

In TSM, a **series key** in the glossary consists of measurement, tag set, and **field key**. For example:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
```

There is one measurement + tag set combination, yet the two field keys `temperature_c` and `humidity_pct` form **two series under the TSM definition**. This is why you must distinguish **tag-set combinations** from **series** when estimating.

Estimation formula:

```text
S_TSM ≈ Σ_m Σ_{tag_set ∈ m} number of field_keys actually present in tag_set

Example: 300 sensors, each belonging to exactly 1 site, 2 field keys:
S ≈ 300 × 2 = 600 series (in measurement sensor_environment).
```

**Do not** multiply further by 3 sites in the example above, because `site` is a **dependent** attribute of each sensor rather than generating independent combinations. However, if each sensor also has a `mode` tag taking 4 distinct values over time, actual combinations could grow nearly 4x.

Impact examples by design:

| Design | Illustrative TSM Estimate | Notes |
|---|---|---|
| 300 sensors × 2 fields, fixed site per sensor | About **600 series** | Usually acceptable, still run load tests. |
| 500 hosts × (8 CPU cores + 1 total) × 3 fields | About **13,500 series** | Can be reduced via `percpu=false` if only CPU total is needed. |
| 100,000 unique request IDs/day × 1 field | About **100,000 new series/day** | TSM risks rapid metadata/index growth, especially with long retention. |
| 20 route templates × 3 status classes × 2 fields | Up to **120 series** for a fixed service/method/environment | Multiply only dimensions that are truly independent and present. |

These are **illustrative estimates**, not universal hard limits for every InfluxDB 1.x/2.x deployment. Index type, version, hardware, series creation rate, and actual queries determine system stability.

**Inspection queries in InfluxQL 1.x** (may require appropriate privileges):

```sql
SHOW SERIES CARDINALITY ON "observability"
SHOW TAG KEYS FROM "sensor_environment"
SHOW FIELD KEYS FROM "sensor_environment"
```

In 2.x, Flux provides `influxdb.cardinality()`; InfluxQL via compatibility can run cardinality commands when API/mappings are configured. Verify the data source and query engine of your running instance before copying commands.

### 8.2. InfluxDB 3 Core: Do Not Blindly Transfer TSM Rules

InfluxDB 3 Core uses IOx, stores columnar/Parquet data, and **supports high tag cardinality**; do not mechanically apply "every high-cardinality ID tag is wrong." Still, poor schemas cause errors and overhead:

- **Point primary key** is table + tag set + timestamp; tag combinations define rows and sort order.
- **Too many tag columns** complicate sort keys and increase processing cost.
- **Wide table:** too many tag/field columns exceed configured column limits or slow queries down.
- **Sparse table:** rows lack matching fields/tags, leaving most columns null and wasting resources.
- **Tag/field name collision in the same table** causes a column conflict and rejected writes.
- **Inconsistent field types** against the table schema cause batch rejections.
- **Tag order on the first write** establishes key column ordering. Put frequently filtered tags first, followed by less used tags; established column order cannot be arbitrarily reordered by later writes.

Example for table `sensor_environment` where queries filter by site first, then sensor:

```text
# A single line shapes the schema when a new table forms in InfluxDB 3 Core.
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
```

If most queries filter `site` then `sensor_id`, this tag order fits. **Version note:** on InfluxDB 1.x/2.x TSM, documentation recommends sorting tag keys lexicographically to optimize writes; on **3 Core**, documentation advises ordering by **query priority on the first write**. These two recommendations belong to **two different engines** and should not be mixed up.

### 8.3. Version Comparison from a Schema Perspective

| Criterion | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
|---|---|---|---|
| Grouping unit | measurement in database/RP | measurement in bucket | table in database |
| Primary storage engine | TSM/TSI depending on config | TSM/TSI | IOx/Parquet |
| Cardinality pressure | High series cardinality incurs RAM/index cost | Similar to TSM family | Designed for high tag cardinality, yet tables and queries still need tuning |
| Primary query language | InfluxQL | Flux, InfluxQL compatibility | SQL or InfluxQL; **no Flux** |
| Data types, schema | String tags, typed fields; avoid type conflicts | Similar to 1.x | Typed tag/field columns with column limits; tag/time primary key |
| Splitting measurements | Based on queries and series count | Based on queries and series count | Based on queries, wide/sparse schemas, and tag order |
| Retention | Retention policy | Bucket retention | Database retention |

**Warning:** differences across Core/Enterprise/Cloud must be confirmed per product. Guidance on first-write tag ordering and native SQL in this lesson targets **InfluxDB 3 Core**. Do not assume every product named "InfluxDB 3" shares identical resource limits or APIs.

## 9. Handling Sparse Data, Missing Fields, and Field Types

### 9.1. Sparse Schemas Are Not "Magical Compression"

Consider a shared `all_metrics` table:

```text
all_metrics,source=sensor,sensor_id=s01 temperature_c=28.4 1796119200000000000
all_metrics,source=server,host=web-01 cpu_usage_pct=75.0 1796119200000000000
all_metrics,source=app,service=checkout requests=320i 1796119200000000000
```

After a few months, the table may have columns `sensor_id,host,service,temperature_c,cpu_usage_pct,requests` where each row populates only a few columns. On Core, this is a **sparse table**; on 1.x/2.x, queries must still deal with heterogeneous measurements and field subsets.

Split the schema instead:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4 1796119200000000000
host_cpu,environment=prod,host=web-01 usage_idle=25.0 1796119200000000000
app_http_1m,service=checkout requests=320i 1796119200000000000
```

### 9.2. Distinguish Null, Missing Points, and Zero Values

- **Zero** is a measured value: `requests=0i` means there truly were zero requests in a window *if the producer measured that window*.
- **No point** means no data was received, possibly due to agent failure or network outage, and cannot be assumed to be zero.
- **Missing field** inside an existing point does not mean zero; the sensor may not have provided it in that reading.

For example, if the temperature probe fails while humidity still works: write only `humidity_pct` if that is the real reading; monitor quality with an explicit status field/tag and separate **freshness/no-data alerts**. Do not coerce missing fields to 0°C, which corrupts `AVG`.

### 9.3. Standardize Data Types Before Ingestion Runs

```text
# VALID: float
sensor_environment,site=hcm,sensor_id=s01 temperature_c=28.4 1796119200000000000

# VALID: boolean
sensor_quality,site=hcm,sensor_id=s01 calibrated=true 1796119200000000000

# VALID: integer with i suffix
app_http_1m,service=checkout requests=320i 1796119200000000000

# INVALID FOR temperature_c ALREADY DECLARED AS float:
sensor_environment,site=hcm,sensor_id=s01 temperature_c="error" 1796119210000000000
```

Separate sensor errors into a status field/table, such as `sensor_quality error_code="E42",healthy=false`, rather than changing `temperature_c` from float to string when a device reports an error.

InfluxDB 1.x/2.x TSM enforces field types per shard/storage boundary with specific nuances; having different types for the same field key across shards complicates queries. InfluxDB 3 Core enforces table column schemas more strictly. The safe deployment rule for both is **one field key, one meaning, and one type throughout its lifecycle**.

## 10. Query Examples Using the Designed Schema

The three languages below are **not syntax-interchangeable**. Queries assume data exists in the matching destination and time range; examples use windows relative to now to illustrate continuous workloads.

### 10.1. InfluxDB 1.x OSS — InfluxQL

Requirement: 5-minute average temperature per sensor at site HCM over one hour:

```sql
-- InfluxQL 1.x, in a database containing measurement sensor_environment.
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "sensor_environment"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY time(5m), "sensor_id"
fill(none)
```

Tag `site` filters by site and `sensor_id` forms the groups. If `site`/`sensor_id` were placed in fields instead, InfluxQL would not support `GROUP BY` on them the way indexed tags do.

Server CPU example:

```sql
SELECT MEAN("usage_idle")
FROM "host_cpu"
WHERE time >= now() - 30m
  AND "environment" = 'prod'
  AND "cpu" = 'cpu-total'
GROUP BY time(1m), "host" fill(none)
```

To approximate CPU busy as 100% minus idle, compute it at query/dashboard time per the agent's CPU semantics; do not assume `usage_user` encompasses system, iowait, and steal.

### 10.2. InfluxDB 2.x OSS — Flux

Query sensor temperature over time:

```flux
// InfluxDB 2.x OSS: bucket observability, measurement sensor_environment.
from(bucket: "observability")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false
  )
  |> yield(name: "mean_temperature")
```

Flux preserves group keys corresponding to series by default; if you need to combine **all sensors into a single site mean**, explicitly change grouping and decide whether you want a **sample-weighted** or **per-sensor-weighted** average (sensors sampling faster can outweigh others).

### 10.3. InfluxDB 3 Core — SQL

Query average temperature by site and 5-minute window:

```sql
-- SQL on InfluxDB 3 Core; executed against database observability.
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM sensor_environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY 1, 2
ORDER BY window_start
```

This uses **InfluxDB 3 Core** SQL syntax (`date_bin`). Do not send this query to InfluxQL 1.x or Flux 2.x.

With the per-minute HTTP summary table, compute requests and 5xx rate by group:

```sql
-- SQL 3 Core: total requests and 5xx count by service, 5-minute window.
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  service,
  SUM(requests) AS total_requests,
  SUM(CASE WHEN status_class = '5xx' THEN requests ELSE 0 END) AS server_errors
FROM app_http_1m
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, 2
ORDER BY window_start, service
```

Error rate = `server_errors / total_requests` when the denominator exceeds 0; cast to float if needed to avoid integer division in the client. More importantly, `app_http_1m` must be an accurate rollup free of missing/duplicate windows; a sound schema alone does not guarantee a correct aggregation pipeline.

## 11. Collecting with Telegraf While Controlling Schema

Telegraf provides input plugins such as `cpu`, `mem`, `diskio`, `net`, `prometheus`, and `mqtt_consumer`. The output plugin targets the InfluxDB endpoint; the final schema also depends on measurement names, default tags, and transformations (processors/aggregators).

### 11.1. CPU + Memory Example to InfluxDB 2.x OSS

```toml
# telegraf.conf for 2.x OSS; replace host, token, org, and bucket as needed.
[agent]
  interval = "10s"
  flush_interval = "10s"

[global_tags]
  environment = "prod"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  name_override = "host_cpu"

[[inputs.mem]]
  name_override = "host_memory"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "observability"
```

**Expected output:** instead of `cpu` and `mem`, Telegraf emits measurements `host_cpu` and `host_memory`; CPU has only the total series `cpu=cpu-total`, memory is host-level; `environment=prod` is a global tag. Telegraf typically attaches a `host` tag from agent config/hostname. **Field names still follow the plugin**: `inputs.mem` emits fields such as `available` and `used_percent`; if your internal standard requires `available_bytes`, use an explicit rename processor rather than assuming `name_override` renames fields.

Command to test collection output:

```bash
# Inspect metrics emitted by inputs; does not replace readback queries from InfluxDB.
telegraf --config telegraf.conf --test
```

`--test` is useful for polling inputs such as CPU/memory; **service inputs** (MQTT listener, etc.) require an appropriate test/wait setup. Do not treat a passing input test as proof that the output server accepted the data.

### 11.2. Keep Inputs and Switch Output to InfluxDB 3 Core

If the target is **InfluxDB 3 Core**, with Telegraf **1.38 or newer** you can use the native v3 output:

```toml
# Replaces outputs.influxdb_v2 above; do not enable both unless dual-writing.
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "observability"
```

InfluxDB 3 Core also accepts v1/v2-compatible write APIs, but successful writes do not mean 2.x **Flux** dashboards will run on Core: Core uses **SQL or InfluxQL** and does not support Flux. A Core database is the write target; it does not use the 2.x organization/bucket model.

**Important before the first write to Core:** if you have chosen a key tag ordering, control the very first line protocol payload that touches the table. Telegraf may add tags or sort tags differently from handwritten examples; **inspect actual output in a test environment** before creating production tables so column order matches expectations.

### 11.3. MQTT Sensors: Parser Must Preserve Timestamp and Schema

Sensor payload (Unix milliseconds UTC):

```json
{
  "sensor_id": "s01",
  "site": "hcm",
  "measured_at_ms": 1796119200000,
  "temperature_c": 28.4,
  "humidity_pct": 66.0
}
```

Example input using `json_v2`:

```toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/environment"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_environment"
    timestamp_path = "measured_at_ms"
    timestamp_format = "unix_ms"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "site"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "sensor_id"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "humidity_pct"
      type = "float"
```

You can pair this with **either output** from 11.1 (2.x) or 11.2 (3 Core), depending on destination. The parser extracts `measured_at_ms` as the **event timestamp**; omitting timestamp configuration causes points to carry receive time, distorting history when gateways backfill. Telegraf only parses; it cannot verify whether a sensor's clock is accurate. Validate clock skew and late arrivals at the source/gateway layer.

### 11.4. Collecting Prometheus Metrics into InfluxDB 3 Core

When sending Telegraf `inputs.prometheus` metrics to Core, InfluxData recommends `metric_version = 1`:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  metric_version = 1
```

With `metric_version=1`, each Prometheus metric name becomes a Telegraf metric/table name with appropriate fields; `metric_version=2` can collapse many metric names into **field columns of a single large, sparse table**. This difference matters especially for InfluxDB 3 Core. Before enabling, inspect parser output and resulting table/column counts against actual system limits.

## 12. Schema-Aligned Retention, Downsampling, and Alerting

### 12.1. Schema and Retention Must Be Designed Together

300 devices sampling every 10 seconds:

```text
300 devices × (86,400 seconds/day ÷ 10 seconds/sample)
= 2,592,000 device-samples/day

If each sample contains 2 fields at the same timestamp:
- raw points ≈ 2,592,000 points/day;
- field values ≈ 5,184,000 values/day.
```

This is an **estimate before compression and metadata/overhead**, not byte size on disk. If sensors are only online 80% of the time or battery reports once per minute, recalculate based on the actual pattern. Project point count, field values, and retention separately; do not rely solely on "number of measurements" to forecast capacity.

Illustrative data policies (assumptions to adjust per requirements):

| Data Type | Illustrative Raw Retention | Aggregated Data | Rationale |
|---|---|---|---|
| 10-second sensors | 14 days | 5-minute / 1-hour for 180 days | Recent fault detection and trend analysis. |
| 10-second host CPU/RAM | 7 days | 1-minute / 1-hour for 90 days | Real-time alerting, capacity planning. |
| 1-minute HTTP request rollup | 30 days | 15-minute / 1-hour for 365 days | Service SLO tracking and trends. |
| Audit/financial events | Suitable business store | Separate metrics if needed | Do not use TSDB retention as the sole system of record. |

**Retention by version:** InfluxDB 1.x uses **retention policies**, InfluxDB 2.x OSS uses **bucket retention**, and InfluxDB 3 Core uses **database retention**. When raw and rollup require different retention periods, design separate destinations according to **product capabilities**; do not copy v2 bucket API scripts to Core.

For late-arriving sensor data, retention usually evaluates against the **point timestamp** (event time if provided), not simply upload time. Ensure the replay horizon is shorter than raw retention, or maintain an alternate backfill/archive path.

### 12.2. Downsampling Changes Both Schema and Semantics

A temperature rollup might be measurement `sensor_environment_5m` with:

```text
sensor_environment_5m,site=hcm,sensor_id=s01 temperature_avg_c=28.7,temperature_min_c=28.0,temperature_max_c=29.1,sample_count=30i 1796119200000000000
```

Points are timestamped at the **start of the 5-minute window**, and `sample_count` helps assess quality/completeness; if a sensor goes offline, never treat `sample_count=30i` as guaranteed.

InfluxDB 1.x has Continuous Queries for resampling, 2.x has Flux tasks, and InfluxDB 3 Core has the Processing Engine and dedicated query/processing mechanisms. These tools are **not one-to-one equivalents**; verify syntax, windowing, data lateness, retention, and duplicate-write risks per version.

### 12.3. Designing Schemas for Accurate Alerting

- Sensor temperature alerts need `site`, `sensor_id`, `temperature_c`, and the latest timestamp.
- Host CPU alerts need `host`, `cpu=cpu-total` (for host-wide alerts), and a clearly defined CPU usage field.
- App error rates require **compatible numerators and denominators across route/method/service/window**; never divide 5xx errors from one service by total traffic of another.
- Every alert must define handling for **no data**, late points, future timestamps, and missing rollups.

One crucial point: **tags are the alert grouping mechanism**, so if a rule spawns an alert instance per `trace_id` or `request_id`, rule instances explode. Tag choices directly govern alert usability.

## 13. A Controlled Schema Change Process

Once dashboards and alerts depend on a schema, changing `temperature_c` to `temp` is no longer a simple rename. Recommended workflow:

1. **Write a schema contract:** for each measurement/table record name, row definition, tag keys and value domains, field keys, types, units, timestamp semantics, cadence, and retention.
2. **Lock critical queries:** who filters by `site/host/service/route`, which windows, and what columns queries must return.
3. **Create test fixtures:** a few points per source covering missing fields, late arrivals, reconnects, wrong field types, and multiple sensors/hosts.
4. **Check cardinality/columns:** forecast tag combinations and field keys on TSM; tag/field columns, null density, and first-write key order on Core.
5. **Run parallel writes on renames:** when changing measurements, producers can dual-write during a bounded transition period; migrate dashboards to the new schema and schedule retirement of the old data.
6. **Read back data:** confirm not just HTTP write success, but that queries return points in the right table, tags, field types, timestamps, sample counts, and permissions.
7. **Measure performance:** query p95 latency, write throughput, schema errors, TSM series cardinality, Core column/null counts, storage size, and timeouts.
8. **Migrate/govern:** backfill if required; recompute rollups for affected windows; audit all alerts and retention before retiring the old schema.

### 13.1. Sample Schema Contract a Team Can Adopt

| Attribute | Specification for `sensor_environment` |
|---|---|
| Point meaning | One environmental reading from **one sensor** by event time. |
| Measurement/table | `sensor_environment` |
| Required tags | `site`, `sensor_id` |
| Required fields | At least one valid measurement: `temperature_c` or `humidity_pct`; normal pipeline runs include both. |
| Type/unit | `temperature_c`: float °C; `humidity_pct`: float %. |
| Timestamp | Unix ns UTC of measurement time; clock quality evaluated. |
| Expected cadence | 10s/sensor; dropped samples marked no-data, never auto-filled with zero. |
| Late-arriving data | Accepted and distinguished from arrival time; raw retention covers replay horizon, rollups have recompute schedule. |
| Primary queries | Mean/max by site/sensor per 5 minutes. |
| Primary alerts | `temperature_c > 38` over defined duration; stale data if sensor silent past threshold. |
| Schema owner | Ingestion team + telemetry team responsible for reviewing all changes. |

### 13.2. Post-Write Data Verification Checklist

- [ ] Measurement/table names are stable, never generated from sensor/host IDs.
- [ ] Tags match each source's expected set, without dynamic URLs or sensitive user IDs.
- [ ] Fields have consistent types and units; never write error strings into float fields.
- [ ] Timestamps and precision are correct; backfills preserve event time.
- [ ] Multi-field readings share timestamp/tags when measured together.
- [ ] No tables are simultaneously wide and sparse from mixing unrelated sources.
- [ ] On TSM, series estimates account for field keys and actual tag combinations.
- [ ] On 3 Core, first-write tag order, column counts, and table limits are verified for the version.
- [ ] Primary queries work in InfluxQL/Flux/SQL for the active system.
- [ ] Retention, downsampling, no-data alerts, and replay/backfill are tested.

## 14. Exercises and Solutions

### Exercise 1 — Choosing Tags vs. Fields

A system has 1,000 sensors. Each sample contains `factory_id`, `device_id`, `temperature_c`, `battery_v`, `firmware_version`, and timestamp. You need to filter sensors by factory, chart temperatures, and analyze firmware errors.

**Suggested solution:**

- `factory_id` and `device_id` are tags as identity/filter dimensions.
- `temperature_c` and `battery_v` are float fields.
- `firmware_version` can be a tag **if** comparing/alerting by firmware version is needed and value count is stable; if recorded only for history, it can be a string field or looked up in an asset registry.
- Timestamp is synchronized measurement time. On TSM, evaluate how `firmware_version` updates increase tag combinations over time.

### Exercise 2 — Calculating Cardinality

There are 200 servers, each with 8 CPU cores and one CPU total, writing 3 CPU fields every 10 seconds. Tags are `host` and `cpu`; `environment` is fixed per host.

**Question:** estimate TSM series if storing both per-core and total? If storing only total?

**Solution:**

- Both per-core and total: `200 × (8+1) × 3 = 5,400` series.
- Total only: `200 × 1 × 3 = 600` series.
- Do not multiply further by the number of environments if each host belongs to one environment; dependent tags do not generate new combinations.
- 3 Core does not use the same "TSM series threshold" model; inspect tag count, columns, and actual queries.

### Exercise 3 — Fixing a Broken HTTP Schema

A team writes:

```text
http,request_id=req_12345,path=/orders/10001 latency_ms=176.0 1796119200000000000
http,request_id=req_12346,path=/orders/10002 latency_ms=191.0 1796119201000000000
```

In 2.x TSM, request IDs and URLs constantly produce new values. Queries need p95 by endpoint and error rate by service.

**Solution:**

1. Remove `request_id` from primary metrics tags; keep correlation IDs in logs/tracing.
2. Normalize `path` to `route=/orders/{id}`, and add `service`, `method`, and `status_class` with controlled value sets.
3. Choose histogram/distribution metrics or suitable raw request samples to compute p95; do not average p95 rollups.
4. If using 1-minute rollups, record `requests` and `duration_sum_ms` keyed by service/route/method/status_class/window; define deduplication.
5. Evaluate tag combinations, throughput, retention, and alert queries before production.

### Exercise 4 — Splitting Fields

A temperature sensor reports every 10 seconds, battery voltage every 5 minutes, and GPS once an hour. Should all be written to one measurement with columns `temperature_c`, `battery_v`, `lat`, `lon`?

**Solution:** If most rows only have temperature while battery and GPS rarely appear, **InfluxDB 3 Core** will end up with a sparse schema; consider separate measurements/tables `sensor_environment`, `sensor_battery`, and `sensor_location`. When fields are measured at the same timestamp and queried together, merging makes more sense. Decide based on cadence and queries; there is no rule that "all fields from the same device must live in one measurement."

### Exercise 5 — Debugging Write Failures

A point is rejected on ingest:

```text
sensor_environment,site=hcm,sensor_id=s01 temperature_c="29.1" 1796119200000000000
```

In table `sensor_environment`, `temperature_c` currently has type float. What is the cause and how do you fix it?

**Solution:** Quotes turn `"29.1"` into a **string field value**, conflicting with the existing float schema. The producer should parse/validate it to `29.1` before sending; if a payload cannot be parsed, record the error in a separate event/status field. Never rename fields or break the existing schema just to accept malformed payloads.

## 15. Conclusion

Designing a measurement/table in InfluxDB starts with **what quantities are measured, on which entities, at what times, and how they will be queried**. Sensor data needs device identification and preserved measurement times; host metrics need separation across host/core/device levels and clear distinction between gauges and counters; application metrics need stable route/status/service labels and clear rollup definitions. Tags support filtering and grouping while fields store measured values; both require consistent types, units, and lifecycles.

**Version decision point:** InfluxDB **1.x/2.x TSM** must control series cardinality across measurement + tag set + field keys; InfluxDB **3 Core** handles high tag cardinality far better but demands attention to wide/sparse tables, column limits, and tag ordering at table creation. A schema is only complete when Telegraf/applications write cleanly, queries read back properly in the right language, dashboards/alerts are accurate, and retention meets operational needs.

## Official References

1. InfluxData, **InfluxDB 1.x Glossary**, series keys and series cardinality: https://docs.influxdata.com/influxdb/v1/concepts/glossary/
2. InfluxData, **InfluxDB 2.x Schema Design**, design to query, tags, and fields: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/
3. InfluxData, **InfluxDB 2.x Resolve high series cardinality**: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/
4. InfluxData, **InfluxDB 2.x Glossary**, measurements, series, and field keys: https://docs.influxdata.com/influxdb/v2/reference/glossary/
5. InfluxData, **InfluxDB 3 Core Schema Design**, tag sorting, homogeneity, wide/sparse schemas: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/
6. InfluxData, **InfluxDB 3 Core Line Protocol**, types, timestamps, and duplicate points: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
7. InfluxData, **InfluxDB 3 Core Optimize Writes**, batching and tag order: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/
8. InfluxData, **InfluxDB 3 Core SQL date_bin**: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
9. InfluxData, **Telegraf Input CPU**, fields/tags and `percpu`: https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/
10. InfluxData, **Telegraf Configuration**, `name_override`, tags, and filters: https://docs.influxdata.com/telegraf/v1/configuration/
11. InfluxData, **InfluxDB 3 Core Telegraf** and v3 output: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/
12. InfluxData, **Telegraf Prometheus Input**, `metric_version`: https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/
13. InfluxData, **Telegraf JSON v2 Parser**, timestamps and tags/fields: https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/
