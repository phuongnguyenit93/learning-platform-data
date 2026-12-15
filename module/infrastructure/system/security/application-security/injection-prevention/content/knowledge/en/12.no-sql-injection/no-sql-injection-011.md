# Document Filter Authorization: Protecting Access Scope in NoSQL Queries

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **document filter authorization** and distinguish backend-enforced access conditions from client-requested search criteria.
2. Recognize NoSQL operator injection, object spread/merge overwriting `tenantId`, misgrouped `$or` and `$and` clauses, and ID-only document access bugs (BOLA/IDOR).
3. Design MongoDB filters per **action** (read, edit, delete) grounded in verified identity and membership rather than client-declared fields.
4. Use schema allowlists and query builders to keep `$eq`, `$and`, `$or`, and all operators inside trusted source code; never pass unvalidated objects to the query engine.
5. Maintain authorization across `find`, `findOne`, `updateOne`, `deleteOne`, `countDocuments`, aggregations, and background jobs.
6. Write unit and integration tests proving other tenants' data, private documents, sensitive fields, and unauthorized actions cannot leak past filters.

This lesson belongs to the **NoSQL injection** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module's scope is preventing untrusted data from being interpreted as queries, commands, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—by combining parameterization, output encoding, testing, and context-aware defenses. The direct topic of this document is **Document filter authorization**.

## 1. What Is Document Filter Authorization?

In a document database like MongoDB, a lookup operation takes a filter to select matching documents:

~~~javascript
const doc = await documents.findOne({
  _id: documentId,
  tenantId: auth.tenantId
});
~~~

Here:

- `_id` identifies the document the caller **requests** to access. A client may know or supply an ID, yet knowing an ID does not imply permission.
- `tenantId` is a **scope-limiting** predicate applied by the backend from the verified tenant context.

A document-management product might define permissions as:

| Action | Illustrative Condition |
|---|---|
| Read private document | Same tenant, not deleted, caller is owner |
| Read internally shared document | Same tenant, not deleted, `visibility = "tenant"` |
| Edit | Same tenant, not deleted; owner or granted editor |
| Delete | Same tenant, not deleted; owner or admin with delete rights |
| View statistics | Count only documents the caller is permitted to read |
| View sensitive fields | Beyond document read rights, enforce field-level permissions |

Document filter authorization translates part of that policy into **mandatory query predicates**, ensuring the database selects only documents meeting the required permissions.

**Authentication** answers who the caller is; **authorization** answers what they may do to which resources. Filters are a way to **enforce** authorization—they do not replace verifying identity, membership, feature permissions, or more complex business rules.

## 2. Two Predicate Sources That Must Stay Separate

Suppose an API receives:

~~~http
GET /api/documents?status=published&sortBy=recent
~~~

`status` and `sortBy` are **search criteria**. They may only filter or order records **inside the authorized dataset**.

~~~text
Result = ACCESS_SCOPE(auth, action)
         AND SEARCH_CRITERIA(validatedClientInput)
~~~

`ACCESS_SCOPE` is decided by the backend from user, tenant, permissions, owner, ACLs, and the current action. `SEARCH_CRITERIA` is reconstructed by the backend from permitted client fields.

~~~mermaid
flowchart LR
  A["Request: status, title, sort"] --> B["Parse + schema validation"]
  B --> C["Allowlisted search predicate"]
  D["Verified session + membership"] --> E["Action-specific access scope"]
  E --> F["Combine with semantically valid AND"]
  C --> F
  F --> G["MongoDB query / aggregation"]
  G --> H["Results within authorized scope"]
~~~

Goal: **clients may narrow results, never broaden access scope**. A field name appearing in JSON never automatically grants access to the corresponding data.

## 3. Operator Injection: Values Replaced by Query Structure

MongoDB filters are objects supporting **query operators**. If a field intended to be a string accepts an object on the backend, client-supplied values can be interpreted as query conditions.

Expected request:

~~~json
{
  "username": "alice"
}
~~~

Request substituting an object for the string:

~~~json
{
  "username": {
    "$ne": null
  }
}
~~~

Risky code:

~~~javascript
// WRONG: does not verify username is a scalar string.
const user = await users.findOne({
  username: req.body.username
});
~~~

With an object containing `$ne`, `username` can be interpreted as a **query condition** instead of a literal username. This is *query selector/operator injection*. Its root cause need not involve quoted SQL strings; the risk comes from **data entering syntax positions of a query object**.

Solution:

~~~javascript
const username = req.body.username;
if (
  typeof username !== "string" ||
  username.length < 1 ||
  username.length > 80
) {
  return res.status(400).json({ error: "Invalid username" });
}

const user = await users.findOne({
  tenantId: { $eq: req.auth.tenantId },
  username: { $eq: username }
});
~~~

Here `$eq` and the field names are chosen by **code**; `username` is constrained to a string. Objects like `{"$ne": null}` cannot pass username validation.

Never treat `$eq` as a "universal sanitizer" for arbitrary data types: what matters is **typed schemas, fixed operators, and properly scoped access control**.

## 4. Object Spread Can Overwrite the Tenant Filter

A common pattern:

~~~javascript
// WRONG: client can supply a tenantId key.
const filter = {
  tenantId: req.auth.tenantId,
  ...req.body.filter
};
const docs = await documents.find(filter).toArray();
~~~

In JavaScript, later properties in an object spread overwrite earlier keys of the same name. If `req.body.filter` carries a different `tenantId`, the final filter may no longer protect the active tenant. If the object holds unexpected query structures, the client can also alter query semantics or cost.

Reversing the order:

~~~javascript
const filter = {
  ...req.body.filter,
  tenantId: req.auth.tenantId
};
~~~

may avoid overwriting the **top-level** `tenantId` key, yet remains unsafe: the application still accepts out-of-contract operators/fields, or even arbitrary regexes or `$expr`. Never turn access control into a puzzle about spread ordering.

A better design constructs each permitted field explicitly:

~~~javascript
const requestedStatus = req.body.status;
if (
  requestedStatus !== undefined &&
  !["draft", "published", "archived"].includes(requestedStatus)
) {
  return res.status(400).json({ error: "Invalid status" });
}

const filter = {
  tenantId: req.auth.tenantId,
  deletedAt: null
};

if (requestedStatus !== undefined) {
  filter.status = { $eq: requestedStatus };
}
const docs = await documents.find(filter).toArray();
~~~

**MongoDB note:** `{ deletedAt: null }` typically matches both documents whose value is `null` **and documents missing that field entirely**. If business rules distinguish those two cases, define the schema and predicate explicitly rather than relying on this idiom out of habit.

## 5. `AND`/`OR` Grouping and the Risk of Bypassing Tenant Scope

Example read policy:

> A user may read undeleted documents belonging to the current tenant, **and** (they are the owner **or** the document is shared across the tenant).

Logical expression:

~~~text
tenant = activeTenant
AND deletedAt = null
AND (owner = currentUser OR visibility = tenant)
AND (valid search criteria)
~~~

Corresponding MongoDB filter pattern:

~~~javascript
const accessScope = {
  tenantId: auth.tenantId,
  deletedAt: null,
  $or: [
    { ownerId: auth.userId },
    { visibility: "tenant" }
  ]
};

const search = { status: { $eq: validatedStatus } };
const filter = { $and: [accessScope, search] };

const docs = await documents.find(filter).toArray();
~~~

`$and` forces both the access scope and search criteria to hold. It is also useful when both groups contain overlapping keys such as `$or`, preventing object-merge overwrites.

### Misgrouped Predicates

~~~javascript
// WRONG: visibility branch lacks the tenant constraint.
const filter = {
  $or: [
    { tenantId: auth.tenantId, ownerId: auth.userId },
    { visibility: "tenant" }
  ]
};
~~~

Here, a document with `visibility = "tenant"` **from another tenant** still matches the second branch. Better:

~~~javascript
const filter = {
  tenantId: auth.tenantId,
  $or: [
    { ownerId: auth.userId },
    { visibility: "tenant" }
  ]
};
~~~

In MongoDB, sibling fields in a filter object combine with an implicit AND (when structurally valid). Placing the tenant condition outside `$or` applies it to every branch.

**Critical point:** `$and: [accessScope, userFilter]` does not automatically prevent NoSQL injection if `userFilter` is client-controlled. Clients can still invoke unintended operators or query patterns. Always **validate and construct the search filter safely before placing it inside `$and`**.

## 6. Tenant and Role Must Come from Verified Context

Never let client data self-declare permissions:

~~~json
{
  "tenantId": "tenant-99",
  "role": "admin",
  "filter": {
    "status": "published"
  }
}
~~~

A client can alter the request body freely. Having a valid UUID `tenantId` or enum `role` does not prove membership in that tenant or possession of that role.

~~~javascript
// WRONG: client self-declares tenant and role.
const filter = {
  tenantId: req.body.tenantId
};
if (req.body.role === "admin") {
  delete filter.tenantId;
}
~~~

The backend should construct context like:

~~~javascript
// Values derived from verified auth and membership middleware.
const auth = {
  userId: req.auth.userId,
  tenantId: req.auth.activeTenantId,
  roles: req.auth.effectiveRoles
};
const accessScope = buildReadScope(auth);
~~~

If a user is permitted to switch tenants, their chosen `tenantId` is merely a **context-switch request**. The server must verify membership and effective permissions before issuing the active tenant context.

For **cross-tenant** sharing features, scope may require more than tenant equality. Broader access must rest on backend-verified grants/ACLs, never on deleting tenant constraints upon client request.

## 7. Building Read Filters with a Schema Allowlist

Node.js example with the MongoDB driver. Assumptions:

- `auth.tenantId` and `auth.userId` are backend-verified strings.
- Read policy is same tenant, undeleted; owner or `visibility = "tenant"`.
- Search supports only `status` and `title`, both scalar strings.
- `title` lookup uses exact match rather than client-chosen regexes.

~~~javascript
const ALLOWED_STATUS = new Set(["draft", "published", "archived"]);

function assertPlainObject(value) {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value) ||
    Object.getPrototypeOf(value) !== Object.prototype
  ) {
    throw new Error("Expected a plain object");
  }
}

function parseDocumentSearch(rawSearch) {
  assertPlainObject(rawSearch);
  const keys = Object.keys(rawSearch);
  if (keys.some((key) => !["status", "title"].includes(key))) {
    throw new Error("Unknown search field");
  }

  const result = {};
  if (Object.prototype.hasOwnProperty.call(rawSearch, "status")) {
    if (
      typeof rawSearch.status !== "string" ||
      !ALLOWED_STATUS.has(rawSearch.status)
    ) {
      throw new Error("Invalid status");
    }
    result.status = rawSearch.status;
  }

  if (Object.prototype.hasOwnProperty.call(rawSearch, "title")) {
    if (
      typeof rawSearch.title !== "string" ||
      rawSearch.title.length < 1 ||
      rawSearch.title.length > 120
    ) {
      throw new Error("Invalid title");
    }
    result.title = rawSearch.title;
  }
  return result;
}

function buildReadScope(auth) {
  if (
    !auth ||
    typeof auth.tenantId !== "string" ||
    auth.tenantId.length === 0 ||
    typeof auth.userId !== "string" ||
    auth.userId.length === 0
  ) {
    throw new Error("Invalid authenticated context");
  }

  return {
    tenantId: { $eq: auth.tenantId },
    deletedAt: null,
    $or: [
      { ownerId: { $eq: auth.userId } },
      { visibility: { $eq: "tenant" } }
    ]
  };
}

function buildReadFilter(auth, rawSearch) {
  const search = parseDocumentSearch(rawSearch);
  const terms = [buildReadScope(auth)];

  if (search.status !== undefined) {
    terms.push({ status: { $eq: search.status } });
  }
  if (search.title !== undefined) {
    terms.push({ title: { $eq: search.title } });
  }
  return { $and: terms };
}

const filter = buildReadFilter(req.auth, req.body.search ?? {});
const docs = await documents
  .find(filter, {
    projection: { _id: 1, title: 1, status: 1, updatedAt: 1 }
  })
  .limit(50)
  .toArray();
~~~

All query fields and operators (`$and`, `$or`, `$eq`, `tenantId`, `status`, etc.) are **predefined by the server**. Clients choose only scalar values for permitted fields.

Caveats to note:

1. `assertPlainObject` suits ordinary JSON objects; if your framework produces null-prototype objects or uses a schema library, adapt input checks to match that contract. Never rely on this check as the sole prototype protection.
2. `deletedAt: null` matches both `null` and missing fields per MongoDB semantics; use an explicit status schema.
3. `projection` limits returned fields in this example. Data with dedicated field-level permissions requires appropriate policies rather than relying on the frontend not displaying fields.
4. The limit of 50 should be paired with product-appropriate pagination/limits plus indexes and timeouts on large datasets.
5. The example assumes membership and active tenant have been verified on the backend.

## 8. ID-Based Access: Preventing BOLA/IDOR

A `GET /api/documents/:id` endpoint often suffers the flaw:

~~~javascript
// WRONG: knowing _id does not grant read access to the document.
const doc = await documents.findOne({ _id: parsedId });
~~~

Hard-to-guess ObjectIds are not an authorization mechanism. IDs can appear in URLs, logs, share links, caches, other API responses, or leak in numerous ways.

If the collection stores `_id` as a MongoDB ObjectId, parse it strictly:

~~~javascript
import { ObjectId } from "mongodb";

function parseDocumentId(raw) {
  if (
    typeof raw !== "string" ||
    !/^[0-9a-fA-F]{24}$/.test(raw)
  ) {
    throw new Error("Invalid document ID");
  }
  return new ObjectId(raw);
}

const id = parseDocumentId(req.params.id);
const filter = {
  $and: [
    buildReadScope(req.auth),
    { _id: { $eq: id } }
  ]
};

const doc = await documents.findOne(filter, {
  projection: { _id: 1, title: 1, status: 1 }
});
~~~

If the schema uses string IDs or UUIDs, parse and bind the matching type. A string resembling an ObjectId does not automatically equal an ObjectId in the database.

For "document not found" vs. "unauthorized," many APIs return the same `404` status to limit existence disclosure; that is a response-design choice, **not a substitute for authorization filters**.

## 9. Read Scope Differs from Write Scope

A document with `visibility = "tenant"` is typically readable by the whole tenant. That does not mean every member may edit or delete it.

~~~javascript
// WRONG: reusing the read policy for a write operation.
await documents.updateOne(
  {
    _id: id,
    tenantId: req.auth.tenantId,
    $or: [
      { ownerId: req.auth.userId },
      { visibility: "tenant" }
    ]
  },
  { $set: { title: req.body.title } }
);
~~~

Construct a separate write scope:

~~~javascript
function validateTitle(title) {
  if (
    typeof title !== "string" ||
    title.length < 1 ||
    title.length > 120
  ) {
    throw new Error("Invalid title");
  }
  return title;
}

function buildOwnerWriteFilter(auth, id) {
  return {
    _id: { $eq: id },
    tenantId: { $eq: auth.tenantId },
    ownerId: { $eq: auth.userId },
    deletedAt: null
  };
}

const title = validateTitle(req.body.title);
const result = await documents.updateOne(
  buildOwnerWriteFilter(req.auth, id),
  { $set: { title, updatedAt: new Date() } }
);

if (result.matchedCount === 0) {
  // Not found or not authorized to modify.
}
~~~

Include authorization predicates **directly inside the update command** instead of checking permissions in an earlier read. Doing "read document → check permissions → update by ID only" allows ownership or status to change between steps (*time-of-check/time-of-use* race).

### Mass Assignment Is Not Operator Injection, Yet Still Breaks Authorization

~~~javascript
// WRONG: arbitrary body can modify tenantId, ownerId, visibility, or ACL.
await documents.updateOne(
  buildOwnerWriteFilter(req.auth, id),
  { $set: req.body }
);
~~~

Construct `$set` strictly from editable fields. Operations like transferring ownership, changing tenants, or granting editor rights require dedicated endpoints/workflows with matching permission checks.

## 10. Delete, Replace, Upsert, and Optimistic Concurrency

### Delete

~~~javascript
const deleted = await documents.deleteOne({
  _id: id,
  tenantId: req.auth.tenantId,
  ownerId: req.auth.userId
});
~~~

For soft deletes, use `updateOne` with `$set: { deletedAt: new Date() }` and appropriate status conditions. Never delete by ID alone.

### Replace

`replaceOne` overwrites far more fields than a patch. Build replacement documents from a validated schema and preserve immutable fields like tenant/owner within authorized bounds. For editing a few fields, `updateOne` with a bounded `$set` is typically easier to audit.

### Upsert

When `upsert: true` is enabled, `updateOne` can **insert a new document if nothing matches**. An API intended only to "edit a document you own" must generally never enable `upsert` casually, because an existing document outside the caller's permissions can trigger an unintended insert branch.

Use `upsert` only when business rules permit both **create and update**. Check IDs, tenant, owner, inserted fields, `$setOnInsert`, unique indexes, and concurrency races.

### Concurrency

To guard against concurrent overwrites, include `version` or `updatedAt` in the filter and increment the version atomically. Authorization predicates and optimistic-concurrency predicates are independent checks that combine cleanly in one operation.

## 11. Count, Distinct, and Export Must Also Respect Scope

An API protecting lists yet forgetting counters:

~~~javascript
const docs = await documents.find(readFilter).toArray();

// WRONG: counts the entire collection regardless of permissions.
const total = await documents.countDocuments({});
~~~

Aggregated counts can still leak data even without returning document contents. Reuse the exact same read scope:

~~~javascript
const filter = buildReadFilter(req.auth, parsedSearch);

const [docs, total] = await Promise.all([
  documents
    .find(filter, {
      projection: { _id: 1, title: 1, status: 1 }
    })
    .limit(50)
    .toArray(),
  documents.countDocuments(filter)
]);
~~~

Apply the same rule to `distinct`, CSV exports, dashboards, notification badges, scheduled reports, and autocomplete APIs. Note that two separate queries can observe two slightly different snapshots if data is changing concurrently; if consistent snapshots are needed, use appropriate transactions or read concerns. **Temporal consistency** is separate from ensuring both queries share the **same authorization scope**.

## 12. Aggregations and the Risk of Re-Expanding Data Scope

Reporting pipeline example:

~~~javascript
const pipeline = [
  { $match: buildReadScope(req.auth) },
  { $group: { _id: "$status", total: { $sum: 1 } } },
  { $sort: { _id: 1 } }
];

const report = await documents.aggregate(pipeline).toArray();
~~~

`$match` places the access scope first, and the stages above aggregate only matched documents. However, that alone **is not enough for every pipeline**:

- `$lookup` can pull documents from **another collection** into results; joined documents also need corresponding access policies.
- `$unionWith` or stages switching input sources must be audited because results may no longer be a subset of the scoped collection.
- `$facet` runs multiple branches; inspect which data sources each branch reads.
- Write-capable stages or complex expression evaluation must never be accepted from client-authored pipelines.

Do not do this:

~~~javascript
// WRONG: client gets to specify the entire aggregation pipeline.
const result = await documents
  .aggregate(req.body.pipeline)
  .toArray();
~~~

If the product genuinely allows users to author advanced queries, treat that as a **feature with its own security model**: narrow DSL, parser, stage/operator allowlist, resource quotas, and per-collection permissions.

## 13. Regex, Expressions, and Other Operators

MongoDB supports expressive operators such as `$or`, `$ne`, `$expr`, `$regex`, and version-specific mechanisms. An application offering only title/status filtering usually has no reason to accept raw query objects from clients.

### Regex

Never use raw user input as an arbitrary regular expression pattern:

~~~javascript
// RISK: q is interpreted as regex syntax.
const filter = { title: { $regex: req.query.q } };
~~~

If the feature requires literal substring search, escape regex metacharacters, bound length, and fix options:

~~~javascript
function escapeRegexLiteral(value) {
  return value.replace(/[.*+?^$(){}|[\]\\]/g, "\\$&");
}

function makeTitleSubstringTerm(raw) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 80) {
    throw new Error("Invalid search text");
  }
  return {
    title: {
      $regex: escapeRegexLiteral(raw),
      $options: "i"
    }
  };
}
~~~

Escaped regexes stop input from dictating pattern syntax, yet substring searches can remain expensive and index-unfriendly. For large-scale search, consider dedicated text/search indexes. Cap result counts, execution time, and query cost; absence of injection does not imply absence of DoS risk.

### Is Stripping Keys Starting with `$` Enough?

No. Key blacklists can miss nested structures or data parsed/decoded differently across layers. An object containing no `$` at all can still cause authorization bugs by overwriting `tenantId`, `ownerId`, or misgrouping `$or`. **Schema allowlists and server-side query construction** remain the preferred defense.

## 14. JSON Escapes, Parser Differences, and Prototype Pollution

A JSON key can use Unicode escapes:

~~~json
{
  "username": {
    "\u0024ne": null
  }
}
~~~

After `JSON.parse`, the key `"\u0024ne"` becomes `"$ne"`. Therefore, scanning raw JSON text for literal `"$ne"` does not reliably reflect what the query engine receives. Validate **the post-parse structure**, including the type of `username`.

Testing considerations:

1. **Query string/form parsers:** some support nested key syntax and some do not; never assume every field is a string.
2. **Duplicate keys:** layers may take the first value, take the last, or build an array. APIs need an explicit, consistent policy between gateways and handlers.
3. **Object depth:** cap nested objects/arrays to avoid expensive processing.
4. **Canonicalization:** decode only per protocol; avoid double-decoding after validation in ways that alter meaning.
5. **Prototype pollution:** keys like `__proto__` can be dangerous in certain merge/assignment operations. `JSON.parse` alone does not pollute prototypes; risk lies in how the application processes the parsed object.
6. **ID types:** strings, ObjectIds, and UUIDs are not interchangeable. Validation must match the stored schema.

A canonicalized value is not thereby authoritative. It still requires schema validation and authorization.

## 15. ODMs Like Mongoose Do Not Replace a Policy Engine

Mongoose and other ODMs offer schemas, casting, query builders, middleware, and filter-protection options. However:

- Schema casting does not confirm the caller is authorized for a tenant or document.
- Filter middleware injecting tenant predicates may not apply across every path: native drivers, aggregations, bulk operations, or code bypassing models.
- Options restricting operators/unknown fields have version-dependent scope and behavior; they are not authorization.
- A valid `ObjectId` can still point to an unauthorized document.
- `populate`, `aggregate`, or join operations must enforce permissions on joined data.

Mongoose example:

~~~javascript
const doc = await DocumentModel.findOne({
  _id: validatedId,
  tenantId: auth.tenantId,
  ownerId: auth.userId
})
  .select("title status updatedAt")
  .lean();
~~~

This is an **owner-only** query. If the app has shared read policies, substitute the proper read scope rather than applying `ownerId` everywhere or dropping predicates because "the ODM validated it."

## 16. Put Authorization in Write Operations to Reduce TOCTOU

Policy: only the owner may edit `title` while the document has `status = "draft"`. An error-prone sequence:

~~~javascript
const doc = await documents.findOne({ _id: id });
if (doc.ownerId === auth.userId && doc.status === "draft") {
  // WRONG: the second operation drops tenant/owner/status predicates.
  await documents.updateOne(
    { _id: id },
    { $set: { title: validatedTitle } }
  );
}
~~~

Ownership or status can change between the read and the update; moreover, the initial read lacked a tenant constraint. Put all required predicates into the write filter:

~~~javascript
const result = await documents.updateOne(
  {
    _id: id,
    tenantId: auth.tenantId,
    ownerId: auth.userId,
    status: "draft"
  },
  {
    $set: { title: validatedTitle, updatedAt: new Date() }
  }
);
~~~

If policy spans multiple documents or collections—such as membership stored elsewhere—use transactions, ACL designs, or strong state checks matching your system's consistency model. Putting predicates into one update reduces a race class, though it does not automatically make cross-collection policies atomic.

### Indexes Do Not Replace Authorization

A compound index such as `{ tenantId: 1, ownerId: 1, updatedAt: -1 }` can speed up common queries. Measure via `explain` on representative data; `$or` across owner/visibility may need different index strategies. Indexes optimize performance—**they never verify permissions**.

## 17. Document Filter Authorization Test Matrix

| Case | Setup / Input | Expected Outcome |
|---|---|---|
| Owner reads private doc | Same tenant, same owner | Read succeeds |
| Other user reads private doc | Same tenant, different owner | Read denied |
| Read tenant-visible doc | Same tenant, different owner | Read succeeds per policy |
| Cross-tenant visible doc | Same visibility, different tenant | Not returned |
| Unauthorized document ID | Real ID in another tenant | Data never leaked |
| Client sends `tenantId` | Body specifies another tenant | Rejected or never used as scope |
| Client sends `role` | `role: "admin"` | No privilege escalation |
| Operator injection | `title: {"$ne": null}` | Rejected by schema |
| Filter override | Client sends `tenantId`, `ownerId`, `$or` | Never used as query structure |
| Unicode operator key | JSON key `"\u0024ne"` | Blocked by schema |
| Duplicate field | Two values for `status` | Handled consistently by parser/schema |
| Sort field outside allowlist | Internal field name | Rejected |
| Overly long/complex regex | Unbounded query | Rejected / bounded |
| Read then update | Another user's shared document | Readable, yet edit rejected |
| Cross-tenant update | Valid ID from another tenant | `matchedCount = 0` |
| Mass assignment | Body includes `ownerId`, `tenantId` | Privileged fields stay unchanged |
| Unauthorized delete | Read-only user | Delete fails |
| Unintended upsert | Fails write scope | Does not insert if endpoint is edit-only |
| Count/export | Two tenants with distinct data | Counts/exports only read-scoped data |
| Lookup/union | Joined documents from another tenant | Never leaked through aggregation |
| Job using stored filter | Legacy or operator-laden config | Revalidated; scope enforced |
| Revoked permission | ACL changed before next request | Access no longer granted |

### An Especially Effective Fixture for Catching OR Bugs

~~~text
A: tenant-42, owner=user-7, visibility=private
B: tenant-42, owner=user-8, visibility=tenant
C: tenant-42, owner=user-8, visibility=private
D: tenant-99, owner=user-8, visibility=tenant
~~~

With `auth = {tenantId: "tenant-42", userId: "user-7"}`, the illustrative read scope must return **A and B**, never **C or D**. If a developer accidentally placed the tenant constraint only inside the owner branch of `$or`, document D leaks through. This test verifies **authorization logic** without needing any complex exploit payload.

## 18. Unit Tests for the Query Builder

Node.js `node:test` example; assumes the functions from Section 7 are defined in the same test file or imported from the project module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const auth = { tenantId: "tenant-42", userId: "user-7" };

test("read filter keeps the server-owned scope", () => {
  const filter = buildReadFilter(auth, {
    status: "published",
    title: "Quarterly plan"
  });

  assert.deepEqual(filter, {
    $and: [
      {
        tenantId: { $eq: "tenant-42" },
        deletedAt: null,
        $or: [
          { ownerId: { $eq: "user-7" } },
          { visibility: { $eq: "tenant" } }
        ]
      },
      { status: { $eq: "published" } },
      { title: { $eq: "Quarterly plan" } }
    ]
  });
});

test("operator object cannot stand in for title", () => {
  assert.throws(
    () => buildReadFilter(auth, { title: { $ne: null } }),
    /Invalid title/
  );
});

test("client cannot define authorization fields", () => {
  assert.throws(
    () => buildReadFilter(auth, { tenantId: "tenant-99" }),
    /Unknown search field/
  );
  assert.throws(
    () => buildReadFilter(auth, { $or: [] }),
    /Unknown search field/
  );
});

test("only allowed statuses can be searched", () => {
  assert.throws(
    () => buildReadFilter(auth, { status: "everything" }),
    /Invalid status/
  );
});

test("scope requires verified identity fields", () => {
  assert.throws(
    () => buildReadFilter({ userId: "user-7" }, {}),
    /Invalid authenticated context/
  );
});
~~~

These unit tests verify **that the filter structure built by the function matches the contract**. They do not prove the entire application always uses this filter. Integration tests against a MongoDB test instance with multi-tenant fixtures are required to assert returned IDs, returned fields, `matchedCount`, `deletedCount`, aggregate counts, and post-update/delete database state.

### Integration Test Workflow

1. Seed fixtures A/B/C/D in the test collection.
2. Establish auth contexts through authorized test mechanisms (never just stuffing `role` into the body).
3. Send requests with normal data, operator objects, and unknown fields.
4. Assert **actual returned IDs and fields**, not just HTTP status codes.
5. Attempt updates/deletes as a read-only user and inspect before/after records.
6. Verify counts, exports, and aggregations enforce the same scope.
7. Revoke editor rights or transfer ownership, then verify subsequent requests and background jobs.

Never run tests against production databases or with unnecessary administrative database accounts.

## 19. Operational Observability and Resource Controls

When investigating NoSQL injection or BOLA/IDOR, inspect:

- Which parser handles the raw request? Do post-parse data types match the schema?
- Where do `tenantId`, `userId`, roles, owners, and shared grants originate?
- Does any object spread, `Object.assign`, or deep merge copy client structures into filters?
- How are `$or` branches grouped? Does the tenant predicate apply to **every branch**?
- Does each read/update/delete operation use an action-specific scope?
- Do counts, aggregations, `populate`/`lookup`, exports, or `bulkWrite` have code paths bypassing policy?
- Do results ever include documents from another tenant or unauthorized fields?

Log correlation ID, endpoint, policy name, query type, result count, affected row count, latency, and error codes. Avoid logging raw personal data, tokens, or full sensitive queries. Bound execution time, page counts, string lengths, array sizes, and regex costs; an injection-free filter can still overload the database.

## 20. Common Mistakes

| Flawed Practice | Risk | Alternative |
|---|---|---|
| `find(req.body.filter)` | Client picks operators/query objects | Schema + server-side query builder |
| `{tenantId, ...userFilter}` | Overwrites tenant | Never spread untrusted filters |
| Reorder spread and call it safe | Still accepts unexpected expressions/operators | Explicitly construct permitted fields |
| Tenant only inside one OR branch | Other branches can cross tenants | Tenant is an AND predicate for all branches |
| `findOne({_id})` | IDOR/BOLA | Include read scope in query |
| Reuse read scope for updates | Readers can modify documents | Action-specific scopes |
| `$set: req.body` | Mass assignment | Allowlist editable fields |
| `upsert:true` on edit endpoint | Inserts document when write scope mismatches | Separate create/update policies |
| Unfiltered `count` | Leaks aggregate counts | Reuse the same read scope |
| Unscoped `$lookup` | Leaks data through joins | Enforce policy on every joined source |
| Arbitrary client regex | Pattern/cost abuse | Escape literals, cap bounds, use search indexes |
| Trust ODM schema to authorize | Casting is not authorization | Server policy + integration tests |
| Trust config fetched from DB | Second-order injection/bypass | Revalidate and reapply scope |
| Check HTTP 200 without inspecting data | Misses leaked/altered records | Assert IDs, fields, counts, mutations |

## 21. Code Review Checklist

1. Are read, edit, delete, and field-level access policies clearly defined?
2. Are active tenant and roles verified from auth/membership rather than the request body?
3. Do any query paths pass raw `req.body.filter`, `req.query`, or raw pipelines directly?
4. Are all search fields and operators constructed from allowlists after parsing?
5. Is access scope enforced across every `$or` branch and combined properly with search criteria?
6. Do `_id`-based endpoints include tenant/owner/ACL predicates for the exact action?
7. Do updates/deletes enforce permissions directly in their filter rather than only in a prior read?
8. Are sensitive fields (`tenantId`, `ownerId`, `editors`, `visibility`) protected from mass assignment?
9. Have `upsert`, `replace`, `bulkWrite`, and aggregations been identified and audited?
10. Do counts, exports, reports, and background jobs enforce equivalent permission policies?
11. Are joined collections checked for access permissions?
12. Do tests cover multi-tenant isolation, different owners, revoked ACLs, operator injection, malformed IDs, and unauthorized writes?
13. Are query costs, limits, indexes, projections, and safe logging enforced?

## 22. Case Study Exercise: Shared Organization Documents

An application stores documents:

~~~json
{
  "_id": "Real database ObjectId of document",
  "tenantId": "tenant-42",
  "ownerId": "user-7",
  "visibility": "private",
  "status": "draft",
  "title": "Project notes",
  "editors": ["user-9"],
  "deletedAt": null
}
~~~

Search API receives:

~~~json
{
  "search": {
    "status": "draft",
    "title": "Project notes"
  },
  "sortBy": "recent",
  "pageSize": 20
}
~~~

Policy:

- Members act only within their verified tenant.
- Owners can read and edit undeleted documents.
- Same-tenant members can read documents with `visibility = "tenant"`, but cannot edit by default.
- Editors listed in the ACL can edit a permitted subset of fields, never changing tenant/owner.
- Field `internalComments` is restricted to higher-privileged roles.

Tasks:

1. Design the schema for `search`: allow only string `status` and `title`; reject operator objects and unknown fields.
2. Implement distinct `buildReadScope` and `buildEditScope`; explain how editors are verified and how revoked rights are handled.
3. Construct the read filter using `$and`; validate sort keys and `pageSize` via allowlists/bounds.
4. Build an `_id` lookup endpoint with tenant + read scope, using a projection omitting `internalComments`.
5. Implement an atomic update operation with edit scope and `$set` covering only editable fields.
6. Create fixtures for two tenants, multiple owners/editors/viewers, and private/tenant-visible documents; verify results per role.
7. Test counts and summary reports, especially pipelines using `$lookup`.
8. Verify behavior when editor rights are revoked before a background job executes.

Your solution should trace **the source of each predicate**, separate read vs. write permissions, show the resulting queries, and present test evidence; merely rejecting `$` characters is insufficient.

## 23. Self-Check Questions

1. How does document filter authorization differ from schema validation and authentication?
2. Why does knowing a valid ObjectId not prove read permission on a document?
3. Why can `{"username":{"$ne":null}}` alter query semantics?
4. Is reversing object-spread order sufficient to prevent NoSQL injection?
5. Compare `tenant AND (owner OR shared)` with `(tenant AND owner) OR shared`.
6. Does `$and` make a raw user filter trustworthy? Why or why not?
7. Does being able to read a document with `visibility = "tenant"` imply permission to edit it?
8. Why should `updateOne` filters include permission and status predicates rather than `_id` alone?
9. What are the risks of `$set: req.body`?
10. Why must `upsert: true` be reviewed against creation permissions?
11. How can counts and aggregations leak data even without returning raw documents?
12. Does a leading `$match` in a pipeline automatically protect every `$lookup`?
13. What does JSON key `"\u0024ne"` become after parsing?
14. Why must filters loaded from saved configurations still be revalidated?
15. What tests prove zero cross-tenant results and zero unauthorized writes occur?

## Conclusion

**Document filter authorization** maintains a vital NoSQL boundary: clients supply only search criteria, while **authorized data scope** is built by the backend from verified identity, membership, permissions, and the requested action. Schema validation blocks object/operator injection; query builders and allowlists keep clients from dictating structure; properly grouped `$and`/`$or` clauses preserve tenant/owner predicates across every branch. ID lookups, updates/deletes, counts, aggregations, exports, and jobs must each enforce matching permission scopes. Safety is proven by actual test data and verified side effects, not merely by queries executing without error.
