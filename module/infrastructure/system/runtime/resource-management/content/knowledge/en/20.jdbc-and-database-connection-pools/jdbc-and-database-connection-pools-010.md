# Resetting Session State Before Connection Reuse

A connection pool maintains a set of physical database connections so multiple requests can borrow and return them without establishing TCP, TLS, or authenticating to the database on every access. The application typically receives a logical connection handle from the pool. When calling `close()` on this handle, the pool reclaims the lease and can hand the same physical connection to the next request.

Problems arise when a prior request mutates session state and returns the connection without restoring it. The subsequent request can inherit a transaction, schema, isolation level, read-only mode, role, session variable, temporary object, or other settings. This is both a correctness bug and a potential cross-tenant security vulnerability.

**Resetting session state** means returning the connection to the configured baseline before the pool grants it to the next borrower. Reset must cover both JDBC properties tracked by the pool and session state created by arbitrary SQL statements. If the pool cannot prove the connection is clean, that physical connection must be evicted rather than returned to the pool.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson focuses on logical lease and physical connection lifecycles, transaction cleanup, state reset, ownership, reset failures, pool bounds, and observing connections held or returned in a dirty state.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish a logical connection handle from a physical database connection.
- Explain why `close()` on a pooled handle typically returns the connection to the pool.
- Identify JDBC properties and session state that can leak across borrowers.
- Roll back transactions before resetting auto-commit and other properties.
- Restore a connection to a baseline configured by the application/pool.
- Handle state mutated via SQL that the pool does not track.
- Close `Statement`, `ResultSet`, and dependent resources before returning a connection.
- Evict physical connections when reset or validation fails.
- Design safe transaction scopes and tenant isolation.
- Monitor pool usage, reset failures, connection leaks, and acquisition wait times.

## 1. Logical connections and physical connections

### 1.1. Connection pools reuse physical connections

When an application calls `DataSource.getConnection()`, the pool usually returns a proxy or logical handle. The handle represents a time-bounded lease. Beneath it lies a physical connection holding sockets, file descriptors, protocol state, and a database session.

~~~mermaid
flowchart TD
    A["Request A borrows connection"] --> B["Logical handle A"]
    B --> C["Physical connection / DB session"]
    C --> D["Request A uses transaction and session"]
    D --> E["close() returns lease to pool"]
    E --> F["Pool resets session"]
    F --> G["Physical connection idle"]
    G --> H["Request B receives logical handle B"]
~~~

If reset succeeds, Request B receives a session at baseline. If reset is skipped or fails while the connection is still reused, Request B may inherit Request A's state.

### 1.2. `close()` follows ownership semantics

With `DriverManager` or an unpooled connection, `close()` normally closes the physical connection. With a pooled `DataSource`, `close()` on the logical handle normally ends the lease and tells the pool to reclaim the connection. The pool decides whether to reset, keep idle, or close the physical connection.

Therefore:

- Always close the logical `Connection` when finished.
- Never keep a logical handle in a shared field after the lease ends.
- Never manually close the underlying physical connection behind a proxy.
- Never assume `close()` always means the TCP socket closed.
- Never call `close()` twice from different owners if the wrapper has its own lifecycle.

Pool implementations differ on reset timing and eviction policies. Read the contract of your pool and configure it explicitly.

## 2. Session state that can leak

A connection holds more than the current transaction. A database session carries multiple properties that outlive a single SQL statement.

### 2.1. JDBC state

| Property | JDBC API | Risk if not reset |
|---|---|---|
| Auto-commit | `getAutoCommit()`/`setAutoCommit()` | Subsequent requests may unintentionally run inside a transaction |
| Read-only | `isReadOnly()`/`setReadOnly()` | Queries or writes behave differently than expected |
| Isolation level | `getTransactionIsolation()`/`setTransactionIsolation()` | Isolation and locking differ from prior request |
| Catalog | `getCatalog()`/`setCatalog()` | Queries execute against the wrong database/catalog |
| Schema | `getSchema()`/`setSchema()` | Unqualified table names resolve to the wrong schema |
| Holdability | `getHoldability()`/`setHoldability()` | `ResultSet` cursors survive commits under wrong policy |
| Type map | `getTypeMap()`/`setTypeMap()` | SQL-to-Java type mappings are altered |
| Client info | `getClientInfo()`/`setClientInfo()` | Session metadata carries wrong tenant or request info |
| Network timeout | `getNetworkTimeout()`/`setNetworkTimeout()` | I/O timeout lingers from prior borrower |
| Warnings | `getWarnings()`/`clearWarnings()` | Stale warnings confuse diagnostics |

Pools may track some JDBC properties when the application calls setters through the proxy. However, coverage depends on the implementation and version. Never assume every state is reset simply because the pool tracks auto-commit, isolation, or read-only.

### 2.2. Session state mutated via SQL

Many databases allow modifying session state with SQL statements. For example:

- `SET ROLE` or changing session authorization.
- Changing `search_path`, current schema, or default namespace.
- Changing timezone, locale, date format, or NLS settings.
- Setting session variables or application context.
- Creating temporary tables, temporary views, or temporary sequences.
- Registering `LISTEN` channels, advisory locks, or session-level locks.
- Modifying optimizer/session parameters.
- Creating server-side prepared statements or session-scoped cursors.

Pools can rarely infer all such changes if the application runs arbitrary SQL. Calling `Connection.setSchema()` and running a SQL command to change schema can have different semantics; a pool can reset only state it tracks or has an explicit reset hook for.

### 2.3. State leaks can become security vulnerabilities

Suppose Tenant A's request runs `SET ROLE` or switches schema and returns the connection. Tenant B's request receives the same session and runs a query without schema qualification. If the old role/schema remains active, Request B may read the wrong data or run with unintended privileges.

Do not rely on every request remembering to overwrite every property. Establish a centralized baseline, verifiable resets, and tests alternating between tenants/roles.

## 3. Define a baseline before resetting

Resetting does not mean resetting to the database or driver default. It means restoring the **baseline expected by the pool/service**.

For example, a service's baseline might be:

- Auto-commit enabled.
- Read-only disabled.
- Isolation level `READ_COMMITTED`.
- Designated application schema.
- Default catalog.
- Holdability `CLOSE_CURSORS_AT_COMMIT`.
- Network timeout per service config.
- Client info holding only static service metadata.
- Role/session variables at the default service account state.

The baseline must match how the pool initializes new physical connections. If the pool configures an isolation level different from the JDBC default, resetting to the JDBC default introduces wrong behavior.

### 3.1. Store the baseline in pool configuration

Define the baseline in an immutable configuration used consistently for:

1. Initializing new physical connections.
2. Resetting connections after every lease.
3. Validating connections before reissuing.

Never read state from a dirty connection and treat its current values as the baseline. Never use the previous borrower's state to restore state for the next borrower.

### 3.2. Difference between initialization and reset

Initialization runs when the pool creates a new physical connection. Reset runs whenever a lease ends and before the connection is handed out again.

A hook named `connectionInitSql` in some pools typically runs only when creating a physical connection. It does not necessarily run after every `close()` returning a lease. Never use an initialization hook in place of a reset hook unless the pool documentation explicitly guarantees that semantics.

## 4. Safe reset ordering

Reset must follow a specific order to avoid accidental commits, changing attributes inside an open transaction, or returning a dirty connection to the pool.

### 4.1. Close dependent resources first

Close `ResultSet`, `Statement`, `CallableStatement`, and application resources opened from the connection. try-with-resources closes in reverse order:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "SELECT id, name FROM customer WHERE id = ?")) {
    statement.setLong(1, customerId);
    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return mapCustomer(resultSet);
        }
    }
}
~~~

Closing `Statement` generally closes the current `ResultSet` per JDBC contract, but explicit scope management clarifies ownership and avoids retaining cursors unexpectedly.

### 4.2. Roll back before changing auto-commit

If auto-commit is off, a transaction may still be active. Before resetting:

1. Roll back any open transaction.
2. Clean up savepoints/cursors/related resources if needed.
3. Only afterward restore auto-commit to baseline.

Per JDBC, switching auto-commit from `false` to `true` can commit the current transaction. Therefore, never use `setAutoCommit(true)` as a way to roll back. Call `rollback()` explicitly first so you do not accidentally commit the previous borrower's data.

### 4.3. Reset session-level state

Run reset commands or reset hooks per database/pool to clear roles, variables, namespaces, temporary objects, locks, and custom state modified by the application.

Exact ordering depends on the database. Some reset commands cannot run inside a transaction; some invalidate prepared statements/cursors or affect driver caches. Use the mechanism supported by your database and pool.

### 4.4. Restore JDBC properties

After rollback and SQL reset, restore catalog/schema, isolation, read-only, holdability, type map, client info, network timeout, warnings, and auto-commit to baseline.

Set auto-commit to baseline after the transaction is rolled back and other properties are restored. For a special baseline like `autoCommit=false`, enforce a clear transaction contract for the next borrower.

### 4.5. Validation and deciding whether to return to the pool

If reset completes and the connection remains healthy, the pool can return it to idle. If reset, rollback, or validation fails, never hand that connection to another borrower. Mark it broken/evict and close the physical connection via the pool API.

## 5. Example transaction scope at the application layer

The safest path is bounding transactions to a single method/service operation and always finishing the transaction before returning the connection.

~~~java
public Order loadOrder(DataSource dataSource, long orderId)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setReadOnly(true);
        connection.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
        connection.setAutoCommit(false);

        try (PreparedStatement statement =
                     connection.prepareStatement(
                             "SELECT id, status FROM orders WHERE id = ?")) {
            statement.setLong(1, orderId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    connection.rollback();
                    return null;
                }

                Order order = mapOrder(resultSet);
                connection.commit();
                return order;
            }
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

This example illustrates transaction boundaries and resource scoping. If commit or rollback fails, the pool must recognize the connection may no longer be safe for reuse; the application should not swallow errors and treat the connection as cleanly reset. Pool reset is an extra defense layer, not a substitute for proper application-level transaction handling.

In production code, align property-change ordering with your database/driver; `setReadOnly` and `setTransactionIsolation` should usually occur before starting a transaction. Never mutate state mid-transaction if the driver/database does not support it.

## 6. Resetting JDBC properties

A reset adapter can compare current state against the baseline and call setters only when needed. The following pseudocode illustrates the idea; a production adapter must handle `SQLException` per property and use pool APIs to evict on error.

~~~java
void resetJdbcState(Connection connection, Baseline baseline)
        throws SQLException {

    if (!connection.getAutoCommit()) {
        connection.rollback();
    }

    if (!Objects.equals(connection.getCatalog(), baseline.catalog())) {
        connection.setCatalog(baseline.catalog());
    }

    if (!Objects.equals(connection.getSchema(), baseline.schema())) {
        connection.setSchema(baseline.schema());
    }

    if (connection.getTransactionIsolation()
            != baseline.isolation()) {
        connection.setTransactionIsolation(baseline.isolation());
    }

    if (connection.isReadOnly() != baseline.readOnly()) {
        connection.setReadOnly(baseline.readOnly());
    }

    if (connection.getHoldability() != baseline.holdability()) {
        connection.setHoldability(baseline.holdability());
    }

    if (!connection.getTypeMap().equals(baseline.typeMap())) {
        connection.setTypeMap(new HashMap<>(baseline.typeMap()));
    }

    if (!connection.getClientInfo().equals(baseline.clientInfo())) {
        connection.setClientInfo(baseline.clientInfo());
    }

    if (connection.getNetworkTimeout()
            != baseline.networkTimeoutMillis()) {
        connection.setNetworkTimeout(
                baseline.networkTimeoutExecutor(),
                baseline.networkTimeoutMillis());
    }

    connection.clearWarnings();

    if (!connection.getAutoCommit() && baseline.autoCommit()) {
        // rollback was already called at the start of the method.
        connection.setAutoCommit(true);
    } else if (connection.getAutoCommit() != baseline.autoCommit()) {
        connection.setAutoCommit(baseline.autoCommit());
    }
}
~~~

This snippet is pseudocode for a reset adapter; `Baseline` must supply immutable values, and `networkTimeoutExecutor` must remain active throughout reset. If the driver does not support resetting a property the application allowed mutating, never ignore the error and reuse the connection. Even calling getters can fail if the connection is already broken.

If `setCatalog(null)` or `setSchema(null)` is unsupported by the driver, the adapter must use an appropriate baseline/database-specific operation. Never catch and ignore failures; an uncertain state must trigger eviction.

### 6.1. Do not rely on `setAutoCommit(true)` to clean up transactions

If auto-commit is `false` and the transaction modified data, `setAutoCommit(true)` may commit. The reset adapter must roll back first. If rollback fails, do not proceed with restoring state and putting the connection back in the pool.

### 6.2. Read-only is not authorization

`setReadOnly(true)` is a workload hint to the driver/database and may carry differing semantics. It does not replace database roles/permissions and should never serve as a security boundary between tenants.

## 7. Resetting session state mutated via SQL

JDBC getters/setters cannot represent all session state. If the application runs SQL that mutates session state, you must have an explicit strategy.

### 7.1. Prefer transaction-local state

When supported by the database, prefer settings scoped to the transaction rather than the session:

- Use transaction-local settings for timeouts, timezones, or search paths if supported by the database.
- Use short transaction scopes.
- Roll back/commit before returning the connection.
- Avoid session-level `SET` inside business logic.

For example, in PostgreSQL, `SET LOCAL` scopes the setting to the current transaction and automatically expires when the transaction ends. This is PostgreSQL-specific behavior; verify syntax and semantics for other databases.

~~~sql
SET LOCAL statement_timeout = '2s';
~~~

### 7.2. Session-level settings must be reset

If session-level `SET` is unavoidable, record baseline values and run database-appropriate reset commands. Never run one generic reset command across every vendor.

Conceptual example:

~~~sql
-- Dialect-specific illustrative SQL; not portable syntax.
SET ROLE application_role;
SET search_path TO app_schema;
~~~

When the lease ends, the pool must restore the role and namespace to baseline. If the reset script cannot run safely, the physical connection must be discarded.

### 7.3. Temporary tables and session objects

Temporary tables can persist across transactions depending on the database and creation options. A request creating a temp table and returning the connection can cause the next request to hit an existing table name or read stale rows.

Other session objects/state such as prepared statements, cursors, advisory locks, and `LISTEN` registrations also require cleanup per database contract.

Never drop temp tables by user-supplied names. Use dedicated schemas, internal names, and reset operations with database-supported semantics.

### 7.4. Avoid overly broad resets without understanding side effects

Some databases provide comprehensive session-reset commands, yet these can:

- Fail to run inside an open transaction.
- Destroy server-side prepared statements or cursors.
- Drop temporary objects and session registrations.
- Desynchronize driver/pool caches.
- Alter session roles or security context.

Use them only when explicitly supported by the pool/database driver. Test reset commands alongside prepared statement caches, transaction managers, and connection initialization settings.

## 8. Pool reset and connection validation

### 8.1. A pool resets only state it knows about

Pools typically track changes made through the JDBC proxy such as auto-commit, read-only, isolation, catalog, and schema. However, if the application sends custom SQL like `SET ROLE` or creates temporary objects, the pool may be unaware that state changed.

Approaches:

- Prohibit business code from mutating session state directly.
- Use a centralized wrapper/repository for session settings.
- Use pool reset hooks or connection customizers.
- Invoke vendor reset APIs before returning the lease.
- Evict the connection if state cannot be restored with certainty.

### 8.2. Validation is not reset

Validation checks whether a connection can still communicate with the database. It does not prove the session is clean.

`Connection.isValid(timeout)` or a validation query detects dead/unresponsive connections. A connection can pass `isValid()` while still retaining the previous borrower's role, schema, isolation, or session variables.

### 8.3. Init hooks vs. return/reset hooks

Hooks running when a physical connection is created only prepare the initial baseline. They do not replace resetting after every lease.

When evaluating a pool, verify:

- Which hook runs when creating a physical connection?
- Which hook runs when borrowing a connection?
- Which hook runs when returning a connection?
- Does a reset failure evict the physical connection?
- Does SQL reset run inside a transaction or after rollback?
- Does the pool track state via the JDBC proxy?

## 9. When reset fails: evict instead of reusing

Reset guarantees isolation between consecutive borrowers. If rollback, reset SQL, setters, or validation fail, never assume state is clean.

Conditions requiring connection eviction:

- `rollback()` throws `SQLException`.
- The connection was aborted or the network session broke.
- Resetting role/schema/session variables failed.
- The driver cannot read or restore required state.
- Closing statements/result sets or cleaning up cursors failed per policy.
- Connection validation failed.
- The database reported a session protocol error or uncertain transaction state.

Standard `javax.sql.DataSource` has no portable eviction API. Use the specific pool's API or an adapter managing physical connections. `Connection.abort(executor)` is a JDBC API, yet its behavior on a pooled proxy depends on the pool; do not call it arbitrarily without verifying the contract.

Pseudocode:

~~~java
try {
    rollbackIfNeeded(connection);
    resetVendorSessionState(connection);
    resetJdbcState(connection, baseline);
    validateForReuse(connection);
    returnToPool(connection);
} catch (SQLException resetFailure) {
    evictPhysicalConnection(connection, resetFailure);
}
~~~

`returnToPool` and `evictPhysicalConnection` above represent pool adapter methods, not standard JDBC `Connection`/`DataSource` methods.

## 10. Managing tenants and session context

Some applications set tenant ID, user role, locale, or schema in the session so the database enforces policies automatically. While this avoids repeating parameters, it turns session reset into a security boundary.

### 10.1. Never trust state from the previous borrower

Every checkout must establish the current borrower's context scoped to the transaction. Never set tenant ID only when it changes; if a request lacks tenant context or setup fails, reject processing and return/evict the connection.

### 10.2. Prefer transaction-local context

When supported by the database, set tenant context within the transaction and finish the transaction before returning the connection. Avoid retaining session variables across requests.

### 10.3. Test alternating tenants

Tests must simulate reusing the exact same physical connection:

1. Tenant A checks out and sets role/schema/context A.
2. Tenant A finishes the transaction and returns the connection.
3. Tenant B checks out that exact physical connection.
4. Verify role/schema/context matches baseline before applying context B.
5. Verify B cannot see A's state or private data.

Testing two separate connections will not catch state leaks caused by reuse.

## 11. Thread ownership and connection hold time

A JDBC `Connection` is generally not designed for concurrent use by multiple threads as a shared session. A logical lease should have one owner or transaction coordinator controlling access.

Never:

- Store `Connection` in a singleton or static field shared across requests.
- Hand `Connection` to a background task and return the lease before the task completes.
- Hold `Connection` during HTTP calls, queue waits, or long file processing.
- Return a connection to the pool while `ResultSet`/`Statement` remain in use by a consumer.
- Keep transactions open across user think time or non-database work.

For async processing, read needed data in a transaction, map to DTOs/value objects, close JDBC resources, and then dispatch data to workers.

## 12. Connection leaks and pool exhaustion

Session reset cannot run if borrowers never return connections. Thus, reset goes hand in hand with managing lease duration and pool capacity.

### 12.1. Signs of connection leaks

- Active connections climb while idle connections drop to 0.
- Threads waiting to acquire increase.
- Connection usage duration exceeds expectations.
- Pool leak detector warns of long-borrowed connections.
- Database session count exceeds actual workload.
- Requests hold transactions while waiting on network or CPU-heavy work.

### 12.2. Metrics to monitor

| Metric | Meaning |
|---|---|
| Active connections | Logical leases currently borrowed |
| Idle connections | Physical connections ready to serve |
| Pending acquire | Threads/requests waiting on the pool |
| Acquire latency | Wait time for a connection |
| Usage duration | Time from checkout to close |
| Max pool size | Physical connection cap |
| Connection creation rate | Frequency of opening new physical connections |
| Validation failures | Connections no longer healthy |
| Reset failures | Sessions unable to be restored |
| Evicted connections | Connections discarded from the pool |
| Transaction rollback count | Transactions rolled back during cleanup |
| Database session count | Sessions observed from the database side |

### 12.3. Pool size cannot exceed database capacity

Total connections across all replicas, workers, and jobs must fit within database limits. For instance, 8 replicas with pool max 20 can open up to 160 connections from this service alone, excluding migrations, admin, and other services.

Raising pool size does not fix connection leaks or long-held transactions. It can overload the database and worsen contention.

## 13. Example of a session state leak

An anti-pattern mutating session state without resetting:

~~~java
try (Connection connection = dataSource.getConnection()) {
    try (Statement statement = connection.createStatement()) {
        statement.execute("SET ROLE tenant_a_role");
        statement.execute("SET search_path TO tenant_a");
        runTenantQuery(connection);
    }
}
~~~

Closing the logical handle does not guarantee all custom session settings are reset by the pool. The next request may inherit the old role or schema if the pool does not track those SQL commands.

A better design uses transaction-local state when supported by the database:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement =
                     connection.prepareStatement(
                             "SELECT set_config('app.tenant_id', ?, true)")) {
            statement.setString(1, tenantId);
            statement.execute();
        }

        runTenantQuery(connection);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This example uses PostgreSQL `set_config` with a third argument of `true` to scope the setting to the current transaction. It is not portable SQL; verify semantics for your database. Never concatenate tenant IDs into SQL strings.

## 14. Testing reset and isolation

Reset logic must be tested on the same physical connection across multiple leases, including error paths.

Scenarios to include:

- Changing auto-commit and throwing an exception.
- Opening a transaction without committing.
- Changing isolation/read-only/schema/catalog.
- Running session-level `SET` or switching roles.
- Creating temporary tables or session objects.
- Closing `Statement` while forgetting `ResultSet`, and vice versa.
- Rollback failure caused by network disconnect.
- Reset SQL failure or killed database session.
- Validation failure on checkout/return.
- Two tenants alternating on the same connection.
- Service shutdown while leases are active.

Verify the pool never returns a dirty connection to idle. When reset fails, verify the physical connection is evicted and the pool creates a replacement when capacity allows.

## 15. Common mistakes

- **Thinking `close()` always closes the socket:** pooled handles usually just return the lease.
- **Thinking the pool resets all session state:** custom SQL may go untracked.
- **Setting auto-commit to true to roll back:** can commit the active transaction.
- **Resetting before rolling back:** setters or reset SQL may fail while a transaction is open.
- **Resetting to JDBC defaults instead of pool baseline:** connections may violate service config.
- **Running init SQL only on creation:** does not reset state after each borrower.
- **Using `isValid()` to prove a clean session:** validation only checks connectivity.
- **Ignoring `SET ROLE`/`search_path`/session variables:** state can leak across tenants.
- **Swallowing reset exceptions:** dirty connections may be reissued.
- **Calling physical close behind a proxy:** can corrupt pool lifecycle tracking.
- **Putting `DataSource` in try-with-resources:** standard `DataSource` is not necessarily `AutoCloseable` and usually lives with the service.
- **Sharing `Connection` across threads:** transactions and session state can interleave.
- **Holding connections during HTTP calls or queue waits:** exhausts the pool even when the database is idle.
- **Raising pool size to cure leaks:** adds database connections and contention.
- **Removing connections from registries before reset finishes:** metrics miss leases still in cleanup.

## 16. Procedure for returning a connection to the pool

**1. Stop work.** Do not create new `Statement`/`ResultSet` objects or queries on a closing lease.

**2. Close child resources.** Close `ResultSet`, `Statement`, cursors, and dependent resources.

**3. Finish the transaction.** Commit on business success; roll back on error or open transaction.

**4. Reset session state.** Restore roles, schemas, variables, temp objects, and vendor-specific state.

**5. Reset JDBC properties.** Restore auto-commit, read-only, isolation, catalog/schema, holdability, type map, client info, network timeout, and warnings to baseline.

**6. Validate.** Verify connection health if required by pool policy.

**7. Return or evict.** Return to idle only when reset succeeds; if uncertain, discard the physical connection.

**8. Monitor.** Record usage duration, reset failures, evictions, active/idle counts, and acquire latency.

## 17. Operations checklist

- [ ] Logical connections have clear owners and short scopes.
- [ ] Connections are closed via try-with-resources.
- [ ] `ResultSet` and `Statement` are closed within their scopes.
- [ ] Transactions are committed/rolled back before returning the lease.
- [ ] `setAutoCommit(true)` is never used as a rollback mechanism.
- [ ] Baseline comes from pool/service configuration, not inferred from current state.
- [ ] JDBC properties are reset to baseline.
- [ ] Session-level SQL state has an appropriate reset hook/vendor reset.
- [ ] Transaction-local settings are preferred when supported by the database.
- [ ] Connections failing reset/rollback are evicted.
- [ ] Validation is not confused with session reset.
- [ ] Init hooks and return/reset hooks have verified semantics.
- [ ] Connections are never shared concurrently across threads.
- [ ] Connections are not held across network calls, queues, or long processing.
- [ ] Tenant isolation is tested by reusing the same physical connection.
- [ ] Pool sizes are summed across replicas and fitted to database capacity.
- [ ] Active/idle, pending acquire, usage duration, reset failures, and evictions are monitored.
- [ ] Shutdown drains active leases and closes the pool per service lifecycle.

Connection pools reuse physical sessions, so returning a logical handle does not automatically guarantee a clean session. Finish transactions via commit/rollback, reset both JDBC properties and SQL-mutated state, and reuse connections only when cleanup succeeds. Whenever baseline state cannot be confirmed, evicting the physical connection protects the next borrower and preserves tenant isolation.
