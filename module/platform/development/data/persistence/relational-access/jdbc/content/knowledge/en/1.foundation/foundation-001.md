# What Is JDBC and Which Data Access Problem Does It Solve?

## 1. The Problem: A Java Program Needs to Work with Persistent Data

Imagine a sales application written in Java. When a customer opens a product page, the application must fetch the name, price, and stock quantity from a database. When a customer places an order, the application must record the order and reduce stock. The data needs to survive after the Java process exits, while multiple users can access and update it concurrently.

If products are only stored in program variables, `List`, or `Map`, the data is lost when the application stops and it is very difficult to coordinate across multiple processes. Relational databases such as PostgreSQL, MySQL, or Oracle Database solve storage, querying, constraints, and transactions. However, Java still needs a standard way to **send statements to the database and receive results**.

**JDBC (Java Database Connectivity)** is Java's standard API for that job. JDBC enables a Java program to connect to a database management system, send SQL statements, read results, update data, and control transactions through unified Java types and methods.

For example, an application can use JDBC to:

- Read product details from the `products` table with `SELECT`.
- Insert customers or orders with `INSERT`.
- Update stock quantities with `UPDATE`.
- Delete records when business rules permit with `DELETE`.
- Ensure multiple related updates succeed or fail together using a **transaction**.

JDBC is a **communication layer** between the application and the database—not a database, a database management system, or the SQL language. JDBC also does not design tables on its own or automatically convert every Java object into records; developers still have to define queries and how data is mapped when using JDBC directly.

## 2. Where Does JDBC Sit in Application Architecture?

```mermaid
flowchart LR
    A[Java Application] --> B[JDBC API]
    B --> C[JDBC Driver]
    C --> D[(Relational Database)]
    D --> C
    C --> B
    B --> A
```

Each component in this flow has a distinct responsibility:

| Component | Role |
| --- | --- |
| **Java Application** | Decides which data needs to be read or modified according to business requirements. |
| **JDBC API** | Provides interfaces and classes such as `Connection`, `PreparedStatement`, and `ResultSet` so Java works in a uniform way. |
| **JDBC Driver** | Implements concrete communication with a specific database management system, including the connection protocol and data exchange format. |
| **Database Management System** | Authenticates, executes SQL, stores data, and manages locks, constraints, and transactions. |

The JDBC API primarily resides in the `java.sql` and `javax.sql` packages. The API types are built into Java; however, to connect to PostgreSQL or MySQL, an application typically needs the **appropriate JDBC driver library** on the classpath or module path. Since JDBC 4, drivers support automatic registration when the library is loaded properly, so calling `Class.forName(...)` manually is usually unnecessary.

For instance, a JDBC URL for PostgreSQL looks like:

```text
jdbc:postgresql://localhost:5432/shop_db
```

This URL describes the driver/protocol, host, port, and target database. It does not mean that Java creates or starts PostgreSQL automatically. The database management system must be running, the database must exist, the network must be reachable, and the account must have appropriate permissions.

### What Does JDBC Standardize, and What Still Depends on the DBMS?

A program can call `Connection.prepareStatement(...)`, `PreparedStatement.executeQuery()`, and `ResultSet.next()` across many types of databases. This decouples the Java API from each vendor's proprietary protocol. However, **SQL syntax, data types, transaction features, and error messages can still differ** among PostgreSQL, MySQL, Oracle, or SQL Server. Swapping drivers does not guarantee that every SQL statement will run unchanged on another DBMS.

## 3. Key JDBC Objects

| Object | Primary Responsibility | Key Things to Remember |
| --- | --- | --- |
| `DriverManager` | Finds a matching driver and opens a connection from a JDBC URL. | Convenient for examples and simple tools; does not provide connection pooling itself. |
| `DataSource` | Provides a `Connection` through a configured connection source. | Usually preferred in server applications; can be backed by a connection pool. |
| `Connection` | Represents a JDBC connection session; creates statements and manages transactions. | Must be closed when done or returned to the pool according to its contract. |
| `Statement` | Executes SQL as a plain string. | Do not concatenate user input directly into SQL. |
| `PreparedStatement` | Represents SQL with `?` parameters; supports safe value binding. | Common choice when a statement contains dynamic data. |
| `ResultSet` | Iterates over rows returned by a query. | The cursor starts before the first row; call `next()` before reading. |
| `SQLException` | Represents a JDBC data access error. | Allows inspecting `SQLState`, vendor error code, and the cause chain. |

A typical data-reading workflow consists of: **obtain a connection → prepare SQL → bind parameters → execute → iterate results → close resources**. For multi-step write operations, add starting a transaction, calling `commit` on success, or calling `rollback` on failure.

## 4. Example: Querying Products with JDBC

Suppose the relational database has the following table (illustrative SQL):

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL
);

INSERT INTO products (id, name, price, stock)
VALUES (1, 'Ban phim co', 1250000.00, 15);
```

The application needs to find a product by `id`. Before running the Java code, add the corresponding PostgreSQL driver to the project's dependencies and provide three environment variables: `DB_URL`, `DB_USER`, and `DB_PASSWORD`. For example, `DB_URL=jdbc:postgresql://localhost:5432/shop_db`; never hardcode real passwords directly in source code.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class FindProductExample {
    public static void main(String[] args) throws SQLException {
        String url = requiredEnv("DB_URL");
        String user = requiredEnv("DB_USER");
        String password = requiredEnv("DB_PASSWORD");
        long productId = 1L;

        String sql = "SELECT id, name, price, stock FROM products WHERE id = ?";

        try (Connection connection = DriverManager.getConnection(url, user, password);
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, productId);

            try (ResultSet result = statement.executeQuery()) {
                if (result.next()) {
                    long id = result.getLong("id");
                    String name = result.getString("name");
                    BigDecimal price = result.getBigDecimal("price");
                    int stock = result.getInt("stock");

                    System.out.printf(
                        "id=%d, name=%s, price=%s, stock=%d%n",
                        id, name, price, stock
                    );
                } else {
                    System.out.println("Khong tim thay san pham");
                }
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Thieu bien moi truong: " + name);
        }
        return value;
    }
}
```

When the query returns the inserted row, the corresponding output is:

```text
id=1, name=Ban phim co, price=1250000.00, stock=15
```

Important points in this example:

1. `DriverManager.getConnection(...)` asks the JDBC driver to open a connection to the database server. If the URL or credentials are wrong or the driver is missing, the program cannot connect.
2. The SQL contains `?` as a **placeholder for a value**. `statement.setLong(1, productId)` binds the first parameter; parameter indices in JDBC start at **1**, not 0.
3. `executeQuery()` is used for statements that return a `ResultSet`, such as `SELECT`. `result.next()` moves to the next row and returns `false` when no rows remain.
4. `getLong`, `getString`, `getBigDecimal`, and `getInt` convert data from SQL columns to Java values. `BigDecimal` is more suitable than `double` for monetary data that must preserve decimal precision.
5. **Try-with-resources** automatically closes `ResultSet`, `PreparedStatement`, and `Connection`, even if an error occurs. When using a connection pool, calling `close()` typically means returning the connection to the pool according to the `DataSource` implementation.

In this example, `id`, `name`, `price`, and `stock` are all `NOT NULL`. For nullable columns, handle them appropriately: `getString(...)` can return `null`, whereas primitive getters like `getInt(...)` return `0` for SQL `NULL` and require checking `result.wasNull()` if you need to distinguish `0` from `NULL`.

## 5. Why Do We Need `PreparedStatement`?

Suppose an application looks up an account by username. Concatenating SQL strings from input is dangerous:

```java
// Do not do this when username comes from a user.
String sql = "SELECT id FROM users WHERE username = '" + username + "'";
```

Input containing special characters can alter the structure of the SQL statement, leading to **SQL injection**. Instead, use parameters and let the driver send values through the prepared statement mechanism:

```java
String sql = "SELECT id FROM users WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, username);
    try (ResultSet result = statement.executeQuery()) {
        // Iterate results according to business logic.
    }
}
```

`PreparedStatement` separates parameter data from SQL syntax, helping prevent input data from being interpreted as SQL commands at parameterized positions. It is also convenient for statement reuse. **The `?` placeholder is for values only** and cannot be used to replace table names, column names, or SQL keywords. When column names must be chosen dynamically, the application must validate them against a predefined allowlist.

## 6. How Do Reading and Writing Data Differ?

For standard JDBC usage:

| Requirement | Appropriate Method | Result |
| --- | --- | --- |
| Query rows with `SELECT` | `executeQuery()` | `ResultSet` for iterating over data. |
| Execute `INSERT`, `UPDATE`, `DELETE` | `executeUpdate()` | Number of affected rows; for DDL, the result may be `0`. |
| Execute SQL when the result type is unknown upfront | `execute()` | A `boolean` indicating whether the first result is a `ResultSet`; subsequent results can be retrieved. |

Example of decrementing product stock:

```java
String sql = "UPDATE products SET stock = stock - ? "
           + "WHERE id = ? AND stock >= ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    int quantity = 2;
    long productId = 1L;

    statement.setInt(1, quantity);
    statement.setLong(2, productId);
    statement.setInt(3, quantity);

    int updatedRows = statement.executeUpdate();
    if (updatedRows != 1) {
        throw new SQLException("Khong tim thay san pham hoac khong du ton kho");
    }
}
```

The `stock >= ?` condition allows the database to check stock quantity **directly inside the update operation**, which is safer than reading the stock first and unconditionally writing a new value back. For business operations involving multiple interdependent steps, transactions and appropriate concurrency handling are still required.

## 7. Transactions: When One Business Operation Involves Multiple SQL Statements

Consider transferring 3 units of inventory from warehouse A to warehouse B. The operation has two steps: decrementing warehouse A and incrementing warehouse B. If the decrement succeeds but the increment fails, total stock becomes inconsistent. JDBC lets you manage a **transaction** on a `Connection`:

- By default, many JDBC connections have `autoCommit` enabled: each SQL statement is committed upon completion according to JDBC/driver rules.
- `connection.setAutoCommit(false)` allows grouping multiple statements into an application-controlled transaction.
- `commit()` confirms the changes made in the transaction.
- `rollback()` discards uncommitted changes when an error occurs.

The method below **owns its own connection**, closes it upon completion, and always attempts to roll back when the transaction fails:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class StockTransferExample {
    public static void transfer(String url, String user, String password,
                                long fromId, long toId, int quantity)
            throws SQLException {
        if (quantity <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Du lieu chuyen kho khong hop le");
        }

        String subtractSql = "UPDATE products SET stock = stock - ? "
                           + "WHERE id = ? AND stock >= ?";
        String addSql = "UPDATE products SET stock = stock + ? WHERE id = ?";

        try (Connection connection = DriverManager.getConnection(url, user, password)) {
            connection.setAutoCommit(false);
            try (PreparedStatement subtract = connection.prepareStatement(subtractSql);
                 PreparedStatement add = connection.prepareStatement(addSql)) {

                subtract.setInt(1, quantity);
                subtract.setLong(2, fromId);
                subtract.setInt(3, quantity);
                if (subtract.executeUpdate() != 1) {
                    throw new SQLException("Kho nguon khong ton tai hoac thieu hang");
                }

                add.setInt(1, quantity);
                add.setLong(2, toId);
                if (add.executeUpdate() != 1) {
                    throw new SQLException("Kho dich khong ton tai");
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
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

In this example, if warehouse B does not exist, the second statement affects 0 rows, the method throws an error, and the decrement in warehouse A is rolled back as well. If both updates succeed, `commit()` confirms them together. This is the benefit of **atomicity** in relational database transactions.

Transactions also involve **isolation**, which governs how concurrent transactions see each other's changes. JDBC defines levels such as `TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, and `TRANSACTION_SERIALIZABLE`, though supported levels and enforcement behavior depend on the DBMS. For complex concurrency requirements, you must also analyze locking, constraints, isolation levels, and retries on conflict. Calling `commit`/`rollback` alone does not solve every data race.

## 8. What Does JDBC Solve, and What Must the Application Still Handle?

| Concern | What JDBC Supports | What the Application or DBMS Is Responsible For |
| --- | --- | --- |
| Connections | Standard API to open/close connections. | Suitable driver, URL configuration, network, accounts, and access permissions. |
| Sending queries | Executes SQL and receives results through Java objects. | Writing valid SQL matching the schema and SQL dialect in use. |
| Preventing SQL injection | Binding values with `PreparedStatement`. | Never concatenating input into SQL structure; controlling dynamic table/column names. |
| Data mapping | `ResultSet` getters read SQL values into Java types. | Selecting columns, handling `NULL`, creating domain/DTO objects, and validating data. |
| Transactions | `setAutoCommit`, `commit`, `rollback`, isolation configuration. | Defining business boundaries, handling concurrency, and error recovery. |
| Performance | Prepared statements, batch API, and metadata. | Index design, SQL tuning, connection pooling, query count, and performance measurement. |

Important practices for production deployments:

- **Use `DataSource` and a connection pool** in high-request applications to avoid the cost of repeatedly opening physical connections. Pooling is provided by a `DataSource` implementation or external library, not by `DriverManager` itself.
- **Bound resources**: close `ResultSet`, `Statement`, and `Connection`; configure appropriate timeouts, and do not hold transactions open while waiting on user input or slow external services unnecessarily.
- **Avoid indiscriminate `SELECT *`**: select only required columns; use pagination for large datasets, batch writes for multiple rows, and monitor query counts to avoid repeated queries.
- **Handle errors with context**: `SQLException` provides `getSQLState()`, `getErrorCode()`, and `getNextException()`. Log relevant technical details while avoiding leaking passwords, sensitive connection strings, or user data.
- **Respect database constraints**: primary keys, foreign keys, `UNIQUE`, `NOT NULL`, and other checks protect data integrity when multiple writers exist.

## 9. Distinguishing JDBC from JPA, ORM, and Data Access Frameworks

JDBC is a direct-level API: developers write SQL, set parameters, process `ResultSet`, and manage resources. **JPA** is a persistence mapping and entity management specification, commonly backed by an ORM implementation such as Hibernate. Frameworks like Spring JDBC (`JdbcTemplate`) reduce boilerplate when working with SQL and JDBC; Spring Data JPA supports data access via the repository model and JPA.

| Approach | Primarily Works With | Strengths | Trade-offs |
| --- | --- | --- | --- |
| Direct JDBC | `Connection`, SQL, `PreparedStatement`, `ResultSet` | Every SQL statement and resource lifecycle is explicit. | Requires more code to handle connections, results, and errors. |
| Spring JDBC | SQL and framework-provided callbacks/mappers | Less boilerplate while retaining full SQL control. | Requires learning the framework's API and configuration. |
| JPA/ORM | Entities, relationships, and persistence context | Convenient for rich domain models and entity lifecycle management. | Requires understanding generated SQL, mappings, relationship loading, and transactions to avoid performance bugs. |

These mechanisms are not mutually exclusive: many frameworks use JDBC under the hood at the database access layer. Learning JDBC helps you understand connections, queries, transactions, and errors that higher-level frameworks may partially abstract away.

## 10. Self-Check Questions

1. **How does JDBC differ from a database?** JDBC provides the API from Java to the database; the database stores data and executes queries.
2. **Why is a driver needed?** The driver implements the actual communication with a specific DBMS, whereas JDBC defines the common API.
3. **When should you use `executeQuery()` vs. `executeUpdate()`?** Use `executeQuery()` to receive a `ResultSet` from a query; use `executeUpdate()` for data-modifying statements to receive the affected row count.
4. **Why use `?` instead of concatenating user strings?** Parameters keep input values separate from SQL syntax, reducing the risk of SQL injection.
5. **Why does transferring stock between two warehouses require a transaction?** Both updates must commit together or roll back together to prevent inconsistent inventory.

**Mini exercise:** Using the `products` table, write a JDBC method that finds products where `price <= ?` and `stock > 0`, ordered by ascending price. Use `PreparedStatement`, a `BigDecimal` parameter, `ResultSet` to map each row, and try-with-resources to close resources. Then explain what happens when the query returns no rows and how you would inspect connection errors.

At the foundational level, the most important takeaway is understanding the path of a data operation: **Java calls the JDBC API → the driver communicates with the DBMS → SQL executes → results return to Java**. From there, safe querying, transaction management, connection pooling, and persistence frameworks all have a clear foundation.
