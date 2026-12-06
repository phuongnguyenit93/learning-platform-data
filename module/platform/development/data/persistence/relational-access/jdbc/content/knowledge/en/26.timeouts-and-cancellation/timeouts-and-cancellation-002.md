# Configuring appropriate login timeout with DataSource in JDBC

## 1. Context: waiting for a connection is not the same as waiting for SQL to run

Java applications using **JDBC** typically acquire a connection from `javax.sql.DataSource`, then create a `PreparedStatement` to run parameterized SQL, read a `ResultSet`, perform CRUD operations, or start a transaction. If the database is unresponsive, the network has issues, or the pool is exhausted, a seemingly simple call:

```java
Connection connection = dataSource.getConnection();
```

can take a long time or fail. In a web application, waiting too long at this step can cause the request to exceed its deadline, hold worker threads, and reduce the capacity to serve other requests.

JDBC provides **login timeout** to limit the wait time while **establishing a connection to the database**, through two methods on the `DataSource` API:

```java
void setLoginTimeout(int seconds) throws SQLException;
int getLoginTimeout() throws SQLException;
```

Key point to grasp right away: **login timeout is not query timeout**. If `getConnection()` returns a connection successfully and then a query runs for 30 seconds, `setLoginTimeout(5)` will not automatically stop the query at the 5th second.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **JDBC** module. Its scope covers drivers, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, parameterized SQL, wait timeouts, operation cancellation, error handling, and performance using standard JDBC APIs.

After this lesson, you will be able to:

1. Configure `DataSource.setLoginTimeout(int)` and understand how to read `getLoginTimeout()`.
2. Distinguish login wait time from **pool connection borrow time**, TCP/TLS setup time, query timeout, and network timeout.
3. Set a reasonable time budget for a request without confusing seconds and milliseconds.
4. Write JDBC code that manages resources, transactions, and connection errors safely.
5. Test actual timeout behavior on the **exact DataSource, pool, driver, and database** used by the system.

> **Core idea:** `setLoginTimeout` is a standard JDBC configuration mechanism, but its actual effect and scope depend on the `DataSource` and driver implementation. Do not simply read a configuration value and conclude that every `getConnection()` call will end after that exact number of seconds.

## 2. What is DataSource login timeout?

### 2.1. Standard methods and units

`javax.sql.DataSource` has `setLoginTimeout(int seconds)` and `getLoginTimeout()`, inherited from the JDBC data API contract. Meaning:

- `setLoginTimeout(seconds)`: proposes a wait-time limit while the DataSource attempts to establish a connection to the database.
- `getLoginTimeout()`: reads the login timeout value that the DataSource reports as currently configured.
- The unit of both is **seconds**, not milliseconds.
- A value of `0` means using the system's default timeout if one exists, or having no timeout under that login timeout mechanism if none exists. In a production application, **do not treat 0 as a safe choice** if the system requires a practical time limit.
- Negative values should not be used without a clear implementation contract. The practice examples will only accept positive numbers of seconds.

Example:

```java
dataSource.setLoginTimeout(5); // 5 seconds
int configuredSeconds = dataSource.getLoginTimeout();
```

This is a **configuration on the DataSource object**, not a 5-second sleep or a timer that Java automatically starts in the calling code.

### 2.2. Configure before the application starts acquiring connections

A recommended sequence:

```text
Create DataSource from application configuration
          |
          v
setLoginTimeout(5) and compatible driver/pool settings
          |
          v
Check getLoginTimeout(), run a controlled connectivity check
          |
          v
Inject DataSource into service/repository
          |
          v
Service calls getConnection() as needed
```

Configure it **once at startup** rather than changing login timeout before every request. A `DataSource` object is typically shared across multiple threads, and changing configuration while the application is running can produce unclear effects depending on the driver/pool.

Some pools require configuration via **their own properties and initialization lifecycle**. Calling the setter after the pool has started being used may not affect existing connections or may not be supported. Always check the implementation's documentation.

### 2.3. A standard API does not guarantee full support by every implementation

Calling `setLoginTimeout` can throw `SQLException`, including `SQLFeatureNotSupportedException` if the DataSource/driver does not support the corresponding feature.

```java
try {
    dataSource.setLoginTimeout(5);
} catch (SQLFeatureNotSupportedException unsupported) {
    // Make an explicit decision: configure the driver/pool's equivalent mechanism,
    // or fail startup. Do not ignore silently.
}
```

You need to import `java.sql.SQLFeatureNotSupportedException` and ensure `dataSource` has been created. Some implementations report errors with a different `SQLException` type; the program must recognize and handle it accordingly.

**Do not swallow the exception and log "Login timeout enabled".** A failed configuration can leave the application without any wait limit during the connection-establishment phase.

## 3. Map of timeout layers: what time is actually being limited?

A request traveling from the application to the DB can go through several stages:

```mermaid
flowchart TD
    A["Request / Java work"] --> B["DataSource.getConnection()"]
    B --> C{"Does DataSource have a pool?"}
    C -->|Yes| D["Wait to borrow an available connection or pool opens a new one"]
    C -->|No| E["Establish physical connection"]
    D --> E
    D --> F["Connection granted to caller"]
    E --> F
    F --> G["PreparedStatement.executeQuery / executeUpdate"]
    G --> H["Read ResultSet / transfer data"]
    H --> I["Commit or rollback if in a transaction"]
    I --> J["Close / return connection to pool"]
```

Different wait intervals can involve completely different configurations:

| Mechanism | Time scope | Typical API/property | Common unit |
|---|---|---|---|
| **Login timeout** | Establishing a connection to the DB performed by `DataSource` | `DataSource.setLoginTimeout(int)` | **Seconds** |
| **Pool acquisition/borrow timeout** | Waiting for a usable connection from the pool | Property **specific to the pool library** | Usually **milliseconds**, but check docs |
| **Driver connect timeout** | Network connection to the DB address, depending on stage and driver | Property of the specific JDBC driver/URL/DataSource | Driver-dependent |
| **Socket/read timeout** | Waiting to read/write on an existing network connection | Driver property or socket configuration | Driver-dependent |
| **Statement/query timeout** | Waiting for an SQL command to execute | `Statement.setQueryTimeout(int)` | **Seconds** |
| **Network timeout on Connection** | Certain network operations on an existing connection | `Connection.setNetworkTimeout(Executor, int)` | **Milliseconds** |
| **Connection liveness check** | Allowed wait interval to verify `Connection` | `Connection.isValid(int timeout)` | **Seconds** |
| **Overall request deadline** | Entire HTTP/job processing, including DB and other tasks | Framework or application deadline mechanism | API-dependent |

**Do not lump everything into a single setting called "database timeout".** A system can have a 5-second login timeout and still wait 20 seconds to borrow a connection because the pool is exhausted, or obtain a connection in 2 milliseconds and then have a `SELECT` run for 40 seconds.

### 3.1. When DataSource does not have a pool

For a `DataSource` that creates a physical connection on every call, `getConnection()` typically includes resolving the server address, network connection, protocol/TLS negotiation, and authentication. Login timeout targets that setup process; individual details of DNS, socket, authentication, or internal retries may have different limits.

`setLoginTimeout(5)` **does not guarantee** that every DNS/TCP/TLS segment in every driver is aborted at exactly 5.000 seconds. That is why you should also configure connect/network timeouts if the driver supports them and test under various network failure scenarios.

### 3.2. When DataSource is a connection pool

With a pool, `getConnection()` can:

1. Return an already open and still valid connection.
2. Wait for a connection currently borrowed by another request to be returned.
3. Attempt to create a new physical connection when the pool allows expansion.
4. Validate the connection's health before handing it out.

**Login timeout does not equal the wait time to borrow a connection from the pool.** Pools usually have their own property to limit how long a caller waits when no connection is available. Some pools may map or ignore `DataSource.setLoginTimeout`; behavior cannot be inferred from the generic API name.

If the pool already has an available connection, `getConnection()` may not perform a new login step, so login timeout is hardly the governing factor for that call's duration. Conversely, if the pool must create a new connection, you must observe the relationship between the pool's timeout and the driver's timeout.

## 4. Configuring DataSource at startup

### 4.1. Reusable Java 17+ example

`DataSource` is an interface; you cannot directly write `new DataSource()`. In a real application, a `DataSource` object may be created by a container/JNDI, framework, connection pool, or a JDBC driver-specific factory.

The following snippet **does not depend** on a specific driver: it takes an already-initialized DataSource and configures it right before passing it to repositories.

```java
import javax.sql.DataSource;
import java.sql.SQLException;
import java.util.Objects;

public final class JdbcDataSourceSetup {
    private JdbcDataSourceSetup() {}

    /**
     * Configures the connection establishment wait time.
     * Application requirement: a positive number of seconds.
     */
    public static DataSource configureLoginTimeout(
            DataSource dataSource,
            int loginTimeoutSeconds
    ) throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");

        if (loginTimeoutSeconds <= 0) {
            throw new IllegalArgumentException(
                    "loginTimeoutSeconds must be greater than 0");
        }

        // Perform before services begin borrowing connections.
        dataSource.setLoginTimeout(loginTimeoutSeconds);

        // Verify the configuration value reported back by the implementation.
        int reportedSeconds = dataSource.getLoginTimeout();

        // A mismatch should be observed and handled per deployment policy.
        // reportedSeconds alone does not prove the timeout is enforced
        // accurately in all network-loss scenarios.
        if (reportedSeconds != loginTimeoutSeconds) {
            throw new SQLException(
                    "DataSource reported mismatched login timeout: requested "
                    + loginTimeoutSeconds + " s, actual "
                    + reportedSeconds + " s");
        }

        return dataSource;
    }
}
```

The example chooses a **fail-fast** policy when the DataSource does not accept the exact configuration value requested by the application. Another application might accept an adjusted value from a provider when documentation and testing prove it appropriate, but it must do so intentionally.

Note: `getLoginTimeout()` verifies **the reported value**, not a measurement of the actual wait limit. Only integration tests with the real driver/DB and network can observe behavior when connections are slow or fail.

### 4.2. Wiring into the application

Suppose the configuration layer has created a DataSource using the project's driver or pool:

```java
DataSource raw = buildDataSourceFromConfiguration();

DataSource configured = JdbcDataSourceSetup.configureLoginTimeout(
        raw,
        5   // login timeout required by the application: 5 seconds
);

CustomerRepository repository = new CustomerRepository(configured);
```

`buildDataSourceFromConfiguration()` is an **application-defined** factory, not a built-in JDK API. `CustomerRepository` is illustrated in section 5. A real implementation must supply the URL, credentials, and driver/pool properties through a proper secrets/configuration management system.

If `setLoginTimeout` throws `SQLException`, initialization should not treat the configuration as successful. In environments where SLA compliance is required, you can halt startup with a clear configuration error rather than silently leaving the DataSource unbounded.

### 4.3. Why not configure login timeout inside every repository?

An anti-pattern to avoid:

```java
public Customer findCustomer(long id) throws SQLException {
    dataSource.setLoginTimeout(5); // Do not reset on every request.
    try (Connection connection = dataSource.getConnection()) {
        // ...
    }
}
```

Problems:

- The DataSource can be shared across requests and threads.
- Dynamic configuration changes may be rejected or take effect unevenly.
- Business code becomes tightly coupled to infrastructure configuration, making it hard to control.
- If one request changes the timeout to 1 second while another changes it to 10 seconds, behavior can become unpredictable.

It is much better to configure the DataSource when wiring dependencies, after which repositories only **borrow connections** and close the resources they create.

## 5. Distinguishing by example: 5-second login timeout, 3-second query timeout

Suppose the application needs to look up a customer's name. The DataSource was configured with a **5-second** login timeout during initialization. Each statement, however, has its own execution timeout:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<String> findName(long customerId)
            throws SQLException {
        String sql = """
                SELECT display_name
                FROM customers
                WHERE id = ?
                """;

        // Login timeout applies during the connection acquisition/setup
        // phase according to DataSource/driver capabilities and implementation.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);

            // Separate query timeout: 3 seconds.
            statement.setQueryTimeout(3);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.ofNullable(
                        rs.getString("display_name"));
            }
        }
    }
}
```

The two time bounds have **different scopes**:

```text
dataSource.getConnection()
    |---- login/borrow/connect ----|   [expires here depending on
                                       DataSource/driver/pool]

connection.prepareStatement(...)
statement.setQueryTimeout(3)
statement.executeQuery()
    |------ SQL execution --------|   [query timeout here
                                       per driver support]

ResultSet processing
    |------ reading data ----------|   [may need separate network/
                                       application limits]

connection.close() / pool return
```

An important point: `setQueryTimeout(3)` typically limits **statement execution time** per the driver, not a guaranteed deadline covering every step from creating the statement to reading the entire `ResultSet`. Nor does it replace login timeout.

If the driver does not support query timeout or query cancellation, the corresponding methods may throw `SQLException` or fail to achieve the expected behavior; you must test against the specific DB.

## 6. DriverManager.setLoginTimeout vs DataSource.setLoginTimeout

JDBC has another API that is easy to confuse:

```java
java.sql.DriverManager.setLoginTimeout(5);
```

`DriverManager` is the class that manages connection establishment via `DriverManager.getConnection(...)`; its timeout is a **static global** setting on `DriverManager`. Meanwhile:

```java
dataSource.setLoginTimeout(5);
```

is a configuration request for a **specific DataSource object**.

| Criterion | `DataSource.setLoginTimeout(...)` | `DriverManager.setLoginTimeout(...)` |
|---|---|---|
| Configuration target | A DataSource (and the underlying implementation) | `DriverManager` at static class scope |
| Corresponding connection call | `dataSource.getConnection()` | `DriverManager.getConnection(url, ...)` |
| Scope usually affected | The driver/pool/application owning that DataSource | Code using `DriverManager` in the same process |
| Unit | Seconds | Seconds |
| Independence | Do not assume it propagates automatically to DriverManager | Do not assume it affects every DataSource |
| Preferred practice | Preferred when the application manages DB via DataSource | Use when code genuinely acquires connections via DriverManager |

**Do not call `DriverManager.setLoginTimeout(5)` and conclude that a DataSource created by a connection pool will obey 5 seconds.** A pool can use its own driver/mechanism and have an independent connection borrow timeout.

In a system with multiple DataSources (e.g., an operational DB and a reporting DB), the two objects may need different timeouts. Configuring each DataSource or letting each pool manage its configuration is more appropriate than changing a static variable on `DriverManager` for the entire application.

## 7. How do login timeout, connect timeout, and network timeout work together?

### 7.1. JDBC driver timeouts are an independent configuration layer

Beyond the standard API, many JDBC drivers provide related properties:

- **Connect timeout** for a single step or the entire network connection setup to the server, as defined by the driver.
- **Socket/read timeout** limiting how long to wait for data from the server on an active connection.
- **SSL/TLS handshake timeout**, DNS, failover mechanisms, or multi-host lists, when supported by the driver.
- **Login/authentication timeout** defined by the driver or DataSource implementation itself.

Property names, units, defaults, and support levels **vary across drivers and versions**. Never blindly pass `5000` to a property without verifying whether it expects seconds or milliseconds. If the system uses multiple hosts or failover, a timeout may apply per connection attempt rather than to the whole sequence, depending on the driver.

Maintain a dedicated configuration table for each combination:

| Information to record | Example entry |
|---|---|
| DataSource type | Driver-provided simple DataSource or connection pool wrapper |
| Property name | Exact name from driver/pool documentation |
| Unit | Seconds, milliseconds, or other |
| Stage applied | Pool borrow, DNS/TCP/TLS, authentication, socket read |
| Behavior on expiration | Exception type, whether attempt is aborted, whether connection is evicted from pool |
| Modifiability after startup | Takes effect immediately, requires pool restart, or unsupported |

Do not mechanically set all timeouts to the same value; configuration depends on processing order, connection source, fallback capability, and business deadlines.

### 7.2. Connection.setNetworkTimeout is a different API

JDBC 4.1 provides:

```java
connection.setNetworkTimeout(executor, 4_000);
```

This method uses **milliseconds** and applies to network operations on an **already-existing Connection**, depending on driver support. It **does not** configure the initial acquisition of a Connection via `DataSource.getConnection()`. When a network operation exceeds the timeout, the driver may mark the connection unusable, so the management layer must handle the connection and transaction accordingly.

Example illustrating argument types only:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.Executor;

static void applyNetworkTimeout(
        Connection connection,
        Executor executor
) throws SQLException {
    connection.setNetworkTimeout(executor, 4_000); // 4 seconds
}
```

The Executor must be managed by the application/pool; do not create a new thread pool for **every query** and forget about it. Some drivers do not support `setNetworkTimeout` and may throw `SQLFeatureNotSupportedException`. If the Connection is managed by a pool, modifying network timeout yourself may affect subsequent borrows or clash with pool settings; follow the pool's policy and restore state when appropriate.

### 7.3. Statement.cancel is not login timeout

`Statement.cancel()` asks the driver to attempt canceling execution of a running statement; `setQueryTimeout(int)` can trigger cancellation when time expires. This is a mechanism **after a connection is already obtained**, not for resolving a `getConnection()` call waiting for a connection.

Similarly, canceling a `Future` in Java or interrupting the waiting thread does not guarantee that the driver can always cancel the I/O operation or undo SQL effects already performed. In strict systems, test the driver's cancellation mechanism and have a resource-cleanup policy when the overall deadline expires.

## 8. Choosing login timeout levels based on operational goals

### 8.1. Start from the request's time budget

Suppose a service has an overall processing deadline of **8 seconds** for a request. The numbers below are **budgeting examples only**, not standard values for every application:

| Stage | Planned budget | Management mechanism |
|---|---:|---|
| Waiting to borrow a connection from the pool | 0.5 seconds | Pool's connection borrow timeout setting |
| Establishing a physical connection when needed | 3 seconds | Tested DataSource login timeout + driver connect timeout |
| Executing main query | 3 seconds | `Statement.setQueryTimeout(3)` and query constraints |
| Mapping/reading results, business logic | 1 second | Application deadline, data size control |
| Buffer, cleanup, overhead | 0.5 seconds | Overall deadline and monitoring |

**Do not add the columns as if every stage were always independent and sequential.** Pool borrow time can include opening a physical connection; query timeout may not cover the entire result-reading duration; a request may execute multiple SQL statements. The budget above is a tool for setting bounds and must be validated with real traces.

If an HTTP deadline has only 1 second remaining, allowing a connection attempt to wait 5 seconds makes no sense for that request; you need a mechanism to propagate deadlines to lower layers or use shorter timeouts so you do not continue work that has already timed out.

### 8.2. Questions for choosing reasonable limits

1. **Is the database local or remote over a network?** Latency, DNS, TLS, and topology affect normal connection setup time.
2. **Is there a connection pool?** If so, pool wait time is critical; configuring login timeout alone is not enough.
3. **Are new connections created frequently?** A steady pool may mostly return existing connections, whereas batch jobs or cold starts may need to create many new connections.
4. **What is the SLA/request deadline?** Timeouts must allow failing and reporting errors before upper layers abandon the request.
5. **Is there multi-host failover?** The driver may try multiple addresses sequentially; total time and attempt count must be bounded.
6. **When infrastructure is flaky, how does retry work?** A too-short timeout combined with aggressive retries can overload an already struggling DB even more.
7. **Does a login error threaten data safety?** Failing to connect before any transaction carries different risks from losing the network right while committing a write.

### 8.3. Common choices by context

| Context | Direction to choose |
|---|---|
| User-facing API needing fast response | Finite login timeout; short pool borrow timeout aligned with request deadline |
| Long-running background batch job | Can wait longer for a connection than an interactive API, but still needs limits and retry/backoff |
| Multiple databases with different SLAs | Configure each DataSource/pool separately; avoid one global timeout |
| Database that frequently cold-starts | May allow a larger startup initialization budget, while keeping runtime request limits strict |
| System with failover | Combine driver connect timeout, overall deadline, and host/attempt limits instead of merely raising login timeout |
| DB connected through a proxy | Check login timeout across client/pool/proxy; latency may live at another layer |

There is no "always right" value like 3, 5, or 30 seconds for every project. Specific numbers must be measured in a production-like environment and tuned based on observations (percentile latency, failure rate, waiting thread count, pool saturation).

## 9. Handling errors when getConnection times out

### 9.1. Exceptions you may encounter

`DataSource.getConnection()` can throw `SQLException`. Depending on the driver/pool, the cause may be represented as:

| Exception or signal | Interpretation | Notes |
|---|---|---|
| `SQLTimeoutException` | A JDBC operation exceeded its timeout under the relevant mechanism | Can occur on connection or statement, not only login |
| `SQLTransientConnectionException` | Driver reports a transient connection error | Only a classification signal; **not enough** to prove every retry is safe |
| `SQLNonTransientConnectionException` | Connection error not expected to resolve just by immediate retry | May be configuration, environment, or non-transient failure |
| `SQLFeatureNotSupportedException` | JDBC feature is not supported | May occur when configuring login/network/query timeout |
| Other `SQLException` | Message, `SQLState`, and vendor code provided by the driver | Do not assume a single fixed subclass for all timeouts |

`SQLState` codes are usually inspected alongside the exception type and context. Class `08` relates to connection errors, though timeouts from a pool, DB, or driver may use different codes or return `null`. Do not write logic that only checks `SQLState.startsWith("08")` and concludes with certainty that it was a login timeout.

### 9.2. Logging actual connection acquisition time

For diagnosis, measure `getConnection()` duration separately from SQL duration:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;

public final class ConnectionTiming {
    private final DataSource dataSource;

    public ConnectionTiming(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void verifyConnection() throws SQLException {
        long startedNanos = System.nanoTime();

        try (Connection connection = dataSource.getConnection()) {
            long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedNanos);

            System.out.println(
                    "Acquired connection in " + elapsedMillis + " ms");

            // Connection obtained; controlled checks can run here.
        } catch (SQLException failure) {
            long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedNanos);

            System.err.printf(
                    "getConnection failed after %d ms,"
                    + " SQLState=%s, vendorCode=%d%n",
                    elapsedMillis,
                    failure.getSQLState(),
                    failure.getErrorCode());

            throw failure;
        }
    }
}
```

This is educational code; production environments should use a logger/metrics rather than `System.out` or `System.err`, and must not log URLs containing credentials, passwords, or sensitive access information.

**`System.nanoTime()`** is appropriate for measuring elapsed intervals; do not use `System.currentTimeMillis()` for reliable latency measurement because the system wall clock can be adjusted.

If acquiring a connection takes 7 seconds even though login timeout is reported as 5 seconds, what you need to do is **identify which stage is waiting** (pool, DNS, network, driver retries, authentication), rather than assuming Java ignores `DataSource.setLoginTimeout` in all cases.

### 9.3. Should you retry on timeout?

Do not retry in an infinite loop:

```java
// Avoid: immediate continuous retries put pressure on the DB/pool.
while (true) {
    try {
        return dataSource.getConnection();
    } catch (SQLException ignored) {
        // Bad: swallows every root cause.
    }
}
```

If the failure occurs **before obtaining a connection and before executing any SQL**, you may retry acquiring a connection after a backoff, with a bounded number of attempts and an overall deadline. However, if a service layer had already started a transaction earlier, or the error happened during a write/commit step, you must verify business state before retrying the entire operation.

For connection loss at `COMMIT` time, the transaction outcome may be uncertain: retrying an order creation or funds transfer without idempotency can write duplicates. Do not base retry decisions solely on the exception class being `SQLTransientException`.

## 10. When DataSource is used inside a transaction

### 10.1. Login timeout only matters when acquiring a connection

An explicit JDBC transaction typically looks like:

```text
getConnection()  <-- login/borrow/connect timeout may happen here
      |
setAutoCommit(false)
      |
PreparedStatement.executeUpdate()
      |
PreparedStatement.executeUpdate()
      |
commit()/rollback()
      |
close()
```

Once a `Connection` is acquired, `DataSource.setLoginTimeout` is not a "master clock" for `UPDATE` or `COMMIT` calls on that connection. Controlling subsequent steps requires other timeout mechanisms, application deadlines, and appropriate transaction policies.

### 10.2. Do not hold a connection while waiting on non-DB work

An anti-pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    // Slow HTTP wait is not bounded by login timeout.
    String remotePayload = callSlowRemoteService();
    // Only then run SQL.
}
```

This is an illustration; `callSlowRemoteService()` is application-defined. Unless an open transaction is required while reading another service, call and validate external data before acquiring a connection. Holding an idle connection while waiting on external networks increases the risk of pool exhaustion, which in turn causes other requests to block at `getConnection()`.

When multi-step DB operations must be atomic, the transaction orchestration layer should pass the **same Connection** into repositories; repositories should not open new connections on their own or change login timeout on each step.

## 11. Common configuration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `setLoginTimeout(5000)` as 5 seconds | Actually **5000 seconds** per the API unit | Pass `5` when you want 5 seconds |
| Treating `setLoginTimeout(0)` as always "infinite" | Overlooks potential system default timeouts | Understand `0` per the contract; pick a positive number when a limit is needed |
| Configuring `DriverManager.setLoginTimeout` while using a pooled DataSource | May have no effect on the DataSource | Configure the actual DataSource and pool |
| Only configuring login timeout, ignoring pool wait | Pool exhaustion can make requests wait a long time | Set a separate connection borrow timeout via the pool's API |
| Only configuring query timeout to prevent hanging on connection acquisition | `setQueryTimeout` has no effect before a statement is created | Limit the connection acquisition step separately |
| Treating `getLoginTimeout() == 5` as a guarantee of stopping at exactly 5 seconds | Driver/pool/network behave differently | Measure actual times and test network failures |
| Calling `setLoginTimeout` on every request | Shared configuration can be mutated concurrently | Configure once before use |
| Swallowing `SQLFeatureNotSupportedException` | Timeout mechanism may remain unconfigured | Fail-fast or use a verified alternative configuration |
| Forgetting to close Connection when testing connectivity | Connection leak, easy pool exhaustion | Use `try-with-resources` |
| Failing to close connection after query timeout | Leaves connection in a bad state or occupies the pool | Close/clean up per driver and transaction contracts |
| Misreading driver connect timeout units | Unexpectedly short/long waits | Document each driver's exact property name and unit |
| Retrying every SQLException continuously | Increases load, worsens outages | Classify errors, limit retries, and apply backoff |
| Using timeout as an authorization mechanism | Does not solve credential/permission errors | Manage secrets and DB permissions independently |
| Increasing timeouts to "hide" slow queries | Slow queries and resource exhaustion remain | Analyze SQL, indexes, pool, concurrency, and traces |

In particular, a larger login timeout value can keep request threads held longer without solving the underlying DB overload. Review pool limits, concurrency, slow queries, network settings, and server health.

## 12. Testing login timeout against a real DataSource

A unit test checking only the setter/getter is not enough. You need **integration tests** with the exact DataSource type, driver, connection pool, and database matching your deployment environment.

### 12.1. Test matrix

| Scenario | Controlled setup | What to observe |
|---|---|---|
| Valid configuration | `setLoginTimeout(5)` and `getLoginTimeout()` | Reported value, exception if unsupported |
| Normal connection path | DB ready, standard configuration | `getConnection()` faster than expected operational threshold |
| Database not listening at target address | Test environment with a port having no service | Error type and timing; may refuse immediately rather than waiting full timeout |
| Connection hangs during network setup | Simulate packet drop/firewall in test infrastructure | Actual enforcement limit of login/connect timeout |
| Authentication failure | Wrong credentials in test DB | Auth/permission error; do not treat merely as login timeout |
| Pool exhausted | Borrow all connections in test env, request one more | Pool borrow timeout, do not attribute everything to login timeout |
| Connection available in pool | Pool has valid idle connection | Borrow time is very short, no new login needed |
| Pool opens a new physical connection | Increase load until pool creates another connection | Interaction between pool timeout and driver connect/login timeout |
| Slow DB query | `SELECT` with controlled delay | Query timeout differs from login timeout |
| Slow `ResultSet` read | Return large data or slow network | Evaluate socket/network/deadline, not just login timeout |
| Configure after pool startup | Test in isolated environment | Whether setter takes effect, is rejected, or does not affect old connections |
| Driver does not support setter | Use test double or appropriate implementation | Clear startup failure or verified fallback |
| Startup with multiple DataSources | Different configurations for DB A and DB B | Each DataSource gets expected timeout; no cross-talk |
| Connection loss around commit | Fault injection on test transaction | No blind write retries; reconciliation possible |

**Do not require measured time to be 5.000 seconds ± a few milliseconds.** Scheduling, DNS, network, pool, and driver differences cause jitter; what must be verified is that duration stays within operational bounds with suitable tolerance and exceptions are classified/logged accurately.

### 12.2. What do unit tests and integration tests check?

- **Unit tests:** verify code passes the **correct number of seconds**, configures before repositories are called, does not swallow setter exceptions, does not log secrets, and detects when `getLoginTimeout()` mismatches.
- **Integration tests:** verify the driver/pool enforces wait bounds during slow connections, pool exhaustion, or interrupted connections. Observe connection acquisition time, pool state, waiting thread count, `SQLException` type, and subsequent recovery.
- **Load tests:** measure when concurrent requests exceed connection capacity, ensuring no retry storms occur and request timeouts align.

Do not intentionally block production networks to test timeouts. Use isolated environments and controlled fault-injection tools so users are not affected.

### 12.3. Hands-on exercise example

Prepare a `DataSource` from a driver or connection pool in your project:

1. Call `JdbcDataSourceSetup.configureLoginTimeout(ds, 5)` at startup and record `getLoginTimeout()`.
2. Write a repository that acquires a connection via `ds.getConnection()`, using `try-with-resources`, and a `PreparedStatement` with `setQueryTimeout(3)`.
3. Measure `getConnection()` and `executeQuery()` durations separately using `System.nanoTime()`; compare under normal conditions.
4. Using a test DB environment, simulate an immediately refused connection; observe why the call can fail **before** 5 seconds.
5. Create an unresponsive network scenario safely; check actual timeout and identify the setter's limits.
6. If using a pool, hold all connections and try borrowing one more. Record the pool timeout and distinguish it from login timeout.
7. Run a slow query after acquiring a connection: verify that query timeout and login timeout **are not the same mechanism**.
8. Test the error when a driver does not support a timeout API; define fail-fast handling or a documented driver configuration alternative.
9. In a test transaction, observe rollback and connection closing when `SQLException` occurs; do not assume a timeout during commit guarantees rollback.

## 13. Deployment checklist and conclusion

Before putting login timeout configuration into a real JDBC application, verify:

- **Right API:** does the system use `DataSource` or `DriverManager`? For DataSource, configure via `setLoginTimeout(int seconds)` on the exact effective object.
- **Right unit:** the standard setter uses **seconds**; do not confuse with milliseconds of pool/driver properties or `Connection.setNetworkTimeout(...)`.
- **Right timing:** configure before acquiring connections and before starting the pool if the implementation requires it.
- **Right scope:** set pool borrow timeout, driver connect/socket timeout, query timeout, and request deadline separately when needed.
- **Right support checks:** check `SQLException`/`SQLFeatureNotSupportedException`, read `getLoginTimeout()`, then test real scenarios.
- **Right resource management:** use `try-with-resources`, do not hold connections longer than needed, and do not skip rollback when multi-step operations fail.
- **Right error policy:** distinguish pre-SQL connection acquisition failures from connection loss after sending writes or during commit.
- **Right observability:** measure latency, SQLState, vendor code, pool saturation, and retry status; never log credentials.
- **Right business fit:** timeouts should be shorter than the request time budget yet sufficient for normal connection behavior in the environment.

**Key takeaway:** `DataSource.setLoginTimeout` is the standard JDBC starting point to limit the wait time for **establishing a connection**, but it is not a "master timeout switch for all database operations". Good configuration always combines the right timeout layers across **DataSource, connection pool, driver, statement, and application deadline**, then verifies behavior in the actual deployment environment.
