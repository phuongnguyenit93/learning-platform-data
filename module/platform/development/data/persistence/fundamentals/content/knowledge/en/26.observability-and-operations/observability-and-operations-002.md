# Observing Active Connections, Wait Times, and Queue Length

> **Chapter:** Observability and Operations  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data persistence in Java, from data modeling, schemas, queries, indexes, transactions, isolation, and concurrency control to connection error handling, security, backups, and performance tuning.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between connections **currently borrowed**, **idle**, and **waiting to be allocated** in the pool versus PostgreSQL backends actively running or waiting on a resource.
2. Read HikariCP metrics `active`, `idle`, `total`, `pending`, `acquire` time, `usage` time, and connection timeouts; and understand the limitations of each metric.
3. Use `pg_stat_activity`, `pg_blocking_pids`, and PostgreSQL statistics to detect long-running transactions, lock waits, `idle in transaction` sessions, and connection count pressure.
4. Relate queue length to Java application throughput and latency, and recognize when **not to increase pool size** even though requests are waiting.
5. Design dashboards, alerts, load tests, and runbooks to distinguish pool exhaustion, lock contention, slow queries, and overly long connection hold times.

## 1. A Classic Incident: Full Pool While Database CPU Stays Low

A Java order application uses Spring Boot, HikariCP, and PostgreSQL. After releasing a new feature:

- `POST /orders` p95 jumps from ~100 ms to 2 seconds.
- The 20-connection pool stays at `active = 20` for an extended period.
- `pending` rises; some requests fail while borrowing a connection.
- PostgreSQL CPU remains only moderate.

Looking solely at CPU, an operator might increase the pool from 20 to 100. Yet the root cause could be **transactions contending on the same row lock**, a `@Transactional` method holding a connection across an external HTTP call, or an unclosed `ResultSet`/stream. Enlarging the pool in those cases lets even more transactions pile up waiting on the same resource, making the incident worse.

The first three diagnostic questions:

1. **Who is waiting?** HTTP requests, worker threads, threads borrowing connections, or PostgreSQL backends?
2. **What are they waiting for?** Pool connections, row/table locks, I/O, queries, network, or an external service?
3. **Who is holding the resource?** Long-running transactions, expensive SQL, clients failing to return connections, or a mismatch between pool sizing and load?

High connection counts are an **investigation signal**, not proof by themselves of insufficient CPU or RAM.

## 2. Three Queues with Different Meanings

```mermaid
flowchart LR
    A["HTTP request / background job"] --> B["Server / executor queue"]
    B --> C["Borrow JDBC connection"]
    C -->|"Slot available"| D["Connection borrowed"]
    C -->|"No slot"| E["Hikari pending"]
    E --> D
    D --> F["PostgreSQL backend"]
    F -->|"Executing"| G["CPU / buffer / I/O"]
    F -->|"Waiting"| H["Lock / I/O / wait event"]
```

| Layer | Queue / wait metrics | Key takeaway |
| --- | --- | --- |
| HTTP server / executor / message consumer | Requests waiting for a worker; executor queue | Requests may **not have touched the database yet**. |
| HikariCP connection pool | `pending`, connection acquire time, timeouts | Threads have not obtained a connection yet; does not mean they are waiting on row locks. |
| PostgreSQL | `state`, `wait_event_type`, `pg_blocking_pids`, backend count | Backend already has a session, and may be executing SQL or blocked. |

**Example:** A thread waiting in `Hikari pending` does not have an allocated connection yet. It generally will not show up as an `active` backend executing a query. Conversely, a PostgreSQL backend with `state = 'active'` and `wait_event_type = 'Lock'` already holds a connection, but its SQL is blocked by a lock.

There is no single metric named "DB queue length" spanning all three layers. When reporting, always specify **which layer's queue and what unit is being counted**.

## 3. Connection Pool: Active, Idle, Total, Pending

HikariCP manages JDBC connections so the application avoids opening TCP/TLS/authentication connections on every request. A pool tracks the following states:

| Metric | Meaning | What not to infer |
| --- | --- | --- |
| `active` | Connections currently **borrowed** by application code | Does not mean all are running SQL or consuming CPU. |
| `idle` | Connections sitting in the pool available to borrow | Does not guarantee every subsequent borrow is instant if validation/recreation is needed. |
| `total` | Total connections currently held by the pool, usually `active + idle` | Not the total connections across all pods or services. |
| `max` | Configured ceiling for connections in this pool | Not a target you should strive to saturate at `active = max`. |
| `pending` | Threads waiting to borrow a connection from the pool | Not the number of PostgreSQL backends waiting on locks. |
| `acquire time` | Time from requesting to receiving a connection | Not SQL statement execution time. |
| `usage time` | Duration a connection is borrowed before being returned | May include Java work unrelated to SQL. |
| `creation time` | Time to establish a new connection | Increases can stem from network, DB, TLS, authentication, or admission delays. |
| `timeout count` | Connection borrow attempts that exceeded the timeout | Does not prove a DB transaction rolled back. |

In a relatively steady snapshot:

```text
total ≈ active + idle
total <= maximumPoolSize
pending >= 0
```

Gauges sampled asynchronously or while the pool is recreating connections may differ slightly. A pool can still be below `max` while `pending > 0` if creating new connections is slow; therefore do not assume every wait is caused by `max` being too low.

### 3.1. Waiting to Borrow vs. Holding Too Long Are Different Causes

```text
Request A:
  Wait for Hikari connection: 180 ms
  PostgreSQL query:            12 ms
  Return connection
  Serialize JSON:               8 ms

Request B:
  Wait for Hikari connection:   2 ms
  PostgreSQL query:            20 ms
  External HTTP call while holding connection: 900 ms
  Return connection
```

Request A has a high **acquire time** because other connections are busy. Request B has a very large **usage time** because it holds the connection across an HTTP call. Adding an index to cut Query B from 20 ms to 10 ms will not fix the remaining 900 ms.

With Spring `@Transactional`, a connection may be borrowed upon first DB access and held until the transaction finishes. Exact timing depends on the transaction manager, JDBC/ORM, and datasource; observe it via traces rather than equating usage duration with full method execution time.

## 4. Spring Boot, HikariCP, and Micrometer

An illustrative configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/orders
    username: ${DB_USER}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: orders-write
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 3000
      # Enable only temporarily for investigation:
      # leak-detection-threshold: 20000

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      service: orders-api
```

This example assumes the project includes Spring Boot Actuator, Micrometer, a suitable Prometheus registry, and a Spring-managed Hikari datasource. Values `20`, `5`, and `3000 ms` are illustrative only, not universal production defaults. Supply DB credentials via a secret manager or environment variables and restrict access to metrics endpoints.

Common HikariCP/Micrometer meter names:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.max
hikaricp.connections.acquire
hikaricp.connections.usage
hikaricp.connections.creation
hikaricp.connections.timeout
```

In Prometheus, names are typically converted to underscores with timer/counter suffixes, such as `hikaricp_connections_active` or `hikaricp_connections_acquire_seconds_count`. **Inspect the actual exported metrics before building dashboards**, as versions and exporter configurations vary.

At minimum, a pool dashboard should keep **pool + instance/pod** labels. Aggregating across the whole cluster can allow healthy pods to mask one pod with an exhausted pool. Conversely, never use `userId`, email, verbatim SQL, or request ID as metric labels, which cause high cardinality and data exposure risks.

## 5. Prometheus: Queue Length, Wait Time, and Timeout Rate

The following PromQL examples apply only when your exporter emits matching series and label names:

```promql
# Active connections and pending threads per pool.
sum by (pool) (hikaricp_connections_active)
sum by (pool) (hikaricp_connections_pending)

# Active / max ratio across pools; also inspect per pod.
sum by (pool) (hikaricp_connections_active)
/
clamp_min(sum by (pool) (hikaricp_connections_max), 1)
```

Example **average** connection acquire time over 5 minutes:

```promql
sum by (pool) (
  rate(hikaricp_connections_acquire_seconds_sum[5m])
)
/
clamp_min(
  sum by (pool) (
    rate(hikaricp_connections_acquire_seconds_count[5m])
  ),
  0.000001
)
```

That is the **mean**, not p95. Only when the registry enables histograms and the exporter emits `_bucket` series can you compute percentiles:

```promql
histogram_quantile(
  0.95,
  sum by (le, pool) (
    rate(hikaricp_connections_acquire_seconds_bucket[5m])
  )
)
```

A default timer may publish only count/sum/max without buckets. Never plot "p95" using `sum/count`. When quantile SLOs are needed, deliberately enable histograms or SLO buckets and account for cardinality cost.

Example timeout rate if the exporter emits `hikaricp_connections_timeout_total`:

```promql
sum by (pool) (
  rate(hikaricp_connections_timeout_total[5m])
)
```

Counters can reset on restarts, so use `rate`/`increase` rather than raw subtraction across arbitrary samples. Read **timeout rate alongside request throughput, latency, and borrow count** to understand impact; an absolute timeout count is not an error percentage.

## 6. PostgreSQL: Finding Running, Waiting, and Open-Transaction Backends

`pg_stat_activity` provides the database's view of sessions/backends. An account may only see partial details of other sessions without sufficient privileges; monitoring roles are typically granted `pg_read_all_stats` or equivalent per policy.

```sql
SELECT
    pid,
    application_name,
    usename,
    state,
    wait_event_type,
    wait_event,
    clock_timestamp() - backend_start AS connection_age,
    clock_timestamp() - xact_start AS transaction_age,
    clock_timestamp() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY transaction_age DESC NULLS LAST, pid;
```

**Interpreting states:**

- `active`: backend is executing a query; it **may still be waiting** whenever `wait_event_type` is non-null.
- `idle`: session is waiting for a new command. Pools keeping idle connections open is normal; long `connection_age` alone does not prove a leak.
- `idle in transaction`: a transaction is open, but the session is waiting for the client's next command. It can hold row locks, snapshots, or block vacuum.
- `wait_event_type = 'Lock'`: backend is waiting on a lock. `IO`, `Client`, `LWLock`, and `Timeout` have different semantics.
- `query_start` on an idle session typically refers to its last statement; **never treat `query_age` on idle sessions as a currently running query duration**.

Counting states and wait events:

```sql
SELECT state, wait_event_type, COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
GROUP BY state, wait_event_type
ORDER BY sessions DESC;
```

This is a **moment-in-time snapshot**, not a historical histogram. Sample periodically, correlate with application metrics, and avoid holding monitoring transactions open while reading statistics.

### 6.1. Total Connections Differ from One Application's Connections

```sql
SELECT datname, numbackends, xact_commit, xact_rollback, deadlocks
FROM pg_stat_database
WHERE datname = current_database();

SHOW max_connections;
```

`numbackends` is the backend count at the moment of inspection; `xact_commit`, `xact_rollback`, and `deadlocks` are cumulative counters over time (subject to reset), so evaluate trends by computing deltas over a window.

Never compare Hikari active connections on **a single pod** against `max_connections` and assume plenty of room remains. Total potential connections approximate:

```text
Total configured application capacity
≈ Σ(instances in group i × maximumPoolSize of group i)
  + connections from jobs/migrations/admin/other apps
```

PostgreSQL also reserves sessions/slots for administration and internal mechanisms; leave appropriate headroom and measure real resource limits. Enlarging pools across many pods simultaneously can push the DB past the point where it stops accepting new connections.

## 7. Finding Who Blocks Whom with `pg_blocking_pids`

A backend with `wait_event_type = 'Lock'` may be waiting on another transaction. Read-only diagnostic query:

```sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.application_name AS waiting_app,
    waiting.wait_event_type,
    waiting.wait_event,
    clock_timestamp() - waiting.query_start AS waiting_query_age,
    blocker.pid AS blocker_pid,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    clock_timestamp() - blocker.xact_start AS blocker_transaction_age
FROM pg_stat_activity AS waiting
JOIN LATERAL unnest(pg_blocking_pids(waiting.pid))
     AS bp(blocker_pid) ON TRUE
LEFT JOIN pg_stat_activity AS blocker
     ON blocker.pid = bp.blocker_pid
WHERE waiting.datname = current_database()
ORDER BY waiting_query_age DESC NULLS LAST;
```

This constructs the **waiter → blocker** chain. A blocker might be `idle in transaction`, running a different query, or partially hidden under current permissions. Never assume the longest-running blocker is a "hung query"; inspect logs, transaction ownership, and business intent.

**Investigation workflow:**

1. Find abnormally long waiters/locks and identify blockers.
2. Correlate `application_name`/trace IDs to the owning service, job, or transaction.
3. Inspect transaction duration, ORM/JDBC behavior, and `@Transactional` boundaries.
4. Determine why the transaction has not finished: HTTP wait, file processing, expensive SQL, loops, or cleanup bug.
5. Prioritize shedding load and fixing the root cause; terminate queries/sessions only with authorization, evidence, and a rollback/retry handling plan.

Counting backends with wait event `Lock` **does not give an exact FIFO queue**. PostgreSQL uses multiple lock/wait mechanisms; the waiter count in a snapshot is only an estimate of contention at that instant.

## 8. Distinguishing Timeouts That Share the "Slow Request" Symptom

| Timeout | Responsible layer | Meaning |
| --- | --- | --- |
| Hikari `connectionTimeout` | Pool | Thread waited too long to borrow a connection; **SQL may not have been sent**. |
| Driver connection/login timeout | Driver/network | Failed to establish a connection to PostgreSQL within the limit. |
| PostgreSQL `lock_timeout` | Database | Statement waited longer than allowed to acquire a lock. |
| PostgreSQL `statement_timeout` | Database | Statement ran/waited longer than the configured limit. |
| JDBC query/socket timeout | Driver/statement/socket | Driver or network failed to complete the operation within deadline. |
| `idle_in_transaction_session_timeout` | Database/session | Session held an open transaction idle for too long. |
| HTTP/gateway timeout | Web/edge | Client/gateway timed out waiting for a response; DB may still be processing. |

For example, `connectionTimeout = 3000 ms` **does not mean every query must finish within 3 seconds**. It only bounds the wait to borrow a connection from the pool. Conversely, an SQL query completing under `statement_timeout` can still cause an HTTP timeout when combined with queueing or other work.

For write operations, timeouts or disconnects **around `COMMIT`** can create an unknown outcome: the DB may have committed even though the client never received confirmation. Never treat a connection-timeout metric or network error as proof of rollback. Use idempotency keys, authoritative state lookups, and bounded retries aligned with the business protocol.

## 9. Using Little's Law to Estimate, Not Guess Pool Size

Little's Law for a steady-state system:

\[
L = \lambda W
\]

Where `L` is the average number of items in the system, `λ` is the average completion rate, and `W` is the average residence time in the system.

Applied to **connection borrows**, under relatively steady workload:

```text
200 borrows/s × 0.030 s connection hold time
    ≈ 6 connections borrowed on average.

200 borrows/s × 0.250 s connection hold time
    ≈ 50 connections borrowed on average.
```

If a request borrows a connection multiple times, `λ` must count **borrows/s**, not blindly substitute requests/s. This gives an **average**, omitting bursts, tail latency, concurrency limits, and DB capacity; it is not an exact formula for picking `maximumPoolSize`.

Key takeaway: when connection hold time grows from 30 ms to 250 ms, average concurrent connections needed increase over eightfold **even at constant throughput**. Shortening transactions, reducing lock waits, or moving HTTP work outside transactions is often far more effective than increasing pool size.

### 9.1. Diagnostic Matrix

| Observation | First hypothesis to test |
| --- | --- |
| Hikari `pending` high, `active ≈ max`, `usage` time high | Connections held too long; inspect transactions, traces, SQL, and wait events. |
| `pending` high, many PostgreSQL `Lock` waits | Pool exhaustion is a **consequence** of lock contention. |
| `pending` high, `active < max`, `creation` time high | Slow connection setup/validation, DB rejecting connections, network/DNS/TLS issues. |
| Pool has many `idle` connections, yet API is slow | Bottleneck in HTTP executor, business logic, downstream calls, or another SQL query. |
| DB CPU/I/O high, SQL duration rising | Query plan, missing indexes, round-trips, N+1, or saturation from concurrency. |
| `idle in transaction` climbing steadily | Code paths keeping transactions open or failing to clean up properly. |
| `total` high, `pending = 0`, `timeout = 0` | Likely normal connection reuse by the pool. |

## 10. Measuring End-to-End in Java

Measuring only SQL inside JDBC misses time spent in queues, mapping, transaction commits, or external services.

With Micrometer, place a timer in a **separate caller bean** wrapping the Spring `@Transactional`-proxied service call. When the proxy call returns, commit/rollback has normally been handled by the transaction interceptor:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class OrderUseCaseMetrics {
    private final OrderService service;
    private final MeterRegistry registry;

    public OrderUseCaseMetrics(OrderService service, MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
    }

    public OrderResult create(CreateOrderCommand command) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        try {
            OrderResult result = service.create(command);
            outcome = "success";
            return result;
        } finally {
            sample.stop(Timer.builder("app.persistence.usecase")
                .tag("operation", "create-order")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

`OrderService`, `OrderResult`, and `CreateOrderCommand` are illustrative application types. A timer **inside the `@Transactional` method body** does not necessarily include commit, because the transaction interceptor can commit **after the method body returns**.

A useful trace isolates:

- Time spent waiting in HTTP/executor queues.
- Time spent borrowing a Hikari connection.
- Time spent executing SQL on the DB, including lock/I/O waits.
- Time Java holds the connection without running SQL.
- Time spent on commit/rollback, mapping, and downstream calls.

Never put `requestId`, `accountId`, emails, or SQL containing sensitive values into metric labels. Detailed investigative context belongs in traces and logs with controlled access and retention.

## 11. Designing Impact-Driven Dashboards and Alerts

A dashboard should include, broken down by **pod + pool**:

1. Request rate, p50/p95/p99, and HTTP error/timeout rate.
2. Hikari `active`/`idle`/`total`/`max`/`pending`.
3. Acquire/usage/creation duration and connection timeout rate.
4. PostgreSQL session count, `idle in transaction`, active wait events, and blockers/waiters.
5. SQL duration, SQL calls/request, transaction age, lock waits, deadlock rate, CPU/I/O.
6. Deploy markers, pod count, autoscaling, connection limits, and failover status.

Example **alert rules requiring calibration to SLOs**:

| Combined signals | Action |
| --- | --- |
| Sustained `pending > 0` **and** rising acquire p95/timeouts | Investigate pool saturation or connection creation immediately. |
| Sustained `active ≈ max` **and** rising usage time | Find transactions/SQL holding connections too long. |
| Long-lived `idle in transaction` sessions with lock blockers | Identify owner and why transactions are not closing. |
| PostgreSQL sessions near limit while multiple pods scale pools up | Review cluster-wide connection budget and protect admin headroom. |
| Latency rises post-deploy with higher lock waits/usage duration | Compare transaction boundaries and SQL before vs. after deploy. |

A brief `pending > 0` spike lasting a few seconds does not confirm an incident. Conversely, `pending = 0` does not mean the system is fast if requests have not reached the pool yet or already borrowed connections are blocked on locks.

## 12. Runbook When Hikari Pending Rises

**Step 1 — Confirm impact.** Record timestamps, service version, request rate, p95/p99, timeouts, affected pools/pods, and any concurrent deploy, batch job, or failover.

**Step 2 — Check who holds connections.** Compare `active`/`max` and usage duration. If usage is high while SQL spans are short, check for `@Transactional` wrapping HTTP/network/file I/O, unclosed JDBC streams, stuck threads, JVM GC pauses, or long loops inside transactions. Hikari leak detection is only a diagnostic aid: a valid long transaction can also trigger warnings without proving a permanent leak.

**Step 3 — Inspect PostgreSQL.** Run the read-only queries from Sections 6–7 to find lock waiters and blockers, `idle in transaction` sessions, query ages, and wait events. If no locks are blocking, check I/O, CPU, SQL plans, and connection creation times.

**Step 4 — Mitigate impact.** Throttle request/job concurrency, prevent retry storms, and fix lock-holding transactions. Do not blindly raise pool sizes when the DB is overloaded or near backend limits. Never terminate sessions based solely on transaction age; confirm authorization, business operation in flight, and rollback/reconciliation plans.

**Step 5 — Verify recovery.** Re-measure under the same workload: pending, acquire/usage p95, timeouts, DB lock waits, query latency, request throughput, and error rate. Document root cause, code/config changes, and regression tests.

```mermaid
flowchart TD
    A["Pending / acquire latency rising"] --> B{"Active near max?"}
    B -- "No" --> C["Check creation, network, and DB admission"]
    B -- "Yes" --> D{"Usage time high?"}
    D -- "No" --> E["Inspect bursts, scheduling, and concurrency limits"]
    D -- "Yes" --> F{"High DB lock waits?"}
    F -- "Yes" --> G["Find blockers and long transactions"]
    F -- "No" --> H["Check SQL/I/O, HTTP in transaction, leaks, N+1"]
    C --> I["Fix root cause and re-measure"]
    E --> I
    G --> I
    H --> I
```

## 13. Load Tests to Reproduce Root Causes

**Experiment A — Pool exhaustion:** In a test environment, configure a small pool (`maximumPoolSize = 2`), have two workers borrow and hold connections on a bounded barrier. A third worker waits. Observe `pending`, acquire duration, and timeouts; after releasing connections, waits drop. The third thread does not necessarily show up as a PostgreSQL backend.

**Experiment B — Lock contention:** On a test DB, open session A, `BEGIN`, and update a row; hold transaction A via a barrier. Session B attempts to update the same row. Observe `wait_event_type = 'Lock'` and `pg_blocking_pids` from a third session. Then commit/roll back A, unblock B, and clean up both transactions. While B waits on the lock, Hikari `pending` may still be 0 if pool slots remain.

```sql
-- Session A, ONLY for test PostgreSQL.
BEGIN;
UPDATE wallet_account SET balance = balance - 1 WHERE id = 1;
-- Hold transaction with test barrier; do not commit immediately.

-- Session B, independent connection.
BEGIN;
UPDATE wallet_account SET balance = balance + 1 WHERE id = 1;
-- Waits on lock from A. Use session C to inspect pg_stat_activity.
```

**Experiment C — Holding connection outside SQL:** A service runs a quick query inside a transaction and then waits on a bounded barrier while the transaction stays open. Usage duration rises while SQL time stays short; PostgreSQL may report `idle in transaction`. Move non-DB work outside the transaction and re-measure.

**Experiment D — Slow connection creation:** In an isolated environment, simulate slow network or DB connection acceptance. Observe creation duration, active below max, positive pending, and connection-establishment errors. Never alter PostgreSQL limits or deliberately exhaust connections in production.

To test race/concurrency conditions reliably, use latches/barriers with finite timeouts, give each worker its own transaction/connection, and clean up with `try-with-resources` or Spring lifecycle mechanisms; never use arbitrary sleep durations and assume you reproduced exact scheduling.

## 14. Practice Lab: Analyzing a `POST /orders` Incident

**Context:** A system runs 3 Java pods, each configured with Hikari `maximumPoolSize = 20`. After a deploy, API p95 spikes, all three pools report `active = 20`, `pending` is high, and several connection borrows time out. PostgreSQL CPU does not increase proportionally.

**Tasks:**

1. Diagram the three independent queues: HTTP/executor, Hikari pending, and PostgreSQL backends waiting on locks/I/O; list metrics for each layer.
2. Enable Micrometer/Hikari metrics in a test environment and verify actual meter names on the exporter endpoint.
3. Chart active/max, pending, acquire/usage time, and timeout rate per pod and pool; avoid aggregating away a single degraded pod.
4. Use `pg_stat_activity` to count active/idle/idle-in-transaction sessions; find `Lock` waits and blockers via `pg_blocking_pids`.
5. Reproduce pool exhaustion with a 2-connection pool and confirm the progression of pending and timeouts.
6. Reproduce lock contention in PostgreSQL; explain why an active backend can wait on a lock while CPU stays low.
7. Apply `L = λW` for 200 borrows/s at 30 ms and 250 ms hold times. Explain the limits of this estimate.
8. Propose transaction/query/concurrency fixes before raising pool size; list conditions needed to prove the DB can handle more connections.
9. After fixing, re-measure p95/p99 latency, timeouts, pending, usage, wait events, CPU/I/O, and throughput at the same load.
10. Draft a runbook specifying alert triggers, read-only investigative SQL, approval owners for session intervention, and recovery criteria.

**Verification Table**

| Scenario | Expected outcome |
| --- | --- |
| Pool exhausted while other queries stay fast | `pending` and acquire duration rise before new requests execute SQL. |
| Row lock contention with free pool slots | Backends wait on `Lock`; pending may stay at 0. |
| Transaction holds connection across HTTP call | Usage duration exceeds SQL duration; `idle in transaction` may appear. |
| Hikari connection timeout | Pool timeouts rise; do not assume DB statement timed out. |
| Raising pool size across all pods | Potential total connections rise; must re-measure throughput and DB contention. |
| Shortened transactions | Usage time, average active, pending, and request latency drop under the same load. |

**Self-Assessment Questions**

1. Why might a `pending` Hikari thread not appear as an active backend in PostgreSQL?
2. How does Hikari `active` differ from `active` in `pg_stat_activity`?
3. How does `idle` differ from `idle in transaction` regarding locks and vacuum?
4. Distinguish `acquire duration` and `usage duration` with two practical examples.
5. Why is `sum/count` on the acquire timer the mean rather than p95?
6. What configuration/metrics are required to compute p95 with `histogram_quantile`?
7. At 200 borrows/s and 250 ms average hold time, roughly how many connections are borrowed concurrently?
8. Why can enlarging the pool make lock contention worse?
9. How do Hikari `connectionTimeout` and PostgreSQL `statement_timeout` differ?
10. If a connection drops during commit, can you rely on a timeout metric to claim it rolled back?
11. Why is the sum of three pods' pools not the total connection count in PostgreSQL?
12. What must be verified before manually terminating a backend with a long-running transaction?

## Key Takeaways

**Observing connections means watching borrowing, holding, and returning.** Hikari `active/idle/pending` and acquire/usage durations reflect pool health; PostgreSQL `pg_stat_activity` and `pg_blocking_pids` show sessions executing, waiting on locks, or holding open transactions. Application queues, pool queues, and database resource waits **are not the same queue**.

In Java applications, correlate metrics with SQL traces, transaction boundaries, lock/I/O stats, and SLOs. **Fix whatever is keeping connections held or causing database waits before enlarging pools or hardware.** Test under representative load, align timeouts and retries with business semantics, and intervene on sessions only under safe procedures so a performance incident never turns into a data-consistency failure.
