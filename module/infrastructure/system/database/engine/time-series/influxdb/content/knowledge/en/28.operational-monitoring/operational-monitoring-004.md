# Measuring Query Latency, Running Queries, and Timeouts

> **Chapter: Operational Monitoring.** This lesson is part of the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. This lesson focuses on query observability: measuring latency from both client and server sides, counting executing or queued queries, detecting long-running queries, and configuring timeouts to protect resources. Tooling differs by generation: InfluxDB 1.x uses InfluxQL query management; InfluxDB 2.x provides query-controller metrics and the Flux profiler; InfluxDB 3 provides system.queries, query telemetry, and version-dependent concurrency limits.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish query latency, query throughput, active queries, queued queries, and query failure rate.
2. Measure request duration from the application and execution duration inside InfluxDB.
3. Monitor query controller metrics on InfluxDB OSS 2.x.
4. Use SHOW QUERIES and KILL QUERY on InfluxDB 1.x.
5. Use the Flux profiler to separate total query time and per-operator time.
6. Query InfluxDB 3's system.queries to inspect running and recent queries.
7. Read plan_duration, permit_duration, execute_duration, and end2end_duration.
8. Use query telemetry to inspect chunk, cache, and file-read statistics when supported by the edition.
9. Distinguish server-side query timeouts, client deadlines, HTTP/proxy timeouts, and object-store request timeouts.
10. Configure max-concurrent-queries appropriately for workload capacity and version.
11. Design dashboards and alerts for p95/p99 latency, queue depth, active queries, and timeout rate.
12. Execute a runbook when query latency spikes, queues grow, or clients time out.

## 2. Quantities to Measure

A query monitoring system must measure multiple layers. A single duration value is insufficient to pinpoint where a query is slow.

| Quantity | Meaning | Operational Question |
|---|---|---|
| Request latency | Time from when the client sends the request until receiving results or an error | How long must users wait? |
| Plan duration | Time to parse/plan the query on the server | Is the query spending significant time in planning? |
| Queue/permit duration | Time spent waiting for an execution permit | Is the system overloaded on concurrency? |
| Execute duration | Time spent executing the query | Is the query engine processing slowly? |
| End-to-end duration | Total server-side processing time | How long does a query take from start to finish? |
| Active queries | Number of queries currently being processed | How many queries are consuming resources? |
| Queued queries | Number of queries waiting for a slot | Is there a bottleneck at admission/concurrency? |
| Query throughput | Number of queries received or completed per unit time | How many requests is the system handling? |
| Error/timeout rate | Proportion of queries failing or timing out | Are users receiving reliable results? |
| Query memory | Peak or runtime memory usage | Is a query putting pressure on RAM? |

### 2.1. Latency Is Not Execution Time

Suppose a dashboard query takes 8 seconds on the application side. That duration might break down into:

- 200 ms for network and authentication.
- 300 ms for query planning.
- 4 seconds waiting for a slot because the concurrency limit is full.
- 2.5 seconds for execution.
- 1 second for serializing and transmitting results.

If you measure only execute duration, operators see a 2.5-second query and may miss the primary cause: queuing. If you measure only client latency, you know users are waiting a long time but not which layer consumed the time.

Therefore, combine client latency with server-side duration and queue metrics. Compare components over the same time range and using the same query ID when the system provides an identifier.

### 2.2. Use Histograms Instead of Averages Alone

Averages can mask a handful of very slow queries. For instance, 95 queries running in 100 ms and 5 queries taking 8 seconds may produce a modest average, yet affected users still suffer.

Monitor at minimum:

- p50: typical experience.
- p95: threshold within which most queries complete.
- p99: latency tail and rare but very slow queries.
- Max: useful during incident investigation, though sensitive to a single outlier request.

With Prometheus histograms, use `histogram_quantile()` over buckets aggregated by the relevant labels. Do not compute percentiles by averaging per-node percentiles.

## 3. Differences Across InfluxDB Generations

| Generation | Query Monitoring Tools | Managing Running Queries | Timeouts and Concurrency |
|---|---|---|---|
| InfluxDB 1.x | SHOW QUERIES, logs, _internal, and /metrics | KILL QUERY by qid | coordinator query-timeout, max-concurrent-queries, log-queries-after |
| InfluxDB 2.x | /metrics with QC metrics, Flux profiler | No equivalent SHOW/KILL command set for Flux | Client/API timeouts; query controller metrics for active, queueing, and duration |
| InfluxDB 3 Core | system.queries, query plans, and /metrics depending on version | View state via system.queries; check management support by release | --max-concurrent-queries; client/Flight deadlines; do not use v1 query-timeout config |
| InfluxDB 3 Enterprise | system.queries, query telemetry, and metrics | View running queries, recent history, and node info | Concurrency limits; runtime API; timeouts per client/service and deployment policy |

InfluxDB 1.x and 2.x use TSM/TSI; InfluxDB 3 uses DataFusion/Parquet. Consequently, metric names, system table schemas, and concurrency controls differ. Do not copy commands or configurations from one generation to another without verifying the edition and version.

## 4. Measuring Query Latency from the Application Side

Client latency is the metric closest to user experience. Applications should record start time, end time, outcome, and query class.

Python measurement example using a monotonic clock:

```python
from time import perf_counter

started = perf_counter()
try:
    result = client.query(query)
    status = "success"
except Exception:
    status = "error"
    raise
finally:
    elapsed_seconds = perf_counter() - started
    metrics.histogram(
        "influx_query_client_duration_seconds"
    ).observe(elapsed_seconds)
    metrics.counter(
        "influx_query_requests_total",
        labels={"status": status}
    ).inc()
```

This pseudocode illustrates application-level instrumentation; metric names and APIs depend on your metrics library. Use `perf_counter` or a monotonic clock to measure duration so system clock synchronization adjustments do not skew timings.

Record additional metadata with controlled cardinality:

- application or service.
- query class, e.g., dashboard, API, batch.
- database or logical workload if non-sensitive.
- outcome: success, timeout, cancelled, or error.
- client library and HTTP/Flight transport.
- normalized query fingerprint.

Do not attach raw SQL strings containing literals, user IDs, or tokens as Prometheus labels. Query text may contain sensitive data and creates massive cardinality. If individual query investigation is needed, log fingerprints with access controls.

## 5. InfluxDB 1.x: SHOW QUERIES and KILL QUERY

InfluxDB 1.x provides query management for InfluxQL. This is the direct tool for identifying running queries and stopping runaway ones.

### 5.1. Listing Running Queries

```sql
SHOW QUERIES
```

Output columns may include:

| Column | Meaning |
|---|---|
| qid | Query ID used with KILL QUERY |
| query | InfluxQL query text |
| database | Queried database |
| duration | How long the query has been running |
| status | Query status |
| user | Initiating user, if authentication is enabled |

Example output:

```text
qid  query                              database  duration  status   user
---  -----                              --------  --------  ------   ----
37   SHOW QUERIES                                 100368u   running  admin
36   SELECT mean(value) FROM cpu        telegraf  18s       running  app
```

Duration is displayed using InfluxDB time units. Read the suffix carefully rather than assuming every value is in seconds.

### 5.2. Terminating Overloaded Queries

Use the `qid` from `SHOW QUERIES`:

```sql
KILL QUERY 36
```

In an InfluxDB Enterprise cluster, `SHOW QUERIES` output includes the corresponding node/host; when terminating a query on a specific node, use the `KILL QUERY` syntax specifying the host per your running version's documentation.

`KILL QUERY` directly interrupts an executing query. Before killing one, determine whether it is a critical report, scheduled job, or user-facing request. Record the `qid`, database, redacted query text, owner, and termination reason for post-incident review.

### 5.3. Configuring Limits in InfluxDB 1.x

Settings live in the `coordinator` section of InfluxDB OSS 1.x:

```toml
[coordinator]
  max-concurrent-queries = 64
  query-timeout = "30s"
  log-queries-after = "2s"
```

Meaning:

| Option | Effect |
|---|---|
| max-concurrent-queries | Maximum number of queries permitted to run concurrently |
| query-timeout | Maximum duration a query may run before the server terminates it |
| log-queries-after | Duration threshold for logging slow queries |

Default values in InfluxDB 1.x documentation:

- `max-concurrent-queries = 0`: unlimited.
- `query-timeout = 0s`: unlimited query duration.
- `log-queries-after = 0s`: slow-query logging at this threshold disabled.

If `max-concurrent-queries` is exceeded, new queries are rejected and the server returns a `max concurrent queries reached` error. If a query exceeds `query-timeout`, the server kills it and returns `query timeout reached`. When `log-queries-after` is exceeded, the server logs a `Detected slow query` message.

Corresponding environment variable names in InfluxDB OSS 1.x include:

```text
INFLUXDB_COORDINATOR_MAX_CONCURRENT_QUERIES
INFLUXDB_COORDINATOR_QUERY_TIMEOUT
INFLUXDB_COORDINATOR_LOG_QUERIES_AFTER
```

### 5.4. Reading the Slow-Query Log

When `log-queries-after` is enabled, logs may contain:

- Detection timestamp.
- Query text.
- `qid`.
- Database.
- Configured threshold.

Slow-query logs help pinpoint queries exceeding a threshold, but they do not replace latency histograms. Logs capture only queries surpassing the threshold and do not show the latency distribution of all queries.

On systemd-managed hosts, inspect service logs via `journalctl` for your deployed unit name. For file logs, use the server's configured log path.

## 6. InfluxDB 2.x: /metrics and the Query Controller

InfluxDB OSS 2.x exposes the endpoint:

```http
GET http://localhost:8086/metrics
```

The endpoint returns metrics in Prometheus exposition format. You can scrape directly with Prometheus or use Telegraf/an InfluxDB scraper to store metrics in a monitoring system.

### 6.1. Key QC Metrics

Query Controller (QC) metrics break down query states:

| Metric | Meaning | Used to Monitor |
|---|---|---|
| qc_all_active | Queries in all states | Total queries currently managed by the controller |
| qc_compiling_active | Queries currently compiling | Bottlenecks in Flux compilation |
| qc_executing_active | Queries currently executing | Queries consuming execution resources |
| qc_queueing_active | Queries currently queued | Admission bottlenecks or excessive concurrency |
| qc_all_duration_seconds | Histogram of duration across all states | Overall duration distribution |
| qc_compiling_duration_seconds | Histogram of compilation time | Detecting slow compilation |
| qc_executing_duration_seconds | Histogram of execution time | Measuring execution latency |
| qc_queueing_duration_seconds | Histogram of queue wait time | Measuring queue latency |
| qc_requests_total | Total query requests by outcome | Throughput and query success count |

These metrics belong to InfluxDB OSS 2.x. Do not assume these QC metric names exist unchanged in InfluxDB 3.

### 6.2. Getting Active Query Counts

In Prometheus, you can use:

```promql
sum(qc_executing_active)
```

Queued queries:

```promql
sum(qc_queueing_active)
```

Total queries across all states:

```promql
sum(qc_all_active)
```

These metrics are gauges, so read current values directly. Do not apply `rate()` to active count gauges. You can group by `org` if tenant-level analysis is needed, but avoid turning org ID into a high-cardinality label in multi-tenant environments.

### 6.3. Measuring p95 Execution Duration

QC provides the `qc_executing_duration_seconds` histogram. Compute 5-minute p95:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
```

Similarly, p99:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
```

To measure queue wait time:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_queueing_duration_seconds_bucket[5m])
  )
)
```

Do not sum or average per-organization or per-instance percentiles. Aggregate buckets by `le` first, then compute `histogram_quantile` over the aggregated histogram.

### 6.4. Query Request Throughput and Success Rate

Query request rate:

```promql
sum(rate(qc_requests_total[5m]))
```

Successful query rate:

```promql
sum(rate(qc_requests_total{result="success"}[5m]))
```

If the metric carries `result` values other than `success`, inspect the live exposition to confirm exact failure values. Do not guess a specific failure label without checking the deployed version's metrics.

### 6.5. Distinguishing HTTP Request Latency from Query Execution Latency

InfluxDB OSS 2.x provides the HTTP API histogram `http_api_request_duration_seconds`. This metric measures how long the server takes to respond to HTTP requests and may include non-query requests.

To measure the query endpoint, filter by the `path`/`handler` label matching actual metrics. Illustrative example:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_api_request_duration_seconds_bucket{
        path="/api/v2/query"
      }[5m]
    )
  )
)
```

Route or label names may change across releases and request types. Before building dashboards, open `/metrics` and verify `path`, `handler`, and `status` labels. HTTP request duration can also be affected by serialization and network response delivery, so compare it against QC executing duration.

### 6.6. Flux Profiler for Inspecting a Single Query

The Flux profiler analyzes a single script rather than providing an instance-wide dashboard of running queries.

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == "server-01"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
```

- The `query` profiler provides statistics for the entire script.
- The `operator` profiler provides timings and metrics per operator.
- Use the profiler to identify which filter, group, aggregate, or transformation step consumes time.
- Use QC metrics to observe instance-wide query load.

InfluxDB 1.x and 2.x do not share an equivalent `SHOW QUERIES`/`KILL QUERY` command set for Flux. Do not expect `KILL QUERY` to manage Flux queries in InfluxDB 2.x.

## 7. InfluxDB 3: system.queries

InfluxDB 3 Core and Enterprise provide the `system.queries` system table to view recent queries and execution state. This table is system data for observing server activity; do not treat it as a long-term query history archive.

### 7.1. Commonly Used Columns

| Column | Meaning |
|---|---|
| id | Query ID |
| phase | Query phase/state |
| issue_time | Timestamp when the query was submitted |
| query_type | Query type, e.g., sql or influxql |
| query_text | Query contents |
| partitions | Number of partitions involved |
| parquet_files | Number of Parquet files involved |
| plan_duration | Planning duration |
| permit_duration | Time waiting for execution permit/slot |
| execute_duration | Execution duration |
| end2end_duration | Total server-side processing duration |
| compute_duration | Compute duration |
| max_memory | Peak recorded memory |
| success | Whether the query succeeded |
| running | Whether the query is still running |
| cancelled | Whether the query was cancelled |

The schema may expand across releases and storage engines. Before building production dashboards, verify the schema via `information_schema.columns` or inspect actual `system.queries` output on the target server.

### 7.2. Viewing Running Queries

Example:

```sql
SELECT
    id,
    issue_time,
    query_type,
    phase,
    execute_duration,
    end2end_duration,
    max_memory,
    running,
    cancelled
FROM system.queries
WHERE running = true
ORDER BY issue_time DESC
```

This query shows requests still in the running state according to the system query log. You can inspect `query_text` during investigations, but restrict access and redact sensitive literals before exporting to logs or dashboards.

### 7.3. Counting Running Queries

```sql
SELECT count(*) AS running_queries
FROM system.queries
WHERE running = true
```

This is a point-in-time snapshot when querying the system table. If a dashboard polls every 15 seconds, it can miss brief spikes. Combine with metrics scraping or shorter sampling intervals if instantaneous load visibility is needed.

### 7.4. Viewing Recent Slow Queries

```sql
SELECT
    id,
    issue_time,
    query_type,
    phase,
    plan_duration,
    permit_duration,
    execute_duration,
    end2end_duration,
    max_memory,
    success,
    cancelled
FROM system.queries
WHERE issue_time > now() - INTERVAL '15 minutes'
ORDER BY end2end_duration DESC
LIMIT 20
```

Durations are represented using the engine's duration type, often formatted in ISO 8601 such as `PT0.032S`. Verify units before setting thresholds. Do not convert duration strings to seconds by manually slicing characters.

### 7.5. Separating Queue Wait from Execution

A query showing:

- High `plan_duration`: query planning or metadata handling is expensive.
- High `permit_duration`: the query waited for a concurrency admission slot.
- High `execute_duration`: actual execution time is high.
- High `end2end_duration` with low `execute_duration`: inspect planning, queueing, fetching, and other overheads.
- High `max_memory`: the query consumes substantial memory, risking degradation for other queries.

Example:

| Metric | Query A | Query B |
|---|---:|---:|
| plan_duration | 100 ms | 100 ms |
| permit_duration | 4 s | 20 ms |
| execute_duration | 500 ms | 4 s |
| end2end_duration | 4.7 s | 4.2 s |

Query A is slow primarily from waiting for a slot; Query B is slow primarily from execution. Each scenario calls for a different remediation path.

### 7.6. Query Log Size Limits

InfluxDB 3 caps the number of entries retained in the query log. The current option name is `--query-log-max-entries`; the older name prior to 3.11 was `--query-log-size`. The default documented in configuration references is 1,000 entries.

Once the limit is exceeded, older entries are evicted to make room for new queries. If longer-term investigations are needed, export metrics/logs to a separate observability system instead of relying on `system.queries` as permanent storage.

## 8. Query Telemetry in InfluxDB 3 Enterprise

Beyond `system.queries`, Enterprise documentation describes a query telemetry endpoint for detailed execution statistics:

```http
GET /api/v3/query_sql_telemetry
```

Example:

```bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
```

The response may include:

- `query_id`: query identifier.
- `execution_time_us`: execution time in microseconds.
- `chunks`: per-chunk statistics.
- `cache_stats`: hit/miss ratios by cache type.
- `file_stats`: file read statistics.

Use `query_id` to correlate with query logs or traces provided by the system. Query telemetry is helpful when execute duration is high and it is unclear whether time was spent on chunks, caches, or file reads.

Endpoints and telemetry fields depend on edition and version. If the server does not provide this endpoint, rely on `system.queries`, `EXPLAIN ANALYZE`, and available metrics; do not assume all Core builds include full Enterprise query telemetry.

## 9. InfluxDB 3: Concurrency Limits

### 9.1. The max-concurrent-queries Option

InfluxDB 3 Core and Enterprise provide the option:

```text
--max-concurrent-queries
```

This option limits how many queries execute concurrently. Queries exceeding the limit wait in a queue until a slot becomes available.

In InfluxDB 3.12 and later, the default shifted to a finite limit:

max(50, 4 × P)

Where `P` is effective query parallelism, equal to the lesser of available CPU cores and DataFusion threads. In Enterprise, usable core counts also depend on licensing.

Prior to the 3.12 change, default query concurrency was virtually unlimited. When upgrading, test under realistic load and do not assume the server still accepts unlimited parallel queries.

### 9.2. Startup Configuration

Example:

```bash
influxdb3 serve \
  --max-concurrent-queries=64 \
  --node-id=node0 \
  --object-store=file \
  --data-dir=~/.influxdb3
```

This example illustrates the option only; keep node, object store, and data directory flags appropriate to your deployment environment. Do not treat `64` as a universal default for every server. Choose based on CPU, DataFusion parallelism, memory pool, query mix, and benchmarks.

### 9.3. Runtime API on Enterprise

InfluxDB 3 Enterprise provides an API to read, modify, and reset the query concurrency limit:

| Method | Route | Effect |
|---|---|---|
| GET | /api/v3/configure/query_concurrency_limit | Read current limit |
| PUT | /api/v3/configure/query_concurrency_limit | Update limit at runtime |
| DELETE | /api/v3/configure/query_concurrency_limit | Reset to startup value |

Read limit:

```bash
curl --request GET \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer ADMIN_TOKEN"
```

Set limit:

```bash
curl --request PUT \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"max_concurrent_queries":32}'
```

Values below 16 are rejected unless the request includes `force=true`. A value of `0` is invalid; omit the field or pass `null` to restore the startup limit per the API version. This API requires admin privileges and applies only to Enterprise per Server information documentation.

### 9.4. Choosing Concurrency Based on More Than CPU Count

Setting concurrency too high can cause:

- Many queries contending for CPU and DataFusion threads.
- Concurrent heavy queries increasing memory pressure.
- Spikes in object-store/file fetches.
- Rising p95/p99 latency even as more requests are admitted.

Setting concurrency too low can cause:

- Light queries waiting despite idle resources.
- Slow dashboards due to permit/queue duration.
- Lower aggregate throughput than server capacity allows.

Monitor executing count, queued count, permit duration, execute duration, max memory, and CPU. Adjust incrementally and re-measure.

## 10. Timeouts: Distinguishing Layers

Timeouts are not a single configuration setting. A request can time out at the client, proxy, server, or backend storage layer.

| Layer | Meaning | Example |
|---|---|---|
| Client timeout/deadline | Time the application waits for a response | SDK HTTP read timeout or Flight deadline |
| Proxy/load balancer timeout | Time the proxy waits for upstream | Reverse proxy idle/read timeout |
| Server query timeout | Server terminates query after allowed duration | InfluxDB 1.x coordinator query-timeout |
| Admission/concurrency wait | Query waiting for a slot before running | permit duration in InfluxDB 3 |
| Object-store request timeout | Timeout for a single object-store read/write request | --object-store-request-timeout in InfluxDB 3 |
| Write timeout | Time waiting for a write operation | Not a query timeout |

A client timeout error does not prove the server cancelled the query. The client may stop waiting while the server continues processing, depending on transport, driver, and cancellation implementation. After a timeout, check server query logs or metrics to determine whether the query finished, was cancelled, or is still running.

### 10.1. InfluxDB 1.x Timeouts

InfluxDB 1.x has a server-side `query-timeout` in the `coordinator` section. Setting `0` disables the limit; when a query exceeds the threshold, the server stops it and returns `query timeout reached`.

Meanwhile, `max-concurrent-queries` caps parallel running queries. The two options solve different problems:

- `query-timeout` bounds how long one query can hold resources.
- `max-concurrent-queries` bounds how many queries can hold resources simultaneously.

Do not simply raise timeouts when queries slow down. First verify whether queries genuinely need longer execution or are scanning too much data, grouping over excessive series, or returning oversized responses.

### 10.2. InfluxDB 2.x Timeouts

In InfluxDB 2.x, distinguish:

- Timeouts in the client/HTTP stack.
- HTTP server timeouts such as `http-write-timeout`.
- Query execution metrics from QC.
- Compile and execute durations from the Flux profiler.

HTTP options like `http-idle-timeout` or `http-write-timeout` govern connection/response lifecycles; they are not equivalent to an execution limit with InfluxDB 1.x `coordinator query-timeout` semantics.

InfluxDB 2.x has no `SHOW QUERIES`/`KILL QUERY` equivalent for Flux. Use client deadlines, QC metrics, Flux profiler, and logs to investigate. Do not place v1's `coordinator query-timeout` option into a v2 config file.

### 10.3. InfluxDB 3 Timeouts

In InfluxDB 3, distinguish SDK/client deadlines from server concurrency limits. `--max-concurrent-queries` controls how many queries receive slots, not the maximum duration of individual queries.

The Python InfluxDB 3 client can pass a timeout to Flight calls:

```python
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    host="http://localhost:8181",
    database="telemetry",
    token="DATABASE_TOKEN",
)

result = client.query(
    query="SELECT * FROM temperature WHERE time > now() - INTERVAL '1 hour'",
    timeout=5,
)
```

The timeout in the example is 5 seconds and applies to the client's `FlightCallOptions`. This is a client/transport deadline; do not confuse it with an InfluxDB 1.x-style global server-side `query-timeout` option.

In InfluxDB 3 Core/Enterprise, `object-store-request-timeout` governs HTTP requests to object storage. It is not the maximum duration for the whole query, which also encompasses planning, queueing, DataFusion execution, file reads, and serialization.

### 10.4. Tiered Timeouts by Query Type

You can start with workload-tiered defaults and refine using observed p95/p99 latencies:

| Query Type | Reference Starting Timeout | Notes |
|---|---:|---|
| Interactive dashboards | 10 seconds | Users expect fast responses |
| Standard application APIs | 60 seconds | May be longer if the query has a different SLA |
| Mixed development/testing | 2 minutes | Useful when investigating new queries |
| Background reports/ETL | 5 minutes | Analytical queries may require longer runs |

These values are starting recommendations from Cloud Dedicated documentation, not defaults of self-hosted InfluxDB OSS/Core/Enterprise. For self-hosted deployments, set timeouts at the client, gateway, and service per workload SLA.

### 10.5. Retrying on Timeouts

Do not retry immediately and infinitely. If the system is already overloaded, synchronized retries will deepen queues.

Use:

1. Exponential backoff.
2. Jitter to prevent clients from retrying in lockstep.
3. Total operation time cap.
4. Circuit breakers when timeout or error rates spike.
5. Maximum retry count.
6. Idempotency or safeguards ensuring query retries cause no side effects.

`SELECT` queries are usually safer to retry than writes or tasks with side effects. For write requests, understand retry semantics and deduplication before automating retries.

## 11. Designing a Query Monitoring Dashboard

An operational dashboard should include the following panels:

| Panel | Metric or Data Source | Purpose |
|---|---|---|
| Query request rate | qc_requests_total or HTTP query count | Know query load |
| Active queries | qc_executing_active or system.queries running | Queries currently executing |
| Queued queries | qc_queueing_active or permit duration | Detect concurrency bottlenecks |
| Query latency p50/p95/p99 | QC histogram or system.queries duration | Track user experience |
| HTTP latency p95 | http_api_request_duration_seconds | Measure server HTTP response time |
| Query failures | query request result/status or success=false | Detect failures |
| Client timeouts | Application metrics | Know when users hit wait limits |
| Query memory | max_memory in system.queries | Find RAM-hungry queries |
| Query type | query_type SQL/InfluxQL | Separate workloads |
| Node CPU/memory | OS metrics and InfluxDB metrics | Correlate with saturation |

### 11.1. Alert on Trends, Not Just Single Samples

Example alert logic:

- p95 query latency breaches SLO continuously for 5 minutes.
- Queue count > 0 and permit duration steadily increasing.
- Executing query count pinned near the concurrency limit for a sustained period.
- Timeout ratio exceeds baseline.
- Failed query count rises alongside rising CPU or memory.

Do not apply one hardcoded number to all clusters. A 4-core single node has a different baseline than an Enterprise cluster with multiple query nodes. Choose thresholds from SLAs, peak load, and deployment capacity.

### 11.2. Distinguishing Saturation from Demand

A rising active query count is not automatically an incident. If throughput rises proportionally and latency stays flat, the system may simply be serving healthy extra demand.

Signs of saturation typically include:

- Growing queue count.
- Growing permit duration.
- Rising p95/p99 latency.
- Throughput plateauing despite rising request rate.
- CPU or memory approaching limits.
- Rising timeout/error rates.

Observe these indicators together to avoid false-positive alerts.

## 12. Runbook: Query Latency Rising

When p95/p99 rises:

1. Identify the onset time and affected workloads.
2. Check query request rate, active count, and queue count.
3. Compare client latency against server execute duration.
4. Identify common query types, databases, services, and fingerprints.
5. Inspect top queries by `end2end_duration` and `max_memory` if `system.queries` is available.
6. On InfluxDB 2.x, run the Flux profiler on representative queries.
7. On InfluxDB 3, run `EXPLAIN ANALYZE` and inspect query telemetry if available.
8. Review time ranges, filters, group cardinality, aggregate windows, and projections.
9. Correlate CPU, memory, cache, object-store latency, and file counts.
10. Adjust concurrency or memory settings only after identifying the bottleneck.

Do not increase max concurrency as a knee-jerk reaction. If queries are already memory-heavy, running more queries in parallel can trigger OOM faster.

## 13. Runbook: Running or Queued Queries Increasing

### 13.1. InfluxDB 1.x

- Run `SHOW QUERIES`.
- Identify queries with abnormal durations.
- Inspect database, user, and query text.
- If a query is causing overload, evaluate impact before running `KILL QUERY qid`.
- Review coordinator settings and slow-query logs.
- Audit client retries, dashboard refresh intervals, and scheduled jobs.

### 13.2. InfluxDB 2.x

- Scrape `/metrics`.
- Compare `qc_executing_active` against `qc_queueing_active`.
- Inspect `qc_executing_duration_seconds` and `qc_queueing_duration_seconds`.
- Check HTTP query request rates and response statuses.
- Run the Flux profiler on representative queries.
- Review dashboard refresh intervals and check whether Flux tasks overlap on schedules.

### 13.3. InfluxDB 3

- Query `system.queries` with `running=true`.
- Compare `permit_duration` and `execute_duration`.
- Inspect `max_memory`, `query_type`, `issue_time`, and `phase`.
- Check `max-concurrent-queries` and version 3.12+ behavior.
- On Enterprise, read the runtime concurrency limit via the API.
- Check which query nodes or specialized nodes are receiving requests.
- Inspect query telemetry when chunk/cache/file statistics need investigation.

If queues grow while execute duration stays flat, the limit may be too low or traffic may be bursting. If both execute duration and `max_memory` rise together, investigate query plans, file scans, and resource contention before raising concurrency.

## 14. Practice Lab: Measuring Latency and Detecting Query Timeouts

Goal: a CPU dashboard with a 2-second p95 latency target, up to 20 executing queries, and a 10-second application-side timeout.

### Step 1 — Identify a Representative Query

Use the same query, database, time range, and tag filters across all measurement runs. Do not compare two queries with different workloads.

### Step 2 — Measure the Baseline

Record:

- p50, p95, p99 client latency.
- Server execute duration.
- Executing and queueing query counts.
- Success/error/timeout rates.
- CPU and memory.

### Step 3 — Generate Test Load

Increase concurrent clients across steps of 5, 10, 20, and 30. Run each step long enough to collect stable histograms. Do not generate artificial overload in production.

### Step 4 — Observe InfluxDB 2.x

Scrape `/metrics` and monitor:

```promql
sum(qc_executing_active)

sum(qc_queueing_active)

histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
```

### Step 5 — Observe InfluxDB 3

Run:

```sql
SELECT
    count(*) AS query_count,
    avg(execute_duration) AS avg_execute_time,
    max(max_memory) AS peak_memory
FROM system.queries
WHERE issue_time > now() - INTERVAL '5 minutes'
  AND success = true
```

Count running queries:

```sql
SELECT count(*) AS running_queries
FROM system.queries
WHERE running = true
```

### Step 6 — Test Client-Side Timeouts

Set a 10-second timeout on the test client. Use a query with a time range large enough to exceed the deadline in the test environment. After the client reports a timeout, check `system.queries` or server metrics to see whether the query finished, was cancelled, or is still running.

Do not assume a client timeout means the server stopped processing.

### Step 7 — Analyze Results

- If queues grow before execute duration rises: inspect concurrency admission.
- If execute duration rises: inspect query plans, data scans, and compute.
- If the client times out while the server query keeps running: inspect cancellation semantics, transport, and deadlines.
- If the server query finishes yet the client times out: inspect response serialization, proxies, or networking.

### Step 8 — Record SLOs and Configurations

Save baselines, thresholds, timeouts, concurrency limits, version, query fingerprints, and benchmark results. Repeat after every server upgrade or major workload shift.

## 15. Common Operational Pitfalls

| Symptom | Common Misconception | Resolution |
|---|---|---|
| Client timeout | Assuming the server definitely cancelled the query | Check query logs/`system.queries` and cancellation behavior |
| High HTTP p95 | Assuming the query engine is always slow | Compare HTTP latency against execute duration |
| High active count | Assuming overload is always happening | Check queues, throughput, latency, and CPU |
| Growing queue | Blindly raising concurrency | Inspect permit duration, execute duration, and memory first |
| Slow InfluxDB 2.x Flux query | Trying `SHOW QUERIES` or `KILL QUERY` | Use QC metrics, Flux profiler, and client deadlines |
| InfluxDB 3 query timeout | Applying v1 `query-timeout` | Use version-appropriate client/service deadlines and concurrency controls |
| Object store request timeout | Mistaking it for total query timeout | Distinguish backend I/O timeout from client query deadline |
| Old queries missing from query log | Thinking `system.queries` is permanent history | Export metrics/logs to a separate storage system |
| Rising query count | Failing to separate new queries from retries | Cross-check request rate, query IDs, and client retries |
| Rising p99 with flat average | Looking only at averages | Track p95/p99 histograms |

## 16. Production Checklist

- [ ] Correctly identified InfluxDB 1.x, 2.x, or 3.x.
- [ ] Distinguished server query time from client request latency.
- [ ] Configured p50/p95/p99 histograms for critical query workloads.
- [ ] Tracked query request rate and success/error rate.
- [ ] Tracked active query count and queued query count.
- [ ] Separated compile, queue, execute, and end-to-end durations where supported.
- [ ] InfluxDB 1.x has `SHOW QUERIES` and a `KILL QUERY` runbook.
- [ ] InfluxDB 1.x reviewed `max-concurrent-queries`, `query-timeout`, and `log-queries-after`.
- [ ] InfluxDB 2.x scrapes `/metrics` and QC metrics.
- [ ] InfluxDB 2.x uses Flux profiler for representative queries.
- [ ] InfluxDB 3 uses `system.queries` and query telemetry where supported by edition.
- [ ] Verified `max-concurrent-queries` and queueing behavior by version.
- [ ] Configured client/SDK timeouts by workload type.
- [ ] Distinguished object-store timeouts, proxy timeouts, and query deadlines.
- [ ] Eliminated infinite retries on timeouts or overload.
- [ ] Based alerts on SLOs and baselines rather than arbitrary thresholds.
- [ ] Prepared runbooks for rising latency, growing queues, and timeouts.
- [ ] Protected query text so sensitive literals are never exported as metric labels.
- [ ] Checked query log retention and long-term history storage.
- [ ] Benchmarked after changing concurrency, timeouts, or DataFusion threads.

## 17. Version Scope and Compatibility Notes

| Version | Tools / Characteristics to Remember |
|---|---|
| InfluxDB 1.x OSS | `SHOW QUERIES`, `KILL QUERY`; coordinator `query-timeout`, `max-concurrent-queries`, and `log-queries-after` |
| InfluxDB 1.x Enterprise | Per-node `SHOW`/`KILL QUERY`; query management configured on cluster/data nodes |
| InfluxDB 2.x OSS | `/metrics` includes QC active/queueing/executing metrics and duration histograms; Flux profiler |
| InfluxDB 2.10+ | Query request metrics cover legacy `/query` endpoint; check labels for exact release |
| InfluxDB 3 Core | `system.queries`, `--max-concurrent-queries`, client/Flight deadlines |
| InfluxDB 3 Enterprise | `system.queries`, query telemetry, and runtime query concurrency API |
| InfluxDB 3.12+ | `max-concurrent-queries` has a finite default; queries beyond the limit wait for a slot instead of running immediately |

InfluxDB 3 releases may rename options, system table schemas, metrics, and query log behavior. Starting in 3.11, several settings were renamed; old names may remain as deprecated aliases. Before changing production, inspect config options and release notes for the exact running version.

## 18. Conclusion

Measuring query latency and active query counts requires combining client-side metrics with internal InfluxDB telemetry. InfluxDB 1.x offers `SHOW QUERIES`, `KILL QUERY`, and coordinator timeouts. InfluxDB 2.x provides query-controller metrics via `/metrics` and the Flux profiler. InfluxDB 3 provides `system.queries`, query telemetry, and concurrency controls depending on edition/version.

Timeouts must also be layered. InfluxDB 1.x `query-timeout` is a server-side execution limit; SDK/HTTP/Flight timeouts are client-side deadlines; object-store request timeouts apply only to backend storage requests. With InfluxDB 3.12+, finite concurrency limits and queues control parallel query execution, but they do not replace application deadlines. During investigations, separate planning, queue wait, execution, and response time to pinpoint the root cause before adding resources or raising timeouts.

## Official InfluxData References

1. InfluxDB 1 OSS — InfluxQL query management, SHOW QUERIES, KILL QUERY, and coordinator settings: https://docs.influxdata.com/influxdb/v1/troubleshooting/query_management/
2. InfluxDB 1 OSS — Configuration options, max-concurrent-queries, query-timeout, and log-queries-after: https://docs.influxdata.com/influxdb/v1/administration/config/
3. InfluxDB 2 OSS — Internal metrics, QC active/queueing/executing, and duration histograms: https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/
4. InfluxDB 2 OSS — Metrics API, GET /metrics: https://docs.influxdata.com/influxdb/v2/api/metrics/
5. InfluxDB 2 OSS — Optimize Flux queries and Flux profiler: https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/
6. InfluxDB 3 Core — Query system data and recently executed queries: https://docs.influxdata.com/influxdb3/core/admin/query-system-data/
7. InfluxDB 3 Enterprise — Query system data and query telemetry: https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/
8. InfluxDB 3 Core — Configuration options and max-concurrent-queries: https://docs.influxdata.com/influxdb3/core/reference/config-options/
9. InfluxDB 3 Enterprise — Query concurrency limit API: https://docs.influxdata.com/influxdb3/enterprise/api/server-information/
10. InfluxDB 3 Enterprise — Performance tuning and monitoring principles: https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/
11. InfluxDB 3 Cloud Dedicated — Query timeout best practices: https://docs.influxdata.com/influxdb3/cloud-dedicated/query-data/troubleshoot-and-optimize/query-timeout-best-practices/
12. InfluxDB 3 Enterprise — Python client timeout option: https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/python/
13. InfluxDB 3 Enterprise — Release notes, query concurrency behavior in 3.12+: https://docs.influxdata.com/influxdb3/enterprise/release-notes/
