# Historical Query Limits, Resources, and Features by Deployment Version

> **Chapter:** InfluxDB Generations  
> **Service:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Context:** InfluxDB stores and queries time-series data for metrics, sensors, and events. When designing a system, you must distinguish **engine generation**, **product/deployment model**, **query language**, **retention policy**, **historical read capability**, **resource quotas**, and **collection/alerting tools**.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain why "retaining data for one year" **does not** mean "a single query can read a full year", and why querying one day from last year differs from querying 365 continuous days.
2. Interpret limits accurately across InfluxDB 1.x, 2.x, 3 Core, 3 Enterprise, and InfluxDB Cloud services without lumping them all into "InfluxDB 3".
3. Identify five limit categories: retention, historical window/file scans, CPU–RAM–I/O, service quotas, and edition-specific features.
4. Select InfluxQL, Flux, or SQL syntax matching the version; design queries with proper time filters, tags, and aggregation granularity.
5. Propose strategies for historical window splitting, downsampling, cardinality bounds, Telegraf configuration, alert controls, and empirical benchmarking.

Configuration values in this lesson reflect **InfluxData documentation verified on 2026-12-07**. For real deployments, verify the exact **minor version, edition, engine type, service plan, and live configuration**: defaults, option names, quotas, and features can change between releases.

## 2. Five boundaries commonly confused

A system ingests sensor temperature every 10 seconds and retains data for 180 days. An engineer tries querying all 180 days of records and hits an error. That **does not prove data was lost**. The query may have violated file count, execution time, memory, or quota limits while the data remains intact on disk.

| Boundary | Right question | Example failure / misconception |
|---|---|---|
| **Retention** (data lifespan) | Is the point's timestamp still within the readable retention window? | Data older than 30 days expires, even if physical files are not purged immediately |
| **Query lookback/window** | How many hours/days or files may a single query scan? | InfluxDB 3 Core defaults to roughly ~72 hours of data **per query** |
| **Local resources** | Are CPU, RAM, cache, IOPS, bandwidth, and query concurrency sufficient? | A `GROUP BY` across millions of series exhausts RAM or spikes latency |
| **Service quota** | How much read/write throughput, compute time, files, and partitions does the provider allow? | Cloud returns `429 Too Many Requests` or `ResourceExhausted` |
| **Feature/edition** | Does this edition support SQL, Flux, InfluxQL, historical compaction, HA, alerting, or mutable retention? | Copying Flux from InfluxDB 2 to InfluxDB 3; expecting Core to include Enterprise HA |

**Distinguish three time dimensions:**

- **Data age:** a reading recorded last month can still be valid if retention is long enough.
- **Query width:** querying from Nov 1 to Nov 2 (24 hours) differs vastly from querying Jan 1 to Dec 1 (many months), even when both touch older points.
- **Output resolution:** returning every 10-second sample differs from computing one hourly mean. Returning fewer rows does not guarantee the engine read fewer files, though proper pre-aggregation can substantially shrink scan volume.

### 2.1. Raw load estimation example

Suppose **10,000 sensors**, each writing **one point every 10 seconds**, with two floating-point fields and three stable tags per point.

```text
Points/day      = 10,000 × (86,400 / 10) = 86,400,000
Points/30 days  = 2,592,000,000
Points/180 days = 15,552,000,000
```

These are logical point counts, **not bytes** or series counts. Byte size depends on compression, field types, tag density, indexes, WAL, compaction, and deployment model. Series and file counts can grow at a different rate from point counts. If each sensor rotates `session_id` in a tag on every transmission, cardinality behaves very differently from using only `sensor_id` and `site`.

## 3. Matrix of generations, products, and historical queries

### 3.1. Product lines that cannot be equated

| Deployment | Engine/model | Appropriate query language | Primary historical query limits | Feature notes |
|---|---|---|---|---|
| **InfluxDB 1.x OSS** | TSM, database + retention policy (RP), shards/series index | **InfluxQL**; Flux on 1.x versions where supported and enabled | No fixed 3-Core-style "72-hour" rule; governed by RP, shards, cardinality, I/O speed, timeout/concurrency | Continuous queries (CQs), RPs; single-node OSS lacks built-in cluster HA |
| **InfluxDB 1.x Enterprise/Cloud** | 1.x platform with clustering/managed service | InfluxQL; Flux support per version/config | Same TSM principles plus cluster, service, and contract settings | HA, replicas, and scaling depend on plan/cluster topology |
| **InfluxDB 2.x OSS** | TSM/TSI, organization + bucket (with retention) | **Flux**; InfluxQL via compatibility/DBRP mapping when configured | Not subject to 3 Core's 72-hour limit; bounded by Flux RAM, query queue/concurrency, retention, shards, host resources | Flux tasks, checks/notification rules per 2.x release capabilities |
| **InfluxDB Cloud (TSM)** | Managed service on TSM engine | Flux, InfluxQL (via endpoints/DBRP mapping) | Plan quotas: query time, read bandwidth, cardinality, resource limits | Quotas belong to the **plan**, not inferred from OSS 2.x |
| **InfluxDB 3 Core (OSS)** | Columnar Arrow/Parquet + DataFusion; database/table | **SQL, InfluxQL**; **no Flux support** | Default `--query-file-limit=432` files; typically ~**72 hours max per query**, possibly less | Database retention set at creation, immutable in Core; last/distinct caches, Processing Engine; no Enterprise HA architecture |
| **InfluxDB 3 Enterprise** | Engine 3 plus advanced storage/index/compaction; upgraded engine on newer releases | SQL, InfluxQL; no Flux | Engineered for broad historical queries and efficient compaction; still bounded by resources/config/edition, not infinite | HA, read replicas, database/table retention and mutable retention; exact features depend on version and license |
| **InfluxDB Cloud Serverless (engine 3)** | Managed, multi-tenant, buckets/tables; v1/v2-style write APIs | SQL, InfluxQL; Flux **not officially supported** | Plan quotas plus file/partition limits and query time; **does not** use Core's 432-file default | Table/column limits per bucket; lacks Enterprise's native v3 write API or Processing Engine |
| **InfluxDB Cloud Dedicated / InfluxDB 3 Cloud and other managed tiers** | InfluxDB 3 services for dedicated workloads / per product | SQL, InfluxQL | Depends on cluster sizing, query resources, timeouts, SLAs, and contracts | Scaling, replicas, operations depend on SKU; read exact product docs |

> **Key takeaway:** "1.x/2.x/3.x" is the **generation**, whereas "OSS/Core/Enterprise/Cloud Serverless/Cloud Dedicated" defines the **delivery model and product limits**. The label "InfluxDB Cloud" across two accounts can refer to two different engines. Always verify the engine before writing queries or planning migrations.

### 3.2. Quick decision diagram

```mermaid
flowchart TD
    Q[Need historical queries or long-term reporting] --> V{Which product is running?}
    V --> A[1.x TSM]
    V --> B[2.x OSS / Cloud TSM]
    V --> C[3 Core]
    V --> D[3 Enterprise / 3 Cloud]
    A --> AA[Check RP, shards, InfluxQL, index, query timeout]
    B --> BB[Check bucket retention, Flux/InfluxQL, quotas, and RAM]
    C --> CC[Check retention, Parquet file count, window, and RAM]
    D --> DD[Check compaction, permissions, SLA, quotas, and resources]
    CC --> E{Window exceeds file limit?}
    E -->|Yes| F[Split intervals / pre-aggregate / consider Enterprise]
    E -->|No| G[Benchmark query and concurrent load]
```

## 4. Deep dive: why does InfluxDB 3 Core typically query around 72 hours?

InfluxDB 3 Core writes data into Parquet files organized by time intervals (*generation 1*). Queries must open the Parquet files matching time predicates and filters. Core enforces a limit on **how many files a single query may read**, currently defaulting to:

```text
--query-file-limit = 432 files
--gen1-duration   = 10m

Ideal assumption: 1 file per 10-minute interval
432 files × 10 minutes = 4,320 minutes = 72 hours = 3 days
```

Source: [InfluxDB 3 Core configuration options — query-file-limit and gen1-duration](https://docs.influxdata.com/influxdb3/core/reference/config-options/) and [Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/).

That is an **estimate under default conditions**, not a rule that "data older than 72 hours is forbidden":

1. **A query reading 24 hours from six months ago** can succeed if retention still keeps the data, the file count stays under the limit, and resources suffice.
2. **A query reading the last 30 days** can fail by touching too many files even though zero points have expired.
3. **Even a query shorter than 72 hours** can exceed 432 files if an interval accumulated extra files (such as late ingestion/backfills, many write batches), or file layout increases scanned files.
4. Not every query reads strictly one file per 10 minutes; table/series filters and compaction state affect how many files are touched.

### 4.1. Visual model

```text
Data retained 180 days: |----------------------------------------------|
                          ▲ older data still present       ▲ now

Query A: [24h from 90 days ago]   → can run
Query B: [contiguous 180 days]    → very likely hits file limit
Query C: [last 72 hours]          → not guaranteed if >432 files

Retention  = which data remains eligible
File limit = how many files one query may open
```

The `--query-file-limit` flag can be raised, for example when launching the Core server:

```bash
# Startup flag for the Core instance, not an SQL statement.
influxdb3 serve --query-file-limit 864
```

This command **only illustrates a single flag**; production deployments still require full object store, node ID, authentication, and storage settings per installation docs. Doubling from 432 to 864 **does not guarantee** reading six full days or faster queries: more files increase read time, memory, I/O, and object-storage GET requests, risking **OOM** and degrading concurrent queries. For most Core workloads, safer options are narrowing per-query windows, improving filters, pre-aggregating, or choosing Enterprise for long history.

### 4.2. Splitting historical windows properly

Instead of asking for "90-day average temperature" in one Core query, split into non-overlapping chunks—such as 6h, 12h, or 24h (chosen after benchmarking). Run each chunk as an SQL query with **explicit UTC boundaries**, then combine results in a job or warehouse. Example on table `device_metrics` with tag `site` and field `temperature_c`:

```sql
-- SQL for InfluxDB 3 Core/Enterprise.
-- Fetches exactly 1 historical day (assuming input exists and retention is long enough).
SELECT
  site,
  COUNT(temperature_c) AS sample_count,
  SUM(temperature_c) AS temperature_sum,
  MIN(temperature_c) AS min_temperature,
  MAX(temperature_c) AS max_temperature
FROM device_metrics
WHERE time >= '2026-09-01T00:00:00Z'
  AND time <  '2026-09-02T00:00:00Z'
  AND site = 'plant_hn'
GROUP BY site;
```

When stitching chunks, use **`[start, stop)`**: inclusive start, exclusive end. That way a point falling right on `00:00` is counted exactly once. To compute the 90-day average across windows with unequal sample counts, **never** simply average the per-window averages:

```text
avg_90d = SUM(temperature_sum_per_window)
          / SUM(sample_count_per_window)

min_90d = MIN(min_temperature_per_window)
max_90d = MAX(max_temperature_per_window)
```

Note `COUNT(field)` ignores null fields; if you need to count points or events under another convention, choose the matching count expression. Percentiles (like p95), rates of change, distinct counts, or global JOINs **cannot always be aggregated exactly** from pre-summarized means/extrema. For percentiles, retain histograms/distributions or use an approximation method with known error bounds.

### 4.3. Diagnosing Core errors before scaling resources

When a query fails:

1. Check the message: "query would read too many files"/file limit differs from out-of-memory, timeout, or missing-table errors.
2. Shrink the window from 72h → 24h → 6h; note accessed file counts if logs/metrics expose them.
3. Select only needed fields and add `time`, `site`, `sensor_id` predicates; avoid `SELECT *` across millions of points.
4. Measure cold vs. warm runs, concurrent queries, RAM, and cache; object storage latency differs from local disk.
5. Verify retention. Expired data **cannot be recovered by raising the file limit**.
6. If the business routinely demands 30–365 days in one query, evaluate **InfluxDB 3 Enterprise**, an analytical warehouse, or a historical aggregation pipeline.

## 5. InfluxDB 1.x: limits by shards, index, and resources

InfluxDB 1 OSS uses **TSM** and stores data as **database → retention policy → shard group**. RPs govern retention duration; data is dropped by shard group upon expiration. Reading deep history is not blocked by a fixed 3-Core 72-hour rule, yet querying months or years can scan many shards and series. 1.x sizing guides distinguish simple multi-hour queries, moderate multi-week queries, and complex multi-month/year queries; these are load sizing guidelines, **not hard SLAs**.

### 5.1. Version-accurate 1.x InfluxQL example

```sql
-- InfluxQL, run in database 'factory' while retention still holds data.
-- Computes hourly averages over 30 days.
SELECT MEAN("temperature_c") AS "avg_temp"
FROM "device_metrics"
WHERE "site" = 'plant_hn'
  AND time >= now() - 30d
GROUP BY time(1h), "sensor_id" fill(none)
```

With broad tag filters across millions of series, 720 hourly intervals × series can inflate RAM and response payloads. Reduce resolution, drop `sensor_id` from `GROUP BY` if per-sensor comparison isn't needed, and use continuous queries/retention policies for long-term rollups. **Do not assume `LIMIT 10` makes the engine read only ten points from disk:** `LIMIT` applies to output rows and does not replace time/index predicates.

### 5.2. Common resource constraints

- **Cardinality:** on TSM, each measurement/tag-set combination (per the version's index model) increases series count; tags carrying volatile `request_id`/`trace_id` values bloat the index. Fields behave differently from tags during filtering/grouping.
- **Too many shards:** wide time spans with short shard durations create excessive shard-open/query and metadata overhead.
- **WAL, TSM compaction, and disk IOPS:** writes, compaction, historical queries, and retention enforcement compete for resources.
- **Concurrency/timeouts:** the `[coordinator]` section in 1.x includes `max-concurrent-queries`, `query-timeout`, and `log-queries-after`. Example settings **strictly for 1.x**:

```toml
[coordinator]
  max-concurrent-queries = 20
  query-timeout = "30s"
  log-queries-after = "10s"
```

These are **sample values** requiring testing, not universal recommendations or defaults. 1 OSS docs list defaults of `max-concurrent-queries = 0` (unlimited) and `query-timeout = "0s"` (no time limit). "Unlimited in config" does not prevent the host from running out of RAM. On 1.x Enterprise, cluster configuration, replication, shard ownership, and cluster sizing must also be evaluated separately.

## 6. InfluxDB 2.x: limits by bucket, Flux, and query-controller

InfluxDB 2 OSS continues using TSM/TSI for the OSS 2 branch; data is organized by **organization/bucket**, with retention attached to each bucket. Flux is normally the direct tool for grouping/filtering/aggregating; InfluxQL can work via the API and configured **DBRP mappings**. Do not apply InfluxDB 3 SQL syntax to 2.x.

### 6.1. Flux example on 2.x

```flux
from(bucket: "factory_metrics")
  |> range(start: -30d)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and
    r._field == "temperature_c" and
    r.site == "plant_hn"
  )
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> yield(name: "hourly_avg")
```

`range` avoids unbounded scans; `filter` pushes predicates down early; `aggregateWindow` cuts returned point counts. Still, 720 points per sensor can be heavy if series counts are large. For long retention, consider separate raw and aggregated buckets; Flux tasks belong to 2.x and **do not run unchanged on InfluxDB 3**.

### 6.2. 2.x OSS capacity configuration

The following options belong to the OSS v2 `influxd` process and should be verified against your **exact minor version**:

| OSS v2 option | Effect | Notes |
|---|---|---|
| `query-concurrency` | Number of concurrent Flux queries executing | `0` means unlimited at config level |
| `query-queue-size` | Queued queries allowed before rejecting new ones | `0` means no queue cap |
| `query-memory-bytes` | Memory limit per query | Documented default is unlimited if unset |
| `query-max-memory-bytes` | Total query memory budget | Should align with concurrent query count |
| `query-initial-memory-bytes` | Initial memory allocated to a query | Tied to memory-limit accounting |

Example starting a 2.x OSS server for a test environment (units in bytes):

```bash
# Example bounding concurrent Flux queries; tune from benchmarks.
influxd --query-concurrency=8 --query-queue-size=16
```

When many dashboards refresh every 5 seconds, request rates can exceed query capacity; an unbounded queue drives up latency and memory pressure. Set sensible API/client timeouts, throttle refresh intervals, keep `range` narrow, or pre-aggregate data. **Do not copy 2.x `influxd` flags to the `influxdb3 serve` CLI**.

### 6.3. Retention in 2.x differs from query-time expiration in 3.x

2 OSS docs explain that retention deletes **shard groups**, not individual points continuously. Points past retention age can remain queryable **until their containing shard group is purged by the retention service**. This differs from 3 Core/Enterprise, where expired data is **filtered out of results at query time**, even before physical files are removed. Therefore **do not use the brief visibility of slightly expired points on 2.x** as proof that retention is broken, and do not infer from leftover Parquet files on 3.x that expired points are still queryable.

## 7. InfluxDB 3 Enterprise: scaling history still requires a budget

Enterprise builds on 3 Core and adds **compaction/indexing for historical queries**, HA/read replicas, and production-grade operations. This addresses Core's constraint of opening too many Parquet files over long intervals: Enterprise organizes and compacts data for much faster historical scans. Nevertheless:

- Queries scanning years, many tables, and JOINs still consume CPU, RAM, object-storage bandwidth, and time—especially without a `time` predicate.
- Parallelism is bounded by licensing, core/thread configuration, and node count. **Enterprise does not mean unlimited cores, queries, or execution time**.
- Several schema/compaction limits differ between the **legacy Parquet engine** and the **upgraded storage engine** (newer Enterprise releases). Check the version and whether the cluster has upgraded its storage engine rather than copying flags from a 3.0 blog post.
- Using read replicas/HA requires verifying replication lag, failover, backup/restore, and maintenance schedules; do not extrapolate from a single Core node.

Enterprise SQL is compatible with Core SQL, while supporting longer ranges when data is retained and resources allow:

```sql
-- InfluxDB 3 Enterprise SQL: daily statistics per site.
SELECT
  DATE_BIN(
    INTERVAL '1 day',
    time,
    '2026-01-01T00:00:00Z'::TIMESTAMP
  ) AS day_utc,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM device_metrics
WHERE time >= '2026-01-01T00:00:00Z'
  AND time <  '2026-11-01T00:00:00Z'
GROUP BY 1, site
ORDER BY 1, site;
```

This SQL is a **query pattern**, not a guarantee of fast completion across every cluster or retention setup. Semantically, `AVG` averages recorded samples rather than automatically computing a time-weighted average when reporting intervals are irregular. For disconnected sensors, evaluate interpolation, sample presence duration, and missing-data rules.

### 7.1. Retention behavior comparison: Core vs. Enterprise

| Behavior | 3 Core | 3 Enterprise |
|---|---|---|
| Default retention | `none`: data does not expire | `none`: data does not expire |
| Set retention at database creation | Yes | Yes |
| Modify retention directly on an existing database | **No**; must create a new database and migrate data | Yes, per API/CLI and permissions |
| Per-table retention | Not a Core equivalent to Enterprise | Yes; table-level can override database |
| Do expired points appear in queries? | No, filtered at query time | No, filtered at query time |
| Are expired files physically deleted immediately? | Not necessarily; cleanup/compaction runs later | Not necessarily; cleanup/compaction may run later |

**Migration trap:** In InfluxDB 3, use `none` for infinite retention. Values like `0d`/`0h` mark data as immediately expired at query time; do not carry over "0 = infinite" conventions from certain 1.x/2.x configs into 3.x. Retention is a timestamp-age limit, **not** a cap on how many files a single query scans.

## 8. Cloud tiers: same "InfluxDB", very different quotas from OSS

For Cloud, always ask first: "Is this account running **Cloud (TSM)**, **Cloud Serverless (engine 3)**, **Cloud Dedicated**, **InfluxDB 3 Cloud**, or another managed variant?". The console or organization version details identify the engine. Never rely on the domain name or someone saying "we use InfluxDB Cloud" to assume one universal quota table.

### 8.1. Cloud (TSM) limit examples

Per [Cloud (TSM) limits](https://docs.influxdata.com/influxdb/cloud/account-management/limits/), each organization is subject to plan quotas (such as data-in/5 minutes, read payload/5 minutes, cardinality, buckets/tasks/checks); the documented global query processing limit is **90 seconds**. Free and Usage-Based tiers carry different numbers, and quotas can vary by plan or contract. The server returns `429` on rate-limit breaches; honor `Retry-After` or bounded backoff.

**Do not apply these Cloud TSM limits to OSS 2.x:** OSS is not multi-tenant plan-throttled, yet it is bounded by the physical/virtual machine running it.

### 8.2. Cloud Serverless (engine 3) limit examples

Per [Cloud Serverless limits](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/), current documentation lists:

- Maximum **500 tables/bucket** and **200 columns/table** at the storage layer (`time`, tags, and fields all count as columns).
- **Query processing time: 90 seconds** (global documented limit).
- Read/write quotas measured over time windows; for example, Free lists **1,000 Parquet files/query, 500 partitions/query**, while Usage-Based lists **10,000 files/query, 2,000 partitions/query**. Those belong to *Cloud Serverless plans*, **not** Core's 432-file limit.
- The API may return `ResourceExhausted` when exceeding file/partition limits, or `429` on rate quotas; remediations differ.
- Cloud Serverless uses v1/v2-compatible write endpoints; it **does not offer native `/api/v3/write_lp`** like InfluxDB 3 Core/Enterprise. Do not assume Telegraf's `influxdb_v3` plugin works directly with Serverless.

Table/column caps are **schema limits**, not series cardinality. Creating a dedicated table per sensor quickly exhausts table limits; prefer one table per measurement type with a `sensor_id` tag. Conversely, packing too many dynamic fields into one table can hit the column limit. Schema design must account for both dataset shape and edition.

## 9. Querying with the right language: one intent, three dialects

Assume a database or bucket holds `device_metrics` with tag `site="plant_hn"` and field `temperature_c`. Goal: hourly mean for one site over the past 24 hours.

### 9.1. InfluxDB 1.x — InfluxQL

```sql
SELECT MEAN("temperature_c") AS "avg_c"
FROM "device_metrics"
WHERE "site" = 'plant_hn'
  AND time >= now() - 24h
GROUP BY time(1h) fill(none)
```

For long history, retention policies and time bounds decide what remains readable; tune shards, index, and CQs/downsampling as needed. Do not send SQL `DATE_BIN` to InfluxDB 1.x.

### 9.2. InfluxDB 2.x — Flux

```flux
from(bucket: "factory_metrics")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and
    r._field == "temperature_c" and
    r.site == "plant_hn"
  )
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> yield(name: "avg_c")
```

This is Flux for 2.x and will not run on 3 Core/Enterprise. Flux is in **maintenance mode**; running 2.x systems can keep using it, while migrating to 3.x requires rewriting queries/tasks in SQL, InfluxQL, or external pipelines.

### 9.3. InfluxDB 3 Core/Enterprise — SQL

```sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    '2026-01-01T00:00:00Z'::TIMESTAMP
  ) AS window_utc,
  AVG(temperature_c) AS avg_c
FROM device_metrics
WHERE site = 'plant_hn'
  AND time >= NOW() - INTERVAL '24 hours'
GROUP BY 1
ORDER BY 1;
```

`DATE_BIN` buckets timestamps by hour; the origin parameter aligns window boundaries. InfluxDB 3 SQL builds on DataFusion; it adds SQL/JOINs/window functions yet still demands time filters, table discipline, and resource sizing. 3.x also supports InfluxQL via appropriate APIs; **do not** assume InfluxQL covers every SQL feature or that Flux is supported because v2 write compatibility exists.

### 9.4. Reading history via the 3 Core CLI

```bash
# Example querying the last 24h; token/host/port must be configured separately.
influxdb3 query --database factory --language sql   "SELECT time, site, temperature_c FROM device_metrics WHERE time >= NOW() - INTERVAL '24 hours' LIMIT 100"
```

This is `influxdb3` CLI syntax, **distinct** from 2.x's `influx` CLI and `influxd` server. `LIMIT 100` only caps returned rows; it does not replace time filtering or bypass 3 Core's file limit. Line continuation syntax varies by shell; join into a single line if running in PowerShell.

## 10. Telegraf collection must also match the API generation

Using the same `inputs.cpu`, the output plugin depends on the **write target**:

| Target | Common Telegraf plugin | API and notes |
|---|---|---|
| 1.x | `[[outputs.influxdb]]` | Writes via v1 API, database/RP |
| 2.x OSS/TSM | `[[outputs.influxdb_v2]]` | Writes via v2 API, token, organization, bucket |
| 3 Core/Enterprise native | `[[outputs.influxdb_v3]]` | `/api/v3/write_lp` API, requires Telegraf **1.38+** |
| 3 Core/Enterprise compatibility | `[[outputs.influxdb_v2]]` or v1 | Useful during migration, though database mapping differs from 2.x |
| Cloud Serverless | v1/v2-compatible plugin | Do not use native v3 API if service does not expose it |

Minimal example **strictly for native 3 Core/Enterprise** with database `factory` already created:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "factory"
  token = "${INFLUX_TOKEN}"
```

- Place tokens in environment variables or secrets managers; in production enforce TLS and least-privilege tokens.
- Enable appropriate buffering/retries/batch limits; monitor backlogs and dropped points on network outages.
- When collecting from 10,000 devices, raw write rate drives storage sizing, yet **does not independently determine** historical query speed. Benchmark concurrent write and read workloads together.
- For Prometheus metrics via Telegraf into 3 Core, documentation recommends `metric_version = 1` on `inputs.prometheus` to avoid an overly wide/sparse table under metric version 2; this is specific to 3.x ingestion and schema behavior.

Reference: [Configure Telegraf for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

## 11. Which resources actually drive latency?

A typical time-series query resolves the table/measurement, filters time/tags, selects files/shards, reads columns/fields, aggregates by series/window, and streams results. Bottlenecks vary by engine.

| Factor | Impact | How to verify |
|---|---|---|
| **Time span width** | More shards (1/2) or Parquet files (3) to read | Run the same query over `1h`, `24h`, `7d` and compare |
| **Cardinality** | 1/2 TSM pays high series-index cost; 3 optimizes differently yet high group/tag counts still cost | Count series/tag values, actual groups, CPU/RAM |
| **Field/column count & schema** | Scanning unused columns, wide tables, column caps on Cloud plans | Compare explicit field projection vs. `SELECT *` |
| **CPU and execution threads** | Computing `GROUP BY`, sorting, JOINs/windows, decompression | p50/p95/p99 latency as concurrency rises |
| **RAM, cache, WAL** | Query OOMs, cache evictions, write and compaction pressure | RSS/heap/query memory, cache hit rate, OOM logs |
| **Disk IOPS & object-storage GETs** | Latency on cold history, many small files | Request counts/bytes read, network, per-layer latency |
| **Response size & client** | Server finishes computing yet streaming millions of rows times out | Row counts and payload size, network/client timeouts |
| **Backfills/out-of-order writes** | Creates extra files/shards, increases compaction, inflates query file counts | Measure event-time vs. arrival-time lag, files per time range |
| **Concurrent dashboards & alerts** | Fast in isolation, slow when all users refresh together | Benchmark bursts/concurrency against real SLOs |

### 11.1. Reproducible benchmarking procedure

Pick three representative query classes:

- **Hot:** last value per sensor, past 15 minutes, dashboard p95 latency under target.
- **Warm:** 1-day/7-day aggregation by site, multiple groupings and concurrent viewers.
- **Cold:** one day from 90 days ago, then one historical month; measure cold/warm cache, file/shard counts, and row counts.

Use identical data/schema/config across all three tests. Record: full version, edition, CPU/RAM/storage specs, ingest batching, cardinality, retention, filtered series count, client timeout, concurrency, and p50/p95/p99 results. Compare measurements **from real hardware** before deciding to "add RAM", "raise query-file-limit", or "upgrade to Enterprise".

For example, if 1,000 dashboards refresh every 10 seconds, average load can hit **100 queries/second** if each dashboard fires one query; real dashboards often issue multiple queries, increasing pressure further. That is only a rough load estimate without caching, user distribution, or staggering. Setting `query-concurrency` and refresh bounds should rely on measured traffic profiles.

## 12. Retention, downsampling, alerting, and long history

For metrics/sensor data, apply tiered storage aligned to read needs, for example:

| Tier | Data | Goal | Strategy |
|---|---|---|---|
| **Raw (hot)** | 10-second samples, 7–14 days | Incident investigation, recent charts | Short-term bucket/database, narrow query windows |
| **Aggregated (warm)** | 5-minute min/max/avg/count, 90–180 days | Operational reporting and device comparisons | 1.x CQs; 2.x Flux tasks; appropriate pipeline/Processing Engine or external job for 3.x |
| **Historical (cold)** | Hourly/daily min/max/avg/count, 1–5 years | Compliance, seasonality, capacity planning | Historical store/warehouse or suitably provisioned 3 Enterprise deployment |

This table is a **design example**, not default InfluxDB limits. On 3 Core, setting database retention to `none` does not make querying all 5 years in one statement safe; aggregation may require chunked jobs or another system. If aggregations must recompute on late-arriving data, define watermarks, rerun schedules, and idempotency to avoid corrupted rollups.

### 12.1. Real-time alerting differs from historical analytics

An alert for "CPU > 90% for 5 minutes" normally needs only recent data; scanning 180 days is unnecessary. A deadman alert for "device stopped sending for 2 minutes" must distinguish **zero points**, collector failure, and planned device shutdown. Raw data lost or past retention cannot be reconstructed from downsampled tables.

- **1.x:** combine InfluxDB, CQs, and Kapacitor or an external rule engine.
- **2.x:** tasks/notifications/checks per edition; Cloud TSM applies plan limits to tasks/rules.
- **3.x:** use Processing Engine/triggers where supported, or Grafana/external rule engines; **Cloud Serverless does not provide the same Processing Engine as Enterprise**.
- **All versions:** alert on the storage/collector itself: ingest lag, disk/RAM, quotas, write failures, query failures, lagging downsampling jobs, and expired tokens.

Avoid running heavy historical queries as health checks or 10-second alerts: they add load, risk timeouts, and mask real outages. Alerts should query narrow windows with clear `no data` semantics, cooldowns, routing, and runbooks.

## 13. Troubleshooting table: symptom → likely cause

| Symptom | Likely cause | Check and remediation |
|---|---|---|
| 3 Core read of 30 days errors with too many files | Exceeded `query-file-limit`; wide time range / many files created | Test 6–24h windows, count files, filter tables/tags; assess Enterprise |
| 3 Core query on a very old day returns empty | Retention expired; data never ingested; wrong timestamp/timezone/table | Check retention, write logs, UTC bounds, tag/field definitions; raising file limit won't help |
| 3 Core 24h read still fails on file limit | Many files in the same span, backfills/late writes | Narrow window, inspect write pattern and compaction, avoid blindly raising limits |
| 1/2 TSM repeatedly OOMs | High cardinality, queries grouping many series, wide time range | Audit tag design, series cardinality, shard count; fix schema and queries |
| 2 OSS Flux queries slow / long queue | Overly wide `range`, memory-heavy `map`/`join`, many concurrent dashboards | Filter early, pre-aggregate, cap concurrency, budget query memory |
| Cloud returns `429` | Exceeded plan read/write rate quota | Read `Retry-After`, apply backoff, reduce batch/query rate, review official quotas |
| Cloud Serverless returns `ResourceExhausted` | Query exceeded file/partition limit | Split time windows, scan less data, adjust query or tier |
| Client query times out while server looks idle | Heavy query or client/proxy timeout mismatch | Compare server logs vs. client timeouts, measure response bytes, optimize query |
| Flux query fails on InfluxDB 3 | Flux is unsupported in 3.x | Rewrite in SQL or InfluxQL; replace tasks |
| Telegraf v3 writes fail | Wrong plugin/endpoint/token for version, old Telegraf, database mismatch | Verify Telegraf version, `influxdb_v3` ≥1.38, v3 API; or configure compatibility mode cleanly |

Do not treat every failure by bumping timeouts or RAM. Distinguish **semantics/schema**, **retention**, **file count**, **quota**, and **hardware** issues before tuning flags.

## 14. Decision scenarios

**Scenario A — 6 months of telemetry, dashboards only inspect the last 24 hours.**  
A single 3 Core node may fit well if ingest rate, cardinality, HA, and storage meet needs; retention can outlast query window width. Benchmark a real 24-hour query and verify file counts stay safely below default limits rather than trusting the idealized 72-hour figure.

**Scenario B — direct daily analysis across 12 months of raw data.**  
Do not assume Core can execute a single 12-month query; consider Enterprise with historical compaction/indexing, an analytical warehouse, or an aggregation pipeline. Define exact aggregation rules before discarding raw granularity.

**Scenario C — factory running 2.x OSS with hundreds of Flux tasks.**  
Migrating to 3.x is not a simple image swap: Flux will not run, tasks must be reimplemented as appropriate jobs/triggers, retention behaves differently, query grammar changes, and data migration plus verification are required. If 2.x already meets SLAs, staying on 2.x while planning migration around concrete benefits is reasonable.

**Scenario D — Cloud Serverless Free hits a column limit error.**  
This is a **schema/service limit** (e.g., 200 columns/table), not Core's 72-hour limit or TSM series cardinality. Review how Prometheus metrics map to tables/fields; avoid splitting into excessive tables since table-per-bucket caps also apply.

**Scenario E — tracking application SLOs with per-minute alerts.**  
Even when raw metrics are kept for one year, alerts should query a narrow recent window with controlled processing lag; include fallback monitoring if InfluxDB or the collector fails. On-call paging, deduplication, and runbooks belong to the monitoring layer, not solely to the database.

## 15. Production readiness checklist for InfluxDB

1. **Confirm exact version:** 1.x, 2.x, 3 Core/Enterprise; OSS vs. Cloud TSM/Serverless/Dedicated; inspect engine and active flags. Document version, edition, plan, storage engine, and region.
2. **Capture data profile:** measurements/tables, tags, fields, timestamp precision, cardinality, write rate, late data, Telegraf sources, and table width.
3. **Define representative queries:** recent 15m, 24h, weekly, monthly, one day 90 days ago; note JOINs/series grouping; set latency and concurrency SLAs.
4. **Verify retention and query limits:** 1.x RP/shards, 2.x buckets, 3.x database/table retention; Core `--query-file-limit`, Cloud quotas, and per-client timeouts.
5. **Run realistic benchmarks:** cold/warm cache, 5× ingest bursts, concurrent dashboards, file or shard counts, RAM/IOPS, and OOM/timeout/429 errors.
6. **Lock historical architecture:** finalize raw/aggregated tiers and backfill; verify mathematically valid cross-window aggregations.
7. **Verify operations:** tokens/TLS, backup/restore, HA, replica lag, alerts, Telegraf retries, self-monitoring of the instance, and upgrade plan.
8. **Test migrations:** run identical time-range queries on source and target, compare count/min/max/avg by keys, explain differences from precision/timestamps/retention, and rewrite Flux tasks if moving to 3.x.

### Self-check questions

1. **If 3 Core retention is `none`, will a 365-day query definitely succeed?** No. Retention and files read by a single query are two separate limits.
2. **Can InfluxDB 3 Core only read data written within the last 72 hours?** No. A short historical window can still be queried if within retention; the 72-hour rule describes estimated query width under default file settings.
3. **Does doubling `--query-file-limit` make queries twice as fast?** No. Scanning more files consumes more memory and I/O, and risks OOM.
4. **Does InfluxDB 2.x have a hard 72-hour query limit like 3 Core?** No. Its main constraints are retention, shards/index, query controller, host resources, and Cloud quotas if managed.
5. **Since 3 Enterprise supports long history, can you omit `time` predicates?** No. Unbounded queries still trigger massive scans and resource consumption.
6. **Cloud Serverless runs engine 3, so is Telegraf `outputs.influxdb_v3` guaranteed to work?** No. Cloud Serverless uses v1/v2-compatible write APIs, unlike Core/Enterprise's native v3 API.
7. **To compute an overall average from multiple windows with different point counts, should you average the averages?** No. Compute `SUM(sum) / SUM(count)` or use proper weighting.
8. **Can Flux tasks be kept unchanged when upgrading 2.x to 3.x?** No. Replace the logic with SQL/InfluxQL combined with a scheduler/Processing Engine or external system.

## 16. Official documentation to check by version

All URLs below are public InfluxData documentation; operators must select their exact running edition/plan and re-verify on upgrades:

- [Which InfluxDB 3 should I use? — distinguishing Core, Enterprise, Cloud Serverless, Cloud](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [InfluxDB 1 OSS — Hardware sizing guidelines](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/).
- [InfluxDB 1 OSS — Configuration: query management](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB 2 OSS — Configuration options: query concurrency/memory](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
- [InfluxDB 2 OSS — Data retention / shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB Cloud (TSM) — Limits and quotas](https://docs.influxdata.com/influxdb/cloud/account-management/limits/).
- [InfluxDB 3 Core — Query data and ~72-hour span](https://docs.influxdata.com/influxdb3/core/get-started/query/).
- [InfluxDB 3 Core — Configuration options: query-file-limit, gen1-duration](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — SQL basic query with absolute timestamps](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB 3 Core — Data retention and `none`, `0d` rules](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Enterprise — Data retention and table-level retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/).
- [InfluxDB 3 Enterprise — Resource/configuration and storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/).
- [InfluxDB Cloud Serverless — Table/column, file/partition limits, quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
- [InfluxDB 3 Core — Telegraf native v3 and v1/v2 compatibility](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
- [The future of Flux — Flux maintenance mode](https://docs.influxdata.com/flux/v0/future-of-flux/).

**Remember:** choose InfluxDB by **workload + edition + measured limits**. Data age, query width, file count, memory, Cloud quotas, and feature availability are independent questions; only by answering each separately can you design reliable retention, queries, ingestion, and alerting.
