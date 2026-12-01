# SQL Injection and Its Root Cause in String Concatenation

In a database-backed application, seemingly harmless input can alter the **meaning of a SQL statement** if the program places it directly into the command string. This vulnerability is called **SQL injection**.

For example, a search screen lets users enter an order status. A developer writes:

```java
// UNSAFE: userStatus comes from the user request.
String sql =
    "SELECT order_id, tenant_id, status "
  + "FROM orders "
  + "WHERE tenant_id = 10 AND status = '"
  + userStatus
  + "'";

Statement stmt = connection.createStatement();
ResultSet rs = stmt.executeQuery(sql);
```

If `userStatus` is `DRAFT`, the SQL looks normal. However, **the user-supplied value is no longer isolated as a value**: it has been inserted into **SQL program text**. A user can supply quotes, operators, or comment syntax so the filter condition takes on a completely different meaning.

The right approach in principle:

```java
String sql = """
    SELECT order_id, tenant_id, status
    FROM orders
    WHERE tenant_id = ? AND status = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, authorizedTenantId);
    ps.setString(2, userStatus);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read eligible results.
        }
    }
}
```

In the second approach, the SQL structure is determined **before** receiving values; `userStatus` is passed as **data** and cannot turn into a SQL operator or clause.

This lesson belongs to the **Permissions and Secure SQL** chapter of the **Database SQL** module. We will examine the root cause of SQL injection, how to separate SQL code from input data, common vulnerable spots, how to use bind parameters / `PreparedStatement`, the limitations of escaping and validation, how to handle SQL parts that cannot be bound, and defense-in-depth measures across PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, and SQLite.

> Examples containing inputs that alter SQL are strictly for **explanation and safe testing in a self-owned environment**. Never use them against applications, databases, or accounts belonging to others without authorization. This lesson focuses on how to **prevent, detect, and remediate** the flaw.

## 1. What Is SQL Injection?

**SQL injection** occurs when an application builds or executes SQL in a way that lets untrusted data **influence the structure or syntax** of a query beyond the developer's intent.

Untrusted data sources can include:

- Login, search, or filter form fields.
- URL parameters and query strings.
- JSON request bodies or HTTP headers.
- Uploaded CSV/Excel/XML files.
- Webhooks or messages from another system.
- Values fetched from a database that were **previously written by users**.
- Data passed through queues, caches, search indexes, or application memory.
- Settings letting users pick a sort field, table name, report name, or filter condition.

The common trait: the application **cannot safely assume** the content will only act as a **data value**.

### 1.1. Risk-Recognition Pattern

A typical pattern:

```text
SQL statement = "developer-written SQL fragment"
              + untrusted data
              + "remaining SQL fragment"
```

Risk arises whenever the inserted data can be interpreted by the SQL parser as:

- A literal closing delimiter.
- Logical operators `AND`, `OR`.
- A `WHERE` clause or part of `ORDER BY`.
- Comment markers in the target SQL dialect.
- Object names, columns, functions, or SQL expressions.
- Control syntax starting another SQL statement.

**Not every string concatenation in an application is SQL injection.** Concatenating two **completely static, code-controlled** SQL fragments is not the same as concatenating untrusted input. The dangerous boundary is **putting untrusted data into SQL grammar**.

### 1.2. Potential Consequences

Depending on the DB account's privileges, the flaw, and the affected feature, SQL injection can lead to:

1. **Bypassing filter conditions** — reading data outside the intended scope.
2. **Exposing sensitive data** — usernames, addresses, tokens, other tenants' records.
3. **Modifying data** — if the statement and privileges permit writes.
4. **Corrupting integrity** — altered statuses, monetary amounts, or relationships.
5. **Denial of service** — resource-heavy queries, locks, or application crashes.
6. **Crossing application privilege boundaries** — apps running with overly privileged DB accounts.
7. **Masking or skewing reports** — filtered data no longer matches business criteria.

Never assert that a vulnerability can definitely wipe the entire database or execute OS commands: exact impact depends on **DBMS, driver, statement type, account, configuration, and execution path**. Still, simply reading another tenant's data can already be a severe incident.

## 2. Root Cause: Mixing SQL Code With Data Values

The SQL parser understands **statement structure**; it has no way to tell which characters came from a user form once the application merges everything into one SQL string.

Consider a fixed SQL statement:

```sql
SELECT order_id, tenant_id, status
FROM orders
WHERE tenant_id = 10 AND status = 'DRAFT';
```

The parser sees:

- `SELECT` as a keyword.
- `tenant_id = 10` as a predicate.
- `AND` as a logical operator.
- `status = 'DRAFT'` as a comparison against a **string literal**.

In unsafe Java:

```java
String sql =
    "SELECT order_id FROM orders "
  + "WHERE tenant_id = 10 AND status = '"
  + userStatus
  + "'";
```

`userStatus` is concatenated **between SQL quotes**. If it contains syntax that breaks out of the string literal, part of the input can be parsed as **SQL structure** rather than data.

### 2.1. Illustration With Test Input in a Self-Owned Environment

Suppose a test input is:

```text
' OR '1'='1' -- 
```

If the application concatenates it into the SQL above, it produces roughly:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = 10 AND status = ''
   OR '1' = '1' -- '
```

In a dialect recognizing that comment marker, `OR '1'='1'` widens the predicate beyond intent. Under SQL operator precedence, `AND` typically binds tighter than `OR`, so the condition may evaluate as:

```text
(tenant_id = 10 AND status = '')
OR ('1' = '1')
```

The second branch evaluates true, defeating the tenant filter in the test.

**Note:** comment handling varies across DBMSs; for instance, `--` in MySQL requires a trailing space or control character. This example merely illustrates why **data must never be concatenated into SQL**, not a payload guaranteed to work across every app or DBMS.

### 2.2. The Problem Is Not the Keyword OR

A user might enter `OR` as legitimate search text. The bug is not "the user typed OR"; the bug is that the application let user characters **become SQL syntax**.

For instance, if the query is written properly:

```sql
SELECT order_id FROM orders WHERE status = ?;
```

and the bound value is `' OR '1'='1' -- `, the DBMS compares status against **one intact string** containing quotes, `OR`, and comment characters. It creates no new condition.

### 2.3. Data Must Keep Its Role Across Every Transformation

A similar flaw can occur after input flows through:

```text
HTTP request -> validation -> database -> queue -> export tool
             -> new SQL script
```

If a downstream step concatenates that stored value into a SQL command, the flaw reappears. **Data stored in a DB does not automatically become trusted SQL syntax.**

## 3. Preparing Safe Simulated Data

Consider a hypothetical `orders` table:

| order_id | tenant_id | status | total_amount |
|---:|---:|---|---:|
| 101 | 10 | DRAFT | 100.00 |
| 102 | 10 | PAID | 250.00 |
| 103 | 20 | DRAFT | 300.00 |
| 104 | 20 | PAID | 120.00 |

Intended business query: return only orders belonging to the **authenticated tenant** with the given status.

```sql
-- Concept portable to appropriate DBMSs.
SELECT order_id, total_amount
FROM orders
WHERE tenant_id = ?
  AND status = ?;
```

Here:

- `tenant_id` must come from a server-authenticated context, never blindly trusting a request field.
- `status` is a bound value, which can also be validated as `DRAFT`/`PAID`.
- `?` is a JDBC/ODBC-style placeholder; native PostgreSQL often uses `$1`, `$2` in server-side prepared statements.

If `status` is filtered safely yet **a user-chosen `tenant_id` is not verified**, the app can still leak another tenant's data even with **zero SQL injection**. Fixing injection is **one** security layer, not all of authorization.

## 4. Primary Defense: Parameterized Queries

**Core principle:** keep **SQL code** and **SQL data** in two separate logical channels.

```text
UNSAFE approach:
  SQL text = "WHERE email = '" + emailFromUser + "'"
                               |
                               v
                   data merged into code

SYNTACTICALLY SAFE approach:
  SQL text = "WHERE email = ?"
  bind[1]  = emailFromUser
                 |
                 v
        DB/driver treats it as a value
```

With parameterization:

- The application supplies the SQL structure separately.
- Parameter values are bound by position/name and data type.
- The driver/DBMS guarantees data cannot act as **SQL syntax** in a value position.
- A string containing quotes, keywords, or comment markers remains a **string value**.

Do not just check whether an API name includes "prepare": ensure **every untrusted value is bound** in its proper place.

### 4.1. Parameterization Is Not Just Escaping Quotes

These two approaches differ:

```java
// Unsafe if userEmail is untrusted.
String sql = "SELECT * FROM users WHERE email = '" + userEmail + "'";

// Correct syntax isolation at this spot.
String sql = "SELECT * FROM users WHERE email = ?";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setString(1, userEmail);
```

Escaping transforms a string before splicing it into SQL; parameterization **changes how data is transmitted** so the value is never parsed as code. The second approach is the default choice.

### 4.2. Drivers Do Not Always Send Server-Side PREPARE

In JDBC, a SQL driver may use server-side prepared statements or equivalent driver-side handling depending on configuration. For **security**, what matters is that the API **binds data properly**, not whether the optimizer reuses an execution plan.

Do not equate:

- *Prepared statement* to separate syntax from data.
- Query-plan caching/reuse for performance.
- A custom helper named `prepareSql()` that still concatenates input into a SQL string.

A custom function named "safe", "prepare", or "sanitize" is no substitute for true parameter binding.

## 5. Java JDBC: Statement vs. PreparedStatement

JDBC provides two common interfaces:

| API | Usage | What to watch out for |
|---|---|---|
| `Statement` | Executes complete SQL text | Very error-prone if concatenating input |
| `PreparedStatement` | SQL with `?` and `setXxx` bind methods | Default choice for input values |
| `CallableStatement` | Calls stored procedures/functions via driver | Still must bind parameters; internal routine can still suffer injection if concatenating dynamic SQL |

`Statement` **is not automatically a vulnerability** when SQL is completely static. However, it is the wrong API for inserting arbitrary values into SQL strings.

### 5.1. Wrong Example: Concatenating Email From Request

```java
String email = request.getParameter("email");

String sql =
    "SELECT user_id, email FROM users WHERE email = '"
  + email
  + "'";

try (Statement st = connection.createStatement();
     ResultSet rs = st.executeQuery(sql)) {
    while (rs.next()) {
        // ...
    }
}
```

Every quote and control character in `email` becomes part of the SQL text instead of being isolated as data.

### 5.2. Right Example: Binding Email

```java
String email = request.getParameter("email");

String sql = """
    SELECT user_id, email
    FROM users
    WHERE email = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("user_id");
            String dbEmail = rs.getString("email");
            // Only use rows authorized for the caller.
        }
    }
}
```

With `ps.setString(1, email)`, quotes inside `email` cannot close the SQL literal written by the program. Never wrap `?` in `'` yourself.

### 5.3. Right Example: Binding Both Tenant and Status

```java
long authorizedTenantId = authContext.tenantId();
String requestedStatus = request.getParameter("status");

String sql = """
    SELECT order_id, total_amount
    FROM orders
    WHERE tenant_id = ?
      AND status = ?
    ORDER BY order_id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedTenantId);
    ps.setString(2, requestedStatus);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // ...
        }
    }
}
```

Here, **tenant** is an authenticated key, and `requestedStatus` is search data. You can validate that `requestedStatus` is `DRAFT`/`PAID` to reject invalid business values, which complements parameterization rather than **replacing** it.

### 5.4. Why You Must Never Put Quotes Around ?

Wrong:

```java
String sql = "SELECT * FROM users WHERE email = '?'";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setString(1, email);
```

In many DBMSs/drivers, `?` inside `'?'` is a literal character and not recognized as a placeholder. The parameter count is 0 and `setString(1, ...)` throws an error.

Right:

```java
String sql = "SELECT * FROM users WHERE email = ?";
PreparedStatement ps = connection.prepareStatement(sql);
ps.setString(1, email);
```

**Never pass SQL quotes inside** `setString`. The driver knows how to transmit string values.

### 5.5. Bind the Correct Data Type

```java
ps.setLong(1, authorizedTenantId);
ps.setString(2, requestedStatus);
ps.setBigDecimal(3, amount);
ps.setDate(4, java.sql.Date.valueOf("2026-11-14"));
```

Parameter types help the DBMS interpret data values per schema. For timezone-aware timestamps, JSON, arrays, and specialized types, drivers provide specific APIs or options that must be used properly.

**Do not** use `setString` for everything and concatenate `CAST('...')`. Bind the proper type or use a fixed SQL cast around the placeholder:

```sql
-- PostgreSQL: cast the placeholder, never concatenate values into syntax.
WHERE payload @> CAST(? AS jsonb)
```

### 5.6. Binding SQL NULL

If an email value is allowed to be `NULL`, you can use:

```java
ps.setNull(1, java.sql.Types.VARCHAR);
```

However:

```sql
WHERE email = NULL
```

does not evaluate to TRUE like ordinary value equality in SQL. For NULL parameters, use **dedicated query logic**, such as:

```sql
WHERE email IS NULL
```

or construct two static SQL templates for the two cases. This is a **SQL NULL semantics issue**, not SQL injection.

## 6. DML Statements Must Also Be Parameterized

Many people think SQL injection only happens on login forms, yet `UPDATE`/`DELETE`/`INSERT` can be affected just as easily when concatenating input.

### 6.1. Unsafe UPDATE

```java
// UNSAFE.
String sql =
    "UPDATE orders SET status = '" + status
  + "' WHERE order_id = " + orderId;
```

Here both `status` and `orderId` are untrusted if they come from the request. A single injection point in a statement makes it vulnerable.

### 6.2. Safe UPDATE With Bind Parameters and Tenant Scope

```java
String sql = """
    UPDATE orders
    SET status = ?
    WHERE order_id = ?
      AND tenant_id = ?
      AND status = 'DRAFT'
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, newStatus);
    ps.setLong(2, orderId);
    ps.setLong(3, authorizedTenantId);

    int updated = ps.executeUpdate();

    if (updated != 1) {
        // Does not exist, wrong tenant, invalid state,
        // or write conflict: handle per business rules.
    }
}
```

This is safe from **SQL injection syntax issues** for all three values. You still need state-transition validation: allow `DRAFT → PAID` only when payment conditions are satisfied. `PreparedStatement` does not decide who is authorized to pay which order.

### 6.3. DELETE Needs Clear Protective Conditions

```java
String sql = """
    DELETE FROM saved_filters
    WHERE filter_id = ?
      AND owner_user_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, filterId);
    ps.setLong(2, authorizedUserId);
    int deleted = ps.executeUpdate();
}
```

If you only wrote `WHERE filter_id = ?` and users can guess someone else's ID, the app still suffers from **Broken Object Level Authorization**, even without SQL injection.

### 6.4. INSERT Must Never Concatenate Input Either

```java
String sql = """
    INSERT INTO customer_notes (customer_id, tenant_id, note_text)
    VALUES (?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);
    ps.setLong(2, authorizedTenantId);
    ps.setString(3, userNote);
    ps.executeUpdate();
}
```

`userNote` can contain quotes, semicolons, code snippets, or newlines; it is still stored strictly as **note text**.

## 7. Parameterized Queries Handle Values, Not Table or Column Names

This is a critical limitation: placeholders work in **value expression** positions, not to substitute arbitrary **SQL syntax** components.

Examples that are generally **invalid or do not mean what you want**:

```sql
SELECT * FROM ? WHERE id = ?;
```

`?` cannot substitute a table name.

Similarly:

```sql
SELECT * FROM orders ORDER BY ?;
```

even if accepted by a DBMS, `?` acts as a **constant value** rather than a dynamic column reference; binding `"created_at"` does not turn `?` into the `created_at` column.

### 7.1. Right: Use an Allowlist for Column Names

Suppose the UI allows sorting by one of three fields:

- Creation date.
- Total amount.
- Order ID.

Define a **fixed mapping in code**:

```java
Map<String, String> columns = Map.of(
    "created", "created_at",
    "amount", "total_amount",
    "id", "order_id"
);

String requestedSort = request.getParameter("sort");
String orderColumn = columns.get(requestedSort);

if (orderColumn == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}
```

Because `orderColumn` can only be one of **three developer-written strings**, interpolating it into `ORDER BY` is structurally safe.

### 7.2. Right: Sort Direction From Validated Enum/Boolean

```java
String requestedDirection = request.getParameter("direction");

String orderDirection;
if ("asc".equalsIgnoreCase(requestedDirection)) {
    orderDirection = "ASC";
} else if ("desc".equalsIgnoreCase(requestedDirection)) {
    orderDirection = "DESC";
} else {
    throw new IllegalArgumentException("Unsupported direction");
}

String sql =
    "SELECT order_id, total_amount, created_at "
  + "FROM orders "
  + "WHERE tenant_id = ? "
  + "ORDER BY " + orderColumn + " " + orderDirection
  + ", order_id ASC "
  + "LIMIT ? OFFSET ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedTenantId);
    ps.setInt(2, pageSize);
    ps.setInt(3, offset);

    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

**Dialect note:** `LIMIT ? OFFSET ?` fits PostgreSQL/MySQL and several other DBMSs; SQL Server and Oracle use different pagination syntax. The rule stays identical: **identifiers and keywords come from an allowlist**, while tenant/limit/offset values are bound.

### 7.3. Why Not Use the Client String Directly?

Wrong:

```java
String sql = "SELECT * FROM orders ORDER BY "
           + request.getParameter("sort");
```

`ORDER BY` is a **syntax** position. If a user submits an unexpected expression, the application lets them control SQL text beyond "picking a sort field."

A proper allowlist must map **business input → fixed SQL fragment**, rather than checking "letters and underscores only" and allowing arbitrary names.

### 7.4. Dynamic Table Names: Check Authorization Too

For example, a report picks a table from a defined set:

```java
Map<String, String> reportSources = Map.of(
    "monthlyOrders", "reporting.monthly_orders",
    "dailyRevenue", "reporting.daily_revenue"
);

String source = reportSources.get(reportType);
if (source == null) {
    throw new IllegalArgumentException("Unsupported report type");
}
```

Even when `source` is in the allowlist and cannot break syntax, **the caller's role must still be authorized to read that report**. An allowlist blocks unintended table names; authorization decides which users can select each report.

### 7.5. Quoting Identifiers Is Not Authorization

DBMSs provide identifier-quoting functions:

- PostgreSQL: `quote_ident` or `format('%I', identifier)` for dynamic SQL in PL/pgSQL.
- SQL Server: `QUOTENAME`.
- MySQL/MariaDB: identifiers typically use backticks depending on SQL mode.
- SQLite: double quotes for identifiers per supported syntax.

Quoting prevents syntax ambiguity. However, if a user can pick a **real sensitive table name**, valid quoting still lets the query hit that table if the execution context has privileges.

**Quoting ≠ allowlist ≠ authorization.** All three answer different questions.

## 8. LIKE and Wildcards: Preventing Injection While Controlling Broad Matches

Suppose a feature searches notes:

```sql
SELECT note_id, note_text
FROM notes
WHERE note_text LIKE ?;
```

Binding directly:

```java
ps.setString(1, "%" + userKeyword + "%");
```

is **safe against SQL injection**, because the string is passed as a parameter. However, if the user enters `%` or `_`, they act as **wildcards in LIKE**:

- `%` matches any string of any length.
- `_` matches a single character.

This can make search results overly broad. That is generally a **pattern-semantics issue**, not SQL injection.

### 8.1. To Match Literal % and _, Escape at the LIKE Level

One approach for engines supporting `ESCAPE '!'`:

```sql
SELECT note_id, note_text
FROM notes
WHERE note_text LIKE ? ESCAPE '!';
```

Java:

```java
String escaped = userKeyword
    .replace("!", "!!")
    .replace("%", "!%")
    .replace("_", "!_");

String pattern = "%" + escaped + "%";

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT note_id FROM notes WHERE note_text LIKE ? ESCAPE '!'")) {
    ps.setString(1, pattern);
    // executeQuery() ...
}
```

Here:

1. **Parameter binding** blocks SQL syntax injection.
2. **LIKE escaping** ensures user characters act as literal text rather than wildcards, when required by business rules.
3. `ESCAPE '!'` is fixed SQL chosen by the developer.

If the product **intentionally** allows wildcards in advanced search, permit them under controlled syntax rules. Never let users control **the entire SQL statement** just to support search rules.

### 8.2. LIKE Wildcard Abuse Differs From SQL Injection

A search returning all records because the user entered `%` may be undesirable, yet it is **not SQL injection** if the program binds parameters properly. Classify flaws accurately to fix the right layer.

## 9. IN With Dynamic Lists: Bind Each Value

The UI might let users filter multiple statuses:

```sql
WHERE status IN ('DRAFT', 'PAID', 'CANCELLED')
```

Do not do:

```java
// UNSAFE if idsCsv comes from the request.
String sql = "SELECT * FROM orders WHERE order_id IN (" + idsCsv + ")";
```

`idsCsv` becomes SQL text. Values concatenated inside parentheses lack a clear data boundary.

### 9.1. Generate Placeholders Based on Element Count

```java
List<Long> orderIds = validatedOrderIds;

if (orderIds.isEmpty()) {
    return List.of();
}
if (orderIds.size() > 100) {
    throw new IllegalArgumentException("Too many IDs");
}

String placeholders = String.join(
    ", ",
    Collections.nCopies(orderIds.size(), "?")
);

String sql =
    "SELECT order_id, tenant_id, status "
  + "FROM orders "
  + "WHERE tenant_id = ? "
  + "AND order_id IN (" + placeholders + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedTenantId);

    for (int i = 0; i < orderIds.size(); i++) {
        ps.setLong(i + 2, orderIds.get(i));
    }

    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

Notes:

- `?` markers are generated by code from the **count**, without placing ID contents into SQL text.
- IDs are parsed into `Long` and bound individually.
- Empty lists are handled explicitly.
- List size is capped to prevent enormous SQL statements.
- The tenant filter remains mandatory for multi-tenant data.

### 9.2. One ? Does Not Represent an Entire List

In standard SQL:

```sql
WHERE order_id IN (?)
```

does not automatically split `"101,102,103"` into three values. It treats it as **a single string** to compare or cast. To pass a list, use matching placeholders, array/table-valued parameters, or a framework/DBMS-specific mechanism.

### 9.3. PostgreSQL ANY With a Bound Array

PostgreSQL can use:

```sql
WHERE order_id = ANY (?::bigint[])
```

With the PostgreSQL JDBC driver, you can use `Connection.createArrayOf` with the right type and call `setArray`. This avoids building hundreds of placeholders, though it depends on driver support, array types, and resource cleanup.

SQL Server provides table-valued parameters; other DBMSs have their own solutions. **Never assume one collection-binding technique works identically across all drivers.**

## 10. Pagination: LIMIT, OFFSET, TOP, and FETCH Must Never Concatenate Raw Input

Wrong:

```java
String sql = "SELECT * FROM orders LIMIT " + request.getParameter("size");
```

Not every client-sent value is a valid integer. Parsing via `Integer.parseInt` prevents arbitrary SQL syntax in that spot, yet you still need **size limits** and parameter binding where appropriate.

Right in principle:

```java
int pageSize = Math.min(Math.max(requestedSize, 1), 100);
int page = Math.max(requestedPage, 0);

// Prevent overflow when multiplying:
long offsetLong = (long) page * pageSize;
if (offsetLong > Integer.MAX_VALUE) {
    throw new IllegalArgumentException("Page too deep");
}
int offset = (int) offsetLong;

String sql = """
    SELECT order_id, created_at, total_amount
    FROM orders
    WHERE tenant_id = ?
    ORDER BY created_at DESC, order_id DESC
    LIMIT ? OFFSET ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedTenantId);
    ps.setInt(2, pageSize);
    ps.setInt(3, offset);
}
```

Note: SQL Server typically uses `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY` with `ORDER BY`; modern Oracle also supports `OFFSET/FETCH`. **Deterministic result ordering** requires `ORDER BY` plus a tie-breaker column; parameterization does not fix unstable pagination without a deterministic sort.

For very large tables, keyset pagination can outperform deep OFFSET. That is a performance concern, independent of SQL injection.

## 11. Login: Never Concatenate Password Strings Into WHERE

An error-prone example:

```java
// WRONG for both SQL security and password design.
String sql =
    "SELECT user_id FROM users WHERE username = '"
  + username
  + "' AND password = '"
  + password
  + "'";
```

Problems:

1. `username`/`password` are concatenated into SQL.
2. It implies the system stores or compares passwords as **plaintext values** in the DB.
3. There is no protection against password guessing, attempt rate limits, or multi-factor authentication.

A better design direction:

```java
String sql = """
    SELECT user_id, password_hash, is_active
    FROM users
    WHERE username = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, username);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String storedHash = rs.getString("password_hash");
            boolean active = rs.getBoolean("is_active");

            // Call an appropriate password-hash verification library
            // (Argon2id, scrypt, bcrypt, or an approved mechanism).
            // Never compare raw password strings in SQL.
        }
    }
}
```

This illustrates **only the query path**, not a full login flow. Real systems must also prevent user enumeration and timing leaks, enforce rate limits, manage sessions, configure hash parameters, handle locked accounts, and log audit events.

**Fixing SQL injection alone does not make an insecure authentication flow secure.**

## 12. ORMs Are Not Automatically Immune to SQL Injection

Frameworks like JPA/Hibernate, Spring Data/`JdbcTemplate`, or MyBatis provide parameter binding, yet applications still introduce flaws if they **build JPQL/HQL/SQL by concatenating input strings**.

### 12.1. Spring JdbcTemplate: Parameterization

```java
String sql = """
    SELECT order_id, status, total_amount
    FROM orders
    WHERE tenant_id = ? AND status = ?
    """;

List<OrderRow> rows = jdbcTemplate.query(
    sql,
    (rs, rowNum) -> new OrderRow(
        rs.getLong("order_id"),
        rs.getString("status"),
        rs.getBigDecimal("total_amount")
    ),
    authorizedTenantId,
    requestedStatus
);
```

`JdbcTemplate` binds values via the proper API. However, if `sql` was already built by concatenating `requestedStatus`, using `JdbcTemplate` **does not fix the vulnerability**.

### 12.2. NamedParameterJdbcTemplate

```java
String sql = """
    SELECT order_id, status
    FROM orders
    WHERE tenant_id = :tenant
      AND status = :status
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenant", authorizedTenantId)
    .addValue("status", requestedStatus);

List<OrderRow> rows = namedParameterJdbcTemplate.query(
    sql, params, rowMapper
);
```

Named parameters improve readability with many conditions, yet you must still avoid inserting arbitrary SQL identifiers into the query string.

### 12.3. JPA/Hibernate: JPQL With Bind Parameters

```java
TypedQuery<OrderEntity> query = entityManager.createQuery(
    """
    SELECT o
    FROM OrderEntity o
    WHERE o.tenantId = :tenantId
      AND o.status = :status
    """,
    OrderEntity.class
);

query.setParameter("tenantId", authorizedTenantId);
query.setParameter("status", requestedStatus);

List<OrderEntity> orders = query.getResultList();
```

JPQL is an object query language, yet it still has expression grammar. Concatenating input into JPQL/HQL causes equivalent injection flaws.

### 12.4. Wrong ORM Example

```java
// WRONG: userStatus is concatenated into JPQL structure.
String jpql =
    "SELECT o FROM OrderEntity o WHERE o.status = '"
  + userStatus
  + "'";

entityManager.createQuery(jpql, OrderEntity.class).getResultList();
```

An ORM cannot magically tell which concatenated string came from user data. It receives **one already-assembled query string**.

### 12.5. MyBatis: #{} vs. Raw Substitution

In MyBatis, typical parameter binding syntax:

```xml
<select id="findByStatus" resultType="OrderRow">
  SELECT order_id, status
  FROM orders
  WHERE tenant_id = #{tenantId}
    AND status = #{status}
</select>
```

`#{...}` is handled by MyBatis as a **value parameter**, whereas raw text substitution like `${...}` **splices text directly into the SQL string** and is unsafe for arbitrary input.

For example, if an app uses raw substitution for `ORDER BY ${sortColumn}`, make sure `sortColumn` comes from a code-defined allowlist, never from raw request input.

### 12.6. Query Builders and Criteria APIs

Query builders and Criteria APIs build structured expressions and bind values automatically. Still:

- Never pass raw SQL fragments from the client.
- Never let clients pick arbitrary column or table names.
- Never omit authorization/tenant filters.
- Inspect native queries generated or invoked through the framework.

**A framework is a tool**, not an automatic trust boundary.

## 13. Stored Procedures Do Not Automatically Prevent SQL Injection

A common myth: "Once SQL is inside a stored procedure, injection is impossible."

A procedure with **static** SQL and safely typed parameters reduces risk. However, if a procedure takes input and **concatenates it into dynamic SQL**, injection still occurs—this time inside the database.

### 13.1. SQL Server: Unsafe Dynamic SQL

```sql
-- SQL Server, anti-pattern example.
DECLARE @sql nvarchar(max);

SET @sql = N'SELECT order_id FROM dbo.orders WHERE status = '''
         + @userStatus
         + N'''';

EXEC (@sql);
```

`@userStatus` still becomes part of the SQL code. Calling `EXEC(...)` does not isolate data.

### 13.2. SQL Server: sp_executesql With Parameters

```sql
-- SQL Server: fixed query text, bound values.
DECLARE @sql nvarchar(max) =
    N'SELECT order_id FROM dbo.orders
      WHERE tenant_id = @tenantId
        AND status = @status';

EXEC sys.sp_executesql
    @sql,
    N'@tenantId bigint, @status nvarchar(20)',
    @tenantId = @authorizedTenantId,
    @status = @userStatus;
```

`@userStatus` is passed as a value rather than concatenated into the query string.

**Note:** this runs in a context where the corresponding T-SQL variables exist. In real procedures, `@authorizedTenantId` must be verified at the server/API layer rather than blindly trusting a client-sent tenant parameter.

### 13.3. PostgreSQL PL/pgSQL: USING in EXECUTE

In PostgreSQL, a safe pattern for values:

```sql
-- Inside a PL/pgSQL function/procedure.
EXECUTE
    'SELECT count(*) FROM app_data.orders WHERE tenant_id = $1 AND status = $2'
INTO row_count
USING authorized_tenant_id, requested_status;
```

`$1` and `$2` inside the dynamic query receive values via `USING`. If the table name must be dynamic, use identifier quoting and an allowlist:

```sql
EXECUTE format(
    'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
    trusted_schema,
    allowlisted_table
)
INTO row_count
USING authorized_tenant_id;
```

`%I` quotes the identifier syntactically; **`allowlisted_table` must still belong to an approved list of objects**, and the executing role needs minimal privileges.

### 13.4. MySQL/MariaDB: PREPARE/EXECUTE and USING

MySQL/MariaDB support dynamic SQL with `PREPARE`/`EXECUTE` and `?` placeholders in supported value positions. Parameter passing differs from JDBC, e.g., using user variables or routine/version-specific syntax.

Do not write:

```sql
-- Anti-pattern example; variable names are illustrative.
SET @sql = CONCAT(
    'SELECT * FROM orders WHERE status = ''',
    @user_status,
    ''''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
```

Running `PREPARE` afterward **does not turn concatenated text back into data**: the SQL text was already altered beforehand. Use placeholders in the SQL template and pass values separately per MySQL/MariaDB rules.

### 13.5. Oracle PL/SQL: Bind Variables

In Oracle, `EXECUTE IMMEDIATE` supports bind placeholders for values:

```sql
-- Inside a PL/SQL block with corresponding variables:
EXECUTE IMMEDIATE
    'UPDATE orders SET status = :new_status
       WHERE order_id = :order_id'
USING p_new_status, p_order_id;
```

If table/column names must be dynamic, use an allowlist of permitted objects and Oracle identifier validation/quoting tools such as `DBMS_ASSERT` APIs where needed; **never** concatenate arbitrary user input and execute with high privileges.

## 14. Injection and Privileges: Worse When the App Holds Excessive Privileges

Suppose an application only needs:

```sql
SELECT order_id, status
FROM orders
WHERE tenant_id = ?;
```

Yet the application's DB account holds:

- SELECT on every sensitive table.
- UPDATE/DELETE on every table.
- ALTER/DROP schema privileges.
- Execution rights on administrative routines.
- Special file/network/extension privileges.

When a query suffers injection, **the potential damage multiplies** because the SQL runs under that DB account's privilege context.

### 14.1. Least Privilege

A read-only reporting account can be granted:

```sql
-- Conceptual only; exact GRANT syntax varies by DBMS.
GRANT SELECT ON reporting.monthly_sales TO report_reader;
```

Do not grant `DROP TABLE`, `CREATE EXTENSION`, or administrative privileges to a reporting account unless needed.

Likewise, an order-update service only needs its exact UPDATE scope; use **views, permission-checked procedures, RLS, and dedicated roles** where appropriate.

**Least privilege does not fix the root cause of injection**, but it shrinks the blast radius if a bug occurs.

### 14.2. Multi-Tenant: Injection Can Break Tenant Filters

If code concatenates data into SQL containing:

```sql
WHERE tenant_id = 10 AND ...
```

a syntax break can strip away the tenant boundary. Parameterization protects the condition's structure, while **authorization** is still required:

- Tenant IDs must come from a trusted source.
- JOINs must include tenant keys if keys are only unique per tenant.
- RLS can add another defense layer, provided session context is configured securely.
- Users must never freely set session context via arbitrary SQL.
- DB accounts must not hold out-of-scope access unnecessarily.

## 15. SQL Injection Does Not Require Multiple Statements

Some rely on the driver or connection blocking semicolon-separated multi-statements:

```text
"Multi-statements are disabled, so we are safe."
```

This conclusion is wrong. Injection can alter **the filter condition of a single SELECT** without needing a second statement.

Disabling multi-statements reduces one category of risk, but it does not fix **data being parsed as SQL code**.

Similarly, restricting an app to `SELECT` does not guarantee safety: an injected SELECT can still read out-of-scope rows, trigger expensive computations, or call side-effecting functions depending on the DBMS and privileges.

## 16. Escaping Is Not the Default Defense Against Injection

A common DIY fix:

```java
String escapedEmail = email.replace("'", "''");

String sql =
    "SELECT * FROM users WHERE email = '" + escapedEmail + "'";
```

Doubling single quotes is a rule for **SQL string literals** in many dialects. However, relying on it as a general defense has serious flaws:

- The SQL slot might expect a **number, identifier, JSON path, or LIKE pattern** rather than a string literal.
- Character sets, SQL modes, and backslash/escape behavior vary by DBMS.
- Input might sit **outside quotes**; string escaping does nothing there.
- Developers easily miss one of many concatenation branches.
- An upstream/downstream layer might decode or unescape before reuse.
- Queries built via ORMs, stored procedures, or other libraries follow different rules.

**Default best practice:** bind parameters for **values**; use a fixed allowlist for **identifiers/keywords**; use specialized escaping only in rare, thoroughly reviewed cases where binding is unavailable.

### 16.1. Never Use `String.replace("'", "")` to "Strip Injection"

Deleting single quotes:

- Corrupts valid data like the surname `O'Connor`.
- Fails to cover non-quoted injection contexts.
- Alters data silently before storage, harming accuracy.
- Never replaces parameterization.

For example, customer name `O'Connor` must be stored verbatim:

```java
ps.setString(1, "O'Connor");
```

Not mangled into `OConnor`.

### 16.2. "Allowing Only Alphanumerics via Regex" Is Not Enough Either

A field like `orderId` can be constrained to positive integers, yet many fields need:

- Names with accents, apostrophes, and hyphens.
- Valid email characters.
- Free-form notes.
- Paths, descriptions, and JSON payloads.

Blocking all punctuation is poor data policy and **does not replace** the code/data boundary.

## 17. Input Validation Is Still Needed — For Different Goals

Input validation solves business and sanity requirements:

- `pageSize` is between 1 and 100.
- `status` is one of `DRAFT`, `PAID`, `CANCELLED`.
- `orderId` is a positive integer within SQL type bounds.
- `email` does not exceed max length.
- `amount` is positive and within limits.
- `sort` belongs to supported column names.
- JSON matches expected schema and size limits.

Still, passing a simple regex **does not prove a query is safe** if input is concatenated into a syntax position.

### 17.1. Defense-in-Depth

A secure system layers these controls together:

1. **Parameterized SQL**.
2. **Type and business validation**.
3. **Allowlists** for dynamically selected syntax elements.
4. **Least privilege** at the database.
5. **Row/tenant/object authorization**.
6. **Resource limits**: timeouts, row caps, rate limits, input size caps.
7. **Proper logging/auditing** without exposing secrets.
8. **Testing and code reviews** focused on query construction sites.

Never pick one layer and neglect the others.

## 18. Second-Order SQL Injection: Stored Data Can Still Be Dangerous

**Second-order SQL injection** happens when untrusted input is stored safely via parameterization, then **later concatenated into another SQL statement**.

Example:

1. A user sets a report name containing SQL syntax characters.
2. The app uses `PreparedStatement` to save `report_name` into `saved_reports`. This step is safe.
3. A nightly batch job reads `report_name` and concatenates it into dynamic SQL to fetch data.
4. The job runs SQL with broader privileges than the original user.

Diagram:

```text
User input
      |
      v
INSERT with bind parameters   <-- safe on write
      |
      v
saved_reports.report_name
      |
      v
Job reads back from database
      |
      v
Concatenates report_name      <-- flaw appears on reuse
      |
      v
SQL parser treats input as syntax
```

**Lesson:** never cite "this data came from our DB so it's safe" to justify string concatenation. Use **parameterization everywhere data acts as a value**, even when sourced from internal tables, queues, or caches.

### 18.1. Migrations and Batch Jobs

A migration script may iterate over customer names, descriptions, file names, or report configs and build dynamic SQL. If it runs as a migration account holding ALTER/DROP, the blast radius exceeds a normal request.

In batch jobs, never write:

```text
UPDATE table SET note = ' + row.note + ' ...
```

Use prepared/batch statements and bind values. For dynamic table names, source them solely from governed metadata/allowlists.

## 19. Commonly Missed Spots: ORDER BY, GROUP BY, JSON Paths, and Reports

A query can bind every `WHERE` value properly yet still splice input elsewhere.

| Dynamic position | Common mistake | How to handle |
|---|---|---|
| `WHERE col = value` | Concatenating value into string | Bind value |
| `LIKE` | Concatenating keyword with quotes | Bind pattern; escape wildcards if needed |
| `IN (...)` | Taking CSV and splicing into parens | Generate matching placeholders, bind each item |
| `ORDER BY column` | Concatenating request column name | Column-name allowlist |
| `ASC/DESC` | Concatenating direction string | Select fixed keyword from enum |
| `LIMIT/OFFSET` | Concatenating raw query param | Parse integer, cap bounds, bind per dialect |
| `FROM table` | Concatenating user table name | Disallow arbitrary input; allowlist mapping |
| `GROUP BY` | Concatenating client expression | Pick expression from fixed set |
| JSON path | Concatenating raw path into SQL | Bind/allowlist path per DBMS API |
| Full-text search | Concatenating search syntax | Distinguish query language vs. literal; bind/escape per engine |
| Stored procedure | Concatenating params into dynamic SQL | Dynamic prepare + USING/bind |
| Reporting DSL | Letting client send SQL fragments | Use constrained AST/query builder |

### 19.1. An Input Named "sortBy" Is Still Untrusted

A `sortBy` value can be modified via Developer Tools, HTTP clients, or crafted requests. Having a front-end dropdown **does not guarantee** the server receives only those three dropdown values.

**The server must enforce the allowlist**, never relying on the UI.

### 19.2. JSON Paths Can Act as a Secondary Syntax

DBMSs have dedicated JSON path languages. If an API accepts a path like `$.items[*].sku`, the JSON path parser evaluates it as an **expression**, even if it is not top-level SQL grammar.

Thus, when an app needs "search by JSON field," map business field names to **fixed paths** and bind the search value separately.

### 19.3. Full-Text Search Differs From Plain Substring Matching

Search engines have their own operator syntax (`AND`, `OR`, quotes, wildcards, proximity...). If a feature requires literal text search, apply proper escaping/quoting for the **search language**. SQL parameterization protects **the SQL boundary**, not the query DSL parsed inside a search engine.

Do not treat every input containing `OR` as an attack; understand the grammar receiving each input.

## 20. Error Handling: Never Leak Database Details

An application might return to the client:

```text
SQL syntax error near ...
Table private_accounts does not exist ...
permission denied for table ...
```

Such messages can reveal table names, schemas, columns, DBMS type, or query structure.

How to handle it:

- Return **business-appropriate** error messages without raw SQL or secrets.
- Log error codes, feature location, and correlation IDs for investigation.
- Never log passwords, tokens, or full sensitive JSON bodies.
- Never echo concatenated SQL strings in responses.
- Distinguish validation, authorization, duplicate-key, transaction-conflict, and server errors.
- Configure query timeouts and resource caps.

**Hiding detailed errors does not fix SQL injection.** It only reduces accidental information disclosure. The root fix still requires bind parameters and allowlists.

### 20.1. Avoid Logging Raw SQL Alongside Secret Values

Some ORMs/drivers have debug modes logging SQL together with bound values. In production, this can write PII, tokens, or card data into logs. Configure log access controls, retention, redaction, and appropriate environment debug levels.

## 21. Transaction Control and Data Integrity

A parameterized SQL statement can be syntactically valid and properly authorized yet still cause business bugs under **concurrent writes**.

For example, two requests placing an order simultaneously:

```text
Request A checks inventory = 1
Request B checks inventory = 1
A decrements inventory
B also decrements inventory
```

`PreparedStatement` blocks injection, **not race conditions**.

For critical DML:

- Use transactions.
- Check updated/deleted row counts.
- Enforce `CHECK`/`UNIQUE`/`FK` constraints.
- Choose proper isolation/locking.
- Design retries/idempotency where needed.
- Restrict execution privileges.

**SQL injection prevention and transaction correctness are distinct requirements, both essential for a secure app.**

## 22. Distinguishing Injection From Authorization Flaws

Two different bugs can produce the symptom "user read someone else's order":

### Case A: SQL Injection

The application writes:

```java
"SELECT * FROM orders WHERE tenant_id = " + userInput
```

Input alters SQL syntax, changing the query beyond intent.

### Case B: Missing Tenant Check

The application writes:

```sql
SELECT * FROM orders WHERE tenant_id = ?;
```

yet binds `tenant_id` from the request without checking whether the user is allowed to view that tenant.

In Case B, **there is no SQL injection**, yet an authorization flaw exists. Fixing Case B requires using an authenticated tenant identity and enforcing row/role policies—not just switching `Statement` to `PreparedStatement`.

### 22.1. When Is RLS Useful?

Row-Level Security (RLS) in PostgreSQL and certain other DBMSs enforces row-level read/write policies directly in the database. It helps when multiple queries and routines touch tenant data.

However, RLS involves owner/`BYPASSRLS` rules, execution contexts, session state, and policy design. Never treat enabling RLS as permission to concatenate SQL strings. **RLS adds an access-control layer**; it does not replace parameterization.

## 23. Practical Differences Across DBMSs

Separating SQL code from data is universal, while **placeholder syntax** and APIs vary.

### 23.1. PostgreSQL

In PostgreSQL's SQL protocol, prepared statements can use `$1`, `$2`:

```sql
PREPARE find_orders (bigint, text) AS
SELECT order_id, status
FROM orders
WHERE tenant_id = $1
  AND status = $2;
```

Execution:

```sql
EXECUTE find_orders(10, 'DRAFT');
```

This illustrates PostgreSQL SQL `PREPARE/EXECUTE`. In Java **JDBC**, code still generally uses `?` with `PreparedStatement`, letting the driver handle protocol binding.

For PL/pgSQL dynamic SQL, `EXECUTE ... USING` binds values; `format('%I', identifier)` quotes identifiers, **provided object names belong to an allowlist**.

### 23.2. MySQL/MariaDB

JDBC uses:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = ?
  AND status = ?;
```

MySQL/MariaDB offer server-side prepared SQL with `PREPARE`/`EXECUTE`. Variable handling and statement limits must be checked for your exact version—do not copy PostgreSQL's `PREPARE find_orders(bigint, text) AS ...`.

MySQL has a multi-query option, yet **disabling multiple statements still leaves single-statement injection possible**. Do not rely on that option as your primary defense.

### 23.3. SQL Server

T-SQL typically uses named parameters:

```sql
DECLARE @tenantId bigint = 10;
DECLARE @status nvarchar(20) = N'DRAFT';

SELECT order_id
FROM dbo.orders
WHERE tenant_id = @tenantId
  AND status = @status;
```

In JDBC, `?` is still used per the driver API. In dynamic T-SQL, use `sp_executesql` with a parameter list instead of `EXEC('...' + userInput)`.

**Specific note:** ownership chaining and `EXECUTE AS` can cause dynamic SQL to run under a different privilege context than static SQL. Privileges change the impact of a flaw, not the danger of concatenating input.

### 23.4. Oracle

In SQL/PLSQL, bind variables usually look like `:name`:

```sql
SELECT order_id, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status;
```

In Java JDBC, `?` is still standard. PL/SQL `EXECUTE IMMEDIATE ... USING` binds values into dynamic SQL. For identifiers, bind variables cannot turn values into table names; use an allowlist and Oracle validation/quoting utilities where appropriate.

### 23.5. SQLite

SQLite supports positional and named parameters in its APIs. Python `sqlite3` example:

```python
import sqlite3

with sqlite3.connect("demo.db") as conn:
    rows = conn.execute(
        """
        SELECT order_id, status
        FROM orders
        WHERE tenant_id = ?
          AND status = ?
        """,
        (authorized_tenant_id, requested_status)
    ).fetchall()
```

Do not do:

```python
# UNSAFE.
sql = (
    "SELECT * FROM orders WHERE status = '"
    + requested_status
    + "'"
)
rows = conn.execute(sql).fetchall()
```

SQLite also supports named placeholders (per driver API), though it lacks a client-server role system like PostgreSQL. If users can open and edit the SQLite file directly, application-level parameterization **cannot** enforce access control on that file; OS/application boundaries are required.

### 23.6. Dialect Quick-Reference Table

| Environment | Common binding method | Avoid |
|---|---|---|
| General JDBC | `PreparedStatement`, `?`, `setXxx` | Concatenating values into `Statement` |
| PostgreSQL native SQL | `$1`, `$2` via prepare/bind; PL/pgSQL `USING` | `EXECUTE` with concatenated input strings |
| MySQL/MariaDB | `?` and prepare APIs | `CONCAT` user values into SQL text |
| SQL Server T-SQL | `sp_executesql` + `@named` parameters | `EXEC(@sql)` with concatenated SQL text |
| Oracle PL/SQL | `:bind`, `EXECUTE IMMEDIATE ... USING` | Concatenating parameters into dynamic text |
| SQLite API | `?`/named placeholders per driver | Concatenating input into SQL passed to `execute` |

## 24. Spotting Vulnerabilities in Code Review

During code review, flag expressions showing **SQL text depending on input**:

```text
"SELECT ... WHERE " + userInput
"ORDER BY " + request.sortBy
"IN (" + csvIds + ")"
"FROM " + request.table
String.format("... %s ...", userInput)
f"SELECT ... {user_input} ..."
template literals with raw user input
dynamic SQL EXEC(... concatenated input ...)
```

These are **red flags requiring inspection**, not automatic proof of a flaw in every single case.

### 24.1. Key Review Questions

1. Where does the input come from—HTTP, file, database, or queue?
2. Does it sit in a **value**, **identifier**, **keyword**, or **SQL expression** slot?
3. If a value, is there a true **bind parameter**?
4. If an identifier/keyword, is there a **fixed allowlist mapping**?
5. Are tenant/user IDs taken from an authenticated server source?
6. Does the DB account hold broader privileges than the task requires?
7. Does a stored procedure or ORM concatenate queries internally?
8. Do error handling, retries, or logging leak sensitive data?
9. Is there a second-order path from DB/queue into dynamic SQL?
10. Are tests run under a realistic low-privilege role?

### 24.2. Avoid Relying on Simple Regex Auto-Fixes

A scanner can catch `"SELECT ..." + userInput`, yet not every dynamically built SQL string is vulnerable. Conversely, a query string assembled across several helper methods or variables can evade simple regex checks.

Combine:

- Language-appropriate static analysis / SAST.
- Manual review of query builders and dynamic SQL.
- Unit and integration tests.
- Audits of DB privileges and tenant isolation.
- Runtime anomaly monitoring.

## 25. Safe Testing in an Isolated Environment

A defensive test suite should use a database **containing no real data** and a role holding only necessary privileges.

### 25.1. Create a Small Dataset

PostgreSQL example:

```sql
CREATE TEMP TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
);

INSERT INTO demo_orders
    (order_id, tenant_id, status, total_amount)
VALUES
    (101, 10, 'DRAFT', 100),
    (102, 10, 'PAID', 250),
    (103, 20, 'DRAFT', 300),
    (104, 20, 'PAID', 120);
```

### 25.2. Sample SQL Using Bind Instead of Concatenation

In PostgreSQL SQL:

```sql
PREPARE demo_find_orders (integer, text) AS
SELECT order_id, tenant_id, status
FROM demo_orders
WHERE tenant_id = $1
  AND status = $2
ORDER BY order_id;
```

Normal call:

```sql
EXECUTE demo_find_orders(10, 'DRAFT');
-- Row 101
```

Test with syntax characters:

```sql
EXECUTE demo_find_orders(10, ''' OR ''1''=''1'' -- ');
-- Does not alter the SQL predicate.
-- With sample data: no status matches that literal string.
```

Because PostgreSQL parses arguments inside a hand-typed `EXECUTE` command in a SQL console, we use console **literal escaping** to construct the quoted test string. **In applications**, use driver parameter binding rather than building literals manually.

### 25.3. Test Cases to Include

| Input type | Test goal |
|---|---|
| `DRAFT` | Returns only expected rows |
| Empty string | Does not break the query |
| Single quote | Preserved verbatim as data |
| Double quote | Preserved verbatim as data |
| Semicolon | Does not trigger an extra statement |
| `AND`/`OR` text | Treated solely as characters in value |
| Comment markers | Do not become SQL comments |
| Unicode and accented names | Not mangled by sanitizers |
| `NULL`/missing field | Proper validation and NULL semantics |
| Very long string | Capped by resource limits, no hangs |
| Different tenant | Cannot read or write unauthorized data |
| Sort column outside allowlist | Rejected early |
| Empty/oversized IN list | Handled within bounds |
| LIKE with `%` and `_` | Matches literal vs. wildcard requirements |
| Data read from DB/queue | Never re-concatenated as SQL code |

The goal is to **verify the code/data boundary and authorization hold**, never to target unauthorized systems.

### 25.4. Test Using a Low-Privilege Role

If tests run as superuser, SQL injection can behave differently than in production. Create a test role matching the real application role's privileges, populate dummy data, and confirm:

- Unrelated tables cannot be read.
- Other tenants' rows cannot be accessed.
- Out-of-scope DDL/DELETE cannot execute.
- Internal errors do not leak into responses.

## 26. When Parameters Cannot Represent SQL Structure

Some business requirements genuinely require choosing SQL structure:

- Reports choosing among a few grouping dimensions.
- UI sorting by supported columns.
- Selecting a staging table from a governed list.
- Query builders letting users pick filters from a fixed set.

Instead of accepting **arbitrary SQL strings**, design a small structured DSL:

```json
{
  "filters": [
    { "field": "status", "op": "eq", "value": "DRAFT" }
  ],
  "sort": {
    "field": "createdAt",
    "direction": "desc"
  },
  "pageSize": 20
}
```

The application translates:

- `field = "status"` → allowlisted `status` column.
- `op = "eq"` → fixed `=` operator.
- `value = "DRAFT"` → **bind parameter**.
- `sort.field` → fixed column-name mapping.
- `sort.direction` → fixed `ASC` or `DESC` keyword.
- `pageSize` → bounded integer, bound as parameter.

```text
Structured input
     |
     v
Validate field/op/sort against allowlist
     |
     v
Assemble SQL solely from trusted fragments
     |
     v
Bind all untrusted values
     |
     v
DB executes under restricted privileges
```

### 26.1. Why Not Let Clients Send a WHERE Clause?

If an API accepts:

```json
{"where": "status = 'DRAFT' AND tenant_id = 10"}
```

then the client has been given permission to **author part of the SQL**. Even when intended only for filtering, it can embed arbitrary expressions outside the allowed scope. A tightly constrained DSL and AST-based query builder are far easier to defend.

### 26.2. Quoting Is Still Required When Names Come From Trusted Metadata

In systems creating dynamic staging tables, object names may come from server-managed metadata. Use the dialect's proper identifier-quoting function **after** verifying permissions and scope. Never splice raw names from requests into SQL, even if they pass a "looks valid" regex.

## 27. Distinguishing SQL Injection, Logic Bugs, and Pattern Bugs

| Symptom | Necessarily SQL injection? | Root issue |
|---|---|---|
| Input alters the number of SQL operators in the query | **Strong indicator** | Data parsed as syntax |
| `%` input makes LIKE return many rows | No, if bound safely | Wildcard/pattern semantics |
| User picks another `tenant_id` despite proper binding | No | Missing authorization |
| Query lacks `WHERE tenant_id` | Not necessarily | Query design bug |
| String-to-integer cast fails | Not necessarily | Validation/type conversion |
| SQL written by a DBA-privileged user | Not necessarily injection | May be an allowed feature, requiring privilege governance |
| ORM concatenates raw input into JPQL | Injection risk | Query language driven by input |
| Stored procedure concatenates input into dynamic SQL | Injection risk | Dynamic SQL mixes code and data |
| Query slows down on a bound 100,000-item IN array | No | Resource/performance issue |
| String parameter contains `' OR ...` and returns 0 rows | Not a flaw at the bind slot | Input stayed treated as data |

Accurate classification lets teams fix the exact layer instead of adding generic "sanitizers" that introduce new bugs.

## 28. Common Mistakes

### 28.1. "Users only pick from a dropdown, so they can't enter dangerous syntax"

A dropdown is only client-side UI; requests can be tampered with. The server must still bind values and enforce allowlists.

### 28.2. "I stripped single quotes from the input"

Valid data may need quotes, and injection also happens outside string literals. Parameterization is the primary solution.

### 28.3. "I used PreparedStatement, so the entire query is safe"

If the SQL string passed to `prepareStatement` was built earlier by concatenating `ORDER BY`/table/filter strings from the request, the vulnerability remains.

### 28.4. "I used a stored procedure, so it's definitely safe"

Stored procedures that concatenate strings into dynamic SQL are still vulnerable to injection.

### 28.5. "The ORM automatically escapes everything"

ORMs are only safe when using parameter binding and structured query builders properly. Native queries or concatenated HQL/JPQL remain dangerous.

### 28.6. "Data fetched from the database is trusted"

Stored data may have originated from users. Concatenating it back into SQL later causes second-order injection.

### 28.7. "Multi-statements are disabled, so we're done"

Altering a predicate inside a single SELECT is enough to leak data.

### 28.8. "We have a WAF, so we don't need to fix code"

A WAF may block some patterns, but it does not understand full SQL/ORM logic and cannot replace parameterization. Fix the code where queries are built.

### 28.9. "An alphanumeric regex check is enough"

Not all legitimate values are alphanumeric, and regexes do not separate data from SQL grammar.

### 28.10. "Binding WHERE is enough; arbitrary sort names are fine"

`ORDER BY` and identifiers are syntax slots; map them from enums/allowlists.

### 28.11. "I properly quoted the user-supplied table name"

Quoting prevents syntax breaks, not unauthorized selection of sensitive tables.

### 28.12. "Input is parsed as an integer, so no limits are needed"

Parsing an integer blocks syntax injection in that spot, yet you still need range checks, negative-value checks, overflow checks, tenant ownership checks, and page-size caps.

### 28.13. "Passwords can be compared directly in SQL"

Never store or compare plaintext passwords. Use password hashing and proper authentication flows, independent of SQL injection.

### 28.14. "A SQL syntax error is just a UI bug"

Such errors can leak schemas/queries and signal unsafe SQL construction. Investigate and fix the root cause.

### 28.15. "SQL injection only happens when someone tries to attack"

Valid input containing quotes or special characters can also break concatenated SQL strings. Bugs surface even during normal usage.

## 29. Defense Checklist Across the Development Lifecycle

### 29.1. When Designing APIs

- Classify each input as **value** or **query structure**.
- Keep query structure under server control.
- Never accept raw SQL fragments from clients unless the product is an authorized SQL tool.
- Use enums/allowlists for sort fields, directions, filter operators, and report sources.
- Cap page sizes, ID list lengths, payload sizes, and timeouts.
- Separate authorization from client-supplied fields.

### 29.2. When Writing Queries

- Bind every value: strings, numbers, dates, JSON, statuses, tenants, IDs.
- Never add quotes around `?`.
- Never concatenate `request.sortBy` directly into `ORDER BY`.
- Generate placeholders for `IN` lists or use DBMS collection parameters.
- Escape LIKE wildcards when literal `%`/`_` matching is required.
- Account for SQL NULL semantics and data types.
- For dynamic SQL in stored procedures, use bind/`USING`.
- Never build SQL strings from stored data without strict controls.

### 29.3. When Configuring the Database

- Application accounts follow **least privilege**.
- Separate read-only, write, and migration/admin accounts.
- Never use superuser accounts for normal requests.
- Restrict permissions on schemas, tables, and procedures.
- Consider RLS or tenant-checked views where appropriate.
- Set statement timeouts, quotas, and query monitoring.
- Maintain backups, logging, and auditing per policy.

### 29.4. When Testing and Reviewing

- Run tests under a low-privilege role.
- Test strings with quotes, comments, Unicode, wildcards, empty strings, and very long values.
- Test sort fields outside the allowlist.
- Test against cross-tenant data access.
- Review every SQL string-building site, including migrations, jobs, and background workers.
- Inspect repositories, ORMs, native queries, and stored routines.
- Run SAST/DAST within authorized scope alongside human logic reviews.
- Never send test payloads against systems you do not have permission to test.

## 30. Practice Exercises With Solutions

### Exercise 1. Identify the Root Cause

```java
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
```

**Question:** What is the primary flaw?

**Solution:** Untrusted `email` is concatenated directly into **SQL text**. If it contains syntax characters, it can alter the query. Fix with `WHERE email = ?` and `PreparedStatement.setString`.

### Exercise 2. Fix a JDBC SELECT

**Requirement:** Fix:

```java
String sql = "SELECT * FROM products WHERE category_id = " + categoryId;
```

**Solution:**

```java
String sql = "SELECT * FROM products WHERE category_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, categoryId);

    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

Still verify `categoryId` is within the user's authorized scope if the API restricts category access.

### Exercise 3. Which Is Data and Which Is Syntax?

```sql
SELECT order_id FROM orders WHERE status = ? ORDER BY created_at DESC;
```

**Solution:**

- `status` is a **bound value**.
- `created_at` is a **SQL identifier** chosen by code.
- `DESC` is a **SQL keyword** chosen by code.

If users can select sort field/direction, allow choices only from an allowlist—never bind column names as values.

### Exercise 4. Why Is ? Inside Single Quotes Wrong?

```java
String sql = "SELECT * FROM users WHERE name = '?'";
```

**Solution:** `'?'` is a string literal containing a question mark, not a placeholder. Write `WHERE name = ?` and call `ps.setString(1, name)`.

### Exercise 5. LIKE With a % Character

**Scenario:** A user enters `50%` and wants to match only strings containing the literal `50%`.

**Solution:** Parameter binding prevents SQL injection, yet `%` acts as a wildcard in LIKE. Use `LIKE ? ESCAPE '!'` and properly escape `!`, `%`, and `_` in the **pattern**, then bind the pattern.

### Exercise 6. IN With a List of IDs

**Scenario:** A user selects `[101,102,103]`, and code concatenates `idsCsv` into `IN (...)`.

**Solution:** Replace with `IN (?, ?, ?)` and bind all three IDs, or use a DBMS-appropriate array/table-valued parameter. Cap list length, handle empty lists, and keep the tenant filter.

### Exercise 7. Dynamic ORDER BY

```java
String sql = "SELECT * FROM orders ORDER BY " + sortBy;
```

**Solution:** Do not bind column names with `?`, and never concatenate raw `sortBy`. Map `"created"` → `"created_at"`, `"amount"` → `"total_amount"`, and interpolate only the code-selected fragment.

### Exercise 8. ASC/DESC

**Scenario:** The UI sends `direction = "desc"`.

**Solution:** Parse into an enum or compare strictly against `"asc"`/`"desc"`, selecting a fixed literal `ASC`/`DESC`. Never splice the raw direction string into SQL.

### Exercise 9. Tenant ID Taken From Request

**Scenario:** `WHERE tenant_id = ?` takes its ID from a form without permission checks.

**Solution:** SQL injection syntax risk is avoided, yet an authorization flaw remains. Source tenant from an authenticated server context and enforce appropriate row policies.

### Exercise 10. Stored Procedure Dynamic SQL

**Scenario:** A SQL Server procedure builds `@sql` by concatenating `@userStatus` and runs `EXEC(@sql)`.

**Solution:** Injection still exists because input becomes SQL code. Use `sp_executesql` with fixed query text and the `@status` parameter.

### Exercise 11. PostgreSQL PL/pgSQL USING

**Requirement:** Pass `status` into a dynamic query without string concatenation.

**Solution:**

```sql
EXECUTE
  'SELECT count(*) FROM orders WHERE status = $1'
INTO row_count
USING requested_status;
```

This sits inside a PL/pgSQL block where `row_count` and `requested_status` are declared. If a dynamic table name is needed, use identifier quoting and an allowlist.

### Exercise 12. Are ORMs Completely Safe?

**Scenario:** Hibernate is used, yet JPQL is constructed via `"... WHERE o.status = '" + input + "'"`.

**Solution:** No. An ORM cannot fix a query string after input was concatenated into it. Use `:status` and `setParameter("status", input)`.

### Exercise 13. MyBatis #{} vs. Raw Text

**Question:** Why is `#{status}` safer than `${status}` raw substitution for user values?

**Solution:** `#{...}` uses parameter binding; raw substitution injects text directly into the SQL, potentially altering query structure. Only use raw fragments from fixed mappings when strictly needed, such as column names.

### Exercise 14. Second-Order Injection

**Scenario:** A system saves report names using `PreparedStatement`, yet a nightly job reads the name and concatenates it into dynamic SQL.

**Solution:** Safe storage does not protect unsafe reuse. The job must still treat that name as untrusted, enforce an allowlist, and bind any values.

### Exercise 15. Distinguishing a LIKE Bug From Injection

**Scenario:** `WHERE name LIKE ?` is bound to `%` and returns nearly every row.

**Solution:** Not SQL injection at the parameter slot. This is wildcard semantics / search logic. Escape the pattern if users should not use wildcards.

### Exercise 16. Is Blocking Multi-Statements Enough?

**Solution:** No. Altering a `WHERE` condition inside a **single SELECT** can already expose data. Still bind parameters.

### Exercise 17. Is Escaping Single Quotes Enough?

**Solution:** No. Behavior depends on dialect/context and fails for identifiers, numbers, `ORDER BY`, and `LIKE`. Use parameter binding for values and allowlists for syntax.

### Exercise 18. Email/Name Values Containing Quotes

**Scenario:** A user has the name `O'Connor`.

**Solution:** Keep the value intact and bind it via `setString`; never strip apostrophes in the name of "security." Valid data must not be corrupted merely because code builds SQL unsafely.

### Exercise 19. Overly Broad Privileges

**Scenario:** A search service only needs SELECT on one view, yet connects to the DB with an account holding schema-wide DROP.

**Solution:** Reduce the account's privileges to the exact scope needed. This provides defense-in-depth to limit blast radius, **not a replacement** for fixing SQL injection in code.

### Exercise 20. SQL NULL

**Scenario:** `WHERE email = ?` with a SQL NULL parameter.

**Solution:** `= NULL` never evaluates to TRUE under standard SQL logic. Use a separate static query branch `email IS NULL` when searching for NULLs. This is a NULL-semantics issue, not injection.

### Exercise 21. Checking Trusted Sources

**Question:** Can data fetched from `saved_filters` be concatenated directly into SQL?

**Solution:** No. Stored rows may have originated from users. When reusing them to construct queries, continue applying allowlists, parameterization, and permission checks.

### Exercise 22. Dynamic Report Builder

**Scenario:** A user chooses `field=status`, `op=eq`, `value=DRAFT`.

**Solution:** Map `field` and `op` to code-defined fixed columns/operators; bind `value` with a placeholder. Never accept a raw `WHERE status = 'DRAFT'` SQL fragment from the user.

### Exercise 23. Distinguishing Authorization From Injection

**Scenario:** A program binds `orderId` properly, yet a user swaps `orderId` to another account's ID and views that order.

**Solution:** This is a missing ownership/tenant check, not necessarily SQL injection. Add `WHERE owner_user_id = ?` using a server-verified ID or equivalent authorization check.

### Exercise 24. Do Injection Tests Need a Production Database?

**Solution:** No. Use dummy data, a test database/container, and a low-privilege role. Never send test payloads against systems outside authorized scope.

### Exercise 25. Why Does "Safe" Code Fail When a User Types a Quote?

**Scenario:** Searching with a single quote triggers `syntax error near...`.

**Solution:** This indicates the code is likely concatenating data into a SQL string. Inspect query construction, fix with bind parameters, and add a regression test—do not merely hide the error message.

### Exercise 26. Limiting pageSize

**Scenario:** A query already uses `LIMIT ?`, yet clients can pass `pageSize=1000000`.

**Solution:** Not necessarily SQL injection, yet it poses a high resource-consumption risk. Cap `pageSize`, set timeouts, and use appropriate pagination.

### Exercise 27. Should Clients Choose Table Names?

**Scenario:** An API accepts `table=private_payroll` and inserts it into `FROM`.

**Solution:** No, unless it is a specialized SQL tool with dedicated authorization. Allow picking only from allowlisted reports/sources, verify user permissions, and avoid overly privileged DB accounts.

### Exercise 28. Comprehensive Fix for an UPDATE Statement

Broken statement:

```java
String sql = "UPDATE orders SET status = '" + newStatus
    + "' WHERE order_id = " + orderId
    + " AND tenant_id = " + tenantIdFromRequest;
```

**Solution:**

```java
String sql = """
    UPDATE orders
    SET status = ?
    WHERE order_id = ?
      AND tenant_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, newStatus);
    ps.setLong(2, orderId);
    ps.setLong(3, authorizedTenantId);

    int rowsUpdated = ps.executeUpdate();
    if (rowsUpdated != 1) {
        // Handle per business rules: not found or unauthorized.
    }
}
```

Add state-transition validation, transactions, and auditing per business requirements.

## 31. Official Documentation References

Use these references to verify exact APIs, bind syntax, and prevention recommendations. When implementing, consult docs matching your exact driver, DBMS, and framework versions:

- **OWASP — SQL Injection Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- **OWASP — Query Parameterization Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html
- **Oracle — Java JDBC PreparedStatement:** https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html
- **Java SE — PreparedStatement API:** https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html
- **PostgreSQL — PREPARE:** https://www.postgresql.org/docs/current/sql-prepare.html
- **PostgreSQL — PL/pgSQL Executing Dynamic Commands:** https://www.postgresql.org/docs/current/plpgsql-statements.html
- **MySQL — PREPARE Statement:** https://dev.mysql.com/doc/refman/8.4/en/prepare.html
- **MariaDB — PREPARE Statement:** https://mariadb.com/docs/server/reference/sql-statements/prepared-statements/prepare-statement
- **SQL Server — sp_executesql:** https://learn.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-executesql-transact-sql
- **Oracle Database — Dynamic SQL:** https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/dynamic-sql.html
- **SQLite — Bind Parameters:** https://www.sqlite.org/lang_expr.html#varparam
- **Python — sqlite3 parameter substitution:** https://docs.python.org/3/library/sqlite3.html
- **Spring JDBC — JdbcTemplate:** https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html
- **MyBatis — SQL Mapper XML:** https://mybatis.org/mybatis-3/sqlmap-xml.html

Guides may use different SQL dialect examples. Never copy PostgreSQL's `$1` syntax verbatim into JDBC or T-SQL's `@named` syntax into MySQL unless your driver and context support it.

## Conclusion

**SQL injection stems from mixing data with SQL code.** When an application concatenates untrusted input into a query string, characters meant to be data can be parsed by the SQL engine as quotes, operators, predicates, object names, or clauses.

The most effective defense is **keeping SQL structure fixed and passing values via bind parameters**: JDBC `PreparedStatement`, framework named parameters, `sp_executesql`, `EXECUTE ... USING`, or the equivalent DBMS API. For elements that **cannot be bound**—such as column names, table names, operators, or `ASC`/`DESC`—select strictly from **code-controlled allowlists**.

Additional layers—type/domain validation, LIKE wildcard escaping when needed, least privilege, RLS, tenant verification, timeouts, safe logging, transactions, and low-privilege role testing—reduce remaining risks. However, **escaping, regexes, WAFs, ORMs, or stored procedures cannot replace a clean code/data boundary**.

Remember: **"User-supplied values must be parameters, never SQL fragments."** And when users need to choose query structure: **"Select only from server-permitted structures, then keep binding all values."**
