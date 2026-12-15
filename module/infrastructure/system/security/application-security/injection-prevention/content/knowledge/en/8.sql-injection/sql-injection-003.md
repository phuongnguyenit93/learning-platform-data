# PreparedStatement: Separating Data from SQL Syntax to Prevent SQL Injection

## Learning Objectives

After this lesson, learners can:

1. Explain the mechanism of **SQL injection** and why `PreparedStatement` with *bound parameters* is a core defense.
2. Write safe `SELECT`, `INSERT`, `UPDATE`, and `DELETE` queries using JDBC `PreparedStatement`, placing placeholders correctly and assigning typed values.
3. Recognize cases where placeholders **cannot** replace table names, column names, operators, or entire `ORDER BY` expressions; apply allowlists for dynamic syntax parts.
4. Properly handle `LIKE`, `IN` lists, `NULL`, pagination, and batches while keeping data values separate from SQL.
5. Distinguish proper `PreparedStatement` usage from merely creating a `PreparedStatement` object whose SQL was already built via unsafe string concatenation.
6. Design tests verifying that malicious data does not alter the query statement, while also checking access permissions and business results.

## 1. The Problem PreparedStatement Solves

In an application, SQL is the **control language** used to query and modify data. User-entered values are **data**. SQL injection occurs when a program concatenates untrusted data into a SQL string, enabling the database to interpret part of that value as query syntax.

Consider an endpoint that looks up an account by email:

```java
// UNSAFE: email enters SQL structure via string concatenation.
String email = request.getParameter("email");
String sql = "SELECT id, email FROM users WHERE email = '" + email + "'";

try (Statement stmt = connection.createStatement();
     ResultSet rs = stmt.executeQuery(sql)) {
    // Process results.
}
```

Suppose the client passes:

```text
' OR '1'='1
```

Upon string concatenation, the query condition can turn into:

```sql
SELECT id, email FROM users WHERE email = '' OR '1'='1'
```

The query meaning has changed: the `OR` condition can cause more records to match than intended. A web or mobile UI validating email still fails to protect the API, because requests can be crafted directly outside the application.

**PreparedStatement** resolves the boundary between **SQL statement structure** and **passed-in values**. Rather than placing `email` into the SQL statement, the developer puts a `?` marker and assigns the value via the driver API:

```java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email); // JDBC parameter indexing starts at 1.
    try (ResultSet rs = ps.executeQuery()) {
        // Process results.
    }
}
```

Now the string `' OR '1'='1` is **a parameter value**, not a SQL `OR` operator. The query only searches for records whose email equals that exact string.

## 2. How Does PreparedStatement Work?

At the programming level, code provides the **SQL template** with parameter positions and the **parameter values** separately. The JDBC driver and database are responsible for performing binding with the proper semantics.

```mermaid
flowchart TD
    U["HTTP input: email sent by client"] --> V["Parse, validate type / length"]
    V --> P["ps.setString(1, email)"]
    S["Fixed SQL: WHERE email = ?"] --> Q["PreparedStatement / JDBC driver"]
    P --> Q
    Q --> D["Database executes with parameter as data"]
    D --> R["Results scoped by caller permissions"]
```

Some DBMSs and drivers prepare, parse, or cache execution plans on the server; some drivers may emulate parts of the preparation mechanism on the client side. Therefore, you should not claim that **every** `PreparedStatement` is precompiled on the server or is always faster than regular queries. The security value lies in the **contract of passing data as parameters**, provided the driver is implemented and configured properly; execution plan reuse is a situational performance benefit.

To write safe code, keep three facts in mind:

1. **SQL syntax is controlled by the application.** The request sender must never supply a complete SQL snippet.
2. **Data enters placeholders.** The driver passes values by type without letting their contents alter query structure.
3. **Access control is handled separately.** `PreparedStatement` does not know which records the caller is allowed to view or edit; permission conditions must be determined from a trusted authentication/authorization context.

## 3. Basic JDBC PreparedStatement Structure

In Java, `java.sql.PreparedStatement` extends `Statement` and is created via `Connection.prepareStatement(sql)`. Parameters are indexed **starting at 1**, following the order of `?` markers from left to right.

```java
String sql =
    "SELECT id, total_cents FROM orders " +
    "WHERE owner_id = ? AND status = ? AND total_cents >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedUserId);
    ps.setString(2, "PAID");
    ps.setLong(3, 100_000L);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            long cents = rs.getLong("total_cents");
            // Only process records satisfying the query conditions.
        }
    }
}
```

In the example:

- `authenticatedUserId` must come from a **server-verified** session/token, not from an `X-User-Id` header or self-declared body field.
- `status` should be validated against an allowed enum before binding; `PAID` in the example is a constant value.
- `total_cents` uses an integer in the smallest currency unit to reduce rounding errors when handling money; value range checks are still required by business rules.
- `try-with-resources` closes `PreparedStatement` and `ResultSet` properly, even when exceptions occur.

### Commonly Used JDBC APIs

| API | Purpose | Notes |
| --- | --- | --- |
| `connection.prepareStatement(sql)` | Create a SQL statement with placeholders | Do not concatenate data into `sql` before calling |
| `ps.setString(i, value)` | Bind a string at index `i` | String contents do not become SQL |
| `ps.setInt/setLong(i, value)` | Bind an integer | Validate range before converting from input |
| `ps.setBigDecimal(i, value)` | Bind an arbitrary-precision decimal | Suitable for monetary amounts/decimals matching the schema |
| `ps.setBoolean(i, value)` | Bind a boolean | Do not rely on truthiness of strings like `"false"` |
| `ps.setNull(i, sqlType)` | Bind SQL `NULL` | Pick `java.sql.Types` matching the column |
| `ps.setObject(i, value, sqlType)` | Bind with a specified SQL type | Support and type mapping depend on the driver |
| `ps.executeQuery()` | Execute a query returning `ResultSet` | Commonly used with `SELECT` |
| `ps.executeUpdate()` | Execute a modification, returning affected row count | Commonly used with `INSERT`, `UPDATE`, `DELETE` |
| `ps.addBatch()/executeBatch()` | Execute multiple parameter sets | Control batch size and transactions |

Do not wrap markers in single quotes. `WHERE email = '?'` is SQL comparing against the literal `'?'` string, **not a placeholder**. Use `WHERE email = ?` with `setString`.

## 4. Writing Safe SELECT Queries and Checking Permissions

Example repository fetching an order by ID and owner:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record OrderSummary(long id, long totalCents) {}

class OrderRepository {
    private final DataSource dataSource;

    OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Optional<OrderSummary> findOwnedOrder(
            long orderId, long authenticatedUserId) throws SQLException {
        String sql =
            "SELECT id, total_cents FROM orders " +
            "WHERE id = ? AND owner_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, orderId);
            ps.setLong(2, authenticatedUserId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new OrderSummary(
                    rs.getLong("id"),
                    rs.getLong("total_cents")
                ));
            }
        }
    }
}
```

This method only accepts an ID safely parsed as `long` and an authenticated identity. It binds both values while adding the `owner_id = ?` condition to prevent users from reading others' orders by guessing IDs. In complex systems, authorization may reside in policies/services or row-level security; the key point is enforcing permission on **the specific requested resource**.

**PreparedStatement prevents SQL injection; permission conditions prevent unauthorized access.** These two layers are independent and both are required. Returning `Optional.empty()` also avoids revealing the existence of out-of-scope orders if the API contract chooses to return `404`.

## 5. INSERT, UPDATE, DELETE, and Transactions

Write operations also require parameterization, authorization checks, and business state handling:

```java
String sql =
    "UPDATE orders SET delivery_note = ? " +
    "WHERE id = ? AND owner_id = ? AND status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, validatedNote);
    ps.setLong(2, orderId);
    ps.setLong(3, authenticatedUserId);
    ps.setString(4, "PENDING");

    int changed = ps.executeUpdate();
    if (changed != 1) {
        // No valid/authorized order found, or status already changed.
        // Handle according to the business contract.
    }
}
```

Example `INSERT` with explicitly typed bindings:

```java
String insertSql =
    "INSERT INTO feedback (order_id, author_id, message) VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setLong(1, validatedOrderId);
    ps.setLong(2, authenticatedUserId);
    ps.setString(3, validatedMessage);
    ps.executeUpdate();
}
```

In a real system, creating feedback must also verify that the user is authorized to submit feedback for the order, prevent duplicates if required by business rules, and limit message length.

For transactions spanning multiple interdependent steps, use `Connection.setAutoCommit(false)`, `commit()`, and `rollback()` appropriately. Transactions do not replace parameterization; they preserve **consistency across multiple changes**. During updates and deletes, check affected row counts, apply concurrency controls, and enforce authorization policies so unintended rows are not modified.

## 6. Which Parts MUST NOT Be Replaced with Placeholders?

Placeholders represent **expression values**, not arbitrary SQL structural elements. A statement like `ORDER BY ?` does not mean `?` becomes a client-chosen column name; in some databases it simply acts as a constant value for sorting or is rejected.

The following components require different handling:

| Dynamic Component | Why Not Bind as a Value? | How to Handle |
| --- | --- | --- |
| Table name, column name, schema | Syntax identifiers | Map from server enum/allowlist; optionally use dialect-appropriate identifier-quoting APIs |
| `ASC`, `DESC`, `NULLS FIRST` | Ordering control keywords | Pick one of the constant expressions |
| SQL operators | `=`, `<`, `>` are syntax | Use an allowed comparison enum; code chooses the operator |
| Complete `ORDER BY` expression | May contain multiple syntax elements | Lookup table mapping business keys to trusted expressions |
| Multi-element `IN` list | One `?` typically represents one value | Generate the exact number of `?` markers from a **validated count**, bind each element |
| Dynamic procedure/function name | Selects executable object | Allow only fixed functions approved by business rules |

### Allowlist-Based Sorting

The application only permits `newest`, `oldest`, and `total`:

```java
String orderBy = switch (sortKey) {
    case "newest" -> "created_at DESC";
    case "oldest" -> "created_at ASC";
    case "total"  -> "total_cents DESC";
    default -> throw new IllegalArgumentException("Invalid sort");
};

String sql =
    "SELECT id, total_cents FROM orders WHERE owner_id = ? " +
    "ORDER BY " + orderBy + " LIMIT ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedUserId);
    ps.setInt(2, pageSize);
    // executeQuery() ...
}
```

Concatenation in `ORDER BY` is acceptable here because `orderBy` **only takes one of three program constants**, never a client-supplied SQL snippet. This example uses Java 17+ switch expressions.

### Dynamic Table Names

If an application has multiple reporting tables, do not concatenate `req.getParameter("table")` into SQL. Translate selections like `sales` or `inventory` into **a fixed table name** or select among predefined complete queries. Identifier quoting helps when constructing SQL, yet **is not** an authorization mechanism letting callers read any table they choose.

## 7. Safe IN Lists

When the number of IDs varies per request, you cannot bind `"1,2,3"` into a single marker expecting the database to treat it as three IDs. With standard JDBC, generate the number of `?` markers from a validated **element count**, then bind each ID:

```java
import java.util.Collections;
import java.util.List;

List<Long> ids = validatedOrderIds; // Each ID and count already validated.
if (ids.isEmpty()) {
    return List.of(); // Contract: empty list => no results.
}
if (ids.size() > 100) {
    throw new IllegalArgumentException("Too many IDs");
}

String placeholders = String.join(
    ", ", Collections.nCopies(ids.size(), "?")
);
String sql =
    "SELECT id FROM orders WHERE owner_id = ? " +
    "AND id IN (" + placeholders + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedUserId);
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 2, ids.get(i));
    }
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
```

The string concatenated into SQL consists solely of `?` and `,` **generated by code**, containing zero client-supplied IDs. Every ID is passed via `setLong`.

Some databases/drivers offer array binding APIs or table-valued parameters; those can be used if supported. Check the documentation for your database and driver for specific array types and syntax. Always cap element counts to avoid oversized queries or exceeding database parameter limits.

## 8. LIKE: Syntax-Safe Parameterization, Yet Wildcards Still Have Meaning

Example searching product names:

```java
String sql =
    "SELECT id, name FROM products WHERE name LIKE ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + searchTerm + "%");
    // executeQuery() ...
}
```

This statement is **protected against SQL injection** because `searchTerm` is bound. However, in `LIKE`, `%` and `_` are **wildcards**. If a user enters `%` and business rules require matching a literal percent sign, the query above will match more broadly than intended. This is a **search semantics** issue, not SQL injection.

One approach in SQL supporting `ESCAPE`:

```java
static String escapeLike(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

String sql =
    "SELECT id, name FROM products WHERE name LIKE ? ESCAPE '!'";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + escapeLike(searchTerm) + "%");
    // executeQuery() ...
}
```

Here `!` is used as the escape character for the `LIKE` pattern; exact syntax and support must be verified against the database/driver. The **syntax defense** remains `PreparedStatement`; `escapeLike` only ensures wildcards are interpreted according to business requirements.

## 9. NULL, Data Types, and Parse Boundaries

Bound values must have types matching the column and business rules:

```java
import java.sql.Types;

String sql =
    "INSERT INTO customers (name, middle_name) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, validatedName);
    if (validatedMiddleName == null) {
        ps.setNull(2, Types.VARCHAR);
    } else {
        ps.setString(2, validatedMiddleName);
    }
    ps.executeUpdate();
}
```

For filter clauses, **`column = NULL` is not equivalent to `column IS NULL`** in SQL. If business logic needs to filter null values, select the `IS NULL` structure in code or write conditions with explicit semantics rather than binding `null` into `column = ?` expecting normal equality behavior.

Before calling `setInt`, `setLong`, `setBigDecimal`, or `setString`, process the input:

- A JSON `number` does not guarantee an integer within range; parse and validate before converting to Java types.
- Query/header values are usually read as strings; convert numbers/booleans according to published rules rather than ambiguous coercion.
- Limit lengths, list sizes, decimal precision, and anomalous data to reduce resource abuse risk.
- For timestamps and dates, use explicit temporal types (`LocalDate`, `LocalDateTime`, `OffsetDateTime`) and matching driver APIs; verify timezones against the contract.
- For access control, obtain `userId`, `role`, and `tenantId` from an authenticated source or check caller permissions before binding.

**PreparedStatement does not replace input validation.** It keeps the SQL statement syntactically safe, while validation and business rules ensure data is acceptable.

## 10. Avoid Anti-Patterns That Create a False Sense of Security

### 10.1. Concatenating SQL First, Then Calling prepareStatement

```java
// STILL UNSAFE:
String sql =
    "SELECT id FROM users WHERE email = '" + email + "'";
PreparedStatement ps = connection.prepareStatement(sql);
```

The object created is named `PreparedStatement`, yet data already became SQL before it was created. There is no `?` marker for the driver to bind values.

### 10.2. Replacing Markers Manually with Strings

```java
// NOT PARAMETERIZATION:
String sqlTemplate = "SELECT id FROM users WHERE email = ?";
String sql = sqlTemplate.replace("?", "'" + email + "'");
```

Manual replacement is not equivalent to calling `ps.setString(1, email)`. Never build your own quote-and-placeholder escaping with regex/string replacement; it easily breaks with encodings, data types, special characters, and SQL dialects.

### 10.3. Using Raw SQL in ORMs

```java
// Unsafe conceptual example: the ORM does not automatically know which part is data.
String jpql =
    "SELECT u FROM User u WHERE u.email = '" + email + "'";
entityManager.createQuery(jpql);
```

With JPQL and many ORMs, use named parameters:

```java
List<User> users = entityManager.createQuery(
    "SELECT u FROM User u WHERE u.email = :email", User.class
).setParameter("email", email).getResultList();
```

`nativeQuery`, `raw`, `literal` APIs, or dynamic SQL fragments in query builders must be audited separately. Using an ORM does not automatically solve naming tables, columns, or sort order from input.

### 10.4. Stored Procedures and Internal Dynamic SQL

Calling a stored procedure via a parameterized `CallableStatement` is generally a safe way to pass data to a procedure. However, if **inside the procedure** parameters are concatenated into strings and executed as dynamic SQL, the injection vulnerability still exists at the database tier. When dynamic SQL is needed inside a procedure, use the DBMS's supported bind/parameterization mechanism and an allowed identifier list.

### 10.5. Second-Order SQL Injection

Data saved with `PreparedStatement` remains untrusted data at the time of later use. For example, a client-submitted report name is safely stored in the database, but the next day a service retrieves that name and concatenates it into dynamic SQL. Injection can occur on the **second use**, even though the initial save operation was parameterized.

Do not judge safety solely by the source "read from the database". Check every point where data enters SQL syntax, including background jobs, reports, logs, and import systems.

## 11. Transactions, Batching, and Performance

`PreparedStatement` also supports `addBatch()` for submitting multiple parameter sets:

```java
String sql =
    "INSERT INTO audit_events (actor_id, action) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (AuditEvent event : validatedEvents) {
        ps.setLong(1, event.actorId());
        ps.setString(2, event.action());
        ps.addBatch();
    }
    ps.executeBatch();
}
```

With batching, limit counts and sizes, handle per-operation errors per contract, and use transactions when records must be written atomically. Values must still be bound for **each parameter set**; never concatenate multiple `VALUES` tuples directly from client strings.

Regarding performance, systems can benefit from SQL template reuse, reduced parse/plan overhead, or reduced traffic depending on driver and database support. However, a query can be slow due to missing indexes, suboptimal execution plans, or overly long parameter lists. Do not abandon parameterization for optimization without measuring; when optimization is needed, use profiling tools and supported database mechanisms.

Do not log entire `PreparedStatement` objects with sensitive values directly. Drivers may expose bound values in debug output; mask passwords, tokens, card numbers, and personal data. When handling SQL errors, return consistent API errors and avoid leaking queries, stack traces, and internal details to clients.

## 12. Combining PreparedStatement with Defense in Depth

```mermaid
flowchart LR
    A["HTTP body / query / header"] --> B["Parser & schema validation"]
    B --> C["Authenticated principal"]
    C --> D["Authorization & business rules"]
    D --> E["PreparedStatement + bind values"]
    E --> F["Least-privilege DB"]
    F --> G["Output encoding and response"]
```

A responsible flow should:

1. **Parse input per contract:** validate type, length, count, and permitted values; avoid repeated decoding that causes validators and consumers to interpret data differently.
2. **Authenticate and authorize:** verify session/token; enforce permissions at row, tenant, object, and action levels.
3. **Put only values into markers:** any non-bindable structure must be selected by server code, never concatenated directly from requests.
4. **Restrict database accounts:** grant only `SELECT`, `INSERT`, `UPDATE`, `DELETE` needed for the function; avoid having the application use a DB administrator account.
5. **Control resources:** rate limits, timeouts, pagination, element count limits, and query/batch size limits.
6. **Protect outputs:** data retrieved via safe SQL can still cause XSS when rendered in HTML. Render as text or apply context-appropriate output encoding.
7. **Log appropriately:** record structured processing outcomes, error codes, and correlation IDs; mask secret data.

SQL injection is only one type of injection. `PreparedStatement` **does not** directly protect shell commands, LDAP, XPath, HTML, templates, or AI prompts. Those sinks require their own APIs and defenses such as expression parameterization, DOM text/output encoding, tool permission limits, and separating data from instructions.

## 13. Testing PreparedStatement and Data Access Control

Tests should run in an authorized environment using sample data and test-privileged accounts. Send requests directly to the API to verify both **query syntax** and **business permissions**.

| Case | Illustrative Input | Property to Prove |
| --- | --- | --- |
| Ordinary email | `person@example.test` | Query returns results matching the email |
| Quote in string | `O'Brien@example.test` | Query raises no syntax error; quote is treated as data |
| Classic SQL injection | `' OR '1'='1` | Does not broaden results; data is bound as a value |
| SQL comments/metacharacters | Strings containing `--`, `;` | Do not turn into comments or another SQL command |
| Empty/null string | `""`, `null` | Behaves per type contract and SQL NULL; does not alter predicate |
| Invalid sort | `sort=created_at DESC; ...` | Does not become SQL text; rejected outside allowlist |
| Empty ID list | `ids=[]` | Does not build invalid `IN ()`; returns empty set per contract |
| Multiple IDs | `ids=[1,2,3]` | Each element enters one marker; size limit enforced |
| Search wildcards | `search=%` or `_` | Results follow literal/wildcard policy; no SQL injection |
| Valid ID but wrong owner | Order ID belonging to another account | Cannot view/edit record despite parameterized query |
| Self-declared tenant | Altering client-sent `tenantId`/header | Does not change permitted data scope |
| ORM raw path | Input used in native/JPQL query | All values remain bound, never concatenated into raw SQL |
| Stored then reused data | Previously saved report name with SQL chars | Background job reuses it via parameterization; no second-order injection |

### Integration Testing Instead of Just Looking for SQL Error Strings

A test that only checks HTTP `200` or `400` is insufficient. Verify the returned record set, modified row count, transaction state, and expected access permissions. Where possible, inspect query logs or mock the driver at the integration layer to verify that the SQL template stays unchanged and values pass through the parameter list.

Example when reviewing code:

```java
// Correct: one fixed SQL template and one bound value.
String sql = "SELECT id FROM products WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, inputName);
    // ...
}
```

Testing should also look for places where input is concatenated into `Statement.executeQuery(sql)`, `Connection.prepareStatement(dynamicSql)`, `ORDER BY`, `IN`, ORM raw queries, or dynamic SQL inside stored procedures. A safely bound query that skips authorization remains a security vulnerability to address.

## 14. Case Study Exercise

An invoice search API receives `customerId`, `status`, `sort`, and `minAmount` from the request. Current code is:

```java
String sql =
    "SELECT id, total_cents FROM invoices WHERE customer_id = " +
    request.getParameter("customerId") +
    " AND status = '" + request.getParameter("status") + "'" +
    " ORDER BY " + request.getParameter("sort");

PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
```

**Question:** Why is SQL injection still present even though the code creates a `PreparedStatement`? Propose a fix and describe at least two additional controls beyond parameterization.

**Suggested Answer:**

1. The code already concatenated `customerId`, `status`, and `sort` into SQL before calling `prepareStatement`; JDBC has no markers to bind values, so simply creating a `PreparedStatement` object is insufficient.
2. Determine `customerId` from the authenticated account or verify the caller has access to the requested customer. Validate `minAmount` as a valid number within an appropriate range; verify `status` belongs to a business-supported enum.
3. Write the query `WHERE customer_id = ? AND status = ? AND total_cents >= ?`; bind using `setLong`, `setString`, `setLong` at the matching positions.
4. Permit only `sort=newest|oldest|amount` and map to fixed `ORDER BY` expressions. Never place request `sort` directly into the SQL statement.
5. Cap result pages using `LIMIT` and proper pagination, apply rate limiting, use a least-privilege DB account, and handle errors without exposing SQL.
6. Test strings with quotes, SQL operators, out-of-list sort values, and another user's `customerId`; verify data is returned strictly according to permissions.

A core version of the query:

```java
String orderBy = switch (validatedSort) {
    case "newest" -> "created_at DESC";
    case "oldest" -> "created_at ASC";
    case "amount" -> "total_cents DESC";
    default -> throw new IllegalArgumentException("Invalid sort");
};

String sql =
    "SELECT id, total_cents FROM invoices " +
    "WHERE customer_id = ? AND status = ? AND total_cents >= ? " +
    "ORDER BY " + orderBy + " LIMIT ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedCustomerId);
    ps.setString(2, validatedStatus);
    ps.setLong(3, validatedMinimumCents);
    ps.setInt(4, validatedPageSize);
    try (ResultSet rs = ps.executeQuery()) {
        // Process results filtered by permission conditions.
    }
}
```

The example uses `LIMIT ?` syntax on a DBMS supporting bound limits, such as PostgreSQL; adjust for the SQL dialect and driver of the actual system.

## Key Takeaways

**PreparedStatement prevents SQL injection by separating SQL structure from input values.** Build a SQL template with markers, bind data with `setString`, `setLong`, and matching methods; never concatenate input into the statement before preparing. For column names, table names, operators, or `ORDER BY`, use allowlists and server-fixed expressions. For `LIKE`, `IN`, `NULL`, and dynamic queries, understand the semantics of each parameter. Complete protection also requires validation, authorization, least-privilege database accounts, resource controls, output encoding, and realistic behavioral testing.
