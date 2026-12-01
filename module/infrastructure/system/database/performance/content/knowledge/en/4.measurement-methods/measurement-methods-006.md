# Measuring Concurrent Load Instead of Extrapolating from a Single Run

An SQL statement running fast with a single connection does not prove that the system will respond well when dozens or hundreds of transactions operate simultaneously. As concurrent load rises, queries begin sharing CPU, memory, caches, storage devices, network bandwidth, and data locks. Wait times can surge rapidly even when the isolated processing time of each statement remains nearly unchanged.

In the **DATABASE_PERFORMANCE** module, performance optimization must be grounded in measuring load, execution plans, statistics, and data access mechanisms. The **Measurement Methods** chapter helps learners design repeatable concurrency tests, distinguish closed and open workloads, track latency across percentiles, locate saturation points, and interpret results in connection with SQL, indexes, I/O, memory, and transaction contention.

After this lesson, learners will be able to:

- Explain why a single isolated run does not represent performance under real load.
- Design test loads with multiple sessions, multiple transaction types, and appropriate data distributions.
- Distinguish closed and open load-generation models and understand how each affects results.
- Measure throughput, p50, p95, p99, errors, wait times, and resource utilization.
- Recognize saturation points and signs indicating load is bounded by CPU, memory, storage, network, or locks.
- Compare two configurations under equivalent conditions and write reproducible reports.

## 1. Why Must You Measure Concurrent Load?

### 1.1. A Single Run Answers Only Part of the Question

When running a query once, you typically observe the request's completion time under specific conditions: low session count, the cache state at that moment, data currently resident in memory, and current background load. This measurement is useful for checking syntax, inspecting execution plans, or estimating baseline cost, but it cannot answer how the system behaves when many users access it concurrently.

For example, a query looking up orders by customer might take 12 ms when run alone. When 80 sessions run concurrently, response time might rise to 180 ms as sessions contend for CPU, read from the same storage device, wait on locks, or queue for a connection. The time increase does not necessarily mean the query's execution plan changed; the cause may lie in queueing and shared resources.

A single measurement is also easily skewed by:

- Cache recently warmed by a preceding query.
- Test data too small, so it almost always fits in RAM.
- Background processes that just finished or happened to be active.
- Pre-opened connections, whereas the real application must wait to open or acquire connections from a pool.
- Load test hardware configured differently from production.
- A single run coinciding with unusually low or high network latency.
- The measured query omitting the full business transaction.

Therefore, separate two questions: how long an operation takes when resources are free, and how well the system serves many operations simultaneously.

### 1.2. Concurrent Load Alters the Execution Path

Connected sessions share many components. As the number of active sessions grows, the following effects can emerge:

- The CPU must schedule more work; queries may wait to receive processing slices.
- Memory consumption for caches, sorts, hash joins, and session state grows with load.
- Simultaneous read/write requests lengthen I/O queues.
- Sessions updating the same row or row group may wait on locks.
- Large connection counts increase session management and context-switching overhead.
- Application and DBMS must transfer more data over the network.
- One long-running query may hold resources or locks while short queries wait.

Consequently, response time under load is the combined sum of service time and wait time. Looking only at execution time in a lone run misses this crucial portion.

### 1.3. Distinguishing Latency, Throughput, and Concurrency

Three foundational metrics must be tracked together:

| Concept | Meaning | Example |
|---|---|---|
| Latency | Time required for one request to complete | One transaction takes 120 ms |
| Throughput | Number of requests or transactions completed per unit time | 450 transactions/second |
| Concurrency | Number of active or waiting tasks at the same time | 32 clients issuing transactions |

High throughput does not mean every request is fast. A system can complete many transactions per second while a subset of requests still waits a long time. Conversely, low latency in a single-client test does not prove the system can sustain high throughput as load rises.

Clearly specify the unit and scope of each metric. "Query time" may mean DBMS execution time for one SQL statement, whereas "transaction time" spans multiple statements and commit. "API time" may also include pool wait time, application processing, and result transmission.

### 1.4. Little's Law and Work in the System

In steady state, Little's Law describes the relationship between average work items in the system, completion rate, and the time each item spends in the system:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests currently in the system.
- \(\lambda\): throughput, measured in requests per second.
- \(W\): average time each request spends in the system, in seconds.

For example, if a system completes 100 transactions/second and each transaction takes an average of 0.2 seconds, the average number of transactions in the system is approximately 20.

This relationship helps estimate the concurrency required to sustain a target throughput. However, it does not tell you the maximum concurrency the DBMS can handle efficiently. Once load exceeds serving capacity, wait times grow, in-flight requests pile up, and the system can enter overload.

If the application has think time between transactions, or a client issues the next transaction only after the previous finishes, distinguish DBMS processing time from client wait or idle time. Never apply a single concurrency number across all load models.

## 2. Designing Representative Test Loads

### 2.1. Start from Business Behavior

A useful test simulates the operations the system must actually serve. For a retail application, load might include:

- Reading product lists and product details.
- Searching orders by ID or customer.
- Adding items to a shopping cart.
- Confirming orders and decrementing inventory.
- Updating payment status.
- Background aggregation or data synchronization tasks.

Do not pick an easy-to-run query and use it to represent the entire system. Read/write ratios, result sizes, SQL statement counts per transaction, and data contention levels can completely change load characteristics.

Identify the key operation groups, then assign weights based on observed proportions or testing targets. For example, a scenario might consist of 70% catalog reads, 20% order lookups, and 10% order-creation transactions. This is merely an illustrative setup; real ratios should come from logs, APM, DBMS statistics, or business requirements.

### 2.2. Test Data Must Reflect Real Scale and Distribution

Data size and distribution directly impact caching, execution plans, pages read, and lock contention.

Consider:

- Total row counts and table sizes.
- Cardinality of filter and join columns.
- Whether data distribution is uniform or skewed toward certain values.
- Ratio of new, old, and frequently updated records.
- Access ratio to hot records.
- Index sizes relative to available memory.
- Data growth rate during the test window.

For example, generating 100,000 accounts with uniform access frequency differs from real load where most transactions target a few popular accounts or products. Skewed distributions can trigger hot locks and distort results if test data fails to reflect them.

Test data must also be large enough to exhibit expected storage behavior. If entire tables and indexes fit neatly in cache, measurements can underestimate read costs for environments whose working set exceeds RAM.

### 2.3. Model Transactions Instead of Just Listing SQL Statements

A business flow typically involves multiple SQL statements inside a single transaction. Measuring each statement individually misses inter-statement delays, commit overhead, locks held throughout the transaction, and access-order effects.

For example, confirming an order may include:

1. Reading cart details.
2. Checking and updating inventory.
3. Inserting the order and order line items.
4. Writing payment status or a pending-payment record.
5. Committing the transaction.

When measuring, know which statements share the same transaction, which operations may wait on locks, and what occurs outside the DBMS. If the application calls a payment service while a transaction remains open, lock hold times can far exceed SQL execution time.

Each operation group should have a clear definition: input data, statement count, transaction boundaries, success criteria, returned output, and error handling.

### 2.4. Keep Test Conditions Reproducible

Results are comparable only when you know the exact conditions that produced them. Record:

- DBMS version and relevant configuration.
- CPU, RAM, storage type, IOPS limits, and network.
- Application, driver, and connection pool versions.
- Data sizes, index states, and optimizer statistics.
- Transaction scripts, read/write ratio, and key distributions.
- Client count, load-generator threads, and load-generation model.
- Warm-up duration, measurement duration, and sampling intervals.
- Background jobs running during measurement.
- Configuration changes between test runs.

If one trial uses cached data while another starts with a cold cache, the two results cannot be treated as an apples-to-apples comparison. Explicitly decide whether you are measuring warm cache, cold cache, or both.

## 3. Load-Generation Models: Closed vs. Open

Two common models are closed workloads and open workloads. Picking the wrong model can lead tests to false conclusions about load capacity.

### 3.1. Closed Load: Clients Wait Before Sending the Next Request

In a closed load model, each client sends a request, waits for it to complete, possibly pauses for think time, and then sends the next request.

For example, 20 virtual clients continuously execute transactions. If a transaction takes 50 ms, each client can issue many transactions per second. If transactions slow down to 500 ms, each client automatically slows its request rate because it is waiting for results.

Characteristics of closed load:

- Client count stays relatively fixed.
- Request generation rate depends on completion time.
- When the DBMS slows down, new arrival rate drops automatically.
- Suitable for simulating user groups or workers that always wait for a response before taking the next action.

Closed load is useful for understanding how the system behaves with a fixed number of clients. However, it can mask overload: when the DBMS slows down, fewer new requests arrive, preventing queues from growing as fast as they would under real traffic with an independent arrival rate.

### 3.2. Open Load: Requests Arrive at a Predetermined Rate

In an open load model, the load generator dispatches requests according to a predetermined schedule or arrival rate, without waiting for prior requests to finish before deciding when to send the next one.

For example, a system receives 300 requests/second while each takes 100 ms on average. When the DBMS slows down to 400 ms while arrivals remain at 300 requests/second, the number of queued/in-flight requests can surge dramatically.

Characteristics of open load:

- Arrival rate is controlled independently of completion rate.
- Useful for simulating APIs or systems receiving continuous request streams.
- Clearly exposes queue buildup when serving capacity falls below arrival rate.
- Requires a load generator powerful enough to maintain the schedule and record delayed or dropped requests.

If the load generator lacks CPU, network, or worker threads to sustain the target rate, the test no longer produces the designed load. Track both target request rate and actual dispatched request rate.

### 3.3. Comparing the Two Models

| Property | Closed Load | Open Load |
|---|---|---|
| Request generation | Client waits for completion before sending next | Follows a fixed schedule or arrival rate |
| Client count | Typically fixed | May require many workers to sustain the rate |
| When system slows down | New send rate typically drops | Arrival rate continues per schedule |
| Queueing | Partially masked by client self-throttling | Queue buildup is easily observed |
| Use when | Simulating clients in a request-response loop | Simulating independent incoming traffic streams |
| Interpretation risk | Underestimates latency under overload | Load generator falling behind schedule skews results |

Neither model fits every goal. If the real application is a pool of workers running in tight loops, closed load may approximate that behavior. If requests arrive from users or external systems at independent rates, open load generally reflects incoming pressure better.

### 3.4. The Coordinated Omission Phenomenon

A common pitfall with closed load is coordinated omission. When one request takes a long time, the waiting client does not dispatch subsequent requests on the expected schedule. The measurement tool records only requests actually sent, failing to capture all the scheduled moments when new requests would have arrived during the stall.

As a result, measured latency can look far more optimistic than what a steady stream of arriving requests would experience. For example, if a client is scheduled to send a request every 20 ms but one request takes 500 ms, a naive closed-load test might record only one request during that stall. It fails to show how the wave of requests arriving over those 500 ms would have queued up.

To reduce bias:

- Choose a load model matching the real arrival mechanism.
- When using open load, record both scheduled send time and actual send time.
- Track delayed, skipped, or off-schedule requests.
- Use tools supporting coordinated omission correction when appropriate.
- Clearly document latency sampling methods and measurement limitations.

Never simply compare two p99 numbers if the load-generation model and latency recording method differ.

## 4. Stepping Up Concurrency Incrementally

### 4.1. Finding the Load Curve and Saturation Point

A test should observe the system across multiple load levels rather than picking an arbitrary client count. You can start at 1 client, then step up to 2, 4, 8, 16, 32, and continue according to environment capacity.

At each step, hold long enough for metrics to stabilize and record:

- Requests or transactions actually completed per second.
- p50, p95, and p99.
- Errors, timeouts, and failed transactions.
- CPU, memory, I/O, and network.
- Active sessions, waiting sessions, and pool wait time.
- Lock waits, deadlocks, and long-running transactions.
- Queues at the load generator and application layers.

A system typically exhibits a low-load region with flat latency, a scaling region where throughput rises nicely, and then a saturation region. In the saturation region, adding clients yields little or no throughput gain while latency and errors spike rapidly.

<escape>Conceptual diagram:</escape>

~~~text
Throughput
   ^
   |                         __________
   |                    ____/
   |                ___/
   |            ___/
   |        ___/
   |_______/
   +------------------------------------> Concurrent load
          scaling region     saturation region

Latency
   ^
   |                                  /
   |                               __/
   |                            __/
   |                         __/
   |________________________/
   +------------------------------------> Concurrent load
          stable region      latency spikes rapidly
~~~

This is a conceptual illustration, not measurements from any specific DBMS. Actual curves vary depending on read/write mix, caching, hardware, locking levels, and how the application drives load.

### 4.2. Do Not Confuse Client Count with Running Queries

Virtual client count does not necessarily equal the number of queries actively executing inside the DBMS. A client may be:

- Waiting for a response.
- Pausing during think time.
- Waiting to acquire a connection from the pool.
- Processing data in application code.
- Waiting on the network.
- Executing SQL.
- Between statements inside a transaction.

Thus, when someone says "test 100 concurrent users," clarify whether 100 means virtual clients, in-flight requests, DBMS connections, or truly active transactions. These quantities are distinct.

A connection pool adds another throttling layer. For instance, 100 application clients might share 20 DBMS connections. In that case, 80 clients may wait on the pool even if the DBMS still has headroom. If the pool has 200 connections, the DBMS can receive more concurrent queries and develop resource contention. Measure both pool wait time and actual active DBMS sessions.

### 4.3. Stepping Up Load and Holding Steady Windows

A test sequence might consist of:

1. Run a low-load check to verify scripts and result correctness.
2. Step concurrency up through chosen levels.
3. At each step, allow warm-up time for caches, connection pools, and related components to stabilize.
4. Start the measurement window after warm-up.
5. Hold load long enough to observe trends and periodic background activity.
6. Ramp down load gracefully and wait for the system to return to baseline.
7. Repeat critical levels to check variance.

Do not mix warm-up metrics into the main measurement window when comparing steady states. However, warm-up is part of real-world experience if the system restarts frequently or caches are cooled; in that case, measure the cold-start scenario separately.

### 4.4. Separating Steady-Load Tests and Burst Tests

These two scenarios answer different questions:

- **Steady load:** how well does the system serve a consistent traffic rate over an extended period?
- **Burst load:** how does the system react when traffic surges rapidly for a short window and then subsides?

A system may handle steady load well yet struggle when many requests arrive simultaneously because connection pools, queues, or autoscaling take time to react. Conversely, a system may absorb a short burst using buffers while failing to sustain that load long-term.

Explicitly record ramp-up time, hold time, and ramp-down time. Measuring only a brief snippet can miss checkpoints, background jobs, or gradual queue growth.

## 5. Measuring Latency and Throughput Properly

### 5.1. Use Percentiles Instead of Averages Alone

Average latency is helpful for general trends, yet it can hide a small group of very slow requests. Record at least:

- **p50:** median; half of requests are faster than or equal to this value.
- **p90 or p95:** reflects requests slower than the majority of users.
- **p99:** captures the slow tail, often useful for spotting intermittent queueing or contention.
- **Maximum value:** can signal incidents or outliers, though it is highly sensitive to a single sample.

Example:

| Load Level | Throughput | p50 | p95 | p99 |
|---:|---:|---:|---:|---:|
| 8 clients | 120 tx/s | 18 ms | 35 ms | 70 ms |
| 16 clients | 230 tx/s | 22 ms | 48 ms | 95 ms |
| 32 clients | 390 tx/s | 35 ms | 110 ms | 260 ms |
| 64 clients | 405 tx/s | 95 ms | 620 ms | 1,800 ms |

These figures merely illustrate a system entering saturation: going from 32 to 64 clients yields almost no throughput increase while p95 and p99 climb sharply. Do not use these values as standard thresholds for other systems.

### 5.2. Measure on Both the Client Side and DBMS Side

User-perceived wait time often differs from DBMS SQL execution time. A single request may pass through:

1. Waiting to acquire a connection from the pool.
2. Sending the request over the network.
3. Waiting for DBMS scheduling.
4. Waiting on locks or resources.
5. Executing the SQL statement.
6. Waiting for commit and durable log writes.
7. Returning results to the application.
8. Decoding and processing results in the application.

If the DBMS reports an SQL statement ran in 30 ms while the application logs 250 ms for the transaction, find where the remaining time went. Never add or compare metrics with different scopes without clarifying start and end boundaries.

Record timestamps or traces per request/transaction alongside aggregated DBMS and OS statistics. With sufficient volume, group metrics by operation type or query fingerprint to avoid looking only at one grand total.

### 5.3. Record Errors and Incomplete Requests

A test can show low latency simply because slow requests timed out or were excluded from measurements. Therefore, report:

- Total expected requests.
- Requests actually dispatched.
- Successfully completed requests.
- Business errors, DBMS errors, and connection errors.
- Timeouts, retries, and aborted transactions.
- Requests missed from the schedule or excluded from statistics.

Throughput must be clearly defined as successful transactions or attempted operations, and whether retries are counted. For write workloads, failed or retried transactions can generate heavy load despite producing no valid business output.

### 5.4. Sampling Windows and Aggregation Methods

Per-second metrics can fluctuate wildly. Choose a sampling interval suited to your goal and keep aggregation consistent when comparing. For instance, store throughput and latency in 10-second windows alongside whole-run percentiles.

Never average per-window p95 values and call that the overall p95. Percentiles are not simply additive. To obtain overall percentiles, compute them over the full sample set or use mergeable histograms. When only windowed data exists, clearly present them as per-window percentiles and state how windows were summarized.

Also store sample counts per window. A p99 computed from a few dozen requests is far less stable than a p99 from hundreds of thousands of requests.

## 6. Identifying Resource Limits Under Load

As concurrency rises, correlate the throughput/latency curve with resource metrics and wait events. No single metric suffices for a diagnosis.

### 6.1. CPU Signals

- CPU approaches limits at the same time latency increases.
- Runnable queue or CPU throttling rises.
- Specific queries show high cumulative CPU time.
- CPU rises while I/O and lock wait times do not explain the latency.

Inspect per-process and per-core utilization if possible. Moderate host-wide CPU does not rule out a single core or quota being saturated.

### 6.2. Memory Signals

- Available RAM drops sharply while swap or page faults rise.
- Cache hits/misses shift alongside read duration.
- Sorts/hashes generate large amounts of temporary data.
- Memory demand grows rapidly with session count or heavy queries.

A single run may not expose memory issues because only one sort runs. When many similar operations run concurrently, cumulative memory allocations can create pressure.

### 6.3. Storage Signals

- Read/write latency and I/O queues grow.
- Throughput or IOPS hits volume or device limits.
- DBMS waits on page reads, log writes, or fsync/synchronization.
- Commits are slow even though update statements perform minimal computation.

Distinguish random reads, sequential scans, log writes, and data writes. The same throughput figure can yield vastly different latencies depending on I/O pattern.

### 6.4. Lock and Transaction Contention Signals

- Sessions waiting on locks increase with concurrency.
- Deadlocks or serialization failures increase.
- Transactions hold locks for long durations.
- Specific keys or data rows become hotspots.
- Throughput plateaus even though CPU and I/O are not saturated.

If lock waits dominate execution time, adding CPU or storage typically does not lift the ceiling. Inspect which transactions hold locks, which wait, and the order in which objects are accessed.

### 6.5. Network and Load-Generator Signals

- DBMS finishes statements quickly, yet client time to receive results is high.
- RTT, retransmissions, or bandwidth saturation increases.
- Load generator hits CPU, network, or socket limits.
- Actual request rate falls below configured target rate.

If the load generator is the bottleneck, tests will underestimate DBMS capacity. Monitor resources on the load generator, application tier, and database server alike.

## 7. Running Tests with PostgreSQL and pgbench

### 7.1. Role of pgbench

`pgbench` is a benchmarking tool bundled with PostgreSQL. It can initialize sample data and drive transactions with configurable client counts, thread counts, and durations. It is well suited for exploring trends under load and testing changes in the same environment.

`pgbench` does not automatically simulate every application workflow. Its default scripts may not reflect your read/write ratio, hot data skew, long transactions, or real connection pool behavior. Understand the workload being executed before interpreting numbers.

### 7.2. Initializing Test Data

Example creating a sample dataset with scale factor 10:

~~~bash
pgbench -i -s 10 -h localhost -U bench_user performance_db
~~~

Initialization can create or modify benchmark tables in the target database. Run it only against a test database prepared for this purpose. Scale factor determines dataset size and should be chosen to match your measurement goal.

### 7.3. Ramping Client Count

Run a test with 8 clients, 2 threads for 180 seconds:

~~~bash
pgbench -c 8 -j 2 -T 180 -P 10 -r -h localhost -U bench_user performance_db
~~~

Then repeat with other client counts, such as 16, 32, and 64. Keep the database, script, duration, configuration, and data state identical when comparing. Flags:

- **-c**: number of simulated clients.
- **-j**: number of `pgbench` worker threads.
- **-T**: run duration in seconds.
- **-P**: progress reporting interval.
- **-r**: report per-statement latencies in the script.

Options and output formats may vary by PostgreSQL version. Check the help output for your installed version before running in a specific environment.

### 7.4. Driving Load at a Target Rate

`pgbench` supports throttling transaction generation to a target rate using the **-R** flag. Example:

~~~bash
pgbench -c 32 -j 4 -T 300 -R 200 -P 10 -r -h localhost -U bench_user performance_db
~~~

This example targets 200 transactions/second over 300 seconds with 32 clients and 4 worker threads. Inspect the report to verify actual rate achieved, latency, and transactions lagged or skipped behind schedule. Setting a target rate does not guarantee the generator or DBMS can achieve it.

Comparing closed-load tests against rate-limited tests reveals the difference between "32 clients working continuously" and "requests arriving at 200 transactions/second."

### 7.5. Using Custom Scripts for Workloads

You can create a script file for a specific transaction type. The following example simulates reading an account balance and then updating that account:

~~~sql
\set account_id random(1, 100000)

BEGIN;

SELECT balance
FROM accounts
WHERE account_id = :account_id;

UPDATE accounts
SET balance = balance + 1
WHERE account_id = :account_id;

COMMIT;
~~~

Run the script with the **-f** flag:

~~~bash
pgbench -f account-workload.sql -c 24 -j 4 -T 240 -P 10 -r -h localhost -U bench_user performance_db
~~~

This script is only a structural example. Tables, columns, constraints, and data must exist in the test database. If you want to measure lock contention, design the `account_id` distribution to cover both uniform access and cases where many clients hit a hot subset of accounts. Document this distribution in the report.

### 7.6. Combining with DBMS Metrics

While `pgbench` drives load, observe session counts, states, and wait events. Example:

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

If the `pg_stat_statements` extension is available, inspect queries contributing the most total time or generating the most temporary data. Combine these statistics with `pgbench` reports to distinguish transactions slowed by an expensive SQL statement from transactions slowed by lock or resource waits.

`pgbench` provides client-side load metrics; `pg_stat_activity` and statistics views provide visibility inside PostgreSQL. OS and storage metrics supply evidence on CPU, RAM, and I/O. Collect all metrics over the same time window for accurate correlation.

## 8. Example of Designing and Interpreting a Load Test

### 8.1. Context

An ordering service has three operation groups:

| Group | Assumed Share | Characteristics |
|---|---:|---|
| Browse catalog | 65% | Read-heavy, low contention |
| Lookup order | 25% | Read by customer and timestamp |
| Confirm order | 10% | Multi-table writes, inventory updates |

The goal is to determine how many transactions/second the system can sustain before latency breaches service targets. The engineering team prepares a sufficiently large dataset, sets up test indexes, and builds a script covering all three operation groups.

### 8.2. Test Plan

- Run a functional sanity check with 1 client to validate scripts and data.
- Warm up the system for 2 minutes.
- Test levels of 8, 16, 32, 48, and 64 clients.
- Hold each level for 5 minutes after warm-up.
- Record throughput, p50, p95, p99, errors, and timeouts.
- Collect CPU, RAM, I/O, wait events, connection counts, and pool wait time.
- Repeat the 32, 48, and 64 levels to confirm trends.
- Execute a separate burst scenario to evaluate sudden load-spike absorption.

Durations and load levels here are illustrative only. Real environments must pick values based on observed traffic, infrastructure limits, and service targets.

### 8.3. Hypothetical Results

| Clients | Successful Throughput | p50 | p95 | p99 | Lock Waits |
|---:|---:|---:|---:|---:|---|
| 8 | 150 tx/s | 20 ms | 42 ms | 85 ms | Low |
| 16 | 285 tx/s | 24 ms | 58 ms | 120 ms | Low |
| 32 | 470 tx/s | 38 ms | 145 ms | 310 ms | Rising |
| 48 | 485 tx/s | 82 ms | 510 ms | 1,400 ms | High |
| 64 | 490 tx/s | 140 ms | 980 ms | 2,600 ms | Very high |

These hypothetical figures show throughput barely increasing from 32 to 64 clients while p95, p99, and lock waits surge sharply. If CPU still has headroom and I/O is not saturated, the team should investigate whether order-confirmation transactions are contending on hot inventory rows.

One way to verify is running the same workload while changing key distribution: one run accessing products uniformly, another concentrating on popular products. If lock waits surge sharply in the concentrated run, the data supports the hot-spot hypothesis. This finding may prompt revisiting inventory update or transaction design.

### 8.4. Do Not Conclude from a Single Run

Suppose the first run at 32 clients yields a p95 of 145 ms while the second run yields 210 ms. Before concluding the configuration is unstable, check:

- Whether cache state was identical.
- Whether checkpoints, autovacuum, backups, or background tasks ran during one of the runs.
- Whether the load generator was running other processes.
- Whether connections were pre-established or created during the measurement window.
- Whether data and key distributions matched.
- Whether errors or retries altered the actual amount of work performed.

If two runs lack equivalent conditions, document the differences and re-run. Never pick the best run out of multiple measurements to represent performance.

## 9. Comparing Before and After Optimization

### 9.1. Change One Verifiable Factor

When evaluating a new index, SQL rewrite, or pool setting, isolate the impact:

1. Record a baseline with fixed workload and data.
2. Save execution plans and relevant statistics.
3. Change one primary factor.
4. Re-run the exact same script and load levels.
5. Compare throughput, latency percentiles, errors, and resources.
6. Check other impacted operations.
7. Repeat measurements at critical load levels.

If you simultaneously change indexes, memory, connection limits, and transaction structure, it becomes difficult to tell which factor caused the outcome. When changes cannot be separated, explicitly list all simultaneous changes and avoid attributing gains to one specific tweak.

### 9.2. Evaluate Both Benefits and Side Effects

An index can cut read time while increasing write cost and storage usage. Enlarging a connection pool can cut connection wait time while increasing competing sessions. Large batches can cut round-trips while lengthening transactions and holding locks longer.

Therefore, comparisons must include these metric groups:

| Group | Metrics to Record |
|---|---|
| User-facing performance | p50, p95, p99, transaction/API duration |
| Processing capacity | Successful transactions/second, completed requests |
| Reliability | Errors, timeouts, retries, deadlocks, aborted transactions |
| CPU | Utilization per process/core, throttling |
| Memory | RAM, swap, cache, temporary data |
| Storage | IOPS, throughput, read/write latency, queues |
| Concurrency | Active sessions, lock waits, pool wait time |
| Network | RTT, bytes sent/received, retransmissions |

Keep a change only when gains meet goals and guardrail metrics remain within acceptable bounds.

### 9.3. Verify Data Correctness

A write workload test must verify business outcomes. If transactions error, retry, or roll back, raw request throughput may appear high while successful business throughput is low. If a test produces invalid data, its performance numbers are worthless.

For example, with inventory-decrement transactions, verify after the load run:

- No negative inventory exists if business rules forbid it.
- Order counts and order line items are consistent.
- Failed transactions are properly accounted for.
- Retries did not create duplicate orders or transactions.
- Data is committed and readable as expected.

Low latency cannot compensate for wrong data or broken consistency.

## 10. Common Mistakes When Measuring Concurrent Load

**Using a single run to represent real load.**  
A single run reflects only one cache state, one concurrency level, and one moment in time. Test multiple load levels and repeat critical levels.

**Increasing client count without tracking actual request rate.**  
Closed load throttles itself when the system slows down. Understand your load-generation model and record actual arrival rates.

**Looking only at throughput.**  
Throughput can stay flat while p95/p99 and errors spike sharply. Always examine processing capacity alongside response quality.

**Looking only at average latency.**  
Averages hide slow request clusters. Use percentiles and record sample counts.

**Using small or overly uniform test data.**  
Small data may fit entirely in cache; uniform distributions mask hot locks. Simulate appropriate scale and access skew.

**Letting the load generator become the bottleneck.**  
Load generator CPU or network may be insufficient to drive target load. Monitor the generator and compare target vs. actual rate.

**Ignoring the connection pool.**  
Application client count does not equal active DBMS sessions. Measure both pool wait time and active connections.

**Comparing two runs with different conditions.**  
Differences in cache, data, background tasks, configuration, or workload skew results. Record conditions and re-run if non-equivalent.

**Lumping multiple transaction types into a single aggregate.**  
One slow query type can be masked by many fast queries. Categorize results by operation group or query fingerprint.

**Skipping error and correctness checks.**  
Low latency caused by timeouts or dropped requests is not an improvement. Count successful transactions and verify data after testing.

## 11. Load Test Report Template

A good report helps others reproduce measurements and understand conclusion boundaries. You can use the following structure:

### Objective

State the question to answer, e.g., determine the concurrency level at which the ordering workload maintains p95 under 250 ms.

### Environment

Record DBMS version, machine specs, storage type, network setup, application version, driver, and connection pool configuration.

### Data and Workload

Describe data size, key distribution, read/write ratio, transaction types, transaction duration, and retry logic.

### Load Model

Record closed vs. open load, client count, worker count, target arrival rate, think time, warm-up duration, and measurement duration.

### Results

Report successful throughput, p50/p95/p99, errors, timeouts, retries, lock waits, CPU, RAM, I/O, network, and pool wait time. Include sample counts and percentile calculation methods.

### Observations

State observed trends, evidence supporting hypotheses, and unresolved factors. Clearly distinguish directly measured facts from hypotheses.

### Changes and Verification

Record implemented changes, before/after results under identical conditions, side effects, and the decision to keep or roll back.

Example well-grounded conclusion: "Under the described read/write workload, throughput scaled up to roughly 470 transactions/second at 32 clients. From 48 clients onward, throughput barely grew while p95 and lock waits rose sharply. CPU and storage latency had not reached observed limits; current data suggests contention on hot inventory rows. We should test a different key distribution and re-measure before changing the design."

This style of conclusion states measurement conditions, trends, and hypotheses. It avoids turning one benchmark into a sweeping claim for every workload.

## 12. Conclusion

Measuring concurrent load exposes costs that appear only when multiple transactions share resources. A query that is fast in one session can slow down due to CPU queues, memory pressure, I/O, network, connection pools, or lock contention. To find true limits, accurately simulate transaction types, data, and arrival patterns.

A reliable workflow starts with a representative workload, chooses closed or open load based on real behavior, steps concurrency up incrementally, separates warm-up from measurement windows, records throughput alongside p50/p95/p99 and errors, and correlates with DBMS statistics and infrastructure metrics. When comparing before and after optimization, keep conditions equivalent, check side effects, and verify data correctness.

## Self-Check Questions

1. Why does a query running fast with one client not prove the system handles load well?
2. How do closed load and open load differ in how requests are generated?
3. How can coordinated omission make latency results look overly optimistic?
4. Why does virtual client count not necessarily equal queries actively running in the DBMS?
5. A system scales from 32 to 64 clients with nearly flat throughput while p99 surges. Which metrics would you inspect?
6. Why should test data use hot-key distributions instead of purely uniform data?
7. When comparing before and after adding an index, which write metrics should be tracked alongside read speed?
8. How can you determine whether the load generator itself has become the bottleneck?
9. Why should you not average per-window p95 values and call that the overall run p95?
10. Propose a workload and concurrency ramp plan to test an inventory-update service.

A measurement is valuable when others can reproduce test conditions, understand recorded metrics, and evaluate the limits of conclusions. Only then are results reliable enough to guide changes to SQL, indexes, transactions, memory, or infrastructure.
