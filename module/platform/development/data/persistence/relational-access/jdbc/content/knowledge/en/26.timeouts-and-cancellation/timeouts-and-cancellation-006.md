# Distinguishing Java thread interruption from JDBC operation cancellation

## 1. A request timed out, yet SQL is still running?

In a Java application accessing a relational database with **JDBC**, an HTTP request may be canceled by the user, a `Future` task may time out, or the processing thread may be asked to interrupt. At that moment, `PreparedStatement.executeQuery()`, `executeUpdate()`, or `ResultSet.next()` may still be waiting for a response from the database.

A common mistake is thinking that calling `Thread.interrupt()` or `Future.cancel(true)` will immediately stop the SQL statement on the server. **There is no universal JDBC guarantee of this.** Thread interruption is a cooperative Java mechanism; canceling an SQL statement requires JDBC/driver mechanisms and database responsiveness.

JDBC provides `Statement.cancel()` to **request canceling execution of a running statement**. It can be called from a different thread than the one running the statement. However, `cancel()` is a *best-effort* request: the SQL may have already finished, the driver may lack full support, the cancel signal may arrive late, or the connection state may become uncertain.

Illustrative timeline:

```text
T0  Worker A: calls PreparedStatement.executeQuery()
T1  DB Server: executing heavy query
T2  HTTP request expires; coordinator thread requests cancellation
T3  Worker A: may still be stuck in JDBC I/O
T4  Statement.cancel(): sends cancel request via driver if supported
T5  Worker A: executeQuery() returns result or throws SQLException
T6  Application: releases ResultSet/Statement/Connection,
                 rolls back if needed, and determines business outcome
```

In this lesson, we distinguish **Java thread interruption**, **JDBC statement cancellation**, **timeouts across layers**, and **transaction rollback**, then build a safe coordination pattern for long-running queries, application expiration, or user-initiated "Cancel" clicks.

After this lesson, you will be able to:

- Explain why `Thread.interrupt()`, `Future.cancel(true)`, and `Statement.cancel()` are not equivalent.
- Configure `setQueryTimeout()`, understand `SQLTimeoutException`, and recognize driver limitations.
- Coordinate a cancel signal from another thread with `PreparedStatement`/`ResultSet` without holding connections indefinitely.
- Distinguish execution cancellation from `Connection.rollback()` and handle uncertain transaction outcomes.
- Set deadlines across multiple layers, classify errors, and test cancellation behavior against a real database.

## 2. Two distinct mechanisms: Java interruption and JDBC cancellation

### 2.1. `Thread.interrupt()` is a cooperative signal

When thread A calls:

```java
workerThread.interrupt();
```

The JVM sets the interrupt flag of the target thread. For Java operations **that support interruption** such as `Thread.sleep()`, `Object.wait()`, or certain blocking operations in `java.util.concurrent`, the thread may receive `InterruptedException`. For normal computation code, the application must check `Thread.currentThread().isInterrupted()` itself to stop cooperatively.

However, you cannot assume a JDBC call waiting on a socket will throw `InterruptedException` or that the database automatically stops when the thread is interrupted. Drivers may handle interruption differently, ignore it until the I/O operation completes, or translate it into a JDBC error type. **The Java thread interruption specification does not replace the driver's query cancellation contract.**

```java
try {
    // A Java operation capable of throwing InterruptedException.
    queue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt(); // Restore interrupt flag.
    return;                              // Exit task cooperatively.
}
```

Here `queue` is an already-declared `BlockingQueue`; this snippet only illustrates the rule for handling `InterruptedException`. Do not apply a `catch (InterruptedException)` rule to `executeQuery()` because that JDBC API normally throws `SQLException` and does not declare `InterruptedException`.

### 2.2. `Future.cancel(true)` does not confirm SQL stopped

`Future.cancel(true)` requests canceling the task and allows interrupting the executing thread. Returning `true` transitions the `Future` to the canceled state per the `Future` contract; **it is not confirmation that the SQL statement on the database was canceled and all resources were released**.

```java
import java.util.concurrent.Future;

// Assume task is a Future<?> returned by ExecutorService.submit(...).
boolean cancelAccepted = task.cancel(true);

// cancelAccepted only reflects the Future's cancellation status.
// Do not conclude the DB server has stopped executing SQL.
```

An HTTP request timing out may also only end **waiting for the response** at the web layer; the query in the worker and database can keep running. Without time and resource bounds, "orphaned" tasks can occupy the JDBC connection pool, threads, CPU, and DB locks.

### 2.3. `Statement.cancel()` asks the driver to cancel SQL

On `Statement` and its subclasses such as `PreparedStatement`, you can call:

```java
// From a coordinator thread different from the thread running executeQuery():
statement.cancel();
```

Per the JDBC API, `cancel()` can be called by one thread to cancel a statement executed by another thread. That **does not mean freely sharing the same `Connection` or `ResultSet` across multiple threads**: usually one thread owns the connection and statement lifecycle, while another thread only holds a reference to call `cancel()` when requested.

`cancel()` returns `void`, not a `boolean` reporting "successfully canceled". It may throw `SQLException`, and drivers interpret cancel requests differently. The SQL statement can also finish successfully right before or while the cancel signal is processed.

### 2.4. Quick comparison table

| API / signal | Direct target | What does it guarantee? | What does it NOT guarantee? |
|---|---|---|---|
| `Thread.interrupt()` | Interrupt flag of a Java thread | Thread receives the interrupt signal | JDBC I/O or SQL on DB will stop immediately |
| `Future.cancel(true)` | `Future` task state, may interrupt worker | Task is marked canceled if `cancel` succeeds | Statement stopped, transaction rolled back |
| `Statement.cancel()` | Executing JDBC Statement | Sends cancel request to driver when supported | Command certainly wrote nothing or rolled back |
| `Statement.setQueryTimeout(seconds)` | Driver-enforced execution limit for statement | Asks driver to time out statement at configured seconds | An absolute exact deadline on every DB |
| `Connection.rollback()` | Current transaction on the connection | Requests undoing uncommitted changes per DB contract | Canceling non-DB operations or undoing a completed commit |
| `Connection.abort(executor)` | Connection | Requests terminating connection and related resources | A multi-system transaction certainly rolled back immediately |

Separating **a request to stop work** from **evidence of business outcome** is the core principle.

## 3. Visualizing the path of a canceled request

```mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant Coordinator as Coordinator thread
    participant Worker as JDBC thread
    participant Driver as JDBC Driver
    participant DB as Database
    Worker->>Driver: PreparedStatement.executeQuery()
    Driver->>DB: Execute SELECT
    Client->>Coordinator: Cancel request / deadline expires
    Coordinator->>Worker: interrupt() [Java signal]
    Note over Worker,DB: SQL may still be running
    Coordinator->>Driver: Statement.cancel() [JDBC request]
    Driver-->>DB: Cancel signal if supported
    DB-->>Driver: Result or error/cancel
    Driver-->>Worker: Return result or SQLException
    Worker->>Worker: Close ResultSet/Statement and handle transaction
```

The diagram depicts one case with a dedicated cancel path. Sometimes `interrupt()` is handled directly by a driver; sometimes `cancel()` fails, or reading data remains slow due to socket/network conditions. Thus, **multi-layer cancellation** does not mean "blindly call all three APIs in every situation", but choosing mechanisms suited to the database contract, connection pool, and application deadline.

## 4. `setQueryTimeout()`: limiting SQL statement execution time

JDBC API:

```java
import java.sql.PreparedStatement;

// Statement already created from Connection.
statement.setQueryTimeout(10); // Unit: seconds.
int configuredSeconds = statement.getQueryTimeout();
```

`setQueryTimeout(int seconds)` specifies the maximum seconds the driver should wait for a statement to complete. Per JDBC, `0` usually means **no limit by statement query timeout**. Negative values are invalid; the driver may throw `SQLException` for invalid configurations, or `SQLFeatureNotSupportedException` if unsupported.

When a timeout occurs, JDBC provides `SQLTimeoutException`. However, do not assume **every** timeout is reported by drivers using this exact subclass: depending on DB/driver and failure path, other `SQLException`s or even connection errors may arrive. Inspect `SQLState` and vendor error codes to classify further.

Example of a parameterized query:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import javax.sql.DataSource;

public static long countOrders(DataSource dataSource, long tenantId)
        throws SQLException {
    String sql = """
            SELECT COUNT(*)
            FROM orders
            WHERE tenant_id = ? AND status = 'PENDING'
            """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setLong(1, tenantId);
        ps.setQueryTimeout(8); // Request execution timeout after 8 seconds.

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("COUNT query returned no row");
            }
            return rs.getLong(1);
        }
    } catch (SQLTimeoutException timeout) {
        // Preserve error so business layer decides response/retry.
        throw timeout;
    }
}
```

The snippet illustrates a standalone `SELECT` operation without manual transaction management. When `executeQuery()` returns, `ResultSet` and the statement are closed via `try-with-resources`. If the driver cannot cancel immediately, actual wait time may exceed eight seconds; and whether the driver applies the timeout while reading individual `ResultSet` rows also varies.

**Do not use query timeout instead of connection-open or network-read timeouts.** They govern different phases of a JDBC operation.

## 5. Different timeout layers and how they coordinate

A JDBC call typically spans multiple phases: borrowing a connection from the pool, establishing a DB connection if needed, sending SQL, waiting for DB processing, receiving the result set, reading rows/LOBs, and finally committing the transaction.

| Stage | Mechanism | Unit | What to remember |
|---|---|---|---|
| Borrowing connection from pool | Pool acquisition/borrow timeout | Usually ms | Specific to pool library; not a standard `Statement` API. |
| Logging in / creating connection | `DataSource.setLoginTimeout()` or `DriverManager.setLoginTimeout()` | Seconds | Support and behavior depend on DataSource/driver. |
| Statement execution | `Statement.setQueryTimeout()` | Seconds | Applies to statement; does not necessarily cover all I/O and fetching. |
| Connection network communication | `Connection.setNetworkTimeout(executor, ms)` | Milliseconds | Connection-level JDBC mechanism; support varies by driver, may make connection unusable. |
| Database-side limits | DB statement/lock timeouts | DB-dependent | May take effect even when the application loses connectivity. |
| Request/task deadline | `Future`, framework, or cancellation token | API-dependent | Only manages Java wait/task time unless wired to JDBC cancellation. |

### 5.1. Login timeout

`DataSource` provides:

```java
dataSource.setLoginTimeout(5);
int loginTimeoutSeconds = dataSource.getLoginTimeout();
```

This setting relates to connection establishment wait time per the DataSource contract. A connection pool may have a **connection borrow** limit distinct from login timeout—for example, when the pool is full. Do not rely on one login timeout value to guarantee requests never block waiting on the pool.

### 5.2. Network timeout

JDBC provides `Connection.setNetworkTimeout(Executor, int)` with time in milliseconds:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.Executor;

// Application-managed Executor; do not spawn a new thread pool
// per SQL statement.
Executor networkExecutor = managedExecutor;

try (Connection connection = dataSource.getConnection()) {
    int previousTimeoutMs = connection.getNetworkTimeout();
    connection.setNetworkTimeout(networkExecutor, 15000);
    // Perform JDBC operations within suitable bounds.
    // Restore configuration in connection-management layer if still healthy.
}
```

`managedExecutor` is an `Executor` declared at the application layer. `setNetworkTimeout()` can throw `SQLFeatureNotSupportedException` or `SQLException`; the driver uses the executor to complete internal timeout-related cleanup. Per JDBC, if a network timeout occurs, the connection may be closed/become unusable; do not blindly return that connection to the pool as healthy. With a connection pool or framework, configure network timeout where connections are owned and follow the pool's contract; do not arbitrarily mutate connection state managed by another transaction.

Network timeout generally bounds **waiting network communication**, and does not replace database limits on CPU execution time or lock waits. A shorter query timeout and a longer network timeout can be a sensible combination, though it must be measured in a real environment.

### 5.3. Computing a deadline from remaining budget

Suppose a request has a 12-second deadline, but already spent 4 seconds in authentication and pre-JDBC processing. Setting `setQueryTimeout(12)` could cause total time to exceed the request deadline. A better approach computes remaining time and passes an appropriate effective timeout:

```java
long started = System.nanoTime();
long budgetNanos = java.util.concurrent.TimeUnit.SECONDS.toNanos(12);

// After pre-DB business steps:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;
if (remaining <= 0) {
    throw new java.util.concurrent.CancellationException(
            "Request deadline exceeded");
}

// setQueryTimeout takes whole seconds and has second-level resolution.
// When remaining budget is < 1 second, use another deadline mechanism
// instead of rounding up and assuming it is a hard limit.
int seconds = (int) Math.min(
        30L,
        Math.max(1L, java.util.concurrent.TimeUnit.NANOSECONDS
                .toSeconds(remaining)));
statement.setQueryTimeout(seconds);
```

This illustrates time conversion for an SQL statement, **not an absolute deadline enforcer**. For tasks that must stop at millisecond granularity, additional application/driver/server mechanisms are needed. Use `System.nanoTime()` for relative elapsed durations; do not use `currentTimeMillis()` as a monotonic deadline clock.

## 6. Canceling a running query from another thread

`Statement.cancel()` is useful when the application has a "Cancel query" button or an HTTP request no longer needs results. To demonstrate safety, the following example creates **one instance per search**, never reusing it across requests. The worker owns the `Connection`, while the coordinator thread only sends a cancel signal to the published statement.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import javax.sql.DataSource;

record OrderSummary(long id, String status) {}

public final class CancelableOrderSearch {
    private final DataSource dataSource;
    private final AtomicBoolean cancelRequested = new AtomicBoolean(false);
    private final AtomicReference<PreparedStatement> running =
            new AtomicReference<>();

    public CancelableOrderSearch(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    // Called by JDBC worker exactly once per instance.
    public List<OrderSummary> search(long tenantId) throws SQLException {
        if (cancelRequested.get()) {
            throw new CancellationException("Canceled before execution");
        }

        String sql = """
                SELECT id, status
                FROM orders
                WHERE tenant_id = ?
                ORDER BY id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, tenantId);
            ps.setQueryTimeout(15);

            running.set(ps); // Publish statement so another thread can cancel().
            try {
                if (cancelRequested.get()) {
                    ps.cancel();
                    throw new CancellationException(
                            "Canceled before executeQuery");
                }

                List<OrderSummary> rows = new ArrayList<>();
                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        if (cancelRequested.get()) {
                            throw new CancellationException(
                                    "Canceled while reading results");
                        }
                        rows.add(new OrderSummary(
                                rs.getLong("id"),
                                rs.getString("status")));
                    }
                }

                if (cancelRequested.get()) {
                    throw new CancellationException(
                            "Canceled before returning results");
                }
                return List.copyOf(rows);
            } finally {
                running.compareAndSet(ps, null);
            }
        }
    }

    // Coordinator thread can call when the user cancels the request.
    public void requestCancel() throws SQLException {
        cancelRequested.set(true); // Remember request even if ps is not created yet.
        PreparedStatement statement = running.get();
        if (statement != null) {
            statement.cancel(); // Best effort; may throw SQLException.
        }
    }
}
```

**Boundaries of this example:**

1. `AtomicReference` safely publishes the `PreparedStatement` reference between two threads; `AtomicBoolean` remembers the cancel request if the statement has not been created yet or already finished. Each instance serves **one task only**; do not reuse `cancelRequested` across multiple searches.
2. Only the worker executes `executeQuery()`, `ResultSet.next()`, and `close()`. No other thread directly accesses `Connection` or iterates `ResultSet`; it only calls `cancel()` on the statement.
3. There is a **race** between checking the flag and starting `executeQuery()`. If the statement just finished or has not started yet, `cancel()` may not stop the work. Checking the flag while iterating and before returning prevents publishing results the application knows were canceled, though it gives no hard time guarantee.
4. `ps.cancel()` can throw `SQLException`. Code calling `requestCancel()` must handle/propagate the error and treat cancellation as unconfirmed; do not claim "DB canceled" merely because a Java flag changed.
5. When the worker exits, `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection`. Resource closing happens **only after the blocking call returns control**; if the driver stays stuck, verified network/server timeouts are needed.
6. If the read throws a JDBC error due to cancel, SQLState/vendor code may aid classification, though no single universal code applies across all DBs. Do not convert every `SQLException` into "canceled".
7. This is a **SELECT** example with no write transaction. If canceling a DML statement, commit state cannot be inferred from this cancellation flow.

In real applications, the coordinator typically keeps a map between internal request IDs and query handles to call `requestCancel()`. The map entry must be cleaned up when the task finishes; avoid retaining `Statement`s in unbounded global memory.

## 7. When `Future.cancel(true)` is called alongside `Statement.cancel()`

A system may use an `ExecutorService` to run queries alongside a cancel handle as in section 6:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

// Assume workers is an application-managed ExecutorService,
// and dataSource and tenantId are already declared in the caller.
CancelableOrderSearch query = new CancelableOrderSearch(dataSource);

Future<List<OrderSummary>> future =
        workers.submit(() -> query.search(tenantId));

// When deadline expires or user requests cancellation:
try {
    query.requestCancel(); // Send best-effort JDBC cancel signal.
} finally {
    future.cancel(true);   // Mark Future canceled and interrupt worker.
}

// Do not infer from future state that the SQL server stopped.
// ExecutorService is application-managed, not shut down per request.
```

The snippet illustrates structure, assuming `workers`, `dataSource`, and `tenantId` are defined. It is **not** advice to always call both APIs in a fixed order: `cancel()` can block or throw, while the worker may finish before the coordinator calls it. Actual timings must be verified with the driver.

Do not call `future.get()` after canceling to "wait for JDBC to surely finish": on a canceled `Future`, `get()` can throw `CancellationException` immediately even while the JDBC thread is still cleaning up resources or stuck in the driver. If you need proof the worker actually exited, track task/connection lifecycle separately.

When catching `InterruptedException` in the **coordinator** thread waiting on `Future.get()`, restore the interrupt flag via `Thread.currentThread().interrupt()` and propagate the cancellation request per the system contract. Do not swallow the interrupt and continue waiting indefinitely.

## 8. Canceling SQL does not equate to rolling back a transaction

Suppose a business operation runs three statements in one transaction:

```text
BEGIN TRANSACTION
    A: UPDATE inventory SET available_qty = available_qty - 1 ...
    B: INSERT INTO orders ...
    C: UPDATE reports ...        (runs very slowly)
    -> C is requested to cancel
ROLLBACK?
```

When `Statement.cancel()` successfully cancels `C`, that **does not automatically** establish that:

- Changes `A` and `B` were undone.
- The transaction is still in a continuable state.
- Statement `C` definitely had no effect.
- The connection is healthy to reuse.
- If a `COMMIT` was already sent, the transaction definitely did not commit.

The application must actively check and enforce its transaction policy. For an **all-or-nothing** operation, when a step times out or is canceled, you typically must `rollback()` the entire transaction once the driver returns control. Some DBs mark the transaction failed and permit only rollback; others allow continuing after certain errors. Do not generalize.

### Example: rolling back when a write query fails or is canceled

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.CancellationException;
import javax.sql.DataSource;

public static void reserveStock(
        DataSource dataSource, long productId, int quantity)
        throws SQLException {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    try (Connection connection = dataSource.getConnection()) {
        boolean originalAutoCommit = connection.getAutoCommit();
        if (!originalAutoCommit) {
            throw new SQLException(
                    "Example expects an unmanaged auto-commit connection");
        }
        connection.setAutoCommit(false);
        boolean transactionEnded = false;

        try {
            String sql = """
                    UPDATE inventory
                    SET available_qty = available_qty - ?
                    WHERE product_id = ?
                      AND available_qty >= ?
                    """;

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setInt(1, quantity);
                ps.setLong(2, productId);
                ps.setInt(3, quantity);
                ps.setQueryTimeout(6);

                if (ps.executeUpdate() != 1) {
                    throw new SQLException(
                            "Stock row missing or insufficient quantity");
                }
            }

            // Other mandatory steps in the transaction may follow.
            connection.commit();
            transactionEnded = true;

        } catch (SQLException | CancellationException error) {
            try {
                connection.rollback();
                transactionEnded = true;
            } catch (SQLException rollbackFailure) {
                error.addSuppressed(rollbackFailure);
            }
            throw error;
        } finally {
            // Do not re-enable auto-commit if rollback did not succeed.
            if (transactionEnded) {
                connection.setAutoCommit(originalAutoCommit);
            }
        }
    }
}
```

The code shows a method owning a transaction on a fresh connection; with a transaction manager, let the transaction management layer own commit/rollback. In practice, define handling rules for `SQLTimeoutException`, connection errors, and commit status at the service layer.

If a timeout occurs **during `commit()`**, the situation is especially hazardous: the database may have committed while the response never reached the application. A subsequent `rollback()` call does not prove changes were undone. For retriable writes, use request identifiers/idempotency, business keys, status checks, and reconciliation before retrying. Never blindly retry funds transfers or order creation based solely on a timeout error.

### Auto-commit makes undoing harder

If the connection has `autoCommit = true`, an `UPDATE` may already have committed when `executeUpdate()` completed, even if the Java-layer request is canceled immediately afterward. Throwing `CancellationException` after receiving a result does not undo already-committed data.

For multi-SQL transactions or high-risk operations, clearly define **commit boundaries** and verifiable outcomes; `Statement.cancel()` does not replace those boundaries.

## 9. Do not use closing the connection or `abort()` as a routine substitute for cancel

`Connection.close()` closes the logical connection; with a connection pool, this usually returns the connection to the pool. If one thread is executing SQL and another arbitrarily calls `close()` on the connection, driver/statement and transaction state become implementation-dependent. **Do not use concurrent `close()` as a primary cancellation mechanism** unless the pool explicitly contracts that behavior.

`Connection.abort(Executor)` is a stronger API: it asks to terminate the connection and release associated resources per driver capabilities. It can fit hung/untrustworthy connections, but:

- It is not guaranteed to be supported or immediate.
- Once aborted, statements and ResultSets attached to that connection are no longer usable.
- Abort cannot be treated as proof that a transaction rolled back or committed in a distributed business sense.
- With pools, follow the pool's **evict/invalidate connection** mechanism; do not directly abort a connection shared by another transaction.

An ordered decision flow works better than "trying to call every API": set query timeout and deadline upfront, request `cancel()` when needed, wait for the driver to return control, roll back if the transaction is still controllable, and discard unhealthy connections. If the cancel path fails, rely on pre-designed network/server timeouts.

## 10. Error classification and safe logging

Observable situations:

| Situation | Possible signal | Appropriate action |
|---|---|---|
| Statement exceeds query timeout | `SQLTimeoutException` or driver `SQLException` | Stop current processing; roll back if needed, classify error and connection state. |
| User cancels request | Cancel flag/`CancellationException` in Java; possible JDBC error from `cancel()` | Do not return stale results; clean up resources, resolve transaction. |
| Network drop reading `ResultSet` | Connection-class `SQLException`, SQLState often `08` class | Do not reuse broken connection; reconcile writes if any. |
| DB reports deadlock/serialization failure | Transaction-class `SQLException`; DB-specific code | Roll back transaction and consider retrying **the entire business operation** when safe. |
| `cancel()` returns normally yet query completes | `executeQuery()` may return a ResultSet | Check application cancel flag before using results. |
| Driver does not support cancel/timeout | `SQLException` or `SQLFeatureNotSupportedException` | Choose another DB/network/server mechanism; do not claim cancellation succeeded. |

For `SQLException`, useful fields are `getSQLState()`, `getErrorCode()`, exception class, and the `getNextException()` chain. Include a fixed operation identifier such as `orders.list-pending.v1`, wait duration, configured timeout, and transaction stage for tracing.

Example of a structured log entry:

```text
jdbc.cancel op=orders.list-pending.v1
    reason=request-deadline
    queryTimeoutSeconds=8
    cancelRequested=true
    queryTerminated=UNKNOWN
    transactionOutcome=NOT_APPLICABLE
```

`queryTerminated=UNKNOWN` is the prudent result if you only know a cancel request was sent without verifying worker/statement completion. For DML, `transactionOutcome=UNKNOWN` may be needed when commit/rollback outcome is unclear.

Avoid logging sensitive data in SQL with bound values, `PreparedStatement` parameters, tokens, connection URLs, or raw exception messages. Timeouts/cancellations typically happen under high load, so oversized logs can worsen performance issues.

## 11. Architecture for controlled deadlines and cancellation

A practical design clarifies **who owns** each resource:

- HTTP/gateway layer manages request deadlines and client disconnect signals.
- Service layer decides whether results are still needed, whether retries are allowed, and handles business responses.
- JDBC worker owns the connection, prepared statement, result set, and transaction boundary.
- Coordinator thread holds only a **short-lived cancel handle** or cancellation token; it never manipulates a connection used by another operation.
- Driver/DB interrupts SQL according to capability; server-side and network timeouts act as additional safety nets.
- Connection pool manages allocation, reclamation, and eviction of unhealthy connections.

```mermaid
flowchart TD
    Request["HTTP request with deadline"] --> Service["Service: business deadline/cancel token"]
    Service --> Worker["JDBC worker: DataSource -> Connection"]
    Worker --> Statement["PreparedStatement: query timeout"]
    Statement --> DB["Database: statement/lock timeout"]
    Service -. "cancel request" .-> Cancel["Statement.cancel() best effort"]
    Cancel -. "signal" .-> Statement
    Statement --> Finish{"Did JDBC return control?"}
    Finish -->|Yes| Cleanup["Close resources; rollback/commit per business logic"]
    Finish -->|No| Network["Protect via network/server timeout; handle broken connection"]
    Network --> Cleanup
```

Architectural decisions should be written down as policies:

1. **Limit concurrent JDBC tasks** relative to pool size and DB load. Canceled requests may still hold connections; do not spawn unbounded workers to compensate.
2. **Set timeouts before executing.** Waiting until a query is already slow to look for a Statement to cancel may leave no time for rollback.
3. **Never share a Connection across unrelated tasks.** Canceling one task must never disrupt another request's transaction.
4. **Use a dedicated statement/handle per task.** Canceling request A must never hit request B's statement through improper reuse.
5. **Separate retry policies for reads and writes.** SELECTs are easier to retry than DML, though still subject to deadlines and consistency; DML requires idempotency.
6. **Observe actual completion status.** A canceled `Future` is not proof the worker stopped. Monitor task completion and connection hold times.
7. **Test under load with the exact driver, DB, and connection pool.** Any assumption about interrupts, cancel, or network timeout must be empirically verified.

## 12. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `Future.cancel(true)` and saying "SQL canceled" | DB may keep running, holding locks or connections | Pair deadlines with `Statement.cancel()` and observe actual completion |
| Trusting `Thread.interrupt()` always throws `InterruptedException` from JDBC | Worker may remain blocked | Configure query/network/server timeouts and use cancel where supported |
| Calling `cancel()` after commit and expecting rollback | DB changes are already durable | Design transactions and idempotency; distinguish commit phase |
| Setting no query timeout | A faulty query can wait indefinitely | Use `setQueryTimeout()` suited to each query |
| Setting HTTP timeout without JDBC timeouts | HTTP stops waiting while worker/DB keep running | Propagate deadlines down to SQL execution |
| Using login timeout to bound all queries | Login timeout does not govern statement execution | Use the right timeout type for each stage |
| Calling `setQueryTimeout(0)` thinking "0 seconds" | Under JDBC, 0 means unlimited query timeout | Use positive second values when a limit is needed |
| One thread calling `close()` on another thread's connection | Driver/pool can enter unpredictable state | Use only supported cancel APIs and manage connection lifecycle |
| Swallowing all `SQLException`s from `cancel()` | Hides situations where the driver cannot cancel | Record controlled error metadata; report status unconfirmed |
| Marking transaction successful right after `executeUpdate() == 1` | Commit can still fail, roll back, or become uncertain | Confirm only after the appropriate transaction boundary |
| Automatically retrying DML after network/timeout errors | May create duplicate orders or double charges | Use idempotency and state reconciliation before retrying |
| Returning a connection with network timeout to pool unchecked | Subsequent requests hit errors or dirty transactions | Use pool health checks/eviction and handle broken connections |

## 13. Self-verification lab

**Setup:** Use a test database and a project-supported JDBC driver. Create dummy `orders` and `inventory` tables and configure a pooled `DataSource`. Never run load-inducing probes on user-facing systems.

### Lab A — Interrupting only the worker

1. Run a sufficiently long-running `SELECT` in a worker.
2. Call `Future.cancel(true)` without calling `Statement.cancel()`.
3. Record when the `Future` became canceled and when the worker actually exited `executeQuery()`/closed the connection.
4. Check on the DB whether the SQL is still running. Do not assume all drivers react identically.

### Lab B — Calling `Statement.cancel()`

1. Use one `CancelableOrderSearch` per task.
2. While the worker is inside `executeQuery()`, have the coordinator call `requestCancel()`.
3. Record `SQLException`, SQLState/vendor code, worker exit timing, and connection release.
4. Repeat when cancel runs **before** statement creation and **right after** query completion to observe races.

### Lab C — Query timeout and network timeout

1. Set `setQueryTimeout(2)` on a statement and run a long query; observe whether the driver returns `SQLTimeoutException` or another error.
2. Simulate slow/dropped networks in a controlled test environment to distinguish network timeout from query timeout.
3. Measure actual durations instead of assuming exact bounds.
4. Check connection state when a network timeout occurs and how the pool evicts it.

### Lab D — Transaction with a canceled step

1. Open a transaction with `autoCommit = false`; run a small `UPDATE` followed by a slow statement.
2. Cancel the slow statement. Once the driver returns control, call `rollback()` if the connection is still controllable.
3. Query the data again on another connection, confirming the first update was not committed when rollback succeeded.
4. Simulate a commit/network error in the test environment and build an `UNKNOWN` + reconciliation policy rather than blind retries.

### Self-assessment questions

- Why does `Future.cancel(true)` returning `true` not prove the database stopped running SQL?
- Which JDBC API is designed for one thread to request canceling a statement executed by another thread?
- How do `setQueryTimeout()` and `setNetworkTimeout()` differ in goal and unit?
- If `cancel()` is called after an `UPDATE` has already committed, can it be used to undo the data?
- Why should `SQLTimeoutException` not be treated as proof that all changes rolled back?
- When a request times out during `commit()`, what makes retrying DML dangerous?
- If the worker is canceled while `ResultSet.next()` is still waiting on the network, which layers of protection should be considered?

### Key takeaways

**Java thread interruption and JDBC cancellation are two separate mechanisms.** `Thread.interrupt()` and `Future.cancel(true)` manage Java task signals/state, whereas `Statement.cancel()` asks the driver to cancel running SQL; **neither guarantees the transaction rolled back**. `Statement.setQueryTimeout()` bounds execution time per driver capability, while login/network/server timeouts protect other stages. Clearly manage `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` lifecycles; coordinate cancellation tokens with cancel and timeouts; roll back transactions when appropriate; and verify commit status before retrying write operations. Testing on a real DB/driver is mandatory to evaluate cancellation effectiveness.
