# Monitoring Data Operation Latency, Errors, and Throughput

A Java application may report that an SQL query took only 8 ms, yet the user still waits 2 seconds to create an order. The request may have waited 1.5 seconds for the connection pool, another transaction may have been holding a lock, or a commit error may have occurred after the repository method returned. If you only log slow SQL statements, the operations team may optimize the wrong layer, while the actual cause is connection exhaustion, deadlock, a sudden load spike, or replica lag.

**Persistence observability** is the ability to understand *what happened, where, when, and with what impact* through **metrics, logs, and traces** alongside controlled business context. The three core pillars are:

- **Latency:** how long each operation takes, including which waiting and processing phases occur.
- **Errors:** how many operations fail, what types of failures occur, whether they are retried, and whether the commit outcome is known with certainty.
- **Throughput:** how many operations arrive, are accepted, complete, and commit per unit of time.

This lesson belongs to the **Observability and Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers durable storage from data models, schemas, queries, and indexes to transactions, isolation, and concurrency control; as well as designing persistence boundaries for Java, handling connection errors, schema evolution, security, backups, and performance. The focus here is on **defining and accurately measuring operational signals**, analyzing incidents with evidence, establishing SLOs/alerts, and avoiding sensitive data leaks in telemetry.

Examples use Java 17+, Spring Boot/Micrometer, conceptual OpenTelemetry, and PostgreSQL. Metric names, configuration, and the availability of PostgreSQL views depend on version, dependencies, and deployment setup. Thresholds in this lesson are **illustrative values** and must be calibrated against system requirements and actual workload.

## 1. Choose the Unit of Work Before Drawing Charts

A system can have several distinct units of work:

| Unit | When is one occurrence counted? | Used to answer |
|---|---|---|
| **HTTP request** | The API receives and finishes a request | How do users experience latency/errors? |
| **Use-case / business operation** | An operation such as `checkout` completes or fails | Did the business operation succeed, get rejected, or remain unknown? |
| **Database transaction** | A transaction starts, commits, or rolls back | What is the cost and completion breakdown of transactions? |
| **SQL statement/query attempt** | A specific SQL execution call is made | Which queries are slow, failing, or running too frequently? |
| **Connection acquisition** | Borrowing a connection from the pool | Are requests waiting for a connection before sending SQL? |
| **Background job / batch** | A read/write batch or a job execution | What are the throughput, backlog, progress, and recoverability? |

**Do not treat these denominators as interchangeable.** One HTTP request can execute 12 SQL statements inside a single transaction; one batch can write 1,000 rows in a single statement; a business operation retried three times can generate three SQL attempts but only one business outcome. Calculating SQL error rate over total requests, or using database TPS as orders per second, produces misleading charts.

In operations, maintain two complementary perspectives: the **user perspective** (request/use-case SLIs) and the **dependency perspective** (pool, database, statement, lock, replication). Both must use stable definitions across releases.

### 1.1. RED Combined with Saturation Signals

The **RED** model is commonly used for services: **Rate**, **Errors**, and **Duration**. For databases, add the **USE** perspective for resources: **Utilization**, **Saturation**, and **Errors**. When p99 increases, knowing whether CPU/I/O is saturated or the connection pool has waiting threads matters far more than simply seeing "API is slow".

```mermaid
flowchart LR
    R[Request / use case] --> A[Acquire connection]
    A --> Q[Execute SQL]
    Q --> T[Transaction / COMMIT]
    T --> O[Response / event]
    A -.-> M1[Pool pending + acquire latency]
    Q -.-> M2[SQL duration + DB wait / locks]
    T -.-> M3[Commit outcome + rollback / retry]
    R -.-> M4[End-to-end latency + errors + rate]
```

The diagram illustrates logical measurement points. A single transaction may contain multiple SQL statements and multiple data fetches; **their timelines can overlap or nest**, so do not mechanically sum every timer into total request duration.

## 2. Define Latency and Measure the Right Boundaries

For a typical synchronous request, time components can be broken down as follows:

```text
Client request
  ├── Waiting on thread / queue / admission control
  ├── Running business validation
  ├── Waiting for connection in HikariCP
  ├── Sending SQL, waiting on network + database execute/lock/I/O
  ├── Reading ResultSet, mapping objects or entities
  ├── Flush/COMMIT/ROLLBACK if transactional
  └── Returning response
```

An approximate formula, when phases are **sequential and non-overlapping**, is:

\[
T_{\mathrm{request}} = T_{\mathrm{queue}} + T_{\mathrm{app}} +
T_{\mathrm{acquire}} + T_{\mathrm{db}} + T_{\mathrm{commit}} +
T_{\mathrm{response}}
\]

When there are async steps, parallel fan-out, retries, nested transactions, or ORM-generated SQL at `flush`, intervals can overlap or happen after the measured call. In such cases, **distributed tracing and span timelines** are usually more reliable than adding timers across layers.

### 2.1. Timers to Distinguish

| Timer | Start → end | Common measurement pitfalls |
|---|---|---|
| Request/use-case latency | Request received → result returned at a defined boundary | Measuring only the controller body and omitting serialization/commit |
| Pool acquisition latency | `getConnection` called → connection borrowed or timed out | Not query execution latency |
| Connection hold time | Pool lends connection → connection returned | Includes mapping, lock wait, or non-DB work unintentionally holding the connection |
| SQL attempt duration | Statement execution begins → driver returns result/error per instrumentation scope | May include network/fetch or omit full result set consumption depending on instrumentation |
| Transaction duration | Transaction begins → commit/rollback completes | Putting `@Timed` on the target method may **exclude** the proxy's commit phase |
| Lock wait | Waiting for lock → lock granted or timed out | DB views may only show a state snapshot, not historical latency |
| End-to-end data freshness | Data committed at source → readable/consumable at destination | Does not equal SQL or HTTP request latency |

For example, an API has a p95 of 400 ms while SQL statement p95 is only 25 ms. This **does not prove the DB is uninvolved**: requests may be waiting on the pool, the ORM may be loading too many records after the query, transactions may be waiting on commit, or an N+1 pattern may be running many individually fast queries.

### 2.2. p50, p95, p99, and Tail Latency

**p95 = 200 ms** means roughly 95% of observations fall at or below 200 ms according to the measurement system's quantile estimation; it does **not** mean every request stays under 200 ms. When p50 is low but p99 is high, a small subset of users can hit timeouts even while average charts look healthy.

| Statistic | Useful for | Limitations |
|---|---|---|
| Mean / average | Total time consumption and general comparison | Skewed by a few very slow outliers; hides distribution |
| Median / p50 | Typical user experience | Says little about tail latency |
| p95 / p99 | Detecting the tail affecting SLOs | Requires sufficient samples, proper buckets/algorithm, and an appropriate window |
| Max | Finding extreme slow events to investigate | Sensitive to single outliers and window resets |
| Histogram buckets | Computing quantiles across multiple instances and windows | Accuracy is bounded by configured bucket boundaries |

**Do not average per-pod p95 values to get a cluster-wide p95.** Percentiles are not linearly additive. With Prometheus, collect **histogram buckets** with matching metric/bucket definitions and aggregate using `sum by (le, ...)` before calling `histogram_quantile`; client-side percentiles cannot be aggregated accurately by simple averaging.

## 3. Define Errors by Business and Technical Nature

Not every unsuccessful outcome is an infrastructure failure. An order API rejecting a request due to insufficient stock is a **valid business outcome** if designed and returned properly. In contrast, connection acquisition timeouts, deadlocks, or DB authentication errors are technical errors. Separate them so "invalid user request" is not conflated with "persistence is broken".

| Outcome category | Example | How to observe |
|---|---|---|
| `success` | Transaction commits and returns `orderId` | Successful business operation; track latency and throughput |
| `business_rejected` | Insufficient inventory, record not found, expected rule violation | Separate counter; do not automatically treat as DB outage |
| `technical_error` | Connection timeout, disk I/O, driver/DB error | Technical error rate, dependency type, and stable SQLSTATE |
| `retryable_failure` | Deadlock/serialization failure eligible for retry | Attempt count, recovery rate after retry, retry budget |
| `commit_unknown` | Connection lost during `COMMIT`, caller does not know if DB committed | Reconciliation channel keyed by operation ID; do not equate with rollback |
| `cancelled` / `timed_out` | Request cancelled, deadline expired | Record which phase failed and whether a transaction or DB side effect may persist |

**Error counting depends on the defined SLI**: if an API SLO measures the rate of returning correct business outcomes, a `409` for out-of-stock can be a valid response, whereas HTTP 5xx, unknown commit outcomes, or overload rejections count against the SLI. Do not unconditionally put all HTTP 4xx in the technical-error numerator, and do not discard all timeouts as user errors.

### 3.1. SQLSTATE Classifies Errors More Stably Than Exception Strings

PostgreSQL reports errors using a five-character **SQLSTATE**. In Java/JDBC, you can usually extract it via `SQLException.getSQLState()` from the cause chain; Spring provides the `DataAccessException` hierarchy, though **not every Spring exception preserves SQLSTATE at the same cause depth**. Never parse English exception message strings for retry logic.

| SQLSTATE / class | Typical meaning | Recommended action |
|---|---|---|
| `40001` | `serialization_failure` | Can retry the **entire transaction** with backoff/jitter if business logic is idempotent |
| `40P01` | `deadlock_detected` | Bounded retry and investigate lock ordering/hotspots |
| `23505` | `unique_violation` | Verify business duplicate/idempotency; do not retry blindly |
| `23503` | `foreign_key_violation` | Check data integrity, relationships, and write ordering |
| `57014` | `query_canceled` | Identify cause: timeout, manual cancel, or DB policy |
| `53300` | `too_many_connections` | Check DB connection budget, pool/autoscaling, and admission control |
| Class `08` | Connection exception | Check infrastructure; if failure occurs during commit, **outcome may be unknown** |
| `25P02` | Current transaction is aborted | Roll back the failed transaction; do not continue sending SQL as normal |

An SQLSTATE can be a **symptom**, insufficient on its own to prove root cause. For example, `57014` may come from `statement_timeout` or an operator canceling the query; you also need timeout settings, traces, and event logs. Also track `retry_exhausted` and `recovered_after_retry` instead of counting per-attempt exceptions and assuming user failure rate is just as high.

### 3.2. Unknown Commit Outcome Requires Dedicated Tracking

When the network drops during `COMMIT`, the application may receive an exception even though the DB either committed or did not. Counting this incident simply as `rollback` and retrying with a brand-new ID can create duplicate records or double payments. For critical operations, use a **stable operation ID, unique constraints, authoritative source lookup, and a reconciliation workflow** before deciding whether a retry is safe.

The `commit_unknown` metric should trigger alerts if the reconciliation backlog grows. Never run a single `SELECT` against a lagging read replica to conclude a commit did not happen. Measure **time to reconciliation completion** as well, since customers may receive a pending status rather than an immediate error at disconnect time.

## 4. Throughput: Measuring Arrival Rate and Completion Rate

**Throughput** is typically expressed as requests/s, operations/s, transactions/s, queries/s, or rows/s. Any unit is valid if interpreted accurately. However, distinguish:

- **Offered rate:** requests **arriving** during an interval, including those waiting, rejected, or timing out.
- **Accepted rate:** requests admitted for processing after admission control.
- **Completed rate:** requests finishing (may include successes and failures); if counting only successes, state so explicitly.
- **Committed transaction rate:** transactions confirmed committed; not identical by default to successful HTTP requests.
- **Write volume:** rows/s, bytes/s, and WAL bytes/s; two transactions can generate vastly different amounts of work.

The rate of a monotonically increasing counter is estimated from its delta over time:

\[
\operatorname{rate}\approx\frac{\operatorname{counter}(t_2)-\operatorname{counter}(t_1)}{t_2-t_1}
\]

Suppose counter `orders_completed_total` rises from 120,000 to 129,000 in 60 seconds; the average rate is **150 completed orders/s** over that interval. If another 3,000 orders are waiting in queue, you cannot conclude from 150 alone that the system is keeping up with all incoming load.

### 4.1. Queues and Backpressure When Throughput Falls Behind

```text
Incoming requests:       800 operations/s
Completed:               650 operations/s
Queue growth (approx.):  150 operations/s

If sustained for 120 seconds with no rejection mechanism:
Backlog grows by ~18,000 operations.
```

In systems with retries, drops, cancellations, batching, and multiple queues, measure each stream separately so totals are not misadded; for a simple queue, **inflow − outflow** signals backlog buildup risk. If queues grow continuously, latency will eventually rise even if individual SQL latency has not changed.

### 4.2. Little's Law and Concurrent In-Flight Work

In a stable system, with a consistent definition of work:

\[
L=\lambda W
\]

Where `L` is the average number of items in the system, `λ` is the average throughput, and `W` is the average time each item spends within that same boundary. If 200 DB transactions/s hold a connection for an average of 50 ms (`0.05` seconds), roughly `200 × 0.05 = 10` connections are borrowed on average. **Do not derive optimal pool size directly from this average**, because bursts, p99 duration, and contention may require more concurrency—while over-sizing the pool can saturate the DB.

An effective dashboard places **rate alongside latency, errors, and saturation**. When throughput stays flat while pool pending and p99 rise, the system may be approaching a limit. When throughput drops while errors and offered load rise, it likely indicates admission control or backend saturation rather than a natural dip in demand.

## 5. Establishing SLIs, SLOs, and Error Budgets for Persistence

An **SLI (Service Level Indicator)** is a clearly defined measurement of desired behavior; an **SLO (Service Level Objective)** is the target over a time window. You can set SLOs for both business APIs and DB dependencies, but never replace a user-facing SLO with a CPU dashboard.

| Illustrative SLI | Calculation / definition | Interpretation caveat |
|---|---|---|
| Valid business completion rate | Valid operations completed accurately / total valid operations per contract | Invalid requests must be excluded consistently per policy |
| Write availability | Valid writes confirmed successful / valid writes requested | Unknown commit outcomes must have reconciliation rules |
| `create_order` p95 latency | p95 across operation attempts at the chosen boundary | Does not equal p95 per SQL statement |
| DB acquisition latency | p95/p99 wait time to borrow a connection | Does not reflect full transaction duration |
| Replica data freshness | Delay from source commit to data applied/readable on replica | Must be measured with reliable log/version markers, not just system idle time |
| Batch completion lag | Age of oldest unprocessed item or backlog age | High throughput does not guarantee backlog is shrinking |

For example, an SLO requires **99.9%** of valid write operations to succeed over a 30-day window. With **1,000,000** operations in the agreed denominator, the illustrative error budget is:

\[
(1-0.999)\times 1{,}000{,}000=1{,}000\ \text{failed targets allowed}
\]

**Do not convert 99.9% request success into "the database is allowed 43.2 minutes of downtime" when workloads vary and traffic is uneven**; request-based ratios and time-based ratios use different denominators. Latency SLOs must also specify whether timeouts, cancellations, and exceptions without normal timer results count in the numerator or denominator.

### 5.1. SLIs at Different Boundaries Can Yield Different Conclusions

Suppose an order-creation request retries up to two times. The first attempt hits a deadlock and rolls back; the second attempt commits within the deadline. Then:

- **SQL attempt error rate** records one deadlock out of two attempts.
- **Business operation success rate** records **one successful operation** if the caller receives a valid confirmation.
- **Business latency** includes the first attempt, backoff, and second attempt; it may exceed the SLO even though the final outcome succeeded.

Do not discard retry metrics just because the API succeeded; rising retries can provide early warning of lock contention. Conversely, do not add retry exceptions into user-facing failures and trigger false alarms.

## 6. Collecting Metrics from Java with Micrometer

In Spring Boot, **Micrometer** is commonly used to manage meters/registries and export metrics to a monitoring system (such as Prometheus via Actuator when dependencies and endpoints are configured). Metric and label names must be **stable, bounded in cardinality, and tied to operation types**, not per-user IDs or parameterized SQL strings.

### 6.1. Instrument Timers Outside the Transaction Proxy

In this simplified example, `OrderWorkflow` calls bean `TransactionalOrderWriter` **through a Spring proxy**, so when the write method starts a new transaction, the outer call completes only after the transaction interceptor commits or rolls back:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderWorkflow {
    private final TransactionalOrderWriter writer;
    private final MeterRegistry registry;

    public OrderWorkflow(TransactionalOrderWriter writer, MeterRegistry registry) {
        this.writer = writer;
        this.registry = registry;
    }

    // Do not annotate with @Transactional here: measure outside the writer's transaction proxy.
    public void createOrder(long orderId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            writer.persist(orderId); // Commits/rolls back before proxy returns.
        } catch (RuntimeException | Error failure) {
            outcome = "failure";
            throw failure;
        } finally {
            sample.stop(Timer.builder("persistence.workflow.duration")
                    .description("End-to-end DB write workflow duration")
                    .tag("operation", "create_order")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalOrderWriter {
    private final JdbcTemplate jdbc;

    public TransactionalOrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void persist(long orderId) {
        jdbc.update("INSERT INTO orders(id, status) VALUES (?, 'PENDING')", orderId);
    }
}
```

These snippets represent **two separate Java files** in the project package, with an illustrative table `orders(id BIGINT PRIMARY KEY, status TEXT NOT NULL)`. Ensure the transaction manager is wired to the right `DataSource` and calls to `TransactionalOrderWriter` actually pass through the Spring bean/proxy. If an outer caller **already opened a broader transaction**, `persist` may join it; `OrderWorkflow`'s timer will **not** include the outer commit. Thus the metric is named **workflow duration**, without claiming it always measures full physical transaction duration.

The `catch (RuntimeException | Error)` block only records a coarse `failure` outcome; production code should distinguish `business_rejected`, `technical_error`, and `commit_unknown` at a boundary with sufficient context. If the method returns an intermediate status `PENDING_RECONCILIATION` rather than throwing an exception, this timer counts normal return as code-level `success`, while the business SLI must inspect the final state; do not treat `outcome="success"` as proof a payment completed.

**Why measure from the outside?** With standard proxy-based `@Transactional`, the target method body may return before the DB finishes committing. `@Timed` or a timer placed **inside** the method body can miss unique/deferred constraint failures at flush/commit and omit commit time. To measure true transaction boundaries, place instrumentation outside the transaction interceptor or use transaction instrumentation with an explicit contract, and verify AOP advice ordering in the real application.

### 6.2. Timers Already Include Count; Avoid Accidental Double Counting

In Micrometer, a `Timer` normally records **count** (`count`) and total time (`totalTime`) along with a distribution when configured. If you also increment a separate `Counter` for the same "operation attempts" concept, document the definition so the two series are not mistaken for separate workloads. Dedicated counters are useful for **durationless events**, such as retry scheduled, reconciliation pending, or queue rejected, using low-cardinality tags.

Avoid tags like `order_id`, `customer_id`, email, full SQL text, URLs containing tokens, or exception messages. A metric with millions of tag values causes **cardinality explosion**, increasing memory, storage, and query cost; detailed identifying context belongs in protected logs and traces rather than metric series.

## 7. Prometheus: Expressing Rate, Error Ratio, and p95 Correctly

When Micrometer exports a timer through a Prometheus-compatible registry, the illustrative `persistence.workflow.duration` metric may be normalized into series such as `persistence_workflow_duration_seconds_count`, `_sum`, and `_bucket` **if histograms are enabled**. Actual names depend on Micrometer version, naming conventions, and exporter settings; inspect `/actuator/prometheus` in a test environment before writing dashboards.

Example **PromQL queries for classic histograms** on the illustrative metric:

```promql
# Completed operations per second, summed across instances.
sum(rate(persistence_workflow_duration_seconds_count{
  operation="create_order"
}[5m]))

# Failure ratio within the same workflow boundary.
sum(rate(persistence_workflow_duration_seconds_count{
  operation="create_order", outcome="failure"
}[5m]))
/
sum(rate(persistence_workflow_duration_seconds_count{
  operation="create_order"
}[5m]))

# p95 workflow latency from classic histogram buckets.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(persistence_workflow_duration_seconds_bucket{
      operation="create_order"
    }[5m])
  )
)
```

Notes:

1. `#` comments are valid when presenting each PromQL expression individually; when building a real panel, **place each query into its own panel/series**, rather than pasting all three expressions sequentially as a single query.
2. `histogram_quantile` on classic histograms must preserve the `le` bucket label when aggregating. For **native histograms** or other backends, syntax may differ.
3. p95 is a **bucket-based estimate**, so choose buckets fine enough around the SLO. Without histograms enabled, `_bucket` series will not exist.
4. If the error-ratio denominator is 0 because there is **no traffic**, an undefined ratio does not mean "100% healthy". Dashboards should show `no data` and consider a separate liveness metric.
5. If instances use differing label or bucket definitions, aggregated charts can be wrong. Govern metric contracts just like API schemas.

### 7.1. Rates and Percentiles Require Appropriate Windows

A window that is too short, such as 10 seconds with only a few requests, makes p99 statistically meaningless and triggers false alerts. A window that is too long can mask newly emerging incidents. Typically combine a **short window for fast detection** and a **long window for sustained confirmation**, paired with minimum traffic thresholds and separation of critical operations.

**Remember that counters reset** on process restarts. Prometheus `rate()` handles counter resets according to its model; never manually compute `(new - old)/delta` and conclude negative throughput when a counter resets. Track process uptime/restart metrics to explain data discontinuities.

## 8. Observing Connection Pools and Timeouts in Java

HikariCP typically exposes metrics such as active/idle/pending connections, connection acquire time, and connection usage time when integrated with Micrometer. Exact series names depend on version and binder configuration; in Spring Boot/Actuator, verify the binder is enabled and real metrics are present.

| Measurement | Signal to watch | Do not jump to conclusions |
|---|---|---|
| Active connections | Continuously near max pool | Does not mean DB CPU is maxed; may be waiting on locks/network |
| Idle connections | Frequently 0 while pending rises | Does not automatically prove pool size should increase if DB is saturated |
| Pending threads / acquire queue | Callers waiting for connections, timeouts rising | Must examine transaction hold time and instance count |
| Acquire p95/p99 | Pool is a major share of request latency | Not SQL latency; do not confuse with commit time |
| Connection usage/hold duration | Connections held too long, e.g., N+1, unclosed streams, or HTTP calls in transactions | Must inspect thread/transaction context, not just pool size |
| Connection creation/failure | Reconnect storms, unstable network, failover | Adding connections can worsen DB pressure |

For example, a cluster has **12 Java instances**, each configured with `maximumPoolSize = 20`. That yields a **theoretical maximum of 240 DB connections** from this app group alone, before counting workers, migrations, admin sessions, and rolling deploy surge pods. PostgreSQL `max_connections` may be lower than that sum; even if higher, 240 concurrent backends can still degrade latency through CPU/memory/context switching. Therefore, **connection budgets must be calculated cluster-wide**, not per pod.

### 8.1. Different Timeouts Need Separate Metrics

| Timeout | What does it bound? | Behavior to monitor |
|---|---|---|
| Pool `connectionTimeout` | Max wait time to borrow a connection | Pool acquisition timeouts, rising pending threads |
| JDBC `setQueryTimeout` | Statement execution duration per driver/DB support | Query cancel/timeout; does not bound full HTTP request |
| PostgreSQL `statement_timeout` | Statement duration per DB policy | SQLSTATE `57014` may appear |
| PostgreSQL `lock_timeout` | Statement lock wait duration | Lock timeout error, possibly SQLSTATE `55P03` depending on case |
| Application/request deadline | Processing time from request/use-case view | Request may time out before DB finishes canceling |
| Transaction timeout | Transaction duration per manager/provider | Does not automatically apply uniformly to external network calls |

When a request times out, never log a generic `timeout=true` and assume slow SQL. Capture at least the **phase**, exception type, and trace context. Increasing timeouts merely to hide errors can prolong connection hold times and saturate the pool faster.

## 9. PostgreSQL: Finding Evidence from Database Statistics

The `pg_stat_*` views provide execution and state metrics, but **do not retain full historical SQL p95 distributions**. Scrape statistics into time series and combine them with application tracing and OS/cloud dashboards for CPU, disk latency, IOPS, and network.

### 9.1. Counting Transactions, Rollbacks, and Deadlocks

```sql
SELECT datname,
       xact_commit,
       xact_rollback,
       deadlocks,
       blks_read,
       blks_hit,
       temp_bytes,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`xact_commit`, `xact_rollback`, and `deadlocks` are **cumulative counters since `stats_reset`**. To get commits/s, take deltas between samples or compute rates in your metrics system. `xact_commit` is the **database transaction count**, not orders or HTTP requests. Cache hit ratio `blks_hit / (blks_hit + blks_read)` is informative, but does not prove queries are fast; buffer hits do not rule out lock contention, CPU saturation, or slow WAL disk writes.

### 9.2. Current Sessions, Lock Waits, and Long Transactions

```sql
SELECT state,
       wait_event_type,
       wait_event,
       count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
```

If many sessions show `wait_event_type = 'Lock'`, there may be contention or a transaction holding locks for too long. If many sessions are `idle in transaction`, the application may be holding connections/snapshots unnecessarily, impacting locks or vacuum. To find long-running transactions using the DB clock:

```sql
SELECT pid,
       application_name,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 20;
```

This is a **point-in-time snapshot**, not a record of every lock wait that occurred. Never run `pg_terminate_backend` solely because `transaction_age` is large: it could be a migration, backup, or critical job. Terminating a session requires an investigation workflow, rollback impact assessment, and authorized approval.

### 9.3. High Total-Cost Queries with `pg_stat_statements`

When the extension is installed and configured in `shared_preload_libraries` (with read privileges granted), an example query is:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Results help identify **query shapes** with high cumulative execution time. It **does not measure HikariCP connection wait time** or full API rendering time. Columns vary by PostgreSQL/extension version and permissions; `query` can contain sensitive info or literals in some cases, so restrict access and how logs/metrics are exported.

Inspect `EXPLAIN (ANALYZE, BUFFERS)` on representative data to understand query plans, index scans, row estimates, and block reads. **`EXPLAIN ANALYZE` actually executes the SQL**; do not run it carelessly on `UPDATE/DELETE` or heavy queries in production. Wrapping in a transaction rollback when appropriate still does not eliminate all external side effects or statement execution cost.

### 9.4. Replication Lag and WAL Are Also Data Quality Signals

```sql
SELECT application_name, state, sync_state,
       sent_lsn, write_lsn, flush_lsn, replay_lsn,
       write_lag, flush_lag, replay_lag
FROM pg_stat_replication;
```

These fields appear when replicas/replication are active; lag intervals have specific semantics and can be `NULL` without recent activity. Do not conclude "replica is up to date" just because `replay_lag` is small or `NULL`. If the application needs *read-your-writes*, design primary read routing or compare WAL/version positions using a supported mechanism; **fast SQL response latency with stale data is still a quality incident**.

Beyond PostgreSQL views, monitor disk/WAL usage, I/O queues, CPU, network, replication slot retention, archive backlog, and backup restore readiness. Many performance issues originate in storage or infrastructure rather than SQL statement CPU time.

## 10. Combining Distributed Tracing and Structured Logging

**Metrics** show the scope and trend of an issue, **traces** show the execution path and wait intervals of a specific request, and **logs** capture event records and error details for investigation. The three signals do not replace each other; a complete system correlates them while maintaining security and cost boundaries.

```mermaid
sequenceDiagram
    participant API as Java API
    participant Pool as HikariCP
    participant PG as PostgreSQL
    participant Broker as Event broker
    API->>Pool: acquire connection
    Note over API,Pool: Span/timer pool wait
    Pool-->>API: connection
    API->>PG: UPDATE inventory
    Note over API,PG: SQL span + DB wait evidence
    PG-->>API: rows affected
    API->>PG: INSERT order / outbox
    PG-->>API: statements completed
    API->>PG: COMMIT
    PG-->>API: commit confirmation
    API-->>Broker: outbox dispatcher publishes later
```

**Do not treat the dispatcher publish step as synchronous with the request** if it happens post-commit in a separate worker. Link them through a properly scoped and access-controlled operation/correlation ID, recognizing that message delivery and consumer processing belong to a **different transaction and point in time**. A `trace_id` can link logs/traces across services when propagation is configured; never assume every batch or queue automatically stitches into one trace.

### 10.1. Spans and Attributes with Clear Boundaries

In OpenTelemetry or a similar tracing system, spans can be structured as:

```text
HTTP POST /orders [server span]
  ├── checkout.validate [internal span]
  └── checkout.persist [internal span]
       ├── db.connection.acquire [client/internal span]
       ├── db.sql UPDATE inventory [client span]
       ├── db.sql INSERT orders [client span]
       └── transaction.commit [internal/client span if measurable]
```

This is an illustrative model, **not a guarantee that every driver/instrumentation produces all these spans automatically**. Verify your exact instrumentation; do not fabricate fake commit spans without hooks or reliable evidence. Some auto-instrumentation records `executeQuery` duration without capturing full deserialization, mapping, or ORM flush time, so avoid guessing from span names alone.

Attributes used for metric grouping must stay **low-cardinality**: `service`, `environment`, `db.system`, `operation` (`create_order`, `load_customer`), `outcome`, `error.category`. Include table names or normalized query shapes only if policy permits and cardinality stays controlled. In traces, an operation ID or tenant ID can aid debugging, but must be protected with retention/access limits and **never copied directly into Prometheus labels**.

### 10.2. Structured Logs: Stick to Events, Do Not Dump Full SQL

Example error event suitable for JSON structured logging:

```json
{
  "timestamp": "2026-11-22T09:15:30Z",
  "level": "WARN",
  "service": "checkout-service",
  "operation": "create_order",
  "phase": "db_statement",
  "error_category": "serialization_failure",
  "sqlstate": "40001",
  "attempt": 2,
  "trace_id": "<opaque-trace-id>",
  "duration_ms": 184
}
```

Values above are **synthetic illustrative data**. Never store connection passwords, session cookies, raw tokens, card details, emails, or full payloads in logs/traces. Avoid logging SQL with parameters containing personal data; if slow query logging is enabled, prefer prepared-statement templates or controlled fingerprints with data masking. Restrict log viewing access, retention periods, deletion permissions, and log transport channels just like any other potentially sensitive data.

### 10.3. Sampling and Missing Spans

Collecting every trace at very high throughput incurs heavy storage/network cost. You can apply appropriate sampling, prioritizing error or high-latency traces where supported. However, **never calculate overall error rates from sampled trace counts** if sampling is biased toward errors or unadjusted for weights. **SLIs/SLOs should rely on reliably collected counters/histograms**, while traces assist root-cause diagnosis.

If a request crosses `@Async`, queues, executors, or different threads, check context propagation; a broken trace does not necessarily mean a dependency was never called. With R2DBC/reactive stacks, context propagates via the reactive execution model rather than JDBC `ThreadLocal`; do not assume MDC/transaction context propagates automatically across arbitrary publishers.

## 11. Operational Dashboards: Connecting Symptoms to Causes

Dashboards should flow from **user symptoms** to **dependencies** and **resources**, instead of presenting a wall of graphs with no clear action path.

| Dashboard group | Key panels | Operational question |
|---|---|---|
| **Business/API** | Offered/completed rate, success/error rate, p95/p99 by operation | Which feature is failing or slow for users? |
| **Database workflow** | Transaction duration, retries, commit unknown, rollback counts | Is the failure in execution, commit, or reconciliation? |
| **JDBC pool** | Active/idle/pending, acquire p95/p99, connection timeouts | Are requests waiting for connections or holding them too long? |
| **SQL/database** | Top query fingerprints, wait events, locks, deadlocks, active sessions | Which SQL or contention type is limiting throughput? |
| **Infrastructure** | CPU, I/O latency, disk queue, WAL bytes, memory, network | Which physical resource constrains the DB? |
| **Replication/async** | Replica lag, outbox backlog age, consumer failure/retry | Is committed data visible and processed on time? |
| **Change annotations** | Deploys, migrations, index builds, failovers, feature flags | Does the incident align with a system change? |

In multi-tenant or sharded systems, dashboards should filter by **shard/cluster/region** with controlled series counts. Do not attach `tenant_id` to all metrics if you have hundreds of thousands of tenants; aggregate by cohorts or use access-controlled logs/traces for tenant-specific debugging. Clearly define cluster-wide averages so they do not mask a single hot shard.

### 11.1. A Classic Signature: p99 Rises While SQL Mean Stays Flat

Suppose:

```text
create_order p99:             120 ms -> 1,800 ms
SQL mean execution:            18 ms ->    20 ms
Hikari pending:                 0    ->    60
Hikari acquire p99:              5 ms -> 1,500 ms
DB active sessions:             12   ->    12
```

This points to a **bottleneck before SQL runs**, such as increased request concurrency, connections held too long on another code path, or pool sizing mismatch. You still cannot rule out the DB: inspect connection usage, long transactions, N+1 queries, HTTP calls inside transactions, and DB wait states. **Increasing the pool immediately** can shift the queue straight into PostgreSQL and slow the entire system further if the DB is already saturated.

## 12. SLO-Based Alerting, Burn Rate, and Actionability

A good alert answers: **what impacts users, how severe is it, where is the evidence, and what should the on-call engineer do**. Avoid creating hundreds of `CPU > 80%` alerts without workload context; high CPU with healthy SLOs can be normal utilization, whereas rising pool pending with low CPU can be a severe outage.

### 12.1. Error-Budget Burn Rate

With a `99.9%` success SLO, the allowed failure ratio is `0.1% = 0.001`. One definition of **burn rate** is:

\[
\text{burn rate}=\frac{\text{observed error ratio}}{1-\text{success target}}
\]

If the technical error ratio on valid requests is **2%** during the window, the illustrative burn rate is `0.02 / 0.001 = 20`. At that traffic mix, the error budget is being consumed **20 times faster** than the rate corresponding to the objective. This helps gauge urgency, though it does not replace checking sample size, traffic fluctuations, and actual SLO windows.

Consider **multi-window alerts**: a short window to detect acute incidents and a long window to confirm sustained impact, combined with error-ratio thresholds and minimum traffic gates. A spike of 2 errors out of 3 requests on a low-traffic endpoint should not trigger the same pager severity as thousands of failed write transactions, even though the percentage is higher.

### 12.2. Cause Alerts Should Complement Symptom Alerts

| Alert | When useful | Action path |
|---|---|---|
| High use-case success SLO burn | Customers are impacted | Identify failing operation, release version, and dependency |
| Write p99 persistently over target | Slowness causes timeouts even without 5xx | Inspect pool acquire, SQL spans, lock waits, commit latency |
| Pool acquisition timeouts rising | Connections cannot be borrowed | Check transaction hold time, max pool, total sessions, DB pressure |
| Deadlock/serialization retries rising | High data contention | Find hot keys, lock ordering, transaction duration, retry budget |
| `commit_unknown` backlog | Risk of duplicate/missing writes on retry | Trigger reconciliation by operation ID; do not retry blindly |
| Outbox backlog age exceeding SLO | Data committed but downstream not updated | Check dispatcher, broker, and consumer deduplication |
| Replica lag impacting read SLO | API may return stale data | Route reads to primary where needed; resolve lag cause |
| Short WAL/disk time-to-full | Risk of DB stopping writes or breaching RPO/RTO | Inspect WAL archiver, slots, and storage; never delete WAL manually |

Thresholds must be calibrated from baselines and design load: e.g., an alert on acquisition p99 > 200 ms only makes sense if endpoint SLOs and pool policies show 200 ms is problematic. Include dashboard links, sample traces, runbooks, and an owning team; avoid unowned or unactionable alerts.

## 13. Investigation Runbook for Rising Latency or Error Rates

When receiving a persistence alert, separate **symptoms, bottleneck location, and data correctness impact**. A minimum workflow:

1. **Confirm user impact:** which operation is failing/slow, when did it start, how many requests are affected, and are there unconfirmed commits or reconciliation backlogs? Never treat missing dashboard metrics (`no data`) as a 0% error rate.
2. **Compare offered load vs. completed throughput:** did incoming requests spike, are retries amplifying load, or did completions drop because a dependency fell behind?
3. **Inspect the timeline at the Java boundary:** request p95/p99, pool acquisition, connection usage, SQL spans, transaction completion. Identify which component actually grew.
4. **Inspect PostgreSQL and infrastructure:** active sessions, `wait_event_type`, lock owners, `pg_stat_statements`, deadlock/rollback rates, CPU/IO, WAL, replica lag, and disk.
5. **Correlate with change events:** deploys, migrations, index builds, feature flags, autoscale events, failovers, backups, batch jobs, or abnormal traffic.
6. **Apply controlled load shedding if needed:** pause or throttle heavy reports, enforce bounded queues, curb retry storms, and prioritize critical operations. Never drop constraints, disable durable commits, or blindly enlarge the pool.
7. **Handle uncertain outcomes:** for disconnects during commit, reconcile via operation IDs against the authoritative write source and ensure idempotency; never resend a payment or non-idempotent write solely because an API timed out.
8. **Verify genuine recovery:** after rolling back code or tuning queries, confirm p95/p99, error rates, pool pending, lock waits, retries, and backlogs **return to steady state**, not just that CPU dropped.
9. **Record evidence and lessons:** trace IDs, incident timestamps, dashboard links, attempted changes, impact scope, and metric/runbook improvements.

```mermaid
flowchart TD
    A[Alert: data operation p99 rising] --> B{Pool acquire p99 rising?}
    B -->|Yes| C[Check pending, hold time, connection budget]
    B -->|No| D{DB waits / locks high?}
    D -->|Yes| E[Find lock owner, long transactions, hot rows]
    D -->|No| F[Check query plan, I/O, WAL, network, commit]
    C --> G[Shed load and fix connection hold causes]
    E --> H[Reduce contention, adjust transactions and retries]
    F --> I[Optimize dependency based on evidence]
    G --> J[Re-measure latency, errors, rate, backlog]
    H --> J
    I --> J
```

### 13.1. Do Not Let Mitigation Create a Data Incident

- Terminating a PostgreSQL session rolls back its active transaction; never run `pg_terminate_backend` based on transaction age alone without authorization and impact assessment.
- Increasing `max_connections` or pool sizes can raise concurrency against an already saturated backend, worsening lock waits or I/O queues.
- Retrying serialization/deadlock errors must start a **new transaction**, bound attempts/backoff, and keep external business actions idempotent.
- Failover during connection errors must use proper fencing and primary routing; never allow two nodes to accept writes simultaneously.
- Reading from a lagging replica is insufficient to prove a transaction never committed or an order does not exist.

A good runbook is executable under stress without **trading data consistency or recoverability** for a few milliseconds of temporary latency relief.

## 14. Testing Observability as a First-Class Feature

Metrics and traces can also have bugs: a timer stops before commit, a counter increments twice, a tag includes an ID creating millions of series, or SQLSTATE vanishes after a JDBC driver upgrade. Maintain **integration tests for telemetry contracts** alongside business tests.

| Test scenario | Action | Expected telemetry |
|---|---|---|
| Success | Call service to create order and commit | One `success` workflow sample, non-negative duration, trace present if sampled |
| Constraint violation | Create order with duplicate ID | Failure classified properly, no sensitive params logged, SLI follows policy |
| Deadlock/serialization | Trigger controlled contention on test DB | Appropriate SQLSTATE recorded, retries and final outcome counted separately |
| Pool exhaustion | Exhaust all connections; new request waits/times out | Acquire latency/pending rise and error attributed to pool, not mislabeled slow SQL |
| Transaction marked rollback-only | Inner `REQUIRED` fails, outer attempts commit | Rollback/`UnexpectedRollbackException` outcome is not mislabeled `success` |
| Commit connection loss | Simulate connection failure at commit boundary | Outcome marked **unknown**, triggers lookup/reconciliation |
| Slow SQL / lock wait | Hold lock via another connection | Request latency and DB wait rise; trace spans remain aligned to real boundaries |
| Overload with retries | Drive offered rate above completion capacity | Queues/backlog/pending and retry metrics show saturation |
| Replica lag | Artificially slow apply/replay in test env | Freshness SLI rises even while query duration remains low |
| Process restart | Restart instance between scrapes | Dashboards handle counter resets without negative throughput spikes |
| Trace propagation across queue | Worker processes message with permitted context | Properly correlated without falsely implying shared DB connection across threads |
| Sensitive data | Send test payload with tokens/emails/IDs | Default metric labels and logs do not leak secrets or SQL parameters |

### 14.1. Avoid Testing Only with Mocked Repositories

Mocks verify Java method calls, but cannot prove pool pending, DB locks, or transaction commits are measured accurately. For SQLSTATE handling, rollbacks, and commit latency, use a **real PostgreSQL instance in an integration environment** with production-like transaction manager and driver behavior. Avoid wrapping tests in `@Transactional` that auto-rolls back at the end, as this masks errors that only occur on real commit.

For race conditions, use barriers/latches to control scheduling deterministically rather than arbitrary `Thread.sleep` calls. When testing failover, connection kills, or DB slowdowns, **never run destructive fault injection in production**. Measure impact on test data and bound request volume, duration, and concurrent connections.

### 14.2. Verify Dashboards Handle Missing Metrics

Monitoring must alert when **metrics stop arriving**: broken exporters, stopped scrape targets, overloaded Prometheus, or missing permissions. Dashboards should not render `0` for missing data; `0 errors/s` can mean zero traffic, a dead system, or a vanished exporter.

Test **missing telemetry** alerts and pipeline health too, while avoiding alert storms where a single outage triggers thousands of pages across every panel. Store logs/metrics/traces in an independent failure domain so investigations remain possible even when the primary database is down.

## 15. End-to-End Scenario: Order API Suddenly Slows Down

A Spring Boot service handles HTTP order creation using HikariCP and PostgreSQL. After a release, operators see p99 jump from 180 ms to 2 seconds. Illustrative 5-minute summary:

| Signal | Before release | After release | Hint |
|---|---:|---:|---|
| Offered request rate | 300 req/s | 310 req/s | Incoming load is nearly unchanged |
| Completed success rate | 298 req/s | 245 req/s | System is falling behind; errors/backlog growing |
| Workflow p99 | 180 ms | 2,000 ms | Users experience high tail latency |
| Hikari acquisition p99 | 8 ms | 1,400 ms | Waiting for connections dominates latency |
| SQL statement p95 | 22 ms | 26 ms | Individual statements are not much slower by this metric |
| Active connections | 10/20 | 20/20 | Pool is saturated |
| Pending acquisition | 0 | 48 | Requests are queuing for connections |
| `idle in transaction` | 0 | 12 | Suspect transactions holding connections without running SQL |

**Reading the evidence in logical order:**

1. Seeing 310 req/s arrive vs. 245 req/s succeed does not automatically mean 65 req/s are queued: some may be errors or rejections. Check completed failures, cancellations, and queue depth to reconcile.
2. `acquisition p99 = 1,400 ms` explains most of the 2-second workflow p99, though **you cannot subtract two p99s to derive SQL p99**, because quantiles from separate distributions do not add or subtract per request.
3. Pool active 20/20 and pending 48 show pool contention. Rising `idle in transaction` points to investigating which transactions are holding connections and why, instead of enlarging the pool immediately.
4. Traces from affected requests show the new release wraps `checkout` in `@Transactional` and makes an external HTTP inventory service call taking 1.2 seconds **while the transaction remains open**. This is a hypothesis supported by spans and transaction timing, not deduced solely from `idle in transaction`.
5. Developers fix the business boundary: keep local DB transactions short; move HTTP calls outside using intermediate states, idempotency, and outbox if consistent coordination is needed. Do not sacrifice atomicity between inventory updates, orders, and outbox merely for speed.
6. After the fix, repeat the load test and verify workflow p99, acquisition, transaction duration, errors, WAL, and backlog. **Close the incident only when user-facing metrics and data state return to normal**, not merely when SQL mean drops.

### 15.1. What If the DB Was Waiting on Locks Instead?

Another incident might show normal pool acquisition, while `wait_event_type = 'Lock'` and SQL attempt duration spike; traces reveal many transactions updating the same "global inventory" row. Here, tuning the pool will not fix the hotspot. Evaluate atomic conditional updates, lock ordering, shorter transactions, contention-sharding designs, and bounded retries for `40001`/`40P01`. **Two incidents can produce identical p99 spikes with completely different fixes**—which is the core value of multi-layer observability.

## 16. Checklist for Operationalizing Persistence Telemetry

1. **Are units of measurement aligned?** Do requests, use cases, SQL attempts, transactions, and batches have distinct names and denominators?
2. **Is latency measured at the right boundaries?** Are pool wait, SQL, fetch, transaction commit, and end-to-end request duration clearly separated?
3. **Are p95/p99 computed via properly aggregated histograms?** Are you avoiding averaging per-instance p95s or hiding tail latency behind means?
4. **Are errors properly classified?** Are business rejections, technical errors, retry successes, rollback-only, and commit-unknown outcomes separated?
5. **Are offered/completed throughput and backlogs tracked?** Is a successful-QPS chart paired with signals showing whether the system keeps up with incoming load?
6. **Do SLIs/SLOs specify targets, denominators, and windows?** Are policies defined for timeouts, retries, and missing telemetry?
7. **Do Java metrics use low-cardinality tags?** Are customer IDs, emails, raw SQL, and exception messages kept out of metric series?
8. **Are HikariCP and the DB observed together?** Can pool pending/acquisition, `pg_stat_activity`, lock waits, top query shapes, I/O/WAL, and replica lag be correlated?
9. **Does trace/log correlation actually work?** Across services, queues, and async boundaries, with appropriate sampling and access controls?
10. **Are alerts actionable?** Do they incorporate error budgets, minimum traffic, runbooks, owners, and missing-metrics detection?
11. **Is there a reconciliation path for uncertain commits?** Do you have operation IDs, authoritative lookups, unique constraints, and safe retries?
12. **Have realistic failure modes been tested?** Pool starvation, lock contention, SQLSTATEs, process restarts, commit failures, replication lag, outbox backlogs, and failovers in test environments?
13. **Does telemetry protect data and stay operable?** TLS, access controls, retention, redaction, storage cost, and availability when production databases fail?
14. **Are changes verified post-rollout?** After deploys, index changes, migrations, or pool sizing, are dashboards and SLOs compared against baselines under equivalent load?

**Conclusion:** Effective persistence observability means **measuring latency, errors, and throughput accurately at each boundary**, then correlating them with connection pools, SQL, transactions, locks, WAL, replication, and business contracts. Metrics reveal trends and drive alerts; traces and logs expose execution chains; SQLSTATEs and DB evidence classify root causes. For Java and PostgreSQL, success is not about creating the most charts, but maintaining **clear SLIs/SLOs, safe telemetry, actionable alerts, tested runbooks, and reliable data reconciliation when commit outcomes are uncertain**.
