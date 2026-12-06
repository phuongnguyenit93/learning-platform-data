# Role and Use Cases of `Statement` in JDBC

## 1. What Is `Statement`?

In Java Database Connectivity (JDBC), `java.sql.Statement` is the interface used to send **a string-based SQL statement** from a Java application to a relational database management system and receive execution results. A `Statement` object is created from a `java.sql.Connection`, so it uses that `Connection`'s session and transaction context.

When working with a relational database, an application often needs to read records, update data, or modify table structures. `Statement` provides a common API to perform these operations without having to build a communication protocol for each database management system. The JDBC driver is responsible for transmitting requests, receiving responses, and converting results to the corresponding JDBC types.

Minimal example:

```java
try (Statement statement = connection.createStatement();
     ResultSet resultSet = statement.executeQuery(
         "SELECT id, full_name FROM employees ORDER BY id")) {

    while (resultSet.next()) {
        long id = resultSet.getLong("id");
        String fullName = resultSet.getString("full_name");
        System.out.println(id + " - " + fullName);
    }
}
```

In this example, `connection` is a valid open `Connection`; the `employees` table has the columns `id` and `full_name`. The Java code sends a fixed SQL string, iterates through each row returned by the query, and then automatically closes `ResultSet` and `Statement` via `try-with-resources`.

```mermaid
flowchart LR
    A[Java Application] --> B[Connection]
    B --> C[createStatement]
    C --> D[Statement]
    D --> E[JDBC Driver]
    E --> F[Relational Database]
    F --> E
    E --> G[ResultSet or affected row count]
    G --> A
```

**Defining characteristic:** `Statement` executes SQL as verbatim text; it **has no parameter-binding API** such as `setString(...)` or `setLong(...)`. Therefore, `Statement` is best suited for **static SQL controlled by the program**. When a statement contains variable values from users, HTTP requests, files, or external systems, `PreparedStatement` should typically be chosen.

## 2. Position of `Statement` in the JDBC API

The main objects work together in the following sequence:

1. `Connection` represents the connection to the database and manages transactions.
2. `Connection.createStatement()` creates a `Statement` belonging to that connection.
3. `Statement` executes SQL through `executeQuery`, `executeUpdate`, or `execute`.
4. For queries that return a result table, the application reads data from `ResultSet`.
5. The application closes resources and `Connection` when finished.

Three common interfaces serve different purposes:

| Interface | How SQL Is Provided | Suitable Use Cases |
| --- | --- | --- |
| `Statement` | Passes the complete SQL string directly at execution time | Static SQL, administrative operations with trusted statements, JDBC illustrative examples |
| `PreparedStatement` | Prepares SQL with `?` placeholders, then binds **values** using `setXxx` methods | Queries with variable input data, application CRUD operations, repeated execution of the same SQL structure |
| `CallableStatement` | Calls stored procedures/functions using JDBC syntax and supports input/output parameters | Executing stored procedures when supported by the database and driver |

`PreparedStatement` extends `Statement`, adding parameter-binding capabilities and an API for prepared SQL. Both can execute valid SQL queries; the choice depends primarily on the **origin and variability of the SQL statement**, rather than simply whether the statement is `SELECT` or `UPDATE`.

## 3. Important SQL Execution Methods

| Method | Java Return Type | Typical Usage |
| --- | --- | --- |
| `executeQuery(String sql)` | `ResultSet` | `SELECT` returning a single result set |
| `executeUpdate(String sql)` | `int` | `INSERT`, `UPDATE`, `DELETE` returning the number of affected rows; supported DDL statements typically return `0` |
| `execute(String sql)` | `boolean` | SQL whose result type may not be known in advance; `true` when the first result is a `ResultSet`, `false` otherwise |
| `executeBatch()` | `int[]` | Executes a batch of statements registered via `addBatch` |
| `executeLargeUpdate(String sql)` | `long` | Update statements whose affected row count may exceed the `int` limit, if supported by the driver |

`execute()` does **not** return `true` to indicate that SQL ran successfully. The `boolean` value only indicates the type of the **first result**. If `false`, `getUpdateCount()` can be read to obtain the update count; `-1` indicates there is no current update count. For certain statements or procedures that produce multiple results, `getMoreResults()` moves to the next result.

Choosing the right method from the start keeps code clear: use `executeQuery` when you know the SQL returns a `ResultSet`, `executeUpdate` when you need the affected row count, and `execute` when you genuinely have to handle different result types.

## 4. Case 1: Reading Data with Static SQL

An internal application might need to read the list of active employees according to a fixed rule without taking filter values from outside:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public class EmployeeReader {
    public static void printActiveEmployees(Connection connection)
            throws SQLException {
        String sql = """
            SELECT id, full_name, department
            FROM employees
            WHERE active = TRUE
            ORDER BY id
            """;

        try (Statement statement = connection.createStatement();
             ResultSet results = statement.executeQuery(sql)) {
            while (results.next()) {
                long id = results.getLong("id");
                String name = results.getString("full_name");
                String department = results.getString("department");

                System.out.printf("%d | %s | %s%n", id, name, department);
            }
        }
    }
}
```

Here:

- The SQL statement is defined by the developer and does not concatenate dynamic data.
- `executeQuery` returns a `ResultSet`; `next()` moves the cursor through the rows.
- `getLong` and `getString` retrieve values by **column label** (`id`, `full_name`, `department`).
- `try-with-resources` releases resources even if reading data throws a `SQLException`.

The specific SQL must be compatible with the database management system in use. For example, how boolean values are represented, row limits, or pagination syntax may differ across database systems.

**When to use:** static reporting queries, quick database checks, administrative tasks with predefined SQL. If `department` is selected from a UI or API, switch to `PreparedStatement` to pass the filter value.

## 5. Case 2: Modifying Data and Checking the Affected Row Count

`executeUpdate` is suitable for DML statements such as `INSERT`, `UPDATE`, and `DELETE`. The return value indicates the number of rows the database reports as affected:

```java
String sql = "UPDATE employees SET active = FALSE WHERE id = 10";

try (Statement statement = connection.createStatement()) {
    int affectedRows = statement.executeUpdate(sql);
    System.out.println("Affected rows: " + affectedRows);
}
```

In this snippet, the value `10` is part of a **fixed** SQL statement to illustrate API usage. If real-world code needs to update an employee by an `id` received at runtime, replace it with:

```java
String sql = "UPDATE employees SET active = FALSE WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, employeeId);
    int affectedRows = statement.executeUpdate();
    System.out.println("Affected rows: " + affectedRows);
}
```

`PreparedStatement` in the second example requires `import java.sql.PreparedStatement;` and an `employeeId` variable of type `long` available in the program. The `?` placeholder represents an **SQL value**, passed by the driver through parameter binding. This example illustrates the safe boundary between the two APIs.

Do not assume `affectedRows == 0` always means the statement failed: the `WHERE` condition may simply not have matched any records, or row counting behavior may differ across drivers/DBMSs in some situations. Check results according to actual business rules.

## 6. Case 3: Executing DDL and Administrative Tasks

`Statement` is often convenient in development tools, test initialization programs, or administrative scripts that use static DDL statements:

```java
String createTable = """
    CREATE TABLE audit_events (
        id BIGINT PRIMARY KEY,
        event_type VARCHAR(50) NOT NULL
    )
    """;

try (Statement statement = connection.createStatement()) {
    statement.executeUpdate(createTable);
    System.out.println("Sent request to create audit_events table");
}
```

DDL includes statements such as `CREATE TABLE`, `ALTER TABLE`, and `DROP TABLE`. DDL syntax and execution semantics depend on the database: some DBMSs auto-commit when executing DDL, so **do not assume DDL can be rolled back** just because a JDBC transaction is active. For production environments, migration tools with versioning and change history are usually more appropriate than DDL statements scattered across the application.

A good use case for `Statement` is **controlled administrative statements**. Do not accept arbitrary SQL strings directly from requests to run through `Statement`, especially when the connection account has permissions to alter data structures.

## 7. Case 4: Running Multiple Static SQL Statements in a Batch

For multiple independent predefined DML statements, `addBatch` and `executeBatch` can help reduce the number of times the application asks the driver to execute individually:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Arrays;

public class ConfigurationUpdater {
    public static void applyStaticUpdates(Connection connection)
            throws SQLException {
        boolean previousAutoCommit = connection.getAutoCommit();
        connection.setAutoCommit(false);

        try (Statement statement = connection.createStatement()) {
            statement.addBatch(
                "UPDATE app_config SET enabled = TRUE WHERE config_key = 'search'");
            statement.addBatch(
                "UPDATE app_config SET enabled = FALSE WHERE config_key = 'legacy_mode'");

            int[] counts = statement.executeBatch();
            connection.commit();
            System.out.println("Batch results: " + Arrays.toString(counts));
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

This example assumes the `app_config` table has columns `config_key` and `enabled`, and the method is called on a connection where it has authority to manage transactions. In a real application, clearly determine **which component owns the transaction** to avoid committing or changing `autoCommit` on a transaction managed by another layer.

Several points to understand about batching:

- `int[]` holds the result of each statement; elements can be the affected row count, `Statement.SUCCESS_NO_INFO`, or, depending on how the driver continues after errors, `Statement.EXECUTE_FAILED`.
- Batching does not automatically guarantee atomicity. Transactions and rollback capability depend on the DBMS, statement types, and connection configuration.
- On error, JDBC may throw `BatchUpdateException`; counts for already-executed statements can be retrieved via `getUpdateCounts()`.
- If executing many records with the same SQL structure but **different values**, `PreparedStatement` combined with `addBatch()` is usually the better choice.

Do not confuse JDBC batching with concatenating a series of SQL statements separated by `;` and calling `execute` once: support for running multiple SQL statements in a single string varies by driver and configuration, and is not portable across all databases.

## 8. Case 5: Handling SQL with an Unknown Result Type

In a utility that runs trusted SQL statements, the program may need to handle both queries that return rows and update statements. In that case, `execute` along with result-reading methods is more flexible:

```java
// sql is an SQL string controlled by the program or an authorized administrator.
try (Statement statement = connection.createStatement()) {
    boolean hasResultSet = statement.execute(sql);

    while (true) {
        if (hasResultSet) {
            try (ResultSet rows = statement.getResultSet()) {
                // Read data using ResultSetMetaData if dynamic columns need to be handled.
                while (rows.next()) {
                    // Process each row according to the actual result structure.
                }
            }
        } else {
            int updateCount = statement.getUpdateCount();
            if (updateCount == -1) {
                break; // No more results.
            }
            System.out.println("Updated row count: " + updateCount);
        }

        hasResultSet = statement.getMoreResults();
    }
}
```

This snippet uses `getMoreResults` for cases where the driver returns **multiple results**. The ability to produce multiple results depends on the SQL statement, driver, and DBMS; for a static `SELECT`, `executeQuery` remains clearer. The example requires a `String` variable `sql` and the corresponding JDBC imports.

Do **not** interpret "SQL execution utility" as letting any user submit arbitrary SQL: there must be access control, command restrictions, and a database account suited for administrative purposes.

## 9. Security Boundary: Avoiding Concatenating Dynamic Data into SQL

The biggest risk when using `Statement` in application flows is **SQL injection**. The following example is **unsafe** if `username` comes from outside:

```java
// DO NOT use: input can alter the SQL syntax.
String sql = "SELECT id FROM accounts WHERE username = '" + username + "'";
try (Statement statement = connection.createStatement();
     ResultSet results = statement.executeQuery(sql)) {
    // ...
}
```

Wrapping a value in single quotes does not automatically make a query safe. Values containing SQL syntax-control characters can cause the statement to be interpreted differently than intended. The proper way to handle external data is parameter binding:

```java
String sql = "SELECT id FROM accounts WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, username);
    try (ResultSet results = statement.executeQuery()) {
        while (results.next()) {
            System.out.println(results.getLong("id"));
        }
    }
}
```

Values are passed separately from the SQL structure, allowing the driver to handle data types properly and preventing input from turning into statement syntax. When choosing a table name, column name, or sort direction dynamically, `?` **cannot replace SQL identifiers**. For these structural parts, select from a **program-defined allowlist of permitted values**, rather than inserting arbitrary user strings directly.

Beyond SQL injection, grant only the minimum database privileges required. An account used solely for read queries usually does not need `DROP TABLE` or schema modification privileges.

## 10. Resource Management and Execution Options

`Statement`, `ResultSet`, and `Connection` are all tied to lifecycle resources. How resources are managed affects application stability when running many queries:

- **Closing resources:** prefer `try-with-resources`. Closing a `Statement` also closes the current `ResultSet` it created. Close the `Connection` when the connection owner finishes its work; if the application uses a connection pool, calling `close()` typically returns the connection to the pool.
- **Do not concurrently reuse a single `Statement`:** executing a new SQL statement on the same `Statement` normally closes the current `ResultSet` per the JDBC contract. If you need to iterate through two result sets concurrently, use two separate `Statement` instances.
- **Do not share across multiple threads:** do not rely on assuming `Statement` is safe for simultaneous use from multiple threads; each operation should have a clear resource usage scope.
- **Transactions belong to `Connection`:** `commit`, `rollback`, and `setAutoCommit` are operations on `Connection`. `Statement` executes within the transaction context of the connection that created it.

Some useful options:

```java
try (Statement statement = connection.createStatement()) {
    statement.setQueryTimeout(15); // Request execution limit: 15 seconds.
    statement.setFetchSize(100);   // Hint driver to fetch data in batches.
    statement.setMaxRows(500);     // Limit ResultSet row count of the Statement.

    try (ResultSet rows = statement.executeQuery(
            "SELECT id, full_name FROM employees ORDER BY id")) {
        while (rows.next()) {
            // Process results.
        }
    }
}
```

`setFetchSize` is a **hint** to the driver, not a guarantee that exactly 100 rows are transferred each time. `setQueryTimeout` depends on the driver's ability to enforce it; it should not be treated as an absolute time limit for the entire transaction. `setMaxRows` applies to the row count in the `ResultSet` created by the `Statement` and does not replace business-layer data limit rules.

JDBC also allows creating a `Statement` with specific `ResultSet` type and concurrency modes, for example:

```java
try (Statement statement = connection.createStatement(
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {
    // Forward-only, read-only ResultSet.
}
```

Cursor scrollability (`TYPE_SCROLL_*`), updates through `ResultSet`, and other advanced options must be verified against the specific driver and database.

## 11. Common Pitfalls

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Calling `executeQuery` for `UPDATE`/DDL | Choosing an API mismatched with the result type | Use `executeUpdate` if you need affected row count, or `execute` when result type is uncertain |
| Calling `executeUpdate` for a row-returning `SELECT` | Method mismatched with query | Use `executeQuery` and process `ResultSet` |
| `ResultSet` closes unexpectedly | Executing a new SQL statement on a `Statement` currently being iterated | Finish reading before reusing or create another `Statement` |
| Cursor/resource leak | Not closing `ResultSet`, `Statement`, or connection | Use `try-with-resources`, clearly define connection ownership |
| Query misbehaves when input has special characters | Concatenating input data strings into SQL | Use `PreparedStatement` with `?` for values |
| Batch returns negative numbers | System reporting special statuses like `SUCCESS_NO_INFO` | Interpret JDBC constants; do not treat every negative number as a failed row count |
| DDL behaves differently across environments | Syntax, transaction support, and features differ by DBMS | Check the dialect and driver of the deployment environment |

When encountering a `SQLException`, read `getMessage()`, `getSQLState()`, and `getErrorCode()` for additional diagnostic information. Specific error codes and messages often depend on the driver or database; do not guess the cause solely from the exception type.

## 12. Selection Rules in Real-World Projects

| Situation | Recommended Choice | Reason |
| --- | --- | --- |
| Static `SELECT` in a data inspection tool | `Statement` | Complete SQL controlled by source code, minimal boilerplate |
| `CREATE TABLE` in a prototype program or controlled admin script | `Statement` | Suitable for static DDL |
| Finding a customer by email from an HTTP request | `PreparedStatement` | Email is dynamic data, requires parameter binding |
| Updating many employees, each with a different `id` | `PreparedStatement` + batch | One SQL structure, multiple sets of dynamic values |
| Calling a stored procedure with OUT parameters | `CallableStatement` | Supports communicating via stored procedure contract |
| Choosing a sort column based on UI request | Allowlist-structured SQL; parameterize remaining values | `?` cannot replace column names or SQL keywords |

**Rule to remember:** `Statement` is the direct JDBC tool for executing **complete, trusted SQL statements** and receiving a `ResultSet` or affected row count. It is very useful when learning JDBC, running static SQL, and performing controlled administrative work. For most business queries with variable data, `PreparedStatement` is the safer and more maintainable choice.
