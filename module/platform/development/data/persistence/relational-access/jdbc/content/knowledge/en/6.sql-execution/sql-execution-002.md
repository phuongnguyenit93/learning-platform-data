# Distinguishing `executeQuery()`, `executeUpdate()`, and `execute()` in JDBC

In the **SQL Execution** chapter, the three most important methods for sending SQL statements through **JDBC (Java Database Connectivity API for relational database access)** are `executeQuery()`, `executeUpdate()`, and `execute()`. All three belong to the `Statement` interface and are inherited by `PreparedStatement` and `CallableStatement`, but **they differ in the type of result the program expects and how the result is read**.

For a `SELECT` query that returns data, the program typically needs a `ResultSet`. For a standard `UPDATE` statement, the program typically wants to know how many rows were affected. For a stored procedure or an SQL statement whose result type is unknown in advance, a single execution can produce a `ResultSet`, an update count, or multiple consecutive results. Choosing the wrong method can lead to a `SQLException` or misinterpreting the result.

**Key takeaway:** The execution method should be chosen based on the **JDBC result type returned by the statement and driver**. SQL keywords help predict typical cases, but are not enough for statements with `RETURNING`, `OUTPUT`, procedures, or multiple results.

## 1. Quick Overview of the Three Methods

| Method | Return Value | Meaning | Common Scenarios |
| --- | --- | --- | --- |
| `executeQuery()` | `ResultSet` | A row-based result set to iterate with `next()`. | `SELECT`, SQL statements supported by the driver to return a single `ResultSet`. |
| `executeUpdate()` | `int` | Update count or `0` if the SQL does not return a row-based result. | `INSERT`, `UPDATE`, `DELETE`, some DDL statements. |
| `execute()` | `boolean` | `true` if the **first result** is a `ResultSet`; `false` if the first result is an update count or there is no result. | SQL with an unknown result type, stored procedures, statements that may return multiple results. |

On `Statement`, typical calls are:

```java
ResultSet rows = statement.executeQuery("SELECT id, name FROM products");

int affected = statement.executeUpdate(
        "UPDATE products SET stock = 10 WHERE id = 101");

boolean firstIsResultSet = statement.execute("CALL some_procedure()");
```

The `CALL` example only illustrates the invocation form: procedure name, syntax, and returned results depend on the DBMS.

On `PreparedStatement`, SQL is passed **when creating the statement** and the execution method is called **without an SQL parameter**:

```java
PreparedStatement ps = connection.prepareStatement(
        "SELECT name FROM products WHERE id = ?");

ps.setLong(1, 101L);

ResultSet rows = ps.executeQuery();  // Do not pass SQL again.
```

`PreparedStatement` and `ResultSet` must be closed promptly; the short snippets above are only meant to compare method signatures.

### Method Selection Flowchart

```mermaid
flowchart TD
    A[Need to execute SQL via JDBC] --> B{Result type known for sure?}
    B -->|Single ResultSet| C[executeQuery]
    B -->|Update count / no rows returned| D[executeUpdate]
    B -->|Uncertain or multiple results| E[execute]
    C --> F[ResultSet: next, getXXX, close]
    D --> G[int: check row count / value 0]
    E --> H{First result is ResultSet?}
    H -->|true| I[getResultSet]
    H -->|false| J[getUpdateCount]
    I --> K[getMoreResults and continue iterating if present]
    J --> K
```

## 2. Setting Up the Example: Table and JDBC Connection

The following examples assume a relational database with a `products` table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL
);
```

Test data:

```sql
INSERT INTO products (id, name, price, stock)
VALUES
    (101, 'Ban phim', 450000, 12),
    (102, 'Chuot', 250000, 7);
```

Use a dedicated test database when running write statements. A suitable JDBC driver must be on the runtime classpath, for example the PostgreSQL driver `org.postgresql:postgresql` when connecting to PostgreSQL. Real passwords should never be hardcoded in source code.

Basic connection snippet:

```java
String url = System.getenv("JDBC_URL");
String user = System.getenv("DB_USER");
String password = System.getenv("DB_PASSWORD");

try (Connection connection =
             DriverManager.getConnection(url, user, password)) {
    // Create Statement/PreparedStatement and execute SQL.
} // connection.close() is called automatically.
```

This assumes `import java.sql.Connection;`, `import java.sql.DriverManager;`, and configured environment variables. In server applications, a `DataSource` with a connection pool is normally used instead of opening a new physical connection for each operation; how you choose `executeQuery`/`executeUpdate`/`execute` does not change.

## 3. `executeQuery()`: When a Single `ResultSet` Is Needed

`executeQuery()` is designed for statements with **a single tabular/row result**. It returns a `ResultSet` for the program to iterate through the rows.

Example finding products by stock quantity:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductReader {
    public static void printProducts(Connection connection, int minStock)
            throws SQLException {

        String sql = """
                SELECT id, name, stock
                FROM products
                WHERE stock >= ?
                ORDER BY id
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setInt(1, minStock);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long id = rs.getLong("id");
                    String name = rs.getString("name");
                    int stock = rs.getInt("stock");

                    System.out.printf(
                            "id=%d, name=%s, stock=%d%n",
                            id, name, stock);
                }
            }
        }
    }
}
```

This snippet uses Java 15+ for the `"""` text block; on older Java versions, declare `String sql` as a regular string.

How it works:

1. `connection.prepareStatement(sql)` creates a statement with a `?` parameter.
2. `ps.setInt(1, minStock)` binds the value to the first placeholder.
3. `ps.executeQuery()` sends the SQL and returns a `ResultSet`.
4. `rs.next()` moves the cursor to the next row, returning `false` when no rows remain.
5. `try-with-resources` closes `ResultSet` and `PreparedStatement` after processing.

### A `SELECT` with Zero Rows Still Succeeds

```sql
SELECT id, name FROM products WHERE id = -1;
```

If no matching product exists, `executeQuery()` **still returns a valid `ResultSet`**; `rs.next()` simply returns `false`. An empty row set does not mean an SQL error.

Example:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id FROM products WHERE id = ?")) {
    ps.setLong(1, -1);

    try (ResultSet rs = ps.executeQuery()) {
        boolean found = rs.next(); // false if there are no rows.
        System.out.println("Found: " + found);
    }
}
```

### When Is `executeQuery()` Not Appropriate?

If the SQL does not produce a `ResultSet` per the driver contract—such as a normal `UPDATE` statement that only returns an update count—calling `executeQuery()` can throw a `SQLException`. Do not use `executeQuery()` just to "see if an operation succeeded."

Conversely, some **write** statements can return rows, such as PostgreSQL `UPDATE ... RETURNING`. In that case, `executeQuery()` may be appropriate if the driver supports it; see the `RETURNING` section below.

## 4. `executeUpdate()`: When an Update Count Is Needed

`executeUpdate()` is typically used for DML statements that do not return a row set:

- `INSERT` to add data;
- `UPDATE` to modify data;
- `DELETE` to remove data.

The `int` return value usually represents the **number of affected rows**; for statements that do not return a row set, such as some DDL, the value may be `0` per the JDBC contract.

### `UPDATE` Example and Row Count Check

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class StockUpdater {
    public static boolean sellOne(Connection connection, long productId)
            throws SQLException {

        String sql = """
                UPDATE products
                SET stock = stock - 1
                WHERE id = ? AND stock > 0
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, productId);

            int affectedRows = ps.executeUpdate();

            if (affectedRows > 1) {
                throw new SQLException(
                        "More updated rows than expected: " + affectedRows);
            }

            return affectedRows == 1;
        }
    }
}
```

Here, `products.id` is assumed to be a primary/unique key:

- `1`: one row was updated.
- `0`: no matching `id` was found or the product did not have `stock > 0`.
- `> 1`: contrary to expectations when `id` is unique, requiring investigation.

Subtracting stock and checking `stock > 0` directly in the database avoids the unsafe pattern of "reading stock in Java and then updating with the value just read" in many concurrent scenarios. Complex business flows still require appropriate transactions and isolation.

### `INSERT` Example

```java
String sql =
        "INSERT INTO products (id, name, price, stock) VALUES (?, ?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 103L);
    ps.setString(2, "USB Hub");
    ps.setBigDecimal(3, new java.math.BigDecimal("320000"));
    ps.setInt(4, 5);

    int inserted = ps.executeUpdate();
    System.out.println("Inserted rows: " + inserted);
}
```

This assumes `id = 103` does not exist yet. If a primary key or other constraint is violated, the driver usually throws a `SQLException`; there is no reliable success row count from a failed call.

### `DELETE` Example

```java
String sql = "DELETE FROM products WHERE id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 103L);
    int deleted = ps.executeUpdate();
    System.out.println("Deleted rows: " + deleted);
}
```

A `DELETE` statement without a `WHERE` clause can delete **all matching rows** in the table; SQL and permissions must be carefully verified before running.

### Update Count Is Not a Success/Failure Status Code

`executeUpdate()` completing without throwing `SQLException` means the SQL call was processed successfully by the driver/database according to its contract. A value of `0` **is not automatically a failure**: there may simply be no rows matching `WHERE`, or a DDL statement may not return a row count.

Depending on the database/driver, the update count for some `UPDATE` statements may reflect the number of **matched rows** or the number of **rows whose values actually changed**. When exact semantics are required for business logic, consult the driver/database configuration and documentation.

If an SQL statement may affect more than the `int` limit, JDBC 4.2 provides `executeLargeUpdate()` returning `long`; support for this method depends on the driver.

## 5. DDL and `executeUpdate()`: What Does `0` Mean?

DDL (*Data Definition Language*) alters structures such as creating tables or indexes:

```sql
CREATE TABLE audit_events (
    id BIGINT PRIMARY KEY,
    message VARCHAR(500) NOT NULL
);
```

For a DDL statement that **does not return a `ResultSet`**, you can call:

```java
try (Statement statement = connection.createStatement()) {
    int count = statement.executeUpdate("""
            CREATE TABLE audit_events (
                id BIGINT PRIMARY KEY,
                message VARCHAR(500) NOT NULL
            )
            """);

    System.out.println(count); // Usually 0 for DDL.
}
```

The snippet requires `import java.sql.Statement;` and assumes the table does not already exist; Java 15+ is used for the text block. If the table already exists or privileges to create tables are lacking, the statement may throw a `SQLException`.

**`count == 0` does not mean "no table was created."** It indicates that the statement has no modified-row update count. Success or failure of DDL should be judged by execution completion and exceptions.

DDL transaction behavior is not uniform across database management systems. Some databases support rollback for many DDL statements, while other systems or statements perform an implicit commit. Do not assume DDL can be rolled back like a regular `UPDATE` statement.

## 6. `execute()`: When the Result Type Is Not Known in Advance

`execute()` is more flexible than the two methods above. With `Statement`:

```java
boolean firstResultIsRows = statement.execute(sql);
```

Return values:

- `true`: the **first result** is a `ResultSet`; call `getResultSet()` to retrieve it.
- `false`: the first result is an **update count** or **there are no results**; call `getUpdateCount()` to distinguish.

**`false` does not mean the SQL failed.** If SQL fails, the driver normally throws a `SQLException`.

Example of a standard `UPDATE`:

```java
try (Statement statement = connection.createStatement()) {
    boolean hasRows = statement.execute(
            "UPDATE products SET stock = 5 WHERE id = 101");

    System.out.println("First result is ResultSet: " + hasRows);

    if (!hasRows) {
        int affected = statement.getUpdateCount();
        System.out.println("Update count: " + affected);
    }
}
```

In a typical case, `hasRows` is `false` and `getUpdateCount()` returns the number of affected rows. `getUpdateCount() == -1` indicates **there is no update count at the current result**, which in a result-iteration loop usually means there are no more results if `getMoreResults()` is also `false`.

### When the First Result Is a `ResultSet`

```java
try (Statement statement = connection.createStatement()) {
    boolean hasRows = statement.execute(
            "SELECT id, name FROM products ORDER BY id");

    if (hasRows) {
        try (ResultSet rs = statement.getResultSet()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id")
                        + " - " + rs.getString("name"));
            }
        }
    }
}
```

`getResultSet()` only retrieves the `ResultSet` of the **current result** when that result is a row set. If the current result is not a row set, the method may return `null`. Never call `getResultSet()` and assume data is always present.

## 7. A Single `execute()` Can Produce **Multiple Results**

Stored procedures and certain statements that support multiple results can sequentially return:

- One or more `ResultSet` objects;
- One or more update counts;
- Or terminate with no further results.

JDBC provides:

| Method | Role |
| --- | --- |
| `getResultSet()` | Returns the `ResultSet` for the current result when it is a result set. |
| `getUpdateCount()` | Returns the update count of the current result, or `-1` if there is currently no update count. |
| `getMoreResults()` | Moves to the next result and returns `true` if the new result is a `ResultSet`. |
| `getMoreResults(int)` | Moves to the next result and specifies how to handle the current result set if supported by the driver. |

There is an important trap: **`getMoreResults() == false` does not necessarily mean there are no more results**. It also returns `false` when the next result is an update count.

### Proper Loop for Handling Multiple Results

General example for **trusted SQL controlled by the application**:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Statement;

public final class MultipleResultsReader {
    public static void inspect(Connection connection, String trustedSql)
            throws SQLException {

        try (Statement statement = connection.createStatement()) {
            boolean isResultSet = statement.execute(trustedSql);

            while (true) {
                if (isResultSet) {
                    try (ResultSet rs = statement.getResultSet()) {
                        ResultSetMetaData metadata = rs.getMetaData();
                        int columns = metadata.getColumnCount();

                        while (rs.next()) {
                            for (int col = 1; col <= columns; col++) {
                                System.out.print(
                                        metadata.getColumnLabel(col) + "="
                                        + rs.getObject(col) + " ");
                            }
                            System.out.println();
                        }
                    }
                } else {
                    int updateCount = statement.getUpdateCount();

                    if (updateCount == -1) {
                        break; // No more JDBC results.
                    }

                    System.out.println("Update count: " + updateCount);
                }

                isResultSet = statement.getMoreResults();
            }
        }
    }
}
```

Execution flow:

1. Call `execute()` to check the type of the **first result**.
2. If it is a result set, retrieve and read the `ResultSet`, then close it.
3. If it is not a result set, read `getUpdateCount()`. When it equals `-1` and there is no result set, stop.
4. Call `getMoreResults()` to advance to the next result.
5. Repeat until nothing remains to read.

This loop does not stop simply because `getMoreResults()` returns `false`; it also checks `getUpdateCount()` to distinguish an update count from termination. By default, `getMoreResults()` closes the current result set; the example above also proactively closes it with `try-with-resources`.

The ability to return multiple results depends on the database, JDBC driver, and SQL statement type. The snippet above is a **result reader**—it does not mean every driver allows sending multiple SQL statements in a single string. Use `CallableStatement` and the appropriate procedure-calling protocol when working with stored procedures.

### If Multiple Result Sets Need to Stay Open Simultaneously

`Statement.getMoreResults(int current)` allows requesting `CLOSE_CURRENT_RESULT`, `KEEP_CURRENT_RESULT`, or `CLOSE_ALL_RESULTS`. Not all drivers support keeping multiple result sets open simultaneously; check `DatabaseMetaData.supportsMultipleOpenResults()` and the driver documentation before using it. In most business code, **reading and closing each result set before moving on** is simpler.

## 8. Special Case: DML That Both Modifies Data and Returns Rows

If you classify strictly by the `SELECT`/`UPDATE` keyword, an application can choose the wrong method.

### PostgreSQL `RETURNING`

Some database management systems, such as PostgreSQL, support statements like:

```sql
UPDATE products
SET stock = stock - 1
WHERE id = 101 AND stock > 0
RETURNING id, name, stock;
```

This statement **modifies data** but **returns rows**, so `executeQuery()` can be suitable with a supporting driver:

```java
String sql = """
        UPDATE products
        SET stock = stock - 1
        WHERE id = ? AND stock > 0
        RETURNING id, name, stock
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println("Stock after update: "
                    + rs.getInt("stock"));
        } else {
            System.out.println("No rows were updated");
        }
    }
}
```

Here, `executeQuery()` is chosen based on the **returned result type**, even though the statement begins with `UPDATE`. The `RETURNING` syntax is not uniform across all databases; other systems may use `OUTPUT` or other mechanisms, and how the JDBC driver reports results can also differ.

**Note:** `RETURN_GENERATED_KEYS` and `getGeneratedKeys()` are a separate mechanism for retrieving keys generated by write statements. They do not mean every `UPDATE`/`INSERT` will automatically return a `ResultSet` through `executeUpdate()`.

### Retrieving Generated Keys After `executeUpdate()`

```java
String sql = "INSERT INTO products (name, price, stock) VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "Keyboard");
    ps.setBigDecimal(2, new java.math.BigDecimal("450000"));
    ps.setInt(3, 10);

    int inserted = ps.executeUpdate();

    if (inserted == 1) {
        try (ResultSet keys = ps.getGeneratedKeys()) {
            if (keys.next()) {
                System.out.println("New ID: " + keys.getLong(1));
            }
        }
    }
}
```

This example assumes the `products` table has an auto-generated `id` and the driver supports `getGeneratedKeys()`, unlike the schema with `id BIGINT PRIMARY KEY` requiring explicit ID input at the beginning. To run a real example, you need to create a table with an appropriately configured auto-generated column and `import java.sql.Statement;`.

If the database/driver does not support retrieving keys, or the statement does not generate keys, do not assume `keys.next()` will always be `true`.

## 9. Comparing `Statement` and `PreparedStatement` at Execution Time

The three methods belong to the same group, but **their call signatures differ**:

| Object | How SQL Is Provided | Example |
| --- | --- | --- |
| `Statement` | Pass the SQL string in the execution call. | `statement.executeQuery("SELECT ...")` |
| `PreparedStatement` | Pass SQL when calling `prepareStatement(sql)`; bind parameters and then call `executeQuery()`/`executeUpdate()`/`execute()` **without an SQL string**. | `ps.setLong(1, id); ps.executeQuery();` |
| `CallableStatement` | Prepare a stored procedure/function call per driver syntax; bind inputs/outputs and then execute. | `callable.execute();` |

A common mistake:

```java
PreparedStatement ps = connection.prepareStatement(
        "SELECT name FROM products WHERE id = ?");

ps.setLong(1, 101L);

// Do not write: ps.executeQuery("SELECT * FROM products");
// Use:
try (ResultSet rs = ps.executeQuery()) {
    // Read data.
}
```

Even though `PreparedStatement` inherits the `Statement` interface, calling `executeQuery(String)`/`executeUpdate(String)`/`execute(String)` to pass SQL again at invocation time **is not the way to use a prepared `PreparedStatement`**, and per the JDBC contract may throw a `SQLException`.

### Dynamic SQL and SQL Injection

Do not concatenate user input directly into the statement:

```java
// DO NOT USE when userInput is untrusted.
String sql = "SELECT id FROM products WHERE name = '" + userInput + "'";
```

Prefer placeholders:

```java
String sql = "SELECT id FROM products WHERE name = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, userInput);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }
}
```

The `?` placeholder is for **values**, not for replacing SQL keywords or table/column names. If a table or column name genuinely needs to vary with input, you must use an allowlist of permitted names and handle quoting/identifiers according to the database.

## 10. Complete Java Example: The Three Execution Paths

The following example uses PostgreSQL, Java 11+, and the `products` table prepared earlier. It assumes `id = 101` exists. The program will **update real data** in the configured database, so run it only in a learning environment.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class JdbcExecuteMethodsDemo {
    public static void main(String[] args) {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        if (isBlank(url) || isBlank(user) || password == null) {
            System.err.println("Missing JDBC_URL, DB_USER, or DB_PASSWORD");
            return;
        }

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            printProduct(connection, 101L);

            int count = updateStock(connection, 101L, 9);
            System.out.println("UPDATE row count: " + count);

            inspectQueryWithExecute(connection);

        } catch (SQLException error) {
            System.err.println("JDBC error: SQLState="
                    + error.getSQLState()
                    + ", vendorCode=" + error.getErrorCode());
        }
    }

    private static void printProduct(Connection connection, long id)
            throws SQLException {
        String sql = "SELECT name, stock FROM products WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (rs.next()) {
                    System.out.println(rs.getString("name")
                            + ", stock=" + rs.getInt("stock"));
                } else {
                    System.out.println("Product not found");
                }
            }
        }
    }

    private static int updateStock(
            Connection connection, long id, int newStock)
            throws SQLException {
        String sql = "UPDATE products SET stock = ? WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setInt(1, newStock);
            ps.setLong(2, id);

            return ps.executeUpdate();
        }
    }

    private static void inspectQueryWithExecute(Connection connection)
            throws SQLException {
        String sql = "SELECT COUNT(*) AS total FROM products";

        try (Statement statement = connection.createStatement()) {
            boolean isRows = statement.execute(sql);

            if (isRows) {
                try (ResultSet rs = statement.getResultSet()) {
                    if (rs.next()) {
                        System.out.println("Total products: "
                                + rs.getLong("total"));
                    }
                }
            } else {
                System.out.println("Update count: "
                        + statement.getUpdateCount());
            }
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
```

Sample three environment variables:

```text
JDBC_URL=jdbc:postgresql://localhost:5432/appdb
DB_USER=app_user
DB_PASSWORD=<password configured outside source code>
```

Expected behavior when the database has matching data:

- `printProduct` calls `executeQuery()` and reads the `ResultSet`.
- `updateStock` calls `executeUpdate()` and receives the modified row count.
- `inspectQueryWithExecute` calls `execute()`, checks the `boolean`, and then retrieves the `ResultSet` using `getResultSet()`.
- `try-with-resources` closes statements, result sets, and the connection per each block's lifecycle.

Even though the program uses `Statement` for a fixed SQL query in the final step, parts with dynamic data should still use `PreparedStatement` with parameter binding.

## 11. Common Errors and How to Distinguish Them

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| Calling `executeQuery()` on a standard `UPDATE` | Statement does not return a `ResultSet`. | Use `executeUpdate()` if you need an update count. |
| Calling `executeUpdate()` on a `SELECT` | Statement returns a result set. | Use `executeQuery()`. |
| `execute()` returns `false` | First result is not a `ResultSet`; not necessarily an error. | Check `getUpdateCount()`. |
| `executeQuery()` returns an empty result | No rows satisfy the condition. | Check `rs.next()`; do not treat as an SQL error. |
| `executeUpdate()` returns `0` | Either no rows matched or DDL does not return an update count. | Interpret according to the statement and database. |
| `getMoreResults()` returns `false` | Next result may be an update count or results are exhausted. | Check `getUpdateCount()` before concluding. |
| `UPDATE ... RETURNING` handled as a standard update count | SQL actually returns rows. | Use a `ResultSet`-reading API supported by the driver. |
| Syntax error, missing permissions, or constraint violation | Database did not succeed. | Catch `SQLException`, inspect `SQLState` and vendor error code. |
| Reading `ResultSet` after statement/connection closed | Resource lifecycle has ended. | Read inside `try-with-resources`, map to DTO before returning data. |
| Calling `ps.executeQuery("...")` on a prepared statement | Violates the `PreparedStatement` contract. | Prepare SQL once and call `ps.executeQuery()`. |

### Understanding `SQLException`

All three methods can throw `SQLException` due to SQL syntax errors, insufficient privileges, constraint violations, lost connections, or many other causes:

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int affectedRows = ps.executeUpdate();
    System.out.println("Affected: " + affectedRows);
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());
}
```

A `SQLException` is the failure signal of a JDBC operation; `0` or `false` are **valid return values in many situations**. Do not replace exception handling by checking `execute() == false`.

## 12. Relationship with Transactions and Resource Lifecycles

The execution method **does not decide commit or rollback**. That is controlled by `Connection` and the database.

- When `autoCommit = true` (the typical default), each statement is automatically committed per JDBC rules.
- When `autoCommit = false`, statements can belong to the same transaction; the application needs to `commit()` or `rollback()`.
- `SELECT` may hold cursors, locks, or resources depending on how it queries; read through and close `ResultSet` promptly.
- With `UPDATE`/`DELETE`, verify expected row counts and transactions, especially when multiple SQL statements depend on each other.
- DDL may have different commit behavior from DML across databases.

Transaction example using `executeUpdate()` for two operations:

```java
try (Connection connection =
             DriverManager.getConnection(url, user, password)) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement ps = connection.prepareStatement(
                "UPDATE products SET stock = stock - ? "
              + "WHERE id = ? AND stock >= ?")) {
            ps.setInt(1, 2);
            ps.setLong(2, 101);
            ps.setInt(3, 2);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Insufficient stock on source product");
            }
        }

        try (PreparedStatement ps = connection.prepareStatement(
                "UPDATE products SET stock = stock + ? WHERE id = ?")) {
            ps.setInt(1, 2);
            ps.setLong(2, 102);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Target product not found");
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
    }
}
```

This is illustrative code running on a test database. In a production system, appropriate business rules and concurrency management must be added. If `commit()` fails due to a network drop, the transaction state may be uncertain; resolve it according to context rather than assuming rollback is guaranteed to succeed.

Regardless of which execution method is used, always close `ResultSet`, `Statement`/`PreparedStatement`, and `Connection` along ownership boundaries. With a connection pool, calling `close()` typically returns the borrowed connection to the pool.

## 13. Practice Exercises

1. **Reading data:** write `findProductById(long id)` using `PreparedStatement.executeQuery()`. Test both found and not-found cases; explain why an empty `ResultSet` is not an error.
2. **Modifying data:** use `executeUpdate()` to update `price` by `id`, printing `affectedRows`. Try a non-existent `id` and explain the result.
3. **Retrieving auto-generated keys:** create a test table with an auto-generated key, perform an `INSERT`, and call `getGeneratedKeys()`. Compare this approach with PostgreSQL's `RETURNING`.
4. **Understanding `execute()`:** use `statement.execute("SELECT ...")` and read `getResultSet()`. Replace with a regular `UPDATE`, observing the `boolean` and `getUpdateCount()`.
5. **Iterating multiple results:** write a loop handling `getMoreResults()` and `getUpdateCount()`; explain why `getMoreResults() == false` is not enough to conclude results are finished.
6. **SQL injection:** replace string concatenation of `name` with `?` parameter binding, then test a product name containing a single quote.
7. **Transaction:** perform two `UPDATE` statements in the same transaction; force the second to return `0` to test `rollback()`, verifying there are no partial changes.
8. **Reverse classification:** for `SELECT`, `UPDATE`, `CREATE TABLE`, `UPDATE ... RETURNING`, and a stored procedure returning multiple results, determine the appropriate execution method and data to read.

## 14. Self-Check Questions

**Question 1. Does `execute()` returning `false` mean SQL failed?**

No. `false` means the first result is not a `ResultSet`. Check `getUpdateCount()` to see if there is an update count; SQL errors are normally represented by `SQLException`.

**Question 2. Does `executeUpdate()` returning `0` always mean `UPDATE` failed?**

No. There may simply be no rows matching the condition, or the SQL may be DDL that does not return an update count. Interpret according to context.

**Question 3. Will a `SELECT` that finds no records cause `executeQuery()` to return `null`?**

No. Normally it returns a valid `ResultSet` with no rows; `rs.next()` returns `false`.

**Question 4. Why is `getMoreResults()` returning `false` not enough to stop the loop?**

Because the next result may be an update count. Check `getUpdateCount() == -1` before concluding there are no more results.

**Question 5. When an `UPDATE` statement has `RETURNING`, must you use `executeUpdate()`?**

No. If the statement returns rows per the driver, you may need `executeQuery()` or `execute()`, depending on the database.

**Question 6. Does `executeQuery()` on `PreparedStatement` need the SQL string passed again?**

No. SQL was already supplied when creating the `PreparedStatement`; simply bind parameters and call the no-argument `executeQuery()`.

## Takeaways

- **`executeQuery()`** is used when you need to read **a single `ResultSet`**; a result with zero rows is still a successful query.
- **`executeUpdate()`** is used when you need an **update count** or when SQL returns no rows, such as regular DML and some DDL; `0` is not automatically an error.
- **`execute()`** is used when the result type is unknown or the SQL may return multiple results. `true` means the first result is a `ResultSet`; `false` does not mean execution failed.
- Use **`getResultSet()`, `getUpdateCount()`, and `getMoreResults()`** to read and iterate properly through the results produced by `execute()`.
- SQL such as **`UPDATE ... RETURNING`** can return rows even while writing data: choose the method according to the actual result and driver capabilities.
- With **`PreparedStatement`**, SQL is prepared beforehand and calls to `executeQuery()`/`executeUpdate()`/`execute()` normally **take no SQL parameter**.
- Regardless of which method is used, use **`try-with-resources`**, handle `SQLException`, and manage transactions via `Connection`.
