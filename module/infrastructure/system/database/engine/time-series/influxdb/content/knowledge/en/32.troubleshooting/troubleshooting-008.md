# Slow Queries, Out-of-Memory, Timeouts, and Concurrency Bottlenecks

> **Chapter:** Troubleshooting  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — understand how to organize and query time-series data in InfluxDB for metrics, sensors, and events; distinguish tags, fields, timestamps, InfluxDB generations, and appropriate query languages; practice collection with Telegraf, retention, alerting, and operational optimization.

## 1. Identify the Exact Failure Mode

A slow query is not necessarily caused by insufficient CPU. A query can spend time waiting for an execution slot, planning, reading indexes/series, reading blocks or Parquet files, processing in memory, or streaming results back to the client. When multiple queries run concurrently, one resource-heavy query slows down others as well.

| Symptom | Common indicators | Questions to answer |
| --- | --- | --- |
| Slow query | Rising p95/p99 latency; query runs long without error | Is it slow in planning, scanning, aggregating, sorting, or returning results? |
| Out-of-memory / OOM | Query rejected, process restarts, container OOM-killed, swap rises | Is a single query too large or is concurrent load exceeding RAM budget? |
| Timeout | Client/proxy returns deadline exceeded, HTTP timeout, or server reports query timeout | Did the deadline expire at client, proxy, or engine? Was the query actually canceled? |
| Concurrency bottleneck | Queue duration rises, max concurrent queries reached, requests wait even when CPU is below 100% | Is the bottleneck execution slots, memory budget, or downstream object storage? |
| High CPU | One or more cores saturated; heavy aggregate/join/pivot queries | Is it scanning too much data or running non-pushed-down transforms? |
| High I/O | Disk latency, object-store GETs, cache misses, or WAL/compaction contention rises | Is the query reading too many shards, blocks, or Parquet files? |

Distinguish **end-to-end latency** from **execution time**. A user may wait long because the query sits in a queue before running. Conversely, the server may finish quickly while the client receives data slowly due to network, proxy, or a huge response payload.

## 2. Evidence Collection Workflow

Do not bump memory, timeouts, or concurrency immediately upon getting complaints. First capture a reproducible sample and pinpoint the bottleneck.

### 2.1. Record Query Context

For every failing or slow query, record:

- InfluxDB generation, edition, and patch version; whether the query uses InfluxQL, Flux, or SQL.
- Database/bucket, measurement/table, time range, filters/tags, and group/aggregate operations.
- Start time, duration, repetition count, concurrent client count, and response size.
- Query text with tokens/secrets stripped, bind parameters, client timeout, and proxy timeout.
- CPU, RSS/working set, swap, disk latency, file descriptors, network, and object-store latency.
- Query ID, trace/request ID, corresponding logs, and verbatim errors.

Compare a query running alone against the same query under load. If it runs fast alone yet slows under load, prioritize investigating queuing, memory budget, and concurrency rather than rewriting query syntax.

### 2.2. Inspect Running Queries

InfluxDB 1.x/Enterprise v1 supports:

```sql
SHOW QUERIES
```

Results show query ID (`qid`), query text, database, and duration; some newer versions also include status/user. Use the ID to terminate a resource-hogging query:

```sql
KILL QUERY 123
```

Kill only queries confirmed to be anomalous; never use `KILL QUERY` as routine load shedding. In Enterprise clusters, queries running on remote data nodes may require specifying the host per version-supported syntax. <sup>[1]</sup>

With InfluxDB 2.x, inspect logs, `/metrics`, queue duration, and query-controller metrics if exposed by your running version. Verbose Flux logging can be enabled during investigations, weighing log volume and sensitive query text. <sup>[6], [7], [8]</sup>

With InfluxDB 3 Core/Enterprise, use `EXPLAIN`/`EXPLAIN ANALYZE` to obtain logical plans, physical plans, and runtime metrics; check server logs and scanned Parquet file counts. InfluxDB 3 Enterprise also exposes runtime query concurrency limits via its admin API. <sup>[9], [10], [11]</sup>

## 3. Common Causes of Slow Queries

### 3.1. Scanning Too Wide a Time Range

Querying a year of data at one-second resolution can read tens of millions of points per series. Even if a filter picks only one field, without a bounded time range the engine may still touch many shards/blocks/files before aggregating.

Always enforce finite time bounds and start with the shortest window that answers the question. Real-time dashboards usually need minutes or hours; trend reports may need days/weeks but should read downsampled data if raw resolution is unnecessary.

### 3.2. Late or Unselective Filtering

Place selective time and tag/column predicates early to prune the dataset early. Avoid `SELECT` on all fields when only one or two are needed. Avoid broad regexes or unbounded filters when exact values can be matched.

### 3.3. High Cardinality and Excessive Result Groups

Grouping by multiple high-cardinality tags produces many series/table groups. Even if the final row count looks small, the engine must traverse huge numbers of series, index entries, or partitions beforehand. Never group by request IDs, session IDs, UUIDs, or near-unique values without an explicit analytical need.

### 3.4. Heavy Transformations and Oversized Responses

Joins, pivots, maps, reduces, sorts, and unions can retain large volumes of data in RAM or force extra engine passes. Returning millions of rows also burns serialization/network time even after a fast scan. Aggregate server-side, limit columns, limit rows, and paginate or narrow windows when appropriate.

## 4. Diagnosing InfluxDB 1.x with InfluxQL

### 4.1. Using EXPLAIN ANALYZE

InfluxQL supports `EXPLAIN ANALYZE` to execute a `SELECT` and return planning/execution times alongside iterator, cursor, series, and storage block stats. It is a great starting point to separate planning cost from data-read cost. <sup>[2], [3]</sup>

```sql
EXPLAIN ANALYZE
SELECT mean("usage_idle")
FROM "cpu"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z'
  AND "host" = 'db-01'
GROUP BY time(5m)
```

Read the output in order:

1. High `planning_time`: check the count of series/tag sets being enumerated, metadata/index size, and filter predicates.
2. High `execution_time`: check block counts, cursors, iterators, and actual bytes read.
3. Large series/iterator counts: reduce tag groups, add selective filters, or review cardinality.
4. Large block/byte counts: narrow the time range, select only needed fields, or query aggregated/downsampled data.

Never conclude from a single measurement. Run the same query a few times to distinguish cold-cache from warm-cache behavior, noting cache conditions; never drop caches or restart production just to take a cold-cache measurement.

### 4.2. Fix Queries Before Raising Limits

Inefficient query:

```sql
SELECT *
FROM "cpu"
WHERE time >= now() - 30d
GROUP BY *
```

Better-scoped query:

```sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE time >= now() - 1h
  AND time < now()
  AND "host" = 'db-01'
GROUP BY time(5m), "host"
fill(none)
```

The second example reads one field, one host, and one hour of data, aggregating into five-minute buckets. If multiple hosts must be compared, add explicit tag groups rather than `GROUP BY *`. Time range and interval must match chart goals; overly tiny buckets over long ranges create excessive result groups. <sup>[4]</sup>

### 4.3. Query Limits and Terminating Queries

In `[coordinator]`, InfluxDB 1.x provides:

| Setting | Function | Default |
| --- | --- | --- |
| `max-concurrent-queries` | Max concurrent queries | `0` = unlimited |
| `query-timeout` | Max duration before server cancels query | `0s` = unlimited |
| `log-queries-after` | Threshold to log `Detected slow query` | `0s` = disabled |
| `max-select-point` | Max points processed by one `SELECT` | `0` = unlimited |
| `max-select-series` | Max series processed by one `SELECT` | `0` = unlimited |
| `max-select-buckets` | Max `GROUP BY time()` buckets | `0` = unlimited |

Illustrative configuration (tune to actual RAM, CPU, and baseline):

```toml
[coordinator]
  max-concurrent-queries = 12
  query-timeout = "30s"
  log-queries-after = "2s"
  max-select-point = 5000000
  max-select-series = 10000
  max-select-buckets = 20000
```

These limits are guardrails, not query accelerators. Set too low, valid workloads fail; left at `0`, a runaway query can monopolize resources indefinitely. Start from observed baselines, set thresholds with headroom, and inspect logs after changes. <sup>[1], [2]</sup>

## 5. Diagnosing Flux and Memory Pressure in InfluxDB 2.x

### 5.1. Keep Pushdown Operations at the Top of the Pipeline

Flux can push certain operations down to storage to reduce RAM ingestion. Once a non-pushdown function runs, downstream stages may have to process data in memory.

Queries should start with source, range, and static-value filters:

```flux
from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.host == "db-01"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Optimization rules:

- Place `range()` before transformations to bound input data.
- Filter using precomputed static values; avoid string concatenation or dynamic computation inside predicates if it breaks pushdown.
- Avoid overly tiny windows across long time spans; more windows increase compute and memory.
- Minimize `map()`, `reduce()`, `join()`, `union()`, and `pivot()` unless strictly needed.
- When simply assigning a static column value, prefer `set()` over `map()`.
- For multi-day/month reports, build downsampling tasks and query pre-aggregated data instead of scanning raw data.

Example of a dynamic filter that can hinder pushdown:

```flux
region = v.provider + v.region

from(bucket: "metrics")
  |> range(start: -24h)
  |> filter(fn: (r) => r.region == region)
```

Computing the value before the filter keeps the predicate more static than concatenating strings inside the filter expression. Verify pushdown via the profiler because exact pushdown support depends on function combinations and InfluxDB version. <sup>[5]</sup>

### 5.2. Measure Timing and Allocations with Flux Profiler

When a query remains slow after narrowing the time range, use the profiler to separate queue, compile, plan, and execute durations as well as allocations:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.host == "db-01"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

The query profiler reports `TotalDuration`, `QueueDuration`, `PlanDuration`, `ExecuteDuration`, `MaxAllocated`, `TotalAllocated`, and scanned bytes/values. The operator profiler highlights which stage consumes the most time. If queue duration is high while execute duration is low, address concurrency bottlenecks first; if execute and allocations are high, optimize the pipeline or reduce scanned volume. <sup>[5]</sup>

### 5.3. Configure Memory and Queue Limits

InfluxDB OSS 2.x exposes separate settings for per-query memory, total query-controller memory, and queued queries:

| Setting | Meaning |
| --- | --- |
| `query-memory-bytes` | Max memory for a single query |
| `query-initial-memory-bytes` | Initial memory allocated to a query |
| `query-max-memory-bytes` | Total max memory across queries |
| `query-concurrency` | Number of concurrent Flux queries |
| `query-queue-size` | Number of queries permitted to wait in queue |

Illustrative environment configuration:

```bash
export INFLUXD_QUERY_CONCURRENCY=8
export INFLUXD_QUERY_QUEUE_SIZE=16
export INFLUXD_QUERY_INITIAL_MEMORY_BYTES=16777216
export INFLUXD_QUERY_MEMORY_BYTES=67108864
export INFLUXD_QUERY_MAX_MEMORY_BYTES=536870912
```

This example allocates 16 MiB initially and up to 64 MiB per query, within a 512 MiB total budget at concurrency 8. Total memory must accommodate concurrency times initial memory; inconsistent ratios can prevent the controller from granting the intended quota. These values illustrate the math, not default production sizing.

Some InfluxDB 2.x releases changed default Flux query concurrency from 10 to 0 (unlimited). Never assume current limits from outdated docs; inspect your running config and release notes. Setting a finite queue size causes queries exceeding running plus queued slots to be rejected instead of piling up unboundedly. <sup>[6], [7]</sup>

## 6. Diagnosing SQL/InfluxQL in InfluxDB 3

### 6.1. Confirm the Right Query Language

InfluxDB 3 Core supports SQL and InfluxQL; Flux is unsupported. Do not migrate a 2.x Flux pipeline directly to Core expecting to tune away timeouts: rewrite it in SQL or InfluxQL matching your table schema. <sup>[12]</sup>

### 6.2. Use EXPLAIN ANALYZE to Spot Scans and Expensive Operators

```sql
EXPLAIN ANALYZE
SELECT
  room,
  avg(temp) AS avg_temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
  AND time < now()
  AND room = 'Kitchen'
GROUP BY room
```

`EXPLAIN` returns the logical and physical plans without running the query. `EXPLAIN ANALYZE` runs the query and attaches runtime metrics, output rows, and elapsed compute per operator. `EXPLAIN ANALYZE VERBOSE` adds intermediate plans and scanned file lists; use it when diagnosing why a query reads too many Parquet files. <sup>[10], [13]</sup>

When reading the plan:

- Check scan nodes and file/partition counts; excessive files usually indicate a wide time range or fragmented file layout.
- Check whether projections pull only needed columns.
- Check whether filters push down early before aggregate/sort.
- Check whether aggregate/sort produces huge intermediate row counts.
- Compare elapsed compute against total client-observed time; the difference may be queuing, network, or serialization.

### 6.3. Understand Core's `query-file-limit`

InfluxDB 3 Core defaults to `query-file-limit = 432`. With `gen1-duration = 10m`, this corresponds to roughly 72 hours of data in the ideal case; actual span may be lower depending on ingest patterns and file layout. Exceeding the limit returns an error rather than reading unboundedly.

Increasing `query-file-limit` can slow queries, raise memory usage, and trigger heavy object-store GET traffic; the node may OOM. Before raising the limit, narrow time ranges, filter tables/tags, prune columns, aggregate, and query downsampled data. InfluxDB 3 Enterprise adds compaction/reorganization to optimize longer-range queries over the Parquet engine. <sup>[9]</sup>

### 6.4. Tune Memory Pool and Cache

InfluxDB 3 Core/Enterprise uses a DataFusion execution memory pool. Depending on version, the current option name is `--exec-mem-pool-size`; prior to 3.11 it was `--exec-mem-pool-bytes`. The pool defaults to 20% of available RAM. From 3.11 onward, size values require units like `8gb` or percentages like `20%`; do not pass bare integers from older configs.

Example lowering query memory when the host experiences memory pressure:

```bash
influxdb3 serve \
  --exec-mem-pool-size=15% \
  --node-id=node0 \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data
```

This example only shows how to pass the option; in production preserve existing node/object-store parameters and apply configuration via your service manager. Shrinking the pool can make queries slower or fail earlier; enlarging it steals RAM from OS page cache, file caches, and other processes. Adjust incrementally and monitor RSS, swap, and query latency after each step. <sup>[8], [9], [14]</sup>

## 7. Distinguish Timeouts and Query Cancellation

Timeouts can originate at multiple layers:

1. **Client deadline:** SDK, dashboard, or application stops waiting after its configured timeout.
2. **Proxy/load balancer timeout:** connection closes before the server finishes sending the response.
3. **Server query timeout:** engine actively terminates the query per server configuration (InfluxDB 1.x has this setting).
4. **Resource/admission rejection:** query rejected due to exhausted concurrency slots, memory quota, or file/point limits; not strictly a timeout.

When a client reports a timeout, never assume the server canceled the query. Inspect running queries, logs, and metrics; if the query continues consuming resources, use the cancel/kill mechanism supported by your generation/client.

### 7.1. InfluxDB 1.x

Set `query-timeout` in `[coordinator]` to cap how long the server permits a query to run. `0s` means unlimited; `log-queries-after` logs queries crossing the threshold. Use `SHOW QUERIES` to find the `qid` and `KILL QUERY` to stop a specific query. <sup>[1], [2]</sup>

Do not set server timeout lower than legitimate long-running reports; instead, build dedicated queries/downsampling for heavy reports and keep interactive queries bounded to avoid resource exhaustion.

### 7.2. InfluxDB 2.x

Do not mechanically look for InfluxDB 1.x's `query-timeout` in OSS 2.x. OSS 2.x uses query concurrency, memory quotas, and queue sizes; timeouts in SDKs/proxies remain a separate layer. The Data Explorer UI has a Cancel button for active queries; in applications, use client context/deadlines and verify cancellation behavior in your client library. <sup>[6], [7]</sup>

If clients time out while queries are still executing, throttle retries and inspect server load before retrying. Immediate retries can multiply active queries holding execution slots.

### 7.3. InfluxDB 3 Core/Enterprise

`query-file-limit` caps the number of files a query may read, not execution duration. `max-concurrent-queries` caps admission/concurrency, not single-query runtime. If a client/proxy hits its deadline, inspect server logs and runtime metrics to verify whether the query is still running or finished; never assume an HTTP timeout automatically freed engine resources. <sup>[9], [11]</sup>

Set client deadlines by workload class: short dashboards need quick fail-fast behavior; batch reports can run longer and belong on separate jobs/queues. Avoid raising all timeouts across the board because that lets broken queries hold resources longer.

## 8. Handling Concurrency Bottlenecks and Queuing

Concurrency bottlenecks arise when incoming queries outnumber the slots the engine can run within RAM/CPU/IO bounds. Raising concurrency does not always increase throughput: if each query consumes substantial RAM or reads many files, running more concurrently triggers cache churn, swap, and higher latency.

| Generation | Primary mechanism | Notable default behavior |
| --- | --- | --- |
| InfluxDB 1.x | `max-concurrent-queries` in `[coordinator]` | `0` = unlimited; exceeding limit errors with `max concurrent queries reached` |
| InfluxDB 2.x | `query-concurrency` and `query-queue-size` | `0` = unlimited; default Flux concurrency changed from 10 to 0 in release notes |
| InfluxDB 3 Core/Enterprise 3.12+ | `max-concurrent-queries` and admission queue | Finite default limit; excess queries queue for slots rather than running all at once |

In InfluxDB 3, default query concurrency scales with effective parallelism `P` (the lesser of CPU cores and DataFusion threads); current configuration docs cite `max(50, 4 x P)`. From 3.12 onward, queries above the limit enter a queue to wait for slots; setting an explicit value lower than `max(16, P)` emits a startup warning. Too low a value can serialize most queries; observe queues and warnings before tuning. <sup>[7], [9], [11]</sup>

### 8.1. Read Runtime Concurrency Limit in InfluxDB 3 Enterprise

Enterprise's admin API reads the current limit:

```bash
curl --request GET \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer $INFLUX_TOKEN"
```

Set a new limit via PUT:

```bash
curl --request PUT \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"max_concurrent_queries": 32}'
```

Values below 16 are rejected unless `force=true` is passed as a query parameter. Send DELETE to revert to the startup configuration value. This endpoint is Enterprise-only; do not use it on Core. <sup>[15]</sup>

### 8.2. Size Concurrency to Resource Budgets

Set concurrency after measuring average/peak per-query memory and remaining RAM headroom for the engine, caches, OS, and write path. For example, if a heavy query regularly consumes 300 MiB and only 3 GiB is available for query execution, do not configure 32 concurrent queries merely because the host has many CPU cores.

Increase concurrency gradually and watch:

- Queue wait time and waiting query count;
- p95/p99 execution time and end-to-end latency;
- Peak RSS, memory pool usage, swap, and OOMs;
- CPU utilization, disk/object-store latency, and cache hit/miss ratios;
- Rate of rejected queries or client timeouts.

If queues grow alongside memory pressure, reduce concurrency or cap per-query memory. If queues grow while CPU/RAM have headroom, inspect admission settings, DataFusion thread count, and license/edition limits before adding slots.

## 9. Symptom and Remediation Matrix

| Symptom/error | Common cause | First action |
| --- | --- | --- |
| Query slow even when run alone | Wide time range, late filters, scanning many series/files | Narrow time range, field and tag filters; run `EXPLAIN ANALYZE` |
| Slow only with multiple users | Queue, concurrency, or memory contention | Measure queue duration, active queries, memory/query; set admission limits |
| InfluxQL reports `query timeout reached` | Exceeded v1 `query-timeout` | Check `SHOW QUERIES`/logs; optimize query or align timeout with workload |
| InfluxQL reports `max concurrent queries reached` | Exhausted v1 slots | Inspect running queries; kill anomalous queries or tune concurrency carefully |
| Flux query consumes high RAM | Pipeline lost pushdown, join/pivot/map, tiny windows | Move range/filter to top, remove heavy transforms, run profiler |
| Flux query rejected due to memory | Exceeded per-query or total memory quota | Check `query-memory-bytes`, `query-max-memory-bytes`, and concurrency |
| Flux queue grows steadily | Low concurrency or unsuitable queue size | Measure queue/execute durations; reduce load or add slots after checking RAM |
| InfluxDB 3 Core query hits file limit | Reading too many Parquet files or long time range | Narrow time range/filters; check `EXPLAIN`; do not bump file limit immediately |
| InfluxDB 3 Core OOMs after raising file limit | Too many files and object-store GETs spike memory/IO | Restore safe limit, split query into smaller windows |
| InfluxDB 3 memory pool exhausted | Query/aggregate exceeded execution pool | Review memory pool, file cache, and query concurrency; tune budgets individually |
| Queries queue in InfluxDB 3.12+ | Hit `max-concurrent-queries`; queries waiting for slots | Measure queue duration/depth and active queries; do not mistake for timeout |
| HTTP 429 on InfluxDB 3 Enterprise upgraded engine query | File access cache budget exhausted; from 3.12.1 may return 429 if error occurs before first row | Read response body; check `file-cache-size` and total memory budget; do not treat as queue admission |
| Client times out while server CPU stays high | Query may keep running after caller deadline | Check server-side query state/logs; avoid aggressive retries |
| Query returns few rows yet runs long | Heavy intermediate scan/aggregation | Inspect physical plan and scanned file/series counts; push filters/projections earlier |

Do not lump every HTTP 429 into query concurrency: InfluxDB 3 also returns 429 for certain write backpressure conditions. Read the response body and endpoint before picking a fix.

## 10. Active Incident Runbook

1. **Scope the incident:** one query, one dashboard, one database, or the whole instance; record version/edition and query language.
2. **Preserve evidence:** save redacted query text, time range, parameters, request ID, client/proxy deadlines, and error timestamps.
3. **Inspect load:** CPU, RAM, swap, disk, object store, active/queued queries, and concurrent client count.
4. **Reproduce small:** run the same query on a shorter window and fewer columns; compare with the original query.
5. **Measure execution plan:** InfluxQL uses `EXPLAIN ANALYZE`; Flux uses profiler; SQL/InfluxQL 3 uses `EXPLAIN ANALYZE`.
6. **Shed load safely:** pause non-essential jobs/reports, cap client concurrency, or cancel confirmed runaway queries using the proper mechanism.
7. **Fix root cause:** pushdown/filters, time range, group cardinality, projections, downsampling, memory budget, or admission limits.
8. **Verify:** rerun the workload, compare p50/p95/p99, peak memory, queue depth, and row counts; confirm returned data did not change unexpectedly.
9. **Post-incident monitoring:** keep alerts and logging active long enough to confirm non-recurrence; record modified settings and rollback values.

Never restart the database as a first reflex. Restarting erases running query evidence, empties caches, and fails to fix the root cause.

## 11. Preventing Recurrence

### 11.1. Standardize Dashboard and Application Queries

- Require finite time ranges on interactive queries; forbid full-history queries from dashboards.
- Select only required fields/columns; avoid returning huge payloads to filter client-side.
- Use selective tag/column filters and group only along dimensions with controlled cardinality.
- Align aggregate intervals with chart resolution; avoid generating thousands of pointless buckets.
- Use downsampling / continuous aggregations / tasks for long-range reports.
- Set client deadlines and retry policies with backoff; never immediately retry heavy queries after timeouts.
- Separate interactive dashboards from batch reports or heavy analytics if they contend for the same resources.

### 11.2. Set Workload-Aligned Limits

Configure query concurrency, queue size, per-query memory, and total query memory from real measurements. A bounded queue creates controlled backpressure; an unbounded queue piles up requests and degrades latency for every user.

Never copy configuration values verbatim from another machine. The exact same query can consume different amounts of memory depending on cardinality, cache, file layout, time range, engine version, and concurrent query count. Record baselines before and after each change.

### 11.3. Monitor Metrics and Alerts

| Metric | Alert when | Meaning |
| --- | --- | --- |
| Query p95/p99 latency | Sustainably above SLO | Queries or queues are slowing down |
| Queue duration/depth | Continuously rising without draining | Admission limit or processing capacity bottlenecked |
| Query active count | Saturated at concurrency limit for extended periods | Insufficient slots or queries holding slots too long |
| Query memory/peak RSS | Near budget or climbing rapidly | Risk of OOM/swap |
| OOM kill/restart | New event detected | Host/container exhausted available memory |
| Query error/timeout rate | Rising above baseline | Query plan, quota, deadline, or backend issue |
| Parquet files/scan bytes | Spiking for the same query class | Suboptimal file layout or time range/filters |
| CPU, disk, object-store latency | Saturating alongside query latency | Underlying resource bottleneck |

Do not alert on a single slow outlier query. Use sustained windows, baseline-derived thresholds, and grouping by query class/endpoint; redact query text if logs include sensitive data.

### 11.4. Evaluate Changes Using Identical Benchmarks

Whenever editing a query or configuration, test against the same dataset, time range, filters, concurrent client count, and cache state. Compare:

- Queue, planning, and execution times;
- Series/points/files/bytes scanned;
- Returned row count and response size;
- Peak memory, CPU, disk/object-store I/O;
- Timeout, rejection, and retry rates.

If latency drops yet the returned row count changes, verify query logic before declaring the optimization successful.

## 12. Resolution and Handoff Checklist

- [ ] Confirmed InfluxDB generation, edition, patch version, and query language.
- [ ] Recorded redacted query text, time range, parameters, client deadline, and request ID.
- [ ] Distinguished queue wait, planning, execution, and response/network time.
- [ ] Checked running queries, logs, CPU/RAM/swap, disk, and object-store latency.
- [ ] Used generation-appropriate tools: InfluxQL `EXPLAIN ANALYZE`, Flux profiler, or SQL `EXPLAIN ANALYZE`.
- [ ] Narrowed time ranges, pushed filters early, reduced fields/columns, groups, and response size.
- [ ] Checked memory quotas, `query-file-limit`, query concurrency, and queue size per version.
- [ ] Distinguished client/proxy/server timeouts and verified whether queries were canceled.
- [ ] Avoided aggressive retries while old queries might still be running.
- [ ] Changed one parameter at a time, recorded old/new values, and prepared rollback.
- [ ] Verified result correctness after tuning, not just latency.
- [ ] Documented root cause, mitigation, baseline, and alerts preventing recurrence.

### Official References

1. [InfluxDB OSS v1 — Query management](https://docs.influxdata.com/influxdb/v1/troubleshooting/query_management/): `SHOW QUERIES`, `KILL QUERY`, timeouts, slow-query logging, and concurrency.
2. [InfluxDB OSS v1 — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): coordinator query limits, timeouts, and select limits.
3. [InfluxDB OSS v1 — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/): `EXPLAIN ANALYZE`, iterator, and cursor statistics.
4. [InfluxDB OSS v1 — Explore data](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): `GROUP BY` tags, time intervals, and `fill`.
5. [InfluxDB OSS v2 — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/): pushdowns, heavy functions, time ranges, and profiler.
6. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): query memory, concurrency, and queue settings.
7. [InfluxDB OSS v2 — Release notes](https://docs.influxdata.com/influxdb/v2/reference/release-notes/influxdb/): changes to default Flux query concurrency and queue configuration.
8. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/): execution memory pool, cache, CPU, and query bottlenecks.
9. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): `query-file-limit`, memory pool, and `max-concurrent-queries`.
10. [InfluxDB 3 Core — EXPLAIN command](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/): logical/physical plans and runtime metrics.
11. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): execution memory, file cache, and query concurrency.
12. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL support, Flux limitation, and query ranges.
13. [InfluxDB 3 Core — GROUP BY](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/): time windows and grouping.
14. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): query, memory, and CPU bottlenecks.
15. [InfluxDB 3 Enterprise — Query concurrency limit API](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): read, update, and reset runtime concurrency limits.

**Key takeaway:** Troubleshooting slow queries requires measuring the right stage before raising limits. Optimize queries and shrink scanned volume first; only then size memory, timeouts, concurrency, and queues to actual capacity. Each InfluxDB generation has distinct tools and defaults, so always confirm version/edition before applying commands or settings.
