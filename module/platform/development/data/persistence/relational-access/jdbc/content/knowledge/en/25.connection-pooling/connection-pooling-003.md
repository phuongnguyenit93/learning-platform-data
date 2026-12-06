# Distinguishing JDBC Pools from Application-Provided DataSources

> **Chapter:** Connection Pooling  
> **Scope:** JDBC in Java applications accessing relational databases via drivers, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, transactions, and error handling. Examples use Java 17+; some configuration snippets illustrate MySQL Connector/J and HikariCP, which are not built-in JDK standard APIs.

When seeing a Java class that accepts a `DataSource` in its constructor, can you conclude the application **is using a connection pool**? **No.** `DataSource` is the **contract for obtaining connections** in JDBC. An implementation can open a new physical connection on each call, return a logical connection from a pool, fetch a connection managed by an application server, or use another custom mechanism. The `javax.sql.DataSource` type alone does not reveal the underlying connection management strategy.

Conversely, a **connection pool** is a mechanism for managing the lifecycle and reuse of physical database connections. It typically exposes a `DataSource` for application code to use, but **a pool is not a required method of the `DataSource` interface**, and having a `DataSource` does not prove there is a pool.

This lesson helps distinguish three layers of responsibility:

1. **JDBC API:** defines how to obtain and use a `Connection`, run SQL via `PreparedStatement`/`ResultSet`, manage transactions, and close resources.
2. **Application-provided DataSource:** the object/configuration constructed at the application boundary and passed into DAOs/services. It may be pooled or unpooled.
3. **Pool implementation:** decides when to open physical connections, how many connections to keep, who waits when exhausted, when to discard broken connections, and how to reset state before lending again.

The examples will clearly indicate what belongs to standard JDBC and what belongs to external libraries so learners do not confuse interfaces, implementations, and lifecycles.

## 1. From `DriverManager` to `DataSource`

In JDBC, the familiar direct way to obtain a connection is:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

String url = "jdbc:mysql://localhost:3306/shop";
String user = System.getenv("DB_USER");
String password = System.getenv("DB_PASSWORD");

try (Connection connection =
         DriverManager.getConnection(url, user, password)) {
    // PreparedStatement / ResultSet / transaction ...
}
```

Here, calling code knows the URL and credentials itself. `DriverManager.getConnection()` **is not a connection pool**; in typical usage, it asks the driver to create a new connection. If the application does this for every query, opening network sessions, authenticating, and initializing sessions can become significant overhead.

Separating configuration from the data layer usually uses `javax.sql.DataSource`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

DataSource dataSource = obtainFromApplicationConfiguration();

try (Connection connection = dataSource.getConnection()) {
    // DAO uses standard JDBC; does not need to know whether a pool sits behind it.
}
```

`obtainFromApplicationConfiguration()` is merely an illustrative name for the application configuration step, not a JDK function. The architectural difference is that **the DAO does not need to know the URL, user, password, or pool type**. Those details live in application bootstrap, the dependency injection container, or the application server.

**Key conclusion:** `DataSource` is the JDBC-standardized *entry point*; **pooling is an implementation choice**, not an automatic property gained simply by replacing `DriverManager` with `DataSource`.

## 2. What Does the `DataSource` Interface Actually Guarantee?

`DataSource` belongs to the `javax.sql` package (modern Java still uses this name, not `jakarta.sql`). Notable APIs:

| API | Meaning | Does It Automatically Create a Pool? |
|---|---|---|
| `getConnection()` | Requests a `java.sql.Connection` | **No** |
| `getConnection(username, password)` | Requests a connection using specific credentials | **No**; support/policy depends on implementation |
| `getLogWriter()` / `setLogWriter()` | Controls the `PrintWriter` for DataSource-level logging | No |
| `getLoginTimeout()` / `setLoginTimeout()` | Configures login timeout per API contract | No; not synonymous with pool wait timeout |
| `getParentLogger()` | Finds the DataSource/driver logger if supported | No |
| `unwrap()` / `isWrapperFor()` | Works with JDBC wrappers | No |

`DataSource` has no standard methods such as `setMaximumPoolSize()`, `getActiveConnections()`, `evictIdleConnections()`, or `getBorrowTimeout()`. If you see these methods, they belong to **a specific library or implementation**, not the `DataSource` interface.

A dependency injection container can declare:

```java
public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }
}
```

The repository class only knows a single JDBC contract method for obtaining connections. Developers can swap connection providers without modifying queries as long as implementations honor the required semantics.

### Common Confusion: “Application-Provided DataSource”

This phrase describes **who creates/configures/passes the object**, not **whether there is a pool**.

- An application can instantiate an **unpooled** `MysqlDataSource` and inject it into a DAO.
- An application can instantiate a **pooled** `HikariDataSource` and inject it through the same interface.
- A framework can create a `DataSource` as a bean based on configuration and dependencies.
- An application server can publish a `DataSource` via JNDI; the application looks it up and uses it without directly managing the pool.

Thus, “the application provides the DataSource” does not contradict “the application uses a pool.” **Both statements can be true simultaneously.**

## 3. Comparing Unpooled DataSource and Pooled DataSource

| Characteristic | Unpooled DataSource | DataSource Backed by Connection Pool |
|---|---|---|
| `DataSource.getConnection()` | Usually creates a new physical connection/session | Usually borrows a logical connection/handle bound to a physical connection from the pool |
| Cost per borrow | May require network connection and authentication | Usually lower if a valid physical connection is ready |
| `Connection.close()` | Usually closes the physical connection/session | Usually closes the logical handle and **returns the physical connection to the pool** |
| Concurrency limits | No built-in pool limit; still subject to DB/server limits | Pool enforces configured active/idle/total limits |
| When connections run out | Depends on DBMS/driver when opening new ones | May wait for a connection to be returned; throws an error on timeout |
| State reset before reuse | Usually no connection to reuse | Pool must ensure proper state across borrows |
| Broken connections | Connection is discarded when closed/unusable | Pool must detect and evict failed connections to avoid re-issuing them |
| Monitoring | Usually relies on driver/DBMS and application metrics | Can expose active, idle, pending, timeout, lifetime, and leak metrics |
| Advantages | Simple for small programs, tests, or infrequent tasks | Effective when the application has many continuous requests |
| Risks | High cost of opening many connections and exceeding DB limits | Pool exhaustion, improper configuration, connection leaks, long-held transactions |

**“No pool” does not mean the application cannot work.** For infrequent batch tools or small tests, a simple DataSource can be a reasonable choice. For an API service handling many concurrent requests, a pool is usually helpful, though database limits and connection hold costs still need evaluation.

### Diagram of Two Ways to Execute the Same Call

```mermaid
flowchart TB
    A["ProductRepository"] --> B["DataSource.getConnection()"]
    B --> C{"Which implementation?"}
    C -->|"Unpooled DataSource"| D["Driver creates a new physical DB connection"]
    C -->|"Pooled DataSource"| E["Pool issues a logical connection handle"]
    E --> F["Pool reuses a physical DB connection"]
    D --> G["Application runs PreparedStatement / ResultSet"]
    F --> G
    G --> H["Connection.close()"]
    H --> I{"Path"}
    I -->|"Unpooled"| J["Close physical connection"]
    I -->|"Pooled"| K["Return physical connection to pool"]
```

The diagram shows **common behavior**. Not every pool shares the same wrapper model or the same validation, keepalive, and reset strategies. To know for sure, inspect the implementation and test it.

## 4. Unpooled DataSource Example: MySQL Connector/J

MySQL Connector/J provides `com.mysql.cj.jdbc.MysqlDataSource`, a way to configure connections as a `DataSource`. The example below uses a **MySQL driver-specific API**; running it requires MySQL Connector/J on the classpath and an available MySQL server.

```java
import com.mysql.cj.jdbc.MysqlDataSource;
import javax.sql.DataSource;

MysqlDataSource simple = new MysqlDataSource();
simple.setUrl("jdbc:mysql://localhost:3306/shop");
simple.setUser(System.getenv("DB_USER"));
simple.setPassword(System.getenv("DB_PASSWORD"));

DataSource dataSource = simple;
```

`dataSource` has the standard interface type, but the implementation in this example **is not a HikariCP pool**. Every time the DAO calls `getConnection()`, the driver implementation may create a new connection according to its own mechanism. Do not infer that “because `MysqlDataSource` is used, there is already a connection pool.”

With a simple test:

```java
try (Connection first = dataSource.getConnection()) {
    System.out.println(first.isClosed()); // false while open.
}

try (Connection second = dataSource.getConnection()) {
    // Another connection; do not reuse the already closed first handle.
}
```

Do not compare `first == second` to find proof of whether a pool exists or not. A pool may create a different wrapper each time even while reusing a physical connection, whereas an implementation may use a proxy or logical connection that does not directly reflect TCP session identity.

To verify pooling, check the implementation/configuration type, pool metrics, and session ID/physical lifecycle using **DBMS-specific** diagnostic tools. Do not rely on `Connection.toString()` or proxy class names as sole evidence.

## 5. Pooled DataSource Example: Application-Initialized HikariCP

`HikariCP` is a connection pool library external to the JDK, commonly used through the `DataSource` interface. `HikariDataSource` is not part of the standard JDBC API; it requires the HikariCP dependency and an appropriate JDBC driver.

Framework-independent configuration example:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import javax.sql.DataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl("jdbc:mysql://localhost:3306/shop");
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));

config.setMaximumPoolSize(10);
config.setMinimumIdle(2);
config.setConnectionTimeout(2_000);  // ms: wait to borrow connection from pool.
config.setMaxLifetime(25 * 60_000L); // ms: connection lifetime in pool.
config.setIdleTimeout(5 * 60_000L); // ms: idle time before eviction.

try (HikariDataSource pool = new HikariDataSource(config)) {
    DataSource dataSource = pool;

    ProductRepository repository = new ProductRepository(dataSource);
    // Call repository methods in the next section.
}
```

**Distinguishing APIs:**

- `config.setMaximumPoolSize(...)`, `config.setConnectionTimeout(...)`, `config.setMaxLifetime(...)` are **HikariCP-specific**.
- `dataSource.getConnection()`, `connection.prepareStatement(...)`, and `connection.close()` are **JDBC-standard**.
- `pool.close()` closes the **entire pool** when the application actually stops. This is **not** an action to perform after every request.
- Numbers like `10`, `2_000`, and `25 minutes` are illustrative settings only, **not universal recommendations for all production workloads**.

In many frameworks, `HikariDataSource` is created and managed by the framework/container. In that case, services do not create the pool themselves or call `pool.close()` per request; lifecycle belongs to the framework. Nor should you initialize a new pool for **each DAO**: this can multiply total physical connections beyond the database limit, even if each individual pool is small.

### Why Is an Appropriate Singleton/Pool Scope Needed?

Consider 20 repositories, each creating its own pool of 10 connections:

```text
20 repositories × 10 max connections / repository
= 200 potential connections to the same database.
```

If all of them share **one** pool with `maximumPoolSize = 10`, the total number of physical connections managed by this pool is bounded by that configuration. Choosing the number of pools and their sizes must consider **all service instances/pods**, connections reserved for migrations/monitoring, and database limits—not just a single JVM.

## 6. DAO Using `DataSource` Without Knowing About the Underlying Pool

You can write a pure JDBC repository that works **identically** with `MysqlDataSource` or `HikariDataSource`.

Example table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    price DECIMAL(12, 2) NOT NULL
);
```

Repository:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

record Product(long id, String sku, BigDecimal price) {}

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<Product> findById(long id) throws SQLException {
        String sql = """
            SELECT id, sku, price
            FROM products
            WHERE id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new Product(
                    rs.getLong("id"),
                    rs.getString("sku"),
                    rs.getBigDecimal("price")
                ));
            }
        }
    }
}
```

Architectural points:

1. The repository requires a `DataSource`, not `HikariDataSource` or `MysqlDataSource`.
2. Each call to `findById()` borrows a `Connection` for the **smallest necessary scope**.
3. The repository uses `try-with-resources` to close `ResultSet`, `PreparedStatement`, and then `Connection` in reverse order of declaration.
4. If `DataSource` is pooled, `connection.close()` returns the connection to the pool; if unpooled, it usually closes the physical connection.
5. The repository should not call `pool.close()` itself or hold a connection as a singleton field shared across requests.

**The same JDBC code can run with both types of connection providers.** Switching to a pool is usually a bootstrap/configuration change, not rewriting SQL or calling `Connection.close()` differently.

### Do Not Omit `close()` Thinking the Pool Manages It Automatically

The following snippet is **wrong**, even if `DataSource` has a pool:

```java
Connection connection = dataSource.getConnection();
PreparedStatement ps =
    connection.prepareStatement("SELECT id FROM products");
// Not closing ps and connection: the borrowed handle remains held.
```

In a pool, failing to close a logical connection on time increases the **active/borrowed** count and eventually forces other requests to wait. The pool manages physical connections, but **the application must still return usage ownership** when done. The standard safe way is `try-with-resources`.

## 7. `Connection.close()` Has Two Meanings Depending on Implementation

This is the most frequently misunderstood point when learning pooling:

```java
try (Connection connection = dataSource.getConnection()) {
    // Work with DB.
} // connection.close() runs automatically.
```

With an **unpooled DataSource**, `close()` usually closes the network/database session. With a **pooled DataSource**, `close()` usually marks the logical connection as no longer authorized for use and returns the physical connection to the pool for another caller to borrow.

**This does not mean a closed logical handle can be reused.** A handle after `close()` must be treated as unusable; to do further work, the caller invokes `dataSource.getConnection()` again and receives a new valid handle.

### Why Distinguish Logical and Physical?

```text
Application                    Connection pool                 Database
   |                                  |                            |
   | -- getConnection() ------------> |                            |
   | <-- logical Connection A ------- | -- physical session #7 --> |
   | -- execute SQL via A ----------> | -------------------------> |
   | -- A.close() ------------------> |  keeps session #7 idle     |
   |                                  |                            |
   | -- getConnection() ------------> |                            |
   | <-- logical Connection B ------- | -- reuses session #7 ----> |
   | -- execute SQL via B ----------> | -------------------------> |
   | -- B.close() ------------------> |                            |
```

This is a **common pattern**, not a guarantee that the pool must reuse the exact session `#7` for two borrows; it may grant another physical connection, create a new one, or discard a broken connection.

The key result of `close()` in pooled mode is **returning usage rights**, not “closing the entire pool.” Nor should a connection be reused across multiple threads in parallel; a JDBC connection tied to a transaction is not a thread-safe resource by default for concurrent processing.

## 8. Are Pools “Part of JDBC”? `ConnectionPoolDataSource` and `PooledConnection`

Standard JDBC also defines low-level interfaces for pooling mechanisms:

- `javax.sql.ConnectionPoolDataSource`: a factory creating `PooledConnection`, serving pooling infrastructure.
- `javax.sql.PooledConnection`: an abstraction helping pools manage physical connections and create logical connections; includes mechanisms to notify a pool manager of close/error events.
- `javax.sql.ConnectionEventListener`: allows a pool manager to receive event notifications such as a logical connection closing or a connection encountering an error.

Example illustrating a common flow:

```text
Business Application
    |
    v
javax.sql.DataSource
    |
    v
Pool manager / implementation
    |   (may use ConnectionPoolDataSource/PooledConnection)
    v
Physical DB connection
    |
    v
Database
```

**Do not equate `ConnectionPoolDataSource` with `DataSource`.** The two interfaces have different roles. `ConnectionPoolDataSource` is a collaboration API **between the driver and the pool manager** in one JDBC model; business applications usually only receive `DataSource` and `Connection`.

Nor is **every pool library required to use `ConnectionPoolDataSource` internally**. A pool may manage connections obtained from `DriverManager` or a driver's `DataSource` according to that library's design. What matters at the application layer is the `DataSource` contract, correctness when borrowing/returning connections, and pool characteristics; you should not manually handle `PooledConnection` unless you are building/diagnosing pool infrastructure itself.

### `XADataSource` Is a Different Concept

`javax.sql.XADataSource` relates to XA/distributed transactions; it is not synonymous with “a pooled DataSource.” In applications using JTA/an application server, the container can manage both pooling **and** distributed transactions. If there is only one database and one local JDBC transaction, XA is not needed by default. Do not manually insert `setAutoCommit(false)`/`commit()` in DAO code when the framework/container owns the transaction.

## 9. Transactions and Session State With Pooling

A connection in a pool has **session state**, not just a socket. Examples:

- `autoCommit` and unfinished transactions.
- `readOnly`, isolation level, schema/catalog.
- Holdability, network timeout, client information (if supported by the driver).
- Session variables, temporary tables, advisory locks, or DBMS-specific state.
- Open statements/ResultSets/cursors and related resources.

If request A borrows a connection, sets `autoCommit=false`, runs two `UPDATE` statements, and forgets `commit()/rollback()`, having request B borrow that same connection can lead to serious errors if the pool does not properly reset state and resources are leaked.

**Safe contract when the application owns the transaction:**

1. Obtain a connection from the application-provided `DataSource`.
2. Configure required state **before running SQL**, such as disabling auto-commit for a transaction.
3. Run all DAOs for a use case on the **same connection**.
4. If successful, `commit()`; if failed, `rollback()`.
5. Restore appropriate state once the transaction is known to have ended, then `close()` to return the connection.
6. If rollback/reset fails, do not assume the connection is still safe to reuse; let the pool/driver handle it via its verification/eviction mechanism for failed connections.

Specifically, **calling `setAutoCommit(true)` while a transaction is still open can commit unconfirmed changes**. Do not unconditionally “restore auto-commit” in `finally` if rollback failed.

### Example of a Service Coordinating Multiple DAOs

Suppose the same use case needs to update a price and record an audit entry. The DAOs receive a `Connection` from the service:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class PriceDao {
    int update(Connection c, long productId, BigDecimal newPrice)
            throws SQLException {
        String sql = "UPDATE products SET price = ? WHERE id = ?";

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, newPrice);
            ps.setLong(2, productId);
            return ps.executeUpdate();
        }
    }
}

final class AuditDao {
    void record(Connection c, long productId, BigDecimal newPrice)
            throws SQLException {
        String sql = """
            INSERT INTO product_price_audit (product_id, new_price)
            VALUES (?, ?)
            """;

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, productId);
            ps.setBigDecimal(2, newPrice);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Audit insert did not affect one row");
            }
        }
    }
}
```

The `product_price_audit` table in the example can be created in a migration, rather than running DDL inside a business transaction:

```sql
CREATE TABLE product_price_audit (
    audit_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    product_id BIGINT NOT NULL,
    new_price DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id)
);
```

`AUTO_INCREMENT` syntax is MySQL-specific; adjust identity/sequence for other DBMSs.

Service:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class ProductPriceService {
    private final DataSource dataSource;
    private final PriceDao priceDao = new PriceDao();
    private final AuditDao auditDao = new AuditDao();

    public ProductPriceService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void changePrice(long productId, BigDecimal newPrice)
            throws SQLException {
        Objects.requireNonNull(newPrice);

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected autoCommit=true");
            }

            connection.setAutoCommit(false);
            Throwable firstFailure = null;
            boolean ended = false;

            try {
                if (priceDao.update(connection, productId, newPrice) != 1) {
                    throw new IllegalStateException(
                        "Product not found or unexpected row count"
                    );
                }

                auditDao.record(connection, productId, newPrice);

                connection.commit();
                ended = true;

            } catch (SQLException | RuntimeException | Error failure) {
                firstFailure = failure;
                try {
                    connection.rollback();
                    ended = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;

            } finally {
                if (ended) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (firstFailure == null) {
                            throw resetFailure;
                        }
                        firstFailure.addSuppressed(resetFailure);
                    }
                }
            }
        }
    }
}
```

This snippet illustrates a **JDBC local transaction** when the service is given a clean connection not already inside a framework transaction. It runs identically on pooled and unpooled `DataSource`s: the key condition is that **all DAOs share the use case's connection**.

Note that an error from `commit()` due to connection loss can leave the database outcome **unknown** even after attempting rollback. Do not blindly retry non-idempotent operations; you need a stable request ID and a reconciliation step. If `connection.close()` fails after a successful commit, that is a cleanup failure, not proof that the transaction did not commit.

### When a Framework Manages Transactions

With Spring or Jakarta EE, the application may be given a `DataSource`/connection bound to a transaction manager. In that case, business code should use the transaction mechanism provided by the framework; avoid fetching an independent connection from the pool and committing manually, or closing a connection managed by the framework against contract. **Sharing the same pool does not automatically mean sharing the same transaction**; participation depends on the transaction manager, how the connection is obtained, and configuration.

## 10. Organizing the Application to Separate Pooling from the Query Layer

A simple design:

```text
Application bootstrap / DI container
  ├─ read DB config from secret manager / environment
  ├─ create ONE DataSource appropriate for application scope
  │    ├─ option A: unpooled DataSource from driver
  │    └─ option B: pooled DataSource from pool library
  ├─ create ProductRepository(DataSource)
  ├─ create ProductPriceService(DataSource)
  └─ at shutdown: close pool if the application owns the pool

HTTP handler / Use case
  └─ call service/repository
       └─ dataSource.getConnection()
            └─ PreparedStatement / ResultSet
            └─ commit/rollback if owning transaction
            └─ Connection.close() -> return usage rights
```

**Why inject `DataSource` instead of injecting a singleton `Connection`?**

- `DataSource` is a factory/entry point that can be shared across requests.
- `Connection` has transaction state and a short lifecycle, and is generally unsafe to share across threads.
- Each use case can borrow a connection when needed and return it right after completion.
- For multi-DAO transactions, the use case explicitly passes **one connection within transaction scope**, rather than calling `getConnection()` independently in each DAO.

Example factory providing the repository:

```java
DataSource sharedDataSource = applicationProvidedDataSource;

// Permitted to share DataSource.
ProductRepository repository =
    new ProductRepository(sharedDataSource);

// Must not obtain one global Connection to share across all requests.
```

`applicationProvidedDataSource` is where framework bootstrap/configuration supplies the object; it is not a standard JDBC variable created automatically by the JDK.

### Do Not Misinterpret the Presence of Wrappers

A framework may wrap `DataSource` in a proxy adding logging, transaction awareness, or lazy connection acquisition. Therefore, `getClass()` of the object or `unwrap()` may show a wrapper rather than directly exposing the underlying pool. Do not cast `(HikariDataSource) dataSource` inside a DAO to access metrics or configuration; keep metrics/configuration at the infrastructure layer.

## 11. Pool Sizing: More Connections Is Not Always Faster

A pool that is too small can make requests wait long; a pool that is too large can push the database into overload as too many sessions compete for CPU, locks, memory, and I/O. Pool size must be chosen based on **actual load, connection hold time, application instance count, and DBMS limits**.

You can use a rough quantitative relationship (*Little's Law*):

```text
Average active connections ≈ throughput (DB operations / second)
                             × average connection hold time (seconds)
```

For example, if the system performs 80 database operations/second and each operation holds a connection for an average of 0.05 seconds, the average active level is about **4 connections**. This is only an average estimate; peak load, hold-time distribution, long transactions, and parallel operations may require different capacity. **Do not conclude `maximumPoolSize = 4` is optimal** from this calculation.

If an application has 6 instances and each sets a max pool of 20 connections, the configured maximum total is **120 connections** to the same DBMS, not counting other applications, background jobs, and admin connections. The database must have appropriate capacity, and scaling instance count can alter total pressure even when DAO code stays unchanged.

### Common Tuning Knobs

| Parameter/Concept | Meaning | Risk If Misconfigured |
|---|---|---|
| Maximum pool size | Limit on connections managed by the pool | Too low causes waiting; too high causes DB overload |
| Minimum idle | Desired number of idle connections, pool-dependent | Too high wastes resources when there is no load |
| Connection acquisition timeout | Time a request waits to borrow a connection | Too short causes errors during load spikes; too long keeps requests/threads waiting |
| Max lifetime | Connection age limit | Mismatch with infrastructure timeouts can cause mid-use connection drops |
| Idle timeout | Idle duration before eviction | Can cause frequent reconnects or retain too many sessions |
| Connection validation | Check whether connection is still usable | Too costly if checked every time; missing it can hand out broken connections |
| Leak detection threshold | Warn on connections borrowed too long | Can produce false positives for valid long transactions; does not fix leaks automatically |
| Socket/query timeout | Network/SQL execution limit | Confusing with acquisition timeout complicates incident diagnosis |

Specific option names vary across pool libraries. Do not assume a time unit is seconds or milliseconds without checking that library's API/configuration.

**Distinguish three important timeout types:**

1. **Waiting for pool:** no connection has been successfully borrowed yet.
2. **Connecting to database:** the driver is opening a physical session; DNS/TCP/TLS/auth may fail.
3. **Executing SQL:** a connection exists, but the query or network is slow, locked, or disconnected.

These three errors require different investigations. Increasing the pool's `connectionTimeout` does not fix a query blocked by a long lock; increasing `setQueryTimeout()` does not create more free connections in the pool.

## 12. Pool Exhaustion, Leaks, and Long-Running Transactions

A request can borrow a connection and fail to return it because of:

- Not using `try-with-resources` on exception paths.
- A DAO keeping a `ResultSet` or BLOB `InputStream` alive too long.
- Keeping a transaction open across an external HTTP call or user wait.
- Running a `Future`/async task with a connection used outside the request's scope.
- A thread blocked by a DB lock or a very slow query.
- Code creating multiple connections for the same use case without closing enough of them.

When the pool runs out of connections, `DataSource.getConnection()` may have to **wait** until a handle is returned, then throw `SQLException` or an appropriate exception if the timeout expires. Exception names and SQLStates depend on the pool/driver. Do not conclude “the database is dead” solely from a connection acquisition error; first check **active, idle, pending, timeouts, and connection hold time**.

### Pool Exhaustion Troubleshooting Checklist

1. Check the number of borrowed connections and waiting requests from pool metrics.
2. Check long-running queries/transactions on the database.
3. Look for connection leaks via stack traces/metrics of the pool library and bounded logging.
4. Ensure all paths use `try-with-resources`, even when `PreparedStatement.executeUpdate()` throws.
5. Close `ResultSet` and BLOB reading streams before returning the connection.
6. Move HTTP/email/external service calls outside database transactions whenever possible.
7. Only increase pool size after proving the database has sufficient resources and the wait is caused by lack of capacity rather than leaks or locks.

**Leak detection is a diagnostic tool, not an automatic “safe connection reclaimer.”** A valid transaction lasting longer than the threshold may trigger a warning; you must analyze the request context and hold timing before concluding a real leak.

## 13. SQL State, Connection Validation, and Cleanup Errors

A connection from a pool can be lost due to a database restart, firewall/load balancer timeout, or network error. A good pool will validate, evict, and replace broken connections according to policy. Even so, it cannot guarantee **an error will never happen during an active transaction**: a connection can break immediately after the pool grants it.

JDBC has `Connection.isValid(timeoutSeconds)`, but calling it before every statement **does not guarantee** the next statement will succeed. Between `isValid()` and `executeUpdate()`, the network can still fail. Output state must be handled through exceptions, rollback when possible, and idempotency/reconciliation when commit outcome is uncertain.

### When Rollback Also Fails

In an application-owned transaction, a business failure can be followed by a rollback or close failure. Avoid letting resource cleanup errors mask the original root cause:

```java
try {
    connection.rollback();
} catch (SQLException rollbackFailure) {
    originalFailure.addSuppressed(rollbackFailure);
}
```

`try-with-resources` automatically attaches exceptions from `Connection.close()` as `suppressed` when a primary exception already exists. Preserve SQLState, vendor code, `SQLException.getNextException()`, and cause to distinguish constraint violations, connection loss, and pool errors.

**Do not use `close()` as a substitute for `rollback()`.** When a transaction is unfinished and the logical connection is returned to the pool, cleanup semantics depend on the implementation. Applications should still end transactions explicitly before returning.

### Invalid Connection After Error

After a network error or session loss, **do not continue reusing the same handle** as if the transaction were unaffected. Return/close the handle according to the pool's supported mechanism, and let a new operation acquire a fresh connection from `DataSource`. Do not manually open another physical connection **midway** to continue the old transaction: the transaction is bound to the original session.

## 14. A Pool Does Not Automatically Provide Transactions, Security, or Caching

Some common misconceptions:

| Claim | True/False | Explanation |
|---|---|---|
| “Having a `DataSource` means having a pool” | False | The interface does not mandate connection caching/reuse |
| “Using a pool means skipping `Connection.close()`” | False | Not closing keeps the borrowed handle held and exhausts the pool |
| “`close()` on a pooled connection shuts down the entire pool” | False | Usually only returns the logical connection |
| “All DAOs sharing a `DataSource` are always in one transaction” | False | Must share the same connection or use an appropriate transaction manager |
| “A pool reduces the number of SQL statements executed” | False | A pool reuses connections; it does not replace a query cache |
| “A pool makes slow queries faster if sized larger” | Generally false | Query time depends on DBMS, locks, I/O, SQL, cache, and load |
| “A pool always keeps connections alive” | False | Network/DB can still fail during use |
| “Because `ConnectionPoolDataSource` exists, DAOs should use it directly” | False for typical business layers | It is a pooling infrastructure interface |
| “A pool allows sharing one connection across multiple threads” | False | A pool manages **many** connections; a single borrowed connection should not be used concurrently |
| “The connection pool stores passwords, so security is covered” | False | Secret management, TLS, DB permissions, rotation, and auditing are needed independently |

A pool **does not** automatically perform SQL parameterization, prevent SQL injection, or manage table permissions. DAOs must still use `PreparedStatement` with bound parameters and a least-privilege database user. Nor does a pool exempt you from handling isolation, rollback, deadlocks, or retries.

## 15. Testing the Difference Between the Two DataSource Types

To verify that JDBC code works properly with both an unpooled DataSource and a pooled DataSource, have **two test groups**:

- **Application contract:** CRUD/transactions and closing `Connection`, `PreparedStatement`, and `ResultSet` work properly with **the same repository/service**.
- **Infrastructure contract:** the pool enforces connection limits, issues/returns connections properly, times out when full, handles broken connections, and does not leak session state.

An example calling the repository independently:

```java
void checkRepository(ProductRepository repository) throws SQLException {
    Optional<Product> product = repository.findById(101L);
    System.out.println(product);
}

// In a test environment:
// checkRepository(new ProductRepository(nonPooledDataSource));
// checkRepository(new ProductRepository(pooledDataSource));
```

Do not mock `DataSource` to test **whether a pool actually exists**: a mock can return the same `Connection` multiple times and produce misleading results. For pooling behavior, use integration tests with a real driver/DBMS or an appropriate test environment.

### Recommended Test Matrix

| Scenario | How to Execute | What to Verify |
|---|---|---|
| Unpooled CRUD | Call `ProductRepository.findById()` multiple times | Query succeeds, every connection is closed, no leaks |
| Pooled CRUD | Use HikariDataSource for the same repository | Query remains unchanged, logical handles return to pool |
| Bounded pool | Configure a small pool in test, borrow and hold all connections | Additional borrow waits and then times out per config |
| Returning connection | Close a borrowed handle | Next request can borrow; pool metrics change |
| Exception during query | Trigger a `SQLException` and exit `try` | Statement/ResultSet/Connection are still closed |
| Transaction rollback | First DAO updates, second DAO intentionally fails | No partial commit left in pooled or unpooled modes |
| State reset | Change auto-commit/isolation/readOnly then close | Next borrow has proper state per pool contract |
| Broken connection | Restart DB in test or use fault injection | Pool discards/does not reissue broken handle per policy |
| Leak detection | Intentionally hold connection long in test environment | Warning/metrics appear without asserting it is a true leak |
| Max DB connections | Run multiple application instances/pools | Server-level total connections do not exceed designed budget |
| Shutdown lifecycle | Stop application/container | Pool closes resources exactly once; new requests cannot use closed pool |

### A Small Pool Wait Timeout Test

Example **for test environments only**, never run against a production pool:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl("jdbc:mysql://localhost:3306/shop");
config.setUsername(System.getenv("DB_USER"));
config.setPassword(System.getenv("DB_PASSWORD"));
config.setMaximumPoolSize(1);
config.setConnectionTimeout(1_000); // ms

try (HikariDataSource pool = new HikariDataSource(config)) {
    try (Connection held = pool.getConnection()) {
        // The single connection is currently borrowed.

        try (Connection unexpected = pool.getConnection()) {
            // If a connection is granted, fail the test without leaking.
            throw new AssertionError("Expected acquisition timeout");
        } catch (SQLException expected) {
            System.out.println(
                "Pool acquisition failed as expected: "
                + expected.getMessage()
            );
        }
    } // held.close() returns the connection to the pool.

    try (Connection again = pool.getConnection()) {
        System.out.println("Borrowed after return: " + !again.isClosed());
    }
}
```

The example assumes the database is ready and the HikariCP configuration accepts these parameters (timeout unit is milliseconds). It illustrates **timeout because the pool has no free slots**, not a database connect error. In tests with real concurrency, results also depend on thread scheduling and pool state; control the number of dispatched requests to measure the intended scenario accurately.

## 16. Operating and Observing Pools in Production

Alongside SQL latency, monitor **pool metrics**:

| Metric | What It Tells You | Signal to Investigate |
|---|---|---|
| Active/borrowed connections | Connections currently used by the application | Constantly near maximum pool size |
| Idle connections | Connections available to issue immediately | Drops to 0 for extended periods while pending rises |
| Pending/waiting requests | Requests waiting for a connection | Continuously rising, initial request latency increases |
| Acquisition time | Time to borrow a connection | Increases even when queries are very fast |
| Acquisition timeouts | Number of borrows failing within deadline | Pool exhaustion, leaks, or DB overload |
| Connection creation errors | Errors creating physical connections | DB/network/credentials/configuration |
| Connection lifetime/evictions | Lifespan and connection eviction activity | Too frequent creation/destruction |
| Long transaction duration | Connection/lock hold duration | Transactions containing non-DB work or slow queries |

Not every pool exposes all of these metrics; metric names, units, and sources (JMX, Micrometer, metrics libraries, logs) depend on the implementation. When analyzing, combine **pool metrics, database server metrics, SQL durations, and application logs**:

- **High active + high pending + low DB CPU:** suspect connection leaks, blocked requests, or transactions holding connections without running SQL.
- **High active + high DB CPU/I/O/lock wait:** the database may be the bottleneck; increasing pool size can make things worse.
- **High connection creation errors:** investigate DB infrastructure, credentials, TLS, DNS/network, and session limits.
- **Low acquisition latency but high query latency:** the issue likely lies in SQL, locks, indexes, or the database, not pool wait time.

Do not log usernames/passwords, tokens, or raw SQL containing sensitive information. When a leak warning occurs, use permitted correlation IDs/trace IDs to associate with requests, and avoid unbounded stack trace logging in high-load environments.

## 17. When to Choose Which?

| Scenario | Typically Appropriate Choice | Reason |
|---|---|---|
| One-off JDBC lab exercise, few queries | Unpooled `DataSource` or `DriverManager` | Simple configuration, few connections to reuse |
| Web/API service with many concurrent requests | `DataSource` backed by a pool | Limits connection opening overhead, provides concurrency bounds |
| Spring Boot or DI framework already managing a pool | Inject framework's `DataSource` bean | Single place for lifecycle and transaction config; DAOs stay vendor-independent |
| Jakarta EE/application server with JNDI datasource | Use server-provided `DataSource` | Container manages pooling, security, and possibly transactions |
| Large batch jobs | Bounded pool or dedicated provider depending on workload | Balances connection hold time, DB load, and configuration cost |
| Multiple services sharing one database | Each instance has a pool within a total budget | Prevents aggregate sessions across instances from exceeding DB capacity |
| Connecting to database via external proxy | Consider both app pool and DB proxy | Proxy may manage sessions at another layer; does not change `DataSource` API |

**Practical approach:** write DAOs against the standard `DataSource` interface and standard JDBC first; then choose the implementation/configuration at the application layer based on load, deployment model, and how transactions are managed. Do not couple business logic directly to HikariCP, the MySQL driver, or a container just to use a pool.

## 18. Practice Exercises

1. **Explain in words:** a repository has a field `private final DataSource dataSource`. Name three different ways that field could be initialized, with at least one unpooled option.
2. **Swap connection providers:** use an unpooled `MysqlDataSource` and a pooled `HikariDataSource` to construct the same `ProductRepository`. Demonstrate that the DAO's SQL and `try-with-resources` code do not need to change.
3. **Test `close()`:** borrow a connection from a pool, close the handle, and borrow again. Distinguish the closed logical handle from the physical session retained by the pool; do not use object identity as the sole proof.
4. **Observe pool exhaustion:** configure `maximumPoolSize=1`, hold one connection, then borrow a second connection in a test. Read the connection acquisition timeout and inspect pool metrics before/after returning the connection.
5. **Fix a connection leak:** write a DAO that intentionally omits `Connection.close()` on a branch throwing `SQLException`, observe active connections rising; switch to `try-with-resources` to fix it.
6. **Multi-DAO transaction:** perform a price update and audit insert using the **same connection** from a service; intentionally cause the audit insert to violate a constraint and verify the old price is preserved after rollback.
7. **State reset:** in a test environment, set `autoCommit=false` and change isolation/readOnly as supported by the driver, complete the transaction, and close. Borrow again and check for clean state per pool policy.
8. **Estimate capacity:** with 6 instances, each pooling at most 20 connections, calculate the maximum application sessions; add budget for admin, migration, and other service connections.
9. **Distinguish timeouts:** create scenarios where borrowing a connection is blocked, a query is blocked by a lock, and the DB is unreachable. Compare errors/metrics to distinguish acquisition timeout, query timeout, and connect timeout.
10. **Design conventions:** write a short document defining who creates `DataSource`, who closes the pool at shutdown, who closes `Connection` per request, who may call `commit()/rollback()`, and how to log/trace when the pool is exhausted.

### Pre-Production Checklist

- [ ] Actual `DataSource` implementation is known: unpooled, pooled, container-managed, or proxy.
- [ ] A new pool is not created per request/DAO.
- [ ] Repositories use standard `DataSource`, not a specific pool class.
- [ ] Every logical `Connection` is closed within proper scope via `try-with-resources`.
- [ ] Multi-DAO transactions use the **same connection** or the framework's standard transaction manager.
- [ ] Commit/rollback are handled properly; `Connection.close()` is not relied upon to roll back.
- [ ] Broken connections are handled per pool/driver, and session state is verified before reissuing.
- [ ] Pool size is calculated across **all instances**, within database limits and load-tested.
- [ ] Metrics exist for active/idle/pending, acquisition latency, connection creation errors, and query latency.
- [ ] Pool borrow timeout, DB connect timeout, and SQL execution timeout are clearly distinguished.
- [ ] Secrets/TLS/DB permissions are managed independently of pooling.
- [ ] Error/cleanup paths, rollback, shutdown, and pool exhaustion scenarios have been tested.

**Completion criteria:** the learner distinguishes `javax.sql.DataSource` as a connection-providing interface from a connection pool as an implementation mechanism for reusing physical connections; understands that an application-provided `DataSource` **may or may not have a pool**; knows how to use `Connection.close()` properly; distinguishes `ConnectionPoolDataSource` from `DataSource` and `XADataSource`; structures/configures repositories independently of implementations; and evaluates transactions, performance, pool sizing, leaks, and observability in real JDBC applications.
