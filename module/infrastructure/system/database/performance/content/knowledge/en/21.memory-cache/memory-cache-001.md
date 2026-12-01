# Buffer pool, shared buffers, and the OS page cache

Reading data from memory is usually much faster than reading from storage devices. Therefore, a database management system keeps frequently used data pages in RAM to reduce I/O and shorten query latency. This memory area has different names depending on the product: **buffer pool** in MySQL InnoDB and SQL Server, **shared buffers** in PostgreSQL, and **database buffer cache** in Oracle. In addition, the operating system also has a **page cache** to keep file data pages in RAM. The two cache layers can work together or create duplicate caching depending on how the DBMS performs I/O.

This lesson belongs to the **Memory and Caching** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module trains a methodology for optimizing database performance based on workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory, and verifying results after tuning. Therefore, understanding the buffer pool, shared buffers, and the OS page cache helps distinguish a cache hit from real I/O, identify memory pressure, explain latency, and verify configuration changes with metrics.

## 1. Why does a database need a buffer cache?

Queries often read a subset of data repeatedly: recently updated rows, frequently used indexes, lookup tables, or pages belonging to the hot dataset. If every read had to access the storage device, latency and throughput would be bottlenecked by I/O.

The DBMS divides data into storage units called **pages** or blocks. When a query needs a page, the DBMS typically checks its own managed memory area first. If the page is already in the buffer cache, the DBMS can use the data in RAM. If not, the DBMS must request a read from the storage layer; the page can then be placed into the buffer cache so subsequent accesses can reuse it.

Key benefits:

- Reduces the number of reads from storage devices.
- Reduces latency for queries that repeatedly read the same data.
- Increases throughput when many queries share a hot dataset.
- Allows the DBMS to manage modified pages and write them to storage on an appropriate schedule.
- Avoids forcing every query to pay the full I/O cost directly.

A buffer cache does not automatically make a dataset larger than RAM fit into memory. The DBMS must choose which pages to keep, which pages can be replaced, and how to handle modified pages. Effectiveness depends on the working set, access patterns, page size, concurrency, and write policy.

## 2. Distinguishing three concepts: page, buffer, and cache

These terms are often used closely together, but they are not identical:

- **Page/block:** the unit of data that the DBMS reads or writes according to its storage structure. Page size depends on the DBMS and configuration.
- **Buffer:** a RAM region used to hold the contents of a single page while the DBMS processes it.
- **Buffer pool/cache:** a collection of buffers along with metadata and mechanisms for managing page lifecycle, page replacement, synchronization, and writing data.
- **OS page cache:** the operating system's cache for file contents, managed at the filesystem/kernel layer.

A DBMS page may be held in the database's buffer pool. In some I/O configurations, the corresponding file contents may also reside in the OS page cache. When using direct I/O or a similar mechanism, the DBMS can bypass part of the OS page cache for that data path. Therefore, you cannot assume that "reading from cache" always refers to a single layer.

## 3. The path of a read operation

A high-level read operation can proceed as follows:

```text
Application sends query
        |
        v
Optimizer creates plan
        |
        v
Executor requests page
        |
        v
DB buffer pool / shared buffers
        |
        +---- page present ----> read page in RAM
        |
        +---- page missing ----> request I/O
                                   |
                                   v
                          OS page cache (if used)
                                   |
                                   v
                          Storage device
                                   |
                                   v
                          page loaded into buffer
        |
        v
Return rows to query
```

This is a generalized model. The exact order and interaction of OS cache, direct I/O, asynchronous I/O, read-ahead, and the storage stack vary by operating system, DBMS, storage engine, and configuration.

### 3.1. Cache hit

A cache hit occurs when the needed page is already in the cache of the layer being examined. The DBMS can read the contents from RAM instead of requesting the page from the storage layer. A cache hit usually reduces I/O and latency, though access still requires CPU, synchronization, and data processing.

### 3.2. Cache miss

A cache miss occurs when the page is not yet in the cache being examined. The DBMS must fetch the page from a lower layer. However, a miss in the buffer pool does not necessarily mean the physical device had to read data: if the I/O path uses buffered I/O, the OS page cache may already hold the corresponding bytes. Conversely, a page reported by the DBMS as a cache hit does not tell the whole story about total query time, because the query can still be bounded by CPU, locks, sorts, joins, or data transfer.

### 3.3. Read-ahead and prefetch

When the DBMS predicts that a query will read consecutive pages, it may pre-read a group of pages (read-ahead/prefetch) to reduce the wait time for each individual page. This mechanism is often useful for sequential scans or large range scans. Pre-reading too much unnecessary data can consume I/O bandwidth and evict hot pages from the cache; the aggressiveness and algorithm depend on the product.

## 4. The path of a write operation and dirty pages

A DBMS usually does not write every data change immediately to the main data file at the exact moment a statement modifies a row. Instead, it can modify the page in the buffer cache and mark the page as **dirty** (modified, not yet written to the data file). Writing the page to storage is handled by a background writer, checkpoint, or the DBMS's corresponding mechanism.

A generalized model:

```text
UPDATE / INSERT / DELETE
          |
          v
Modify page in buffer pool
          |
          +----> write recovery log per WAL/redo rules
          |
          v
Page becomes dirty
          |
          v
Background writer / checkpoint / flush
          |
          v
Data files on storage
```

For a DBMS using write-ahead logging (WAL), the recovery log must be durably written according to rules before the corresponding data page is allowed to be written to the data file. This supports crash recovery. Details of flush ordering, group commit, checkpoints, and durability depend on the product, transaction mode, and configuration.

A dirty page can still be read from the buffer pool. It is not a corrupted page or uncommitted data in a simplistic sense. The dirty state only indicates that the content in RAM differs from the data file content on storage. The DBMS must ensure transaction isolation and recovery so users do not read incorrect data.

### 4.1. Checkpoints and write pressure

A checkpoint helps bound the amount of recovery work after a crash by ensuring a set of changes has been written to the required point. If checkpoints happen too aggressively or must flush too many dirty pages in a short window, the system can experience spikes in write I/O, increased latency, and reduced throughput.

If checkpoints are too infrequent, the amount of WAL that needs to be replayed after a crash may be larger and require more log storage. Checkpoint tuning is a balancing problem; you should not change it based on a single slow write burst, and instead inspect checkpoint frequency, dirty page volume, WAL/log generation, and storage latency.

### 4.2. Eviction of dirty pages

When the DBMS needs a free buffer but the candidate page is dirty, the DBMS must process that page according to its write policy before reusing the buffer. This can generate write I/O directly in the query's execution path, or be mitigated by the background writer and pre-flushing mechanisms. Therefore, a high dirty page ratio, the rate of dirty page creation, and the background flush rate should be monitored together.

## 5. Buffer pool and shared buffers across DBMSs

Names and internal structures differ, but the common goal is to keep data and index pages in RAM to serve queries.

| DBMS | Main buffer region | Key points |
|---|---|---|
| PostgreSQL | `shared_buffers` | Shared memory managed by PostgreSQL; with standard buffered I/O, the OS page cache may also keep copies of data files |
| MySQL InnoDB | InnoDB buffer pool | Holds data pages, index pages, and related structures; can configure multiple buffer pool instances depending on version |
| SQL Server | Buffer pool | Caches data/index pages in the memory manager; coexists with memory grants and other SQL Server memory regions |
| Oracle Database | Database buffer cache in SGA | Caches database blocks; works alongside SGA components and Oracle's I/O mechanisms |

### 5.1. PostgreSQL: shared_buffers

`shared_buffers` is the shared memory region PostgreSQL uses to cache data blocks. When a block to be read is already in shared buffers, the query can use the page from this region. If not, PostgreSQL requests a block read; with the standard buffered I/O path, data may be served from the OS page cache instead of the physical device.

Important points:

- `shared_buffers` is memory managed by PostgreSQL, not the entirety of RAM that PostgreSQL can use.
- The OS page cache can still contribute to caching data files.
- `effective_cache_size` is an estimate for the planner of how much cache may be available, and does not allocate real memory.
- `work_mem` is a limit/budget for certain sort/hash operations, not the size of shared buffers.
- Large queries can read many blocks and change the set of pages kept in the cache.

Example of checking configuration:

```sql
SHOW shared_buffers;
SHOW effective_cache_size;
SHOW work_mem;
```

You can view database-level summary statistics:

```sql
SELECT
    datname,
    blks_read,
    blks_hit,
    CASE
        WHEN blks_hit + blks_read = 0 THEN NULL
        ELSE round(
            100.0 * blks_hit / (blks_hit + blks_read), 2
        )
    END AS shared_buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
```

`blks_hit` represents blocks found in shared buffers; `blks_read` represents blocks requested to be read into shared buffers. `blks_read` does not confirm that the physical device performed I/O, because the OS page cache can satisfy the request. The statistics are cumulative at the database level and can be affected by other workloads; take deltas over a measurement interval and correlate with OS/storage metrics.

### 5.2. MySQL InnoDB: buffer pool

The InnoDB buffer pool is the central cache region for data pages and index pages. It also manages lists and states such as free pages, clean pages, and dirty pages. InnoDB uses a modified LRU-based replacement policy rather than simply removing the least recently accessed page from a single list.

Example of checking several variables and status metrics:

```sql
SHOW VARIABLES LIKE 'innodb_buffer_pool_size';
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_read%';
SHOW ENGINE INNODB STATUS;
```

Counters should be inspected as deltas over the same time window, for example the number of reads that had to fetch pages from storage versus reads satisfied from the buffer pool. Exact counter names and detailed meanings should be verified against your version. `SHOW ENGINE INNODB STATUS` can provide information on the buffer pool, dirty pages, I/O, and background activity.

InnoDB can use multiple buffer pool instances to reduce internal contention in appropriate configurations. Increasing the number of instances does not automatically improve every system; consider buffer pool size, CPU count, concurrency level, and version recommendations.

### 5.3. SQL Server: buffer pool

SQL Server uses the buffer pool to hold data pages read from data files. When a query needs a page, the storage engine checks for the page in the buffer pool; if not found, the page is read in. SQL Server also uses memory for the plan cache, query execution memory grants, columnstore, and other components, so the entire process memory should not be treated as the buffer pool.

Common DMVs for inspecting pages and memory:

```sql
SELECT
    COUNT(*) AS cached_pages,
    COUNT(*) * 8.0 / 1024 AS cached_mb
FROM sys.dm_os_buffer_descriptors
WHERE database_id = DB_ID();
```

You can inspect an overview of memory clerks and memory pressure via the appropriate DMVs. DMV access depends on version and server/database permissions. The `Page life expectancy` counter has historically been used as a signal, but you should not apply a single fixed threshold to all servers; look at trends, NUMA nodes, workload, and other memory pressure indicators.

### 5.4. Oracle: database buffer cache

Oracle maintains the database buffer cache inside the System Global Area (SGA). Database blocks are read into the cache and can be in a clean or dirty state. The buffer cache operates alongside redo, DB writer, and checkpoint mechanisms. Certain operations or direct path reads may take a different I/O path rather than loading pages into the regular buffer cache.

Views such as `V$DB_CACHE_ADVICE`, `V$SYSSTAT`, `V$BUFFER_POOL`, and `V$SGA_DYNAMIC_COMPONENTS` can help evaluate the cache, sizing advice, and memory components when appropriate privileges are available. Do not rely solely on a single overall hit ratio; inspect workload types, physical reads, direct reads, wait events, and response time.

## 6. What is the OS page cache?

The OS page cache is an operating system mechanism that keeps file contents in RAM as filesystem/kernel pages. When a process reads a file using buffered I/O, the kernel can return data from the page cache if it is already cached, avoiding another read from storage.

The OS page cache can serve many applications and files, not just the database. The kernel manages the cache based on system-wide memory pressure; this memory can usually be reclaimed when applications need RAM, though reclaim and writeback still carry a cost.

Key points to understand:

- The OS page cache does not understand DBMS row structures, indexes, or transactions; it caches file contents at the OS level.
- The DB buffer pool understands database pages and can manage dirty state, pinning, latching, and replacement according to DBMS rules.
- When using buffered I/O, the same data can exist in both the DB buffer pool and the OS page cache, depending on the read/write path.
- When using direct I/O or a similar mechanism, some I/O can bypass the OS page cache to avoid duplicate caching; alignment requirements and exact behavior depend on the platform.
- The OS page cache is also used for other files, so the database can compete for memory with the filesystem cache and other processes.

### 6.1. Buffered I/O and direct I/O

With buffered I/O, read/write operations go through the operating system's page cache. This leverages shared caching as well as the kernel's read-ahead and writeback mechanisms. With direct I/O, an application or DBMS can request more direct data transfer between process buffers and the device, reducing or bypassing part of the page cache.

Direct I/O is not automatically faster than buffered I/O. It can avoid keeping two copies of the same data, but the DBMS must manage its own cache effectively; alignment, I/O size requirements, and write paths can be more complex. The choice depends on engine, filesystem, kernel, storage, and workload. Only change the I/O mode following the DBMS's official guidance and validate with benchmarks.

### 6.2. Why does a DBMS still need its own cache if the OS already has a page cache?

A DBMS needs to know which page belongs to which table or index, whether a page is dirty or clean, which transaction is using it, and which page can be replaced without violating synchronization. The OS page cache does not understand those semantics. The buffer pool allows the DBMS to integrate caching with transactions, recovery, read-ahead, eviction, and internal page management.

In a buffered I/O configuration, both cache layers can be beneficial together, but they can also introduce duplicate memory overhead. In a direct I/O configuration, the DBMS relies more heavily on its own cache. Therefore, when tuning memory, you must understand the exact DBMS's I/O path instead of assuming the OS cache is always used or always bypassed.

## 7. Cache hit ratio: useful, but not sufficient

A common metric is the hit ratio:

```text
hit ratio = cache hits / (cache hits + cache misses)
```

Depending on the DBMS, the numerator and denominator may be defined differently. A high hit ratio indicates that many accesses are satisfied from the cache of the measured layer. However, it does not directly tell you whether queries are fast or slow.

Examples:

- A query reading 10 million pages with a 99% hit ratio can still perform 100,000 page reads and consume significant CPU and I/O.
- A rarely executed query may have a low hit ratio without noticeably affecting the overall workload.
- A system with a high hit ratio can still be slow due to lock waits, CPU, sort spills, network, or log flushes.
- Some misses may be satisfied by the OS page cache and thus cause no physical device reads.
- An overall cache hit ratio can mask a hot table or a group of queries with a high miss rate.

Therefore, combine the hit ratio with page read counts, physical I/O, latency, throughput, working set, wait events, and query-level metrics. Use deltas over a measurement window rather than comparing cumulative counters since startup.

## 8. Working set and cache churn

The **working set** is the subset of data frequently accessed by the workload over a period of time. If the hot working set fits in the cache, many queries can be served from RAM. If the working set is much larger than the effective cache space, pages are continuously loaded and evicted; this phenomenon can create cache churn and repeated I/O.

Examples:

- A transaction table is 500 GB, but the peak-hour workload only frequently accesses the most recent 40 GB and a few hot indexes. The cache does not necessarily need to hold all 500 GB to be effective.
- A report scanning 300 GB can push hot OLTP pages out of the cache if the scan mechanism does not limit its impact.
- A random query pattern across a large dataset can drop cache hits even after the buffer pool has been increased.

Do not estimate the working set solely by table size. Consider access frequency, row width, indexes, locality, how long data stays hot, and hourly/daily load patterns.

### 8.1. Cache pollution

Cache pollution occurs when a workload reads large amounts of data with low reuse, evicting pages with high reuse value from the cache. For example, a full table scan or an ad-hoc report can hurt the OLTP cache if the scan is large and the cache mechanism does not isolate it well.

Possible mitigations include:

- Reducing the amount of scanned data with appropriate predicates and indexes.
- Running reports on a replica or a separate analytics system if the architecture allows.
- Scheduling heavy batches during low-impact windows.
- Using partition pruning to limit the read scope.
- Adjusting scan or cache behavior if the DBMS supports it and there is evidence.

Do not blindly increase the buffer pool if the root cause is a query reading excessive data or an analytical workload competing with OLTP.

## 9. Page replacement policies and dirty-page management

A cache has finite capacity. When a new page must be loaded and no free buffer remains, the DBMS must choose a page to replace. Many DBMSs use variants of LRU (Least Recently Used), clock sweep, or algorithms with multiple lists and priorities.

Do not assume every DBMS uses a simple LRU. For example, InnoDB has a midpoint insertion mechanism to keep scans from evicting hot pages too quickly; PostgreSQL uses a clock sweep to pick buffers; other products have their own algorithms.

### 9.1. Pin, latch, and lock are not the same concept

When reading documentation about the buffer pool, distinguish:

- **Pin/reference:** keeps a page in a state where it cannot be reused while an operation needs that page, according to DBMS rules.
- **Latch:** short-term synchronization to protect a memory structure or page during internal access or updates.
- **Lock:** concurrency control at the transaction/logical data level to protect consistency and isolation.

A query can wait on a latch or a buffer pin even when it is not waiting on a transaction lock. Diagnosing memory/cache contention requires reading the exact wait event types and DBMS documentation.

### 9.2. Dirty pages and background write rate

If the rate of dirty page creation exceeds the rate the DBMS can flush over a sustained period, the number of dirty pages can grow until it causes checkpoint pressure or forces foreground operations to wait. Monitor:

- Dirty page count and percentage.
- Dirty page creation rate and flush rate.
- Checkpoint frequency and checkpoint duration.
- WAL/redo/log generation and log flush latency.
- Data-file write latency, queue depth, and throughput.

Having many dirty pages is not automatically a problem; it can be normal between two checkpoints. Look at trends, flush capacity, and impact on latency.

## 10. Buffer pool sizing and memory allocation

Increasing the buffer pool can reduce cache misses if the workload's working set is larger than the current cache region. However, server RAM is not solely for the buffer pool. You must leave memory for:

- The operating system and OS page cache if the I/O path uses it.
- DBMS processes outside the buffer pool.
- Sort/hash memory grants or work areas.
- Connection/session memory and worker stacks.
- Plan cache, metadata, shared memory, and extensions.
- Backups, monitoring, replication, agents, and auxiliary processes.
- Other applications on the same host.

If too much RAM is allocated to the cache, the OS may run low on memory, reclaim aggressively, swap, or cause memory pressure. In that situation, more DB pages may be cached, yet the overall system slows down due to swapping and memory contention.

### 10.1. Do not confuse cache with query execution memory

The buffer pool holds data/index pages reused across queries. PostgreSQL's `work_mem`, SQL Server's memory grants, and Oracle's work areas serve execution operators such as sorts, hash joins, and hash aggregates. These are different memory pools.

Increasing query memory can reduce sort/hash spills, but it makes each concurrent query consume more RAM. Increasing the buffer pool can improve cache hits, but it will not solve a hash join that needs excessive temporary memory. Identify which type of memory is lacking before tuning.

### 10.2. Size by working set, not a fixed percentage

Some deployment guides cite reference RAM percentages for the buffer pool, but the right ratio depends on:

- DBMS and version.
- Whether the host is dedicated or shared with applications.
- Size of the working set and hot indexes.
- Read/write ratio, large scans, and concurrent workload.
- Whether OS page cache or direct I/O is used.
- Memory for sorts/hashes, connections, and background processes.
- Headroom needed during backups, failover, or load spikes.

Start from baseline metrics, make small incremental changes in a test environment, monitor memory pressure and latency, and then apply changes in a controlled manner.

## 11. Metrics to monitor

No single dashboard fits every DBMS, but the following metric groups help with analysis.

| Group | Metrics | Question to answer |
|---|---|---|
| Buffer pool | Cache hit, page reads, buffer usage | Are hot pages staying in the cache? |
| Physical I/O | Read/write IOPS, throughput, latency, queue depth | Are misses causing slow storage I/O? |
| Dirty pages | Dirty count/percentage, flush rate | Is the DBMS flushing in the background fast enough? |
| Memory pressure | Available memory, swap, reclaim, page faults | Is the cache starving the system of RAM? |
| Query | Logical reads, physical reads, rows, elapsed time | Which queries read or miss the most? |
| Checkpoint/log | Checkpoint duration, WAL/redo rate, log flush latency | Are the write path and recovery causing waits? |
| Concurrency | Buffer/latch waits, pins, lock waits | Is there internal or transactional contention? |
| OS cache | Page cache, cache reclaim, direct/buffered I/O | Is the OS caching file data and under memory pressure? |

### 11.1. Measure over intervals

Read/write counters are usually cumulative since startup or stats reset. To understand the workload, take two snapshots separated by an interval and compute the delta. Correlate metrics with timestamps, query types, request counts, and concurrency levels.

Do not compare two systems purely by hit ratio if one has been running for days and the other just restarted. Compare across matching load windows, workload types, and cache warmup states.

### 11.2. Observe both the DBMS and the OS

The DBMS may report buffer misses while the OS page cache satisfies them, or the DBMS cache hit ratio may be high while the OS is swapping other memory regions. Therefore, combine database metrics with OS metrics:

- Available/used RAM, swap-in/swap-out.
- Major/minor page faults and memory reclaim.
- I/O latency, throughput, queue depth, and device utilization.
- CPU user/system/iowait and run queue.
- File cache/page cache if provided by OS tools.

On Linux, tools such as `free`, `vmstat`, `iostat`, and `/proc/meminfo` help give an overview. Interpreting the `available` field, cache, and buffers depends on the kernel version; do not treat all reported memory as simply "occupied" or "free" via naive subtraction.

## 12. Query example and how to read metrics

Suppose a query reads orders by customer:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 50;
```

When the query runs the first time and the data is not yet in cache, the DBMS may have to load index/data pages. Subsequent runs can be faster if the pages remain in the buffer pool or OS page cache.

If logical reads are high, the query may be scanning many pages in cache even without much physical I/O. In that case, increasing the buffer pool may not fix the CPU and page-access work; examine indexes, predicates, cardinality, and the execution plan.

If physical reads or storage reads are high alongside high read latency, examine the working set, scans, cache churn, and storage bottlenecks. If the DBMS reports many block reads while the storage device shows no matching I/O, the OS page cache may be serving part of the requests.

If the query is fast when run alone but slow under concurrency, check buffer/latch waits, memory pressure, cache churn, the I/O queue, and competing transactions. Do not blame everything on a "small cache" just because latency rises.

## 13. Investigation workflow when cache shortage is suspected

An actionable workflow:

1. **Identify symptoms:** which queries are slow, at what times, how did p95/p99 change, and which read/write workloads are affected?
2. **Capture a baseline:** record planning/execution time, logical/physical reads, buffer metrics, storage latency, CPU, memory, and wait events.
3. **Identify the cache layer:** is the miss at the DB buffer pool, OS page cache, or actual storage? Check the I/O mode and appropriate counters.
4. **Find the working set:** identify hot tables/indexes, data ranges, and query patterns; check whether large scans are evicting hot pages.
5. **Read the execution plan:** inspect scans/seeks, pages/rows read, predicates, cardinality, and sort/hash spills.
6. **Check memory pressure:** available RAM, swap, reclaim, memory grants, connection/session memory, and other processes.
7. **Form a hypothesis:** for example, an index scan reading too many pages, a working set larger than the cache, or OS swapping.
8. **Test one change:** optimize SQL/index, tune cache, or isolate workloads; do not change multiple variables at once.
9. **Re-measure the same workload:** use the same data, parameters, concurrency level, measurement window, and comparable cache state.
10. **Evaluate side effects:** write latency, checkpoints, memory pressure, swap, throughput, and other workloads.

## 14. Warm cache and cold cache

Benchmark results depend on cache state. A **warm-cache test** measures the system after the working set has been partially or mostly loaded into cache. A **cold-cache test** attempts to measure when the data is not yet in the relevant cache.

The two states answer different questions:

- Warm cache approximates steady repetitive workloads where hot data is accessed repeatedly.
- Cold cache approximates first-time reads, post-restart, post-failover, or queries touching new data ranges.

Cold-cache tests are hard to reproduce accurately because pages may still reside in the OS cache, storage controller cache, or device cache. Restarting the DB does not necessarily clear the OS page cache or storage caches. Do not run system-wide cache-drop commands on production servers just to create a cold-cache benchmark.

When comparing two configurations, document how the cache was prepared. You cannot directly compare a warm-cache run against a cold-cache run and conclude which configuration is faster.

## 15. Common misconceptions

- **A high hit ratio means queries are fast:** a query can still read millions of pages from cache or wait on locks/CPU.
- **A DB buffer miss is always a disk read:** the OS page cache or storage-layer cache may satisfy it.
- **The OS page cache can replace the DB buffer pool:** the OS does not manage transactions, dirty pages, and metadata with DBMS semantics.
- **Increasing cache as much as possible is always better:** it can cause RAM exhaustion, swapping, and memory pressure.
- **Buffer pool and work memory are the same thing:** they serve different purposes.
- **Every DBMS uses the same LRU:** replacement algorithms and scan resistance differ.
- **A dirty page is uncommitted or corrupted data:** dirty only means the page in RAM differs from the data file.
- **Restarting the DB creates a completely cold cache:** the OS page cache and lower-level caches may remain warm.
- **Looking only at cumulative counters:** you cannot compare workloads without taking deltas over time.
- **Looking only at database metrics:** this ignores swap, page reclaim, I/O queues, and OS memory pressure.

## 16. Practical example: distinguishing cache misses from queries reading too much

An order lookup API sees p95 rise from 40 ms to 180 ms under higher load. The dashboard shows buffer hit ratio remains around 98%, yet logical reads per request increase and CPU is high.

Investigation steps:

1. Capture the query's execution plan at low and high load.
2. Compare estimated rows, actual rows, loop counts, and index/table scans.
3. Check per-query logical reads; determine whether the query is reading many pages in cache.
4. Check whether skewed parameters cause the plan to pick scans or repeated lookups.
5. Inspect buffer pool reads and OS/storage I/O separately.
6. If logical reads are high while physical I/O is low, prioritize reducing page access work with proper SQL/indexes.
7. If physical I/O and storage latency increase together, evaluate the working set, cache churn, read-ahead, and storage capacity.
8. Re-run the workload at the same concurrency to verify p95, CPU, reads, and throughput.

In this scenario, increasing the buffer pool may not fix the root cause if most pages are already cached yet the query still reads far too many pages. Reduce the amount of work before increasing cache size.

## 17. Self-check exercises

### Exercise 1: Is a buffer miss physical I/O?

PostgreSQL reports rising `blks_read`, yet the storage device shows almost no corresponding read IOPS.

**Question:** how can this phenomenon be explained?

**Suggested answer:** `blks_read` reflects blocks requested to be read into shared buffers, and does not guarantee the physical device performed a read. With buffered I/O, the OS page cache can supply the data. Check the I/O mode, OS cache, and storage metrics at the same time.

### Exercise 2: High hit ratio but poor p95

A system has a 99.5% buffer hit ratio, yet p95 spikes under high load; logical reads/request and CPU also rise.

**Question:** what should be investigated before increasing the buffer pool?

**Suggested answer:** check the execution plan, number of pages read, scans/lookups, cardinality, loops, and query patterns. A high cache hit ratio does not rule out reading too many pages in RAM. Prioritize reducing logical reads and CPU work if that is the root cause.

### Exercise 3: A larger buffer pool makes the system slower

After increasing the buffer pool, the server begins swapping and latency rises even though the cache hit ratio is higher.

**Question:** why did this happen and what should be done?

**Suggested answer:** allocating more cache may have taken RAM away from the OS, other DB processes, or query memory, causing reclaim/swapping. Check available memory, swap-in/out, memory grants, OS cache, and workload. Try a lower cache setting, keep headroom, and measure the whole system.

### Exercise 4: Dirty pages keep climbing

During peak hours, dirty pages grow rapidly, checkpoints take longer, and write latency increases.

**Question:** what should be monitored to pinpoint the bottleneck?

**Suggested answer:** compare the dirty page creation rate against the flush rate, checkpoint duration/frequency, WAL/redo generation, log flush latency, data-file write latency, and storage queue. Inspect the write workload, batches, and checkpoint settings before tuning.

### Exercise 5: Cold-cache benchmark

A team restarts the DB, runs a benchmark, and calls it a cold-cache test.

**Question:** is that conclusion solid enough?

**Suggested answer:** not yet. The OS page cache, storage controller, or device cache may still hold data. Document clearly which cache was cooled, the preparation steps, and measurement limitations; do not arbitrarily drop caches on a production system.

### Checklist for investigating buffer pool and OS page cache

- [ ] Identified the DBMS, version, and I/O path in use.
- [ ] Distinguished pages, buffer pool/shared buffers, and OS page cache.
- [ ] Understood which layer the measured cache hit/miss counters belong to.
- [ ] Computed counter deltas over a time window.
- [ ] Measured logical reads, physical I/O, and storage latency.
- [ ] Identified the working set, hot pages, and large scan workloads.
- [ ] Monitored dirty pages, flushing, checkpoints, and log generation.
- [ ] Checked available RAM, swap, reclaim, and memory grants.
- [ ] Distinguished buffer cache from query execution memory.
- [ ] Checked execution plans and how much data queries actually read.
- [ ] Compared warm-cache and cold-cache runs with clear preparation conditions.
- [ ] Re-measured the full workload and checked side effects after tuning.

The buffer pool, shared buffers, and OS page cache are distinct cache layers playing different roles in the data read/write path. The DBMS uses its own cache to manage pages with transaction and storage semantics; the OS can cache file data at the filesystem layer depending on the I/O mechanism. Hit ratio is only one signal and should be combined with logical reads, physical I/O, working set, dirty pages, memory pressure, and execution plans. Performance optimization requires identifying the exact layer causing slowness, reducing data access work when needed, allocating RAM with headroom, and verifying with a repeatable workload.
