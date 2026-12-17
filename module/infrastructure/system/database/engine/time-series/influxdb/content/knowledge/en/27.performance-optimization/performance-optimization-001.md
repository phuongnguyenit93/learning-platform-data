# Determining Write Load, Query Load, Target Latency, and Concurrency

> **Chapter:** Performance Optimization. **Scope:** quantifying InfluxDB workloads before sizing servers or tuning the engine; measuring write load, read load, latency, and concurrency; building percentile-based SLOs; designing benchmarks with representative data and queries. The content distinguishes InfluxDB 1.x/2.x TSM from the InfluxDB 3 engine based on WAL, Parquet, and DataFusion.

You cannot size InfluxDB solely from the number of devices or points per second. Two systems both ingesting 10,000 points/s can have very different resource costs if one writes small points with few tags and only runs a handful of aggregate queries, while the other writes many fields, has high tag cardinality, runs continuous dashboards, and executes heavy historical queries.

The sizing exercise must answer four questions with numbers:

1. **Write load:** how many points per second, how many Line Protocol bytes, how many requests/batches, how many writers, and how long do peaks last?
2. **Query load:** how often does each query class run, what time range does it read, how many series/tables/columns does it filter, how many rows does it return, and how much CPU/RAM/I/O does it consume?
3. **Target latency:** what p50/p95/p99 targets must write acknowledgment, query response, and data freshness meet?
4. **Concurrency level:** during peak hours, how many write requests and queries run simultaneously; how long do they wait in queues, and do they contend for CPU, RAM, disk, or object storage?

There is no single points/s or query concurrency number that fits every deployment. Quantify the workload, set SLOs, benchmark on a production-like configuration, and only then scale resources or tune engine parameters.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish point rate, write request rate, byte rate, active series, and series cardinality.
2. Calculate average write load, peak load, and batch size from device counts and reporting intervals.
3. Classify query load across dashboards, alerts, APIs, ad-hoc queries, and batch analytics.
4. Estimate data scanned and result size for each query class.
5. Define write latency, query latency, and data freshness SLOs using percentiles.
6. Use Little's Law to estimate concurrent in-flight requests.
7. Build a workload mix covering write-only, query-only, and mixed workloads.
8. Design benchmarks with warm-up, ramp-up, peak, soak, and recovery phases.
9. Interpret CPU, RAM, disk I/O, network, queue, WAL, and cache metrics.
10. Distinguish query/concurrency limits across InfluxDB 1.x, 2.x, and 3.x.
11. Choose batch sizes tailored to the TSM or InfluxDB 3 engine instead of applying a universal value.
12. Identify bottlenecks caused by cardinality, schema, time range, aggregation, and query fan-out.
13. Create a capacity plan with headroom and growth forecasting.
14. Establish an investigation runbook when throughput drops or p95/p99 rises.

## 2. Building the Workload Model

### 2.1 Separating Load Sources

List every component writing data to or querying InfluxDB:

| Source | Activity pattern | Primary impact |
|---|---|---|
| Telegraf agents | Send metrics periodically | Write throughput, batching, writer count |
| Sensor gateway | Send telemetry per event or batch | Bursts, out-of-order data, network |
| Application SDK | Write events/metrics from applications | Write concurrency, payload size |
| Grafana dashboards | Refresh panels periodically | Query rate, time range, fan-out |
| Grafana alert rules | Evaluate on an interval | Steady query rate, stable latency |
| API/backend | Query on user requests | Bursts, concurrent reads |
| Scheduled jobs | Downsampling, export, reporting | Large query scans, CPU/RAM/I/O |
| Backfill/import | Bulk historical writes | Write bursts, shard/file creation, compaction |

Do not just count users or agents. A dashboard with 12 panels, each running two queries and refreshing every 30 seconds, can generate far more requests than a two-panel dashboard. An alert rule with queries A, B, and an expression can trigger more operations than a single query.

### 2.2 Defining Three Load Levels

Record separately:

- **Average load:** average load during a normal hour/day.
- **Peak load:** highest load within a meaningful short window, such as 1 minute or 5 minutes.
- **Sustained peak:** high load sustained for 15–60 minutes or longer.

Short peaks and sustained peaks exert different pressures. A 20-second burst may be absorbed by buffers; a sustained peak can cause queues to grow continuously, increase cache misses, and leave compaction/snapshots falling behind.

Also record the rate of load increase over time. A system running smoothly at 5,000 points/s that jumps abruptly to 50,000 points/s may require different buffering than one ramping steadily over several hours.

### 2.3 Choosing Measurement Windows

Use measurement windows short enough to expose bursts and long enough to reveal trends:

| Window | Purpose |
|---|---|
| 1 second | Bursts, request spikes, brief queues |
| 1 minute | Throughput, per-minute p95/p99 |
| 5 minutes | Operational peaks and cross-workload comparison |
| 1 hour | Hourly fluctuations, compaction/snapshots |
| 24 hours | Daily cycles, batch jobs, and retention |

Do not average an entire day to conclude the system handles peak load. Likewise, do not use a single 1-second sample to forecast long-term capacity needs.

## 3. Quantifying Write Load

### 3.1 Point Rate

If there are N devices, each device sends one sample every T seconds, and each sample produces one point:

\[
R_{points} = \frac{N}{T}
\]

If one sample is split into multiple measurements/points, multiply by the number of points per sample. If one point contains multiple fields, the point rate stays the same while payload bytes increase.

Example: 50,000 sensors sending one point every 10 seconds:

\[
R_{avg} = \frac{50,000}{10} = 5,000\ points/s
\]

If peak hours have 2x active devices or reporting intervals align, peak load can be much higher than average. Measure actual rates rather than assuming all devices distribute evenly over time.

### 3.2 Write Request Rate

Batch size determines the number of requests to send:

\[
R_{requests} \approx \frac{R_{points}}{B}
\]

Where B is the average number of Line Protocol lines per batch.

At 5,000 points/s:

- A 1,000-line batch produces about 5 requests/s.
- A 5,000-line batch produces about 1 request/s.
- A 10,000-line batch produces about 0.5 requests/s.

This estimate assumes batches fill evenly. Actual batches also depend on flush timers, payload size, writer count, and bursts.

Large batches reduce HTTP and request-parsing overhead but can increase flush wait time, client-side memory, and latency under sparse load. Choose batch size together with flush interval rather than optimizing each parameter in isolation.

### 3.3 Byte Rate and Payload Size

Points/s alone does not convey full network load. Measure actual Line Protocol size:

\[
R_{bytes} = R_{points} \times S_{avg}
\]

Where \(S_{avg}\) is the average uncompressed bytes per line. At 5,000 points/s with an average line size of 120 bytes:

\[
R_{bytes} = 600,000\ bytes/s \approx 0.6\ MB/s
\]

Add HTTP/TLS overhead and calculate batch sizes separately. Gzip can reduce bandwidth significantly, though compression ratio depends on content and client/server CPU; benchmark with real data.

Do not treat Line Protocol bytes/s as disk bytes/s. Storage size is also affected by encoding, compression, indexes, WAL, TSM/Parquet, compaction, and replication.

### 3.4 Active Series and Cardinality

Track:

- Total unique series count.
- Number of series actively written in a recent window.
- Rate of new series creation.
- Number of tag keys and unique values per tag.
- Points/series and write density per measurement/table.

In TSM 1.x/2.x, series cardinality directly affects indexes and RAM. Tags containing request IDs, UUIDs, or random strings can make series counts grow rapidly. TSI moves the index to disk to serve higher cardinality, but does not make tag cardinality free.

In InfluxDB 3, do not mechanically apply TSM's in-memory series index cost model. The columnar/Parquet engine organizes and optimizes differently; however, overly wide, sparse schemas or many tag values still increase data volume, filtering cost, metadata, and query work. Measure against the actual engine and queries.

### 3.5 Batch Size by Generation

| Engine | Documented starting point | Notes |
|---|---|---|
| InfluxDB 1.x/2.x (TSM) | ~5,000 lines/batch; v1 docs also mention 5,000–10,000 for imports | Sort tag keys, use appropriate timestamp precision, gzip when beneficial |
| InfluxDB 3 Core | 10,000 lines or 10 MB, whichever comes first | Sort tags by query priority on the first write to the table |
| InfluxDB 3 Enterprise/Cloud/Clustered | Consult exact product and release documentation | Do not infer all limits from Core |

These are starting values for experimentation, not strict mandates. With large points, a batch may hit 10 MB before 10,000 lines; for workloads requiring low write latency, smaller batches may be more suitable.

### 3.6 Telegraf and Write Load Example

Suppose Telegraf collects from 50,000 hosts, each sending one CPU point every 10 seconds. Average load is 5,000 points/s. If a 5,000-line batch is sent each second, the client generates roughly one write request/s under steady load.

During benchmarking, record:

- Active agent count and writers per agent.
- Batch size and flush interval.
- Points/s, requests/s, bytes/s.
- Write acknowledgment p50/p95/p99.
- Retries, timeouts, HTTP 429/5xx, and Telegraf buffer queues.
- Rate of dropped or rejected samples.

Do not conclude the server is weak if Telegraf is bottlenecked on CPU, DNS, TLS handshakes, or network before requests reach InfluxDB.

## 4. Quantifying Query Load

### 4.1 Classifying Query Classes

Do not collapse all queries into a single average. Group them by similar characteristics:

| Query class | Example | Characteristics |
|---|---|---|
| Last-value | Latest value per sensor | Short time range, low latency needed |
| Dashboard overview | Mean CPU by site over 1 hour | Many series, aggregation |
| Drill-down | One host over 24 hours | Narrow filter, many points |
| Alert evaluation | Max temperature over 5 minutes | Periodic execution, stable latency |
| Metadata | List of tags/sites/devices | Cardinality and distinct lookups |
| Historical analytics | Monthly/quarterly rollups | Large scans, CPU/RAM/I/O |
| Export/backfill | Reading data for system migration | High throughput, streaming/batch |

For each class, record query rate, concurrency, time range, filters, aggregation, output rows, and latency percentiles.

### 4.2 Estimating Points to Process

A query reading 1-second data over 30 days for a single series may need to evaluate:

\[
30 \times 24 \times 60 \times 60 = 2,592,000\ points
\]

If querying 500 series at the same resolution, theoretical input points can exceed 1.2 billion before filtering/aggregation. The query engine may push down filters or aggregations, so actual points read do not always equal this product; nonetheless, this calculation helps spot overly broad queries.

Evaluate separately:

- Time range.
- Number of series/table partitions/files involved.
- Number of tag values selected.
- Number of fields/columns to read.
- Input rows and post-aggregation rows.
- Sorts, joins, pivots, distincts, or CPU/RAM-heavy functions.
- Response size and serialization/network time.

### 4.3 Query Load from Dashboards

Estimate query rate from panel count and refresh interval:

\[
QPS_{dashboard} \approx
\frac{U \times P \times K}{F}
\]

Where:

- U: number of active dashboard sessions.
- P: number of panels actually querying per refresh.
- K: average queries per panel.
- F: refresh interval in seconds.

Example with 40 sessions, 8 querying panels per session, 1 query per panel, refreshing every 20 seconds:

\[
QPS = \frac{40 \times 8 \times 1}{20} = 16\ queries/s
\]

This is only an estimation model. Grafana may cache or coalesce requests; a panel may execute multiple queries; users opening or switching dashboards create bursts. Measure actual requests at the datasource/server to confirm.

### 4.4 Load from Alert Rules

If there are 120 alert rules, each evaluating every 30 seconds and issuing one query:

\[
QPS_{alerts} \approx \frac{120}{30} = 4\ queries/s
\]

If each rule has two independent datasource queries, the load is approximately 8 queries/s. Reduce/Math expressions do not necessarily generate new InfluxDB queries; count actual requests rather than merely counting expressions.

Alert queries are typically steady and continuous, so a modest load with strict deadlines can matter more than a large off-hours batch report.

### 4.5 Query Fan-Out and Output Size

One API request may issue multiple parallel queries across databases/tables or devices. Distinguish:

- **Request concurrency:** number of waiting user requests.
- **Database query concurrency:** number of InfluxDB queries actually executing.
- **Fan-out:** number of child queries spawned by an upstream operation.

If 10 concurrent API requests each spawn 5 queries, InfluxDB can receive up to 50 queries. Factor fan-out into the capacity plan, especially when query clients retry automatically.

## 5. Setting Latency SLOs and Measuring Percentiles

### 5.1 Three Distinct Types of Latency

| Metric | Start/end | Meaning |
|---|---|---|
| Write acknowledgment latency | Client sends batch → receives success response | How long the client waits to know a write was accepted |
| Query response latency | Client sends query → receives full usable result | Serving time for dashboards/APIs/alerts |
| Data freshness | Current time − timestamp of newest data | How far behind events dashboard data lags |

Write acknowledgment does not mean data has been compacted into final storage files. Nor is data freshness equal to query latency: a query might run in 20 ms while the newest data in the database is 5 minutes old due to a disconnected collector.

### 5.2 Using p50, p95, and p99

- **p50:** half of requests complete within this time or faster.
- **p95:** 95% of requests complete within this time or faster.
- **p99:** 99% of requests complete within this time or faster.

Do not rely on average latency alone. For example, p50 = 80 ms with p99 = 8 s can cause dashboards to stall intermittently even though the average looks good.

Measure percentiles separately for writes, last-value queries, dashboard aggregates, alerts, and historical queries. Do not mix very short queries with heavy historical queries into a single histogram.

### 5.3 Illustrative SLO Examples

The SLOs below are illustrative starting points for discussions with system owners, not universal InfluxDB guarantees:

| Workload | Illustrative target | Conditions |
|---|---|---|
| Write acknowledgment | p95 ≤ 200 ms, p99 ≤ 500 ms | Batch and payload within tested profile |
| Last-value query | p95 ≤ 100 ms, p99 ≤ 300 ms | Single database/table, short time range |
| Dashboard aggregate | p95 ≤ 1 s, p99 ≤ 3 s | Bounded time range and series count |
| Alert query | p95 ≤ 500 ms | Completes before evaluation deadline |
| Data freshness | p95 ≤ 30 s | Collector sends on a 10 s interval |

If application requirements differ, adjust numbers based on user experience, sampling intervals, alert deadlines, and actual infrastructure. Never adopt an illustrative SLO blindly as a production sizing standard.

### 5.4 Measuring from Client Side and Server Side

Client-side timing includes network, TLS, client queueing, server processing, and response transfer. Server-side timing helps separate query execution time from data transfer time.

Record these fields:

- Query class and workload name.
- Start/end timestamps.
- Response status and row/point count.
- Database/table and time range.
- Client timeouts/retries.
- p50/p95/p99 over time windows.

Do not log tokens or query parameters containing sensitive data in performance telemetry.

### 5.5 Data Freshness

For each measurement/table, track the latest timestamp and expected cadence. For example, if sensors send every 10 seconds, freshness p95 might be set to 30 seconds if two delayed cycles are acceptable. If devices sleep for 5 minutes at a time, the freshness SLO must differ.

If timestamps are device-generated, synchronize via NTP and monitor clock skew. Newly arriving data with old event timestamps is not high write latency; it may indicate ingest lag or skewed device clocks.

## 6. Determining Concurrency Using Little's Law

### 6.1 Formula

Little's Law describes the average number of requests in the system:

\[
L = \lambda \times W
\]

Where:

- L: average number of requests being processed/waiting.
- λ: request arrival rate (requests/second).
- W: average time a request spends in the system (seconds).

For example, if InfluxDB receives 12 queries/s and average service time is 0.5 seconds:

\[
L = 12 \times 0.5 = 6
\]

On average, roughly 6 queries are executing or present in the system. This is an average, not the concurrency limit to configure.

### 6.2 Adding Bursts and Headroom

If the query arrival rate doubles during a dashboard refresh spike, concurrency can rise proportionally if latency holds steady. If latency increases, in-flight requests grow further, queues lengthen, and a cascading slowdown occurs.

Establish three values:

- Average concurrency from Little's Law.
- Peak concurrency measured at p95/p99 of the load window.
- Headroom reserved for bursts, retries, scheduled jobs, and growth.

For example, if average L is 6 and peak benchmarks show 18 concurrent queries, the capacity plan can use peak 18 plus agreed headroom instead of capping concurrency right at 6.

### 6.3 Calculating Write Concurrency by Batch

The same formula applies to write requests:

\[
W_{QPS} \approx \frac{R_{points}}{B}
\]

\[
C_{writes} \approx W_{QPS} \times W_{ack}
\]

For example, at 10,000 points/s with 5,000-line batches and an average write acknowledgment of 0.2 seconds:

- Write request rate is approximately 2 requests/s.
- Average concurrent write requests is approximately 0.4.

If 100 agents flush simultaneously, actual bursts can far exceed the average estimate. Configure jitter/flush scheduling and staggered batching to avoid all agents sending at the exact same instant.

### 6.4 Distinguishing Concurrency from Thread Count

A single query can use multiple worker threads; multiple concurrent queries can also share a pool. Therefore:

- 20 concurrent queries does not mean 20 CPU cores are required.
- 8 DataFusion threads does not mean only 8 queries can run.
- Thread count is not a direct substitute for query concurrency.
- Query concurrency limits protect resources and regulate admission; thread pools govern parallel execution.

Monitor queue wait, active query count, per-core CPU, and memory before changing either setting.

## 7. Designing the Workload Mix

### 7.1 Write-Only Baseline

Run ingest with production-like schema, batch size, timestamp precision, and writer count. Gradually increase point rate until:

- Write p95/p99 exceeds the SLO.
- Client retries/timeouts increase.
- WAL/buffers/queues grow continuously.
- CPU, disk I/O, or network hits limits.
- Rejected/dropped point counts rise.

Record the highest sustained throughput that still meets SLOs—do not pick a few-second peak before snapshots/compaction kick in.

### 7.2 Query-Only Baseline

Use a sufficiently large dataset and representative query classes:

- Last value by tag.
- Aggregation by time bucket.
- Multi-tag filters.
- Multi-series queries.
- Short and long time-range queries.
- Sort/join/pivot/distinct if actually used by the application.

Measure latency, rows/bytes returned, CPU, RAM, cache hits/misses, and number of files/partitions read if exposed by the engine.

### 7.3 Mixed Workload

Run writes and queries simultaneously. This is the most critical test for production dashboards/alerts because ingest and queries can contend for:

- CPU for parsing, aggregation, and compaction.
- RAM for caches, query execution, and buffers.
- Disk I/O for WAL, snapshots, TSM/Parquet, and compaction.
- Network for writers, query responses, and object storage.

Compare query p95 and write p95 at the same write rate. If query-only achieves 200 ms but mixed workload climbs to 2 s, identify which resource is contending before increasing query timeouts.

### 7.4 Adding Scheduled Jobs and Backfill

An otherwise healthy system can be disrupted by hourly or daily jobs. Include these jobs in the benchmark at realistic schedules:

- Downsampling or rollups.
- Historical data exports.
- Reindexing/maintenance if applicable to the product.
- Data backfill from disconnected devices.
- Retention/deletion/compaction.

Do not run only dashboards and ingest and conclude capacity is sufficient for the full operational schedule.

## 8. Designing a Repeatable Benchmark

### 8.1 Preparing the Dataset

The test dataset should match production on:

- Number of measurements/tables and fields.
- Tag cardinality and tag value distributions.
- Active series count and rate of new series creation.
- Line Protocol line size and fields/point.
- Write cadence and timestamp distribution.
- Ratio of out-of-order or late-arriving data if present.
- Retention period and historical data volume.

A benchmark with 100 small series does not represent production with millions of series. A benchmark using synthetic data that compresses extraordinarily well can also skew disk/network results.

### 8.2 Test Matrix

| Test | Writers | Query concurrency | Purpose |
|---|---:|---:|---|
| Baseline write | Ramping up | 0 | Determine write ceiling |
| Baseline query | 0 | Ramping up | Determine query capacity |
| Mixed nominal | At average | At average | Validate normal daily load |
| Mixed peak | At peak | At peak | Validate peak hours |
| Burst | Short spike | Short spike | Measure burst absorption |
| Soak | 80–100% of target load | Target load | Detect accumulating queues/compaction |
| Recovery | Reduced after peak | Reduced after peak | Measure time for queues and latency to normalize |

Change only one key variable at a time, such as batch size, writer count, query concurrency, or cache size. Record before/after configurations and repeat enough times to avoid conclusions from a lucky run.

### 8.3 Benchmark Phases

1. **Warm-up:** warm caches, connection pools, and query plans.
2. **Ramp-up:** step up load incrementally, e.g., 25%, 50%, 75%, 100%.
3. **Steady state:** hold each level long enough for latency/queues to stabilize.
4. **Peak:** execute peak-hour bursts.
5. **Soak:** sustain target load long enough to observe snapshot/compaction and cache behavior.
6. **Recovery:** drop load and measure backlog drain time.

For cold-cache tests, start from empty caches or unread datasets. For warm-cache tests, repeat the same queries to simulate active dashboards. Clearly report the test type; do not compare cold-cache and warm-cache results as identical conditions.

### 8.4 Avoiding Coordinated Omission

If a load generator only sends the next request after the previous one completes, it automatically slows down when the server slows down. Results can mask system latency under a fixed arrival rate.

Use a load model matching reality: dashboard refreshes may be closed-loop per user; telemetry ingest is typically scheduled/open-loop on agent intervals. Record both offered load (intended send rate) and achieved load (rate the server actually processed).

## 9. Selecting Metrics to Monitor

### 9.1 Write Metrics

| Metric | Meaning |
|---|---|
| Points/s | Data throughput |
| Write requests/s | HTTP/API request frequency |
| Bytes/s | Network and payload load |
| Batch lines/bytes | Batch size |
| Write p50/p95/p99 | Client-side latency |
| HTTP 4xx/5xx, 429 | Errors/rejections/backpressure |
| Retries and timeouts | Overload or network signals |
| Buffer/queue depth | Accumulating backlog |
| Ingest lag | Difference between event time and receive time |

### 9.2 Query Metrics

| Metric | Meaning |
|---|---|
| Queries/s | Arrival rate |
| Active queries | Currently executing queries |
| Queued queries / queue wait | Demand exceeding concurrency admission |
| Query p50/p95/p99 | Latency by query class |
| Rows/bytes returned | Response cost |
| Query range and series count | Breadth of data to read |
| CPU time / memory peak | Execution cost |
| Cache hit/miss | Cache effectiveness |
| Timeouts/cancellations/errors | Queries missing SLOs |

### 9.3 Host and Storage Metrics

- CPU utilization per core/thread.
- RAM, memory pools, page cache, swap, and OOMs.
- Disk throughput, IOPS, latency, and I/O wait.
- Network throughput, retransmissions, and latency.
- Object storage request latency if deployment uses object storage.
- Growth rate of WAL, snapshots, TSM/Parquet files, and compaction backlog.

An average CPU of 50% does not rule out a bottleneck: one thread may sit at 100% while other cores sit idle. Monitor per core and per runtime.

### 9.4 Example Measuring Points/s on InfluxDB 1.x

When the monitor service and `_internal` database are enabled, you can take the derivative of `pointReq` to estimate recent write rates:

```bash
influx -execute 'select derivative(pointReq, 1s) from "write" where time > now() - 5m' -database '_internal' -precision 'rfc3339'
```

This example is specific to InfluxDB 1.x with the monitor service enabled; do not use this command verbatim as a universal metrics API for 2.x or 3.x. Cross-check results against Telegraf/client point counts and write request logs to catch discrepancies from retries, rejections, or monitor settings.

## 10. Load and Concurrency Differences Across InfluxDB Generations

### 10.1 InfluxDB 1.x and 2.x: TSM Engine

TSM writes through WAL/cache and snapshots/compaction. Workloads are affected by:

- Series count and index cost.
- Tag cardinality and choosing in-memory index vs. TSI.
- Shard count and shard group duration.
- Cache pressure, TSM compaction, and disk throughput.
- Points read, series count, and query time buckets.

InfluxDB 1.x has coordinator limits such as `max-concurrent-queries`, `query-timeout`, `max-select-point`, `max-select-series`, and `max-select-buckets`. A default of 0 for some limits means unlimited; that does not mean the server has infinite capacity.

For Flux in InfluxDB 1.8+/2.x, the Flux controller has its own settings such as query concurrency, query memory, and queue size. Values of 0 in configuration may mean unlimited. Always inspect the exact configuration for the running version and product.

### 10.2 InfluxDB 3 Core: WAL, Parquet, and DataFusion

InfluxDB 3 Core uses IO threads to handle HTTP requests and parse Line Protocol; DataFusion threads execute queries, aggregations, and data processing tasks. Both runtimes default to using available cores; only restrict threads when sharing resources or when an imbalance is observed.

Factors to measure:

- Write latency waiting on WAL confirmation.
- WAL flush interval and buffered write count.
- Snapshot/persistence into Parquet.
- Execution memory pool.
- Data file cache and working set.
- Number of Parquet files read per query.
- CPU per IO/DataFusion thread.

InfluxDB 3 Core documentation specifies a default WAL flush interval of 1 second; for local disks, 100 ms is recommended in reference configurations. Lowering the interval reduces WAL confirmation wait time but alters I/O frequency; benchmark durability, latency, and throughput on real storage.

### 10.3 Query Concurrency in InfluxDB 3.12+

As of InfluxDB 3.12, `max-concurrent-queries` has a finite default and excess queries are queued for admission. The documented default is calculated from effective query parallelism and can vary by CPU/`num-datafusion-threads`.

Do not copy a concurrency value from another machine. Measure active queries, queue wait, memory pool, and DataFusion utilization before tuning. Setting it too low can serialize the workload; setting it too high can cause concurrent queries to contend for RAM/CPU and raise p99.

### 10.4 InfluxDB 3 Core and Query Range Limits

With default settings, InfluxDB 3 Core limits query ranges to roughly 72 hours via the query-file limit and generation duration. Increasing the query-file limit allows reading more files, but also increases memory, I/O, and OOM risk. InfluxDB 3 Enterprise offers different historical querying capabilities and storage optimizations; do not apply Core limits to all InfluxDB 3 products.

If dashboards require months of history on Core, consider downsampling/rollups or choosing an appropriate product rather than simply raising file limits.

## 11. Optimizing Write Load After Measuring

### 11.1 Tuning Batching and Flushing

For TSM, begin benchmarking around 5,000 lines/batch. For InfluxDB 3 Core, start around 10,000 lines or 10 MB. Then test smaller/larger sizes while simultaneously measuring:

- Write acknowledgment p95/p99.
- Points/s and bytes/s.
- Client/server CPU.
- Buffers/queues and retries.
- Memory peak.
- Time until data becomes queryable per application SLOs.

Do not increase batch size indefinitely just to lower request counts. Oversized batches can make single requests slow, consume excessive memory, time out easily, and enlarge retry payloads.

### 11.2 Timestamp Precision and Compression

Use the coarsest precision that preserves business accuracy. If sensors sample once per second, nanosecond precision adds no extra information. Gzip reduces bytes sent over the network at the cost of CPU for compression/decompression; measure effectiveness with real payloads.

Synchronize clocks via NTP. Skewed timestamps can create abnormal data distributions and make time-range queries unpredictable.

### 11.3 Reducing Schema Cost

For TSM, review tag cardinality and remove dimensions with nearly unique values if not needed for filtering/grouping. For InfluxDB 3, design schemas around queries: avoid wide/sparse schemas, use appropriate data types, and order tags by query priority on the first write to a table.

Do not sacrifice essential query dimensions merely to reduce tag count. Test new schemas on representative datasets and compare query latency, write throughput, and memory.

### 11.4 Avoiding Redundant Data Resends

If collectors send the same sample repeatedly, inspect retry semantics and event identity. Use bounded batching/retries with backoff and avoid retry storms when the server returns 429/503. Monitor agent queues; an unbounded queue simply shifts an outage from the server into collector RAM.

## 12. Optimizing Query Load After Measuring

### 12.1 Narrowing Time Ranges and Selecting Exact Columns

Always set appropriate time filters. Select only needed fields/columns. Avoid `SELECT *` in dashboards if only time, site, and one measurement value are needed.

For InfluxDB 2.x/Flux, place `range()` and pushdown-eligible filters at the start of the pipeline. Once a non-pushdown operation pulls data into memory, subsequent steps can consume substantial CPU/RAM.

### 12.2 Aggregating Before Returning to Dashboards

If a dashboard displays one point per minute, do not return every 1-second sample. Use aggregations/windows or downsampling tailored to the use case. Choose bucket intervals based on panel resolution and time range.

For long-range queries, use downsampled/rollup data instead of scanning raw data on every refresh.

### 12.3 Controlling Query Fan-Out and Sorting

Reduce queried series when users select a specific site or device. Limit sorts, joins, pivots, and distincts on very large datasets if simpler schemas/queries suffice.

In InfluxDB 3, querying with proper time ranges and tag filters reduces files/partitions read. Select only required columns to take advantage of columnar storage.

### 12.4 Measuring Queries Instead of Guessing

For Flux, use the Flux profiler to inspect query and per-operator statistics. For InfluxDB 3 SQL, use `EXPLAIN ANALYZE VERBOSE` to inspect logical/physical plans, row counts, runtime metrics, and costly stages. For InfluxQL v1, use slow query logs and query management to identify slow queries.

Do not optimize syntax by gut feeling. Keep the original query, optimized query, same dataset, time range, and concurrency for comparison.

Example enabling the Flux query profiler on InfluxDB 2.x:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Example inspecting the execution plan of an InfluxDB 3 SQL query:

```sql
EXPLAIN ANALYZE VERBOSE
SELECT time, temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time;
```

Read row counts and runtime per step to see whether cost lies in scan, filter, aggregate, or sort. Run queries over the same time range and dataset before/after changes for meaningful comparisons.

## 13. Complete Capacity Plan Example

A telemetry system has:

- 50,000 sensors.
- Each sensor sends one point every 10 seconds.
- Average ingest: 5,000 points/s.
- Expected peak: 2x average for 5 minutes.
- Average Line Protocol size: 120 bytes/point.
- 40 dashboard sessions, 8 panels/session, refreshing every 20 seconds.
- 120 alert rules, evaluating every 30 seconds, one query/rule.
- Average dashboard query latency: 0.5 seconds.
- Average alert query latency: 0.25 seconds.

### 13.1 Write Load

Average bytes/s:

\[
5,000 \times 120 = 600,000\ bytes/s
\]

Peak:

\[
10,000\ points/s,\quad 1,200,000\ bytes/s
\]

This is uncompressed Line Protocol payload, excluding overhead and not representing disk write rate.

With 5,000-line batches, the average write request rate is roughly 1 request/s; peak is roughly 2 requests/s. If selecting InfluxDB 3 Core, begin testing batches of 10,000 lines or 10 MB and measure write latency/throughput.

### 13.2 Query Load

Dashboard:

\[
QPS_{dashboard} = \frac{40 \times 8}{20} = 16
\]

Alerts:

\[
QPS_{alerts} = \frac{120}{30} = 4
\]

Total estimated query rate is 20 queries/s, excluding APIs, metadata, retries, or sub-queries per panel/rule.

### 13.3 Average Concurrency

\[
L_{dashboard} = 16 \times 0.5 = 8
\]

\[
L_{alerts} = 4 \times 0.25 = 1
\]

Average total is around 9 in-flight queries. Capacity testing must verify actual peak concurrency, queue wait, and p95/p99; do not configure the query limit strictly at 9.

### 13.4 Benchmark Conclusion

Construct a mixed workload with 10,000 points/s peak, 20 queries/s nominal, and higher dashboard bursts. Run a soak test long enough to observe snapshots/compaction, caches, and queues. If p99 climbs while CPU remains low, check disk/object storage latency, query ranges, queue admission, and network before adding CPU.

The capacity plan spreadsheet must be updated with actual benchmark results: achieved throughput, latency percentiles, resource peaks, error counts, and remaining headroom.

## 14. Tuning by Observed Bottleneck

| Symptom | Check first | Trial remediation |
|---|---|---|
| Write p95 rises, queries stable | Batches, IO threads, disk/WAL, client retries | Tune batch/flush, IO, and storage |
| Query p95 rises during write peak | CPU, memory, I/O contention | Separate workloads, reduce query scan, or balance threads/resources |
| One CPU core at 100%, others idle | Thread pools and runtime allocation | Check IO/DataFusion thread settings |
| RAM grows with series count on TSM | Cardinality, tag values, index | Redesign tags; consider TSI |
| Flux queries consume high RAM | Pushdown, range, operators, pivot/join | Move range/filters first, aggregate early, run profiler |
| InfluxDB 3 queries slow over long history | Parquet file count, cache, query plan | Narrow range, downsample, verify product capabilities |
| Query queue grows | Active queries, concurrency cap, query duration | Reduce query cost, adjust admission carefully |
| 429 during v3 writes | WAL buffer full, slow flush/persistence | Retry with backoff, monitor WAL and storage |
| High disk I/O wait | WAL, compaction/snapshots, object storage | Check disk throughput/latency and maintenance schedule |
| Network saturated | Bytes/s, compression, response size | Gzip, reduce payload/result set, place writers closer to server |

Change only one parameter group at a time. Record before/after values, benchmark the same workload, and keep old configurations for rollback.

## 15. Runbook When p95/p99 Exceeds SLO

1. Confirm whether the SLO violation is client-side or server-side; identify which query/write class increased.
2. Check offered load vs. achieved load to see if generators/clients throttled themselves.
3. Compare points/s, requests/s, bytes/s, and queries/s against baseline.
4. Inspect retries, timeouts, 429/5xx, and queues in Telegraf/SDKs.
5. Inspect active/queued queries, query durations, and query fan-out.
6. Inspect per-core CPU, RAM, memory pools, swap, disk I/O wait, and network.
7. Check cardinality/series growth for TSM; check Parquet files/cache/query plans for InfluxDB 3.
8. Categorize slow queries by time range, series count, fields/columns, and operations.
9. Inspect snapshots/compaction/WAL or object storage latency.
10. Shed non-essential query load or batch jobs before changing concurrency limits.
11. Adjust one parameter, re-run the same workload, and compare p50/p95/p99.
12. Verify queues/backlogs drop and latency recovers before closing the incident.

When a system is already overloaded, blindly raising concurrency or timeouts can allow more requests to hold RAM/CPU longer and prolong the outage. Prioritize shedding non-essential work, throttling heavy queries, and protecting critical ingest paths.

## 16. Capacity Planning Checklist

- [ ] Listed all write and query sources.
- [ ] Measured average, peak, and sustained peak across appropriate windows.
- [ ] Calculated points/s, write requests/s, and bytes/s.
- [ ] Measured batch size, flush interval, and writer concurrency.
- [ ] Measured active series/cardinality appropriate for the engine.
- [ ] Classified queries across dashboards, alerts, APIs, metadata, and batch jobs.
- [ ] Calculated query rate from panels, refresh intervals, and fan-out.
- [ ] Calculated alert evaluation rate and actual queries per rule.
- [ ] Defined separate SLOs for write acknowledgment, query latency, and data freshness.
- [ ] Tracked p50, p95, and p99 instead of averages alone.
- [ ] Estimated concurrency from arrival rate and service time.
- [ ] Added peak/burst/headroom from benchmarks.
- [ ] Benchmarked write-only, query-only, and mixed workloads.
- [ ] Ran warm-cache, cold-cache, burst, soak, and recovery tests.
- [ ] Benchmark dataset matches production schema/cardinality/time distribution.
- [ ] Monitored per-core CPU, RAM, disk/network, and queues.
- [ ] Confirmed TSM vs. InfluxDB 3 engine and corresponding batch recommendations.
- [ ] Verified version-accurate query limits/concurrency.
- [ ] Tested reducing query range, pushdown, aggregation, or downsampling where appropriate.
- [ ] Documented configurations, workloads, results, and rollback plans.
- [ ] Capacity plan includes headroom for growth and scheduled jobs.

## 17. Conclusion

InfluxDB capacity sizing starts with a workload model, not with picking CPU/RAM. Calculate point rate, write request rate, bytes/s, series/cardinality, and peak ingest; classify queries, measure query rates, scan volumes, and output sizes; and set separate SLOs for write acknowledgment, query response, and data freshness. Use p50/p95/p99 to expose tail latency, and apply Little's Law to estimate concurrent requests before validating with load tests.

Engine differences must be built into benchmarks. TSM 1.x/2.x is sensitive to series indexes, cardinality, shards, and compaction; InfluxDB 3 uses WAL, Parquet, and DataFusion with distinct IO/query thread pools, execution memory, file caches, and query admission. Batch sizes, query concurrency, or thread counts in documentation are only starting points. Only benchmarking on production-like schemas, data, query mixes, and peaks reveals actual capacity and required headroom.

### Official Documentation

- [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
- [InfluxDB 3 Core — Configuration options and resource limits](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Optimize SQL and InfluxQL queries](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/optimize-queries/).
- [InfluxDB 3 Core — EXPLAIN ANALYZE VERBOSE](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/).
- [InfluxDB OSS 2.x — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [InfluxDB OSS 2.x — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
- [InfluxDB OSS 1.x — Configure query management and concurrency](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB OSS 1.x — Performance metrics commands](https://docs.influxdata.com/influxdb/v1/administration/monitor/performance-metrics-commands/).
- [InfluxDB OSS 1.x — Schema layout and shard groups](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
