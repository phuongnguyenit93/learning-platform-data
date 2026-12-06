# Using `JdbcRowSet` for a Connected Model

In JDBC, a standard `ResultSet` is tied to the `Statement` and `Connection` that created it. When you need a component with a JavaBean-like interface that supports setting an SQL query, binding parameters, navigating results, and receiving cursor-position change events, Java provides `javax.sql.rowset.JdbcRowSet`. Although it belongs to the **RowSet** family, `JdbcRowSet` is a **connected RowSet**: after executing a query, it maintains a connection to the data source to interact with the results, unlike `CachedRowSet`, which typically holds an **offline** copy of the data.

This lesson belongs to the **Offline Row Sets** chapter of the **JDBC** module, so the boundary must be emphasized right from the start: **`JdbcRowSet` is not a mechanism for carrying data away to process after disconnecting**. It can be a convenient choice for Java applications using `DataSource`, `PreparedStatement`, `ResultSet`, CRUD, and standard APIs when direct, short-lived interaction with the DB is needed. For data that must be processed after closing the connection, look at `CachedRowSet` or convert results into DTOs/records.

Objectives: understand `JdbcRowSet` architecture and lifecycle, create instances with `RowSetProvider`, pass parameterized SQL, read and move the cursor, handle updates depending on driver capability, listen to events, manage transactions/resources, and choose an appropriate alternative when a truly offline model is needed.

## 1. What Is `JdbcRowSet`?

`JdbcRowSet` is an interface in package `javax.sql.rowset` extending `javax.sql.RowSet`. Because `RowSet` extends `ResultSet`, applications can use familiar operations such as `next()`, `getString()`, `getLong()`, `updateString()`, or `close()`, while also having configuration properties and the `RowSetListener` mechanism.

A typical `JdbcRowSet` operates in the following sequence:

```text
Java application
      |
      |  setUrl / setDataSourceName, setCommand, setXxx
      v
  JdbcRowSet --execute()--> JDBC driver ---> Database
      |                         ^
      |  next(), getXxx()       |
      |  updateRow() if supported|
      +-------------------------+
      |
      +-- close() --> releases cursor, statement, and connection
```

Distinguishing characteristics:

- **Connected:** `JdbcRowSet` uses an active DB connection while working with data. Do not expect to continue calling `next()` or `updateRow()` after `close()`.
- **Property-based RowSet:** you can set the URL or `DataSource` name, SQL command, type, and concurrency before execution.
- **Can emit events:** observers register a `RowSetListener` to be notified when the result set changes, a row changes, or the cursor moves through RowSet operations.
- **Not automatically a distributed transaction, ORM, or cache:** update behavior, transactions, and long-lived readability still depend on the driver and DB.

`JdbcRowSet` fits scopes with clear resource ownership, such as an operation in a desktop client or a short data-processing step. It must **not** be shared as a singleton across multiple requests or threads.

## 2. How Do Connected and Disconnected RowSets Differ?

| Property | `JdbcRowSet` | `CachedRowSet` |
| --- | --- | --- |
| Model type | **Connected** | **Disconnected** after data is loaded |
| Data | Reads/operates on a DB-attached cursor | Holds a copy of the results in memory |
| Connection while traversing | Needs an active connection/cursor | Usually does not need an open connection to traverse loaded data |
| Close connection then keep reading | Not part of connected contract | Possible within the limits of cached data |
| Direct updates | Can use `updateRow()` if the cursor is actually updatable | Typically edits the copy then uses `acceptChanges()` to sync when possible |
| Conflict control | Handled by DB/driver and current transaction | Requires synchronization and conflict detection when writing back to DB |
| Cost | Holds connection resources during its active lifecycle | Uses memory for data storage plus sync overhead |
| Best suited for | Short-lived work with a connected DB | Passing/displaying a small dataset after disconnecting |

Visual model:

```mermaid
flowchart LR
    A[Application] --> J[JdbcRowSet]
    J <-->|Holds connection / cursor| DB[(Database)]
    DB -->|Loads data| C[CachedRowSet]
    C -->|Traverses copy offline| A
    C -.->|acceptChanges when reconnected| DB
```

`CachedRowSet` does not automatically guarantee conflict-free updates for every copy either. If synchronization is needed, you must account for source rows having been modified/deleted and the implementation's handling of `SyncProviderException`. Conversely, `JdbcRowSet` has no `acceptChanges()` phase to sync a copy like `CachedRowSet`: it interacts with the DB through its existing connection.

## 3. Core APIs

| Group | API | Role |
| --- | --- | --- |
| Creation | `RowSetProvider.newFactory()`, `RowSetFactory.createJdbcRowSet()` | Creates an appropriate implementation without referencing vendor classes directly |
| Connection | `setUrl(url)`, `setUsername(user)`, `setPassword(password)` | Configures connection via JDBC URL |
| Connection via JNDI | `setDataSourceName(jndiName)` | Looks up a named `DataSource` in an environment with JNDI and provider support |
| Querying | `setCommand(sql)`, `setString(index, value)`, `setLong(index, value)`, `execute()` | Sets SQL, binds values, runs command |
| Traversal | `next()`, `previous()`, `absolute(n)`, `getXxx(...)` | Reads values according to cursor position and actual type capabilities |
| Updating (if supported) | `updateString(...)`, `updateRow()` | Modifies current row values and requests writing back to DB |
| Cursor config | `setType(type)`, `setConcurrency(concurrency)` | Requests result set type and updatability |
| Events | `addRowSetListener(listener)`, `removeRowSetListener(listener)` | Subscribes/unsubscribes to RowSet events |
| Transactions | `setAutoCommit(...)`, `commit()`, `rollback()` | Controls transaction of underlying connection as supported by implementation |
| Cleanup | `close()` | Closes resources managed by the RowSet |

**Version note:** `javax.sql.rowset` is a standard package supplied by the `java.sql.rowset` module on Java 9+. The `javax` package prefix **does not mean** you need a Java EE framework dependency. For projects using the Java module system, you may need to declare `requires java.sql.rowset;` alongside `requires java.sql;`. The database JDBC driver must still be declared separately and available at runtime.

These methods are the API; **actual capabilities** for cursors (scrollable, updatable), transaction management, and JNDI depend on the driver and RowSet provider. In production applications, verify and test in the target environment.

## 4. Creating `JdbcRowSet` with `RowSetFactory`

Avoid directly instantiating an internal JDK/vendor class like `JdbcRowSetImpl`. The standard approach is to use `RowSetProvider`:

```java
import javax.sql.rowset.JdbcRowSet;
import javax.sql.rowset.RowSetFactory;
import javax.sql.rowset.RowSetProvider;
import java.sql.SQLException;

public final class RowSetCreator {
    private RowSetCreator() {}

    public static JdbcRowSet create(
            String jdbcUrl, String user, String password)
            throws SQLException {
        RowSetFactory factory = RowSetProvider.newFactory();
        JdbcRowSet rowSet = factory.createJdbcRowSet();

        rowSet.setUrl(jdbcUrl);
        rowSet.setUsername(user);
        rowSet.setPassword(password);
        return rowSet; // Caller MUST close().
    }
}
```

`setUrl()` only accepts the connection string; it does not install the JDBC driver automatically. PostgreSQL example:

```text
jdbc:postgresql://localhost:5432/shop
```

The PostgreSQL JDBC driver must be on the classpath/module path according to the project setup. Credentials must come from an appropriate secret configuration source—**never embed password literals in source code or logs**.

In the snippet above, the helper returns an open `JdbcRowSet` for the caller to finish configuring and use. Because the object holds connection details and after `execute()` will hold JDBC resources, always define clearly **who owns and closes** it. In most service APIs, the easiest pattern to control is creating, using, and closing `JdbcRowSet` **within the same method** rather than passing it across multiple layers.

## 5. Example: Reading Data with a Parameterized SQL Command

Suppose we have this table:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255),
    status VARCHAR(20) NOT NULL
);
```

The application wants to fetch customers with a specific status, read them sequentially, and map the data into records. Use `setCommand()` to set the SQL and `setString(1, status)` to bind the parameter for the `?` placeholder.

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.rowset.JdbcRowSet;
import javax.sql.rowset.RowSetProvider;

public final class CustomerRowSetReader {
    private CustomerRowSetReader() {}

    public record Customer(long id, String fullName, String email) {}

    public static List<Customer> findByStatus(
            String url, String user, String password, String status)
            throws SQLException {

        List<Customer> customers = new ArrayList<>();

        try (JdbcRowSet rowSet =
                     RowSetProvider.newFactory().createJdbcRowSet()) {
            rowSet.setUrl(url);
            rowSet.setUsername(user);
            rowSet.setPassword(password);

            rowSet.setType(ResultSet.TYPE_FORWARD_ONLY);
            rowSet.setConcurrency(ResultSet.CONCUR_READ_ONLY);
            rowSet.setCommand("""
                    SELECT id, full_name, email
                    FROM customers
                    WHERE status = ?
                    ORDER BY id
                    """);
            rowSet.setString(1, status);
            rowSet.execute();

            while (rowSet.next()) {
                customers.add(new Customer(
                        rowSet.getLong("id"),
                        rowSet.getString("full_name"),
                        rowSet.getString("email")));
            }
        }
        return customers;
    }
}
```

**Key points to note:**

1. `RowSetProvider.newFactory().createJdbcRowSet()` creates the RowSet using the standard provider mechanism; the program does not depend directly on a specific implementation class.
2. `setCommand(sql)` enables the implementation to prepare the query. `setString(1, status)` binds the parameter value instead of concatenating SQL strings, preventing special-character bugs and SQL injection.
3. `execute()` runs the command, then `next()/getXxx()` reads from the result. Do not call `next()` or `getString()` before the RowSet has a valid result.
4. `try-with-resources` closes the RowSet even when querying/reading fails, releasing the cursor, statement, and connection owned by the RowSet.
5. After `close()`, the `Customer` list consists of plain Java records and can be used independently; **`JdbcRowSet` itself must not be used further**.

This snippet uses Java 17+ (records and text blocks). On older Java versions, replace the record with a class and the text block with a string. For very large record counts, returning an entire `List` can cause memory pressure; in those cases, stream within an open connection scope or paginate with a checkpoint.

Because `email` is a nullable column, `getString("email")` can return `null`. A missing row is different from a row where `email IS NULL`; code consuming the record must preserve the data contract.

## 6. Using `DataSource` and Connecting via JNDI

In container/JNDI applications, you can configure a `DataSource` name via `setDataSourceName(...)` **if the RowSet provider supports that mechanism**:

```java
try (JdbcRowSet rowSet =
             RowSetProvider.newFactory().createJdbcRowSet()) {

    // JNDI name configured in the runtime environment.
    rowSet.setDataSourceName("java:comp/env/jdbc/ShopDB");
    rowSet.setCommand("SELECT id, full_name FROM customers WHERE id = ?");
    rowSet.setLong(1, 101L);
    rowSet.execute();

    if (rowSet.next()) {
        System.out.println(rowSet.getString("full_name"));
    }
}
```

This snippet assumes `JdbcRowSet` and `RowSetProvider` imports as in the previous example, plus a JNDI environment containing the exact name. `java:comp/env/jdbc/ShopDB` is only an example and **does not exist automatically** in a standalone Java SE JVM. For a single RowSet, typically choose **either** `setUrl()` **or** `setDataSourceName()` as the connection-source mechanism rather than mixing them arbitrarily.

**Important distinction:** standard `JdbcRowSet` has no universal `setDataSource(DataSource instance)` method that directly accepts a `DataSource` object already held by the application. `setDataSourceName()` is a name for the RowSet to look up via JNDI, not a Java variable name.

If a service already uses a dependency-injected `DataSource` directly and has no JNDI, the simplest option is usually standard JDBC:

```java
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement(
             "SELECT full_name FROM customers WHERE id = ?")) {
    ps.setLong(1, 101L);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString("full_name"));
        }
    }
}
```

Here add the corresponding imports for `java.sql.Connection`, `PreparedStatement`, `ResultSet`, and `javax.sql.DataSource`. Do not force a `Connection` from a service-owned transaction into `JdbcRowSet` through vendor-specific APIs when the goal is simply to run an SQL statement on that connection. Regardless of the API chosen, maintain clear single ownership for the connection and transaction.

## 7. Moving the Cursor: Do Not Assume Every `JdbcRowSet` Is Scrollable

Because it inherits from `ResultSet`, `JdbcRowSet` has methods such as `next()`, `previous()`, `first()`, `last()`, and `absolute(int row)`. However, **method availability and actual runtime support are not identical**.

| Cursor Type | Expected Behavior | Limitations |
| --- | --- | --- |
| `TYPE_FORWARD_ONLY` | Uses `next()` in query order | Do not expect `previous()/absolute()/beforeFirst()` to work |
| `TYPE_SCROLL_INSENSITIVE` | Can move back and forth across rows | Does not promise visibility of concurrent changes from other transactions |
| `TYPE_SCROLL_SENSITIVE` | Scrollable and more sensitive to data changes | Level of support/change visibility depends on driver/DB |

If a feature truly requires `absolute()/previous()`, check beforehand:

```java
if (!con.getMetaData().supportsResultSetType(
        ResultSet.TYPE_SCROLL_INSENSITIVE)) {
    // Choose a fallback such as SQL pagination.
}
```

This snippet illustrates checking metadata on an existing `Connection`. With a `JdbcRowSet` configured via URL, the application usually does not manage the internal `Connection` through the same API; check driver capabilities at application startup using a `DataSource` or dedicated verification connection.

To navigate a `JdbcRowSet`, request the type before `execute()` and then verify:

```java
rowSet.setType(ResultSet.TYPE_SCROLL_INSENSITIVE);
rowSet.setConcurrency(ResultSet.CONCUR_READ_ONLY);
rowSet.setCommand("SELECT id, full_name FROM customers ORDER BY id");
rowSet.execute();

if (rowSet.getType() != ResultSet.TYPE_FORWARD_ONLY) {
    if (rowSet.last()) {
        System.out.println("Last row: " + rowSet.getLong("id"));
    }
    rowSet.beforeFirst();
}
while (rowSet.next()) {
    // Iterate through all rows.
}
```

These statements are **an illustrative fragment** to place inside a method owning an already-configured RowSet that is closed after use. Being able to call `getType()` does not guarantee the driver accepts every type: it may throw `SQLException` or downgrade the request. When scrolling is required, verify `rowSet.getType()` matches the exact type needed and build an explicit fallback; do not merely check that it differs from `TYPE_FORWARD_ONLY`.

`absolute(10)` means **the 10th row of the result set**, not the record with `id=10`. When pagination is needed for a web UI, prefer SQL queries with a stable `ORDER BY` and `LIMIT/OFFSET` or keyset pagination rather than requesting a scrollable RowSet and holding a cursor open for a long time.

## 8. Modifying Data via `JdbcRowSet`

A `JdbcRowSet` can request `ResultSet.CONCUR_UPDATABLE` and, with a suitable query, use:

- `updateString()/updateInt()/updateNull()` to set new values on the current row.
- `updateRow()` to request saving the current row's changes back to the DB.
- `deleteRow()` to delete the current row, if allowed by the driver/DB.
- `moveToInsertRow()`, `updateXxx()`, and `insertRow()` to insert a row, if supported.

**Do not assume every `JdbcRowSet` is updatable.** Typical requirements include: the driver supports `CONCUR_UPDATABLE` with the chosen result set type, the `SELECT` allows identifying the source row, the table has an appropriate key, the account has write permissions, and the transaction remains valid. `JOIN`, `DISTINCT`, aggregates, or projections missing a key can make the result read-only.

### Example: Updating Display Name

Assume the `customers` table has an added nullable `display_name` column:

```sql
ALTER TABLE customers ADD COLUMN display_name VARCHAR(120);
```

An update task through a cursor:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import javax.sql.rowset.JdbcRowSet;
import javax.sql.rowset.RowSetProvider;

public final class CustomerRowSetUpdater {
    private CustomerRowSetUpdater() {}

    public static boolean rename(
            String url, String user, String password,
            long id, String displayName) throws SQLException {

        try (JdbcRowSet rowSet =
                     RowSetProvider.newFactory().createJdbcRowSet()) {
            rowSet.setUrl(url);
            rowSet.setUsername(user);
            rowSet.setPassword(password);
            rowSet.setType(ResultSet.TYPE_SCROLL_INSENSITIVE);
            rowSet.setConcurrency(ResultSet.CONCUR_UPDATABLE);
            rowSet.setCommand(
                    "SELECT id, display_name FROM customers WHERE id = ?");
            rowSet.setLong(1, id);
            rowSet.execute();

            if (rowSet.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
                throw new SQLFeatureNotSupportedException(
                        "Query does not support updatable ResultSet");
            }
            if (!rowSet.next()) {
                return false;
            }

            if (displayName == null) {
                rowSet.updateNull("display_name");
            } else {
                rowSet.updateString("display_name", displayName);
            }
            rowSet.updateRow();
            return true;
        }
    }
}
```

The example uses standard APIs, but behavior is **DB/driver/provider-dependent**: even when `getConcurrency()` returns `CONCUR_UPDATABLE`, a specific query may not be updatable or may throw `SQLException` on `updateRow()`. If the driver does not support the scrollable + updatable combination, try another cursor type accepted by metadata or switch to `PreparedStatement UPDATE`.

Under default auto-commit mode, updating a single row may complete immediately according to the driver's transaction semantics; do **not** treat this example as a multi-step atomic transaction. For requirements like "update customer + insert audit log in the same commit", use an explicit transaction and preferably use `Connection`/`PreparedStatement` directly under a service's control.

### A More Portable CRUD Alternative

```java
String sql = "UPDATE customers SET display_name = ? WHERE id = ?";
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement(sql)) {
    if (displayName == null) {
        ps.setNull(1, java.sql.Types.VARCHAR);
    } else {
        ps.setString(1, displayName);
    }
    ps.setLong(2, id);
    boolean updated = ps.executeUpdate() == 1;
}
```

The code above is an example inside a method that has `DataSource dataSource` and imports for `Connection` and `PreparedStatement`. It offers much better control over `WHERE` conditions, version locking to prevent lost updates, and SQL parameters than cursor updates. The fact that `JdbcRowSet` supports updates does not make `PreparedStatement` obsolete.

## 9. `RowSetListener`: Observing Operations on RowSet

`RowSet` can fire notifications for events generated by the RowSet itself. The `javax.sql.RowSetListener` interface defines three callbacks:

| Callback | When It Can Fire | Application |
| --- | --- | --- |
| `cursorMoved(RowSetEvent event)` | Cursor is moved via a RowSet operation | Updating row-selection state in UI |
| `rowChanged(RowSetEvent event)` | A row in the RowSet is inserted, updated, or deleted via RowSet operations | Refreshing row details / UI controls |
| `rowSetChanged(RowSetEvent event)` | The contents of the RowSet result set change as a whole | Updating status / reloading display |

Example:

```java
import javax.sql.RowSetEvent;
import javax.sql.RowSetListener;
import javax.sql.rowset.JdbcRowSet;

RowSetListener listener = new RowSetListener() {
    @Override
    public void cursorMoved(RowSetEvent event) {
        System.out.println("Cursor moved");
    }

    @Override
    public void rowChanged(RowSetEvent event) {
        System.out.println("Row changed via RowSet");
    }

    @Override
    public void rowSetChanged(RowSetEvent event) {
        System.out.println("RowSet result set changed");
    }
};

rowSet.addRowSetListener(listener);
// rowSet.execute(); rowSet.next(); rowSet.updateRow() ... when valid.
rowSet.removeRowSetListener(listener);
```

This snippet is an **illustrative fragment** meant to be placed in a method owning a `JdbcRowSet rowSet`. In real applications, register the listener before the operations to observe, unregister when no longer needed, and close the RowSet.

**Do not misunderstand these events:** they are tied to **RowSet operations in your application**, not change-data-capture (CDC) or DB notifications whenever another user edits a row. Listeners do not replace audit logs or real-time synchronization across processes. Callbacks should stay lightweight and avoid long HTTP/I/O calls or mutating the cursor inside the callback, which can cause complex re-entrancy issues.

## 10. Transactions with `JdbcRowSet`: Manage Carefully

`JdbcRowSet` exposes transaction methods such as `setAutoCommit(boolean)`, `getAutoCommit()`, `commit()`, and `rollback()`. They apply to the transaction of **the connection that `JdbcRowSet` is using**. However, connection creation/lifecycle in a RowSet provider is not identical to an application calling `DataSource.getConnection()` directly.

When using them, you must:

1. Determine when the RowSet actually establishes its connection (typically after `execute()`) and whether the implementation allows toggling `autoCommit` at the needed moment.
2. If multiple operations require the same transaction, ensure all operations to commit together **actually share the same connection and transaction**; two `JdbcRowSet` instances configured with the same URL **do not automatically share a transaction**.
3. If an SQL operation fails, attempt rollback; preserve the primary `SQLException` and attach rollback/close failures via `addSuppressed()` as needed.
4. Do not blindly call `setAutoCommit(true)` after a failed rollback: switching back to auto-commit can commit incomplete data on some JDBC connections.
5. If `commit()` times out or loses connection, the commit status may be **unknown**; verify using business keys/idempotency before retrying.

A **conceptual template** (not a recipe guaranteed to run on every RowSet provider):

```java
// RowSet is configured/executed and its internal connection is active.
boolean previous = rowSet.getAutoCommit();
Throwable primary = null;
boolean started = false;
boolean ended = false;

try {
    rowSet.setAutoCommit(false);
    started = true;
    // Perform modifications supported by the provider within the transaction.
    rowSet.updateString("display_name", "New name");
    rowSet.updateRow();
    rowSet.commit();
    ended = true;
} catch (SQLException | RuntimeException | Error failure) {
    primary = failure;
    if (started) {
        try {
            rowSet.rollback();
            ended = true;
        } catch (SQLException | RuntimeException | Error rollbackFailure) {
            if (rollbackFailure != failure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
    }
    throw failure;
} finally {
    if (started && ended) {
        try {
            rowSet.setAutoCommit(previous);
        } catch (SQLException | RuntimeException | Error restoreFailure) {
            if (primary != null) {
                if (restoreFailure != primary) {
                    primary.addSuppressed(restoreFailure);
                }
            } else {
                throw restoreFailure;
            }
        }
    }
}
```

To run this template, the caller must ensure the RowSet is positioned on a **valid current row**, has `CONCUR_UPDATABLE`, and provider-specific exceptions are properly handled. Some providers only allow transaction methods once the connection is open and eligible. Therefore, when business logic depends tightly on multi-statement transactions, **prefer `Connection` + `PreparedStatement` directly**: it makes transaction boundaries explicit, simplifies combining multiple SQL statements on one connection, and integrates cleanly with connection pools.

The template above preserves the primary error even if rollback or state restoration fails, though it cannot guarantee recovery if the JVM crashes or the connection breaks. Production projects should have tested transaction helpers, and every `JdbcRowSet` must still be closed in an outer `try-with-resources`.

## 11. Resource Lifecycle and Error Management

A connected `JdbcRowSet` continuously holds resources:

- A DB connection or a logical connection leased from a pool.
- A statement/cursor and potentially driver-buffered data.
- Session, lock, or transaction resources while the application holds the cursor/write state.

Therefore:

```java
try (JdbcRowSet rowSet =
             RowSetProvider.newFactory().createJdbcRowSet()) {
    rowSet.setUrl(url);
    rowSet.setCommand("SELECT id FROM customers");
    rowSet.execute();

    while (rowSet.next()) {
        // Read while resources remain open.
    }
} // close() runs even if SQLException or RuntimeException occurs.
```

This example needs credentials added if the DB requires them. `try-with-resources` automatically attaches `close()` failures as **suppressed** exceptions when an earlier exception was thrown, preserving the primary error. Do not store `JdbcRowSet` in a singleton field or return an already-closed RowSet out of a method.

### Common Errors

| Failure Point | Symptom | Handling |
| --- | --- | --- |
| `RowSetProvider.newFactory()` | Cannot initialize provider, missing configuration | Check runtime/modules/provider; preserve cause |
| `execute()` | Missing driver, bad URL/credentials, invalid SQL, connection error | Inspect `SQLException`, SQLState, and vendor code; close RowSet |
| `setXxx(index, value)` | Wrong parameter position or type mismatch | Verify `?` placeholders and schema; never concatenate SQL manually |
| `next()/getXxx()` | Connection/cursor already closed or invalid cursor state | Use inside `try-with-resources`, check `next()` |
| `previous()/absolute()` | Forward-only cursor | Check actual type, fall back to pagination |
| `updateRow()` | Read-only ResultSet, non-updatable query, permissions/constraints | Check concurrency and use SQL `UPDATE` if needed |
| `commit()/rollback()` | Invalid transaction, broken connection | Do not retry blindly; preserve primary exception, verify DB state |
| `close()` | Cleanup error | With try-with-resources, close error is suppressed if a prior error occurred |

`SQLFeatureNotSupportedException` or a general `SQLException` may be used by the driver/provider to report unsupported capabilities. Do not convert every error into a default value such as an empty list: **no rows** and **failed to read due to error** are completely different situations.

## 12. Interaction with Connection Pools and Concurrency

With a standard `DataSource`, each `getConnection()` call leases a pool-managed connection. With `JdbcRowSet`:

- When configured via **JDBC URL**, the implementation may open a connection itself using that URL; it does not by default use the `DataSource` pool configured by your service.
- With `setDataSourceName()`, the provider can look up JNDI and obtain a connection per environment configuration. You must verify provider support and ensure connections return to the pool when the RowSet closes.
- Do not rely on two RowSets sharing the same `DataSourceName` to share a transaction; they are normally two independent logical connections.
- Do not share **the same `JdbcRowSet`** across multiple requests/threads calling `next()` or `updateRow()`. The cursor and row position are mutable state; each operation should have its own RowSet or intentional synchronization under a verified contract.
- If a RowSet executes a long query, its internal connection may occupy a pool slot for its entire lifetime; enforce lifetime limits, query timeouts, and data size limits.

A pure backend service that already has an injected `DataSource` usually finds managing `Connection` with `try-with-resources` and using `PreparedStatement` directly **easier to control**. `JdbcRowSet` fits when bean properties, the listener mechanism, or the RowSet interface provide genuine value.

## 13. Performance and Choosing an Approach

`JdbcRowSet` does not automatically make queries faster than standard JDBC. The determining factors remain the SQL statement, indexes, execution plan, round-trips, fetch size, result volume, and connection hold time.

| Requirement | Usually Suitable Solution | Why |
| --- | --- | --- |
| Read row-by-row in a short operation, need RowSet events | `JdbcRowSet` | Direct traversal and listeners |
| DAO/service already has `DataSource`, multi-statement transaction | `Connection` + `PreparedStatement` | Explicit control of connection and transaction |
| Use data after connection closes | `CachedRowSet` or DTO/record | Does not keep DB cursor open |
| Simple UI editing on a supported driver | Updatable `JdbcRowSet` | Must test concurrency and query compatibility |
| Update one row by primary key | `PreparedStatement UPDATE ... WHERE id = ?` | Portable, easy to check row count / optimistic locking |
| High-volume processing in chunks | JDBC batch/streaming or pagination | `JdbcRowSet` does not replace `addBatch()/executeBatch()` |
| Share data across processes/network | DTO/JSON or event contract | Do not serialize a connected cursor to pass as data |

**Note on `fetchSize`:** `rowSet.setFetchSize(n)` only gives a hint to the driver; it does not guarantee data is streamed in exact chunks of n rows or uses n rows of memory. Some drivers require specific `autoCommit`/cursor settings to actually stream. When processing very many rows, do not keep the RowSet open across slow external calls (HTTP, sending emails, waiting on user input).

If the application needs to update many rows, use SQL DML and `PreparedStatement.addBatch()/executeBatch()` or `executeLargeBatch()` on an explicitly managed connection. `JdbcRowSet` targets a result-set interface, **not a batch command manager**.

## 14. Anti-Patterns to Avoid

| Anti-Pattern | Problem | Alternative |
| --- | --- | --- |
| Calling `JdbcRowSet` an "offline RowSet" | It maintains a connection during use | Use `CachedRowSet` or DTO if disconnection is needed |
| Returning `JdbcRowSet` out of a closed `try-with-resources` | Caller receives an invalid cursor | Return a list/record or give caller explicit close ownership |
| Using a singleton `JdbcRowSet` across requests | Mutable cursor and connection contention | Create short-lived instances per operation |
| Concatenating user input into `setCommand()` SQL | SQL injection and escaping bugs | Bind parameters via `setXxx(index, value)` |
| Skipping `execute()` before `next()` | No valid result set yet | Configure, bind, execute, then read |
| Assuming always scrollable/updatable | Driver may downgrade or reject | Inspect type/concurrency, provide fallback |
| Calling `updateString()` and forgetting `updateRow()` | Value may remain only in current row buffer | Call updateRow per contract and verify in DB |
| Treating `RowSetListener` events as CDC | External DB changes do not trigger RowSet events | Use DB notifications/CDC if needed |
| Using direct URL and assuming it uses the pool | Bypasses managed connection source | JNDI if suitable, or JDBC with injected DataSource |
| Forgetting `close()` thinking RowSet caches everything | Connection/cursor leak | `try-with-resources` |
| Using this RowSet's `commit()` for SQL on another connection | Transactions are not shared automatically | Manage a single connection/transaction in service |
| Catching `SQLException` and returning an empty list | Hides query errors as "no rows" | Throw or wrap error with cause and diagnostics |

## 15. Integration Testing Matrix

Tests must run against the **actual JDK + JDBC driver + RowSet provider + DB** matching production. Mocked tests only verify control flow and do not prove the driver supports scrolling, updates, or transactions.

| Test Case | Outcome to Verify |
| --- | --- |
| Create RowSet via `RowSetProvider` | Provider is found, RowSet opens connection |
| `setCommand()` and `setString()` | Parameters bind properly; special characters do not break SQL |
| Query returns 0 rows | `next() == false`, not treated as an error |
| Query with `NULL` column | Reference getters return `null`, or primitives work properly with `wasNull()` |
| `TYPE_FORWARD_ONLY` | Traverses via `next()`, does not rely on scrolling |
| Request `TYPE_SCROLL_INSENSITIVE` | Actual type/`previous()/absolute()` behave as supported |
| `CONCUR_READ_ONLY` | Does not succeed with `updateRow()` as if updatable |
| `CONCUR_UPDATABLE` with eligible SELECT | `updateRow()` modifies target row, verify by re-reading DB |
| SELECT with JOIN or aggregate | Do not assume updatable; fall back to `PreparedStatement UPDATE` |
| Register `RowSetListener` | Expected events received when RowSet operations occur |
| Close RowSet | Resources released, cursor not used afterward |
| Syntax error in query | `SQLException` preserved, connection/RowSet closed |
| DB disconnects mid-read | Error detected, unreadable data not treated as empty list |
| Transaction update + rollback | Data restored according to supported DB/provider semantics |
| `DataSourceName` via JNDI | Lookup succeeds in configured environment; connection returns to pool on close |
| Concurrent requests | Each request has its own RowSet, no cursor-position corruption |

Also monitor active connection counts in the pool under error/timeout scenarios. If active connections climb steadily after every query, some code path may be failing to close the RowSet. For updates, verify row counts/values after commit; do not rely solely on `rowChanged()` events as proof of persistence.

### Tips for Testing "Connected" Behavior

1. Create a `JdbcRowSet` from a test DB source and query a row.
2. While the RowSet is open, perform `next()/getXxx()` reads to confirm the cursor works.
3. Close the RowSet; invoke another cursor operation and verify the implementation **does not allow continued processing as if an offline copy existed**.
4. Contrast with `CachedRowSet`: populate data into the cache, disconnect, then traverse the loaded copy.
5. Verify the application does not hold DB resources open merely waiting for user interaction with a copy.

Do not intentionally leak connections or cut network access on a production DB just for testing. Set up an isolated test environment with timeouts and connection-monitoring tools.

## 16. Practice Exercises

**Exercise 1 — Parameterized reading.** Using the `customers` table, create a `JdbcRowSet` with `RowSetProvider`, set `SELECT ... WHERE status = ?`, bind status via `setString`, and iterate rows with `next()`. Return `List<Customer>` after closing the RowSet.

**Exercise 2 — Choosing the right model.** A desktop application wants to download data, go offline for an hour, and let the user inspect the data. Explain why `JdbcRowSet` is unsuitable and propose `CachedRowSet` or DTOs.

**Exercise 3 — Scroll and fallback.** Request `TYPE_SCROLL_INSENSITIVE`, test `absolute(10)` and `beforeFirst()`. If the driver only supports forward-only, design SQL keyset/offset pagination by `id`.

**Exercise 4 — Updating.** Update `display_name` for a customer using `JdbcRowSet CONCUR_UPDATABLE` if supported by the driver. Then write a `PreparedStatement UPDATE` version and compare transaction and row-count control.

**Exercise 5 — Listener.** Attach a `RowSetListener` to count `cursorMoved` events when calling `next()`. Explain why this event does not fire just because a **different** DB connection updates the table.

**Exercise 6 — Connection pool.** A backend already has a `DataSource` injected via DI; an author wants to use `JdbcRowSet.setUrl()` for every query. Analyze pros and cons for pooling and transactions. When is `setDataSourceName()` usable? When is direct `Connection`/`PreparedStatement` better?

## 17. Checklist Before Choosing `JdbcRowSet`

- [ ] Understood that `JdbcRowSet` is a **connected RowSet**, not an offline data copy?
- [ ] Is there an actual need for RowSet properties, listeners, or the extended ResultSet interface?
- [ ] Created via `RowSetProvider.newFactory().createJdbcRowSet()` instead of depending on internal implementations?
- [ ] Explicitly chose URL/credentials or JNDI DataSource name, without putting passwords in source/logs?
- [ ] SQL uses `setCommand()` and external values are bound via `setXxx()`?
- [ ] Reads are called only after `execute()`, checking `next()` before reading columns?
- [ ] If scroll/updatable is required, verified `getType()/getConcurrency()` and tested on the real driver?
- [ ] Not confusing `RowSetListener` with monitoring external data changes outside the RowSet?
- [ ] Clear transaction/connection boundaries; not expecting two RowSets to share a transaction automatically?
- [ ] `JdbcRowSet` closed via `try-with-resources`, never shared across threads/requests?
- [ ] For offline needs, chose `CachedRowSet`/DTO and handled synchronization/conflicts if needed?
- [ ] Standard JDBC fallback ready when provider, JNDI, or advanced cursor features are unsupported?

`JdbcRowSet` is a way to **work with `ResultSet` using a property- and event-driven model while keeping a connection**. Learning it in the RowSet chapter clarifies the boundary between connected and disconnected: when direct operations within a short connection lifecycle are needed, `JdbcRowSet` can be useful; when data must be processed after disconnecting, `CachedRowSet` or DTOs are the right direction. Either way, parameterized SQL, connection/transaction management, and proper resource closing remain the foundation of JDBC.
