# Relationship Between `Connection`, `Statement`, and `ResultSet` in JDBC

## 1. The Big Picture

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases through a JDBC driver. When a program needs to retrieve a customer list, update stock quantities, or save an order, three interfaces appear frequently:

- **`Connection`**: represents a JDBC session/connection to a data source. It creates statements and manages transaction settings.
- **`Statement`**: represents the execution of an SQL statement on a `Connection`. Variants include `PreparedStatement` and `CallableStatement`.
- **`ResultSet`**: represents the tabular result set returned by a query execution. It lets you move a cursor and read columns of the current row.

They have a clear creation and usage relationship:

```mermaid
flowchart TD
    APP[Java application / DAO] --> DS[DataSource]
    DS -->|getConnection| C[Connection]
    C -->|prepareStatement / createStatement| S[Statement / PreparedStatement]
    S -->|executeQuery| R[ResultSet]
    R -->|next and getXxx| O[Java objects]
    S -->|executeUpdate| N[Affected row count]
    C -->|commit / rollback| TX[Transaction]
```

**One connection can create multiple statements, and each statement can be executed multiple times.** However, the returned `ResultSet` objects remain tied to the resources of the statement and connection that created them. Do not treat them as independent Java lists.

In this lesson, the goal is to understand **who creates whom, who owns which operations, when data remains readable, and when resources must be closed**. Examples use plain JDBC without depending on Spring or ORM libraries.

## 2. `Connection`: Connection and Transaction Context

`Connection` belongs to `java.sql`. Typically, applications obtain this object from `javax.sql.DataSource`:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public void inspectConnection(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        System.out.println("Auto-commit: " + connection.getAutoCommit());
        System.out.println("Isolation: " + connection.getTransactionIsolation());
        System.out.println("Read-only hint: " + connection.isReadOnly());
    } // Automatically closes or returns connection to pool, depending on DataSource.
}
```

`DataSource` is the standard way to obtain connections in applications. For small examples, `DriverManager.getConnection(url, user, password)` also returns a `Connection`. How the driver manages sockets, network protocols, or actual connections depends on the implementation; `Connection` is the interface Java code works with.

Typical responsibilities of `Connection`:

| API | Role |
| --- | --- |
| `createStatement()` | Creates a `Statement` for static SQL |
| `prepareStatement(sql)` | Creates a `PreparedStatement` with an SQL string and parameters |
| `prepareCall(sql)` | Creates a `CallableStatement` for calling procedures or functions as supported by the driver |
| `getAutoCommit()` / `setAutoCommit(boolean)` | Reads/changes auto-commit mode |
| `commit()` / `rollback()` | Ends or aborts a transaction when auto-commit is disabled |
| `getTransactionIsolation()` / `setTransactionIsolation(level)` | Reads/sets the transaction isolation level |
| `getMetaData()` | Retrieves `DatabaseMetaData` to inspect database/driver capabilities |
| `close()` | Releases connection resources per the JDBC/DataSource contract |

**Without a valid `Connection`, you cannot continue using statements and result sets that depend on it.** When using a connection pool, `connection.close()` normally returns the logical connection to the pool instead of closing the physical socket. The caller must still close the `Connection` on time; do not keep a reference to use after returning it to the pool.

### Connection and Transaction Scope

According to JDBC, a new connection usually starts with **auto-commit** enabled by default; you can check with `getAutoCommit()`. When auto-commit is enabled, each SQL statement is committed upon completion per JDBC and driver rules (for statements returning results, completion may be tied to processing/closing the result). Therefore, do not assume a sequence of SQL statements executed on the same connection forms an atomic transaction.

To make changes succeed or fail together, manage the transaction explicitly:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // PreparedStatements using this same connection.
        // Execute related INSERT/UPDATE statements.
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
```

This is a template illustrating transaction boundaries, without specific SQL. Changing `autoCommit`, isolation, or closing the connection in a system with a transaction manager must follow the application's transaction management layer. `commit()/rollback()` are used when auto-commit is off on a transaction-capable data source. Do not split a business transaction across multiple independent connections and expect every command to commit/rollback together.

## 3. `Statement`: Where SQL Is Executed

`Statement` is created **from `Connection`**, not from `ResultSet`. It carries the SQL execution context: query timeout, row limit, fetch size, requested `ResultSet` type, and other settings supported by the driver.

### Three Related Interfaces

| Interface | Created from `Connection` | When to Use |
| --- | --- | --- |
| `Statement` | `createStatement()` | Fixed SQL containing no varying input data |
| `PreparedStatement` | `prepareStatement(sql)` | SQL with `?` placeholders to bind data; default choice for parameterized business queries |
| `CallableStatement` | `prepareCall(sql)` | Calling stored procedures/functions when supported by the DBMS and driver |

`PreparedStatement` **extends `Statement`**, and `CallableStatement` **extends `PreparedStatement`**. Thus, the specialized interfaces retain general `Statement` capabilities while adding parameter passing operations.

Examples of two ways to execute a query:

```java
// Fixed SQL, no parameters needed:
try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(
             "SELECT id, full_name FROM app_user")) {
    while (rs.next()) {
        System.out.println(rs.getLong("id")
                + ": " + rs.getString("full_name"));
    }
}

// Parameterized SQL with safely bound parameters:
String sql = "SELECT id, full_name FROM app_user WHERE id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, 42L);
    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString("full_name"));
        }
    }
}
```

The snippets assume `connection` is already open and valid. User-supplied input **must not be concatenated directly into SQL**, such as `"... WHERE id = " + userInput`. Using `?` placeholders and `setXxx(index, value)` separates values from SQL structure and reduces SQL injection risk. JDBC parameter indices start at **1**.

### Choosing an Execution Method

| Method | Primary Result | Example Usage |
| --- | --- | --- |
| `executeQuery(sql)` / `PreparedStatement.executeQuery()` | `ResultSet` | `SELECT` returning a record set |
| `executeUpdate(sql)` / `PreparedStatement.executeUpdate()` | Affected row count, or `0` for statements returning no row count such as some DDL | `INSERT`, `UPDATE`, `DELETE`, DDL as supported |
| `execute(...)` | `boolean`: `true` if the first result is a `ResultSet`, `false` if the first result is an update count or there are no results | Statements that may return multiple result types |
| `executeBatch()` | Array of update counts/batch statuses | Sending multiple update commands added via `addBatch()` |

Note: `execute() == false` **does not mean the statement failed**. If using `execute()`, call `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` when needed to process the actual result types. Which method to use also depends on the driver/DBMS; do not call `executeQuery()` for statements that do not return a `ResultSet` and assume the driver will always accept it.

`Statement` does not automatically create domain objects like `User`. It only communicates with the data source and returns results via the JDBC API; interpreting row data is the responsibility of application code.

## 4. `ResultSet`: Cursor and Data of a Query Execution

An `executeQuery()` call returns a `ResultSet` on success. You can think of the result as a table:

| id | full_name | active |
| ---: | --- | --- |
| 10 | An Nguyễn | true |
| 11 | Bình Trần | false |
| 12 | Chi Lê | true |

However, `ResultSet` **is not a preloaded `List<User>`**. It is an interface for accessing result rows. The driver may prefetch, receive in chunks, or use a server-side cursor depending on configuration and implementation.

For a standard `ResultSet`, the cursor starts **before the first row**. Calling `next()` moves to the next row and returns `true` if a row exists:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id, full_name, active FROM app_user ORDER BY id");
     ResultSet rs = statement.executeQuery()) {

    while (rs.next()) {
        long id = rs.getLong("id");
        String name = rs.getString("full_name");
        boolean active = rs.getBoolean("active");
        System.out.printf("%d | %s | %s%n", id, name, active);
    }
}
```

Steps of the loop:

1. First `next()`: cursor moves from before the results to the first row.
2. `getLong("id")`, `getString("full_name")`, and `getBoolean("active")` read columns of the **current row**.
3. Subsequent `next()`: moves to the next row.
4. `next()` returns `false`: no more rows to read; the loop ends.

While the cursor is before the first row or after the last row, calling `getXxx()` to read a column may throw `SQLException`. Do not call `rs.next()` again inside a mapper method that is already invoked inside a `while (rs.next())` loop, as that will skip rows.

### Reading by Column Name or by Position?

`ResultSet` supports both `rs.getString("full_name")` and `rs.getString(2)`. Column indices start at **1**, not 0. Reading by column label is usually easier to maintain when column order in the `SELECT` changes.

Column labels are affected by aliases:

```sql
SELECT id, full_name AS display_name
FROM app_user
WHERE id = ?;
```

With the SQL above, use `rs.getString("display_name")`. Code relying on the `full_name` label may fail because the returned label changed. When joining multiple tables, use explicit aliases to avoid two columns with the same name.

### `NULL` Values and Primitive Getters

Methods like `getLong()`, `getInt()`, and `getBoolean()` return primitives. When an SQL column has `NULL`, `getLong()` returns `0` and `getBoolean()` returns `false`, so you cannot tell a real value apart from `NULL` by the return value alone. Call `wasNull()` **immediately after reading that column**:

```java
long managerIdValue = rs.getLong("manager_id");
Long managerId = rs.wasNull() ? null : managerIdValue;

String nickname = rs.getString("nickname");
// With getString, SQL NULL is returned as Java null.
```

Object getters such as `getString()` or `getBigDecimal()` return `null` on SQL `NULL`. For date/time or specialized JDBC types, design mappings carefully and verify driver capabilities.

### `ResultSet` Type, Concurrency, and Holdability

By default, standard statements request `ResultSet.TYPE_FORWARD_ONLY` and `ResultSet.CONCUR_READ_ONLY`, suited for one-way iteration. You can request other scroll types and concurrency modes via overloads of `createStatement()` or `prepareStatement()`:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id, full_name FROM app_user",
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
     ResultSet rs = statement.executeQuery()) {

    if (rs.last()) {
        System.out.println("Last ID: " + rs.getLong("id"));
    }
}
```

This example only works if the driver/DB supports this result set type. Check using `connection.getMetaData().supportsResultSetType(...)`, and inspect `statement.getResultSetType()` or `rs.getType()` to see the actual type. Some drivers downgrade the requested type or reject it with `SQLException`.

**Holdability** determines whether the result cursor is kept open across `commit()`, depending on driver support and statement configuration. The two JDBC constants are `HOLD_CURSORS_OVER_COMMIT` and `CLOSE_CURSORS_AT_COMMIT`. Therefore, do not assume every `ResultSet` always survives `commit()` or always closes on commit. The safe pattern for normal query flows is to consume the data and close the `ResultSet` within an explicit scope.

## 5. Lifecycle Relationships: Who Creates, Who Closes?

Resource dependency diagram:

```mermaid
flowchart LR
    subgraph scope[try-with-resources scope]
      C[Open Connection] --> S[Open Statement]
      S --> R[Open ResultSet]
    end
    R --> M[Read and map to Java objects]
    M --> X[Close ResultSet]
    X --> Y[Close Statement]
    Y --> Z[Close Connection]
```

Key relationships to remember:

- `Connection` creates `Statement` or `PreparedStatement`. One connection can use multiple statements within the same session/transaction.
- `Statement` executes queries to produce `ResultSet`. **A statement can be reused**, but according to JDBC rules, re-executing a statement normally closes the current `ResultSet` created by that statement; do not read an old result set after re-executing the statement.
- Closing `Statement` closes the current `ResultSet` attached to it. Even so, clear code should still close `ResultSet` explicitly via `try-with-resources`, especially to release resources early.
- Closing `Connection` invalidates operations on statements/result sets that depend on it. With pooled connections, calling `close()` is still required to return resources to the pool.
- Some APIs like `getGeneratedKeys()` or `DatabaseMetaData.getTables()` also create a `ResultSet`, even though not from a regular `SELECT`. They must also be closed.

### Proper `try-with-resources`

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, requestedId);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Map data while ResultSet is open.
        }
    } // ResultSet.close()
} // Statement.close() then Connection.close()
```

`try-with-resources` closes resources in **reverse order of declaration** and still closes them when an exception occurs. In the example, `ResultSet` is declared in a nested `try`, so it closes before leaving the statement/connection block. If reading or closing throws `SQLException`, caller code must handle or propagate the exception appropriately.

### Anti-pattern: Returning `ResultSet` Outside Resource Scope

```java
// WRONG: returning the cursor after statement and connection are closed.
public ResultSet findUsers(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         Statement statement = connection.createStatement()) {
        return statement.executeQuery(
                "SELECT id, full_name FROM app_user");
    }
}
```

The caller may receive an unusable `ResultSet`. **Read all data and map it to Java objects before closing resources**, or design a callback that receives the `ResultSet` and runs completely inside the open resource scope.

## 6. Complete Example: Repository Reading Multiple Records

Suppose there is an example table:

```sql
CREATE TABLE app_user (
    id        BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    active    BOOLEAN NOT NULL
);
```

SQL type names/DDL syntax may vary across DBMSs. The Java 17+ code below illustrates the full path from `Connection` to application objects:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

record User(long id, String fullName, boolean active) {}

public final class JdbcUserRepository {
    private final DataSource dataSource;

    public JdbcUserRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<User> findByActive(boolean active) throws SQLException {
        String sql = """
            SELECT id, full_name, active
            FROM app_user
            WHERE active = ?
            ORDER BY id
            """;

        List<User> users = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setBoolean(1, active);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    users.add(new User(
                            rs.getLong("id"),
                            rs.getString("full_name"),
                            rs.getBoolean("active")
                    ));
                }
            }
        }
        return users;
    }
}
```

Reading the code flow by relationships:

| Step | Object | Action | Result |
| --- | --- | --- | --- |
| 1 | `DataSource` | `getConnection()` | Opens a database working scope |
| 2 | `Connection` | `prepareStatement(sql)` | Creates a statement bound to the connection |
| 3 | `PreparedStatement` | `setBoolean(1, active)` | Binds data to the first placeholder |
| 4 | `PreparedStatement` | `executeQuery()` | Obtains `ResultSet` |
| 5 | `ResultSet` | `next()` and `getXxx()` | Reads each valid row |
| 6 | Application code | `new User(...)` | Creates an independent Java object |
| 7 | `try-with-resources` | `close()` by scope | Releases JDBC resources |

The key point is that **`List<User>` remains usable after the connection closes**, because the list holds mapped data; the `ResultSet` itself can no longer be accessed outside the `try` scope.

Larger applications may extract `new User(...)` into a reusable `RowMapper<User>`, but the rule stays the same: the iterator calls `rs.next()`, and the mapper only reads the current row.

## 7. Updating Data: When Is There No `ResultSet`?

Not every SQL statement returns data rows. For `UPDATE`, in most cases you want the number of affected rows:

```java
public int renameUser(DataSource dataSource, long id, String name)
        throws SQLException {
    String sql = "UPDATE app_user SET full_name = ? WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.setLong(2, id);
        return statement.executeUpdate();
    }
}
```

If the result is `0`, the `UPDATE` affected no rows according to that statement's semantics/driver. No `ResultSet` is needed to read the updated row count.

An `INSERT` statement can generate keys automatically and return **another `ResultSet`** from `getGeneratedKeys()`:

```java
String sql = "INSERT INTO app_user(full_name, active) VALUES (?, ?)";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             sql, java.sql.Statement.RETURN_GENERATED_KEYS)) {

    statement.setString(1, "Mai");
    statement.setBoolean(2, true);
    statement.executeUpdate();

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (keys.next()) {
            long newId = keys.getLong(1);
            System.out.println("New ID: " + newId);
        }
    }
}
```

This example assumes the table is configured to auto-generate `id` and the driver supports retrieving keys; the DDL table in the previous section specified `BIGINT PRIMARY KEY` for structural illustration, **not setting up key generation**. Do not conclude that the `INSERT` above will generate a key unless an identity/sequence appropriate for the DBMS is configured.

## 8. Can One Statement Have Multiple Results?

Yes. Some stored procedures or specialized SQL statements can produce multiple `ResultSet`s, update counts, or mixed result sequences. With `Statement.execute(...)`, treat the `boolean` return value as **the type of the first result**, not the success status of the whole statement.

General handling pattern:

```java
boolean hasResultSet = statement.execute(sql);

while (true) {
    if (hasResultSet) {
        try (ResultSet rs = statement.getResultSet()) {
            while (rs.next()) {
                // Read current result.
            }
        }
    } else {
        int count = statement.getUpdateCount();
        if (count == -1) {
            break; // No more results.
        }
        // Process current update count.
    }
    hasResultSet = statement.getMoreResults();
}
```

The example requires `statement` to be open and `sql` to be a valid statement capable of producing multiple results. `getMoreResults()` moves to the next result and by default closes the statement's current `ResultSet`; we also proactively close `ResultSet`. Some drivers/DBs do not support all multiple-result forms, so this is an advanced flow that needs dedicated testing.

## 9. Tricky Questions in Real-World Applications

### Can one `Connection` be shared across multiple threads?

Do not assume it is safe. The JDBC interface does not guarantee every driver supports safe concurrent operations on the same connection; statements on the same connection can also affect transaction state and results. Normally, each task is given a scoped connection from the pool and returns it upon completion. Sharing a connection must be based on the driver's specific contract and transaction design.

### Can one `Statement` hold two active `ResultSet`s being read simultaneously?

Do not rely on it. As a general rule, each `Statement` has only one current `ResultSet`. Re-executing the statement normally closes the current result set; `getMoreResults()` also controls result lifecycle. If you need to process two queries simultaneously, consider creating two separate statements on an appropriate connection, or reading the first result into a Java structure before executing the second query. Retaining multiple result sets also depends on the driver and JDBC method used.

### Does `ResultSet` always load all data into RAM?

No. The driver decides how data is fetched/buffered; `setFetchSize(...)` is only a **hint** and does not force the driver to stream. When reading large datasets, check cursor configuration, transaction settings, fetch size, and driver behavior. Even when streaming, you must still close `ResultSet` on time.

### If `ResultSet` is closed, do we still need to close `Statement`?

Yes. They are separate resources in the JDBC contract. Closing the result set does not replace the responsibility to close the statement and connection. Exceptions include API/driver-specific resource modes such as `closeOnCompletion()`, but ordinary JDBC code should use explicit `try-with-resources`.

### Can a statement be kept for reuse multiple times?

A `PreparedStatement` can be reused multiple times while the connection remains open by rebinding parameters and re-executing, but **do not continue reading the previous `ResultSet` after a new execution**. Do not arbitrarily share statements across asynchronous tasks. With a connection pool and statement cache, physical reuse may be managed by the pool/driver; application code must still adhere to the logical lifecycle.

## 10. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `ResultSet closed`, `Statement closed` | Reading results after statement/connection closed or statement re-executed | Map results inside the `try` block; do not return `ResultSet` outside |
| `Invalid cursor state` | Calling getters before `next()` or after data ends | Check `rs.next()` before reading |
| Skipping rows in results | Calling `rs.next()` in two places | Let only one loop manage the cursor |
| SQL parameter error | Wrong parameter index or forgot to bind a placeholder | Count `?` placeholders; JDBC indices start at 1 |
| SQL injection | Concatenating input directly into SQL strings | Use `PreparedStatement` with `setXxx()` |
| Pool exhausted of connections | Forgot to close or held connections too long out of scope | Use `try-with-resources` and limit hold time |
| `commit()` behaves unexpectedly | Misunderstanding `autoCommit` or using multiple connections | Control the transaction on the right connection |
| `UPDATE` has no data to iterate | Used `executeQuery()` for an update statement | Use `executeUpdate()` and read the update count |
| Wrong data on SQL `NULL` | Using primitive getters without `wasNull()` | Check `wasNull()` right after the getter |
| Large query results cause memory pressure | Loading all rows when only sequential processing is needed | Design row-by-row processing/paging; verify driver fetch capabilities |

## 11. Practice Exercises and Self-Check Questions

**Exercise 1 – Find one record:** Write `Optional<User> findById(DataSource ds, long id)` using `PreparedStatement`. Return `Optional.empty()` if `rs.next()` is `false`; otherwise create `User` immediately while `ResultSet` is open. If `id` is a primary key, one `next()` call suffices to retrieve at most one record.

**Exercise 2 – Two statements on one connection:** Within a single transaction, update the balances of two accounts using two different `PreparedStatement`s on the same connection. Why is sharing the connection and coordinating `commit()/rollback()` important? If you move one statement to a different connection, what changes?

**Exercise 3 – Spot the bugs:** Read the following example and identify at least two issues:

```java
ResultSet rs;
try (Connection c = dataSource.getConnection();
     Statement s = c.createStatement()) {
    rs = s.executeQuery("SELECT id FROM app_user");
}
while (rs.next()) {
    System.out.println(rs.getLong(1));
}
```

Hint: `Statement` and `Connection` are closed before the loop starts; `ResultSet` is not managed with `try-with-resources` where it is used.

**Self-check questions:** If you replace `executeQuery()` with `executeUpdate()`, how does the result type change? When do you need `getGeneratedKeys()`? Is `ResultSet` still valid after closing the statement? When might a driver reject a requested result set type?

The core relationship axis is: **`Connection` provides connection/transaction context → `Statement` executes SQL on that connection → `ResultSet` lets you iterate and read results of that execution**. Placing each object in a clear resource scope makes JDBC code correct, maintainable, and easy to diagnose when errors occur.
