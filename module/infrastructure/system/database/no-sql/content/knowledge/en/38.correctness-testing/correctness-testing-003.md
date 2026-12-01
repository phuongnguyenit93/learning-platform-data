# Testing CRUD and Distinguishing Create, Replace, Upsert, and Partial Update

## 1. Opening Scenario: Same HTTP 200, Completely Different Data Changes

A Java application manages product profiles in MongoDB. Initially, the collection contains this document:

```json
{
  "_id": "tenant-A|P100",
  "tenantId": "tenant-A",
  "productId": "P100",
  "name": "Office Desk",
  "priceMinor": 1250000,
  "currency": "VND",
  "attributes": {
    "color": "walnut",
    "material": "wood"
  },
  "tags": ["office", "new"],
  "version": 3
}
```

A request wants to rename the product:

```json
{"name": "Executive Office Desk"}
```

The following four write modes can yield completely different results:

1. **Create / insert:** add only if absent; if key `tenant-A|P100` already exists, return a conflict rather than replacing.
2. **Replace / overwrite:** replace the entire document with the new representation; omitted fields may disappear.
3. **Upsert:** create if missing; update or replace if found, depending on the chosen operation.
4. **Partial update:** modify only `name`, preserving `priceMinor`, `attributes`, `tags`, and all other fields.

A test that asserts only `HTTP 200` or `acknowledged=true` will fail to catch accidental deletion of `priceMinor`, `tags`, or `tenantId`.

That is why **"Database NoSQL → Correctness Testing → Testing CRUD and Distinguishing Create, Replace, Upsert, and Partial Update"** focuses on **before-and-after state, execution preconditions, invariants, and failure-mode outcomes**. The goal of testing is the actual data contract, not just method names.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Create, Read, Update, and Delete at both the API and database layers.
2. Specify exact semantics for **insert-only**, **replace**, **update-existing**, **upsert**, **patch**, and **delete**.
3. Build an input matrix covering existing/missing records, valid/invalid payloads, and present/missing/null fields.
4. Verify field preservation or removal across replace and partial update, including nested objects and arrays.
5. Verify uniqueness, tenant isolation, ownership, state transitions, and optimistic locking.
6. Interpret `matchedCount`, `modifiedCount`, `upsertedId`, affected items, and response codes without over-inferring.
7. Distinguish an idempotent request from counter increments, array appends, or operations with side effects.
8. Test duplicate requests, unknown-outcome timeouts, retries, concurrent writes, and race conditions.
9. Write Java/JUnit integration tests against real NoSQL engines in isolated test environments.
10. Understand write semantics differences across MongoDB, DynamoDB, Cassandra, Redis, and Elasticsearch/OpenSearch.
11. Design cross-store, CDC, cache, search projection, and deletion consistency tests.
12. Build checklists, runbooks, and PASS/FAIL criteria before shipping CRUD changes to production.

## 3. CRUD Is Four Broad Labels, Not Four Single Semantics

| Category | Question Before Writing Tests | Behaviors to Distinguish |
| --- | --- | --- |
| Create | What if the ID already exists? | Reject, replace, or merge? |
| Read | What if unauthorized, missing field, or replica lag? | Not found, denied, stale read |
| Update | Replace whole record or part? What if missing? | Replace, set, increment, append, upsert |
| Delete | Hard delete, soft delete, or tombstone/TTL? | Hard delete, soft delete, expire |
| Bulk operations | What if only part succeeds? | Ordered/unordered, partial progress |
| Transaction | What if multiple related records change? | Atomicity, conditional failure, unknown outcome |

**Never assume `update` means partial or `save` means upsert based purely on an API wrapper name.** Every driver, ODM, and repository framework has different options and defaults. Tests must inspect the actual database command and resulting state.

## 4. Stating Contracts in Terms of State

For a record with key \(k\), define:

- \(S\): database state before the operation.
- \(op\): the CRUD operation.
- \(S'\): database state after the operation on success.
- \(e\): error/result per contract.

\[
(S,op)\rightarrow(S',e)
\]

Test suites must specify:

```text
PRECONDITION:
  Record exists? Version? Tenant? Status? Permissions?

ACTION:
  Insert / Replace / Update / Upsert / Delete

POSTCONDITION:
  Which records exist?
  Which fields changed? Which fields remained?
  How did counts/versions/TTL/indexes/relations change?
  What side effects or events occurred?
```

Never assert only `e == SUCCESS`; always assert the matching `S'`.

## 5. Sample Data Convention Used in This Lesson

Examples use a `Product` entity:

```json
{
  "_id": "T-A|P100",
  "tenantId": "T-A",
  "productId": "P100",
  "name": "Office Desk",
  "priceMinor": 1250000,
  "stock": 12,
  "status": "ACTIVE",
  "attributes": {
    "color": "walnut",
    "material": "wood"
  },
  "tags": ["office", "new"],
  "version": 3
}
```

**Baseline invariants:**

- `_id` belongs to the authenticated tenant.
- `tenantId` cannot be altered by client request payloads.
- `priceMinor` is non-negative; `stock` obeys domain policy.
- `version` guards concurrency where required by workflow.
- Fields outside the request scope do not silently vanish.
- Write commands from another tenant must never affect this record.

Values and business rules are illustrative; real applications require their own schemas, permissions, business conditions, and type mappings.

## 6. Distinguish API Intent from Database Operation

HTTP conventions typically suggest:

| HTTP | Common Intent | Never Assume |
| --- | --- | --- |
| `POST /products` | Create resource or execute command | Always insert-only |
| `PUT /products/{id}` | Set resource to submitted representation | Every PUT performs physical replace |
| `PATCH /products/{id}` | Modify part per patch format | Every PATCH uses `$set` |
| `GET /products/{id}` | Read | Always sees just-written data immediately |
| `DELETE /products/{id}` | Delete or mark deleted | Always hard delete |

REST semantics do not force a specific NoSQL driver method. For instance, `PUT` may be implemented via validated `$set` updates to preserve server-managed metadata. The **API contract** is what tests must protect.

### 6.1. Define Explicit HTTP Responses

One example contract might define:

```text
POST create success      -> 201 Created
POST duplicate ID        -> 409 Conflict
PUT replace success      -> 200/204
PATCH update success     -> 200/204
PATCH missing record     -> 404
POST async accepted      -> 202 Accepted
Conditional version fail -> 409 or 412 per API contract
```

These are **design choices**; database drivers do not return HTTP status codes directly. Test HTTP mapping at the API layer and write outcomes at the DB layer separately.

## 7. Insert-Only: Create New and Reject on Key Collision

Desired behavior:

```text
State: no key K
Insert(K,V) -> K=V, created

State: K exists
Insert(K,V2) -> conflict, K remains unchanged
```

An insert is truly "create-only" only when the backend or an atomic constraint **prevents overwriting an existing record**.

### 7.1. Testing the Happy Path

1. Verify key `K` does not exist in the test namespace.
2. Call create with a valid payload.
3. Assert the status/result is created.
4. Read `K` back under the defined consistency contract.
5. Assert all fields, defaults, and server-generated timestamps/IDs.
6. Assert the record count increased by exactly one.

### 7.2. Testing Duplicates

1. Create `K`.
2. Call create again with the same `K` and a different payload.
3. Assert an `ALREADY_EXISTS`/duplicate-key error class per contract.
4. Read `K`: **the original payload must remain intact**.
5. Assert no extra records or unintended business events were emitted.

A create request that returns an error while silently overwriting the price is a critical bug.

## 8. Uniqueness Applies Beyond Primary Keys

A product has:

```text
_id = T-A|P100
externalSku = SKU-123
```

If the business requires `externalSku` to be unique **within a tenant**, tests must verify the `(tenantId, externalSku)` constraint:

```text
T-A / SKU-123  -> first create allowed
T-A / SKU-123  -> second product rejected
T-B / SKU-123  -> allowed if policy permits
```

### 8.1. Application-Level Pre-Checks Are Not Enough

Anti-pattern:

```text
if (!existsBySku(sku)) {
    insert(product);
}
```

Two concurrent requests can both observe `exists=false` and both insert. You need a **unique index, conditional write, LWT**, or another exclusive protocol backed by proven atomicity.

### 8.2. Null and Missing Values in Unique Indexes

Semantics for `null`, missing fields, sparse/partial indexes, and collation vary across engines. Test missing SKUs, `null` SKUs, empty SKUs, casing differences, and Unicode normalization according to the contract.

## 9. Replace: Overwriting the Record Representation

Suppose the prior record is:

```json
{
  "_id": "T-A|P100",
  "name": "Office Desk",
  "priceMinor": 1250000,
  "attributes": {"color":"walnut","material":"wood"},
  "tags": ["office","new"]
}
```

Replacing it with:

```json
{
  "_id": "T-A|P100",
  "name": "Wooden Desk"
}
```

Under standard full-document replacement semantics, the result is:

```json
{
  "_id": "T-A|P100",
  "name": "Wooden Desk"
}
```

`priceMinor`, `attributes`, and `tags` **are not preserved** unless the API/service explicitly carries them over into the replacement or the engine documents different semantics.

### 9.1. Tests Must Verify Removed Fields

Checking only `name == "Wooden Desk"` is insufficient. Assert:

```text
name = "Wooden Desk"
priceMinor absent
attributes absent
tags absent
```

or, if the contract requires preserving `priceMinor`, the test should clearly reflect that **the service implements a patch rather than a full replacement**.

### 9.2. Server-Managed Fields

If `createdAt`, `tenantId`, or `version` are server-protected, full replacement must follow explicit preserve/recompute rules. Never copy `tenantId` from the raw request body just to "fill in fields."

## 10. Replace Is Not the Same as Changing `_id`

In MongoDB, `_id` is immutable for an existing document. `replaceOne` is not an identity-renaming command: the replacement may omit `_id` (keeping the old one) or must match the existing `_id`.

Tests should verify:

- Valid replacement with the same `_id`.
- Replacement omitting `_id`.
- Replacement with a different `_id`.
- Filter matching the right tenant record.
- Target fields updated after replace.
- No extra document created under another `_id` when upsert is disabled.

Never use `replace` to "move a document to a new key"; changing `_id` requires a dedicated migration/mapping workflow.

## 11. Partial Update: Modifying Only Specified Fields

Payload:

```json
{"name": "Wooden Desk"}
```

A partial update preserves untouched fields:

```json
{
  "_id": "T-A|P100",
  "name": "Wooden Desk",
  "priceMinor": 1250000,
  "attributes": {"color":"walnut","material":"wood"},
  "tags": ["office","new"]
}
```

### 11.1. Test Untouched Fields as Well as Changed Ones

Tests must verify:

- `name` updated accurately.
- `priceMinor` stayed unchanged.
- `tenantId`, `_id`, `createdAt`, and owner stayed unchanged.
- Nested objects and arrays were not unexpectedly wiped.
- `version` incremented properly if optimistic locking is enabled.
- No new record was created when the operation is **update-existing-only**.

### 11.2. `PATCH` Does Not Imply Auto-Create

Some APIs require `PATCH` on a non-existent ID to return `404`; others define explicit upsert behavior. Do not let driver defaults create unwanted records when the API contract is **update-existing-only**.

## 12. Upsert: Two Branches — Create and Update

**Upsert** = update/replace if found; insert if not found, according to the specific command.

```mermaid
flowchart TD
    A["Upsert(filter, mutation)"] --> B{"Matching record found?"}
    B -->|Yes| C["Update / replace branch"]
    B -->|No| D["Create branch"]
    C --> E["Result + postconditions"]
    D --> E
```

### 12.1. Contracts Require Two Test Suites

**Case 1 — record exists:** verify only intended fields change, no duplicate is created, and out-of-scope fields remain intact.

**Case 2 — record absent:** verify default fields, keys, `createdAt`, `tenantId`, required fields, and uniqueness constraints.

### 12.2. Upsert Update Differs from Replace Upsert

- `updateOne(..., {$set:...}, upsert=true)` adds/modifies fields using update operators.
- `replaceOne(..., replacement, upsert=true)` creates/replaces the **entire** representation using replacement semantics.

Sharing `upsert=true` does not make the resulting target state identical.

## 13. Minimal Before–After State Matrix

| Operation | K Absent | K Exists |
| --- | --- | --- |
| Insert-only | Create K | Conflict, preserve K |
| Replace-existing-only | Not found / no match | Replace K's representation |
| Replace-upsert | Create from replacement | Replace K's representation |
| Partial update existing-only | Not found / no match | Modify specified fields |
| Partial update upsert | Create from filter + update ops per backend | Modify specified fields |
| Delete existing-only | Not found / idempotent no-op per API | Delete or mark deleted |
| Increment | Missing: depends on backend/guard | Increment value; retry may increment again |

**Every test suite must specify the contract for the missing-record branch.** Never leave missing-key behavior to accidental driver defaults.

## 14. `null`, Missing, and Remove Are Not the Same

Three distinct actions:

```text
A. Omit email field from patch
B. Send email = null
C. Send instruction to remove email field
```

Possible meanings:

| Case | Illustrative Contract |
| --- | --- |
| Missing in partial patch | Keep existing email |
| Explicit null | Store `email=null` |
| Remove / unset | Delete `email` field from document |
| Missing in full replacement | `email` field disappears |
| Explicit null in replacement | `email` field exists with value `null` |

### 14.1. Do Not Use a DTO That Erases the Distinction

A `record PatchRequest(String email)` may fail to distinguish `"email":null` from an omitted `email`, depending on the serializer. If the API needs all three states, use a wrapper supporting **absent / null / value**, or explicit JSON Patch operations.

### 14.2. Queries on `null` Can Be Misleading

In MongoDB, querying `{"email": null}` can match documents with `email=null` **and** documents missing the field, per query semantics. Combine `$exists` or explicit type checks when tests need to separate the two.

## 15. JSON Merge Patch and JSON Patch Differ from Partial `$set`

**JSON Merge Patch (RFC 7396)** has specific rules:

```json
{"email":null}
```

typically means **remove the field** from the target object in a merge patch, rather than setting `email` to JSON `null`. Arrays are replaced wholesale rather than merged element-by-element.

**JSON Patch (RFC 6902)** is a list of operations:

```json
[
  {"op":"replace","path":"/name","value":"Wooden Desk"},
  {"op":"remove","path":"/attributes/color"},
  {"op":"test","path":"/version","value":3}
]
```

### 15.1. Media Type Is Part of the Contract

```http
Content-Type: application/merge-patch+json
```

differs from:

```http
Content-Type: application/json-patch+json
```

and both differ from custom JSON update DTOs. Tests must verify media-type handling, semantics of `null`, arrays, `remove`, `test`, and invalid paths.

### 15.2. JSON Patch `test` Is Not Automatically an Atomic DB CAS

If a service reads a resource, evaluates `test` in memory, and writes later in a separate non-atomic step, a concurrent writer can mutate the resource in between. Enforce version/conditional checks inside the atomic database write when correctness requires it.

## 16. Nested Objects: Replacing the Whole Object or Just One Path?

Source:

```json
{
  "attributes": {
    "color": "walnut",
    "material": "wood"
  }
}
```

Two different MongoDB updates:

```javascript
{$set: {"attributes": {"color": "black"}}}
```

and:

```javascript
{$set: {"attributes.color": "black"}}
```

The first **replaces the `attributes` object** with one holding only `color`, wiping `material`; the second updates only the nested `color` field and preserves `material`.

### 16.1. A Crucial Test

Before updating, seed two nested fields. After updating, assert `material` still exists. Checking only `color` lets the bug escape.

### 16.2. Dynamic Field Names

Never let clients send arbitrary dotted paths or MongoDB update operators without validation and allowlisting. A patch payload could otherwise tamper with `tenantId`, `ownerId`, `status`, or other protected fields.

## 17. Arrays: Replace, Append, Add-to-Set, and Remove

Given:

```json
{"tags":["office","new"]}
```

Different operations carry different meanings:

- Replace array with `["office"]`.
- Append `"sale"` to the end (duplicates possible).
- Add-to-set `"office"`: avoids duplicates according to engine equality semantics.
- Remove `"new"` from the array.
- Update a single element by condition or position.

### 17.1. Different Idempotency Properties

```text
SET tags = ["office","sale"]  // Repeating usually preserves state
PUSH "sale"                   // Repeating can append twice
ADD_TO_SET "sale"             // Repeating typically avoids duplicates
PULL "sale"                   // Repeating after first removal leaves state unchanged
```

Even when state stops changing on replay, emitted events, `updatedAt`, version counters, and audit logs may still advance. **State idempotence** differs from **side-effect idempotence**.

### 17.2. Testing Arrays Where Duplicates Are Valid

Do not use add-to-set if a domain allows two line items with the same `productId`. Assign stable `lineId`s and define an explicit update policy.

## 18. Set, Increment, and Append: Which Updates Are Safe to Retry?

| Operation | Replaying Same Payload on Same State | Caution |
| --- | --- | --- |
| `set(price=100)` | Usually value-idempotent | Side effects / version may advance |
| `unset(field)` | Usually state-idempotent | Audit / event behavior |
| `inc(stock,+1)` | Not idempotent | Double increment on retry |
| `push(tags,"x")` | Not idempotent | Duplicate elements |
| `addToSet(tags,"x")` | Usually equality-idempotent | Document equality / ordering |
| Conditional insert | Second attempt conflicts | Must reconcile same intent |
| Conditional update / version CAS | Retry fails after first succeeds | Needs authoritative lookup |
| Delete key | Replay leaves state absent | Response / event semantics differ |

Never judge idempotency solely from an HTTP method name; evaluate source state, versions, conditions, side effects, and retry protocols.

## 19. Business-Operation Idempotency Keys

A create request may time out after committing. Unsure of the outcome, the client retries.

One design uses:

```text
tenantId + operationType + idempotencyKey
```

backed by a ledger entry:

```json
{
  "tenantId":"T-A",
  "operationType":"CreateOrder",
  "idempotencyKey":"R-9001",
  "payloadFingerprint":"approved-fingerprint",
  "status":"SUCCEEDED",
  "resultResourceRef":"O1001"
}
```

### 19.1. Tests to Run

1. First submission: succeeds.
2. Replay with same key and same payload: returns the original outcome per contract, without creating another record.
3. Replay with same key and different payload: raises conflict.
4. Two concurrent requests with the same key: at most one produces business side effects.
5. Ledger expiry aligns with the retry window.
6. Colliding keys across tenants never leak another tenant's result.

Never treat a duplicate-key error as an automatic "idempotent success" without verifying the existing record matches the same intent.

## 20. MongoDB `insertOne`: Create Only

Illustrative Java Sync Driver snippet:

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

public final class CreateProduct {
    public static void insert(
            MongoCollection<Document> products,
            String tenantId,
            String productId) {

        String id = tenantId + "|" + productId;

        Document newProduct = new Document("_id", id)
            .append("tenantId", tenantId)
            .append("productId", productId)
            .append("name", "Wooden Desk")
            .append("priceMinor", 1250000L)
            .append("version", 1L);

        products.insertOne(newProduct);
    }
}
```

If `_id` already exists, the unique index blocks duplicate insertion. This minimal snippet omits validation, authorization, tenant ID escaping/encoding, and exception mapping.

### 20.1. Testing Duplicate Keys

```java
products.insertOne(new Document("_id", "T-A|P100")
    .append("name", "A"));

assertThrows(MongoWriteException.class,
    () -> products.insertOne(
        new Document("_id", "T-A|P100")
            .append("name", "B")));
```

After the exception, read the document back and assert `name == "A"`; never stop at `assertThrows`. Also verify `getError().getCode()` or error category where required by mapping and driver version.

## 21. MongoDB `replaceOne`: Full Document Replacement

```java
import static com.mongodb.client.model.Filters.*;

Document replacement = new Document("_id", "T-A|P100")
    .append("tenantId", "T-A")
    .append("productId", "P100")
    .append("name", "New Wooden Desk")
    .append("version", 4L);

var result = products.replaceOne(
    and(
        eq("_id", "T-A|P100"),
        eq("tenantId", "T-A")
    ),
    replacement
);
```

If the original document contained `priceMinor`, `stock`, `attributes`, and `tags`, this replacement **drops them**. Tests must assert those fields vanish—or, if they must remain, the API must not invoke `replaceOne` with an incomplete payload.

### 21.1. `replaceOne` Does Not Upsert by Default

Without `ReplaceOptions().upsert(true)`, a non-matching filter creates no document.

### 21.2. Negative Test: Not Found

```text
Given no T-A|P999
When replaceOne({_id:"T-A|P999"}, replacement) without upsert
Then matchedCount=0
And no new document exists
```

The API layer may map this to 404, whereas the driver returns a write result. Test both layers.

## 22. MongoDB `updateOne`: Field-Level Updates

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

var result = products.updateOne(
    and(
        eq("_id", "T-A|P100"),
        eq("tenantId", "T-A")
    ),
    combine(
        set("name", "New Desk"),
        set("attributes.color", "black"),
        inc("version", 1)
    )
);
```

Tests:

```text
name changes accurately
attributes.color changes accurately
attributes.material preserved
priceMinor preserved
tags preserved
tenantId preserved
version increments exactly once
```

### 22.1. Plain `updateOne` Does Not Create When Missing

The missing branch creates nothing unless `UpdateOptions().upsert(true)` or another mechanism is configured. Test this explicitly.

### 22.2. Never Accept Update Operators from Clients

Never pass raw JSON bodies into `$set` if they could contain `tenantId`, `ownerId`, `isAdmin`, or disallowed dotted paths. Use allowlisted DTOs and populate tenant values from the verified security context.

## 23. MongoDB `upsert=true`: Testing Both Insert and Update Branches

```java
import com.mongodb.client.model.UpdateOptions;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

var result = products.updateOne(
    eq("_id", "T-A|P100"),
    combine(
        set("name", "New Desk"),
        set("tenantId", "T-A"),
        setOnInsert("createdAt", java.util.Date.from(
            java.time.Instant.parse("2026-11-14T02:00:00Z")))
    ),
    new UpdateOptions().upsert(true)
);
```

If the document exists, `$set` updates `name` and `tenantId`, while `$setOnInsert` applies only to the insert branch. If absent, the operation creates the document from filter equality terms and update operators, including `$setOnInsert` fields.

### 23.1. Test Both Branches

**Insert branch:**

```text
upsertedId non-null per driver result
new document includes all required fields
createdAt populated
created audit event emitted once per contract
```

**Update branch:**

```text
matchedCount matches expectations
upsertedId is null
original createdAt preserved
untouched fields preserved
```

### 23.2. `upsert` Can Produce Incomplete Documents

If you only `$set` `name`, the insert branch may omit `priceMinor`, `currency`, `schemaVersion`, and other required fields. Validate schemas/DTOs on the insert path, not just happy-path updates.

## 24. MongoDB: `matchedCount`, `modifiedCount`, `upsertedId`

`UpdateResult` provides:

```text
wasAcknowledged
matchedCount
modifiedCount
upsertedId
```

Interpretation:

| Case | Typical Observation |
| --- | --- |
| Matched and data changed | `matched=1, modified=1` |
| Matched and set to identical value | `matched=1, modified=0` |
| No match, no upsert | `matched=0, modified=0` |
| No match, upsert succeeded | `upsertedId` populated |
| Unacknowledged write concern/result | Cannot rely on counts |

### 24.1. `modifiedCount=0` Does Not Prove the Record Is Missing

The record may exist while the new value equals the existing one. Conversely, `matchedCount=0` can result from a version, tenant, or status predicate mismatch—not necessarily a missing ID.

### 24.2. Acknowledgment Does Not Guarantee Immediate Visibility on Every Replica

Write durability and replication depend on write concern. Test read-after-write under your defined read preference, read concern, and consistency contract instead of mistaking a lagging secondary for a lost write.

## 25. MongoDB: `findOneAndUpdate` and Before/After Images

An API may need to return the document after updating. In MongoDB, `findOneAndUpdate` can be configured to return either the **before** or **after** image via driver options.

### 25.1. Verify the Returned Image

```text
Given stock=10
When increment stock by 1
Then final stock=11
And returned document reflects selected BEFORE or AFTER contract
```

If the application expects `stock=11` while the driver returns the before image `10`, the business response is wrong even though the database updated properly.

### 25.2. Single-Document Atomicity Is Not a System-Wide Transaction

`findOneAndUpdate` is atomic on its target document, yet does not atomically update a Cassandra read model or Kafka event stream. Test outbox and reconciliation at the system level.

## 26. MongoDB Nested and Array Operators: Detailed Before/After Tests

Common update operators:

```javascript
{$set: {"attributes.color":"black"}}
{$unset: {"attributes.material":""}}
{$inc: {"stock":2}}
{$push: {"tags":"sale"}}
{$addToSet: {"tags":"office"}}
{$pull: {"tags":"new"}}
```

### 26.1. Required Tests

- Nested `$set` preserves sibling fields.
- `$unset` removes the field completely rather than setting `null`.
- `$inc` increments accurately and handles absent fields or invalid types per engine rules.
- `$push` allows duplicates per semantics.
- `$addToSet` prevents duplicates per equality rules.
- `$pull` removes matching elements.
- Positional/array filters modify only intended elements.
- Order of untouched elements remains stable.

### 26.2. Array Elements That Carry Identity

If two line items share `productId` with distinct `lineId`s, updating by `productId` may unintentionally mutate both. Use stable line identifiers and test multi-element arrays with shared attributes.

## 27. Java/JUnit: Integration Test Suite for MongoDB

This example connects to an isolated test MongoDB instance configured via environment variable rather than a production connection string.

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.*;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;
import static org.junit.jupiter.api.Assertions.*;

class MongoCrudContractTest {
    private static MongoClient client;
    private MongoCollection<Document> products;

    @BeforeAll
    static void connect() {
        String uri = System.getenv("TEST_MONGODB_URI");
        assertNotNull(uri, "Test MongoDB URI required");
        client = MongoClients.create(uri);
    }

    @AfterAll
    static void close() {
        if (client != null) client.close();
    }

    @BeforeEach
    void setup() {
        products = client
            .getDatabase("crud_contract_test")
            .getCollection("products");

        // Use a dedicated test database only.
        products.deleteMany(new Document());
        products.insertOne(new Document("_id", "T-A|P100")
            .append("tenantId", "T-A")
            .append("name", "Old")
            .append("priceMinor", 1200L)
            .append("attributes", new Document("color", "red")
                .append("material", "wood")));
    }

    @Test
    void partialUpdateKeepsOtherFields() {
        var result = products.updateOne(
            eq("_id", "T-A|P100"),
            set("attributes.color", "black"));

        assertEquals(1L, result.getMatchedCount());

        Document after = products.find(
            eq("_id", "T-A|P100")).first();

        assertNotNull(after);
        assertEquals(1200L, after.getLong("priceMinor"));
        Document attributes =
            (Document) after.get("attributes");
        assertEquals("black", attributes.getString("color"));
        assertEquals("wood", attributes.getString("material"));
    }

    @Test
    void replaceRemovesUnspecifiedFields() {
        var result = products.replaceOne(
            eq("_id", "T-A|P100"),
            new Document("_id", "T-A|P100")
                .append("tenantId", "T-A")
                .append("name", "New"));

        assertEquals(1L, result.getMatchedCount());

        Document after = products.find(
            eq("_id", "T-A|P100")).first();

        assertNotNull(after);
        assertFalse(after.containsKey("priceMinor"));
        assertFalse(after.containsKey("attributes"));
    }
}
```

### 27.1. Scope and Limitations

- This example uses `crud_contract_test` and wipes the fixture; **point only to an isolated test environment**, never production.
- For parallel test execution, use a unique collection or namespace per test.
- Type fidelity (`Long` vs. `Integer`) depends on how BSON fixtures are seeded.
- This snippet omits Testcontainers, replica sets, and failover; test those against topologies matching production.

## 28. JUnit: Testing Both Upsert Branches

A skeleton:

```java
@Test
void updateWithUpsertCreatesOnlyWhenMissing() {
    products.deleteOne(eq("_id", "T-A|P200"));

    var first = products.updateOne(
        eq("_id", "T-A|P200"),
        combine(
            set("name", "First"),
            set("tenantId", "T-A"),
            setOnInsert("createdBy", "migration-test")
        ),
        new UpdateOptions().upsert(true));

    assertNotNull(first.getUpsertedId());

    var second = products.updateOne(
        eq("_id", "T-A|P200"),
        set("name", "Second"),
        new UpdateOptions().upsert(true));

    assertEquals(1L, second.getMatchedCount());
    assertNull(second.getUpsertedId());

    Document after = products.find(
        eq("_id", "T-A|P200")).first();

    assertNotNull(after);
    assertEquals("Second", after.getString("name"));
    assertEquals("migration-test",
        after.getString("createdBy"));
}
```

This snippet extends the test class above and requires `UpdateOptions` imports and setup. The key assertion: **the second call does not erase the insert-only field**.

## 29. Testcontainers and Real Databases: Why Integration Tests Matter

A mocked repository can verify the service called `updateOne`, yet cannot verify:

- MongoDB executes `$set`, `$unset`, and `_id` rules as expected.
- DynamoDB evaluates conditions properly.
- Cassandra timestamp, TTL, and tombstone semantics.
- Redis TTL and `SET` option behavior.
- Search refresh and versioning behavior.
- Unique indexes, collations, and transaction constraints.

A well-structured test suite includes:

```text
Unit tests:
  validation, state machine, key building, policy.

Integration tests:
  driver + database engine, indexes, conditional writes.

API tests:
  authz + HTTP mapping + serialization + retries.

Failure/concurrency tests:
  race, timeout, duplicate delivery, failover.
```

### 29.1. Never Treat Mocks as the Final Source of Truth

A mock can be stubbed to return `modifiedCount=1` even when the real query would return `matchedCount=0` due to a missing tenant filter. Every critical write path needs at least one layer tested against a real backend or verified semantically equivalent environment.

### 29.2. Version Parity

Run tests against database and driver versions matching production, with comparable deployment topologies, indexes, and validators. Local emulators or standalone nodes may not reproduce cluster consistency, IAM, quorum, or failover behavior.

## 30. DynamoDB `PutItem`: Usually Full Replacement at the Key

DynamoDB `PutItem` **creates a new item or completely replaces an existing item with the same primary key**. To enforce create-only, add a condition expression.

Example key:

```text
PK = TENANT#T-A
SK = PRODUCT#P100
```

An unconditional `PutItem` containing only `name` wipes all prior attributes on the existing item at that key.

### 30.1. Conditional Create-Only

```java
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

var request = PutItemRequest.builder()
    .tableName("Products")
    .item(Map.of(
        "PK", AttributeValue.fromS("TENANT#T-A"),
        "SK", AttributeValue.fromS("PRODUCT#P100"),
        "name", AttributeValue.fromS("Wooden Desk")
    ))
    .conditionExpression("attribute_not_exists(PK)")
    .build();

db.putItem(request);
```

For tables with a composite primary key, this condition verifies no item exists at that exact key under DynamoDB semantics. If present, it raises a conditional check failure without overwriting.

### 30.2. Required Tests

- Key absent: creation succeeds.
- Key exists: conditional check fails.
- Existing item's attributes remain intact.
- Replaying the same request creates no duplicates.
- Tenant prefix in `PK` cannot be forged.

## 31. DynamoDB `UpdateItem`: Partial Update That Can Also Create Items

DynamoDB `UpdateItem` updates attributes via expressions such as:

```text
SET #name = :name
REMOVE obsoleteField
ADD counter :delta
DELETE setAttribute :members
```

**Common pitfall:** `UpdateItem` is not inherently "update-only." If the key does not exist and no condition prevents it, `UpdateItem` **creates a new item**.

### 31.1. Require a Condition for Update-Existing-Only

```java
var request = UpdateItemRequest.builder()
    .tableName("Products")
    .key(Map.of(
        "PK", AttributeValue.fromS("TENANT#T-A"),
        "SK", AttributeValue.fromS("PRODUCT#P100")))
    .updateExpression("SET #name = :name")
    .conditionExpression("attribute_exists(PK)")
    .expressionAttributeNames(Map.of(
        "#name", "name"))
    .expressionAttributeValues(Map.of(
        ":name", AttributeValue.fromS("New Desk")))
    .build();

db.updateItem(request);
```

### 31.2. Test Both States

- Existing item: `name` updates while other attributes remain intact.
- Missing item: condition fails; no partial/empty item is created.

Never name a method `updateExisting()` if it invokes `UpdateItem` unconditionally.

## 32. DynamoDB `UpdateExpression`: `SET`, `REMOVE`, `ADD`, `DELETE`

Different update actions:

| Expression | Meaning Within Supported Scope |
| --- | --- |
| `SET` | Assign/modify attributes; supports functions like `if_not_exists` |
| `REMOVE` | Delete attributes |
| `ADD` | Increment/decrement numbers or add elements to sets per API |
| `DELETE` | Remove elements from sets per API; distinct from `DeleteItem` |

### 32.1. `DELETE` in `UpdateExpression` Does Not Delete the Whole Item

A naming trap: `DELETE setAttribute :values` modifies a **set attribute**, whereas `DeleteItem` deletes the **item**.

### 32.2. `ConditionExpression` and `UpdateExpression` Have Distinct Roles

```text
ConditionExpression:
  Is the operation permitted?

UpdateExpression:
  If permitted, which fields change?
```

Tests should exercise both matching and non-matching records, asserting zero state change when denied.

## 33. DynamoDB: `BatchWriteItem` Is Not Conditional Upsert

`BatchWriteItem` batches `PutRequest` or `DeleteRequest` operations, but does not support per-item `ConditionExpression` like `PutItem` or `UpdateItem`.

What to test:

- `PutRequest` on an existing key overwrites the item.
- Batches are not atomic across all items.
- `UnprocessedItems` require bounded retry with backoff.
- HTTP-level 200 does not guarantee every item succeeded.
- Retrying non-idempotent side effects across related systems needs a protocol.
- Never substitute batch writes for optimistic locking.

If business logic needs per-item create-only semantics, use conditional APIs or transactions rather than blind batch puts.

## 34. DynamoDB: Transactions and Multi-Item Correctness

Creating an order may require:

```text
Put Order (if not exists)
Update Inventory (if enough stock)
Put Idempotency record (if not exists)
```

When atomicity across items within DynamoDB's supported scope is required, use transactional APIs (`TransactWriteItems`). Test:

1. All three conditions satisfied → all mutations apply.
2. Insufficient inventory → neither Order nor incorrect ledger record is created.
3. Idempotency key already exists → no double reservation.
4. Timeout with unknown outcome → authoritative lookup.
5. Replaying the same transaction intent creates no duplicate side effects.

DynamoDB transactions carry version-dependent limits, token semantics, and API constraints; never assume they span atomically to an external payment provider or Kafka.

## 35. Cassandra CQL: `INSERT` Usually Means Upsert

In Cassandra, CQL `INSERT` creates or updates a row by primary key; it does not behave like SQL `INSERT` rejecting duplicate primary keys by default.

Example:

```sql
INSERT INTO products_by_id (
  tenant_id,
  product_id,
  name
) VALUES ('T-A', 'P100', 'New Desk');
```

If row `(T-A, P100)` already exists, this statement **updates the specified columns** while preserving others according to timestamp and reconciliation semantics. Never assume it wipes the entire row or raises a duplicate error like MongoDB `insertOne`.

### 35.1. Test Unspecified Columns

Seed:

```text
name="Old", price_minor=1200
```

Execute CQL `INSERT` specifying only `name="New"`. Read back and verify `price_minor` remains per expected semantics. This differs sharply from full-document replacement.

### 35.2. Timestamps and Last-Write-Wins

A write arriving later over the network will not win if its write timestamp is lower. Test out-of-order source timestamps, TTLs, deletes, and conflicts against real deployments; never assume server ordering matches Java invocation order.

## 36. Cassandra `IF NOT EXISTS` and Lightweight Transactions

For create-only semantics, CQL offers conditional inserts:

```sql
INSERT INTO products_by_id (
  tenant_id, product_id, name
) VALUES (?, ?, ?)
IF NOT EXISTS;
```

The LWT/Paxos path provides conditional semantics within Cassandra's supported scope at higher latency/coordination cost than normal writes.

### 36.1. Test the `[applied]` Flag

- Key absent → `[applied]=true` per result semantics.
- Key exists → `[applied]=false`; prior row remains unchanged.
- Concurrent attempts on the same key → at most one creation per contract.
- Timeout after proposal/commit → handle unknown outcomes carefully.

### 36.2. Avoid Using LWTs Blindly for All Bulk Writes

LWTs carry latency and throughput trade-offs. Reserve them for invariants requiring conditional writes; projections can often use eventual upserts under their own model.

## 37. Cassandra `UPDATE` Can Also Create Rows and Columns

CQL:

```sql
UPDATE products_by_id
SET name = 'New Desk'
WHERE tenant_id = 'T-A'
  AND product_id = 'P100';
```

does not prove the row existed beforehand. Under standard CQL semantics, updating by primary key creates the row/cells if absent.

If the API contract is `PATCH existing product`, choose an appropriate mechanism:

- Conditional update / LWT checking existence where supported.
- Or a domain-level existence/version protocol.
- Or an explicit design where upsert is allowed.

### 37.1. Test Create vs. Update

A test checking only final row count cannot distinguish insert from update when both yield one row. Assert missing-record behavior, conditional `[applied]` outcomes, and audit/action contracts.

## 38. Cassandra TTLs, Tombstones, and Deletes Differ from Simple Nulls

Cassandra relies on TTLs, tombstones, and timestamp reconciliation. Setting a column to `null` or issuing `DELETE` writes tombstones according to CQL semantics—not merely `"field": null` in JSON.

Scenarios to test:

```text
Write A with TTL 60s
Update B without TTL
Delete A
Replay older write A
Read at different consistency levels
```

Outcomes depend on data, timestamps, TTLs, and clustering/table definitions; never assume `DELETE` immediately purges bytes from SSTables.

### 38.1. Risk of Data Resurrection

If restore/replay omits tombstones or handles timestamps improperly, deleted data can reappear. This is a correctness bug, not merely a storage detail.

## 39. Redis `SET`: Overwriting the Key Value

For a Redis string:

```text
SET product:T-A:P100 <serialized-product-v1>
SET product:T-A:P100 <serialized-product-v2>
```

The second command **replaces the key's entire value**. It does not parse JSON to merge a single field.

### 39.1. Create-Only and Update-Only

Redis `SET` supports flags such as:

```text
SET key value NX   # set only if absent
SET key value XX   # set only if already present
```

Exact semantics depend on version, configuration, data, and expiry. Test existing keys, missing keys, and keys expiring mid-operation.

### 39.2. `SET` and TTL

Standard Redis `SET` clears existing TTLs unless an explicit preservation option (such as `KEEPTTL` on supported versions) or new expiry is supplied. Verify with `PTTL`, not just value reads.

## 40. Redis Hash: `HSET` Updates a Single Field

With Hashes:

```text
HSET product:T-A:P100 name "Wooden Desk"
HSET product:T-A:P100 priceMinor "1250000"
```

`HSET key field value` updates or creates a **field** inside the Hash—and creates the Hash key if absent. It is not full-document replacement.

### 40.1. Test Untouched Fields

Seed `name`, `priceMinor`, and `currency`. Call `HSET` only for `name`. Read `HGETALL`: `priceMinor` and `currency` must remain untouched.

### 40.2. `HDEL` Differs from `HSET field ""`

```text
HDEL key name    -> deletes field
HSET key name "" -> field remains present with empty string
```

Never treat an empty string as a deletion marker unless the domain explicitly defines it that way.

## 41. Redis JSON and Lua: Do Not Assume Hash Semantics

When using RedisJSON or another document module, JSONPath updates follow their own semantics. Never assume `JSON.SET`, `HSET`, and `SET` behave alike just because they share the word `SET`.

### 41.1. Read–Modify–Write Races

```text
Client A GET value
Client B GET value
Client A SET modified A
Client B SET modified B
```

Client A's update can be lost. If CAS is needed, use `WATCH`/`MULTI` or atomic Lua scripts within supported scope.

### 41.2. Test Races Rather Than Sequential Calls

Two uncontended sequential calls can pass a hundred times. Control interleavings and same-version contention to prove no updates are lost per contract.

## 42. Elasticsearch/OpenSearch: `index`, `create`, and `update` Differ

In Elasticsearch/OpenSearch, document write APIs carry distinct semantics:

- **Index document** at an ID creates or replaces the existing representation.
- **Create-only** requires `create` / `op_type=create`; an existing ID triggers a conflict.
- **Update** performs partial document updates, scripts, or upserts depending on the request.
- **Delete** has specific versioning, real-time get, and search visibility semantics.

### 42.1. Partial Update Does Not Mean Instant Search Visibility

The engine may commit the write while search queries still miss the new version until refresh. Tests must distinguish:

```text
GET by ID sees new state
Search query does not yet see new state
Search after refresh/visibility deadline sees new state
```

Never report data loss merely because an eventual search index has not refreshed yet.

### 42.2. `doc_as_upsert` / Scripted Upsert

When upsert options are enabled, the missing branch creates a document from the payload or script per API rules. Test both branches and verify `createdAt`, `schemaVersion`, and `tenant` fields.

### 42.3. External Versioning

When Search is a CDC read model, verify incoming source versions cannot be overwritten by older events. Versioning and conflict handling depend on the API/version and cannot rely solely on arrival time.

## 43. Couchbase: KV `insert`, `upsert`, `replace`, and `mutateIn`

Couchbase KV SDKs typically expose:

```text
insert    -> create-only
upsert    -> create-or-replace
replace   -> update existing full document (CAS/options)
mutateIn  -> subdocument mutation
remove    -> delete
```

Exact semantics and signatures depend on SDK and server versions.

### 43.1. Test Document Identity and CAS

- `insert` on an existing key fails per contract.
- `upsert` replaces the document.
- `replace` on a missing key does not create one.
- `replace` with stale CAS returns conflict.
- Subdocument `mutateIn` modifies only targeted paths.
- Check whether expiry is preserved or reset per options.

### 43.2. N1QL/SQL++ and KV Are Not Identical

Query services and KV lookups have independent consistency and visibility settings. Never assume a KV update appears immediately across all index queries in the same way.

## 44. Firestore and Document `set` / Merge / `update`

In many Firestore SDKs:

- `set` creates or replaces a document.
- `set` with merge options performs partial updates.
- `update` typically requires the document to exist.
- Transactions and field transforms have specific semantics.

In Java Admin/Server SDKs, check specific capabilities and IAM permissions; client security rules and server IAM **do not always follow the same enforcement path**.

### 44.1. Test Security Paths Too

- A user outside tenant B cannot read or modify B's documents.
- Server/Admin SDK code must never bypass business AuthZ just because it holds broad credentials.
- Merge updates do not delete fields outside scope.
- `update` on a missing document returns the expected error.
- Server timestamp/sentinel transforms behave per contract.

## 45. Comparison Table Across NoSQL Engines

| Engine / Operation | When Key Exists | When Key Absent | Key Test Focus |
| --- | --- | --- | --- |
| MongoDB `insertOne` | Duplicate error | Create | Uniqueness |
| MongoDB `replaceOne`, no upsert | Replace document | No match | Dropped fields |
| MongoDB `updateOne` `$set`, no upsert | Modify fields | No match | Partial state |
| MongoDB `updateOne` upsert | Modify fields | Create | `$setOnInsert` |
| DynamoDB `PutItem` | Usually replaces item | Create | Condition if create-only |
| DynamoDB `UpdateItem` | Modify attributes | Can create | `attribute_exists` |
| Cassandra CQL `INSERT` | Upsert columns | Create | Timestamps / tombstones |
| Cassandra LWT `IF NOT EXISTS` | Not applied | Create | `[applied]` flag |
| Redis `SET` | Replace value | Create | TTL, `NX`/`XX` |
| Redis `HSET` | Set hash field | Can create hash | Partial fields |
| Search `index` | Create/replace doc | Create | Search visibility |
| Search `create` | Conflict | Create | Version conflict |
| Couchbase `upsert` | Replace | Create | CAS / expiry |
| Firestore `set` | Replace per options | Create | Merge behavior |

This table is a starting orientation, **not a substitute for official documentation for your specific product, version, consistency mode, and options**.

## 46. Optimistic Locking: Preventing Lost Updates

Two clients read the same record at `version=3`:

```text
Client A reads v3
Client B reads v3
A changes price -> writes v4
B changes name  -> writes v4 based on v3
```

If B performs a full replacement after A, A's new price is silently lost.

One solution is a conditional write:

```text
UPDATE K WHERE version=3
SET requested fields, version=4
```

Only one operation based on `version=3` may succeed; the other receives a conflict.

### 46.1. Test Real Contention

- Seed `version=3`.
- Start two writers reading v3.
- Assert only one conditional write succeeds when competing on the same version.
- Assert no field is overwritten by a stale payload.
- The losing writer receives a conflict, not success.
- The client can re-read and merge per business policy rather than blindly retrying a stale replace.

## 47. MongoDB CAS: Version Predicate Must Live Inside the Write

```java
var result = products.updateOne(
    and(
        eq("_id", productKey),
        eq("tenantId", trustedTenant),
        eq("version", expectedVersion)
    ),
    combine(
        set("priceMinor", newPriceMinor),
        inc("version", 1)
    )
);
```

If `matchedCount=0`:

```text
ID absent?
Tenant mismatch?
Version conflict?
Different record status?
```

Never tell client A `"record belongs to tenant B"`; keep responses opaque per security policy.

### 47.1. Separate Read-Check-Write Is Not CAS

```java
Document before = products.find(eq("_id", id)).first();
if (before.getLong("version") == expected) {
    products.updateOne(eq("_id", id), set("name", "new"));
}
```

A concurrent mutation can slip between read and write. **The version predicate must be part of the atomic write filter** to block races.

## 48. Multi-Document Updates: Never Infer Atomicity from Method Names

Calling `updateMany` modifies multiple records. In MongoDB, each individual document update is atomic, while the whole batch is not automatically a multi-document transaction.

Example:

```text
100 products need status update
50 products updated
Service hits error/timeout
```

Tests should verify:

- Actual count of modified records.
- Invalid records left untouched?
- Are retries idempotent?
- Is a transaction, saga, or compensation required?
- Does the client response reflect partial progress transparently?
- Are acknowledged writes durable per write concern?

### 48.1. `BulkWrite` Ordered vs. Unordered

A batch hitting a duplicate-key error on item 3 may have already committed items 1 and 2; unordered mode can continue executing remaining items. Tests must inspect bulk write results and actual DB state rather than assuming `exception -> zero writes`.

## 49. Concurrency Tests: Controlled Verification, Not Luck

Structured race test skeleton:

```java
import java.util.concurrent.*;

class ConcurrentCreateTest {
    void raceTwoCreates() throws Exception {
        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Boolean> attempt = () -> {
            ready.countDown();
            start.await();
            return tryCreateSameKeyInTestDatabase();
        };

        try {
            Future<Boolean> a = pool.submit(attempt);
            Future<Boolean> b = pool.submit(attempt);

            ready.await();
            start.countDown();

            boolean first = a.get();
            boolean second = b.get();

            // For create-only: one create succeeds,
            // one receives conflict from unique/conditional guard.
            if (first == second) {
                throw new AssertionError(
                    "Expected exactly one successful create");
            }
        } finally {
            pool.shutdownNow();
        }
    }

    boolean tryCreateSameKeyInTestDatabase() {
        // Adapter: return true only when insert-only succeeds,
        // false specifically on duplicate-key conflict.
        throw new UnsupportedOperationException();
    }
}
```

### 49.1. This Is a Skeleton, Not Runnable As-Is

Provide a real adapter, clean database fixture, and cleanup; if the backend throws a timeout or unknown outcome, classify it explicitly instead of coercing every exception to `false`.

### 49.2. Starting Together Does Not Guarantee Every Interleaving

Latches increase race probability without exhausting all interleavings. For sensitive bugs, combine deterministic hooks/fault injection in test adapters, multiple repetitions, and linearizability checks per contract.

## 50. Linearizability, Serializability, and Eventual Consistency in Tests

Key terms:

- **Linearizability:** each operation appears to occur atomically at a single point between invocation and response, respecting real-time order and object semantics.
- **Serializability:** outcomes match some sequential execution of transactions (not necessarily respecting real-time order).
- **Snapshot isolation:** transactions read a consistent snapshot within supported scope, though write skew may occur.
- **Eventual consistency:** replicas/projections may diverge temporarily and converge once writes stop under valid assumptions.

### 50.1. Do Not Test an Eventual System as Strongly Consistent

After a successful write, a secondary or read model may briefly return stale data. Tests should specify:

```text
Expected immediate behavior on primary/strong read path
Allowed staleness on eventual path
Convergence deadline
No forbidden intermediate state
```

### 50.2. Never Use "Eventual" to Excuse Real Bugs

Tenant B's record appearing in tenant A's response is never "temporary eventual inconsistency." Tenant isolation and safety invariants must hold at all times.

## 51. Read-After-Write Verification per Mutation Type

Test table:

| Mutation | What Should Immediate Read-After-Write See? |
| --- | --- |
| Insert | Record exists per read guarantee |
| Replace | Dropped fields absent; version updated |
| Partial update | Only intended fields changed |
| Upsert insert branch | New record has all required/default fields |
| Upsert update branch | No duplicate; create-only fields preserved |
| Delete | Record absent or marked deleted per policy |
| Increment | Counter incremented once per intent |
| Append | New element appears exact number of times |
| TTL | Key/item disappears per expiry contract, not necessarily instantly |

Evaluate stale reads strictly against the read consistency contract. Avoid arbitrary `Thread.sleep(1000)` calls as your sole oracle; use bounded polling for eventual projections and strong/authoritative reads for primary verification.

## 52. Delete: Hard Delete, Soft Delete, Tombstones, and TTL

**Hard delete:** the resource is no longer accessible as a live record, though bytes may persist temporarily in storage/backups per engine internals.

**Soft delete:**

```json
{
  "_id": "T-A|P100",
  "status": "DELETED",
  "deletedAt": "2026-11-14T02:00:00Z"
}
```

**Tombstone:** an engine deletion marker used for replica and compaction reconciliation.

**TTL:** record/key expiration based on a time policy.

### 52.1. Testing Delete on a Missing Record

```text
DELETE K when absent
```

An API may return `204` or `404`; the final state is absent either way, though response contracts and audit logs differ. Never force every system to return `404`.

### 52.2. Soft Deletes Affect Unique Constraints

If `externalSku` must be unique among active products, test creating a new product with the same SKU after a soft delete. You may need a partial unique index or domain rule; never assume a standard unique index ignores soft-deleted documents automatically.

### 52.3. Never Treat TTL as a Millisecond-Exact Transaction Clock

TTL expiration often carries execution and visibility lag depending on the engine. Test per engine contract and never rely on TTL alone for millisecond-precise business cutoffs.

## 53. Protecting Deletes and Updates by Tenant

An update like:

```java
products.updateOne(eq("_id", productId), update);
```

is dangerous if `productId` is only unique within a tenant or callers can guess another tenant's ID.

Safer filter:

```java
products.updateOne(
    and(
        eq("_id", storedKey),
        eq("tenantId", context.tenantId()),
        eq("status", "ACTIVE")
    ),
    update
);
```

### 53.1. Cross-Tenant Test

Seed:

```text
T-A / P100 -> price=100
T-B / P100 -> price=200
```

Invoke an update as `T-A` targeting `B`'s ID, and assert **both `B`'s price and version remain unchanged**. Check more than HTTP `403`/`404`.

### 53.2. Upsert Can Break Tenant Isolation

If the filter omits tenant scope or `$setOnInsert` pulls `tenantId` from the raw request, an upsert can create or mutate a record in the wrong tenant. Test both missing and existing branches with colliding IDs across tenants.

## 54. Mass Assignment: Clients Must Not Write Arbitrary Fields

A request:

```json
{
  "name": "Wooden Desk",
  "tenantId": "T-B",
  "isAdmin": true,
  "priceMinor": -1,
  "version": 999
}
```

must never be converted directly into:

```javascript
{$set: requestBody}
```

Enforce:

- Field allowlists.
- Type and range validation.
- Server-managed tenant, owner, and version fields.
- Operation-specific permissions.
- State transition validation.
- Reject or ignore unknown fields per API contract.
- Audit logs for sensitive changes.

### 54.1. Negative Payload Testing

Send extra fields, nested paths, operators, out-of-range numbers, long Unicode strings, and oversized payloads. Assert the database changes zero unauthorized fields—including when the API returns a validation error.

## 55. State Machines: Validity Depends on More Than Field Types

Example order states:

```text
DRAFT -> CONFIRMED -> SHIPPED -> DELIVERED
   \-> CANCELLED
```

A partial update may be schema-valid:

```json
{"status":"DRAFT"}
```

yet invalid once the order is already `SHIPPED`.

### 55.1. State Transition Matrix

| Prior Status | Requested | Expected |
| --- | --- | --- |
| `DRAFT` | `CONFIRMED` | Allow |
| `CONFIRMED` | `SHIPPED` | Allow when preconditions met |
| `SHIPPED` | `DRAFT` | Deny |
| `CANCELLED` | `SHIPPED` | Deny |
| `SHIPPED` | `CANCELLED` | Per business policy |

### 55.2. Enforce Transition Guards Inside the Write

If state can change concurrently, a separate read-check followed by an unconditional update is vulnerable to races. Include current state/version predicates inside the atomic conditional write.

## 56. Schema Validation on Replace and Upsert Insert

An update API might only validate `name`, while the upsert insert branch requires `currency`, `priceMinor`, `tenantId`, and `schemaVersion`.

### 56.1. Two Validation Rule Sets

```text
Update existing:
  allowed fields and transitions
  version/tenant condition
  no accidental field deletion

Create branch:
  complete required fields
  defaults, timestamp, identity
  uniqueness and authorization
```

### 56.2. Testing Schema Upgrades

Seed a v1 record missing `schemaVersion`, then execute a v2 partial update. Should it upgrade the schema automatically? If yes, migration must transform data completely rather than setting `schemaVersion=2` while leaving fields in the old format.

### 56.3. Drivers/ODMs May Strip Null Fields

Serializers may drop nulls or apply unexpected defaults. Test end-to-end through `JSON API → DTO → real BSON/item`, not just isolated converters.

## 57. API Error Mapping Must Reflect Real Failure Classes

| DB / Driver Observation | Recommended API Error Class per Contract |
| --- | --- |
| Duplicate key / create-only violation | Conflict / AlreadyExists |
| Conditional version failed | Conflict / PreconditionFailed |
| Authentication failed | Unauthenticated |
| Permission denied | Forbidden / opaque not found |
| Invalid payload/type | Validation error |
| Record not found on update-only | Not found |
| Timeout after write sent | Unknown outcome / operation status |
| Throttling | Retryable overload with backoff |
| Schema mismatch / bug | Internal error + alert |

### 57.1. Not Every Error Is Retryable

- Duplicate key with differing payload: do not retry blindly.
- Permission denied: do not retry hoping permissions appear.
- Validation error: fix input first.
- Throttling/network: bounded retry with backoff.
- Unknown outcome: requires idempotency/lookup.
- CAS conflict: client must refresh and rebase intent.

## 58. Timeouts: Unknown Write Outcomes

Timeline:

```text
Client sends UpdateItem
Server commits change
Network drops ACK
Client sees timeout
```

If the mutation is:

```text
stock += 1
```

retrying blindly can yield `+2` even though the user intended `+1`.

### 58.1. Testing Post-Commit Failures

In a fault-injection environment:

1. Send a mutation with an operation ID.
2. Allow the backend to commit.
3. Drop/block the response to the client.
4. Client observes a timeout.
5. Replay with the same operation ID per protocol.
6. Assert an exactly-once **business effect** via ledger/CAS/dedup.
7. Assert the API never reports "definitely failed" without verifying the outcome.

You do not need exactly-once network delivery to achieve idempotent business behavior; you need the right protocol.

## 59. Read-Before-Write and Stale State

Flow:

```text
GET product v3
Client edits name
PATCH product with If-Match: v3
```

If the record is already at v4, the API should enforce the version precondition and avoid silently overwriting other fields.

### 59.1. HTTP `ETag` / `If-Match`

Example:

```http
PATCH /products/P100
If-Match: "v3"
Content-Type: application/merge-patch+json

{"name":"New Desk"}
```

An API can return `412 Precondition Failed` on mismatch. However, this check must tie into an **actual conditional DB write**, not merely compare a header against cache before issuing an unconditional write.

### 59.2. `ETag` Is Not an Automatic Database Transaction

`ETag` only protects integrity if the server enforces the precondition at commit time or uses an equivalent mechanism. Test concurrent clients to expose races.

## 60. Events and Read Models After CRUD

A MongoDB write may emit an event to Kafka and update OpenSearch and a Redis cache.

```text
MongoDB update
  -> Outbox event ProductUpdated(v4)
  -> Broker
  -> Search projection
  -> Cache invalidation
```

### 60.1. End-to-End Tests Should Not Stop at the Source

For end-to-end SLAs, verify:

- Source state is accurate.
- Event ID/version is accurate with zero duplicate business effects.
- Search receives accurate fields (replace vs. patch).
- Cache invalidation targets the correct tenant key.
- Deletes/tombstones propagate.
- Older events never overwrite newer versions.
- Projections converge within deadline.

### 60.2. When Is Eventual Consistency Acceptable?

If Search is a read model, converging within 5 seconds may satisfy the contract; if Inventory reservation determines overselling, never read stale Search data as the source of truth.

### 60.3. Never Automatically Blame Source Writes for Projection Mismatches

Inspect each layer: source commit, outbox, broker, consumer, projection, and cache. Often CRUD succeeded while the read model is simply still catching up.

## 61. Test Fixtures: Data Must Expose Bugs

A practical fixture set:

```text
T-A / P100: all fields and nested objects populated
T-A / P101: missing attributes
T-A / P102: attributes=null
T-A / P103: tags containing duplicates
T-A / P104: old version
T-B / P100: same productId, different tenant
T-A / P105: soft-deleted
T-A / P106: TTL near expiration
T-A / P107: unknown fields from legacy schema
```

### 61.1. Not Just "Clean" Fixtures

If every document has `name` and `price` with no nested fields, replacement tests will miss nested-field deletion bugs. If every ID is globally unique, tenant-scoping tests may miss missing tenant predicates.

### 61.2. Include Missing Records

Every operation must test the absent-key branch. That is where `insert`, `update`, `replace`, and `upsert` diverge most sharply.

## 62. Complete Decision Matrix for CRUD Test Suites

| Scenario | Insert | Replace-Only | Partial-Only | Upsert |
| --- | --- | --- | --- | --- |
| Key absent | Create | No match | No match | Create |
| Key exists | Conflict | Replace | Partial update | Update/replace |
| Field omitted | Default/validation | May be dropped | Preserved | Branch-dependent |
| Field explicit null | Store/deny per schema | Store/deny | Store/remove per patch semantics | Op-dependent |
| Duplicate request | Conflict, verify intent | May be state-idempotent | Operator-dependent | Operator-dependent |
| Stale version | Depends on unique key | Reject if CAS | Reject if CAS | Must design explicitly |
| Tenant mismatch | Deny | Deny/no match | Deny/no match | Must never create wrong tenant |
| Concurrent writers | Unique constraint | Lost-update risk | CAS if needed | Create/update race |
| Timeout after commit | Ambiguous | Ambiguous | Ambiguous | Ambiguous |
| Missing required fields | Reject/default | Reject if full schema | May be allowed | Reject create branch |

This table guides test case creation, yet no single universal semantics covers all engines; document the exact contract for your backend.

## 63. Property-Based Tests: General Invariants

Key properties:

```text
For any valid record r:
  create(r) then authoritative read(key(r)) == r normalized.

For any existing r and allowed field f:
  patch(f=v) changes f,
  and preserves every unrelated protected field.

For any absent key:
  update-only cannot create an item.

For any existing key:
  insert-only cannot alter its prior value.

For any tenant A != B:
  mutations by A cannot modify B-owned records.

For any version v:
  stale conditional write cannot overwrite version > v.

For any idempotency key k:
  same intent repeated cannot create extra business effects.
```

### 63.1. Data Generators

Generate records featuring:

- Nulls, missing fields, nested objects, arrays.
- Unicode strings and delimiter characters.
- Extreme integers, decimals, empty strings.
- Duplicate candidate keys, tenants sharing resource IDs.
- Status and version transitions.
- TTL boundaries.
- Large documents and deep paths.

### 63.2. Mutation Testing

In the test suite, deliberately swap `updateOne` for `replaceOne` or flip `upsert(true)` to confirm tests fail. If they stay green, semantic test coverage is insufficient. Perform code mutations only in test environments.

## 64. Metamorphic Tests: Changing Unrelated Inputs Preserves Outputs

One check:

1. Seed record `r` with `price=100`, `status=ACTIVE`.
2. Add a new field `shippingNote="fragile"` to the fixture schema.
3. Run `PATCH` changing only `name`.
4. Assert `shippingNote` remains intact.

This catches schema-evolution bugs: partial updates **must not strip fields unknown to older application versions**.

Another check: reordering JSON fields in a semantically equivalent request produces the identical final result, assuming field order is not significant per API contract.

### 64.1. Replace Follows a Different Contract

For `PUT` full replacement, dropping a new field omitted from the replacement payload may be **correct** per contract. Never apply the same "every other field must remain" oracle to both `replace` and `patch`.

## 65. Performance and Resource Limit Testing

Small CRUD operations behave differently under heavy load:

- Upserting a hot key triggers contention.
- CAS retry storms degrade throughput.
- Large bulk writes increase replica lag.
- Replacing large documents amplifies write IO.
- Partial updates on huge arrays incur high cost.
- Mass deletions generate tombstones and compaction pressure.
- Secondary index updates consume write throughput.

### 65.1. Measure Both Correctness and Speed

```text
create_success_ratio
duplicate_conflict_ratio
update_matched_rate
noop_update_rate
upsert_insert_branch_rate
cas_conflict_rate
delete_replay_rate
unknown_write_outcome_rate
source_write_latency_p95_p99
cdc_projection_lag
```

Metric names are illustrative and not assumed to exist natively in drivers.

### 65.2. Workload Skew

Test heavy writes against one key, multiple tenants, one hot tenant, and a cluster missing a replica. `PASS` requires not only low p99 latency, but zero lost updates and zero duplicate business effects.

## 66. Logging and Auditing to Distinguish Operations

Example audit event:

```json
{
  "timestamp":"2026-11-14T03:00:00Z",
  "service":"catalog-api",
  "tenantRef":"T-A",
  "resourceType":"Product",
  "resourceRef":"opaque-ref",
  "operationClass":"PARTIAL_UPDATE",
  "expectedVersion":3,
  "outcomeClass":"UPDATED",
  "sourceVersionAfter":4,
  "idempotencyRef":"operation-781",
  "requestId":"req-001",
  "traceId":"4bf92f3577b34da6a3ce929d0e0e4736"
}
```

### 66.1. Never Log Raw Payloads or Credentials

Prices, PII, and customer notes can be sensitive. Log action, version, sanitized field names, and result class; keep raw diffs only in restricted audit stores when truly required.

### 66.2. Never Treat a Trace ID as Authorization

Having an ID from logs does not prove a caller is authorized to inspect a record. Every lookup and audit API must still enforce authorization.

## 67. Common Anti-Patterns

| Anti-Pattern | Why It Fails | Better Approach |
| --- | --- | --- |
| Testing only HTTP 200 | Does not inspect state | Assert before/after state |
| Calling `save` and guessing semantics | Framework defaults differ | Verify actual driver command |
| `insert` overwrites existing ID | Breaks create-only | Unique/conditional insert |
| PUT and PATCH share `replace` | Patch wipes fields | Separate contracts |
| `$set` whole nested object for one field | Drops sibling fields | Dotted paths / patch AST |
| Treating `null` as always meaning remove | Patch formats vary | Explicit absent/null/remove policy |
| Assuming `updateOne` creates when absent | Wrong Mongo default | Test absent branch |
| Assuming DynamoDB `UpdateItem` is update-only | Can create items | `attribute_exists` condition |
| Assuming DynamoDB `PutItem` is insert-only | Replaces items | `attribute_not_exists` |
| Expecting Cassandra `INSERT` to throw duplicate like SQL | Upsert semantics | LWT if create-only needed |
| Expecting Redis `SET` to merge JSON | Full overwrite | Hash / JSONPath / update protocol |
| Assuming search index success equals immediate visibility | Refresh lag | Visibility deadline tests |
| Interpreting `modifiedCount=0` as missing | No-op still matches | Inspect `matchedCount` and state |
| Interpreting `matchedCount=0` as non-existent | Tenant/version predicate may fail | Opaque classification |
| Retrying `$inc` on timeout | Double increment | Operation ID / dedup |
| Retrying upsert with a new random ID | Duplicate records | Stable identity |
| Using read-then-write as CAS | Race condition | Atomic conditional write |
| Testing only sequentially | Misses concurrency bugs | Concurrent race tests |
| Taking `tenantId` from request body | Cross-tenant risk | Trusted security context |
| Passing raw JSON fields into `$set` | Mass assignment | Allowlisted DTO |
| Using test doubles as DB oracle | Hides engine behavior | Real integration tests |
| Fixed sleep for eventual consistency | Flaky / misleading | Bounded polling deadline |
| Confusing set `DELETE` with `DeleteItem` | Wrong scope deleted | Test exact operation |
| Treating `BatchWrite` as a transaction | Partial success | Per-item reconciliation |
| Asserting count without content | Dropped fields escape | Canonical state assertions |
| API succeeds while cache/search stays stale | Cross-store drift | CDC/visibility tests |
| Testing on production | Risks data loss | Isolated test resources |
| Ignoring tombstones and TTL | Resurrected data | Delete/expiry tests |
| Upsert without validating required fields | Creates invalid records | Validate create branch |
| Rolling back code without reconciling writes | Unknown outcomes | Versioned migration protocol |

## 68. Pre-Merge Checklist for CRUD Changes

- [ ] API contract explicitly defines create/replace/patch/upsert/delete.
- [ ] Every operation covers both key-absent and key-existing cases.
- [ ] Create-only blocks overwrites via an atomic constraint.
- [ ] Replace explicitly specifies dropped fields and server-managed fields.
- [ ] Partial update preserves unrelated fields.
- [ ] Nested paths and arrays are tested with siblings and duplicates.
- [ ] Missing, explicit `null`, and remove have explicit semantics.
- [ ] JSON Patch / Merge Patch media types are tested if used.
- [ ] Upsert tests both create and update branches.
- [ ] `createdAt`, `updatedAt`, version, and defaults behave properly per branch.
- [ ] Unique business keys and tenant-scoped keys enforce constraints.
- [ ] Every write enforces verified tenant and ownership scope.
- [ ] Mass assignment of sensitive fields is blocked.
- [ ] State transitions and business invariants are enforced.
- [ ] CAS/`ETag` preconditions execute inside the atomic write.
- [ ] Race tests cover lost updates and duplicate creates.
- [ ] Post-commit timeouts and stable retry intents are handled.
- [ ] Retries are bounded by error class, never infinite.
- [ ] Tests distinguish no-op updates from missing records.
- [ ] Bulk partial successes and `UnprocessedItems` are handled.
- [ ] Deletes, soft deletes, TTLs, and tombstones are tested.
- [ ] Source read consistency and eventual projection contracts are clear.
- [ ] Cache, search, and outbox handle replace vs. patch properly.
- [ ] Tests run against real backends or verified compatible environments.
- [ ] Fixtures cover legacy schemas, nulls, missing fields, and nested arrays.
- [ ] Metrics and audits distinguish inserted, updated, replaced, and upserted.
- [ ] Raw credentials and sensitive payloads are excluded from logs.
- [ ] Cleanup touches only isolated test namespaces.
- [ ] Driver-to-HTTP/gRPC error mapping is intentional.
- [ ] Runbook and rollback path exist when CRUD semantics change.

## 69. Runbook: Update Drops Unrelated Fields

1. Identify the API method, DTO, and driver command.
2. Compare before/after documents on an audited record with proper authorization.
3. Check whether `replaceOne` was called instead of `updateOne`.
4. Check `$set` on a whole nested object vs. dotted paths.
5. Check whether serializers drop null fields or legacy schema attributes.
6. Scope affected records and written versions.
7. Pause the destructive write path per runbook if needed.
8. Fix the code and add sibling-field preservation tests.
9. Restore missing fields from authoritative sources, backups, or event logs per protocol.
10. Run canary validation and reconciliation without overwriting newer versions.
11. Assess external side effects and audit trails.
12. Record regression tests, rollout notes, and preventive controls.

## 70. Runbook: Upsert Creates Unwanted Records

1. Locate the driver call and `upsert=true` or condition options.
2. Verify key/tenant/version filters and uniqueness rules.
3. Check whether the missing branch populates all required fields.
4. Distinguish intended create-or-update APIs from update-only APIs.
5. Check whether clients supplied unverified IDs or tenant fields from payloads.
6. Inspect concurrent upserts or post-timeout retries.
7. Quarantine orphan/partial records while preserving evidence.
8. Fix the condition or disable upsert on update-only endpoints.
9. Repair malformed records via controlled migration/reconciliation.
10. Add absent, existing, tenant, and race tests.
11. Verify search, cache, and projections do not retain bad records.
12. Deploy canary and monitor `upsert_insert_branch_rate`.

## 71. Runbook: Duplicate Side Effects After Retry

1. Gather operation ID, idempotency key, and timeline.
2. Verify evidence of whether the timeout occurred before or after commit.
3. Read authoritative resources/ledgers instead of guessing from client errors.
4. Check idempotency key scoping (`tenant + operation + payload`).
5. Check whether retries generated new IDs.
6. Inspect `$inc`, appends, and payment/reservation side effects.
7. Inspect events, outbox, consumer deduplication, and versioning.
8. Bound retry storms and attempt limits if necessary.
9. Repair or compensate per domain owner policy.
10. Add fault-injection tests dropping ACKs after commit.
11. Reconcile business invariants and audit trails.
12. Never claim exactly-once semantics without protocol proof.

## 72. Runbook: Lost Updates from Concurrent Writers

1. Collect two or more conflicting request IDs, versions, and timestamps.
2. Distinguish full replacement from partial field updates.
3. Check whether write filters include `expectedVersion`, owner, and status.
4. Check for races in separated read-check-write flows.
5. Check SDK retry and optimistic-locking behavior.
6. Identify the authoritative record and acknowledged writes.
7. Fix with atomic conditional writes/CAS or an appropriate coordination protocol.
8. For overlapping field edits, define conflict/merge policy.
9. Run concurrency tests with barriers and fault injection.
10. Verify audits, CDC, caches, and search projections did not regress versions.
11. Roll out canary and monitor CAS conflict rates.

## 73. Practice Exercises

### Exercise 1 — Insert-Only

Key `K` already holds `name="A"`. A client sends a create for `K` with `name="B"`.

**Question:** What is the correct postcondition for insert-only?

**Hint:** Conflict; record remains `"A"`.

### Exercise 2 — Replace

A record has `name`, `price`, `tags`. The replacement payload contains only `name`.

**Question:** What happens to the remaining fields under full replacement?

**Hint:** They are removed; test against the full replacement contract.

### Exercise 3 — Partial Update

A record has nested `attributes.color` and `attributes.material`. `PATCH` modifies only `color`.

**Question:** What must be asserted?

**Hint:** `material` remains unchanged; use dotted/nested patch properly.

### Exercise 4 — Upsert Absent

An upsert only runs `$set name`, while the schema requires `currency` and `priceMinor`.

**Question:** What is the risk?

**Hint:** The insert branch creates a record missing required fields.

### Exercise 5 — Upsert Existing

A record already has `createdAt`; an update upsert includes `$setOnInsert(createdAt, new)`.

**Question:** Does `createdAt` change?

**Hint:** No on the update branch, per `$setOnInsert` semantics.

### Exercise 6 — `matchedCount` vs. `modifiedCount`

`matched=1`, `modified=0`.

**Question:** Does this mean the record was missing?

**Hint:** No; the write may have set the exact same value.

### Exercise 7 — Missing Update-Only

`PATCH /products/P999` is called when `P999` does not exist.

**Question:** Should the system create a new record?

**Hint:** Only if the API contract allows it; update-only endpoints usually reject with not found.

### Exercise 8 — Null vs. Missing

One `PATCH` omits `email`; another sends `"email":null`.

**Question:** Must they behave identically?

**Hint:** No; check the patch format and API contract.

### Exercise 9 — JSON Merge Patch

A request with `application/merge-patch+json` sends `{"email":null}`.

**Question:** What is the standard meaning?

**Hint:** Remove the field per RFC 7396.

### Exercise 10 — JSON Patch

A patch contains `test /version=3` followed by `replace /name`. The server evaluates `test` in memory and writes to the DB unconditionally.

**Question:** Does this prevent races reliably?

**Hint:** No; enforce an atomic precondition/CAS at commit time.

### Exercise 11 — Array Append

A client sends `$push "sale"` twice due to a retry.

**Question:** What happens?

**Hint:** Duplicate entries may be appended; use operation ID deduplication or set semantics.

### Exercise 12 — Counter

`stock += 1` times out after commit and retries.

**Question:** What is the risk?

**Hint:** Double increment; avoid blind retries.

### Exercise 13 — MongoDB `_id`

`replaceOne` tries to change `_id` to a new key.

**Question:** What should you watch out for?

**Hint:** `_id` is immutable; never use replace to change document identity.

### Exercise 14 — MongoDB Upsert

`updateOne` runs with `upsert=false` and a non-matching filter.

**Question:** Is a new record created?

**Hint:** No under standard defaults.

### Exercise 15 — MongoDB Nested `$set`

`$set: {"attributes":{"color":"black"}}`.

**Question:** Is `material` preserved?

**Hint:** No, because the entire nested object is replaced.

### Exercise 16 — DynamoDB `PutItem`

An existing item has 8 attributes; `PutItem` writes the same key with 3 attributes.

**Question:** What is the typical result?

**Hint:** Replaces the item, dropping the other 5 attributes.

### Exercise 17 — DynamoDB `UpdateItem`

`UpdateItem` targets a non-existent key with no condition expression.

**Question:** Can it create an item?

**Hint:** Yes; add `attribute_exists` for update-only behavior.

### Exercise 18 — DynamoDB `BatchWrite`

A batch sends 25 puts and returns `UnprocessedItems`.

**Question:** Is the batch complete?

**Hint:** No; retry unprocessed items with backoff per contract.

### Exercise 19 — Cassandra `INSERT`

CQL `INSERT` writes to a row with an existing primary key.

**Question:** Does it necessarily throw a duplicate error?

**Hint:** No; CQL usually upserts columns.

### Exercise 20 — Cassandra LWT

Two clients execute `INSERT ... IF NOT EXISTS` concurrently.

**Question:** How should you test this?

**Hint:** One returns `[applied]=true` when initially absent, and no duplicates are created per contract.

### Exercise 21 — Redis `SET` and TTL

A key has a 30s TTL; `SET` writes a new value without specifying TTL preservation.

**Question:** What must be checked?

**Hint:** The TTL may be cleared/reset; inspect with `PTTL`.

### Exercise 22 — Redis `HSET`

A Hash contains `name` and `price`; `HSET` updates only `name`.

**Question:** Is `price` deleted?

**Hint:** No, per hash-field update semantics.

### Exercise 23 — Search Index

The index API returns success, yet `_search` does not return the document immediately.

**Question:** Does that mean the write was lost?

**Hint:** Not necessarily; account for refresh and visibility semantics.

### Exercise 24 — Cross-Tenant Update

Both `T-A` and `T-B` have `productId` `P100`. The API updates with filter `productId=P100` only.

**Question:** What is the risk?

**Hint:** Modifying the wrong tenant's record; tenant predicates must come from the security context.

### Exercise 25 — Lost Update

A and B both read v3; A updates `price`, while B performs a full replace from v3.

**Question:** What can be lost?

**Hint:** A's updated price; use CAS or a merge protocol.

### Exercise 26 — Soft Delete

A product is soft-deleted, yet its unique SKU remains occupied.

**Question:** What decision is needed?

**Hint:** Business uniqueness rules across active vs. deleted records and matching indexes/constraints.

### Exercise 27 — Bulk Partial Failure

A batch of 100 updates fails at item 40.

**Question:** Are zero records guaranteed to have changed?

**Hint:** No; check ordered/unordered mode and inspect actual state.

### Exercise 28 — Consistency

A write succeeds on primary, while an immediate secondary read sees stale data.

**Question:** Should you conclude data was lost?

**Hint:** No; check read/write concerns and replica lag contracts.

### Exercise 29 — Test Doubles

A mock returns `modifiedCount=1`, yet the real query uses the wrong nested path.

**Question:** Which test type catches this?

**Hint:** Integration tests against a real backend with before/after state assertions.

### Exercise 30 — Designing an End-to-End Test Suite

A Java order-management service uses MongoDB as source of truth, Redis cache, DynamoDB idempotency ledger, Kafka outbox, and an OpenSearch read model. The API exposes:

```text
POST /orders               (create-only)
PUT /orders/{id}           (full representation)
PATCH /orders/{id}         (partial update)
POST /orders/{id}/reserve  (conditional stock reservation)
DELETE /orders/{id}        (soft delete)
```

**Requirements:**

1. Define contracts for each operation when records exist vs. are absent.
2. Design a matrix for missing/null/remove and nested fields.
3. Choose the right MongoDB operations, avoiding accidental upserts.
4. Define required fields and defaults for the create branch.
5. Design conditional updates to prevent lost updates.
6. Choose a tenant-scoped idempotency ledger key.
7. Test post-commit timeouts and duplicate retries.
8. Test races between two clients creating/reserving/patching concurrently.
9. Reconcile Redis TTL/invalidation and OpenSearch refresh/convergence.
10. Verify Kafka events with zero duplicate side effects.
11. Test tenant isolation and owner/status permissions.
12. Define release gates across correctness, latency, error rates, and rollback.

**Hint:** Verify *state transitions*, not just status codes; combine integration tests, forced concurrency, idempotency ledgers, conditional writes, and authoritative readbacks.

## 74. References

When applying these patterns, consult documentation for your **exact product, version, SDK, and deployment mode**:

- MongoDB CRUD Operations: https://www.mongodb.com/docs/manual/crud/
- MongoDB Update Documents: https://www.mongodb.com/docs/manual/tutorial/update-documents/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- MongoDB Write Concern: https://www.mongodb.com/docs/manual/reference/write-concern/
- DynamoDB PutItem: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_PutItem.html
- DynamoDB UpdateItem: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_UpdateItem.html
- DynamoDB Condition Expressions: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html
- DynamoDB BatchWriteItem: https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html
- Cassandra CQL: https://cassandra.apache.org/doc/latest/
- Redis `SET`: https://redis.io/docs/latest/commands/set/
- Redis `HSET`: https://redis.io/docs/latest/commands/hset/
- Elasticsearch Document APIs: https://www.elastic.co/docs/reference/elasticsearch/rest-apis/document-apis
- OpenSearch Document APIs: https://docs.opensearch.org/latest/api-reference/document-apis/
- Couchbase Java SDK KV operations: https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html
- Firebase Firestore add/set/update data: https://firebase.google.com/docs/firestore/manage-data/add-data
- JSON Merge Patch (RFC 7396): https://www.rfc-editor.org/rfc/rfc7396
- JSON Patch (RFC 6902): https://www.rfc-editor.org/rfc/rfc6902
- OWASP API Security: https://owasp.org/API-Security/

Links are starting points; API defaults, error types, consistency guarantees, and feature availability vary in real deployments.

## 75. Conclusion

**CRUD testing is meaningful only when it verifies exactly what an operation did to the data—not merely that the driver returned success.** Insert-only must preserve existing records on key collisions; replace must enforce a clear contract on dropped fields; partial updates must leave unrelated fields intact; upserts must be verified on both create and update branches; and delete/TTL must adhere to engine semantics and data policies.

Across NoSQL engines, similar operation names carry different meanings: **MongoDB `insertOne`, `replaceOne`, `updateOne`, and upsert; DynamoDB `PutItem` vs. conditional `UpdateItem`; Cassandra CQL upsert-style `INSERT`/`UPDATE`; Redis `SET` vs. `HSET`; and Search `index`/`create`/`update` with refresh lag**. Tests must scrutinize `null`/missing/remove handling, nested objects, arrays, required defaults, tenant scopes, version/CAS guards, and relationships between sources and read models.

Finally, **concurrency, retries, and unknown-outcome timeouts are where critical bugs surface**. Counter increments and array appends cannot be retried blindly; non-atomic check-before-write does not stop lost updates; and API success does not prove Search or caches have converged. A trustworthy test suite combines **before/after matrices, negative scenarios, real-backend integration tests, conditional/version guards, duplicate-request and fault injection, audits, and final-state reconciliation**. With those in place, every CRUD change ships with proof of correctness rather than faith in a method name.
