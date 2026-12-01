# Timeouts, Query Cancellation, and Classifying Retryable Errors

An API request calls the database to read an order. The query runs longer than expected, the user closes the screen, or the gateway times out. The application must decide: keep waiting, cancel the statement, close the connection, roll back the transaction, or retry?

These are distinct decisions. **A timeout does not equal cancellation; cancellation does not equal rollback; and having retryable errors does not mean every error that just occurred should be retried.**

An application SQL layer must coordinate three mechanisms:

1. **Time limits:** set deadlines for requests, pool acquisition, connection/login, statements, lock waits, and network I/O.
2. **Controlled cancellation:** when results are no longer needed, ask the driver/database to halt work, free resources, and resolve the transaction according to its actual state.
3. **Error classification:** retry only recognized transient errors, on safe operations, with bounded attempts and total time budgets—never loop endlessly or cause duplicate side effects.

This lesson belongs to the **SQL in Applications** chapter of the **Database SQL** module, focusing on JDBC/Spring and important differences across PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, and SQLite.

> Timeout values in examples illustrate configuration only. Property names, units, scopes, and timeout behaviors depend on your driver, connection pool, framework, DBMS, and version. Check documentation for your exact runtime version and test in a dedicated environment.

## 1. Distinguishing Timeouts, Cancellation, and Retries

| Concept | Meaning | What it does not guarantee |
|---|---|---|
| **Timeout** | A time limit expired | Does not prove the server stopped the query or rolled back the transaction |
| **Cancellation** | Requesting a running operation to stop | Does not guarantee the request reaches the server before the query finishes |
| **Retry** | Re-running an operation after a classified error | Does not guarantee the previous attempt failed to commit or is safe to repeat |

For example: an application sends a payment command inside a transaction. The server commits successfully, yet the network drops before the reply arrives. The driver reports a connection error. The application does not know whether the command committed. Re-sending without an idempotency key or deduplication can create **a double payment**.

### 1.1. Timeouts Occur at Multiple Layers

```text
Client / HTTP request
       |
       | Request deadline
       v
Application service
       |
       | Connection-pool acquisition timeout
       v
Connection pool
       |
       | Connect / login timeout
       v
Network + database authentication
       |
       | Statement / query timeout
       v
Database execution
       |
       | Lock wait timeout
       v
Locks, storage, CPU, other transactions
       |
       v
Response travels back to application
       |
       | Network read / socket timeout
       v
HTTP response
```

A request can fail at any layer. Setting a JDBC statement timeout does not cap waiting to borrow a connection from the pool; setting an HTTP timeout does not automatically cancel running SQL.

### 1.2. A Timeout Does Not Prove Whether Data Changed

An `UPDATE` may complete before the deadline, be canceled by the server, complete while its response drops, time out waiting on a lock, or roll back due to another error in the transaction.

Therefore, a "query timeout" log alone is not enough to conclude data stayed untouched. You must check **the execution phase where the error happened, transaction state, and outcome verification**.

## 2. Timeout Types to Recognize

### 2.1. Request Deadline / End-to-End Timeout

This is the total maximum time a request is allowed before the application must return a result or error to the client.

Example:

| Phase | Illustrative budget |
|---|---:|
| Acquire connection from pool | 300 ms |
| Connect/login if opening new connection | 500 ms |
| Database query | 1,200 ms |
| Result processing | 400 ms |
| Serialize/send response and headroom | 600 ms |
| **Total** | **3,000 ms** |

Steps do not always add up linearly; the pool may hand out an already-open connection or a request may run multiple sequential queries. The table illustrates **budgeting** so one query cannot consume the entire budget.

If a request has deadline `D`, when starting a new step:

```text
remaining = D - current_time
step_timeout = min(configured_step_limit, remaining - safety_margin)
```

Never set a fresh 3-second query timeout after the application has already spent 2.5 seconds. Otherwise the request can overshoot its overall deadline.

### 2.2. Connection-Pool Acquisition Timeout

The application needs a connection from the pool while all connections are busy. The pool waits up to its limit and then fails.

Common causes: undersized pool, slow queries/lock waits, unclosed resources, long transactions holding connections, request queuing, or database overload.

This is a **connection-wait timeout**, not a query timeout. Without acquiring a connection, the statement was never even sent to the DB.

### 2.3. Connect Timeout and Login Timeout

TCP connection setup or authentication can take too long due to DNS, firewalls, network issues, an overloaded database, or an unresponsive server.

- Connect timeout caps establishing the network connection.
- Login timeout caps completing connection/authentication per API/driver.
- Some drivers use proprietary properties, others use JDBC APIs or pool configuration.

Connecting quickly does not imply subsequent queries will be fast.

### 2.4. Statement/Query Timeout

This caps SQL statement execution time via driver or server mechanisms.

```java
try (PreparedStatement ps = connection.prepareStatement("""
        SELECT order_id, status
        FROM orders
        WHERE tenant_id = ?
        """)) {

    ps.setLong(1, authorizedTenantId);
    ps.setQueryTimeout(2); // JDBC uses seconds.

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read required data.
        }
    }
}
```

`setQueryTimeout(2)` asks the driver to cap statement execution waiting per JDBC contract. **Actual precision and cancellation mechanics depend on the driver/database.** Never assume it is a millisecond-exact hard real-time deadline.

### 2.5. Lock-Wait Timeout

A transaction needs a lock held by another transaction. The DBMS waits up to a limit and then raises an error.

Example: Transaction A updates a row without committing; Transaction B tries to update the same row; B waits on the lock and times out. This is not necessarily CPU-heavy SQL—it may simply be **waiting on another transaction**.

Lock timeout must be distinguished from statement timeout: a statement may be aborted because total runtime exceeded its cap, or specifically because lock waiting exceeded its cap.

### 2.6. Network/Socket Read Timeout

The client sends a query and awaits data. If the network stays silent longer than the socket/read timeout, the driver throws an I/O error.

Dangerous catch: **a socket timeout does not prove the database canceled the statement.** The server may still be executing the query, may have committed the transaction, or may be streaming results the client can no longer receive.

### 2.7. Transaction Timeout and Idle-in-Transaction Timeout

A framework or transaction manager may enforce a timeout across the whole transaction. DBMSs may also have session/statement timeouts, though not every engine provides an identical generic transaction timeout.

A framework transaction timeout does not guarantee the database rolls back immediately if the driver fails to propagate cancellation or the connection drops. A session sitting idle inside an open transaction retains snapshots/locks and blocks cleanup; some DBMSs terminate sessions that stay idle-in-transaction too long.

Never open a transaction and wait on user input, HTTP calls, or slow file processing.

## 3. Timeouts Must Fit the Overall Budget

A 3-second request deadline with a 5-second query timeout is inconsistent. The gateway will sever the request before the query times out, and SQL may keep running if cancellation is not propagated.

Coordinate gateway/client request timeouts, application deadlines, pool acquisition timeouts, connect/login timeouts, transaction timeouts, statement/query timeouts, lock-wait timeouts, and network timeouts.

Never configure long independent timeouts at every layer. Propagate remaining deadline across steps and reserve headroom for result processing and response delivery.

### 3.1. Timeouts Do Not Replace Query Optimization

If a query normally takes 4 seconds due to a missing index, setting a 1-second timeout turns a performance flaw into constant failures.

Inspect execution plans, rows scanned, lock waits, lock-holding transactions, network latency, bytes returned, N+1, and overfetching. Timeouts are **resource and UX guardrails**, not a substitute for query tuning.

## 4. Query Cancellation: Who Requests It and What Happens?

Cancellation can originate from a user clicking Cancel, an HTTP client disconnecting, a gateway hitting its deadline, an application no longer needing results, a stopped job, a failed workflow, or a driver/server statement timeout.

```text
Application detects result is no longer needed
             |
             v
Ask driver to cancel statement
             |
             v
Driver sends cancellation / interrupt
             |
             v
Database receives request (if still running)
             |
             v
Statement terminates or already finished
             |
             v
Application receives outcome/error
             |
             v
Check transaction, roll back/commit appropriately
```

### 4.1. Cancellation Can Arrive Too Late

Between the application calling cancel and the server receiving it, the query may have finished, the server may already be transmitting the result set, the network may have dropped, the driver may not have sent cancel yet, or the DBMS may only check cancellation at the next safe checkpoint.

Cancellation is a **request to stop**, not proof that no side effects occurred.

### 4.2. Canceling a Statement Differs from Closing a Connection

JDBC provides `Statement.cancel()` to ask for cancellation of a running statement. Closing the connection affects the entire transaction and all statements on that connection.

With a connection pool, never close underlying sockets manually or retain connections left in an indeterminate state. Let the driver/pool manage lifecycle; broken connections must be flagged and evicted from the pool per contract.

### 4.3. Canceling a Query Does Not Automatically Roll Back Everything

When a statement is canceled, the DBMS may halt that statement and raise an error; the transaction may stay open; some errors move the transaction into an aborted state; earlier statements may already have completed; and if the transaction already committed, later cancellation cannot undo the commit.

Always handle transaction state according to your DBMS/framework. For critical writes, when uncertain whether a transaction remains usable, rolling back the whole transaction is usually the safe choice.

### 4.4. Always Clean Up After Cancellation

- Await/drain completion status per driver rules.
- Close `ResultSet` and `Statement`.
- Roll back the transaction if needed.
- Ensure the connection returns to the pool in a clean state.
- Log cancellation reason and timestamp.
- Never return fake success to the caller.

## 5. JDBC: Query Timeout, Cancel, and Network Timeout

### 5.1. Statement.setQueryTimeout

```java
String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE tenant_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedTenantId);
    ps.setQueryTimeout(2);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("order_id");
            BigDecimal total = rs.getBigDecimal("total_amount");
        }
    }
}
```

The JDBC API unit is **seconds**. `0` typically means unlimited per the JDBC contract. Verify how your driver supports and enforces timeouts.

Statement timeout does not necessarily cover pool acquisition, DNS/connect/login prior to connection readiness, application result processing, or total request time.

### 5.2. Statement.cancel

A control thread can ask to cancel a statement running on another thread if supported by the driver:

```java
Statement statement = connection.createStatement();

try {
    statement.setQueryTimeout(5);

    ResultSet rs = statement.executeQuery(
        "SELECT order_id FROM large_report"
    );

    // Process results...
} finally {
    statement.close();
}
```

Another thread can invoke `statement.cancel()` when results are no longer needed. Verify driver thread-safety and lifecycle rules. Never let multiple threads manipulate the same connection arbitrarily without synchronization.

### 5.3. Connection.setNetworkTimeout

JDBC offers `Connection.setNetworkTimeout(Executor, milliseconds)` in versions supporting this API. It caps waiting for a network I/O operation with the database per driver contract.

```java
ExecutorService networkExecutor =
    Executors.newSingleThreadExecutor();

try {
    connection.setNetworkTimeout(networkExecutor, 3_000);

    // Perform JDBC work.
} finally {
    networkExecutor.shutdown();
}
```

This is not a substitute for statement timeout. When a network timeout triggers, the connection may no longer be safe to reuse. Check whether your driver/pool marks broken connections and evicts them. Manage executor lifecycle cleanly—never create a new thread pool per query.

### 5.4. Login Timeout and Pool Acquisition Timeout

`DriverManager.setLoginTimeout(...)` or driver properties can cap login time. Connection pools like HikariCP configure acquisition and connection timeouts separately.

```java
HikariConfig config = new HikariConfig();

config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setConnectionTimeout(500); // ms to wait for connection
config.setValidationTimeout(300); // ms to validate connection
config.setMaximumPoolSize(20);
```

These values are illustrative only. Too short an acquisition timeout fails requests under brief spikes; too long creates deep queues. Size pools based on DB capacity, concurrency, and connection hold time.

### 5.5. Closing Resources with try-with-resources

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         "SELECT order_id FROM orders WHERE tenant_id = ?")) {

    ps.setLong(1, authorizedTenantId);
    ps.setQueryTimeout(2);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // ...
        }
    }
}
```

Try-with-resources closes resources even on exceptions. With pools, `Connection.close()` usually returns the logical connection to the pool rather than closing the physical socket, provided the connection remains healthy.

## 6. Spring: Transaction Timeout and Retry Boundaries

Spring can manage transactions:

```java
@Transactional(timeout = 3)
public OrderSummary loadSummary(long tenantId) {
    return repository.loadSummary(tenantId);
}
```

`timeout` in the annotation is normally in seconds. Behavior depends on the transaction manager/resource; never assume every driver cancels statements instantaneously.

### 6.1. Transaction Timeout Is Not HTTP Timeout

A request may have a shorter deadline than the transaction timeout, or vice versa. Configure layers consistently and propagate remaining deadlines to downstream operations.

### 6.2. Retries Must Sit Outside the Failed Transaction

If a `@Transactional` method retries a query after a deadlock inside the same transaction, the transaction may already be marked rollback-only or unusable.

The right pattern gives each attempt a fresh transaction:

```text
Retry coordinator (outside transaction)
        |
        +--> Attempt 1: BEGIN -> work -> ROLLBACK
        |
        +--> backoff
        |
        +--> Attempt 2: BEGIN -> work -> COMMIT
```

In Spring, place retry logic in an outer service calling another `@Transactional` bean, or use `TransactionTemplate` to start a new transaction per attempt. Mind proxy self-invocation rules: calling another transactional method on the same object may bypass the proxy.

### 6.3. Never Retry Every RuntimeException

A business error like `InsufficientInventoryException` will not succeed by waiting 100 ms and trying again. Retry policies must inspect specific exception types and `SQLState`/vendor error codes.

### 6.4. HTTP Disconnects Do Not Automatically Cancel JDBC

An HTTP client disconnect does not automatically cancel database queries in every framework. Wire explicit request cancellation/deadlines to running statements. Never assume thread interruption always stops JDBC I/O.

In reactive stacks, cancellation propagation depends on the driver and R2DBC implementation. Test against the real driver.

## 7. Database-Side Timeouts

Server-side timeouts are valuable because the server can halt work even if the client stops listening. Setting names and scopes vary by DBMS.

### 7.1. PostgreSQL

Common settings:

- `statement_timeout`: limits duration of a single statement.
- `lock_timeout`: limits lock acquisition wait time.
- `idle_in_transaction_session_timeout`: closes sessions idle in an open transaction too long.
- `idle_session_timeout`: caps idle sessions.
- `transaction_timeout`: available in recent PostgreSQL versions; verify version before using.

Session-local example:

```sql
BEGIN;

SET LOCAL statement_timeout = '2s';
SET LOCAL lock_timeout = '500ms';

SELECT order_id, status
FROM orders
WHERE tenant_id = 10;

COMMIT;
```

`lock_timeout` should generally be shorter than `statement_timeout` to distinguish lock contention from overall query duration. `SET LOCAL` applies only to the current transaction, avoiding leaking session settings across pooled requests.

When statement timeout triggers, PostgreSQL normally returns SQLSTATE `57014` (`query_canceled`). Inside an explicit transaction, the transaction enters an aborted state and requires rollback or rollback to savepoint before continuing.

### 7.2. MySQL

Common settings:

- `max_execution_time` limits execution time for supported read-only `SELECT`s per version/scope.
- `innodb_lock_wait_timeout` limits InnoDB row-lock waiting.
- `connect_timeout`, `net_read_timeout`, `net_write_timeout` govern connection/network I/O.
- Drivers have their own query timeout settings.

Example:

```sql
SET SESSION max_execution_time = 2000;

SELECT order_id, status
FROM orders
WHERE tenant_id = 10;
```

`max_execution_time` is not a universal timeout for all DML/DDL. Lock timeouts and deadlocks follow different rollback semantics; inspect InnoDB configuration and transaction state.

### 7.3. MariaDB

MariaDB provides `max_statement_time` to limit statement execution time within supported scopes and `innodb_lock_wait_timeout` for InnoDB lock waits.

```sql
SET STATEMENT max_statement_time = 2 FOR
SELECT order_id, status
FROM orders
WHERE tenant_id = 10;
```

Do not copy MySQL's `max_execution_time` to MariaDB without checking MariaDB docs and your exact version.

### 7.4. SQL Server

Different layers:

- Client/driver `CommandTimeout` caps how long the client waits on a command.
- `SET LOCK_TIMEOUT` caps session lock waiting.
- `remote query timeout` applies to certain remote queries, not all local queries.
- Login/connect timeouts are managed by client/driver.

```sql
-- SQL Server: wait at most 1.5 seconds for locks.
SET LOCK_TIMEOUT 1500;

SELECT order_id, status
FROM dbo.orders
WHERE tenant_id = 10;
```

`SET LOCK_TIMEOUT` takes milliseconds; `-1` means wait indefinitely. Client `CommandTimeout` sends an attention/cancel signal, which differs from server-side lock timeout. On errors, check `XACT_STATE()` and roll back as needed.

### 7.5. Oracle Database

Mechanisms include JDBC `Statement.setQueryTimeout`, Resource Manager/profiles per DBA policy, `DDL_LOCK_TIMEOUT` for certain DDL operations, and `FOR UPDATE WAIT n`/`NOWAIT` for row locks.

```sql
-- Oracle: do not wait on row locks.
SELECT order_id, status
FROM orders
WHERE order_id = 1001
FOR UPDATE NOWAIT;
```

If the lock is unavailable, Oracle raises errors such as `ORA-00054`. This is not a syntax or deterministic data error; you can return a conflict or retry briefly if use case and deadline permit.

Oracle does not have a single simple session parameter equivalent to PostgreSQL's `statement_timeout` for arbitrary SQL. Combine client timeouts, Resource Manager, and DB policies appropriately.

### 7.6. SQLite

SQLite is an embedded database; timeouts usually relate to lock contention and connection APIs:

- `PRAGMA busy_timeout`.
- `sqlite3_busy_timeout()` in the C API.
- `sqlite3_interrupt()` to interrupt active operations on a connection.
- Progress handlers giving the application hooks to cancel long queries.
- Drivers like Python/JDBC provide their own APIs/properties.

```sql
PRAGMA busy_timeout = 2000;
```

This sets how long SQLite waits when the database is locked/busy, not an overall query deadline. `SQLITE_BUSY`, `SQLITE_LOCKED`, and `SQLITE_INTERRUPT` must be classified separately.

## 8. Timeout Comparison by DBMS

| DBMS | Query/statement | Lock wait | Key notes |
|---|---|---|---|
| PostgreSQL | `statement_timeout` or JDBC | `lock_timeout` | Timeouts usually yield SQLSTATE `57014`; transaction may abort |
| MySQL | `max_execution_time` for supported SELECTs, client timeout | `innodb_lock_wait_timeout` | Lock timeout and deadlock differ |
| MariaDB | `max_statement_time` | `innodb_lock_wait_timeout` | Verify version and scope |
| SQL Server | Client `CommandTimeout`/resource controls | `SET LOCK_TIMEOUT` | Client timeout differs from lock timeout |
| Oracle | JDBC/client, Resource Manager | `NOWAIT`/`WAIT` | No universal session statement timeout like PG |
| SQLite | Driver/progress handler/interrupt | `busy_timeout` | Embedded; busy timeout is not a query deadline |

## 9. Classifying Errors: Which Errors Are Retryable?

| Error category | Example | Retry by default? |
|---|---|---|
| Validation / data type | Type mismatch, out of range | No |
| Syntax / schema | Bad SQL, missing table/column | No |
| Permission / authentication | Missing privilege, bad credentials | No |
| Constraint / business conflict | UNIQUE/FK/CHECK, invalid state | Usually no; handle in business logic |
| Deadlock | Transaction chosen as victim | May retry entire transaction |
| Serialization failure | Isolation requires re-running transaction | May retry entire transaction |
| Lock timeout / busy | Lock unavailable within limit | Possibly if deadline remains and safe |
| Query timeout | Statement ran too long | Not automatically; usually investigate |
| Pool exhausted | Could not borrow connection | Very limited wait/retry; inspect load |
| Connect failure before sending query | Failed to establish connection | May retry with backoff |
| Connection lost during write/commit | Unclear if server committed | Ambiguous outcome; needs idempotency |
| User cancellation | User no longer wants result | Generally no |
| Database unavailable | Server temporarily refusing connections | Governed by retry budget / circuit breaker |

Retryability is not determined by error code alone. Check whether the error is transient, whether side effects occurred, whether commit outcome is known, whether the operation is idempotent, whether deadline remains, and whether system load is already overloaded.

## 10. Common SQLSTATE and Vendor Codes

`SQLState` standardizes broad classes, yet vendor codes and detailed semantics differ. The examples below are not exhaustive lists or blanket retry rules.

### 10.1. PostgreSQL

| SQLSTATE | Meaning | Handling |
|---|---|---|
| `40001` | `serialization_failure` | Retry entire transaction if safe |
| `40P01` | `deadlock_detected` | Retry entire transaction with backoff |
| `55P03` | `lock_not_available` | May retry if deadline remains |
| `57014` | `query_canceled` | Check timeout vs. user cancel; do not retry blindly |
| `23505` | `unique_violation` | Business conflict; do not retry as-is |
| `23503` | `foreign_key_violation` | Do not retry |
| `23514` | `check_violation` | Validation/bug; do not retry |
| `42501` | `insufficient_privilege` | Do not retry |
| `08xxx` | Connection exception class | Inspect phase and commit outcome |

In PostgreSQL, a statement error inside an explicit transaction puts the transaction into an aborted state. Roll back the transaction or roll back to a savepoint before continuing.

### 10.2. MySQL / InnoDB

| Common code | Meaning | Handling |
|---|---|---|
| Error 1213 / SQLSTATE `40001` | Deadlock victim | Retry entire transaction |
| Error 1205 | Lock wait timeout | Check `innodb_rollback_on_timeout` and transaction state |
| Error 1062 | Duplicate key | Conflict; do not retry as-is |
| Error 1452 | Foreign key constraint | Do not retry |
| Error 1142 | Command denied | Do not retry |
| Error 2006/2013 | Server gone away / lost connection | Outcome may be ambiguous |
| Error 1045 | Access denied | Do not retry |

By default, a MySQL lock-wait timeout typically rolls back only the statement, while a deadlock rolls back the victim transaction. InnoDB settings can alter this behavior. Roll back/restart transactions according to actual state.

### 10.3. MariaDB

MariaDB shares similar InnoDB codes to MySQL, such as 1213 (deadlock), 1205 (lock wait timeout), 1062 (duplicate entry), and 1452 (foreign key constraint). However, drivers, storage engines, and versions affect `SQLState`/vendor codes. Classify via tests on your actual MariaDB version.

### 10.4. SQL Server

| Common code | Meaning | Handling |
|---|---|---|
| 1205 | Deadlock victim | Retry transaction |
| 1222 | Lock request timeout | May retry if deadline remains |
| -2 in SqlClient | Client-side command timeout | Check cancellation and transaction state |
| 2601/2627 | Duplicate key / unique constraint | Conflict; do not retry as-is |
| 547 | FK/CHECK constraint | Do not retry |
| 18456 | Login failed | Do not retry |
| 4060 | Cannot open database | Check config/permissions |
| `08xxx` | Connection exception class via driver | Verify outcome |

SQL Server provides `XACT_STATE()` to determine whether a transaction is committable or doomed. Roll back appropriately after errors; never keep running queries on a doomed transaction.

### 10.5. Oracle Database

| Oracle code | Meaning | Handling |
|---|---|---|
| ORA-00060 | Deadlock detected | Roll back / restart transaction |
| ORA-08177 | Cannot serialize access | Retry transaction appropriately |
| ORA-00054 | Resource busy / NOWAIT | May retry boundedly |
| ORA-00001 | Unique constraint | Conflict; do not retry as-is |
| ORA-02291 | Parent key not found | Do not retry unless data changed |
| ORA-01017 | Invalid credentials | Do not retry |
| ORA-01013 | Operation canceled | Inspect cancellation source |
| ORA-03113/03114 | Communication channel/session lost | Outcome may be ambiguous |

Some Oracle errors roll back only the statement, while others affect transactions/sessions differently. Inspect the full error stack, transaction state, and driver behavior.

### 10.6. SQLite

| Code/category | Meaning | Handling |
|---|---|---|
| `SQLITE_BUSY` | Database/table is busy | May wait / short retry |
| `SQLITE_LOCKED` | Lock conflict in connection/shared cache | Inspect transaction/connection usage |
| `SQLITE_INTERRUPT` | Operation interrupted | Usually cancellation; do not retry blindly |
| `SQLITE_CONSTRAINT` | Constraint violated | Do not retry as-is |
| `SQLITE_IOERR` | I/O error | Inspect disk/file |
| `SQLITE_CORRUPT` | Database corruption | Never retry as transient |

SQLite offers extended result codes for finer diagnosis. Drivers may expose only primary codes; check your specific driver API.

## 11. Timeout Does Not Mean Retryable

Query timeouts can result from missing indexes, scanning huge data, long-held locks, database overload, huge result sets, unresponsive networks, or user cancellations.

Immediately retrying the exact same query makes the system **do even more work while already overloaded**.

Consider retrying only when timeout stems from identified short-lived lock contention, the operation either did not commit or is idempotent, deadline remains, the query is already tuned, the retry budget is small, and the system is not in sustained overload.

Never retry when the user canceled, timeouts come from consistently heavy workloads, errors involve constraints/validation/permissions/syntax, commit outcome is ambiguous, the request deadline expired, or the pool is exhausted.

## 12. Ambiguous Outcomes: The Biggest Risk When Retrying Writes

```text
Application                     Database
    |                               |
    |---- INSERT payment ---------->|
    |                               |
    |                         COMMIT succeeded
    |                               |
    |<--- response lost ---------- X|
    |
    | Driver reports connection error
    |
    | Application does not know if INSERT committed
```

The application cannot assume "nothing was written" merely because no response arrived.

### 12.1. Idempotency Keys

A business request carries a unique key, such as `payment_request_id`. The database enforces uniqueness:

```sql
CREATE TABLE payment_requests (
    request_id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    provider_reference TEXT,
    created_at TIMESTAMP NOT NULL
);
```

When retrying the same request ID, the application looks up the recorded outcome instead of creating a new payment. Production designs must cover key scope, request payload hashing, in-progress/completed states, retention, concurrency, and provider reconciliation.

### 12.2. Unique Constraints Are Part of Idempotency

Checking with `SELECT` before `INSERT` still lets two concurrent requests pass the check together. A DB unique constraint/index is the decisive guard. The application catches duplicate-key conflicts and reads the stored outcome.

### 12.3. Outbox and Consumer Idempotency

An outbox writes data and events in one transaction. A worker can republish after a crash, so consumers must deduplicate events by event ID or idempotency key. Never treat an outbox as automatic exactly-once delivery.

## 13. Retrying Properly: Whole Transaction, Limits, and Backoff

### 13.1. Retry the Transaction Instead of Continuing a Broken One

Deadlocks or serialization failures generally require rolling back and restarting from the beginning. Never re-run only the final statement because earlier statements may have read snapshots or made decisions on stale assumptions.

```text
for each bounded attempt:
    BEGIN
    try:
        perform all reads and writes
        COMMIT
        return success
    catch known transient transaction error:
        ROLLBACK
        wait with bounded backoff + jitter
        retry if budget remains
    catch non-retryable error:
        ROLLBACK
        return/raise error
```

### 13.2. Exponential Backoff

```text
delay(attempt) = min(maxDelay, baseDelay * 2^(attempt - 1))
```

Example with base 50 ms, max 500 ms:

| Attempt | Base delay |
|---:|---:|
| 1 | 0 ms before first run |
| 2 | 50 ms |
| 3 | 100 ms |
| 4 | 200 ms |
| 5 | 400 ms |

### 13.3. Jitter and Retry Budgets

If thousands of requests all retry after exactly 100 ms, they create a new load spike. Add random jitter:

```text
actual_delay = random(0, calculated_backoff)
```

Define max attempts, total max duration, remaining deadline, max backoff, retryable errors, and which operations must be idempotent. If a request only has 100 ms left, do not start a retry with a 500 ms backoff.

## 14. Java: Controlled Transaction Retry Skeleton

The example below illustrates the pattern. `isRetryableTransactionError` must be implemented using verified `SQLState`/vendor-code mappings for your driver/DBMS; never treat every `SQLException` as retryable.

```java
public <T> T executeWithRetry(
        DataSource dataSource,
        int maxAttempts,
        Duration totalBudget,
        SqlWork<T> work) throws SQLException {

    long deadline = System.nanoTime() + totalBudget.toNanos();

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (System.nanoTime() >= deadline) {
            throw new SQLTimeoutException("Retry budget exhausted");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                T result = work.execute(connection);
                connection.commit();
                return result;
            } catch (SQLException ex) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }

                if (!isRetryableTransactionError(ex)
                        || attempt == maxAttempts) {
                    throw ex;
                }

                long remainingNanos =
                    deadline - System.nanoTime();

                if (remainingNanos <= 0) {
                    throw ex;
                }

                long backoffMillis = calculateBackoffWithJitter(attempt);
                long waitMillis = Math.min(
                    backoffMillis,
                    TimeUnit.NANOSECONDS.toMillis(remainingNanos)
                );

                sleepWithoutLosingInterrupt(waitMillis);
            }
        }
    }

    throw new SQLTransientException("Retry attempts exhausted");
}
```

This is a skeleton, not a complete retry library. Also handle:

- Distinguishing connection acquisition failures from in-transaction failures.
- If `commit()` throws a network error, outcome may be **ambiguous**; never blindly re-run writes without idempotency/reconciliation.
- Sleep helpers must restore the interrupt flag and stop retrying if the thread is interrupted.
- `work` must not emit external side effects inside the transaction.
- Each attempt opens a fresh connection/transaction.
- Never retry validation, constraint, syntax, or permission errors.
- Apply query timeouts/deadlines to statements inside `work`.
- Cap retry concurrency to avoid overloading the DB.

### 14.1. Never Retry Ambiguous Commit Errors Like Deadlocks

A deadlock victim is explicitly rolled back by the DBMS, so retrying the full transaction is safe. Losing the connection right after sending `COMMIT` leaves commit status unknown—requiring idempotency keys or reconciliation queries by business ID.

### 14.2. Never Swallow InterruptedException

```java
try {
    Thread.sleep(waitMillis);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Retry interrupted");
}
```

If a thread is interrupted during backoff, stop retrying and restore the interrupt flag.

## 15. Spring Retry and Transaction Boundaries

You can use a retry library or custom retry logic. The ordering of retries and transactions matters deeply.

```java
@Service
public class OrderRetryCoordinator {

    private final OrderTransactionWorker worker;

    public OrderRetryCoordinator(OrderTransactionWorker worker) {
        this.worker = worker;
    }

    public OrderResult confirmWithRetry(ConfirmOrderCommand command) {
        // Retry coordinator sits outside the transaction.
        return retryTemplate.execute(context ->
            worker.confirmInNewTransaction(command)
        );
    }
}

@Service
public class OrderTransactionWorker {

    @Transactional
    public OrderResult confirmInNewTransaction(
            ConfirmOrderCommand command) {
        // Read, validate, and write the full transaction.
        return ...;
    }
}
```

This is a simplified two-bean example. Production needs appropriate propagation (`REQUIRES_NEW` only when semantics demand it), rollback rules, exception translation, and a retry exception allowlist. In Spring proxy mode, calling another `@Transactional` method on the same object may bypass the proxy.

## 16. Classifying SQLException in Java

JDBC provides:

- `SQLException.getSQLState()`.
- `SQLException.getErrorCode()` (vendor-specific).
- `getNextException()` for chained errors.
- Subtypes such as `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`.
- `SQLTimeoutException`.

Do not rely on exception class alone. Drivers map errors differently; inspect `SQLState` and vendor codes, and test against your DBMS/driver.

| SQLSTATE class | General meaning | Handling |
|---|---|---|
| `08` | Connection exception | Inspect phase and outcome |
| `22` | Data exception | Usually do not retry |
| `23` | Integrity constraint violation | Conflict/validation |
| `28` | Invalid authorization | Do not retry |
| `40` | Transaction rollback | Some errors allow transaction retry |
| `42` | Syntax/access rule | Usually code/schema/permission bug |
| `HYT00`/`HYT01` | Timeout in ODBC/driver contexts | Inspect driver and cancellation |
| `57014` PostgreSQL | Query canceled | Inspect cause |

Never retry every exception with "timeout" in its name. Build an explicit mapping, unit-test verified error codes, and default to **no retry** for unknown codes.

## 17. Cancellation in Java: Request Deadlines and Thread Interrupts

### 17.1. Future.cancel(true) Does Not Guarantee SQL Stops

If a query runs in an executor:

```java
Future<Result> future = executor.submit(() -> repository.loadReport());

future.cancel(true);
```

`cancel(true)` requests thread interruption. JDBC drivers are not required to halt every query immediately upon thread interrupt. Some drivers handle it better; others require `Statement.cancel()` or explicit timeouts.

### 17.2. Holding a Statement Reference to Cancel

```java
AtomicReference<Statement> runningStatement =
    new AtomicReference<>();

// Worker thread creates and registers the statement.
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    runningStatement.set(ps);
    ps.setQueryTimeout(2);
    // execute...
} finally {
    runningStatement.set(null);
}

// Control thread when cancellation is needed:
Statement current = runningStatement.get();
if (current != null) {
    current.cancel();
}
```

This illustrates the idea only. Synchronize lifecycle carefully, avoid races between closing and canceling, never share connections unsafely across threads, and verify driver support.

### 17.3. Never Hold Statement References Past Lifecycle

When a request ends, clear references and close statements/result sets. If cancellation arrives after resources closed, handle the benign race cleanly without leaking resources.

## 18. Retries and Idempotency for Write Operations

Reads are generally easier to retry than writes, though cost and deadlines still apply. Writes must know **whether they already took effect**.

### 18.1. Idempotent vs. Non-Idempotent

Setting a flag to a fixed value is usually idempotent:

```sql
UPDATE orders
SET archived = TRUE
WHERE order_id = ?
  AND tenant_id = ?;
```

Running it again still leaves `archived = TRUE`, though triggers/audits may fire duplicate side effects—inspect the full flow.

Debiting a balance is non-idempotent:

```sql
UPDATE accounts
SET balance = balance - ?
WHERE account_id = ?;
```

Re-running after a timeout can subtract money twice. You need operation IDs/idempotency keys, ledgers, and unique constraints.

### 18.2. Idempotency Table

```sql
CREATE TABLE idempotency_records (
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    response_payload TEXT,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

Inside the transaction:

1. Insert the key if absent.
2. If the key already exists, verify `request_hash` matches the original request.
3. If already completed, return the stored response.
4. If still in progress, apply waiting/in-progress status policy.
5. Execute the business write.
6. Save the response and mark completed.
7. Commit together in the same transaction.

Real schemas must also handle concurrency, retention, sensitive response payloads, and stuck in-progress records.

### 18.3. Outbox and Consumer Idempotency

An outbox stores data and events in one transaction. Workers may republish after crashes, so consumers must deduplicate using event IDs or idempotency keys. Never treat an outbox as automatic exactly-once delivery.

## 19. Circuit Breakers, Bulkheads, and Retry Budgets

Retries help ride out brief blips, yet during sustained database outages, relentless retries amplify load.

```text
CLOSED
  | errors exceed threshold
  v
OPEN
  | cooldown elapsed
  v
HALF-OPEN
  | probes succeed -> CLOSED
  | probes fail    -> OPEN
```

- **Closed:** requests pass through while monitoring failures.
- **Open:** fail fast or return transient errors.
- **Half-open:** allow a few probe requests to test recovery.

Never trip a circuit breaker on validation errors or unique violations; use only relevant infrastructure failure signals.

Bulkheads limit concurrent DB operations or isolate heavy/light pools. Sum connections across all instances so total capacity does not overwhelm the DB.

Retry budgets cap attempts per request/service. Each request gets a small attempt count, total runtime stays within deadline, and non-retryable errors never loop.

## 20. Connection Pools and Post-Timeout Errors

Connection pools reuse physical connections. After a network error or cancellation, a connection might still be valid, closed by the server, stuck in an aborted transaction, carrying stale session state from the prior request, out of sync at the protocol level, or marked broken and evicted by the pool.

### 20.1. Never Return Broken Connections to the Pool

Follow the pool contract: close the logical connection to hand it back, letting the pool/driver validate and evict broken ones. If an application retains a connection after a fatal network error and keeps using it, later statements fail unpredictably.

### 20.2. Reset Session State

Settings like `search_path`, time zone, role, lock timeout, or isolation can persist across pooled reuse. Prefer transaction-local settings or pool reset/init hooks. Never let Request A's session mutations affect Request B.

### 20.3. Oversized Pools Do Not Fix Timeouts

Raising `maximumPoolSize` allows even more concurrent queries to hit the DB. Inspect connection hold times, query latencies, lock waits, leak detection, concurrency, and DB connection capacity.

## 21. Cancellation and Transaction State by DBMS

| DBMS | Mechanism/symptom | Watch out for |
|---|---|---|
| PostgreSQL | Cancel request, SQLSTATE `57014` | Explicit transactions normally abort after statement errors |
| MySQL | Client cancel / `KILL QUERY` / driver timeout | Statement stops, yet transaction may remain open |
| MariaDB | Cancel / statement time limit per driver/server | Check storage engine and transaction state |
| SQL Server | Client attention/cancel, command timeout | Check `XACT_STATE()` and roll back |
| Oracle | JDBC cancel, `ORA-01013` in some scenarios | Distinguish statement cancellation from session/network loss |
| SQLite | `sqlite3_interrupt`, `SQLITE_INTERRUPT` | Clean up per API/driver and transaction state |

Never assume a single rule that "timeout always rolls back the entire transaction" across all DBMSs.

## 22. Errors That Usually Should Not Be Retried

A safe policy defaults to not retrying:

- SQL syntax errors.
- Missing table/column/schema.
- Permission denied or login failed.
- Invalid data type/cast.
- `NOT NULL`, `CHECK`, or `FK` constraints.
- Duplicate keys, unless duplicates are an intentional idempotency mechanism where the app reads the existing outcome.
- Business validations such as insufficient inventory.
- User-initiated cancellation.
- Expired request deadline.
- Unsupported features or misconfiguration.

If fixing the error requires changing inputs, config, or schema, retrying the same request simply repeats failure.

## 23. Errors That Can Be Retried Conditionally

### 23.1. Deadlocks

The DBMS aborts one victim transaction to break a wait cycle. When the error confirms the transaction rolled back, retry the entire transaction with small backoff and bounded attempts.

### 23.2. Serialization Failures

Under `SERIALIZABLE` isolation, the DBMS may ask a transaction to retry because its outcome conflicts with any valid serial schedule. Retries must re-run all read/write logic to recompute decisions.

### 23.3. Lock Timeouts / Busy

Retryable if lock contention is brief, deadline remains, and operations are safe. If caused by long-held lock transactions or heavy overload, aggressive retries worsen contention.

### 23.4. Connection Establishment Failures

If connecting fails **before any query was sent**, retrying connection setup with backoff is safe. If a connection drops during execution or commit, outcome may be unknown and needs idempotency/reconciliation.

### 23.5. Database Unavailable

Use circuit breakers and retry budgets. Never hammer a restarting or overloaded database with tight retry loops.

## 24. Observing and Logging Timeouts and Cancellations

To diagnose failures, capture request/trace ID, operation/use case, query fingerprint, DBMS/driver/version, per-layer timeouts, pool wait duration, execute/fetch durations, `SQLState`/vendor code, attempt/isolation, cancellation source, commit outcome, retry count/backoff, and pool/DB load.

### 24.1. Never Log Raw Sensitive Parameters

Bind values may contain PII, tokens, or payment data. Log query fingerprints, bind types/sizes where helpful, redactions, and apply retention policies. Never log passwords, access tokens, or unbounded raw payloads.

### 24.2. Useful Metrics

- Query latency p50/p95/p99.
- Timeout counts by query fingerprint.
- Cancellation counts and causes.
- Lock wait duration.
- Connection acquisition wait time.
- Pool active/idle/pending counts.
- Retry attempts and retry exhaustion rates.
- Deadlock/serialization rates.
- Transaction duration.
- Unknown commit outcome counts.

A dashboard showing only total `SQLException` count rarely pinpoints root causes.

## 25. Testing Timeouts, Cancellation, and Retries

Tests require a real database or compatible DBMS environment, not just mocked `SQLException`s.

### 25.1. Controlled Lock-Wait Test

In a test database:

1. Connection A opens a transaction and locks a row.
2. Connection B runs `UPDATE` on the same row with a short lock timeout.
3. Assert B receives the expected lock-timeout error.
4. Roll back A.
5. Assert B can retry in a new transaction if permitted by policy.

Never run this test on production tables.

### 25.2. Statement Timeout Test

Pick a test query with controllable runtime for your DBMS, set a small timeout, and verify the driver reports timeout/cancellation. Avoid contrived SQL sleep functions if a dialect lacks them or they create unwanted load.

### 25.3. Cancellation Race Test

- Start a sufficiently long query in a test database.
- Request cancellation from another thread.
- Verify the statement terminates and resources close.
- Check whether the transaction needs rollback.
- Test the race where the query finishes right before cancel.
- Verify the connection returns safely to the pool afterward.

### 25.4. Unknown Commit Outcome Test

Simulate a dropped reply right after commit using a proxy or network fault injection in a test environment. Verify retries reuse the same idempotency key, never create two business records, return the committed result, and outbox/events cause no duplicate side effects.

### 25.5. Retry Classification Test

Test each `SQLState`/vendor code: deadlock retries full transaction; serialization retries full transaction; unique/FK/CHECK/permission errors do not retry; query timeouts follow policy; commit connection loss triggers unknown-outcome handling; user cancellation stops retries.

Unit tests verify mapping logic; integration tests verify real drivers return the expected codes.

## 26. Practical Error-Handling Workflow

When receiving a JDBC exception:

1. **Identify phase:** pool acquisition, connect/login, execute, fetch, commit, or rollback?
2. **Read error codes:** `SQLState`, vendor code, subtype, and chained exceptions.
3. **Identify cancellation source:** server timeout, client deadline, user cancel, or network failure?
4. **Inspect transaction state:** active, aborted, committed, or unknown?
5. **Assess side effects:** read-only, idempotent write, non-idempotent write, or external side effects?
6. **Classify:** permanent, transient-known-rollback, transient-connection, timeout, cancellation, or unknown outcome.
7. **Decide:** return error, roll back, retry new transaction, reconcile via idempotency, or escalate manually.
8. **Emit telemetry:** without exposing sensitive parameters.
9. **Enforce bounds:** deadlines, attempts, backoff, and concurrency.

```text
SQLException
    |
    v
Identify phase + SQLState/vendor code
    |
    +--> Validation / syntax / permission / constraint
    |       |
    |       v
    |     Do not retry; map error properly
    |
    +--> Deadlock / serialization / lock conflict
    |       |
    |       v
    |     Roll back; retry whole transaction if budget remains
    |
    +--> Query timeout / user cancellation
    |       |
    |       v
    |     Stop; inspect transaction and root cause
    |
    +--> Connection lost / commit response dropped
            |
            v
       Outcome may be ambiguous
            |
            v
       Idempotency / reconcile before retrying write
```

## 27. Common Mistakes

| Mistake | Why it is dangerous | Right approach |
|---|---|---|
| Setting only HTTP timeouts | SQL can keep running after disconnect | Propagate deadlines/cancellation to JDBC/DB |
| Setting only statement timeouts | Leaves pool wait/connect/login unbounded | Configure timeouts per layer |
| Thinking timeout = rollback | DBMS and transaction states vary | Check/roll back by actual state |
| Thinking cancel guarantees server stop | Cancel may arrive too late | Check outcome and clean up |
| Retrying every `SQLException` | Repeats permanent errors and spikes load | Classify `SQLState`/vendor codes |
| Retrying every timeout | Can duplicate writes or overload DB | Retry only when semantics permit |
| Retrying only last statement in failed transaction | Prior snapshot/decisions are stale | Roll back and re-run whole transaction |
| Retrying ambiguous commit errors | Can cause duplicate side effects | Idempotency and reconciliation |
| Missing retry limits | Retry storms | Budgets, backoff, jitter |
| Fixed backoff | Synchronized retry spikes | Add jitter |
| Holding connections during sleep | Exhausts pool | Roll back/close before backoff |
| Swallowing `InterruptedException` | Fails to stop on shutdown/cancel | Restore interrupt flag and stop |
| Using `Future.cancel(true)` assuming SQL stopped | Drivers may ignore thread interrupts | `Statement.cancel`/timeouts and tests |
| Enlarging pool to mask timeouts | Overloads DB further | Measure connection hold times/capacity |
| Too-short timeouts hiding bad queries | Causes errors without fixing root cause | `EXPLAIN`, indexes, lock analysis |
| Retrying non-idempotent payments | Double-charges or duplicate commands | Idempotency keys and unique constraints |
| Not rolling back aborted transactions | Subsequent queries keep failing | Roll back / savepoint per DBMS |
| Logging all raw bind values | Leaks PII/secrets | Query fingerprints and redaction |
| Treating lock timeout as identical to deadlock | Rollback semantics differ | Map separately |
| Treating connection error as uncommitted | Outcome may be unknown | Distinguish pre-execute vs. post-commit |
| Skipping tests on real drivers | Error codes/cancellation differ from mocks | Integration / fault-injection tests |

## 28. Configuration and Operations Checklist

### 28.1. Timeouts

- End-to-end request deadline exists.
- Pool acquisition timeout is smaller than request deadline.
- Connect/login timeouts match network environment.
- Statement/query timeouts match workload.
- Lock timeouts are configured separately where needed.
- Network timeouts do not break cleanup.
- Transactions are never held open awaiting users/HTTP.
- Downstream steps use remaining deadline budget.

### 28.2. Cancellation

- User/request cancellations propagate to DB if driver supports it.
- Statements support cancel/timeouts.
- `ResultSet`/`Statement`/`Connection` are cleaned up.
- Transactions roll back when needed.
- Broken connections do not return to the pool in dirty state.
- Races between cancel and completion are tested.
- Cancellation is never treated as proof no side effects occurred.

### 28.3. Retries

- Explicit allowlist of retryable errors per DBMS/driver exists.
- Deadlocks/serialization errors retry the entire transaction.
- Permanent errors are never retried.
- Unknown commit outcomes use idempotency/reconciliation.
- Max attempts, total budget, backoff, and jitter are enforced.
- Connections are not held during backoff sleeps.
- Retries halt when the request is interrupted/canceled.
- Circuit breakers/bulkheads protect heavy workloads.

### 28.4. Observability

- Log `SQLState`/vendor code, phase, and query fingerprint.
- Track latency, pool waits, lock waits, and retries.
- Never log secrets or raw sensitive parameters.
- Alert on spikes in timeouts, deadlocks, or retries.
- Correlate app and database logs via trace IDs.

## 29. Practice Exercises with Answers

### Exercise 1. Distinguishing Timeouts

**Scenario:** a `DataSource.getConnection()` call waits 1 second and fails; no statement was ever created.

**Answer:** connection-pool acquisition timeout, not a query timeout. Investigate pool saturation, connection leaks, query latency, and acquisition config.

### Exercise 2. JDBC Statement Timeout

**Requirement:** cap a query at 2 seconds.

**Answer:**

```java
PreparedStatement ps = connection.prepareStatement(sql);
ps.setQueryTimeout(2);
```

JDBC uses seconds; actual cancel behavior depends on the driver.

### Exercise 3. Does an HTTP Timeout Cancel SQL?

**Answer:** not automatically. Cancellation propagation or statement timeouts/driver hooks are required; test with your real framework and driver.

### Exercise 4. PostgreSQL Statement Timeout

**Requirement:** cap statements inside a transaction at 2 seconds.

**Answer:**

```sql
BEGIN;
SET LOCAL statement_timeout = '2s';
SELECT * FROM orders WHERE tenant_id = 10;
COMMIT;
```

If the statement fails and the transaction aborts, roll back or roll back to a savepoint before continuing.

### Exercise 5. PostgreSQL Lock Timeout

**Question:** wait at most 300 ms for a lock.

**Answer:**

```sql
SET LOCAL lock_timeout = '300ms';
```

Set inside the transaction; do not confuse with overall statement timeout.

### Exercise 6. MySQL Lock-Wait Timeout

**Scenario:** MySQL returns error 1205.

**Answer:** lock-wait timeout. Inspect InnoDB configuration and transaction state; default behavior may roll back only the statement rather than the full transaction.

### Exercise 7. Deadlock

**Scenario:** PostgreSQL returns SQLSTATE `40P01`.

**Answer:** `deadlock_detected`. Usually roll back the victim transaction and retry the full operation in a new transaction with backoff/jitter if safe.

### Exercise 8. Serialization Failure

**Scenario:** PostgreSQL returns `40001`.

**Answer:** serialization failure. Re-run the entire transaction so reads, decisions, and writes compute against a fresh snapshot.

### Exercise 9. Query Canceled

**Scenario:** PostgreSQL returns `57014`.

**Answer:** `query_canceled`. Determine whether it came from `statement_timeout`, user cancel, or another source. Do not blindly retry every `57014`.

### Exercise 10. SQL Server Lock Timeout

**Requirement:** cap lock waits at 1 second.

**Answer:**

```sql
SET LOCK_TIMEOUT 1000;
```

Units are milliseconds. Distinct from client-side `CommandTimeout`.

### Exercise 11. SQL Server Deadlock

**Scenario:** SQL Server reports error 1205.

**Answer:** transaction was chosen as deadlock victim; roll back and retry the entire transaction with bounded attempts if safe.

### Exercise 12. Oracle ORA-00054

**Scenario:** `SELECT FOR UPDATE NOWAIT` fails to acquire a lock.

**Answer:** resource busy / `NOWAIT`. Return a conflict or perform a brief bounded retry within deadline; never loop infinitely.

### Exercise 13. Oracle ORA-00001

**Scenario:** `INSERT` hits a unique constraint violation.

**Answer:** integrity/business conflict; generally do not retry as-is. If used as an idempotency key, read the existing result and verify payload.

### Exercise 14. SQLite SQLITE_BUSY

**Scenario:** SQLite reports database is locked/busy.

**Answer:** inspect lock-holding transactions, `busy_timeout`, and concurrency. May run a short retry with backoff if deadline remains and the operation is safe.

### Exercise 15. SQLite SQLITE_INTERRUPT

**Scenario:** a query returns `SQLITE_INTERRUPT` after the app called interrupt.

**Answer:** cancellation. Do not retry since the user/app requested termination, unless a specific policy explicitly mandates continuing.

### Exercise 16. Connection Lost During COMMIT

**Scenario:** the driver throws a network error right after sending `COMMIT`.

**Answer:** unknown commit outcome. Do not blindly re-run writes; look up the idempotency key/business operation ID or reconcile.

### Exercise 17. Duplicate Key on Retry

**Scenario:** a duplicate key error occurs after a retry.

**Answer:** do not retry as-is. Determine whether it is a genuine conflict or an idempotent request that already completed; if the same idempotency key and valid payload match, return the prior result.

### Exercise 18. Backoff

**Requirement:** 50 ms base delay with exponential backoff.

**Answer:** attempt 2 ~50 ms, attempt 3 100 ms, attempt 4 200 ms, attempt 5 400 ms before max delay/jitter caps. First attempt runs immediately.

### Exercise 19. Retry Storm

**Scenario:** 1,000 requests all retry after exactly 200 ms.

**Answer:** add jitter, enforce attempt/time budgets, use bulkheads and circuit breakers, and monitor DB load.

### Exercise 20. Future.cancel(true)

**Question:** does calling `future.cancel(true)` guarantee the SQL server stops?

**Answer:** no. It only requests thread interruption; drivers may require `Statement.cancel()` or explicit timeouts.

### Exercise 21. Connections During Backoff

**Scenario:** a transaction deadlocks and code sleeps 1 second while still holding the connection.

**Answer:** roll back and release the connection before sleeping; each retry attempt should acquire a fresh connection/transaction.

### Exercise 22. Retrying Inside @Transactional

**Scenario:** a transactional method catches a deadlock and re-runs the query inside the same transaction.

**Answer:** the transaction may already be rollback-only or aborted. The retry coordinator should sit outside so each attempt uses a new transaction.

### Exercise 23. SQL Syntax Error

**Scenario:** a query fails due to a misspelled column name.

**Answer:** do not retry. Fix code/schema/migration; log fingerprint and redacted error details.

### Exercise 24. Query Timeout from Missing Index

**Scenario:** a query consistently exceeds 2 seconds under the same predicates.

**Answer:** do not keep retrying. Inspect execution plans, indexes, cardinality, lock waits, and returned row counts.

### Exercise 25. Balance Debit Operation

**Scenario:** `UPDATE` subtracts 100 from balance and the connection drops before the response arrives.

**Answer:** do not retry blindly. Use operation IDs/idempotency keys, ledgers/unique constraints, and reconcile commit outcome.

### Exercise 26. Does Lock Timeout Always Roll Back the Transaction?

**Answer:** no universal rule. Behavior varies by DBMS, storage engine, and configuration. Inspect transaction state and roll back appropriately.

### Exercise 27. Query Completes Right Before Cancel

**Scenario:** the application calls `Statement.cancel()`, yet the query already returned results.

**Answer:** cancellation can arrive too late. Handle the race cleanly, close resources, and never assume the statement had no side effects.

### Exercise 28. Multi-Layer Timeouts

**Scenario:** gateway timeout is 3 seconds, query timeout is 5 seconds.

**Answer:** the gateway may sever the request before the query times out. Propagate remaining deadlines and keep query budgets smaller than the overall deadline.

### Exercise 29. Testing Retry Mapping

**Requirement:** test SQLSTATE `40001` and `23505`.

**Answer:** `40001` may be allowlisted for full-transaction retry; `23505` is a constraint conflict and should not retry as-is by default. Verify vendor codes and driver behavior.

### Exercise 30. User Clicks Cancel

**Question:** should the application retry a canceled query?

**Answer:** usually no. Cancellation signals that results are no longer needed. Halt work, clean up, and roll back appropriately.

## 30. Official Reference Documentation

Property names, units, and semantics vary by driver, DBMS, and version. Consult documentation matching your runtime environment:

- **JDBC — Statement.setQueryTimeout / cancel:** https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Statement.html
- **JDBC — Connection.setNetworkTimeout:** https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html
- **Spring — Transaction Management:** https://docs.spring.io/spring-framework/reference/data-access/transaction.html
- **PostgreSQL — Client Connection Defaults:** https://www.postgresql.org/docs/current/runtime-config-client.html
- **PostgreSQL — Error Codes:** https://www.postgresql.org/docs/current/errcodes-appendix.html
- **MySQL — Server System Variables:** https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html
- **MySQL — InnoDB Error Handling:** https://dev.mysql.com/doc/refman/8.4/en/innodb-error-handling.html
- **MariaDB — Aborting Statements:** https://mariadb.com/docs/server/ha-and-performance/optimization-and-tuning/query-optimizations/aborting-statements
- **SQL Server — SET LOCK_TIMEOUT:** https://learn.microsoft.com/en-us/sql/t-sql/statements/set-lock-timeout-transact-sql
- **SQL Server — XACT_STATE:** https://learn.microsoft.com/en-us/sql/t-sql/functions/xact-state-transact-sql
- **Oracle — JDBC coding tips:** https://docs.oracle.com/en/database/oracle/oracle-database/19/jjdbc/JDBC-coding-tips.html
- **Oracle — SELECT:** https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/SELECT.html
- **SQLite — busy_timeout:** https://www.sqlite.org/pragma.html#pragma_busy_timeout
- **SQLite — Interrupt API:** https://www.sqlite.org/c3ref/interrupt.html
- **SQLite — Result Codes:** https://www.sqlite.org/rescode.html

## Conclusion

Timeouts, cancellation, and retries are three related mechanisms that do not substitute for one another.

- **Timeouts** cap individual steps or whole requests; configure pool, connect/login, statement, lock, network, and request deadlines coherently.
- **Cancellation** requests halting work; it can arrive late and does not by itself prove a transaction rolled back.
- **Retries** apply only to recognized transient errors on safe operations while deadline remains, bounded by attempts, backoff, and jitter.
- **Deadlocks and serialization failures** normally require rolling back and re-running the entire transaction.
- **Syntax, permission, validation, and constraint errors** generally should not be retried as-is.
- **Lost connections around commit** produce ambiguous outcomes; use idempotency keys, unique constraints, and reconciliation before retrying writes.

Operational principle: **every request has a deadline; every query has an appropriate bound; every cancellation cleans up transactions and resources; and every retry has a reason, a budget, and idempotency protection.** When errors are classified properly and database state is known, applications recover cleanly from transient faults without turning brief blips into retry storms or writes into duplicate side effects.
