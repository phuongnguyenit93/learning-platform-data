# Measurement and table: data grouping boundaries

> **Chapter:** Data Model  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Focus:** Determining when multiple measurements should belong to the same *measurement* (InfluxDB 1.x/2.x) or *table* (InfluxDB 3), and when they should be separated into different data groups.

## 1. Core problem: where to draw data grouping boundaries?

Suppose a factory sends temperature, humidity, power, and machine state data every 10 seconds. We have at least three ways to store it:

1. A single shared measurement/table `telemetry` containing all information.
2. One measurement/table **per device**, such as `sensor_01`, `sensor_02`, etc.
3. A small set of stable measurements/tables organized by **signal family** such as `environment`, `power_meter`, and `machine_state`; specific devices are identified by tags.

The third approach is usually a good starting point because it maintains a consistent structure, makes filtering by device easy, simplifies applying aggregations, and avoids creating data group names for every dynamic value. However, if temperature and humidity are emitted at the same timestamp, they can be two fields in the **same point**; if signals arrive on different cadences, combining them into an overly wide table creates many rows with missing values. The final decision must follow **data semantics, shared fields and tags, sampling timestamps, query patterns, retention, and the capabilities of each InfluxDB version**.

**Learning objectives after this lesson:**

- Explain what logical boundary a measurement/table represents in the time-series model, and how it differs from database/bucket, series, tag, field, and timestamp.
- Recognize the mapping between InfluxDB 1.x/2.x and InfluxDB 3; avoid confusing a storage "table" with a Flux "result table".
- Design data groups for metrics, IoT, and events; explain the impact of groups that are too wide, too fragmented, or dependent on dynamic values.
- Read line protocol and execute illustrative queries in the appropriate language of each version.
- Validate schemas before deploying Telegraf, retention policies, dashboards, and alerts.

## 2. What layer do measurement and table sit at?

Data in InfluxDB is organized by time, but not all "groups" sit at the same level. The table below distinguishes the three product generations.

| Concept | InfluxDB 1.x (TSM) | InfluxDB 2.x OSS (TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|---|
| High-level data container | `database` | `organization` → `bucket` | `database` |
| Retention policy | `retention policy` (RP) inside a database | Retention configured on the bucket | Retention on the database; policies and governance capabilities vary by product/edition |
| Group of measurements of the same nature | **Measurement** | **Measurement** | **Table** |
| Point context | Tag set | Tag set | Tag columns |
| Measured values | Field set | Field set; when read with Flux, typically represented as `_field`/`_value` | Field columns |
| Timestamp | `time` | `_time` in Flux results; line protocol still has a timestamp | `time` column in SQL |
| Typical query language | **InfluxQL** | **Flux**; InfluxQL compatibility if configured | **SQL or InfluxQL**; Flux is **not** supported |

In InfluxDB 1.x, the logical hierarchy is **database → retention policy → measurement → series → point**. In InfluxDB 2.x, it is typically **organization → bucket → measurement → series → point**. InfluxDB 3 uses **database → table → rows/columns**. This mapping represents **equivalence of purpose**, not a simple rename command or a guarantee of migration-free data transfer.

**Example of the same idea:**

- InfluxDB 1.x: measurement `environment` in database `factory`, RP `autogen` or a named RP.
- InfluxDB 2.x: measurement `environment` in bucket `factory_raw`.
- InfluxDB 3 Core: table `environment` in database `factory`.

The name `environment` identifies the **measurement family**, whereas `factory_raw`/`factory` establishes a broader administrative boundary. Creating a new table/measurement does not automatically create access permissions, a retention policy, or an independent alerting system.

### 2.1. Why does InfluxDB 3 call it a table?

In InfluxDB 3, each table has columns: `time`, **tags**, and **fields**. Data is stored and queried by a columnar engine; SQL can run `SELECT ... FROM environment`. According to InfluxData documentation, **a measurement in 1.x/2.x corresponds to a table in 3.x**. The new terminology makes working with SQL more natural.

However, an InfluxDB 3 table is **not automatically an OLTP table in PostgreSQL/MySQL**: do not assume it supports all foreign key constraints, multi-table transactions, record updates, and transactional workflows. InfluxDB 3 is still designed primarily for time-stamped series of values.

### 2.2. A "table" in Flux is not a storage table

In InfluxDB 2.x, Flux returns a **stream of tables**. Each result table has a **group key**, typically consisting of tag columns along with `_measurement` and `_field`. Operations such as `group()`, `pivot()`, or `aggregateWindow()` can change the number and structure of result tables **without creating, deleting, or altering measurements in the bucket**.

Therefore:

- `_measurement == "environment"` means filtering the **source measurement** in the bucket.
- Two Flux tables in a query result **do not** indicate that two measurements were stored.
- "Table" in "InfluxDB 3 table" refers to a **storage object**, whereas "Flux table" in 2.x refers to an **intermediate structure of a query result**.

## 3. A line protocol entry reveals grouping boundaries

The same environmental signal family represented in line protocol:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=dn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3 1735689600000000000
```

All timestamps correspond to **2025-01-01 00:00:00 UTC**, using nanosecond precision. Each line is a point, containing:

| Component | Example | Meaning and boundary |
|---|---|---|
| Measurement/table | `environment` | All three points belong to the **same measurement family** |
| Tag `site` | `hn_plant`, `dn_plant` | Filtering/grouping dimension by plant; **no** need to split tables |
| Tag `device_id` | `s07`, `s08`, `s09` | Measurement source identifier; creates distinct series by tag set |
| Field `temperature_c` | `28.5` | Measured value in °C, float type |
| Field `humidity_pct` | `61.0` | Humidity measurement in %, same timestamp and source |
| Timestamp | `1735689600000000000` | **Observation** timestamp, not a group name |

**General syntax:** 

```text
<measurement_or_table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

In 1.x/2.x, the first part is the **measurement**; in 3.x it is the **table**. Tags are strings; fields can be floats, integers, booleans, or strings; string fields require double quotes, and integers in line protocol use the `i` suffix. Spaces separate sections, and commas separate tags/fields. To write timestamps that are not in nanoseconds, you must pass the matching `precision` to the endpoint; some InfluxDB 3 v3 APIs can auto-detect precision, whereas v1/v2 default to nanoseconds. Throughout this lesson, nanoseconds are used explicitly.

### 3.1. Same measurement, different series

In InfluxDB 1.x/2.x, a **series** is defined by the measurement and the tag key/value set. For example:

- `environment,site=hn_plant,device_id=s07` is one series.
- `environment,site=hn_plant,device_id=s08` is another series.
- Adding a point at 00:01 for `s07` still belongs to `s07`'s series.

**Field values are not part of the tag set and should not be embedded into the measurement name.** Within one measurement, multiple series may carry the same fields or have some differing fields. Querying by site requires filtering tags; querying temperature values requires reading fields.

In InfluxDB 3, **the point/row identifying key** relates to the timestamp together with the tag set; tag order in the initial schema affects data sorting. High cardinality does not incur the same TSM index overhead as 1.x/2.x, but the number of tags and schema width still consume resources.

### 3.2. Are two points with the same timestamp two different rows?

Consider two lines sent to table `environment`:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000
environment,site=hn_plant,device_id=s07 humidity_pct=61.0 1735689600000000000
```

They have the **same measurement/table, same tag set, and same timestamp**, so they share the same point identity in the time-series model. If possible, send both fields in **a single line** to preserve consistency and reduce write calls:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
```

**Specific warning for InfluxDB 3 Core:** if you rewrite the **same field** for a point with two different values, overwriting is **not guaranteed to be deterministic**; queries may see either value. Do not build a "update current record" model relying on a *last write wins* assumption. For mutable data, design immutable events with appropriate timestamps/versions and read logic that selects the valid record via business rules.

## 4. Choosing one or multiple measurements/tables: practical rules

A measurement/table should group points that **users typically query as the same type of signal**. Start by asking "What fields does a typical row have, at what cadence is it emitted, and what tags does it carry?" and then verify with real queries.

### 4.1. When to group together

Signals usually fit in the same measurement/table when they:

1. Share the **same observed entity**: same device, host, or endpoint.
2. Share the **same timestamp/collection cadence**, or are typically written synchronously.
3. Use a **compatible tag set**: such as `site`, `device_id`.
4. Have **related semantics** and commonly appear together in the same dashboard/query.
5. Have **stable field types**, without mixing values that share a name but have different units/types.

Example of temperature and humidity measured together:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s07 temperature_c=28.7,humidity_pct=60.8 1735689660000000000
```

These fields share tags and time; storing them together makes correlation queries straightforward. One `environment` table can still hold thousands of `device_id` values: **the number of devices should not increase the number of measurement/table names**.

### 4.2. When to split

Consider splitting groups when there are **genuine semantic or structural differences**:

- Environmental sensors and power meters have different fields, units, tags, sampling rates, and aggregation logic.
- Machine state (`state="running"`, `state="stopped"`) is an **event/state change**, which does not share the same aggregation semantics as temperature.
- One source writes dozens of fields every minute while another writes a few fields every hour: forcing them into one 3.x table can create a schema with many `NULL`s.
- Many attributes exist in only one subsystem, bloating column count or causing data type conflicts.
- Groups require different retention or tenant isolation policies: they must be separated at the **appropriate bucket/database level**, rather than expecting differently named measurements to automatically get separate retention and access control.

Example split into three families:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
power_meter,site=hn_plant,meter_id=m09 power_kw=3.7,energy_kwh=201.5 1735689600000000000
machine_state,site=hn_plant,machine_id=c02 state="running",reason="scheduled" 1735689600000000000
```

`power_kw` is instantaneous power, while `energy_kwh` is a cumulative energy counter: **do not average** both fields just because they share a table. Aggregation depends on field semantics (AVG for power, DELTA or counter difference accounting for resets for energy). `state` is a string field; counting machine runtime requires defining validity intervals, especially when events are only emitted on state changes.

### 4.3. Decision table for commonly confused cases

| Scenario | Initial recommendation | Reason |
|---|---|---|
| 5,000 sensors sharing schema `temperature_c`, `humidity_pct` | **1** group `environment` + tag `device_id` | Avoid generating a group name per ID |
| Multiple datacenters collecting host CPU | Group `cpu`, tags `host`, `dc` | Usually queried by host/dc/time |
| Temperature and door-open events | `environment` and `door_event` | Different units, cadences, and time semantics |
| One sensor measures °C; another measures °F | Normalize to `temperature_c`; or name fields with explicit units | Never mix units in the same field |
| 10 telemetry types sharing only `tenant_id` with completely different fields/tags | Multiple groups by signal family | Avoid overly wide, sparse tables |
| Need 7-day retention for raw, 1-year for summary | Appropriate bucket/RP/database + aggregation pipeline | Separate measurement/table names alone do not enforce retention |
| A field changes type float → string | Fix pipeline/schema and split version if needed | Avoid field type conflicts and data misinterpretation |

**Anti-pattern rule:** `temperature_hn_s07` or `cpu_host_284` are group names containing **tag values**. This naming forces queries to rely on name patterns instead of `WHERE device_id = ...`, causes group count to grow with device count, and makes schema maintenance difficult.

## 5. Comparing two designs for the same IoT system

Suppose an organization has 100 plants × 100 devices/plant = **10,000 devices**. Each device sends temperature and humidity every minute.

### Design A — One measurement/table per device

```text
environment_s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment_s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
```

To compute the plant-wide average, the system must maintain a list of group names or dynamic name-matching patterns. Every new device creates a new group. Renaming IDs or moving plants is hard to handle; metadata is baked into storage object names.

### Design B — One stable group, using tags for identification

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
```

Queries filter by `site` and group by `device_id`. You can add plants or devices without changing the measurement/table name. Many `device_id` values still increase series count and data volume: on 1.x/2.x (TSM/TSI) you must carefully control cardinality; on 3.x the cardinality cost model differs, but you still need to benchmark performance by tag count, size, and column sorting.

### Estimating point volume and why it does not dictate table count

- 10,000 devices × 60 minutes × 24 hours = **14.4 million points/day** if each device sends **one point/minute with two fields**.
- If temperature and humidity are sent as **two points with different timestamps**, it becomes **28.8 million points/day**, and schemas/queries also change.
- Total points/second **does not by itself determine** how many tables are needed. You must also measure fields/point, bytes/point, tags/series, query latency, column count, retention, and burst write patterns.

## 6. InfluxDB 1.x: measurements bound to databases and retention policies

InfluxDB 1.x uses **InfluxQL**. This example assumes database `factory` is selected and measurement `environment` contains the points from section 3.

Inspect existing data groups and schema components:

```sql
-- InfluxQL on InfluxDB 1.x
SHOW MEASUREMENTS;
SHOW TAG KEYS FROM "environment";
SHOW FIELD KEYS FROM "environment";
```

Compute average temperature over 5-minute windows, separated by device for one plant:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY time(5m), "device_id" fill(none)
```

Here, `FROM "environment"` selects the **measurement**; `"site"` and `"device_id"` filter/group **tags**; `"temperature_c"` is a **field**; `time` selects the window. `GROUP BY time(5m)` aggregates data over time without **creating a new measurement**.

In 1.x, retention policies belong to the **database**. One measurement can exist across different RPs with corresponding data; when reading, you must specify the default RP or reference it explicitly. **Do not** create `environment_7days` and assume the measurement name will automatically delete points after 7 days. Retention and continuous queries/downsampling must be explicitly configured.

### 6.1. How does 1.x/2.x cardinality relate to boundaries?

The number of **series** depends on the combination of measurement + tag set; a large volume of unique `request_id` or `event_id` values in a **tag** creates many series. On the TSM/TSI engine, this is a major source of index and memory overhead. Typically, keep `host`, `site`, and `device_id` as tags when filtering/grouping is needed; per-event unique IDs should be considered as fields or stored in a log/event system depending on the goal.

Even so, do not "fix cardinality" by creating one measurement per request: you merely shift the cardinality explosion onto measurement counts and make querying harder. Design the data model properly instead.

## 7. InfluxDB 2.x: buckets hold measurements, Flux returns result tables

InfluxDB 2.x OSS TSM uses **buckets** to hold measurements. Assume bucket `factory_raw` has the line protocol data from section 3. **Flux** query:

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
  |> yield(name: "mean_temperature_c")
```

Trace from **stored data** to **query result**:

1. `from(bucket:)` selects the bucket containing multiple measurements.
2. `_measurement` filters measurement `environment`; `_field` filters the temperature field.
3. Flux represents values in `_value`, timestamps in `_time`, and preserves tags such as `site` and `device_id`.
4. The tags kept in the group key determine which series each aggregation is computed over. `aggregateWindow()` transforms the **result table**; it does not alter the stored `environment` measurement.

**Common pitfall:** using `pivot()` to place `temperature_c` and `humidity_pct` columns on the same row in Flux only changes the **result shape**. It does not convert stored data into an InfluxDB 3-style table, nor does it alter how data is written in the bucket.

In 2.x, a **bucket** is typically the boundary for retention and access-control organization. If raw data only needs 14 days while aggregates need one year, design two buckets with an appropriate write/aggregation pipeline. Keeping the same measurement name across multiple buckets does not automatically mean they share the same data or retention policy.

## 8. InfluxDB 3: tables are true columnar schema units

InfluxDB 3 Core/Enterprise uses tables containing `time`, tag columns, and field columns. A line protocol point written to `environment` becomes a row with the logical shape:

| time (UTC) | site (tag) | device_id (tag) | temperature_c (field) | humidity_pct (field) |
|---|---|---|---:|---:|
| 2025-01-01 00:00:00 | hn_plant | s07 | 28.5 | 61.0 |
| 2025-01-01 00:00:00 | hn_plant | s08 | 29.1 | 59.2 |
| 2025-01-01 00:00:00 | dn_plant | s09 | 27.8 | 65.3 |

This table **illustrates logical data layout**, not a table created with PostgreSQL `CREATE TABLE` SQL. In InfluxDB 3, a table can be created upon the first line protocol write or via table management API/CLI depending on the edition.

### 8.1. Querying the table directly with SQL

On InfluxDB 3 Core, use SQL:

```sql
-- SQL for InfluxDB 3 Core; does not run on InfluxDB 1.x.
SHOW TABLES;
SHOW COLUMNS FROM environment;

SELECT
  time,
  site,
  device_id,
  temperature_c,
  humidity_pct
FROM environment
WHERE site = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
ORDER BY time DESC, device_id;
```

Compute 5-minute averages on the same table:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  device_id,
  AVG(temperature_c) AS mean_temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY window_start, device_id
ORDER BY window_start, device_id;
```

`environment` in `FROM` is the **table** name. `site`, `device_id`, `temperature_c`, and `humidity_pct` are columns rather than Flux's `_field`/`_value` representation. InfluxDB 3 also supports InfluxQL within product scope, but **does not support Flux**. Do not take the Flux query from section 7 and run it directly on 3 Core.

### 8.2. Grouping boundaries affect schema much more in 3.x

InfluxDB 3 provides columnar storage/querying, introducing traits that must be actively designed for:

- **Schema on write:** column names and types are established by writes. Changing `temperature_c` from float to string can trigger a **schema/type conflict error**. Normalize at the collector.
- **Tag order matters:** the first write establishes the primary key/tag column order for sorting; tags added later are appended afterward. Put frequently filtered tags first and maintain a consistent tag template when initializing a table.
- **Tags and fields are distinct column kinds:** reusing the same name for a tag key and a field key in the same table causes a conflict; for instance, do not use `status` as a tag on host A and as a field on host B.
- **Wide schemas:** too many columns increase ingest, sort, and query costs. InfluxDB 3 Core documentation specifies a limit of **500 columns/table (including time)** as of the documented version; verify against your deployed version/edition.
- **Sparse schemas:** if rows share few common fields/tags, many columns contain `NULL`; consider splitting tables by similar data families.
- **Cardinality:** engine 3 handles tag value counts differently from 1.x/2.x TSM/TSI, so **do not** mechanically apply the rule "high-cardinality tags must always be fields." You still need to verify column counts, sort keys, workloads, and actual costs.

**Example of a hard-to-operate sparse schema:**

```text
telemetry,device_id=s07,source=environment temperature_c=28.5,humidity_pct=61.0 1735689600000000000
telemetry,meter_id=m09,source=power voltage_v=220.0,current_a=1.4 1735689600000000000
telemetry,service=checkout,source=http duration_ms=82.0,status_code=200i 1735689600000000000
```

If everything goes into table `telemetry`, tags `device_id`/`meter_id`/`service` and many fields do not co-occur, producing a structure that is hard to query and full of `NULL`s. Improvement: split into `environment`, `power_meter`, and `http_requests`, with consistent tags/fields inside each group. Those groups can reside in the same database if retention and access permissions align.

### 8.3. Do not confuse a table with permission to mutate arbitrary points

InfluxDB 3 Core does not provide reliable OLTP transaction-style UPSERT semantics for rewriting a point. When an already-written measurement needs correction, design versioned ingestion, correction flags, or compensating pipelines with read-time selection rules. This is especially critical for device data with skewed clocks or backfills.

## 9. Telegraf: where measurement names are decided before writing

Telegraf typically turns input plugin data into metrics with a **measurement name**, tags, and fields, then sends them through an output plugin. Example on **InfluxDB 2.x** with CPU input from Telegraf:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "demo"
  bucket = "factory_raw"
```

Assume organization `demo` and bucket `factory_raw` are already created; the token comes from an environment variable with write permission. Telegraf `inputs.cpu` normally produces measurement `cpu` with fields like `usage_idle`, along with tags identifying host and CPU. This configuration **does not** automatically create the `environment` measurement from the IoT example.

MQTT/sensor data can be parsed as line protocol or mapped via an appropriate plugin. **Choosing the right measurement/table happens at the mapping/collector layer:** output metric names, tags, and fields must reflect an agreed-upon schema contract. If a plugin generates measurement names based on individual `device_id` values, adjust the transform mapping in the collector before writing rather than trying to work around it in dashboards.

In InfluxDB 1.x, Telegraf typically uses `outputs.influxdb`; in 2.x it uses `outputs.influxdb_v2`; in InfluxDB 3, newer Telegraf versions provide `outputs.influxdb_v3` (or use compatibility APIs per exact version docs). A measurement name generated by a collector is interpreted as the **table name** when written to 3.x, but URL, token, database/bucket, and endpoint settings differ across generations; do not treat a version upgrade as merely changing a port.

### 9.1. Minimal ingest contract for a table

Example contract for `environment`:

| Attribute | Specification |
|---|---|
| Group name | `environment`, never embedding device IDs |
| Required tags | `site`, `device_id` (stable strings) |
| Fields | `temperature_c`: float; `humidity_pct`: float |
| Units | °C and %RH, normalized before sending |
| Timestamp | Sensor observation time, UTC, explicit precision |
| Cadence | 1 point/minute/device; late backfills possible |
| Invalid data | Drop or quarantine missing/mistyped values; never push `"N/A"` strings into float fields |
| Retention | Configured at the RP/bucket/database level of the corresponding version |
| Verification query | Last 15 minutes, 5-minute average by site and device |

In production deployments, maintain a versioned schema contract in the ingest pipeline to prevent one group of devices from renaming fields while another keeps old names. This exercise illustrates organizational rules; exact attribute mapping is driven by system architecture.

## 10. Measurement/table and retention, alerting, performance

### 10.1. Retention is not an implicit property of a group name

If `environment` needs 14 days for raw data and 2 years for hourly statistics:

- **InfluxDB 1.x:** configure an RP for raw and an RP for aggregates; continuous queries or downsampling jobs write results into the target RP.
- **InfluxDB 2.x:** organize raw/summary data into buckets with matching retention; use tasks/pipelines when aggregation is needed.
- **InfluxDB 3.x:** configure retention and aggregate maintenance according to database/product capabilities (Core, Enterprise, and Cloud differ). Specifically check Core's historical query limits before promising multi-year dashboards.

Creating two names `environment_raw` and `environment_hourly` **is not enough** to guarantee different retention periods if both live under the same retention scope. Furthermore, renaming a measurement/table does not automatically migrate old data.

### 10.2. Alerts require the right boundary and the right field

Suppose an alert is required when machine temperature exceeds 85°C for 5 minutes:

- Read data from `environment` (measurement/table).
- Filter `site`/`device_id` (tags), read `temperature_c` (field) and time.
- Define "for 5 minutes": all consecutive samples? 5-minute average? Or whether the latest value exceeds the threshold?
- Detect **missing new data** so sensor silence is not mistaken for normal status.
- Dispatch alerts through the rule/notification system appropriate to your version and on-call workflow.

A single `telemetry` group mixing machine state and temperature makes rule logic error-prone, especially when fields from two event types do not co-exist.

### 10.3. Performance is measured by queries, not table count alone

Metrics to benchmark when deciding whether to merge or split:

- Points written/second, fields per point, device count, bursts, duplicates, late-arriving data.
- Measurement/table count, tag key count, tag value count, series cardinality (1.x/2.x), column count and sparsity (3.x).
- p95 query latency for `WHERE time ... AND site ...`, GROUP BY device/time, and multi-user dashboards.
- Disk/index/column/Parquet footprint, backup/restore cost, long-term storage, and compaction.
- Schema stability when Telegraf or device firmware is upgraded.

Never assume "more tables is slow" or "one giant table is fast." Query workload, storage engine, and field/tag structure determine performance.

## 11. Anti-patterns and remedies

| Anti-pattern | Symptom | Remedy |
|---|---|---|
| One measurement per device | `sensor_001`, `sensor_002`, ... | One group per measurement type + tag `device_id` |
| Dumping all event types into `telemetry` | Many columns missing values, incompatible fields | Split by signal family with consistent field/tag sets |
| Embedding dynamic values in group names | `temperature_site_hn`, `temperature_site_dn` | Group name `temperature`, tag `site` |
| Changing field units without changing schema | `temperature` sometimes °C, sometimes °F | Normalize units, name field explicitly like `temperature_c` |
| Reusing the same name for tag and field in a 3.x table | `status` used sometimes as tag, sometimes as field | Separate `state_label` and `status_code`, standardize types |
| Changing field data type across writes | `temperature_c=28.5` then `temperature_c="N/A"` | Validate input, separate data quality from measurement fields |
| Using event IDs as tags in TSM | Series cardinality grows with request count | Consider fields or event/log store; verify filtering needs |
| Merging points with different timestamps just for sharing a device | Table 3 has many `NULL`s when fields emit on different cadences | Consider grouping by cadence, or align in pipeline when meaningful |
| Equating a Flux table with an InfluxDB 3 table | Assuming `pivot()` changed storage layout | Distinguish query representation from storage objects |
| Assuming table names dictate retention/alerts | Appending `_30days` or `_critical` and stopping there | Configure retention, queries, and alert rules in the authoritative system |

## 12. Workflow for designing data groups in real projects

```mermaid
flowchart TD
    A["List signals and query questions"] --> B{"Do signals share entity, tags, cadence, and semantics?"}
    B -- "Yes" --> C["Draft one measurement / table"]
    B -- "No" --> D["Split by signal family"]
    C --> E["Verify fields, types, units, timestamps"]
    D --> E
    E --> F{"Wide/sparse schema or type conflicts?"}
    F -- "Yes" --> D
    F -- "No" --> G["Define stable tags and retention boundaries"]
    G --> H["Choose InfluxDB 1.x/2.x/3.x and sample queries"]
    H --> I["Test collector ingest and benchmark queries"]
    I --> J{"Meets latency, cost, and correctness?"}
    J -- "Not yet" --> E
    J -- "Yes" --> K["Finalize schema contract, dashboards, and alerts"]
```

This workflow makes data grouping decisions verifiable rather than relying on naming habits:

**Step 1 — Collect real questions.** For example "p95 CPU per host", "temperature and humidity per site every 5 minutes", "which machines have not sent data in 2 minutes." Write target queries before deciding group names.

**Step 2 — Identify entity and cadence.** What does one row/point represent? If two metrics do not share the same timestamp, do they genuinely need to be combined into one row?

**Step 3 — Lock down tags and fields.** Which labels need filtering/grouping, which values need AVG/SUM/DELTA, which keys have high cardinality, and which attributes belong to other business datasets?

**Step 4 — Choose retention and access scopes.** Measurements/tables are data groups; databases/buckets/RPs are the critical retention boundaries. Tenant isolation and access control must be designed at the appropriate product layer.

**Step 5 — Benchmark on the target version.** The same line protocol can be written to 1.x, 2.x, and 3.x, but index costs, query capabilities, and schema limits differ. Record version, configuration, and test datasets.

**Step 6 — Enforce the contract in deployment.** Telegraf, SDKs, ETL, dashboards, and alerts all depend on one naming/tag/field/time model. When schema changes are needed, prepare mappings, a dual-write or migration phase, and data verification.

## 13. Practical design exercise

### Scenario

You have the following sources:

- 500 air conditioners reporting `temperature_c` and `humidity_pct` every 30 seconds; tags `building`, `device_id`.
- 100 power meters reporting `power_kw` every 5 seconds and `energy_kwh` every minute; tags `building`, `meter_id`.
- 20 microservices reporting HTTP latency every 10 seconds; tags `service`, `route_template`, `status_class`.
- A management system recording AC maintenance events upon technician confirmation, including ticket ID and description text.

**Task:** design measurement/table names, tags/fields, where business metadata lives, alert queries, and retention. Without running a server yet, write three line protocol entries and explain why you chose that structure.

### Reference solution

| Signal family | Suggested group | Typical tags | Typical fields | Notes |
|---|---|---|---|---|
| Environment | `environment` | `building`, `device_id` | `temperature_c`, `humidity_pct` | Same point when sharing cadence and timestamp |
| Power | `power_meter`; consider splitting `energy_counter` when emitted at different cadences | `building`, `meter_id` | `power_kw`, `energy_kwh` | Different cadences; define aggregation and reset handling |
| HTTP metrics | `http_request_metrics` or suitable metrics group | `service`, `route_template`, `status_class` | `request_count`, `duration_ms` or appropriate histogram | Use route **template**; do not put request_id into TSM tags |
| Maintenance events | Event store/RDBMS; place telemetry summaries in a separate group if needed | `building`, `device_id` | `maintenance_count`, `last_maintenance_time` depending on design | Ticket IDs, descriptions, and transactions typically belong in business systems |

**Solution note:** interval-level `duration_ms` may be an already-aggregated value and does not fully represent request distribution. If true cluster-wide p95 is required, keep histograms/distributions or sufficiently granular data; **never** average per-service p95 values. This exercise asks you to choose **storage boundaries**, not just pretty names.

Sample line protocol:

```text
environment,building=b01,device_id=ac15 temperature_c=26.8,humidity_pct=62.5 1735689600000000000
power_meter,building=b01,meter_id=e12 power_kw=4.2 1735689600000000000
http_request_metrics,service=checkout,route_template=/orders/:id,status_class=2xx request_count=136i 1735689600000000000
```

To meet 14-day raw and 1-year aggregate retention, organize **RPs/buckets/databases** per version and design separate aggregation jobs. If InfluxDB 3 Core is the target, check schema rules, tag ordering, retention, and long-term query limits before syncing real data.

### Self-check questions

1. **Does a new device require a new measurement?** Usually no. If it shares the same signal family/schema, add a new `device_id` tag value.
2. **Can two fields be stored in the same point?** Yes, when they share the same measurement/table, tag set, and timestamp; this is usually an efficient write pattern for simultaneous readings.
3. **Does naming a group `environment_30days` expire data after 30 days?** No. Retention must be configured at the proper scope for your InfluxDB version.
4. **Does Flux returning three "tables" mean the bucket holds three measurements?** No. Flux tables are partitioned by group keys and query operations.
5. **Since InfluxDB 3 has SQL, are its tables fully equivalent to OLTP tables?** No. The model remains time-series first and does not replace full relational transactional semantics.
6. **Should `temperature_c` be a tag for easier filtering?** Not by default: it is a measured numeric value requiring arithmetic operations, so it should be a field.
7. **Why distinguish InfluxDB 1.x/2.x/3.x?** Because database/bucket/RP management, query languages, schema organization, and engine limits differ.

## 14. Official reference documentation

The following links lead to documentation for **specific product lines**. Before deploying, verify against your exact version/edition and actual configuration:

- [InfluxDB 1.x — Line protocol and measurements](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB 1.x — InfluxQL queries](https://docs.influxdata.com/influxdb/v1/query_language/).
- [InfluxDB 2.x — Data schema and Flux result tables](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-schema/).
- [InfluxDB 2.x — Schema design best practices](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Schema design: table, tags, fields, sparse/wide schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Line protocol, tables, and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Column/database limits](https://docs.influxdata.com/influxdb3/core/admin/databases/).
- [InfluxDB 3 Core — `SHOW TABLES`, `SHOW COLUMNS`](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).

**Key takeaway:** measurements in InfluxDB 1.x/2.x and tables in InfluxDB 3 both express a **time-series data family**. Sensible boundaries come from **shared entities, shared semantics, and consistent tag/field/time sets**. Databases/buckets/retention policies are storage and governance boundaries at a different tier; series are signal streams distinguished by tags; fields are measurements for computation. A sound schema enables accurate Telegraf writes, clear queries, and reliable alerts on the right InfluxDB generation.
