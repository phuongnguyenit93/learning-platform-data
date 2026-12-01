# Working set, cache hit ratio, and inference limits

## Why understand the working set and cache hit ratio?

A database management system usually does not read data directly from storage devices for every query. It keeps actively used data and index pages in memory so subsequent accesses can be served faster. The set of pages frequently accessed by a workload is called the working set. If the working set fits within the usable cache capacity and stays resident long enough, many read requests can be served from memory. If the working set is larger than the cache, or the workload continuously shifts the region of data it accesses, needed pages may be evicted before they are reused.

The cache hit ratio is a commonly used metric describing the proportion of read requests served from a cache layer. It is useful when the denominator, cache layer, and time interval are properly defined. However, a high hit ratio does not by itself prove the database is fast; a low ratio does not always indicate a problem either. A workload performing sequential scans over millions of pages may have a low hit ratio yet still achieve good throughput, whereas a workload with a 99.9% hit ratio can still be slow due to very high request volume, hot-page contention, or high-latency cache misses.

In database performance optimization, the working set and cache hit ratio must be combined with execution plans, pages read, I/O latency, CPU, memory, concurrency, and access characteristics. The goal is to determine which data truly needs to stay in memory, which cache layer is serving requests, and whether cache misses significantly impact latency or throughput.

This lesson explains how a working set forms, how to measure hits and misses, how to understand cache layers, how to recognize cache churn and scan pollution, how to compare metrics across DBMSs, and the limits of drawing conclusions from an aggregate ratio.

## Cache layers in the data read path

### DBMS buffer pool or shared buffers

Most relational DBMSs maintain a dedicated memory region to store data and index pages. The name differs by product:

- SQL Server uses the buffer pool to hold data pages and index pages.
- PostgreSQL uses shared buffers for blocks managed in its shared memory area.
- MySQL/InnoDB uses the InnoDB buffer pool to store data pages, index pages, and related structures.

When a query needs a page, the DBMS checks whether the page is available in the buffer pool. If it is, the request can be served from the database engine's memory. If not, the engine must request a read from a lower layer and then place the page into the buffer according to its cache management policy.

This is a critical cache layer for data access performance, but it is not the only cache layer. A page missing from the buffer pool does not prove the physical device had to read from disk; the operating system or device cache may already hold the data.

### Operating system cache

Some DBMSs rely heavily on the operating system cache; some configurations or I/O paths can bypass or limit the OS page cache. PostgreSQL usually reads files through the operating system, so a block not present in shared buffers can still be served from the OS page cache.

Consequently, a block read statistic at the database layer is not necessarily equivalent to a physical read from disk. It may simply mean the database engine had to ask the OS layer to supply the block.

When analyzing, you need to know whether the engine uses buffered I/O, direct I/O, or an equivalent mechanism. Do not compare a database buffer read metric with OS physical disk reads as if they share the same definition.

### Device and storage-layer cache

SSDs, controllers, storage arrays, hypervisors, and cloud storage services may have their own caches. A read request going down to this layer can be satisfied from a device cache or a distributed cache region that the operating system cannot observe directly.

These layers affect latency and throughput, yet their cache hit metrics may be invisible to the database engine. When the database reports a physical read, the actual time can still be low if the device or storage layer has a warm cache. Conversely, a read can be slow when the device queue is deep even if the data is in a lower-layer cache.

### Application-level cache

An application can cache query results, objects, metadata, or reference data. An application cache can reduce the number of queries hitting the database, but introduces requirements around invalidation, TTL, consistency, and updates after writes.

Do not lump the application cache together with the buffer pool when computing a cache hit ratio. A request served from Redis or local memory does not pass through the database buffer pool; the two metrics measure different layers.

### Generalized path

~~~mermaid
flowchart TD
    A[Application sends query] --> B[Database engine requests page]
    B --> C{Page in buffer pool?}
    C -->|Yes| D[Serve from database memory]
    C -->|No| E[Read from OS or I/O layer]
    E --> F{Lower layer cached?}
    F -->|Yes| G[Serve from OS or storage cache]
    F -->|No| H[Read from storage device]
    G --> I[Load page into buffer pool]
    H --> I
    I --> D
    D --> J[Apply filters and return result]
~~~

The diagram illustrates only a simplified read path. Some DBMSs use direct I/O, asynchronous I/O, read-ahead, parallel reads, or separate cache tiers. A query may also read many pages and traverse multiple paths within a single execution.

## What is the working set?

### The dataset used by a workload over a time interval

The working set is the set of pages or data frequently accessed by a workload during the observation window. It does not necessarily equal the entire database size. A 5 TB database can have a hot read working set of only a few tens of GB if most queries focus on recent data and a few reference tables. Conversely, a broad analytical scan workload may need to access a very large fraction of data in a short period.

The working set depends on:

- The actual set of queries and the frequency of each query.
- Key distribution and data skew.
- The workload's lookback window, such as a few minutes, one hour, or one day.
- The degree of page reuse over time.
- Page size and the number of pages accessed.
- The read/write ratio and how the engine handles dirty pages.
- Concurrency levels and contention across workloads.
- Background tasks such as backups, vacuum, checkpoints, index maintenance, or reporting.

Therefore, the working set is not a fixed constant. It varies by peak hours, days of the week, seasonality, batch jobs, and application changes.

### Data working set and index working set

A query may read many index pages while retrieving only a few data pages. Another workload may scan a large table while barely using any index. Therefore, consider separately:

- Table or heap pages.
- Clustered index or primary storage structure pages.
- Secondary index pages.
- Relevant metadata and internal structure pages.
- Temporary pages or intermediate data when queries sort or hash.

A small, hot index can account for a significant share of the working set. Adding unnecessary indexes can make them compete for buffer pool space with data pages and critical indexes. Indexes help reduce the number of rows read, but they also consume cache memory and increase write costs.

### Working set over time

A useful perspective is tracking the number of unique pages accessed across different time windows. For example:

- Over 1 minute: pages currently under continuous access.
- Over 15 minutes: the data region serving the short-term workload.
- Over 1 hour: the set of pages commonly used during business hours.
- Over 24 hours: including periodic reports and background tasks.

A window that is too short may miss periodic queries. A window that is too long may merge cold and hot data into one large set, making it hard to determine useful cache capacity.

If page-access tracing or telemetry is available, you can estimate the working set by window. Otherwise, use indirect indicators such as buffer residency, page reads, query fingerprints, table/index access frequency, and degree of reuse.

### Working set is not the same as database size

You should not demand RAM equal to total database size. A large database can perform well if the workload has high locality and a small working set. Even a small database can generate heavy I/O if the workload accesses data randomly and continuously while cache is contended.

Conversely, relying solely on an estimated working set to size RAM is insufficient. The DBMS also needs memory for connections, sorts, hash joins, aggregations, plan caches, locks, background tasks, and the OS. You must account for the total memory budget and concurrent usage.

## Cache hit ratio and how it is calculated

### Basic formula

Conceptually, if a cache layer records the number of page read requests served from cache as hits and requests where the page was not found in cache as misses, you can calculate:

~~~text
hit_ratio = hits / (hits + misses)
miss_ratio = misses / (hits + misses)
~~~

For example, in a measurement window with 9,900,000 cache hits and 100,000 misses:

~~~text
hit_ratio = 9,900,000 / 10,000,000 = 99%
miss_ratio = 1%
~~~

A 99% ratio sounds high, yet 100,000 misses during the window can still generate significant I/O. If each miss requires reading an 8 KB page, total data requested from lower layers may be around 800 MB before accounting for read-ahead, lower-layer caches, compression, and other factors. If those misses have high latency or lie on the query's critical path, they can dominate p95/p99.

### The ratio must be tied to a cache layer

Always state clearly where the hit ratio is measured:

- Database buffer pool hit ratio.
- OS page cache hit ratio.
- Storage cache hit ratio.
- Application cache hit ratio.
- Cache hit of a distributed service.

A 99% hit ratio in an application cache cannot be compared directly to 99% in a database buffer pool. Each layer has a different request set, unit size, eviction mechanism, and measurement method.

### The ratio must be tied to a time interval

A cumulative counter since database startup can mask newly emerging issues. For example, a system runs well for weeks with a warm cache, and then a heavy report causes cache churn for 10 minutes. The cumulative ratio may still remain very high because prior history dominates the denominator.

When diagnosing, compute counter deltas over a defined measurement interval:

~~~text
hits_delta = hits_end - hits_start
misses_delta = misses_end - misses_start

interval_hit_ratio =
    hits_delta / (hits_delta + misses_delta)
~~~

Record the start/end timestamps, the running workload, and whether counters were reset by a restart or failover. If counters reset, naive subtraction yields incorrect results.

### Hit ratio does not show the severity of misses

Two workloads with the same 99% hit ratio can have vastly different costs:

| Workload | Hits | Misses | Hit ratio | Notes |
|---|---:|---:|---:|---|
| A | 99,000 | 1,000 | 99% | Only 1,000 misses in the interval |
| B | 99,000,000 | 1,000,000 | 99% | One million misses can generate heavy I/O |
| C | 9,900 | 100 | 99% | Few misses, but each miss may be very slow |
| D | 99,900,000 | 100,000 | 99.9% | Higher ratio, yet total read volume still matters |

Also check absolute miss counts, bytes read, IOPS, latency, queue depth, number of affected queries, and per-query latency.

### Not every cache miss is a physical read from the device

A miss in the database buffer pool may be served by the OS page cache. A read from the database may be satisfied by the storage cache. Therefore, do not multiply buffer misses by page size and claim that is the physical disk read volume.

To determine actual I/O, correlate metrics across layers: database read counters, OS disk I/O, storage latency, and infrastructure monitoring tools. Understand each counter's definition before adding or comparing them.

## Measuring working set and cache by DBMS

### PostgreSQL

PostgreSQL uses shared_buffers to cache blocks inside the database engine and typically also benefits from the OS page cache. Statistics views provide the number of blocks found in shared buffers and the number of blocks requested from the OS layer.

Commonly used sources include:

- pg_stat_database: per-database block hit/read counters.
- pg_statio_user_tables and pg_statio_user_indexes: I/O statistics per table and index.
- pg_stat_io in supported versions: I/O statistics by backend/object/context.
- pg_buffercache extension: inspect blocks currently resident in shared buffers if the extension is installed and permissions allow.
- Wait events and OS metrics: complement with wait times and actual I/O.

Example database-level summary query:

~~~sql
SELECT
    datname,
    blks_hit,
    blks_read,
    ROUND(
        100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0),
        2
    ) AS shared_buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
~~~

This metric reflects the ratio of block hits to block reads tracked at the database/shared buffers layer according to PostgreSQL's definition. blks_read is not necessarily a physical device read because the OS page cache can satisfy it. It is also a cumulative counter; to evaluate an interval, take two snapshots and compute the delta.

If you need to know which pages currently occupy shared buffers, pg_buffercache can provide a point-in-time snapshot when queried. This is not a complete access history, and scanning cache metadata also has a cost. Do not install extensions or run heavy monitoring queries on production without following operational procedures.

### SQL Server

SQL Server uses the buffer pool to cache data pages and index pages. You can inspect performance counters, DMVs, and execution plans to evaluate the buffer cache, page reads, memory pressure, and queries generating high logical reads.

Commonly used sources:

- Performance counters such as Buffer Manager and Memory Manager.
- sys.dm_os_performance_counters to read engine counters.
- sys.dm_os_buffer_descriptors to inspect pages currently in the buffer pool by database/file/object when permissions permit.
- sys.dm_exec_query_stats and the plan cache to find queries with high logical reads.
- Wait statistics to distinguish I/O waits from other wait types.

SQL Server provides the Buffer cache hit ratio counter. This counter is typically interpreted alongside Buffer cache hit ratio base and sampling intervals; a cumulative value or a single snapshot is not enough to draw conclusions about the current workload. Track metrics over time and correlate with page reads, physical reads, page life expectancy, memory grants, and wait events.

Page life expectancy is not a fixed lifetime for every page and should not use a universal threshold for all servers. A rapid drop can signal memory pressure or a large scan workload, but you must consider NUMA nodes, memory size, workload, and related counters.

### MySQL/InnoDB

The InnoDB buffer pool caches data pages and index pages. Several useful counters:

- Innodb_buffer_pool_read_requests: logical read requests from the buffer pool.
- Innodb_buffer_pool_reads: number of times InnoDB had to read a page from disk per the counter definition.
- Innodb_buffer_pool_read_ahead and related counters: read-ahead activity.
- Buffer pool pages data/free/dirty: buffer region utilization states.
- Performance Schema: helps observe I/O and object activity.

You can quickly view several status variables:

~~~sql
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_read%';
~~~

A reference ratio can be estimated from the deltas of read_requests and reads:

~~~text
estimated_hit_ratio =
    1 - (delta_Innodb_buffer_pool_reads /
         delta_Innodb_buffer_pool_read_requests)
~~~

This is an estimate based on the counters above, not the sole definition for all versions or monitoring purposes. Take deltas over the same interval, check for counter resets, and consult the documentation for your running version. InnoDB uses read-ahead, eviction, and multiple read paths, so do not interpret each counter as an independent physical I/O without understanding its semantics.

### Do not compare DBMSs directly

PostgreSQL, SQL Server, and MySQL differ in cache architecture, page size, request counting, OS cache usage, and counter names. A 99% ratio in one product is not necessarily equivalent to 99% in another.

When comparing, normalize the questions rather than comparing raw numbers:

- How many pages are requested within the same time window?
- How many requests are not satisfied from the buffer pool?
- How many bytes or I/O requests actually reach storage?
- What are p50/p95/p99 I/O latencies?
- Which queries generate misses and which SLOs do they impact?
- Is an OS or storage cache absorbing those misses?

## Signs the working set does not fit the cache

### Cache churn

Cache churn occurs when pages are continually loaded and evicted because the buffer region cannot retain the set of reused pages. Signs may include:

- Continuously rising buffer misses or page reads.
- The same group of tables/indexes being read repeatedly.
- Hit ratio dropping during peak hours or batch runs.
- I/O latency and queue depth rising at the same time.
- Queries that are normally fast with a warm cache slowing down after another workload runs.
- Rising page evictions or shifting memory pressure indicators.

To confirm churn, you need to know which pages are reused and which are evicted. A single cache snapshot cannot prove continuous eviction. You can combine tracing, query stats, page access telemetry, OS metrics, and interval comparisons.

### Scan pollution

A query performing a sequential scan of a large table can bring many low-reuse pages into the buffer pool, pushing hot OLTP pages out. This is often called scan pollution or cache pollution.

Some engines have cache management strategies to reduce the impact of long scans, though behaviors differ. Inspect scan type, data size, batch frequency, and affected hot pages.

Mitigations may include:

- Filtering data early to shrink scan scope.
- Using an appropriate index if the predicate is sufficiently selective.
- Running heavy reports on a replica or dedicated analytics system when appropriate.
- Scheduling batches outside peak OLTP hours.
- Using partition pruning to avoid reading unnecessary partitions.
- Optimizing projection to reduce row width and data volume read.
- Re-measuring cache churn and OLTP latency after tuning.

Not every scan is bad. If a query needs most of a table, a sequential scan can be cheaper than many scattered lookups. Evaluate the overall workload and its impact on the hot cache.

### Working set larger than usable cache

If the workload routinely accesses a page set much larger than the usable cache, cache misses can happen continuously. However, adding RAM only helps when:

- The database engine can actually use the additional memory.
- The host is not constrained by a memory cap or container limit.
- Memory is not consumed entirely by sorts, hashes, or connections.
- The storage layer or CPU is not already the dominant bottleneck.
- The workload has enough locality that a larger cache keeps pages that will be reused.

If a query reads each page only once in a streaming fashion, increasing the buffer pool may not raise the hit ratio noticeably. If hot data is concentrated and heavily reused, increasing the cache can cut I/O substantially.

### Hot set and skew

Certain tenants, customers, or products may be accessed far more frequently than the rest. The working set of the hot group may be small, yet access frequency is very high. If cache eviction fails to prioritize hot pages properly or multiple workloads compete, critical pages can be evicted.

Measure distribution by query, tenant, table, index, and time interval. Do not look only at the database-wide hit ratio; an important group of queries can suffer many cache misses while other queries enjoy a very high hit ratio.

## Limits of inference from cache hit ratio

### A high ratio does not prove queries are fast

Hit ratio describes only part of the read path. A query can still be slow because:

- High CPU consumption in joins, sorts, expressions, or aggregations.
- Excessive logical reads even when all pages are in the buffer pool.
- Lock waits or latch contention.
- Insufficient memory grants causing sorts/hashes to spill to temp disk.
- Oversized result sets, slow network transfer, or slow application processing.
- High concurrency contending on the same buffers/pages or CPU.
- Write I/O, checkpoints, WAL flushes, or replication being the bottleneck rather than reads.
- A few very high-latency cache misses lying on the critical path.

A query with a 100% hit ratio can still read millions of pages from the buffer pool. Reading memory is faster than storage, not free; CPU and memory bandwidth are still consumed.

### A low ratio is not necessarily a bug

A low cache hit ratio can appear in legitimate scenarios:

- Scanning a large table sequentially just once.
- An analytical workload reading cold data in batches.
- A newly started database whose cache is not yet warm.
- Rapid data growth shifting the working set.
- One-off queries with no reuse.
- A system relying on OS cache or storage cache outside the buffer pool.

If scans have high throughput, low I/O latency, and do not harm critical workloads, a low ratio can be acceptable. The goal is not to force every query to a 100% hit ratio.

### Aggregate ratios hide critical queries

Suppose 99% of requests belong to a small lookup workload with a 99.99% hit ratio, while 1% are critical reporting queries with a 50% hit ratio and very long runtimes. The aggregate hit ratio may still look very high, yet reporting users experience severe latency.

Break analysis down by:

- Query fingerprint or query group.
- Database, schema, table, and index.
- Tenant or data slice.
- Time window and peak hours.
- Workload type: OLTP, reporting, batch.
- Latency p50/p95/p99 and affected request count.

Do not infer an API's user experience from a database-wide aggregate cache ratio.

### Cumulative counters hide fluctuations

A cumulative counter since startup can obscure short-lived incidents. If a system runs smoothly for 10 days and then hits 30 minutes of cache churn, the overall ratio may barely move. Use interval deltas and time-series charts to correlate with deployments, batch jobs, backups, or peak hours.

### Hit ratio does not measure working set size

A high hit ratio does not tell you how many GB the working set is. Estimating the working set requires knowing the unique page set, reuse frequency, reuse interval, and contention level. Cache hit ratio is a request ratio, not a capacity ratio.

A single page accessed millions of times can push the hit ratio up sharply even if millions of other pages are read once. Therefore, never multiply the hit ratio by total database size to estimate the working set.

## Practical method for measuring the working set

### Step 1: identify workloads and measurement windows

Group workloads by similar behavior: online transactions, reporting, batch, backups, or administrative queries. Note peak hours, daily/weekly cycles, and special events.

Choose windows long enough to capture reuse behavior yet short enough to expose fluctuations. You can start with 5-minute, 15-minute, 1-hour, and 24-hour intervals, then adjust to the workload.

### Step 2: compute counter deltas

Record start and end counters for the same interval. Calculate deltas for hits, misses, reads, bytes, and latency if available. Check for restarts, failovers, counter resets, and measurement units.

Do not take a cumulative value since startup and compare it against a new workload without normalizing runtime duration.

### Step 3: measure miss volume and cost

Record both absolute miss counts and data volume read. One miss might read one page, multiple pages via read-ahead, or one large request. Examine I/O requests, bytes, average latency, and tail latency.

Prioritize queries or query groups generating many misses on the critical path. A query with few misses can still suffer very high latency waiting on the device or queue.

### Step 4: identify sources of cache pressure

Correlate drops in hit ratio with:

- New query fingerprints or queries running more frequently.
- Large table scans or index scans.
- Batch/reporting jobs.
- Index rebuilds, vacuum, checkpoints, or backups.
- Parameter changes, plan regressions, or deployments.
- Increased connection count and concurrency.
- Changes in data volume or tenant distribution.

If a large report coincides with cache churn, inspect pages read and impact on OLTP queries before adding RAM.

### Step 5: estimate working set and reuse

If page- or object-level telemetry exists, identify the unique set of pages accessed in the window and their repetition frequency. Without page-level tracing, use table/index statistics, query stats, cache residency snapshots, and read counts to estimate.

Distinguish between:
- Frequently accessed data with reuse.
- Data scanned once.
- Time-window hot data.
- Cold or archive data.
- Data of a large tenant or special query group.

Express a working set estimate as a range or distribution over time rather than an exact single number when telemetry is incomplete.

### Step 6: change one factor and re-measure

You can try narrowing query scope, optimizing indexes, separating workloads, adjusting cache allocation, or adding memory if justified by evidence. Keep data, parameters, and representative load constant; re-measure misses, bytes read, I/O latency, p95/p99, CPU, and impact on other workloads.

Do not clear production caches to force a cold measurement. If you must compare cold cache versus warm cache, use a test environment or a controlled copy of the data.

## How to improve cache efficiency

### Reduce the number of pages accessed

Optimizing queries and indexes to reduce logical reads is often more helpful than merely trying to raise the hit ratio. Measures include:

- Selecting only needed columns instead of SELECT *.
- Using filter predicates that can leverage indexes.
- Creating composite/covering indexes when the workload proves they help.
- Avoiding repeated lookups across too many rows.
- Using partition pruning to skip irrelevant data.
- Pre-aggregating data at an appropriate granularity if reports repeat the same calculations.

Reducing pages read lowers CPU and cache pressure even if the hit ratio stays unchanged.

### Reduce scan pollution

If a reporting query scans large amounts of data with little reuse, consider running it on a replica or dedicated analytics system, limiting scope, batching, or using partition pruning. Some engines have scan-resistant cache mechanisms, though actual impact still needs verification.

Do not add indexes just to avoid every scan. If a query needs most of a table, a scan can be more efficient. The goal is to avoid unnecessary scans and keep one-off workloads from evicting critical hot pages.

### Keep the working set sized appropriately

You can improve residency by:
- Keeping the buffer pool large enough for hot pages and the primary workload.
- Limiting memory grants or concurrency of heavy queries where appropriate.
- Separating analytical workloads from transactional workloads.
- Scheduling batch and maintenance jobs sensibly.
- Using an application cache for rarely changing reference data if clear invalidation exists.
- Archiving cold data and shrinking scan ranges.
- Monitoring index bloat, fragmentation, and rarely used indexes.

Do not enlarge the buffer pool to the point where the OS lacks memory or sorts/hashes run short of memory. The database cache is only one part of the RAM budget.

### Check the impact of indexes

A new index can let queries read fewer pages, but it also occupies buffer pool space and increases log generation on writes. A write-heavy table with many indexes can suffer cache pressure, write amplification, and longer commit times.

After creating an index, measure:
- Logical reads and physical/buffer reads of the target query.
- Buffer residency and hits/misses over time.
- INSERT/UPDATE/DELETE cost.
- Index size.
- Cache hits of other workloads.
- Overall CPU, I/O, and p95/p99.

## Scenario interpretation example

An OLTP system has a 99.7% buffer cache hit ratio over the day. However, p95 for a lookup API spikes from 40 ms to 180 ms at the top of every hour. Operations initially assumes the high hit ratio proves the cache is not the cause.

When analyzing in 5-minute windows, the team finds:

- The overall hit ratio stays high because small lookup queries generate huge numbers of hits.
- An hourly report scans millions of pages, generating heavy read volume.
- Hot pages of the orders table face contention in the buffer pool.
- Some OLTP queries see increased buffer misses and higher p95 I/O latency.
- CPU used by the report also increases wait times for other queries.

The team breaks metrics down by query fingerprint and time. They then restrict the report by time partition, reduce columns read, move the report to an appropriate replica, and re-measure. OLTP API p95 drops while the overall hit ratio changes only slightly.

The lesson from this scenario is not that "cache hit ratio is useless." The metric still helps detect changes at the buffer layer, but it must be broken down by workload and combined with absolute misses, bytes read, I/O latency, and query latency.

## Common mistakes

- **Equating database size with working set:** much of the data may be cold and does not need to reside in RAM simultaneously.
- **Using cumulative hit ratio to evaluate the current hour:** long-term counters mask short-term cache churn.
- **Assuming a buffer miss is always a physical disk read:** OS or storage caches can satisfy it.
- **Assuming a 100% hit ratio means queries are fast:** logical reads, CPU, locks, and memory pressure can still be high.
- **Assuming a low hit ratio is always a fault:** one-time scans or analytical workloads can tolerate misses.
- **Looking only at ratios while ignoring absolute misses:** 1% of a billion requests is still huge.
- **Lumping all workloads together:** critical queries can be slow even when the overall ratio is high.
- **Multiplying hit ratio by database size to infer working set:** hit ratio measures requests, not unique bytes.
- **Adding RAM before finding the root cause:** the bottleneck may be CPU, locks, I/O queues, or unnecessary scans.
- **Dropping production caches to benchmark:** can trigger a cold-cache storm and disrupt service.
- **Adding indexes without measuring write cost:** indexes can put extra pressure on the buffer pool and logs.
- **Comparing counters across DBMSs as if identically defined:** architectures and counting rules differ.

## Checklist for evaluating working set and cache

- [ ] Identify the cache layer being measured: application, database buffer pool, OS, or storage.
- [ ] Document the exact definitions of hits, misses, and page units for the DBMS.
- [ ] Take counter deltas over time intervals, accounting for restarts/resets.
- [ ] Measure hit ratio alongside absolute misses and bytes read.
- [ ] Break down by query fingerprint, database, table/index, and workload.
- [ ] Estimate the working set by time window and reuse degree.
- [ ] Distinguish data pages, index pages, temporary data, and metadata pages.
- [ ] Monitor cache churn, scan pollution, hot sets, and data skew.
- [ ] Correlate buffer reads with OS/storage I/O and latency.
- [ ] Check CPU, locks/latches, memory grants, spills, and queue depth.
- [ ] Avoid inferring the working set from total database size or a single hit ratio.
- [ ] Re-measure both read and write workloads after changing cache, queries, or indexes.

## Conclusion

The working set describes the set of pages a workload actually reuses over a time interval; the cache hit ratio describes the proportion of requests served from a cache layer according to the system's definition. The two concepts are related, yet neither can replace the other. Hit ratio does not tell you the exact size of the working set, does not prove queries are fast, and does not directly report physical device reads.

To diagnose accurately, identify the cache layer, compute counter deltas over time, measure absolute misses and bytes read, break down by workload, and correlate with I/O latency, CPU, locks, and execution plans. When optimizing, prioritize reducing the number of pages read and protecting critical working sets; increase memory or change cache allocation only after finding evidence of memory pressure and expected benefit. Every adjustment must be verified on a representative workload to improve overall latency and throughput, not just polish a hit ratio.
