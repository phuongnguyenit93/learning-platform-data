# Managing CPU, RAM, Disk, Bandwidth, and Concurrent Query Limits

> **Chapter:** Performance Optimization  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Measuring and allocating InfluxDB server resources; diagnosing CPU, RAM, storage I/O, and network bottlenecks; managing query concurrency, queues, timeouts, and memory budgets. This lesson distinguishes InfluxDB 1.x, 2.x TSM, 3 Core, and 3 Enterprise, including storage-engine and version differences.

## 1. Why Must Resources Be Managed by Workload?

InfluxDB commonly receives continuous writes from Telegraf, applications, and sensors while dashboards, alerts, APIs, and analytical queries read data simultaneously. A server can perform smoothly during low ingest yet become unstable when multiple dashboard refreshes, long historical queries, and compaction run concurrently.

Performance is not merely CPU core count or RAM size. A system can encounter scenarios such as:

- Overall CPU looks low while a few request-handling or query threads are saturated.
- Host RAM shows free space while the query execution pool or cache hits its cap.
- Disk has free capacity yet IOPS/latency cannot sustain WAL, compaction, and read workloads.
- Network bandwidth utilization is low yet object-store round-trip latency slows queries.
- The server has many CPUs yet hundreds of concurrent queries contend for memory and I/O.

Resource management aims to keep throughput and latency steady under expected loads, protect the server during spikes, and preserve headroom for compaction, recovery, and data growth.

### 1.1. Distinguishing Capacity and Limits

| Concept | Question to answer |
| --- | --- |
| Capacity | How much CPU, RAM, IOPS, disk space, and bandwidth does the server have? |
| Utilization | How much of each resource is currently in use? |
| Saturation | Are requests/queries waiting because a resource is full? |
| Admission control | How many queries/writes does the server allow to run concurrently? |
| Timeout | How long may a single request hold resources? |
| Queue | When slots fill up, do requests wait or get rejected? |

Adding capacity does not replace admission control. Conversely, setting concurrency too low can leave resources idle and increase wait times. Measure both utilization and saturation.

## 2. Identify Engine, Edition, and Workload Before Tuning

Never apply one generic configuration across all InfluxDB generations.

| Version | Primary storage and processing | Key items to monitor |
| --- | --- | --- |
| InfluxDB 1.x OSS/Enterprise | TSM, WAL, cache, shards, and compaction | TSM/query CPU, index/cache RAM, disk IOPS, InfluxQL/Flux query limits |
| InfluxDB 2.x OSS/Cloud TSM | TSM, WAL, cache, optional TSI; Flux query controller | Query concurrency, query memory, queues, shard cache, and compaction |
| InfluxDB 3 Core | Parquet/object storage or local object store; IO runtime and DataFusion | IO/DataFusion threads, execution memory pool, file cache, WAL, and object-store latency |
| InfluxDB 3 Enterprise using Parquet engine | Cluster architecture with IO/DataFusion runtimes and Parquet storage | IO thread allocation, DataFusion, execution memory, object-store connections, and query concurrency |
| InfluxDB 3 Enterprise using upgraded storage engine | Upgraded engine, default for new clusters from 3.11+ | Licensed cores, cache hit rate, WAL/Gen0 files, compaction, replication, and query admission |

Before altering parameters, record exact version, edition, storage engine, actual cores allocated to the process/container, RAM limits, storage type, and topology. InfluxDB 3.11+ changes names and defaults of several options compared to prior releases; clusters upgraded from the Parquet engine may still carry legacy thread flags.

### 2.1. Classifying Workloads

- **Write-heavy:** many Telegraf agents, high points/second, continuous batches; needs CPU for parsing, IO threads, WAL, and storage writes.
- **Query-heavy:** dashboards, analytics, long scans; needs DataFusion/CPU, execution RAM, cache, and storage reads.
- **Mixed:** continuous ingest alongside dashboards/alerts; needs balanced allocation and query caps so writers retain resources.
- **Burst:** scheduled spikes or post-outage surges; needs queues/backpressure, timeouts, and headroom.

Do not tune purely by standalone query count or points/second. Two queries reading the same input row count can differ drastically in cost if one filters narrowly while the other groups over high cardinality or spans months of data.

## 3. Establishing a Baseline Before Changing Configuration

Measure across at least one normal load cycle and one peak cycle. Capture host, InfluxDB, and client metrics with aligned timestamps.

| Group | Metrics to collect | Notable signals |
| --- | --- | --- |
| CPU | Host-wide utilization, per-core/thread, load average, CPU throttling | Single core at 100%, throttling, or growing run queue |
| RAM | Available memory, process RSS, cache, swap, OOMs, query memory pool | Growing swap, OOMs, memory pool hitting ceiling |
| Disk | IOPS, throughput, await/latency, queue depth, disk usage, inodes | High I/O wait, growing disk queue, nearly full volume |
| Network | Bytes/s, packet drops/errors/retransmits, RTT, connection count | Retransmits, high RTT, saturated interface |
| InfluxDB | Write points/s, query rate, p50/p95/p99, timeouts/errors, queues | Throughput plateaus while latency climbs |
| Storage engine | WAL size/count, compaction backlog, cache hits/misses, object-store latency | Steadily growing WAL/file counts or high cache misses |
| Client | Agent count, concurrent requests, retries, timeouts, backlogs | Retry storms or producer outpacing server |

Do not look solely at host-wide CPU. For example, a 32-core host at 20% overall CPU can still bottleneck if two IO threads saturate in an older Parquet-engine InfluxDB 3 cluster.

### 3.1. Inspection Commands on Linux

~~~bash
top
htop
mpstat -P ALL 1
top -H -p "$(pgrep -x influxd)"
ps -o pid,ppid,%cpu,%mem,rss,vsz,etime,cmd -C influxd
free -h
vmstat 1
df -h
df -i
iostat -xz 1
sar -n DEV 1
ss -s
~~~

For InfluxDB 3, substitute the actual binary name, typically `influxdb3`. `mpstat`, `iostat`, and `sar` belong to the `sysstat` package on many Linux distributions.

### 3.2. Interpreting Results in Context

- `free` shows `available` memory, which is more informative than `free` alone; Linux uses free RAM as page cache.
- RSS is the resident memory held by the process, not exclusively RAM reserved for queries.
- High `%iowait` suggests CPU waiting on I/O, though it must be read alongside disk latency and queue depth.
- 100% disk utilization alone does not prove a slow disk; examine `await`, IOPS, throughput, and queue depth.
- Low network throughput does not rule out a network bottleneck if RTT or packet loss is high.

## 4. CPU: Balancing Ingest, Queries, and Background Work

### 4.1. Where Is CPU Consumed?

CPU is spent on line protocol parsing, index/series lookups, query planning, filtering/aggregation, compression/encoding, compaction, snapshots, replication, and plugin execution. Ratios vary by engine and workload.

Uneven CPU distribution is a critical signal. If a few cores sit at 100% while the rest sit idle, check thread pools or runtime limits before simply adding cores.

### 4.2. InfluxDB 1.x/2.x TSM

TSM uses goroutines to handle writes, queries, caches, and compaction. High CPU can stem from high cardinality, many series, regex filters, wide group-bys, compaction, or many concurrent queries.

Mitigation approaches:

- Shrink series scanned by queries using selective time and tag predicates.
- Avoid dashboards firing many heavy queries simultaneously.
- Review cardinality and schema before adding CPU.
- Monitor compaction alongside write load; avoid pushing query concurrency too high during ingest peaks.
- Use realistic workload benchmarks to decide between scaling cores or separating nodes.

Legacy InfluxDB 1 OSS hardware sizing guidelines cite reference tiers: 2–4 cores/2–4 GB RAM for low loads; 4–6 cores/8–32 GB for moderate loads; 8+ cores/32+ GB for high loads. These are historical estimates for moderate workloads/queries, not standard sizing for every modern version or schema.

### 4.3. InfluxDB 3 Core

InfluxDB 3 Core uses two primary runtimes:

- **IO runtime:** handles HTTP requests, line protocol parsing, and file operations.
- **DataFusion runtime:** handles queries and related engine tasks.

When `--num-io-threads` and `--num-datafusion-threads` are unset, both runtimes default to the parallelism available to the process. Lower thread counts only when throttling InfluxDB because the host runs co-located services or requires CPU quota control. Setting IO threads too low can bottleneck write parsing.

Example limiting runtimes on a shared host:

~~~bash
influxdb3 serve --num-io-threads=4 --num-datafusion-threads=12 --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

This illustrates thread capping, not a recommended default. Never copy thread counts without knowing CPU quotas and ingest/query ratios.

### 4.4. InfluxDB 3 Enterprise: Parquet Engine vs. Upgraded Engine

On clusters using the Parquet engine, default IO threads are typically 1 on nodes with up to 3 cores and 2 on nodes with more cores. Multiple concurrent writers can bottleneck here; the query runtime uses DataFusion threads.

On the upgraded storage engine (default for new clusters from 3.11+), IO and DataFusion runtimes default to licensed core counts. Retaining legacy low thread overrides after an upgrade can unnecessarily throttle ingest or compaction. Current documentation recommends leaving both `--num-io-threads` and `--num-datafusion-threads` unset on the upgraded engine unless measured data justifies tuning.

Example splitting threads on a 32-core Parquet-engine cluster:

~~~bash
# Write-heavy: Parquet storage engine only
influxdb3 --num-io-threads=12 serve --num-datafusion-threads=20 --node-id=node0 --cluster-id=cluster0 --object-store=file --data-dir=/var/lib/influxdb3

# Query-heavy: Parquet storage engine only
influxdb3 --num-io-threads=4 serve --num-datafusion-threads=28 --node-id=node0 --cluster-id=cluster0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Do not apply these Parquet-engine examples to an upgraded 3.11+ engine without reviewing upgrade docs and licensed-core allocation. In clusters with dedicated ingest/query/compaction nodes, allocate according to node mode and role.

## 5. RAM: Query Memory, Caches, and Write Buffers

### 5.1. Memory Categories

Server RAM is shared among process overhead, query execution, caches, write buffers/WAL metadata, indexes/catalogs, compaction, plugin runtimes, the OS, and page cache. Expanding one pool can starve another pool or the OS.

When evaluating RAM, distinguish:

- **Process memory/RSS:** memory currently held resident by the process.
- **Query execution memory:** transient memory for operators, aggregations, sorts, joins, and intermediate results.
- **Data cache/file cache:** retains frequently accessed data to reduce disk/object-store reads.
- **Write/cache buffers:** absorbs writes prior to snapshots/flushes.
- **OS page cache:** filesystem cache managed by the kernel.

Never set the execution pool to 100% of RAM just because queries are slow. Reserve headroom for the OS, file caches, WAL, compaction, and co-located services.

### 5.2. InfluxDB 1.x/2.x TSM

TSM uses WAL, in-memory cache, indexes, and TSM files. When write cache hits its threshold, the engine snapshots cache to a TSM file to reclaim memory. Under RAM scarcity, write cache, indexes, and query allocations contend.

In InfluxDB 2.x, `storage-cache-max-memory-size` caps a single shard's cache before that shard begins rejecting writes; the documented configuration default is 1 GiB. This is a per-shard limit, not total process RAM. With many active shards, do not assume RAM is pre-allocated by summing this limit; monitor actual process memory and active shard counts.

### 5.3. InfluxDB 2.x: Query Memory Limits

InfluxDB OSS 2.x provides these options:

| Option | Meaning | Documented default |
| --- | --- | --- |
| `query-concurrency` | Maximum concurrent queries allowed | `0` = unlimited |
| `query-memory-bytes` | Maximum memory per query | Unlimited |
| `query-initial-memory-bytes` | Initial memory allocated per query | Equal to `query-memory-bytes` |
| `query-max-memory-bytes` | Total memory budget across queries | `query-concurrency × query-memory-bytes` |
| `query-queue-size` | Maximum waiting queries before rejecting new ones | `0` = unlimited |

Defaults are not automatically safe for production servers. When both concurrency and memory are unlimited, heavy concurrent queries can exhaust host RAM. Set limits based on real RAM and measured workloads.

Illustrative TOML example for a Flux query instance:

~~~toml
query-concurrency = 8
query-initial-memory-bytes = 10485760
query-memory-bytes = 104857600
query-max-memory-bytes = 838860800
query-queue-size = 50
~~~

This example caps at 8 concurrent queries, up to 100 MiB per query, and 800 MiB total query pool. It only illustrates parameter relationships; verify workload needs, TSM cache memory, indexes, OS headroom, and container limits before applying.

In InfluxDB 1.x, Flux has a separate `[flux-controller]` section with `query-concurrency`, `query-initial-memory-bytes`, `query-max-memory-bytes`, `total-max-memory-bytes`, and `query-queue-size`. Do not confuse Flux limits with `[coordinator]` which governs InfluxQL.

### 5.4. InfluxDB 3 Core/Enterprise: Execution Memory Pool

InfluxDB 3 uses `--exec-mem-pool-size` to govern the memory pool for query processing and data operations. Current default is 20% of RAM. As of 3.11, this replaces `--exec-mem-pool-bytes`; the old flag remains accepted with a deprecation warning.

Example:

~~~bash
influxdb3 serve --exec-mem-pool-size=70% --file-cache-size=4GB --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Current tuning guidance suggests starting points by workload: write-heavy around 60–70% of RAM to leave room for OS cache; mixed around 70%; query-heavy around 80–90%. These are benchmark/documentation suggestions, not mandatory quotas. If OOMs or swapping occur, reduce pools/caches and trim query load before adding RAM.

### 5.5. File Cache and Snapshot Threshold

`--file-cache-size` retains frequently accessed data files in memory to cut disk/object-store reads. Too small causes cache misses; too large starves execution pools and OS memory.

`--force-snapshot-mem-size` controls the internal memory threshold before forcing a snapshot. Prior to 3.11, this was `--force-snapshot-mem-threshold`. Under rising memory pressure, lowering the snapshot threshold or cache size can help per engine documentation; adjust one parameter at a time and measure impact.

## 6. Disk: Capacity, IOPS, and Latency

### 6.1. Capacity Is Not Performance

A disk with 80% free space can still bottleneck if latency or queue depth is high. Monitor separately:

- Remaining capacity and inodes.
- Read/write IOPS and throughput (MB/s).
- Average await/latency and queue depth.
- CPU I/O wait.
- WAL growth, compaction backlog, file counts, and recovery duration.

InfluxDB 1 OSS recommends directly attached SSDs for production. Legacy hardware sizing guides suggest at least ~1,000 IOPS for recovery/availability and ~2,000 IOPS for faster cluster node recovery. These are historical baselines; validate against current workloads and storage classes.

### 6.2. InfluxDB 1.x/2.x: WAL, Data, and Compaction

TSM writes to WAL/cache then snapshots to TSM files; compaction merges files and optimizes layout. Under heavily fluctuating write loads, sharing one device between `wal` and `data` directories can cause I/O contention.

InfluxDB 1 OSS hardware sizing docs recommend placing `wal` and `data` on separate storage devices in production when write loads vary substantially. If write loads are steady, gains may be minor. Separate volumes only when sufficient devices/IOPS exist and contention is measured.

For InfluxDB 2.x TSM, monitor shard cache, TSM compaction, and disk latency. Avoid setting cache too high and starving process memory; avoid throttling compaction arbitrarily since TSM files can accumulate.

### 6.3. InfluxDB 3 Core: Local Disk and Object Storage

InfluxDB 3 Core supports object storage or local disk depending on deployment. Local WAL and files/caches still need adequate capacity and I/O; when using object storage, its latency, request rate, and throughput become part of the query/write path.

Never assume object storage behaves like a local disk with uniform latency. Measure GET/PUT times, throughput, retries, connection pools, and network RTT. With local file object store, check disk IOPS and filesystem; with cloud object storage, check quotas, regions, and network paths.

### 6.4. InfluxDB 3 Enterprise: Compaction and Upgraded Storage Engine

For the upgraded storage engine (default for new 3.11+ clusters), Enterprise docs provide reference metrics:

| Metric | Healthy | Warning | What to check |
| --- | ---: | ---: | --- |
| Cache hit rate | Above 80% | Below 60% | Working set, `--file-cache-size`, cache recency |
| Rows read / rows returned | Below 100:1 | Above 1000:1 | Predicates/time range and extra scanned rows |
| WAL file count | Below 50 | Above 100 | WAL flush concurrency and compaction capacity |
| Gen0 file count | Below 100 | Above 200 | Compaction input budget, write rate, and snapshot size |

These thresholds apply to the upgraded storage engine—do not apply them as universal SLOs for the Parquet engine, InfluxDB 1.x/2.x, or every deployment. When WAL/Gen0 file counts climb steadily, check whether compaction keeps pace with ingest before merely adding disk space.

## 7. Bandwidth and Network Latency

### 7.1. Network Paths to Measure

- Telegraf/apps to the InfluxDB write endpoint.
- Dashboards/API clients to the query endpoint.
- Cluster nodes exchanging metadata, replication, or query traffic.
- InfluxDB to object storage.
- Backup/restore jobs and monitoring collectors.

Even a server with a 10 Gb/s NIC can be slow if object-store RTT is high, packet retransmissions spike, or connection pools are capped. Measure throughput, RTT, packet loss, retransmits, connection counts, and response latency.

### 7.2. Estimating Ingest Bandwidth

Rough estimate:

\[
Bandwidth_{raw} \approx PointsPerSecond \times AverageBytesPerPoint
\]

Then add HTTP/TLS overhead, tag/field encoding, protocol headers, retries, and replication. If compression is enabled, measure actual wire bytes; never treat uncompressed line protocol size as actual network bandwidth.

For example, 100,000 points/s averaging 100 bytes/point generates roughly 10 MB/s raw payload before overhead. This is an estimate for capacity planning; `AverageBytesPerPoint` must be measured from real data.

### 7.3. InfluxDB 3 and the Object-Store Connection Pool

InfluxDB 3 offers `--object-store-connection-limit` to cap connections to object storage. Too small a pool stalls parallel reads/writes; too large can breach provider limits or create excessive concurrent requests.

Example configuration for heavy object-store traffic:

~~~bash
influxdb3 serve --object-store-connection-limit=200 --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

The value `200` merely illustrates the option, not a default recommendation. Measure object-store latency, request concurrency, retries, and provider limits before changing it. When using local file object store, connection pools rarely need raising as with remote object storage.

### 7.4. Network Bottlenecks and Mitigations

- High RTT: co-locate InfluxDB, object storage, and clients within the same region/network topology.
- Retransmits/drops: inspect NICs, MTU, firewalls, overlay networks, and congestion.
- Saturated throughput: consider higher NIC/instance bandwidth or distributing ingest/query load.
- Connection churn: configure keep-alive/pools properly and avoid recreating clients repeatedly.
- Object-store throttling: smooth bursts, retry with backoff/jitter, and monitor provider quotas.

## 8. Concurrent Query Limits: Concepts and Goals

### 8.1. Concurrency vs. Parallelism

- **Query concurrency:** number of queries allowed to execute simultaneously.
- **Query parallelism:** number of threads/partitions a single query can utilize.
- **Queue size:** number of queries allowed to wait when slots are full.
- **Query timeout:** maximum duration a query may run.
- **Memory budget:** amount of RAM queries are permitted to allocate.

One query can use multiple DataFusion threads; 20 concurrent queries does not mean 20 CPU cores suffice. Conversely, setting concurrency too high lets too many queries contend simultaneously. Admission control protects the server by capping active resource-consuming queries and regulating queues.

### 8.2. Choosing Limits from Budgets

Consider:

1. Available cores and query parallelism.
2. Memory genuinely remaining after OS, caches, WAL, and background tasks.
3. Average and tail cost of the heaviest query.
4. Concurrent dashboards/users and refresh intervals.
5. Ingest load that must be prioritized.
6. Queue wait latency acceptable to applications.

If a single heavy query can allocate several GB of RAM, safe concurrency cannot be derived from core count alone. Run load tests to measure peak memory/query, p95/p99, and queue wait.

## 9. InfluxDB 1.x: Separate InfluxQL and Flux Limits

### 9.1. InfluxQL Coordinator

In InfluxDB 1.x, `[coordinator]` governs InfluxQL queries:

| Option | Function | Default |
| --- | --- | --- |
| `max-concurrent-queries` | Maximum running queries | `0` = unlimited |
| `query-timeout` | Maximum duration before aborting query | `0s` = unlimited |
| `log-queries-after` | Slow-query logging threshold | `0s` = no time-based logging |
| `max-select-point` | Maximum points a `SELECT` query may process | `0` = unlimited |
| `max-select-series` | Maximum series a `SELECT` query may process | `0` = unlimited |
| `max-select-buckets` | Maximum time buckets in `GROUP BY time` | `0` = unlimited |

Example `influxdb.conf`:

~~~toml
[coordinator]
  max-concurrent-queries = 10
  query-timeout = "30s"
  log-queries-after = "5s"
  max-select-point = 1000000
  max-select-series = 100000
  max-select-buckets = 10000
~~~

These numbers are illustrative only. Setting point/series/bucket limits too low aborts valid queries; leaving everything at 0 permits unbounded queries. Choose based on workloads and monitor errors after deployment.

### 9.2. Managing Running Queries

InfluxQL provides `SHOW QUERIES` to inspect query IDs, statements, databases, durations, statuses, and users. Use `KILL QUERY` to terminate an overloading query:

~~~sql
SHOW QUERIES
KILL QUERY 36
~~~

Do not kill a query solely because it crosses an arbitrary duration threshold. Check whether it scans a wide range, is needed by an operational task, or can be rewritten as an aggregate query.

### 9.3. Flux Controller

When using Flux in InfluxDB 1.x, settings reside in `[flux-controller]`, separate from `[coordinator]`:

~~~toml
[flux-controller]
  query-concurrency = 8
  query-initial-memory-bytes = 10485760
  query-max-memory-bytes = 104857600
  total-max-memory-bytes = 838860800
  query-queue-size = 50
~~~

The Flux controller manages concurrent Flux queries, initial/max memory per query, total memory, and queueing. Zero values in several options mean unlimited. `total-max-memory-bytes` must cover the initial allocation of all running queries; never set it lower than `concurrency × initial memory`.

### 9.4. HTTP Connection/Write Limits

InfluxDB 1.x also enforces `[http]` limits independent of query concurrency:

- `max-connection-limit`: maximum open connections.
- `max-concurrent-write-limit`: concurrent write requests processed.
- `max-enqueued-write-limit`: write requests queued.
- `enqueued-write-timeout`: time a write may wait in the queue.
- `max-body-size`: request body cap; exceeding it returns HTTP 413.

Do not confuse connection limits with query limits. When clients suffer refused connections, check the HTTP layer before altering coordinator query settings.

## 10. InfluxDB 2.x: Query Concurrency, Memory, and Queue

### 10.1. Query Controls

InfluxDB OSS 2.x provides:

| Option | Function |
| --- | --- |
| `query-concurrency` | Maximum concurrent queries; `0` is unlimited |
| `query-initial-memory-bytes` | Initial memory allocated per query |
| `query-memory-bytes` | Maximum memory per query; defaults to unlimited |
| `query-max-memory-bytes` | Total query memory budget; defaults to `concurrency × query memory` |
| `query-queue-size` | Maximum queued queries; `0` is unlimited |

Example TOML configuration:

~~~toml
query-concurrency = 8
query-initial-memory-bytes = 10485760
query-memory-bytes = 104857600
query-max-memory-bytes = 838860800
query-queue-size = 50
~~~

This illustrates quota relationships, not universal sizing for every instance. Enforcing memory/concurrency caps can cause large queries to be rejected or terminated; monitor query errors and queue waits after rollout.

### 10.2. Monitoring Flux Queries

Enable `flux-log-enabled` to log query details such as response size, compile duration, execute duration, max allocated memory, and total allocated memory. This is disabled by default. Enable it only during investigations or per log policy because query text and log volume can be sensitive or grow quickly.

### 10.3. TSM Shard Cache

`storage-cache-max-memory-size` caps per-shard cache; once reached, the shard rejects writes until snapshots free space. Monitor write rejections alongside cache snapshots and compaction. Do not increase per-shard cache solely to dodge write rejections when host RAM is insufficient.

## 11. InfluxDB 3 Core and Enterprise: Query Admission and Resource Limits

### 11.1. Query Concurrency as of InfluxDB 3.12

Starting in InfluxDB 3.12, `--max-concurrent-queries` has a finite default replacing earlier nearly unbounded behavior. Excess queries are queued for slots rather than all starting simultaneously.

The default is calculated as:

\[
Limit = \max(50,\ 4 \times P)
\]

Where `P` is effective query parallelism: the lesser of available CPU cores (licensed core count in Enterprise) and `--num-datafusion-threads`.

Setting the limit below `max(16, P)` triggers a startup warning; such low caps suit testing rather than typical production. Check release/version notes before upgrading since default behavior changed in 3.12.

### 11.2. Startup Configuration

Set via `--max-concurrent-queries` or environment variable `INFLUXDB3_MAX_CONCURRENT_QUERIES`. Example:

~~~bash
influxdb3 serve --max-concurrent-queries=64 --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3
~~~

Use 64 only if benchmarks confirm RAM, DataFusion parallelism, and storage can sustain it. A handful of heavy analytical queries can consume more memory/CPU than dozens of light dashboard queries.

### 11.3. Runtime API in Enterprise

InfluxDB 3 Enterprise provides runtime endpoints to read, update, or reset query concurrency:

~~~bash
# Read current limit
curl --request GET "https://influx.example.internal/api/v3/configure/query_concurrency_limit" --header "Authorization: Bearer $INFLUX_TOKEN"

# Set a runtime limit
curl --request PUT "https://influx.example.internal/api/v3/configure/query_concurrency_limit" --header "Authorization: Bearer $INFLUX_TOKEN" --header "Content-Type: application/json" --data '{"max_concurrent_queries":32}'

# Restore startup configuration
curl --request DELETE "https://influx.example.internal/api/v3/configure/query_concurrency_limit" --header "Authorization: Bearer $INFLUX_TOKEN"
~~~

This endpoint is Enterprise-only; do not assume Core provides a matching runtime API. Values below 16 require `force=true`; `0` is invalid. Runtime adjustments must be paired with queue and query latency monitoring to avoid merely shifting bottlenecks from CPU to queue wait.

### 11.4. Memory Pool and Cache

`--exec-mem-pool-size` governs the pool for query execution/data operations; `--file-cache-size` caches frequently accessed data files. They serve distinct purposes. Too small a query pool slows or fails queries due to memory exhaustion; too large a cache starves OS and execution pools.

### 11.5. Distinguishing Core and Enterprise

| Capability | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- |
| `--max-concurrent-queries` | Available, per version | Available, per version |
| Queuing queries over limit from 3.12 | Yes, per resource limits | Yes, per resource limits |
| Runtime query concurrency API | Do not assume present | Provides `/api/v3/configure/query_concurrency_limit` |
| Licensed core allocation | Not gated by Enterprise license | Yes; thread counts capped by license |
| Specialized cluster node modes | Limited by edition | Supports `ingest`/`query`/`compactor` modes and role-based scaling |

## 12. Designing Queries to Reduce CPU, RAM, and I/O

Concurrency limits protect the server, while efficient queries reduce resource demand from the outset.

- Always bound time ranges to the question; avoid scanning full history when only 15 minutes are needed.
- Select required fields/columns instead of `SELECT *`.
- Use selective predicates on time and appropriate tags/columns.
- Aggregate/downsample data for long-range historical dashboards.
- Avoid broad regex, high-cardinality group-bys, and unnecessary joins.
- Limit series counts and returned rows; use pagination/chunking for large outputs.
- Prevent panels from firing near-identical queries on overly tight refresh intervals.
- For repeated queries, consider materialized/rollup datasets or version-appropriate tasks.

InfluxQL example with clear time bounds and predicates:

~~~sql
SELECT mean("temperature_c")
FROM "sensor_readings"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
GROUP BY time(1m), "device"
FILL(none)
~~~

Flux example in InfluxDB 2.x:

~~~flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "sensor_readings")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "plant-a")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
~~~

SQL example in InfluxDB 3:

~~~sql
SELECT
  date_bin(INTERVAL '1 minute', time) AS minute,
  device,
  AVG(temperature_c) AS temperature_mean
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'plant-a'
GROUP BY minute, device
ORDER BY minute
~~~

Examples only illustrate narrowing scope and aggregating. Measurement/table names, tags/columns, and syntax must match your actual server schema and query language.

## 13. Monitoring Running Queries and Identifying Resource Consumers

### 13.1. InfluxDB 1.x

`SHOW QUERIES` lists active queries; `KILL QUERY <qid>` stops a specific query. Combine with `log-queries-after` for slow-query logging and coordinator caps to prevent runaway queries.

### 13.2. InfluxDB 2.x

Enable Flux query logging during investigations. Inspect runtime configuration via `influx server-config` or `/api/v2/config` using an operator token rather than relying solely on TOML files, as CLI flags or environment variables override file settings.

### 13.3. InfluxDB 3 Enterprise

Enterprise provides system tables for server and query visibility. Example querying recent query history:

~~~sql
SELECT
  id,
  query_text,
  execute_duration,
  end2end_duration,
  max_memory,
  running,
  cancelled
FROM system.queries
ORDER BY issue_time DESC
LIMIT 20
~~~

Inspect high-CPU threads:

~~~sql
SELECT *
FROM system.threads
WHERE cpu_usage > 90
ORDER BY cpu_usage DESC
~~~

`system.queries` records recent query state, execution timings, and memory; `system.threads` exposes saturated threads. System table availability and columns depend on edition/version.

### 13.4. Trend-Based Alerting

Monitor queue wait, active query count, p95/p99 query latency, peak query memory, OOMs, swap, per-thread CPU, disk await, object-store latency, WAL/file counts, and errors/retries. A single isolated metric rarely pinpoints a bottleneck; correlate metrics at matching timestamps.

## 14. Diagnosing by Symptom

| Symptom | Possible cause | Verification steps |
| --- | --- | --- |
| 100% CPU on a few cores | Capped thread pools, concentrated parsing/queries | Check per-thread CPU, runtime thread allocation, and query patterns |
| High host-wide CPU | High query concurrency, heavy aggregations, compaction | Temporarily reduce query admission, identify top resource-consuming queries |
| Rising RAM and swapping | Unbounded query memory, oversized caches/pools | Check query memory, execution pool, cache, and container limits |
| OOM kill | Process exceeded RAM/cgroup limit | Correlate RSS, peak query memory, and kernel OOM logs |
| High disk I/O wait | Contention among WAL, compaction, and reads | Check IOPS/await/queues, separate WAL/data if suitable |
| Disk nearly full | Growing WAL/TSM/Parquet/Gen0 or logs | Check retention, compaction, WAL, and storage growth |
| Queries waiting long in queue | Low concurrency limit or slow queries | Inspect running queries, queue wait, and query plans |
| Query timeouts | Broad ranges, large scans, memory starvation | Narrow time ranges, filter early, raise pools only after measuring |
| Write timeouts when queries spike | Queries starving shared CPU/IO from ingest | Lower query concurrency, isolate ingest/query nodes if available |
| High object-store latency | Network RTT, throttling, pool size, or provider limits | Measure GET/PUT latency, connection pools, and retries |
| HTTP 429 on InfluxDB 3 | WAL buffer backpressure or version admission limits | Retry with backoff, smooth bursts, inspect WAL and server metrics |
| Many identical queries | Rapid dashboard refreshes or duplicate app requests | Widen refresh intervals, coalesce requests, cache in app tier |

## 15. Controlled Tuning Workflow

1. Capture baselines under both normal and peak loads.
2. Classify the bottleneck: CPU, RAM, disk, network, query concurrency, or storage engine.
3. Confirm exact version/edition and parameters valid for that engine.
4. Pick one small change: e.g., lowering concurrency, setting a query timeout, or sizing one cache.
5. Run a representative workload long enough to span ingest, dashboards, and background compaction.
6. Compare throughput, p95/p99, queue wait, errors, CPU/RAM/I/O, and dropped data.
7. Retain changes only if target KPIs improve without hurting durability or ingest SLAs.
8. Document old/new configs and rollback steps.

Never change CPU threads, memory pools, caches, query concurrency, and timeouts simultaneously. Changing multiple knobs at once obscures causality.

## 16. Practice Lab: Limiting Resources and Query Concurrency

Run the lab against a test instance, synthetic data, and test dashboards. Never apply new limits directly in production without a rollback plan.

### Step 1 — Prepare Workload

Generate telemetry across multiple sites/devices with steady ingest and short dashboard queries. Add long analytical queries to simulate heavy workloads.

### Step 2 — Record Baseline

Record per-core CPU, available RAM/RSS, swap, disk IOPS/await, network bytes/RTT, write points/s, query p95/p99, and concurrent queries with aligned timestamps.

### Step 3 — Generate CPU Load

Execute multiple concurrent grouping/aggregation queries over long time ranges. Observe per-thread CPU and query latency. Narrow time ranges or filter earlier to compare CPU usage and runtime.

### Step 4 — Generate RAM Pressure

Run queries returning many series/intermediate rows in the lab. Observe memory pools, RSS, swap, and OOM behavior. On 2.x, test `query-memory-bytes` caps; on 3.x, test lower execution pools before restoring baseline settings.

### Step 5 — Check Disk Behavior

Monitor disk latency during ingest and compaction. On TSM, inspect WAL/TSM and cache snapshots; on InfluxDB 3, inspect WAL, file cache, and object-store latency per deployment.

### Step 6 — Cap Query Concurrency

In InfluxDB 1.x/2.x labs, configure finite query and queue limits. In InfluxDB 3.12+, configure `--max-concurrent-queries` or use the Enterprise runtime API. Send queries exceeding the limit and observe queue wait, responses, and ingest impact.

### Step 7 — Test Timeouts and Query Cancellation

Set practical query timeouts in the lab; run queries exceeding the timeout and record server/client responses. On InfluxDB 1.x, run `SHOW QUERIES` and `KILL QUERY` to stop test queries.

### Step 8 — Test Network/Object Store

In a simulated environment, inject RTT or bandwidth caps toward object storage. Observe query latency, retries, and connection pools. Never induce disconnects or throttling against production systems.

### Step 9 — Report

Compile a before/after table: version/engine, CPU, RAM, disk latency, network, concurrency, queue wait, query p95/p99, ingest throughput, errors, and altered settings. State clearly which changes are kept and why.

## 17. Production Checklist

- [ ] Verified exact version, edition, and storage engine.
- [ ] Measured per-core/thread CPU rather than aggregate CPU alone.
- [ ] Monitored available RAM, process RSS, execution pools, caches, swap, and OOMs.
- [ ] Measured disk IOPS, latency/await, queue depth, free space, and inodes.
- [ ] Monitored network throughput, RTT, retransmits, and object-store latency.
- [ ] Classified workload as write-heavy, query-heavy, mixed, or bursty.
- [ ] Optimized query time ranges, predicates, projections, and aggregations.
- [ ] InfluxDB 1.x has separate InfluxQL and Flux limits where applicable.
- [ ] InfluxDB 2.x has calibrated query concurrency, per-query memory, total memory, and queues.
- [ ] InfluxDB 3.12+ query concurrency limits and queues verified per version.
- [ ] Enterprise runtime query concurrency API used strictly on Enterprise.
- [ ] Execution memory pool and file cache leave headroom for OS/WAL/background tasks.
- [ ] IO/DataFusion threads match storage engine and licensed core count.
- [ ] WAL/TSM/Parquet/object storage and compaction backlogs monitored.
- [ ] Timeouts, queues, and admission limits align with SLAs; defaults are not left unlimited blindly.
- [ ] Dashboards avoid excessive duplicate queries or overly aggressive refresh intervals.
- [ ] Representative benchmarks run, changing one parameter at a time.
- [ ] Rollback plan and change owner defined before rollout.

## 18. Official Documentation for Verification

1. [InfluxDB 1 OSS — Hardware sizing guidelines](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/): CPU/RAM/IOPS, query complexity, SSDs, and separating WAL/data.
2. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): coordinator, Flux controller, HTTP connection/write limits, and timeouts.
3. [InfluxDB 1 OSS — InfluxQL query management](https://docs.influxdata.com/influxdb/v1/troubleshooting/query_management/): `SHOW QUERIES`, `KILL QUERY`, and query limits.
4. [InfluxDB OSS 2.x — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): query concurrency, memory, queue, storage cache, and Flux logging.
5. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/): CPU threads, execution memory, cache, WAL, and resource monitoring.
6. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): max concurrent queries, memory pool, HTTP, and resource limits.
7. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): thread allocation, memory, cache, storage engine, and workload modes.
8. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): query concurrency, memory pool, and thread settings.
9. [InfluxDB 3 Enterprise — Server information API](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): reading/updating/resetting query concurrency limits at runtime.
10. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/performance-preview/monitor/): system tables and query history.
11. [InfluxDB 3 Enterprise — Configure cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/): ingest/query nodes and cluster scaling.
12. [InfluxDB 3 Core — System Metrics plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/): collecting CPU, RAM, disk, and network metrics.

**Key takeaway:** CPU must be examined per thread; RAM must be budgeted across queries, caches, WAL, and the OS; disks must be measured by IOPS/latency rather than capacity alone; networks must track RTT and object-store latency; and query concurrency must be paired with memory budgets and queues. Proper settings depend on version, edition, storage engine, and workload. Measure first, change one parameter at a time, re-verify, and preserve headroom for ingest, queries, compaction, and recovery.
