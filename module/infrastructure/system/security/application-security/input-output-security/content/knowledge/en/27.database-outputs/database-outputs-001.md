# Parameterized Queries for Data Passed into SQL

Applications commonly use data from requests, forms, APIs, or messages to query and update a database. If those values are concatenated directly into an SQL string, the data can alter the statement's structure instead of acting solely as values. This is the common cause of SQL injection: an attacker injects SQL syntax into an input that the application assumes is only data.

Parameterized queries resolve this boundary by sending the SQL statement structure and the parameter values separately. The database driver or database engine handles each value according to its data type and placeholder position rather than interpreting it as part of the SQL syntax. As a result, data containing quotes, hyphens, or SQL-like strings is still treated strictly as values.

This lesson falls within the scope of protecting data passed into the database. It focuses on using bound parameters for all dynamic values, identifying SQL parts that cannot be parameterized such as table names or sort directions, and checking indirect paths through ORMs, stored procedures, batch queries, and dynamic SQL.

## Expected Outcomes

After this lesson, developers will be able to:

- Explain how SQL injection occurs when data is concatenated into SQL syntax.
- Write queries using placeholders and parameter binding according to the driver.
- Distinguish parameter values from identifiers, keywords, and SQL fragments.
- Safely handle sort columns, sort directions, table names, and dynamic IN lists.
- Understand how parameterization works with prepared statements and stored procedures.
- Identify ORM or raw query APIs that may bypass parameter binding.
- Handle LIKE patterns, data types, NULL, and parameter counts properly.
- Verify authorization and business rules independently from parameterization.
- Test for SQL injection in both query sources and actual execution paths.

## 1. How Does SQL Injection Occur?

SQL is a language with a grammar. Quotes, operators, comment markers, parentheses, and keywords can change the meaning of a statement. When an application concatenates input into an SQL string, the database receives a statement already influenced by that data.

Unsafe example:

~~~ts
const sql =
  "SELECT id, email FROM users WHERE email = '" +
  email +
  "'";

const rows = await db.query(sql);
~~~

If `email` contains characters that close the string literal and add SQL syntax, the final query may differ from the original intent. The application has allowed data to control the statement structure.

This cannot be fixed thoroughly by removing a few characters such as quotes or semicolons. SQL has many syntax forms, encodings, data types, and dialect differences. A manual filter often misses edge cases or corrupts legitimate values.

### 1.1 Separating Structure from Values

With a parameterized query, the SQL text contains only placeholders at value positions:

~~~sql
SELECT id, email
FROM users
WHERE email = ?
~~~

Values are passed separately through the bind API:

~~~ts
const rows = await db.query(
  "SELECT id, email FROM users WHERE email = ?",
  [email]
);
~~~

The driver sends the statement and parameter values according to the database protocol. The database treats the placeholder as a typed value and does not concatenate the contents of `email` into SQL syntax.

### 1.2 Comparing the Approaches

| Approach | How the database receives data | Risk |
|---|---|---|
| SQL string concatenation | A single SQL string already containing input | Input can alter the syntax |
| Manual escaping | A string transformed by custom rules | Error-prone across dialects, encodings, or contexts |
| Parameterized query | SQL template and parameter values kept separate | Values cannot become SQL syntax at placeholder positions |

Parameterized queries are the primary defense for preventing SQL injection on values. Validation is still needed to check type, length, value range, and business rules; validation does not replace parameter binding.

## 2. Placeholders and Parameter Binding

Each database driver has its own placeholder syntax. Do not assume every driver uses question marks.

| Common DBMS / driver | Illustrative placeholder |
|---|---|
| PostgreSQL with node-postgres | $1, $2, $3 |
| MySQL and many JDBC drivers | ? |
| SQLite | ?, ?1, or named parameters per API |
| SQL Server | @name or parameter object per driver |
| Oracle | :name or positional bind per driver |

Read the driver documentation and use the proper bind API. Do not replace placeholders using format strings, template literals, or string concatenation.

### 2.1 PostgreSQL Example with Node.js

~~~ts
const result = await pool.query(
  "SELECT id, status FROM orders " +
    "WHERE customer_id = $1 AND created_at >= $2 AND status = $3",
  [customerId, startDate, status]
);
~~~

Values are placed in the parameter array. Do not put data into the SQL string.

### 2.2 Python Example with sqlite3

~~~python
cursor.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,)
)
rows = cursor.fetchall()
~~~

Use a tuple or parameter sequence as required by the API. Do not use the percent operator or f-strings to insert input into SQL:

~~~python
# Unsafe
sql = "SELECT id FROM users WHERE email = '%s'" % email
cursor.execute(sql)
~~~

### 2.3 Java Example with JDBC

~~~java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            // Read results
        }
    }
}
~~~

`PreparedStatement` binds values via setters matching the data type. Do not build a new SQL string by concatenating input before calling `prepareStatement`.

### 2.4 Data Update Example

~~~ts
await pool.query(
  "UPDATE profiles SET display_name = $1 WHERE user_id = $2",
  [displayName, authenticatedUserId]
);
~~~

Both `displayName` and the user ID are parameter values. However, `authenticatedUserId` must come from the server-side authentication context; never trust a `userId` value sent by the client. Parameterization prevents injection; it does not by itself prove the caller is authorized to update that profile.

## 3. What Parameterization Protects and What It Does Not

Parameter binding applies to values at positions where the SQL grammar allows a parameter. It cannot replace table names, column names, keywords, operators, or arbitrary syntax fragments.

| Query component | Can it be bound as a value? | How to handle it |
|---|---|---|
| Email, name, description | Yes | Bound parameter |
| ID, quantity, date | Yes | Bound parameter with appropriate type |
| Values in WHERE conditions | Yes | Bound parameter |
| INSERT/UPDATE values | Yes | Bound parameter |
| Table name | Usually no | Identifier allowlist and dialect-appropriate quoting |
| Column name | Usually no | Identifier allowlist |
| ASC/DESC | Not a value | Select from a fixed enum/allowlist |
| Keywords such as SELECT, JOIN | No | Fixed SQL template |
| Operators or SQL fragments | No | Map from allowed choices to fixed fragments |
| Multiple values in IN | Cannot bind an entire list into a single standard placeholder | Generate placeholders matching the count or use driver-supported array/table parameters |

Do not attempt to bind identifiers by placing a placeholder after `FROM` or `ORDER BY` and expecting the driver to substitute a column name. Many databases treat it as a value or throw an error rather than resolving it as an identifier.

## 4. Dynamic Identifiers: Table Names and Column Names

Some interfaces allow users to choose a sort column, filter, or report type. Column names are SQL identifiers, not value parameters. Never concatenate column names directly from the request.

Unsafe example:

~~~ts
const sql =
  "SELECT id, email FROM users ORDER BY " +
  request.query.sort;
~~~

If `sort` contains SQL syntax, the statement can be altered.

### 4.1 Using an Allowlist Mapping

Map external selections to fixed identifiers defined by the application:

~~~ts
const sortColumns = {
  email: "email",
  created: "created_at",
  status: "status"
} as const;

type SortKey = keyof typeof sortColumns;

function getSortColumn(raw: unknown): string {
  if (
    typeof raw !== "string" ||
    !Object.hasOwn(sortColumns, raw)
  ) {
    throw new Error("Unsupported sort field");
  }

  return sortColumns[raw as SortKey];
}
~~~

Then concatenate only the identifier retrieved from the fixed mapping while still binding all other values:

~~~ts
const column = getSortColumn(request.query.sort);
const direction =
  request.query.direction === "desc" ? "DESC" : "ASC";

const result = await pool.query(
  "SELECT id, email, status FROM users ORDER BY " +
    column + " " + direction +
    " LIMIT $1 OFFSET $2",
  [pageSize, offset]
);
~~~

In this example:

- `column` can only be one of the fixed strings defined by the application.
- `direction` can only be `ASC` or `DESC` from controlled options.
- `pageSize` and `offset` are bound as values.
- No raw request string is concatenated into SQL.

If the dialect requires quoting identifiers, use the driver's or a trusted query builder's identifier-quoting API. Quoting keeps identifiers from breaking syntax, but it does not replace an allowlist: users still should not be able to select arbitrary tables or columns.

### 4.2 Function-Specific Identifier Allowlists

Do not use a single global allowlist for every endpoint. A reporting endpoint may allow sorting by `created_at`, whereas a user endpoint should not allow sorting by `password_hash` or `internal_flag`.

Allowlists should be tied to the use case and permissions:

- Expose only the necessary columns.
- Map stable API names to internal database names.
- Never use column names sent directly by the client.
- Never allow arbitrary schema or table names.
- Check permissions before building the query.
- Maintain mappings in code or controlled metadata.

## 5. Dynamic Lists in the IN Clause

A standard placeholder represents a single value and does not automatically expand into multiple values in SQL.

Pattern that does not behave as expected:

~~~sql
SELECT id FROM users WHERE id IN (?)
~~~

If a string such as `"1,2,3"` is passed, the database typically treats it as a single value rather than three IDs.

### 5.1 Generating Placeholders by Element Count

With drivers supporting positional placeholders:

~~~ts
async function findUsersByIds(ids: number[]) {
  if (ids.length === 0 || ids.length > 500) {
    throw new Error("Invalid number of IDs");
  }

  const placeholders = ids.map((_, index) => "$" + (index + 1)).join(", ");

  const result = await pool.query(
    "SELECT id, email FROM users WHERE id IN (" + placeholders + ")",
    ids
  );

  return result.rows;
}
~~~

Placeholder indices are generated from the array length, not from value contents. Every ID is still bound. Bound the element count to avoid overly large queries or exceeding the database parameter limit.

For empty arrays, define the business outcome clearly. You can return an empty list immediately without running SQL or use a predicate that is always false; do not generate `IN ()`, which is invalid syntax in many dialects.

### 5.2 Using Array or Table-Valued Parameters When Supported

Some databases and drivers support array parameters, `unnest`, table-valued parameters, or temporary tables. These mechanisms can be more efficient for large lists.

Use driver-supported APIs and bind the entire list as a parameter. Never convert a list into a comma-separated string and concatenate it into SQL.

## 6. LIKE and Wildcard Semantics

Parameterization prevents values from becoming SQL syntax, but it does not change the wildcard semantics of `LIKE`. In SQL, percent (`%`) and underscore (`_`) usually match multiple characters or a single character, respectively.

Example:

~~~ts
const result = await pool.query(
  "SELECT id, title FROM documents WHERE title LIKE $1",
  ["%" + searchTerm + "%"]
);
~~~

This query is safe from SQL injection because `searchTerm` is bound. However, if the product intends to search for a literal string, `%` or `_` entered by the user still acts as a wildcard.

### 6.1 Escaping Wildcards for Literal Searches

If the requirement is to match an exact literal substring, escape wildcard characters according to the dialect and declare the escape character:

~~~sql
SELECT id, title
FROM documents
WHERE title LIKE $1 ESCAPE '\'
~~~

The application should build the pattern using an appropriate LIKE-escaping function:

~~~ts
function escapeLikeLiteral(value: string): string {
  return value.replace(/[\\%_]/g, "\\$&");
}

const pattern = "%" + escapeLikeLiteral(searchTerm) + "%";

const result = await pool.query(
  "SELECT id, title FROM documents WHERE title LIKE $1 ESCAPE '\\'",
  [pattern]
);
~~~

Escape syntax and backslash representation can differ between database dialects and language string literals. Check the database/driver documentation and test against the target DBMS. LIKE escaping controls wildcard semantics; parameter binding remains the defense against SQL injection.

## 7. Data Types, NULL, and Type Conversion

Binding parameters with the proper data types helps the database handle values accurately and can improve query execution plans.

- Use integer types for counts and numeric IDs.
- Use decimal/numeric types for monetary values; avoid binary floats when precision is required.
- Use date/timestamp APIs aligned with the system's timezone rules.
- Use boolean types for flags.
- Use binary parameters for byte data.
- Use actual `NULL`, not the string `"NULL"`.
- Do not convert all values into strings if the driver supports specific types.

Example:

~~~ts
await pool.query(
  "INSERT INTO invoices (customer_id, amount, due_at, paid_at) " +
    "VALUES ($1, $2, $3, $4)",
  [customerId, amountDecimal, dueAt, null]
);
~~~

If a parameter is `null`, the SQL predicate must handle its semantics correctly. A condition like `column = NULL` usually does not return the expected results; use `IS NULL` or build conditions with explicit logic.

Do not use sentinel values such as an empty string to represent `NULL` if the API contract distinguishes the two states.

## 8. Prepared Statements and Query Lifecycle

Parameterized queries may be implemented by a driver using prepared statements, the extended query protocol, or a driver-specific bind mechanism. Not every API keeps prepared statements long-lived; details depend on the driver and database.

Common benefits:

- Separates SQL structure from values.
- Reduces injection risk when bound properly.
- Enables statement reuse.
- May reduce parse/plan overhead in certain workloads.
- Makes code clearer about where data is supplied.

Do not claim that prepared statements are always faster. Performance benefits depend on workload, database engine, statement cache, and execution plans.

### 8.1 Avoiding Improper Statement Reuse

If the driver supports named prepared statements, statement names must be stable and never user-controlled. Manage the statement cache according to the connection pool and driver lifecycle. Do not hold statements or transactions open longer than necessary.

For each execution, pass parameter values through the API. Do not build a prepared statement by concatenating some inputs into SQL first and binding only the remaining values.

## 9. Stored Procedures Can Still Have SQL Injection

Stored procedures are not automatically safe. A procedure can concatenate parameters into dynamic SQL and execute it.

Illustrative unsafe concept in a procedure:

~~~sql
-- Illustrates dangerous behavior; do not use in production.
SET @sql = CONCAT(
  'SELECT * FROM users WHERE email = ''',
  input_email,
  ''''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
~~~

Stored procedures must use the database's parameter-binding mechanism when executing dynamic SQL. Dynamic table or column names must still go through an allowlist and dialect-specific quoting.

When reviewing stored procedures:

- Look for `EXECUTE IMMEDIATE`, `EXEC`, `PREPARE`, or equivalent dynamic SQL functions.
- Check whether all values are properly bound.
- Verify that identifiers are selected from an allowlist.
- Check whether the procedure has overly broad privileges.
- Review execute permissions and owner privileges under the principle of least privilege.
- Test with inputs containing special SQL characters and syntax.

## 10. ORMs and Query Builders Do Not Automatically Protect Every Query

ORMs typically provide safe APIs for structured conditions:

~~~ts
const user = await prisma.user.findUnique({
  where: { email }
});
~~~

Query builders also typically bind values when using parameterized APIs:

~~~ts
const rows = await knex("users")
  .where({ email })
  .select("id", "email");
~~~

However, raw query or template APIs can allow string concatenation:

~~~ts
// Unsafe if email is user-controlled.
const rows = await prisma.$queryRawUnsafe(
  "SELECT id FROM users WHERE email = '" + email + "'"
);
~~~

Use parameterized raw query APIs strictly as documented by the ORM. For example, tagged-template raw queries in some ORMs bind interpolated expressions as parameter values; verify the exact version and API in use. Do not confuse standard JavaScript template literals with ORM-handled tagged templates, and never build dynamic SQL templates from input.

ORM review checklist:

- Use structured query APIs for routine CRUD operations.
- Prefer parameterized raw queries when custom SQL is needed.
- Avoid unsafe/raw string APIs.
- Do not concatenate input into SQL fragments.
- Dynamic identifiers still require allowlists.
- Inspect query logs and generated SQL when needed, without logging secrets or sensitive data.
- Audit plugins, extensions, and internal helpers that might generate raw SQL.

## 11. Batch Queries, Transactions, and Multiple Statements

Parameterization must be applied to every individual statement in a batch. Do not construct a multi-statement string by concatenating input and sending it to the driver.

For transactions:

- Bind every value in every statement.
- Use the driver's transaction API.
- Do not interpolate input into table names or commit/rollback statements.
- Limit duration and operation count.
- Check permissions before modifying data.
- Ensure rollback occurs when any step fails.

If the driver allows multi-statement execution, consider disabling it if the application does not need it. Doing so can reduce the blast radius if an SQL concatenation path remains, though it does not replace parameterization.

## 12. Second-Order SQL Injection

A value may be stored safely as data and later read back and concatenated into a new SQL statement. This is second-order SQL injection.

Example:

1. A user enters a report name.
2. The application saves the name using a parameterized `INSERT`.
3. A later job reads the report name.
4. The job concatenates the name into dynamic SQL to build a query.
5. The previously stored data becomes SQL syntax during later use.

Parameterization must be used at every SQL execution point, not only at the initial endpoint. Data in the database is not inherently trustworthy; its origin and how it is used determine the risk.

## 13. Validation and Authorization Are Still Required

Parameterized queries do not verify whether a value is valid for business logic or whether the caller is authorized to access the data.

For example, a query that binds `customerId` is safe from SQL injection, yet it can still allow a user to read another customer's data if ownership is not checked.

Separate the defense layers:

- **Parameterization:** prevents values from becoming SQL syntax.
- **Validation:** checks type, length, range, and format.
- **Authorization:** determines whether the caller is permitted to access the resource.
- **Business rules:** confirms the operation is valid in the current state.
- **Least privilege:** restricts the permissions of the database account.

Example:

~~~ts
const customerId = authenticatedContext.customerId;

const result = await pool.query(
  "SELECT id, total FROM orders WHERE id = $1 AND customer_id = $2",
  [orderId, customerId]
);
~~~

`orderId` may come from the route, but its format must be validated. `customerId` comes from the authenticated context. The query binds both while scoping results to the owner. In some architectures, authorization may be enforced in the service layer or database policy; ensure there is no bypass path.

## 14. Database Permissions and Impact of Defects

Parameterization is a critical control, not an excuse to grant broad permissions to the database account.

- Use dedicated accounts per application and environment.
- Grant only the required `SELECT`/`INSERT`/`UPDATE`/`DELETE` permissions.
- Do not use DBA or owner privileges for normal runtime requests.
- Separate the migration account from the runtime account.
- Restrict access to schemas and functions.
- Use row-level security where appropriate, ensuring session context is set securely.
- Never store database credentials in frontend bundles.
- Rotate secrets and restrict network access.

If an SQL injection flaw exists in another code path, least privilege limits the scope of data and operations an attacker can perform.

## 15. Logging and Database Errors

Do not return raw SQL, stack traces, or database connection information to the client.

Public responses should:

- Use stable error codes.
- Never disclose internal schemas or tables.
- Never return parameter values.
- Never return connection strings or server hostnames.
- Include a request ID for incident lookup.

Internal logs may record the query name or operation ID, execution duration, row count, and error code. If SQL must be logged for debugging, omit secrets, tokens, personal data, or sensitive parameter values from default logs. Use redaction and appropriate access controls.

Do not log raw malicious payloads verbatim without length limits and control-character escaping; doing so can enable log forging or inflate log volume.

## 16. Testing Parameterized Queries

Tests must verify that values are handled as data and cannot alter the query structure.

### 16.1 Unit Tests and Integration Tests

- Values containing single or double quotes are stored and queried properly.
- Strings containing comment markers, semicolons, and SQL keywords do not alter the query structure.
- Unicode and control characters are handled per validation policy.
- Nulls, large numbers, decimals, and timestamps are bound with the proper types.
- Dynamic sorting accepts only columns and directions in the allowlist.
- Empty, single-element, and multi-element `IN` lists behave deterministically.
- `LIKE` wildcards are handled properly according to literal or pattern requirements.
- Dynamic SQL in stored procedures uses bind parameters.
- ORM raw queries have no string concatenation paths.
- Rejected requests produce no side effects.
- Users cannot read data belonging to other tenants or owners.

### 16.2 Checking Generated Queries and Driver Behavior

In test environments, inspect the SQL template and parameter array separately or enable driver query instrumentation. Do not log raw production parameters to prove parameterization.

Test against the actual database dialect. SQLite, PostgreSQL, MySQL, and SQL Server differ in placeholders, data types, `LIKE` escaping, identifier quoting, and parameter limits.

Static analysis can detect:

- SQL string concatenation.
- Template literals interpolating input into raw SQL.
- Unsafe ORM methods.
- Dynamic SQL inside stored procedures.
- Query APIs invoked without a parameter array/object.
- Identifiers constructed from request data.

Do not conclude a query is safe merely because it contains question marks or `$1` symbols. Confirm that the driver actually binds parameters through its corresponding API.

## 17. Common Implementation Mistakes

- **Escaping quotes and concatenating SQL:** manual escaping is error-prone across dialects and encodings.
- **Binding column names as parameters:** placeholders are for values only, not identifiers.
- **Concatenating sort direction from the request:** `ASC`/`DESC` are syntax and must come from an allowlist.
- **Binding a CSV string for `IN`:** the database treats it as a single value, not a list.
- **Assuming every ORM API is safe by default:** raw/unsafe APIs may skip parameter binding.
- **Stored procedures concatenating input into dynamic SQL:** procedures can still contain injection vulnerabilities.
- **Parameterizing on write but concatenating on read:** creates second-order SQL injection.
- **Treating `LIKE` parameters as literal searches:** `%` and `_` wildcards retain their special meaning.
- **Skipping type or range validation:** the query may be syntactically safe yet semantically wrong for business logic.
- **Trusting a user ID from the request:** parameterization does not replace authorization.
- **Logging all parameter values:** can expose PII, tokens, or secrets.
- **Using overprivileged database accounts:** amplifies the impact when a flaw occurs elsewhere.
- **Testing only with mocks:** fails to uncover dialect placeholder differences and driver behavior.

## 18. Pre-Release Checklist

- [ ] All dynamic SQL values are passed via bound parameters.
- [ ] Request data is never concatenated into SQL strings or raw queries.
- [ ] Placeholders match the syntax of the active driver/database.
- [ ] Parameters are bound with appropriate data types.
- [ ] Table names, column names, and sort directions come from fixed allowlists.
- [ ] Identifiers are quoted using an appropriate API when needed.
- [ ] `IN` lists use individual placeholders or safe array/table parameters.
- [ ] Empty lists and oversized lists are handled explicitly.
- [ ] `LIKE` wildcards are escaped when literal matching is required.
- [ ] Stored procedures do not concatenate input into dynamic SQL.
- [ ] ORM raw/unsafe APIs are eliminated or reviewed separately.
- [ ] No second-order injection exists in tasks reading stored data.
- [ ] Validation, authorization, and business rules run independently.
- [ ] Database accounts follow least privilege.
- [ ] Error responses do not disclose SQL, schemas, or connection details.
- [ ] Logs omit sensitive parameters and sanitize control characters.
- [ ] Integration tests run against the real database dialect.
- [ ] Static analysis checks for raw SQL, concatenation, and unsafe ORM calls.

## Conclusion

Parameterized queries keep SQL structure separate from input data by using placeholders and binding values through the driver. They are the primary measure for preventing untrusted values from becoming SQL syntax. Every dynamic value in `WHERE`, `INSERT`, `UPDATE`, `DELETE`, and `LIMIT`/`OFFSET` must be bound. Table/column names, keywords, and sort directions must be chosen from an allowlist because they are SQL structure, not parameter values. Apply the same principle across ORMs, stored procedures, batch queries, and tasks processing stored data. Combine validation, authorization, least privilege, safe logging, and integration testing on a real database to protect the entire data access path.
