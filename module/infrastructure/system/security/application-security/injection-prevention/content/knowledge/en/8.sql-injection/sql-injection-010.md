# SQL Injection via JSON: When API Data Turns into Query Syntax

JSON is a ubiquitous format for exchanging data among frontends, mobile apps, APIs, webhooks, partners, and message queues. A search request can carry customer names, order codes, statuses, date ranges, filters, and sort preferences as JSON. Once parsed, these values are frequently used to build database queries.

**SQL injection via JSON** occurs when an application passes a value or structural choice extracted from JSON into **SQL syntax** unsafely. Syntactically valid JSON does not imply the data inside is safe for SQL. A JSON parser cannot know whether the application will use a string as a value, column name, WHERE condition, JSONPath, or an arbitrary SQL snippet.

This lesson belongs to the **SQL injection** chapter of the injection prevention module. It focuses on the path **JSON → parsed data → query statement**, common pitfalls with SQL/JSONB, and combining parameter binding, structural allowlists, permission checks, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why using **application/json** or **JSON.parse** does not prevent SQL injection by itself.
- Spot where JSON values are concatenated into SQL, and where JSON keys/operators turn into identifiers or query structure.
- Use prepared statements and query builders to pass **values** separately from **SQL text**.
- Design search APIs with strict schemas, enums for sort/filter, count limits, and tenant-level authorization.
- Distinguish SQL injection from **JSONB**, **JSONPath**, **LIKE**, and **NoSQL query operator** abuse.
- Write meaningful tests for quoted inputs, mistyped fields, nested JSON, saved filters, and authorization flaws.

## 2. JSON Is a Data Format, Not a SQL Filter

A syntactically valid request:

~~~json
{
  "email": "customer@example.invalid",
  "statuses": ["paid", "pending"],
  "limit": 20,
  "includeArchived": false,
  "metadata": {
    "region": "south"
  }
}
~~~

The JSON parser processes braces, commas, escaped strings, and data types, returning corresponding objects/arrays/strings/numbers. In Express, **express.json()** typically places the result in **req.body**.

From there, at least three distinct languages/contexts come into play:

| Context | Interpreter | Syntax Elements | Required Controls |
| --- | --- | --- | --- |
| JSON | JSON parser | Objects, arrays, strings, JSON escapes | Standard parser, size limits, schema |
| SQL | Database SQL parser | SELECT, WHERE, JOIN, SQL quotes, ORDER BY | Bind parameters, fixed SQL text, identifier allowlist |
| Embedded sub-languages in values | LIKE, JSONPath, full-text search, filter DSL | Wildcards, operators, selectors, expressions | Separate grammar/allowlist, complexity limits |

JSON escaping only serves to represent strings inside JSON. Once parsed, an escaped single quote becomes an actual single quote; if concatenated into a SQL literal, the SQL parser can still interpret it as syntax.

### Example with Completely Valid Data

~~~json
{
  "customerName": "O'Reilly"
}
~~~

That customer name should not be rejected merely for having an apostrophe. A bug appears only if the developer puts that string into SQL via concatenation instead of binding it as a value.

**Rule:** Never classify input as safe based on JSON transport. Determine how each field is used at **its destination (sink)**.

## 3. Trust Boundary of JSON → SQL

~~~mermaid
flowchart TD
    A["HTTP, webhook, queue, stored JSON<br/>Untrusted source"] --> B["Body limit, JSON parser"]
    B --> C["Schema: fields, types, enums,<br/>ranges and depth"]
    C --> D["Authentication / authorization<br/>tenant, owner, role"]
    D --> E["Map structural choices<br/>via code allowlist"]
    E --> F["Static SQL or query builder<br/>parameter binding"]
    F --> G["Driver / database<br/>SQL parser"]
    G --> H["Bounded results with<br/>verified access control"]
~~~

A JSON field can cross multiple boundaries:

1. **Raw body → object:** Parse JSON, limit size, validate types and schema.
2. **Object → query structure:** Pick permitted fields, operators, sorts, joins, and aggregations.
3. **Value → SQL:** Use parameter binding; never interpolate values into SQL text.
4. **SQL → authorized data:** Ensure tenant/owner conditions cannot be broken by filters.
5. **Query data → downstream contexts:** HTML-encode when rendering; protect appropriately when passing to shells, templates, or LLMs.

If JSON is saved in the database and a worker uses it days later to build SQL, steps 2–4 **still apply**. Previously stored data never becomes trusted automatically.

## 4. Classic Bug: Concatenating JSON String Values into SQL

### 4.1. Vulnerable Code

~~~typescript
// Anti-pattern example; do not use in production.
app.post("/api/accounts/search", express.json(), async (req, res) => {
  const sql =
    "SELECT id, email FROM accounts WHERE email = '" +
    req.body.email +
    "'";

  const result = await db.query(sql);
  res.json(result.rows);
});
~~~

**req.body.email** can contain quotes or strings making the final SQL differ from intent. The SQL parser does not know which part the developer wrote and which part the client sent; it receives one concatenated SQL string.

### 4.2. Fixing with a Prepared Statement

~~~typescript
app.post("/api/accounts/search", express.json(), async (req, res) => {
  const email = req.body.email;

  if (typeof email !== "string" || email.length > 254) {
    return res.sendStatus(422);
  }

  const result = await db.query(
    "SELECT id, email FROM accounts WHERE email = $1",
    [email]
  );

  return res.json(result.rows);
});
~~~

This example uses PostgreSQL with the **pg** driver. **$1** represents a **value**, bound separately from SQL text. Quotes inside the email cannot terminate the SQL string literal.

This fix illustrates one defense; real applications also require authentication/authorization, body size limits, error controls, and anti-abuse measures on account-lookup endpoints.

### 4.3. Why Should You Not Escape Quotes Manually?

A quote-replacement function can miss contexts, dialects, encodings, data types, dynamic fragments, and other call paths. Banning quotes can also break valid data.

Distinguish:

- **JSON escaping:** ensures JSON parses cleanly.
- **SQL literal escaping:** depends on SQL syntax and database configuration.
- **Parameter binding:** tells the driver/database which part is a value, keeping query structure fixed.

**Parameter binding** is the preferred mechanism for all dynamic values at SQL sinks.

## 5. Object/Array JSON Data and Structural Control

Another bug arises when an API accepts an object and feeds it straight into a query builder or uses object keys to construct SQL.

Example request:

~~~json
{
  "filters": [
    {"field": "status", "operator": "eq", "value": "paid"},
    {"field": "amount", "operator": "gte", "value": 5000}
  ],
  "sort": "newest"
}
~~~

This can be a valid contract if the server supports only specific fields/operators. However, building SQL like this is unsafe:

~~~typescript
// Field, operator, and value are all allowed to dictate SQL syntax.
const condition =
  filter.field + " " + filter.operator + " '" + filter.value + "'";

const sql = "SELECT * FROM orders WHERE " + condition;
~~~

In this case, fixing only **filter.value** into a parameter is insufficient if **filter.field** and **filter.operator** remain client-defined. Standard SQL parameters represent **values**, and do not safely substitute table names, column names, or operators.

| JSON Element | Usage Site | Protection Method |
| --- | --- | --- |
| **"email"** | Comparison value | Type validation, bind parameter |
| **"limit"** | Row count cap | Bounded integer, API limit or bound value |
| **"sort"** | ORDER BY column/direction | Enum → fixed mapping |
| **"operator"** | =, >=, <=, LIKE | Enum valid per field type, mapped in code |
| **"table"**, **"join"** | Identifier/SQL structure | Prefer server-owned templates/queries |
| **"metadata"** | JSONB object | Serialize valid JSON and bind as jsonb type |
| **"jsonPath"** | JSONPath expression | Restricted path/grammar and permission checks |
| **"rawSql"** | SQL fragment | Never accept from client |

If an API expects **email as a string**, a payload **{"email":{"value":"x"}}** must be rejected by schema. Never implicitly coerce objects to strings and push them into SQL or hand raw objects to a query builder.

## 6. TypeScript/Express API: Safer JSON Order Search

Suppose a multi-tenant application has a PostgreSQL **orders** table with columns **id**, **tenant_id**, **status**, **created_at**, and **metadata jsonb**. The API lets users search by status, customer tier stored in JSONB, and creation date order.

Valid request:

~~~json
{
  "status": "paid",
  "customerTier": "premium",
  "sort": "newest",
  "page": 1,
  "pageSize": 20
}
~~~

Explicitly defined contract:

| Field | Type | Constraints |
| --- | --- | --- |
| status | Optional enum | pending, paid, cancelled |
| customerTier | Optional enum | standard, premium |
| sort | Enum | newest or oldest |
| page | JSON number | Integer 1–50 |
| pageSize | JSON number | Integer 1–100 |
| tenantId | Not accepted in body | Server obtains from identity/authorization |

~~~typescript
import express from "express";
import { Pool } from "pg";
import { z } from "zod";

const app = express();
const db = new Pool();

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  customerTier: z.enum(["standard", "premium"]).optional(),
  sort: z.enum(["newest", "oldest"]).default("newest"),
  page: z.number().int().min(1).max(50).default(1),
  pageSize: z.number().int().min(1).max(100).default(20)
}).strict();

// Every SQL fragment in the map is hardcoded by the developer.
const SORT_SQL = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC"
} as const;

// Assumes authn/authz middleware ran before the endpoint,
// verified the user, and placed a valid tenantId in res.locals.
app.post(
  "/api/orders/search",
  express.json({ limit: "16kb", strict: true }),
  async (req, res, next) => {
    const result = searchSchema.safeParse(req.body);
    if (!result.success) {
      return res.status(422).json({ error: "invalid_search_input" });
    }

    const tenantId = res.locals.tenantId as string | undefined;
    if (!tenantId) return res.sendStatus(401);

    const input = result.data;
    const offset = (input.page - 1) * input.pageSize;

    const metadataFilter = input.customerTier === undefined
      ? null
      : JSON.stringify({ customerTier: input.customerTier });

    const sql = [
      "SELECT id, status, created_at, metadata",
      "FROM orders",
      "WHERE tenant_id = $1",
      "AND ($2::text IS NULL OR status = $2)",
      "AND ($3::jsonb IS NULL OR metadata @> $3::jsonb)",
      "ORDER BY " + SORT_SQL[input.sort],
      "LIMIT $4 OFFSET $5"
    ].join("\n");

    try {
      const rows = await db.query(sql, [
        tenantId,
        input.status ?? null,
        metadataFilter,
        input.pageSize,
        offset
      ]);

      return res.json({
        page: input.page,
        pageSize: input.pageSize,
        items: rows.rows
      });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

### Why Does This Example Control Injection?

**Strict schema:** **.strict()** rejects unknown fields. There is no **whereSql**, **rawQuery**, **table**, or **sortColumn** from the body. **page/pageSize** are validated as integers in range.

**Authorization:** **tenantId** comes from authenticated context and is assumed to be a tenant the user may view. If users belong to multiple tenants, the server must verify the target tenant belongs to their authorized set. Never trust a client-declared **tenantId** field.

**Values:** **$1 ... $5** accept dynamic values. Clients cannot turn characters in status or metadata into SQL fragments.

**JSONB:** The application constructs **{ customerTier: ... }** itself from a validated enum. **JSON.stringify** produces JSON text, then the driver **binds** it as a **jsonb** value. The **@>** operator and metadata column name are predefined.

**Sorting:** **SORT_SQL[input.sort]** can pick only one of two fixed SQL constants because **sort** passed an enum check. This illustrates dynamically assembled SQL text where the dynamic element is code-owned structure, not arbitrary client values.

**Resources:** maximum offset under the contract is **4,900**. Database indexes, query timeouts, result caps, rate limits, and query plan monitoring are still needed. Patterns like **OR $n IS NULL** can affect query plans; under heavy load, build optional conditions with a builder from fixed branches.

**Scope:** The snippet omits authentication middleware, database tables, connection lifecycle, error handlers, or logging policies. It illustrates binding and structural allowlists, not a complete production service.

## 7. JSON.stringify Is Not a SQL Sanitizer

When preparing a JSONB value:

~~~typescript
const jsonText = JSON.stringify(req.body.metadata);

// Wrong: JSON text is concatenated directly into SQL syntax.
const badSql =
  "SELECT id FROM orders WHERE metadata = '" + jsonText + "'";

// Correct regarding parameterization:
const sql =
  "SELECT id FROM orders WHERE metadata = $1::jsonb";

await db.query(sql, [jsonText]);
~~~

**JSON.stringify** only converts objects to JSON text. It does not make text a safe SQL literal. The proper way is passing JSON text as a **bound value**.

Even with proper binding, if clients may submit arbitrary metadata objects, the application must check **allowed query keys**, value types, sizes, and business impact. Parameter binding protects SQL syntax; it does not decide which attributes users may filter by.

## 8. Building Dynamic Filters from JSON with Allowlists

A reporting application may need flexible conditions:

~~~json
{
  "filters": [
    {"field": "totalCents", "op": "gte", "value": 5000},
    {"field": "createdAt", "op": "lt", "value": "2026-12-01T00:00:00Z"}
  ]
}
~~~

Instead of accepting SQL fragments, the application defines **valid field/operator/value-type tuples**:

~~~typescript
import { z } from "zod";

const amountFilter = z.object({
  field: z.literal("totalCents"),
  op: z.enum(["gte", "lte"]),
  value: z.number().int().min(0).max(1_000_000_000)
}).strict();

const timeFilter = z.object({
  field: z.literal("createdAt"),
  op: z.enum(["gte", "lt"]),
  value: z.string().datetime({ offset: true })
}).strict();

const filterSchema = z.discriminatedUnion("field", [
  amountFilter,
  timeFilter
]);

const filtersSchema = z.object({
  filters: z.array(filterSchema).max(5)
}).strict();
~~~

After parsing, code maps operators and columns itself:

~~~typescript
const SQL_OPERATOR = {
  gte: ">=",
  lte: "<=",
  lt: "<"
} as const;

// query is created by the server with a tenant condition from identity.
for (const filter of parsed.filters) {
  if (filter.field === "totalCents") {
    query.andWhere(
      "total_cents",
      SQL_OPERATOR[filter.op],
      filter.value
    );
  } else {
    query.andWhere(
      "created_at",
      SQL_OPERATOR[filter.op],
      filter.value
    );
  }
}
~~~

The example uses a query builder API with value binding. **query** must be initialized by the application, never from the request. If nested AND/OR logic is needed, use an expression tree with server-defined **node types, operators, depth, total node count, and grouping rules**.

### Wrong AND/OR Grouping Can Break Authorization Constraints

~~~sql
-- Wrong: the pending branch can bypass tenant restriction.
WHERE tenant_id = $1 AND status = 'paid' OR status = 'pending';

-- Right:
WHERE tenant_id = $1
  AND (status = 'paid' OR status = 'pending');
~~~

Both queries above may have zero SQL injection, yet the first risks **authorization bypass**. The query builder must parenthesize and apply tenant/owner constraints across the entire filter tree.

## 9. JSONB in PostgreSQL: JSON Values, Keys, and Paths

PostgreSQL provides **json/jsonb** types alongside operators like **@>**, **->**, **->>**, and **#>>**. They add flexibility, yet applications must separate **JSON values** from **path structures, selectors, and SQL expressions**.

### 9.1. JSONB Value Binding

~~~sql
SELECT id
FROM orders
WHERE tenant_id = $1
  AND metadata @> $2::jsonb;
~~~

Backend passes:

~~~typescript
const jsonPredicate = JSON.stringify({
  customerTier: validatedTier
});

await db.query(sql, [
  authenticatedTenantId,
  jsonPredicate
]);
~~~

This uses JSONB as a **bound value**, while column name and operator remain fixed SQL text. Continue enforcing permission to filter by **customerTier** and monitoring JSONB query performance.

### 9.2. Client-Supplied JSONB Keys

Wrong pattern:

~~~typescript
// Unsafe: jsonKey is concatenated into a SQL fragment.
const sql =
  "SELECT id FROM orders WHERE metadata->>'" +
  req.body.jsonKey +
  "' = $1";
~~~

The solution maps business choices to allowed keys, or uses an API taking path as a value where appropriate:

~~~typescript
const JSON_KEYS = {
  tier: "customerTier",
  region: "region"
} as const;

// key passed enum check ("tier" | "region").
const pathSegments = [JSON_KEYS[validatedKey]];

const sql = [
  "SELECT id FROM orders",
  "WHERE tenant_id = $1",
  "AND metadata #>> $2::text[] = $3"
].join("\n");

await db.query(sql, [
  authenticatedTenantId,
  pathSegments,
  validatedValue
]);
~~~

In PostgreSQL, **#>>** takes a **text[]** path operand. Here segments are bound as values rather than concatenated into SQL text. Allowlists remain necessary so clients cannot filter sensitive attributes or run queries outside the intended use case.

### 9.3. JSONPath Has Its Own Grammar

The **jsonb_path_exists** function and **jsonpath** type allow conditional expressions over JSON. If clients can submit arbitrary JSONPath strings, the system may avoid SQL string injection by binding that string while still delegating interpretation of a **secondary expression language** outside policy.

Example where the application owns JSONPath and binds variable values:

~~~sql
SELECT id
FROM orders
WHERE tenant_id = $1
  AND jsonb_path_exists(
    metadata,
    '$.riskScore ? (@ >= $minScore)'::jsonpath,
    jsonb_build_object('minScore', to_jsonb($2::numeric))
  );
~~~

The backend must validate **minScore** as numeric within range, check authorization to filter by **riskScore**, and enforce query limits. If multiple paths must be selectable, map enums to static JSONPath expressions or design a constrained sub-grammar.

Distinguish clearly:

- **SQL injection:** Injecting data into SQL text so the SQL parser treats it as syntax.
- **JSONPath expression abuse:** User controlling a JSONPath expression evaluated by the database, potentially altering query scope/cost even when the JSONPath string is bound as a SQL value.

Never use one shared escape function for SQL strings, SQL identifiers, JSON text, and JSONPath. Each language has distinct semantics.

## 10. Other Contexts: MySQL, SQL Server, ORMs, and Stored Procedures

| Technology | Points of Attention | Defense |
| --- | --- | --- |
| PostgreSQL jsonb | Keys/paths, **@>**, JSONPath | Bind JSON values, allowlist keys/paths |
| MySQL JSON functions | JSON paths and comparison values | Parameter binding; never concatenate raw client paths/SQL |
| SQL Server JSON functions | JSON_VALUE, OPENJSON, path expressions | Validate paths/columns and permissions; bind values per driver |
| Query builders/ORMs | Raw fragments, literal expressions, dynamic column names | Structured APIs, map identifiers/operators |
| Stored procedures | Procedures building dynamic SQL from JSON input | Parameterize inside the procedure; never concatenate dynamic SQL strings |
| Reporting systems | Saved JSON filters/metrics | Revalidate and compile through a controlled DSL |

**A prepared statement at the API layer cannot fix unsafe dynamic SQL constructed inside a stored procedure.** Likewise, using an ORM does not mean all **raw query** paths are safe.

~~~typescript
// Wrong: ORM raw query still accepts manually concatenated SQL text.
db.raw(
  "SELECT * FROM orders WHERE external_id = '" +
  body.orderId + "'"
);

// Right: fixed SQL and bound value.
db.raw(
  "SELECT * FROM orders WHERE external_id = ?",
  [validatedOrderId]
);
~~~

Table/column names cannot be parameterized like values in standard ways. When dynamic identifiers are needed, use **allowlists** and the library's identifier-quoting API, while assessing authorization on selectable fields.

## 11. Distinguishing SQL Injection via JSON from NoSQL Injection

JSON is also a common request format for MongoDB and NoSQL engines. A payload such as:

~~~json
{
  "email": {
    "$ne": null
  }
}
~~~

can be dangerous if the backend passes the raw **email** object as a MongoDB condition, because **$ne** is a NoSQL query language operator. That is **NoSQL injection**, not automatically SQL injection.

In SQL, a JSON object poses a risk when code **converts the object into a SQL string/expression improperly**, or turns its keys/operators into query structure. Regardless of database, defenses share common themes: strictly typed schemas, structural allowlists, and safe sink APIs.

Do not label every unusual JSON object as SQL injection; specify **which language untrusted data ended up controlling**.

## 12. Parser Differentials, Type Coercion, and Nested JSON Data

### 12.1. Duplicate JSON Keys

A request can carry duplicate keys:

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

Many parsers retain the last value; other tiers such as gateways, WAFs, frameworks, or downstream services may behave differently. If validation inspects one value while execution sees another, permissions and queries can diverge.

If the contract forbids duplicate keys, use a parser or detector capable of rejecting them on raw input. Standard JavaScript **JSON.parse** does not throw on duplicate keys.

A client-sent **role** field also never proves authorization even when JSON syntax is valid. Roles/tenants must come from verified identity and server data.

### 12.2. Loose Type Coercion

~~~javascript
Number("")        // 0
Number("0x10")    // 16
parseInt("12abc")  // 12
~~~

If the API expects a JSON number, never silently accept strings and coerce via permissive functions. Type and range mismatches can turn **LIMIT**, **OFFSET**, monetary amounts, or IDs into unexpected values.

Validate finite numbers, integers/safe integers, min/max bounds, decimal precision, or BigInt when business rules demand them. Standard JSON does not directly represent NaN/Infinity, yet such values can arise from other sources or intermediate calculations.

### 12.3. Unicode and Multi-Layer Decoding

A string can be encoded with JSON Unicode escapes; after parsing, the application receives the actual characters. Never let validation inspect the raw text while SQL consumes a differently decoded string.

If receiving JSON inside a JSON string (double-encoded JSON), establish an explicit contract allowing a second parse. Never automatically parse or decode multiple times to "clean" input, because every transformation can change meaning.

### 12.4. Depth and Total Element Count

A request can contain thousands of conditions, nested arrays, or very long strings. Body size limits at ingress are insufficient if small payloads still trigger hugely expensive queries. Limit filter counts, depth, total nodes, processing time, row counts, timeouts, and rate limits.

Range limits mitigate resource risks; they **do not replace parameter binding**. Even a short string can carry meaningful SQL characters.

## 13. Second-Order SQL Injection via Stored JSON

Scenario:

1. A user saves a JSON report configuration in the database using a prepared statement.
2. A scheduled worker reads **sortExpression** or **whereSql** from that record.
3. The worker concatenates that field into a SQL statement to generate the report.

A safe initial write **does not protect** subsequent SQL construction. This is **second-order injection**: untrusted data is stored as a value and later interpreted as query code.

Store business selections instead:

~~~json
{
  "reportType": "orders_by_status",
  "sort": "newest",
  "filters": {
    "statuses": ["paid", "pending"]
  }
}
~~~

The worker must:

1. Validate schema/version of the saved JSON against the current contract.
2. Map **reportType/sort** to code-owned query templates.
3. Bind filter values.
4. Re-verify permissions of the report owner or executing principal.
5. Limit row counts, timeouts, database privileges, and side effects.

A record in a database, queue, or internal system **never turns itself into trusted SQL structure**.

## 14. Layered Defense for JSON APIs

| Layer | Responsibility | Controls |
| --- | --- | --- |
| Ingress | Protect resources/protocol | Body limits, Content-Type, rate limits, timeouts |
| Parser | Consistent decoding | Standard parser, duplicate key policy, depth limits |
| Schema | Maintain data contract | Strict fields, types, enums, ranges, max array lengths |
| Authorization | Restrict resources and actions | Identity, tenant, owner, role/scope |
| Structural allowlist | Keep clients from dictating grammar | Field/operator/sort/JSON key/path mappings |
| SQL sink | Separate data from syntax | Prepared statements, driver binding, safe builders |
| Database | Preserve invariants/limit blast radius | Least-privilege roles, constraints, RLS if appropriate |
| Operations | Detect and contain incidents | Query timeouts, metrics, structured logging |
| Downstream | Prevent second-order injection | Revalidate saved JSON at consumers |

Logs should record request IDs, verified identities, schema error codes, query timing, and processing statuses; avoid logging raw JSON with tokens or PII without explicit policy. Return structured errors such as **400/422** for invalid inputs; verify permissions separately and avoid exposing SQL text, connection info, or stack traces.

A query free of SQL injection can still disclose data when missing tenant filters, misgrouping AND/OR logic, or running under an overly privileged DB account. All layers above must operate together.

## 15. Testing SQL Injection via JSON

### 15.1. Input and Structure Test Matrix

| Category | Test Input/Action | Expected Outcome |
| --- | --- | --- |
| String with apostrophe | **email = "O'Reilly@example.invalid"** | Searched as data, does not alter SQL syntax |
| Wrong type | **email** as object/array | Rejected by schema |
| Numeric string | **pageSize = "20"** | Rejected if contract requires number |
| Out-of-range number | **pageSize = -1** or huge value | Rejected before querying |
| Unknown field | **rawSql**, **whereSql**, **table** | Rejected by schema |
| Sort outside enum | **sort = "internal_secret"** | Never builds ORDER BY from client |
| Unknown operator | **op = "raw"** | Rejected |
| JSONB value | **customerTier = "premium"** | Bound JSONB, filters only allowed keys |
| Sensitive JSON key | **jsonKey = "internalToken"** | Blocked by allowlist and permissions |
| Arbitrary JSONPath | Unpublished expression | Never becomes an allowed query |
| Multi-branch OR | Status paid/pending | Tenant restriction applies to every branch |
| Cross-tenant | Tenant A user queries Tenant B ID | Returns no Tenant B data |
| Duplicate keys | JSON containing same key twice | Handled per parser policy |
| Deeply nested filters | Many levels or many elements | Blocked by resource quotas |
| Saved report | JSON with previously saved fragment | Revalidated and never executes raw fragment |
| Driver/database error | Valid JSON yet query fails on one branch | Error handled without exposing internal info |

### 15.2. Inspecting SQL Text and Bindings

With query builders that expose compiled statements:

~~~typescript
const unusualEmail = "O'Reilly@example.invalid";

const query = db("accounts")
  .select("id")
  .where("tenant_id", authenticatedTenantId)
  .andWhere("email", unusualEmail);

const compiled = query.toSQL();

expect(compiled.bindings).toContain(unusualEmail);
~~~

This test verifies that the email enters bindings. Still, also test **SQL structure, tenant conditions, AND/OR grouping, and actual outcomes**. Not seeing input in SQL text alone does not prove authorization is right or the query is cheap.

### 15.3. Testing Real Impact

When requests are rejected, verify no side effects occur: no reading other tenants' data, no unauthorized writes/deletes, no runaway queries, and no log corruption. When requests are valid, verify Unicode strings, quotes, and special characters are stored/searched accurately as data.

You can combine property-based/fuzz testing to generate JSON with strings, numbers, nulls, objects, arrays, duplicate keys, and nested structures. Property to prove: **every accepted request produces only query structures in the defined set, with bound values and intact authorization conditions**.

## 16. Review Checklist

- [ ] Limits enforced on body size, processing time, element counts, and JSON depth.
- [ ] JSON parsed consistently; explicit policy for duplicate keys and unknown fields.
- [ ] Schema validates exact string/number/object/array types, enums, and ranges.
- [ ] Neither JSON input nor `JSON.stringify` output is concatenated into SQL text.
- [ ] All dynamic values pass through prepared statements/parameter binding.
- [ ] Identifiers, operators, sorts, joins, and groups/aggregates come strictly from allowlists.
- [ ] JSONB keys/paths and JSONPath expressions are restricted by use case and authorization.
- [ ] Arbitrary filter objects are never passed directly into raw SQL or dynamic queries.
- [ ] Tenant/owner conditions and field-level permissions apply across every branch.
- [ ] Pagination, query timeouts, database privileges, and resource monitoring are configured.
- [ ] Stored JSON, webhooks, and queue consumers revalidate at the sink.
- [ ] Tests cover valid special strings, wrong types, out-of-enum sorts, cross-tenant access, and second-order injection.

## 17. Self-Assessment Questions

**Question 1.** A JSON request parses cleanly and carries **Content-Type: application/json**. Does that prevent SQL injection?

**Answer:** No. The JSON parser only validates JSON syntax. SQL injection happens when the application places parsed data into SQL text instead of binding values.

**Question 2.** An API receives customer name **O'Reilly**. Should apostrophes be banned to prevent injection?

**Answer:** No. Names with apostrophes can be valid. Validate type/length and use prepared statements to preserve data semantics.

**Question 3.** An API passes **"created_at DESC"** into parameter **ORDER BY $1**. Why cannot it act as a column and sort direction?

**Answer:** Standard parameters are values, not SQL identifiers/keywords. Map a sort enum to code-owned fixed SQL fragments.

**Question 4.** **JSON.stringify** serialized metadata into JSON text. Can that JSON text be concatenated into a SQL string?

**Answer:** No. JSON serialization does not protect SQL grammar. Bind JSON text as a value, such as **$1::jsonb** in PostgreSQL.

**Question 5.** JSONPath is bound via a SQL parameter. Why must JSONPath permissions and grammar still be checked?

**Answer:** Binding can stop SQL syntax breakage, yet JSONPath expressions remain a language with its own selectors and operators. It could filter sensitive attributes or trigger work beyond business scope.

**Question 6.** Prepared statements are used properly, yet **OR** causes the tenant condition to apply to only one branch. Is the application safe?

**Answer:** No. That is a logic/authorization flaw. Parenthesize and test so tenant restrictions govern the entire filter tree.

**Question 7.** A saved report in the database holds **whereSql**. Since the report was saved via a prepared statement, can a worker concatenate that field into SQL?

**Answer:** No. That can cause second-order SQL injection. The worker must revalidate saved JSON and build queries from permitted options while binding values.

**Question 8.** Why should **{"email":{"$ne":null}}** not automatically be called SQL injection?

**Answer:** **$ne** is a common operator in NoSQL query languages. Exact risk depends on the sink: passing the object straight to a MongoDB filter may be NoSQL injection; misbuilding SQL text from JSON would be SQL injection. Specify clearly which language is controlled.

## Conclusion

**SQL injection via JSON is the flaw of turning untrusted data from an interchange format into SQL syntax.** JSON parsers and schemas enforce data contracts; prepared statements separate values from SQL text; structural allowlists govern identifiers, operators, sorts, and expressions; authorization ensures proper tenant and resource access. When APIs use JSONB, JSONPath, dynamic filters, or stored JSON, inspect expression languages, data provenance, and resource bounds at every point of use.
