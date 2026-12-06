# Upsert, Identifier Generation, and Duplicate Key Handling

When a Java application writes a MongoDB record, three questions must be answered before calling the driver: **if the document does not exist, should it be created or fail?**, **who assigns `_id`?**, and **if two requests try to create the same identifier concurrently, how are conflicts handled?** A vague `save` method makes it dangerously easy to overwrite old records, mint fresh IDs for the same business action, or misinterpret a duplicate key error as "the database is broken."

This lesson belongs to the **MongoDB Foundations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Its focus is MongoDB upsert, identity generation, and unique indexes implemented with the **MongoDB Java Sync Driver**, while situating these operations within broader NoSQL access (Redis key–value, Cassandra wide-column, Neo4j graph), distributed consistency, transactions, scaling, and error handling. Never assume SQL `INSERT` or `MERGE` semantics match MongoDB `upsert`.

## 1. Distinguishing Insert, Update, Replace, and Upsert

Suppose the `users` collection contains a document:

```javascript
{
  _id: "u42",
  tenantId: "t1",
  displayName: "Lan",
  emailNormalized: "lan@example.test",
  preferences: { theme: "dark" },
  version: 4
}
```

Each operation carries a distinct contract:

| MongoDB Operation | No Matching Document | Matching Document Exists | Key Points |
|---|---|---|---|
| `insertOne(document)` | Creates the document | Does not update; fails with duplicate key | Fits **create-only** |
| `updateOne(filter, {$set: ...})` | Modifies nothing when upsert is off | Updates only the specified fields | Fits **partial update** |
| `replaceOne(filter, replacement)` | Modifies nothing when upsert is off | Replaces most of the document; unmentioned fields vanish | Fits **full replace** |
| `updateOne(..., upsert=true)` | Creates document from eligible filter/operators | Partially updates matching document | **Update-style upsert** |
| `replaceOne(..., upsert=true)` | Creates replacement if absent | Replaces entire document with replacement | **Replace-style upsert** |
| `findOneAndUpdate(..., upsert=true)` | Creates if absent | Updates and can return document before/after | Use when needing the document in the same call |

**Upsert** stands for *update or insert*: match a document by filter—if found, update/replace it; if absent, insert it. It is **not** a generic synonym for every write, and it **does not** mean "create or do nothing."

Examples:

```javascript
// Try creating u42 again: duplicate _id error, leaves existing profile intact.
db.users.insertOne({ _id: "u42", displayName: "Another Lan" });

// Update city only; does nothing if u42 does not exist.
db.users.updateOne(
  { _id: "u42" },
  { $set: { city: "Huế" } }
);

// Upsert by _id: update city or create document if u50 is absent.
db.users.updateOne(
  { _id: "u50" },
  { $set: { city: "Huế" } },
  { upsert: true }
);
```

When designing an API, explicitly state whether the endpoint is **create-only**, **update-existing**, **replace-existing**, or **upsert**. Never enable `upsert: true` merely to avoid checking `matchedCount = 0`: a missing record during an update may be an error that needs reporting, not a reason to silently fabricate a record.

## 2. `_id` Is a Unique and Immutable Identifier

MongoDB requires every document to carry an `_id` field and maintains a default **unique index on `_id`** per collection. `_id` values may use many supported BSON types; `ObjectId` is popular, though **not mandatory**. Within one collection, no two documents can share the same `_id` value under BSON equality rules.

Three naming examples:

```javascript
{ _id: ObjectId("6567f889a12bcd34ef567890"), type: "USER" }
{ _id: "user:u42", type: "USER" }
{ _id: "t1:course17:u42", type: "ENROLLMENT" }
```

Within a single collection, avoid mixing `_id` types arbitrarily when APIs or filters expect one consistent type: the string `"6567..."` does not equal `ObjectId("6567...")` even though they look similar.

### 2.1. When `_id` Is Omitted on Insert, Who Generates It?

With the MongoDB Java Driver and `Document`, when `insertOne` receives a document lacking `_id`, the driver typically generates an `ObjectId` client-side and populates `_id` before sending. Other write paths or custom codecs/serializers may behave differently; never build logic assuming "the server always generates IDs in every case" without verifying your driver and mapping behavior.

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

// users is a MongoCollection<Document> from MongoDB Java Sync Driver.
Document newUser = new Document("displayName", "Lan")
    .append("tenantId", "t1");

users.insertOne(newUser);

ObjectId assigned = newUser.getObjectId("_id");
String idForApi = assigned.toHexString();
```

Notes:
- A creation call **must not mint a different ID on retry**. If an insert times out, the server may have stored the document under the first generated ID.
- If the client/driver assigned `_id`, retain it alongside the `operationId` context for reconciliation.
- Custom POJOs or codecs may need explicit `_id` generation strategies; do not assume every Java class auto-populates `_id` like `Document`.

### 2.2. Proactively Generating `ObjectId` Before Writing

```java
ObjectId id = new ObjectId(); // Generated once in app for this operation.
Document user = new Document("_id", id)
    .append("tenantId", "t1")
    .append("displayName", "Lan");

users.insertOne(user);

// Reuse the exact same id when reconciling after a timeout.
Document saved = users.find(
    com.mongodb.client.model.Filters.eq("_id", id)
).first();
```

Pre-generating lets you retain a deterministic identifier across retries and reconciliation logs (without logging sensitive PII). `ObjectId` encodes a timestamp and random/counter bytes to minimize collisions; **never** treat it as proof of global write/commit order, a monotonic sequence across nodes, or an access-control secret.

### 2.3. Choosing ObjectId, UUID, or a Business Key

| Option | Suitable When | Risks to Manage |
|---|---|---|
| `ObjectId` | Technical document ID, ergonomic in MongoDB | API/JSON needs consistent type conversion; ID does not replace business uniqueness |
| Application-generated UUID | Cross-system identifier needed prior to DB write | Maintain consistent BSON/string encoding; never regenerate UUID on retry |
| Meaningful composite key | Entity has a true 1–1 binding to a key like `tenantId+userId+lessonId` | Normalization, length, mutability, and avoiding leaking sensitive data in IDs |
| Email or phone as `_id` | Rarely suitable if mutable or personal data | Email changes clash with immutable `_id`; privacy leaks and normalization collisions |

**Design recommendation:** use an immutable `_id` for technical record identity and separate unique indexes for business keys that must be unique, such as `(tenantId, emailNormalized)`. To guarantee consistent outcomes across retried requests, pair writes with a **stable ID or operation ID** instead of regenerating random ObjectIds on every attempt.

## 3. `insertOne`: Create-Only and Handling Existing Records

For account registration, a create-only write might look like:

```javascript
db.users.insertOne({
  _id: "u50",
  tenantId: "t1",
  displayName: "Hà",
  emailNormalized: "ha@example.test",
  version: NumberLong(1)
});
```

If `_id: "u50"` already exists, MongoDB does not convert this into an update. The server throws a duplicate key error (code `11000`), leaving the existing document untouched.

**Never rely** on this pattern to prevent concurrent races:

```java
// Wrong as the sole uniqueness mechanism:
if (users.find(Filters.eq("_id", "u50")).first() == null) {
    users.insertOne(new Document("_id", "u50"));
}
```

Two concurrent requests can both observe null and then both attempt to insert. Unique indexes enforce uniqueness under concurrency. If you need "create if absent" without modifying an existing document, an **upsert using only `$setOnInsert`** with proper filters and indexes is an option—though you still need to handle return results, races, and potential duplicate keys.

### 3.1. When Duplicate Key Strikes: Conflict or Successful Retry?

Two distinct situations look identical at the exception level:

1. **Another record claimed the key:** a second user registered an email already owned by someone else; return a business conflict.
2. **The previous attempt of this same request already succeeded:** Java timed out after insert and the client retried with the same `_id`; the second attempt receives duplicate key even though the original intent succeeded.

You cannot tell which happened from error code `11000` alone. Re-read by identifier/business key and compare `operationId` and payload using a sufficiently fresh read path. Storing an `operationId` alongside the record during insert allows clean post-timeout reconciliation.

## 4. `updateOne(... upsert=true)`: Create If Absent, Update If Present

Suppose a learner's progress record has deterministic key `_id = "t1:u42:lesson17"`. We want to update `lastOpenedAt`, while setting `createdAt` only on initial creation.

```javascript
db.progress.updateOne(
  { _id: "t1:u42:lesson17" },
  {
    $set: { lastOpenedAt: ISODate("2026-11-29T10:00:00Z") },
    $setOnInsert: {
      tenantId: "t1",
      userId: "u42",
      lessonId: "lesson17",
      state: "IN_PROGRESS",
      version: NumberLong(1),
      createdAt: ISODate("2026-11-29T10:00:00Z")
    }
  },
  { upsert: true }
);
```

**If the document already exists:** only `$set` runs to update `lastOpenedAt`; `$setOnInsert` is skipped, preserving `createdAt`, `state`, and `version`.

**If it does not exist:** MongoDB constructs a document containing `_id` from the equality predicate and fields from supported update operators. `$setOnInsert` populates insert-only fields. When filters use complex operators, never assume every predicate materializes as a field in the new document; design IDs, filters, and initialized fields explicitly.

**Beware update-path conflicts:** never specify both `$set` and `$setOnInsert` on the same field in one command (such as `$set: {state: "IN_PROGRESS"}` with `$setOnInsert: {state: "NEW"}`), as conflicting paths trigger an update error.

### 4.1. Java Sync Driver: Distinguishing Insert vs. Update

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import java.util.Date;

MongoCollection<Document> progress =
    database.getCollection("progress");

String id = "t1:u42:lesson17";
Date now = new Date();

UpdateResult result = progress.updateOne(
    Filters.eq("_id", id),
    Updates.combine(
        Updates.set("lastOpenedAt", now),
        Updates.setOnInsert("tenantId", "t1"),
        Updates.setOnInsert("userId", "u42"),
        Updates.setOnInsert("lessonId", "lesson17"),
        Updates.setOnInsert("state", "IN_PROGRESS"),
        Updates.setOnInsert("version", 1L),
        Updates.setOnInsert("createdAt", now)
    ),
    new UpdateOptions().upsert(true)
);

if (result.getUpsertedId() != null) {
    // INSERT branch executed in an acknowledged call.
    String insertedId = result.getUpsertedId().asString().getValue();
} else if (result.getMatchedCount() == 1) {
    // Document already existed and was targeted for update.
    // Modified count may be 0 if values were unchanged.
}
```

This example uses a String `_id`, so `getUpsertedId().asString()` works. With ObjectIds, the returned BSON ID has a different BSON type; do not blindly call `asString()` across all collections.

### 4.2. Interpreting `UpdateResult` Correctly

| Value | Meaning |
|---|---|
| `getMatchedCount() == 1` | An existing document matched the filter; does not prove values changed |
| `getModifiedCount() == 0` | Either matched without changing values, or matched nothing when upsert is false |
| `getUpsertedId() != null` | Upsert insert branch created a document and returned its ID |
| `getMatchedCount() == 0` with `upsert=false` | No document matched in an acknowledged result |
| Exception/timeout during write | No valid `UpdateResult`; **cannot assume** server did not write |

Never write `modifiedCount == 0 -> throw NotFoundException`. Calling `$set` with the existing value yields `matchedCount=1` and `modifiedCount=0`. If an endpoint returns `201 Created` on insert and `200 OK` on update, branch on **upserted ID**, not modified count.

### 4.3. `$setOnInsert` Does Not Alone Guarantee Creating Only One Logical Entity

An upsert executes atomically per operation, yet **two concurrent requests both missing a document** can both try to insert. Without a **unique index** covering the business key, the database can end up with multiple documents sharing the same email or logical key under distinct `_id` values.

With a deterministic `_id`, the `_id` index prevents duplicate IDs; a racing request may get a duplicate key error or resolve under MongoDB's upsert semantics. Never build applications assuming "upserts under any race condition automatically convert cleanly to updates." Always handle conflicts and re-read final state.

## 5. `replaceOne(... upsert=true)` Is Not `updateOne`

`replaceOne` replaces the document with a full replacement body (not `$set` operators). If an existing document holds `preferences` and the replacement omits it, **the old field vanishes**.

```javascript
// Existing document:
// { _id: "u42", displayName: "Lan", city: "Hà Nội",
//   preferences: { theme: "dark" }, version: 4 }

db.users.replaceOne(
  { _id: "u42" },
  { _id: "u42", displayName: "Lan", city: "Huế", version: 5 },
  { upsert: true }
);

// If u42 existed, preferences is dropped by replacement.
// If u42 did not exist, creates new document per supported replacement/filter rules.
```

Never change an existing document's `_id`: `_id` is immutable. If a replacement omits `_id`, MongoDB preserves the existing `_id` on replacement; still, for clear code contracts, pass the intended ID explicitly and never let clients alter keys.

**When is replace-style upsert useful?** When a single owner owns the entire representation and intentionally syncs full snapshots, such as generated configuration records. For HTTP PATCH or partial-edit DTOs, `updateOne + $set` is far safer. When performing version-guarded replacements, **never enable upsert** to "recover" from a version mismatch—a stale version would be treated as "missing" and attempt an insert!

## 6. `findOneAndUpdate`: Returning the Document Immediately on Upsert

When an API must return the created or updated document in one round trip, use `findOneAndUpdate` with `ReturnDocument.AFTER`.

```javascript
db.progress.findOneAndUpdate(
  { _id: "t1:u55:lesson17" },
  {
    $set: { lastOpenedAt: ISODate("2026-11-29T10:00:00Z") },
    $setOnInsert: { state: "IN_PROGRESS", version: 1 }
  },
  { upsert: true, returnDocument: "after" }
);
```

Equivalent in the MongoDB Java Sync Driver:

```java
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

Document current = progress.findOneAndUpdate(
    Filters.eq("_id", "t1:u55:lesson17"),
    Updates.combine(
        Updates.set("lastOpenedAt", new Date()),
        Updates.setOnInsert("state", "IN_PROGRESS"),
        Updates.setOnInsert("version", 1L)
    ),
    new FindOneAndUpdateOptions()
        .upsert(true)
        .returnDocument(ReturnDocument.AFTER)
);
```

`ReturnDocument.AFTER` returns the post-update document. It **does not** return an `UpdateResult` with `getUpsertedId` to tell create apart from update; if the API requires knowing "newly created vs. already existed," choose a different primitive or store distinguishing metadata.

Do not overuse `findOneAndUpdate` everywhere, as returning the full document adds transfer/read overhead and deployment behavior considerations. If you only need to verify a match, `updateOne` suffices.

## 7. Unique Indexes: Guardrails Against Duplicate Business Keys

Unique `_id` only guarantees **no two documents share `_id`**. In a multi-tenant app, "an email can belong to at most one active account per tenant" is a separate constraint.

### 7.1. Compound Index on Tenant and Normalized Email

```javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    name: "unique_email_per_tenant",
    unique: true
  }
);
```

If two documents have the same `tenantId = "t1"` and `emailNormalized = "lan@example.test"`, the unique index blocks concurrent existence of matching pairs under index comparison rules. Another tenant can still register that email if business rules allow.

**Normalization is more than calling `toLowerCase()`.** Standardize whitespace trimming, Unicode/case folding, domain rules, and email canonicalization; do not blindly strip dots or `+...` subaddresses across all providers. Compute and validate `emailNormalized` uniformly across creates, updates, and imports.

### 7.2. Missing Fields and `null` in Unique Indexes

A unique index **does not mean** every document must contain a non-null value in the indexed field. For a single-field unique index, MongoDB indexes missing or `null` values under null entries and generally permits at most one document with that `null` entry in an unsharded collection. For compound unique indexes, uniqueness applies to the **tuple** of indexed values, including missing/null representations; exact behavior differs from single-field indexes.

Therefore, if documents may omit email, never add a blanket unique index without evaluating how missing/null emails behave. Use a **partial index** to scope uniqueness to qualifying documents, or enforce schema validation when email is mandatory.

### 7.3. Partial Unique Index for Active Accounts

```javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    name: "unique_active_email_per_tenant",
    unique: true,
    partialFilterExpression: { active: true }
  }
);
```

This fits cases where a business allows emails from soft-deleted accounts to be reused by new active accounts. Only documents with `active: true` fall under the constraint. Still:

- Restoring a soft-deleted user can fail if another active account has since claimed that email.
- Documents without `active: true` sit outside the constraint; schemas and writers must enforce default status values.
- Do not simultaneously maintain an unfiltered unique index on the same key if deleted emails are meant to be reusable.
- Queries aiming to use a partial index must include predicates matching the index's filter expression.

### 7.4. Collation, Case Sensitivity, and Uniqueness

MongoDB supports **collation** to customize string comparison rules, including case-insensitive comparisons at supported strengths:

```javascript
db.users.createIndex(
  { tenantId: 1, email: 1 },
  {
    unique: true,
    collation: { locale: "en", strength: 2 }
  }
);
```

An index with collation differs from the default binary index. Queries must specify the matching collation to utilize that index comparison behavior; do not assume all accent/Unicode variants match equally without understanding locale and strength rules.

You can either **store `emailNormalized`** with straightforward binary indexing so business normalization stays in application code, or adopt collation with thorough test cases. Avoid mixing both inconsistently, which causes Java validation and database rules to disagree.

### 7.5. An Index Takes Effect Only After Successful Creation

If a collection already holds duplicate keys, creating a unique index fails. Safe migration order: audit existing records, define deduplication policy, clean data authoritatively, then create the unique index and verify its state before enabling new write paths.

Never claim uniqueness is enforced merely because startup code calls `createIndex`, especially if errors are swallowed or a migration hasn't completed. Manage index creation and verification independently.

## 8. Race Condition: Two Requests Upserting the Same Key

Consider two instances receiving registrations for `tenantId = "t1"` and `emailNormalized = "lan@example.test"` when neither sees an existing account yet.

```mermaid
sequenceDiagram
    participant A as Java API A
    participant M as MongoDB
    participant B as Java API B
    A->>M: Upsert filter tenantId+emailNormalized
    B->>M: Upsert same filter
    Note over M: Both requests may start while no document exists
    M-->>A: Insert succeeds (one possible outcome)
    M-->>B: Duplicate key or valid upsert update path
    Note over A,B: Unique index and actual-outcome race handling required
```

**Why is upsert alone insufficient?** Without a matching unique index on the filter key, two concurrent requests can insert two separate documents with different `_id` values. With a unique index, uniqueness is preserved, yet **the losing race does not always turn seamlessly into an update**: filter expressions, update types, single vs. multi writes, and MongoDB's duplicate-key upsert retry rules affect the outcome.

Under strict conditions (single-document upsert, equality-only filter matching a unique index, update not altering those key fields), MongoDB can handle certain races internally. **Never rely on that optimization as a universal guarantee of success.** Handle duplicate keys explicitly in the adapter and test against real MongoDB.

### 8.1. Upsert Filters Should Target Stable Keys

Suppose we have a normalized business identity key:

```javascript
db.users.updateOne(
  { tenantId: "t1", emailNormalized: "lan@example.test" },
  {
    $set: { displayName: "Lan" },
    $setOnInsert: { createdAt: ISODate("2026-11-29T10:00:00Z") }
  },
  { upsert: true }
);
```

If email is a registration key that **must not overwrite an existing profile**, this code is **wrong** because the match branch still overwrites the existing user's `displayName`. For pure create-if-absent, consider:

```javascript
db.users.updateOne(
  { tenantId: "t1", emailNormalized: "lan@example.test" },
  {
    $setOnInsert: {
      displayName: "Lan",
      createdAt: ISODate("2026-11-29T10:00:00Z"),
      active: true
    }
  },
  { upsert: true }
);
```

This initializes fields only when absent without altering existing profiles; even so, if registration must distinguish whose request owns the account, you still must **return `ALREADY_EXISTS`** or reconcile retries by `operationId` rather than letting the second caller "succeed."

**Soft-delete interaction:** If a unique index covers only `active: true` while the upsert filter checks only `tenantId + emailNormalized`, the command can **match an `active: false` account** instead of creating a new active user. To support email reuse cleanly, define which records can match (e.g., adding `active: true` where appropriate), align the unique constraint, and handle inactive accounts explicitly. Never add mutable status predicates to upserts casually: a filter mismatch flips into an insert attempt, so always test both races and restores.

### 8.2. Avoid Filtering on Mutable State in Upserts

Unsafe example for versioned updates:

```javascript
// Existing document _id=u42 currently has version 8:
db.users.updateOne(
  { _id: "u42", version: 7 },
  { $set: { city: "Huế" }, $inc: { version: 1 } },
  { upsert: true }
);
```

When `version=7` does not match, MongoDB sees **no matching document**; because upsert is enabled, it tries to insert a new document with `_id="u42"` and hits a duplicate key error on `_id`. That is **not** how optimistic concurrency works. Keep `upsert=false` and treat `matchedCount=0` as missing or version conflict.

## 9. Java: Classifying Duplicate Keys Without Swallowing Other Exceptions

The MongoDB Java Sync Driver commonly throws `MongoWriteException` on single-write errors, including duplicate keys. You can classify it via `ErrorCategory.DUPLICATE_KEY` (typically server code `11000`), though the same logical error can surface under other exceptions during bulk writes or index builds.

```java
import com.mongodb.ErrorCategory;
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

enum RegisterResult { CREATED, ALREADY_EXISTS }

RegisterResult createUser(
        MongoCollection<Document> users,
        String userId,
        String tenantId,
        String emailNormalized,
        String operationId) {

    Document user = new Document("_id", userId)
        .append("tenantId", tenantId)
        .append("emailNormalized", emailNormalized)
        .append("active", true)
        .append("operationId", operationId)
        .append("version", 1L);

    try {
        users.insertOne(user);
        return RegisterResult.CREATED;
    } catch (MongoWriteException e) {
        if (e.getError().getCategory() == ErrorCategory.DUPLICATE_KEY) {
            // Caught _id or unique index collision.
            // Re-read to distinguish a same-operation retry from another account.
            return RegisterResult.ALREADY_EXISTS;
        }
        throw e; // Network, validation, permissions... not ALREADY_EXISTS.
    }
}
```

**This code illustrates basic error classification only**—it is not enough to equate every duplicate key with one fixed business outcome. For strict API idempotency, the duplicate branch must **re-read by ID or business key**, compare `operationId` and payload hash on a sufficiently fresh read path, replay the previous result if it matches, or return conflict if it differs. When catching across layers, preserve exception causes and never leak raw index/key values from `getMessage()` to API clients.

### 9.1. Errors That Must Be Distinguished

| Scenario | Typical Signal | Appropriate Handling |
|---|---|---|
| Duplicate `_id` | Duplicate key on `_id` index | Re-read by ID; verify operation/payload before concluding |
| Duplicate email within tenant | Duplicate key on `(tenantId, emailNormalized)` | Return conflict if owned by another user/request; leave existing user untouched |
| Creating unique index on dirty data | DDL/index build failure | Fix migration/data; never retry blindly per request |
| Write conflict inside transaction | Transaction error with driver retry label | Retry transaction per driver guidelines when safe |
| Post-send write timeout | Network/timeout exception; outcome ambiguous | Reconcile by `operationId`; never assume not written |
| Unmet write concern | Failed to satisfy required acknowledgement | Never equate with "write definitely failed"; handle indeterminate outcome |
| `matchedCount=0` (valid response) | Filter/version did not match | Return `NOT_FOUND`/`CONFLICT` per contract; never report duplicate key |
| Validation/schema violation | Write rejected by validator | Fix payload or stored data; do not retry blindly |

**Note on Bulk operations:** `insertMany` and bulk writes throw `MongoBulkWriteException` containing lists of write errors and write concern errors; do not catch only `MongoWriteException` assuming it covers all writes. `createIndex`/DDL errors also use different exceptions. Match exception handling to the primitives actually used.

### 9.2. Can You Rely on Parsing Exception Messages to Identify the Violated Index?

Duplicate key messages often mention the index name, collection name, and key value. Still, **never parse error message strings** as a stable business contract: formats vary across server versions/deployments and may contain personal data. Use error codes/categories to detect a duplicate key, then query explicitly by **well-defined business keys** to inspect which entity holds the key.

When a collection has multiple unique indexes—such as `_id`, `emailNormalized`, and `username`—error `11000` **does not automatically tell you** whether the client retried an earlier request or collided with another account's email/username. Java must verify each constraint cleanly without silently merging accounts.

## 10. Retries, `retryWrites`, and Idempotency After Timeouts

An `insertOne` call can succeed on MongoDB while its response is lost in transit:

```text
T0 Java generates ID u50 and operationId op-900
T1 Java sends insertOne({ _id: u50, operationId: op-900 })
T2 MongoDB commits successfully
T3 Network drops; Java never receives ACK
T4 Application receives timeout or exception
T5 Client retries with the same op-900
```

If at T5 Java **mints a fresh ID `u51`**, the system can create a duplicate account even though the user clicked once. Retrying with the same `_id=u50` prevents two documents with different `_id` values (thanks to the `_id` index), though the retry may receive duplicate key. The application re-reads to verify the operation completed.

Structured handling flow:

```mermaid
flowchart TD
    A[Receive request with fixed operationId] --> B[Normalize identity and derive stable ID]
    B --> C{Insert or upsert per contract}
    C -->|Acknowledged| D[Return CREATED/UPDATED]
    C -->|Duplicate key| E[Re-read by business key]
    C -->|Timeout/unknown| F[Reconcile via operationId on fresh read path]
    E --> G{Same operationId and payload?}
    F --> G
    G -->|Yes| H[Return previously completed business result]
    G -->|No| I[Return conflict or handle unknown per policy]
```

### 10.1. Driver Retryable Writes Differ from Application HTTP Retries

MongoDB supports **retryable writes** for eligible operations under matching driver/topology configurations. Depending on URI/settings, the driver can retry operations tagged with session/transaction metadata. **Never infer from `retryWrites=true` that all writes, MongoDB versions, transactions, bulk calls, or HTTP retries are automatically idempotent.**

When an HTTP client retries, it may hit a different service instance or session; the driver cannot recognize that two calls express the same **business intent** unless the application supplies a deterministic `operationId`. For commands using `$inc`, incrementing `attemptCount`, or emitting events, application-level retries can multiply side effects even though driver-level retries protect individual supported calls.

### 10.2. Extra Caution with Upsert and `$inc`

```javascript
db.progress.updateOne(
  { _id: "t1:u42:lesson17" },
  { $inc: { attemptCount: 1 } },
  { upsert: true }
);
```

Each time this executes as a **fresh operation**, the counter increments again. Never label it "idempotent" merely because it uses `upsert`. To count "at most once per submission," record a unique `submissionId`/`operationId` within an appropriate atomic boundary, or store an event collection with unique IDs deduplicated by downstream scoring.

## 11. Upsert and Version-Based Concurrency Control Are Separate Problems

Suppose updating a user's city must ensure nobody else edited the user since the client read it:

```javascript
db.users.updateOne(
  { _id: "u42", version: NumberLong(4) },
  { $set: { city: "Huế" }, $inc: { version: NumberLong(1) } }
  // Do NOT enable upsert.
);
```

If `matchedCount=1`, MongoDB verified the expected version and updated atomically; if `matchedCount=0`, either the document was deleted or `version` is no longer 4. That is **optimistic concurrency control (versioned CAS)**, not "create if missing."

Java:

```java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;

enum ChangeResult { APPLIED, STALE_OR_MISSING }

ChangeResult updateCityIfVersion(
        MongoCollection<Document> users,
        String id,
        long expectedVersion,
        String city) {

    UpdateResult outcome = users.updateOne(
        Filters.and(
            Filters.eq("_id", id),
            Filters.eq("version", expectedVersion)
        ),
        Updates.combine(
            Updates.set("city", city),
            Updates.inc("version", 1L)
        )
    ); // upsert=false by default.

    return outcome.getMatchedCount() == 1
        ? ChangeResult.APPLIED
        : ChangeResult.STALE_OR_MISSING;
}
```

This method does not catch exceptions and convert them into `STALE_OR_MISSING`. If the client times out after MongoDB may have incremented `version`, the outcome is uncertain and requires `operationId` reconciliation. Distinguishing `NOT_FOUND` from `VERSION_CONFLICT` can use an additional sufficiently fresh read, though a subsequent read cannot retroactively fix the conditional outcome.

### 11.1. When Can a Versioned Upsert Cause a Duplicate Key Error?

If a filter requires `_id=u42` **and** `version=4`, once the document moves to version 5 the filter misses. With `upsert=true`, MongoDB tries to insert a new document with `_id=u42`, which gets rejected by the `_id` unique index. That stems from confusing **absence** with **conflict**. Never catch that duplicate key and blindly overwrite the newer version—doing so defeats CAS.

## 12. Replication, Sharding, Write Concern, and Transactions

**Unique indexes + upserts** protect local invariants, while distributed deployments also require addressing:

- **Write concern:** at what acknowledgement level was the write confirmed? `majority` guards better against certain failovers than weaker levels, though it does not mean "every replica has the data" or "storage failures are impossible."
- **Read preference / read concern:** when reconciling after a timeout, are you reading a lagging secondary? A stale read cannot prove an earlier insert failed.
- **Sharding:** unique indexes on sharded collections must respect shard-key constraints and version/index limitations. Never assume every unique compound index is enforced cluster-wide regardless of shard key.
- **Routing:** upsert filters must satisfy shard-key and deployment rules to avoid scatter-gather or illegal writes. Do not design an email-only upsert on a tenant-sharded collection without checking routing and uniqueness.
- **Transactions:** when registering a user and creating quota/outbox documents must commit atomically together, multi-document transactions on supported topologies may be needed; single-document `insertOne` is atomic only for that single document.
- **Conflict handling:** driver transaction callbacks may be retried on eligible errors. Never send emails, charge payments, or call Redis/Cassandra/Neo4j inside a transaction callback.

Configuring critical write scope in the **MongoDB Java Driver**:

```java
import com.mongodb.WriteConcern;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> confirmedUsers = database
    .getCollection("users")
    .withWriteConcern(WriteConcern.MAJORITY)
    .withReadConcern(ReadConcern.MAJORITY)
    .withReadPreference(ReadPreference.primary());
```

This configures policy on a `MongoCollection` handle; it does not create unique indexes, turn upserts into cross-collection transactions, or guarantee every node has received every write. When secondary reads need read-your-writes, causally consistent sessions under supported conditions can help; monitor retries, deadlines, and replica lag.

### 12.1. Technical IDs vs. Cross-Region / Cross-Shard Uniqueness

In sharded MongoDB deployments, documents spread across shards. The `_id` index exists per shard/collection rules, yet **you must not assume `_id` outside the shard key automatically enforces global uniqueness across all shards as expected**. When business rules require cluster-wide uniqueness, align shard keys and unique indexes within deployment constraints and ensure all write paths follow the same rules. Including `tenantId` and business keys in sharding/uniqueness strategies aids routing, while requiring attention to hot keys and chunk sizes.

## 13. Designing Clean Java APIs for Registration and State Initialization

Both involve "writing a user," yet creating an account and updating last login are completely different contracts:

| Business API | Intent | Suggested MongoDB Primitive | Outcomes to Distinguish |
|---|---|---|---|
| `registerUser` | Create new account only; email unique per tenant | `insertOne` + unique index | CREATED / EMAIL_ALREADY_USED / UNKNOWN_OUTCOME |
| `ensureProgressExists` | Create default progress record only if absent | `updateOne` with `$setOnInsert` and `upsert=true` on stable ID | CREATED / ALREADY_EXISTS |
| `changeCity` | Update user only at expected version | `updateOne` with `_id+version` filter, no upsert | APPLIED / STALE_OR_MISSING |
| `replaceExternalSnapshot` | Sync full representation owned by one source | `replaceOne` with `upsert=true` when contract allows | CREATED / REPLACED / ERROR |
| `upsertLastSeen` | Record last-seen timestamp on stable key | `updateOne` with `$set` and conditional initialization | CREATED / UPDATED, handling timestamp races |
| `recordSubmission` | Count each submission once | Unique `submissionId`/operation ID and conditional write; no blind `$inc` | ACCEPTED / DUPLICATE_SAME_REQUEST / CONFLICT |

You can define a port expressing these contracts:

```java
enum CreateDecision {
    CREATED, ALREADY_EXISTS, REPLAYED_SAME_OPERATION
}
enum UpdateDecision {
    APPLIED, NOT_FOUND, VERSION_CONFLICT
}
record UserRegistration(
    String tenantId, String emailNormalized, String displayName
) {}

interface UserWriter {
    CreateDecision register(
        UserRegistration request, String operationId);

    UpdateDecision renameIfVersion(
        String userId, long expectedVersion, String displayName);

    String ensureProgress(
        String tenantId, String userId, String lessonId);
}
```

This is an **illustrative interface**, not a built-in MongoDB API. Connection errors, timeouts, and ambiguous outcomes must **not** be coerced into `ALREADY_EXISTS` or `NOT_FOUND`: the adapter must propagate dedicated infrastructure/unknown-outcome signals so the service can coordinate retries or reconciliation.

## 14. Practice Lab: Multi-Tenant Account Registration

A Java learning platform has `users` and `progress` collections. Each user has an immutable UUID or ObjectId `_id`; each tenant prohibits duplicate emails among `active=true` users. When creating a user, the API receives a stable `operationId` from the caller. Opening a lesson for the first time creates a default progress record if missing; submitting an assignment increments `attemptCount` at most once per `submissionId`.

Requirements:

1. Design schemas for `users` and `progress`, including `_id`, `tenantId`, `emailNormalized`, `active`, `version`, and `operationId`. Which field is technical identity and which are business keys?
2. Write the MongoDB command creating a partial unique index on `(tenantId, emailNormalized)` scoped to `active=true`. Can a soft-deleted user's email be reused? How should restore behave?
3. Write a Java Sync Driver `insertOne` creating a user with a pre-generated ID; classify duplicate keys using `ErrorCategory.DUPLICATE_KEY`.
4. Simulate two concurrent registration requests for the same email across two Java instances. What does the unique index protect, and what must application code handle?
5. Write `updateOne(... upsert=true)` creating `progress` if absent without resetting `createdAt` or `state` if already present. Why does `$setOnInsert` fit?
6. If `insertOne` times out after the server may have written, should you generate a fresh `ObjectId` and retry? Which keys should you store and query for reconciliation?
7. When `changeCity` filters by `_id+version` and gets `matchedCount=0`, why must you never turn on `upsert=true` to "retry"?
8. If incrementing `attemptCount` with `$inc` loses its ACK, what prevents incrementing twice on client retry?
9. If collections are sharded by tenant, what must be verified about unique indexes and upsert filters?
10. Which tests should cover `majority` write concern, secondary reads, and failovers?

**Guided Solutions:** Choose stable IDs and unique indexes as the final guardrail for business keys; use `insertOne` for create-only registration and return conflict only after distinguishing same-request retries from other users. Use `$setOnInsert` for first-time progress keyed by deterministic `_id`; never overwrite full documents via replacement from partial DTOs. For optimistic updates, filter `_id+version` with `upsert=false`. Track submissions via unique `submissionId`/event records with idempotent handling inside proper transaction/atomicity boundaries instead of blind `$inc` retries. Test real races and ambiguous outcomes rather than just single-threaded happy paths.

## 15. Pre-Production Test Suite

| Scenario | What to Verify |
|---|---|
| Insert with new `_id` | Creates one document; returned/assigned ID preserves BSON type |
| Repeated insert with same `_id` | Rejected by unique index; existing document untouched |
| Insert two different `_id` with same email/tenant | Unique compound index prevents business-key duplicate |
| Two requests concurrently upserting missing key | No two documents violate uniqueness; adapter handles contention cleanly |
| `updateOne` without upsert when ID absent | `matchedCount=0` and no document created |
| `updateOne` with upsert when ID absent | `getUpsertedId` populated; `$setOnInsert` applied |
| Upsert again when document already exists | `$setOnInsert` does not reset initial creation fields |
| `replaceOne` with DTO missing `preferences` | Verifies field-loss hazard; prevents misusing replace API |
| `modifiedCount=0` when `matchedCount=1` | API does not wrongly return not-found |
| Version conflict | Filter misses; **does not** insert a new document |
| Timeout after insert or update | Stable ID/`operationId` enables reconciliation without duplicates |
| Multiple unique indexes | Does not blindly treat all duplicate keys as the same field collision |
| Creating unique index with existing duplicates | Migration fails cleanly instead of falsely claiming uniqueness |
| Soft delete then restore | Enforces email reuse policy and detects collisions with active users |
| Sharded deployment / failover | Verifies shard-key constraints, write concern, causal freshness, and retry behavior |

For concurrency tests, use barriers/latches to align competing threads and repeat over substantial iterations rather than hoping thread scheduling triggers races. For failovers and timeouts, test against matching deployment topologies; mocked exceptions cannot prove whether the server committed or aborted. For critical APIs, emit `operationId` in sanitized logs and maintain transaction status lookup without exposing emails or personal data.

## 16. Checklist and Conclusion

Before deploying any MongoDB write path from Java, check:

1. **Write intent:** create-only, update-existing, replace, or upsert? Should missing documents ever be auto-created?
2. **Identity:** Is `_id` an ObjectId, UUID, or business key? Who generates it, when, and does it stay invariant across retries?
3. **Unique keys:** Only `_id`, or also email/username/submission ID? Are matching compound/partial unique indexes created?
4. **Normalization:** Do tenant and email normalization/collation rules stay consistent? Are missing/null and restore handled?
5. **Upsert:** Is the filter deterministic? Do `$set` and `$setOnInsert` avoid conflicting paths? Could "create-only" accidentally update an existing user?
6. **Results:** Are `matchedCount`, `modifiedCount`, and `upsertedId` interpreted according to exact semantics?
7. **Concurrency:** Are unique indexes, version/CAS, and two-writer race tests in place? Do you handle duplicate keys even during upserts?
8. **Retries:** Are idempotency keys/`operationId` invariant, and can code distinguish its own retry from a true conflict?
9. **Infrastructure:** Do sharding, write concern, read freshness, and transactions uphold business invariants?
10. **Operations:** Are index migrations, code `11000` metrics, write conflicts, timeouts, and unknown outcomes verified with evidence?

**Takeaway:** `upsert` controls behavior when **a document is missing**, `_id` defines **technical record identity**, and **unique indexes** enforce database uniqueness constraints. Safe Java applications keep all three concepts distinct while handling duplicate keys and indeterminate write outcomes explicitly to prevent duplicates, accidental overwrites, or unsafe retries during distributed failures.
