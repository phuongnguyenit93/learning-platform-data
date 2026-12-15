# MongoDB Query Validation: Validating Queries to Prevent NoSQL Injection

## 1. Overview

**MongoDB query validation** is the practice of validating **data types, fields, structure, and permitted operators** before an application uses inputs to build MongoDB queries. The goal is to prevent data from HTTP requests, URLs, cookies, partner APIs, files, queues, or stored records from being interpreted as unintended **query control structure**.

In MongoDB, a filter is a document containing fields and values. Yet documents are also how many **query operators**—such as `$eq`, `$ne`, `$in`, `$gt`, `$or`, and `$regex`—are expressed. Consequently, a slot expecting an email string that accidentally accepts an object can change the meaning of the query.

```js
// Query constructed by the server from validated data.
const filter = {
  tenantId: verifiedTenantId,
  status: "active",
};
const rows = await db.collection("users").find(filter).toArray();
```

**NoSQL injection** happens when low-trust input enters a position the database interprets as a field, operator, expression, update document, or aggregation pipeline instead of an ordinary value. It does not need to break out of a SQL string with a single quote; the risk lies in **data shape** and APIs accepting structured expressions.

Within the **Injection Prevention** module, the unifying principle from SQL/NoSQL to OS command, LDAP, XPath, template, XSS, and prompt injection is separating **untrusted data** from **authoritative syntax/instructions**. For MongoDB, the primary approach is runtime schema validation, server-side filter construction from approved components, authorization checks, and resource limits.

After this lesson, readers will be able to identify operator injection, validate scalars vs. objects properly, protect `find`, `updateOne`, and `aggregate` operations, implement solutions using Node.js/Zod/MongoDB driver, and design tests verifying no out-of-scope data is exposed.

## 2. Trust Boundary of a MongoDB Query

```mermaid
flowchart LR
    A["HTTP client / file / external API"] --> B["Parser and request limits"]
    B --> C["Runtime schema: type, enum, range"]
    C --> D["Authentication, authorization"]
    D --> E["Server builds filter, sort, projection, update"]
    E --> F["MongoDB driver"]
    F --> G["MongoDB with least privilege"]
```

| Surface | Input Example | Risk If Used Directly |
| --- | --- | --- |
| Scalar filter | `email`, `status`, `price` | An object containing operators is interpreted as a condition instead of a value. |
| Filter structure | `filter`, `conditions` | Client chooses `$or`, `$ne`, fields, or expressions outside contract. |
| Projection | `fields`, `select` | Returns sensitive fields such as password hashes or tokens. |
| Sort | `sortBy`, `direction` | Picks unauthorized fields, raises cost, or causes unexpected ordering. |
| Update | `changes`, `update` | Modifies privileged fields or runs unintended `$set`/`$unset`. |
| Aggregation | `pipeline`, `stages` | Inserts `$lookup`, `$group`, `$out`, or write-capable stages if permitted. |
| Path ID | `/users/:id` | Type confusion or accessing records outside the tenant. |
| Search pattern | `regex`, `term` | Overly broad matching, CPU-heavy regexes, resource abuse. |

Some query parsers interpret `?email[$ne]=x` as the object `{ email: { "$ne": "x" } }`; **not every framework/config behaves that way**. JSON bodies can express operator objects directly. Therefore, never rely on how the frontend renders controls or hope the parser produces only strings. Every input entering a query must undergo real runtime type validation on the backend.

## 3. Dangerous Anti-Patterns

### 3.1. Passing a Raw Filter from the Client

```ts
// UNSAFE: client controls MongoDB filter structure.
const usersFound = await users.find(req.body.filter).toArray();
```

Illustrative lab payload:

```json
{
  "filter": {
    "email": { "$ne": null }
  }
}
```

`$ne` means "not equal." If the client was supposed to look up only a **specific email**, this object turns the value into a different **condition**. An authentication or lookup endpoint with weak access control may return a much broader dataset than intended. The fix is **never accepting raw MongoDB filters**; accept only explicit business fields and construct the query yourself.

### 3.2. Accepting `email` Without Type Checking

```ts
// UNSAFE: req.body.email may be an object, not a string.
const user = await users.findOne({ email: req.body.email });
```

TypeScript annotations or merely checking that `email` exists does not confirm it is a string at runtime. `z.string()` or an equivalent validator must reject arrays, objects, and null unless the schema permits them. After validation, use the string strictly as an ordinary value inside the filter.

### 3.3. Merging Raw Objects into Tenant Conditions

```ts
// UNSAFE: input can overwrite the tenant predicate.
const filter = {
  tenantId: tenantIdFromVerifiedSession,
  ...req.body.filter,
};
```

The spread places client input **after** the trusted field. It can overwrite `tenantId` or introduce out-of-contract logic. Other object-merging techniques are likewise unsafe if keys and operators are client-controlled.

### 3.4. Passing Raw Updates or Aggregation Pipelines

```ts
// UNSAFE: caller decides operators and fields to modify.
await users.updateOne({ _id: id }, req.body.update);

// UNSAFE: caller decides all stages.
const report = await orders.aggregate(req.body.pipeline).toArray();
```

Out-of-policy updates can alter `role`, `tenantId`, or secret fields. Aggregation stages can read additional collections, change filter predicates, inflate query cost, and stages like `$out`/`$merge` even carry write semantics when privileges allow. Naming an endpoint "read/report" does not make an arbitrary pipeline safe.

## 4. Designing Input Contracts Properly

Instead of sending a **MongoDB filter**, the client should send only **business intent**:

| Client Field | Permitted Rules | Server Constructs |
| --- | --- | --- |
| `email` | Valid string, max 254 chars | `filter.email = email` |
| `status` | Enum `active` / `suspended` | `filter.status = status` |
| `minPrice` | Finite number within defined range | `filter.price = { $gte: minPrice }` |
| `sortBy` | Enum `created` / `email` | Maps to `createdAt` / `email` |
| `direction` | Enum `asc` / `desc` | Maps to `1` / `-1` |
| `limit` | Integer 1–50 | Query option `limit` |
| `id` | 24-char hex string | `new ObjectId(validatedId)` |
| `tenantId` | Never used to establish authority from request | Taken from verified session/token |

Building `{ price: { $gte: minPrice } }` on the server **is not a vulnerability**: the field name and operator are chosen by code, and `minPrice` is validated as a number. Risk arises when input dictates `$gte`, `$or`, field paths, or filter documents.

A solid contract should:

1. Verify **real runtime types**, rejecting objects/arrays where scalars are expected.
2. Restrict fields with a strict schema; never treat unexpected fields as valid filters.
3. Bound string lengths, element counts, condition counts, numeric ranges, document depth, and body size.
4. Use enums for choices affecting structure: sort, projection, report type, update field.
5. Normalize and validate in a fixed order without repeatedly decoding/normalizing after validation.
6. Derive user/tenant/role from verified sources and enforce permissions per operation.

**Do not simply block `$` characters.** A string containing `"$ne"` is normal data if compared as a string, whereas the key `"$ne"` in a position MongoDB parses as an operator alters the query. Rules around dots or `$` in field names also vary by API/version, so prefer **field and structure allowlists** over custom global character blacklists.

## 5. TypeScript + Zod + MongoDB Driver Example

Suppose `GET /api/users` searches accounts within a verified tenant, supporting only `email`, `status`, `sortBy`, `direction`, and `limit`. The backend **does not accept** `filter` or `pipeline` fields.

```ts
import { MongoClient, ObjectId, type Filter } from "mongodb";
import { z } from "zod";

type UserDoc = {
  _id: ObjectId;
  tenantId: ObjectId;
  email: string;
  displayName: string;
  status: "active" | "suspended";
  createdAt: Date;
  passwordHash: string;
};

const client = new MongoClient(process.env.MONGODB_URI!);
// Call client.connect() on startup; validate config and handle errors.
const users = client.db("app").collection<UserDoc>("users");

const searchSchema = z.object({
  email: z.string().trim().email().max(254).optional(),
  status: z.enum(["active", "suspended"]).optional(),
  sortBy: z.enum(["created", "email"]).default("created"),
  direction: z.enum(["asc", "desc"]).default("desc"),
  limit: z.string()
    .regex(/^(?:[1-9]|[1-4][0-9]|50)$/)
    .default("20"),
}).strict();

const SORT_FIELD = {
  created: "createdAt",
  email: "email",
} as const;

export async function findUsersForTenant(
  rawQuery: unknown,
  verifiedTenantId: ObjectId,
) {
  const input = searchSchema.parse(rawQuery);
  const filter: Filter<UserDoc> = { tenantId: verifiedTenantId };

  if (input.email !== undefined) filter.email = input.email;
  if (input.status !== undefined) filter.status = input.status;

  const sortField = SORT_FIELD[input.sortBy];
  const direction = input.direction === "asc" ? 1 : -1;

  return users.find(filter, {
    projection: { _id: 1, email: 1, status: 1, createdAt: 1 },
    sort: { [sortField]: direction, _id: 1 },
    limit: Number(input.limit),
    maxTimeMS: 1500,
  }).toArray();
}
```

Here:

- `rawQuery` is typed as `unknown` to emphasize runtime checking regardless of frontend declarations.
- `strict()` rejects out-of-contract fields such as `filter`, `tenantId`, `role`, or `projection`.
- The filter is built by the server, containing only the verified tenant and fixed-name fields. No operator objects from the client enter `find`.
- `sort` and `direction` map to known fields and numbers rather than raw expressions.
- Projection omits `passwordHash`; still, verify permission to list users before calling the service.
- `limit` and `maxTimeMS` cover only part of query cost; proper indexes, rate limits, concurrency control, and pagination policies are also required.

In Express, `req.query` can be a string, array, or object depending on parser configuration. Duplicate query parameters or square-bracket parameters must be handled consistently with the schema. If an API requires a scalar, ambiguous cases should be rejected rather than silently coerced into strings.

## 6. ObjectId, ID-Based Access, and Authorization

`GET /api/users/:id` commonly reads a string ID from the URL. Validate the format **before** converting to a BSON ObjectId, then attach the tenant condition:

```ts
import { ObjectId } from "mongodb";
import { z } from "zod";

const objectIdSchema = z.string().regex(/^[0-9a-fA-F]{24}$/);

export async function getUserById(
  rawId: unknown,
  verifiedTenantId: ObjectId,
) {
  const id = new ObjectId(objectIdSchema.parse(rawId));

  return users.findOne(
    { _id: id, tenantId: verifiedTenantId },
    { projection: { _id: 1, email: 1, status: 1 } },
  );
}
```

The regex validates only the ID format chosen by **this API**: 24 hex characters. Not all systems use ObjectIds. For UUIDs or application identifiers, use a corresponding schema.

**NoSQL injection is not synonymous with BOLA/IDOR.** A query completely free of operator injection can still expose another person's record if owner, tenant, role, or field-level permissions are missing. The authentication source for `verifiedTenantId` must be verified, never taken from client-supplied queries or bodies.

## 7. Update Validation: Do Not Accept Raw `$set`, `$unset`

In MongoDB, update documents can use `$set`, `$unset`, `$inc`, or update pipelines. An API should allow changing **only fields permitted by business logic**, never accepting raw update documents from clients.

Service example changing account status, assuming administrative permissions have already been verified by middleware/service:

```ts
import { ObjectId } from "mongodb";
import { z } from "zod";

const updateStatusSchema = z.object({
  status: z.enum(["active", "suspended"]),
}).strict();

export async function changeStatus(
  rawId: unknown,
  rawBody: unknown,
  verifiedTenantId: ObjectId,
) {
  const id = new ObjectId(objectIdSchema.parse(rawId));
  const input = updateStatusSchema.parse(rawBody);

  const result = await users.updateOne(
    { _id: id, tenantId: verifiedTenantId },
    { $set: { status: input.status } },
  );
  return result.matchedCount === 1;
}
```

`$set` here is **chosen by the server**, while `status` is a validated enum. Callers sending `role`, `passwordHash`, `tenantId`, or `$unset` are rejected by the strict schema.

Do not replace the pattern above with `updateOne(filter, req.body)` or `updateOne(filter, { $set: req.body })`. The second form fixes the operator yet still allows callers to modify **unauthorized fields**. For multi-field updates, build a fresh object from individually validated fields, explicitly handling the difference between omitted fields, `null`, and empty values.

If business rules require safe concurrent updates, add version checks, transactions, or appropriate optimistic concurrency; schema validation alone does not resolve race conditions.

## 8. Aggregation, Projection, Sort, and Regular Expressions

### 8.1. Aggregation Pipelines Must Be Server-Built

MongoDB pipelines are arrays of stages such as `$match`, `$group`, `$sort`, `$project`, and `$lookup`. Never pass `req.body.pipeline` directly to `aggregate()`. Example summarizing accounts by status within the correct tenant:

```ts
const summary = await users.aggregate([
  { $match: { tenantId: verifiedTenantId } },
  { $group: { _id: "$status", count: { $sum: 1 } } },
  { $sort: { _id: 1 } },
], { maxTimeMS: 1500 }).toArray();
```

All stages, field paths, and operators above are **defined by server code**. If clients may pick a report type, map a business enum to approved pipeline/fragments and cap size and cost. Do not expose raw `$lookup`, `$unionWith`, `$out`, or `$merge` to arbitrary callers. Write stages operate only when privileges/conditions allow, yet that is no reason to grant pipeline-definition power from requests.

### 8.2. Projection Is Part of Authorization

A client-supplied projection `{ passwordHash: 1 }` is not a harmless display preference. APIs like `fields=name,email` should be parsed into an **approved list of business keys**, from which the server builds the projection. Different user roles may require distinct field allowlists.

Even with a fixed projection, overly flexible filters or counts can leak information through result sets, record counts, or response timing. Authorization must cover the data being queried, not just the fields returned.

### 8.3. Regex Is Not Free Text Search

`$regex` is a valid operator, yet accepting **raw regex patterns** from callers can cause unintended matches or CPU spikes. If the product only needs **literal string search**, escape regex metacharacters before constructing the pattern:

```ts
function escapeRegexLiteral(term: string): string {
  return term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export async function findByLiteralDisplayName(
  rawTerm: unknown,
  verifiedTenantId: ObjectId,
) {
  const term = z.string().trim().min(1).max(60).parse(rawTerm);
  const literalPattern = new RegExp(escapeRegexLiteral(term), "i");

  return users.find(
    {
      tenantId: verifiedTenantId,
      displayName: { $regex: literalPattern },
    },
    {
      projection: { displayName: 1 },
      limit: 20,
      maxTimeMS: 1500,
    },
  ).toArray();
}
```

`escapeRegexLiteral` only ensures a **literal keyword** no longer acts as a regex pattern; it is not a general-purpose "NoSQL sanitizer." Unanchored or case-insensitive regex searches may fail to use indexes and still scan many documents. Consider indexes, dedicated search engines, rate limits, and timeouts for large datasets.

If the product genuinely requires advanced regex support, treat it as a dedicated feature with bounds on complexity, runtime, permissions, and data sources. Never use `$where`, `$expr`, server-side JavaScript, or caller-controlled dynamic expressions for "flexibility" instead of validation; capabilities/limits depend on database version, yet the principle of separating data from expressions remains unchanged.

## 9. ODM/Mongoose and Additional Defensive Layers

ODMs or query builders provide convenient schemas and APIs, yet **do not guarantee every usage prevents NoSQL injection**. When using Mongoose, review:

- Does `Model.find(req.query)` or `Model.find(req.body.filter)` pass raw documents into queries?
- Does `updateOne(filter, req.body)` accept out-of-scope fields or update operators?
- Does `aggregate(req.body.pipeline)` expose arbitrary stages?
- How are `strictQuery` and `sanitizeFilter` (if supported by your library/version) configured? They are **complementary layers**, not replacements for runtime schemas, allowlists, and authorization.
- Can fields be silently stripped, leaving a filter empty or broader than expected?
- Are projections chosen by role to avoid returning `passwordHash`, tokens, or private data?

Query validation should be accompanied by: least-privilege MongoDB roles; indexes matching permitted queries; limits on body size, condition count, `$in` arrays, sort keys, and pipeline stages; `limit`, `maxTimeMS`, rate limits; logging that masks sensitive data and alerts on expensive queries.

Do not rely on operator blacklists as the sole control: a completely valid key can still point to an unauthorized field, and a string containing `$` can simply be data. **Field-level and action-level policy** is central.

## 10. MongoDB Query Validation Test Matrix

Test suites should assert the **actual generated filter, sort, projection, update, and pipeline**, not merely HTTP status codes. Unit tests can capture arguments passed to the repository/driver. Integration tests should include accounts and data across at least two tenants and multiple roles.

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Valid scalar | `email="a@example.test"` | Filter uses email as a string, bound to verified tenant. |
| Operator object | `email: { "$ne": null }` | `z.string()` rejects the object before querying. |
| `$in` operator | `status: { "$in": ["active"] }` | Enum schema rejects the object. |
| Raw `$or` | `filter: { "$or": [...] }` | `filter` field is rejected by strict schema. |
| Tenant override | Client adds `tenantId` | Does not alter verified tenant; schema rejects it. |
| Bracket query parser | `?email[$ne]=x` | Schema rejects non-contract value regardless of parser output. |
| Duplicate parameter | `?sortBy=email&sortBy=created` | Explicit policy applied; no ambiguous choice. |
| Sort outside allowlist | `sortBy=passwordHash` | Rejected; never sorts by secret field. |
| Invalid direction | `direction=-1` or object | Rejected if contract permits only `asc`/`desc`. |
| Oversized limit | `limit=100000` | Rejected before calling database. |
| Invalid ObjectId | `id="abc"` | Rejected prior to BSON conversion. |
| Cross-tenant ID | Valid ObjectId of another tenant | Unauthorized record is not returned. |
| Unauthorized update field | `{ "role": "admin" }` | Strict schema rejects before `updateOne`. |
| Raw update operator | `{ "$unset": { "tenantId": "" } }` | Raw document is never passed to driver. |
| Raw aggregation | Payload has `$lookup` / `$out` stage | Arbitrary client pipelines are rejected. |
| Regex metacharacters | Term `a.*b` in literal mode | Escaped as literal characters; does not create wildcard regex. |
| Long strings and Unicode | Input exceeds limits/codepoints or malformed encoding | Validated per contract; never creates oversized queries. |
| Insufficient authorization | Caller in same tenant lacks admin role | Authorization blocks sensitive operation. |
| Second-order input | Record stores string `"$ne"` | When reused, remains data and never becomes an operator. |

### Checking Structure Rather Than Only Attack Strings

```ts
// Pseudocode: dependency-inject a fake collection/repository.
const calls = [];
fakeUsers.find = (filter, options) => {
  calls.push({ filter, options });
  return { toArray: async () => [] };
};

await findUsersForTenant(
  { email: "a@example.test", sortBy: "email", limit: "10" },
  tenantFromVerifiedSession,
);

expect(calls).toHaveLength(1);
expect(calls[0].filter).toEqual({
  tenantId: tenantFromVerifiedSession,
  email: "a@example.test",
});
expect(calls[0].options.projection.passwordHash).toBeUndefined();
```

This is pseudocode: real fakes, spies, and typings depend on your framework. Add tests verifying operator objects and unexpected fields are rejected **before hitting the DB**. For updates, verify both which fields actually change and actor permissions. For aggregations, ensure stages and collections cannot change via raw request inputs.

## 11. Common Misconceptions

- **"No SQL means no injection."** MongoDB has operators, expressions, and pipelines with their own execution semantics.
- **"The JSON/BSON driver escapes everything automatically."** The driver still executes filter logic if the caller controls keys/operators.
- **"TypeScript says it's a string, so HTTP input must be a string."** Type annotations do not replace runtime schema validation.
- **"Just ban the `$` character."** What matters is **document shape and field meaning**, not a single character.
- **"Once `tenantId` is added, we can spread a raw filter."** Raw fields can overwrite the tenant or alter query logic.
- **"Using an ODM is completely safe."** Raw filter/update/pipeline APIs still need context-appropriate checks.
- **"Read-only queries aren't dangerous."** They can still expose data or exhaust resources.
- **"Projection is only a performance optimization."** Projection also governs which data can leak into responses.
- **"Escaping regex solves performance."** A literal pattern does not guarantee the query uses an index efficiently.
- **"Data already stored in the database is trustworthy."** Second-order inputs can become new queries in later processing steps.

## 12. MongoDB Endpoint Review Checklist

1. Have all untrusted sources entering queries from HTTP, files, queues, external APIs, and stored data been identified?
2. Are all scalars checked for real type, length, enum, and value range on the backend?
3. Are objects in place of strings, duplicate parameters, and out-of-schema fields rejected under an explicit policy?
4. Does any code path pass `req.query`, `req.body`, raw `filter`, `update`, or `pipeline` straight to the driver/ODM?
5. Are operators like `$eq`/`$gte`/`$set`/`$match` chosen by **server code** rather than defined by callers?
6. Do sorts, projections, update paths, aggregation stages, and regexes have mappings/allowlists and resource budgets?
7. Do user/tenant/role come from verified sources and get enforced per document, field, and action?
8. Does the MongoDB role follow least privilege; are indexes, timeouts, limits, and rate limits configured accordingly?
9. Do logs avoid recording secrets/sensitive raw filters; do errors avoid leaking internal details?
10. Do unit/integration tests verify operator objects, tenant scope, secret-free projections, updates rejecting unknown fields, and fixed pipelines?

**Core principle:** **never allow untrusted data to become MongoDB query structure**. Accept **type-checked business values**, let the server choose permitted **fields/operators/stages**, enforce resource-level authorization, and control query cost. Validation must work alongside least-privilege DB permissions, safe projections, and realistic testing.
