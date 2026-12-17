# Wide Schemas, Sparse Schemas, and Splitting Tables by Access Patterns

> **Chapter:** Schema Design  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Focus:** Designing InfluxDB tables aligned with time-series measurements, query patterns, and operational lifecycles. Primary examples use **InfluxDB 3 Core** and **SQL**; differences with InfluxDB 1.x/2.x are noted where relevant.

## 1. Objectives and Starting Problem

Imagine a factory with pumps, power meters, and door sensors. Every 10 seconds pumps send temperature and pressure; every minute meters send cumulative energy; door sensors only emit events when state changes. One designer proposes dumping everything into a single `plant_data` table, adding a new column per measurement. Initially there are only three columns, yet a year later the table has hundreds of columns and most rows lack values for most columns.

This design can **accept writes**, yet makes storage, lookup, aggregation, and monitoring harder. This lesson answers the core question: **when should multiple fields live in one table, when does data become too wide/sparse, and when should tables be split based on real access patterns?**

After this lesson, learners can:

1. Distinguish a **wide schema** from a **sparse schema** and explain why they are not strictly synonymous.
2. Recognize sparse schemas caused by mixing disparate device types, differing sampling rates, or conditionally present fields.
3. Choose tables by **unit of observation, tags/fields, write cadence, and query pattern**, rather than creating one table for everything or one table per device.
4. Evaluate the cost of splitting tables: table count, file write operations, multi-table queries, retention, and dashboard authoring.
5. Practice writing line protocol and SQL on **InfluxDB 3 Core**, inspect table structures, check missing values, and spot signs requiring redesign.

## 2. Reviewing the Model Needed for Sound Design

In InfluxDB 3, data resides in **database → table → timestamped rows**. For those coming from earlier versions:

| InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core |
| --- | --- | --- |
| `database` with retention policy | `bucket` inside an organization | `database` with database retention policy |
| `measurement` | `measurement` | `table` |
| InfluxQL | Primarily Flux; InfluxQL via compatibility when configured | SQL or InfluxQL; **Flux not supported** |

Example line protocol point:

```text
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600000000000
```

- **Table:** `pump_telemetry` groups related measurements.
- **Tags:** `site` and `device_id` are string labels commonly used for filtering/grouping and part of the **primary key**.
- **Fields:** `temperature_c`, `pressure_bar`, and `online` are typed measurements/states.
- **Timestamp:** the trailing integer is Unix **nanoseconds**, here corresponding to 2025-01-01 00:00:00 UTC.

Within a table, point identity is **tag set + timestamp**. Two different fields with **two different timestamps** produce two rows; fields are **not** part of the key. If the system expects two observations in the same sample, place them in **one point sharing the true timestamp** at the collector. Never round independent events to the same timestamp merely to reduce row count, nor treat key collisions as a guaranteed transactional `UPDATE`.

InfluxDB 3 Core uses **schema-on-write**: on valid writes, tables/columns can be created and extended; columns with established types must continue receiving matching types. Hence, **succeeding on the first write** does not prove a schema holds up when data scales a thousandfold.

## 3. What Is a *Wide Schema*?

A **wide schema** is a table with **many tag and/or field columns**. Column count does not depend directly on row count or distinct values of a tag:

- A table with 12 columns and 100 million rows is **not a wide schema just because it has many rows**.
- A table with 400 columns and 1,000 rows is already a wide schema.
- A `device_id` tag with 20,000 values is **high cardinality**, not 20,000 columns. InfluxDB 3 handles tag cardinality very differently from 1.x/2.x; you still weigh filter, key, and tag-count costs, but do not equate cardinality with column width.

### 3.1. When Wide Schemas Hurt

Suppose a gateway dynamically emits a field per Prometheus metric:

```text
service_metrics,region=apac,host=h07 metric_a=10.2,metric_b=3.1,...,metric_z=4.9 ...
```

In practice, points from different exporters rarely contain all fields simultaneously. Per InfluxData documentation, tables with too many columns can increase:

1. **Ingest and persistence cost:** the server must manage schema and organize many columns during writes, flushes, and compression.
2. **Sorting cost:** too many **tags** lengthen the primary key, impacting sorting overhead.
3. **Query cost:** `SELECT *` reads unneeded columns and returns huge payloads; execution over overly wide tables consumes more resources.
4. **Governance complexity:** hard to tell which field belongs to which measurement category, stabilize types, and track schema drift.

**Version limit:** InfluxDB 3 **Core** allows up to **500 columns/table**, including the `time` column—meaning tags + fields total at most **499 columns**. This is a **technical cap**, not a "target to design 499 fields." Other editions have their own limits. Writes exceeding the limit are rejected by the server.

### 3.2. Wide Schemas Are Not Always Wrong

Suppose one device emits 15 signals simultaneously at the **same timestamp**, dashboards typically read 12 of them together for diagnostics, and all belong to the same sample. Keeping them in **one 15-field table** can be simpler and more efficient than splitting into 15 tables: few `NULL`s, no multi-dataset joins, and uniform tag management. Even more columns can remain reasonable if **every row is fairly dense** and queries read them together.

Thus, **width** must be evaluated alongside **row density, tag count, field types, query patterns, and measured resources**. There is no universal rule like "10 columns is good, 20 columns is bad" for every workload.

## 4. What Is a *Sparse Schema*?

A **sparse schema** is a table where **most rows lack values in many columns**, typically appearing as `NULL` in query results. InfluxDB does not turn missing data into 0. An absent field means **there was no measurement/value at that point**, distinct from "measured as 0."

### 4.1. Common Example: Mixing Unrelated Device Types

The three points below are valid yet semantically very different:

```text
plant_data,site=hn01,device_id=p07 temperature_c=38.4 1735689600
plant_data,site=hn01,device_id=p07 energy_kwh_total=1200.2 1735689605
plant_data,site=hn01,device_id=door03 door_open=true 1735689610
```

Assume `precision=s` on write. The logical table has three field columns:

| time (UTC) | device_id | temperature_c | energy_kwh_total | door_open |
| --- | --- | ---: | ---: | --- |
| 00:00:00 | p07 | 38.4 | NULL | NULL |
| 00:00:05 | p07 | NULL | 1200.2 | NULL |
| 00:00:10 | door03 | NULL | NULL | true |

Considering **just these three fields**, there are 3 non-null values out of `3 rows × 3 fields = 9` cells; populated density is `3/9 = 33.3%`, leaving **66.7% missing cells**. This is merely an illustrative count of **populated density**, not disk byte ratio: Arrow/Parquet has its own compression, null encoding, and overhead.

A 300-field table where **each record carries only 2–3 fields** is both **wide** and **sparse**. Conversely, a 300-field table where every record populates all 300 fields is **wide but dense**; an 8-field table where each row populates only 1 field is **sparse without being overly wide**.

### 4.2. Sparsity from Writing Fields at Different Timestamps

Suppose a pump measures two signals, yet the collector emits them asynchronously:

```text
pump_readings,site=hn01,device_id=p07 temperature_c=38.4 1735689600
pump_readings,site=hn01,device_id=p07 pressure_bar=2.1 1735689601
```

Two distinct timestamps produce two rows where the remaining field is `NULL`. If both signals were actually sampled **together**, merge them:

```text
pump_readings,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1 1735689600
```

However, if temperature and pressure were truly sampled 1 second apart, **do not alter historical timestamps** just to make the table look clean. Choose two tables by cadence, or retain two rows and accept sparsity if dashboards need both together at acceptable cost. A query that **resamples by time window** must explicitly define mean, last value, or interpolation; `NULL` does not equal 0.

### 4.3. Measure Sparsity Instead of Guessing

In InfluxDB 3 SQL, `COUNT(field)` counts **non-null** values, while `COUNT(*)` counts rows. On an existing table:

```sql
SELECT
  COUNT(*) AS total_points,
  COUNT(temperature_c) AS points_with_temp,
  COUNT(pressure_bar) AS points_with_pressure
FROM pump_readings
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z';
```

To compare fields, pick a **representative sample window**. If `temperature_c` appears on 99% of rows while `pressure_bar` appears on 1%, diagnose why: different cadences, devices lacking pressure sensors, or pipeline drops? Redesign only after answering the root cause and required query shape.

## 5. Foundational Rule: One Table Should Hold a Homogeneous Group of Observations

InfluxData recommends that rows in the same table share a **relatively homogeneous set of tags/fields**. Homogeneous does not mean every row must carry every field; sensors may drop a value, or an optional field may be absent. Homogeneous means rows tell about **the same kind of observation**, with compatible units, timestamps, and query goals.

A helpful question before naming a table:

> "If I query 100 random rows of this table, can I explain **what each row represents** in a single sentence?"

For example, "one temperature/pressure status reading of a pump" fits `pump_telemetry`. "A temperature reading **or** a door-open event **or** hourly total energy **or** an HTTP error" is usually far too heterogeneous.

### 5.1. Same Observation Event → Keep in One Table

If `temperature_c` and `pressure_bar` arrive together with the same `site` and `device_id`, and are routinely queried and charted together, keep them in a single `pump_telemetry` point. Each row is self-contained for that reading, making timestamp correlation easy with minimal empty fields.

### 5.2. Different Cadence, Semantics, or Queries → Consider Splitting

A cumulative energy meter `energy_kwh_total` every 60 seconds differs fundamentally from a 10-second temperature sample. An `overheat` event emitted only on incidents differs from periodic metrics. Mixing all three into one table leaves event and energy rows mostly `NULL` in temperature/pressure columns. When dashboards primarily read 10-second temperature/pressure, a mixed table complicates queries and wastes filtering work.

### 5.3. Do Not Split Just Because "One Field Equals One Table"

Splitting `temperature_c` and `pressure_bar` into two tables when they always travel together doubles table count, increases write streams, and forces dashboards to join or time-align datasets. **The goal is a handful of cleanly structured data groups**, not maximizing table count.

## 6. Designing Around *Query/Access Patterns*

Before picking tables, list the queries, charts, and alerts you actually need to run. Structure around **critical read paths** while keeping write streams and data shapes sound.

| Common Access Pattern | Filter / Group Conditions | Schema Suggestion and Rationale |
| --- | --- | --- |
| View temperature and pressure for **one pump** over 15 minutes | `time`, `site`, `device_id` | One `pump_telemetry` table with both fields per sample; single-table filter, few `NULL`s |
| **Hourly energy** chart per meter | `time`, `meter_id`, `site` | `meter_energy` with periodic energy/power fields, kept separate from door events |
| Count **door-open** events by location | `time`, `site`, `event_type` | Separate `door_events` for discrete events whose schema differs from periodic metrics |
| Analyze errors per service | `time`, `service`, `region`, `status_code` | `http_requests` metrics grouping shared observation fields, or `http_error_events` if storing per-event |
| Monitor 20 system metrics always read together | `time`, `host` | One or a few tables grouped by metric family (CPU, memory, disk) per query need; never default to 20 tables |
| Alert on **silent** sensors | `time`, `device_id` | Query latest timestamp on heartbeat or primary measurement table; missing data is not a zero field |

### 6.1. Query-Driven Tag Ordering

In **InfluxDB 3 Core**, **the first write shapes physical column/tag order** on the table; place the most frequently filtered tags first. For example, if queries usually filter `site` then `device_id`:

```text
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1 1735689600
```

This beats putting dynamic, rarely filtered labels first in a new table. Tags added later go at the end of the established order. Do not confuse **tag order affecting data layout/sorting** with **logical point identity**: identity remains the tag set plus timestamp.

In InfluxDB 1.x/2.x, tag choices are heavily shaped by **series cardinality** in the TSM engine; InfluxDB 3 uses a different architecture supporting much higher tag cardinality. Still pick tag count purposefully, since overly complex keys have a cost.

### 6.2. Splitting Tables Also Has a Cost

InfluxDB 3 Core currently limits instances to **2,000 tables across all databases** and **5 databases**. More tables can help the engine narrow down which files to scan; however, with object storage, many tables often produce more `PUT` operations/Parquet files and higher operational overhead.

For example, **do not** automatically generate:

```text
pump_p00001
pump_p00002
...
pump_p20000
```

for 20,000 devices. That creates 20,000 tables, exceeding Core's limit, whereas **one `pump_telemetry` table with a `device_id` tag** represents every device without scaling table count with device count.

Splitting also complicates queries spanning multiple groups. InfluxDB 3 SQL **supports JOINs**, yet `JOIN` on `time` only matches when timestamps align exactly. Data from 10-second sensors and 1-minute meters do not automatically align one-to-one; you must **aggregate by matching time windows** or apply verified time-alignment logic. Ignoring this produces "every table looks tidy on its own" designs that are painful to build dashboards over.

### 6.3. Separation by Retention and Consumers

Retention typically applies at the **database level** in InfluxDB 3 Core. If 10-second raw data is kept for 14 days while hourly rollups must stay 6 months, consider **separate databases with distinct policies**, aggregation pipelines, or a long-history storage tier suited to your edition's limits. Simply splitting two tables within the **same database** does not create two independent retention policies. Likewise, InfluxDB 3 Core is tuned for short time windows; a single query's default span is **about 72 hours**, which does not mean data is deleted after 72 hours.

## 7. IoT System Redesign Example

**Requirements:** 2,000 pumps, 200 power meters, and 500 doors across factories. Monitor pump temperature/pressure every 10 seconds; meters report cumulative energy every 60 seconds; doors emit state changes whenever triggered.

**Critical queries:**

1. Over 15 minutes, chart temperature and pressure for a given pump.
2. Hourly, compute energy consumption increase per meter.
3. Over 5 minutes, count door-open events at a `site`.
4. Alert on sustained pump overheating and devices silent past a timeout.

### 7.1. Over-Merged Design

```text
plant_data,site=hn01,device_id=p07,type=pump temperature_c=38.4,pressure_bar=2.1 1735689600
plant_data,site=hn01,device_id=m11,type=meter energy_kwh_total=1200.2 1735689600
plant_data,site=hn01,device_id=door03,type=door door_open=true,event_type="opened" 1735689605
```

In this table, `type` classifies rows without making columns homogeneous. Each device group leaves most fields of other groups `NULL`. Adding fields from hundreds of sensor types makes the table both wide and sparse. Queries must also filter by `type` and handle rows lacking target fields.

### 7.2. Splitting by Unit of Observation

```mermaid
flowchart TD
    SRC["Sources: gateways, Telegraf, apps"] --> N["Normalize labels, units, and timestamps"]
    N --> P["pump_telemetry"]
    N --> E["meter_energy"]
    N --> D["door_events"]
    P --> QP["Temp/pressure dashboard + alerts"]
    E --> QE["Energy reports + rollups"]
    D --> QD["Event counts + state investigation"]
```

| Proposed Table | What One Row Is | Recommended Tags | Typical Fields | Cadence |
| --- | --- | --- | --- | --- |
| `pump_telemetry` | One pump sample | `site`, `device_id` | `temperature_c` float, `pressure_bar` float, `online` bool | 10 seconds |
| `meter_energy` | One meter reading | `site`, `meter_id` | `energy_kwh_total` float, `power_kw` float | 60 seconds |
| `door_events` | One door state-change event | `site`, `device_id`, `event_type` | `event_id` string, `severity` int, `message` string | Event-driven |

The following line protocol examples use **epoch seconds** for readability; when running via CLI in the lab, `--precision s` is required:

```text
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.9,pressure_bar=2.2,online=true 1735689610
meter_energy,site=hn01,meter_id=m11 energy_kwh_total=1200.2,power_kw=5.7 1735689600
door_events,site=hn01,device_id=door03,event_type=opened event_id="evt-0001",severity=1i,message="Door opened" 1735689605
```

Different point types now go to separate tables; `pump_telemetry` has stable fields, and `meter_energy` no longer creates empty cells in temperature/pressure. To **count every distinct event**, examine `event_id` and timestamp design: if two events for the same `site,device_id,event_type` share the same timestamp at chosen precision, they share the **same logical key** even if `event_id` differs in the field. Use sufficiently precise event timestamps or evaluate tagging the ID after measuring cost; for immutable audit records, maintain a source event store and deduplication rules.

**Why three tables work well:** they mirror three emission cadences and three independent query paths. **Why not split `temperature_c` and `pressure_bar` further?** They occur together and are queried together; over-splitting creates needless merge work.

### 7.3. Queries Following Read Paths

**Find hot pumps within a time range:**

```sql
SELECT device_id, MAX(temperature_c) AS max_temp_c
FROM pump_telemetry
WHERE site = 'hn01'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
GROUP BY device_id
HAVING MAX(temperature_c) > 38.5;
```

**Read cumulative meter energy:**

```sql
SELECT time, meter_id, energy_kwh_total, power_kw
FROM meter_energy
WHERE site = 'hn01'
  AND meter_id = 'm11'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
ORDER BY time;
```

To report **energy consumed**, never run `SUM(energy_kwh_total)` over a cumulative counter. Compute **deltas** across valid readings while handling resets, missing samples, and meter replacements. A good schema cannot fix wrong statistical formulas.

**Count door-open events per minute** (accurate only if each row maps to one properly deduplicated event):

```sql
SELECT
  DATE_BIN(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS minute_start,
  site,
  COUNT(*) AS opened_events
FROM door_events
WHERE event_type = 'opened'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY 1, site
ORDER BY minute_start, site;
```

What all three queries share is **filtering by time, tags, and table before aggregating**. For visualization, projecting only needed columns (`SELECT time, temperature_c`) is usually far better than `SELECT *` on wide schemas.

## 8. Process for Deciding Whether to Split or Merge Tables

No rigid formula dictates "how many fields per table." Follow these six steps:

**Step 1 — Inventory read paths:** which fields does each dashboard, alert, analytics job, and API read; which tags filter them; what time ranges and resolutions are required? Record run frequency and criticality.

**Step 2 — Define one row:** one device reading, one server snapshot, one system sample, or one event? Without a consistent definition of "one row," sparsity and event miscounting quickly follow.

**Step 3 — Group fields sharing cadence and purpose:** fields emitted at the same timestamp, read together, and stably typed are candidates for **one table**. Groups differing in cadence or structure warrant **separate tables**.

**Step 4 — Estimate width and sparsity:** actual tag/field counts, how many fields appear in most rows, and future schema growth. Do not wait until hitting **500 columns** to split.

**Step 5 — Calculate split overhead:** total table count, data needing JOINs or cross-table aggregation, object storage impact, retention policies, and permissions. Balance **narrower table scans** against **managing more tables**.

**Step 6 — Validate with a representative workload:** ingest realistic volumes, run real dashboard queries, and measure latency, storage, memory, file count, type/schema errors, and `NULL` ratios. Choose designs by measurement rather than intuition.

### Quick Decision Matrix

| Scenario | Default Consideration | When to Change? |
| --- | --- | --- |
| 8–20 fields on the same device, same timestamp, always read together | Keep in one table | If fields rarely co-occur, or differ sharply in queries or retention |
| One table with 300 columns where each point sets only 2 fields | Split by data group/cadence | Only if a special use case clearly benefits from one table and benchmarks confirm |
| 10,000 devices sharing one schema | One table with a `device_id` tag | Split if device types/schemas differ or measured scale requires it |
| Many event types with wildly different payloads | Tables grouped by structural event family | If only a few shared fields like `event_type` and `severity` are used, one unified event table can work |
| One standalone field queried very frequently | A dedicated table for that metric can make sense | If it proliferates too many tables and read paths still combine metrics |
| 10-second raw and 1-hour rollup | Separate raw and rollup tables; consider database/retention | If retention and resolution align, other layouts may work if proven query-friendly |

## 9. Hands-On Practice Runnable on InfluxDB 3 Core

**Prerequisites:** an InfluxDB 3 Core server running at `http://127.0.0.1:8181`, `influxdb3` CLI, and a token authorized to create databases, write, and query. Commands use **PowerShell**. Run only on the test database `schema_shapes_lab`; skip creation if it already exists. Timestamps are fixed in 2025 for reproducible results, so **do not filter with `now() - 15 minutes`** in this lab.

### 9.1. Create the Test Database and Write Three Point Types

```powershell
# Replace with a lab token issued by your system.
$env:INFLUXDB3_AUTH_TOKEN = '<TOKEN_LAB>'

# Run only if the database does not already exist.
influxdb3 create database schema_shapes_lab

# Read line protocol from stdin: --precision s means timestamps are in seconds.
@'
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600
pump_telemetry,site=hn01,device_id=p07 temperature_c=38.9,pressure_bar=2.2,online=true 1735689610
meter_energy,site=hn01,meter_id=m11 energy_kwh_total=1200.2,power_kw=5.7 1735689600
door_events,site=hn01,device_id=door03,event_type=opened event_id="evt-0001",severity=1i,message="Door opened" 1735689605
'@ | influxdb3 write --database schema_shapes_lab --precision s
```

The three tables are created on first write to Core (schema-on-write). InfluxDB 3 Core does not require calling SQL `CREATE TABLE` beforehand; nor does it use Flux syntax to read these tables.

### 9.2. Inspect Columns and Data

```powershell
influxdb3 query --database schema_shapes_lab "SHOW TABLES"
influxdb3 query --database schema_shapes_lab "SHOW COLUMNS IN pump_telemetry"
influxdb3 query --database schema_shapes_lab "SHOW COLUMNS IN meter_energy"
influxdb3 query --database schema_shapes_lab "SHOW COLUMNS IN door_events"
influxdb3 query --database schema_shapes_lab "SELECT time, site, device_id, temperature_c, pressure_bar FROM pump_telemetry WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:01:00Z' ORDER BY time"
```

Verify that `pump_telemetry` contains only pump columns without "extra" `energy_kwh_total` or `event_id` columns; each remaining table keeps its own structure. Next, measure field completeness on the pump table:

```sql
SELECT
  COUNT(*) AS n_rows,
  COUNT(temperature_c) AS n_temperature,
  COUNT(pressure_bar) AS n_pressure
FROM pump_telemetry
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z';
```

With the data loaded in Step 9.1, expect `n_rows = 2`, `n_temperature = 2`, and `n_pressure = 2`. This verifies **structure and completeness**; it does not prove production server optimization.

### 9.3. Compare Against a Mixed Design (For Inspection Only, Do Not Write)

```text
# This is the merged model to evaluate; DO NOT send it to the lab database:
all_device_data,site=hn01,device_id=p07 temperature_c=38.4,pressure_bar=2.1 1735689600
all_device_data,site=hn01,device_id=m11 energy_kwh_total=1200.2 1735689600
all_device_data,site=hn01,device_id=door03 door_open=true 1735689605
```

If scaled up daily with many device types, compute total columns and populated-field ratios. Do not conclude "splitting is always faster" from three demo lines. Benchmark with row counts, query dimensions, and write frequencies matching the real system.

## 10. Telegraf, Ingestion, and Unintended Schema Risk

Telegraf shapes **measurement/table names, tags, and fields** before shipping data to InfluxDB. Input plugins, renames, filters, and parsers can produce a schema very different from what you intended.

**Notable case: Prometheus → Telegraf → InfluxDB 3 Core.** InfluxData recommends `metric_version = 1` for `inputs.prometheus`: each metric name becomes its own metric/table name, yielding denser data structures. With `metric_version = 2`, Prometheus metric names map into **fields of one shared measurement**, easily creating a **wide and sparse table** in InfluxDB 3 Core. Still, if a source exports **thousands of distinct metrics**, version 1 also grows table count; inventory, filter metric names, and stay within real table limits.

Example configuration for **Telegraf 1.38 or newer**:

```toml
[[inputs.prometheus]]
  urls = ["http://localhost:9100/metrics"]
  metric_version = 1

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUX_TOKEN}"
  database = "schema_shapes_lab"
```

`http://localhost:9100/metrics` is an illustrative endpoint—replace with your real target. In PowerShell, set the environment variable shared with Telegraf:

```powershell
$env:INFLUX_TOKEN = '<TOKEN_LAB>'
telegraf --config .\telegraf.conf --test
```

`--test` prints parsed metrics before running long-term writes; an actual Telegraf config needs a `telegraf.conf` with at least one input and one output, and you must verify the metric source is live. Once schema matches, run `telegraf --config .\telegraf.conf` or via your service manager. Output `influxdb_v3` uses the native InfluxDB 3 API; older Telegraf releases or InfluxDB 1.x/2.x require version-appropriate outputs and settings (this example cannot be copied verbatim).

For IoT, an MQTT parser turning arbitrary JSON keys into fields risks dynamic columns (e.g., `sensor_123_temperature`, `sensor_456_temperature`). **Device IDs belong in a `device_id` tag value**, while `temperature_c` remains a stable field name. For HTTP/application metrics, do not embed region or instance into measurement names (e.g., `cpu_us-east-1_node7`) when `region` and `host` tags suffice.

## 11. Evaluating and Improving a Running System

In production, watch for signals indicating an ill-fitting schema:

| Signal | How to Check | Conditional Action |
| --- | --- | --- |
| Columns/table growing steadily | `SHOW COLUMNS IN <table>` and audit field names | Block dynamic keys, standardize schema, consider splitting by measurement type |
| Most columns are `NULL` | `COUNT(field)` / `COUNT(*)` over a sample window | Find cause: mixed sources, dropped samples, mismatched cadences; split truly independent groups |
| `SELECT *` queries consume heavy resources | Audit dashboard SQL and response times | Select only needed columns, add tag and time predicates |
| Constant JOINs required after splitting | Review dashboards merging multiple tables | Re-examine co-scheduled fields, consider rollups and window-aligned queries |
| Many new tables spawned from IDs | Track total table count vs. Core limit | Rename to fixed tables and move IDs into tags |
| Write errors from type conflicts | Telegraf logs and InfluxDB responses | Fix parser/types before ingest; never silently alter column types |
| Rising object storage costs | File/`PUT` count, Parquet size, throughput | Control table count, batching, tag cardinality, queries, and retention |

### 11.1. Considerations for Migrating Legacy Schemas

There is no single "split table" command that reorganizes historical data while preserving every property. When `all_device_data` becomes too wide/sparse, you can:

1. **Design new tables** with clear names, tags, fields, and timestamps; never arbitrarily change the meaning of an already stored column.
2. **Update write pipelines** to route new data to the new tables, controlling cutover time and idempotency. If dual-writing temporarily, define how dashboards avoid double-counting.
3. **Process historical data** via read/export/transform/rewrite paths compatible with your **edition and query limits**; on InfluxDB 3 Core, account for the ~72-hour query window limit and real volume.
4. **Reconcile point counts, completeness, data types, timestamps, and query results** between old and new versions before cutting over dashboards/alerts.
5. **Manage retention and rollback plans**: do not delete old data merely because the new write path is live; verify backups and integrity per organizational SLAs.

With time-series data, "adding a new table" is often simpler than undoing choices locked in on the first write: tag order, field types, and key components.

## 12. Case Study Exercise and Guided Answers

**Scenario:** A company has 8,000 sensors across three product lines:

- Temperature/humidity: sends `temperature_c` and `humidity_pct` at the same timestamp every 10 seconds; dashboards read both together.
- Vibration: sends `vibration_rms` every 100 milliseconds; dashboards mostly focus on sensors showing large excursions.
- Door sensors: send only `opened`/`closed` events with an event code and source timestamp.

One proposal creates **one `all_sensors` table**, combining all fields plus dynamic field names `temp_device_001`, `temp_device_002`…; a second proposal creates **one table per sensor ID**; a third proposes **three tables: `climate_samples`, `vibration_samples`, `door_events`**.

Answer:

1. Why does the single-table dynamic-field proposal create both a **wide schema** and a **sparse schema**? How does column count scale with sensor count?
2. Why would one table per device create **8,000 tables**, exceeding InfluxDB 3 Core's current **2,000-table** limit?
3. Why can `climate_samples` hold **two fields** together while `vibration_samples` should stay separate from climate? How do timing and frequency drive this choice?
4. Choose concrete tags for each table. If dashboards filter `site` first and then `device_id`, what should initial tag order be?
5. When counting unique door events per minute, why might `COUNT(*)` not equal unique events if upstream retries the same event? How is this solved at the source?
6. If summary reports must be retained 12 months while raw vibration data needs only 7 days, is splitting tables **inside the same database** enough to achieve two retentions? Propose a data architecture matching edition capabilities.
7. Design a benchmark plan proving the three-table option outperforms the others: column count, non-null field percentage, query latency, ingest rate, table count, and storage cost.

**Guidance:** The three-table approach is a strong starting candidate because of three distinct **units of observation** and sampling cadences. A complete answer must still prove this with query workloads rather than merely asserting "splitting tables is faster"; design can shift if metrics are always read together or retention/cost profiles differ from expectations.

## 13. Official Reference Documents

Read the following according to your active **edition and version**; they underpin the choices in this lesson:

1. [InfluxDB 3 Core – Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): avoiding wide/sparse schemas, homogeneous tables, tag ordering, and data-type selection.
2. [InfluxDB 3 Core – Manage databases](https://docs.influxdata.com/influxdb3/core/admin/databases/): limits of **5 databases**, **2,000 tables**, **500 columns/table**, and table-count vs. `PUT` costs.
3. [InfluxDB 3 Core – Best practices for writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): batching writes and importance of tag ordering.
4. [InfluxDB 3 Core – Line protocol and write API](https://docs.influxdata.com/influxdb3/core/write-data/) and [CLI `influxdb3 write`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): timestamps, precision, and write syntax.
5. [InfluxDB 3 Core – Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/) and [SQL JOIN reference](https://docs.influxdata.com/influxdb3/core/reference/sql/join/): filtering, grouping, calculations, and joining tables.
6. [InfluxDB 3 Core – Telegraf configuration](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): `metric_version = 1` for Prometheus and `influxdb_v3` output.
7. [InfluxDB 3 Core – Query limitation](https://docs.influxdata.com/influxdb3/core/get-started/query/): Core query time-range limits and supported query languages.
8. [InfluxDB OSS 2.x – Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/): comparison with older models, especially cardinality.

**Takeaway:** A good schema is neither the fewest columns nor the most tables. In InfluxDB 3, keep **fields belonging to the same observation and read path** in a shared table; split groups that **differ in semantics, sampling cadence, and query purpose** when splitting reduces wide/sparse schemas without introducing unnecessary table or `JOIN` overhead. Validate with real data and queries before scaling out.
