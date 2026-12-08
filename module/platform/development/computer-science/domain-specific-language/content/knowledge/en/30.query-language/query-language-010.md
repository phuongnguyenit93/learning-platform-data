# Injection Safety

A Query DSL (Query Domain-Specific Language) lets applications describe data to read or modify using a structured language. A query can contain table names, fields, comparisons, conditions, joins, sorting, pagination, and user-supplied values. If an application concatenates raw input directly into a query string, that input can be interpreted as syntax. An attacker can then alter query meaning, read unauthorized data, or execute unintended operations. This vulnerability is called **injection**.

Injection safety starts from a single principle: **query syntax and query data must remain separated**. A well-designed Query DSL keeps query structure in an AST or typed query model, passing dynamic values via parameter binding. The backend generates the target statement and sends parameters separately to the database or query engine. This prevents data from being parsed as part of the grammar.

Example query looking up a user by email:

~~~sql
SELECT id, display_name
FROM users
WHERE email = ?
~~~

The email value is passed via a separate parameter. Even if a user supplies a string containing quotes or SQL keywords, the database treats it strictly as the email value rather than part of the SQL statement.

In a Query DSL, security spans API design, parsers, semantic models, code generators, parameter binding, data access permissions, testing, and operations. Escaping a few characters or relying blindly on an ORM does not guarantee safety.

## 1. What Is Injection?

**Injection** occurs when untrusted input is interpolated into a language with a grammar and subsequently interpreted by a parser or engine as executable syntax. Attackers exploit blurred boundaries between data and syntax to alter the program the developer intended to run.

Unsafe example:

~~~javascript
const sql =
  "SELECT * FROM users WHERE email = '" + email + "'";
~~~

If `email` is user-supplied and contains syntax capable of closing the string literal and appending new clauses, the resulting SQL diverges from the original intent.

The issue is not merely that strings contain special characters; the issue is using data to construct query grammar. A string can be completely valid as data while carrying special syntactic meaning when placed in grammar position.

### 1.1. Consequences of SQL Injection

Suppose a developer meant to look up a single email. When input is spliced directly, attackers can supply payloads altering the `WHERE` expression or the rest of the statement. Depending on string construction, database engine, and connection privileges, consequences include:

- Bypassing authentication checks.
- Reading other users' records.
- Modifying or deleting data.
- Reading data from other tables.
- Invoking unintended database functions.
- Exposing schema structure or internal details via error messages.

### 1.2. Injection Goes Beyond SQL

Any query language or structured representation with a grammar carries similar risks when data enters syntactic positions:

| Type | Target example | Risk |
|---|---|---|
| SQL injection | SQL database | Altering conditions or statements |
| NoSQL injection | Document query | Injecting query operators or expressions |
| GraphQL injection | GraphQL document | Altering query or selection structure |
| LDAP injection | LDAP filter | Broadening search scope |
| XPath injection | XPath expression | Altering XML query conditions |
| Search query injection | Search engine syntax | Altering fields, operators, or search scope |

Each language has its own escaping and parameterization rules. Mitigations must rely on the target engine's grammar and official APIs.

## 2. Why Must Query DSLs Care About Injection?

Query DSLs are often introduced as a safer abstraction than concatenating SQL strings. That holds true only when the DSL preserves query structure and passes dynamic data safely.

A deceptively convenient API:

~~~javascript
query("users")
  .where("email = '" + email + "'");
~~~

Still concatenates strings and remains vulnerable to injection. Wrapping a statement inside a function named `query` does not make raw strings safe.

Conversely, a structured API:

~~~javascript
query(users)
  .where(eq(users.email, value(email)));
~~~

builds an AST:

~~~text
Select
  From: users
  Where:
    Equal
      Column: users.email
      Parameter: p1
~~~

The backend emits SQL with placeholders and passes `email` in a separate parameter list. Query structure cannot be altered by the contents of `email`.

Query DSLs must guard against injection because:

- Queries routinely receive inputs from forms, APIs, files, or external messages.
- Queries are often assembled dynamically for filtering, sorting, and pagination.
- Some DSL APIs expose raw queries or raw expressions.
- DSLs may target multiple backends with differing parameter-binding mechanisms.
- Queries often run under broader database privileges than end users hold.
- Faulty queries can leak data or compromise system integrity.

## 3. Core Principle: Separate Syntax from Data

A query can be viewed as two distinct parts:

1. **Structure:** tables, columns, joins, operators, conditions, and execution order.
2. **Values:** emails, names, dates, quantities, statuses, or user-supplied data.

Dynamic values should travel as parameters. Query structure must be built from ASTs, typed query builders, schemas, or controlled selections.

~~~mermaid
flowchart TD
    A[Untrusted input] --> B[Validate and normalize value]
    B --> C[Typed parameter]
    D[Trusted query structure] --> E[Query AST]
    C --> E
    E --> F[Target query and placeholders]
    F --> G[Database driver]
    C --> H[Separate parameter values]
    H --> G
    G --> I[Query result]
~~~

### 3.1. Parameterization

Parameterization transmits values separately from the query statement. Example:

~~~java
String sql = "SELECT id FROM users WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
ResultSet result = statement.executeQuery();
~~~

Placeholders stand in for values. The driver sends `email` as a typed parameter over the database protocol.

Different databases and drivers use `?`, positional tokens, or named parameters. Always use the driver's native binding API rather than string-replacing placeholders yourself.

### 3.2. Prepared Statements

Prepared statements let databases receive statements and parameter values separately. The database or driver prepares the statement and executes it across varying inputs.

The core security benefit is that parameter values are never re-parsed as SQL grammar. Prepared statements can also enable execution plan reuse, though performance depends on the database and workload.

### 3.3. Parameters Are Not Identifiers

Parameters represent values such as strings, numbers, dates, or Booleans. They do not substitute table names, column names, keywords, or sort directions.

For instance, the following typically sorts by a constant value expression:

~~~sql
SELECT * FROM users ORDER BY ?
~~~

It does not replace the placeholder with a column name. Parameter binding cannot select arbitrary identifiers in SQL grammar.

Dynamic table names, column names, and operators must be selected from allowed sets, built via typed ASTs, or validated against allowlists.

## 4. Safe Query DSLs Represent Queries as ASTs

An AST (Abstract Syntax Tree) models query structure as typed nodes. Rather than storing a single SQL string, the DSL keeps distinct nodes such as `Select`, `Table`, `Column`, `Equal`, `And`, `OrderBy`, and `Parameter`.

Example query:

~~~text
select users.id, users.email
from users
where users.status == parameter("status")
  and users.createdAt >= parameter("since")
~~~

Conceptual AST:

~~~text
Select
  Projection
    Column(users.id)
    Column(users.email)
  From
    Table(users)
  Where
    And
      Equal
        Column(users.status)
        Parameter(status, String)
      GreaterThanOrEqual
        Column(users.createdAt)
        Parameter(since, Timestamp)
~~~

The code generator accepts only nodes permitted by the DSL. Users cannot inject semicolons or keywords through parameter values.

### 4.1. Dedicated Nodes per Concept

The AST can define:

- Query nodes: `Select`, `Insert`, `Update`, `Delete`.
- Relation nodes: `Table`, `Join`, `Subquery`.
- Expression nodes: `Column`, `Literal`, `Parameter`, `FunctionCall`.
- Predicate nodes: `Equal`, `LessThan`, `And`, `Or`, `Not`, `IsNull`.
- Ordering nodes: `OrderBy`, `Ascending`, `Descending`.
- Pagination nodes: `Limit`, `Offset`, or `Cursor`.

Never use a generic `RawString` node for arbitrary structures. If any slot accepts arbitrary strings, the AST no longer protects the grammar.

### 4.2. Typed Nodes

Nodes can carry type metadata:

~~~text
Parameter(name = "age", type = Integer)
Column(name = "age", type = Integer)
GreaterThan(left = Column(age), right = Parameter(age))
~~~

The type checker validates operand compatibility before generating queries. Types catch data errors early and guide accurate parameter binding.

### 4.3. Never Serialize and Re-Parse to Parameterize

A poor design concatenates values into a query string and then tries to escape or parse the string to extract parameters. That approach is brittle due to complex grammars and context-dependent escaping.

Keep query structure in the AST from construction all the way through backend query and parameter-list emission.

## 5. Typed Query Builders

A typed query builder is an API whose methods return types reflecting the query's current structure, permitting only schema-valid operations.

Illustrative TypeScript example:

~~~typescript
const result = db
  .select({
    id: users.id,
    email: users.email
  })
  .from(users)
  .where(eq(users.status, param(status)))
  .limit(50);
~~~

The API guarantees:

- `users.status` is a known column.
- `eq` accepts two type-compatible expressions.
- `param(status)` is bound separately.
- `limit` accepts an integer in a valid range.
- The builder rejects arbitrary SQL strings in normal condition slots.

### 5.1. Type-Safe Does Not Automatically Mean Injection-Safe

A typed library may still expose a `raw` helper. That helper is safe only if its contract actually parameterizes values; if it concatenates strings, the type system offers zero injection protection.

Type safety checks type relationships. Injection safety ensures dynamic data never becomes syntax. Both properties are related yet distinct.

### 5.2. Schema-Generated APIs

A DSL can generate query builders directly from database schemas:

~~~text
users.id: Integer
users.email: String
users.status: UserStatus
~~~

Generated APIs expose only valid columns and operators, eliminating typos, type mismatches, and queries targeting non-existent fields.

### 5.3. Runtime Validation Remains Necessary

TypeScript or Java types protect only within statically checked code. Payloads arriving from HTTP requests, JSON, or message queues still need runtime validation. Clients can submit unexpected types regardless of compile-time checks.

## 6. SQL Injection Example and Parameterization

Suppose an application looks up a user by email.

### 6.1. Unsafe String Concatenation

~~~javascript
const sql =
  "SELECT id, email FROM users WHERE email = '" + email + "'";

db.query(sql);
~~~

Input is spliced into the SQL string. If it contains SQL-significant syntax, statement structure can change.

### 6.2. Using Parameter Binding

~~~javascript
const sql =
  "SELECT id, email FROM users WHERE email = ?";

db.query(sql, [email]);
~~~

Here the statement and value are sent separately; `email` is treated strictly as data.

### 6.3. Using a Query DSL

~~~typescript
const query = select(users.id, users.email)
  .from(users)
  .where(eq(users.email, param(email)));

const result = await query.execute(db);
~~~

The DSL preserves structure via `Select`, `From`, `Where`, `Equal`, and `Parameter` nodes. The backend emits placeholders matching the target database.

### 6.4. Multiple Dynamic Conditions

A search form may supply email, status, and creation date. Instead of concatenating clauses, assemble predicate nodes:

~~~typescript
const predicates = [];

if (filters.email !== undefined) {
  predicates.push(eq(users.email, param(filters.email)));
}

if (filters.status !== undefined) {
  predicates.push(eq(users.status, param(filters.status)));
}

if (filters.createdAfter !== undefined) {
  predicates.push(
    gte(users.createdAt, param(filters.createdAfter))
  );
}

const query = select(users.id, users.email)
  .from(users)
  .where(and(...predicates));
~~~

Each value stays inside a `Parameter` node; operators and columns originate from trusted APIs and schemas.

## 7. Dynamic Identifiers: Table and Column Names

Applications sometimes let users pick fields to sort or filter by. Because identifiers cannot be bound like normal values, strict controls are required.

Example sort request:

~~~json
{
  "sortBy": "createdAt",
  "direction": "desc"
}
~~~

Never splice `sortBy` directly into SQL. Instead, map input to predefined column symbols:

~~~typescript
const sortableColumns = {
  createdAt: users.createdAt,
  email: users.email,
  displayName: users.displayName
};

const column = sortableColumns[input.sortBy];

if (!column) {
  throw new Error("Unsupported sort field");
}

const direction =
  input.direction === "desc" ? desc : asc;

const query = select(users.id, users.email)
  .from(users)
  .orderBy(direction(column));
~~~

Here, input merely picks an item from an allowlist; it never becomes an arbitrary identifier.

### 7.1. Allowlists

An allowlist is a predefined set of valid choices. For dynamic identifiers, allowlists should map to resolved schema objects or symbols rather than raw unchecked strings.

| Client input | Allowed mapping |
|---|---|
| createdAt | users.createdAt |
| email | users.email |
| displayName | users.displayName |
| passwordHash | Rejected |
| any other string | Rejected |

### 7.2. Avoid Blocklists

Blocklists attempt to strip known dangerous keywords or characters. They easily miss alternative syntax, comments, encodings, or dialect-specific forms. Allowlists explicitly define permitted options and are far easier to verify.

### 7.3. Identifier Quoting

Databases support quoting identifiers, yet quoting only ensures a name parses as an identifier. It does not determine whether the user has permission to select that identifier. Allowlists and authorization remain essential.

### 7.4. Dynamic Schemas and Tables

If tenants or modules use separate database schemas, look up schema names from a trusted session/tenant mapping. Never use client-supplied schema strings directly.

## 8. Dynamic Operators and Condition Structures

Operators are also part of grammar, not just identifiers. When an API lets clients specify operators:

~~~json
{
  "field": "age",
  "operator": "gte",
  "value": 18
}
~~~

map operators from an explicit allowlist:

~~~typescript
const operatorBuilders = {
  eq: (column, value) => eq(column, value),
  ne: (column, value) => ne(column, value),
  gt: (column, value) => gt(column, value),
  gte: (column, value) => gte(column, value),
  lt: (column, value) => lt(column, value),
  lte: (column, value) => lte(column, value)
};
~~~

Never interpolate operator strings into query text. Also validate that the operator is compatible with the column's type—for example, greater-than applies to numbers or dates, not necessarily every domain type.

### 8.1. Boolean Expressions

Build `And`, `Or`, and `Not` nodes from validated sub-expressions. Normal APIs must never accept raw `WHERE` text fragments from clients.

### 8.2. Grouping Conditions

The AST should retain explicit grouping structure:

~~~text
And(
    Equal(status, Parameter(p1)),
    Or(
        GreaterThan(age, Parameter(p2)),
        IsNull(lastLogin)
    )
)
~~~

The code generator adds parentheses and emits placeholders in the exact corresponding order. Never build compound conditions by concatenating raw SQL snippets without AST metadata.

## 9. IN Clauses, Lists, and Collection Parameters

Queries frequently filter against lists of values:

~~~sql
SELECT id
FROM products
WHERE category_id IN (?, ?, ?)
~~~

Each element must bind as a parameter. Never join elements into a comma-delimited string literal.

### 9.1. Collection Binding

Some drivers bind arrays or collections natively; others require emitting one placeholder per element. The Query DSL backend must know its driver's capability.

### 9.2. Empty Lists

When a list is empty, the DSL must specify clear semantics:

- Condition evaluates to false.
- Skip the condition if it is an optional filter.
- Reject as an input error.

Never emit invalid SQL or unintentionally drop a mandatory filter.

### 9.3. Size Limits

Huge lists can exceed database parameter limits or create costly queries. Cap element counts or use appropriate mechanisms such as temporary tables, table-valued parameters, or array parameters depending on the backend.

## 10. LIKE and Wildcard Injection

Parameter binding prevents data from becoming SQL syntax, yet does not stop users from controlling `LIKE` pattern wildcards.

Example:

~~~sql
SELECT id
FROM users
WHERE display_name LIKE ?
~~~

If an application binds `%`, the query can match every name. This is not SQL syntax injection; it is user control over pattern semantics.

When business logic requires literal substring matching, escape wildcards per database rules and declare an escape character:

~~~sql
WHERE display_name LIKE ? ESCAPE '\\'
~~~

Pattern inputs must be escaped so `%`, `_`, and the escape character act as literals. Exact syntax depends on the SQL dialect.

Distinguish two goals:

- Injection safety: data never alters query grammar.
- Input semantics: data only constructs patterns allowed by business rules.

Parameterization solves the first goal; validation and semantic pattern escaping solve the second.

## 11. LIMIT, OFFSET, and Pagination

`LIMIT` and `OFFSET` take numeric values. Many databases allow binding them as parameters, while the Query DSL must validate types and ranges.

Example:

~~~typescript
const pageSize = Math.min(
  Math.max(Number(input.pageSize) || 20, 1),
  100
);

const offset = Math.max(Number(input.offset) || 0, 0);

const query = select(users.id, users.email)
  .from(users)
  .limit(param(pageSize))
  .offset(param(offset));
~~~

Range checks prevent negative page sizes, excessive limits, and invalid offsets, curbing resource exhaustion.

### 11.1. Cursor Pagination

Cursor pagination typically uses the last key value from the prior page:

~~~text
where users.id > parameter("cursor")
order by users.id ascending
limit parameter("pageSize")
~~~

Cursors must be validated and preferably signed or encrypted to prevent clients from altering structure or widening scope. Even when encrypted, bind decoded cursor values as parameters.

### 11.2. Never Let Pagination Bypass Authorization

Every page must enforce tenant and authorization predicates. Never protect only page one while trusting unrestricted cursors for later pages.

## 12. NoSQL Operator Injection

NoSQL does not eliminate injection. Document databases often accept query objects containing operator keys. Forwarding unvalidated client objects straight to the database lets clients inject unexpected operators.

Suppose an API expects:

~~~json
{
  "email": "person@example.com"
}
~~~

Instead, a client sends an object in place of a string:

~~~json
{
  "email": {
    "$ne": null
  }
}
~~~

If the backend embeds this object directly in the filter document, the check turns into an operator comparison instead of string equality.

### 12.1. Build Query Objects from Schemas

Never pass raw request bodies as database filters. Pick allowed fields and operators explicitly:

~~~typescript
const filter = {
  email: {
    $eq: validateEmail(input.email)
  }
};

collection.find(filter);
~~~

Here the backend constructs the operator and passes only the validated email string.

### 12.2. Reject Objects Where Scalars Are Expected

If `email` must be a string, reject objects, arrays, and non-strings. Validation must verify runtime structure and types.

### 12.3. Never Accept Arbitrary Query Operators

An advanced search API might permit operators like `eq`, `contains`, or `in`. Map each operator via enums and controlled builders—never forward client query objects wholesale.

### 12.4. Aggregation Pipelines

Aggregation pipelines consist of multiple stages and operators. Letting clients supply arbitrary stages can expose restricted collections or expressions. Define a schema-checked sub-DSL with allowlisted stages, or expose only specific business operations.

## 13. GraphQL and Structured Query Languages

A GraphQL query is also a grammar-governed document. Building GraphQL documents via string concatenation risks altering query structure.

### 13.1. Use Variables

GraphQL provides variables to separate values from query documents:

~~~graphql
query UserByEmail($email: String!) {
  userByEmail(email: $email) {
    id
    displayName
  }
}
~~~

The email value passes through the variables object rather than being spliced into the query document.

### 13.2. Enforce Permissions in Resolvers

Parameterization does not replace authorization. Resolvers must confirm callers are permitted to read requested users or fields.

### 13.3. Complexity Limits

Even syntactically valid GraphQL queries can overwhelm servers via deep nesting, aliases, or huge pagination. Cap depth, cost, node count, and execution time.

## 14. Raw Queries and Escape Hatches

A Query DSL may expose raw SQL or raw expressions for specialized database features. This is a high-risk area where callers can slip back into string concatenation.

Dangerous API example:

~~~typescript
db.raw("SELECT * FROM users WHERE email = '" + email + "'");
~~~

A safer raw API requires parameterized templates or explicit parameter lists:

~~~typescript
db.raw(
  "SELECT * FROM users WHERE email = ?",
  [email]
);
~~~

An API's name never guarantees safety; read and verify the library's contract.

### 14.1. Restricting Raw API Privileges

Practices include:

- Isolating raw queries in dedicated modules.
- Requiring code review or annotations.
- Keeping raw APIs hidden from ordinary business logic.
- Auditing every raw query call site.
- Using static analysis to flag raw usage.
- Prohibiting raw queries via project policies where feasible.

### 14.2. Raw Fragments Should Be Typed

When raw expressions are necessary, distinguish:

- `RawIdentifier` validated and quoted.
- `RawExpression` constructed from trusted ASTs.
- `BoundParameter` holding data.
- `UnsafeRawText` restricted to privileged APIs.

Never use plain `String` interchangeably for identifiers, expressions, and values.

### 14.3. Never Trust Escaping Performed Elsewhere

HTML-escaped strings are not SQL-safe; URL-encoded strings are not SQL-safe. Escaping is context-specific and is never a permanent property of a string.

## 15. Escaping Does Not Replace Parameterization

Escaping attempts to turn special characters into literal forms in a target grammar. However, escaping has severe limitations:

- Rules vary across databases and SQL dialects.
- Contexts differ: string literals, identifiers, `LIKE` patterns, JSON paths.
- Character encodings and collations affect interpretation.
- Encoding once does not protect strings crossing into another context.
- It is easy to miss edge cases or double-escape.

Parameter binding is the preferred mechanism for values. Use escaping only when an API or grammar requires a construct parameters cannot represent, and rely strictly on backend-supplied escaping functions.

### 15.1. Context-Specific Escaping

There is no universal escape function safe across all contexts:

- SQL string literals.
- SQL identifiers.
- `LIKE` patterns.
- JSON strings.
- XPath literals.
- Search query syntax.

Each context has its own grammar.

### 15.2. Double Encoding and Normalization

If data is encoded multiple times or normalized at different stages, validators may check one form while the engine receives another. Canonicalize representations before validation and rely on driver binding for transport.

### 15.3. Never Roll Your Own SQL Escaping

Never write custom routines to escape quotes or comment markers. Use driver parameter binding and official database identifier-quoting APIs whenever dynamic identifiers are genuinely unavoidable.

## 16. Stored Procedures and Dynamic SQL

Stored procedures centralize logic inside the database, yet they are not automatically injection-safe.

Conceptually safe procedure:

~~~sql
CREATE PROCEDURE find_user(IN requested_email VARCHAR(255))
BEGIN
    SELECT id, email
    FROM users
    WHERE email = requested_email;
END;
~~~

Here the procedure uses the parameter strictly as a value.

If a stored procedure concatenates `requested_email` into a dynamic SQL string and executes it, injection remains possible. Moving code into the database never replaces parameterization.

### 16.1. Dynamic Tables or Columns

If a procedure selects tables from input, validate identifiers against an allowlist and use proper identifier-quoting APIs. Never concatenate unvalidated identifiers into dynamic SQL.

### 16.2. Procedure Privileges

Procedures running with definer rights may carry higher privileges than callers. Audit execution rights, data scopes, and internal authorization checks.

## 17. Second-Order Injection

Second-order injection happens when input is stored safely first, then later retrieved and interpolated unsafely into another query.

Example:

1. A user submits a string into a search configuration field.
2. The application stores the string safely in the database.
3. An admin job later reads that stored string and concatenates it into SQL.
4. The previously stored content executes as syntax in the second query.

Storing data in a database does not make it trustworthy. Whenever data enters a new query context, bind it as a parameter or validate it for its role.

### 17.1. Taint Tracking

A compiler or Query DSL can tag values from untrusted sources as tainted. Checkers warn if tainted data enters structural positions, while `Parameter` nodes accept it for binding.

Taint tracking aids static analysis but requires understanding data flows and sanitizers; it never replaces safe API design.

## 18. Authorization and Tenant Isolation

Preventing injection protects query structure alone. An injection-free query can still read data the caller is forbidden to see.

Example:

~~~typescript
const query = select(orders.id, orders.total)
  .from(orders)
  .where(eq(orders.id, param(requestedOrderId)));
~~~

This query has no injection flaw, yet without checking order ownership, a user can read another tenant's order.

### 18.1. Authorization Predicates

Enforce tenant filters from a trusted context:

~~~typescript
const query = select(orders.id, orders.total)
  .from(orders)
  .where(and(
    eq(orders.id, param(requestedOrderId)),
    eq(orders.tenantId, param(authenticatedTenant.id))
  ));
~~~

The tenant ID must come from verified authentication/session context, never from client-supplied payload fields.

### 18.2. Centralized Query Policies

If developers must remember to add tenant filters everywhere manually, a new query will eventually forget one. Provide scoped repositories or centralized policy layers that inject mandatory predicates automatically.

### 18.3. Row-Level Security

Database row-level security adds defense in depth. Configure session contexts securely and test actual permissions—never assume RLS is active simply because migration scripts mention policies.

### 18.4. Do Not Confuse Filtering with Authorization

User-chosen filters narrow search results. Authorization enforces access boundaries. Never treat client-supplied filters as security rules.

## 19. Least Privilege for Query Execution

If a query is ever exploited or hits a bug, database account privileges bound the blast radius.

Key principles:

- Use dedicated accounts per application or service.
- Grant permissions only on required schemas and tables.
- Never run normal requests under admin or superuser accounts.
- Separate read and write accounts where suitable.
- Restrict DDL and administrative privileges.
- Review procedure execution rights.
- Rotate credentials and manage them via secret managers.

A Query DSL can declare operation capabilities so the compiler or runtime knows whether queries may perform `SELECT`, `INSERT`, `UPDATE`, or `DELETE`. Database privileges remain the final enforcement layer.

## 20. Controlling Query Complexity and Resources

Even an injection-free query can cause denial of service if it consumes excessive resources.

Risk sources include:

- Missing pagination or huge limits.
- Unindexed filters over large tables.
- Unnecessary multi-way joins.
- Expensive regex or full-text patterns.
- Deeply nested subqueries.
- Overly complex GraphQL selections.
- Huge `IN` lists.
- Allowing clients to sort by expensive expressions.

### 20.1. Query Budgets

The DSL or runtime can enforce limits on:

- Maximum rows.
- Maximum page size.
- Maximum join count.
- Maximum AST depth.
- Maximum predicate count.
- Query timeouts.
- Database statement timeouts.
- Maximum queries per request.

### 20.2. Cost Analysis

A Query DSL can estimate costs from ASTs and schema metadata. These remain estimates; the database's query planner holds actual statistics and execution plans.

### 20.3. Timeouts and Cancellation

Runtimes must enforce driver or database timeouts where supported. Cancelling an HTTP request does not automatically abort an active database query; propagate cancellation and clean up connections properly.

## 21. Error Handling and Logging

Database errors can expose SQL text, table names, columns, constraints, or internal details. Never return raw database errors to end users.

### 21.1. User-Facing Messages

Return generic messages with structured error codes:

~~~json
{
  "error": {
    "code": "QUERY_INVALID_FILTER",
    "message": "The requested filter is not supported."
  }
}
~~~

### 21.2. Internal Logs

Internal logs may record query templates, parameter types, correlation IDs, and database error codes. Avoid logging raw secrets, passwords, tokens, or unnecessary personal data.

### 21.3. Parameter Redaction

Even with safe query templates, parameter values can be sensitive. Log safely:

~~~text
Query: SELECT id FROM users WHERE email = ?
Parameters: [String(<redacted>)]
~~~

Or log only types, lengths, and hashes designed for diagnostics. Never use unsalted hashes on small-domain data if reverse lookup is feasible.

### 21.4. Error Details Are Not Proof of Injection

Database syntax errors can stem from internal bugs as well as invalid inputs. Never expose stack traces, raw queries, or schema internals in public responses.

## 22. Testing Query DSLs for Injection

Tests must prove that input values cannot alter query structure and that dynamic structural choices remain tightly constrained.

### 22.1. Parameterization Unit Tests

For a query builder, verify:

- SQL template contains placeholders.
- Parameter values are stored separately.
- Input values never appear inside query text.
- Parameter order and types match.

Expected behavior:

~~~text
Input value: a string containing quote characters
Query text: SELECT id FROM users WHERE email = ?
Parameters: [the original input value]
~~~

### 22.2. Special Character Input Tests

Test inputs containing:

- Single and double quotes.
- Backslashes.
- Semicolons.
- Comment markers.
- Parentheses.
- Unicode and combining characters.
- Empty and very long strings.

Confirm all remain parameter values without altering the AST or query template.

### 22.3. Identifier Allowlist Tests

- Valid names map to exact columns.
- Unknown names are rejected.
- Sensitive columns are never exposed.
- Contracted case sensitivity is enforced.
- No fallback to raw identifiers exists.

### 22.4. NoSQL Structure Tests

Submit objects instead of scalars, nested arrays, and keys prefixed with operator symbols. Verify APIs reject invalid shapes and backends build filters exclusively from controlled schemas.

### 22.5. Integration Tests Against Real Databases

Test against supported database engines to verify driver binding, placeholder syntax, identifier quoting, and transaction behavior. Mocks may miss subtle driver or parser behavior.

### 22.6. Regression Tests

Every discovered injection or bypass should have a reproduction test confirming both security invariants and expected business behavior.

## 23. Property-Based Testing and Fuzzing

Property-based testing generates diverse inputs to verify general invariants.

Example property:

> For any input email string, the AST structure and query template of the user lookup query remain invariant; only the parameter list changes.

A test can:

1. Generate random strings containing Unicode and special characters.
2. Construct the query via the DSL.
3. Serialize to the target query.
4. Assert the query text matches a stable template.
5. Assert the input value sits in the parameter list.
6. Execute against a test database and confirm exact-equality behavior.

Fuzzing parsers and query builders uncovers crashes, delimiter bugs, and invalid AST states. Fuzzing complements—never replaces—careful parameterization and authorization reviews.

## 24. Static Analysis and Taint Analysis

Static analysis traces data paths from untrusted sources to query sinks.

### 24.1. Sources

Sources include:

- HTTP request parameters.
- JSON bodies.
- Message queue payloads.
- File uploads or config files.
- Cookies or headers.
- Previously stored database values.
- Inputs from plugins or extensions.

### 24.2. Sinks

Sinks are places where queries execute or get parsed:

- Database query APIs.
- Raw SQL execution calls.
- NoSQL collection filters.
- GraphQL document parsers.
- Search engine query endpoints.
- Dynamic stored procedure executions.

### 24.3. Safe Flows

Static analyzers can recognize:

- Parameter binding APIs.
- Query AST builders.
- Allowlisted identifier mappings.
- Unsafe raw query functions.
- Context-specific sanitizers.

Never mark a generic `sanitize` helper as universally safe for all sinks. Sanitizers must tie directly to a specific grammar and context.

### 24.4. False Positives and False Negatives

Static analyzers may struggle with queries built across modules or via reflection, or warn on properly validated strings. Combine clear rules, type metadata, testing, and code review.

## 25. Designing Safe Query DSL APIs

Good APIs make the safe path the default path.

### 25.1. Prefer Structured APIs

Example:

~~~typescript
where(eq(users.email, param(email)))
~~~

instead of:

~~~typescript
where("email = '" + email + "'")
~~~

### 25.2. Distinguish Types

Avoid using `String` for everything. Define distinct types:

- `TableRef`.
- `ColumnRef<T>`.
- `Parameter<T>`.
- `Predicate`.
- `OrderExpression`.
- `QueryNode`.
- `TrustedSqlFragment`.

Types enforce which slots accept identifiers, expressions, or parameters.

### 25.3. Keep Raw Queries Out of Standard APIs

Isolate raw queries in separate APIs with clear names and restricted permissions, requiring parameter objects and build-time checks.

### 25.4. Build Queries from Enums or Schemas

When users pick sort or filter fields, map choices from enums/schemas to `ColumnRef`. Never accept arbitrary identifier strings.

### 25.5. Immutable Query Builders

Immutable query builders return new nodes per method call instead of mutating shared state, reducing bugs when multiple requests reuse builders or query templates.

### 25.6. Backend Contracts

Each backend must specify:

- How each data type binds.
- Placeholder syntax.
- Collection parameter strategies.
- Identifier quoting.
- Transaction and cancellation support.
- Error reporting.
- Query and parameter limits.

Never assume an AST serializes identically across every database.

## 26. Compiler and Backend Design for Injection Safety

A Query DSL compiler should preserve data/syntax separation throughout the pipeline.

~~~mermaid
flowchart TD
    A[DSL source or API call] --> B[Parser / typed builder]
    B --> C[Query AST]
    C --> D[Name and type resolution]
    D --> E[Policy validation]
    E --> F[Target backend]
    F --> G[Query template]
    F --> H[Parameter collection]
    G --> I[Driver prepared execution]
    H --> I
    I --> J[Database]
~~~

### 26.1. Parser

The parser must emit separate AST nodes for literals, identifiers, and references without losing provenance when turning tokens into ASTs.

### 26.2. Name Resolution

Table and column names must resolve to schema symbols. Backends emit resolved symbols rather than raw client strings.

### 26.3. Type Checking

Verify expression and parameter types. If a column is `Integer`, reject arbitrary objects even if the runtime could serialize them to JSON.

### 26.4. Policy Validation

Verify allowed tables/columns, allowed operators, query bounds, and context permissions.

### 26.5. Code Generation

Emit query templates and parameter lists separately. Never interpolate placeholders via string concatenation. If a backend lacks support for a construct, fail explicitly rather than falling back to unsafe raw strings.

### 26.6. Driver Execution

Call the driver's official binding API. Never format parameters manually and invoke raw string execution APIs.

## 27. Special Cases to Handle

### 27.1. Per-Tenant Dynamic Tables

When tenants have separate tables or schemas, resolve the tenant from authenticated context and map to a controlled `TableRef`. Never read table names from query parameters.

### 27.2. JSON Paths

Some databases query JSON fields via path expressions. Dynamic JSON paths require dedicated APIs or segment allowlists; parameter binding often cannot stand in for JSON path syntax.

### 27.3. Full-Text Search

Search engines have specialized grammars for phrases, prefixes, field selectors, and Boolean operators. If a product needs simple keyword search, use query object APIs or literal search modes rather than exposing raw search query syntax.

### 27.4. Regex

Regular expressions can carry complex constructs causing ReDoS. Parameter binding protects query grammar, not pattern cost. Bound pattern length, timeouts, and choose safe regex engines.

### 27.5. Database Functions

If the Query DSL permits calling functions, expose only approved functions. Functions can read sensitive data, touch filesystems, or trigger side effects depending on the database and grants.

### 27.6. Multi-Statement Execution

Standard query builders must never execute multiple statements in one raw string. Disable multi-statement mode where unneeded, reserving controlled APIs for migrations or batch scripts.

## 28. Safe Query Handling Flow

A search request can follow these steps:

1. Authenticate caller and resolve tenant from trusted context.
2. Validate request structure against the API schema.
3. Map dynamic fields and operators through allowlists.
4. Normalize data types and verify ranges.
5. Build AST or query builder nodes.
6. Inject mandatory authorization predicates.
7. Apply pagination, timeouts, and query budgets.
8. Type-check and validate the query model.
9. Backend emits template and parameter list.
10. Driver runs prepared statement or bound API call.
11. Validate and bound returned rows.
12. Log redacted metadata and correlation ID.

Diagram:

~~~mermaid
sequenceDiagram
    participant U as Caller
    participant A as Application
    participant Q as Query DSL
    participant D as Database Driver
    participant DB as Database
    U->>A: Search request
    A->>A: Authenticate and validate input
    A->>Q: Typed filters and trusted context
    Q->>Q: Build AST and validate policy
    Q->>D: Query template + parameters
    D->>DB: Prepared execution
    DB-->>D: Rows
    D-->>A: Typed result
    A-->>U: Authorized response
~~~

## 29. Common Design Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Concatenating input into SQL strings | Inputs can alter grammar | Use parameter binding |
| Assuming ORMs are always safe | Raw queries or string conditions still risk injection | Use structured APIs and audit raw escape hatches |
| Binding identifiers as values | Queries fail to pick columns or use unsafe workarounds | Allowlists and typed identifiers |
| Using keyword blocklists | Misses alternative syntax or encodings | Allowlist permitted structures |
| Custom escaping routines | Breaks across dialects or contexts | Use driver binding and official quoting APIs |
| Accepting arbitrary NoSQL filter objects | Clients can inject operators | Build filters from schemas and operator enums |
| Exposing raw queries everywhere | Loses AST and parameterization guarantees | Scope and audit raw APIs |
| Trusting stored data as safe | Second-order injection | Bind data in every query context |
| Forgetting tenant predicates | Cross-tenant reads without injection | Authorization layers and RLS |
| Unbounded query costs | Valid queries exhaust resources | Query budgets, timeouts, and pagination |
| Logging full parameters | Leaks PII or secrets | Redaction and metadata logging |
| Testing solely with mocks | Misses driver/database parsing differences | Integration tests against real engines |
| Generic sanitizers | Wrong escaping per context | Context-specific sanitizers or parameter binding |
| Falling back to raw strings for missing features | Opens holes on secondary backends | Fail unsupported features or add safe AST nodes |

## 30. Checklist for Designing a Safe Query DSL

When designing or integrating a Query DSL, verify:

- Dynamic values always pass through parameter binding.
- The AST separates literals, parameters, identifiers, and expressions.
- Dynamic identifiers resolve from schemas or allowlists.
- Dynamic operators map from fixed enums or builders.
- Standard APIs reject raw query text.
- Raw escape hatches have tight scope and clear contracts.
- NoSQL filters are constructed from schemas rather than forwarding arbitrary objects.
- Queries enforce trusted authorization and tenant context.
- Pagination, list sizes, query depth, and timeouts are bounded.
- Secrets and personal data are redacted from logs.
- Every backend uses driver binding properly.
- Backend errors never leak queries or sensitive schemas.
- Unit, integration, property-based, and regression tests exist.
- Policies monitor raw queries and untrusted data flows.

This checklist aids design reviews. Actual security still requires verification of implementations, driver behavior, database grants, and real-world tests.

## 31. Process for Implementing Injection Safety

A rollout plan can follow these steps:

1. **Inventory untrusted data sources:** requests, messages, files, stored values, and plugins.
2. **Identify query sinks:** SQL, NoSQL, GraphQL, search engines, and query APIs.
3. **Design the query model:** typed AST separating parameters from syntax.
4. **Standardize APIs:** use builders and schema-generated symbols for ordinary queries.
5. **Define identifier policies:** allowlist tables, columns, sort keys, and operators.
6. **Implement backend binding:** call each driver's official API.
7. **Restrict raw queries:** require reviews, audits, and parameter lists.
8. **Add authorization:** tenant scopes, row-level policies, and least privilege.
9. **Enforce resource bounds:** pagination, timeouts, depth, and query budgets.
10. **Design diagnostics/logging:** keep sensitive parameters and internal details out of logs.
11. **Write tests:** special inputs, identifier bypasses, NoSQL operators, second-order flows, and multi-backend runs.
12. **Integrate CI/static analysis:** flag raw queries and tainted flows.
13. **Monitor operations:** track latency, errors, timeouts, and anomalous access.

When migrating legacy systems to a safe Query DSL, prioritize queries taking direct user input, queries using raw strings, and queries running with elevated privileges. Standardize APIs incrementally and preserve regression tests for every fixed vulnerability.

## 32. Synthesis Example: Order Search API

Suppose an API allows filtering orders by status and creation date and sorting by specific fields.

Request:

~~~json
{
  "status": "PAID",
  "createdAfter": "2026-01-01T00:00:00Z",
  "sortBy": "createdAt",
  "direction": "desc",
  "pageSize": 25
}
~~~

### 32.1. Validate Request

- `status` must belong to enum `OrderStatus`.
- `createdAfter` must be a valid timestamp.
- `sortBy` accepts only `id`, `createdAt`, or `total`.
- `direction` accepts only `asc` or `desc`.
- `pageSize` lies between `1` and `100`.

### 32.2. Build Query

~~~typescript
const sortColumns = {
  id: orders.id,
  createdAt: orders.createdAt,
  total: orders.total
};

const sortColumn = sortColumns[input.sortBy];
if (!sortColumn) {
  throw new InvalidSortFieldError();
}

const filters = [
  eq(orders.tenantId, param(auth.tenantId))
];

if (input.status !== undefined) {
  filters.push(
    eq(orders.status, param(parseOrderStatus(input.status)))
  );
}

if (input.createdAfter !== undefined) {
  filters.push(
    gte(orders.createdAt, param(parseTimestamp(input.createdAfter)))
  );
}

const sort =
  input.direction === "desc" ? desc(sortColumn) : asc(sortColumn);

const query = select({
    id: orders.id,
    status: orders.status,
    total: orders.total,
    createdAt: orders.createdAt
  })
  .from(orders)
  .where(and(...filters))
  .orderBy(sort)
  .limit(param(validatePageSize(input.pageSize)));
~~~

This illustrative builder enforces:

- `tenantId` comes from authenticated context.
- `status` and `createdAfter` are parameter values.
- `sortBy` picks columns strictly from an allowlist.
- `direction` picks only `asc` or `desc` builders.
- `pageSize` is range-checked and bound per backend capabilities.

### 32.3. Backend Execution

The backend emits a template:

~~~sql
SELECT id, status, total, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
ORDER BY created_at DESC
LIMIT ?
~~~

Parameters travel separately in matching order. The SQL template contains no request data.

### 32.4. Authorization and Output

The tenant predicate is mandatory and injected from authenticated context. The database account carries minimal privileges. Returned rows are bounded by page size and include only fields permitted to the caller.

## 33. Criteria for a Safe Query DSL

A safe Query DSL maintains a clean boundary between query structure and data. Standard APIs model queries as typed nodes; backends emit placeholders and bind parameters through drivers. Dynamic structural parts such as tables, columns, operators, and sort keys come from schemas or allowlists. Raw queries are tightly restricted and audited.

Injection safety must also sit within broader security controls. Queries must enforce authorization, tenant isolation, and least privilege while bounding resources, protecting logs, and handling errors safely. Even an injection-free query can access unauthorized data or exhaust resources if these layers are missing.

Key questions:

- Are user values ever concatenated directly into query text?
- Does the Query DSL preserve query structure in an AST or builder?
- Which driver APIs pass parameters separately?
- Where do dynamic identifiers and operators come from?
- Are raw queries restricted, audited, and tested?
- Are NoSQL or GraphQL inputs constructed from schemas rather than forwarded as raw objects?
- Is previously stored data still treated as untrusted in new query contexts?
- Do tenant and authorization predicates originate from authenticated contexts?
- Are pagination, depth, duration, and element counts bounded?
- Are sensitive parameters redacted from logs and errors?
- Do all backends uphold the same safety contract?
- Do tests verify query templates remain unchanged across varying input values?

Injection safety is not a single escaping call. It is a property of the entire Query DSL design: query structure is controlled, data is bound separately, dynamic choices are restricted, access permissions are enforced, and behavior is verified against real backends. When built into the API and compiler from the start, a Query DSL delivers flexible querying while preserving a firm security boundary between code and data.
