# Scaling Single-Node Resources and Write Path Limits

When database load increases, the most direct approach is often to add resources to the server running the DBMS: adding CPU, RAM, storage capacity and I/O capability, or moving to a larger instance configuration. This approach is commonly called scale-up or vertical scaling. It can increase processing capacity without immediately changing the application model, data partitioning, or query routing.

However, a single server cannot scale its resources indefinitely. A query can only speed up to the extent that its tasks can run in parallel; multiple transactions still have to coordinate through locks, index structures, and transaction logs; and every durable write must pass through the storage write path. When a component is already saturated or a hotspot forces many sessions to wait together, adding CPU or RAM may not increase write throughput proportionally.

In the **System Scaling** chapter, this lesson analyzes how to scale resources on a single machine and the limits of the write path. The content aligns with the goal of the **DATABASE_PERFORMANCE** module: developing a database performance optimization methodology grounded in load measurement, execution plans, statistics, and data access mechanisms. We will evaluate CPU, memory, NUMA, storage, and network; understand the limits caused by sequential work, log flush, hot rows, index pages, and write amplification; and then build a capacity planning and benchmarking process to determine when scale-up remains effective.

A good scale-up decision must answer three questions: which resource is currently limiting the workload, whether increasing that resource will actually increase effective processing capacity, and where the system will hit the next limit.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish scale-up from scale-out and identify when single-node scaling is appropriate.
- Evaluate CPU, RAM, memory bandwidth, NUMA, storage IOPS/throughput/latency, and network.
- Explain why adding more cores does not make every query or transaction proportionally faster.
- Use Amdahl's Law and queueing to understand diminishing returns when adding resources.
- Identify write path limits: log generation, log flush, group commit, hot rows, index contention, and checkpoints.
- Distinguish storage capacity from durable write capability.
- Understand write amplification caused by indexes, page splits, WAL/redo, and checkpoints.
- Establish a baseline to measure throughput, latency, utilization, and queueing before scaling.
- Build a capacity plan with headroom, growth projections, and alert thresholds.
- Verify scale-up effectiveness using a representative workload and monitor for new bottlenecks.

## 1. What Is Single-Machine Scale-Up?

### 1.1. Adding Resources on the Same Node

Scale-up means increasing the capacity of the machine currently running the DBMS or migrating to a larger machine/instance. Commonly scaled components include:

- **CPU:** adding cores/vCPUs, increasing clock frequency, or moving to a newer CPU generation.
- **RAM:** increasing capacity to expand the buffer cache, working set, and query processing memory.
- **Memory bandwidth:** increasing memory channels or moving to a platform with higher memory bandwidth.
- **Storage:** increasing IOPS, throughput, and capacity, reducing latency, or using devices with better flush performance.
- **Network:** increasing bandwidth, upgrading NICs, or reducing hops between the application and the DBMS.
- **I/O path:** improving controllers, queues, filesystems, virtualization, and cache/flush configuration.

Scale-up usually keeps the database endpoint, transaction boundaries, and most application logic unchanged. Therefore, it can be a scaling step that requires fewer architectural changes compared to distributing data.

### 1.2. Scale-Up vs. Scale-Out

| Criterion | Scale-Up | Scale-Out |
|---|---|---|
| How capacity increases | Increase resources of a single node | Add nodes and distribute workload/data |
| Application changes | Usually fewer | May require routing, partitioning, or replication |
| Limits | Hardware/instance ceiling and internal bottlenecks | Network, coordination, consistency, and data distribution |
| Write data | Can remain concentrated on one node | Must determine which node owns writes and how to synchronize |
| Operations | Fewer nodes, but large and potentially expensive | More components and coordination mechanisms |
| Best fit | Concentrated workload with remaining vertical headroom | Node ceiling reached or load/data distribution needed |

Scale-out does not automatically eliminate write limits. If every transaction still has to write to the same primary or the same hot partition, adding read replicas or adding application servers will not scale that write path proportionally.

### 1.3. When Should You Scale Up?

Scale-up is worth considering when:
- CPU, memory, or storage on the current node is nearing saturation.
- The workload can benefit from additional resources.
- The DBMS and platform support larger configurations.
- The cost of modifying the application for scale-out is high.
- Data and transactions need to maintain a single consistent coordination point.
- Headroom still remains within instance, licensing, and infrastructure limits.

You should not scale up solely because server utilization is high for a brief period. You need to inspect trends, p95/p99 latency, queueing, throughput, and which resource is actually constrained.

## 2. CPU: More Cores Do Not Mean Linear Speedup

### 2.1. Types of Work That Use CPU

The DBMS uses CPU for:
- Parsing, optimizing, and executing SQL.
- Evaluating predicates, expressions, and functions.
- Join, sort, aggregate, and window operations.
- Checking constraints, triggers, and transaction metadata.
- Encryption, compression, checksums, and protocol handling.
- Background tasks such as checkpoints, vacuum, purge, or compression depending on the engine.

If the workload is CPU-bound and has enough independent work, adding cores can increase throughput. If queries are primarily waiting on storage, locks, or log flushes, adding cores may not yield significant improvement.

### 2.2. Sequential Work Limits Speedup

Some steps of a query plan or transaction must coordinate sequentially. Amdahl's Law describes the ideal limit when only part of the work can be parallelized:

~~~text
speedup <= 1 / (s + (1 - s) / P)
~~~

Where:
- **s** is the fraction of work that cannot be parallelized.
- **P** is the number of workers/cores participating in the parallel portion.

For example, if 20% of the work must execute sequentially, increasing the worker count dramatically still cannot speed up the overall work indefinitely. The formula does not account for worker creation overhead, synchronization, memory contention, I/O, and data skew; real-world effectiveness is usually lower.

### 2.3. Clock Frequency, Core Count, and Single-Thread Performance

A short OLTP query may depend more on single-thread processing latency than on total core count. A machine with many cores at a lower clock frequency may not improve single-query latency as expected.

When comparing two CPU configurations, inspect:
- Single-thread performance.
- Number of cores and logical CPUs actually usable by the DBMS.
- CPU quota/vCPU limits in virtualized environments.
- Memory bandwidth and NUMA topology.
- Performance under sustained load, not just short-term turbo frequency.
- Per-core or per-socket licensing if applicable.

### 2.4. CPU Saturation and Runnable Queue

High CPU utilization is only part of the signal. Measure at the same time:
- CPU utilization per process and per core.
- Runnable queue or CPU pressure.
- Context switching.
- DB worker/thread scheduling waits.
- Throughput and p95/p99 latency.
- Query CPU time versus elapsed time.

If CPU stays high for a sustained period, the runnable queue grows, and throughput stops rising even as concurrency increases, the node may have hit its CPU limit. If CPU is low but latency is high, investigate I/O, locks, memory grants, worker pools, or network.

### 2.5. Do Not Over-Allocate Workers

Increasing DOP or the number of workers per query can make a single report faster when run in isolation. However, many parallel queries running concurrently can cause oversubscription, context switching, and memory contention. CPU scale-up should be evaluated alongside parallelism and concurrency policies.

## 3. RAM, Buffer Cache, and Memory Bandwidth Limits

### 3.1. RAM Helps Reduce Storage Reads

The buffer cache holds frequently accessed data and index pages. If the critical working set fits in RAM, the DBMS can reduce physical reads and serve more queries from memory.

Adding RAM can help when:
- The working set is larger than the current cache.
- Cache eviction is high and queries repeatedly access the same data.
- Physical reads introduce significant latency.
- The DBMS needs more memory for sort/hash operations or concurrent workloads.

However, adding RAM does not make a query with a poorly selective predicate efficient. If a query scans an entire table, CPU or memory bandwidth may become the next bottleneck.

### 3.2. Cache Hit Ratio Alone Is Not Enough to Decide

A high cache hit ratio does not prove the system is optimal. The cache may be serving massive numbers of logical reads because queries repeatedly read the same pages. A query with extremely high logical reads still creates CPU and memory bandwidth pressure even without physical I/O.

You need to inspect:
- Logical reads/buffer gets.
- Physical reads and bytes read.
- Buffer cache hit rate by workload.
- Page eviction and memory pressure.
- Rows examined versus rows returned.
- CPU time per request.

### 3.3. Memory Bandwidth

The CPU must read and write data in RAM when processing pages, hash tables, sort buffers, and metadata. When many cores access memory concurrently, memory bandwidth can saturate before CPU utilization reaches maximum.

Symptoms may include throughput failing to scale as cores are added, high memory controller utilization, or performance degradation under large scan/hash workloads. Observability depends on the hardware and operating system.

### 3.4. Memory Grants and Concurrency

Sort/hash operations require temporary workspace memory. Adding RAM can allow the DBMS to allocate larger grants or keep a larger cache, but total memory consumption also depends on the number of concurrent queries and operators/workers.

A query granted a large amount of memory may avoid spilling to disk while forcing other queries to wait for memory grants. Do not set memory limits based solely on a single-query benchmark; test under concurrency and reserve RAM for the OS, DBMS background processes, and connection workload.

### 3.5. NUMA and Locality

Multi-socket machines typically use a Non-Uniform Memory Access (NUMA) architecture. A CPU accesses local RAM faster than RAM belonging to another node. When workers and memory pages are poorly distributed, remote memory access can increase latency or reduce effective bandwidth.

When scaling up to a multi-socket machine:
- Identify the number of NUMA nodes and memory channels.
- Check whether the DBMS is NUMA-aware and configured with appropriate affinity.
- Monitor CPU/memory usage per node.
- Avoid forcing manual affinity without measurements.
- Benchmark parallel workloads with a realistic working set size.

## 4. Storage: Capacity, IOPS, Throughput, and Latency

### 4.1. Four Distinct Properties

Storage must be evaluated across at least four dimensions:

| Property | Meaning | Question to Answer |
|---|---|---|
| Capacity | Total storable space | Is there enough space for data, indexes, logs, temp, and growth? |
| IOPS | I/O operations per second | Can it serve enough small/random requests? |
| Throughput | Bytes transferred per second | Is there enough bandwidth for scans, backups, and bulk loads? |
| Latency | Time to complete an I/O operation | Do commit flushes or page reads wait too long? |

Increasing capacity does not automatically increase IOPS or lower latency. A large volume can still be capped by throughput/IOPS limits based on tier, disk count, queues, or cloud provider quotas.

### 4.2. Random I/O vs. Sequential I/O

Index lookups can generate many small random reads. Table scans and log appends typically have different access patterns that can leverage sequential throughput or read-ahead.

You cannot compare MB/s alone:
- Small random workloads may be IOPS/latency-bound.
- Large scans may be bandwidth-bound.
- Commit logs can be sensitive to durable flush latency.
- Checkpoints can generate heavy data page writes and compete with logs.

Measure according to the actual I/O types and volumes used by the DBMS.

### 4.3. Queue Depth and Saturation Point

Queue depth indicates the number of pending or in-flight I/O requests. Increasing queue depth can improve device utilization up to a point. When the queue grows too deep, latency rises and requests wait longer.

Monitor IOPS, throughput, average/p95/p99 latency, queue depth, and outstanding requests. If adding workers only lengthens the queue without increasing throughput, storage is near or past its efficient operating region.

### 4.4. Durable Flush and Cache Semantics

The transaction log must be written durably according to the configured durability settings. The DBMS may issue `fsync` or an equivalent mechanism to ensure log data has passed through the required cache layers.

A storage controller or virtualized layer with a write-back cache that lacks battery/flash-backed protection or proper flush semantics can compromise durability. When selecting storage, verify:
- Platform-specific flush/FUA behavior.
- Cache protection and power-loss protection.
- Durability guarantees of cloud block storage.
- p95/p99 latency of synchronous writes.
- Metric consistency between the guest OS and the storage provider.

Do not disable `fsync` or weaken durability to compensate for slow storage. Choose storage that meets recovery requirements.

## 5. The Single-Node Write Path and Hard-to-Scale Limits

### 5.1. Core Steps of the Write Path

A write transaction typically must:
1. Locate and lock the data to be modified.
2. Read the page into the buffer if it is not already present.
3. Modify the page in memory.
4. Generate a log record for the change.
5. At commit, ensure the required log records are flushed according to the durability mode.
6. Return the commit acknowledgement.
7. Write dirty data pages to data files later via background writer/checkpoint.

Details vary across DBMSs, but the common WAL/redo rule is that the necessary log records must be written before the corresponding data pages. Therefore, commit latency can be limited by log flushes even before data pages are written to table files.

### 5.2. Log Stream and Durable Flush

Many transactions can generate log records concurrently, but the engine must preserve required log ordering and determine durable commit points. Transactions often share one or a few log streams; how well the log path scales depends on the engine, configuration, and storage.

If every small transaction must wait for a flush, storage latency can cap commits/s. Group commit allows multiple transactions to share a single flush, but it does not eliminate durable I/O cost or all coordination overhead.

When scaling up CPU, log flush may remain the bottleneck. When scaling up storage, hot rows or log coordination may become the next limit.

### 5.3. Hot Rows and Lock Contention

For example, many sessions concurrently updating a single counter:

~~~sql
UPDATE inventory_summary
SET total_reserved = total_reserved + 1
WHERE product_id = 101;
~~~

If one `product_id` receives most of the traffic, many transactions contend on the same row or index entry. Adding CPU does not allow all transactions to update the same state simultaneously while bypassing ordering and isolation.

You can evaluate:
- Lock wait duration and blocking chains.
- Deadlocks and retries.
- Hot key distribution.
- Transaction duration.
- Rows/updates per key.
- Wait events related to latches/mutexes or page contention.

Solutions may include shortening transactions, reducing repeated updates, batching, sharded counters, or changing the data model. Each approach carries trade-offs in consistency and read/aggregation cost.

### 5.4. Index Page Contention and Write Amplification

Every index must be maintained when data changes. An `INSERT` may write a table page, multiple index leaf pages, log records, and metadata. Updating an indexed column may require modifying index entries. Wide indexes or having many indexes increases bytes written and cache pressure.

With sequentially increasing keys, many `INSERT`s can concentrate on the rightmost leaf page of a B-tree. Depending on the engine and index structure, this can become a hotspot for latches or page splits. With randomly distributed keys, the hot tail may subside, but random I/O and page locality can worsen.

No single key pattern fits every workload. Measure page splits, insert contention, log bytes, and storage I/O before changing fill factor, key ordering, or partitioning.

### 5.5. Checkpoints and Dirty Page Flushing

Dirty pages are written to data files on the DBMS's schedule. Checkpoints bound crash recovery work and manage dirty buffers. If many pages are flushed in a short window, data I/O can compete with log flushes and query reads.

When scaling up storage, measure both log write latency and data write throughput. A device might handle log flushes well yet become bottlenecked by checkpoint bursts, or vice versa.

### 5.6. Transaction Size and Commit Frequency

Very small transactions create heavy commit and coordination overhead. Overly large transactions generate large amounts of log data, hold locks for a long time, increase rollback cost, and can complicate log retention or recovery.

Find the right transaction size:
- Group operations that belong to the same business unit of work.
- Do not hold transactions open while calling external services.
- Batch with a benchmarked batch size.
- Split large batches only when business semantics tolerate intermediate states.
- Use idempotency/retries when splitting batches or handling mid-flight failures.

## 6. Network and Distance to the Application

### 6.1. Faster CPU/Storage Does Not Eliminate RTT

If the application is far from the DBMS and sends many sequential SQL statements, every round trip still adds latency. Scaling up the DB server does not reduce network distance or the number of times the application has to wait for a response.

Measure separately:
- Connection pool wait.
- TCP/TLS setup if applicable.
- Network RTT and retransmissions.
- DB execution/wait time.
- Result transfer and driver decoding.

### 6.2. Connection Pools and Session Limits

Increasing the number of connections does not equate to increasing DBMS capacity. If the DBMS is already saturated on CPU, memory, or I/O, adding sessions can increase queueing and context switching.

Pools should be sized based on throughput, connection hold time, and capacity testing. If requests wait on the pool while the DBMS still has spare capacity, adjusting the pool may be warranted; if the DBMS is already saturated, enlarging the pool usually just pushes the queue deeper into the database.

### 6.3. When Is the Network the Bottleneck?

If DB execution time is low but API latency is high, the query count per request is large, RTT is high, or result sets are large, the network/application path may be the bottleneck. Reducing round trips, N+1 queries, payload size, and connection setup can deliver gains that DB scale-up cannot solve.

## 7. Diminishing Returns and Shifting Bottlenecks

### 7.1. Shifting Bottlenecks

When you increase one resource, the bottleneck can shift to another component:

| After Increasing | Previous Bottleneck Relieved | Potential Next Bottleneck |
|---|---|---|
| More CPU | Runnable queue, CPU execution | Storage, log flush, locks, memory bandwidth |
| More RAM | Physical reads, cache eviction | CPU, logical reads, storage writes |
| Faster storage | I/O latency or throughput | CPU, log serialization, hot rows |
| Higher DOP | Single-query scan/aggregate time | CPU contention, memory grants, temp I/O |
| Larger connection pool | Application pool waits | DB session contention, workers, locks |
| Higher network bandwidth | Large result transfers | RTT, round-trip count, DB execution |

After each change, re-measure the entire system. Do not keep scaling along the same dimension if the bottleneck has shifted.

### 7.2. Diminishing Returns

Diminishing returns occur when the newly added resource is no longer the primary constraint. For example, increasing RAM from 64 GB to 128 GB can sharply reduce physical reads if the working set previously did not fit in cache. Increasing further to 256 GB may have little effect if the workload is already mostly cache-hit and CPU is now saturated.

Similarly, adding cores can boost throughput until storage, log flushes, or lock contention become the limit. Adding resources past that point raises cost faster than benefit.

### 7.3. Capacity Does Not Equal Performance

More disk capacity lets you store more data and avoid running out of space, but it does not necessarily speed up queries. More RAM can improve caching but will not fix a query that reads too many rows. More CPU will not resolve a hot row. You must clarify the objective: increasing capacity, increasing throughput, reducing latency, or adding headroom.

## 8. Process for Identifying Which Resource to Scale

### Step 1: Define the Workload and SLA

Record the workload type, transaction mix, target throughput, p95/p99 latency, peak hours, batch windows, RPO/RTO, and expected growth rate.

### Step 2: Capture a Baseline

Collect at least:
- CPU utilization, runnable queue, and CPU time.
- RAM, buffer cache, memory pressure, and spills.
- Storage IOPS, throughput, latency, and queue depth per volume.
- Log bytes/s, flushes/s, and log flush latency.
- Dirty pages, checkpoint duration, and write rate.
- Active sessions, connection pool waits, and lock/latch waits.
- Query fingerprints, actual plans, and rows read/returned.
- Network RTT, bytes, retransmissions, and result fetch time.

### Step 3: Classify the Bottleneck

Use combined signals rather than a single metric:
- CPU-bound: high CPU, growing runnable queue, high query CPU time.
- Memory-bound: memory pressure, cache eviction, grant waits, or spills.
- I/O-bound: high storage latency/queue, heavy physical I/O.
- Log-bound: high commit waits and synchronous flush latency.
- Lock-bound: high blocking/hot key/lock waits.
- Network-bound: low DB time but high application latency and RTT/fetch time.

### Step 4: Estimate Scale-Up Impact

Estimate which part of the cost the added resources can reduce. For example:
- Will adding RAM be enough to fit the hot working set in cache?
- Will adding CPU increase the parallelizable portion of work?
- Does the new storage reduce durable flush latency or only add capacity?
- Will adding network bandwidth solve the bottleneck if the workload is actually RTT-bound?

### Step 5: Check Platform Limits

Verify ceilings for vCPU, RAM, IOPS, throughput, network bandwidth, instance family, NUMA, licensing, and hot/cold scaling capability. On cloud platforms, check burst credits, quotas, shared tenancy, and per-volume/per-instance limits.

### Step 6: Test in a Representative Environment

Use the same data, DBMS version, schema, indexes, statistics, parameter mix, cache state, and durability settings. Run mixed read/write workloads across multiple concurrency levels.

### Step 7: Compare Before and After

Compare throughput, p50/p95/p99 latency, CPU, memory, I/O, log flushes, lock waits, and operational cost. Check non-target queries to detect regressions.

### Step 8: Identify the New Bottleneck

After scaling up, return to the classification step. Do not assume the newly increased resource remains the primary bottleneck.

## 9. Example: Scale-Up Fails to Increase Commits/s

An order-processing system runs on a single DB node. As load grows, the operations team upgrades the instance from 16 vCPU/64 GB RAM to 32 vCPU/128 GB RAM. CPU utilization drops from 95% to 55%, yet commits/s increases only slightly and p99 commit latency remains nearly unchanged.

An investigation path:

1. Measure commit latency and wait events related to log flushes.
2. Check log bytes/s, flushes/s, and bytes per flush.
3. Measure durable write latency on the volume holding the transaction log.
4. Check whether group commit is batching multiple transactions.
5. Check whether checkpoints are generating competing data I/O.
6. Analyze lock waits and hot rows in inventory/counter tables.
7. Check the number of indexes updated per transaction and log bytes/transaction.
8. Measure transaction duration, commits/s, and batch size.
9. Benchmark storage with lower durable flush latency under the same durability semantics.
10. Test moderate batching or reducing hot row updates if business logic allows.

If log flush latency remains high, adding CPU will not resolve the bottleneck. If storage flushes are already fast but hot row waits are large, the transaction/data access pattern must change. If group commit efficiency is low because the application commits tiny individual requests under dispersed load, measure how the driver/DBMS performs flushes and evaluate whether batching is appropriate.

Do not weaken durability to make commits/s look better. Keep the same durability requirements when comparing production configurations.

## 10. Capacity Planning and Headroom

### 10.1. Forecasting Growth

A capacity plan should examine:
- Row count and data/index size growth.
- Daily log bytes growth and peak write rate.
- Query/transaction rate growth.
- Working set size and cache ratio.
- Backup, archive, temp, and maintenance space.
- Replication lag and log retention.
- Recovery time as the database grows larger.

Required storage capacity is not just the current data file size. You must account for indexes, WAL/redo, temp, backup staging, free space for maintenance, and headroom.

### 10.2. Headroom

Do not operate continuously near CPU, RAM, IOPS, or bandwidth limits. Headroom absorbs bursts, checkpoints, backups, failovers, and short-term growth.

Headroom thresholds should be based on workload and SLA rather than a single fixed percentage for every system. Track both utilization and latency/queueing; low utilization with high latency can still indicate a problem.

### 10.3. Cost per Transaction

When comparing instances, look at cost per successful transaction or per unit of workload, not just instance price or peak throughput. A larger configuration may offer higher raw capability yet a worse cost/performance ratio if the bottleneck lies in log flushes or hot rows.

Include:
- Per-core licensing.
- Storage tier and provisioned IOPS.
- Network transfer.
- Backups and replication.
- Downtime/migration.
- Operational overhead and team capacity.

### 10.4. Vertical Growth Ceiling

Every platform has ceilings for instance size, sockets, RAM, storage attachments, IOPS, bandwidth, or quotas. If projected workload will exceed the ceiling within the planning horizon, prepare a scale-out or workload-separation plan before reaching overload.

## 11. When to Consider Scale-Out or Architectural Changes?

Scale-up fits when the bottleneck can be resolved by node resources. However, consider other approaches when:
- Instance/CPU/RAM/storage limits have been reached.
- The write path is constrained by a single primary or hot partition.
- A reporting workload causes prolonged impact on OLTP.
- Availability/fault isolation requirements exceed a single node.
- Data and traffic can be partitioned by tenant/key.
- Read workloads can be served from replicas or an analytical store.
- Larger node costs grow faster than benefits.

Options may include:
- Read replicas to distribute reads, accounting for replication lag.
- Partitioning/sharding to distribute data and part of the write workload.
- Separating OLTP and analytics.
- Queues/streams to absorb bursts and process asynchronously when semantics allow.
- Caching for read-heavy data under an appropriate consistency model.
- Designing write aggregation or sharded counters for hot keys.

Scale-out brings costs in routing, distributed transactions, uniqueness enforcement, consistency, rebalancing, and operations. Do not jump to a distributed architecture simply because a single metric is high; forecast limits and prove that scale-up is no longer viable.

## 12. Common Mistakes

**Buying more CPU as soon as CPU looks high.** CPU can be high due to queries reading too much data, bad plans, or excessive parallelism. Fixing the workload may be cheaper.

**Assuming a high cache hit ratio means no more RAM or read tuning is needed.** Logical reads and memory bandwidth can still be huge even when physical reads are low.

**Increasing disk capacity to fix slow I/O.** Capacity, IOPS, throughput, and latency are separate properties.

**Enlarging the connection pool to increase throughput.** If the DBMS is already saturated, adding sessions only increases queueing and contention.

**Increasing DOP for every query.** Sequential work, worker contention, and storage saturation can make the workload slower.

**Assuming more cores scale commits/s proportionally.** Commits may be limited by log flushes, group commit, locks, or hot index pages.

**Disabling `fsync` or weakening durability during benchmarks.** Results do not represent production semantics and can cause data loss during failures.

**Benchmarking only a single query in isolation.** A configuration good for one report can slow down OLTP APIs when running concurrently.

**Not measuring the new bottleneck after scaling up.** The expanded resource may no longer be the primary constraint.

**Waiting until headroom runs out before planning.** Migration or scale-out takes time to design, test, and cut over.

## 13. Single-Machine Resource Scaling Checklist

- [ ] Is the goal clearly defined as latency, throughput, capacity, or headroom?
- [ ] Do you have a workload baseline and p95/p99 SLA?
- [ ] Have you measured CPU utilization, runnable queue, and CPU time?
- [ ] Have you verified actual vCPU/core counts, quotas, and NUMA topology?
- [ ] Have you measured buffer cache, logical reads, physical reads, and memory pressure?
- [ ] Have you checked memory bandwidth and memory grants/spills?
- [ ] Have you measured storage capacity, IOPS, throughput, latency, and queue depth per volume?
- [ ] Have you measured durable log flush latency, log bytes, and group commit?
- [ ] Have you checked checkpoints, dirty page writes, and write amplification?
- [ ] Have you analyzed lock waits, hot rows, index page contention, and transaction duration?
- [ ] Have you measured network RTT, bandwidth, pool waits, and result transfer?
- [ ] Have you benchmarked a mixed workload with the same durability and representative data?
- [ ] Have you compared throughput, p50/p95/p99 latency, and cost per transaction?
- [ ] Have you identified the new bottleneck after adding resources?
- [ ] Have you forecasted growth, headroom, quotas, and instance ceilings?
- [ ] Have you defined the conditions that require moving to scale-out or workload separation?
- [ ] Do you have a rollout, monitoring, and rollback plan?

## Conclusion

Scale-up increases CPU, RAM, memory bandwidth, storage, or network on a single node and is often the most direct scaling step when the workload can still utilize added resources. However, effectiveness is bounded by sequential work, queueing, NUMA, memory bandwidth, I/O saturation, log flushes, hot rows, index contention, and checkpoints. In particular, the write path must guarantee log ordering and durability; adding cores does not eliminate coordination or durable I/O.

Identify the bottleneck with metrics before adding resources, measure CPU, memory, storage, logs, locks, and network separately, and benchmark mixed workloads under identical durability semantics. After each scale-up, locate the new bottleneck and update your capacity plan, headroom, and cost per transaction. When you hit node ceilings or centralized write limits, evaluate scale-out and architectural changes based on data semantics, consistency, availability, and operational cost.
