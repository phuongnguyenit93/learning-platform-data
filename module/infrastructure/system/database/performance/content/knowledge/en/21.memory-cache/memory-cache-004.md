# System-wide memory budget under concurrent queries

The memory of a database management system is shared across many purposes: caching data and index pages, metadata, connections, query workspaces, sort and hash operations, background processes, replication, and other internal components. When only one query runs, a large memory region can help it finish quickly. However, when many queries run concurrently, per-query memory demand adds up; the system may have to spill temporary data to disk, shrink the cache, wait for memory allocations, or even have processes terminated by the OS.

In the **DATABASE_PERFORMANCE** module, performance optimization must be grounded in workload measurement, execution plans, statistics, and data access mechanisms. The **Memory and Caching** chapter helps learners build a system-wide memory budget when multiple queries run concurrently. This lesson explains how to distinguish shared memory from per-query memory, how concurrency multiplies workspace demand, how to read memory grants and spill indicators, and how to set connection limits, control concurrency, and allocate resources for mixed workloads.

After this lesson, you will be able to:

- Classify memory groups across the DBMS, query processes, operating system, and caches.
- Estimate total memory demand instead of sizing for a single query in isolation.
- Explain why work_mem, sort/hash workspaces, or memory grants can be allocated multiple times within a single query.
- Calculate the impact of concurrent queries and workload classes on the RAM budget.
- Recognize memory pressure, cache eviction, spills, paging, and OOM risks.
- Read memory metrics on PostgreSQL, SQL Server, MySQL InnoDB, and Oracle.
- Design admission control, concurrency caps, and connection pools within the budget.
- Verify configurations using mixed-load benchmarks, p95/p99, temp I/O, and stability.

## 1. Why build a system-wide memory budget?

### 1.1. Memory is a shared resource

A database server does not dedicate RAM solely to cached data. RAM is also consumed by:

- Data and index page caches.
- Metadata, catalogs, lock tables, and transaction management structures.
- Workspaces for sorts, hash joins, hash aggregates, and other operators.
- Per-connection or per-session memory.
- Background processes such as checkpoints, vacuum, purge, replication, and backups.
- Libraries, runtime, thread stacks, and internal engine memory regions.
- The operating system, filesystem cache, monitoring agents, and auxiliary services.

If you simply take total RAM and configure the cache to consume nearly all of it, queries can starve for workspace. Conversely, if you reserve too much RAM per query, concurrent queries can exhaust memory and destabilize the system.

The goal of a memory budget is to maintain enough space for useful cache, running queries, background processes, and the OS, even under load spikes.

### 1.2. A single query does not represent concurrent load

Suppose a reporting query needs about 1.5 GB of workspace for a hash join and sort. When run alone, the server can grant enough memory and the query finishes fast.

If 12 similar queries run concurrently, workspace demand can reach roughly 18 GB, excluding cache, sessions, and background processes. If available RAM is insufficient, the engine may shrink memory grants, allow spills to disk, queue requests, or reject allocations depending on the DBMS.

Therefore, the operational question is not only "how much RAM does one query need?" but also:

- How many queries of that class run at the same time?
- Which operators require workspace in each query?
- Are workspaces allocated simultaneously or in phases?
- How many queries can run concurrently during peak hours?
- How much memory do other workloads still need?
- When exceeding the budget, will the system wait, spill, shrink grants, or hit OOM?

### 1.3. More RAM does not automatically solve every problem

Adding RAM can enlarge cache and reduce spills, yet it does not resolve every bottleneck:

- A query plan may process too many rows due to inaccurate cardinality estimates.
- A hash join may build an oversized hash table due to join fanout.
- A sort may order an unnecessarily large dataset.
- A connection pool may allow too many heavy queries to run concurrently.
- A query may be bounded by CPU, I/O, or locks rather than memory.
- A larger cache may not help if the workload accesses data randomly and the working set is huge.

Before adding memory, determine which memory region is constrained, which queries consume the most, whether spills occur, and whether concurrency exceeds server capacity.

## 2. Classifying memory groups

### 2.1. DBMS shared memory

Shared memory serves many sessions or queries. Depending on the engine, this group may include:

- Buffer pool or shared buffers holding data and index pages.
- Shared metadata and catalog cache.
- Shared plan cache or procedure cache.
- Lock manager, transaction tables, and synchronization structures.
- Shared memory for communication between workers or processes.
- Structures supporting replication and logging.

Shared memory lets multiple queries reuse the same copy of data or metadata. However, it also competes with private query workspaces.

### 2.2. Per-query or per-session memory

A query may require private workspace for:

- Sorts and ORDER BY.
- Hash joins.
- Hash aggregates or GROUP BY.
- DISTINCT and set operations.
- Window functions.
- Materialization or spools.
- Temporary tables and intermediate results.
- Batch data processing operations.

A session can also hold memory for cursors, prepared statements, session variables, temporary objects, and transaction state. This cost depends on the DBMS, driver, and application.

Not every memory region is allocated when a connection opens. Many engines allocate on demand when statements execute. Therefore, connection count does not equal active workspace count, yet a high connection count still adds overhead and can allow too many concurrent queries.

### 2.3. Operating system memory

A DBMS runs inside an operating system environment, so RAM must be left for:

- Kernel and system structures.
- Filesystem cache or page cache if the engine relies on it.
- Monitoring agents, backup agents, antivirus, or auxiliary services.
- Runtimes, libraries, and administrative processes.
- Container runtime and co-located services if present.

If the DBMS runs in a container, you must account for cgroup/container memory limits instead of looking only at host physical RAM. A process can be terminated by the OOM killer when exceeding container limits even if the host still has free RAM.

### 2.4. Data cache and workspace have different goals

Cache keeps previously read pages to reduce I/O on repeat access. Workspace serves temporary computation inside a query. The two groups have different usage patterns and lifecycles.

Examples:

- Buffer pool holds table and index pages.
- Sort workspace holds runs or data regions to be sorted.
- Hash workspace holds hash tables for joins or aggregations.
- Temp memory may store intermediate results.
- OS page cache may hold data files or temp files depending on the I/O mechanism.

If workspace usage spikes, it can reduce RAM left for cache. If cache shrinks, other queries must re-read data from storage, increasing I/O and latency.

### 2.5. Do not double-count memory metrics

When reading metrics, understand the scope of each number:

- Some metrics reflect committed or reserved memory.
- Some reflect actual resident memory in RAM.
- Some reflect requested or granted memory grants.
- Some reflect cache capacity rather than pages currently used.
- Some counters sum child processes or workers.
- Some shared memory regions can appear across multiple views.

Do not blindly sum RSS across every process along with shared memory if the OS already includes mapped shared regions in RSS. Likewise, do not sum memory grants, buffer pools, and caches in a way that double-counts one region. Verify units, scope, and semantics before building a budget.

## 3. RAM budget model

### 3.1. Dividing the budget by group

A generalized model:

\[
RAM_{total} =
RAM_{OS} +
RAM_{engine} +
RAM_{workspace} +
RAM_{reserve}
\]

Where:

- \(RAM_{OS}\): operating system and auxiliary services.
- \(RAM_{engine}\): shared memory and baseline DBMS overhead.
- \(RAM_{workspace}\): working memory arising from concurrent queries.
- \(RAM_{reserve}\): headroom for load fluctuations, backups, checkpoints, maintenance, and anomalies.

This is a planning breakdown, not a direct configuration formula for every engine. Some engines manage workspaces inside an overall memory pool; some shared regions or caches can expand and contract under load.

### 3.2. Calculating by concurrency

For different query classes, you can estimate:

\[
RAM_{workspace} \approx
\sum_{i=1}^{n}
Concurrency_i \times PeakWorkspace_i
\]

Where:

- \(Concurrency_i\): number of class i queries that can run concurrently.
- \(PeakWorkspace_i\): observed peak workspace of one query in class i.

This calculation is conservative if peaks do not coincide or workspaces are allocated in phases. Still, it is useful for spotting risk when allowing many heavy queries to run simultaneously.

Do not take an average value and ignore peaks. Some reports can require far more memory than typical OLTP queries.

### 3.3. Budgeting example for a 64 GB server

Suppose a server has 64 GB of RAM. The operations team drafts an initial budget:

| Group | Assumed budget |
|---|---:|
| OS and agents | 8 GB |
| Shared memory and DBMS overhead | 36 GB |
| Reserve for fluctuations and background jobs | 4 GB |
| Remaining query workspace | 16 GB |
| **Total** | **64 GB** |

The 16 GB workspace is split across workloads:

| Query class | Max concurrency | Peak workspace per query | Estimated demand |
|---|---:|---:|---:|
| Light OLTP | 20 | 128 MB | 2.5 GB |
| Medium reporting | 4 | 1 GB | 4 GB |
| Heavy analytics | 2 | 3 GB | 6 GB |
| **Total** | **26** |  | **12.5 GB** |

In this example, about 3.5 GB of workspace remains unused within the 16 GB budget. The remainder acts as a safety margin for estimation error and variance within classes.

If 2 additional heavy analytical queries are allowed, demand can grow by 6 GB and exceed the budget. The system may spill, shrink caches, or experience RAM pressure. At that point, limit concurrency, queue heavy queries, or tune queries before raising allocation limits.

These numbers only illustrate the calculation. In production, use measured per-workload peaks rather than treating example figures as fixed recommendations.

### 3.4. Headroom is not wasted memory

Do not budget so that expected total usage always equals 100% of RAM. The system needs room to absorb:

- Sudden spikes in query count.
- Hashes or sorts larger than estimated.
- Backups, restores, checkpoints, or vacuum.
- Increases in parallel worker counts.
- Background load and OS processes.
- Cache warm-up after restarts.
- Administrative or deployment tasks.

Headroom should be based on measured variance and acceptable risk. There is no single reserve percentage that fits every system.

### 3.5. Peaks, percentiles, and headroom

For budgeting, record multiple levels:

- Average during normal hours.
- p95 and p99 memory per query or workload.
- Peaks during busy hours.
- Peaks during reporting, backups, or maintenance.
- Peaks when concurrency increases.
- Usage when cache is cold or after a restart.

A rare query can have a large peak without needing continuous reservation if admission control ensures only one or two run at a time. Conversely, many small queries at high concurrency can create large total demand.

## 4. How does concurrency multiply memory demand?

### 4.1. Multiple operators in one query

A single query can contain several workspace-consuming operators:

- A hash join on one branch.
- A sort before a window function.
- A hash aggregate higher up.
- Materialization or spooling.
- A final sort for ORDER BY.

Not all operators necessarily hold peak memory at the same instant. Some run in pipelines, while others must retain data until a parent node finishes consuming it. Therefore, do not blindly multiply node count by a parameter and treat it as exact RAM usage.

Use actual memory grants, operator memory, peak memory, or DBMS runtime metrics when available. If you only have limit settings like work_mem, treat concurrently active nodes times concurrent queries as an upper bound for risk control.

### 4.2. One query can create multiple workspaces

Example query:

~~~sql
SELECT
    customer_id,
    product_category,
    SUM(amount) AS revenue
FROM sales
WHERE sale_date >= :start_date
  AND sale_date < :end_date
GROUP BY customer_id, product_category
ORDER BY revenue DESC
LIMIT 100;
~~~

The plan may need:

1. Scan data within the date range.
2. Hash aggregate by customer_id and product_category.
3. Sort or top-N by revenue.

If input data is large, the hash table can grow significantly. If the aggregated result is still large, the sort step also needs workspace. A per-operator configuration is not always a total cap for the whole query.

### 4.3. Parallel queries multiply workers and memory regions

A parallel query can use multiple workers. Each worker may have its own workspace or count toward a shared memory grant depending on engine rules. Thus, increasing the degree of parallelism can raise total memory consumption and CPU usage.

Check:

- Actual number of workers launched.
- Memory grant or workspace per worker.
- Whether data is evenly distributed.
- Whether any worker suffers skew and holds more data.
- How many parallel queries run simultaneously.
- Impact on other OLTP queries.

Parallelism reduces elapsed time for some queries, but it can raise total resource usage and lower how many queries can run concurrently.

### 4.4. Connection count differs from active workspace-consuming queries

An idle connection typically consumes less than a query running a hash join, yet it still incurs overhead for the session, process/thread, stack, transaction state, and private caches. Many connections can increase:

- Fixed per-session memory.
- Thread or process counts.
- Locks and transaction metadata.
- The likelihood of many queries hitting the DBMS at once.
- Context switching and contention.

A connection pool should cap active connections and separate queued requests from queries actually executing. An oversized pool can push concurrency beyond the budget.

### 4.5. Little's Law and queuing

A simple view of load:

\[
ActiveConcurrency \approx Throughput \times AverageLatency
\]

If a system processes 200 queries/sec with an average latency of 0.1 seconds, average concurrency is roughly 20 active queries. When latency climbs to 0.5 seconds while throughput demand stays at 200/sec, concurrent queries can rise to around 100 without admission control.

This is a steady-state average relationship, not an exact predictor for peaks or p99. It shows that when queries slow down, in-flight query count can rise, driving up per-session memory and workspace usage.

## 5. Memory grants and query workspace

### 5.1. Why does a DBMS allocate workspace?

Sorts, hash joins, and hash aggregates typically need memory to hold intermediate data. The DBMS estimates row counts, row width, and operator structure to determine how much workspace is needed.

If too little is allocated:

- Sorts may write multiple runs and merge from disk.
- Hash joins may split into multiple batches.
- Hash aggregates may spill partitions to temp storage.
- Query latency and temp I/O rise.

If too much is allocated:

- Fewer queries can receive grants concurrently.
- Memory pressure increases.
- Cache may shrink.
- Other queries must wait for memory grants.
- A misestimated query can hold a large amount of memory for a long time.

Proper allocation balances avoiding spills against allowing many queries to run concurrently.

### 5.2. Memory grant differs from actually used memory

Some DBMSs request or allocate a memory grant before executing a query. The grant may be larger than the memory the query actually uses. Therefore, distinguish:

- Requested memory: asked for by the query.
- Granted memory: allocated by the engine.
- Used/peak memory: actually consumed by the query.
- Memory wait: time spent waiting to obtain a grant.
- Spill: data written to temporary storage because workspace was insufficient.

A query with a large grant but low actual usage can reduce concurrency if the grant is held throughout execution. Track the gap between granted and used memory, along with grant wait time.

### 5.3. Misestimates produce wrong grants

If the optimizer underestimates row counts, it may issue an undersized grant and cause spills. If it overestimates, it may issue an oversized grant and restrict concurrency.

Possible causes include:

- Stale statistics.
- Skewed distributions.
- Multi-column correlations.
- Parameter sniffing or parameter sensitivity.
- Complex predicates.
- Join fanout.
- Actual row width larger than estimated.

When you see spills or abnormal grants, compare estimated rows against actual rows before simply raising memory limits.

### 5.4. Spilling is a safety valve with a cost

Spilling allows a query to continue when workspace is insufficient by writing intermediate data to disk or temp storage. This is not necessarily an error, though it can raise latency sharply.

Common signs:

- Sort spills or external merges.
- Multi-batch hash joins.
- Temporary blocks read/written.
- Increased tempdb or temporary tablespace I/O.
- Query latency spiking under high concurrency.
- Increased disk latency on the volume storing temporary data.

A minor spill in a low-priority query may be acceptable. Frequent spills on critical queries or concurrent spills across many queries can become a bottleneck.

## 6. PostgreSQL: shared_buffers, work_mem, and concurrency

### 6.1. Shared buffers

PostgreSQL uses shared_buffers as its shared data-page cache. This is a large share of instance memory, though the operating system can also cache data files. Thus, total effective caching is not just shared_buffers.

When increasing shared_buffers:

- The number of pages held directly by the DBMS can increase.
- Some storage reads may decrease.
- PostgreSQL's resident RAM footprint can grow.
- RAM left for workspaces and the OS page cache can shrink if the overall budget is fixed.

Do not set shared_buffers to a fixed percentage while ignoring RAM for connections, work_mem, parallel workers, and the OS.

### 6.2. work_mem is not a server-wide budget

In PostgreSQL, work_mem is the base maximum memory for a single sort or hash operation before falling back to temporary files, per node semantics. It is not a single pool divided evenly across the whole server.

One query can have multiple sort/hash nodes; many sessions can run simultaneously; parallel workers can also allocate their own workspaces. For hash operations, hash_mem_multiplier can scale the limit relative to work_mem depending on version.

Therefore, setting work_mem too high can push total memory past RAM when many complex queries run concurrently.

### 6.3. Example of work_mem risk

Suppose:

- work_mem = 64 MB.
- 30 queries run concurrently.
- Each query has 3 sort/hash operations that may need workspace.
- Several operations are active concurrently.

A simple upper bound can reach:

\[
30 \times 3 \times 64\ MB = 5,760\ MB
\]

That is roughly 5.6 GiB, before counting hash_mem_multiplier, parallel workers, shared buffers, and other regions. This is not an exact forecast since every node may not hit its limit simultaneously, yet it shows why work_mem should not be multiplied by a naive session count while ignoring operator counts.

### 6.4. Tuning by query role

You can keep the default work_mem relatively conservative and adjust it specifically for a reporting transaction or session once demand is measured:

~~~sql
BEGIN;
SET LOCAL work_mem = '128MB';

SELECT
    customer_id,
    SUM(amount)
FROM sales
GROUP BY customer_id
ORDER BY SUM(amount) DESC;

COMMIT;
~~~

SET LOCAL applies only to the current transaction. Cap concurrent reports and evaluate total workspace if multiple sessions use a high setting.

Do not raise work_mem globally just to fix a single query. First inspect plans, cardinality, indexes, sort/hash spills, and ways to reduce input data.

### 6.5. Monitoring spills and temporary I/O

PostgreSQL can display sort method, memory, or disk details in EXPLAIN ANALYZE. BUFFERS can reveal temporary blocks read/written. Statistics on temp files and temp_bytes help identify workloads generating heavy temp data.

Inspect by query and measurement window. Instance-level total temp_bytes shows trends, but does not by itself pinpoint which query caused them.

## 7. SQL Server: memory grants and Resource Semaphore

### 7.1. Query memory grants

SQL Server issues memory grants to queries needing workspace such as sorts and hashes. The grant is estimated from the execution plan, cardinality, row width, operators, and degree of parallelism.

If memory for query grants is exhausted, queries can wait on resource semaphore. A query can have high latency even when CPU is not saturated because it is waiting for a grant.

### 7.2. Requested, granted, and used memory

Actual execution plans and DMVs provide memory grant information. Compare requested, granted, ideal, and used memory where supported by the version.

An oversized grant can prevent other queries from running concurrently. An undersized grant can cause spills to tempdb.

### 7.3. Memory grant feedback

Some SQL Server versions support memory grant feedback to adjust grants based on prior execution behavior. This can reduce over-granting or under-granting in certain workloads.

However, feedback does not replace fixing statistics, cardinality estimates, and query shape. With parameter-sensitive workloads or shifting distributions, grants may still remain unstable. Observe across multiple executions on your running version.

### 7.4. Monitoring query memory

You can inspect queries waiting for memory grants and related memory figures via DMVs such as:

~~~sql
SELECT
    session_id,
    request_id,
    requested_memory_kb,
    granted_memory_kb,
    required_memory_kb,
    used_memory_kb,
    max_used_memory_kb,
    wait_time_ms,
    queue_id,
    wait_order
FROM sys.dm_exec_query_memory_grants;
~~~

Column names and permissions depend on SQL Server version. Filter by relevant session/query and capture snapshots during peak hours.

Also monitor:

- RESOURCE_SEMAPHORE waits.
- Sort/hash spill warnings in actual plans.
- Tempdb I/O and space usage.
- Memory clerks and buffer pool.
- Target/Total Server Memory.
- Query Store to locate queries with unusual grants and latency.

### 7.5. max server memory does not cap every byte of SQL Server

max server memory governs the memory SQL Server is allowed to manage within its defined scope, but that does not mean everything outside that scope uses zero bytes. The OS, drivers, thread stacks, backups, and certain other allocations still require RAM.

When setting max server memory, leave headroom for the OS and auxiliary services. If SQL Server shares a host with other applications, the budget must account for them as well.

## 8. MySQL InnoDB: buffer pool and per-connection memory

### 8.1. InnoDB buffer pool

The InnoDB buffer pool holds data and index pages. It is typically the largest memory area of a dedicated MySQL instance.

Increasing the buffer pool can improve cache hits if the working set is frequently accessed. Still, RAM must remain for:

- Connections and threads.
- Sort/join/read buffers.
- Temporary tables.
- Table metadata and dictionary.
- Performance Schema.
- Redo log buffer and internal structures.
- The OS and other processes.

### 8.2. Per-session and per-operation memory

Several MySQL buffers are allocated on demand per connection or operation. For example, sort buffers, join buffers, read buffers, and read-rnd buffers can arise depending on query type. Some configuration variables may be allocated per thread or per operation depending on mechanism and version.

If these buffers are raised high while hundreds of connections stay active, total memory can grow rapidly. You should not multiply every config variable by max_connections as an exact figure, though it is a useful upper-bound check to catch risky settings.

### 8.3. max_connections and connection pools

max_connections sets a connection cap, but does not ensure every connection uses the same amount of memory. An idle connection still has overhead; a connection running sorts or temporary tables can use much more.

Size the pool at the application layer to avoid opening too many sessions, while monitoring active threads and truly executing queries. Raising max_connections to absorb queuing can worsen memory pressure and context switching.

### 8.4. Temporary tables and spills

MySQL may use internal temporary tables for certain GROUP BY, DISTINCT, UNION, window function, or sort queries. When data exceeds thresholds or does not fit the in-memory engine, temporary data can move to on-disk temp storage depending on version and configuration.

Monitor temporary tables, temporary tables on disk, sort merge passes, Created_tmp_disk_tables, and temp directory I/O. Check exact names and counting behavior of status variables for your MySQL version.

### 8.5. Monitoring the buffer pool

Metrics to observe include:

- Buffer pool size and free pages.
- Database pages and dirty pages.
- Buffer pool reads and read requests.
- Page flushing and checkpoint pressure.
- Active connections and running threads.
- Temporary tables on disk.
- Sort merge passes.
- Process RSS and container memory limits.

A high buffer pool hit ratio does not mean the system is free of RAM shortage. Inspect query workspaces, temporary I/O, OS pressure, and latency as well.

## 9. Oracle: SGA, PGA, and session memory

### 9.1. Shared SGA

The System Global Area (SGA) is the shared memory area of an Oracle instance, containing components such as the database buffer cache, shared pool, redo log buffer, and others depending on configuration.

The SGA supports caching data, SQL/PLSQL, and metadata. Increasing the SGA can help some workloads, but reduces RAM available for PGA, processes, and the OS when total RAM is fixed.

### 9.2. Per-process PGA and work areas

The Program Global Area (PGA) is private memory for a server process or background process. Work areas for sorts, hash joins, bitmap operations, and other tasks typically reside in the PGA.

When work areas are insufficient, Oracle can use the temporary tablespace. A parallel query can involve multiple processes and associated memory regions. Thus, aggregate PGA can grow with concurrent queries and workers.

### 9.3. PGA_AGGREGATE_TARGET and limits

PGA_AGGREGATE_TARGET is a target for managing total instance PGA, not always an absolute hard cap. Hard-limit settings and behavior depend on version, parameters, and memory management mode.

Monitor total PGA allocated, PGA in use, optimal/one-pass/multipass work area executions, and temporary I/O. A high ratio of one-pass or multipass executions can indicate work areas are undersized relative to demand.

### 9.4. Monitoring work areas

Dynamic performance views such as V$PGASTAT, V$SQL_WORKAREA, and V$SQL_WORKAREA_ACTIVE help observe PGA and work areas. AWR/ASH can provide historical visibility if the environment has appropriate privileges and licensing.

Verify licensing and organizational policies when using licensed diagnostic features. Do not assume every Oracle environment is permitted to run every report.

## 10. Memory pressure, cache eviction, and OOM

### 10.1. Memory pressure

Memory pressure occurs when total RAM demand approaches or exceeds available capacity. The system may react by:

- Shrinking caches or evicting less-used pages.
- Spilling workspaces to disk.
- Waiting on memory grants.
- Increasing page faults or paging.
- Rejecting allocations.
- Triggering the OOM killer or terminating processes.

Each DBMS and OS has its own mechanisms. Inspect both engine metrics and OS metrics.

### 10.2. Cache eviction is not the same as OOM

Cache eviction is replacing a cached page to make room for another page. This is normal cache behavior. It becomes a problem when the hot working set is evicted continuously, causing repeated storage reads and higher latency.

OOM occurs when the OS or container can no longer satisfy memory requests and must terminate a process or container. OOM is a far more severe incident than routine cache misses.

### 10.3. Paging and swap

Swap can help the OS stay alive when RAM is tight, yet database workloads are latency-sensitive. If active DBMS memory pages are swapped out and back in, access times can spike sharply.

Do not treat swap as a performance-equivalent RAM extension. Monitor swap-in/swap-out, major page faults, memory pressure, and OOM events. Appropriate swap configuration depends on OS and operational policy.

### 10.4. Container memory limits

In container environments, the DBMS may see host RAM while being constrained by cgroup memory.max or an equivalent limit. A cache sized off host RAM can exceed the container limit.

Check:

- Container memory limit and current usage.
- DBMS process memory usage.
- Cgroup OOM events.
- Shared memory mounts and IPC limits if applicable.
- Memory requests/limits in container orchestration.
- Headroom for sidecars, agents, and co-located processes in the container/pod.

If a container is OOM-killed, adding host RAM without raising the limit may not fix the issue.

### 10.5. NUMA and memory placement

On multi-socket servers, NUMA can cause memory access latency to vary by node. A process or worker may access RAM on a remote node, incurring extra cost.

Inspect NUMA topology, CPU affinity, and memory policies when there is evidence of memory latency or imbalanced allocation. Do not change bindings or interleaving purely on guesswork; benchmark on real hardware.

## 11. Admission control and concurrency limits

### 11.1. Why is admission control needed?

If every request runs immediately upon arrival, a traffic surge can let too many heavy queries claim workspaces simultaneously. Admission control decides which queries may start, which must wait, be throttled, or route to a different queue.

The goal is to keep total resource demand within budget, protect latency for critical workloads, and prevent prolonged overload.

### 11.2. Workload classification

Workloads can be grouped into:

| Class | Examples | Resource profile |
|---|---|---|
| Light OLTP | Key lookups, single-row updates | Small workspace, latency-sensitive |
| Complex OLTP | Multi-joins, small aggregates | Moderate workspace, needs p95 control |
| Reporting | GROUP BY, ORDER BY, large joins | May need large memory grants |
| Heavy analytics | Large scans, hash joins, windows | High CPU, RAM, and I/O |
| Maintenance | Backups, vacuum, index rebuilds | Can create heavy background load and I/O |

Each class can have distinct concurrency caps, timeouts, queues, or priorities.

### 11.3. Connection pools are not complete admission control

A connection pool caps connections, yet one connection can run a huge query and many connections can run diverse queries. Combine:

- Connection limits.
- Active query limits per workload.
- Queues at the application or proxy layer.
- Timeouts and cancellation.
- DBMS resource groups or workload management if available.
- Parallelism limits for heavy queries.
- Scheduling for reports and maintenance.

A 100-connection pool does not mean the system should let 100 large hash joins run concurrently.

### 11.4. Budget-based quotas

A simple admission model:

~~~text
When request arrives:
  Identify workload class
  Estimate resource level or use class quota
  If budget and concurrency allow:
      Allow query to start
  If limits exceeded:
      Queue, downgrade concurrency/parallelism, or reject cleanly
  When query finishes:
      Reclaim quota and wake waiting request
~~~

In real systems, handle queue timeouts, client cancellations, tenant fairness, retry storms, and long-running requests. Never hold a slot indefinitely for a request the client has abandoned.

### 11.5. Prioritizing critical workloads

OLTP typically needs low, predictable latency, whereas reporting can tolerate queuing. When both groups share resources, define appropriate SLOs and quotas.

Examples:

- Reserve a share of concurrency for OLTP.
- Cap heavy concurrent reports.
- Run batches during off-peak hours.
- Limit parallel workers for analytical workloads.
- Set distinct timeouts per class.
- Prevent one tenant from monopolizing all query slots.

Concrete thresholds must be based on load measurements, not copied verbatim across environments.

## 12. Optimize queries before raising the budget

### 12.1. Reduce cardinality and row width

A hash join or sort over millions of rows can consume lots of memory. Before raising memory grants, check whether you can:

- Filter data early with valid predicates.
- Select only needed columns.
- Avoid SELECT *.
- Pre-aggregate before joining if semantics remain intact.
- Use EXISTS when only checking existence.
- Remove unnecessary JOINs.
- Use indexes to reduce input rows.
- Avoid unnecessary sorts or DISTINCTs.

Reducing row count and row width can shrink workspace needs dramatically.

### 12.2. Fix cardinality estimates

If estimates are several times lower than actual rows, memory grants may be insufficient. If estimates are far too high, grants may waste capacity. Check:

- Are statistics fresh?
- Is there data skew or cross-column correlation?
- Do parameter values have varying distributions?
- Are join conditions missing columns?
- Do implicit casts or expressions hinder optimizer estimation?
- Can extended statistics, histograms, or equivalent features be used?

Fixing estimates often improves both join algorithm selection and memory grants.

### 12.3. Reduce parallelism when workspaces multiply

If a parallel query spawns many workers and each worker uses its own workspace, total RAM can surge. Lowering degree of parallelism can cut peak memory at the expense of longer single-query elapsed time.

Measure system-wide throughput. Making one standalone query faster while reducing how many OLTP queries can be served may be a poor trade-off.

### 12.4. Limit intermediate data

A query may materialize a large dataset when the application only needs a slice. Check whether keyset pagination, top-N, early filtering, or batch processing can be applied.

However, adding LIMIT to an aggregate query can change business results. Every rewrite must preserve exact semantics and be verified.

## 13. Measuring per-query and system-wide memory

### 13.1. System-wide metric set

Record periodically and during peak hours:

- Total, available, and committed RAM.
- DBMS process RSS/working set.
- Shared memory and cache regions.
- Buffer pool/shared buffer hits and reads.
- Workspace or memory grants in use.
- Memory grant waits and queues.
- Temp file/tempdb/temp tablespace I/O.
- Swap-in/swap-out and major page faults.
- OOM events and container memory pressure.
- Connection counts, active sessions, and running queries.
- Parallel worker counts.
- CPU utilization and storage latency.

Record with aligned timestamps to correlate memory pressure with query latency, spills, and I/O.

### 13.2. Per-query metric set

Where supported by the DBMS, collect:

- Query fingerprint or plan identifier.
- Estimated rows and actual rows.
- Requested/granted/used/peak memory.
- Count of sort/hash operators.
- Spill counts, spill bytes, or temp blocks.
- Logical reads and physical reads.
- CPU time and elapsed time.
- Parallel worker count.
- Wait time and memory grant waits.
- Execution count and concurrency level.

Not every engine exposes all metrics. Use the right tools and document data limitations.

### 13.3. PostgreSQL

Useful sources include:

- pg_stat_activity to inspect sessions and running queries.
- pg_stat_database to track temp_files and temp_bytes.
- EXPLAIN (ANALYZE, BUFFERS) to view sort methods, memory/disk usage, hash batches, and temporary blocks.
- pg_stat_statements to aggregate runtime, calls, and block I/O.
- pg_buffercache if installed and permitted to inspect buffer state.
- OS metrics to observe RSS, swap, and cgroup memory.

Some workspace details appear only in EXPLAIN of a test run. Database-wide cumulative temp_bytes does not identify which query caused it; correlate with query fingerprints or appropriate logging.

### 13.4. SQL Server

Useful sources include:

- sys.dm_exec_query_memory_grants.
- sys.dm_os_memory_clerks.
- sys.dm_os_process_memory.
- sys.dm_exec_requests and wait statistics.
- Actual execution plans with spill warnings.
- Query Store and Extended Events for workload history.
- Tempdb file I/O and allocation metrics.

DMV visibility and semantics depend on version. Capture point-in-time snapshots and distinguish committed, target, granted, and used memory.

### 13.5. MySQL

Useful sources include:

- Performance Schema memory summary.
- Global status variables for connections, temporary tables, and sorts.
- InnoDB buffer pool status.
- SHOW ENGINE INNODB STATUS.
- sys schema and statement digests.
- OS process memory, cgroup, and swap metrics.

Performance Schema instrumentation may not be enabled for every allocation. Some metrics do not cover all process memory. Consult documentation for your exact version and combine with OS metrics.

### 13.6. Oracle

Useful sources include:

- V$SGAINFO and V$SGASTAT for SGA.
- V$PGASTAT for PGA.
- V$SQL_WORKAREA and V$SQL_WORKAREA_ACTIVE for work areas.
- V$PROCESS_MEMORY for certain process memory areas.
- V$SESSION and V$SQL to correlate sessions with SQL.
- AWR/ASH if the environment has appropriate privileges and licensing.
- OS metrics for process memory, swap, and paging.

Views have their own scopes and privileges. Do not derive SQL PGA usage by summing session figures without checking definitions.

## 14. Real-world scenario: spills and latency spikes at peak hours

### 14.1. Symptom

A commercial system has 64 GB RAM. During the day, OLTP is generally stable. When end-of-day reporting runs, multiple GROUP BY and hash join queries start together. Afterward:

- API p95 jumps from 80 ms to 450 ms.
- Temp I/O surges.
- Buffer cache hits drop.
- Several reporting queries experience hash spills.
- Some queries wait on memory grants or time out.
- Available RAM drops low.

### 14.2. Initial hypotheses

Multiple causes may coexist:

1. Concurrent reporting queries exceed the workspace budget.
2. Query plans underestimate row counts, issuing grants that are too small.
3. Reports read too many columns and build wide intermediate results.
4. Parallel workers multiply total memory.
5. Workspaces crowd out cache, forcing OLTP to read from storage.
6. Concurrent backups or maintenance add extra pressure.
7. The connection pool does not restrict heavy queries.

Do not jump straight to concluding the machine lacks RAM. Identify which memory portion grew and which queries created pressure.

### 14.3. Investigation approach

- Take snapshots of RAM, process memory, cache, and workspaces during peak hours.
- Identify queries with large grants, spills, or high temp I/O.
- Compare estimated rows against actual rows.
- Check concurrent reporting query counts and parallel workers.
- Inspect buffer cache reads for the OLTP workload.
- Check wait events and the memory grant queue.
- Correlate timestamps with backups, checkpoints, and batch jobs.

### 14.4. Testing changes

A test plan could include:

1. Cap heavy reports at a maximum of two concurrent queries.
2. Route reports into a dedicated queue.
3. Tune queries to reduce row width and intermediate cardinality.
4. Fix statistics or query plans causing wrong grants.
5. Lower report parallelism if total workspace exceeds budget.
6. Tune dedicated memory workspace for specific queries after measurement.
7. Re-run the mixed workload alongside OLTP to evaluate impact.

### 14.5. Illustrative results

| Metric | Before | After test |
|---|---:|---:|
| Concurrent heavy reports | 8 | 2 |
| Temp I/O per minute | 14 GB | 4 GB |
| OLTP p95 | 450 ms | 105 ms |
| Reporting query p95 | 38 s | 44 s |
| Minimum available RAM | 0.8 GB | 5.5 GB |
| Query timeouts per hour | 12 | 1 |

Figures are illustrative only. In the example, reports run slightly slower due to queuing and lower concurrency, while OLTP stabilizes and timeouts drop. That can be the right trade-off if OLTP SLOs matter more than running all reports simultaneously.

Do not judge success solely by reporting query speed or solely by available RAM. Check throughput, p95/p99, completed jobs, queue time, and service quality together.

## 15. Common mistakes

**Sizing cache close to total RAM.**  
Queries and the OS still need workspace and headroom. Budget for every group.

**Treating work_mem as a per-query or server-wide cap.**  
In PostgreSQL, multiple operators and sessions can use work_mem; concurrency raises total demand.

**Multiplying max_connections by one number and calling it exact RAM.**  
Not every connection uses the same memory; yet high session counts create overhead and allow higher active concurrency.

**Raising memory grants or buffers high to cure spills.**  
Large grants can reduce how many queries run concurrently. Check estimates, row width, and row counts first.

**Looking only at available RAM.**  
Correlate memory pressure with spills, cache hits, temp I/O, swap, waits, and latency.

**Assuming high cache hits mean no memory shortage.**  
Specific workloads can still spill or wait on grants; aggregate hit ratios hide per-query issues.

**Increasing parallelism without counting per-worker workspace.**  
Parallel queries can raise total memory and reduce concurrency for other workloads.

**Expanding the connection pool when requests slow down.**  
More connections can spawn more concurrent queries and worsen overload.

**Adding RAM before shrinking intermediate data.**  
Poor query plans may keep consuming huge memory even after upgrades.

**Ignoring container limits.**  
A DBMS can be OOM-killed by cgroups even when the host has free RAM.

**Double-counting memory metrics.**  
Shared memory, RSS, and committed/granted memory can overlap in scope. Understand definitions before summing.

**Benchmarking a single standalone query.**  
Settings that look great for one isolated query can fail when mixed workloads run concurrently.

## 16. Process for building and validating a memory budget

You can apply the following workflow:

1. **Identify physical limits:** host RAM, container limits, NUMA, OS, and co-located services.
2. **Classify memory:** shared cache, engine overhead, sessions, query workspace, temp, and OS.
3. **Classify workloads:** OLTP, reporting, analytics, batch, and maintenance.
4. **Measure per-query peaks:** memory grants, used/peak memory, spills, temp I/O, and parallel workers.
5. **Measure concurrency:** active queries per class at p95/p99 and peak hours.
6. **Build the budget:** compute demand by concurrency class and reserve headroom.
7. **Set quotas:** connection pools, active query caps, resource groups, or queues.
8. **Optimize queries:** reduce cardinality, row width, sorts/hashes, and fix estimates.
9. **Mixed benchmark:** run OLTP alongside reports, batches, and background tasks.
10. **Test failure modes:** step up load while watching spills, waits, swap, and OOM.
11. **Tune:** change one configuration group at a time and record metrics.
12. **Monitor continuously:** update the budget as data, query shapes, or concurrency evolve.

### 16.1. Sample budget table

| Component | Budget | How to verify |
|---|---:|---|
| OS and services | By measurement and operational needs | Available RAM, process memory, swap |
| DBMS shared cache | By working set | Buffer/cache metrics, hits/reads |
| Engine overhead | By process and configuration | RSS, memory clerks, SGA/metadata |
| Query workspace | By concurrency class | Grants, work areas, sorts/hashes, spills |
| Session/connection | By active and idle sessions | Connection count, per-process/thread memory |
| Background jobs | By schedule and peaks | Backups, vacuum, checkpoints, replication |
| Headroom | By variance and failure modes | Available RAM, cgroup limits, OOM history |

### 16.2. Acceptance criteria

A configuration is acceptable when:

- There are no OOMs or sustained paging under target load.
- Memory grant waits or workspace queues stay within SLOs.
- Spills do not spike abnormally on critical queries.
- Buffer cache does not suffer severe churn.
- OLTP p95/p99 meets targets while reports run.
- Overall throughput does not drop past thresholds.
- Queue times and timeouts remain within bounds.
- Backups, checkpoints, and maintenance retain enough resources.
- Headroom exists for peaks and operational tasks.

Zero spills across every query is not required. The goal is controlling spill cost and preserving system-wide SLOs.

## 17. Conclusion

A memory budget must be built for the entire system and concurrent workloads. RAM is shared across shared caches, engine overhead, sessions, sort/hash workspaces, background processes, and the OS. A single query may run fine, yet many heavy queries running together can push total workspace past budget, causing spills, memory grant waits, cache eviction, paging, or OOM.

An effective approach is measuring peak memory by query and concurrency class, understanding configuration semantics for your exact DBMS, and capping active queries and allocations appropriately. PostgreSQL work_mem, SQL Server memory grants, MySQL buffer pool and per-session buffers, and Oracle SGA/PGA each work differently; do not apply one universal sizing formula to all of them.

When tuning, reduce cardinality and row width first, fix statistics and execution plans, control parallelism and admission control, and only then tune caches or workspaces. Verify with mixed benchmarks containing OLTP, reporting, and background tasks; monitor latency, throughput, memory pressure, temp I/O, caches, and headroom.

A good memory configuration does not maximize RAM for a single query. It preserves performance and stability across the whole system when many queries and tasks operate together.

## Self-check questions

1. Why must a DBMS memory budget include per-query workspaces and the OS?
2. How do shared cache and query workspace differ in purpose and lifecycle?
3. Why is PostgreSQL's work_mem not a RAM cap for a single query or the entire server?
4. A query has three sort/hash operators and 20 sessions run concurrently. Why can you not just multiply work_mem by 20 and treat it as the exact peak?
5. How do requested memory, granted memory, and used memory differ?
6. In what way can underestimating cardinality lead to spills?
7. Why can increasing parallel workers reduce system-wide concurrency?
8. How does a memory grant wait in SQL Server differ from a spill?
9. Why can a large max_connections or connection pool increase memory pressure?
10. Which other memory groups must the InnoDB buffer pool share RAM with?
11. What different purposes do Oracle's SGA and PGA serve?
12. How do cache eviction, swap, and OOM differ?
13. When a DBMS runs in a container, how must memory limits be accounted for?
14. Build a budget for a 64 GB RAM server running OLTP, reporting, and heavy analytics, stating concurrency caps and headroom.
15. Design a mixed benchmark to verify that a memory configuration does not degrade OLTP when reports run concurrently.

When evaluating a memory configuration, ask: which group is using RAM, how much workspace can each query hold, how many queries run concurrently, and how much headroom remains at peak? Those questions protect the performance of the entire workload rather than tuning just one SQL statement.
