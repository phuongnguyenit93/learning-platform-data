# Capacity Sizing Based on Measurement and Saturation Points

In the **Storage and Resources** chapter of the **DATABASE_PERFORMANCE** module, capacity sizing (*capacity sizing*) is the process of determining the CPU, memory, storage, I/O, connections, and concurrency needed for a database to serve its workload at committed latency and reliability. Sizing must rely on real workloads, execution plans, data access statistics, and load test results. Reading core counts, RAM sizes, or advertised IOPS from machine specs alone is never enough to know whether a system can serve a workload.

A system typically behaves well at low load yet experiences rapid latency growth as a resource nears its limit. The point where throughput stops scaling proportionally with offered load while queues and latency rise sharply is called the saturation region or *saturation point*. Proper sizing finds the sustainable load region ahead of this point, preserves enough headroom for variance and growth, and identifies which resource will become the next bottleneck when scaling.

## 1. Sizing Around Workloads and SLOs

Before selecting a server shape or cloud service tier, profile the workload to be served. Two databases of identical data size can require vastly different hardware if one performs primary-key lookups while the other runs reports scanning millions of rows.

### 1.1. Workload Characteristics to Collect

- **Throughput:** transactions, queries, or requests per second; distinguish average, peak hours, and bursts.
- **Latency:** p50, p95, p99, and timeouts across key query groups.
- **Read/write mix:** ratio of reads, inserts, updates, deletes, and commits.
- **Query mix:** point lookups, range scans, joins, sorts, aggregates, reports, and batches.
- **Concurrency:** concurrent requests, active connections, workers, and open transactions.
- **Data volume:** row counts, table/index sizes, growth rates, and working sets.
- **Data distribution:** tenant skew, hot/rare values, transaction sizes, and key distributions.
- **Temporal patterns:** hourly, daily, seasonal, campaign, period-end, and batch-window profiles.
- **Operational constraints:** backups, replication, failover, maintenance, retention, and recovery time.

Never rely solely on averages. For instance, an average of 300 transactions/second can hide 10-minute bursts of 1,500 transactions/second. Sizing purely on averages leaves the system overloaded right when the business needs it most.

### 1.2. Define SLOs Before Load Testing

An SLO (*Service Level Objective*) defines the required service level. Examples:

| Indicator | Illustrative Target |
|---|---:|
| Key-based read API | p95 under 100 ms |
| Order-write transaction | p95 under 250 ms |
| Aggregation report | p95 under 5 seconds |
| Overload timeout/error rate | Under 0.1% |
| Peak load to sustain | 1,000 transactions/second |
| Burst duration tolerance | 10 minutes at peak load |

These numbers are examples only. Actual targets must be agreed upon with product owners and operations teams. SLOs must clearly specify measurement methods, time windows, query groups, percentiles, and test conditions. High throughput with p99 violations or rising error rates is not acceptable serving capacity.

### 1.3. Distinguish Average Capacity from Sustainable Capacity

A configuration might handle 1,200 requests/second during a short test yet sustain only 700 requests/second over 30 minutes because write caches fill up, checkpoints trigger, garbage collection runs, logs flush, or thermal throttling kicks in. *Sustainable capacity* is the load a system can maintain over a representative window while still meeting SLOs and accumulating no backlog.

Production sizing should rely on sustainable capacity. Burst capacity can be accounted for separately if the platform provides burst credits, autoscaling, or load-absorbing queues, provided you know how long bursts last and how quickly capacity recovers afterward.

## 2. Saturation Points and Load Curves

As incoming load rises, database throughput generally rises until a resource or coordination component becomes the ceiling. Near saturation, queues build up and latency climbs steeply.

### 2.1. Typical Curve Shape

| Load Region | Throughput | Latency and Queues | Interpretation |
|---|---|---|---|
| Low load | Scales nearly linearly with offered load | Latency fairly flat, short queues | Plenty of headroom |
| Moderate load | Scales nearly linearly with offered load | Latency rises slightly | Resources utilized efficiently |
| Near saturation | Throughput gains taper off | p95/p99 and queues rise clearly | One or more resources nearing limit |
| Post-saturation | Throughput flattens or drops | Latency spikes sharply; timeouts/retries appear | System cannot absorb more load |

Saturation does not necessarily mean 100% CPU. A database can saturate on log flushes, IOPS, memory bandwidth, lock managers, connection pools, networks, or a single hot index page while aggregate CPU remains low.

### 2.2. Identifying the "Knee" of the Curve

The transition from steady latency to rapidly climbing latency is often called the *knee*. Pay close attention to this region when sizing. Avoid operating right on top of the knee, since minor swings in workload, data, or background tasks can push the system into saturation.

Example step-load test:

| Offered Load (txn/s) | Completed Throughput (txn/s) | p95 (ms) | Average Wait Queue |
|---:|---:|---:|---:|
| 200 | 199 | 45 | 2 |
| 400 | 398 | 52 | 4 |
| 600 | 596 | 68 | 8 |
| 800 | 780 | 115 | 28 |
| 1,000 | 820 | 310 | 95 |
| 1,200 | 825 | 780 | 210 |

In this example, throughput barely grows past 800–1,000 txn/s while p95 and queues surge. If the SLO demands p95 under 150 ms, this configuration only meets targets below the knee. Never claim 825 txn/s as capacity merely because it was the highest observed throughput.

### 2.3. Using Little's Law to Understand Queues

Little's Law describes the relationship between requests in the system, throughput, and residence time:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests in the system or queue under consideration.
- \(\lambda\) is the average completion throughput per unit time.
- \(W\) is the average time a request spends in that system.

For example, if a system completes 500 transactions/second and each transaction spends an average of 0.1 seconds in a processing layer, roughly 50 transactions reside in that layer on average. As wait time rises, in-flight requests accumulate if throughput holds steady.

Little's Law does not directly compute maximum capacity. It explains why queues swell as latency climbs and serves as a consistency check on measured metrics.

## 3. Measuring CPU Resources

CPU is critical, yet never inspect only aggregate utilization percentage. A database can be bottlenecked by a single core, a latch, a query plan, or a worker pool while overall CPU remains low.

### 3.1. Metrics to Monitor

- Total and per-core CPU utilization.
- Run queue or runnable threads waiting for CPU.
- CPU time by query, transaction, and database process.
- Context switches, interrupts, and system CPU.
- Active workers, waiting workers, and parallel queries.
- Ratio of CPU time to elapsed time per query.
- Wait events tied to CPU schedulers, spinlocks, latches, or worker exhaustion.

High CPU alongside long run queues and rising latency typically indicates insufficient compute capacity or queries doing excessive work. Low CPU with slow queries points to waiting on I/O, locks, log flushes, networks, or pools.

### 3.2. Finding CPU-Consuming Queries

Rank top queries by total CPU, average CPU, execution count, and CPU per call. A query executing 100,000 times at 5 ms CPU per call can matter far more than a one-off report burning 2 seconds.

Inspect execution plans for:

- Scanning too many rows or reading unneeded columns.
- Suboptimal join orders or join algorithms.
- Heavy sorts/hashes and CPU-expensive aggregates.
- Functions or expressions evaluated repeatedly across many rows.
- Bad cardinality estimates producing poor plans.
- Parallelism creating overhead or worker contention.

Before adding vCPUs, determine whether CPU is spent on useful work or wasted work. Query tuning often unlocks capacity more effectively than upgrading hardware.

### 3.3. Core Counts and Scaling Limits

Adding cores only helps when workloads have enough parallelism and do not hit serial bottlenecks such as locks, log flushes, hot rows, or single-threaded queries. Some database operations scale well across cores; others hit diminishing returns due to contention, memory bandwidth, or scheduler overhead.

Benchmark increasing core counts to find marginal efficiency. If scaling from 8 to 16 vCPUs boosts throughput by only 10% while nearly doubling cost, look for another bottleneck before scaling up further.

## 4. Memory Sizing

Memory holds the working set, index pages, plan caches, sort/hash workspaces, and internal structures. Too little memory raises cache misses, storage reads, and spills; giving too much memory to the database can starve the OS, agents, backups, or containers.

### 4.1. Working Set

The working set is the subset of data and indexes accessed frequently over a given window. Total database size can be many times larger than RAM and still run well if the working set is compact and access exhibits locality. Conversely, even a table smaller than RAM can suffer cache misses if queries scatter randomly across wide datasets and tenants contend for cache.

To estimate needed memory, measure:

- Data and index working set size.
- Buffer pool/cache hits and physical reads.
- Page eviction rates and cache churn.
- Memory grants for sorts/hashes and spill rates.
- Memory for connections, workers, plan caches, and background tasks.
- Memory needed by the OS, filesystem caches, backup agents, and sidecars.

Do not chase a 100% buffer cache hit ratio at all costs. A system with a high hit ratio can still scan excessive pages and burn CPU; aggregate hit ratios can also mask one hot query missing cache constantly.

### 4.2. Memory Pressure and Paging

When the OS runs low on RAM, paging/swapping introduces slow, unpredictable I/O. The database may see reduced memory grants, cache evictions, or allocation failures. Monitor available memory, swap-in/swap-out, major page faults, memory pressure signals, and OOM events.

If the database runs in a container or VM, check both cgroup/VM caps and host RAM. A container can be OOM killed even while the physical host still has free RAM if the container limit is low.

### 4.3. Sorts, Hashes, and Spills

Large queries need memory for sorts, hash joins, hash aggregates, and window functions. When memory grants or workspaces fall short, the engine spills intermediate data to temp storage. Spills raise I/O and latency, sometimes turning a CPU-bound query into an I/O-bound one.

Check plans and metrics for spills, requested/granted/used memory grants, temp file I/O, and actual row counts. Adding memory can help, yet if the root cause is bad cardinality estimates or bloated intermediate sets, fix statistics and SQL first.

### 4.4. Avoiding Memory Overcommit

Some memory settings apply per connection or per operation. Multiplying the per-connection maximum by `max_connections` can far exceed physical RAM. Not every operation hits its maximum at the exact same instant, yet sizing must account for high-concurrency peaks.

Distinguish global/cache memory from per-session/per-query memory. Capping connection pools, workers, and parallel queries can be just as critical as adding RAM.

## 5. Storage and I/O Sizing

Disk capacity, IOPS, throughput, and latency are distinct limits. A volume with plenty of terabytes yet insufficient IOPS still slows the database down. A volume with high IOPS yet low throughput struggles with large scans.

### 5.1. Separating I/O Types

Classify I/O by component:

- Data files: random reads/writes, scans, and page flushes.
- Transaction log/WAL/redo: sequential writes, commit flushes, and checkpoints.
- Temp/sort/hash spills: transient I/O when workspaces fall short.
- Backup/restore: large-volume sequential reads/writes.
- Replication/CDC: reading logs, shipping, and applying downstream writes.
- Maintenance: vacuum, purge, index rebuilds, compaction, and stats collection.

Sharing one volume across everything lets scans or backups inflate log flush latency. Separating volumes only helps if they receive genuinely independent backend resources; two mount points on one shared pool do not isolate I/O.

### 5.2. IOPS and Throughput

IOPS measures requests per second; throughput measures bytes per second. Approximate relationship:

\[
Throughput = IOPS \times Average\ I/O\ Size
\]

For example, 20,000 IOPS at an average request size of 16 KiB equals roughly 312.5 MiB/s. If the workload uses 4 KiB requests, the same IOPS equals only about 78.1 MiB/s.

When sizing, take block sizes and read/write mixes from the actual workload. Never compare a drive's 4 KiB random-read spec against a database writing 64 KiB sequentially and assume the drive has plenty of headroom.

### 5.3. Latency and Queue Depth

Monitor p50/p95/p99 I/O latency, queue length, await, and device utilization. Rising latency alongside growing queues signals saturation at storage or an upstream layer.

If IOPS is low while latency is high, causes can include serialized requests, host/controller queues, network storage latency, or abnormal device latency. If IOPS hits provisioned caps and queues climb, add capacity or cut I/O demand.

### 5.4. Capacity and Growth

Capacity sizing must include:

- Current data and indexes.
- Daily/monthly data growth.
- Transaction logs, WAL/redo, and archived logs.
- Temp space, undo/version stores, and staging.
- Local backups, snapshots, or recovery space if sharing the pool.
- Free room for index rebuilds, vacuum/compaction, and migrations.
- Headroom for unexpected growth bursts and expansion lead time.

Do not project only table size. Indexes, logs, temp, and copies consume substantial space. Track growth rates per file category and project when alert thresholds will be crossed.

## 6. Log Sizing and Commit Capacity

In OLTP workloads, the transaction log often becomes a bottleneck before data volumes do. Every commit must ensure log records are flushed per durability policy. If log storage has high latency, commit latency rises even if data page reads are fast.

Metrics to measure:

- Log bytes/second and log generation rate.
- Log flushes/second, flush latency, and p95/p99.
- Transactions per flush / group commit ratio.
- Log file growth, checkpoints, and archive backlogs.
- Replication/standby lag and log apply times.
- Log space needed for large transactions and backup/truncation windows.

Never weaken durability to chase higher throughput when business rules require durable commits. Instead, optimize transaction sizes, batching, group commit, log storage, and redundant writes. When sizing, test sustained log throughput under peak load rather than relying solely on data-file write speeds.

## 7. Connections, Workers, and Concurrency

Adding connections does not equate to adding throughput. Each connection consumes memory, backend processes/threads, and scheduler resources. Too many concurrently active connections increase context switching, lock contention, memory pressure, and queueing.

### 7.1. Connection Pools

Applications typically use connection pools to reuse connections. Size:

- Max connections per application instance.
- Total connections across all instances.
- Actually active connections vs. requests waiting on the pool.
- Connection hold times and acquire wait times.
- Rates of long-running transactions or idle-in-transaction sessions.

If 20 application instances each allow 100 connections, the database can receive up to 2,000 connections even if the workload needs only a few hundred concurrent transactions. Sum across the entire system, including batch jobs, migrations, monitoring, and admin tools.

### 7.2. Concurrency and Queueing

Capping concurrency can improve total throughput by keeping the database out of saturation. Once resources are busy, sending more requests only lengthens queues and pushes p99 higher. A smaller pool tuned to actual capacity often produces steadier latency.

Place bounds at the appropriate layers:

- API/request admission.
- Application connection pools.
- Worker queues and batch schedulers.
- Database max connections and worker settings.
- Parallel query degree.

Coordinate limits across layers. If application pools are far larger than database capacity, queues shift inside the database where they are harder to control. If pools are too small, applications queue even when the database has headroom. Measure wait times in both pools and the database.

### 7.3. Lock Contention and Hot Keys

A single hot row, counter, or index page can saturate long before CPU, RAM, or storage. Symptoms include lock waits, latch waits, deadlocks, and flat throughput when adding workers. Scaling up cores will not fix this serialization point.

Analyze top locks/waits, long-held transactions, update ordering, and key distribution. Reduce contention via batching, sharded counters, partitioning, shorter transactions, or redesigning update patterns.

## 8. Network and Replication Capacity

Networking can limit applications and databases when traffic volumes are high, payloads are wide, or databases sit across remote links. Track throughput, packet loss, retransmissions, round-trip time, connection setup, and requests per transaction.

Replication also consumes network, CPU, and I/O. The primary may generate logs faster than standbys can apply them, increasing replication lag. When sizing, test peak windows and failover/resync events—not just primary throughput.

Checkpoints to verify:

- Bandwidth and latency between applications, primary, replicas, and backup targets.
- Round trips per query pattern.
- Result-set and payload sizes.
- Log shipping/CDC throughput and apply rates.
- Replication lag, queues, and catch-up time after bursts.
- Standby capacity when promoted to primary.

A read replica does not strictly need identical hardware to the primary if workloads differ, yet it must have enough capacity to absorb added traffic or handle failover within RTO/RPO targets.

## 9. Load-Testing Workflow to Find Saturation Points

Load tests must represent real data, queries, and operational cycles. A test running `SELECT 1` or inserting into an empty table cannot size a production database.

### 9.1. Prepare the Environment and Data

1. Use an isolated environment matching production CPU, memory, storage, network, and database configuration.
2. Load representative data sizes and distributions, including skew, indexes, partitions, and necessary history.
3. Build a realistic query mix: reads, writes, joins, scans, reports, batches, and maintenance.
4. Define SLOs, timeouts, concurrency, duration, and stop criteria.
5. Record resource baselines at idle and normal load.
6. Ensure the load generator itself does not become the bottleneck.

### 9.2. Ramp Load Stepwise

Increase clients or arrival rates in steps, holding each step long enough to observe steady behavior. Example:

| Phase | Target Load | Purpose |
|---|---:|---|
| Warm-up | 10–20% of projected peak | Warm caches and verify system stability |
| Step 1 | 30% peak | Measure low-load region |
| Step 2 | 50% peak | Observe latency and resource growth |
| Step 3 | 70% peak | Identify resources starting to climb rapidly |
| Step 4 | 85% peak | Test near target operating region |
| Step 5 | 100% peak | Verify SLOs at peak load |
| Step 6 | Step past peak | Find knee and saturation limits in test environment |
| Soak | Target load over long duration | Verify sustained behavior, cleanup, and backlogs |

You do not need these exact percentages. Each step must run long enough for queues, caches, checkpoints, purges, and background tasks to show their impact. Abort tests if errors, latency, or resources breach safety thresholds.

### 9.3. Open-Loop vs. Closed-Loop Load

Closed-loop generators issue a new request only after the previous request finishes. When the system slows down, the generator naturally slows down too, potentially masking real overload. Open-loop generators emit requests at a fixed arrival rate; when the system slows, queues grow and overload becomes unmistakable—though you must bound queues and prevent the generator from saturating.

For APIs with independent incoming traffic, open-loop models input pressure more faithfully. Closed-loop helps measure latency by concurrent client count. Understand your generator's model and match it to production traffic patterns.

### 9.4. Steady State and Soak Testing

After warm-up, capture a sufficiently long steady-state window. Extended soak tests expose memory leaks, cache churn, log growth, version-cleanup backlogs, storage GC, and resource exhaustion. Short benchmarks often miss problems that surface only after several hours.

## 10. Identifying Resource Bottlenecks

When throughput stalls or latency climbs steeply, find the resource showing saturation signals and link it to the corresponding queries and waits.

| Symptom | Supporting Metrics | Investigation Direction |
|---|---|---|
| High CPU, long run queue | Per-core CPU, runnable threads, top CPU queries | Query plans, scans, joins, aggregates, parallelism |
| Low CPU yet slow queries | I/O waits, lock waits, log waits, network | Identify which layer is waiting and queues there |
| Rising physical reads, high cache misses | Buffer hits, page read latency, IOPS | Working set, indexes, memory, storage latency |
| Rising p99 I/O and deep queues | Device latency, queue depth, IOPS/throughput limits | Storage backend, burst credits, request sizes, contention |
| Slow commits | Log flush latency, WAL/redo throughput | Log volume, group commit, transaction size, durability path |
| Rising temp I/O | Sort/hash spills, memory grants/`work_mem` | Cardinality, query shape, memory pressure |
| Rising lock waits/deadlocks | Lock graphs, wait events, hot keys | Transaction scope, indexes, update ordering, concurrency |
| Rising connection pool waits | Active/idle/waiting connections | Pool sizing, query duration, admission control |
| Rising replication lag | Log generation/apply rates, network | Standby capacity, network, long-running queries/txns |
| Flat throughput with low CPU | Hot pages, single worker, locks/latches, serial operators | Serialization points, skew, and parallelism limits |

### 10.1. Bottlenecks Can Shift

After adding RAM, cache misses drop and storage stops being the limit; CPU may become the next bottleneck. After adding indexes, queries read fewer pages yet write throughput drops due to index maintenance. After adding workers, lock contention may climb.

Therefore, re-measure the entire workload after every change. Never assume fixing one bottleneck increases capacity linearly with added resources.

### 10.2. Distinguish Saturation from Query Design Flaws

A full-table scan can keep storage busy while the real root cause is a predicate failing to use an index or a report reading far too much data. A join with bad cardinality estimates can burn unnecessary CPU and memory. Simply adding IOPS or vCPUs raises cost without proportional returns.

Before upgrading hardware, verify whether queries read only the needed data, statistics are current, and plans make sense. Eliminating redundant work increases effective capacity across any hardware tier.

## 11. Calculating Headroom and Target Capacity

Never size a system right at its maximum measured throughput. Keep headroom to absorb bursts, data swings, background tasks, failovers, and growth.

### 11.1. From Target Load to Safe Capacity

Suppose load testing shows a configuration meets SLOs sustainably up to 800 transactions/second; from 850 upward, p95 climbs sharply. If projected production peak is 500 transactions/second, peak utilization against sustainable capacity is:

\[
Utilization = \frac{500}{800} = 62.5\%
\]

Corresponding headroom is 37.5% of sustainable capacity. That expresses headroom relative to capacity; expressed relative to demand, the 300 txn/s margin above 500 txn/s represents 60% over projected load. Always state the denominator explicitly when reporting headroom percentages to avoid confusion.

### 11.2. Simple Sizing Growth Formula

If demand is projected to grow annually:

\[
Demand_{future} = Demand_{current} \times (1 + g)^n
\]

Where \(g\) is the growth rate per period and \(n\) is the number of periods. For example, current peak load of 400 txn/s growing 20% per year after two years:

\[
400 \times 1.2^2 = 576\ txn/s
\]

If sustainable capacity is 800 txn/s, projected utilization is 72%. Also verify peak bursts, data growth, and new workloads; transaction growth does not always scale linearly with CPU, memory, or I/O.

### 11.3. Headroom Is Not a Fixed Number

Required headroom depends on:

- Load volatility and growth rate.
- Lead time to scale resources or provision volumes.
- Failover and maintenance impacts.
- Burst capability of cloud volumes/instances.
- SLO strictness and breach costs.
- Workload predictability.

A system with fast autoscaling and resilient queueing needs different headroom than one requiring months of hardware procurement. Base thresholds on response lead time and risk rather than a universal percentage.

## 12. Sizing Each Resource Individually

### 12.1. CPU

Estimate CPU demand from total query CPU time over a window, then validate with benchmarks because concurrency, caching, and parallelism alter efficiency. Track CPU utilization, run queues, and CPU time/query at target load. Pick a configuration meeting SLOs ahead of the knee—even while backups, vacuums, stats collection, or scheduled batches run.

### 12.2. Memory

Size memory from the working set, buffers/caches, sessions/workers, memory grants, temp workspace, and OS allocations. Test under concurrency since multiple sorts/hashes request memory simultaneously. Never give all RAM to the database when the OS and operational agents need their own share.

### 12.3. Storage Capacity

Size capacity from growth rates across data, indexes, logs, temp, undo/version stores, backups, and maintenance workspace. Include room for rebuilds or migrations. Alert ahead of thresholds when volume expansion takes significant lead time.

### 12.4. IOPS and Throughput

Measure read/write IOPS, block sizes, throughput, and p95/p99 latency on representative workloads. Size data, logs, and temp separately if they use distinct storage paths. On cloud platforms, inspect volume limits, instance limits, and burst credits; provisioned IOPS does not guarantee throughput if another layer caps it.

### 12.5. Log Throughput

Measure peak log generation rates, commit flush latency, and archiving/replication throughput. Log volumes must absorb write bursts and large transactions. Log capacity must cover backups, replication lag, long transactions, and recovery.

### 12.6. Connections and Workers

Size pools around concurrency needed at target load—not registered user count. Monitor connection wait times, active transactions, worker queues, and per-session memory. Cap total connections across all application instances.

### 12.7. Network

Measure bytes/second, round-trip times, retransmissions, and throughput across tiers. Account for result sets, replication, backups, and CDC concurrently. If the database sits far from the application, round trips per request may matter more than peak bandwidth.

## 13. Vertical Scaling, Horizontal Scaling, and Scaling Limits

### 13.1. Scale-Up

Scaling up adds CPU, RAM, IOPS, or throughput to a single node. Advantages include minimal application changes and quick relief for resource bottlenecks. Limits include cost, instance ceilings, resize downtime, non-linear scaling, and single-point-of-failure risk without HA.

Scale-up fits when workloads center on one node and the bottleneck is a scalable resource on that node. Before upgrading, check queries, indexes, connections, and locks so you do not pay for hardware that leaves the bottleneck intact.

### 13.2. Read Scale-Out

Read replicas distribute read workloads, though you must account for replication lag, read-after-write consistency, and failover capacity. Never route reads to replicas blindly when operations require fresh data or strict transaction semantics.

### 13.3. Sharding and Partitioning

Sharding splits data and load across multiple nodes. It expands capacity beyond a single node at the cost of distributed transactions, cross-shard joins, unique-key constraints, rebalancing, and operational complexity. Partitioning inside one database aids management and pruning; partitioning alone does not provide horizontal scale-out.

Shard only when evidence proves one node cannot meet requirements after tuning queries, indexes, and resources. Choose shard keys around load distribution; key skew creates hot shards and lowers aggregate capacity.

### 13.4. Verify Failover Capacity

If the primary fails over to a replica, that replica must have enough CPU, memory, storage, and network capacity to take over the workload. If capacity relies on reads spread across multiple replicas, losing one replica can push survivors into saturation.

Test failovers and post-failover load in an appropriate environment. Capacity plans must cover degraded-redundancy scenarios, not just healthy steady state.

## 14. Sizing on Cloud Platforms

Cloud databases and block storage stack multiple quota layers: vCPU, memory, IOPS, throughput, connections, storage size, log rates, networking, and instance caps. Raising one parameter will not add capacity if another layer remains capped.

Factors to verify:

- Whether IOPS/throughput are provisioned per volume or per instance.
- Whether burst credits exist, their accrue/drain rates, and post-depletion behavior.
- Network throughput caps per instance shape.
- Limits on connections, workers, storage growth, and log throughput.
- Resize duration, restarts, or failovers when changing tiers.
- Costs for snapshots, backups, replicas, I/O operations, and added capacity.
- Whether cloud metrics measure at the guest, volume, or backend, and metric reporting delay.

Never infer capability from instance labels or tier names alone. Read current service limits and benchmark your own workload. A volume with high provisioned IOPS on an instance lacking throughput cannot deliver the configured figure.

## 15. Example Capacity Plan

Suppose an order system exhibits these measured characteristics:

- Average load: 250 transactions/second.
- Peak load: 600 transactions/second for 15 minutes.
- Read/write mix: 70/30.
- Data and index growth: 8% per month.
- SLOs: write transaction p95 under 250 ms; read API p95 under 100 ms.
- Tests on current hardware sustain 700 transactions/second before p95 breaches SLO; at 800 transactions/second, log flush latency and p99 climb steeply.

### 15.1. Evaluating Current Configuration

A 600 txn/s peak uses roughly 85.7% of the 700 txn/s sustainable capacity. Capacity headroom is only about 14.3%, which is tight if bursts occur or maintenance overlaps. Do not treat 800 txn/s as usable capacity because SLOs are already breached there.

### 15.2. Finding the Bottleneck Before Upgrading

Suppose measurements show:

- Total CPU around 55% with no long run queues.
- Steady buffer cache hits.
- Low data I/O latency.
- Log flush p99 spiking sharply at 700–800 txn/s.
- Small write transactions with high commit rates.

Evidence points to the log flush path as the bottleneck before CPU or data storage. Options to test include lower-latency log volumes, improved group commit, cutting redundant commits if business logic permits, and tuning batch/transaction sizes. Adding vCPUs or RAM may yield little extra capacity.

### 15.3. Projecting Future Demand

If peak load is projected to grow 20% annually, after two years:

\[
600 \times 1.2^2 = 864\ txn/s
\]

The current configuration cannot serve this within SLOs. The capacity plan must benchmark log-path improvements and/or scale-up, then verify the new sustainable capacity. To preserve 25% capacity headroom, minimum target sustainable capacity by utilization is:

\[
Capacity_{target} \geq \frac{864}{0.75} = 1,152\ txn/s
\]

This is an initial estimate. New capacity must be proven through load testing plus failover, backup, and maintenance checks under realistic workloads.

## 16. Common Pitfalls

- **Sizing from registered users or database size alone:** ignores query mix, concurrency, and working sets.
- **Using average CPU:** misses peaks, run queues, and saturated single cores or workers.
- **Selecting hardware from maximum throughput:** ignores SLOs, p99, queues, and sustainable capacity.
- **Running only short benchmarks:** misses checkpoints, GC, purges, log growth, and thermal throttling.
- **Using overly small test datasets:** creates artificially high cache hits and non-production plans.
- **Adding connections to raise throughput:** often increases contention, memory pressure, and queueing.
- **Treating IOPS as full storage capacity:** ignores block size, throughput, latency, and read/write mix.
- **Ignoring the log volume:** commit latency can bottleneck even when data disks are idle.
- **Giving all RAM to the database:** starves the OS, filesystems, agents, or containers.
- **Scaling up without tuning queries:** extra hardware simply fuels wasted work.
- **Assuming linear scale-out:** networking, coordination, shard skew, and replication add overhead.
- **Skipping failover tests:** standby nodes may lack capacity for full production load.
- **Ignoring provisioning lead time:** cloud or physical capacity may not expand instantaneously when needed.
- **Leaving zero headroom:** minor load swings push the system past the knee.

## 17. Capacity Sizing Checklist

- [ ] Profiled query mix, read/write mix, concurrency, data volume, and peak hours.
- [ ] Defined SLOs for throughput, p95/p99, timeouts, and error rates.
- [ ] Built test datasets matching production size, skew, and indexes.
- [ ] Executed step-load tests and located the knee/saturation region.
- [ ] Executed soak tests to verify sustained capacity.
- [ ] Measured per-core CPU, run queues, top queries, and workers.
- [ ] Measured working set, buffer cache, memory pressure, swap, and spills.
- [ ] Measured storage capacity, IOPS, throughput, block sizes, queues, and p95/p99 latency.
- [ ] Measured log generation, flush latency, checkpoints, and replication lag.
- [ ] Measured connection pool waits, active transactions, lock waits, and hot keys.
- [ ] Verified network, quotas, and limits across all cloud/storage layers.
- [ ] Distinguished query bottlenecks from resource bottlenecks.
- [ ] Budgeted headroom, data growth, peak bursts, and expansion lead times.
- [ ] Verified capacity during maintenance, backups, and failovers.
- [ ] Re-benchmarked after every change and updated the capacity plan from measurements.

Effective capacity sizing means finding the sustainable load where the database satisfies SLOs before queues and latency surge. Measure CPU, memory, storage, logs, connections, and networking together under realistic workloads because bottlenecks shift after each optimization. Once saturation is located, headroom is budgeted for variance and scaling lead time, and both steady-state and failover scenarios are verified, operations teams can select right-sized configurations without buying resources that miss the real bottleneck.
