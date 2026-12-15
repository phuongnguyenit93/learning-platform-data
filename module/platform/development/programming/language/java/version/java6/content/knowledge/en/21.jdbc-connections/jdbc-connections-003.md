# DriverManager, DataSource, and Where to Manage JDBC Connection Configuration in Java

## 1. Design Problem: Opening Connections and Managing Configuration Are Two Different Responsibilities

In Java 17+, JDBC provides standard interfaces for applications to execute SQL through `java.sql.Connection`. Two common paths to obtain a connection are:

- **`java.sql.DriverManager.getConnection(...)`:** accepts a JDBC URL and user/credentials, and asks a registered JDBC driver to create a connection. This is a **static** API.
- **`javax.sql.DataSource.getConnection()`:** the application calls **a pre-configured connection factory object**. `DataSource` is an **interface**, not a concrete driver class.

According to the Java SE 25 Javadoc, **`DataSource` is the preferred way** when an application needs database connections. `DriverManager` remains valid, is **not deprecated**, and works very well in small applications, one-off tools, or inside an infrastructure layer.

**Configuration and operational** questions are not solved simply by renaming the API:

1. Where do the JDBC URL, host, port, database, user, secret, and TLS settings come from?
2. Who creates the `DataSource`/connection pool and owns its lifecycle?
3. Should a repository be allowed to read `System.getenv` itself, decide the URL, and create a pool per request?
4. Who is responsible for closing the `Connection`? Who closes the pool when the application shuts down?
5. How do login timeout, pool acquisition timeout, network timeout, and query timeout differ?
6. How do you test logic without a database, while still having integration tests against a real driver/database?

**Practical rule:** Create and configure `DataSource` at the **application bootstrap/composition root** or framework/container; inject it into business code. Each request or unit of transaction borrows a `Connection` and closes it with `try-with-resources`. The connection pool owner manages pooling, secrets, reload/rotation, and shutdown.

## 2. Exact Comparison of `DriverManager` and `DataSource`

| Attribute | `DriverManager` | `DataSource` |
| --- | --- | --- |
| Java API | `java.sql.DriverManager` | `javax.sql.DataSource`, in module `java.sql` |
| Nature | Static class managing JDBC drivers | Interface describing a factory providing `Connection` |
| Common call | `DriverManager.getConnection(url, user, password)` | `dataSource.getConnection()` |
| Configuration | Passed into each call or encapsulated by a factory/facade | Bound to a pre-configured `DataSource` instance |
| Driver selection | `DriverManager` picks among available `java.sql.Driver`s | Vendor `DataSource`, pool, or container chooses how to create connections |
| Default pooling | **No** standard connection pool provided by `DriverManager` | **Not guaranteed by the interface**; may be provided by a pool implementation |
| Concrete code coupling | Easy to leak URL/user into business code if called directly | Repository depends only on the interface and receives it via injection |
| Environment config changes | Must be managed where arguments are constructed | Configured at bootstrap; repository uses the same contract |
| Lifecycle | `Connection` closed by caller | `Connection` closed by caller; pool owner closes pool if supported |
| When to use? | CLI, migration tools, smoke tests, demos, low-level infrastructure layers | Server applications, jobs, multiple repositories, long-lived configuration management |
| Testing | Can be faked, though static calls require a wrapper | Easy to inject fake/real `DataSource` in tests |

**`javax.sql.DataSource` remains the standard name in modern Java SE**: it is not `jakarta.sql.DataSource`. Even when using Jakarta EE or modern frameworks, this JDBC interface still resides in the JDK's `java.sql` module.

### Connection Flow

~~~text
DriverManager branch:
    Application/CLI
       -> DriverManager.getConnection(url, credentials)
          -> Select matching JDBC Driver
             -> Connection

DataSource branch:
    Config/Secrets -> Bootstrap/DI/Container
                         -> Create and hold DataSource/Pool
                            -> Inject into Repository
                               -> dataSource.getConnection()
                                  -> JDBC work
                                     -> connection.close()
                                        -> if pooled: return to pool
~~~

**`DataSource` is not automatically a pool.** A basic `DataSource` may open a new physical connection every time. A pooling-capable `DataSource` returns a logical connection managed by the pool/driver; closing typically marks the end of the borrow and returns the connection to the pool.

## 3. Using `DriverManager` Properly

In a small utility, you can use:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public final class ConnectionCheck {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("DB_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");
        if (url == null || user == null || password == null) {
            throw new IllegalStateException("Missing connection configuration");
        }

        try (Connection c = DriverManager.getConnection(url, user, password)) {
            System.out.println("Connection established: " + !c.isClosed());
        }
    }
}
~~~

This is a **compilable Java file**, though **running it successfully requires a real JDBC driver JAR**, a database endpoint, DB credentials, and valid environment variables. The example has no fixed stdout because it depends on the environment. Store passwords in a secret manager or the platform's environment-secret provisioning mechanism; the sample code **contains no real secrets** and does not log secrets.

### How Are JDBC Drivers Loaded?

JDBC 4+ has a **service-provider mechanism**. A modern JDBC driver typically packages the service descriptor `META-INF/services/java.sql.Driver` inside its JAR; `DriverManager` can discover the driver via `ServiceLoader` when the driver is present in the appropriate loading context. Therefore, the advice that "every JDBC application must call `Class.forName("vendor.Driver")`" is outdated for most current drivers.

However, **auto-discovery cannot replace the dependency**. If the driver artifact is missing at runtime, or the class/module loader cannot see the driver, passing a valid `jdbc:...` URL still cannot open a connection.

The Javadoc also notes that `DriverManager` initializes **lazily** and driver discovery depends on the classloader context at initialization. In application servers and plugin classloaders, visibility and lifecycle must be managed. A driver that registers itself with `DriverManager` may need to be deregistered appropriately upon plugin hot-unload to avoid retaining classloader references; do not deregister a driver that other requests still use.

### Overloads and Credentials

~~~java
Connection c1 = DriverManager.getConnection(url, user, password);

Properties properties = new Properties();
properties.setProperty("user", user);
properties.setProperty("password", password);
Connection c2 = DriverManager.getConnection(url, properties);
~~~

This is an **illustrative snippet inside a method** where `url`, `user`, `password` already exist, requiring imports for `Properties`, `Connection` and handling `SQLException`. Both `c1` and `c2` must be closed in real applications, preferring try-with-resources.

**Do not put `user/password` in both the URL and `Properties`**: according to the `DriverManager` Javadoc, precedence when a property is supplied twice is **implementation-defined**. Avoid placing secrets in URLs/command lines if the driver supports separate credential channels, because URLs are easily logged or printed in exceptions and metrics.

## 4. `DataSource` Is the Contract for Repositories and Services

Key methods of the interface:

~~~java
Connection getConnection() throws SQLException;
Connection getConnection(String username, String password) throws SQLException;
~~~

A repository using constructor injection:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

public final class ItemRepository {
    private final DataSource source;

    public ItemRepository(DataSource source) {
        this.source = source;
    }

    public Optional<String> findTitle(long id) throws SQLException {
        String sql = "SELECT title FROM items WHERE id = ?";
        try (Connection connection = source.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                        ? Optional.ofNullable(rows.getString(1))
                        : Optional.empty();
            }
        }
    }
}
~~~

This class **compiles on Java 17**, though running the SQL requires an `items` table and a real database `DataSource`. Its purpose is to demonstrate dependency inversion: the repository **does not need to know** the JDBC URL, password, driver class, pool size, or cloud region. `PreparedStatement` uses the `?` parameter rather than concatenating input values into SQL.

When switching DB vendors, repository code may still need adjustments for SQL dialect or schema; **`DataSource` does not make SQL completely portable by itself**.

### Three Implementation Categories Noted by Javadoc

1. **Basic `DataSource`:** issues a standard `Connection`.
2. **Pooling-capable `DataSource`:** issues logical connections participating in a pool managed by a middle-tier/connection-pool manager.
3. **Distributed transaction `DataSource`:** integrates with a distributed transaction manager, typically also using pooling.

Additional interfaces such as `ConnectionPoolDataSource` and `XADataSource` exist so connection/transaction infrastructure can interact with drivers, while repositories mostly only need `DataSource`.

**`DataSource` does not extend `AutoCloseable`**, and has no `close()` method in the interface. Pool implementations like `HikariDataSource` may provide `close()`; only the bootstrap/container manages closing the pool according to its lifecycle. Never close the pool on every repository request.

## 5. Where to Manage Configuration: Bootstrap / Composition Root

A maintainable design:

~~~text
       Deployment config / Secret Manager
             |
             v
    DbSettings validated once
             |
             v
      Application bootstrap / DI
             |
             v
    Vendor DataSource or Pool
             |
             +---- ItemRepository
             +---- InvoiceRepository
             +---- ReportingJob
                     |
                     v
             Short-lived borrowed JDBC Connection
~~~

The **composition root** is where the application object graph is constructed: reading config, retrieving secrets, validating options, creating the `DataSource`, injecting into services, and registering cleanup. It can be a Java SE `main`, framework startup/beans, or application server resource configuration.

### Where Should Each Configuration Item Live?

| Information type | Preferred management location |
| --- | --- |
| JDBC URL, host, DB name, port | Deployment config / environment-specific config / config service |
| Username, password, access token, DB certificate private key | Secret manager / secret provisioning with explicit access control |
| TLS mode, trust store, certificate verification | Audited deployment security configuration |
| Pool maximum size, minimum idle, max lifetime | App bootstrap/framework pool configuration |
| Pool acquisition timeout, connection/login timeout, socket timeout | Centralized config, set at the right driver/pool level |
| JNDI resource name or DataSource bean | Application/container configuration |
| Schema migrations | Separate deployment process, versioned with an appropriately privileged DB role |
| Metrics, connection validation query/strategy | Monitoring/health configuration |

Do not let individual repositories call `System.getenv("DB_URL")` and create drivers/pools inside each method. That makes switching environments hard, testing hard, scatters secrets, and easily spawns unintended multiple pools.

### Typed Config at Startup

~~~java
import java.util.Objects;

record DbSettings(String url, String user, String password) {
    DbSettings {
        Objects.requireNonNull(url);
        Objects.requireNonNull(user);
        Objects.requireNonNull(password);
        if (!url.startsWith("jdbc:")) {
            throw new IllegalArgumentException("DB_URL must be a JDBC URL");
        }
    }

    static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration " + key);
        }
        return value;
    }

    static DbSettings load() {
        return new DbSettings(
                requiredEnv("DB_URL"),
                requiredEnv("DB_USER"),
                requiredEnv("DB_PASSWORD"));
    }
}
~~~

This is a **record to place in an appropriate Java file**; it has no standalone `main`. Checking the `jdbc:` prefix is only simple validation. Production must validate **hosts/databases against an allowlist/permitted environment**, TLS options, driver-specific connection parameters, and DB roles. If the system uses passwordless identity-based authentication, the record structure must adapt to that protocol.

**Environment variables do not automatically turn into a secure secret vault.** They can leak through deployment manifests, process debugging, support dumps, or log configuration if permissions are misconfigured. Prefer the platform's secrets API and access controls, supply secrets at startup, and do not log `DbSettings` when it holds passwords. When rotating credentials, a policy to refresh/drain/recreate the pool and physical connections is needed; changing an environment value at runtime does not guarantee the pool updates itself.

### JNDI/DI and App Server Environments

A `DataSource` provided by an application server can be looked up via JNDI:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource source = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/AppDb");
~~~

This snippet **only illustrates usage inside a method**, requires handling `NamingException`, and requires the container to configure the name `java:comp/env/jdbc/AppDb`. A standalone application does not automatically have that JNDI resource. Beyond JNDI, Spring, Micronaut, Quarkus, and DI containers can create/inject `DataSource` via their own configuration; repository code still keeps its constructor accepting `DataSource`.

**Ownership matters:** If the container manages the pool, the application normally **does not** close that pool outside the container's lifecycle. If the application creates the pool itself, the bootstrap must register close on shutdown and avoid creating pools at request scope.

## 6. Complete Java 17+ Program, Without a Real Database

This example separates the two connection-acquisition approaches using a **fake JDBC driver** that compiles and runs on **plain JDK**, opens no sockets, and **cannot run real SQL**. It illustrates the interfaces, passing configuration, closing connections, and the fact that `DataSource` does not pool by default.

`DriverManager` is registered with `DemoDriver` to serve one `getConnection` call. `ConfiguredDataSource` is a **basic** `DataSource` that stores configuration and calls `Driver.connect` directly (bypassing `DriverManager`), demonstrating that the `DataSource` interface neither requires `DriverManager` nor includes pooling.

Create **`JdbcConfigDemo.java`** with the full content:

~~~java
import java.io.PrintWriter;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.DriverPropertyInfo;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class JdbcConfigDemo {
    record DbConfig(String url, String user, String password) {
        DbConfig {
            Objects.requireNonNull(url);
            Objects.requireNonNull(user);
            Objects.requireNonNull(password);
        }
    }

    static final class DemoDriver implements Driver {
        final AtomicInteger opened = new AtomicInteger();
        final AtomicInteger closed = new AtomicInteger();

        @Override public boolean acceptsURL(String url) {
            return url != null && url.startsWith("jdbc:demo:");
        }

        @Override public Connection connect(String url, Properties properties)
                throws SQLException {
            if (!acceptsURL(url)) return null;
            if (!"reader".equals(properties.getProperty("user")))
                throw new SQLException("Demo user not accepted");
            int id = opened.incrementAndGet();
            AtomicBoolean isClosed = new AtomicBoolean();
            return (Connection) Proxy.newProxyInstance(
                    Connection.class.getClassLoader(),
                    new Class<?>[] {Connection.class},
                    (proxy, method, args) -> switch (method.getName()) {
                        case "toString" -> "demo-connection-" + id;
                        case "close" -> {
                            if (isClosed.compareAndSet(false, true)) closed.incrementAndGet();
                            yield null;
                        }
                        case "isClosed" -> isClosed.get();
                        case "isValid" -> !isClosed.get();
                        default -> throw new SQLFeatureNotSupportedException(
                                "Only connection lifecycle is simulated");
                    });
        }

        @Override public DriverPropertyInfo[] getPropertyInfo(String url, Properties info) {
            return new DriverPropertyInfo[0];
        }
        @Override public int getMajorVersion() { return 1; }
        @Override public int getMinorVersion() { return 0; }
        @Override public boolean jdbcCompliant() { return false; }
        @Override public Logger getParentLogger() {
            return Logger.getLogger("demo.jdbc");
        }
    }

    static final class ConfiguredDataSource implements DataSource {
        private final DbConfig config;
        private final Driver driver;
        private int loginTimeout;
        private PrintWriter logWriter;

        ConfiguredDataSource(DbConfig config, Driver driver) {
            this.config = config;
            this.driver = driver;
        }

        @Override public Connection getConnection() throws SQLException {
            return getConnection(config.user(), config.password());
        }

        @Override public Connection getConnection(String user, String password)
                throws SQLException {
            Properties properties = new Properties();
            properties.setProperty("user", user);
            properties.setProperty("password", password);
            Connection connection = driver.connect(config.url(), properties);
            if (connection == null) throw new SQLException("Driver rejected URL");
            return connection;
        }

        @Override public int getLoginTimeout() { return loginTimeout; }
        @Override public void setLoginTimeout(int seconds) {
            if (seconds < 0) throw new IllegalArgumentException("seconds < 0");
            loginTimeout = seconds;
        }
        @Override public PrintWriter getLogWriter() { return logWriter; }
        @Override public void setLogWriter(PrintWriter writer) { logWriter = writer; }
        @Override public Logger getParentLogger() {
            return Logger.getLogger("demo.jdbc");
        }
        @Override public boolean isWrapperFor(Class<?> type) {
            return type.isInstance(this);
        }
        @Override public <T> T unwrap(Class<T> type) throws SQLException {
            if (type.isInstance(this)) return type.cast(this);
            throw new SQLException("Not a wrapper for " + type.getName());
        }
    }

    public static void main(String[] args) throws SQLException {
        DbConfig config = new DbConfig("jdbc:demo:local", "reader", "test-only");
        DemoDriver driver = new DemoDriver();
        DriverManager.registerDriver(driver);
        try {
            try (Connection connection = DriverManager.getConnection(
                    config.url(), config.user(), config.password())) {
                System.out.println("DriverManager -> " + connection);
            }

            DataSource source = new ConfiguredDataSource(config, driver);
            try (Connection connection = source.getConnection()) {
                System.out.println("DataSource -> " + connection);
            }

            System.out.println("connections opened: " + driver.opened.get());
            System.out.println("connections closed: " + driver.closed.get());
            System.out.println("pool built in: no");
        } finally {
            DriverManager.deregisterDriver(driver);
        }
    }
}
~~~

Run with JDK **17 or newer**, in the directory containing the file:

~~~bash
javac --release 17 JdbcConfigDemo.java
java JdbcConfigDemo
~~~

**Exact stdout**, compiled and run on **OpenJDK 24.0.2** with `--release 17`:

~~~text
DriverManager -> demo-connection-1
DataSource -> demo-connection-2
connections opened: 2
connections closed: 2
pool built in: no
~~~

### Why Do These Lines Appear?

- `DbConfig` groups URL, user, and password. The data `"test-only"` is strictly for simulation; **never** hardcode production passwords.
- `DemoDriver` implements `java.sql.Driver`. It uses `Proxy` to build a fake `Connection` supporting `toString`, `close`, `isClosed`, and `isValid`; other JDBC operations throw `SQLFeatureNotSupportedException`. This is not a real SQL database driver.
- `DriverManager.registerDriver(driver)` intentionally registers the fake driver. Modern vendor drivers are normally auto-discovered from the JDBC SPI JAR without application code calling `registerDriver`.
- `ConfiguredDataSource` implements the `DataSource` interface and calls the driver directly, so there is no pool. Two independent connections are created for the two calls.
- `try-with-resources` ensures `close` is called on both connections. Counters `opened=2`, `closed=2` confirm no close was missed in the test scenario.
- `deregisterDriver` in `finally` only cleans up the global registration the demo itself created; never deregister a driver that other consumers are still using.
- `ConfiguredDataSource.setLoginTimeout(...)` in the example **only stores the setting** and does not enforce timeouts: the fake driver has no network. Do not use the demo class as a production `DataSource`.
- `jdbcCompliant() == false` reflects that the fake driver does not provide complete JDBC behavior.

## 7. Creating a Production DataSource: Driver, Pool, and Lifecycle

A vendor JDBC driver may provide a basic `DataSource`; a pool library like **HikariCP** or an application server provides a pooling-capable `DataSource`. **Both HikariCP and the vendor JDBC driver are external dependencies outside Java SE**; add runtime-compatible versions in Maven/Gradle and test against the corresponding database.

Snippet **illustrating** how to bootstrap a HikariCP pool (not runnable standalone without dependencies, configuration, and a real DB):

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(settings.url());
config.setUsername(settings.user());
config.setPassword(settings.password());
config.setMaximumPoolSize(8);
config.setConnectionTimeout(3_000); // Wait time to borrow a connection (ms).

try (HikariDataSource pool = new HikariDataSource(config)) {
    try (Connection connection = pool.getConnection()) {
        // Execute JDBC work.
    }
}
// Only the bootstrap owner closes the pool; do not create/close a pool per request.
~~~

The `settings` variable here is validated configuration holding secrets from a trusted component. In a long-lived server, the `DataSource`/pool lives until **application shutdown**, not inside each request's try-with-resources block. A pool may maintain background threads and multiple physical connections: recreating it continuously **defeats the purpose of pooling**.

### Larger Pool Size Is Not Better

If there are 6 application replicas and each pool has at most 15 physical connections, that system alone can consume **90 DB connections**, excluding migrations, admin tools, and other services. Pool sizing must account for the DB's `max_connections`, concurrency, query latency, transaction duration, replica count, and headroom during rolling deploys.

An oversized pool can overload the DB. Observe **active/idle/pending connections**, acquisition wait, timeout rates, DB CPU/locks, and slow queries to tune it. When latency is high, pool size is only part of the diagnosis; optimizing SQL and transaction duration can matter far more.

### Is `DataSource.getConnection(user,password)` a Per-User Pool?

No. Pooled `DataSource` implementations are usually configured for a single account/credential set. The two-argument overload may be restricted, unsupported, or subject to implementation-specific policy. Do not use one pool to swap accounts per request without an isolation design. When multi-tenant databases/roles require separation, create datasources/pools per permitted scope or use proper database-supported mechanisms.

## 8. Four Timeouts You Must Distinguish

| Layer | API / config | Meaning |
| --- | --- | --- |
| **Pool acquisition** | Hikari `connectionTimeout` or container borrow timeout | Maximum wait to acquire an idle connection from the pool |
| **Login/connection establishment** | `DataSource.setLoginTimeout(seconds)` / `DriverManager.setLoginTimeout(seconds)` | Wait time for connection/login establishment per driver |
| **Network** | Driver-specific connect/socket timeouts; `Connection.setNetworkTimeout(...)` when supported | TCP connect, network read/write, hung network situations |
| **SQL execution** | `Statement.setQueryTimeout(seconds)`, database statement timeout | SQL execution duration per driver/database |

`DriverManager.setLoginTimeout` is a **static/process-wide** setting, not a per-repository-request timeout. `DataSource.setLoginTimeout` likewise **does not** mean every query times out after that many seconds. Pool borrowing timeout, TCP connect timeout, and query timeout must be configured separately per driver/pool.

Query timeout example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT title FROM items WHERE id = ?")) {
    statement.setQueryTimeout(4);
    statement.setLong(1, itemId);
    try (ResultSet rows = statement.executeQuery()) {
        // Read results here; ResultSet is also closed.
    }
}
~~~

This is an **illustrative snippet inside a method** with `dataSource` and `itemId` already present. It requires JDBC imports and `SQLException` handling. Do not treat statement timeout as an absolute **hard deadline** for every kind of network failure; test against your real driver and database.

When a pool runs out of connections, a pool borrow timeout can occur **before any query is even attempted**. When the DB is temporarily down, the driver may throw a connection error. Distinguish them in logs/metrics and retry policies.

## 9. Closing Connections, Transactions, and Pooling

A `Connection` must have **clear ownership scope**. Each request or job borrows a connection, runs SQL, and closes it. With a pool, `Connection.close()` usually returns the **logical handle** to the pool; with non-pooled connections, close usually frees the **physical** resource.

~~~text
Request A  -> DataSource.getConnection() -> logical connection A -> close()
Request B  -> DataSource.getConnection() -> logical connection B -> close()
                                  |
                         Pool reuses physical connections
                                  |
Application shutdown -> pool owner closes pool once
~~~

Do not store a `Connection` as a singleton field in a repository shared across multiple threads. The pooled `DataSource` is the long-lived object; each `Connection` should be short-lived. If a `Connection` holds transaction state, isolation level, schema, or session variables, the pool must reset them before reuse depending on its implementation; the application must avoid accidentally leaking session state.

Transaction example using the same `Connection`:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Execute PreparedStatements belonging to the same transaction.
        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
        throw ex;
    }
}
~~~

This is an **illustrative snippet**, requiring `dataSource` in the method and handling `SQLException`. Frameworks with a transaction manager manage boundaries; when using a framework, do not manually commit/rollback underneath it on a per-repository whim. If transaction rollback fails, the example preserves the original exception and calls `addSuppressed` for the rollback failure.

### When Should the Pool Be Closed?

- **Application-created pool:** close at application shutdown after stopping new work and draining in-flight requests within a deadline.
- **Container-managed `DataSource`:** the container/framework manages the pool; application code only closes the `Connection`s it borrows.
- **Basic `DataSource`:** the interface has no `close()`; check vendor docs to see if resources need cleanup.
- **Never** create a `HikariDataSource` inside every HTTP handler and close it right after the query; doing so can churn physical DB connections and threads.

## 10. Security: DB Connections Are a Data-Access Boundary

A JDBC system needs more than just "being able to connect":

- **Least privilege:** read, write, and migration/schema-owner accounts should have separate permissions as required by the business. Do not run the backend as DB superuser when only `SELECT`/`INSERT` are needed.
- **Secrets:** fetch credentials from a secret manager/orchestrator; never commit them into source, Docker images, or public configs. Restrict read access to logs/support dumps/CI variables.
- **Do not place real passwords in the JDBC URL** if the driver has separate credential fields; do not log full config objects/`Properties` or exceptions containing secrets.
- **TLS with server identity verification:** verify CA/trust store and hostname/certificate according to the driver. Enabling encryption while disabling verification is not a safe production configuration.
- **Do not accept arbitrary URLs from users.** JDBC URLs can point to hosts/databases outside allowed boundaries; source endpoints from trusted deployment config, validate allowlists, and verify vendor-specific properties.
- **Parameterized SQL:** `PreparedStatement` avoids concatenating input values directly into SQL. Using a pool does not protect against SQL injection.
- **Credential rotation:** when changing secrets, refresh/drain/recreate physical connections/pools as supported; do not expect a runtime environment variable change to update all active sessions automatically.
- **Tenant isolation:** define account/schema/connection scope; do not leave tenant A's session-level state behind when a connection is returned and later borrowed by tenant B.
- **No secret logging:** pool metrics should use sanitized pool/DB role names; avoid printing `Connection.toString()` if a vendor includes URL/parameters.
- **Resource exhaustion:** bound pool size, acquisition waiting, retry rates, and total connections across all replicas; DB connection limits are finite resources.

### Do Not Retry Indefinitely on Connection Errors

`SQLException` may indicate wrong user/password, wrong DB host, broken TLS config, network interruption, missing permissions, or an overloaded DB. Retries should inspect SQLState/vendor code or driver-supported transient error classes, with **backoff**, retry limits, and clear deadlines. Especially for write transactions, losing the response after commit leaves the caller unsure whether the DB applied the operation: blind retries can cause **duplicate writes**. A pool reconnecting a physical connection automatically does not make a business transaction idempotent.

## 11. Testing at the Right Layer: Unit, Integration, Operational

### Unit Tests

Because a repository takes a `DataSource` in its constructor, you can inject a fake/mock `DataSource` to verify that requests always close connections, handle exceptions, and pick branches. However, mocking fleets of `Connection`, `PreparedStatement`, and `ResultSet` does not prove the SQL is accepted by a real DB.

The `JdbcConfigDemo` program in section 6 is a **unit-style demonstration of API and lifecycle**, not a test of SQL, authentication, sockets, TLS, pooling, or transaction isolation. The line `pool built in: no` is a **conclusion about the demo implementation**, not a claim that all `DataSource`s lack pools.

### Integration Tests

For real SQL paths, use a dedicated test DB (such as an ephemeral database container) with the same JDBC driver/dialect expected in production. Key scenarios:

1. Driver dependency at runtime, valid URL/hostname/TLS, and clear error reporting when the driver is missing.
2. `DataSource` opens connections, executes real queries, and closes resources on all code paths.
3. Wrong username/secret; role lacking permissions; read-only database or missing schema.
4. Pool acquire/release, maximum size, timeout when pool is full, and leak detection.
5. Transaction commit, rollback, proper isolation, connection/session reset.
6. Network errors, DB restart/failover, credential rotation, stale connections.
7. High concurrent load across requests; total connections across replicas within DB limits.
8. Shutdown/drain without leaking connections or background threads.
9. Separate test/prod environment configs; never use production secrets in CI.
10. Observability of acquisition latency and failed connections without logging secrets.

### Metrics to Monitor

Active/idle/total/pending connections, pool acquisition latency, connection creation failures, pool timeouts, slow queries, transaction duration, database `max_connections` usage, and retry rates. If the pending queue grows continuously, increasing pool size is not necessarily the answer: the bottleneck may be SQL, locks, CPU, network, or transactions holding connections too long.

## 12. Common Mistakes and Misconceptions

| Misconception | Reality / how to fix |
| --- | --- |
| "`DriverManager` is deprecated." | No; it is still supported, while `DataSource` is recommended for application design |
| "`DataSource` always includes a pool." | No; only pooling implementations provide reuse mechanisms |
| "`DataSource` is a class created with `new DataSource()`." | It is an interface; use an implementation |
| "Modern Java uses `jakarta.sql.DataSource`." | Java SE JDBC still uses `javax.sql.DataSource` |
| "You always need `Class.forName` to load a JDBC driver." | JDBC 4+ driver JARs usually have service discovery; verify runtime classloader |
| "Closing a `Connection` closes the whole pool." | When pooled, it usually returns the logical connection to the pool; the owner closes the pool on shutdown |
| "Every `DataSource` has a `close` method." | The interface has no `close`; pool implementations may support it |
| "Creating a pool per request is safer." | Wastes resources and defeats pooling; create pools at application scope |
| "Just setting `setLoginTimeout` prevents SQL from hanging." | Query/network/acquisition/login timeouts are separate layers |
| "The higher the pool size multiplier, the better." | Total connections across replicas can exceed DB capacity |
| "`Connection` can be shared across all threads." | Causes transaction state/thread safety bugs; borrow per unit of work |
| "DB config belongs inside the repository." | Centralize in bootstrap/framework, inject `DataSource` |
| "Environment variables automatically protect passwords." | Secrets provisioning, permissions, and logging must still be controlled |
| "Updating an environment variable makes the pool re-read it immediately." | A lifecycle/rotation plan for the pool and physical sessions is required |
| "Putting user/password in both URL and `Properties` has a standard precedence." | Precedence is implementation-defined; supply them in one place only |
| "JNDI is always available in Java CLI apps." | Requires a configured naming environment/application server |
| "One pool with per-request credentials always works." | Implementation-dependent; pools usually share a single auth identity |
| "Every `SQLException` should be retried." | Classify errors, use backoff, deadlines, idempotency, and transaction semantics |
| "The fake Driver example tests production SQL." | It only illustrates API/config/closing without a real DB |

## 13. Choosing the Right Tool by Scenario

| Scenario | Appropriate approach |
| --- | --- |
| Small CLI performing a single DB task | `DriverManager.getConnection` and try-with-resources |
| Multi-request web backend, job workers | Inject `DataSource` managed by bootstrap/framework |
| Want connection pooling | Use a pool implementation or container-managed `DataSource`, not just a basic interface |
| Spring/Micronaut/Quarkus | Use the framework's `DataSource` bean/config and lifecycle |
| Jakarta EE server | Use a container-managed `DataSource`, typically via JNDI/DI |
| Multiple DB roles/tenants | Separate `DataSource`/pools per role or isolation policy |
| Unit tests without a DB | Inject a fake `DataSource` or narrow service interface |
| SQL integration tests | Temporary real database, exact driver, schema migrations |
| Environments requiring secrets rotation | Secret provider + pool refresh/drain or restart per policy |
| Distributed transactions across multiple resources | Transaction manager/XA infrastructure when truly required; do not assume a basic `DataSource` supports it |

## 14. Self-Check

1. **Is `DriverManager` obsolete on Java 17+?** No; it remains valid, while `DataSource` is usually better suited for applications needing abstraction and DI.
2. **Which package is `DataSource` in?** `javax.sql` in module `java.sql`, not `jakarta.sql`.
3. **Does `DataSource.getConnection()` always reuse physical connections?** No; it depends on the pooling implementation.
4. **Why does a repository accept `DataSource` via its constructor?** Avoids coupling to URLs, secrets, and pool vendors; easy to test and swap configuration.
5. **Who should read `DB_URL/DB_PASSWORD`?** The composition root, framework bootstrap, or a trusted config/secret injection layer.
6. **When should a `Connection` be closed?** After each unit of work/transaction, best done with try-with-resources.
7. **When should the pool be closed?** When the application owner shuts down; not on every request.
8. **Is `Class.forName` mandatory for modern drivers?** Normally no, thanks to JDBC 4+ service discovery; dependency/visibility are still required.
9. **Does `setLoginTimeout` govern `SELECT` queries?** No; query timeouts and separate driver/network config are required.
10. **Why not embed passwords in the URL?** Reduces risk of leaking via logs/diagnostics and avoids ambiguity with `Properties`.
11. **6 replicas × pool max 15 equals how many potential connections?** 90 connections for that system, not counting other consumers.
12. **What does `JdbcConfigDemo` demonstrate?** Two ways of supplying a `Connection`, close lifecycle, and that `DataSource` does not pool by itself; it does not verify real SQL.
13. **Is using a single connection as a singleton for all requests fine?** No; sharing session/transaction state is dangerous.
14. **If changing DBs, might the repository need changes?** The interface can stay, though SQL dialect/schema may still need updates.
15. **Why is retrying `SQLException` infinitely dangerous?** There are permanent errors, it can overload the DB, and there is a risk of duplicate writes when commit status is unclear.
16. **When a container manages a JNDI `DataSource`, who closes the pool?** The container per its lifecycle; the application closes borrowed `Connection`s.

## 15. Official References, Still Applicable

- [Java SE 25 — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/javax/sql/DataSource.html): preferring `DataSource`, basic/pooling/distributed implementations, `getConnection`, login timeout.
- [Java SE 25 — java.sql.DriverManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/DriverManager.html): driver service discovery, `getConnection` overloads, and property precedence.
- [Java SE 25 — java.sql.Driver](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Driver.html): `connect`, `acceptsURL`, and the JDBC driver contract.
- [Java SE 25 — java.sql.Connection](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Connection.html): `close`, `AutoCloseable`, transactions, and network timeout.
- [Java SE 25 — javax.sql package](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/javax/sql/package-summary.html): `DataSource`, `ConnectionPoolDataSource`, `XADataSource`.
- [Java SE 25 — java.sql.Statement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Statement.html): query timeout API.
- [Java SE 25 — java.sql.SQLException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, chained exceptions.
- [HikariCP — official source/configuration](https://github.com/brettwooldridge/HikariCP): example of an external pooling library outside the JDK and `HikariDataSource` lifecycle.

**Remember:** `DriverManager` is the direct path for **a driver to open a connection**; `DataSource` is the **injectable connection-providing** interface; **configuration, secrets, pooling, and lifecycle** belong in bootstrap/container. Repositories only need `DataSource` and to close `Connection`s promptly. Choose the API for the context — do not use `DriverManager` as a pool replacement or use `DataSource` to hide scattered configuration.
