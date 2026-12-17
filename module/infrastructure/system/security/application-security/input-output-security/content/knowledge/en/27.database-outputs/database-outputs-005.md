# Stored Procedures and ORMs Are Not Automatically Safe in Every Case

## Objectives

Stored procedures and ORMs often help applications organize database access more cleanly. Stored procedures can encapsulate logic inside the database; ORMs can generate queries from typed models and expressions. However, both can still introduce SQL injection if untrusted data is concatenated into SQL statements, if raw query APIs are misused, or if a procedure constructs unsafe dynamic SQL internally.

Security depends on how queries are constructed and executed. Data values must be passed as parameters separate from SQL syntax. Elements that cannot be bound as parameters—such as table names, column names, sort directions, or SQL expression fragments—must be selected from an allowlist controlled by the application.

After this lesson, you will be able to:

- Explain why stored procedures and ORMs are not automatic guarantees against SQL injection.
- Identify dangerous dynamic SQL inside stored procedures.
- Use parameter binding for ORM queries and raw SQL.
- Allowlist column names, tables, sort directions, and non-bindable syntax elements.
- Distinguish SQL injection from authorization, tenant isolation, and business logic flaws.
- Test queries, database privileges, and procedure/ORM invocation paths in practice.

## 1. What Problems Do Stored Procedures and ORMs Solve?

Stored procedures are programs stored and executed inside the database. Applications invoke a procedure by name along with its parameters. When a procedure uses parameters properly and does not concatenate data into dynamic SQL, it can help centralize logic, control execution permissions, and reduce application-side query assembly.

ORMs (Object-Relational Mapping) map models and object relationships to database tables, columns, and queries. Parameterized ORM query APIs generally bind values automatically, reducing the need for manual SQL string concatenation.

Yet both technologies still have execution paths that can introduce data into SQL syntax:

- Stored procedures invoking `EXEC` or `EXECUTE IMMEDIATE` with SQL strings concatenated from parameters.
- ORMs providing raw SQL, native query, expression, or query builder APIs that accept raw SQL strings.
- Column names, table names, and `ORDER BY` clauses built from user input.
- Filters constructed by concatenating SQL conditions or fragments.
- Procedures or ORMs running with overly broad database privileges, increasing the impact of defects.

Therefore, review the final SQL statement and how values are passed, rather than relying solely on whether code uses an ORM or calls a stored procedure.

## 2. Parameter Binding Is the Boundary Between Data and Syntax

SQL injection occurs when untrusted data alters the structure of an SQL statement. The primary defense is using prepared statements or parameterized queries so the database receives the query syntax and parameter values separately.

Example parameterized query:

```sql
SELECT id, display_name
FROM users
WHERE account_id = @account_id;
```

The application binds `account_id` as a value. Even if the value contains quotes or strings resembling SQL syntax, the database still treats it strictly as parameter data.

Unsafe example:

```text
sql = "SELECT id FROM users WHERE account_id = '" + accountId + "'"
execute(sql)
```

Here `accountId` becomes part of the SQL statement before the database parses it. Manually escaping quotes or stripping a few characters is not a substitute for parameter binding; escaping rules can differ by database, encoding, SQL mode, and syntactic position.

Parameter binding protects values. It generally cannot replace table names, column names, keywords, operators, or sort directions. Those parts must come from fixed structures or allowlists.

## 3. Stored Procedures Can Still Contain SQL Injection

### 3.1. Procedures Using Parameters Safely

The following stored procedure accepts a value and uses it in a query condition:

```sql
CREATE PROCEDURE GetUserByEmail
    @email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT user_id, display_name
    FROM dbo.Users
    WHERE email = @email;
END;
```

The application invokes the procedure using parameter binding:

```text
command = database.createCommand("GetUserByEmail")
command.type = StoredProcedure
command.addParameter("@email", email)
execute(command)
```

The procedure name and parameter are passed separately from the data. The procedure uses `@email` directly in the comparison expression, so the value cannot alter the query syntax.

### 3.2. String-Concatenated Dynamic SQL Inside Procedures

A stored procedure may construct dynamic SQL by concatenating strings:

```sql
CREATE PROCEDURE SearchUsers
    @name NVARCHAR(200)
AS
BEGIN
    DECLARE @sql NVARCHAR(MAX);

    SET @sql = N'SELECT user_id, display_name FROM dbo.Users '
             + N'WHERE display_name = N''' + @name + N'''';

    EXEC(@sql);
END;
```

This pattern is dangerous: `@name` is concatenated into an SQL string, which is then parsed and executed. Stored procedures do not automatically sanitize data; the injection flaw still exists inside the database.

In SQL Server, if dynamic SQL is required, use `sp_executesql` and bind values:

```sql
CREATE PROCEDURE SearchUsers
    @name NVARCHAR(200)
AS
BEGIN
    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT user_id, display_name FROM dbo.Users '
      + N'WHERE display_name = @name';

    EXEC sys.sp_executesql
        @sql,
        N'@name NVARCHAR(200)',
        @name = @name;
END;
```

The dynamic SQL string contains a placeholder; the value `@name` is passed separately to `sp_executesql`. This keeps data separate from syntax. Procedure, table, and column names in the example are developer-defined constants.

### 3.3. Dynamic Identifiers Cannot Be Bound as Values

Some features must choose a sort column or a table based on report type. Parameter placeholders cannot substitute for identifiers in SQL:

```sql
-- Does not work as a bound value:
SELECT id, display_name FROM @tableName;
```

Do not work around this by concatenating user-sent names directly. Map external choices to fixed identifiers:

```sql
DECLARE @sortColumn SYSNAME;

SET @sortColumn = CASE @sortKey
    WHEN N'name' THEN N'display_name'
    WHEN N'created' THEN N'created_at'
    ELSE NULL
END;

IF @sortColumn IS NULL
    THROW 50001, 'Unsupported sort field', 1;

DECLARE @direction NVARCHAR(4) =
    CASE WHEN @sortDirection = N'desc' THEN N'DESC' ELSE N'ASC' END;

DECLARE @sql NVARCHAR(MAX) =
    N'SELECT user_id, display_name FROM dbo.Users ORDER BY '
    + QUOTENAME(@sortColumn) + N' ' + @direction;

EXEC sys.sp_executesql @sql;
```

In this example, the column is selected from a fixed list and quoted with `QUOTENAME`; the sort direction is chosen from two fixed values. Neither raw `sortKey` nor `sortDirection` enters the SQL. `QUOTENAME` assists with quoting identifiers in SQL Server but does not replace an allowlist; an allowlist is still needed to restrict which columns the feature permits.

## 4. ORMs Are Not Automatically Safe Across All APIs

### 4.1. Query APIs with Parameter Binding

ORMs typically provide query APIs based on models or expressions. Conceptual example:

```javascript
const users = await User.findAll({
  where: { email: request.query.email }
});
```

When the ORM builds a query with proper parameter binding, the `email` value is transmitted separately from the SQL statement. However, verify the behavior of the specific ORM and version in use; do not assume every method named `query`, `where`, or `literal` automatically binds safely.

### 4.2. Raw Queries Require Explicit Parameter Binding

Raw SQL can still be safe if the parameter-binding API is used properly:

```javascript
const rows = await db.query(
  "SELECT id, display_name FROM users WHERE email = :email",
  {
    replacements: { email: request.query.email },
    type: QueryTypes.SELECT
  }
);
```

This example follows the style of certain JavaScript ORMs. Placeholder syntax and binding mechanisms depend on the library; use the exact API supported by official documentation. Avoid building SQL strings via template literals or concatenating request data.

Unsafe example:

```javascript
const sql = `SELECT * FROM users WHERE email = '${request.query.email}'`;
const rows = await db.query(sql);
```

Here the ORM merely acts as a transport sending an SQL string to the database; it cannot guess which portion was meant to be bound data.

### 4.3. Raw Expression and Literal APIs

Many ORMs expose APIs such as `literal`, `raw`, `unsafe`, native queries, or custom expressions to represent SQL functions and complex fragments. These APIs typically inject developer-supplied SQL syntax directly into the query. If the contents of a literal are built from user data, injection risk remains.

Rules:

- Use `raw`/`literal` only for fixed SQL fragments in source code.
- Bind all data values separately.
- Never allow clients to send column names, operators, or SQL fragments directly.
- If structural selection is needed, map selections to enums or fixed metadata.
- Review custom helper functions to ensure they never concatenate data into SQL.

## 5. Sorts, Filters, Tables, and Columns Require Allowlists

The following cases generally cannot use parameter placeholders as direct substitutes:

- Table or schema names.
- Column names in `SELECT`, `GROUP BY`, or `ORDER BY`.
- `ASC`/`DESC` directions.
- SQL function names or operators.
- Dynamically constructed condition fragments, joins, or expressions.

The solution is mapping input values to fixed choices:

```javascript
const sortColumns = new Map([
  ["name", "display_name"],
  ["created", "created_at"],
  ["status", "account_status"]
]);

const sortColumn = sortColumns.get(request.query.sort);
if (!sortColumn) {
  throw new Error("Unsupported sort field");
}

const direction = request.query.direction === "desc" ? "DESC" : "ASC";

const rows = await db.query(
  `SELECT user_id, display_name FROM users ORDER BY ${sortColumn} ${direction}`
);
```

In this example, string interpolation contains only a column name retrieved from a fixed `Map` and a sort direction built from two constants. Never interpolate user-submitted values. If filter values are added, bind them via separate parameters.

Do not use plain objects as allowlists when user-controlled keys could match special properties; use `Map`, `Set`, or proper own-property checks. Allowlists must also reflect business permissions: a column may exist in the database yet still not be permitted for the current user to sort or filter by.

## 6. Common Ways ORMs Are Misused

| Code pattern | Risk | Proper handling |
| --- | --- | --- |
| Concatenating SQL strings in `query()` | Values can alter syntax | Use bind/replacements/parameter APIs |
| `literal(userInput)` or `raw(userInput)` | Directly injects SQL fragments | Use fixed literals only; bind values separately |
| Concatenating request column names into `ORDER BY` | Identifier injection or out-of-policy column access | Map enums to fixed identifiers |
| Building conditions via string `where` clauses | Syntax and data are mixed | Use parameterized expression builders |
| Using client-sent operators/filters | Clients can pick unexpected operators or structures | Allowlist fields and operators per schema |
| Using `LIKE` with arbitrary wildcards | Users can broaden search scope or cause heavy load | Bind parameters and escape wildcards if literal match is required |
| Bulk/raw update APIs without field checks | Updating unauthorized columns or mass assignment | Allowlist updatable fields and enforce permissions |
| Calling procedures with admin privileges | Procedure flaws have severe impact | Use least-privilege execution context and permissions |

Parameter binding prevents SQL syntax alteration; it does not automatically restrict business results, control updatable columns, or replace authorization.

## 7. LIKE, Wildcards, and Business Semantics

Parameterized queries protect SQL structure, yet they do not automatically make `%` and `_` literal search characters in `LIKE`. These two characters are wildcards under SQL semantics.

Example:

```sql
SELECT product_id, name
FROM Products
WHERE name LIKE @pattern;
```

If the application intends for users to search literal strings, escape wildcards per database rules and use an appropriate `ESCAPE` clause. If wildcards are intended to be supported, document the semantics clearly and bound search complexity to avoid overly expensive queries.

This is the distinction between SQL injection and search logic. Parameter binding keeps the query structure safe, while the application must still decide whether users are permitted to use wildcards.

## 8. Stored Procedures, Database Privileges, and Execution Context

Stored procedures can help enforce permissions when the database is configured appropriately. For example, an application might be granted `EXECUTE` only on specific procedures instead of direct read/write permissions on every table. However, that depends on ownership chaining, execution context, granted privileges, and how procedures access objects.

Audit the following:

- Does the procedure execute under caller rights or owner/other identity rights?
- Are `EXECUTE AS`, definer rights, or equivalent mechanisms enabled?
- Does the procedure contain dynamic SQL running in an elevated privilege context?
- Does the application have unnecessary `db_owner`, superuser, or DDL privileges?
- Does the procedure verify tenant, owner, and record-level permissions, or rely blindly on client-sent IDs?
- Can privileges be scoped down to least privilege by database role and specific procedure?

Permission to execute a procedure does not prove the end user is permitted to read or modify every record the procedure can access. The application must still authenticate users and enforce object/tenant-level authorization.

## 9. ORMs and Stored Procedures Do Not Replace Authorization

A fully parameterized query can still return data to the wrong person if authorization conditions are omitted. Example:

```sql
SELECT order_id, total
FROM Orders
WHERE order_id = @order_id;
```

This query may prevent SQL injection, yet without checking `tenant_id` or ownership, a user can access another tenant's order by changing `order_id`.

A more appropriate query binds both the resource identifier and the tenant from the authenticated session:

```sql
SELECT order_id, total
FROM Orders
WHERE order_id = @order_id
  AND tenant_id = @authenticated_tenant_id;
```

`@authenticated_tenant_id` must come from a server-verified identity/authorization context, never verbatim from the request body or query string. For systems using row-level security, configure and test database policies alongside procedure and ORM access paths.

## 10. Stored Procedures and ORMs Can Enable Second-Order Injection

Second-order SQL injection occurs when previously stored data is later used in a dynamic SQL statement in another request or background task. Data may have passed validation on write, but that validation does not make it safe to concatenate into SQL later.

Example flow:

1. A user saves a report name or filter value into the database.
2. A background task reads that value.
3. The task builds dynamic SQL by concatenating the stored value into the query.
4. The database parses and executes the new SQL string.

The data source may be a database, queue, configuration file, or admin table; whenever a value can be influenced by users, treat it as untrusted when placing it into SQL. Bind parameters at the point of query execution; do not rely on the data having been stored earlier or written by an ORM.

## 11. Logging and Query Errors

ORMs and database drivers can log SQL statements, parameters, or exceptions. Avoid letting logs expose passwords, tokens, personal data, or sensitive query parameter contents.

Principles:

- Do not enable full parameter logging in production without a data protection policy.
- Mask or strip sensitive values before logging.
- Use structured logging to separate query identifiers, duration, status, and correlation IDs.
- Never return detailed SQL errors, internal table names, stack traces, or query text to clients.
- Return generic error codes to users and keep bounded diagnostic details in access-controlled log systems.

Parameter binding does not automatically protect logs; bound values can still appear in traces, APM tools, or exception messages depending on driver configuration.

## 12. Testing Stored Procedures and ORMs

Testing must cover both how the application constructs queries and how the database executes procedures:

| Category | Case | Expected result |
| --- | --- | --- |
| Parameter binding | Values containing quotes, slashes, and SQL-like strings | Treated as data; query structure remains unchanged |
| Stored procedures | Parameters passed into static SQL conditions | Parameters are never concatenated into SQL strings |
| Dynamic SQL | Procedures using dynamic SQL for values | Placeholders and `sp_executesql`/equivalent bind APIs are used |
| Dynamic identifiers | Sort field or table chosen by client | Only values in the allowlist are accepted |
| ORM raw queries | Raw/native query APIs receiving request data | All values are bound separately |
| ORM literals | `literal`/`raw` invoked with input | No untrusted input inside SQL fragments |
| LIKE semantics | `%`, `_`, and escape characters | Results match the search contract without unintended expansion |
| Second-order | Previously stored values used in later queries | Parameters are still bound at the point of use |
| Authorization | Valid ID belonging to another user/tenant | No access to out-of-scope objects |
| Least privilege | Procedure or ORM exploited in a test environment | Database account holds no privileges beyond what is required |
| Logging | Queries with sensitive data | Logs/traces do not leak secrets or unnecessary PII |
| Error handling | SQL syntax or constraint failure | Client receives a generic error; details are controlled server-side |

Beyond unit tests, inspect the SQL generated by the ORM, enable safe query logging in test environments, and confirm the driver genuinely uses bind parameters. Test across target database engines and versions because syntax, procedure semantics, and identifier quoting differ among DBMSs.

## 13. Query Review Workflow

When reviewing a stored procedure or ORM query, ask in order:

1. Which values come from requests, databases, queues, or configuration that could be influenced by users?
2. Are those values bound as parameters or concatenated into SQL text?
3. Are there any non-bindable identifiers or syntax elements? Are they mapped via an allowlist?
4. Does the procedure construct dynamic SQL or invoke other procedures?
5. Does the ORM use raw queries, literals, expressions, or custom helpers?
6. Does the query enforce tenant/owner scoping and object permissions?
7. Do the database account and execution context follow least privilege?
8. Can the query, parameters, or exceptions leak data into logs or responses?
9. Do tests verify the final SQL, database behavior, and actual permissions?

Do not review solely by API name or annotations. A method named `safeQuery` can still concatenate strings; a procedure named `GetUserSecurely` can still contain dynamic SQL. Read the implementation, inspect how binding occurs, and confirm behavior with tests.

## 14. Implementation Review Checklist

- Are data values always bound as parameters across ORMs, drivers, and stored procedures?
- Do stored procedures contain dynamic SQL concatenating data? If so, do they use parameterized dynamic SQL?
- Are identifiers such as tables, columns, and sort directions selected from fixed allowlists?
- Have raw queries, native queries, `literal`, `raw`, and custom helpers been audited?
- Does the ORM produce true parameter binding for the exact driver and version in use?
- Are `LIKE` wildcards governed by documented semantics and limits?
- Is stored or queued data still treated as untrusted when building subsequent queries?
- Is owner/tenant authorization enforced independently of parameter binding?
- Do stored procedures and database accounts follow least privilege?
- Do logs, traces, and error responses redact sensitive data?
- Do tests cover dynamic SQL, identifiers, raw ORM APIs, second-order injection, and tenant isolation?

Stored procedures and ORMs are tools for organizing database access, not automatic security guarantees. Parameter binding keeps values separate from SQL syntax; allowlists control structural portions requiring dynamic selection; authorization and least privilege restrict accessible data. Inspect the entire query path—from application, ORM, and procedures to the database—to ensure every defense layer is genuinely enforced.
