# Managing Connections, Statements, and Result Sets

## 1. JDBC as the Bridge Between Java and the Database

A Java application typically performs a sequence of steps:

1. Obtain a connection to the database.
2. Prepare the SQL statement and bind parameters.
3. Send the statement to the database for execution.
4. Read the returned rows or affected row count.
5. Commit or roll back the transaction if applicable.
6. Close opened resources to return the connection to the pool or release the socket.

JDBC (*Java Database Connectivity*) provides a standard API for these steps. The most important interfaces:

| API | Role |
| --- | --- |
| `DataSource` | Provides connections; typically configured to use a connection pool |
| `Connection` | Represents a connection session and manages transactions |
| `Statement` | Executes SQL constructed as a string |
| `PreparedStatement` | Executes SQL with bound parameters |
| `CallableStatement` | Calls stored procedures/functions as supported by the driver |
| `ResultSet` | Cursor for reading rows returned by a query |
| `ResultSetMetaData` | Describes columns of a result set |
| `DatabaseMetaData` | Describes the DBMS, driver, schemas, and JDBC capabilities |
| `SQLException` | Describes JDBC/SQL errors |

A basic processing flow:

~~~text
DataSource
    |
    | getConnection()
    v
Connection
    |
    | prepareStatement(sql)
    v
PreparedStatement
    |
    | setXxx(...) + executeQuery()
    v
ResultSet
    |
    | next() -> read each column
    v
Java objects / DTO
    |
    | close ResultSet, Statement, Connection
    v
Connection returned to pool or released
~~~

This lesson focuses on **managing connections, statements, and result sets** in Java JDBC. Examples use standard JDBC APIs, near-ANSI/PostgreSQL SQL syntax, and standard Java types. Connection details, data types, generated keys, streaming, and stored procedures may depend on the driver.

## 2. Setting Up the JDBC Driver and DataSource

### 2.1. JDBC API and JDBC Driver Are Two Separate Components

The JDBC API ships with Java (`java.sql` and `javax.sql` packages). However, to connect to PostgreSQL, MySQL, SQL Server, Oracle, or SQLite, the application also needs the **corresponding JDBC driver**.

Examples:

- PostgreSQL: PostgreSQL JDBC Driver.
- MySQL: MySQL Connector/J.
- SQL Server: Microsoft JDBC Driver for SQL Server.
- Oracle: Oracle JDBC Driver.
- SQLite: SQLite JDBC driver.

The driver implements the wire protocol and translates JDBC calls into messages the DBMS understands. The same Java code can work across multiple engines, though SQL dialects, data types, and extensions may still differ.

In Maven, a dependency looks like:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version><!-- Pick a version compatible with your environment --></version>
</dependency>
~~~

Do not copy an old version from an online snippet into a new project. Choose a driver version compatible with your Java runtime, DBMS, and project update policy.

### 2.2. DataSource Is the Recommended Entry Point in Applications

`DataSource` is the standard abstraction for obtaining connections:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class ConnectionExample {
    private final DataSource dataSource;

    public ConnectionExample(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void checkConnection() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            System.out.println(
                "Connected: " + !connection.isClosed()
            );
        }
    }
}
~~~

The application receives `DataSource` via configuration or dependency injection. Benefits:

- Separates database configuration from query code.
- Allows swapping drivers/databases without rewriting the entire repository layer.
- Supports connection pooling.
- Simplifies testing with a test `DataSource` or test database.

### 2.3. DriverManager Fits Small Examples

A simple program can use `DriverManager`:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public class DirectConnectionDemo {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("DB_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        try (Connection connection =
                 DriverManager.getConnection(url, user, password)) {
            System.out.println("Connected to database");
        }
    }
}
~~~

Never put real passwords in source code, Git, or logs. Use environment variables, a secret manager, or your deployment platform's secure configuration mechanism.

Modern JDBC supports automatic driver discovery via the service provider mechanism when the driver is on the classpath/module path. Modern applications usually do not need manual `Class.forName("...Driver")` calls, unless required by legacy environments or older drivers.

### 2.4. Never Open a New Connection per SQL Query Under Load

Establishing a database connection can involve opening a socket, authenticating, negotiating TLS, and allocating server resources. Creating a new physical connection for every query rapidly drives up latency and database session counts.

Server applications typically use a **connection pool**:

~~~text
Application threads
   |       |       |
   v       v       v
Connection Pool
   |       |       |
   +-------+-------+
           |
     Database server
~~~

The pool keeps physical connections open for reuse. Each request borrows a connection, performs short-lived work, and closes the logical connection to return it to the pool.

### 2.5. HikariCP Configuration Example

HikariCP is a popular pooling library; this is an optional example, not part of standard JDBC:

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class DataSourceFactory {
    public static HikariDataSource create() {
        HikariConfig config = new HikariConfig();

        config.setJdbcUrl(System.getenv("DB_URL"));
        config.setUsername(System.getenv("DB_USER"));
        config.setPassword(System.getenv("DB_PASSWORD"));

        config.setMaximumPoolSize(10);
        config.setMinimumIdle(2);
        config.setConnectionTimeout(5_000);
        config.setValidationTimeout(2_000);
        config.setMaxLifetime(1_800_000);

        return new HikariDataSource(config);
    }
}
~~~

Close the pool on application shutdown:

~~~java
try (HikariDataSource dataSource =
         DataSourceFactory.create()) {
    // Initialize services and run the application within the appropriate scope.
}
~~~

In web applications, `DataSource` usually has application-level lifecycle and is managed by the framework. Never create and close a pool per request.

The pool numbers in the example are purely illustrative. Proper sizing depends on application instance count, worker count, DB connection limits, query duration, and concurrency. An oversized pool can overload the database; an undersized pool causes requests to wait too long.

## 3. Connection Lifecycle

### 3.1. Obtaining and Closing a Connection

~~~java
try (Connection connection = dataSource.getConnection()) {
    // Execute SQL here.
}
~~~

`Connection` implements `AutoCloseable`, so try-with-resources works directly.

- With a direct connection, `close()` releases the physical connection/resources.
- With a pooled connection, calling `close()` on the connection proxy typically **returns the connection to the pool** rather than closing the underlying socket.
- Either way, `close()` must be called. Failing to close keeps the connection borrowed and can exhaust the pool.

Never store a connection in a `static` field or singleton variable shared across all requests.

### 3.2. Connection Is a Stateful Resource

A connection carries state, such as:

- Auto-commit enabled or disabled;
- Active open transaction;
- Isolation level;
- Read-only flag;
- Current catalog/schema;
- Network timeout;
- DBMS session settings;
- Open statement/result set resources.

Connection pools usually try to reset certain state when a connection is returned, but you should not rely on resetting arbitrary custom session settings across every driver. If code changes connection state, manage and restore it properly.

### 3.3. Never Share One Connection Across Concurrent Threads

JDBC offers no general guarantee that a `Connection` can be used safely by multiple threads concurrently. A transaction is also bound to a specific connection.

Error-prone pattern:

~~~java
// Avoid: multiple requests mutating a shared connection.
public final class BadRepository {
    private final Connection sharedConnection;
}
~~~

One request can start a transaction, another runs a query on the same connection, and one commits or rolls back the other request's transaction.

Better pattern:

~~~java
public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Order findById(long orderId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return findById(connection, orderId);
        }
    }

    // Method accepting a connection inside a caller-managed transaction.
    public Order findById(Connection connection, long orderId)
            throws SQLException {
        // Execute query with the provided connection.
        return null; // Mapping is illustrated in Section 9.
    }
}
~~~

Connections are borrowed per unit of work/transaction, not shared casually across threads.

### 3.4. isClosed and isValid Do Not Replace Lifecycle Management

`connection.isClosed()` only reports whether the connection was closed according to JDBC state. It is not a comprehensive health check for every network failure.

`connection.isValid(timeoutSeconds)` can check connectivity per the driver, but calling it before every SQL statement is usually redundant: the network can still drop between the check and the query (*time-of-check to time-of-use*). Let the pool/driver manage validation and handle connection errors on actual operations.

## 4. Statement, PreparedStatement, and CallableStatement

All three interfaces execute SQL, yet serve different purposes.

| Interface | Used for | Parameter binding | Example |
| --- | --- | --- | --- |
| `Statement` | Static SQL with no input values to bind | No | `SELECT CURRENT_DATE` |
| `PreparedStatement` | Parameterized SQL | `?` placeholders | `SELECT ... WHERE id = ?` |
| `CallableStatement` | Calling stored procedures/functions per DBMS support | IN/OUT parameters per DBMS | `{ call recalculate(?) }` |

In applications, `PreparedStatement` is normally the default choice for parameterized SQL.

### 4.1. Statement

~~~java
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement();
     ResultSet resultSet =
         statement.executeQuery("SELECT CURRENT_DATE")) {

    if (resultSet.next()) {
        System.out.println(resultSet.getDate(1));
    }
}
~~~

`Statement` fits fixed SQL statements without user input concatenated into the string. Never use string concatenation to build search filters from input.

### 4.2. PreparedStatement

~~~java
String sql = """
    SELECT order_id, order_status
    FROM orders
    WHERE customer_id = ?
      AND order_status = ?
    ORDER BY order_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(sql)) {

    statement.setLong(1, 1L);
    statement.setString(2, "PAID");

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long orderId = resultSet.getLong("order_id");
            String status = resultSet.getString("order_status");

            System.out.println(orderId + ": " + status);
        }
    }
}
~~~

Key points:

- `?` is a placeholder for a **value**.
- Parameter positions start at **1**, not 0.
- All required parameters must be bound before execution.
- A `PreparedStatement` can be reused with multiple sets of values if properly reset/rebound.
- Drivers/databases may optimize preparation/execution; do not claim every `PreparedStatement` is always compiled exactly once on the server.

### 4.3. PreparedStatement Helps Prevent SQL Injection

Unsafe:

~~~java
String sql =
    "SELECT * FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet resultSet = statement.executeQuery(sql);
~~~

If `email` contains a crafted string designed to alter SQL syntax, the query can be manipulated.

Safer:

~~~java
String sql = "SELECT user_id, email FROM users WHERE email = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            // Read data.
        }
    }
}
~~~

The driver binds the value as a parameter rather than interpreting parameter contents as SQL clauses.

**`PreparedStatement` does not automatically make every dynamic SQL query safe.** If the application concatenates user-supplied table names, column names, or sort keywords, `?` placeholders generally cannot substitute for identifiers.

### 4.4. Column Names Cannot Be Bound with ?

Wrong intent:

~~~java
String sql = "SELECT ? FROM orders";
statement.setString(1, "order_id");
~~~

`?` is treated as **a value**, not a column name. The query may return the literal string `"order_id"` for every row instead of reading that column.

For dynamic sorting, use a whitelist:

~~~java
String sortColumn;

switch (requestedSort) {
    case "date":
        sortColumn = "ordered_at";
        break;
    case "amount":
        sortColumn = "total_amount";
        break;
    default:
        sortColumn = "order_id";
}

String sql =
    "SELECT order_id, ordered_at, total_amount " +
    "FROM orders ORDER BY " + sortColumn;
~~~

Only identifiers chosen from an application-controlled whitelist are interpolated into SQL. **Filter values** must still be bound via `PreparedStatement`.

### 4.5. Bind Accurate Data Types

~~~java
statement.setLong(1, orderId);
statement.setString(2, status);
statement.setBigDecimal(3, amount);
statement.setBoolean(4, active);
statement.setDate(5, sqlDate);
statement.setTimestamp(6, timestamp);
~~~

For SQL `NULL`:

~~~java
statement.setNull(1, java.sql.Types.VARCHAR);
~~~

Or use `setObject` with the appropriate type when supported by the driver. Never pass the string `"NULL"` as a substitute for SQL `NULL`.

JDBC 4.2+ supports modern Java time types, for example:

~~~java
statement.setObject(1, java.time.LocalDate.of(2026, 10, 1));
statement.setObject(
    2,
    java.time.OffsetDateTime.parse("2026-10-01T09:00:00+07:00")
);
~~~

Exact time-type mapping support depends on the driver and DB column type. Check your database contract rather than assuming all Java types map identically.

### 4.6. LIKE and Parameters

Searching for strings starting with a prefix:

~~~java
String sql =
    "SELECT product_id, product_name " +
    "FROM products WHERE product_name LIKE ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, prefix + "%");
}
~~~

Binding prevents SQL injection, yet `%` and `_` still act as `LIKE` wildcards. If users need literal matching, escape wildcards per DBMS rules and add an appropriate `ESCAPE` clause.

### 4.7. CallableStatement

Illustrative call to a procedure with one IN parameter:

~~~java
try (Connection connection = dataSource.getConnection();
     CallableStatement statement =
         connection.prepareCall("{ call recalculate_customer(?) }")) {

    statement.setLong(1, 1001L);
    statement.execute();
}
~~~

Procedure `recalculate_customer` is a hypothetical example; call syntax, parameter names, and result retrieval depend on the DBMS/driver.

For OUT parameters, register the type before execution:

~~~java
try (CallableStatement statement =
         connection.prepareCall("{ call calculate_total(?, ?) }")) {

    statement.setLong(1, 1001L);
    statement.registerOutParameter(2, java.sql.Types.DECIMAL);

    statement.execute();

    java.math.BigDecimal total = statement.getBigDecimal(2);
}
~~~

Not all databases share the same procedure/function call syntax or OUT parameter support. Check driver docs when switching engines.

## 5. Choosing the Right Execution Method

### 5.1. executeQuery

Use for SQL statements that return a result set:

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(
             "SELECT order_id FROM orders WHERE customer_id = ?")) {
    statement.setLong(1, 1L);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            System.out.println(resultSet.getLong("order_id"));
        }
    }
}
~~~

`executeQuery()` returns a `ResultSet`. In standard JDBC, use it for queries whose result set needs to be read.

### 5.2. executeUpdate

Use for `INSERT`, `UPDATE`, `DELETE`, and statements that do not return a regular `ResultSet`:

~~~java
String sql =
    "UPDATE orders SET order_status = ? WHERE order_id = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");
    statement.setLong(2, 1001L);

    int affectedRows = statement.executeUpdate();
    System.out.println("Affected rows: " + affectedRows);
}
~~~

The returned number is typically the affected row count per driver/DBMS semantics. For DDL or certain commands, the return value may be `0`. Never interpret every `0` as "SQL failed."

### 5.3. execute

Use when an SQL statement may return either a `ResultSet` or an update count, such as some stored procedures or multi-result batches:

~~~java
boolean hasResultSet = statement.execute();

if (hasResultSet) {
    try (ResultSet resultSet = statement.getResultSet()) {
        // Read result set.
    }
} else {
    int updateCount = statement.getUpdateCount();
    // Handle update count.
}
~~~

`execute()` returns `true` if the first result is a `ResultSet`, and `false` if it is an update count or there are no more results. For multiple result sets/update counts, use `getMoreResults()` and `getUpdateCount()` in proper sequence.

### 5.4. Selection Table

| Statement | Commonly used method |
| --- | --- |
| SELECT | `executeQuery()` |
| INSERT | `executeUpdate()` or batch |
| UPDATE | `executeUpdate()` |
| DELETE | `executeUpdate()` |
| DDL CREATE/ALTER/DROP | `executeUpdate()` or `execute()` depending on need/driver |
| Procedure with multiple results | `execute()` and iterate subsequent results |

Do not call `executeQuery()` for `UPDATE` or `executeUpdate()` for `SELECT` merely because they look similar. Choose by expected result type.

## 6. ResultSet Is a Row-Reading Cursor

### 6.1. The Cursor Starts Before the First Row

After `executeQuery()`, `ResultSet` does not automatically start on the first row. The cursor begins **before first**.

~~~java
try (ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        long id = resultSet.getLong("order_id");
        String status = resultSet.getString("order_status");
        System.out.println(id + " " + status);
    }
}
~~~

`next()`:

- Advances to the next row and returns `true` if a row exists.
- Returns `false` when the end of the result set is reached.
- The first call moves the cursor onto the first row if rows exist.

Forgetting to call `next()` before calling getters typically throws an `SQLException` because the cursor is not positioned on a valid row.

### 6.2. Reading Columns by Name or Index

~~~java
long orderId = resultSet.getLong("order_id");
String status = resultSet.getString("order_status");
~~~

Or:

~~~java
long orderId = resultSet.getLong(1);
String status = resultSet.getString(2);
~~~

JDBC column indexes start at **1**. Reading by label is usually easier to maintain when `SELECT` column order changes.

Labels can be affected by aliases and driver case-insensitivity rules. Use explicit aliases:

~~~sql
SELECT
    o.order_id AS order_id,
    o.order_status AS order_status
FROM orders AS o
~~~

### 6.3. Choose Getters Matching Java Types

| Common SQL/DB type | Recommended JDBC getter |
| --- | --- |
| SMALLINT/INTEGER | `getShort` / `getInt` |
| BIGINT | `getLong` |
| DECIMAL/NUMERIC | `getBigDecimal` |
| REAL/FLOAT | `getFloat` / `getDouble` |
| VARCHAR/TEXT | `getString` |
| BOOLEAN | `getBoolean` |
| DATE | `getDate` or `getObject(..., LocalDate.class)` |
| TIME | `getTime` or appropriate Java time type |
| TIMESTAMP | `getTimestamp` or appropriate Java time type |
| BINARY/BLOB | `getBytes` / `getBlob` |
| CLOB/Large TEXT | `getCharacterStream` / `getClob` |

For monetary values, generally use `BigDecimal` instead of `double` to preserve decimal math according to the column's precision/scale.

### 6.4. Primitive Getters and SQL NULL

A very important detail:

~~~java
int quantity = resultSet.getInt("quantity");
~~~

If the SQL column is `NULL`, `getInt` returns `0`. To tell whether `0` is a real value or SQL `NULL`, call `wasNull()` **immediately after the getter**:

~~~java
int quantity = resultSet.getInt("quantity");
boolean quantityWasNull = resultSet.wasNull();

if (quantityWasNull) {
    // SQL NULL
} else {
    // Actual quantity value, possibly 0.
}
~~~

The same applies to `getLong` and `getBoolean`. To preserve `null` explicitly, use wrappers or check `wasNull`:

~~~java
Integer quantity = null;
int raw = resultSet.getInt("quantity");

if (!resultSet.wasNull()) {
    quantity = raw;
}
~~~

With `getString`, SQL `NULL` generally returns Java `null`, not the string `"null"`.

### 6.5. Reading BigDecimal

~~~java
java.math.BigDecimal amount =
    resultSet.getBigDecimal("total_amount");
~~~

Do not convert money to `double` merely for convenience in arithmetic:

~~~java
// Avoid allowing binary floating-point error in monetary logic.
double amount = resultSet.getDouble("total_amount");
~~~

When comparing `BigDecimal` by numeric value, use `compareTo`:

~~~java
if (amount.compareTo(java.math.BigDecimal.ZERO) > 0) {
    // amount > 0
}
~~~

`equals` also checks scale, so `new BigDecimal("10.0").equals(new BigDecimal("10.00"))` is `false` even though both numbers have the same mathematical value.

### 6.6. Reading Dates and Times

Modern JDBC examples:

~~~java
java.time.LocalDate orderDate =
    resultSet.getObject("order_date", java.time.LocalDate.class);
~~~

~~~java
java.time.LocalDateTime localTimestamp =
    resultSet.getObject(
        "created_at",
        java.time.LocalDateTime.class
    );
~~~

For columns with time zones/offsets, pick a Java type matching the semantics (such as `OffsetDateTime`) if supported by the driver. Do not convert every `TIMESTAMP` to `LocalDateTime` and assume it represents a single global instant.

### 6.7. ResultSetMetaData

When result schema is not known ahead of time, inspect metadata:

~~~java
try (ResultSet resultSet = statement.executeQuery(sql)) {
    java.sql.ResultSetMetaData metadata =
        resultSet.getMetaData();

    int columnCount = metadata.getColumnCount();

    for (int i = 1; i <= columnCount; i++) {
        System.out.printf(
            "%d: label=%s, type=%s%n",
            i,
            metadata.getColumnLabel(i),
            metadata.getColumnTypeName(i)
        );
    }
}
~~~

`getColumnLabel` usually reflects the `SELECT` alias, while `getColumnName` may reflect the underlying column name per the driver. Metadata is helpful for generic tools, exports, and debugging; in business repositories, map columns explicitly rather than relying on dynamic metadata.

## 7. Can a ResultSet Scroll Backward or Update Rows?

### 7.1. Default Is Usually Forward-Only, Read-Only

A standard `ResultSet` is created with:

- `TYPE_FORWARD_ONLY`: moves forward only.
- `CONCUR_READ_ONLY`: rows cannot be updated through the `ResultSet`.

The `while (resultSet.next())` pattern is the most common and makes the fewest assumptions.

### 7.2. Scrollable ResultSet

JDBC lets you request a scrollable type:

~~~java
try (Statement statement = connection.createStatement(
         ResultSet.TYPE_SCROLL_INSENSITIVE,
         ResultSet.CONCUR_READ_ONLY);
     ResultSet resultSet = statement.executeQuery(
         "SELECT order_id FROM orders ORDER BY order_id")) {

    if (resultSet.last()) {
        int rowCount = resultSet.getRow();
        System.out.println("Rows: " + rowCount);
    }

    resultSet.beforeFirst();

    while (resultSet.next()) {
        System.out.println(resultSet.getLong("order_id"));
    }
}
~~~

Available methods can include `first()`, `last()`, `previous()`, `absolute()`, and `beforeFirst()`, depending on `ResultSet` type and driver.

Not every driver/database supports every scrollable type. Check `DatabaseMetaData.supportsResultSetType(...)` or handle `SQLFeatureNotSupportedException` when portability matters.

### 7.3. INSENSITIVE vs. SENSITIVE

- `TYPE_SCROLL_INSENSITIVE`: scrollable cursor that generally does not reflect changes from other transactions after creation.
- `TYPE_SCROLL_SENSITIVE`: may reflect changes depending on driver/DBMS capabilities, though not fully supported everywhere.

Type flags do not replace transaction isolation. Never rely on a sensitive `ResultSet` for multi-user data synchronization.

### 7.4. Updatable ResultSet

JDBC defines `CONCUR_UPDATABLE` and methods like `updateString` and `updateRow`, but support depends on the driver and `SELECT` structure. Complex `JOIN`/aggregate queries generally cannot be updated this way.

In business applications, an explicit `UPDATE` via `PreparedStatement` is usually easier to control:

~~~java
String sql =
    "UPDATE orders SET order_status = ? WHERE order_id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PAID");
    statement.setLong(2, 1001L);
    int affected = statement.executeUpdate();
}
~~~

## 8. Managing Resources with try-with-resources

### 8.1. Why Must All Three Layers Be Closed?

A query typically opens:

1. `Connection`;
2. `Statement`/`PreparedStatement`;
3. `ResultSet`.

Each resource can hold buffers, cursors, server handles, sockets, or pool slots. Failing to close properly can cause:

- Connection pool exhaustion;
- Open `ResultSet`s/cursors;
- Retained server statements/resources;
- Rising memory usage;
- Subsequent requests blocking for connections.

### 8.2. Standard Pattern

~~~java
String sql = """
    SELECT order_id, order_status
    FROM orders
    WHERE customer_id = ?
    ORDER BY order_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(sql)) {

    statement.setLong(1, 1L);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("order_id");
            String status = resultSet.getString("order_status");

            System.out.printf("%d %s%n", id, status);
        }
    }
}
~~~

On exiting the blocks:

- `ResultSet` closes first;
- `PreparedStatement` closes next;
- `Connection` closes last.

Java closes resources in reverse declaration order. If the body throws an exception, Java still attempts to close resources and attaches any close failure as a *suppressed exception*.

### 8.3. Do Not Close Only ResultSet

Wrong:

~~~java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
ResultSet resultSet = statement.executeQuery();

// Read finishes without closing any resources.
~~~

The safe approach is try-with-resources. If supporting legacy Java without try-with-resources, use `finally` blocks closing in order `ResultSet` → `Statement` → `Connection` without masking the primary exception.

### 8.4. Closing a Statement Closes Its Current ResultSet

When a `Statement` closes, its associated `ResultSet` also closes. Re-executing on the same `Statement` can also close the current `ResultSet` under JDBC/driver rules.

Never retain a `ResultSet` to read after closing its `Statement` or `Connection`. Read and map data while resources remain open.

### 8.5. Never Return a ResultSet from a Repository

Anti-pattern:

~~~java
public ResultSet findOrders(long customerId) throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement statement =
        connection.prepareStatement(
            "SELECT * FROM orders WHERE customer_id = ?"
        );

    statement.setLong(1, customerId);
    return statement.executeQuery();
}
~~~

This method returns a `ResultSet` with no clear owner to close `Statement`/`Connection`. Callers may forget to close them, and the `ResultSet` depends on both.

Return Java objects instead:

~~~java
public List<Order> findOrders(long customerId) throws SQLException {
    List<Order> orders = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT order_id, order_status " +
                 "FROM orders WHERE customer_id = ?"
             )) {

        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                orders.add(new Order(
                    resultSet.getLong("order_id"),
                    resultSet.getString("order_status")
                ));
            }
        }
    }

    return orders;
}
~~~

The result is Java data materialized independently of the cursor. For huge sets, use streaming/callbacks with explicit lifecycles or pagination instead of loading everything into a `List`.

## 9. Mapping ResultSet to DTO/Entity

### 9.1. A Simple DTO

~~~java
public final class Order {
    private final long orderId;
    private final String status;

    public Order(long orderId, String status) {
        this.orderId = orderId;
        this.status = status;
    }

    public long getOrderId() {
        return orderId;
    }

    public String getStatus() {
        return status;
    }
}
~~~

Mapping:

~~~java
private Order mapOrder(ResultSet resultSet) throws SQLException {
    return new Order(
        resultSet.getLong("order_id"),
        resultSet.getString("order_status")
    );
}
~~~

Extracting mapping into a dedicated method keeps query code readable and easier to test.

### 9.2. Complete Repository

~~~java
import javax.sql.DataSource;
import java.sql.*;
import java.util.ArrayList;
import java.util.List;

public final class JdbcOrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Order> findByCustomer(long customerId)
            throws SQLException {
        String sql = """
            SELECT order_id, order_status
            FROM orders
            WHERE customer_id = ?
            ORDER BY order_id
            """;

        List<Order> result = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    result.add(new Order(
                        rs.getLong("order_id"),
                        rs.getString("order_status")
                    ));
                }
            }
        }

        return result;
    }
}
~~~

This method:

- Borrows a connection;
- Binds parameters;
- Reads all rows;
- Maps to DTOs;
- Closes all resources;
- Returns a Java `List` independent of the database cursor.

### 9.3. One Row or No Rows

Use `Optional` when a query may find no match:

~~~java
public Optional<Order> findOne(long orderId) throws SQLException {
    String sql =
        "SELECT order_id, order_status FROM orders WHERE order_id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setLong(1, orderId);

        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            Order order = new Order(
                rs.getLong("order_id"),
                rs.getString("order_status")
            );

            return Optional.of(order);
        }
    }
}
~~~

Querying by primary key yields at most one row. If a query does not guarantee uniqueness, explicitly decide how multiple rows should be handled instead of arbitrarily picking the first row.

### 9.4. Reading Multiple Nullable Columns

~~~java
int rawQuantity = rs.getInt("quantity");
Integer quantity = rs.wasNull() ? null : rawQuantity;

BigDecimal amount = rs.getBigDecimal("amount");
String note = rs.getString("note");
~~~

Call `wasNull()` immediately after the corresponding getter; calling another column's getter first updates `wasNull` to reflect that newest column instead.

## 10. Transactions and Connections

### 10.1. Auto-Commit

By default, JDBC usually starts connections with `autoCommit=true`. Each statement commits automatically upon completion per driver/database rules.

~~~java
try (Connection connection = dataSource.getConnection()) {
    System.out.println(connection.getAutoCommit());
}
~~~

For simple standalone operations, auto-commit can suffice. When multiple SQL statements must **succeed or fail together**, an explicit transaction is required:

~~~java
connection.setAutoCommit(false);
try {
    // Multiple SQL statements within one transaction.
    connection.commit();
} catch (SQLException e) {
    connection.rollback();
    throw e;
}
~~~

### 10.2. Transfer Example Requiring a Transaction

Suppose we have:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);
~~~

A transfer consists of two `UPDATE`s:

1. Debit the source account.
2. Credit the destination account.

If the second statement fails after the first committed independently, money vanishes from the source account. A transaction is required.

~~~java
public void transfer(
        DataSource dataSource,
        long fromAccount,
        long toAccount,
        BigDecimal amount) throws SQLException {

    if (amount == null || amount.signum() <= 0) {
        throw new IllegalArgumentException(
            "amount must be positive"
        );
    }

    if (fromAccount == toAccount) {
        throw new IllegalArgumentException(
            "source and destination must differ"
        );
    }

    String debitSql = """
        UPDATE accounts
        SET balance = balance - ?
        WHERE account_id = ?
          AND balance >= ?
        """;

    String creditSql = """
        UPDATE accounts
        SET balance = balance + ?
        WHERE account_id = ?
        """;

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            int debited;

            try (PreparedStatement debit =
                     connection.prepareStatement(debitSql)) {
                debit.setBigDecimal(1, amount);
                debit.setLong(2, fromAccount);
                debit.setBigDecimal(3, amount);
                debited = debit.executeUpdate();
            }

            if (debited != 1) {
                throw new SQLException(
                    "Source account missing or insufficient balance"
                );
            }

            int credited;

            try (PreparedStatement credit =
                     connection.prepareStatement(creditSql)) {
                credit.setBigDecimal(1, amount);
                credit.setLong(2, toAccount);
                credited = credit.executeUpdate();
            }

            if (credited != 1) {
                throw new SQLException("Destination account not found");
            }

            connection.commit();

        } catch (SQLException | RuntimeException e) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                e.addSuppressed(rollbackError);
            }
            throw e;
        }
    }
}
~~~

The source `UPDATE` includes the `balance >= amount` guard at write time. That prevents debiting when balance is insufficient; the `CHECK` constraint provides an additional layer of protection.

The transaction guarantees both changes commit or roll back together at the database level. In real systems, you must also consider row locking, isolation, deadlocks, lock ordering, and transfer request idempotency.

### 10.3. Do Not Commit Inside Every Loop Iteration if All-or-Nothing Is Required

If a batch of 100 orders must succeed together, committing after each order can leave the first 60 written while the last 40 fail. That may be intentional if partial processing is acceptable, but it is no longer an all-or-nothing transaction.

Define transaction boundaries by **business unit of work**, not by Java loop convenience.

### 10.4. Savepoints

When partial rollback inside a transaction is needed:

~~~java
connection.setAutoCommit(false);

Savepoint savepoint = connection.setSavepoint("before_optional_step");

try {
    // Perform a step that may fail.
    connection.releaseSavepoint(savepoint);
} catch (SQLException e) {
    connection.rollback(savepoint);
    // Continue according to application policy.
}
~~~

A savepoint does not commit the transaction. After rolling back to a savepoint, the transaction remains open and still needs a final commit or rollback. Detailed support and behavior may vary by driver/database.

### 10.5. Isolation Levels

JDBC defines standard levels:

- `TRANSACTION_READ_UNCOMMITTED`;
- `TRANSACTION_READ_COMMITTED`;
- `TRANSACTION_REPEATABLE_READ`;
- `TRANSACTION_SERIALIZABLE`.

Setting the level:

~~~java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);
~~~

Available levels and actual semantics depend on the DBMS. Databases may map or disallow certain levels differently.

Do not blindly pick `SERIALIZABLE` for every query thinking "higher is better": higher isolation can increase locking, contention, and retry rates. Choose based on the business anomalies to prevent and how rejected transactions are handled.

### 10.6. Read-Only Hint

~~~java
connection.setReadOnly(true);
~~~

This is a hint to the driver/DBMS that may help select an appropriate execution path or block writes depending on the engine. Do not treat it as a replacement for SQL `GRANT/REVOKE` permissions or an absolute security guarantee.

### 10.7. Restoring State When Using a Pool

With a connection pool, changes to connection state like auto-commit, isolation, read-only, and schema can leak to subsequent borrowers if the pool/driver does not reset them properly or code mismanages them.

Guidelines:

- Do not alter state unnecessarily;
- If altered, restore after the transaction or use a managed transaction abstraction;
- Close the connection on every code path;
- Never hold a transaction open across HTTP calls, user prompts, or long non-DB work.

In the transfer example, the connection closes immediately after commit/rollback; the pool can reset the proxy before handing it to the next request.

## 11. Batch Processing

### 11.1. Why Use Batching?

When inserting many rows, executing row by row incurs many client-server round trips. `addBatch()` and `executeBatch()` group operations on the same `PreparedStatement`:

~~~java
String sql = """
    INSERT INTO order_items (
        order_id, line_no, product_id, quantity, unit_price
    )
    VALUES (?, ?, ?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    connection.setAutoCommit(false);

    try {
        for (OrderItem item : items) {
            statement.setLong(1, item.getOrderId());
            statement.setInt(2, item.getLineNo());
            statement.setLong(3, item.getProductId());
            statement.setInt(4, item.getQuantity());
            statement.setBigDecimal(5, item.getUnitPrice());

            statement.addBatch();
        }

        int[] updateCounts = statement.executeBatch();
        connection.commit();

    } catch (SQLException | RuntimeException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
~~~

Batching can reduce round trips and leverage driver optimizations, though it does not guarantee every driver sends a single packet or every database executes it as one statement.

### 11.2. Update Counts

The array returned by `executeBatch()` can contain:

- Affected row counts;
- `Statement.SUCCESS_NO_INFO`: succeeded, but exact row count is unknown to the driver;
- `Statement.EXECUTE_FAILED`: batch command failed in certain continue-on-error modes.

Errors may raise `BatchUpdateException`, containing update counts executed or reported before failure. Details depend on the driver and how the DBMS processes batches.

Never assume every array element equals `1`. If business rules require confirming every record was created, verify counts/keys/constraints per driver capabilities.

### 11.3. Chunking Large Batches

A list of millions of items should not always go into one giant batch. Split into chunks:

~~~java
int batchSize = 500;
int pending = 0;

for (OrderItem item : items) {
    bindItem(statement, item);
    statement.addBatch();
    pending++;

    if (pending == batchSize) {
        statement.executeBatch();
        statement.clearBatch();
        pending = 0;
    }
}

if (pending > 0) {
    statement.executeBatch();
}
~~~

`bindItem` is an application-defined helper. If all chunks share one transaction, memory and transaction duration still grow with total work; commit per chunk if partial progress is acceptable.

### 11.4. Batching Does Not Replace Validation

Before adding to a batch, validate input or rely on database constraints:

- `NOT NULL`;
- `CHECK`;
- `FOREIGN KEY`;
- `UNIQUE`;
- precision/scale limits;
- business state rules.

If one row is invalid, the batch may fail depending on driver/database. Define the policy: roll back the whole batch, record failed rows and continue, or run controlled sub-batches.

## 12. Generated Keys and RETURNING

### 12.1. Retrieving Auto-Generated Keys with JDBC

When a table has an identity/auto-increment column:

~~~java
String sql = """
    INSERT INTO orders (customer_id, ordered_at, order_status)
    VALUES (?, CURRENT_TIMESTAMP, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             sql,
             Statement.RETURN_GENERATED_KEYS
         )) {

    statement.setLong(1, 1L);
    statement.setString(2, "NEW");

    int affected = statement.executeUpdate();

    if (affected != 1) {
        throw new SQLException("Expected one inserted order");
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (keys.next()) {
            long generatedOrderId = keys.getLong(1);
            System.out.println(generatedOrderId);
        } else {
            throw new SQLException("No generated key returned");
        }
    }
}
~~~

`getGeneratedKeys()` returns a `ResultSet` of keys supplied by the driver per its capabilities. Not all drivers/databases return the same count or types of keys across all `INSERT`/batch forms. Check driver docs and test on the real database.

### 12.2. PostgreSQL RETURNING

PostgreSQL supports:

~~~sql
INSERT INTO orders (
    customer_id, ordered_at, order_status
)
VALUES (?, CURRENT_TIMESTAMP, ?)
RETURNING order_id, ordered_at;
~~~

JDBC can call `executeQuery()` on statements with `RETURNING` using the PostgreSQL driver:

~~~java
String sql = """
    INSERT INTO orders (customer_id, ordered_at, order_status)
    VALUES (?, CURRENT_TIMESTAMP, ?)
    RETURNING order_id, ordered_at
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 1L);
    statement.setString(2, "NEW");

    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            long id = rs.getLong("order_id");
        }
    }
}
~~~

`RETURNING` is a DBMS-specific SQL feature, not universal SQL syntax. SQL Server has `OUTPUT INSERTED...`; MySQL/Oracle have their own mechanisms depending on version/driver.

## 13. Handling Large Result Sets

### 13.1. Do Not Load All Rows Into a List Unnecessarily

Pattern:

~~~java
List<Order> all = repository.findAll();
~~~

on a table with millions of orders can fill the heap with objects. Consider:

- Conditional filtering;
- Pagination;
- Keyset pagination;
- Streaming with cursors/fetch size;
- Batched exports;
- Database-side aggregation when only statistics are needed.

### 13.2. Fetch Size

JDBC lets you set a hint:

~~~java
statement.setFetchSize(500);
~~~

`fetchSize` hints how many rows the driver should fetch per round trip from the database, not a cap on total rows. Support and effect depend on the driver.

Some drivers buffer the entire result set even when fetch size is set. Others require specific transaction/cursor configuration to enable streaming.

### 13.3. PostgreSQL JDBC Cursor-Based Fetching

With the PostgreSQL JDBC driver, to use cursor-based fetching instead of loading the entire result set by default, you typically need:

- Forward-only `ResultSet`;
- `fetchSize` greater than 0;
- `autoCommit=false` so the cursor lives inside a transaction;
- Reading the `ResultSet` while the transaction/connection stays open.

Example:

~~~java
String sql = """
    SELECT order_id, order_status
    FROM orders
    ORDER BY order_id
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement statement =
             connection.prepareStatement(
                 sql,
                 ResultSet.TYPE_FORWARD_ONLY,
                 ResultSet.CONCUR_READ_ONLY
             )) {

        statement.setFetchSize(500);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                long orderId = rs.getLong("order_id");
                String status = rs.getString("order_status");

                process(orderId, status);
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
~~~

`process` illustrates application logic. If per-row work is slow or calls external APIs while the cursor is open, the transaction can stay open too long; consider paged reads and closing transactions early.

This is **PostgreSQL JDBC driver-specific behavior**, not directly applicable as-is to MySQL/SQL Server/Oracle.

### 13.4. Keyset Pagination

Instead of a huge offset:

~~~sql
SELECT order_id, order_status
FROM orders
ORDER BY order_id
LIMIT 500 OFFSET 500000;
~~~

use the last page's key:

~~~sql
SELECT order_id, order_status
FROM orders
WHERE order_id > ?
ORDER BY order_id
LIMIT ?;
~~~

Java:

~~~java
long lastSeenId = 0L;
int pageSize = 500;

while (true) {
    List<Order> page =
        repository.findAfter(lastSeenId, pageSize);

    if (page.isEmpty()) {
        break;
    }

    for (Order order : page) {
        process(order);
        lastSeenId = order.getOrderId();
    }
}
~~~

Keyset pagination is generally far more efficient deep into large tables when backed by a proper index and stable sort order. When sorting by multiple columns, the cursor must carry **all sort-key columns** with matching tuple/keyset predicates.

### 13.5. Never Return a ResultSet Through the Web Layer

Never keep a `ResultSet` open while an HTTP client slowly downloads data. Read/map into DTOs within the transaction/resource scope and close database resources, or use a well-designed streaming pipeline with explicit timeouts, cancellation, and lifecycle management.

Database connections are scarce resources; a slow network client must not hold a pool slot indefinitely.

## 14. Statement Timeout, Fetch Direction, and Limits

### 14.1. Query Timeout

~~~java
statement.setQueryTimeout(10);
~~~

The argument is in seconds per JDBC. The driver may request the database to cancel the SQL statement once exceeded. Exact support and precision depend on the driver/database.

JDBC timeouts do not replace:

- Pool acquisition timeouts;
- Network/socket timeouts;
- Framework transaction timeouts;
- Overall HTTP request deadlines;
- DBMS lock/statement timeouts.

Configure them consistently so requests do not hold resources too long.

### 14.2. Max Rows

~~~java
statement.setMaxRows(1000);
~~~

Caps the maximum rows returned by a `ResultSet` per driver support. This does not replace SQL `LIMIT`/`FETCH FIRST` when you want the optimizer to limit work inside the database.

### 14.3. Fetch Direction

`setFetchDirection(ResultSet.FETCH_FORWARD)` is a hint to the driver; do not treat it as a performance guarantee. Most application queries use forward-only.

### 14.4. Canceling a Statement

JDBC provides `Statement.cancel()` to request cancellation of a running statement if supported by the driver. Cancellation may not be immediate and is not guaranteed to halt every DBMS instantaneously. After cancellation or timeout, handle transaction and connection state per driver documentation.

### 14.5. Network Timeout

`Connection` provides `setNetworkTimeout(Executor, milliseconds)` in modern JDBC. This configures wait times for network operations; do not confuse it with statement timeout. Driver support varies and requires an appropriate `Executor`.

## 15. SQLException and Error-Handling Strategies

### 15.1. SQLException Carries More Than Just a Message

Key properties:

~~~java
try {
    // JDBC operation
} catch (SQLException e) {
    System.err.println(e.getMessage());
    System.err.println(e.getSQLState());
    System.err.println(e.getErrorCode());
    throw e;
}
~~~

- `getMessage()`: error description.
- `getSQLState()`: standard/driver SQL state code.
- `getErrorCode()`: DBMS vendor error code.
- `getNextException()`: next chained JDBC exception.

Never parse message text alone to decide retries; messages can change across versions, locales, or drivers.

### 15.2. Walking Chained Exceptions

~~~java
catch (SQLException e) {
    for (SQLException current = e;
         current != null;
         current = current.getNextException()) {

        logger.error(
            "SQLState={}, vendorCode={}, message={}",
            current.getSQLState(),
            current.getErrorCode(),
            current.getMessage()
        );
    }

    throw e;
}
~~~

`logger` illustrates an SLF4J-style logging API. Never write passwords, tokens, or sensitive SQL payloads into logs.

### 15.3. Error Classification

JDBC provides useful subtypes:

| Type | General meaning |
| --- | --- |
| `SQLTransientException` | Potentially transient error; retry might succeed |
| `SQLNonTransientException` | Error unlikely to succeed if repeated identically |
| `SQLRecoverableException` | May require reconnecting or recovery action |
| `SQLTimeoutException` | Operation timed out |
| `SQLIntegrityConstraintViolationException` | Integrity constraint violated |
| `SQLSyntaxErrorException` | SQL syntax or related error |

Drivers do not always map every error into the exact subtype. Always inspect `SQLState`/vendor codes and database semantics.

### 15.4. Do Not Retry Every SQLException

Retrying can make sense for deadlocks, serialization failures, or transient network errors, but:

- Syntax errors will not fix themselves on retry;
- Unique constraint violations may indicate business conflicts;
- An `INSERT` may have committed on the server before the client lost the connection;
- Retrying a non-idempotent operation can duplicate records or double-charge.

For transactions failing due to deadlock/serialization failure, you typically must **retry the entire transaction** per policy, not just the last SQL statement. Enforce retry limits, backoff, deadlines, and proper idempotency keys.

### 15.5. Resource-Closing Errors and Suppressed Exceptions

Try-with-resources closes resources automatically on exceptions. If the body throws an exception and closing also fails, the close error is usually attached to `getSuppressed()` instead of overwriting the primary exception.

When debugging:

~~~java
for (Throwable suppressed : e.getSuppressed()) {
    logger.warn("Resource close failed", suppressed);
}
~~~

Never swallow the original exception in a `finally` block that just prints a message and continues as if the transaction succeeded.

## 16. Connection Pool Management and Operations

### 16.1. Pool Settings

| Setting | Meaning |
| --- | --- |
| Maximum pool size | Maximum physical connections held by the pool |
| Minimum idle | Target/minimum idle connections depending on pool |
| Connection timeout | Time to wait when borrowing a connection |
| Idle timeout | Idle duration before pool may evict a connection |
| Max lifetime | Maximum age of a connection before replacement |
| Validation timeout | Timeout for connection liveness checks |
| Leak detection | Warning when a connection is borrowed beyond threshold |

Exact names and semantics vary by pooling library.

### 16.2. Pool Exhaustion

A pool has 10 connections. If 10 requests borrow connections and fail to close them, the 11th request blocks or times out. Common causes:

- Missing try-with-resources;
- Holding a `ResultSet` open when sending HTTP responses;
- Keeping transactions open during external API calls;
- Long-running queries;
- An exception path failing to close resources;
- Nested connection borrowing within the same request exhausting the pool.

### 16.3. Do Not Increase Pool Size to Mask Slow Queries

When queries are slow, enlarging the pool lets more queries run concurrently, increasing contention and making the database even slower. Inspect:

- Query plans and indexes;
- Active/idle connection counts;
- Pool acquisition wait time;
- Query execution time;
- Lock waits and deadlocks;
- DB CPU, I/O, and memory;
- Transaction durations.

A pool is a concurrency limiter and connection reuser, not an SQL accelerator.

### 16.4. Do Not Acquire Connections Too Early

In a service:

~~~java
public OrderSummary buildSummary(long customerId) throws SQLException {
    // Perform non-DB checks before borrowing a connection.
    validateCustomerId(customerId);

    try (Connection connection = dataSource.getConnection()) {
        return querySummary(connection, customerId);
    }
}
~~~

When external services must be called, avoid holding connections/transactions open across network waits whenever the flow can be separated.

### 16.5. Shared DataSource, Per-Work Connections

Normally `DataSource`/pool is shared and thread-safe per library documentation. `Connection`, `Statement`, and `ResultSet` are created for one unit of work and then closed. Never confuse a thread-safe `DataSource` with thread-safe sharing of the objects it dispenses.

## 17. Architecture Pattern: Services, Repositories, and Transaction Boundaries

### 17.1. Repository Managing Simple Queries

The repository accepts `DataSource` and closes the connection when the operation finishes:

~~~java
public List<Order> findByStatus(String status) throws SQLException {
    String sql = """
        SELECT order_id, order_status
        FROM orders
        WHERE order_status = ?
        ORDER BY order_id
        """;

    List<Order> orders = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setString(1, status);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                orders.add(mapOrder(rs));
            }
        }
    }

    return orders;
}
~~~

### 17.2. Multiple Repositories in One Transaction Must Share One Connection

If a service must update both `order` and `payment` in **one transaction**, do not let each repository borrow its own independent connection. Separate connections mean two separate transactions.

A simple pattern is for the service to open the connection and pass it to repositories:

~~~java
public void completeOrder(long orderId) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            orderRepository.markPaid(connection, orderId);
            paymentRepository.recordCapture(connection, orderId);
            connection.commit();
        } catch (SQLException | RuntimeException e) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                e.addSuppressed(rollbackError);
            }
            throw e;
        }
    }
}
~~~

Repository methods accepting a `Connection` must not close the caller-owned connection:

~~~java
public void markPaid(Connection connection, long orderId)
        throws SQLException {
    String sql = """
        UPDATE orders
        SET order_status = 'PAID'
        WHERE order_id = ?
          AND order_status = 'PENDING'
        """;

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setLong(1, orderId);

        int affected = statement.executeUpdate();
        if (affected != 1) {
            throw new SQLException("Order not pending or not found");
        }
    }
}
~~~

Ownership conventions are critical:

- Whoever **borrows** the connection closes it.
- Methods that **receive** a connection from a caller never close it.
- The service or transaction manager owns commit/rollback.
- Repositories close any `Statement`/`ResultSet` they create.

Frameworks like Spring have their own transaction managers and `DataSource` integration. When using a framework, never mix manual transaction management with transactional proxies unless you understand how connection binding works.

### 17.3. Never Couple Transactions to HTTP Processing Time

Common flawed design:

~~~text
BEGIN TRANSACTION
  UPDATE database
  Call payment API over network (takes 8 seconds)
  Wait for user confirmation
  UPDATE database
COMMIT
~~~

The transaction holds connections and locks while waiting on external work. The system stalls easily and risks external side effects that cannot roll back with the DB.

Better designs use state machines, outboxes, sagas, or asynchronous workflows with short transactions at each step.

## 18. Checking Driver Capabilities with DatabaseMetaData

JDBC supports querying driver/database capabilities:

~~~java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    System.out.println(metadata.getDatabaseProductName());
    System.out.println(metadata.getDatabaseProductVersion());
    System.out.println(metadata.getDriverName());
    System.out.println(metadata.getDriverVersion());

    boolean supportsBatch =
        metadata.supportsBatchUpdates();

    boolean supportsTransactions =
        metadata.supportsTransactions();

    System.out.println("Batch: " + supportsBatch);
    System.out.println("Transactions: " + supportsTransactions);
}
~~~

Other useful checks:

- `supportsResultSetType`;
- `supportsResultSetConcurrency`;
- `supportsSavepoints`;
- `supportsTransactionIsolationLevel`;
- When generated keys are required, verify specific API/driver behavior in practice; never assume all drivers support all `INSERT`/batch forms identically.

Never use metadata as a substitute for integration tests. Metadata reports what the driver advertises, while actual runtime behavior must be verified in the target environment.

## 19. Common Anti-Patterns

| Anti-pattern | Consequence | Right approach |
| --- | --- | --- |
| Concatenating input into SQL | SQL injection | `PreparedStatement` and parameter binding |
| One `static Connection` for all requests | Interleaved transactions, concurrency bugs | Borrow per-task connections from `DataSource`/pool |
| Forgetting to close `ResultSet`/`Statement`/`Connection` | Cursor and pool leaks | try-with-resources |
| Returning `ResultSet` from repository | Caller struggles with lifecycle | Map to DTO/`List` or managed stream |
| Calling `getInt` without `wasNull` | Confuses SQL `NULL` with `0` | Call `wasNull` right after getter |
| Using `double` for money | Decimal precision errors | `BigDecimal` |
| Calling `executeQuery` for `UPDATE` | Wrong execution API | `executeUpdate` |
| Calling `executeUpdate` for `SELECT` | Cannot read `ResultSet` | `executeQuery` |
| Using `Statement` with user input | Injection/escaping bugs | `PreparedStatement` |
| Binding column name with `?` | Placeholder becomes a value | Identifier whitelist |
| Opening transaction then calling HTTP | Long-held locks/connections | Decouple transactions and side effects |
| Committing every row unintentionally | Loses all-or-nothing guarantee | Explicit transaction boundaries |
| Retrying every `SQLException` | Repeats permanent errors or creates duplicates | Classify errors, idempotency, bounded retries |
| Increasing pool size for slow queries | Overloads DB further | Tune queries and concurrency |
| Treating `fetchSize` as `LIMIT` | Still reads all rows | SQL filtering/pagination |
| Loading millions of rows into `ArrayList` | High heap consumption | Streaming/cursors/keyset pagination |
| Uncontrolled nested connection borrowing | Pool exhaustion | Pass shared connection in transaction |
| Closing caller-provided connection | Breaks caller's transaction | Follow ownership convention |
| Not rolling back on exception | Connection returned with dirty transaction | Roll back before closing |
| Logging only `e.getMessage()` | Loses `SQLState`/vendor code | Log safe diagnostics |
| Logging passwords/sensitive SQL | Secret exposure | Redact sensitive data |

## 20. Practice Exercises with Answers

### Exercise 1 — Connecting with DataSource

Write Java code to obtain a connection and close it automatically.

**Answer:**

~~~java
try (Connection connection = dataSource.getConnection()) {
    System.out.println(connection.getMetaData().getURL());
}
~~~

Try-with-resources calls `close` upon exiting the block.

### Exercise 2 — PreparedStatement

Look up an order by `order_id` using a parameter.

**Answer:**

~~~java
String sql =
    "SELECT order_id, order_status FROM orders WHERE order_id = ?";

try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setLong(1, orderId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String status = rs.getString("order_status");
        }
    }
}
~~~

### Exercise 3 — Where Do Placeholder Indexes Start?

For `WHERE customer_id = ? AND order_status = ?`, what are the parameter indexes?

**Answer:** the first parameter is 1, the second is 2. JDBC does not 0-index placeholders.

### Exercise 4 — Choosing Execution Method

Which method should a `SELECT` returning multiple rows use?

**Answer:** `executeQuery()`, then iterate `ResultSet` with `next()`.

### Exercise 5 — UPDATE and Row Count

An `UPDATE` needs to know how many rows were affected. Which method is used?

**Answer:** `executeUpdate()` returns the update count as an `int` for applicable statements.

### Exercise 6 — SQL Injection

Why is `"WHERE email = '" + email + "'"` dangerous? How do you fix it?

**Answer:** input can alter SQL structure. Use `WHERE email = ?` and `setString(1, email)`.

### Exercise 7 — Binding Column Names

Can `ORDER BY ?` with `"created_at"` bound select the sort column?

**Answer:** no. Placeholders are values. Pick the identifier from a whitelist and interpolate it; still bind filter values.

### Exercise 8 — ResultSet Cursor

Right after `executeQuery()`, can you call `getLong(1)` immediately?

**Answer:** no. The cursor starts before-first; call `next()` and only call getters when it returns `true`.

### Exercise 9 — JDBC Column Index

What is the index of the first column in a `ResultSet`?

**Answer:** 1. JDBC column indexes are 1-based.

### Exercise 10 — NULL and getInt

What does reading an SQL `NULL` column with `getInt("quantity")` return? How do you distinguish it?

**Answer:** returns `0`; call `wasNull()` immediately after the getter. If `true`, the SQL value was `NULL`.

### Exercise 11 — BigDecimal

Why should money columns be read using `getBigDecimal`?

**Answer:** `BigDecimal` represents decimals with proper precision/scale, avoiding binary floating-point errors like `double` in monetary math.

### Exercise 12 — Closing Resources

Declared in order `Connection`, `PreparedStatement`, `ResultSet` in try-with-resources. In what order does Java close them?

**Answer:** reverse declaration order: `ResultSet`, `PreparedStatement`, `Connection`.

### Exercise 13 — Who Closes the Connection?

A repository receives a `Connection` from a service managing a transaction. Should the repository close that connection?

**Answer:** no. The caller/service owns the connection and handles commit/rollback/close. The repository closes the `Statement`/`ResultSet` it creates.

### Exercise 14 — Auto-Commit

To ensure two `UPDATE`s commit or roll back together, what must be done?

**Answer:** disable auto-commit, execute both on the same connection, commit if all succeed, and roll back on error.

### Exercise 15 — Pool

When calling `close()` on a connection borrowed from HikariCP, is the physical socket necessarily closed?

**Answer:** no. The proxy typically returns the connection to the pool for reuse. Still, the application must always call `close`.

### Exercise 16 — Batch

Which methods add multiple parameter sets to one `PreparedStatement` batch?

**Answer:** bind each set, call `addBatch()`, then `executeBatch()`; inspect update counts and handle batch exceptions.

### Exercise 17 — Generated Key

To retrieve an identity key generated by an `INSERT`, which option prepares the statement?

**Answer:** `Statement.RETURN_GENERATED_KEYS`, execute, then read `statement.getGeneratedKeys()` per driver support.

### Exercise 18 — Fetch Size

Does `setFetchSize(500)` mean at most 500 rows are retrieved?

**Answer:** no. It hints batch fetch size to the driver, not a total row limit. To cap rows, use SQL `LIMIT`/`FETCH FIRST` or pagination.

### Exercise 19 — Retry

An `INSERT` may have committed before the client lost network connectivity before receiving the response. What can blind retries cause?

**Answer:** duplicate records or repeated side effects. Idempotency keys/unique constraints and outcome checks are needed before retrying.

### Exercise 20 — Shared Connection

Two threads use the same `Connection`; one commits while the other is mid-operation. Why is this dangerous?

**Answer:** transactions and connection state can collide; JDBC does not guarantee thread-safe concurrent sharing. Each unit of work needs its own connection or a properly managed transaction mechanism.

### Exercise 21 — Scrollable ResultSet

To call `last()` or `previous()`, what type of `ResultSet` must be requested?

**Answer:** a scrollable type such as `TYPE_SCROLL_INSENSITIVE` or `TYPE_SCROLL_SENSITIVE` if supported by the driver. Default forward-only does not support it.

### Exercise 22 — SQLException

Besides the message, what else should be inspected when diagnosing SQL errors?

**Answer:** `SQLState`, vendor error code, chained exceptions via `getNextException()`, and suppressed exceptions from closing resources.

### Exercise 23 — Transaction Boundary

A transaction updates the database, waits 30 seconds for a user click, and then commits. What is the risk?

**Answer:** long-held connections/locks, pool exhaustion, and higher contention. Split into short transactions or explicit workflow states.

### Exercise 24 — Mapping DTO

Why do repositories typically return `List`/DTOs instead of `ResultSet`?

**Answer:** DTOs do not depend on cursors/`Statement`/`Connection`, allowing resources to close before the service/web layer consumes data. For large sets, use streaming or pagination with clear lifecycles.

### Exercise 25 — Choosing the Right API

An SQL call can return either a `ResultSet` or an update count depending on the procedure. Which API should be used?

**Answer:** `execute()`, then check `getResultSet()`/`getUpdateCount()` and `getMoreResults()` for multiple results.

## 21. Checklist Before Shipping JDBC Code

1. **Driver:** are dependency and version compatible with the DBMS and Java runtime?
2. **DataSource:** is a `DataSource`/pool with application-managed lifecycle used?
3. **Connection ownership:** who borrows, who closes, and who commits/rolls back?
4. **Concurrency:** are `Connection`/`Statement`/`ResultSet` shared across threads?
5. **SQL safety:** are values bound via `PreparedStatement`? Are dynamic identifiers whitelisted?
6. **Statement API:** were `executeQuery`, `executeUpdate`, or `execute` chosen properly?
7. **ResultSet:** is `next()` called before getters, with matching types and labels?
8. **NULL:** do primitive getters check `wasNull()` where needed?
9. **Precision:** does money use `BigDecimal`?
10. **Resources:** are `ResultSet`, `Statement`, and `Connection` closed on all paths?
11. **Transactions:** are multi-step business operations on the same connection and transaction?
12. **Rollback:** do exceptions roll back and preserve rollback failures as suppressed?
13. **Pool:** do timeouts, pool size, and max lifetime fit total database load?
14. **Batch:** are update counts, `BatchUpdateException`, and chunk size handled?
15. **Generated keys:** does the driver support the chosen key retrieval method?
16. **Large results:** are pagination/fetch size/streaming used instead of loading everything into heap?
17. **Timeouts:** do statement, network, pool, and request deadlines align?
18. **Retries:** are retries limited to suitable errors, bounded, and idempotent?
19. **Logging:** are `SQLState`/vendor codes logged while sensitive data is redacted?
20. **Integration tests:** are tests executed against the exact production DBMS and driver?

## 22. Summary

Good JDBC management means managing **resource lifecycles, SQL parameters, cursors, and transactions**:

- **`DataSource`** supplies connections; server applications generally use pools to reuse physical connections.
- **`Connection`** holds session and transaction state. Borrow it per unit of work, never share casually across threads, and close when done.
- **`Statement`** runs static SQL; **`PreparedStatement`** binds values safely; **`CallableStatement`** invokes routines per DBMS support.
- Choose `executeQuery`, `executeUpdate`, or `execute` according to expected result type.
- **`ResultSet`** is a cursor: call `next()` before reading, use properly typed getters, check `wasNull()` after primitive getters, and map data while resources remain open.
- **try-with-resources** closes `ResultSet`, `Statement`, and `Connection` in the right order.
- **Transactions** group operations that must succeed or fail together; roll back on error and keep transactions short.
- **Batching, generated keys, fetch size, and pagination** support heavy workloads, though specifics depend on driver and DBMS.
- **`SQLException`** must be classified; retries must be bounded, idempotent, and account for outcomes that might have committed.

Practical rule: **borrow connections within the right scope, bind data rather than concatenating SQL, read `ResultSet`s while resources are open, close every resource, and define transaction boundaries around business units of work**. With clear boundaries, Java database access code becomes safer, easier to control, and more reliable in production.
