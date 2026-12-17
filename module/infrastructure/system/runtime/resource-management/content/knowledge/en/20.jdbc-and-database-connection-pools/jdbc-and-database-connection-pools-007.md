# Commit, Rollback, and Cleanup When Exceptions Occur

## 1. Why must transactions and cleanup be designed together?

A business operation often consists of multiple related SQL statements. For example, transferring funds requires debiting the source account, crediting the destination account, and recording a transaction history entry. If the first statement succeeds but a later statement fails, the application must not leave the database in a half-completed state.

Transactions provide a commit/rollback boundary so changes are confirmed together or undone according to database capabilities. However, transactions also hold resources: connections, transaction state, locks, cursors, statements, and sometimes database snapshots/versions. If an exception causes code to exit without rolling back or returning the connection, the system can hold locks too long, exhaust the pool, and force other requests to wait.

Therefore, every transaction needs a single owner responsible for the full lifecycle:

1. Acquire a connection from `DataSource`.
2. Begin the transaction.
3. Execute SQL statements on the same connection.
4. Commit if all work succeeds.
5. Roll back on errors before the transaction is confirmed.
6. Close statements/result sets.
7. Close the connection to return it to the pool or release the physical connection.

Cleanup must happen across success, exception, cancellation, and timeout paths. Do not let individual DAOs commit/close connections when a transaction spans multiple DAOs; the transaction boundary belongs at the business orchestration layer.

## 2. Connections, transactions, and connection pools

`DataSource` is the standard JDBC abstraction for acquiring connections. In pooled applications, `DataSource.getConnection()` usually returns a proxy/logical connection representing a physical connection managed by the pool.

| Component | Role | Lifecycle |
|---|---|---|
| `DataSource` | Provides connections and pool configuration | Usually tied to application/service lifecycle |
| Logical `Connection` | Handle borrowed by code from the pool | From `getConnection()` to `close()` |
| Physical connection | Real TCP connection/session to the database | Retained and reused by pool; physically closed only on pool eviction |
| `Statement`/`PreparedStatement` | Executes SQL | Scoped per operation or group of statements |
| `ResultSet` | Cursor reading query results | Closed after reading completes |
| Transaction | Group of data changes on one connection | From disabling auto-commit/beginning transaction to commit or rollback |

In a pooled environment, calling `connection.close()` usually returns the logical connection to the pool without necessarily closing the TCP socket. This is mandatory for the pool to reuse the connection. Do not hold the connection after the method finishes, and never rely on the garbage collector to reclaim it.

## 3. Auto-commit and manual transactions

### 3.1. Auto-commit

Per JDBC, new connections normally default to auto-commit mode unless configured otherwise by the datasource/driver. When `autoCommit=true`, each statement acts as its own transaction and the database commits upon statement completion.

This works for independent operations. However, if a business operation requires multiple SQL statements to be atomic, auto-commit can commit the first statement before a later one fails.

### 3.2. Manual transactions

Calling `setAutoCommit(false)` switches the connection to manual transaction mode: subsequent statements belong to an application-managed transaction terminated by `commit()` or `rollback()`. The database/driver typically begins the physical transaction when the first statement executes; exact timing depends on the database:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccountA(connection);
        updateAccountB(connection);
        insertTransferHistory(connection);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        connection.rollback();
        throw failure;
    }
}
```

This is a minimal skeleton illustrating a transaction. Production code must separately handle the case where `rollback()` also throws an exception so the original error is not lost; the next section shows a safer approach.

Every statement in the same transaction must share the same connection. If each DAO calls `dataSource.getConnection()`, statements may execute in separate transactions, and calling `rollback()` on one connection cannot undo changes committed on another.

## 4. Transaction boundaries belong at the business layer

Suppose a funds transfer calls three DAOs. The service owns the connection and transaction; each DAO receives the passed-in connection, executes SQL, and returns results. DAOs do not commit, roll back, or close connections owned by the service.

```text
TransferService
  ├── acquire Connection
  ├── setAutoCommit(false)
  ├── AccountDao.debit(connection, ...)
  ├── AccountDao.credit(connection, ...)
  ├── TransferDao.insertHistory(connection, ...)
  ├── commit()
  └── close() -> return connection to pool
```

This design ensures the transaction spans the entire business operation. It also clarifies ownership: the service manages the connection, while DAOs manage only the statements/result sets they create.

Do not let connections escape the transaction scope or store them in singleton service fields. A connection is borrowed per operation, not shared across requests.

## 5. Closing Statement and ResultSet with try-with-resources

`Connection`, `Statement`, `PreparedStatement`, and `ResultSet` all implement `AutoCloseable`. Use try-with-resources to guarantee closure even when querying or result mapping throws exceptions.

```java
long readBalance(Connection connection, long accountId)
        throws SQLException {
    String sql = "SELECT balance FROM account WHERE id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, accountId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("Account not found");
            }
            return result.getLong("balance");
        }
    }
}
```

When the innermost block exits, `ResultSet` closes first, followed by `PreparedStatement`. The `Connection` still belongs to the caller and is not closed by the DAO.

If a statement opens a cursor or streams large results, holding `ResultSet` too long retains server-side cursors, connections, and transaction snapshots. Read needed data within the scope and close early; never pass `ResultSet` out of a method for processing after the connection has returned to the pool.

## 6. Rolling back on exceptions and preserving the original error

An error inside a transaction usually requires two actions: rolling back to undo uncommitted changes, and closing the connection to return the resource. However, rollback itself can fail if the network dropped, the database restarted, or the connection became invalid.

If `rollback()` throws inside `catch`, the rollback exception can mask the original exception. Attach the rollback failure to the original exception via `addSuppressed()` and rethrow the original error.

```java
static void rollbackPreservingFailure(
        Connection connection, Throwable originalFailure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        originalFailure.addSuppressed(rollbackFailure);
    }
}
```

Caller/logging can then inspect both the primary exception and suppressed exceptions to understand both the business failure and cleanup failure. Do not ignore rollback failures, as the connection may still hold unclear transaction state.

## 7. Example transaction helper with safe rollback

A helper can centralize transaction boundaries so services follow consistent rules:

```java
@FunctionalInterface
interface SqlWork<T> {
    T execute(Connection connection) throws SQLException;
}

static <T> T inTransaction(DataSource dataSource, SqlWork<T> work)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Expected a clean connection in auto-commit mode");
        }

        connection.setAutoCommit(false);
        try {
            T result = work.execute(connection);
            connection.commit();
            return result;
        } catch (SQLException | RuntimeException | Error failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

This helper assumes every borrowed connection starts clean with `autoCommit=true`, does not nest inside an existing transaction, and `work` does not commit/close the connection itself. If the system uses a transaction manager or nested transactions, use the transaction manager's mechanisms instead of nesting independent helpers.

try-with-resources closes the logical connection on block exit, even if `commit()` or `rollback()` fails. With a pooled datasource, the pool receives the connection back and resets state per configuration; if the connection is no longer safe for reuse, the pool must evict it per its implementation.

### 7.1. Why not call `setAutoCommit(true)` mechanically in `finally`?

Per JDBC, switching `autoCommit` from `false` to `true` while a transaction is active can commit the current transaction. If code calls `setAutoCommit(true)` before ensuring commit/rollback completed, cleanup might accidentally commit data the application intended to roll back.

With pooled connections, let the pool reset connection state per its contract and configuration after the logical connection closes. If an application manages reusable connections outside a pool, reset state only after the transaction outcome is definitely resolved. Never toggle auto-commit before resolving the transaction outcome.

## 8. Successful commit vs. commit failure

If `commit()` returns normally, the database confirmed the commit per driver/database contract. The application can then return success while the connection closes/returns to the pool.

A harder case is when `commit()` throws an exception due to a dropped network connection or database timeout. The application may not know whether the database persisted the commit:

- The database may not have committed, and the transaction will roll back when the session drops.
- The database may have committed, but the acknowledgement was lost on the network.
- The driver may be unable to determine the final outcome.

This is an **uncertain commit outcome**. Calling `rollback()` after a commit failure is a reasonable cleanup effort, but cannot guarantee undoing work if the database already committed.

Never automatically retry a mutating transaction simply because `commit()` threw an exception. Retrying can execute the operation twice. Use idempotency keys, unique constraints, operation IDs, or status lookups to verify the outcome before retrying.

## 9. Rollback does not replace resource cleanup

`rollback()` ends or undoes uncommitted changes in the transaction per database semantics. It does not substitute for closing `ResultSet`, `Statement`, and `Connection`.

| Operation | Effect | Does not replace |
|---|---|---|
| `ResultSet.close()` | Closes cursor/query results | Transaction rollback |
| `Statement.close()` | Releases statement and related resources | Connection close |
| `Connection.rollback()` | Undoes uncommitted changes in current transaction | Returning connection to pool |
| `Connection.commit()` | Confirms current transaction | Closing statements/result sets |
| `Connection.close()` | Closes connection or returns logical connection to pool | Explicit transaction discipline |

Pools can often roll back open transactions upon connection return, but you should not rely on that as your primary transaction policy. Applications must roll back explicitly on known operation failures before closing connections.

## 10. What happens when closing a connection back to the pool?

With a pool, `Connection.close()` usually closes the logical handle. The pool may:

- Roll back any open transaction if needed per implementation.
- Reset `autoCommit`, isolation level, read-only, catalog/schema, network timeout, and pool-managed state.
- Clear warnings or session state per configuration.
- Mark the connection invalid if a fatal error was detected.
- Return the physical connection to the idle list for other requests to borrow.

Exact reset and validation details depend on the pool/driver. Applications should return connections in a finished transaction state and avoid leaking custom state to the next borrower.

If rollback fails or the connection suffers a serious error, do not continue using that connection. Some pools detect fatal SQLStates/exceptions automatically and evict the connection; where needed, use the pool's specific invalidation/eviction API. Standard JDBC provides no portable API to instruct every pool to discard a physical connection identically.

## 11. Exceptions across each phase

| Phase | Failure example | Action |
|---|---|---|
| Acquire connection | Pool timeout, database unavailable | No connection to roll back; record acquisition failure |
| Begin transaction | `setAutoCommit(false)` fails | Close connection; do not run statements |
| Execute SQL | Constraint violation, deadlock, timeout | Roll back transaction; close statement/result set; close connection |
| Process results | Mapping/parser throws runtime exception | Roll back if transaction has not committed |
| Commit | Network error, database failover | Best-effort rollback; outcome may be unknown; check/idempotency before retry |
| Rollback | Connection lost or bad transaction state | Preserve rollback exception; evict connection from pool if needed |
| Close/return to pool | Driver/pool errors while returning connection | Record cleanup failure; pool must handle invalid connection |

Do not catch all exceptions and return success or merely log and continue. Exceptions must propagate to the transaction owner to decide rollback and business outcome.

## 12. Timeouts and cancellation inside transactions

A transaction can hold connections and database locks while waiting on queries. Multi-layer timeouts are needed:

- Connection acquisition timeout: bounds waiting to borrow a connection from the pool.
- Query timeout: bounds statement runtime per driver/database semantics.
- Network/socket timeout: bounds I/O waits at the driver layer.
- Transaction timeout: bounds overall transaction duration per framework/database.
- Request deadline: bounds total business operation duration.

JDBC `Statement.setQueryTimeout(seconds)` sets a query timeout in whole seconds; drivers may implement this by cancelling the statement or via their own mechanism. Do not assume a query timeout releases the connection immediately. Test against your actual driver and database.

When a request is cancelled or exceeds its deadline, the transaction owner should request stopping the query if supported by the driver, roll back the transaction, and close the connection. Do not let a cancelled thread exit the method leaving the connection unclosed.

If code is blocked in `ResultSet.next()` or a network read, Java thread interruption does not guarantee every JDBC driver halts the query immediately. Use query/network timeouts and driver cancellation APIs; if the connection becomes unreliable, the pool must evict it.

## 13. Do not hold transactions while doing non-database work

A common design mistake is opening a transaction and then calling an HTTP service, writing large files, or waiting on users while holding connections and locks.

Pattern to avoid:

```java
connection.setAutoCommit(false);
try {
    updateOrder(connection);
    callRemotePaymentService(); // May wait many seconds.
    writeLargeFile();           // Holds transaction during I/O.
    connection.commit();
} catch (Exception failure) {
    connection.rollback();
    throw failure;
}
```

While calling the remote service or writing files, database connections and locks may stay held. This reduces pool capacity and increases lock contention and deadlock risk.

Prepare data outside the transaction whenever possible, open a short transaction to read/write changes needing atomicity, and commit early. When coordinating the database with HTTP/message brokers, consider outbox, saga, or compensation rather than holding an open transaction across network calls.

Do not move operations outside the transaction if doing so breaks consistency invariants. Precisely identify which data must be locked and where commit boundaries belong.

## 14. Nested transactions and ownership

If one service method calls another and both independently acquire/commit connections, the business workflow may split into multiple transactions. Rolling back the outer transaction cannot automatically undo an already-committed inner transaction.

Some frameworks support propagation modes like `REQUIRED`, `REQUIRES_NEW`, or savepoints, with different semantics:

- `REQUIRED` typically joins the current transaction if one exists.
- `REQUIRES_NEW` may suspend the outer transaction and open an independent transaction; it requires an additional connection and can exhaust the pool if overused.
- Savepoints enable partial rollback within the same connection, but are not independent transactions.

Without a transaction manager, pass the same `Connection` down to DAOs and keep a single owner deciding commit/rollback. Do not store connections in `ThreadLocal` arbitrarily without guaranteed cleanup; thread pools reusing threads can leak state across requests.

## 15. Savepoints for partial rollback

When business rules allow trying an optional step and continuing with the rest, `Savepoint` can be used:

```java
connection.setAutoCommit(false);
try {
    updateRequiredData(connection);
    Savepoint optionalStep = connection.setSavepoint();

    try {
        updateOptionalData(connection);
        connection.releaseSavepoint(optionalStep);
    } catch (SQLException optionalFailure) {
        connection.rollback(optionalStep);
        connection.releaseSavepoint(optionalStep);
        recordOptionalStepFailure(optionalFailure);
    }

    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

Savepoints are valid only within the current transaction and depend on database/driver support. After rolling back to a savepoint, the transaction remains open and must still be committed or rolled back as a whole. Do not use savepoints to hide mandatory business errors; apply them only to genuinely optional steps.

## 16. Retrying after rollback and deadlocks

Databases may abort transactions due to deadlocks or serialization failures. The application may retry the entire transaction if:

- The error is classified as transient/retryable by the database/driver.
- The prior transaction has rolled back or been confirmed aborted.
- The operation can be executed again safely.
- There is a maximum retry limit, backoff, and jitter.
- Overall deadline still has sufficient budget.
- No non-database side effects occurred prior to retry.

Never retry an individual statement mid-transaction if the database aborted the transaction. You usually must begin a new transaction and rerun the entire unit of work.

With ambiguous commit errors, never treat them identically to a definitely rolled-back deadlock. Use idempotency keys/unique constraints or query operation state before resending.

## 17. Pool exhaustion and signs of unreclaimed transactions

If connections are not closed or transactions are held too long, the pool runs out of available connections. New requests wait until acquisition timeout and fail.

Common signs:

- Active connections stay pinned at maximum pool size.
- Idle connections remain at 0 for extended periods.
- Pending borrowers and acquisition latency climb.
- Leak detection warns of connections borrowed too long.
- Database shows `idle-in-transaction` sessions or prolonged lock waits.
- Request latency climbs even though application CPU is not high.

A larger pool does not fix leaks. Raising `maximumPoolSize` can send too many sessions to the database and hurt performance. Check connection ownership, transaction duration, query time, and cleanup paths first.

## 18. Metrics and logging to monitor

| Metric | Meaning |
|---|---|
| `db_pool_active` | Connections currently held by borrowers |
| `db_pool_idle` | Connections ready for borrowers |
| `db_pool_pending` | Requests waiting for a connection |
| `db_connection_acquire_duration` | Time spent acquiring connections |
| `db_connection_usage_duration` | Time from borrow to close/return |
| `db_transaction_duration` | Transaction duration from begin to commit/rollback |
| `db_commit_total` | Successful transaction commits |
| `db_rollback_total` | Rolled-back transactions |
| `db_rollback_failure_total` | Failed rollbacks |
| `db_commit_unknown_total` | Commits with uncertain outcomes if classified by the app |
| `db_query_timeout_total` | Query timeouts |
| `db_connection_leak_suspected_total` | Warnings for connections held too long |

Logs should include operation ID, transaction duration, SQLState/error code, operation type, and commit/rollback outcome. Never log passwords, access tokens, personal data, or sensitive full parameters.

Correlate application metrics with database session/lock views. Long transaction duration can stem from slow queries, lock waits, networking, or application code holding transactions while doing other work.

## 19. Testing commit, rollback, and cleanup

A transaction test suite should verify both data and resources:

1. Success path: multiple SQL statements commit together.
2. Error on second SQL statement: first statement has no effect after rollback.
3. Runtime exception in business logic: transaction rolls back and connection closes.
4. `ResultSet`/`Statement` throws exception: child resources still close.
5. `rollback()` throws exception: rollback error appears in suppressed exceptions and original error is preserved.
6. `commit()` throws exception under simulated network loss: system marks outcome unknown and does not blindly retry.
7. Connection returned to pool: `autoCommit`/isolation/read-only state resets per pool config.
8. Cancel/timeout mid-query: statement cancels per driver, transaction rolls back, and connection is returned or evicted.
9. Small pool under load: no connection remains held after requests finish.
10. Deadlock/serialization failure: bounded whole-transaction retry with idempotency.
11. Savepoint: optional step rolls back while main transaction can still commit.
12. Shutdown: stop accepting new transactions, wait/cancel in-flight transactions, then close pool.

Tests should run against a database/driver close to production for timeout, deadlock, commit failure, and pool reset behavior. Mock JDBC can verify method call ordering, but cannot faithfully simulate database semantics.

## 20. Common mistakes

- **Forgetting `commit()`:** manual transactions are never confirmed. Define clear success paths.
- **Forgetting `rollback()` on exceptions:** uncommitted changes and locks may linger. Roll back at the transaction owner.
- **Rolling back without closing connection:** connection stays held by borrower and the pool cannot reuse it. Close via try-with-resources.
- **Closing connection before rollback:** pool/driver may handle it, but the application loses error control. Roll back explicitly before closing.
- **DAO committing itself:** breaks multi-step transactions. Let the service/transaction manager own the boundary.
- **Each DAO acquiring its own connection:** SQL statements no longer share a transaction. Pass the same connection or use a transaction manager.
- **Catching and ignoring rollback exceptions:** hides evidence that the connection may be unsafe. Attach suppressed and consider eviction.
- **Calling `setAutoCommit(true)` in `finally` while transaction is open:** can commit accidentally. End the transaction first and let the pool reset state.
- **Assuming `close()` always closes the physical socket:** with a pool, `close()` usually returns the logical connection. This is necessary for reuse.
- **Retrying after a commit exception:** commit may have succeeded with lost acknowledgement. Use idempotency and status checks.
- **Holding transactions during HTTP calls or file writes:** holds connections/locks too long. Separate I/O outside transactions or use outbox/saga.
- **Using a huge pool to cure leaks:** increases database sessions without fixing ownership. Find long-held connections.

## 21. Implementation checklist

- Is the transaction boundary at the right business layer?
- Do all statements in a unit of work share the same connection?
- Is auto-commit set properly and are commit/rollback explicit?
- Are `ResultSet` and `Statement` closed with try-with-resources?
- Do all pre-commit exceptions lead to rollback?
- Are rollback failures preserved as suppressed exceptions?
- Are commit failures treated as potentially unknown outcomes?
- Is the connection always closed/returned to the pool?
- Does the pool reset state and evict broken connections per contract?
- Are transactions kept free of network waits or long file processing?
- Do timeouts/cancellations cancel queries, roll back, and clean up connections?
- Are retries bounded, error-classified, and idempotent?
- Do metrics track pool active/idle/pending, acquire duration, and transaction duration?
- Have success, SQL failure, runtime exception, rollback failure, commit ambiguity, and pool exhaustion been tested?

## 22. Conclusion

Commit and rollback determine transaction outcomes; try-with-resources guarantees statements, result sets, and connections close on every exit path. In applications using connection pools, `Connection.close()` normally returns the logical connection to the pool for reset and reuse. It does not substitute for explicit rollback when a transaction is known to have failed.

Let a single transaction owner manage the entire unit of work, share the same connection across DAOs, roll back on exceptions, and preserve rollback failures as suppressed exceptions. In particular, errors during `commit()` can leave an uncertain outcome; never blindly retry side effects without idempotency or status verification. Short transactions, thorough cleanup, and clear pool metrics prevent holding locks, connections, and database resources too long when errors occur.
