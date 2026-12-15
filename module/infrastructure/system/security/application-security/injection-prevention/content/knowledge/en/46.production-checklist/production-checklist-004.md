# Queries Parameterized: Production Checklist Ensuring Data Never Becomes Query Syntax

An application can pass unit tests, run stably in staging, and still harbor an **injection** vulnerability if even a single query path concatenates untrusted data directly into a command string. The primary defense for **data values in SQL** is **parameterization**: keeping the trusted query structure invariant while passing values through the driver/library binding mechanism so they are processed strictly as **data**, never as tokens forming SQL syntax.

However, confirming **“queries parameterized”** on a production checklist does not merely mean finding question marks or parameter symbols in source code. To mark it complete, teams must verify that **every relevant query path** uses a safe mechanism, no dynamic SQL is concatenated on rarely used branches, no raw ORM fragments exist, external data never enters table/column/operator names, tenant authorization is never skipped, and appropriate testing/monitoring evidence backs it up.

This lesson belongs to the **Production Checklist** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, focusing on injection flaws where untrusted data is interpreted as commands, queries, or executable syntax. The module scope includes SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; accordingly, this lesson clarifies **where parameterization actually applies, where other mechanisms must be used**, and how to verify each context before production deployment.

> **Completion criteria:** One valid prepared statement example is not enough; you need **callsite coverage**, **real runtime binding**, **structural allowlists** for non-bindable elements, **authorization/business constraints**, **query-structure and side-effect test oracles**, and review evidence matching the deployed driver/runtime version.

All system, resource, and account names in this lesson are synthetic. Testing examples should run only in authorized, controlled environments with synthetic data or an approved test harness; never send payloads to third-party systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain accurately **bind parameters**, **prepared statements**, **server-side prepare**, **client-side parameterization**, and each concept's limits.
- Identify why string concatenation, format strings, template literals, and manual input escaping cause injection when used to construct query grammar.
- Distinguish SQL components that are **bindable data values** from **identifiers/keywords/operators** requiring trusted grammar.
- Audit parameterization across Node.js, Python, Java, .NET, Go, and ORMs/query builders.
- Inspect native/raw SQL, HQL/JPQL, stored procedures, report builders, and dynamic filters/sorts/pagination.
- Recognize NoSQL operator injection and explain why using a JSON serializer alone does not equal allowlisted binding.
- Understand **variable binding** in XPath and **context-appropriate escaping** in LDAP without conflating all injections with SQL parameterization.
- Validate non-browser input sources: REST, GraphQL, WebSockets, queues, CLI, partner integrations, and LLM tool arguments.
- Establish production evidence for query inventories, code reviews, dependency versions, and safe API wrappers.
- Design positive/negative/mutation/property-based tests verifying data does not alter query structure.
- Handle NULLs, numeric types, Unicode, collations, wildcards, arrays, IN clauses, list expansion, and dynamic identifiers.
- Detect false confidence when an ORM stops SQL injection while business logic still breaks authorization/tenant scope.
- Plan rollouts/rollbacks, telemetry, and incident response when unsafe query paths are discovered.
- Apply checklists, test matrices, and release sign-off criteria clearly without marking “PASS” when evidence is lacking.

## 2. Exact Definition: What Does Parameterization Do?

### 2.1. Principle of Separating Query Structure from Data

In a safe SQL query, the application provides a **query structure** controlled by trusted code or builders, while data from requests, database records, partners, configs, or tool results enters **parameters** transmitted via the library's binding API.

~~~text
Unsafe:
  SQL source = trusted SQL fragments + untrusted value text

Safer:
  SQL template = trusted SQL structure + typed placeholders
  Bind values  = untrusted inputs supplied separately
  Execution    = driver/database treats bound values as data
~~~

Illustration using Python DB-API for SQLite:

~~~python
# DO NOT: concatenate caller-supplied value into SQL source.
sql = "SELECT order_id FROM orders WHERE customer_name = '" + name + "'"
rows = connection.execute(sql).fetchall()
~~~

~~~python
# DO: placeholder represents a data value; value is bound separately.
rows = connection.execute(
    "SELECT order_id FROM orders WHERE customer_name = ?",
    (name,),
).fetchall()
~~~

In the second example, data containing quotes or SQL-significant symbols is still handled as **a single value**. The driver handles passing the value via its protocol/API; application code never wraps user strings in quotes or prepends backslashes manually.

### 2.2. “Prepared Statement” and “Parameterized Query” Are Not Fully Synonymous

Several implementations exist:

- **Server-side prepared statement:** the database parses/fixes the statement structure on the server, then executes it with bound values.
- **Driver-side parameterized execution:** the driver accepts a SQL template and values via separate API arguments and uses a trusted protocol or driver-managed escaping contract.
- **ORM-bound expressions:** the ORM translates typed expressions into SQL with bound values.
- **Client-side prepared emulation:** some drivers interpolate parameters through library-managed mechanisms; safety guarantees depend on the exact driver/version/configuration.

What production must prove is that **user-controlled values cannot become SQL structure**, rather than relying on a method named “prepare” in code. If a driver emulates prepares, verify its documentation and test against the exact version, charset, SQL mode, and security configuration.

### 2.3. Parameterization Is Not Input Validation

**Schema validation** checks whether data matches type/range/format/business contracts. **Parameterization** prevents a data value from being interpreted as SQL grammar. Both are required.

For example, an email containing an apostrophe is valid input in many use cases; a validation rule banning all quotes breaks functionality while still failing to protect all query shapes. Bound parameters preserve data semantics and stop data-to-code confusion.

### 2.4. Parameterization Is Not Authorization

The following query may be safe from SQL injection yet violate authorization if `tenantId` comes directly from the request:

~~~python
rows = conn.execute(
    "SELECT order_id FROM orders WHERE tenant_id = ?",
    (request_json["tenantId"],),
).fetchall()
~~~

If the caller is unauthorized to select that tenant, the application still leaks another tenant's data. Derive tenant scope from the authenticated principal or verify membership/resource authorization before querying. **Query binding protects syntax; authorization protects access to data.**

### 2.5. Parameterization Does Not Guarantee Cheap Queries

A parameterized query can still scan millions of rows, exhaust DB connection pools, or run slow queries via broad wildcards. Result limits, pagination, timeouts, resource quotas, index strategies, and query-cost reviews are still needed. **SQL injection prevention does not equal denial-of-service prevention.**

## 3. Boundaries and Source-to-Sink Paths to Audit

### 3.1. “Untrusted” Data Comes From Many Sources

- HTTP JSON/form/query/path/headers/cookies.
- GraphQL variables and mutations.
- WebSocket/gRPC request messages.
- Multipart metadata and filenames.
- Partner webhook/API payloads.
- Queue events, cron jobs, batch imports, CSVs.
- Reused user-generated database records.
- Cached results, logs, and retrieved documents.
- Search indexes and analytics/report exports.
- LLM model-proposed tool arguments and tool outputs.
- Internal service calls lacking provenance or compromised.
- Admin interfaces and import/migration scripts.

Common rule: **never assume data is safe for SQL just because it passed a client validator, `JSON.parse`, or an internal API**.

### 3.2. Query Sinks Go Beyond Direct Endpoints

Frequently missed locations:

- Repository helpers building `WHERE` clauses.
- ORM “raw query” escape hatches.
- HQL/JPQL fragments.
- Dynamic `ORDER BY`.
- Pagination/sort/query field interpolation.
- Stored procedures containing dynamic SQL.
- SQL scripts generated by reports/dashboards.
- Batch ETL and data warehouse queries.
- Audit/search filters.
- DBA/admin interfaces.
- Background worker queries.
- Multi-tenant schema/table selectors.
- Import/export cleanup jobs.
- Query templates stored in the database.
- Metadata-driven SQL generation.
- Legacy routes still invoking older methods.

### 3.3. Safe Boundary Diagram

~~~mermaid
flowchart LR
    A["HTTP / GraphQL / WebSocket / Queue / AI tool"] --> B["Parser + runtime schema"]
    B --> C["Authenticated actor + resource authorization"]
    C --> D["Business policy + trusted query shape"]
    D --> E["Bind data values via driver/ORM"]
    E --> F["DB principal with least privilege"]
    F --> G["Bounded results + safe output"]
    H["Unknown identifier / operator"] --> I["Reject or map via allowlist"]
    I --> D
    J["Audit + tests + versioned evidence"] -.-> D
    J -.-> E
~~~

Depending on the system, authentication and parsing may be ordered differently; always cap bytes and complexity before heavy parsing. **Every action with side effects must pass authorization and safe query construction before execution.**

### 3.4. Why “Validated on the Client” Does Not Prove Server-Side Binding

A browser may restrict status selection to three dropdown values, yet another API client can submit arbitrary payloads. Even if clients only ever send valid values, the server **must not interpolate status into SQL source**, because other consumers may call the same repository and rules evolve over time.

### 3.5. Criteria Table for Inspecting a Query Path

| Question | PASS Indicator | FAIL Indicator |
| --- | --- | --- |
| Who controls query shape? | Trusted server code/query builder | Request body, stored user text, or model-proposed raw SQL |
| Where do values go? | Bound parameters | String concat/format/template interpolation |
| How are identifiers chosen? | Server allowlist/known mapping | Arbitrary column/table/schema from input |
| Type/null/list handling? | Contract-compliant driver API | Manual quoting or hand-built comma lists |
| Where is tenant scope? | Trusted auth context + authz | Hidden field or unchecked user-supplied tenant ID |
| Query cost? | Limits, timeouts, pagination | Unlimited reads/scans |
| Raw SQL paths? | Reviewed, linted, tested | Untracked escape hatches |
| Do logs leak secrets? | Query IDs + redacted values | Raw SQL with credentials/PII |
| Do tests have structural oracles? | Query shape constant, bound values separate | Asserting only HTTP 200 |
| Deployed runtime? | Version/config verified | Relying on docs from a different version |

## 4. Distinguishing SQL Values, Identifiers, and Non-Bindable Structures

### 4.1. Values Are the Primary Target of Binding

Customer IDs, emails, order statuses, quantities, date ranges, search terms, numeric amounts, authorized tenant IDs, booleans, binary UUIDs, and list elements can usually be bound per driver/dialect.

A value can contain quotes, semicolons, Unicode, or strings resembling SQL keywords; binding must treat the entire value strictly as **data**.

### 4.2. Placeholders Do Not Replace Column Names or SQL Keywords

~~~sql
-- Using a parameter placeholder as an identifier usually does not
-- select the column the caller expects; it acts as a value expression.
SELECT order_id, total_amount
FROM orders
ORDER BY ?;
~~~

Similarly, placeholders cannot replace raw table names, SQL operators, or ASC/DESC in standard SQL grammar. Never “fix” this by concatenating raw column names from the request.

### 4.3. Allowlists for Structure

~~~javascript
const SORT_COLUMNS = Object.freeze({
  created: "created_at",
  amount: "total_amount",
  status: "status"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function approvedSort(field, direction) {
  if (
    typeof field !== "string" ||
    typeof direction !== "string" ||
    !Object.hasOwn(SORT_COLUMNS, field) ||
    !Object.hasOwn(SORT_DIRECTIONS, direction)
  ) {
    throw new Error("INVALID_SORT");
  }
  return {
    column: SORT_COLUMNS[field],
    direction: SORT_DIRECTIONS[direction]
  };
}
~~~

Both outputs originate from **server-owned constants**. When inserting into query structure, use only the result of this mapping or a query builder supporting typed expressions; never use the raw value alongside it.

### 4.4. Schema-Per-Tenant Must Not Be Client-Dictated

If each tenant has a dedicated schema, map the authenticated tenant to an authorized server-owned schema identifier using dialect-appropriate identifier APIs. Never let clients supply raw database schema/table strings.

### 4.5. Never Use “Escape All Strings” as a General Defense

Manual quoting easily breaks across charsets, SQL modes, driver versions, Unicode, backslash semantics, or collations. Value parameterization and reviewed identifier allowlists/quoting APIs are two distinct mechanisms.

### 4.6. Production Conditions for Dynamic Fragments

A structural fragment is acceptable only when:
- Grammar and all possible outputs are controlled by code/reviewers.
- Callers choose only **enums/keys**, never supplying raw SQL source.
- Runtime mapping rejects unexpected values.
- There is no “use raw if unknown” fallback.
- Unit tests cover all keys and unknown cases.
- Query cost and authorization remain protected.
- Query-builder output is the sole source placed into SQL structure.

## 5. Production Checklist: Exhaustively Inventorying Query Callsites

### 5.1. Start from Inventory, Not Payload Regexes

Catalog every query path capable of receiving external data and its corresponding sinks. Searching only for `SELECT` in controllers is insufficient because ORMs, stored procedures, and raw helpers often live deeper.

| ID | Entry Point | Data Source | Query API | Query Structure | Owner |
| --- | --- | --- | --- | --- | --- |
| Q-001 | `GET /orders` | Query `status` | SQL repository | Fixed SELECT + bound status | Orders team |
| Q-002 | `POST /reports` | Body filters | Report builder | Typed DSL → bound predicates | Analytics |
| Q-003 | Invoice worker | Queue event | ORM native query | Fixed UPDATE + bound IDs | Billing |
| Q-004 | Admin search | Search text/sort | Query builder | Bound text + allowlisted sort | Platform |
| Q-005 | Auth lookup | Account identifier | ORM criteria | Trusted expression tree | Identity |
| Q-006 | Stored procedure | User arguments | Procedure API | Bound inputs; dynamic SQL reviewed | DBA |
| Q-007 | RAG lookup tool | Model arguments | Server repository | Schema + authz + query builder | AI platform |

Never record raw credentials or PII in the inventory.

### 5.2. API Groups Requiring Review

- Low-level SQL execution APIs.
- ORM native/raw SQL methods.
- Query builder escape hatches.
- Dynamic `WHERE`/`ORDER`/`GROUP`/`LIMIT` fragments.
- Stored procedure invocations and procedure internals.
- SQL function/trigger dynamic execution.
- Connection/session-level SQL settings.
- Analytics/data-warehouse query composition.
- Schema/table name selection.
- Migrations/manual operations receiving data input.
- Query templates defined by config/database.
- Search DSL-to-SQL translators.
- Bulk inserts/updates and dynamic column sets.

### 5.3. Evidence Supporting Credible Review

- Query path/owner inventory linked to commit or release ID.
- Source code reviewed with safe query APIs.
- Tests confirming bound parameters and SQL shape.
- Documentation of runtime driver/ORM/DB versions and configurations.
- Evidence of structural allowlists for identifiers.
- Authorization and tenant-scope tests.
- Least-privilege database roles/permissions.
- Redacted query logs/monitoring.
- CI rules or code review gates preventing recurrence of raw concatenation.
- Release sign-off and exceptions with owner/deadline.

### 5.4. Insufficient Claims

- “Frontend filters weird characters.”
- “Tried one payload and saw no errors.”
- “ORMs inherently prevent SQLi.”
- “There are question marks in one query.”
- “Backend blocks quotes.”
- “Uses stored procedures so it is automatically safe.”
- “API is only on the internal network.”
- “WAF is turned on.”
- “Scanner found nothing.”
- “All queries go through one repository” when that repository has a raw escape hatch.
- “Tests show no injection” without exercising the real query path.
- “Fix merged” while production still runs old workers.

### 5.5. Closing Scope by Status

~~~text
Query inventory version: release-example-2026-11
Total query paths in scope: 38
Reviewed with bind/structural evidence: 36
Exceptions pending: 2
Production gate: FAIL / BLOCKED UNTIL REVIEWED
Exception owners: analytics / legacy-exports
Stored procedure review: in progress
~~~

Numbers are illustrative only. Never mark PASS while critical query paths lack evidence or approved exceptions with compensating controls and clear deadlines.

## 6. Node.js/TypeScript: Parameterization with PostgreSQL and Query Builders

### 6.1. Anti-Pattern: Interpolating Into SQL Source

~~~javascript
// DO NOT: client-provided status becomes SQL source.
async function unsafeFindOrders(client, status) {
  const sql = "SELECT order_id FROM orders WHERE status = '" +
    status + "'";
  return client.query(sql);
}
~~~

If `status` is used directly as above, frontend enum restrictions do not protect other callers.

### 6.2. Binding Parameters with node-postgres

~~~javascript
async function findOrders(client, actor, rawStatus) {
  const allowedStatus = new Set(["open", "paid", "cancelled"]);
  if (
    typeof rawStatus !== "string" ||
    !allowedStatus.has(rawStatus)
  ) {
    throw new Error("INVALID_STATUS");
  }

  // actor.tenantId must come from authenticated context.
  const result = await client.query(
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY created_at DESC LIMIT 50",
    [actor.tenantId, rawStatus]
  );

  return result.rows;
}
~~~

**Verification point:** `client.query(text, values)` binds values via the driver rather than concatenating them into SQL source. In production, verify driver version and type conversions, SSL/network policies, statement timeouts, and least-privilege DB roles.

### 6.3. Dynamic `ORDER BY` Must Be Trusted Structure

~~~javascript
const sortColumns = Object.freeze({
  newest: "created_at",
  amount: "total_amount"
});

function sortSQL(rawSort) {
  if (
    typeof rawSort !== "string" ||
    !Object.hasOwn(sortColumns, rawSort)
  ) {
    throw new Error("INVALID_SORT");
  }
  return sortColumns[rawSort];
}

async function findSorted(client, actor, rawSort) {
  const sortCol = sortSQL(rawSort);
  const sql =
    "SELECT order_id, total_amount FROM orders " +
    "WHERE tenant_id = $1 ORDER BY " + sortCol + " DESC LIMIT 50";
  return client.query(sql, [actor.tenantId]);
}
~~~

This is one of the few cases where code constructs a **trusted structural fragment**; safety stems from finite allowlisted outputs, not general string concatenation.

### 6.4. SQL Tagged Templates May or May Not Be Safe

Some query builders use tagged templates to convert interpolated **values** into binds. Yet an ordinary JavaScript template literal simply builds a string and can be unsafe. Distinguish:
- Tagged APIs with parameter-binding contracts.
- Raw interpolation producing a query string.
- Library “raw SQL” escape hatches.
- Identifier placeholders vs. value placeholders.
- Driver/client configuration.

Do not review just syntax resembling interpolation; review **API semantics** and version-specific tests.

### 6.5. Prisma/ORM APIs

Typed ORM query APIs generally bind values. Illustration:

~~~typescript
const orders = await prisma.order.findMany({
  where: {
    tenantId: actor.tenantId,
    status: validatedStatus
  },
  orderBy: { createdAt: "desc" },
  take: 50
});
~~~

This **does not prove authorization** if `actor.tenantId` is unverified. Raw/unsafe query APIs (especially raw strings/interpolated SQL) must be reviewed separately, even when the ORM normally binds parameters.

### 6.6. Query Logging and Redaction

Never log full bind values containing emails, tokens, or PII into logs/metrics. Logging may include query IDs, shape fingerprints, parameter types/counts, duration, row counts, and verified request correlation IDs; store sensitive values only in permissioned evidence stores when genuinely needed.

### 6.7. Bulk Inserts and Dynamic Columns

For bulk inserts:
- Query builder generates placeholders matching row/column counts.
- Columns come from a server allowlist.
- Every row value remains bound.
- Max batch size, query byte limits, and transaction policy.
- Never assemble raw `VALUES` text from CSVs.
- Avoid unchecked ORM bulk raw escape hatches.
- Verify tenant scope/ownership per row per use case.

## 7. Python: DB-API, psycopg, and Query Identifiers

### 7.1. DB-API Parameter Styles Vary

Python drivers use different placeholder syntaxes: SQLite uses question marks, psycopg uses **`%s`** or named placeholders per driver, while other DB-APIs use **`:name`**, **`%(name)s`**, **`$1`**, etc.

Never replace string placeholders with Python string formatting; **follow the driver's exact contract**. In psycopg, `%s` acts as a placeholder even for integers because the driver handles type adaptation.

### 7.2. Psycopg 3: Bound Values

~~~python
def list_orders(conn, actor, status: str):
    allowed = {"open", "paid", "cancelled"}
    if status not in allowed:
        raise ValueError("INVALID_STATUS")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT order_id, status
              FROM orders
             WHERE tenant_id = %s
               AND status = %s
             ORDER BY created_at DESC
             LIMIT 50
            """,
            (actor.tenant_id, status),
        )
        return cur.fetchall()
~~~

Three invariants:
1. Fixed SQL template.
2. Trusted `tenant_id` from authenticated actor.
3. `status` bound separately via params tuple.

### 7.3. Wrong: Python String Formatting

~~~python
# DO NOT:
sql_text = (
    "SELECT * FROM orders WHERE status = '%s'" % status
)
# Or:
sql_text = "SELECT * FROM orders WHERE status = '{}'".format(status)
~~~

Even though `%s` appears in the code, in that bad example it performs **Python string interpolation**, not database parameterization.

### 7.4. Table/Column Names with `psycopg.sql.Identifier`

~~~python
from psycopg import sql

ALLOWED_ORDER_COLUMNS = {
    "created": "created_at",
    "amount": "total_amount",
}

def ordered_rows(conn, tenant_id, raw_sort):
    if raw_sort not in ALLOWED_ORDER_COLUMNS:
        raise ValueError("INVALID_SORT")

    trusted_column = ALLOWED_ORDER_COLUMNS[raw_sort]
    query = sql.SQL(
        "SELECT order_id, total_amount FROM orders "
        "WHERE tenant_id = %s ORDER BY {} DESC LIMIT 50"
    ).format(sql.Identifier(trusted_column))

    with conn.cursor() as cur:
        cur.execute(query, (tenant_id,))
        return cur.fetchall()
~~~

**`sql.Identifier`** quotes identifiers per driver rules; **it does not replace authorization** for table/column selection. Identifiers come from an allowlist, never unvalidated raw user strings.

### 7.5. SQLite with Question Marks

~~~python
def find_customer(conn, validated_email):
    return conn.execute(
        "SELECT customer_id FROM customers WHERE email = ?",
        (validated_email,),
    ).fetchone()
~~~

A single-element tuple requires a trailing comma, like **`(validated_email,)`**. Never manually quote or email-escape before binding, as it corrupts data.

### 7.6. Common Confusion About `%` in `LIKE`

In SQL `LIKE`, `%` is a wildcard at the **pattern matching** layer, not SQL syntax injection once bound. If the UI intends literal substring search, the app must escape wildcards per dialect and choose a consistent escape character.

~~~python
def escape_like_literal(value: str) -> str:
    # Example for databases supporting ESCAPE '\'.
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )

pattern = "%" + escape_like_literal(search_term) + "%"
cur.execute(
    "SELECT product_id FROM products "
    "WHERE title LIKE %s ESCAPE '\\' LIMIT 50",
    (pattern,)
)
~~~

This example depends on SQL dialect, string-literal mode, and driver adaptation. Test against the real database; **binding protects SQL grammar**, while escaping `LIKE` protects wildcard search semantics. PostgreSQL offers other suitable APIs as well.

### 7.7. Nulls, Dates, and Binary Types

- Compare NULL using **`IS NULL`**, not `= NULL`.
- Use trusted SQL expression branches for optional fields.
- Pass date/time using typed values and an explicit timezone policy.
- Pass binary data/UUIDs via proper driver adapters.
- Never stringify JSON objects and splice them directly into SQL source.
- Never approximate money with floating-point when the domain needs exact decimals.

## 8. Java/JDBC, HQL/JPQL, and Spring Data

### 8.1. JDBC `PreparedStatement`

~~~java
String sql =
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = ? AND status = ? " +
    "ORDER BY created_at DESC";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, authenticatedTenantId);
    ps.setString(2, validatedStatus);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Use results per response schema and authorization.
        }
    }
}
~~~

**Never** call `Statement.executeQuery` with SQL strings concatenating raw values. Type-specific setters help the driver transmit exact types.

### 8.2. Wrong: Prepared Statement Already Interpolated

~~~java
// DO NOT:
String sql =
    "SELECT * FROM users WHERE email = '" + email + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
~~~

Creating a `PreparedStatement` from **query source already concatenated with user data** does not convert data back into parameters. Calling an API named “prepare” does not automatically protect you.

### 8.3. JPQL/HQL Named Parameters

~~~java
TypedQuery<Order> query = entityManager.createQuery(
    "SELECT o FROM Order o " +
    "WHERE o.tenantId = :tenantId AND o.status = :status",
    Order.class
);
query.setParameter("tenantId", actor.getTenantId());
query.setParameter("status", status);
List<Order> rows = query.setMaxResults(50).getResultList();
~~~

HQL/JPQL is a **query language**; concatenating strings into HQL expressions also carries injection risk. Named parameters bind values, not identifiers/keywords.

### 8.4. Spring Data and `nativeQuery`

Repositories using method names, derived queries, or criteria normally bind values via the framework. However:
- **`@Query(nativeQuery=true)`** must be reviewed.
- Dynamic fragments/SpEL expressions require review of source/grammar.
- Raw JDBC/`JdbcTemplate` string concatenation remains dangerous.
- Custom repository implementations can bypass typed builders.
- Dynamic sorting must use a property allowlist or framework typed DSL.
- `Pageable` size/sort need bounds and authorization.

### 8.5. `JdbcTemplate`

~~~java
String sql = "SELECT order_id FROM orders " +
             "WHERE tenant_id = ? AND status = ?";
List<Long> ids = jdbcTemplate.queryForList(
    sql, Long.class, trustedTenantId, validatedStatus
);
~~~

Verify actual API overloads, parameter ordering, and driver behavior; never assume every overload interprets SQL arguments identically.

### 8.6. SQL NULL in JDBC

For nullable params, use **`setNull(index, JDBCType code)`** or driver-appropriate typed setters. When business logic means “find rows with no status”, code must build a trusted **`IS NULL`** SQL branch rather than binding null into `status = ?` expecting NULL rows.

### 8.7. Multi-Tenant Authorization

A repository returning data to user A must use tenant scope from a trusted security context and enforce permission checks. SQL binding does not add tenant predicates automatically. Database RLS can supplement when session variables/roles are safely set per authenticated actor.

## 9. .NET ADO.NET and Go `database/sql`

### 9.1. ADO.NET Typed `SqlParameter`

~~~csharp
using Microsoft.Data.SqlClient;
using System.Data;

using var cmd = new SqlCommand(
    "SELECT OrderId FROM Orders " +
    "WHERE TenantId = @TenantId AND Status = @Status",
    connection
);

cmd.Parameters.Add(
    new SqlParameter("@TenantId", SqlDbType.NVarChar, 64) {
        Value = authenticatedTenantId
    }
);
cmd.Parameters.Add(
    new SqlParameter("@Status", SqlDbType.NVarChar, 24) {
        Value = validatedStatus
    }
);

using var reader = await cmd.ExecuteReaderAsync();
~~~

**Review point:** Use only runtime values in `SqlParameter`. Table/column names or `ORDER BY` cannot be chosen via value parameters. Type/size precision should match the DB schema; casual use of `AddWithValue` can cause type inference, conversion, index, or performance problems even though it does not equal SQL injection.

### 9.2. Wrong: Dynamic C# String Interpolation

~~~csharp
// DO NOT:
var query = "SELECT * FROM Orders WHERE Status = '" +
            request.Status + "'";
using var cmd = new SqlCommand(query, connection);
~~~

Even if passed to a helper accepting a SQL string, concatenating raw values beforehand preserves the anti-pattern.

### 9.3. Dapper and Micro-ORMs

A micro-ORM supporting parameter binding:

~~~csharp
var rows = await connection.QueryAsync<OrderDto>(
    "SELECT OrderId, Status FROM Orders " +
    "WHERE TenantId = @TenantId AND Status = @Status",
    new { TenantId = actor.TenantId, Status = validatedStatus }
);
~~~

Still verify connections/providers, identifier allowlists, authorization, and query cost. APIs accepting raw SQL do not guarantee every caller writes safe queries.

### 9.4. Go `database/sql`

~~~go
func ListOrders(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    status string,
) (*sql.Rows, error) {
    query := "SELECT order_id, status FROM orders " +
        "WHERE tenant_id = $1 AND status = $2 LIMIT 50"

    return db.QueryContext(ctx, query, tenantID, status)
}
~~~

This example uses PostgreSQL **`$1`/`$2`** placeholders; MySQL drivers normally use **`?`**. Never insert values via `fmt.Sprintf` to build SQL source. In complete code, apply **`QueryContext`** timeouts/deadlines, close rows, check errors, and enforce resource quotas.

### 9.5. Wrong: `fmt.Sprintf` with Raw Values

~~~go
// DO NOT:
query := fmt.Sprintf(
    "SELECT * FROM orders WHERE status = '%s'",
    userStatus,
)
rows, err := db.QueryContext(ctx, query)
~~~

A SQL string constructed via interpolation is not parameterized merely because it passes through `database/sql`.

### 9.6. Cross-Language Commonalities

Regardless of Node, Python, Java, .NET, or Go:
- SQL grammar comes from trusted code/allowlists.
- Data values travel separately via bind APIs.
- Server authenticates/authorizes resources.
- Query time/result limits exist.
- Parameter logging leaks no secrets.
- Tests verify query structure and side effects.
- Review the deployed driver/runtime version rather than relying on generic “prepared-looking” syntax.

## 10. ORMs, Query Builders, and “Raw Escape Hatches”

### 10.1. ORMs Reduce Risk Without Replacing Review Responsibility

An ORM can generate parameterized SQL when code uses typed filter objects or criteria APIs properly. Yet ORMs typically still expose:
- Raw SQL/native queries.
- Raw table/column expressions.
- SQL literal/fragment helpers.
- String-based HQL/JPQL.
- Dynamic order/group expressions.
- Manual query concatenation prior to calling the ORM.
- Query templates loaded from DB/config.

A service with **90% ORM-safe queries** remains vulnerable if one report export builds raw SQL from filter inputs.

### 10.2. ORM Structure Should Rely on Validated DTOs

~~~typescript
interface OrderFilter {
  status?: "open" | "paid" | "cancelled";
  minAmount?: number;
}

async function findOrders(
  db: OrmClient,
  actor: AuthenticatedActor,
  filter: OrderFilter
) {
  return db.order.findMany({
    where: {
      tenantId: actor.tenantId,
      ...(filter.status !== undefined
        ? { status: filter.status }
        : {}),
      ...(filter.minAmount !== undefined
        ? { totalAmount: { gte: filter.minAmount } }
        : {})
    },
    orderBy: { createdAt: "desc" },
    take: 50
  });
}
~~~

This is an architectural sketch: `OrmClient`/`AuthenticatedActor` are hypothetical interfaces, and runtime schemas must guarantee real data matches `OrderFilter` and `actor` comes from an authentication context. TypeScript types **do not validate raw JSON**.

### 10.3. Query Builders Are Not Automatic “Injection Removers”

Safe DSL query construction requires:
- Bound values.
- Identifiers quoted/allowlisted by the builder.
- Restricted raw fragments.
- Operators restricted to allowed grammar.
- Depth/node budgets on nested expressions.
- Enforced tenant predicates.
- Tested parameter counts/names and type conversions.

If a builder exposes **raw**, **literal**, **unsafe**, or **fragment** methods, code review must ask **where the fragment originates**. A wrapper named `safeQuery` does not make raw string interpolation safe.

### 10.4. Named Parameters Can Be Confused with Text Replacement

In ORMs:
- `setParameter("name", userValue)` normally binds values per contract.
- `replace(":name", userValue)` in JavaScript/Python is **string replacement**, not binding.
- Wrapping values in quotes before `setParameter` can corrupt data.
- SQL template literals assembled from user fragments prior to prepare remain dangerous.

### 10.5. ORM-Generated Dynamic Query Fragments

A query builder may include/omit conditions based on optional filters. This is not inherently unsafe if every branch has fixed code-owned structure.

~~~python
where_clauses = ["tenant_id = ?"]
params = [actor.tenant_id]

if status is not None:
    if status not in {"open", "paid", "cancelled"}:
        raise ValueError("INVALID_STATUS")
    where_clauses.append("status = ?")
    params.append(status)

sql = (
    "SELECT order_id FROM orders WHERE "
    + " AND ".join(where_clauses)
    + " ORDER BY created_at DESC LIMIT 50"
)
rows = conn.execute(sql, params).fetchall()
~~~

Here joining assembles only **trusted SQL fragments**, while data values travel separately in `params`. This differs fundamentally from concatenating **user data** into SQL source.

### 10.6. Spotting Copy-Paste “Raw SQL Rescue” Workarounds

When developers hit ORM bugs or performance limits, workarounds often appear:
- Adding a raw query in a hot path.
- Bypassing the ORM to run direct SQL.
- Injecting dynamic `LIMIT`/`OFFSET` strings.
- Calling DB-specific functions with raw arguments.
- Skipping parameter binding “for speed”.
- Pasting SQL from an admin console into code.

These moments demand thorough security review: the production query inventory must track **raw paths** and mandate unit/integration tests.

## 11. Stored Procedures, Functions, and Dynamic SQL Inside the Database

### 11.1. Calling a Procedure with Bound Arguments Is Insufficient

~~~java
try (CallableStatement cs =
        connection.prepareCall("{call FetchOrders(?, ?)}")) {
    cs.setString(1, authenticatedTenantId);
    cs.setString(2, validatedStatus);
    cs.execute();
}
~~~

The outer call is parameterized, yet the procedure internals may build SQL via dynamic concatenation. To mark production PASS, review the **procedure definition** and how dynamic SQL executes inside.

### 11.2. SQL Server Example with `sp_executesql`

~~~sql
-- Conceptual example: data values are passed into dynamic SQL separately.
DECLARE @stmt nvarchar(max) =
    N'SELECT OrderId FROM dbo.Orders ' +
    N'WHERE TenantId = @TenantId AND Status = @Status';

EXEC sp_executesql
    @stmt,
    N'@TenantId nvarchar(64), @Status nvarchar(24)',
    @TenantId = @TenantIdInput,
    @Status = @StatusInput;
~~~

In production, input variables must have valid types, `tenantId` provenance must be authorized, and the DB role must hold least privilege. If the procedure concatenates input into **`@stmt`** before `sp_executesql`, the concatenated part is no longer bound data.

### 11.3. PostgreSQL PL/pgSQL `EXECUTE ... USING`

~~~sql
-- Inside a PL/pgSQL function, abbreviated example:
EXECUTE
    'SELECT order_id FROM orders ' ||
    'WHERE tenant_id = $1 AND status = $2'
USING p_tenant_id, p_status;
~~~

This executes dynamic SQL inside a stored function, passing data via **`USING`**. If an identifier must be dynamic, use `format` with proper identifier quoting and an allowlist; never concatenate caller-supplied raw table/column names.

### 11.4. Stored Procedures Have Sinks Beyond SQL

Besides dynamic SQL, procedures may invoke external commands, HTTP, linked servers, or file operations depending on DB/extensions/permissions. Review those capabilities separately. Argument binding does not stop a procedure from treating a value as a **filename or command syntax**.

### 11.5. Triggers and Computed Dynamic SQL

A safe insert can fire a trigger that builds dynamic SQL from stored fields. This is **second-order injection**: input stored as data and later re-interpreted as grammar. Inventories must cover triggers, stored functions, ETL, and admin report jobs.

### 11.6. Database Privileges and Ownership Chaining

Parameterization does not reduce the DB role's privileges. A stored procedure running with elevated privileges magnifies flaws. Inspect execution context, ownership chaining, `SECURITY DEFINER`/`EXECUTE AS`, `search_path`/schema resolution, and per-tenant access where applicable. Enforce least privilege.

## 12. Special Binding Edge Cases

### 12.1. Dynamic `IN` Lists

Never write:

~~~python
# DO NOT:
sql = "SELECT * FROM orders WHERE order_id IN (" + csv_ids + ")"
~~~

If the driver/DB supports array binding or array operators, use them:

~~~python
# PostgreSQL/psycopg: bind an array parameter, e.g., ANY.
cur.execute(
    "SELECT order_id FROM orders "
    "WHERE tenant_id = %s AND order_id = ANY(%s)",
    (actor.tenant_id, validated_order_ids)
)
~~~

For databases lacking suitable array binding, builders can **generate placeholders for a bounded list length**, then bind each element:

~~~python
def select_orders(conn, tenant_id, ids):
    if not ids or len(ids) > 100:
        raise ValueError("INVALID_IDS")

    if any(type(item) is not int for item in ids):
        raise ValueError("INVALID_ID_TYPE")

    placeholders = ",".join("?" for _ in ids)
    sql = (
        "SELECT order_id FROM orders WHERE tenant_id = ? "
        "AND order_id IN (" + placeholders + ")"
    )
    return conn.execute(sql, [tenant_id, *ids]).fetchall()
~~~

In this SQLite example, placeholders are generated strictly from the **bounded element count**; IDs always pass as parameters. Never splice ID values into query text.

### 12.2. `LIMIT`/`OFFSET` and Pagination

Some drivers/DBs permit binding `LIMIT`/`OFFSET`, while dialects vary. If a numeric constant must be interpolated after validation, do so strictly from a **typed, bounded integer** or trusted enum and verify syntax per driver. Prefer builders/drivers supporting binds.

Even when bound, huge `OFFSET` values can be slow; consider keyset pagination and index strategies.

### 12.3. Date/Time, Timezone, and Locale

Date values must pass through typed adapters rather than locale-formatted SQL strings. Date queries can still return wrong intervals or tenant data without injection. Test UTC/local boundaries, DST, inclusive/exclusive conditions, and business policies.

### 12.4. `NULL` Semantics

**`column = NULL`** is not equivalent to **`column IS NULL`** in standard SQL. When callers filter for null, the server constructs a trusted `IS NULL` SQL branch or query-builder expression rather than assuming binding **`None`/`null`** to `=` matches NULL rows.

### 12.5. JSON/JSONB Columns

Bind JSON data via driver adapters or database typed parameters; never concatenate serialized JSON strings into SQL source. If queries dynamically select JSON paths/keys/operators, constrain path grammar and use appropriate APIs. JSON serialization is not SQL binding.

### 12.6. `LIKE` Wildcards

Inputs containing `%` or `_` can alter pattern-matching semantics even when bound. If business logic intends literal matching, escape `LIKE` wildcards per dialect and bind the pattern; if pattern search is intended, validate operator semantics and query cost.

### 12.7. Full-Text Search Languages

Many DBs/search engines have **dedicated search grammars** (full-text query syntax, regex, Lucene-like DSLs). SQL parameter binding does not stop a bound value from being parsed by the **full-text parser** as search grammar if the app uses such operators.

Distinguish:
- SQL grammar is protected from SQL injection.
- Search query grammar still has its own syntax/complexity.
- Does business logic intend to support operators?
- Are timeout/cost/regex limits and allowlists enforced?

### 12.8. Regex Queries

A bound regex can trigger regex DoS if engine backtracking and user patterns are unrestricted. Bound SQL does not protect regex semantics/cost; enforce safe regex policies, input limits, and timeouts when regex search is offered.

### 12.9. Unicode and Collation

Parameters handle Unicode safely regarding SQL grammar, yet comparison/collation can cause differences:
- Case folding.
- Accent handling.
- NFC/NFD equivalence.
- Unicode confusables.
- Identifier normalization.
- Unique constraints.

Authorization must use canonical server-owned identifiers rather than ambiguous text comparisons. Never strip non-ASCII globally under the guise of SQL injection defense.

### 12.10. Binary/UUID/Decimal Parameters

Never convert bytes into SQL hex literals via string concatenation. Use driver binary/UUID/decimal adapters. For money, type precision/scale must match the domain, avoiding floating-point imprecision. For UUIDs, define string vs. native type contracts.

### 12.11. SQL Identifier Quoting Is Not a Permission Check

A dialect-properly quoted identifier can still point to a table or resource the caller may not access. Enforce allowlists/metadata mappings and separate authorization.

### 12.12. Query Caching and Statement Reuse

Parameterized queries can be cached by drivers/DBs as a performance optimization. Never store tenant A's data under a cache key lacking tenant scope, and never cache authorization decisions indefinitely. Statement reuse does not create cross-tenant isolation.

## 13. NoSQL Injection: Do Not Equate JSON with Typed Query Binding

### 13.1. NoSQL Has Its Own Query Grammar

In document databases, a JSON object can represent **query operators**, not just data. If the backend forwards raw client filters to the database, input can alter query structure.

~~~javascript
// DO NOT: client chooses query operator tree.
const documents = await collection
  .find(req.body.filter)
  .toArray();
~~~

Successful `JSON.parse` proves only JSON syntax, not that the user is permitted to supply arbitrary filters/operators.

### 13.2. Server-Owned Filter Structure

~~~javascript
const ALLOWED_STATUSES = new Set(["open", "paid", "cancelled"]);

async function findOrders(collection, actor, rawStatus) {
  if (
    typeof rawStatus !== "string" ||
    !ALLOWED_STATUSES.has(rawStatus)
  ) {
    throw new Error("INVALID_STATUS");
  }

  return collection.find({
    tenantId: actor.tenantId,
    status: rawStatus
  })
  .limit(50)
  .toArray();
}
~~~

Here:
- `tenantId` is trusted from authenticated actor.
- `status` is a validated scalar.
- Clients cannot choose operators/field names.
- A limit is set, though index/cost/timeout/authorization checks remain necessary.

### 13.3. MongoDB Drivers Do Not Treat Every String as an Operator

Placing a string in a field value inside a server-controlled query object generally makes the driver treat it as a scalar rather than an operator. Yet if the client supplies **an object** whose keys belong to Mongo query grammar and the service passes it through, the flaw is **input structure**, not SQL string escaping.

### 13.4. Aggregation Pipelines

A reporting API might accept raw pipeline arrays containing stages with varying read/write capabilities. That is a **programmable query**, not a safe DTO. Design:
- Server builds pipelines from an approved DSL.
- Stage/operator allowlists.
- Type validation on stage arguments.
- Tenant predicate placed properly per policy.
- Disallow arbitrary write/output stages on public APIs.
- Cap depth/stages/results/CPU.
- Audit actor and query purpose.

### 13.5. Update Payloads and Mass Assignment

~~~javascript
// DO NOT: raw update document from client.
await collection.updateOne(
  { _id: id },
  req.body.update
);
~~~

An update document can carry operators and modify unauthorized fields. The server needs explicit mapping of approved update fields, enforced owner/tenant filters, and business state machines.

### 13.6. Search Engines and Elasticsearch-like DSLs

A search service may expose:
- Structured JSON DSLs.
- Text query strings with operators.
- Regex/wildcard queries.
- Scripted queries.
- Aggregations.

Use server-owned query structures and scalar inputs; never let users supply raw script/search DSLs without dedicated capabilities. Even when “parameterized SQL” passes, these search endpoints need separate query-grammar policies.

### 13.7. Production Checks Specific to NoSQL

- [ ] No pass-through of `req.body.filter`, raw updates, or aggregation pipelines.
- [ ] Search fields/operators come from allowlists.
- [ ] Typed DTOs distinguish scalars from objects.
- [ ] Tenant/resource filters come from authenticated context.
- [ ] Update fields prevent mass assignment.
- [ ] Query complexity and result caps enforced.
- [ ] Negative tests cover unexpected operator objects.
- [ ] Never expose raw driver errors or connection strings.
- [ ] Do not confuse JSON serialization with query authorization.

## 14. LDAP, XPath/XQuery, and Other Query Languages

### 14.1. LDAP Search Filters

LDAP filters have their own grammar, including special characters and group/condition syntax. An API taking a username and concatenating it into a filter risks LDAP injection.

~~~text
Do not:
  filterSource = "(uid=" + untrustedUsername + ")"

Safer direction:
  fixed filter structure
  + parser/library-compliant LDAP filter-value escaping
  + trusted base DN, scope, attributes
~~~

LDAP search-filter value escaping per **RFC 4515** differs from LDAP Distinguished Name escaping per **RFC 4514**. Never substitute HTML or SQL escaping.

### 14.2. LDAP Bind Accounts and Directory Scope

Even when filter values are escaped, the app still requires:
- Authenticated actor/permissions for directory lookups.
- Server-permitted base DN.
- Attribute allowlist.
- Search scope and result/page/time limits.
- Least-privilege LDAP bind principal.
- Never expose LDAP bind passwords in logs/errors.
- Never let clients supply arbitrary LDAP filter source.

### 14.3. XPath Variables

An XPath expression is injectable if user values are concatenated into expression source:

~~~python
# DO NOT:
expression = "//user[name='" + user_name + "']"
~~~

With libraries supporting variable binding, keep values separate from the expression:

~~~python
# Example using lxml XPath variable binding:
matches = xml_document.xpath(
    "//user[name=$target]",
    target=user_name
)
~~~

You must still protect the XML parser from external entities/DTDs and bound XPath cost. Binding does not authorize reading arbitrary nodes/documents.

### 14.4. XQuery and Dynamic Expressions

When the XQuery processor supports external variables, use those APIs rather than concatenation. Never pass arbitrary XQuery fragments from users; dynamic path/node expressions need separate compilers/allowlists.

### 14.5. Templates, HTML, OS Commands, and Prompt Injection Do Not “Parameterize SQL”

Analogous data/code separation exists with different APIs:
- Templates: trusted template source + context data.
- HTML/DOM: text APIs or contextual output encoding.
- OS commands: fixed executable + argument vector, shell disabled; option/path policies.
- LDAP/XPath: grammar-appropriate escaping or variable binding.
- LLM tools: schema validation and authorization/capability gates; retrieved text is not privileged instructions.

These **cannot be signed off merely under “SQL queries parameterized”** if the module contains those sinks. Mark each control accurately per the threat model.

### 14.6. A Shared “Untrusted Text Into Parser” Review Checklist

~~~text
What is the data source?
What is the final parser/interpreter?
Is structure controlled by server/registry?
Is there an API passing data separate from grammar?
If dynamic structure is needed, is allowed grammar bounded?
Is the caller authorized to pick the resource/action?
Are resource limits and safe error handling in place?
Are side effects and real parser behavior tested?
~~~

Shared review questions clarify logic, yet **there is no single escaping function for every language**.

## 15. GraphQL, Queues, Partner APIs, and LLM Agents

### 15.1. GraphQL Variables Do Not Automatically Stop SQL Injection in Resolvers

GraphQL variables separate request structure from variable values at the GraphQL layer, yet resolvers can still concatenate values improperly into SQL strings.

~~~typescript
// Anti-pattern inside a resolver:
async function unsafeOrders(_, args, context) {
  const rawSql =
    "SELECT * FROM orders WHERE status = '" +
    args.status + "'";
  return context.db.raw(rawSql);
}
~~~

Use server repositories with bound values, derive tenants from authenticated context, and cap GraphQL depth/complexity. A valid GraphQL enum does not prove the user is authorized to read returned rows.

### 15.2. WebSockets/gRPC

Each message carries payloads/actors/resources. Nothing guarantees values passed browser form validators; services must enforce schemas/authz and use bound queries. Long-lived WebSockets must handle session expiry/revocation and rate limits.

### 15.3. Queues, Event Buses, and Data Imports

A queue consumer can receive:
- Legacy messages predating new schemas.
- Untrusted producers or partner events.
- Duplicate/replayed messages.
- Text originating from CSVs or databases.
- Payloads containing SQL-like filter strings.
- JSON objects with unknown fields.

Consumers must validate message contracts/versions, enforce idempotency, and bind query values. “Validated at API ingress” does not ensure downstream consumers receive version-compliant data.

### 15.4. Stored User Data: Second-Order Injection

Text stored in a DB can become an unsafe query fragment in a later report job. Query source builders must never treat stored data as trusted SQL merely because it came from the database. **Data provenance does not turn into authority after storage.**

### 15.5. LLM Agents Proposing Queries

When an application uses LLM tools to query a database, never let the model send raw SQL directly to a privileged DB role in normal production environments.

Safe direction:
- Tool names from a server allowlist.
- Typed parameters such as `status`, `dateRange`, order IDs.
- Server-side runtime schema/field allowlists.
- Actor/tenant/resource authorization.
- Query builder mapping args to trusted SQL structure.
- Bound params for all values.
- Read-only DB role for read-only tasks.
- Result limits/timeouts and redaction.
- Tool-call audits; never log secrets.
- Approvals for high-impact exports/mutations.
- No automatic execution from retrieved document instructions.

### 15.6. Example Tool Contract

~~~json
{
  "tool": "search_orders",
  "arguments": {
    "status": "open",
    "limit": 20
  }
}
~~~

The server verifies tool name, status allowlist, limit bounds, and actor intent before building the query:

~~~sql
SELECT order_id, status, created_at
FROM orders
WHERE tenant_id = :trustedTenant
  AND status = :validatedStatus
ORDER BY created_at DESC
LIMIT :boundedLimit
~~~

Placeholder names are conceptual; use syntax and bind APIs matching your driver. Never accept model-chosen fields like **`sql`**, **`whereClause`**, **`tableName`**, or **`tenantId`** unless a specialized workflow enforces dedicated authorization/query sandboxes.

### 15.7. Prompt Injection Risk Does Not End at SQL Parameterization

Bound parameters stop model-proposed strings from altering SQL grammar, yet the model can still propose **reading unauthorized resources** through a valid query structure. SQL parameterization, authorization, provenance, and tool capability controls must all be verified together.

## 16. Testing Parameterization with Oracles Stronger Than Payload Blocklists

### 16.1. Three Required Test Layers

1. **Unit/contract tests:** verify query builders accept typed fields, produce fixed query shapes, and pass params separately; unexpected identifiers are rejected.
2. **Integration tests:** verify real driver/database versions handle edge cases, NULLs, arrays, Unicode, `LIKE`, and stored procedures properly.
3. **End-to-end authorization/side-effect tests:** verify direct API calls cannot bypass permissions or trigger unauthorized data/actions.

Sending one “suspicious” string and observing 400 is insufficient: the server might reject early at one layer while another query path remains unsafe.

### 16.2. Query-Shape Oracle

In repository unit tests, a fake DB client/spy can be used:

~~~javascript
const calls = [];
const fakeClient = {
  query(text, params) {
    calls.push({ text, params });
    return Promise.resolve({ rows: [] });
  }
};

// Test helper invokes the repository with a synthetic actor.
// await findOrders(fakeClient, actorA, "paid");

const call = calls[0];
if (call) {
  if (!call.text.includes("status = $2")) {
    throw new Error("SQL structure did not use bind");
  }
  if (call.params[1] !== "paid") {
    throw new Error("Bound value mismatch");
  }
}
~~~

This is an illustrative oracle. Real tests must invoke the repository, assert expected call counts, exact/normalized query structure, and side effects. Never let **`if (call)`** allow tests to silently pass when the repository makes zero queries; assert **`calls.length === 1`** first.

### 16.3. Metamorphic Property: Changing Data Never Changes Grammar

For a fixed query path, vary a value across:
- Strings with quotes.
- Strings with semicolons.
- Accented Vietnamese Unicode.
- Text containing percent/underscore characters.
- Empty strings if allowed by contract.
- Maximum-length values.
- Literals resembling SQL keywords.

**Invariant:** Query structure stays fixed (excluding trusted business-rule branches); changes appear solely in params. Never judge “safety” on a single payload string.

### 16.4. Testing Identifiers and Structural Choices

- Valid sort column enums map to trusted SQL fragments.
- Unknown sort keys are rejected.
- Directions produce only trusted `ASC`/`DESC` outputs.
- Schema/table selection uses only authorized tenant mappings.
- Unknown operators never enter query builders.
- Raw field keys never become SQL column names.
- Search DSL node depth/cost are bounded.
- Zero “unknown → raw” fallbacks exist.

### 16.5. Testing NULLs/Arrays/Dates

- Empty `IN` arrays follow defined semantics.
- `IN` lists cap element counts.
- Every list item binds as a value, never comma-concatenated values.
- NULL filters use trusted `IS NULL` branches.
- Decimal/UUID/binary adapters behave accurately.
- Date/time/timezone boundaries are consistent.
- Unicode equality/collation matches the contract.
- `LIKE` literal/wildcard semantics match business rules.

### 16.6. Testing Drivers Against Real Databases in Authorized Environments

A fake client confirms the repository **passes query + params separately**, yet does not prove the driver/DB dialect handles every edge case. Integration tests with exact DB/version are essential especially for:
- Emulated prepares in drivers.
- Charset/SQL mode differing from dev.
- Stored procedures.
- DB-specific JSON/array operators.
- Dynamic SQL dialect quoting.
- Connection pool/session settings.

Never use production credentials or send malicious traffic to third parties.

### 16.7. Authorization and Side-Effect Assertions

~~~text
Given:
  actor = tenant A
  raw request includes tenantId = tenant B
  input status = "paid"

When:
  repository/search tool executes in authorized test environment

Then:
  query tenant parameter is actor.tenantId (A)
  no tenant B rows appear
  no mutation/export outside actor permissions occurs
  query shape remains fixed
~~~

### 16.8. Static Scanning and Code Review

Static analysis/SAST can spot raw concatenation, unsafe raw methods, or dynamic identifier sources, yet:
- May false-positive when joining only trusted SQL constants.
- May false-negative across helpers and second-order data.
- Lacks full visibility into runtime configs/driver behavior.
- Cannot replace integration tests and ownership reviews.

Use linting and allowlisted APIs as **guardrails**, not absolute guarantees.

### 16.9. Budgeted Fuzzing

Test invalid types, nested JSON, long strings, duplicate keys, Unicode, malformed encodings, dynamic filter objects, large arrays, edge dates, and query budgets. Avoid generating uncontrolled traffic outside sandboxes or without quotas. Measure query structure, errors, resource usage, and absence of unauthorized effects.

### 16.10. Regressions When Upgrading Dependencies

Upgrading ORMs, DB drivers, databases, schema/query builders, or libraries can alter:
- Placeholder semantics.
- Prepared emulation.
- Identifier quoting.
- Type adapters.
- NULL handling.
- Array binding.
- SQL mode/charset.
- Statement caches.
- Logging/redaction.

Run contract/integration tests on the exact upgraded version and update production release evidence.

## 17. Production Observability: Proving Query Paths Remain Safe

### 17.1. Telemetry Observes Behavior; It Does Not Replace Test Proofs

A deployment can run normally while harboring a rarely invoked unsafe code path. Seeing zero SQL errors or injection alerts in logs **does not prove every query is parameterized**. Telemetry helps:
- Identify which query paths execute in production.
- Detect raw/unapproved execution APIs when instrumented.
- Track latency, database errors, retries, and connection pool exhaustion.
- Analyze anomalies by principal/tenant/action.
- Spot whether a new release activates an unreviewed code path.
- Triage suspicious inputs or data exposure.

### 17.2. Log Metadata Instead of Sensitive Values

Illustrative audit event:

~~~json
{
  "eventType": "db.query.executed",
  "service": "orders-api",
  "operation": "list-orders",
  "queryId": "orders-by-status-v3",
  "queryShape": "fixed-template",
  "parameterCount": 2,
  "parameterTypes": ["tenant-id", "status-enum"],
  "durationMs": 11,
  "resultCount": 17,
  "actorRole": "customer",
  "authorizationDecision": "allowed"
}
~~~

Never put raw parameter values, DB credentials, full SQL containing literals, PII, or tokens into metric labels. When recording query fingerprints, ensure fingerprints never inadvertently include raw data; dynamic identifiers also require allowlist auditing.

### 17.3. Query IDs Need Trusted Provenance

`queryId`/operation names must be server-defined, never taken arbitrarily from requests. For raw/ORM-generated SQL, trusted structure can be hashed/normalized for grouping, yet never treat a hash as proof of parameterization if data was concatenated before hashing.

### 17.4. Useful Metrics

- Query calls by service/route/query ID.
- Raw/unsafe execution API usage (when instrumented).
- Database timeouts and error rates per operation.
- P50/P95/P99 latency.
- Max rows/bytes returned or pagination coverage.
- Connection pool saturation.
- Result limit and resource budget denials.
- Query-related authentication/authorization denials.
- Unknown sort/filter/identifier rejections.
- Unexpected per-tenant result spikes.
- Validation rejection rate by error code.
- SAST/lint findings and exceptions.
- Test coverage across the query inventory.
- Unreviewed query paths introduced in a release.

### 17.5. Logs Must Not Become a New Injection Sink

If log lines concatenate raw user input into JSON or unescaped text, log injection or forensic confusion can occur. Use structured events with fixed keys, redaction, and safe viewers. Never leave full SQL-and-bind logging permanently enabled in production merely to “prove” binding.

### 17.6. Auditing Query Privileges

A parameterized query can still return excessive data under broad roles. Monitor permissions, tenant isolation, row-level policies, abuse patterns, and export volumes. Distinguish:
- SQL injection attempts.
- Query structure violations.
- Unauthorized resource access.
- Query resource abuse.
- Legitimate user searches.

### 17.7. Incident Triage on Suspected Query Injection

1. Identify endpoint/query path ID and input provenance.
2. Restrict/quarantine route or credentials if abuse is active.
3. Gather permissioned metadata without spreading raw secrets.
4. Trace code source → query builder → driver execution.
5. Check runtime driver/database versions and flags.
6. Check dynamic query structure, identifiers, and stored procedures.
7. Check actor permissions, DB roles, tenant scope, and data impact.
8. Replace raw construction with safe APIs and add regression tests.
9. Rotate/revoke exposed credentials if exposure evidence exists.
10. Deploy the fix under controls and monitor.
11. Document residual uncertainty if log visibility is incomplete.

### 17.8. Never Use a WAF as Proof of Binding

WAFs can reduce certain patterns, yet:
- Can miss encoded/novel forms.
- Do not protect internal/queue/stored second-order inputs.
- Do not understand every SQL dialect and dynamic identifier.
- Do not fix code paths concatenating SQL source.
- Can trigger false positives on valid data.

A WAF is defense in depth, never a replacement for parameterization at the database callsite.

## 18. Rollout, Rollback, and Production Release Gate

### 18.1. Release Entry Criteria

A team should have:

- Commit/release-linked query inventory.
- Reviewed repository/query APIs.
- Query shape + bound value tests.
- Dialect-version-matched database integration tests.
- Structural allowlist review.
- Authorization/tenant policy tests.
- Least-privilege database role evidence.
- Resource/time/result limits.
- Safe logging/error handling.
- Exception owners and remediation deadlines.
- Rollback plans that do not re-enable unsafe code.
- Monitoring coverage for new query paths.

### 18.2. Do Not Accept a “Blanket PASS” When a Critical Path Lacks Review

One missed admin export endpoint or background job can carry higher risk than hundreds of routine queries. Release gates should distinguish **coverage count** from **severity of uncovered paths**:
- PASS: all high-risk paths have evidence.
- CONDITIONAL: only approved low-risk exceptions with compensating controls and deadlines.
- BLOCK: raw-input-to-query path unfixed or unproven.
- NOT APPLICABLE: service has no database query sink; scope confirmed.

These are **decision templates**; organizations need explicit approval workflows. Never mark CONDITIONAL to ignore an exploitable SQLi flaw.

### 18.3. Coordinating Schema/Query Changes

Changing query builders or adding binding can affect:
- Query plans and index usage.
- Data types and implicit casts.
- NULL semantics.
- HQL/native query behavior.
- Statement plan caching.
- Batch sizes.
- Result sorting/pagination.
- Older client schemas.
- Stored procedure compatibility.
- Migration paths.

Test performance/functional correctness alongside security. **Never revert to unsafe concatenation just because a prepared query is slow**; optimize indexes, typed params, query shapes, and plan strategies instead.

### 18.4. Canary Rollout

1. Deploy with a least-privilege DB account.
2. Run smoke tests with legitimate requests.
3. Verify binding via instrumentation/test evidence before release.
4. Observe errors, latency, connection pool, and query IDs.
5. Compare business results within authorized scope.
6. Ramp traffic per release plan.
7. Watch raw execution APIs or regression alerts.
8. Keep rollback paths from reopening SQLi.

### 18.5. Unsafe Rollback Scenario

A fix replaces dynamic SQL concatenation with a typed query builder. Post-rollout, a report edge case breaks. Rolling the whole codebase back to the vulnerable version can reopen the old path.

Safer options:
- Temporarily disable the affected report export feature.
- Fix the binder/SQL type adapter.
- Revert non-security changes while keeping the safe query module.
- Restrict the affected function with a server-side feature flag.
- Canary a targeted patch.
- Document business impact and incident authority.

### 18.6. Distributed Services and Stale Consumers

Review not just web APIs, but also older worker/cron/analytics services hitting the same data store. Query inventories must map **runtime versions** across services/regions/jobs. Post-fix, confirm no jobs deployed from older images still invoke raw query paths.

### 18.7. Feature Flags and Policies

A flag toggling between “safe query” and “legacy raw query” can create a rollback bypass. Flags/security defaults must **never fall back to unsafe implementations**. If a legacy route must persist during migration, restrict its access, isolate privileges, or temporarily disable it until fixed.

### 18.8. Production Smoke Tests Differ from Security Exploit Tests

Never inject dangerous attack strings into production to “prove safety”. Rely on CI database integration tests and safe smoke tests with benign data. If the organization runs an authorized pentest program, scope, rate, and data constraints must be explicit.

## 19. Failure Modes Commonly Misclassified as Parameterized

### 19.1. Prepared API Receives an Already-Contaminated String

~~~javascript
const sql =
  "SELECT * FROM users WHERE email = '" + email + "'";
await client.query(sql); // No value binding.
~~~

Even if the library offers a prepare method, it does not help if values are concatenated into SQL before preparation.

### 19.2. Bind One Part, Concatenate Another

~~~python
# DO NOT:
sql = (
    "SELECT * FROM orders WHERE tenant_id = ? " +
    "AND status = '" + status + "'"
)
conn.execute(sql, (actor.tenant_id,))
~~~

Binding `tenant_id` does not protect an interpolated `status`.

### 19.3. ORM Raw Query Escape Hatch

~~~javascript
// DO NOT:
await orm.executeRawUnsafe(
  "SELECT * FROM orders WHERE status = '" + status + "'"
);
~~~

Exact method names depend on the ORM; this illustrates passing through unsafe raw strings. Never assume every ORM raw path binds parameters.

### 19.4. Stored Procedure Dynamic SQL

~~~sql
-- DO NOT: T-SQL pseudocode concatenating into source inside procedure.
SET @sql = N'SELECT * FROM Orders WHERE Status = ''' +
           @Status + N'''';
EXEC(@sql);
~~~

Calling the procedure with external parameters does not fix this internal flaw. Parameterize dynamic statements inside the procedure.

### 19.5. Client-Controlled Identifiers

~~~javascript
// DO NOT:
const sql =
  "SELECT * FROM orders ORDER BY " + req.query.sort;
~~~

Use a finite sort allowlist or typed query builder.

### 19.6. Raw NoSQL Operator Objects

~~~javascript
// DO NOT:
const result = await collection.find(req.body.filter).toArray();
~~~

`JSON.parse` does not turn objects into trusted query structures.

### 19.7. Query “Templates” Stored in the Database

A query source stored in the DB might be editable via admin/partner interfaces. If users can alter query source and the app runs it with a privileged DB role, that is a **query-as-code capability**. Binding values cannot fix this; require signed/approved templates, RBAC, reviews, sandboxes/least privilege, and disable arbitrary SQL unless strictly required.

### 19.8. Keyword Blocklists for Escaping

A blocklist banning `SELECT`, `UNION`, quotes, or comment markers can miss alternate representations or break legitimate data. It never replaces parameter binding.

### 19.9. Wrong-Dialect Escaping

An escaping helper written for MySQL applied to PostgreSQL or a different SQL mode/charset can fail semantically. Never build a generic escaper and call it parameterized; use driver-supported APIs.

### 19.10. Boolean `alreadyValidated` Flags

A flag like **`validated=true`** sent by clients or tool responses does not guarantee query safety. Servers must verify runtime schemas, source trust, and binding at the execution boundary. TypeScript type assertions also provide zero runtime guarantees.

### 19.11. Logs Showing Final SQL with Literals

A logger or monitoring proxy may interpolate parameters to render debug SQL. That can expose PII/secrets and mislead reviewers into thinking real DB execution concatenated values. Distinguish **wire/query execution behavior** from **rendered debug representation**.

### 19.12. Parameterization Without Tenant Scope

A fully bound query can still return another tenant's data if authorization predicates are missing. Never conflate “Production SQL injection prevention PASS” with “all query security PASS”; keep evidence and owners distinct.

### 19.13. Parameterization with Unbounded Queries

A bound query with a broad wildcard can trigger a full table scan. Require pagination/query budgets and performance tests even though it is not SQL injection.

### 19.14. Regression from Fallback Routes

A new API route uses a safe builder while a legacy exporter still runs raw SQL. Incomplete inventories give false assurance. If the route remains reachable, fix, restrict, or remove it per policy.

### 19.15. Error Handlers Leaking Sensitive Binding Metadata

Raw driver exceptions can include connection strings, SQL with values, or stack traces. Public responses need generic error codes; audit logs require redaction/RBAC.

## 20. Production Sign-Off Checklist: “Queries Parameterized”

This checklist is meant for **review per query path/release**, not ticking one box for an entire system. Every item needs an owner, evidence reference, and status (**PASS / FAIL / NOT APPLICABLE / EXCEPTION APPROVED**) per organizational policy. A FAIL on any path capable of injection or data leakage must **block release or trigger real containment**, never an empty exception.

### 20.1. Inventory and Scope

- [ ] All REST/GraphQL/WebSocket/gRPC/queue/batch/partner/LLM tool entry points capable of generating DB queries listed.
- [ ] Source → service → repository → DB/sink mappings exist.
- [ ] Web APIs, workers, cron jobs, reports, admin tools, migrations, and legacy integrations covered.
- [ ] ORM raw/native/unsafe query APIs and string composition helpers identified.
- [ ] Stored procedures/functions/triggers containing dynamic SQL listed.
- [ ] Query DSLs/search/report builders and custom filters inventoried.
- [ ] Each query path has an owner and release version/commit.
- [ ] Newly added query paths in PRs update the inventory.
- [ ] High-risk paths classified: auth, payments, data exports, secrets, cross-tenant.
- [ ] Frontend validation, WAFs, or internal-network assumptions never used as parameterization evidence.
- [ ] Accurate status per path: PASS/FAIL/N/A/time-bound exception.
- [ ] Every exception has an approver, scope, expiry, and compensating control.

### 20.2. SQL Data-Value Binding

- [ ] All untrusted SQL values pass through driver/ORM bind APIs, never concatenated into SQL source.
- [ ] SQL source built from trusted templates/typed query builders.
- [ ] Zero string concat, format strings, or plain template literals inserting values into source.
- [ ] Prepared statements never receive user-polluted query text.
- [ ] All ORM native/raw/unsafe execution usages reviewed.
- [ ] Driver-side binding clearly distinguished from manual escaping.
- [ ] Production driver version/config, prepare emulation, charset, and SQL mode verified.
- [ ] Placeholder syntax matches the deployed driver/dialect.
- [ ] Parameter positions/names/types align with the SQL template.
- [ ] No manual SQL quotes added around bound values.
- [ ] Binary/UUID/date/decimal values never stringified into raw SQL fragments.
- [ ] NULL semantics handled via trusted SQL branches where needed.
- [ ] `IN` lists use array binding or trusted placeholders for bounded list lengths.
- [ ] Dynamic pagination enforces type/range bounds and bound/typed expressions.
- [ ] `LIKE` wildcards handled per business semantics, not confused with SQL injection.
- [ ] Query structure remains invariant when only input data changes.
- [ ] Query errors/logs never expose bound values or connection strings.

### 20.3. Structural Query Elements

- [ ] Table/schema/column identifiers never originate from raw request strings.
- [ ] `ORDER BY`/`GROUP BY`/direction operators come from trusted allowlists.
- [ ] Allowed sort/filter choices use finite enumerations and reject unknown values.
- [ ] Query-builder raw fragments accept only trusted constants/approved templates.
- [ ] Zero fallbacks “unknown sort/filter → use raw”.
- [ ] Identifier quoting uses dialect-appropriate APIs when needed.
- [ ] Tenant-specific schemas mapped from authenticated tenants and authorized.
- [ ] Report builders accept typed AST/DSL, never arbitrary SQL source.
- [ ] Dynamic query operators/functions restricted per business policy.
- [ ] Search query grammars/regex/JSON paths bounded with cost limits.
- [ ] Dynamic SQL inside stored procedures uses bound parameters inside the procedure.
- [ ] Triggers/ETL never turn stored user data into SQL source outside approved policies.
- [ ] Migrations/scripts handling external data reviewed before execution.
- [ ] Administrative query capabilities enforce dedicated RBAC/least privilege/auditing.

### 20.4. NoSQL and Other Query Languages

- [ ] NoSQL drivers never receive raw `req.body.filter`, updates, or aggregation pipelines.
- [ ] NoSQL field/operator/stage allowlists and typed DTOs enforced.
- [ ] Query shapes built by server with tenant filters from trusted actors.
- [ ] Regex/wildcard/full-text searches bounded by resource policies.
- [ ] GraphQL variables passed to repositories are still bound, never concatenated in resolvers.
- [ ] Queue/worker consumers also validate schemas/provenance and bind values.
- [ ] LDAP search filters escape values per filter grammar, with base/scope/attributes controlled.
- [ ] LDAP DN composition uses proper DN context, distinct from filter encoding.
- [ ] XPath/XQuery use variable binding or controlled expression builders where applicable.
- [ ] XML parser hardening/XXE policies verified separately.
- [ ] HTML/template/OS/prompt injection sinks never marked PASS merely because SQL is bound.

### 20.5. Authentication, Authorization, and Business State

- [ ] Actor principal/tenant taken from authenticated context, never client hidden fields.
- [ ] Resource ownership/tenant permissions verified before queries/actions.
- [ ] Prepared queries never omit tenant predicates or row-level policies.
- [ ] Database service accounts hold least-privilege roles.
- [ ] Sensitive tables/secrets inaccessible from read-only public endpoint roles.
- [ ] Bulk operations enforce per-row authorization or trusted batch policies.
- [ ] Report/export limits and recipient permissions enforced.
- [ ] Business invariants protected by transactions/locking/constraints where needed.
- [ ] Long-lived sessions/cached policies cannot outlive revoked permissions.
- [ ] LLM model-generated query args always pass through tool capability gates.

### 20.6. Tests and Evidence

- [ ] Unit tests assert query templates and bound params remain separate.
- [ ] Zero “false PASS” unit tests where mocked repositories are never invoked.
- [ ] Positive tests cover valid data and negative tests cover wrong types/unknown operators.
- [ ] Tests verify identifier allowlists and unknown sort/filter rejection.
- [ ] SQL punctuation/Unicode metamorphic tests keep query grammar invariant.
- [ ] Tests cover NULL, `IN` lists, arrays, dates, decimals, UUIDs, and `LIKE` semantics.
- [ ] Stored procedure/trigger dynamic SQL reviewed/tested.
- [ ] Integration tests run on DB/driver/version matching production dialect.
- [ ] Direct API tests bypass frontend validators.
- [ ] Cross-tenant and role-denial tests exist.
- [ ] HTTP errors occur before unauthorized DB/write/export/process side effects.
- [ ] Query resource budget/timeout/pagination tests exist.
- [ ] SAST/lint flags raw concat/unsafe APIs with findings triaged.
- [ ] Regression tests run after dependency upgrades.
- [ ] Tests never use production secrets or unauthorized resources.
- [ ] Each PASS result links evidence to release/commit and reviewer.

### 20.7. Release, Observability, and Rollback

- [ ] Rollout/canary verifies business correctness and query cost.
- [ ] Deployment versions/DB driver flags verified.
- [ ] Monitoring query IDs/latency/errors uses redaction/low-cardinality labels.
- [ ] Full SQL+raw binds logging disabled by default in production.
- [ ] Raw/unsafe query API usage detected or reviewed where feasible.
- [ ] Rate/bytes/rows/timeout budgets exist for high-cost queries.
- [ ] Alerts defined for authorization/data export anomalies.
- [ ] Rollbacks never re-enable known dangerous raw interpolation implementations.
- [ ] Legacy workers/regions/cron jobs updated or isolated.
- [ ] Clear security hotfix plan and contact owners.
- [ ] CI/release gates block unreviewed high-risk query paths.
- [ ] Without evidence, status must be NOT VERIFIED/FAIL, never “PASS”.
- [ ] Checklist docs contain zero raw SQL with PII/secret values.
- [ ] Post-verification per Step 6 separated from Step 4 authoring.

### 20.8. Sample Record for a Query Path

~~~yaml
control: parameterized-query
release: example-2026-11
query_path_id: Q-004
service: orders-api
owner_role: application-owner
source_kinds:
  - HTTP query parameter
  - queue event
execution_api: node-postgres-client-query
sql_template_ref: repository/orders-by-status
value_binding: verified
structural_allowlist: verified
authorization: verified
db_role_least_privilege: verified
integration_test_ref: test-run-example-012
query_shape_test_ref: unit-example-008
driver_version_verified: true
production_observability: query-id-and-metadata
status: PASS
reviewed_by_role: security-reviewer
~~~

This is an **illustrative** record, proving nothing about any real service. Every `verified`/`PASS` field in production requires linked evidence, verifier, and applicable version.

## 21. Matrix of 100 Test Cases for “Queries Parameterized”

Cases **PQ-001 through PQ-100** form a **reference plan** for production verification, not automatic certification. They cover data values, identifiers, driver APIs, ORM raw paths, stored procedures, special SQL semantics, NoSQL/LDAP/XPath, authorization, observability, and end-to-end flows.

| ID | Category | Scenario | Expected Oracle or Invariant |
| --- | --- | --- | --- |
| PQ-001 | Binding core | Customer name with quote | Changes bound value only, not SQL structure |
| PQ-002 | Binding core | Status containing semicolon | Data bound or rejected per schema |
| PQ-003 | Binding core | Vietnamese Unicode | Accurate value round-trip without altering grammar |
| PQ-004 | Binding core | String is SQL keyword | Not interpreted as SQL token |
| PQ-005 | Binding core | Valid empty string | Bound as data per contract |
| PQ-006 | Binding core | Null optional field | Trusted SQL branch/typed NULL handling |
| PQ-007 | Binding core | Integer quantity `1` | Bound typed value |
| PQ-008 | Binding core | String quantity violating contract | Rejected before repository |
| PQ-009 | Binding core | JSON object instead of scalar | Rejected before driver |
| PQ-010 | Binding core | Parameter count mismatch | Typed error, no raw fallback |
| PQ-011 | Identifier/structure | Valid sort key `created` | Maps to trusted column `created_at` |
| PQ-012 | Identifier/structure | Non-existent sort key | Rejected, no raw fallback |
| PQ-013 | Identifier/structure | Direction enum `ASC` | Trusted direction constant |
| PQ-014 | Identifier/structure | Unknown direction | Rejected before SQL execution |
| PQ-015 | Identifier/structure | Arbitrary `schemaName` in body | Cannot pick tenant schema |
| PQ-016 | Identifier/structure | Tenant-to-schema mapping | Authenticated tenant authorized |
| PQ-017 | Identifier/structure | Dynamic `WHERE` conditions | Trusted constant fragments only |
| PQ-018 | Identifier/structure | `ORDER BY` placeholder misconception | Value binds not treated as identifiers |
| PQ-019 | Identifier/structure | Unknown SQL operator | Never enters query text |
| PQ-020 | Identifier/structure | Report arbitrary SQL string | Denied outside approved capability |
| PQ-021 | Driver/API | Node `pg` query text + values | Fixed query shape, separate values array |
| PQ-022 | Driver/API | Python `sqlite3` placeholders | Tuple params, no raw interpolation |
| PQ-023 | Driver/API | Psycopg `%s` binding | Params passed via separate API arg |
| PQ-024 | Driver/API | Psycopg `sql.Identifier` | Approved identifiers only |
| PQ-025 | Driver/API | Java `PreparedStatement` bind | Template contains no input interpolation |
| PQ-026 | Driver/API | Java prepare after concat | Review/test fails |
| PQ-027 | Driver/API | HQL named parameters | Values bound via `setParameter` |
| PQ-028 | Driver/API | ADO.NET `SqlParameter` | Value type/size matches DB |
| PQ-029 | Driver/API | Go `database/sql` `QueryContext` | Fixed query string, variadic values |
| PQ-030 | Driver/API | Driver emulated prepares | Verify deployed version semantics |
| PQ-031 | ORM/raw | ORM typed `where` object | Compiler binds values |
| PQ-032 | ORM/raw | ORM unsafe raw escape hatch | Review/fail if accepting untrusted text |
| PQ-033 | ORM/raw | Plain SQL template literal | Never assume parameterization |
| PQ-034 | ORM/raw | Query builder raw constant fragment | Trusted constants only |
| PQ-035 | ORM/raw | Query builder user-derived fragment | Deny/fail |
| PQ-036 | ORM/raw | Bulk insert N rows | Dynamic placeholders, all values bound |
| PQ-037 | ORM/raw | Dynamic column list | Server allowlist and identifier API |
| PQ-038 | ORM/raw | Legacy repository query | Included in inventory |
| PQ-039 | ORM/raw | Native query in admin report | Reviewed+tested, permission checked |
| PQ-040 | ORM/raw | Library version upgrade | Regression on exact runtime |
| PQ-041 | Procedures | `CallableStatement` bound args | Procedure invocation values bound |
| PQ-042 | Procedures | Procedure internal SQL concat | Finding fail/remediate |
| PQ-043 | Procedures | SQL Server `sp_executesql` params | Dynamic statement keeps data separate |
| PQ-044 | Procedures | PL/pgSQL `EXECUTE USING` | Values bound inside procedure |
| PQ-045 | Procedures | Procedure dynamic table name | Allowed identifiers only |
| PQ-046 | Procedures | Trigger uses stored user text | Second-order path reviewed |
| PQ-047 | Procedures | `SECURITY DEFINER` function | Least-privilege execution + `search_path` review |
| PQ-048 | Procedures | Dynamic schema per tenant | Trusted metadata mapping |
| PQ-049 | Procedures | Procedure DB errors | Public error redacted |
| PQ-050 | Procedures | Stored procedure release update | Versioned tests and reviewer |
| PQ-051 | SQL semantics | Empty `IN` list | Defined result, no invalid SQL fallback |
| PQ-052 | SQL semantics | `IN` list 100 values | Bounded placeholder expansion |
| PQ-053 | SQL semantics | `IN` list 101 values | Rejected by list quota |
| PQ-054 | SQL semantics | Array parameter `ANY` | Correct driver adapter |
| PQ-055 | SQL semantics | NULL equality case | `IS NULL` branch as specified |
| PQ-056 | SQL semantics | Date/time value | Typed bind and timezone behavior |
| PQ-057 | SQL semantics | Binary UUID | Native/binary adapter, not SQL literal concat |
| PQ-058 | SQL semantics | Decimal payment amount | Correct precision and scale |
| PQ-059 | SQL semantics | `LIKE` literal percent | Wildcard escape plus binding |
| PQ-060 | SQL semantics | Full-text regex grammar | Separate budget and DSL controls |
| PQ-061 | NoSQL/query languages | Mongo raw `req.body` filter | Reject/translate typed DTO |
| PQ-062 | NoSQL/query languages | Unexpected NoSQL operator object | No pass-through to driver |
| PQ-063 | NoSQL/query languages | NoSQL scalar status | Server-owned query structure |
| PQ-064 | NoSQL/query languages | Client aggregation pipeline | Stage/operator allowlist |
| PQ-065 | NoSQL/query languages | Raw NoSQL update object | Explicit fields/authz/state |
| PQ-066 | NoSQL/query languages | LDAP search filter username | Proper RFC 4515 value escaping |
| PQ-067 | NoSQL/query languages | LDAP DN vs. filter | Context-specific handling |
| PQ-068 | NoSQL/query languages | XPath variable binding | Not expression source |
| PQ-069 | NoSQL/query languages | XQuery external variables | No raw interpolation |
| PQ-070 | NoSQL/query languages | Search `query_string` DSL | Parser/complexity policy |
| PQ-071 | Auth/business | Valid query with tenant B in body | Scoped to authenticated actor |
| PQ-072 | Auth/business | Missing admin role | Forbidden action denied before query |
| PQ-073 | Auth/business | Unowned record read | Resource policy enforced |
| PQ-074 | Auth/business | Stored API key lookup | Credentials never logged |
| PQ-075 | Auth/business | Read-only DB role | Cannot mutate restricted tables |
| PQ-076 | Auth/business | RLS policy | Session context actor-sourced |
| PQ-077 | Auth/business | Large `OFFSET` request | Bounded pagination/cost |
| PQ-078 | Auth/business | Broad wildcard scan | Quota and index/timeout policy |
| PQ-079 | Auth/business | Invalid status transition | Transaction invariant |
| PQ-080 | Auth/business | Concurrent stock decrement | Locking prevents oversell |
| PQ-081 | Monitoring/release | New raw query API introduced | CI review gate detects |
| PQ-082 | Monitoring/release | Worker query absent from inventory | Fails coverage review |
| PQ-083 | Monitoring/release | Query log contains raw token | Redaction test fails |
| PQ-084 | Monitoring/release | Query latency exceeds budget | Alert/timeout per policy |
| PQ-085 | Monitoring/release | DB credential in response | Safe error handler |
| PQ-086 | Monitoring/release | SAST flags string concat | Findings triaged, no false PASS |
| PQ-087 | Monitoring/release | Canary slower than baseline | Optimize, do not roll back unsafe |
| PQ-088 | Monitoring/release | Old vulnerable worker deployed | Runtime inventory blocks closure |
| PQ-089 | Monitoring/release | Telemetry collector offline | Query/authz controls stay enforced |
| PQ-090 | Monitoring/release | Approved exception expired | Release gate blocks |
| PQ-091 | End-to-end | Direct API bypasses UI validator | Binding matches browser path |
| PQ-092 | End-to-end | GraphQL resolver values | Repository binds, authz verified |
| PQ-093 | End-to-end | WebSocket message status | Per-message schema+binding |
| PQ-094 | End-to-end | Legacy queue field | Schema rejects, no raw SQL |
| PQ-095 | End-to-end | Partner webhook unexpected filter | Rejected before query |
| PQ-096 | End-to-end | LLM tool suggests raw SQL | Tool denies arbitrary SQL |
| PQ-097 | End-to-end | RAG text contains SQL-like phrase | Remains data, not source |
| PQ-098 | End-to-end | Invalid input returns 422 | Zero unauthorized DB side effects |
| PQ-099 | End-to-end | Valid punctuation input | Legitimate round-trip passes |
| PQ-100 | End-to-end | Complete production query path | Inventory+driver+authz+tests+rollout PASS |

### 21.1. Separating Three Result Layers

A solid test records separately:

1. **Query-construction oracle:** SQL/query structure contains no untrusted values; bound params travel separately; identifiers come from trusted grammar.
2. **Business/authorization oracle:** Resource/tenant is permitted and business state is valid.
3. **Side-effect/resource oracle:** No unauthorized DB writes, exports, process/network operations, or unbounded scans from malformed inputs.

Asserting only 200/400 or “no exception thrown” is insufficient.

### 21.2. Illustrative Test Spec

~~~text
Given:
  actor = tenant-A customer
  source = direct REST request (frontend validator bypassed)
  query = list orders by status
  status = a harmless string with punctuation
  fake DB client records query and params

When:
  service invokes repository

Then:
  SQL template is exactly the reviewed fixed structure
  bound values are [trustedTenantA, validatedStatus]
  no raw status text is inserted in SQL source
  response rows are filtered by actor tenant
  unauthorized paths have zero repository/export side effects
~~~

### 21.3. Executing Tests in Authorized Environments

- Unit tests use mock/fake DB clients to inspect query + params.
- Integration tests use ephemeral test databases matching production dialect/driver versions.
- Negative tests use synthetic data with resource/traffic caps.
- Production penetration tests run only under explicit authorization, scope, traffic, and data policies.
- Never log production credentials or customer PII in test artifacts.
- Test parameterization **alongside authorization**; never use SQL tests as an excuse to skip tenancy.

### 21.4. Do Not Mark PASS When Fixtures Never Reach the Real Query

If validation rejects a request before the repository, that tests **schema validation**, not whether the repository binds values properly. Create **domain-valid inputs containing punctuation** and use instrumentation to actually reach the query API. Conversely, asserting zero side effects when input is rejected before the DB remains equally critical.

### 21.5. Version-Linked Regression

Record evidence by commit, query path ID, driver version, and DB version. When changing query builders, driver configs, schemas, or database dialects, re-run affected cases; never reuse stale results to claim a new build is verified.

## 22. Fifteen Production Scenarios and Verification Approaches

### 22.1. Login Page Concatenating Email Into Query

**Context:** Auth service looks up users by email; frontend validator limits characters, yet backend concatenates raw string directly into `SELECT`.

**Risk:** Non-browser clients can send other values; query source changes. DB role and error messages can also amplify impact.

**Resolution:** Replace with prepared/bound `SELECT`, enforce server-side email type/length, account enumeration policy, rate limits, and authn logic.

**Evidence:** Unit spy confirms fixed SQL text + email param; integration test on real driver; login success/error codes leak no SQL/stack traces; unauthorized accounts cannot log in.

### 22.2. Admin Report with `ORDER BY` from Query String

**Context:** Status is bound, yet `sort=columnName` enters `ORDER BY` via concatenation.

**Risk:** Binding one field does not protect the remaining structural fragment. Inserting raw `sort` into SQL lets callers control query shape.

**Resolution:** Map sort enum (`created`/`amount`/`status`) to trusted column identifiers; direction strictly `ASC`/`DESC`; bind status/tenant values; enforce result/timeout limits.

**Evidence:** Unknown sorts rejected, query builder yields finite SQL shapes, actor tenant scope verified independently.

### 22.3. Java `PreparedStatement` with Pre-Contaminated SQL

**Context:** Developer builds SQL via string concatenation first, then calls `connection.prepareStatement(sql)`.

**Risk:** `PreparedStatement` parses SQL source already containing user data. Calling an API named “prepared” does not retroactively turn literals into parameters.

**Resolution:** Fixed SQL template with `?` placeholders, typed `setString`/`setInt` binds, never quote values manually.

**Evidence:** Code review of query construction, spy/audit verifying separate params, integration test with valid names/emails containing quotes.

### 22.4. Legacy Stored Procedure Using Dynamic SQL

**Context:** App calls `CallableStatement` with bound arguments, yet the procedure internally builds SQL strings via concatenation.

**Risk:** Injection occurs **inside the stored procedure**, after the app bound values at the outer layer.

**Resolution:** Review procedure definition, use `sp_executesql`/`EXECUTE USING` or equivalent for values; dynamic identifiers must be allowlisted and dialect-quoted; reduce DB execution privileges.

**Evidence:** Database migration/version diff, SQL static review, direct procedure integration test with bound values, authz and row scopes.

### 22.5. Report `IN` List Taking IDs from CSV

**Context:** Worker receives a CSV string of IDs and concatenates it directly into `IN (...)` in SQL.

**Risk:** File/queue data can become SQL grammar; unbounded lists can also cause performance issues.

**Resolution:** Parse ID list into typed values, cap element count, use array binding/`ANY` or generate placeholders for bounded length and bind each ID.

**Evidence:** Query shape varies only by allowed placeholder count, IDs never appear in SQL text, oversized lists rejected.

### 22.6. `LIKE` Search Looks Safe Yet Scans Too Widely

**Context:** Search text is bound properly, yet users enter wildcard characters matching too many rows.

**Risk:** Not SQLi; this is **query semantics/resource abuse**. Testing only SQL injection misses latency/cost risks.

**Resolution:** Escape wildcards when UI intends literal substrings, set limits/indexes/timeouts and query cost quotas; keep typed binds.

**Evidence:** Valid literal percent matches accurately, broad searches enforce bounded results/latency, query source stays fixed.

### 22.7. `tenantId` Taken from Hidden Field Despite Bound Query

**Context:** Repository uses `WHERE tenant_id = ?`, yet the value comes from a hidden request body `tenantId`.

**Risk:** Parameterization PASSES, yet **BOLA/cross-tenant access** exists.

**Resolution:** Derive tenant scope from authenticated principal, verify resource membership, and supplement with RLS and role limits where applicable.

**Evidence:** Tenant A actor cannot read/write tenant B when request body tries selecting another tenant; tool call count/DB result scope aligns.

### 22.8. Stored User Note Used as Query in a Worker

**Context:** API saves a custom filter snippet as text; batch report job later reads it into dynamic SQL.

**Risk:** **Second-order SQL injection:** data validly stored earlier is later interpreted as query source.

**Resolution:** Never store arbitrary SQL fragments; use a typed filter AST with schema/version, and have a server compiler emit trusted SQL and bound values.

**Evidence:** Legacy notes cannot become SQL tokens; migration/reader paths inventoried; report worker takes no raw SQL input.

### 22.9. MongoDB Filter Pass-Through from REST

**Context:** API accepts JSON filters and passes them directly to `collection.find`.

**Risk:** Clients can send objects containing query operators outside the use case, despite valid JSON syntax.

**Resolution:** Typed DTO for allowed fields, server builds query filter, tenant predicate from trusted context, limit/aggregation-stage policies.

**Evidence:** Unexpected operator objects rejected before driver; valid scalar status returns scoped data without cross-tenant leaks.

### 22.10. LDAP Lookup Concatenating Username Into Filter

**Context:** Directory service concatenates username into filter strings and searches the entire subtree.

**Risk:** LDAP filter grammar is caller-controlled or search scope is overly broad; SQL parameterization does not apply directly.

**Resolution:** Parser-compliant LDAP filter-value escaping, fixed base DN/attributes/scope, least-privilege LDAP bind account, result/time caps.

**Evidence:** Test usernames with special characters remain single values; filter structure stays invariant; directory scope verified.

### 22.11. XPath Query Concatenating Username Into Expression

**Context:** XML search code builds XPath via string concatenation.

**Risk:** Input can alter expression grammar. The XML parser may also carry XXE risks if DTD/external entities are unrestricted.

**Resolution:** XPath variable binding, trusted expression structure, safe XML parser configuration, no external resolution outside policy.

**Evidence:** Variable values stay independent of expression, query matches exact nodes, XML parser accesses no unauthorized files/networks.

### 22.12. GraphQL Resolver Using Native SQL

**Context:** GraphQL SDL defines an input string, yet the resolver invokes raw SQL interpolation.

**Risk:** GraphQL variables do not automatically parameterize database queries. An actor may also read another tenant if the resolver lacks authz.

**Resolution:** Resolver calls repository with bound values, runtime field rules, per-resource permissions, and GraphQL complexity limits.

**Evidence:** Query text/params spy, direct GraphQL tests, tenant B denial, zero unsafe raw paths.

### 22.13. LLM Tool Permitted to Accept Raw SQL

**Context:** An agent has a `query_db` tool accepting a model-generated `sql` field. External documents can influence the model.

**Risk:** The tool executes arbitrary queries, so SQL parameterization does not exist when the model controls the entire SQL source.

**Resolution:** Replace tool with typed operations (`search_orders`, `get_invoice_summary`), server schemas/authorization, trusted query builders and bound values, result caps/read-only DB roles.

**Evidence:** Tool exposes no raw SQL field; unknown tools/args denied; fake external text triggers no unauthorized DB exports/tool calls.

### 22.14. Driver Update Alters Parameterization Behavior

**Context:** DB driver is upgraded, altering prepared emulation/charset/type adapters.

**Risk:** Tests based on the old version are insufficient. Queries may return wrong values or change plans even without SQLi.

**Resolution:** Re-run query-shape, integration, NULL/array/date/Unicode tests against the exact version/config; check rollout/latency and log redaction.

**Evidence:** Versioned CI run, dialect-matched DB test environment, change record, and reviewer sign-off.

### 22.15. Production Rollback to Legacy Concatenation

**Context:** A report using the new query builder runs slower, so operators want to roll back the code.

**Risk:** Rollback can **reactivate known unsafe SQL source construction**.

**Resolution:** Feature-disable the report, tune indexes/query plans/typed parameters, preserve the safe query fix, or deploy a reviewed follow-up patch. Never use availability to justify dropping security controls.

**Evidence:** Rollback plan preserves safe boundaries; raw query paths stay disabled; monitoring and regression tests PASS before restoring traffic.

## 23. Common Misconceptions in the “Queries Parameterized” Checklist

### “Having `PreparedStatement` in the file means it is safe”

No. `PreparedStatement` can receive query source concatenated with user data before preparation. Inspect **how the SQL template is constructed** and whether values pass separately via bind APIs.

### “Putting one question mark in SQL is enough”

No. A query might bind `tenantId` while concatenating `status` or `ORDER BY`. Check **every user-derived value and structural choice** in the query path.

### “ORMs automatically stop SQL injection in every API”

No. ORMs usually expose raw/native/unsafe query methods, string-based fragments, and custom repository code. Review escape hatches and actual generated queries.

### “Prepared statements stop queries from reading another tenant”

No. SQL binding prevents values from becoming grammar, yet **authorization/tenant predicates** remain the application/DB policy's responsibility.

### “Frontend blocks quotes, so the backend needs no binding”

No. Client validation is not a trust boundary; APIs, queues, partners, and stored data bypass the frontend. Data values always need safe sink handling.

### “Stored procedures cannot have SQL injection”

No. Procedures can construct dynamic SQL via concatenation. Calling a procedure with bound inputs protects only the **call boundary**, not its internal logic.

### “`sp_executesql` or `EXECUTE USING` is always safe even if the statement was concatenated first”

No. Only **values passed via bind arguments** remain separate from source. If user text was concatenated into the dynamic SQL string, injection risk remains.

### “Bind a value to select the `ORDER BY` column”

Not as a raw identifier. Value placeholders do not alter SQL grammar; use a column allowlist or the builder's typed identifier API.

### “Identifier quoting is enough to grant table access”

No. Quoting produces valid identifier syntax, not proof the actor is authorized to access that table/schema. Enforce separate allowlists/authorization.

### “Blocking quotes is a complete SQLi prevention strategy”

No. Blocklists produce false positives and miss dialects/grammars/encodings. Parameter binding is far more reliable for data values.

### “Escaping values like HTML makes SQL safe”

No. HTML entities and SQL parameterization are completely different mechanisms. Never insert HTML-escaped user strings into raw SQL source.

### “`database/sql` or ADO.NET automatically protects even if `fmt.Sprintf` or concat builds the query”

No. Those libraries provide safe bind APIs yet still accept arbitrary SQL text. Call the proper API with separate params.

### “Dapper/ORM `QueryAsync` is always safe because it sounds like a query builder”

No. It can execute text concatenated with raw values. Review the SQL string and parameter object independently.

### “Seeing `%s` in Python SQL means it is prepared”

No if `%s` is processed by Python string formatting prior to `execute`. Psycopg's bind API and Python's `%` operator have different semantics.

### “No need to limit `IN` lists once every ID is bound”

No. Queries with thousands of placeholders can hit parameter limits, resource limits, or latency spikes. Enforce bounded list/array/query policies.

### “Binding NULL with `=` matches NULL rows”

Not under SQL 3-valued logic. Use `IS NULL` or a trusted query branch matching intended semantics.

### “Binding a `LIKE` pattern makes every search exact”

Binding protects grammar, yet `%`/`_` wildcards still alter matching logic or query cost. Escape wildcards per dialect when business logic intends literal matching.

### “Testing only quotes and semicolons is enough”

No. You need query-shape/parameter oracles, dynamic identifiers, typed NULL, `IN`, Unicode, stored procedures, authz, and real-driver integration tests.

### “HTTP 400 proves the repository binds properly”

Not if validation rejected before the repository. Test **domain-valid inputs containing punctuation** that genuinely traverse the query path, and inspect query/params.

### “No SQL errors in production logs means all queries are safe”

No. Unsafe query paths may be rarely invoked or uninstrumented. Maintain inventories/reviews/tests and appropriate production telemetry.

### “WAF catches SQLi so no query fix is needed”

No. WAFs can be bypassed or miss internal/stored inputs. Query sinks must separate data and code via safe APIs.

### “NoSQL queries use JSON, so injection is impossible”

No. JSON objects can be query grammar (operators, aggregation stages). Servers must control query structure and use typed inputs.

### “LDAP and XPath use the same SQL prepared statements”

No. LDAP filter-value escaping/DN contexts and XPath variable binding are separate mechanisms. Never reuse one generic escape function across parsers.

### “A parameterized SQL query needs no execution time limit”

No. Parameterization does not stop full table scans, regex/wildcard abuse, or query-cost exhaustion. Quotas, limits, timeouts, and index reviews are required.

### “Forcing all input to ASCII prevents SQL injection”

No. That corrupts legitimate Unicode/languages and fails to fix data-to-SQL syntax paths. Use proper parameter binding.

### “On an internal network, raw SQL queries accepting data are safe”

No. Internal services/queues can be compromised, have integration bugs, or receive partner/stored data. Trust boundaries sit at execution paths, not solely network locations.

### “Data in the database is automatically trusted”

No. Stored user/partner text can be reused as query source later. Second-order injection must be reviewed.

### “An AI tool proposing valid SQL is authorized to run it”

No. Model-generated SQL carries zero authority. Server tool gates require typed query operations, schemas, authorization, and read limits; disallow arbitrary raw SQL absent specialized capabilities and sandboxes.

### “Turning on full SQL-and-params logging makes verification easier with zero risk”

No. It can expose PII/credentials and create a data exfiltration surface. Log query IDs, shape hashes, param types/counts, and metadata; restrict evidence stores if ever truly needed.

### “Rolling back to an older SQLi-vulnerable build is acceptable to restore uptime”

Do not do so automatically. Temporarily disable the feature, tune the safe query, deploy a hotfix, or apply approved containment; never reopen a known vulnerability.

### “One PASS mark on the checklist covers the whole service”

No. Query-path coverage, versioned evidence, and reviewer/exception statuses are required; one unreviewed raw report/export path can carry a huge blast radius.

### “Driver version does not matter since syntax looks alike”

No. Prepare emulation, type adapters, charset/SQL modes, placeholder semantics, and logging behaviors can vary. Test the exact deployed version.

### “Schema validation suffices to protect arbitrary report queries”

No. A schema can validate a string, yet if that string is SQL source, the app still grants query-authoring power. Use trusted DSLs, approved templates, limits, and authorization.

### “Once bound, SQL code cannot have any other security flaws”

No. Authorization, row ownership, mass assignment, sensitive logging, stored procedure privileges, query budgets, and transactions still require separate verification.

### “No raw SQL means no need to check stored procedures”

No. Stored procedures and triggers can contain dynamic SQL, second-order interpolation, or elevated privileges; inventories must cover them.

### “Parameterizing queries finishes the entire injection module”

No. OS commands, LDAP, XPath, templates, HTML/XSS, and prompt/tool injection have distinct sinks and defenses. This lesson focuses on verifying **query paths**, not certifying all injection surfaces.

## 24. Self-Assessment Questions

**Q1. How should “Queries parameterized” be understood in the production checklist?**

**A:** Not merely using one prepared statement. You must prove every in-scope query path keeps untrusted data as bound values, query structure is controlled by trusted code/allowlists, runtime drivers/ORMs use proper APIs, and release-linked test/review evidence exists.

**Q2. Which vulnerability does parameterization solve?**

**A:** It prevents untrusted **data values** from being interpreted as SQL syntax during query construction and execution. It does not automatically check business ranges, row-read permissions, or query cost.

**Q3. Do parameterized queries differ from server-side prepared statements?**

**A:** Execution mechanisms can differ; a driver may use server-side prepares, protocol binding, or emulation. What must be verified is that the contract handles bound values strictly as data and prevents them from altering query grammar in the actual version/config.

**Q4. Why can `PreparedStatement` still be misused?**

**A:** Developers might concatenate user input into the SQL string **before** calling `prepareStatement`. The statement is then prepared from already-contaminated source with no placeholder for that value.

**Q5. Why does parameterization not replace schema validation?**

**A:** Binding protects query grammar, whereas schema validation ensures valid type/format/size/range. A negative quantity can be bound safely in SQL yet still violate business rules.

**Q6. Why does parameterization not replace authorization?**

**A:** A `SELECT` with a bound `tenant_id` taken from a raw request can still read another tenant's data. Scope must come from or be verified against the authenticated actor and resource permissions.

**Q7. Which data values are typically bindable?**

**A:** Text, numbers, dates, UUIDs, binary values, booleans, and list elements via driver-supported APIs, using the driver's proper type adapters/placeholders.

**Q8. Why not use a value parameter to select a column name in `ORDER BY`?**

**A:** Placeholders represent data expressions and do not replace SQL identifier grammar. Use a finite allowlist mapping client enums to trusted column expressions or identifier builders.

**Q9. What is the safe approach for dynamic sort directions?**

**A:** Accept only finite enums like `asc`/`desc`, map them to trusted `ASC`/`DESC` server constants, and reject unknown values. Never concatenate raw direction text.

**Q10. Does a properly quoted identifier prove the user has permission to access that table?**

**A:** Not yet. Quoting addresses syntax, not resource authorization or tenant mapping. Even a valid table name can be forbidden for the actor.

**Q11. How does psycopg `%s` differ from Python string `%` formatting?**

**A:** The `%s` placeholder sits inside the SQL template while values pass separately via `cursor.execute(query, params)`. Python `%` formatting constructs a single string prior to `execute`, potentially splicing data into SQL source.

**Q12. In Node.js `node-postgres`, how should queries be passed?**

**A:** Use `client.query(SQL template, array of values)` per driver contract—e.g., `WHERE tenant_id = $1 AND status = $2` with `[trustedTenantId, validatedStatus]`. Never quote/concatenate values into SQL text.

**Q13. Does an ORM `findMany` using typed filters guarantee every query in the service is safe?**

**A:** No. Raw/native/unsafe methods, string fragments, stored procedures, migrations, and paths from other jobs still require review. ORM-safe APIs also depend on runtime schemas/authorization.

**Q14. Why can stored procedures still have SQL injection?**

**A:** Procedures can build dynamic SQL by concatenating raw arguments into statements. Binding at the outer callsite does not protect internal dynamic SQL; parameterization inside the procedure is required.

**Q15. When can dynamic SQL string composition be used?**

**A:** You may compose **trusted constant fragments** for business branches or allowlisted identifiers while keeping data values bound. Never concatenate untrusted values into grammar and never fall back to raw.

**Q16. How should a SQL `IN` list of N IDs be handled?**

**A:** Use array parameters/`ANY` if supported by the driver, or generate exactly N placeholders for a bounded list length and bind each ID. Never build raw comma-separated IDs from input.

**Q17. Why might binding NULL fail to return expected results?**

**A:** In standard SQL, `column = NULL` is not equivalent to `IS NULL`. The server needs a trusted query branch or expression matching business semantics.

**Q18. Are `LIKE` wildcards completely “cured” by parameter binding?**

**A:** Binding stops SQL grammar injection, yet `%`/`_` still affect pattern matching. For literal searches, escape wildcards per dialect, bind the pattern, and bound query cost.

**Q19. Can a parameterized query suffer DoS?**

**A:** Yes. Broad patterns, CPU-heavy regexes, large `OFFSET`s, huge lists, or missing indexes can cause resource exhaustion. Row/time/CPU/byte/rate budgets are needed.

**Q20. Why can NoSQL JSON input suffer injection despite `JSON.parse`?**

**A:** NoSQL queries are often expressed as objects with operator/stage grammar. Passing `req.body.filter` straight to the driver hands over query structure control; typed DTOs and server-owned builders are required.

**Q21. How should LDAP and XPath data-to-query boundaries be protected?**

**A:** LDAP uses filter-value escaping or safe APIs matching LDAP grammar (distinct from DN escaping); XPath/XQuery prefer variable binding/controlled expressions. Never substitute SQL escaping or HTML encoding.

**Q22. Can data from the database cause second-order injection?**

**A:** Yes. Stored user/partner text can be read later by workers/report jobs and concatenated into SQL source. Data stored in the DB does not become a trusted query template.

**Q23. Do GraphQL variables protect SQL inside resolvers?**

**A:** Not automatically. Resolvers must still use bound repository APIs, runtime schemas, and resource authorization. GraphQL variables separate values at the GraphQL layer, not backend SQL composition.

**Q24. Should an LLM agent be given a tool accepting raw SQL strings?**

**A:** Not in standard production workflows. Use typed query tools, server-owned query templates, bound values, actor/tenant authz, limits, and least-privilege DB roles. Special cases require dedicated sandboxes/capabilities and explicit approval.

**Q25. What evidence is stronger than sending one payload and seeing HTTP 400?**

**A:** Query-shape/parameter spies, integration tests on real drivers/DBs, structural allowlist reviews, stored procedure audits, and end-to-end side-effect/authorization tests. A 400 request may have been rejected before ever reaching the repository.

**Q26. When testing query shape, why still test valid inputs containing punctuation?**

**A:** They traverse the validator to the query execution path, proving punctuation binds as values rather than entering SQL source. Malformed inputs are often rejected early and never exercise the binder.

**Q27. Is a read-only DB role enough to skip parameterization?**

**A:** No. Read-only roles can still read sensitive data, query across tenants, or trigger resource exhaustion. Least privilege is defense in depth, not a replacement for safe queries.

**Q28. What should production telemetry record?**

**A:** Query IDs, literal-free structured shapes/fingerprints, parameter counts/types, durations, error classes, result counts, privacy-compliant actor/tenant metadata, and authorization outcomes. Keep full bind values/credentials/PII out of logs.

**Q29. If a safe query hurts performance, should you roll back to raw SQL?**

**A:** Never automatically. Optimize indexes/query plans/typed parameters, temporarily restrict the feature, or apply a safe hotfix; rollbacks must never reopen known SQL injection paths.

**Q30. When can the “Queries parameterized” control be marked PASS?**

**A:** When the query inventory is complete for the release, all high-risk query paths have evidence that values are bound, structural elements come from trusted grammar, drivers/ORMs/stored procedures behave accurately, authorization and resource limits are tested separately, CI/integration/E2E tests pass, owners/reviewers sign off, and no unreviewed exceptions pose unacceptable risk.

## Conclusion

**Queries parameterized** is neither a slogan, an anti-SQLi regex, nor the mere presence of a method named **`prepare`** in source code. It is a **verifiable invariant**: query grammar originates from trusted application structure, while untrusted data from browsers, APIs, partners, queues, stored records, or AI tool arguments passes **separately as bound values** through the appropriate driver/ORM.

In production, that invariant must be evaluated across **every query path**: direct SQL, ORM raw/native methods, dynamic `WHERE`/`ORDER BY`, stored procedures/triggers, reports, batch jobs, and other query engines such as NoSQL and LDAP/XPath with distinct grammars. Non-bindable parts like table/column identifiers must be chosen from allowlists or typed query builders, never raw user text.

Even with proper binding, a query can still violate **authorization, tenant scope, business state, query resource budgets, or output privacy**. Therefore, the release checklist must include inventories, code/driver reviews, integration tests, query-shape and side-effect oracles, safe logging, controlled rollout/rollback plans, and owner/evidence references. **Mark PASS only when protections are proven along the actual execution path and version deployed to production; never infer safety from frontend validation, a single test payload, an ORM name, or the absence of alerts.**
