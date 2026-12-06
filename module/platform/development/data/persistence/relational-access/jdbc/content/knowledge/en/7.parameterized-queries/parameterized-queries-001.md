# The Role of `PreparedStatement` and Parameterized SQL in JDBC

In an application using **JDBC (Java Database Connectivity)** to work with a relational database, most SQL statements need to accept data that changes per request: user email, product ID, price range, order status, or creation timestamp. How these values are passed into SQL directly affects the **safety, correctness, and maintainability** of the application.

`PreparedStatement` is the JDBC interface for an SQL statement whose structure has been defined and which may contain **`?` placeholders (parameter markers)** to receive values at execution time. It is the standard choice when an application needs to run `SELECT`, `INSERT`, `UPDATE`, or `DELETE` with input data.

## 1. Why shouldn't data be concatenated into SQL strings?

Suppose an application needs to look up an account by email. The following string concatenation approach is problematic:

```java
String email = requestEmail; // Value coming from the user
String sql = "SELECT id, email FROM users WHERE email = '" + email + "'";

try (Statement statement = connection.createStatement();
     ResultSet resultSet = statement.executeQuery(sql)) {
    // Process results
}
```

If `requestEmail` contains single quotes or SQL syntax, the data can alter the meaning of the statement. For example, the input value:

```text
' OR '1'='1
```

will produce a query whose condition is almost always true:

```sql
SELECT id, email FROM users WHERE email = '' OR '1'='1'
```

This is a form of **SQL injection**: untrusted data is interpreted as part of the SQL syntax. Beyond the security risk, string concatenation also forces developers to manually handle quotes, special characters, date formats, and numeric types according to each database management system.

## 2. What is a parameterized SQL statement?

Parameterized SQL keeps the **statement structure** fixed, while variable values are represented with `?`:

```sql
SELECT id, email
FROM users
WHERE email = ? AND active = ?
```

Each `?` corresponds to a value slot. The application supplies values via `PreparedStatement`'s `setXxx(index, value)` methods, where **parameter indices start at 1**, not 0.

```java
String sql = "SELECT id, email FROM users WHERE email = ? AND active = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, requestEmail);
    statement.setBoolean(2, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("id");
            String email = resultSet.getString("email");
            System.out.println(id + ": " + email);
        }
    }
}
```

Here, even if `requestEmail` is a string containing `' OR '1'='1`, the JDBC driver treats it as the **value of the `email = ?` condition**, without turning it into an additional `OR` clause. Parameter binding separates the roles of **SQL code** and **data**.

Key points to remember:

| Component | Role |
| --- | --- |
| `Connection.prepareStatement(sql)` | Creates an execution object for an SQL statement with a defined structure. |
| `?` | Marks the position of a **value** to be supplied when running the SQL statement. |
| `setString(1, email)` | Binds the string `email` to the first parameter position. |
| `setInt`, `setLong`, `setBigDecimal`, `setBoolean`, ... | Binds values matching the SQL data type. |
| `executeQuery()` | Executes a query returning a `ResultSet`, typically used with `SELECT`. |
| `executeUpdate()` | Executes a data-modifying/DDL command, returning the number of affected rows in typical DML statements. |
| `try-with-resources` | Closes `ResultSet`, `PreparedStatement`, and JDBC resources after use. |

## 3. How does `PreparedStatement` work?

The application-side processing flow can be visualized as follows:

```mermaid
flowchart TD
    A[Application defines SQL structure] --> B[Connection.prepareStatement]
    B --> C[Bind values with setXxx]
    C --> D[executeQuery or executeUpdate]
    D --> E[JDBC driver communicates with database]
    E --> F[Receive ResultSet or affected row count]
```

Conceptually, the query structure and parameter values are supplied separately. **The actual prepare mechanism depends on the JDBC driver and database management system**: the driver may use a server-side prepared statement, perform client-side preparation, or choose another approach. Therefore, do not assume every `prepareStatement` call creates an execution plan cached on the server.

`PreparedStatement` helps reduce formatting errors and SQL injection risks at value positions, but it does not perform business validation on its own: emails still need format validation when appropriate, access permissions still must be checked, and data still must satisfy database constraints.

## 4. Example: querying data with `PreparedStatement`

The code below illustrates a method that looks up a display name by email. `DataSource` provides JDBC connections and is typically configured in the application's data access layer.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findDisplayNameByEmail(String email) throws SQLException {
        String sql = "SELECT display_name FROM users WHERE email = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setString(1, email);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (resultSet.next()) {
                    return Optional.ofNullable(resultSet.getString("display_name"));
                }
                return Optional.empty();
            }
        }
    }
}
```

The essential sequence is **build SQL → prepare statement → bind all parameters → execute → read results**. All objects are closed via `try-with-resources`, even if a `SQLException` occurs. The snippet assumes the `users` table has `email` and `display_name` columns; actual behavior depends on the application's schema and data.

In this example, `email` is matched **exactly**. Values containing `%` or `_` do not become wildcard characters because the query uses the `=` operator. Using `LIKE` will be covered in the caveats section.

## 5. Binding parameters with the right data types

JDBC provides binding methods tailored to Java/SQL types. Choosing the appropriate type helps avoid unnecessary implicit conversions and clearly expresses intent:

```java
String sql = "INSERT INTO orders "
           + "(customer_id, total_amount, paid, created_at) "
           + "VALUES (?, ?, ?, ?)";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);
    statement.setBigDecimal(2, totalAmount); // java.math.BigDecimal
    statement.setBoolean(3, false);
    statement.setTimestamp(4, java.sql.Timestamp.from(java.time.Instant.now()));

    int insertedRows = statement.executeUpdate();
    System.out.println("Inserted rows: " + insertedRows);
}
```

Usage rules:

- **Strings and numbers:** Use `setString` for character data, `setInt`/`setLong` for integers, and `setBigDecimal` for monetary values that require decimal precision. Do not insert quotes around `?`.
- **Date and time:** You can use `setDate`, `setTime`, `setTimestamp`; `setObject` with `java.time` types is supported by the JDBC 4.2 API, though compatibility depends on the driver and column type.
- **SQL `NULL` values:** Use `setNull(index, java.sql.Types.INTEGER)` or the corresponding SQL type. `setObject(index, null, sqlType)` is also suitable when supported by the driver. Avoid assuming the driver can always infer the type when passing an untyped `null`.
- **Ordering:** `?` positions are numbered in left-to-right order of appearance in the SQL. A value used in two places must be bound at **both** positions.
- **Binding scope:** Before each execution, ensure **all** parameter positions have their intended values. When reusing a statement, bound values may persist from the previous run; reassign all parameters to avoid stale data.

An update example using multiple types and a condition:

```java
String sql = "UPDATE products SET price = ?, active = ? WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setBigDecimal(1, new java.math.BigDecimal("249000.00"));
    statement.setBoolean(2, true);
    statement.setLong(3, productId);

    int affectedRows = statement.executeUpdate();
    if (affectedRows == 0) {
        System.out.println("Product not found for update.");
    }
}
```

## 6. Can a `PreparedStatement` be reused?

Yes. When executing the **same SQL structure** with multiple sets of values, you can keep a `PreparedStatement` within the scope of a single connection and rebind values before each execution. For example:

```java
String sql = "UPDATE products SET stock_quantity = ? WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (StockUpdate update : updates) {
        statement.setInt(1, update.getNewQuantity());
        statement.setLong(2, update.getProductId());
        statement.addBatch();
    }

    int[] updateCounts = statement.executeBatch();
}
```

This example assumes the application already defines the `StockUpdate` class, the `updates` collection, and `connection`. `addBatch()` queues an execution with the current parameter set; `executeBatch()` sends the batch to the driver for processing. Batching optimization capabilities vary across drivers. If the updates must succeed or fail **as a single unit**, the application must manage transactions (`setAutoCommit(false)`, `commit`, `rollback`) according to business requirements; batching alone does not guarantee atomicity.

**Performance:** Prepared statements *may* reduce SQL parsing or optimization overhead when the driver/database supports reuse. However, there is no guarantee that an SQL statement using `PreparedStatement` is always faster than `Statement`; benefits depend on the driver, database, query, caching, and how the application uses connections.

Do not share the same `PreparedStatement` across multiple threads concurrently without explicit thread-safety guarantees from the driver. Typically, each operation or connection manages statements within its own scope.

## 7. Limits of `?`: parameters are **values**, not SQL syntax

A common misconception is using `?` for table names, column names, or keywords:

```sql
-- Incorrect: ? cannot represent a column name in ORDER BY
SELECT id, name FROM products ORDER BY ?

-- Incorrect: ? cannot represent a table name
SELECT id, name FROM ? WHERE active = ?
```

`?` is only allowed in **value** expression positions permitted by the database management system. For dynamically chosen sort columns, use an **allowlist of permitted values** in Java before placing a valid column name into SQL:

```java
String orderBy;
switch (sortKey) {
    case "name":
        orderBy = "name";
        break;
    case "price":
        orderBy = "price";
        break;
    default:
        orderBy = "id";
}

String sql = "SELECT id, name, price FROM products "
           + "WHERE category_id = ? ORDER BY " + orderBy;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, categoryId);
    // executeQuery() and process ResultSet
}
```

In this example, `orderBy` can only receive **fixed column names defined in source code**, never raw input. If the sort direction needs to change, `ASC`/`DESC` must also be chosen from allowed values. For `LIMIT`, `OFFSET`, or other clauses, parameter binding support depends on the syntax and driver of the specific database management system.

**`IN` with dynamic-length lists:** A single `?` does not automatically expand into multiple values in an `IN` clause. If there are three product IDs, you need three placeholders and three bindings:

```sql
SELECT id, name FROM products WHERE id IN (?, ?, ?)
```

The application can generate the number of placeholders matching the **element count** and bind each element, while bounding the list size and handling the empty-list case separately. Never concatenate input values directly into `IN (1, 2, ...)`.

## 8. Common mistakes when using parameterized SQL

| Mistake | Why it is wrong and how to fix it |
| --- | --- |
| `WHERE email = '?'` | A `?` inside single quotes is an SQL string literal character, not a placeholder. Write `WHERE email = ?`. |
| `statement.setString(0, email)` | Parameter indices start at **1**. |
| Calling `executeQuery()` for an `UPDATE` statement | Use `executeUpdate()` for `INSERT`, `UPDATE`, `DELETE`; `executeQuery()` is for queries returning a `ResultSet`. |
| Missing a parameter binding | Usually causes a `SQLException` at execution; verify the `?` count and binding order. |
| Concatenating user input into `ORDER BY` | Placeholders do not protect concatenated column names or keywords. Use a fixed allowlist. |
| Using `=` to match `NULL` | In SQL, `column = NULL` does not evaluate to `TRUE`. Use `IS NULL` or build the appropriate condition. |
| Assuming `LIKE ?` automatically escapes `%` and `_` | Inside a `LIKE` pattern, `%` and `_` remain wildcards. If literal matching is needed, escape them using the DB's `LIKE ... ESCAPE` syntax. |
| Opening a statement without closing it | Causes resource leaks. Use `try-with-resources`. |
| Assuming `PreparedStatement` enforces authorization | Parameter binding protects SQL structure at value positions; it does not replace permission checks or business validation. |

Example of a `LIKE` search that intentionally allows prefix matching:

```java
String sql = "SELECT id, name FROM products WHERE name LIKE ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, prefix + "%");
    // Execute and process results
}
```

Here, `%` is **intentionally appended to the search pattern by the application** to allow matching multiple trailing characters. If `prefix` itself contains `%` or `_`, they still act as wildcards; when literal string matching is required, wildcard characters must be escaped according to the database's rules.

## 9. Comparing `Statement`, `PreparedStatement`, and `CallableStatement`

| JDBC Interface | Typical Use Case | Characteristics |
| --- | --- | --- |
| `Statement` | Running static SQL that requires no user-supplied values. | Passes the entire SQL string into the execution method. |
| `PreparedStatement` | Parameterized `SELECT`, `INSERT`, `UPDATE`, `DELETE`. | Prepares the statement, binds values to `?`, and can execute multiple times. |
| `CallableStatement` | Calling stored procedures or routines supported by the DB/driver. | Extends `PreparedStatement` capabilities and supports input/output parameters per the procedure-calling mechanism. |

For most data access operations with variable inputs, `PreparedStatement` is the practical choice to separate SQL structure from data. There is no need to convert every static SQL statement to `PreparedStatement` purely for performance; prioritize correctness and actual usage needs.

## 10. Self-check questions

1. Why is `WHERE email = ?` combined with `setString` safer than concatenating `email` into the SQL string?
2. Why is `setLong(0, id)` invalid in JDBC?
3. Can `ORDER BY ?` be used to pick a sort column name from user input? If not, how should it be done?
4. When reusing a `PreparedStatement` multiple times, what must you do to avoid retaining old parameter values?
5. How do batch updates and transactions differ in their roles?

**Takeaway:** `PreparedStatement` keeps the SQL structure stable and receives data through parameters bound with the right type and position. It is a foundational tool for mitigating SQL injection at value positions and keeping JDBC code readable, though validation, authorization, resource management, and transactions are still required according to application needs.
