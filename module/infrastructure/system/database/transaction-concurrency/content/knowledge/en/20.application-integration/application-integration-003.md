# Connection Pools and the Risk of Leaking Autocommit or Isolation State

Connection pools reuse physical database connections to reduce the cost of opening connections and authenticating on every request. Applications typically borrow a connection for a short time, execute queries, and then call `close()` to return it to the pool. In a pooled environment, `close()` usually closes the logical handle held by the application; the physical connection may remain open for the next request to use.

This reuse creates an important requirement: session state must be cleaned before handing the connection to the next borrower. If request A disables autocommit, changes the isolation level, or sets session variables and returns the connection without restoring them, request B may receive a session carrying A's configuration. The consequences can include transactions left open unexpectedly, locks held for too long, data read under an unintended isolation level, or even data leakage across tenants if schema/role state leaks as well.

To use a pool safely, manage transactions with explicit commit/rollback structures, restore connection attributes to a standard configuration, understand the pool's reset limitations, and discard connections whenever a clean state cannot be verified.

## 1. Logical Connections vs. Physical Connections

Without a pool, a request typically creates a physical connection, uses it, and closes it completely:

```text
Request A                         Database
   |                                  |
   |------ open physical connection ->|
   |<------------- session A ---------|
   |                                  |
   |------ SQL / COMMIT ------------->|
   |------ close physical session --->|
```

With a connection pool, the lifecycle is different:

```text
Request A             Pool                 Database
   |                    |                      |
   |-- borrow() ------->|                      |
   |<-- logical handle -|-- reuse session --->|
   |                    |                      |
   |-- SQL / COMMIT -------------------------->|
   |-- close() -------->|                      |
   |                    | keep physical session|
   |                    |                      |
Request B              |                      |
   |-- borrow() ------->|                      |
   |<-- logical handle -|-- same session ----->|
```

The application owns the handle during the borrow period. The pool owns the physical connection lifecycle and decides when to create, validate, reuse, or destroy it. Therefore, `Connection.close()` in a pool usually means "return the connection," not necessarily "close the database session immediately."

A physical connection is normally tied to a database session. A session can hold state beyond committed data, such as autocommit, isolation level, current schema, role, session variables, temporary tables, timezone, locks, or an open transaction. Reusing a session without resetting the relevant state can cause the next request to run in an environment different from the configuration it expects.

## 2. State That Can Leak Between Two Requests

Common attributes:

| State | Risk if leaked |
|---|---|
| `autoCommit` | The next request may accidentally run multiple statements in one transaction or have each statement auto-commit unexpectedly. |
| Transaction isolation | The next request reads data with an isolation level different from the application's configuration, altering visibility and conflict behavior. |
| `readOnly` | Write requests may be rejected or handled in read-only mode by the driver/database. |
| Catalog/schema/search path | Unqualified queries may read from or write to the wrong schema. |
| Role, tenant, or security context | The next request may run with the permissions or data scope of the previous request. |
| Session variables and `SET` options | SQL statements may behave differently, e.g., timezone, locale, isolation, or engine-specific settings. |
| Temporary tables | Temporary data from the previous request may persist in the session and affect the next request. |
| Session-level advisory locks | Locks may remain held after the transaction ends if not released properly. |
| Network timeout, schema, catalog, or client info | The next request may inherit unwanted timeouts or metadata. |

Not every attribute is managed by the same API. JDBC provides setters for certain states such as autocommit, isolation, read-only, catalog, and schema; DBMS-specific SQL commands can alter other session state. Pools may reset common JDBC attributes, yet not necessarily understand every custom `SET` statement the application executed.

## 3. What Can `autoCommit` Leakage Cause?

In JDBC, new connections are usually in autocommit mode by default, though a pool may configure a different baseline. When `autoCommit = true`, each statement commits automatically upon completion per JDBC semantics. When `autoCommit = false`, the application must end the transaction with `commit()` or `rollback()`.

Suppose request A disables autocommit to perform two updates:

```java
Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

try {
    updateAccountA(connection);
    updateAccountB(connection);
    connection.commit();
} finally {
    connection.close();
}
```

This code is problematic if an exception occurs before `commit()`: it does not explicitly roll back. If the pool cannot handle that transaction state or the connection is not reset properly, the next request may receive a connection with an open transaction, holding locks and containing uncommitted changes.

Another mistake is request A changing autocommit and returning the connection without restoring it. Request B may assume every statement auto-commits, whereas the connection is actually still in `autoCommit = false`. If B does not call commit, its changes may be rolled back when the pool cleans up or held inside the same transaction longer than intended.

Key takeaway: disabling autocommit alters the connection/session state. Always end the current transaction and restore configuration before returning the connection.

## 4. Isolation Level Leakage Changes How Subsequent Requests Read Data

JDBC allows setting the isolation level via `Connection.setTransactionIsolation(...)`. For example:

```java
connection.setTransactionIsolation(Connection.TRANSACTION_SERIALIZABLE);
```

If request A sets `SERIALIZABLE` to protect a sensitive workflow without restoring the baseline, request B may inadvertently run at this level. That can increase lock waits, serialization failures, and retries. Conversely, if A lowers the isolation level to `READ UNCOMMITTED` or a weaker level and leaves it there, request B may not receive the guarantees it relies on.

The isolation level is typically connection/session state or transaction state depending on the DBMS and driver. When the change takes effect also depends on the product. Some systems only apply the new level to the next transaction; calling the setter mid-transaction may be rejected or have vendor-specific behavior. Therefore:

- Set the isolation level before starting the transaction to which it should apply.
- Do not change the isolation level in the middle of a running transaction unless the DBMS documentation explicitly confirms the behavior.
- Restore the baseline level before returning the connection.
- Check the actual level on the server when investigating bugs rather than relying solely on configured values in code.

A request with leaked `SERIALIZABLE` can make subsequent requests wait or abort due to conflicts. A request with a leaked lower level can cause the application to observe state incompatible with business assumptions. Both are correctness and operational bugs.

## 5. What Does a Pool Reset and Where Are Its Limits?

Popular JDBC pools typically track or restore several connection attributes defined by JDBC, such as autocommit, isolation, read-only, catalog, schema, or network timeout, depending on the product and configuration. Some pools also roll back unfinished transactions when a connection is returned.

However, do not assume every pool resets all session state. For example:

- `SET search_path`, `SET ROLE`, session variables, or DBMS-specific `SET` options may not be tracked by the pool.
- Temporary tables may persist until the session ends or be dropped according to specific rules.
- Session-level advisory locks may survive after the transaction ends.
- Prepared statements, cursors, or specialized resources may have their own lifecycles.
- Stored procedures may alter session state as a side effect.

A connection initialization statement such as `connectionInitSql` usually runs when creating the physical connection, not necessarily every time a borrower receives a connection. If the application alters session state on each request, reset it correspondingly when returning the connection or design self-terminating scoped operations.

Read your pool's documentation to know clearly:

1. Which JDBC attributes are tracked and restored.
2. Whether the pool rolls back unfinished transactions on connection return.
3. When a reset fails, whether the connection is returned to the pool or discarded.
4. Whether there is a reset-on-return hook or custom connection initializer.
5. Which baseline configuration is applied to new connections and reused connections.

Do not use automatic pool resets as an excuse to skip cleanup in application code. The application must still close transactions properly and avoid leaving connections in an indeterminate state.

## 6. Safe Transaction Management Pattern in JDBC

For application-managed transactions, the basic structure is:

```java
try (Connection connection = dataSource.getConnection()) {
    try {
        connection.setAutoCommit(false);

        updateAccountA(connection);
        updateAccountB(connection);

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

This example illustrates rolling back on error and always closing the logical handle. In production code, if rollback fails or protocol state is no longer trustworthy, the application must ask the pool to discard the physical connection using the pool-specific API. Calling `close()` alone is not always enough to ensure a broken connection is discarded.

A complete transaction helper needs to manage both initial setup and cleanup. Conceptual example:

```text
connection = pool.borrow()
baseline = expectedPoolConfiguration
reusable = true

try:
    verifyOrNormalizeConnectionToBaseline(connection, baseline)

    set required isolation before transaction
    set autoCommit = false

    try:
        execute all database work
        commit
    catch error:
        try rollback
        catch rollbackError:
            reusable = false
            attach rollbackError to error
        raise error

finally:
    if reusable:
        reset JDBC and DBMS session state to baseline
        if reset fails:
            reusable = false

    if reusable:
        close logical handle and return to pool
    else:
        evict/discard physical connection using pool-specific API
```

A key point is not to restore autocommit by simply calling `setAutoCommit(true)` while a transaction is still open. According to JDBC, switching autocommit from `false` to `true` mid-transaction can commit the current transaction. Roll back first if cancellation is needed, confirm the transaction has ended, and only then restore autocommit. If rollback fails, do not proceed with resetting as if the connection were clean.

## 7. Restoring Isolation Level and JDBC Attributes

If the application temporarily alters attributes, it needs to know the standard baseline to restore. One simple way is to save the values before changing them:

```java
int previousIsolation = connection.getTransactionIsolation();
boolean previousReadOnly = connection.isReadOnly();
boolean previousAutoCommit = connection.getAutoCommit();
boolean transactionFinished = false;
boolean reusable = true;
boolean commitAttempted = false;

try {
    // Property changes must be performed outside a transaction.
    connection.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
    connection.setReadOnly(false);
    connection.setAutoCommit(false);

    runWork(connection);
    commitAttempted = true;
    connection.commit();
    transactionFinished = true;
} catch (SQLException | RuntimeException error) {
    if (commitAttempted && isCommitOutcomeUnknown(error)) {
        reusable = false;
        // Cannot infer that commit failed; reconcile using operation ID.
    } else {
        try {
            connection.rollback();
            transactionFinished = true;
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
            reusable = false;
        }
    }
    throw error;
} finally {
    // Only reset once the transaction is confirmed to have ended.
    if (reusable && transactionFinished) {
        try {
            connection.setAutoCommit(previousAutoCommit);
            connection.setReadOnly(previousReadOnly);
            connection.setTransactionIsolation(previousIsolation);
        } catch (SQLException resetError) {
            reusable = false;
            // Record cleanup error and evict connection from pool.
        }
    }

    if (reusable) {
        connection.close(); // Return logical handle to pool.
    } else {
        // Call pool evict/invalidate API; do not reuse this session.
        evictFromPool(connection);
    }
}
```

This is an illustrative example; `evictFromPool` and `isCommitOutcomeUnknown` are placeholders to be implemented per the pool, driver, and DBMS APIs. If connection is lost during commit, do not assume a subsequent rollback proves commit failed: the outcome may be indeterminate and requires reconciliation via an operation ID/idempotency key on a new connection. If rollback fails, the transaction is also not confirmed to have ended and the connection must not be reset as if it were clean. In addition, saving prior values is only safe if the pool guarantees the handed-out connection starts at a reliable baseline. If state may have leaked from a previous borrower, saving and restoring will merely preserve the wrong state. A sound design requires the pool to reset to the configured baseline and/or verify the baseline upon borrow.

Cleanup order also matters:

1. End the transaction with commit or rollback.
2. Only after the transaction has ended, restore autocommit, isolation, and read-only according to driver/DBMS rules.
3. Restore catalog/schema or custom session state.
4. If any cleanup step fails, evict the connection from the pool.

Do not let an error in `finally` mask the original exception. Record cleanup errors as suppressed exceptions or log them correlated with the operation ID.

## 8. Custom Session State and Tenant Safety

Some applications share the same database/schema across multiple tenants and set the tenant context in the session:

```sql
SET app.current_tenant = 'tenant_42';
```

Or they alter the schema/role/search path before querying. If that state persists when the connection is returned to the pool, another tenant's request may accidentally run in the old context.

This is a security and data-isolation risk. Do not rely on "every request will re-set the tenant" if a code branch might forget to set it or a query executes before the setup step. You need to:

- Set the tenant context at a mandatory entry point before any data queries.
- Reset the context within the same connection lifecycle, even if an exception or cancellation occurs.
- Prefer transaction-scoped mechanisms such as `SET LOCAL` in PostgreSQL where appropriate, because the state is scoped to the transaction and expires automatically when the transaction ends.
- Do not assume `SET LOCAL` or similar mechanisms are portable; check your specific DBMS.
- Use row-level security or appropriate database privileges as an additional defense layer if the model requires it.
- Test reusing the same physical connection across two different tenants.

If session context is used to determine access privileges, a reset failure must cause the connection to be discarded. Never return it to the pool in an unknown tenant or role state.

## 9. `SET SESSION`, `SET LOCAL`, and Persistence Scope

DBMSs offer different ways to configure settings at different scopes. For example, in PostgreSQL:

- `SET` changes a parameter for the session and can persist across multiple transactions on the same connection.
- `SET LOCAL` limits the change to the current transaction; the change automatically expires when the transaction ends.
- `SET` executed inside a transaction can be rolled back with the transaction if it rolls back, per PostgreSQL rules.

In MySQL, `SET SESSION` modifies a variable for the current session; `SET GLOBAL` affects global defaults or server-wide state depending on the variable and privileges. Never use `SET GLOBAL` as a way to configure settings for a single request.

SQL Server has many session-bound `SET` options, and Oracle has `ALTER SESSION` commands. These commands do not share the same syntax or scoping as PostgreSQL. Clearly distinguish server-level, session-level, and transaction-level configuration before using them in pooled code.

If you only need a temporary setting for one transaction, prefer JDBC APIs or DBMS-supported transaction-scoped syntax. Avoid lingering session changes if there is no reliable reset.

## 10. What Should the Connection Pool Do When a Borrower Returns a Connection?

A solid lifecycle typically consists of these steps:

1. The borrower ends the current transaction with commit or rollback.
2. The borrower closes statements, result sets, and related resources.
3. The borrower restores any session attributes it modified.
4. The pool checks for unfinished transactions and performs cleanup per policy.
5. The pool resets the JDBC attributes it tracks.
6. The pool validates that the connection is still alive and free of protocol errors.
7. The pool returns the physical connection to the idle list or discards it if cleanup/validation fails.

The pool may perform some steps automatically, though details vary by library. Do not assume the order or the list of reset attributes without reading the actual documentation and configuration.

Some pools provide leak detection to warn when a connection is borrowed for too long. Leak detection helps catch forgotten handle closes, but does not necessarily detect session state that was altered and returned on time. State leaks require separate testing.

## 11. Validation Does Not Equal Reset

A pool can check whether a connection is still alive via `Connection.isValid(timeout)` or a validation query. This confirms a certain level of communication with the database, not that the connection is clean.

For example, `SELECT 1` can succeed even if the connection is still in `autoCommit = false`, the isolation level was changed, or the session still holds an old tenant variable. Therefore, distinguish between:

- **Validation:** is the connection still alive and usable?
- **Reset:** has the connection returned to the expected standard state?
- **Transaction cleanup:** has the prior transaction committed/rolled back and stopped holding resources?

These three tasks complement each other. A connection can be alive yet dirty; it can also be reset yet no longer connected.

## 12. When Must a Connection Be Evicted from the Pool?

If a connection cannot be brought back to a known state, it should not be reused. Cases that typically require eviction/discarding:

- `rollback()` fails or connection is lost during rollback.
- Connection is lost during commit, leaving an indeterminate outcome and an unusable session.
- A command to reset session state fails.
- The driver reports the connection or protocol is in an error state.
- It cannot be determined whether the old transaction has ended.
- Cancellation/timeout leaves the session unresponsive or unable to confirm the statement stopped.

In plain JDBC, `Connection.close()` does not provide a portable API to tell every pool to discard a physical connection. Some pools have dedicated APIs to evict or invalidate a connection. JDBC also has `Connection.abort(Executor)`, but how it integrates with pool proxies and discard policies depends on the library. Use the mechanism supported by your pool; do not arbitrarily unwrap physical connections unless the library permits it.

If cleanup fails only on a custom attribute, the connection may still work at the network level yet be unsafe in terms of state. Treat reset failures as connection failures and evict the connection from the pool.

## 13. Do Not Mutate Connections Managed by a Framework Transaction Manager

In applications using the Spring transaction manager, JTA, or another transaction management framework, the connection may be bound to a transaction context. Business code should not arbitrarily call `commit()`, `rollback()`, or alter autocommit/isolation on a framework-managed connection.

Instead, declare transaction boundaries through the framework's mechanisms, such as annotations or transaction templates, and let the transaction manager manage the connection. If a specific isolation level is needed, configure it at the transaction boundary using the framework-supported API.

Manually altering connection state inside a framework-managed transaction can desynchronize the framework's expectations from the database, leading to premature commits, incorrect rollbacks, or connections not being synchronized properly. Only access the connection directly when the framework permits it and follow its lifecycle strictly.

## 14. Testing for State Leaks by Reusing the Same Connection

Tests should force the pool to reuse the same physical connection in order to detect state leaks. You can configure a test pool with `maximumPoolSize = 1` and serialize two borrowers.

### Autocommit scenario

1. Borrower A acquires a connection and verifies the baseline `autoCommit`.
2. A calls `setAutoCommit(false)`, performs an update, and then rolls back.
3. A returns the connection.
4. Borrower B acquires the next connection.
5. B verifies `getAutoCommit()` matches the configured baseline.
6. B performs a test update and verifies the transaction exhibits the expected commit behavior.

### Isolation scenario

1. A changes isolation to `SERIALIZABLE` and finishes the transaction.
2. A returns the connection.
3. B re-acquires the same physical connection.
4. B verifies isolation has returned to the baseline, e.g., `READ_COMMITTED` if that is the application configuration.

### Session state scenario

1. A sets a custom schema, role, tenant context, or session variable.
2. A returns the connection in both success and exception cases.
3. B acquires the connection and verifies none of A's state remains.
4. Repeat when A suffers a timeout, cancellation, or rollback failure to verify the connection is discarded if it cannot be reset.

Do not check only JDBC getter values. For DBMS-specific state, execute a verification query on the server or check the actual context the query uses. Verify that the pool actually handed out the same physical connection in the test; otherwise the test might inadvertently use a new session and miss the bug.

## 15. Monitoring the Pool and Connection State

Operational metrics help distinguish pool connection exhaustion from state leaks:

| Metric | What to observe |
|---|---|
| Active connections | Number of connections currently held by borrowers. |
| Idle connections | Number of connections ready to be borrowed. |
| Pending borrowers | Number of requests waiting for a connection. |
| Acquisition time | Time taken to obtain a connection from the pool. |
| Usage duration | How long a borrower holds a connection. |
| Validation failures | Number of connections failing liveness checks. |
| Reset/eviction failures | Number of failed resets or evicted connections. |
| Transaction age | Age of open transactions if provided by the DBMS. |
| Lock waits | Lock wait durations associated with application sessions. |

A connection held for too long may indicate an application-layer connection leak. A connection returned with an old transaction or session state still attached is a state leak. Both problems can appear together but require different investigations.

When investigating, correlate application logs with connection/session IDs, request IDs, and transaction boundaries. Do not log sensitive information such as authentication tokens or tenant payloads solely to diagnose session state.

## 16. Safe Design Workflow for Pooled Applications

1. Define the connection baseline: autocommit, isolation, read-only, schema/catalog, role, and mandatory session settings.
2. Decide which layer owns transactions: plain JDBC code, framework transaction manager, or container.
3. Set isolation and required attributes before starting a transaction.
4. Keep transactions short; do not perform external I/O while holding locks.
5. Commit on success; roll back on error or cancellation if the transaction has not committed.
6. Close statements/result sets and restore custom state.
7. Ensure the pool resets to baseline and evicts connections when rollback/reset/validation fails.
8. Test two consecutive borrowers on the same physical connection, including exceptions, timeouts, and cancellations.
9. Monitor transaction age, lock waits, pool acquisition, reset failures, and connection evictions.
10. Read the documentation for your specific pool, JDBC driver, and DBMS; do not rely on generic reset assumptions across all products.

## 17. Pre-Production Checklist for Connection Pools

- [ ] Every borrower closes the logical connection in all code paths, including exceptions.
- [ ] Transactions are explicitly committed or rolled back before returning the connection.
- [ ] `autoCommit` is restored to the standard baseline after the transaction.
- [ ] Isolation level is set before the transaction and reset to baseline.
- [ ] Read-only, schema, catalog, role, and session variables are explicitly managed.
- [ ] `SET SESSION` commands are reset; transaction-scoped settings are preferred where suitable.
- [ ] `setAutoCommit(true)` is never called as a substitute for rollback while a transaction is open.
- [ ] Rollback/reset failures cause the connection to be evicted from the pool.
- [ ] It is clearly understood whether `close()` returns the connection to the pool or closes the physical session.
- [ ] Validation is distinguished from reset and transaction cleanup.
- [ ] When a framework transaction manager owns the connection, code does not manually commit/roll back.
- [ ] State has been tested across two borrowers on the same physical connection.
- [ ] Cancellation, timeout, connection drop, and indeterminate commit outcomes have been tested.
- [ ] Metrics exist for active/idle/pending connections, acquisition time, transaction age, lock waits, and evictions.

Connection pools enable session reuse, but they also make session state outlive a single request. Therefore, autocommit, isolation levels, and session settings must be treated as resources with a lifecycle: configure before use, finish the transaction, reset to baseline, and discard the connection if a clean state cannot be verified. Only then will the next request receive a connection that behaves according to the configuration the application expects.
