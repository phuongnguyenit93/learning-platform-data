# Monitoring Pools, Transaction Duration, and Slow Queries in JPA

Applications using **JPA/Hibernate** to access relational databases often begin experiencing performance issues as traffic grows, datasets expand, or a migration rolls out. A slow API call may stem from connection pool exhaustion, transactions holding connections too long, slow SQL queries, or lock contention from other transactions. These root causes produce similar symptoms while requiring very different remedies.

For instance, if a request takes 3 seconds to complete, increasing the pool size may not help: the request might spend only 10 ms acquiring a connection while waiting 2.8 seconds on a single SQL query. Conversely, fast SQL queries do not guarantee a fast API if threads wait 2 seconds for a connection before executing.

The operational goal is to measure the entire chain **request → connection wait → transaction → JDBC/SQL → database**, correlate measurements via traces, pinpoint the true bottleneck, and verify the impact of every change—including during schema upgrades.

## 1. Distinguishing Different Types of Time

A request can pass through the following stages:

```text
HTTP request
    |
    +-- Authentication / validation
    |
    +-- Business logic begins
          |
          +-- Transaction begins (connection may not be checked out yet)
          |     |
          |     +-- Wait for pool to grant connection
          |     |
          |     +-- Send SQL over JDBC
          |     |     |
          |     |     +-- Network
          |     |     +-- DB parse/plan/execute
          |     |     +-- Lock wait / I/O (if any)
          |     |
          |     +-- Process results / subsequent SQL statements
          |     |
          |     +-- Flush, commit, or rollback
          |
          +-- Response mapping
    |
HTTP response
```

Metrics to measure separately:

| Metric | Start → End | May Be High Because Of |
|---|---|---|
| **API latency** | Request received → response completed | Any step, including outside the database |
| **Connection acquisition time** | Connection requested → pool grants connection | Exhausted pool, high concurrency, slow new-connection creation |
| **Connection usage/hold time** | Checkout → connection returned to pool | Long transactions, many SQL calls, app processing while holding connection |
| **Transaction duration** | Begin → commit/rollback completes | SQL, flush, locks, business logic, external calls |
| **Application-side SQL elapsed time** | JDBC execute → required results received | Network, database, locks, result transfer |
| **Database-side SQL execution time** | DB begins processing statement → completes | Poor plan, large scans, I/O, CPU, locks |
| **Lock wait** | Lock requested → lock acquired or timeout | Another transaction holding a conflicting lock |

These intervals **can overlap**; do not sum them all as independent numbers. For example, SQL executes inside the connection-hold window; a transaction may begin before a physical connection is actually acquired, depending on connection-management mode. A timeline-based trace is the reliable way to understand sequence.

Key principle: **connection acquisition latency, connection hold time, and query latency are three distinct measurements**.

## 2. An Appropriate Observability Architecture

In a Spring Boot + Spring Data JPA application, four layers can work together:

1. **HikariCP** measures active/idle/pending connections and connection acquire/usage durations.
2. **Micrometer + Spring Boot Actuator** publishes application, transaction, and request metrics for monitoring scrapers.
3. **Distributed tracing** (e.g., OpenTelemetry via Micrometer Tracing) links an HTTP request to JDBC spans and downstream services.
4. **Database tooling** measures heavy SQL, locks, open sessions, CPU/I/O, and migration impact.

No single tool observes every angle completely. Metrics reveal trends and anomalies; traces show the exact steps an individual request took; structured logs aid correlation; database tools reveal actual SQL and transaction execution.

### 2.1. Metrics to Put on Dashboards

| Group | Metrics to Track | How to Interpret |
|---|---|---|
| Pool | Active, idle, pending, max | Active near max with sustained pending indicates connection contention |
| Pool | Connection acquire p50/p95/p99 | Did connection wait rise before API latency spiked? |
| Pool | Connection usage p95/p99 | Is a request holding connections longer than usual? |
| Pool | Connection wait timeouts | Callers exceeded `connectionTimeout` |
| Transaction | Rate/sec, duration p95/p99, rollback rate | Are transactions lengthening or failing under load? |
| SQL | Execution count, duration, rows returned/affected | Slow due to heavy individual SQL or too many small SQL statements? |
| DB | Active sessions, lock waits, deadlocks, CPU, I/O | Is the bottleneck in database resources? |
| API | Throughput, error rate, latency p95/p99 | Actual user-facing impact |

Watch **p95/p99**, not just averages: a small fraction of very slow transactions can still occupy the pool long enough to queue many other requests.

Never attach `userId`, `orderId`, raw SQL strings with bound values, or request IDs to **metric labels**. High-churn attributes create massive cardinality. Put fine-grained details in controlled traces/logs; metrics should use low-cardinality tags such as `operation=order.checkout`, `pool=primary`, or `db.system=postgresql`.

## 3. Monitoring the HikariCP Connection Pool

HikariCP is the connection pool commonly used by Spring Boot for JDBC/JPA. The pool reuses physical connections to avoid per-request connection setup overhead while capping concurrent sessions to the database.

### 3.1. Illustrative Configuration

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/app
    username: app_user
    # Retrieve password from secret manager/environment variable.
    hikari:
      pool-name: primary
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1740000
      leak-detection-threshold: 60000

  jpa:
    open-in-view: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

The values above are **starting examples**, requiring measurement and tuning based on load, database timeouts, and network infrastructure:

- `maximum-pool-size`: maximum connections for **one application instance**, not the entire cluster.
- `minimum-idle`: idle connections the pool tries to maintain; setting it below max allows the pool to scale, though new-connection latency must be considered.
- `connection-timeout`: maximum wait time for a caller acquiring a connection from the pool, in **milliseconds**; does not bound SQL or total transaction duration.
- `validation-timeout`: wait timeout for checking whether a connection is still usable.
- `idle-timeout`: idle duration before excess connections may be retired; governed by `minimum-idle`.
- `max-lifetime`: maximum lifetime of a pooled connection. When infrastructure closes connections by age/idle time, pool lifetime should align and usually expire earlier than relevant hard limits.
- `leak-detection-threshold`: logs a warning when a connection is held beyond this duration. **This is not definitive proof of a connection leak**: a legitimate long-running transaction can also trigger the warning.
- `open-in-view: false`: prevents the JPA persistence context from staying open throughout HTTP response rendering; forces the business layer to define explicit relationship-loading points rather than issuing late lazy queries outside transactions.

Enabling `/actuator/prometheus` requires Actuator and a compatible Prometheus registry dependency. Metric endpoints must be protected on administrative/collector networks and never exposed openly to the Internet.

### 3.2. Reading Metrics Instead of Guessing

When instrumented, HikariCP typically exposes Micrometer meters named:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.max
hikaricp.connections.acquire
hikaricp.connections.usage
hikaricp.connections.timeout
```

Metric names and formats in Prometheus may be converted by registry/version; inspect actual meters via Actuator:

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/hikaricp.connections.active
curl http://localhost:8080/actuator/metrics/hikaricp.connections.pending
curl http://localhost:8080/actuator/metrics/hikaricp.connections.acquire
```

When Actuator is secured, run these commands from a trusted network with valid credentials. If multiple data sources exist, separate by pool name; with multiple pods, retain instance labels when per-pod analysis is needed before aggregating.

Interpreting common symptom combinations:

| Active | Pending | Acquire Latency | Likely Cause |
|---|---|---|---|
| Low vs max | Near 0 | Low | Pool is not saturated; inspect SQL, app logic, or other services |
| Near max | Rising steadily | Rising | Connection queueing; check usage time and throughput |
| Near max | Rising | Rising, timeouts appearing | Pool saturated; look for long transactions, leaks, or slow DB |
| Low | Short spikes | Brief spikes | Likely burst traffic and new connection creation; compare with traffic |
| High but steady | Near 0 | Low | Not necessarily an error; may be normal utilization |

Do not apply a universal rule like "80% active = increase pool immediately" across all systems. Evaluate **utilization ratio + pending + acquire p95 + usage duration + DB load** over the same time window.

### 3.3. Calculating Cluster-Wide Capacity

The database connection limit is shared across all applications, workers, migration tasks, admin tools, and standby sessions:

```text
Expected total connections
  = (app instance count × maximumPoolSize per instance)
    + background worker connections
    + migration/admin connections
    + other service connections

Expected total <= usable database connection limit
```

For example, four instances at 12 max connections each, plus 5 worker connections and 10 connections for other components yields `4 × 12 + 5 + 10 = 63`. Even if the database has a nominal limit of 100 connections, reserve headroom for administration/replication and test under real load before enlarging the pool.

A heuristic for average concurrency using Little's Law:

```text
Average held connections
  ≈ DB-bound operation rate (ops/sec)
    × average connection hold time (seconds)
```

For example, 40 ops/sec holding a connection for 0.2 seconds each requires roughly 8 active connections **on average**. Actual pool size still depends on bursts, p95/p99 tail distributions, DB operations per request, DB tolerance limits, and headroom. Do not treat the average formula as a rigid configuration.

**A larger pool does not guarantee higher throughput.** When the database is already saturated on CPU, I/O, or locks, adding connections usually increases contention and worsens tail latency.

## 4. Measuring Transaction Duration at the Right Boundary

A JPA transaction can encompass loading entities, business validation, mutating entities, `flush()`, and committing. Slower transactions hold locks longer, can hold connections longer, increase pool queueing, and cause entity versions to go stale faster.

### 4.1. Common Causes of Overly Long Transactions

- Wrapping a loop over thousands of records in a single transaction.
- Making HTTP API calls, sending emails, uploading files, or sleeping while a transaction remains open.
- Uncontrolled fetching/lazy loading generating many SQL statements inside one transaction.
- Waiting on locks held by another transaction before updating.
- Writing massive amounts of data making flush and commit slow.
- Creating nested transactions via `Propagation.REQUIRES_NEW` while the outer transaction still holds a connection; each path may require an extra connection.
- Leaving transactions in `idle in transaction`, especially while an application thread waits on external operations.

In Spring, `@Transactional` typically sits at the **Service layer**, as that defines the business unit requiring atomicity:

```java
@Service
public class InvoiceService {
    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void markPaid(Long id) {
        Invoice invoice = invoices.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Invoice not found"));

        invoice.markPaid();
        // Dirty checking updates the entity on flush/commit.
    }
}
```

This example illustrates transaction boundaries, not how HTTP errors or real payment flows should be mapped. Calling a `@Transactional` method from another method on the **same object** can bypass the Spring proxy, resulting in no transaction being opened as expected. Verify actual call paths when measuring.

### 4.2. Attaching a Timer to a Business Transaction

Not every Spring Boot deployment has built-in duration metrics for **each business transaction method**. A proactive way to measure is wrapping execution and commit with `TransactionTemplate`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ShipmentCommandService {
    private final ShipmentRepository shipments;
    private final TransactionTemplate transactionTemplate;
    private final MeterRegistry registry;

    public ShipmentCommandService(
            ShipmentRepository shipments,
            TransactionTemplate transactionTemplate,
            MeterRegistry registry) {
        this.shipments = shipments;
        this.transactionTemplate = transactionTemplate;
        this.registry = registry;
    }

    public void markShipped(Long id) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            transactionTemplate.executeWithoutResult(status -> {
                Shipment shipment = shipments.findById(id)
                    .orElseThrow(() -> new NoSuchElementException("Shipment not found"));

                shipment.markShipped();
                // executeWithoutResult completes once commit/rollback has been handled.
            });
        } catch (RuntimeException exception) {
            result = "failure";
            throw exception;
        } finally {
            sample.stop(Timer.builder("app.persistence.transaction.duration")
                .description("End-to-end duration of one business transaction")
                .tag("operation", "shipment.markShipped")
                .tag("result", result)
                .publishPercentileHistogram()
                .register(registry));
        }
    }
}
```

This snippet assumes `ShipmentRepository` and entity `Shipment` are defined in the application. When `TransactionTemplate` manages the transaction here, the measurement covers the commit/rollback time of the transaction it created. If it merely **participates in an outer transaction**, the measurement omits the final commit of the outer transaction; place timers at the actual transaction boundary. Do not wrap an additional outer transaction without understanding propagation.

The Timer uses a fixed operation name to prevent tag cardinality explosion. When per-request detail is needed, use trace IDs in logs and spans. Histograms support percentile calculation in observability backends, though storage costs should be weighed.

### 4.3. Transaction Timeout and SQL Timeout Are Different

```java
@Transactional(timeout = 10)
public void recomputeAggregate() {
    // Business block requiring a time bound.
}
```

`timeout = 10` is in **seconds**. Spring passes the timeout configuration through the transaction manager and supported JDBC/JPA mechanisms. This is **not a preemptive timer that kills arbitrary Java lines after exactly 10 seconds**; an I/O call lacking timeout support or a participating inner transaction may behave differently.

In PostgreSQL, the database can also cap statement execution time, for example:

```sql
BEGIN;
SET LOCAL statement_timeout = '5s';
-- Query or update bounded in duration at the DB
COMMIT;
```

`SET LOCAL` applies to the current transaction. Beyond `statement_timeout`, separate settings exist for `lock_timeout` and `idle in transaction` session termination. Timeouts must be coordinated across HTTP, transaction, JDBC, pool, and retry layers to avoid a statement being canceled at one layer while the application keeps waiting at another.

## 5. Detecting Slow Queries on the Application Side

In a JPA application, a single business action can emit multiple SQL statements: entity loads, lazy loads, flushes, inserts/updates/deletes, and paginated queries. One Repository method does not always correspond to exactly one SQL statement.

### 5.1. Goals of SQL Observability

At minimum, know:

- Which statement or statement group consumes the most **total time**.
- Which statements have high **p95/p99** despite low call counts.
- **How many SQL statements** a single business request executes.
- Whether high duration comes from **database execution, lock waits, or network/serialization**.
- Which code, data, index, or migration change preceded the regression.

In development environments, Hibernate SQL logging can be enabled to inspect generated statements:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
```

For Hibernate 6, bind parameter logging typically lives under `org.hibernate.orm.jdbc.bind`. Do not enable TRACE parameter logging or full SQL dumps containing sensitive data in production without data-protection policies and log rate limits. Continuous SQL logging also increases I/O and degrades performance.

To measure real traffic, prefer JDBC/span instrumentation from Micrometer/OpenTelemetry or query aggregation tools. Hibernate statistics can help with local diagnostics, though enabling detailed global stats broadly requires controlling overhead.

### 5.2. Slow Due to N+1 or Slow Due to One Query?

Suppose a Repository returns 100 `PurchaseOrder` rows. If the API maps each order to a DTO and calls `order.getItems()` on a lazy association, the ORM may generate:

```text
1 SQL: SELECT list of 100 orders
100 SQL: SELECT items WHERE order_id = ?
=> Up to 101 database round trips
```

Even if each SQL statement takes only 5–10 ms, total round-trip latency and connection usage rise sharply. Adding an index for an individual query helps very little compared to reducing the statement count.

An alternative is fetching data tailored to the read need via **DTO projections**, `JOIN FETCH`, or `@EntityGraph`. However, join-fetching a collection alongside pagination can duplicate rows or cause unwanted in-memory pagination behavior; choose an appropriate loading strategy, such as two queries: fetch the page of IDs, then batch-load details. Do not default to marking every association `EAGER` to eliminate N+1.

### 5.3. Slow Due to the Query Itself

Common patterns:

- Filtering on columns lacking an index suited to the query pattern.
- Scanning too many rows, `SELECT *`, or joins producing oversized intermediate results.
- Large sorts/groupings requiring large hashes/sorts that spill to disk.
- Predicate functions transforming columns like `LOWER(column)` without a matching expression index.
- Very deep offset pagination forcing the database to scan and discard many rows.
- Plans relying on stale cardinality statistics, skewed data distributions, or parameter-sensitive plans.
- Statements appearing slow while spending most of their time **waiting on locks**.

Effective optimization relies on execution plans and query metrics, not merely seeing that "an index exists."

## 6. Direct Diagnosis in PostgreSQL

This section uses PostgreSQL for illustration. For MySQL, Oracle, or SQL Server, measurement principles are similar while system views, logs, and locking mechanics differ.

### 6.1. Statement Statistics from `pg_stat_statements`

When a DBA has configured `shared_preload_libraries` and the `pg_stat_statements` extension, normalized and aggregated queries can be inspected:

```sql
SELECT
    calls,
    ROUND(total_exec_time::numeric, 1) AS total_ms,
    ROUND(mean_exec_time::numeric, 2) AS mean_ms,
    rows,
    LEFT(query, 180) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Ordering by `total_exec_time` identifies SQL consuming the **most overall database time** in the measurement window. Ordering by `mean_exec_time` finds statements expensive on average, which must be weighed alongside call frequency and impact. A query running 10,000 times × 20 ms consumes more total resources than a single 2-second query.

Note that `pg_stat_statements` aggregates by normalized statement pattern; `mean_exec_time`/`total_exec_time` are **not** per-request p95/p99 values. Combine with traces/histograms for end-to-end latency distributions. Visibility of query text depends on database permissions.

### 6.2. Checking Transactions and Wait Events

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start  AS transaction_age,
    now() - query_start AS query_age,
    LEFT(query, 180) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

The output helps identify:

- `active` sessions currently executing SQL.
- `idle in transaction` sessions holding open transactions without running SQL, potentially retaining locks and blocking MVCC row-version cleanup.
- `wait_event_type = 'Lock'` indicating a session waiting on a lock.
- Transactions with abnormally high `transaction_age` that should be correlated to corresponding requests/workers.

`query_sample` may contain sensitive data, so restrict access to authorized environments. With appropriate PostgreSQL privileges, combine with `pg_locks` and `pg_blocking_pids(pid)` to identify which sessions block which others.

### 6.3. Inspecting Execution Plans

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, o.customer_id, o.created_at
FROM purchase_orders o
WHERE o.customer_id = 1234
ORDER BY o.created_at DESC
LIMIT 20;
```

Key items when reading plans:

- **Actual rows** vs estimated rows: large discrepancies can indicate outdated statistics.
- **Sequential Scan / Index Scan / Bitmap Heap Scan**: shows row-access paths, though do not assume Sequential Scan is automatically wrong.
- **Buffers hit/read**: shows whether most work hit cache or read blocks from storage.
- **Sort/Hash and temp I/O**: reveals memory pressure or disk spills.
- **Execution Time**: database processing time, excluding pool wait and application response building.

`EXPLAIN ANALYZE` **actually executes the statement**. Run it only in a controlled manner, especially for write SQL or heavy queries. Use staging or read-only sessions appropriately and evaluate impact before running in production.

### 6.4. Slow Query Log and Lock Log

PostgreSQL provides `log_min_duration_statement` to log statements completing slower than a threshold (in milliseconds). `log_lock_waits` and `deadlock_timeout` provide evidence of lock wait durations. Tune these settings according to SLOs, log volume, security policy, and admin privileges; never leave verbose logging enabled indefinitely on high-load systems.

## 7. Differentiating Root Causes When Metrics Degrade

| Observed Symptom | Cause to Investigate | Initial Action |
|---|---|---|
| Pool pending rising; active near max; usage p99 rising | Long transactions or slow DB | Inspect transaction spans, SQL, locks, external calls inside TX |
| Acquire p99 rising while SQL p95 normal | Pool too small for concurrency, or connections held outside SQL | Audit checkout/return, concurrency, TX scope; check DB capacity |
| SQL latency p99 rising, pending not yet high | Bad plan, I/O, locks, network | `EXPLAIN`, DB wait events, `pg_stat_statements`, histograms |
| Many small SQL statements per request | N+1, lazy loading, repeated queries, missing batching | Measure query count per operation, fix fetch/projection/batching |
| `idle in transaction` lasting long | Transaction left open while app waits/processes externally | Shorten transactions, avoid external I/O while holding TX |
| DB CPU/IO high, enlarging pool slows things down | Database is saturated | Reduce concurrency safely, optimize SQL, indexes, caching/batching |
| Pool timeouts only during migration hours | Backfill/DDL increasing locks or connection contention | Throttle migration, isolate workload, monitor locks and API impact |
| `Connection is not available` errors rising | Callers waited past `connectionTimeout` | Inspect pending, active, usage, and DB; do not blindly raise timeout |
| API latency rising while DB metrics normal | App CPU/GC, serialization, external services | Inspect JVM, threads, external spans, and request traces |

View metrics over the same time window and per pool/instance. A cluster-wide aggregated graph can mask a single pod leaking connections or a single read-replica pool saturating.

### Data-Driven Reasoning Example

A load spike shows:

```text
API p95                   : 2.7 s
Connection acquire p95    : 1.8 s
Connection usage p95      : 2.1 s
DB statement mean latency : 35 ms
Hikari active/max         : 12/12
Hikari pending            : > 0 continuously
```

These numbers **do not prove** SQL is fast in every request; DB mean latency can hide a slow tail. Nevertheless, they strongly prioritize investigating long connection holds: multiple SQL calls per transaction, external service calls inside open transactions, or blocked statements. Raising `maximumPoolSize` without checking DB capacity may simply push the queue from the pool onto the database.

## 8. Monitoring During Operations and Schema Migrations

During a deployment with **Flyway/Liquibase migrations**, the database may experience extra DDL, index builds, backfills, and constraint validation. These operations can extend transactions or hold locks, unexpectedly increasing latency for live APIs.

### 8.1. Capturing Baseline Before Migration

Before altering the schema, record metrics over a representative load window:

- Traffic, error rates, and API latency p50/p95/p99 for critical endpoints.
- Hikari active/idle/pending, acquire p95, usage p95, and timeouts.
- Transaction duration/rollback rates per operation group.
- Top SQL by total time, lock waits, CPU/I/O, and DB connection counts.
- Application instance counts, pool configurations, and current app/schema versions.

During deployment, log timestamps for each stage (**DDL**, **backfill**, **create index**, **switch application version**) to correlate charts with real events. Emit deployment event metrics or dashboard annotations where possible.

### 8.2. Common Risks

**High-volume backfills:** updating millions of rows in one transaction inflates WAL/undo, holds long locks, causes bloat, and degrades reads/writes. Consider small batches, per-batch commits, concurrency caps, progress checkpoints, and resumability.

**DDL blocking concurrent transactions:** certain table-altering commands require locks incompatible with live queries. On PostgreSQL, `CREATE INDEX CONCURRENTLY` avoids blocking writes in many cases but has specific constraints and **cannot run inside a transaction block**. Coordinate with the migration tool to handle such scripts properly.

**Application scale-out:** every new pod brings its own pool. Scaling from 4 to 8 pods while keeping `maximumPoolSize=12` can demand up to 96 connections, excluding workers and migrations.

**Schema and code mismatch:** a rolling deploy can have old and new app versions accessing the database simultaneously. Practicing *expand → migrate → contract* (add compatible structures, migrate data, then drop old structures) reduces pressure to perform large table-locking migrations during peak hours.

**Index or statistics shifts:** after migration, execution plans can change. Re-inspect top SQL and `EXPLAIN` plans if p95/p99 rises, even without application errors.

### 8.3. Post-Migration Comparison

Once the schema and application stabilize, compare matching traffic bands before and after:

| Area | Evaluation Question |
|---|---|
| Pool | Did pending/timeouts disappear or persist longer than before? |
| Transaction | Did p95/p99 increase on any write/read operations? |
| SQL | Did query counts and total DB execution time change? |
| Locks | Are new lock waits or deadlocks appearing? |
| Capacity | Are total sessions across all pods and jobs within limits? |
| Correctness | Did timeout/rollback errors or retries cause duplicate side effects? |

If rolling back a migration or application, continue monitoring afterward: reverting to an older version does not guarantee execution plans, statistics, or lock profiles immediately return to their original state.

## 9. Alerting and Incident Runbooks

Alerts should highlight **user-facing impact** alongside **technical signals likely explaining the cause**. For example:

- High-priority alert when API latency or error rate breaches SLO, paired with pool timeout checks.
- Pool alert when `pending > 0` persists across multiple intervals, acquire p95 rises, and active stays pinned near max.
- Transaction alert when duration p99 spikes sharply over baseline; add tighter thresholds for sensitive write operations if applicable.
- Database alert on lock waits/deadlocks, excessive `idle in transaction` sessions, or sustained CPU/I/O saturation.

All thresholds must reflect actual system baselines and SLOs rather than copying arbitrary universal numbers.

When an alert fires, follow a structured sequence:

1. **Assess impact:** affected services, APIs, time range, impacted users, error rate, and request rate.
2. **Decompose latency:** compare API p95 against acquire, usage, transaction, and SQL times; inspect slow traces from the same window.
3. **Inspect the DB:** sessions, locks, top queries, CPU/I/O, connection limits; correlate with deploys/migrations/batches.
4. **Isolate changes:** recent releases, added pods, new queries/indexes, backfills, or timeout changes.
5. **Mitigate safely:** pause/throttle batches, lower concurrency, narrow transactions, roll back appropriate changes, or tune queries.
6. **Verify after intervention:** pending/acquire/usage drop, SQL/locks improve, and API p95/error rate return to baseline; preserve incident timestamps and comparison data.

Never drop connections or kill sessions indiscriminately: doing so can roll back transactions processing critical data. When terminating a session/blocker is unavoidable, verify the transaction, owner, and business impact first.

## 10. Commonly Misunderstood Limits

### "Increasing the pool fixes slow APIs"

Only true when the pool bottlenecks concurrency while the DB has ample headroom. If the DB is saturated or transactions hold connections waiting on locks, enlarging the pool can worsen SQL wait times.

### "`@Transactional(readOnly = true)` means no connection is held"

False. Read-only is primarily a transactional hint/attribute that can influence flushing/optimizations depending on the provider; queries still require connections, transactions still have durations, and they still consume database resources.

### "SQL logs are enough to find the bottleneck"

SQL logs show emitted statements; without durations, call counts, lock wait times, and request context, they cannot prove root cause. In production, avoid logging sensitive data or excessive log volume.

### "A leak detection log means code forgot to close a connection"

This log means a checkout exceeded the threshold. Inspect the stack trace, transaction duration, and call path; a legitimately long transaction can also trigger the warning.

### "Spring transaction timeout stops every query on time"

Timeouts depend on the transaction manager, JDBC driver, and DB, and may be limited in interrupting executing Java code. Coordinate timeouts across layers and verify real behavior.

### "Fast individual statements mean a fast transaction"

False if one transaction runs 200 small statements, flushes large entity graphs, or blocks on an external service. Monitor statements per transaction and connection hold times.

## 11. Practical Adoption Strategy

For long-lived JPA systems, a useful starting point is a **pool and API dashboard**, followed by **transaction timers with fixed operation labels**, **JDBC tracing**, and **database-level SQL/lock statistics**. All measurements must share synchronized clocks, data source/pool names, and deployment markers for comparison.

When queries slow down, determine whether the cause is the SQL itself, excessive round trips, or waiting on other transactions. When pools exhaust, inspect connection usage, transaction duration, and database capacity before resizing. During schema migrations, establish baselines, monitor DDL/backfills/locks throughout execution, and verify after rollout.

This observability design turns a vague "JPA is slow" symptom into verifiable, data-backed questions: **how long are connections waited on, what happens while connections are held, which SQL consumes resources, which transaction blocks others, and which change caused those metrics to degrade**.
