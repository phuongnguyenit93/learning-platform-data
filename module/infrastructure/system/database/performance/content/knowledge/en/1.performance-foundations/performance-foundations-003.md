# Limiting Resources: CPU, Memory, Storage, Network, and Concurrency

Database performance depends on how a workload uses finite resources. A query may need CPU for computation, memory to hold intermediate data, storage to read and write data pages, network to exchange results, and at the same time wait for other transactions to release locks or yield access. When one resource becomes the limiting factor, adding resources elsewhere usually does not improve response time.

In the **DATABASE_PERFORMANCE** module, optimization must be grounded in workload measurement, execution plans, statistics, and data access mechanisms. This lesson builds the foundation for identifying CPU, memory, storage, network, and concurrency limits. That understanding helps us choose the right direction when designing indexes, improving SQL, resolving transaction contention, and verifying results after tuning.

After this lesson, learners will be able to:

- Distinguish latency, throughput, concurrency, and wait time.
- Identify symptoms of CPU, memory, storage, network, and transaction lock bottlenecks.
- Select appropriate metrics to test a performance hypothesis.
- Explain why increasing connections or hardware resources does not always make the system faster.
- Establish a process of baseline measurement, controlled adjustment, and post-change re-measurement.

## 1. Performance Is a Resource Allocation Problem

### 1.1. Workload and Resources

A database management system (DBMS) serves many kinds of work: looking up a single record, updating a balance, aggregating reports, writing logs, building indexes, or synchronizing data. Each type of work consumes resources differently.

| Resource | Work Typically Consumed | Observable Signals |
|---|---|---|
| CPU | SQL parsing, planning, joins, sorting, expression evaluation, encryption | Sustained CPU busyness, run queues, CPU-intensive queries |
| Memory | Data page buffers, caches, sorts, hash joins, intermediate data, session connections | Memory pressure, paging, temporary file spills, cache eviction |
| Storage | Data page reads, writes, WAL/redo logs, checkpoints, durable sync | High I/O latency, long device queues, processes waiting on reads/writes |
| Network | Sending statements, returning results, replication, application-to-DBMS communication | High RTT, saturated bandwidth, transferring excessive data |
| Concurrency | Locks, internal latches, scheduling, session and transaction management | Lock waits, deadlocks, connection queues, multiple contending sessions |

Resources are interrelated. A query reading many pages from disk can increase I/O, then use CPU to filter and sort the data. A query returning millions of rows consumes server resources while also saturating bandwidth and application processing time. A transaction holding a lock for a long time can force many other transactions to wait even when CPU and disk capacity remain idle.

Therefore, you need to identify which segment of the processing path is constraining the entire system rather than looking at a single metric in isolation.

### 1.2. Latency, Throughput, and Concurrency

Three concepts must be distinguished:

- **Latency:** the time required for a single request to complete. For a database, you can measure the execution time of a single SQL statement or the total time an application request waits for the result.
- **Throughput:** the number of requests or transactions completed per unit of time, such as queries/second or transactions/second.
- **Concurrency:** the number of work items active simultaneously, including both running work and waiting work.

A system can have high throughput while the latency of certain requests remains large. For example, short queries are processed quickly while a long reporting query consumes substantial resources. Conversely, an individual query may run fast in a single-user test yet slow down sharply when hundreds of transactions access the same record concurrently.

Service time and wait time must also be distinguished. The time a request spends in the system can consist of:

1. Waiting for the application to acquire a connection.
2. Waiting for DBMS scheduling or resources.
3. Waiting for locks or internal latches.
4. CPU execution and reading/writing data.
5. Transmitting results over the network and processing on the application side.

If you only measure SQL runtime in a simple test environment, you may miss connection waits, lock waits, or data transfer time in production.

### 1.3. Little's Law and Queuing Effects

In steady state, Little's Law describes the relationship between the average number of work items in the system, throughput, and the average time an item stays in the system:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of requests in the system.
- \(\lambda\) is the average throughput, measured in requests per second.
- \(W\) is the average time a request stays in the system, measured in seconds.

For example, if the system completes an average of 200 requests/second and each request takes an average of 0.1 seconds, the average number of requests in the system is about 20. If the time rises to 0.5 seconds while throughput remains 200 requests/second, the average number of requests rises to about 100.

This formula does not state what caused the duration to increase. It shows that queue depth and response time are directly related: when work enters the system faster than it can be completed, the number of waiting items grows.

When utilization of a resource approaches its limit, wait time usually grows faster than load increases. For instance, a CPU may serve well at moderate load, but when persistently near saturation, queries must queue waiting to be scheduled. Similarly, storage devices can respond quickly at shallow queue depths yet show sharply higher latency when too many concurrent I/O requests pile up.

Do not use a fixed utilization threshold to conclude a system has a problem. 85% CPU may be normal for a batch processing job, whereas 45% CPU can still accompany high latency if a single core is saturated, the application is CPU-bound, or most time is spent waiting on locks.

### 1.4. Bottlenecks

A bottleneck is the resource or mechanism limiting the completion rate of the entire processing pipeline. Adding capacity to a non-limiting component usually does not increase throughput.

For example:

- If queries must wait on disk reads, adding CPU may not shorten that wait time.
- If multiple transactions wait on a lock for a single row, increasing IOPS does not resolve lock contention.
- If the DBMS returns excessive data over a slow network link, adding server memory may not improve when users receive results.
- If the application opens too many connections, adding even more connections can increase DBMS memory and scheduling overhead.

The bottleneck can shift after optimization. Once disk read time is reduced, CPU may become the next constraint. Therefore, re-measure the entire processing path after every significant change.

## 2. Measure Load Before Concluding

### 2.1. Establishing a Baseline

Before tuning, record the current state over a representative time window. A useful baseline typically includes:

- Request rate and completed transactions per second.
- p50, p95, and p99 latency of critical operations.
- Error, timeout, deadlock, and rejected request counts.
- CPU, memory, storage, and network utilization.
- Active connections, waiting connections, and open transactions.
- Dominant wait event types or wait times.
- Queries consuming the most total time or resources.

Latency percentiles reflect the experience of different request cohorts:

- **p50:** half of all requests complete faster than or equal to this value.
- **p95:** 95% of requests complete faster than or equal to this value; the remaining 5% are slower.
- **p99:** reflects the slowest tail of the distribution and helps surface rare yet high-impact requests.

Do not look only at the average time. A handful of slow queries can be hidden by the average while still driving p99 up sharply.

### 2.2. Test Load Must Resemble Production Load

A test with a single connection repeatedly running one query cannot represent every system. Consider:

- Read-to-write ratio.
- Dataset size and how much data fits in cache.
- Access key distribution: uniform or skewed toward a few hot records.
- Transaction size and number of SQL statements per transaction.
- Concurrent connections and how the application generates bursty load.
- Mix of short queries, long queries, and background tasks.
- Timing of checkpoints, backups, replication, or report runs.

Testing with too small a dataset can allow all data to fit in memory, whereas production frequently reads from storage. Read-only tests also fail to reflect WAL, data write, locking, and checkpoint costs of write-heavy workloads.

Step up load incrementally, hold each load level long enough to observe steady state, then test peak or sustained load where appropriate. Document machine specifications, DBMS version, dataset size, and load-generation method so measurements are reproducible.

### 2.3. Observing Multiple Layers Simultaneously

No single dashboard tells you the exact bottleneck. Combine telemetry from:

- **Application:** connection acquisition time, DBMS call duration, result-reading time, timeouts.
- **DBMS:** statement statistics, execution plans, wait events, locks, caches, and background activity.
- **Operating system or platform:** CPU, RAM, swap, I/O, device queue depth, network traffic.
- **Infrastructure:** container CPU/RAM limits, network disk specs, provisioned IOPS/bandwidth caps, and throttling.

Synchronize clocks across layers if possible. When correlating an application latency spike with DBMS metrics, misaligned timestamps can lead to wrong conclusions.

## 3. CPU: Compute Capacity and Scheduling

### 3.1. What Is CPU Used For?

CPU handles many steps across a query's lifecycle:

- Syntax parsing and statement validation.
- Execution planning and access path selection.
- Comparing, filtering, and transforming values.
- Performing joins, sorts, grouping, and aggregations.
- Checking constraints, evaluating expressions, and performing part of write work.
- Encryption, compression, decompression, and protocol handling.

A query that reads little data can still consume heavy CPU if it evaluates complex expressions across many rows, joins large datasets, or sorts a large result set. Conversely, a simple query may use minimal CPU yet wait on storage or locks most of the time.

### 3.2. Symptoms of a CPU Bottleneck

Signals should be evaluated together:

- Host or DBMS process CPU is high while latency rises.
- Run queue depth or runnable process count increases.
- Certain queries show high total CPU time or process massive amounts of work.
- CPU is high while I/O and lock wait times do not explain the latency.
- One core is maxed out while total host CPU appears moderate, possibly due to parallelism limits or single-threaded processing.

Distinguish DBMS CPU busyness from CPU consumed by the application, background jobs, or other processes on the same host. In container environments, CPU quotas can cause process throttling even when the host CPU graph has not reached 100%. On virtual machines, CPU steal or physical host limits can also interfere.

### 3.3. Remediation Approaches

When evidence shows queries are CPU-bound, look for work that can be eliminated or reduced:

1. Read and process fewer rows using appropriate filter predicates.
2. Select only the columns needed instead of fetching all columns.
3. Inspect execution plans to spot expensive joins, sorts, or data scans.
4. Avoid computing the same expression repeatedly when it can be computed once and reused.
5. Consider indexes when they substantially reduce rows read or processed; indexes also increase write cost and storage footprint.
6. Use batch processing when sending many tiny statements creates heavy per-statement overhead, while keeping batch size within reasonable memory and lock duration limits.
7. Consider parallel queries for suitable tasks after measuring, as parallelism can increase CPU and I/O contention when many queries run concurrently.

Do not blindly add CPU cores or turn parallelism to maximum. If queries are waiting on I/O or locks, adding CPU will not resolve the root cause. If the whole system is already CPU-saturated, increasing parallelism per query can slow down many other requests.

## 4. Memory: Caches, Intermediate Data, and Allocation Pressure

### 4.1. Memory Usage Regions

The DBMS and operating system use memory for multiple purposes:

- **Data buffer cache:** holds recently accessed data and index pages to reduce storage reads.
- **Shared memory:** holds internal structures and memory areas accessible across multiple processes or threads.
- **Per-query working memory:** serves sorts, hash joins, hash aggregates, and intermediate operations.
- **Session/connection memory:** stores session state, transactions, cursors, protocol buffers, and related data.
- **Operating system memory:** file page cache, libraries, processes, and other services.

Names and allocation models for these regions vary across PostgreSQL, MySQL, SQL Server, and other DBMSs. When tuning settings, always consult the exact documentation for the running version.

### 4.2. How Does Caching Reduce I/O?

When a data page is requested, the DBMS may find it in the buffer cache or have to read it from storage. Effective caching reduces read latency and I/O load. However, a high cache hit ratio does not automatically prove the system is healthy:

- A query may repeatedly read a small dataset, yielding a high hit rate while still consuming heavy CPU.
- A first-time reporting query reading a large dataset incurs many cache misses during normal operation.
- Hit ratios may fail to reflect total data volume read, page size, or access cost.
- The buffer may hold stale data while the active workload's working set is continually evicted.

Compare hit/miss counts, actual bytes read, storage latency, and query duration within the same measurement window. Identify the working set—the dataset frequently accessed by the workload—and verify whether memory is sufficient to retain its critical portion.

### 4.3. Symptoms of Memory Pressure

Common signs include:

- The operating system begins swapping or shows heavy paging activity.
- Page faults or page reads rise alongside latency.
- Cache buffers are continually evicted and data must be re-read from storage.
- Sort or hash operations spill to temporary files.
- The DBMS logs memory allocation errors or processes are terminated by the OS.
- Memory consumption climbs with connection count or concurrent queries.

A query may run fast with a single session, but when many queries run sorts or hash joins concurrently, cumulative memory demand can exceed machine capacity. This is why measuring under representative concurrency is essential.

### 4.4. Controlled Memory Tuning

Typical avenues to consider:

- Reduce intermediate data volume by filtering early and avoiding unnecessary joins.
- Check whether queries generate large sorts/hashes or write temporary files.
- Size the DBMS cache based on physical RAM, OS requirements, and other running processes.
- Limit concurrent heavy queries if they compete for the same memory pool.
- Manage the connection pool to avoid creating excessive unnecessary sessions.
- Review batch sizes and query structure to avoid holding too much data in one transaction.

For example, PostgreSQL provides **shared_buffers** for the shared buffer pool and **work_mem** for certain sort/hash operations. **work_mem** can be allocated multiple times within a single query and across many concurrent queries; it is not a single global cap for the entire machine. Therefore, increasing this value without accounting for operator count and concurrency can push total RAM demand past limits.

Never address memory pressure by disabling safety mechanisms, turning off checks, or setting every memory region to maximum. First identify which region is growing, which actor uses it, and what concurrency level triggers peak consumption.

## 5. Storage: Read/Write Latency, IOPS, and Throughput

### 5.1. Three Characteristics to Distinguish

Storage performance is not just disk capacity. Three characteristics commonly require monitoring:

- **I/O latency:** time to complete a single read or write request.
- **IOPS:** number of input/output operations completed per second.
- **Throughput:** amount of data read or written per second, usually measured in MB/s or GB/s.

A device with high sequential throughput may not handle many small random reads well. A disk with high IOPS whose latency spikes when queues grow too long can also slow queries down.

Workload pattern matters greatly. Sequential scanning of a large file typically depends on throughput. Accessing many scattered pages can be limited by IOPS and per-read latency. Transactional writes may have to wait for log data to be durably persisted.

### 5.2. DBMS Storage Operations

Databases routinely read and write multiple categories of data:

- Data pages and index pages.
- Transaction logs such as WAL or redo logs.
- Temporary data for sorts, hashes, or intermediate operators.
- Files for checkpoints, backups, and recovery.
- Monitoring system data or background task files.

In systems requiring durability, a transaction may only be acknowledged after necessary log records are durably flushed. This protects data during crashes but causes write-path storage latency to directly affect commit time.

Checkpoints and background jobs can generate substantial write load. When they coincide with peak hours, I/O latency can climb even if application traffic stays flat.

### 5.3. Symptoms of a Storage Bottleneck

Look for a combination of signals:

- Read or write latency rises precisely when queries slow down.
- I/O queue or device queue depth increases.
- CPU is not correspondingly busy while DBMS processes wait on I/O.
- Pages read from storage rise or heavy temporary data is written.
- Wait events related to page reads, log writes, or sync increase.
- Commit latency rises even though statement computation is minor.

Do not look solely at disk utilization percentage. A device reporting high busyness is not necessarily saturated if latency stays low and queues drain promptly; conversely, a volume with a low IOPS cap can experience high latency even when throughput graphs remain below maximum.

In cloud environments, check volume limits, provisioned IOPS, maximum throughput, burst mechanics, and VM-level limits. Guest OS metrics may differ from underlying storage infrastructure metrics.

### 5.4. Approaches to Reduce I/O Pressure

- Reduce pages read by improving filter predicates, execution plans, and appropriate indexes.
- Avoid reading unnecessary columns or rows.
- Leverage caching when the working set and access patterns permit.
- Reduce redundant writes, repeated updates, or writing the same data multiple times.
- Use reasonable batching to lower per-operation overhead while avoiding oversized transactions.
- Evaluate index impact: indexes accelerate reads in certain cases but add space and update cost on writes.
- Review checkpoint, backup, and background task schedules within DBMS configuration capabilities.
- Upgrade or change storage tiers when metrics prove the constraint lies in device capacity.

Never disable durability syncs or log protection mechanisms just to make production benchmarks run faster. Such changes can cause loss of committed data during a failure.

## 6. Network: Transmission Time and Data Exchange Volume

### 6.1. How Does the Network Affect Queries?

The application and DBMS typically run in separate processes or on separate machines. A request may traverse multiple round-trips: opening a connection, sending a statement, receiving metadata, fetching result chunks, and sending a commit command. When network latency between endpoints is high, repeated small round-trips can accumulate into substantial delay.

Bandwidth matters too. A query returning hundreds of thousands of rows may finish server-side execution relatively quickly yet take a long time to transmit all results to the application. The application side must also decode, cast, and process that data.

Factors to consider:

- RTT (round-trip time) between application and DBMS.
- Available bandwidth and link utilization.
- Packet loss, retransmissions, and latency jitter.
- Payload size sent/received.
- Number of round-trips required per business operation.
- TLS, compression, serialization, and decoding overhead.
- Geographic placement or number of intermediate proxy hops.

### 6.2. Symptoms of a Network Bottleneck

- Application wait time for results far exceeds DBMS execution time.
- Queries return large datasets and completion time scales with result size.
- RTT rises, or packet loss/retransmissions appear during the same period.
- Bandwidth nears saturation or queuing occurs on the network path.
- The application issues many sequential tiny statements when they could reasonably be combined.

Measure connection acquisition, statement dispatch, DBMS execution, and full result retrieval separately. Relying on a single aggregate timer makes it very hard to separate a slow DBMS from a slow network or slow application.

### 6.3. Improvement Approaches

- Query only the required columns and rows.
- Use appropriate pagination or streaming for large results.
- Batch small operations when doing so does not alter transaction semantics.
- Avoid application designs that trigger excessive sequential DBMS calls.
- Use a properly bounded connection pool to reduce connection setup cost without creating uncontrolled load.
- Place application and DBMS in network locations suited to latency requirements and data regulations.
- Enable compression only when transmission savings outweigh CPU cost and compression/decompression latency.

Connection pools enable connection reuse, but do not speed up every query. If the pool is too large, it can push the DBMS into excessive concurrency. If too small, requests may wait for connections even when the DBMS has spare capacity. Measure pool wait time and active sessions to choose limits.

## 7. Concurrency: Locks, Transactions, and Contention

### 7.1. More Sessions Do Not Equal More Useful Work

A DBMS allows multiple sessions to access data concurrently, but sessions can contend for shared resources. They may have to wait for:

- Row locks, table locks, or other object locks.
- Internal latches protecting in-memory DBMS data structures.
- Pool connections or CPU scheduling turns.
- I/O, memory, or log resources.
- Other transactions to finish to preserve consistency.

Increasing connections raises concurrency, but throughput only improves if the system has spare resources and transactions can progress independently. When multiple transactions update the same hot row, adding sessions mainly lengthens the lock queue.

### 7.2. Locks and Deadlocks

Locks protect consistency when multiple transactions read or modify the same data. One transaction may have to wait for a conflicting lock held by another transaction.

For example, two transactions concurrently updating the quantity of the same product:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42;

COMMIT;
~~~

If many concurrent transactions update the row with product_id equal to 42, they may wait on one another to acquire the lock on that row. Adding CPU or IOPS will not eliminate this lock queue.

Deadlocks occur when transactions form a circular wait. For example:

1. Transaction A holds a lock on row X and waits for row Y.
2. Transaction B holds a lock on row Y and waits for row X.
3. Neither transaction can proceed without deadlock detection and cycle breaking.

The DBMS typically detects deadlocks and aborts one transaction to unblock the system. The application needs an error-handling and bounded retry strategy. Unbounded or immediate synchronized retries can amplify load and repeat contention.

### 7.3. Long Transactions and Hot Contention Points

The longer a transaction runs, the longer it can hold locks or session state. Common causes include:

- Calling external services while holding an open transaction.
- Waiting for user input before committing.
- Processing an overly large batch inside a single transaction.
- Executing unnecessary queries after acquiring locks.
- Failing to close transactions when application errors occur.

A handful of frequently accessed rows can become hotspots. For instance, every order request updates a single inventory summary row or a shared counter. In such cases, operation design and data scoping matter more than merely adding hardware.

Potential approaches include:

- Keep transactions short and include only operations requiring atomicity.
- Never wait on network calls or user input while holding locks.
- Access objects in a consistent order to reduce deadlock risk.
- Redesign write hotspots where business rules allow, such as sharding counters or batching updates.
- Choose an isolation level aligned with consistency requirements after understanding read/write behavior and conflict potential.
- Handle deadlock and serialization errors with bounded retries, backoff, and idempotent operations.

Never lower the isolation level just to reduce waits without evaluating the impact on business correctness. The goal is to reduce contention while maintaining the data guarantees the system requires.

### 7.4. Connection Count and Concurrency Limits

Each connection typically carries memory, state, and scheduling costs. A large number of connections can:

- Increase baseline memory consumption.
- Increase context-switching and session management overhead.
- Create many queries competing for CPU, cache, and I/O.
- Increase concurrent transactions and lock wait probability.
- Degrade p95/p99 without increasing throughput.

Determine the concurrency level the DBMS handles efficiently through load testing. The connection pool should be bounded based on DBMS capacity, query profile, and background job needs. An application-side queue may be needed to pace load rather than forwarding every request to the DBMS at once.

## 8. Identifying Bottlenecks from Symptoms

A single metric is rarely enough to draw a conclusion. The table below is a starting point for forming hypotheses and choosing follow-up measurements.

| Observed Symptom | Hypothesis to Test | Further Evidence |
|---|---|---|
| Sustained high CPU, slow queries, low I/O wait | Excessive computation or data processing | Per-process/core CPU, CPU-heavy queries, execution plans |
| Low CPU yet slow queries, high read latency | Storage waits | I/O latency, queue depth, pages read, wait events |
| RAM near full, swap or temp files rising | Memory pressure or too many intermediate ops | RSS, swap, page faults, sort/hash spills, concurrent queries |
| DBMS executes fast but application receives results slowly | Network, returned payload size, or app-side handling | RTT, bytes transferred, time to read full result, decoding time |
| Many sessions waiting on locks, rising deadlocks | Transaction contention or hotspots | Lock-holding sessions, involved statements, transaction duration |
| Pool exhausted while DBMS is not saturated | Pool too small, long transactions holding connections, or leaks | Pool wait, connection borrow/return duration, open transactions |
| Adding connections does not raise throughput, p99 worsens | Concurrency overload or growing queues | Throughput vs. concurrency, CPU, I/O, lock waits |
| Slow commit while query work is short | Waiting on durable log writes or storage | Commit latency, WAL/redo log, fsync and write I/O |

### 8.1. A Practical Diagnostic Sequence

Suppose an API's p95 rises from 80 ms to 450 ms after traffic doubles. Instead of immediately concluding the server lacks CPU, check in sequence:

1. Confirm whether request volume, query types, and data sizes changed.
2. Compare connection acquisition wait time against DBMS call duration.
3. Check whether the DBMS spends most of its time on CPU, I/O, or lock waits.
4. Correlate storage latency, RAM usage, swap, and network metrics over the same interval.
5. Identify which queries or transactions contribute most to total time.
6. Formulate a testable hypothesis, e.g.: "read queries are waiting on I/O because the working set exceeds the buffer cache."
7. Test a narrowly scoped change and re-measure under equivalent load.

If CPU is only 35%, that does not rule out a CPU bottleneck: one core may be saturated or a container may be throttled. If I/O wait is low, that does not prove storage is trouble-free either: inspect DBMS wait events, device latency, and how the platform reports metrics. Use multiple telemetry sources to cross-check.

### 8.2. Observation Examples in PostgreSQL

The following examples use PostgreSQL to illustrate combining metrics. View names, columns, and observability features can differ by version; check documentation for your exact version and verify permissions before running on production systems.

View the distribution of states and wait types across active sessions:

~~~sql
SELECT
    state,
    wait_event_type,
    wait_event,
    count(*) AS sessions
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

Find sessions waiting on locks:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE wait_event_type = 'Lock'
ORDER BY xact_start NULLS LAST;
~~~

If the **pg_stat_statements** extension is installed and enabled, you can locate statements with significant total execution time or temporary spill volume:

~~~sql
SELECT
    calls,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    round(mean_exec_time::numeric, 2) AS mean_exec_ms,
    shared_blks_read,
    temp_blks_written,
    left(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Inspect the plan of a representative query:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 123
ORDER BY created_at DESC
LIMIT 50;
~~~

**EXPLAIN ANALYZE** actually executes the statement. Run it only on appropriate queries and environments; for write statements, understand the impact and how transactions are managed. **BUFFERS** reveals buffer cache activity, though it does not replace OS- or storage-tier metrics.

On Linux, utilities such as **vmstat**, **iostat**, and **sar** can complement visibility into memory, CPU, storage devices, and network. For example:

~~~bash
vmstat 1
iostat -xz 1
sar -n DEV 1
~~~

These commands must be run with appropriate privileges and installed tools. On Windows or cloud platforms, use equivalent monitoring tools. What matters is capturing metrics from the same time window as the slow queries, not the name of a specific utility.

## 9. Process for Verifying a Performance Change

A change is only meaningful when results are compared against a baseline under equivalent conditions. Recommended process:

1. **State the symptom:** identify which operation is slow, which percentile increased, since when, and under what load profile.
2. **Form a hypothesis:** specify the suspected resource or mechanism and which metrics will confirm or refute it.
3. **Record the baseline:** save configuration, data, concurrency level, throughput, p50/p95/p99, errors, and resource metrics.
4. **Pick a small change:** adjust one isolatable factor, such as a query predicate, index, pool size, or background task schedule.
5. **Re-run the same load:** use the same data, access distribution, and concurrency; if conditions differ, document them explicitly.
6. **Compare across dimensions:** query time, throughput, p95/p99, CPU, RAM, I/O, network, locks, and errors.
7. **Check for side effects:** a new index may increase write time; large batches may hold locks longer; raising sort memory may exhaust RAM under concurrency.
8. **Keep or roll back:** retain the change only when gains are verified and correctness, durability, and stability requirements remain satisfied.

Example results table:

| Metric | Before Tuning | After Tuning | Notes |
|---|---:|---:|---|
| Throughput | 180 tx/sec | 225 tx/sec | Increased ~25% |
| p50 | 42 ms | 35 ms | Improved |
| p95 | 210 ms | 125 ms | Clear improvement |
| p99 | 620 ms | 390 ms | Tail latency still needs monitoring |
| Average CPU | 72% | 78% | Rose due to processing more work |
| I/O read latency | 14 ms | 8 ms | Read wait time decreased |
| Deadlocks | 0 | 0 | None observed during test run |

Numbers in the table are illustrative examples, not universal target thresholds. Good results must be judged against service objectives, load variability, and observation duration. If throughput rises while p99 breaches targets or errors increase, the change may not be suitable.

### 9.1. Capacity Evaluation and Headroom

A system should not operate continuously near its limits if traffic can spike or background jobs exist. Consider:

- Average load, peak load, and growth rate.
- Hourly, daily, seasonal, or campaign-driven fluctuations.
- Remaining capacity during backups, checkpoints, reporting, and maintenance.
- Remaining capacity if a node or availability zone fails.
- Effective limits of CPU, RAM, IOPS, throughput, and connections.
- Time required to scale resources or throttle load.

Headroom should be based on workload patterns and service objectives. A transactional system with unpredictable bursts requires different throttling and scaling than a scheduled analytics system. Never size capacity solely from average utilization.

## 10. Combined Scenario

An e-commerce system has an order confirmation endpoint. During a promotional campaign, requests surge and p99 rises from 300 ms to over 2 seconds. Operations proposes adding CPU and raising the connection limit.

Before making changes, the engineering team measures:

- Host-wide CPU fluctuates around 50%, with no clear signs of throttling.
- Storage read latency is steady.
- Sessions waiting on locks climb rapidly.
- Many transactions concurrently update a single inventory row of a best-selling product.
- Some transactions hold locks for a long time because the application makes an external service call before committing.

These measurements support a hypothesis of lock contention and long transactions. Adding CPU or connections will not solve the hotspot; in fact, more sessions could lengthen the queue further.

The team can test actions in order:

1. Move the external service call outside the transaction lock window, after redesigning the business workflow to preserve consistency.
2. Shorten transactions and keep only essential statements inside the atomic scope.
3. Reconsider how inventory updates are structured to reduce contention on a single hot row, if the data model and inventory rules permit.
4. Add bounded retry handling for conflict or deadlock errors, with backoff and idempotency guarantees.
5. Re-run the test with the same hot-product distribution, concurrency level, and load duration.

After the change, the team must verify p99, throughput, lock waits, deadlocks, and inventory accuracy. If p99 drops yet orders can oversell stock, that is not a valid optimization. This scenario demonstrates why understanding data access and transaction mechanics is vital before adding hardware.

## 11. Common Misconceptions

**"CPU is not at 100%, so CPU cannot be the bottleneck."**  
A single core, thread, or container quota may have hit its ceiling. Check per-core usage, per-process usage, run queues, and throttling.

**"High cache hit means queries are fast."**  
Hit rate does not reveal total CPU cost, volume of data processed, lock time, or access frequency. Also examine duration, read volume, and wait events.

**"The disk still has free space, so storage cannot be bottlenecked."**  
Capacity and performance are distinct properties. IOPS, throughput, latency, and queue depth reflect I/O serving capability.

**"More connections always yield higher throughput."**  
More connections increase concurrency and management overhead. Once resources or locks are saturated, adding connections only grows queues.

**"If a query is fast on a dev machine, it will be fast in production."**  
Data volume, cache state, session count, network latency, storage configuration, and background load can differ dramatically.

**"Optimizing the SQL statement alone is enough."**  
User-perceived latency can also stem from the connection pool, locks, storage, network, or application processing. Measure the entire path.

**"Increasing memory settings always improves performance."**  
Memory allocated across many sessions and operations adds up. Over-allocation can trigger swapping or OOM kills, slowing the system down.

## 12. Conclusion

CPU, memory, storage, network, and concurrency are interconnected parts of the same database processing path. A slow query may result from computation, reads/writes, data transfer, or waiting on other transactions. Bottlenecks usually become clear when application, DBMS, and infrastructure metrics are placed side by side over the same time window.

A repeatable approach is to measure representative load, record a baseline, state a concrete hypothesis, validate with metrics, make a controlled change, and re-measure. Only after pinpointing the true constraint can you pick the right measure: improving SQL or indexes, reducing intermediate data, tuning memory, cutting I/O, optimizing network round-trips, shortening transactions, or throttling concurrency.

## Self-Check Questions

1. Why can throughput stay flat while p95 and p99 increase sharply?
2. A machine shows 40% overall CPU, yet queries remain slow. Which signals would you inspect before ruling out CPU?
3. Distinguish IOPS, storage throughput, and I/O latency. In which scenario is each metric most informative?
4. Why can increasing work_mem or connection count without accounting for concurrency lead to out-of-memory issues?
5. A group of queries waits on locks while CPU and I/O remain low. What issue does that suggest?
6. The application measures API latency at 900 ms, while the DBMS reports query execution time at 100 ms. Which time segments should be inspected?
7. When verifying a performance change, why must you keep data, load distribution, and concurrency constant?
8. Give an example where an index reduces read time while increasing write cost.

An optimization can be considered verified when repeated measurements demonstrate improved latency or throughput targets, load remains stable, errors do not rise, and correctness, consistency, and durability guarantees remain intact.
