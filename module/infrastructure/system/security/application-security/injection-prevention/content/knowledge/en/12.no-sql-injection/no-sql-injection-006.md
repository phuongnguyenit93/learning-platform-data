# Typed Query Builder: Building Typed NoSQL Queries to Prevent Injection

## 1. What Is a Typed Query Builder?

A **typed query builder** is a pattern for translating validated business criteria into a NoSQL query structure **controlled by the application**. Instead of passing an entire object, filter, or pipeline from the client into the database, the application accepts only choices with published types and semantics, then independently decides fields, operators, condition combinations, sorting, and execution steps.

In MongoDB, a query is typically a **BSON document** or JavaScript object:

```javascript
// Both query operators and field names are declared by the developer.
const filter = {
  status: "open",
  priority: { $gte: 3 }
};

const tickets = await collection.find(filter).toArray();
```

In this query, `$gte` means "greater than or equal." It is an **operator interpreted by the database**, not part of displayable string data.

If a client only needs to choose `status=open`, the API must not allow replacing the status value with an object such as:

```json
{
  "status": { "$ne": "closed" }
}
```

The object `{"$ne":"closed"}` means "not equal to closed" when placed in a filter slot MongoDB interprets as an operator. If the application intended to match **exactly** the `open` status yet accepted this object, the client has altered **query semantics** outside the API contract.

This lesson belongs to the **NoSQL injection** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module scope is preventing untrusted data from being interpreted as commands, queries, or executable syntax across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—combining parameterization, output encoding, testing, and context-aware defenses. For NoSQL, the focus here is **the boundary between input data and query languages expressed as objects**.

### Learning Objectives

1. Distinguish **values**, **field names**, **query operators**, **sorts**, **projections**, **update operators**, and **aggregation stages**.
2. Recognize operator injection when an expected API scalar is replaced by an object carrying query structure.
3. Understand why TypeScript types, BSON serialization, and driver generics **do not replace runtime validation**.
4. Write validators accepting `unknown` data and builders that use only validated enums and values.
5. Apply allowlists for fields, operators, pipelines, projections, and updates; while controlling permissions, query costs, and second-order injection.
6. Design unit and integration tests proving data cannot dictate unintended structure.

## 2. NoSQL Injection Can Happen Without SQL String Concatenation

A common vulnerable code pattern:

```javascript
// RISK: req.body.status can be a string, object, or array.
const tickets = await collection
  .find({ status: req.body.status })
  .toArray();
```

With body:

```json
{"status": "open"}
```

the application queries as expected. Yet if the body is:

```json
{"status": {"$ne": "closed"}}
```

then `status` is no longer a scalar string. In MongoDB's document-query API, this object becomes an operator condition. Neither single quotes, semicolons, nor SQL commands are needed for data to be promoted into **query structure**.

Another more dangerous pattern:

```javascript
// RISK: lets the client decide the entire filter.
const tickets = await collection.find(req.body.filter).toArray();
```

Now the client can control field names, logical predicates, operators, combinations, and even workload. Valid BSON serialization of that object does not make its structure an application-approved query policy.

### Positions That Can Be Controlled

| Position | Example Managed by Code | When Left to Arbitrary Client Choice |
| --- | --- | --- |
| Field value | `status: "open"` | Selector object replaces scalar |
| Operator | `$eq`, `$gte`, `$in` | Changes comparison, broadens scope |
| Condition combination | `$and`, `$or` | Alters business logic |
| Field name | `priority`, `createdAt` | Queries by out-of-policy fields |
| Sort | `createdAt: -1` | Alters sort fields/order, affecting results/cost |
| Projection | Picks returned fields | Returns unauthorized internal data |
| Update document | `$set` with fixed keys | Executes unintended update operators/fields |
| Aggregation pipeline | `$match`, `$group`, `$lookup` | Executes undesigned stages |

**No single syntax applies to all NoSQL databases.** MongoDB, Elasticsearch/OpenSearch, Couchbase, other document databases, and search DSLs have distinct parsers and APIs. This lesson uses **MongoDB and TypeScript** as the main examples, yet the general rule holds: never grant untrusted inputs authority to write query syntax.

## 3. "Typed" Does Not Mean "Validated"

TypeScript can declare:

```typescript
type TicketStatus = "open" | "pending" | "closed";

function searchByStatus(status: TicketStatus) {
  // The compiler knows the intended values.
}
```

However, data received from HTTP, JSON, webhooks, or legacy databases arrives at **runtime**. Type annotations are erased when TypeScript compiles to JavaScript; they do not validate requests automatically.

```typescript
type TicketStatus = "open" | "pending" | "closed";

// Wrong: type assertion changes only how the compiler views the variable.
const status = req.body.status as TicketStatus;
const filter = { status };
```

If `req.body.status` is `{"$ne":"closed"}`, `as TicketStatus` does not convert the object into a string. Similarly, the `Filter<Ticket>` generic in the MongoDB driver helps describe queries, yet **that type itself permits valid MongoDB operators**. Safety comes from **who chooses the operators**, not merely from the object having a TypeScript type.

The architecture needs two boundaries:

1. **Runtime schema validation:** accepts `unknown`, validates object shape, allowed keys, types, and value bounds.
2. **Typed query builder:** accepts the validated DTO and builds filter/sort/update objects from constants and server code branches.

```mermaid
flowchart TD
    A["HTTP/JSON/webhook input: unknown"] --> B["Parse per protocol"]
    B --> C{"Runtime validation"}
    C -->|"Wrong type/key/bound"| D["Controlled rejection"]
    C -->|"Valid"| E["Typed DTO"]
    F["Verified identity and permission scope"] --> G["Server-side typed query builder"]
    E --> G
    G --> H["Fixed filter, sort, projection"]
    H --> I["MongoDB driver"]
    I --> J["Return only authorized data"]
```

**Critical invariant:** handlers must never validate `parsed` and then pass `req.body` or the original JSON into the database. All downstream steps must consume **only the verified object**.

## 4. API Contract: Accept Business Choices, Not MongoDB Syntax

Suppose a ticket search API accepts JSON:

```json
{
  "status": "open",
  "minPriority": 3,
  "sortBy": "created",
  "direction": "desc",
  "limit": 20
}
```

Assumed contract:

| Field | Type | Business Rules |
| --- | --- | --- |
| `status` | Optional string | `open`, `pending`, or `closed` |
| `minPriority` | Optional number | Integer 1 to 5 |
| `sortBy` | Optional string | `created` or `priority` |
| `direction` | Optional string | `asc` or `desc` |
| `limit` | Optional number | Integer 1 to 50 |
| `tenantId` | Not accepted from payload | Derived from auth context |
| `ownerId` | Not accepted from payload | Authorization policy decided by server |

The API does not let clients send `filter`, `$or`, `$where`, `pipeline`, `projection`, or `sortExpression` as a general query language. If the product needs flexible filtering, design a **sub-language** with explicit fields, operators, types, and bounds.

Data parsed as valid JSON must still be validated for **business semantics**. For example, `minPriority=999` is a valid number yet outside the priority domain. Capping `limit` reduces result-transfer cost, though it does not guarantee every query is cheap.

## 5. TypeScript Example: Defining Types and Runtime Validators

### 5.1. Internal Types

```typescript
import { Collection, Filter, ObjectId, Sort } from "mongodb";

type TicketStatus = "open" | "pending" | "closed";
type SortKey = "created" | "priority";
type SortDirection = "asc" | "desc";

interface Ticket {
  _id: ObjectId;
  tenantId: ObjectId;
  ownerId: ObjectId;
  title: string;
  status: TicketStatus;
  priority: number;
  createdAt: Date;
}

interface TicketSearch {
  status?: TicketStatus;
  minPriority?: number;
  sortBy: SortKey;
  direction: SortDirection;
  limit: number;
}

interface TrustedActor {
  tenantId: ObjectId;
  userId: ObjectId;
}
```

`TrustedActor` may be constructed only from **server-authenticated identity/tenant data**. Never cast `req.body` to `TrustedActor` or let clients choose `userId`/`tenantId`. If the product uses group/ACL permissions, the context must carry the corresponding authoritative details.

### 5.2. Parsing Untrusted Data from `unknown`

```typescript
const SEARCH_FIELDS = new Set([
  "status",
  "minPriority",
  "sortBy",
  "direction",
  "limit"
]);

function parseTicketSearch(input: unknown): TicketSearch {
  if (
    typeof input !== "object" ||
    input === null ||
    Array.isArray(input)
  ) {
    throw new Error("Search body must be a JSON object");
  }

  const raw = input as Record<string, unknown>;

  for (const key of Object.keys(raw)) {
    if (!SEARCH_FIELDS.has(key)) {
      throw new Error("Unsupported search field");
    }
  }

  const status = raw.status;
  if (
    status !== undefined &&
    status !== "open" &&
    status !== "pending" &&
    status !== "closed"
  ) {
    throw new Error("Unsupported status");
  }

  const minPriority = raw.minPriority;
  if (
    minPriority !== undefined &&
    (
      typeof minPriority !== "number" ||
      !Number.isInteger(minPriority) ||
      minPriority < 1 ||
      minPriority > 5
    )
  ) {
    throw new Error("Invalid minPriority");
  }

  const sortBy = raw.sortBy === undefined ? "created" : raw.sortBy;
  if (sortBy !== "created" && sortBy !== "priority") {
    throw new Error("Unsupported sortBy");
  }

  const direction =
    raw.direction === undefined ? "desc" : raw.direction;
  if (direction !== "asc" && direction !== "desc") {
    throw new Error("Unsupported direction");
  }

  const limit = raw.limit === undefined ? 20 : raw.limit;
  if (
    typeof limit !== "number" ||
    !Number.isSafeInteger(limit) ||
    limit < 1 ||
    limit > 50
  ) {
    throw new Error("Invalid limit");
  }

  return { status, minPriority, sortBy, direction, limit };
}
```

This is a **real runtime validator** for a JSON object. Key properties:

- `status` can only be a scalar string in the enum—never an object `{"$ne":"closed"}`, array, `null`, or number.
- `minPriority` is an integer 1–5, with no implicit coercion of `"3"` into a number.
- `sortBy` and `direction` are **business choices**, not raw MongoDB field names or sort expressions.
- `limit` is capped; `Infinity`, decimals, strings, and oversized integers are rejected.
- Unknown keys are rejected, including operator names, `ownerId`, `tenantId`, and unpublished fields.
- The function **constructs a new object**; it never returns `raw` and never spreads client keys into queries.

If using Zod/Joi/JSON Schema validators instead of manual logic, explicitly configure **unknown key handling, coercion, types, null, bounds, and depth**. Writing a TypeScript interface without applying a runtime schema is insufficient.

### 5.3. Note on HTTP Query Strings

The example above assumes the input is a JSON body parsed into a JavaScript object by a standard parser. In a URL:

```text
GET /tickets?minPriority=3&limit=20
```

values initially arrive as strings `"3"` and `"20"`. When accepting query parameters, build a **dedicated adapter** that strictly parses numeric strings, checks parameter counts, and produces the DTO. Avoid `Boolean("false")` or loose coercion that changes value meaning relative to the contract.

## 6. Typed Query Builder: Operators Are Selected Only by the Server

Once the validator returns `TicketSearch`, downstream code never touches the raw request:

```typescript
function buildTicketQuery(
  criteria: TicketSearch,
  actor: TrustedActor
): { filter: Filter<Ticket>; sort: Sort; limit: number } {
  const filter: Filter<Ticket> = {
    tenantId: actor.tenantId,
    ownerId: actor.userId
  };

  if (criteria.status !== undefined) {
    filter.status = criteria.status;
  }

  if (criteria.minPriority !== undefined) {
    // Operator created by server; data has already been type-checked.
    filter.priority = { $gte: criteria.minPriority };
  }

  const field =
    criteria.sortBy === "created" ? "createdAt" : "priority";
  const dir: 1 | -1 = criteria.direction === "asc" ? 1 : -1;
  const sort: Sort = { [field]: dir, _id: dir };

  return { filter, sort, limit: criteria.limit };
}
```

**Why is this builder safer against operator injection?**

1. `tenantId` and `ownerId` come from a trusted principal, never from the client.
2. `status` is a validated string; operator objects have no path into `filter.status`.
3. `$gte` is **hardcoded** for an intentional business feature.
4. `sortBy` maps only to `createdAt` or `priority`, preventing arbitrary field names.
5. `direction` maps only to numeric `1` or `-1`.
6. `_id` acts as a secondary tie-breaker for deterministic ordering when documents share sort values.

This illustrates an **owner-only read** design. If the application permits teams/collaborators to read tickets, replace the permission predicate with the proper ACL/policy. Belonging to the same tenant **does not automatically grant** permission to read every ticket.

### 6.1. Executing the Query and Returning a Minimal DTO

```typescript
async function searchTickets(
  collection: Collection<Ticket>,
  rawInput: unknown,
  actor: TrustedActor
) {
  const criteria = parseTicketSearch(rawInput);
  const query = buildTicketQuery(criteria, actor);

  const rows = await collection
    .find(query.filter, {
      projection: {
        title: 1,
        status: 1,
        priority: 1,
        createdAt: 1
      }
    })
    .sort(query.sort)
    .limit(query.limit)
    .toArray();

  return rows.map((row) => ({
    id: row._id.toHexString(),
    title: row.title,
    status: row.status,
    priority: row.priority,
    createdAt: row.createdAt.toISOString()
  }));
}
```

Projection and response mapping avoid returning `ownerId`/`tenantId` and unnecessary internal fields in JSON responses. However, if `priority` or another field is restricted by permissions, the application still needs **field-level authorization**.

Do not treat `Collection<Ticket>` or `Filter<Ticket>` generics as a runtime firewall. What matters is **the origin of fields and operators** and validating input before constructing queries.

### 6.2. Wrong and Right Patterns at the Data Boundary

```typescript
// WRONG: casting request input is not runtime validation.
const criteria = req.body as TicketSearch;
const query = buildTicketQuery(criteria, actor);

// RIGHT DIRECTION: verify input before passing to builder.
const validated = parseTicketSearch(req.body);
const safeQuery = buildTicketQuery(validated, actor);
```

In a real service, handlers should translate validation errors into `400` or `422` per API conventions, keeping stack traces and sensitive queries out of responses.

## 7. Do Not Spread or Deep-Merge Client Queries

A concise design that easily breaks boundaries:

```typescript
// RISK: any key in the client-supplied filter enters the query.
const filter = {
  tenantId: actor.tenantId,
  ...req.body.filter
};
```

If the spread follows `tenantId`, the client can overwrite duplicate keys. Swapping the spread order avoids one overwrite vector, **yet still lets other keys and operators enter the query**:

```typescript
// Still a flawed design if req.body has not been validated.
const filter = {
  ...req.body,
  tenantId: actor.tenantId
};
```

Build a **new object containing only server-approved fields**, like `buildTicketQuery`. Avoid writing a custom `sanitizeMongoObject` function that mutates keys arbitrarily and then trusts the whole object; stripping a few characters can alter meaning and fails to constrain all valid engine structures.

### 7.1. Connection to Prototype Pollution

Special keys such as `__proto__`, `constructor`, and `prototype` can be dangerous in unsafe JavaScript **object-merging** utilities. That is **prototype pollution**, distinct from NoSQL operator injection, yet both can arise when applications trust object structures from clients.

The principle reducing both risks: validate key lists; avoid deep-merging untrusted objects into queries, configurations, or authorization contexts; construct internal data objects strictly from explicit fields.

## 8. When APIs Need Operator Selection: Design a Typed Sub-Language

A dashboard may let users filter by `priority >= 3`. The client should send business intent:

```json
{
  "field": "priority",
  "operator": "gte",
  "value": 3
}
```

Never let users send raw MongoDB syntax or unbounded expressions:

```json
{
  "field": "priority",
  "operator": "$gte",
  "value": { "$ne": 1 }
}
```

A fixed builder:

```typescript
type PriorityOperator = "eq" | "gte" | "lte";

interface PriorityRule {
  field: "priority";
  operator: PriorityOperator;
  value: number;
}

function buildPriorityFilter(rule: PriorityRule): Filter<Ticket> {
  if (rule.field !== "priority") {
    throw new Error("Unsupported filter field");
  }
  if (
    typeof rule.value !== "number" ||
    !Number.isInteger(rule.value) ||
    rule.value < 1 ||
    rule.value > 5
  ) {
    throw new Error("Invalid priority");
  }

  switch (rule.operator) {
    case "eq":
      return { priority: { $eq: rule.value } };
    case "gte":
      return { priority: { $gte: rule.value } };
    case "lte":
      return { priority: { $lte: rule.value } };
    default:
      throw new Error("Unsupported operator");
  }
}
```

**Important:** `PriorityRule` is an **internal** type. If the rule comes from HTTP, a **dedicated runtime validator** must check `field`, `operator`, and `value` before calling the builder; never use `req.body as PriorityRule`.

Every new operator must be evaluated for: business purpose, valid types, read permissions on referenced fields, length/list/depth limits, indexes, and query budget.

### 8.1. Multi-Status Filtering

If the product needs a condition "status is one of three values," code can generate `$in`:

```typescript
function statusesFilter(statuses: TicketStatus[]): Filter<Ticket> {
  if (
    statuses.length < 1 ||
    statuses.length > 3 ||
    !statuses.every(
      (s) => s === "open" || s === "pending" || s === "closed"
    )
  ) {
    throw new Error("Invalid status list");
  }

  return { status: { $in: statuses } };
}
```

This assumes `statuses` was already parsed as an array at the API boundary. It adds semantic checks before generating the query. Do not let clients supply arbitrary `$and`/`$or` trees, especially with unchecked depth or branch counts.

## 9. An Aggregation Pipeline Is a Data-Processing Program

MongoDB aggregation pipelines take multiple stages, such as:

```javascript
const pipeline = [
  { $match: { tenantId: trustedTenantId, ownerId: trustedUserId } },
  { $group: { _id: "$status", count: { $sum: 1 } } },
  { $sort: { _id: 1 } }
];

const counts = await collection.aggregate(pipeline).toArray();
```

This is **processing control structure**, not displayable data. Never accept raw pipelines from requests:

```javascript
// RISK: client can specify arbitrary stages or expressions.
const rows = await collection.aggregate(req.body.pipeline).toArray();
```

Depending on database privileges and supported stages, uncontrolled pipelines can broaden data scope, trigger expensive operations, or touch unintended collections. **Do not assume prepending `$match` makes arbitrary subsequent client stages safe.**

### 9.1. Builder with Fixed Stages

```typescript
import { Document } from "mongodb";

function buildStatusCountPipeline(
  actor: TrustedActor,
  criteria: TicketSearch
): Document[] {
  const { filter } = buildTicketQuery(criteria, actor);

  return [
    { $match: filter },
    { $group: { _id: "$status", count: { $sum: 1 } } },
    {
      $project: {
        _id: 0,
        status: "$_id",
        count: 1
      }
    },
    { $sort: { status: 1 } }
  ];
}
```

All stages and fields are decided by code. If users may pick a statistic type, the server should map enums like `countByStatus` or `countByPriority` to **pre-vetted pipelines**.

For stages involving other collections such as `$lookup`, evaluate authorization on **joined data as well**. Scoping the source collection by tenant is insufficient if the pipeline can pull sensitive data from another source into the results.

## 10. Sort and Projection Also Require Allowlists

### 10.1. Sorting Only by Defined Fields

```javascript
// RISK: sort fields and directions built by the client.
collection.find(filter).sort(req.body.sort);
```

Replace with `sortBy`/`direction` enums mapped to a MongoDB sort:

```typescript
const field =
  criteria.sortBy === "created" ? "createdAt" : "priority";
const direction: 1 | -1 =
  criteria.direction === "asc" ? 1 : -1;
const sort: Sort = { [field]: direction, _id: direction };
```

The secondary `_id` key makes ordering deterministic when documents tie on the primary sort value. For cursor pagination, cursor conditions must remain consistent with **fields, direction, collation, and filters**. Never let clients submit complex raw sort expressions simply because the UI offers multiple options.

### 10.2. Projection and Sensitive Fields

```javascript
// Do not accept arbitrary lists of returned fields.
collection.find(filter, { projection: req.body.projection });
```

If `view=summary` or `view=detail` is needed, declare:

```typescript
const SUMMARY_PROJECTION = {
  title: 1,
  status: 1,
  createdAt: 1
} as const;

const DETAIL_PROJECTION = {
  title: 1,
  status: 1,
  priority: 1,
  createdAt: 1
} as const;

function selectProjection(
  view: "summary" | "detail",
  canSeeDetail: boolean
) {
  if (view === "summary") return SUMMARY_PROJECTION;
  if (view === "detail" && canSeeDetail) return DETAIL_PROJECTION;
  throw new Error("View not authorized");
}
```

`view` must go through runtime validation; `canSeeDetail` must rely on **server policy**, never on the payload. Including a field in a technical allowlist does not automatically mean the user is authorized to view that field's data.

## 11. Update Builder: Clients Send Values, Not Update Operators

A flawed pattern:

```javascript
// RISK: client decides operators/fields to update.
await collection.updateOne(
  { _id: requestedId },
  req.body.update
);
```

If a feature only permits changing the title, the API should accept:

```json
{"title": "New Title"}
```

and the application builds `$set` itself without accepting arbitrary update structures:

```typescript
function parseObjectId(input: unknown): ObjectId {
  if (
    typeof input !== "string" ||
    !/^[0-9a-fA-F]{24}$/.test(input)
  ) {
    throw new Error("Invalid document ID");
  }
  return new ObjectId(input);
}

function parseTitle(input: unknown): string {
  if (
    typeof input !== "string" ||
    input.trim().length === 0 ||
    Array.from(input).length > 100
  ) {
    throw new Error("Invalid title");
  }
  return input;
}

async function renameMyTicket(
  collection: Collection<Ticket>,
  rawId: unknown,
  rawTitle: unknown,
  actor: TrustedActor
) {
  const id = parseObjectId(rawId);
  const title = parseTitle(rawTitle);

  return collection.updateOne(
    {
      _id: id,
      tenantId: actor.tenantId,
      ownerId: actor.userId
    },
    { $set: { title } }
  );
}
```

Result:
- ID and title are **validated values**; a 24-char hex ID is not by itself proof of authorization.
- `$set` and key `title` are **fixed syntax in code**.
- The write filter is constrained by `tenantId`/`ownerId` from the verified identity.
- The application checks `matchedCount` and handles errors per policy; if group/ACL permissions apply, enforce the corresponding logic.
- For state transitions or concurrently modified data, enforce status conditions or transactions to avoid updating on stale assumptions.

When allowing updates to nested fields, never accept arbitrary `profile.somePath` strings from clients. Map business choices like `displayName` to the fixed path `profile.displayName`; enforce **per-field update authorization** and field-specific data types.

## 12. Regex, Complex Conditions, and Availability

A search app might accept regex from users:

```javascript
// Never accept arbitrary regexes when the feature only needs string search.
const regex = new RegExp(req.body.pattern);
const rows = await collection.find({ title: { $regex: regex } }).toArray();
```

Even without operator injection in the sense of injecting MongoDB keys, client-chosen regexes can produce **unintended search semantics** or exhaust resources. Complex regexes, large datasets, missing indexes, and wide wildcards can impact availability.

When only text search is needed:
1. Prefer field/index searches and APIs suited to the feature.
2. If regex must be used, bound length, escape metacharacters for **literal substrings**, restrict complexity, and inspect query plans.
3. Enforce result limits, query timeouts, and actor quotas.
4. Never equate escaping metacharacters with **authorization** or performance guarantees.

Case-insensitive matching, language collations, and Unicode behavior must be defined explicitly per engine. Never blindly lowercase inputs and assume that blocks NoSQL injection.

## 13. Parsers and Canonicalization: Both Layers Must Agree on Data

### 13.1. URL Parsers Can Produce Objects

Some query-string middleware interprets bracketed keys into nested structures:

```text
?status[$ne]=closed
```

This illustrates **shape-mismatch risk**. Not every framework converts that URL into a MongoDB operator object: behavior depends on the actual parser and configuration. Always inspect the **data the handler actually receives** before passing it to a builder.

### 13.2. Duplicate Fields, Null, and Implicit Types

```text
?status=open&status=closed
```

Frameworks may take the first value, take the last, or produce an array. If the validator checks one representation while the consumer reads another, the boundary weakens. For single-value fields, **reject duplicate parameters**, or publish and enforce an explicit rule.

Distinguish **missing fields**, `null`, empty strings, arrays, objects, and mismatched types. In JSON, `minPriority:3` and `minPriority:"3"` are distinct; if an API permits type conversion, make it an **explicit parsing step**.

### 13.3. Never Validate Once and Then Use Raw Input

Anti-pattern:

```typescript
const validated = parseTicketSearch(req.body);

// WRONG: discards validated result and passes raw payload to driver.
const rows = await collection.find(req.body).toArray();
```

Pass `validated` into the builder. Avoid re-decoding query parameters, deep-merging stored inputs into filters, or normalizing after validation without rechecking. **Data from a database does not automatically become trustworthy query structure either.**

## 14. Authorization and Database Privileges Are Separate Defense Layers

A filter free of operator injection can still read data without authorization if permission checks are missing:

```typescript
// ID is parsed safely, yet owner/tenant check is missing.
const rows = await collection.find({
  _id: parseObjectId(req.params.id)
}).toArray();
```

An illustrative owner-only policy:

```typescript
const rows = await collection.find({
  _id: parseObjectId(req.params.id),
  tenantId: actor.tenantId,
  ownerId: actor.userId
}).toArray();
```

This is **object-level authorization**. If tickets are shared among users, enforce the proper ACL or group check rather than hardcoding owner-only when business rules allow shared reads. Principles to preserve:

- `tenantId`, `ownerId`, and roles **must never be trusted from the request** merely because they have the right type.
- `read`, `update`, `delete`, and `export` permissions can differ.
- Permission to view a ticket does not grant permission to view all internal fields.
- Never return the entire document and hide sensitive fields only on the frontend.
- Runtime database accounts need **least privilege**, without admin rights or access to unrelated collections.
- Updates must enforce permissions/state at the write point; consider transactions or conditional updates.

**Schema validation, typed builders, and database authorization are three distinct measures.** A test rejecting a `$ne` object does not prove the API restricts which tickets the query is authorized to return.

## 15. Comparison with SQL Parameterization and Other Injection Sinks

In SQL, drivers typically separate values via parameter binding:

```python
cursor.execute(
    "SELECT id FROM tickets WHERE status = %s",
    (status,)
)
```

In MongoDB, the driver takes a **query object**, so an object placed in a value slot can simultaneously act as **operator structure**. `collection.find({status:value})` does not guarantee `value` is a string unless the application validates it at runtime.

A typed query builder shares the **same architectural goal** as parameterized SQL: keeping structure under application control and confining data to value slots. Yet never claim they provide identical guarantees to SQL placeholders.

| Context | Risk If Data Becomes Syntax | Context-Appropriate Defense |
| --- | --- | --- |
| **MongoDB/NoSQL** | Out-of-contract objects, operators, pipelines, or updates | Runtime schema, typed builder, allowlist |
| **SQL** | Data concatenated into SQL text | Prepared statements for values, identifier allowlists |
| **OS command** | Data string becomes command/shell syntax | Structured `argv` APIs, fixed executable, option control |
| **LDAP/XPath** | Data becomes filter/expression syntax | Target-grammar escaping or binding |
| **Template** | Data parsed as template source | Trusted templates, variable binding |
| **XSS/HTML** | Data parsed as HTML/JS | Output encoding, safe DOM APIs, suitable sanitizers |
| **Prompt injection** | External content becomes authoritative instruction | Separate trust levels, code-enforced tool authorization |

If MongoDB results feed into HTML, templates, commands, or LLM workflows, continue protecting at the **next sink**. Passing through BSON serialization does not make data safe HTML or trusted instructions.

## 16. Testing the Typed Query Builder

### 16.1. Test Matrix

| Scenario | Check | Expected Outcome |
| --- | --- | --- |
| `status="open"` | Enum string | Accepted |
| `status={"$ne":"closed"}` | Operator-like object | Rejected at runtime |
| `status=["open"]` | Array instead of scalar | Rejected |
| `status=null` | Null vs. missing | Rejected per contract |
| JSON with `$or` key | Unknown key/operator | Rejected |
| JSON with `tenantId` or `ownerId` | Client self-declares scope | Rejected |
| `minPriority=3` as number | Valid value | Builds server-owned `$gte` condition |
| `minPriority="3"` as string | No implicit coercion | Rejected |
| `minPriority=0` or `6` | Bounds 1–5 | Rejected |
| `sortBy="priority"` | Field allowlist | Sorts only by `priority` |
| `sortBy="$where"` | Field outside allowlist | Rejected |
| `direction="desc"` | Sort direction | Uses `-1` |
| `limit=0` or `100000` | Result range | Rejected |
| Duplicate `status` query param | Parser consistency | Rejected or handled per contract |
| Oversized `$in` list | Complexity | Rejected before query |
| Title containing `$` as text | Update builder | Stores literal value via fixed `$set` |
| User A reads B's ticket | Object-level authorization | Does not return unauthorized ticket |
| View requests internal field | Field-level authorization | Unauthorized field not returned |
| Stored input has operator-like object | Second-order injection | Revalidated; never used directly as query |
| Overly complex regex or pipeline | Availability | Bounded by policy |

### 16.2. Node.js Unit Test Example

Assuming `parseTicketSearch` and `buildTicketQuery` are exported from the implementation module:

```typescript
import test from "node:test";
import assert from "node:assert/strict";
import { ObjectId } from "mongodb";
import {
  parseTicketSearch,
  buildTicketQuery
} from "./ticket-query.js";

test("parses a valid query", () => {
  const parsed = parseTicketSearch({
    status: "open",
    minPriority: 3,
    sortBy: "created",
    direction: "desc",
    limit: 10
  });

  assert.equal(parsed.status, "open");
  assert.equal(parsed.minPriority, 3);
  assert.equal(parsed.limit, 10);
});

test("rejects operator-like and unknown values", () => {
  const badInputs: unknown[] = [
    { status: { $ne: "closed" } },
    { status: ["open"] },
    { status: null },
    { $or: [{ status: "open" }] },
    { tenantId: "another-tenant" },
    { minPriority: "3" },
    { sortBy: "$where" },
    { direction: "desc,extra" },
    { limit: 100000 }
  ];

  for (const input of badInputs) {
    assert.throws(() => parseTicketSearch(input));
  }
});

test("builds only approved fields and operators", () => {
  const actor = {
    tenantId: new ObjectId("507f1f77bcf86cd799439011"),
    userId: new ObjectId("507f191e810c19729de860ea")
  };
  const parsed = parseTicketSearch({
    status: "open",
    sortBy: "created",
    direction: "desc"
  });

  const query = buildTicketQuery(parsed, actor);
  assert.deepEqual(query.filter.tenantId, actor.tenantId);
  assert.deepEqual(query.filter.ownerId, actor.userId);
  assert.equal(query.filter.status, "open");
  assert.deepEqual(query.sort, { createdAt: -1, _id: -1 });
  assert.equal(query.limit, 20);
});
```

These test **validation and builder logic**, not MongoDB itself. Real projects need appropriate Node/TypeScript/driver setup and import paths. Never treat `as TicketSearch` or a passing mock as proof that an endpoint validates network inputs.

### 16.3. Integration Tests with MongoDB

Create **synthetic** documents including tickets across two tenants, multiple owners, statuses, and priorities. Verify that:

1. `{"status":{"$ne":"closed"}}` is rejected **before** the driver receives any filter.
2. Valid query `minPriority=3` uses only server-created `$gte` and returns expected records.
3. Sorting by `createdAt` or `priority` with `_id` produces deterministic ordering.
4. A user cannot read or modify tickets outside their tenant/owner/ACL.
5. Projections and response DTOs do not leak internal fields.
6. Updates use only `$set` with defined keys and reject client-supplied update documents.
7. Aggregations contain only server-declared stages.
8. Queries respect result limits, timeouts, and performance targets on test data.

You can use spies/mocks to inspect **the filter passed to the driver** and test against a real database to verify **BSON/operator semantics**. A unit test checking only function calls cannot prove the full injection and authorization boundary.

### 16.4. Fuzz and Property-Based Testing

Cases to generate automatically: nested objects and arrays; keys with `$`, `.__proto__`, or dots; extreme numbers; null/booleans; very long strings; large lists; unknown keys; discrepancies between JSON bodies and URL query parsers.

Invariant to prove: **the parser either rejects the input or produces a validly typed/bounded DTO; the builder never emits fields, operators, or stages outside the server-defined set**. Bound test resources and run only in authorized environments.

## 17. Operations and Blast-Radius Limits

Even queries safe from operator injection can exhaust resources or leak data if other layers are missing:

- **Indexes:** design around tenant/owner/status and sort orders; measure with query plans/`explain`.
- **Limits:** `limit`, filter depth, `IN` element counts, aggregation complexity, pagination.
- **Timeouts:** use mechanisms like `maxTimeMS` where suitable, and verify queries actually get bounded.
- **Quotas/rate limits:** prevent one actor from repeating heavy queries.
- **Least privilege:** database logins hold privileges only on required collections and operations.
- **Observability:** log query types, validation errors, result counts, and latency; avoid logging sensitive data indiscriminately.
- **Data minimization:** return minimal required fields and enforce permissions on caches and exports.

A `limit=20` does not guarantee a fast query because the engine may scan or sort many documents before returning 20 rows.

### Second-Order NoSQL Injection

A filter saved by a user in the database or arriving via webhook remains untrusted data:

```javascript
const savedFilter = reportConfig.filter;

// RISK if savedFilter contains unapproved query structure.
const rows = await collection.find(savedFilter).toArray();
```

If the product allows saving search criteria, store a **versioned/schema-backed business DTO**, revalidate it on read, and **compile it using the current typed query builder**. Never save an arbitrary MongoDB filter and assume it is safe because the database stored it.

## 18. Applied Scenario: Multi-Tenant Reporting

A dashboard supports:

```json
{
  "statuses": ["open", "pending"],
  "minPriority": 2,
  "sortBy": "priority",
  "direction": "desc",
  "view": "summary"
}
```

Risky design:

```javascript
const filter = {
  tenantId: currentUser.tenantId,
  ...req.body.filter
};
const rows = await collection
  .find(filter, { projection: req.body.projection })
  .sort(req.body.sort)
  .toArray();
```

Here, the client can influence filter, sort, and projection structures; additionally, result bounds and field-level authorization are absent.

Proper design direction:

1. **Runtime schema** accepts only `statuses`, `minPriority`, `sortBy`, `direction`, and `view`; rejects other keys.
2. **Enums and ranges:** valid statuses, capped array length, priority integer within range.
3. **Typed builder:** server constructs `$in` and `$gte` on fixed fields.
4. **Authorization:** tenant/owner/ACL derived from verified principal; never from payload.
5. **Sort:** map business keys to fixed fields/directions; add a tie-breaker.
6. **Projection:** map `view` to controlled structures; permit only fields authorized for the caller.
7. **Report pipeline:** stages defined by the server; no arbitrary JSON pipelines.
8. **Availability:** limit, indexes, timeouts/quotas, and slow-query controls.
9. **Testing:** test operator-like objects, unknown keys, cross-tenant users, long lists, and reused stored data.

**Self-check questions:** Why is `Filter<Ticket>` insufficient to protect unvalidated JSON? If the client sends `sortBy=internalNotes`, who decides whether that field may be used? If `$lookup` brings in data from another collection, where must permissions be checked? If an operator object was already saved in the database, does it automatically become a trusted query?

## 19. Key Takeaways

**A typed query builder keeps the NoSQL query language under the application's authority.** When an API needs only scalars, objects such as `{"$ne":"closed"}` must be rejected at runtime. When an API needs comparisons, dynamic fields, sorting, projections, or aggregations, define a **typed, allowlisted sub-language** and let the server generate operators and stages.

The decisive factor is not "using TypeScript," "BSON serialization," or "using the MongoDB driver," but **runtime validation + server-owned structure + using only the validated DTO**.

A typed query builder does not replace **authorization, least privilege, semantic validation, resource limits, or output encoding**. Whenever data enters another interpreter—such as SQL, shell, LDAP/XPath, templates, HTML, or LLM tool workflows—continue defending appropriately for the target context.

During code review, ask: **"Was this object built from validated business selections, or is it itself a piece of client-supplied query language being executed directly?"**
