# Structural Allowlisting: Controlling Which Syntax External Data May Select

When an application receives data to build a query, invoke a program, render a template, or delegate work to an AI agent, injection risk often arises at the step where **external data is interpreted as part of the execution structure**. A user may be permitted to supply a customer name to search for, yet that does not mean they may decide the SQL table name, NoSQL operator, shell command, or tool that an agent can call.

**Structural allowlisting** is the principle of **predefining valid syntactic components, execution branches, and operation combinations**, and then letting untrusted data select only from that controlled set. The application builds the final structure itself; input acts solely as **values** or **selection keys** mapped through explicit rules.

Within injection prevention, this principle complements **query parameterization**, **output encoding**, **safe parsers**, **authorization**, and **the principle of least privilege**. Structural allowlisting cannot replace those controls: even a value belonging to an allowed set must still be handled according to context.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **value allowlisting**, **structural allowlisting**, and **authorization checks**.
- Identify which fields in data can determine **tables, columns, operators, functions, branches, templates, or actions**.
- Design APIs that accept **enums or typed data models** rather than arbitrary SQL fragments, shell commands, or expressions.
- Construct dynamic queries safely using **schemas, allowlist mappings, and parameter binding**, even with filters, sorting, pagination, and multiple operators.
- Apply corresponding principles to NoSQL, OS commands, LDAP/XPath, templates, HTML, and AI agents.
- Test valid inputs, prohibited structures, unauthorized combinations, and paths where data is interpreted in a later step.

## 2. What does structural allowlisting actually control?

Consider an order search API. The client might send:

~~~json
{
  "status": "paid",
  "sort": "newest",
  "limit": 20
}
~~~

The application decides:

- **status** is a value for the fixed column **status**;
- **sort = newest** maps to the predefined **ORDER BY created_at DESC**;
- **limit** is an integer within the allowed range, passed via parameter binding or the corresponding query builder API;
- **tenant_id** comes from the authenticated identity, not from client-declared JSON.

The client **must not** send:

~~~json
{
  "whereSql": "1=1",
  "sortExpression": "any SQL expression",
  "table": "arbitrary_table",
  "join": "arbitrary_relation"
}
~~~

This is the core distinction: the client is allowed to **choose a feature**, while the application is responsible for defining the **execution structure of that feature**.

### 2.1. Three commonly confused layers

| Layer | Examples | Security question | Control mechanism |
| --- | --- | --- | --- |
| **Value** | Email, order code, amount | Does the data have the right type and value range? | Schema, range limits, parameterization/encoding |
| **Structure** | Column name, operator, sort direction, command, template | Which syntactic components or branches are allowed to exist? | Enums, allowlists, code-built expression trees |
| **Permission** | Tenant, document owner, role, write-capable tool | Which resources is this principal authorized to act upon? | Authentication, authorization, least privilege |

A valid SQL structure can still read the wrong tenant if permission checks are missing. A schema-valid value can still contain quotes and must be bound in SQL. And a properly quoted list of column names still does not prove the user is authorized to access all of those columns.

### 2.2. How an allowlist differs from a blacklist

A **blacklist** looks for and blocks segments deemed dangerous, such as SQL keyword strings, semicolons, or **../**. Blocklists typically fail to cover all encoding variants, syntaxes, and ways parsers interpret data.

**Structural allowlisting** starts from **the business capabilities actually needed**. For example, a report only supports three sort options:

| Client choice | Server-chosen column | Direction |
| --- | --- | --- |
| **newest** | **created_at** | **DESC** |
| **oldest** | **created_at** | **ASC** |
| **amount_high** | **total_cents** | **DESC** |

There is no valid path for the client to supply a new column name or arbitrary SQL direction. If a new feature is needed, developers must explicitly extend the API contract, mapping code, and tests.

Allowlisting does not necessarily require rejecting every unusual character in **values**. A customer name containing an apostrophe or Unicode characters can be completely valid; it simply must enter the sink as **data**.

## 3. Trust boundaries: where data becomes structure

~~~mermaid
flowchart TD
  A["Untrusted input<br/>HTTP, file, queue, partner, previously stored content"] --> B["Resource limits and parsing"]
  B --> C["Schema: fields, types, enums, ranges, depth"]
  C --> D["Authorization and business state checks"]
  D --> E["Map valid choices<br/>to application-defined structures"]
  E --> F["Query tree / API call / template<br/>accepts no arbitrary command code"]
  F --> G["Values bound or encoded<br/>according to context"]
  G --> H["SQL / NoSQL / OS / HTML / LLM tools"]
  H --> I["Privilege and resource limits at the sink"]
~~~

**What to check during review:** can input only alter **values or published choices**, or can it inject part of the *target language* into the final structure?

Dangerous fields often carry names like **query**, **expression**, **raw**, **script**, **predicate**, **sortBy**, **filter**, **template**, **command**, **toolName**, or **path**. A field's name does not determine safety; inspect how it is **parsed, mapped, and used**.

In practice, multiple consecutive boundaries may exist: a filter saved in the database today may be fetched by a worker and concatenated into an SQL query tomorrow. A record already residing in the database does not make it trusted syntax. This is a form of **second-order injection**.

## 4. Designing structural allowlists step by step

### 4.1. Step 1: List the business choices that need support

Instead of designing an endpoint accepting an **arbitrary query**, define concrete operations:

- Users can filter orders by **status** and **createdAt**.
- Users can choose sorting **newest**, **oldest**, **amount_high**.
- Users can request up to **100** results.
- The system always applies a **tenant** condition from the authenticated identity.
- Only appropriate roles can view sensitive fields.

A useful specification describes the **input, type, value domain, generated structure, maximum cost, and permissions** for each option. This creates a clear boundary for testing and review.

### 4.2. Step 2: Use typed schemas and reject out-of-contract structures

Replace a free-form filter object with a strict schema:

~~~typescript
import { z } from "zod";

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  sort: z.enum(["newest", "oldest", "amount_high"])
    .default("newest"),
  limit: z.number().int().min(1).max(100).default(20)
}).strict();
~~~

**.strict()** rejects undeclared fields such as **rawWhere** or **tenantId**. It does not by itself guarantee that every JSON parser rejects duplicate keys or that every library is safe against prototype pollution; those risks must be addressed at the parsing and object-handling layers.

Another API might choose a policy of ignoring unknown fields for compatibility; if so, ensure **ignored fields are never forwarded to anything with syntax-interpretation authority**. When security and authorization are involved, schemas that reject out-of-contract fields are usually easier to verify.

### 4.3. Step 3: Map enums to fixed structures

~~~typescript
const SORT_RULES = {
  newest: { column: "created_at", direction: "desc" },
  oldest: { column: "created_at", direction: "asc" },
  amount_high: { column: "total_cents", direction: "desc" }
} as const;
~~~

The **sort** value is used solely to select an entry in the map after passing the schema. Column names and sort directions are stored directly in code; the client never sends them as SQL fragments.

Do not conflate two tasks:

1. **Identifier quoting** helps a library escape column names properly per SQL grammar.
2. **Structural allowlisting** defines exactly which columns the application permits in this feature.

A properly quoted column name can still be an invalid business choice or expose unauthorized information.

### 4.4. Step 4: Bind values separately

Values such as **status**, order codes, or monetary ranges are passed through prepared statement / query builder APIs. Most SQL parameter placeholders represent **values**, and cannot arbitrarily replace table names, column names, operators, or an entire **ORDER BY** clause.

~~~sql
-- Right direction: fixed column names, bound values.
SELECT id, status
FROM orders
WHERE tenant_id = $1 AND status = $2;

-- Do not use $1 as a dynamic identifier for ORDER BY.
SELECT id FROM orders ORDER BY $1;
~~~

Even when an application uses a query builder, raw SQL fragments concatenated from input remain a dangerous path. Structure must be owned by the application; values must be bound per the API in use.

### 4.5. Step 5: Check permissions independently of structure

A request choosing **amount_high** may be structurally valid while the caller is not permitted to view monetary amounts. A valid **orderId** can still belong to another tenant. Therefore:

- Identity and tenant must be derived from verified credentials/sessions and server data.
- Each operation and data field may require separate role/scope checks.
- Client-chosen filters must be combined with server-determined authorization filters.
- Options expanding reports/aggregations may require quotas and cost limits.

### 4.6. Step 6: Limit structural complexity

Even individual components on an allowlist can be abused if the client can combine them **without limits**. Control condition count, depth, OR/AND branching, joins, total elements, total bytes, result row count, and execution time.

For example, 100 individual filters may each be valid, yet combining them into hundreds of OR branches can create a very resource-intensive query. The **permitted grammar** must govern **how components combine**, not merely the list of valid keywords.

## 5. TypeScript example: query builder with allowlists for filters and sorting

This illustrative example uses **Zod** for validation, **Knex** to build PostgreSQL SQL, and an authenticated user context. Request data can choose two filter types—**createdAt** or **totalCents**—with corresponding operators. Every option is predefined and the application constructs the query itself.

### 5.1. Input contract

~~~json
{
  "status": "paid",
  "sort": "amount_high",
  "limit": 20,
  "filters": [
    {"field": "totalCents", "operator": "gte", "value": 5000},
    {"field": "createdAt", "operator": "lt", "value": "2026-12-01T00:00:00Z"}
  ]
}
~~~

No field accepts free-form SQL. The API permits at most **5 filters**. This is an illustrative threshold; real systems must tune it according to data and query capacity.

### 5.2. Schema and structural mapping

~~~typescript
import type { Knex } from "knex";
import { z } from "zod";

const amountFilter = z.object({
  field: z.literal("totalCents"),
  operator: z.enum(["gte", "lte"]),
  value: z.number().int().min(0).max(1_000_000_000)
}).strict();

const timeFilter = z.object({
  field: z.literal("createdAt"),
  operator: z.enum(["gte", "lt"]),
  value: z.string().datetime({ offset: true })
}).strict();

const filterSchema = z.discriminatedUnion("field", [
  amountFilter,
  timeFilter
]);

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  sort: z.enum(["newest", "oldest", "amount_high"])
    .default("newest"),
  limit: z.number().int().min(1).max(100).default(20),
  filters: z.array(filterSchema).max(5).default([])
}).strict();

const SORT_RULES = {
  newest: { column: "created_at", direction: "desc" },
  oldest: { column: "created_at", direction: "asc" },
  amount_high: { column: "total_cents", direction: "desc" }
} as const;

const COMPARISON = {
  gte: ">=",
  lte: "<=",
  lt: "<"
} as const;
~~~

The **discriminatedUnion** forces each **field** value to pair with its matching operator set and data type. **totalCents** cannot be compared using an arbitrary client-sent operator; **createdAt** is required to be a timestamp with an offset.

### 5.3. Building the query via code-controlled branches

~~~typescript
export function buildOrderQuery(
  db: Knex,
  authenticatedTenantId: string,
  requestBody: unknown
) {
  const input = searchSchema.parse(requestBody);

  const query = db("orders")
    .select("id", "status", "total_cents", "created_at")
    .where("tenant_id", authenticatedTenantId);

  if (input.status !== undefined) {
    query.andWhere("status", input.status);
  }

  for (const filter of input.filters) {
    if (filter.field === "totalCents") {
      const operator = COMPARISON[filter.operator];
      query.andWhere("total_cents", operator, filter.value);
    } else {
      const operator = COMPARISON[filter.operator];
      query.andWhere("created_at", operator, filter.value);
    }
  }

  const sortRule = SORT_RULES[input.sort];

  return query
    .orderBy(sortRule.column, sortRule.direction)
    .orderBy("id", "asc")
    .limit(input.limit);
}
~~~

**Points to analyze:**

1. The client supplies only schema-accepted tokens: **totalCents**, **createdAt**, **gte**, **lte**, **lt**, **newest**, **oldest**, **amount_high**.
2. Actual column names **total_cents** and **created_at** come from code. SQL operators **>=**, **<=**, **<** also come from a fixed map.
3. The input **value** is passed as a value by the query builder; it is not concatenated into an SQL string.
4. The **tenant_id** condition is a fixed part generated by the server. The caller must obtain **authenticatedTenantId** from the authenticated context and verify permissions for that tenant.
5. The query supports only published filters, at most 5 filters, and at most 100 rows. The database layer still needs indexes, timeouts, and least privilege.
6. Secondary sorting by **id** ensures stable ordering when multiple rows share the same sort value.
7. This is an example of structural allowlist design; authentication, granular authorization checks, transactions, database schemas, logging, and error responses must be added in a real system.

### 5.4. What if multiple OR/AND groups are needed?

Do not accept free-form condition strings like **"A OR B AND C"**. Design a **typed expression tree** with specific nodes and limits:

~~~text
FilterNode:
  - Comparison(field, operator, scalarValue)
  - And(children: 1..5)
  - Or(children: 1..3)

Limits:
  depth <= 3
  totalNodes <= 20
  field/operator from allowlist
  each value conforms to the field's schema
~~~

The parser must count depth and total nodes while constructing the tree. When compiling to SQL, the application adds parentheses itself and enforces the tenant condition outside the entire filter tree. Avoid letting an **OR** branch escape the tenant constraint:

~~~sql
-- Logic authorization error:
WHERE tenant_id = $1 AND status = 'paid' OR status = 'pending';

-- Correct grouping:
WHERE tenant_id = $1
  AND (status = 'paid' OR status = 'pending');
~~~

Neither query may have SQL injection, yet the first allows the **status = pending** branch to escape the tenant constraint due to operator precedence. **Structural allowlisting must protect the validity of the logic tree as well.**

## 6. SQL structures requiring dedicated allowlists

| Structural position | Common input | Design approach |
| --- | --- | --- |
| **ORDER BY** | Column name, ASC/DESC | Map enum to fixed column/direction pair |
| **SELECT** | List of returned fields | Map view/report type to permitted column set |
| **WHERE operator** | =, <, >, LIKE, IN | Operator enum per field type |
| **JOIN** | Table relationships | Fixed query templates; never accept free-form table/join expressions |
| **GROUP BY** | Group by date, status | Group enum mapped to predefined expressions |
| **Aggregate** | COUNT, SUM, AVG | Metric enum mapped to server-owned queries |
| **JSON path** | JSON property name or path expression | Allowlist keys/paths; bind values via API |
| **Table/schema** | Runtime-selected table name | Prefer dedicated use cases; map logical name to fixed identifier |
| **Full-text search mode** | Query operators and search language | Parse grammar or choose literal text processing functions |
| **LIMIT/OFFSET** | Page size, current page | Integers with range checks and appropriate bind/driver mechanisms |

**Dynamic table/column names:** SQL parameter placeholders typically do not represent identifiers. You may use the query builder/driver's identifier-quoting API, but only after **mapping from a permitted set of identifiers**. Quoting prevents syntax breakage; allowlisting determines valid business choices.

### 6.1. LIKE/ILIKE and wildcards

A safely bound input can still control the **semantics** of a LIKE pattern through **%** or **_** characters. If the API performs literal string search, escape wildcards using a defined escape character in SQL. If the API allows users to write wildcard patterns, document this clearly and limit length and query cost.

This illustrates two distinct layers:

- **Parameter binding:** the string does not become SQL syntax.
- **Grammar/meaning control:** the application decides whether characters are allowed to carry wildcard meaning.

### 6.2. SQL functions, raw expressions, and report DSLs

A dashboard allowing **metric=total_revenue** can map it to **SUM(total_cents)**. Never let clients send raw **SUM(...)** strings or arbitrary SQL expressions.

If a product must support a custom query language (DSL), define a small grammar, parser, AST, depth/node limits, type checks, field-level authorization, and a compiler targeting parameterized SQL APIs. **Relabeling an SQL fragment as a DSL does not make it safe.**

## 7. NoSQL: allowlist operators and filter structures

NoSQL injection can happen when clients can send objects as filters, updates, or aggregation pipelines. Unlike SQL string interpolation, malicious data here can be **a valid object** containing operators with special meaning.

Illustrative payload:

~~~json
{
  "email": {"$ne": null}
}
~~~

If the API expects **email to be a string** yet passes the whole object into a filter, the **$ne** structure can alter the query condition. The system must not rely on the object being valid JSON.

Safer example with MongoDB:

~~~typescript
const inputSchema = z.object({
  email: z.string().email(),
  status: z.enum(["active", "suspended"]).optional()
}).strict();

const input = inputSchema.parse(requestBody);

const filter = {
  tenantId: authenticatedTenantId,
  email: input.email,
  ...(input.status ? { status: input.status } : {})
};

const accounts = await collection
  .find(filter)
  .limit(50)
  .toArray();
~~~

Here:

- Filter field names **tenantId**, **email**, **status** are determined by code.
- Email is forced by schema to be a **string**; the client cannot put a NoSQL operator into this field as an object.
- Tenant comes from the authenticated identity.
- The query has a result limit; permission and performance policies must still be enforced.

For updates, build a **$set** object yourself containing only allowed fields instead of passing the whole request into the update operation. For aggregation pipelines, predefine each stage and accepted parameters; do not allow clients to arbitrarily send **$lookup**, **$project**, **$where**, or other operators unless required by business logic.

**Note:** Defenses must match the exact database/driver. Object mapping, document validation, update modifiers, query selectors, and serialization in each NoSQL system have their own semantics.

## 8. OS commands: allowlist executables, operations, and arguments

A file conversion endpoint might be written poorly:

~~~javascript
// Dangerous: operation and parameter become a shell command.
exec("image-tool " + req.body.operation + " " + req.body.filename);
~~~

Client-supplied **operation** or **filename** strings can cause the shell or program to receive unexpected syntax. Applying structural allowlisting means the application supports only a set of **business operations**, such as **resize** or **thumbnail**, and constructs the API call itself.

~~~typescript
import { spawn } from "node:child_process";
import { z } from "zod";

const operationSchema = z.object({
  operation: z.enum(["thumbnail", "resize"]),
  width: z.number().int().min(32).max(2048)
}).strict();

function convertImage(
  requestBody: unknown,
  trustedInputPath: string,
  trustedOutputPath: string
) {
  const input = operationSchema.parse(requestBody);

  // Map operation to application-defined argument.
  // Paths must be server-controlled files; helper is a
  // trusted program with a verified argument contract.
  const mode = input.operation === "thumbnail"
    ? "thumbnail"
    : "resize";

  return spawn(
    "/usr/local/bin/image-helper",
    [
      "--mode", mode,
      "--width", String(input.width),
      "--input", trustedInputPath,
      "--output", trustedOutputPath
    ],
    {
      shell: false,
      stdio: ["ignore", "pipe", "pipe"],
      timeout: 10000
    }
  );
}
~~~

This illustration **assumes an internal image-helper program** supporting these exact arguments. It cannot be copied and run directly if that program does not exist.

Key points:

- The **executable** is decided by the application, never accepted from the client.
- **mode** is strictly one of two server-mapped choices.
- **width** has an explicit range.
- **trustedInputPath** and **trustedOutputPath** are chosen by the server, stored in a controlled area, and never use the raw uploaded filename.
- **shell: false** avoids shell interpretation; however, **option injection** and argument semantics of the executable itself must still be considered. Some CLIs treat values starting with **-** as options if argument positioning is not designed properly.
- The process needs least privilege, sandboxing, CPU/RAM limits, output limits, timeouts, and error handling. Dedicated library APIs are usually preferable to invoking external programs when possible.

**Crucially:** allowlisting the executable name does not protect if the client can still pass dangerous flags, arbitrary paths, arbitrary network destinations, or files that exploit parser bugs. The permitted structure must cover the **entire operation**, not just the first word.

## 9. LDAP, XPath, and other structured query languages

### 9.1. LDAP filters

An application looking up users by LDAP attribute might need to choose **uid** or **mail**. Never allow clients to send a full LDAP filter or free-form attribute name.

~~~text
Business choice:
  lookupBy = "username" | "email"

Server-side mapping:
  "username" -> uid
  "email"    -> mail
~~~

The application selects the attribute from the mapping, while the **lookup value** is escaped per **LDAP filter grammar** or passed via a parameterized API if supported by the library. Significant characters like asterisks, parentheses, and backslashes must be handled per LDAP filter rules, never using a generic SQL or HTML escape function.

If the library supports building filters via an AST, prefer that API. Check **distinguished names (DNs)** separately from **LDAP filters**, as the two syntax types have different escaping rules.

### 9.2. XPath

Allowing clients to choose an arbitrary XPath path can grant control over the XML query expression. A better design uses a choice like **field = title | author | price** that the application maps to a static XPath; comparison values use **XPath variables** if supported by the library.

When constructing a string expression is unavoidable, use escaping dedicated to XPath literals and validate the expression grammar. **Manually wrapping quotes** around a value fails when input contains quotes of the same type or special expressions.

### 9.3. GraphQL and APIs with custom query languages

GraphQL already has a schema defining fields and operations, providing a form of structural allowlisting at the type system layer. Even so, depending on the product, additional controls are required:

- **Field- and object-level** authorization, not only by operation name.
- Limits on depth, complexity, aliases, batching, and pagination.
- Query cost controls and timeouts at resolvers/databases.
- Never forwarding raw arguments into SQL fragments or NoSQL operators.
- Permitting only mutations authorized for the caller.

A valid GraphQL schema does not by itself prove a query is inexpensive or does not leak information.

## 10. Templates, XSS, and HTML: allowlists have their proper role

### 10.1. Server-owned templates

If an application lets users choose an email template, the contract might be:

~~~json
{
  "template": "invoice_reminder",
  "orderId": "ORD-123"
}
~~~

The application maps **invoice_reminder** to a deployed template and binds **orderId** solely as data. Never compile a client-sent template string as a server template, especially when the engine supports object-access expressions, function calls, or execution.

~~~text
templateKey: "invoice_reminder"
  -> server-owned template
  -> validated data
  -> rendered with contextual escaping
~~~

If a product genuinely provides a **template editor**, design a restricted custom language: allowlist variables, helpers, filters, loops, depth, data read permissions, and resource budgets. Never let templates freely access the filesystem, environment, network, or server functions.

### 10.2. HTML allowlisting and sanitization

In rich text features, an application might allow a specific set of tags/attributes (e.g., **p**, **strong**, **em**, **a** with restricted attributes). This is a case of HTML structural allowlisting.

However, writing custom regexes to filter tags is usually unsafe because HTML parsers have complex markup recovery, entity, and context rules. Use a **maintained HTML sanitizer** with an explicit allowlist; for URLs inside attributes, validate schemes—for example, allowing only **https** when appropriate.

If business logic only requires **plain text**, the simpler solution is storing text and using **output encoding** at render time. There is no need to accept arbitrary HTML.

| Content type | Handling approach |
| --- | --- |
| Plain text | Encode for HTML text/attribute context when rendering |
| Restricted rich text | Dedicated sanitizer with tag/attribute/URL allowlist policy |
| JavaScript/URL/CSS contexts | Context-specific handling; do not use generic HTML escaping |
| Template expressions | Never compile from user data without sandboxing and a restricted DSL |

**Tag allowlisting** does not replace **output encoding** in contexts that are not HTML markup. A string safe to render inside a text node is not necessarily safe when concatenated into a URL, JavaScript, or CSS.

## 11. Prompt injection: action allowlists must be enforced outside the model

When an LLM reads documents from a partner, web page, or uploaded file, that content can contain sentences telling the agent to ignore instructions and perform other actions. This is **untrusted data**, not an authoritative request.

An agent might be permitted to support three operations:

~~~text
Allowed capabilities:
  - summarize_document(documentId)
  - search_public_catalog(query)
  - draft_reply(message)

Denied by policy:
  - send_email(to, content) without approval
  - export_private_data(destination)
  - run_arbitrary_shell(command)
~~~

Capabilities must be decided and verified in code at the **tool gateway / application service**, without relying on a prompt sentence saying "do not call dangerous tools".

Example of a safer flow:

1. The application identifies the user and their permissions.
2. The application binds a tool policy to the specific task.
3. The LLM may propose a **tool name and arguments** within the permitted schema.
4. The server **validates** tool name, argument structure, quotas, resources, and permissions before execution.
5. High-impact actions must pass an appropriate approval/verification mechanism.
6. Tool results return to the model as **data**, never automatically becoming higher-authority instructions.

A tool name allowlist alone is insufficient if arguments allow arbitrary SQL, internal URLs, or command strings. Control **argument structure and target resources**, just like controlling SQL filters.

Separating roles, quoting sources, recording provenance, and clear prompts are supporting controls. The model itself is not the sole security boundary enforcing permissions.

## 12. Common mistakes when applying structural allowlisting

### 12.1. Maps whose values are populated from input

~~~typescript
// Conceptually wrong: despite using an object map, values still come from the client.
const runtimeMap = {
  fieldA: req.body.columnA,
  fieldB: req.body.columnB
};

// Right: structural mapping comes from trusted source code/config.
const COLUMN_MAP = {
  created: "created_at",
  amount: "total_cents"
} as const;
~~~

An allowlist is only meaningful if the list of choices and mapping targets cannot be replaced by untrusted users.

### 12.2. Allowlisting field names only, ignoring operators

For example, the client is restricted to filtering on the **email** column yet can pick the **LIKE** or **IS NOT NULL** operator or an arbitrary raw expression. The column name is on the allowlist, yet **query semantics** are still controlled unexpectedly. Define valid **field/operator pairs** and value types.

### 12.3. Allowing too many valid branches to combine

Each filter may be on the allowlist, yet 1,000 nested filters with OR/AND still produce a huge tree or resource-heavy query. Limiting node count, depth, total bytes, condition count, duration, and results is part of the contract.

### 12.4. Treating a quoted identifier as authorized

Just because a query builder library can quote a sensitive column does not mean the client is permitted to sort, select, or group by that column. Assess information-leakage impact and role/tenant permissions.

### 12.5. Treating database inputs as trusted structure

A report definition saved months ago can still contain user-created filters, templates, or sort expressions. When loading it back, validate against **the same structural contract**, even if the original producer checked it.

### 12.6. Allowing structural bypass via convenience fields

Fields like **raw**, **sql**, **expression**, **advancedFilter**, **customQuery** are sometimes added for special needs. If they pass raw strings to sinks, they can defeat the entire allowlist. Design a DSL with a restricted grammar or a clearly declared set of reports/use cases instead of opening arbitrary execution paths.

### 12.7. Restricting syntax only, forgetting authorization

An operation like **delete_document** may be an allowlisted action, yet the principal may not be authorized to delete the specific document. The server must check owner, tenant, business state, and permissions before execution.

### 12.8. Using one generic sanitizer

SQL, LDAP, XPath, shells, HTML, templates, and prompts do not share a single grammar. One generic "sanitize" function cannot guarantee data is safe everywhere. **Structural allowlisting** reduces how much syntax input can control; **context-appropriate safe APIs** must still handle values.

## 13. Testing structural allowlists

The goal of testing is not merely confirming bad input returns HTTP 400/422. You must prove input **cannot produce unintended structures or permissions** and that valid cases behave properly.

### 13.1. Input test matrix

| Scenario | Sample input | Expected outcome |
| --- | --- | --- |
| Valid sort | **newest** | Generates ORDER BY from fixed map |
| Out-of-allowlist sort | **internal_score** | Rejected before query construction |
| Free-form column name | Field **sortColumn** | Rejected by schema; not forwarded to builder |
| Out-of-contract operator | **operator = raw** | Rejected |
| Wrong filter type | **totalCents** with object value | Rejected by schema |
| Field-matching operator | **totalCents/gte/5000** | Builds fixed comparison with value binding |
| Mismatched field operator | **createdAt/lte** when contract allows only gte/lt | Rejected |
| Unauthorized extra fields | **tenantId**, **adminOnly** | Does not affect authorization conditions |
| Deep filter tree | Depth exceeding limit | Rejected before compilation/execution |
| Large condition count | Hundreds of filters | Rejected without exhausting resources |
| Special-character values | Quotes, percent signs, Unicode | Properly bound/encoded in data role |
| OR conditions | OR across multiple statuses | Tenant constraint still applies to every branch |
| Previously saved filter | Stored report with raw field | Revalidated; raw never sent to sink |
| Valid choice, wrong permission | Different tenant, sensitive report | Denied by authorization |
| Agent tool call | Tool or argument outside policy | Denied execution by tool gateway |

### 13.2. Inspecting compiled structures

When using a query builder, you can inspect the compiled SQL and bindings array:

~~~typescript
import assert from "node:assert/strict";

const query = buildOrderQuery(db, "tenant-123", {
  sort: "amount_high",
  status: "paid",
  limit: 20,
  filters: [
    { field: "totalCents", operator: "gte", value: 5000 }
  ]
});

const compiled = query.toSQL();

assert.ok(compiled.sql.includes("order by"));
assert.ok(compiled.bindings.includes("tenant-123"));
assert.ok(compiled.bindings.includes("paid"));
assert.ok(compiled.bindings.includes(5000));
~~~

This is an illustrative test: actual SQL structure depends on the dialect and query builder version. A proper test must verify **columns, operators, condition grouping, tenant restriction, and bindings**, alongside integration tests against a database to prove actual results and permissions.

Do not rely solely on whether input values "do not appear in the SQL text": compilers may format values differently per driver, and OR/AND logic bugs or missing tenant conditions can still exist.

### 13.3. Property-based and fuzz testing

For DSLs or filter trees, randomized generated tests can verify invariants:

- Every parsed node belongs to a **defined node type**.
- Every field/operator lies within its corresponding allowlist.
- Maximum depth, node count, element count, and size do not exceed thresholds.
- No code path turns an input string into raw SQL or a shell command.
- Authorization conditions remain present when adding/removing filters.
- Valid structures containing unusual values still use binding/encoding.

Fuzzing should accompany integration tests and authorization tests; checking the parser alone is insufficient to catch missing access controls at the sink.

## 14. Review and operational workflow

A review can follow sequential questions:

1. **Data source:** Does the structure originate from an API, partner, file, queue, or previously stored record?
2. **Target language:** SQL, NoSQL, command-line, LDAP, XPath, template, HTML, or tool invocation?
3. **Control scope:** Can the client decide values, identifiers, operators, or the entire expression?
4. **Schema:** Are there explicit types, strict field lists, enums, ranges, depth limits, and element limits?
5. **Mapping:** Is there a server-owned allowlist for every dynamic syntactic component?
6. **Binding:** Are values bound/encoded per context rather than concatenated into fragments?
7. **Authorization:** Are tenant/owner/role conditions enforced on every branch?
8. **Resource budget:** Are condition counts, results, timeouts, and quotas bounded?
9. **Bypass paths:** Could raw queries, escaped fragments, template editors, saved expressions, or debug endpoints bypass policy?
10. **Test evidence:** Are there tests for permitted choices, prohibited combinations, and actual sink behavior?

### Pull request checklist

- [ ] The API exposes concrete structural choices; no free-form expressions accepted unless required by business logic.
- [ ] Every structural field passes schema validation; enum values map to application-owned structures.
- [ ] Identifiers, operators, sort directions, joins, aggregations, and tools are allowlisted per use case.
- [ ] Each field/operator pair has a clearly defined value type.
- [ ] No raw SQL/command/template path exists from unchecked input.
- [ ] Data values are bound or encoded per context, even when already in an allowed set.
- [ ] AND/OR conditions are grouped properly and cannot drop tenant/owner constraints.
- [ ] Depth, node count, total bytes, results, and execution time are bounded.
- [ ] Permissions are checked on the specific resource; valid enum selection is not treated as access authorization.
- [ ] Stored data, queue consumers, and downstream services are checked.
- [ ] Tests verify final structures and side effects in addition to HTTP status codes.

## 15. Self-assessment questions

**Question 1.** An API receives **sortBy** and the query builder safely quotes the column name. Why is a column allowlist still needed?

**Suggested answer:** Identifier quoting keeps column names syntactically valid, yet does not decide whether that column is allowed to be used. A client could pick internal/sensitive columns or trigger expensive queries; business enums must map to permitted columns.

**Question 2.** A filter allows only the **email** field, yet lets clients send arbitrary condition objects like **{"$ne":null}**. Does this count as structural allowlisting?

**Suggested answer:** Not yet. The field name is allowlisted, yet the **operator tree** is still controlled by the client. The schema must enforce that email is a string and the application must construct the comparison itself.

**Question 3.** An SQL snippet uses parameter binding, with condition **tenant_id = ? AND status = paid OR status = pending**. What bug remains?

**Suggested answer:** An AND/OR grouping bug allows the pending branch to escape the tenant constraint. A proper logic tree is needed—such as **tenant_id = ? AND (status = paid OR status = pending)**—along with authorization tests.

**Question 4.** A system allowlists **thumbnail** and **resize**. Can it invoke a shell with the string **image-tool + operation + filename**?

**Suggested answer:** You should not. Allowlisting the operation does not protect filename or shell options. Use a library API, or invoke a server-selected executable with an argument array, **shell: false**, server-generated paths, and sandboxing.

**Question 5.** An agent can only call the **search_records** tool, which accepts the argument **{"sql":"..."}**. Is this enough to prevent prompt injection?

**Suggested answer:** No. The tool name is allowlisted, yet the argument permits arbitrary SQL. The tool gateway must accept a tightly structured schema, build the query itself with bindings, and check data permissions before executing.

**Question 6.** A company needs users to create reports with flexible conditions. Is blocking the feature completely the only solution?

**Suggested answer:** No. You can design a small, typed DSL/expression tree with operator allowlists, node/depth limits, a server-controlled compiler, parameter binding, and authorization. Flexibility is delivered within clearly defined boundaries.

**Question 7.** Report data was saved using a prepared statement, so can the report-generation job trust the **sortExpression** field in the database?

**Suggested answer:** No. Previously stored data can still have an untrusted origin. The job must validate structure against the current contract and map to code-controlled expressions; never put raw strings into SQL.

## Conclusion

**Structural allowlisting is a way to limit external input's control over execution languages.** The application predefines permitted fields, operators, logic branches, queries, templates, and actions; untrusted data may supply only values and choices within the contract. When combined with strict schemas, parameter binding, output encoding, authorization, and resource limits, this principle helps prevent injection across contexts while preserving the flexibility needed by the business.
