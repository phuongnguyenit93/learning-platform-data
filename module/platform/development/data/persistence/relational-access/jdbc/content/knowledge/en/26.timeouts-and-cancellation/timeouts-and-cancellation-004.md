# Setting network timeout on a Connection

When a Java application accesses a database using **JDBC**, an SQL statement can appear slow for several reasons: complex queries, lock waits, pool connection exhaustion, or network disruptions between the application and the database. On the surface these situations look identical — a thread is waiting and the user has not received a result — yet **they cannot be handled by a single timeout type**.

`Connection.setNetworkTimeout(Executor, int)` is the standard JDBC API used to set **how long to wait for a database response for a network communication request** on a connection. It is especially useful when a connection hangs due to network failures, because an application thread should not wait indefinitely. However, network timeout is **not a deadline for the whole request** and does not replace `Statement.setQueryTimeout(...)`.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **JDBC** module, using `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, transactions, and `SQLException` handling to build database operations with bounded wait times and clear recovery mechanisms.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the scope of `setNetworkTimeout(Executor executor, int milliseconds)` and `getNetworkTimeout()`.
- Distinguish network timeout from query timeout, login timeout, pool acquisition timeout, and HTTP-layer timeouts.
- Choose an appropriate `Executor` and manage its lifecycle when JDBC needs to abort a stuck connection.
- Set network timeout before executing a `PreparedStatement` on a connection borrowed from `DataSource`.
- Understand the meaning of `milliseconds = 0`, negative values, unsupported drivers, and affected operations.
- Handle errors without continuing to use an untrustworthy connection.
- Identify **uncertain commit outcomes** when responses from the database are lost.
- Test network timeout on a real driver/DBMS, separately from merely running a slow SQL query.

## 2. At which layers do timeouts occur?

A database access request has multiple stages:

~~~mermaid
flowchart LR
    A["HTTP / Job deadline"] --> B["Borrow Connection from pool"]
    B --> C["Connect / log in to DB"]
    C --> D["PreparedStatement.execute..."]
    D --> E["Network send/receive"]
    E --> F["Process ResultSet"]
    F --> G["Return result to application"]
~~~

Stages can be blocked for different reasons:

| Limit type | Common API or configuration | What does it limit? | Unit |
| --- | --- | --- | --- |
| **Pool acquisition timeout** | Connection pool configuration (not part of the common JDBC API) | Wait time to borrow a connection from the pool | Usually ms |
| **Login timeout** | `DataSource.setLoginTimeout(seconds)` or `DriverManager.setLoginTimeout(seconds)` | Duration for connection setup/login per driver | Seconds |
| **Query timeout** | `Statement.setQueryTimeout(seconds)` | How long the driver allows a statement to execute before attempting cancellation | Seconds |
| **Network timeout** | `Connection.setNetworkTimeout(executor, milliseconds)` | Wait time for the database to respond to **each network request** on the connection | Milliseconds |
| **Statement cancellation** | `Statement.cancel()` | Asks the driver/DBMS to cancel a running statement | Not a timeout |
| **Connection abort** | `Connection.abort(executor)` | Requests closing/aborting the connection per JDBC mechanism | Not a timeout |
| **Socket/connect/read timeout** | JDBC driver/network-specific properties | Socket connect/read/write steps per driver | Config-dependent |
| **Business deadline** | HTTP server, task executor, job scheduler, or application logic | Total time of a request, which may include multiple operations | App-dependent |

**Do not treat the table values as automatically additive or interchangeable.** For example, `setNetworkTimeout` can only be called **after a `Connection` is acquired**; if `dataSource.getConnection()` is waiting on the pool, that call has not happened yet. Similarly, a request running three sequential SQL queries can take longer than the network timeout even if each individual network request receives its response within the limit.

### Illustration

A service configures:

~~~text
Pool acquisition timeout: 3 seconds
Query timeout:            5 seconds
Network timeout:          15 seconds
HTTP deadline:            20 seconds
~~~

These values are merely an **illustrative configuration set**, not a universal recommendation for every product. The goal is to leave room for the driver to handle query cancellation before the network timeout forces the connection closed. You must balance SQL count, network latency, operation duration, and driver characteristics, while ensuring total duration fits the caller's deadline.

## 3. The `Connection.setNetworkTimeout` API contract

Method signatures in JDBC:

~~~java
void setNetworkTimeout(
        java.util.concurrent.Executor executor,
        int milliseconds) throws java.sql.SQLException;

int getNetworkTimeout() throws java.sql.SQLException;
~~~

Meaning:

- `executor`: the executor that the JDBC driver can use when it needs to **abort/close the connection** because waiting for a network response timed out. The driver may need another task to release resources instead of waiting on the blocked thread.
- `milliseconds`: milliseconds to wait for the database to respond to **a request**; `0` means no network timeout imposed by this API.
- `getNetworkTimeout()`: returns the timeout value currently reported by the connection, in milliseconds. `0` indicates no network timeout is set via this mechanism.
- `SQLException`: may be thrown when the connection is closed, the value is invalid, or the driver cannot apply the request.
- `SQLFeatureNotSupportedException`: a subclass of `SQLException` when the driver does not support the feature.

Reading an example:

~~~java
import java.sql.Connection;
import java.util.concurrent.Executor;

Executor abortExecutor = /* Application-managed Executor */ null;

// API illustration; requires a real Executor instead of null.
connection.setNetworkTimeout(abortExecutor, 15_000);
int configuredMs = connection.getNetworkTimeout();
~~~

**This only illustrates the signature, not runnable code** because `abortExecutor` is `null`. The complete example in section 5 uses a real `ExecutorService`.

### Why is an `Executor` needed?

If the thread calling JDBC is blocked waiting on network I/O, relying solely on that same thread to close the connection may be ineffective. The driver is given an `Executor` to run connection-handling work during a timeout event. The exact task and how often the driver uses the executor depend on the implementation.

`Executor` is **not** where the application submits SQL queries for asynchronous execution, nor is it a `ScheduledExecutorService` that automatically times each SQL statement. The driver receives the executor so it has a mechanism to perform its cleanup actions when necessary.

A suitable executor should:

- Remain active for as long as connections using it might need to be aborted.
- Have sufficient capacity to run abort work when many connections fail simultaneously.
- Not have its threads exhausted by long JDBC tasks or unrelated application jobs.
- Have resource limits, monitoring, and proper shutdown when the application shuts down.

Do not use a synchronous executor like `Runnable::run` just to satisfy the interface: if the driver needs to perform the abort on another thread, that can defeat the non-blocking purpose. Also do not spawn an unbounded `new Thread(...)` per statement.

## 4. How does network timeout work?

According to the JDBC contract, network timeout targets the case where **the database does not respond to a communication request** within the configured wait interval. When this mechanism's timeout is exceeded, the driver must handle the connection according to the API specification, usually including **marking the connection closed and releasing resources**.

~~~mermaid
sequenceDiagram
    participant App as Application thread
    participant JDBC as JDBC driver
    participant DB as Database
    participant EX as Abort-handling Executor
    App->>JDBC: setNetworkTimeout(executor, 15000)
    App->>JDBC: PreparedStatement.executeQuery()
    JDBC->>DB: Send SQL request
    Note over JDBC,DB: No response received within network limit
    JDBC->>EX: Submit connection abort/close work
    JDBC-->>App: SQLException
    Note over App,JDBC: Do not continue using this connection
~~~

The diagram shows **the intent of the API**, not a claim that internal flow or callback timing is identical across all drivers. The timeout may be affected by separate socket timeouts, the operating system, network conditions, and the executor's ability to run abort tasks.

### What network timeout does **not** guarantee

1. **Not total request time.** One connection can issue multiple network requests; each receives a response within the limit while the overall work still takes a long time.
2. **Not necessarily interrupting SQL at the exact millisecond mark.** Actual abort/close depends on the driver and network.
3. **Does not replace `setQueryTimeout`.** A slow query where the DB keeps responding continuously may require a dedicated query timeout policy.
4. **Does not replace connection borrow timeout.** Without a connection yet, you cannot call `setNetworkTimeout`.
5. **Does not guarantee the transaction rolled back immediately.** The connection may be closed on the client while the database is still processing, or a commit response may have been lost.
6. **A value of `0` cannot be assumed to disable all driver timeouts.** The driver/OS may still enforce socket timeouts, TCP keepalive, or other deadlines.
7. **Does not automatically make retries safe.** Retries must depend on the operation type and the ability to determine the prior outcome.

## 5. Complete example: reading an invoice with network timeout

Suppose the `invoices` table has columns `invoice_id BIGINT` and `total DECIMAL(19,2)`. We build a read-only repository using `DataSource` and passing in an application-managed executor.

### 5.1. Repository

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.Executor;
import javax.sql.DataSource;

public final class InvoiceReader {
    private static final int NETWORK_TIMEOUT_MS = 15_000;
    private static final int QUERY_TIMEOUT_SECONDS = 5;

    private final DataSource dataSource;
    private final Executor networkAbortExecutor;

    public InvoiceReader(
            DataSource dataSource, Executor networkAbortExecutor) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.networkAbortExecutor =
                Objects.requireNonNull(networkAbortExecutor);
    }

    public Optional<BigDecimal> findTotal(long invoiceId)
            throws SQLException {

        String sql = "SELECT total FROM invoices "
                   + "WHERE invoice_id = ?";

        try (Connection connection = dataSource.getConnection()) {
            // Timeout can only be set AFTER borrowing the connection.
            connection.setNetworkTimeout(
                    networkAbortExecutor, NETWORK_TIMEOUT_MS);

            // Value reported by the driver; useful for diagnostics
            // in test environments, no need to log per request.
            int actualMs = connection.getNetworkTimeout();

            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {
                ps.setLong(1, invoiceId);
                ps.setQueryTimeout(QUERY_TIMEOUT_SECONDS);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        return Optional.empty();
                    }

                    BigDecimal total = rs.getBigDecimal("total");
                    if (total == null) {
                        throw new SQLException(
                                "Contract invoice.total does not allow NULL");
                    }
                    return Optional.of(total);
                }
            }
        }
    }
}
~~~

The example is written for Java 8+. `Optional.empty()` means the invoice was not found; `SQLException` errors are not converted into "no data". `BigDecimal` avoids precision loss for monetary amounts.

The variable `actualMs` shows that the configuration can be read back. In production code, use this value selectively for testing/diagnostics; if the compiler or lint rules warn about an unused variable, remove the declaration line or verify with a test assertion. **You do not need to call `getNetworkTimeout` after every query** for the timeout to take effect.

### 5.2. Managing `ExecutorService` across the application lifecycle

~~~java
import java.math.BigDecimal;
import java.util.Optional;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService abortExecutor = Executors.newFixedThreadPool(2);

try {
    InvoiceReader reader =
            new InvoiceReader(dataSource, abortExecutor);

    Optional<BigDecimal> total = reader.findTotal(1001L);
    total.ifPresent(System.out::println);
} finally {
    // Only shut down the executor when no connection is still
    // using this executor in the application.
    abortExecutor.shutdown();
}
~~~

The snippet assumes `dataSource` is already configured and running. In a web service, **do not create and shut down an executor for each HTTP request**. Manage a suitable executor at the application layer, pass it to repositories that need it, and shut it down **after stopping new work, closing connections, and finishing abort processing**.

In an application where many connections experience network failures simultaneously, a 2-thread pool is only an educational example, not an optimal value. Measure concurrency and avoid letting the executor get clogged by unrelated tasks.

### 5.3. Why set 15 seconds for network, 5 seconds for query?

In the illustrative scenario:

- `ps.setQueryTimeout(5)` asks the driver to limit query execution time at the statement level.
- `connection.setNetworkTimeout(executor, 15_000)` has a higher threshold so the driver gets a better chance to execute query cancellation and receive a response before the connection is killed by the network timeout.

This is **a commonly recommended design direction**: query timeout is typically smaller than network timeout to prevent network timeout from cutting across statement cancellation handling. However, there is no rigid formula like "network = 3 × query" for every driver. If a query involves multiple fetch batches or multiple network round-trips, total timing and transaction requirements must be designed specifically.

### 5.4. Read-only queries do not mean the connection is always safe

If a network timeout occurs, the repository must not catch the exception and reuse `connection` to run another statement. Even though the query did not write data, **the connection is suspect or closed** and must be aborted/removed from circulation according to driver/pool mechanisms.

`try-with-resources` requests closing the connection when leaving scope. With a connection pool, this usually returns the logical connection to the pool; **the pool must be configured and tested to evict broken physical connections**, rather than handing an invalid session to the next request.

## 6. When the driver does not support network timeout

Not all JDBC drivers support `setNetworkTimeout` equally. Distinguish the possible responses:

~~~java
import java.sql.Connection;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLException;

try (Connection connection = dataSource.getConnection()) {
    try {
        connection.setNetworkTimeout(abortExecutor, 15_000);
    } catch (SQLFeatureNotSupportedException unsupported) {
        // Choose a policy: fail-fast or use a fallback
        // tested specifically for the deployed driver.
        throw new SQLException(
                "Driver does not support JDBC network timeout",
                unsupported.getSQLState(),
                unsupported.getErrorCode());
    }

    // Only use the connection if the timeout policy is satisfied.
}
~~~

The snippet illustrates **fail-fast**. In production, preserving the cause is not mandatory if loggers automatically dump sensitive details; the error-handling layer must obey logging policies. Also do not assume every `SQLException` from `setNetworkTimeout` means unsupported: the connection may already be closed, the driver may have hit an I/O error, or the configuration may be invalid.

Options when unsupported:

1. **Evaluate and upgrade the driver** if the needed feature is supported in a newer version.
2. **Use the driver's own socket/read timeout properties**, with testing and clear operational documentation; do not assume identical syntax/units across DBMSs.
3. **Set statement query timeout** and application-layer timeouts, understanding they do not fully replace network timeout.
4. **Do not silently relax reliability requirements.** If the system needs to bound network wait times but the driver lacks an equivalent mechanism, the deployment decision must state the specific risk.

`getNetworkTimeout()` returning a value also does not prove the driver **actually enforces the timeout** in all failure scenarios. Controlled network tests are required.

### Value `0` and negative values

~~~java
connection.setNetworkTimeout(abortExecutor, 0);
~~~

`0` indicates no network timeout is imposed via this API. Do not use that call as a "quick fix" for timeout errors without understanding the cause, because it can make threads wait indefinitely when the network stops responding.

**Negative** values are invalid and JDBC may throw `SQLException`. Validate timeout configuration at startup, and avoid passing arbitrary request inputs directly to the connection.

## 7. Comparison with `Statement.setQueryTimeout`

`setQueryTimeout` and `setNetworkTimeout` both relate to time, but operate at two different levels:

~~~java
connection.setNetworkTimeout(abortExecutor, 15_000);

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id FROM reports WHERE report_date >= ?")) {
    ps.setQueryTimeout(5);
    ps.setDate(1, java.sql.Date.valueOf("2026-11-01"));
    ps.executeQuery();
}
~~~

| Question | Query timeout | Network timeout |
| --- | --- | --- |
| Where is it set? | `Statement` / `PreparedStatement` | `Connection` |
| API unit | Seconds | Milliseconds |
| Direct target | Statement execution | Waiting for connection network request responses |
| When exceeded | Driver tries to cancel statement and reports error per capability | Driver handles stuck connection, may mark it closed |
| Keep connection for reuse? | Depends on error type and transaction/driver state | Should not continue using a connection that hit network timeout |
| Best suited for | SQL running too long, lock waits | Network link or DB communication unresponsive |
| Guarantees total request time? | No | No |

**`setQueryTimeout(0)`** means no query timeout applied through that mechanism. Do not confuse it with `setNetworkTimeout(..., 0)`.

Some drivers implement query timeout by sending a cancel command, closing the statement, or using a server mechanism. If canceling requires network communication and the network is already stuck, statement timeout **may not be enough** to free the thread. Network timeout adds a connection-level safeguard, though final effectiveness must still be verified per driver.

### Multiple-fetch scenarios

For a query returning a very large result set, the application may call `ResultSet.next()` thousands of times. The driver may fetch batches from the server according to `fetchSize`. Network timeout applies to **the wait time for each individual network request's response**, not the maximum seconds to iterate through the entire ResultSet. A consumer that processes each row very slowly can still hold a connection for a long time even if no single fetch exceeds the threshold.

Therefore, when exporting large data, add a job deadline, a cancellation mechanism, and a policy against holding transactions/cursors open too long.

## 8. Comparison with login timeout and connection pool timeouts

This distinction frequently causes confusion in code reviews.

### 8.1. Waiting for a connection from the pool

~~~java
Connection connection = dataSource.getConnection();
~~~

If the pool is out of connections and the call above is waiting, **there is no `Connection` yet on which to call `setNetworkTimeout`**. Connection borrow wait time must be configured on the pool, via pool-specific properties (names and units vary across HikariCP, Apache DBCP, or other pools).

Do not turn `DataSource.setLoginTimeout` into an assumption that every pool will use that exact value to bound connection borrow waits. In many pools, borrow timeout is a separate property.

### 8.2. Physical connection setup / login

When the driver has to open a new network connection to the DBMS, connection and login duration must be controlled. JDBC provides:

~~~java
dataSource.setLoginTimeout(10); // Seconds, if supported by DataSource.
~~~

`DriverManager.setLoginTimeout(10)` applies when creating connections via `DriverManager`. Additionally, the driver may have its own TCP connect timeout or socket timeout properties.

**`Connection`-level network timeout does not replace login timeout**, because it can only be set after the connection is created. Nor should one timeout number be used for every stage: if the pool has too few connections, raising network timeout will not make borrowing a connection faster.

## 9. Statement cancellation and connection abort

Besides pre-configured timeouts, JDBC has two APIs to **actively request cancellation**:

### `Statement.cancel()`

~~~java
statement.cancel();
~~~

This is a request to cancel the current execution of a statement. It is not a `rollback()` command and **does not guarantee the SQL stops immediately**. Canceling may require communicating with the database, and responsiveness depends on the driver/DBMS.

If a separate thread wants to call `cancel()` on a statement running in another thread, verify thread-safety and driver guidelines. Do not use the same `Connection` to execute unrelated SQL statements concurrently, as many drivers are not thread-safe in that case.

### `Connection.abort(Executor)`

~~~java
connection.abort(abortExecutor);
~~~

This API asks the driver to abort the connection per JDBC mechanisms, optionally using the executor so cleanup does not block. It is **different** from regular `close()` and cannot be treated as a confirmed rollback.

`abort` is suitable for severe situations when the connection is no longer healthy or cannot close normally. Once aborted, do not feed that connection into new transactions. When using a pool, verify its mechanism for evicting broken physical connections.

### Canceling a `Future`/thread does not equal canceling SQL

~~~java
future.cancel(true);
~~~

`Future.cancel(true)` can send an interrupt signal to the Java thread, but JDBC drivers are **not required** to stop a socket read or query simply because the thread was interrupted. In deadline-driven environments, combine JDBC/DBMS timeouts and cancellation with thread coordination, rather than relying solely on `Future.cancel`.

## 10. Transactions: when response is lost, commit may be uncertain

This is the highest-risk aspect when using network timeouts in **write** operations.

Suppose the application sends `COMMIT`. The database may have committed successfully, but the network response is lost. The client then receives `SQLException` or hits network timeout.

~~~mermaid
sequenceDiagram
    participant A as Java application
    participant D as Database
    A->>D: UPDATE invoice ...
    D-->>A: OK
    A->>D: COMMIT
    Note over D: Database may have already committed
    Note over A,D: COMMIT response lost due to network failure
    A-->>A: SQLException / network timeout
    Note over A: Cannot conclude for certain "rolled back"
~~~

A network error at commit time can create an **uncertain commit outcome**. Consequences:

- Do not assume an `SQLException` on `commit()` means the database definitely did not commit.
- Calling `rollback()` after the connection was lost **does not prove** data was undone.
- Do not automatically retry a funds transfer or invoice write if the previous attempt may have committed, as you risk creating duplicate transactions.
- When safe retries are needed, you must have an **idempotency key**, unique constraints, queryable business state, or a reconciliation workflow.
- If the connection is already closed/aborted, do not keep calling `commit` or `rollback` on the same connection "just to be sure".

### Transaction pattern with best-effort error handling

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.concurrent.Executor;
import javax.sql.DataSource;

public final class PaymentWriter {
    private final DataSource dataSource;
    private final Executor abortExecutor;

    public PaymentWriter(DataSource dataSource, Executor abortExecutor) {
        this.dataSource = dataSource;
        this.abortExecutor = abortExecutor;
    }

    public void applyPayment(long paymentId, long invoiceId)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setNetworkTimeout(abortExecutor, 15_000);
            connection.setAutoCommit(false);

            boolean commitAttempted = false;

            try {
                // payment_id is protected by UNIQUE/PRIMARY KEY
                // in the schema to support business idempotency.
                String sql = "INSERT INTO payments "
                           + "(payment_id, invoice_id) VALUES (?, ?)";

                try (PreparedStatement ps =
                             connection.prepareStatement(sql)) {
                    ps.setQueryTimeout(5);
                    ps.setLong(1, paymentId);
                    ps.setLong(2, invoiceId);
                    ps.executeUpdate();
                }

                commitAttempted = true;
                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                // Only attempt rollback if the connection does not report closed.
                // Even if rollback reports OK, must evaluate
                // the state of the attempted commit.
                try {
                    if (!connection.isClosed()) {
                        connection.rollback();
                    }
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }

                if (commitAttempted) {
                    // Record "commit outcome uncertain" event at the
                    // orchestration layer per policy; DO NOT retry blindly.
                }

                throw failure;
            }
        }
    }
}
~~~

The example assumes a `payments` table with those two columns and `payment_id` as a unique key. This is a **transaction-structure pattern**, not a complete payment workflow. A real system must validate row counts, operation identifiers, permissions, monetary amounts, and the ability to re-verify recorded state.

The `commitAttempted` variable only indicates that Java **began attempting to commit**. It cannot distinguish commit success, commit failure, or lost response on its own. After an error, the caller must **inspect state via a new connection** and apply idempotency/reconciliation before deciding to retry.

### Even auto-commit can be indeterminate

With `autoCommit=true`, a single `INSERT` may already have been written and committed by the database before the response was lost. Thus, the absence of an explicit `commit()` call **does not make automatic retries safe**. Any write operation requiring retry capability should have a business key or idempotency mechanism.

## 11. Connection and connection pool state after a timeout

A connection that encounters a network timeout may be marked closed by the driver. `try-with-resources` will attempt to close the logical connection; with a pool, the management layer must detect/remove the broken physical connection.

Operational principles:

1. **Do not reuse a connection that hit a network timeout** for the next SQL statement.
2. **Do not treat `isValid()` or `isClosed()` as recovery mechanisms.** They are only checks under certain conditions; broken connections should be evicted per driver/pool policy.
3. **Do not recreate connections infinitely.** If the database or network is failing, rampant retries exhaust the pool and add load.
4. **Track errors by type.** Distinguish login timeout, acquisition timeout, query timeout, network timeout, SQLState, and uncertain commit status.
5. **Control settings on pooled connections.** `setNetworkTimeout` can alter logical/physical connection state; know whether the pool resets the value upon return. If not, set standard configuration upon borrowing or through supported pool/driver mechanisms.
6. **Do not reset network timeout with `setNetworkTimeout(..., 0)` on a suspect connection.** Resetting on a healthy connection must follow the pool contract and ownership scope; on an already-closed connection, the call may throw an error.
7. **Monitor the abort executor.** If the executor is shut down or runs out of threads during a burst of network errors, connection abort may not run in time.

### Designing the executor lifecycle

In a server application:

~~~text
Startup
  ├─ Configure DataSource / pool
  └─ Initialize executor dedicated to JDBC abort

Per request
  ├─ getConnection()
  ├─ setNetworkTimeout(executor, ...)
  ├─ prepare/execute/read
  └─ close() / return connection to pool

Shutdown
  ├─ Stop accepting new requests
  ├─ Wait for / cancel active DB operations per policy
  ├─ Close DataSource/pool
  └─ Shut down executor
~~~

The critical point is that **the executor remains alive while drivers may still need to run abort actions**. Avoid shutting down the executor right after calling `setNetworkTimeout` before closing the associated connections.

## 12. Rules for choosing coordinated timeouts

Instead of picking independent numbers arbitrarily, start from **business SLOs** and driver behavior:

~~~text
Request deadline
    ├── connection borrow time
    ├── execution time for 1..N statements
    ├── result read/write time
    └── serialization/response return time
~~~

Example for a read operation expected to finish relatively quickly:

| Component | Illustrative value | Reason |
| --- | --- | --- |
| Pool acquisition | 2 seconds | Do not wait on the pool too long |
| Login/connect | 5 seconds | Do not hold threads if opening a physical connection fails |
| Query timeout | 4 seconds | Cap slow queries |
| Network timeout | 12 seconds | Headroom for cancel and stalled network communication |
| HTTP deadline | 15 seconds | Overall application-side request boundary |

Do not sum these numbers and treat the total as the deadline. Actual timings may overlap or not overlap, and include multiple SQL queries, multiple fetches, and retries. Values only make sense once **tested with the real driver** and aligned across web layer, pool, driver, and database server.

Some DBMSs provide server-level `statement_timeout` or `lock_timeout`. These settings can act as an extra layer of protection, especially when JDBC query timeout is not handled by the driver as expected. However, they also **do not replace** client connection/network timeout policies.

## 13. Controlled testing of network timeout

A long-running SQL query is not enough to prove `setNetworkTimeout` works: slow SQL and **unresponsive networks** are two different failures.

### 13.1. Tests you should have

| Scenario | Verification goal |
| --- | --- |
| `setNetworkTimeout` on a healthy connection | Driver accepts configuration and `getNetworkTimeout` reflects expected value |
| `milliseconds = 0` | Disables network timeout via API; no unexpected errors |
| Negative value | Detects invalid configuration, reports `SQLException` |
| Unsupported driver | `SQLFeatureNotSupportedException` or equivalent error; app selects explicit fallback |
| Slow query with healthy network | Query timeout and statement cancellation logic |
| Network path stops responding while waiting on DB | Driver enforces wait limit; app exits, connection is not reused |
| Connection loss while reading batched `ResultSet` | Error handling and resource cleanup, no fake complete data returned |
| Lost response around `commit()` | Marks outcome uncertain and reconciles via a new connection |
| Many connections stuck at once | Abort executor does not bottleneck, pool evicts broken connections |
| Timeout while `getConnection()` waits on pool | Pool acquisition timeout works, not confused with network timeout |
| Client cancels request | JDBC resources are cleaned up, not just `Future.cancel(true)` |
| Connection returned to pool and borrowed again | Timeout value and connection state restored per policy |

### 13.2. Simulating network issues differs from creating slow SQL

You can use a **test-dedicated network proxy**, fault-injection tool, or container environment to drop/delay packets between the JDBC client and database. It must run inside a system **authorized for testing**, without interfering with the production database. Record:

- When the client sent the request and when response blocking began.
- `getNetworkTimeout()` value and driver socket timeout settings.
- When JDBC threw `SQLException`, SQLState, and `Connection` state.
- Resources after failure: whether threads/connections/statements remain hung.
- Whether the database still holds transactions/locks, and whether the pool evicts the session.
- Whether the system can continue querying using a **new connection** after the network recovers.

Results can differ depending on whether the network error occurs **while connecting**, **sending the request**, **waiting for a response**, **fetching data**, or **committing**. Therefore, intentionally document the fault-injection point in your report.

### 13.3. Do not rely on sleep as proof

A test like:

~~~java
ps.setQueryTimeout(2);
ps.execute("SELECT long_running_function()");
~~~

only tests part of the statement timeout mechanism, depending on the DBMS and routine implementation. It **does not prove** that JDBC network timeout intervened, because the database can actively report an error/cancel while the network is completely healthy.

Measure **actual elapsed times** and resource states in both slow-query and network-stall scenarios. For tests that might hang, set an out-of-process deadline or test-harness cancellation mechanism so CI is not locked indefinitely.

## 14. Logging, metrics, and safe error handling

In production, log only what is necessary to investigate. Example:

~~~text
event=jdbc_network_timeout
query_id=invoice.findTotal.v1
trace_id=<server-generated ID>
network_timeout_ms=15000
query_timeout_seconds=5
connection_discarded=true
sqlstate=<normalized code if present>
~~~

Avoid:

- Printing `PreparedStatement.toString()` verbatim because drivers may include parameter values in the string.
- Logging connection passwords/URLs containing credentials.
- Logging `ResultSet` values, customer data, or sensitive payloads.
- Exposing unchecked raw JDBC messages/stack traces in HTTP responses.
- Using trace IDs or unique transaction IDs as metric labels, as this causes **high cardinality**.

Useful metrics include connection borrow duration, query duration, timeout error counts by type, pool eviction rate, and busy abort executor thread count. Group events by **fixed query ID**, operation type, timeout type, and driver/DBMS when appropriate; do not attach user parameters to labels.

When an `SQLException` occurs, you can read `getSQLState()` and `getErrorCode()` for internal classification, but do not assume a single SQLState code always represents a network timeout across every driver. Map to stable application-level error codes and cross-reference driver documentation when needed.

## 15. Common mistakes

### 15.1. Assuming network timeout limits the entire request

~~~java
connection.setNetworkTimeout(executor, 10_000);
runManyQueries(connection);
~~~

Each query may finish its network requests within 10 seconds while total time still stretches to minutes. You need a business-layer deadline and limits on sub-tasks.

### 15.2. Setting network timeout shorter than query timeout

~~~java
connection.setNetworkTimeout(executor, 2_000);
ps.setQueryTimeout(30);
~~~

For a valid query that takes a long time waiting for the DB to reply, the connection may be killed by network timeout before query timeout gets a chance to act; SQL cancellation may also fail to receive a response. Define a coordinated policy and measure on the actual driver.

### 15.3. Shutting down the executor while connections are still active

~~~java
ExecutorService executor = Executors.newFixedThreadPool(1);
connection.setNetworkTimeout(executor, 15_000);
executor.shutdown(); // Too early: the driver may still need the executor.
~~~

Let the application/service manage a long-lived executor and shut it down only after connections no longer depend on it.

### 15.4. Catching an error and continuing to use the connection

~~~java
try {
    ps.executeQuery();
} catch (SQLException ignored) {
    // Wrong: connection state was not verified.
}
runNextStatement(connection);
~~~

After a network timeout or severe I/O error, do not reuse the connection. Release it and borrow a new connection per policy, while handling transaction state.

### 15.5. Retrying a payment just because a timeout was received

~~~java
try {
    commitPayment();
} catch (SQLException failure) {
    commitPayment(); // Risk of double charging/writing.
}
~~~

The commit response may have been lost even though the database committed. Require an idempotency key, check state via a new connection, and reconcile before retrying.

### 15.6. Treating `getNetworkTimeout` as sufficient test evidence

`getNetworkTimeout() == 15000` only says the driver reports a 15-second setting. To prove enforcement, you must induce a **network stall** in a test environment and inspect timing, post-error connection state, and cleanup.

## 16. Practice exercises

### Exercise 1 — Scope distinction

An application uses a connection pool, takes 8 seconds to borrow a connection, and then takes 1 second to execute an SQL query. `setNetworkTimeout(executor, 3_000)` is called after `getConnection()`. Does this mechanism keep connection borrow time under 3 seconds?

**Hint:** No. While still waiting on `getConnection()`, there is no `Connection` on which to set network timeout. You need to configure the pool acquisition timeout.

### Exercise 2 — Fixing timeout ordering

A system uses `setQueryTimeout(60)` and `setNetworkTimeout(executor, 5_000)`. When the database takes long to process a query and sends no response, what can happen? How should the timeout thresholds be ordered?

**Hint:** Network timeout can abort the connection early before statement query timeout triggers. Usually network timeout is chosen larger than query timeout, though still tested against the driver and business deadline.

### Exercise 3 — Executor and lifecycle

A controller creates a new `ExecutorService` per request, calls `setNetworkTimeout`, and immediately calls `shutdownNow()` right after creating the statement. Why is this design dangerous? Propose which layer should own the executor.

**Hint:** The driver may need the executor later when handling a network stall; the executor should be owned at the application/service lifecycle level and shut down only after connections have finished.

### Exercise 4 — Is network timeout the same as query timeout?

A query returns millions of rows, each fetch receives a response within 200 ms, yet the consumer processes slowly over 15 minutes. Does a 5-second network timeout guarantee the entire export finishes under 5 seconds?

**Hint:** No; this timeout is not an overall process deadline. You need a job timeout, backpressure, cursor/page strategy, and resource-closing policy.

### Exercise 5 — Uncertain commit

An application sends `COMMIT`, then receives a connection error. Can you assert that the database did not write the data? Why can retrying an invoice-creation transaction duplicate data?

**Hint:** No. The DB may have committed while the response was lost. You need an idempotency key, unique constraint, and verification over a new connection before retrying.

### Exercise 6 — Test scenarios

Design two separate tests: one causing **slow SQL while the network works**, and one **blocking network responses** between the DB and JDBC client. What should each test verify?

**Hint:** The slow-SQL test verifies `setQueryTimeout`/cancel; the network test verifies `setNetworkTimeout`, connection closed/discarded, an active executor, and no hung threads/connections remaining.

---

## 17. Production checklist

- [ ] I clearly distinguish pool acquisition, login/connect, query, network, and request deadlines.
- [ ] I know the units: `setQueryTimeout` uses **seconds**, `setNetworkTimeout` uses **milliseconds**.
- [ ] `setNetworkTimeout` is called on a borrowed connection, **before** the SQL operations to be protected.
- [ ] I verified driver support for `setNetworkTimeout` and have a fallback policy when unsupported.
- [ ] I use an independently managed executor with a sufficiently long lifecycle and bounded resources.
- [ ] Query timeout and network timeout are coordinated per business requirements, not picked randomly.
- [ ] I do not treat network timeout as a deadline for the entire request or the entire ResultSet.
- [ ] After a network timeout, I do not continue using the connection; the pool handles evicting the broken connection.
- [ ] For write operations, I have idempotency/reconciliation for uncertain commit outcomes.
- [ ] I tested a **real** network stall on the target driver/DBMS, not just SQL sleep.
- [ ] I checked timeout behavior when the connection pool is exhausted and when multiple connections fail together.
- [ ] Logs/metrics do not contain SQL parameters, customer data, or credentials.

**Conclusion:** `Connection.setNetworkTimeout(Executor, int)` is the JDBC tool to limit **the wait time for network communication responses on a connection**, using an executor when a stuck connection must be aborted. For a reliable application, it must be combined with query timeout, login/pool timeouts, business deadlines, transaction management, and safe error-handling strategies. In particular, **losing a response does not mean the database did not commit**; verify outcomes via a new connection before retrying critical write operations.
