# Manual SQL Escaping: A Dangerous Anti-Pattern and How to Replace It with Parameterized Queries

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why manually replacing quotes, adding backslashes, or filtering SQL keywords via string manipulation is **not** a reliable SQL injection defense.
2. Distinguish **SQL string escaping**, **SQL literal quoting**, **identifier quoting**, **parameter binding**, **validation**, **authorization**, and **output encoding**.
3. Identify where untrusted data crosses the boundary from **value** to **query syntax** in dynamic SQL, ORM raw APIs, stored procedures, and jobs.
4. Analyze the impact of dialect, SQL mode, encoding, connection configuration, multi-pass parsing, and double escaping.
5. Design query APIs using **prepared statements/bound parameters** for values and **allowlists** for identifiers, sorting, projections, and operators.
6. Construct valid test data containing quotes/Unicode/wildcards without breaking business requirements.
7. Test **SQL query shape**, bound values, result IDs, authorization scope, DB roles, and error paths.
8. Plan the removal of manual escaping helpers, safe migration, and pre-deployment verification criteria.

> Lesson scope: The **"Manual SQL Escaping"** anti-pattern in application security and injection prevention. SQL-looking strings are used as **test data in authorized systems**, not instructions for exploiting unauthorized services.

## 1. What Is "Manual SQL Escaping"?

**Manual SQL escaping** is when a developer tries to make user data "safe" by manipulating the input string directly and then **concatenating it back into a SQL statement**. For example:

```javascript
function escapeSqlManually(value) {
  return String(value).replaceAll("'", "''");
}

function findCustomer(db, untrustedName) {
  const sql =
    "SELECT id FROM customers WHERE name = '" +
    escapeSqlManually(untrustedName) + "'";
  return db.query(sql);
}
```

Replacing `'` with `''` has meaning under **some** rules for writing SQL string literals. However, a homemade helper like the one above **does not establish a universal safety boundary** between data and SQL structure. It depends on the SQL dialect, quoting context, driver, mode, encoding, string concatenation paths, and other code branches.

**The anti-pattern lies in the application turning data into SQL source text and hoping the escaped string is always compatible with the parser.**

Preferred solution: use the driver/ORM's **parameterized query**; when dynamic structure is genuinely needed, select from fixed fragments controlled by the server.

## 2. Mental Model: Data Must Not Become Query Code

A query contains two kinds of information:

- **SQL structure:** keywords such as `SELECT`, `WHERE`, table names, column names, operators, sort direction, schema/procedure.
- **SQL values:** ID, name, status, monetary amount, timestamp, text body, search terms.

With string concatenation:

```text
User input
   │
   ▼
string replace / blacklist / quote helper
   │
   ▼
SQL source text concatenation
   │
   ▼
Database SQL parser
   │
   └── data can be interpreted as syntax
```

With value binding:

```text
Server-owned SQL statement   Client-provided data value
           │                           │
           └────────┬──────────────────┘
                    ▼
           Driver binding API
                    ▼
     Query structure + bound parameter
                    ▼
               Database
```

In the second model, **the application does not assemble SQL statements by embedding value contents into source**. The driver/protocol handles values according to the parameter context it supports. Use the API according to the driver's exact contract, and do not assume all client libraries and emulated prepares behave identically.

## 3. Example: A Name with an Apostrophe Is Not Malicious Data

A customer has the name `O'Reilly`. That is normal data.

Vulnerable code:

```javascript
const sql =
  "SELECT id FROM customers WHERE name = '" +
  customerName + "'";
```

When the input string contains a quote, the SQL literal is affected. Someone might quickly patch it with `replaceAll("'", "''")`.

However, the architectural problems remain:

- Every caller must remember to invoke the right helper.
- The helper only serves one kind of literal, not identifiers.
- Different queries may have different quoting rules.
- Another raw SQL API may bypass the helper.
- All business values become text whose encoding must be managed manually.
- If client-supplied field names/operators are also concatenated, a string-escaping helper does nothing.
- Reviewers must prove every representation and mode matches the parser.

**Preserve valid data instead of banning quotes.** Injection prevention must allow the name `O'Reilly` to be searched and stored properly while SQL source remains unchanged.

## 4. Safer Case: Placeholders as Part of the SQL Statement

PostgreSQL example using Node.js `pg`:

```javascript
async function findCustomer(db, tenantId, customerName) {
  const text =
    "SELECT id, name FROM customers " +
    "WHERE tenant_id = $1 AND name = $2";
  const values = [tenantId, customerName];

  return db.query(text, values);
}
```

Here:

1. `text` is the query structure defined by the application.
2. `tenantId` and `customerName` are passed via the parameter list.
3. Values containing quotes, semicolons, or comment-like text do not alter the query structure by themselves.
4. The driver receives typed values via its supported API.
5. The query still needs **tenant authorization**: `tenantId` must come from an authenticated principal.
6. Result projection and DB permissions still require independent policies.

**Parameter binding protects the data-to-SQL boundary**, but it does not by itself prove the query is properly authorized or not excessively expensive.

## 5. Why Does a Manual Escaping Helper Appear to Work?

Initial patches often pass a few simple examples:

```javascript
const safeLooking =
  userText.replaceAll("'", "''");
```

Then the developer tests:

- Input `Alice` -> works.
- Input `O'Reilly` -> works.
- A string containing a quote -> does not break syntax under one configuration.

This creates the impression that "SQL injection has been handled." In reality, the test only measures **one escaping variant in one parser context**.

Things left untested:

- Other queries using identifiers or sorting.
- Another environment with a different SQL mode.
- Byte encoding between application and DB differing from assumptions.
- The escaping helper being bypassed in a worker or stored procedure.
- Data being decoded again before the SQL sink.
- Input objects/numbers coerced to strings inconsistently.
- Query logic using the wrong tenant even without SQLi.
- SQL literals enclosed in quotes different from what the helper was designed for.

**An escaping operation can be a valid driver/dialect function, but it should not be hand-built into a universal SQL separation system.**

## 6. String Escaping, Identifier Quoting, and Parameterization Differ

| Technique | Target | Purpose | Limitations |
| --- | --- | --- | --- |
| **String literal escaping** | String contents inside a SQL literal | Produce literal syntax per dialect | Depends on quoting/mode; not for column names |
| **Identifier quoting** | Table/column/schema names | Produce valid identifiers per dialect | Does not allow callers to pick arbitrary identifiers |
| **Value parameter binding** | Values in driver-supported positions | Separate values from SQL statement structure | Does not replace identifiers/operators/keywords |
| **Type/schema validation** | User/queue API inputs | Check type, range, enum, length, semantics | Not SQL source separation |
| **Authorization** | Principal, object, tenant, action | Decide access/modification rights | Not SQL escaping |
| **Output encoding** | HTML/CSV/log/email/JS output | Prevent downstream parsers from interpreting data | Does not prevent SQLi at DB input |

A DB driver function may support escaping identifiers or SQL literals for the exact dialect; it must still be used for **the right purpose and with the right connection configuration**. For **user values**, choose binding instead of manual escaping whenever possible.

## 7. SQL Syntax Changes by Data Position

Three different positions:

```sql
-- 1. VALUE: parameterization fits.
SELECT id FROM orders WHERE status = $1;

-- 2. IDENTIFIER: a placeholder is not a column name.
SELECT id FROM orders ORDER BY created_at;

-- 3. KEYWORD/DIRECTION: must be selected by the server.
SELECT id FROM orders ORDER BY created_at DESC;
```

A helper like `escapeSql(value)` cannot know whether the caller needs:

- A literal in single quotes.
- An identifier in double quotes/backticks/another syntax.
- A numeric expression.
- An operator.
- A table/schema selector.
- A raw JSONPath/SQL path expression.
- A dynamic fragment inside a stored procedure.

**No string replacement operation can substitute for grammar and authorization decisions.** Start by designing **APIs that do not accept raw SQL syntax** from users.

## 8. Escaping Apostrophes by Doubling: Contextual Limitations

In many SQL dialects, to write a literal containing an apostrophe in **SQL source**, there is a rule to double single quotes. This is syntax knowledge, not a recommendation to assemble SQL from untrusted input.

Example of a hardcoded literal:

```sql
SELECT 'O''Reilly' AS display_name;
```

Problem with manually escaped code:

```javascript
const escaped = name.replaceAll("'", "''");
const sql = "SELECT id FROM users WHERE name='" + escaped + "'";
```

That approach only targets characters inside a **quoted string literal** of one assumed grammar. It does **not** handle:

- Client-selected column/table names.
- SQL code outside quoted literals.
- SQL modes with different backslash handling rules.
- Separate numeric/datetime formatting branches.
- Query fragments built from secondary transformed data.
- Code paths that do not call the helper.

If the DB driver supports placeholders, **do not turn SQL string literal syntax into a homemade security processing API**.

## 9. Backslashes: Not a Universal Rule Across Database Engines

Another fix adds backslashes:

```javascript
function manualEscape(value) {
  return String(value)
    .replaceAll("\\", "\\\\")
    .replaceAll("'", "\\'");
}
```

However, backslash semantics inside string literals **differ across dialects, SQL modes, and quoting contexts**. For instance, one DBMS has a mode disabling backslash escapes; another treats backslashes as ordinary characters in standard SQL strings by default.

Several risks:

1. Escaping is written for DBMS A, then the app migrates to DBMS B.
2. Unit tests assume parser rules different from production.
3. Connection pools contain sessions with differing modes.
4. DB migrations/scripts parse literals differently from the application SQL driver.
5. Handlers invoke escaping in different orders.
6. A string is escaped twice and data lookups return wrong results.

**Do not copy backslash escaping across PostgreSQL, MySQL, SQLite, SQL Server, or different drivers.** Use the backend's proper binding API.

## 10. SQL Mode and Connection State: Same Text Can Change Meaning

A SQL engine can alter parsing/quoting rules based on connection/session settings, such as modes controlling backslash handling or quote interpretation.

Distinguish between:

- **Database version/dialect:** PostgreSQL, MySQL, SQL Server, SQLite, Oracle.
- **Session SQL mode/config:** how string/identifier semantics are processed.
- **Connection character set:** how application bytes are interpreted.
- **Driver prepared statement behavior:** server-side prepare vs client-side emulation.
- **Stored procedure execution context:** may differ from the application.
- **Connection pool reuse:** state can leak/mismatch if the application mutates session config itself.

A helper `escapeSql(string)` only takes a string and knows nothing about **session parser state**. Even a library escaping API must be called with **the exact connection** if it depends on encoding/config; for regular values, still prefer binding.

**When writing regression tests, use the actual DB engine/driver/mode**, and do not use a SQLite test to claim safety for a MySQL production configuration.

## 11. Character Sets, Multibyte, and Byte-Level Assumptions

Homemade escaping usually operates on JavaScript/Python strings or bytes in one layer's encoding. However, the database parser reads SQL in the **connection's actual character set**.

Issues to check:

- Mismatches among UTF-8, legacy encodings, and client library conversions.
- Multi-byte sequences that can contain/transform special bytes depending on encoding.
- How a library counts bytes vs how the application counts code points.
- Whether invalid encoding is replaced, rejected, or normalized.
- Whether escaping happens before or after encoding conversion.
- Encoding bytes across queues/exports/imports changing representation.
- Whether the driver and server use the same session encoding.

Several historical SQLi issues involved **mismatches between an escaping routine and character-set interpretation**; hence this is not a problem solvable merely by regexes looking for quotes.

**Rule:** do not construct SQL source via byte/text transformations when the driver already provides typed parameters. Also configure connection encoding properly and test against the real setup.

## 12. Unicode Normalization Is Not SQL Escaping

Different Unicode forms can look identical; some fields also have case folding/normalization policies.

For example:

```javascript
const normalized = displayName.normalize("NFC");
```

Normalization is useful for goals such as **consistent storage/search**, but must not be treated as a SQL injection defense:

- Unicode NFC/NFKC does not make raw SQL concatenation safe.
- Normalizing before/after escaping can alter representation.
- Valid strings can contain quotes or SQL-looking text even after normalization.
- Passwords, tokens, and signed bytes may not be allowed to be normalized.
- Length must be checked against UTF-8 bytes or a specific policy.
- DB collation and uniqueness may differ from application comparisons.

A sensible pipeline:

```text
Input
  -> parse/normalize per field-specific contract
  -> validate shape/range/length
  -> bind as query parameter
  -> DB/authorization/constraints
```

**Normalization and SQL parameterization are two separate responsibilities.**

## 13. Semicolons, Comment Markers, NUL, and Control Characters

A common approach is banning a list of characters or substrings:

```text
;  --  /*  */  #  '  "  \
```

However, their meaning depends on **parser context**. A semicolon inside a **bound string value** is just data; `--` in a filename or note can also be valid text. Conversely, if the application concatenates untrusted text into query structure, banning a few sequences does not guarantee safe parsing.

Factors to examine:

- Whether the driver allows multiple statements.
- Comment syntax varying by dialect, whitespace, and config.
- Whether NUL/control chars are rejected, truncated, or encoded by the library.
- Newlines and whitespace carrying meaning in SQL grammar.
- Data decoding changing byte sequences after validation.
- Error handling returning raw SQL, increasing data exposure risk.

**Do not use a "set of bad characters" as a security boundary.** Use bound parameters for values; if a field forbids control characters, reject it per the **data contract**, not in hopes of blocking all SQL grammar.

## 14. Anti-Pattern: Blacklisting SQL Keywords

Some systems strip words like `SELECT`, `UNION`, `DROP`, or `OR`:

```javascript
// DO NOT DO THIS: corrupts data and does not make the query safe.
function stripSqlKeywords(input) {
  return String(input).replace(
    /\b(SELECT|UNION|DROP|OR)\b/gi,
    ""
  );
}
```

Problems:

1. Valid names or comments may contain these words.
2. SQL dialects have many different operators/expressions.
3. Casing, Unicode, comments, and tokenization are complex.
4. Filtering text alone does not protect identifier/operator positions.
5. Raw SQL fragments from internal services may bypass the filter.
6. A parser or query builder may transform input after filtering.
7. The function can alter data into different values and cause business bugs.
8. A code path not going through the filter remains at risk.

**Keyword blacklisting is neither a SQL parser nor parameterization.** If the product needs to ban a word for business-content reasons, define a clear policy; do not turn that policy into a proof against SQL injection.

## 15. Anti-Pattern: Regex "Allowing Only Safe Characters"

Example:

```javascript
// Too strict for human names and does not replace SQL binding.
if (!/^[A-Za-z0-9_]+$/.test(customerName)) {
  throw new Error("Unsafe name");
}
```

Even if an ID field truly has a contract consisting only of ASCII alphanumerics, **banning characters outside a regex does not make raw SQL concatenation safe**:

- Another field may be more flexible (name, address, description).
- Other input variants like numbers, arrays, and enums may be concatenated into queries.
- Dynamic identifiers/sort operators still need server-owned mappings.
- Queries can still have broken authorization even when values are purely alphanumeric.
- Regex configuration may allow unexpected patterns.
- Double decoding makes the regex inspect one representation while the sink sees another.

**Use regexes for domain validation when required by the contract; use parameter binding for SQL safety.** The two checks serve different properties.

## 16. Anti-Pattern: Escape Early, Concatenate Later, Then Escape Again

A legacy system may have a flow like:

```text
HTTP input
  -> controller calls escapeSql()
  -> service stores escaped string
  -> job reads escaped string
  -> repository calls escapeSql() again
  -> concatenates SQL
```

Consequences:

- Quotes get doubled multiple times, and data no longer matches.
- An escaped field gets stored as "data" with the wrong canonical representation.
- The app cannot distinguish raw text from SQL literal fragments.
- New writers omit one layer while readers still rely on two escaping layers.
- Search queries and inserts yield inconsistent results.
- Another downstream sink interprets `''` with its own semantics, risking output corruption or another injection.

**Never use a "SQL-escaped string" as a long-term domain data type.** Store real values as data; when querying, bind via the driver API. If the DB already holds data mangled by double escaping, run a **verified migration**, not a blind mass replacement.

## 17. String Escaping Does Not Protect Table/Column Identifiers

A flawed example:

```javascript
const column = escapeSqlManually(req.query.sortBy);
const sql =
  "SELECT id, name FROM customers ORDER BY " + column;
```

A column name is a **SQL identifier**, not a SQL string literal. A helper meant for quotes inside strings cannot turn arbitrary input into a valid or authorized column name.

Replace with a registry:

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "name",
  createdAt: "created_at",
  id: "id",
});

function getSortColumn(field) {
  if (typeof field !== "string" ||
      !Object.hasOwn(SORT_COLUMNS, field)) {
    throw new TypeError("Unsupported sort");
  }
  return SORT_COLUMNS[field];
}
```

**Only values from a server-controlled map** enter SQL structure. A dedicated identifier-quoting API may be needed for genuinely dynamic administrative schemas, but **proper quoting does not by itself prove the caller is allowed to select that object**.

## 18. Dynamic ORDER BY: Allowlist Field and Direction Separately

A query often needs both column and direction:

```javascript
// UNSAFE: field/direction become arbitrary syntax.
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + sortField + " " + direction;
```

Permitted design:

```javascript
const SORT_FIELDS = Object.freeze({
  createdAt: "created_at",
  amount: "amount_cents",
  id: "id",
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function makeOrderBy(field, direction) {
  if (!Object.hasOwn(SORT_FIELDS, field) ||
      !Object.hasOwn(SORT_DIRECTIONS, direction)) {
    throw new TypeError("Invalid sort");
  }
  return "ORDER BY " + SORT_FIELDS[field] + " " +
    SORT_DIRECTIONS[direction] + ", id ASC";
}
```

When invoked, the query text combines `makeOrderBy` with static SQL, while `tenantId`, `status`, and `limit` are all bound.

Notes:

- Fields in the allowlist still need a **field visibility policy**.
- Sorting by sensitive data can leak information via ordering.
- Limits and deadlines must be present.
- Ties need deterministic secondary ordering to support pagination.
- Unknown values must be rejected, never falling back to raw input.
- Unit tests verify SQL text belongs only to the set of approved shapes.

## 19. Dynamic Table/Schema Names: Do Not Use String Escaping as a Solution

Some multi-tenant applications try:

```javascript
const sql = "SELECT * FROM tenant_" +
  escapeSqlManually(tenantId) + ".orders";
```

This is an **identifier + tenant authorization + schema routing** problem, not literal escaping.

Preferred design directions:

1. Use a **shared schema** with a `tenant_id` predicate/RLS if the architecture permits.
2. Or use a **server-owned tenant-to-schema registry**, never letting requests pick raw schemas.
3. Map only authenticated tenant identities to approved schema identifiers.
4. If dynamic quoting is needed, use proper **driver/dialect identifier quoting**.
5. The runtime DB role may access only required resources.
6. Do not allow arbitrary schema/table/partition names entered by models/clients.
7. All routes/jobs/caches share the authorized tenant context.
8. Test tenant A/B and missing/invalid mappings.
9. Have no admin-role fallback when schema lookup fails.
10. Maintain migrations/versioning and test queries against the real DB engine.

**Even a properly quoted SQL identifier can select the wrong table** if authorization or routing is broken.

## 20. LIKE and Wildcards: A Different Boundary from SQL Injection

A query:

```sql
SELECT id FROM customers
WHERE tenant_id = $1 AND name LIKE $2;
```

already binds the pattern value. However, `%` and `_` inside the **bound value** still carry **LIKE wildcard semantics**. This is a **filter-semantics** issue, not necessarily SQL syntax injection.

If the business needs to search for a **literal substring**, escape wildcard characters per the SQL dialect:

```javascript
function literalLikePattern(text) {
  if (typeof text !== "string" || text.length > 100) {
    throw new TypeError("Invalid text");
  }
  return "%" +
    text.replace(/[!%_]/g, char => "!" + char) +
    "%";
}

// PostgreSQL example:
// WHERE tenant_id = $1
//   AND name LIKE $2 ESCAPE '!'
```

Test with `100% ready`, `name_with_underscore`, and similar records to verify **exact matching semantics**.

**LIKE pattern escaping can still be needed even when SQL is parameterized**, but must not be confused with manually escaping SQL statement source.

## 21. IN Lists: Do Not Concatenate a CSV of Values into SQL

Anti-pattern:

```javascript
// UNSAFE: building a SQL value list from client IDs.
const sql =
  "SELECT id FROM orders WHERE id IN (" +
  request.body.ids.join(",") + ")";
```

A PostgreSQL example using an array parameter:

```sql
SELECT id FROM orders
WHERE tenant_id = $1
  AND id = ANY($2::uuid[]);
```

Required contract:

- Input is an array, not a raw CSV string.
- Limit element count, e.g., 1–100.
- Parse each ID into the appropriate format/type.
- Query IDs within the **authorized tenant scope**.
- Empty lists have expected semantics, usually returning empty, **not omitting WHERE**.
- Handle duplicate IDs per domain rules.
- If the DB does not support an equivalent array parameter, generate a **bounded number of placeholders** and bind each value.
- Do not turn an ID parsing failure into an unfiltered query.

**Escaping each ID and calling `join(",")` does not replace parameter binding.**

## 22. Numeric Values Should Not Be Trusted Just Because They Lack Quotes

Some code skips escaping because it assumes user input is a number:

```javascript
const sql =
  "SELECT id FROM orders LIMIT " + req.query.limit;
```

This is still raw concatenation if `limit` is a string that has not been parsed properly. Better approach:

```javascript
function parsePageSize(input) {
  if (typeof input !== "number" ||
      !Number.isSafeInteger(input) ||
      input < 1 || input > 100) {
    throw new TypeError("Invalid page size");
  }
  return input;
}
```

If an HTTP query parameter is a string, parse it **at the transport boundary** according to the published grammar without implicit coercion. Use bound `LIMIT` where supported by driver/DB, such as PostgreSQL `LIMIT $1`.

**Numeric input validation serves type/range/resource budgets; value binding continues to maintain the syntax boundary.** Do not concatenate raw number strings merely because they "look numeric."

## 23. LIMIT/OFFSET, Query Cost, and Availability

A SQL query can be safe against injection yet still overly expensive:

```sql
SELECT id FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC
LIMIT $2 OFFSET $3;
```

A public API should:

- Validate `limit` as an integer within the allowed range.
- Validate `offset` is non-negative and not overly large, or use cursor/keyset pagination.
- Ensure sort fields have an appropriate strategy/index.
- Apply query deadlines/connection timeouts.
- Cap the number of joins/filters or query complexity.
- Enforce per-user/tenant rate and concurrency limits.
- Never fall back to an unbounded query if `limit` is invalid.
- Track row count/latency/timeout metrics.

**Escaping does not solve query cost.** Prepared statements also do not by themselves stop DoS via legitimate expensive queries.

## 24. SQL Strings Inside JSON, CSV, Queues, or DB Are Still Data

A stored payload might look like a SQL fragment:

```json
{
  "reportFilter": {
    "field": "status",
    "operator": "eq",
    "value": "paid"
  }
}
```

Or a legacy row has:

```json
{
  "whereClause": "status = 'paid'"
}
```

Valid JSON parsing does not prove `whereClause` is trusted SQL. Design instead:

```text
API / stored JSON / queue
  -> strict typed filter schema
  -> allowlisted field & operator
  -> bound value
  -> scoped SQL query
```

Bound depth, filter node count, value types, tenant scope, and query cost. Do not accept arbitrary SQL/JSONPath fragments when the business only needs a simple filter.

**A JSON string containing single/double quotes does not need "SQL sanitization" before storage**; it needs to be used as a value. If treated as an executable filter DSL, it needs a dedicated parser/allowlist.

## 25. ORMs Are Not a License to Use Arbitrary Raw SQL

Popular ORMs typically support value binding via structured query APIs, yet **escape hatches** still exist:

- `rawQuery(sql)` and `execute(sql)` taking SQL strings.
- `text(...)`/`literal(...)`/`Raw(...)` depending on the library.
- Dynamic sort/select from users without allowlists.
- String interpolation into named queries.
- Native SQL queries used in migrations/reports.
- Framework query helpers or extensions bypassing the ORM builder.
- Some template query APIs distinguish **unsafe raw** from **parameterized templates**; use the exact API of the deployed version.

Anti-pattern:

```typescript
// PSEUDOCODE: API names vary by ORM; the pattern is what matters.
const sql =
  "SELECT id FROM users WHERE name = '" +
  escapeSqlManually(name) + "'";
return orm.executeRaw(sql);
```

Right direction:

```text
ORM typed predicate:
  user.name == boundName

Or DB driver:
  SQL = "... WHERE name = ?"
  values = [boundName]
```

**An ORM only protects the query-construction paths you use correctly.** Audit raw methods, query fragments, report helpers, and stored procedures as well.

## 26. Java/JDBC: Prepared Statements Instead of String Concatenation

Anti-pattern:

```java
// UNSAFE: doubling quotes manually.
String escaped = name.replace("'", "''");
String sql =
    "SELECT id FROM users WHERE tenant_id = '" +
    tenantId + "' AND name = '" + escaped + "'";

// Statement.executeQuery(sql) executes concatenated SQL source.
```

Prepared JDBC:

```java
String sql =
    "SELECT id, name FROM users " +
    "WHERE tenant_id = ? AND name = ?";

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, authorizedTenantId);
    stmt.setString(2, name);

    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Only use authorized fields.
            String id = rs.getString("id");
            // Build approved response DTO here.
        }
    }
}
```

Notes:

- `authorizedTenantId` is authenticated and authorized by the application.
- Match types to columns, such as UUID binding if required by driver/DB.
- `PreparedStatement` does not allow binding table/column names as values.
- For dynamic `ORDER BY`, use an enum-to-column allowlist.
- Connection/schema/role/transaction can still be wrong and need integration tests.
- Do not log raw SQL values/secrets on exception.

**Do not build an "already-escaped" SQL string first and pass it as a bound value**; that alters the original data and usually causes double escaping.

## 27. Python DB-API: Placeholders Are Determined by the Driver

Unsafe:

```python
def find_user(conn, name):
    escaped = name.replace("'", "''")
    sql = "SELECT id FROM users WHERE name = '" + escaped + "'"
    return conn.execute(sql).fetchall()
```

With Python `sqlite3`:

```python
import sqlite3

def find_user(conn: sqlite3.Connection, name: str):
    if not isinstance(name, str):
        raise TypeError("name must be a string")
    return conn.execute(
        "SELECT id, name FROM users WHERE name = ?",
        (name,),
    ).fetchall()
```

With a different PostgreSQL driver, placeholder syntax may be `%s` or named placeholders. Do not swap `?` for `%s` if the API does not support it; **read the contract of the driver in use**.

A common mistake: using Python string interpolation `%`, f-strings, or `.format()` to "pass parameters." That is purely string manipulation.

```python
# NOT parameter binding:
sql = "SELECT id FROM users WHERE name = '%s'" % name

# Correct for drivers supporting DB-API %s placeholders:
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (name,),
)
```

**Parameters must be passed as a separate argument to the execute API**, not inserted into SQL source via a formatter.

## 28. Node.js/PostgreSQL: Values Array Differs from JavaScript Template Strings

Unsafe:

```javascript
const sql =
  "SELECT id FROM users WHERE email='" +
  email + "'";
const result = await client.query(sql);
```

Correct with `pg`:

```javascript
async function findUserByEmail(client, tenantId, email) {
  if (typeof email !== "string" || email.length > 320) {
    throw new TypeError("Invalid email value");
  }

  const text =
    "SELECT id, email FROM users " +
    "WHERE tenant_id = $1 AND email = $2";
  const values = [tenantId, email];

  const result = await client.query(text, values);
  return result.rows;
}
```

Notes:

- `320` only illustrates an example limit; real email address policy must be designed separately.
- SQL escaping does not replace email validation or object access checks.
- If there is a dynamic table name, `$1` does not represent an identifier.
- Do not use JavaScript template interpolation to insert untrusted values into SQL source.
- Query code remains responsible for limits/tenant/column projection.
- Unit tests verify SQL text stays stable as input varies; integration tests verify actual DB semantics.

**A programming language's string template is not by itself a SQL parameterization API.**

## 29. PHP/PDO: Parameter Binding and Emulated Prepares Mode

Unsafe:

```php
<?php
// DO NOT concatenate strings, even with a homemade escape helper.
$sql = "SELECT id FROM users WHERE email = '" .
       str_replace("'", "''", $email) .
       "'";
?>
```

A PDO pattern:

```php
<?php
$stmt = $pdo->prepare(
    'SELECT id, email FROM users WHERE tenant_id = :tenant AND email = :email'
);

$stmt->execute([
    ':tenant' => $authorizedTenantId,
    ':email' => $email,
]);

$rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
?>
```

With PDO, understand:

- `prepare()` and bound values are the **right API direction**.
- Native prepared statements vs emulation depends on driver/config.
- **Emulated prepares** may substitute/bind values client-side; do not assume all drivers/dialects/modes always share identical semantics with native prepare.
- Production configuration must be verified per driver/version; when feasible and appropriate, prefer native prepares.
- Parameter naming and support for repeated named placeholders can have differences.
- Identifiers/`ORDER BY` still need allowlists.
- Input types/permissions must not be skipped.
- Verify DB-specific behaviors with real integration tests.

**"PDO has prepare so everything is safe" is false if code still builds SQL structure with raw input.**

## 30. Go `database/sql`: Driver Placeholders and Parameter Binding

PostgreSQL-style driver example:

```go
package repository

import (
    "context"
    "database/sql"
)

func FindUser(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    email string,
) (*sql.Rows, error) {
    return db.QueryContext(
        ctx,
        "SELECT id, email FROM users "+
            "WHERE tenant_id = $1 AND email = $2",
        tenantID, email,
    )
}
```

Key points:

- Placeholder syntax (`$1`, `?`, etc.) depends on driver/dialect.
- `database/sql` takes query + separate arguments without requiring manual escaping by the application.
- Context/deadlines and connection settings matter.
- Callers must `Close()` rows and handle errors according to contract.
- Raw `fmt.Sprintf` formatting values into SQL is not binding.
- Tenant ID must come from trusted context.
- Dynamic SQL structure must come from allowlisted fragments.

This example only illustrates the query call; a production repository should map rows to typed DTOs with proper cleanup and error policy.

## 31. MySQL: SQL Mode and "Real Escape" Are Not a Universal Policy

Historically, SQL client APIs offered connection-aware escape functions, yet using a connection/mode-aware escape function is **not** a reason to revert to building SQL manually as strings.

Investigate if a legacy system uses string escaping:

- Actual database server version and `sql_mode`.
- Connection character set configured via official API.
- Whether the escape routine depends on connection state.
- Any SQL modes affecting backslashes/quoting.
- Whether app and server agree on encoding.
- Whether raw SQL structure exists outside literals.
- Whether code calls escaping before or on a different transaction/connection.
- Whether stored procedures/triggers use separate dynamic SQL.
- Whether tests run on the exact driver/server configuration.

**Fix direction:** migrate values to bound parameters via the driver. If a special migration tool must process literals/identifiers, use the vendor-supported API and restrict/trust sources; do not copy homemade helpers for broad reuse.

## 32. PostgreSQL: Quote Literal and Identifier APIs Also Have Limits

PostgreSQL provides ways to construct dynamic SQL database-side, such as `format()` with specifiers for literals/identifiers or PL/pgSQL `EXECUTE ... USING`.

Illustrative example inside a **PL/pgSQL function**:

```sql
-- Value binding in dynamic SQL.
EXECUTE
  'SELECT id FROM orders WHERE tenant_id = $1 AND status = $2'
USING authorized_tenant_id, requested_status;
```

If table or column names genuinely must be dynamic, require a **server-owned allowlist** and quote identifiers using the dialect API; do not let clients pick arbitrary schemas merely because an identifier can be quoted.

In many cases `quote_literal()` or `format('%L', value)` can produce syntactically valid literals, yet they **do not change caller privileges, do not automatically protect other dynamic SQL fragments, and do not replace value binding when `EXECUTE ... USING` can be used**.

RCA/code review must distinguish:

- `%I`: identifier syntax.
- `%L`: literal syntax.
- `USING`: binding values.
- Raw `%s` in dynamic queries: requires strict verification of source and context.

**SQL-building APIs with clear semantics still require proper usage; a function named "quote" does not prove the entire query is safe.**

## 33. Stored Procedures: Client Parameterization Is Not Automatically Safe Inside

An application might call:

```sql
CALL app.search_orders($1, $2);
```

and assume SQL injection is gone. Yet the stored procedure body might concatenate `$2` into a dynamic statement.

Structural anti-pattern example:

```text
Stored procedure:
  receives request_filter as string
  constructs "SELECT ... WHERE " + request_filter
  executes dynamic SQL
```

Controls:

1. Procedures accept **typed values** and operation-specific arguments, not raw filter text.
2. Dynamic SQL uses `EXECUTE ... USING` or equivalent for values.
3. Identifiers/operators must come from an approved server-controlled registry.
4. Procedures enforce appropriate tenant/action/row-level authorization.
5. Review owner/definer privileges and database grants.
6. Check `search_path`/function resolution per DB dialect when needed.
7. Enforce query/output/time budgets.
8. Database integration tests run under the runtime role, not just superuser.
9. APIs do not log raw procedure arguments/secrets.
10. Procedures are versioned/tested alongside schema migrations.

**A prepared call at the application boundary does not prove the stored procedure body preserves data/syntax separation.**

## 34. Second-Order SQL Injection: Stored Data Is Not Automatically Trusted

An input might be saved into `saved_report.filter`, then read back by a background job and concatenated into SQL source:

```text
T0: User configures report filter.
T1: DB stores config.
T2: Scheduled job reads config.
T3: Worker constructs dynamic SQL from stored filter text.
```

At T1 no bug may have fired yet; the issue occurs at **T3**.

Check:

- Origin/provenance of the stored config.
- DB column type: data values or legacy SQL snippet?
- Do all writers (admin UI, API, ETL, migration) share the same contract?
- Does the worker revalidate schema/ownership/version?
- Is there raw SQL concatenation in the job/report builder?
- Under which role/tenant does the query execute?
- Do caches/queues hold invalid filters after a patch?
- Is migration from raw clauses to a typed DSL required?
- End-to-end test from create -> store -> read -> execute?
- Is there an output artifact/access policy after querying?

**Never trust a string simply because it was read from the database.** It can still be untrusted data stored earlier.

## 35. Double Decoding and Canonicalization Drift

A system might behave as follows:

```text
HTTP percent-encoded input
  -> URL decode
  -> validation
  -> database stores representation
  -> job reads + HTML decode
  -> SQL helper concatenates value
```

An early filter may inspect representation A, while the SQL parser receives representation B.

Analysis:

1. Define precisely which step decodes per the transport protocol.
2. Do not decode multiple times outside the documented contract.
3. Normalize per field semantics, not with a global sanitizer.
4. Validate **after** intentional representation conversions.
5. Bind the **final value** into SQL.
6. Do not escape into SQL syntax and store it in the DB as business data.
7. Workers/queues/microservices must share the schema version.
8. Test Unicode, percent escapes, quotes, and control chars on synthetic fixtures.

**Even when canonicalization is done right, raw string concatenation remains risky.** Parameter binding is not replaced by a chain of complex transforms.

## 36. Error Handling and Logs: Do Not Turn Escaping Failures into Data Exposure

When a SQL builder fails, an application might:

- Return SQL syntax errors or statement text to the client.
- Log full parameter values containing PII/secrets.
- Retry with a more permissive raw query.
- Drop the `WHERE` filter if the query fails.
- Fall back to an elevated DB role.
- Save failing query strings into broadly accessible shared logs.
- Use an error message as proof of an "attack" even when the input is merely a valid name.

Good design:

- Map DB errors to **controlled domain/public errors**.
- Log operation/query-shape ID, request ID, and error category.
- Do not log raw SQL params/secrets by default.
- Never fall back to broader queries or higher privileges.
- Track metrics for validation rejects, query latency, timeouts, and constraint violations.
- Use structured logging and bound label lengths.
- Triage incidents based on query behavior and side effects, not payload strings alone.

**Fail closed when binding/validation fails, but do not confuse infrastructure errors with a client "definitely attacking."**

## 37. False Positives: Securing by Banning Unusual Valid Data Misses the Mark

A homemade filter expression can cause:

- Failure to save personal names containing apostrophes.
- Failure to search products containing semicolons in their names.
- Banning words in academic text such as "SELECT", "DROP", or "UNION".
- Loss of non-ASCII Unicode/emoji information.
- Mutating text into different values before storage.
- Poor handling of valid street addresses, quotes, markdown, or code samples.
- Inconsistent error messages between API and worker.
- Developers finding ways to bypass the "sanitizer" in critical code paths.

A proper design distinguishes:

**Valid data that looks like SQL:** accept and store/search as a bound value.

**Data violating schema:** reject by type, length, enum, or business rules.

**Data attempting to control SQL grammar:** disallowed from entering query structure by API design.

**Authorized user performing valid work:** runs within proper tenant/fields/resource limits.

To test effectively, the suite must include **positive tests**. If every string containing a quote is blocked, a test saying "no SQL injection" might pass while the product remains functionally broken and the raw SQL root cause persists.

## 38. SQL Injection Differs from Authorization Flaws and Bad Predicates

A query with placeholders is safe regarding SQL source:

```sql
SELECT id
FROM orders
WHERE tenant_id = $1 AND status = $2
   OR amount_cents > $3;
```

However, `AND`/`OR` precedence allows the `amount_cents > $3` branch to bypass the tenant filter.

Test separately:

1. **SQL injection prevention:** can values alter query text or SQL AST?
2. **Authorization:** does `tenant_id` come from authenticated context and govern every branch?
3. **Business semantics:** do status/amount filters combine with the right logic?
4. **Data minimization:** does the query select only approved columns?
5. **Cost:** are result count/timeout unbounded?

If business logic wants OR scoped inside the tenant, require:

```sql
SELECT id
FROM orders
WHERE tenant_id = $1
  AND (status = $2 OR amount_cents > $3);
```

**A prepared query can still leak unauthorized data.** Do not write an RCA as "SQL injection" when it is actually an authorization/query-grouping bug, and vice versa.

## 39. Least Privilege Is Complementary Defense, Not Escaping

When a query engine allows statements to run under a highly privileged role, potential impact increases.

Controls:

- Runtime DB role has permissions only for required tables/operations.
- Separate schema migration/admin roles from request-path roles.
- Use RLS or tenant-scoped views when architecturally appropriate.
- Review definer/invoker permissions on stored procedures and functions.
- Never fall back to superuser on permission denied.
- Enforce query timeouts/row limits and connection quotas.
- Restrict DB network access.
- Keep secrets/credentials out of logs and prompt/tool responses.
- Audit by operation ID/query shape rather than raw PII.
- Use transaction isolation and constraints to protect state.

However, a low-privilege role **does not fix query structure injection**; it only limits what is affected if a bug exists.

**The design must both eliminate raw SQL interpolation and constrain blast radius while protecting data per tenant/ACL.**

## 40. Architecture Diagram: Separating SQL Grammar from the Domain Layer

```mermaid
flowchart TD
    A["HTTP / RPC / queue / import"] --> B["Strict typed input schema"]
    B --> C["Authenticate and authorize principal"]
    C --> D["Domain query intent"]
    D --> E["Repository approved filter AST"]
    E --> F["Fixed SQL statement + parameter values"]
    F --> G["Driver binding API"]
    G --> H["DB role / RLS / constraints"]
    H --> I["Scoped rows / minimal DTO"]
    I --> J["Output context encoding"]
    K["Raw escape helper"] -. "Do not use for untrusted values" .-> F
    L["Unit + integration + tenant security tests"] -.-> E
    L -.-> G
    L -.-> H
```

Key takeaways:

- Users request only **query intent** (permitted fields/values/operations), never supplying SQL source.
- Domain/service verifies authorization, target resources, and query budgets.
- The repository selects structure from reviewed code/registries.
- Values enter the driver via parameter lists.
- The DB enforces constraints/privileges within appropriate scope.
- Results undergo field minimization and display-sink encoding rather than returning raw entities.
- Tests observe exact SQL text/params, query results, and authorization boundaries.

**Different frameworks/ORMs may be used, yet the invariant "untrusted values never become SQL grammar" stays constant.**

## 41. Codebase Audit: Finding Every Manual SQL Escaping Helper

An anti-pattern elimination campaign should inventory:

- Functions named `escapeSql`, `sqlEscape`, `quoteSql`, `sanitizeSql`, `cleanQuery`.
- `replace("'", "''")` or `replaceAll("\\", "\\\\")` near SQL builders.
- `mysql_real_escape_string`/library string-escape APIs in legacy code.
- `String.format`/`sprintf`/f-strings/template literals containing `SELECT`/`WHERE`/`UPDATE`.
- Raw ORM queries using string concatenation.
- Stored procedure `EXECUTE` dynamic SQL and format specifiers.
- SQL built in batch exporters, analytics, migrations, importers, and admin CLIs.
- Dynamic identifiers, sorting, projection, schema routing, and JSONPath.
- Generic query helpers accepting `whereClause`/`orderClause` strings.
- Fallback branches when validation/ORM fails.
- Helpers placed in shared libraries and called by multiple services.

Do not immediately flag every `escapeSql` occurrence as a bug: an internal-only migration may use proper trusted literal quoting via an official API. Still, **verify source, sink, and authorization**, without trusting function names.

**Code search is only discovery; confirmation requires tracing to the execution path and actual parser.**

## 42. Migration Plan: Removing Escaping Helpers Without Breaking the System

A phased plan:

### Phase 1 — Map the Paths

1. Identify all callers and query sinks of the helper.
2. Classify value positions vs structural positions.
3. Record DB driver/dialect/version/session mode/encoding.
4. Identify fields that may already be stored as SQL-escaped text.
5. Establish baseline behavior using synthetic fixtures and tenant A/B.
6. Assess DB roles/grants and blast radius.
7. Add a CI gate or static check for **new unsafe SQL concatenation**.

### Phase 2 — Replace with Typed Interfaces

1. Build fixed statements and parameter lists.
2. Route dynamic identifiers through enums/registries, not raw strings.
3. Bind arrays/numbers/dates by type.
4. Pass authorization context into query interfaces.
5. Set max filters/page sizes and output projections.
6. Remove raw query fallbacks on errors.
7. Separate stored data from SQL literal representations.

### Phase 3 — Migrate Endpoint/Worker by Endpoint/Worker

1. Fix in groups of easily verifiable operations.
2. Add fail-before/pass-after unit tests where safe repros can be built.
3. Add integration tests on the compatible DB engine/driver.
4. Compare authorized results and positive business behavior.
5. Ensure jobs/caches/retries use the new builder.
6. Canary/roll out with monitoring, never re-enabling unsafe paths on error.

### Phase 4 — Prevent Recurrence

1. Deprecate/remove the helper and unnecessary raw query interfaces.
2. Track exceptions with owner/justification/expiry.
3. Add review patterns and automated checks.
4. Track orphaned stored escaped data/migrations.
5. Run mutation/cross-tenant tests in CI.
6. Write a runbook if SQL mode/driver upgrades cause drift.

**Do not run a global search-and-replace turning every `escapeSql(value)` into `value`**, as that keeps raw SQL concatenation intact and causes worse regressions.

## 43. Typed Filter API: Replacing Raw SQL Fragments with Business Intent

A public API can accept:

```json
{
  "filters": [
    {"field":"status","op":"eq","value":"paid"},
    {"field":"total","op":"gte","value":5000}
  ],
  "sort":"createdAt",
  "direction":"desc",
  "limit":20
}
```

Instead of:

```json
{
  "where":"status='paid' OR 1=1",
  "orderBy":"created_at DESC"
}
```

Contract design:

```typescript
type OrderFilter =
  | { field: "status"; op: "eq"; value: "draft" | "paid" | "cancelled" }
  | { field: "total"; op: "gte"; value: number };

type OrderQuery = {
  filters: OrderFilter[];
  sort: "createdAt" | "total";
  direction: "asc" | "desc";
  limit: number;
};
```

For the query builder:

- Validate runtime types; do not trust TypeScript casts.
- Reject unknown fields/operators and unexpected nested objects.
- Bound filter/branch counts, values, and array lengths.
- When OR is needed, construct an AST with explicit precedence.
- Tenant filters must wrap outside the entire client filter tree.
- Select SQL fragments from application-managed mappings.
- Bind all values.
- Enforce query cost/deadlines and field-level access.
- Never fall back to dropping filters when one field is invalid.

**Designing a small bounded language is far simpler than trying to "sanitize" the full SQL language.**

## 44. Building a Narrow Query Builder with Controlled SQL Structure

TypeScript + PostgreSQL (`pg`) example supporting only a fixed set of filters:

```typescript
type Status = "draft" | "paid" | "cancelled";
type SortKey = "createdAt" | "total";
type Direction = "asc" | "desc";

const STATUS_SET = new Set<Status>([
  "draft", "paid", "cancelled",
]);

const ORDER_COLUMNS: Readonly<Record<SortKey, string>> = {
  createdAt: "created_at",
  total: "total_cents",
};

const DIRECTIONS: Readonly<Record<Direction, string>> = {
  asc: "ASC",
  desc: "DESC",
};

type ListOrdersInput = {
  tenantId: string;
  status: Status;
  sort: SortKey;
  direction: Direction;
  limit: number;
};

function buildListOrders(input: ListOrdersInput) {
  if (typeof input.tenantId !== "string" ||
      input.tenantId.length === 0 ||
      !STATUS_SET.has(input.status)) {
    throw new TypeError("Invalid query scope/status");
  }

  if (!Object.hasOwn(ORDER_COLUMNS, input.sort) ||
      !Object.hasOwn(DIRECTIONS, input.direction)) {
    throw new TypeError("Invalid sort");
  }

  if (!Number.isInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new RangeError("Invalid limit");
  }

  const orderColumn = ORDER_COLUMNS[input.sort];
  const direction = DIRECTIONS[input.direction];

  const text =
    "SELECT id, status, total_cents, created_at " +
    "FROM orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + orderColumn + " " + direction +
    ", id ASC LIMIT $3";

  return {
    text,
    values: [input.tenantId, input.status, input.limit],
  };
}
```

**Prerequisite:** `tenantId` must be supplied by the authenticated authorization context; the function above only checks "non-empty" and **does not by itself prove user authorization**. Production requires runtime schema parsing, DB role/RLS, output DTOs, query timeouts, and integration tests.

In this example, strings forming SQL source **come solely from server-owned constants/allowlists**; user values live in the `values` array. That is the fundamental difference from manually escaping and concatenating raw input.

## 45. Pre-Binding Validation: Check Semantics, Not "Filtering SQL"

Input validation remains necessary even with prepared statements:

- `status` is a published enum.
- `limit` is an integer within budget.
- `email` satisfies type/length/domain rules.
- `createdBefore` parses as a timestamp with proper timezone handling.
- `ids` is a bounded list of valid ID types.
- `sortBy` selects from allowed fields.
- `tenantId` is resolved from the authenticated principal.
- `dateRange` is properly ordered and not overly wide.
- `amountCents` is an exact integer, not floating NaN/Infinity.
- Unknown keys and unexpected object/array types follow a strict contract.

**Input validation is not a process of "stripping SQL keywords."** If data should be accepted, accept it under the **right data type** and bind it.

A value like `"DROP TABLE"` in a description field may be completely valid. Conversely, a valid UUID `tenantId` may be **rejected** because the caller lacks access. These are three distinct axes: type, query boundary, and authorization.

## 46. Data Stored as Escaped SQL: Handle Migration Carefully

A legacy system may have saved `O'Reilly` as `O''Reilly` in the DB **as text**, due to escaping before inserting via a prepared statement or escaping twice.

Pre-migration investigation:

1. Determine raw inputs and stored representations from authorized fixtures/samples.
2. Read implementations of all writers across relevant versions.
3. Classify which data was genuinely double-escaped vs which legitimately contained double single quotes.
4. Choose a migration mapping with **provenance** instead of a generic regex.
5. Prepare backups/rollbacks and transaction constraints.
6. Write tests proving migration idempotence when policy requires it.
7. Reconcile uniqueness/collation and FK references post-conversion.
8. Verify read paths have replaced the helper and do not decode again.
9. Do not log raw PII in migration reports.
10. Run a canary on a synthetic sandbox dataset before real environments.

**Do not blindly replace every `''` with `'` across the entire DB.** Some legitimate data may contain two consecutive single quotes.

Persisted data must be managed as **business data**, not as SQL source fragments.

## 47. Dynamic JSONPath, JSONB Operators, and SQL Expressions

A SQL query may need to select fields from JSONB:

```sql
SELECT id
FROM notifications
WHERE tenant_id = $1
  AND payload ->> 'kind' = $2;
```

`$2` is a bound value, but if the application lets users input raw SQL JSON path expressions and concatenates them into `payload ->> ...`, risk remains.

Design:

- Map approved public JSON fields to **server-owned SQL fragments**.
- Reject arbitrary SQL/JSONPath/predicate input.
- Check JSON value types and cast errors.
- Bound depth, filter count, and query complexity.
- Do not let clients pick sensitive nested fields.
- Maintain tenant/owner scope across every branch.
- Bind SQL value parameters via the driver.
- If a JSONPath string is a value to a built-in function supporting parameter binding, use that API per dialect; still enforce **permissions and expression complexity** if users can control the query language.

**Do not reuse SQL literal escaping to "sanitize" a different SQL expression language.** Manage grammar and capabilities per context.

## 48. Read/Write Queries, Transactions, and Side Effects

No escaping helper guarantees business-safe mutations:

```sql
UPDATE orders
SET status = $1
WHERE id = $2 AND tenant_id = $3
RETURNING id, status;
```

This example is parameterized. Yet you still need:

- Is the caller authorized to change status?
- Is the `draft -> paid` transition valid given current state?
- Is there versioning/optimistic locking against concurrent overwrites?
- Is `tenantId` taken from trusted identity?
- Are row-level security/DB roles properly configured?
- Does the update restrict target rows?
- Are zero-row results handled as not-found/forbidden/conflict per policy?
- Are queue/webhook/email side effects idempotent?
- Do logs keep secrets out?
- Are transactions used to preserve multi-row invariants?

**SQL injection prevention is one property of query construction**; it does not replace overall command correctness and authorization.

## 49. Unit Test: SQL Text Remains Invariant When Data Changes

For `buildListOrders` in section 44:

```typescript
import test from "node:test";
import assert from "node:assert/strict";

test("Changing status data does not alter query grammar", () => {
  const shared = {
    tenantId: "tenant-a",
    sort: "createdAt" as const,
    direction: "desc" as const,
    limit: 20,
  };

  const a = buildListOrders({
    ...shared,
    status: "draft",
  });
  const b = buildListOrders({
    ...shared,
    status: "paid",
  });

  assert.equal(a.text, b.text);
  assert.deepEqual(a.values, ["tenant-a", "draft", 20]);
  assert.deepEqual(b.values, ["tenant-a", "paid", 20]);
  assert.match(a.text, /tenant_id = \$1/);
  assert.match(a.text, /status = \$2/);
});
```

Another test:

```typescript
test("Unsupported sort is not interpolated", () => {
  assert.throws(() => buildListOrders({
    tenantId: "tenant-a",
    status: "paid",
    sort: "some raw SQL fragment" as never,
    direction: "desc",
    limit: 20,
  }));
});
```

These unit tests prove:

- Changing data does not change SQL source within the same query shape.
- Bound values remain separate.
- Unknown structural selections are rejected.

**Not yet proven:** actual DB driver behavior, user authorization for that tenant, exact matching rows, or acceptable query cost.

## 50. Integration Test: Data with Quotes Still Remains Searchable

Python `sqlite3` example using a temporary in-memory test database:

```python
import sqlite3

def make_db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE customers (
          id INTEGER PRIMARY KEY,
          tenant_id TEXT NOT NULL,
          name TEXT NOT NULL
        );
        INSERT INTO customers(id, tenant_id, name)
        VALUES
          (1, 'tenant-a', 'Alice'),
          (2, 'tenant-a', 'O''Reilly'),
          (3, 'tenant-b', 'O''Reilly'),
          (4, 'tenant-a', 'unknown'' OR 1=1 --');
    """)
    return conn

def search(conn, tenant_id, name):
    return conn.execute(
        "SELECT id FROM customers WHERE tenant_id=? AND name=?",
        (tenant_id, name),
    ).fetchall()

def test_names_are_data():
    conn = make_db()
    try:
        assert search(conn, "tenant-a", "O'Reilly") == [(2,)]
        assert search(
            conn, "tenant-a", "unknown' OR 1=1 --"
        ) == [(4,)]
        assert search(conn, "tenant-b", "O'Reilly") == [(3,)]
    finally:
        conn.close()
```

Note: the `''` markers in the `INSERT` fixtures are **hardcoded SQL literal syntax written by the test author**, not a mechanism used by the application to escape untrusted input. To avoid any confusion, bind parameters can also be used to seed fixtures.

**A SQLite test does not prove a PostgreSQL/MySQL/SQL Server production config is safe.** An integration suite on the DB/driver/mode compatible with the real environment is required.

## 51. Property-Based and Metamorphic Tests

Knowing exact rows for every generated value is unnecessary; instead check invariants:

- For the same allowed sort/direction, changing data values does not change query structure.
- Bound values are preserved per the normalization policy.
- No quotes/semicolons/keywords are inserted into SQL source.
- Unknown sorts/identifiers are always rejected prior to the DB call.
- Tenant scope is always present in the query.
- Empty/invalid filters never broaden the query.
- Bounded page sizes never exceed the limit.
- Normalized Unicode values are not further escaped into different data.
- Driver calls receive the exact number of parameters and right types.
- Valid data such as `O'Reilly` continues to work.

Pseudocode:

```typescript
forAll(arbitraryValidCustomerName(), name => {
  const query = buildCustomerSearch(
    authorizedTenantId,
    name
  );
  assert.equal(query.text, APPROVED_CUSTOMER_SEARCH);
  assert.equal(query.values[1], name);
});
```

`forAll` and `arbitraryValidCustomerName` are illustrative abstractions; when using a real property-based framework, define generators, bounds, shrinking, and reproducible seeds.

**Only run generators with synthetic data, bounded cases, and isolated test environments.** A property test must never fire millions of SQL requests at production.

## 52. Mutation Tests: Checking Whether the Suite Actually Catches Bugs

To evaluate regression suite quality, on a **test-only branch** you can simulate:

| Mutation | Test That Must Fail |
| --- | --- |
| Replace `$2` with raw `name` concatenation | SQL query-shape test |
| Remove runtime sort allowlist | Invalid sort negative test |
| Use raw `WHERE` fragment from JSON | Typed filter/schema test |
| Drop tenant predicate | Tenant A/B exact row IDs |
| Put `OR` branch outside tenant group | Scoped result set test |
| Remove `LIMIT` cap | Query budget test |
| Remove wildcard escaping in literal `LIKE` search | Exact literal match test |
| Store escaped string instead of raw domain text | Stored data fidelity test |
| Worker uses legacy raw helper | Second-order job test |
| Elevate DB role to superuser | Runtime privilege test |
| Return raw DB errors/params | Error privacy test |
| Catch errors and query without filters | Fail-closed negative test |

If a mutation still PASSES, the test does not prove the required invariant or does not hit that code path. Do not "fix" it by asserting meaningless substrings; measure actual query shape, parameters, and rows/effects.

**Mutation testing must never alter production code, data, or credentials.** Run in an isolated sandbox/CI with rollback.

## 53. CI/CD and Review Gates: Preventing Manual Escaping Helpers from Returning

A reference pipeline:

```text
Pull request
  -> scan high-risk SQL string construction
  -> compile/typecheck/lint
  -> unit: bind values + structural allowlists
  -> property and negative schema tests
  -> integration: real driver/DB compatible schema
  -> tenant A/B authorization tests
  -> stored procedure + background job tests
  -> error/log redaction tests
  -> migration/ORM/database version compatibility
  -> security review gate + deployment canary
```

Useful rules:

1. Reject new raw `WHERE`/`ORDER BY` fragments from user-controlled strings.
2. Require query interfaces to use bound params and scoped resources.
3. Manually review dynamic identifiers/procedure names.
4. Static scans must not assume safety solely because code contains `prepare`.
5. CI fixtures include at least two tenants and data containing apostrophes.
6. Library upgrades re-run integration tests under real DB config.
7. Test DB service role matches the effective runtime permission model.
8. Workers, CLIs, and export/import scripts stay in scope.
9. Every exception requires an owner, deadline, and written rationale.
10. Critical regression failures block releases per policy rather than serving as warnings only.

**A linter flagging `replace("'", "''")` is a review signal, not automatic proof of vulnerability; confirm source -> sink and actual driver behavior.**

## 54. Case Study 1: Customer Search System

### 54.1. Context

A SaaS stores customer names containing quotes. The search endpoint builds SQL by doubling apostrophes and concatenating the query. The team treats this as their sole SQLi defense.

### 54.2. Behaviors to Evaluate

- Users can enter valid names like `O'Reilly`.
- Search text looking like a SQL condition is treated as **literal text**.
- Tenant A cannot read Tenant B's rows.
- Dynamic sorting must belong to approved fields.
- Query length/result count have budgets.
- DB errors do not leak raw SQL.
- Jobs/exports use the same query builder.

### 54.3. Root Cause

A statement API takes a **manually escaped SQL literal fragment** rather than typed values. Consequently:

1. Callers must know quoting context.
2. Services may use two different escaping helpers.
3. Report endpoints bypass the helper.
4. Dynamic sorting still accepts raw fields.
5. There is no query-shape regression test.
6. DBA/ORM upgrades can invalidate assumptions.

### 54.4. Remediation

Change the query API to:

```text
SearchCustomers(
  authorizedTenantId,
  validatedName: string,
  approvedSort: CustomerSort,
  boundedLimit: int
)
  -> fixed SQL + params
  -> scoped minimal rows
```

Add tests for `O'Reilly`, SQL-looking literals, tenant A/B, unknown sorts, and driver compatibility. Do not merely block one input string that previously failed.

**Lesson:** a raw query string is the wrong abstraction; replace it with domain values + bound parameters.

## 55. Case Study 2: Batch Export and Stored Filters

### 55.1. Context

Users can save reports with `filterText` in the DB. On scheduled runs, a worker fetches this field, calls `escapeSql(filterText)`, and concatenates it into `WHERE`.

### 55.2. Questions to Ask

- Is `filterText` a **literal value** or a **full predicate** under the business contract?
- Who can edit filters? Are there admin/migration tools?
- Under what DB role does the worker run?
- Can other schemas/tables be targeted via stored input?
- Do old queued jobs still hold raw SQL fragments?
- When moving to a DSL, can legacy data be converted reliably?
- Do query results/exports enforce authorization and row budgets?
- Are there tests for previously stored data and job retries?

### 55.3. Controls

Stop trying to manually escape an arbitrary **SQL predicate language**. Define a typed DSL:

```json
{
  "field": "status",
  "op": "eq",
  "value": "paid"
}
```

The server maps field/operator to approved SQL expressions, binds `paid` as a value, and attaches the mandatory tenant predicate.

For legacy raw snippets, perform **quarantine/controlled migration** after review rather than auto-parsing into arbitrary SQL. Some filters may need verified user/admin reconfiguration.

**Lesson:** second-order injection requires fixing the worker sink and schema representation, not just the creation form.

## 56. Case Study 3: Dynamic Sorting and Database Dialect Migration

### 56.1. Context

An application originally used a single SQL engine. After migrating, the old string-escaping helper remained reused in the query builder; meanwhile an endpoint added dynamic sort fields.

Some records were still found; cases with quotes and Unicode behaved inconsistently.

### 56.2. Root Cause Analysis

- The escaping helper depended on the old dialect/mode.
- The new driver used different placeholder styles.
- Dynamic `sortBy` was an identifier, not a string literal.
- Unit tests mocked the DB, missing parser/config differences.
- Legacy data had been escaped prior to storage.
- A feature flag preserved the fallback query path.
- Unicode normalization/connection encoding policy was inconsistent.

### 56.3. Remediation

1. Adopt driver/dialect-specific binding APIs for values.
2. Use a sort allowlist from approved server constants.
3. Audit all raw queries/stored procedures.
4. Verify connection encoding and actual SQL mode.
5. Add positive fixtures for Unicode/quoted names.
6. Check data migrations and eliminate double escaping.
7. Run the integration suite on the new DB engine.
8. Remove the legacy raw fallback.
9. Monitor errors, result parity, and tenant scope post-canary.
10. Tighten runtime DB permissions.

**Lesson:** a manual escaping helper does not carry the full parser contract when the system changes DB/driver/encoding.

## 57. 60-Case Regression Matrix Against Manual SQL Escaping

The matrix below is a **contextual testing framework**, not a recommendation to submit these strings to unauthorized databases. SQL-looking values are used as **literal test data in synthetic fixtures**.

| ID | Scenario | Security Oracle |
| --- | --- | --- |
| E01 | Normal name `Alice` | Bound, exact row |
| E02 | Name with apostrophe `O'Reilly` | Data preserved |
| E03 | Name with two single quotes | No double escaping |
| E04 | Text containing semicolon | SQL source stable |
| E05 | Text resembling `OR 1=1` | Does not broaden query |
| E06 | Text resembling SQL comment | Does not alter AST |
| E07 | Text containing double quotes | Value does not become identifier |
| E08 | Text containing backslash | Data fidelity per dialect |
| E09 | Unicode NFC/NFD | Normalization policy correct |
| E10 | Emoji/multibyte text | Encoding and length valid |
| E11 | Empty string | Follows domain contract |
| E12 | Null/absent | Not coerced into SQL string |
| E13 | Boolean in string field | Strict schema reject |
| E14 | Array/object in string field | Not stringified into raw source |
| E15 | Very long value | Bounded bytes, no query if invalid |
| E16 | Invalid encoding | Controlled reject/decoder policy |
| E17 | Changed SQL mode | Binding integration remains valid |
| E18 | Connection character set drift | Test actual driver/config |
| E19 | Native vs emulated prepare config | Semantic/driver compatibility |
| E20 | Raw ORM API | No client string concatenation |
| E21 | Valid dynamic sort | Fixed approved SQL fragment |
| E22 | Unknown sort field | Reject before DB |
| E23 | Unknown sort direction | Reject |
| E24 | Prototype/inherited sort property | Own-key allowlist |
| E25 | Client-supplied dynamic table name | Server-owned registry |
| E26 | Quoted identifier without permission | Authorization deny |
| E27 | `LIKE` literal percent | Wildcard escaping per contract |
| E28 | `LIKE` underscore | Exact literal-match semantics |
| E29 | Valid `IN` list | Bound element values |
| E30 | Empty `IN` list | Never omits WHERE |
| E31 | Oversized `IN` list | Reject/cap |
| E32 | Raw string `LIMIT` | Parse+bind/cap |
| E33 | Large offset | Query budget |
| E34 | Raw JSON `whereClause` | Typed DSL, not SQL source |
| E35 | NoSQL operator object | Never mapped directly to SQL |
| E36 | Dynamic JSONPath expression | Allowlist/binding per dialect |
| E37 | Stored procedure dynamic SQL | `EXECUTE ... USING`/safe API |
| E38 | Overprivileged DB role | Privilege checks |
| E39 | Tenant A querying Tenant B row | Zero unauthorized rows |
| E40 | `AND`/`OR` precedence | Tenant scope wraps all filters |
| E41 | Sensitive field projection | Field-level visibility |
| E42 | Mass assignment update | Allowed fields only |
| E43 | Data escaped before storage | Stored representation fidelity |
| E44 | Double escaping | Accurate data search/storage |
| E45 | Legacy escaped DB row | Controlled migration/read |
| E46 | Worker replaying stored filter | No second-order SQL source |
| E47 | Extra URL decode after validation | Stable canonical semantics |
| E48 | Queue old schema version | Reject/migrate safely |
| E49 | Query helper fallback on error | No broadened query |
| E50 | Query error response | No raw SQL/secrets |
| E51 | Query logging | Sanitized shape ID, bounded values |
| E52 | Connection pool mode reuse | Correct session state |
| E53 | Transaction concurrency | No lost update/duplicate |
| E54 | Empty search list + tenant scope | No out-of-scope scan |
| E55 | Invalid enum/status | Reject before DB |
| E56 | ORM/driver upgrade | Regression integration |
| E57 | Migrate from manual escaping | Fail-before/pass-after |
| E58 | Mutation removing query allowlist | Suite FAILS |
| E59 | Legitimate Unicode names after fix | No false positives |
| E60 | CI security gate | Unsafe raw path blocks release |

**PASS verdicts must rely on actual assertions**, such as SQL text/values, database row IDs, permissions, logs, or side effects—not merely the count of test cases.

## 58. Common Misconceptions About Manual SQL Escaping

| Misconception | Why Wrong or Incomplete |
| --- | --- |
| "Just replace `'` with `''`" | Covers only one literal syntax context |
| "Banning apostrophes is enough" | Breaks valid names and leaves other SQL structure unprotected |
| "Backslash escaping works across all databases" | SQL modes/dialects/charsets differ |
| "Regex blocking `SELECT` and `DROP` prevents SQLi" | Does not parse query grammar; prone to semantic errors |
| "Alphanumeric data is safe to concatenate into SQL" | Other parser/identifier/authorization paths still exist |
| "Input validation is parameterization" | Validation checks contracts, does not separate SQL source |
| "SQL-escaped values can be stored as-is in the DB" | Turns business data into a SQL-dependent representation |
| "Escaping twice is safer" | Data corruption, contract drift |
| "Using an ORM makes SQL injection impossible" | Raw query methods and dynamic fragments |
| "PreparedStatement can always bind column names" | Placeholders are for value positions |
| "Identifier quoting lets users pick any table" | Valid table syntax does not mean authorized |
| "LIKE with bound values always matches literal text" | Wildcards still have semantics |
| "ID lists can be escaped individually and joined" | Bind collections/elements per driver instead |
| "Numbers do not need binding" | Raw numeric strings and cost/error logic |
| "A DB escape function makes all dynamic SQL safe" | Handles only one specific quoting context |
| "PDO prepare is always native prepare under every config" | Depends on driver and emulation settings |
| "Placeholders mean DB roles do not need least privilege" | Defense-in-depth and blast radius are independent |
| "SQL parameterization replaces tenant authorization" | Queries can still return cross-tenant rows |
| "Data from the DB is no longer untrusted" | Second-order injection still happens |
| "JSON data cannot cause SQLi" | JSON fields can become raw query fragments |
| "Getting HTTP 500 proves exploitation" | May simply be a syntax/validation error |
| "HTTP 200 proves SQLi is gone" | Queries may still broaden/return unauthorized rows |
| "SQL mode is just an ops setting" | Can change literal parsing/escaping rules |
| "One SQLite test covers every database" | Dialect/driver semantics differ |
| "WAF keyword blocking is a root-cause fix" | Only supplementary containment |
| "Deleting the escape helper finishes the fix" | Must also replace the SQL concatenation path |
| "Avoiding raw SQL in controllers is enough" | Workers, jobs, stored procedures, reports still have paths |
| "Testing a name with a quote is enough" | Identifiers, encoding, LIKE, tenants, OR, secondary paths |
| "Raising DB permissions fixes permission errors" | Can increase blast radius |
| "Rejecting all unusual input is safe and sufficient" | Loses legitimate functionality, hides unsafe abstractions |
| "One `sanitizeSql()` function works for every sink" | SQL, HTML, LDAP, shell, and LLM have different grammars |
| "Double decoding does not affect SQL queries" | Representation changes after validation |
| "Testing SQL shape removes need to test row scope" | Binding and authorization are independent properties |
| "Prepared queries do not need timeouts/budgets" | Valid values can produce overly expensive queries |
| "Security fixes can skip old data migration" | Stored escaped values/worker paths may still be broken |

**When reviewing a solution, ask which *invariant* it guarantees rather than looking only at names like "escape/sanitize/safe."**

## 59. Code Review Checklist for the "Manual SQL Escaping" Anti-Pattern

### 59.1. Sources and Sinks

1. Are all untrusted sources identified: HTTP, GraphQL, queues, DB, imports, logs, tool results?
2. Does any path concatenate raw user values into SQL source?
3. Are there homemade `escapeSql`/`sanitizeSql`/`quoteSql` helpers?
4. Are helpers called in controllers, services, repositories, or migrations?
5. Do any callers bypass the helper?
6. Is there double escaping or escaped text persisted in the database?
7. Are there query fallbacks on validation/driver errors?
8. Do stored procedures or triggers construct dynamic SQL?
9. Are batch/report/CLI/cron paths covered outside controllers?
10. Do third-party libraries construct SQL source themselves?

### 59.2. Values and Structure

11. Are user values bound via driver parameter APIs?
12. Is query SQL text built from static/approved fragments independent of raw values?
13. Do placeholders match the dialect/driver and value types?
14. Are dynamic table/schema/column names accepted from clients?
15. If identifiers are dynamic, is there a server-owned allowlist/registry?
16. Do sort directions/fields have enum-to-SQL mappings?
17. Do dynamic operators, GROUP BY, and projections have allowlists?
18. Does `LIKE` wildcard semantics match business intent?
19. Do `IN` arrays have bounded lengths and bound values?
20. Do `LIMIT`/`OFFSET` have types/ranges/binding/budgets?
21. Are there untrusted JSON/JSONPath/raw filter strings?
22. Are ORM raw APIs inventoried/reviewed?
23. Is string formatting such as f-strings/template literals/`sprintf` misused?
24. Does the same query shape change its source solely because a value changes?
25. Are unknown schemas/fields/operators rejected instead of silently ignored?

### 59.3. Context/Encoding/Session

26. Is the actual DB dialect/version confirmed?
27. Are connection character set and encoding configured properly?
28. Do SQL modes/session settings affect quoting assumptions?
29. Is emulated vs native prepare mode understood/tested per driver?
30. Is there risk of session config drift across connection pools?
31. Is the normalization policy field-specific?
32. Is there an extra decoding step between validation and SQL sink?
33. Do byte/code-point/length checks match the representation?
34. Are NULL/absent/empty handled semantically?
35. Does legacy escaped data need migration or compatibility handling?

### 59.4. Authorization, Errors, and Testing

36. Does tenant ID come from the authenticated authorization context?
37. Is query object/action/field authorization properly enforced?
38. Does the DB runtime role have least privilege/RLS where appropriate?
39. Is the query free of `AND`/`OR` precedence bugs bypassing tenant scope?
40. Does result projection avoid returning sensitive fields?
41. Do queries have row/time/cost limits?
42. Do invalid inputs/driver errors fail closed?
43. Do APIs/errors/logs omit raw SQL/PII/secrets?
44. Do unit tests assert statement text and bound params?
45. Do integration tests run against a production-compatible DB engine/driver?
46. Are there positive tests with `O'Reilly`, Unicode, and text containing SQL-looking tokens?
47. Are there negative tests for unknown sorts/raw filters/arrays/objects?
48. Are there exact tenant A/B result-set assertions?
49. Are there tests for stored procedure/worker/queue/cache/second-order paths?
50. Are there data-fidelity tests when removing double escaping?
51. Are there mutation tests removing binding/allowlists/tenant filters that make the suite FAIL?
52. Is there a CI gate preventing new raw SQL concatenation?
53. Is there an owner and migration/rollback/monitoring plan for remaining unsafe helpers?
54. Is legitimate behavior evaluated post-fix?
55. Are all exceptions and removal deadlines documented?

**No need to mark unrelated items "PASS."** Record not applicable with reason; items lacking evidence must be pending/unknown with an owner.

## 60. Runbook for Eliminating Manual SQL Escaping

**Step 1 — Inventory.** Find all helpers and raw SQL sinks; record owner, query operation, DB version, driver, and effective role.

**Step 2 — Classify context.** Value literal or identifier/operator/SQL fragment? Any second-order stored data or worker paths?

**Step 3 — Prioritize reachable paths.** Public endpoints, privileged workers, cross-tenant operations, and sensitive data take high priority.

**Step 4 — Preserve safe evidence.** Query-shape IDs, code versions, sanitized logs, and synthetic fixtures; never put raw customer data into test corpora.

**Step 5 — Write failing tests.** Check quote-containing legitimate values, SQL-looking literals, unknown sorts, and tenant A/B scope.

**Step 6 — Design typed interfaces.** Repositories accept domain values/query DTOs, not raw clause strings.

**Step 7 — Replace value positions.** Use parameterized statements via the proper driver API.

**Step 8 — Handle structure.** Create allowlists/registries for identifiers, operators, sorting, and projections; do not misuse binding for identifiers.

**Step 9 — Add authorization.** Trusted tenant context, object/field/action ACLs, and least-privilege DB roles.

**Step 10 — Fix legacy dependencies.** Double-escaped data, raw stored filters, old queued jobs, and fallback routes.

**Step 11 — Regression on a compatible real environment.** DB driver/dialect/sql_mode/charset, ORM versions, stored procedures, worker jobs.

**Step 12 — Positive behavior.** Valid names with quotes/Unicode, LIKE semantics, and proper sorting still work.

**Step 13 — Rollout.** Feature flags/canary, error metrics, row-count anomalies, fallbacks disabled, rollback without reintroducing unsafe code.

**Step 14 — Cleanup.** Delete/deprecate helpers, prohibit raw query interfaces outside approved exceptions, update docs/review rules.

**Step 15 — Monitor.** Query-shape monitoring, validation rejects, cross-tenant negative tests, security incident-to-regression.

**A migration is complete only when unsafe paths are eliminated or explicitly bounded, tests have strong oracles, and the system still fulfills authorized functionality.**

## 61. Self-Assessment Exercise

An order search endpoint receives:

```json
{
  "tenantId": "tenant-b",
  "status": "paid",
  "sortBy": "created_at DESC",
  "name": "O'Reilly"
}
```

Legacy code:

```javascript
function escapeSql(value) {
  return String(value).replaceAll("'", "''");
}

async function searchOrders(db, body) {
  const sql =
    "SELECT * FROM orders WHERE tenant_id = '" +
    escapeSql(body.tenantId) +
    "' AND status = '" + escapeSql(body.status) +
    "' AND name = '" + escapeSql(body.name) +
    "' ORDER BY " + escapeSql(body.sortBy);

  return db.query(sql);
}
```

### Questions

1. How many types of SQL context exist in the snippet?
2. Is `escapeSql` a prepared statement? Why or why not?
3. Why is `ORDER BY` still unsafe even though name/status are escaped?
4. What is the separate authorization issue with the `tenantId` field?
5. Why can `SELECT *` introduce field-level privacy risk?
6. Write a parameterized PostgreSQL query for `tenantId`, `status`, and `name`.
7. Design an enum-to-SQL mapping for `sortBy`.
8. If a user wants descending sort, what contract should the client send?
9. Why does a regex blocking apostrophes in `name` break business functionality?
10. If the DB contains stored `name` values that were previously double-escaped, what must migration verify?
11. Write a unit test verifying SQL text remains stable when changing `name`.
12. Write a tenant A/B integration fixture with matching customer names.
13. If a query includes `OR` in filters, how do you check permission scope?
14. Should raw SQL along with full values be logged on errors? Why or why not?
15. Which stages outside the HTTP controller require regression checks?
16. When migrating from MySQL to PostgreSQL, which assumptions must be re-evaluated?
17. Why does binding `sortBy` as a value not dynamically produce a column name?
18. How should a legitimate input containing SQL-looking text be accepted/rejected?
19. What resource budgets should be set for the search API?
20. Which tests must pass before deleting `escapeSql` completely?

### Reference Solution Approach

Clients should send a contract with separate **sort field** and **direction**, for example:

```json
{
  "status": "paid",
  "sort": "createdAt",
  "direction": "desc",
  "name": "O'Reilly",
  "limit": 20
}
```

The server obtains `authorizedTenantId` from the authentication context, validates status/sort/direction/limit, and constructs:

```sql
SELECT id, status, name, created_at
FROM orders
WHERE tenant_id = $1
  AND status = $2
  AND name = $3
ORDER BY created_at DESC, id ASC
LIMIT $4;
```

`$1..$4` are bound values; `ORDER BY created_at DESC` is an **approved fixed structure** from the enum mapping, not concatenated from raw request input. The query returns only permitted fields.

Required tests:

- `O'Reilly` preserves data fidelity and returns the right row.
- SQL-looking text does not change statement grammar.
- Invalid sort/direction are rejected before querying.
- Tenant A cannot select `tenant-b` via a raw field.
- Missing/invalid values never broaden the query.
- Workers/queued filters/stored procedures sharing the anti-pattern are fixed.
- Driver/DB version integration and data migration are verified.

**Most important takeaway:** Do not fix this by "escaping better." **Eliminate raw SQL concatenation for untrusted values and structure**, and use APIs with clear separation between code and data.

## 62. Key Takeaways

**Manual SQL escaping** is an anti-pattern because it tries to solve security through **string manipulation**, whereas SQL is a **language with parsers, grammars, dialects, state, and distinct syntactic positions**. Replacing quotes may work in one literal context, but it cannot replace parameterized queries, structural allowlists, and authorization controls.

Target pipeline:

```text
Untrusted HTTP / queue / stored data
  -> strict schema and field-specific normalization
  -> trusted principal, tenant and object authorization
  -> typed domain query intent
  -> server-owned SQL structure / allowed AST
  -> bound values via correct driver API
  -> DB least privilege, RLS and constraints as needed
  -> scoped minimal rows
  -> context-specific output encoding and safe logging
  -> security regression tests and continuous monitoring
```

**Seven core principles:**

1. **Values are data.** Bind using prepared/parameterized APIs rather than manually quoting and concatenating SQL source.
2. **Structure is code.** Table/column names, operators, sorting, and projections must come from approved registries; never accept arbitrary raw fragments.
3. **Validation is not escaping.** Check types/ranges/lengths/enums for domain contracts, not SQL keyword blacklists.
4. **Dialect and context matter.** Backslashes, literal quoting, connection charsets/modes, and driver semantics vary; never copy helpers across DB engines.
5. **Authorization is a separate layer.** Parameterized SQL does not by itself restrict tenant, object, field, or action access.
6. **Persisted data is not automatically safe.** Stored filters, legacy strings, workers, stored procedures, and caches can create second-order injection.
7. **Evidence comes from tests.** Assert SQL text/params, exact rows, DB roles, positive legitimate cases, and fail-closed behavior; do not rely on a single blocked payload string.

**If a system contains a function named `escapeSql`, ask whether it is replacing parameter binding or serving strictly as a narrowly scoped utility.** On paths accepting untrusted data, the durable fix is changing the interface and query construction, not adding more escaping rules.
