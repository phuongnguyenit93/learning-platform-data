# Assessing the Impact of Request Cancellation on Running Queries

## 1. Why request cancellation does not mean a query has stopped

A request can be cancelled when a client closes the connection, a user leaves the page, a gateway times out, the application exceeds its deadline, or a parent task is cancelled. If the request is waiting on the database, the application must decide what happens to the executing JDBC statement, the open transaction, and the connection borrowed from the pool.

There is an important distinction among three events:

1. **Request cancellation**: the HTTP or orchestration layer marks that the result no longer needs to be returned.
2. **Statement cancellation**: the driver is asked to stop the SQL statement currently running on the database.
3. **Transaction completion**: the transaction commits or rolls back and the connection is returned to a safe state.

These three events can happen at different times. A client stopping its wait does not automatically send a cancel command to the database. Calling **`Future.cancel(true)`** can deliver an interrupt signal to a thread, yet the JDBC driver and database must support the corresponding cancellation path for the statement to actually stop. Even when **`Statement.cancel()`** is called successfully, the application still must wait for execution to unwind, handle the transaction, and reclaim the connection properly.

Simply stopping the request-handling thread and returning the connection to the pool while the driver is still executing the query can hand the next request a busy connection or an invalid transaction state. That causes intermittent bugs, connection leaks, unintended background queries, or data committed even though the client thinks the operation was cancelled.

This lesson explains how to propagate cancellation signals from requests to JDBC, the purpose and limits of timeout/cancel APIs, how to handle transactions and connection pools, and the measurements needed to verify queries have genuinely stopped.

## 2. Distinguishing timeout and cancellation types

### 2.1. Request deadline

A deadline is the latest timestamp by which the application still accepts completing the request. Deadlines should be propagated across layers rather than each layer resetting a fresh duration.

For example, if a request has 800 ms remaining, connection acquisition, SQL execution, and external service calls must all share that 800 ms budget. If each layer sets a fresh 800 ms timeout from when it starts, total elapsed time can vastly exceed the original limit.

An HTTP-layer deadline only decides how long the application waits for a result. It does not automatically stop SQL. When the deadline expires, the orchestration layer must signal cancellation to in-flight work and the JDBC layer must handle that signal.

### 2.2. Connection acquisition timeout

`DataSource.getConnection()` may have to wait for the pool to grant a connection. When the pool has no available connections, the request may sit in a queue before any SQL statement has been sent.

During this phase there is no `Statement` to cancel. Configure pool connection acquisition timeout, cap how many requests may wait, and check the deadline before proceeding. Never allow waiting requests to queue unboundedly.

Virtual threads allow many tasks to wait on I/O without tying up one platform thread per task, yet they still retain request state, object references, and can accumulate in queues. Load limits and wait bounds remain necessary.

### 2.3. JDBC query timeout

`Statement.setQueryTimeout(int seconds)` sets how long the driver waits for a statement to execute. A value of `0` means no time limit under this API. When the timeout expires, JDBC specifies that the driver must at least attempt to cancel the running statement; the application typically receives a `SQLException` or a subclass such as `SQLTimeoutException`, depending on the driver and situation.

Example:

    try (PreparedStatement statement =
             connection.prepareStatement(SQL)) {
        statement.setQueryTimeout(3);
        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                consume(resultSet);
            }
        }
    }

Query timeout is useful to bound single-statement execution, but understand its limits:

- API granularity is whole seconds, unable to express sub-second deadlines accurately.
- Drivers may implement cancellation mechanisms differently.
- Timeout may be detected on the client while the database is still processing the cancel signal.
- Some work may finish right before the cancel signal arrives.
- Query timeout does not replace connection acquisition timeout, network timeout, or the overall request deadline.
- Consult driver documentation and test against your exact database version.

Do not treat `setQueryTimeout` as a guarantee that the database immediately stopped consuming CPU or holding locks at the exact second configured.

### 2.4. Cancelling statements with `Statement.cancel()`

`Statement.cancel()` asks the driver to cancel an executing statement. JDBC allows calling this method from a thread other than the executing thread if both the DBMS and driver support cancellation.

Conceptual example:

    Statement activeStatement = currentOperation.getStatement();

    if (activeStatement != null) {
        try {
            activeStatement.cancel();
        } catch (SQLException cancelFailure) {
            recordCancelFailure(cancelFailure);
        }
    }

`cancel()` is a control signal to the driver. Returning from this call is not standalone proof that the query has completely ended on the server. The application must observe the outcome of `execute`, handle any exception, and release the connection only after the execution path has exited.

Never call `cancel()` on a `Statement` already reused for another operation. A safe design creates a `Statement` per operation, stores a reference to the running `Statement`, and clears that reference as soon as the operation ends.

### 2.5. Network timeout and socket timeout

`Connection.setNetworkTimeout(Executor, int milliseconds)` configures the maximum time a connection waits for a database network response per driver support. This is a connection-level timeout, distinct from SQL execution limits.

When a network timeout occurs, the connection may be marked closed or unusable per the JDBC/driver contract. Never assume the connection is still safe to return to the pool. Follow driver documentation and the pool's broken-connection eviction mechanism.

Socket timeouts provided by drivers or connection strings also typically handle hung network reads/writes. They are not equivalent to an intentional SQL cancel command. Dropping a client connection does not guarantee the server stopped the statement; the server may continue until it detects the broken connection or hits a server-side limit.

### 2.6. Database-side timeouts

Databases typically offer settings limiting statement duration, lock wait time, or transaction age. Server-side limits are valuable because the database can terminate work itself even if the client stops responding.

Configuration names and scopes vary by DBMS. For example, one system distinguishes statement timeout from lock timeout; another configures limits per session or transaction. Choose the right mechanism and check its impact on other statements sharing the same session.

Never use a single timeout value for every layer. Design a consistent deadline budget with limits on both application and database sides.

## 3. Cancellation flow from request to database

A processing flow can be visualized as follows:

    Client
      |
      | sends request
      v
    HTTP handler
      |
      | creates operation + deadline
      v
    JDBC worker
      |
      | acquires connection from pool
      v
    Connection
      |
      | creates PreparedStatement
      v
    Database
      |
      | executing SQL
      |
      +---- request cancelled / deadline expired
                    |
                    v
              Cancellation signal
                    |
                    v
              Statement.cancel()
                    |
                    v
              Driver sends cancel signal
                    |
                    v
              execute() finishes or throws SQLException
                    |
                    v
              rollback if transaction must be cancelled
                    |
                    v
              close ResultSet / Statement
                    |
                    v
              return clean connection to pool
                    |
                    v
              record cancel outcome and metrics

Steps may overlap in practice, yet connection ownership must stay clear. At any moment, one thread is responsible for finishing the statement, resolving the transaction, and returning the connection. The cancellation callback only signals the running `Statement` and updates cancellation state; it never runs another query on that connection itself.

Some frameworks automatically propagate cancellation signals to child tasks or provide callbacks when clients disconnect. Other frameworks do not do so for synchronous JDBC. Verify the exact behavior of your framework and driver; never infer that closing the client socket cancelled the database query.

## 4. Managing running Statements and handling race conditions

### 4.1. Each operation needs its own cancellation state

Never use a global variable like `currentStatement` across the application. Concurrent requests can overwrite each other's references, causing cancelling Request A to cancel Request B's statement.

Create a control object per request or per database operation. That object can hold:

- A flag indicating cancellation was requested.
- A reference to the currently executing `Statement`.
- The deadline and operation identifier.
- Error details when sending the cancel signal.
- A completion state to avoid double cleanup.

Illustrative example:

    final class JdbcOperationControl {
        private final AtomicBoolean cancelRequested =
            new AtomicBoolean(false);

        private final AtomicReference<Statement> activeStatement =
            new AtomicReference<>();

        void publish(Statement statement) {
            if (cancelRequested.get()) {
                throw new CancellationException();
            }

            activeStatement.set(statement);

            // Re-check to catch cancellation arriving during registration.
            if (cancelRequested.get()) {
                activeStatement.compareAndSet(statement, null);
                throw new CancellationException();
            }
        }

        void clear(Statement statement) {
            activeStatement.compareAndSet(statement, null);
        }

        void cancel() {
            cancelRequested.set(true);

            Statement statement = activeStatement.get();
            if (statement == null) {
                return;
            }

            try {
                statement.cancel();
            } catch (SQLException failure) {
                recordCancelFailure(failure);
            }
        }

        boolean isCancelRequested() {
            return cancelRequested.get();
        }
    }

This is an illustrative skeleton; `recordCancelFailure` must be implemented using the application's logger/metrics. The control object must belong solely to one operation and never be reused across requests.

Publishing the `Statement` and re-checking the cancel flag handles cancellation arriving before or during `Statement` registration. If cancellation arrives after publishing, the callback reads the reference and calls `cancel()`. The worker checks the flag right before `execute` and clears the reference in `finally`. A tiny race window still exists between the final check and when the driver actually starts executing; if cancel hits in that window, the driver may receive the signal before the statement begins. There is no universal JDBC API to make those two events atomic, so test your actual driver and rely on database-side timeouts as a backstop.

### 4.2. Execution example with transaction and cleanup

The example below illustrates connection ownership staying with the worker. The cancel callback only invokes `Statement.cancel()`; rollback runs after the SQL execution call unwinds.

    void updateOrder(
            DataSource dataSource,
            JdbcOperationControl control,
            long orderId) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement statement =
                         connection.prepareStatement(
                             "UPDATE orders SET status = ? WHERE id = ?")) {

                    try {
                        statement.setString(1, "PROCESSING");
                        statement.setLong(2, orderId);
                        control.publish(statement);
                        if (control.isCancelRequested()) {
                            throw new CancellationException(
                                "Request cancelled before execute");
                        }
                        statement.executeUpdate();
                    } finally {
                        control.clear(statement);
                    }
                }

                if (control.isCancelRequested()) {
                    throw new CancellationException(
                        "Request cancelled before commit");
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                    recordRollbackFailure(rollbackFailure);
                }
                throw failure;
            }
        }
    }

In this example:

- try-with-resources closes `Statement` and `Connection` when the scope ends.
- `control.clear` always runs, even if `execute` throws.
- The cancel callback never calls `rollback()` concurrently with `execute`.
- The worker rolls back the transaction if the operation fails or is cancelled before commit.
- `Connection` is closed only after the statement leaves execution and transaction cleanup is attempted.

This is a skeleton illustrating a simple update. Production code must add parameter binding, logging, framework-specific cancellation handling, exception classification, and rollback-failure policies.

Checking the cancel flag right before commit reduces the chance of committing after cancellation arrives. Still, a race remains between the final check and the `commit` call. If cancellation arrives right while commit is in flight, the client may not know whether the transaction committed. That uncertainty cannot be solved with an `AtomicBoolean` alone.

### 4.3. Never arbitrarily close `Connection` from a cancel callback

A JDBC `Connection` is normally owned by one operation throughout a transaction's lifecycle. Many drivers do not support concurrent SQL commands on the same connection. Therefore, cancel callbacks must not run `rollback()`, `commit()`, other queries, or close the connection while the worker is still executing.

`Connection.close()` on a pooled connection typically only returns the proxy to the pool rather than closing the physical socket. Calling `close()` from another thread mid-query has pool- and driver-dependent behavior; the connection could be reused prematurely or enter an undefined state.

If a connection becomes broken or unrecoverable after cancellation, use the pool's evict/discard API. Call `Connection.abort(Executor)` only where driver and pool documentation explicitly specifies integration behavior. Never assume `abort` on a pool proxy is always equivalent to the pool removing the physical connection from its list.

## 5. Query cancellation and transaction state

### 5.1. Cancel is not rollback

`Statement.cancel()` asks to stop the running statement. It does not mean the transaction has rolled back.

With `autoCommit=false`, the transaction still needs explicit termination. After a cancellation error, the database may place the transaction into an aborted/rollback-only state; exact behavior depends on the DBMS and error type. The worker must roll back before returning the connection to the pool.

With `autoCommit=true`, the statement may already have committed before the cancel signal reached the database. If the client sees only a timeout or dropped connection, the application may not know the final outcome. Cancelling after commit cannot undo committed data.

### 5.2. Rollback must happen after the statement finishes

A generally safe sequence:

1. Send `Statement.cancel()` while the statement is executing.
2. Wait for the `execute` call to finish or throw `SQLException`.
3. Close `ResultSet` and `Statement`.
4. If the transaction has not committed and the operation must be cancelled, call `rollback()` on the worker owning the connection.
5. If rollback fails or connection state is uncertain, mark the connection for eviction per pool API.
6. Only then return the connection to the pool.

Do not use concurrent rollback as a second cancel command on the same connection unless your driver/database explicitly supports that model. Many JDBC drivers are not designed for one connection to process independent concurrent commands.

### 5.3. Impact on data and retries

For mutating requests, a timeout does not prove the change was not committed. For example:

- The database executed `UPDATE` and committed.
- The commit response was lost on the network.
- The application exceeded its deadline and reported request failure.
- The client retries the same operation.

If the retry is not idempotent, data can be updated twice or duplicate records can be created. For critical writes, use idempotency keys, unique operation IDs, unique constraints, or status lookup flows to determine the outcome before retrying.

Retries must depend on error classification and statement nature. Never unconditionally retry every `SQLException`, `SQLTimeoutException`, or connection error. Some errors are deterministic outcomes of cancellation; others mean the client did not receive the final outcome.

### 5.4. Multi-step statements and atomicity

A transaction may contain multiple statements. If a request is cancelled after the third statement in a five-statement sequence, the application must roll back the entire transaction if business rules require all-or-nothing. If work was split into multiple smaller transactions and earlier ones already committed, cancelling the request does not automatically undo already-committed parts.

Design transaction boundaries around business requirements. Never keep transactions open while waiting on non-database work unnecessarily, as that holds connections, locks, and transaction state longer.

## 6. Connection pool specifics

### 6.1. Connections must return in a clean state

Connection pools reuse physical connections across requests. Thus, post-cancellation cleanup directly affects the next request.

Before returning a connection to the pool, ensure:

- No statement is still executing on the connection.
- `ResultSet` and `Statement` are closed.
- The transaction has committed or rolled back per business rules.
- Properties such as auto-commit, read-only, isolation level, schema, and network timeout are restored per pool policy.
- The connection is not marked broken or in an uncertain state.
- No stray callback can later call `cancel()` on a finished or reused `Statement`.

Pools usually reset certain properties upon connection return. However, never assume the pool can recover every driver-specific state or protocol error. Check pool documentation and configure validation/eviction.

### 6.2. Never return a connection to the pool while a query is still running

This is a serious lifecycle bug:

    // Dangerous pattern: Future cancelled, but JDBC worker may still be running.
    Future<?> future = executor.submit(() -> runJdbcQuery());
    future.cancel(true);

    // If cleanup returns the connection to the pool here,
    // the worker may still be using that connection.

`Future.cancel(true)` requests interrupting the executing thread if running. It does not guarantee the driver cancelled SQL or that the worker has exited. Return the connection only after the worker truly exits the JDBC section and completes cleanup.

If the orchestration API must finish the response early, decouple response lifetime from cleanup lifetime. The request stops waiting for a result, yet the database operation must still be tracked until cancellation finishes or it is deemed unrecoverable. Monitor active cleanup operations to prevent silent accumulation of background tasks.

### 6.3. When must a connection be evicted?

Evicting the connection may be necessary if:

- A network timeout or protocol error caused the driver to mark the connection invalid.
- Cancellation failed and connection state cannot be confirmed.
- Rollback failed.
- The driver reports the connection closed or session lost.
- Post-error inspection shows the transaction or session cannot be reset safely.

Do not evict every connection merely because a statement was cancelled if driver and pool confirm the connection remains healthy. Over-eviction forces the pool to reopen sockets, raising database load and risking a connection storm.

Use the pool's proper API to mark broken connections. Never just log and return the connection to the pool.

### 6.4. Cancellation while waiting on the pool

If a request is cancelled before receiving a connection, there is no `Statement` to cancel. Handle this at the pool layer:

- Set acquisition timeout less than or equal to remaining deadline.
- Check cancellation before calling `getConnection()`.
- If the pool offers a cancellable acquisition API, integrate it.
- Cap how many requests may wait on the pool.
- Record wait times and waiter counts.

A virtual thread waiting on a pool is cheaper than a blocked platform thread, yet tens of thousands of virtual threads still retain request bodies, contexts, and other data. Virtual threads do not replace admission control.

## 7. Interrupts, `Future.cancel`, and virtual threads

### 7.1. Interrupts are not a SQL cancellation API

`Thread.interrupt()` is a thread-level cancellation signal. Some blocking JDK operations respond to interrupts by stopping their wait or throwing `InterruptedException`. However, JDBC drivers may use sockets, native calls, or internal mechanisms. Interrupt support varies across drivers and versions.

Therefore:

- Never conclude an interrupt stopped SQL merely because `Future` transitioned to cancelled.
- Check whether your driver documents interrupt/cancellation behavior.
- Use `Statement.cancel()` or query timeouts when cancelling statements per the JDBC API.
- Handle interrupt status properly; if catching `InterruptedException` without propagating it, normally restore status with `Thread.currentThread().interrupt()`.
- Still wait for cleanup to complete before returning the connection to the pool.

`CompletableFuture.cancel()` is likewise not an independent mechanism for stopping a database query. Completing a future in a cancelled state does not prove the underlying JDBC work finished.

### 7.2. Virtual threads do not eliminate cancellation issues

Virtual threads make the thread-per-request model easier to write, yet cancellation must still be propagated explicitly. When a virtual thread waits on JDBC, interrupt behavior depends on the driver and how it performs I/O.

Moreover, a cancelled request does not necessarily terminate the virtual thread immediately. If the driver ignores interrupts or cancellation, the worker can remain blocked. This affects:

- Operations still running after the client disconnected.
- Connections still occupied in the pool.
- Transaction and lock hold times.
- Heap retained by request contexts, `Statement`s, and result buffers.
- Capacity to serve new requests.

Measure the time from issuing cancellation until `execute` finishes, not just counts of interrupted threads.

## 8. Designing a consistent timeout budget

A request typically traverses multiple phases: pool wait, SQL execution, lock wait, reading `ResultSet`, and calling other services. Bounds must align with the overall deadline.

Example 2-second request budget:

| Phase | Illustrative budget | Mechanism |
|---|---:|---|
| Waiting for connection | 200 ms | Pool acquisition timeout |
| SQL and lock wait | 1,200 ms | Query timeout and database-side timeout |
| Reading results / processing | 300 ms | Remaining deadline, result size limits |
| Cleanup / response margin | 300 ms | Rollback, resource close, logging, returning response |

Numbers only illustrate how to partition a budget. Measure actual latencies and tune per business requirements. JDBC query timeout uses whole seconds and lacks millisecond precision for every deadline; combine application deadlines with database-side statement timeouts.

Rules:

1. Capture the deadline once at the request boundary and pass the deadline or remaining time across layers.
2. Never reset the full timeout on each retry or sub-service call.
3. Acquisition timeout must fit within remaining budget.
4. Query timeout should not exceed remaining request time if the goal is stopping queries past deadline.
5. Enforce database-side limits to protect the system when clients disconnect or the app fails to send cancel signals.
6. Reserve time for rollback and cleanup; never spend the entire budget on the statement and neglect connection state.
7. For mutating writes with uncertain outcomes, use idempotency and status lookup instead of blind retries.

Timeouts that are too short cancel valid queries, raising retries and database load. Timeouts that are too long hold connections and locks excessively. Choose timeouts based on latency distributions, SLOs, database load capacity, and cleanup times.

## 9. Observing and diagnosing request cancellations

### 9.1. Essential metrics

| Group | Metric | Meaning |
|---|---|---|
| Request | Client-cancelled requests, expired deadlines | Measures cancellation frequency at app layer |
| JDBC | `Statement.cancel` calls, cancel successes/failures | Evaluates whether driver responds to cancel requests |
| Query | Time from cancel signal to `execute` exit | Measures actual cancellation latency |
| Database | Queries still running after request ends, killed sessions | Verifies server actually stopped work |
| Transaction | Rollbacks, failed rollbacks, long-lived transactions | Detects abandoned transaction state |
| Pool | Active, idle, pending/waiters, acquisition timeouts, evictions | Detects held connections or pool exhaustion |
| JVM | Cleanup operations in progress, waiting threads/virtual threads | Detects unfinished background work |
| Business outcome | Commit, rollback, outcome unknown, retry/idempotency conflicts | Assesses data impact |

Do not emit only a single `request_cancelled` metric. Separate request cancelled, cancel signal sent, driver error, `execute` finished, and connection returned to pool. These are distinct states.

### 9.2. Correlated logs

Useful logs include request ID, operation ID, query name or fingerprint, database session ID if available, cancellation timestamp, reason, execution duration, transaction state, and cleanup outcome.

Never log sensitive parameters or raw SQL containing personal data. Use query fingerprints or normalized query names to correlate between application and database.

Example event milestones:

    request.started
    jdbc.connection.acquired
    jdbc.statement.started
    request.cancel.requested
    jdbc.statement.cancel.sent
    jdbc.statement.finished
    jdbc.transaction.rolled_back
    jdbc.connection.returned
    request.cleanup.completed

If `request.cancel.requested` appears without `jdbc.statement.finished` or `jdbc.connection.returned`, investigate whether the operation is still running or hung inside the driver.

### 9.3. Common symptoms

**Pool exhausts after many timed-out requests**

Workers may still be executing queries after HTTP requests ended, or cleanup may be blocked in the driver. Compare active connections against live requests, pending cleanup operations, and running database queries.

**Database still runs queries after client disconnects**

The application may not have called `Statement.cancel`, the driver may not support cancel in that state, the cancel signal may have failed, or the server may still be unwinding. Use session/query IDs to verify and inspect server-side timeout settings.

**Rollback fails and connection returns to pool**

This is a lifecycle bug. The connection may retain dirty transaction or session state. Inspect rollback logs, evict broken connections, and verify pool reset/validation.

**Many `SQLTimeoutException`s while database remains busy**

Client-side timeout does not mean the server stopped immediately. Measure cancellation latency, inspect running queries, and check server-side bounds. Queries may be blocked on locks, the driver may delay sending cancel, or the database may be finishing rollback/cleanup.

**Request reports failure yet data changed**

Commit may have completed before the response was lost. Never resolve this with automatic retries. Look up operation state or rely on idempotency keys to determine outcome.

## 10. Intentional cancellation testing

Testing only with a fast query cannot prove cancellation works. Test on the exact JDK, JDBC driver, database, and connection pool versions deployed in production.

Scenarios to test:

1. **Cancel before acquiring connection**: verify the request stops waiting on the pool past deadline.
2. **Cancel while waiting on pool**: verify waiters are released and pool pending does not grow unboundedly.
3. **Cancel during a long SQL query**: call `Statement.cancel` and verify `execute` exits.
4. **Query timeout**: configure a short timeout and verify exception, server stop time, and connection state.
5. **Cancel while waiting on a lock**: verify lock wait releases and transaction can roll back.
6. **Cancel right as query finishes**: test races between `execute`, cancel callback, and cleanup.
7. **Cancel during commit**: verify how the application handles uncertain outcomes and retries.
8. **Network drop during execution**: verify broken connections are evicted from the pool if unusable.
9. **Cancelling multiple concurrent requests**: verify one request's control never cancels another's `Statement`.
10. **High load with virtual threads**: monitor running operations, active connections, pool waiters, and heap after bulk client cancellations.

After each cancellation, verify:

- No unintended queries from cancelled operations remain on the database after signal propagation time.
- Transactions committed or rolled back per business outcome.
- Connections are clearly returned to the pool or evicted.
- Subsequent borrowers see no leftover transaction state.
- Active and pending counts return to normal.
- No delayed callback calls `cancel()` on another operation's `Statement`.
- Cleanup tasks do not accumulate unboundedly.

You can use intentionally slow test queries or row locks in an isolated test environment. Never run locking or heavy-load tests against a production database.

## 11. Design mistakes to avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Calling only `Future.cancel(true)` | JDBC query may keep running | Connect cancellation token to `Statement.cancel` and test driver |
| Assuming client disconnect stops SQL | Query keeps consuming CPU, locks, and connections | Propagate cancellation signals explicitly |
| Calling cancel and immediately returning connection | Another request can get a busy connection | Wait for `execute` to finish and clean up transaction |
| Rolling back on another thread concurrently with execute | Driver/database faces competing commands on one connection | Connection-owning worker rolls back after `execute` |
| Sharing one `Statement` across requests | Cancels wrong query | Separate `Statement` and control per operation |
| Swallowing cancel errors | Queries may keep running unobserved | Log failures, monitor queries, and enforce server timeouts |
| Using network timeout as query timeout | Connection may close while server query continues | Separate network timeout from statement timeout |
| Retrying every timeout error | Can execute mutating writes twice | Idempotency keys and outcome verification |
| Closing proxy connection to cancel query | Pool behavior may diverge from expectations | Use `Statement.cancel` and pool eviction APIs as needed |
| Skipping transaction state checks | Dirty connections get reused | Roll back/reset/evict before returning to pool |

## 12. Illustrative scenario

An order creation API has a 1.5-second deadline. Each request acquires a connection from the pool, runs an inventory check, and updates the order in the same transaction. Some requests are cancelled by the gateway while waiting on database locks.

An uncontrolled implementation might do this:

- Gateway times out and closes the HTTP connection.
- Handler stops waiting on the `Future`.
- JDBC worker remains blocked waiting on the database.
- Application returns the connection to the pool before the worker exits `execute`.
- Another request borrows the connection and hits the old transaction or statement.
- The database keeps holding locks, delaying subsequent requests further.

This feedback loop can exhaust the pool rapidly even without higher request rates.

A better design:

1. Attach the 1.5-second deadline to the operation and compute remaining time when waiting on the pool.
2. Use an acquisition timeout shorter than remaining deadline.
3. Set appropriate statement timeouts and database-side limits for statement/lock waits.
4. On request cancellation, mark the operation cancelled and call `Statement.cancel` if a `Statement` is running.
5. Let the connection-owning worker wait for `execute` to exit, close `Statement`/`ResultSet`, and roll back if uncommitted.
6. If cancel or rollback leaves the connection untrustworthy, evict it via the pool API.
7. Return the connection to the pool only after cleanup.
8. For order creation, use an order request ID/idempotency key to handle cases where commit succeeded without reaching the client.
9. Measure cancel latency, queries still running post-cancel, pool active/waiters, and unknown-outcome rates.

If queries do not stop within expected bounds, inspect the exact driver, database, and statement type. Server-side timeouts or DBMS session-kill mechanisms may be necessary. Never enlarge the connection pool to hide uncancelled queries; doing so shifts the bottleneck from the pool to the database.

## 13. Pre-deployment checklist

- [ ] Identified how the framework detects request cancellation.
- [ ] Verified cancellation signals propagate to the exact JDBC operation.
- [ ] Separate `Statement`/`PreparedStatement` used per running operation.
- [ ] Verified how the driver supports `Statement.cancel` and query timeouts.
- [ ] Pool acquisition timeout configured.
- [ ] Query timeouts and database-side timeouts aligned with deadlines.
- [ ] Interrupts or `Future` cancellation are not confused with SQL stopping.
- [ ] Rollback or other queries never run concurrently on an executing connection.
- [ ] Wait for `execute` to finish before closing/returning connections.
- [ ] Cancelled transactions are rolled back before connection reuse.
- [ ] Connections are evicted if cancel/rollback/network failures leave state untrustworthy.
- [ ] Unknown outcomes and idempotency are handled for mutating writes.
- [ ] Separate metrics exist for cancel requested, cancel sent, execute finished, rollback, and connection returned.
- [ ] Cancellation is tested before, during, and after execute/commit against production driver and database versions.
- [ ] Pool recovery is verified after cancelling a burst of requests.

## 14. Conclusion

Request cancellation only indicates the caller no longer wants the result. To stop a JDBC query, the application must propagate the cancellation signal to the `Statement` or rely on timeouts supported by the driver/database. Afterward, the connection-owning worker must wait for the statement to exit, close resources, roll back the transaction as needed, and return the connection to the pool only once its state is safe.

Key points to remember:

1. `Future.cancel(true)` and thread interrupts do not guarantee a JDBC query has stopped.
2. `Statement.cancel` is the statement cancellation API, though driver and DBMS support must be verified.
3. Query timeout, network timeout, pool acquisition timeout, and request deadline cover different scopes.
4. Cancel is not rollback; transactions must terminate explicitly.
5. Never return a connection to the pool while `execute` is still running.
6. Timeouts during writes can leave uncertain outcomes; use idempotency and status checks before retrying.
7. Measure actual cancellation latency and confirm queries stopped on the database rather than relying solely on request or `Future` status.

Proper cancellation management bounds connection and lock hold times, prevents queries from outliving request lifecycles, and protects both data consistency and connection pool availability.
