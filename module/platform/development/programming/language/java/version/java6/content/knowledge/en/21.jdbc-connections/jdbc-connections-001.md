# JDBC 4.0 and the Contracts Still Used in Modern Drivers

## 1. What Does Learning JDBC 4.0 in Modern Java Mean?

**JDBC (Java Database Connectivity)** is Java's standard API for accessing structured data, primarily relational databases. JDBC separates **application code** from **database vendor drivers**: the application works with `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException`, while the driver translates standard calls into the actual wire protocol of PostgreSQL, MySQL, SQL Server, Oracle Database, etc.

**JDBC 4.0** was released with **Java SE 6**. Many crucial contracts from that version remain present in modern drivers: **automatic driver discovery via service provider**, `Connection.isValid(int)`, `Wrapper.unwrap/isWrapperFor`, the `SQLXML`/`RowId`/`NClob` types, and **clearer `SQLException` structure**. Core APIs that already existed before JDBC 4.0 — `DataSource`, `DriverManager`, `Connection`, `PreparedStatement`, `ResultSet`, transactions — remain important and **should not be misdescribed as new features born in 4.0**.

As of **Java SE 26** documentation, the `java.sql` package describes **JDBC 4.5** as the current API, accumulating earlier generations. Therefore, this lesson does **not** teach how to run "an old JDBC 4.0 driver" on modern Java; it explains **which contracts from JDBC 4.0 are still alive, how to use them safely today, and how they differ from JDBC 4.1+ releases**.

### After This Lesson, You Will Be Able To

1. Explain how the `DriverManager` class, `Driver` interface, `DataSource`, and driver JAR work together.
2. Run a self-declared `java.sql.Driver` example via `META-INF/services/java.sql.Driver` **without needing a database server**, and verify `Connection.isValid`, `Wrapper`, error handling, and connection closing.
3. Write application code using `DataSource` + `PreparedStatement` + `ResultSet` and manage resources with try-with-resources in **Java 17+**.
4. Know when `SQLXML`, `RowId`, `NClob`, and JDBC 4.0 methods can be used, while handling drivers that **do not support** a feature.
5. Distinguish APIs introduced in **JDBC 4.0** from JDBC 4.1/4.2/4.3/4.4/4.5; avoid concluding "the method exists in the JDK" means "every database supports it".

## 2. Connection Contract Diagram

~~~text
                         Application / Service
                         (Data Access Layer)
                                    |
                       +------------+------------+
                       |                         |
                       v                         v
                 DataSource                 DriverManager
              (recommended)                  (supported)
                       |                         |
                       +------------+------------+
                                    |
                                    v
                           java.sql.Connection
                                    |
                 +------------------+------------------+
                 |                  |                  |
                 v                  v                  v
          PreparedStatement    Transaction        DatabaseMetaData
                 |           commit/rollback          |
                 v                  |                  |
              ResultSet             |                  |
                 +------------------+------------------+
                                    |
                                    v
                    Vendor JDBC driver implementation
                                    |
                                    v
                           Database server
~~~

In the diagram:

- **The application** only needs to interact with standard contracts whenever possible.
- **The driver** implements standard interfaces and communicates with the database. A driver JAR can be found by `ServiceLoader` via metadata; it must still comply with the registration/driver lookup contract.
- **DriverManager** selects a matching driver by JDBC URL if the application chooses the direct mechanism.
- **DataSource** is the connection factory **recommended by the Oracle Java API** for applications, because configuration, pooling, and transaction infrastructure can be attached depending on the implementation.
- **Connection/PreparedStatement/ResultSet** are the execution objects: creating connections, binding parameters, executing SQL, and reading results.
- **Transaction lifecycle** belongs to the `Connection` contract, while isolation levels, SQL semantics, and individual feature capabilities must be checked per database.

The JDBC API resides in the **`java.sql` module** in Java 9+, comprising `java.sql` and `javax.sql`. A **separate driver JAR** must still be present at runtime — the JDK provides interfaces, and **does not bundle drivers for every database**.

## 3. Timeline: What Did JDBC 4.0 Actually Add, and What Was Added Later?

Oracle Java SE 26 `java.sql` documentation includes a table distinguishing API generations. Knowing these milestones prevents copying outdated knowledge and misattributing credit to JDBC 4.0.

| API / change | Version introduced | What remains relevant |
| --- | --- | --- |
| `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, `SQLException`, `DriverManager` | Existed **before JDBC 4.0** | Still foundational contracts |
| `javax.sql.DataSource`, pool/XA interfaces | JDBC 2.x, **before JDBC 4.0** | `DataSource` remains the recommended way to obtain connections |
| **Automatic discovery of `java.sql.Driver` via service provider** | **JDBC 4.0 / Java 6** | Modern driver JARs are usually discovered automatically; `Class.forName` is unnecessary under standard configuration |
| `Connection.isValid(int)` | **JDBC 4.0 / Java 6** | Checks connection validity, timeout in seconds |
| `Wrapper.isWrapperFor/unwrap` | **JDBC 4.0 / Java 6** | Accesses vendor extensions when needed and allows checking beforehand |
| `SQLXML`, national character types, `RowId` | **JDBC 4.0 / Java 6** | Use only when both DB and driver support them |
| `createBlob/createClob/createNClob/createSQLXML` and LOB freeing | **JDBC 4.0 / Java 6** | Lifecycle management for large data/special resources |
| Improved `SQLException` and subclasses grouped by SQLState | **JDBC 4.0 / Java 6** | Distinguishes transient, non-transient, timeout, integrity errors, etc. |
| **Try-with-resources for Connection/Statement/ResultSet** | **JDBC 4.1 / Java 7** | The **recommended way today**; not a feature available in Java 6 |
| `Connection.setSchema`, `abort`, `setNetworkTimeout`, typed `getObject` | **JDBC 4.1 / Java 7** | Do not attribute to JDBC 4.0 |
| `SQLType`, `JDBCType`, large update counts support | **JDBC 4.2 / Java 8** | Modern type mapping; avoid assuming it existed in Java 6 |
| `DriverManager.drivers()`, request hints, sharding API | **JDBC 4.3 / Java 9** | Only needed where actually supported |
| JDBC 4.4 | **Java 24** | Continues evolving current JDK APIs/contracts |
| JDBC 4.5, `AutoCloseable` support on several SQL data interfaces, added `JSON`/`DECFLOAT` types | **Java 26** | Do not use these APIs if compiling with `--release 17` |

**Important example:** the Java 17+ code in this lesson uses `try (Connection c = ...)` to close resources safely, but **that style comes from JDBC 4.1**, only applicable on modern Java runtimes, and **is not a new capability introduced in JDBC 4.0**. Similarly, using `DataSource` in production is still good advice, but `DataSource` **appeared before JDBC 4.0**.

## 4. DriverManager, Driver, and Automatic Driver Discovery

### 4.1. The Mechanism Since JDBC 4.0

Before automatic discovery, many Java examples required:

~~~java
Class.forName("com.vendor.jdbc.Driver");
~~~

This **illustrates manual class loading**, **not the default recommendation for modern drivers**. Since JDBC 4.0, `DriverManager` can locate drivers through the **Java Service Provider** mechanism: a driver JAR typically packages the resource:

~~~text
META-INF/services/java.sql.Driver
~~~

Its content is the class name implementing `java.sql.Driver`, for example in this lab:

~~~text
demo.jdbc.TrainingDriver
~~~

Upon initialization, `DriverManager` searches for service providers via Java's mechanism, then tries registered/visible drivers to find one matching the URL.

**An easy-to-miss detail when writing a driver yourself:** a driver implementation must **register an instance with `DriverManager.registerDriver(...)`**, typically via the **driver class's static initializer** when loaded. The service descriptor causes the driver class **to be discovered/loaded**; the driver must fulfill the **registration contract**. The example in section 5 includes both parts so real autodiscovery can be tested.

With properly packaged official driver JARs, **normal applications do not call `Class.forName` or `registerDriver` themselves**. Creating a new driver or custom plugin belongs to specialized scopes; vendor driver libraries already handle registration.

### 4.2. JDBC URL and Driver Selection

A JDBC URL has the general form:

~~~text
jdbc:subprotocol:subname
~~~

Details belong to each driver; there is no single universal JDBC URL for all databases. For instance, `jdbc:training:demo` in this lesson is a **dummy URL for a custom driver**, not a database network endpoint.

`DriverManager.getConnection(url)` finds a driver that accepts the URL. `DriverManager.getDriver(url)` finds a driver that declares it accepts the URL via `Driver.acceptsURL`. If no matching driver exists or a connection cannot be created, you may receive a `SQLException`.

**Contract for driver authors:**

- `Driver.acceptsURL(url)`: reports whether the driver understands the URL.
- `Driver.connect(url, properties)`: **returns `null`** if the URL **does not belong to this driver**, allowing `DriverManager` to try other drivers.
- If the URL belongs to the driver but connection creation fails, `connect` should throw an **appropriate `SQLException`**, rather than silently returning `null` as if the URL were unsupported.
- A driver can expose `DriverPropertyInfo`, version, and JDBC-compliance status.
- Complex class loader/module environments can affect driver visibility; `DriverManager` uses the service-provider mechanism with the **thread context class loader** at lazy initialization time.

### 4.3. Do Not Rely Solely on Class.forName to Diagnose "No suitable driver"

A "No suitable driver" error may be caused by a **missing JAR** on the runtime classpath/module path, an incorrect URL, a missing service file, a driver failing to register, a class loader unable to see the driver, or the application lacking the right permissions/state to connect.

Simply adding `Class.forName` often masks a packaging/configuration issue. When debugging:

1. Verify the exact JDBC URL against vendor documentation.
2. Verify runtime has the right JAR version for the JDK/server.
3. Inspect the JAR's `META-INF/services/java.sql.Driver`.
4. Check whether the class loader/module and `DriverManager` can see the driver.
5. Check details from `SQLException.getSQLState()/getMessage()/getCause()`, avoiding printing credentials.

`Class.forName` can still be a diagnostic tool in special classloading scenarios, but it is **not a mandatory step in every JDBC 4.0+ application**.

## 5. Self-Runnable Lab: Mock Driver Demonstrating JDBC 4.0 Contracts

To avoid forcing learners to install PostgreSQL, MySQL, or a database server, this example creates **a minimal simulated driver**. It uses `java.sql.Driver` and a **Java dynamic proxy** to return a `Connection` supporting a small number of methods sufficient for testing.

**Limitations:** this driver **does not talk to a real database**, does not understand SQL, does not store data, and is not a template for implementing a production JDBC driver. `commit()/rollback()` in the mock only check state; **there are no real transactions**. The sole purpose is to test the contracts of `DriverManager`, `isValid`, `Wrapper`, SQLState, and resource closing.

### 5.1. File Structure

~~~text
jdbc-4-lab/
├── src/
│   └── demo/
│       └── jdbc/
│           ├── TrainingDriver.java
│           ├── DriverContractsDemo.java
│           └── CustomerQueries.java
└── out/
    ├── demo/jdbc/*.class
    └── META-INF/services/java.sql.Driver
~~~

Java 17+ and a terminal are required. You can create directories matching the structure above using an IDE, shell, or standard file manager. All classes in the lab belong to package `demo.jdbc`.

### 5.2. File src/demo/jdbc/TrainingDriver.java

~~~java
package demo.jdbc;
import java.lang.reflect.*;
import java.sql.*;
import java.util.Properties;
import java.util.logging.Logger;

public final class TrainingDriver implements Driver {
    public static final String URL = "jdbc:training:demo";
    static {
        try {
            DriverManager.registerDriver(new TrainingDriver());
        } catch (SQLException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @Override public boolean acceptsURL(String url) { return URL.equals(url); }

    @Override public Connection connect(String url, Properties info) throws SQLException {
        if (!acceptsURL(url)) return null;
        InvocationHandler handler = new InvocationHandler() {
            boolean closed;
            boolean autoCommit = true;

            @Override public Object invoke(Object proxy, Method m, Object[] args)
                    throws Throwable {
                switch (m.getName()) {
                    case "isValid":
                        if ((Integer) args[0] < 0)
                            throw new SQLException("Negative timeout", "HY092");
                        return !closed;
                    case "close": closed = true; return null;
                    case "isClosed": return closed;
                    case "getAutoCommit": return autoCommit;
                    case "setAutoCommit":
                        if (closed) throw new SQLException("Closed", "08003");
                        autoCommit = (Boolean) args[0];
                        return null;
                    case "commit":
                    case "rollback":
                        if (closed) throw new SQLException("Closed", "08003");
                        if (autoCommit)
                            throw new SQLException("Auto-commit enabled", "25000");
                        return null;
                    case "isWrapperFor":
                        return ((Class<?>) args[0]).isInstance(proxy);
                    case "unwrap":
                        Class<?> type = (Class<?>) args[0];
                        if (type.isInstance(proxy)) return type.cast(proxy);
                        throw new SQLException("Not a wrapper for " + type.getName());
                    case "toString": return "TrainingConnection";
                    case "equals": return proxy == args[0];
                    case "hashCode": return System.identityHashCode(proxy);
                    default: throw new SQLFeatureNotSupportedException(
                            "Demo only: " + m.getName());
                }
            }
        };
        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[]{Connection.class}, handler);
    }

    @Override public DriverPropertyInfo[] getPropertyInfo(String url, Properties info) {
        return new DriverPropertyInfo[0];
    }
    @Override public int getMajorVersion() { return 1; }
    @Override public int getMinorVersion() { return 0; }
    @Override public boolean jdbcCompliant() { return false; }
    @Override public Logger getParentLogger() { return Logger.getLogger("demo.jdbc"); }
}
~~~

### 5.3. Explaining Each Part of the Fake Driver

- `URL` is the constant value `jdbc:training:demo`; `acceptsURL` returns `true` for that exact URL.
- **The static initializer** calls `DriverManager.registerDriver(new TrainingDriver())`. When `ServiceLoader` loads the class, the driver is **registered** according to the contract.
- `connect` returns `null` if the URL differs, **not throwing `SQLException`** for a URL the driver is not responsible for.
- `Proxy.newProxyInstance` creates an object implementing the `Connection` interface; the invocation handler simulates calls.
- `isValid(timeout)` returns `!closed` and rejects negative timeouts. **A real driver must check the connection per the JDBC contract**, not just rely on a boolean variable. The mock is clearly labeled so it is not confused with a real connection.
- `setAutoCommit`, `commit`, and `rollback` only mutate/check state without executing real transactions.
- `isWrapperFor`/`unwrap` allow accessing the proxy object when the requested interface is `Connection`, demonstrating the `java.sql.Wrapper` contract.
- Unsimulated methods throw `SQLFeatureNotSupportedException` instead of pretending to succeed.
- `getParentLogger()` is required on the `Driver` interface on **JDK 17+**; it belongs to the JDBC 4.1/Java 7 era, and **must not be mispresented as a new JDBC 4.0 method**.
- `jdbcCompliant()` returns `false` because this is not a real SQL driver. This value is **not** used to decide which driver has all JDBC 4.0/4.5 features.

### 5.4. File src/demo/jdbc/DriverContractsDemo.java

~~~java
package demo.jdbc;
import java.sql.*;

public final class DriverContractsDemo {
    static void check(boolean ok, String detail) {
        if (!ok) throw new AssertionError(detail);
    }

    public static void main(String[] args) throws Exception {
        check(DriverManager.getDriver(TrainingDriver.URL) instanceof TrainingDriver,
                "service discovery/registration failed");
        System.out.println("driver-auto-discovered=true");

        Connection c = DriverManager.getConnection(TrainingDriver.URL);
        try (c) {
            check(c.isValid(2), "invalid connection");
            System.out.println("connection-valid=true");
            check(c.getAutoCommit(), "default autoCommit");
            c.setAutoCommit(false);
            check(!c.getAutoCommit(), "setAutoCommit");
            c.commit();
            c.rollback();
            System.out.println("transaction-contract=true");
            check(c.isWrapperFor(Connection.class), "isWrapperFor");
            check(c.unwrap(Connection.class) == c, "unwrap");
            System.out.println("wrapper-contract=true");
            try {
                c.isValid(-1);
                throw new AssertionError("expected SQLException");
            } catch (SQLException expected) {
                check("HY092".equals(expected.getSQLState()), "SQLState");
                System.out.println("sqlstate=HY092");
            }
        }
        check(c.isClosed(), "try-with-resources");
        System.out.println("closed-after-try=true");

        try {
            DriverManager.getConnection("jdbc:training:other");
            throw new AssertionError("unknown URL must be rejected");
        } catch (SQLException expected) {
            System.out.println("unknown-url=SQLException");
        }
        System.out.println("tests=PASS");
    }
}
~~~

Note that `TrainingDriver.URL` is a compile-time constant. Even though the main class references that constant, Java **does not need to run `TrainingDriver`'s static initializer just to read the constant**. The program still tests **`DriverManager` discovering and loading the driver via the service file**. If you omit the service file or omit registration in `TrainingDriver`, the `DriverManager.getDriver(...)` test may fail with `SQLException`.

### 5.5. JDBC Driver Service File

Create the file:

~~~text
out/META-INF/services/java.sql.Driver
~~~

with **one line**:

~~~text
demo.jdbc.TrainingDriver
~~~

This file must be packaged **inside the JAR** if you build a JAR yourself; when running the lab, having the file at `out/META-INF/services/...` with the `out` directory on the classpath is sufficient.

This is a **UTF-8 service configuration file**, not a Java class. Production JDBC libraries already provide the corresponding metadata; applications should not copy a fake service file into a real JAR.

### 5.6. Compile and Run on Linux or macOS

From the `jdbc-4-lab` directory:

~~~bash
mkdir -p out/META-INF/services
javac -encoding UTF-8 --release 17 -d out src/demo/jdbc/TrainingDriver.java src/demo/jdbc/DriverContractsDemo.java src/demo/jdbc/CustomerQueries.java
printf 'demo.jdbc.TrainingDriver\n' > out/META-INF/services/java.sql.Driver
java -cp out demo.jdbc.DriverContractsDemo
~~~

### 5.7. Compile and Run on Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force 'out/META-INF/services' | Out-Null
javac -encoding UTF-8 --release 17 -d out src/demo/jdbc/TrainingDriver.java src/demo/jdbc/DriverContractsDemo.java src/demo/jdbc/CustomerQueries.java
$utf8 = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText('out/META-INF/services/java.sql.Driver', 'demo.jdbc.TrainingDriver' + [Environment]::NewLine, $utf8)
java -cp out demo.jdbc.DriverContractsDemo
~~~

Using `UTF8Encoding($false)` avoids a BOM at the start of the service file, especially when using Windows PowerShell 5.1.

### 5.8. Verified Stdout Output

The example was compiled and run on **OpenJDK 24** with `javac --release 17`, producing the exact result:

~~~text
driver-auto-discovered=true
connection-valid=true
transaction-contract=true
wrapper-contract=true
sqlstate=HY092
closed-after-try=true
unknown-url=SQLException
tests=PASS
~~~

The test covers:

- `DriverManager` genuinely finds the driver via service file + static registration.
- `Connection.isValid(2)` returns `true` before closing in the fake.
- `setAutoCommit(false)` followed by `commit()/rollback()` is recognized by the handler.
- `isWrapperFor(Connection.class)` and `unwrap(Connection.class)` work.
- `isValid(-1)` triggers a `SQLException` with SQLState **defined by the fake as `HY092`**.
- Try-with-resources calls `close()`; afterward `isClosed()` is `true`.
- Another URL is rejected by `DriverManager.getConnection`.

**Do not generalize** that every database will use SQLState `HY092` for every invalid timeout: the test only asserts the value produced by the mock. Do not infer that `c.commit()` wrote data: there is no database. To prove SQL/transactions truly succeed, **integration tests with a vendor driver and real database** are needed.

## 6. DataSource and Real-World Application Code

Oracle Java SE 26 clearly states: **`javax.sql.DataSource` is the preferred way to obtain a connection**, while `DriverManager` remains supported. `DataSource` existed prior to JDBC 4.0, yet its factory/connection separation is crucial in modern application architecture.

### 6.1. Where Does DriverManager Fit?

`DriverManager.getConnection(url, properties)` is very useful for:

- Small CLI tools or initial experiments.
- Lessons about JDBC driver discovery and URLs.
- Cases without dependency-injection or pooling infrastructure.

Downsides of calling it directly throughout code: URL/user/password configuration and pool selection are hard to centralize, and creating physical connections repeatedly can waste resources.

### 6.2. DataSource for High-Request Applications

`DataSource.getConnection()` returns a `Connection` depending on the implementation. A `DataSource` can be:

- A vendor's basic factory.
- A DataSource wrapped by a pool manager, supplying **logical connections** from a pool.
- Configuration managed by a framework/container that can participate in transaction management.

**A `DataSource` does not automatically provide pooling** just because it is a DataSource: an appropriate pool implementation and configuration are required. Conversely, when using a pooled DataSource, `Connection.close()` usually **returns the logical connection to the pool**, rather than necessarily closing the TCP/database physical connection immediately.

### 6.3. Compilation-Verified Java File: CustomerQueries.java

This sample uses `DataSource`, `PreparedStatement`, and `ResultSet`. It has been **compiled with Java 17**, but **running the queries** requires a driver, a configured `DataSource`, and a `customers(id, name)` table in the database. No claim is made of executing SQL against a real database in this server-free lab.

~~~java
package demo.jdbc;

import java.sql.*;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerQueries {
    private final DataSource dataSource;

    public CustomerQueries(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<String> findName(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT name FROM customers WHERE id = ?")) {
            statement.setLong(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next()
                        ? Optional.ofNullable(rows.getString("name"))
                        : Optional.empty();
            }
        }
    }

    public int rename(long id, String newName) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "UPDATE customers SET name = ? WHERE id = ?")) {
            statement.setString(1, newName);
            statement.setLong(2, id);
            return statement.executeUpdate();
        }
    }
}
~~~

### 6.4. Reading the Code by Contract

- `dataSource.getConnection()` obtains a logical/physical connection depending on the implementation.
- `connection.prepareStatement("... ?")` creates a prepared statement with **parameter markers**.
- `setLong(1, id)` and `setString(1, newName)` pass **data**, rather than concatenating SQL strings.
- `ResultSet.next()` advances the cursor; initially the cursor is positioned before the first row. `getString("name")` reads the column by label.
- `Optional.empty()` when there is no row. If a row exists but the SQL value is NULL, `getString` returns `null`, so `Optional.ofNullable(...)` preserves the Java contract.
- `executeUpdate()` returns the affected row count according to driver/DB semantics; the repository/caller can check whether it is exactly 1 row.
- `try (...)` closes `ResultSet`, `PreparedStatement`, and `Connection` via the **`AutoCloseable` mechanism from JDBC 4.1/Java 7**. Resources are closed even if a `SQLException` occurs inside the block.

### 6.5. Does PreparedStatement Prevent All SQL Injection?

Parameterized SQL protects **values bound via `?`**, preventing input from becoming SQL syntax. However, **table names, column names, order directions, and many SQL identifiers cannot be replaced with `?`**. If they must vary based on user requests, use an **explicit allowlist** and quote identifiers using appropriate API/DB mechanisms.

Do not build SQL like:

~~~java
// ANTI-EXAMPLE - DO NOT DO THIS:
String sql = "SELECT name FROM customers WHERE id = " + inputFromUser;
~~~

This is an **anti-pattern illustration**, not a complete program. Concatenating untrusted input into SQL can introduce SQL injection and type/escaping bugs.

Alongside parameterization, **least-privilege database credentials**, driver TLS, timeouts, application-level data access checks, secret-redacted logging, and auditing are also needed.

## 7. Connection Lifecycle: Contracts That Remain Unchanged

### 7.1. isClosed Differs from isValid

`Connection.isClosed()` only indicates whether the connection object has been closed according to the API; it **does not necessarily send an active check to the database**. A dropped socket is not always detected immediately via `isClosed()` alone.

`Connection.isValid(int timeout)`, available since Java 6/JDBC 4.0, asks the driver to verify validity via a query or other means that **actively confirm the connection**. It:

- Returns `true` if the connection is still valid, `false` if closed/invalid per the contract.
- The `timeout` parameter is in **seconds**; `0` means no timeout limit is applied to the check.
- A negative timeout must cause a `SQLException`.
- The actual validation operation is **driver-dependent** and can incur a round-trip; do not call it unconditionally before **every SQL statement** if the pool already has an appropriate validation policy.
- Does not replace `SQLException` handling: a connection can drop immediately **after** `isValid` returns true.

In the fake driver, `isValid` only checks the closed flag **to demonstrate the contract**, which is not how a real network driver implementation should work.

### 7.2. Auto-commit, commit, and rollback

When a new connection is created, auto-commit is typically **enabled** per the JDBC contract: each completed SQL statement is committed according to DB rules. Calling:

~~~java
connection.setAutoCommit(false);
~~~

is a **snippet** for an unclosed `Connection`. Afterward, the application manages transaction boundaries via `commit()` and `rollback()`. In real applications, you must:

1. Ensure all statements needing the transaction use **the same Connection**.
2. Disable auto-commit before the sequence of operations requiring atomicity.
3. Verify the **affected row count** and business conditions.
4. Call `commit()` only after all steps succeed.
5. Call `rollback()` on error or invariant failure; avoid letting a rollback failure mask the original exception.
6. Clean up statements/result sets and **return the connection to the pool** via `close()`/try-with-resources.
7. When manually managing a pooled connection, restore transaction/isolation/readOnly state according to pool policy; do not blindly assume the pool resets all state.
8. When transactions are managed by a framework/container/XA, **do not manually call `commit/rollback/setAutoCommit`** and break the transaction manager.

**Note:** calling `setAutoCommit(true)` while a transaction is active may cause the transaction to be committed per the JDBC contract. Do not use it as a "harmless reset" in a `finally` block if an unresolved transaction remains. Explicitly commit or rollback first.

Do not close a connection in the middle of an active transaction and assume every driver rolls back in the exact same way. End the transaction explicitly before closing.

### 7.3. Isolation and DatabaseMetaData

Standard isolation levels include:

~~~text
TRANSACTION_READ_UNCOMMITTED
TRANSACTION_READ_COMMITTED
TRANSACTION_REPEATABLE_READ
TRANSACTION_SERIALIZABLE
~~~

Depending on the database, these levels may behave or be supported differently, especially due to MVCC/snapshot isolation. Check `DatabaseMetaData.supportsTransactionIsolationLevel(...)` and understand real DB semantics instead of assuming every driver provides all of them.

`Connection.setTransactionIsolation(...)` changes connection state; with pooled connections, restoring the default state must be managed.

### 7.4. Resource Ownership

**A connection is not necessarily reusable after `close`.** With a pooled DataSource, `close` returns the logical connection to the pool; keeping that object to use on a later request is wrong.

PreparedStatement/ResultSet also have their own lifecycles. Example snippet:

~~~java
try (Connection c = source.getConnection();
     PreparedStatement ps = c.prepareStatement("SELECT id FROM customers")) {
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            // Use id immediately while ResultSet is still open.
        }
    }
}
~~~

This is an **illustrative snippet**; `source` must be a `DataSource` backed by a database with a `customers` table. Do not return a closed `ResultSet` or a `Stream` backed by a closed connection outside a repository.

## 8. java.sql.Wrapper: Extending Drivers While Keeping a Standard Facade

JDBC 4.0 introduced the `java.sql.Wrapper` contract with two methods:

~~~java
boolean isWrapperFor(Class<?> iface) throws SQLException;
<T> T unwrap(Class<T> iface) throws SQLException;
~~~

JDBC interfaces such as `Connection`, `Statement`, `ResultSet`, and metadata interfaces support this mechanism. The reason is that pools, application servers, or vendors often return **wrapper/proxy objects** rather than the internal object directly. When a vendor extension is truly needed:

~~~java
if (connection.isWrapperFor(VendorConnection.class)) {
    VendorConnection vendor = connection.unwrap(VendorConnection.class);
    // Keep strictly inside vendor-specific integration layer; do not scatter through business logic.
}
~~~

This is a **pseudo-Java snippet**; `VendorConnection` is a hypothetical interface from a vendor driver and **does not exist in the JDK**. Real code must import the exact API from the corresponding vendor library.

**Do not call `unwrap` unconditionally** assuming every driver supports the same vendor class. With multi-layered pools/proxies, unwrapping can yield an object no longer governed by the same lifecycle contract; use it only as permitted by vendor documentation and do not close the underlying physical connection at the wrong layer.

In the fake driver, `isWrapperFor(Connection.class)` and `unwrap(Connection.class)` are tested, sufficient to demonstrate the contract. A real driver vendor may expose specialized extensions that the fake does not support.

## 9. JDBC 4.0 with SQLXML, RowId, and NClob Data Types

A major part of JDBC 4.0 is supporting new or extended SQL:2003 data types:

| Java API | Meaning | Support notes |
| --- | --- | --- |
| `SQLXML` | SQL XML data; has `getString/setString` and stream APIs | Only when DB/driver supports XML type |
| `RowId` | SQL ROWID; `ResultSet.getRowId`, `PreparedStatement.setRowId` | Lifetime and semantics determined by DB |
| `NClob` | National character large object | Not all DBs separate national char types the same way |
| `setNString/getNString` | NCHAR/NVARCHAR values per SQL national character set | Depends on schema and driver |
| `Connection.createBlob/createClob/createNClob/createSQLXML` | Creates objects to write corresponding values | Needs `free()` when no longer used |
| `Blob/Clob/NClob.free()`, `SQLXML.free()` | Releases associated resources | Do not confuse with `Connection.close()` |

**Do not assume all drivers support every type** just because the interface defines the methods. `SQLFeatureNotSupportedException` is designed to indicate an unimplemented feature. For specific drivers/databases, check documentation and run integration tests.

### 9.1. Compilation-Only File: Jdbc40Types.java

The file below is valid Java 17+ and has been **successfully compiled with `javac --release 17`**. It **has no `main`** and does not execute SQL in the lab because there is no real database or matching tables. Its methods illustrate standard usage of JDBC 4.0 types.

~~~java
package demo.jdbc;

import java.sql.*;

public final class Jdbc40Types {
    public static boolean checkConnection(Connection connection) throws SQLException {
        return connection.isValid(2);
    }

    public static void updateXml(Connection connection, long id, String xmlText)
            throws SQLException {
        SQLXML xml = connection.createSQLXML();
        try {
            xml.setString(xmlText);
            try (PreparedStatement ps = connection.prepareStatement(
                    "UPDATE documents SET body = ? WHERE id = ?")) {
                ps.setSQLXML(1, xml);
                ps.setLong(2, id);
                ps.executeUpdate();
            }
        } finally {
            xml.free();
        }
    }

    public static void updateNationalText(Connection connection, long id, String text)
            throws SQLException {
        try (PreparedStatement ps = connection.prepareStatement(
                "UPDATE customers SET display_name = ? WHERE id = ?")) {
            ps.setNString(1, text);
            ps.setLong(2, id);
            ps.executeUpdate();
        }
    }

    public static String getNationalText(ResultSet rows) throws SQLException {
        return rows.getNString("display_name");
    }

    public static RowId readRowId(ResultSet rows) throws SQLException {
        return rows.getRowId("rid");
    }

    public static void bindRowId(PreparedStatement statement, RowId rowId)
            throws SQLException {
        statement.setRowId(1, rowId);
    }
}
~~~

Compile:

~~~bash
javac -encoding UTF-8 --release 17 -d out src/demo/jdbc/Jdbc40Types.java
~~~

`updateXml` assumes table `documents(id, body)` with an XML-compatible type; `updateNationalText` assumes table `customers(id, display_name)` with a compatible type; `readRowId` assumes the result set has a `rid` column. If the DB/driver does not support the corresponding type, the calls may throw `SQLFeatureNotSupportedException`/`SQLException`.

### 9.2. Freeing SQLXML on Java 17

In Java 17, `SQLXML` has `free()` and **cannot be used as an `AutoCloseable` in try-with-resources**. **Java SE 26/JDBC 4.5** documentation is where `Array`, `Blob`, `Clob`, `NClob`, and `SQLXML` are described as extending `AutoCloseable`. Because the compile target is `--release 17`, the code uses:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<entry>sample</entry>");
    // Send XML via PreparedStatement if database supports it.
} finally {
    xml.free();
}
~~~

This is a **snippet**, requiring an open `Connection connection` variable. Externally supplied XML requires size limits and secure parser configuration if the application parses XML itself; `SQLXML` is not by itself a defense against XXE or XML injection.

### 9.3. RowId Is Not a Long-Lived Key Portable Across Databases

`RowId` typically relates to how a database identifies a row's physical or internal location. `DatabaseMetaData.getRowIdLifetime()` indicates RowId lifetime as supported by the DB; a RowId may be unstable after updates/moves/backups or across connections/databases.

Do not store `RowId` as a permanent business identifier if the schema has a normal `PRIMARY KEY`. Use it only when specific DB functionality requires it and semantics have been tested.

### 9.4. Unicode and National Character Types

Java `String` itself stores Unicode text. **You do not need `setNString` merely because a string contains Vietnamese**: choosing `setString` vs. `setNString` depends on the **SQL column type** and driver/database capabilities. For example, SQL Server `NVARCHAR` may require national type mapping depending on the driver; on databases with Unicode by default, `VARCHAR` can also store Unicode properly.

Check the schema, collation, connection encoding, and driver documentation; **do not apply one blanket rule across all vendors**.

## 10. SQLException and Grouped Errors

JDBC 4.0 improved the exception hierarchy so database errors can be categorized more clearly. Instead of treating every `SQLException` identically, examine:

- `getSQLState()`: standard or vendor SQLState code.
- `getErrorCode()`: vendor-supplied error code.
- `getMessage()`: error message, which may contain details that need filtering when logged.
- `getCause()`: nested cause.
- `getNextException()`: chain of related `SQLException`s (e.g., in batches).
- Subclasses such as `SQLTransientException`, `SQLNonTransientException`, `SQLIntegrityConstraintViolationException`, `SQLTimeoutException`, `SQLFeatureNotSupportedException`, `SQLRecoverableException`.

Example of error logging **without passwords or full JDBC URLs containing credentials**:

~~~java
try {
    // JDBC operations here.
} catch (java.sql.SQLIntegrityConstraintViolationException e) {
    // Constraint error: usually requires fixing data/rules, do not retry blindly.
} catch (java.sql.SQLTransientConnectionException e) {
    // Transient connection error: bounded retry if operation is idempotent.
} catch (java.sql.SQLException e) {
    String state = e.getSQLState();
    int code = e.getErrorCode();
    // Write redacted log, send safe message to user.
    throw e;
}
~~~

This is a **sketch inside a method declared `throws SQLException`**, not a standalone Java file. **Do not** rely on an exception class alone to be sure an error is retryable; you must also consider **idempotency, transaction state, and database semantics**. For example, a transaction commit may already have succeeded even if the client lost the connection before receiving the response, so blindly retrying a money transfer command could cause a double write.

### 10.1. SQLFeatureNotSupportedException

A method existing in the Java SE API **does not mean the driver/database supports it**. Correct choices:

1. Verify capability with metadata or driver documentation if available.
2. Run an integration test against a real DB.
3. Catch `SQLFeatureNotSupportedException` **only where a valid alternative exists**.
4. Do not swallow the error and return a default value that makes the application think data was saved successfully.

For instance, `NClob`, `RowId`, `SQLXML`, and advanced result-set types may be restricted by the vendor.

### 10.2. SQLState in the Fake Driver

The mock in section 5 throws:

~~~java
throw new SQLException("Negative timeout", "HY092");
~~~

and the test reads back `expected.getSQLState()`. `HY092` in the lab is **a code chosen by the mock itself to demonstrate the mechanism**, not a claim that every driver or every negative-timeout case returns this exact code. The `Connection.isValid(-1)` contract guarantees a `SQLException`; the specific SQLState must be checked per driver.

## 11. Connection Pools, Timeouts, and Metadata in Modern Applications

### 11.1. Pooling and Logical Connections

In a service handling many requests, repeatedly creating physical DB connections can waste time, memory, and server-side quotas. Use a **properly configured pooling `DataSource`**. `getConnection` typically issues a logical connection from the pool, and `close()` returns it to the pool.

Do not hold a connection in a repository's static field to reuse across requests. Also do not share a `Connection` arbitrarily across threads; concurrency guarantees and transaction state must follow the driver/pool contract.

### 11.2. Different Types of Timeouts

| Timeout | API / configuration point | What it controls |
| --- | --- | --- |
| Login/connection acquisition | `DriverManager.setLoginTimeout` or `DataSource`/pool config | Waiting to create/acquire a connection, implementation-dependent |
| Validation | `Connection.isValid(seconds)` | Wait limit for connection validation check |
| Query | `Statement.setQueryTimeout(seconds)` | Wait time for statement execution, with driver semantics |
| Network/socket | Driver/pool-specific, `Connection.setNetworkTimeout` since JDBC 4.1 | Network I/O, vendor/driver-dependent |
| Pool acquisition | Pool manager configuration | Wait time to borrow a logical connection |

Do not confuse `isValid(3)` with "every query runs for at most three seconds". `Statement.setQueryTimeout` also varies in support/cancellation behavior across vendors; test it.

### 11.3. DatabaseMetaData Instead of Guessing

`Connection.getMetaData()` lets you query `DatabaseMetaData`:

~~~java
java.sql.DatabaseMetaData m = connection.getMetaData();
int major = m.getJDBCMajorVersion();
int minor = m.getJDBCMinorVersion();
boolean transactions = m.supportsTransactions();
boolean savepoints = m.supportsSavepoints();
~~~

This is an **illustrative snippet** where `connection` is a real `Connection`. Note: metadata returns information declared by the driver, and **is not sufficient to prove every usage of a feature will succeed**. For example, simply having `getJDBCMajorVersion() >= 4` does not mean `SQLXML`/`RowId` works on every type/table/DBMS.

For critical features, perform specific checks and write integration tests.

## 12. Do Not Confuse JDBC 4.0 Contracts with Legacy Practices

| Misleading habit | Problem | Modern approach |
| --- | --- | --- |
| "JDBC 4.0 requires calling `Class.forName` before every connection" | Untrue for driver JARs packaged with proper service descriptors | Rely on auto discovery; load manually only when classloading architecture requires it |
| "Java SE 26 is still JDBC 4.0" | The API evolved through 4.1–4.5 | Read docs for the right JDK and know which version introduced each feature |
| "Try-with-resources belongs to Java 6/JDBC 4.0" | JDBC 4.1 introduced `AutoCloseable` for JDBC interfaces | Use try-with-resources on Java 17+ while recording history accurately |
| "DataSource was introduced in JDBC 4.0" | It existed since JDBC 2.x | Still prefer `DataSource` with proper config/pooling |
| "DriverManager creates a pool automatically" | `DriverManager` provides no pooling guarantee | Use a `DataSource`/pool manager |
| "Implementing Driver and having a service file guarantees `getConnection` sees the driver" | The driver also needs proper registration and visibility | Ensure driver class registers/loads per contract; verify URL/classloader |
| "Drivers support every method appearing in `java.sql`" | A driver/DB may not support a specific feature | Check metadata/driver docs/integration tests; handle `SQLFeatureNotSupportedException` |
| "`isClosed()` tells whether the database is alive" | Does not actively probe the connection | Use `isValid` when appropriate, pool validation, and error handling during queries |
| "`isValid()` replaces transaction management" | Only validates the connection | Define commit/rollback/isolation separately |
| "Creating `NClob/SQLXML` is completely portable" | DB types and driver mappings differ | Check schema and vendor support |
| "`SQLXML` works with `try (SQLXML x = ...)` on Java 17" | `AutoCloseable` for `SQLXML` only arrived in newer JDKs | Call `free()` in `finally` on Java 17 |
| "`SQLType/JDBCType` debuted alongside Java 6" | JDBC 4.2/Java 8 | Record the API timeline accurately |
| "Catch `SQLException` and retry immediately" | Can cause double writes or corrupted transactions | Classify errors, check idempotency, retry with bounds |
| "Put passwords directly in the URL to debug" | Easily leaked in logs/history/events | Use secure secrets/config, do not log credentials |

## 13. Testing Modern Drivers: Contract Tests and Integration Tests

**Contract tests** on a fake driver are useful for understanding interfaces and driver discovery. However, they **do not test** SQL protocols, real queries, TLS, isolation, pooling, or vendor semantics.

### 13.1. Testing Layers

| Layer | What is tested? | Needs real DB? |
| --- | --- | --- |
| Compile/source compatibility | `javac --release 17` for JDBC code | No |
| JDBC SPI/unit demo | Service discovery, registration, URL routing, mock isValid/wrapper, close | No |
| Repository unit test with abstraction | SQL strings, parameter binding, mapping via mocks | No, though fake behavior is not vendor behavior |
| Integration DB | Opening connections, real SQL, transactions, constraints, timeouts, SQLXML/NClob/RowId | **Yes** |
| Pool/infrastructure integration | Acquire/release, validation, state reset, timeouts, health checks | Usually needs a DB or equivalent test environment |
| End-to-end security | TLS/certificates, credentials, least privilege, SQL injection defenses, failure handling | Needs target environment |

### 13.2. Practical Tests to Run Against a Vendor Database/Driver

1. **Driver JAR discovery:** open a connection without calling `Class.forName`.
2. **URL routing:** valid URL matches the driver, invalid URL does not.
3. **Network/auth failures:** DNS/refused connection/incorrect password → appropriate `SQLException`, no credential leaks.
4. **Connection validation:** `isValid(timeout)` when open, after close, when server stops/loses network, within acceptable timeout bounds.
5. **PreparedStatement:** bind strings with special characters, SQL injection payloads as text, SQL NULL, Unicode, binary.
6. **ResultSet:** read by column name, index, SQL NULL, and `wasNull` for primitive getters when needed.
7. **Transactions:** successful commit, rollback on error, isolation, lost connection during commit, idempotency handling.
8. **Pool:** borrow/return logical connections, reset autoCommit/isolation state, leak detection, max size, and acquisition timeout.
9. **Advanced types:** `createSQLXML`, `getRowId`, `setNString` on real schema; unsupported features must be detected.
10. **Wrapper:** `unwrap` the right vendor class if needed without breaking pool lifecycle.
11. **Metadata:** query `getJDBCMajorVersion`, transaction support, identifier quoting; confirm features actually work.
12. **Parallelism:** concurrency under load, statement/resource leaks, slow queries.
13. **Version upgrades:** newer drivers compatible with current JDK, DB server, and connection pool.
14. **Operations:** logs contain no passwords, TLS certificate validation enabled, secrets properly managed, query/transaction timeouts configured.

### 13.3. What to Measure in Production

Monitor the connection pool: number of borrowed logical connections, wait times, newly created connections, leak detection, authentication and network failures. Measure query latency and failure rates, distinguishing timeouts from constraint violations. Do not just check "`isValid` returns true" and assume the entire JDBC system is healthy.

## 14. Practice Exercises and Answers

**Question 1.** Why does JDBC 4.0 eliminate `Class.forName(...)` for modern driver JARs?

**Answer:** `DriverManager` uses the Java service-provider mechanism to discover driver implementations; the driver registers itself with `DriverManager` per contract. When the JAR is properly packaged and visible to the class loader, the application does not need to call `Class.forName` manually.

**Question 2.** For `getConnection`, is `Driver` or `DataSource` better?

**Answer:** `DriverManager` is still supported and suits demos/small tools; Oracle recommends `DataSource` for application code because configuration, pooling, and transaction infrastructure can be separated. `DataSource` does not automatically provide pooling if its implementation does not support it.

**Question 3.** Is `try (Connection c = ...)` a JDBC 4.0 feature?

**Answer:** No. `AutoCloseable` for JDBC `Connection`/`Statement`/`ResultSet` was added in JDBC 4.1/Java 7. We use it in Java 17+ because it remains the proper way to manage resources today.

**Question 4.** Does `isClosed() == false` guarantee the DB server is still alive?

**Answer:** No. `isValid` performs an active check when the driver properly implements the contract; `SQLException` must still be handled during queries because a connection can break after validation.

**Question 5.** Why should `Driver.connect(...)` return `null` if it does not understand the JDBC URL?

**Answer:** `DriverManager` may ask multiple drivers. `null` means this driver does not apply and allows another driver to try; for a URL belonging to the driver where connecting fails, an appropriate `SQLException` must be thrown.

**Question 6.** Can `SQLXML` use try-with-resources like `Connection` on `--release 17`?

**Answer:** No. Call `SQLXML.free()` in a `finally` block on Java 17. Java 26/JDBC 4.5 extends `AutoCloseable` to several SQL data interfaces.

**Question 7.** Can a SQL table name be replaced with `?`?

**Answer:** No. Parameter markers are for **data values**, not SQL identifiers/syntax. For dynamic table/column names, use a strict allowlist.

**Question 8.** Does `getJDBCMajorVersion() >= 4` prove the driver supports `RowId` on every DB?

**Answer:** No. A driver/DB may not support a specific type or method. Check specific metadata, driver docs, and integration tests on a real schema.

**Question 9.** Why is the fake driver allowed to print `transaction-contract=true` yet cannot be considered an ACID test?

**Answer:** The mock only verifies that `setAutoCommit/commit/rollback` calls pass through the interface; it does not connect to a database, write data, or prove isolation/durability.

**Question 10.** If a `SQLException` occurs on commit and the client loses the response, should a payment operation be retried immediately?

**Answer:** Do not retry blindly. Commit status may be unknown; idempotency mechanisms, transaction status lookups, and domain-specific handling are required to prevent double writes.

### Hands-on Exercises

1. **SPI failure:** remove `META-INF/services/java.sql.Driver` from `out` and re-run `DriverContractsDemo`, observing the error. Then restore it and confirm PASS.
2. **Registration contract:** remove `TrainingDriver`'s static initializer while keeping the service file; observe why `DriverManager.getDriver` does not see the driver when the class fails to register itself.
3. **URL handling:** add a URL `jdbc:training:readonly`, clearly define `acceptsURL`/`connect`, and add a test.
4. **Wrapper:** try `c.unwrap(Runnable.class)` and verify `SQLException` because the interface is not supported.
5. **isValid:** test negative timeout, after closing, and compare with `isClosed`. Explain the difference from a real database.
6. **DataSource:** configure a real vendor driver/small test DB to run `CustomerQueries`, create an appropriate `customers` table, and verify query and update counts.
7. **SQLXML/national text:** with a DB having compatible types, expand integration tests for `Jdbc40Types` and check `SQLFeatureNotSupportedException`.
8. **Transaction:** write two updates on the same connection, trigger an error midway, and prove rollback using a real DB; do not use only the fake.
9. **Pooling:** configure a pooled DataSource and verify `close` returns the connection for reuse rather than retaining a closed logical connection.
10. **Versions:** take the Java 26 API package summary and classify 15 methods into JDBC 4.0, 4.1, 4.2, 4.3+, and older APIs.

## 15. Official References Still Applicable

- [Oracle Java SE 26 — java.sql package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): **JDBC 4.0–4.5 history table**, version boundaries, and core components.
- [Oracle Java SE 26 — DriverManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DriverManager.html): service provider discovery, `getConnection`, `registerDriver`, and class loaders.
- [Oracle Java SE 26 — Driver](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Driver.html): `connect`, `acceptsURL`, driver registration.
- [Oracle Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `isValid`, transactions, `createSQLXML`, lifecycle, and metadata.
- [Oracle Java SE 26 — Wrapper](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Wrapper.html): `isWrapperFor` and `unwrap`.
- [Oracle Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding, `setNString`, `setSQLXML`.
- [Oracle Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): cursor, getters, `getNString`, and `getRowId`.
- [Oracle Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, next exception, error code, cause.
- [Oracle Java SE 26 — SQLXML](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): SQL XML data type and lifecycle.
- [Oracle Java SE 26 — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): recommended way to obtain connections, pooling/XA implementations.
- [Oracle Java SE 26 — javax.sql package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/package-summary.html): DataSource, pooling, transaction infrastructure.
- [Oracle Java SE 17 — java.sql package summary](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/package-summary.html): API cross-reference for `--release 17`.

**Remember:** JDBC 4.0 is not "an old driver to be revived": its foundational contracts **continue to be used by modern drivers**. Use service provider discovery and driver registration properly, prefer `DataSource`, bind data with `PreparedStatement`, manage resources with JDBC 4.1+ try-with-resources, verify `isValid` and feature support appropriately, handle `SQLException`/transactions safely, and test against a real database for behavior beyond mocks.
