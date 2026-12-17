# Measuring Hot Cache, Cold Cache, and Percentile Latency

> **Chapter:** Performance Optimization  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Designing repeatable query latency measurements in InfluxDB, distinguishing hot/warm/cold caches, computing p50/p95/p99, reading internal metrics, and interpreting results by storage engine. Examples prioritize InfluxDB 3 Core 3.11+ with SQL; later sections compare against TSM in InfluxDB 1.x/2.x.

## 1. Why Measure Caches and Percentile Latency?

A query may execute very quickly on its tenth run yet slowly on its first. Recording only a single run's duration or taking a daily average hides whether delays come from caches, storage, query planning, queues, networking, or concurrency.

A performance measurement must answer four questions:

1. How fast does the query run once data and metadata already reside in frequently accessed memory?
2. How slow is the query when data is not yet cached and must be read from storage?
3. What is the latency distribution across many requests, especially in the p95 and p99 tails?
4. How much time is spent in the client, queues, planning, execution, Parquet/TSM reads, or result transfer?

These concepts are related but distinct:

- **Hot cache:** the working set is loaded in the target cache and accessed repeatedly.
- **Warm cache:** part of the data/metadata is cached; the remainder must still be read from storage.
- **Cold cache:** the measured data is absent from the target cache, forcing reads from deeper storage tiers.
- **Latency:** the duration required for an operation to complete.
- **Percentile:** the position of an observation within a latency distribution; p95 and p99 characterize the slow tail of a workload.

There is no universal button to make every cache on a server cold. InfluxDB's caches, the OS page cache, object-storage caches, proxy caches, and HTTP connections can all affect a single request.

## 2. Distinguishing Cache Layers

A query may traverse multiple storage and cache layers:

~~~mermaid
flowchart TD
    A["Client / connection pool"] --> B["InfluxDB query admission and planner"]
    B --> C["InfluxDB internal cache"]
    C --> D["OS page cache / filesystem"]
    D --> E["SSD / local disk"]
    D --> F["Object storage"]
    C --> G["TSM or Parquet data files"]
    B --> H["LVC / DVC for specialized queries"]
~~~

| Layer | Cached contents | Typical effect | How to verify |
| --- | --- | --- | --- |
| Client/HTTP connection | DNS, TCP/TLS, keep-alive connections | First request may be slower than reused connections | Measure client wall-clock, compare fresh vs. reused connections |
| Query planner/metadata | Schema info, indexes, and plans | Repeated queries can skip setup overhead | Inspect planning duration if exposed by version |
| Storage engine cache | Recently written data or recent data files | Cuts WAL/TSM/Parquet reads from storage | Use engine-appropriate metrics and settings |
| OS page cache | Blocks/files recently read from filesystem | Re-reading files can avoid physical I/O | Monitor RAM, page faults, and disk I/O |
| Object-store/proxy cache | Previously fetched objects or responses | Cuts round-trips and object-storage load | Monitor object-store latency, requests, and bytes |
| Last Value Cache (LVC) | Latest value or last N values per series | Accelerates matching last-value lookups | Compare raw query vs. `last_cache()` |
| Distinct Value Cache (DVC) | Distinct column value combinations | Accelerates metadata/distinct lookups | Compare raw query vs. `distinct_cache()` |

Two key points:

- A query running faster after its first execution does not prove InfluxDB has a general query-result cache. OS page cache, metadata, TLS sessions, or object-store caches may have warmed up instead.
- Never infer a cache hit ratio from a metric name if that metric actually measures memory footprint, snapshot count, or write throughput.

## 3. Hot, Warm, and Cold Are States of a Working Set

Caching only makes sense relative to a specific dataset and query pattern.

For example, a factory monitoring system runs:
- An overview dashboard reading the newest 30 minutes.
- A trend dashboard reading 24 hours.
- A daily report reading data from three months ago.
- Metadata queries listing active `site` and `sensor_id` values.

If the overview dashboard refreshes every 15 seconds, the newest 30 minutes becomes a hot working set. The three-month-old report remains a cold workload even though it hits the exact same database and measurement.

| State | Actual condition | Example |
| --- | --- | --- |
| Hot | Same working set is read repeatedly and sits in the target cache | Repeating the 30-minute overview dashboard query |
| Warm | Cache holds part of the data or metadata | A 24-hour query where the newest 30 minutes are hot and the rest unread |
| Cold | Queried data is absent from the target cache | Querying a Parquet/TSM span never read on a test node |

A first run can only be labeled cold if you know explicitly which caches were cooled. Simply restarting InfluxDB can leave the OS page cache warm. Clearing only InfluxDB caches can leave object-store or proxy caches warm. Always document your exact cold-cache definition in benchmark reports.

## 4. What Do p50, p95, and p99 Represent?

Suppose 1,000 requests are measured and sorted from lowest to highest latency:

- **p50:** the median; roughly half of requests are faster than or equal to this value.
- **p95:** roughly 95% of requests are faster than or equal to this value; the remaining 5% are slower.
- **p99:** roughly 99% of requests are faster than or equal to this value; the remaining 1% are slower.

Example:

| Metric | Latency |
| --- | ---: |
| p50 | 18 ms |
| p95 | 75 ms |
| p99 | 240 ms |
| Maximum | 1,800 ms |

A 18 ms median indicates most queries are quick, yet p99 at 240 ms and max at 1,800 ms reveal slow outliers. Dashboard users experience these as panels intermittently lagging or refreshing unevenly.

### 4.1. Never Replace Percentiles with Means

Mean latency can be skewed by a few outliers while also masking a cluster of very slow requests. Report at least:

- Successful sample count and error/timeout count.
- p50, p95, p99, and maximum.
- Throughput or requests per second.
- Concurrency during measurement.
- Response size or returned row count.
- Query timeout/cancellation rate.

Never average the p95 values across multiple windows and call that the overall p95. Aggregating across windows requires mergeable histogram buckets or properly combined raw samples.

### 4.2. Sample Size Must Be Large Enough

p99 over 100 requests is determined by roughly a single tail sample. Results will swing widely across runs. For a steadier p99 estimate, collect thousands to tens of thousands of samples per workload type, repeat across multiple runs, and keep distinct query classes separate.

Do not mix a single-series query with an aggregation over millions of points in one distribution. Categorize by endpoint, query shape, time range, database, concurrency, and output size.

## 5. Measuring Two Types of Latency Separately

A sound benchmark captures both client-perceived time and server-recorded duration.

**Client wall-clock latency** begins right before sending the request and ends once the full response body is read. It encompasses:
- DNS/TCP/TLS when opening a new connection.
- Network transit to the server.
- Authentication and admission/permit wait.
- Planning and execution.
- Result serialization.
- Network transfer and client body read.

**Server query duration** is recorded internally by InfluxDB during processing. Depending on version, it may break down into planning, permit/queueing, and execution.

| Observation | Interpretation |
| --- | --- |
| Client p95 climbs while server `execute_duration` stays flat | Check network, TLS, proxies, response size, and client |
| Server `plan_duration` climbs | Check cardinality, schema, tag filters, and query planning |
| `permit_duration`/queueing climbs | Likely hitting concurrency caps or resource contention |
| `execute_duration` climbs alongside `parquet_files`/partitions | Query opens many files/partitions or hits slow I/O |
| `execute_duration` climbs alongside high CPU | Query may be compute-bound or concurrency is too high |
| High cold p95, low hot p95 | Cache/storage path has major impact |
| Hot p99 remains high | Likely contention, compaction, GC, queueing, or outlier queries |

Do not compare one benchmark's client latency against server `execute_duration` and claim the server misreports. Those two numbers measure different intervals.

## 6. Preparing the Workload Before Benchmarking

Before measuring caches, fix all variables that could skew results:

1. Record exact InfluxDB version, edition, build, and query language.
2. Record cache, execution memory, thread, storage, and object-store settings.
3. Use identical datasets or partitions equivalent in row count, cardinality, and size.
4. Use identical queries, time ranges, and filters.
5. Keep column counts, data types, returned row counts, and response formats constant.
6. Run the benchmark client from the same host or identical network path.
7. Separate idle-ingest tests from tests with concurrent writes.
8. Record CPU, RAM, swap, disk I/O, network, object-store latency, and background compaction.
9. Run warm-ups separately; exclude warm-ups from statistical samples.
10. Repeat benchmarks over multiple rounds and log timestamps for each round.

Sensor workload example:

~~~sql
SELECT
    sensor_id,
    AVG(temperature_c) AS avg_temp_c,
    MAX(temperature_c) AS max_temp_c
FROM sensor_readings
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
  AND site = 'plant-a'
GROUP BY sensor_id
ORDER BY sensor_id
~~~

Use fixed time ranges across repeated comparisons so every request reads the exact same data slice. If testing realistic sliding-window workloads, isolate them into a separate benchmark group.

## 7. Hot-Cache Latency Measurement Procedure

The goal is to measure performance once the working set is loaded into the target cache.

Procedure:

1. Select a query representative of dashboards or APIs.
2. Run the query several times to populate metadata, data files, and connections.
3. Discard warm-up iterations from samples.
4. Execute at least hundreds to thousands of requests at the chosen concurrency.
5. Consume the entire response body so client latency includes transfer time.
6. Record per-request latency, response bytes, and success status.
7. Compute p50, p95, and p99 per query class.
8. Repeat at expected production concurrency levels.

Do not ramp concurrency within one combined run and pool all samples. Measure sequentially at concurrency 1, 5, 10, 20, or your system's real levels; cache contention and query queueing shift as concurrency changes.

## 8. Cold-Cache Latency Measurement Procedure

Cold-cache benchmarks are harder to reproduce because target caches must be controlled. Choose one method below and document which layer it measures.

### 8.1. Testing Cold Data-File Cache in InfluxDB 3

On a dedicated test node, compare file cache enabled vs. disabled:

- Run the benchmark with default or configured file cache.
- Record results.
- Stop the test node cleanly.
- Start the test node with `--disable-file-cache`.
- Run the exact same query against the same dataset and compare.

This test isolates the impact of InfluxDB 3's internal data-file cache to a degree. It **does not** make OS page cache, filesystem cache, or object-store cache cold. Disabling file cache also does not represent production if production runs with cache enabled.

### 8.2. Testing Cold OS Page Cache

To measure reads hitting physical storage devices, you need a dedicated benchmark host and an OS-specific procedure to drop page cache. Dropping caches can trigger I/O bursts affecting all processes on the machine.

- Perform only on an isolated test machine.
- Never flush page cache or restart storage on production nodes for measurements.
- Record filesystem type, device, object store, and cache state before each run.
- If cold state cannot be guaranteed, label results "first-read" or "uncached-by-InfluxDB" rather than claiming a fully cold run.

### 8.3. Collecting Multiple Meaningful Cold Samples

The very first cold query warms caches for subsequent requests. Therefore, executing 1,000 consecutive queries after one reset does not yield 1,000 cold samples.

To gather multiple cold samples:
- Repeat the cache-clearing cycle in the test environment before each sample; or
- Query equivalent, previously unread data files/partitions while controlling OS/object caches; or
- Report first-read latency across independent runs if stable cold state cannot be maintained.

Never lump the first cold sample with hundreds of subsequent hot samples into one combined p95. That produces an uninterpretable hybrid number.

## 9. Script to Measure Client Latency and Compute Percentiles

The example below uses Python `requests` to query the InfluxDB 3 Core HTTP SQL API. Each sample times from just before sending the request until the response body is fully read.

~~~python
import math
import os
import time
import requests

URL = "http://localhost:8181/api/v3/query_sql"
DATABASE = "telemetry"
TOKEN = os.environ["INFLUXDB3_AUTH_TOKEN"]

QUERY = """
SELECT sensor_id, AVG(temperature_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
  AND site = 'plant-a'
GROUP BY sensor_id
"""

session = requests.Session()
headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
}
payload = {
    "db": DATABASE,
    "q": QUERY,
    "format": "jsonl",
}

def run_once():
    start = time.perf_counter()
    response = session.post(
        URL,
        headers=headers,
        json=payload,
        timeout=60,
        stream=False,
    )
    response.raise_for_status()
    body = response.content
    elapsed_ms = (time.perf_counter() - start) * 1000
    return elapsed_ms, len(body)

def nearest_rank(values, percentile):
    ordered = sorted(values)
    rank = math.ceil(percentile * len(ordered))
    return ordered[rank - 1]

# Warm-up: exclude these runs from statistics.
for _ in range(50):
    run_once()

latencies_ms = []
response_bytes = []

for _ in range(2000):
    latency, size = run_once()
    latencies_ms.append(latency)
    response_bytes.append(size)

print(f"samples={len(latencies_ms)}")
print(f"mean_ms={sum(latencies_ms) / len(latencies_ms):.2f}")
print(f"p50_ms={nearest_rank(latencies_ms, 0.50):.2f}")
print(f"p95_ms={nearest_rank(latencies_ms, 0.95):.2f}")
print(f"p99_ms={nearest_rank(latencies_ms, 0.99):.2f}")
print(f"max_ms={max(latencies_ms):.2f}")
print(f"avg_response_bytes={sum(response_bytes) / len(response_bytes):.0f}")
~~~

This example runs sequentially over one reused HTTP session; it does not simulate concurrency. When production runs concurrent queries, use a load generator supporting concurrency while preserving per-request raw latency collection.

For cold-cache tests, never run the loop above claiming every sample is cold. Apply an explicit reset/separate-partition step before each cold sample or report first-read latency across independent runs.

## 10. Reading `system.queries` in InfluxDB 3 Core

InfluxDB 3 Core exposes the `system.queries` table showing recent queries and processing durations. It is useful for analyzing individual requests but represents transient in-memory state; do not treat it as durable percentile history.

Example:

~~~sql
SELECT
    issue_time,
    query_type,
    phase,
    partitions,
    parquet_files,
    plan_duration,
    permit_duration,
    execute_duration,
    end2end_duration,
    max_memory,
    success
FROM system.queries
WHERE issue_time >= now() - INTERVAL '15 minutes'
ORDER BY issue_time DESC
LIMIT 100
~~~

Commonly used columns:

| Field | Interpretation |
| --- | --- |
| `issue_time` | Timestamp when query was submitted |
| `query_type` | `SQL`, `InfluxQL`, or recorded query type |
| `phase` | Execution phase |
| `partitions` | Number of partitions involved |
| `parquet_files` | Number of Parquet files accessed |
| `plan_duration` | Planning duration |
| `permit_duration` | Time spent waiting for execution permit |
| `execute_duration` | Execution duration |
| `end2end_duration` | Server-recorded end-to-end query duration |
| `max_memory` | Peak memory recorded for the query |
| `success` | Whether the query succeeded |

Durations appear as ISO-8601 durations, such as `PT0.033115S`. Parse them consistently into seconds or milliseconds before comparing.

### 10.1. Interpreting Planning, Permit, and Execution

- Rising `plan_duration`: inspect query complexity, series/partition counts, schema, and filters.
- Rising `permit_duration`: queries may be waiting on resources or concurrency caps.
- Rising `execute_duration`: focus on data scans, compute, memory, disk/object-store, and query shape.
- `end2end_duration` grows without matching `execute_duration` growth: examine planning/permit and other server stages.
- `parquet_files` jumps sharply: the query opens more files, adding I/O and memory overhead.
- High `max_memory` alongside slow queries: check aggregations, sorts, joins, cardinality, and execution memory pool.

Do not infer cache hits/misses solely from `parquet_files`. Accessed file count does not reveal whether those files came from RAM or object storage.

## 11. Measuring Cache and Query Latency in InfluxDB 1.x

InfluxDB 1.x uses the TSM storage engine. Writes pass through the WAL and in-memory cache; the cache snapshots to TSM files. Queries merge data sitting in cache with data in TSM files.

Crucial distinction: TSM cache is part of the write/storage path, not a general query-result cache. Therefore, `memBytes` is not hot query cache size, and `cacheAgeMs` is not time since last query.

### 11.1. `tsm1_cache` Metrics

InfluxDB 1.x can write runtime metrics to the `_internal` database. Key fields:

| Field | Meaning |
| --- | --- |
| `memBytes` | Memory footprint of TSM in-memory cache |
| `diskBytes` | Size of snapshots on disk |
| `cacheAgeMs` | Elapsed time since last snapshot when metric was recorded; reflects write cache activity |
| `snapshotCount` | Number of active snapshots |
| `cachedBytes` | Bytes written into snapshots |
| `WALCompactionTimeMs` | Duration commit lock was held while compacting snapshots |
| `writeDropped` | Writes dropped due to timeouts |
| `writeErr` | Failed writes |
| `writeOk` | Successful writes |

InfluxQL example:

~~~sql
SELECT
    max(memBytes) AS cache_mem_bytes,
    max(diskBytes) AS snapshot_disk_bytes,
    max(cacheAgeMs) AS cache_age_ms,
    max(snapshotCount) AS active_snapshots
FROM "_internal"."monitor"."tsm1_cache"
WHERE time > now() - 1h
GROUP BY time(1m), path
~~~

Monitor snapshot rate, `memBytes`, `diskBytes`, and `snapshotCount` together. If data enters cache faster than snapshots/compaction drain it over extended periods, cache builds up and pressures writes.

InfluxData recommends against writing `_internal` directly on busy production clusters because self-monitoring overhead adds load. In production, scrape metrics to an external monitoring system via Telegraf or Prometheus-compatible monitoring.

### 11.2. Query Executor Does Not Expose Direct p95

`_internal.monitor.queryExecutor.queryDurationNs` is cumulative wall time across queries, not a per-request histogram. Counter differences show total query time over an interval, yet cannot yield accurate p95/p99.

To obtain p95/p99, measure per-request latency at the client or collect histograms with proper buckets at the HTTP/monitoring layer.

## 12. Measuring Latency in InfluxDB OSS 2.x

InfluxDB OSS 2.x still uses the TSM storage engine. WAL, in-memory cache, TSM files, and TSI continue to govern the read/write path. Do not transfer InfluxDB 3 file-cache terminology directly to InfluxDB 2.

InfluxDB OSS 2.x exposes a `/metrics` endpoint in Prometheus exposition format. Scrape it with Prometheus or Telegraf and store histograms/counters over time.

Relevant metrics include:

- `http_api_request_duration_seconds_bucket`: HTTP API request duration histogram.
- `http_query_request_count`: query request count.
- `http_query_response_bytes`: query response byte count.
- `qc_executing_duration_seconds_bucket`: histogram of query time in executing state.
- `qc_queueing_duration_seconds_bucket`: histogram of query time in queueing state.
- `qc_requests_total`: query requests by outcome.

PromQL example calculating p95 query execution time:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
~~~

p99 example:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
~~~

These are percentiles of the query controller's execution histogram and exclude full client response transfer time. To track end-to-end HTTP request handling on the server, use the HTTP request duration histogram filtered by the query endpoint's path/method labels exported by your version:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_api_request_duration_seconds_bucket{
        path="/api/v2/query",
        method="POST"
      }[5m]
    )
  )
)
~~~

Label/path names can vary by version or compatibility endpoint. Inspect actual `/metrics` output before building dashboards; never assume every build exports identical labels.

## 13. InfluxDB 3 Core: File Cache for Parquet

InfluxDB 3 Core uses Parquet files and object-store/local-file storage. Its query path maintains an in-memory data file cache for frequently accessed files.

In InfluxDB 3.11 and later, current options are:

- `--file-cache-size`: total budget for the in-memory data file cache; default 20% of available memory.
- `--file-cache-recency`: age window of recent data considered for caching; default 5 hours.
- `--disable-file-cache`: disables the in-memory data file cache; enabled by default.

Configuration example:

~~~bash
influxdb3 serve \
  --file-cache-size=4gb \
  --file-cache-recency=5h \
  --object-store=file \
  --data-dir=/var/lib/influxdb3
~~~

Option names changed in InfluxDB 3.11:
- `--file-cache-size` replaces legacy `--parquet-mem-cache-size`.
- `--file-cache-recency` replaces legacy `--parquet-mem-cache-query-path-duration`.
- `--disable-file-cache` replaces legacy `--disable-parquet-mem-cache` and alias `--disable-data-file-cache`.

New names are unrecognized on pre-3.11 releases. When upgrading configs, check your version before renaming flags. Size values require explicit units such as `gb`, `mb`, or `%`.

### 13.1. Choosing Recency Based on Actual Queries

`file-cache-recency` is evaluated against timestamps of data inside the file, not simply when the file was last read.

Examples:
- Dashboards typically read the last 2 hours: a 5-hour recency covers the working set.
- Reports reading 30 days: most files older than 5 hours fall outside the recency window.
- Random historical queries: expanding file cache size may yield little gain if the working set is huge and shifting.

Do not enlarge caches merely because one cold query is slow. Check `parquet_files`, partition count, data volume, and object-store latency first.

### 13.2. Balancing RAM

`--file-cache-size` budgets only the file cache; the execution memory pool, WAL buffer, metadata, LVC, DVC, and OS page cache also require RAM.

When total demand exceeds memory:
- Cache gets pruned aggressively and hot-cache efficiency drops.
- OS reclaims page cache.
- Swapping or OOMs can occur.
- p99 spikes even while p50 stays healthy.

Never sum configured percentages into one monolithic RAM budget while ignoring process and OS overhead. Track RSS, available memory, swap, cache pruning, and query `max_memory`.

## 14. Last Value Cache in InfluxDB 3 Core

LVC stores the latest N field values for each key-column combination. It suits queries such as:
- Latest value per sensor.
- Last N readings per device.
- Current state of each host or machine.

Example creating an LVC:

~~~bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --key-columns site,sensor_id \
  --value-columns temperature_c,humidity_pct \
  --count 1 \
  --ttl 30m \
  sensorLastCache
~~~

Querying LVC via SQL:

~~~sql
SELECT
    site,
    sensor_id,
    temperature_c,
    humidity_pct,
    time
FROM last_cache('sensor_readings', 'sensorLastCache')
WHERE site = 'plant-a'
~~~

LVC helps only when queries align with configured columns and intent. `last_cache()` is an SQL function; InfluxQL does not support it.

Key columns are usually tags identifying series, though InfluxDB 3 Core also permits String, Integer, Unsigned Integer, and Boolean types. `count` accepts values 1 to 10 (default 1); default TTL is 4 hours. Value columns are usually fields, though tags are allowed.

### 14.1. Estimating LVC Size

Key-column cardinality is the product of distinct values across key columns. Estimated cached rows:

~~~text
number_of_rows = key_column_cardinality × count
~~~

Example:
- 200 sites.
- 500 sensors per site.
- `count=3`.

Combined cardinality can reach 100,000 keys; the cache may hold roughly 300,000 rows, excluding structural and value overhead. Never include ultra-high-cardinality tags in key columns unless queries require them.

LVC lives in memory and flushes on server stop. InfluxDB 3 Core documentation notes that historical data loads upon cache creation and reloads upon server restart; nevertheless, loading/warming takes time. Verify cache state and do not assume the very first query after restart hits hot-cache latency.

## 15. Distinct Value Cache in InfluxDB 3 Core

DVC stores distinct values across one or more columns. Useful for:
- Listing active sites or sensors.
- Populating dashboard dimension lists.
- Distinct metadata queries across column groups.
- Lookups such as country/city or building/floor/room pairs.

Create DVC:

~~~bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --columns site,sensor_id \
  --max-cardinality 10000 \
  --max-age 24h \
  sensorDimensions
~~~

Query DVC:

~~~sql
SELECT
    site,
    sensor_id
FROM distinct_cache('sensor_readings', 'sensorDimensions')
WHERE site = 'plant-a'
~~~

`distinct_cache()` is SQL-only; InfluxQL does not support it.

### 15.1. Cardinality and Post-Restart Data

DVC enforces `max-cardinality` and `max-age` limits. Higher cardinality consumes more RAM and can slow DVC queries. Null counts as a distinct value inside the cache.

DVC is an in-memory cache. Stopping the server flushes it; after restart, values repopulate as new writes arrive. Consequently, there can be a window where historical values have not yet reappeared in DVC. If applications require complete lists immediately after restart, implement a fallback query to the base table or wait for repopulation.

## 16. Reading Cache Configuration

InfluxDB 3 Core provides system tables to inspect configured caches.

CLI examples:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches

influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
~~~

Cross-check:
- Is the cache attached to the right database and table?
- Do key/value columns match queries?
- Are `count`, TTL, `max-age`, and `max-cardinality` appropriate?
- Are redundant overlapping caches wasting RAM?
- Do queries explicitly invoke `last_cache()` or `distinct_cache()`?

Do not assume creating a cache automatically accelerates ordinary queries. Queries must explicitly call the matching SQL function and cache name.

## 17. Comparing Hot/Cold Against Standard Queries and Specialized Caches

When benchmarking InfluxDB 3 Core, separate query types:

| Query | Execution path | Measurement goal |
| --- | --- | --- |
| Repeated `SELECT ... FROM sensor_readings` | Standard SQL scan, eligible for file cache | Hot/cold data-file behavior |
| Query over recent time range | Reads recent Parquet files | File-cache recency |
| Query over historical time range | Reads files outside recency window | Historical/cold reads |
| `SELECT ... FROM last_cache(...)` | LVC | Last-value lookup |
| `SELECT ... FROM distinct_cache(...)` | DVC | Distinct metadata lookup |

For fair comparisons:
- Never pit a 1-hour raw scan against an LVC query returning one value.
- Hold series count, row count, and output size equivalent when comparing two file-cache configs.
- Explicitly note which queries use cache functions.
- Measure cold and hot separately.
- Measure both latency and rows/bytes to avoid misleading speedups from smaller payloads.

LVC/DVC are targeted optimizations for specific query shapes, not full dataset replacements or general query-result caches.

## 18. Recommended Benchmark Matrix

A compact matrix isolates bottlenecks without changing too many variables at once:

| Round | InfluxDB 3 cache | Query | Concurrency | Objective |
| --- | --- | --- | ---: | --- |
| A | File cache enabled | Raw query, first run | 1 | First-read baseline |
| B | File cache enabled | Same query repeated | 1 | Hot file-cache latency |
| C | File cache disabled | Same query | 1 | Isolated impact of file cache |
| D | File cache enabled | Raw query | 10 | Hot cache under concurrent load |
| E | File cache enabled | Historical query outside recency | 1 | Cold/historical read |
| F | LVC enabled | Last-value query | 1 | LVC latency |
| G | DVC enabled | Distinct query | 1 | DVC latency |

Execute multiple iterations per round with proper warm-ups and record both server and client latencies. Round A is not automatically fully cold because OS page cache and object-store caches may already be warm. Label states accurately instead of calling every first run cold.

Change one parameter at a time, such as file cache size, recency, or concurrency. Changing cache, threads, memory pool, and queries together prevents attributing causality.

## 19. Analyzing Results and Root Causes

Common result patterns:

| Result | Possible cause | Investigation step |
| --- | --- | --- |
| High cold p95, low hot p95 | Storage/object-store reads dominate | Check file cache, disk/object latency, and working set |
| Good hot p95, very high p99 | Some requests hit queues, compaction, or contention | Correlate query concurrency, `permit_duration`, CPU, and I/O |
| p50/p95/p99 all rise together | Underlying capacity dropped or workload shifted | Inspect CPU, RAM, disk, network, and query shape |
| High `plan_duration` | Planning/cardinality/metadata | Inspect tag filters, series count, schema, and partition count |
| High `permit_duration` | Query admission/queueing | Inspect concurrency, query caps, and request bursts |
| High `execute_duration` | Compute or I/O | Inspect file counts, partitions, `max_memory`, and storage |
| `parquet_files` rises alongside p95 | Queries open many files | Narrow time range, inspect compaction/partitioning strategy |
| p99 rises during concurrent writes | CPU, I/O, memory, or compaction contention | Run mixed workload and monitor resources |
| LVC fast yet missing post-restart values | Cache still warming/reloading | Check cache status and warm-up duration |
| DVC missing distinct values | Not yet repopulated post-restart or `max-age`/cardinality | Fall back to base table, check cache config |

Do not reflexively increase cache size when p95 climbs. If the bottleneck sits in the query planner, cardinality, or response serialization, adding file-cache RAM yields little difference.

## 20. Common Pitfalls When Measuring Caches

1. Calling the first query run cold even when OS page cache or object-store caches are warm.
2. Measuring warm-ups and folding them into percentiles.
3. Mixing cold and hot samples inside the same p95.
4. Reporting only mean or median without p95/p99.
5. Comparing queries with unequal result sizes.
6. Comparing server execution duration directly against client wall-clock as identical metrics.
7. Treating TSM `memBytes` as a query cache hit metric.
8. Using cumulative `queryDurationNs` to derive p99.
9. Assuming LVC/DVC accelerate queries that do not call the SQL cache functions.
10. Raising file cache, execution memory, and concurrency together so causality disappears.
11. Oversizing caches until the OS starves or swaps.
12. Dropping OS page cache in production to run cold benchmarks.
13. Treating `system.queries` as durable historical storage.
14. Computing overall percentiles by averaging batch percentiles.

## 21. Post-Optimization Operational Process

After settling on a configuration:
- Document InfluxDB version, cache, storage, and query configs.
- Archive benchmark scripts, dataset versions, query texts, and sample counts.
- Record before/after p50/p95/p99 values.
- Monitor memory, cache pruning, swap, and I/O during peak windows.
- Re-benchmark periodically as retention, cardinality, or hot/cold ratios shift.
- Set p95/p99 alerts per query class instead of one global threshold across all dashboards.
- Maintain separate baselines for interactive queries, reporting queries, and metadata queries.

A change counts as an improvement only when latency improves while error rates, write throughput, memory pressure, and sibling workloads remain acceptable.

## 22. Practice Exercises with Answers

**Exercise 1 — Which Cache Is Warm?** A query runs faster on its second run than its first. Can you conclude InfluxDB has a query-result cache?

**Answer:** No. Connection reuse, planner/metadata caches, OS page cache, file cache, or object-store caches can all speed up the second run. Isolate the exact cache layer with targeted tests.

**Exercise 2 — TSM Cache.** What does `memBytes` in `tsm1_cache` measure?

**Answer:** Memory consumed by the TSM in-memory cache in the storage engine. It is not a query-result cache size or cache hit ratio.

**Exercise 3 — Percentiles.** What does p95 = 120 ms mean?

**Answer:** Approximately 95% of samples finished in 120 ms or less; the remaining 5% took longer.

**Exercise 4 — Sample Size.** You have 100 requests and report p99 = 900 ms. Why be cautious?

**Answer:** p99 across 100 requests is essentially governed by a single tail sample, causing high variance and insufficient stability for production decisions.

**Exercise 5 — Client vs. Server.** Client p95 increases while InfluxDB 3 `execute_duration` stays constant. What should you inspect?

**Answer:** Network, TLS, proxies, queue/permit waits, response serialization, response byte size, and client connection pools.

**Exercise 6 — File Cache.** Dashboards read only the newest 15 minutes, yet `file-cache-recency` is configured too short. What can happen?

**Answer:** Required Parquet files may fall outside the recency window and miss the file cache even when cache capacity remains free.

**Exercise 7 — LVC.** You have 1,000 key combinations and `count=5`. Approximately how many cached rows are needed?

**Answer:** Roughly 5,000 rows (`key_column_cardinality × count`); actual RAM also depends on overhead and value sizes.

**Exercise 8 — DVC.** After a restart, DVC does not list all historical values yet. What should you check?

**Answer:** DVC is an in-memory cache and can miss values until fresh writes arrive; check `max-age`, `max-cardinality`, and fall back to the base table when immediate completeness is required.

**Exercise 9 — p99 Under Load.** p50 holds at 20 ms while p99 climbs from 100 ms to 900 ms as concurrency increases. What does this suggest?

**Answer:** Most queries remain fast, while a subset queues or contends for resources. Inspect queue/permit waits, I/O, CPU, memory, and compaction.

**Exercise 10 — Choosing Metrics.** InfluxDB 2.x exposes `/metrics` histogram `qc_executing_duration_seconds_bucket`. How can you compute p95?

**Answer:** Run `histogram_quantile(0.95, sum by (le) (rate(qc_executing_duration_seconds_bucket[5m])))` in a Prometheus-compatible query engine.

## 23. Benchmark and Production Checklist

| Item | Question | Pass criteria |
| --- | --- | --- |
| Version | Identified TSM vs. InfluxDB 3 Core/Enterprise? | Uses accurate cache names and semantics |
| Workload | Queries, time ranges, result sizes, and concurrency fixed? | Apples-to-apples comparison |
| Cold state | Defined exactly which caches were cooled? | First runs not casually mislabeled cold |
| Hot state | Separate warm-up excluded from samples? | Hot percentiles free of warm-up bias |
| Client latency | Measured until full response body read? | Includes data transfer time |
| Server latency | Distinguished planning/permit/execution? | Knows where server time goes |
| Sample count | Enough samples for p95/p99? | Thousands or tens of thousands for steadier p99 |
| Percentiles | Reported p50/p95/p99 and max? | Not reporting mean alone |
| InfluxDB 1.x | Tracked `tsm1_cache` and query executor accurately? | No confusion between write cache and query cache |
| InfluxDB 2.x | Scraped `/metrics` histograms? | p95/p99 derived from proper histograms |
| InfluxDB 3 Core | Inspected `system.queries` and cache system tables? | Uses exact query durations and cache metadata |
| File cache | Size/recency aligned with working set? | No memory pressure |
| LVC | Key columns, value columns, `count`, TTL reasonable? | `cardinality × count` within budget |
| DVC | `max-cardinality` and `max-age` reasonable? | Unnecessary dimensions excluded |
| Storage | Monitored disk/object-store latency? | Cold-read bottlenecks understood |
| OS | Monitored available memory, swap, and page cache? | No RAM exhaustion |
| Mixed workload | Tested writes and queries simultaneously? | p99 meets SLA under real load |
| Safety | Cold-cache tests run in isolated environments? | Never cools production caches |
| Reproducibility | Saved configs, queries, datasets, and raw samples? | Repeatable and auditable |

## 24. Official References

1. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/) — baseline, memory pool, file cache, threads, monitoring, and validation.
2. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `file-cache-size`, `file-cache-recency`, pre/post-3.11 option names, and query file limits.
3. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/) — `system.queries`, `plan_duration`, `execute_duration`, `end2end_duration`, `parquet_files`, and `max_memory`.
4. [InfluxDB 3 Core — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/) — LVC configuration, key cardinality, `count`, TTL, and queries.
5. [InfluxDB 3 Core — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/) — DVC configuration, `max-cardinality`, `max-age`, and memory limits.
6. [InfluxDB 3 Core — Query a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/query/) — `last_cache()` SQL function.
7. [InfluxDB 3 Core — Query a Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/query/) — `distinct_cache()` SQL function.
8. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL, in-memory cache, TSM, TSI, and query merging.
9. [InfluxDB OSS v2 — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — `/metrics`, HTTP request histograms, and query-controller histograms.
10. [InfluxDB 1 OSS — Internal measurements](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/) — `tsm1_cache`, `queryExecutor`, runtime metrics, and production caveats for `_internal`.

> **Measurement principle:** identify the exact cache layer, measure hot and cold separately, record per-request timings, compute p50/p95/p99 from adequate samples, and correlate client wall-clock times with server query durations. Tune caches only after confirming whether the bottleneck lies in data files, OS/storage, planning, queueing, or execution.
