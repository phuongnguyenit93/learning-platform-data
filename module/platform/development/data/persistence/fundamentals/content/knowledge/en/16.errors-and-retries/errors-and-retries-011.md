# Fault Isolation and Avoiding Load Amplification When Storage Slows Down

When a database responds slowly, Java applications typically hold connections longer, queue more HTTP requests, and experience rising timeouts. If layers automatically retry, a brief slowdown can escalate into a widespread outage: the data store grows even busier handling repeated identical queries. **Fault isolation** limits the blast radius and keeps critical functions operating within real capacity.

This lesson belongs to the **Errors and Retries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, focusing on Java persistence: concurrency control, resource limits, timeouts, retries, unknown commit outcomes, monitoring, and recovery. JDBC examples use PostgreSQL where specific SQLSTATE codes are shown; other DBMSs and libraries may behave differently.

## 1. When Latency Rises, Why Can Load Amplify?

Suppose a service steadily processes **100 requests/second**. A query normally takes **50 ms**, so average in-flight work is roughly:

\[
L = \lambda \times W = 100 \times 0.05 = 5
\]

This is the intuition from **Little's Law** in a stable system: \(L\) is average concurrent work, \(\lambda\) is completion throughput, and \(W\) is average task duration. When duration climbs to **500 ms**, sustaining the same throughput requires around **50 concurrent operations**. The formula is not an exact predictor once a system saturates, drops requests, or becomes unstable.

~~~text
Database slows down
    |
    v
Connections held longer -> fewer idle connections in pool
    |
    v
Requests wait -> time out -> clients and services retry
    |
    v
SQL/connections climb, locks and I/O contend more heavily
    |
    +----------------------------> Database slows down further
~~~

If an instance's pool holds only 12 connections, excess requests wait. When multiple service instances retry simultaneously, total queries and connections can far exceed original business demand.

**Principle:** when a dependency degrades, cap new work sent to it; retry only when both **business-correct** and **within resource budgets**.

## 2. Identifying Failure Modes Correctly

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| Slow queries | Missing indexes, I/O, locks, CPU contention | Analyze query execution plans, cap duration and concurrency |
| Pool acquisition timeout | Exhausted idle connections, leaks, long transactions | Monitor active/idle/pending, shed load, fix root cause |
| Connection failure | DB restart, failover, stale sockets, network issues | Evict broken connections; evaluate safety before retrying |
| Deadlock | Transactions acquiring locks in conflicting orders | Roll back, can retry entire transaction; standardize lock order |
| Serialization failure | Concurrent schedule rejected by DB | Retry entire transaction on fresh data |
| Constraint violation | UNIQUE, CHECK, or FOREIGN KEY | Usually return business error, do not retry verbatim |
| COMMIT timeout/network drop | Response lost though server may have committed | Reconcile idempotency key, never rewrite unconditionally |

In PostgreSQL, **40001** usually indicates serialization failure, **40P01** deadlock, and **08xxx** connection issues. Specifically, **08xxx does not prove COMMIT failed**. Also classify the **phase of failure**: borrowing a connection, executing SQL, or sending COMMIT.

## 3. Which Resources Does Fault Isolation Constrain?

*Fault isolation* prevents a slow workload from consuming all shared resources. Budgets to define include:

1. **Concurrent DB operations:** separate quotas for routine read APIs, critical write APIs, and background reports.
2. **Connection counts:** max pool per instance plus total cluster-wide session budget.
3. **Queues:** maximum queued requests and maximum queue wait times.
4. **Time:** end-to-end deadlines and per-hop timeouts.
5. **Retries:** max attempts, total retry duration, and ratio of extra retries to original requests.
6. **Business impact:** financial mutations require accuracy and idempotency, whereas catalog reads may fall back to stale caches.

No single mechanism replaces the others. **Bulkheads** limit upfront, **deadlines** bound time, **circuit breakers** stop calling after observed errors, and **load shedding** proactively rejects excess work beyond capacity.

## 4. Bulkheads: Stopping Heavy Reports from Starving Orders

Suppose one database serves two workloads: order placement (short, high-priority) and reporting (read-heavy, sometimes slow). If 20 reports occupy an entire 20-connection pool, the order API cannot borrow a connection either.

~~~text
                    Service
                       |
            +----------+----------+
            |                     |
         Orders                Reports
       cap 8 concurrent      cap 3 concurrent
            |                     |
      Quota/pool A           Quota/pool B
            \                     /
             +--- PostgreSQL ----+
~~~

A **bulkhead** is an isolated concurrency limit per workload—such as a Java semaphore or bulkhead feature in a resilience library. When quota is exhausted, new requests fail fast or wait in a tiny bounded queue.

Separate pools isolate **connection borrowing**, yet **do not isolate CPU, I/O, or locks** on the same database. For deeper resource separation, consider dedicated read replicas or separate databases/workloads after verifying consistency needs.

With **N instances** and per-instance limit **K**, total concurrency can reach **N × K**. Never mistake an in-JVM semaphore for a cluster-wide limit.

## 5. Deadlines, Timeouts, and End-to-End Budgets

A **deadline** is the latest timestamp a result is still acceptable. A **timeout** is the budget for one step. Example API with a 1,500 ms deadline:

~~~text
Accept / authenticate          ~100 ms
Borrow connection              max 300 ms
Execute SQL                    max 800 ms
Process result / respond       ~100 ms
Reserve + retries              remaining time
~~~

This budget is illustrative, not a guarantee that steps use all of it or coordinate automatically. If an earlier step takes longer than expected, later steps must budget against **remaining time**.

| Limit | Role | Common Misconception |
|---|---|---|
| HTTP/gRPC deadline | Full request lifecycle and retries | Does not automatically cancel all running SQL |
| Pool connection timeout | Time spent waiting to borrow a connection | Distinct from SQL execution time |
| Connect/login timeout | Time to establish a new session | Distinct from transaction completion time |
| JDBC query timeout | Statement limit per driver | Does not guarantee cutting every socket wait cleanly |
| DB statement/lock timeout | Server-side work/lock-wait limit | May abort transaction or statement depending on DBMS |
| Socket read timeout | Time waiting for network response | Can leave write outcomes ambiguous on the client |

**Client-side timeouts do not prove the database stopped executing the statement.** For pure read `SELECT`s, you can discard old results and rerun if budget remains. For writes or `COMMIT`, follow idempotency policies and business state.

Never **sleep** for backoff while holding a connection or transaction. After a retry-eligible failure, clean up the transaction and close resources first before waiting.

## 6. Connection Pools Are Bounded, Not Infinite Accelerators

Key HikariCP parameters commonly include **maximumPoolSize**, **connectionTimeout**, **validationTimeout**, **maxLifetime**, **keepaliveTime**, and **leakDetectionThreshold**.

Reference Spring Boot/HikariCP example:

~~~properties
spring.datasource.hikari.maximum-pool-size=12
spring.datasource.hikari.connection-timeout=500
spring.datasource.hikari.validation-timeout=250
spring.datasource.hikari.max-lifetime=1500000
~~~

These HikariCP durations are in **milliseconds**. Values illustrate setting bounds; real settings depend on request volume, connection hold times, instance count, DBMS, and network timeouts. Observe minimum values and constraints in your pool version.

If you run **20 instances**, each with a max pool of **30 connections**, the application alone can open **600 sessions** to the DB, excluding jobs, admin tools, and replication. When a DB lacks CPU or I/O, enlarging pools often increases load.

Acquire and return connections via **try-with-resources**. Long transactions, forgotten `ResultSet`/`Connection` closes, or HTTP calls inside transactions can exhaust pools even when the database is healthy.

## 7. Backpressure, Bounded Queues, and Fail Fast

When database capacity drops, you cannot accept every request into unbounded queues and maintain bounded latency.

- **Backpressure:** upstream slows its dispatch rate when downstream cannot keep up.
- **Bounded queue:** a queue with explicit capacity and wait-time limits.
- **Admission control:** accept work only when quota and remaining time allow completion.
- **Load shedding:** reject lower-priority requests or work that can no longer finish on time.

~~~text
Incoming request
   |
   +--> Deadline already expired? ----> Reject/timeout
   |
   +--> Bulkhead quota exhausted? ----> Fail fast
   |
   +--> Quota available? -> Borrow connection within timeout
                                |
                                v
                           Execute SQL
                                |
                                v
                      Close resources + release quota
~~~

If a request has only **200 ms** left while expected pool wait is **800 ms**, letting it run after expiring adds useless load. Returning **503 Service Unavailable** can fit overloaded dependencies; **429 Too Many Requests** fits clients exceeding published quotas. When returning **Retry-After**, ground values carefully to avoid synchronized client retry waves.

Durable queues for background jobs also need capacity limits, retention, deduplication policies, and worker throttling. Never use an unbounded in-RAM queue to absorb work when the DB slows down.

## 8. Circuit Breakers: Giving Dependencies Room to Recover

A **circuit breaker** observes errors/slowness and temporarily rejects calls when a dependency stops responding properly.

~~~mermaid
flowchart LR
    A["CLOSED: normal calls"] -->|"Errors/latency exceed threshold"| B["OPEN: fail fast"]
    B -->|"Wait interval elapsed"| C["HALF-OPEN: limited probe calls"]
    C -->|"Healthy results"| A
    C -->|"Still unhealthy"| B
~~~

- **Closed:** admits requests and collects outcome stats.
- **Open:** fails fast, reducing load on the impaired DB.
- **Half-open:** lets a small sample through to check whether the DB recovered.

Breakers do not fix slow queries, missing indexes, or insufficient connections. Configure **measurement windows**, minimum sample counts, which errors/latencies count, open duration, and half-open probe counts sensibly.

Never count business errors like **UNIQUE violations** as signals of a broken database. Contention serialization errors also differ from network outages. Pair breakers with **bulkheads**: bulkheads stop overload upfront, while breakers react to observed failures/slowdowns.

## 9. How Retries Accidentally Multiply Query Load

If **HTTP client**, **application service**, and **repository** each allow up to **3 attempts** (including initial attempt), one original request can generate up to:

\[
3 \times 3 \times 3 = 27
\]

low-level attempts, excluding internal driver or proxy retries. When a database is slow, 27 attempts only make everything slower.

A retry policy must define clearly:

1. **Single retry owner or shared budget:** prevent layers from multiplying attempts.
2. **Error allowlist:** retry only errors that are recoverable and business-safe.
3. **Max attempts:** e.g., at most 3 tries including the initial one.
4. **Overall deadline:** never start a new attempt without useful time left.
5. **Backoff + jitter:** dampen synchronized retry waves.
6. **Retry budget:** cap total extra attempts per window or token bucket so retries do not starve new requests.
7. **Respect overload signals:** if bulkheads are full or circuit breakers are open, generally reject rather than retrying at that same layer.

Illustrative backoff example:

~~~text
Attempt 1: execute immediately
If transient error and budget remains: random 0..50 ms
Attempt 2: open fresh transaction / rerun appropriate work
If still failing and budget remains: random 0..100 ms
Attempt 3: final try; if failed, return contextual error
~~~

**Backoff must execute outside transactions**, after closing the prior attempt's connection, statement, and result set. Retry budgets must align with actual data store capacity; no fixed ratio fits every application.

### 9.1. When Is Retrying Allowed?

| Workload | Handling |
|---|---|
| Pure read SELECT, no partial result streamed to client yet | Can rerun query on fresh connection within deadline |
| Transaction rejected by DB with **40001** | Retry **entire transaction**, including reads and decisions |
| Confirmed deadlock (**40P01**) | Can retry entire transaction; also fix lock ordering |
| Query slow due to overloaded DB | Prioritize concurrency limits, load shedding, and query tuning |
| Deterministic CHECK/UNIQUE violation | Usually return business error |
| INSERT/UPDATE or COMMIT with unknown outcome | Reconcile idempotency key before deciding to re-execute |

A SELECT calling a side-effecting stored function or an API that already streamed partial data cannot be treated as a trivially retryable pure read.

## 10. Java JDBC: Limiting Concurrent Queries With a Semaphore

Suppose table **customers** has **id BIGINT PRIMARY KEY** and **name**. The Java 17 snippet below uses a **Semaphore** to allow at most eight concurrent customer reads per instance. The ninth attempt is rejected before borrowing a connection.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.concurrent.Semaphore;
import javax.sql.DataSource;

public final class CustomerReadGateway {
    private final DataSource dataSource;
    private final Semaphore permits = new Semaphore(8);

    public CustomerReadGateway(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<CustomerView> findById(long customerId)
            throws SQLException {
        if (customerId <= 0) {
            throw new IllegalArgumentException("customerId must be positive");
        }
        if (!permits.tryAcquire()) {
            throw new DatabaseBusyException(
                    "Customer query quota exhausted");
        }

        try {
            String sql = "SELECT id, name FROM customers WHERE id = ?";
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement stmt =
                         connection.prepareStatement(sql)) {
                stmt.setLong(1, customerId);
                stmt.setQueryTimeout(1); // seconds; driver-dependent behavior

                try (ResultSet rows = stmt.executeQuery()) {
                    if (!rows.next()) {
                        return Optional.empty();
                    }
                    return Optional.of(new CustomerView(
                            rows.getLong("id"), rows.getString("name")));
                }
            }
        } finally {
            // JDBC closed or threw before releasing the permit.
            permits.release();
        }
    }

    public record CustomerView(long id, String name) {}

    public static final class DatabaseBusyException
            extends RuntimeException {
        public DatabaseBusyException(String message) {
            super(message);
        }
    }
}
~~~

Points to understand:

- **tryAcquire()** avoids long waits and fails fast when quota is exhausted.
- Connection, PreparedStatement, and ResultSet close inside try-with-resources; **finally** always releases the permit.
- **PreparedStatement** binds parameters safely without concatenating user data into SQL.
- **setQueryTimeout(1)** does not replace pool timeouts, socket timeouts, or HTTP deadlines.
- The eight-permit cap applies **within one JVM**. Ten instances can still issue up to 80 concurrent reads in this group, plus other workloads.
- If sharing one pool for reads and writes, a semaphore alone does not reserve fixed DB slots for writes; design quotas and pools together.

The gateway illustrates **one attempt**. Any retry loop should sit in the layer owning the retry policy, with error classification, deadlines, and overall budgets. **DatabaseBusyException** from a full bulkhead should usually map to an overload error promptly rather than triggering immediate retries that worsen congestion.

## 11. SQL Errors and Business Errors Need Different Handling Boundaries

A persistence adapter can normalize errors into application-defined categories:

| Application Group | Meaning | Upper Layer Handling |
|---|---|---|
| **DEPENDENCY_OVERLOADED** | Bulkhead/pool budget exhausted | Return transient error or degrade |
| **DEPENDENCY_UNAVAILABLE** | Connection/database unavailable | Circuit breaker, bounded wait for recovery |
| **TRANSACTION_CONFLICT** | DBMS aborted transaction and may be retryable | Retry entire transaction if safe |
| **BUSINESS_CONSTRAINT** | Invalid business data/constraint | Return appropriate 4xx, do not retry blindly |
| **UNKNOWN_COMMIT_OUTCOME** | Unsure whether write transaction committed | Reconcile operation ID |

Group names are **illustrative conventions**, not standard SQLSTATE codes. Mapping must examine SQLSTATE, vendor codes, transaction type, and **failure stage**. Never catch all **SQLException**s and treat them as retryable.

An API hitting client quota limits typically returns **429**. When a dependency is temporarily overloaded, **503** may fit. **504** usually indicates a gateway/proxy timing out waiting on upstream; exact status codes depend on system contracts. For unknown COMMIT, never return "transaction failed" without evidence; provide the **operation_id** for reconciliation.

## 12. Unknown COMMIT: Never Retry Writes Unconditionally

Suppose Java transfers 100,000 VND between two accounts in one transaction:

~~~text
BEGIN
UPDATE accounts SET balance = balance - 100000 WHERE id = A;
UPDATE accounts SET balance = balance + 100000 WHERE id = B;
INSERT INTO transfers(operation_id, ...) VALUES ('PAY-001', ...);
COMMIT
~~~

The database may have **committed**, and then the connection dropped before Java received the response. If the client sees a timeout and resends with a **new operation_id**, the user can be debited twice.

Safe handling requires:

1. **Stable operation_id/idempotency key** for the same business action.
2. **UNIQUE** constraint and saving `operation_id` **in the same transaction** as data mutations.
3. After an unknown COMMIT error, reconcile against an authoritative source, checking outcome and matching data.
4. If `operation_id` exists with matching data, return the prior result; if data differs, report conflict.
5. If no row appears yet while the old transaction might still be running or a replica lags, do not immediately assume non-commit; use proper synchronization/reconciliation protocols.

**Rollback after a connection error cannot undo an already-completed COMMIT.** Re-running an entire transaction applies only when the DBMS confirms the prior attempt aborted (e.g., serialization failure) and the workflow is idempotent.

Sending emails, calling payment gateways, or publishing messages inside a retryable attempt creates duplicate side effects. Use a **transactional outbox**: persist the intent to send inside the same transaction, let a post-commit worker dispatch, and keep receivers idempotent.

## 13. Graceful Degradation and Avoiding Cache Stampedes

When the database is slow, certain **read** features can degrade while respecting data contracts:

| Feature | How to Degrade | Limit to Disclose |
|---|---|---|
| Product catalog | Return valid cache or controlled stale data | Maximum allowed staleness |
| Analytics dashboard | Return latest snapshot | Display data timestamp |
| Background report | Defer via bounded durable queue | Report "processing" only, never completed |
| Balance check for transfers | Never use stale cache to authorize writes | Require authoritative source and transaction |
| Order creation | Controlled rejection or async acceptance if protocol supports | Never claim order created before commit |

**Fallbacks must never fabricate successful data.** Returning an empty list instead of a DB timeout error can trick the app into thinking no records exist and making wrong decisions.

Caches can also cause a **cache stampede**: when many keys expire together, thousands of requests hit the DB at once. Combine jittered TTLs, per-key single-flight, bounded refresh concurrency, and stale-while-revalidate when contracts allow.

## 14. Observability to Detect Load Amplification Early

Metrics to track go beyond HTTP 5xx counts:

| Suggested Metric | Signal |
|---|---|
| **db_query_duration_p95/p99** | Rising query tail latency |
| **db_pool_active / idle / pending** | Pool nearing exhaustion and growing wait queue |
| **db_pool_acquire_duration** | Rising connection acquisition times |
| **bulkhead_rejected_total** | Early rejections |
| **circuit_breaker_state** | Breaker open/half-open/closed |
| **db_retry_attempts_total** | SQL attempts, including retries |
| **db_retry_exhausted_total** | Requests exhausting retry budget |
| **db_timeout_total{stage}** | Breakdown by pool, query, lock, socket, request |
| **transaction_duration** | Transactions holding connections/locks too long |
| **commit_outcome_unknown_total** | Operations requiring reconciliation |

These are **suggested metric names**, not universal library defaults. Never put per-customer IDs or SQL containing sensitive parameters into metric labels, as that creates high cardinality and leaks data.

PostgreSQL provides helpful diagnostic queries:

~~~sql
SELECT state, COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state;

SELECT pid, state,
       now() - xact_start AS transaction_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;

SELECT datname, xact_commit, xact_rollback, deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

**xact_rollback** does not count only serialization failures. To measure retry storms accurately, record SQLSTATEs and retry counts in the application. Visibility of sessions and statistic granularity depend on PostgreSQL privileges and version.

### During Incident Investigation

Check which rose first: query p99, lock waits, I/O, pool pending, or retry attempts. Check whether background jobs, long reports, or connection leaks are monopolizing the pool. Simply raising timeouts and `maximumPoolSize` without finding the bottleneck can make **more requests wait longer** before failing anyway.

## 15. Testing Degraded Scenarios

Run these scenarios in **isolated staging with synthetic data** under representative load:

1. Increase SQL latency from 50 ms to 500 ms; verify in-flight work and queue lengths remain bounded.
2. Run heavy reports alongside write APIs; verify reports cannot starve priority functionality.
3. Have the database temporarily refuse new connections; verify breakers/load shedding prevent connection storms on recovery.
4. Trigger contention producing 40001/40P01; verify bounded **full-transaction** retries with backoff only.
5. Simulate lost COMMIT responses in test; verify `operation_id` prevents duplicate business writes.
6. Expire many cache keys together; verify no stampede spikes DB requests.
7. Hold connections open under controlled conditions; verify pool acquire timeouts, metrics, and fast rejection.

**Pass criteria:** no business invariant broken, no unbounded queues, retries within budget, p95/p99 latency and rejections observable, and service recovers once the DB normalizes. Do not force every request to succeed if doing so crashes the system.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying every SQLException | Loops business errors and amplifies load | Classify by DBMS, business semantics, and failure stage |
| Multiple independent retry layers | Attempts multiply exponentially | Single retry owner / shared budget |
| Increasing pool size unboundedly | Adds DB sessions and contention | Size against total cluster-wide DB workload |
| Unbounded queues | Memory/threads pinned, expired requests pile up | Bounded queues and load shedding |
| Sleeping inside transactions | Holds connections/locks needlessly | Clean up connections before backoff |
| Only increasing timeouts | Requests wait longer, pools exhaust faster | Diagnose bottlenecks and set deadlines |
| Counting UNIQUE violations in circuit breakers | Falsely trips when DB is healthy | Choose signals genuinely reflecting dependency health |
| Treating per-instance semaphore as global quota | Aggregate load still exceeds DB capacity | Account for instance count and all workloads |
| Using stale cache for transfer decisions | Breaks correctness | Use transactions/authoritative sources |
| Retrying after COMMIT timeout | Can execute business logic twice | Idempotency and reconciliation |
| Not measuring retry attempts | Hides doubled load | Track attempts/request and retry budgets |

## 17. Self-Check Exercises

**Exercise 1.** An API receives a steady 80 requests/second while average duration increases from 0.05 s to 0.4 s. Roughly how does in-flight concurrency change?

*Hint:* from about \(80 \times 0.05 = 4\) to \(80 \times 0.4 = 32\), assuming system stability.

**Exercise 2.** Three layers each retry up to three attempts. How many calls can one request generate at the bottom layer?

*Hint:* \(3^3=27\). Designate one retry owner and overall budget.

**Exercise 3.** A pool has 20 connections and 20 long reports consume all of them. The payment API cannot borrow a connection. Name two isolation strategies.

*Hint:* separate bulkheads/quotas for reports and separate pools/workloads within a sane total DB session budget; also optimize and timeout reports.

**Exercise 4.** A circuit breaker opens because the app receives many UNIQUE errors from duplicate inputs. Is this reasonable?

*Hint:* no, business constraint violations should not be treated as proof of DB failure.

**Exercise 5.** SQLSTATE 40001 occurs at COMMIT. Can you retry only the final INSERT?

*Hint:* you must retry from the start of the transaction, including the reads and checks behind the decision.

**Exercise 6.** Network drops after sending transfer COMMIT. The client plans to retry with a new `operation_id`. What is the issue?

*Hint:* the old commit may have succeeded; reconcile using the original `operation_id`.

**Exercise 7.** You have a two-minute-stale product catalog cache and a two-minute-stale balance cache. Which can be used to shed load?

*Hint:* catalog if the contract permits stale reads; never use stale balances to authorize funds transfers.

**Exercise 8.** HTTP 200 stays near 100%, yet attempts/request rose to 2.5 and p99 jumped sharply. Can the system be considered healthy?

*Hint:* no; this signals load amplification and resources nearing limits—find the root cause and curb retries.

## 18. Remember and Apply

When a data store slows down, **throttle new work**, keep queues bounded, and protect resources with **bulkheads, deadlines, load shedding, and circuit breakers**. Retries help genuinely transient failures, yet require **budgets, backoff, jitter, and one clear retry boundary**. Even requests that eventually succeed can multiply load if lower layers execute SQL repeatedly.

In the Java persistence layer, close resources properly, keep transactions short, and classify errors by DBMS. For aborted transactions, retry the **entire business unit** when safe; for unknown COMMIT outcomes, **reconcile the idempotency key** before deciding to re-run. Use caches or stale results only when data contracts allow.

A system that sheds unfinishable work early and throttles itself when the DB weakens recovers far more steadily than one that accepts everything and retries relentlessly.
