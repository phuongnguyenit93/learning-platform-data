# Measuring Throughput and Latency Under Increasing Concurrency

When multiple requests access a database simultaneously, the system can process more transactions by utilizing CPU, I/O, and parallelism. However, once a resource or shared point saturates, raising concurrency further lengthens queues, increases lock wait times, degrades p95/p99 latency, and stops yielding proportional throughput gains. Therefore, performance evaluation must measure **throughput**, **latency**, **concurrency**, **error rates**, and **system resources** together under a repeatable workload.

This lesson belongs to the **Transactions and Contention** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module develops a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and verifying post-tuning outcomes. Consequently, concurrency measurement here does not merely seek peak transaction counts—it reveals when contention and queueing begin degrading user experience, enabling evidence-based verification of changes.

## 1. Three Quantities to Distinguish

### 1.1. Throughput

Throughput is the amount of work completed per unit of time. For databases, it can be measured as:

- Transactions per second (TPS): completed transactions per second.
- Queries per second (QPS): completed queries per second.
- Requests per second: completed application requests per second.
- Rows processed per second or bytes/sec: useful for bulk data processing workloads.

Define the unit of work precisely. One request may contain multiple SQL statements; one transaction may execute multiple reads and writes. Never compare TPS across two tests if each transaction performs different statement counts or work volumes.

Throughput must count **successfully completed** work while reporting errors, timeouts, and rollbacks separately. If a load generator sends 10,000 requests/sec but only 6,000 complete, you cannot report system capacity as 10,000 requests/sec.

### 1.2. Latency

Latency is the time from when a request starts until it completes across the chosen measurement boundary. Specify where it is measured:

- **Client latency:** time observed by the load generator or application, including connection wait, network, DB processing, and result receipt.
- **Database execution time:** time spent by the DB executing the statement or transaction as recorded by the DBMS.
- **Queue/wait time:** time spent waiting for a connection, lock, I/O, worker, or other resource.

Latency should be reported in percentiles, not just averages:

| Metric | Meaning |
|---|---|
| p50 | Half of requests complete at or below this latency |
| p90 | 90% of requests complete at or below this latency |
| p95 | Reflects the slow tail of the slowest 5% of requests |
| p99 | Reflects the extreme tail; sensitive to queueing, contention, and outliers |
| max | Highest observed latency; easily skewed by single outliers |

Two systems with identical average latency can have vastly different p99. For interactive services, tail latency matters most because it directly impacts users and upstream caller timeouts.

### 1.3. Concurrency

Concurrency is the number of requests, sessions, or transactions active simultaneously per the measurement definition. It differs from request arrival rate (offered load).

Examples:

- 100 clients continuously sending requests produce varying concurrency depending on processing time.
- 100 requests/sec does not mean 100 requests are running at every instant.
- 100 connections in a pool does not mean 100 transactions are doing useful work.

As latency climbs, the same request arrival rate causes more requests to pile up in-flight. Always record client count, in-flight requests, active connections, and actually running DB transactions when possible.

## 2. Relationship Between Concurrency, Latency, and Throughput

Under steady load, Little's Law describes the relationship:

```text
L = λ × W
```

Where:

- `L` is the average number of requests inside the system (in-flight requests).
- `λ` is the average steady-state completion rate (throughput).
- `W` is the average time a request spends inside the system (latency).

For example, if a system completes an average of 200 requests/sec and each takes 0.25 seconds on average, the average number of in-flight requests is roughly 50. This is an average relationship for a stable system, not a formula predicting p95 or maximum concurrency limits.

As load rises, throughput initially climbs because resources are underutilized. Beyond a certain point, a resource becomes a bottleneck. Queues grow quickly; latency spikes while throughput grows slowly or flattens. Pushing load further can trigger timeouts, connection rejections, retry storms, or outright throughput collapse.

Conceptual model:

```text
Throughput
   ^                    _________ saturation zone
   |                ___/
   |             __/
   |          __/
   |       __/
   |______/
   +--------------------------------> Offered load / concurrency
             saturation point

Latency
   ^                              /
   |                            _/
   |                         __/
   |                     ___/
   |____________________/
   +--------------------------------> Offered load / concurrency
             saturation point
```

Actual curves depend on workload, hardware, caching, connection pools, isolation levels, query structure, and contention. Testing aims to measure the scaling region, saturation zone, and safe operating limit—not to assume every system follows the illustrative curve.

## 3. Defining the Workload Before Scaling Load

A load test is meaningful only if generated work closely resembles what the system must serve. Before running, document the workload:

- Read/write ratio and transaction types.
- SQL statements per transaction and execution order.
- Parameter distributions: popular, rare, hot, and cold values.
- Result sizes, rows read/written, and payload sizes.
- Commit, rollback, business error, and retry rates.
- Expected concurrency during normal hours, peak hours, and spikes.
- Tenant, account, or key distributions reflecting access skew.
- Frequency of long transactions, batch jobs, and reporting queries running alongside OLTP.

Never use a simple read query to represent a write-heavy transactional system. A read-only workload fails to expose lock contention, index update overhead, log flushes, or hot-row conflicts.

### 3.1. Creating a Mixed Workload

Suppose a retail application runs these operations:

| Transaction type | Assumed share | Work |
|---|---:|---|
| View product details | 50% | Read by `product_id`, fetch price and inventory |
| Look up orders | 25% | Read by `customer_id` and time |
| Create order | 15% | Insert order, order items, and decrement inventory |
| Update status | 8% | Update one order or a status group |
| Short report | 2% | Aggregate data over a time range |

These percentages are illustrative. Whenever telemetry exists, use observed production ratios or justify a clear profile. A test with a read/write mix far removed from production yields unrepresentative throughput and contention results.

### 3.2. Data Distribution and Hot Keys

If all clients hit disjoint keys, contention stays low. If all update one account, one product, or one summary row, that row becomes a hot row. Test multiple distributions:

- Uniform distribution across many keys.
- Skewed distribution where a subset of keys receives frequent hits.
- An intentional hot key to probe contention limits.
- Hot datasets fitting in cache vs. working sets larger than cache.

Do not rely solely on uniform random data if production traffic is skewed. Conversely, if isolating a contention hotspot, label the run explicitly as a targeted stress test rather than normal traffic mix.

## 4. Two Load Generation Models: Closed-Loop and Open-Loop

### 4.1. Closed-Loop (Fixed Client Count)

In a closed-loop model, each client sends one request, waits for it to finish, and only then sends the next request. Active client count stays relatively fixed.

Example: 50 virtual users continuously run transactions; each user begins a new transaction only after the previous one completes.

Advantages:

- Easy to control client count and concurrency.
- Fits simulating a fixed user pool always moving to a next step.
- When the DB slows down, arrival rate automatically throttles with response time.

Limitation: when the system slows down, the load generator itself slows down generating new work. This can hide overload because offered load drops as latency climbs. A system can appear far more stable under closed-loop testing than a real service facing external arrivals.

### 4.2. Open-Loop (Fixed Arrival Rate)

In an open-loop model, the load generator dispatches requests at a scheduled arrival rate independent of whether prior requests completed—for example, sending 500 requests/sec over a test window.

Advantages:

- Suitable for testing whether the system sustains a specific offered load.
- Directly exposes queue growth when arrival rate exceeds processing capacity.
- Fits workloads driven by users or upstream services independent of DB latency.

Limitation: if arrival rate far exceeds processing capacity, in-flight requests and queue memory can grow without bound. Load generators need bounds, backpressure, and safe abort mechanisms. Never let the load generator itself become a CPU, network, or memory bottleneck.

### 4.3. Choosing the Right Model

| Characteristic | Closed-loop | Open-loop |
|---|---|---|
| Primary control | Fixed client/worker count | Request arrival rate |
| When system slows | Clients wait; send rate drops automatically | Offered load continues on schedule |
| Easy to observe | Throughput per client concurrency level | Ability to meet a specific offered load |
| Interpretation risk | Can mask queueing due to self-throttling | Can build huge backlogs if unbounded |
| Best fit | Simulating sequential users or concurrency benchmarks | Services receiving external traffic at fixed rates, testing saturation |

Neither model is universally superior. Real evaluations often need both: closed-loop to map scaling across worker counts, and open-loop to verify SLOs at target offered load.

## 5. Designing Concurrency Steps

Never test only at maximum load. Step load upward in increments to locate where saturation begins.

Illustrative test matrix:

| Run | Virtual users / workers | Measurement window post warm-up | Goal |
|---|---:|---:|---|
| A | 1 | 5 minutes | Single-client baseline |
| B | 4 | 5 minutes | Light load |
| C | 8 | 5 minutes | Moderate load |
| D | 16 | 5 minutes | Scaling concurrency |
| E | 32 | 5 minutes | Near heavy load |
| F | 64 | 5 minutes | Observe saturation zone |
| G | 96 | 5 minutes | Run only if system and environment permit |

Numbers are illustrative; step increments should match connection limits, CPU, memory, I/O, and environment policies. You can step exponentially during exploration and add finer steps around the saturation knee.

Keep workload, dataset, measurement duration, and warm-up identical at every step. Record completed requests, offered load, latency percentiles, error rates, active connections, lock waits, and system resources. Never change client count, read/write ratio, and DB settings simultaneously if isolating the effect of concurrency.

### 5.1. Ramp-Up and Load Steps

Ramp-up is the period over which clients or arrival rates increase gradually to avoid artificial startup spikes. Step up in small groups over 1–3 minutes, then hold steady before recording. For stress testing, add sudden step increases separately to observe burst response, keeping them distinct from steady-state measurements.

### 5.2. Warm-Up and Steady State

Initial results can be skewed by:

- Cold data and plan caches.
- Connection pools opening new connections.
- JIT compilation or statement preparation.
- Autovacuum, checkpoints, log rotation, or background tasks.
- Load generators stabilizing their dispatch rate.

Run a separate warm-up phase before starting the measurement window. Do not discard slow anomalies if they represent real production behavior; separate startup effects from steady state and report both transparently.

## 6. Measuring Latency Properly and Avoiding Coordinated Omission

A closed-loop load generator may fail to record requests that should have been sent while the system was stalled. When one request takes 2 seconds, that client waits 2 seconds before sending the next; the tool records no latency for delayed requests that were never scheduled. This phenomenon is known as **coordinated omission** and makes latency histograms look artificially better than what an independent-arrival system experiences.

To reduce this risk:

- Use open-loop generation or tools supporting fixed-rate scheduling when validating offered load.
- Record scheduled time, actual start time, and completion time when supported by the tool.
- Track delayed schedules, backlog, dropped requests, and timeouts.
- Never rely solely on latencies of completed requests; report incomplete and dropped requests as well.
- Confirm the load generator has ample CPU, network, and workers to sustain scheduled dispatch rates.

Open-loop tests also need bounded backlogs. If the tool keeps queuing infinitely while the DB stalls, the test becomes a benchmark of the load generator's queue capacity. Document queueing, drop, and timeout policies so results are interpreted accurately.

### 6.1. Histograms and Percentiles

Store latency histograms or raw enough data to compute percentiles rather than averages alone. Histograms reveal tail behavior and allow fair comparisons across runs. When aggregating multiple workers or instances, never average individual p95 values to estimate system-wide p95; merge compatible histograms or sample data properly.

### 6.2. Timeouts and Incomplete Requests

A timed-out request does not mean the DB never ran the transaction. The client may have sent the command, and the DB may still be executing or may have already committed while the response was lost. Retrying non-idempotent operations can create duplicates. During load tests, distinguish:

- Timeouts before sending the command.
- Timeouts waiting for a connection from the pool.
- Timeouts while the DB is executing.
- Client timeouts after the DB committed but before receiving the response.

Record timeouts, connection errors, deadlocks, serialization failures, and rollbacks separately. Never collapse all errors into one generic error count when diagnosing root causes.

## 7. Measuring Completed Throughput vs. Offered Load

Every test run should record at minimum:

- Offered load: requests scheduled/generated per second.
- Completed throughput: requests finished successfully per second.
- Failed throughput: requests failing, timing out, or rejected per second.
- In-flight/backlog: requests currently running or queued.
- Latency distribution: p50, p90, p95, p99, and max where available.

Example:

| Offered load | Completed/s | Error/s | p95 | End-of-run backlog |
|---:|---:|---:|---:|---:|
| 100 req/s | 100 | 0 | 40 ms | 0 |
| 200 req/s | 198 | 2 | 55 ms | 5 |
| 300 req/s | 270 | 30 | 180 ms | 120 |
| 400 req/s | 275 | 125 | 900 ms | 1,800 |

These numbers are illustrative. At 400 req/s, offered load increases while completed throughput barely moves; p95, errors, and backlog all surge. This signals the system has passed its stable operating zone. Never advertise 400 req/s as sustainable serving capacity.

## 8. Monitoring Resources and Contention Signals

Throughput and latency tell you how the system behaves; resource metrics tell you why.

### 8.1. CPU

Monitor overall CPU, DB process CPU, per-query CPU if available, run queues, and CPU wait time. High CPU can stem from:

- Queries scanning or computing over too many rows.
- CPU-heavy sorts, hashes, or aggregations.
- Frequent plan compilation/recompilation.
- Application retries or loops inflating useless requests.
- Excessive parallel workers causing scheduling overhead.

Low CPU does not mean the DB has spare capacity. The system may be bottlenecked by locks, I/O, connection pools, log flushes, or a single serialization point.

### 8.2. I/O and Memory

Monitor logical reads, physical reads, IOPS, storage throughput, storage latency, queue depth, buffer/cache hit ratio, and temp I/O. If rising concurrency pushes up p95 alongside read latency or temp spills, the bottleneck may lie in storage or memory.

Monitor memory grants, sort/hash spills, buffer pools, page cache, swap, and memory pressure. Higher concurrency makes more queries request memory simultaneously; a query that runs without spilling alone can spill to temp storage when many run concurrently.

### 8.3. Connection Pools and Workers

Record open, active, and idle connections, pool wait counts, connection acquire times, and DB worker limits. Adding connections does not always raise throughput. Too many sessions increase context switching, per-session memory, lock contention, and CPU/I/O thrashing.

Distinguish:

- Clients / virtual users.
- Connection pool size.
- Connections holding open transactions.
- Sessions actively executing SQL statements.
- Parallel workers inside the DB.

These numbers relate but are not equal. In particular, an open transaction not actively running SQL can still hold locks or snapshots and degrade the system.

### 8.4. Lock Waits and Blocking

Monitor lock wait duration, blocked session counts, blocking chains, deadlocks, lock escalations, or corresponding wait events. If throughput plateaus while lock waits climb rapidly, the system may be constrained by hot rows/tables or transactions holding locks too long.

Determine:

- Locked resource: row/key, page, table, metadata, or other object.
- Lock-holding session and running SQL.
- How long transactions hold locks.
- Waiting session count and wait duration.
- Whether there is a deadlock cycle or a blocking chain.
- Whether isolation levels and access patterns widen lock scope or snapshot retention.

Never conclude "the DB is slow due to locks" from one isolated wait event. Correlate lock wait timestamps with latency, throughput, and the lock-holding query.

## 9. Designing Transaction Contention Measurements

To probe hotspots, construct targeted workload profiles:

### 9.1. Low-Contention Baseline

Have each worker update disjoint keys or read separate data regions. This establishes capacity without major hot-row contention. Record throughput, latency, CPU, I/O, and lock waits.

### 9.2. Contention on a Single Hot Key

Have multiple workers update the same row or logical key—for example, concurrent transactions decrementing inventory for one high-volume product. Monitor lock wait time, blocking, deadlocks, throughput, and p99.

Do not extrapolate a single hot-key test to represent all workloads. This is a stress case designed to reveal limits and verify synchronization behavior.

### 9.3. Range Contention

Have workers update distinct rows residing on the same page, index range, or partition. Some DBMSs exhibit latches, page-level contention, or metadata contention even across distinct logical keys. Compare against widely distributed rows to detect storage-structure hotspots.

### 9.4. Short vs. Long Transactions

Keep operation counts constant while varying transaction duration or adding controlled delays inside transactions in a test environment. Observe lock hold times, blocked session counts, and latency impact on other transactions.

Never inject artificial sleeps into production transactions. Keep experiments strictly scoped with clear goals. Results demonstrate how holding transactions open, calling external APIs inside transactions, or waiting on users between statements amplifies contention.

## 10. Isolation Levels, Retries, and Correctness

Concurrency tests must preserve or explicitly document the isolation level, since it governs data visibility and locking/versioning mechanisms.

- Lower isolation may reduce certain waits while permitting anomalies unacceptable to business logic.
- Higher isolation may introduce more blocking or serialization failures depending on DBMS and workload.
- MVCC reduces some read/write conflicts without eliminating write contention, locks, or vacuum/version cleanup overhead.
- Retries help recover from deadlocks or serialization failures, yet aggressive retries can amplify load during saturation.

Never lower isolation solely to make benchmark charts look better. Every change must preserve business invariants and pass concurrent correctness tests.

### 10.1. Retries with Backoff and Limits

If an application retries immediately after a deadlock or transient failure, many clients can retry in lockstep and create load spikes. Retry logic typically needs:

- Retrying only explicitly classified retryable errors.
- Bounded maximum attempt counts.
- Exponential backoff and jitter.
- Idempotent operations or idempotency keys.
- Tracking retry counts and total time to completion.

In load tests, record both initial attempts and retries. Counting only final successful transactions while hiding attempt counts can make throughput look healthy while burning massive resources on retries.

## 11. Identifying the Saturation Point and Safe Operating Capacity

The saturation point is the region where increasing offered load or concurrency stops delivering proportional throughput gains while latency, backlog, or errors rise sharply. There is not necessarily a single point: read, write, reporting, and hot-key workloads can saturate at different levels.

Identification workflow:

1. Start at low load and verify telemetry accuracy.
2. Step concurrency or offered load upward incrementally.
3. Hold each step long enough to reach steady state.
4. Record completed throughput, p50/p95/p99, error rates, and backlog.
5. Record CPU, I/O, memory, connections, lock waits, and log flushes.
6. Locate where throughput flattens while latency or errors surge.
7. Re-test around that knee with finer load increments.
8. Define operating capacity with safety headroom rather than targeting peak capacity.

### 11.1. Peak Throughput Is Not Safe Capacity

If a system achieves 1,000 transactions/sec at a 5-second p99 and 8% error rate, that is not usable capacity for a service with a 300 ms p99 SLO and < 0.1% error budget. Safe capacity must satisfy service limits while leaving headroom for traffic variance, batch jobs, failovers, and growth.

Define capacity via simultaneous constraints:

- p95/p99 stays within SLO.
- Error/timeout/deadlock rates stay within thresholds.
- Backlog does not grow continuously.
- Resources retain required headroom.
- Completed throughput stays stable over the measurement window.

### 11.2. Headroom and Peak Load

Do not operate continuously near the saturation point. Reserve headroom for bursts, node failures, backups, replication lag, maintenance tasks, and query mix shifts. Size headroom based on testing and availability requirements rather than one universal fixed percentage.

## 12. Repeatable Benchmarking Workflow

Structure benchmarks across clear phases:

### Phase A: Preparation

- Define the question to answer: max throughput, latency at target load, or contention knee?
- Record DB version, configuration, hardware, storage, schema, indexes, and isolation level.
- Prepare datasets of representative scale and distribution.
- Define workload mix, transaction ratios, and parameter distributions.
- Verify the load generator, network, and connection pools are not bottlenecks.
- Define safety abort thresholds, test duration, and observers.

### Phase B: Baseline

- Run the workload at low concurrency.
- Warm up and verify cache/connection stability.
- Measure latency distribution, completed throughput, errors, and resources.
- Capture execution plans for key queries if safe to collect.
- Record baseline DB and load-generator metrics.

### Phase C: Load Scaling

- Step concurrency or offered load upward incrementally.
- Keep workload ratios, parameters, and measurement windows constant.
- Wait for each step to stabilize, then collect the same metric set.
- Abort if predefined error, backlog, or resource thresholds are breached.
- Log any environmental changes or background tasks.

### Phase D: Repeat and Confirm

- Repeat critical steps to measure variance.
- If results look anomalous, investigate root causes and re-run rather than discarding unfavorable data.
- Compare using identical versions, datasets, parameters, and cache initialization.
- Distinguish warm-cache vs. cold-cache runs when both matter.

### Phase E: Analysis and Reporting

- Plot throughput and latency against offered load/concurrency.
- Mark the saturation onset region.
- Correlate p99 spikes with CPU, I/O, lock waits, memory, and connection queues.
- Classify bottlenecks with supporting evidence.
- State test limits, run counts, sample sizes, variance, and confidence level.

## 13. Results Recording Template

A results log should capture enough detail for others to interpret the test:

| Load level | Offered/s | Success/s | Error % | p50 | p95 | p99 | CPU | Lock wait | I/O latency |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 workers |  |  |  |  |  |  |  |  |  |
| 8 workers |  |  |  |  |  |  |  |  |  |
| 16 workers |  |  |  |  |  |  |  |  |  |
| 32 workers |  |  |  |  |  |  |  |  |  |
| 64 workers |  |  |  |  |  |  |  |  |  |

Beyond summary tables, store latency histograms, error logs, in-flight request counts, active/waiting connections, commit/rollback counts, and time-series snapshots. When testing multiple transaction types, report each separately; workload-wide averages can hide one slow transaction type.

### 13.1. Benchmark Report Template

```text
Test name:
Objective:
Date and environment:
DB engine/version:
CPU/RAM/storage/network:
Schema/index/statistics:
Isolation level:
Dataset size/distribution:
Workload mix:
Parameter distribution:
Load model: closed-loop / open-loop
Ramp-up:
Warm-up:
Measurement window:
Concurrency / offered load:
Completed throughput:
Latency p50/p95/p99:
Errors/timeouts/retries:
Backlog / in-flight:
CPU / memory / I/O:
Connections / worker utilization:
Lock waits / deadlocks:
Execution plans / query metrics:
Saturation point:
Safe operating range:
Limitations and deviations:
Conclusion / next experiment:
```

## 14. Interpreting Results and Finding Causes

### 14.1. Throughput Rising, Latency Nearly Flat

The system likely still has headroom and is utilizing spare resources. Continue stepping load upward under control to locate saturation onset. Do not stop merely because throughput hit a target number without checking p99 and errors.

### 14.2. Throughput Flat, Latency Rising Sharply

Classic sign of saturation or queueing. Identify which resource hit its limit and where requests are waiting. If CPU and run queues climb, suspect a CPU bottleneck. If lock waits climb, inspect hot rows and blocking chains. If I/O latency and queue depth climb, inspect storage. If pool wait times rise while the DB stays idle, the connection pool or application tier may be the bottleneck.

### 14.3. Throughput Dropping as Concurrency Keeps Rising

Can happen when context switching, lock contention, memory pressure, retry storms, connection overload, or I/O queues degrade system efficiency. Inspect error rates, deadlocks, timeouts, retry counts, and wait events in the same time window.

### 14.4. p99 Rising While p50 Stays Nearly Flat

Indicates most requests remain fast while a subset hits queues or slow paths. Slice data by query type, parameter, tenant, partition, lock resource, and timestamp. Heavy reporting queries or long transactions may be injecting tail latency into short requests.

### 14.5. Low CPU While Throughput Stops Growing

Check locks, log flushes, storage latency, connection pools, worker caps, network, and serialization points. Low CPU may be the symptom of many sessions sitting blocked, not proof of abundant usable capacity.

## 15. Distinguishing DB Bottlenecks from Load Generator Bottlenecks

The load generator can exhaust CPU, memory, sockets, or network bandwidth before the DB does. When that happens, throughput stalls even though the DB has spare capacity.

Monitor on the load generator host:

- CPU and run queue.
- Memory, garbage collection, and worker threads.
- Sockets, network throughput, retransmissions, and connection errors.
- Actual request dispatch rate vs. target schedule.
- Client-side processing time and serialization overhead.
- Internal tool connection counts and queues.

If needed, distribute load generators across multiple hosts or scale generator resources cleanly. Never add generators silently without documenting it, as doing so alters topology and network paths.

## 16. Safety and Correctness During Load Testing

Load tests generate writes, locks, logs, backups, and storage costs. Before running:

- Prefer isolated test environments with representative data and configuration.
- Never run unbounded stress tests against production.
- Predefine abort thresholds for concurrency, offered load, error rates, and backlogs.
- Use synthetic or properly anonymized data per policy.
- Plan test data cleanup and avoid polluting real business records.
- Verify transactions roll back cleanly and operations behave idempotently.
- Watch replication lag, log growth, storage capacity, and background tasks.
- Have operators and an immediate kill switch ready if the DB or services breach thresholds.

For write transactions, verify data correctness post-test: zero lost updates, zero oversold inventory, zero duplicate transactions, and all constraints intact. High throughput with corrupted data is a failed test.

## 17. Practical Exercise: Finding the Saturation Zone of an Order API

Suppose an order placement API executes within one transaction:

1. Read product inventory.
2. Check available quantity.
3. Insert order and order line items.
4. Decrement inventory.
5. Commit.

A test should span many products and customers while including a hot-product subset. Step client load upward using the same parameter distribution and record success throughput, p95/p99, deadlocks, lock waits, CPU, log flushes, I/O, and connection pool metrics.

Illustrative data:

| Workers | Success TPS | p95 | Deadlocks/min | Average lock wait |
|---:|---:|---:|---:|---:|
| 4 | 180 | 45 ms | 0 | 1 ms |
| 8 | 330 | 52 ms | 0 | 2 ms |
| 16 | 520 | 85 ms | 1 | 8 ms |
| 32 | 550 | 260 ms | 8 | 65 ms |
| 64 | 548 | 780 ms | 22 | 210 ms |

In this example, throughput nearly flattens at 32 workers while p95 and lock waits surge. That signals contention is likely limiting the system. Inspect blocking chains, locks on inventory rows, transaction duration, and hot-product skew. Test an isolated change such as shortening transaction hold time or distributing access, then re-run the identical workload to confirm.

Do not simply raise connection pools or workers to 128, as higher client counts worsen queues and contention. Identify the constrained resource and test one hypothesis at a time.

## 18. Common Mistakes

- **Reporting only TPS:** hides user-experienced latency and error rates.
- **Reporting only average latency:** conceals p95/p99 and slow request cohorts.
- **Confusing offered load with completed throughput:** sent requests are not completed requests.
- **Confusing concurrency with requests/sec:** the two relate but are not identical.
- **Using only closed-loop tests:** self-throttling when the DB slows underestimates queueing.
- **Ignoring coordinated omission:** latency histograms appear rosier than what independent arrivals experience.
- **Skipping warm-up or failing to separate warm-up:** cold caches and startup skew results.
- **Changing multiple variables at once:** makes it impossible to attribute gains or regressions.
- **Ignoring the load generator:** the test harness itself can be the bottleneck.
- **Scaling connections without bound:** increases context switching, memory, contention, and queues.
- **Ignoring errors and retries:** retry storms burn load without producing useful work.
- **Using overly uniform synthetic data:** misses production hot keys and skew.
- **Skipping post-test data verification:** high throughput does not prove transaction correctness.
- **Treating peak throughput as safe capacity:** ignores SLOs, headroom, and traffic variance.

## 19. Self-Check Exercises

### Exercise 1: Distinguishing Concurrency and Throughput

A test runs 40 virtual users. Each user waits for its transaction to finish before sending the next. The system reaches 200 transactions/sec with 200 ms average latency.

**Question:** Do 40 virtual users mean 40 transactions/sec? Roughly how many average transactions are in the system if applying Little's Law in steady state?

**Answer hint:** No. 40 is the number of users/clients in the test model, not the transaction rate. By Little's Law, `L = λ × W = 200 × 0.2 = 40` average transactions inside the system, provided throughput and latency are measured over the same boundary in steady state.

### Exercise 2: Recognizing the Saturation Point

Increasing from 16 to 32 workers raises throughput by 3%, triples p95 latency, and increases error rate from 0.1% to 4%. Increasing to 64 workers lowers throughput.

**Question:** Which level marks the onset of saturation, and what should you inspect?

**Answer hint:** 32 workers already exhibits saturation because throughput nearly plateaus while latency and errors surge. Inspect CPU, I/O, lock waits, memory, connection queues, retries, and backlogs; 64 workers shows clear overload. Safe capacity must sit below this point and meet SLOs.

### Exercise 3: Closed-Loop or Open-Loop?

An API receives requests from multiple external systems at rates largely independent of DB response time. A benchmark team tests with 100 closed-loop clients and observes low p99.

**Question:** What might the measurement miss? What test should be added?

**Answer hint:** When the DB slows down, closed-loop waits reduce offered load automatically; it may miss queues built by continuous external arrivals. Add an open-loop test at scheduled arrival rates with bounded backlogs, recording scheduled vs. actual start times, timeouts, dropped requests, and p99.

### Exercise 4: Rising p99, Low CPU

At 32 workers, p99 surges while DB CPU sits at only 35%. Lock waits and connection pool wait times rise.

**Question:** Should you immediately add CPU or increase connection count?

**Answer hint:** Not yet. Evidence points to locks or pool queues. Inspect blocking chains, transactions holding locks long, hot keys, pool size, and genuinely active sessions. Adding connections can worsen contention; test changes under control.

### Exercise 5: Retries Distorting Throughput

A client retries up to 5 times immediately on deadlock. The dashboard counts only the final successful transaction.

**Question:** What information is missing from the current report?

**Answer hint:** Record attempt counts, deadlocks, retries, total time to success, and total DB work performed. Immediate retries can trigger retry storms; enforce bounds, backoff, jitter, and idempotency.

### Checklist Before Publishing Load Test Results

- [ ] Clearly defined the transaction/request unit counted in throughput.
- [ ] Distinguished offered load, completed throughput, and failed throughput.
- [ ] Recorded concurrency, in-flight count, connection pool usage, and active sessions.
- [ ] Documented workload mix, parameter distributions, and hot keys.
- [ ] Selected closed-loop/open-loop appropriately and noted limitations.
- [ ] Separated warm-up from the steady-state measurement window.
- [ ] Recorded p50, p95, p99, errors, timeouts, retries, and backlog.
- [ ] Checked for coordinated omission and load-generator capacity.
- [ ] Monitored CPU, memory, I/O, lock waits, deadlocks, and connection queues.
- [ ] Scaled load in steps and identified the saturation zone.
- [ ] Defined safe capacity using SLOs and headroom rather than peak TPS alone.
- [ ] Verified data correctness after transaction tests.
- [ ] Preserved environment, dataset, parameters, execution plans, and measurement limitations.

Measuring throughput alongside latency as concurrency increases reveals true system capacity and when saturation begins. Throughput is meaningful only alongside latency, errors, and backlogs; concurrency is meaningful only when the load model is known; and contention causes must be confirmed via lock waits, execution plans, and resource telemetry. A rigorous benchmark reproduces intentional workloads, controls test conditions, verifies correctness, and defines a safe operating envelope grounded in SLOs.
