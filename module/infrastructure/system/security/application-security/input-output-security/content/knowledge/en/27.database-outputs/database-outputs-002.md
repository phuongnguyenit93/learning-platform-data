# Never Concatenate Input Strings into Queries

When an application queries a database, data submitted by users must be treated as **data values**, not as part of the SQL statement. If input strings are concatenated into a query, characters in the input can alter the syntax executed by the database. This is the common cause of SQL injection: a request intended for a normal search or update can cause the query to execute unintended conditions, operations, or data scopes.

The primary defense is using **parameterized queries / prepared statements**: write a fixed SQL structure, place placeholders at value positions, and pass data via the driver's dedicated parameter mechanism. The database knows which part is the statement and which part is data. Do not manually quote, escape, or encode input and concatenate it into SQL as a substitute for parameter binding.

Parameter binding applies to values such as emails, names, IDs, dates, and search terms. It cannot replace table names, column names, SQL keywords, or sort directions. When dynamic structural elements must be selectable, map business choices through an allowlist of fixed identifiers defined by the application.

## Learning Outcomes

After this lesson, you will be able to:

- Explain how concatenating input into queries causes SQL injection.
- Write queries with placeholders and bind values using database driver APIs.
- Distinguish bindable values from SQL identifiers or syntax that require an allowlist.
- Safely handle `IN` lists, `ORDER BY`, `LIMIT`, `OFFSET`, and `LIKE` searches.
- Identify risks in ORMs, raw queries, stored procedures, and dynamic SQL.
- Prevent second-order SQL injection when stored data is used in subsequent queries.
- Combine schema validation, authorization, least privilege, and regression testing.

## 1. Why Input String Concatenation Is Dangerous

Suppose an application looks up an account by email. Building the query via string concatenation:

~~~javascript
const sql =
  "SELECT id, display_name FROM users WHERE email = '" +
  request.body.email +
  "'";

const rows = await database.query(sql);
~~~

The application is mixing two kinds of content in a single string:

- SQL syntax defined by the developer: `SELECT`, `FROM`, `WHERE`.
- The `email` value supplied by the request.

The database receives only a single complete statement. When the value contains quotes or SQL syntax, the parser may interpret part of the input as syntax instead of data. Checking the email on a form does not guarantee safety: validation can be flawed, bypassed on another endpoint, or incompatible with all legitimate cases.

### Safe Example with Parameter Binding

~~~javascript
const sql =
  "SELECT id, display_name FROM users WHERE email = $1";

const result = await database.query(sql, [request.body.email]);
~~~

Here `$1` is a placeholder in the driver's syntax. The email value is passed separately in the parameter array. The driver sends the statement and value using the parameterized query protocol; the database does not interpret the email content as SQL syntax.

Placeholder syntax differs across drivers:

| Ecosystem | Placeholder example |
|---|---|
| PostgreSQL | $1, $2 |
| MySQL/MariaDB driver | ? |
| SQL Server | @email or driver parameter object |
| SQLite | ?, ?1, :email depending on API |

Always follow the documentation of the driver in use. Never replace placeholders with strings before sending the query.

## 2. Parameterized Queries Separate Code from Data

A prepared statement establishes the query structure first; parameter binding supplies values separately. With parameterized queries, quotes, semicolons, or keywords appearing in data cannot be used to alter the statement structure.

Example:

~~~javascript
const sql = [
  "SELECT id, display_name",
  "FROM users",
  "WHERE tenant_id = $1",
  "  AND email = $2",
  "  AND is_active = $3"
].join("\n");

const result = await database.query(
  sql,
  [authenticatedActor.tenantId, validatedEmail, true]
);
~~~

The query structure is defined by the application. `tenantId` comes from the authenticated actor and is used in the data scope condition; `validatedEmail` is a schema-validated value. Parameter binding protects the syntax, while authentication and authorization still determine whether the actor is permitted to query the data.

### Do Not Wrap Placeholders in Quotes

A placeholder represents the complete value. Do not add quotes manually:

~~~sql
-- Use the proper driver placeholder:
WHERE email = $1

-- Do not quote a placeholder in a way that turns it into a literal string:
WHERE email = '$1'
~~~

In the second example, `$1` may be treated by the database as literal text instead of a placeholder, depending on the driver and dialect. Let the driver handle placeholders properly.

### Bind Types and Schemas

Drivers may infer types from runtime values or accept explicit type metadata. Use types matching the database schema and validate value domains:

- Numeric IDs must be valid integers within the column's range.
- UUIDs must parse into the proper format.
- Timestamps must be parsed according to documented timezone rules.
- Booleans must be actual booleans per the API contract.
- Monetary decimals require appropriate types and precision; avoid converting through floating point if precision loss is possible.

Parameter binding prevents input from becoming SQL syntax; it does not replace type checks, numeric bounds, business relationships, or access permissions.

## 3. Values Can Be Bound, Identifiers Cannot

A standard placeholder only substitutes for a **value**. It cannot replace a table name, column name, keyword, or `ORDER BY` direction.

The following example does not work as intended in many drivers:

~~~sql
SELECT * FROM $1 WHERE id = $2
~~~

If `$1` is bound as a value, the database does not interpret it as a table name. Identifiers are structural elements of the statement and must be determined before the query is parsed.

### Using an Allowlist for Sort Column Names

Do not concatenate `sort` directly from the request:

~~~javascript
// Unsafe: client decides the SQL identifier
const sql =
  "SELECT id, display_name FROM users ORDER BY " +
  request.query.sort;
~~~

Instead, map business options to fixed identifiers:

~~~javascript
const sortColumns = new Map([
  ["name", "display_name"],
  ["created", "created_at"],
  ["status", "account_status"]
]);

const sortColumn = sortColumns.get(request.query.sort);

if (!sortColumn) {
  throw new Error("Unsupported sort field");
}

const directions = new Map([
  ["asc", "ASC"],
  ["desc", "DESC"]
]);
const direction = directions.get(request.query.direction || "asc");

if (!direction) {
  throw new Error("Unsupported sort direction");
}

const result = await database.query(
  "SELECT id, display_name FROM users ORDER BY " +
    sortColumn + " " + direction +
    " LIMIT $1",
  [validatedLimit]
);
~~~

`sortColumn` can only take one of the identifiers defined by the application. `direction` is translated to one of two fixed keywords. `validatedLimit` is a bound value that has already been range-checked. No identifier string or keyword is taken verbatim from the request.

If the database driver or query builder provides an identifier-quoting API, an allowlist is still required before using it. Quoting ensures the identifier is parsed properly; it does not decide whether that identifier is permitted by business rules.

### Do Not Use Blacklists for Identifiers

A blacklist forbidding spaces, semicolons, or keywords like `DROP` easily misses other valid SQL representations. Use an exact allowlist. If a choice is not in the published set, reject the request or fall back to a defined default.

## 4. Handling IN Lists Safely

Do not concatenate array elements into SQL:

~~~javascript
// Unsafe
const sql =
  "SELECT id FROM products WHERE id IN (" +
  request.body.ids.join(",") +
  ")";
~~~

Generate the exact number of placeholders based on the validated element count, then pass each value through parameters:

~~~javascript
const ids = validateProductIds(request.body.ids);

if (ids.length === 0) {
  return [];
}

const placeholders = ids.map((_, index) => "$" + (index + 1)).join(", ");

const result = await database.query(
  "SELECT id, name FROM products WHERE id IN (" +
    placeholders +
    ")",
  ids
);
~~~

In this example, the contents of `ids` are not concatenated into SQL. Only the number of placeholders is generated from the array length; each ID is bound individually. `validateProductIds` must confirm the input is an array, cap the element count, parse each ID, and deduplicate or reject duplicates per the contract.

Some drivers support binding arrays or table-valued parameters. Those APIs may be used if their semantics and limits are well understood. For an empty list, explicitly decide whether to return no results or omit the condition per business rules; never generate `IN ()` or accidentally turn it into an unbounded query.

## 5. LIKE and Wildcard Characters

Parameterized queries prevent input from becoming SQL syntax, but they do not alter the wildcard meaning of `LIKE`. In SQL, `%` typically matches any sequence of characters and `_` matches a single character. If a search feature requires literal matching, users can enter wildcards and broaden the result set even without SQL injection.

Example using parameter binding:

~~~javascript
const pattern = "%" + searchText + "%";

const result = await database.query(
  "SELECT id, title FROM documents WHERE title LIKE $1",
  [pattern]
);
~~~

The query is safe regarding code/data separation, but `%` and `_` inside `searchText` still retain wildcard meaning. If literal matching is intended, escape wildcards according to the dialect and specify `ESCAPE`:

~~~sql
SELECT id, title
FROM documents
WHERE title LIKE $1 ESCAPE '\';
~~~

~~~javascript
function escapeLikeLiteral(value) {
  return value
    .replaceAll("\\", "\\\\")
    .replaceAll("%", "\\%")
    .replaceAll("_", "\\_");
}

const pattern = "%" + escapeLikeLiteral(searchText) + "%";

const result = await database.query(
  "SELECT id, title FROM documents WHERE title LIKE $1 ESCAPE '\\'",
  [pattern]
);
~~~

The illustrative example uses backslash as the escape character; string literal syntax and escaping rules may differ across databases/dialects. Check the driver/database documentation and test against the actual DBMS. Parameter binding prevents SQL injection; wildcard escaping only controls search semantics.

## 6. LIMIT, OFFSET, and Pagination Control Values

Some DBMSs allow binding `LIMIT` and `OFFSET` as values; some query builders provide dedicated APIs. Even so, type and domain bounds must be validated:

~~~javascript
function parsePageSize(value) {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 1 ||
    value > 100
  ) {
    throw new Error("Invalid page size");
  }

  return value;
}
~~~

Then bind the values using the driver's syntax:

~~~javascript
const result = await database.query(
  "SELECT id, title FROM documents ORDER BY created_at DESC LIMIT $1 OFFSET $2",
  [pageSize, offset]
);
~~~

`offset` must also be a non-negative integer with an upper bound to avoid resource-intensive queries. Do not concatenate numeric strings from the client into SQL simply because the field is labeled a number. If a dialect does not support binding in this position, use the query builder API or convert to a validated integer and serialize strictly according to documented driver rules; never use raw strings.

## 7. ORMs and Query Builders Are Not Automatically Safe in Every Case

ORMs commonly provide methods with parameter binding:

~~~javascript
const user = await User.findOne({
  where: { email: validatedEmail }
});
~~~

This is generally safer than building SQL manually because the ORM manages placeholders and bound values. However, many ORMs also allow raw queries, literal expressions, fragments, or dynamic order clauses. Those escape hatches from the abstraction require separate review.

### Raw Queries

Use parameterized raw APIs:

~~~javascript
const rows = await sequelize.query(
  "SELECT id, display_name FROM users WHERE email = :email",
  {
    replacements: { email: validatedEmail },
    type: QueryTypes.SELECT
  }
);
~~~

The example above illustrates a library's parameter replacement/binding API. Read the documentation for the specific ORM version in use to distinguish replacements from true bind parameters and understand how types and identifiers are handled. Do not interpolate `validatedEmail` into an SQL template string yourself.

### Query Builders

Prefer APIs such as `where("email", email)` or `where({ email })` that the library confirms bind values. For `orderBy`, table names, or column names, use an enum/allowlist; do not assume the query builder validates identifier names from input automatically.

### Search Patterns for Code Review

When reviewing an ORM, look for:

- Raw queries and template literals.
- `literal`, `raw`, `unsafe`, or similar APIs.
- Dynamic table, column, or order expressions.
- Query fragments retrieved from configuration or the database.
- APIs with options that disable escaping or binding.
- Handling of lists, JSON paths, full-text expressions, and stored queries.

The name of an ORM or query builder is not proof that every query is safe. Verify how the library sends values to the driver.

## 8. Stored Procedures and Dynamic SQL

Stored procedures can reduce application-side query assembly, but a procedure itself can still contain SQL injection if it builds dynamic SQL via string concatenation.

### Unsafe Inside a Procedure

~~~sql
-- Illustrative bug pattern: concatenating input into a dynamic statement
SET @sql = CONCAT(
  'SELECT id FROM users WHERE email = ''',
  input_email,
  ''''
);

PREPARE stmt FROM @sql;
EXECUTE stmt;
~~~

Input is still mixed into SQL syntax. Running the query inside a stored procedure does not make it safe automatically.

### Using Parameters in Dynamic SQL

In SQL Server, `sp_executesql` can be used with parameters for values:

~~~sql
DECLARE @sql nvarchar(max) =
  N'SELECT id FROM dbo.Users WHERE email = @email';

EXEC sys.sp_executesql
  @sql,
  N'@email nvarchar(320)',
  @email = @InputEmail;
~~~

The example assumes `InputEmail` is a declared input parameter of the procedure. In other databases, use the equivalent parameter-binding mechanism. If dynamic SQL needs identifiers, map through an allowlist and use the dialect's identifier-quoting function. Never put raw input into table/column names, expressions, or keywords.

### Procedure Execution Privileges

Check the privileges of the database account invoking the procedure. Stored procedures can execute with owner/definer rights depending on configuration, so an injection bug inside a procedure can have broad impact. Use least privilege, dedicated schemas, and clear execution policies.

## 9. Second-Order SQL Injection: Stored Data Is Still Untrusted

A subtle vulnerability occurs when data is initially stored safely using parameter binding, then later read back and concatenated into a dynamic query. At that point, the old input can become SQL syntax in a different flow.

Example:

1. An API receives a column name or filter value from a user.
2. The data is stored in a configuration table using a parameterized query.
3. A reporting job reads that configuration.
4. The job concatenates the stored value into `ORDER BY` or `WHERE` as SQL text.

Saving data with a prepared statement in the first step does not guarantee subsequent uses are safe. Data from databases, caches, files, queues, CMSs, or external services must still be treated as untrusted when placed into a query.

Solution:

- Store business choices such as `created`, `name`, or `status`, not SQL snippets.
- When reading them back, map the choice through the current allowlist.
- Bind all values on every query execution.
- Never store SQL fragments supplied by users or tenants.
- If configuration holds business expressions, parse them with a dedicated grammar and compile them into a controlled internal query plan.

## 10. Parameter Binding Does Not Replace Authorization

A query with bound parameters can still return data the actor is not allowed to view if permission conditions are missing.

Example:

~~~javascript
// Has parameter binding but lacks tenant/owner scoping
const result = await database.query(
  "SELECT id, title FROM documents WHERE id = $1",
  [documentId]
);
~~~

If the API allows users to specify any `documentId`, the query can return another user's document. Parameterization prevents SQL injection; authorization checks whether the actor has permissions on the resource.

Example with scope checking:

~~~javascript
const result = await database.query(
  "SELECT id, title FROM documents WHERE id = $1 AND tenant_id = $2",
  [validatedDocumentId, authenticatedActor.tenantId]
);
~~~

Depending on the model, owner, membership, status, or policy checks may also be needed. `tenantId` must come from the authenticated actor or a trusted server context, not blindly trusted from the request.

### Do Not Use Parameterization to Mask Mass Assignment Bugs

If an application maps the entire request into filters or query conditions, the sender may select sensitive fields. Explicitly define allowed search/update fields and map them through schemas and policies. Do not let clients select columns such as `is_admin`, `tenant_id`, or `deleted_at` merely by sending field names.

## 11. Validation, Canonicalization, and Escaping Have Distinct Roles

Control layers do not replace one another:

| Control | Purpose | Does it replace parameter binding? |
|---|---|---|
| Input validation | Checks type, range, and business contract | No |
| Canonicalization | Normalizes representations before comparison/policy checks | No |
| SQL parameter binding | Keeps values separate from query syntax | This is the primary control for SQL values |
| Identifier allowlist | Selects dynamic structure from an allowed set | Needed for identifiers; parameter binding does not apply |
| Least privilege | Limits damage if a query or application has a flaw | No |
| Output encoding | Protects when data is emitted to HTML/JS/URL/logs | No |

Do not use HTML encoding, URL encoding, or JavaScript escaping to sanitize SQL. Those encodings belong to different contexts. Likewise, do not rely on stripping quotes or semicolons. SQL has complex quoting, comment, charset, and dialect rules; custom escaping is easy to get wrong.

If a legacy system forces the use of escaping, evaluate it specifically for the driver, charset, SQL mode, and database version. Prioritize migrating to parameter binding instead of maintaining manual escapers.

## 12. Least Privilege and Blast-Radius Containment

Parameterization prevents input from altering query syntax, but an authorization, logic, or database configuration flaw can still cause damage. The application's database account should have minimal privileges:

- Access only required databases/schemas.
- Grant only `SELECT`/`INSERT`/`UPDATE`/`DELETE` needed for the functionality.
- Never run the application with database administrator privileges.
- Do not grant permissions to create users, extensions, procedures, or schemas unless required.
- Separate migration privileges from runtime privileges.
- Use views or stored procedures with restricted privileges where appropriate.
- Cap query execution time, returned rows, and concurrent connections.
- Monitor anomalous queries and permission errors without logging secrets.

If a query is exploited or miswritten, least privilege reduces accessible scope and data-modification capability.

## 13. Error Handling and Logging

Never return raw database errors to the client. Error messages can disclose:

- Table, column, schema, and index names.
- SQL text or query fragments.
- Database server paths.
- Driver/database versions.
- Other users' data or sensitive information.

Clients should receive a generic business error along with a correlation ID. Structured internal logs should record the operation name, request ID, appropriate internal actor ID, duration, outcome, and classified error code. Do not log passwords, access tokens, session IDs, or full sensitive parameters.

If query logging is needed for debugging, use the driver or observability tool's redaction mechanism and enable it only in controlled environments. Do not allow logs to become a data leak channel.

## 14. Testing for SQL Injection and Regressions

Testing must verify that data cannot alter query structure, while also verifying authorization and business semantics.

### Test Categories

- Values containing single/double quotes, backslashes, comment markers, and Unicode characters.
- Empty strings, nulls, very long values, and wrong data types.
- Negative numbers, decimals, out-of-range values, and bigints.
- Empty arrays, oversized arrays, duplicate IDs, and malformed IDs.
- Sort keys outside the allowlist; unusual sort directions.
- `%` and `_` wildcards in literal searches.
- Previously stored data reused in reports or dynamic queries.
- Raw ORM queries and stored procedures with dynamic SQL.
- Requests from other tenants/users to verify object-level authorization.

### PASS Criteria

- Input is bound as a value; query structure does not change.
- Invalid values are rejected by schema rather than ambiguously coerced.
- Identifiers are accepted only from the allowlist; unknown options are rejected.
- `IN` queries cannot expand into SQL syntax.
- `LIKE` searches obey published literal or wildcard semantics.
- Actors cannot read or modify data outside their permission scope.
- Second-order paths also enforce parameter binding and allowlists.
- Errors returned to clients do not expose SQL or schema details.
- Tests run against the actual database engine and version supported by the application.

### Checking via Query Logging or Tracing

In test environments, inspect the query template and redacted parameter list to verify that the driver uses bind parameters. Do not log sensitive parameters verbatim. If tracing displays interpolated queries only for debugging, verify at the driver or test instrumentation layer that values are transmitted separately.

## 15. End-to-End Example: Searching and Sorting Documents

~~~javascript
const sortColumns = new Map([
  ["title", "title"],
  ["created", "created_at"]
]);

const sortColumn = sortColumns.get(request.query.sort || "created");

if (!sortColumn) {
  throw new Error("Unsupported sort field");
}

const pageSize = parsePageSize(request.query.pageSize);
const offset = parseOffset(request.query.offset);

const result = await database.query(
  "SELECT id, title, created_at " +
    "FROM documents " +
    "WHERE tenant_id = $1 AND title LIKE $2 " +
    "ORDER BY " + sortColumn + " DESC " +
    "LIMIT $3 OFFSET $4",
  [
    authenticatedActor.tenantId,
    "%" + escapeLikeLiteral(validatedSearchText) + "%",
    pageSize,
    offset
  ]
);
~~~

This design illustrates the boundaries:

- `tenant_id` comes from the authenticated actor and is bound as a value.
- Search text is validated and bound; wildcards are escaped per literal search policy.
- Sort column is chosen from a `Map`, never taking raw identifiers from the request.
- Page size and offset are parsed, range-bounded, and bound.
- Query structure is defined in source code.

In a real application, use the placeholder syntax and `LIKE` escaping function appropriate to your database/driver. Document access permissions and other filters must also be enforced per policy; the example illustrates a single read query.

## 16. Common Mistakes and Fixes

| Mistake | Why it is unsafe | How to fix |
|---|---|---|
| Concatenating input into SQL strings | Input can become SQL syntax | Prepared statements and bind parameters |
| Escaping quotes via string replace | Fails to cover dialects, charsets, and all positions | Do not manually escape; bind values |
| Quoting placeholders | Can turn placeholders into literals | Use driver placeholder syntax |
| Binding column or table names | Placeholders usually apply only to values | Identifier allowlist and dialect-proper quoting API |
| Concatenating `ORDER BY` from query params | Client can control SQL structure | Map sort keys and directions to constants |
| Joining arrays into `IN (...)` | Elements can alter the query | Separate placeholders or array parameter APIs |
| Assuming `LIKE` is completely safe | Wildcards still alter search scope | Escape `%`/`_` if literal matching is needed |
| Treating ORMs as automatically safe | Raw/literal fragments can bypass binding | Review raw APIs and use bind/replacements properly |
| Stored procedures concatenating dynamic SQL | Procedures remain vulnerable to injection | Bind values in dynamic SQL |
| Binding only when writing to the database | Stored data may be concatenated into later queries | Parameterize at every point of use |
| Binding while skipping tenant/owner checks | Queries can still return unauthorized data | Enforce authorization per actor and resource |
| Using overprivileged database accounts | Query bugs have severe impact | Least privilege and separate runtime/migration accounts |
| Returning SQL errors to clients | Leaks schema and implementation details | Generic errors, correlation IDs, and redacted logs |

## 17. Design and Code Review Checklist

- [ ] Queries have a fixed structure; all request values are bound through the driver.
- [ ] Input is never concatenated, interpolated, or formatted into SQL strings.
- [ ] Quotes are not manually escaped, nor are HTML/URL encodings used for SQL.
- [ ] Placeholders are unquoted and match the driver/database syntax.
- [ ] Data types and value ranges are validated prior to binding.
- [ ] Dynamic identifiers such as tables, columns, sort directions, and operators are chosen strictly from allowlists.
- [ ] `IN` queries use individual placeholders or array parameter APIs; empty arrays and element limits are handled.
- [ ] `LIKE` has an explicit policy for `%` and `_` wildcards.
- [ ] `LIMIT`/`OFFSET` are type-checked, bounded, and bound per dialect.
- [ ] ORM raw queries, literal fragments, and dynamic query builder identifiers are reviewed separately.
- [ ] Stored procedures never concatenate input into dynamic SQL; parameter binding is used inside procedures.
- [ ] Data retrieved from databases, caches, queues, or CMSs is still treated as untrusted when building later queries.
- [ ] Queries enforce tenant/owner/object-level authorization based on the authenticated actor.
- [ ] Entire requests are never mapped directly into filters or database entities.
- [ ] Database runtime accounts have minimal privileges; migrations use separate credentials.
- [ ] Error responses omit SQL/schema; logs omit secrets or sensitive parameters.
- [ ] Regression tests cover type mismatches, quotes, wildcards, dynamic identifiers, arrays, second-order injection, and authorization.

## Conclusion

Never concatenating input strings into queries is the core principle for preventing SQL injection. Keep SQL structure fixed, bind all values using prepared statements, and select dynamic identifiers exclusively through allowlists. Parameter binding does not replace validation, authorization, or business limits; stored data remains untrusted when reused, and stored procedures or ORM raw queries can still fail if they assemble SQL manually. Combine least privilege, redacted logging, and regression testing on real databases to maintain the code/data boundary across every query path.
