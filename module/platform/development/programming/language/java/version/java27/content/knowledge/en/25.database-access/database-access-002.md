# PreparedStatement, query parameters, and SQL injection prevention in Java 27

Suppose a Java application receives an email from a form to look up an account. If SQL is built by directly concatenating a string from the user, the email contents can be interpreted by the database as **part of the SQL syntax**, rather than data to look up. This vulnerability belongs to the **SQL injection** class and can lead to reading unauthorized data scopes, modifying records, or other severe impacts depending on the database account's privileges.

In the **Database Access** chapter of **Java 27**, the foundational solution is using **`java.sql.PreparedStatement`** and **parameterized queries**. The SQL template is controlled by the application, while dynamic values are passed through `setString`, `setLong`, `setBigDecimal`, `setObject`, etc. This approach separates **command structure** from **data values**, even when the data contains quotes, whitespace, or characters resembling SQL keywords.

This lesson uses **current standard JDBC in Java SE 27**, combined with defensive rules from the [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet). It does not rely on manual escaping tricks, obsolete APIs, or a single specific database as the primary defense principle.

## 1. How SQL injection occurs

### 1.1. Unsafe example: concatenating input into SQL

~~~~java
// ANTI-PATTERN: never use this approach with external data.
String inputEmail = requestEmail;

String sql =
        "SELECT id, display_name FROM customers WHERE email = '"
        + inputEmail + "'";

// Statement statement = connection.createStatement();
// ResultSet rows = statement.executeQuery(sql);
~~~~

This code turns `inputEmail` into part of the **text of the SQL statement**. For example, a string containing single quotes and operators can alter the expression in the `WHERE` clause. Exact details, exploitability, and runtime behavior also depend on the SQL dialect, driver, account privileges, and database policies.

The core problem is **not** that “single quotes are dangerous characters,” but that the program placed untrusted data into **a position interpreted by the SQL parser as code**.

~~~~text
Input from HTTP / queue / file / database
                |
                v
     Concatenated into SQL text
                |
                v
       SQL parser interprets it
                |
          data and syntax
          are mixed together
~~~~

All data outside the trust boundary must follow this rule, including data read back from the database, messages sent through a message queue, or content created by another service. That data is “already stored in the database” **does not automatically make it a safe SQL fragment to concatenate**; that risk is often called *second-order SQL injection*.

### 1.2. The right way: fixed SQL and bound values

~~~~java
String sql = """
        SELECT id, display_name
        FROM customers
        WHERE email = ?
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, requestEmail);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getString("display_name"));
        }
    }
}
~~~~

The SQL template has the `?` marker where a **value** is needed. The JDBC driver receives the value via `setString(1, requestEmail)` per the `PreparedStatement` contract; that value does not become SQL syntax simply by containing characters that look like operators.

**Note on the example:** the snippet assumes `connection` is an open `java.sql.Connection` and a `customers` table with matching columns exists. To compile, import `java.sql.PreparedStatement` and `java.sql.ResultSet`. A complete example with `DataSource` appears later.

~~~~text
     Application-authored SQL template
       "... WHERE email = ?"
                 |
      marker #1 is a value
                 |
                 v
      PreparedStatement.setString(1, inputEmail)
                 |
                 v
          JDBC driver / DBMS
                 |
         treats value strictly
         as a data parameter
~~~~

This is the security-critical distinction. `PreparedStatement` is not merely another way to call `executeQuery`: when used **correctly**, it keeps user data out of the syntactic structure of the SQL statement.

## 2. Components of modern JDBC

JDBC resides primarily in the `java.sql` module, while the `DataSource` interface is in the `javax.sql` package, also part of module `java.sql`.

| Component | Role | Notes |
| --- | --- | --- |
| `DataSource` | Creates/issues `Connection`; often configured with pooling by framework/driver | Should be injected into repositories/services |
| `Connection` | Database session, owns transactions and creates statements | Close when leaving usage scope |
| `PreparedStatement` | Fixed SQL statement that may contain `?` markers and bound parameters | Used for SELECT/INSERT/UPDATE/DELETE with dynamic values |
| `ResultSet` | Cursor iterating over rows returned by a query | Close after reading; do not return past closed connection |
| `SQLException` | Reports JDBC errors, including SQLState and vendor error code | Do not display verbatim to end users |
| `SQLType` / `JDBCType` / `Types` | Represents SQL types when binding parameters or SQL NULL | Choose compatible with schema/driver |

A typical execution flow looks like:

~~~~text
     Controller / Service
            |
            v
        Repository
            |
            v
      DataSource.getConnection()
            |
            v
      Connection.prepareStatement(SQL)
            |
            v
      statement.setXxx(index, value)
            |
            v
      executeQuery / executeUpdate
            |
            v
        ResultSet / row count
            |
            v
      Domain record / DTO
            |
            v
   Close ResultSet, PreparedStatement,
   Connection via try-with-resources
~~~~

`DataSource` is the JDBC Javadoc's preferred way to obtain connections in a properly configured application; `DriverManager` remains a standard API, but is typically better suited for small examples or simple tools. A **DBMS-compatible JDBC driver** still needs to be supplied separately; the JDK does not bundle drivers for every database.

### 2.1. Common imports

~~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.JDBCType;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;
~~~~

In a named module using JDBC:

~~~~java
// module-info.java of the application module (separate illustration).
module com.example.application {
    requires java.sql;
}
~~~~

The module needs additional `requires` directives if the application uses other libraries or modules. No `--enable-preview` is needed for JDBC or `PreparedStatement` in Java 27.

## 3. Lifecycle of creating, binding, executing, and closing `PreparedStatement`

### 3.1. `?` markers are 1-based

In JDBC, the first parameter has index **1**, not 0 as in Java arrays:

~~~~java
String sql = """
        SELECT id, email, status
        FROM customers
        WHERE tenant_id = ?
          AND email = ?
          AND status = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, email);
    ps.setString(3, "ACTIVE");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
~~~~

Binding order must match the **order in which `?` markers appear in the SQL**, not the column order in the table or variable name order. If the first marker is `tenant_id`, you must call `setLong(1, tenantId)`.

In standard JDBC, `PreparedStatement` uses positional `?` markers. Some frameworks provide **named parameters** like `:email`, but that is a feature of the respective framework or driver, **not universal replacement syntax in `Connection.prepareStatement(String)`**.

### 3.2. `executeQuery()` and `executeUpdate()` do not take SQL again

| SQL command | Execution method | Result |
| --- | --- | --- |
| `SELECT` returning rows | `executeQuery()` | `ResultSet` |
| `INSERT` / `UPDATE` / `DELETE` | `executeUpdate()` | `int` affected row count |
| Large DML potentially exceeding `int` | `executeLargeUpdate()` | `long` affected row count |
| Statement with multiple result kinds | `execute()` | `boolean` indicating first result kind; requires further handling |

Contrast with `Statement.executeQuery(String sql)`: once a `PreparedStatement` has been created from an SQL template, **do not pass another SQL string at execute time**.

~~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE products SET price = ? WHERE id = ?")) {

    ps.setBigDecimal(1, new BigDecimal("120000.00"));
    ps.setLong(2, 1001L);

    int updated = ps.executeUpdate();
    System.out.println(updated); // Number of updated records
}
~~~~

Do not use `ps.executeUpdate(dynamicSql)`. On `PreparedStatement`, the `Statement` overloads taking an SQL `String` are not the proper way to execute and per the Javadoc are rejected with `SQLException`. The SQL was already defined in `prepareStatement`.

### 3.3. `try-with-resources` keeps resource lifecycles explicit

~~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT id, display_name FROM customers WHERE id = ?")) {

    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString("display_name"));
        }
    }
}
~~~~

`Connection`, `PreparedStatement`, and `ResultSet` can all be closed with `try-with-resources`. Upon leaving the block, resources are closed even if an exception occurs. With a pooled `DataSource`, `Connection.close()` usually returns the connection to the pool depending on the implementation, not necessarily closing the physical socket.

Do not store `ResultSet` or `PreparedStatement` in a singleton service field and use it after the connection is closed. For repository APIs, read the data into a standalone record/DTO before returning the result to the caller.

### 3.4. `PreparedStatement` can be reused within connection ownership scope

~~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE products SET quantity = ? WHERE id = ?")) {

    ps.setInt(1, 15);
    ps.setLong(2, 101L);
    ps.executeUpdate();

    ps.setInt(1, 20);
    ps.setLong(2, 102L);
    ps.executeUpdate();
}
~~~~

When reusing a statement, **previous parameter values may remain bound** until overwritten or `clearParameters()` is called. To avoid bugs with stale values, bind all parameters completely for every run. `clearParameters` clears bound values, without altering the statement's SQL structure.

Performance gains from preparing and reusing SQL depend on the JDBC driver and DBMS; do not infer that every `prepareStatement` is server-precompiled exactly once, or automatically faster across all workloads. **Separating code and data to prevent injection remains the primary reason**, even when performance matches another execution mode.

## 4. Choosing `setXxx` by data type

`setXxx` methods convert Java data into an SQL type compatible with the corresponding marker. Know your schema and driver capabilities, avoiding unnecessary reliance on implicit type coercion.

| Java data | Common binding approach | Notes |
| --- | --- | --- |
| `String` | `setString(index, text)` | Compatible with matching text fields |
| `int` / `Integer` | `setInt(index, value)` | Primitive values cannot represent SQL NULL |
| `long` / `Long` | `setLong(index, value)` | Ensure column range is large enough |
| `boolean` | `setBoolean(index, value)` | SQL type and mapping vary by DB/driver |
| `BigDecimal` | `setBigDecimal(index, amount)` | Suitable for DECIMAL/NUMERIC monetary columns |
| `LocalDate` | `setObject(index, date)` or overload specifying SQL type | JDBC 4.2+ support; verify driver |
| `LocalDateTime` | `setObject(index, dateTime)` | Does not carry a time zone |
| `OffsetDateTime` | `setObject(index, value)` | TIMESTAMP WITH TIME ZONE and mapping depend on driver |
| SQL `NULL` | `setNull(index, Types.VARCHAR)`, etc. | Explicit SQL type declaration |
| Custom values | `setObject(index, value, JDBCType.DECIMAL)` or matching overload | Avoids ambiguous conversion |

Example:

~~~~java
import java.math.BigDecimal;
import java.sql.JDBCType;
import java.sql.PreparedStatement;
import java.time.LocalDate;

try (PreparedStatement ps = connection.prepareStatement("""
        INSERT INTO invoices (customer_id, amount, issued_on)
        VALUES (?, ?, ?)
        """)) {

    ps.setLong(1, 101L);
    ps.setBigDecimal(2, new BigDecimal("158000.50"));
    ps.setObject(3, LocalDate.of(2026, 11, 27), JDBCType.DATE);

    int inserted = ps.executeUpdate();
}
~~~~

**Do not habitually use `double` for money** when the application requires decimal precision. `BigDecimal` paired with a `DECIMAL/NUMERIC` column with clearly defined precision/scale is usually more appropriate; verify rounding policies and column limits at the business layer.

### 4.1. Binding SQL NULL with the right type

`NULL` is not the same as the string `"null"` and not the same as an empty string. For example, to allow an absent phone number:

~~~~java
import java.sql.PreparedStatement;
import java.sql.Types;

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE customers SET phone_number = ? WHERE id = ?")) {

    if (phoneNumber == null) {
        ps.setNull(1, Types.VARCHAR);
    } else {
        ps.setString(1, phoneNumber);
    }

    ps.setLong(2, customerId);
    ps.executeUpdate();
}
~~~~

The Javadoc requires `setNull(parameterIndex, sqlType)` to provide an explicit SQL type. `setObject(index, null)` can face type-inference issues or varying behavior across drivers; specify the target type when passing null for a particular column.

**Note:** `WHERE column = ?` with SQL NULL bound **is not equivalent to** `WHERE column IS NULL` due to SQL's three-valued logic. If business logic needs to filter rows where a column is NULL, construct the appropriate SQL template (structure chosen by code), rather than expecting `setNull` to turn `=` into `IS NULL`.

### 4.2. Reading SQL NULL results

~~~~java
String phone = rs.getString("phone_number");
// SQL NULL -> Java null with reference getters like getString.

int count = rs.getInt("optional_count");
if (rs.wasNull()) {
    // The optional_count column in the current row is SQL NULL.
}
~~~~

With primitive getters, JDBC may return a default value such as 0 for SQL NULL; call `wasNull()` immediately after the getter being checked to distinguish it. For suitable reference types, `getObject(column, TargetClass.class)` can return `null` on SQL NULL, depending on driver-supported mappings.

### 4.3. Temporal types should have clear semantics

`LocalDate` corresponds to a date without time of day; `LocalDateTime` corresponds to date and time **without offset/zone**. `OffsetDateTime` carries an offset, though driver/DBMS capabilities must be checked. Do not treat `LocalDateTime` as a UTC instant by assuming every server shares the same time zone.

~~~~java
import java.time.LocalDate;

LocalDate issuedOn = rs.getObject("issued_on", LocalDate.class);
~~~~

Modern JDBC drivers generally support `java.time` types per JDBC 4.2, but you should not promise that every DBMS maps every temporal type identically; verify schema, driver, precision, and the application's time zone policy.

## 5. `?` parameters represent **values** only, not SQL syntax

This is the most important limitation to understand after learning `PreparedStatement`. A `?` marker normally appears where SQL expects a **value expression**, for example:

~~~~sql
SELECT id FROM customers WHERE email = ?
UPDATE products SET price = ? WHERE id = ?
INSERT INTO orders (customer_id, total) VALUES (?, ?)
~~~~

However, markers cannot replace **table names, column names, schema names, operators, or SQL keywords**:

~~~~sql
-- INCORRECT: a marker is not a table name.
SELECT * FROM ?

-- INCORRECT: a marker is not a column name to sort by.
SELECT id FROM customers ORDER BY ?

-- INCORRECT: a marker does not represent a sort direction.
SELECT id FROM customers ORDER BY id ?
~~~~

Even if a DBMS accepts `ORDER BY ?` as an expression/constant value, that **does not mean** the bound content is interpreted as a column name for sorting. Do not solve this by dropping markers and concatenating input text directly.

### 5.1. Allowlist for column names and sort directions

If a client needs to choose how to sort a customer list, map each permitted option to a **fixed SQL fragment owned by the application**:

~~~~java
import java.util.Objects;

static String sortColumn(String requested) {
    return switch (Objects.requireNonNull(requested)) {
        case "name" -> "display_name";
        case "created" -> "created_at";
        default -> throw new IllegalArgumentException("Unsupported sort field");
    };
}

static String sortDirection(String requested) {
    return switch (Objects.requireNonNull(requested)) {
        case "asc" -> "ASC";
        case "desc" -> "DESC";
        default -> throw new IllegalArgumentException("Unsupported direction");
    };
}

static String buildListSql(String field, String direction) {
    String column = sortColumn(field);
    String order = sortDirection(direction);

    // Only interpolates two fixed strings returned by the switch expressions above.
    return """
            SELECT id, display_name, created_at
            FROM customers
            WHERE tenant_id = ?
            ORDER BY %s %s, id ASC
            """.formatted(column, order);
}
~~~~

Once the SQL template has selected a valid structure, continue binding **values**:

~~~~java
try (PreparedStatement ps = connection.prepareStatement(
        buildListSql("name", "asc"))) {

    ps.setLong(1, tenantId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("display_name"));
        }
    }
}
~~~~

**The safety of this example comes from the allowlist**, not from any special way of formatting strings. The caller cannot inject `"name; DELETE ..."` into SQL because `switch` rejects anything outside the known fixed choices.

If the product only has a few sort modes, you can write separate SQL queries outright to reduce dynamic branches. When a multi-column `ORDER BY` expression is needed, map the entire **fixed SQL expression** per published option. Do not turn “regex-checked column name” into arbitrary access to every table column.

### 5.2. Do not use manual escaping instead of parameters

An often suggested but unreliable fix is manually escaping quotes or backslashes:

~~~~java
// ANTI-PATTERN: do not treat replacing quotes as a primary defense layer.
String supposedlyEscaped = userValue.replace("'", "''");
String sql = "SELECT * FROM customers WHERE email = '" +
        supposedlyEscaped + "'";
~~~~

Escaping rules vary with dialect, configuration, and SQL context. The **correct** measure is binding values with `PreparedStatement`, not manually turning user strings into SQL literals. OWASP also recommends preventing SQL injection via parameterization and allowlists for structural parts.

### 5.3. PreparedStatement cannot fix SQL dangerously concatenated **before preparing**

~~~~java
// STILL UNSAFE:
String sql = "SELECT id FROM customers WHERE email = '" +
        userEmail + "' AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    // userEmail is already inside SQL syntax prior to prepare.
}
~~~~

Adding `PreparedStatement` after untrusted data has already been mixed into SQL **does not undo the flaw**. All **dynamic values** must go through binding; parts of SQL that cannot be bound must be chosen from structures controlled by the application.

## 6. Searching with `LIKE`: parameterization and wildcard rules

With `LIKE`, `%` and `_` are SQL wildcards. There are **two independent requirements**:

1. **Prevent SQL injection:** bind the input as a value using `setString`.
2. **Preserve search semantics:** decide whether user-provided `%`/`_` act as wildcards or literal characters.

### 6.1. Searching text containing a keyword

~~~~java
String sql = """
        SELECT id, display_name
        FROM customers
        WHERE tenant_id = ?
          AND display_name LIKE ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, "%" + keyword + "%");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("display_name"));
        }
    }
}
~~~~

This snippet **does not open SQL injection** via `keyword`, but it does allow `%` and `_` supplied by the user to influence the **LIKE pattern**. If the product intentionally supports wildcard search, those semantics may be valid; if the product requires **literal** matching, handle it separately.

### 6.2. Matching `%` and `_` literally

Standard SQL supports the `ESCAPE` clause to specify an escape character for `LIKE`. For example, choosing `!` (check how your DBMS/dialect implements it):

~~~~java
static String escapeLikeLiteral(String value) {
    return value
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

String sql = """
        SELECT id, display_name
        FROM customers
        WHERE tenant_id = ?
          AND display_name LIKE ? ESCAPE '!'
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setString(2, "%" + escapeLikeLiteral(keyword) + "%");

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(rs.getString("display_name"));
        }
    }
}
~~~~

**Do not confuse the two escaping layers:** `escapeLikeLiteral` only makes wildcard characters **literal inside the LIKE pattern**. It is **not** a standalone SQL injection defense. Data must still be bound via `setString`. Escape character choice, collation, case sensitivity, and standard SQL vs. dialect behavior must be tested on the real DBMS.

**Performance limitation:** patterns like `LIKE '%keyword%'` usually struggle to use standard B-tree indexes; applications with heavy search needs may require full-text search or specialized DBMS index structures. Parameterization does not automatically make a slow query fast.

## 7. `IN` queries with a dynamic number of parameters

For a list of IDs sent by a client, the **wrong** approach is building a numeric list by directly concatenating user input:

~~~~java
// ANTI-PATTERN:
String sql = "SELECT id FROM products WHERE id IN (" +
        rawIdsFromRequest + ")";
~~~~

Instead, validate the element count and generate **exactly N `?` markers**, binding each ID individually. Because the markers are generated by the application, no SQL syntax comes from the content of any ID.

~~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

static List<Long> findPresentIds(Connection connection, List<Long> ids)
        throws SQLException {

    Objects.requireNonNull(connection, "connection");
    List<Long> input = List.copyOf(Objects.requireNonNull(ids, "ids"));

    if (input.isEmpty()) {
        return List.of();
    }
    if (input.size() > 500) {
        throw new IllegalArgumentException("Too many IDs");
    }

    String markers = String.join(
            ", ", Collections.nCopies(input.size(), "?"));
    String sql = "SELECT id FROM products WHERE id IN (" + markers + ")";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        for (int i = 0; i < input.size(); i++) {
            ps.setLong(i + 1, input.get(i));
        }

        List<Long> found = new ArrayList<>();
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                found.add(rs.getLong("id"));
            }
        }
        return List.copyOf(found);
    }
}
~~~~

**Points to remember:**

- `List.copyOf` rejects nulls in the list and isolates structure from subsequent mutations. If the input can be modified concurrently, copying still requires an appropriate synchronization policy.
- `String.join` only joins **programmatically generated `?` tokens**, never ID values.
- JDBC indices start at 1, so call `setLong(i + 1, input.get(i))`.
- If the list is empty, return immediately; do not generate `IN ()` assuming all DBMSs accept it.
- The limit of 500 is merely an **example application policy**; each DBMS/driver has different marker, SQL length, packet, and performance limits.
- `IN` does not guarantee result order matches the input list order; deterministic ordering requires `ORDER BY` and a matching policy.

Some DBMSs support **array parameters** or table-valued parameters that can be more efficient for very large ID sets, though syntax and driver support vary. Do not assume `setArray` is a direct drop-in equivalent for every `WHERE id IN (?)` form across databases.

## 8. Strongly typed repositories and data layer separation

The following example uses a system-provided `javax.sql.DataSource`, obtains a `Connection` per operation, binds every dynamic value, enforces tenant scoping, and maps `ResultSet` rows into a standalone record.

Assume the `customers` table has these columns:

~~~~sql
-- Logical schema illustration; exact DDL and constraints depend on DBMS.
customers (
    id             BIGINT,
    tenant_id      BIGINT,
    email          VARCHAR(...),
    display_name   VARCHAR(...),
    registered_on  DATE
)
~~~~

**Business invariant:** `(tenant_id, email)` must be a unique pair. Ensure a real **unique constraint/index in the database** per the actual schema design, rather than relying solely on `if (!rs.next())`.

A complete Java source file, savable as `CustomerRepository.java` (running requires a configured JDBC driver, DataSource, and real schema):

~~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {

    public record Customer(
            long id,
            String displayName,
            LocalDate registeredOn) {
    }

    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(
                dataSource, "dataSource");
    }

    public Optional<Customer> findByEmail(
            long tenantId, String email) throws SQLException {

        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }
        Objects.requireNonNull(email, "email");
        if (email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }

        final String sql = """
                SELECT id, display_name, registered_on
                FROM customers
                WHERE tenant_id = ?
                  AND email = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, tenantId);
            ps.setString(2, email);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Customer customer = new Customer(
                        rs.getLong("id"),
                        rs.getString("display_name"),
                        rs.getObject("registered_on", LocalDate.class));

                if (rs.next()) {
                    throw new SQLException(
                            "Expected a unique customer per tenant and email");
                }
                return Optional.of(customer);
            }
        }
    }

    public boolean updateDisplayName(
            long tenantId, long customerId, String newName)
            throws SQLException {

        if (tenantId <= 0 || customerId <= 0) {
            throw new IllegalArgumentException("Invalid identifier");
        }
        Objects.requireNonNull(newName, "newName");
        if (newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }

        final String sql = """
                UPDATE customers
                SET display_name = ?
                WHERE tenant_id = ?
                  AND id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setString(1, newName);
            ps.setLong(2, tenantId);
            ps.setLong(3, customerId);

            int rows = ps.executeUpdate();
            if (rows > 1) {
                throw new SQLException(
                        "Unexpected number of updated customer rows: " + rows);
            }
            return rows == 1;
        }
    }
}
~~~~

### 8.1. Why is this example well-structured?

1. **Clear contract:** `findByEmail` returns `Optional<Customer>`, not a `ResultSet` tied to an open connection.
2. **Externally managed connection source:** the repository receives a `DataSource`, rather than hardcoding usernames/passwords or creating a new connection pool on every call.
3. **Fixed SQL structure:** `email`, `tenantId`, `newName`, and `customerId` are all bound.
4. **Type and domain validation:** non-positive IDs and blank names/emails are rejected. This is complementary validation, not a replacement for parameter binding.
5. **Tenant scoping:** SQL includes `WHERE tenant_id = ?` to restrict data to a tenant ID **established by a trusted authentication context**. If a caller can arbitrarily choose someone else's tenant ID, the query still prevents injection but **does not prevent unauthorized access**.
6. **Proper resource closing:** `Connection`, `PreparedStatement`, and `ResultSet` are all closed within their blocks.
7. **Temporal type reading:** `getObject("registered_on", LocalDate.class)` fits JDBC drivers supporting `DATE` to `LocalDate` mapping.
8. **Row-count assertion:** the code detects unexpected duplicate rows; the database needs a real unique constraint to enforce the invariant under concurrency.

In `updateDisplayName`, if `executeUpdate` actually modifies more than one row while the connection is in **auto-commit** mode (the default), throwing an exception afterward **does not automatically roll back** the change that already happened. Therefore, uniqueness of `(tenant_id, id)` must be guaranteed by database keys/constraints, and if multiple operations must succeed or fail together, a transaction must be used as shown in the next section.

### 8.2. Do not turn the repository into the sole “SQL injection guard”

`PreparedStatement` stops bound data from being parsed as SQL syntax. It **does not** determine whether a user is authorized to view a customer, whether a tenant ID is trustworthy, or which columns a request is permitted to modify. Authentication, authorization, data scoping, and database constraints must still exist.

## 9. `PreparedStatement` inside a transaction

Query parameterization and transactions solve **two distinct problems**:

- **Parameter binding:** keeps untrusted data out of SQL syntax.
- **Transaction:** groups related operations into a consistent unit that is committed or rolled back by policy.

A unit of work can run multiple `PreparedStatement`s on the **same `Connection`** to ensure transactionality. Opening a new connection for each individual statement and calling `commit` on a different connection **will not** group those statements into the same transaction.

### 9.1. Balance transfer example inside a transaction

Assume the database has an `accounts(tenant_id, id, balance)` table with `DECIMAL/NUMERIC` balances and each `(tenant_id, id)` pair is unique. The following example uses fixed-structure SQL statements and binds all values.

The illustrative program `AccountTransferRepository.java` compiles with an appropriate `DataSource`; running requires a real JDBC driver, schema, transaction support, and DBMS configuration.

~~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class AccountTransferRepository {
    private final DataSource dataSource;

    public AccountTransferRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(
            long tenantId,
            long sourceId,
            long targetId,
            BigDecimal amount) throws SQLException {

        Objects.requireNonNull(amount, "amount");
        if (tenantId <= 0 || sourceId <= 0 || targetId <= 0
                || sourceId == targetId || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        final String withdrawSql = """
                UPDATE accounts
                SET balance = balance - ?
                WHERE tenant_id = ?
                  AND id = ?
                  AND balance >= ?
                """;

        final String depositSql = """
                UPDATE accounts
                SET balance = balance + ?
                WHERE tenant_id = ?
                  AND id = ?
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement withdraw =
                             connection.prepareStatement(withdrawSql);
                     PreparedStatement deposit =
                             connection.prepareStatement(depositSql)) {

                    withdraw.setBigDecimal(1, amount);
                    withdraw.setLong(2, tenantId);
                    withdraw.setLong(3, sourceId);
                    withdraw.setBigDecimal(4, amount);

                    if (withdraw.executeUpdate() != 1) {
                        throw new SQLException(
                                "Source not found or insufficient balance");
                    }

                    deposit.setBigDecimal(1, amount);
                    deposit.setLong(2, tenantId);
                    deposit.setLong(3, targetId);

                    if (deposit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Target account not found");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~~

Review these design decisions carefully:

1. `setAutoCommit(false)` initiates explicit commit management for the owned connection.
2. The debit statement checks `balance >= ?` **directly inside the SQL UPDATE**, reducing risk when concurrent transactions touch the same account compared to an unlocked “SELECT balance then check in Java.”
3. Both source and target include `tenant_id = ?`; `tenantId` must originate from a trusted authentication context.
4. Both commands run on the **same connection and transaction**; `commit` is called only after both succeed.
5. If SQL or row-count checks fail, `rollback` is attempted; any rollback failure is attached to the original exception as a *suppressed exception* so the root cause is not lost.
6. `try-with-resources` closes statements and the connection upon scope exit, even on exception.

**Do not treat this example as a complete banking system.** You also must design `DECIMAL` precision, amount limits, isolation/locking, deadlock handling, idempotency, auditing, quotas, retry policies, reconciliation, and transaction durability. Actual rollback/transaction capabilities depend on the DBMS, storage engine, and driver; verify during deployment.

### 9.2. Why not toggle auto-commit arbitrarily on a shared connection?

A `Connection` is a **session** carrying state such as auto-commit and transaction isolation. Do not keep one shared connection for multiple concurrent requests and let them call `setAutoCommit`, `commit`, or `rollback` on the same object.

The example above obtains its own connection, owns it for the method's scope, and closes it upon completion. In an application with a connection pool, closing normally returns the connection to the pool, and the pool must be configured so connection state is managed properly. If the caller passes a connection into a method instead of the repository owning it, conventions must clearly specify **who manages the transaction and who may commit/close**.

### 9.3. Transactions do not replace parameter binding

If SQL is still concatenated from user data, running it inside a transaction **does not prevent SQL injection**. Conversely, using `PreparedStatement` does not replace committing/rolling back multi-step operations as consistency requires.

## 10. Batch updates and varying parameters per record

When many value sets share one SQL template, you can use `PreparedStatement.addBatch()` and `executeBatch()`. Each `addBatch()` captures the current set of parameter values into the batch:

~~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

static int[] insertTags(
        Connection connection, long tenantId, List<String> tags)
        throws SQLException {

    String sql = """
            INSERT INTO tags (tenant_id, tag_name)
            VALUES (?, ?)
            """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        for (String tag : tags) {
            ps.setLong(1, tenantId);
            ps.setString(2, tag);
            ps.addBatch();
        }
        return ps.executeBatch();
    }
}
~~~~

This code is an **illustrative method**, placed inside a class with proper configuration and validation. When the tag list comes from a request, bound the element count, each tag's length, and avoid logging sensitive data. Even across many batch rows, **every value is still bound**.

### 10.1. Batches do not automatically all-succeed or all-fail

`executeBatch` returns an array of counts corresponding to the commands, with special values:

| Value | Meaning |
| --- | --- |
| `0, 1, 2, ...` | Affected row count reported by the driver |
| `Statement.SUCCESS_NO_INFO` | Command succeeded, but exact row count is unknown |
| `Statement.EXECUTE_FAILED` | Command failed when the driver continued the batch after an error |

When a command in a batch fails, JDBC may throw `BatchUpdateException`. By specification, the driver **may stop immediately or continue executing remaining commands**; `getUpdateCounts()` and `getLargeUpdateCounts()` provide progress information per contract.

If business logic requires an **atomic batch**, place the batch inside a transaction on a transaction-capable connection and roll back on error. Do not assume `addBatch` or `executeBatch` alone provides a transaction.

### 10.2. `clearParameters` does not clear SQL structure

`clearParameters()` removes bound values on a `PreparedStatement`. `clearBatch()` clears the queued commands added to the batch. The two operations are distinct:

~~~~java
ps.clearParameters(); // Clears current bound parameter values.
ps.clearBatch();      // Clears pending command sets in the batch.
~~~~

Do not reuse one shared `PreparedStatement` across multiple threads. Because a statement holds **parameter, result set, and batch state**, two concurrent requests binding values risk overwriting each other without proper ownership and synchronization.

## 11. Retrieving auto-generated keys

If the database generates an ID on `INSERT`, JDBC can request generated keys via `Statement.RETURN_GENERATED_KEYS`:

~~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static long createCustomer(
        Connection connection, long tenantId, String email)
        throws SQLException {

    String sql = """
            INSERT INTO customers (tenant_id, email)
            VALUES (?, ?)
            """;

    try (PreparedStatement ps = connection.prepareStatement(
            sql, Statement.RETURN_GENERATED_KEYS)) {

        ps.setLong(1, tenantId);
        ps.setString(2, email);

        if (ps.executeUpdate() != 1) {
            throw new SQLException("Insert did not affect one row");
        }

        try (ResultSet generated = ps.getGeneratedKeys()) {
            if (!generated.next()) {
                throw new SQLException("No generated key returned");
            }
            return generated.getLong(1);
        }
    }
}
~~~~

Generated-key retrieval capability and returned key shape **depend on the driver/DBMS/schema**. Some systems support `RETURNING` syntax or custom identity mechanisms; if portability is required, verify the contract of the driver in use. Do not fetch a newly inserted key by running `SELECT MAX(id)`: the table-wide maximum is not guaranteed to belong to the record just inserted when concurrent transactions run.

## 12. Resources, timeouts, and connection pools

### 12.1. Limiting query execution time

`PreparedStatement` inherits `Statement.setQueryTimeout(int seconds)`:

~~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, display_name FROM customers WHERE tenant_id = ?")) {

    ps.setQueryTimeout(5); // Execution limit per JDBC driver/DBMS capabilities.
    ps.setLong(1, tenantId);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read row by row or apply reasonable output limits.
        }
    }
}
~~~~

When the timeout expires, the driver may throw `SQLTimeoutException` and **at least attempt to cancel the running statement** per the API contract. There is **no guarantee** that every DBMS halts execution at the exact instant or rolls back all side effects. Combine server-side timeouts, network timeouts, and request limits according to system configuration.

`setQueryTimeout(0)` normally means no limit via this mechanism. Do not allow untrusted clients to pick arbitrarily large or infinite timeouts for heavy queries.

### 12.2. Limiting returned data

A `SELECT` safe from SQL injection can still read **millions of rows** if unbounded. For paginated APIs, use the pagination clauses supported by the DBMS along with value parameters where the dialect/driver allows:

~~~~java
// LIMIT / OFFSET syntax illustrated for dialects that support it.
String sql = """
        SELECT id, display_name
        FROM customers
        WHERE tenant_id = ?
        ORDER BY id
        LIMIT ? OFFSET ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setInt(2, Math.min(requestedPageSize, 100));
    ps.setInt(3, offset);

    try (ResultSet rs = ps.executeQuery()) {
        // Construct DTOs only for the rows to return.
    }
}
~~~~

In practice, also validate `requestedPageSize > 0`, `offset >= 0`, protect against integer overflow when computing offsets, and ensure deterministic sort order. Pagination SQL differs across DBMSs; do not treat `LIMIT ? OFFSET ?` as universal JDBC syntax.

### 12.3. Statement reuse and pools

**Do not** retain a `PreparedStatement` created from connection X and use it on connection Y. A `PreparedStatement` is tied to the connection that created it and holds parameter/cursor state; normally an operation should own a statement within a short scope.

Connection pools and JDBC drivers may offer **statement caching** to reduce query preparation overhead, but check the implementation and real workload. Do not hand-roll a global map cache holding open `PreparedStatement` instances to “speed things up”; that easily causes state bugs, connection errors, concurrency issues, and resource leaks.

### 12.4. Avoiding unbounded blocking and expired resources

In a request-handling pipeline, attend to all of:

- Pool **connection acquisition timeout**.
- Driver/DBMS **query timeout**.
- **Network timeout** and genuine cancellation capability.
- **Row limits, payload size limits, and concurrency limits**.
- **Closing resources when no longer needed**, even when code throws an exception.

Traditional JDBC is a **blocking** API. Running it on modern Java virtual threads can help manage more I/O-waiting tasks in some systems, but it does not alter SQL authorization, make queries faster, or create more physical connections in the pool. Bounding **connection counts and DBMS load** remains crucial.

## 13. Defense in depth against SQL injection

**Properly used `PreparedStatement` is the primary control for values in SQL**, but protecting a real system requires multiple layers.

### 13.1. Complementary input validation, not a replacement for binding

Suppose an API accepts a product code consisting of uppercase ASCII letters, digits, and hyphens, up to 32 characters long:

~~~~java
import java.util.regex.Pattern;

private static final Pattern PRODUCT_CODE =
        Pattern.compile("[A-Z0-9-]{1,32}");

static String requireProductCode(String raw) {
    if (raw == null || !PRODUCT_CODE.matcher(raw).matches()) {
        throw new IllegalArgumentException("Invalid product code");
    }
    return raw;
}
~~~~

This is **business validation**: ensuring the code has valid structure, not replacing `PreparedStatement`. When using it as a query condition:

~~~~java
ps.setString(1, requireProductCode(userProductCode));
~~~~

You still must bind even after passing a regex. A seemingly “strict” regex can still have flaws, while free-text fields like names, addresses, and notes legitimately need quotes and many Unicode characters; you cannot ban all special characters in place of parameterization.

**Do not confuse SQL injection checks with authorization.** A syntactically valid product code does not necessarily belong to the current tenant or user.

### 13.2. Least-privilege database accounts

A read-only reporting account does not need `INSERT`, `UPDATE`, `DELETE`, or `DROP TABLE` privileges. A worker writing only a few tables should not be granted DBA privileges “for operational convenience.”

Depending on architecture:

- Create dedicated accounts per service or responsibility group.
- Grant only `SELECT`/`INSERT`/`UPDATE`/`DELETE` on the tables or views actually needed.
- To hide sensitive columns, consider views exposing only permitted data and grant privileges accordingly.
- Manage credentials through a secret manager or secure config mechanism; never commit passwords to source code.
- Do not share a single full-admin DB account across all application requests.

Least privilege limits blast radius if another bug occurs, though it does not make dynamic SQL concatenation safe.

### 13.3. User/tenant scoping constraints

A **perfectly parameterized** query can still leak data if the application layer accepts an arbitrary `tenantId` sent by the user:

~~~~java
// SQL is injection-safe, but tenantId must come from a trusted context.
String sql = """
        SELECT id, display_name
        FROM customers
        WHERE tenant_id = ?
          AND id = ?
        """;
~~~~

Obtain the tenant ID from an authenticated, authorized session or identity; do not assume `setLong(1, tenantId)` verifies access rights. If the DBMS supports row-level security, it can be added as an extra layer **after thorough configuration**.

### 13.4. Stored procedures do not automatically eliminate injection

Calling a stored procedure with parameters:

~~~~java
try (CallableStatement call = connection.prepareCall(
        "{call update_account_status(?, ?)}")) {

    call.setLong(1, customerId);
    call.setString(2, status);
    call.execute();
}
~~~~

This safely binds the call arguments on the **Java side**, yet the stored procedure can still construct **unsafe dynamic SQL internally** by concatenating parameters into a command string. Review the DBMS-side code as well and apply parameterization inside server-side dynamic SQL where present.

**Note:** compiling the snippet requires importing `java.sql.CallableStatement`; procedure names and parameter conventions vary by DBMS. Allowing the application to invoke procedures should be paired with strictly necessary privileges.

### 13.5. ORM/JPQL/HQL can also suffer from injection

An ORM is not an automatic guarantee if code still concatenates untrusted data into dynamic queries. With JPA/Hibernate, use the framework's **named/bound parameters** rather than building JPQL/HQL strings containing user literals.

Illustrative **principle**:

~~~~java
// ANTI-PATTERN for an ORM API, not JDBC:
// "from Customer c where c.email = '" + userEmail + "'"

// Right direction: fixed query with named parameter supported by the ORM.
// "from Customer c where c.email = :email"
// query.setParameter("email", userEmail);
~~~~

Allowlist policies for property names, sort directions, and dynamic query structure fragments are still required whenever a framework supports dynamic query construction.

### 13.6. Do not log secrets when handling SQLException

For JDBC error diagnostics, `SQLException` exposes:

- `getSQLState()`: SQL status code per driver convention.
- `getErrorCode()`: DBMS/driver-specific error code.
- `getNextException()`: chained supplementary exceptions.

~~~~java
try {
    repositoryOperation();
} catch (SQLException exception) {
    System.err.println(
            "Database operation failed; SQLState=" +
            exception.getSQLState() +
            ", vendorCode=" + exception.getErrorCode());
    throw exception;
}
~~~~

This is an **illustrative handling pattern** inside a method declaring `throws SQLException`. Production systems normally use loggers, tracing, and unified error classification. Never log passwords, access tokens, sensitive data fields, or full statements with undisclosed parameters directly.

Some DBMS errors can reveal table names, schema structure, constraints, or query details in `getMessage()`. The HTTP layer should return standardized messages; internal logs should have restricted access and data-masking policies.

## 14. Testing injection resistance and query correctness

Do not test only the happy path with an email like `hello@example.test`. Verify that inputs containing special characters remain **data values**, do not alter SQL structure, and that the repository only returns records within the permitted scope.

### 14.1. Input categories to test

| Category | Example input | Expectation |
| --- | --- | --- |
| Normal value | `ana@example.test` | Looks up the right user if present |
| Valid single quote in text | `O'Connor` | Stored/found literally without SQL syntax error |
| SQL-condition-like string | `' OR '1'='1` | Bound as a value; does not broaden results |
| Unicode characters | `Nguyễn An` | Handled per schema/driver without stripping characters |
| Empty string | `""` | Follows validation contract; does not generate broader query |
| `null` | SQL NULL or Java null | Handled via `setNull` or explicit validation |
| `%` and `_` in LIKE | `100%_real` | Follows documented wildcard or literal policy |
| Oversized string | 10,000 characters | Rejected/bounded per schema or policy |
| Unknown column name | `unknown_column` | Rejected by allowlist |
| Unknown sort direction | `desc; ...` | Rejected by allowlist, never concatenated |
| Empty IN array | `[]` | Returns empty or custom policy, never invalid SQL |
| Oversized IN array | 10,000 IDs | Bounded or uses designed DBMS mechanism |
| Another tenant's ID | Valid ID without permission | Rejected at authorization layer, no data leak |

These examples represent **defensive testing in an authorized system**. Do not emit full test payload strings into production logs when they may contain real customer data.

### 14.2. Integration testing with a real database

Mocking `DataSource` or `PreparedStatement` can check **setter ordering**, yet cannot prove all issues involving SQL dialect, data types, collation, transactions, or drivers.

Against an authorized test database:

1. Create a test schema with constraints and known sample data.
2. Call the repository with normal inputs and inputs containing special characters.
3. Verify returned row counts/IDs, tenant scoping, and that data was not unexpectedly altered.
4. Verify rollback when the second operation fails.
5. Verify batch failures, generated keys, SQL NULL, and `LocalDate` if used by the application.
6. Verify timeouts/row limits against the real driver if operationally required.
7. Clean up test data or roll back the test transaction per environment policy.

Never run potentially destructive test patterns against a production database. Test environments must use dedicated accounts with minimum required privileges.

### 14.3. Example repository test with known data

Suppose the test table has exactly one customer with `(tenant_id=10, email="ana@example.test")` and no customer with an SQL-like string:

~~~~java
CustomerRepository repository =
        new CustomerRepository(testDataSource);

System.out.println(
        repository.findByEmail(10L, "ana@example.test").isPresent());
// true

System.out.println(
        repository.findByEmail(10L, "' OR '1'='1").isEmpty());
// true, assuming the test database has no such literal email.
~~~~

This snippet **is not a standalone program** because it requires `CustomerRepository` from the earlier example and a configured `testDataSource`. What it verifies is that the special search string **does not alter the WHERE structure**; results strictly reflect the test data.

### 14.4. Concurrency and connection management testing

If a repository serves multiple requests:

- Do not share the same `PreparedStatement` instance across concurrent requests.
- Do not use a single connection for the entire application and interleave manual transactions.
- Verify the pool does not leak or exhaust under many requests or when queries throw exceptions.
- Ensure `Connection` is returned to the pool and `ResultSet` is closed after processing.
- If transaction retries are needed, define which errors are **retryable** and ensure operations are idempotent.

Systems using virtual threads must also avoid opening more connections than the DBMS can handle. Being able to spawn many threads **does not** turn a connection-limited backend into an infinite resource.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Concatenating input into WHERE with `+` | Data can become SQL syntax | Use `?` and bind with `setXxx` |
| Wrapping unsafe SQL in `prepareStatement` | SQL was already concatenated beforehand | Bind only values; keep SQL structure code-owned |
| Treating regex validation as replacing binding | Validation can miss cases and breaks valid text | Keep binding for all dynamic data |
| Escaping quotes manually to stop injection | Escaping rules vary by dialect and context | Use parameterized queries |
| Using `?` for table/column names or `ASC/DESC` | Markers are for values, not identifiers/keywords | Allowlist mapped to fixed SQL literals |
| Indexing markers starting at 0 | JDBC uses 1-based indices | `setXxx(1, ...)` for the first parameter |
| Swapping setter order | Values bind to wrong columns or types | Match marker order in SQL |
| Calling `ps.executeQuery(dynamicSql)` | SQL was already prepared; String overload is not for PS | Call `ps.executeQuery()` |
| Reusing statement without rebinding all params | Stale values may remain active | Bind completely or `clearParameters` |
| Using `setString(index, "null")` for NULL | String `"null"` differs from SQL NULL | `setNull(index, Types.X)` |
| Expecting `WHERE column = NULL` to match NULL rows | SQL requires `IS NULL` | Use an appropriate template |
| Using `LIKE` without defining wildcard semantics | `%`/`_` can broaden search scope | Define wildcard rules and ESCAPE |
| Generating `IN ()` on empty input | Syntax may be invalid | Handle empty input explicitly |
| Joining IDs as a string for `IN` | Invites injection and type errors | Generate N `?` markers and bind each value |
| Keeping ResultSet past connection close block | Cursor invalidated, resource leak | Map to DTO/record inside try-with-resources |
| Sharing one PreparedStatement across threads | Mutable parameter/cursor/batch state | Use separate statements per operation |
| Assuming `executeBatch` guarantees atomicity | Driver may execute partially | Wrap in transaction and roll back if needed |
| Using `SELECT MAX(id)` to fetch generated ID | Races with concurrent transactions | `getGeneratedKeys` or proper DBMS mechanism |
| Using full-privilege DB account | Amplifies impact of bugs | Least privilege |
| Thinking injection defense equals authorization | Can still access another tenant's objects | Check permissions and enforce scoping |
| Logging SQL with passwords/personal data | Data exposure | Redacted logging and log access controls |
| Not bounding row counts/input sizes | Can cause overload | Validation, pagination, query timeout, quotas |

## 16. Checklist before shipping SQL to production

- [ ] SQL structure is authored by the application or selected from fixed templates.
- [ ] **Every value** from users/services/files/databases passes through parameter binding.
- [ ] No untrusted data is concatenated into `WHERE`, `VALUES`, `SET`, or any SQL literal.
- [ ] Table names, columns, sort directions, or dynamic SQL expressions come from an **exact allowlist**.
- [ ] `?` marker ordering (**1-based**) and `setXxx` types have been verified.
- [ ] A clear `null` policy exists, including the difference between `IS NULL` and `= ?`.
- [ ] For `LIKE`, it is decided whether wildcards are permitted or require literal escaping.
- [ ] For `IN`, element count limits, empty list handling, and result ordering policies are defined.
- [ ] Repository does not widen data scope beyond caller authority; tenant ID comes from a trusted context.
- [ ] Database account holds only the necessary privileges.
- [ ] Constraints and transactions protect key invariants; not just Java-side checks.
- [ ] `Connection`, `PreparedStatement`, and `ResultSet` are closed in proper lifecycles.
- [ ] Mutable statements/transactional connections are never arbitrarily shared across requests.
- [ ] Timeouts, data sizes, and concurrency limits suit the DBMS.
- [ ] Logs/exceptions do not leak passwords, tokens, personal data, or unnecessary schema internals.
- [ ] Tested with quotes, Unicode, SQL-like strings, empty/oversized inputs, and cross-tenant access.
- [ ] Tested against the **real driver and database** for SQL dialect, type mapping, generated keys, batching, and transactions.

## 17. Quick API selection table

| Need | Choice |
| --- | --- |
| Look up a record by input | `Connection.prepareStatement(sql)` + `setXxx` + `executeQuery()` |
| Insert/update/delete records | `PreparedStatement.executeUpdate()` |
| Operation affecting huge row counts | `executeLargeUpdate()` when driver supports it |
| Bind SQL NULL | `setNull(index, Types.X)` |
| Bind date without time | `setObject(index, LocalDate, JDBCType.DATE)` when driver supports it |
| Search text containing keyword | `LIKE ?`, bind pattern; control `%`/`_` |
| Sort by allowed columns | Allowlist identifier/order, then bind WHERE parts |
| `WHERE id IN (...)` with variable count | Generate N markers and bind each ID; bound N |
| Group multiple UPDATEs in one transaction | One `Connection`, `setAutoCommit(false)`, `commit/rollback` |
| Execute many parameter sets with same SQL | `addBatch()` / `executeBatch()` |
| Retrieve DB-generated ID | `prepareStatement(sql, RETURN_GENERATED_KEYS)` + `getGeneratedKeys()` |
| Limit query execution time | `setQueryTimeout` and DB/driver/network timeouts |
| Share connection source across app | Configured/injected `DataSource` |
| Enforce access control | Trusted authorization + SQL scoping and DB privileges |

## References

- [Java SE 27 — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): `?` markers, `setXxx` methods, `setNull`, `setObject`, `executeQuery`, `executeUpdate`, and batching.
- [Java SE 27 — Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html): `prepareStatement`, transactions, auto-commit, `commit`, `rollback`, and connection lifecycle.
- [Java SE 27 — ResultSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/ResultSet.html): cursor, getters, data types, and SQL NULL.
- [Java SE 27 — Statement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Statement.html): `setQueryTimeout`, `RETURN_GENERATED_KEYS`, `SUCCESS_NO_INFO`, and `EXECUTE_FAILED`.
- [Java SE 27 — DataSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html): connection creation abstraction and pooling implementations.
- [Java SE 27 — BatchUpdateException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/BatchUpdateException.html): handling partial failures in batch updates.
- [Java SE 27 — SQLException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, and error chains.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet): parameterized queries, allowlists for SQL structure, and least privilege.

**Conclusion:** In Java 27, `PreparedStatement` is the standard and primary mechanism for executing queries with **dynamic values** without turning those values into SQL syntax. Use `?` markers, bind accurately with `setXxx`, and manage JDBC resources and transactions explicitly. For components that **cannot be parameterized** such as column names or sort directions, choose strictly from an application-managed allowlist. To genuinely secure a system, combine business validation, authorization, minimal DB privileges, resource controls, and testing on the real driver and database; **preventing SQL injection alone does not solve all data security challenges**.
