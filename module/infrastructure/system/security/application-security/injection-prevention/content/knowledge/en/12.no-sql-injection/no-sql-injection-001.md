# What is NoSQL Injection? When Untrusted Data Becomes Query Structure

> **Chapter:** NoSQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Focus:** Nature, root conditions, impact, examples, and defenses against NoSQL injection in applications using document, key-value, search, and non-SQL query languages.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **NoSQL injection** and distinguish it from SQL injection: an input string does not need SQL syntax for injection to occur.
2. Identify where user data can be interpreted as **operators**, **filter objects**, **expressions**, **scripts**, or **pipelines** of a database management system.
3. Analyze risks from JSON objects instead of strings, MongoDB operators, dynamic queries, uncontrolled updates, and previously stored data.
4. Design schema validation and query builders so only values are allowed to vary, while query structure is controlled by the server.
5. Combine injection prevention with authentication, record/tenant authorization, resource limits, error handling, and logging.
6. Test for type mismatches, unexpected operators, special characters, nested filters, and cross-account access.

## 1. The Concept of NoSQL Injection

**NoSQL injection** is a class of vulnerabilities that occurs when untrusted input is inserted into a NoSQL database query or operation in a way that **alters the structure, operators, or execution semantics beyond what the application permits**.

In SQL injection, learners often see scenarios where an input string is concatenated into a SQL statement. In NoSQL, the danger can appear without a single quotation mark: a **JSON object** with a field starting with a query-language control character can be interpreted by the database engine as a query condition instead of an ordinary value.

Consider an example with a document database using a MongoDB-style query object:

```js
// Business intent: find an account whose email exactly equals a string.
const account = await accounts.findOne({
  email: input.email
});
```

This statement is only valid under the assumption that `input.email` is a **string**. If the client is allowed to send an object instead of a string, the argument at `email` can become **a query condition** interpreted by the driver/database.

An email string such as `"mai@example.test"` is a value; an object such as `{"$ne": null}` in MongoDB query syntax means a **not-null** condition. If the application does not distinguish between these two types, it has handed operator selection over to the sender.

**Key takeaway:** NoSQL injection is a problem of **the boundary between data and query language**, not merely a problem of special characters inside strings.

### Not Every NoSQL System Shares the Same Syntax

"NoSQL" is not the name of a single unified query language. Different database engines have different models:

| Technology Group | Common Query Form | What Must Be Protected |
|---|---|---|
| Document databases, e.g., MongoDB | JSON/BSON filters, aggregation pipelines, update documents | `$...` operators, object shapes, stages, update operators, scripts. |
| Search engines like Elasticsearch/OpenSearch | JSON Query DSL, filters, scripts, query strings | Scope of DSL configurable by the client; scripts and query-string syntax. |
| Graph databases like Neo4j | Cypher and query parameters | Do not concatenate values into Cypher text; constrain dynamic identifiers/labels/types. |
| Key-value stores or caches like Redis | Individual commands and arguments, sometimes with Lua scripts | Do not let clients choose arbitrary commands/scripts/key names or access scopes. |
| Wide-column databases | Dedicated APIs/queries, e.g., CQL in some systems | Choose appropriate bound APIs and policies; CQL is not MongoDB syntax. |

This lesson uses **MongoDB** as the primary example because query objects clearly illustrate structural flaws. Do not assume that `$ne` or `$where` exists in every NoSQL product; defenses must be based on the **actual language and API**.

## 2. How Does NoSQL Injection Differ from SQL Injection?

Both violate the same principle: **external input must not decide query syntax**. The difference lies in how the application constructs queries and how the database interprets data.

| Aspect | SQL Injection | NoSQL Injection |
|---|---|---|
| Common query form | SQL strings or query builders | JSON/BSON objects, Query DSLs, expressions, or query-language strings. |
| Source of dangerous structure | Strings concatenated into SQL text | Objects/operators, stages, scripts, dynamic fields/conditions, or query text. |
| Example of broken boundary | `"WHERE name = '" + input + "'"` | `findOne(req.body)` or `findOne({email: req.body.email})` without type checking. |
| Primary defense | Prepared statements, bound values, identifier allowlists | Strict type schemas; server-built fixed queries, binding/parameters where supported, operator/field allowlists. |
| Risks beyond injection | Unauthorized access, heavy queries | Similar; plus scenarios where operators/aggregations/updates are controlled. |

In MongoDB, using the driver to send a normal **BSON string** keeps that string as data; a quotation mark in an email does not automatically become a query condition. The mistake is typically **passing an entire object whose structure is decided by the client** into a database API, or concatenating input into a script/query-language string and having the database execute it.

## 3. Data Flow Causing NoSQL Injection

An API receiving JSON data can go through the following steps:

```mermaid
flowchart TD
    A["Browser / partner / file / queue"] --> B["HTTP body or query parser"]
    B --> C{"Validated for exact type and schema?"}
    C -->|No| D["Arbitrary object/array/operator"]
    D --> E["Passed directly into find, update, aggregate"]
    E --> F["Query structure influenced by client"]
    C -->|Yes| G["String/number/enum per contract"]
    G --> H["Server builds fixed filter/stage"]
    H --> I["Database receives only permitted values"]
    I --> J["Check authorization and resource limits"]
```

**Untrusted** sources are not limited to `req.body`. Data from query strings, forms, JSON files, webhooks, queues, logs, stored databases, or third-party services can all affect queries.

For example, a query parser supporting bracket syntax can turn an HTTP parameter that looks like a string into a **nested object**, depending on the framework and configuration. Therefore, frontend validation or assuming "query parameters are always strings" is insufficient. Check the actual values received on the server and **define how duplicate keys, unknown fields, arrays, and objects are handled**.

### The Trust Boundary Must Hold End-to-End

1. **Intentional protocol parsing:** specify whether JSON, form data, or query strings are supported; do not decode repeatedly outside the contract.
2. **Runtime validation:** which fields are strings, enums, numbers, ID arrays, or objects with a specific schema?
3. **Server-side query construction:** collection names, fields, operators, stages, and sorts are chosen by application code.
4. **Authorization checks:** user/tenant/owner comes from a verified identity, not a self-declared field.
5. **Query cost limits:** row counts, nesting depth, condition counts, timeouts, and response sizes.
6. **Output control:** results read from NoSQL must still be escaped/encoded appropriately for HTML, templates, or other APIs.

NoSQL injection typically involves **step 3**, but missing any of the other steps can also create severe security impact.

## 4. Basic Example: Operator Injection in MongoDB

### 4.1. What the Application Intends

Suppose an API looks up an account by email:

```json
{"email":"mai@example.test"}
```

The code below is problematic when `email` is not type-checked:

```js
// UNSAFE if req.body.email can be an object.
const account = await accounts.findOne({
  email: req.body.email
});
```

### 4.2. When Data Carries Query Structure

An object containing a MongoDB operator has a different meaning from an email string:

```json
{"email":{"$ne":null}}
```

In the MongoDB Query Language, `$ne` is the "not equal" operator. When such an object enters the `email` condition slot, it can cause the database to select documents matching **email not equal to null**, instead of one exact email. With `findOne`, the result also depends on the data and access order; one should not assume it always returns one specific account.

This is an example illustrating the risk of **operator injection**, not a mechanism guaranteed to work across every NoSQL system. The enabling condition is that the backend **accepted an object** sent by the client in a position that should only hold a string.

### 4.3. Fix: Strict Type-Checking Schema

```ts
import { z } from "zod";

const lookupSchema = z.object({
  email: z.string().trim().email().max(254)
}).strict();

async function findAccount(rawBody: unknown) {
  const { email } = lookupSchema.parse(rawBody);

  return accounts.findOne({
    email: email
  });
}
```

When `email` can only be a string, an object containing `$ne` is **rejected at the boundary**. The filter structure `{ email: ... }` is controlled by the application.

Note: syntactic email validity does not prove the email belongs to the user. The API must also enforce authorization and limit the types of information returned. If emails are stored in canonical form for lookup, both registration and lookup must use the **same canonicalization policy**.

## 5. Passing the Whole Request Body into a Query: A Common Anti-Pattern

An easy mistake to make:

```js
// UNSAFE: lets the caller choose the entire filter.
const user = await users.findOne(req.body);
```

With this design, the sender does not merely supply a **value**; they can decide the **search fields, nested objects, and operators** of the query. A syntactically valid JSON payload is not necessarily valid for business logic.

Variants to watch for in code review:

```js
// Passing a client-created structure directly as the query.
await orders.find(req.body.filter).toArray();

// Letting the client control the entire update document.
await users.updateOne(
  { _id: targetId },
  req.body.update
);

// Accepting a raw aggregation pipeline from the request.
await reports.aggregate(req.body.pipeline).toArray();
```

The examples above are **not automatically exploitable in every case**, but they expose a massive query-control surface. Safety depends on whether the application precisely controls structure, operators, permissions, and resources. A specialized analytics endpoint may permit a structured set of filters, but it needs **per-node schema/allowlist validation**, not an arbitrary query DSL.

### Alternative Approach

The API should accept **business intent**, for example:

```json
{
  "status": "open",
  "minTotalCents": 100000,
  "sort": "newest",
  "pageSize": 20
}
```

The backend validates that `status` is an enum, `minTotalCents` is a bounded integer, `sort` is a predefined option, and `pageSize` is capped. Then the backend constructs the query itself:

```js
const filter = {
  tenantId: auth.tenantId,
  status: "open",
  totalCents: { $gte: 100000 }
};

const cursor = orders.find(filter)
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

In this example, `$gte` is a **fixed operator in server code**, not an operator from the client. The value `100000` is illustrative and will be replaced by the validated number. Having the `$gte` operator in a query **does not equal** NoSQL injection; the risk is allowing the sender to choose operators or structure outside policy.

## 6. Forms of NoSQL Injection and Related Flaws

### 6.1. Operator Injection

MongoDB uses operators such as `$eq`, `$ne`, `$gt`, `$in`, `$or`, and `$regex`. They carry syntactic meaning in specific query positions.

If an input expected to be a string/number is actually an object containing an operator, the application may evaluate a different condition than intended.

**Defense:** check actual data types, reject arbitrary objects in scalar fields; build permitted operators on the server; validate enums and value ranges.

### 6.2. Query-Structure Injection

Some APIs allow clients to send `filter`, `sort`, `projection`, or aggregation stages as JSON objects. Passing this structure straight to the driver allows the sender to alter filtering conditions, returned columns, or calculations.

**Defense:** do not expose a "general-purpose database query" interface if the product only needs business filtering; use an application-defined **restricted DSL** with recursive schema checks, field/operator allowlists, and depth limits.

### 6.3. Expression/Script Injection

Some data engines support executing **expressions or scripts** (such as server-side JavaScript mechanisms, search scripts, or engine query text). If the application concatenates user strings into source code/scripts, the issue resembles **code injection**.

For MongoDB, server-side JavaScript features like `$where` should be avoided in new application code when not strictly required. Behavior and support depend on version/configuration; do not treat `$where` as a normal filtering API safe for string interpolation.

**Defense:** use standard query operators and APIs, do not construct script source from input, disable in-database code execution if unnecessary, and restrict DB account privileges.

### 6.4. Update-Operator Injection and Mass Assignment

In MongoDB, update operations use operators such as `$set`, `$inc`, and `$unset`. If clients can send a raw update document, they can propose changing fields outside the contract.

```js
// UNSAFE: lets the client control update operators.
await accounts.updateOne(
  { _id: accountId },
  req.body
);
```

This can be both **NoSQL query/update injection** and a **mass assignment/authorization bug**: for example, changing an account's role, tenant, or lock state that the user is not authorized to modify.

**Defense:** build the update object from specific validated fields, do not use `...req.body` or arbitrary spreading into `$set`; verify permissions on the target resource.

### 6.5. Regex and Resource-Intensive Queries

A structurally safe query can still exhaust resources if clients can supply complex regex patterns, huge `$in` lists, many `$or` branches, or sorts on unindexed fields.

This is not strictly injection in the sense of altering query syntax, but it is an important part of **input defense and DoS prevention**.

**Defense:** avoid allowing arbitrary regex when literal string matching suffices; limit lengths, number of operators/conditions, record counts, timeouts, and ensure proper indexes. If full-text search is required, use a dedicated search API with scoped permissions.

### 6.6. Injection in Graph Queries and Search DSLs

NoSQL injection is not limited to MongoDB:

- **Cypher/graph:** concatenating strings into queries can alter expressions. Bind values via the parameter API; dynamic labels, relationship types, or identifiers must use allowlists/safe syntax per the driver.
- **Elasticsearch/OpenSearch:** accepting raw Query DSL from clients can permit querying unintended fields, scripts, or sorts/aggregations. Build the DSL from business choices and cap costs. With `query_string`, characters with search-language meaning behave differently from a literal string value.
- **Redis/Lua:** do not interpolate input into Lua scripts or let clients choose administrative commands; use command APIs and restrict key namespaces and permissions.

A single generic filter like "strip `$` characters" cannot work for everything. Each API has its own syntax, so **defenses must match the sink**.

## 7. Authentication Example: Do Not Let a Filter Decide Login

A login system must prove two independent things: the account exists and the caller knows a valid authentication secret.

A legacy anti-pattern is passing the username and password directly from the request into a database filter:

```js
// Legacy flawed design example: trusts input types and implies
// querying passwords directly, incompatible with storing password hashes.
const user = await users.findOne({
  username: req.body.username,
  password: req.body.password
});
```

Beyond operator injection when either field is an object, this pattern often leads to storing queryable plaintext passwords, violating the practice of storing **password hashes**.

### Better Design

1. Validate that `username/email` and `password` are **strings** with bounds.
2. Look up the account by the validated identifier field; the query structure is controlled by the server.
3. Read the found account's `passwordHash`, then verify the password with a suitable password-hashing algorithm (such as properly configured Argon2id or bcrypt), **never comparing plaintext passwords as query values**.
4. Check account status, MFA (if any), rate limits/brute-force protection, and login policy.
5. Do not let responses leak granular details on "whether the email exists" beyond product policy.

```ts
import { z } from "zod";

const loginSchema = z.object({
  email: z.string().email().max(254),
  password: z.string().min(1).max(1024)
}).strict();

async function checkCredentials(rawBody: unknown) {
  const { email, password } = loginSchema.parse(rawBody);

  const user = await users.findOne(
    { email, isActive: true },
    { projection: { email: 1, passwordHash: 1, isActive: 1 } }
  );

  // verifyPasswordHash is a function from a password hashing library
  // configured and tested in the real application.
  const valid = user
    ? await verifyPasswordHash(user.passwordHash, password)
    : false;

  if (!valid) {
    throw new Error("Invalid credentials");
  }

  return user;
}
```

This is an illustrative core, **not yet** including session issuance, MFA, timing defenses, rate limiting, or HTTP error handling. Never return `passwordHash` in an API response. In a real application, apply reasonable timing-attack mitigations for non-existent accounts, maintain a unique index on the email key according to canonicalization policy, and check permissions on every post-login action.

## 8. Safe MongoDB Search API Example with TypeScript and Zod

Suppose the application lets users search accounts within a verified tenant. Users can filter by `email`, `role`, and `pageSize`; they may not supply a raw MongoDB filter.

### 8.1. Data Contract

```ts
import { z } from "zod";
import type { Collection, Filter } from "mongodb";
import { ObjectId } from "mongodb";

const listSchema = z.object({
  email: z.string().trim().email().max(254).optional(),
  role: z.enum(["viewer", "editor"]).optional(),
  pageSize: z.number().int().min(1).max(50).default(20)
}).strict();

type Account = {
  _id: ObjectId;
  tenantId: string;
  email: string;
  role: "viewer" | "editor" | "admin";
  isActive: boolean;
  createdAt: Date;
};

type VerifiedAuth = {
  tenantId: string;
  canReadRoles: boolean;
};
```

The schema accepts **only supported fields**. `email` must be a string; `role` is an enum; `pageSize` is a bounded integer. If the request arrives via a query string, parse the string to a number using explicit rules before applying a numeric schema; avoid implicit coercion.

### 8.2. Server Builds Fixed Filter and Projection

```ts
async function listAccounts(
  rawBody: unknown,
  auth: VerifiedAuth,
  accounts: Collection<Account>
) {
  const input = listSchema.parse(rawBody);

  if (input.role !== undefined && !auth.canReadRoles) {
    throw new Error("Forbidden");
  }

  // tenantId must never be accepted from the client.
  const filter: Filter<Account> = {
    tenantId: auth.tenantId,
    isActive: true
  };

  if (input.email !== undefined) {
    filter.email = input.email;
  }

  if (input.role !== undefined) {
    filter.role = input.role;
  }

  const cursor = accounts
    .find(filter, {
      projection: {
        _id: 1,
        email: 1,
        role: 1,
        createdAt: 1
      }
    })
    .sort({ createdAt: -1, _id: -1 })
    .limit(input.pageSize);

  return cursor.toArray();
}
```

Security properties:

- Every field in `filter`, `projection`, and `sort` is **decided by server code**.
- `input.email` and `input.role` only enter **validated scalar value** slots.
- `auth.tenantId` comes from a verified identity/session and must match the caller's tenant permissions; never read from the body.
- `pageSize` is bounded, and the sort order includes a unique secondary tie-breaker `_id`.
- Projection avoids accidentally returning `passwordHash`, tokens, or sensitive data.
- Permission to view roles is checked separately; a filter alone does not prove the user may view every account in the tenant.

This is a service-level example, not a full Express route or authentication policy. Applications need strict error handling, pagination, indexed queries, and resource limits.

### 8.3. Dynamic Filters Can Still Be Safe

If an API needs to find orders with a minimum total:

```ts
const minTotalSchema = z.object({
  minTotalCents: z.number().int().min(0).max(1_000_000_000)
}).strict();

const { minTotalCents } = minTotalSchema.parse(rawBody);

const filter = {
  tenantId: auth.tenantId,
  totalCents: { $gte: minTotalCents }
};

const orders = await orderCollection.find(filter)
  .limit(50)
  .toArray();
```

The `$gte` operator is **a fixed part of the server-constructed query**. Only the `minTotalCents` value is supplied by the client, after validation as an integer within the allowed range. This is completely different from letting the client send arbitrary `{"totalCents":{"$gte":...}}` as a raw filter when the application has not defined and controlled a DSL.

## 9. Document Updates: Preventing Update Injection and Mass Assignment

In a profile-editing API, a user may change their display name but must not change their role or tenant. Dangerous code pattern:

```js
// Unsafe: passing the client object directly as the update payload.
await accounts.updateOne(
  { _id: new ObjectId(req.params.id) },
  { $set: req.body }
);
```

If the body includes `role`, `tenantId`, or `isActive`, the application can update unauthorized data. This issue can also compromise data integrity even when the request contains no `$...` operator at all. Therefore, **mass assignment must be prevented** alongside operator injection.

### Field-Controlled Update Pattern

```ts
import { z } from "zod";
import { ObjectId } from "mongodb";

const updateProfileSchema = z.object({
  displayName: z.string().trim().min(1).max(100)
}).strict();

const idSchema = z.string().regex(/^[a-fA-F0-9]{24}$/);

async function changeDisplayName(
  rawId: unknown,
  rawBody: unknown,
  auth: { tenantId: string; userId: string }
) {
  const id = idSchema.parse(rawId);
  const { displayName } = updateProfileSchema.parse(rawBody);

  // Real operations must also verify authorization on the account ID itself.
  const result = await accounts.updateOne(
    {
      _id: new ObjectId(id),
      tenantId: auth.tenantId,
      ownerId: auth.userId
    },
    { $set: { displayName } }
  );

  if (result.matchedCount === 0) {
    throw new Error("Account not found or not accessible");
  }

  return { updated: result.modifiedCount > 0 };
}
```

This example assumes the collection has an `ownerId` field and a rule that "only the account owner may rename it." If the product uses different permissions, substitute the appropriate policy; **never take `ownerId` from the body**. Both the `$set` structure and the `displayName` field are fixed on the backend.

**Additional considerations:** updates may need to check account status, version for optimistic concurrency, auditing, and tenant permissions. Checking `matchedCount` does not prove a request was authorized if the permission filter itself was constructed incorrectly.

## 10. Query DSLs, Aggregations, and Scripts Must Be Constrained

A reporting API may want to let users choose filters, groupings, sorts, or summary fields. That is a valid requirement, but **clients should not be allowed to send a raw aggregation pipeline**:

```js
// Risk: client controls every stage of the pipeline.
const results = await reports
  .aggregate(req.body.pipeline)
  .toArray();
```

A pipeline has many stages with capabilities far deeper than "filtering data": depending on the database engine and permissions, it can alter read scope, run computations, access other collections, or write results. Beyond injection, it creates authorization and DoS risks.

### Building Pipelines from a Business Schema

For example, an endpoint supporting only total revenue by approved status:

```ts
const reportSchema = z.object({
  status: z.enum(["paid", "refunded"]),
  maxGroups: z.number().int().min(1).max(20).default(10)
}).strict();

const input = reportSchema.parse(rawBody);

const pipeline = [
  {
    $match: {
      tenantId: auth.tenantId,
      status: input.status
    }
  },
  {
    $group: {
      _id: "$currency",
      count: { $sum: 1 },
      totalCents: { $sum: "$totalCents" }
    }
  },
  { $sort: { totalCents: -1 } },
  { $limit: input.maxGroups }
];

const results = await transactions.aggregate(pipeline).toArray();
```

The `$match`, `$group`, `$sort`, and `$limit` stages are defined by the server. The `status` and `maxGroups` values have passed validation. On real monetary data, enforce type and range checks on `totalCents` as well as refund semantics; this is only a query-structure pattern.

**Do not infer that a pipeline with a small `$limit` is always cheap:** `$group` or `$sort` stages may still process huge numbers of documents before returning a few groups. Indexes, timeouts, quotas, restricted database roles, and performance testing are still required.

### More Legitimate DSL Requirements

If the product needs advanced filtering, define a narrow grammar such as "`field` ∈ {status, category, totalCents}", "`operator` ∈ {eq, gte, lte} per field", "at most 5 conditions", and **translate that grammar into fixed queries**. Reject out-of-list operators or fields, and never let clients pass raw `$` keys or arbitrary script sources into MongoDB.

## 11. Stored Data Can Also Cause Second-Order Injection

Not all inputs to NoSQL come from the current request. A user may save a "saved search" or report configuration in the database, which a background job later reads and executes.

```js
// UNSAFE: savedFilter comes from an external source.
const savedFilter = await savedSearches.findOne({ _id: searchId });
const rows = await orders.find(savedFilter.query).toArray();
```

If `savedFilter.query` was ever permitted to hold an arbitrary MongoDB filter, the replay step can become **second-order injection**: a payload stored earlier is later interpreted as query structure.

Better design:

- Store structured choices according to a **business schema**: `status`, `minTotalCents`, `sort`.
- At execution time, **revalidate** the saved configuration against the current schema and version.
- Verify ownership of the saved search and data access permissions **at runtime**; a revoked permission must not be bypassed just because an old search was once valid.
- Build the filter on the server and attach tenant/owner/permission conditions.
- Never feed raw stored JSON directly into `find`, `update`, or `aggregate`.

Data "already in the database" is **not inherently trustworthy**. The same principle applies to SQL, HQL, template, and prompt injection whenever previously stored data is interpreted in later steps.

## 12. Misconceptions to Avoid

### 12.1. "There's no SQL, so there's no injection"

MongoDB, Elasticsearch, Cypher, and in-engine scripts all have **their own query languages**. Whenever an untrusted value is interpreted as an operator, expression, or script, the application can still suffer injection.

### 12.2. "Just strip `$` characters"

The `$` character is significant in certain MongoDB query positions, but it does not have equivalent meaning across all data types or databases. Stripping it globally can corrupt valid values and **does not prevent** a backend from accepting unauthorized filters, projections, or fields.

### 12.3. "All object-based queries are dangerous"

False. A server-constructed query object such as `{ email: validatedEmail }` is normal API usage. Risk arises when input is placed where it can dictate **operators or structure** outside the contract. The goal is to separate **server-created structural objects** from **client-sent scalar values**.

### 12.4. "TypeScript types are enough"

In TypeScript, `const email = req.body.email as string` does not verify types at runtime. JSON received over the network can be an object, array, or null. Use a runtime validator such as Zod, JSON Schema/Ajv, or an equivalent mechanism.

### 12.5. "With a schema, we don't need authorization"

A validly typed filter can still return another tenant's records if permission conditions are missing. Injection prevention and authorization checks are **two independent layers**.

### 12.6. "The database driver escapes everything automatically"

Drivers send BSON/JSON according to their API, but if code passes an arbitrary object as a query operator, the driver usually **executes the exact structure** it receives because it does not know your business intent. There is no universal "automatic escape" for a query object wholly chosen by the client.

### 12.7. "Base64 encoding or JSON stringifying makes it safe"

Base64 only changes representation, and JSON stringifying only produces JSON text; if the application later parses it back and uses it as a query DSL, the data can still become syntax. Canonicalization does not automatically remove operator control either.

### 12.8. "Limiting to one row prevents significant data leakage"

`findOne` or `limit(1)` does not check permissions. A document from outside the tenant can still be returned; even count/statistics operations can disclose unauthorized information.

## 13. Systematic Testing for NoSQL Injection

Testing must verify **correct types**, **correct query structure**, **correct permission scope**, and **absence of unintended side effects**.

| Test Group | Input or Condition | Expected Behavior |
|---|---|---|
| Valid value | `{"email":"mai@example.test"}` | Looks up only the exact email string. |
| Object in scalar field | `{"email":{"$ne":null}}` | Rejected by schema; never becomes an operator. |
| Array in scalar field | `{"email":["a","b"]}` | Rejected per contract. |
| Null instead of string | `{"email":null}` | Rejected unless the API intentionally supports null. |
| Unknown field | `{"email":"a@b.test","filter":{}}` | Reject out-of-schema field or ignore per defined policy; never convert into a query. |
| Raw filter | Client sends `$or` or `$where` at root | Not permitted to control query structure. |
| Bracket syntax in query | Query parser creates nested object | Server still checks runtime type, not just raw text. |
| Duplicate keys | Two `email` fields with different values | Parser/gateway applies consistent policy; no ambiguous interpretation. |
| Values with special chars | Quotes, `$`, or brackets in valid names | Treated as string data; does not alter query unexpectedly. |
| Long list | `ids` exceeds element limit | Rejected or batched per policy. |
| Complex regex | Long or CPU-heavy pattern | Disallow free-form regex when unneeded; timeout/quota takes effect. |
| Arbitrary sort/projection | Client selects sensitive field | Restricted by allowlist and permissions. |
| Role/tenant update | Client adds `role`, `tenantId` to profile update | Out-of-schema fields are not modified. |
| Out-of-contract aggregation | Client sends unexpected pipeline/stage | Not passed directly to the database. |
| Cross-tenant access | User A knows document ID of tenant B | Cannot read or modify B's data. |
| Saved search | Old filter contains arbitrary structure | Revalidated; raw query is never executed. |
| Downstream AI/template | Text field from NoSQL fed to HTML or AI tool | Still obeys sink-specific output encoding and permissions. |

### What to Observe in Integration Tests

1. Send requests **through the real HTTP endpoint**, covering both JSON bodies and query strings to verify parser behavior.
2. Inspect the **actual database query** via instrumentation in the test environment: filter structure is decided solely by code and all client values have exact expected types.
3. Use test data belonging to at least **two tenants**; confirm no unauthorized reads or updates occur.
4. Track **side effects**: number of modified records, emitted events, logged data, outbound requests, and background jobs.
5. Measure latency/cost when queries involve `$in`, regex, sorts, aggregations, or large limits.
6. Do not log passwords, tokens, or sensitive raw payloads in production logs when debug mode is on. Record only appropriate metadata for investigation.

**Do not rely solely on HTTP status codes.** An endpoint returning `400` after already running a query or updating a document still causes impact; tests must assert actual database state and side effects.

## 14. Practice Scenario: Account Lookup and Profile Update

An application has two endpoints:

- `POST /accounts/search` accepts JSON to find users by email/role.
- `PATCH /accounts/{id}` lets users change their own display name.

The development team wrote:

```js
// Search: client can send any object.
const accounts = await users.find(req.body).toArray();

// Update: client sends the entire update object.
await users.updateOne(
  { _id: new ObjectId(req.params.id) },
  { $set: req.body }
);
```

**Questions:**

1. Why does `find(req.body)` grant too much control over query structure?
2. What type must `email` have? How should an object containing `$ne` be handled?
3. If the client adds `tenantId` or `role` to the PATCH body, what could happen?
4. Why is validating a well-formed `ObjectId` alone insufficient to allow PATCHing an account?
5. If `role` is an API-supported filter, how can a set of roles be permitted without accepting raw operators?
6. If a saved search was previously stored in MongoDB, can a later job execute `savedSearch.query` verbatim?
7. If a list returns 20 rows, is it guaranteed that every row belongs to the caller's tenant?

**Suggested answers:** accept a schema with explicit fields; `email` is a string, `role` is an enum, `pageSize` is bounded. The backend constructs the query using server-permitted fields and binds the tenant from a verified identity. PATCH builds `$set` only for `displayName`, filtering by ID and ownership or an appropriate authorization policy. Saved searches must be revalidated and translated into fixed-structure queries. `limit(20)` only caps the row count; it does not replace tenant/permission conditions.

## 15. NoSQL Injection Review Checklist

- [ ] Identified the NoSQL engine, version, driver, query language, and actual sink points.
- [ ] All inputs from body/query/form/file/webhook/queue/stored database are treated as untrusted until validated.
- [ ] Scalar fields are type-checked at runtime; out-of-contract objects/arrays are rejected.
- [ ] Neither `req.body`, `req.query`, nor `savedSearch.query` is passed raw into `find`/`update`/`aggregate`.
- [ ] Field names, collections, operators, projections, sorts, stages, scripts, and query structure are server-managed or governed by a strict DSL allowlist.
- [ ] Operators such as `$gte`, `$in`, `$set`, etc. are created by code; clients supply only validated values.
- [ ] Input is never concatenated into JavaScript, Cypher, Query DSL, or database script source.
- [ ] Updates allow only authorized editable fields; no mass assignment of role, tenant, owner, or security flags.
- [ ] Authentication does not rely on raw query objects; passwords are hashed and verified securely.
- [ ] Tenant/owner/object authorization is independent of validation and row limits.
- [ ] Stored data and saved searches are revalidated when entering a sink (preventing second-order injection).
- [ ] Limits exist for condition count, nesting depth, ID count, pageSize, regex, timeouts, and quotas.
- [ ] Projections avoid returning sensitive data; `findOne` is not treated as an access check.
- [ ] Tests cover malformed JSON types, operator injection, duplicate keys, query parser behavior, aggregations, updates, and cross-tenant access.
- [ ] When outputs flow into HTML, LDAP/XPath, SQL, shell, templates, or AI, **context-appropriate** defenses continue to be applied.

## Key Takeaways

**NoSQL injection is the interpretation of untrusted data as control structure of a NoSQL query.** With MongoDB, risk typically arises when the backend allows client-supplied objects or operators to pass directly into `find`, `update`, or `aggregate`. Foundational defenses are **runtime type/schema validation, server-constructed query structures, option allowlists, and permission/resource limits**. Using NoSQL or an ORM does not make an application immune to injection; even if a string has been normalized, encoded, or previously stored, it must still be treated as data and passed only into context-appropriate safe APIs.
