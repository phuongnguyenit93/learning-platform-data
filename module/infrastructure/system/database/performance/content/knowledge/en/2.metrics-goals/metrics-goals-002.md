# Transaction, Query, and Successful Request Throughput

In database performance optimization, the processing time of a single query tells only part of the story. When a system serves many concurrent users, we also need to know how much work the database and application complete per second. That quantity is called **throughput**.

Throughput helps answer questions such as: how many transactions does the system process per second, how many SQL statements does it execute per second, how many requests succeed, and how does processing capacity change as load increases. For the numbers to be meaningful, you must clearly define what type of work is being counted, at which layer it is counted, and which outcomes qualify as successful.

## 1. Distinguishing Request, Query, and Transaction Throughput

A single user request can pass through multiple layers before completing. For example, placing an order sends an HTTP request to the application; the application checks inventory, inserts the order, and updates quantities using several SQL statements across one or more transactions. Therefore, the number of requests, SQL statements, and transactions are not necessarily equal.

| Metric | Common Unit | Event Counted | Meaning |
|---|---|---|---|
| RPS (*requests per second*) | requests/second | Application requests received or completed, depending on measurement definition | Serving capacity at the API or service layer |
| QPS (*queries per second*) | queries/second | Query statements executed by the database | Activity level of the data access layer |
| TPS (*transactions per second*) | transactions/second | Database transactions ending in a commit | Number of transactional units of work recorded as complete |
| Goodput | successful work/second | Requests or transactions meeting the defined success criteria | Amount of useful work the system actually completes |

### RPS: Request Throughput

RPS is typically measured at the API gateway or application service. It is important to distinguish between **request arrival rate** and **request completion rate**. Arrival rate indicates the load the system must accept; completion rate indicates how many requests the system actually finishes processing during that interval. If queues grow continuously, arrival rate can exceed completion rate even while incoming traffic charts look fine.

When measuring at the application layer, specify the scope: an HTTP request, a business command, or a service call. A single request might not hit the database at all because data is served from cache, or it might trigger multiple reads or writes.

### QPS: Query Throughput

QPS represents the number of query statements the DBMS executes per second. This metric helps observe data access load, though it does not directly reflect completed business operations. A simple point-lookup query and a multi-table aggregation query may both count as one execution, even though their CPU cost, I/O, and execution time differ vastly.

When counting QPS, establish a consistent convention for batched statements, repeated statements, and internal queries. A single batch submission may contain multiple statements; depending on the measurement tool, it may be recorded as one call or multiple executions. Use the same convention when comparing test runs.

### TPS: Transaction Throughput

TPS is usually measured as the number of committed transactions per second. A transaction may contain multiple SQL statements yet counts as only one transaction upon completion. Transactions that are rolled back, aborted, or still in-flight are not counted as successful transactions.

Do not equate database TPS with business transaction count. One business operation may use multiple database transactions, or multiple business operations may be handled within a single database transaction. Choose a counting boundary appropriate for the question being measured and state that boundary explicitly in the report.

### Goodput: Successful Throughput

Goodput measures the amount of useful work completed per unit of time. For an API, that might be the number of requests returning a successful response per the API contract each second. For a database, that might be the number of transactions committed while satisfying data correctness requirements each second.

Goodput is especially critical under heavy load. If the system receives 1,000 requests per second yet only completes 700 successfully, the figure of 1,000 RPS does not represent effective serving capacity. When reporting, place total throughput and successful throughput side by side.

## 2. Formulas and Counting Conventions

For a measurement interval of duration \(T\) seconds, throughput is calculated as:

\[
\text{Throughput} = \frac{\text{Number of events counted in the interval}}{T}
\]

Successful throughput (goodput) is calculated as:

\[
\text{Goodput} = \frac{\text{Number of successfully completed events}}{T}
\]

Success rate and error rate provide an additional view into processing quality:

\[
\text{Success Rate} = \frac{\text{Successful count}}{\text{Total completed count}} \times 100\%
\]

\[
\text{Error Rate} = \frac{\text{Error count}}{\text{Total completed count}} \times 100\%
\]

The denominator must be defined consistently. If the report includes timed-out requests, rejected requests, and requests that fail before completion, state clearly how they are categorized. Requests still sitting in a queue when the measurement ends should not be counted as completed requests.

### Defining What Counts as Success

Success criteria should align with the semantics of the operation:

- For reads, the result must be returned validly and satisfy the data contract.
- For writes, the data must be committed and satisfy all required business invariants.
- For transactions, a commit marks completion at the database layer; if measuring business success, you must also inspect the outcome returned by the application.
- For operations with a latency deadline, a response returned after the specified threshold may be classified as failing the target, even if it eventually completes.

Do not treat every HTTP 2xx response as a business success if the application returns an error inside the response body. Similarly, an SQL statement executing without syntax errors does not prove the transaction committed or the data reached the desired state.

### Handling Retries and Duplicate Requests

When a request fails transiently, the application may retry it. Separate **attempts** from **logical operations**. If every retry is counted as a new request, RPS may rise while actual completed work does not. For operations with an idempotency key, count each successful logical operation once; separately record total attempts, retry count, and deduplicated requests.

For writes, account for the possibility that an initial attempt committed even though the response was lost. Retries lacking an idempotency mechanism can create duplicate records or transactions. Throughput reports should be based on unique business outcomes, while retaining SQL execution counts to analyze incurred overhead.

### Choosing the Measurement Window

Always record the duration and aggregation method. For example, 60,000 requests completed over 5 minutes equals an average of 200 requests/second. However, a 5-minute average can hide a 1-minute bottleneck or a brief burst of elevated errors.

Store metrics in short windows, such as 10 or 60 seconds, and then aggregate for the entire test. When comparing two runs, use the same window length and the same warm-up exclusion rule. Avoid comparing one run averaged over its entire duration against another run measured only during steady state.

## 3. Designing Repeatable Throughput Measurements

A throughput number is only comparable when the test workload is described clearly enough. Before running, define:

1. **Measurement scope:** API, SQL query, database transaction, or complete business workflow.
2. **Workload mix:** read/write ratio, query types, data sizes, number of tables involved, and transaction length.
3. **Load level:** request arrival rate, concurrent users, ramp-up profile, and steady-state duration.
4. **Data conditions:** dataset size, key distribution, cache warmness, and index state.
5. **Environment conditions:** hardware specifications, software versions, connection settings, resource limits, and background tasks.
6. **Success criteria:** which outcomes count, and how timeouts, rollbacks, retries, and rejected requests are handled.

### Collecting Metrics Across Multiple Layers

Do not rely solely on a single counter in the database. Pair application metrics with DBMS metrics to understand how incoming work translates into results.

| Observation Layer | Metrics to Collect | Question to Answer |
|---|---|---|
| Application | incoming, completed, succeeded, error, timeout, retry counts, queue depth, in-flight requests | How much work is the application accepting and completing? |
| Transaction | commits, rollbacks, transaction duration, open transactions | How many transactions finish successfully and are any held open too long? |
| Query | execution counts by query group, rows read/written, execution time | Which queries account for most of the activity or cost? |
| Database Resources | CPU, I/O, storage latency, buffer cache, locks, connections, and queues | Which resource is limiting throughput? |

Group queries by pattern or operation type rather than tagging them with full SQL strings containing per-user literal values. This helps identify resource-intensive queries while keeping metric cardinality compact and easy to aggregate.

### Load Testing Procedure

A practical procedure may include the following steps:

1. Prepare a dataset close to the scale and data distribution expected in production.
2. Start the system and run a warm-up phase so caches, connections, and background components reach an appropriate state.
3. Increase load in controlled steps, recording arrival rate, in-flight request count, and completion throughput.
4. Hold each load level long enough to observe steady state, latency, errors, and resource utilization.
5. Repeat measurements to assess variance; keep configuration and test scripts identical across runs.
6. If cold-start behavior must be evaluated, run it as a separate scenario and explicitly note the cache state.

The load generator itself must also have sufficient capacity. If the test tool's CPU, network, or thread pool hits a limit, the results will reflect the load generator's ceiling rather than the database's. Monitor resources on both sides.

## 4. Relationship Between Throughput, Latency, and Concurrency

Throughput cannot be evaluated independently of latency. As load increases, a system typically increases throughput until a resource becomes a bottleneck. Beyond that point, queues and wait times can climb rapidly while throughput increases very little, plateaus, or drops.

A system can achieve high throughput by keeping many requests in flight concurrently, but that does not mean individual requests respond quickly. Therefore, examine throughput alongside average latency, p95 or p99, error rates, and queued request counts. Latency percentiles reveal the experience of slow requests, which averages often conceal.

Little's Law describes the relationship between the average number of items in a system, throughput, and the time spent in the system:

\[
L = \lambda \times W
\]

Where:

- \(L\) is the average number of requests currently being processed or waiting to be processed.
- \(\lambda\) is the average completion throughput per unit of time.
- \(W\) is the average time a request spends in the system.

For example, if the system completes an average of 200 requests/second and each request spends an average of 0.25 seconds in the system, the average number of active or waiting requests is approximately 50. This serves as a sanity check for concurrency metrics, not a formula to replace actual measurement.

When throughput stops scaling with load, check CPU, disk read/write latency, cache hit ratio, lock contention, connection count, connection acquisition wait time, and queue length. For example, increasing connection limits may raise concurrency, yet can also cause more queries to contend for CPU or locks, reducing successful throughput.

## 5. Calculation and Interpretation Example

Suppose a load test runs steadily for 300 seconds and records:

- 33,000 application requests finished; of these, 30,000 succeeded and 3,000 failed.
- 30,000 database transactions committed; failed transactions are excluded from this count.
- 450,000 SQL statements were executed during the same measurement interval.

We can compute:

| Metric | Calculation | Result |
|---|---:|---:|
| Completed request rate | 33,000 / 300 | 110 RPS |
| Successful request throughput | 30,000 / 300 | 100 requests/second |
| Success rate | 30,000 / 33,000 × 100% | approx. 90.9% |
| Committed transaction throughput | 30,000 / 300 | 100 TPS |
| SQL statement throughput | 450,000 / 300 | 1,500 QPS |

If all 450,000 statements belonged to the 30,000 committed transactions, each transaction executed an average of 15 statements. If the statement count also includes rolled-back transactions, health-check queries, or background work, this division cannot be used to conclude the average number of statements per successful transaction. Metrics grouped by transaction or operation type are needed to confirm.

The results show the database executes 1,500 statements per second and commits 100 transactions per second, while the application successfully completes 100 requests per second. The ~9.1% error rate is a signal requiring investigation. Simply increasing total QPS or RPS will not fix the issue if the success rate does not improve.

## 6. Setting Meaningful Throughput Goals

A goal like "the database must reach 2,000 QPS" is usually insufficient to guide optimization. High QPS can result from the application generating excessive small queries, repeated queries, or retries. A useful goal must specify the workload, success conditions, and service quality limits.

You can write a goal using a template like:

> With a defined dataset size, read/write mix, and concurrency level, the system must sustain at least **N successful transactions per second** for **T minutes**, with p95 not exceeding **L**, error rate not exceeding **E**, while CPU, I/O, and connection utilization remain within operational limits.

Here, N, T, L, and E must be derived from product requirements, expected traffic, and service-level commitments. Do not take a peak number measured over a few seconds as a long-term operational target.

When drafting a goal table, include at least the following fields:

| Goal Component | Details to Specify |
|---|---|
| Workload scenario | business operation type, read/write ratio, data size |
| Load level | arrival rate and concurrent operations |
| Minimum goodput | successful requests or transactions per second |
| Latency limit | p95/p99 or per-request time threshold |
| Error limit | allowable timeouts, rollbacks, and application errors |
| Resource limits | CPU, I/O, memory, and connections |
| Sustained duration | time period over which the system must hold the target |

Set separate goals for workloads with different characteristics, such as key-based reads, reporting queries, and transactional writes. Collapsing everything into a single number can hide how one query group degrades the quality of another.

## 7. Using Throughput to Evaluate Optimization Changes

When changing indexes, SQL statements, connection settings, or transaction management, re-run the same workload scenario and compare metrics before and after. A change is considered beneficial when successful work increases or holds more steadily, while latency, errors, and resource consumption continue to meet targets.

For example, after adding an index, QPS might drop because each business flow needs fewer statements, while TPS and goodput increase due to shorter query durations. That can still be a great result. Conversely, a sharp increase in QPS caused by retries or redundant queries is not a sign of improvement if completed business transactions do not increase.

To ensure reliable comparisons:

- Use the same dataset, test script, read/write mix, concurrency, and measurement duration.
- Keep warm-up or cold-cache conditions consistent between runs.
- Document application versions, database configurations, and environment changes.
- Compare across individual time windows rather than looking only at the full-test average.
- Cross-reference throughput with p95/p99 latency, error rate, rollbacks, retries, and resource usage.
- Repeat runs to determine whether results are consistent or just random variance.

If successful throughput increases yet p99 latency exceeds the threshold, the change may be heavily impacting a subset of users. If throughput stays constant while CPU or I/O drops substantially, the change may create valuable headroom for peak traffic. Evaluate against agreed-upon goals rather than cherry-picking whichever metric appears to rise.

## 8. Common Pitfalls

1. **Counting incoming requests as completed requests:** queues can grow even when the system cannot keep up.
2. **Equating QPS, TPS, and RPS:** the three metrics count different types of events.
3. **Ignoring errors and timeouts:** high total throughput can coincide with low goodput.
4. **Counting retries as new work:** attempt counts rise while completed logical operations do not.
5. **Measuring only over short intervals:** results may fail to reflect steady state or background load.
6. **Using too small a dataset:** caches and indexes behave very differently once data reaches production scale.
7. **Failing to monitor the load generator:** limits in the testing tool can lead to false conclusions about the database.
8. **Reporting only a single average:** short bottlenecks and tail latency can be obscured.
9. **Failing to document counting conventions:** two runs may not share the same definition of success or query scope.

## 9. Checklist Before Publishing Results

- [ ] Clearly defined whether events are counted at the application, query, or transaction layer.
- [ ] Distinguished arrival rate, completion rate, and goodput.
- [ ] Specified how commits, rollbacks, timeouts, retries, and duplicate requests are counted.
- [ ] Recorded measurement duration, aggregation windows, and warm-up phase.
- [ ] Described dataset, read/write mix, and concurrency level.
- [ ] Collected application, transaction, query, and database resource metrics.
- [ ] Tracked latency percentiles, error rates, and queues alongside throughput.
- [ ] Verified the load generator is not the bottleneck.
- [ ] Repeated runs and compared under identical conditions.
- [ ] Throughput goals are tied to success criteria and service quality limits.

Throughput measures the amount of work a system completes over a period of time. RPS indicates request serving pace at the application layer, QPS describes query execution activity, TPS reflects committed transactions, and goodput captures successful work. By defining clear counting boundaries and pairing these metrics with latency, error rates, and resource utilization, engineering teams can pinpoint current limits and verify the impact of each database optimization change.
