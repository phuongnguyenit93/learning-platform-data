# Canceling a statement with `Statement.cancel()` and checking support in JDBC

In the **Timeouts and Cancellation** chapter, a JDBC application sometimes needs to stop an SQL statement that has been running too long: the user closes the search screen, an HTTP request expires, an analytical query scans too much data, or an `UPDATE` is waiting for a lock. Java cannot simply "stop waiting" and assume the SQL statement stopped on the database. To ask the DBMS to cancel an executing operation, JDBC provides **`Statement.cancel()`**.

This lesson explains how to call `cancel()` on a `Statement` or `PreparedStatement`, the limitations of cancellation, how to verify whether the driver/DBMS actually supports it, and how to coordinate it with query timeout, network timeout, transactions, and connection pools. This is an essential part of mastering **JDBC** so Java applications access relational databases via drivers, `DataSource`, `PreparedStatement`, `ResultSet`, and standard APIs for CRUD, batching, error handling, and performance.

After this lesson, you will be able to:

- Distinguish **stopping waiting in Java** from **requesting statement cancellation at the DBMS**.
- Call `Statement.cancel()` from another thread while an SQL statement is running, without sharing JDBC objects recklessly across threads.
- Understand why `cancel()` is a **best-effort** mechanism that returns no confirmation status that the statement stopped.
- Build a safe integration probe to evaluate driver cancellation capability, rather than guessing from the DBMS name.
- Choose the right `setQueryTimeout()`, `setNetworkTimeout()`, login timeout, and application deadline.
- Handle transactions/connections after cancellation and avoid retries that cause unintended side effects.

## 1. What does `Statement.cancel()` actually do?

JDBC defines the method:

~~~java
void cancel() throws SQLException;
~~~

This method belongs to the `java.sql.Statement` interface. Because `PreparedStatement` and `CallableStatement` extend `Statement`, they also have `cancel()`.

Meaning: **requests cancellation of the SQL statement currently being executed by this Statement object**, if both the DBMS and JDBC driver support cancellation. JDBC allows **one thread to call `cancel()` on a statement currently being executed by another thread**.

Conceptual illustration:

~~~text
Thread A (executes SQL)         Thread B (monitors time)
         |                                  |
         |--- executeQuery() ------------->| DBMS
         |                                  |
         |       SQL still running          |
         |                                  |--- timeout/deadline
         |                                  |--- statement.cancel()
         |<----- result or error -----------| DBMS/driver
         |
         |--- close ResultSet/Statement
~~~

**`cancel()` is not a guaranteed "kill" button.** A normal return only means the method reported no error at that moment; because its return type is `void`, **there is no `true/false` value confirming that the SQL statement actually stopped**.

Possible outcomes:

1. The driver sends the cancel request and the DBMS stops the running statement; the executing thread typically receives an `SQLException` or related exception.
2. The SQL statement finished before the cancel signal arrived; results may return successfully.
3. The DBMS or driver does not support cancellation, or fails to perform cancellation at the right point.
4. The network connection is having issues, so the cancel signal does not reach the server, arrives late, or its processing status is unknown.
5. `cancel()` throws `SQLException` because the connection or statement is closed, or cancellation is unsupported.

**Do not equate "called `cancel()`" with "rolled back the transaction".** Canceling an SQL statement, rolling back a transaction, and closing a connection are three distinct actions.

## 2. Distinguishing five common time limits

An application may have multiple timeout layers. They serve different purposes:

| Mechanism | Unit / API | Primary effect | Guarantees stopping SQL on the DBMS? |
| --- | --- | --- | --- |
| **`Statement.cancel()`** | Cancel request without a timeout parameter | Attempts to cancel the statement currently running on the statement | **No**, depends on driver/DBMS and execution state |
| **Query timeout** | `Statement.setQueryTimeout(int seconds)` | Gives the driver an execution time limit for the SQL statement | Does not guarantee immediate stop; implementation depends on driver |
| **Network timeout** | `Connection.setNetworkTimeout(Executor, int milliseconds)` | Limits wait time for connection network operations per driver | Not equivalent to query cancellation; may cause the connection to be closed |
| **Connection/login timeout** | `DataSource.setLoginTimeout(int seconds)` or driver/pool settings | Limits establishing/acquiring a connection per support | No, occurs before the query runs |
| **Java-layer deadline** | `Future.get(timeout, unit)`, HTTP deadline, scheduler | Limits how long **the caller waits** | No; SQL may continue running on the server |

In addition, DBMSs typically have their own timeout settings such as statement execution time, lock waiting, or transaction duration. Syntax and behavior are **not portable** across database systems.

### `setQueryTimeout()` vs `cancel()`

~~~java
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT id, status FROM orders WHERE status = ?")) {

    ps.setQueryTimeout(10); // seconds, not milliseconds.
    ps.setString(1, "PENDING");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            consumeOrder(rs.getLong("id"), rs.getString("status"));
        }
    }
}
~~~

`setQueryTimeout(10)` asks the driver to limit SQL execution time in seconds. `0` means no query timeout limit is set via this API; it does not mean the query will not face other timeouts at the DBMS or network layer.

When the driver determines query timeout is exceeded and has at least attempted to cancel the running statement, JDBC may throw `SQLTimeoutException`. Another driver may report a different `SQLException`, or not support timeouts as expected. **Do not treat every `SQLException` as a query timeout.**

Calling `cancel()`, on the other hand, is triggered **actively** by code—for instance, when a user clicks "Cancel". Both can be combined: query timeout acts as a JDBC guardrail, while `cancel()` reacts to deadlines or user actions.

### `Future.get(timeout)` is not JDBC cancel

~~~java
Future<Integer> job = executor.submit(() -> slowDatabaseCall());
int result = job.get(5, TimeUnit.SECONDS);
~~~

If `get(5, SECONDS)` throws `TimeoutException`, it only means **the calling thread did not receive the result on time**. The task inside the executor **may still be running** and holding a connection, locks, or DBMS resources.

Similarly, `Future.cancel(true)` requests interrupting the Java thread if the task is running; **it does not guarantee the driver will send an SQL cancel command to the DBMS**. Actively wire a mechanism that calls `Statement.cancel()` and manages the connection if you need that behavior.

## 3. Calling `cancel()` from another thread: the right execution model

A thread blocked inside `executeQuery()` may have no opportunity to call `cancel()` itself. Therefore, a monitoring thread or a thread receiving a user signal often has to call `cancel()`.

You must **share only the ability to cancel an active statement**, without turning `Connection` or `PreparedStatement` into objects used for arbitrary SQL across multiple threads.

~~~mermaid
sequenceDiagram
    participant C as Coordinator thread
    participant W as JDBC worker thread
    participant DB as DBMS
    C->>W: Submit read task
    W->>DB: executeQuery()
    Note over W,DB: SQL executing or waiting on locks
    C->>C: Deadline expires
    C->>W: Obtain active Statement reference
    C->>DB: statement.cancel() via driver
    DB-->>W: Result / SQLException / may still continue
    W->>W: Close ResultSet, Statement, Connection on exit
    Note over C,W: Cancel requested, does not mean stopped successfully
~~~

A statement reference shared between two threads must have **safe memory publication**, such as `AtomicReference<PreparedStatement>`. Do not use a plain unsynchronized field and assume the coordinator thread will always see it in time.

### Java 17+ example: Java-side deadline and controlled cancel request

The following example uses **one `Connection` and one `PreparedStatement` per task**, executing a read-only `SELECT` inside an application-managed executor. The coordinator thread calls `cancel()` if waiting exceeds the limit.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicReference;

public final class CancelableQueryService {
    private final DataSource dataSource;
    private final ExecutorService jdbcWorkers;

    public CancelableQueryService(
            DataSource dataSource, ExecutorService jdbcWorkers) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.jdbcWorkers = Objects.requireNonNull(jdbcWorkers);
    }

    public long countPending(Duration waitLimit)
            throws InterruptedException, ExecutionException,
                   TimeoutException {

        if (waitLimit == null || waitLimit.isZero()
                || waitLimit.isNegative()) {
            throw new IllegalArgumentException(
                "waitLimit must be greater than 0");
        }

        // This reference only serves cancel() from the coordinator thread.
        AtomicReference<PreparedStatement> active =
            new AtomicReference<>();

        Future<Long> running = jdbcWorkers.submit(() -> {
            String sql = """
                SELECT COUNT(*) FROM orders WHERE status = ?
                """;

            // JDBC thread owns and closes its own resources.
            try (Connection conn = dataSource.getConnection();
                 PreparedStatement ps = conn.prepareStatement(sql)) {

                ps.setString(1, "PENDING");
                ps.setQueryTimeout(20); // Secondary guardrail if supported.

                active.set(ps);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException(
                            "COUNT query returned no rows");
                    }
                    return rs.getLong(1);

                } finally {
                    // Prevent coordinator from canceling statement
                    // after task has left query execution phase.
                    active.compareAndSet(ps, null);
                }
            }
        });

        try {
            return running.get(
                waitLimit.toMillis(), TimeUnit.MILLISECONDS);

        } catch (TimeoutException | InterruptedException deadline) {
            PreparedStatement ps = active.get();

            if (ps != null) {
                try {
                    ps.cancel(); // Called from another thread.
                } catch (SQLException cancelError) {
                    deadline.addSuppressed(cancelError);
                }
            }

            if (deadline instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }

            // Do not assert that the worker has stopped at this point.
            throw deadline;
        }
    }
}
~~~

Usage example:

~~~java
ExecutorService workers = Executors.newFixedThreadPool(4);

CancelableQueryService service =
    new CancelableQueryService(dataSource, workers);

try {
    long pending =
        service.countPending(Duration.ofSeconds(5));
    System.out.println("Pending orders: " + pending);

} catch (TimeoutException timeout) {
    System.err.println(
        "Requested cancellation of overdue query; actual status must be tracked"
    );
}
~~~

`workers` is an executor owned by the application; when the application stops, it must be shut down according to an appropriate lifecycle. This example is a **model explaining cancellation mechanics**, not a full production implementation covering quotas, graceful shutdown, hard timeouts, and monitoring of uncancelable queries.

**Important details in the code:**

1. `Future.get(...)` limits how long **the caller waits**, while `ps.cancel()` is a separate request to the JDBC driver.
2. `AtomicReference` makes the created statement visible to the coordinator thread. It **does not lock** statement closing; if the query just finished, `cancel()` may race with `close()` and throw `SQLException`. The code records the error instead of claiming it was canceled.
3. If the deadline expires while the task **has not started yet**, `active.get()` may be `null`; there is no statement to cancel yet. Manage the executor queue and task-wide deadline at the coordinator layer if hard bounds are needed.
4. If the DBMS **ignores cancellation**, the worker can still continue running after `countPending()` has thrown `TimeoutException`. Do not log "SQL canceled successfully" based solely on the timeout.
5. Only the worker thread closes its `ResultSet`, `Statement`, and `Connection` on exit. The coordinator thread **never** concurrently uses that connection for another SQL statement.
6. The example only runs `SELECT COUNT(*)`, limiting the risk of business side effects if cancellation arrives too late. For `UPDATE`/`INSERT`, dedicated transaction and reconciliation policies are needed.

To make this production-ready, track tasks still running after cancel, limit total unresponsive connections/tasks, enforce connection termination via driver/pool mechanisms if needed, and avoid creating a separate executor per request.

## 4. Timing races during cancellation

A reliable cancellation mechanism must tolerate multiple event orderings:

| Scenario | What can happen | How the application should react |
| --- | --- | --- |
| `cancel()` called **before** `executeQuery()` | Statement is not executing yet; the call may not affect the upcoming query | Track task state; do not rely on early cancel to block an SQL statement about to run |
| `cancel()` called while query is running | DBMS may stop the query or decline cancellation | Wait for worker to return and inspect result/exception |
| Query finishes **right before** cancel | `executeQuery()` may succeed; cancel has nothing left to stop | A successful result may arrive past the deadline; apply business policy |
| Query finishes and statement closes | `cancel()` may throw `SQLException` | Record the race; do not treat the SQL execution as failed |
| Driver fails to deliver cancel signal | Worker keeps waiting or network is broken | Bound wait time, manage/evict broken connections |
| Reusing Statement too soon | A late cancel command may affect an unintended operation | Never reuse the same statement for another task while cancel outcome is uncertain |

**Recommendation:** One running statement belongs to **one business operation**, created and closed within that operation's scope. Do not maintain a shared statement reused across requests; this drastically reduces cross-cancellation risk.

If a UI has a "Cancel" button, clearly define three states:

~~~text
RUNNING → CANCEL_REQUESTED → FINISHED
                         ↘ CANCELLED_OR_FAILED
                         ↘ STILL_RUNNING / UNKNOWN
~~~

The `CANCEL_REQUESTED` state only means the application attempted to send the signal. To mark it truly stopped, you must observe **that the JDBC task exited** and handle transaction/connection state. If there is no response yet, accurately display `STILL_RUNNING` or `UNKNOWN`.

## 5. Checking `cancel()` support: there is no single portable flag

This is an easily misunderstood point: in the standard `java.sql.DatabaseMetaData` API, **there is no universal method like `supportsStatementCancel()` or `supportsCancel()`** to ask whether the driver can actually cancel every query.

Metadata methods like `supportsTransactions()`, `supportsBatchUpdates()`, `supportsStatementPooling()`, or `supportsResultSetType()` describe other capabilities. They **do not prove whether `Statement.cancel()` works**.

A practical verification strategy has three layers:

1. **Official documentation** for the exact DBMS, JDBC driver version, and server version; read limitations of `cancel()` for running queries, lock waits, batches, stored procedures, and network conditions.
2. **Integration tests** on a test database, with an operation known for certain to be waiting or long-running; call `cancel()` from another thread and observe whether it terminates.
3. **Production observability** via metrics (cancellation requested, query stopped, duration, still-running, failures, connection evictions), without turning a one-time test into an absolute guarantee.

### Does `cancel()` returning normally mean it is supported?

**Not enough.** It can return when the statement has not started, the query already finished, or the driver sent the request while the DBMS did not respond in time. You must **observe the SQL execution thread** to evaluate effectiveness.

### What does throwing `SQLFeatureNotSupportedException` or `SQLException` mean?

It signals that the operation failed or is unsupported in this situation; inspect `SQLState`, error code, and driver docs. However, a single connection error or closed-statement error is **not enough to conclude all queries are uncancelable**.

## 6. Safe integration test scenario using two connections

Standard SQL has no universal portable "sleep" function across all DBMSs. Using the DBMS's locking mechanism, we can create a **controlled lock-wait** scenario to evaluate cancel without expensive random queries.

Standalone test table:

~~~sql
CREATE TABLE jdbc_cancel_probe (
    id BIGINT PRIMARY KEY,
    counter_value BIGINT NOT NULL
);

INSERT INTO jdbc_cancel_probe (id, counter_value)
VALUES (1, 0);
~~~

Execute only in a **test database**. Do not create lock waits on production data or real user connections.

### Test steps

| Step | Connection A | Connection B / other thread |
| --- | --- | --- |
| 1 | `setAutoCommit(false)` | `setAutoCommit(false)` |
| 2 | `UPDATE jdbc_cancel_probe SET counter_value = counter_value + 1 WHERE id = 1`, keep transaction uncommitted | — |
| 3 | Hold lock on row `id = 1` | Run `UPDATE` on the same row; on DBMSs supporting row locks, the operation typically waits on A |
| 4 | Keep transaction open within test bounds | After confirming B is waiting, coordinator thread calls `statementB.cancel()` |
| 5 | — | Record timing and see whether `executeUpdate()` finishes/throws an exception |
| 6 | — | `rollback()` transaction B; verify whether the connection is safe to reuse |
| 7 | `rollback()` transaction A to release the lock | — |
| 8 | Verify data returned to initial state, clean up test table | — |

Diagram:

~~~mermaid
sequenceDiagram
    participant A as Connection A
    participant B as Connection B (worker)
    participant M as Monitor thread
    participant DB as Test DBMS
    A->>DB: UPDATE id=1 (hold lock)
    B->>DB: UPDATE id=1 (wait on A's lock)
    Note over B,DB: Must confirm B is actually waiting
    M->>B: statementB.cancel()
    DB-->>B: May throw SQLException / finish / remain unresponsive
    B->>DB: ROLLBACK after exiting execute phase
    A->>DB: ROLLBACK, release lock
    M->>DB: Verify values, logs, and connection state
~~~

**Evaluation criteria:**

- You must have evidence that B is actually running/waiting (from server monitoring, logs, or DBMS inspection tools), not merely guessing after a `Thread.sleep()`.
- The test must have a **deadline and resource cleanup path** even if the driver stops responding. You can use network timeout, server-side timeout, or DBMS-appropriate forced session termination in tests.
- If B hits a lock timeout on its own before `cancel()` arrives, the test **does not prove cancel works**.
- If A releases the lock before the cancel attempt, B may complete normally: the result is also **inconclusive**.
- Lock mechanics and how `UPDATE` blocks depend on the DBMS, storage engine, isolation level, and query plan. If a DBMS does not lock this way, design an equivalent scenario appropriate for that DBMS.
- After canceling, verify there are no dangling transactions or broken connections in the pool; do not treat `cancel()` returning as the end of the test.

### Required test matrix

A single `SELECT` test does not represent all operations. Test groups relevant to your workload:

| Group | Question to answer |
| --- | --- |
| Long read query | Does `cancel()` make the query return early? |
| `UPDATE` waiting for a lock | Does it stop waiting and release related resources? |
| Batch `executeBatch()` | If canceled mid-way, what happens to update counts, transaction, and rollback? |
| `ResultSet` mid-read | Does the driver respond when canceled during fetch/`next()`? |
| Network outage or unresponsive DBMS | Does cancel block or fail to reach the server? |
| Post-cancel | Can the statement/connection continue to be used safely or must it be discarded? |

Do not write "infinite SQL" tests without bounds and cleanup procedures. The goal is **controlled verification**, not creating hazardous load.

## 7. After `cancel()`, what state is the transaction in?

`Statement.cancel()` is **not** `Connection.rollback()`. When the application is in `autoCommit = false` mode, after an SQL statement is canceled, several outcomes are possible:

- The DBMS cancels only the executing statement while **keeping the transaction open**.
- The DBMS marks the transaction **aborted/failed**, requiring a rollback before continuing.
- A severe error causes the entire transaction to be rolled back by the DBMS.
- The connection fails or loses network connectivity; the application **does not know for certain** how far the server progressed.

Therefore, **there is no universal JDBC rule that every cancellation rolls back the entire transaction**.

### Different DBMS examples

With **PostgreSQL**, a canceled statement commonly reports `SQLSTATE 57014` (`query_canceled`). Inside a manual transaction, after a statement error the transaction may enter a failed/aborted state; subsequent normal commands may receive `25P02` until rolled back or rolled back to a valid savepoint created before the error.

With **MySQL**, the message "Query execution was interrupted" often corresponds to vendor code `1317` and an SQLSTATE such as `70100` under certain conditions/drivers. However, post-cancel transaction state depends on the storage engine, statement type, configuration, and cancellation method; do not apply PostgreSQL rules verbatim to MySQL.

**Do not hard-code policy around a single code for all DBMSs.** `SQLException.getSQLState()` and `getErrorCode()` help diagnose, but must be paired with the exact driver/DBMS.

### Safe policy for write operations

If a business operation has multiple required steps and an `UPDATE`/`INSERT`/batch is canceled:

1. Stop the business unit of work and send no further SQL on that connection until state is determined.
2. Wait for **the executing thread** to return or exit the JDBC phase; avoid calling rollback concurrently from the monitor thread if the driver does not support multi-threaded connection use.
3. While the connection is still usable, call `rollback()` on the whole transaction if business logic requires all-or-nothing.
4. If rollback fails, record both the primary error and rollback error; treat the connection as **untrustworthy** and handle per pool/driver policy.
5. Only retry in a new transaction once outcome state and idempotency of the operation are verified.

Typical handling inside the **connection-owning thread**:

~~~java
conn.setAutoCommit(false);
try {
    // Execute SQL/batch that another thread might cancel().
    runBusinessStatements(conn);
    conn.commit();

} catch (SQLException | RuntimeException failure) {
    try {
        conn.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
~~~

This is a simple pattern showing that rollback belongs to the **transaction owner**. Complete code must manage restoring `autoCommit`, connection lifecycle, uncertain commit errors, and pool interactions. Do not unconditionally set `conn.setAutoCommit(true)` before rollback succeeds: switching mode while a transaction is open can commit unintended partial work.

### When `autoCommit = true` is enabled

Each statement has automatic commit boundaries per JDBC rules. If an SQL statement or batch had part of its work committed before cancellation arrived, `rollback()` **cannot undo the committed portion**. In particular, a "cancel request" **does not replace business compensation mechanisms**.

For critical writes such as payments or order creation, cancellation after a deadline may occur **after the DBMS committed but before Java saw the result**. You need an idempotency key, `UNIQUE` constraints, and reconciliation via a healthy connection before retrying.

## 8. `cancel()` while reading a `ResultSet` or processing a batch

### 8.1. Reading a large `ResultSet`

A `SELECT` may finish `executeQuery()`, yet the driver still transfers data as the application repeatedly calls `rs.next()`. If the application wants to cancel during fetch, the effectiveness of `Statement.cancel()` **depends on how the driver/server performs fetching**:

~~~java
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT id, payload FROM archive ORDER BY id")) {

    ps.setFetchSize(200);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            consumeRow(rs.getLong("id"), rs.getString("payload"));
        }
    }
}
~~~

`setFetchSize(200)` is only a **hint for row count per fetch batch**, not a timeout or cancellation mechanism. While `consumeRow(...)` is executing application Java code with no JDBC I/O, calling `cancel()` may not stop it. Add an application-layer cancellation flag, such as `AtomicBoolean stopRequested`, and check it between rows/chunks.

**Data already sent to the client or processed outside the DBMS cannot be "pulled back" via `cancel()`.** If you already wrote to a file, called an external API, or generated half a report, design cleanup or incomplete-result marking at the application layer.

### 8.2. Canceling `executeBatch()`

When running a batch, `Statement.cancel()` can request stopping the running SQL, but **does not guarantee the entire batch was undone**. The driver may already have executed some statements; the outcome may be `BatchUpdateException`, `SQLException`, timeout, or another state.

If the business operation requires an atomic batch:

~~~java
conn.setAutoCommit(false);
try (PreparedStatement ps = conn.prepareStatement(
        "UPDATE inventory SET available = available - ? WHERE id = ?")) {

    for (InventoryChange change : changes) {
        ps.setInt(1, change.quantity());
        ps.setLong(2, change.productId());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    verifyCounts(counts); // Throw business error if needed.
    conn.commit();

} catch (SQLException failure) {
    // Pattern: transaction owner rolls back after execute has exited.
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        failure.addSuppressed(rollbackError);
    }
    throw failure;
}
~~~

`InventoryChange`, `changes`, and `verifyCounts` are illustrative business components. The point is to show that **cancellation does not replace checking batch results and rolling back**.

With `BatchUpdateException`, `getUpdateCounts()` can indicate which commands executed or were attempted, though it does not prove they committed. `Statement.SUCCESS_NO_INFO` does not mean failure; `Statement.EXECUTE_FAILED` indicates a failed statement in driver modes that continue through a batch.

## 9. When `cancel()` fails to stop it: escalation steps

In production, you need a policy for when **cancel has no effect** or takes too long:

~~~mermaid
flowchart TD
    A["Deadline exceeded"] --> B["Send Statement.cancel() once"]
    B --> C{"Has JDBC thread exited?"}
    C -- "Yes" --> D["Inspect result/error; handle transaction"]
    C -- "No" --> E["Monitor for a bounded grace period"]
    E --> F{"Has thread exited?"}
    F -- "Yes" --> D
    F -- "No" --> G["Mark connection untrustworthy"]
    G --> H["Enforce network timeout / abort / pool eviction policy"]
    H --> I["Check server state and reconcile if writes occurred"]
~~~

Available tools include:

- **`Connection.setNetworkTimeout(Executor, milliseconds)`**: a JDBC mechanism to bound network operations per driver support. It may lead to closing the connection, **not an equivalent to canceling individual SQL statements**.
- **`Connection.abort(Executor)`**: requests terminating the connection, stronger than statement cancellation. Understand its impact on running transactions and driver support.
- **Connection pool eviction** or discarding broken connections: pool-specific; there is no universal standard JDBC call across all pools.
- **Server-side timeout/cancellation**: such as setting SQL execution/lock-wait limits or DBMS session termination tools, with controlled permissions and scope.
- **Concurrency limits and circuit breakers**: prevent every timed-out request from leaving a query/server session running indefinitely.

**Do not treat `Connection.close()` called from another thread as a portable immediate cancel.** Calling close while a query is running differs across drivers; some operations may block, error, or affect transactions. Hard termination must be a dedicated policy tested in the actual environment.

When a query refuses to cancel, do not return that connection to the pool as a healthy connection for the next request to reuse right away. Handle it from the connection/pool ownership layer according to driver capabilities and track connections needing eviction.

### Avoiding a "retry storm" after cancellation

If many requests time out concurrently because the DBMS is overloaded, immediately retrying all of them adds more load and worsens the outage. Where retries are permitted, ensure:

- Cap attempt count and total duration.
- Use backoff with jitter and limit concurrent JDBC tasks.
- Retry only when the operation is idempotent or the previous transaction was verified not to have committed.
- Distinguish user-initiated cancellations from system failures.
- Do not retry invalid SQL or deterministic constraint violations.

## 10. Monitoring and diagnostics in the application

To know how well `Statement.cancel()` actually works, record **requesting cancellation** and **execution outcome** as two separate events.

| Metric/log | Purpose |
| --- | --- |
| `query_started` | Total JDBC tasks started |
| `cancel_requested` | How many cancellation requests were sent |
| `cancel_call_failed` | How many times `cancel()` threw an error |
| `query_finished_after_cancel` | Worker exited after cancel request |
| `query_still_running_after_grace` | Query did not respond within the allowed grace period |
| `query_timeout_count` | Queries expired by driver/server or application deadline, recording the source |
| `transaction_rollback_failed` | Cases where cleaning up transaction state failed |
| `connection_evicted_after_cancel` | Connections discarded because they were no longer trustworthy |
| `time_to_stop_after_cancel` | Latency from cancel request until SQL actually finished |

Useful structured log fields:

~~~text
operation=search_orders
request_id=...
driver=...
dbms=...
elapsed_ms=...
query_timeout_seconds=...
cancel_requested=true
cancel_call_error=none
execution_outcome=sql_exception|success|still_running|unknown
sql_state=...
vendor_code=...
transaction_outcome=rolled_back|committed|unknown
~~~

**Do not log raw SQL with sensitive parameters.** With parameterized SQL, prefer query names, non-sensitive business identifiers, correlation IDs, and diagnostic metadata.

Do not group all states under a single "timeout" label: user-canceled queries, driver query timeouts, socket/network timeouts, DBMS lock timeouts, and Java deadlines have different causes and impacts.

## 11. Common mistakes

| Wrong practice | Consequence | Right practice |
| --- | --- | --- |
| Only calling `Future.get(timeout)` and assuming the DB stopped | SQL may keep running and holding the connection | Send `Statement.cancel()`, monitor worker, and clean up |
| Only calling `Future.cancel(true)` to cancel JDBC | Thread interrupt does not guarantee sending cancel to DBMS | Use tested JDBC/driver mechanisms |
| Treating `cancel()` returning normally as successful cancellation | API returns `void`; query may already be done or still running | Observe execution thread outcome |
| Calling `cancel()` on a statement shared across multiple requests | Risk of canceling another operation by mistake | Each task uses its own statement |
| Running SQL concurrently on the same connection across threads | State contention, unpredictable driver behavior | One thread owns the transaction; another only requests cancel |
| Calling `rollback()` immediately from the monitor thread while worker still uses connection | May cause races and undefined errors | Wait for executing thread to exit, then transaction owner rolls back |
| Assuming cancel automatically rolls back the transaction | Transaction may stay open or aborted | Inspect and roll back per DBMS rules |
| Setting `autoCommit = true` before rollback succeeds | Risks committing unwanted partial data | End the transaction safely before restoring |
| Skipping support checks, relying only on driver name | Behavior differs by version/query/DBMS | Read documentation and run integration tests |
| Using `setQueryTimeout(5000)` intending 5 seconds | Unit is **seconds**, not ms | Pass `5` if you want 5 seconds |
| Confusing `setNetworkTimeout` with query timeout | May close the connection unexpectedly | Choose the mechanism for the right timeout layer |
| Using cancel as SQL injection defense | Cancel does not validate SQL safety | Use parameterized `PreparedStatement` |
| Retrying immediately after canceling an auto-commit write | May create duplicate data | Idempotency and state reconciliation |
| Using `Thread.sleep()` and concluding cancel is supported | Query may not have started or finished on its own | Test while observing server state |
| Logging "CANCELLED" right when calling cancel | Misleads monitoring | Distinguish requested, stopped, and unknown |

## 12. Practice scenarios

**Scenario A.** A `PreparedStatement.executeQuery()` has been waiting a long time. The UI thread calls `statement.cancel()` and receives no exception. Can it immediately show "SQL definitively canceled"?

**Answer:** No. `cancel()` does not return confirmation of successful cancellation. You must wait for the SQL execution thread to finish, inspect the result or exception, and check resources.

**Scenario B.** `Future.get(3, SECONDS)` throws `TimeoutException` without calling `Statement.cancel()`. The connection is still running the query on the DBMS. Does this violate JDBC?

**Answer:** No. `Future.get`'s timeout only stops waiting on the Java side; it does not automatically cancel SQL on the server.

**Scenario C.** `DatabaseMetaData.supportsBatchUpdates()` returns `true`. Can you rely on that to conclude `Statement.cancel()` works on every batch?

**Answer:** No. Batch support and cancellation capability are two separate features. JDBC metadata has no universal portable `supportsCancel()` flag; test with the specific driver/DBMS.

**Scenario D.** An `UPDATE` inside a manual transaction is canceled; PostgreSQL returns SQLSTATE `57014`. The next flow runs `SELECT` on the same transaction and receives `25P02`. What should you do?

**Answer:** The transaction is in a failed state. Perform a full rollback, or roll back to a valid savepoint created before the error if business logic permits; do not loop SQL infinitely on an aborted transaction.

**Scenario E.** The user clicks Cancel after an `INSERT` has already committed earlier. Can `cancel()` undo the saved record?

**Answer:** No. Cancellation does not roll back already-committed transactions; use a compensating process or controlled business action if needed.

**Scenario F.** The worker thread just closed the statement at the same moment the monitor held the reference and called `cancel()`, receiving `SQLException`. Did the query necessarily fail?

**Answer:** No. It may be a race where the statement already finished and closed. Record the event and check the worker's result to determine the query's status.

**Scenario G.** Query timeout is set to `ps.setQueryTimeout(5)` and the application sets a 2-second deadline. Are the two limits identical?

**Answer:** No. `setQueryTimeout(5)` is 5 seconds under the JDBC API for SQL execution, whereas the 2-second deadline limits how long the caller waits. When the deadline expires, the application still needs to decide whether to send cancel and wait for cleanup.

**Scenario H.** A `SELECT` returned a `ResultSet`, yet the application spends a long time processing data in `consumeRow()`. Does `cancel()` immediately stop this Java computation?

**Answer:** No. Cancel targets SQL/JDBC operations supported by the driver, not arbitrary Java processing code. Add a stop signal in the application loop.

**Scenario I.** After calling `cancel()`, the driver does not respond for another 30 seconds and the connection stays held. Should you return that connection to the pool for reuse?

**Answer:** No. Monitor it, apply a hard timeout/abort or tested broken-connection eviction policy. Do not reuse a connection that still has an unfinished operation.

**Scenario J.** A query is waiting on a lock on connection B; you want to prove the driver supports cancel. Is sleeping 100 ms and calling cancel enough?

**Answer:** Not enough. Confirm B is actually waiting while A still holds the lock, call cancel from another thread, track when B exits, and clean up both transactions. If the query finishes on its own, the test is inconclusive.

## Key takeaways

- **`Statement.cancel()` is a request to cancel an executing SQL statement**, callable from another thread; it is not a transaction rollback mechanism or a guaranteed Java thread interrupt.
- **Cancel is best effort:** the API returns `void`; verify that the SQL execution thread exited, inspect returned error/result, and check connection state.
- **There is no portable `DatabaseMetaData.supportsCancel()`**. Read driver docs and run integration tests with queries actually running/waiting on locks.
- **`setQueryTimeout()` uses seconds, `setNetworkTimeout()` uses milliseconds**; `Future.get(timeout)` only bounds Java-side waiting.
- **Share a statement only for controlled cancellation**, never run multiple SQL statements concurrently on the same statement/connection.
- **After canceling a write operation, the transaction owner must handle rollback and reconciliation.** Do not retry blindly without knowing whether the prior command or commit succeeded.
- **When cancel is ineffective, have a bounded escalation path**: observe, apply network timeout/abort/connection eviction, bound concurrency, and record actual outcomes.
