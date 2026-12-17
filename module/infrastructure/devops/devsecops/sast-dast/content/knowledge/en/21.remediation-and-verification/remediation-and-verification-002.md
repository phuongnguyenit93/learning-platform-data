# Using Parameterized Queries and Separating Data from Statements

A user-supplied string may contain single quotes, percent signs, Unicode characters, newlines, or fragments resembling SQL commands. **A secure application must treat that string strictly as data**, never letting it determine statement structure. When values are concatenated directly into SQL text, an **SQL injection (SQLi)** flaw can cause the database to interpret part of the data as query syntax. The primary remediation is to **build SQL statements with application-controlled structure and bind all dynamic values using the database driver's parameter API**.

For example, suppose a system lets users search for orders by code **O'Reilly-001**. The single quote is valid user data, yet if concatenated directly inside SQL quotes it can break the string literal. With **PreparedStatement**, the quote stays inside a **data parameter** and cannot terminate the literal to inject SQL operators or conditions. This applies equally to data from message queues, CSV files, databases, third-party APIs, or system-generated codes—not just HTTP inputs.

This lesson belongs to the **Remediation and Verification** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps learners distinguish **SAST** from **DAST**, choose techniques for detecting vulnerabilities in source code and running applications, read/verify alerts, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson focuses on **using parameterized queries and separating data from statements**, explaining proper fixes and proving effectiveness through unit/integration/security tests.

**Learning objectives:**

- Distinguish **SQL template**, **parameter marker**, **bind value**, **identifier**, and **SQL keyword**; explain why data must never become syntax.
- Refactor Java/JDBC code from **Statement + string concatenation** to **PreparedStatement + setXXX**, across reads, writes, and batches.
- Use **JdbcTemplate**, **NamedParameterJdbcTemplate**, **JPA/Hibernate JPQL/native queries**, and understand the limits of query builders.
- Safely handle complex clauses: **LIKE**, **IN**, **ORDER BY**, sort direction, LIMIT/OFFSET, nullable fields, optional filters, and dynamic identifiers.
- Understand why **stored procedures, ORMs, validation, escaping, and WAFs** do not by themselves guarantee protection against SQLi.
- Maintain **authorization, tenant isolation, and least privilege** alongside parameter binding; proper binding does not make an unauthorized query lawful.
- Verify fixes using **CodeQL, Semgrep, ZAP, controlled SQL logging, Testcontainers/integration tests, and CI/CD quality gates**; never mark success solely because a scanner went quiet.

> **Safety boundary:** Practice only against authorized staging/lab databases and APIs with synthetic data and backups/rollbacks. Never run active scans against production systems, never test data-destructive payloads, never use real accounts, and never put SQL logs containing PII/credentials into tickets. The **.test** hostnames, tenants, users, and order IDs below are all illustrative examples.

## 1. SQL Injection Happens When Data Enters Syntax

A database needs two kinds of information:

1. **Query structure**: SELECT/INSERT/UPDATE/DELETE, table, column, operator, JOIN, ORDER BY, WHERE logic.
2. **Data values**: order code, email, status, price, tenant ID, start/end dates, search keywords.

When entire SQL statements are built by string concatenation, these two kinds get mixed.

~~~java
// Insecure: input can alter SQL text.
String code = request.getParameter("code");

String sql =
    "SELECT id, status FROM orders WHERE code = '" + code + "'";

try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    // ...
}
~~~

With code equal to **O'Reilly-001**, the SQL can become:

~~~sql
SELECT id, status
FROM orders
WHERE code = 'O'Reilly-001'
~~~

A parse error appears because **the data contains a quote**, not even because a user is attacking. A value crafted intentionally to change query logic can cause more severe consequences, depending on dialect, DB permissions, and execution context.

### 1.1. Visualizing the Path from Source to SQL Sink

~~~mermaid
flowchart LR
    A["Untrusted HTTP / file / queue / DB data"] --> B["Controller / worker"]
    B --> C["Service transformations"]
    C --> D{"SQL construction"}
    D -- "Concatenate data into SQL text" --> E["SQL syntax may be altered"]
    D -- "Fixed template + typed bind" --> F["Data remains strictly a value"]
    E --> G["Database parser / execution"]
    F --> G
~~~

**Defensive principle:** *SQL syntax is decided by trusted code; data values are passed through parameter bindings*. Maintain this principle across all layers, including stored procedures and dynamic helpers.

### 1.2. SQLi Is Not Only Expressions in WHERE

| Place where data is concatenated | Risk |
|---|---|
| WHERE condition | Alters filtering conditions |
| UPDATE SET / WHERE | Modifies unintended records |
| INSERT values | Alters data or breaks the statement |
| ORDER BY | Injects SQL expressions or changes semantics |
| LIMIT / OFFSET | Alters query structure/cost if unbound/unvalidated |
| SELECT projection | Selects unauthorized expressions/columns |
| FROM table name | Accesses unintended tables |
| Stored procedure dynamic EXECUTE | Dangerous syntax appears inside the routine |
| JPQL/HQL query string | Injection into the ORM query language |
| Native SQL in ORM | SQLi just like JDBC |
| Database function/operator dynamic arguments | Can affect syntax if strings are assembled unsafely |

**Not every input at every position can be bound.** Regular values can be bound; table/column names and keywords require an **allowlist/fixed-structure** solution.

## 2. How Parameterized Queries Work

A parameterized query is pre-designed with **placeholders** where data is needed.

~~~sql
SELECT id, status
FROM orders
WHERE tenant_id = ? AND code = ?
~~~

The application then passes **tenantId** and **code** as parameters, instead of using string concatenation.

~~~text
SQL template (trusted application-controlled):
    SELECT id, status FROM orders WHERE tenant_id = ? AND code = ?

Bindings:
    parameter 1: tenant-A, SQL type VARCHAR
    parameter 2: O'Reilly-001, SQL type VARCHAR

Interpretation:
    code is a single data value.
    Its quote and punctuation are NOT SQL operators.
~~~

The driver/framework is responsible for representing and transmitting the values to the database per the API/dialect. **The application must not place quotes around placeholders itself**, nor escape and concatenate into the string.

### 2.1. Parameter Transmission Mechanics Are Not Identical on the Wire

Depending on database, driver, and configuration, prepared/bound statements may use **server-side prepare**, protocol bind, or **client-side emulation** with driver-compliant literal handling. Do not assert that every JDBC PreparedStatement always sends SQL and values in two separate physical packets, or always caches execution plans. What must be verified is **safe binding semantics of the API/driver in use**—not that the name PreparedStatement automatically guarantees every query construction is safe.

**A prepared statement can still be dangerous** if the SQL template variable is built from input before calling prepareStatement.

### 2.2. Counterexample

~~~java
// WRONG: input is concatenated into the template before prepare.
String sql =
    "SELECT id FROM orders WHERE code = '" + userInput + "'";

PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
~~~

Even though the object is named **PreparedStatement**, **the SQL text is already mixed**. To be safe, markers must exist inside a **trusted template**, while input goes strictly into **setXXX / parameter binding**.

## 3. JDBC PreparedStatement: Fixing a SELECT Query

### 3.1. Old Insecure Code

~~~java
public Optional<Order> findByCodeUnsafe(
        Connection connection, String code) throws SQLException {

    String sql = "SELECT id, code, status FROM orders " +
                 "WHERE code = '" + code + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rs = statement.executeQuery(sql)) {
        if (!rs.next()) {
            return Optional.empty();
        }
        return Optional.of(new Order(
                rs.getLong("id"),
                rs.getString("code"),
                rs.getString("status")));
    }
}
~~~

Concatenating single quotes like this lets data affect statement structure. Do not keep this code even if the input already passes a regex check.

### 3.2. Fixed Code Using Bind Parameters

~~~java
public Optional<Order> findByCode(
        Connection connection,
        String tenantId,
        String code) throws SQLException {

    String sql = """
        SELECT id, code, status
        FROM orders
        WHERE tenant_id = ? AND code = ?
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, tenantId);
        ps.setString(2, code);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            return Optional.of(new Order(
                    rs.getLong("id"),
                    rs.getString("code"),
                    rs.getString("status")));
        }
    }
}
~~~

**Key characteristics:**

- The SQL template has a fixed structure.
- The **?** marker stands for a value, not enclosed in quotes **'?'**.
- **setString(1, tenantId)** binds the value to the first placeholder; JDBC indexes parameters starting at **1**, not 0.
- **setString(2, code)** passes data intact, including quotes.
- **try-with-resources** closes the statement/result set; while it does not directly affect SQLi, it manages resources properly.
- The code example uses an **Order record/class** already declared in the application; this illustrates the method, not a standalone runnable project.
- The **tenantId** value must come from **server-verified identity/membership**, not a self-declared request query parameter; binding does not replace authorization.

### 3.3. PreparedStatement Does Not Replace Data Authorization

This query can be free of SQLi yet still violate access control:

~~~java
PreparedStatement ps = connection.prepareStatement(
    "SELECT id, amount FROM invoices WHERE id = ?");
ps.setLong(1, requestedInvoiceId);
~~~

If caller A is allowed to pick B's invoice ID without a tenant/object guard in the service, **BOLA/IDOR** still exists. Parameterization only ensures **values do not break syntax**; it does not decide which data a user may view.

## 4. Bind the Right Data Type, Not Only Strings

JDBC provides methods such as:

| Data | Common JDBC setter | Notes |
|---|---|---|
| Text, code | setString | Preserves Unicode/quotes |
| Integer | setInt, setLong | Validate range, overflow |
| Money/decimal | setBigDecimal | Avoid float for money |
| Boolean | setBoolean | Depends on DB/dialect |
| Date/time | setDate, setTimestamp or appropriate typed setObject | Clear timezone/semantics |
| UUID | setObject with UUID when driver supports it | Do not guess type from String |
| Byte array | setBytes or appropriate stream API | Bound size |
| NULL | setNull(index, sqlType) or properly typed setObject | NULL semantics differ from empty string |
| JSON/array | Appropriate driver/dialect API | Parameterize entire JSON payload |

### 4.1. UPDATE Example with Multiple Parameter Types

~~~java
String sql = """
    UPDATE invoices
       SET status = ?, updated_at = ?
     WHERE tenant_id = ? AND id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "PAID");
    ps.setTimestamp(2, Timestamp.from(Instant.now()));
    ps.setString(3, verifiedTenantId);
    ps.setLong(4, invoiceId);

    int updated = ps.executeUpdate();
    if (updated != 1) {
        // Decide not-found, concurrency, or forbidden by policy.
    }
}
~~~

**Do not blindly return 200** if updated=0 or differs from expected. Check owner/tenant, optimistic locking, transactions, and idempotency separately. Do not leak or mutate another tenant's record just because the query is bound.

### 4.2. NULL and IS NULL

In SQL, **column = NULL** does not behave like an ordinary value equality check. Use **IS NULL** or **IS NOT NULL** with application-selected query structure.

~~~java
String sql = """
    SELECT id
    FROM orders
    WHERE tenant_id = ?
      AND archived_at IS NULL
    """;
~~~

If an optional filter is null, the code should **select a fixed template/fragment** with or without that condition and bind the corresponding values; never concatenate input directly to build syntax.

### 4.3. Binding Values Does Not Automatically Validate Business Rules

Negative quantities, an end date before a start date, or overly long order codes can still be **business-invalid** data even if they do not cause SQLi. Domain **input validation** must still be enforced: type, length, range, allowlists where appropriate, and clean error responses.

## 5. SQL Structure: Where Can Parameter Markers Be Placed?

| Component | Use bind marker? | Solution |
|---|---|---|
| Comparison value in WHERE | **Yes** | WHERE code = ? |
| INSERT/UPDATE value | **Yes** | VALUES (?, ?) |
| LIKE pattern | **Yes** | LIKE ? with bound pattern |
| Limit/offset value | Depends on DB/dialect, usually supported | LIMIT ? OFFSET ? with validation |
| Elements in IN | **Yes**, but requires matching marker count or array API | Expand placeholders/NamedParameterJdbcTemplate |
| Table name in FROM | **No** | Fixed table or allowlist mapping |
| Column name in SELECT/WHERE | **No** | Fixed field mapping |
| Column name in ORDER BY | **No** | Enum/allowlist mapping |
| ASC / DESC | **No** | Enum/boolean selecting fixed literal |
| SQL keyword, JOIN, UNION, operator | **No, not as data values** | Code-defined alternatives |
| Entire query fragment string | **No** | Never let caller pass raw SQL |
| Procedure name | Usually cannot be bound as a data value | Allowlist authorized routines |
| JSON path expression | Depends on DB/API; distinguish value vs. path syntax | Use function parameterization or allowlist |

**Common mistake:** treating **ORDER BY ?** as a way to switch column names. That is usually **a constant value expression**, not an identifier used by the database to pick a column. Structure must be mapped by the application beforehand.

### 5.1. Can Code-Selected Structure Use String Concatenation?

Yes—**concatenating fixed SQL literal segments owned by the application** differs from concatenating **input data**. For example, selecting one of three reviewed fields and inserting its corresponding literal into ORDER BY:

~~~java
String orderBy = switch (sortField) {
    case "createdAt" -> "created_at";
    case "amount" -> "total_amount";
    case "status" -> "status";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

String sql = """
    SELECT id, created_at, total_amount, status
    FROM orders
    WHERE tenant_id = ?
    ORDER BY """ + orderBy + " ASC";
~~~

Here **sortField is never inserted verbatim**; only **mapped literals** enter SQL. If sortField differs from expected names, fail closed.

## 6. Handling ORDER BY and Sort Direction Safely

An API often permits:

~~~text
GET /api/v1/orders?sort=createdAt&direction=desc
~~~

Counterexample:

~~~java
String sql = "SELECT id FROM orders ORDER BY " +
             request.getParameter("sort") + " " +
             request.getParameter("direction");
~~~

This is **SQL structure injection** because data controls column names and keywords. Bind markers cannot replace identifiers; an **allowlist** must be used.

### 6.1. Fixing with Fixed Mapping

~~~java
enum SortField {
    CREATED_AT, TOTAL_AMOUNT, STATUS
}

enum SortDirection {
    ASC, DESC
}

static String toSqlColumn(SortField field) {
    return switch (field) {
        case CREATED_AT -> "created_at";
        case TOTAL_AMOUNT -> "total_amount";
        case STATUS -> "status";
    };
}

static String toSqlDirection(SortDirection direction) {
    return direction == SortDirection.DESC ? "DESC" : "ASC";
}
~~~

Assemble from **two functions returning known literals**, never concatenating user strings:

~~~java
String sql = """
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = ?
    ORDER BY """ + toSqlColumn(field) +
             " " + toSqlDirection(direction) + ", id ASC";
~~~

**id ASC** provides a stable tie-breaker for pagination. Yet even a field inside the enum needs **field-level authorization** if the product forbids certain roles from inferring sensitive data via sort order.

### 6.2. Why Is Regex Validation on Column Names Insufficient?

Regex **[a-zA-Z_]+** may block many SQLi characters, yet still lets callers pick unauthorized column names, such as **internal_status**. A **business-level allowlist** is superior to syntax-only checks.

### 6.3. Mapping Table and Schema Names

If an application has two approved report tables:

~~~java
String table = switch (reportType) {
    case "daily" -> "orders_daily_report";
    case "monthly" -> "orders_monthly_report";
    default -> throw new IllegalArgumentException("Unknown report type");
};
~~~

After selecting the fixed table, still bind **tenantId, range, and status**. Never take tenantId as a schema/table name and concatenate it into SQL; multi-tenant schema designs require protected server-side mapping, dialect-correct identifier quoting, and least privilege.

## 7. JdbcTemplate in Spring: Using Parameter-Binding Overloads

Spring **JdbcTemplate** supports positional parameters. When using overloads passing **Object[]/varargs or PreparedStatementSetter** with an SQL template, the framework uses JDBC API parameter binding.

### 7.1. Insecure

~~~java
// Insecure.
String sql = "SELECT id FROM orders WHERE code = '" + code + "'";
return jdbcTemplate.queryForList(sql, Long.class);
~~~

### 7.2. Safe with Value Markers

~~~java
public List<Long> idsByTenantAndCode(
        String verifiedTenantId, String code) {

    String sql = """
        SELECT id
        FROM orders
        WHERE tenant_id = ? AND code = ?
        """;

    return jdbcTemplate.queryForList(
        sql, Long.class, verifiedTenantId, code);
}
~~~

**Note:** API overloads may change signatures/deprecation across Spring versions. Consult the documentation for the framework version in use. What must remain invariant is a **separate SQL template** and bound arguments—not every method signature is automatically safe.

### 7.3. With RowMapper

~~~java
public List<OrderSummary> listOrders(
        String verifiedTenantId,
        String status) {

    String sql = """
        SELECT id, code, status
        FROM orders
        WHERE tenant_id = ? AND status = ?
        ORDER BY id
        """;

    return jdbcTemplate.query(
        sql,
        (rs, rowNum) -> new OrderSummary(
            rs.getLong("id"),
            rs.getString("code"),
            rs.getString("status")),
        verifiedTenantId,
        status
    );
}
~~~

**OrderSummary** is an example DTO. **verifiedTenantId** must come from a verified security context; never use a body/query tenantId to bypass permissions.

### 7.4. Counterexample Using JdbcTemplate Yet Still Vulnerable to SQLi

~~~java
String sql = "SELECT id FROM orders WHERE code = '" + input + "'";

// Passing to jdbcTemplate does not rescue already-concatenated SQL text.
jdbcTemplate.queryForList(sql, Long.class);
~~~

A framework name does not make a dangerous query string safe. Review **the path forming the SQL string**.

## 8. NamedParameterJdbcTemplate: Expressing Parameters by Name

For queries with multiple filters, positional indexes 1/2/3 are error-prone. **NamedParameterJdbcTemplate** allows **:paramName**, which the framework translates into appropriate parameter bindings.

~~~java
public List<OrderSummary> search(
        String verifiedTenantId, String status, Instant from) {

    String sql = """
        SELECT id, code, status
        FROM orders
        WHERE tenant_id = :tenantId
          AND status = :status
          AND created_at >= :fromTime
        ORDER BY id
        """;

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", verifiedTenantId)
        .addValue("status", status)
        .addValue("fromTime", Timestamp.from(from));

    return namedParameterJdbcTemplate.query(
        sql, params,
        (rs, rowNum) -> new OrderSummary(
            rs.getLong("id"),
            rs.getString("code"),
            rs.getString("status")));
}
~~~

**Never allow SQL text to be supplied by users**, even when all other value parts are bound.

### 8.1. Reusing the Same Parameter Multiple Times

~~~sql
SELECT id
FROM orders
WHERE tenant_id = :tenantId
  AND (
    code = :keyword
    OR external_reference = :keyword
  )
~~~

One parameter used in two expressions remains strictly a **value**. Spring handles representing the necessary bindings on the underlying statement.

### 8.2. Avoid Confusing Parameter Names with Identifiers

~~~sql
-- Wrong goal: placeholder is a value, not a column name.
SELECT id FROM orders ORDER BY :sortColumn
~~~

Map **sortColumn** to fixed literals as in Section 6; do not pass it into MapSqlParameterSource expecting to alter SQL structure.

## 9. LIKE: Binding Parameters Does Not Mean Literal String Matching

In SQL, the **LIKE** operator treats **%** as zero or more characters and **_** as a single character (depending on collation/dialect). If a pattern is bound via PreparedStatement, input cannot change the syntax of the SQL statement itself. However, **LIKE wildcards are still interpreted inside the pattern value**, which can make search results broader than intended.

### 9.1. When Wildcard Search Is Intended

~~~java
String pattern = "%" + searchText + "%";
String sql = """
    SELECT id, title
    FROM products
    WHERE tenant_id = ? AND title LIKE ?
    """;
return jdbcTemplate.query(
    sql, productRowMapper, verifiedTenantId, pattern);
~~~

This prevents **SQL injection** from injected quotes or SQL expressions, though if a user types **%**, it remains a LIKE wildcard. When wildcard search is intended, enforce limits, timeouts, and document behavior for users.

### 9.2. When Exact Matching of % and _ Is Needed

To search literally for **100% complete**, escape LIKE wildcards per dialect. For instance, PostgreSQL using **!** as the escape character:

~~~java
static String escapeLikeLiteral(String raw) {
    return raw.replace("!", "!!")
              .replace("%", "!%")
              .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(searchText) + "%";

String sql = """
    SELECT id, title
    FROM products
    WHERE tenant_id = ?
      AND title LIKE ? ESCAPE '!'
    """;

return jdbcTemplate.query(
    sql, productRowMapper, verifiedTenantId, pattern);
~~~

**These are two distinct layers:** value binding prevents data from becoming SQL syntax; wildcard escaping adjusts **LIKE** semantics. The escapeLikeLiteral helper **does not replace parameter binding**. Test with **%, _, !**, Unicode, quotes, and empty strings against the test database.

## 10. IN: Lists of Values Must Still Be Bound

An API filtering multiple statuses often uses **status IN (...)**. Never concatenate a raw list from the request into SQL text.

### 10.1. Insecure

~~~java
// Insecure: user governs SQL text.
String sql =
    "SELECT id FROM orders WHERE status IN (" + csvFromRequest + ")";
~~~

### 10.2. NamedParameterJdbcTemplate List Expansion

~~~java
public List<Long> findIdsByStatuses(
        String verifiedTenantId, List<String> statuses) {

    if (statuses == null || statuses.isEmpty()) {
        return List.of(); // Explicit semantics for empty filter.
    }
    if (statuses.size() > 50) {
        throw new IllegalArgumentException("Too many statuses");
    }

    String sql = """
        SELECT id
        FROM orders
        WHERE tenant_id = :tenantId
          AND status IN (:statuses)
        ORDER BY id
        """;

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", verifiedTenantId)
        .addValue("statuses", statuses);

    return namedParameterJdbcTemplate.queryForList(
        sql, params, Long.class);
}
~~~

Spring **NamedParameterJdbcTemplate** expands the list into the appropriate number of parameter markers and binds each element; JDBC has no universal single placeholder representing a variable-length **IN** list. Bound the list size, handle empty lists per contract, and check dialect/database limits.

### 10.3. When Building Markers Manually

~~~java
String markers = String.join(
    ", ", Collections.nCopies(ids.size(), "?"));

String sql = "SELECT id FROM orders " +
    "WHERE tenant_id = ? AND id IN (" + markers + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, verifiedTenantId);
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 2, ids.get(i));
    }
    // Execute query and read results.
}
~~~

Here only code-generated **?** literals are joined; **ID values are never concatenated**. Prerequisites: non-empty list, length limit, valid element types. **Binding does not automatically check authorization** for IDs belonging to another tenant; keep tenant predicates or equivalent authorization.

## 11. LIMIT/OFFSET: Binding and Resource Bounds

When using PostgreSQL or a dialect supporting binding in LIMIT/OFFSET:

~~~java
int size = Math.min(Math.max(requestedSize, 1), 100);
if (pageIndex < 0) {
    throw new IllegalArgumentException("Negative page index");
}
long offset = Math.multiplyExact((long) pageIndex, size);

String sql = """
    SELECT id, code, created_at
    FROM orders
    WHERE tenant_id = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ? OFFSET ?
    """;

return jdbcTemplate.query(
    sql, orderRowMapper, verifiedTenantId, size, offset);
~~~

**Two separate concerns:** bind values to avoid injection; validate magnitude to avoid resource-exhausting queries. An integer parser alone does not guarantee pageSize is valid for business rules. Other dialects have distinct pagination syntax; verify against your actual database.

For large datasets, consider **keyset pagination** using bound cursors:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?
~~~

Cursors must also be verified for **tenant ownership and data types**, never allowing a user to guess another user's objects.

## 12. Dynamic Filters: Concatenate Only Code-Owned Fragments

A search endpoint with optional status, time, and amount filters:

~~~java
StringBuilder sql = new StringBuilder("""
    SELECT id, code, status, amount
    FROM orders
    WHERE tenant_id = :tenantId
    """);

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", verifiedTenantId);

if (status != null) {
    sql.append(" AND status = :status");
    params.addValue("status", status);
}

if (fromTime != null) {
    sql.append(" AND created_at >= :fromTime");
    params.addValue("fromTime", Timestamp.from(fromTime));
}

if (minAmount != null) {
    sql.append(" AND amount >= :minAmount");
    params.addValue("minAmount", minAmount);
}

sql.append(" ORDER BY id DESC");

return namedParameterJdbcTemplate.query(
    sql.toString(), params, orderRowMapper);
~~~

This constructs the query string dynamically yet **uses strictly fixed SQL literals**; all data values reside in the parameter source. Never write:

~~~java
if (status != null) {
    sql.append(" AND status = '" + status + "'");
}
~~~

**One unbound branch** is enough to create a vulnerability even if every other branch uses parameters.

### 12.1. Optional Filters and NULL

**status = :status** when status is null is not equivalent to **status IS NULL**. Explicitly design three cases: **unfiltered**, **filter IS NULL**, **filter specific value**. Choose fragments in code rather than turning user strings into SQL keywords.

### 12.2. Query Builders and Dynamic DSLs

**jOOQ**, **Querydsl**, **JPA Criteria API**, and similar frameworks can generate SQL from typed expressions. However, if code permits **raw SQL/plain SQL fragments**, the risk returns. All dynamically chosen field names, functions, and order expressions must come from an allowlist; values must still be bound.

## 13. JPA/Hibernate: HQL/JPQL Is Also Vulnerable to Injection If Concatenated

An ORM does not eliminate SQLi/HQL injection if the query language string is constructed from user input.

### 13.1. Insecure

~~~java
String hql =
    "select o from OrderEntity o where o.code = '" + code + "'";

List<OrderEntity> orders =
    entityManager.createQuery(hql, OrderEntity.class)
                 .getResultList();
~~~

### 13.2. Safe via Named Parameters

~~~java
List<OrderEntity> orders = entityManager
    .createQuery("""
        select o
        from OrderEntity o
        where o.tenantId = :tenantId
          and o.code = :code
        """, OrderEntity.class)
    .setParameter("tenantId", verifiedTenantId)
    .setParameter("code", code)
    .getResultList();
~~~

**Entity/field names** live in a code-controlled template. Values use **setParameter**. When using **createNativeQuery**, still bind values and inspect raw fragments.

### 13.3. JPA Criteria API

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<OrderEntity> cq =
    cb.createQuery(OrderEntity.class);

Root<OrderEntity> root = cq.from(OrderEntity.class);
cq.select(root).where(
    cb.equal(root.get("tenantId"), verifiedTenantId),
    cb.equal(root.get("code"), code));

return entityManager.createQuery(cq).getResultList();
~~~

Criteria builds an expression tree instead of strings, yet **property paths** derived from input must map to permitted attributes so users cannot pick sensitive paths.

### 13.4. Spring Data JPA

~~~java
@Query("""
    select o
    from OrderEntity o
    where o.tenantId = :tenantId
      and o.code = :code
    """)
List<OrderEntity> findByTenantAndCode(
    @Param("tenantId") String tenantId,
    @Param("code") String code);
~~~

Spring Data derived queries and named parameters typically eliminate concatenating values into query text. However, custom native queries, hand-concatenated query strings, dynamic sort expressions, and raw SQL still require review. **ORMs do not automatically enforce tenant access permissions.**

## 14. Other SQL Mappers: MyBatis Binding vs. Raw Substitution

Some frameworks support both **parameter binding** and **text interpolation**. In **MyBatis**, **#{value}** syntax normally creates parameter bindings, whereas **dollar-brace text substitution** injects text straight into SQL; therefore, if a user controls the substitution, SQL injection risk arises.

~~~xml
<!-- Mapper using value binding only. -->
<select id="findByCode" resultType="OrderDto">
  SELECT id, code, status
  FROM orders
  WHERE tenant_id = #{tenantId}
    AND code = #{code}
</select>
~~~

When changing table/column names by string, never feed user input directly into raw substitution. Create strict application-side mappings with controlled SQL structures. For every framework/library, read the exact version documentation; never treat words like **mapper**, **ORM**, or **repository** as automatic proof against SQLi.

## 15. Stored Procedures: Binding the Outer Call Is Not Enough

A procedure can execute static SQL safely, or it can build dangerous dynamic SQL **internally**.

### 15.1. Insecure Call

~~~java
String sql =
    "{call update_order_status('" + orderCode + "', 'PAID')}";

CallableStatement cs = connection.prepareCall(sql);
cs.execute();
~~~

Even though CallableStatement is used, **orderCode is concatenated before prepare**.

### 15.2. Calling a Procedure with Bind Parameters

~~~java
try (CallableStatement cs =
         connection.prepareCall("{call update_order_status(?, ?)}")) {
    cs.setString(1, orderCode);
    cs.setString(2, "PAID");
    cs.execute();
}
~~~

This protects values at the **outer call**, without proving that SQL statements constructed inside the procedure itself are safe.

### 15.3. PostgreSQL PL/pgSQL: EXECUTE ... USING

When a procedure genuinely needs a dynamic table name, e.g. in PostgreSQL:

~~~sql
-- table_name must come from a trusted allowlist, not directly from user.
EXECUTE format(
    'UPDATE %I SET status = $1 WHERE tenant_id = $2 AND id = $3',
    table_name
)
USING new_status, verified_tenant_id, order_id;
~~~

- **format with %I** quotes the SQL identifier per PostgreSQL rules, yet **does not grant authorization to use that table**. Still enforce allowlists and permissions.
- **USING** binds data to **$1, $2, $3**.
- Never use format instead of binding for data values.
- **SECURITY DEFINER** procedures can run with elevated privileges; check **search_path**, schema qualification, EXECUTE privileges, and owner context.

**Do not apply this PL/pgSQL syntax to Oracle/SQL Server/MySQL** without checking the dialect; each DB has its own dynamic SQL mechanisms.

## 16. Second-Order Injection: Safely Stored Data Remains Dangerous

SQLi does not only arrive directly from HTTP requests. A string can be **INSERTed via PreparedStatement**, then **read back and concatenated into a new SQL query** in a worker.

~~~text
T0: User submits reportTitle = "O'Reilly"
T1: INSERT reportTitle via parameter binding
T2: Worker reads reportTitle from database
T3: Worker concatenates reportTitle into SQL text for another report
T4: SQLi occurs at step T3, even though T1 was safe
~~~

### 16.1. Insecure

~~~java
String reportTitle = reportRepository.loadTitle(reportId);

String sql =
    "SELECT id FROM reports WHERE title = '" + reportTitle + "'";

jdbcTemplate.queryForList(sql, Long.class);
~~~

### 16.2. Fixed

~~~java
String sql = """
    SELECT id
    FROM reports
    WHERE tenant_id = ? AND title = ?
    """;

jdbcTemplate.queryForList(
    sql, Long.class, verifiedTenantId, reportTitle);
~~~

**Any value that could be influenced externally remains data when reused**: CSV, queue, email, partner API, JSON, DB, logs, tenant configuration. By contrast, mapping an enum to code-owned SQL literals is a controlled structural choice, not raw input.

## 17. Parameterization Does Not Stand Alone: Additional Defense Layers

A program can use parameter binding for all values and still violate security by **querying data the caller is unauthorized to view**. Likewise, a stored procedure or ORM with proper query binding running under an overly privileged DB account creates a large blast radius if another SQLi path exists.

| Control | What does it protect? | Does not replace |
|---|---|---|
| **PreparedStatement / named binding** | Values do not become SQL syntax | Authorization |
| **Allowlist identifiers** | Dynamic column/table/sort strictly from allowed set | Value binding |
| **Input validation** | Types, lengths, ranges, domain rules | Value binding |
| **Service authorization** | User/role/object/tenant permissions | SQLi prevention |
| **Row-Level Security (RLS)** | Restricts rows by DB policy | SQL query binding and security context |
| **DB least privilege** | Reduces impact if a flaw occurs | Root-cause fix |
| **Transactions / constraints** | Consistency and state transitions | Authz/SQLi prevention |
| **Query resource bounds** | Caps query cost | SQL syntax separation |
| **WAF/DB firewall** | Can block anomalous traffic/queries | Thorough code-level fix |
| **Secure logging** | Avoids leaking parameters and SQL | Query semantics protection |

### 17.1. Validation Does Not Prove SQLi Elimination

A regex restricting order codes to alphanumeric characters is useful domain checking. Yet regexes can change in the future; an import path or worker might bypass the regex; and not all valid data excludes quotes.

**Design rule:** *validate input per business rules, bind values regardless of validation*. Never annotate **validate()** as a safe sanitizer in Semgrep/CodeQL when it does not actually address SQLi risk.

### 17.2. Manual Escaping Is Not an Equivalent Fix

~~~java
// Not recommended as SQLi defense.
String escaped = input.replace("'", "''");

String sql =
    "SELECT id FROM orders WHERE code = '" + escaped + "'";
~~~

Escaping depends on **dialect, connection mode, encoding, and literal context**, and can break when queries change or databases migrate. OWASP prioritizes parameterization, avoiding manual escaping as the primary defense. Escaping **%/_** in LIKE merely adjusts wildcards—**completely different** from SQL literal escaping.

### 17.3. Least-Privilege DB Account and RLS

A catalog-reading app does not need **DROP TABLE**, schema administration, or superuser privileges. Tenant A's API should not use a DB connection that bypasses all row policies unless required. When using PostgreSQL RLS:

- Test USING/WITH CHECK policies per operation.
- Confirm the role/connection does not unintentionally have **BYPASSRLS**.
- Never trust a caller-supplied tenantId into session context.
- Verify connection pooling does not leak context across requests.
- Value binding remains necessary for every query.

**Proper RLS does not justify concatenating SQL text**, because injection can still affect expressions or other operations depending on privileges.

## 18. Code Remediation Workflow for an SQLi Finding

When CodeQL/Semgrep reports source→SQL sink or ZAP detects SQLi indicators:

~~~mermaid
flowchart TD
    A["SQLi finding on a query path"] --> B["Identify source, sink, build, SQL dialect"]
    B --> C["Read full query construction path"]
    C --> D{"Does input enter syntax?"}
    D -- "Yes" --> E["Choose fixed template + bind values"]
    D -- "Dynamic identifiers needed" --> F["Structural allowlist mapping"]
    E --> G["Check all branches, procedures, ORM"]
    F --> G
    D -- "No/Unclear" --> H["Analyze guards, SAST model, deployment"]
    H --> G
    G --> I["Unit tests + real DB integration"]
    I --> J["Safe DAST + authz regressions"]
    J --> K["Retest SAST + deployment"]
    K --> L{"Functional and secure?"}
    L -- "No" --> C
    L -- "Yes" --> M["Close with evidence"]
~~~

### 18.1. Reading Data Flow from All Sources

Do not look only for **request.getParameter()**. Trace sources such as:

- HTTP query/path/body, headers.
- Parsed CSV/Excel imports or file uploads.
- Event message/queue payloads.
- Previously stored DB, cache, or object store values.
- Webhooks and third-party APIs.
- Tenant-admin-editable configurations.
- Data transformations, helpers, batches, or procedures.

### 18.2. Identifying All SQL Text Construction Points

Search across the **readable** repository/modules:

- **Statement.executeQuery/executeUpdate/execute** with caller-constructed strings.
- **Connection.prepareStatement** receiving a query variable that might be concatenated.
- **JdbcTemplate.query/update/queryForList/execute** with dynamic SQL strings.
- **NamedParameterJdbcTemplate** with query fragments.
- **EntityManager.createQuery/createNativeQuery**.
- **Session.createQuery** in Hibernate.
- Raw interpolation in MyBatis or query builders.
- DB stored procedures/functions with dynamic EXECUTE.
- Search/report/export/worker SQL not covered by scanners.

**Do not "fix one file just to pass the scanner"** if the same helper or query pattern remains in other endpoints.

### 18.3. Distinguishing SQL Value vs. SQL Structure in Patches

Example legacy code for filter and order:

~~~java
String sql = "SELECT id FROM orders WHERE status = '" +
             status + "' ORDER BY " + sort;
~~~

The remediation design must have **two distinct handling paths**:

~~~text
status -> parameter binding value :status
sort   -> enum/allowlist mapping -> literal column name
~~~

Do not share one escapeSql function for both. If a product requirement does not actually need dynamic sorting, **removing the sort input** and using a fixed structure may be simpler.

### 18.4. Do Not Unintentionally Change Semantics

An injection patch can introduce regressions:

- Single quotes in valid codes are rejected instead of matched properly.
- LIKE starts matching wildcards differently than before.
- NULL/empty lists produce non-equivalent results.
- ORDER BY loses tie-breakers and pagination duplicates rows.
- Queries stop using indexes due to mismatched bind types.
- Role/tenant predicates are accidentally dropped.
- Updated row counts differ or transaction rollbacks misbehave.
- JPA native queries alter result mappings.

**A fix succeeds only when it blocks input-driven syntax changes while preserving valid business contracts.**

## 19. Designing Test Datasets and Test Matrices

A PostgreSQL/Spring test lab with two tenants and synthetic data:

~~~text
Tenant A:
  user-A1: viewer
  order-A1: code=ABC-001, status=NEW
  order-A2: code=O'Reilly-001, status=PAID

Tenant B:
  user-B1: viewer
  order-B1: code=ABC-001, status=PAID
  order-B2: code=TENANT-B-ONLY, status=NEW
~~~

**Both tenants intentionally share an identical order code** to test that queries preserve the tenant predicate.

### 19.1. 25-Case Matrix

| ID | Input and action | Expected result |
|---|---|---|
| P01 | A1 searches code ABC-001 | Only order-A1 |
| P02 | B1 searches code ABC-001 | Only order-B1 |
| P03 | A1 searches O'Reilly-001 | Returns exact A2, no SQL error |
| P04 | A1 searches nonexistent code | Empty/not-found per contract |
| P05 | A1 searches code existing only in B | Does not disclose B |
| P06 | Search input containing quote | Does not alter SQL logic |
| P07 | Search input containing backslash | Treated as data value, no misparse |
| P08 | Search input containing Unicode | Matches/non-matches per valid collation |
| P09 | Empty string search input | Per validation contract |
| P10 | Search code exceeding max length | Safe validation error |
| P11 | LIKE input containing % | Literal/wildcard per design requirement |
| P12 | LIKE input containing _ and ! | Does not bypass search semantics |
| P13 | IN list of two statuses | Matches both statuses accurately |
| P14 | IN empty list | Matches contract, no invalid SQL |
| P15 | IN too many elements | Rejected early, no DoS |
| P16 | Valid sort field | ORDER BY exact column |
| P17 | Sort field not in allowlist | Rejected, no raw text inserted |
| P18 | Invalid sort direction | Rejected/intentional default |
| P19 | Negative/oversized page size | Validated/clamped per contract |
| P20 | Page index overflow | Safely rejected |
| P21 | One optional filter absent | Tenant guard preserved |
| P22 | All optional filters combined | All bound, right order/types |
| P23 | Worker reads previously stored DB code | No second-order SQLi |
| P24 | Stored procedure receives test data | Both outer call and internal SQL bound |
| P25 | Update order B using identity A | No unauthorized side effects |

**Destructive payloads or thousands of repeated requests are unnecessary** to confirm parameter binding. Cases with quotes, percents, and structurally unusual strings in **test fixtures** suffice to verify semantics; SAST/code review inspect remaining dataflow paths.

### 19.2. Checking No Side Effects

For rejected UPDATE/DELETE calls:

1. Snapshot order-B1 before the request.
2. Use identity A1 with a valid session and CSRF token if applicable.
3. Send an authorized test fixture request.
4. Check HTTP status/body.
5. Read B1 again using identity B1 and compare version/state.
6. Check event queues/notifications/audits if relevant.
7. If B1 changed despite a 403 response, it is an **authorization FAIL**, not a fixed SQL injection.

## 20. Unit Tests: What to Assert and What Is Insufficient

Unit tests can catch regressions in query builders:

- Dynamic sort keys map only to valid literals.
- Invalid sort/direction values are rejected.
- LIKE escape helper handles **%, _, !** per contract.
- Empty lists follow contract semantics without producing **IN ()**.
- Optional filters never drop the tenant predicate.
- Bind parameter counts, indexes, and types match the query.
- Nulls use **IS NULL** or appropriate handlers.
- All code paths use bindings rather than raw user text.

### 20.1. JUnit Test for LIKE Pattern

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class LikePatternTest {
    @Test
    void escapesWildcardsForLiteralSearch() {
        assertEquals("100!% complete",
            escapeLikeLiteral("100% complete"));
        assertEquals("a!_b!!c",
            escapeLikeLiteral("a_b!c"));
    }
}
~~~

This is a **helper test**; it does not prove the database interprets **ESCAPE '!'** properly. Integration tests against the real DB dialect are required.

### 20.2. Unit Test Checking Against Input Concatenation

A testable design separates **QuerySpec** into SQL template and params:

~~~text
QuerySpec:
  sql: "SELECT ... FROM orders WHERE tenant_id = :tenantId AND code = :code"
  parameters:
    tenantId = tenant-A
    code = O'Reilly-001
~~~

Assertions must prove **the SQL template contains no literal input**, and **the param map contains the exact values**. If the query has structural fragments selected from an allowlist, compare against the set of permitted SQL templates rather than expecting every query text to match one fixed string.

### 20.3. Do Not Mock Away What Needs Testing

A unit test mocking JdbcTemplate to return results regardless of SQL string **does not prove** the DB actually binds data. You need integration tests running through **the real driver + DB of the same dialect** in an isolated environment. H2/SQLite can help for unit and smoke tests, yet **differ from PostgreSQL/MySQL/SQL Server** in syntax, escaping, functions, NULL handling, and query planning.

## 21. Integration Tests on a Real Lab Database

A solid integration test includes:

- Same DB engine/dialect/version or meaningful compatible version as production.
- Schema/migrations matching the build.
- A/B test data, role/tenant fixtures, and special sample strings.
- Real data-access layer, connection pool, and transaction boundaries.
- Positive/negative assertions, not just response status.
- Recorded driver/JDBC/ORM versions.
- Rollback or ephemeral database per CI run.
- Redacted error logs printing neither tokens nor private data.

### 21.1. Spring Service Test Example

~~~java
@SpringBootTest
class OrderSearchIntegrationTest {

    @Autowired OrderRepository repository;

    @Test
    void matchesLiteralQuoteWithoutChangingQueryStructure() {
        var results = repository.search(
            "tenant-A", "O'Reilly-001");

        assertThat(results)
            .extracting(OrderSummary::code)
            .containsExactly("O'Reilly-001");
    }

    @Test
    void doesNotReadAnotherTenantsMatchingCode() {
        var results = repository.search(
            "tenant-A", "ABC-001");

        assertThat(results)
            .allMatch(o -> o.tenantId().equals("tenant-A"));
    }
}
~~~

This is **illustrative**; DTOs, repositories, and database fixtures must be declared in the actual application. The second test must ensure tenant-B has an order with the exact same code to avoid a vacuous negative test.

### 21.2. Testcontainers

**Testcontainers** can spin up PostgreSQL containers for integration suites in CI when runners have container permissions. However, this authoring step **does not execute Docker, Java/Gradle, or test suites**. In real applications, pin DB versions and test configs for reproducibility, never using mutable image tags as proof of production parity.

### 21.3. Passing a Quote-Value Test Is Still Insufficient

A query may filter quotes yet still concatenate input in another scenario. Therefore:

1. Review code to confirm SQL templates and bind APIs.
2. Check optional filter/sort/worker branches.
3. Run integration tests with representative data.
4. Retest SAST rules/code flow.
5. Run scoped DAST runtime tests if the endpoint has a web surface.

## 22. SAST: What Do CodeQL and Semgrep Detect?

### 22.1. CodeQL Java Query: java/sql-injection

CodeQL provides **java/sql-injection**, typically tracing query construction paths from user-controlled input across modeled JDBC/JPQL cases. Results can appear as **path-problem** traces showing source, taint propagation, and SQL sink.

**When triaging:**

1. Check **query ID**, query pack version, and code commit.
2. Is the source input from HTTP or persisted data?
3. Does taint flow to an **SQL syntax string** or strictly a **bind value**?
4. Do guards parameterize properly before the sink?
5. Is the code deployed and reachable?
6. Does the query use static structure and table/column allowlists?
7. Does any other branch still concatenate strings?

**A closed CodeQL finding does not mean SQLi is gone** if query config/parser/extraction failed or new paths fall outside the dataflow model.

### 22.2. Small Review-Only Semgrep Rule

An illustrative rule to inventory some **executeQuery** calls with direct concatenation:

~~~yaml
rules:
  - id: java-review-sql-concat-at-execution
    languages: [java]
    severity: WARNING
    message: >
      Review SQL string concatenation at execution.
      Bind data values using PreparedStatement or a safe ORM API.
    pattern-either:
      - pattern: $STMT.executeQuery($A + $B)
      - pattern: $STMT.executeUpdate($A + $B)
~~~

**This is a narrow rule, not validated/executed in practice.** It may flag safe concatenation of two SQL literals while missing queries constructed inside helpers or builders and passed via variables. Never claim it suffices for all SQLi.

Before using as a CI gate:

- Create Semgrep test fixtures: unsafe concat vs. safe prepared binding, dynamic fixed sort vs. user-controlled sort, stored procedure call vs. unsafe body.
- Run **semgrep --validate** and **semgrep --test** on rules in a dedicated workflow.
- If using **taint mode**, accurately model **pattern-sources, pattern-sinks, propagators, sanitizers**; overly broad sanitizers cause false negatives.
- Preserve rule ID, version, and exclusions.
- Never disable an entire SQLi rule because of one false positive in test code.

### 22.3. False Positives and False Negatives

| Situation | Interpretation |
|---|---|
| Semgrep sees concatenation of fixed SQL literal fragments | Possible false positive for a pattern-only rule |
| CodeQL tracks taint from request to value parameter | If genuinely bound, not SQL syntax injection |
| Persisted DB field source not modeled | Potential second-order SQLi false negative |
| Query inside stored procedure body outside repo | App SAST lacks coverage |
| ORM helper generating raw SQL unrecognized | Custom source/sink models needed |
| SAST 0 findings while extraction failed | SCAN_INCOMPLETE |
| SQLi finding disappears after fix | Verify rule stays enabled and scanned exact commit |

**Never define ordinary input validation as a sanitizer that clears SQLi taint.** A regex is not parameter binding.

## 23. DAST with OWASP ZAP: Active Scanning and Evidence Limits

ZAP includes **SQL Injection — Alert ID 40018**, an **Active Scan Rule** (not passive-only). The rule tries input variants producing response differences to detect SQLi; some DB-specific timing rules have higher limits and noise.

**Important:**

- **ZAP Baseline** mainly performs spider/passive scanning and **does not run active SQLi rule 40018 by default**.
- Run active SQLi scans only with approval covering hosts, methods, rates, fixtures, side effects, and rollbacks.
- Never test against production databases or real accounts.
- Test only authorized endpoints under proper authenticated contexts.
- A ZAP **Risk=High** alert is not automatically a **CONFIRMED** verdict; inspect evidence/behavior.
- Absence of alerts can result from auth failure, undiscovered endpoints, hidden DB errors, lack of rule coverage, or WAF blocking tests.

### 23.1. Post-Fix DAST Verification Workflow

1. Deploy the fix to staging with exact build, schema, and drivers.
2. Use test users/tenants with explicit permissions.
3. Send a **valid baseline search** and confirm synthetic data.
4. Send **test values with quotes and special characters** within approved scope.
5. Check responses match the contract with no DB syntax errors or data leakage.
6. Test sort, filter, IN, LIKE, and stored procedure paths.
7. Safely observe DB logs to confirm prepared queries/parameters use the proper mechanism.
8. When authorized, run ZAP active SQLi rule 40018 in an isolated, rate-limited test environment.
9. Re-verify A/B authorization and side effects.
10. Record results, scanner health, and coverage; do not rely solely on "0 alerts".

### 23.2. An SQL Error 500 Is Not Enough to Conclude SQL Injection

A 500 error can stem from **schema mismatch, static code syntax bugs, input type validation, or DB unavailability**. If the response exposes an SQL trace, that is a separate **error disclosure** issue. Inspect query assembly, parameter binding, context, and DB evidence before concluding SQLi.

### 23.3. No Need to Prove via Real Data Extraction

Defensive verification only requires evidence in a **lab with synthetic data**, code/dataflow, and tests. Never attempt to dump tables, alter accounts, read real tenant data, or probe DB metadata. If signs of real data access appear, escalate via incident response.

## 24. SQLi Fix Verification Evidence Must Cover Both Code and Runtime

A remediated finding should include:

| Layer | Evidence |
|---|---|
| Code | Raw string concatenation removed on source→SQL sink |
| API | SQL template separated from bound values |
| Dynamic structure | Sort/table/column mappings from fixed allowlist |
| Stored procedure | No internal raw SQL built from data |
| Runtime | Query handles special inputs without syntax errors |
| Authorization | Tenants A/B cannot leak/mutate cross-tenant data |
| Regression | Unit/integration tests pass against appropriate DB |
| SAST | Semgrep/CodeQL scanned exact commit, rules enabled |
| DAST | Endpoint tested in staging with right session/scope |
| Deployment | Fix commit present in relevant artifacts/replicas |
| Observability | Logs include correlation without exposing sensitive bind values |
| Ownership | Reviewer/owner, timestamp, and closure decision |

**Zero SAST alerts + zero DAST alerts is still insufficient** if neither covered that code path. Conversely, technical review and integration tests can provide strong verification evidence without needing a destructive proof-of-exploit.

## 25. End-to-End Example: Remediating a Multi-Tenant Order Search Endpoint

Suppose a test API:

~~~http
GET /api/v1/orders?code=O%27Reilly-001&sort=createdAt&direction=desc
Authorization: Bearer [TEST_TOKEN_A]
~~~

In the lab there are **tenant-A and tenant-B**, both having an order coded **ABC-001**. Only tenant-A has **O'Reilly-001**. The system supports searching by code, filtering by status, sorting, and pagination.

### 25.1. Legacy Design

~~~java
String code = request.getParameter("code");
String status = request.getParameter("status");
String sort = request.getParameter("sort");

String sql = "SELECT id, code, status FROM orders WHERE tenant_id = '" +
    request.getParameter("tenantId") + "'";

if (code != null) {
    sql += " AND code = '" + code + "'";
}
if (status != null) {
    sql += " AND status = '" + status + "'";
}

sql += " ORDER BY " + sort;

return jdbcTemplate.queryForList(sql);
~~~

**At least three groups of issues exist:**

1. **String concatenation of values** code/status/tenantId can turn data into SQL syntax.
2. **Sort structural fragment** from user lacks an allowlist.
3. **Tenant ID is trusted directly from the request**, creating BOLA risk even if code is parameterized.

Using **Statement.executeQuery** instead of JdbcTemplate leaves the core problem unchanged.

### 25.2. Remediation Specification

~~~text
Input:
  code: optional string, length 1..64
  status: optional enum NEW/PAID/CANCELLED
  sort: CREATED_AT / STATUS / TOTAL_AMOUNT
  direction: ASC / DESC
  page size: 1..100
  cursor/page index: valid typed value

Authorization:
  tenantId verified from authenticated identity
  invoice/order reads enforce tenant and permission

SQL:
  fixed SELECT/FROM/WHERE tenant predicate
  optional filter fragments fixed in code
  all values passed via named parameters
  sort column/direction selected by allowlist mapping
  pagination values bound and bounded

Output:
  only allowed rows and fields
  no raw SQL / stack trace in error response
~~~

### 25.3. Illustrative Remediation

~~~java
public List<OrderSummary> searchOrders(
        String verifiedTenantId,
        String code,
        String status,
        String requestedSort,
        boolean descending,
        int pageSize) {

    String column = switch (requestedSort) {
        case "createdAt" -> "created_at";
        case "status" -> "status";
        case "amount" -> "total_amount";
        default -> throw new IllegalArgumentException("Invalid sort");
    };

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    String direction = descending ? "DESC" : "ASC";

    StringBuilder sql = new StringBuilder("""
        SELECT id, code, status, total_amount, created_at
        FROM orders
        WHERE tenant_id = :tenantId
        """);

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", verifiedTenantId);

    if (code != null && !code.isBlank()) {
        sql.append(" AND code = :code");
        params.addValue("code", code);
    }

    if (status != null) {
        sql.append(" AND status = :status");
        params.addValue("status", status);
    }

    sql.append(" ORDER BY ")
       .append(column)
       .append(" ")
       .append(direction)
       .append(", id DESC LIMIT :pageSize");

    params.addValue("pageSize", pageSize);

    return namedParameterJdbcTemplate.query(
        sql.toString(),
        params,
        orderSummaryRowMapper
    );
}
~~~

**Example limitations:**

- **verifiedTenantId** must come from a security service checking user/tenant membership, not an unverified HTTP tenantId.
- **status** needs validation against business values; parameter binding protects syntax but does not check business states.
- The only **column/direction** strings reaching SQL text come from the switch and fixed literals. Never put **requestedSort** directly into SQL.
- **:pageSize** is a parameter value; the example targets PostgreSQL/dialects supporting bound LIMIT.
- **OrderSummary, orderSummaryRowMapper, namedParameterJdbcTemplate** are assumed to exist in the application; this illustrates a method rather than a standalone compilable project.
- Error handling must map IllegalArgumentException to 400/422 per API contract, never returning raw stack traces.
- Invalid inputs must be tested, not only happy paths.
- Sorting by a column can create a side channel on sensitive fields; allowlists must be reviewed per role.

### 25.4. Before and After Comparison Across Three Layers

| Criterion | Before fix | After fix |
|---|---|---|
| Values in SQL text | code/status/tenantId concatenated | :code/:status/:tenantId bound |
| Dynamic ORDER BY | Raw request sort | Fixed enum/switch mapping |
| Tenant isolation | Request tenantId trusted | Verified tenant context |
| Quote in code | Can trigger SQL parse error | Treated as literal code |
| Query with optional filters | Multiple input concatenation paths | Fixed fragments + params |
| Page size | Potentially unbounded | 1..100 and bound |
| SAST | Multiple concat sources | SQL syntax taint eliminated |
| DAST | Errors observable on special inputs | Stable semantics in lab |
| Side effects | Unverified | Regression confirms no unauthorized change |

### 25.5. How to Review the Pull Request

Reviewers should ask:

1. Does any user-controlled variable still appear in SQL text?
2. Are all dynamic identifiers selected from fixed mappings?
3. Did a new filter branch introduce string concatenation?
4. Are inputs from queues/databases bound just like HTTP inputs?
5. Do stored procedures contain unsafe dynamic SQL?
6. Do query builders expose raw SQL interpolation APIs?
7. Is tenant context independently verified?
8. Are resource and row permissions checked?
9. Do LIKE/IN/NULL/ORDER BY/pagination preserve exact behavior?
10. Do tests run on the exact database dialect and exact build?

## 26. Integrating Fixes and Verification into CI/CD

~~~mermaid
flowchart TD
    PR["Pull request fixing SQL query"] --> A["Review source/sink + SQL structure"]
    A --> S["Semgrep + CodeQL SAST"]
    S --> U["Unit tests: validation, mapping, LIKE/IN"]
    U --> I["Real DB integration: bound values + tenant A/B"]
    I --> B["Deploy isolated staging build"]
    B --> D["Bounded DAST/ZAP per approval"]
    D --> E["Check authz, responses, DB side effects"]
    E --> Q{"Assertions + scanner health OK?"}
    Q -- "No" --> F["FAIL / REVIEW / INCOMPLETE"]
    F --> PR
    Q -- "Yes" --> R["Merge/release + traceable evidence"]
    R --> T["Verify deployed artifact + regression"]
    T --> C["Close finding after independent retest"]
~~~

### 26.1. Splitting Tests by Stage

| Stage | What to check? | Limitations |
|---|---|---|
| PR | Query structure, Semgrep, CodeQL, unit tests | Does not see gateway/runtime yet |
| Integration CI | Testcontainers DB, schema migrations, A/B data | Slower than unit tests |
| Nightly staging | Search/report/export/worker against real DB driver | Needs fixture/auth setup |
| Pre-release | Scoped DAST ZAP, runtime behavior | Active scan needs approval |
| Post-deploy verification | Fixed version, service instances, logs | Do not scan production unapproved |
| Regression/maintenance | New filters, ORM upgrades, stored procedure changes | Rulesets need updates |

### 26.2. Gate Statuses

| Status | When | Action |
|---|---|---|
| **PASS** | Scanners/tests ran completely, assertions hold in scope | Archive artifacts |
| **FAIL** | Raw input alters SQL structure, authz leak, regressions | Block release |
| **REVIEW** | Suspicious SAST path with unclear context | Owner triage |
| **INCOMPLETE** | CodeQL extraction failed, ZAP unauthenticated, DB unavailable | Do not mark PASS |
| **COVERAGE_GAP** | Stored procedure/export/worker dialect untested | Add coverage |
| **BLOCKED_BY_POLICY** | Unauthorized to active-scan an endpoint | Do not self-grant permission |
| **RISK_ACCEPTED** | Real risk with approval, expiration, and residual risk | Monitor and review |

**Never allow disabling SQLi rules or deleting new tests just to turn the pipeline green.** If a case is a false positive, record evidence and suppress the exact fingerprint/branch with an owner and expiration.

### 26.3. Artifacts to Preserve

~~~text
findingId / CWE candidate
source rule + version + scanRunId
commit / build / deployed artifact
database engine + version
driver / ORM / framework versions
affected query paths and SQL template fingerprints
safe positive and negative test IDs
tenant A/B fixture descriptions
SAST and DAST scan health and scope
reviewer / owner / retest date
sanitized evidence of bound values
remaining coverage gaps and risk exceptions
~~~

Do not log **full bind parameter values** if they contain PII/tokens. For SQL separation evidence, store the SQL template, parameter count, types, and synthetic markers rather than real user data.

## 27. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Using PreparedStatement is always safe." | Not if the SQL string concatenated input before prepare |
| "Every ? prevents SQLi." | Markers must be in value positions and bound |
| "You can bind table/column names with ?." | Identifiers need allowlist mappings/fixed structure |
| "ORMs/JPA automatically block injection." | Concatenated HQL/JPQL/native SQL remains dangerous |
| "JdbcTemplate automatically fixes raw concat." | Not if caller passes already-mixed SQL text |
| "Escaping quotes is enough." | Depends on dialect/context; binding is primary defense |
| "Strict validation lets you skip binding." | Always bind all data values |
| "Once LIKE is bound, % becomes a literal character." | LIKE wildcard semantics still apply |
| "IN (:ids) takes one CSV string." | Bind each value or use list-expansion APIs |
| "ORDER BY ? switches columns." | No; placeholders are values, not identifiers |
| "Stored procedures are always safe." | Internal dynamic SQL may concatenate input |
| "Parameterization solves BOLA." | Tenant/object authorization is independent |
| "Data already stored in the database is trusted." | Second-order SQLi can still occur |
| "SAST silence means it's fixed." | Tool may lack coverage or be disabled |
| "ZAP SQLi rule is passive." | Alert 40018 belongs to active scan; needs approval |
| "SQL error 500 proves SQL injection." | Needs code/dataflow and behavioral evidence |
| "Client-side prepared statements are always weak." | Evaluate actual driver/API semantics, not just prepare location |
| "Prepared statements are always faster." | Planner/cache/driver determine speed; measure performance separately |
| "Parameter binding solves all dynamic queries." | Structural choices still need allowlists |
| "Mock JDBC unit tests are enough." | Need integration tests on real DB dialect |
| "Merged fix means finding is closed." | Must deploy and retest in affected scope |
| "Query logs showing values mean SQL is concatenated." | Loggers may render values for debug; check binding APIs/driver |
| "Binding one tenantId is enough." | If caller picks an unauthorized tenantId, BOLA remains |
| "Disable DAST to avoid noise." | Narrow scope/rate and triage FPs; do not drop coverage |
| "With a WAF, code fixes aren't needed." | WAF is only a compensating layer, not root-cause remediation |

## 28. Scenario Exercises and Solutions

### Exercise A — PreparedStatement Called After Concatenation

**Scenario:** code builds SQL using `+` from userInput, then calls connection.prepareStatement(sql).

**Answer:** **Still insecure**. Input entered SQL syntax before prepare. Change to a template with **?** and setString.

### Exercise B — Valid Value Containing a Quote

**Scenario:** order code **O'Reilly-001** caused an SQL parse error in the legacy query.

**Answer:** Use **WHERE code = ?** and bind the full value. Do not ban valid quotes from the domain just for the SQL parser.

### Exercise C — Client-Selected ORDER BY

**Scenario:** endpoint accepts **sort=created_at** and concatenates it directly into ORDER BY.

**Answer:** Even though syntax looks valid, this is raw structural input. Use an **enum/allowlist mapping** with fixed literals and reject unapproved column names.

### Exercise D — LIKE with Percent Sign

**Scenario:** user searches **100% complete** but the server returns far too many results.

**Answer:** Binding protected SQL syntax; the flaw is in **LIKE wildcard semantics**. If literal matching is required, escape %, _, and the escape character, then bind the whole pattern.

### Exercise E — Empty IN List

**Scenario:** query generates **IN ()** and fails at runtime.

**Answer:** Define empty-filter semantics: return an empty result or omit the filter per contract; never generate invalid SQL. For non-empty lists, use list expansion/bind values.

### Exercise F — Optional Filter with One Concatenated Branch

**Scenario:** tenantId and code use parameters, while optional status is appended as raw text.

**Answer:** An SQLi candidate remains on the status path. Fix all branches to use the parameter source.

### Exercise G — TenantId Bound, Yet User Picks B

**Scenario:** query **WHERE tenant_id = ?** binds value B supplied by user A.

**Answer:** Not SQLi thanks to binding, yet likely **BOLA**. Derive/verify tenant from server-side identity/membership.

### Exercise H — Stored Procedure Using Internal Dynamic SQL

**Scenario:** Java calls procedure via CallableStatement with bindings, yet the procedure concatenates a request field into an EXECUTE string.

**Answer:** The flaw remains **inside the procedure**. Use EXECUTE ... USING or dialect-appropriate bound dynamic SQL, plus allowlisted identifiers.

### Exercise I — Second-Order SQLi

**Scenario:** data from an imported file is INSERTed safely, then later concatenated into a reporting SQL query by a worker.

**Answer:** Data from the DB can still be user-influenced; workers must bind just like HTTP inputs.

### Exercise J — CodeQL Stops Reporting, Query Still Vulnerable

**Scenario:** pipeline switched rule packs so java/sql-injection stopped running, dropping alerts to 0.

**Answer:** **SCAN_INCOMPLETE/COVERAGE_GAP**, not verified fixed. Check query suites/extraction and retest the code path.

### Exercise K — ZAP 40018 Reports High on Staging

**Scenario:** ZAP raises alert 40018 with response-difference evidence, while DB connection and input handling are not yet checked.

**Answer:** Investigate code/driver/SQL template and fixtures. Risk label is not yet confirmed; run active scans only per approval.

### Exercise L — Team Wants to Escape Quotes Everywhere

**Scenario:** patch replaces single quotes with double quotes before SQL concatenation.

**Answer:** Should not be accepted as the primary fix. Use parameterized APIs, protect structural inputs separately, and test against the real dialect.

### Exercise M — Query Builder with Raw SQL Fragment

**Scenario:** jOOQ/DSL binds values automatically, yet the team adds a raw condition taken from the request.

**Answer:** Audit plain/raw SQL APIs; never pass client text into structural fragments. Convert into code-owned conditions with bound data.

### Exercise N — Mock Test Passes While PostgreSQL Fails

**Scenario:** unit tests on H2 PASS, while production PostgreSQL differs on ESCAPE syntax/array binding.

**Answer:** Add integration tests with the **exact DB dialect** in a sandbox. Unit tests do not replace DB-level verification.

### Exercise O — Search Fixed While Export Worker Still Concatenates SQL

**Scenario:** search endpoint uses binding, while report export runs the legacy query.

**Answer:** Remediation is incomplete across affected paths. Trace source→sink, add tests for worker/export, and close only after all versions are deployed/retested.

### Exercise P — Fix Breaks Sorting Feature

**Scenario:** developer removes ORDER BY completely to clear alerts, making API pagination order unpredictable.

**Answer:** Preserve contracts: use allowlist mapping with fixed ORDER BY/tie-breakers rather than arbitrarily sacrificing valid functionality.

### Exercise Q — Driver Logs SQL with Values

**Scenario:** SQL log prints the username inside quotes even though code calls setString.

**Answer:** Some loggers interpolate values for debugging. **Do not conclude SQLi solely from logs**; check binding APIs, SQL templates, and driver semantics, and disable sensitive value logging in production.

### Exercise R — Prepared Query with Over-Privileged DB Account

**Scenario:** application uses PreparedStatement properly yet connects as superuser.

**Answer:** Parameter binding fixes SQL structure risk in that query, yet **least privilege** is missing. Restrict DB permissions and add controls without conflating them with the same SQLi flaw.

## 29. Self-Assessment Questions

**Question 1.** What boundary does SQL parameterization protect?

**Answer:** Keeping application-controlled query structure separate from bound data values.

**Question 2.** Why can a PreparedStatement still be vulnerable to SQLi?

**Answer:** Because the SQL template may already contain raw user input before prepare.

**Question 3.** What is the ? placeholder used for?

**Answer:** A placeholder for a value per database API, not table/column names or SQL keywords.

**Question 4.** How should ORDER BY from a request be handled?

**Answer:** Map sort key and direction to application allowlist literals.

**Question 5.** Does LIKE ? prevent % from acting as a wildcard?

**Answer:** No; for literal searches, escape LIKE wildcards separately and then bind.

**Question 6.** How can NamedParameterJdbcTemplate handle an IN list?

**Answer:** Expands the list into placeholders and binds each value; still check list size and empty lists.

**Question 7.** Can input validation replace binding?

**Answer:** No. Domain validation and parameterization have distinct responsibilities.

**Question 8.** Can concatenated HQL/JPQL be injected?

**Answer:** Yes. Use named/positional parameters or the typed Criteria API.

**Question 9.** Is calling a stored procedure with bind parameters enough?

**Answer:** Not if the procedure constructs unbound dynamic SQL internally.

**Question 10.** What is second-order SQLi?

**Answer:** Data stored earlier that is later misused inside a new SQL command.

**Question 11.** Does binding tenantId prevent BOLA?

**Answer:** Not automatically; tenantId must be server-verified alongside authorization.

**Question 12.** Which ZAP category does Alert ID 40018 belong to?

**Answer:** SQL Injection Active Scan Rule; not run by default in passive-only baselines.

**Question 13.** Is testing a quoted value enough to verify a fix?

**Answer:** No. Review SQL construction paths, branches, stored procedures, tests, and coverage.

**Question 14.** Is using H2 instead of PostgreSQL for all integration tests sufficient?

**Answer:** No if dialects/drivers/semantics differ. Include at least tests on a database matching the deployment environment.

**Question 15.** When is an SQLi finding closed?

**Answer:** When the root cause is fixed across affected paths/builds, deployed, and independent retesting including security/functional regressions passes with evidence.

## 30. Checklist for Fixing and Verifying SQL Parameterization

- [ ] Input sources and SQL/JPQL/HQL sinks identified on exact build/commit.
- [ ] SQL syntax receives no raw user-controlled data values.
- [ ] All values use PreparedStatement/framework bind APIs.
- [ ] Input is never concatenated prior to calling prepareStatement.
- [ ] Statement is not used to execute raw SQL containing input.
- [ ] JdbcTemplate overloads pass bind args instead of raw concatenation.
- [ ] NamedParameterJdbcTemplate passes params via Map/SqlParameterSource.
- [ ] JPA/Hibernate Queries use setParameter or typed Criteria.
- [ ] Native queries in ORMs are also bound.
- [ ] Query builders do not insert caller-supplied raw fragments.
- [ ] MyBatis and other SQL mappers use value binding, not raw substitution for input.
- [ ] LIKE wildcard semantics defined; literal search escapes per dialect before binding.
- [ ] IN lists expanded/bound with size caps and empty-list handling.
- [ ] ORDER BY columns and ASC/DESC come from fixed allowlists.
- [ ] Dynamic table/schema/column names checked for ownership, allowlisted, and dialect-quoted.
- [ ] LIMIT/OFFSET or cursors are bound/typed and bounded.
- [ ] Optional filters concatenate only fixed SQL literals and bind data.
- [ ] Null/IS NULL and data types are handled properly.
- [ ] Stored procedure calls are bound and internal dynamic SQL reviewed.
- [ ] No second-order SQLi in workers/reports/imports.
- [ ] Validation serves as an added layer, not a replacement for parameter binding.
- [ ] Manual SQL escaping is not used as the primary fix.
- [ ] TenantId comes from verified identity/authorization, never trusting raw requests.
- [ ] BOLA/IDOR tested alongside SQLi.
- [ ] DB account follows least privilege; RLS/DB policies checked if used.
- [ ] Query resource limits, timeouts, and page size policies enforced.
- [ ] Error responses contain no SQL/queries/secrets/PII.
- [ ] Logs do not write sensitive bound values to unprotected systems.
- [ ] Unit tests cover quotes, Unicode, %, _, !, null, optional filters.
- [ ] Integration tests use matching dialect/schema/driver with A/B test data.
- [ ] Positive cases still work per contract.
- [ ] Negative cases and side-effect assertions pass.
- [ ] Semgrep/CodeQL ran with exact ruleset/commit, not skipped.
- [ ] ZAP active rule 40018 ran only in authorized scope with proper auth/rate.
- [ ] 0 alerts is not inferred as safe when scanner/DAST coverage is missing.
- [ ] Fix deployed to affected environment, not merely merged.
- [ ] Independent retest recorded with reviewer, timestamp, and evidence.
- [ ] False positive findings reviewed/suppressed within narrow scope.
- [ ] Risk acceptances (if any) record owner, expiration, and residual risk.
- [ ] CI/CD gates distinguish PASS/FAIL/REVIEW/INCOMPLETE/COVERAGE_GAP.

## References

- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterization, identifier allowlists, stored procedures, avoiding manual escaping.
- [OWASP — Query Parameterization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html) — binding examples across languages and libraries.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — validation does not replace safe SQL APIs.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side authorization independent of SQLi.
- [Oracle JDBC — Using Prepared Statements](https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html) — PreparedStatement, placeholders, and setter indexes.
- [Spring Framework — JDBC Data Access](https://docs.spring.io/spring-framework/reference/data-access/jdbc.html) — JdbcTemplate and NamedParameterJdbcTemplate.
- [Spring Framework — Passing Lists of Values for IN Clause](https://docs.spring.io/spring-framework/reference/data-access/jdbc/parameter-handling.html) — list expansion and JDBC limits.
- [Jakarta Persistence — Query interface](https://jakarta.ee/specifications/persistence/) — typed queries and parameter binding.
- [Hibernate ORM — Query Language](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/) — HQL and bindings.
- [PostgreSQL — Executing Dynamic Commands](https://www.postgresql.org/docs/current/plpgsql-statements.html#PLPGSQL-STATEMENTS-EXECUTING-DYN) — EXECUTE, USING, format with identifiers.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — RLS and privilege scopes.
- [CodeQL — Query built from user-controlled sources](https://codeql.github.com/codeql-query-help/java/java-sql-injection/) — Java query ID java/sql-injection, source-to-sink evidence.
- [Semgrep — Taint Analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, sanitizers, and propagators.
- [OWASP ZAP — SQL Injection Active Rule 40018](https://www.zaproxy.org/docs/alerts/40018/) — active scan SQLi alert, risk, limitations.
- [OWASP ZAP — Active Scan Rules](https://www.zaproxy.org/docs/desktop/addons/active-scan-rules/) — SQLi rules and active testing limits.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scoped input/SQLi testing methodology.
- [CWE-89 — Improper Neutralization of Special Elements used in an SQL Command](https://cwe.mitre.org/data/definitions/89.html) — definition of SQL injection.

**Key takeaway:** **Separating data from statements** means **SQL templates and structural choices are code-owned; every data value passes through parameter binding**. PreparedStatement cannot rescue SQL text concatenated with input beforehand; nor do ORMs, stored procedures, input validation, or WAFs automatically guarantee safety. With **LIKE**, distinguish wildcard semantics; with **IN**, **ORDER BY**, dynamic identifiers, and filters, apply the right distinct solution. After fixing, prove **SQL syntax cannot be steered by input**, legitimate functions still work, **tenant/object authorization is intact**, and Semgrep/CodeQL/ZAP alongside unit/integration tests cover all paths on the exact build/deployment before closing the finding.
