# Handling hung or unusable connections

> **Chapter:** Timeouts and Cancellation  
> **Context:** Java applications using **JDBC** with drivers, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` to run CRUD, transactions, batching, and error handling against a relational database.

One request is executing an `UPDATE` when the database stops responding. The Java thread keeps waiting inside `executeUpdate()`. Another request sent `COMMIT` but lost connectivity before receiving a response. A third request borrows a connection from the pool, yet the physical socket was severed by a firewall while idle. All three involve **a hung or unusable connection**, yet handling them is not the same.

The goal is to **stop waiting in a controlled way, avoid reusing suspect connections, preserve the original error, and never blindly retry data writes**. This lesson distinguishes connection acquisition timeout, statement execution timeout, network timeout, and cancellation; then builds defensive JDBC patterns, recovery flows, and realistic fault testing.

**Principle:** timeouts and `cancel()` are **bounding signals or stop requests**, not proof that the database definitely did not execute SQL or that the transaction certainly rolled back.

## 1. Classify the problem before handling it

| Scenario | Failure stage | Symptoms | Priority action |
|---|---|---|---|
| Pool out of free connections | `DataSource.getConnection()` | Request waits to borrow, may hit acquisition timeout | Inspect active/idle/pending, leaks, long transactions; do not call `Statement.cancel()` since no statement exists |
| DBMS unreachable | Socket open, TLS, authentication | `getConnection()` throws `SQLException` | Check driver, URL, connect/login timeout, network, and DB availability |
| Query locked/slow | `Statement.execute...()` or `ResultSet.next()` | Thread waiting on SQL/reading results | Apply appropriate query/server deadline, inspect lock waits and query plan |
| Silent network or broken socket | During statement, fetch, rollback, or commit | May block for long time, receive I/O or SQLState class `08` error | Bound network timeout if driver supports it; treat connection as suspect, close/evict |
| Query requested to cancel | `Statement.cancel()`, query timeout | Driver reports cancel or timeout error, or sometimes another result | Do not assume SQL did not run; end transaction per DBMS rules |
| `commit()` response lost | Commit boundary | `SQLException` yet server may have committed | Reconcile via request ID/idempotency key before retrying |
| Cleanup also hangs/fails | `rollback()`, `close()`, state reset | Secondary exception or abnormal connection hold time | Preserve primary error, notify pool/observability, never reuse uncertain handle |

Failure modes are not mutually exclusive: a slow query can hit query timeout, after which the driver tries to cancel, and the cancel itself hangs because the network dropped.

### Request path and where limits apply

```mermaid
flowchart TD
  A["Request starts"] --> B["Wait on DataSource.getConnection()"]
  B --> C["Connection borrowed"]
  C --> D["PreparedStatement.execute / ResultSet.next"]
  D --> E["Commit or rollback"]
  E --> F["Connection.close() / return to pool"]
  B -.-> G["Acquisition / login / connect timeout"]
  D -.-> H["Query timeout / server limit / cancel"]
  C -.-> I["Network timeout: DB response I/O"]
  D -.-> I
  E -.-> I
  F -.-> J["Pool cleanup / validation / eviction"]
```

Do not configure a single timeout and assume the **entire** request now has a deadline. Each limit applies to one stage and usually has different precision and support conditions.

## 2. Timeout APIs in JDBC: scope and units

| API / configuration | Unit | Primary scope | Limitations |
|---|---|---|---|
| `DataSource.setLoginTimeout(int seconds)` | Seconds | Time attempting to establish a connection per DataSource contract | Implementation may not fully support it; **not** a general pool wait timeout |
| `DriverManager.setLoginTimeout(int seconds)` | Seconds | Login time when using `DriverManager` | Managed at DriverManager scope, does not replace pool timeouts |
| Driver parameters such as connect/socket timeout | Driver-dependent | Socket open, network read/write | **Names and units are not standardized** across PostgreSQL, MySQL, SQL Server… |
| Pool acquisition timeout | Usually milliseconds, library-dependent | Waiting for an idle connection from the pool | Does not bound query time after borrowing |
| `Statement.setQueryTimeout(int seconds)` | Seconds | Limit waiting for statement execution per driver support | Does not guarantee an absolute deadline; `0` means no limit via this API |
| `Connection.setNetworkTimeout(Executor, int milliseconds)` | Milliseconds | Limit waiting for database responses in network operations per driver | Not acquisition/query timeout; may be unsupported |
| `Connection.isValid(int timeoutSeconds)` | Seconds | Attempts to verify connection is still usable | A **point-in-time** check, does not eliminate race conditions |
| `Statement.cancel()` | No time parameter | Requests canceling running statement if driver/DBMS supports | No promise of immediate stop |
| `Connection.abort(Executor)` | Takes no timeout | Requests terminating connection via executor | May be unsupported; must coordinate with pool, not a safe rollback command |

Important note: `setQueryTimeout(2)` takes **2 seconds**, whereas `setNetworkTimeout(executor, 2_000)` takes **2,000 milliseconds**. Confusing units can turn an intended few-second limit into something far too long or far too short.

### Example reading JDBC values

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("SELECT id FROM products")) {

    statement.setQueryTimeout(5); // Seconds.
    System.out.println(statement.getQueryTimeout());

    System.out.println("Network timeout (ms): "
        + connection.getNetworkTimeout());
}
```

These APIs report **the configuration/contract visible to Java**, not proof that the driver enforces them to the exact millisecond. Verify behavior against the real driver and database.

## 3. A hung connection differs from a closed connection

Several methods are commonly misused to judge whether a "connection is alive":

- `connection.isClosed()` tells whether the connection was closed in terms of the handle/JDBC driver state. **`false` does not prove the socket or DB session is still alive**.
- `connection.isValid(timeoutSeconds)` asks the driver to validate the connection; `false` indicates the connection is invalid at the time of check. The check can still throw `SQLException` and does not prevent a failure right afterward.
- `connection.getAutoCommit()`, `connection.getMetaData()`, and `connection.createStatement()` are not universal safe health checks; some calls perform I/O or may fail.
- `SQLException.getSQLState()` can help spot connection-related errors, though SQLState can be `null` or vary by DBMS/driver.

### Example check before using a connection

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

static void checkConnection(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        if (connection.isClosed()) {
            throw new SQLException("Connection handle is closed");
        }

        // 2 seconds per JDBC. Check does not guarantee
        // the next SQL query will not lose connectivity.
        if (!connection.isValid(2)) {
            throw new SQLException("Connection failed validation", "08006");
        }

        // Query may still fail right after isValid().
    }
}
```

`"08006"` here is deliberately chosen by the example as a connection failure code; **it is not a code every driver is required to return** when validation fails.

With a pool, health checks generally belong at the **pool layer** (on borrow, validation, eviction, and idle checks) rather than having every DAO run `isValid()` before each SQL statement. Checking too often adds round-trips, does not eliminate check-then-use failures, and can increase connection hold times.

**Do not call `isValid()` concurrently while another statement is executing on the same connection.** A JDBC connection carrying a transaction must not be arbitrarily shared across threads.

## 4. Using `setQueryTimeout()` for slow statements

A common JDBC pattern:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

String sql = """
    SELECT id, total_amount
    FROM orders
    WHERE customer_id = ?
    ORDER BY id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);
    statement.setQueryTimeout(5); // Seconds.

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            long orderId = rows.getLong("id");
            // Read data for business processing.
        }
    }
}
```

`setQueryTimeout()` is a **request to the JDBC driver for a time limit**. When exceeded, the driver typically throws `SQLTimeoutException` or an appropriate `SQLException`. However, expiration timing, server-side cancellation, fetch impact, network protocol, and transaction state **depend on the driver/DBMS**.

Do not conclude that a canceled query **updated zero rows**. For example, an `UPDATE` might have modified rows inside the transaction before hitting timeout/cancel, or the server completed execution while the client missed the response. In manual transactions, decide rollback and inspect the connection based on actual status.

### Do not use query timeout to "fix" every slow query

If a query is waiting long on locks, inspect locks, transaction ordering, deadlocks, and isolation levels. If SQL scans too many rows, optimize indexes, filters, execution plans, or pagination. `setQueryTimeout()` only limits part of the blast radius during incidents; it **does not make SQL run faster**.

When a query reads millions of rows, time spent in `ResultSet.next()`, network transfer, data mapping, and writing files/HTTP can be substantial. Do not assume query timeout always covers all Java processing time after the database has begun returning results.

## 5. `Statement.cancel()`: a cancel request, not rollback

JDBC permits calling `Statement.cancel()` when both the driver and DBMS support canceling an executing SQL statement.

```java
// Coordinator on another thread holding the statement reference.
// Illustrates only the cancel call, not a complete program.
void requestCancellation(PreparedStatement inFlight) {
    try {
        inFlight.cancel();
    } catch (SQLFeatureNotSupportedException unsupported) {
        // Driver does not support the cancel API.
    } catch (SQLException cancellationFailure) {
        // Record cancel failure: unknown whether query stopped.
    }
}
```

Import `java.sql.PreparedStatement`, `java.sql.SQLException`, and `java.sql.SQLFeatureNotSupportedException` as in real Java code.

Coordination must manage statement lifecycle carefully:

1. The executing thread registers **the currently running statement** with the request coordinator.
2. When time expires or the user requests cancellation, the coordinator calls `cancel()` on that statement (if possible).
3. The running thread receives the exception/result from the driver and **handles its own transaction and closes its resources**.
4. Upon completion, clear the statement reference so a stale cancel request cannot hit a new request's statement.

`cancel()` can be called from a separate coordinator thread, but do not therefore treat the whole `Connection` as thread-safe for concurrent queries. **There is no standard guarantee that `cancel()` will free the blocked thread immediately.** A driver may need to send cancel over a secondary connection, wait for server reply, or lack cancel support in certain phases.

### Three operations to keep distinct

| Operation | Goal | What must NOT be inferred |
|---|---|---|
| `statement.cancel()` | Request stopping one statement | Does not promise the transaction rolled back |
| `connection.rollback()` | Request undoing uncommitted transaction | May fail or hang if connection is already broken |
| `connection.abort(executor)` | Request terminating connection | Not a business commit/rollback; does not prove DB did not commit |

**`Future.cancel(true)` only sends an interrupt signal to the thread running the Java task.** JDBC drivers are not required to treat interruption as a guaranteed SQL cancellation mechanism. Do not build a "1-second timeout" relying solely on `Future.get(timeout)` and `future.cancel(true)` while assuming the SQL stopped on the database.

## 6. `Connection.setNetworkTimeout()`: bounding network response waits

`Connection.setNetworkTimeout(Executor, int)` was added in JDBC 4.1 to control the maximum wait for operations involving database responses per the driver contract. When the network timeout expires, the connection is usually considered unusable and the driver must handle state accordingly; **do not keep running SQL on a connection that hit a network timeout**.

Example configured at the **infrastructure boundary**, before running a transaction:

```java
import java.sql.Connection;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLException;
import java.util.concurrent.Executor;
import javax.sql.DataSource;

// Executor managed across the application lifecycle, not created
// and abandoned per request.
void configureNetworkTimeout(
        DataSource dataSource,
        Executor timeoutExecutor
) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        try {
            connection.setNetworkTimeout(timeoutExecutor, 8_000);
            System.out.println(
                "Configured network timeout: "
                + connection.getNetworkTimeout() + " ms"
            );
        } catch (SQLFeatureNotSupportedException unsupported) {
            // Driver unsupported: use driver's connect/socket
            // timeout properties and appropriate pool policy.
        }
    }
}
```

**Note the scope:** this example only configures *the borrowed connection*, then closes/returns it. It **does not configure the entire pool** and does not guarantee subsequently borrowed connections inherit the value. In a real application, configure timeouts at bootstrap/pool level or on **each borrowed connection by convention**.

Not every driver supports this API. `Executor` is the component the driver uses for timeout/abort actions per contract; manage its lifecycle and avoid passing an already-shut-down executor. With pooled connections, some pools configure or reset network timeout themselves; changing it arbitrarily inside a DAO can diverge from shared policy. **Prefer configuration mechanisms supported by your pool and driver**, verified through testing.

### Network timeout vs query timeout

- **Query timeout:** SQL execution limit controlled by `Statement`/driver.
- **Network timeout:** wait limit for database responses at the connection/driver level.
- **Driver socket timeout:** driver-defined parameter, sometimes directly affecting read timeout.
- **HTTP request deadline:** overall use-case bound outside JDBC; coordinate the above layers and cleanup.

For instance, a query runs for 30 seconds while the driver/server exchanges data or responses at different stages; network timeout **does not necessarily equal total query time**. Conversely, a query that finished on the DB whose response was lost can cause a network error and leave an uncertain result state.

## 7. `Connection.abort(Executor)` and unrecoverable connections

When a connection has genuinely lost usability, some implementations support `Connection.abort(Executor)` to request terminating the connection and releasing resources through an executor:

```java
import java.sql.Connection;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLException;
import java.util.concurrent.Executor;

static void abortBrokenConnection(
        Connection broken,
        Executor abortExecutor
) {
    try {
        broken.abort(abortExecutor);
    } catch (SQLFeatureNotSupportedException unsupported) {
        // Unsupported: delegate to pool close/evict logic.
    } catch (SQLException abortFailure) {
        // Save abort failure for diagnostics; do not treat connection as safe.
    }
}
```

**Do not mechanically call `abort()` on every timeout.** Some timeouts only cancel a single statement while the connection remains usable **once the transaction is handled properly**. Conversely, when transport/socket fails or the driver confirms the connection is no longer usable, do not try to borrow or use the same handle further.

Limitations to know:

- `abort()` is not a business rollback and does not resolve an uncertain commit outcome.
- Specific behavior of `abort()` on a **pooled** logical connection depends on the implementation. If the pool has its own eviction/invalidation mechanism, use the pool's built-in policy rather than forcefully destroying physical connections from a DAO.
- `abort()` does not allow placing the old connection into a new transaction. Once aborted, treat the handle as unusable.
- Termination via `Executor` may be asynchronous; the call returning does not imply the database has finished everything.
- If the driver does not support `abort()` or the executor is shut down, have proper error handling and cleanup paths; do not ignore a suspect state just because abort failed.

If the objective is interrupting a hung request, the safe division of responsibility is usually: **the request/transaction owner** handles errors and closes its resources, while **infrastructure/pool** decides how to remove unusable physical connections. Never arbitrarily share a connection holding an active transaction with a "watchdog thread" running concurrent SQL checks.

## 8. Identifying connection errors via `SQLException`

`SQLException` provides several classification details:

```java
SQLException failure = ...;
String state = failure.getSQLState();
int vendorCode = failure.getErrorCode();
Throwable cause = failure.getCause();

for (SQLException next = failure.getNextException();
     next != null;
     next = next.getNextException()) {
    // Record linked details provided by the driver.
}
```

This is an **illustrative snippet**, not standalone runnable code because `failure` must be a real exception.

Helpful subclasses:

| Exception type | Suggested meaning | Notes |
|---|---|---|
| `SQLTimeoutException` | JDBC operation time limit expired | Connection is not necessarily broken; SQL/transaction state still needs checking |
| `SQLTransientConnectionException` | Connection error classified as transient by JDBC | May retry **on a fresh connection** per policy; never auto-retry non-idempotent writes |
| `SQLNonTransientConnectionException` | Connection error not expected to disappear on immediate retry | Inspect config, permissions, network, DB outage |
| `SQLRecoverableException` | May require recovering external state and acquiring a new connection | Do not continue using the old handle |
| `SQLException` with SQLState class `08` | Usually indicates connection errors | Drivers may return `null` SQLState or custom codes; **not the sole criterion** |
| `SQLException` class `40` | Usually indicates rollback/serialization/deadlock | Whole transaction may need retry; consider DBMS and isolation level |

Log **SQLState, vendor code, cause, next exceptions, and suppressed exceptions** with bounded sizes, along with request/trace ID. Do not match strings on `getMessage()` like `"connection reset"` to deduce state, because messages are not a stable error-classification contract.

### Helper classifying by reliable signals with caveats

```java
import java.sql.SQLException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLRecoverableException;

static boolean signalsBrokenConnection(SQLException failure) {
    for (SQLException current = failure;
         current != null;
         current = current.getNextException()) {

        String state = current.getSQLState();

        if (current instanceof SQLTransientConnectionException
                || current instanceof SQLNonTransientConnectionException
                || current instanceof SQLRecoverableException
                || (state != null && state.startsWith("08"))) {
            return true;
        }
    }

    return false;
}
```

This helper is a **conservative heuristic to flag suspect connections**, not a logical proof that every timeout breaks connections or every broken connection carries class `08`. For production drivers, add confirmed vendor-specific rules, bound abnormal chain traversal, and track pool eviction. Do not treat `false` as proof that reusing the connection after a failure is guaranteed safe.

## 9. JDBC read pattern with query timeout and clear cleanup

Example of a read-only DAO that **does not try to reuse the connection** when a query fails. It uses `DataSource` to borrow a fresh connection, `PreparedStatement` to bind SQL, `setQueryTimeout()`, and `try-with-resources` to release resources:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class ProductLookup {
    private final DataSource dataSource;

    public ProductLookup(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<String> findNames(long categoryId) throws SQLException {
        String sql = """
            SELECT product_name
            FROM products
            WHERE category_id = ?
            ORDER BY product_id
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, categoryId);
            statement.setQueryTimeout(4);

            try (ResultSet result = statement.executeQuery()) {
                List<String> names = new ArrayList<>();

                while (result.next()) {
                    names.add(result.getString("product_name"));
                }
                return names;
            }

        } catch (SQLTimeoutException timeout) {
            // Propagate timeout to service; do not silently
            // return a partial list or repeat query on the old handle.
            throw timeout;
        }
    }
}
```

This is valid Java 17+ assuming `products(product_id, category_id, product_name)` and a configured `DataSource`. It illustrates **timeout/query exception propagation**, not a maximum time guarantee for the entire request. For very large row counts, paginate or stream results rather than collecting an entire `List` on the heap.

Using `try-with-resources` provides a key advantage on errors: if `executeQuery()` fails and `statement.close()`/`connection.close()` also throws, Java keeps the query failure as the **primary exception** and attaches cleanup errors to `getSuppressed()`. If an error occurs **only during close** after a successful operation, the cleanup error becomes the main exception; do not misattribute it as an SQL failure.

## 10. Failed transaction: roll back if possible, do not continue on a suspect connection

A write workflow spanning multiple DAOs on the same connection needs **one transaction owner**. The service begins with `setAutoCommit(false)`, invokes SQL, and commits on completion; when an exception occurs, it attempts rollback if the connection can still perform I/O.

The illustrative example assumes `DataSource` provides clean connections with `autoCommit=true` and both DAOs operate on **the same connection**:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class InventoryReservationService {
    private final DataSource dataSource;

    public InventoryReservationService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void reserve(long orderId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected an idle auto-commit connection");
            }

            connection.setAutoCommit(false);
            boolean ended = false;
            Throwable primaryFailure = null;

            try {
                try (var debit = connection.prepareStatement("""
                        UPDATE products
                        SET stock = stock - ?
                        WHERE product_id = ? AND stock >= ?
                        """)) {
                    debit.setInt(1, quantity);
                    debit.setLong(2, productId);
                    debit.setInt(3, quantity);
                    debit.setQueryTimeout(5);

                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Product missing or insufficient stock"
                        );
                    }
                }

                try (var audit = connection.prepareStatement("""
                        INSERT INTO stock_reservations (
                            order_id, product_id, quantity
                        ) VALUES (?, ?, ?)
                        """)) {
                    audit.setLong(1, orderId);
                    audit.setLong(2, productId);
                    audit.setInt(3, quantity);
                    audit.setQueryTimeout(5);

                    if (audit.executeUpdate() != 1) {
                        throw new SQLException("Could not record reservation");
                    }
                }

                connection.commit();
                ended = true;

            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;

                // Do not assume rollback surely succeeds when
                // connection is broken. Need network timeout/infra policy.
                try {
                    connection.rollback();
                    ended = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Enabling auto-commit inside an open transaction can COMMIT!
                if (ended) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }
}
```

The example assumes schema tables `products(product_id, stock)` and `stock_reservations(order_id, product_id, quantity)`. Columns, `CHECK` constraints, foreign keys, and unique keys must be properly defined in real deployments.

**Deliberate boundaries of this pattern:**

- When `connection.rollback()` succeeds per JDBC, the service can consider the rollback confirmed at the driver level; if rollback fails or hangs, **do not conclude all changes were undone**.
- If a network error occurs **right at `commit()`**, even if a subsequent rollback throws no error, the prior commit outcome may still be **uncertain** from the client's perspective.
- When a connection is truly unusable, `rollback()` or `close()` can also block. Configure driver/network-layer timeouts, cancellation management, and pool invalidation instead of relying solely on `finally`.
- If rollback fails, `ended` stays `false`, so the code **does not re-enable auto-commit** and leaves the connection for pool cleanup via `close()`. The pool must have a policy to discard broken connections; do not reuse the handle in the service.
- If `commit()` succeeded yet restoring `autoCommit` or `close()` failed, the caller may receive an exception even though **data committed**. Require stable request IDs and reconciliation instead of defaulting to write retries.

### Preserving the initial error when cleanup also fails

**Do not write:**

```java
catch (SQLException original) {
    connection.rollback();  // May mask original if it throws.
    throw original;
}
```

**Write instead:**

```java
catch (SQLException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        original.addSuppressed(rollbackFailure);
    }
    throw original;
}
```

When the `try-with-resources` body already threw an exception, any exception from `close()` is attached by Java to `getSuppressed()` per language semantics. Do not log only the final message and lose the SQLState and original root failure.

## 11. When must a connection be considered unusable?

No single indicator applies across all drivers. A defensive policy should separate three levels:

| Level | Signals | Handling approach |
|---|---|---|
| **Statement failed, connection may still be alive** | Query timeout, constraint violation, deadlock; no evidence of transport failure | Finish/roll back transaction per DBMS; continue only if policy and driver confirm allowed |
| **Connection suspect** | SQLState class `08`, transport error, read timeout, pool reports invalid, consecutive I/O failures | Stop using handle, attempt bounded cleanup per policy; do not return to further business SQL flow |
| **Connection closed/aborted/invalidated** | `isClosed()` is true, `abort()`, or pool evicted handle per implementation | Execute no more SQL or new transactions on handle; acquire a fresh handle from `DataSource` |

**`SQLTimeoutException` alone is not enough to assume the connection is "dead".** Some DBMSs require rolling back a failed transaction after canceling a statement (e.g., PostgreSQL may mark the transaction aborted until rollback), whereas another driver may allow continuing in a new transaction. Follow the target DBMS's behavior and your transaction contract.

Do not try to "rescue" a `Connection` suspected of having lost its socket by calling `setAutoCommit(true)`, `createStatement()`, and retrying command after command. Once the physical session is severed, subsequent calls can trigger fresh errors, prolong hangs, and obscure diagnostics.

## 12. What role does the pool play with broken connections?

In typical applications, `DataSource` is backed by a connection pool (e.g., HikariCP). Business code receives a **logical `Connection` handle**; the pool manages physical sessions with the database.

```text
Request A
  |
  v
dataSource.getConnection()
  |
  v
logical handle A -> physical connection #17
  |
  +-- execute SQL: network timeout
  |
  +-- rollback/close (as possible)
  v
pool receives error signal
  |
  +-- validate/evict physical #17 if invalid
  |
  +-- create/borrow another physical connection for request B
```

A good pool needs mechanisms to:

- Validate usability when needed before handing out connections.
- Recognize connection-breaking exceptions by driver or SQLState.
- Evict broken physical connections rather than reusing them.
- Reclaim logical handles and reset auto-commit, isolation, read-only/schema per contract.
- Cap connection count and borrow wait times so requests do not wait forever.
- Expose active/idle/pending counts, acquisition timeouts, connection creation failures, and leaks.

**`connection.close()` on a pooled logical handle usually means returning usage rights to the pool.** If a connection is broken, the pool must avoid re-issuing that physical session. Never cast `Connection` inside a DAO to a vendor implementation class to force-close the socket, as that can corrupt pool tracking state.

### Risk of pool "jamming" when all requests wait together

Suppose max pool size is 10; 10 requests all hold connections inside a hung `executeQuery()`. The 11th request waits on `getConnection()` and hits acquisition timeout. **Pool wait failure is only the symptom**; the root cause may be locks, slow queries, a hung database, or unbounded network errors.

Merely increasing pool size to 30 can cause 30 threads to hang simultaneously, overloading the DB further. Inspect:

1. Pool metrics: active, idle, pending, acquisition latency.
2. Database: active sessions, locks, CPU/I/O, slow queries, idle-in-transaction.
3. Network/driver: socket timeout, TCP reset, read timeout, connection validation failures.
4. Application: request deadlines, connection hold duration, whether connections close on all error branches.

Do not assume "getConnection timeout" means the database is refusing connections; all connections may simply be held by the application.

## 13. Full-request deadline and cancellation coordination

An HTTP API aiming to respond within a set timeframe must allocate a **time budget** across stages: pool wait, SQL execution, result processing, commit/rollback, and response writing. No single standard JDBC API ensures all of these obey an overall deadline.

Illustrative example for a **4-second** business target:

| Stage | Illustrative budget | Limits to coordinate |
|---|---|---|
| Pool wait | 300 ms | Pool library's acquisition timeout |
| Query / lock wait | About 2,500 ms | Query/server timeout, accounting for JDBC second granularity |
| Result transfer/mapping | About 500 ms | Row limits, fetch size, application deadline |
| Commit/rollback/cleanup | About 700 ms buffer | Network timeout, uncertain-state handling |

The table is a **budget design**, not a guarantee that timeouts add up cleanly to 4 seconds. `setQueryTimeout` takes whole seconds and cancellation can lag; connection validation, cleanup, or thread scheduling also add overhead. If latency SLAs are strict, measure empirically, bound concurrency, avoid long DB operations, and define stop/reconciliation policies.

**Do not hold a connection open while waiting on external HTTP calls.** A request expiring at the web layer does not mean the JDBC thread stopped. Without real cancellation/cooperative timeouts, old workers can keep occupying connections and exhaust the pool.

## 14. Error at `commit()`: you may not know whether the database wrote

This is the most dangerous boundary for retries.

```text
Java                         Database
 | -- UPDATE / INSERT -----> |
 | <------- OK ------------- |
 | -- COMMIT --------------> |
 |                COMMIT done|
 | <---- response lost ----X |
 |                           |
Java sees SQLException/timeout
but data MAY have committed.
```

If the caller generates a new `orderId` on each retry, the database may store **two orders** even though the user submitted one request.

Safe workflow for write operations:

1. Generate a **stable request ID/idempotency key** before starting.
2. Persist this ID in a table/unique constraint **within the same transaction** as business changes.
3. On error near commit time, **do not blindly retry immediately on the broken connection**.
4. Acquire a fresh connection from the pool, read by ID, and reconcile stored payload/outcome.
5. If the same request already completed, return the prior outcome. If the ID exists with a different payload, report a conflict.
6. If no outcome is found, account for the prior transaction still running, observed timeout, and visibility/isolation; only retry the whole use case under a bounded policy.

**Not all connection errors happen at commit.** If an error is detected before sending any SQL and you know for sure the transaction never started, consequences differ from failing after the database received an `INSERT`. Systems should record the **operation stage** to know certainty levels and how to reconcile.

### Reads and writes have different retry strategies

| Operation type | When connection fails | Retry conditions |
|---|---|---|
| Idempotent read with no side effects | Usually safe to run a fresh query on another connection | Suitable query, retry/backoff limits, sufficient remaining deadline |
| Write with request ID and unique constraint | Commit status may be unclear | Reconcile by ID first, retry whole transaction if appropriate |
| Write without deduplication key | Risks creating duplicate data | Never auto-retry unconditionally; add idempotency contract |
| Non-DB side effects (HTTP/email/payment) | JDBC rollback cannot undo external effects | Need outbox/saga or external system idempotency protocol |

## 15. Properly testing hung and broken connections

Never sever production networks or stop production databases to test timeouts. Use a test environment with realistic driver/DBMS/version configuration, fault injection, or a controlled network proxy.

| Scenario | Test-environment setup | What to observe |
|---|---|---|
| Slow query | SQL sleep/heavy query on test DB | Whether `setQueryTimeout()` triggers, exception class/SQLState |
| Lock wait | Transaction A locks row, B tries update | Wait duration, lock timeout, rollback, and pool metrics |
| Query cancellation | Coordinator thread calls `cancel()` on running test statement | Whether statement stops, cancel latency, transaction state |
| Network "blackhole" | Test proxy stops forwarding packets without closing socket | Whether driver/network timeout bounds waiting |
| Database restart | Restart test DB while connection is borrowed | Exception, logical handle invalidation, pool creating fresh connections |
| Idle socket severed | Close connection at test proxy/firewall, then borrow again | Pool validation/eviction, no stale broken session issued |
| Transaction timeout | Timeout after `UPDATE` before commit | Faulty data not committed, rollback while connection remains |
| Lost response around commit | Controlled fault injection | Reconciliation by request ID; no duplicates created |
| Both rollback and close fail | Mock/double resource throwing secondary exception | Primary kept, cleanup placed in `suppressed` |
| Pool exhausted | Small test pool, hold all connections | Bounded acquisition timeout, recovery upon return |

### PostgreSQL-specific example for testing query timeout

If the test environment uses **PostgreSQL**, you can use `pg_sleep()` to create a long query:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("SELECT pg_sleep(?)")) {

    statement.setInt(1, 10);     // Ask server to sleep 10 seconds.
    statement.setQueryTimeout(2); // JDBC timeout 2 seconds.

    statement.execute();
}
```

This is a **PostgreSQL example**, not standard SQL across all DBMSs. Expected behavior is that the driver attempts to bound execution and throw an error/cancel if supported, though **actual exception type, real latency, and transaction state** must be measured with the specific driver. On PostgreSQL, canceling a statement inside a transaction can put the transaction into a failed state requiring `ROLLBACK` before starting a new transaction. Do not use such sleep queries for load testing in production.

You can compare this with setting a server-side limit (such as PostgreSQL `statement_timeout` in a test environment) to understand the difference: server-side timeouts keep working even if the Java thread cannot send `cancel()`, yet still do not replace socket/network timeouts and connection pool controls.

### Testing error recovery

After inducing a failure on a test connection:

1. Record the primary exception and SQLState.
2. End/close the logical handle per policy; do not reuse the suspect handle.
3. Acquire **a fresh connection** from the pool.
4. Run a small query like `SELECT 1` to confirm infrastructure recovered.
5. Check metrics: was the broken physical connection evicted or mistakenly re-issued?
6. If the test performed writes, query by stable ID to verify commit vs rollback rather than relying solely on the exception.

## 16. Common implementation mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Treating `isClosed() == false` as a healthy connection | Socket may be silently broken | Rely on pool/validation and handle real `SQLException`s |
| Using only `setQueryTimeout()` for all wait types | Does not cover acquisition, connect, or cleanup | Set multi-layer time budgets |
| Treating `Future.cancel(true)` as SQL stopped | JDBC drivers are not required to abort I/O on thread interrupt | Use supported timeout/cancel APIs and measure reality |
| Calling `Statement.cancel()` then `commit()` immediately | Unknown what SQL did or transaction state | Wait for SQL thread result, handle transaction and roll back as needed |
| Retrying `executeUpdate()` on a socket-lost connection | Old session/transaction may no longer be alive | Close/invalidate, acquire fresh connection, and reconcile |
| Enabling `autoCommit=true` in `finally` after failed rollback | May commit an unfinished transaction | Reset only when transaction end is confirmed |
| Retrying write with a new ID after `commit()` timeout | Can duplicate data | Use stable idempotency keys/unique constraints |
| Calling `abort()` on every SQL timeout | Can break healthy connections and disrupt the pool | Distinguish statement timeouts from broken connections |
| Increasing pool size when queries hang | Only creates more hung threads/connections | Investigate database, network, locks, and queries |
| Closing connection without rolling back transaction | Semantics vary across drivers/pools | Explicitly roll back when possible, preserve cleanup errors |
| Ignoring `getSuppressed()` and `getNextException()` | Loses rollback/close errors and chained SQL faults | Structured logging of cause/next/suppressed |
| Sharing one connection across multiple requests | Races between cancel/rollback/close and another request's SQL | One owner per connection/transaction per scope |

## 17. Practice exercises

1. **Classify timeouts:** create an incident worksheet for four cases: cannot borrow from pool, cannot connect to DB, query locked, lost response at commit. Note the relevant timeout/API and transaction state.
2. **Test query timeout:** use PostgreSQL `SELECT pg_sleep(10)` or a slow query in a test DBMS, set `setQueryTimeout(2)`, log SQLState, exception type, and actual elapsed time.
3. **Test cross-thread cancel:** register a running `PreparedStatement` with a test coordinator, call `cancel()`, verify exit path and cleanup. Discuss why `Future.cancel(true)` alone does not prove the server stopped.
4. **Inspect connection after timeout:** distinguish `isClosed()`, `isValid(2)`, and SQLState `08` signals. Never treat `isValid()` as sufficient proof to continue an old transaction.
5. **Multi-DAO transaction:** make one `UPDATE` succeed and force a timeout/error on the next statement, attempt rollback, and verify actual data after transaction end.
6. **Read suppressed exceptions:** simulate `rollback()` and `close()` failing after an SQL error; verify the original failure propagates and cleanup errors are not lost.
7. **Hung pool:** set `maximumPoolSize=2` in a test environment, hold two connections with long queries; measure wait time for a third connection and inspect active/pending metrics.
8. **Faulty network test:** use a fault proxy to drop/block responses in a test, check `setNetworkTimeout()` and driver socket timeout, and confirm how the pool evicts the broken connection.
9. **Design idempotent retry:** simulate lost response after `commit()` and explain how reconciling by `requestId` prevents duplicate orders.
10. **Define SLA:** budget total time across request, pool wait, query, cleanup, and retries; state which bounds cannot be strictly guaranteed by a single JDBC timeout alone.

### Pre-deployment checklist

- [ ] Clear understanding of which timeouts apply to pool borrow, connect, query, network, fetch, and cleanup.
- [ ] Seconds vs milliseconds units verified.
- [ ] `setQueryTimeout()` and `Statement.cancel()` tested on the target driver/DBMS.
- [ ] All long queries bounded/monitored and connections not held longer than necessary.
- [ ] Closed, aborted, or suspect unusable connections are never reused.
- [ ] Rollback executed when appropriate; rollback/close errors preserved as suppressed exceptions.
- [ ] Auto-commit never re-enabled before knowing the transaction ended.
- [ ] Pool validation, eviction, and active/idle/pending observability configured.
- [ ] Stable request IDs and reconciliation process ready for uncertain commit outcomes.
- [ ] Bounded/backoff retries distinguish reads from writes and prevent duplicates.
- [ ] Tests cover DB restarts, network blackholes, lock waits, query cancels, and cleanup failures.

**Completion criteria:** learners distinguish query timeout, acquisition timeout, and connection loss; evaluate `isClosed()`/`isValid()`, use `Statement.setQueryTimeout()`, `cancel()`, `Connection.setNetworkTimeout()`, and `abort()` in their proper roles; identify unusable connections, terminate/discard handles safely, preserve rollback/close errors, and design retry/idempotency and recovery tests suited to JDBC and connection pools.
