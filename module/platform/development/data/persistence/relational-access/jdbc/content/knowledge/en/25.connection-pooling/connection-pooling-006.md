# Health Validation and Eviction of Broken Connections in a JDBC Connection Pool

## 1. Why Can a Connection in a Pool Break?

In **JDBC**, creating a physical connection to a database is usually more expensive than borrowing an existing one. Therefore, applications commonly obtain a `Connection` from a `DataSource` backed by a **connection pool** to perform CRUD operations, query via `PreparedStatement`, read `ResultSet`, and manage transactions.

A pool retains physical connections for reuse. However, merely **existing in the pool** does not mean a connection **still works**. A connection can break when:

- The DBMS restarts, actively terminates sessions, or closes connections that have been idle for too long.
- A firewall, NAT, load balancer, or network closes an idle TCP connection while Java is not yet aware of it.
- Network hardware drops connectivity between the moment the application sends SQL and receives the response.
- The driver detects a protocol error, re-authentication failure, or server-side session termination.
- A connection enters an abnormal transaction state and is no longer safe to hand out to the next request.

If the pool reissues such a connection, business logic may encounter a `SQLException` on the very first SQL statement. Systems need mechanisms for **health validation**, **connection error classification**, and **evicting/discarding unusable connections**.

The goal is not to make all SQL errors disappear. It is to reduce the chance of handing out a connection already known to be broken and prevent reusing a connection suspected of being broken after a failure.

## 2. Distinguishing Logical Connections and Physical Connections

When using a pool, `dataSource.getConnection()` usually returns a **representative object** (*proxy/handle*) for a physical connection. Calling `connection.close()` on the handle normally means **returning it to the pool**, not necessarily closing the socket to the DBMS.

| Operation | Meaning With a Pool | What Must Not Be Assumed |
| --- | --- | --- |
| `DataSource.getConnection()` | Borrows a handle; the pool selects/creates a physical connection. | The returned connection is guaranteed healthy at every subsequent instant. |
| `Connection.isClosed()` | Reports closed status according to the handle/driver. | `false` is proof that the network/server connection is still alive. |
| `Connection.isValid(timeout)` | Asks the driver to verify the connection is valid within the deadline. | After returning `true`, no failure can happen on the next SQL statement. |
| `Connection.close()` | Returns the handle to the pool; the pool decides whether to keep or discard the connection. | Every broken connection is guaranteed to be destroyed even if the pool is unaware of the error. |
| Pool **eviction/invalidation** | Removes a physical connection from the reusable set, usually creating a replacement when needed. | This is a standard JDBC method with the same name across all pools. |

`Connection.close()` is a **mandatory** operation from the code borrowing the connection, even when business logic fails. However, **removing a broken physical connection** is the responsibility of the pool or a pool-vendor-specific API; JDBC does not define a universal `DataSource.evictConnection()` method.

```mermaid
flowchart TD
    A[Application needs a connection] --> B[DataSource / Pool]
    B --> C{Connection available?}
    C -- No --> D[Create physical connection]
    C -- Yes --> E[Validate if policy requires]
    E --> F{Valid?}
    F -- No --> G[Evict broken connection]
    G --> D
    F -- Yes --> H[Hand handle to business logic]
    D --> H
    H --> I[Execute SQL / Transaction]
    I --> J{Serious connection error?}
    J -- Yes --> K[Pool marks broken and discards]
    J -- No --> L[Application closes handle]
    K --> L
    L --> M[Valid connection can be reused]
```

The diagram shows a **conceptual flow**, not that every pool always creates new connections immediately or validates at the exact same moment. A pool may initialize connections on demand, maintain a minimum count, or defer replacement creation to avoid increasing DBMS load.

## 3. Two JDBC Checks: `isClosed()` and `isValid()`

### 3.1. `isClosed()` Is Not a Communication Check

`connection.isClosed()` checks whether the handle has been marked closed. If it returns `true`, you should not continue using it. However, `false` only means the driver/handle **has not yet recorded a closed state**; the socket may already have been severed by a network device or the DBMS while idle.

Therefore, a condition like the one below is **insufficient** to confirm a healthy connection:

```java
if (!connection.isClosed()) {
    // WRONG if concluding: the connection can definitely still communicate with the DBMS.
}
```

### 3.2. `Connection.isValid(int timeout)`

Standard JDBC API:

```java
boolean valid = connection.isValid(2); // timeout is in SECONDS.
```

Under the JDBC contract, `isValid(int timeout)` checks validity via a driver mechanism, which may be a ping or a driver-managed query. A valid connection can be used for JDBC operations; when no longer valid, the method returns `false` or throws `SQLException` depending on the situation.

**Points to remember:**

- The `timeout` parameter is measured in **seconds**, not milliseconds. Negative values are invalid; `0` means no time limit is imposed via this parameter.
- Drivers may have their own verification mechanisms; do not assume `isValid()` always emits a visible `SELECT 1`.
- If the driver does not support the necessary method or encounters a communication issue, `SQLFeatureNotSupportedException` or another `SQLException` may occur. Verify against the target driver version.
- `true` only confirms state at the **moment of the check**. The connection can still die immediately afterward: this is a *time-of-check/time-of-use race*.
- Running `isValid()` continuously before **every SQL statement** increases round trips, adds DBMS load, and does not eliminate the race. Normally, let the pool manage checks at allocation time or while idle.

When you want an explicit probe, choose a positive and short timeout matching the application's SLO; do not default to `0` across all environments.

## 4. Java Example: Checking a Connection Obtained From `DataSource`

The following class uses only standard JDBC APIs. It is suitable for controlled periodic checks or diagnostic tools in test environments; it should not be called on every HTTP request just to evaluate overall application health.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;

public final class ConnectionHealthProbe {
    private ConnectionHealthProbe() {}

    public record ProbeResult(
        boolean healthy, String description, String sqlState
    ) {}

    public static ProbeResult check(DataSource source, int timeoutSeconds) {
        Objects.requireNonNull(source, "source");
        if (timeoutSeconds <= 0) {
            throw new IllegalArgumentException("timeoutSeconds must be > 0");
        }

        try (Connection connection = source.getConnection()) {
            if (connection.isClosed()) {
                return new ProbeResult(false, "Handle already closed", null);
            }

            if (!connection.isValid(timeoutSeconds)) {
                return new ProbeResult(false, "Driver reported invalid connection",
                    null);
            }

            return new ProbeResult(true, "Validation succeeded", null);
        } catch (SQLFeatureNotSupportedException unsupported) {
            return new ProbeResult(false,
                "Driver does not support the chosen validation check",
                unsupported.getSQLState());
        } catch (SQLException failure) {
            return new ProbeResult(false,
                "Failed to borrow or validate connection",
                failure.getSQLState());
        }
    }
}
```

Usage when the application has configured `DataSource`:

```java
ConnectionHealthProbe.ProbeResult status =
    ConnectionHealthProbe.check(dataSource, 2);

System.out.println("Healthy=" + status.healthy());
System.out.println("Detail=" + status.description());
System.out.println("SQLState=" + status.sqlState());
```

This function distinguishes **validation succeeded** from **unable to confirm health**. Returning `false` is not enough to prove the entire DBMS is down: it could be a single broken connection, an exhausted pool, a rejected DBMS user, or connection acquisition exceeding the deadline.

**Important limitation:** `try-with-resources` always calls `close()` to return the handle to the pool. However, if `isValid()` returns `false` and the pool does not automatically recognize that status, `close()` alone **does not guarantee** the physical connection is evicted. To clean up the pool, you must rely on invalidation mechanisms or pool-specific APIs; section 7 outlines this boundary.

## 5. Query Validation and Timeout Types Not to Confuse

If a driver does not support `isValid()` or the system mandates a custom health query, a pool may provide a **connection test query** setting. For instance, in some DBMSs, a non-mutating statement like `SELECT 1` may be appropriate:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static boolean validateWithQuery(Connection connection, int seconds)
        throws SQLException {
    try (Statement statement = connection.createStatement()) {
        statement.setQueryTimeout(seconds);

        try (ResultSet rows = statement.executeQuery("SELECT 1")) {
            return rows.next() && rows.getInt(1) == 1;
        }
    }
}
```

This is a **driver/DBMS-dependent fallback**, not safe replacement code for every system. Some DBMSs require different syntax (e.g., `SELECT 1 FROM DUAL` in older Oracle versions); `Statement.setQueryTimeout()` may be unsupported; and query timeout is not an absolute cap for every network state. If time-bounding capability is missing, **do not silently run a query that could hang indefinitely** when operational policy requires validation to be bounded by a deadline.

| Timeout | Unit/Target | Scope |
| --- | --- | --- |
| Pool **connection borrow** timeout | Usually milliseconds, configured per pool library. | Limits waiting for a free handle; expiring **does not prove** all connections are dead. |
| `Connection.isValid(seconds)` | Seconds. | Asks the driver to complete validation within the deadline. |
| `Statement.setQueryTimeout(seconds)` | Seconds. | Limits statement execution per driver; may throw `SQLTimeoutException`. |
| `Connection.setNetworkTimeout(executor, milliseconds)` | Milliseconds. | Limits network operations per JDBC when supported by driver; may invalidate the connection. |
| Socket timeout and server-side timeout | Depends on DBMS/driver. | Network interaction and server execution; errors may appear as various `SQLException` subclasses. |

**Do not use a validation query with side effects.** SQL used to test connections must not modify data, invoke business stored procedures, or hold long locks; it must be lightweight enough not to turn the monitoring mechanism into a cause of DBMS overload.

## 6. Where to Place Validation in the Pool Lifecycle?

A mature pool can automatically check connections at different points:

| Timing | Objective | Trade-off |
| --- | --- | --- |
| When creating physical connection | Only put successfully initialized connections into the pool. | Lengthens initial connection opening time. |
| **On borrow** | Avoid handing out a connection that broke while idle. | Can increase latency and round trips if verifying every borrow. |
| While idle | Detect and discard dead connections before a request arrives. | Uses some background resources; cannot prevent failures arising after validation. |
| Periodic keepalive for idle connections | Prevent some network devices from closing sessions after prolonged inactivity. | Has overhead and may not beat every infrastructure idle timeout policy. |
| On return to pool | Check/restore state, possibly evict if dirty. | Incurs check or rollback/reset cost. |
| When SQL reports a fatal error | Detect that an active connection has broken. | Requires accurate error classification; cannot treat every `SQLException` as fatal. |

**Do not write your own background check loop** on the same `Connection` currently used by a business transaction. A JDBC connection should not be operated on concurrently by multiple threads unless the driver explicitly contracts support. Pool validation must respect borrow/return state and not interfere with running transactions.

## 7. Evicting Broken Connections: Pool and Application Responsibilities

In practice, **classifying errors to decide eviction** usually belongs to the pool based on driver, SQLState, vendor error codes, and validation results. The application is responsible for not keeping broken connections, propagating errors properly, and **closing handles**. The two operations are related but distinct:

1. **Logical close:** calling `connection.close()` to return the handle to the pool. Does not mean the physical connection is destroyed.
2. **Physical discard/evict:** the pool closes the failed physical connection and does not hand it out to another request; API names and execution depend on the pool.

There is no universal `DataSource.evictConnection()` method in JDBC. Some pools provide an evict/invalidate API or an exception override classifier. Many pools automatically mark a connection invalid after severe communication errors and discard it when the handle closes. **Verify the contract of the exact pool you use**; do not infer solely from `close()` behavior.

### Illustration With HikariCP (Vendor-Specific Section)

In HikariCP versions providing `HikariDataSource.evictConnection(Connection)`, you can proactively evict a handle once **validation failure is confirmed**. This snippet is **HikariCP-specific**, not standard JDBC code:

```java
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLNonTransientConnectionException;

public final class HikariValidationExample {
    private HikariValidationExample() {}

    public static void validateAndEvictIfBad(HikariDataSource pool)
            throws SQLException {
        try (Connection connection = pool.getConnection()) {
            boolean valid;
            try {
                valid = connection.isValid(2);
            } catch (SQLFeatureNotSupportedException unsupported) {
                // Missing validation feature does not mean the
                // physical connection is dead: do not evict blindly.
                throw unsupported;
            } catch (SQLException validationFailure) {
                // Only apply at an active validation boundary.
                pool.evictConnection(connection);
                throw validationFailure;
            }

            if (!valid) {
                pool.evictConnection(connection);
                throw new SQLNonTransientConnectionException(
                    "Pool connection failed health check", "08006");
            }
        }
    }
}
```

Prerequisite: the module containing this code must have the HikariCP dependency and a version providing the corresponding API. `evictConnection` is **a request telling the pool to evict the connection**, while `try-with-resources` still closes the logical handle to prevent leaks. In ordinary applications, you should **let HikariCP verify and evict connections automatically** according to configured policy rather than running this check before every SQL statement. The example only illustrates the handling path when the application genuinely needs to proactively evict a handle determined to be invalid.

Do not call evict for every business `SQLException`. For example, an `INSERT` violating a unique constraint does not break the physical connection; evicting after every constraint error causes the pool to continuously recreate connections and adds DBMS load.

### Do Not Abuse `Connection.abort(Executor)`

JDBC has `Connection.abort(Executor)` to request terminating a connection. However, this API **is not a universal replacement for pool eviction**, may be unsupported by the driver, requires an appropriate `Executor`, and can interact unexpectedly with pool proxies. Use it only when recovery procedures are clearly defined and supported by the pool/driver vendor; do not call it arbitrarily to fix every SQL timeout.

## 8. Classifying `SQLException`: Which Ones Are Connection Errors?

Not every SQL error is a connection health error. A practical classification table:

| Signal | Example | How to Interpret |
| --- | --- | --- |
| SQLState **class `08`** | `08006` or connection broken status per driver. | Strong signal of a connection problem; let the pool/driver decide eviction. |
| `SQLNonTransientConnectionException` | Connection cannot recover in the same state. | Do not continue using the handle; a new connection is needed. |
| `SQLTransientConnectionException` | Connection-related failure that may be transient, sometimes during pool allocation. | Distinguish **borrow** failures from already broken physical connections. |
| `SQLRecoverableException` | May require recovery by closing and creating a new connection. | Do not retry on the same handle when state is unsafe. |
| SQLState **class `23`** | Primary key duplicate / FK violation. | Data/constraint error; **do not automatically** conclude the connection is broken. |
| SQLState **class `40`** | Transaction rolled back due to deadlock/serialization. | Needs transaction handling or safe retry; do not assume connection is broken. |
| `SQLTimeoutException` | Query exceeded deadline. | A timeout does not necessarily mean a dead connection; state depends on driver/DBMS. |
| DBMS-specific SQLState | Query canceled, connection terminated by server. | Consult driver documentation and vendor error codes. |

Example of a **hint** helper detecting connection-related errors in a `SQLException` chain:

```java
import java.sql.SQLException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLRecoverableException;
import java.sql.SQLTransientConnectionException;

public final class JdbcFailureHints {
    private JdbcFailureHints() {}

    public static boolean mayBeConnectionFailure(SQLException root) {
        for (SQLException current = root;
             current != null;
             current = current.getNextException()) {

            String state = current.getSQLState();
            if (state != null && state.startsWith("08")) {
                return true;
            }
            if (current instanceof SQLNonTransientConnectionException
                    || current instanceof SQLTransientConnectionException
                    || current instanceof SQLRecoverableException) {
                return true;
            }
        }
        return false;
    }
}
```

This is only a **diagnostic hint**, **not** a complete eviction algorithm. A pool may have its own exception evaluator using additional vendor error codes and physical state. The function above can also see `SQLTransientConnectionException` when pool allocation capacity is exhausted, even though there is no borrowed physical connection to evict. Do not automatically call `abort()` or an eviction API merely because the function returns `true`.

**Safe logging:** record the `SQLException` type, `getSQLState()`, `getErrorCode()`, execution path (borrow/validate/execute/commit), and pool/driver name; avoid logging passwords, connection URLs containing secrets, or full sensitive SQL parameters.

## 9. Transactions Running on a Broken Connection

A network error mid-transaction can leave the application **unsure** how far the DBMS progressed. For instance:

1. The service calls `connection.setAutoCommit(false)`.
2. `PreparedStatement.executeUpdate()` finishes once, but the response does not reach Java.
3. The network drops or the connection is terminated.
4. The service receives `SQLException`. Calling `rollback()` on that handle may continue to fail.

**Do not assert that rollback succeeded merely because `rollback()` was called.** For uncommitted transactions, the DBMS typically rolls back when the session dies, though observable state still depends on when the failure occurred. In particular, if connectivity is lost while `commit()` is in progress, the outcome **may be indeterminate from the client side**: the commit might have succeeded even though Java received an error.

A handling pattern when the service owns the entire transaction:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryChangeService {
    private final DataSource dataSource;

    public InventoryChangeService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void decrement(String sku, int amount) throws SQLException {
        if (sku == null || sku.isBlank() || amount <= 0) {
            throw new IllegalArgumentException("Invalid input data");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                String sql =
                    "UPDATE inventory " +
                    "SET quantity = quantity - ? " +
                    "WHERE sku = ? AND quantity >= ?";

                try (PreparedStatement ps =
                        connection.prepareStatement(sql)) {
                    ps.setInt(1, amount);
                    ps.setString(2, sku);
                    ps.setInt(3, amount);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "SKU not found or insufficient inventory");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                // Do not swallow error: caller/pool needs to see the failure.
                throw failure;
            }
        }
    }
}
```

The example illustrates **preserving the original error and not hiding rollback errors**. `Connection.close()` is ultimately still called by `try-with-resources`, even when rollback fails. If the physical connection is genuinely broken, the pool must identify and discard it before the next borrow; the code snippet does not automatically replace the pool's mechanism.

This example does not automatically retry `UPDATE` because an **indeterminate commit** error could occur. For business flows like payments, stock receipts, or order creation, retrying requires an **idempotency key**, business locking, and the ability to reconcile recorded DBMS state via a **new** connection. Closing the connection is mandatory, but not enough to replace idempotent design.

## 10. Configuring and Monitoring a Pool in Practice

The following configuration names are **HikariCP** examples (not standard JDBC `DataSource` properties):

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(System.getenv("APP_JDBC_URL"));
config.setUsername(System.getenv("APP_DB_USER"));
config.setPassword(System.getenv("APP_DB_PASSWORD"));

config.setMaximumPoolSize(10);
config.setMinimumIdle(2);
config.setConnectionTimeout(3_000);  // ms: max borrow wait.
config.setValidationTimeout(1_000);  // ms: max validation wait.
config.setIdleTimeout(600_000);      // ms: manage excess idle connections.
config.setMaxLifetime(1_500_000);    // ms: connection age limit.
config.setKeepaliveTime(120_000);    // ms: probe idle connections.

try (HikariDataSource pool = new HikariDataSource(config)) {
    ConnectionHealthProbe.ProbeResult probe =
        ConnectionHealthProbe.check(pool, 2);
    System.out.println(probe);
}
```

This is an **illustrative configuration**, not universally optimal numbers. Properties have version-specific behavior, constraints, and defaults in HikariCP; check the deployed version. Choose `maxLifetime` aligned with DBMS/network limits, typically shorter than external session-close limits; choose `keepaliveTime` based on idle time and verification cost rather than a single fixed formula.

Points to distinguish:

- `connectionTimeout` is the deadline **waiting for a handle from the pool**, not `Statement.setQueryTimeout()`.
- `validationTimeout` bounds the work of **verifying a connection**, not the deadline of the entire request.
- `maxLifetime` rotates old connections per policy; it is not proof that a newer connection is guaranteed healthy at all times.
- `idleTimeout`/`keepaliveTime` affect **idle** connections; do not assume the pool will kill a connection currently running a transaction simply because it has been borrowed for a long time.
- Maximum connection settings cannot arbitrarily exceed DBMS limits; total pools across multiple instances must be summed together.

**Metrics and alerts to monitor:** active connections, idle connections, pending threads/requests waiting on the pool, connection-acquisition timeouts, borrow wait time, failed validations, evicted connections, newly created physical connections, errors by SQLState, and reconnect frequency. Metric sources may be the pool, JMX, Micrometer, or the corresponding monitoring system; exact metric names depend on version and configuration.

A single successful `ConnectionHealthProbe.check()` does not prove the database is ready to handle **all** workloads. Health endpoints should have timeouts, reasonable frequency, and distinguish **liveness** (process is alive) from **readiness** (application is fit to receive traffic). When the DBMS is overloaded, overly frequent probes can make the situation worse.

## 11. Testing Dead Connection Scenarios and Eviction Behavior

Test against a **real DBMS/driver/pool** in an isolated environment, because mocking `Connection.isValid()` is not enough to prove the pool discards physical connections properly.

| Scenario | What to Verify |
| --- | --- |
| Borrow healthy connection | Validation succeeds, small query works, and handle returns to pool. |
| DBMS closes an idle connection | Pool does not keep reissuing the physical handle identified as broken; may create a new connection. |
| DBMS restarts | Pool detects old broken connections, gradually evicts them, and recovers per DBMS availability. |
| `isValid()` returns `false` | Connection is not used for CRUD; verify pool actually discards it. |
| Validation throws `SQLException` | Error is logged, handle closes, not mistaken for a failed business SQL statement. |
| Driver does not support one validation type | Choose a compatible mechanism or reject configuration, avoiding unbounded probe retries. |
| SQL violates constraint (SQLState `23`) | Transaction handles error properly; pool does not mass-evict healthy connections. |
| Query timeout or deadlock | Classify transaction/statement first; do not assume the physical connection is definitely dead. |
| Connection lost during `executeUpdate()` | Do not reuse broken handle; verify data via a new connection before retrying. |
| Connection lost at `commit()` | Application handles indeterminate outcome and idempotency; does not record definite rollback. |
| Pool exhaustion | Requests wait then time out, pending metrics rise, errors are not misattributed to broken physical connections. |
| Double close or forgotten close | `try-with-resources` is used consistently; monitor leaks rather than growing pool indefinitely. |

To simulate failures, block or close sessions on a **test database**, temporarily sever networking in a container environment, or restart the DBMS; never intentionally induce incidents in production. When verifying that a **new physical connection** was created, use the DBMS session ID (if available) and pool metrics rather than inferring solely from `System.identityHashCode()` of a JDBC proxy.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `isClosed() == false` as a healthy connection. | Misses severed sockets. | Use real validation and appropriate pool mechanisms. |
| Validating with a heavy SQL query. | Increases DBMS load, causes locks and latency. | Choose a lightweight, read-only health query with timeout. |
| Calling `isValid()` before every SQL statement. | Adds round trips while still leaving a post-check race. | Let the pool control validation at necessary points. |
| Believing `close()` always destroys broken physical connections. | Invalid connections may be reused. | Verify the pool's eviction/fatal-exception classifier. |
| Evicting on every `SQLException`. | Connection churn after constraint/SQL errors unrelated to network. | Classify errors by SQLState/driver and transaction state. |
| Using one timeout for borrow, validation, query, and network. | SLOs cannot be controlled; timeouts trigger in wrong places. | Design separate limits and measure them. |
| Retrying writes immediately on old connection after network error. | May double-write or continue on a broken transaction. | Close handle, reconcile state, and perform idempotent retry via a new connection. |
| Swallowing rollback errors and reporting guaranteed rollback. | Loses information about indeterminate outcomes. | Preserve original error, attach rollback error via `addSuppressed()`. |
| Setting keepalive too frequently. | Increases unnecessary traffic and DBMS connections. | Tune according to infrastructure limits and metrics. |
| Sharing one `Connection` handle across multiple threads. | Session/transaction state races. | Each unit of work borrows and returns a handle in its own scope. |

## 13. Recommended Application Workflow

1. **Use a clearly configured pooled `DataSource`**: bound connection count, borrow deadline, validation, lifetime, and idle time.
2. **Let the pool manage health checks** at appropriate times. Prefer `Connection.isValid()` when supported by the driver/pool; use a minimal SQL validation query only with good reason.
3. **Borrow/close in proper scope** via `try-with-resources`; do not hold handles for other requests or share freely across threads.
4. **Do not hide serious `SQLException`s**; log error type, SQLState, and vendor code so the pool/application can diagnose issues.
5. **Distinguish connection errors from business errors**: SQLState `08` and connection exceptions are different signals from constraint errors `23` or deadlocks `40`.
6. **Evict physical connections when confirmed broken** using the pool's mechanism; do not assume standard JDBC `DataSource` has a universal evict API.
7. **Preserve transaction outcomes**: roll back when appropriate, record rollback errors, handle indeterminate commits via idempotency/reconciliation on a new connection.
8. **Verify with light chaos testing and metrics** before deployment; re-verify when changing drivers, DBMS, firewalls, or pool configuration.

## 14. Key Takeaways

In a JDBC connection pool, **an unclosed handle does not mean a physical connection is still healthy**. `Connection.isValid(timeout)` is a useful standard check, while `isClosed()` only reports the recorded closed state. A pool should validate connections at appropriate points, classify communication errors, and **evict unusable connections** before reissuing them to business logic. The application must still close handles, manage transactions, avoid evicting after every SQL error, and never blindly retry writes when commit status is uncertain. Exact validation, eviction, and keepalive behavior depends on the pool, driver, and DBMS; verify through integration tests and real operational metrics.
