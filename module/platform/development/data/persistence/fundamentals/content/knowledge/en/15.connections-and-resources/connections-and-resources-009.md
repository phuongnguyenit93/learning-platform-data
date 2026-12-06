# Detecting Connection Leaks and Unreleased Resources

## Learning Objectives

After this lesson, learners can:

- Explain the lifecycle of `Connection`, `PreparedStatement`, `ResultSet`, and persistence resources in Java applications, including when using a connection pool.
- Distinguish **actual resource leaks**, **holding resources too long**, **undersized pools**, and **slow queries** using observable evidence.
- Use `try-with-resources`, `commit`/`rollback`, and transaction managers to close resources on both success and failure paths.
- Read pool metrics, leak detection warnings, PostgreSQL session state, and trace info to locate where connections are held.
- Design controlled tests, monitor performance, and avoid leaking sensitive information in logs.

## 1. Why Can One Unreturned Connection Make a Service Unresponsive?

A Java API handling orders usually borrows a JDBC connection from a **connection pool**, executes SQL, and then returns the connection for other requests to use. Suppose the pool has at most 20 connections. If 20 requests borrow connections without returning them, the 21st request must wait; upon exceeding the wait timeout, the pool may throw an error even though PostgreSQL is still running normally.

This is a critical issue in the **Connections and Resources** section of the `DATA_PERSISTENCE_FUNDAMENTALS` module: designing Java persistence boundaries encompasses transaction management, connection errors, queries, indexes, concurrency, durability, and performance. A system that stores data accurately still cannot serve traffic if it exhausts its resources to connect to the database.

A **connection leak** in application terms is borrowing a connection and losing the path that returns it to the pool once work finishes. A **resource leak** is broader: failing to close result sets, statements, streams, sessions, or other bounded-lifetime resources. Leaks can accumulate slowly over thousands of requests before surfacing as timeouts.

```mermaid
flowchart LR
    A[Java Request] --> B[Borrow Connection]
    B --> C[SQL + process results]
    C --> D[Close ResultSet / Statement]
    D --> E[Close logical Connection]
    E --> F[Return to pool]
    C -. Forgot cleanup .-> G[Connection held]
    G --> H[Pool exhausted / requests wait]
```

### What Does `close()` on a Pooled Connection Mean?

On a `Connection` created directly by `DriverManager`, `close()` normally closes the physical connection resource. With a pool such as HikariCP, `close()` on the **connection proxy** typically means **returning the logical connection to the pool**, allowing the physical connection to be reused or replaced if no longer valid.

Applications should **close the exact connection they borrowed** per the `DataSource` contract. Never store a `Connection` object in a static variable, singleton, cache, or `ThreadLocal` lacking clear lifecycle management. The pool is responsible for reusing sockets and physical connections.

## 2. Leaks, Long Holds, Slow Queries, and Undersized Pools: Symptoms Can Look Identical

Seeing `activeConnections = maximumPoolSize` alone is insufficient to conclude code has a leak.

| Situation | Nature | Signals to investigate |
| --- | --- | --- |
| **Actual leak** | Fails to return resource along a code path | Active connections do not drop after requests/jobs finish; recurring borrow stack traces |
| **Holding connection too long** | Code eventually closes, yet performs HTTP, I/O, or heavy work while borrowed | High usage duration; leak warnings may be followed by messages that the connection was returned |
| **Slow queries / lock waits** | Connections are genuinely serving or waiting on the database | `pg_stat_activity` shows active queries/lock waits; SQL latency rises |
| **Undersized pool under peak load** | Many requests legitimately need connections simultaneously | Pending rises during load spikes then drops; no cumulative held-connection buildup across waves |
| **Network/DB unavailability** | Cannot open/validate/maintain connections | Connect timeouts, TLS/TCP errors, pool fails to create connections |
| **Dangling transaction** | `BEGIN` without `COMMIT`/`ROLLBACK` | Prolonged `idle in transaction`, potentially holding locks or snapshots |

An **idle connection in the pool** is a physical connection that may still appear in PostgreSQL yet is not currently borrowed by the application. An **active/borrowed connection in the pool** is not necessarily running SQL; conversely, PostgreSQL's `state = 'active'` only indicates a backend currently executing a command. Correlate data from **both ends**.

Unclosed result sets or statements can retain cursors, memory, and driver/backend resources. Closing a connection sometimes cleans those up indirectly, yet should never be treated as a contract replacing proper per-resource closing by ownership.

## 3. JDBC Mistakes That Easily Cause Leaks

### 3.1. Closing Only on the Success Path

```java
// BAD EXAMPLE: do not use in applications.
public String findEmailBad(DataSource dataSource, long id)
        throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement statement = connection.prepareStatement(
            "SELECT email FROM customer WHERE id = ?");
    statement.setLong(1, id);
    ResultSet rows = statement.executeQuery();
    String result = rows.next() ? rows.getString(1) : null;
    rows.close();
    statement.close();
    connection.close();
    return result;
}
```

If `prepareStatement`, `executeQuery`, `next`, or the mapper throws an exception, `close()` at the end of the method never executes. If `prepareStatement` fails, the statement does not even exist to close, while the connection was already borrowed. The garbage collector does not provide deterministic enough cleanup timing to replace `close()`.

### 3.2. Early Returns and Exception Exits

```java
// BAD EXAMPLE: return skips close; Statement is not retained to be closed either.
Connection connection = dataSource.getConnection();
ResultSet rows = connection.createStatement()
        .executeQuery("SELECT id FROM customer WHERE active = true");
if (!rows.next()) {
    return Optional.empty();
}
connection.close();
```

Every branch—`return`, `throw`, timeouts, invalid-data handling, request cancellations, or exceptions during rollback—must have a path to release resources.

### 3.3. Other Causes

- Calling `setAutoCommit(false)` and skipping `commit`/`rollback` on error; transactions or locks may remain open.
- Returning a `ResultSet`/`Stream` from a method without defining who closes it and when.
- Opening a connection before calling HTTP, sending email, processing large files, or waiting on locks: **long holds** can exhaust the pool even if `close()` eventually runs.
- Placing a connection in `ThreadLocal` without calling `remove()` when a thread pool reuses threads.
- Calling `dataSource.getConnection()` directly inside a Spring service and assuming the transaction manager will clean up every manually opened connection.
- Closing resources at the end of a loop while a `continue`/`break` or exception skips cleanup.

## 4. Closing Properly with `try-with-resources`

### 4.1. Read-Only Queries

Java closes resources declared in `try-with-resources` in **reverse order**, even on `return` or exceptions. If closing a secondary resource also throws, Java can preserve that error as a **suppressed exception** instead of masking the original error.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record Customer(long id, String email) {}

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Customer> findById(long id) throws SQLException {
        String sql = "SELECT id, email FROM customer WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Customer(
                        rows.getLong("id"),
                        rows.getString("email")));
            }
        }
    }
}
```

The release order is `ResultSet` → `PreparedStatement` → `Connection`. Even when no customer is found, the connection is still returned.

**Ownership:** whichever component directly borrows a connection must ensure its return, unless responsibility is transferred via an API with an explicit contract. Never arbitrarily close a connection supplied and still managed by a transaction manager inside a child repository.

### 4.2. Multi-Step Transactions

`try-with-resources` guarantees the connection closes, yet the transaction must still be ended intentionally via `commit` or `rollback`. Example of two SQL statements on the same connection:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferRepository {
    private final DataSource dataSource;

    public TransferRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long from, long to, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || from == to) {
            throw new IllegalArgumentException("Invalid transfer");
        }
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int debited;
                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE account SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, from);
                    debit.setBigDecimal(3, amount);
                    debited = debit.executeUpdate();
                }
                if (debited != 1) {
                    throw new SQLException("Source missing or insufficient balance");
                }
                int credited;
                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE account SET balance = balance + ? WHERE id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, to);
                    credited = credit.executeUpdate();
                }
                if (credited != 1) {
                    throw new SQLException("Destination account not found");
                }
                connection.commit();
            } catch (SQLException | RuntimeException original) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    original.addSuppressed(rollbackError);
                }
                throw original;
            }
        }
    }
}
```

The example assumes table `account(id, balance)` and focuses on resource lifecycles rather than a complete transfer system design. Real systems also need concurrency control, idempotency, deadlock handling, and additional constraints. Pool proxies normally restore attributes such as `autoCommit` upon connection return; with other transaction managers, follow their specific contracts.

### 4.3. ResultSet and Streaming Reads

A `ResultSet` can hold a cursor, network buffers, connection, and transaction until reading completes. Never return a `ResultSet` directly to an HTTP controller hoping another layer will close it automatically. With ORM streams, the **consumer** must know who closes them.

```java
public long countActiveCustomers(DataSource dataSource) throws SQLException {
    String sql = "SELECT id FROM customer WHERE active = true";
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql);
         ResultSet rows = statement.executeQuery()) {
        long count = 0;
        while (rows.next()) {
            count++;
        }
        return count;
    }
}
```

This is purely a resource-lifecycle illustration; to count rows in practice, `SELECT COUNT(*)` is usually more efficient. For large datasets, inspect fetch size, server-side cursors, cancel/timeouts, and specific JDBC driver behavior.

## 5. Spring/JPA: Resource Boundaries Are Transaction Boundaries

Spring Data JPA typically uses a framework-managed `EntityManager`, JDBC connection, and transaction. Example:

```java
@Service
public class OrderQueryService {
    private final OrderRepository orderRepository;

    public OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    public List<OrderSummary> findRecent(long tenantId) {
        return orderRepository.findRecentSummaries(tenantId);
    }
}
```

This is a structural example with hypothetical repository/projection types. `@Transactional` takes effect when the call passes through the Spring-configured transaction interceptor/proxy. Internal calls via `this.method()` can **bypass the proxy**, meaning the annotation does not establish the expected boundary.

Scenarios to watch carefully:

- **JPA streams:** with repositories returning `Stream<T>`, consume and close the stream inside the open transaction; e.g., `try (Stream<Order> rows = repository.streamBy...) { ... }`. Never return a live stream to an HTTP layer lacking closing responsibility.
- **Lazy loading:** reading lazy associations after the context closes can throw errors. Extending transactions across response rendering to treat the symptom can keep resources held too long. Prefer DTOs, projections, or proper fetch plans.
- **Open Session in View:** the persistence context may stay open until response rendering. Do not assume it always holds a JDBC connection the entire time: measure actual borrow/return timing.
- **Async/reactive:** do not assume the caller thread's transaction context propagates to `@Async` tasks; R2DBC has its own reactive resource and transaction management and does not use blocking JDBC patterns.
- **Manual JDBC inside transactions:** prefer Spring-managed APIs like `JdbcTemplate` to join an existing transaction rather than manually borrowing a second connection and leaving resources unowned.

A transactional method should mainly perform work needing the database. HTTP calls, sending emails, sleeping for retries, or large file processing inside transactions can exhaust the pool even if every branch eventually closes its connection.

## 6. Pool Metrics: Read Together, Do Not Infer from One Number

| Metric | Meaning | Signal worth investigating |
| --- | --- | --- |
| **Active / in-use** | Connections currently borrowed by app | Stays near max long after traffic drops |
| **Idle / available** | Connections ready to lend | Sustained at 0 while active is at max |
| **Pending / awaiting** | Requests/threads waiting to borrow | Grows steadily, causing acquisition timeouts |
| **Acquire duration** | Wait time to obtain a connection | p95/p99 spikes during pool contention |
| **Usage duration** | How long caller holds connection | p95/p99 rises on long SQL/transactions or non-DB holds |
| **Creation failures/timeouts** | Errors creating/borrowing connections | May indicate DB, network, or authentication issues |

Example for a pool with max 10 connections:

| Timestamp | Active | Idle | Pending | Preliminary interpretation |
| --- | ---: | ---: | ---: | --- |
| 09:00, low load | 2 | 8 | 0 | Normal |
| 09:01, batch runs | 10 | 0 | 12 | Pool busy; could be legitimate load or slow SQL |
| 09:02, batch finishes | 3 | 7 | 0 | Connections returned; points toward peak load/long hold |
| 09:20, low traffic | 10 | 0 | 18 | Suspected leak, dangling transaction, or prolonged backend slowdown |

**No single active threshold proves a leak.** Correlate at the same timestamp with throughput, request volume, query latency, and connection hold times.

### Example HikariCP Configuration in Spring Boot

```yaml
spring:
  datasource:
    hikari:
      pool-name: order-pool
      maximum-pool-size: 20
      connection-timeout: 3000
      leak-detection-threshold: 10000
```

Values are illustrative, not default recommendations for all environments. `leak-detection-threshold` is the duration (ms) a connection is borrowed before HikariCP logs a warning for an **apparent/possible leak**; `0` disables it. Warnings **do not prove with certainty** that a connection is lost forever. If the connection is later returned, HikariCP may log that a previously flagged connection was returned.

Leak detection stack traces normally show where the connection was **borrowed**, so combine them with request traces, SQL timings, and transaction boundaries to find where it is held long. With Micrometer/Spring Boot Actuator metrics enabled, observe the `hikaricp.connections` family covering active, idle, pending, acquire, and usage; check exact metric/tag names in your deployed version. Secure actuator endpoints so internal operational details are not publicly exposed.

## 7. Tracing Connections on the PostgreSQL Side

### Tagging Application Identity

A PostgreSQL backend can originate from a web service, batch job, admin tool, or another microservice. Configure an appropriate `application_name` on the JDBC driver/connection pool to distinguish services or instances. Never put passwords, tokens, customer emails, or sensitive data in the identifier.

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    backend_start,
    xact_start,
    state_change,
    now() - xact_start AS transaction_age,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY xact_start NULLS LAST, state_change NULLS LAST;
```

Database privileges may restrict visibility into other sessions. The `query` field sometimes contains sensitive literals, so restrict read permissions and mask data before sharing logs or snapshots.

| PostgreSQL state | Meaning to inspect |
| --- | --- |
| `active` | Backend is executing SQL; if prolonged, check execution plan, I/O, lock waits |
| `idle in transaction` | Transaction not ended yet session is not running SQL; may hold snapshots/locks and block VACUUM |
| `idle` | Backend is idle; quite possibly a healthy physical connection sitting in the pool |
| `wait_event_type = 'Lock'` | Likely blocked by another transaction; find the blocker before enlarging the pool |

To find backends waiting on locks:

```sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.wait_event_type = 'Lock'
ORDER BY a.xact_start NULLS LAST;
```

Never automatically invoke `pg_terminate_backend()` simply because a session is old: it could kill legitimate work. First identify the owner, transaction age, active operation, and incident response policy.

### Why Counting Backends Does Not Equal Counting Borrowed Connections

A pool may maintain 15 physical connections while only 2 are borrowed by the application; PostgreSQL still displays 15 backends, 13 of which are `idle`. Conversely, Java may have borrowed a connection for CPU work before sending SQL, making the backend look `idle`. The database also serves multiple instances and pools. Therefore, correlate `application_name`, per-pool borrowed counts, and borrow/return telemetry.

## 8. Procedure for Investigating Connection Borrow Timeout Incidents

Suppose the API starts reporting "Connection is not available, request timed out" a few minutes into a batch run:

1. **Confirm failure site:** record timestamp, pool name, and request; distinguish **connection borrow** timeouts from SQL or commit timeouts.
2. **Capture simultaneous metrics:** active, idle, pending, acquire/usage durations, throughput, connection creation failures, DB CPU/I/O, and total backends.
3. **Group leak detection warnings:** match borrow stack traces with requests and verify whether connections were eventually returned.
4. **Check long transactions:** inspect `pg_stat_activity`, `pg_blocking_pids()`, and traces; distinguish SQL/lock waits from HTTP calls or CPU work while holding connections.
5. **Inspect suspect code:** look for early returns, statement creation exceptions, mapper failures, streaming, rollbacks, timeouts, and cancellations.
6. **Reproduce in tests:** use bounded load and specific failure paths to verify whether the pool recovers after work finishes.
7. **Re-measure after fixing:** compare p95 acquire/usage, pending, timeouts, and leak warnings over a representative workload window.

```mermaid
flowchart TD
    A[High pending / Acquire timeout] --> B{Active at max?}
    B -->|No| C[Check connection creation, DB, and network]
    B -->|Yes| D[Measure usage time and SQL/lock waits]
    D --> E[Borrow stacks and leak detection]
    D --> F[PostgreSQL state, traces]
    C --> G[Fix root cause]
    E --> G
    F --> G
    G --> H[Re-run failure path, measure pool recovery]
```

These steps gather evidence rather than automatically blaming a leak whenever active is high. Slow queries, lock waits, HTTP-waiting requests, and genuine leaks can occur together.

## 9. Testing Leaks on Failure Paths

A test exercising only successful repository calls rarely catches a connection left behind on a rare branch. Cases to include:

| Scenario | Trigger | What to verify |
| --- | --- | --- |
| Query returns 0 rows | Early `return` | Result set, statement, connection are all closed/returned |
| Bad SQL or constraint violation | `SQLException` on execution | Cleanup runs, transaction rolls back, connection returned |
| Mapper/parser failure | Runtime exception after opening result set | Resources close and original error is preserved |
| Client cancels request | Mid-stream or mid-SQL | Cancel/timeout policy applies and resources are released |
| Transaction waiting on lock | Lock wait or deadlock | Distinguish genuine wait from leak; rollback after error |
| Long batch | Connection borrowed for minutes | Measure hold time and move non-DB time outside where possible |

In direct JDBC, you can use a `DataSource`/`Connection` wrapper counting borrows and closes, or observe the `active` metric once all work finishes. Do not assert PostgreSQL backend count drops to 0, because pools keep `idle` physical connections for reuse.

When mocking, tests must verify **failure behavior**: `executeQuery()` throwing still returns the connection; mapper errors still close statement/result set; commit failures roll back cleanly and release resources. Tests mocking only the happy path prove nothing about leak resilience.

In an isolated integration environment, cap the pool at 2 connections and run a bounded set of requests covering error paths. After all futures/threads deterministically finish, **borrowed** connections must return to normal. Use latches or synchronization primitives when testing race conditions; do not rely solely on `Thread.sleep` and lucky thread scheduling.

## 10. Pool Size and Connection Hold Time

Too small a pool makes requests wait even without leaks. Too large a pool can push PostgreSQL toward `max_connections`, raising backend memory, context switching, and lock contention. **Increasing `maximumPoolSize` does not fix a leak**; it merely delays when all slots fill up.

An estimate under fairly steady load using Little's Law:

\[
L \approx \lambda \times W
\]

Where:

- `L` is the average number of borrowed connections;
- `λ` is the rate of work units actually needing the DB per second;
- `W` is the average **connection borrow duration** in seconds.

For example, 100 DB work units/second averaging 0.1 seconds hold time yields roughly 10 active borrowed connections on average. This is only an **average estimate**, not an exact pool-size calculation. Bursts, p95/p99 tail latencies, lock waits, instance counts, batches, and actual DB capacity all matter.

| Mechanism | Role | Does not replace |
| --- | --- | --- |
| Pool `connectionTimeout` | Limits time waiting to borrow | Cleaning up connections held by code |
| `maxLifetime` | Caps physical connection age before replacement when possible | Does not immediately kill in-use connections, does not fix leaks |
| `idleTimeout` | Evicts excess idle physical connections per pool policy | Does not end active transactions |
| Statement/query timeout | Limits SQL execution duration | Does not force callers to close connections |
| Transaction timeout | Bounds transaction duration per framework/DBMS | Does not replace cleanup of manually opened resources |
| Leak detection | Alerts when connections are held beyond threshold | Does not conclusively prove a leak or fix code |

Budget **total connections across all instances, batches, migrations, and admin tools** against DB capacity. On SQL timeout, Java must still finish the transaction and release resources; timeout does not mean resources clean themselves up automatically.

## 11. Scenario: Pool Exhaustion After Integrating an External Service

An order service has a pool of 20 connections. Before a release, order updates and commits took ~40 ms. After the release, a developer called a shipping carrier HTTP API inside a `@Transactional` service method; the call occasionally took 3 seconds.

```text
09:00  Stable throughput; fast DB updates
09:01  Hikari active = 20, idle = 0, pending rising
09:02  Some requests hit connection acquire timeouts
09:03  Leak detection logs borrow stack trace
09:04  Connections gradually return after HTTP finishes
```

**Assessment:** this is likely **holding connections too long**, because connections eventually return. Even so, the pool exhausts under load. Verify when the connection is actually borrowed: in some JPA/transaction manager setups, transaction start differs from JDBC connection acquisition.

**Remediation:** if business rules allow, separate the HTTP call from the connection/transaction-holding segment, commit DB changes in a short transaction, and coordinate cross-step state via idempotency or an outbox if post-commit processing must be guaranteed. Set HTTP timeouts, separate retries, and avoid holding row locks/connections over network waits.

If warnings appear at the same borrow site with **no return events**, and pool active stays stuck even after jobs finish, prioritize finding the code path skipping cleanup.

## 12. Self-Check Questions

**Question 1.** A pool holds 15 physical connections, PostgreSQL shows 15 `idle` sessions, yet HikariCP reports only 2 active connections. Can we conclude 13 connections leaked?

**Question 2.** A JDBC method executes `return` right after `ResultSet.next()` returns `false`, while `Connection.close()` sits at the bottom of the method. What causes the leak and how do we fix it?

**Question 3.** HikariCP warns of a possible connection leak after 10 seconds; 5 seconds later it logs the connection was returned. Is a leak proven? What else should be measured?

**Question 4.** Pool slot exhaustion can result from an 8-second slow query or an exception branch forgetting `close()`. List evidence to distinguish them.

**Question 5.** A PostgreSQL backend stays in `state = 'idle in transaction'` for several minutes. Why investigate even though no SQL is running?

**Question 6.** Raising the pool from 20 to 100 temporarily reduced timeouts before exhausting again. What might be wrong, and why can raising the pool alone overload the database?

### Suggested Answers

1. **No.** `idle` sessions can be pooled connections waiting for reuse. Inspect active/usage/pending metrics and actual requests.
2. `return` bypasses `close()`, leaving connection/statement/result set open. Put method-owned resources in `try-with-resources`.
3. The warning only says the connection was held past threshold; the follow-up log shows it **returned to the pool**. Measure transaction/SQL/HTTP durations, p95 usage, and pending counts.
4. Slow queries usually show high SQL execution time or query/lock waits in PostgreSQL and return once done. Leaks keep connections active after jobs finish, with matching borrow stacks and missing cleanup branches. Check both ends.
5. Open transactions can hold snapshots, locks, or other resources affecting VACUUM and writers; the connection may also remain borrowed, shrinking available slots.
6. A larger pool may simply provide more room for leaks to accumulate; more backends also raise DB memory and contention. Fix cleanup paths/shorten hold times first, then load-test to choose pool size.

## 13. Implementation Checklist in Java Applications

- [ ] Every `Connection` borrowed directly by code has a close/return path on success, early return, exception, and cancellation.
- [ ] `ResultSet`, `PreparedStatement`, `Stream`, and sessions have clear owners and closing points.
- [ ] Transactions explicitly `commit`/`rollback` and are never held open while waiting on HTTP or prolonged file processing.
- [ ] Spring/JPA/JDBC boundaries are consistent; live connections are never kept in singletons, caches, or thread pools lacking cleanup.
- [ ] Active, idle, pending, acquire/usage latency, timeouts, and total connections across all instances are monitored.
- [ ] Leak detection has a meaningful threshold; warnings are correlated against connection-returned logs.
- [ ] On pool exhaustion, inspect slow queries, `pg_stat_activity`, lock waits, and `idle in transaction` before jumping to conclusions.
- [ ] Configure timeouts and post-timeout cleanup; retry strictly at transaction scope without duplicating external side effects.
- [ ] Test exception paths, mapper errors, and request cancellation using controlled synchronization.
- [ ] Never log credentials, sensitive SQL, or personal data to public logs/metrics/traces.
- [ ] Size pools based on measured load and system-wide connection budgets.

**Remember:** pool exhaustion is a **symptom**. Concluding a leak requires evidence that a connection or resource was borrowed and **not returned per its lifecycle**; slow queries, long transactions, and high load can look identical. In Java persistence, **clear ownership, `try-with-resources` or transaction managers**, pool metrics, database observability, and failure-path testing allow you to pinpoint and fix issues with solid evidence.
