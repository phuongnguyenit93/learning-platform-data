# Cardinality in InfluxDB 3 and the Real Cost of Schema, Data, and Queries

> **Chapter:** Schema Design  
> **Scope:** InfluxDB for metrics, sensors, and events: designing tags, fields, timestamps, and tables for stable operations while understanding real costs of ingestion, storage, queries, and Cloud services.  
> **Version note:** This lesson focuses on **InfluxDB 3 Core/Enterprise**, with comparisons to TSM-based InfluxDB 1/2 and certain Cloud offerings. Limits and pricing depend on **product, version, service plan, and time**; always confirm target documentation before deployment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **tag-value cardinality**, **series cardinality**, **point/row** count, **table** count, **column** count, and **Parquet file** count; avoid lumping all metrics into a vague "too much data" concept.
2. Explain why high-value-count tags caused resource pressure in InfluxDB 1/2 (TSM), and why **InfluxDB 3 supports high-cardinality tags** without all schemas costing the same.
3. Design measurements/tables, tags, and fields suited to queries; avoid **wide schemas**, **sparse schemas**, overly complex primary keys, and dynamic table/field key creation.
4. Estimate daily write points, line protocol traffic, stored volume, object storage costs, dashboard query counts, and returned data volume.
5. Write SQL queries on InfluxDB 3 to inspect tag combinations, row counts, and active devices; avoid confusing a tag-value distinct count with system-wide series cardinality.
6. Propose operational practices: batching, retention, timestamp standardization, Telegraf, downsampling, and budget tracking on realistic workloads.

**Core message:** In InfluxDB 3, the useful question is no longer merely "how many series exist?", but **"how is data organized, how much is written per second, how long is it retained, and how much data must queries scan?"**

## 2. What Is Cardinality Really?

Suppose a factory has 10,000 sensors; each sensor reports temperature and humidity every 30 seconds. An InfluxDB 3 point might look like:

~~~text
sensor_metrics,region=vn,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000
~~~

| Metric | Example | How to Interpret |
|---|---|---|
| **Tag key** | `region`, `site`, `device_id` | Dimension name describing source/group |
| **Tag value cardinality** | `COUNT(DISTINCT device_id) = 10,000` | Number of distinct values for **one tag** within the query scope |
| **Tag-set cardinality** | 10,000 `(region, site, device_id)` combinations | Number of tag tuples that actually occur; if each device belongs to one site, do not multiply by site count |
| **Series cardinality** | Depends on engine/documentation definition | Logical series distinguished by table/measurement and tag combination; TSM also counts by field key in some tools/docs |
| **Point/row count** | 28.8 million rows/day | Observations over time; grows with sampling frequency |
| **Field count** | 2 field keys (`temperature_c`, `humidity_pct`) | Number of measurement types/columns, not the count of field **values** |
| **Table count** | 1 table `sensor_metrics` | Number of independent data groups |
| **File count** | Changes during writes, flushes, and compaction | Number of Parquet/WAL/metadata objects; not directly derived from series count |

### 2.1. Series, Tag Sets, and Primary Keys

In **InfluxDB 3**, each row in a table has a **logical primary key** consisting of `timestamp + tag set`. Field values are payload attached to that point; adding another field in the same point does not create a new tag set. InfluxDB 3 documentation uses a database → table → tags/fields/time model, where line protocol's measurement becomes a table when queried.

~~~text
table: sensor_metrics
time:  2025-01-01T00:00:00Z
tags:  region=vn, site=hcm, device_id=s17
fields:
  temperature_c=28.6
  humidity_pct=61.5
~~~

This is **one row containing two field values**. Sending two points with the same table, tag set, and timestamp where each carries only one field allows the engine to merge field sets; that path incurs extra overhead and **provides no "last-write-wins" upsert guarantee when both write the same field** in InfluxDB 3.

**Beware of v1/v2 terminology:** InfluxDB 1/2 docs sometimes use "series key" for measurement + tag set, and elsewhere count "series cardinality" including field keys or scoped to bucket/database. When comparing figures from TSM to v3, state the **exact definition and counting scope**; never compare numbers from two tools without normalizing denominators.

### 2.2. Do Not Mechanically Multiply Tag Value Counts

Suppose:

- 2 regions (`region`), 20 sites (`site`), 10,000 devices (`device_id`).
- Each `device_id` belongs to **one** site and one region.

Actual tag sets are only around **10,000**, not `2 × 20 × 10,000 = 400,000`. The product of individual cardinalities is only an **upper bound when dimensions are independent and all combinations exist**.

If you add a `mode` tag with three states and every device visits all three over time, tag-set cardinality approaches **30,000**. If `mode` changes rapidly and is mainly used for alerting, consider storing it as a string/boolean field to keep state out of point identity. In v3, that choice hinges mostly on **queries, key structure, and measured cost** rather than a ban on high-cardinality tags.

## 3. Major Differences Between InfluxDB 1/2 and InfluxDB 3

| Aspect | InfluxDB 1.x / OSS 2.x (TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|
| Data access structure | Index heavily relies on measurement/tag/series | Columnar engine using Arrow, DataFusion, Parquet, and object storage |
| High-cardinality tags | Can inflate index/RAM and degrade read/write speed | **Designed to support very large numbers of tag values/series**; no TSM-style cardinality cap |
| Design focus | Prevent series/index explosion, pick queried tags | Design tables/columns/tag sets around queries, avoid wide/sparse tables, control data and file counts |
| Point key | Measurement + tag set + timestamp; stored/queried per field | Table + tag set + timestamp; tags are columns in the logical primary key |
| Common query languages | v1 InfluxQL; v2 Flux, InfluxQL compatibility | SQL and InfluxQL; **no native Flux** |
| Historical data | Capability depends on TSM/shards and hardware | Core optimizes short-window queries; Enterprise/Cloud offer mechanisms for longer history |

According to [InfluxDB 3 Core schema best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/), the engine is built for massive tag-value/series cardinality, and tag-value cardinality is no longer the primary driver of performance degradation as in TSM. That statement does **not** mean:

- A table can have unlimited **columns**, unlimited **tables**, or zero RAM.
- Writing 1 billion points/day costs the same as 1 million points/day.
- 100 tags per point have the same sorting/write cost and primary-key complexity as 3 tags.
- Every `SELECT *` scanning full history is fast.
- Self-hosted Core, Enterprise, and all Cloud plans share the same quotas, APIs, and pricing.

**The right mental model:** The number of **distinct values of a tag** is no longer a TSM-style architectural bottleneck, but **total bytes, ingest rate, column count, sparsity, file objects, query range, RAM/CPU, and Cloud bills** remain very real.

## 4. Choosing Tags and Fields Around Query Workloads

### 4.1. Lean Schema for Sensors

~~~text
sensor_metrics,region=vn,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5,battery_mv=3300i 1735689600000000000
sensor_metrics,region=vn,site=hcm,device_id=s18 temperature_c=29.3,humidity_pct=58.7,battery_mv=3295i 1735689600000000000
~~~

- `region`, `site`, and `device_id` act as **tags** because queries routinely filter/group on them.
- `temperature_c` and `humidity_pct` are **float fields** as measured values; `battery_mv` is an integer because millivolts fit whole numbers.
- Timestamp is a UTC instant, `ns` in the example. For data sampled only every 30 seconds, a coarser precision works if supported by API/client; keep units consistent per request.
- Every device emits the **same tag and field set** so rows stay uniform and easy to query.

The count of `device_id` values can be huge and still make a sensible tag in v3 when primary queries are "real-time view of device s17" or "compare device groups by site." **There is no mechanical rule "UUIDs must be fields"** in InfluxDB 3; decide based on identity purpose and query patterns.

### 4.2. What About Adding `request_id` or `event_id`?

~~~text
service_events,service=orders,region=apac,request_id=9f8c2d status_code=500i,duration_ms=783.2 1735689600000000000
~~~

In v3, a high-cardinality `request_id` is **not automatically a schema error**. Still, ask:

1. Do you truly need to filter events by `request_id` **inside InfluxDB**? If yes, a tag supports targeted attribute queries.
2. How long must full per-request data live? Event logs with huge payloads and massive request volumes often fit better in a log store/trace store, sending only aggregated metrics to InfluxDB.
3. Does `request_id` bloat the primary key and hurt compression? Have you measured ingest and scan overhead?
4. If you only need error counts by service/site, omit the ID from time-series metrics and keep IDs in a specialized event store.

**The right decision depends on query workload**, not on an older engine's rule of thumb that "low-distinct tags are good, high-distinct tags are bad."

### 4.3. Avoid Encoding Data in Table or Column Names

Designs to avoid:

~~~text
# NOT recommended: opening a table/measurement per device
sensor_s17,site=hcm temperature_c=28.6
sensor_s18,site=hcm temperature_c=29.3

# NOT recommended: turning each value or device into a field key
sensor_metrics,site=hcm temperature_s17=28.6,temperature_s18=29.3
~~~

These turn **device/value count** into **table or column count**, causing wide schemas, excessive managed files, dynamic query generation, or hitting product column/table caps. Instead:

~~~text
# One table for the same observation type; device_id is a tag value
sensor_metrics,site=hcm,device_id=s17 temperature_c=28.6
sensor_metrics,site=hcm,device_id=s18 temperature_c=29.3
~~~

### 4.4. Avoid Cramming Multiple Attributes into One Tag

~~~text
# Hard to filter; requires LIKE or regex
sensor_metrics,identity=vn-hcm-s17 temperature_c=28.6

# Easy to filter by site or device
sensor_metrics,region=vn,site=hcm,device_id=s17 temperature_c=28.6
~~~

Concatenated tags force queries like `WHERE identity LIKE '%-hcm-%'`, which are hard to optimize. Split dimensions allow exact filtering on `site='hcm'` and `device_id='s17'`. Still avoid creating excessive tag keys unnecessarily: every key widens the primary key/schema.

## 5. How InfluxDB 3 Pays Costs for Schema Structure

### 5.1. Long Primary Keys from Too Many Tags

InfluxData documentation notes that a v3 row's primary key includes `timestamp + tag set`. When a table has many tags, sorting across many key components becomes more complex. This can raise sort/ingest resource usage even when each tag has only a few values.

Two pipelines with the same 10,000 devices and 30 million rows/day:

| Design | Tag Keys | Notes |
|---|---:|---|
| `site, device_id` | 2 | Compact key supporting two common queries |
| `site, device_id, firmware, sensor_model` | 4 | Reasonable if frequently filtering/grouping by model and firmware |
| All 40 device config attributes as tags | 40 | Wide key and row; most attributes belong in device metadata |

There is no magic rule like "5 tags is always fine, 6 is bad." Measure write latency, CPU, RAM, and data object size for **your** workload.

### 5.2. Tag Order on First Write

Per current documentation for **InfluxDB 3 Core/Enterprise**, **the first write to a table** determines physical column order, affecting subsequent filtering/querying. Place tags commonly used in `WHERE` before rarely queried tags.

For example, if users mostly query by site then device:

~~~text
sensor_metrics,site=hcm,device_id=s17,firmware=v4 temperature_c=28.6
~~~

Explicitly **test your input serializer**: clients/agents may normalize or reorder tags, so do not rely solely on how you wrote an example in docs to guarantee storage layout. Once a table has a schema, changing tag order in later writes **does not guarantee** changing the established physical order.

### 5.3. Wide Schema: High Column Count

~~~text
# Avoid turning 1,000 distinct metric names into 1,000 field keys
# of a single table just because all belong to "server_metrics".
server_metrics,host=web01 cpu_pct=70.2,memory_pct=81.6,...
~~~

In InfluxDB 3, a table's column count equals **`time + tag keys + field keys`**. Excessive columns cause:

- Higher ingest/persistence and metadata overhead.
- Complex keys if most columns are tags.
- `SELECT *` queries reading unnecessary columns and returning huge payloads.
- Rarely populated columns creating a **sparse schema** and wasting resources.

The [Core database/table/column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) documentation states **500 columns/table**, including the `time` column, for the documented Core release at the time of writing. This is a **hard product/version limit**, not a target to "fill up to 499 tags/fields." A healthy schema is usually much smaller.

### 5.4. Sparse Schema: Lots of Empty (`NULL`) Cells

Suppose a temperature sensor feed and an order application feed are dumped into the same `telemetry` table:

| time | device_id | site | temperature_c | humidity_pct | order_id | order_total |
|---|---|---|---:|---:|---|---:|
| 10:00:00 | s17 | hcm | 28.6 | 61.5 | NULL | NULL |
| 10:00:01 | NULL | NULL | NULL | NULL | o987 | 58.2 |
| 10:00:30 | s17 | hcm | 28.9 | 61.3 | NULL | NULL |

Most columns **do not apply** to many rows. This complicates governance and `NULL` handling, aside from mixing unrelated business domains. Split them into `sensor_metrics` and `order_events` with homogeneous schemas.

**Another source of sparsity:** the same sensor emits temperature at `10:00:00` and humidity at `10:00:01` instead of sending them together at measurement time. Two timestamps produce two rows, each missing one field. If they were truly measured at the same instant, merge fields **into one point with the same timestamp** before ingest. If they were actually measured one second apart, **do not fake identical timestamps** just to make the table look tidy; accept separate cadence tables or sparsity if queries require both together at acceptable cost.

### 5.5. Too Many Tables: Split at the Right Granularity

Splitting independent groups into separate tables helps the query engine prune down to relevant Parquet files; **however**, each table also increases file count and object-storage `PUT` operations during persistence. On object-storage backends billed per operation, creating a table per device can generate significant request costs and metadata overhead.

**Balanced approach:**

- One table per structurally similar metric group, e.g., `sensor_metrics`, `gateway_metrics`, `host_metrics`.
- Separate tables for fundamentally different event shapes, e.g., `alarm_events`.
- Do not create thousands of tables per `device_id`, `user_id`, or `request_id`.
- Evaluate Parquet file sizes, `PUT/GET/LIST` counts, and query latency after splitting.

## 6. Which v3 Products Enforce Which Schema Limits?

**There is no single set of limits across all of "InfluxDB 3."** Official published examples (always verify for your exact version and plan):

| Product | Databases / Buckets | Tables | Columns |
|---|---|---|---|
| **InfluxDB 3 Core** | Up to **5 databases** | Up to **2,000 tables across all databases** | Up to **500 columns/table**, including `time` |
| **InfluxDB Cloud Serverless** | Buckets depend on plan/quota | **500 tables/database** per storage-level limit | **200 columns/table** |
| **InfluxDB 3 Enterprise / Cloud Dedicated / 3 Cloud** | Per specific edition, license, config, and quota | Per product documentation | Per product documentation |

Sources: [Core limits](https://docs.influxdata.com/influxdb3/core/admin/databases/), [Cloud Serverless limits](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).

**Do not confuse:** "InfluxDB 3 supports infinite tag-value cardinality" describes **tag/series cardinality**, not unlimited columns or tables—nor does it guarantee performance independent of ingest/query volume.

A schema with **180 field keys + 21 tag keys + time = 202 columns** fits under Core's 500 limit yet **exceeds** Cloud Serverless's 200 limit. Before migrating to Cloud, check your schema against target quotas prior to moving data.

## 7. Write Cost: Point Rate and Payload Are the Big Variables

For an IoT system, daily point volume is estimated by:

\[
\text{points/day}
= N_{\text{device}}\times
\frac{86400}{\text{sampling interval (seconds)}}
\times \text{points per sample}.
\]

With **10,000 devices**, each sending **one point with two fields** every **30 seconds**:

| Metric | Calculation | Value |
|---|---|---:|
| Samples/device/day | `86,400 / 30` | 2,880 |
| Total points/day | `10,000 × 2,880` | **28,800,000** |
| Field observations/day | `28.8M × 2` | **57,600,000** |
| Total points/30 days | `28.8M × 30` | **864,000,000** |
| Raw payload estimate at 160 bytes/point | `28.8M × 160 B` | **4.608 GB/day** |
| Equivalent raw payload over 30 days | `4.608 × 30` | **138.24 GB/30 days** |

**160 B/point is only an illustrative assumption**, not an InfluxDB constant. Sample real line protocol lines (including measurement, tags, fields, timestamp, newline), measure average **uncompressed** bytes, and recalculate. Network size with gzip, compressed Parquet size, and total object storage footprint **are not equal**; do not forecast bills from raw payload without real measured ratios, replicas, WAL, and metadata.

### 7.1. Three Variations with the Same Device Count

| Variation | Cardinality | Points/Day | Typical Impact |
|---|---|---|---|
| 10,000 devices, sampled every 30s | ~10,000 tag sets if tags stable | 28.8 million | Baseline |
| Same 10,000 devices, sampled every 5s | ~10,000 tag sets | **172.8 million** | 6× write volume without growing tag sets |
| Same 10,000 devices, 30s, 6 fields/point | ~10,000 tag sets | **28.8 million** | Same row count, higher payload, column count, and compute |
| New `event_id` tag per point at 30s | Up to 28.8 million tag sets/day | 28.8 million | Steep cardinality rise; real cost still depends on payload, sorting, queries, and compressibility |

Hence, **high series count is not always costlier than a low-series workload writing 100× faster**. In practice, measure **both**.

### 7.2. Batch Writes to Avoid Request Overhead

InfluxDB 3 Core docs recommend batching writes, citing a reference point of **10,000 lines of line protocol or 10 MB per batch, whichever comes first**. That is a starting point for benchmarking, not an optimal guarantee for every network or configuration. Batching cuts HTTP overhead, though you must balance batch size, latency, retries/backpressure, and schema validation.

~~~text
# One HTTP request can contain multiple line protocol lines,
# separated by newlines.
sensor_metrics,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5
sensor_metrics,site=hcm,device_id=s18 temperature_c=28.9,humidity_pct=62.1
sensor_metrics,site=hn,device_id=s19 temperature_c=27.8,humidity_pct=65.0
~~~

Further optimizations: gzip to cut transport bytes, the **coarsest timestamp precision** meeting requirements, NTP sync, consistent field types to avoid rejected writes, and duplicate/replay control. For retransmitted data, preserve **event timestamp**; never stamp historical points with `now()` just to avoid collisions.

## 8. Storage Cost: Retention, Parquet, WAL, Object Store

InfluxDB 3 uses columnar/Parquet storage and in-memory buffers for recent data, alongside a WAL and metadata files. Actual footprint depends on data-type distribution, tag repetition, compression, partition/file layout, table count, and snapshot/compaction frequency.

### 8.1. An Estimation Table with Explicit Assumptions

Suppose the workload above has **4.608 GB/day** raw payload. To illustrate **plausible order-of-magnitude numbers**, assume a test system exhibits a **Parquet/raw payload ratio = 0.20** (20%) while ignoring WAL/metadata/backups:

| Retention | Equivalent Raw Payload | Estimated Parquet Size at 0.20 Ratio |
|---|---:|---:|
| 7 days | 32.256 GB | **6.4512 GB** |
| 30 days | 138.24 GB | **27.648 GB** |
| 90 days | 414.72 GB | **82.944 GB** |

**This is an illustrative math model, not a compression ratio guaranteed by InfluxData.** Data with random strings, long IDs, or very sparse schemas can yield vastly different ratios. Measure **actual storage after a full retention/compaction cycle** and add WAL, catalog, cache, backups, HA/replication, and staging copies.

### 8.2. Retention Is Not Query Limit

Retention defines **how long data is kept**. It does not guarantee a single query can scan that entire span.

**InfluxDB 3 Core** is designed primarily for short time-window queries; current query docs describe a default file/query limit window of **roughly 72 hours**, even for older data. Data can be retained 30 or 365 days, yet overly wide queries may hit limits. **InfluxDB 3 Enterprise** and long-history tiers provide different mechanisms; check the specific service, configuration, and plan.

For monthly/quarterly reporting, you can:

1. Select an edition suited for long historical queries.
2. Build **downsample/rollup** pipelines at suitable intervals (5m, 1h, daily) and manage separate retention for raw vs. aggregates.
3. Ensure rollups retain sufficient statistics: e.g., **SUM and COUNT** for weighted means rather than simply averaging daily means when sample counts differ.

### 8.3. Multi-Table Costs on Object Storage

For example, 1,000 devices → 1,000 separate tables; each table flushes into small files. Each persist cycle can generate many object `PUT`s, increasing request overhead, metadata, listing, and file count. Moving to **one table with a shared schema and a `device_id` tag** reduces table count and simplifies queries; actual savings depend on file layout and workload fragmentation.

For object storage, analyze at least **GB-month capacity**, **PUT/GET/LIST operations**, **egress/read bytes**, **data lifecycle**, **backups, and replication**. Never look only at "$/GB" pricing to estimate storage bills.

## 9. Query Cost: Query Count, Scan Volume, and Data Out

A query like:

~~~sql
SELECT temperature_c
FROM sensor_metrics
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC
LIMIT 100;
~~~

is typically far narrower than:

~~~sql
SELECT *
FROM sensor_metrics
WHERE time >= now() - INTERVAL '90 days';
~~~

**Why?** The first filters by specific **time + tags**, selects only needed columns, and caps returned rows. The second spans many partitions/files, reads all columns, and can return huge row counts; on Core it may also exceed query-range/file limits.

### 9.1. Factors Driving Query Cost

| Factor | Mechanism |
|---|---|
| Time window | Longer windows can read more partitions/Parquet files |
| Tag filters | Select targeted data and prune irrelevant files; actual pruning depends on layout |
| Selected columns | `SELECT *` increases bytes processed and returned |
| Returned rows | Increases network/data out, rendering time, and transfer cost |
| Aggregates/windows/joins | Increases compute, memory, and potential sorting |
| Execution frequency | Dashboard refreshes, alerts, exports/API clients all add load |
| Caching | Can avoid redundant reads, though not every query tier is free of charges |

In **Cloud Serverless usage-based** pricing, documentation bills across **Data In (MB), Storage (GB-hour), Query count, and Data Out (GB)**. **Data Out is the returned result payload**, not the internal bytes scanned by the query engine. Even when bytes scanned is not listed as a separate billing vector in that table, it still impacts latency, resources, and query limits. **Other Cloud products use different pricing models.**

### 9.2. Dashboards Can Generate Massive Query Counts

Suppose a dashboard has **10 panels**, viewed continuously by **20 people** for **8 hours per day**, with each panel running **one query every 60 seconds**:

\[
Q_{\text{day}}
= 10\times20\times\frac{8\times3600}{60}
= \mathbf{96,000\ queries/day}.
\]

Over 30 days, that equals **2,880,000 query operations** without caching, shared results, idle pausing, batching, or other optimizations. This is only an **estimate of query executions**, not a claim that every service bills them identically.

To control this:

- Set refresh rates to match real needs (5s, 30s, 1m, 5m…) and pause dashboards with no active viewers.
- Query exact time windows, limit rows and columns, and aggregate server-side instead of returning all raw points to plot.
- Use rollups/materialized summaries for long historical dashboards.
- Measure `p50/p95/p99` latency, data out, files/partitions read, and query count by user/app group.
- Audit **alert queries, scheduled jobs, BI reports, and API exports**, not just dashboards.

## 10. A Budget Model for Schema Decisions

Do not hardcode a fixed Cloud price into architecture docs and apply it to every region/plan. Build a **parameterized** model tied to your active rate card/bill:

| Variable | How Measured | Unit |
|---|---|---|
| `D_in` | Total normalized uncompressed line protocol / contract billing unit | MB/month |
| `S_hour` | Time-integrated stored volume (average volume × hours) | GB-hour/month |
| `N_q` | Billable query operations | Queries/month |
| `D_out` | Total result bytes returned via API | GB/month |
| `P_put` | Object PUT/list operations, if self-managing object store | Operations/month |
| `C_compute` | VMs/CPU/RAM/IO and operational labor if self-hosted | Per infra |

For **Cloud Serverless usage-based**, a rough monthly cost model:

\[
C_{\text{monthly}}
\approx D_{\text{in}}\cdot r_{\text{in}}
+ S_{\text{hour}}\cdot r_{\text{storage}}
+ N_q\cdot r_q
+ D_{\text{out}}\cdot r_{\text{out}}.
\]

Here `r_*` are unit rates for your **current plan/region/contract**, excluding credits, discounts, taxes, and out-of-model charges. Never extrapolate Cloud Serverless pricing to Enterprise, Cloud Dedicated, or InfluxDB 3 Cloud.

For **self-hosted Core**, even with zero Core license fee, total cost includes **vCPU, RAM, SSD, object storage, bandwidth, backups, operations, alerting, and incident response**. Running a single node does not automatically provide HA/SLAs comparable to a managed service.

### 10.1. Metrics for Comparing Two Schemas

Suppose comparing two options:

- **A:** One table `sensor_metrics`, 3 tags, 3 fields, 30s/point.
- **B:** Multiple tables by sensor type/model, each with 2 tags, 3 fields, also 30s/point.

Hold **data, retention, query set, and infrastructure constant**; measure:

| Metric | A | B |
|---|---|---|
| Accepted points/s | From benchmark | From benchmark |
| Line protocol bytes/day | Measured | Measured |
| Parquet/WAL bytes + file count | Measured | Measured |
| Object `PUT/GET` operations | Measured | Measured |
| Query p50/p95/p99 latency | Same time range | Same time range |
| Ingest & query CPU/RSS/IO | Measured | Measured |
| Scanned rows/columns and data out | Measured if tools/plan expose | Measured |
| Dashboard workload query count | Measured | Measured |
| Schema evolution & governance | Evaluated | Evaluated |

**Selection conclusions are only valid after benchmarking** on production-like data. An option fast for per-device lookups can cost more for site-wide reports; weight by actual query mix.

## 11. Lab: Measuring Tag Cardinality and Row Counts with InfluxDB 3 Core SQL

> **Environment:** An **InfluxDB 3 Core** instance running at `http://127.0.0.1:8181`; `influxdb3` CLI and a valid admin token configured, e.g., via `INFLUXDB3_AUTH_TOKEN`. Do not run on a production database. Queries use **SQL**, not Flux. On Enterprise/Cloud, adjust host, token, and database-creation steps per product documentation.

### Step 1 — Create the Lab Database

~~~bash
influxdb3 create database cardinality_lab
~~~

### Step 2 — Write Four Points with Current Timestamps

Omit timestamps so the server assigns ingestion time for the lab, allowing `now() - INTERVAL '1 hour'` to find them immediately after writing:

~~~bash
influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hcm,device_id=s17,model=m1 temperature_c=28.6,humidity_pct=61.5'

influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hcm,device_id=s18,model=m1 temperature_c=29.3,humidity_pct=60.2'

influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hn,device_id=s19,model=m2 temperature_c=26.9,humidity_pct=65.4'

influxdb3 write --database cardinality_lab \
  'sensor_metrics,site=hcm,device_id=s17,model=m1 temperature_c=28.9,humidity_pct=61.0'
~~~

**Expected:** 4 rows, 3 `device_id` values, 2 `site` values, and 3 `(site,device_id,model)` combinations across the lab dataset.

### Step 3 — Count Rows and Tag Values in 1 Hour

~~~bash
influxdb3 query --database cardinality_lab \
  "SELECT
     COUNT(*) AS rows_1h,
     COUNT(DISTINCT device_id) AS devices_1h,
     COUNT(DISTINCT site) AS sites_1h
   FROM sensor_metrics
   WHERE time >= now() - INTERVAL '1 hour'"
~~~

With just those four lab points, expected output is `rows_1h = 4`, `devices_1h = 3`, and `sites_1h = 2`. **This does not automatically equal database-wide series count**; the query counts rows and tags appearing in **one table and time window**.

### Step 4 — Count Active Tag Combinations

~~~bash
influxdb3 query --database cardinality_lab \
  "SELECT COUNT(*) AS tag_combinations_1h
   FROM (
     SELECT DISTINCT site, device_id, model
     FROM sensor_metrics
     WHERE time >= now() - INTERVAL '1 hour'
   ) AS active_tags"
~~~

Expected result is **3**. This is the **number of tag-value combinations appearing in the 1-hour window**, not a full-lifetime series metadata query. On large datasets, `DISTINCT` still scans data—always include a time filter and avoid running it on rapid dashboard refresh.

### Step 5 — Realistic Dashboard Query

~~~bash
influxdb3 query --database cardinality_lab \
  "SELECT time, device_id, temperature_c, humidity_pct
   FROM sensor_metrics
   WHERE time >= now() - INTERVAL '1 hour'
     AND site = 'hcm'
     AND device_id = 's17'
   ORDER BY time DESC
   LIMIT 100"
~~~

This is a well-scoped query. In production, always bound the time range and select only required fields.

### Step 6 — Inspect Anti-Patterns on Paper

Compare against the following designs (**do not write to the lab**):

~~~text
# Table created per device ID: explodes table and Parquet object counts
sensor_s17,site=hcm temperature_c=28.6
sensor_s18,site=hcm temperature_c=29.3

# Columns created per measurement / per timestamp: wide schema explosion
sensor_metrics,site=hcm temperature_202501010000=28.6
sensor_metrics,site=hcm temperature_202501010030=28.9
~~~

Choose a stable field key `temperature_c`, put time in **timestamp**, and put device in a **tag**. Scaling to millions of devices via tag values for real devices is far cleaner than multiplying **tables/columns per device**.

## 12. Telegraf and Incoming Metric Schemas

A common pipeline is **Telegraf → InfluxDB 3 Core/Enterprise → SQL/Grafana/alerting**. Telegraf collects CPU, memory, MQTT/HTTP, and sensor metrics, yet input configurations can bloat schemas if tags and metric names are left unmanaged.

Minimal example for **Telegraf with `outputs.influxdb_v3`**, shipping host CPU metrics to the v3 lab database:

~~~toml
[agent]
  interval = "30s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldinclude = ["usage_user", "usage_system", "usage_idle"]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  database = "cardinality_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Store real tokens in environment/secret stores; never commit them. `fieldinclude` drops unneeded fields and trims payload; **it does not replace workload sizing**. Note that `inputs.cpu` produces measurement `cpu`, distinct from the lab's `sensor_metrics`.

**Prometheus via Telegraf note:** InfluxDB 3 docs warn that Prometheus `metric_version = 2` can pack many metric names as fields in a single table, creating a **wide/sparse** schema. For suitable Prometheus workloads, InfluxData recommends `metric_version = 1`. This is an **input parser/metric format** decision—test the exact plugin/version before rollout rather than merely swapping output config.

Additional Telegraf operational checks:

1. Which tags are truly needed for queries (`host`, `region`, `site`, `device_id`)? Does any tag or field accidentally hold a UUID generated per collection?
2. Are field keys generated dynamically from timestamps, ports, PIDs, or metric names?
3. Are disparate sources writing into the same table with mostly disjoint field sets?
4. Are points/s, payload bytes/s, and write failures monitored?
5. When buffered/retried data arrives late, are original timestamps and precision preserved?

## 13. Query Performance and Production Operations

### 13.1. Pre-Approval Schema Checklist

| Check | Question to Answer |
|---|---|
| Query-first | What do the top 5 queries filter on: time, site, device, region? |
| Keys | Any dynamic field/table names, tag/field name collisions, or packed metadata strings? |
| Tags | Do tags truly identify sources/groups? Is tags/point reasonable for the primary key? |
| Fields | Consistent value types and clear units? Any unnecessary sparse fields? |
| Ingest workload | Normal and peak points/s? Bytes/point, batch size, rejection rate? |
| Retention | How long is raw kept? Are rollups/aggregates built for long history? |
| Engine/edition | Core, Enterprise, or Serverless? Which database/table/column/query limits apply? |
| Storage | Parquet + WAL + metadata + backups; PUT/GET/egress and recovery capability? |
| Query | p95 latency, file count, bytes read, query count, data out? |
| Budget | Cost per plan/region, threshold alert owners, and growth forecast? |

### 13.2. Growth Formula to Track

Let `N_0` be initial devices, `g` monthly device growth rate, with fixed sampling interval per device:

\[
N_m = N_0 (1+g)^m
\]

\[
\text{points/month}_m
\approx N_m \times \frac{86400}{\Delta t}
\times \text{days in month}
\times \text{points/sample}.
\]

If 10,000 devices grow 10%/month at a 30s cadence, after 12 months device count reaches roughly **31,384** (`10,000 × 1.1^12`), and daily points increase nearly **3.14×**, even when **every device has only one tag set**. This is often a bigger budget driver than adding a few values to a `site` tag.

### 13.3. Alert on What Matters

- **Ingest:** HTTP rejected writes, `429`/throttling, schema conflicts, dropped points, WAL latency, disk space.
- **Query:** p95/p99 latency, OOM, timeouts, file/partition/query limits; monitor panels generating excessive queries.
- **Storage:** Parquet/WAL size, small file counts, compaction/retention, object-store requests/latency, backfills.
- **Schema:** table count, columns/table, new tag keys, sudden jumps in new combinations, null field density.
- **Cost:** Data In, Storage GB-hours, Query count, Data Out, egress, and license/VM/backup costs per product.

A sudden spike in tag-value cardinality can signal a bug (generating a new `request_id` per sample) or genuine device onboarding. **Correlate against point count, payload, and business meaning** before treating it as a performance incident.

## 14. Practical Scenarios and Self-Assessment Exercises

### Scenario A — 1 Million IoT Devices, Each with Its Own `device_id` Tag

"Does 1 million tag values mean we cannot use InfluxDB 3?"

**No such ban exists.** InfluxDB 3 supports very high cardinality. Evaluate **1 million × sampling rate × bytes/point**, retention, query workload, index/sorting, and the right edition. If 1 million devices send every 5 seconds, massive points/day can dwarf tag-value count as the primary challenge. Creating a table per device hits table limits much sooner.

### Scenario B — Dashboards Mainly View by `site`, Rarely by `device_id`

"Should we combine `site` and `device` into one `identity` tag?"

**Not just to cut tag keys.** `identity=vn-hcm-s17` complicates site queries, forcing `LIKE`/regex; keep `site` and `device_id` separate. Evaluate tag ordering on first write and benchmark performance.

### Scenario C — A 300-Column Table Moving from Core to Cloud Serverless

"Same v3 engine means direct migration works?"

**No.** Cloud Serverless enforces its own column limit; a 300-column schema fits Core's 500 limit yet exceeds Serverless's 200 limit per cited docs. Split tables sensibly, standardize fields, and check quotas and backfills before migrating.

### Scenario D — 50 Dashboard Panels Refreshing Continuously

"Will adding caching or cutting tag cardinality save more cost?"

**Insufficient data to conclude.** Estimate query count from panels × viewers × cadence, and measure data out and latency. Cutting refresh rates, limiting `SELECT`, or using rollups directly lowers query count and bytes; removing an unused tag may not address the bottleneck.

### Exercise 1 — Calculate Point Volume

There are 5,000 sensors, each emitting one point with 4 fields every 15 seconds. What are points/day and field observations/day?

**Answer:**

~~~text
samples_per_day_per_device = 86400 / 15 = 5760
points_per_day = 5000 * 5760 = 28,800,000
field_observations_per_day = 28,800,000 * 4 = 115,200,000
~~~

Do not jump to cardinality = 115.2 million: if each device has one fixed tag set, the table has only about 5,000 tag sets.

### Exercise 2 — Compare Schemas

Option X creates 10,000 tables for 10,000 devices; Option Y uses one `sensor_metrics` table with a `device_id` tag. When should X be rejected?

**Suggested answer:** Core has a total limit of 2,000 tables, so X exceeds it immediately. Even on editions with higher caps, file/`PUT` counts and managing 10,000 tables are detrimental. Y fits when all devices share a schema; if sensor types differ completely, split by **data type** rather than per ID.

### Exercise 3 — Explain a Wrong Cardinality Number

There are 1,000 devices across 20 sites, each device at one site. Someone calculates `20 × 1,000 = 20,000` series. What is wrong?

**Answer:** The two tags are not independent. Count **actual combinations** `(site, device_id)`; it may be only **1,000**, not 20,000. Use `SELECT DISTINCT site, device_id` within the target measurement scope.

### Exercise 4 — Pick the Optimization Lever

A workload has 10 low-cardinality tags, yet the table has 450 mostly-`NULL` columns; `SELECT *` takes many seconds. Is this "too high cardinality"?

**Answer:** Not necessarily. This points to a **wide/sparse schema** and a query reading too many columns. Split measurement types into homogeneous tables, select only needed columns, and measure latency/file layout before and after; reducing tag-value cardinality may not touch the root cause.

## 15. Conclusion and References

**Six principles to follow when designing for InfluxDB 3:**

1. **Count the right things:** tag values, tag sets, series, rows, fields, tables, and Parquet files are all distinct metrics.
2. **High-cardinality tags are no longer TSM's default index bottleneck**, yet bytes, ingest rate, primary keys, schema width/sparsity, queries, and quotas remain real constraints.
3. **Design for queries:** meaningful time ranges + tags, select only required columns, and never put IDs in table/field names.
4. **Keep schemas homogeneous:** avoid unneeded field/tag keys, enforce types, and co-locate quantities sharing a timestamp when appropriate.
5. **Estimate costs from measurements:** points/s, bytes/day, retention, Parquet/WAL/object operations, query count, and data out.
6. **Distinguish editions:** Core, Enterprise, and Cloud tiers each have distinct limits, APIs, and billing models.

### Official References

1. [InfluxDB 3 Core — Schema design, cardinality, primary keys, tag order, wide/sparse schemas](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
2. [InfluxDB 3 Core — Optimize batch writes, gzip, timestamp precision, and schema conflicts](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
3. [InfluxDB 3 Core — Database/table/column limits and table-count vs. object-store PUT trade-offs](https://docs.influxdata.com/influxdb3/core/admin/databases/).
4. [InfluxDB 3 Core — Query SQL/InfluxQL and query range limits](https://docs.influxdata.com/influxdb3/core/get-started/query/).
5. [InfluxDB 3 Core — Configuration and query file limits](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
6. [InfluxDB 3 Enterprise — Schema design](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/).
7. [InfluxDB Cloud Serverless — Limits & quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
8. [InfluxDB Cloud Serverless — Pricing vectors](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/pricing-plans/).
9. [InfluxDB OSS v2 — Data elements, series keys](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/) and [High-cardinality/TSM](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
10. [Telegraf — Configuration, inputs, outputs, and metric processing](https://docs.influxdata.com/telegraf/v1/configuration/).

**Key takeaway:** Do not optimize InfluxDB 3 merely by "reducing series count." A cost-effective schema has **lean structure, well-defined points, appropriate write rates, intentional retention, and purposeful queries**—validated through benchmarks and operational telemetry on your target deployment.
