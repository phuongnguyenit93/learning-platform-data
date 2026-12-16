# Parameterizing Queries and Preventing SQL Injection

SQL injection occurs when user-controlled data is concatenated into a SQL statement in a way that causes the database to interpret part of that data as syntax or query structure. An attacker can alter filter conditions, broaden the set of returned records, bypass login checks, read unauthorized data, or modify/delete data if the database account holds the corresponding privileges.

The core defense is to **separate statement structure from data values**. Write SQL statements with placeholders for values, then pass values through the parameter-binding API of the driver or framework. The database knows which parts are fixed syntax and which parts are strictly data. Never use string concatenation, string interpolation, or format strings to insert input into SQL value positions.

Parameterization is a foundational control, but it does not solve every security issue on its own. Placeholders typically replace only values, not table names, column names, keywords, operators, or sort directions. Dynamic structural parts must be chosen from an application-controlled allowlist. Applications still require authorization, validation, least privilege, error management, and security testing.

This lesson covers how SQL injection arises, how bind parameters work, how to handle dynamic query parts, and how to apply these principles in JDBC, ORMs, query builders, stored procedures, and SQL-generating DSLs.

## 1. What Is SQL Injection?

An application often receives data from a request, form, file, message, or another system and uses that data in a query. Risk arises when the application merges data into SQL source text before the database parses the statement.

Unsafe login query example:

~~~java
String sql =
    "SELECT id FROM users WHERE username = '"
    + username
    + "' AND password_hash = '"
    + passwordHash
    + "'";

Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Here `username` and `passwordHash` become part of the SQL text. If the input contains characters meaningful in the SQL grammar, it can alter how the parser understands the statement.

The issue is not whether the input contains special characters. The issue is that the application lets data control query structure.

### 1.1. The Code and Data Boundary

A safe query keeps its structure fixed:

~~~sql
SELECT id
FROM users
WHERE username = ?
  AND password_hash = ?;
~~~

The application binds values through the API:

~~~java
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, username);
statement.setString(2, passwordHash);

ResultSet result = statement.executeQuery();
~~~

The database/driver handles the values as parameter data. They are never concatenated into new SQL syntax.

### 1.2. Why Character Filtering Is Not Enough

A weak approach is stripping quotes, semicolons, or certain strings considered dangerous. This easily misses cases:

- Differences in literal representation across dialects.
- Encoding and Unicode.
- Comment syntax.
- Data types and implicit conversions.
- Stored procedures or dynamic SQL at another layer.
- Input stored and reused at a later time.
- Different SQL contexts such as strings, numbers, identifiers, or LIKE patterns.

Character denylists cannot replace bind parameters. Validation is still necessary for business rules and structure, but it is not a general-purpose SQL escaping mechanism.

## 2. What Impact Does SQL Injection Cause?

Severity depends on the query and the privileges of the database account.

Possible consequences include:

- Incorrect login or permission checks.
- Reading rows outside the user's scope.
- Bypassing tenant filters.
- Modifying or deleting data.
- Creating accounts or altering privileges if the DB role permits it.
- Exposing data through error messages or response timing.
- Causing heavy load or locking data.
- Affecting other tables if the same account holds broad privileges.

### 2.1. SQL Injection Does Not Happen Only on Login Screens

Input sources can include:

- Search boxes.
- Report filters.
- Sort parameters.
- API pagination.
- CSV imports.
- Webhooks.
- Message queues.
- Scheduled jobs.
- Tenant configurations.
- Data imported from partner systems.

Internal input should not be assumed trustworthy simply because it did not come directly from a browser. Data can be stored from an external source and pass through multiple services before becoming a query parameter.

### 2.2. Injection and Authorization Are Two Separate Problems

Bind parameters protect SQL structure from turning values into syntax. They do not automatically restrict which rows a user may read.

Injection-safe query example:

~~~sql
SELECT *
FROM invoices
WHERE tenant_id = ?
  AND invoice_id = ?;
~~~

If the application binds `tenant_id` taken from the request without checking permissions, a user can still request another tenant's invoice. Tenant identity must come from an authenticated context, and authorization must be enforced server-side.

## 3. Prepared Statements and Bind Parameters

A prepared statement is a mechanism allowing the application to send a SQL statement with placeholders and bind a value to each placeholder.

Conceptual flow:

~~~text
SQL template with placeholders
          |
          v
Parse / prepare statement
          |
          v
Bind typed parameter values
          |
          v
Execute statement
          |
          v
Return rows or update count
~~~

Example:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = ?
  AND status = ?;
~~~

The application passes customer ID and status through the driver API.

### 3.1. What Do Bind Parameters Do?

Parameter binding informs the database:

- What structure the statement has.
- Where placeholders sit.
- Which value is attached to each placeholder.
- The parameter's data type, if provided by the driver/API.

Values are processed as data according to the driver protocol. They cannot close a quote to terminate a literal and inject a new operator into the statement grammar.

### 3.2. Prepared Statements Are Not Always Server-Side Plan Caches

The API name `PreparedStatement` does not guarantee every driver uses the same internal strategy. Some drivers may emulate or partially transform statements on the client; databases may prepare, cache, or replan depending on the DBMS and configuration.

What matters is using the driver-supported parameter-binding API properly rather than assembling SQL with strings. For critical systems, consult driver documentation and actual configuration to understand protocol behavior, type mapping, and plan caching.

### 3.3. Parameter Data Types

Binding the right type avoids unwanted implicit casts and keeps semantics clear.

~~~java
PreparedStatement statement = connection.prepareStatement(
    "SELECT order_id FROM orders WHERE customer_id = ? AND created_at >= ?"
);

statement.setLong(1, customerId);
statement.setTimestamp(2, Timestamp.from(startTime));
~~~

Do not convert every value to `String` and leave the database to infer types. Use `setLong`, `setBigDecimal`, `setTimestamp`, `setBoolean`, or the corresponding typed API whenever possible.

### 3.4. Null Parameters

SQL has distinct semantics for `NULL`. The condition `column = NULL` is not equivalent to `column IS NULL`; the comparison typically evaluates to `UNKNOWN`.

To match rows with a null column, write:

~~~sql
WHERE optional_code IS NULL
~~~

JDBC can bind SQL `NULL` using `setNull` with the appropriate JDBC type, yet binding `NULL` into the placeholder of `optional_code = ?` still produces `UNKNOWN` and does not match null rows. If an optional condition is needed, design the query explicitly or create fixed query variants. Do not concatenate the `IS NULL` keywords from input.

## 4. JDBC: Using PreparedStatement Correctly

JDBC provides `PreparedStatement` to bind values by placeholder position.

Example:

~~~java
String sql = """
    SELECT order_id, total
    FROM orders
    WHERE customer_id = ?
      AND status = ?
      AND created_at >= ?
    ORDER BY created_at DESC
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);
    statement.setString(2, status.name());
    statement.setTimestamp(3, Timestamp.from(startTime));

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long orderId = result.getLong("order_id");
            BigDecimal total = result.getBigDecimal("total");
            // Map results into a DTO.
        }
    }
}
~~~

Values are bound separately. The SQL structure resides in application-controlled source code.

### 4.1. Parameter Indexes Start at 1

In JDBC, parameter indexes start at 1. Ensure binding order matches placeholder order. For long queries, named constants or wrappers can reduce positional mistakes.

### 4.2. Do Not Concatenate Values Before Preparing

The following remains unsafe:

~~~java
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
PreparedStatement statement = connection.prepareStatement(sql);
~~~

Even though the variable is a `PreparedStatement`, the SQL was already concatenated before preparing. There are no placeholders left to bind.

Correct approach:

~~~java
String sql = "SELECT * FROM users WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
~~~

### 4.3. Reusing a Statement

The same prepared statement can be used to bind multiple sets of values if the driver and lifecycle allow:

~~~java
String sql = "INSERT INTO audit_events(event_type, actor_id) VALUES (?, ?)";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (AuditEvent event : events) {
        statement.setString(1, event.type());
        statement.setLong(2, event.actorId());
        statement.addBatch();
    }

    statement.executeBatch();
}
~~~

Each batch entry holds separate values. Never concatenate per-event data into the SQL string.

### 4.4. Parameter Types and Precision

For monetary amounts, use `BigDecimal` and appropriate `DECIMAL`/`NUMERIC` types rather than floating-point numbers or uncontracted strings. For timestamps, define the timezone and SQL temporal type. Parameterization protects structure, while type correctness still requires explicit design.

## 5. ORMs and Named Parameters

ORMs or query frameworks often provide named parameters to avoid positional binding.

JPQL/HQL-style example:

~~~java
String jpql = """
    SELECT o
    FROM Order o
    WHERE o.customerId = :customerId
      AND o.status = :status
    """;

List<Order> result = entityManager
    .createQuery(jpql, Order.class)
    .setParameter("customerId", customerId)
    .setParameter("status", status)
    .getResultList();
~~~

Named parameters improve readability and reduce positional errors. Use the framework's parameter API; never interpolate values into JPQL/HQL/SQL.

### 5.1. ORMs Do Not Automatically Make Every Query Safe

An ORM may offer both safe APIs and APIs that accept raw SQL. Risks arise when using:

- String interpolation.
- Raw queries concatenating input.
- Dynamic native SQL.
- String-concatenated HQL/JPQL.
- Custom repositories building statements manually.

Inspect the specific API: does it bind values, or does it merely accept an already assembled string?

### 5.2. Criteria APIs and Query Builders

Criteria APIs or query builders usually represent queries as object/AST structures. When properly designed, values are passed as parameters and identifiers/operators are governed by metadata or enums.

However, builders are not automatically safe if they provide escape hatches like raw SQL strings or literal SQL fragments. Any raw fragment must be reviewed as trusted SQL code.

### 5.3. Entity Properties Are Not Arbitrary SQL Identifiers

ORMs typically map Java properties to columns via metadata. Use metamodels or explicit enum mappings rather than taking property names from requests and feeding them directly into `order by` or native queries.

## 6. Placeholders Are Only for Values, Not SQL Structure

A common misconception is that any part of a SQL statement can be bound.

The following does not work for binding a table name:

~~~sql
SELECT * FROM ? WHERE id = ?;
~~~

Prepared statement placeholders generally represent value expressions, not identifiers. The database needs table and column names when parsing/resolving the query.

Parts that usually cannot be bound as values:

- Schema, table, or column names.
- Keywords such as `ASC`/`DESC`.
- Operator names.
- Syntactic clauses such as `JOIN` types.
- Predicate snippets or SQL fragments.
- Lists of identifiers.

Do not replace placeholders with input string concatenation. Choose structural elements from a fixed set of options.

## 7. Dynamic ORDER BY: Use an Allowlist

Suppose the UI allows users to sort by creation date, total amount, or status.

Unsafe:

~~~java
String sql =
    "SELECT order_id, total FROM orders ORDER BY "
    + request.sortField()
    + " "
    + request.direction();
~~~

`sortField` and `direction` are SQL structure. They cannot be bound as values.

The safe approach is to map business choices to fixed fragments:

~~~java
enum OrderSort {
    CREATED_AT("created_at"),
    TOTAL("total"),
    STATUS("status");

    private final String column;

    OrderSort(String column) {
        this.column = column;
    }

    String column() {
        return column;
    }
}

enum SortDirection {
    ASC,
    DESC
}
~~~

After parsing the request into valid enums:

~~~java
String sql = """
    SELECT order_id, total, status, created_at
    FROM orders
    ORDER BY %s %s
    LIMIT ?
    """.formatted(sort.column(), direction.name());

PreparedStatement statement = connection.prepareStatement(sql);
statement.setInt(1, pageSize);
~~~

Here `sort.column()` can only return one of the identifiers defined in code; `direction` can only be `ASC` or `DESC` from the enum. `pageSize` is still bound as a value.

Do not use `toUpperCase()` or simple regexes to coerce arbitrary strings into valid identifiers. An allowlist is an intentional structural decision.

### 7.1. Allowlists Must Reject Invalid Values

If a request sends an unsupported sort field, return a validation error or fall back to a documented default. Never concatenate the unrecognized value verbatim or silently turn it into a SQL fragment.

### 7.2. Identifier Quoting Is Only an Additional Layer

Some databases support quoting identifiers using specific delimiters or rules. Dialect-correct quoting can protect identifiers against keyword collisions or special characters, but it does not replace an allowlist and authorization.

A syntactically valid identifier can still point to a table the user is not authorized to access.

## 8. Dynamic Table or Schema Names

Some multi-tenant applications use separate schemas or partitioned tables. If choosing a table/schema dynamically, map the authenticated tenant or resource type to an internal identifier.

~~~java
Map<TenantTier, String> schemaByTier = Map.of(
    TenantTier.STANDARD, "tenant_standard",
    TenantTier.ENTERPRISE, "tenant_enterprise"
);

String schema = schemaByTier.get(authenticatedTenant.tier());
if (schema == null) {
    throw new IllegalArgumentException("Unsupported tenant tier");
}

String sql = "SELECT id, status FROM "
    + quoteIdentifier(schema)
    + ".orders WHERE id = ?";
~~~

`quoteIdentifier` must use the mechanism appropriate for the database dialect. The schema value comes from an application-controlled mapping, never directly from the request. The ID is still bound.

JDBC lacks a universal `quoteIdentifier` function that is safe across all dialects. Use a vetted library's metadata/dialect API or a database-specific implementation; do not roll your own quoting by simply replacing quote characters. Allowlist mapping remains the step that determines which identifiers are permitted.

If the database supports row-level security or tenant discriminators, consider a shared schema/table with explicit tenant predicates and authorization policies. Dynamic schema selection does not replace tenant controls.

## 9. Dynamic IN Clauses and Value Lists

SQL often needs to filter by a list of IDs:

~~~sql
SELECT order_id, total
FROM orders
WHERE order_id IN (?, ?, ?);
~~~

The number of placeholders must match the number of elements. You can generate the count of `?` markers based on list size while still binding every element individually.

~~~java
List<Long> ids = request.orderIds();

if (ids.isEmpty()) {
    return List.of();
}

String placeholders = String.join(
    ",",
    Collections.nCopies(ids.size(), "?")
);

String sql = """
    SELECT order_id, total
    FROM orders
    WHERE order_id IN (%s)
    """.formatted(placeholders);

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        statement.setLong(i + 1, ids.get(i));
    }
    // Execute and map results.
}
~~~

The placeholders string is generated strictly from the element count and contains no user values. Bound the list size to prevent oversized queries or exceeding the database parameter limit.

### 9.1. Empty Lists

`IN ()` is invalid in many dialects. Handle empty lists in the application according to business semantics: return an empty list or emit an always-false predicate. Never let an empty input produce malformed SQL.

### 9.2. Very Large Lists

With thousands or hundreds of thousands of IDs, numerous placeholders can produce huge queries and poor plans. Depending on the database, consider:

- Array parameters.
- Table-valued parameters.
- Temporary tables.
- Staging tables.
- Joining against a relation holding the IDs.
- Controlled batching.

These mechanisms have their own semantics and syntax. Whichever approach is chosen, values must still be passed via safe APIs.

## 10. LIKE Patterns and Wildcard Characters

Bind parameters protect SQL structure, yet they do not remove the wildcard meaning of `LIKE`.

Example:

~~~sql
WHERE display_name LIKE ? ESCAPE '\'
~~~

If the user enters `%` or `_`, the database may treat them as wildcards. This is not necessarily SQL injection, but it can broaden search results beyond intent and consume excessive resources.

If business requirements call for literal substring matching, escape wildcards according to database rules and declare an appropriate `ESCAPE` clause. How escape characters and string literals are written depends on the dialect; the example above must be verified against the target database. Escaping `LIKE` patterns handles pattern semantics and does not replace parameter binding.

### 10.1. Distinguishing Two Layers

- Parameter binding prevents values from becoming SQL syntax.
- `LIKE` escaping defines whether `%` and `_` are interpreted as wildcards or literal characters.

Never substitute one layer for the other.

## 11. Stored Procedures and Dynamic SQL

Stored procedures can encapsulate queries and access permissions, but they are not inherently immune to SQL injection.

Procedures using static SQL with parameters are usually straightforward to protect:

~~~sql
-- Pseudocode; syntax varies by database
SELECT order_id, total
FROM orders
WHERE customer_id = p_customer_id;
~~~

Risk appears when a procedure builds dynamic SQL via string concatenation:

~~~text
dynamic_sql = "SELECT ... WHERE name = '" + input + "'"
execute(dynamic_sql)
~~~

Use the database's parameterization mechanism for dynamic statements, and allowlist identifiers if query structure must vary.

### 11.1. Binding Values in Dynamic SQL

Some databases support `EXECUTE ... USING`, `sp_executesql`, or equivalent APIs to bind values. Syntax varies by DBMS; use the native mechanism properly and avoid formatting literals manually.

### 11.2. Stored Procedures Still Need Authorization

A procedure running with owner/definer rights can hold broader privileges than the caller. Review execution context, ownership chaining, definer/invoker rights, and permissions on referenced objects.

Expose only necessary procedures and enforce business authorization at the proper boundary.

## 12. Second-Order SQL Injection

Second-order injection happens when data is initially stored as ordinary data, and later another piece of code retrieves that data and concatenates it into dynamic SQL.

Example:

1. A user saves a report name or filter definition.
2. The application stores the value in the database.
3. A batch job later reads that value.
4. The job concatenates it into a dynamic query.
5. The database interprets the stored data as SQL syntax.

Data stored in a database does not become trustworthy automatically. When placed into a new query, it must still be bound as a value or mapped to an allowlisted structure.

### 12.1. Trusting Internal Data Is a Mistake

Even if a data source previously passed validation, it should not be treated as SQL code. Validation rules can evolve over time, data can be imported from elsewhere, or another service may write values without the same rules.

Maintain the code/data boundary every time a query is constructed, not only on the initial request.

## 13. Safe Query Builders and SQL-Generating DSLs

In declarative systems, users may author a query DSL or filter object that a compiler translates into SQL. The compiler must keep AST structure and values separate.

DSL example:

~~~text
from orders
where customerId == :customerId
  and status in :statuses
order by createdAt desc
limit :pageSize
~~~

The AST may contain:

- Table references resolved through a catalog.
- Comparison nodes.
- Parameter nodes.
- Membership nodes.
- Sort nodes with enum directions.
- Limit nodes.

The compiler emits a SQL template:

~~~sql
SELECT order_id, customer_id, status, created_at
FROM orders
WHERE customer_id = ?
  AND status IN (?, ?)
ORDER BY created_at DESC
LIMIT ?;
~~~

And returns a pair:

~~~text
SqlCommand
  sqlTemplate: "SELECT ... WHERE customer_id = ? ..."
  parameters:
    - customerId
    - status[0]
    - status[1]
    - pageSize
~~~

The compiler should not emit a single SQL string with all values interpolated.

### 13.1. Identifiers Must Be Resolved from a Catalog

Table/field names in a DSL should resolve to authorized symbols or metadata. If the source lets users write field names, the compiler must verify that the field exists and the caller is authorized to access it.

Do not concatenate raw identifiers from a request into SQL merely because the DSL parser accepted the token.

### 13.2. Operators and Functions Must Be Allowlisted

The DSL should support a defined set of operators/functions. Do not allow users to inject raw SQL fragments unless it is reviewed trusted code behind a separate boundary.

### 13.3. Query Builders Do Not Protect Against Broken Authorization Logic

A query builder can parameterize every value yet still emit a query missing a tenant predicate or exposing sensitive columns. The compiler must combine schema, authorization context, and mandatory server-side policies.

### 13.4. Separating Compile-Time Structure and Runtime Values

Compile-time structure comprises validated tables, columns, operators, join graphs, and ordering modes. Runtime values comprise IDs, dates, search strings, and page sizes.

Keeping these two groups distinct makes query review, plan caching, and auditing much easier.

## 14. Common Dynamic Query Cases

| Case | Handling |
|---|---|
| Equality/range values | Bind parameter |
| INSERT/UPDATE values | Bind parameter |
| LIMIT/OFFSET | Bind if dialect/driver supports it; check range |
| ORDER BY column name | Allowlist map to fixed identifier |
| ASC/DESC | Enum allowlist |
| Table/schema name | Catalog or trusted mapping; dialect-specific quoting |
| IN list | Generate placeholders for element count and bind each value |
| LIKE pattern | Bind value and escape wildcards if literal semantics are needed |
| Operator/function | Enum/registry allowlist |
| Raw SQL fragment | Avoid; use only reviewed trusted code with a clear contract |

### 14.1. LIMIT and OFFSET

Some databases/drivers allow binding `LIMIT`/`OFFSET` as values; some dialects or syntactic positions differ. Verify support for your target and validate page sizes within reasonable bounds.

Even when bound, an excessively large page size can cause denial of service or expensive queries.

### 14.2. Optional Filters

When multiple optional filters exist, queries can be built from fixed code-generated fragments with each value bound. Never take an entire `WHERE` snippet from the client.

Another option is a fixed query with optional predicates, though this can affect execution plans and index usage. Choose based on semantics, performance, and maintainability.

### 14.3. Multi-Sort

If multi-column sorting is supported, map each selection to a known enum/identifier. Limit the number of sort keys and check for duplicates/conflicting options. Binding direction as a value normally does not work because `ASC`/`DESC` are syntax.

## 15. Validation, Authorization, and Least Privilege

Parameterization is a defense at the query-construction layer. A secure application requires multiple layers:

### 15.1. Domain Validation

Validate that:

- IDs match expected formats.
- Page sizes fall within limits.
- Enums belong to valid value sets.
- Date ranges are not overly wide if bounded by business rules.
- ID lists do not exceed maximum size.
- Search strings have reasonable length.
- Sort keys belong to the allowlist.

Validation protects semantics and resources. It does not replace bind parameters.

### 15.2. Server-Side Authorization

Access rights must rely on authenticated identity and authoritative policies. Never trust client-supplied `tenantId`, `userId`, `role`, or `ownerId` when the server can derive them from an authenticated session/token.

For multi-tenant queries, enforce tenant boundaries consistently and consider row-level security if supported by the database.

### 15.3. Least Privilege for Database Accounts

Application accounts should hold only necessary permissions:

- Read-only services do not need `INSERT`/`UPDATE`/`DELETE`.
- Business services write only to assigned tables.
- Do not use superuser or schema-owner accounts for routine requests.
- Restrict permissions to create functions, extensions, schemas, or roles.
- Separate migration credentials from runtime credentials.
- Use credential rotation and secret management.

If a query is ever exploited, least privilege limits the blast radius.

### 15.4. Separating Read and Write Privileges Where Appropriate

A reporting service can use a read-only role. A data-updating job can use a separate role with targeted permissions. Separating accounts improves auditing and containment.

### 15.5. Transactions Do Not Fix Authorization Bugs

Transactions guarantee atomicity of executed operations, but if a query omits a tenant predicate, the transaction can still commit unauthorized data changes.

## 16. Safe Error Handling and Logging

Do not return raw database errors to clients. Errors can reveal:

- Table/column names.
- Schemas.
- Query fragments.
- Constraints.
- Database version.
- Sensitive data or values.

Clients should receive stable error codes, such as `INVALID_FILTER` or `REQUEST_NOT_ALLOWED`. The server can log controlled diagnostics.

### 16.1. Do Not Log Full Parameter Values by Default

Log query templates/fingerprints and parameter types or redacted metadata. Do not write passwords, tokens, PII, or financial payloads merely for debugging.

### 16.2. Distinguish Syntax Errors from Business Errors

A syntax error from a server-generated query indicates an application bug. A constraint violation may indicate a business conflict. A permission error may indicate a policy mismatch. Do not lump all errors into "query failed" and retry endlessly.

### 16.3. Do Not Turn Query Errors into Oracles

Overly detailed error messages can help users infer database structure. Keep public messages minimal; keep internal details in protected logs.

## 17. Testing SQL Injection Prevention

Testing must verify both that input cannot alter query structure and that the application preserves intended semantics.

### 17.1. Unit Tests for Query Builders

Check that:

- SQL templates contain no runtime values.
- Parameter lists match expected order and types.
- Sort keys come solely from the allowlist.
- Directions are strictly `ASC`/`DESC`.
- Dynamic identifiers resolve from the catalog.
- Empty `IN` lists have defined semantics.
- Page sizes and filter ranges are bounded.

### 17.2. Integration Tests with a Real or Compatible Database

Use inputs containing quotes, hyphens, Unicode, comment-like text, and SQL-like strings. Verify they are stored/queried as literal data and do not alter query structure.

Do not merely assert the query throws no exception; inspect the returned results and affected row counts.

### 17.3. Testing Dynamic Identifiers

Try sort keys or table names absent from the allowlist. The application must reject them or use a documented default. Verbatim input must never be concatenated into SQL.

### 17.4. Testing Second-Order Injection

Store a value containing special characters through normal data entry, then trigger a job/report that reuses that value. Verify the subsequent usage still binds the value or resolves against an allowlist.

### 17.5. Independent Authorization Tests

Have a user in tenant A request a record belonging to tenant B. Even though the query uses parameter binding, authorization must reject it. This tests a distinct concern from SQL injection.

### 17.6. Database Permission Tests

Verify the runtime role cannot execute DDL, read sensitive tables, or write out-of-scope tables. Do not review only the migration role; verify the actual credentials used by the service.

### 17.7. Static Analysis and Code Review

Look for risky patterns:

- Concatenating input into SQL strings.
- `String.format` or text block interpolation constructing SQL.
- `Statement.execute` with dynamic queries.
- Raw query APIs.
- Dynamic `ORDER BY`/table/column clauses.
- Stored procedures building SQL via concatenation.
- Custom hand-rolled escape helpers.

Static scans can yield false positives/negatives. Review data flows from input sources to query sinks.

## 18. Common Misconceptions

### 18.1. “Using PreparedStatement Makes Everything Safe”

If input was concatenated into the SQL string before creating the `PreparedStatement`, the query remains unsafe. `PreparedStatement` requires placeholders and separate value binding.

### 18.2. “Just Stripping Single Quotes Is Enough”

SQL dialects, encodings, contexts, and syntax vary. Manual escaping is highly error-prone. Use parameter binding.

### 18.3. “Column Names Can Also Be Bound with ?”

Standard placeholders represent values, not identifiers or keywords. Use allowlist mappings.

### 18.4. “ORMs Automatically Protect All Queries”

ORMs can offer raw SQL escape hatches. Check how APIs accept parameters and how dynamic fragments are built.

### 18.5. “Validated Input Can Be Concatenated into SQL”

Business validation does not turn input into trusted SQL code. Always bind values.

### 18.6. “Stored Procedures Are Immune to SQL Injection”

Dynamic SQL inside a procedure is still vulnerable if input is concatenated into the query source.

### 18.7. “Data in the Database Is Trusted”

Second-order injection shows that stored data can still become an untrusted input source in a different query.

### 18.8. “Parameterization Replaces Authorization”

Bind parameters keep query structure safe; authorization determines which resources a caller may access. Both are needed.

## 19. Process for Building Safe Queries

1. **Define query intent.** List required tables, columns, joins, filters, sorts, and outputs.
2. **Separate structure and values.** Identifiers/operators/ordering are structure; IDs, strings, dates, and numbers are values.
3. **Write a fixed template.** Use placeholders for all runtime values.
4. **Bind by type.** Choose setter APIs matching the SQL types.
5. **Allowlist dynamic structural parts.** Map enums/domain choices to fixed identifiers or fragments.
6. **Resolve identifiers via schema/catalog.** Verify existence and access rights.
7. **Validate semantics and resources.** Ranges, page sizes, list sizes, date windows.
8. **Enforce authorization.** Derive tenant/user scope from server-side identity.
9. **Apply least privilege.** Runtime DB roles hold only minimum permissions.
10. **Manage transactions.** Ensure business atomicity without confusing transactions with authorization.
11. **Handle errors and logs safely.** Redact values and return stable error codes.
12. **Test injection and access logic.** Unit, integration, second-order, and authorization tests.
13. **Review raw SQL boundaries.** Audit every escape hatch across ORMs, DSLs, and stored procedures.
14. **Monitor query behavior.** Use fingerprints, plans, and metrics without exposing sensitive data.

## 20. Review Checklist

- [ ] Runtime values are never concatenated directly into SQL source.
- [ ] All values use placeholders and bind APIs.
- [ ] Parameters are bound in the exact order and type.
- [ ] No `PreparedStatement` is built from an input-interpolated string.
- [ ] Dynamic tables/columns/sorts/directions come from an allowlist.
- [ ] Identifier quoting follows the target dialect when needed.
- [ ] `IN` lists bind each value or use a typed collection mechanism.
- [ ] Empty lists and large lists have explicit semantics and limits.
- [ ] `LIKE` wildcards are handled with proper semantics.
- [ ] Stored procedures do not concatenate input into dynamic SQL.
- [ ] Second-order inputs are still treated as data.
- [ ] DSLs/query builders keep AST structure and parameters separate.
- [ ] Authorization and tenant scope are enforced server-side.
- [ ] Runtime DB accounts follow least privilege.
- [ ] Error responses do not leak queries, schemas, or secrets.
- [ ] Logs have proper redaction and retention.
- [ ] Unit, integration, authorization, and second-order tests exist.
- [ ] Raw SQL escape hatches are reviewed and restricted.

## 21. Key Principles to Remember

SQL injection occurs when data enters query structure as syntax. Parameter binding keeps query structure fixed and passes values separately through the driver. This is the primary defense for all runtime values, whether they originate from a browser, message, file, database, or internal service.

Placeholders do not replace identifiers or keywords. For `ORDER BY`, tables/schemas, operators, and dynamic fragments, use allowlists, authoritative metadata, and dialect-appropriate quoting when needed. ORMs, query builders, DSL compilers, and stored procedures must all maintain the structure/data boundary at every layer.

**Parameterization protects query structure; authorization protects data scope; least privilege limits damage if a bug occurs.** Combine all three, guard against second-order inputs, test dynamic queries, and log safely to build reliable data access paths.
