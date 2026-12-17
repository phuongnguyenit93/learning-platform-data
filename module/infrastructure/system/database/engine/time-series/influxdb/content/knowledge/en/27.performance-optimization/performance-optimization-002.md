# Estimating Points per Second, Field Count, Cardinality, and Storage Capacity

> **Chapter:** Performance Optimization. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson establishes a quantitative methodology for forecasting write load, field count, series cardinality, RAM, and storage capacity for InfluxDB. The main examples examine InfluxDB 1.x/2.x using TSM; a dedicated section describes InfluxDB 3 Core using Parquet to avoid blindly applying TSM sizing rules to the new-generation storage engine.

InfluxDB sizing cannot rely solely on the number of devices or lines written per day. Two systems both ingesting 10,000 points/second can have vastly different resource requirements: one system has a few thousand stable tag sets and two numeric fields; the other generates a new `request_id` tag per request, has many dynamic fields, and runs multi-dimensional queries. You must calculate the point rate, field value rate, number of tag combinations, field key count, retention period, and actual byte size after engine compression separately.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between points/second, field values/second, requests/second, and series cardinality.
2. Estimate write rates from device count, measurement count, sampling interval, and field count.
3. Calculate cardinality from actual tag combinations and identify tags at risk of explosion.
4. Distinguish between tag key count, tag value count, tag set count, field key count, and fields per point.
5. Estimate daily point counts and total points over the retention period.
6. Measure compressed bytes/point using representative data instead of a universal constant.
7. Forecast capacity for data, index, WAL, compaction, and replicas/backups.
8. Understand the impact of cardinality on `inmem` and TSI indexes in InfluxDB 1.x/2.x TSM.
9. Distinguish the TSM sizing model from the Parquet/columnar model of InfluxDB 3 Core.
10. Use version-appropriate InfluxQL, Flux, and SQL to inspect schema/cardinality.
11. Design a benchmark covering normal load, peak load, and backfill scenarios.
12. Choose well-founded ingest limits, retention policies, batch sizes, and headroom.

## 2. Distinguishing Load Units

### 2.1. What Is a Point?

In line protocol, a point consists of a measurement, tag set, field set, and timestamp. Example:

~~~text
temperature,site=plant-01,sensor_id=s-0001 value=24.7,quality=0.98 1735689600000000000
~~~

The line above is **one point** with two tags (`site`, `sensor_id`) and two fields (`value`, `quality`). One line protocol line is not equivalent to one field value; one point can carry multiple fields.

Terms to keep distinct:

| Quantity | Definition | Used for sizing |
| --- | --- | --- |
| Point | One measurement + tag set + field set + timestamp | Number of logical records |
| Points/second (PPS) | Number of points ingested per second | Point rate of the workload |
| Field values/second (FPS) | Total number of field values written per second | Field write volume; especially important when cross-referencing TSM benchmarks |
| Field key count | Number of distinct field names in the schema | Schema width and index/column metadata |
| Fields per point | Average number of fields contained in each point | Field value count and storage per point |
| Series cardinality | Number of unique series combinations as defined by the engine/version | Index and metadata pressure |
| Write requests/second | Number of write HTTP/API requests per second | Network, HTTP, and batch processing overhead |

Do not directly compare an application's PPS with the `field writes per second` metric in sizing documentation. If one point has 8 fields, one point/second produces 8 field values/second. Explicitly state whether a benchmark counts lines, points, or field values.

### 2.2. Multiple Distinct Values for One Field Do Not Create Multiple Field Keys

Suppose the `cpu` measurement has field keys `usage_user`, `usage_system`, and `usage_idle`. Each key can receive billions of values over time, yet the field key count remains 3.

Distinguish between:
- **Field key count:** number of distinct field names.
- **Field value count:** number of field values written.
- **Field value cardinality:** number of distinct values of a field; this is not the series cardinality metric in the TSM model.

Do not generate dynamic field keys from metric values or identifiers, such as `cpu_42`, `cpu_43`, `cpu_44` per host. Keep a single `usage` field and place the host in a tag if host is an appropriate query dimension.

### 2.3. Series Cardinality and Field Keys in TSM

In the InfluxDB schema model, a series is typically identified by a measurement and tag set. Documentation and engine generations may describe internal series keys with an additional field key. In TSM, field data keys are organized by measurement, tag set, and field key.

Therefore, when sizing:
- Track the number of measurement/tag-set combinations (logical series cardinality).
- Track the field key count and field values/second separately.
- When estimating the number of internal TSM field-series keys, you can additionally estimate based on the number of field keys present per tag set.
- When comparing results across InfluxQL, Flux, and admin dashboards, confirm the same definition, same database/bucket, and same time range.

Do not treat the number of distinct field values as series cardinality. A `temperature` field can have billions of numeric values without creating billions of series.

## 3. Estimating Points per Second

### 3.1. Formula by Data Source

For each source group `i`, let:
- `D_i`: number of active devices or sources.
- `M_i`: number of independent measurements/streams written by each device.
- `T_i`: sampling interval in seconds.
- `A_i`: fraction of devices actually emitting samples during that interval (0 to 1).

Estimate:

\[
PPS_i = \frac{D_i \times M_i \times A_i}{T_i}
\]

Total point rate:

\[
PPS_{total} = \sum_i PPS_i
\]

This formula assumes each device writes one point per measurement per interval. If each interval generates multiple events or multiple points, multiply by the average points per interval. If events arrive irregularly, divide the observed line/point count by the measurement duration and apply a peak factor.

### 3.2. Simple Example

A fleet has 2,000 servers:
- Measurement `cpu`: each machine writes one point every 10 seconds.
- Measurement `memory`: each machine writes one point every 15 seconds.
- Measurement `disk`: each machine writes two points every 60 seconds (one point per volume).

Calculate each group:

\[
PPS_{cpu} = 2000/10 = 200
\]

\[
PPS_{memory} = 2000/15 \approx 133.33
\]

\[
PPS_{disk} = 2000 \times 2/60 \approx 66.67
\]

The total is approximately 400 points/second. This is the average rate based on the sampling schedule; when Telegraf reconnects or multiple agents flush simultaneously, load can bunch into larger bursts.

### 3.3. From PPS to Points/Day

At a steady rate:

\[
Points_{day} = PPS_{avg} \times 86{,}400
\]

\[
Points_{retention} = PPS_{avg} \times 86{,}400 \times Days
\]

For example, 400 PPS equals:
- 34,560,000 points/day.
- 1,036,800,000 points in 30 days.
- 12,441,600,000 points in 360 days.

If ingestion has peak periods, calculate `PPS_avg`, `PPS_peak`, and `PPS_backfill` separately. Retention capacity depends on the total number of points actually written; CPU, WAL, and network capacity must withstand peak loads and replay surges.

### 3.4. Do Not Forget Events and Retries

Periodic metrics usually follow a fixed cadence; events such as logins, transactions, errors, or machine states can spike suddenly. To forecast:
- Measure PPS by minute and by second during peak hours.
- Separate normal data from replay/backfill.
- Account for retries caused by timeouts or client reconnects.
- Check whether retries resend duplicate points (same measurement, tag set, timestamp).
- Do not assume the daily average represents peak load.

## 4. Calculating Field Values per Second and Impact of Field Count

### 4.1. Field Values/Second Formula

For point group `i`, let `F_i` be the average number of fields contained in each point:

\[
FPS_i = PPS_i \times F_i
\]

\[
FPS_{total} = \sum_i (PPS_i \times F_i)
\]

If every point always contains 4 fields, then 1,000 PPS produces 4,000 field values/second. If some points are missing fields, use the actual measured average field count, not the maximum field key count of the measurement.

### 4.2. Example

A collector writes 600 points/second:
- 70% of points have 4 fields.
- 30% of points have 2 fields.

Average field count:

\[
F_{avg} = 0.7 \times 4 + 0.3 \times 2 = 3.4
\]

Field values/second:

\[
FPS = 600 \times 3.4 = 2040
\]

If 5 fields are added to every point, PPS stays the same, but FPS, data requiring compression, and ingest workload all increase.

### 4.3. Field Key Count and Schema Width

Field key count grows when:
- New metrics are added to the same measurement/table.
- Field names are dynamically generated from metric or device names.
- Multiple producers write inconsistent field sets into the same measurement/table.
- An integration turns each metric into a column instead of using a stable schema.

In TSM, field values are stored per field series with timestamps. In InfluxDB 3 Core, field keys are table columns; many columns make the schema wider. One table with hundreds of field keys is not automatically better than multiple tables with focused, easily queried schemas and fewer empty columns.

### 4.4. Field Values Are Not Indexed Filtering Dimensions Like Tags in TSM

In InfluxDB 1.x/2.x TSM, tags are indexed, whereas field values are not indexed in the same way. Queries filtering by field value typically have to scan points within the selected time range. Therefore:
- Use tags for stable metadata and dimensions frequently used for filtering/grouping.
- Use fields for measurements, states, or observed values.
- Do not convert every field into a tag just to query faster; this can cause cardinality to spike sharply.
- Do not put continuously changing IDs into tags if they create nearly one series per event.

You need to balance filterability, cardinality, and data semantics; there is no rule that "more tags is always better" or "fewer fields is always better."
## 5. Estimating Series Cardinality from Tag Sets

### 5.1. Definition by Tag Combination

For a measurement, each combination of tag keys/values forms a tag set. Series cardinality is counted from the unique tag sets observed, summed across measurements within a database/bucket.

If tag dimensions are independent, you can use the product of distinct value counts as a rough estimate:

\[
C_m \approx \prod_{k=1}^{n} V_{m,k}
\]

Where:
- `C_m`: estimated cardinality of measurement `m`.
- `V_{m,k}`: number of distinct values for tag key `k` in that measurement.

Total across measurements:

\[
C_{total} \approx \sum_m C_m
\]

This is an upper-bound estimate when every combination occurs. If tags are interdependent or not every combination exists, multiplication will overstate cardinality. It is best to measure actual distinct tag sets or use the cardinality command for the specific version.

### 5.2. Independent Combination Example

Measurement `cpu` has:
- `region`: 4 values.
- `environment`: 3 values.
- `host`: 500 values.
- `cpu`: 8 values (`cpu0` through `cpu7`).

Upper bound:

\[
4 \times 3 \times 500 \times 8 = 48{,}000
\]

If there are only 300 hosts in production and 200 hosts in staging, and each host belongs to only one region/environment, the actual number of combinations may be close to 4,000 instead of 48,000. You must calculate based on the tag sets that actually occur, rather than mechanically multiplying all tag value counts.

### 5.3. Tag Key Count Is Not Cardinality

A measurement with 10 tag keys where each tag has only one value and every point shares the same tag set can still have just one series. Conversely, a single `request_id` tag key with millions of distinct values can create millions of tag sets.

High-risk cardinality tags:
- `request_id`, `trace_id`, `span_id`.
- Email, username, session ID.
- Newly generated UUID/event ID per event.
- Full URLs with query strings or dynamic paths.
- Timestamps, random numbers, or log contents placed into tags.

Low/medium-cardinality tags typically include:
- `environment`, `region`, `site`, `rack`.
- `service`, `measurement subtype`, `status_class`.
- `host`, `device_id` if device count is controlled.

Evaluate based on actual value counts and tag combinations, not on tag names.

### 5.4. Interdependent Tags

Example:
- `device_id` uniquely identifies a device.
- Each `device_id` belongs to only one `site`.
- `site` can be derived from `device_id` in a registry.

Multiplying site count by device count overstates the tag set count because not every device pairs with every site. In this model, `site` can be useful for filtering without multiplying cardinality independently; however, each additional tag key still carries its own storage/primary key cost.

### 5.5. Cardinality Changes Over Time

A tag like `host` can grow from 500 to 5,000 as a fleet scales. A `request_id` tag can grow nearly linearly with total requests. Therefore, track:
- Current cardinality.
- Cardinality growth rate per day/week.
- Number of new values per tag key.
- Which measurement creates the most new series.
- Cardinality after retention deletes data (for TSM, deleting points and reclaiming the series index are not always simultaneous or immediate).

Do not measure cardinality only once at go-live. Schema can grow faster than PPS if the application continuously generates new dimensions.

## 6. Designing Tags and Fields to Control Cost

### 6.1. Choosing Tags for Filtering Metadata

Example of appropriate line protocol for a temperature metric:

~~~text
temperature,site=plant-01,sensor_id=s-0001,sensor_type=thermocouple value=24.7,quality=0.98 1735689600000000000
~~~

`site`, `sensor_id`, and `sensor_type` are metadata. `value` and `quality` are measurements. If queries frequently filter by site or sensor, these tags help narrow down the data.

### 6.2. Do Not Use Tags for Every Attribute

If a `request_id` tag is added for every request:
- Tag value count can approach total request count.
- Each request can create a new tag set.
- TSM must maintain indexes for many new series.
- Metadata queries and startup/recovery can become heavier.

If you need to investigate specific requests, consider a dedicated log/tracing store. A reference ID can be stored in a field if time-range scan queries are acceptable; do not use fields as the default solution if high-speed ID filtering is required.

### 6.3. Do Not Create Dynamic Field Keys

Avoid schemas like:

~~~text
sensor,site=plant-01 sensor_0001=24.7,sensor_0002=24.9,sensor_0003=25.1
~~~

If the sensor list changes continuously, field keys will grow and the schema becomes wide. Usually, it is better to use a stable measurement/table, a `sensor_id` tag, and a `value` field:

~~~text
sensor_temperature,site=plant-01,sensor_id=s-0001 value=24.7
sensor_temperature,site=plant-01,sensor_id=s-0002 value=24.9
sensor_temperature,site=plant-01,sensor_id=s-0003 value=25.1
~~~

Each line is one point; series count grows with sensor count, while the field schema remains just `value`. For TSM, calculate tag set cardinality; for InfluxDB 3, table schema and primary keys have their own trade-offs.

### 6.4. Avoiding Sparse Schemas

If multiple producers write different field keys to the same measurement/table, many rows will lack most columns. In InfluxDB 3 Core, this creates many null values and increases the work of processing a wide/sparse schema. Standardize tag/field names, data types, and point structures across producers.

If two data groups have completely different schemas, consider separate measurements/tables rather than merging them just to reduce measurement count. Splitting tables also carries operational and metadata costs, so choose based on query workload and engine limits.

## 7. From Cardinality to RAM and Index in TSM

### 7.1. Why Does Cardinality Affect RAM?

InfluxDB 1.x/2.x TSM maintains an index to map measurements, tags, and fields to series keys. As series count increases:
- The index must store more metadata.
- Queries must process more series keys.
- Tag filters/groups can produce larger result sets.
- Startup, index loading/rebuilding, and metadata queries can consume additional resources.
- Delete/drop series operations across large series counts can generate significant compaction load.

High cardinality does not only affect queries; it can cause the process to run out of RAM or trigger OOM.

### 7.2. Inmem Index and TSI in InfluxDB 1.x

InfluxDB 1.x OSS has two shard index types configured under `[data]`:

| Index | Characteristics | Sizing impact |
| --- | --- | --- |
| `inmem` | Index resides in RAM and is rebuilt on startup | Cardinality directly puts pressure on heap/RAM |
| `tsi1` | Disk-based Time Series Index | Moves most of the index to disk, reducing RAM pressure while still requiring cache, I/O, and query resources |

Example configuration for new shards:

~~~toml
[data]
  index-version = "tsi1"
~~~

The default `index-version` is `inmem`; setting `tsi1` enables the disk-based index for new shards. Changing the configuration does not mean all old shards/indexes are automatically converted. You must plan migration and check the exact guide for the running release.

TSI does not make cardinality free. Larger disk indexes, caches, and queried series sets still use RAM; high series counts still make metadata/queries more complex.

### 7.3. Inmem Thresholds to Know

In InfluxDB 1.x OSS configuration, common `inmem` limits include:
- `max-series-per-database`: default 1,000,000 series/database.
- `max-values-per-tag`: default 100,000 values/tag key.

If these limits are exceeded, writes creating new series/tag values may be rejected or return partial writes. These are `inmem` index configuration limits, not disk capacity thresholds or universal laws across all versions/indexes.

Do not set these limits to `0` (unlimited) just to suppress errors. First identify which tag drives cardinality growth, evaluate RAM/TSI, and check whether the schema makes sense.

### 7.4. InfluxDB 1 OSS Hardware Sizing Reference

InfluxData documentation provides reference ranges for OSS workloads, not SLAs or guaranteed configurations for every application:

| CPU | RAM | Reference IOPS | Writes/s in guidelines | Reference unique series |
| --- | --- | --- | --- | --- |
| 2–4 cores | 2–4 GB | 500 | under 5,000 | under 100,000 |
| 4–6 cores | 8–32 GB | 500–1,000 | under 250,000 | under 1,000,000 |
| 8+ cores | 32 GB+ | 1,000+ | over 250,000 | over 1,000,000 |

The documentation also notes that query workloads vary widely. Simple queries spanning minutes/hours differ from queries with heavy aggregations, regex, and multi-month time ranges. The sizing table lists `writes/s`, whereas the single-node guidelines section uses `field writes/second` thresholds; do not assume these two labels are equivalent to PPS. The documentation recommends considering Enterprise when demand exceeds roughly 750,000 field writes/second, 100 moderate queries/second, or 10 million series cardinality on single-node OSS. These numbers are benchmark guidelines for InfluxDB 1 OSS, not hard limits or directly applicable to InfluxDB 2 Cloud/3.

## 8. Estimating Storage Capacity for TSM

### 8.1. Do Not Use Line Protocol Bytes as Disk Space

Line protocol is text-based input. TSM stores data in a compressed, column-oriented format; values of the same series are sorted by time, and compaction reorganizes blocks to optimize compression and scans.

Therefore:
- HTTP payload size does not equal TSM size after compaction.
- JSON/CSV export size is not the disk compression ratio.
- Compression ratio depends on timestamps, field types, tag count, repetition, and data distribution.
- There is no single fixed bytes/point figure valid for every schema.

InfluxDB 1 OSS documentation notes that database/measurement/tag key/field key/tag value are stored once as strings, while field values and timestamps are stored per point. Non-string values require roughly 3 bytes according to the documentation's estimate, while strings vary in size with compression. The 3-byte figure is not the total size of a point.

### 8.2. Retained Data Capacity Formula

Measure `Bpp` (bytes per point) using representative data that has been written and compacted stably:

\[
Bpp = \frac{\text{TSM data bytes after compaction}}{\text{number of points written}}
\]

Then:

\[
D_{data} = PPS_{avg} \times 86{,}400 \times RetentionDays \times Bpp
\]

`D_data` is the estimated data size, excluding index, WAL, compaction workspace, backups, and cluster replicas.

If there are multiple measurements with different schemas, measure `Bpp` separately for each group and sum them. If PPS varies over the day, use the forecasted total points based on the ingest schedule rather than multiplying by an unrepresentative average PPS.

### 8.3. Measuring Bpp Experimentally

A practical procedure:

1. Create a test database/retention policy matching production.
2. Use data with the same measurements, tags, fields, data types, and timestamp precision.
3. Write long enough for TSM snapshots and compaction to occur; do not measure immediately after the first batch.
4. Record the number of points actually accepted.
5. Measure the data/TSM directory size after compaction stabilizes.
6. Exclude index and WAL when calculating `Bpp`; do not accidentally include the backup directory.
7. Re-run with schemas containing string fields, many tags, and high tag cardinality to understand sensitivity.
8. Take multiple measurements and use a conservative value suited to the actual distribution.

For example, a sample dataset of 10 million points occupies 240 MB of TSM data after compaction:

\[
Bpp = 240{,}000{,}000 / 10{,}000{,}000 = 24\ bytes/point
\]

This is a benchmark result for the sample schema, not a compression ratio guaranteed by InfluxData.

### 8.4. Provisioned Capacity Must Include Overhead

A capacity planning model:

\[
D_{provisioned} \approx
\frac{R \times (D_{data} + D_{index}) + D_{WAL} + D_{compaction} + D_{backup}}{U}
\]

Where:
- `R`: number of data replicas to store across data nodes (if clustered deployment).
- `D_index`: measured index/TSI size per data replica.
- `D_WAL`: space required for WAL based on peak ingest and flush/recovery duration.
- `D_compaction`: workspace/temporary files observed during compaction.
- `D_backup`: backup size if stored on the same storage system.
- `U`: target disk utilization ratio, e.g., 0.7 to retain operational headroom.

Backups generally require separate volumes or object storage; if placed on the same filesystem, add them to capacity. `U = 0.7` is only a headroom policy example, not an InfluxDB default. Do not apply an extra safety multiplier if components are already accounted for in the formula; avoid double-counting.

### 8.5. Disk IOPS and WAL

Capacity in GB is insufficient to evaluate storage. InfluxDB TSM requires SSDs and adequate IOPS for WAL, snapshots, compaction, and queries. InfluxDB 1 OSS documentation recommends a minimum of 1,000 IOPS for recovery/availability and 2,000 IOPS for faster cluster data node recovery. These are guidelines for 1 OSS/Enterprise environments in sizing documentation; benchmarking on the actual volume type remains necessary.

## 9. Consolidated Sizing Example: 5,000-Sensor Fleet

### 9.1. Write Rate

Suppose 5,000 sensors simultaneously emit three data groups:

| Measurement | Interval | Fields per point | PPS | Field values/s |
| --- | ---: | ---: | ---: | ---: |
| `temperature` | 10 seconds | 2 | 500 | 1,000 |
| `pressure` | 60 seconds | 3 | 83.33 | 250 |
| `machine_state` | 5 seconds | 1 | 1,000 | 1,000 |
| **Total** | — | — | **1,583.33** | **2,250** |

Total points per day:

\[
1{,}583.33 \times 86{,}400 \approx 136{,}800{,}000
\]

Total field values per day:

\[
2{,}250 \times 86{,}400 = 194{,}400{,}000
\]

30-day retention:

\[
136.8\ million \times 30 = 4.104\ billion\ points
\]

### 9.2. Expected Cardinality

Suppose each measurement has one distinct tag set per sensor and the `site`, `sensor_id`, and `sensor_type` tags are consistent. If each measurement has 5,000 actual tag sets:
- `temperature`: approximately 5,000 logical series.
- `pressure`: approximately 5,000 logical series.
- `machine_state`: approximately 5,000 logical series.
- Total: approximately 15,000 logical series.

If counting internal field-series keys by field key:
- `temperature`: 5,000 × 2 = 10,000.
- `pressure`: 5,000 × 3 = 15,000.
- `machine_state`: 5,000 × 1 = 5,000.
- Estimated total: 30,000 field-series keys.

If a unique `request_id` tag is added per event, the tag set count can grow at the event rate instead of the sensor count. That is a massive schema change even if initial PPS remains unchanged.

### 9.3. Sample Storage Capacity

Suppose a post-compaction benchmark of this exact schema measures `24 bytes/point`. 30-day data size:

\[
4.104 \times 10^9 \times 24
= 98.496 \times 10^9\ bytes
\]

This is equivalent to roughly 98.5 GB (approximately 91.7 GiB) for TSM data based on the assumed benchmark result. With a maximum filesystem utilization target of 70%:

\[
98.5 / 0.7 \approx 140.7\ GB
\]

The 140.7 GB figure still excludes index, WAL peak, compaction workspace, backups, and cluster replicas. You must measure those components and add them to the volume plan. If actual `Bpp` is 40 bytes instead of 24, data size increases by a factor of 40/24; do not keep the original estimate when the schema or field types change.

## 10. Measuring Cardinality on InfluxDB 1.x and 2.x

### 10.1. InfluxDB 1.x InfluxQL

Use estimated cardinality commands to check first:

~~~sql
SHOW SERIES CARDINALITY ON "telemetry";

SHOW TAG VALUES CARDINALITY
ON "telemetry"
WITH KEY = "host";

SHOW TAG VALUES CARDINALITY
ON "telemetry"
WITH KEY = "request_id";

SHOW FIELD KEY CARDINALITY ON "telemetry";
~~~

The `SHOW ... CARDINALITY` commands have estimated and exact variants. Estimated uses sketches and is the safe default for high cardinality. Exact counts directly from TSM and can consume significant resources; do not run it routinely in production without assessing the impact.

Exact examples:

~~~sql
SHOW SERIES EXACT CARDINALITY ON "telemetry";

SHOW TAG VALUES EXACT CARDINALITY
ON "telemetry"
WITH KEY = "request_id";
~~~

When adding filter/group/limit clauses, some cardinality queries may fall back to exact counts. Do not assume a query with `LIMIT` is always lightweight. `SHOW SERIES` lists series and is not a good method to poll periodically on databases with many series.

### 10.2. Inspecting Schema and Tag Value Counts

~~~sql
SHOW MEASUREMENTS ON "telemetry";

SHOW TAG KEYS ON "telemetry" FROM "cpu";

SHOW TAG VALUES
ON "telemetry"
FROM "cpu"
WITH KEY = "host"
LIMIT 20;

SHOW FIELD KEYS ON "telemetry" FROM "cpu";
~~~

These commands help identify which tags/fields exist and preview sample values. `LIMIT 20` in the tag values query only limits displayed results; it does not replace cardinality commands for estimating total value counts.

### 10.3. InfluxDB 2.x Flux

For InfluxDB OSS 2.x using TSM and Flux, you can use `influxdb.cardinality()`:

~~~flux
import "influxdata/influxdb"

influxdb.cardinality(
    bucket: "telemetry",
    start: time(v: 0)
)
~~~

This function computes cardinality over data within the passed time range; it differs from `SHOW SERIES CARDINALITY` in that it is bounded by time and predicate conditions. Choose `start` early enough if the goal is to cover all data remaining in the bucket. A query with `start: -24h` only describes the cardinality of data within those 24 hours, not the entire bucket.

### 10.4. InfluxDB 3 Core: Measuring by Columnar Schema

InfluxDB 3 Core does not use the TSM in-memory series index model of 1.x/2.x. Core documentation notes support for very high tag cardinality; therefore, you should not carry over TSM RAM/cardinality thresholds directly to Core.

For Core, inspect:
- Number of tables system-wide.
- Number of tag and field columns per table.
- Number of distinct values for key tags.
- Table width and sparsity.
- Parquet size, WAL/object storage, and object PUT count.
- Query plans, frequently used filters, and number of columns read.

Example counting distinct sensors in a table using SQL:

~~~sql
SELECT COUNT(DISTINCT sensor_id) AS unique_sensors
FROM temperature;
~~~

If you need the count of tag combinations such as `(site, sensor_id)`, you can construct a `SELECT DISTINCT site, sensor_id` set and count its rows using the SQL syntax supported by the DataFusion/server version. This is a schema-specific measurement, not a full replacement for TSM's series cardinality definition.

## 11. Sizing Differences Between TSM 1.x/2.x and InfluxDB 3 Core

| Topic | InfluxDB 1.x/2.x OSS TSM | InfluxDB 3 Core |
| --- | --- | --- |
| Storage engine | WAL, cache, TSM files, and compaction | WAL, queryable buffer, Parquet, and cache |
| Index | `inmem` or TSI in 1.x; TSI/series index in TSM | Columnar engine, does not use TSM `inmem` series index |
| Cardinality | Series/tag set count affects index, RAM, and metadata | Supports very high tag cardinality; still need to avoid wide schemas and excessive tag columns |
| Field | Field values are not indexed like tags in TSM | Fields are columns in a table; wide/sparse schemas increase work |
| Tag | Tags are indexed, useful for filtering/grouping; exploding tags can create many series | Tags form part of the primary key alongside timestamp; too many tags complicate the primary key |
| Capacity | Measure TSM after compaction, plus index/WAL/compaction | Measure Parquet/object storage, WAL, cache, and object store costs |
| Schema limits | Depends on configuration and TSM version | Core limits to 500 columns/table and 2,000 tables total |
| Write batching | Batching reduces HTTP overhead; tune per client and workload | Core docs suggest 10,000 line protocol lines or 10 MB, whichever comes first |

### 11.1. InfluxDB 3 Core Still Has Schema Limits

Per current Core documentation:
- Maximum 500 columns per table, consisting of one time column and up to 499 tag/field columns.
- Maximum 2,000 tables across all databases.
- Wide schemas increase resource usage during persistence and degrade sorting/query efficiency.
- Many tables can make queries more focused, but also increase PUT requests when persisting Parquet to object storage.

Thus, "very high tag cardinality" does not mean "create as many tag keys/columns as you want." Distinguish between the number of distinct tag values and the number of tag columns and tables.

### 11.2. InfluxDB 3 Enterprise

InfluxDB 3 Enterprise may provide an upgraded storage engine as an alternative to Core's default Parquet storage engine. Do not assume all storage behaviors, limits, or sizing of Core match Enterprise. Verify the actual edition, release, and storage configuration before building a capacity plan.

## 12. Batching, Timestamp Precision, and Telegraf

### 12.1. Batching Reduces Request Overhead

Sending one HTTP request per point rapidly increases network, HTTP parsing, and authentication overhead. Group multiple line protocol lines into a single request. For InfluxDB 3 Core, current documentation suggests optimal batches of around 10,000 line protocol lines or 10 MB, whichever is reached first. For TSM/Telegraf, benchmark batch size and flush interval per workload; do not rigidly apply Core parameters to every version.

Example Telegraf output configuration for InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb:8086"]
  token = "$INFLUX_TOKEN"
  organization = "ops"
  bucket = "telemetry"
  metric_batch_size = 5000
  flush_interval = "10s"
  content_encoding = "gzip"
~~~

`metric_batch_size` caps the number of metrics per batch; `flush_interval` determines the flush cadence when the batch is not yet full. If the batch is too large, write latency and agent memory increase; if too small, request count and overhead increase. Measure PPS, requests/second, write latency, and retry rate together.

### 12.2. Use Sufficient Timestamp Precision

If a sensor only samples every second, there is no need to send nanosecond timestamps just because the API supports them. Using the coarsest timestamp precision that preserves source resolution can help reduce timestamp size/processing cost. Do not round timestamps if doing so causes independent events to collide on the same timestamp and tag set, causing unintended overwrites/merges.

Synchronize host clocks using NTP. Clock skew between agents and the server causes out-of-order data and affects time-range queries.

### 12.3. Compression and Pre-processing

- Use gzip when supported by the client/Telegraf/server.
- Send batches instead of one request/point.
- Standardize field data types; the same field key should not be a string at one time and a float at another.
- Filter out unnecessary data before writing.
- Avoid writing duplicate points if possible.
- For InfluxDB 3 Core, sort tags by query priority on the first write to a table because physical column order is determined on first write and cannot be changed afterward.
- For TSM, sort tag keys consistently according to line protocol rules and choose an appropriate timestamp precision to improve compression.

## 13. Capacity Testing and Metrics to Monitor

### 13.1. Designing a Representative Benchmark

A useful benchmark must resemble production in:
- Number of measurements/tables.
- Number of tag keys, tag value counts, and tag set distribution.
- Number of field keys, fields/point, and data types.
- Timestamp precision and ingest cadence.
- Retention period and shard/table distribution.
- Batch size, flush interval, gzip, and retries.
- Concurrent query ratio and common query types.
- Burst load, backfill, and delete/retention workloads.

Do not benchmark with just one measurement, one tag, and one field and extrapolate to a production schema with thousands of tag values.

### 13.2. Running the Benchmark in Stages

1. **Baseline:** measure ingest and queries while the database is still small.
2. **Steady state:** run long enough for WAL/cache/TSM compaction or Parquet persistence to occur.
3. **Peak:** increase concurrent write sources and observe p95/p99 write latency.
4. **Cardinality growth:** gradually increase tag sets and tag values.
5. **Field growth:** increase field keys and fields/point.
6. **Query mix:** run dashboard queries, aggregations, and metadata queries concurrently with ingest.
7. **Recovery/backfill:** restart the node or replay data in the test environment and measure recovery time.
8. **Retention:** observe expired data deletion and its impact on compaction/storage.

Record CPU/RAM/IOPS configuration, version, index type, storage class, batch size, and sample data for repeatability.

### 13.3. Operational Metrics

| Group | Metrics |
| --- | --- |
| Ingest | Points/s, field values/s, write requests/s, accepted/rejected points |
| Latency | Write p50/p95/p99, queue/batch wait, query p95/p99 |
| Cardinality | Series cardinality, tag-value cardinality, new series per hour/day |
| Memory | RSS/heap, index/cache, OOM/restarts |
| Disk | Data bytes, index bytes, WAL bytes, free space, IOPS, latency, compaction throughput |
| Query | Queries/s, timeouts, active queries, scan range, series/tables touched |
| Agent | Telegraf buffer, dropped metrics, retries, flush duration |
| InfluxDB 3 | Parquet bytes, object count/PUT rate/cost, WAL/queryable buffer, table/column count |

Do not look only at average CPU. A system can have low CPU yet be bottlenecked by disk latency, RAM index, compaction, or query concurrency.
## 14. Sizing Symptoms and Remediation

| Symptom | Possible cause | Investigation steps |
| --- | --- | --- |
| RAM grows over time | Increasing cardinality/tag sets or large index/cache | Measure cardinality by measurement and tag key; check for tags with dynamic values |
| New writes rejected when adding hosts/devices | Exceeded `max-series-per-database` or `max-values-per-tag` in `inmem` | Check errors and index config; do not set unlimited before evaluating |
| Low PPS but high field writes | Too many fields per point | Measure FPS and fields/point, standardize schema |
| Metadata queries getting slower | Many series/tag values and metadata | Use estimated cardinality, reduce tag explosion, consider TSI |
| Disk full despite short retention | High Bpp, index/WAL/compaction or backups on same volume | Measure each directory; recalculate Bpp and headroom |
| Write latency spikes during compaction | I/O contention or insufficient storage throughput | Measure IOPS/latency, consider separating WAL/data and compaction |
| Telegraf buffer grows | Slow output, suboptimal batch/flush, network, or retries | Check write latency, batch size, flush interval, and network |
| InfluxDB 3 Core high object PUTs | Too many tables or persistence fragmentation | Check table count and schema segmentation |
| InfluxDB 3 Core writes/queries consume high RAM | Wide/sparse schema or too many columns/tags | Reduce tag/field column count, standardize schema |
| Capacity estimate far off | Used raw line protocol bytes or generic compression ratio | Benchmark representative data after compaction/persistence |
## 15. Lab: Sizing a Sensor Fleet

### 15.1. Problem Statement

A factory has:
- 5,000 temperature sensors, sending every 10 seconds, 2 fields/point.
- 5,000 pressure sensors, sending every 60 seconds, 3 fields/point.
- 5,000 machines, sending status every 5 seconds, 1 field/point.
- Raw retention of 30 days.
- Tag keys: `site`, `sensor_id`, `sensor_type`.
- Each sensor belongs to only one site and one sensor type.

### 15.2. Calculating PPS and FPS

Calculate PPS per group:
- Temperature: 5,000/10 = 500 PPS.
- Pressure: 5,000/60 ≈ 83.33 PPS.
- Machine state: 5,000/5 = 1,000 PPS.

Total: 1,583.33 PPS.

Calculate FPS:
- Temperature: 500 × 2 = 1,000 field values/s.
- Pressure: 83.33 × 3 ≈ 250 field values/s.
- Machine state: 1,000 × 1 = 1,000 field values/s.

Total: approximately 2,250 field values/s.

### 15.3. Calculating Points and Cardinality

- Points/day: approximately 136.8 million.
- Points/30 days: approximately 4.104 billion.
- Logical series: 5,000 per measurement if each sensor produces one tag set.
- Total logical series: approximately 15,000.
- Estimated TSM field-series keys: 30,000 if all field keys appear on every corresponding tag set.

Verify dependent tag assumptions: site and sensor type do not multiply independently if each sensor belongs to a single site/type.

### 15.4. Measuring Bpp and Estimating Storage

1. Write sample data covering all three measurements with exact tags/fields.
2. Wait for TSM compaction or Parquet persistence to stabilize.
3. Measure data bytes and accepted point count.
4. Calculate Bpp.
5. Multiply by 4.104 billion points for the raw retained data estimate.
6. Add version-appropriate index/WAL/compaction/backup/replica overhead.
7. Maintain free-space headroom and review growth monthly.

If the benchmark measures 24 bytes/point, 30-day data is approximately 98.5 GB before other overheads. This is a calculation example; actual numbers must come from representative data.

### 15.5. Acceptance Criteria

- [ ] PPS calculated per source and in total.
- [ ] FPS calculated from fields/point.
- [ ] Points/day and points/retention calculated accurately.
- [ ] Cardinality calculated from actual tag sets.
- [ ] Tags with nearly unique per-event values identified.
- [ ] Field keys counted and schema width evaluated.
- [ ] Bpp measured after compaction/persistence, not taken from HTTP payload.
- [ ] Capacity includes index, WAL, compaction, and backups.
- [ ] Storage engine and index type identified by version.
- [ ] Peak ingest, query mix, and backfill benchmarked.
## 16. Self-Check Exercises

### Exercise 1 — PPS and FPS

A workload writes 800 points/second, averaging 5 fields/point. What is the FPS?

**Answer:** 800 × 5 = 4,000 field values/second.

### Exercise 2 — Points per Day

A source writes 250 points/second. How many points are written in one day?

**Answer:** 250 × 86,400 = 21,600,000 points/day.

### Exercise 3 — Cardinality by Tag Set

A measurement has 10 sites, each site has 100 sensors, and each sensor belongs to only one site. What is the estimated cardinality?

**Answer:** Approximately 1,000 actual tag sets, not 10 × 1,000. You must consider existing site/sensor combinations; each sensor is tied to a single site.

### Exercise 4 — Dangerous Tag

Why is `request_id` generally unsuitable as a tag in TSM?

**Answer:** Each request generates a new value, which can produce nearly one new series/tag set per request and cause index/cardinality to grow rapidly.

### Exercise 5 — Field Count

Does increasing from 2 to 6 fields/point increase PPS?

**Answer:** No, if the point count and cadence remain unchanged. However, FPS triples, and storage and ingest work increase.

### Exercise 6 — Bpp

10 million points occupy 300 MB of TSM data after compaction. Approximately what is Bpp?

**Answer:** 300,000,000 / 10,000,000 = 30 bytes/point (in decimal bytes).

### Exercise 7 — Exact Cardinality

Why should `SHOW SERIES EXACT CARDINALITY` not be run continuously on large databases?

**Answer:** Exact count reads TSM data and consumes significant resources; estimated cardinality using sketches is more suitable for periodic monitoring.

### Exercise 8 — TSI

Does TSI eliminate the performance impact of cardinality?

**Answer:** No. TSI moves the index to disk and reduces RAM pressure compared to `inmem`, but the index, cache, I/O, and querying many series still consume resources.

### Exercise 9 — InfluxDB 3 Core

Can the 1 million series threshold of InfluxDB 1.x `inmem` be used as a general limit for InfluxDB 3 Core?

**Answer:** No. Core uses a Parquet/columnar storage engine and does not have the same `inmem` series index limit. You must check table/column counts, wide/sparse schemas, and actual resources.

### Exercise 10 — Core Batch Size

What write batch size does InfluxDB 3 Core documentation suggest?

**Answer:** Around 10,000 line protocol lines or 10 MB, whichever is reached first; benchmark the specific workload.

### Exercise 11 — Storage Provisioning

Why can't you use `PPS × retention × bytes in HTTP payload` to finalize TSM disk size?

**Answer:** The payload is uncompressed and does not include/accurately reflect index, WAL, compaction, and storage encoding. You must measure bytes/point after compaction using a representative schema.

### Exercise 12 — InfluxDB 3 Schema Width

What is the maximum number of columns per table in InfluxDB 3 Core according to current documentation?

**Answer:** 500 columns total, consisting of the time column and up to 499 tag/field columns.
## 17. Pre-Production Sizing Checklist

- [ ] Document exact version, edition, and storage engine.
- [ ] Separate points/s, field values/s, and write requests/s.
- [ ] Calculate average, peak, burst, and backfill PPS.
- [ ] Count fields/point, field keys, and tag values.
- [ ] Estimate distinct tag-set combinations per measurement.
- [ ] Identify tags with random IDs or nearly unique values.
- [ ] Measure cardinality using version-appropriate tools.
- [ ] Determine `inmem` or TSI for TSM 1.x.
- [ ] Measure Bpp after compaction/persistence.
- [ ] Calculate retention points and capacity per schema group.
- [ ] Add index, WAL, compaction, backup, and replication.
- [ ] Ensure adequate SSD/IOPS, RAM, and free-space headroom.
- [ ] Benchmark queries concurrently with ingest and backfill.
- [ ] Verify Telegraf batch size, flush interval, gzip, and retries.
- [ ] For Core, check table count, 500-column limit, and Parquet/object storage costs.

## 18. Key Takeaways

- PPS counts points; FPS counts field values. One point can contain multiple fields.
- Field key count, field value count, and series cardinality are three distinct quantities.
- Cardinality grows with actual tag-set combinations, not simply with tag key count.
- In TSM, cardinality affects index, RAM, and metadata; TSI reduces RAM pressure but does not eliminate cost.
- Calculate points/day and points/retention from PPS; measure bytes/point after compaction using a representative schema.
- Storage also requires space for index, WAL, compaction, backups, replication, and headroom.
- InfluxDB 1.x/2.x OSS TSM differs from the Parquet storage of InfluxDB 3 Core.
- Core supports very high tag cardinality yet still requires narrow, uniform schemas; limits are 500 columns/table and 2,000 tables total.
- Batching, timestamp precision, gzip, NTP, and pre-processing all affect ingest.
- Hardware sizing guides are benchmark references, not performance guarantees. Measure the actual workload before finalizing capacity.
## Official References

1. [InfluxDB 1 OSS — Hardware sizing: CPU, RAM, IOPS, writes/s, series, and storage](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/)
2. [InfluxDB 1 OSS — InfluxQL cardinality commands: estimated and exact](https://docs.influxdata.com/influxdb/v1/query_language/spec/)
3. [InfluxDB 1 OSS — Configure InfluxDB: inmem, TSI, series limits, WAL, and TSM](https://docs.influxdata.com/influxdb/v1/administration/config/)
4. [InfluxDB 1 OSS — Line protocol and performance tips](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
5. [InfluxDB OSS v2 — Storage engine: WAL, cache, TSM, TSI, and compaction](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/)
6. [InfluxDB OSS v2 — FAQ: series cardinality and memory](https://docs.influxdata.com/influxdb/v2/reference/faq/)
7. [Flux — influxdb.cardinality()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/cardinality/)
8. [InfluxDB 3 Core — Schema design: tags, fields, wide/sparse schemas](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
9. [InfluxDB 3 Core — Database, table, and column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/)
10. [InfluxDB 3 Core — Storage engine and Parquet durability](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/)
11. [InfluxDB 3 Core — Optimize writes: batch, tag order, precision, and gzip](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/)

*Hardware sizing and inmem limits in this lesson apply to InfluxDB 1 OSS; they are not defaults for all managed editions or InfluxDB 3. The limits of 500 columns/table, 2,000 tables, and 10,000 lines/10 MB batches reflect current InfluxDB 3 Core documentation. Bpp in the examples is an assumed benchmark measurement, not a fixed compression ratio. This lesson has not yet undergone STEP 6 NEW technical Content QA.*
