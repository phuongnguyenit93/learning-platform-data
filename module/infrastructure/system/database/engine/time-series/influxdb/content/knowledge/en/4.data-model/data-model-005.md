# Series and how to count series per machine

> **Chapter:** Data Model. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson covers metrics, sensors, and events in InfluxDB. We analyze "per machine" by **emitting host/device** (`host`, `device`) and distinguish how series counts are observed in **InfluxDB 1.x/2.x (TSM/TSI)** versus **InfluxDB 3 Core (IOx)**. Throughout the examples, counts are explicitly labeled as *series keys*, *field-level metric streams*, or *points*, avoiding conflating these concepts.

A system has 1,000 hosts, each sampling CPU across eight cores and recording four fields every 10 seconds. Does it contain 8,000 series, 32,000 series, or millions of series? All three numbers can arise when counting different entities. Understanding **series** and **cardinality** helps estimate index cost, design tags, bound sensor data, and build accurate dashboards.

## 1. Learning objectives

After this lesson, you can:

1. Read line protocol and distinguish measurement/table, tag set, field set, timestamp, point, and series.
2. Calculate **series keys** per host, per measurement, and across a whole database/bucket.
3. Separately calculate **field-level metric streams** and explain why this count differs from series keys.
4. Identify when tag value counts can be multiplied and when you must count **actually occurring tag combinations**.
5. Write queries to inspect tag combinations in InfluxDB 3 Core; know the limits of InfluxQL and Flux commands across generations.
6. Estimate the operational impact of tag design, Telegraf, retention, and queries.

## 2. What is a series in the time-series data model?

### 2.1. A point and its identifying components

Consider a **line protocol** line:

~~~text
cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
~~~

| Component | Value | Meaning |
| --- | --- | --- |
| Measurement in InfluxDB 1/2; table in InfluxDB 3 | `cpu` | Data category name |
| Tags | `site=hcm`, `host=web01`, `core=cpu0` | Classification/source-identifying dimensions |
| Fields | `usage_user=12.0`, `usage_system=3.0` | Measured metric values |
| Timestamp | `1735689600000000000` | 2025-01-01 00:00:00 UTC when unit is ns |

A **point** has a measurement/table, tag set, field set, and timestamp. Writing another point at a different timestamp while keeping the same tag set adds a measurement to the same identified series.

In the **series key** model of TSM-based InfluxDB OSS, a key is defined by:

~~~text
series_key = measurement + entire tag_set
~~~

For the line above, the normalized series key can be written as:

~~~text
cpu | core=cpu0,host=web01,site=hcm
~~~

Swapping tag order in a record does not create a new tag combination. Distinguish **tag key** (`core`), **tag value** (`cpu0`), and **tag set** (the full set of `key=value` pairs). Changing `usage_user` from 12 to 20 does not change the tag set. Changing `core=cpu0` to `core=cpu1` creates a different key.

### 2.2. Why are there two ways to count "number of series"?

Some InfluxDB docs define **series key** as measurement + tag set; other glossary pages or per-field time-series views use measurement + tag set + field key. Flux in InfluxDB 2.x typically exposes `_field` and `_value` columns, presenting each field as its own data stream.

To avoid relying on a single tool's terminology, this lesson defines two explicit counts:

| Symbol | What is counted | Distinguishing key | Used for |
| --- | --- | --- | --- |
| **K — series keys** | Tag-based identifying combinations of a series | `(measurement/table, tag set)` | Analyzing tag combinations, legacy TSM/TSI index, controlling tag-set diversity |
| **F — field-level metric streams** | Value sequence of one field on one tag set | `(measurement/table, tag set, field key)` | Per-field metric curves, long-format/Flux data modeling, logical metric stream counts |

For example, a single `cpu` line carrying **two** fields `usage_user` and `usage_system` for the same `host/core/site` has **K = 1**, **F = 2**. Neither K nor F grows merely by adding more timestamps with the same columns. When stating "cardinality," always specify K or F, InfluxDB version, scope, and time window. Do not assume commands named `CARDINALITY` across different products return the same metric.

### 2.3. Distinguishing series, point, row, and field value

Suppose the same host sends two samples:

~~~text
cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,site=hcm,host=web01,core=cpu0 usage_user=14.0,usage_system=4.0 1735689660000000000
~~~

We count:

- **K = 1:** only one measurement + tag set.
- **F = 2:** two field keys in that tag set.
- **P = 2:** two points with two timestamps.
- **V = 4:** four field observations (each point carries two field values).

In InfluxDB 3 Core, fields typically appear as **columns** of a wide table; the two lines above become two rows with two measurement columns. A Flux query in InfluxDB 2 can return `_field/_value` data as multiple long-format rows. Result shape is not the series key count.

Timestamp participates in **point identity** in InfluxDB 3 Core (table + tag set + timestamp), but is not included in K. Counting each timestamp as a series actually counts points and causes cardinality to grow with sampling time.

## 3. Example: counting series per host

Suppose three hosts emit CPU metrics, each host has two cores, and each core measures two metrics:

~~~text
cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,site=hcm,host=web01,core=cpu1 usage_user=22.0,usage_system=4.0 1735689600000000000
cpu,site=hcm,host=web02,core=cpu0 usage_user=17.0,usage_system=3.5 1735689600000000000
cpu,site=hcm,host=web02,core=cpu1 usage_user=15.0,usage_system=2.1 1735689600000000000
cpu,site=hn,host=web03,core=cpu0 usage_user=13.0,usage_system=2.4 1735689600000000000
cpu,site=hn,host=web03,core=cpu1 usage_user=19.0,usage_system=3.9 1735689600000000000

# Add a new sample for web01/cpu0 after 60 seconds:
cpu,site=hcm,host=web01,core=cpu0 usage_user=14.0,usage_system=4.0 1735689660000000000
~~~

Lines starting with `#` are **explanatory comments**, not line protocol lines to send via API. Strip comments and blank lines when writing real data.

| host | site | Recorded `core` values | K (series keys) | F (field streams) | P (points) |
| --- | --- | --- | ---: | ---: | ---: |
| `web01` | `hcm` | `cpu0`, `cpu1` | 2 | 4 | 3 |
| `web02` | `hcm` | `cpu0`, `cpu1` | 2 | 4 | 2 |
| `web03` | `hn` | `cpu0`, `cpu1` | 2 | 4 | 2 |
| **Total** | | | **6** | **12** | **7** |

**Calculation:** There are three `(site,host)` pairs that actually occur: `(hcm,web01)`, `(hcm,web02)`, `(hn,web03)`. Each pairs with two `core` values. Thus **K = 3 × 2 = 6**. Each K has two recorded field keys, so **F = 6 × 2 = 12**. There are seven points, each with two fields, meaning **14 measured values**. A dashboard plotting both fields per core may draw 12 lines, even though only 6 tag-based series keys exist.

### 3.1. Which change increases which count?

| Scenario (retaining all previous data) | K after change | F after change | Why? |
| --- | ---: | ---: | --- |
| Write 1,000 more timestamps for `web01/cpu0` with same fields | 6 | 12 | Increases P, not tag sets/field keys |
| Change temperature or `usage_user` values in new samples | 6 | 12 | Field values do not identify series |
| Add field `usage_idle` across all 6 tag sets | 6 | 18 | Adds 1 field stream per K |
| Add `core=cpu2` for `web01` with 2 fields | 7 | 14 | One new tag set |
| `web02` moves from `site=hcm` to `site=dn`, continuing both cores | 8 | 16 | Two old tag sets remain alongside two new ones |
| Write each event with nearly unique `request_id` tag | Grows rapidly | Usually grows proportionally | Each new tag value creates another combination |

These figures assume each change is an **isolated single operation** starting from the original dataset, old data has not aged out of scope, and new fields were actually written.

## 4. Exact counting formula and the cardinality-product trap

### 4.1. Formula over actually occurring combinations

Let `m` be a measurement or table, `t(p)` be the **canonical tag set** of point `p`, and `fields(p)` be the set of field keys present in `p`:

~~~text
K(m) = number of distinct elements in { t(p) : p in m }

F(m) = number of distinct pairs (t(p), f)
       for p in m and f in fields(p)

K(scope) = sum of K(m) across measurements/tables in scope
F(scope) = sum of F(m) across measurements/tables in scope
~~~

A count is meaningful only when the scope is fixed: **database/retention policy** in 1.x; **bucket** in 2.x; **database** in InfluxDB 3; or a specific time window. Identical measurement names and tag sets in two separate databases must not be collapsed into one if summing storage cost across both.

### 4.2. Why you cannot blindly multiply all tag cardinalities

In the sample dataset:

~~~text
site: 2 values (hcm, hn)
host: 3 values (web01, web02, web03)
core: 2 values (cpu0, cpu1)
~~~

The naive product is `2 × 3 × 2 = 12`. Yet **true K is 6** because `site` depends on `host`: each host belongs to only one site in the existing dataset. There are **three** `(site,host)` pairs rather than all six theoretical combinations.

The product of per-tag cardinalities is **only an upper bound assuming every combination can occur**, not equal to actual series keys by default. Besides tag correlation, constraints come from machine type, sensor model, environment, or deployment region. Tags can also be absent on some points, making the *missing-tag* combination a distinct case.

### 4.3. The 1,000 hosts and 8 CPU cores problem

Assumptions:

- 1,000 distinct hosts, each belonging to exactly one site;
- 8 cores per host;
- 1 measurement `cpu`, 4 field keys populated on every `(host,core)` combination;
- every `(host,core)` combination has written at least once.

Then:

~~~text
K = 1,000 hosts × 8 cores = 8,000 series keys
F = 8,000 tag sets × 4 field keys = 32,000 field streams

If each tag set is sampled every 10 seconds for 1 hour:
P = 8,000 × 360 = 2,880,000 points
V = 2,880,000 × 4 = 11,520,000 field observations
~~~

These four numbers describe **four different entities**. Computing P assumes all 360 samples per combination in one hour with no dropped samples, duplicate-timestamp retries, or schedule drift. Adding 10,000 more sampling intervals under the same schema raises P dramatically without necessarily increasing K or F.


## 5. Counting series in each InfluxDB generation

Choosing a cardinality measurement tool depends on **version, engine, and API**, not just the name InfluxDB. Generations share core concepts while differing in storage layout and query capabilities.

| System | Data hierarchy | Core storage/indexing | Viewing and counting options | Caveats |
| --- | --- | --- | --- | --- |
| InfluxDB 1.x | Database, retention policy, measurement, tags, fields | **TSM** for values; TSI or in-memory index depending on config | InfluxQL `SHOW SERIES`, `SHOW SERIES CARDINALITY`, `SHOW SERIES EXACT CARDINALITY` | Large series counts strain index and memory; specify exact database/RP |
| InfluxDB 2.x OSS (TSM line) | Bucket, measurement, tags, fields | TSM/TSI | Flux `influxdb.cardinality()` or InfluxQL compatibility path if DBRP is configured | Distinguish bucket scope, count window, and predicate |
| InfluxDB 3 Core | Database, table, tags, fields, `time` | IOx engine, Apache Arrow, Parquet, and object store/caching | **SQL** with `SELECT DISTINCT` across all tag columns; InfluxQL for some series queries | Lacks the exact same legacy InfluxQL metaqueries as 1.x; Core bounds query window width |

### 5.1. 1.x/2.x TSM/TSI: cost of creating many series

In TSM-based InfluxDB systems, distinct measurement + tag combinations must be tracked and indexed. Putting nearly unique `request_id` or `session_id` values into a tag on every request makes series keys scale with request volume. Over long retention windows, high series counts impact RAM, index size, and startup/query times. TSI moves index structures to disk to reduce RAM pressure compared to pure in-memory indexing, but does not make cardinality zero-cost.

One crucial separation: **retention** governs what data remains stored; cardinality over currently retained points and cardinality over a bounded time window need not match. In InfluxDB 1.x, measuring across multiple retention policies or shards can mean something different from measuring one measurement in a specific RP.

### 5.2. InfluxDB 3 Core: same logical model, different physical engine

InfluxDB 3 Core still uses **table + tag set + time** for point identity, but the IOx engine runs on Arrow/Parquet instead of legacy TSM/TSI. Handling of high-cardinality tags is substantially improved; therefore **do not transfer InfluxDB 1.x thresholds and RAM projections verbatim onto InfluxDB 3 Core**.

Still, cardinality is not the only resource constraint. You must monitor column count, table width, sparse `NULL` columns, batch sizes, filter times, and Parquet scan volume. Never turn every request into a **new field key**: that produces an unmanageably wide schema. Whether an identifier like `request_id` belongs in a tag or field should be weighed against query requirements and real cost on your target edition, rather than blindly obeying a single rule like "all high-cardinality IDs must be fields" or "all IDs are tags."

### 5.3. Why you cannot swap a legacy metadata command for an identical name

InfluxQL 1.x provides `SHOW SERIES CARDINALITY` and `SHOW SERIES EXACT CARDINALITY`. **InfluxDB 3 Core does not support the full set of legacy InfluxQL metaqueries**, including those cardinality commands in its feature support matrix. SQL `DISTINCT` over a Core table returns the **tag combinations observed within the queried data scope**, not necessarily the entire historical series index that once existed in a TSM deployment.

This leads to a clear operational reporting convention:

~~~text
Metric: Observed CPU series keys
Product: InfluxDB 3 Core
Database: cardinality_lab
Table: cpu
Window: [2025-01-01T00:00:00Z, 2025-01-02T00:00:00Z)
Identity: DISTINCT(site,host,core)
Value: 6
~~~

Without **Identity** or **Window**, two "series count" reports cannot be reliably compared.

## 6. Hands-on on InfluxDB 3 Core: computing K and F with SQL

This lab uses **InfluxDB 3 Core** running at `http://localhost:8181`, with `curl` and the `influxdb3` CLI available, and a valid token in `INFLUX_TOKEN`. Sample timestamps use **2025-01-01** so counts can be verified independently of when you run the lab. Core limits a single query window to roughly **72 hours**, so we query a **24-hour** window even though the data is historical. This query-span limit is **not** a 72-hour retention limit.

### Step 1: create a test database

~~~bash
influxdb3 create database \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  cardinality_lab
~~~

In Core, databases and tables (implicit schema) are managed via the corresponding CLI and API; table `cpu` is created automatically on the first line protocol write. **Do not** recreate a shared environment's database if the name already exists; if `cardinality_lab` holds other data, pick another test name and update `db` and `--database` consistently.

### Step 2: write seven sample points

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=cardinality_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'cpu,site=hcm,host=web01,core=cpu0 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,site=hcm,host=web01,core=cpu1 usage_user=22.0,usage_system=4.0 1735689600000000000
cpu,site=hcm,host=web02,core=cpu0 usage_user=17.0,usage_system=3.5 1735689600000000000
cpu,site=hcm,host=web02,core=cpu1 usage_user=15.0,usage_system=2.1 1735689600000000000
cpu,site=hn,host=web03,core=cpu0 usage_user=13.0,usage_system=2.4 1735689600000000000
cpu,site=hn,host=web03,core=cpu1 usage_user=19.0,usage_system=3.9 1735689600000000000
cpu,site=hcm,host=web01,core=cpu0 usage_user=14.0,usage_system=4.0 1735689660000000000'
~~~

All timestamps here are **nanoseconds**, declared explicitly with `precision=nanosecond`. If `precision` is omitted, the InfluxDB 3 v3 API can auto-detect; in lessons, always specify the unit explicitly to avoid relying on inference. Writing into an empty database creates table `cpu` with 7 rows and columns `time`, `site`, `host`, `core`, `usage_user`, and `usage_system`.

### Step 3: compute K per host

~~~sql
SELECT
  host,
  COUNT(*) AS series_keys
FROM (
  SELECT DISTINCT site, host, core
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time <  '2025-01-02T00:00:00Z'
) AS observed_series
GROUP BY host
ORDER BY host;
~~~

Expected output:

| host | series_keys |
| --- | ---: |
| `web01` | 2 |
| `web02` | 2 |
| `web03` | 2 |

`SELECT DISTINCT site,host,core` deduplicates repeated tag combinations across timestamps. The outer `COUNT(*)` counts **tag sets after DISTINCT**, yielding the exact K per host. If the table gains another tag key such as `region` or `service`, you must include it in the `DISTINCT` column list to count the **full tag set**; omitting a tag undercounts series keys.

You can invoke this query via CLI (SQL is the default query language):

~~~bash
influxdb3 query \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database cardinality_lab \
  "SELECT host, COUNT(*) AS series_keys
   FROM (
     SELECT DISTINCT site,host,core
     FROM cpu
     WHERE time >= '2025-01-01T00:00:00Z'
       AND time < '2025-01-02T00:00:00Z'
   ) AS s
   GROUP BY host ORDER BY host"
~~~

### Step 4: compute total K, compare against P and host count

~~~sql
-- K: distinct tag sets in table cpu
SELECT COUNT(*) AS series_keys
FROM (
  SELECT DISTINCT site, host, core
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time < '2025-01-02T00:00:00Z'
) AS s;

-- P: points/rows in the window
SELECT COUNT(*) AS points
FROM cpu
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z';

-- Host count, distinct from K
SELECT COUNT(DISTINCT host) AS hosts
FROM cpu
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z';
~~~

Run these as **three separate statements** on clients/APIs that accept one query per call. Expected results are **6, 7, and 3** respectively. Looking only at `COUNT(*) FROM cpu` and claiming "7 series" confuses **row count** with **series cardinality**.

### Step 5: compute F per field key

Because `usage_user` and `usage_system` are **two columns** in InfluxDB 3 Core, normalize them temporarily into records carrying field names, then count distinct `(tag set, field key)` pairs:

~~~sql
WITH stream_rows AS (
  SELECT site, host, core, 'usage_user' AS field_name
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time <  '2025-01-02T00:00:00Z'
    AND usage_user IS NOT NULL

  UNION ALL

  SELECT site, host, core, 'usage_system' AS field_name
  FROM cpu
  WHERE time >= '2025-01-01T00:00:00Z'
    AND time <  '2025-01-02T00:00:00Z'
    AND usage_system IS NOT NULL
)
SELECT
  host,
  COUNT(*) AS field_streams
FROM (
  SELECT DISTINCT site, host, core, field_name
  FROM stream_rows
) AS s
GROUP BY host
ORDER BY host;
~~~

Expected output is **4** field streams per host and **F = 12** across the whole table. The `IS NOT NULL` filter ensures we only count field keys that actually had data on a tag set within the window, rather than blindly counting schema columns never written for that tag combination. When a table has many field keys, application code can generate this SQL from schema metadata, provided SQL generation and column counts are controlled.

**SQL measurement limits:** `DISTINCT` must scan and process rows within the window; it is not free on very large tables. Apply time filters and, when appropriate, filter by `site`/`host`. It reports **observed** combinations and does not guarantee accounting for series expired by retention or outside the window.

## 7. Legacy InfluxDB 1.x and InfluxDB 2.x queries

### 7.1. InfluxDB 1.x: InfluxQL `SHOW SERIES` and cardinality

Given database `metrics`, measurement `cpu`:

~~~sql
USE metrics;

SHOW SERIES FROM "cpu" LIMIT 20;

SHOW SERIES CARDINALITY FROM "cpu";

SHOW SERIES EXACT CARDINALITY FROM "cpu";
~~~

`SHOW SERIES` returns actual series keys (measurement + tags) to inspect individual combinations. `SHOW SERIES CARDINALITY` returns a faster estimated count in cases/versions using sketches; `SHOW SERIES EXACT CARDINALITY` computes an exact count at higher cost when series counts are huge. Do not run `LIMIT 20` and assume that is the total series count.

`USE metrics` depends on the v1 shell/client; HTTP clients use the `db=metrics` parameter on `/query`. If measurement `cpu` exists across multiple retention policies, verify the right RP or qualify the measurement fully so the count has a valid scope.

### 7.2. InfluxDB 2.x OSS: using Flux `influxdb.cardinality()`

In InfluxDB 2 OSS with Flux, `influxdb.cardinality()` counts series cardinality by bucket and time range:

~~~flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "metrics",
  start: -24h,
  predicate: (r) => r._measurement == "cpu"
)
~~~

This is a **Flux query for InfluxDB 2.x**; do not run it directly on **InfluxDB 3 Core** (Core **does not support Flux**). InfluxDB 2.x deployments with InfluxQL/DBRP compatibility endpoints can also run appropriate InfluxQL queries once database/retention policy mappings are configured. `influxdb.cardinality` results are scoped to the bucket, time range, and predicate in the call; do not treat them as permanent storage-wide statistics.

To **count per host** in Flux, structure a pipeline that filters the bucket, groups by the full tag set, deduplicates, and aggregates. Preserve every tag dimension defining K, and verify whether the intermediate result is wide or long before applying `count()`; running `group(columns:["host"]) |> count()` alone counts **rows**, not series keys.

### 7.3. Checking migration differences

When migrating from v1/v2 to InfluxDB 3 Core, record:

- **Scope:** database/RP in v1, bucket in v2, database in v3; whether DBRP mapping is used.
- **Definition:** whether the count covers tag sets only or includes field keys.
- **Window:** all retained data vs. `[start,end)`.
- **Query language:** InfluxQL v1, Flux v2, or SQL v3.
- **Schema:** which measurement maps to which table, whether tags/fields keep or change roles, and whether tag/value names changed.

Do not expect legacy and new cardinality dashboards to match solely because their chart titles look alike.

## 8. Schema design by machine type, sensor, and event

### 8.1. CPU metrics from Telegraf

Telegraf typically collects per-core CPU metrics. Example input config:

~~~toml
[[inputs.cpu]]
  percpu = true
  totalcpu = true
~~~

On a **dual-core** host, `inputs.cpu` normally generates data for `cpu0`, `cpu1`, and `cpu-total` (via the plugin's CPU identifier tag), producing **three** `cpu` tag sets per host, not two. When both `totalcpu` and `percpu` are enabled, "multiplying by core count" without the total row undercounts. Moreover, `host`, environment tags, and processor-added tags can increase combination counts.

When fields are identical across all three combinations on 100 dual-core hosts in one measurement:

~~~text
K_cpu = 100 hosts × (2 cores + 1 cpu-total) = 300 series keys
F_cpu = K_cpu × number of field keys actually written on every tag set
~~~

Do not multiply to compute F if different tag sets write different numbers of field keys. Inspect Telegraf's emitted payload and the stored schema in InfluxDB rather than guessing from plugin names alone.

### 8.2. Industrial sensors

Example:

~~~text
environment,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0
environment,site=plant-a,device=s02 temp_c=28.1,humidity_pct=58.2
~~~

If a site has 200 devices and each device sends two fields, typically **K = 200** and **F = 400** (assuming each device sends both fields). Increasing sampling frequency from 1/minute to 1/second increases P roughly 60× without increasing K. Adding a `sensor_channel` tag with 8 channels actually written per device increases K up to `200 × 8 = 1,600`.

### 8.3. Application events and high-cardinality tags

For table `app_event`:

~~~text
app_event,service=checkout,env=prod event_count=1i,latency_ms=37.2
~~~

`service` and `env` are common filter/group dimensions. `latency_ms` is a numeric field for percentiles/averages/aggregations. Meanwhile, writing `request_id`, `trace_id`, or UUIDs as **tags** can spawn a new tag set on nearly every event, which is especially hazardous on legacy TSM/TSI engines. On InfluxDB 3, high-cardinality tag designs are more viable, yet still require evaluating filter/join needs, schema width, and volume before adopting.

**Practical design principles:** choose tags for dimensions needing frequent filtering or grouping; choose fields for measurements/payloads; keep field key names stable; never turn each event type into a new column just because event names differ. Never reuse the same key name as a tag in some rows and a field in others within the same table.

### 8.4. Multiple tables and schema changes

If both `cpu` and `memory` exist, database-wide K is the sum of K across both measurements/tables, even when both share the same `host=web01,site=hcm` tag set. Renaming measurement `cpu` to `cpu_usage` creates a new series scope; both must be summed while old data remains retained. Moving an attribute from field to tag changes K; even when underlying values are unchanged, counts before and after a schema change may not be directly comparable.


## 9. Monitoring cardinality and operational optimization

There is no single universal cardinality threshold across all deployments. One million tag sets can overwhelm an in-memory-indexed TSM deployment, whereas an InfluxDB 3 deployment with different resources and architecture operates under its own cost model. Monitor **growth trends** and **actual resource cost**, not just a single point-in-time snapshot.

### 9.1. Periodic verification metrics

| Question to answer | Observation to run | Interpretation |
| --- | --- | --- |
| How many `cpu` series keys are active? | Count `DISTINCT` across all tag columns in a window | K by table and time |
| Which host emits unusually many tag combinations? | K by `host`, sorted descending | Detects hosts spawning extra cores, devices, interfaces, or unexpected dimensions |
| Did a tag key's distinct count spike? | Count `DISTINCT` of `request_id`, `device`, `container_id`, etc. | Pinpoints the driver of cardinality growth |
| Is ingest growing due to more series or more samples? | Compare K alongside P/sec and ingest bytes | Separates source/group growth from higher sampling frequency |
| Are queries slowing down? | Track latency, CPU/memory, bytes/rows scanned, time range | Cardinality may be one factor among several |
| Did retention or schema changes skew two reports? | Match scope, time window, full tag set, and version | Prevents methodological false alarms |

For the Core dataset in this lesson, the following query illustrates counting points and distinct cores per host; **this is not a full K calculation** if tags beyond `site/host/core` exist:

~~~sql
SELECT
  host,
  COUNT(*) AS points,
  COUNT(DISTINCT core) AS distinct_cores
FROM cpu
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY host
ORDER BY points DESC;
~~~

When analyzing a production system, include or inspect all tag columns in the schema and exclude field columns. SQL exposes both tags and fields as columns, so **you cannot infer a column's role from its name alone** without knowing how the application writes line protocol.

### 9.2. How to respond to abnormal cardinality spikes

A practical runbook:

1. **Freeze the measurement definition:** record database, table, time window, list of tag keys defining K, and server version.
2. **Narrow the scope:** find which host/site/table has the fastest-growing K; check for newly introduced tags like `pod_uid`, `request_id`, `interface`, or `cpu`.
3. **Audit write policies:** did a Telegraf input/processor recently add a tag; did an agent retry with new timestamps; did a client embed IDs in measurement names?
4. **Check workload:** points/second, field key count, ingest bytes, query latency, and retention limits. Rising point rates and rising series cardinality have different root causes.
5. **Fix the upstream source schema:** use bounded tag sets, normalize dimensions, and stop uncontrolled field key expansion. On legacy high-cardinality systems, consider partitioning and retention tuned to query needs.
6. **Re-measure with the same method:** compare before/after using identical windows and configuration; annotate any engine version change.

For instance, if a new `request_id` tag is added to every CPU line, cardinality can jump toward request volume even though each host still has only two cores. **Removing a tag in a dashboard** does not delete tag sets already written in the database; fix the ingest pipeline and apply retention or data-lifecycle procedures supported by your product. Never delete historical data ad hoc during diagnosis.

### 9.3. Cardinality alerts differ from metric alerts

A threshold `temp_c > 27` is a **field value alert**. A threshold "K of `cpu` doubled in 24 hours" is a **schema/data-volume alert**. Both require scheduled query execution, result storage, and notification dispatch. **SQL queries do not raise alerts by themselves.** In InfluxDB 3 Core, you can schedule jobs via Processing Engine or external monitoring tools depending on version and setup; watch query duration limits and the cost of periodic `DISTINCT` scans over large datasets.

If a count only inspects series with points in the last 24 hours, infrequently reporting sensors can *drop out of the 24-hour count* while still existing in longer-retained storage. Therefore, never equate trailing-24h K with total stored cardinality.

## 10. Practice exercises and solutions

### Exercise 1 — Count series in a server cluster

A cluster has 50 hosts. Each host sends `cpu` for 4 cores plus `cpu-total`, and each tag set writes 3 field keys simultaneously. Assume all tag sets have data and `site` depends on `host`. What are K and F?

**Solution:**

~~~text
K = 50 × (4 + 1) = 250 series keys
F = 250 × 3 = 750 field-level streams
~~~

If there is also a `mem` measurement with 1 tag set and 2 field keys per host, it adds **K_mem = 50** and **F_mem = 100**, so across these two measurements the database has **K = 300** and **F = 850**.

### Exercise 2 — Tag cardinality and invalid multiplication

A dataset has tags `region` (2 values), `site` (5 values), and `host` (100 values). Each host belongs to exactly one site and each site belongs to exactly one region. There is one measurement, one tag set per host, and no other dimensions. What is K?

**Solution:** **K = 100**, not `2 × 5 × 100 = 1000`, because `region` and `site` are determined by `host`. If a `core` tag with 8 values per host is added, **K = 800**.

### Exercise 3 — Which change increases K?

The sample dataset has `K = 6`, `F = 12`, `P = 7`. Write one new point for `web01/cpu0` at a new timestamp with three fields: `usage_user`, `usage_system`, and `usage_idle`. Recalculate.

**Solution:** **K = 6**, **F = 13**, **P = 8**. The new field appeared on only **one** tag set, so F increases by **1**, not 6. Initial field observations were 14; the new sample adds three fields, bringing total observations to **17**.

### Exercise 4 — Spot the SQL counting bug

A learner runs:

~~~sql
SELECT host, COUNT(*) AS total_series
FROM cpu
GROUP BY host;
~~~

On this lesson's lab dataset, the query returns `web01=3, web02=2, web03=2`. Why is that not cardinality?

**Solution:** That is **row/point count** per host, because `web01/cpu0` has two timestamps. To count series keys, run `SELECT DISTINCT site,host,core` (and all other tags if present), then count over the DISTINCT result as in section 6.3.

### Exercise 5 — Migrating across versions

A legacy system used InfluxDB 2.x Flux `influxdb.cardinality()`. After moving to InfluxDB 3 Core, the team ran the Flux query as-is and hit an error. What should they do?

**Solution:** InfluxDB 3 Core does not support Flux; translate the K calculation to SQL using the full tag set, database/table scope, and bounded time window. Re-verify the schema after migration, because changes to bucket/database mappings, measurements/tables, or tag/field roles can alter both counts. Do not call v1's `SHOW SERIES CARDINALITY` out of habit expecting Core to support it.

### Exercise 6 — Analyze a false alert

A job runs every minute computing K with `WHERE time >= now() - INTERVAL '5 minutes'`. K for sensors that sleep for 10 minutes between readings suddenly drops. Were the series deleted?

**Solution:** **Not necessarily.** A 5-minute window only sees series that emitted at least one point during those 5 minutes; sensors reporting every 10 minutes will be absent on many checks. Use a window suited to sensor cadence and retention, or report explicitly as "active series keys in 5 minutes" rather than "total system series."

## 11. Takeaways

- **Series key K** in this lesson's calculation is the combination **measurement/table + entire tag set**. **F** additionally distinguishes **field key**. Do not equate either with points or SQL row counts.
- Changing **timestamps** or **field values** usually does not create a new series key. Adding/modifying **tag values**, tag keys, or measurements can create new combinations.
- When computing cardinality from tag value counts, multiplying independent domains is only a special case; actual K must count **combinations that actually occur**, especially when `site` depends on `host`.
- InfluxDB 1.x and 2.x OSS/TSM differ in cardinality mechanics and indexing from InfluxDB 3 Core. Use edition-appropriate commands; **Core queries observed tag combinations using SQL** and does not support Flux.
- Always record **database/bucket, table/measurement, time window, full tag set, version, and counting method** alongside cardinality metrics so results stay operational and comparable.
- Track K, F, P, high-cardinality tags, and real query performance together; schema choices must follow query requirements, Telegraf/source devices, and engine cost characteristics.

## Official reference documentation

1. [InfluxDB 2.x — Data elements: measurement, tag set, series key, and field set](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/)
2. [InfluxDB 2.x — FAQ: series cardinality, indexing, and cardinality control](https://docs.influxdata.com/influxdb/v2/reference/faq/)
3. [InfluxDB 2.x Flux — influxdb.cardinality()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/cardinality/)
4. [InfluxDB 1.x — InfluxQL schema exploration and SHOW SERIES](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/)
5. [InfluxDB 1.x — InfluxQL specification](https://docs.influxdata.com/influxdb/v1/query_language/spec/)
6. [InfluxDB 3 Core — Series and data model glossary](https://docs.influxdata.com/influxdb3/core/reference/glossary/)
7. [InfluxDB 3 Core — Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
8. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
9. [InfluxDB 3 Core — Get started: query SQL and InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/)

*SQL/HTTP examples target InfluxDB 3 Core; InfluxQL metadata and Flux examples are labeled for their respective generations. Verify against your exact version/edition before production use. Curriculum Content QA cycle under STEP 6 NEW.*
