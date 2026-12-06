# Separating SQL Structure from User-Supplied Data Values

When a Java application executes SQL, input from forms, URLs, files, or other services is often placed into query conditions. If these values are concatenated directly into an SQL string, the data can accidentally or deliberately become **part of the syntax**: a single quote terminating a string literal, an operator changing the `WHERE` condition, or an injected SQL fragment. That is the foundation of many **SQL injection** vulnerabilities.

In **JDBC (Java Database Connectivity API for relational database access)**, the standard approach is **fixing the SQL statement structure and passing values separately via `PreparedStatement`**. This lesson in the *SQL Execution* chapter explains the boundary between structure and data, the limits of `?` placeholders, and techniques for handling dynamic queries such as `ORDER BY`, `IN`, and `LIKE`.

## 1. How Do SQL Structure and Data Values Differ?

Consider a requirement: find an active account by a user-entered email address.

```sql
SELECT id, email
FROM app_account
WHERE email = ?
  AND active = ?;
```

| Component | Example | Should It Be Taken Verbatim from User Input? |
| --- | --- | --- |
| **SQL keywords and syntax** | `SELECT`, `FROM`, `WHERE`, `AND` | No: the application controls the structure |
| **Table and column names** | `app_account`, `email`, `active` | No: use fixed names or an allowlist |
| **Operators and expressions** | `=`, `AND`, `ORDER BY` | No: assemble only controlled structural choices |
| **Data values** | `"an@example.com"`, `true` | Yes: passed separately through bound parameters |
| **JDBC parameter** | `?` at positions 1, 2 | A slot for **values**, not table names or SQL fragments |

With `PreparedStatement`, the application declares the **SQL statement template** first, then calls `setXxx(index, value)` to bind values to each `?`. The driver and database management system (DBMS) treat those values as **data inside expressions**, rather than splicing them into SQL code that a user could control.

This is the principle to remember:

> **The application decides the SQL structure; external data is supplied solely as parameter values.**

This separation prevents SQL injection when used properly, while also clarifying type conversion and string-quote handling.

## 2. Why Is Direct SQL String Concatenation Dangerous?

Here is an **unsafe** pattern:

```java
String email = userInput;
String sql =
        "SELECT id FROM app_account WHERE email = '" + email + "'";

try (Statement statement = connection.createStatement();
     ResultSet result = statement.executeQuery(sql)) {
    // ...
}
```

If a user enters a normal address `an@example.com`, the resulting SQL string looks right. But suppose someone enters:

```text
' OR '1'='1
```

The concatenated SQL becomes:

```sql
SELECT id
FROM app_account
WHERE email = '' OR '1'='1';
```

The condition `'1'='1'` is always true; the query may return many accounts instead of a single email address. **This snippet illustrates only the vulnerability mechanism**: actual impact also depends on the full SQL statement, database account privileges, driver/DBMS behavior, and the data.

The problem is not single quotes alone. Whenever an external value is inserted into **SQL structure**, the application risks handing syntax control over to that data source.

Manually stripping a few characters, replacing quotes by hand, or using regular expressions to "sanitize" all inputs **is not a universal substitute for parameterization**. Escaping rules, encoding, and syntax can differ across database systems.

## 3. The Standard Solution: `PreparedStatement` and `?`

Instead of concatenating strings, fix the SQL and bind values with the corresponding setter methods:

```java
String sql = "SELECT id FROM app_account WHERE email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, userInput);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

With the same input `' OR '1'='1`, that value is passed as **an email string to match**, rather than turning into an `OR` operator in the query. Normally, the query finds no address equal to that exact string.

Several important details:

1. JDBC parameter indices start at **1**, not 0.
2. `?` stands **inside the SQL expression**, not wrapped in quotes: write `WHERE email = ?`, not `WHERE email = '?'`.
3. Each `?` represents one parameter position. If the SQL has two positions, bind all required positions before executing.
4. `setString()` is for string values; `setLong()`, `setInt()`, `setBoolean()`, `setBigDecimal()`, and `setDate()` are for their respective types. Avoid converting everything to strings and relying on the DBMS to cast implicitly.
5. `executeQuery()` is used when the statement returns a `ResultSet`; `executeUpdate()` is used for many insert/update/delete operations and returns the affected row count.
6. `try-with-resources` closes `ResultSet` and `PreparedStatement` even if a `SQLException` occurs.

JDBC provides a **standard parameterization interface**. Whether the driver uses an actual server-side prepared statement, emulates parameter transmission, or uses a caching mechanism is an implementation detail; code correctness must rest on the API's contract of passing **separate values**, not on assumptions about the wire protocol.

## 4. Complete Example: Finding an Account by Email and Status

Suppose a PostgreSQL database has the illustrative table:

```sql
CREATE TABLE app_account (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(254) NOT NULL UNIQUE,
    active BOOLEAN NOT NULL
);

INSERT INTO app_account (email, active)
VALUES ('an@example.com', TRUE),
       ('binh@example.com', FALSE);
```

The application has a validly configured `DataSource` and needs to find the ID of an **active** account. The repository can be written as:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.OptionalLong;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public OptionalLong findActiveIdByEmail(String email)
            throws SQLException {
        if (email == null || email.isBlank() || email.length() > 254) {
            throw new IllegalArgumentException("Invalid email");
        }

        final String sql =
                "SELECT id FROM app_account " +
                "WHERE email = ? AND active = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setString(1, email);
            statement.setBoolean(2, true);

            try (ResultSet result = statement.executeQuery()) {
                return result.next()
                        ? OptionalLong.of(result.getLong("id"))
                        : OptionalLong.empty();
            }
        }
    }
}
```

The method treats `email` as a **value**. `true` is also a value bound to the second position. With the sample data, `an@example.com` returns an ID; `binh@example.com` is not returned because `active = FALSE`.

The `null`/blank/length check is **business-rule validation**, not a substitute for `PreparedStatement`. Whether the email has valid formatting, whether access is permitted, and which accounts the caller may view are separate concerns to design independently.

### Data Types and `NULL` Values

Bind parameters according to their data types:

```java
statement.setLong(1, accountId);
statement.setBigDecimal(2, totalAmount);
statement.setBoolean(3, active);
```

These are sample calls on a `PreparedStatement` with three matching parameters; the variables already have appropriate types. To pass **SQL `NULL`**, use `setNull(index, sqlType)` or an appropriate `setObject()` overload:

```java
statement.setNull(1, java.sql.Types.VARCHAR);
```

Distinguish a **`NULL` value** from a **`NULL`-checking expression**. In SQL, `column = NULL` does not have the same meaning as `column IS NULL`. If the requirement is to find rows with a null column, write the `IS NULL` structure chosen by the application:

```sql
SELECT id FROM app_account WHERE deleted_at IS NULL;
```

Passing `null` into `WHERE deleted_at = ?` normally **will not** match rows where `deleted_at IS NULL`, due to SQL three-valued logic.

## 5. What Does `PreparedStatement` Protect, and What Doesn't It?

A JDBC parameter is a **value slot** in an SQL statement, not an arbitrary placeholder for syntax fragments.

| Goal | Can `?` Be Used? | Appropriate Approach |
| --- | --- | --- |
| Matching email, quantity, date | **Yes** | `WHERE email = ?`, `WHERE quantity >= ?` |
| Supplying data for `INSERT` or `UPDATE` | **Yes** | `VALUES (?, ?)`, `SET quantity = ?` |
| Values for `LIMIT`/`OFFSET` | **Depends on SQL dialect/driver** | Use placeholders if DBMS allows; validate range first |
| Choosing a table name | **No** | Fixed name or mapped from an allowlist |
| Choosing a column name in `ORDER BY` | **No** | Use an `enum`/switch mapping to fixed column names |
| Choosing `ASC` or `DESC` | **No** | Convert validated choice into fixed keywords |
| Switching `AND` to `OR` | **No** | Select structural branch defined by the application |
| Passing an entire SQL query as a command | **No** | Build SQL from controlled, safe templates |

Misconception examples:

```sql
-- Invalid for choosing a table name via parameter.
SELECT * FROM ? WHERE id = ?;

-- First parameter is a value, not turned into a sort column name.
SELECT id, email FROM app_account ORDER BY ?;
```

The second case may be accepted by some DBMSs as sorting by a **constant expression passed in**, which **does not** mean it sorts by the column named by the parameter string.

## 6. Dynamic `ORDER BY`: Mapping Column Names with an Allowlist

Suppose the UI allows sorting by `id` or `email`, ascending or descending. Selection values from HTTP remain untrusted input. Never do this:

```java
// Wrong: sortBy comes from user and is concatenated into SQL structure.
String sql = "SELECT id, email FROM app_account ORDER BY " + sortBy;
```

Instead, map accepted values to **fixed SQL fragments**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void listAccounts(
        Connection connection, String sortBy, boolean descending)
        throws SQLException {

    final String column;
    switch (sortBy) {
        case "id":
            column = "id";
            break;
        case "email":
            column = "email";
            break;
        default:
            throw new IllegalArgumentException("Invalid sort column");
    }

    String direction = descending ? "DESC" : "ASC";
    String sql = "SELECT id, email FROM app_account " +
                 "WHERE active = ? ORDER BY " + column + " " + direction;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setBoolean(1, true);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id") + " "
                        + rs.getString("email"));
            }
        }
    }
}
```

The application **allows only two valid column names** decided by code; arbitrary user strings are never concatenated directly into SQL. `ASC`/`DESC` keywords are also constructed solely from two constants. If `sortBy` can be `null`, check for `null` before `switch` or establish an explicit default.

The same principle applies to table names, schemas, aliases, SQL functions, or dynamic join conditions. When a structural part cannot use a placeholder, **build it exclusively from validated choices**. Identifier quoting rules differ across DBMSs, so no custom escaping routine can guarantee safety and correctness for every product.

## 7. Variable-Length `IN` Lists: Generate Placeholders, Never Concatenate Values

A query may need to find records matching user-selected IDs. The SQL may require a number of `?` placeholders varying with list size. **Dynamically generating the number of placeholders** is valid because the application itself controls that structure:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public static List<Long> findIds(
        Connection connection, List<Long> ids) throws SQLException {

    if (ids == null) {
        throw new IllegalArgumentException("ids must not be null");
    }
    if (ids.isEmpty()) {
        return List.of(); // Do not generate an IN () expression.
    }
    if (ids.size() > 500 || ids.contains(null)) {
        throw new IllegalArgumentException("Invalid ID list");
    }

    String placeholders = String.join(
            ", ", Collections.nCopies(ids.size(), "?"));
    String sql = "SELECT id FROM app_account WHERE id IN (" +
                 placeholders + ") ORDER BY id";

    List<Long> found = new ArrayList<>();
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        for (int i = 0; i < ids.size(); i++) {
            statement.setLong(i + 1, ids.get(i));
        }

        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                found.add(result.getLong("id"));
            }
        }
    }
    return found;
}
```

Given `ids = List.of(10L, 20L, 30L)`, the application generates:

```sql
SELECT id FROM app_account WHERE id IN (?, ?, ?) ORDER BY id;
```

The three values `10`, `20`, `30` are passed separately via `setLong()`. The limit of 500 IDs is an **illustrative application rule**, not a universal JDBC limit. Each DBMS has its own parameter-count or SQL-length limits; for very large lists, consider batching, temporary tables, array parameters, or driver-supported techniques.

**Never** use `ids.toString()` or `String.join()` on request values to insert them directly into `IN (...)`. When a dynamic structural list is needed, vary **the number of `?` markers**, never splice values into the SQL string.

## 8. Searching with `LIKE`: Parameterization Does Not Define Wildcard Meaning

`PreparedStatement` prevents an input string from altering SQL syntax, yet `%` and `_` remain **meaningful wildcards in `LIKE`**. This is not necessarily SQL injection; it is a **search semantics** issue.

Example:

```java
String sql = "SELECT id FROM app_account WHERE email LIKE ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "%" + keyword + "%");
    // ...
}
```

If `keyword` contains `%`, the user can cause the condition to match more rows than intended. If the application wants to search for the exact substring **treating `%` and `_` as literal characters**, escape wildcards per the SQL dialect in use.

Example with DBMS-supported `LIKE ... ESCAPE '!'` syntax:

```java
String rawKeyword = userInput;
String escapedKeyword = rawKeyword
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

String sql =
        "SELECT id, email FROM app_account " +
        "WHERE email LIKE ? ESCAPE '!'";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "%" + escapedKeyword + "%");
    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            System.out.println(result.getString("email"));
        }
    }
}
```

This snippet assumes `rawKeyword` is non-`null` and `connection` is valid. `ESCAPE` rules and case sensitivity vary by DBMS, collation, and column type. **Escaping wildcards achieves the intended search semantics**, while **parameter binding** is what keeps data separate from SQL syntax.

## 9. Input from Other Sources Is Still Untrusted Data

Text typed in a UI is not the only source that can cause SQL injection. Data also arrives from:

- HTTP parameters, query strings, and JSON requests.
- CSV/Excel files, partner imports, or external systems.
- Existing database rows stored earlier.
- Message queues, webhooks, and background sync data.

For example, a string containing special SQL characters is validly stored in a `display_name` column. On a later read, if the application retrieves that string and **concatenates it into another SQL query**, a vulnerability still occurs. This is commonly called **second-order SQL injection**: dangerous data is stored in one step and becomes syntax in a later step.

Maintain the `PreparedStatement` rule **at every point where SQL is constructed**, even when values come from an internal database. Input that was "already validated" or "comes from a trusted system" is not automatically safe when placed into command structure.

## 10. Parameterization Does Not Replace Other Controls

`PreparedStatement` solves the **syntax/value boundary** very effectively, yet applications still need separate controls:

| Requirement | Complementary Measure | Why It Is Still Needed |
| --- | --- | --- |
| Read/write/delete permissions | Authentication and authorization in application and DBMS | A syntactically safe SQL query can still retrieve unauthorized data |
| Valid values | Length, numeric range, format, and business-rule checks | Parameter values can be SQL-safe yet violate business rules |
| Data integrity | Keys, `NOT NULL`, `CHECK`, `FOREIGN KEY` | Blocks invalid data even when written from other sources |
| System load | List size limits, pagination, timeouts | Input values can still trigger overly expensive queries |
| Transactions | `setAutoCommit(false)`, `commit()`, `rollback()` when needed | Two syntactically valid operations may require atomicity |
| Observability | Logging query templates, error codes, timings, row counts | Needed to diagnose failures without leaking secrets |

For example, an API accepting `accountId` must not let anyone who knows an ID read every account just because the query uses `WHERE id = ?`. The application must enforce access control for the current user, and the DBMS should grant **least privilege** to the connection account.

Do not write raw passwords, tokens, or personal data into logs. When logging SQL statements and parameters for diagnostics, follow data-protection policies; many libraries support masking sensitive values.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating `input` directly into `WHERE` | Value can alter the SQL expression | Write `WHERE col = ?` and use `setXxx()` |
| Writing `WHERE email = '?'` | `?` is treated as a literal character inside an SQL string | Leave `?` standalone, outside quotes |
| Calling `setString(1, "id DESC")` to choose `ORDER BY` | Does not turn the string into a column name and SQL keyword | Map the choice to fixed SQL fragments |
| Concatenating an ID list with `ids.toString()` | Loses syntax and type control | Generate the exact number of placeholders and bind each ID |
| Thinking `LIKE ?` matches `%` literally | Search results are broader than expected | Escape wildcards per DBMS semantics if needed |
| Using `= ?` with a `NULL` parameter to find `NULL` rows | Does not match due to SQL three-valued logic | Choose `IS NULL` in the SQL structure |
| Skipping authorization checks because `PreparedStatement` is used | Users can still access unauthorized data | Enforce access control independently of SQL injection prevention |
| Believing only web input is dangerous | Data from databases/files can later be spliced into SQL | Parameterize at every execution site |
| Manually escaping quotes instead of binding | Prone to dialect, encoding, and escaping bugs | Use `PreparedStatement` for values |
| Equating parameterization with always-faster performance | False expectations regarding execution plans and drivers | Measure on actual DBMS, driver, and workload |

## 12. Structuring Code to Keep SQL Structure Clear

A maintainable architecture typically has:

1. **Service/controller layer** receiving requests, validating business options and access permissions.
2. **Repository/DAO layer** deciding which SQL statement executes and which dynamic structural choices belong to an allowlist.
3. **`PreparedStatement`** passing all external values via `setXxx()`.
4. **`DataSource`/`Connection`** allocating and managing resources; `try-with-resources` closing statements and result sets.
5. **DBMS** enforcing permissions, constraints, and appropriate transactions.

For example, given a URL with `?sort=email&descending=true`, the controller converts those two values into a valid selection type. The repository maps `email` to a fixed SQL column, `true` to the fixed string `DESC`, and binds other search criteria via `PreparedStatement`. Column names and keywords **are never taken verbatim from the URL**.

This approach keeps the boundary sharp between **developer-controlled structure** and **user-supplied values**, even when an application must construct part of its SQL dynamically.

## 13. Self-Check Questions

**Question 1.** A user enters `' OR '1'='1` in the email field. What is the difference between SQL string concatenation and `setString(1, email)`?

*Hint:* String concatenation can turn the input into an `OR` operator; `setString` passes the entire string as an email value to compare against.

**Question 2.** Can you write `SELECT * FROM ? WHERE id = ?` and bind `"app_account"` to the first position?

*Hint:* No. Placeholders are for values, not table names. Table names must be determined by application code or an allowlist.

**Question 3.** A search list has 4 IDs. Should you build `IN (1, 2, 3, 4)` via string concatenation or `IN (?, ?, ?, ?)`?

*Hint:* Generate four placeholders, then call `setLong` four times; handle the empty-list case separately.

**Question 4.** Why might `WHERE nickname LIKE ?` still need wildcard escaping even when using `PreparedStatement`?

*Hint:* Parameterization prevents input from becoming SQL syntax, while `%` and `_` still act as wildcards in a `LIKE` pattern.

**Question 5.** Data read from an internal table was "safely stored." Can it be concatenated directly into another SQL statement?

*Hint:* No. Values read from a database must still be bound as parameters if placed in value positions of a new query.

**Question 6.** `PreparedStatement` prevented SQL injection in `WHERE id = ?`. Is a user automatically allowed to view the record for any ID?

*Hint:* No. Authorization and business rules must be checked independently of parameterization.

## Takeaways

In JDBC, **`PreparedStatement` is the primary tool for keeping data values separate from SQL structure**. Write SQL templates with `?` placeholders in value positions and pass values through `setXxx()`; never concatenate raw input into statements. For dynamic structural parts such as column names, sort direction, or table names, use a **fixed set of allowed options**. For `IN`, generate the matching number of placeholders; for `LIKE`, additionally handle wildcards if business logic requires literal character matching. Finally, continue verifying data types, access permissions, transactions, and JDBC resources as separate responsibilities.
