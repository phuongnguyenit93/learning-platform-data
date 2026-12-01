# Memory pressure, swapping, and out-of-memory risk

Memory is a foundational resource of a database management system. The database uses RAM to hold frequently accessed data pages, cache metadata and execution plans, and allocate workspaces for sorts, hash joins, aggregates, index builds, and maintenance operations. Each connection or process may also need private memory. When total demand exceeds the RAM budget, the OS must reclaim caches, move pages to swap, or refuse allocations. The consequences can include slow queries, rising I/O, timeouts, database process termination by the OS, or complete service unavailability.

**Memory pressure** arises when the working set and active allocations compete beyond the RAM capacity that can be used safely. **Swapping** is when the operating system moves less active memory pages to storage to free RAM. **Out of memory** (OOM) occurs when the OS or a process cannot satisfy an allocation request within active limits. These three states are related, not identical: a machine with non-zero swap usage is not necessarily thrashing, and a process can hit an allocation limit even while the server still has RAM elsewhere.

In the **DATABASE_PERFORMANCE** module, you must build a memory budget for both the database and the OS, understand the impact of concurrency and query work areas, recognize swap thrashing and OOM, and then tune caches, connections, queries, and container limits using metrics. The goal is maintaining a stable working set, avoiding allocations past limits, and keeping latency predictable under rising load.

## 1. Where is memory used?

You should not treat all host RAM as memory available to hand over to the buffer cache. On a database host, memory is typically split across multiple groups:

| Group | Examples | Role |
|---|---|---|
| Operating system | Kernel, background services, filesystem cache, monitoring and security agents | Scheduling processes, I/O, networking, and page management |
| Database shared memory | Buffer pool, shared buffers, SGA, plan cache | Holding data pages, metadata, shared structures, and plans |
| Session/process private memory | Stack, session state, cursors, private memory | State of a connection or worker process |
| Query work areas | Sort, hash join, hash aggregate, bitmap, or workfiles | Processing intermediate data during queries |
| Maintenance | Index build/rebuild, vacuum, purge, backup, statistics | Background and administrative tasks |
| Co-located applications | Connection poolers, proxies, sidecars, exporters, log agents | Components sharing RAM on the host or inside the container |

A configuration that accounts only for `buffer_pool_size` or `shared_buffers` while ignoring session memory and query work areas can exceed host limits when concurrency increases. Similarly, a database running in a container must be sized against the container memory limit, not total physical host RAM.

### Shared memory and private memory

Shared memory is typically allocated once or managed in a pool so multiple sessions benefit together. For instance, many queries reading the same page can share the page sitting in the buffer cache.

Private memory is allocated per session, worker, or operation. As connections and concurrent queries grow, this portion grows with them. A parameter that looks small per session can become a major consumer when multiplied by hundreds or thousands of connections.

### Query work areas can multiply within a single query

A complex query may contain multiple sort or hash operations. Each operation may need its own work area; some DBMSs also allow hashes to use a multiplier above the base limit. Therefore, you cannot take one per-query memory number and simply multiply by connection count while ignoring concurrent operators in the plan.

## 2. Working set, cache, and free memory

The **working set** is the set of pages and data that the active workload needs to access frequently over a time window. If the working set fits within usable RAM, the database generally serves many reads from cache. If the working set exceeds available capacity, pages are evicted and must be read back in, increasing I/O and latency.

### A larger cache is not always better

A large buffer cache can cut physical reads, yet giving too much RAM to cache shrinks memory left for query work areas, sessions, the OS, and other services. If the remainder falls short, the system may swap or OOM before the cache delivers commensurate value.

### Low free RAM is not automatically a bug

Operating systems typically use idle RAM for the filesystem cache. Thus, low "free memory" alone is not enough to conclude the machine is short on RAM. Check available memory, reclaim rate, swap-in/swap-out, major page faults, memory pressure, I/O latency, and database latency.

Conversely, a high cache hit ratio does not prove the system is free of memory pressure. A workload can have a good hit ratio while query memory grants wait a long time, processes hit cgroup caps, or the OOM killer terminates another process.

### Example of working set exceeding RAM

Suppose a database has 200 GB of hot data accessed in rotation, yet the buffer pool can only retain 40 GB after reserving RAM for queries and the OS. If the workload continually shifts across different data regions, pages are evicted and re-read. Increasing the buffer pool can help if spare RAM exists; if the host is already near its limit, increasing cache can increase query spills or force the OS to swap more heavily.

## 3. Database memory budget

Budget for peak load, not just idle average usage. A generalized model:

\[
M_{total} = M_{OS} + M_{shared} + M_{sessions} + M_{queries} + M_{maintenance} + M_{other}
\]

Where:

- `M_OS`: kernel, OS services, and operational reserve.
- `M_shared`: buffer cache, shared memory, SGA, or shared pools.
- `M_sessions`: private memory of connections, workers, and processes.
- `M_queries`: sorts, hashes, aggregates, and concurrent work areas.
- `M_maintenance`: index builds, vacuum, purges, backups, and background tasks.
- `M_other`: auxiliary apps, agents, proxies, and uncategorized usage.

The budget must fit real RAM limits and leave headroom for variance, spikes, failover events, and maintenance. Do not set the sum of configuration limits equal to 100% of physical RAM; multiple limits can be reached concurrently or exceeded unexpectedly.

### Estimating by concurrency

Suppose each active session can consume additional private memory, each query has one or more work areas, and a set of maintenance tasks runs in parallel. Peak demand can climb faster than open connection count because not every connection runs a query, yet a single query can have multiple memory-allocating operators.

Distinguish between:

- Open but idle connections.
- Sessions actively executing statements.
- Parallel workers of a single query.
- Allocated work areas or queries waiting for grants.
- Maintenance tasks that can run concurrently with application workloads.

Use runtime metrics to estimate each group. Do not apply a single fixed coefficient across all databases or versions.

### Headroom for failover and maintenance

When a standby node is promoted, it may absorb the entire workload. If sizing is barely enough for normal primary load and lacks headroom for post-failover bursts, the system can OOM right during an emergency. Similarly, index rebuilds, backups, vacuum, or large reports can raise peak memory significantly.

## 4. How does memory pressure manifest?

No single metric suffices for diagnosis. Correlate signals across the OS, database, and application.

| Signal | Possible meaning | What else to check |
|---|---|---|
| Sustained drop in available memory | Growing working set or allocations | Process RSS, cache, cgroup, trend over time |
| Continuous swap-in/swap-out | Active pages moving back and forth between RAM and swap | Swap I/O, major faults, latency, and pressuring process |
| Rising major page faults | Process must read pages from storage instead of RAM | Whether swap or memory-mapped files, I/O latency |
| Rising query spills | Sorts/hashes lack memory grants or have low work area limits | Query plans, cardinality, concurrency, temp I/O |
| Memory grant pending/waits | Queries waiting to receive workspace | Requested/used grants, grant queue, and top consumers |
| OOM events or killed processes | Hit OS/cgroup limit or failed allocation | Kernel logs, container events, database error logs |
| Falling cache hit with rising I/O | Working set no longer fits in cache or workload shifted | Page reads, cache churn, query mix |
| Latency rising with concurrency | Contention on memory, I/O, or queuing | CPU, locks, storage, network, and executing sessions |

### Distinguishing memory pressure from CPU or I/O bottlenecks

A slow query with high CPU may be compute-bound rather than RAM-bound. A query spilling to temp files can increase I/O even though the root cause is insufficient memory grants. A heavily swapping machine can simultaneously exhibit high storage latency. Connect metrics to query fingerprints, wait events, execution plans, and timestamps.

## 5. Swapping and swap thrashing

Swap is storage space used by the OS to hold memory pages not currently in RAM. On Linux, swap can be a partition or file; on Windows, the pagefile serves a similar virtual memory role. Implementation details differ, yet the common risk is that accessing an evicted page requires storage I/O.

### Used swap vs. active swapping

A system may show previously used swap with no significant active swapping occurring right now. What matters is the rate of swap-in and swap-out, major page faults, I/O time, and latency impact.

Active swapping turns severe when the OS continually pushes pages out and immediately reads them back because the workload still needs them. This phenomenon is **thrashing**. CPU may not look high, yet processes spend long periods waiting on memory I/O; database latency can spike abruptly while throughput collapses.

### Why are databases sensitive to swap?

Databases typically keep their working set in buffer cache and require low-latency page access. If page caches or critical memory regions get swapped out, what used to be a RAM access turns into storage I/O. Some shared memory regions or locked memory configurations follow specific rules, though you should never assume all database memory is automatically immune from swapping.

### Should swap be disabled?

There is no single answer for every environment. Disabling swap can prevent some swap thrashing scenarios, but removes the OS safety buffer during spikes—meaning OOM can occur sooner. Keeping swap while letting the database swap continuously can also cause severe latency.

Policy should follow DBMS guidance, workload type, deployment model, and monitoring capabilities. What matters is never using swap as a RAM extension for the regular working set; maintain headroom and detect abnormal swap activity early.

### Observing on Linux

Common status inspection commands:

```bash
free -h
vmstat 1
swapon --show
cat /proc/meminfo
```

In `vmstat`, watch `si` (swap in) and `so` (swap out) over time, along with `wa` (I/O wait), the runnable queue, and page faults. `free` provides `available`, which is far more useful than looking solely at `free`. These commands are illustrative; exact fields and formatting vary across distributions.

Do not conclude thrashing solely because `SwapUsed` is non-zero. Collect a sufficiently long time series, compare against query latency spikes, and identify the pressuring process or container.

## 6. OOM and the risk of database process termination

OOM occurs when an allocation request cannot be satisfied under active limits. Causes include host RAM exhaustion, hitting a container memory limit, OS commit limits, internal database limits, or an operation requesting an oversized memory block.

### The Linux OOM killer

When Linux cannot reclaim enough memory, the kernel can invoke the OOM killer to select and terminate a process. Process selection depends on kernel policies and scoring; do not assume it always picks the process using the most RAM. If the main database process is killed, the service stops abruptly and requires crash recovery upon restart.

In containers, the cgroup memory limit can be hit even while the host has free RAM. The kernel or container runtime may record that the container was OOM-killed. Therefore, inspect both host memory and container limits.

### Process-level or database-level OOM

A database can also reject allocations even if the OS has not hit OOM. For example, SQL Server may raise memory allocation errors, Oracle may raise PGA/SGA memory errors, PostgreSQL may report allocation failures or be killed by the OS, and MySQL may report allocation failures or have its process killed. Read error logs to distinguish internal engine errors from the OS OOM killer.

### Operational consequences

- In-flight connections may be dropped.
- Uncommitted transactions are rolled back during recovery.
- The database service may restart and run crash recovery.
- Replicas or downstream consumers may lag during recovery.
- Connection pools may trigger a reconnect storm, spiking load as the service comes back.
- A heavy workload can repeatedly trigger OOM after every restart if the root cause remains unfixed.

Never just add RAM or restart repeatedly without gathering evidence. Identify the process, query, cgroup, memory grant, cache, or background task creating the peak.

## 7. Common causes of memory pressure

### Too many connections and workers

Each session can retain a stack, session state, private buffers, and query structures. If `max_connections` or pool size is too large, potential total memory rises. Parallel workers can also make a single query consume more resources.

Common remedies include capping connection pools, using a connection proxy/pooler when appropriate, capping concurrency at the application layer, and introducing controlled queues. Increasing connection counts does not automatically increase throughput if the database is already saturated on CPU, I/O, or locks.

### Query plans needing overly large work areas

Hash joins, hash aggregates, sorts, and window functions can require substantial RAM. Bad cardinality estimates lead the optimizer to choose large hash tables or issue mismatched memory grants. Multiple concurrent queries compete for memory, causing grant waits or spills.

Remediation approach:

- Compare estimated rows against actual rows.
- Shrink input data before sorts/hashes using appropriate predicates and projections.
- Check whether indexes can avoid sorts or narrow join scopes.
- Split large reports into batches if business requirements permit.
- Cap concurrency for analytical workloads.
- Update statistics when evidence points to misestimates.

### Queries returning too much data

`SELECT *`, loading LOBs, fetching entire histories, or materializing huge sets in the application increases RAM on both the database and application server. Selecting only needed columns, paginating, streaming, and batch processing help bound the working set.

### Over-allocated cache

An oversized buffer pool/shared cache/SGA can steal RAM needed for sessions, query work areas, the OS, and agents. A large cache pays off only when the working set genuinely benefits and the system keeps enough headroom for other pools.

### Concurrent maintenance tasks

Index builds, large sorts, vacuum, purges, backups, statistics collection, and reporting can create peaks. Scheduling or capping concurrency of background tasks reduces contention with online workloads.

### Memory leaks or abnormal growth

If a process's RSS grows continuously without dropping with workload, inspect memory clerks/allocators, extensions, drivers, plugins, query caches, or version bugs. Distinguish a leak from intentional cache warmup or growing traffic; do not rely on periodic restarts as a substitute for diagnosis.

## 8. PostgreSQL: shared_buffers, work_mem, and backend memory

PostgreSQL uses shared memory for `shared_buffers` and shared structures. Each backend/process has private memory; sort and hash operations can allocate separate work memory.

### shared_buffers

`shared_buffers` sets the size of the primary shared buffer cache. Raising this parameter can improve cache hits if the working set fits, while leaving RAM for backends, the OS, filesystem cache, maintenance, and other services. Do not set a mechanical percentage without measuring workload and OS configuration.

### work_mem

`work_mem` is the base limit per sort or hash operation before spilling to temporary files—not a single budget for the whole database or per connection. A query with multiple operators can use multiple work memory allocations; concurrent queries multiply total demand sharply. Hash operations can additionally apply `hash_mem_multiplier` depending on version.

For example, setting `work_mem` to 64 MB does not cap total database sort/hash memory at 64 MB. A query with several sorts/hashes across parallel sessions can consume many times that amount.

### maintenance_work_mem and autovacuum

`maintenance_work_mem` governs maintenance operations such as index creation and vacuum. Autovacuum workers can use `autovacuum_work_mem` or inherit the base value depending on configuration. Multiple concurrent workers raise total maintenance memory.

### Observability

- `pg_stat_activity` shows active sessions and running queries.
- `pg_stat_database` includes temp file counters such as `temp_files` and `temp_bytes`.
- `EXPLAIN (ANALYZE, BUFFERS)` helps identify sorts/hashes, row counts, and I/O.
- Logs can record temporary files under appropriate settings.
- `pg_stat_statements` helps link costs to query fingerprints when the extension is enabled.

When tuning `work_mem`, test at the session or transaction level for a specific workload before raising it globally. Monitor concurrent queries, temp bytes, memory pressure, and OOM.

## 9. SQL Server: buffer pool, memory grants, and max server memory

SQL Server uses its memory manager and memory clerks for the buffer pool, plan cache, query execution, and many internal structures. `max server memory` is an essential cap for regulating SQL Server memory, yet it does not perfectly represent every out-of-process or native allocation; RAM must still remain for Windows, drivers, backup agents, and other software.

### Memory grants

Sort and hash operations may request memory grants at execution start. If grants cannot be satisfied, queries may wait—commonly seen as `RESOURCE_SEMAPHORE` waits—or spill to tempdb when a grant is too small.

Useful DMVs depending on version and permissions:

```sql
SELECT *
FROM sys.dm_exec_query_memory_grants;

SELECT *
FROM sys.dm_os_memory_clerks;
```

Inspect requested/required/granted/used memory, waiting grants, and query plans. A query receiving a large grant while using very little can hold resources needed by other queries; a grant that is too small causes spills.

### max server memory

Setting `max server memory` too high can starve Windows of headroom; setting it too low can shrink the buffer pool and raise physical reads. Account for memory outside the capped region, other SQL Server instances, and co-located host services.

### Spills and tempdb

Sort/hash spills to tempdb usually indicate insufficient work area or queries processing too much data. Rising tempdb I/O slows queries down and adds storage load. Before raising grants or configuration caps, inspect cardinality estimates, indexes, projections, and concurrency.

## 10. MySQL/InnoDB: buffer pool and per-connection memory

InnoDB uses `innodb_buffer_pool_size` for its data and index page cache. This is normally the instance's largest memory region, yet `mysqld` also needs memory for connections, threads, Performance Schema, internal temporary tables, and other structures.

### Per-connection memory

Buffers such as sort buffer, join buffer, read buffer, or other operational buffers can be allocated on demand per thread/operation. Setting them high alongside a high `max_connections` increases peak memory risk. You should not multiply every setting by connection count and treat it as guaranteed usage, because allocation depends on query paths; however, use peak concurrency to assess worst-case scenarios.

### Internal temporary tables

Some queries require internal temporary tables for sorting, grouping, distinct, or intermediate processing. Depending on version and configuration, temporary tables may start in RAM and spill to disk when exceeding limits or using unsupported data types. Monitor on-disk temporary table counts, query plans, and related I/O.

### Observability

- `SHOW GLOBAL STATUS` exposes many counters for connections and temporary tables.
- Performance Schema provides memory and statement instrumentation when enabled.
- `SHOW ENGINE INNODB STATUS` shows InnoDB status, though it does not replace overall memory measurement.
- `EXPLAIN ANALYZE` on supported versions helps evaluate row counts and query cost.

Increasing the buffer pool can help when the working set is large and the host has headroom. Before raising it, account for connection buffers, internal temp tables, replication, backups, and OS memory.

## 11. Oracle Database: SGA, PGA, and work areas

Oracle separates shared memory in the SGA from process/session private memory in the PGA. The SGA contains components such as the buffer cache, shared pool, and redo log buffer. The PGA holds process-private workspaces, including sort/hash work areas and other private structures.

### SGA and PGA

ASMM or AMM can automatically resize certain components depending on configuration and version. `PGA_AGGREGATE_TARGET` is the overall target for PGA work areas in the appropriate mode; `PGA_AGGREGATE_LIMIT` is a hard cap that can terminate operations/sessions when exceeded. Understand the active memory management mode before changing parameters.

### Work areas and TEMP

Sorts or hash joins can run in PGA if enough memory exists; otherwise, operations can spill to the TEMP tablespace. Monitor counts of optimal/one-pass/multipass work areas and TEMP space usage. Multipass or heavy spills can raise I/O substantially.

### Observability

- `V$PGASTAT` provides PGA statistics.
- `V$SQL_WORKAREA` and related views expose SQL work areas.
- `V$PROCESS` and `V$SGASTAT` help inspect process/SGA memory allocation.
- AWR/ASH can support historical analysis when the environment holds proper privileges and licenses.

Errors such as `ORA-04030` typically involve process memory allocation failures; `ORA-04031` typically involves failing to allocate shared pool memory. Read detailed error messages and traces to pinpoint the constrained component rather than blindly bumping a global setting.

## 12. Databases in containers and cgroup limits

When a database runs inside Docker or Kubernetes, the container memory limit can be lower than host RAM. A process that sees host RAM while constrained by cgroups can be OOM-killed when exceeding `memory.max` or an equivalent limit.

### Size against the actual limit

The database budget must be based on the cgroup limit applied to the container/pod, plus sidecars if they share the pod limit. Never size a buffer pool or shared memory against total host RAM if the container is allocated only a slice.

### Requests and limits

In Kubernetes, memory requests affect scheduling and guaranteed resources under cluster policy; memory limits are typically the hard cap for the container. A pod with a low request and high limit may run fine while the node has spare capacity, then suffer when the node comes under pressure. Set appropriate requests/limits and monitor eviction/OOM events.

### Observing cgroups

On Linux cgroup v2, you can inspect files such as:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Paths can vary depending on namespaces or runtimes. `memory.events` helps detect how many times cgroup limits or OOM events were hit. Combine container metrics with process RSS and host memory; checking only host `free -h` can completely miss container limits.

### Headroom for sidecars and helper processes

Exporters, log shippers, service mesh sidecars, backup agents, and init processes also consume RAM inside a pod. If the database is configured right up to the limit, even a tiny spike in a sidecar can cause the container to be killed.

## 13. Safe order for tuning memory

When you observe memory pressure, do not simultaneously raise caches, raise work memory, and raise connection limits. Proceed in a measurable, controlled order:

1. **Identify scope:** host, container, database process, session, or a specific query?
2. **Identify timing:** is pressure continuous or only during batches, backups, reports, or peak traffic?
3. **Locate top consumers:** shared cache, process memory, query grants/work areas, temp, maintenance, or auxiliary apps?
4. **Check concurrency:** active sessions, parallel workers, concurrent queries, and maintenance jobs.
5. **Optimize queries:** reduce input rows/columns, eliminate unnecessary sorts/hashes, fix bad estimates, and use suitable indexes.
6. **Cap load:** connection pools, workload queues, batch sizes, and concurrent background tasks.
7. **Tune caches/work areas:** change one parameter at a time within small increments, grounded in metrics and version-specific docs.
8. **Preserve headroom:** keep RAM for the OS, failover, spikes, and helper processes.
9. **Test under load:** measure latency, throughput, spills, swap, OOM, and cache behavior.
10. **Roll out with monitoring:** set alert thresholds and a rollback plan.

### Prioritize reducing demand before raising limits

If a hash join processes 50 million rows when only a few thousand are needed, shrinking input data delivers far more benefit than raising memory grants. If an application opens 2,000 connections while only 100 queries do useful work concurrently, connection pooling and concurrency limits can cut memory dramatically.

Add RAM or expand cache when metrics prove the working set genuinely needs more space and the system can afford it. Do not use RAM upgrades to mask bad query plans, connection leaks, or memory leaks.

## 14. Playbook when swap spikes or OOM occurs

When an alert fires, prioritize preserving evidence before changing configurations or restarting.

### When swap-in/swap-out rises

- Record timestamps, swap I/O, available memory, major faults, and storage latency.
- Identify the process/container with rapidly growing RSS or memory.current.
- Check database sessions, running queries, work areas, temp spills, and maintenance jobs.
- Check connection pools, batch jobs, and other applications on the same host.
- Reduce concurrency or pause non-essential workloads per operational runbooks.
- Once stable, optimize queries and revise the memory budget; do not just clear swap or reboot to hide the cause.

### When the OOM killer or container OOM-kill strikes

- Collect kernel logs, container events, cgroup memory events, and database error logs.
- Identify the killed process, timestamp, memory limit, and active workload.
- Check whether the database ran crash recovery or replicas lagged after the incident.
- Restore service per runbook and throttle reconnect storms.
- Find the query, session, background job, or configuration limit that caused the peak.
- Run a controlled load test before restoring full traffic.

Example Linux commands to locate kernel OOM information:

```bash
dmesg -T | grep -i -E 'out of memory|killed process'
journalctl -k --since '30 minutes ago'
```

Permissions and log names depend on the OS. On Kubernetes, inspect container status such as `OOMKilled`, pod events, and logs from before the container restarted. Do not assume a process hit OOM solely because the service restarted; obtain evidence from kernel/runtime or error logs.

## 15. Monitoring memory with dashboards

A useful dashboard should combine host-level signals with database/query details.

| Group | Metrics | Usage |
|---|---|---|
| Host | Available RAM, memory pressure, page faults | Detect shrinking headroom and rising reclaim |
| Host | Swap-in/out rate, swap I/O, major faults | Distinguish old swap usage from active swapping |
| Process | RSS, virtual size, private/shared memory | Identify processes growing in memory |
| Container | memory.current, memory.max, memory.events | Detect proximity to limits and OOMs |
| Database cache | Buffer/cache hits, page reads, cache churn | Evaluate working set and cache effectiveness |
| Query | Memory grants, work areas, sort/hash spills, temp bytes | Find queries consuming excessive workspace |
| Concurrency | Active sessions, workers, queued requests | Correlate memory peaks with concurrent load |
| Incidents | OOM events, allocation errors, restarts | Track critical events and trends |

Alert on trends and headroom rather than a single RAM percentage threshold. For example, falling available memory alongside rising swap-in and rising p99 latency is a much stronger signal than 90% RAM used alone.

### Interval analysis

Compute deltas between two points for cumulative counters. When comparing before/after, keep the same window duration and equivalent load. Annotate dashboards with query fingerprints, deployments, batch schedules, and failover events to correlate root causes.

## 16. Testing memory resilience

A configuration is safe only when tested under representative load and concurrency. Test scenarios should include:

1. A hot read workload to evaluate buffer cache.
2. A sort/hash workload to evaluate query work areas and temp spills.
3. Concurrent connection load at projected peak levels.
4. Maintenance tasks or reports running alongside online workloads.
5. A short traffic burst to validate headroom.
6. A near-limit container scenario in staging to verify alerts and runbooks.

Monitor throughput, p95/p99, available memory, RSS, swap I/O, query spills, memory grant waits, temp I/O, and OOM events. Never intentionally trigger OOM in production just to test alerts.

### Acceptance criteria

- No swap thrashing under normal workloads.
- Adequate headroom for maintenance and defined peak traffic.
- No OOMs or allocation errors at target concurrency.
- Query spills stay within acceptable limits without abnormal temp I/O.
- p95/p99 stays stable as concurrency grows within expected bounds.
- Caches and work areas do not starve one another to the point of mutual degradation.
- Failover or reconnect bursts do not exceed memory limits.

## 17. Common mistakes

1. **Allocating nearly all RAM to the buffer cache:** leaves no headroom for sessions, query work areas, or the OS.
2. **Treating used swap as proof of thrashing:** inspect swap-in/out and latency impact over time.
3. **Disabling swap without reserve:** can cause OOM to strike sooner during spikes.
4. **Raising work memory globally:** multiple operators and concurrent queries can multiply demand enormously.
5. **Setting max_connections too high:** sessions and workers can push peak memory past budget.
6. **Sizing from host RAM inside containers:** the database can be cgroup-killed even while host RAM remains.
7. **Checking only cache hit ratio:** misses memory grant waits, swapping, or OOMs in other processes.
8. **Adding RAM to mask poor query plans:** oversized hashes/sorts can still consume all the new memory.
9. **Forgetting maintenance tasks:** index builds, vacuum, backups, and reports can overlap with peak hours.
10. **Restarting without collecting logs:** destroys evidence of the process, query, and limit behind the OOM.
11. **Setting container limit equal to database cache memory:** leaves no room for allocators, sidecars, or kernel accounting.
12. **Using one alert threshold for all machines:** workloads, operating systems, and engines differ.

## 18. Pre-tuning checklist

- [ ] Identified actual RAM limits of the host, VM, or container.
- [ ] Built a budget for the OS, shared cache, sessions, query work areas, maintenance, and auxiliary apps.
- [ ] Measured available memory, process RSS, cgroup usage, and trends over time.
- [ ] Distinguished previously used swap from active swap-in/swap-out.
- [ ] Checked major page faults, memory pressure, storage latency, and OOM events.
- [ ] Identified high-memory queries, sessions, or background tasks.
- [ ] Checked sort/hash spills, memory grant waits, and temp I/O.
- [ ] Evaluated connection pools, max connections, and parallel workers.
- [ ] Verified cache/work area parameters against the exact DBMS and version.
- [ ] Preserved headroom for the OS, sidecars, peak traffic, failover, and maintenance.
- [ ] Tested under representative load with alerts and rollback ready.
- [ ] Prepared a runbook for evidence collection and recovery if swap/OOM occurs.

Memory pressure occurs when the working set, caches, sessions, query work areas, and background tasks together exceed the safe RAM budget. Swap is only a virtual memory mechanism; continuous swap-in/swap-out can cause thrashing and severely slow the database. OOM can cause the OS or container runtime to terminate the database process, leading to outages and crash recovery. Budget for peak concurrency, monitor both host and container limits, reduce data volume and concurrent queries before expanding cache/work memory, and verify using latency, spills, swap, OOM, and recovery behavior under representative load.
