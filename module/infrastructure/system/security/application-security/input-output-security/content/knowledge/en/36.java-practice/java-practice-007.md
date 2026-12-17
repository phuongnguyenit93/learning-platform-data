# Parameterized queries with JDBC or JPA

## Objectives and scope

SQL injection occurs when untrusted data alters the structure of a SQL statement. This vulnerability typically appears when an application concatenates request strings into a query, or uses an ORM yet still interpolates input into JPQL, HQL, or native SQL. A value intended strictly as data can be interpreted by the database as syntax, conditions, operators, or an additional statement.

Parameterized queries separate statement structure from data values. The application writes SQL/JPQL with fixed placeholders and then binds values through driver or persistence framework APIs. The database/driver handles values according to data type instead of splicing them into SQL source text. This is the foundational defense against SQL injection in Java, applicable across JDBC, JPA, and libraries built on top of them.

This lesson belongs to the **Java in Practice** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides controlling untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across contexts such as HTML, JavaScript, URLs, and JSON. In database access, keep input strictly in the role of values, validate types/ranges against business rules, and never let input control SQL syntax.

Core principles:

- Use JDBC `PreparedStatement` or JPA parameter binding for all data values.
- Never concatenate input into SQL/JPQL before calling prepare or bind parameter APIs.
- Placeholders represent values only; they cannot bind table names, column names, keywords, operators, or sort directions.
- For dynamic structural parts, select from a fixed server-defined allowlist.
- ORMs do not automatically eliminate SQL injection if the application constructs dynamic query strings or unsafe native SQL.
- Test queries with inputs containing quotes, special characters, Unicode, and canary payloads; also verify least-privilege DB permissions.

## 1. Why is SQL string concatenation dangerous?

SQL consists of keywords, table/column names, operators, predicates, and literals. If an application splices a user-controlled string into a query, data can become part of the syntax.

Unsafe example:

```java
String sql = "SELECT id, email FROM users WHERE email = '"
        + emailFromRequest + "'";

Statement statement = connection.createStatement();
ResultSet rs = statement.executeQuery(sql);
```

If `emailFromRequest` contains quotes or SQL expressions, the final query string can carry a completely different meaning from what was intended. Checking the email with a regex beforehand does not replace parameter binding: validation rules can have bugs, rules can change, or another field may go unvalidated.

Do not fix this example by manually replacing quotes, stripping semicolons, or hand-escaping characters. Escaping rules vary by database, charset, SQL mode, and position inside the statement. Always use parameter binding APIs.

### 1.1. Prepared statements separate code and data

With a parameterized query, the SQL template is fixed in advance:

```sql
SELECT id, email FROM users WHERE email = ?
```

Values are sent separately:

```java
PreparedStatement ps = connection.prepareStatement(
        "SELECT id, email FROM users WHERE email = ?");
ps.setString(1, emailFromRequest);
ResultSet rs = ps.executeQuery();
```

The `?` placeholder marks the slot for a value. The contents of `emailFromRequest` cannot close the quote to inject extra SQL conditions; it is bound strictly as parameter data.

Prepared statements may be parsed/prepared on the driver or database depending on driver and configuration. The security benefit comes from using proper binding APIs and keeping query structure separate from values, regardless of whether the database caches server-side statements long-term.

### 1.2. Parameter binding does not replace validation

Binding parameters prevents values from changing query syntax, but it does not guarantee values are valid per business rules. For example:

- `quantity = -500` is a syntactically safely bound value, yet it may be invalid in business logic.
- `tenantId` may be safely bound, yet if taken from the request rather than the authenticated principal, the query can still read another tenant's data.
- A search string may contain `%` or `_`; these are `LIKE` wildcards, not SQL injection, yet they can broaden results unexpectedly.
- Some data types may be converted or rounded by the driver/database; validate range and precision.

Therefore, the proper pipeline is parse, validate, authorize, and bind. Never use parameterization as an excuse to skip permission checks or bounds.

## 2. JDBC with PreparedStatement

JDBC provides `PreparedStatement` for positional value binding. Query text should be a static string or assembled from allowlisted structural fragments; input must never be concatenated directly into it.

### 2.1. SELECT with one parameter

```java
String sql = "SELECT id, email, display_name "
        + "FROM users WHERE email = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, emailFromRequest);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            String email = rs.getString("email");
            String displayName = rs.getString("display_name");
            // Map to DTO; never serialize raw ResultSet.
        }
    }
}
```

Parameter indices in JDBC are 1-based, not 0-based. Use try-with-resources to close statements and result sets. Connections are typically managed by a transaction manager or connection pool; do not close a pooled connection inside a method if the transaction framework owns it.

### 2.2. INSERT and UPDATE

```java
String sql = "INSERT INTO customer (email, display_name, active) "
        + "VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    ps.setString(2, displayName);
    ps.setBoolean(3, active);
    int affected = ps.executeUpdate();
    if (affected != 1) {
        throw new IllegalStateException("Unexpected insert count");
    }
}
```

`UPDATE` also binds every value:

```java
String sql = "UPDATE customer SET display_name = ?, active = ? "
        + "WHERE id = ? AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, displayName);
    ps.setBoolean(2, active);
    ps.setLong(3, customerId);
    ps.setLong(4, authenticatedTenantId);
    int affected = ps.executeUpdate();
    // Interpret 0/1 rows per API contract and authorization policy.
}
```

`authenticatedTenantId` must come from an authenticated and authorized principal/tenant context, never from an arbitrary value in the request body. Parameterization protects syntax; tenant predicates must still be designed properly to prevent IDOR/cross-tenant access.

### 2.3. Binding accurate data types

Choose the setter matching the column type and domain type:

| Data type | Common JDBC binding | Notes |
| --- | --- | --- |
| VARCHAR/TEXT | `setString()` | Check length and Unicode per contract. |
| INTEGER | `setInt()` | Check range before binding. |
| BIGINT | `setLong()` | Do not parse large integers through floating point. |
| BOOLEAN | `setBoolean()` | Do not convert strings via loose truthiness. |
| DECIMAL/NUMERIC | `setBigDecimal()` | Specify precision/scale; avoid `double` for money. |
| DATE | `setDate()` | Clarify timezone/date semantics. |
| TIMESTAMP | `setTimestamp()` or appropriate time API | Define timezone and precision. |
| BINARY/BLOB | `setBytes()` or streaming API | Enforce size limits and quotas. |
| SQL NULL | `setNull(index, Types.TYPE)` | Specify explicit SQL type when needed. |

Decimal example:

```java
BigDecimal amount = new BigDecimal(request.amount());
if (amount.scale() > 2 || amount.signum() < 0) {
    throw new ValidationException("Invalid amount");
}

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE invoice SET amount = ? WHERE id = ?")) {
    ps.setBigDecimal(1, amount);
    ps.setLong(2, invoiceId);
    ps.executeUpdate();
}
```

Validation must also check precision, scale, maximums, and domain currency rules. Never construct `BigDecimal` from `double` when exact decimal representation is required; use validated decimal strings or integer minor units per contract.

### 2.4. Binding NULL

In JDBC, `null` must be handled intentionally. `setNull()` can be used with an explicit SQL type:

```java
ps.setNull(1, Types.VARCHAR);
```

Some drivers accept `setObject(index, null)`, though type inference behavior varies. When encountering type inference errors or when the database requires a specific type, use `setNull` with the matching `Types` constant.

Do not convert empty strings into `NULL` or vice versa unless specified by the API contract. `NULL`, empty strings, and omitted fields can carry distinct business semantics.

### 2.5. Generated keys

When an insert needs a database-generated ID, use the generated keys API rather than running another concatenated query or guessing IDs:

```java
String sql = "INSERT INTO customer (email) VALUES (?)";

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, email);
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long newId = keys.getLong(1);
        }
    }
}
```

Generated keys still require authorization checks on subsequent requests. An ID is not proof that the caller owns the record.

## 3. Multiple parameters and dynamic conditions

Queries often involve multiple optional conditions. Keep SQL structure built by the server from fixed fragments while binding every value.

```java
String sql = "SELECT id, status, created_at FROM orders "
        + "WHERE tenant_id = ? AND status = ? AND created_at >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedTenantId);
    ps.setString(2, validatedStatus);
    ps.setTimestamp(3, Timestamp.from(fromInstant));
    try (ResultSet rs = ps.executeQuery()) {
        // Map results.
    }
}
```

For optional conditions, append only reviewed static fragments from code and add corresponding placeholders. Never append raw condition strings sent by the client such as `filter`, `where`, or `sortExpression`.

### 3.1. IN clauses with lists

JDBC `PreparedStatement` does not automatically expand a single placeholder into multiple values. `IN (?)` with one parameter holding `"1,2,3"` is a single string value, not three IDs.

Generate the exact number of placeholders from the element count, while binding only the values:

```java
List<Long> ids = validatedIds;
if (ids.isEmpty()) {
    return List.of();
}

String placeholders = String.join(",",
        Collections.nCopies(ids.size(), "?"));
String sql = "SELECT id, status FROM orders WHERE id IN ("
        + placeholders + ") AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int index = 1;
    for (Long id : ids) {
        ps.setLong(index++, id);
    }
    ps.setLong(index, authenticatedTenantId);

    try (ResultSet rs = ps.executeQuery()) {
        // Map results.
    }
}
```

The portion concatenated into the query consists purely of `?` markers generated by the application from a bounded count; no user values are concatenated. Cap the number of IDs—for example, at most a few hundred depending on workload and database parameter limits. For very large lists, consider temporary tables, table-valued parameters, or database-appropriate bulk mechanisms.

For empty lists, pick explicit semantics: return an empty result or emit an always-false predicate. Never generate `IN ()` and rely on how a specific database handles it.

### 3.2. LIKE and wildcards

Parameter binding prevents values from becoming SQL syntax, yet `%` and `_` still act as wildcards inside `LIKE`. If the requirement is a literal substring search, escape wildcards according to the SQL/DB dialect in use.

Example using `!` as the escape character:

```java
static String escapeLikeLiteral(String value) {
    return value
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

String sql = "SELECT id, title FROM documents "
        + "WHERE title LIKE ? ESCAPE '!'";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + escapeLikeLiteral(searchText) + "%");
    try (ResultSet rs = ps.executeQuery()) {
        // Map results.
    }
}
```

The escape character and `ESCAPE` syntax must be tested against the database dialect in use. If the product intentionally supports wildcard searches, `%`/`_` may be permitted deliberately; in that case, cap pattern complexity and protect query cost.

### 3.3. Dynamic ORDER BY

Column names or sort directions cannot be bound as values:

```java
// Incorrect expectation: ? does not represent an identifier.
String sql = "SELECT id, email FROM users ORDER BY ?";
```

Databases typically treat that parameter as a constant value rather than a column name. Do not work around this by concatenating `sort` from the request.

Instead, map the client's choice to a fixed fragment:

```java
enum UserSort {
    EMAIL, CREATED_AT
}

String sortColumn = switch (validatedSort) {
    case EMAIL -> "email";
    case CREATED_AT -> "created_at";
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, email FROM users ORDER BY "
        + sortColumn + " " + direction + " LIMIT ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, validatedLimit);
    // Execute.
}
```

This example assumes `validatedSort` is a server-produced enum after allowlist parsing, and `descending` is a validated boolean. Every concatenated fragment comes from a fixed set of literals in source code. Never use client string values directly, even after trimming or case normalization.

Apply the same principle to table names, schema names, columns, operators, `ASC`/`DESC`, function names, and other structural SQL parts. When identifiers must be dynamic, use an allowlist mapping logical keys to configured identifiers; dialect-specific identifier quoting is only supplementary, not a replacement for an allowlist.

## 4. Transactions, batching, and resource limits in JDBC

Parameterized queries alone do not guarantee correct transactions or DoS resilience. Connections, transactions, and batch sizes must be managed properly.

### 4.1. Transactions

```java
try {
    connection.setAutoCommit(false);

    try (PreparedStatement debit = connection.prepareStatement(
            "UPDATE account SET balance = balance - ? "
                    + "WHERE id = ? AND balance >= ?");
         PreparedStatement credit = connection.prepareStatement(
            "UPDATE account SET balance = balance + ? WHERE id = ?")) {

        debit.setBigDecimal(1, amount);
        debit.setLong(2, fromAccountId);
        debit.setBigDecimal(3, amount);
        int debited = debit.executeUpdate();
        if (debited != 1) {
            throw new IllegalStateException("Debit not applied");
        }

        credit.setBigDecimal(1, amount);
        credit.setLong(2, toAccountId);
        int credited = credit.executeUpdate();
        if (credited != 1) {
            throw new IllegalStateException("Credit not applied");
        }

        connection.commit();
    }
} catch (SQLException | RuntimeException ex) {
    connection.rollback();
    throw ex;
}
```

This is an illustrative transaction example; in applications using a framework transaction manager, let the framework manage begin/commit/rollback. Production code managing connections directly must restore auto-commit state, handle rollback failures, and avoid holding locks too long. Ownership, currency, precision, idempotency, and concurrency still need checks; parameter binding protects only SQL values.

### 4.2. Batch operations

Batching reduces round-trips, yet still requires binding every value and capping batch size:

```java
String sql = "INSERT INTO audit_marker (tenant_id, event_code) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int count = 0;
    for (AuditMarker marker : validatedMarkers) {
        ps.setLong(1, authenticatedTenantId);
        ps.setString(2, marker.eventCode());
        ps.addBatch();

        if (++count % 200 == 0) {
            ps.executeBatch();
        }
    }
    ps.executeBatch();
}
```

Batch size must be bounded according to memory, transaction duration, database limits, and retry semantics. Never accept an unbounded list from a client. For mandatory audit logs, ensure durability and handle batch errors per contract.

### 4.3. Query timeouts and result bounds

Set appropriate query timeouts for queries whose execution time could be influenced by input:

```java
ps.setQueryTimeout(5);
```

This is a JDBC timeout in seconds; exact behavior depends on the driver. Also cap page size, list length, date ranges, wildcard patterns, and concurrency. Use stable pagination and never load millions of rows into memory.

## 5. JPA and JPQL parameter binding

JPA supports parameter binding in JPQL. Named parameters make queries readable and reduce positional assignment mistakes.

### 5.1. Named parameters with EntityManager

```java
String jpql = "SELECT u FROM User u "
        + "WHERE u.email = :email AND u.active = :active";

TypedQuery<User> query = entityManager.createQuery(jpql, User.class);
query.setParameter("email", emailFromRequest);
query.setParameter("active", true);

List<User> users = query.getResultList();
```

The `:email` parameter is a value; it cannot alter entity names or field names. JPQL uses entity/attribute names from the object model, which do not necessarily match physical table/column names.

### 5.2. UPDATE and DELETE

```java
int updated = entityManager.createQuery(
        "UPDATE User u SET u.displayName = :name "
        + "WHERE u.id = :id AND u.tenantId = :tenantId")
    .setParameter("name", validatedDisplayName)
    .setParameter("id", userId)
    .setParameter("tenantId", authenticatedTenantId)
    .executeUpdate();
```

Bulk JPQL updates/deletes typically bypass some entity lifecycle/cascade behaviors and can leave the persistence context holding stale state. Flush/clear or refresh according to transaction design, check row counts, and ensure tenant/authorization predicates are included in the query or verified properly.

### 5.3. Collection parameters in JPQL

JPQL supports collection-valued parameters in `IN`:

```java
List<Long> ids = validatedIds;
if (ids.isEmpty()) {
    return List.of();
}

TypedQuery<User> query = entityManager.createQuery(
        "SELECT u FROM User u WHERE u.id IN :ids "
        + "AND u.tenantId = :tenantId", User.class);
query.setParameter("ids", ids);
query.setParameter("tenantId", authenticatedTenantId);
List<User> result = query.getResultList();
```

Handle empty lists before running the query because providers/databases may behave differently. Cap element counts to avoid exceeding parameter limits or generating expensive queries.

## 6. JPA Criteria API

Criteria API constructs queries from an object model instead of concatenating query text. It is helpful when combining many optional filters, yet still requires type checks, field allowlists, and authorization.

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<User> cq = cb.createQuery(User.class);
Root<User> user = cq.from(User.class);

List<Predicate> predicates = new ArrayList<>();
predicates.add(cb.equal(user.get("tenantId"), authenticatedTenantId));
predicates.add(cb.equal(user.get("active"), true));

if (emailFilter != null) {
    predicates.add(cb.equal(user.get("email"), emailFilter));
}

cq.select(user).where(predicates.toArray(Predicate[]::new));
List<User> result = entityManager.createQuery(cq).getResultList();
```

The `emailFilter` value is passed as an expression value, not concatenated into a query string. However, `user.get("tenantId")` still takes an attribute name. Never accept an attribute name from a client and pass it straight to Criteria API. Use an enum/allowlist mapping sort/filter keys to fixed metamodel attributes.

### 6.1. Dynamic sorting with Criteria

```java
Path<?> sortPath = switch (validatedSort) {
    case EMAIL -> user.get(User_.email);
    case CREATED_AT -> user.get(User_.createdAt);
};

Order order = descending ? cb.desc(sortPath) : cb.asc(sortPath);
cq.orderBy(order);
```

This example uses the static metamodel `User_` to avoid field-name mistakes. `validatedSort` must be an enum/allowlist; never turn free-form strings into dynamic paths.

## 7. Spring Data JPA

Spring Data JPA supports parameter binding in repository queries. Named parameters via `@Param` establish explicit bindings:

```java
public interface UserRepository extends JpaRepository<User, Long> {
    @Query("SELECT u FROM User u WHERE u.email = :email")
    Optional<User> findByEmail(@Param("email") String email);

    @Modifying
    @Query("UPDATE User u SET u.active = :active WHERE u.id = :id")
    int updateActive(@Param("id") long id,
                     @Param("active") boolean active);
}
```

Do not splice input into query strings by constructing dynamic query text in services instead of parameterized `@Query`. Static parameterized `@Query` JPQL is usually straightforward to review because query structure remains fixed in source code.

### 7.1. Native queries

Spring Data can execute native SQL:

```java
@Query(value = "SELECT * FROM users WHERE email = :email",
       nativeQuery = true)
Optional<User> findNativeByEmail(@Param("email") String email);
```

Named parameter binding protects values if the provider supports it properly for the dialect/driver. Native queries are still raw SQL; any dynamic identifiers, fragments, or expressions require allowlists just like JDBC. Do not assume a native query is safe merely because it sits in an annotation.

### 7.2. SpEL and query expressions

Spring Data supports certain SpEL expressions inside query annotations. Use only reviewed static expressions; never concatenate input into SpEL or let clients control expression source. An expression engine is a separate execution language; SQL parameter binding does not protect expression evaluation.

Never allow requests to submit arbitrary property names or SpEL expressions for query frameworks to evaluate. When dynamic filtering/sorting is needed, map selection keys onto predefined attributes.

## 8. Native SQL with JPA

Native SQL may be required for database-specific queries or performance tuning. Use `setParameter()` for every value:

```java
Query query = entityManager.createNativeQuery(
        "SELECT id, email FROM users WHERE tenant_id = :tenantId "
        + "AND status = :status");
query.setParameter("tenantId", authenticatedTenantId);
query.setParameter("status", validatedStatus);

List<?> rows = query.getResultList();
```

JPA native queries vary across providers and dialects regarding named/positional parameters and collection expansion. Per specification, positional parameters in native SQL follow different syntax and rules from JPQL; use styles supported by your provider and run integration tests against the production database. Never assume `IN (:ids)` expands collections automatically in every native query.

If a dynamic list is needed in native SQL, generate the bounded placeholder count and bind each value using the provider's API, or use JDBC/temporary tables/array parameters as supported by the database. Never concatenate list values into SQL strings.

### 8.1. Stored procedures

Stored procedures are not automatically safe. Invoke procedures using `CallableStatement` or JPA stored procedure APIs and bind parameters. Inside the procedure itself, if dynamic SQL is built via string concatenation, injection can still happen.

Review both application code and stored procedures:

- Are input parameters used strictly as values or concatenated into dynamic SQL?
- Are `EXECUTE IMMEDIATE`, `PREPARE`, or equivalents used with untrusted strings?
- Are dynamic table/column/order fragments allowlisted?
- Under which database privileges does the procedure execute?
- Can errors or returned records leak internal information?

## 9. SQL parts that cannot be parameterized

Parameters bind values only. SQL grammar contains elements that must be part of the query structure:

| Component | Can it be bound via `?`/`:name`? | How to handle |
| --- | --- | --- |
| String/number/date value in `WHERE` | Yes | JDBC/JPA parameter. |
| Value in `INSERT`/`UPDATE` | Yes | Parameter binding. |
| Value in `LIMIT`/`OFFSET` | Depends on database/driver support at that position | Bind if supported; still validate range. |
| Table/schema name | No | Allowlist logical key → fixed identifier. |
| Column name | No | Allowlist field/sort enum → metamodel/fragment. |
| `ASC`/`DESC` | No | Boolean/enum → fixed literal. |
| Operator (`=`, `LIKE`, `IN`, ...) | No | Select from fixed enum/code branch. |
| SQL expression/function | No | Never accept free-form expressions; map selection to fixed code. |
| Entire `WHERE`/`ORDER BY` fragment | No | Build from reviewed fragments, bind all values. |

Never rely on identifier quoting as the sole defense. Quoting syntax differs across databases; valid identifiers can still let users query tables or columns they are not authorized to access. Allowlists and authorization remain the primary controls.

## 10. Second-order SQL injection and other data sources

Input does not arrive solely from direct HTTP requests. Data can be stored in the database and later used in another query. This is second-order SQL injection: a value is initially saved safely as data, yet a subsequent job, report, or admin tool concatenates it into dynamic SQL.

Sources that must be treated as untrusted:

- Previously stored values from earlier requests.
- CSV/Excel imports or file uploads.
- Message queue/event payloads.
- Data from upstream APIs.
- Column names, filters, or query configurations created by tenants/admins.
- Data migrated or copied from legacy systems.

Parameterized queries must be used on every query construction site, not just public endpoints. There is no concept of "already stored in the database, therefore trusted SQL."

## 11. Database permissions and least privilege

Even when every query is parameterized, logic bugs or injection on another path can still occur. Application database accounts should follow least privilege:

- Read-only services have only `SELECT` on required schemas/tables.
- Write services have only the `INSERT`/`UPDATE`/`DELETE` privileges needed by their functionality.
- Never use DBA/root accounts or user/schema creation privileges unless the application genuinely needs them.
- Separate credentials per service/environment and rotate them on schedule.
- Restrict stored procedure, view, and schema privileges by purpose.
- Use tenant isolation/RLS where appropriate while still enforcing tenant checks at the application layer.
- Never log connection strings, database passwords, or tokens.

Least privilege limits blast radius when a query or code path is exploited. It does not replace parameter binding or authorization.

## 12. Transactions and authorization

Parameterized queries do not prevent IDOR or cross-tenant data access. Every sensitive query must include ownership/scope predicates derived from the authenticated principal:

```java
String sql = "SELECT id, amount FROM invoice "
        + "WHERE id = ? AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, invoiceId);
    ps.setLong(2, authenticatedTenantId);
    try (ResultSet rs = ps.executeQuery()) {
        // Process results per policy.
    }
}
```

Never trust a client-supplied `tenant_id` merely because it is safely bound. `authenticatedTenantId` must be determined from verified identity/session state. For updates/deletes, check row counts and handle 0-row semantics under a policy that does not disclose resource existence.

Transactions must preserve consistency across permission checks, state reads, and writes. For sensitive operations, consider locking or optimistic versioning to prevent race conditions. Never hold a transaction open while waiting on user input or network calls.

## 13. Logging and database errors

Do not log queries together with all parameter values by default. Query parameters can contain emails, tokens, PII, password reset codes, or financial data.

Safe logging should:

- Record query names/operation IDs or repository methods instead of raw SQL when unnecessary.
- Record row counts, duration, allowlisted database error codes, and request IDs.
- Redact or omit sensitive parameter values.
- Never return `SQLException.getMessage()` or database vendor details to clients.
- Bound log field lengths and neutralize control characters.
- Keep stack traces/diagnostic details in narrow-access internal logs.

For SQL exceptions, map constraint/driver codes through a controlled adapter. Do not classify errors via message substrings. Unknown database exceptions typically become generic server errors, and public responses never reveal table names, queries, or hostnames.

## 14. Testing parameterized queries

Tests must run against the real database engine/dialect or an equivalent integration environment. Unit tests checking only helpers do not prove ORM/provider binding is correct.

### 14.1. Testing that values cannot alter query structure

For every bound field, test values including:

- Single and double quotes.
- Backslashes and delimiter characters.
- Strings resembling SQL keywords or comments.
- Unicode, Vietnamese diacritics, and non-BMP characters.
- Empty strings, `null`, and very long values.
- Boundary numbers, decimal precision, and overflow.

Verify that values are stored/searched strictly as data without altering column counts, predicates, or query behavior. Use harmless canary values in tests; never run destructive payloads against production systems.

### 14.2. Testing dynamic identifiers

- Valid sort keys map to allowlisted columns.
- Unknown sort keys are rejected.
- Sort direction accepts only valid enum/boolean values.
- No code path concatenates raw identifiers from requests.
- Filter fields select only predefined metamodels/fragments.

### 14.3. Testing IN, LIKE, and pagination

- Empty, single-element, multi-element, and over-limit `IN` lists.
- Database parameter limits are never exceeded.
- `LIKE` literals `%`, `_`, and escape characters are handled per contract.
- Wildcard search, if permitted, bounds pattern complexity/cost.
- `LIMIT`/`OFFSET` enforce ranges, integer types, and maximums.
- Pagination remains stable across varying sort and filter inputs.

### 14.4. Testing JPA/JDBC integration

- JDBC `PreparedStatement` binds in exact order and type.
- JPQL named parameters work with the provider in use.
- Native query binding works with the production dialect.
- Collection parameters in JPQL and native queries have tested behavior.
- Stored procedure parameter binding and internal dynamic SQL are reviewed.
- Transactions roll back when a step fails.
- Tenant scope and authorization cannot be overridden from requests.
- Database accounts hold no privileges beyond service requirements.

### 14.5. Regression and observability

- Verify error responses never expose SQL/driver messages.
- Logs contain no passwords/tokens or raw sensitive parameters.
- Query timeouts and pagination cap resource cost.
- Dependency/provider upgrades do not unexpectedly alter binding behavior.
- Tests do not rely solely on H2 when production uses a database with different dialects/semantics, unless H2 serves only as an additional layer.

## 15. Common implementation mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Concatenating input into SQL then calling `prepareStatement()` | Query structure is already altered before preparation. | Static SQL template with separate value binding. |
| Using `Statement` for queries with input | Data can become SQL syntax. | `PreparedStatement` or parameterized ORM APIs. |
| Assuming `?` can replace column/table names | Identifiers are not bound; query fails or falls back to unsafe concatenation. | Allowlist identifiers and sort directions. |
| Binding a comma-separated string into `IN (?)` | Database sees one value instead of a list. | Generate placeholder counts or use collection parameters appropriately. |
| Not handling empty lists | Invalid SQL or dialect-dependent semantics. | Return empty or use a false predicate per contract. |
| Binding `LIKE` without handling wildcards | Users can expand search results unexpectedly. | Escape `%`/`_` when literal search is required. |
| Using an ORM while concatenating JPQL/native SQL | ORMs do not automatically protect dynamic query strings. | Named/positional parameter binding. |
| Stored procedures concatenating dynamic SQL | Injection still occurs inside the procedure. | Bind values inside procedures and allowlist identifiers. |
| Taking tenant/owner from the request | Query may be syntactically safe yet violate authorization. | Derive scope from the authenticated principal. |
| Using `double` for money | Precision and rounding errors. | `BigDecimal` or integer minor units. |
| Logging unredacted SQL parameters | Leaks PII, tokens, and sensitive data. | Log operation metadata and apply redaction. |
| Database account with DBA privileges | Increases blast radius upon bug or compromise. | Service-scoped least privilege. |

## 16. Review checklist

- [ ] Every value from requests, files, queues, databases, or upstreams is parameter-bound when placed into a query.
- [ ] No input is concatenated into SQL/JPQL/HQL/native queries prior to preparation.
- [ ] JDBC uses `PreparedStatement` with type-matched setters; parameter indices start at 1.
- [ ] JPA uses named/positional parameters or Criteria API with value binding.
- [ ] Exceptions or SQL details are never serialized/executed in client responses.
- [ ] Table/column/schema/function/operator/order direction choices come from server-side allowlists.
- [ ] Query structure never accepts raw `where`, `sort`, `filter`, or expressions from clients.
- [ ] `IN` lists handle empty cases, maximum size, and database parameter limits.
- [ ] `LIKE` wildcards align with product semantics; escaped when literal matching is needed.
- [ ] Native queries, stored procedures, and internal procedure dynamic SQL are reviewed.
- [ ] Tenant/owner/resource scope comes from the authenticated principal; parameter binding is not confused with authorization.
- [ ] Numeric, decimal, date/time, null, and binary values are validated against domain rules.
- [ ] Transactions, row counts, concurrency, and retry/idempotency are designed appropriately.
- [ ] Query timeouts, pagination, batch sizes, and result sizes are bounded.
- [ ] Database credentials follow least privilege and never appear in logs.
- [ ] Integration tests against the production database/dialect cover binding, dynamic identifiers, `IN`, `LIKE`, and error paths.
- [ ] Logs and responses never expose raw SQL, parameter secrets, or vendor details.

## Conclusion

Parameterized queries with JDBC or JPA keep values separate from SQL structure and serve as the foundational defense against SQL injection. JDBC requires `PreparedStatement` with accurate type setters; JPA requires named/positional parameters or Criteria API. Placeholders cannot substitute for table/column names, operators, or sort directions, so dynamic structural pieces must be selected from fixed allowlists. Continue validating ranges, enforcing authorization from the principal, capping lists/patterns/query costs, using transactions properly, and protecting logs and database credentials. Integration testing against a real database confirms the driver/provider binds correctly and ensures native queries and stored procedures introduce no secondary vulnerabilities.
