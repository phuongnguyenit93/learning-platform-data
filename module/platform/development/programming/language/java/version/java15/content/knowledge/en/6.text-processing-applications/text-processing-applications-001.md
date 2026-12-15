# Multi-line SQL and Parameterization with PreparedStatement in Java 15+

## 1. Problem and Objectives

Real-world SQL queries often contain many columns and multiple `JOIN`, `WHERE`, and `ORDER BY` clauses. Before Java 15, Java developers typically had to concatenate multiple strings with `+` and manually insert `\n`. **Text blocks** (`"""`), which became a standard feature in Java 15 and remain in use in modern Java, allow writing multi-line queries close to how native SQL is read.

However, **a text block is only syntax for creating a `String`**; it does not prevent SQL injection on its own. When values come from users, requests, files, or external systems, Java JDBC requires **`PreparedStatement` with `?` parameter markers and `set...(...)` calls** to separate SQL structure from data.

After this lesson, you will be able to:

- Write readable SQL using text blocks and accurately predict the resulting string.
- Use `Connection.prepareStatement(sql)`, index parameters starting at **1**, bind the appropriate types, and execute queries.
- Read results via `ResultSet` and close resources with `try-with-resources`.
- Understand why parameterization protects **values** but does not directly apply to **table names, column names, or sort directions**.
- Properly handle `LIKE`, `NULL`, `IN (...)` lists, `SELECT`, and `INSERT/UPDATE`.
- Test text block formatting and query behavior; avoid legacy approaches based on concatenating input strings or manually escaping quotes.

The Java sections use the standard, currently supported JDBC API. The runnable connection example below uses **PostgreSQL** to provide sample data and reproducible results; JDBC works with many database management systems, though SQL syntax, drivers, data types, and `LIKE` behavior may vary.

## 2. Text Blocks Improve SQL Presentation, Not SQL Semantics

Compare string concatenation with using a text block:

```java
// Regular string style, still valid but hard to read for long SQL:
String oldStyle = "SELECT id, name, price\n"
        + "FROM demo_products\n"
        + "WHERE active = ?\n"
        + "  AND price >= ?\n"
        + "ORDER BY id\n";

// Java 15+:
String sql = """
        SELECT id, name, price
        FROM demo_products
        WHERE active = ?
          AND price >= ?
        ORDER BY id
        """;
```

The two `String` values in this example are **identical**. For text blocks:

1. A newline must follow the opening `"""`.
2. Java normalizes source line terminators to `\n` and removes **incidental indentation** (the margin used to align Java code); *relative* indentation between SQL lines is preserved.
3. If the closing delimiter `"""` is on its own line, the example string has a trailing `\n`. If the closing delimiter is placed immediately after the last character, the string may have no trailing newline.
4. Literal spaces at the end of source lines are typically stripped during normalization; use `\s` if they are significant data. For standard SQL, most alignment spaces are only for readability.
5. The `?` character is an ordinary character in a Java `String`. When the query is passed to the JDBC driver, it is interpreted as a **parameter marker** according to the driver's and statement type's rules.

Crucially, **the resulting SQL must still be valid in the database's dialect**. Writing across multiple lines does not cause JDBC to automatically add missing spaces, alter SQL syntax, or automatically bind parameters.

One way to verify the formatting is to write an `expected` string literal and compare `sql.equals(expected)`. The complete program in Section 5 has a `--check-sql` mode to perform this check **without needing a database**.

## 3. Why Must Data Be Separated from the Statement?

Suppose an interface allows searching for products by name. Directly interpolating data into SQL is unsafe:

```java
// DO NOT use for untrusted data.
String unsafe = """
        SELECT id, name
        FROM demo_products
        WHERE name = '""" + input + "'";
```

If `input` contains a single quote or other SQL syntax, the inserted portion can alter the statement's grammar. Placing SQL inside a text block **does not** neutralize this risk. Manually replacing every `'` with `''` or relying on character filters is not a substitute for parameterization; escaping rules depend on the database and context.

Instead:

```java
String safeSql = """
        SELECT id, name
        FROM demo_products
        WHERE name = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(safeSql)) {
    ps.setString(1, input);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("name"));
        }
    }
}
```

This snippet lives **inside a method that already has `Connection connection` and `String input`**, not as a standalone program. The `?` represents **a single value**. `ps.setString(1, input)` passes the value through the JDBC API, so the data is treated as data rather than a new SQL code fragment.

For example, the value `x' OR '1'='1` is treated as **a single name value to match**, and cannot turn itself into an `OR` condition in a properly parameterized query. That only addresses the SQL injection risk in parameter binding: the application still needs **access authorization, business logic validation, and a least-privilege database account**.

**Important rule:** keep the SQL structure fixed in the application and bind each value using `PreparedStatement`. Do not concatenate untrusted data into a text block and then call `prepareStatement(...)`: by then, the dangerous structure has already been formed before the preparation step.

## 4. How Does JDBC Work?

The main flow for a `SELECT` query:

```text
Java text block -> SQL String containing ? markers (structure)
                                  |
Connection.prepareStatement(sql) -+
                                  v
                           PreparedStatement
                           setBoolean(1, ...)
                           setBigDecimal(2, ...)
                           setString(3, ...)
                                  |
                             executeQuery()
                                  v
                              ResultSet
                        next() -> getInt/getString...
                                  |
             close ResultSet -> close PreparedStatement -> close Connection
```

- **`Connection`:** a logical session with the database. Obtained from a `DataSource` (typically backed by a connection pool in real applications) or `DriverManager` in small examples.
- **`PreparedStatement`:** holds the statement and parameter positions; `setXxx(index, value)` methods assign data compatible with the SQL type. **The first index is 1, not 0**.
- **`executeQuery()`:** used for queries that return a `ResultSet` (typically `SELECT`); `ResultSet.next()` advances to the next row and returns `false` at the end.
- **`executeUpdate()`:** used for data modification operations such as `INSERT`/`UPDATE`/`DELETE`, returning the number of affected rows (or 0 for statements that return no row count per the API contract).
- **`try-with-resources`:** automatically closes resources in the reverse order they were opened, even when an exception occurs; closes `ResultSet` before `PreparedStatement` and `Connection`.

The name `PreparedStatement` does not guarantee that every driver/server always precompiles the query once or caches it in the same way. Preparation, parameter transmission, and execution optimization depend on the driver, configuration, and database. **The essential benefit in this example is separating data parameters from SQL syntax**, not promising fixed performance gains.

## 5. Complete Example: Java 15 + PostgreSQL, with a DB-Free Self-Check Mode

This example finds active products priced at 5.00 or higher whose name **contains a literal search string**. The SQL query has three `?` markers; we will bind `boolean`, `BigDecimal`, and `String` in order. To prevent `%` and `_` characters in the keyword from accidentally acting as `LIKE` wildcards, we use `ESCAPE '!'` and a helper function that escapes **the meaning of the LIKE pattern**; this is search control, not a replacement for binding against SQL injection.

Save the file as **`SqlTextBlockPreparedDemo.java`**:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class SqlTextBlockPreparedDemo {
    private static final String SQL = """
            SELECT id, name, price
            FROM demo_products
            WHERE active = ?
              AND price >= ?
              AND name LIKE ? ESCAPE '!'
            ORDER BY id
            """;

    public static void main(String[] args) throws SQLException {
        if (args.length == 1 && "--check-sql".equals(args[0])) {
            checkSqlText();
            return;
        }

        String keyword = args.length == 0 ? "Note" : args[0];

        String url = requireEnv("JDBC_URL");
        String user = requireEnv("JDBC_USER");
        String password = requireEnv("JDBC_PASSWORD");

        try (Connection connection =
                     DriverManager.getConnection(url, user, password);
             PreparedStatement statement =
                     connection.prepareStatement(SQL)) {

            statement.setBoolean(1, true);
            statement.setBigDecimal(2, new BigDecimal("5.00"));
            statement.setString(3, "%" + escapeLike(keyword) + "%");

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    int id = rows.getInt("id");
                    String name = rows.getString("name");
                    BigDecimal price = rows.getBigDecimal("price");

                    System.out.println(id + " | " + name
                            + " | " + price.toPlainString());
                }
            }
        }
    }

    private static String escapeLike(String value) {
        return value.replace("!", "!!")
                    .replace("%", "!%")
                    .replace("_", "!_");
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable: " + name);
        }
        return value;
    }

    private static void checkSqlText() {
        String expected = "SELECT id, name, price\n"
                + "FROM demo_products\n"
                + "WHERE active = ?\n"
                + "  AND price >= ?\n"
                + "  AND name LIKE ? ESCAPE '!'\n"
                + "ORDER BY id\n";

        if (!SQL.equals(expected)) {
            throw new AssertionError("Text block SQL differs from expected");
        }
        System.out.println("SQL text block: PASS");
    }
}
```

### 5.1. Compile and Check the Text Block Before Connecting

Use a JDK that supports compiling with Java 15 as the target:

```bash
javac --release 15 SqlTextBlockPreparedDemo.java
java SqlTextBlockPreparedDemo --check-sql
```

**Exact expected output:**

```text
SQL text block: PASS
```

This mode uses only JDK APIs; it requires no external JDBC driver, makes no database connection, and reads no environment variables. It verifies **all spaces, line terminators, and SQL content** after Java processes the text block.

### 5.2. Create Sample Data in PostgreSQL

Connect to a **dedicated test database** with table creation privileges to run the following SQL. The table requires these columns; do not run table creation statements in production:

```sql
CREATE TABLE demo_products (
    id INTEGER PRIMARY KEY,
    name VARCHAR(80) NOT NULL,
    price NUMERIC(10, 2) NOT NULL,
    active BOOLEAN NOT NULL
);

INSERT INTO demo_products (id, name, price, active)
VALUES
    (1, 'Notebook', 12.50, TRUE),
    (2, 'Marker', 4.25, TRUE),
    (3, 'Discontinued Note', 8.00, FALSE),
    (4, 'Note Clip', 6.40, TRUE);
```

Use a PostgreSQL account with `SELECT`-only privileges to run the program after seeding, such as `demo_reader` if created and granted permissions in the test database. A modern PostgreSQL JDBC driver must be on the **runtime classpath**; without the driver, `DriverManager.getConnection(...)` will not know how to handle the `jdbc:postgresql:...` URL.

Example of configuring environment variables in PowerShell (the password value is entered by the user; do not hardcode passwords in source code):

```powershell
$env:JDBC_URL = "jdbc:postgresql://localhost:5432/demo_db"
$env:JDBC_USER = "demo_reader"
$env:JDBC_PASSWORD = Read-Host "Database password"
```

If using a driver file downloaded from the official source and named **`postgresql.jar`** in the working directory, run on Windows with:

```powershell
java -cp ".;postgresql.jar" SqlTextBlockPreparedDemo
```

On macOS/Linux, the classpath uses `:` instead of `;`:

```bash
java -cp ".:postgresql.jar" SqlTextBlockPreparedDemo
```

**Stdout with the exact four seeded rows above, default PostgreSQL settings, and the keyword `Note`:**

```text
1 | Notebook | 12.50
4 | Note Clip | 6.40
```

Reason: `Marker` is cheaper than 5.00, and `Discontinued Note` has `active = FALSE`; the remaining two rows satisfy all three conditions. PostgreSQL `LIKE` is case-sensitive according to the applied behavior/collation; the example searches for `Note`—do not arbitrarily assume all databases behave identically.

Note that the connection step requires **a running database, valid credentials, seeded tables, and a compatible driver**. `javac` only checks Java; it does not verify access permissions, database schema, or the server's SQL dialect. If the runtime environment differs from the sample data, the returned rows will also differ.

### 5.3. Explaining the Three Parameters

| `?` Position | Meaning in SQL | Binding Call in Java |
| ---: | --- | --- |
| 1 | `active = ?` | `statement.setBoolean(1, true)` |
| 2 | `price >= ?` | `statement.setBigDecimal(2, new BigDecimal("5.00"))` |
| 3 | `name LIKE ? ESCAPE '!'` | `statement.setString(3, "%" + escapeLike(keyword) + "%")` |

Each `?` marker represents one corresponding value. Do not write `WHERE name = '?'` because the `?` inside SQL quotes there is a **SQL string literal**, not a parameter marker. Also do not use `setString(0, ...)`: JDBC indexing starts at 1.

## 6. Searching with LIKE: Syntactic Safety Differs from Data Semantics

`PreparedStatement` prevents parameter data from altering the **SQL structure**, but in a `LIKE ?` pattern, the database still interprets wildcard characters **inside the pattern value**:

- `%` matches any sequence of characters, including the empty string.
- `_` matches a single character.
- `ESCAPE '!'` defines `!%` and `!_` as **literal** percent/underscore characters, and `!!` as a literal `!` in the PostgreSQL example.

If a user enters `50%` intending to match a literal percent sign, simply binding `"%50%%"` would inadvertently turn the `%` from the input into a wildcard. The example uses `escapeLike(...)` to turn the keyword `50%` into `50!%`, and then wraps it with leading/trailing wildcards to express the intent "name contains the literal string".

Java example, within the scope of a class that defines `escapeLike`:

```java
String input = "50%";
String pattern = "%" + escapeLike(input) + "%";
System.out.println(pattern); // %50!%%
```

This is an illustrative snippet added to the example class, not a standalone program. It only predicts the **pattern passed to the database**; it is not an SQL query concatenated from input. Other database management systems may use different escape characters, collations, or matching syntax; check your dialect and application case-sensitivity requirements.

## 7. INSERT, UPDATE, and Other Data Types

`PreparedStatement` is not only for `SELECT`. For write operations, continue writing multi-line SQL and binding values:

```java
String insertSql = """
        INSERT INTO demo_products (id, name, price, active)
        VALUES (?, ?, ?, ?)
        """;

// Example inside a method that already has Connection connection:
try (PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setInt(1, 5);
    ps.setString(2, "Binder");
    ps.setBigDecimal(3, new BigDecimal("7.25"));
    ps.setBoolean(4, true);

    int rowsChanged = ps.executeUpdate();
    System.out.println("Inserted rows: " + rowsChanged);
}
```

If ID `5` does not exist yet and the database permits writes, this `INSERT` operation typically affects one row; the statement may throw `SQLException` on duplicate keys, insufficient privileges, constraint violations, or database errors. This snippet **does not run in the read-only program in Section 5**, but illustrates a separate write operation.

Choose the setter according to the actual SQL type:

- `setInt`/`setLong` for integers of the corresponding width.
- `setBigDecimal` for `NUMERIC`/`DECIMAL` when decimal precision is required; avoid `double` for exact monetary amounts.
- `setBoolean` for boolean values supported by the driver.
- `setString` for character data, according to the driver's JDBC mapping.
- `setObject(index, value, SQLType or sqlType)` for appropriate supported types; for dates/times, choose Java types and JDBC mappings consistent with the schema and timezone.

For `NULL` values, specify the concrete SQL type when binding:

```java
// Assume the name column is nullable and the SQL statement has its first marker for name.
ps.setNull(1, java.sql.Types.VARCHAR);
```

Do not confuse an **SQL `NULL` value** with the Java string `"null"`. In SQL, `WHERE name = NULL` does not evaluate to TRUE; check for null values using `IS NULL` or build a condition appropriate to the dialect. If you want a condition meaning "equals a possibly null value," define the semantics clearly and write the SQL accordingly instead of turning every null object into `setString(..., "null")`.

## 8. Limits of Parameterization: Column Names, ORDER BY, and IN (...)

### 8.1. Do Not Bind Table Names, Column Names, or SQL Keywords with ?

The following example is conceptually wrong:

```java
// Wrong: this ? marker cannot substitute for a column name chosen for sorting.
String wrong = "SELECT id, name FROM demo_products ORDER BY ?";
```

Even if the driver/database accepts that expression, the bound value is **a data expression**, not the column identifier `name` or `price`. Select structural tokens from a **fixed allow-list managed by the application**:

```java
String requestedSort = "price"; // Value coming from the request side.
String safeColumn = switch (requestedSort) {
    case "name" -> "name";
    case "price" -> "price";
    default -> throw new IllegalArgumentException("Unknown sort column");
};

String sortSql = """
        SELECT id, name, price
        FROM demo_products
        WHERE active = ?
        ORDER BY %s
        """.formatted(safeColumn);
```

`String.formatted(...)` is an API introduced in **Java 15**, suitable here because `safeColumn` can only be one of the two SQL constants selected via the allow-list. **Never** pass an unvalidated `requestedSort` directly into `formatted(...)` or concatenate it into SQL. Similarly, `ASC`/`DESC` direction must also be mapped from fixed choices.

### 8.2. Variable-Length IN Lists

A single `?` marker generally represents **one** value; do not assume `IN (?)` with a string `"1,2,3"` will be interpreted as three numbers. For a variable-length list of IDs, generate **the exact number of markers** matching the number of elements, then bind each ID:

```java
import java.util.Collections;
import java.util.List;

// Illustrative snippet inside a method that has Connection connection.
List<Integer> ids = List.of(1, 3, 4);
if (ids.isEmpty()) {
    // Business decision: return an empty list, do not generate IN ().
    return;
}

String marks = String.join(", ", Collections.nCopies(ids.size(), "?"));
String sql = """
        SELECT id, name
        FROM demo_products
        WHERE id IN (%s)
        """.formatted(marks);

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        ps.setInt(i + 1, ids.get(i));
    }
    try (ResultSet rs = ps.executeQuery()) {
        // Process result rows here.
    }
}
```

This is an **illustrative snippet inside a method with a `void` return type** (due to `return;`), and must be placed in an appropriate class with imports. `marks` is generated solely from `?` characters created by the code and contains none of the ID values; this dynamic SQL construction preserves the principle that **data is always bound**.

Some drivers/databases support SQL arrays or specialized list mechanisms; if using them, consult the corresponding driver API and SQL dialect. Do not force a single "universal across all databases" pattern.

## 9. Resource Management, Transactions, and Performance

**For simple queries**, close resources with `try-with-resources` as shown in the Section 5 program. In server applications:

- Obtain `Connection` from a `DataSource`, typically a configured connection pool. Frameworks may manage connections/transactions; follow the framework's lifecycle and do not arbitrarily close a connection managed by an external transaction.
- Close `PreparedStatement` and `ResultSet` after use. Do not keep statements or result sets alive beyond the connection scope.
- Reuse a `PreparedStatement` within an appropriate connection scope when executing the same SQL structure repeatedly, and bind all parameters for each execution. For bulk operations across many rows, see `addBatch()` and `executeBatch()` where supported by the driver/database.
- When multiple changes must all succeed or all roll back together, use a **transaction** (`setAutoCommit(false)`, `commit()`, `rollback()`) or the framework's transaction mechanism; a single `PreparedStatement` does not make multiple sequential operations atomic.
- Limit result counts, choose appropriate indexes, configure suitable timeouts, and handle `SQLException`; do not assume nicely formatted SQL in a text block will produce a faster execution plan.
- Restrict SQL privileges of the runtime account, and avoid logging sensitive data, credentials, or full parameters containing PII.

Parameterization is a **query-structure protection mechanism**, not a replacement for per-user authorization, authentication, row/column visibility limits, schema controls, protection against expensive queries, or transaction policies.

## 10. Proper Testing and Edge Cases

This lesson has **two distinct testing layers**:

**Layer A — Testing the Java text block without a database:** run `java SqlTextBlockPreparedDemo --check-sql`. The check `SQL.equals(expected)` verifies exact indentation, spaces between tokens, marker count, and trailing newline. Changing a single line's indentation or closing delimiter alters the string and fails the check. It **does not** validate SQL syntax against PostgreSQL because no database is connected.

**Layer B — JDBC integration testing with the sample database:** run the program with the PostgreSQL JDBC driver, `SELECT` privileges, and seeded data; verify the two output rows per Section 5. This layer proves that the prepare → bind → execute → read-rows flow actually works.

Additional cases worth testing:

| Case | Expected Behavior |
| --- | --- |
| Keyword `Note`, price ≥ 5, and active | Returns the two sample rows `Notebook` and `Note Clip` |
| Non-matching keyword | Returns zero rows, no error |
| Keyword containing `%` or `_` | Matches those literal characters via `escapeLike` and `ESCAPE '!'`, without turning into unintended wildcards |
| Keyword `x' OR '1'='1` | Bound as a data pattern; does not add an `OR` condition to the SQL |
| Driver missing from runtime classpath | Connection fails; requires declaring a compatible JDBC driver |
| Wrong column/table name or invalid SQL dialect syntax | `SQLException` when the database parses/executes |
| Missing environment variable | Early `IllegalArgumentException` naming the missing variable |
| Swapped `set...` order | Query has wrong semantics or throws a type conversion error |
| `IN` with an empty list | Must be handled separately; do not generate `IN ()` |
| Sort input not in the allow-list | Rejected before constructing SQL |

**Make a clear distinction:** testing injection through a search input proves that values are not injected into the SQL structure when bound properly; it does not replace authorization and sensitive-data testing. When writing real tests, avoid "making tests pass" by stripping all whitespace from the SQL string and ignoring differences that could cause tokens to merge together.

## 11. Common Mistakes and How to Fix Them

1. **Concatenating data directly into a text block:** `""" ... '""" + input + ...` easily introduces SQL injection. Place `?` at **value** positions and bind with `setString`/`setXxx`.
2. **Putting a marker inside SQL quotes:** `WHERE name = '?'` matches a literal question mark character instead of binding. Write `WHERE name = ?`.
3. **Using 0-based indexing:** `setString(0, ...)` is wrong because JDBC starts at 1.
4. **Failing to bind all markers or binding the wrong type:** verify the count of actual `?` parameter markers and the mapping between setters and column types; avoid mechanically counting `?` characters inside SQL literals or comments.
5. **Assuming `PreparedStatement` can bind column names:** table names, column names, and sort directions are SQL syntax. Use a fixed list of choices owned by the application.
6. **Assuming binding `LIKE` disables wildcards:** binding protects **SQL syntax**, not the operator's `%`/`_` rules. Escape wildcards when the product requires literal matching.
7. **Manually adding `'` around markers or manually escaping values:** the driver handles typed parameter transmission; do not interfere with string concatenation.
8. **Using `double` for money:** use `BigDecimal` with a corresponding `NUMERIC/DECIMAL` column when exact precision is needed.
9. **Not closing `ResultSet`/`PreparedStatement`:** can leak DB resources. Use `try-with-resources` or the framework's standard lifecycle.
10. **Assuming all SQL dialects are identical:** Java text blocks do not dictate what PostgreSQL/MySQL/Oracle accept; run integration tests on the target DB.
11. **Misunderstanding the trailing newline of text blocks:** changing the closing delimiter or indentation changes the SQL string. Add an assertion if exact literal SQL stability is required.
12. **Equating `PreparedStatement` with authorization:** you still need to control which tables/rows a user is permitted to read; the DB account should follow least privilege.

## 12. Self-Check

**Question 1.** To filter `WHERE price >= ? AND active = ?`, in what order should parameters be bound?

**Answer:** `ps.setBigDecimal(1, minPrice)` then `ps.setBoolean(2, true)`. The order depends on the marker positions in the SQL itself, not on variable names or declaration order in Java.

**Question 2.** Does writing `String sql = """ SELECT ... WHERE name = '""" + keyword + "'";` and then calling `prepareStatement(sql)` prevent injection?

**Answer:** No. Before preparation, the untrusted value has already become part of the SQL syntax. You must write `WHERE name = ?` and call `ps.setString(1, keyword)`.

**Question 3.** Can you write `ORDER BY ?` and bind `"price"` to select the price column?

**Answer:** Not with the intended behavior. A marker represents a value, not a column name. You must map the sort choice to one of the allowed SQL constants, such as `name` or `price`.

**Question 4.** If a product name contains `_` and the user wants to search for that literal character, is `setString(1, "%" + userInput + "%")` sufficient?

**Answer:** It prevents injection into SQL syntax, but **is not sufficient to preserve literal search semantics**; you must escape wildcards according to the operator/dialect, such as `ESCAPE '!'` and `!_` in the example.

**Question 5.** Why does `--check-sql` passing still not prove that JDBC works correctly?

**Answer:** Because it only verifies the `String` produced by Java. To verify SQL syntax, permissions, parameter types, and actual results, you must run against the target database with a JDBC driver and test data.

## 13. Current Reference Documentation

- [Java SE 15 JLS §3.10.6 – Text Blocks](https://docs.oracle.com/javase/specs/jls/se15/html/jls-3.html#jls-3.10.6): authoritative source on text block syntax and indentation, newline, and escape handling.
- [Java SE 25 Javadoc – `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): contracts for `setString`, `setBigDecimal`, `setNull`, `executeQuery`, `executeUpdate`, and 1-based parameter indexing.
- [Java SE 25 Javadoc – `java.sql.Connection`](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Connection.html): statement preparation, transactions, commit/rollback, and connection lifecycle.
- [Java SE 25 Javadoc – `java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSet.html): reading data and releasing result resources.
- [OWASP – SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet/): data parameterization, allow-lists for dynamic SQL structure, and the principle of least privilege.
- [PostgreSQL JDBC Documentation](https://jdbc.postgresql.org/documentation/): JDBC driver configuration, connection URLs, parameter binding, and PostgreSQL-specific behavior.

**Key takeaway:** Text blocks solve **how SQL strings are presented in Java**; `PreparedStatement` solves **how values are passed into queries**. Used together, they give you readable code that separates data from SQL structure using actively supported Java APIs.