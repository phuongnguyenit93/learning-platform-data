# Controlling Data, Configuration, Versions, and Measurement Environment Resources

A database performance measurement is meaningful only when you know the exact conditions that produced that result. The same SQL statement can run fast on a development machine yet slow in production because the data differs, statistics differ, memory settings differ, DBMS versions differ, or CPU, RAM, and I/O resources are constrained. Even two runs on the same machine can yield different results if cache, concurrent load, or background tasks change.

In performance optimization, measurement must answer two questions: how the query consumes resources, and whether the result is comparable to a prior measurement. To answer reliably, you must control and record four groups of factors: test data, database configuration, software versions, and the resources of the entire measurement environment. This is the foundation for determining whether an SQL or index change actually delivers an improvement.

## 1. Why Must You Control the Measurement Environment?

Performance does not depend on the SQL statement alone. The optimizer generates plans based on statistics and configuration; the execution engine depends on cache, CPU, memory, and I/O; and the application also incurs connection, data transfer, and result-processing costs.

For example, a query filtering orders by date might use an Index Seek when the table has only a few thousand rows. When the table grows to tens of millions of rows and date distribution is uneven, the optimizer may pick a different plan. If a second measurement also happens to have a warmer buffer cache, you could mistake cache benefits for benefits from a newly created index.

A comparison is reliable only when factors outside the test scope are held equivalent. If the intent is to evaluate an index's impact, data, parameters, versions, configuration, concurrent load, and cache state must be controlled. If the intent is to evaluate a version upgrade, keep data, workload, and resources equivalent while documenting default configuration differences between the two versions.

Distinguish between:

- **Experimental variable:** the factor intentionally changed, such as an SQL statement, index, memory setting, or version.
- **Control variables:** factors that must be kept steady so results can be attributed to the experimental variable, such as data, parameters, concurrent load, and resources.
- **Measurement noise:** unintended fluctuations such as backup jobs, checkpoints, autovacuum, other users' queries, shared VM CPU contention, or network latency shifts.

You cannot eliminate every fluctuation in a real system. The goal is to record key variables, reduce controllable noise, and repeat measurements enough times to spot trends rather than drawing conclusions from a single result.

## 2. Controlling Test Data

Data is part of the execution environment. Two databases with the exact same row count can still produce vastly different plans and timings if value distributions, row widths, distinct value counts, or data concentration differ.

### 2.1. Keeping Data Scale and Structure Equivalent

When preparing test data, record at least:

- Row counts of each main table and joined tables.
- Table, index, and partition sizes if applicable.
- Number of distinct values (cardinality) of filter and join columns.
- Proportion of NULLs, default values, logically deleted rows, and outliers.
- Average row width, especially for VARCHAR/TEXT, JSON, and binary data.
- Distribution across time, status, customer, region, or business keys.

For example, an `orders` table with 10 million rows where 80% of orders belong to 5% of customers behaves very differently from uniformly distributed data. An index on `customer_id` may be very helpful for a customer with few orders, whereas a query for a large customer may have to read a substantial portion of the table. Test data containing only medium-sized customers will miss critical skew cases.

### 2.2. Preserving Data Distribution and Skew

Do not generate synthetic data merely by scaling row counts with a uniform distribution. Real data typically exhibits:

- **Skew:** certain values appear far more often than the rest.
- **Hot keys:** certain keys are accessed frequently, concentrating load.
- **Column correlation:** for instance, order status correlates with order creation timestamp.
- **Temporal distribution:** recent data is accessed much more frequently than older data.
- **Rare values:** edge cases that occur infrequently yet can alter execution plans or query logic.

A representative dataset should preserve these traits at a level appropriate for the test goal. If production data cannot be copied, generate synthetic data based on approved distribution statistics rather than merely simulating row counts.

### 2.3. Using Consistent Snapshots

When comparing before and after a change, use the same data snapshot or two copies created from the same point in time. If data continues to be inserted, updated, or deleted between measurements, the query may read a different volume of data and the optimizer may select a different plan.

For test systems, prepare database copies from an identified backup or snapshot. Record the snapshot timestamp, data scope, migration state, and data loading steps. If data must be reloaded between runs, use the same procedure and verify row counts, table sizes, and important constraints.

The snapshot must also reflect index and partition states. A data copy with the same rows but missing indexes, missing partitions, or a different maintenance state is not an equivalent comparison environment.

### 2.4. Controlling Optimizer Statistics

The optimizer relies on statistics to estimate row counts, selectivity, and execution plan costs. Stale or differing statistics across two environments can yield different plans despite similar data.

Before measuring, record:

- Timestamp of the most recent statistics update.
- Sampling configuration or statistics granularity settings if provided by the DBMS.
- Histogram statistics, distinct value counts, or extended statistics relevant to key columns.
- Discrepancies between estimated rows and actual rows in the execution plan.

When statistics need updating, follow the procedure appropriate for your DBMS and test environment. After updating, record the operation because it can change plans. Never update statistics on only one side and treat the two results as a pure comparison of SQL or indexing.

### 2.5. Protecting Sensitive Data

If using a production copy, follow your organization's data protection procedures. Mask or replace personally identifiable information, tokens, payment details, and personal data before bringing it into a test environment. Data masking must preserve data types, lengths, distributions, key relationships, and access characteristics closely enough to the workload being evaluated.

Overly simplistic masking can destroy skew or inter-column correlations, rendering benchmark results unrepresentative. Conversely, copying raw sensitive data into an unprotected environment introduces unnecessary risk. Choose a synthetic data generation or masking method validated for your measurement goal.

## 3. Controlling Database Configuration

Configuration affects both plan selection and execution capability. Record settings directly relevant to the workload rather than just saving a generic configuration dump without knowing which values impact the measurement.

### 3.1. Memory and Cache

Memory settings that commonly have a noticeable impact on queries include:

- Memory allocated for the buffer cache or buffer pool.
- Working memory for sorts, hash joins, aggregates, and intermediate operations.
- Per-connection or per-session memory allocations.
- Process, container, or virtual machine memory limits.
- OS-level caching settings and cgroup limits if applicable.

If memory is large enough to hold the working set in cache, queries may see reduced physical reads on subsequent runs. When memory is small or many queries compete, the same query may have to re-read pages from storage or spill temporary data to disk.

Do not arbitrarily increase memory just to make a benchmark query faster. A per-session memory setting multiplies by the number of concurrent sessions and can cause system-wide RAM pressure. Record both per-query/session settings and the number of concurrent sessions.

### 3.2. Parallelism and Connection Configuration

Degree of parallelism, worker counts, connection limits, and queueing can alter both throughput and latency. A single query running alone may benefit from many workers, but many parallel queries running simultaneously can contend for CPU and I/O.

When measuring, record:

- Worker limits or degree of parallelism.
- Active connection count and application-side pool size.
- Actual number of concurrent sessions in the workload.
- Queue limits, timeouts, and per-user or workload-group resource limits.

If testing single-query performance, keep concurrent sessions steady. If testing overall load, reproduce concurrency, read/write ratio, and client think time close to reality.

### 3.3. I/O Configuration and Storage Behavior

The DBMS may have settings related to checkpoints, flushing, read-ahead, prefetching, I/O thread counts, IOPS limits, or write synchronization modes. These values must be recorded when measurements involve storage reads/writes.

Beyond database settings, know the volume type, filesystem, provisioned IOPS and throughput, storage latency, burst policies, and cloud provider limits. A volume may achieve high speed briefly using burst credits and then throttle once credits are exhausted. Without recording this condition, two benchmark runs may not be comparable.

### 3.4. Transaction and Session Configuration

Isolation level, autocommit, transaction timeouts, lock timeouts, deadlock detection, and how the application holds transactions open can affect blocking and wait times. Measuring standalone `SELECT` queries does not reflect real workloads if production frequently executes inside long transactions or alongside concurrent writes.

Record session attributes that can affect outcomes: isolation level, timezone, collation, encoding, default schema, session variables, and bound parameter types. The same parameter value passed with a different data type can alter index usability or trigger implicit type conversions.

### 3.5. Configuration Must Be Captured at Measurement Time

Do not record configuration only when provisioning the environment and assume it stays unchanged. Automation, DBAs, autoscaling, or management tools can alter settings during runs. Capture configuration snapshots before and after measurement rounds, and log intentional changes.

A configuration checklist may include:

| Group | Information to Save | Why It Matters |
|---|---|---|
| Memory | Buffer pool/shared buffers, work memory, RAM limits | Affects cache, sorts/hashes, and spills |
| CPU/parallelism | vCPU count, quotas, workers, parallelism limits | Affects processing speed and contention |
| Connections | Max connections, pool size, actual session count | Affects concurrency and memory |
| I/O | Volume type, IOPS, throughput, burst limits | Affects reads/writes and latency |
| Transactions | Isolation, timeouts, autocommit | Affects locking and wait time |
| Optimizer | Cost settings, statistics, plan cache | Affects plan selection |
| Application session | Parameter types, timezone, collation, encoding | Affects semantics and index usability |

## 4. Controlling Software Versions

DBMS, operating system, driver, and client library versions can all impact performance. Upgrades can change the optimizer, execution algorithms, memory management, protocols, or default configurations.

Information to record:

- DBMS name, major version, minor version, and build.
- Engine/storage engine version and active extensions or plugins.
- Operating system, kernel, filesystem, and runtime/container versions.
- JDBC/ODBC driver or connection library version.
- ORM framework, connection pool, and workload generator application versions.
- Benchmark tool version and its run configuration.

Do not write only "PostgreSQL 16" or "MySQL 8". Specific patches and builds can include critical performance changes or bug fixes. When comparing two versions, list both default configuration values that changed between versions and any upgraded extensions.

### 4.1. Execution Plans and Plan Cache

A newer version may select a different plan for the same SQL because the optimizer or statistics collection changed. Prepared statements, parameter sniffing, generic/custom plans, or plan caches can also make results depend on the order of previously executed parameters.

When comparing, clearly identify whether you are measuring:

- Ad hoc queries or prepared statements.
- Initial plan compilation or subsequent runs reusing a cached plan.
- A fixed parameter set or a representative parameter distribution.
- A plan kept in cache or regenerated on every iteration.

If production sees diverse parameter patterns, measuring only a favorable value can hide bad cases. Choose a parameter set covering common values, rare values, and cases with markedly different selectivity.

### 4.2. Migrations and Compatibility

Before measuring a new version, confirm schema migrations are complete, indexes are fully built, extensions are compatible, and data has been upgraded properly. An environment currently running migrations or index rebuilds consumes resources differently from a steady-state environment.

If an upgrade alters storage format, collation, or data type behavior, verify result correctness before comparing performance. Never treat two runs as equivalent if query semantics or returned row sets have changed.

## 5. Controlling Resources of the Entire Measurement Environment

The measurement environment includes the database server, load generator, network, storage, and supporting services. Recording only database settings is not enough.

### 5.1. CPU and Effective Limits

Record logical CPU/vCPU counts, CPU model if known, container or VM quotas and limits, and CPU utilization before and during measurement. A container might see many host CPUs while receiving only a small CPU quota. CPU steal or noisy neighbors on shared VMs can also cause runtimes to fluctuate.

Monitor CPU usage of both the database process and the load generator machine. If the client lacks enough CPU to dispatch requests or process results, observed throughput may be client-bottlenecked rather than database-bottlenecked.

### 5.2. RAM and Memory Pressure

Record total RAM, container limits, memory the database is allowed to use, actual utilization, and swap activity. Under memory pressure, the OS may reclaim caches or swap memory pages, causing sudden latency spikes.

Do not look only at free RAM. Observe the working set, page faults, swap-in/swap-out, cache hits, and database spill indicators. If multiple workloads share the same host, record other memory-consuming processes.

### 5.3. Storage and I/O

Attributes to monitor include:

- Storage type: local SSD, network block storage, SAN, or cloud volume tier.
- Provisioned IOPS and throughput, actual utilization, and burst limits.
- Read/write latency, queue depth, and I/O wait time.
- Free space, filesystem, mount options, and fragmentation status where applicable.
- Placement of data files, transaction logs/WAL, temporary files, and backups.

Placing data files, logs, and temporary files on separate volumes can alter I/O contention. Keep storage layouts equivalent during measurements or explicitly document differences. A benchmark on local NVMe cannot directly predict performance on an IOPS-capped network volume.

### 5.4. Network and Load Generator

Network latency, bandwidth, TLS, DNS, connection establishment, and client geographic placement affect end-to-end duration. If you only want to measure internal database execution time, separate server processing time from client send and result retrieval time.

The load generator must have enough capacity to drive the expected concurrency. If the benchmark tool runs on the same host as the database, CPU and RAM contention between the two can occur. If running from another machine, record placement, RTT, bandwidth, and connection counts. Do not alter network topology between runs without documenting it.

### 5.5. Background Tasks and Resource Neighbors

Backups, restores, checkpoints, vacuum, index maintenance, replication, ETL, antivirus scans, log rotation, batch jobs, and other users' queries can all skew measurements. In cloud or shared cluster environments, account for other tenants' workloads and platform-imposed resource limits.

Before each run, record active background tasks and baseline background load. If they cannot be stopped, measure background load concurrently and perform multiple runs to understand variance bounds. Never disable safeguards or essential production operational tasks just to obtain prettier benchmark numbers.

## 6. Distinguishing Cache States and Warm-Up Conditions

Cache state is one of the most common reasons measurements cannot be compared directly. Clearly define whether the goal is measuring a cold cache, a warm cache, or a mixed state close to production workloads.

- **Cold cache:** data is not yet in the database buffer cache or OS cache at the start. Measurements are heavily influenced by data-loading I/O.
- **Warm cache:** the working set has been loaded into cache after one or more runs. Measurements reflect behavior when data is frequently accessed.
- **Mixed cache:** part of the data is hot while the rest is accessed infrequently. This is usually the real-world state of systems with long-running workloads.

Do not assume the first run is completely cold-cached. Database cache, OS page cache, storage cache, and platform caches can all be in different states. If there is no safe way to verify or control cache state, describe the actual conditions and avoid labeling it strictly "cold."

Do not flush caches in production for benchmarking. Doing so can degrade service for users. Use a dedicated test environment or an approved testing procedure. When measuring a warm cache, run warm-up using a fixed script and record the number of warm-up iterations or stopping criteria.

## 7. Reproducing Workloads and Parameters

A single query does not represent real load if production involves multiple query types, diverse parameters, and varying read/write ratios. Identical datasets and configurations under different workloads can generate completely different levels of contention.

When preparing a workload, record:

- Set of SQL statements or transactions issued.
- Read/write ratio and proportion of each query type.
- Input parameter distribution, including common and skewed values.
- Client count, concurrency, request arrival rate, and think time.
- Batch sizes, transaction boundaries, and connection management behavior.
- How the client fetches results: all at once, paginated, or streamed.
- Warm-up duration, official measurement duration, and cooldown/idle time between runs.

If using log replay tools, control sensitive data, transaction ordering, and time dependencies. A replay that fails to preserve ordering can alter hot locks, deadlocks, or cache hit rates. If the workload includes write transactions, prepare data and restoration mechanisms so each run starts from a comparable state.

### Example: Same SQL, Different Parameters

Suppose the application frequently runs:

~~~sql
SELECT id, customer_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

If `customer_id` A has 12 orders while `customer_id` B has 1.2 million orders, the two parameters produce vastly different data volumes and selectivity. Measuring only `customer_id` A may suggest an index works wonderfully while completely missing case B. Select representative parameter sets and record actual row counts for each case.

When clients use prepared statements, record the bound data types. Passing a string instead of an integer or passing a timestamp with a different timezone can trigger type conversions, affect filter predicates, or alter results.

## 8. Creating a Measurement Environment Profile

Before running a benchmark, create a brief profile describing the environment state. This profile enables others to reproduce the measurement and helps explain variances across runs.

Profile template:

| Field | Example Content to Record |
|---|---|
| Measurement ID | PERF-ORDERS-2026-01 |
| Objective | Compare two indexing options for order filter query |
| Database | DBMS, version, build, extensions |
| Schema | Migration/version, tables, indexes, partitions |
| Data | Snapshot ID, timestamp, row counts, sizes, key distributions |
| Statistics | Last update timestamp and collection method |
| Configuration | Buffer/cache, work memory, parallelism, connection limits |
| Server | CPU/vCPU, RAM, quotas, OS, container/VM |
| Storage | Volume type, IOPS, throughput, latency, and file layout |
| Network/client | Load generator, driver, RTT, connection pool |
| Workload | SQL, parameters, concurrency, read/write ratio, run duration |
| Cache | Cold/warm/mixed, warm-up method, and starting conditions |
| Noise | Backups, vacuum, checkpoints, batch jobs, background load |
| Results | Execution plan, duration, CPU, I/O, row counts, and errors |

An example environment configuration can be stored as YAML to manage alongside the benchmark profile:

~~~yaml
measurement:
  id: PERF-ORDERS-2026-01
  purpose: compare-order-indexes
  database:
    engine: PostgreSQL
    version: "16.x"
    dataset_snapshot: orders-snapshot-2026-01-15
    statistics_updated_at: "2026-01-15T08:00:00Z"
  server:
    vcpu: 8
    memory_gb: 32
    storage: network-ssd
    provisioned_iops: 12000
  workload:
    clients: 32
    read_write_ratio: "95:5"
    warmup_seconds: 120
    measure_seconds: 600
  cache_state: warm
~~~

The values in this example only illustrate how to document a profile, not recommended settings. Do not copy them into a live environment without evaluating load, limits, and operational requirements.

## 9. Collecting Version and Configuration Details

You can start with read-only queries to capture part of the information from the DBMS. Variable names and access privileges vary by version; verify against the documentation for the DBMS you are using.

### PostgreSQL

~~~sql
SELECT version();

SHOW shared_buffers;
SHOW work_mem;
SHOW effective_cache_size;
SHOW max_connections;
SHOW random_page_cost;
~~~

`version()` reports the version/build; `SHOW` commands capture several key settings. Supplement these with OS, RAM, CPU, storage, and workload state from external monitoring tools.

### MySQL

~~~sql
SELECT VERSION();

SHOW VARIABLES
WHERE Variable_name IN (
    'innodb_buffer_pool_size',
    'tmp_table_size',
    'max_heap_table_size',
    'max_connections',
    'innodb_flush_log_at_trx_commit'
);
~~~

These variables capture version, buffer pool memory, temporary table limits, connections, and a setting related to log flushing. Do not alter durability policies merely to improve benchmark scores; results must reflect the system's data safety requirements.

### SQL Server

~~~sql
SELECT @@VERSION AS version_info;

SELECT
    name,
    value,
    value_in_use,
    is_dynamic,
    is_advanced
FROM sys.configurations
WHERE name IN (
    'max server memory (MB)',
    'min server memory (MB)',
    'max degree of parallelism',
    'cost threshold for parallelism',
    'max worker threads'
);
~~~

`@@VERSION` provides version info; `sys.configurations` shows configured values and currently active values. Some settings are scoped at the instance, database, or session level; record the exact scope when profiling.

These queries do not replace recording settings for the application, driver, OS, VM, container, network, and storage. A complete profile combines database data with infrastructure monitoring metrics.

## 10. Control Procedure Before, During, and After Measurement

### Before Measuring

1. Define the hypothesis and the single variable to change in the test round.
2. Select the data snapshot and verify representative row counts, sizes, and distributions.
3. Confirm schema, indexes, partitions, and statistics are in the intended state.
4. Record database, extension, driver, application, and benchmark tool versions.
5. Capture memory, parallelism, connection, transaction, and related configuration settings.
6. Record CPU, RAM, storage, network resources, and container/VM limits.
7. Define cache state and warm-up procedure.
8. Confirm workload, parameters, concurrency, and result-fetching behavior.
9. Check background tasks and concurrent load; document factors that cannot be eliminated.

### During Measurement

1. Use the same script, same data, and same load-generation method across options.
2. Monitor CPU, RAM, I/O, network, connection counts, and wait events.
3. Record start/end timestamps, errors, timeouts, and shifts in background load.
4. Collect execution plans and actual row counts when supported by tools.
5. Separate server-side execution time from client-side end-to-end time.
6. Repeat enough rounds to observe variance; never pick only the fastest run.

### After Measuring

1. Re-capture configuration and resource state to detect unexpected changes.
2. Confirm snapshot, schema, and row counts still match initial conditions.
3. Compare metrics using consistent formulas: p50/p95/p99, throughput, CPU, I/O, logical reads, physical reads, temp usage, and returned row counts.
4. Check whether the execution plan changed and identify why.
5. Document any environmental deviations or excluded runs along with their reasons.
6. Restore the test environment to the baseline state before the next round if the workload modified data.

## 11. Interpreting Results When Environments Are Not Identical

In practice, it is sometimes impossible to keep every factor identical. For instance, a newer database version may run on new hardware, or production workloads cannot be replicated intact. In such cases, classify the differences and bound your conclusions.

| Difference | Risk to Conclusions | How to Handle |
|---|---|---|
| Different row counts or distributions | Plan and pages accessed change | Use equivalent snapshots or normalize workloads by data segment |
| Different statistics | Optimizer picks a different plan | Record update timestamps and compare estimated vs. actuals |
| Different versions | Algorithms, defaults, and plan cache change | Record build, default settings, and per-version plans |
| Different RAM/cache | Cache hit ratios and spills change | Measure both cache state and memory limits |
| Different storage | I/O latency and throughput change | Record volume type, IOPS, throughput, and latency |
| Different concurrency | CPU, lock, and I/O contention change | Use identical workloads or analyze separately by load level |
| Different client/network | End-to-end latency changes | Separate server, network, and result-processing times |
| Different background tasks | Noise causes timing fluctuations | Record background load, repeat runs, and state limitations clearly |

If multiple factors change simultaneously, you cannot assert that timing differences are caused solely by the SQL statement or index. Describe the result as a comparison between two overall environment configurations. When root-cause attribution is needed, design additional tests isolating each factor.

## 12. Real-World Example: Benchmark Results Skewed by Data and Resources

An engineering team wants to evaluate a new index for a query filtering orders by status and creation date. Initial runs execute on a developer laptop with 2 million orders, 4 vCPU, 16 GB RAM, and local SSD. After deploying to staging, the team finds the query is slower despite creating the exact same index.

Inspecting the environment profile reveals:

- Staging has 40 million orders, with historical data occupying most of the storage.
- Status `COMPLETED` accounts for 85% of the data, whereas the development dataset was nearly uniformly distributed.
- Staging has only 8 GB of RAM allocated to the VM and a smaller buffer cache.
- Network storage is IOPS-capped, and a backup job ran during part of the measurement window.
- Staging statistics were updated after a large data load, while the development machine used older statistics.

The results from the two environments cannot be used to conclude whether the new index is good or bad. Data, cache, storage, and background tasks all differed. The team needs to create a representative snapshot, establish baseline statistics, disable or schedule backups outside the measurement window if permitted, and run the same workload on an environment with documented resources.

After controlling these factors, the team should measure multiple parameter sets: rare vs. common statuses, short vs. long time ranges, warm cache vs. mixed states. Execution plans will show how the index is used; read and I/O metrics will explain cost; p95 and throughput will reveal impact under concurrent load.

This example demonstrates that controlling the environment is not bureaucratic overhead. It prevents misattributing root causes and stops optimization decisions from being made on unrepresentative benchmarks.

## 13. Common Mistakes

- **Recording only row counts:** ignoring skew, cardinality, row width, and inter-column correlations.
- **Using overly uniform synthetic data:** failing to reproduce hot keys, rare values, and temporal distributions.
- **Measuring across two different snapshots:** row counts and data shift between runs.
- **Not checking statistics:** the optimizer may rely on stale or differing estimates.
- **Ignoring minor versions and drivers:** small changes can still affect engine behavior, protocols, or the plan cache.
- **Looking only at host RAM:** overlooking container quotas, VM limits, and memory pressure.
- **Treating all SSDs as equivalent:** overlooking IOPS, throughput, latency, burst credits, and shared storage.
- **Not measuring the load generator:** the client can become the bottleneck while blame falls on the database.
- **Not controlling cache state:** comparing a cold run against a warm run.
- **Letting background tasks run unrecorded:** backups, vacuum, checkpoints, or batch jobs skew results.
- **Changing multiple factors at once:** making it impossible to isolate the cause of improvement or regression.
- **Cherry-picking the best run:** ignoring variance and measurement reliability.
- **Ignoring correctness:** different data or altered query semantics can produce fast yet non-equivalent results.

## 14. Measurement Environment Control Checklist

- [ ] Defined objective, hypothesis, and the variable to be changed.
- [ ] Recorded data snapshot, row counts, sizes, and key distributions.
- [ ] Verified schema, indexes, partitions, and statistics.
- [ ] Recorded database version/build, extensions, OS, driver, and application versions.
- [ ] Recorded memory, cache, parallelism, connection, and transaction settings.
- [ ] Recorded CPU, RAM, quotas, storage, IOPS, throughput, and latency.
- [ ] Recorded network, load generator placement, and connection pool settings.
- [ ] Fixed workload, parameters, concurrency, and result-fetching method.
- [ ] Documented cache state and warm-up procedure.
- [ ] Recorded background tasks and concurrent load within the measurement window.
- [ ] Saved execution plans, resource metrics, and per-run results.
- [ ] Verified post-measurement environment state and explained any deviations.

## Conclusion

Controlling data, configuration, versions, and resources turns an ad hoc test run into an explainable and reproducible measurement. Data must represent both scale and distribution; configuration must be recorded at the right scope; versions must be detailed enough to identify engine and client changes; and resources must encompass the database, storage, network, and load generator.

When these conditions are recorded and held stable, you can evaluate an SQL, index, or configuration change with trustworthy evidence. When environments must differ, openly document the differences and bound your conclusions. That is how you avoid mistaking true improvement for measurement environment noise.
