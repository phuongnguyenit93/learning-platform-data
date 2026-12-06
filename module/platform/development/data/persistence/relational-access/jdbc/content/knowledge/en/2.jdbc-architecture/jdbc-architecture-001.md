# Role of the `java.sql` and `javax.sql` Packages in JDBC Architecture

## 1. Context: What Problem Does JDBC Solve?

**JDBC (Java Database Connectivity)** is Java's standard API for applications to access relational databases: opening connections, sending SQL statements, passing parameters, receiving results, managing transactions, and handling errors. JDBC provides common interfaces and data types; each database management system's JDBC driver implements the actual communication with PostgreSQL, MySQL, SQL Server, Oracle, or another DBMS.

In JDBC architecture, two key packages play complementary roles:

- **`java.sql`** provides the core components for *working on a connection*: connecting, executing SQL, reading results, transactions, metadata, and exceptions.
- **`javax.sql`** adds contracts for *providing and managing connections*, supporting connection pooling, connections used in distributed transactions, and the `RowSet` model.

Modern JDBC applications typically obtain a `Connection` from a `javax.sql` `DataSource`, then use `Connection`, `PreparedStatement`, and `ResultSet` from `java.sql` to manipulate data. Thus, the two packages do not compete with or replace each other.

### Learning Objectives

After this lesson, you will be able to identify which classes/interfaces belong to each package, distinguish `DriverManager` from `DataSource`, understand the flow of obtaining a connection → running SQL → closing resources, and decide when a connection pool or XA transaction is needed.

## 2. Relationship Diagram Between the Two Packages

~~~mermaid
flowchart TD
    A["Java application"] --> B{"Obtain connection"}
    B --> C["DataSource<br/>(javax.sql)"]
    B --> D["DriverManager<br/>(java.sql)"]
    C --> E["Connection<br/>(java.sql)"]
    D --> E
    E --> F["PreparedStatement / CallableStatement<br/>(java.sql)"]
    F --> G[("Relational database<br/>via JDBC driver")]
    F --> H["ResultSet<br/>(java.sql)"]
    I["Connection pool or XA provider<br/>(implements javax.sql)"] -. "may back" .-> C
~~~

`DataSource` is an **interface**, not inherently synonymous with a connection pool: an implementation may create connections directly or use a pool. `DriverManager` is a simple entry point provided by JDBC, usually suitable for small programs and learning examples. Both ultimately provide a `java.sql.Connection` object for the application to use.

| Aspect | `java.sql` | `javax.sql` |
|---|---|---|
| Focus | Executing SQL operations and managing connection state | Abstracting connection sources, infrastructure integration, and `RowSet` support |
| Common components | `DriverManager`, `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, `SQLException` | `DataSource`, `ConnectionPoolDataSource`, `PooledConnection`, `XADataSource`, `XAConnection`, `RowSet` |
| Who uses it? | Most repository/DAO code executing SQL | Configuration layer, DI containers, connection pools, transaction managers; sometimes code handling `RowSet` |
| Typical tasks | Querying, updating, batching, commit/rollback, reading metadata | Allocating connections, reusing physical connections, integrating distributed transactions |

## 3. `java.sql`: Core JDBC Components

### 3.1. Opening a Connection: `Driver` and `DriverManager`

`java.sql.Driver` is the contract that a JDBC driver implements so Java can communicate with a specific database management system. `DriverManager` manages registered drivers and selects a matching driver by JDBC URL when `getConnection(...)` is called.

For example, with the appropriate driver on the classpath/module path and the database configured:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public class JdbcConnectExample {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String username = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        try (Connection connection =
                     DriverManager.getConnection(url, username, password)) {
            System.out.println("Connected successfully: " + !connection.isClosed());
        }
    }
}
~~~

A JDBC URL has a driver-dependent syntax, such as `jdbc:postgresql://localhost:5432/appdb`. This is an example URL structure, not a mandatory setting. With modern JDBC drivers supporting Java Service Provider, it is usually unnecessary to manually call `Class.forName(...)` to load the driver; however, the appropriate driver JAR must still be present in the application.

**Limitation:** `DriverManager.getConnection(...)` itself does not provide a standard pooling mechanism. When an application opens many connections frequently, organizing around `DataSource` is more flexible.

### 3.2. `Connection`: Session and Transaction

`Connection` represents a logical connection that application code uses to work with the database. Key operations:

- `prepareStatement(sql)` creates a parameterized SQL statement; `createStatement()` creates a plain statement; `prepareCall(sql)` invokes a stored procedure.
- `setAutoCommit(false)`, `commit()`, and `rollback()` control a **local transaction** on that connection itself.
- `setTransactionIsolation(...)`, `getMetaData()`, `setReadOnly(...)`, and `setSavepoint()` manage session or transaction characteristics when supported by the driver/database.
- `close()` releases the logical connection; if obtained from a pool, this command normally returns the connection to the pool for reuse.

By default, a new `Connection` is usually in auto-commit mode: each completed statement is committed according to JDBC rules. To make multiple SQL operations atomic, disable auto-commit and manage `commit`/`rollback` yourself, or use a framework's transaction manager.

### 3.3. `Statement`, `PreparedStatement`, `CallableStatement`

| Interface | Purpose | Suitable Case |
|---|---|---|
| `Statement` | Executes SQL strings without bound parameters | Static SQL, such as administrative tools |
| `PreparedStatement` | SQL with `?` placeholders and typed bound values | Regular queries/updates, especially with user-supplied data |
| `CallableStatement` | Calls stored procedures; can receive OUT parameters | Systems using stored procedures |

`PreparedStatement` passes **values** separately from SQL syntax, reducing SQL injection risk compared to direct string concatenation. The `?` placeholder only substitutes for values, **not** table names, column names, or SQL keywords. Dynamic SQL identifiers must be controlled with an allowlist.

Important methods: `executeQuery()` returns a `ResultSet` for queries, `executeUpdate()` returns the affected row count for DML (or 0 for some statements that do not return a row count), `execute()` is used when flexible result-type handling is needed; `addBatch()` and `executeBatch()` support batching.

### 3.4. `ResultSet`, Data Types, Metadata, and Errors

`ResultSet` lets you iterate row by row using `next()` and read data via `getString(...)`, `getLong(...)`, `getBigDecimal(...)`, `getTimestamp(...)`, and other appropriate getters. SQL `NULL` values must be handled properly: object getters can return `null`; for some primitive getters, use `wasNull()` when you must distinguish `NULL` from a default value.

Other API groups in `java.sql` are also important:

- **SQL/JDBC types:** `Types`, `JDBCType`, `SQLType`; complex data types such as `Blob`, `Clob`, `NClob`, `SQLXML`, `Array`, `Struct`.
- **Metadata:** `DatabaseMetaData` describes driver/database capabilities, tables/columns; `ResultSetMetaData` describes result columns; `ParameterMetaData` describes parameters when supported.
- **Errors and warnings:** `SQLException` provides the message, `SQLState`, vendor error code, and chained exceptions; subclasses such as `SQLTransientException` and `SQLIntegrityConstraintViolationException` help categorize situations.

To avoid resource leaks, use `try-with-resources` for `Connection`, `Statement`, and `ResultSet`. The closing order is the reverse of the resource declaration order.

## 4. `javax.sql`: Connection Sources and Extensions

### 4.1. `DataSource`: Preferred Connection Entry Point

`DataSource` is the standard interface containing `getConnection()` and `getConnection(username, password)`. Concrete implementations typically come from a JDBC driver, connection pool library, or application server. Business code depends only on this interface, making connection configuration changes and testing easier.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class UserRepository {
    private final DataSource dataSource;

    // DataSource is provided by application configuration, DI, or container.
    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findEmailById(long userId) throws SQLException {
        String sql = "SELECT email FROM users WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, userId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return Optional.empty();
                }
                return Optional.ofNullable(resultSet.getString("email"));
            }
        }
    }
}
~~~

In the example above, **`DataSource` belongs to `javax.sql`**, whereas **`Connection`, `PreparedStatement`, `ResultSet`, and `SQLException` all belong to `java.sql`**. The query code does not need to know whether the connection is provided by a pool or directly by the driver. The `users` table and `id`, `email` columns are an illustrative schema; replace them with your actual schema when running.

Note that specific configuration such as URL, username, password, pool size, and timeouts is usually handled by the library, driver, or framework; there is no single common set of URL/pool configuration setters across all `DataSource` implementations.

### 4.2. Connection Pooling: Reusing Physical Connections

Establishing a database connection has significant cost. A connection pool manages a set of physical connections that are already open or can be opened on demand; the application borrows a logical connection and returns it after use.

~~~mermaid
sequenceDiagram
    participant App as Repository / Service
    participant DS as Pool-backed DataSource
    participant Pool as Connection pool
    participant DB as Database
    App->>DS: getConnection()
    DS->>Pool: Borrow available connection
    Pool-->>App: Connection (logical handle)
    App->>DB: SQL via Connection
    DB-->>App: Results
    App->>Pool: connection.close()
    Note over Pool: Returned to pool; physical connection<br/>is usually kept for reuse
~~~

Contracts in `javax.sql` related to pooling:

- `DataSource`: the API that **applications** usually call to obtain a connection.
- `ConnectionPoolDataSource`: the API for a **pool manager** to obtain a `PooledConnection` from a compatible connection source; DAO code does not usually call it directly.
- `PooledConnection`: represents a physical connection source and provides logical connection handles; supports close/error event notifications via `ConnectionEventListener`.

A pooling-enabled `DataSource` can be built using a pool library's own implementation; **not** every `DataSource` is required to implement `ConnectionPoolDataSource`.

**Operational rule:** always call `close()` after use, even when pooling is enabled. Forgetting to close connections will exhaust the pool; closing properly usually *returns* the logical connection to the pool rather than closing the physical socket. Do not share a single `Connection` across multiple threads performing concurrent operations without explicit guarantees from the driver.

### 4.3. Distributed Transactions: `XADataSource` and `XAConnection`

`Connection.commit()` in `java.sql` controls a **local transaction** on a single connection. If a transaction must coordinate multiple participating resources, such as two different databases, a transaction manager can use the XA/two-phase commit protocol.

- `XADataSource` provides `XAConnection` for environments with an XA transaction manager.
- `XAConnection` allows obtaining both a JDBC `Connection` and an `XAResource` (in `javax.transaction.xa`) for the transaction manager to coordinate.
- XA has higher configuration/operational overhead; do not use it merely because an application runs multiple SQL statements on **one** database.

In an application where a framework/container manages transactions, avoid manually mixing `commit()` or `rollback()` calls with the transaction manager owning the same connection.

### 4.4. `RowSet` and Subpackages

`javax.sql.RowSet` extends `ResultSet` and adds the JavaBeans model, properties, and listeners, making it more convenient to represent row data in some applications. `javax.sql.RowSetEvent` and `RowSetListener` support change notifications.

Several concrete `RowSet` types reside in **a different package, `javax.sql.rowset`**, not directly inside `javax.sql`:

| Type | Role |
|---|---|
| `JdbcRowSet` | Connected RowSet wrapping operations on a JDBC ResultSet |
| `CachedRowSet` | Can hold fetched data in memory for processing when disconnected |
| `WebRowSet` | Extends CachedRowSet, supporting XML representation of data |
| `FilteredRowSet` | Allows filtering visible rows according to a predicate |
| `JoinRowSet` | Combines data from compatible RowSets |

RowSet is useful for certain disconnected data tasks, but it is not the default choice for every repository. In typical web applications, reading a `ResultSet` and mapping it to DTO/domain objects is usually simpler and clearer.

## 5. Comparing the Two Ways to Obtain Connections

| Criterion | `DriverManager.getConnection(...)` | `DataSource.getConnection()` |
|---|---|---|
| Connection creation API | `java.sql.DriverManager` | `javax.sql.DataSource` |
| How it is configured | Pass URL and credentials at call time | Prepare an implementation via configuration/DI/container |
| Pooling | Not provided by `DriverManager` itself | Can integrate a pool depending on the implementation |
| Suitable for | Learning examples, small tools, connection checks | High-request backends, long-running applications |
| Return type | `java.sql.Connection` | `java.sql.Connection` |
| Downstream query code | Uses `java.sql` API | Still uses `java.sql` API |

In high-request production environments, configuring a shared `DataSource` and injecting it into DAOs/repositories avoids repeating connection parameters and centralizes pool, timeout, and credential management. Using `DataSource` does **not** automatically guarantee good performance: you must choose an appropriate implementation and configure the pool properly.

## 6. Transaction Example with `DataSource` and `java.sql.Connection`

The account transfer scenario illustrates how **`javax.sql` provides the connection** while **`java.sql` executes two changes within the same local transaction**:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountTransfer {
    public static void transfer(
            DataSource dataSource, long fromId, long toId, BigDecimal amount)
            throws SQLException {

        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer transaction");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                String debitSql = """
                        UPDATE accounts
                        SET balance = balance - ?
                        WHERE id = ? AND balance >= ?
                        """;
                try (PreparedStatement debit = connection.prepareStatement(debitSql)) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new SQLException("Source account does not exist or has insufficient balance");
                    }
                }

                String creditSql =
                        "UPDATE accounts SET balance = balance + ? WHERE id = ?";
                try (PreparedStatement credit = connection.prepareStatement(creditSql)) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new SQLException("Destination account does not exist");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException exception) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    exception.addSuppressed(rollbackError);
                }
                throw exception;
            }
        }
    }
}
~~~

The example uses Java 15+ (text block) and assumes an `accounts` table with columns `id` and `balance`, running on a database with transactions and an appropriate isolation level. The `balance >= ?` condition in the `UPDATE` statement reduces the risk of overdrafting during concurrent transactions; other invariants still require constraints and testing appropriate for the actual database.

Both `UPDATE` statements use **the same `Connection`**. If the second statement fails, `rollback()` undoes the first statement. If both succeed, `commit()` confirms the transaction. `try-with-resources` always closes the logical connection afterward; the connection pool, if present, is responsible for returning the connection and resetting connection state. In systems using a Spring/Jakarta EE transaction manager, let the framework manage transaction boundaries instead of manual handling like this.

## 7. Common Points of Confusion

1. **Is `javax.sql` an external Java EE/Jakarta EE library outside the JDK?** No. `javax.sql` is a standard **Java SE** JDBC API and keeps the `javax.sql` namespace. Do not change the import to `jakarta.sql`.
2. **Do you have to use `javax.sql` to run SQL?** No. `DriverManager` from `java.sql` is enough for basic flows. `DataSource` is useful when connection configuration and management need flexibility.
3. **Does using `DataSource` automatically mean there is a connection pool?** No. Pooling depends on the implementation and configuration.
4. **Is `ConnectionPoolDataSource` what you inject into a repository?** Normally no. Repositories only need `DataSource`; the pool manager uses the lower-level APIs when supported by the implementation.
5. **Does `ResultSet` belong to `javax.sql` because `RowSet` is there?** No. `ResultSet` belongs to `java.sql`; `RowSet` belongs to `javax.sql` and extends `ResultSet`.
6. **Is XA needed for a transaction with multiple SQL statements?** No. A single `Connection` with commit/rollback already supports local transactions; XA is for coordinating multiple resources.
7. **Which module do `java.sql` and `javax.sql` live in since Java 9?** Both are exported by the JDK module `java.sql`. In `module-info.java`, you can declare `requires java.sql;`. Meanwhile, interfaces like `CachedRowSet` in `javax.sql.rowset` belong to module `java.sql.rowset` and require `requires java.sql.rowset;` if used in a named module.

## 8. Choosing APIs in a JDBC Project

When starting a relational data access feature:

1. Prepare the right JDBC driver for the database; centralize URL, credentials, and timeouts in the configuration layer.
2. For applications with many requests or requiring DI, provide a `DataSource` to repositories/services; consider pooling depending on actual load.
3. Open a `Connection` within the operation scope; use `PreparedStatement` with parameter binding.
4. Iterate `ResultSet`, map data to domain types, and handle SQL NULL and errors.
5. For multiple updates requiring atomicity, use a local transaction on the same connection or the corresponding transaction manager.
6. Close all resources with `try-with-resources`; monitor borrow duration and active connection counts if a pool is used.

**Takeaway:** `javax.sql.DataSource` returns `java.sql.Connection`; `Connection` creates `java.sql.PreparedStatement`; queries return `java.sql.ResultSet`. That is the most important division of responsibilities between the two packages in JDBC architecture.

### Official References

- [Java SE 21 API — `java.sql`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/package-summary.html)
- [Java SE 21 API — `javax.sql`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/package-summary.html)
- [Java SE 21 API — `javax.sql.rowset`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql.rowset/javax/sql/rowset/package-summary.html)
