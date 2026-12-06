# Defining Latency and Throughput Requirements

A system can store data accurately and still fail business expectations: an order search page takes several seconds to load, or a database handles 10 users fine but stalls when many requests arrive together. Before choosing a database, designing tables, indexes, or the Java persistence layer, you must specify **acceptable latency** and **the workload volume the system must sustain** using measurable, verifiable requirements.

This lesson belongs to the **Storage Requirements** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Defining performance requirements guides downstream decisions on data modeling, queries and indexes, transactions and isolation, concurrency control, Java connection management, error handling and retries, schema evolution, security, backups, and operational tuning.

## 1. Latency and Throughput Are Different Quantities

**Latency** is the time taken for **one operation** to complete, measured from a clearly defined start point to a clearly defined end point. Common units are milliseconds (`ms`), and occasionally microseconds (`µs`) or seconds (`s`).

Example: timing starts when the API receives an order lookup request and ends once the API finishes building the response. If that takes 85 ms, the request's latency is 85 ms.

**Throughput** is the **number of work units completed within a time interval**. Units must specify what is being counted:

- `requests/second` (**RPS**): API requests completed per second.
- `transactions/second` (**TPS**): transactions completed per second; specify whether business or database transactions.
- `queries/second` or `operations/second`: queries or operations on the data store per second.
- `MiB/s`, `MB/s`: bytes processed or transferred per second. One `MiB` equals `1,048,576` bytes, whereas one `MB` equals `1,000,000` bytes.

Example: an API serving 600 read requests in 1 second has a throughput of 600 RPS during that second. This number **does not tell you** how long individual requests waited: most might finish under 30 ms while a few wait 2 seconds.

| Perspective | Latency | Throughput |
| --- | --- | --- |
| Question | How fast does a single operation finish? | How much work does the system complete per second? |
| Units | `ms`, `s` | `RPS`, `TPS`, `ops/s`, `MiB/s` |
| Key metrics | Distribution, p50, p95, p99, tail wait times | Steady load, peak load, sustainable throughput |
| Common risk | A subset of requests is very slow despite a good average | Queue buildup, saturation, errors/timeouts when load exceeds capacity |
| How to specify | "p99 read latency does not exceed 350 ms" | "Serve 1,200 read requests per second for 30 minutes" |

**Low latency under light load does not prove high throughput.** Conversely, achieving high RPS does not guarantee users receive fast responses or acceptable error rates. Sound performance requirements address both together.

## 2. Before Setting Numbers, Identify Which Operation Is Measured

The same feature has multiple start and end boundaries:

~~~mermaid
flowchart LR
    A["Client sends request"] --> B["API receives request"]
    B --> C["Wait for connection pool"]
    C --> D["DB executes query"]
    D --> E["Process result / business logic"]
    E --> F["COMMIT if writing"]
    F --> G["API sends response"]
    G --> H["Client receives response"]
~~~

You can measure:

1. **Client-perceived latency (end-to-end):** from when the client sends the request until it receives the response. Includes network and intermediaries.
2. **API server latency:** from when the server receives the request until it finishes the response, not necessarily including client network transit.
3. **Connection acquisition wait time:** from requesting a connection until the pool grants one or times out.
4. **Query latency:** time to execute the query, read returned rows, and any overhead included by the measurement tool.
5. **Write transaction latency:** from transaction start until `COMMIT` returns success or error, including waits and constituent queries.

Measuring only a single `SELECT` without measuring pool waits, response serialization, and transaction waits can falsely suggest an API is fast.

Specify the **unit of work**: "fetch one order by ID" is completely different from "list 10,000 orders with all line items". Even for the same SQL statement, latency varies with row count, selectivity, cache residency, and extra ORM-generated queries.

### Distinguishing Three Milestones in a Write Operation

For order creation, key milestones include:

- Java created the object or called `save()`.
- The ORM emitted SQL, or JDBC returned from individual statements.
- **The transaction was confirmed via `COMMIT`** according to the database's durability guarantees.

If the requirement is "saved durably and readable under the published consistency contract", measure latency up to that milestone—typically after transaction commit. ORM `flush()` does not replace `COMMIT`. If the system responds early under an asynchronous model, separate **request acceptance latency** from **durable persistence completion latency** into two distinct targets.

## 3. Latency Must Be Described as a Distribution

Latency fluctuates with load, data volume, cache state, network, lock contention, and background jobs. Hence "average under 100 ms" is usually insufficient.

Suppose there are 100 requests:

- 95 requests complete in 40–80 ms.
- 4 requests take 200–350 ms.
- 1 request takes 2,000 ms.

Even though the majority is fast, one user still waits 2 seconds. To capture the slow tail, use **percentiles**:

| Metric | Practical interpretation |
| --- | --- |
| `p50` (median) | Roughly 50% of samples have latency no higher than p50 under the chosen calculation method. |
| `p95` | Roughly 95% of samples are at or below this value, and ~5% are slower. |
| `p99` | Roughly 99% of samples are at or below this value, and ~1% are slower. |
| `p99.9` | Focuses on the very rare tail; requires enough samples and proper measurement to be meaningful. |
| Mean (average) | Useful for total work and aggregate time analysis, but hides extreme slow requests. |

For instance, a read SLO of **`p99 ≤ 350 ms`** means that among **eligible, in-scope requests within the specified window and load level**, at least roughly 99% finish within 350 ms under the agreed percentile method. It does **not** mean every single request must finish under 350 ms.

When setting SLOs:

- Choose the scope: per API, read/write operation, or transaction group with similar behavior; avoid mixing fast and slow endpoints into one aggregate number.
- Choose the window: 5 minutes for live observation, 30 minutes under peak load for testing, or 30 days for operational SLOs; each serves a different purpose.
- Specify how successes and failures are counted. Measuring latency only on successful requests can make numbers look artificially good when slow requests time out and get excluded.
- Track **error and timeout rates** alongside latency; performance requirements fail if requests are fast only because many fail.
- With small sample sizes, p99/p99.9 fluctuates wildly. Do not judge system stability at p99 from a few dozen requests.
- Use histograms or proper distribution tools; **never average per-host or per-interval p99 values** to compute system-wide p99.

## 4. Define the Workload Before Defining Throughput

A bare `1,000 RPS` figure without context has little meaning. You need to know "1,000 of what requests" and the work mix.

Example for an e-commerce system:

| Work type | Data touched | Access pattern | Factors likely dominating latency |
| --- | --- | --- | --- |
| View order details | Read 1 order, line items, status | Read-heavy; lookup by ID | Indexes, SQL count, ORM N+1, payload size |
| View order history | Read paginated list | Filter by customer, sort by time | Pagination, composite indexes, row count |
| Create order | Write order and multiple line items | Multi-statement transaction | Locks, constraints, WAL, commit, retries |
| Update inventory | Hot read/write | Many requests mutating one SKU | Lock contention, versioning, isolation level |
| Report sync | Read or aggregate large datasets | Background task | I/O and CPU competing with APIs |

Parameters to investigate:

**Read/write ratio.** At 90% reads and 10% writes, a design optimized for constant updates may be suboptimal. Account for read-after-write consistency and cacheability.

**Payload size.** A 1 KB response and a 5 MB download each count as one RPS, yet bandwidth and memory costs differ vastly.

**Access distribution.** Reading a few ultra-popular SKUs creates **hot keys/hot rows**; uniform distributions yield misleading test results. Consider fresh data, historical data, and rare queries.

**Processing amplification.** One API call may issue 1 SQL statement, 10 SQL statements, or a transaction with dozens of updates. Estimate amplification from API RPS to DB ops/s and disk writes.

**Load over time.** Distinguish normal load, peak hours, short bursts, and sustained load duration; a 10-second burst differs from sustaining peak for 30 minutes.

**Accumulated data.** Production datasets may grow from 100 thousand to 50 million records. Testing on a 100-row table cannot replace testing at target scale.

### Where Is Throughput Measured?

Distinguish:

- **Offered load**: requests sent by clients per second.
- **Completed throughput**: requests actually finished per second.
- **Successful throughput**: requests finished successfully under the success criteria per second.

For example, a load generator sends 1,500 requests/s, while the system completes only 1,000 requests/s as the rest queue or time out. Never report "the system achieved 1,500 RPS" just because clients offered that rate. Once arrival rate exceeds sustainable capacity, queues grow and tail latency degrades rapidly.

## 5. A Verifiable Sample Requirement Set

Suppose a team builds a Java order API backed by a relational database. The numbers below **only illustrate how to write requirements**, not universal standards.

| Item | Read order details | Create order |
| --- | --- | --- |
| Unit of measure | One valid `GET /orders/{id}` request | One `POST /orders` request with 1–5 line items |
| Normal load | 400 requests/s | 80 requests/s |
| Target peak load | 1,200 requests/s | 250 requests/s |
| Peak duration | Sustained **30 minutes**, measured after warm-up | Sustained **30 minutes**, measured after warm-up |
| API p95 SLO | ≤ 120 ms | ≤ 300 ms |
| API p99 SLO | ≤ 350 ms | ≤ 800 ms |
| System error rate | ≤ 0.1% during test window | ≤ 0.1% during test window |
| Completion boundary | API response completed | Order creation transaction committed and API response completed |
| Data conditions | ~5 million orders, reading both hot and cold data | Foreign keys, inventory, realistic line-item counts |

Shared assumptions: peak **reads and writes run concurrently**; test window lasts 30 minutes; data distribution reflects production; application version, hardware resources, database configuration, network, and connection pool are explicitly documented. The 0.1% error budget covers system errors (e.g., 5xx, timeouts); client validation errors from bad input are tracked separately so they neither mask nor skew system failures.

To make this an acceptance criterion, also specify:

1. **Measurement source:** server or client latency; collected from API, tracing, or load generator.
2. **Sampling method:** all requests vs. sampled; warm-up excluded; percentile algorithm used.
3. **Success scope:** whether requests receiving a success response before changes commit are counted.
4. **Data correctness rules:** no duplicate orders, no lost inventory updates, no committed transactions missing child rows.
5. **Exit conditions:** sustained load duration, stable queues/connection pools, no growing backlog after load stops.

A concise criterion can be stated as:

> In test environment config X with 5 million orders and concurrent load of 1,200 reads/s plus 250 order creations/s for 30 minutes post-warm-up, the read API must achieve p99 ≤ 350 ms and order creation p99 ≤ 800 ms; system error rate for each group must be ≤ 0.1%, with zero lost or duplicated business records.

This is still only a **proposed target**. Only proper measurement proves whether a solution meets it.

## 6. Estimating Load and Concurrency

When sizing capacity, translate API requirements into downstream costs.

### From RPS to Database Operations

At peak load in the example:

- `1,200` read requests/s, assuming on average `1` SQL query each.
- `250` order-creation requests/s, assuming on average `4` SQL statements each.
- Estimated total: **`1,200 + 250 × 4 = 2,200` SQL statements/s**.

This is a **logical cost estimate**, not a measurement of maximum database throughput. Statements have vastly different costs; a complex `JOIN` is not equivalent to a primary-key `SELECT`. Commits, ORM-generated queries, cache accesses, locks, checkpoints, replicas, and background jobs also add load.

If testing reaches 2,200 statements/s with CPU or disk near saturation, the system lacks headroom for bursts, failovers, or background load. Required headroom must be determined via testing under the target environment and risk profile, rather than assumed from a fixed ratio.

### From Response Volume to Bandwidth

If an average read response carries a 4 KiB payload, outbound payload alone for 1,200 read requests/s generates about:

`1,200 × 4 KiB = 4,800 KiB/s ≈ 4.69 MiB/s.`

This figure **excludes** headers, protocol framing, compression, inbound request payloads, internal DB traffic, replication, and other connections. If payload size grows 10x, network pressure and memory buffers shift dramatically even at unchanged RPS.

### Little's Law: Throughput, Time, and Work in Progress

For a stable system, Little's Law states:

`L = λ × W`

Where:

- `L`: average number of work items inside the system.
- `λ`: average completion rate (items/second), equal to average arrival rate in steady state.
- `W`: average time one item spends in the system (seconds).

For instance, if an API completes **750 requests/second** with an **average duration of 0.12 seconds**, average concurrent requests in flight are roughly:

`750 × 0.12 = 90 concurrent requests.`

**Do not conclude the connection pool must have exactly 90 connections.** A request may spend time on CPU, network, or business logic outside the DB, holding a DB connection for only a fraction of its lifetime. Measure connection hold time, DB load, and pool wait time separately to size the pool. Making a pool too large can increase contention and slow the database down.

Little's Law uses **averages under steady state**; never plug p99 into `W` to estimate concurrent requests. When queues are growing unboundedly, steady state no longer holds.

## 7. Using a Latency Budget to Diagnose Bottlenecks

If a read API targets p99 ≤ 350 ms, breaking down a budget helps guide design:

| Stage | Target budget for analysis |
| --- | ---: |
| Wait for connection pool | 30 ms |
| Database execution and row retrieval | 180 ms |
| Application logic and result mapping | 70 ms |
| Serialization and response writing | 30 ms |
| Buffer for jitter/other overhead | 40 ms |
| **Total illustrative budget** | **350 ms** |

These allocations are **analysis targets**, not measured numbers or statistical guarantees. **Never add stage p99 values together and assume the sum equals end-to-end request p99**; percentiles across distinct distributions do not add linearly like single-request durations. Confirming an SLO requires measuring **end-to-end requests** in the same test.

Use tracing/metrics to answer:

- Are pool waits long because the pool is too small or because transactions hold connections too long?
- Is SQL slow due to missing indexes, wide scans, locks, or I/O?
- Is JPA/Hibernate issuing N+1 queries for one API call?
- Is JSON serialization walking a massive object graph?
- Are multiple transactions contending on one "hot" record?
- Does `COMMIT` latency spike when storage enforces durability or synchronous replication?

Optimize the **actual critical execution path**, not just the neatest-looking Java lines.

## 8. Persistence Constraints Affecting Latency

### Queries and Indexes

Large tables lacking appropriate indexes force filter and sort operations to read excessive data. Indexing heavily queried columns reduces query time yet increases `INSERT`, `UPDATE`, and storage costs. Inspect execution plans and actual rows read before adding indexes.

### Transactions, Isolation, and Concurrency Control

Long transactions hold locks and connections, increasing wait times for concurrent requests. Stricter isolation levels can change concurrency behavior or conflict handling. Never weaken isolation merely to hit a latency target at the expense of lost updates or business corruption.

### Durability, Syncing, and Replication

Write-ahead logging, flushes, checkpoints, and replica acknowledgments affect write latency. Specify durability guarantees **before** comparing benchmark numbers; a setup acknowledging early at risk of losing recent commits is not equivalent to one enforcing stricter durability.

### Connection Pools and Resource Limits

Increasing pool size does not scale throughput indefinitely. Databases have finite CPU, I/O, memory, and effective concurrency; too many active connections can increase context switching, contention, and tail latency. Monitor active connections, wait times, and pool timeouts.

### Caching and Consistency

Caching lowers read latency at the risk of stale data. A read SLO such as "account balance updated immediately after transfer" includes a consistency requirement. Measure cache-hit performance separately from cache-miss/cold-start performance at realistic production ratios.

### Backups, Migrations, and Background Load

Backups, index builds, migrations, and batch jobs create I/O or locks affecting online requests. A system meeting SLOs only when idle in the background may miss targets in production. Test realistic scenarios matching operational schedules.

## 9. Measuring Java Latency at the Right Boundaries

Java can use `System.nanoTime()` to measure elapsed durations. Avoid `System.currentTimeMillis()` for short intervals because it tracks wall-clock time and can jump due to clock adjustments.

Example measuring a JDBC read including connection acquisition, statement preparation, SQL execution, result reading, and resource closing:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.OptionalLong;
import javax.sql.DataSource;

interface LatencyMetrics {
    void recordNanos(String operation, long elapsedNanos);
}

final class AccountReader {
    private final DataSource dataSource;
    private final LatencyMetrics metrics;

    AccountReader(DataSource dataSource, LatencyMetrics metrics) {
        this.dataSource = dataSource;
        this.metrics = metrics;
    }

    OptionalLong loadPoints(long accountId) throws SQLException {
        long started = System.nanoTime();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "SELECT points FROM point_accounts WHERE account_id = ?")) {

            statement.setLong(1, accountId);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                    ? OptionalLong.of(rows.getLong("points"))
                    : OptionalLong.empty();
            }
        } finally {
            metrics.recordNanos(
                "account.read.total",
                System.nanoTime() - started
            );
        }
    }
}
~~~

`LatencyMetrics` is an **illustrative interface** to be backed by a real metrics system (such as Micrometer/Prometheus histograms or equivalent). The `finally` block records duration even when JDBC throws; production instrumentation should also tag success/failure and error classes. Metrics collection must avoid altering exception semantics or adding significant overhead.

This snippet measures **Java-side persistence time**, not full HTTP request time or client network latency. For deeper diagnosis, add separate timers for **connection pool wait**, **SQL execution**, **commit duration**, and **full API time** at explicit boundaries. Use consistent units and metric names, and avoid high-cardinality tags like individual IDs that explode metric series.

### Separating Measurements Under an ORM

With JPA/Hibernate, calling `repository.findById()` does not necessarily run a single query: mappings and fetch strategies can trigger additional SQL. Likewise, `entityManager.persist()` may defer SQL until `flush()`. Correlate service latency with actual SQL statement counts and transaction commit points. Never treat "the repository method returned quickly" as proof data was durably persisted.

## 10. A Reproducible Load-Testing Process

A practical testing process:

1. **Lock targets and scope.** Document APIs/operations, p95/p99, RPS/TPS, error rates, duration, dataset, and exit criteria.
2. **Prepare a representative environment.** Record app config, Java runtime, database, indexes, pool, network, hardware resources, durability settings, and replica count.
3. **Seed realistic scale and skew.** Avoid tiny datasets or lookups hitting only newly inserted keys; simulate hot keys, aged data, and realistic read/write mixes.
4. **Warm up.** Let JIT, connection pools, and caches warm up; measure cold starts separately if required.
5. **Run baseline, ramp-up, and peak loads.** For instance, test 400/80 RPS, ramp to 1,200/250 RPS, and sustain for 30 minutes. Ensure load generators have ample capacity so they do not become the bottleneck.
6. **Collect latency, throughput, errors, and resource metrics together.** Track p50/p95/p99, successful RPS, timeouts, DB CPU, IOPS, queue depth, pool waits, SQL/request, lock waits, GC, and transaction duration.
7. **Verify correctness.** Reconcile order counts, request IDs, balances, or inventory to catch duplicates, lost updates, failed transactions, or inconsistent states.
8. **Repeat under identical conditions and compare.** Record configuration, data, results, and run-to-run variance. Then test key operational scenarios such as cache misses, replica failures, backups, schema migrations, or network throttling.

### Load Generation and Latency Pitfalls

**Closed-loop load test:** clients send a new request only after the previous finishes. When the system slows down, arrival rate drops automatically, understating pressure when real traffic arrives independently of response speed.

**Open-loop / constant-arrival-rate test:** clients attempt to maintain a target arrival rate even while earlier requests are still pending. This better tests sustained offered load, provided the generator has sufficient capacity and safe load caps for the test environment.

Watch out for **coordinated omission**: if measurement tools only record latencies of completed calls and skip delays while generators stalled waiting for prior responses, reported tail latency looks artificially better than real user experience. Choose tools and configurations that measure or correct for this when needed.

Never track only "sent rate"; track **completed**, **successful**, **timed out**, and **in-flight/backlogged** counts. A test hitting target RPS while leaving a massive backlog at shutdown has not demonstrated sustainable capacity.

## 11. Timeouts, Retries, and Protecting SLOs

Under overload, poorly configured timeouts and retries can amplify failures:

~~~mermaid
flowchart TD
    A["Load increases"] --> B["Queues form in DB or pool"]
    B --> C["Latency and timeouts rise"]
    C --> D["Clients retry"]
    D --> E["Effective traffic grows further"]
    E --> B
~~~

To break this loop:

- **Timeouts:** choose intentional deadlines across HTTP, pool, statement, and transaction layers aligned with the end-to-end budget; avoid letting one inner step wait longer than the entire request budget.
- **Retries:** retry only transient errors and operations safe to retry; enforce retry caps, exponential backoff, and jitter. For writes, design idempotency before enabling automatic retries.
- **Load shedding:** consider backpressure, concurrency limits, or controlled rejection when over capacity; clearly document error rates and SLO boundaries.
- **Data integrity:** never strip constraint checks, transaction confirmations, or durability guarantees just to hit a latency target.
- **Prolonged incidents:** define acceptable degraded modes and recovery rules; operational incident SLOs may differ from steady-state benchmark targets.

A target like "p99 under 350 ms" does not mean simply setting a 350 ms timeout: doing so would fail every slow request and make the surviving p99 look artificially clean. **Evaluate latency, timeouts, and error rates together.**

## 12. Sample Requirement Specification Template

Before the Java team designs persistence, fill out a table for each critical operation:

| Field to finalize | Questions to answer |
| --- | --- |
| Business operation | Detail lookup, search, creation, update, or batch processing? |
| Measurement boundary | Client end-to-end, API server, single SQL, or full transaction to commit? |
| Load profile | Read/write mix, row count, payload size, SQL/transaction, hot keys? |
| Test dataset | Row count, data age, indexes, skew, projected growth? |
| Throughput | Target RPS/TPS/ops/s at normal and peak load? |
| Latency | p50/p95/p99 or other thresholds, at which load and time window? |
| Availability and errors | Acceptable timeouts and error rate; retry and duplicate handling? |
| Correctness | Isolation level, read-after-write, durability, transactions, and invariants? |
| Environment | Hardware, network zones, database type, pool, replicas, cache, backups? |
| Verification method | Load generator, metrics, histograms, data checks, repeat runs? |

Short sample specification for order creation:

> For valid order-creation requests containing up to 5 line items, in a staging environment matching target hardware with 5 million existing orders, the system must sustain 250 order creations/s concurrently with 1,200 reads/s for 30 minutes after warm-up. Measured from API receipt until order transaction commit and response completion. Order creation must achieve p95 ≤ 300 ms, p99 ≤ 800 ms, and system error rate ≤ 0.1%; each request ID creates at most one business order. Reports must include completed throughput, timeouts, pending backlog, and database resource metrics.

Sample numbers are illustrative; adjust them to real usage patterns, business needs, budgets, and infrastructure limits.

## 13. Common Misconceptions

**"40 ms average means every user sees fast responses."** False. A small fraction of requests may take seconds; inspect percentiles and timeouts.

**"1,000 RPS equals 1,000 SQL/s."** False. A single request might skip the database or execute dozens of queries; one transaction can contain many operations.

**"Increasing connection pool size always raises throughput."** Not necessarily. If the DB is saturated, more connections can heighten contention and worsen tail latency.

**"Benchmarking a 100-row table proves readiness for 100 million rows."** False. Dataset size, indexes, key distribution, and caching change behavior significantly.

**"Once throughput is met, latency takes care of itself."** False. Near saturation, throughput can plateau while queues and p99 climb steeply.

**"Weakening durability hits SLOs with no downside."** False. Acceptable data-loss exposure, replicas, and commit confirmations must align with business policy.

**"System-wide p99 equals the average of each host's p99."** False. Combine distributions or histograms properly using supported metrics tooling.

**"Timed-out requests failed so their latency doesn't matter."** False. Timeouts are vital signals of UX degradation, capacity limits, and retry storms.

## 14. Practice Exercises and Self-Check Questions

**Question 1.** A system finishes 6,000 requests in 10 seconds: 5,700 succeed and 300 fail. Offered load is 800 RPS. Compute completed throughput, successful throughput, and explain why the team cannot claim 800 RPS capacity.

**Answer:** Completed throughput is `6,000 / 10 = 600 RPS`; successful throughput is `5,700 / 10 = 570 RPS`. `800 RPS` is offered load, not completion rate. Under sustained load with growing queues, the system has not demonstrated stability at that offered load.

**Question 2.** An API shows p50 = 35 ms and p99 = 1,800 ms at peak, with a 65 ms average. Which metric reveals that some requests are severely slow?

**Answer:** p99 = 1,800 ms indicates roughly 1% of samples fall in the tail near or above 1.8 seconds depending on percentile method; inspect timeouts and latency distributions. The 65 ms mean hides the slow cohort's experience.

**Question 3.** At 900 requests/second with an average end-to-end time of 0.2 seconds in steady state, roughly how many requests are in flight simultaneously?

**Answer:** By Little's Law, `L = 900 × 0.2 = 180` concurrent requests. This does not mean 180 DB connections are needed, since connection hold time is usually only a fraction of request lifetime.

**Question 4.** An API returns "success" as soon as a message is enqueued, while database persistence occurs asynchronously later. Is API response latency sufficient to confirm the durable-persistence SLO?

**Answer:** No. Separate the **request acceptance** SLO from the **durable persistence completion** SLO, measure failures and retries, and clearly define what clients are guaranteed.

**Question 5.** A test achieves low p99 reading only cached entries. Does that conclusion apply to reads right after cache eviction?

**Answer:** No. Cache misses alter query counts and I/O; test with realistic hit/miss ratios and cold-start scenarios if required.

**Hands-on exercise:** Choose a Java order-management feature covering detail reads, order creation, and inventory updates. Write a requirement spec containing normal and peak loads, per-operation p95/p99, commit-inclusive measurement boundaries, test dataset and duration, error rates, retry policy, and correctness checks. Propose metrics across API, JDBC/ORM, connection pool, and database. After running a benchmark, identify which stage drives high p99 and propose one concrete change with a plan to re-measure.

In persistence design, **latency** measures how long one task takes, while **throughput** measures work completed over time. A valuable requirement specifies **operation, measurement boundary, percentiles, load rate, duration, dataset, operating conditions, and correctness guarantees**. When these are measured consistently, Java teams can select data stores, queries, indexes, transactions, and resources based on evidence.
