# Concatenating User Input into Queries: The Anti-Pattern That Breaks Data and Syntax Boundaries

## 1. What Is the "Concatenating User Input into Queries" Anti-Pattern?

**Concatenating user input into queries** means placing untrusted data directly into **a query's source string** via string concatenation, string interpolation, format strings, or dynamic expression building without preserving the boundary between **values** and **control syntax**.

For example, an application takes `email` from an HTTP request and appends it directly into SQL:

```python
# ANTI-PATTERN — do not use in production systems.
email = request.json["email"]
sql = "SELECT id FROM users WHERE email = '" + email + "'"
cursor.execute(sql)
```

The problem **is not the plus operator itself**. It lies in request data becoming part of the **SQL source text** before the database parser receives the query. Quotes and characters meaningful in SQL syntax get interpreted as **command structure** instead of merely the contents of an email.

Instead, SQL text and data must travel along **two separate channels**:

```python
# CORRECT PATTERN — placeholder style depends on the DB driver.
email = request.json["email"]
cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
```

This illustrates the `%s` placeholder style used by some Python DB drivers, notably psycopg. Do **not** replace `%s` manually via string formatting; the driver binds the value through the appropriate API.

### Early Summary

**Input validation** and size bounds reduce malformed data; **parameterized queries** prevent values from being interpreted as SQL structure. The two complement each other rather than replacing one another.

In the **Injection Prevention** module, this anti-pattern extends beyond SQL: **NoSQL query operators, LDAP filters, XPath expressions, full-text query grammars, and dynamic query APIs** face the same issue when data enters control syntax.

## 2. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **user-supplied values** from **query structure** and trace data flow from untrusted sources to query sinks.
2. Explain why **concatenation, interpolation, context-unaware escaping, and blacklists** can introduce SQL injection.
3. Refactor string-concatenation examples into **prepared statements, bound parameters, and typed query builders** per specific API.
4. Handle components that **cannot be bound as values**: table/column names, `ORDER BY`, sort direction, operators, and certain SQL keywords.
5. Design special cases properly: `LIKE`, `IN` lists, dynamic filters, pagination, date ranges, and search grammars.
6. Detect query injection across **ORM raw interfaces, stored procedures, migration scripts, and second-order flows**.
7. Distinguish SQL injection from **NoSQL operator injection, LDAP filter injection, XPath injection, and query-language injection**.
8. Layer **authorization, tenant isolation, least-privilege DB roles, query budgets, and logging** to reduce impact.
9. Write **negative tests, property-based tests, integration tests, and code review checklists** to prevent regressions.

## 3. Data and Syntax Are Two Distinct Kinds of Input

A query consists of **structure** decided by the developer and **values** originating from the application/user:

```sql
SELECT id, email
FROM users
WHERE tenant_id = $1
  AND email = $2
ORDER BY created_at DESC
LIMIT $3;
```

Here:

| Component | Role | Should It Come Raw from Users? |
| --- | --- | --- |
| `SELECT`, `FROM`, `WHERE`, `ORDER BY` | SQL grammar | No |
| `users`, `email`, `created_at` | Application-decided identifiers | Not raw; map from allowlist |
| `tenant_id` filter | Authorization condition | Required from trusted auth context |
| `$1`, `$2`, `$3` | PostgreSQL-style value placeholders | Can bind validated data |
| `DESC` | SQL keyword/sort direction | Select from enum/allowlist |
| Email value | Plain data | Bind via driver |
| Limit value | Numeric parameter | Range-check and bind if driver/dialect supports |

**Prepared statements** let the database/driver treat values strictly as **values**, without reparsing them as part of SQL grammar. That matters even when values contain quotes, whitespace, comment markers, or special Unicode characters.

### Warning About Placeholders

No single placeholder syntax works across all drivers:

- PostgreSQL `pg`: `$1`, `$2`.
- Python psycopg: typically `%s` or named placeholders.
- Java JDBC: `?` with 1-based indexing.
- Go `database/sql`: driver-dependent, e.g., PostgreSQL `$1`, SQLite `?`.
- Microsoft SQL Server with `SqlParameter`: `@name`.
- Some ORMs provide their own binding APIs.

**Do not copy SQL placeholders across frameworks without checking driver semantics.**

## 4. Trust Boundaries: Source -> Transformation -> Query Sink

A sound analysis traces **where data originates** and **when it becomes query source**.

```mermaid
flowchart TD
    U["User / webhook / file / queue / database-stored text"] --> V["Type/schema/domain validation"]
    V --> A["Authenticated principal + resource authorization"]
    A --> B{"Is data a value or SQL structure?"}
    B -->|"Value"| P["Bind via driver / query builder parameters"]
    B -->|"Identifier / operator / direction"| W["Select from trusted allowlist mapping"]
    P --> S["Trusted query template / AST"]
    W --> S
    S --> D["Database parser + execution"]
    D --> O["Bounded, authorized result"]
    U -.-> X["ANTI-PATTERN: raw string interpolation"]
    X -.-> D
```

### Commonly Overlooked Untrusted Sources

- Query params, form fields, JSON bodies.
- Cookies, headers, search text, and uploaded filenames.
- Queue/webhook payloads from integrated systems.
- Emails, chat messages, comments, and file contents.
- Values **already stored in the database** that originally came from users.
- Tool outputs, LLM-generated query strings, or report template inputs.
- Per-tenant configurations editable by the tenant itself.

**"Came from the database" does not mean trusted SQL syntax.** The database may simply hold a string a user entered last week; concatenating it into a dynamic query later creates **second-order injection**.

### What Is a Query Sink?

A *sink* is any API/component interpreting source as a query language, for example:

- `connection.query(sqlText)`, `cursor.execute(sqlText)`, or `Statement.executeQuery(sqlText)`.
- ORM `rawQuery`/`createNativeQuery`/`literal`/unsafe raw queries.
- Stored procedures executing dynamic SQL source.
- MongoDB/NoSQL APIs accepting caller-provided operator objects/expressions.
- LDAP filter searches and XPath evaluations.
- Lucene/query-string/full-text parsers.

During review, do not grep only for `execute`; inspect **which APIs build grammar from data** along with surrounding wrappers/service helpers.

## 5. Why Does String Concatenation Create Injection Vulnerabilities?

### A Manipulable Query

```js
// ANTI-PATTERN: query text is built using user data.
const email = req.body.email;
const sql =
  "SELECT id FROM users WHERE email = '" + email + "'";
const result = await db.query(sql);
```

Suppose a user submits a valid email with an apostrophe, like `o'reilly@example.invalid`. The SQL string can fail with a **syntax error** because the inner quote alters the string literal boundary. From there, an attacker can inject tokens carrying syntactic meaning in SQL grammar.

**Exact failure point:** the application constructs a **complete SQL source string** before handing it to the database. The database parser **has no metadata** distinguishing which parts are user data meant strictly as values.

### A Harmless Test Suffices to Prove the Boundary

Instead of trying destructive payloads, you can pass:

```text
email = o'reilly@example.invalid
```

With string concatenation, the query fails. With a prepared statement, the value travels intact as an **email string**, and the database does not parse that quote as SQL structure. **Query validity** must not depend on valid characters inside values.

### Consequences Can Go Beyond Syntax Errors

If dynamic source is controllable—depending on driver, SQL grammar, database role, statement type, and permissions—the application may suffer:

- Access to rows outside intended filters or tenants.
- Modification/deletion of records outside authorized objects.
- Bypassing certain query checks.
- Expensive queries causing resource/DB DoS.
- Data inference via errors/timing/response differences.
- In overprivileged environments, impact on schema, metadata, or sensitive DB functions.

**Do not claim every SQLi allows multi-statement execution or OS commands.** That depends on DB engine/driver/settings/privileges; the proper defense is **preventing data from becoming query grammar**.

## 6. Distinguishing Validation, Parameterization, and Authorization

All three layers are needed, solving different problems:

| Layer | Question | Implementation |
| --- | --- | --- |
| **Validation** | Does data match type/range/format? | JSON schema, email length, enum, numeric bounds |
| **Parameterization** | Can values turn into SQL syntax? | Driver binds, prepared statements, typed parameters |
| **Authorization** | Is the user allowed to read/modify this resource? | Trusted tenant/user scope, object ACL, DB role/RLS |

### A Bound Query Still Violates Authorization

```sql
-- Properly bound, but missing tenant/ownership filter:
SELECT id, email FROM users WHERE email = $1;
```

Suppose user A should only view tenant A records. A prepared statement prevents injection, yet the query can still read tenant B's record if the application fails to enforce scope.

### A Query with a Tenant Filter Remains Dangerous If Source Is Concatenated

```python
# ANTI-PATTERN: tenant_id comes from auth context, yet email is still concatenated into SQL source.
sql = (
    "SELECT id FROM users WHERE tenant_id = "
    + str(current_tenant_id)
    + " AND email = '" + request_email + "'"
)
```

Having one server-generated filter **does not rescue** raw user input concatenated into the same query grammar. The fix is to **bind both the tenant value and email value**.

### Keep Tenant ID Strictly in Trusted Context

Never take `tenant_id` from a raw query param and assume authorization just because it is a valid integer. Tenant/owner identity must be resolved from the **authenticated principal and policy**, then bound into the query.

## 7. Common Dangerous Forms of Data Concatenation

More than just `+`:

| Pattern | Conceptual Example | Problem |
| --- | --- | --- |
| String concatenation | `"WHERE id = " + id` | Value becomes grammar |
| Template interpolation | Backtick/string template inserting `id` | Equivalent to concatenation unless the API binds automatically |
| Format string | `"WHERE x = '{}'".format(x)` | Escaping/binding not handled by driver |
| ORM raw SQL | `queryRawUnsafe(rawSql)` | Bypasses binding abstraction |
| Manual SQL escaping | Replacing quotes or blacklisting a few tokens | Fails across dialects/contexts/encodings |
| Dynamic identifier | `"ORDER BY " + sortField` | Identifiers cannot be bound as values |
| Dynamic filter operator | `"WHERE price " + op + " ?"` | `op` is grammar, not a value |
| SQL fragments from DB | Reading stored `whereClause` and concatenating | Second-order injection |
| Query builder `literal` | Raw fragment instead of typed AST | Structure controlled by input |
| Raw JSON NoSQL query | Passing request JSON as DB filter object | User selects operator/query grammar |

### A Note on Template Strings

Not every `${value}` is unsafe. **Tagged SQL templates** in some ORMs bind interpolated values automatically, whereas ordinary JS template strings just build text. Verify the **exact API** and where interpolation happens:

```js
// Unsafe: plain template string -> raw SQL text.
const sql = `SELECT id FROM users WHERE email = '${email}'`;
await db.query(sql);

// Safe: node-postgres placeholder + value array.
await db.query(
  "SELECT id FROM users WHERE email = $1",
  [email]
);
```

**Review question:** *Is the value passed to the driver as a separate parameter, or rendered into text before the SQL parser receives the query?*

## 8. What Does SQL Parameter Binding Do and Not Do?

**Binding** lets the database/driver keep a value as a **typed data value**. Example:

```sql
SELECT id, email
FROM users
WHERE tenant_id = $1
  AND email = $2;
```

The application then supplies a **value array/tuple** to the driver. Do not manually wrap `$2` in quotes; the driver handles appropriate serialization/escaping/protocol encoding.

### Mechanisms Vary

- Server-side prepared statements use a prepared execution protocol/handle.
- Some drivers perform client-side parameter handling or emulated prepares.
- ORMs/query builders generate parameter placeholders and bind underneath.

**Do not skip checking details merely because an API says "prepared."** Ensure the driver treats values as data rather than assembling raw literals via unsafe string formatting.

### What Binding Does Not Solve

1. **Table/column names, sort directions, and SQL keywords** are not value placeholders.
2. **Whether the user may read that record** remains authorization's job.
3. **Input length, filter counts, and query cost** still need budgets.
4. **`LIKE` wildcard semantics** are not automatically escaped simply by binding.
5. **Full-text query operators** inside a string may still be interpreted by a language-specific parser.
6. **Output rendering** needs contextual encoding when query results go into HTML/CSV/URLs.
7. **DB driver/ORM configs** still require updates, restricted privileges, and testing.

**Rule:** *bind values; allowlist structure; authorize resources; bound execution cost.*

## 9. Node.js with PostgreSQL `pg`: Avoid Template Interpolation

### Wrong: SQL Source Depends on Request Body

```js
// ANTI-PATTERN: do not use.
async function findUserUnsafe(pool, req) {
  const email = req.body.email;
  const sql =
    "SELECT id FROM users WHERE email = '" + email + "'";
  return pool.query(sql);
}
```

### Right: Query Text and Values Separated

```js
async function findUser(pool, principal, email) {
  if (typeof email !== "string" || email.length > 320) {
    throw new Error("INVALID_EMAIL");
  }
  const { rows } = await pool.query(
    `SELECT id, email
     FROM users
     WHERE tenant_id = $1
       AND email = $2
     LIMIT 1`,
    [principal.tenantId, email]
  );
  return rows[0] ?? null;
}
```

In `node-postgres`, `$1`/`$2` are placeholders; the second argument array holds **bound values**. `principal.tenantId` must come from the authenticated context. Input is never used to construct SQL text.

### Additional Checks

- `pool.query` with SQL text containing raw `email` **does not** become safe merely by running through a connection pool.
- When using `client.query({ text, values, name })` to reuse prepared statements, keep SQL structure and types consistent.
- Never place a table/column name in a placeholder expecting the driver to treat it as an identifier; `FROM $1` does not select table names.
- Apply query/statement timeouts per workload and quotas on input length/list size.
- Do not log full values when PII is present; log query template ID, duration, affected row count, and error class instead.

## 10. Python psycopg 3: `execute(sql, params)` Instead of f-Strings

### Wrong

```python
# ANTI-PATTERN
sql = f"SELECT id FROM users WHERE email = '{request_email}'"
cur.execute(sql)
```

### Right

```python
def find_user(connection, tenant_id: str, email: str):
    if not isinstance(email, str) or len(email) > 320:
        raise ValueError("INVALID_EMAIL")
    with connection.cursor() as cur:
        cur.execute(
            """SELECT id, email
               FROM users
               WHERE tenant_id = %s
                 AND email = %s
               LIMIT 1""",
            (tenant_id, email),
        )
        return cur.fetchone()
```

### Common Mistakes in psycopg

```python
# DO NOT do this: Python formatting finishes SQL text.
# cur.execute("SELECT ... WHERE email = '%s'" % email)

# DO NOT wrap `%s` in quotes inside SQL source.
# cur.execute("SELECT ... WHERE email = '%s'", (email,))

# RIGHT: unquoted `%s` and a trailing comma for a one-element tuple.
cur.execute("SELECT id FROM users WHERE email = %s", (email,))
```

If **dynamic identifiers** are required in psycopg 3, use `psycopg.sql.Identifier` with **trusted/allowlisted identifier names**; `sql.Identifier` does not grant permission to pick arbitrary tables from users.

```python
from psycopg import sql

SORT_COLUMNS = {
    "created": "created_at",
    "email": "email",
}

def list_users(cur, tenant_id, sort_key):
    col = SORT_COLUMNS.get(sort_key)
    if col is None:
        raise ValueError("INVALID_SORT_FIELD")
    query = sql.SQL(
        "SELECT id, email FROM users WHERE tenant_id = %s "
        "ORDER BY {} ASC LIMIT %s"
    ).format(sql.Identifier(col))
    cur.execute(query, (tenant_id, 50))
    return cur.fetchall()
```

**Distinction:** `sql.Identifier` quotes identifiers properly for the dialect; the **allowlist** decides which identifiers are allowed. Neither replaces the other.

## 11. Java/JDBC: `PreparedStatement` Instead of `Statement`

### Wrong

```java
// ANTI-PATTERN — never concatenate input into SQL source.
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement stmt = connection.createStatement();
ResultSet rows = stmt.executeQuery(sql);
```

### Right

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class UserQueries {
    public static Long findUserId(
        Connection connection, String tenantId, String email
    ) throws SQLException {
        if (email == null || email.length() > 320) {
            throw new IllegalArgumentException("INVALID_EMAIL");
        }

        String sql = """
            SELECT id
            FROM users
            WHERE tenant_id = ? AND email = ?
            """;

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, email);
            statement.setMaxRows(1);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getLong(1) : null;
            }
        }
    }
}
```

### Important Caveat

`PreparedStatement` is only safe when the **SQL template is fixed** and all untrusted values are bound. The following remains an anti-pattern:

```java
// Wrong: preparing the statement after concatenating input into source.
PreparedStatement statement = connection.prepareStatement(
    "SELECT id FROM users WHERE email = '" + email + "'"
);
```

The API name does not determine safety; **data flow prior to calling the API** is what must be checked.

Java `String.length()` counts UTF-16 code units, not UTF-8 bytes or grapheme clusters. The 320 limit above is an illustrative contract; production requires validation matching actual storage goals.

## 12. C#/.NET: `SqlParameter`, EF Core, and Parameterized Interpolation

### Safe ADO.NET

```csharp
using Microsoft.Data.SqlClient;

async Task<long?> FindUserIdAsync(
    SqlConnection connection,
    string tenantId,
    string email,
    CancellationToken cancellationToken)
{
    const string sql = """
        SELECT TOP (1) id
        FROM dbo.users
        WHERE tenant_id = @tenantId AND email = @email
        """;

    using var command = new SqlCommand(sql, connection);
    command.Parameters.Add("@tenantId",
        System.Data.SqlDbType.NVarChar, 64).Value = tenantId;
    command.Parameters.Add("@email",
        System.Data.SqlDbType.NVarChar, 320).Value = email;

    object? result = await command.ExecuteScalarAsync(cancellationToken);
    if (result is null || result is DBNull)
        return null;
    return Convert.ToInt64(result);
}
```

This is a **SQL Server** example using `@tenantId`, `@email`. On other RDBMS/providers, syntax, parameter types, and schemas must follow the real dialect. Choosing explicit types/lengths also avoids implicit conversions or query-plan issues, and should align with the DB schema.

### EF Core: Different APIs, Different Semantics

```csharp
// Safe: LINQ builds a query expression tree and the provider binds values.
var rows = await db.Users
    .Where(u => u.TenantId == tenantId && u.Email == email)
    .Select(u => new { u.Id, u.Email })
    .Take(1)
    .ToListAsync(cancellationToken);

// Safe when using EF Core's FormattableString API directly.
var rows2 = await db.Users
    .FromSqlInterpolated(
        $"SELECT * FROM dbo.users WHERE tenant_id = {tenantId} AND email = {email}"
    )
    .ToListAsync(cancellationToken);
```

**Caution:** `FromSqlInterpolated` binds parameters for interpolated **values**. If the expression is first formatted into a plain `string` or passed to a raw non-binding API, the boundary is lost.

```csharp
// ANTI-PATTERN: interpolated SQL becomes a raw string before execution.
string unsafeSql =
    $"SELECT * FROM dbo.users WHERE email = '{email}'";
var rows = await db.Users.FromSqlRaw(unsafeSql).ToListAsync();
```

Even `FromSqlInterpolated` cannot bind column/table names as values; dynamic structure needs allowlist mapping.

## 13. Go `database/sql`: Placeholders Depend on the Driver

```go
package store

import (
    "context"
    "database/sql"
    "errors"
)

func FindUserID(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    email string,
) (int64, error) {
    if len(email) == 0 || len(email) > 320 {
        return 0, errors.New("invalid email")
    }

    var id int64
    err := db.QueryRowContext(
        ctx,
        `SELECT id FROM users
         WHERE tenant_id = $1 AND email = $2`,
        tenantID, email,
    ).Scan(&id)
    return id, err
}
```

This uses **PostgreSQL-style** placeholders. `database/sql` specifies the argument-passing API; the **driver** determines placeholder syntax. SQLite may use `?`, SQL Server differs; do not assume you can switch DB types merely by swapping imports.

### Common Anti-Patterns

```go
// ANTI-PATTERN
// query := fmt.Sprintf("SELECT id FROM users WHERE email = '%s'", email)
// db.QueryRowContext(ctx, query)

// RIGHT: static SQL text + args, matching the DB driver.
row := db.QueryRowContext(
    ctx,
    "SELECT id FROM users WHERE email = $1",
    email,
)
_ = row
```

Go's `len(email)` counts **UTF-8 bytes**, not automatically code points. For deadlines, callers pass a `context.Context` with timeout; the query driver must support cancellation and the DB still needs server-side statement/resource budgets per policy.

## 14. PHP PDO: `prepare` and `execute`, Not Manual Quoting

```php
<?php
function findUser(PDO $pdo, string $tenantId, string $email): ?array
{
    if (strlen($email) > 320) {
        throw new InvalidArgumentException('INVALID_EMAIL');
    }
    $stmt = $pdo->prepare(
        'SELECT id, email FROM users ' .
        'WHERE tenant_id = :tenant_id AND email = :email LIMIT 1'
    );
    $stmt->execute([
        ':tenant_id' => $tenantId,
        ':email' => $email,
    ]);
    $row = $stmt->fetch(PDO::FETCH_ASSOC);
    return $row === false ? null : $row;
}
?>
```

**Note:** PDO supports multiple drivers; **emulated prepares** behave differently from native server prepares. When auditing, verify the driver, how parameter binding executes, and where SQL text is still built raw.

`PDO::quote` or manually adding quotes is not a primary strategy; use **parameters** for values. Also, parameterization does not replace **tenant authorization** or query result limits.

## 15. ORMs Do Not Automatically Fix Raw Query Interpolation

ORMs typically build expression/AST queries with parameterization. However, many ORMs also provide **escape hatches** for writing raw SQL text directly.

| Framework | Common Safe Pattern | Dangerous Area to Review |
| --- | --- | --- |
| Prisma | Typed `findMany`/`where`; tagged `$queryRaw` per semantics | `$queryRawUnsafe`, manual raw query construction |
| TypeORM | Repository/QueryBuilder with parameters | Interpolated `query(sql)`, raw fragments |
| Sequelize | `where` objects, `bind`/replacements per docs | `literal` receiving user-controlled text |
| SQLAlchemy | Expression API, `text(...)` + `bindparams` | f-string inside `text`, user-supplied `literal_column` |
| Hibernate/JPA | JPQL named parameters, Criteria API | `createNativeQuery` with concatenated input, dynamic HQL source |
| EF Core | LINQ, `FromSqlInterpolated` | `FromSqlRaw` receiving formatted strings |
| Django ORM | `filter`/`exclude`, safe annotations | `raw`/`extra`/`RawSQL` with input in source |
| GORM | Structured `Where("x = ?", value)` | `Raw(fmt.Sprintf(...))` and raw clauses |
| Laravel | Query builder/parameter binding | `DB::raw` with raw input |

### Key Review Heuristic

Seeing `$queryRaw`, `query()`, or `text()` **is not enough to declare vulnerability**. Determine:

1. Is the source text a constant/trusted template?
2. Are user values passed through the binding API?
3. Are identifiers/operators selected from a whitelist?
4. Does any wrapper format values into strings **before** calling the binding API?
5. Are there tests asserting SQL structure invariance when inputs contain quotes, Unicode, or delimiters?

**Misusing an ORM call still creates query injection even when the ORM itself has no CVE.**

## 16. Prisma: Tagged Templates Differ from Raw Strings

### Correct Pattern

```ts
const rows = await prisma.$queryRaw`
  SELECT id, email
  FROM users
  WHERE tenant_id = ${tenantId}
    AND email = ${email}
`;
```

In Prisma's **tagged template `$queryRaw`**, interpolated **values** are handled as parameters. That **differs** from constructing a plain string:

```ts
// ANTI-PATTERN: building complete SQL text, then calling the unsafe raw API.
const rawSql =
  "SELECT id FROM users WHERE email = '" + email + "'";
const rows = await prisma.$queryRawUnsafe(rawSql);
```

### A Trap: Template Values Do Not Become Identifiers

```ts
// DO NOT use tagged value placeholders to select user-supplied table/column names.
// const rows = await prisma.$queryRaw`SELECT * FROM ${tableName}`;
```

If business logic must select among a few tables/columns, define explicit **query branches/query constants** or map from a server-side allowlist rather than inserting user-supplied raw text into query source.

### When Dynamic SQL Fragments Are Needed

Prisma and other ORMs have helpers for trusted SQL fragments; do **not** construct trusted fragments from arbitrary user strings. Review `Prisma.raw`, literal/raw helpers, and dynamic fragment composition for your library version; allow only code-selected literals/identifiers.

## 17. SQLAlchemy and TypeORM: Distinguishing Expression APIs from Raw Strings

### Python SQLAlchemy

```python
from sqlalchemy import select

def users_by_email(session, user_table, tenant_id, email):
    statement = (
        select(user_table.c.id, user_table.c.email)
        .where(user_table.c.tenant_id == tenant_id)
        .where(user_table.c.email == email)
        .limit(1)
    )
    return session.execute(statement).first()
```

Here SQLAlchemy builds a **SQL expression tree** and binds values accordingly. When raw SQL text must be written:

```python
from sqlalchemy import text

statement = text(
    "SELECT id FROM users WHERE tenant_id = :tenant AND email = :email"
)
row = session.execute(
    statement,
    {"tenant": tenant_id, "email": email},
).first()
```

**Wrong:** `text(f"SELECT ... WHERE email = '{email}'")`. Wrapping an already value-interpolated f-string in `text()` **does not convert the value back into a parameter**.

### TypeORM QueryBuilder

```ts
const users = await repository
  .createQueryBuilder("u")
  .where("u.tenantId = :tenantId", { tenantId })
  .andWhere("u.email = :email", { email })
  .limit(1)
  .getMany();
```

This is named parameter binding in QueryBuilder. **Wrong** if `email` is concatenated directly into the predicate:

```ts
// ANTI-PATTERN
queryBuilder.where("u.email = '" + email + "'");
```

### Scope Caveat

These examples assume entities, columns, and tenant authorization are established. QueryBuilder does not automatically block **users choosing unrestricted relations/tables**, and ORMs do not replace row-level authorization, database permissions, or query cost limits.

## 18. Dynamic Table/Column Identifiers: Do Not Bind as Values

A user wants to pick a sort field or a report configures column names. SQL parameters cannot be assumed to replace identifier names:

```sql
-- Wrong idea: $1 is a bound value, not a column name for the parser.
SELECT id, email FROM users ORDER BY $1;
```

In some dialects, `ORDER BY $1` may be interpreted as sorting by a **constant parameter**; it will not dynamically become the column name sent by the user. Thus, even without injection, the result is **semantically wrong**.

### Correct Pattern: Mapping UI Names to Constant SQL Identifiers

```js
const SORT_COLUMN_SQL = Object.freeze({
  created: "created_at",
  email: "email",
  name: "display_name",
});

function selectSortColumn(userChoice) {
  if (
    typeof userChoice !== "string" ||
    !Object.hasOwn(SORT_COLUMN_SQL, userChoice)
  ) {
    throw new Error("INVALID_SORT_FIELD");
  }
  return SORT_COLUMN_SQL[userChoice];
}

const column = selectSortColumn(req.query.sortBy);
const sql =
  "SELECT id, email FROM users WHERE tenant_id = $1 ORDER BY " +
  column +
  " ASC LIMIT $2";
const rows = await pool.query(sql, [principal.tenantId, 50]);
```

In this example, string concatenation occurs, yet **the concatenated part comes from a constant in an application-defined mapping**. **No raw user input flows into SQL syntax.** That distinction separates safe query construction from the anti-pattern.

### When Identifiers Must Be Quoted

A SQL composition library such as psycopg `sql.Identifier` or an ORM identifier API can **quote identifiers per dialect**. Yet correct quoting does not imply permission to use that identifier. Letting a user select a secret-bearing column—even properly quoted—still violates authorization.

### Never Allow Users to Pick Arbitrary Schemas or Tables

If the product only exposes `orders` and `invoices`, use an allowlist per **business operation**. Do not expose `{"table":"any_table"}` and rely on identifier escaping to claim safety.

## 19. `ORDER BY`: Both Column and Sort Direction Are Structure

A common anti-pattern:

```js
// ANTI-PATTERN
const sql = "SELECT * FROM orders ORDER BY " +
  req.query.sortField + " " + req.query.sortDirection;
```

The issue is **two client fields controlling SQL grammar**. Both column, sort direction, and sometimes null ordering/collation must be controlled.

### Safe Pattern

```js
const ORDER_BY = {
  created: "created_at",
  total: "total_amount",
  status: "status",
};
const DIRECTIONS = { asc: "ASC", desc: "DESC" };

function getOrderParts(sortBy, direction) {
  if (!Object.hasOwn(ORDER_BY, sortBy) ||
      !Object.hasOwn(DIRECTIONS, direction)) {
    throw new Error("INVALID_SORT");
  }
  return [ORDER_BY[sortBy], DIRECTIONS[direction]];
}

const [column, direction] = getOrderParts(
  req.query.sortBy, req.query.direction
);
const sql =
  "SELECT id, total_amount FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + column + " " + direction + " LIMIT $2";
const result = await pool.query(sql, [principal.tenantId, 100]);
```

### Performance Also Matters

Sorting on an expensive expression or unindexed column can cause DoS even without SQLi. Business allowlists should reflect **workload-approved orderings**, query plans/bounds, and size limits—not just identifier names.

### Watch Out for Enum Expansion

If a developer later adds `sortBy=rawSql` or maps a key to a tenant-editable config value, the "trusted constants mapping" assumption breaks. Review the **provenance of mapping values** and protect configs from untrusted mutation.

## 20. Dynamic Filter Operators: Select from an Enum, Do Not Concatenate Raw Symbols

A search API needs to let users choose `>=`, `<=`, or `=`. Operators are **syntax**, not text values to bind.

### Wrong

```python
# ANTI-PATTERN
sql_text = "SELECT * FROM products WHERE price " + request_op + " %s"
cursor.execute(sql_text, (price,))
```

### Right with Allowlist

```python
OPS = {
    "at_least": ">=",
    "at_most": "<=",
    "exact": "=",
}

def products_by_price(cursor, tenant_id, op_key, price):
    operator = OPS.get(op_key)
    if operator is None:
        raise ValueError("INVALID_OPERATOR")
    if not isinstance(price, (int, float)) or isinstance(price, bool):
        raise ValueError("INVALID_PRICE")

    query = (
        "SELECT id, price FROM products "
        "WHERE tenant_id = %s AND price " + operator + " %s "
        "LIMIT %s"
    )
    cursor.execute(query, (tenant_id, price, 100))
    return cursor.fetchall()
```

### Numeric Semantics Considerations

The example illustrates the source/structure boundary, whereas real financial systems should use **proper decimal/numeric types** with range and precision limits; Python floats suffer from decimal representation issues. Validate negative values, NaN, infinity, and numeric parser behavior per business contract.

**No need to invent an arbitrary SQL DSL** just because users need three operators. For small sets of variants, writing three fixed query branches is simpler, easier to review, and easier to test.

## 21. `IN` Lists: Limit Element Count and Bind Each Value

An API taking multiple IDs can fail when built as:

```python
# ANTI-PATTERN: data becomes SQL source.
sql_text = "SELECT * FROM orders WHERE id IN (" + ",".join(ids) + ")"
cursor.execute(sql_text)
```

### PostgreSQL: Bind an Array Value with `ANY`

```python
def find_orders(cursor, tenant_id: str, ids: list[int]):
    if not isinstance(ids, list) or len(ids) > 100:
        raise ValueError("INVALID_ID_COUNT")
    if any(type(item) is not int or item <= 0 for item in ids):
        raise ValueError("INVALID_ID")
    if not ids:
        return []

    cursor.execute(
        """SELECT id, status
           FROM orders
           WHERE tenant_id = %s
             AND id = ANY(%s::bigint[])""",
        (tenant_id, ids),
    )
    return cursor.fetchall()
```

`ANY(%s::bigint[])` is **PostgreSQL-specific** and must be supported properly by the driver. Engines/drivers that do not support binding an entire array as one parameter may require a controlled helper expanding `(?, ?, ...)` placeholders.

### List Size Must Be Bounded

Binding values stops query source injection, yet a request with millions of IDs can still cause **memory, network, parse, plan, and execution DoS**. Enforce max items, deduplicate if domain rules allow, apply rate/tenant quotas, and set query timeouts.

### Empty List Semantics

Do not turn an empty list into `IN ()` if the dialect forbids it. Decide per business rules: return zero results, reject empty requests, or use an explicit query branch. **Never** use an always-true fallback that accidentally drops the filter.

## 22. `LIKE`: Parameterization Prevents SQLi, Not Wildcard Logic

A name-search query using `LIKE` commonly faces two issues:

1. **SQL injection:** input concatenated into SQL source.
2. **Pattern manipulation:** `%` and `_` inside input interpreted by SQL LIKE as wildcards.

**Binding only solves the first issue.** If the product intends a **literal substring search**, escape wildcard characters per dialect and apply `ESCAPE` properly.

### PostgreSQL/Python: Literal Substring Search

```python
def escape_like_literal(value: str) -> str:
    # Use '!' as escape char; escape ! first, then % and _.
    return (
        value.replace("!", "!!")
             .replace("%", "!%")
             .replace("_", "!_")
    )

def search_names(cur, tenant_id: str, user_text: str):
    if not isinstance(user_text, str) or len(user_text) > 128:
        raise ValueError("INVALID_QUERY")
    pattern = "%" + escape_like_literal(user_text) + "%"
    cur.execute(
        """SELECT id, name
           FROM users
           WHERE tenant_id = %s
             AND name LIKE %s ESCAPE '!'
           ORDER BY id
           LIMIT %s""",
        (tenant_id, pattern, 50),
    )
    return cur.fetchall()
```

**Verify `LIKE ... ESCAPE '!'` against the actual dialect/driver.** Using a non-backslash escape char avoids dependence on SQL string literal backslash configuration, yet each engine has its own quirks and limits; do not apply identically to SQL Server, SQLite, or MySQL without testing. If the application intentionally offers wildcard search, define and bound a dedicated pattern grammar.

### SQL Injection vs Search Semantics

Entering `%` may match many records if unescaped, yet that **does not prove SQL injection**; it is a **search behavior/authorization/performance policy** issue. Likewise, escaping `%` does not replace parameterization for SQL grammar.

## 23. Pagination, Bounds, and Query Cost

A user-supplied `LIMIT` must be parsed into a range-checked integer before binding. Overly deep `OFFSET` or sorting unindexed columns can cause query DoS without injection.

```ts
function validatePageSize(value: unknown): number {
  if (!Number.isInteger(value) || value < 1 || value > 100) {
    throw new Error("PAGE_SIZE_OUT_OF_RANGE");
  }
  return value;
}

const pageSize = validatePageSize(req.body.pageSize);
const rows = await pool.query(
  "SELECT id, created_at FROM orders " +
  "WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2",
  [principal.tenantId, pageSize]
);
```

For stable pagination, consider **keyset/cursor pagination** and indexing aligned with access patterns. Authorization filters always derive from the principal, never a raw request tenant ID.

### Large Outputs Also Consume Resources

`LIMIT 100` does not cap bytes if each row carries large JSON/blobs. Use projection, max output bytes, response streaming, and bounded serialization per workload as complementary **DoS mitigation** alongside anti-SQLi.

## 24. Optional Filters: Build AST/Conditions Instead of User-Written Query Fragments

A search form may allow optional email, status, created-after, and sort. Never let clients submit `whereClause` or raw SQL fragments.

### PostgreSQL/Node: Building Conditions from Trusted Constants

```js
function buildOrderSearch(principal, filters) {
  const conditions = ["tenant_id = $1"];
  const values = [principal.tenantId];

  if (filters.status !== undefined) {
    if (!["OPEN", "PAID", "CANCELLED"].includes(filters.status)) {
      throw new Error("INVALID_STATUS");
    }
    values.push(filters.status);
    conditions.push("status = $" + values.length);
  }

  if (filters.after !== undefined) {
    // Application must validate ISO date/time semantics before binding.
    const parsed = new Date(filters.after);
    if (!Number.isFinite(parsed.getTime())) {
      throw new Error("INVALID_DATE");
    }
    values.push(parsed);
    conditions.push("created_at >= $" + values.length);
  }

  const text =
    "SELECT id, status, created_at FROM orders WHERE " +
    conditions.join(" AND ") +
    " ORDER BY created_at DESC LIMIT 100";
  return { text, values };
}
```

Here, query text **is assembled solely from code-owned constant strings**, while status/date/tenant live in `values`. This is **safe dynamic SQL composition** when business structure is tightly bounded.

### Additional Required Checks

- Strict schema: unknown fields rejected, no arbitrary nested filters.
- Query condition counts, string lengths, timestamp bounds.
- Tenant authorization and DB role privileges.
- Timeouts, indexes, and result-size budgets.
- Tests proving request values never appear in query source.

### Never Accept "Clean SQL Fragments" from Clients

An API accepting `{"where":"status='OPEN'"}` is dangerous even with server-side length limits. If a rich filter language is needed, build a **typed DSL/AST** and compile via allowlisted operators/fields; never accept arbitrary SQL syntax.

## 25. Stored Procedures: Stored Does Not Mean Parameterized

Stored procedures can encapsulate DB logic, yet they **do not inherently prevent injection**. A procedure accepting user input and concatenating it into SQL source suffers the exact same flaw.

### PostgreSQL PL/pgSQL: Value Parameters in Dynamic SQL

```sql
-- ANTI-PATTERN (illustrative): concatenating email into SQL literal.
-- EXECUTE 'SELECT id FROM users WHERE email = ''' || p_email || '''';

-- Safe pattern when dynamic SQL is genuinely needed:
CREATE OR REPLACE FUNCTION find_user_id(
    p_tenant_id text,
    p_email text
)
RETURNS TABLE (id bigint)
LANGUAGE plpgsql
AS $function$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT u.id FROM users AS u ' ||
        'WHERE u.tenant_id = $1 AND u.email = $2'
    USING p_tenant_id, p_email;
END;
$function$;
```

`EXECUTE ... USING` in PL/pgSQL keeps `p_tenant_id` and `p_email` strictly as **values**. In this example, dynamic SQL isn't even needed: a static `RETURN QUERY SELECT ... WHERE ...` would be simpler and easier to audit.

### If a Procedure Must Select a Table Name

PostgreSQL provides `format('%I', identifier)` or `quote_ident` for identifier quoting and `USING` for value binding. You **must** choose identifiers from a **trusted allowlist** first rather than letting users pick any table in the database.

### Procedure Privileges Need Review

A `SECURITY DEFINER` function runs with owner privileges; if it constructs dynamic query source from untrusted input, consequences amplify. Inspect **search_path**, function ownership, definer roles, invocation within tenant scope, and unnecessary grants. Stored procedures do not replace least privilege.

## 26. Second-Order Injection: Stored Data Can Still Become Query Source

A system might parameterize when writing data to the DB, then later use that data to build another query:

```text
User enters report filter text
    ↓
Application stores filter string as a value (safe INSERT)
    ↓
Background report job loads the stored string
    ↓
Job concatenates it into SELECT WHERE clause (unsafe)
    ↓
Database parses stored text as SQL grammar
```

Key point: **a safe write does not prove subsequent reads are safe to execute.** Data in DBs, caches, or queues retains its provenance and must be treated as data whenever entering a new interpreter.

### Anti-Pattern Example

```python
# Stored preferences editable by tenant.
saved_where = report_record["custom_where"]

# ANTI-PATTERN: report filter becomes SQL source.
sql = "SELECT id FROM orders WHERE tenant_id = %s AND " + saved_where
cursor.execute(sql, (tenant_id,))
```

### Fixing via Product Contract

Instead of storing SQL source, persist a **typed filter document**:

```json
{
  "field": "status",
  "operator": "equals",
  "value": "PAID"
}
```

At execution time, the server validates the schema, maps `field` and `operator` from code-owned allowlists, and binds `value` as a parameter. With multiple filters, cap depth/count/boolean operators and compile the AST safely.

### Where Second-Order Injection Commonly Appears

- Report builders and saved filters.
- Scheduled ETL jobs using user-configured table/column names.
- Notification templates carrying query metadata.
- Legacy CSV imports feeding text into stored procedures.
- Support ticket notes converted into search predicates.
- LLM tool outputs saved and reused as SQL/NoSQL query DSL.
- Queue messages carrying `"sqlWhere"` from another service.

**Review rule:** Any data editable by users **at any point in time** never becomes trusted syntax merely because the server stored it.

## 27. Why Escaping, Blacklists, and "Character Filtering" Regexes Are Not Enough

**Query parameterization** should be the primary defense for values. Ad-hoc input-rewriting creates false confidence:

### A — Stripping Quotes

```python
# ANTI-PATTERN: removing apostrophes then concatenating SQL text.
clean = raw_input.replace("'", "")
sql = "SELECT * FROM orders WHERE order_id = " + clean
```

Numeric contexts have no quotes, so removing apostrophes **does not guarantee the value is only an integer**. Even in string contexts, differing DB dialects, escaping rules, and encodings make manual escaping fragile.

### B — Blacklisting a Few SQL Keywords

Blocking `SELECT`, `UNION`, or `DROP` causes false positives on legitimate data while missing numerous injections that do not use those exact keywords. Blacklists also fail against comment syntax, whitespace variations, alternate encodings, and case folding.

### C — HTML Escaping for SQL

`&amp;` or `&#39;` belong to **HTML context**, not SQL query parsers. HTML output encoding does not replace SQL binding; SQL escaping does not replace HTML output encoding when rendering results.

### D — URL Encoding or Base64

These are merely **representations**. If decoded text is later concatenated into SQL, the injection risk remains.

### E — "Already Regex-Allowlisted"

A strict validator helps: for instance, business IDs matching digits `[0-9]{1,18}`. Yet that is **input validation**, not a substitute for binding parameters, as domain rules evolve or alternate paths bypass the validator.

### F — Driver Quote Functions

Driver literal/identifier quoting functions may be necessary in **very specific cases**, requiring exact dialect/encoding/context alignment. For values, use **binding APIs** to avoid manually assembling SQL source. For identifiers, quote **alongside allowlists**.

### G — WAF or SQLi Signature Scanners

A WAF reduces suspicious traffic without replacing source-to-sink fixes; it does not understand all ORM query APIs, second-order flows, or DB-specific semantics. Write **negative tests** at the application/database boundary.

## 28. NoSQL Operator Injection: Query Objects Are Also a Language

Injection is not restricted to SQL text. Document databases commonly accept **structured query objects** containing operators such as `$eq`, `$in`, `$gt`, `$regex`, aggregation expressions, or scripting features.

### Wrong: Trusting a Raw Request Object as a Filter

```js
// ANTI-PATTERN: client controls operator grammar.
const query = { email: req.body.email };
const user = await collection.findOne(query);
```

If the API allows `req.body.email` to be an object, clients can pass **an operator object** instead of a plain email string (depending on driver/ODM and schema/casting behavior). Looking "like JSON" does not mean an object is plain data.

### Right: Type-Check and Construct the Filter in Code

```js
function validateEmail(value) {
  if (typeof value !== "string" || value.length > 320) {
    throw new Error("INVALID_EMAIL");
  }
  return value;
}

async function findUser(collection, principal, input) {
  const email = validateEmail(input.email);
  return collection.findOne({
    tenantId: principal.tenantId,
    email: { $eq: email },
  }, {
    projection: { _id: 1, email: 1 },
  });
}
```

Here query **structure/operators** are application constants; email is a type-checked string value; tenant ID comes from auth context. With MongoDB, also verify tenant ID/schema types, indexes, query timeouts, and result limits.

### Limits of `$eq`

Explicit `$eq` clarifies structure, yet does not secure the app if attackers can still submit arbitrary **whole query filters** via another API. Every query path must pass through typed schemas/allowlisted operators.

## 29. MongoDB: Sort/Projection/Aggregation Still Require Allowlists

MongoDB queries introduce risk when APIs accept raw objects for:

- `filter` with operator trees.
- `sort` and `projection` keys.
- `update` operators like `$set`, `$unset`, `$inc`.
- Aggregation pipeline stages.
- `$regex` and text-search expressions.

### Wrong: Client-Supplied Pipeline

```js
// ANTI-PATTERN
const pipeline = req.body.pipeline;
const rows = await collection.aggregate(pipeline).toArray();
```

An arbitrary pipeline can alter queries and invoke unintended stages/operators, causing data exposure or resource exhaustion. Effective capabilities depend on database credentials and supported stages.

### Right: Build the Pipeline Around Business Fields

```js
function validatePeriod(value) {
  if (!["day", "week", "month"].includes(value)) {
    throw new Error("INVALID_PERIOD");
  }
  return value;
}

const period = validatePeriod(req.body.period);
const groupFormat = {
  day: "%Y-%m-%d",
  week: "%G-%V",
  month: "%Y-%m",
}[period];

const pipeline = [
  { $match: { tenantId: principal.tenantId, status: "PAID" } },
  {
    $group: {
      _id: {
        $dateToString: { format: groupFormat, date: "$createdAt" },
      },
      count: { $sum: 1 },
    },
  },
  { $sort: { _id: 1 } },
  { $limit: 31 },
];
const results = await collection.aggregate(pipeline).toArray();
```

**Business caveat:** This is an illustrative pipeline. Weekly formats and date/timezone semantics must be verified against your MongoDB server version; index/explain/query budgets must be tuned for real data. The security point is **server-owned structure** and **validated value selection**.

### Updates Also Need Whitelists

Never accept `req.body.update` directly into `updateOne` if the API only edits `displayName`. Instead, read permitted fields, type-check them, and build `{$set:{displayName:...}}` in code with a tenant/owner filter. This separates query operator injection from **mass assignment/authorization abuse**.

## 30. JSON Keys and NoSQL DSLs: Type Validation Fails If Structure Is Arbitrary

An API receives:

```json
{
  "filter": {
    "status": "OPEN"
  }
}
```

If the contract allows only `status`, do not accept arbitrary nested operators and fields while merely capping total JSON size under 64 KiB.

### Schema Whitelist

```ts
type OrderFilter = {
  status?: "OPEN" | "PAID";
  createdAfter?: string;
};

function validateFilter(input: unknown): OrderFilter {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_FILTER");
  }
  const obj = input as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length > 2 ||
      keys.some(k => !["status", "createdAfter"].includes(k))) {
    throw new Error("UNKNOWN_FILTER_FIELD");
  }
  if (obj.status !== undefined &&
      obj.status !== "OPEN" && obj.status !== "PAID") {
    throw new Error("INVALID_STATUS");
  }
  if (obj.createdAfter !== undefined &&
      (typeof obj.createdAfter !== "string" ||
       obj.createdAfter.length > 64)) {
    throw new Error("INVALID_DATE");
  }
  return {
    status: obj.status as OrderFilter["status"],
    createdAfter: obj.createdAfter as string | undefined,
  };
}
```

**Important:** TypeScript types do not validate runtime input. The function above applies **runtime checks**, yet date semantics, duplicate JSON keys, prototype pollution via object-spread/merge, maximum depth, and authorization still require review.

### Do Not Conflate Injection with Mass Assignment

If a user edits an unauthorized business property because an ORM update passes all of `req.body`, that may be **mass assignment**. If a user controls `$set`/`$where`/query syntax, that is **NoSQL operator/query injection**. Both can coexist.

## 31. LDAP Filter Injection: It Is Filter Grammar, Not SQL

LDAP filters use their own syntax, commonly forms like `(&(...)(...))`, wildcards, and escaping per **LDAP filter encoding**. Concatenating raw usernames into filters lets data become part of the **LDAP filter structure**.

### Anti-Pattern

```java
// ANTI-PATTERN: never use raw user values to build filter source.
String filter = "(&(objectClass=person)(uid=" + userUid + "))";
```

### Defenses

- Prefer an LDAP client/SDK supporting **context-appropriate filter construction/escaping**, such as a builder constructing equality filters from properly encoded values.
- Do not confuse **LDAP DN escaping** with **LDAP filter escaping**; the grammars differ.
- Allowlist attribute names if the application allows field selection.
- Limit query scope, base DN, search depth, attributes, and result counts.
- Bind/escape values per LDAP filter syntax when the API lacks a binding abstraction.
- Verify account lookup and authorization: finding a user does not prove the user is authorized.

### Conceptual Example with a Filter Builder

```text
Trusted structure:
  AND(
    equality("objectClass", "person"),
    equality("uid", validatedUserUid)
  )

Result:
  LDAP filter compiled by a trusted library
```

**Do not copy SQL backslash/quote rules into LDAP.** Concatenating raw input into filter syntax is the same **data -> grammar** anti-pattern, yet escaping/binding must follow the actual interpreter.

## 32. XPath and XQuery: Avoid Concatenating User Text into Predicates

An XML application may query users via XPath. Anti-pattern:

```python
# ANTI-PATTERN: building XPath source from user data.
xpath = "//user[email='" + email + "']"
nodes = tree.xpath(xpath)
```

Here `email` enters the **XPath expression string** directly. Even a valid quote in data breaks literal syntax, just like SQL source concatenation.

### APIs Supporting XPath Variables

Example using **lxml**:

```python
def users_by_email(tree, email: str):
    if not isinstance(email, str) or len(email) > 320:
        raise ValueError("INVALID_EMAIL")
    return tree.xpath("//user[email=$targetEmail]", targetEmail=email)
```

`lxml` supports variable binding for XPath; `$targetEmail` is an XPath variable reference and `targetEmail=email` supplies the value. Verify exact API/namespace behavior for your library.

### Beyond XPath Injection

XML parsers still need configuration **disabling external entities/DTDs** when unneeded, capping document size/depth, and protecting file/network access. Binding XPath values **does not prevent XXE or XML entity expansion**.

### Dynamic XPath Structure

If users choose between `email` and `username`, map from an enum to trusted XPath expressions. Do not concatenate raw node names or arbitrary paths into source merely because the library lacks dynamic XPath step binding.

## 33. Full-Text Search and Lucene Query Syntax

Elasticsearch/OpenSearch, Lucene, and some database full-text engines support **query-string grammars** with operators, wildcards, ranges, boosts, grouping, or field selectors.

### Two Very Different Feature Types

- **Plain-text search:** users type words, and the app finds those words.
- **Advanced query editor:** users are explicitly permitted a documented, bounded query language syntax.

If the product only needs **plain text**, do not feed strings straight into an overly powerful query DSL parser.

### Elasticsearch-Style Query DSL with Application-Owned Structure

```js
function buildSearchRequest(principal, rawText) {
  if (typeof rawText !== "string" ||
      rawText.length < 1 || rawText.length > 256) {
    throw new Error("INVALID_SEARCH_TEXT");
  }
  return {
    size: 30,
    query: {
      bool: {
        filter: [
          { term: { tenantId: principal.tenantId } }
        ],
        must: [
          { match: { title: { query: rawText } } }
        ],
      },
    },
  };
}
```

Here the app controls fields, filters, and query type; user text is solely a value. If using `query_string` or advanced-syntax APIs, require explicit grammar/field allowlists, complexity limits, and version-specific testing.

### A String Can Trigger Query-Language Injection Even When SQL Is Bound

For instance, PostgreSQL full-text APIs distinguish functions parsing **web-style search queries** from functions accepting raw query expression syntax directly. A bound string is still interpreted by the **full-text parser** under its own grammar. Binding prevents **SQL syntax injection**, not **query DSL manipulation**. Choose the parser/operation matching your UX contract.

## 34. GraphQL/OData and Other Query APIs

GraphQL/OData also carry **query grammars and authorization requirements**. When frontends let users control whole queries or URL filter expressions, worry about more than quotes.

### GraphQL

**Good:** clients pass inputs through schema-typed GraphQL variables and the server enforces **field/resolver authorization** plus depth/complexity budgets.

```graphql
query UserByEmail($email: String!) {
  users(email: $email) {
    id
    email
  }
}
```

`$email` is a GraphQL variable, **not a substitute** for resolver-side SQL binding. If the resolver concatenates `email` into SQL, SQL injection still occurs downstream.

### OData-Style Filters

A service accepting raw `$filter` may expose operators/field paths broader than the business contract. If you only support status lookup, use typed query params and server-generated expressions/allowlists instead of trusting arbitrary raw `$filter`.

### Aggregation/Report DSLs

When advanced query configuration is required, design a **typed AST/DSL** with:

1. A published, owned set of operators.
2. Field registries per resource/tenant permissions.
3. Value types/ranges/array sizes.
4. Caps on depth/node count/aggregation groups and execution time.
5. A compiler from AST to driver parameters/query builders.
6. Tests for unknown operators/fields and authorization logic.

**There is no need to expose raw SQL to the browser just to provide flexible data filtering screens.**

## 35. LLM-Generated Queries: Model Output Is Also Untrusted Data

An application allowing an LLM to propose database queries introduces an additional trust boundary:

```text
Authenticated user intent
   → LLM proposes a query plan
   → structured schema validator
   → business authorization and field allowlists
   → trusted compiler with bound values
   → read-only, scoped DB execution
   → bounded and redacted output
```

### Anti-Pattern

```python
# ANTI-PATTERN: model generates SQL text, backend executes under broad role.
# raw_sql = llm_response["sql"]
# admin_db.execute(raw_sql)
```

Even when the user has no malicious intent, the model may suffer **prompt injection** from retrieved documents or tool results. **Model-generated SQL text is not trusted SQL source**, and a self-claimed "safety check" written by the model is not authorization.

### Replacement Pattern

The LLM proposes only **typed intent** matching a schema:

```json
{
  "operation": "list_orders",
  "filters": {
    "status": "PAID"
  },
  "sort": "created_desc",
  "pageSize": 25
}
```

The broker/server validates operation, principal, tenant, fields, date ranges, and query cost, then compiles via query builders/bound values. If a product genuinely requires general text-to-SQL, enforce **read-only database accounts, query restrictions/SQL AST policies, isolated executors, human approval on sensitive actions, and runtime audits**; a prompt saying "SELECT only" is insufficient.

### Never Confuse "Read-Only" with Risk-Free

Read-only queries can still **read unauthorized data** or trigger DoS. Stop data exfiltration at result/output scope with tenant authorization and bounded query execution.

## 36. Query Builders and Typed ASTs Are Defensive Tools, Not Guarantees

Query builders generally handle well:

- Constructing SQL structure from **trusted API calls**.
- Binding scalar values/arrays per dialect.
- Quoting application-selected identifiers.
- Representing clauses/traversals with types.

Yet if the application turns raw user text into **literal SQL fragments**, the query builder stops protecting you.

### Comparison

| Client-Selectable Data | Right Approach |
| --- | --- |
| Email | Bound string value |
| Tenant ID | Server resolves authorization context, then binds |
| Filter enum `status` | Map enum to known field, bind value |
| Sort key | Map UI key to trusted column constant |
| Sort direction | Map enum to `ASC` or `DESC` |
| Number of rows | Validate bounded integer, then bind |
| Search phrase | Bind plain data or use restricted query DSL |
| Advanced filters | Typed AST, allowlisted grammar, complexity budget |
| Table name | Business-scoped table registry only, never raw input |
| Full SQL statement | Do not expose to untrusted clients in CRUD APIs |

### AST Validation Differs from String Escaping

With an AST, you can **count nodes, verify field permissions, and enforce depth and types** before compiling. Escaping a raw SQL string cannot provide the same semantic control.

### Boundary at the Final Compiler

Even a clean DSL becomes vulnerable if the final compiler does:

```python
# ANTI-PATTERN in DSL compiler: value gets concatenated back into source.
compiled = "WHERE status = '" + node["value"] + "'"
```

Tests must therefore span the **entire chain AST -> generated SQL + values -> DB**, rather than stopping at JSON schema validation.

## 37. Tenant Isolation: Parameterization and Authorization Must Work Together

Suppose an API returns `orders` and users may only see their own tenant. These two queries behave very differently:

```sql
-- Bound query missing tenant restriction:
SELECT id, status FROM orders WHERE id = $1;

-- Query binding both object ID and server-determined tenant scope:
SELECT id, status
FROM orders
WHERE tenant_id = $1
  AND id = $2;
```

The second protects far better against **cross-tenant data access**, provided `tenant_id` comes from **trusted principal/session authorization**, never raw request input.

### `WHERE tenant_id = $1` Alone Can Still Fall Short

- A stored procedure running with broad database-owner privileges can bypass application scope.
- Another access path to the table omits the tenant filter.
- A background job uses a shared database role and forgets context.
- An administrative export task is granted overly broad permissions.
- Cache keys omit tenant scope, leaking results across users.

### Row-Level Security (RLS)

In PostgreSQL, **RLS** can enforce tenant predicates at the database level when properly designed and operated. Applications must still:

1. Use **least-privilege DB roles**, never `BYPASSRLS`.
2. Watch table-owner privileges and apply `FORCE ROW LEVEL SECURITY` where suitable.
3. Set tenant context safely per request/transaction.
4. Avoid session state that **leaks across pooled connections**.
5. Avoid trusting custom session variables to block arbitrary SQL injection if the role can modify those variables.
6. Test with real DB roles, cross-tenant fixtures, and background workers.

**RLS is defense in depth, not a replacement for parameterized queries.**

## 38. Least-Privilege DB Roles to Reduce Blast Radius

If user input ever slips into query construction, overly broad permissions worsen the outcome. DB roles should hold only workload-required privileges:

| Workload | Typical Needed Privileges | Privileges to Avoid Unless Required |
| --- | --- | --- |
| Read-only reporting | `SELECT` on authorized data | `UPDATE`, `DELETE`, DDL, role management |
| Order update API | `SELECT`/`UPDATE` on limited schemas/tables | Admin, table ownership, arbitrary schemas |
| Authentication lookup | Minimal `SELECT` on filtered columns | Reading all user secrets/keys |
| Background migration | DDL via controlled workflow | Public request handlers running with migration role |
| Template/LLM query sandbox | Read-only, scoped views/resources | Database owner, superuser, file/network privileges |

### Permissions Are More Than One GRANT Statement

Audit views, stored procedures, `SECURITY DEFINER` functions, default privileges, schema usage, inherited roles, and extensions. A role granted execution on a function may indirectly manipulate tables it cannot access directly.

### Separate Identities per Workload

Never share the same database owner among:

- Web request handlers.
- Async workers processing user files.
- Reporting/analytics exports.
- Migrations/schema changes.
- Tool executors for AI agents.

Separating workload roles limits impact if one query path is abused. Combine with network policies, secret scoping, and auditing; parameterization remains the primary defense at the query boundary.

## 39. Performance and DoS: Small Yet Expensive Queries Remain Dangerous

SQL injection and query resource exhaustion are distinct risks that intersect. **Bound query values** preserve structure, yet do not bound rows scanned or CPU consumed on valid input.

### Budgets to Consider

- Max request/field bytes, list lengths, and filter counts.
- Max query depth/boolean operators in dynamic DSLs.
- DB statement timeouts and pool connection timeouts.
- Max result rows, pagination limits, and serialized response bytes.
- Allowed sort columns/indexes and baseline query plans.
- Concurrency/rate limits per principal/tenant.
- Memory quotas for report workers or query executors.
- Cancellation propagation upon client disconnect.

### Broad Filter Queries

A user entering an empty search term or valid wildcard could match excessive rows. This is not necessarily SQL injection. The product contract must define:

```text
empty search → reject or return recent scoped records only
max pageSize → 100
filters → limited enum values and list count
unbounded export → separate approved background job
query duration → bounded by database/resource policy
```

### Do Not Use Timeouts to Cure Query Injection

Timeouts mitigate certain DoS scenarios, yet cannot stop an unauthorized query from exfiltrating data in milliseconds. **AuthZ and binding** precede performance mitigations.

## 40. Error Handling and Logging: Avoid Turning Query Failures into Data Leaks

DB errors often expose SQL fragments, constraint names, table names, or internal details. Applications must never return **raw DB exceptions** to clients, especially when requests hold PII.

### Simple Response with Correlation

```json
{
  "code": "QUERY_NOT_ALLOWED",
  "message": "Unable to process this search request.",
  "requestId": "req-fixture-042"
}
```

### Structured Telemetry

```json
{
  "event": "database.query.rejected",
  "operation": "orders.search",
  "reasonCode": "UNKNOWN_SORT_FIELD",
  "queryTemplateId": "order-search-v3",
  "roleCategory": "tenant-read",
  "requestId": "req-fixture-042",
  "policyVersion": "query-policy-v6",
  "sideEffectsObserved": false
}
```

These values are **fixtures**, not real logs. Only set `sideEffectsObserved: false` when instrumentation suffices to confirm it; otherwise record `UNKNOWN`/`NOT_OBSERVED` per schema instead of guessing.

### What to Log

- Query template ID/fingerprint **without raw values**.
- Service, operation, DB role class, policy version.
- Duration, rows affected/returned where permitted, error class.
- Count of bound parameters and bounded input-length buckets in metrics.
- Controlled request/trace correlation ID.

### What Not to Log

- SQL text containing concatenated PII/secrets.
- Passwords, authorization headers, API tokens, session cookies.
- Unbounded raw user query strings in log lines.
- Full query results/private records solely for debugging.
- High-cardinality metric labels holding user emails, free-form filters, or raw tenant IDs.

### Query Logging Can Accidentally Leak Bound Values

Some ORM/debug plugins support **parameter logging**. Ensure production configs, telemetry SDKs, APM traces, and exception handlers **do not automatically export sensitive bound values** downstream. Where forensic access is needed, enforce RBAC, auditing, and appropriate retention.

## 41. Code Review Heuristics and Source-to-Sink Discovery

### Start from Data Sources

Mark every entry point reading input:

- `req.query`, `req.body`, `request.args`, `request.get_json()`.
- Uploaded CSV/JSON/XML/files, parsed headers/cookies.
- Webhook/queue messages and database-stored user settings.
- Search parameters from form/report builders.
- AI-generated tool arguments/SQL proposals.

### Locate Potential Query-Executing Sinks

| Language/Framework | Starting Search Terms | What to Verify |
| --- | --- | --- |
| Node.js | `query(`, `execute(`, `$queryRawUnsafe` | Proper parameter array / tagged query semantics? |
| Python | `cursor.execute(`, `text(`, `raw(` | f-string/format/concatenation inside query text? |
| Java | `createStatement`, `createNativeQuery` | Did `PreparedStatement` receive already-concatenated SQL? |
| C# | `FromSqlRaw`, `SqlCommand` | Values via SqlParameters or interpolated raw string? |
| Go | `fmt.Sprintf` near SQL, `QueryContext` | Untrusted input in SQL text? |
| PHP | `PDO::query`, `DB::raw` | Value binding or raw syntax? |
| MongoDB | `findOne(req.body)`, `aggregate(req.body...)` | Does client control operators/stages? |
| LDAP | Filter string construction | Context-aware filter builder/escaping used? |
| XPath | `xpath(`, `evaluate(` | User values bound as variables? |
| Search | `query_string`, `literal`, raw DSL | Can users select operators/fields? |

**Never treat grep as a verdict.** A `query()` call may validly take static SQL + bound values; a helper named `safeQuery()` may concatenate source unsafely. Review **call graphs, data provenance, and exact sink semantics**.

### Core Review Questions

1. Who supplies the value? Can users/tenants modify it directly or indirectly?
2. Which decoding/normalization/formatting steps does it traverse?
3. When the DB/parser receives it, is the value **still a parameter**, or text/AST operator?
4. If it is an identifier/operator, where is the constant/allowlist mapping?
5. Are tenant authorization, privileges, and query budgets enforced?
6. Are there negative tests with quotes, Unicode, malformed types, arrays/objects, or unknown fields?
7. Are side effects/tenant data leaks prevented even when the request returns an error?

## 42. Testing: Assert Query Template Invariance and Data Separation

A unit test can verify **builder output** before hitting a real DB, using `buildOrderSearch` from section 24:

```js
import assert from "node:assert/strict";
import test from "node:test";

test("user data only appears in parameter values", () => {
  const principal = { tenantId: "tenant-a" };
  const userStatus = "PAID";
  const built = buildOrderSearch(principal, { status: userStatus });

  assert.ok(built.text.includes("tenant_id = $1"));
  assert.ok(built.text.includes("status = $2"));
  assert.ok(!built.text.includes(userStatus));
  assert.deepEqual(built.values, ["tenant-a", userStatus]);
});

test("unexpected enum rejected before query", () => {
  const principal = { tenantId: "tenant-a" };
  assert.throws(
    () => buildOrderSearch(principal, { status: "UNKNOWN_STATUS" }),
    /INVALID_STATUS/
  );
});

test("date filter becomes bound parameter", () => {
  const principal = { tenantId: "tenant-a" };
  const date = "2026-01-01T00:00:00.000Z";
  const built = buildOrderSearch(principal, {
    after: date
  });

  assert.ok(built.text.includes("created_at >= $2"));
  assert.ok(!built.text.includes(date));
  assert.equal(built.values.length, 2);
  assert.ok(built.values[1] instanceof Date);
});
```

### Unit Test Limitations

Unit tests alone do not confirm the driver bound properly or what privileges the database role holds. Assertions like `!built.text.includes(value)` are only **signals**—they can falsely trip if a value coincidentally matches a trusted SQL keyword. More meaningful are **fixed query templates, placeholder counts/positions, and typed bound values**.

### Regression Across Every Data-Flow Path

Test all APIs/controllers/background jobs producing queries, not just one helper. Especially check:

- ORM raw calls and native queries.
- Stored routines and migration code.
- DB-stored user search/report settings.
- Queue-consumer flows.
- Dynamic sort/field selection.
- LLM-generated filter proposals.

**If any path bypasses the shared query builder, give it dedicated tests.**

## 43. Python `sqlite3`: Integration Test with a Synthetic Two-Tenant Database

Whenever possible, test **actual database driver behavior** rather than trusting claims of "already bound." The example below uses Python's standard `sqlite3` with an isolated in-memory database and synthetic records.

### Repository and Fixture

```python
import sqlite3

def setup_test_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """CREATE TABLE users (
             id INTEGER PRIMARY KEY,
             tenant_id TEXT NOT NULL,
             email TEXT NOT NULL
           )"""
    )
    conn.executemany(
        "INSERT INTO users (id, tenant_id, email) VALUES (?, ?, ?)",
        [
            (1, "tenant-a", "o'reilly@example.invalid"),
            (2, "tenant-b", "o'reilly@example.invalid"),
            (3, "tenant-a", "normal@example.invalid"),
        ],
    )
    conn.commit()
    return conn

def get_user(conn, tenant_id, email):
    return conn.execute(
        """SELECT id, tenant_id, email
           FROM users
           WHERE tenant_id = ? AND email = ?
           ORDER BY id LIMIT 1""",
        (tenant_id, email),
    ).fetchone()
```

### Tests

```python
def test_quote_is_plain_data():
    conn = setup_test_db()
    try:
        found = get_user(conn, "tenant-a", "o'reilly@example.invalid")
        assert found == (1, "tenant-a", "o'reilly@example.invalid")
    finally:
        conn.close()

def test_cross_tenant_record_not_visible():
    conn = setup_test_db()
    try:
        assert get_user(
            conn, "tenant-a", "someone-from-b@example.invalid"
        ) is None
        # Same email exists in B: querying A still returns only A's record.
        assert get_user(conn, "tenant-a", "o'reilly@example.invalid")[0] == 1
        assert get_user(conn, "tenant-b", "o'reilly@example.invalid")[0] == 2
    finally:
        conn.close()

def test_search_text_is_not_sql_grammar():
    conn = setup_test_db()
    try:
        # Purely a string fixture, not meant to trigger side effects.
        suspicious_looking_text = "x' OR 'a'='a"
        assert get_user(conn, "tenant-a", suspicious_looking_text) is None
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3
    finally:
        conn.close()
```

### Why Seed Two Tenants?

Asserting "query returned 0 rows" alone can miss an **authorization filter** bug. Seeding a Tenant B record up front establishes evidence that **User A cannot read Record B** through that query.

### Limits of the SQLite Test

SQLite differs in SQL dialect, placeholder style, and type system from PostgreSQL/MySQL/SQL Server. These tests verify only the principle **"data does not become grammar"** and sample tenant filtering. Production applications need **integration tests on the real DB engine/driver**, real schemas/roles, and RLS/transaction/pooling/permission checks where applicable.

## 44. Property-Based/Fuzz Testing: Unusual Data Must Remain Data

Rather than checking one string, tests can generate inputs with varying **quotes, Unicode, whitespace, control chars, and lengths** to uncover manual query concatenation or decoding drift, not to run destructive actions.

### Python/Hypothesis: Checking Invariants with a SQLite Fixture

```python
# Install hypothesis in an authorized test environment.
from hypothesis import given, settings
from hypothesis import strategies as st

@settings(max_examples=60)
@given(st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),
        blacklist_characters=("\x00",),
    ),
    max_size=128,
))
def test_arbitrary_email_is_value_only(email):
    conn = setup_test_db()
    try:
        found = get_user(conn, "tenant-a", email)
        if found is not None:
            assert found[1] == "tenant-a"
            assert found[2] == email

        # A SELECT must never alter tables or change record counts.
        assert conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0] == 3
    finally:
        conn.close()
```

### An Important Technical Caveat

Strings containing **NUL or invalid Unicode surrogates** may be rejected by the DB driver before execution. That is **validation/encoding behavior**, not necessarily SQL injection. In property-based tests:

1. Restrict generators to strings valid per application contract.
2. Test **safe rejection** for out-of-contract strings.
3. Separate "driver rejected invalid encoding" from "query source was modified."

### Do Not Overclaim from Tests

Sixty examples do not prove "all code paths are SQLi-free." They assist **regression prevention and boundary-violation discovery** on the tested method. Combine with SAST/taint analysis, code review, authorized DB integration tests, and side-effect assertions.

### Metamorphic Test

A useful comparison:

```text
Original query template T + parameter value V
    versus
Same query template T + parameter value V'

Expected:
  - SQL structure/parameter count unchanged
  - Only matching result data varies
  - Authorization scope unchanged
  - No extra statements/DB writes
```

Destructive payloads are unnecessary to test this invariant; **keep schemas and access within fixtures**.

## 45. Anti-Pattern Test Matrix by Data Path and Sink

| Boundary | Test | Expected Outcome |
| --- | --- | --- |
| HTTP JSON | Email with apostrophe | Treated as bound string; no quote syntax error |
| HTTP JSON | Overlong email | Rejected before query |
| HTTP JSON | Email is object/array | Type reject, not query operator |
| HTTP JSON | Unknown fields | Strict schema reject |
| HTTP JSON | Duplicate keys | Consistent parser contract |
| SQL values | Normal string | Prepared/bound execution |
| SQL values | Unicode combining chars | Value semantics leave query structure intact |
| SQL values | String with SQL-like words | Does not become grammar |
| SQL values | Out-of-range numeric input | Rejected before DB |
| SQL values | Unexpected null/booleans | Typed validation |
| SQL values | Contract empty string | Never drops tenant filter |
| SQL builder | Values containing quotes | Invariant query template |
| SQL builder | Unknown sort field | Rejected, no raw fallback |
| SQL builder | Unknown direction | Rejected |
| SQL builder | Approved column mapping | Trusted constant structure |
| SQL builder | User-selected table | Allowlist and authorization only |
| SQL builder | Operator outside enum | Rejected |
| SQL builder | Very large `LIMIT` | Range cap |
| SQL builder | Deep `OFFSET` | Cursor/budget policy |
| `IN` list | Empty list | Explicit empty-result/contract behavior |
| `IN` list | 1 item | Proper binding |
| `IN` list | Max items | Positive boundary pass |
| `IN` list | Max+1 items | Rejected |
| `IN` list | Item with SQL-like text | Treated as bound value or rejected by type |
| `LIKE` | Literal `%`/`_` | Proper wildcard policy, still bound |
| `LIKE` | Escape character | Dialect-accurate literal behavior |
| `LIKE` | Empty search | Policy-defined, bounded results |
| SQL stored routines | Dynamic `EXECUTE` with input | Uses parameter binding and allowlist |
| SQL stored routines | Broad definer privileges | Privilege review/DB enforcement |
| ORM | Named parameters | Bound post-ORM translation |
| ORM | Raw SQL API | No tainted source in query text |
| ORM | `literal`/raw fragment | Trusted constant fragments only |
| ORM | Prisma tagged template | Interpolated value bound, not raw SQL |
| ORM | EF Core formatted string into raw API | Anti-pattern detected/rejected |
| NoSQL filter | Scalar email | Explicit `$eq` with string |
| NoSQL filter | Supplied operator object | Type reject |
| NoSQL aggregation | Arbitrary pipeline from request | Rejected |
| NoSQL projection | Unknown field | Allowlist reject |
| NoSQL update | Unknown update operator | Rejected |
| NoSQL regex | User-supplied regex grammar | Restricted syntax/complexity |
| LDAP | Filter value with reserved chars | Correct filter escaping/builder |
| LDAP | Arbitrary attribute name | Allowlist |
| XPath | Email with quotes | Bound variable |
| XPath | User-supplied path | Restricted grammar/allowlist |
| Full-text | Search phrase with operators | Plain-text semantics if contract specifies |
| Full-text | Complex DSL query | Complexity/field policy |
| GraphQL | Variables | Proper resolver-side query binding |
| GraphQL | Deep query/aliases | Depth/complexity budgets |
| OData | Unsupported raw filter | Rejected |
| Second-order | Saved report filter from DB | Typed AST, not SQL source |
| Queue | User-controlled query fragment in event | Rejected/converted to allowed operations |
| LLM tool | Model returns SQL string | No direct privileged execution |
| LLM tool | Typed plan allowed | Broker authz + trusted compiler |
| Authorization | Tenant A reads B | Zero B records, DB scope enforced |
| Authorization | User role without admin read | DB least privilege blocks access |
| Authorization | RLS policy context | Isolation under real DB role |
| DoS | Very large list/filter | Bounded query cost |
| DoS | Expensive sort | Allowlisted indexed operations |
| Output | DB field rendered in HTML | Contextual encoding |
| Logging | SQL errors with PII | Structured redacted response/event |
| Rollout | Scanner/ORM upgrade | Negative regression suite on real dialect |

### Always Test Positive Paths Too

An implementation rejecting **every** input with a quote avoids certain errors yet **breaks valid data**. Positive tests should include Unicode names/emails, apostrophes, spaces, hyphens, and contract-defined literal `%` searches.

### Always Assert Actual Side Effects

For `SELECT`, prove zero cross-tenant results and zero extra statements. For `UPDATE`/`DELETE`, use **transactional fixtures** verifying only intended rows changed and no out-of-scope rows did. For background/report jobs, inspect DB, queues, object storage, and audit logs—not just HTTP status.

## 46. Twenty-Six Practical Scenarios to Spot and Fix the Anti-Pattern

### A — Login Lookup Concatenating Email into SQL

A login endpoint builds SQL text from raw email. A valid email with an apostrophe caused a query error.

**Diagnosis:** user text entered string literal syntax. **Fix:** bind parameter for email, generic error messages, login rate limits, and test emails with apostrophes. Password verification must still use appropriate hashing/constant-time checks, never SQL string matching.

### B — Developer Only Strips Quotes Before Querying

A validator calls `replace("'", "")` and concatenates the value into `WHERE id = ...`.

**Diagnosis:** breaks both domain semantics and query boundaries, especially in numeric contexts. **Fix:** parse a range-bounded typed integer, bind via driver; test null/boolean/overflow/bad encoding.

### C — `PreparedStatement` Built from Already-Concatenated SQL

Java code calls `connection.prepareStatement("... " + input)` thinking it is safe.

**Diagnosis:** input became source **before** the API call. **Fix:** constant template with `?`, use setters; test SQL structure invariance and the production driver.

### D — `ORDER BY` Taken Directly from Query Params

The UI passes `sortBy`/`direction`; the controller concatenates both into SQL.

**Diagnosis:** both fields are SQL grammar. **Fix:** map enums to trusted columns and `ASC`/`DESC`, apply index/performance policy. **Never** attempt to bind column names as string values.

### E — `IN` List Built by Concatenating CSV

An endpoint takes IDs and forms `IN (...)` with `join(",")`.

**Diagnosis:** values can become SQL tokens. **Fix:** bind arrays/individual values per dialect, cap list count; handle empty lists and tenant scope.

### F — Searching `%` Returns the Entire Table

The app already binds search values yet uses `LIKE` without escaping wildcards when UX expects literal search.

**Diagnosis:** **LIKE pattern semantics**, not necessarily SQL injection. **Fix:** escape wildcards per dialect or explicitly document wildcard search; cap results and query timeouts.

### G — Report Designer Saves Raw `WHERE` Clauses

Users create saved reports with `customFilterSql`; a background worker uses the raw text to filter records.

**Diagnosis:** second-order SQL injection. **Fix:** persist a typed AST/filter schema, compile allowlisted fields/operators and bind values, migrate old reports under control.

### H — QueryBuilder Passed a Raw `literal`

An ORM uses a typed builder for most of the query, yet inserts `literal(req.query.sort)` into the sort expression.

**Diagnosis:** escape hatch breaks the source boundary. **Fix:** trusted mapping/safe builder API and inspect generated SQL; never label safe merely for using an ORM.

### I — Prisma Uses `$queryRawUnsafe` Because Tagged Templates Felt Hard

A team formats an interpolated string and passes it to the unsafe API for "speed."

**Diagnosis:** user values became query text. **Fix:** properly used tagged `$queryRaw` or typed ORM APIs; dynamic identifiers via trusted branches.

### J — EF Core Coerces `FormattableString` to `string`

Code initially used `FromSqlInterpolated`, then passed it through a helper returning plain `string` and called `FromSqlRaw`.

**Diagnosis:** binding was lost inside the wrapper. **Fix:** preserve `FormattableString`/parameter metadata across proper APIs or use LINQ; regression-test the helper boundary.

### K — psycopg `%s` Placed Inside Quotes

A developer writes `WHERE email = '%s'` and passes params, causing bad semantics or driver errors.

**Diagnosis:** confusing placeholders with string formatting. **Fix:** `WHERE email = %s`, `execute(sql, (email,))`. Add unit tests and driver integration.

### L — "Performance Optimization" by Concatenating Values Instead of Binding

A developer worries prepared statements are slow and interpolates numbers/text into SQL.

**Diagnosis:** unmeasured optimization destroyed the query boundary. **Fix:** benchmark actual driver/query plans, use typed binding and prepared statement caching if beneficial; never trade safety for guesswork.

### M — Client Sends MongoDB Operator Object Instead of Email String

An API passes `{email: req.body.email}` without type checks; a client object can be interpreted as a query operator.

**Diagnosis:** NoSQL operator injection. **Fix:** runtime string schema, explicit equality operator, trusted tenant filter, and tests with object/array/null values.

### N — Mongo Aggregation Pipeline Taken from Request

A reporting page submits JSON `pipeline` and the server calls `collection.aggregate` directly.

**Diagnosis:** client controls the database query language. **Fix:** constrain business operations, server-owned stages, field/operator allowlists, and memory/time/row budgets.

### O — Client Sends Update Operators Instead of Editable Fields

A profile update API calls `collection.updateOne(filter, req.body.update)`.

**Diagnosis:** query/update operator injection combined with mass assignment. **Fix:** construct `$set` with only allowed fields, check owner/tenant, and verify affected counts.

### P — LDAP Filter Concatenates Raw `uid`

Directory lookup builds `(&(objectClass=person)(uid=...))` via string concatenation.

**Diagnosis:** LDAP filter injection, not SQL syntax. **Fix:** filter builder or escaping **per LDAP filter grammar**, base DN/search scope, attribute allowlist, and result limits.

### Q — XPath Query Appends Email via String Concatenation

An application extracts XML records by concatenating `//user[email='...']`.

**Diagnosis:** user input breaks XPath literals. **Fix:** XPath variable binding where supported, typed query templates, and XXE-safe XML parser configuration.

### R — Full-Text Search Treats User Phrases as Query DSL

The UI presents a plain keyword box while the backend feeds input to a query-string syntax parser.

**Diagnosis:** query-language structure exposed unexpectedly. **Fix:** plain-text match/search APIs, or restricted advanced grammars with complexity/field permissions and tests.

### S — GraphQL Variables Used, Yet Resolver Concatenates SQL

The client passes `$email` in a schema-valid GraphQL query; the resolver formats it into a SQL string.

**Diagnosis:** GraphQL variables only separate GraphQL query syntax, **not downstream database SQL**. **Fix:** bind DB values in resolvers, apply object authz and query cost limits.

### T — Migration Script Concatenates Table Name from Config File

A migration reads `targetTable` provided by an automation job/config file and appends it into DDL.

**Diagnosis:** table identifiers are syntax; migration roles carry high privilege. **Fix:** trusted allowlists/config registries, dialect identifier quoting, separate migrate privileges from runtime.

### U — "Internal" Queue Data Trusted as SQL Fragment

A producer puts `filterSql` in an event and the consumer appends it into a dynamic query because it came from the message bus.

**Diagnosis:** an internal source does not turn user-influenced data into trusted grammar. **Fix:** typed message schemas, reject raw SQL fragments, consumer-side validation and parameter compilation.

### V — LLM Writes SQL and Executor Runs as DB Owner

An agent summarizes orders; the model generates SQL text and calls a DB tool with no authorization.

**Diagnosis:** prompt-injection amplification plus overprivileged query executor. **Fix:** typed operations, authenticated tool brokers, read-only scoped DB roles, approvals, and output limits; model proposals are never permissions.

### W — Query Bound Properly Yet Lacks Tenant Filter

An API returns a record by bound ID, yet the ID belongs to another tenant and the DB role has broad read access.

**Diagnosis:** authorization failure, not necessarily injection. **Fix:** tenant/ownership scope in app/DB, RLS where appropriate, cross-tenant integration tests.

### X — Dynamic Query Role Has Broad `SECURITY DEFINER`

A function accepts schema/condition names, builds dynamic SQL, and executes with owner privileges.

**Diagnosis:** query injection has amplified blast radius via definer privileges. **Fix:** minimize roles, allowlist identifiers, `EXECUTE ... USING` for values, `search_path` hardening, function permission review.

### Y — WAF Reports Clean Yet Reporting Endpoint Still Concatenates Strings

An internal endpoint bypasses the WAF, scanners mainly probe HTTP, and a background job appends stored filters into SQL.

**Diagnosis:** coverage gap. **Fix:** review sinks across all workflows, source-to-sink testing, static analysis, without relying on WAF signatures.

### Z — Raw SQL Errors Returned in Responses and Logs Leak Emails

A user sends unusual input, the query errors, and the API returns a stack trace containing SQL source and user email.

**Diagnosis:** information disclosure + observability risk beyond SQLi. **Fix:** parameterization, generic error codes, redacted structured telemetry, correlation IDs, and privacy controls.

## 47. Process for Refactoring a Query Injection Anti-Pattern

Engineering teams need to fix the anti-pattern **without silently altering business behavior**. The steps below adapt across SQL, NoSQL, and query DSLs:

### Step 1 — Inventory Query Sinks

Find queries executing across all application paths: HTTP handlers, WebSockets, webhooks, queue consumers, scheduled jobs, database routines, report builders, and LLM tools. Record **owner, code location, data provenance, DB role, and operation**.

**Do not look only for query strings inside controllers.** A shared wrapper/repository can funnel pre-formatted text from multiple callers into one sink.

### Step 2 — Separate Syntax and Value Components

Map each query into:

```text
trusted SQL structure:
  SELECT ... FROM trusted_table WHERE tenant_id = ?
  AND status = ? ORDER BY trusted_column trusted_direction LIMIT ?

trusted context:
  tenant ID from principal/authorization

user-controlled values:
  status enum, page size, date filter, email/search

structural choices:
  sort field, direction, operator (strict allowlist)
```

Keep syntax in code; send values through the binding API. Elements that cannot be bound must be picked from **application-managed constants/enums**, never raw client strings.

### Step 3 — Apply Schemas, Authorization, and Resource Budgets

- Accept only allowed fields, types, enums, and maximum sizes.
- Resolve authenticated user/tenant/object rights before querying.
- Cap max filters, IN items, query depth, page size, and output bytes.
- Enforce least-privilege database roles and query timeouts.
- Keep arbitrary table names/SQL clauses out of API contracts.

### Step 4 — Replace Raw Queries with Typed Builders/Prepared Statements

Pick the right API for the dialect:

| Case | Choice |
| --- | --- |
| Values in SQL | Parameterized queries/driver binds |
| Dynamic filter fields | Typed query builder/AST + allowlist |
| Identifiers | Business field registry + dialect quoting |
| Arrays/IN | Array parameter or bounded trusted placeholder expansion |
| LIKE literal | Bind pattern after dialect-appropriate wildcard escaping |
| Stored dynamic SQL | `EXECUTE USING` / `sp_executesql` params per engine |
| NoSQL | Schema-validated values, server-owned operators |
| LDAP/XPath | Grammar-specific filter builders/variable binding |
| Text-to-SQL agents | Typed proposals + trusted compiler/executor |

### Step 5 — Write Regression Tests Before Altering Behavior

Build fixtures with `o'reilly@example.invalid`, Unicode, unknown sort fields, empty/long IN lists, invalid types, cross-tenant records, and query-cost bounds. Assert exact **results and side effects**.

### Step 6 — Run Integration Tests on the Real DB/Driver

Builder unit tests help yet do not verify:

- Driver placeholder syntax and type coercion.
- Stored routines/RLS/search_path/definer privileges.
- Query timeouts, pooling, and transaction isolation.
- Differences across SQL dialects or ORM provider versions.
- Dynamic JSON/search dialect parsing.

Execute tests in authorized staging/lab environments using fake data. **Never attempt to delete or exfiltrate production records** to prove injection.

### Step 7 — Review Logging/Observability and Roll Out

Log query template IDs, policy decisions, duration, error classes, and bounded row counts; never dump raw SQL concatenated with PII or secrets. Canary roll out and monitor DB errors, latency, task completion, and false positives.

### Step 8 — Prevent Long-Term Regression

- Add unsafe raw APIs to code review checklists or linter rules.
- Provide shared helpers for typed query structure/binding.
- Block PRs adding raw SQL fragments from user settings.
- Run SAST/taint analysis, deterministic tests, and DB integration in CI.
- Assign code owners for dynamic query DSL/schema changes.
- Whenever a new bug is found, add a test at the **actual boundary breached**.

### End Goal

Rather than "sanitizing all input," design so that **no valid execution path allows untrusted data to turn into executable query syntax**. Evidence includes code data flow, generated queries/params, DB behavior, and authorization tests.

## 48. Code Review and Testing Checklist for Query Injection Prevention

### A. Sources and Trust Boundaries

1. Are all input sources from HTTP, queues, webhooks, files, DB-stored settings, and LLM tools identified?
2. Is **authenticated principal/tenant** distinguished from user-supplied tenant/resource IDs?
3. Are second-order paths checked where stored data is reused as query text?
4. Are decoding/normalization/canonicalization steps known for every input?
5. Are **values** clearly separated from **query structure**?
6. Are places where untrusted text becomes SQL/NoSQL/LDAP/XPath DSL flagged?
7. Do you avoid treating data from "internal" services as trusted syntax without proof?
8. Is query construction reviewed inside background jobs, stored procedures, and migrations?
9. Is SQL generated by LLMs/tools treated strictly as an untrusted proposal?
10. Does every query builder and raw escape hatch have a recorded owner/team?

### B. Parameterized SQL and Driver Semantics

11. Is every user-controlled scalar value bound via driver/ORM APIs?
12. Does the query template stay constant/trusted before binding?
13. Are f-strings/template interpolation/`fmt.Sprintf`/concatenation avoided in SQL source?
14. Are manual quoting/escaping and keyword blacklists avoided as binding replacements?
15. Is the placeholder style of the exact DB driver/dialect in use verified?
16. Are parameter arrays/tuples/named objects passed according to the API contract?
17. Are parameter placeholders kept out of SQL string literal quotes?
18. Are driver/ORM emulated/client-side prepare semantics understood?
19. Do you avoid constructing prepared statements from already-concatenated raw user input?
20. Are typed parameter types/lengths aligned with DB schemas where needed?
21. Are null, boolean, numeric overflow, and Unicode values validated per contract?
22. Are there tests ensuring inputs with apostrophes are processed strictly as data?

### C. Dynamic Structure, Operators, and Search Semantics

23. Are table/column/schema names selected from trusted allowlists instead of raw input?
24. Do sort fields and directions map from enums to constants?
25. Do dynamic comparison operators come from a whitelist?
26. Do you avoid binding identifiers expecting the DB to treat them as identifiers?
27. Is dialect-specific identifier quoting paired with business authorization?
28. Do `IN` lists bind elements/arrays per driver?
29. Is empty-list behavior explicitly tested, never falling back to an always-true predicate?
30. Are max list items/filter counts bounded?
31. Does `LIKE` wildcard semantics match the UX contract and escape per dialect for literal searches?
32. Are literal `%`, `_`, and escape characters tested?
33. Are page size, OFFSET, result size, and query depth bounded?
34. Do search/full-text DSLs enforce grammar/field allowlists and complexity limits?
35. Are optional filters compiled from typed schemas rather than raw where text?
36. Are raw report-builder query fragments replaced with ASTs or allowlisted operations?
37. Are collation, date/time, casts, and type coercion reviewed per DB dialect?
38. Is dynamic SQL avoided for "optimization" when static queries/typed builders suffice?

### D. ORMs, Stored Procedures, and NoSQL

39. Are ORM raw APIs (`literal`, `RawSQL`, `queryRawUnsafe`, `FromSqlRaw`) reviewed for data flow?
40. Do tagged/interpolated APIs truly bind values rather than building plain strings?
41. Have helpers coercing `FormattableString`/ASTs into raw strings been checked?
42. Do stored procedures use parameter binding inside dynamic SQL?
43. Are `SECURITY DEFINER`/definer roles/`search_path` minimized and reviewed?
44. Do Mongo/NoSQL filters enforce scalar schema types rather than accepting arbitrary operators?
45. Are Mongo aggregation pipelines owned by code rather than taken raw from clients?
46. Are Mongo update operators/projections/sort fields allowlisted?
47. Are mass assignment, operator injection, and authorization issues kept distinct?
48. Are query structures tested when users send arrays/objects/unknown fields instead of strings?
49. Do ORM upgrades and driver changes re-run regression tests?
50. Are package advisories tracked and vulnerabilities patched in query engines/drivers?

### E. Non-SQL Query Languages and AI Tools

51. Are LDAP filter values escaped/bound per LDAP **filter grammar**, not DN/SQL escaping?
52. Are LDAP attribute names/base scope/result counts bounded?
53. Do XPath values use variable binding or safe query builders?
54. Do XML parsers enforce XXE/entity/resource limits independently of XPath injection?
55. Are GraphQL variables bound downstream by resolvers to SQL/NoSQL?
56. Are GraphQL/OData fields, depth, and query complexity bounded?
57. Do full-text query-string APIs distinguish plain text from advanced DSLs per product contract?
58. Is model-generated SQL blocked from privileged direct execution?
59. Do LLM tool brokers enforce authenticated actor/action/resource authorization and approvals where required?
60. Is retrieval/memory/tool output prevented from elevation into trusted query source?

### F. Authorization, Availability, and Blast Radius

61. Are tenant/object/owner filters obtained from trusted auth context and bound?
62. Are there cross-tenant fixture tests against real databases/permissions?
63. Do web service DB roles follow least privilege without owner/superuser/DDL unless required?
64. Are migration, reporting, API, and LLM executor accounts separated where appropriate?
65. If RLS is enabled, is it tested under actual roles/pooling/session contexts?
66. Are query timeouts, connection limits, pagination, and result byte budgets enforced?
67. Are rate/concurrency limits set for expensive queries?
68. Are cancellation/rollback/idempotency policies defined for query side effects?
69. Is it verified that zero unauthorized rows are affected when input is rejected?
70. Are query timeouts/length caps avoided as substitutes for parameterization?

### G. Tests, Telemetry, and Rollout

71. Are unit tests asserting template/value separation and allowlists present?
72. Are integration tests run against real DBs/drivers rather than mocked SQL strings alone?
73. Are quotes, Unicode, reserved keywords, malformed types, and limits tested?
74. Are second-order saved filters and queue consumers tested?
75. Are positive behaviors tested for valid data containing quotes?
76. Are unknown sorts/operators/identifiers tested to reject before the DB?
77. Are property-based/fuzz tests run in isolated environments with bounded resources?
78. Are side effects/state checked after denied/errored requests?
79. Are query logs/ORM traces verified not to leak PII/secret bound values?
80. Do structured metrics use template IDs, reason codes, and bounded labels?
81. Is there a runbook for triaging DB errors, suspected injection attempts, and authorization leaks?
82. Are false positives monitored after schema/validation/ORM refactors roll out?
83. Is code-owner review required for any new raw SQL/NoSQL/query DSL sink?
84. Is a regression test added after every confirmed issue rather than merely adding a blacklist pattern?

### Short Checklist for Pull Requests

```text
[ ] User values reach the driver as bound parameters.
[ ] No f-strings/templates/concat put user values into SQL source.
[ ] Dynamic identifiers/operators/sorts use trusted enum mappings.
[ ] IN/LIKE/pagination have clear semantics and bounds.
[ ] ORM raw/SQL literal escape hatches are fully reviewed.
[ ] Stored procedures and second-order flows never concatenate data into grammar.
[ ] NoSQL filter/update/aggregation operators are server-owned.
[ ] LDAP/XPath/search DSLs use language-appropriate escaping/binding.
[ ] Tenant authorization and least-privilege DB roles are verified.
[ ] Tests cover apostrophes/Unicode/objects/arrays/invalid sorts and cross-tenant.
[ ] Query cost/output bounds, timeouts, and cancellation are in place.
[ ] No raw SQL logged with PII/secrets; regression tests and monitoring added.
```

## 49. Summary

**Concatenating user input into queries** is a foundational anti-pattern in **Injection Prevention**: the application takes low-trust data and builds **query syntax** directly from it. Once the parser can no longer tell which parts are data, quotes, operators, field names, or fragments can be interpreted as **attacker-controlled behavior**.

Rules to remember:

1. **Never build SQL literals from user strings.** Use prepared statements/bound parameters; never let values become source text.
2. **True prepared statements require an unconcatenated SQL template.** Calling an API named "prepare" does not make an already-formatted string safe.
3. **Bind values, allowlist structure.** Identifiers, operators, `ORDER BY`, and sort directions must map from trusted constants.
4. **Understand special semantics.** `IN` arrays, empty lists, `LIKE` wildcards, full-text query DSLs, and pagination require logic tailored to dialect and product contract.
5. **ORMs do not protect raw escape hatches.** `literal`, `raw`, `queryRawUnsafe`, `FromSqlRaw`, and similar helpers require source-to-sink review.
6. **Stored procedures, queues, and DB-stored settings can still suffer second-order injection.** Provenance does not disappear merely because data was persisted.
7. **NoSQL/LDAP/XPath/GraphQL have distinct grammars.** Type schemas, filter builders, variable binding, AST allowlists, and complexity limits must match the real interpreter.
8. **Query safety differs from authorization.** Bound queries missing tenant/owner filters can still expose unauthorized data; DB roles/RLS/least privilege add complementary protection.
9. **Size and performance budgets do not replace parameterization.** Short inputs can still inject; valid queries can still DoS if unbounded.
10. **Test at real boundaries.** Code review + unit builder tests + DB integration with fixtures, Unicode/apostrophes, cross-tenant checks, and no side effects prevent regressions.

**Remember:** *The durable solution is not "stripping all dangerous characters," but **ensuring user data has no path to become query syntax**. Every value must be bound, every structural choice owned by code, and every resource authorized before execution.*
