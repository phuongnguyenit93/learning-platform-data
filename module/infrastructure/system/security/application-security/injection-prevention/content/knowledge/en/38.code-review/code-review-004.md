# Find dynamic query: finding, classifying, and fixing dynamic queries in security code review

## 1. What does “Find dynamic query” mean?

In security code review, **find dynamic query** is the process of locating every place where an application **constructs, transforms, or executes a query whose structure or values partially depend on runtime data**, and then evaluating whether untrusted data can become **syntax executed by the query interpreter**.

Dynamic queries can appear in:
- Plain SQL, stored procedures, migration/reporting tools.
- ORMs: HQL, JPQL, Criteria APIs, raw query helpers.
- NoSQL: MongoDB filters/aggregations, document-query operators.
- Search engines: Elasticsearch/OpenSearch DSL, SQL-like search, filter expressions.
- LDAP filters, XPath/XQuery expressions.
- GraphQL resolvers and query-generation layers.
- Analytics pipelines, background jobs, exports, admin consoles.
- Tool workflows/LLM-generated queries or DSLs compiled into SQL.

Python example:

```python
# DANGEROUS: input participates in constructing SQL syntax.
sql = "SELECT id FROM customers WHERE email = '" + email + "'"
rows = conn.execute(sql).fetchall()
```

Replace with:

```python
# BETTER: fixed query structure, email is a bound value.
rows = conn.execute(
    "SELECT id FROM customers WHERE email = ?",
    (email,),
).fetchall()
```

In both examples, the value of `email` changes at runtime. However, **only the first example places the value inside SQL source**. That is why **“dynamic query” is not synonymous with “SQL injection”**; reviewers must examine **how the query is constructed and which parser processes it**.

This lesson belongs to the **Code review** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies injection when untrusted data is interpreted as queries, commands, or executable syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; along with parameterization, output encoding, testing, and context-specific defenses. Within that scope, “Find dynamic query” is the skill of **tracing dataflow from source to query sink** to identify broken data–syntax boundaries.

### Learning objectives

After this lesson, the reader will be able to:

1. Locate query construction sites and execution sinks in a large repository without missing helpers, stored procedures, and worker jobs.
2. Distinguish **bound runtime values** from **concatenated/compiled runtime syntax**.
3. Apply static search, call graphs, AST, and taint-flow analysis to improve coverage.
4. Identify untrusted sources, sanitization/validation steps, trusted query fragments, and authorization contexts.
5. Review SQL, ORM/HQL/JPQL, MongoDB/NoSQL, search DSLs, LDAP, XPath/XQuery, and GraphQL.
6. Handle components that cannot be bound with ordinary value parameters: column names, `ORDER BY`, operators, projections, joins.
7. Recognize second-order injection, implicit conversions, queries stored in config/database, and AI-generated queries.
8. Produce safe fixes using parameterization, typed builders, allowlists, and least privilege.
9. Write tests asserting that input alters only **bound values**, never **query grammar**.
10. Report findings with factual evidence, confidence levels, and reviewable remediation guidance.

## 2. Expected output of a review pass

The goal is not “finding a few strings with the word `SELECT`”. Useful output must answer:

| Question | Required evidence |
| --- | --- |
| Which query? | Construction and execution sites, file/function/operation |
| Which source? | HTTP params, body, queue, DB, config, file, or tool output |
| Who controls the source? | End user, partner, admin, system-owned literal |
| Where does the data travel? | Parsing, normalization, helpers, serialization, cache |
| Which query sink? | Driver `execute`, ORM raw API, NoSQL `find`, LDAP search, XPath evaluate |
| Can structure change? | Value binding, identifier selection, operator/fragment composition |
| Existing controls? | Schema, parameterization, business allowlist, typed AST |
| Is authorization bypassed? | Principal/tenant/resource authorization, DB privileges |
| What is the impact? | Unauthorized read/write, data leak, availability, unexpected interpreter behavior |
| What are the fix and tests? | Proposed diff, regression, integration, reviewer owner |

A reviewer can conclude **there is no injection bug at that site** if the query is dynamic yet all values are bound, dynamic structural pieces come from an allowlist, and authorization is sound. A “grep match” is only a **candidate**, not a confirmed finding.

## 3. Dataflow model: source → transform → query builder → sink

```mermaid
flowchart TD
    A["Untrusted source: HTTP / queue / DB / file"] --> B["Parsing + domain validation"]
    B --> C["Helpers / services / DTOs"]
    C --> D{"Query construction"}
    D -->|"String concat / interpolation"| E["SQL, HQL, XPath or DSL source"]
    D -->|"Fixed query + bound values"| F["Driver/typed query builder"]
    D -->|"Dynamic structure"| G["Server-owned allowlist + identifier builder"]
    E --> H["Interpreter / execute sink"]
    F --> H
    G --> H
    H --> I["Authorization + result and resource limits"]
    J["Reviewer follows data and caller trust"] --- A
    K["Reviewer inspects actual execute API"] --- H
```

### 3.1. Sources do not only live in controllers

Sources worth inspecting:
- HTTP path/query params, JSON/form bodies, headers, cookies.
- GraphQL arguments, mutation inputs, variables.
- WebSocket messages and gRPC requests.
- CSV/XML/JSON imports and uploaded filenames.
- Partner webhooks, scheduled integration files.
- Queue events, async job parameters, background tasks.
- Database records previously entered by users.
- Feature flags/configs if admins or external services can modify them.
- AI/LLM responses, RAG document content, generated search filters.
- Environment variables if a deployment boundary allows untrusted actors to modify them.

**A string sourced from a database does not automatically become trusted query syntax.** You must assess **who wrote it, who can edit it, and which sink uses it**.

### 3.2. Transforms can obscure the trail

Example:

```text
request.query.sort
  -> parseSortOptions()
  -> searchOptions.sortField
  -> repository.findMany()
  -> buildOrderClause()
  -> sql.execute()
```

Looking only at the controller, `parseSortOptions()` might look like validation. Looking only at the repository, you might not know whether `sortField` is a user-chosen identifier. Reviewers must trace **both ends**.

### 3.3. Sinks are execution points, not just string creation points

A query can be built in file A and executed only in file B. Locate all of:
- Construction sites: `format`, concatenation, template rendering, builder composition.
- Execution sites: `execute`, `query`, `raw`, `find`, `aggregate`, `evaluate`, `search`.
- Wrappers: `db.run`, `repository.lookup`, `searchClient.call`, `queryService.execute`.
- Dynamic stored procedure internals when review access allows.

Do not stop at `sql = ...` if that variable passes through several helpers before reaching the driver.

## 4. Distinguishing four kinds of “dynamic”

| Kind | Example | Review focus |
| --- | --- | --- |
| **Bound dynamic values** | `WHERE email = ?` + params | Genuine driver binding, types, authz |
| **Code-selected dynamic structure** | `ORDER BY created_at DESC` from allowlist | Trusted allowlist, identifier quoting |
| **Structure built from raw text** | `ORDER BY ` + clientField | Injection or out-of-scope querying |
| **Query source taken directly from client/config** | Client sends `filterExpr`/`queryText` | Query language exposure, sandbox/capabilities |

### 4.1. “Pre-escaped data” is not enough

A helper such as:

```python
cleaned = user_input.replace("'", "")
sql = "SELECT * FROM users WHERE name = '" + cleaned + "'"
```

does not establish a boundary equivalent to a prepared statement. Quote filters can fail depending on SQL dialect, syntactic position, encoding, and future query edits; they also corrupt valid data.

**For SQL values, prefer driver parameterization.** For dynamic structure, use allowlists/trusted query builders.

### 4.2. “A placeholder is in the string” does not guarantee safety

Dangerous example:

```javascript
// AVOID: a placeholder does not protect the sort fragment.
const sql =
  "SELECT id FROM orders WHERE status = $1 ORDER BY " +
  request.query.sort;
await db.query(sql, [request.query.status]);
```

`status` is bound, yet `sort` still enters SQL structure. Reviewers must inspect **all data entering the source text**, not merely count placeholders.

### 4.3. Legitimate dynamic queries

A reporting API may build a predicate from permitted conditions using a parameterized builder. If:
- Field names are decided by code.
- Operators are decided by code.
- Values are bound.
- Tenant scope is enforced.
- Result/page budgets are clear.

then the fact that the query changes with filter options **is not a vulnerability by itself**.

## 5. Bidirectional review process: from sink and from source

**Sink-first** is usually fast when the goal is finding dynamic queries:
1. List database/query clients and execution wrappers.
2. Locate calls reaching the interpreter.
3. Inspect the query argument: literal, AST, query object, or constructed string.
4. If dynamically built, trace values back to untrusted sources.
5. Assess data/syntax boundaries and authorization.
6. Record findings or safe justifications.

**Source-first** is useful for a new route:
1. List all client-controlled fields.
2. Trace through DTOs, helpers, and repositories.
3. Record which sink each field reaches.
4. Inspect controls at the sink.
5. Test behavior differences between valid and invalid inputs.

### 5.1. Combining both directions reduces blind spots

Source-first alone can miss worker jobs and DB-stored inputs. Sink-first alone can miss “trusted” wrappers that are actually fed data by many callers.

An effective review uses:
- **Sink inventory** to cover execution points.
- **Source inventory** to establish who can modify inputs.
- **Taint flow** connecting them through code.
- **Manual reasoning** for context-specific security semantics.

### 5.2. Record scope clearly before searching

- Repository/workspace and commit.
- Modules/services in scope.
- DB dialects, driver/ORM versions.
- Native SQL, HQL/JPQL, NoSQL, LDAP, XPath, search DSLs.
- Runtime query configs, migrations, stored procedures.
- Generated code and third-party library boundaries.
- Can you read integration service code or only see an API wrapper?
- Inaccessible parts must be recorded as a **review gap**, never assumed safe.

## 6. Text search: finding candidates quickly with the right keywords

Search patterns require no running service. You can use repository search tools, an IDE, or ripgrep on an **authorized codebase**.

Example shell commands for reviewers to adapt to their repository:

```bash
# Find common execution APIs.
rg -n 'execute(Query|Update)?\s*\(' src/
rg -n '(query|raw|rawQuery|executeRaw)\s*\(' src/
rg -n '(create(Native)?Query|prepareStatement)\s*\(' src/
rg -n '(find|aggregate|search|evaluate)\s*\(' src/

# Find hints of query source construction.
rg -n 'ORDER BY|GROUP BY|HAVING|WHERE|JOIN' src/
rg -n 'StringBuilder|String\.format|fmt\.Sprintf' src/
rg -n 'sql\.SQL|sql\.Identifier|Prisma\.raw' src/
rg -n 'FromSqlRaw|ExecuteSqlRaw|createNativeQuery' src/
```

**These are heuristic examples**, not an exact command set for every language/framework. Depending on shell/OS and source layout, quoting/escaping in patterns may need adjustment; these commands are not executed automatically in this lesson.

### 6.1. Searching by actual dependencies/libraries

If a project uses Python `sqlite3`, `psycopg`, `SQLAlchemy`; Node `pg`, `mysql2`, `Knex`, `Prisma`; Java `JDBC`, `Hibernate`, `JPA`; .NET `EF Core`; Go `database/sql`, each client builds queries differently.

You can build an internal **query sink registry**:

| Stack | Candidate sinks/constructors | Further reading needed |
| --- | --- | --- |
| Python sqlite3/DB-API | `execute`, `executemany`, `executescript` | SQL arg vs. params |
| PostgreSQL psycopg | `execute`, `sql.SQL`, `sql.Identifier` | Dynamic fragments, binding |
| SQLAlchemy | `text`, `execute`, raw `connection.exec_driver_sql` | Bindparam, Core AST, literal SQL |
| Node pg | `pool.query`, `client.query` | `text` and `values` fields |
| Node mysql2 | `query`, `execute` | Driver API semantics, placeholder behavior |
| Knex | `raw`, builder ordering/filter methods | Raw interpolation vs. bindings |
| Prisma | `$queryRaw`, `$queryRawUnsafe`, `Prisma.raw` | Tagged template vs. unsafe raw |
| Java JDBC | `Statement.execute`, `PreparedStatement` | SQL text, parameter setters |
| Hibernate/JPA | `createQuery`, `createNativeQuery` | JPQL vs. native, named params |
| .NET EF Core | `FromSqlRaw`, `FromSqlInterpolated`, `ExecuteSqlRaw` | Raw SQL vs. safe value parameters |
| Go database/sql | `db.Query`, `Exec`, `QueryRow` | Query format vs. args |
| MongoDB | `find`, `aggregate`, `$where` | Filter structure/operators |
| Elasticsearch | `search`, raw query DSL | Query object/allowlisted clauses |
| LDAP/XPath | `search`, `xpath`, `evaluate` | Filter/expression variable binding |

**This list is a starting point.** Use existing dependencies, read wrappers and version semantics; a function name does not prove injection if the query source is properly bound/constructed.

### 6.2. Grep will produce both false negatives and false positives

What can be missed:
- Queries built in a different package.
- A custom adapter renaming `execute` to `findRecords`.
- Code generation/runtime reflection.
- Stored procedures inside the DB.
- Query templates loaded from database/config.
- SQL strings split across multiple lines or helpers.
- DSL builders whose names do not suggest SQL.

What can trigger false alarms:
- Unit tests containing intentionally vulnerable code for verification.
- Query strings in documentation.
- Developer-fixed SQL literals.
- Builders that bind all values.
- Interpolation concatenating only **trusted literals**.

Therefore static search is an **inventory initialization step**, not a final verdict.

## 7. Finding dynamic construction by syntax, not just SQL keywords

Indicators in code:

- `+` string concatenation constructing query text.
- Python f-strings and `.format()` on paths leading to DB calls.
- JavaScript template literals with expression interpolation.
- Java `String.format`, `StringBuilder.append`.
- Go `fmt.Sprintf` or `strings.Builder` for queries.
- C# string interpolation with `FromSqlRaw`/raw commands.
- String templates inside XML/YAML configs.
- Raw query helpers such as `raw`, `unsafe`, `literal`.
- Object spreading/merging of untrusted NoSQL filters.
- Query AST nodes constructed from user-selected node types.
- SQL clauses/identifiers taken from request fields.

### 7.1. String concatenation is not injection by itself

```python
# Can be valid if both fragments are trusted literals.
BASE = "SELECT id FROM orders "
FILTER = "WHERE status = ?"
sql = BASE + FILTER
conn.execute(sql, (status,))
```

Here the query structure is decided by code, and `status` is bound. The reviewer must confirm the fragments are genuinely trusted immutable constants.

### 7.2. Not all tagged templates behave alike

Some JS libraries support SQL tagged-template functions that automatically bind interpolated values. A plain template literal has no such guarantee. Conversely, a tagged-template library may provide an escape hatch for raw SQL fragments.

To review:
1. Check the exact API/library version.
2. Read the semantics of the tagged template/helper.
3. Check whether dynamic values become parameters.
4. Identify raw/unsafe fragments.
5. Write tests inspecting generated SQL + bound values.

**Do not judge safety merely because source code uses backticks or avoids the word “raw”.**

## 8. AST and taint analysis: increasing coverage in large codebases

An **AST (abstract syntax tree)** distinguishes:
- String literals.
- Interpolated strings.
- Function calls.
- Identifier/field lookups.
- Object constructions.
- Dataflow across variables and functions.

**Taint analysis** marks data from untrusted sources and tracks it toward sinks. Output usually consists of candidate flows requiring manual review.

### 8.1. Three elements of a rule

1. **Source:** request/body/headers/queue/DB fields, tool output.
2. **Propagation:** concatenation, helper returns, field assignment, DTO mapping.
3. **Sink:** SQL `execute/query`, NoSQL `find/aggregate`, LDAP/XPath eval, raw expression compilation.

A **sanitizer annotation** should only take effect if it protects **the exact parser context** and is not invalidated by subsequent transforms. For SQL values, the standard is driver parameterization; a hand-rolled “SQL escape” should not silence all analyzer alerts.

### 8.2. Conceptual rule representation, not an immediately runnable rule

```text
source:
    incoming HTTP request parameter

propagate:
    through string concatenation and helper return values

sink:
    execute(dynamic_sql_text)

report when:
    source influences SQL query text rather than parameter array

exclude only when:
    trusted fragment selection or typed query AST is proven
```

This is a **rule logic description**, not specific syntax for Semgrep/CodeQL or any particular SAST engine. When implementing static rules, write tests with both positive and negative samples matching the repository's language/framework.

### 8.3. Interprocedural flow cases

```text
controller:
    sort = request.query.sort
    return service.list(sort)

service:
    config = buildSearchConfig(sort)
    return repo.list(config)

repository:
    sql = "SELECT ... ORDER BY " + config.orderBy
    return db.execute(sql)
```

A tool inspecting only single functions may fail to connect source and sink. Manual review must inspect **the call graph and trust type of `config.orderBy`**.

## 9. Classifying findings by evidence and severity

A preliminary decision table:

| Group | Evidence | Action |
| --- | --- | --- |
| **Confirmed untrusted query text** | Raw client field directly enters SQL/HQL source | High-priority fix; test authz/impact |
| **Dynamic structure without allowlist** | Unbounded sort/table/operator from input | Switch to trusted mapping |
| **Untrusted query object** | Raw JSON filter enters NoSQL DSL | Design typed request DSL |
| **Suspicious indirect flow** | Helper returns query fragment from DB/config of unclear provenance | Trace further |
| **Safe parameterized value** | Trusted query template, separate params, and tests | Record safe justification |
| **Trusted dynamic clauses** | Whitelisted code literals/typed builder | Review for policy drift |
| **Unknown/insufficient evidence** | Sink lives inside unreadable dependency | Record gap, do not guess |

### 9.1. Severity is not based solely on syntax

Impact depends on:
- Whether the DB role is read-only or write/admin.
- Whether the query runs on public data or PII/secrets.
- Tenant isolation.
- What network/file access the service holds.
- Whether the action can be repeated or automated.
- Rate limits, timeouts, auditability.
- Whether data reaches the sink before or after authorization.
- Whether unauthorized data can be read or written.

Query concatenation on sensitive data may be more severe than a query reading only a public catalog; however, both require fixing **if an injection boundary is confirmed**.

### 9.2. Do not infer RCE from SQL injection alone

SQL injection can lead to various impacts depending on DB engine and privileges, yet **does not automatically prove remote code execution**. Write findings based on evidence: how input can affect SQL structure, what data/actions are impacted, constraints, and DB privileges. Do not inflate severity based on unverified possibilities.

## 10. Python DB-API: recognizing SQL string concatenation

Bad pattern:

```python
def find_customer(conn, email: str):
    sql = (
        "SELECT id, name FROM customers WHERE email = '"
        + email + "'"
    )
    return conn.execute(sql).fetchall()
```

Review:
- Can `email` come from HTTP body/query?
- Does `sql` contain it as SQL source?
- Does the driver bind args? **No**.
- Are DB role/tenant conditions appropriate?
- Could the data have been processed by an upstream sanitizer?

Fixed version:

```python
def find_customer(conn, email: str, verified_tenant: str):
    if type(email) is not str or len(email) > 254:
        raise ValueError("Invalid email input")

    return conn.execute(
        """
        SELECT id, name
        FROM customers
        WHERE email = ? AND tenant_id = ?
        LIMIT 1
        """,
        (email, verified_tenant),
    ).fetchone()
```

This example uses SQLite's `?` placeholder. Other Python DB-API drivers may use `%s` or another style. **Do not replace placeholders with string interpolation.** `verified_tenant` must come from an authenticated server context, not an untrusted request field.

### 10.1. `executemany` and batch writes

If a batch insert uses a fixed SQL template and a list of parameter tuples, the query can be safe against SQL syntax injection:

```python
conn.executemany(
    "INSERT INTO tags(name, tenant_id) VALUES (?, ?)",
    [(name, tenant_id) for name in validated_names],
)
```

However, validate max item count, data types, tenant authz, and transaction semantics. Parameterization does not automatically prevent oversized batch abuse.

### 10.2. `executescript` is not a place for raw input

Some SQLite APIs allow multiple SQL statements in one script. If script source is concatenated from user data, control over query structure is even weaker and value binding is hard to apply. Use `execute`/prepared APIs for application values; if genuinely running migration scripts, source must be developer/version-control managed with a distinct permission policy.

## 11. PostgreSQL psycopg: values and identifiers differ

With `psycopg`, values should be passed via `execute(sql, params)`:

```python
def get_documents(cur, title: str, tenant_id: str):
    cur.execute(
        """
        SELECT id, title
        FROM documents
        WHERE title = %s AND tenant_id = %s
        """,
        (title, tenant_id),
    )
    return cur.fetchall()
```

Do not confuse the driver's `%s` with Python `%` formatting:

```python
# AVOID:
sql = "SELECT id FROM documents WHERE title = '%s'" % title
cur.execute(sql)

# PREFER:
cur.execute(
    "SELECT id FROM documents WHERE title = %s",
    (title,),
)
```

### 11.1. Dynamic column names: allowlist + identifier composer

```python
from psycopg import sql

SORTS = {
    "created": "created_at",
    "title": "title",
}
DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_documents(cur, trusted_tenant, user_sort, user_direction):
    column = SORTS.get(user_sort)
    direction = DIRECTIONS.get(user_direction)

    if column is None or direction is None:
        raise ValueError("Unsupported sort")

    query = sql.SQL("""
        SELECT id, title
        FROM documents
        WHERE tenant_id = %s
        ORDER BY {} {}
    """).format(sql.Identifier(column), direction)

    cur.execute(query, (trusted_tenant,))
    return cur.fetchall()
```

Analysis:
- `sql.Identifier(column)` quotes the identifier properly for the dialect.
- Column name **comes from an allowlist**, not raw input.
- `ASC/DESC` are trusted SQL literals.
- Tenant value remains bound.
- `sql.SQL(user_sort)` is **dangerous** if `user_sort` is a raw query fragment.

### 11.2. Identifier quoting does not replace a business allowlist

Even when a column name is properly quoted, a user can **select disallowed columns** if the app allows arbitrary column names. Review both **permission scope and business semantics** of dynamic identifiers.

## 12. SQLAlchemy: Core expressions are safer than manual text concatenation

A SQLAlchemy Core expression can bind values automatically:

```python
from sqlalchemy import select

def find_active_user(session, users_table, tenant_id, email):
    statement = (
        select(users_table.c.id, users_table.c.email)
        .where(users_table.c.tenant_id == tenant_id)
        .where(users_table.c.email == email)
    )
    return session.execute(statement).all()
```

An expression builder normally generates SQL + separate params; inspect compiled output/tests with the exact dialect and driver.

### 12.1. `text()` does not make Python string interpolation safe

```python
from sqlalchemy import text

# AVOID:
statement = text(
    "SELECT id FROM users WHERE email = '" + email + "'"
)

# PREFER: fixed SQL text and binding.
statement = text(
    "SELECT id FROM users WHERE email = :email"
)
session.execute(statement, {"email": email})
```

**The API name `text` is not a sanitizer.** It simply describes a textual SQL expression; reviewers must inspect how the SQL source is constructed.

### 12.2. Dynamic order-by with column objects

If the UI allows sorting by `"created"` or `"email"`:

```python
SORT_COLUMNS = {
    "created": users_table.c.created_at,
    "email": users_table.c.email,
}

column = SORT_COLUMNS.get(sort_key)
if column is None:
    raise ValueError("Unsupported sort key")

statement = select(users_table.c.id).order_by(column)
```

`users_table` is a trusted metadata/table object defined by the app. **Do not convert a raw user field string into textual SQL `order_by(text(user_sort))`.**

## 13. Java JDBC: locating `Statement` and `PreparedStatement`

Indicators needing review:

```java
// AVOID: user data inserted into SQL source.
String sql =
    "SELECT id FROM users WHERE email = '" + email + "'";

try (Statement stmt = connection.createStatement()) {
    ResultSet rows = stmt.executeQuery(sql);
}
```

Replace with:

```java
String sql = """
    SELECT id
    FROM users
    WHERE email = ? AND tenant_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    ps.setString(2, trustedTenantId);

    try (ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            String id = rows.getString("id");
            // Process approved DTO.
        }
    }
}
```

**`PreparedStatement` can still be unsafe if the SQL string passed to its constructor already concatenated raw input in structural parts.** For example:

```java
// AVOID: ORDER BY column is not allowlisted.
String sql =
    "SELECT id FROM users WHERE tenant_id = ? ORDER BY " +
    requestedColumn;

PreparedStatement ps = connection.prepareStatement(sql);
```

There is a placeholder for the tenant value, yet another fragment remains user-controlled. This is a key pattern when reviewing JDBC.

## 14. HQL/JPQL/JPA: ORM query language is also syntax

An HQL/JPQL statement has its own parser. Data concatenated into HQL can still create query-language injection:

```java
// AVOID:
String hql =
    "from Customer c where c.email = '" + email + "'";
var result = session.createQuery(hql, Customer.class).list();
```

Use parameters:

```java
var query = entityManager.createQuery(
    "select c from Customer c " +
    "where c.email = :email and c.tenantId = :tenant",
    Customer.class
);
query.setParameter("email", email);
query.setParameter("tenant", trustedTenantId);
var items = query.getResultList();
```

### 14.1. Criteria API requires checking field/operator sources

A JPA Criteria query can be built as object expressions instead of HQL text. Still, if the API lets users pick arbitrary entity field names, reviewers must check:
- Only mapped fields permitted for search/sorting are allowed.
- Operators belong to an allowlist.
- Type validation.
- No exposure of private associations/joins outside permissions.
- Limits/pagination.
- Tenant restrictions.

**AST/Criteria builders handle query syntax injection for values better than string concatenation, but do not perform authorization or enforce allowed-field policies automatically.**

## 15. Node.js: `pg`, `mysql2`, Knex, and tagged SQL templates

### 15.1. `pg`: SQL text and values must remain separate

Wrong:

```javascript
// AVOID: input becomes SQL source.
async function findOrder(pool, orderId) {
  const sql = "SELECT id FROM orders WHERE id = '" + orderId + "'";
  return (await pool.query(sql)).rows;
}
```

Fixed:

```javascript
async function findOrder(pool, orderId, principal) {
  if (typeof orderId !== "string" || orderId.length > 80) {
    throw new TypeError("Invalid order ID");
  }

  const result = await pool.query({
    text: "SELECT id, status FROM orders " +
          "WHERE id = $1 AND tenant_id = $2",
    values: [orderId, principal.verifiedTenantId],
  });

  return result.rows[0] ?? null;
}
```

`$1` and `$2` are PostgreSQL placeholders handled by the driver. `principal.verifiedTenantId` must come from an authenticated server context, not a raw request body.

### 15.2. `mysql2`: distinguish API semantics

```javascript
// AVOID:
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
await connection.query(sql);

// Use the driver's parameter-binding API:
const [rows] = await connection.execute(
  "SELECT id FROM users WHERE email = ?",
  [email],
);
```

Some drivers have `query` supporting values/placeholders via driver-side escaping/formatting, whereas `execute` can use prepared execution. **Do not conclude safe or unsafe solely from the method name**; check version, placeholder behavior, identifier helpers, and API contract. Never substitute placeholders with string interpolation.

### 15.3. Knex: builder values vs. raw fragments

```javascript
const rows = await knex("orders")
  .select("id", "status")
  .where("tenant_id", principal.verifiedTenantId)
  .where("status", requestedStatus)
  .limit(100);
```

Review:
- `requestedStatus` is a schema-validated scalar value.
- Table/column names are decided by the server.
- Does `knex.raw` use raw interpolation?
- Does `orderBy` take columns from an allowlist or raw client values?
- Are tenant filters/result limits in effect?

Knex/ORMs do not turn a user-selected arbitrary field into a **business-authorized field**.

### 15.4. Prisma: tagged templates and raw escape hatches

Certain Prisma raw-query APIs parameterize interpolated **values** when invoked under the proper tagged-template contract. Example:

```javascript
const users = await prisma.$queryRaw`
  SELECT id, email FROM "User" WHERE email = ${email}
`;
```

In this example, `${email}` is interpolated **directly inside the tagged template** passed to Prisma. With this API used according to contract, `email` is treated as a **bound value**; it is not equivalent to building a plain SQL string and passing it to a raw/unsafe API.

Review closely:
- `$queryRaw`/`$executeRaw` tagged APIs.
- `$queryRawUnsafe`/`$executeRawUnsafe`.
- `Prisma.raw` accepting raw SQL fragments.
- Dynamic `ORDER BY`/table/column names.
- Tenant ACLs and DB role permissions.

**A tagged API only guarantees value binding per its contract; arbitrary raw fragments are not automatically safe.** Verify the driver/Prisma version during review and test generated SQL + params.

## 16. C# / EF Core: `FromSqlRaw` can be right or wrong depending on the call

Wrong:

```csharp
// AVOID: string already contains raw value before calling EF.
string sql = "SELECT * FROM Orders WHERE CustomerId = '" +
             customerId + "'";

var orders = await context.Orders
    .FromSqlRaw(sql)
    .ToListAsync();
```

Use the parameterized API properly:

```csharp
var orders = await context.Orders
    .FromSqlRaw(
        "SELECT * FROM Orders WHERE CustomerId = {0}",
        customerId
    )
    .ToListAsync();
```

Or the interpolated API taking `FormattableString`:

```csharp
var orders = await context.Orders
    .FromSqlInterpolated(
        $"SELECT * FROM Orders WHERE CustomerId = {customerId}"
    )
    .ToListAsync();
```

**Distinction:** Plain C# interpolation evaluated into a `string` and then passed to `FromSqlRaw` loses the parameter boundary. An API accepting `FormattableString` such as `FromSqlInterpolated` can bind interpolated **values** per contract.

### 16.1. Dynamic column names require an allowlist

Table/column names, sort directions, and raw SQL fragments do not become valid identifiers through value parameters. Use LINQ/typed expressions when possible; if identifiers must be selected in raw SQL, map approved business options to trusted SQL identifiers while continuing to bind filter values.

### 16.2. Versioning

Overload names and supported methods differ across EF Core versions. Review on the actual dependency version; use tests to inspect SQL structure and parameter collections in a redacted way without logging credentials/PII.

## 17. Go `database/sql`: locating `fmt.Sprintf` and query args

Wrong:

```go
// AVOID:
query := fmt.Sprintf(
    "SELECT id FROM orders WHERE customer_id = '%s'",
    customerID,
)
rows, err := db.QueryContext(ctx, query)
```

Fixed:

```go
// ? placeholder applies to drivers/DBs supporting it.
const query = `
    SELECT id, status
    FROM orders
    WHERE customer_id = ? AND tenant_id = ?
`

rows, err := db.QueryContext(
    ctx, query, customerID, trustedTenantID,
)
```

For PostgreSQL drivers, placeholders are typically `$1`/`$2`. `context.Context` supports cancellation/deadlines if supported by the driver; the DB still needs timeouts, quotas, and result limits.

### 17.1. `Sprintf` is not always a finding

```go
// Trusted constants only: does not prove injection.
const prefix = "SELECT id FROM orders ORDER BY "
const column = "created_at"
query := fmt.Sprintf("%s%s", prefix, column)
```

If `column` later accepts a value from HTTP, the situation changes. Reviewers need to trace **provenance**, not flag every `Sprintf` as a security bug.

## 18. Stored procedures: outer binding does not guarantee inner dynamic SQL

An API invoking a procedure with bound parameters can still suffer injection if the procedure concatenates data into SQL source internally.

### 18.1. SQL Server: `sp_executesql`

```sql
DECLARE @sql nvarchar(max) =
    N'SELECT id FROM dbo.Orders WHERE customer_id = @id';

EXEC sys.sp_executesql
    @sql,
    N'@id nvarchar(80)',
    @id = @customerId;
```

`@customerId` is passed as a value. If code builds `@sql` by concatenating raw `@customerId`, injection risk returns. Dynamic identifiers need trusted allowlists/quoting, never raw text.

### 18.2. PostgreSQL PL/pgSQL: `EXECUTE ... USING`

```sql
-- Example inside a PL/pgSQL function body:
EXECUTE
    'SELECT id FROM orders WHERE tenant_id = $1'
USING trusted_tenant_id;
```

For dynamic identifiers, PostgreSQL `format()` provides the `%I` placeholder to quote identifiers, yet **quoting does not grant permission to pick arbitrary tables/columns**. Business allowlists and least privilege are still required.

### 18.3. Stored routine privileges

Check owner/`SECURITY DEFINER`, search path, routine dependencies, and DB roles. A routine with elevated privileges increases injection impact. If its definition is absent from the repo, record a **review gap**; do not declare it safe.

## 19. Dynamic clauses: `ORDER BY`, projection, joins, grouping, and paging

Structures often driven by UI/report config:
- Sort field/direction.
- Group-by dimension.
- Selected columns/projection.
- Filter operator.
- Aggregate function.
- Join targets.
- Table/schema name.
- Pagination limit/offset.

**Value parameters cannot represent arbitrary SQL syntax.**

### 19.1. Business allowlists control structure

```javascript
const SORT_FIELDS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});
const DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function trustedSortFragment(option, direction) {
  if (
    typeof option !== "string" ||
    typeof direction !== "string" ||
    !Object.hasOwn(SORT_FIELDS, option) ||
    !Object.hasOwn(DIRECTIONS, direction)
  ) {
    throw new TypeError("Unsupported sort");
  }

  return "ORDER BY " +
    SORT_FIELDS[option] + " " + DIRECTIONS[direction];
}
```

Only trusted literals from the maps are concatenated into SQL structure. Check **field-level permissions**: a syntactically allowed column is not necessarily allowed for every principal.

### 19.2. `ORDER BY ?` does not bind an identifier

On many engines:

```sql
SELECT id FROM orders ORDER BY ?;
```

`?` is a value expression, and does not become a user-selected column name. Select columns via trusted identifier mapping or AST nodes.

### 19.3. `LIMIT`/`OFFSET`

On supporting drivers/engines, limit/offset values can be bound; still, parse them as valid integers, cap the maximum, prevent negative/unbounded offsets, and enforce cost budgets. Parameterization does not make a huge offset a cheap query.

## 20. `LIKE`, `IN`, and inner query-language semantics

### 20.1. `LIKE` wildcard policy

```python
def escape_like(term: str) -> str:
    return (
        term.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
    )

def find_literal(conn, term):
    pattern = "%" + escape_like(term) + "%"
    return conn.execute(
        "SELECT id FROM products WHERE name LIKE ? ESCAPE '\\'",
        (pattern,),
    ).fetchall()
```

Example uses SQLite semantics. `escape_like` is strictly for **LIKE pattern literals**; `?` is still needed to bind the **SQL value**. If business logic supports wildcard search, define a grammar and resource budgets instead of escaping all wildcards.

### 20.2. `IN` is not a CSV string

Wrong:

```python
sql = "SELECT id FROM orders WHERE id IN (" + ",".join(ids) + ")"
```

Better: generate placeholders and bind each scalar, or use array parameters when supported by the DB, e.g., PostgreSQL:

```python
cur.execute(
    "SELECT id FROM orders WHERE id = ANY(%s)",
    (validated_ids,),
)
```

Validate types, max list count, empty-list semantics, and tenant authorization.

### 20.3. Inner parsers

A bound SQL string passed into a **regex, full-text query, JSONPath, or search query-string function** still has its own semantics in that inner interpreter. Reviews must identify the final parser; SQL binding does not automatically escape Lucene/XPath/regex syntax.

## 21. NoSQL: a JSON object can be query syntax

MongoDB filters and aggregation pipelines have **operator semantics**. Anti-pattern:

```javascript
// AVOID: client chooses the entire filter structure.
async function listOrders(db, req) {
  return db.collection("orders")
    .find(req.body.filter)
    .toArray();
}
```

Keys like `$eq`, `$or`, `$regex` are not ordinary text fields to the query interpreter.

### 21.1. Fixed operators and validated scalar values

```javascript
async function listOrders(db, principal, input) {
  const validStatuses = new Set(["NEW", "PAID", "SHIPPED"]);

  if (
    typeof input.status !== "string" ||
    !validStatuses.has(input.status)
  ) {
    throw new TypeError("Invalid status");
  }

  return db.collection("orders")
    .find({
      tenantId: principal.verifiedTenantId,
      status: { $eq: input.status },
    }, {
      projection: { _id: 0, id: 1, status: 1 },
    })
    .limit(100)
    .toArray();
}
```

`$eq` and field names come from source code; input supplies only the value. Authenticated tenant identity and result budgets are still required.

### 21.2. Do not merge raw filter objects

```javascript
// AVOID:
const filter = {
  tenantId: principal.verifiedTenantId,
  ...req.body.filter,
};
```

The raw object can overwrite `tenantId` or inject arbitrary operators into the query. **Reordering the spread is not a general security policy.** Build typed filters from individually validated fields.

### 21.3. Aggregation pipelines

A client-submitted `pipeline` array can contain stages/expressions capable of accessing data or consuming resources beyond intent. Do not forward raw pipelines to `aggregate()`. If custom reporting is needed, build a restricted business DSL:
- Field/operator/stage allowlists.
- Max stages/depth/cost.
- Required tenant scope.
- Projection/join permissions.
- No arbitrary server-side scripts unless required.
- Result and execution limits.

## 22. Search engine DSLs and query-string parsers

Elasticsearch/OpenSearch accept structured JSON DSLs. A builder using typed fields/operators protects semantics better than raw query strings:

```javascript
function buildSearchRequest(principal, term) {
  if (typeof term !== "string" || term.length > 120) {
    throw new TypeError("Invalid search term");
  }

  return {
    size: 20,
    query: {
      bool: {
        filter: [
          { term: { tenant_id: principal.verifiedTenantId } },
        ],
        must: [
          { match: { title: term } },
        ],
      },
    },
  };
}
```

Review: index/tenant scope, fields, query operators, search result privacy, size, expensive queries, and timeouts.

### 22.1. `query_string` differs from text search

Some search APIs accept a **query-string language** supporting operators, field selectors, wildcards, and grouping. Passing raw client text to a query-string parser lets the client control a language's grammar. If the product needs **keyword search**, pick a search API with matching text semantics or a restricted DSL; do not treat a regex “search query sanitizer” as proof all operators were removed.

### 22.2. Search injection differs from SQL injection

An application may parameterize SQL metadata queries perfectly and still pass raw user search strings to a query-string search interpreter. **Each parser needs its own control**; do not reuse HTML/SQL escaping.

## 23. LDAP, XPath, and XQuery: dynamic queries beyond SQL

### 23.1. LDAP filter construction

LDAP filters have their own grammar. Do not concatenate a user value into a raw filter:

```python
# AVOID:
filter_text = "(uid=" + supplied_uid + ")"
results = ldap_client.search_s(base_dn, scope, filter_text)
```

If the library takes a filter string, use context-appropriate **LDAP filter escaping** via a suitable library, e.g., `python-ldap`:

```python
from ldap.filter import escape_filter_chars

value = escape_filter_chars(supplied_uid)
filter_text = "(uid=" + value + ")"
```

This escapes for a **filter value**, not a distinguished name (DN). DNs have different rules. Reviewers must also check base DN, search scope, field/operator allowlists, directory permissions, result limits, and timeouts.

### 23.2. XPath variable binding

```python
# AVOID: client value becomes XPath expression.
expression = "//user[@id='" + supplied_id + "']"
matches = root.xpath(expression)
```

With `lxml`:

```python
matches = root.xpath(
    ".//user[@id = $wanted]",
    wanted=supplied_id,
)
```

`$wanted` is an XPath variable. XML escaping protects XML source, not XPath expression literal syntax. Dynamic selectors require business allowlists or typed traversal.

### 23.3. XQuery and stored expressions

XQuery processors support external variables in many implementations. If the app loads `queryText` from DB/config or allows admins/partners to create filter languages:
- Who is allowed to edit query source?
- Are values externally variable-bound?
- Are functions, network/file access, and external document resolution restricted?
- Are results scoped by principal/tenant?
- Does the query have time/memory/result budgets?

A query stored in a database **can still be untrusted** if users wrote it.

## 24. GraphQL variables protect only GraphQL source, not SQL in resolvers

Anti-pattern:

```javascript
// AVOID: raw client term in GraphQL document source.
const document =
  'query { search(term: "' + term + '") { id } }';
```

Use variables:

```javascript
const document = `
  query Search($term: String!) {
    search(term: $term) { id title }
  }
`;

const data = await client.request(document, { term });
```

Yet the resolver can still introduce SQL bugs:

```javascript
// AVOID: GraphQL variable concatenated into SQL text.
async function searchResolver(_, args, context) {
  const sql =
    "SELECT id FROM documents WHERE title = '" + args.term + "'";
  return context.db.query(sql);
}
```

Fix with SQL parameterization inside the resolver. **Each parser has its own boundary**; never rely on GraphQL variables to guarantee safety downstream.

### 24.1. GraphQL query cost and authorization

A valid GraphQL document can still access too many fields or trigger resolver fan-out. Review:
- Field/resource authorization.
- Tenant scoping, DataLoader/cache separation.
- Query depth/cost, pagination.
- Variable type/size validation.
- Dynamic SQL projection names from GraphQL selection sets.
- Error masking and data leakage.

### 24.2. Server-to-server GraphQL query generation

If the backend builds a GraphQL document based on client-chosen field lists, fields must map to **schema-approved fragments**. Passing scalar values via variables does not make arbitrary field selection safe.

## 25. AI/LLM-generated SQL: model output does not become a trusted query automatically

```text
User question or RAG content
  -> LLM proposes SQL / query DSL
  -> application executes result
  -> database or search engine returns data
```

A model can generate queries targeting private tables, cross-tenant records, expensive joins, unintended DML/DDL, or function calls. Prompt injection via retrieved documents can also influence the output. Writing “generate safe SELECT only” in a prompt **is not enforcement**.

### 25.1. What to check in code review

1. Does raw model text go straight into `db.execute` or an unsafe query API?
2. Do tool credentials/DB roles hold overly broad privileges?
3. Can the user/model pick arbitrary schemas, tables, fields, or operations?
4. Is there dialect-accurate AST parsing and an allowlist policy for permitted query constructs?
5. Is row-level/tenant authorization enforced by the server?
6. Are there timeouts, max rows/bytes, and resource-cost limits?
7. Is human approval required for sensitive actions?
8. Are there safe audit/provenance records and tests for prompt injection scenarios?

Even an AST containing only `SELECT` can read disallowed tables or cause DoS. A read-only DB account restricts writes, yet does not restrict all SELECTs and disclosures.

### 25.2. Translating model output into **business intent**

Instead of requesting SQL, use a schema:

```json
{
  "operation": "orders_by_status",
  "parameters": {
    "status": "PAID"
  }
}
```

The backend selects `operation` from an allowlist, validates `status` and the principal, and runs a **fixed server-owned parameterized query**. This boundary is far easier to review and test than raw SQL generation.

## 26. Second-order injection: stored data is still data

A request stores data using bind parameters:

```python
conn.execute(
    "INSERT INTO saved_reports(name) VALUES (?)",
    (report_name,),
)
```

A worker reads it back and misuses it:

```python
# AVOID: saved string used as SQL source.
saved_name = load_saved_report_name()
sql = "SELECT id FROM saved_reports WHERE name = '" + saved_name + "'"
rows = conn.execute(sql).fetchall()
```

```mermaid
flowchart TD
    A["User creates saved value"] --> B["Parameterized INSERT"]
    B --> C["DB / cache / queue"]
    C --> D["Nightly worker or report builder"]
    D --> E{"How does consumer treat value?"}
    E -->|"Bind data"| F["Fixed query + params"]
    E -->|"Concatenate into query source"| G["Second-order injection boundary"]
    H["Reviewer checks provenance across time"] --- C
```

### 26.1. Fields that commonly hide query source

`savedFilter`, `queryExpression`, `whereClause`, `orderExpression`, `reportTemplate`, `customQuery`, `searchDSL`, `predicate`, and `formula` all merit inspection. Field names **are not proof**; determine who can edit them and where they are compiled/executed.

### 26.2. Config and feature flags also have trust boundaries

A query template in version-controlled config reviewed by developers differs from a config editable by partners in a self-service UI. Establish actual edit permissions before labeling anything a trusted SQL fragment.

## 27. Syntax injection, authorization, and query cost are three distinct layers

A properly prepared query can still:
- Read another tenant's document if authorization is missing.
- Return private columns due to unrestricted projection.
- Export data when the caller lacks export permission.
- Trigger a full table scan via a broad wildcard search.
- Return too many rows or consume excessive CPU.
- Run under an overly broad DB role.
- Leak raw DB errors as an oracle.

### 27.1. Safe binding without tenant scope

```python
def get_document(conn, document_id):
    return conn.execute(
        "SELECT id, private_note FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()
```

This query is safe against `document_id` changing SQL syntax, yet **does not prevent BOLA/IDOR**. Verified principal/tenant scope, resource policy, and output field controls are required.

### 27.2. Bound `LIKE` does not mean a cheap query

```sql
SELECT id FROM orders WHERE name LIKE ?;
```

A broad pattern can still force a full-table scan. Apply pattern policies, indexes, pagination, statement timeouts, cost budgets, and quotas. SQL binding solves **parser syntax**, not availability.

### 27.3. Error masking is a separate layer

Hiding raw SQL exceptions reduces information disclosure, but does not fix query concatenation. Error-based/blind channels can still alter results, timing, or side effects even if every failure returns `INTERNAL_ERROR`.

## 28. When to log a finding vs. when more evidence is needed

A complete finding needs:
1. **Source:** where the data comes from and who can modify it.
2. **Propagation:** which helpers the code path traverses.
3. **Sink:** which driver/query interpreter executes it.
4. **Boundary failure:** why input alters syntax/operations outside policy.
5. **Controls:** existing validation, binding, allowlists.
6. **Impact:** DB privileges, data classification, tenant isolation.
7. **Remediation:** replacement API/builder.
8. **Expected regression tests**.
9. **Assumptions** and missing evidence.

### 28.1. Concise finding example

> **Illustrative finding:** The search route takes `sortBy` from HTTP query and concatenates it directly into `ORDER BY` in the repository; `status` is bound, but `sortBy` bypasses any allowlist. **Proven impact:** clients dictate SQL structure outside the sort API contract. **Fix:** map business keys to trusted columns, allowlist direction, keep bound filter values, and test dynamic query shapes. **Unverified:** DB role and unauthorized data disclosure scope.

Do not claim RCE or data exfiltration without evidence.

### 28.2. Candidate findings

If a helper `sanitizeSort` might be an allowlist whose implementation has not been read, library binding depends on version, or a stored routine is absent from the repo, record a **review gap** and specific questions. Never rush to “safe” or “critical” based on a method name.

## 29. Process for proving a query sink safe

```mermaid
flowchart TD
    A["Find execution sink"] --> B{"Query source or AST?"}
    B -->|"Fixed SQL"| C["Verify bind parameters"]
    B -->|"Dynamic fragments"| D{"Who controls fragments?"}
    D -->|"Trusted allowlist"| E["Check business field permissions"]
    D -->|"Untrusted strings/objects"| F["Trace source and create finding"]
    C --> G["Verify authz and resource budgets"]
    E --> G
    F --> H["Refactor to binding or typed builder"]
    H --> G
    G --> I["Document evidence and assumptions"]
```

A prepared query **can still contain an uncontrolled dynamic fragment**. Conclusions should take one of three states:
- **Confirmed issue:** proven that untrusted data affects query grammar/operators outside policy.
- **Safe under stated assumptions:** values bound, structure controlled by allowlist/AST, permissions/budgets reviewed.
- **Needs investigation:** missing adapter code, DB routine, config edit policy, or driver semantics.

Never use “grep found nothing” as proof that the entire system is safe.

## 30. Unit tests proving data is separate from source

### 30.1. Python in-memory SQLite

```python
import sqlite3

def setup_db():
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            email TEXT NOT NULL
        )
    """)
    conn.executemany(
        "INSERT INTO customers(id, tenant_id, email) VALUES (?, ?, ?)",
        [
            (1, "tenant-A", "o'connor@example.com"),
            (2, "tenant-B", "o'connor@example.com"),
        ],
    )
    return conn

def find_email(conn, tenant_id, email):
    return conn.execute(
        "SELECT id FROM customers WHERE tenant_id = ? AND email = ?",
        (tenant_id, email),
    ).fetchall()

def test_apostrophe_is_data():
    conn = setup_db()
    try:
        assert find_email(
            conn, "tenant-A", "o'connor@example.com"
        ) == [(1,)]
    finally:
        conn.close()

def test_tenant_predicate():
    conn = setup_db()
    try:
        assert find_email(
            conn, "tenant-B", "o'connor@example.com"
        ) == [(2,)]
    finally:
        conn.close()
```

This tests **query data semantics**. In production, `tenant_id` must come from an authenticated principal; a test passing `"tenant-B"` directly into the repository does not prove end-user authorization is correct.

### 30.2. Node `pg`: inspect SQL text and bound values

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("lookup separates query structure from data", async () => {
  const calls = [];
  const fakePool = {
    async query(cmd) {
      calls.push(cmd);
      return { rows: [] };
    },
  };

  const input = "O'Connor";
  const principal = { verifiedTenantId: "tenant-A" };

  await findOrder(fakePool, input, principal);

  assert.equal(calls.length, 1);
  assert.match(calls[0].text, /WHERE id = \$1/);
  assert.deepEqual(calls[0].values, [
    "O'Connor",
    "tenant-A",
  ]);
  assert.equal(calls[0].text.includes(input), false);
});
```

`findOrder` is the function from section 15. Unit tests check the driver API boundary and do not replace integration tests against production DB/ORM versions.

### 30.3. Dynamic sort allowlist tests

```javascript
import assert from "node:assert/strict";

assert.equal(
  trustedSortFragment("created", "desc"),
  "ORDER BY created_at DESC"
);
assert.throws(
  () => trustedSortFragment("unknown_field", "desc")
);
assert.throws(
  () => trustedSortFragment("created", "unknown_direction")
);
```

No exploit payload is needed; testing that **unknown input produces no SQL structure** suffices to verify the allowlist property.

### 30.4. Property-based invariants

For every schema-valid value:
- Query source/AST changes only through **trusted structural choices**.
- Input enters the parameter collection, never raw query text.
- Unknown selectors/operators are rejected prior to execution.
- No silent truncation/normalization alters resource identity.
- Principal/tenant scope never comes from raw user fields.
- Rejected requests produce no side effects.
- Public errors contain no raw SQL exceptions.

An ORM may change whitespace or generated aliases across versions; avoid brittle byte-for-byte snapshots when you can assert **bound parameters + AST semantics**.

## 31. Integration tests: permissions, parser boundaries, and availability

| Test | Boundary | Expected |
| --- | --- | --- |
| Name with apostrophe | SQL binding | Preserved as value |
| Unicode or whitespace | Encoding | Does not become syntax |
| Wrong numeric type | Schema | Reject before DB |
| Unknown sort key | SQL structure | Reject |
| Allowed sort choices | Identifier mapping | Trusted fragments |
| Overly long `IN` list | Query cost | Limit/reject |
| `LIKE` with wildcard | Pattern grammar | Per contract |
| ORM raw escape hatch | Query execution | No raw interpolation |
| Stored procedure dynamic SQL | DB routine | Parameterized inside |
| Mongo raw operator object | NoSQL | Not forwarded |
| Saved filter from DB | Second order | Typed builder |
| GraphQL → SQL resolver | Multi-parser | Bind SQL value |
| Tenant A reads resource B | Authorization | Denied/no data |
| Unexpected SQL exception | Error | Safe response, internal alert |
| Expensive query | Availability | Timeout/cap |
| LLM-generated query | Tool execution | No arbitrary privileged raw SQL |
| Driver upgrade | Regression | Binding remains accurate |

**Do not use SQL parser errors or HTTP 500 as the sole oracle.** A query can change meaning without throwing an exception. Test against an authorized staging/ephemeral DB, combining query params, data results, permission checks, and resource limits.

## 32. False positives when searching for dynamic queries

- **Trusted fragments:** concatenating two code-owned SQL constants creates no untrusted syntax.
- **Typed AST builder:** queries varying by permitted business enums with bound values.
- **Migrations/test fixtures:** may contain static SQL or intentionally vulnerable examples; check whether they run with untrusted data.
- **Log strings:** containing the word `SELECT` are not execution sinks, though logging raw queries may leak SQL/PII.
- **Helper naming:** `safeQuery`/`sanitizeSort` is insufficient proof; inspect implementation and callers.

Example of potentially valid concatenation:

```python
BASE = "SELECT id FROM users "
CONDITION = "WHERE tenant_id = ?"
sql = BASE + CONDITION
conn.execute(sql, (trusted_tenant,))
```

If one fragment is later replaced with an HTTP value, re-review is required. **Trust is a property of provenance and API boundaries, not variable names.**

## 33. Remediation: from raw strings to typed capabilities

A remediation sequence:
1. Move SQL/HQL values to driver bind parameters.
2. Move dynamic identifiers/operators/sorts to business allowlists.
3. Move NoSQL raw filters to typed DTOs → fixed operators.
4. Restrict DB/role privileges and enforce tenant ACLs.
5. Enforce query time/result/list budgets.
6. Use domain schema validation, not character blacklists.
7. Apply centralized safe errors/log redaction.
8. Add regression tests for both syntax and authz.
9. Check backward compatibility with existing clients.
10. Document rationale if dynamic query text managed by privileged admins is genuinely required.

Wrong:

```python
# DO NOT fix SQL concatenation with character filtering.
clean = user_input.replace("'", "").replace(";", "")
sql = "SELECT id FROM users WHERE email = '" + clean + "'"
```

Right: fixed SQL template and bound value; a valid email containing an apostrophe preserves its exact meaning.

### 33.1. Raw query APIs require tight scoping

If raw SQL is used for reports or DDL:
- Source fragments come from developer-owned constants.
- Identifiers come from allowlists and dialect-aware quoting.
- Scalar values are bound.
- Do not expose raw operators/expressions from users.
- Least-privilege account, timeouts, limits.
- Tests inspect generated SQL + parameters.

**Do not mechanically ban all dynamic queries**: a typed query builder with proper allowlists, binding, and authorization is a sound design.

## 34. Review comments: writing actionable feedback

A good comment:

> `listOrders()` reads `sortBy` from HTTP query and concatenates it into `ORDER BY`, while `status` uses a bound parameter. I don't see an allowlist for `sortBy`. Could we map `created`/`total` to trusted columns and `asc`/`desc` to constants, then add tests confirming unknown sorts are rejected and SQL source contains no raw input?

A low-value comment:

> “SQL string concatenation, definitely RCE.”

The second lacks provenance, execution sink, privileges, and test evidence. If DB permissions or capabilities are unclear, state **what is proven** and **what needs verification**. Never infer RCE or cross-tenant exfiltration from a grep match alone.

## 35. Case study A: finding dynamic `ORDER BY` in a multi-tenant reporting API

### 35.1. Context

An API lets users query reports:

```http
GET /api/reports?status=PAID&sortBy=created&direction=desc
Authorization: Bearer ...
```

Business rules allow only:
- Filter `status` in `NEW`, `PAID`, `ARCHIVED`.
- Sort by `created` or `total`.
- Sort direction `asc`/`desc`.
- Max page size 100.
- View only reports belonging to the authenticated tenant.

### 35.2. Code found by the reviewer

```javascript
// AVOID:
async function listReports(db, req, principal) {
  const status = req.query.status;
  const sortBy = req.query.sortBy;

  const sql =
    "SELECT id, total_amount, created_at FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + sortBy;

  return db.query(sql, [
    principal.verifiedTenantId,
    status,
  ]);
}
```

`tenant_id` and `status` are bound. However, `sortBy` becomes raw SQL structure. Using a naive heuristic like “query has `$1` and `$2` so it's safe” would miss this.

### 35.3. Recording the dataflow

```text
GET /api/reports?sortBy=...
    -> req.query.sortBy
    -> local variable sortBy
    -> string concatenation after ORDER BY
    -> db.query(sql, params)
    -> PostgreSQL SQL parser
```

**Questions to verify:**
1. Does the gateway allowlist `sortBy`? If so, can the contract be bypassed via another caller?
2. Is the repository function called from a queue/admin service?
3. Which columns/tables can the DB role read?
4. Do field-level permissions apply to `total_amount`?
5. Are query timeouts/result caps enforced?
6. Do public errors leak DB syntax errors?

### 35.4. Fix using trusted fragments

```javascript
const STATUS = new Set(["NEW", "PAID", "ARCHIVED"]);
const SORTS = new Map([
  ["created", "created_at"],
  ["total", "total_amount"],
]);
const DIRECTIONS = new Map([
  ["asc", "ASC"],
  ["desc", "DESC"],
]);

async function listReports(db, input, principal) {
  if (!STATUS.has(input.status)) {
    throw new TypeError("Unsupported status");
  }
  if (
    !SORTS.has(input.sortBy) ||
    !DIRECTIONS.has(input.direction)
  ) {
    throw new TypeError("Unsupported sort");
  }

  const limit = Number(input.limit ?? 50);
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new TypeError("Invalid page size");
  }

  const column = SORTS.get(input.sortBy);
  const direction = DIRECTIONS.get(input.direction);

  // Only trusted strings from allowlists are concatenated into structure.
  const text =
    "SELECT id, total_amount, created_at FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + column + " " + direction + " " +
    "LIMIT $3";

  const result = await db.query({
    text,
    values: [principal.verifiedTenantId, input.status, limit],
  });
  return result.rows;
}
```

This snippet is an **illustrative example**, omitting auth middleware, error mapping, per-report authorization, or cursor pagination. If `total_amount` is a sensitive field, **the choice `total` itself also requires field-level permission**. The DB/index/driver may require a tie-breaker for stable pagination.

### 35.5. Review acceptance tests

- `created/asc` and `total/desc` produce the expected trusted clauses.
- Out-of-allowlist `sortBy` is rejected before the DB call.
- Out-of-allowlist `direction` is rejected.
- `status` is a bound value.
- `limit` is a bounded integer and bound parameter.
- `tenant_id` comes from the authenticated principal.
- Authorized tenant A sees no reports from tenant B.
- Output leaks no unauthorized fields.
- SQL errors are not sent raw to clients.
- DB role/result/time quotas are appropriate.

**Desired outcome:** reviewers can prove the dynamic sort is **constrained in both structure and privileges**, rather than just seeing “sanitized” input.

## 36. Case study B: saved filters in the database and background workers

### 36.1. Data flow

A product lets users save report configurations:

```json
{
  "name": "My weekly orders",
  "filter": {
    "status": "PAID",
    "minTotal": 100
  }
}
```

Path:

```text
POST /saved-reports
  -> validate JSON
  -> parameterized INSERT to saved_reports
  -> queue report job
  -> worker reads saved_reports.filter_json
  -> builds dynamic query
  -> exports CSV
```

### 36.2. The second-order trap

If the worker takes a `filterExpression` string and concatenates it into SQL:

```python
# AVOID:
saved_filter = get_saved_filter(report_id)
sql = "SELECT id, total FROM orders WHERE " + saved_filter
rows = db.execute(sql).fetchall()
```

then DB-sourced data is still becoming query grammar. The initial parameterized INSERT **does not protect the consumer**.

### 36.3. Fix: typed filter schema → fixed SQL

Example with a very narrow schema:

```python
from decimal import Decimal

ALLOWED_STATUSES = {"NEW", "PAID", "ARCHIVED"}

def list_saved_report_orders(
    conn,
    saved_filter: dict,
    trusted_tenant_id: str,
):
    if type(saved_filter) is not dict:
        raise ValueError("Invalid saved filter")
    if set(saved_filter) != {"status", "minTotal"}:
        raise ValueError("Unexpected filter fields")

    status = saved_filter["status"]
    if type(status) is not str or status not in ALLOWED_STATUSES:
        raise ValueError("Invalid status")

    # Avoid float precision issues and arbitrary SQL expressions.
    min_total = Decimal(str(saved_filter["minTotal"]))
    if not min_total.is_finite() or min_total < 0:
        raise ValueError("Invalid minimum total")

    return conn.execute(
        """
        SELECT id, total
        FROM orders
        WHERE tenant_id = ?
          AND status = ?
          AND total >= ?
        ORDER BY id
        LIMIT 500
        """,
        (trusted_tenant_id, status, str(min_total)),
    ).fetchall()
```

**Example limitations:** `Decimal(str(...))` is suitable only if the request schema already restricted input types and precision. Production needs explicit decimal parsing/scale/range, rejecting arbitrary objects or non-finite numbers; if using an SQLite test adapter, DB numeric affinity and decimal types require integration tests. Obtain tenant from trusted report ownership context, **not from user-editable JSON stored in the DB**.

### 36.4. CSV export is another sink

An already safe SQL query can still export user-controlled text fields into CSV that spreadsheets interpret as formulas. A **separate** spreadsheet-safe export policy is needed, alongside CSV serialization, row/file size limits, and download authorization.

**Lesson:** Review from source to **all downstream consumers**, do not stop at a safe INSERT.

## 37. Practical PR review workflow

A concise workflow for every PR modifying data access:

1. **Identify the diff:** which endpoints/services/repositories/stored procedures changed?
2. **Locate query clients:** drivers, ORMs, search/LDAP/XPath, generated-query tools.
3. **List source fields:** parameters, payloads, saved filters, queue messages.
4. **Find structure-building sites:** raw strings, interpolations, builders, and object spreads.
5. **Follow to actual sinks:** `execute`, `query`, `find`, `aggregate`, `search`.
6. **Classify values/structure:** what is bound, what is concatenated?
7. **Check trust/provenance:** code-written literal, allowlist, or client input?
8. **Check policies:** authorization, tenant, field projection, limits, errors.
9. **Check alternate paths:** background workers, caching, stored procedures, batch imports.
10. **Write tests:** syntax/data separation, negative selectors, ownership, cost.
11. **Assess impact by evidence:** do not assume unverified DB capabilities.
12. **Write comments/findings:** file/function, source→sink, fix, assumptions.
13. **Re-verify diff after fix:** no raw query fallbacks remain.
14. **Update catalog/rules:** add static search rules if the pattern could recur.
15. **Record review gaps:** uninspected dependencies/procedures.

### 37.1. Do not review only the controller

A route may call an intermediate service, an admin job may reuse a repository, and a query template may be loaded from the DB. **Review by execution flow**, not by single-file boundaries.

### 37.2. Do not review only SQL injection

The same function might:
- Parameterize SQL.
- Yet pass a user filename into a shell string.
- Or feed data into HTML `innerHTML`.
- Or run a string-concatenated XPath expression.
- Or let model output call a raw DB tool.

Each parser boundary requires its own tooling and evidence.

## 38. Anti-patterns and accurate interpretation

| Pattern | Review mistake | Accurate judgment |
| --- | --- | --- |
| `"SELECT..." + input` | “Just text” | Find sink; if executed, review syntax |
| `db.query(sql, params)` | “Has params so safe” | Check if SQL text contains raw fragments |
| `PreparedStatement(sql)` | “Definitely safe” | How was the SQL source built? |
| `ORM.query(...)` | “ORM blocks everything” | Inspect raw HQL/SQL helpers and dynamic fields |
| `sql.Identifier(userField)` | “Quoted so allowed” | Still requires business allowlist |
| `WHERE col LIKE ?` | “No more wildcard issue” | Pattern grammar still has semantics |
| `IN (...)` via `join` | “IDs are all numbers” | Bind individual values/arrays, validate count |
| `req.body.filter` → Mongo `find` | “JSON is pure data” | Operators are query syntax |
| `...req.body.filter` into tenant filter | “Tenant is in the object” | Can be overridden/DSL injected |
| Raw Elasticsearch `query_string` | “Not SQL so safe” | Separate search grammar |
| GraphQL variables | “Resolver SQL is safe” | SQL sink must bind separately |
| `xmlEscape` before XPath | “Already escaped” | Use XPath variables or proper literal handling |
| Stored procedure outer bind | “Routine is inherently safe” | Review inner dynamic SQL |
| Data loaded from DB | “Internal is trusted” | Provenance/second-order risk |
| `LLM generated SELECT` | “SELECT only so safe” | AST/dataset/role/cost/tenant checks |
| SQL string in unit test | “Production injection” | Verify actual runtime sink |
| Trusted constants concat | “Concatenation is a bug” | Check provenance, any user flow? |
| Prepared SQL query missing tenant filter | “No injection so done” | Check BOLA/authorization |
| WAF blocks keywords | “No need to fix query concat” | WAF is defense in depth only |
| Tests only check HTTP 500 | “No error means safe” | Query semantics/params/ACL tests |

## 39. Guided code review exercises

Below are three small snippets. Identify the **candidate sink**, **dynamic data**, **existing defenses**, and **questions to ask**.

### 39.1. Snippet A

```javascript
async function lookup(pool, req) {
  return pool.query({
    text: "SELECT id FROM orders WHERE status = $1",
    values: [req.query.status],
  });
}
```

**Review notes:** SQL parameter binding is used for `status`. No SQL syntax injection is visible in the snippet. Still must check input type/range, authentication/tenant scope, DB role, query cost, and caller contract. Do not declare completely safe from a few lines alone.

### 39.2. Snippet B

```javascript
async function lookup(pool, req) {
  const sql =
    "SELECT id FROM orders WHERE tenant_id = $1 ORDER BY " +
    req.query.sort;

  return pool.query(sql, [req.auth.tenantId]);
}
```

**Review notes:** `sort` is a candidate raw SQL structure; the tenant value is bound, yet `ORDER BY` is unprotected. Verify trust of `req.query.sort`, look for upstream allowlists, fix by mapping approved columns/directions. Check that `req.auth` is genuinely verified by middleware.

### 39.3. Snippet C

```python
def lookup(conn, user_status, trusted_tenant):
    conditions = [
        "tenant_id = ?",
        "status = ?",
    ]
    sql = (
        "SELECT id FROM orders WHERE " +
        " AND ".join(conditions)
    )
    return conn.execute(
        sql,
        (trusted_tenant, user_status),
    ).fetchall()
```

**Review notes:** Dynamic construction joins **code-owned SQL fragments**, with values still bound. This is not SQL injection by itself. Review `trusted_tenant` provenance, result limits, whether conditions can later be altered from raw config/input, and data permissions.

### 39.4. General takeaways

- **Do not flag solely because of string concatenation.**
- **Do not approve solely because of a placeholder.**
- Always ask **which source controls which part of the query text/AST**, and test it.
- Do not overlook authz/availability while focusing on injection.

## 40. Code review checklist: Find dynamic query

1. Is there an inventory of in-scope DB/search/query clients?
2. Have actual execution sinks been located, not just strings with `SELECT`?
3. Have query sources, templates, and dynamic fragments been identified?
4. Is input traced from HTTP, queues, DB, files, configs, AI outputs?
5. Has helper/interprocedural propagation been inspected?
6. Have wrappers like `db.run`/`repository.search` had their implementations opened?
7. Have driver/ORM/DB dialect versions been confirmed?
8. Does query text concatenate user-controlled strings?
9. Do Python f-strings/format/% construct SQL source?
10. Is Java/C# string interpolation passed to raw execution APIs?
11. Are Node plain template strings distinguished from safe tagged APIs?
12. Do raw/unsafe/literal escape hatches accept input?
13. Do values use driver binding with proper API and types?
14. Are placeholders ever replaced by manual string interpolation?
15. Are dynamic `ORDER BY` fields/directions allowlisted?
16. Do dynamic table/column/schema/identifiers have business permissions?
17. Is dialect-accurate identifier quoting used without skipping allowlists?
18. Do `LIMIT`/`OFFSET` enforce bounded integers and timeouts?
19. Do `IN` lists use binding/array APIs and max counts?
20. Is `LIKE` pattern policy separated from SQL binding?
21. Can SQL AST/criteria builders still accept raw operators?
22. Do ORM/HQL/JPQL queries use parameters properly?
23. Are dynamic SQL statements inside stored routines bound?
24. Do DB roles/`SECURITY DEFINER`/search paths have appropriate privileges?
25. Are NoSQL filters taken directly from request objects?
26. Can object spreads/merges overwrite tenant scope?
27. Are NoSQL aggregation pipeline stages allowlisted?
28. Does search `query_string` have grammar/cost controls?
29. Are LDAP filter and DN escaping matched to their contexts?
30. Do XPath/XQuery use variable binding or raw expressions?
31. Are GraphQL variables rebound at SQL resolvers?
32. Can GraphQL selection fields influence unauthorized projections?
33. Are DB-stored saved reports/filters treated as untrusted at consumers?
34. What are the edit permissions on config/feature-flag query templates?
35. Do LLM-generated queries have allowed datasets/AST/permissions/costs?
36. Do queries enforce complete tenant/row/field authorization?
37. Do queries have index/result/row/time budgets?
38. Are DB errors prevented from leaking in public responses?
39. Do logs avoid containing SQL parameters/secrets?
40. Are there positive tests with valid apostrophes/Unicode?
41. Are there negative tests for unknown sort/operator/table names?
42. Do unit tests verify query text separately from bound params?
43. Are there DB integration tests matching the exact driver version?
44. Are there resource/tenant isolation tests using two principals?
45. Are there tests for second-order flows across DB/queue/worker?
46. Do false positives have documented safe justifications?
47. Are code paths with unseen implementations recorded as review gaps?
48. Do PR comments specify source→sink, impact, and remediation?
49. Have fixes been checked to ensure no raw fallback paths were introduced?
50. Are there regression tests when upgrading ORM/drivers or changing DSLs?

**Do not use this checklist mechanically.** Answering “uses parameterized query” is insufficient if `ORDER BY` is still raw, tenant filters can be overridden, or search expressions pass to a different parser.

## 41. Self-assessment questions

1. Does “dynamic query” always mean injection?
2. Why search for **execution sinks** instead of just grepping `SELECT`?
3. How do source-first and sink-first reviews differ?
4. Why can a value sitting in a database still be untrusted?
5. How do query structure and bound values differ mechanically?
6. Why does SQL containing `?` not guarantee the entire query is safe?
7. How must a user-supplied `ORDER BY` be constrained?
8. Does identifier quoting replace a business allowlist?
9. Why can `PreparedStatement` still contain raw SQL fragments?
10. How does Python `psycopg`'s `%s` placeholder differ from Python percent-formatting?
11. Does SQLAlchemy `text()` automatically sanitize a concatenated string?
12. When is the SQLAlchemy Core query builder preferable to raw text?
13. Can HQL/JPQL injection occur in an ORM?
14. How do Node `pg` `text`/`values` separate data and syntax?
15. Where do plain JavaScript template literals and tagged SQL templates differ?
16. Why do Prisma unsafe/raw APIs need special review?
17. How do EF Core `FromSqlRaw` and `FromSqlInterpolated` differ?
18. Is a `fmt.Sprintf` in Go a finding or merely a candidate?
19. Can a SQL stored procedure suffer injection even if the outer API binds parameters?
20. Are `LIKE` wildcards SQL injection when parameterized?
21. How should `IN` lists and max counts be protected?
22. Can a JSON object passed as a MongoDB filter act as query syntax?
23. Why can raw object spreads break tenant scoping?
24. What separate grammar concerns does Elasticsearch `query_string` require checking?
25. Can LDAP filter escaping be used for distinguished names?
26. Does XML escaping solve XPath literal injection?
27. Do GraphQL variables protect SQL inside resolvers?
28. Should an LLM-generated SQL query be trusted just because the model was told “SELECT only”?
29. Why can an AST with only `SELECT` still expose unauthorized data?
30. How can second-order injection arise in a worker?
31. What bug does a prepared query lacking a tenant filter have?
32. Why does query cost still need limits when already parameterized?
33. Why can grep results produce false positives?
34. What evidence is needed to close a finding as “safe under stated assumptions”?
35. How is testing query text and parameter arrays stronger than testing only HTTP 500?
36. What does testing data containing an apostrophe tell us?
37. What does testing an unknown sort tell us?
38. What information should a good PR review comment contain?
39. When should you record “needs investigation” instead of “critical”?
40. What single-sentence rule helps avoid confusing data with query syntax?

## 42. Summary

**Find dynamic query** is the skill of moving from **query execution sites** to **data sources controlling structure and values**, and determining whether an untrusted value can become parser syntax, an operator, or a query capability outside policy. Combine **text search, IDE/call graphs, AST/taint analysis, and manual dataflow reasoning** to find the true code paths without getting drowned in noise from legitimate dynamic queries.

For SQL/ORM/HQL/JPQL, prefer **fixed query structures with bind parameters**. For column/table names, sort directions, projections, joins, and operators that cannot be bound like ordinary values, use **trusted business allowlists, typed builders, and dialect-aware identifier APIs**. For NoSQL/search engines, do not forward raw JSON filters/DSL/query-string expressions; for LDAP/XPath/XQuery, use parser-appropriate binding or escaping; for GraphQL, keep variables out of GraphQL source and continue protecting SQL/NoSQL inside resolvers. Stored data, saved filters, queue messages, and LLM-generated queries still require trust-boundary review when consumed.

A query with proper SQL binding can still disclose another tenant's documents or cause availability issues; therefore **authorization, least privilege, error masking, result/time limits, and output encoding** must be verified independently. The strongest tests do not merely ask “did it return an error?”, but assert **untrusted values stay in the parameter collection, query grammar changes only through trusted choices**, and callers cannot bypass permissions or trigger unintended side effects.

**Core code review question:** “At this query execution sink, who can alter **the executed syntax**, who can only supply **bound data**, and have we proven that with code paths, actual privileges, and regression tests?”
