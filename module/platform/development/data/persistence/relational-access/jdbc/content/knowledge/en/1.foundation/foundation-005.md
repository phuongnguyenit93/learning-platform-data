# Processing Flow from Opening a Connection to Reading Results and Releasing Resources in JDBC

## 1. Overview of a JDBC Database Access Flow

**JDBC (Java Database Connectivity)** is the standard API for Java applications to communicate with relational databases: opening connections, sending SQL statements, receiving results, and managing resources. In the **Foundation** chapter, understanding this entire processing flow helps you write correct, maintainable data access code and avoid connection leaks.

A typical **data-reading** flow can be represented as follows:

~~~mermaid
flowchart TD
    A["Application needs to read data"] --> B["Obtain Connection"]
    B --> C["Create PreparedStatement"]
    C --> D["Bind parameters to SQL statement"]
    D --> E["executeQuery()"]
    E --> F["Receive ResultSet"]
    F --> G{"resultSet.next()?"}
    G -->|Yes| H["Read columns and map to Java object"]
    H --> G
    G -->|No| I["Close ResultSet"]
    I --> J["Close PreparedStatement"]
    J --> K["Close/return Connection"]
    K --> L["Return data to caller"]
~~~

The three objects that appear most frequently are:

| Object | Role | Key Points |
| --- | --- | --- |
| `Connection` | Represents a JDBC working session with the database | Creates `PreparedStatement`, holds transaction state, must be closed/returned to the pool on time. |
| `PreparedStatement` | A prepared SQL statement that may contain `?` parameters | Uses `setXxx()` to pass values; executes via `executeQuery()` or `executeUpdate()`. |
| `ResultSet` | Tabular/cursor result returned after executing a query | Iterated with `next()`, values read via `getXxx()`, must be closed when finished. |

**Resource ownership principle:** whichever method or layer obtains a `Connection` is generally responsible for ending its lifecycle. If a DAO only **receives** a `Connection` from a service managing a transaction, the DAO should not close that connection itself; the DAO must still close the `Statement` and `ResultSet` objects it creates.

## 2. Step 1 — Obtaining a Database Connection

You can obtain a connection directly via `DriverManager` or through a `DataSource`:

~~~java
// Option A: direct connection; URL is an example for PostgreSQL.
String url = "jdbc:postgresql://localhost:5432/shop";
try (Connection connection =
         DriverManager.getConnection(url, username, password)) {
    // JDBC operations here.
}
~~~

`DriverManager.getConnection(...)` requires the corresponding JDBC driver on the classpath/module path and a JDBC URL matching the driver's format. Modern drivers usually auto-register via JDBC's service provider mechanism; you do not need to write `Class.forName("...Driver")` by default in every project.

In applications handling many requests, `DataSource` is usually preferred because it simplifies connection configuration and integrates with a connection pool:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public void work(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        // Use connection within the try block.
    } // close() is called automatically.
}
~~~

`DataSource` is configured outside the example (by a container, framework, or pool library). With a pool, `Connection.close()` **usually returns the connection to the pool**, rather than necessarily closing the physical socket; therefore, closing the connection remains mandatory so the pool can reuse resources.

### What Happens When Acquiring a Connection?

A call to `getConnection()` may involve borrowing a connection from a pool or opening a new session with the DBMS, authenticating, initializing session state, and verifying connectivity. The operation can fail due to a wrong URL, invalid credentials, network failure, an inactive DBMS, or an exhausted pool.

Avoid storing a `Connection` in a `static` field for arbitrary reuse across multiple threads. A connection holds transaction state, active statements, and open resources; uncontrolled sharing easily leads to accidental closes or unintended commits/rollbacks. Normally each unit of business work borrows a connection only for as long as needed.

## 3. Step 2 — Preparing SQL and Binding Parameters

`Connection` creates a `Statement`, `PreparedStatement`, or `CallableStatement`. For queries with input data, start with `PreparedStatement`:

~~~java
String sql = """
    SELECT id, name, price, stock_quantity
    FROM product
    WHERE id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 42L);
    // Execute the statement in the next step.
}
~~~

In the Java syntax above, text blocks `"""` require Java 15 or newer; if using an older Java version, simply replace them with regular concatenated strings. The `?` mark is a **placeholder** for a SQL *value*; JDBC parameters are 1-indexed, so `setLong(1, 42L)` sets the value for the first placeholder.

Common value-binding methods:

| Java Value | Commonly Used Method |
| --- | --- |
| `long`, `int` | `setLong(index, value)`, `setInt(index, value)` |
| `String` | `setString(index, value)` |
| `BigDecimal` | `setBigDecimal(index, value)` |
| `boolean` | `setBoolean(index, value)` |
| `LocalDate` | `setObject(index, date)` when the driver supports JDBC 4.2 |
| Typed SQL `NULL` | `setNull(index, java.sql.Types.INTEGER)`, or appropriate SQL type |

Example with two parameters:

~~~java
String sql = "SELECT id, name FROM product WHERE price >= ? AND name LIKE ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("100.00"));
    ps.setString(2, "Laptop%");
    // Both values are passed separately from the SQL text.
}
~~~

`PreparedStatement` helps prevent SQL injection when passing **values**. Do not concatenate user-supplied values into SQL strings:

~~~java
// Avoid: directly concatenating input into SQL code.
String unsafe = "SELECT id FROM product WHERE name = '" + inputName + "'";

// Recommended: pass input as a parameter.
String safe = "SELECT id FROM product WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(safe)) {
    ps.setString(1, inputName);
}
~~~

Placeholders cannot directly substitute for **table names, column names, SQL keywords, or an entire ORDER BY clause**. If you need to choose a sort column dynamically, restrict it to a list of allowed column names and build the SQL from controlled constants.

## 4. Step 3 — Executing the SQL Statement

Not every SQL statement returns a `ResultSet`. Choose the execution method according to the expected result:

| Method | Typically Used For | Return Value |
| --- | --- | --- |
| `executeQuery()` | `SELECT` or SQL returning a single result set | `ResultSet` |
| `executeUpdate()` | `INSERT`, `UPDATE`, `DELETE`; sometimes DDL | `int`: affected row count (DDL may return `0`) |
| `execute()` | General case where results, update counts, or multiple results may occur | `boolean`: `true` if the first result is a `ResultSet` |

`UPDATE` example:

~~~java
String sql = "UPDATE product SET stock_quantity = ? WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 12);
    ps.setLong(2, 42L);

    int affectedRows = ps.executeUpdate();
    if (affectedRows != 1) {
        throw new SQLException("Did not find exactly one product to update");
    }
}
~~~

`executeUpdate()` **does not return a `ResultSet`** in standard usage; it returns the number of rows affected by the statement. When you need to read rows from a `SELECT`, use `executeQuery()` and iterate the result.

## 5. Step 4 — Reading and Mapping Data from ResultSet

Immediately after `executeQuery()`, the `ResultSet` cursor is positioned **before the first row**. You must call `next()` before calling `getXxx()` to read columns:

~~~java
try (ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        long id = rs.getLong("id");
        String name = rs.getString("name");
        BigDecimal price = rs.getBigDecimal("price");
        System.out.println(id + " | " + name + " | " + price);
    }
}
~~~

Each call to `next()` attempts to move to the next row and returns `false` when no data remains. For queries expecting **one** product, use `if (rs.next())` and define clear handling when no row is found. For lists, use `while (rs.next())`.

You can read columns by name/label (`rs.getString("name")`) or by position (`rs.getString(2)`, starting at **1**). Reading by name is generally clearer and less fragile when column positions change, provided column names/labels in the result are unambiguous. Queries with duplicate column names should use explicit aliases.

### SQL NULL and Primitive Getters

Object getters such as `getString()` or `getBigDecimal()` return `null` when a column contains SQL `NULL`. By contrast, `getInt()`, `getLong()`, and other primitive getters return default values (`0`, `false`, etc.) for SQL `NULL`, so you must call `wasNull()` **immediately after that getter** to distinguish `NULL` from a real value:

~~~java
int discountPercent = rs.getInt("discount_percent");
Integer discount = rs.wasNull() ? null : discountPercent;
~~~

`wasNull()` checks the value of the **most recently read column**, not every column in the row. Always call it right after the corresponding `getInt`.

### Is the Entire ResultSet Already in Memory?

Not necessarily. `ResultSet` is an interface for reading results; depending on the driver, DBMS, cursor mode, and fetch configuration, rows may be fetched in batches or buffered. `Statement.setFetchSize(n)` is only a **hint** for how many rows to fetch at a time and does not guarantee true streaming across all drivers.

Avoid keeping a `ResultSet` open long enough to pass it to a UI layer or return it from a method whose `Connection` has already been closed. Convert the needed rows into Java objects while resources remain open; for large datasets, investigate pagination or driver-specific streaming mechanisms.

## 6. Complete Example: Reading One Product by ID

Suppose the database has the table:

~~~sql
CREATE TABLE product (
    id             BIGINT PRIMARY KEY,
    name           VARCHAR(200) NOT NULL,
    price          DECIMAL(12, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL
);

INSERT INTO product (id, name, price, stock_quantity)
VALUES (42, 'Bàn phím cơ', 890000.00, 8);
~~~

The following method demonstrates the complete flow: **obtain Connection → create PreparedStatement → bind parameters → execute → iterate ResultSet → map data → release resources**. The code uses Java 17 or newer for `record`; you can replace the record with a POJO in older Java versions.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record Product(
            long id,
            String name,
            BigDecimal price,
            int stockQuantity) {
    }

    public Product findById(long productId) throws SQLException {
        String sql = """
                SELECT id, name, price, stock_quantity
                FROM product
                WHERE id = ?
                """;

        // 1. Obtain Connection; 2. Create PreparedStatement.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            // 3. Bind value for the first placeholder.
            ps.setLong(1, productId);

            // 4. Execute SQL; 5. Receive ResultSet.
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return null; // No product matches the ID.
                }

                // 6. Map one row into a Java object.
                return new Product(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getBigDecimal("price"),
                        rs.getInt("stock_quantity"));
            } // 7a. Close ResultSet first.
        } // 7b. Close PreparedStatement, then Connection.
    }
}
~~~

Using the repository:

~~~java
ProductRepository repository = new ProductRepository(dataSource);
ProductRepository.Product product = repository.findById(42L);

if (product == null) {
    System.out.println("Product not found");
} else {
    System.out.println(product.name() + " - " + product.price());
}
~~~

This example assumes `dataSource` is configured and the `product` table contains data. Never put real usernames/passwords directly in source code; connection settings are normally loaded from a secrets manager or deployment environment.

**Note on `return` placement:** even though the method returns inside the `try` block, Java still executes `close()` on all declared resources before returning the value. Because the `Product` object has already been constructed in memory, it can be safely used after `ResultSet` and `Connection` are closed.

## 7. Releasing Resources with try-with-resources

JDBC typically ties into bounded resources: DBMS sessions, network sockets, cursors, buffers, statement handles, and connection pool slots. Forgetting to close resources can cause **connection pool exhaustion**, rising memory consumption, or transactions holding locks for too long.

`try-with-resources` is Java's mechanism for automatically calling `close()` on objects implementing `AutoCloseable`. `Connection`, `Statement`, and `ResultSet` all support this mechanism.

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        // Read data.
    }
}
// Closing order: rs -> ps -> c (reverse of initialization order).
~~~

In this compact example, the query has no placeholders because `executeQuery()` is called directly inside the `ResultSet` resource declaration. For SQL with parameters, bind them using `setXxx()` before calling `executeQuery()`; thus, the nested `try` blocks shown in section 6 are usually more readable.

**Closing order and ownership distinctions:**

| Situation | Who Closes the Resource? |
| --- | --- |
| Repository calls `dataSource.getConnection()` itself | Repository closes `ResultSet`, `PreparedStatement`, and the borrowed `Connection`. |
| Service creates `Connection` and passes it to multiple DAOs | Service closes `Connection` after the DAOs finish; each DAO closes the statements/result sets it creates. |
| `ResultSet` created from `PreparedStatement` | Normally close `ResultSet` before closing `PreparedStatement`. |
| Connection from a connection pool | `close()` typically returns the logical handle to the pool; must still be called promptly. |

Some drivers automatically close child `ResultSet` instances when the parent `Statement` closes, and closing `Connection` often releases child resources too; **do not rely on closing parent resources** to hide improper lifecycle management. Explicitly closing each resource keeps the order clear and makes bugs easier to spot.

If both the `try` body and resource closing throw exceptions, Java preserves the primary exception and attaches closing exceptions under `getSuppressed()`. This is a major advantage of `try-with-resources` over nested manual `finally` blocks.

## 8. Handling SQLException and Transactions in the JDBC Flow

Opening connections, preparing SQL, binding parameters, executing statements, and reading results can all throw `SQLException`. The exception provides technical details such as:

- `getMessage()`: error description provided by the driver.
- `getSQLState()`: SQLState code classifying the error per standard/implementation.
- `getErrorCode()`: vendor-specific DBMS error code.
- `getNextException()`: chained additional JDBC exceptions, if any.

Example catching errors at an application boundary:

~~~java
try {
    ProductRepository.Product result = repository.findById(42L);
    // Use result.
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("DBMS error code: " + error.getErrorCode());
    // Log per application policy and notify caller appropriately.
    throw error;
}
~~~

Never expose full connection details, queries containing sensitive data, or raw system error messages to end users. Also, do not swallow `SQLException` and return an empty list: callers would be unable to distinguish "no data found" from "query failed."

### How Does Auto-commit Relate to the Processing Flow?

By default, new JDBC connections normally start with `autoCommit=true`: each SQL statement is committed when it **completes** according to JDBC semantics. For queries returning a `ResultSet`, completion may coincide with consuming or closing the result. For multi-step write operations that must succeed or fail together, you must define transaction boundaries manually or use a transaction manager.

Simple example of **two update statements in one transaction**, on the same `Connection`:

~~~java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        // Execute SQL A using a PreparedStatement created from c.
        // Execute SQL B using a PreparedStatement created from c.
        c.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            c.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This outline illustrates the role of the connection; in code using a connection pool, you also need to manage restoring state (`autoCommit`, isolation, etc.) and handle `rollback` failures according to the pool's contract. **Do not rely on `Connection.close()` as a substitute for `commit()/rollback()`**, because open transaction state at close time may be handled differently depending on the driver/pool.

## 9. Common Mistakes When Putting the Steps Together

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `SQLException: No suitable driver` | Missing matching driver or wrong JDBC URL | Check driver dependency, JDBC URL, and driver loading. |
| `SQLException` when reading a column | Wrong column name/alias or incompatible getter | Verify actual `SELECT` columns and use clear aliases. |
| Reading results before calling `next()` | `ResultSet` cursor is not yet on a valid row | Use `if (rs.next())` or `while (rs.next())`. |
| Result is `0` despite nullable column | Calling `getInt()` on SQL `NULL` | Call `wasNull()` immediately after the getter, or use an appropriate nullable type. |
| Reading data after method returns | Returning `ResultSet` after statement/connection closed | Map to DTOs/POJOs while resources are open. |
| Pool connection exhaustion | Forgot to close `Connection` or held connection too long | Use `try-with-resources`, narrow operation scope, investigate leaks. |
| Using `executeQuery()` for `UPDATE` | Wrong execution API chosen | Use `executeUpdate()` to get affected row count. |
| `?` parameter error | 0-based indexing, missing parameters, or type mismatch | Use 1-based indexing, bind all parameters, and match `setXxx` types. |
| Transaction committed/rolled back unexpectedly | Multiple DAOs alter state or close the same `Connection` | Define clear transaction ownership and connection lifecycle layers. |
| Slow queries or excessive data loading | Unbounded result sets; driver fetch behavior | Select required columns, paginate, consider query timeout/fetch size and indexing. |

When you need to limit execution time, you can call `ps.setQueryTimeout(seconds)`, though driver support and cancellation behavior vary. For large datasets, `setFetchSize(...)` is a hint; verify your DBMS's actual behavior rather than assuming every driver streams.

## 10. Practice Exercise: Reading Multiple Products and Properly Closing Resources

Using the `product` table from section 6, write a method `findWithMinimumPrice(DataSource dataSource, BigDecimal minimum)` returning a list of products whose price is at least `minimum`. Requirements:

1. Acquire a `Connection` from `DataSource` and create a `PreparedStatement` with `price >= ?`.
2. Bind `minimum` with `setBigDecimal(1, minimum)`.
3. Call `executeQuery()` and use `while (rs.next())` to iterate over all rows.
4. Map each row to a `Product` and add it to `List<Product>`; do not return `ResultSet` directly.
5. Use `try-with-resources` to ensure `ResultSet`, `PreparedStatement`, and `Connection` are closed even if an exception occurs.

Core implementation example:

~~~java
public List<Product> findWithMinimumPrice(BigDecimal minimum)
        throws SQLException {
    String sql = "SELECT id, name, price, stock_quantity "
               + "FROM product WHERE price >= ? ORDER BY id";
    List<Product> products = new ArrayList<>();

    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setBigDecimal(1, minimum);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                products.add(new Product(
                        rs.getLong("id"),
                        rs.getString("name"),
                        rs.getBigDecimal("price"),
                        rs.getInt("stock_quantity")));
            }
        }
    }
    return products;
}
~~~

This method goes **inside `ProductRepository`** from section 6 and requires importing `java.util.List` and `java.util.ArrayList`. When no products match, the method returns an empty list; when a SQL error occurs, it throws `SQLException` for the caller to handle.

You can test this yourself by intentionally introducing a SQL error (e.g., changing a column name to a nonexistent one), observing the exception, and verifying that the connection pool still receives the connection back. If you add multi-step writes, add transaction handling before returning the connection.

## 11. Remembering the Execution Sequence

Every time you write JDBC code, ask yourself:

- **Where does the connection come from?** `DriverManager` or `DataSource`, and who owns closing it?
- **What are the SQL and parameters?** Use `PreparedStatement`, binding `?` with the right 1-based index and type.
- **Is it a read or write?** Use `executeQuery()` and `ResultSet` for result rows, `executeUpdate()` for affected row counts.
- **How are results read?** Call `next()` before getters, handle empty results and SQL `NULL`, and map data into Java objects.
- **When are resources released?** Close `ResultSet`, `Statement`, and `Connection` according to ownership, preferring `try-with-resources`.
- **What if errors occur or multiple writes exist?** Propagate or handle exceptions transparently; place `commit/rollback` inside appropriate transaction boundaries.

**Core of the JDBC flow:** *obtain `Connection` → prepare and bind parameters via `PreparedStatement` → execute SQL → iterate `ResultSet` if present → close resources in the proper order*. Mastering each step helps you write resource-safe data access methods that scale cleanly to DAOs, repositories, or transaction frameworks later on.
