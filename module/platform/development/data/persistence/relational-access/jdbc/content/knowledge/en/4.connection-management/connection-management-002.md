# Obtaining Connections via DataSource in JDBC

To execute SQL queries, a Java application needs a `Connection` to the database management system. **JDBC (Java Database Connectivity)** provides two common approaches: obtaining a connection via `DriverManager` and obtaining a connection via **`javax.sql.DataSource`**. For applications with multiple business components, `DataSource` is a convenient connection access point because data-access code only needs to know the **connection provider**, while driver configuration, credentials, and allocation mechanisms are managed externally.

In the *Connection Management* chapter, it is important to distinguish three operations: **configuring `DataSource`**, **requesting a `Connection` to perform a unit of work**, and **closing the `Connection` promptly**. When a `DataSource` is backed by a connection pool, `close()` typically returns the connection to the pool for reuse; with an unpooled source, closing the connection usually releases the physical connection.

## 1. What Is `DataSource`?

`DataSource` is a **standard JDBC interface in the `javax.sql` package**, not the name of a specific driver or pool. It describes an object capable of providing JDBC connections:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public static void runQuery(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        // Use connection to execute SQL.
    } // Close Connection after finishing the work.
}
```

The two key methods are:

- `Connection getConnection()`: obtains a connection using the credentials/configuration established in the source.
- `Connection getConnection(String username, String password)`: requests a connection using directly passed credentials. Support or behavior in combination with a pool depends on the specific `DataSource`.

`DataSource` also has configuration/reporting methods such as `setLoginTimeout()`, `getLoginTimeout()`, and `getLogWriter()`. However, specialized settings (URL, host, pool size, SSL, timeouts, etc.) typically belong to the **implementation class**, rather than common setters on the `DataSource` interface.

### `DataSource` Is Not a Connection Pool by Default

This is the most important point in this lesson:

| Connection Source Type | When Calling `getConnection()` | When Calling `Connection.close()` |
| --- | --- | --- |
| Simple, unpooled `DataSource` | Typically establishes a new physical connection | Typically closes/releases the physical connection |
| Pool-managed `DataSource` | Typically obtains a logical connection from the pool, possibly creating a physical connection if needed | Typically returns the logical connection to the pool; the physical connection is managed by the pool |
| Application-server-provided `DataSource` | Behavior is configured by the server, pool, and transaction manager | Returns resources according to the server's management contract |

Therefore, the statement "using `DataSource` means you already have pooling" is **false**. A pool is an **implementation/configuration mechanism**, whereas `DataSource` is the **contract for obtaining connections** that an application can share.

## 2. Comparing `DataSource` and `DriverManager`

`DriverManager` belongs to `java.sql` and is typically used for direct connections:

```java
import java.sql.Connection;
import java.sql.DriverManager;

try (Connection connection = DriverManager.getConnection(
        "jdbc:postgresql://localhost:5432/store",
        System.getenv("APP_DB_USER"),
        System.getenv("APP_DB_PASSWORD"))) {
    // Execute SQL.
}
```

With `DataSource`, business code does not need to know the URL and credentials itself:

```java
import java.sql.Connection;
import javax.sql.DataSource;

public static void performWork(DataSource dataSource) throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        // Execute SQL.
    }
}
```

| Criterion | `DriverManager` | `DataSource` |
| --- | --- | --- |
| Connection retrieval API | Static call `getConnection(url, ...)` | Instance method `getConnection()` on a source object |
| Connection details | Usually passed at the connection-opening site | Usually configured separately and passed as `DataSource` to callers |
| Changing database or driver | Calling code often contains/receives URL and driver config | Can swap how `DataSource` is created/configured while keeping repository code intact |
| Connection pooling | Does not create a pool itself | Can use a pool's `DataSource` |
| Dependency injection | Requires an intermediary class to inject configuration | Easily injected directly via the `DataSource` interface |
| Small/demo applications | Suitable | Also suitable |
| High-request/concurrent applications | Usable with additional architecture | Usually convenient when combined with a pool and framework-managed lifecycle |

Both rely on a **JDBC driver** compatible with the DBMS; `DataSource` does not replace the driver. `DataSource` also does not automatically guarantee higher performance: performance benefits typically come from **properly configured connection pooling**, avoiding repeated physical connection setup.

## 3. Allocation Architecture via `DataSource`

The application does not need to decide each time whether to open a TCP socket or reuse a connection. Instead, infrastructure management configures a `DataSource` and passes it to data-access components:

```text
    Application / Container Configuration
         | URL, credentials, TLS,
         | pool size, timeout...
         v
    +---------------------------+
    | DataSource implementation |
    | (simple or pooled)        |
    +-------------+-------------+
                  ^
                  | getConnection()
                  |
    +-------------+-------------+
    | Repository / DAO          |
    | SQL via JDBC              |
    +-------------+-------------+
                  |
                  | Connection,
                  | PreparedStatement,
                  | ResultSet
                  v
              JDBC driver
                  |
                  v
                 DBMS
```

Data-access code depends only on `javax.sql.DataSource`. Concrete initialization may use a driver class, a pooling library, or a source registered by an application server. Consequently, the same repository can serve local and production environments using two different allocation mechanisms.

## 4. Unpooled Example: `PGSimpleDataSource`

First, consider an example running with the **PostgreSQL JDBC Driver**. The class `org.postgresql.ds.PGSimpleDataSource` is a `DataSource` implementation specific to the PostgreSQL driver and **does not implement connection pooling**. The application needs to add a PostgreSQL JDBC Driver dependency compatible with the Java version in use.

Suppose the `store` database has a table:

```sql
CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory_item(id, sku, quantity)
VALUES (1, 'SKU-001', 20);
```

The complete Java code below includes **source initialization** and **source consumption**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;
import org.postgresql.ds.PGSimpleDataSource;

public final class DataSourceExample {
    private DataSourceExample() {}

    public static void main(String[] args) throws SQLException {
        String user = requiredEnv("APP_DB_USER");
        String password = requiredEnv("APP_DB_PASSWORD");

        PGSimpleDataSource postgres = new PGSimpleDataSource();
        postgres.setServerNames(new String[] {"localhost"});
        postgres.setPortNumbers(new int[] {5432});
        postgres.setDatabaseName("store");
        postgres.setUser(user);
        postgres.setPassword(password);

        DataSource dataSource = postgres;
        System.out.println(findSkuById(dataSource, 1L));
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing environment variable " + name);
        }
        return value;
    }

    // Repository depends only on the DataSource interface.
    public static Optional<String> findSkuById(
            DataSource dataSource, long itemId) throws SQLException {

        String sql = "SELECT sku FROM inventory_item WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, itemId);
            try (ResultSet result = statement.executeQuery()) {
                if (result.next()) {
                    return Optional.of(result.getString("sku"));
                }
                return Optional.empty();
            }
        }
    }
}
```

To run the example, PostgreSQL must be running at the specified address/port, the database and table must exist, the account must have `SELECT` privileges, both environment variables must have values, and the driver must be on the classpath. For the sample row, the result is `Optional[SKU-001]`.

Notable points:

1. `PGSimpleDataSource` is the **concrete configuration class**. Setting the host, port, and credentials happens only during initialization.
2. `findSkuById` accepts **`DataSource` instead of `PGSimpleDataSource`**; the method does not need to know the driver or the connection-opening procedure.
3. `getConnection()` is called **at the moment data access is needed**, avoiding holding one `Connection` forever across multiple requests.
4. `PreparedStatement` receives the `?` parameter via `setLong()`, rather than concatenating user values into the SQL string.
5. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` after the query. Since the example uses the unpooled `PGSimpleDataSource`, each connection acquisition typically establishes a physical connection.

**You do not turn `PGSimpleDataSource` into a pool merely by using a variable of type `DataSource`.** The actual object type created by the initialization code still determines the allocation behavior.

## 5. Pooled Example: `HikariDataSource`

In applications handling many requests, creating a physical connection per query incurs TCP setup, authentication, and session initialization overhead. A **connection pool** keeps a group of physical connections so multiple units of work can borrow and return them.

A popular example is **HikariCP**. This library provides `HikariDataSource` implementing `DataSource`; the application needs both the HikariCP dependency **and** the DBMS's JDBC driver. Below is an illustrative configuration (numbers must be tuned according to actual load and DBMS connection limits):

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import javax.sql.DataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl("jdbc:postgresql://localhost:5432/store");
config.setUsername(System.getenv("APP_DB_USER"));
config.setPassword(System.getenv("APP_DB_PASSWORD"));
config.setMaximumPoolSize(10);
config.setConnectionTimeout(10_000); // Wait time to acquire a connection: 10 seconds.

try (HikariDataSource pool = new HikariDataSource(config)) {
    DataSource dataSource = pool;

    // Reuse the findSkuById(DataSource, long) method from the example above.
    System.out.println(DataSourceExample.findSkuById(dataSource, 1L));
}
```

This snippet is intended for use inside a method (such as `main`) that declares `throws SQLException` or handles errors itself. In a real application, **a pool is typically initialized once at application startup and closed at application shutdown**; do not create and close a pool for every HTTP request.

### What Does the Pool Do When the Application Requests a Connection?

```text
                  DataSource / Pool
                      |
     +----------------+----------------+
     |                |                |
  Connection A     Connection B     Connection C
  (in use)         (idle)           (idle)
                      |
     getConnection() -> borrow B
                      |
               SQL / transaction
                      |
         Connection.close() -> return B
                      |
             B can be borrowed again
```

General sequence:

1. The pool is configured with the URL, credentials, maximum size, and appropriate timeouts.
2. `dataSource.getConnection()` requests **a logical connection**. If an idle physical connection is available, the pool may reuse it; if capacity remains, the pool may open another.
3. The application uses the connection within a short processing scope, then calls `close()`.
4. The pool returns the reusable physical connection to a ready state according to the library's mechanism; some connections may be discarded if broken or past max lifetime.
5. If all connections are busy and no more can be allocated, the request may have to **wait**, then fail with a timeout if the configured duration is exceeded.

From the JDBC code's perspective, both unpooled and pooled sources have `getConnection()` and `close()`. **Do not assume every `close()` closes a socket**, because for a pool it usually marks the connection as returned to the source.

## 6. Who Owns `DataSource` and Who Owns `Connection`?

In application architecture, distinguish the lifecycles of the **connection source** and a **borrowed connection**:

| Resource | Typically Created By | Expected Lifespan | Who Ends the Lifecycle? |
| --- | --- | --- | --- |
| Simple `DataSource` | Bootstrap/configuration or framework | Tied to application configuration | Owner of the configuration/application |
| Pooled `DataSource` | Bootstrap, dependency injection container, or application server | Typically spans the application lifecycle | Owner of the pool/container |
| `Connection` obtained from source | Repository/service when work is needed | One unit of work or one transaction | The borrower, or managed by a transaction manager |
| `PreparedStatement` | Component executing the query | Within the scope of the SQL operation | The component that created the statement |
| `ResultSet` | Returned by Statement | Within the scope of reading results | The reader; should be closed explicitly |

A repository should receive `DataSource` via its constructor rather than creating a new source inside each method:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int setQuantity(long itemId, int quantity) throws SQLException {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity cannot be negative");
        }
        String sql = "UPDATE inventory_item SET quantity = ? WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setInt(1, quantity);
            statement.setLong(2, itemId);
            return statement.executeUpdate();
        }
    }
}
```

The repository class only holds the `DataSource` to request connections when needed. **Do not store a shared `Connection` as a static field or share it across concurrent requests**, because a connection carries session/transaction state and is generally not designed for concurrent business tasks operating simultaneously on the same connection.

### Note When Using a Framework Transaction Manager

With frameworks like Spring, if a transaction manager is responsible for allocating a connection for the entire transaction, data-access code must use the framework's prescribed mechanism to obtain/release connections (e.g., `JdbcTemplate`, `DataSourceUtils`, or framework-managed repository classes). Do not open a new connection directly with `dataSource.getConnection()` and assume it will participate in the framework-managed transaction. Exact rules depend on transaction configuration and the `DataSource` type.

## 7. Keeping One Connection Across a Transaction

Each call to `getConnection()` may return **a different connection**. If two SQL statements must be committed or rolled back as a single unit, run them on **the same `Connection`** and manage the transaction explicitly.

Example of transferring `units` of stock from one warehouse/item row to another in the `inventory_item` table defined earlier:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void transferStock(
        DataSource source, long fromId, long toId, int units)
        throws SQLException {

    if (units <= 0 || fromId == toId) {
        throw new IllegalArgumentException("Invalid stock transfer parameters");
    }

    try (Connection connection = source.getConnection()) {
        boolean previousAutoCommit = connection.getAutoCommit();
        try {
            connection.setAutoCommit(false);

            String decreaseSql =
                    "UPDATE inventory_item SET quantity = quantity - ? " +
                    "WHERE id = ? AND quantity >= ?";
            String increaseSql =
                    "UPDATE inventory_item SET quantity = quantity + ? " +
                    "WHERE id = ? AND quantity <= ?";

            try (PreparedStatement decrease =
                         connection.prepareStatement(decreaseSql);
                 PreparedStatement increase =
                         connection.prepareStatement(increaseSql)) {

                decrease.setInt(1, units);
                decrease.setLong(2, fromId);
                decrease.setInt(3, units);
                if (decrease.executeUpdate() != 1) {
                    throw new SQLException("Source not found or insufficient stock");
                }

                increase.setInt(1, units);
                increase.setLong(2, toId);
                increase.setInt(3, Integer.MAX_VALUE - units);
                if (increase.executeUpdate() != 1) {
                    throw new SQLException("Target not found or limit exceeded");
                }
            }

            connection.commit();
        } catch (SQLException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        } finally {
            connection.setAutoCommit(previousAutoCommit);
        }
    }
}
```

The key point in the example is **requesting a connection only once for both updates**. If the second operation fails, `rollback()` undoes prior changes within the transaction scope (provided the DBMS and table support transactions under the respective configuration). Data is further protected by the `CHECK (quantity >= 0)` constraint and update conditions to prevent negative quantities or `INTEGER` overflow.

When using a pool, **restore connection state** such as `autoCommit` before returning the connection to the pool, or let a properly configured transaction manager/pool perform resets according to their contract. The example code illustrates manual JDBC transactions; in real systems, use a consistent transaction boundary and handle state-restoration errors appropriately for the framework.

## 8. Registering `DataSource` via JNDI or Dependency Injection

In some application servers, `DataSource` is configured outside Java code and **looked up via JNDI (Java Naming and Directory Interface)**:

```java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public static DataSource lookupDataSource() throws NamingException {
    InitialContext context = new InitialContext();
    return (DataSource) context.lookup("java:comp/env/jdbc/StoreDB");
}
```

The name `java:comp/env/jdbc/StoreDB` is only an example. The server must configure the resource with that name, driver, and appropriate permissions. **A standard Java SE application does not automatically have a JNDI datasource unless a provider/context is set up.**

In applications using dependency injection, `DataSource` is typically provided via constructor:

```java
public final class InventoryService {
    private final InventoryRepository repository;

    public InventoryService(DataSource source) {
        this.repository = new InventoryRepository(source);
    }
}
```

This snippet assumes `InventoryRepository` from the previous section and `javax.sql.DataSource` have been imported. Spring Boot and many frameworks can create a pool and a `DataSource` bean from application configuration; pool initialization and shutdown rules depend on the framework. Business code still only needs the `DataSource` interface.

## 9. Important Operational Parameters of a Connection Pool

When using a pool, configuration values must be chosen based on actual load, DBMS limits, and the number of application instances.

| Parameter/Mechanism | Meaning | Notes |
| --- | --- | --- |
| Maximum pool size | Maximum number of physical connections the pool holds | The sum of connections across **all instances** can exceed DBMS limits if each instance is configured too large |
| Connection wait timeout | How long a request waits for the pool to allocate a connection | Timing out usually causes an allocation error; monitor pool saturation |
| Maximum lifetime | How long the pool expects to keep a connection before replacing it | Must consider database, network/load balancer timeouts, and pool policy |
| Idle timeout / minimum idle | Managing idle connections | Not all libraries allow tuning every parameter independently |
| Validity check | Avoiding handing out broken connections | Pools may use `Connection.isValid()` or a validation query |
| Leak detection / metrics | Observing connections held too long and waiting requests | Does not replace closing connections in the proper scope |

For example: an application with **5 instances**, each with a max pool of **20**, can use up to **100 physical connections** from these instances alone, not counting administrative tasks, migrations, monitoring tools, and other services. Do not mechanically set pool size equal to HTTP thread count; an oversized pool can overload the DBMS due to excessive concurrent queries.

Most pools implement mechanisms to handle broken connections. However, if the application holds connections for long periods, forgets to close `ResultSet`, or runs overly long transactions, the pool will still run out even when connection settings are correct.

## 10. Common Errors When Obtaining Connections via `DataSource`

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot connect to database | Wrong URL, host, port, TLS, credentials, or DBMS not running | Check source configuration, network, and permissions |
| Missing driver error | JDBC driver library missing from runtime classpath | Add the right driver for the DBMS and Java runtime |
| Wait for connection then timeout | Pool out of idle connections, overly long transactions, or connection leak | Monitor active/idle/waiting, bound processing time, and close connections |
| Unusual spike in DBMS connections | Creating a new pool per request or per repository | Create one source/pool tied to the application lifecycle and reuse it |
| Query fails after request ends | `Connection` or `ResultSet` closed; using resources past their scope | Read all results and process within `try-with-resources` |
| Inconsistent data between two updates | Each operation gets its own connection without a shared transaction | Use the same `Connection` or a transaction manager |
| Framework transaction excludes query | Obtaining a connection directly outside the framework's transaction mechanism | Use data-access/connection APIs compatible with the transaction manager |
| Connection encounters unexpected state | Returning a connection to the pool with altered autocommit/isolation/session | Define clear transaction boundaries, reset state per pool/framework mechanism |
| Data type errors after changing driver | SQL dialect, driver, or DBMS differences | Test operations and data types on the target driver |

To diagnose, check `SQLException.getSQLState()`, vendor error codes, pool logs, active connection counts, and long-running queries on the DBMS side. Do not log passwords or sensitive data.

## 11. Practice Principles to Remember

1. **Create `DataSource` in configuration management**, then pass it to repositories/DAOs; avoid repeatedly creating pools per request.
2. **Borrow connections late, return early**, while keeping the same connection across an entire transaction that requires atomicity.
3. **Always close `Connection`, `PreparedStatement`, and `ResultSet` in the proper scope**. With a pool, `close()` is typically the act of returning the connection to the source.
4. **Do not share a `Connection` across concurrent requests**. The `DataSource`/pool itself is designed to allocate connections for independent units of work.
5. **Protect connection configuration** with environment variables or an appropriate secrets store; avoid placing passwords in source code.
6. **Check DBMS limits before increasing pool size**. Monitor wait time, active connections, and transaction duration.
7. **Distinguish standard features from implementation details**: `javax.sql.DataSource` and `getConnection()` are JDBC API; `PGSimpleDataSource`, `HikariDataSource`, and specific settings belong to the library or driver.

## 12. Self-Study Questions

**Question 1.** Two `DataSource` instances are both passed to a repository under the same interface. One is `PGSimpleDataSource`, the other is `HikariDataSource`. Do they necessarily allocate connections using the same mechanism?

*Answer:* No. The interface is the same, but `PGSimpleDataSource` normally opens a physical connection when called; `HikariDataSource` has a pool to borrow and reuse connections.

**Question 2.** Why is calling `Connection.close()` still necessary when using a connection pool?

*Answer:* Because the application must return the logical connection to the pool after finishing work. Forgetting to close makes the pool think the connection is still in use and can exhaust allocatable resources.

**Question 3.** A transaction needs to update two tables. Should you call `dataSource.getConnection()` separately for each query and expect `commit()` on the second connection to apply to both?

*Answer:* No. For manual JDBC transactions, related statements must run on **the same `Connection`**; or use the framework's proper transaction manager.

**Question 4.** An application has 4 instances, each limited to 25 connections in its pool. What is the maximum total number of connections these pools can reach?

*Answer:* Up to **100 connections** if all pools open up to their limit, excluding other clients accessing the DBMS.

**Question 5.** Why are `javax.sql.DataSource` and `com.zaxxer.hikari.HikariDataSource` not directly interchangeable names?

*Answer:* `DataSource` is the standard JDBC interface; `HikariDataSource` is an implementation class using the HikariCP library's connection pool. An application can declare a variable of type `DataSource` holding a `HikariDataSource` object.

## Key Takeaways

**`DataSource` is JDBC's standardized `Connection` allocation point**, decoupling data-access code from connection creation details. A `DataSource` may be unpooled, pooled, or container-managed; actual behavior depends on the implementation object and configuration. In applications, manage the `DataSource` lifecycle at the infrastructure layer, obtain a `Connection` scoped to a unit of work or transaction, close resources reliably, and monitor pool allocation capacity to avoid leaks or connection exhaustion.
