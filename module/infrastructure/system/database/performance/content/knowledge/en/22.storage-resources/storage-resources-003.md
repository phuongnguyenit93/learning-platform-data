# CPU Limits, Core Counts, and Actual Parallelism

A database server can be provisioned with many CPUs or cores and still run queries slowly, or only a few queries may speed up when parallelism is enabled. This happens because the number of cores visible to the OS, the CPU actually allocated, container/VM limits, the DBMS worker budget, and the parallelizability of each SQL query are not the same quantity.

In database performance tuning, you must distinguish **available CPU capacity**, **workload concurrency**, and **per-query actual parallelism**. Raising the degree of parallelism (DOP) can shorten a CPU-bound query, yet it can also increase competition for CPU, memory, and I/O across concurrent queries. A query with a high DOP is not necessarily faster if data is skewed, contains serial steps, requires data exchange between workers, or is waiting on I/O.

This lesson explains physical cores, logical processors, vCPUs, and CPU quotas; how DBMSs schedule workers and execute parallel queries; how to measure actual DOP; signs that distinguish CPU bottlenecks from I/O or lock waits; and a workflow to choose parallelism limits by workload and verify them with benchmarks.

## 1. Distinguishing Visible CPU Counts from Actual CPU Capacity

When inspecting a server, OS tools may display a number of logical processors. This figure does not necessarily equal the number of independent physical cores or the CPU capacity that database processes can consistently consume.

### 1.1. Physical Cores and Logical Processors

- A **physical core** is a physical processing core inside a CPU with its own execution resources.
- A **logical processor** is a hardware thread scheduled by the OS. SMT/Hyper-Threading allows one physical core to run multiple hardware threads.
- Two logical processors on the same physical core share a portion of core resources. Therefore, 16 logical processors do not necessarily equal 16 physical cores.

SMT can raise throughput when one thread stalls on a resource or when a workload makes good use of idle execution units. However, the benefit is not fixed; a CPU-bound workload may see a speedup much smaller than the logical processor ratio.

### 1.2. vCPUs on Virtual Machines

Virtual machines typically expose vCPUs. A vCPU is a virtual CPU unit scheduled onto physical CPUs by a hypervisor. The configured vCPU count does not guarantee the VM always receives that full amount of CPU time if the host is overloaded or subject to quotas or cloud platform limits.

Factors to check:

- Number of vCPUs configured for the VM.
- Physical core count and host oversubscription level if observable.
- CPU ready/steal time or equivalent hypervisor metrics.
- CPU credits or burst balance on burstable instance types.
- Platform CPU limits and resource-sharing policies.

If the guest OS reports low CPU utilization while the VM remains slow, the hypervisor may not be scheduling CPU time fast enough. Inspect virtualization platform metrics rather than looking only at CPU utilization inside the VM.

### 1.3. CPU Quotas and Containers

A container may see many processors while its CPU time is restricted by a quota or cgroup. For instance, a container might see 16 logical CPUs while its quota only equals 4 continuous CPUs. When processes exhaust the quota within a period, they are throttled until the next period.

On Linux, common settings to inspect include:

- cgroup v2: `cpu.max`, `cpu.stat`, and `cpuset.cpus.effective`.
- cgroup v1: `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.stat`, and `cpuset`.
- Process CPU affinity.
- CPU limits set by an orchestrator such as Kubernetes via requests/limits.

A CPU quota defines how much CPU time may be consumed in a period; `cpuset` restricts which CPUs processes may run on. These two settings are different. A container allowed to run across 16 CPUs with a quota equivalent to 4 CPUs can still be throttled even when many CPUs sit idle on the host.

Conceptual example:

~~~text
Container sees:       16 logical CPUs
CPU quota:            400000 microseconds
CPU period:           100000 microseconds
Approximate capacity: 4 CPUs
~~~

The quota above equals an average maximum of four CPUs per period under continuous use. This is an illustrative example; read the actual container configuration.

### 1.4. CPU Affinity and NUMA

CPU affinity restricts a process or worker to run on a specific set of CPUs. NUMA divides a server into nodes with memory regions attached to specific CPUs. Local memory access typically has lower latency and higher bandwidth than remote-node access.

If database workers are pinned to one CPU group while memory is allocated on another NUMA node, remote memory access can degrade performance. Overly narrow affinity can also prevent the DBMS from utilizing all provisioned CPUs.

Do not change affinity or NUMA policies by guesswork. Check topology, CPU locality, memory locality, and DBMS documentation before tuning.

## 2. Core Count Does Not Equal Database Worker Count

A DBMS uses processes or threads to serve connections, background tasks, I/O, replication, checkpoints, and queries. More workers may exist than cores, though not all run on CPU simultaneously.

A system must distinguish:

- **Connection/session:** a client session.
- **Worker thread/process:** the DBMS execution unit for work.
- **Parallel worker:** a worker participating in a parallel query.
- **Background worker:** background processes such as vacuum, replication, checkpoint, log writer, or internal tasks.
- **Operating system thread:** a thread scheduled on CPU by the OS.

One connection does not necessarily correspond to one dedicated CPU. Many connections can take turns using CPUs; one query can use multiple workers; background tasks also compete with application queries for resources.

Therefore, you cannot set the connection limit equal to the core count and assume the system is optimally configured. Evaluate total concurrency, CPU time per query, parallel worker counts, and background resource demand.

## 3. Parallel Queries and Degree of Parallelism (DOP)

A parallel query splits portions of its work into multiple branches so workers process them concurrently. DOP generally denotes the number of workers or parallel execution threads used for a portion of a plan, though definitions and counting conventions vary across DBMSs.

For example, a query scanning a large table and aggregating:

~~~sql
SELECT region_id, COUNT(*), SUM(amount)
FROM sales
WHERE sale_time >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY region_id;
~~~

If the engine can divide the scan into independent ranges, multiple workers read different portions of the data, compute partial aggregates locally, and combine the results. When data is large and CPU is the bottleneck, wall-clock (elapsed) time can drop.

### 3.1. Requested, Planned, and Actual DOP

These three numbers can differ:

- **Requested DOP:** the configured or hinted parallelism level.
- **Planned DOP/workers planned:** the number of workers the optimizer expects to use when building the plan.
- **Actual DOP/workers launched:** the number of workers actually granted and active at runtime.

The DBMS may plan for 8 workers yet launch only 4 due to worker caps, concurrent load, or scarce runtime resources. Some engines include the leader/coordinator in DOP; others display auxiliary workers separately. Use the exact definitions for the DBMS and tool you are reading.

### 3.2. Parallelism Does Not Apply to Every Operator

A plan may run in parallel only on certain steps:

- Scans or partition reads can split work.
- Filters can run on each worker.
- Hash build/probe may have parallel variants.
- Aggregates can compute locally and then merge.
- Sorts can run in parallel by range and then merge.
- Certain coordination, result-writing, or final processing steps still require a single leader/coordinator.

If the time-consuming portion lies in a serial step, raising scan DOP helps little. Exchange/gather operators also incur distribution and collection overhead.

### 3.3. Coordination Overhead

Parallel queries must partition work, allocate workers, exchange data, and synchronize results. This overhead can include:

- Spawning workers and passing execution state.
- Partitioning blocks/ranges across workers.
- Queues, exchanges, gathers, or tuple transfers.
- Barrier synchronization and aggregate merging.
- Contention over CPU caches, memory bandwidth, and CPU.

For small queries, parallel overhead can outweigh the work saved. Consequently, DBMSs typically use cost or size thresholds to decide whether to parallelize.

## 4. Parallelism Limits Across Database Engines

Each DBMS has its own mechanisms. Never copy a parameter blindly from one engine to another.

### 4.1. PostgreSQL

PostgreSQL supports parallel queries for eligible plans and operators. Key parameters include:

- `max_parallel_workers_per_gather`: worker limit per Gather/Gather Merge node.
- `max_parallel_workers`: instance-wide limit on parallel workers.
- `max_worker_processes`: overall worker process limit, including various background workers.
- `min_parallel_table_scan_size` and `min_parallel_index_scan_size`: size thresholds to consider parallel scans.
- `parallel_setup_cost` and `parallel_tuple_cost`: cost components modeling parallel overhead.

Example configuration inspection:

~~~sql
SHOW max_parallel_workers_per_gather;
SHOW max_parallel_workers;
SHOW max_worker_processes;
SHOW parallel_setup_cost;
SHOW parallel_tuple_cost;
~~~

`EXPLAIN` plans can show `Gather` or `Gather Merge`, `Workers Planned`, and `Workers Launched`. With `EXPLAIN ANALYZE`, inspect per-worker row counts and timings when output provides them.

Certain functions, operators, or queries may not be parallel-safe. Transaction state, cursors, temporary tables, volatile functions, and other characteristics can restrict parallel plans. Check documentation for your PostgreSQL version and function parallel-safety attributes.

### 4.2. SQL Server

SQL Server uses parallel execution plans when the optimizer estimates cost above threshold and workers/resources are available. Common settings to check:

- `max degree of parallelism` (`MAXDOP`): caps DOP.
- `cost threshold for parallelism`: cost threshold the optimizer uses to consider parallel plans.
- Resource Governor: can enforce resource limits on workload groups where supported by version/edition.
- Query hints or database-scoped configurations: tune at query/database scope in appropriate scenarios.

Example configuration inspection:

~~~sql
EXEC sp_configure 'max degree of parallelism';
EXEC sp_configure 'cost threshold for parallelism';
~~~

Actual Execution Plans show `Parallelism` operators, thread counts, runtime counters, and row distributions. A request's DOP may be capped by MAXDOP, affinity, schedulers, memory grants, or worker availability.

Wait types such as `CXPACKET` and `CXCONSUMER` must be interpreted in context. They do not automatically prove parallelism is harmful; examine worker imbalance, CPU time, elapsed time, rows exchanged, and other waits.

### 4.3. Oracle Database

Oracle supports Parallel Execution with a degree of parallelism (DOP) and parallel execution servers. Related configuration can include:

- `PARALLEL_DEGREE_POLICY`.
- `PARALLEL_MAX_SERVERS`.
- `PARALLEL_MIN_SERVERS`.
- `PARALLEL_DEGREE_LIMIT`.
- Resource Manager and consumer groups.
- `PARALLEL` attributes on objects or statements.

Execution plans can show `PX SEND`, `PX RECEIVE`, table scans, or parallel operators. `V$PX_SESSION`, `V$SQL_PLAN_MONITOR`, and SQL Monitor help inspect actual DOP, workers, and data distribution depending on privileges, version, and licensing.

Oracle can choose DOP automatically based on policy, object size, and resource availability. A requested DOP does not guarantee the actual parallel servers allocated always match that number.

### 4.4. MySQL

MySQL/InnoDB typically utilizes CPUs primarily through multiple concurrent connections and threads. Do not assume every large `SELECT` has intra-query parallelism with DOP comparable to SQL Server, PostgreSQL, or Oracle. Parallelism capabilities depend on version, engine, operation type, and specific features; certain tasks such as replication apply, DDL, or internal operations have their own worker mechanisms.

When tuning MySQL, examine thread concurrency, connection counts, thread pools (if used), InnoDB background threads, replication workers, CPU quotas, and contention. If a single query cannot split across multiple workers, optimize the SQL, indexes, partitioning, or run independent tasks concurrently in a controlled way.

## 5. How Does a CPU Bottleneck Differ from an I/O Bottleneck?

High CPU utilization is not necessarily a problem if throughput and latency stay within SLOs. Conversely, low CPU utilization does not prove the system has spare capacity if processes are quota-throttled or waiting on I/O, locks, network, or workers.

### 5.1. Signs of CPU-Bound Workloads

- Sustained high host or container CPU utilization.
- Rising run queue / runnable threads: many threads ready to run but waiting for CPU.
- High query CPU time relative to elapsed time in single-threaded queries; in parallel queries, total CPU time can exceed elapsed time.
- Scan, expression, hash, sort, or aggregate operators consuming significant CPU.
- Adding CPU capacity or reducing computational work improves throughput/latency.

### 5.2. Signs of I/O-Bound Workloads

- CPU is not saturated, yet queries exhibit heavy physical reads or high storage latency.
- Sessions wait on page reads, log flushes, or I/O completion.
- Throughput is bounded by disk bandwidth, IOPS, or queue depth.
- Increasing DOP does not help because workers wait on data together.

### 5.3. Signs of Lock/Contention-Bound Workloads

- Many sessions wait on locks/latches or contend on internal resources.
- CPU may remain low while elapsed time is high.
- Raising DOP drives more workers onto a hot spot and increases contention.
- A few specific keys, pages, or partitions generate concentrated waits.

### 5.4. Signs of CPU Quota or VM Scheduling Limits

- Containers show rising CPU throttled periods / throttled time.
- VMs show high CPU ready/steal time.
- Processes cannot consume CPU even though host capacity is free.
- CPU quota/affinity is smaller than the CPU count visible to the OS.

Measure across host, container/VM, and DBMS. Looking at a single aggregate CPU dashboard can conceal limits at the container or scheduler layer.

## 6. High DOP Can Make Queries Slower

Adding workers only helps when work splits evenly and the savings exceed coordination overhead.

Reasons high DOP becomes counterproductive:

- **Amdahl's Law:** the non-parallelizable portion of a query caps speedup.
- **Skew:** one worker receives far more rows or work than others.
- **Exchange overhead:** data must be distributed/collected through intermediate operators.
- **Memory pressure:** each worker may require its own buffers or memory grant.
- **CPU oversubscription:** total runnable workers exceed available CPU capacity.
- **Cache contention:** multiple workers contend on cache lines, memory bandwidth, or buffers.
- **I/O saturation:** many workers reading concurrently lengthen storage queues.
- **Coordinator bottleneck:** the leader must receive, merge, or serialize results.

### 6.1. Amdahl's Law

If the parallelizable fraction of work is \(p\) and \(N\) workers are used, ideal speedup is bounded by:

\[
Speedup(N)=\frac{1}{(1-p)+\frac{p}{N}}
\]

For example, if 80% of the work can run in parallel (p = 0.8) and the remaining 20% is serial:

| Workers | Ideal Speedup |
|---:|---:|
| 1 | 1.00x |
| 2 | 1.67x |
| 4 | 2.50x |
| 8 | 3.33x |
| 16 | 4.00x |

This is an ideal upper bound, excluding overhead, skew, memory, and I/O. In practice, gains are usually smaller.

## 7. Total Workers and Oversubscription Risk

Suppose a server has CPU capacity equivalent to 16 cores. There are 12 concurrent queries, each with DOP 8. If each query uses all 8 workers, that workload alone may need about 96 parallel workers—not counting leaders, connection workers, and background tasks.

Not all workers run simultaneously at every instant, and worker counting varies by DBMS. Still, this example shows that per-query DOP must be evaluated alongside concurrency.

A simple budget model:

\[
CPU\ demand \approx \sum_{i=1}^{C} DOP_i + B
\]

Where \(C\) is the number of active parallel queries and \(B\) is the CPU demand of serial/background workloads. This is only a screening model, not an exact scheduling formula.

When total runnable demand exceeds CPU capacity:

- Run queues grow.
- Context switches increase.
- Cache locality can degrade.
- Workers wait longer for CPU.
- Elapsed time rises even though per-query DOP is high.
- Small queries and OLTP workloads can suffer from large analytical queries.

A common governance practice is capping DOP for heavy queries, grouping workloads, and reserving a CPU budget for interactive/transactional operations.

## 8. Applying Parallelism by Workload Type

Do not apply the same DOP to every query.

| Workload Type | Characteristics | Considerations |
|---|---|---|
| OLTP point lookup | Short queries, few rows, low latency | Usually prefer serial plans, minimize worker overhead |
| Medium OLTP join | Many concurrent queries, short duration | Cap DOP to preserve CPU for concurrency |
| Large reporting | Heavy scans, joins, aggregates | Can benefit from parallel queries if CPU has headroom and I/O is fast enough |
| ETL/bulk transform | Batch jobs, independently splittable | Use bounded workers; throttle around I/O/log/replica limits |
| Maintenance | Index builds, vacuum, backups, statistics | Schedule and cap to avoid competing with primary workloads |
| Mixed workload | OLTP and analytics on the same instance | Use resource/workload groups or separate schedules if DBMS supports them |

If a system serves both transactions and reports, consider offloading reporting to replicas/warehouses or applying resource governance. Parallelism should not let a report consume all primary CPU during peak hours just so one report runs faster.

## 9. Measuring Actual Parallelism

To know whether DOP is effective, collect both plans and runtime metrics.

### 9.1. Query-Level Metrics

- Requested/planned/actual DOP.
- Workers granted vs. workers actually active.
- CPU time and elapsed time.
- Rows processed per worker.
- Wait time in exchange/gather/synchronization.
- Memory grants or memory usage per operator.
- Logical/physical reads and I/O latency.
- Sort/hash spills.
- Rows per worker and spread between fastest and slowest workers.

### 9.2. Server-Level Metrics

- CPU utilization per core/logical processor.
- Run queue or runnable tasks.
- Context switches.
- CPU throttling and quota usage.
- VM CPU ready/steal.
- Memory bandwidth/NUMA locality if metrics exist.
- Background task CPU.
- Active sessions, active workers, and worker wait queues.

### 9.3. Worker Imbalance

If one worker processes 10 million rows while others process 1 million, completion time may be dictated by the heaviest worker. Check partitioning, distribution keys, filter selectivity, and data skew.

Do not conclude imbalance solely from row counts if row widths or per-row work differ. Correlate elapsed/CPU time, bytes, I/O, and output counts.

## 10. Example of Reading a Parallel Plan

A conceptual plan:

~~~text
Gather
  Workers Planned: 8
  Workers Launched: 4
  -> Parallel Seq Scan on sales
       Filter: sale_time >= ...
       actual rows per worker: varied
~~~

This example shows the optimizer planned 8 workers, yet runtime launched only 4. Investigate worker limits, active worker usage, quotas, resources, or DBMS policies. You cannot assume actual DOP is 8 merely because `Workers Planned` is 8.

If workers process vastly different row counts, inspect data distribution and predicates. If all workers process similar row counts while CPU is high, the workload may be CPU-bound. If workers wait on I/O, adding workers may merely lengthen queues.

In SQL Server, read Actual Execution Plans alongside runtime counters and thread distribution. In Oracle, SQL Monitor or PX views help inspect workers. In MySQL, when queries lack intra-query parallel plans, measure concurrency across connections and background threads instead of searching for a nonexistent DOP.

## 11. Checking CPU Limits at the OS and Platform Layers

Before tuning the DBMS, verify actual CPU capacity:

1. Check logical CPU and physical core counts on the host.
2. Check how many vCPUs the VM has and whether CPU ready/steal appears.
3. Check container CPU quota, `cpuset`, and throttling.
4. Check process CPU affinity of the database.
5. Determine whether provisioned CPU varies over time or via burst credits.
6. Compare against DBMS worker/DOP settings.

Example on Linux:

~~~bash
# CPU topology
lscpu

# cgroup v2: quota/period and throttling state
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Paths may differ if the system uses cgroup v1 or a different cgroup mount. Inside a container, read the cgroup namespace that actually constrains the process.

Never set max workers equal to visible logical CPUs if the CPU quota is much lower. The DBMS could spawn far more workers than granted CPU capacity, inflating context switching and latency.

## 12. Setting Parallelism Limits in the DBMS

A sound configuration bounds both instance-wide and per-query parallelism.

### 12.1. Per-Query Limits

Capping per-query DOP prevents a single query from monopolizing CPU. Tune based on:

- Query size and type.
- Number of parallel queries that can run concurrently.
- p95/p99 targets of other workloads.
- Available CPUs after subtracting background tasks.
- How evenly data can be partitioned.

### 12.2. Instance-Wide Limits

Capping total parallel workers prevents total workers from exceeding budget. Reserve capacity for:

- Regular connections and query workers.
- WAL/redo/log writers.
- Checkpoints and background I/O.
- Replication senders/receivers/appliers.
- Vacuum, purge, statistics, and maintenance.
- Monitoring, backups, and the operating system.

### 12.3. Resource Groups or Workload Groups

Where supported by the DBMS, classify workloads into groups:

- Interactive OLTP: latency-focused, low DOP.
- Reporting: higher DOP but bounded concurrency.
- ETL: scheduled execution, bounded CPU and I/O.
- Maintenance: dedicated budget inside maintenance windows.

Resource governance prevents one large query from starving everything else. However, setting limits too low can prolong jobs and extend snapshot/transaction lifetimes. Measure both sides.

## 13. CPU Capacity Interacts with Memory and I/O

Parallel workers often need extra memory, buffers, or intermediate structures. As DOP rises:

- Multiple workers may build hash tables or sort runs simultaneously.
- Total memory grants can increase.
- Caches and buffer pools face heavier pressure.
- Concurrent I/O rises, lengthening storage queues.
- Exchange buffers and queues require additional memory.

A CPU-bound query may speed up when DOP increases, but if sorts/hashes then spill to disk or storage saturates, performance can drop. During investigations, never isolate CPU from memory, I/O, and networking.

For example, a parallel Hash Join may build hash partitions per worker. If data is skewed or memory grants are low, some workers spill more heavily. Raising DOP can raise total memory demand and worsen spills.

## 14. Workflow for Benchmarking DOP

### Step 1: Select a Representative Query

Choose a query with substantial CPU time or potential to benefit from parallel scans/joins/aggregates. Do not test DOP on a tiny query just for the sake of testing.

### Step 2: Record the Baseline

Collect:

- Execution plan and estimated/actual rows.
- CPU time and elapsed time.
- Logical/physical reads and I/O latency.
- DOP/worker counts.
- Memory usage, grants, and spills.
- Host/container CPU, run queues, and throttling.
- p95/p99 of background workloads.

### Step 3: Test Controlled DOP Levels

For example, on a server with capacity equivalent to 16 cores, you might test DOP 1, 2, 4, and 8 for an analytical query. This is only an illustrative test range; actual limits must reflect quotas, workloads, and DBMS policies.

Keep data, parameters, cache conditions, and concurrency identical across comparisons. Changing multiple factors at once obscures which change drove the improvement.

### Step 4: Measure Under Concurrent Load

After measuring a single query, run multiple representative requests concurrently. A DOP optimal for an isolated query may reduce total throughput when many queries run together.

### Step 5: Find the Saturation Point

If DOP rises while elapsed time barely drops—and CPU, queues, memory, or I/O climb—you have entered diminishing returns. Pick a lower DOP that yields better overall throughput.

### Step 6: Check Worker Imbalance

Compare rows, CPU time, elapsed time, and bytes across workers. If one worker lags far behind, investigate skew or partition distribution before raising DOP.

### Step 7: Evaluate Other Workloads

Check OLTP queries, commit latency, replication, maintenance, and p95/p99. A configuration is only sound when the overall workload meets SLOs.

## 15. Example: High DOP Reducing Overall Throughput

Suppose a server has a CPU quota equivalent to 8 cores. There are two query types:

- Query A: a large reporting scan that can benefit from DOP.
- Query B: short OLTP queries requiring low latency across many concurrent sessions.

If Query A is given DOP 8 and multiple reports run concurrently, Query A's workers can consume most of the CPU quota. Query B must wait on the scheduler even though it needs little CPU itself.

A strategy to test:

- Cap reporting DOP at a lower level.
- Cap the number of concurrent reports.
- Reserve CPU for OLTP workloads.
- Run reports off-peak or on a replica/warehouse.
- Monitor CPU throttling, run queues, and Query B's p95.

If a lower DOP slightly lengthens a single report while improving OLTP throughput and overall latency, it is likely the better system choice.

## 16. Diagnostic Symptoms and Actions

| Symptom | Likely Cause | What to Inspect |
|---|---|---|
| CPU near 100%, high run queue | Insufficient CPU capacity or heavy workload | Top queries, CPU time, DOP, quotas, and concurrency |
| Low CPU yet slow queries | I/O, locks, network, worker waits, or quota/VM scheduling | Wait events, I/O latency, throttling, and CPU ready |
| High planned workers, few launched | Worker cap or insufficient runtime resources | Max workers, active workers, queues, and DBMS config |
| Higher DOP does not cut latency | Serial portion, skew, exchange overhead, or I/O bottleneck | Plan by operator and per-worker metrics |
| High DOP slows OLTP | Oversubscription or resource contention | Cap DOP/concurrency, workload groups |
| One worker runs much longer | Data skew or partition imbalance | Per-worker rows/bytes/CPU and key distribution |
| Container CPU unusually high while host idle | CPU quota throttling | Read cgroup `cpu.stat` and CPU limits |
| VM CPU low yet requests slow | Hypervisor scheduling/steal or burst credits | Inspect VM/host metrics and instance type |
| High context switches, low throughput | Too many runnable threads or workers | Reduce DOP/concurrency, check thread pools |

## 17. Common Pitfalls

- **Equating logical processors with physical cores.** SMT does not create a full extra physical core.
- **Equating vCPUs with guaranteed capacity.** Hypervisors and cloud quotas can throttle CPU time.
- **Looking only at CPU count inside a container.** Check quotas, `cpuset`, and throttling.
- **Setting DOP equal to core count for all queries.** Workloads and concurrency differ.
- **Assuming planned workers equal actual workers.** Runtime may grant fewer workers.
- **Increasing DOP to fix every slow query.** If the bottleneck is I/O or locks, parallelism can make things worse.
- **Reading `CXPACKET`/`CXCONSUMER` as standalone errors.** Waits must be analyzed alongside plans and worker imbalance.
- **Ignoring background tasks.** Replication, checkpoints, vacuum, backups, and maintenance also consume CPU.
- **Tuning a single query while ignoring total workload.** Making one query faster can degrade system-wide p99.
- **Equating more workers with higher throughput.** Oversubscription increases context switching and lowers efficiency.
- **Ignoring NUMA/affinity.** Worker and memory locality can significantly alter performance.

## 18. Checklist for Evaluating CPU and Parallelism

- [ ] Identified physical cores, logical processors, vCPUs, and CPU quotas.
- [ ] Checked CPU affinity, `cpuset`, NUMA, and VM scheduling if applicable.
- [ ] Measured CPU throttling, run queues, and context switches.
- [ ] Distinguished CPU-bound from I/O-bound, lock-bound, and worker-bound behavior.
- [ ] Collected requested, planned, and actual DOP/worker counts.
- [ ] Read execution plans to identify which operators actually run in parallel.
- [ ] Compared rows, CPU time, and elapsed time per worker.
- [ ] Checked skew, exchange/gather overhead, and serial portions.
- [ ] Accounted for both query concurrency and background workers.
- [ ] Reviewed query-level and instance-level parallelism limits.
- [ ] Grouped OLTP, reporting, ETL, and maintenance workloads where supported by the DBMS.
- [ ] Benchmarked multiple DOP levels with identical data and parameters.
- [ ] Benchmarked under concurrent load and monitored p95/p99 of background workloads.
- [ ] Monitored memory grants, spills, I/O, and caches as DOP increased.
- [ ] Selected configuration based on overall throughput and SLOs rather than single-query speed.

CPU core count describes only part of processing capacity. Physical cores, SMT, vCPUs, quotas, affinity, and schedulers govern how much CPU the DBMS actually gets; DOP and worker budgets govern how a query uses that capacity. Parallelism helps when work is large, evenly divisible, and CPU-bound. When a workload is constrained by I/O, locks, skew, or concurrency, adding workers can slow the entire system down. Measure actual workers, CPU time, elapsed time, worker imbalance, throttling, and workload latency under representative load before setting CPU and parallelism limits.
