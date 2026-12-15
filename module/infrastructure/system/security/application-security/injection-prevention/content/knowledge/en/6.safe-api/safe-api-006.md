# Safe Query Builders: Constructing Queries Without Turning Data Into Syntax

In real applications, database queries rarely have only a single fixed condition. A search API may accept **order status**, **keywords**, **date ranges**, **sort order**, and **page size**. Concatenating these conditions into SQL strings or passing a client filter object straight into queries risks letting untrusted data become part of **query syntax**. That is the starting point of SQL injection or NoSQL injection.

A **query builder** is an API for expressing query structure through methods or expression trees instead of manual statement concatenation. Used properly, a query builder produces SQL with **separately bound parameters**, while helping control predicates, joins, sorting, and pagination. However, query builders do not make every query safe automatically: **raw SQL** features, dynamic column/table selection, unchecked filter objects, and missing authorization predicates can still introduce severe vulnerabilities.

This lesson belongs to the **Safe API** chapter of the injection prevention module. The focus is the boundary between **data values**, **query syntax**, and **resource access control**. The same principle applies to NoSQL, LDAP, XPath, templates, shells, and prompt injection: external data must remain strictly data in whichever context it is used.

## 1. Learning Objectives

After this lesson, you can:

- Explain the differences between SQL string concatenation, prepared statements, and query builders.
- Use a query builder with **value binding** for filter conditions; distinguish values from **identifiers** such as column names, table names, or sort directions.
- Design dynamic queries from **validated, allowlist-mapped** selections.
- Spot bypass paths through **raw expressions**, filter objects, search strings, JSON operators, and dynamic field names.
- Incorporate **tenant isolation**, access control, resource limits, and least privilege into query design.
- Test that a query builder still protects properly when given special characters, optional conditions, and anomalous inputs.

## 2. How Does a Query Builder Separate Data from Statements?

Consider an order search screen filtering by email:

~~~typescript
// UNSAFE: client-controlled email is concatenated into an SQL statement.
const sql =
  "SELECT id, email FROM orders WHERE email = '" + input.email + "'";
await db.raw(sql);
~~~

If the data contains characters meaningful in SQL syntax, the final SQL string can diverge from the developer's intent. The system has granted input the power to alter **query structure**.

Using a query builder in Knex style:

~~~typescript
// Structure is decided by code; email is a value.
const rows = await db("orders")
  .select("id", "email")
  .where("email", input.email);
~~~

With a PostgreSQL driver, the query builder generates an expression equivalent to:

~~~sql
SELECT "id", "email"
FROM "orders"
WHERE "email" = $1;
-- $1 is bound to the value input.email.
~~~

Here, **table and column names** are identifiers chosen in code, while **email** is a value sent by the driver via parameter binding. Special characters in `email` cannot become SQL syntax.

### 2.1. Two Parts of a Safe Query

One way to view query structure:

~~~text
Trusted structure (controlled by application)
  SELECT id, email
  FROM orders
  WHERE tenant_id = [VALUE] AND email = [VALUE]
  ORDER BY created_at DESC
  LIMIT [VALUE]

Untrusted values (validated then bound)
  tenantId from authenticated identity
  email from request
  pageSize from bounded request
~~~

A query builder helps separate these parts, yet the application must still decide **which conditions are permitted**. The client supplies the email value; the client must never send an entire SQL predicate to replace `WHERE`.

### 2.2. Prepared Statements and Query Builders Are Not Opposites

You can write static SQL directly with placeholders:

~~~typescript
await db.raw(
  "SELECT id FROM orders WHERE tenant_id = ? AND email = ?",
  [authenticatedTenantId, validatedEmail]
);
~~~

This can be safe when the SQL part is a **fixed string written by the developer** and data is properly bound. A query builder is especially useful when adding or omitting **optional conditions** without manually stitching SQL fragments.

A query builder does not replace the driver or binding mechanism. Actual assurance depends on **the API being invoked**, **how the query builder compiles SQL**, **the driver**, and **how the application passes inputs**.

## 3. Trust Boundaries When Constructing Queries

~~~mermaid
flowchart TD
    U["Untrusted source<br/>request, webhook, CSV, database"] --> P["Parse and validate schema<br/>type, length, enum, range"]
    P --> A["Authorization<br/>tenant, owner, scope, operation"]
    A --> Q["Query builder<br/>only code-defined structures allowed"]
    Q --> I["Dynamic identifier?<br/>map from allowlist"]
    Q --> V["Data values<br/>bind via parameters"]
    I --> D["Driver / database"]
    V --> D
    D --> R["Return results within authorized scope<br/>bounded row count and timeout"]
~~~

Boundaries to control:

1. **Request → typed values:** Validate structure; prevent objects or arrays from acting as scalar values when disallowed.
2. **Value → structural choice:** If the client selects a sort field, map from an enum to a **code-owned** column name.
3. **Query → permissions:** `tenant_id`, `owner_id`, and business-state predicates must originate from server-controlled identity and policy.
4. **Builder → SQL/raw/driver:** Raw APIs or fragments can inject text into syntax. Use only static fragments and proper bindings.
5. **Results → downstream contexts:** Data retrieved from the DB can still carry XSS, template injection, or prompt injection; protect at display/usage sites.

## 4. Three Categories of Query Builder Components

| Component | Example | Safety Rule |
| --- | --- | --- |
| **Values** | Order ID, email, quantity, date, validated status | Pass via value binding; never hand-escape via string concatenation |
| **Identifiers** | Table name, column name, alias, schema | Use fixed names or map from allowlists; never take arbitrarily from clients |
| **Structure / keywords / operators** | `AND`/`OR`, `JOIN`, `ORDER BY`, `ASC`/`DESC`, JSON operators, SQL functions | Permit only code-designed options; validate enums and combinations |

A common pitfall is assuming placeholders can bind anything. In many SQL engines, parameters represent **values**, not **identifiers** or full SQL expressions:

~~~sql
-- Incorrect assumption: a parameter cannot replace a column name in ORDER BY.
SELECT id FROM orders ORDER BY $1;

-- Correct approach: select column via application allowlist,
-- then emit ORDER BY using the controlled identifier.
SELECT id FROM orders ORDER BY created_at DESC;
~~~

Some query builders offer **identifier binding** or identifier quoting; that prevents names from breaking syntax, yet does not decide whether the client **is authorized to pick that column under business rules**.

## 5. Comprehensive Example: Order Search API in TypeScript, Zod, and Knex

Suppose a multi-tenant system exposes an order search API accepting these fields:

| Field | Type | Rules |
| --- | --- | --- |
| **status** | Optional enum | **pending**, **paid**, **cancelled** |
| **customerName** | Optional string | 1–80 UTF-16 code units after trimming |
| **sort** | Enum | **recent**, **oldest**, **amount_high** |
| **page** | Integer | 1–100 |
| **pageSize** | Integer | 1–100 |
| **tenantId** | Never accepted from client | Taken from server-side authenticated identity |

Example assumptions: PostgreSQL, table **orders**, columns **tenant_id**, **customer_name**, **status**, **total_cents**, **created_at**, and **id**. Middleware before calling this function has authenticated the user and verified tenant access; in production, enforce that authorization before querying.

### 5.1. Defining Schema and Allowlist

~~~typescript
import type { Knex } from "knex";
import { z } from "zod";

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  customerName: z.string().trim().min(1).max(80).optional(),
  sort: z.enum(["recent", "oldest", "amount_high"]).default("recent"),
  page: z.number().int().min(1).max(100),
  pageSize: z.number().int().min(1).max(100)
}).strict();

const SORT_OPTIONS = {
  recent: ["created_at", "desc"],
  oldest: ["created_at", "asc"],
  amount_high: ["total_cents", "desc"]
} as const;

// For PostgreSQL ILIKE, ! is the query-specified escape character.
// Escape !, %, and _ so the keyword is matched literally.
function escapeLikeLiteral(value: string): string {
  return value.replace(/[!%_]/g, (character) => "!" + character);
}
~~~

Here, column names and sort directions never come directly from the request. The string **recent** is merely a key in a source-defined map.

### 5.2. Building the Query from Validated Conditions

~~~typescript
export function buildOrderSearch(
  db: Knex,
  authenticatedTenantId: string,
  requestBody: unknown
) {
  // Reject requests with wrong types, out-of-range values, or unknown fields.
  const input = searchSchema.parse(requestBody);

  const query = db("orders")
    .select("id", "status", "customer_name", "total_cents", "created_at")
    .where("tenant_id", authenticatedTenantId);

  if (input.status !== undefined) {
    query.andWhere("status", input.status);
  }

  if (input.customerName !== undefined) {
    const pattern = "%" + escapeLikeLiteral(input.customerName) + "%";

    // This SQL fragment is a developer-owned constant.
    // The pattern is bound via placeholder, never concatenated into SQL.
    query.andWhereRaw("customer_name ILIKE ? ESCAPE '!'", [pattern]);
  }

  const sortRule = SORT_OPTIONS[input.sort];

  query
    .orderBy(sortRule[0], sortRule[1])
    .orderBy("id", "asc")
    .limit(input.pageSize)
    .offset((input.page - 1) * input.pageSize);

  return query;
}

// authenticatedTenantId must come from an authenticated context,
// after the caller verifies the user can query that tenant.
// const rows = await buildOrderSearch(db, tenantId, req.body);
~~~

### 5.3. Why Is This Approach Safer?

- **WHERE tenant_id** is always present and takes its value from the authenticated context. Clients have no field to alter the tenant.
- **status** can only be one of three specified values; the builder binds the value rather than treating it as SQL.
- **customerName** is length-bounded. Even if the name contains quotes or special characters, the value is bound.
- **ILIKE** includes a wildcard policy. Characters **%** and **_** have special meaning in `LIKE` patterns; parameter binding prevents SQL injection, while wildcard escaping controls **search semantics**. The **!** character is also escaped to avoid altering escape semantics.
- **sort** is an enum mapped to fixed column names and sort directions. No raw SQL strings or arbitrary identifiers pass from the request into the builder.
- **page/pageSize** are bounded integers; under the example caps, maximum offset is 9,900, preventing out-of-contract deep offsets.
- **id** serves as a secondary sort tie-breaker so pagination order stays deterministic when multiple orders share timestamps or totals.

**Scope of the snippet:** This function shows how to build the query; it does not implement authentication, role/scope authorization, API responses, logging, or timeouts. If users can query multiple tenants, the tenant condition must be constructed from **the set of tenants the user is authorized to access** after authorization checks—never by trusting a `tenantId` sent in the body.

### 5.4. Can Raw Expressions Be Used?

The example uses **andWhereRaw()** for PostgreSQL's **ESCAPE '!'** syntax. The key is that the **SQL fragment is completely fixed** and all dynamic values go into the binding array. Sometimes a query builder lacks a convenient API for a specific SQL construct; raw expressions may be needed, yet must be reviewed just like manual SQL.

Compare:

~~~typescript
// Dangerous: raw SQL generated from client input.
query.andWhereRaw(
  "customer_name ILIKE '%" + input.customerName + "%'"
);

// Safer: static SQL, data bound separately.
query.andWhereRaw(
  "customer_name ILIKE ? ESCAPE '!'",
  ["%" + escapeLikeLiteral(input.customerName) + "%"]
);
~~~

If a raw SQL string contains table names, column names, operators, or user-supplied fragments, value binding cannot fix all of those issues. Convert those selections to enums/allowlists before constructing the query.

## 6. Anti-Patterns to Catch in Code Review

### 6.1. Direct String Concatenation into Raw SQL

~~~typescript
// Unsafe.
db.raw("SELECT * FROM orders WHERE id = " + request.query.id);

// Right direction: fixed SQL and value binding.
db.raw("SELECT * FROM orders WHERE id = ?", [validatedOrderId]);
~~~

Even with length or regex checks, parameterization remains the primary control. Regex only verifies whether an **ID matches business format**.

### 6.2. Passing the Entire Request Object to `where()`

~~~typescript
// Hard to control: client can choose any field understood by the builder.
db("users").where(req.body);

// Explicit policy: extract only allowed fields.
const input = loginSchema.parse(req.body);
db("users").where("email", input.email);
~~~

Many query builder libraries interpret an object as a **column → value** map. Passing the whole request lets clients control filter fields outside the contract, even if the driver binds values safely against SQL injection. That is a **query structure authorization bypass**, potentially leaking data or breaking logic.

In NoSQL, accepting raw query objects is even more dangerous when objects can carry operators such as **$ne**, **$gt**, **$or**, or aggregation pipelines.

### 6.3. Using Request Column Names Without an Allowlist

~~~typescript
// Wrong: column name comes directly from the request.
db("orders").orderBy(req.query.sortBy);

// Right: client only picks a business key.
const SORT_COLUMNS = {
  created: "created_at",
  total: "total_cents"
} as const;

const sortKey = sortKeySchema.parse(req.query.sortBy);
db("orders").orderBy(SORT_COLUMNS[sortKey], "desc");
~~~

Even when the library properly quotes identifiers and prevents syntax breakage, sorting by internal or sensitive columns can leak information via result ordering or trigger expensive queries. **Quoting identifiers** and **authorizing identifier selection** are two distinct decisions.

### 6.4. Letting Clients Choose Tables, Schemas, or Joins

An API like **GET /query?table=users&join=payments** that lets clients control tables or joins can inadvertently grant access to out-of-scope data relationships. The right approach is defining **use-case-specific query templates** or mapping report selections to allowed join sets.

### 6.5. Embedding SQL Expressions in Placeholders

A parameter such as **"created_at DESC"** is a value, not an SQL snippet for `ORDER BY` to execute. Never try to work around that by concatenating into raw SQL. Model sort field and sort direction as separate selections mapped in code.

### 6.6. Assuming ORMs Eliminate All Injection

ORMs provide safe query builder APIs for common conditions yet still expose **raw queries**, **literal expressions**, **string interpolation**, or dynamic mappings. Whenever code steps outside structured APIs, injection resistance depends again on how the developer writes SQL.

Audit every actual call site rather than trusting a "we use an ORM" label.

## 7. Building Dynamic Conditions Without Losing Control

### 7.1. Optional Conditions

A query with many optional filters can still use clear code branches:

~~~typescript
const query = db("orders").where("tenant_id", authenticatedTenantId);

if (input.status) {
  query.andWhere("status", input.status);
}

if (input.createdAfter) {
  query.andWhere("created_at", ">=", input.createdAfter);
}

if (input.createdBefore) {
  query.andWhere("created_at", "<", input.createdBefore);
}
~~~

All column names and operators are decided by code. Values in each branch are type/range-checked and passed as data.

### 7.2. Grouping `OR` and `AND`

A common logic bug is adding **OR** without grouping conditions:

~~~sql
-- Authorization flaw: OR can bypass the tenant_id predicate
-- on one branch due to AND/OR precedence.
WHERE tenant_id = $1 AND status = 'paid' OR status = 'pending';
~~~

The intended condition must be:

~~~sql
WHERE tenant_id = $1
  AND (status = 'paid' OR status = 'pending');
~~~

With a query builder, use a callback to group predicates:

~~~typescript
db("orders")
  .where("tenant_id", authenticatedTenantId)
  .andWhere(function () {
    this.where("status", "paid").orWhere("status", "pending");
  });
~~~

A query completely free of SQL injection can still cause an **authorization bypass** if `AND`/`OR` conditions are grouped improperly. Always verify the generated condition tree.

### 7.3. `WHERE IN` and Client-Supplied Lists

For lists of statuses or IDs:

- Validate every element against the schema, preventing objects from slipping in.
- Cap element count and total payload size.
- Define clear semantics for empty lists: no filter, zero matches, or invalid request error.
- Use **whereIn()** or appropriate binding syntax; never construct **IN ('a','b')** via string concatenation.
- Ensure tenant/owner predicates remain enforced.

~~~typescript
const allowedStatuses = z.array(
  z.enum(["pending", "paid", "cancelled"])
).min(1).max(3).parse(requestBody.statuses);

query.whereIn("status", allowedStatuses);
~~~

Bounding array length prevents oversized queries, though it does not replace database quotas and timeouts.

### 7.4. Pagination and Stable Ordering

Capping **LIMIT**, **OFFSET**, filter count, and join count is part of safe query builder design. A fully parameterized query can still exhaust resources if clients can fetch millions of rows or trigger unbounded joins.

In large systems, **keyset/cursor** pagination is often more efficient than deep `OFFSET`. Still, a client-supplied cursor must have its structure, tenant scope, expiration, and filter binding verified; a cursor alone does not grant read authorization.

## 8. Special Query Contexts

### 8.1. `LIKE` and `ILIKE`: Syntactic Safety vs. Semantic Safety

In SQL, **%** and **_** act as wildcards in `LIKE` patterns. With parameter binding, inputs containing them **do not become SQL injection**, yet they can cause search patterns to match far more rows than intended.

If the API is meant to search literal strings, escape wildcards using the **SQL-specified escape character**. If the API intentionally lets users employ wildcards, document the semantics clearly and cap query cost.

### 8.2. Full-Text Search

Some full-text search functions accept **their own query language** with operator syntax. Binding parameters prevents SQL injection, yet does not stop users from controlling the **full-text language's** semantics when using a function that parses query syntax.

For instance on PostgreSQL, for plain keywords consider **plainto_tsquery** or a use-case-appropriate function; if advanced search syntax is exposed, constrain grammar, length, cost, and query permissions. Never confuse "safely bound against SQL injection" with "every search expression is business-valid".

### 8.3. `JSON`/`JSONB` and Dynamic Property Names

JSON can appear as a **value** or as an **operator structure**. Never feed an HTTP-sent JSON object directly into SQL/NoSQL constructs allowing arbitrary operators or paths.

When filtering by JSON properties is required:

- Define the list of supported **JSON keys**.
- Bound value types and sizes.
- Build JSON expressions in code; never concatenate arbitrary JSON paths into raw SQL.
- Verify permissions on sensitive properties.

### 8.4. Aggregates, Expressions, and Function Names

Reporting features often let clients choose **groupBy**, **metric**, **aggregation**, or **join**. Rather than accepting an expression like **SUM(amount)**, map choices such as **total_amount**, **order_count**, or **daily** to server-defined query builder templates.

Likewise, never let clients pick SQL functions or free-form fragments simply because input values are parameter-bound.

### 8.5. Stored / Second-Order Injection

A value entered today may be stored safely with a query builder, then retrieved tomorrow by a background job and concatenated into raw SQL. Being "already in the database" does not turn data into trusted query syntax.

Every consumer must re-verify the data → syntax boundary when reusing stored descriptions, column names, saved filters, report templates, or query fragments.

## 9. Comparison with NoSQL Query Builders

In MongoDB and NoSQL engines supporting query operators, the trust boundary differs from SQL, yet the principle stays the same: **clients must not dictate the operator tree**.

JavaScript-style example with a MongoDB collection:

~~~javascript
// Dangerous: filter object comes straight from the request.
// An object can contain special operators.
const users = await collection
  .find(req.body.filter)
  .toArray();

// Safer model: server constructs filter from validated scalars.
const input = z.object({
  email: z.string().email()
}).strict().parse(req.body);

const usersForTenant = await collection
  .find({
    tenantId: authenticatedTenantId,
    email: input.email
  })
  .limit(50)
  .toArray();
~~~

In the second example, **email** is forced to be a string and **tenantId** comes from server context; the request cannot inject **$ne** or alter the tenant filter. When filtering across multiple fields, map each schema field to a fixed filter structure.

**Note:** NoSQL injection can happen without SQL. APIs such as **$where**, aggregation pipelines, dynamic operators, update documents, and expression builders require dedicated audits. For updates, accept only allowed fields and construct updates with server-controlled operators like **$set**; never assign an entire request body as the update document.

## 10. Authorization and Query Builders: Syntactically Valid Queries Can Still Violate Access Control

A query builder can generate fully parameterized SQL yet lack a tenant filter:

~~~typescript
// No SQL injection, yet can read another tenant's data.
db("orders").where("id", validatedOrderId);
~~~

Model with authorization constraint:

~~~typescript
db("orders")
  .where("tenant_id", authenticatedTenantId)
  .andWhere("id", validatedOrderId);
~~~

Depending on the domain, a tenant condition alone may still be insufficient. An order may belong to the tenant while only certain roles may view payment details or statuses. **Authentication**, **authorization**, **data visibility**, and **injection prevention** must be enforced together.

Useful complementary controls:

| Control | Role |
| --- | --- |
| Least-privilege DB account | Limits blast radius if a query path is flawed |
| Row-level security where architecturally suited | Adds row-level data control inside the database |
| Proper transactions and isolation | Preserves consistency across multi-record reads/writes |
| Query timeouts and connection pools | Reduces risk of a single query monopolizing resources |
| Indexes and result caps | Bounds cost of valid yet heavy filters |
| Structured audit/logging | Enables investigation without exposing SQL, tokens, or PII |

When using row-level security, configure roles, connection/session context, and pooling carefully; never assume RLS applies automatically to every database credential.

## 11. Testing Safe Query Builders

### 11.1. Verifying SQL and Bindings

With query builders like Knex, you can compile queries to inspect **SQL text** and the **bindings array**, verifying that client-sent values never appear as fragments inside the SQL text:

~~~typescript
import assert from "node:assert/strict";

// Use a name containing special SQL characters as a data value.
const unusualName = "O'Reilly%_";

const query = buildOrderSearch(db, "tenant-test", {
  page: 1,
  pageSize: 20,
  sort: "recent",
  customerName: unusualName
});

const compiled = query.toSQL();

assert.equal(compiled.sql.includes(unusualName), false);
assert.ok(compiled.bindings.includes("tenant-test"));
assert.ok(compiled.bindings.includes("%O'Reilly!%!_%"));
~~~

In this example, **%** and **_** in the name are escaped per `ILIKE` rules; the quote character stays strictly inside the bound value.

**Testing limitation:** Not finding a string in SQL text is only one signal; combine it with checking query structure, all raw paths, actual database execution, and authorization predicates. Compiled output also varies by dialect/driver and library version.

### 11.2. Required Test Case Table

| Category | Input or Scenario | Expectation |
| --- | --- | --- |
| Values with SQL characters | Quotes, comment delimiters, slashes | Stored/matched accurately as data; SQL structure unchanged |
| Out-of-enum sort name | **sort = "internal_secret"** | Schema rejects before building query |
| Arbitrary sort direction | **"DESC; ..."** | Never becomes SQL fragment; request rejected |
| Filter object | **status** field is an object instead of string | Schema rejects; no operator enters query |
| Unexpected fields | **tenantId**, **isAdmin**, **rawWhere** from client | Strict schema rejects or ignores |
| Search strings with **%** and **_** | Keyword intended for literal match | Does not auto-expand wildcards if contract forbids |
| Empty / huge lists | **statuses=[]** or thousands of IDs | Handled per contract; element count bounded |
| Pagination | **pageSize=0**, negative, huge; deep **page** | Rejected or handled within published bounds |
| `AND`/`OR` grouping | Status **paid** or **pending** | Tenant predicate applies across both branches |
| Authorization | Order ID belonging to another tenant | Cannot read or modify unauthorized data |
| Stored filter | String previously saved in DB and reused | Still treated as data at sink; never concatenated into raw SQL |
| Performance | Valid yet resource-heavy filter | Appropriate timeout/quota/index prevents pool exhaustion |

### 11.3. End-to-End Testing

A meaningful test suite should run against a test database or isolated environment, verifying:

1. Valid requests return matching tenant rows in the right order.
2. Schema-invalid inputs trigger no unintended queries.
3. Tenant A requests never see Tenant B records.
4. Data containing special characters is searched and stored accurately.
5. No side effects occur when an operation is denied.
6. `OR`/`AND`, `JOIN`, grouping, and pagination never drop authorization constraints.
7. Queries stay within published resource limits.

There is no need to treat every quote character as a dangerous payload to block; the goal of testing is to **prove data is used strictly as data**.

## 12. Practical Code Review Guide

When reviewing query builder code, do not stop at `where()` calls that look safe. Trace the data:

1. **Source:** Does the value come from a request, partner, queue, CSV, or previously stored record?
2. **Schema:** Are all fields, types, enums, and bounds validated?
3. **Structure:** Can clients pick tables, columns, operators, raw expressions, joins, sorts, or aggregations?
4. **Mapping:** Are choices mapped through server-side allowlists?
5. **Binding:** Do values pass through parameter binding, or are they concatenated into SQL strings?
6. **Permissions:** Are tenant/owner/role conditions always applied and grouped logically?
7. **Cost:** Are limits, offsets, batch sizes, joins, timeouts, and quotas reasonable?
8. **Post-query:** Are results properly encoded when displayed, or safely handled when passed to shells, templates, or LLMs?

### Pull Request Checklist

- [ ] No untrusted input concatenated into SQL strings or raw expressions.
- [ ] All dynamic values bound separately; query builder/driver used via safe APIs.
- [ ] Table names, columns, operators, sort directions, aggregations, and joins come from code or allowlists.
- [ ] Requests parsed against explicit schemas; raw request objects never passed to **where**, **update**, or **aggregation**.
- [ ] Raw fragments are static constants with clear justification; all values inside them are bound.
- [ ] Wildcards/search grammars handled per contract; search semantics distinguished from SQL injection.
- [ ] `AND`/`OR` conditions grouped properly; tenant/owner restrictions cannot be bypassed by an `OR` branch.
- [ ] Pagination and batches bounded; queries have suitable indexes/timeouts/quotas.
- [ ] Least-privilege DB permissions; application authorization never relies on hard-to-guess IDs.
- [ ] Tests cover special characters, mistyped filters, invalid sorts, cross-tenant access, and stored query fragments.

## 13. Self-Assessment Questions

**Question 1.** A developer uses a query builder yet calls **whereRaw()** and directly concatenates a string from the request. Is the query safe?

**Answer:** No. A query builder exposing a raw API does not guarantee structure stays separate from data. The SQL portion must be an application-defined fragment, and values must pass via binding.

**Question 2.** Why can we not bind **ORDER BY $1** with the value **created_at DESC** to let clients pick column and sort direction?

**Answer:** Parameters normally represent values, not SQL identifiers or keywords. Map user choices to permitted columns and sort directions before constructing the query.

**Question 3.** An API uses prepared statements, yet the query condition is **tenant_id = A AND status = paid OR status = pending**. Is there still a risk?

**Answer:** Yes. Due to `AND`/`OR` precedence, the **status = pending** branch can escape the tenant restriction. That is a logic/authorization flaw even without SQL injection. Use parentheses or builder grouping callbacks.

**Question 4.** A keyword is safely bound into **ILIKE**. Why can a user entering **%** still cause the API to return unexpected results?

**Answer:** Binding prevents SQL injection, yet **%** is a wildcard in the `LIKE` pattern language. If business logic requires literal matching, escape wildcards per `ILIKE` rules; if wildcards are permitted, document clearly and cap query cost.

**Question 5.** A client sends **{"email":{"$ne":null}}** in a MongoDB system. If the backend passes the entire object as the filter, what can happen?

**Answer:** That object can be interpreted as a NoSQL operator rather than an email string. Require `email` to be a string via schema and construct the filter using server-controlled structure.

**Question 6.** An API uses a builder properly, limits results to 100 rows, and fetches orders only by **orderId**. Can tenant checks be skipped because `orderId` is a UUID?

**Answer:** No. A UUID does not prove authorization. The query must still scope resources by tenant/owner and caller role.

**Question 7.** A stored report holds a user-saved **sortExpression** field. When re-running the report, a developer passes that field into raw SQL because the data came from the DB. Is this safe?

**Answer:** No. Data in the DB can originate from untrusted sources. This is a **second-order injection** risk; map stored expressions to server-controlled choices, or design expressions parsed and validated under a strict grammar.

## Conclusion

**Safe query builders keep query structure under application control while external input supplies only validated values and selections.** Use parameter binding for data, allowlists for identifiers and operators, audit every raw fragment carefully, and preserve authorization predicates across every branch. Once a query is syntactically safe, still verify tenant scope, resource caps, and how retrieved data is used at downstream sinks. That is how a query builder becomes a genuine **Safe API** for injection prevention.
