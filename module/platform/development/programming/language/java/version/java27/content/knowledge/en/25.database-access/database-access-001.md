# JDBC, drivers, and DataSource

Java applications often need to read, write, and manage transactions with a relational database. To connect to many database management systems (DBMS) under a unified API model, Java provides **JDBC** (*Java Database Connectivity*). However, the three terms **JDBC**, **JDBC driver**, and **`DataSource`** do not serve the same role:

- **JDBC API** is the standard set of interfaces and classes describing how to create connections, execute SQL, read results, and manage transactions.
- **JDBC driver** is the implementation provided by a database vendor or project that translates JDBC calls into communication with a specific DBMS.
- **`DataSource`** is an abstraction that provides a `Connection` to the application. It decouples configuring, creating, or borrowing connections from business code and can be backed by a connection pool.

This lesson belongs to the **Database Access** chapter in the **JAVA_VERSION_JAVA27 – Java 27 and Related Knowledge** module. The content uses the JDBC API currently applicable in Java SE 27, prioritizing `DataSource`, `PreparedStatement`, and `try-with-resources`. Older techniques such as requiring `Class.forName(...)` to load every driver or manually managing a shared connection will **not** be treated as the default approach.

## 1. The big picture: where does JDBC fit?

```text
              Java application
                     |
             Repository / DAO
                     |
                     v
            javax.sql.DataSource
               getConnection()
                     |
                     v
             java.sql.Connection
                     |
           PreparedStatement
                     |
          executeQuery/Update
                     |
                     v
                 JDBC driver
                     |
           Protocol / DB client
                     |
                     v
                  Database
```

This architecture shows that the application **codes against JDBC interfaces**, while the driver determines how to communicate with PostgreSQL, MySQL, SQL Server, or a specific DBMS. Drivers do not necessarily use the same protocol, extended SQL syntax, data type rules, or pooling strategy.

### 1.1. Common standard components

| Component | Package/module | Role |
| --- | --- | --- |
| `Driver` | `java.sql` / `java.sql` | Interface of a JDBC driver |
| `DriverManager` | `java.sql` / `java.sql` | Manages/selects drivers and opens connections directly via a JDBC URL |
| `DataSource` | `javax.sql` / `java.sql` | Factory/abstraction for obtaining a `Connection` |
| `Connection` | `java.sql` / `java.sql` | Session with the database; transactions, statements, and metadata |
| `PreparedStatement` | `java.sql` / `java.sql` | Parameterized SQL statement with placeholders |
| `ResultSet` | `java.sql` / `java.sql` | Iterates over query result rows |
| `SQLException` | `java.sql` / `java.sql` | JDBC error information, SQLState, and vendor error code |
| `DatabaseMetaData` | `java.sql` / `java.sql` | Capabilities and information about the database/driver |
| `ConnectionPoolDataSource`, `PooledConnection` | `javax.sql` / `java.sql` | Contracts for infrastructure managing pooled connections |

**`javax.sql` remains the current standard package in the `java.sql` module of Java SE 27.** The `javax` prefix does not mean this API is obsolete or must be manually changed to `jakarta.sql`. For JDBC `DataSource`, use `javax.sql.DataSource`.

### 1.2. JDBC is not an ORM

JDBC provides primitives for sending SQL and reading data; it **does not automatically map** each table to a Java object, generate migrations, or manage every business transaction boundary. A repository can map a `ResultSet` to a Java `record` or class; ORM frameworks, if used, build on top of one or more abstraction layers rather than changing the fundamental role of the driver and connection.

## 2. What is a JDBC driver?

A JDBC driver provides an implementation of `java.sql.Driver` along with the JDBC objects required to connect to a specific DBMS.

```java
package java.sql; // Package name belongs to the standard API; do not declare this yourself.

public interface Driver {
    // Abbreviated: methods such as connect, acceptsURL,
    // getPropertyInfo, getMajorVersion, and getMinorVersion.
}
```

The snippet above only illustrates the concept; **do not** copy this pseudocode into a project. Applications do not need to write their own driver unless they are actually building a connector for a new DBMS or protocol.

### 2.1. The JDBC URL and driver must be compatible

A JDBC URL typically begins with the `jdbc:` prefix:

```text
jdbc:postgresql://db.example.internal:5432/appdb
jdbc:mysql://db.example.internal:3306/appdb
jdbc:sqlserver://db.example.internal:1433;databaseName=appdb
```

These are **illustrative forms**: syntax, TLS parameters, value encoding, and options must be taken from the documentation of the driver/vendor in use. Not all JDBC URLs share the same format, and a driver for one DBMS does not inherently understand another DBMS's URL.

Example:

```java
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;

String url = "jdbc:postgresql://db.example.internal:5432/appdb";

try {
    Driver driver = DriverManager.getDriver(url);
    System.out.println(driver.getClass().getName());
} catch (SQLException ex) {
    System.err.println("No suitable registered driver: " + ex.getMessage());
}
```

`getDriver(url)` looks up a driver that can accept the URL among the set of drivers available to the caller; it **does not attempt** to log in to the DB, nor does it prove that credentials or the network are working.

### 2.2. Making the driver available at runtime

The JDK's `java.sql` module defines the **JDBC contract**; it does not mean the JDK bundles drivers for every DBMS. An application must include a **compatible driver** on the classpath/module path or via the framework/deployment dependency loading mechanism.

For example, application code may compile because `DataSource` is in Java SE, yet still fail to connect if the JDBC driver or runtime configuration for the chosen database is missing.

Do not hardcode dependency versions into this lesson: use a driver version that is still supported and compatible with the system's **JDK, database server, connection method, and security policy**.

## 3. Driver discovery: `Class.forName` is not mandatory in modern applications

`DriverManager` has a mechanism for finding drivers during initialization, including **service-provider loading** for `java.sql.Driver`. Modern JDBC drivers usually advertise their provider, for example via service metadata or the corresponding module mechanism, allowing `DriverManager` to discover them without the application loading them manually:

```java
// Calling the line below explicitly is usually unnecessary for a modern JDBC driver:
// Class.forName("org.postgresql.Driver");
```

Instead, once the dependency is present at runtime:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

static Connection openForTool(
        String url, String user, String password)
        throws SQLException {
    return DriverManager.getConnection(url, user, password);
}
```

`DriverManager` selects a suitable driver from the set of loaded/registered drivers. Depending on the class loader/module layer and packaging, a driver might not be discovered even if its JAR file exists in some directory; **being on disk** does not mean **it has been placed on the runtime**.

Occasionally, special integration code needs to load a driver explicitly, but that is a situation requiring clear justification, **not the default workflow of modern JDBC**.

### 3.1. Service providers and modules

For an application with `module-info.java`, you must declare read access to JDBC:

```java
module com.example.orders {
    requires java.sql;
}
```

In addition, the driver implementation must be **available and resolved** in the actual deployment configuration. Using the module path, classpath, service provider, or the driver's module depends on packaging/runtime; do not assume `requires java.sql` automatically downloads a driver from the Internet.

When encountering `No suitable driver`, verify:

1. Is the driver dependency actually present at **runtime**?
2. Does the JDBC URL have the correct prefix/syntax supported by the driver?
3. Is the driver provider recognized in the class loader/module environment?
4. Is a missing-driver error being confused with a network, authentication, or TLS configuration error after the driver was already selected?

Do not fix `No suitable driver` by unconditionally adding `Class.forName` to all projects.

## 4. `DriverManager` and `DataSource`: choosing how to open a connection

`DriverManager` and `DataSource` can both lead to a `Connection`, but their intended usage differs.

| Criterion | `DriverManager` | `DataSource` |
| --- | --- | --- |
| How to obtain a connection | `DriverManager.getConnection(url, ...)` | `dataSource.getConnection()` |
| Configuration coupled to calling code | Caller typically passes JDBC URL/credentials | Configuration resides in the `DataSource` implementation/deployment |
| Pooling management | Does not provide a connection pool per `getConnection` | **Can** be backed by a pool, depending on implementation |
| Changing database/driver | Connection-creating code may need changes | Repository only knows the `DataSource` abstraction |
| Best suited for | Small tools, direct operations, setup examples | Service applications, multiple repositories, resource-managed apps |

**`DataSource` is the recommended way in Java SE 27 to obtain connections.** That does not mean `DriverManager` is forbidden or deprecated: it remains a valid standard API, especially in small utilities and certain administrative tools.

### 4.1. Using `DriverManager` for simple operations

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

static boolean checkConnection(
        String jdbcUrl, String user, String password)
        throws SQLException {

    try (Connection connection =
            DriverManager.getConnection(jdbcUrl, user, password)) {
        return connection.isValid(2);
    }
}
```

`isValid(2)` asks the driver to check the connection within a timeout **in seconds** per the JDBC contract; actual responsiveness depends on the driver and network.

The example does not provide a real URL or database itself; it can only connect when the environment supplies a suitable driver, database, and credentials.

### 4.2. Using `DataSource` to avoid coupling repositories to infrastructure

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

final class HealthRepository {
    private final DataSource dataSource;

    HealthRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    boolean databaseAvailable() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return connection.isValid(2);
        }
    }
}
```

`HealthRepository` neither instantiates a vendor driver nor knows the JDBC URL or password. The startup/dependency injection component supplies a configured `DataSource`. This way, changing database and pool configuration may not require editing business code.

## 5. `DataSource` does not imply a connection pool

`javax.sql.DataSource` is a **factory** that supplies a `Connection`. The Java SE Javadoc distinguishes:

1. **Basic implementation:** creates ordinary JDBC connections.
2. **Pooling implementation:** issues logical `Connection` handles that participate in reusing physical connections, coordinating with a connection pool manager.
3. **Distributed-transaction implementation:** coordinates with a transaction manager when needed and typically integrates with a connection pool.

This means:

```java
DataSource dataSource = getConfiguredDataSource();
Connection connection = dataSource.getConnection();
```

**You cannot conclude** from the variable type `DataSource` that a pool is present. `getConfiguredDataSource()` here is a method provided by the framework/application; you must know the actual implementation and configuration.

### 5.1. Logical connection vs. physical connection

In a connection pool:

```text
         Application
              |
      dataSource.getConnection()
              |
              v
      Logical Connection handle
              |
              v
    [Connection pool manager]
        |        |       |
        v        v       v
      DB #1    DB #2   DB #3
        ^
        |
   handle.close() ---> Returned to pool for reuse
```

When the application calls `close()` on a logical connection, the pool usually reclaims the handle and reuses the underlying physical connection. With a basic implementation **without a pool**, `close()` may close the actual physical connection.

Business code normally **does not** use `javax.sql.PooledConnection` directly: that is an interface for pool/driver infrastructure, involving logical handle close events and physical connection management.

Do not build a naive connection pool by storing `Connection` objects in a `List` and sharing them across threads; managing transaction state, validation, failures, lifetime, and evicting broken connections requires a dedicated implementation.

### 5.2. Pool size does not equal the number of request threads

In an application with many virtual threads, the number of threads waiting on the database can be very large, yet you **should not** scale the number of physical connections to match the number of virtual threads. Choose pool size based on DB connection budget, number of applications/replicas, connection hold time, and query performance.

For example, 4 replicas × a maximum pool of 8 connections can demand up to 32 connections from those pools; budget must be reserved for other database workloads.

A pool is also a **natural concurrency limiter for connections**. Do not by default place a semaphore with the exact same limit right in front of `dataSource.getConnection()`; doing so easily creates two queuing layers without protecting any additional resource.

## 6. `Connection` lifecycle and `try-with-resources`

`Connection`, `PreparedStatement`, and `ResultSet` all support `AutoCloseable`. In modern JDBC code, **try-with-resources** is the standard way to close resources.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static long countCustomers(DataSource dataSource)
        throws SQLException {

    String sql = "SELECT COUNT(*) FROM customers";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql);
         ResultSet results = statement.executeQuery()) {

        if (!results.next()) {
            throw new SQLException("COUNT query returned no row");
        }
        return results.getLong(1);
    }
}
```

When exiting `try` — including via `return` or `SQLException` — Java closes `ResultSet`, `PreparedStatement`, and then `Connection` in **reverse order of declaration**.

With a pooled data source, `Connection.close()` returns the handle to the pool. With a basic data source, it releases the connection according to the implementation. **Regardless of the implementation, the caller must close the resources it borrowed.**

Do not do this:

```java
// Do not:
Connection shared = dataSource.getConnection();
// Storing shared in a static field for all requests to reuse.
```

A `Connection` typically carries session/transaction state. Sharing the same handle across multiple request threads can cause contention, broken transactions, and violations of driver concurrency guarantees. The shared resource should be the **DataSource/pool**, not a borrowed `Connection`.

### 6.1. When to borrow and return

Borrow a `Connection` only when genuinely ready to access the database and return it immediately when the corresponding transaction finishes. Avoid holding a connection while calling an external network API or waiting on unrelated long-running work.

```java
// Two separate steps when business logic does NOT require one spanning DB transaction:
Customer customer = readCustomer(dataSource, customerId);
String shippingQuote = callShippingService(customer); // Network wait.
saveShippingQuote(dataSource, customerId, shippingQuote);
```

These methods are illustrative. If business requirements demand atomic transactions, design appropriate transaction/outbox/consistency patterns rather than **mechanically** splitting transactions.

### 6.2. Errors when closing resources

When the `try` body throws an exception and a `close()` operation also throws an exception, `try-with-resources` preserves the primary exception and attaches `close` errors as **suppressed exceptions** where appropriate. Do not hand-write nested `finally` resource-closing blocks that accidentally mask the original error.

## 7. `PreparedStatement`: parameterizing SQL instead of string concatenation

A query that accepts user-supplied data must separate **SQL structure** from **parameter values**.

Do not concatenate input directly into SQL:

```java
// Unsafe if email comes from external input:
String sql = "SELECT id FROM customers WHERE email = '" + email + "'";
```

This code easily leads to SQL injection, broken character escaping, and difficult data type management.

Replace it with `PreparedStatement`:

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.OptionalLong;

static OptionalLong findCustomerId(
        DataSource ds, String email) throws SQLException {

    String sql = "SELECT id FROM customers WHERE email = ?";

    try (Connection connection = ds.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setString(1, email);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next()
                    ? OptionalLong.of(rows.getLong("id"))
                    : OptionalLong.empty();
        }
    }
}
```

JDBC parameter indices start at **1**, not 0. The `?` marker represents a **value**, not a table name, column name, operator, or arbitrary SQL fragment.

For example, you cannot use `ORDER BY ?` to accept an arbitrary column name as an identifier. For user-selected sort fields, you must **map to an allowlist of predefined identifiers** and construct SQL structure only from valid choices.

### 7.1. Benefits beyond security

`PreparedStatement` lets the driver handle data type binding and escaping, and can take advantage of query preparation/caching if supported by the DBMS/driver/pool. **Do not** assume every call is server-prepared or that every query becomes faster; execution details depend on the system.

Other methods such as `setLong`, `setBigDecimal`, `setBoolean`, and `setObject` allow type-specific value binding. For `null`, consider `setNull(index, java.sql.Types.X)` or a binding overload specifying the SQL type if required by the driver or column type.

## 8. `ResultSet`: iterating rows and mapping to Java

`ResultSet` represents the results of a query. When newly created, the cursor initially sits **before the first row**; `next()` must be called to advance it:

```java
import java.sql.*;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

record Customer(long id, String name) {}

static List<Customer> listCustomers(DataSource ds)
        throws SQLException {

    String sql = "SELECT id, name FROM customers ORDER BY id";
    List<Customer> result = new ArrayList<>();

    try (Connection connection = ds.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql);
         ResultSet rows = statement.executeQuery()) {

        while (rows.next()) {
            result.add(new Customer(
                    rows.getLong("id"),
                    rows.getString("name")));
        }
    }
    return List.copyOf(result);
}
```

`ResultSet.getString("name")` reads by **column label**, whereas `getLong(1)` reads by **1-based column index**. Using explicit names reduces bugs when the column order in `SELECT` changes.

### 8.1. Be careful with SQL `NULL`

`getString(...)` can return Java `null` if the SQL value is `NULL`. For primitive getters such as `getInt`/`getLong`, SQL `NULL` is usually returned as the primitive's default value; call `rows.wasNull()` **immediately after the relevant getter** when you need to distinguish `NULL` from `0`:

```java
long score = rows.getLong("score");
Long scoreOrNull = rows.wasNull() ? null : score;
```

Do not assume a primitive getter alone distinguishes all meanings of missing data.

### 8.2. Mapping date/time and numeric types

With drivers supporting modern JDBC mappings:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.OffsetDateTime;

BigDecimal amount = rows.getBigDecimal("amount");
LocalDate businessDate = rows.getObject("business_date", LocalDate.class);
OffsetDateTime recordedAt =
        rows.getObject("recorded_at", OffsetDateTime.class);
```

This is an **illustrative snippet** assuming `rows` is positioned on a valid row and the SQL column types/driver support the corresponding mappings. Not every DBMS has the same “timestamp with time zone” type or stores the same semantics. Choose `BigDecimal` for decimal monetary amounts requiring exactness; avoid converting monetary values into `double` and introducing unexpected rounding.

## 9. `SQLException` and diagnostic information

JDBC operations typically declare `throws SQLException`. This exception carries more information than just a message:

- `getMessage()`: error description.
- `getSQLState()`: status code following SQLState conventions provided by the driver.
- `getErrorCode()`: database vendor-specific error code.
- `getNextException()`: chained SQL errors if any.
- `getCause()`: underlying cause exception, if any.

```java
import java.sql.SQLException;

static void reportSQLException(SQLException ex) {
    for (Throwable problem : ex) {
        if (problem instanceof SQLException sql) {
            System.err.println(
                    "SQLState=" + sql.getSQLState()
                    + ", vendorCode=" + sql.getErrorCode());
        } else {
            System.err.println(problem.getClass().getSimpleName());
        }
    }
}
```

`SQLException` implements `Iterable<Throwable>`; iteration can include the root exception and chained/cause exceptions per API rules. Diagnostic data must be **logged in a controlled manner**, avoiding sending SQL containing sensitive data or credentials directly to end users.

### 9.1. Do not classify errors solely by message wording

An error message such as “duplicate key” can vary across DBMSs, versions, and locales. When you need to classify errors for handling, use SQLState, subclasses such as `SQLTransientException`/`SQLRecoverableException` where appropriate, and vendor error codes for the actual driver. **Do not** assume every `SQLException` is retryable.

When crossing layers:

```java
try {
    repository.save(customer);
} catch (SQLException ex) {
    throw new IllegalStateException("Could not save customer", ex);
}
```

This is illustrative code with `repository` and `customer` defined elsewhere. Always preserve the **cause** when wrapping an exception so operators can trace the incident.

## 10. Connection configuration and protecting secrets

Configuration items typically include:

| Item | Purpose | Notes |
| --- | --- | --- |
| JDBC URL | Specifies DBMS, host, port, database, and options | Syntax/vendor-specific; check TLS |
| Username/credentials | Authenticates the DB account | Obtain from secret manager or secure configuration |
| TLS/CA/hostname verification | Secures the transport channel | Configure per driver/server; avoid “trust all” |
| Pool maximum size | Caps borrowed connections | Size against total replicas and DB capacity |
| Borrow/acquisition timeout | Limits time waiting on the pool | Not uniformly standardized by `DataSource` |
| Connect/login timeout | Limits connection establishment | Distinct from borrow timeout |
| Query/statement timeout | Limits query execution time | Driver/DB dependent at execution |

Do not commit passwords into source code, do not log full JDBC URLs if they contain tokens/passwords, and do not return raw exceptions in public API responses when they expose system configuration.

### 10.1. Timeouts belong to different layers

`DataSource.setLoginTimeout(int seconds)` pertains to attempts to **establish a database connection** per the `CommonDataSource` contract; it is **not** a guarantee that every pool applies it as a borrow timeout when waiting for a handle in a queue.

`Statement.setQueryTimeout(int seconds)` applies to statement execution per the driver, while `Connection.setNetworkTimeout(...)` pertains to network operations per the JDBC contract when supported. The final deadline policy also needs testing against the real driver and database.

Do not treat a single timeout setting as sufficient for the whole request; you typically need to separate pool wait time, connection time, query execution, and business deadline.

### 10.2. Configuring `DataSource` at the infrastructure boundary

An application typically configures a `DataSource` from:

- A framework or DI container.
- A connection pool library supporting the driver/DBMS in use.
- An application server, or a configuration/naming service suited to the deployment.

A repository **only accepts a ready-to-use `DataSource`**:

```java
final class OrderRepository {
    private final DataSource ds;

    OrderRepository(DataSource ds) {
        this.ds = java.util.Objects.requireNonNull(ds);
    }
}
```

There is no standard method like `DataSource.setMaximumPoolSize(...)` shared across all implementations. Pool size, validation, connection lifetime, and acquisition timeout must be configured according to the **actual implementation**, without inventing methods on the standard interface.

## 11. Transactions: `autoCommit`, `commit`, and `rollback`

A new `Connection` normally has **auto-commit = true** per the JDBC contract. In that mode, statements are committed according to JDBC completion rules. For a business operation requiring **multiple SQL statements to succeed or fail together**, explicit transaction boundaries are needed.

Example of transferring an amount between two accounts in the **same database**, assuming an `accounts(id, balance)` table with an exact monetary column type:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

static void transfer(
        DataSource dataSource,
        long fromId,
        long toId,
        BigDecimal amount) throws SQLException {

    if (amount == null || amount.signum() <= 0 || fromId == toId) {
        throw new IllegalArgumentException("Invalid transfer");
    }

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try (PreparedStatement debit = connection.prepareStatement(
                     "UPDATE accounts SET balance = balance - ? "
                     + "WHERE id = ? AND balance >= ?");
             PreparedStatement credit = connection.prepareStatement(
                     "UPDATE accounts SET balance = balance + ? "
                     + "WHERE id = ?")) {

            debit.setBigDecimal(1, amount);
            debit.setLong(2, fromId);
            debit.setBigDecimal(3, amount);
            if (debit.executeUpdate() != 1) {
                throw new SQLException("Source account not eligible");
            }

            credit.setBigDecimal(1, amount);
            credit.setLong(2, toId);
            if (credit.executeUpdate() != 1) {
                throw new SQLException("Destination account not found");
            }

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
}
```

**Preconditions of the example:** the database and table already exist, and the driver supports transactions and compatible types; business logic and isolation have been considered. This is a JDBC transaction demonstration, **not a complete production money-transfer system**. Requirements such as concurrent transfers, auditing, idempotency, controlled deadlock retry, and balance reconciliation require dedicated design.

Workflow:

1. Borrow one connection for the entire transaction.
2. Call `setAutoCommit(false)` **before** running SQL statements belonging to the transaction.
3. Execute the two `PreparedStatement`s with parameter values.
4. On success, call `commit()`.
5. On failure, call `rollback()`; any rollback error is preserved in `getSuppressed()` of the primary error.
6. `try-with-resources` closes/returns the connection whether the method succeeds or fails.

**Do not rely on `Connection.close()` to roll back an incomplete transaction.** According to the Javadoc, the outcome when closing a connection with an active transaction can be implementation-dependent. Always explicitly `commit` or `rollback` before closing.

### 11.1. Transaction state and pooled connections

A pooled implementation must manage resetting connection state when a connection is returned to the pool. However, applications **should not** treat that as an excuse to neglect transaction boundaries. Each time you borrow a connection, check the assumptions about auto-commit, isolation, read-only, and schema per the contract of the pool/driver in use.

Switching `setAutoCommit(false)` to `setAutoCommit(true)` **while a transaction is still active** can commit the transaction under JDBC rules. Therefore, do not carelessly try to “restore auto-commit” inside `finally` without properly determining transaction state.

### 11.2. Do not equate a JDBC transaction with a distributed transaction

`connection.commit()` controls a transaction on one connection according to DB/driver capabilities. It **does not** automatically guarantee atomicity between a database and an external HTTP API. Across multiple systems, architectural patterns such as outbox or an appropriate transaction manager are needed; that is a different architectural problem, not something solved by wrapping two calls in `try/catch`.

## 12. Inspecting and managing a connection pool

A properly configured pool typically requires:

- **Maximum pool size:** ceiling on connections a single instance may borrow.
- **Acquisition/borrow timeout:** wait duration when no connection is idle.
- **Idle/lifetime policy:** retention duration and retirement of physical connections.
- **Connection validation:** detecting broken connections or connections closed by the server.
- **State reset:** returning a logical connection to a clean state before handing it to the next borrower.
- **Metrics:** active/idle/pending connections, connection failure counts, and wait times.

These are **configuration concepts**, not default methods on the `DataSource` interface. Option names vary across implementations.

### 12.1. A pool does not by itself keep a database healthy

A large pool cannot rescue a database suffering from CPU saturation, prolonged lock waits, or queries missing indexes. Too small a pool can cause unnecessary request waiting; too large a pool can increase contention on the DB.

When seeing “pool exhausted”, measure:

1. Number of borrowed connections and hold duration.
2. Borrow wait time p95/p99 and timeout count.
3. SQL latency, lock waits, and long transactions.
4. Number of application replicas × maximum pool size.
5. Code paths missing `Connection.close()` or stalled in non-DB work.

Do not raise pool size merely because there are many virtual threads. Virtual threads can allow many tasks to wait on I/O, but they **do not increase** the number of DB connections the DBMS can safely handle.

### 12.2. Enforcing a shared budget across multiple replicas

If 6 replicas each configure `maximumPoolSize = 10`, the combined ceiling from these pools can reach **60 connections**. The database also needs budget for other applications, administration, backups, and migrations.

A semaphore inside each JVM only limits that JVM; it **does not automatically enforce a cluster-wide limit**. If the DBMS or account has a system-wide quota, you must allocate budgets and observe the entire deployment.

## 13. Writing data, updates, and batching

`PreparedStatement.executeQuery()` is used for SQL returning a `ResultSet`. `executeUpdate()` is commonly used with `INSERT`, `UPDATE`, and `DELETE`, returning the affected row count per the driver/SQL contract.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static boolean renameCustomer(
        DataSource ds, long id, String newName) throws SQLException {

    String sql = "UPDATE customers SET name = ? WHERE id = ?";

    try (Connection connection = ds.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setString(1, newName);
        statement.setLong(2, id);
        return statement.executeUpdate() == 1;
    }
}
```

If the row does not exist, the result is usually `0`. The application decides whether updating zero rows is normal, not-found, or a conflict; JDBC **does not** make that business contract decision for you.

### 13.1. Batching multiple value sets with one SQL statement

`PreparedStatement.addBatch()` and `executeBatch()` fit when you need to send multiple parameter sets for one SQL statement:

```java
static int[] insertNames(DataSource ds, List<String> names)
        throws SQLException {

    String sql = "INSERT INTO customers (name) VALUES (?)";

    try (Connection connection = ds.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        for (String name : names) {
            statement.setString(1, name);
            statement.addBatch();
        }
        return statement.executeBatch();
    }
}
```

The example above uses the connection's default auto-commit; it **does not guarantee the batch is an atomic transaction**. If all items must succeed or roll back together, manage the transaction explicitly as in Section 11.

`executeBatch()` can return special values such as `Statement.SUCCESS_NO_INFO`; batch errors can use `BatchUpdateException` along with update counts depending on the driver. Therefore, do not always assume every element of the result array is `1`.

### 13.2. Reading generated keys

When auto-generated keys are needed, use the JDBC capability `Statement.RETURN_GENERATED_KEYS` and `getGeneratedKeys()` **if supported by the DBMS/driver**. Do not rely on querying “the maximum ID” after an insert: that easily breaks under concurrent transactions.

Form:

```java
PreparedStatement statement = connection.prepareStatement(
        "INSERT INTO customers (name) VALUES (?)",
        java.sql.Statement.RETURN_GENERATED_KEYS);
```

This snippet must be placed within a scope holding a valid `Connection`, and `PreparedStatement`/`ResultSet` must be closed properly. How keys are returned and level of support can vary by DBMS.

## 14. `DatabaseMetaData` and compatibility across DBMSs

Not all DBMSs understand the same set of data types or SQL dialect. JDBC provides `DatabaseMetaData` to query capabilities advertised by the driver/database:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

static void printDatabaseInfo(DataSource ds) throws SQLException {
    try (Connection connection = ds.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();
        System.out.println(meta.getDatabaseProductName());
        System.out.println(meta.getDatabaseProductVersion());
        System.out.println(meta.getDriverName());
        System.out.println(meta.supportsTransactions());
    }
}
```

Metadata aids diagnostics or compatibility branching, but it **does not** mean all vendor features have been standardized into one common SQL dialect. For example, JSON column declarations, UPSERT statements, and generated identity syntax can differ.

To keep APIs stable, you can isolate dialect-specific SQL in an adapter/repository layer; do not write one SQL string assuming it runs on every DB without testing.

## 15. Timeouts, cancellation, and relationship to virtual threads

A database operation can wait across multiple stages:

```text
Request deadline
      |
      +-- Waiting for pool to issue logical connection
      |
      +-- Establishing physical connection (if needed)
      |
      +-- Waiting for DB to execute SQL / locks
      |
      +-- Reading ResultSet over the network
      |
      +-- Closing/completing transaction
```

Do not use one generic “timeout” number and assume every stage is bounded. Pool acquisition timeout, login/connect timeout, statement query timeout, and network timeout have distinct responsibilities.

`Statement.cancel()` exists in JDBC, but effectiveness and cancellation mechanics depend on the driver/DBMS. `Future.cancel(true)` or interrupting a virtual thread **is not a guarantee** that the database stopped an SQL statement immediately or rolled back the entire transaction. When handling deadlines, respect the cancellation/timeout mechanisms of the pool, driver, and database.

### 15.1. Virtual threads do not replace a connection pool

A virtual thread waiting on a database may consume fewer thread resources than a corresponding platform thread, yet the database still needs real connections. In Java 27, the common model is **virtual thread per task + pooled `DataSource`**, rather than pooling virtual threads under the misconception that it protects connections.

A pool of 16 connections can still issue at most 16 concurrently borrowed handles from that pool. Excess tasks must wait or be rejected according to policy; request admission/deadline design must bound **total work in flight**, not only active queries.

## 16. Standalone `Demo.java` example: inspecting JDBC drivers

To distinguish the **JDBC API in the JDK** from **environment-dependent drivers**, you can run a program that **does not require a database**. When no JDBC URL is configured, it simply lists available drivers and exits. When a suitable URL, driver, and credentials are provided, it attempts to open a connection and print basic metadata.

Create `Demo.java`:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.List;
import java.util.Properties;

public class Demo {
    public static void main(String[] args) {
        List<Driver> drivers = DriverManager.drivers().toList();

        System.out.println("Available JDBC drivers: " + drivers.size());
        for (Driver driver : drivers) {
            System.out.println("  " + driver.getClass().getName());
        }

        String url = System.getenv("DEMO_JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println("No URL configured; skipping connection.");
            return;
        }

        Properties properties = new Properties();
        String user = System.getenv("DEMO_JDBC_USER");
        String password = System.getenv("DEMO_JDBC_PASSWORD");
        if (user != null && !user.isBlank()) {
            properties.setProperty("user", user);
        }
        if (password != null) {
            properties.setProperty("password", password);
        }

        try (Connection connection =
                DriverManager.getConnection(url, properties)) {

            DatabaseMetaData metadata = connection.getMetaData();
            System.out.println("Database: "
                    + metadata.getDatabaseProductName());
            System.out.println("Driver: "
                    + metadata.getDriverName());
            System.out.println("Valid: " + connection.isValid(2));
        } catch (SQLException ex) {
            // Do not print credentials or JDBC URL to public error logs.
            System.err.println("Connection failed; SQLState="
                    + ex.getSQLState());
        }
    }
}
```

Compile and run without needing a database connection:

```shell
javac Demo.java
java Demo
```

If the runtime has no driver added and `DEMO_JDBC_URL` is unset, output looks like:

```text
Available JDBC drivers: 0
No URL configured; skipping connection.
```

If a driver is on the classpath/module path, the printed driver count and class names will differ. To test a real connection, you must **install a compatible driver**, configure the three environment variables `DEMO_JDBC_URL`, `DEMO_JDBC_USER`, and `DEMO_JDBC_PASSWORD` as appropriate, and ensure the database is reachable.

This is an **illustrative diagnostic program**, not a production configuration model. A secret manager and a pooled `DataSource` are more appropriate when an application serves many requests; even environment variables must have access control and protection in deployment environments.

Observations:

1. `DriverManager.drivers()` uses runtime service discovery/driver registration.
2. Calling `Class.forName(...)` is not required for modern drivers if the driver is discovered.
3. Without a driver, the code still **compiles** because `java.sql` belongs to Java SE.
4. Having a JDBC URL is **not enough** to connect: you need a driver, network reachability, credentials, and proper configuration.
5. `try-with-resources` closes the connection on block exit.
6. `getMetaData()` reads driver/DBMS information; it does not alter schemas or create tables.

## 17. Repository example using `DataSource`: reading a record

The following example shows how business code depends on **`DataSource` instead of `DriverManager`**. It requires a real database at runtime, but every API used belongs to Java SE 27:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

record Product(long id, String name) {}

final class ProductRepository {
    private final DataSource dataSource;

    ProductRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    Optional<Product> findById(long id) throws SQLException {
        String sql = "SELECT id, name FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Product(
                        rows.getLong("id"),
                        rows.getString("name")));
            }
        }
    }
}
```

The repository knows nothing about the JDBC URL, driver class, database password, or pool implementation. The composition root/framework supplies the appropriate `DataSource`; the repository uses it as a **configured dependency**.

Manage error policy at the appropriate layer: an exception when connecting to the DB **does not mean** the data does not exist. Return `Optional.empty()` only if the query succeeded and **returned no rows**; `SQLException` must be handled or propagated per contract.

## 18. Diagnosing common errors by layer

| Symptom | Possibilities to check | What not to do |
| --- | --- | --- |
| `No suitable driver` | Driver missing at runtime, wrong URL, classloader/module provider unresolved | Unconditionally add `Class.forName` without checking dependencies |
| Timeout establishing connection | Network, DNS, firewall, DB listener, TLS, or login timeout | Increase pool size to “fix” network issues |
| Authentication failed | Credentials, permissions, DB/user, authentication mode | Print password to logs |
| `Connection is closed` | Reusing closed handle, lifecycle bug | Share a static `Connection` |
| Pool acquisition timeout | Pool saturated, connection leak, long transactions/queries | Continuously raise max without measuring DB |
| Query timeout | Slow SQL, lock wait, overloaded DB, timeout policy | Infinitely retry every statement |
| Data truncation/type mismatch | Wrong SQL–Java mapping, incompatible width/scale | Arbitrarily cast or suppress errors |
| Duplicate key / constraint violation | Data and constraint rules in DB | Ignore exception and return success |
| SQL parse error due to dialect differences | Vendor-specific syntax/SQL types | Assume JDBC standardizes all SQL |
| Using result set after transaction closed | Improper scope of result set/connection | Hold `ResultSet` past connection scope |
| Environment-dependent driver load failure | Packaging, module path, class loader, dependency version | Assume passing compile means runtime has all dependencies |

Diagnose layer by layer: **dependency → driver discovery → URL → network/auth → connection lifecycle → SQL/transaction**. This approach pinpoints the root cause instead of changing settings randomly.

## 19. Anti-patterns to avoid

| Anti-pattern | Risk | Appropriate alternative |
| --- | --- | --- |
| Mandatory `Class.forName("vendor.Driver")` everywhere | Redundant setup, tightly couples driver to business code | Service discovery and `DataSource` |
| Writing passwords in Java source | Secret leakage | Secret manager / secure configuration |
| Letting every repository call `DriverManager.getConnection(...)` with hardcoded URL | Hard to configure, pool, and test | Inject `DataSource` |
| Assuming every `DataSource` already has a connection pool | Basic implementations may not pool | Verify implementation and configuration |
| Skipping `Connection.close()` thinking the pool auto-reclaims | Connection leak and pool exhaustion | `try-with-resources` |
| Sharing one `Connection` across threads | Broken transactions and concurrency hazards | Each task borrows/returns a connection via the pool |
| Concatenating input into SQL strings | SQL injection | `PreparedStatement` with bind parameters |
| Using `?` to pass table/column names | Placeholders are for values, not identifiers | Allowlist identifiers in SQL structure |
| Treating `executeBatch` as always atomic | Partial success can occur | Explicit transaction when all-or-nothing is required |
| Assuming `close()` always auto-rolls back | Behavior on active transactions can be implementation-defined | Explicit `commit`/`rollback` |
| Using `double` for fixed-precision monetary columns | Rounding errors | `BigDecimal`/DECIMAL and scale policy |
| Ignoring SQL `NULL` with primitive getters | Cannot distinguish NULL and 0 | `wasNull()` after getter |
| Catching all `SQLException` and returning empty list | Masks infrastructure errors as “no data” | Preserve cause and error contract |
| Sizing pool to virtual thread count | Can overload the DB | Size based on DB capacity and metrics |
| Treating `setLoginTimeout` as a universal borrow timeout | Mismatched semantics across pools | Configure timeout per actual implementation |
| Logging full connection URLs/SQL params | Leaks secrets/sensitive data | Filtered logging and restricted access |
| Believing every JDBC call supports instant cancellation | Driver/DB-specific behavior | Timeouts/query cancellation tested in practice |

## 20. Checklist before deploying a JDBC application

1. **Have you chosen a JDBC driver compatible with your JDK and DBMS?** Is it present at runtime, not just compile time?
2. **Is the JDBC URL in the proper vendor format?** Are host, port, database, and TLS options verified?
3. **Does application code use `DataSource`?** Repositories should accept a dependency rather than configuring URLs/passwords themselves.
4. **Have you verified whether `DataSource` has pooling?** If so, who manages max size, validation, lifetime, and metrics?
5. **Is there a total connection budget across replicas and services?** Do not size each pool to virtual thread counts.
6. **Are all `Connection`, `PreparedStatement`, and `ResultSet` instances closed in the proper scope?**
7. **Does SQL taking user input use parameter binding?** Are dynamic identifiers allowlisted?
8. **Are SQL NULL, decimal, and temporal types mapped accurately?** Do not assume uniform vendor support.
9. **Are transaction boundaries clear?** Multi-statement operations need commit/rollback, isolation, and consistency considered.
10. **Are timeout types separated?** Borrow, connect, query, and overall deadline.
11. **Is there a `SQLException` handling plan based on SQLState/vendor code?** Do not retry all errors.
12. **Are secrets managed securely?** Not committed to source or exposed in logs.
13. **Are metrics available for connection pool active/idle/wait/timeouts?** Are query latency and lock waits observed?
14. **Have you tested overload, connection leaks, DB outages, reconnect, and rollback?**
15. **Have integration tests been run against the real driver/DBMS?** A Demo without a DB connection does not prove SQL dialect/transaction correctness.

## 21. Summary

**JDBC** is the standard interface for Java to communicate with databases; a **driver** is the implementation talking to a DBMS; **`DataSource`** is the preferred abstraction for supplying a `Connection` to application code. `DriverManager` remains valid, but it does not need to be the dependency point of every repository when the application already has a `DataSource`.

In Java SE 27, modern drivers are typically discovered via **service-provider loading**, without requiring manual `Class.forName`. A `DataSource` can be basic, pooled, or support distributed transactions; **do not infer pooling from the interface alone**. When a pool is present, `Connection.close()` must be called to return the logical handle and allow reuse of the physical connection.

Safe JDBC code requires **`PreparedStatement`**, accurate `ResultSet` handling, **`try-with-resources`**, managing `commit/rollback` at proper transaction boundaries, preserving `SQLException` diagnostics, and configuring databases/credentials/timeouts at the infrastructure layer. Virtual threads can reduce I/O waiting overhead, but they **do not** turn a finite connection resource into an infinite one.

## References

- [JDBC API — java.sql (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/package-summary.html) — core JDBC interfaces and classes.
- [javax.sql (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/package-summary.html) — `DataSource` and SPIs related to pooling/distributed transactions.
- [Driver (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Driver.html) — JDBC driver contract.
- [DriverManager (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/DriverManager.html) — service-provider discovery, `drivers()`, and `getConnection()`.
- [DataSource (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html) — basic, pooled, and distributed transaction implementations.
- [Connection (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html) — session, auto-commit, commit, rollback, and close.
- [PreparedStatement (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html) — parameter binding, execute, and batch.
- [ResultSet (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/ResultSet.html) — cursor, getters, and `wasNull()`.
- [SQLException (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html) — SQLState, vendor codes, exception chains.
- [DatabaseMetaData (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/DatabaseMetaData.html) — driver and database characteristics.
- [ConnectionPoolDataSource (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/ConnectionPoolDataSource.html) and [PooledConnection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/PooledConnection.html) — SPI for connection pool infrastructure.
- [Virtual Threads (Java SE 27 Core Libraries)](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — virtual-thread-per-task, bounded resources, and connection pools.
