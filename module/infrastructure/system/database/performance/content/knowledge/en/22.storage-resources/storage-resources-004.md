# Query Parallelism and Resource Contention Across Queries

A database can process multiple pieces of work simultaneously in two ways: splitting one query into parts so multiple workers execute them in parallel, or running multiple independent queries concurrently. Both approaches can raise throughput and shorten completion times. However, they also cause queries to compete for CPU, memory, workers, buffer caches, storage bandwidth, and temporary storage. When shared resources reach their limits, increasing parallelism or concurrency can slow down the entire system.

In the **Storage and Resources** chapter, this lesson explains intra-query parallelism and resource contention among queries. The content aligns with the goal of the **DATABASE_PERFORMANCE** module: developing a methodology for database performance tuning grounded in load measurement, execution plans, statistics, and data access mechanics. We will distinguish intra-query parallelism from inter-query concurrency, analyze CPU, memory grants, I/O, temporary storage, data skew, and contention patterns, and build a benchmarking approach to identify beneficial parallelism levels for real workloads.

The goal is not to run every query with as many workers as possible. The goal is to use resources in a controlled way to meet latency and throughput targets while keeping p95/p99 stable when multiple query types operate simultaneously.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish intra-query parallelism from inter-query concurrency.
- Explain how parallel scans, repartitioning, exchanges, and gathers coordinate data.
- Evaluate the benefits and overhead of Degree of Parallelism (DOP).
- Identify CPU oversubscription, worker starvation, and queueing.
- Understand memory grants, hash/sort spills, and memory pressure under concurrent queries.
- Analyze I/O bandwidth, queue depth, buffer cache, and temporary storage.
- Identify data skew, lock contention, latch/mutex contention, and shared resource contention.
- Read actual execution plans and wait metrics to locate bottlenecks.
- Design benchmarks across multiple concurrency levels and representative query mixes.
- Recommend DOP caps, admission control, resource governance, and query changes backed by metrics.

## 1. Two Forms of Parallelism to Distinguish

### 1.1. Intra-Query Parallelism

Intra-query parallelism breaks the work of a single SQL statement into parts that can run simultaneously. For instance, instead of one worker reading every partition of a large table, the DBMS can divide ranges or partitions across multiple workers reading concurrently. Workers then process filters, joins, or aggregates and coordinate to produce the final result.

Example reporting query:

~~~sql
SELECT region_id, SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY region_id;
~~~

If the `orders` table is very large, the DBMS can split the scan into multiple parts. Workers filter and aggregate slices of data, and results are then combined. If storage, CPU, and memory are sufficient, single-query runtime can decrease.

Parallelization is typically useful for large scans, large joins, sorts, aggregates, and certain batch operations. It carries overhead for spawning workers, distributing work, exchanging data, and synchronizing results.

### 1.2. Concurrent Queries

Inter-query concurrency occurs when multiple sessions or requests execute independent SQL statements simultaneously. For example, an e-commerce system may concurrently run:

- An API reading order details.
- A product search API.
- Transactions creating orders and updating inventory.
- A dashboard aggregating revenue.
- A background job archiving old data.

Each query may execute serially internally, yet multiple queries still consume CPU, memory, and I/O simultaneously. Increasing concurrency can improve throughput because CPU and storage are utilized better while another query waits on I/O. Once resources saturate, queries begin queueing and latency rises.

### 1.3. The Two Forms Can Compound

A query granted DOP 8 may use up to several workers for a single SQL statement. If 20 such queries run concurrently, potential worker demand can become very large. DBMSs typically use schedulers, worker limits, memory grants, and queueing mechanisms to protect against overload, though configuration and scheduling behavior vary by product.

Therefore, never evaluate one query's DOP in isolation from concurrent query counts. Measure system-wide load.

## 2. How a Query's Work Is Divided

### 2.1. Splitting Scan Ranges

For large tables or partitions, the DBMS can split data ranges across workers. Each worker reads a slice and executes parallelizable steps such as filtering or projection.

If data spans multiple partitions, the DBMS can read multiple partitions concurrently. However, partition count does not automatically equal worker count; distribution depends on the optimizer, storage layout, and engine.

### 2.2. Exchange, Repartition, and Gather

A parallel plan typically requires exchanging data between workers:

- **Distribute:** spreads input across workers.
- **Repartition:** redistributes rows by key, commonly so rows with the same join key reach the same worker.
- **Gather:** collects results from multiple workers into one stream.
- **Gather Merge:** merges pre-ordered streams along a key.

Operator names vary by DBMS. SQL Server uses exchange operators; PostgreSQL uses `Gather` and `Gather Merge`; Oracle uses `PX SEND`/`PX RECEIVE` steps.

Data exchange consumes CPU, memory, and synchronization. If large data volumes move between workers or workers are imbalanced, exchange can become the bottleneck. A plan with many workers is not necessarily fast if most time is spent repartitioning or gathering.

### 2.3. Pipelines and Blocking Operators

Some operators pass rows downstream as soon as each row is processed, forming a pipeline. Other operators must read or buffer substantial input before emitting results, such as sorts, hash builds, or certain aggregates.

Blocking operators can consume substantial memory and force workers to wait for one another. If data exceeds granted memory, the operator may spill to temporary storage.

When reading a plan, note which nodes produce large intermediate datasets, which nodes require sorting/hashing, and where data moves between workers.

### 2.4. DOP and Actual Worker Counts

Degree of Parallelism (DOP) describes the parallelism level of a query or operator. DOP 4 usually means a portion of work can be executed by up to roughly four workers, depending on DBMS definitions and how coordinators are counted. Do not assume DOP always equals the total OS threads used.

A plan may request a certain number of workers yet launch only a subset because the worker pool is busy. Therefore, distinguish:

- Planned workers in the plan.
- Workers actually allocated.
- Workers actively running at a point in time.
- What portion of work the coordinator or leader performs.
- Time spent waiting for worker allocation or data exchange.

Launching fewer workers than planned can signal an exhausted worker pool, or reflect intentional runtime adjustment by the DBMS under current execution conditions.

## 3. When Are Parallel Queries Beneficial?

Parallelization is likely to help when:

- The query processes a large volume of data.
- Work can be split into independent units.
- Sufficient CPU cores and workers are available.
- Storage has enough bandwidth and IOPS to serve multiple read streams.
- Memory suffices for hashes, sorts, and parallel operators.
- Startup and data-exchange overhead is small relative to the parallelized work.
- Data slices are reasonably balanced in volume.

For example, scanning and aggregating hundreds of millions of rows for a report often benefits from parallelism. Conversely, looking up one order by primary key is already very fast; spawning multiple workers can cost more than the work itself.

### 3.1. Small Queries Can Become Slower in Parallel

Parallel execution incurs overhead: allocating workers, initializing contexts, exchanging data, and merging results. For small queries, this overhead can exceed serial scan or computation time.

An OLTP query with a highly selective predicate returning a few rows typically fits an index seek with one worker. Forcing high DOP can increase CPU consumption without improving latency.

### 3.2. Limits Imposed by Serial Portions

Not every part of a query can run in parallel. Certain steps must run on the coordinator or execute sequentially. If most time is spent in a serial step, adding workers will not yield proportionate gains.

Amdahl's Law offers an intuitive model: if the serial fraction of work is `s`, maximum speedup with `P` workers is roughly bounded by:

~~~text
speedup <= 1 / (s + (1 - s) / P)
~~~

The formula omits overhead, I/O contention, skew, and scheduler effects; real gains are typically lower. The core takeaway is that the larger the serial portion, the smaller the return from adding workers.

### 3.3. Parallelism Does Not Fix a Bad Plan

If the optimizer misestimates cardinality, picks a poor join order, or scans too many rows due to missing predicates, raising DOP may only make multiple workers perform redundant work slightly faster. Fix root causes—statistics, indexes, predicates, or query shape—before increasing parallelism.

## 4. CPU Contention and Oversubscription

### 4.1. CPU Utilization and Runnable Queues

When total runnable threads exceed available CPU cores, the scheduler must time-slice CPUs. Threads wait in the runnable queue, context switching rises, and each query takes longer to finish.

High CPU utilization is not automatically bad if throughput keeps rising and latency meets SLAs. Saturation typically appears as sustained near-100% CPU, growing runnable queues, flat throughput, and worsening p95/p99.

### 4.2. Oversubscription from DOP and Concurrency

Suppose a server has 16 logical CPUs. If 10 queries simultaneously request DOP 8, theoretical worker demand can reach 80 workers, excluding sessions and background processes. The DBMS may cap or queue them, yet the workload risks oversubscription.

A reporting query with DOP 8 may run faster alone, yet when many reports run concurrently, all may slow down as CPU is sliced thinner and memory grants climb.

### 4.3. Worker Pools and Parallel Worker Starvation

DBMSs typically cap parallel workers to protect resources. When the worker pool is depleted, queries may wait or execute with fewer workers than planned. Some engines fall back to serial execution or downgrade DOP; behavior depends on the engine.

Monitor:
- Active workers vs. maximum workers.
- Worker wait time.
- Queries requesting high DOP.
- Number of concurrent parallel queries.
- CPU queues and throughput.

Raising the worker limit can worsen things if CPU is already saturated. Inspect CPU, memory, and I/O bottlenecks before raising caps.

### 4.4. Logical CPUs, Physical Cores, and Container Limits

Logical CPUs do not always equal full physical cores. Hyper-Threading/SMT shares parts of core execution resources. VMs can expose vCPUs while suffering host oversubscription; containers can be constrained by CPU quotas or `cpuset`.

When benchmarking, record the CPU actually allocated to DBMS processes, not just the CPU count visible to the OS. If a container has a quota equal to 4 cores while the DBMS sees 32 CPUs, configuring parallelism from 32 can trigger oversubscription.

### 4.5. NUMA and Memory Access

NUMA servers have multiple CPU nodes with local RAM regions. Accessing memory on another node can differ in latency and bandwidth. Parallel workers spread across nodes can trigger remote memory access or imbalance if memory placement is mismatched.

Do not tune NUMA on guesswork alone. Check machine architecture, per-node CPU utilization, memory locality, and DBMS/OS documentation.

## 5. Memory Contention and Memory Grants

### 5.1. Why Do Queries Need Memory?

Sorts, hash joins, hash aggregates, window functions, and other operators need memory to hold intermediate data. The DBMS may estimate demand and allocate a memory grant prior to execution or draw from configured memory pools.

A parallel query may need memory across multiple workers or a shared structure. Allocation mechanics vary by DBMS. When many large queries run concurrently, total memory grants can exceed what the system can serve.

### 5.2. Memory Grant Queues

Some DBMSs queue queries when required memory cannot yet be granted. A query can wait for a memory grant even when CPUs are idle. When reading wait metrics, distinguish memory waits from CPU or storage waits.

In SQL Server, memory grants and `RESOURCE_SEMAPHORE` waits are key indicators. PostgreSQL does not use the same whole-query memory grant model; `work_mem` applies per operation and can multiply across nodes, workers, and sessions. Oracle manages work areas via PGA. Never apply one memory formula across all DBMSs.

### 5.3. Spills to Temporary Storage

If a sort or hash lacks enough memory, the DBMS may write temporary data to disk or temp tablespace. Spills increase I/O and can introduce severe latency.

Signals to inspect:
- Sort spills or sort runs.
- Increasing hash batches.
- Temp bytes read/written.
- Workfile/worktable or temp tablespace usage.
- Actual memory grant vs. demand.
- Worker counts and skew.

Spills can stem from low memory settings, bad estimates, growing data, or excessive concurrency. Raising the memory grant for one query can force other queries to wait. Evaluate the full workload.

### 5.4. Contention Between Buffer Cache and Query Memory

The buffer cache holds recently accessed data/index pages; query memory holds intermediate structures for sorts/hashes. Both share physical RAM. If reporting queries consume large amounts of memory, effective cache space may shrink or overall memory pressure may spike.

Do not look solely at free RAM. Track cache hits/reads, page evictions, memory pressure, process working set, and temp I/O simultaneously.

### 5.5. PostgreSQL `work_mem` and Multiplication Effects

In PostgreSQL, `work_mem` is the base limit per sort/hash operation before spilling—not a maximum budget for an entire session. A single query with multiple sort/hash nodes and multiple parallel workers can consume `work_mem` many times over. Concurrent sessions multiply that usage further.

Consequently, raising `work_mem` globally risks memory exhaustion under high concurrency. Consider adjusting it at session/transaction scope where appropriate and benchmarking concurrent queries.

## 6. I/O Contention and Storage Bandwidth

### 6.1. More Workers Do Not Make Storage Infinitely Faster

Parallel scans increase concurrent read requests. If storage has spare bandwidth, read throughput can rise. Once IOPS, bandwidth, or queue depth limits are reached, extra workers only lengthen queues and raise latency.

One query might speed up in isolation while slowing other queries down by consuming storage bandwidth. Inspect throughput and latency at the device/volume level, not just query duration.

### 6.2. Sequential I/O and Random I/O

Large sequential scans leverage read-ahead and bandwidth. Random index lookups generate scattered small I/Os. Parallelism changes request concurrency without turning random I/O into sequential I/O.

If storage latency is high, inspect access patterns, buffer caches, index selectivity, and read-ahead behavior. A parallel scan on a large table can saturate storage faster; an index lookup can cut bytes read while driving high IOPS.

### 6.3. Queue Depth

Queue depth is the number of I/O requests waiting or in flight. Higher queue depth can utilize storage capable of handling concurrent requests, yet past the optimal point latency rises.

Measure IOPS, throughput, average/p95 latency, and queue depth together. Do not optimize around a single metric such as peak IOPS.

### 6.4. Buffer Cache and Cache Pollution

A query scanning a massive table can evict hot OLTP pages from cache, depending on the DBMS's caching mechanism. After the report finishes, point lookups may incur more storage reads.

Monitor buffer/cache hits, physical reads, and latencies of other query fingerprints during large scans. Resource governance, DOP caps, partition pruning, or reporting replicas can mitigate the impact.

## 7. Temporary Storage and Intermediate Workspace

### 7.1. When Is Temp Space Used?

DBMSs may use temporary storage for:
- Sorts exceeding memory.
- Hash join or hash aggregate spills.
- Materialized intermediate results.
- Temporary tables and worktables.
- Certain index builds, online maintenance, or query plan operations.

Naming and structure vary: PostgreSQL uses temporary files/tablespaces; SQL Server has `tempdb`; Oracle has temporary tablespaces; MySQL has internal temporary tables and engine/operator-specific spill mechanisms.

### 7.2. Temp Storage Contention

Multiple spilling queries can contend on the same temp volume. This raises I/O latency, slows sorts/hashes, and creates a feedback loop: queries run longer, hold memory/workers longer, and force other queries to queue.

Measure temp bytes, temp file counts, spill counts, latency, and free space. Filling temp disk can fail queries; high temp I/O can slow the whole workload.

### 7.3. Ways to Reduce Temp I/O

You can shrink intermediate data by:
- Filtering early and projecting only needed columns across the plan.
- Choosing appropriate join orders and indexes.
- Updating statistics so memory/plan estimates are accurate.
- Reducing rows needing sorting or aggregation.
- Avoiding unnecessary materialization of large results.
- Tuning memory within overall system budgets.
- Capping concurrency of heavy reporting queries.

Expanding temp storage capacity prevents out-of-space errors but does not eliminate spill cost. Find what generates temporary data.

## 8. Data Skew and Worker Imbalance

### 8.1. What Is Skew?

Data skew happens when data is unevenly distributed across keys or partitions. For instance, one tenant accounts for 70% of orders while thousands of other tenants split the rest. If the DBMS partitions work by `tenant_id`, one worker may receive most of the data while other workers finish early.

Parallel query duration is gated by the slowest worker and final aggregation step. Thus, having many workers does not guarantee balanced work.

### 8.2. Skew in Hash Joins and Repartitioning

If repartitioning on a key with one dominant value, one worker or partition can receive most rows. That worker's hash table grows huge and may spill, while other workers sit nearly idle.

Inspect per-worker rows, hash batches, memory, spills, and branch completion times if the DBMS reports them. Compare key distributions using statistics or targeted diagnostic queries.

### 8.3. Skew in Partition Scans

Partitions of vastly different sizes, or predicates selecting a few huge partitions, can unbalance workers. Partition pruning skips unneeded regions without guaranteeing the remaining data splits evenly.

Design partition keys around access patterns and data growth rates. Avoid keys with very few distinct values or heavy skew if workloads need parallel partitioning on that key.

### 8.4. Handling Skew

Depending on the cause, you can:
- Choose a more balanced partition or distribution key.
- Apply dedicated handling for hot keys.
- Split oversized data groups if business semantics allow.
- Improve statistics and cardinality estimates.
- Avoid repartitioning on a key dominated by one value.
- Reduce columns/rows passed through exchanges.
- Accept a lower DOP if imbalance overhead is high.

Never apply salting or alter keys purely for balance if doing so complicates semantics, uniqueness, or consistency.

## 9. Lock Contention, Latches, and Internal Synchronization

### 9.1. Lock Contention

Locks protect consistency when transactions read/write data according to isolation levels and DBMS mechanisms. If multiple transactions update the same row, key range, or related resource simultaneously, they may wait on each other.

For example, every request updating a single purchase counter row:

~~~sql
UPDATE product_counters
SET purchase_count = purchase_count + 1
WHERE product_id = 101;
~~~

If one product is very popular, that counter row becomes a hot row. Adding workers or concurrency will not speed up updates to the exact same row; it may only inflate lock waits.

### 9.2. Latch and Mutex Contention

Latches/mutexes are internal synchronization primitives protecting in-memory structures or metadata. They differ from transaction locks, which protect logical data and transaction isolation.

Contention can arise on:
- Buffer/page structures.
- B-tree index pages or hot insertion points.
- Lock managers or metadata.
- Temp space allocation structures.
- Shared memory queues.

Specific wait names vary by DBMS. Distinguish lock waits from latch/mutex waits because their remedies differ.

### 9.3. Hot Pages and Index Contention

Many transactions inserting monotonically increasing keys can target the rightmost leaf page of a B-tree. Depending on the engine and index design, this can cause page latch contention or page splits. Indexes with randomly distributed keys can ease hot-spot contention while increasing random I/O and fragmentation.

Evaluate via DBMS metrics, insert rates, wait events, page splits, and key structure. Do not change fill factors or key designs based on guesswork alone.

### 9.4. Deadlocks and Lock Escalation

Deadlocks occur when transactions hold resources and wait on each other in a cycle. The DBMS typically detects and aborts one transaction to break the cycle. Lock escalation is a mechanism some DBMSs use to replace many fine-grained locks with a coarser lock when thresholds or lock memory pressures are crossed.

Intra-query parallelism does not equate to deadlocks; deadlocks typically stem from access ordering and cross-transaction interactions. Inspect deadlock graphs, update ordering, transaction durations, and supporting indexes.

### 9.5. Separating Resource Contention from Business Blocking

A session can wait on a lock because another transaction holds the data while CPU and storage sit idle. Another session may wait on CPU with no locks involved. Never label every wait "slow database" and raise DOP.

Classify waits by CPU, I/O, memory, workers, locks, latches, network, and client. Then correlate with query plans and transaction context to find root causes.

## 10. Queueing: Why Adding Load Makes Latency Spike Quickly

As resources near saturation, a query waits longer before receiving CPU, worker, memory, or I/O service. Response time equals execution time plus wait time.

A system may see throughput rise as concurrency increases from 1 to 8. Yet as concurrency continues rising, throughput can plateau while latency climbs sharply due to queueing.

Little's Law describes the fundamental steady-state relationship:

~~~text
Average requests in system
  = Average throughput × Average residence time
~~~

This is a general queueing relationship, not a formula to directly compute optimal DOP. It illustrates that if throughput stops rising while wait time grows, in-flight requests inside the system accumulate.

Measure:
- Active sessions and queued sessions.
- Throughput by transaction/query type.
- p50/p95/p99 latency.
- CPU runnable queues.
- Worker waits and memory grant waits.
- I/O queue depth.
- Lock/latch waits.
- Application connection pool waits.

An oversized connection pool can push too many requests into the DBMS at once, increasing queueing without increasing throughput. Admission control in the application or DBMS keeps concurrency in the region where the system operates efficiently.

## 11. Reading Parallel Execution Plans and Metrics

### 11.1. What to Look For in Plans

When inspecting an actual plan, check:

- Is there a parallel scan?
- What are planned DOP and actual workers?
- Is work divided by partition, range, or hash key?
- Are there exchange/repartition/gather operators?
- Are rows per worker balanced?
- Are there large sort/hash aggregates or hash joins?
- Are there spills, temp I/O, or memory grant waits?
- Does a serial node account for most of the time?
- Are estimated rows close to actual rows?

### 11.2. Actual Plan Matters More Than the "Parallel" Label

A plan labeled `Parallel` does not prove efficiency. Compare:
- Elapsed time.
- Total CPU time.
- Logical/buffer reads and physical reads.
- Worker utilization.
- Rows processed.
- Exchange bytes.
- Temp I/O.
- Wait time and queueing.

A query with lower elapsed time but much higher CPU time consumes more system resources. If only one report runs, that may be acceptable; if many OLTP requests run concurrently, overall impact may be negative.

### 11.3. PostgreSQL

PostgreSQL can use `Parallel Seq Scan`, `Parallel Bitmap Heap Scan`, `Parallel Hash Join`, and `Parallel Aggregate` depending on version, plan, and conditions. `Gather` collects results from workers; `Gather Merge` merges sorted streams.

You can run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT region_id, SUM(total_amount)
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY region_id;
~~~

Check `Workers Planned`, `Workers Launched`, actual rows, loops, buffers, sort methods, temp blocks, and timings. PostgreSQL enforces instance-wide and per-query parallel worker limits. `work_mem` can be allocated by multiple operators and workers, so assess total memory as concurrency grows.

`EXPLAIN ANALYZE` actually executes the query and generates load; run heavy queries only in appropriate environments. Tune parallel cost and worker settings according to version and benchmarks.

### 11.4. SQL Server

SQL Server can use parallel scans, parallel joins, exchange operators, and parallel aggregates. Actual Execution Plans display DOP, actual rows per thread, exchanges, memory grants, and spill warnings. Queries may be constrained by `MAXDOP`, `cost threshold for parallelism`, Resource Governor, or worker limits.

Inspect wait statistics such as `CXPACKET`/`CXCONSUMER` on applicable versions, but do not assume these waits are always errors—they appear normally in parallel plans. Focus on worker imbalance, wait times, CPU, and elapsed time. Check memory grants and `tempdb` when sorts/hashes spill.

### 11.5. Oracle

Oracle Parallel Execution divides work among parallel execution servers. Plans can show `PX SEND`/`PX RECEIVE` and data distribution methods such as hash or broadcast. DOP, parallel server pools, PGA, and `TEMP` tablespace affect performance.

Check actual DOP, PX server counts, data distribution, skew, temp usage, and wait events. A high-DOP query can tie up many parallel servers and force other queries to wait.

### 11.6. MySQL

Do not assume every MySQL `SELECT` uses general intra-query parallelism like engines with parallel query support. MySQL/InnoDB achieves concurrency across connections, and specific operations can use multiple threads, yet query-level parallel execution scope depends on version, engine, and feature. Check documentation for your exact version and inspect actual plans/metrics instead of applying generic DOP settings from another DBMS.

Even when a `SELECT` executes primarily on a single execution thread, concurrent queries still contend for CPU, buffer pool, I/O, locks, and temporary tables.

## 12. Proper Benchmarking: Single Queries and Concurrent Workloads

### 12.1. Measure Individual Queries

Run queries at low concurrency to understand processing time with minimal contention. Compare different DOP values if the DBMS supports it. Record elapsed time, CPU time, logical/physical reads, memory, temp I/O, and worker counts.

Do not measure just once. Cache states, background tasks, and parameter values cause variance. Run multiple iterations under identical conditions.

### 12.2. Measure Mixed Workloads

Build a production-like workload covering query classes:
- Point lookups and short OLTP API calls.
- Range scans and list queries.
- Reporting JOINs/aggregates.
- INSERT/UPDATE/DELETE operations.
- Batch jobs and maintenance tasks if they run concurrently in production.

Keep query ratios, data, parameters, and transaction mix representative. Test across multiple concurrency levels to locate throughput saturation.

### 12.3. Measure Percentiles and Throughput

Record:
- Total throughput and per-query-group throughput.
- p50, p95, and p99 latency.
- CPU utilization and runnable queues.
- Memory usage, grant waits, and spills.
- IOPS, throughput, storage latency, and queue depth.
- Temp bytes and temp file activity.
- Lock/latch waits, deadlocks, and retries.
- Worker pool usage and connection pool waits.

Mean latency alone is insufficient to evaluate user experience. Some queries can stall severely waiting on memory grants or worker pools while the mean still looks acceptable.

### 12.4. Warm-Up and Cache State

Distinguish cold-cache, warm-cache, and mixed-cache runs. Never compare a cold run on one configuration with a warm run on another. If production working sets exceed RAM, benchmarks using a tiny subset will overestimate cache effectiveness.

Never clear production caches merely to run measurements. Use a test environment or safe replay methods.

### 12.5. Controlled Concurrency Ramp-Up

Step client counts up incrementally—such as 1, 4, 8, 16, 32 where resources fit. At each step, run long enough to observe steady state and record throughput, latency, queues, and waits.

The sweet spot usually lies before throughput flattens and p95/p99 climbs rapidly. Never choose concurrency solely based on peak CPU utilization.

## 13. Workflow for Investigating Resource Contention

### Step 1: Identify Symptoms

Pinpoint which queries are slow, which users are impacted, and when it happens. Compare p95/p99 against baselines rather than looking solely at aggregate CPU.

### Step 2: Classify Waits

Group wait time by category:
- CPU/runnable queue.
- Worker availability.
- Memory grants or memory pressure.
- Data I/O and log I/O.
- Temporary I/O.
- Lock/latch/mutex.
- Network/client consumption.

### Step 3: Match Waits to Execution Plans

Inspect query plans, actual rows, loops, DOP, exchanges, memory grants, spills, and rows per worker. Find which nodes produce heavy intermediate data or consume large resources.

### Step 4: Inspect Concurrent Workloads

Identify which queries run simultaneously and share resources. A large reporting scan can raise cache misses; a batch sort can saturate `tempdb`; many transactions updating a hot row can trigger lock contention.

### Step 5: Form a Measurable Hypothesis

Examples:
- High DOP causes CPU oversubscription.
- Hash join spills due to low memory grant or bad cardinality.
- Parallel repartitioning is imbalanced due to a hot key.
- Storage queues grow due to multiple parallel scans.
- A counter row causes lock contention.
- Worker pool exhausts because multiple reports run concurrently.

### Step 6: Test One Change

Try lowering DOP, capping concurrency, improving indexes/filters, updating statistics, trimming intermediate columns, isolating reporting workloads, or tuning memory within bounds. Change one variable at a time when isolating causality.

### Step 7: Re-Benchmark the Whole Workload

Verify the target query improves without regressing other queries. Measure throughput, p95/p99, CPU, memory, I/O, waits, and errors.

### Step 8: Monitor Post-Deployment

Observe peak hours, batch windows, and checkpoint/maintenance cycles. Retain pre-change configs and a rollback plan.

## 14. Measures to Reduce Contention

### 14.1. Set Reasonable DOP Caps

Do not grant high DOP to every query. Use instance settings or query-level hints where supported. Small queries rarely need parallelism; large analytical queries can receive higher DOP inside appropriate windows or resource groups.

Evaluate DOP using mixed-workload throughput and tail latency, not just one report's elapsed time.

### 14.2. Admission Control and Resource Governance

Cap how many heavy queries can run concurrently. Use workload groups, resource pools, query queues, or application-layer throttling. The objective is keeping one query group from starving CPU, memory grants, workers, or I/O.

Set thresholds from capacity tests and SLAs. Overly tight caps create long queues; overly loose caps fail to prevent saturation.

### 14.3. Separate OLTP and Reporting Workloads

If heavy reporting scans disrupt OLTP, consider:
- Read replicas or reporting databases.
- ETL/ELT to an analytical store.
- Materialized views or summary tables.
- Scheduling batches off-peak.
- Dedicated resource groups for reporting.

Replicas can lag; if business logic requires the freshest data, evaluate consistency and replication delay. Workload separation also carries infrastructure and operational costs.

### 14.4. Reduce Data Volume Processed

Early filtering, projecting only required columns, partition pruning, and proper indexing shrink scans, exchanges, and memory usage. For JOINs, check cardinality and eliminate unintended fan-outs. For sorts, sort only the required row subset if semantics permit.

### 14.5. Handle Hot Keys and Hot Rows

If a single key or row is hit by many transactions, you can:
- Reduce updates to the same counter via batching.
- Use sharded counters and aggregate periodically.
- Shorten transactions and hold locks for less time.
- Order resource access consistently to reduce deadlocks.
- Review index keys and partitioning.

Sharded counters add read/aggregation cost and must preserve update accuracy. Use them only when metrics prove hot rows are the bottleneck.

### 14.6. Manage Memory and Temp Usage

Improve statistics, query shape, and indexes to cut hash/sort spills. Budget memory by workload, monitor temp capacity, and avoid raising `work_mem` or grants globally without accounting for concurrency.

### 14.7. Ensure Sufficient Storage Capacity

If I/O is the bottleneck, measure storage latency, IOPS, throughput, and queue depth. You may need to separate data/log/temp volumes, switch storage classes, or cap parallel scans. Separating volumes only helps if they actually use independent backend resources or reduce contention.

## 15. Example: Parallel Reports Slowing Down an API

Suppose a system has 16 logical CPUs and 64 GB RAM. An order-lookup API normally has a p95 of 40 ms. A revenue dashboard runs a large scan with DOP 8. When several users open the dashboard together, API p95 jumps to 350 ms.

Investigate along these lines:

1. Compare CPU utilization, runnable queues, and throughput before/during dashboard runs.
2. Check requested vs. actual parallel workers.
3. Check whether the dashboard experiences hash aggregate or sort spills.
4. Measure storage read throughput, latency, and queue depth.
5. Inspect API buffer cache hits over the same window.
6. Check whether the dashboard generates heavy temp I/O or hogs memory grants.
7. Inspect the query plan and rows scanned.
8. Try lowering dashboard DOP or capping concurrent dashboards.
9. Try routing the dashboard to a reporting replica if replication lag is acceptable.
10. Re-benchmark both dashboard and API under identical load.

If lowering DOP makes the dashboard slightly slower while bringing API p95 back near baseline and raising total throughput, that is likely the better configuration. If CPU still has headroom while temp I/O is saturated, focus on spills and storage rather than simply reducing workers.

## 16. Common Misconceptions

**Higher DOP always makes queries faster.** Overhead, serial steps, CPU contention, and I/O saturation can slow queries down.

**100% CPU utilization is always a good target.** High CPU may be fine if throughput rises and latency meets SLAs; if queues and p99 climb, the system may be saturated.

**One faster query proves a better configuration.** You must measure concurrent queries and the impact on remaining workloads.

**Planned workers equal actual workers.** Worker pools may grant fewer; check actual workers launched.

**Parallel queries only contend for CPU.** They also consume memory, I/O, temp storage, buffer cache, and worker pools.

**Increasing memory always eliminates spills.** Large memory for one query can force other queries to wait or strain RAM.

**Wait events are root causes.** Waits only show what sessions are waiting on; combine them with plans, metrics, and workloads.

**All DBMSs support parallel SELECT the same way.** Parallel mechanics and scope differ across products, engines, and versions.

**Separating data, log, and temp volumes always speeds things up.** If they share backend storage or the bottleneck is CPU/memory, splitting volumes may not help.

**Enlarging the connection pool increases throughput.** Too many connections can inflate DBMS queueing and contention without increasing throughput.

## 17. Checklist for Evaluating Parallelism and Resource Contention

- [ ] Distinguished intra-query parallelism from concurrent queries?
- [ ] Recorded planned DOP and actual worker counts?
- [ ] Inspected exchanges, repartitions, gathers, and rows per worker?
- [ ] Measured CPU utilization, runnable queues, and context switching?
- [ ] Verified actual CPU quota/vCPU granted to the DBMS?
- [ ] Inspected worker pool usage and worker waits?
- [ ] Measured memory grants, memory pressure, and grant waits?
- [ ] Checked sort/hash spills and temporary I/O?
- [ ] Measured buffer cache hits, physical reads, and cache evictions?
- [ ] Measured storage IOPS, throughput, latency, and queue depth?
- [ ] Checked data skew and worker imbalance?
- [ ] Distinguished lock contention from latch/mutex contention?
- [ ] Identified hot rows, hot keys, or index page contention?
- [ ] Benchmarked mixed workloads across multiple concurrency levels?
- [ ] Compared throughput and p50/p95/p99 before/after?
- [ ] Verified other queries did not regress?
- [ ] Evaluated DOP caps, admission control, or workload separation?
- [ ] Saved baselines and a rollback plan?

## Conclusion

Intra-query parallelism distributes heavy work across multiple workers; concurrency allows independent queries to share system resources. Both can raise throughput when headroom exists, yet both can cause CPU oversubscription, worker starvation, memory grant queues, hash/sort spills, I/O saturation, cache pollution, temp contention, and lock/latch waits.

Optimal DOP depends on post-filter input size, parallelizability, serial fractions, skew, memory, storage, and concurrent query counts. Read actual plans to see how work is divided, combine wait metrics with CPU/memory/I/O, and benchmark mixed workloads across concurrency levels. Apply DOP caps, admission control, and workload separation only where metrics confirm the bottleneck. A good outcome increases or preserves throughput with acceptable p95/p99—never speeding up one query by slowing down the rest of the system.
