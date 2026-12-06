# Distinguishing Queries, Updates, and Administrative Operations in JDBC

When starting to program with **JDBC (Java Database Connectivity)** to access a relational database from Java, learners often notice many SQL statements are sent through `Statement` or `PreparedStatement`. However, not every SQL statement has the same purpose or the same result shape.

- **Queries** typically retrieve data for the program to read and process.
- **Data updates** insert, modify, or delete stored records.
- **Schema, privilege, and transaction administration** alters how the database is structured, accessed, or operated.

Distinguishing these categories helps you pick the right JDBC method, handle returned results properly, manage transactions, grant appropriate privileges, and avoid accidentally running a data-altering operation.

## 1. Three Questions to Answer Before Sending SQL

Before writing JDBC code, ask yourself:

1. **What is the SQL's purpose?** Reading data, modifying rows, or changing structure/permissions?
2. **What result does the driver return?** A set of rows (`ResultSet`), an affected row count (update count), or no result?
3. **Does it have lasting side effects or require a transaction?** Does the statement mutate data, create/drop objects, acquire locks, or require commit/rollback?

The first two questions are closely related, yet **not identical**. For instance, `UPDATE ... RETURNING` in some databases both modifies data and returns rows. Therefore, you cannot choose a JDBC method solely by checking whether the SQL starts with `UPDATE` or `SELECT`.

### Orientation Flowchart

```mermaid
flowchart TD
    A[Application needs a SQL operation] --> B{Primary purpose?}
    B -->|Read data| C[SELECT and similar queries]
    B -->|Modify records| D[INSERT / UPDATE / DELETE / MERGE]
    B -->|Manage structure or privileges| E[CREATE / ALTER / DROP / GRANT / REVOKE]
    C --> F{Has ResultSet?}
    D --> F
    E --> F
    F -->|Yes| G[Read and close ResultSet]
    F -->|No, has update count| H[Check affected count]
    F -->|No result| I[Check success or SQLException]
```

This diagram illustrates **JDBC result types**, not a rule that every SQL statement in a group always takes the same branch.

## 2. Recognizing SQL Statement Categories

Textbooks categorize SQL in various ways. The most common is:

| Group | Purpose | Typical Statements | Example |
| --- | --- | --- | --- |
| **Query (DQL)** | Read or search data. | `SELECT` | `SELECT id, name FROM products` |
| **Data Manipulation (DML)** | Insert, update, delete rows. | `INSERT`, `UPDATE`, `DELETE`, `MERGE` | `UPDATE products SET stock = 8 WHERE id = 10` |
| **Data Definition (DDL)** | Create, alter, drop object structures. | `CREATE`, `ALTER`, `DROP`, `TRUNCATE` | `CREATE TABLE products (...)` |
| **Data Control (DCL)** | Grant or revoke access privileges. | `GRANT`, `REVOKE` | `GRANT SELECT ON products TO report_user` |
| **Transaction Control (TCL)** | Confirm, undo, coordinate transactions. | `COMMIT`, `ROLLBACK`, `SAVEPOINT` | `ROLLBACK` |

The acronyms **DQL, DML, DDL, DCL, TCL** are pedagogical labels. Some references group `SELECT` under DML; some DBMSs add extra categories or syntax. When writing JDBC, what actually decides your code is **the SQL statement's function and the JDBC driver's result contract**.

In this lesson, "administrative operations" primarily cover DDL, DCL, and transaction control statements. Real database administration also includes backups, statistics analysis, maintenance, user management, and replication; many of those require dedicated tools or DBMS-specific syntax.

## 3. Queries: Reading Data and Handling `ResultSet`

The most common query is `SELECT`:

```sql
SELECT id, name, price, stock
FROM products
WHERE stock > 0
ORDER BY name;
```

The result is typically a logical table of columns and rows. JDBC represents this row set via `java.sql.ResultSet`.

### Using `executeQuery()` for Statements Returning a `ResultSet`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductQueries {
    public static void printAvailableProducts(Connection connection)
            throws SQLException {
        String sql = """
                SELECT id, name, price, stock
                FROM products
                WHERE stock > ?
                ORDER BY name
                """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, 0);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    long id = rows.getLong("id");
                    String name = rows.getString("name");
                    java.math.BigDecimal price = rows.getBigDecimal("price");
                    int stock = rows.getInt("stock");

                    System.out.printf(
                            "id=%d, name=%s, price=%s, stock=%d%n",
                            id, name, price, stock
                    );
                }
            }
        }
    }
}
```

This example uses **Java 15 or newer** for text blocks (`"""`); on older Java versions, use regular concatenated strings. The `products` table and columns must exist, and the driver must support the SQL types used.

How to read a `ResultSet`:

1. Call `statement.executeQuery()` to send the SQL and receive a `ResultSet`.
2. Call `rows.next()` to advance to the next row; it returns `false` when no rows remain.
3. Use `getLong()`, `getString()`, `getBigDecimal()`, or matching getters to retrieve each column's value.
4. Close `ResultSet`, `PreparedStatement`, and `Connection` properly using `try-with-resources`.

**An empty result is still a successful query.** If no products are in stock, the `while (rows.next())` loop simply does not execute. Do not confuse returning 0 rows with a SQL error.

### Queries Are Not Necessarily Harmless

`SELECT` usually does not modify rows, but database-dependent exceptions exist:

- `SELECT ... FOR UPDATE` can lock read rows for the duration of a transaction.
- A function called inside `SELECT` may have side effects if permitted by the DBMS.
- `SELECT` consumes CPU, I/O, and memory and can create significant load even without modifying data.

Always evaluate **permissions, transactions, and resources** when designing queries.

## 4. Data Updates: Inserting, Modifying, and Deleting Rows

For ordinary DML statements, the program needs to know how many rows were affected:

```sql
-- Insert a product
INSERT INTO products (id, name, price, stock)
VALUES (101, 'Bàn phím', 450000, 15);

-- Update stock quantity
UPDATE products
SET stock = 12
WHERE id = 101;

-- Delete a product
DELETE FROM products
WHERE id = 101;
```

These three commands change stored state. In JDBC, they are typically sent via `executeUpdate()`.

### Using `executeUpdate()` and Checking the Update Count

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryUpdates {
    public static boolean sellOneUnit(Connection connection, long productId)
            throws SQLException {
        String sql = """
                UPDATE products
                SET stock = stock - 1
                WHERE id = ? AND stock > 0
                """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, productId);
            int affectedRows = statement.executeUpdate();

            if (affectedRows > 1) {
                throw new SQLException(
                        "More rows updated than expected: " + affectedRows
                );
            }

            return affectedRows == 1;
        }
    }
}
```

The `stock > 0` condition lets the database decrement stock in a statement that is atomic at the SQL statement level; the application does not need to read stock first and subtract in two separate steps. Outcomes:

- `1`: one matching row was updated.
- `0`: no row matched both `id` and `stock > 0`.
- `> 1`: if `id` is designed as a unique key, this signals a problem needing investigation.

`executeUpdate()` returns an **`int`**, normally the row count affected by a DML command; for SQL statements returning nothing (such as some DDL commands), JDBC specifies it can return `0`. With update counts, whether the count reflects "rows matching the condition" vs. "rows whose values actually changed" can also depend on the database/driver, so check your DBMS documentation when exact semantics matter.

If an operation could affect more than 2,147,483,647 rows, `executeLargeUpdate()` returns a `long` (JDBC 4.2+), avoiding `int` overflow. For typical tasks, `executeUpdate()` is sufficient.

### Example: `INSERT` and Retrieving Generated Keys

Many tables have primary key columns automatically generated by the database. JDBC lets you request the generated keys from the driver:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class ProductInserts {
    public static Long addProduct(Connection connection, String name)
            throws SQLException {
        String sql = "INSERT INTO products (name, price, stock) VALUES (?, ?, ?)";

        try (PreparedStatement statement = connection.prepareStatement(
                sql, Statement.RETURN_GENERATED_KEYS)) {
            statement.setString(1, name);
            statement.setBigDecimal(2, new java.math.BigDecimal("199000"));
            statement.setInt(3, 5);

            int affected = statement.executeUpdate();
            if (affected != 1) {
                throw new SQLException("INSERT did not create exactly one row");
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                return keys.next() ? keys.getLong(1) : null;
            }
        }
    }
}
```

This example assumes the `products` table has an auto-generated `id` column and the driver supports returning keys. `getGeneratedKeys()` may return an empty row set or be unsupported depending on the driver and SQL statement; applications should define explicit fallback handling rather than blindly assuming a key is always returned.

### `UPDATE`/`DELETE` Need `WHERE` When Targeting Partial Data

Compare:

```sql
UPDATE products SET stock = 0 WHERE id = 101;

-- This statement affects every row because there is no filter condition:
UPDATE products SET stock = 0;
```

Because DML statements can affect many rows, always verify the `WHERE` predicate and expected row count. Important updates also need transactions and appropriate verification checks.

## 5. Data Definition Operations (DDL)

DDL modifies the database **schema** or objects: tables, columns, indexes, constraints, views, and other DBMS-specific objects.

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL
);

ALTER TABLE products
ADD COLUMN sku VARCHAR(50);

DROP TABLE products;
```

`CREATE TABLE` creates a new table; `ALTER TABLE` modifies structure; `DROP TABLE` removes the object and can discard associated data. The snippet above only illustrates syntax—**do not run it sequentially against a database holding data you want to keep**, because the final command drops the table.

### Running DDL via JDBC

DDL commands that return no rows can be executed via `Statement.executeUpdate(...)`:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

public final class SchemaChanges {
    public static void createAuditTable(Connection connection)
            throws SQLException {
        String ddl = """
                CREATE TABLE audit_events (
                    id BIGINT PRIMARY KEY,
                    message VARCHAR(500) NOT NULL
                )
                """;

        try (Statement statement = connection.createStatement()) {
            statement.executeUpdate(ddl);
        }
    }
}
```

Before running this, the account must have the necessary privileges and `audit_events` must not already exist. For DDL that returns no affected row count, `executeUpdate()` normally returns `0`; **`0` does not mean "0 tables created" or that the operation failed**. If execution fails, JDBC normally throws `SQLException`.

DDL is heavily DBMS-dependent:

- `CREATE INDEX`, `TRUNCATE`, `ALTER COLUMN`, and data types can differ.
- Some databases allow rolling back many DDL operations; certain commands or DBMSs perform an **implicit commit** or do not support transactions on DDL the same way as DML.
- Schema changes can acquire locks, slow down running queries, or break active application assumptions.

Consequently, production schema changes are typically managed through versioned, audited **database migration** workflows rather than executing `DROP`/`ALTER` inside request-handling paths.

## 6. Access Control and Transaction Control

### 6.1. DCL: Granting and Revoking Privileges

Common example:

```sql
GRANT SELECT ON products TO report_user;
REVOKE SELECT ON products FROM report_user;
```

These commands change **who is allowed to perform which operations** on database objects. Role names, `GRANT`/`REVOKE` syntax, supported privileges, and rules differ across DBMSs. A read-only account cannot arbitrarily grant privileges to others.

Follow the **least privilege** principle: read-only accounts only need `SELECT`; application service accounts need only required `INSERT`/`UPDATE`/`DELETE`; migration accounts hold schema-modification privileges. Avoid using full admin credentials for everyday JDBC application calls unless strictly required.

### 6.2. TCL: Transactions Coordinating Multiple Data Commands

Consider transferring stock from warehouse A to warehouse B, which requires updating two inventory counts together. If only one update succeeds, data becomes inconsistent. In JDBC, transactions are usually managed through **`Connection` methods** rather than sending raw `COMMIT`/`ROLLBACK` SQL strings directly.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferStock {
    public static void transfer(
            String url, String user, String password,
            long fromProductId, long toProductId, int quantity)
            throws SQLException {

        if (quantity <= 0 || fromProductId == toProductId) {
            throw new IllegalArgumentException("Invalid transfer transaction");
        }

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            connection.setAutoCommit(false);

            try {
                int sourceRows;
                try (PreparedStatement source = connection.prepareStatement(
                        "UPDATE products SET stock = stock - ? " +
                        "WHERE id = ? AND stock >= ?")) {
                    source.setInt(1, quantity);
                    source.setLong(2, fromProductId);
                    source.setInt(3, quantity);
                    sourceRows = source.executeUpdate();
                }

                if (sourceRows != 1) {
                    throw new SQLException("Insufficient stock at source or product not found");
                }

                int destinationRows;
                try (PreparedStatement destination = connection.prepareStatement(
                        "UPDATE products SET stock = stock + ? WHERE id = ?")) {
                    destination.setInt(1, quantity);
                    destination.setLong(2, toProductId);
                    destinationRows = destination.executeUpdate();
                }

                if (destinationRows != 1) {
                    throw new SQLException("Destination product not found");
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
    }
}
```

This example assumes `products.id` is unique, tables and columns exist, and the database supports transactions; production scenarios also need an appropriate transaction isolation level. Both `UPDATE` commands share one `Connection` and call `commit()` only if both succeed; on `SQLException`, the code attempts `rollback()` to undo uncommitted updates.

Key rules for JDBC transactions:

- By default, a new JDBC connection has `autoCommit = true`: each statement commits automatically under JDBC rules.
- `setAutoCommit(false)` lets the application explicitly group multiple statements into one transaction.
- `commit()` confirms changes; `rollback()` discards uncommitted changes in the transaction.
- `setSavepoint()` and `rollback(savepoint)` support partial rollbacks when allowed by the database and driver.
- Never assume closing a connection with an open transaction always rolls back as desired; handle commit/rollback explicitly.
- When using a connection pool, manage connection transaction state before returning it to the pool; pool libraries often reset state, yet the application remains responsible for properly concluding transactions.

For DDL or vendor-specific admin commands, check database documentation on transactional behavior rather than blindly applying DML rules.

## 7. Choosing the Right SQL Execution Method in JDBC

Here is an important reference table:

| JDBC API | Contract Return Type | Typically Used For |
| --- | --- | --- |
| `executeQuery()` | A `ResultSet`. | `SELECT` or SQL supported by the driver to return a row set. |
| `executeUpdate()` | `int` update count, or `0` if the statement returns no update count. | Standard `INSERT`, `UPDATE`, `DELETE`; many DDL commands. |
| `executeLargeUpdate()` | `long` update count. | Updates that may affect more rows than `int` can hold. |
| `execute()` | `boolean` indicating whether the **first result** is a `ResultSet`. | SQL with unknown result shape upfront; stored procedures or multi-result statements. |
| `executeBatch()` | `int[]` array of update counts/statuses per batched command. | Batched write operations; not used for reading individual `ResultSet`s like regular queries. |

### Why `execute()` Return Values Are Easily Misunderstood

`execute()` **does not return "true if the SQL succeeded"**:

- `true` means the **first result** is a `ResultSet`.
- `false` means the first result is an **update count or there is no result**.
- SQL errors are normally reported via `SQLException`.

Example when you do not know ahead of time what result shape the driver returns:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class GenericExecution {
    public static void executeAndInspect(Connection connection, String sql)
            throws SQLException {

        try (Statement statement = connection.createStatement()) {
            boolean hasResultSet = statement.execute(sql);

            while (true) {
                if (hasResultSet) {
                    try (ResultSet result = statement.getResultSet()) {
                        while (result.next()) {
                            // Process each row per expected metadata/format.
                        }
                    }
                } else {
                    int updateCount = statement.getUpdateCount();
                    if (updateCount == -1) {
                        break; // No more results.
                    }

                    System.out.println("Update count: " + updateCount);
                }

                hasResultSet = statement.getMoreResults();
            }
        }
    }
}
```

Note: this illustrative method accepts `sql` from the caller. **Never pass raw SQL built from untrusted input** into `Statement`. For user-supplied values, prefer `PreparedStatement` with `?` placeholders. Handling multiple results must also follow driver capabilities and the statement/procedure contract.

### When SQL Syntax Both Modifies Data and Returns Rows

Some databases support syntax like PostgreSQL's:

```sql
UPDATE products
SET stock = stock - 1
WHERE id = 101 AND stock > 0
RETURNING id, stock;
```

This is **data-modifying DML** that produces a **row-based result**. Depending on how the driver supports the result shape, you may need `executeQuery()` or `execute()` to read the `ResultSet`, rather than calling `executeUpdate()` like a plain `UPDATE`. `RETURNING` syntax and driver handling vary across database systems.

Similarly, a stored procedure can return multiple result sets, update counts, or output parameters. In those cases, `CallableStatement`, `execute()`, and multi-result iteration APIs are typically appropriate.

**Rule of thumb for picking the API:** look at what the SQL statement actually returns—**rows**, **an affected count**, or **multiple result types**—rather than looking solely at the first keyword.

## 8. Complete Example from Connection to Query and Update

Suppose the application uses a database with this table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL
);
```

Ensure the JDBC driver is on the runtime classpath and set the environment variables:

```text
JDBC_URL=jdbc:postgresql://localhost:5432/appdb
DB_USER=app_user
DB_PASSWORD=<password supplied via environment configuration>
```

Java 11+ example using `PreparedStatement` to distinguish read and write operations:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcReadWriteDemo {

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

            showProduct(connection, 101L);
            boolean sold = sellOne(connection, 101L);
            System.out.println("Sold one unit successfully: " + sold);
            showProduct(connection, 101L);

        } catch (SQLException error) {
            System.err.printf(
                    "JDBC error: SQLState=%s, vendorCode=%d%n",
                    error.getSQLState(), error.getErrorCode()
            );
        }
    }

    private static void showProduct(Connection connection, long id)
            throws SQLException {

        String sql = "SELECT name, stock FROM products WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rows = statement.executeQuery()) {
                if (rows.next()) {
                    System.out.printf(
                            "%s has %d units remaining%n",
                            rows.getString("name"), rows.getInt("stock")
                    );
                } else {
                    System.out.println("No product found with id=" + id);
                }
            }
        }
    }

    private static boolean sellOne(Connection connection, long id)
            throws SQLException {

        String sql = "UPDATE products SET stock = stock - 1 "
                   + "WHERE id = ? AND stock > 0";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            int affectedRows = statement.executeUpdate();
            return affectedRows == 1;
        }
    }

    private static boolean isBlank(String text) {
        return text == null || text.trim().isEmpty();
    }
}
```

The program performs these steps:

1. Opens a `Connection` to the database via `DriverManager`.
2. Runs `SELECT` via `executeQuery()` and reads the row from `ResultSet`.
3. Runs `UPDATE` via `executeUpdate()` and interprets the affected row count.
4. Runs `SELECT` again to observe the updated state.
5. Automatically closes JDBC resources with `try-with-resources`.

This example assumes a record `id = 101` with `stock > 0` already exists. The program does not seed sample data, does not require schema-modification privileges, and **will actually modify stock data** if the condition matches. Test it on a dedicated learning database.

With default `autoCommit`, the `UPDATE` usually commits automatically. If you need to coordinate multiple writes that must not be split, switch to an explicitly managed transaction as shown earlier. The two `SELECT` calls here merely demonstrate JDBC usage; they do not by themselves prevent concurrent updates from another connection in between.

## 9. Security, Permissions, and Common Errors

### Preventing SQL Injection

Here is the dangerous approach of concatenating user data directly into SQL:

```java
// Never use with untrusted input:
String sql = "SELECT * FROM products WHERE name = '" + userInput + "'";
```

An attacker can inject SQL syntax that alters the query predicate or causes unintended behavior. Instead:

```java
String sql = "SELECT id, name FROM products WHERE name = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, userInput);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id") + ": "
                    + rows.getString("name"));
        }
    }
}
```

The `?` placeholder is for **data values** (literals/parameters) and cannot arbitrarily substitute for table names, column names, SQL keywords, or full DDL statements. Dynamic object names must come from an explicit allowlist and follow the DBMS's identifier rules; never interpolate arbitrary user strings into table or column names.

### JDBC Accounts Need Proper Privilege Separation

| Task Type | Example Required Privileges | Notes |
| --- | --- | --- |
| Read-only reports | `SELECT` on relevant tables/views. | Do not grant table-modification privileges unnecessarily. |
| Write business logic | `INSERT`, `UPDATE`, or `DELETE` within required scope. | Restrict both target objects and operations. |
| Migrations | Appropriate `CREATE`/`ALTER`/`DROP` privileges. | Separate from ordinary runtime accounts whenever possible. |
| Privilege administration | Role/privilege grant and revoke rights per DB system. | Strictly controlled; audit when appropriate. |

### JDBC Errors Can Occur Across Every Category

- **Queries:** missing table/column, lacking `SELECT` privilege, SQL syntax errors, timeouts, type conversion failures.
- **Updates:** primary/foreign key violations, `NOT NULL`/`CHECK` violations, lacking write privileges, deadlocks, or transaction errors.
- **DDL:** object already exists, dependent objects exist, insufficient admin privileges, or unsupported syntax.
- **DCL:** missing grant privileges or nonexistent role/user.
- **TCL:** invalid transaction state, transaction marked failed, or dropped connection.

Both `executeQuery()` and `executeUpdate()` can throw `SQLException`. Inspect `error.getSQLState()`, `error.getErrorCode()`, and database documentation when diagnosing issues; never assume error codes are identical across PostgreSQL, MySQL, Oracle, SQL Server, and other drivers.

## 10. Quick Reference Table for Choosing Handling Approaches

| Business Requirement | Example SQL | Expected Result Shape | Typical JDBC Call |
| --- | --- | --- | --- |
| Find product by ID | `SELECT ... WHERE id = ?` | 0 or 1 row. | `executeQuery()`, read `ResultSet`. |
| List products | `SELECT ... ORDER BY ...` | 0 to many rows. | `executeQuery()`, loop `ResultSet.next()`. |
| Insert product | `INSERT INTO ... VALUES (?, ...)` | Inserted row count, optionally with generated key. | `executeUpdate()` and optionally `getGeneratedKeys()`. |
| Deduct stock | `UPDATE ... WHERE ...` | Update count. | `executeUpdate()`, check row count. |
| Delete record | `DELETE ... WHERE ...` | Update count. | `executeUpdate()`. |
| Create table | `CREATE TABLE ...` | Normally no row set. | `executeUpdate()` or `execute()` depending on driver. |
| Grant privileges | `GRANT ...` | Normally does not return a row set. | Per driver docs; `execute()` fits when result type is uncertain. |
| Finish transaction | `COMMIT`/`ROLLBACK` | Confirm/undo changes. | `Connection.commit()`/`rollback()`. |
| Update and return rows | `UPDATE ... RETURNING ...` | Row set if supported by driver. | `executeQuery()` or `execute()` depending on driver. |
| Procedure returning multiple results | `CALL ...` or vendor syntax. | Multiple update counts/result sets/outputs. | `CallableStatement.execute()` and process all results. |

When an API does not match the result shape returned by a SQL statement, the JDBC driver may throw `SQLException`. No universal rule such as "every `SELECT` is always side-effect-free" or "every `UPDATE` returns only a row count" holds across every DBMS.

## 11. Practice Exercises

1. **Classify commands:** given `SELECT * FROM products`, `DELETE FROM products WHERE id = 5`, `ALTER TABLE products ADD COLUMN sku VARCHAR(50)`, `GRANT SELECT ON products TO report_user`, and `ROLLBACK`, state each statement's purpose under DQL/DML/DDL/DCL/TCL.
2. **Predict results:** what does `ResultSet.next()` return for a `SELECT` with no matching rows? What update count might `UPDATE products SET stock = 5 WHERE id = -1` return?
3. **Choose JDBC APIs:** write a method reading `name` by `id` via `executeQuery()` and a method updating `price` by `id` via `executeUpdate()`. Use `PreparedStatement` for all parameters.
4. **Test transactions:** execute two `UPDATE` statements on the same `Connection` with `autoCommit(false)`. Intentionally make the second fail, call `rollback()`, and verify the data remains unchanged.
5. **Assess DDL risk:** explain why `DROP TABLE products` should never run inside an order-processing API, and who should hold schema-change privileges.
6. **Read unusual results:** analyze why `execute()` returning `false` does not prove the SQL failed. Inspect `getUpdateCount()` and `getMoreResults()` for handling multiple results.

### Self-Check Questions

**How do `executeQuery()` and `executeUpdate()` differ?** The former expects a `ResultSet`; the latter expects an update count or no row set. **Does `execute()` returning `true` mean the SQL succeeded?** No; it means the first result is a `ResultSet`. **Is a `SELECT` query always free of system impact?** No; it can consume resources, acquire locks, or invoke functions with side effects depending on the database.

## Key Takeaways

- Classify SQL by **purpose**: reading data (queries), modifying rows (DML), managing structure (DDL), privileges (DCL), and transactions (TCL).
- Classify **JDBC result shapes** separately: `ResultSet`, update count, or no result; some statements produce multiple result types.
- `executeQuery()` is normally used when statements return rows; `executeUpdate()` is normally used for DML and some DDL; `execute()` handles flexible or multi-result cases.
- Use `PreparedStatement` and `?` parameters for external values; check update counts, close resources, and handle `SQLException` properly.
- Write operations require transaction awareness; schema changes and privilege grants require appropriate accounts, impact control, and understanding of DBMS-specific rules.
