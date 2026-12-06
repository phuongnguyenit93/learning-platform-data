# Preventing SQL Injection with Value Parameterization

In **JDBC (Java Database Connectivity)**, an application sends SQL statements to a relational database to read and modify data. If user input is placed into a SQL string via string concatenation, the application can accidentally turn **data** into **part of the SQL syntax**. This vulnerability is called **SQL injection**.

The core safeguard is **value parameterization** using `PreparedStatement`: write a fixed SQL structure with `?` at value positions, then pass each value through a `setXxx` method. It is also important to understand the limits of this approach, especially when the application dynamically builds table names, column names, `IN` lists, or `ORDER BY` clauses.

## 1. How Does SQL Injection Happen?

Suppose an application looks up a user by email. The following code is **unsafe**:

~~~java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;

String email = inputFromRequest; // Data from HTTP/API/form

String sql = "SELECT id, email FROM app_user WHERE email = '"
        + email + "'";

try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    while (rs.next()) {
        System.out.println(rs.getLong("id") + ": " + rs.getString("email"));
    }
}
~~~

If a user enters a normal address such as `alice@example.com`, the generated SQL will look like:

~~~sql
SELECT id, email
FROM app_user
WHERE email = 'alice@example.com'
~~~

However, if the input is:

~~~text
' OR '1'='1
~~~

the statement can become:

~~~sql
SELECT id, email
FROM app_user
WHERE email = '' OR '1'='1'
~~~

The condition `'1'='1'` is always true, so the query can return more records than intended. In another application, concatenating input into `UPDATE`/`DELETE` statements or permission checks can cause even more severe consequences. The exact exploit syntax and execution feasibility depend on the DBMS, driver, database account privileges, and SQL structure.

**Root cause:** input data becomes part of the SQL text *before* the SQL is parsed by the DB. Because a single quote is a string syntax delimiter in SQL, a user can alter the meaning of the statement if the application concatenates input directly.

## 2. `PreparedStatement` Separates SQL Structure and Values

The correct way to write this with JDBC:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static Long findUserIdByEmail(
        Connection connection,
        String email
) throws SQLException {
    String sql = "SELECT id FROM app_user WHERE email = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, email);

        try (ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getLong("id") : null;
        }
    }
}
~~~

Here:

1. `SELECT id FROM app_user WHERE email = ?` defines the query structure.
2. `?` is a **parameter marker** representing a **value** to bind.
3. `ps.setString(1, email)` binds the first value, with indices starting at **1**, not 0.
4. `executeQuery()` executes the statement with the bound values.
5. `try-with-resources` closes `ResultSet` and `PreparedStatement` even if an error occurs.

Even if `email` contains quotes, whitespace, or SQL-like text, that value is still treated as **a data string** for the condition `email = ?`. For example, the input `' OR '1'='1` is compared as a literal email address; it does not add an `OR` condition to the statement.

Depending on the driver and configuration, the underlying mechanism may use server-side prepared statements or client-side binding/escaping. **The key API-level guarantee** is that a compliant JDBC driver must treat bound values as data, never as query syntax.

### Safe Flow Diagram

~~~mermaid
flowchart TD
    A["Application creates SQL with ?"] --> B["connection.prepareStatement(sql)"]
    C["User data"] --> D["ps.setString / setInt / setObject"]
    B --> E["JDBC Driver"]
    D --> E
    E --> F["DB processes SQL structure and parameter values"]
    F --> G["Result matching condition"]
~~~

The key point is that **the SQL already has parameter placeholders before untrusted values are bound**.

## 3. Binding Parameters with the Right Data Type

JDBC provides many `setXxx` methods to bind values. Choose the method based on the column type and data semantics:

| Java value | Common binding method | Example SQL position |
| --- | --- | --- |
| `String` | `setString(index, value)` | `WHERE username = ?` |
| `int` / `long` | `setInt` / `setLong` | `WHERE id = ?` |
| `boolean` | `setBoolean` | `WHERE enabled = ?` (if DB/driver supports boolean) |
| `BigDecimal` | `setBigDecimal` | `SET balance = ?` |
| `LocalDate` | `setObject` with JDBC 4.2 driver | `DATE` column |
| `LocalDateTime` | `setObject` with JDBC 4.2 driver | `TIMESTAMP` column without time zone |
| `null` | `setNull(index, Types.<type>)` | `INSERT`/`UPDATE` nullable column |

Example updating values of multiple types:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public static int updatePrice(
        Connection connection,
        long productId,
        BigDecimal price,
        boolean enabled
) throws SQLException {
    String sql = """
        UPDATE product
        SET price = ?, enabled = ?
        WHERE id = ?
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setBigDecimal(1, price);
        ps.setBoolean(2, enabled);
        ps.setLong(3, productId);
        return ps.executeUpdate();
    }
}
~~~

The example above uses a Java text block (Java 15+). For older Java versions, use regular SQL strings. `executeUpdate()` returns the number of affected rows; the application should check this value if business logic requires updating exactly one row.

**Do not add single quotes around `?`**:

~~~java
// Wrong: ? is inside a SQL string literal, not a marker.
String wrongSql = "SELECT id FROM app_user WHERE email = '?'";

// Right: the driver handles binding/escaping for the value.
String correctSql = "SELECT id FROM app_user WHERE email = ?";
~~~

## 4. Parameterizing `SELECT`, `INSERT`, `UPDATE`, and `DELETE`

It is not just read queries; any input value participating in a SQL statement must be bound wherever the syntax allows.

~~~java
// INSERT: bind name and email, do not concatenate strings from request.
String insert = "INSERT INTO app_user (name, email) VALUES (?, ?)";
try (PreparedStatement ps = connection.prepareStatement(insert)) {
    ps.setString(1, requestedName);
    ps.setString(2, requestedEmail);
    int inserted = ps.executeUpdate();
}

// DELETE: bind record ID; delete permission must be checked at the business layer.
String delete = "DELETE FROM app_user WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(delete)) {
    ps.setLong(1, requestedId);
    int deleted = ps.executeUpdate();
}
~~~

`setXxx` methods must be called **before** `executeQuery` or `executeUpdate` with the exact indices and complete parameter count. If reusing a `PreparedStatement` multiple times, ensure every placeholder gets an appropriate value on each execution; do not rely on parameters left over from a previous run.

### `NULL` Values

When writing `NULL`, use `setNull` with the corresponding SQL type:

~~~java
import java.sql.Types;

String sql = "UPDATE app_user SET nickname = ? WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setNull(1, Types.VARCHAR);
    ps.setLong(2, userId);
    ps.executeUpdate();
}
~~~

Note that `WHERE nickname = ?` with a `NULL` parameter will not match rows with a null nickname under SQL three-valued logic. To find `NULL` values, write `WHERE nickname IS NULL`. This is a **NULL semantics** issue, not an injection flaw.

## 5. `PreparedStatement` Can Still Be Unsafe If Strings Are Concatenated

The `PreparedStatement` class name does not automatically fix a query already built with untrusted data. The following example **still carries a SQL injection risk**:

~~~java
// Unsafe: email string is concatenated into SQL syntax before prepare.
String sql = "SELECT id FROM app_user WHERE email = '"
        + requestedEmail + "'";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
~~~

The correct approach is:

~~~java
String sql = "SELECT id FROM app_user WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, requestedEmail);
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
~~~

Similarly, string concatenations like `"... WHERE id = " + requestedId` or `"... LIKE '%" + searchText + "%'"` must also be eliminated, even if the application already validated the input in another step.

**Validation is a layer for checking valid data, not a replacement for parameter binding.** HTML escaping, URL encoding, or manually stripping quotes also cannot replace SQL parameterization.

## 6. Table Names, Column Names, and SQL Syntax Cannot Be Bound

`?` represents a **value**, not a piece of SQL grammar. The following elements cannot or should not be passed via `setString` expecting them to substitute syntax:

- Table names, schema names, column names.
- `ASC`/`DESC` keywords, SQL function names, operators.
- An entire `WHERE` expression or `ORDER BY` clause.
- A multi-item list written as a single string `"1,2,3"` for `IN (?)`.

For example, `ORDER BY ?` does not mean "sort by the column name chosen by the user"; the marker is interpreted as a parameter value/expression, and how the DB handles it depends on SQL syntax. The solution is to **map external choices to an allowed list of SQL structures**.

### Dynamic Sorting Using an Allowlist

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void listProducts(
        Connection connection,
        String sortKey,
        boolean descending,
        String category
) throws SQLException {
    String sortColumn;
    switch (sortKey) {
        case "name":
            sortColumn = "product_name";
            break;
        case "created":
            sortColumn = "created_at";
            break;
        case "price":
            sortColumn = "price";
            break;
        default:
            throw new IllegalArgumentException("Invalid sort key");
    }

    String direction = descending ? "DESC" : "ASC";
    String sql = "SELECT id, product_name, price FROM product "
            + "WHERE category = ? "
            + "ORDER BY " + sortColumn + " " + direction;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, category);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                // Process results.
            }
        }
    }
}
~~~

Here the concatenated part only comes from **three predefined column names in the program** and two constants `ASC`, `DESC`. The user-supplied `category` value is still bound. This approach applies similarly to choosing table names, filter columns, or operators: use an approved set of options; never put raw input in a syntax position.

If you need to choose among multiple tables, those tables must also be fixed names in code or controlled metadata. Never take an arbitrary table name from an HTTP request and concatenate it into SQL.

## 7. `IN` Lists with a Variable Number of Elements

One `?` marker represents only **one value**. Therefore:

~~~sql
-- This has only one parameter position, not three IDs.
SELECT id FROM app_user WHERE id IN (?)
~~~

You cannot bind `"10,20,30"` to `?` and expect the driver to split it into three values. For common SQL DBMSs, the simple and controllable way is to generate **the exact number of markers**, then bind each ID individually:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Collections;
import java.util.List;

public static void findUsersByIds(
        Connection connection,
        List<Long> ids
) throws SQLException {
    if (ids.isEmpty()) {
        return; // Avoid generating IN () syntax which may be invalid.
    }
    if (ids.size() > 100) {
        throw new IllegalArgumentException("ID list is too long");
    }

    String markers = String.join(", ",
            Collections.nCopies(ids.size(), "?"));
    String sql = "SELECT id, email FROM app_user WHERE id IN ("
            + markers + ")";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        for (int i = 0; i < ids.size(); i++) {
            ps.setLong(i + 1, ids.get(i));
        }

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                // Process results.
            }
        }
    }
}
~~~

The number of markers is calculated from the list length, while **the content of each ID is never inserted into the SQL**. Limiting the list size helps avoid overly large statements or exceeding DB/driver parameter limits. Some DBs also support arrays, temporary tables, or table-valued parameters; those are alternative options that require using the DB-specific API properly.

## 8. `LIKE`: Preventing Injection and Controlling Wildcard Characters

Search queries often need substring matching. The **SQL-injection-safe** way is to bind the entire pattern:

~~~java
String sql = "SELECT id FROM product WHERE product_name LIKE ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + searchText + "%");
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
~~~

The percent signs in the example above are `LIKE` wildcards. The data is still passed as a value, so quotes or SQL strings inside `searchText` do not turn into syntax.

However, if a user enters `%` or `_`, search results can be broader than expected: `%` matches any sequence of characters and `_` matches a single character. This is a **search semantics control** issue, distinct from SQL injection.

If the requirement is to *match the exact text typed by the user*, you can escape the special `LIKE` characters. For example, using `!` as the escape character per SQL `ESCAPE` syntax:

~~~java
public static String escapeLikeTerm(String term) {
    return term
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

String sql = "SELECT id FROM product "
        + "WHERE product_name LIKE ? ESCAPE '!'";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    String pattern = "%" + escapeLikeTerm(searchText) + "%";
    ps.setString(1, pattern);
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
~~~

`ESCAPE` syntax, collation, case sensitivity, and pattern handling may differ across DBMSs. Verify on the target DB. Do not confuse escaping `LIKE` search characters with SQL injection prevention: **the `?` marker remains the primary defense layer**.

## 9. Defenses Accompanying Parameterization

Parameterization protects the **data → SQL syntax** boundary. To protect data access comprehensively, an application still needs multiple other controls:

| Control | Purpose | Example |
| --- | --- | --- |
| Access control checks | Prevent reading/modifying data not owned by the user | `WHERE tenant_id = ? AND id = ?` combined with application-layer authentication |
| Least-privilege DB permissions | Limit impact if one access path has a bug | Read-only account lacks `DELETE` or `DROP` privileges |
| Data validation | Reject malformed data, limit lengths and counts | ID must be positive, ID list has a cap, email meets length limits |
| Connection credential protection | Avoid exposing credentials or connection strings | Use secret storage; avoid logging passwords |
| Controlled error handling | Avoid exposing sensitive schema or SQL via API | Appropriate technical logging and generic client errors |
| Dynamic SQL path testing | Find leftover string concatenations | Audit `Statement`, `prepareStatement`, and query builder usages |

Example filtering by record ownership:

~~~java
String sql = "SELECT id, amount FROM invoice "
        + "WHERE tenant_id = ? AND id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    // authenticatedTenantId must come from verified authentication info,
    // not directly from a client-supplied tenantId field.
    ps.setLong(1, authenticatedTenantId);
    ps.setLong(2, requestedInvoiceId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            // Only process records within the authenticated tenant.
        }
    }
}
~~~

The query above has two bound values. However, **using `PreparedStatement` alone does not enforce authorization**: if the application lets users choose `authenticatedTenantId` themselves, they can still access other data even though the SQL cannot be injected.

### Stored Procedures Are No Exception

`CallableStatement` can also bind parameters:

~~~java
import java.sql.CallableStatement;

try (CallableStatement cs =
        connection.prepareCall("{call find_user_by_email(?)}")) {
    cs.setString(1, requestedEmail);
    cs.execute();
}
~~~

Binding in Java safely passes input to the procedure, but **the procedure itself can still introduce a vulnerability** if inside it concatenates parameters into dynamic SQL and executes it. In that case, appropriate parameter binding *inside the procedure* or the DB's safe syntax mechanism must be used.

## 10. Testing and Auditing

When writing JDBC code, beyond normal functional cases, test inputs with special characters to verify they are treated as **literal data**:

| Test input | Expected result when properly bound |
| --- | --- |
| `alice@example.com` | Finds only the matching email record |
| `O'Connor` | Preserves the quote in the value, no syntax error from concatenation |
| `' OR '1'='1` | Does not alter the `WHERE` structure; compared strictly as a string |
| `%` or `_` in `LIKE` search | Behaves according to the chosen wildcard/escape policy |
| Empty ID list | Handled proactively, does not generate invalid `IN ()` syntax |
| Many IDs or overly long strings | Enforces resource limits and validation |
| `sortKey` not in whitelist | Rejected before building SQL |

When auditing code, look for patterns such as:

~~~java
connection.createStatement();             // Needs review if SQL is dynamic.
connection.prepareStatement(sqlText);      // Must check how sqlText is constructed.
"WHERE id = " + requestId;                // Unsafe value concatenation pattern.
"ORDER BY " + requestedColumn;            // Uncontrolled syntax concatenation pattern.
~~~

`Statement` is not inherently wrong simply because it is used: running a **completely fixed** SQL statement with `Statement` can be injection-safe. The issue is whether **untrusted values are inserted into the SQL structure**. Likewise, ORMs or query builder libraries still need inspection wherever **raw SQL** or dynamic string concatenation is accepted.

## 11. Misconceptions to Avoid

**"Since I used `PreparedStatement`, every part of the query is safe."** False. SQL segments concatenated before calling `prepareStatement` are still injectable, especially in `ORDER BY`, table names, and dynamic `WHERE` parts.

**"Just strip single quotes from the input."** False. Blacklist character filtering both misses edge cases and corrupts valid data (such as the surname `O'Connor`). Parameter binding properly enforces the syntax-data boundary.

**"Authenticating the user is enough."** False. Authenticated users can still send inputs containing malicious SQL. Authentication, authorization, and parameterization solve different problems.

**"`IN (?)` can accept a multi-ID string."** False. One marker represents one value; multiple markers, DB-specific array/table parameters, or an equivalent supported approach are needed.

**"Using `LIKE ?` searches every character literally."** Not necessarily. `%` and `_` are wildcards under `LIKE` rules; escape them if the feature is meant for literal matching.

## 12. Quick Adoption Workflow in a JDBC Feature

1. Identify the SQL statement and classify each part as **fixed syntax** or **variable value**.
2. Place `?` for **all variable values** in the SQL; do not wrap markers in single quotes.
3. Create a `PreparedStatement` and bind values with `setXxx`/`setObject` in the **correct position and type**.
4. For column/table names, sort direction, or dynamic clauses, map choices to a **known syntax whitelist**, never inserting arbitrary strings.
5. Use `try-with-resources` to close JDBC resources; check permissions, data limits, and handle errors appropriately.
6. Test quotes, SQL-like strings, `LIKE` wildcards, `IN` lists, and every branch that builds dynamic SQL.

**Practical rule:** **write SQL as structure, pass data as parameters**. When all untrusted data goes through binding and dynamic SQL parts are controlled via fixed choices, JDBC code prevents SQL injection right at the database access boundary.
