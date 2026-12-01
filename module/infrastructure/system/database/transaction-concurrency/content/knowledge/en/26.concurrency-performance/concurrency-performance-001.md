# Measuring Throughput, Latency, and Transaction Success Rate

Evaluating database concurrency performance requires answering three questions: how many transactions the system completes per unit of time, how long each transaction takes, and how many requests actually succeed. A high TPS number alone does not prove a system is healthy if p99 latency spikes, deadlocks happen frequently, or many transactions are rejected and retried.

Accurate measurement requires distinguishing logical transactions from execution attempts, start timestamps from commit confirmation timestamps, and client-submitted load from work the database actually completes. Results must also be accompanied by context: worker count, workload, dataset, isolation level, connection pool configuration, and resource limits.

## 1. Three Core Metric Groups

### 1.1. Throughput

Throughput measures how many units of work a system completes within a given period of time. For transactions, the common unit is transactions per second (TPS):

\[
TPS = \frac{\text{completed transactions}}{\text{measurement duration in seconds}}
\]

When evaluating correctness, count successfully committed transactions separately. The number of executed SQL statements or transactions sent to the database does not equal the number of successful transactions.

For example, if 48,000 transactions have confirmed commits within 60 seconds:

\[
TPS_{success} = \frac{48,000}{60} = 800
\]

If the client sends 55,000 requests, of which 3,000 fail and 4,000 are still running when measurement ends, you must not report 55,000 as successful transactions.

### 1.2. Latency

Latency is the duration a unit of work takes from a defined start boundary to its corresponding end boundary. For a transaction, a useful end boundary is usually when the client receives a successful `COMMIT` acknowledgment.

Latency must be viewed as a distribution, not just a single average value. Common percentiles include:

| Metric | Meaning |
|---|---|
| p50 | Half of the transactions have latency at or below this value. |
| p90 | 90% of transactions complete at or below this value. |
| p95 | 95% of transactions complete at or below this value. |
| p99 | 99% of transactions complete at or below this value; useful for observing the latency tail. |
| p99.9 | Reveals very slow cases when the sample size is large enough. |
| max | The slowest sample; sensitive to a single event but still valuable for investigation. |

If p50 is 12 ms while p99 is 2.5 seconds, most transactions are fast, but a small subset is suffering from lock waits, resource contention, or application-tier pauses. Reporting only the average hides this problem.

### 1.3. Transaction Success Rate

Success rate measures the share of logical work completed as required out of the total valid requests accepted:

\[
Success\ Rate = \frac{\text{successful logical requests}}{\text{accepted logical requests}} \times 100\%
\]

For example, if the system accepts 10,000 logical requests, 9,850 are confirmed complete, and 150 end in failure:

\[
Success\ Rate = \frac{9,850}{10,000} \times 100\% = 98.5\%
\]

Define "success" clearly. An `UPDATE` statement affecting one row inside an uncommitted transaction is not a successful transaction. A committed transaction that violates an invariant due to a design flaw is not a business-level success either.

## 2. Distinguishing Logical Transactions from Transaction Attempts

A single logical request may be tried multiple times due to deadlocks, serialization failures, or transient network errors. Two levels should be tracked:

- **Logical transaction/request:** the business operation requested by a user or system, such as a single funds transfer.
- **Attempt:** a single opening of a database transaction to try executing that operation. One logical request may involve multiple attempts.

Example:

```text
Logical request #R42: transfer 100 from A to B
   |
   +-- Attempt 1: deadlock -> rollback
   |
   +-- Attempt 2: serialization failure -> rollback
   |
   +-- Attempt 3: commit succeeded
```

If you only measure attempts, you might report three tries and two errors. If you only measure logical requests, you report one successful request while missing the cost of retries. Both perspectives are necessary:

| Metric | How to Count |
|---|---|
| Logical request success rate | Successful business requests / accepted requests. |
| Attempt success rate | Successfully committed attempts / total completed attempts. |
| Retry rate | Additional attempts due to retries / logical requests or total attempts, depending on the published definition. |
| Attempts per request | Total attempts / logical requests. |
| Final failure rate | Logical requests that ultimately failed / accepted requests. |

Do not lump deadlock errors that succeeded on retry together with final business failures. Report concurrency errors, retry counts, and final failed requests separately.

## 3. Defining Latency Measurement Boundaries

Latency is only meaningful when start and end boundaries are defined consistently. For a transaction going through a connection pool, it can be broken down into stages:

```text
Request arrives
   |
   +-- Wait to acquire connection from pool
   |
   +-- Begin transaction
   |
   +-- Execute SQL statements
   |       +-- CPU/I/O execution time
   |       +-- Lock wait time
   |
   +-- Send COMMIT and wait for acknowledgment
   |
   +-- Transaction completes
```

You should collect at least:

1. **End-to-end latency:** from when the system receives the request until the response is returned to the caller.
2. **Pool acquisition latency:** time spent waiting for a connection.
3. **Transaction latency:** from the start of the attempt or `BEGIN` until commit/rollback acknowledgment is received.
4. **Statement latency:** duration of individual SQL statements or statement groups.
5. **Commit latency:** from sending commit until the client receives confirmation.
6. **Retry/backoff time:** time spent on retries and the wait intervals between them.

If you only measure the duration of the `UPDATE` statement, you miss connection wait time, earlier reads, locks, commit, and retries. If you only measure end-to-end latency, you see overall experience but cannot easily tell which layer has the bottleneck. Use both aggregate and component metrics.

For an API using transactions, the end-to-end start mark is usually when the request arrives at the service; the end mark is when the response is produced and sent according to the system's telemetry definition. The transaction mark should start before `BEGIN` or before the first call that may implicitly open a transaction, and end after commit/rollback has been confirmed.

## 4. Formulas and Calculation Examples

Suppose a measurement runs for 5 minutes:

- 150,000 logical requests are accepted.
- 147,000 requests succeed.
- 3,000 requests ultimately fail.
- 155,500 attempts are executed because some requests retry.
- 147,000 attempts commit successfully; the rest fail or are canceled.

Successful throughput:

\[
TPS_{success} = \frac{147,000}{300} = 490
\]

Logical request success rate:

\[
Success\ Rate = \frac{147,000}{150,000} \times 100\% = 98\%
\]

Average attempts per logical request:

\[
Attempts/request = \frac{155,500}{150,000} \approx 1.037
\]

Retry rate based on additional attempts per logical request:

\[
Retry\ Rate = \frac{155,500 - 150,000}{150,000} \times 100\% \approx 3.67\%
\]

Retry rate formulas may differ across organizations. What matters is stating the denominator clearly: percentage of requests that had to retry, percentage of attempts that were retries, or additional attempts per logical request.

## 5. Measuring Latency with Distributions and Histograms

To compute reliable percentiles, store latency distributions using histograms or a sample-collection system that supports percentiles. Do not average per-minute p99 values to derive an hourly p99; percentiles are not linearly aggregatable like sums and counts.

Histograms group latency into buckets. For example:

| Bucket | Transactions |
|---|---:|
| 0–10 ms | 12,000 |
| 10–25 ms | 28,000 |
| 25–50 ms | 35,000 |
| 50–100 ms | 18,000 |
| 100–250 ms | 5,000 |
| 250 ms–1 s | 1,500 |
| Over 1 s | 500 |

Buckets must be granular enough around the target latency zone and the tail. If all values above 100 ms fall into a single bucket, you cannot distinguish whether p99 is 110 ms or 5 seconds.

When telemetry uses cumulative histogram buckets, percentiles are estimated from observation counts across buckets. When using HDR Histogram or similar structures, configure the value range and precision to match real latencies.

## 6. How Throughput and Latency Change with Concurrency

As the number of concurrent workers increases, throughput initially rises because the database has more work to perform while some workers wait on I/O. Beyond a certain point, resources begin to saturate. Throughput may plateau, while latency and errors rise rapidly.

A conceptual curve:

```text
Throughput
   ^                    __________
   |                ___/
   |            ___/
   |        ___/
   |    ___/
   +--------------------------------> Concurrency
                         saturation zone
```

Latency typically shows an inverse shape in terms of growth rate:

```text
Latency
   ^                         /
   |                       _/
   |                    __/
   |                ___/
   |___________ ___/
   +--------------------------------> Concurrency
                         sharp queuing zone
```

At low concurrency, adding workers can increase CPU and I/O utilization. Once CPU, storage, connection pool, lock manager, or a hot data row reaches its limit, additional workers mainly create more queuing. Therefore, you should not assume more connections are always better.

## 7. Little's Law and the Relationship Between Concurrency, Throughput, and Latency

In a stable system, Little's Law describes the relationship:

\[
L = \lambda W
\]

Where:

- `L`: average amount of work currently in the system (in-flight work).
- `λ`: average arrival or completion rate in steady state.
- `W`: average time a unit of work spends in the system.

For example, if the system maintains an average of 120 transactions running or waiting and throughput is 600 transactions/second, the average time in the system is approximately:

\[
W = \frac{L}{\lambda} = \frac{120}{600} = 0.2\text{ seconds}
\]

This is an average relationship under steady-state conditions, not a formula to derive p99. When the system is unstable, backlog grows continuously, or work is dropped, apply it with caution.

Little's Law helps sanity-check measurements. If a dashboard reports average concurrency of 100, throughput of 1,000 TPS, and average latency of 5 seconds, the numbers do not match the same measurement boundary and work set; inspect the definitions or telemetry data.

## 8. Closed-Loop and Open-Loop Load Tests

Two common load models can produce very different results.

### 8.1. Closed-Loop: Fixed Number of Workers

Each worker sends one request, waits for it to finish, and only then sends the next request. With 100 workers, concurrent requests are generally bounded near that level.

Advantages:

- Easy to simulate certain applications with fixed workers.
- Easy to control the number of concurrent users.
- Does not generate new requests when all workers are busy.

A limitation is that when the system slows down, the request sending rate automatically drops. This can mask overload because the client throttles itself based on latency.

### 8.2. Open-Loop: Predetermined Arrival Rate

The generator emits requests at a target rate, such as 500 requests/second, regardless of whether previous requests have completed. This model fits when testing a system against an expected arrival rate.

Advantages:

- Clearly reflects offered load.
- Exposes backlog, timeouts, and dropped requests when the system cannot keep up.
- Suitable for identifying sustainable load thresholds.

A limitation is needing to manage queued requests and prevent the load generator itself from becoming the bottleneck.

### 8.3. Coordinated Omission

An issue in closed-loop load tests is coordinated omission. When the server slows down, waiting workers do not send new requests. Requests that should have been sent during the slowdown never appear in the latency sample. Percentile results can look better than the actual experience of a system receiving continuous load.

With open-loop testing, record all of the following:

- Scheduled requests to send.
- Actually sent requests.
- Completed requests.
- Requests dropped or timed out before entering the system.
- Requests still in-flight when the test ends.

Do not measure latency only for completed requests while ignoring dropped ones. If the tool supports coordinated-omission correction or records latency from the intended scheduled send time, configure and state the calculation method explicitly.

## 9. Designing a Representative Workload

A benchmark is only meaningful when the workload resembles real behavior. Describe the workload before running:

- Read/write transaction ratio.
- Number of SQL statements per transaction.
- Average number and distribution of affected rows.
- Key overlap degree (hot keys) and data distribution.
- Proportion of transactions accessing the same rows or ranges.
- Isolation level and commit mode.
- Payload size, indexes, foreign keys, and triggers.
- Expected business error and retry rates.

Example workload:

| Transaction Type | Share | Work |
|---|---:|---|
| Read profile | 50% | Read one customer and several relations. |
| Update inventory | 20% | Check and deduct quantity by product. |
| Create order | 20% | Insert order, order lines, and update reservation. |
| Cancel order | 10% | Change status, restore reservation, and write audit. |

If every worker updates the same counter row, the benchmark primarily measures contention on a hot row. If data is uniformly distributed, results can differ drastically. You must model the real access distribution, including hot-data cases if the real system has them.

## 10. Preparing the Benchmark Environment

Before measuring:

1. Use a database and test dataset sized closely enough to the target workload.
2. Record DBMS version, schema, indexes, isolation level, and key settings.
3. Pin or record server, storage, network, connection pool, and JVM configurations.
4. Separate generator load from database load; check CPU, network, and memory on the load-generating machine.
5. Ensure no unrelated backups, migrations, or batch jobs skew the measurement, or explicitly note them if they are part of the real workload.
6. Initialize data and caches consistently across runs.
7. Verify the test implements proper transaction semantics and check invariants after completion.

Do not compare two results if one run used a warm cache and the other used a cold cache without stating it clearly. Likewise, do not compare TPS across two DBMSs when schema, indexes, durability, replication, or commit acknowledgment levels differ.

## 11. Benchmark Execution Procedure

A measurement run can be divided into phases:

### 11.1. Warm-up

Run the workload before collecting official metrics so JVM JIT, connection pools, prepared statements, buffer caches, and internal structures reach steady state. Exclude warm-up from steady-state results if the goal is measuring post-warmup performance.

### 11.2. Ramp-up

Gradually increase concurrency or offered load in steps, such as 10, 25, 50, 100, 150, and 200 workers. At each step, wait for the system to stabilize before measuring.

### 11.3. Steady-State Measurement

Hold the load long enough to collect representative samples and observe resource saturation, lock waits, retries, GC, and log flushes. A measurement that is too short may miss checkpoints, autovacuum, purges, or load cycles.

### 11.4. Cool-down and Verification

Stop generating load, wait for in-flight requests to finish or record those canceled, then inspect final data. Verify committed transaction counts, errors, invariants, and remaining backlog.

Repeat each load level multiple times. Report the median across runs or the distribution of results rather than picking only the best run.

## 12. Instrumentation in Java Applications

Application-tier instrumentation links transactions to business operations and commit outcomes. Use a monotonic clock like `System.nanoTime()` to measure intervals; do not use `System.currentTimeMillis()` to compute duration because wall-clock time can be adjusted.

Conceptual example with Micrometer:

```java
try (Connection connection = dataSource.getConnection()) {
    // Start measuring after acquiring the connection to exclude pool wait
    // from transaction duration.
    Timer.Sample sample = Timer.start(registry);
    String outcome = "failure";
    try {
        connection.setAutoCommit(false);
        executeBusinessTransaction(connection);
        connection.commit();
        outcome = "success";
    } catch (SQLException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        sample.stop(Timer.builder("db.transaction.duration")
            .tag("operation", "create_order")
            .tag("outcome", outcome)
            .register(registry));
    }
}
```

This is a simplified example. Production code must classify errors, handle unsafe connections after rollback failure or unknown commit outcomes, and measure connection acquisition time separately if needed. With retries, each attempt can have its own timer; the logical request has a timer covering all retries and backoff.

### 12.1. Metrics to Export

A metric suite may include:

| Metric | Type | Purpose |
|---|---|---|
| `db.logical_transactions_total` | Counter | Completed business requests by outcome. |
| `db.transaction.attempts_total` | Counter | Number of database transaction attempts. |
| `db.transaction.duration` | Histogram/Timer | Distribution of attempt duration until commit/rollback. |
| `db.logical_request.duration` | Histogram/Timer | End-to-end latency of potentially retried requests. |
| `db.transaction.retries_total` | Counter | Retry count by error type. |
| `db.pool.acquire.duration` | Histogram/Timer | Connection pool wait duration. |
| `db.transaction.in_flight` | Gauge | Number of active attempts. |
| `db.transaction.commit.duration` | Histogram/Timer | Time for commit confirmation. |

Metric names should follow project telemetry conventions. Avoid high-cardinality labels such as `order_id`, `customer_id`, full SQL, or request UUIDs; they can blow up metrics system size rapidly. Use low-cardinality labels such as `operation`, `outcome`, `db_system`, and `error_category`.

## 13. Measuring at the Database and Infrastructure Layers

Application metrics show user experience and transaction outcomes. Database metrics help explain the causes:

- CPU utilization and runnable queue.
- Storage latency, IOPS, throughput, and fsync/log flush.
- Buffer/cache hit ratio and physical reads.
- Lock wait time, deadlock count, and waiting transactions.
- Active/idle connections and pool saturation.
- Transaction age, long-running queries, and open transactions.
- WAL/redo/undo generation and checkpoint/purge/vacuum activity.
- Replication lag if transactions wait on replicas or commit synchronously.
- Temp space, sort/hash spills, and memory pressure.

No single database metric explains overall performance. For instance, low CPU with high latency may indicate lock waits or storage bottlenecks. High CPU may stem from poor query plans, internal latch contention, or generator load. Place application metrics alongside DBMS and OS metrics on the same timeline.

## 14. Distinguishing Concurrency Errors from Business Errors

Success rate is only meaningful when errors are categorized. Some categories include:

| Category | Examples | Operational Meaning |
|---|---|---|
| Deadlock | Transaction chosen as victim. | Whole transaction can be retried; investigate lock ordering. |
| Serialization conflict | SSI or snapshot update conflict. | Retry whole transaction with a new snapshot if safe. |
| Lock timeout/NOWAIT | Failed to acquire lock within limit. | May return busy or retry with backoff. |
| Constraint violation | Unique, FK, check constraint. | Usually data or business conflict; do not retry blindly. |
| Validation/business rejection | Insufficient balance, out of stock, invalid state. | Expected business outcome, not necessarily an infrastructure failure. |
| Connection/network error | Connection lost before or during commit. | Outcome may be unknown; reconcile using idempotency key. |
| Client cancellation/timeout | Caller timed out waiting. | Must determine whether the statement and transaction actually finished. |

You can report two rates: technical success rate (confirmed database commit) and business success rate (request achieved business goal). A request rejected due to being out of stock may be a technically successful database transaction that could not fulfill the business action; do not group it with deadlocks.

## 15. Identifying Sustainable Capacity

Peak throughput is the highest throughput observed over a short interval. Sustainable capacity is the load level the system can maintain over a representative duration while still meeting latency, success rate, and resource SLOs.

Example benchmark SLO:

- Logical request success rate at least 99.9% (excluding separately defined business rejections).
- p95 transaction latency under 100 ms.
- p99 transaction latency under 300 ms.
- Deadlock/serialization retry rate below an agreed threshold.
- Queue backlog does not grow continuously.
- CPU, storage, and connection pool retain operational headroom.

These numbers are examples only. Actual thresholds must come from product SLAs/SLOs and workload characteristics. The highest load level that still meets all criteria over a sufficiently long period is the candidate sustainable capacity; do not pick the peak TPS point if p99 or error rate already exceeds thresholds there.

## 16. Reading Benchmark Results

A good report should include a table across concurrency or offered load levels:

| Concurrency | Offered req/s | Successful TPS | p50 | p95 | p99 | Success rate | Retry rate |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 100 | 98 | 8 ms | 18 ms | 30 ms | 99.9% | 0.1% |
| 25 | 250 | 242 | 10 ms | 25 ms | 45 ms | 99.8% | 0.2% |
| 50 | 500 | 470 | 15 ms | 55 ms | 120 ms | 99.4% | 0.8% |
| 100 | 1,000 | 620 | 35 ms | 180 ms | 900 ms | 96.0% | 4.5% |

These numbers only illustrate presentation. At concurrency 100, offered load increases while successful TPS rises only slightly, and p99 and retry rate jump sharply. This signals the system is near or past saturation; adding more workers may only enlarge queues and latency.

State units and column definitions clearly. `Successful TPS` must represent either committed logical transactions or committed attempts according to the chosen definition. Do not mix the two types in the same chart.

## 17. Measurement and Benchmarking Tools

Several tools can be used depending on the objective:

- **pgbench:** benchmarks PostgreSQL workloads, executes transaction scripts across multiple clients, and reports TPS/latency.
- **sysbench:** generates database workloads, especially popular for MySQL and several other backends.
- **JMeter or Gatling:** simulates request/API flows and mixed workloads from the application perspective.
- **k6:** generates load by arrival rate or virtual users, useful for open-loop/closed-loop API testing.
- **Custom JDBC harness:** suitable when exact control over transactions, barriers, datasets, and concurrency errors is required.
- **Micrometer/Prometheus/Grafana or equivalent telemetry:** collects continuous metrics across application and infrastructure layers.

Do not use microbenchmarks like JMH as a substitute for end-to-end database benchmarks. JMH suits measuring small JVM code segments; real transactions also depend on network, driver, pool, database, storage, and concurrency.

## 18. Common Measurement Mistakes

1. **Counting sent requests instead of committed transactions:** inflates throughput.
2. **Reporting only average latency:** hides p95/p99 and the slow tail.
3. **Failing to separate logical requests and retry attempts:** distorts success and retry rates.
4. **Using only closed-loop tests:** may miss load that would have arrived while the system was slow.
5. **Not measuring dropped requests:** results look artificially good because hard requests disappeared from the sample.
6. **Saturated load generator:** low TPS happens because the load machine cannot send enough requests, not because of the database.
7. **Dataset too small or too uniform:** fails to represent real caching, indexing, and hot-key contention.
8. **Running for only a few seconds:** misses warm-up, checkpoints, purges, and load variability.
9. **Skipping correctness checks after benchmarking:** throughput is high, yet transactions may be lost or duplicated.
10. **Comparing non-equivalent configurations:** differing durability, isolation levels, replication, or schemas.
11. **Omitting configuration and version records:** results cannot be reproduced.
12. **Cherry-picking the best run:** conceals variance across runs.

## 19. End-to-End Measurement Workflow

1. Define the logical transaction unit and success/failure criteria.
2. Choose a realistic workload mix, dataset, and access distribution.
3. Set measurement boundaries for end-to-end, pool, transaction, statement, and commit stages.
4. Instrument counters, histograms, retries, and in-flight work at the application tier.
5. Collect CPU, I/O, lock waits, deadlocks, connection pool, and transaction age metrics at the database/infrastructure tier.
6. Select closed-loop, open-loop, or both; record offered load and dropped requests.
7. Perform warm-up, ramp-up, steady-state measurement, and cool-down on a fixed schedule.
8. Increase concurrency across multiple levels to locate throughput saturation and latency inflection points.
9. Repeat runs and report distributions rather than just the best result.
10. Verify final data, invariants, commit counts, errors, retries, and backlog.
11. Determine sustainable capacity against SLOs, not just peak TPS.
12. Archive DBMS version, schema, indexes, configuration, data seed, and load generator settings with the report.

## 20. Checklist for Concurrency Performance Reports

- [ ] Defined logical transactions and attempts.
- [ ] Throughput calculated from completed/committed transactions under an explicit definition.
- [ ] Measured both end-to-end latency and transaction latency.
- [ ] Reported p50, p95, p99, and sample count.
- [ ] Calculated success rate, final failure rate, and retry rate separately.
- [ ] Classified deadlock, serialization, timeout, constraint, and business errors.
- [ ] Recorded offered load, completed throughput, in-flight, and dropped requests.
- [ ] Considered coordinated omission in the load model.
- [ ] Verified the load generator is not the bottleneck.
- [ ] Representative workload mix, dataset, and hot-key distribution.
- [ ] Executed warm-up, ramp-up, steady-state measurement, and multiple repetitions.
- [ ] Collected DBMS, connection pool, CPU, storage, and lock wait metrics.
- [ ] Verified invariants and data after the benchmark.
- [ ] Identified sustainable capacity against SLOs.
- [ ] Report records versions, configurations, and measurement boundaries for reproducibility.

Measuring throughput, latency, and transaction success rate requires looking simultaneously at submitted work, committed work, and outcome quality. Throughput indicates completion capacity; latency percentiles show how long users wait; success and retry rates show whether the system maintains reliability under load. When you measure at proper boundaries, use a representative workload, and correlate application metrics with database metrics, you can identify sustainable concurrency rather than merely maximizing a single TPS figure.
