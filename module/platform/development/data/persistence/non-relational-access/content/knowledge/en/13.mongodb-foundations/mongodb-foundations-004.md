# Insert, Find, Replace, Update, and Delete with Clear Semantics

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — practicing Java application access to NoSQL data across document, key-value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j; evaluating indexing, consistency, transactions, scaling, and error handling.  
> **Chapter:** MongoDB Foundations. This lesson focuses on the **exact semantics** of five MongoDB operation groups: `insert`, `find`, `replace`, `update`, and `delete`; and the difference between targeted updates and data-losing overwrites.

An API to update a customer's city sounds simple, yet `replaceOne(filter, new Document("city", "..."))` can wipe out name, email, and every other field in the document. An `updateOne` with an overly broad filter can modify the wrong customer. A `deleteMany` meant for a single order can wipe an entire group of records. Knowing CRUD syntax **is not enough**: you must specify **which document, which fields, which conditions, the maximum record scope, and how write outcomes are verified**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe documents, collections, `_id`, BSON types, and how the Java Sync Driver maps them.
2. Distinguish `insertOne`/`insertMany`, `find`, `replaceOne`, `updateOne`/`updateMany`, and `deleteOne`/`deleteMany`; know which behaviors **do not** occur by default.
3. Explain the difference between **replacing an entire document** and **updating individual fields**, including nested objects and arrays.
4. Write `filter` predicates with `tenantId`, identifiers, and `version`, using projections, sorts, and stable-order pagination.
5. Inspect `InsertOneResult`, `UpdateResult`, and `DeleteResult` instead of merely checking whether the driver threw an exception.
6. Design `upsert`, soft delete, hard delete, unique indexes, and idempotency according to business contracts.
7. Evaluate single-document atomicity limits, multi-document transactions, write/read concerns, and ambiguous outcomes on timeout.
8. Build tests that catch lost fields, accidental deletes, concurrent update races, and duplicate writes on retry.

## 2. MongoDB's Fundamental Data Model

MongoDB stores **BSON documents** inside collections. A document can contain nested documents, arrays, strings, numbers, Booleans, `Date`, `ObjectId`, and many other BSON types.

Example `customers` collection:

```json
{
  "_id": "customer-42",
  "tenantId": "tenant-a",
  "name": "Lan",
  "email": "lan@example.test",
  "profile": {
    "city": "Hà Nội",
    "avatarUrl": "https://example.test/avatar.png"
  },
  "tags": ["vip", "newsletter"],
  "active": true,
  "version": 7
}
```

**`_id`** is a collection-wide unique identifier, indexed by default, and cannot be arbitrarily altered via update or replace operations. Applications can supply `_id` themselves (contract-defined strings/UUIDs) or let the driver/server generate it. For APIs supporting retries, a deterministic business ID is often useful to detect duplicate writes.

**A flexible-schema collection** does not mean data needs no schema. Define field types and value domains, validate inputs, consider collection-level schema validation, and standardize Java models so an `amount` field does not oscillate between `double` and `Decimal128`.

### 2.1. BSON Is Not Plain JSON

A JSON API might send timestamps as ISO 8601 strings, while MongoDB stores BSON Dates, typically represented in Java as `java.util.Date` or mapped appropriately. A MongoDB `ObjectId` is not an arbitrary string. Java `long` typically serializes as BSON Int64; `BigDecimal` can convert to `Decimal128` when within the type's supported range.

```java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.util.Date;

Document payment = new Document("_id", "payment-104")
    .append("tenantId", "tenant-a")
    .append("amount", new Decimal128(new BigDecimal("19.9900")))
    .append("currency", "USD")
    .append("createdAt", new Date())
    .append("paid", false);
```

Never pass monetary amounts through `double` before constructing `Decimal128`; once binary floating-point rounding occurs, type conversion cannot recover lost digits.

### 2.2. Three Decision Levels for Every Operation

| Level | Question | Example |
|---|---|---|
| **Record** | Which document is targeted? | `_id + tenantId` |
| **Field** | Preserve, set, remove, or replace the entire document? | `$set profile.city`, `$unset profile.avatarUrl` |
| **Concurrency/Outcome** | What if the document changed between requests? | `version=7` and `matchedCount` |

All examples below assume the Java service obtains `tenantId` from an authenticated identity, **never directly from the request body**.

## 3. CRUD Map: What Method Names Say—and Do Not Say

| Java Sync Driver | Primary Action | Scope | Auto-creates document if missing? |
|---|---|---|---|
| `insertOne(doc)` | Inserts one new document | Single document | Yes, that is insert's purpose; fails if `_id`/unique key collides |
| `insertMany(docs)` | Inserts a batch of documents | Multiple documents | Yes; **not atomic across the whole batch by default** |
| `find(filter)` | Reads documents matching criteria | Read-only | No |
| `find(...).first()` | Fetches at most one matching document | Read-only | No |
| `replaceOne(filter, replacement)` | **Replaces the entire** first matching document, subject to `_id` rules | Single document | No, unless `upsert(true)` |
| `updateOne(filter, updates)` | Applies update operators to the first matching document | Single document | No, unless `upsert(true)` |
| `updateMany(filter, updates)` | Updates all matching documents | Multiple documents | No, unless upsert configured |
| `deleteOne(filter)` | Deletes the first matching document | Single document | No |
| `deleteMany(filter)` | Deletes all matching documents | Multiple documents | No |

The word "first" in `updateOne`/`deleteOne` must not be interpreted as "first in a defined business order." If a filter matches multiple documents, **never rely on an implicit ordering**. For single-entity operations, the filter should uniquely identify the entity by `_id`/unique key and tenant.

**Conclusion:** `replaceOne` and `updateOne` are not interchangeable ways to write the same operation. Neither are `updateMany` and `deleteMany` batch-wide transactions merely because they are invoked in a single call.

## 4. Setting Up the Java MongoDB Sync Driver

The following examples use the MongoDB Java Sync Driver with `Document`. Dependencies, driver version, SSL/TLS settings, credentials, and URIs must match the target deployment; never hardcode passwords.

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

String uri = System.getenv("MONGODB_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("MONGODB_URI is required");
}

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .build();

try (MongoClient client = MongoClients.create(settings)) {
    MongoDatabase database = client.getDatabase("commerce");
    MongoCollection<Document> customers =
        database.getCollection("customers");

    // Run a real command to verify connectivity/authentication.
    database.runCommand(new Document("ping", 1));

    // CRUD examples below operate on this collection.
}
```

`MongoClient` manages connection pools and is typically created **once per application lifecycle**, not opened and closed per HTTP request. The `try` block above fits a short demo program. On application shutdown, close the client and any active cursors or sessions. `MongoClients.create` may not connect immediately; `ping` checks connectivity earlier, though it **does not prove read/write permissions on every collection**.

### 4.1. Unique Indexes and Tenancy Contracts

To look up a record by tenant and customer code, you can embed tenant in `_id` or create a unique compound index as needed:

```javascript
db.customers.createIndex(
  { tenantId: 1, externalId: 1 },
  { unique: true }
);
```

This is an administrative/migration task and should not run arbitrarily on every HTTP request. A unique compound index protects the key pair while `_id` remains unique across the collection. Pay attention to null/missing policies on uniquely indexed fields; validate schemas and clean up legacy data before applying.

## 5. INSERT: Creating Records, Key Collisions, and Retries

### 5.1. `insertOne` with an Application-Supplied `_id`

```java
import com.mongodb.client.result.InsertOneResult;
import org.bson.Document;

String tenantId = "tenant-a";
String customerId = "customer-42";

Document customer = new Document("_id", customerId)
    .append("tenantId", tenantId)
    .append("name", "Lan")
    .append("email", "lan@example.test")
    .append("profile", new Document("city", "Hà Nội"))
    .append("active", true)
    .append("version", 1L);

InsertOneResult inserted = customers.insertOne(customer);
if (!inserted.wasAcknowledged()) {
    throw new IllegalStateException("Insert was not acknowledged");
}
System.out.println("Inserted id = " + inserted.getInsertedId());
```

When the same `_id` already exists, `insertOne` does not turn into an update: it typically raises a **duplicate key** error (server code 11000). Never catch every duplicate error and return "success" without comparing payloads: two distinct requests could accidentally collide on the same ID.

If the system generates a fresh `_id` every time an API retries after a timeout, it can create **two logical orders**. For operations requiring idempotency, use stable IDs with unique constraints, or record an operation ledger committed within the same transaction boundary as the business effect.

### 5.2. `insertMany` Is Not Automatically a Batch-Wide Transaction

```java
import com.mongodb.client.model.InsertManyOptions;
import java.util.List;

var batch = List.of(
    new Document("_id", "c-101").append("tenantId", tenantId),
    new Document("_id", "c-102").append("tenantId", tenantId),
    new Document("_id", "c-103").append("tenantId", tenantId)
);

customers.insertMany(batch, new InsertManyOptions().ordered(true));
```

- `ordered(true)`: the driver/server processes documents in order; when an error occurs, earlier inserts may **already be committed**, and remaining documents are skipped per ordered batch rules.
- `ordered(false)`: attempts to process remaining documents even if some fail; execution order is not a business guarantee.
- **There is no "all-or-nothing across all documents" guarantee merely from calling `insertMany`.** Multi-document atomic commits require supported transactions and bounded batch sizes.
- For bulk imports, track successful inserts, duplicates, data errors, and checkpoints so jobs can resume without duplicating records.

## 6. FIND: Filtering, Projections, Sorting, and Limiting Results

### 6.1. `find` Reads Only Matching Documents

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;
import static com.mongodb.client.model.Sorts.*;

import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.List;

Bson filter = and(
    eq("tenantId", tenantId),
    eq("active", true),
    gte("version", 1L)
);

List<Document> page = customers
    .find(filter)
    .projection(fields(include("_id", "name", "profile.city", "version")))
    .sort(orderBy(ascending("name"), ascending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

**Role of each clause:**

- `filter` selects eligible records; in multi-tenant systems, always verify `tenantId` comes from the authenticated identity and is attached to every query.
- `projection` fetches only needed fields to shrink payloads and avoid returning unnecessary private data. Never confuse projection with **authorization**: authorization must be enforced independently.
- `sort` must be explicit; unsorted results have no guaranteed business order.
- `limit(20)` caps the number of returned documents, **not guaranteeing the server only inspects 20 documents**.
- If pagination is required, include `_id` or a unique tie-breaker in both the projection and sort.

### 6.2. Cursors and Reading Large Datasets

`find` returns a `FindIterable`; cursors fetch data in batches. For large result sets, do not materialize unbounded results with `into(new ArrayList<>())`:

```java
import com.mongodb.client.MongoCursor;

try (MongoCursor<Document> cursor =
         customers.find(eq("tenantId", tenantId))
             .batchSize(200)
             .iterator()) {

    while (cursor.hasNext()) {
        Document item = cursor.next();
        consume(item);  // Helper processing each item.
    }
}
```

`batchSize` controls the number of documents per batch returned over the wire, **not** the total document limit. `consume` must handle errors and backpressure properly; a loop running for hours inside an HTTP request is generally inappropriate. Never call `find(new Document())` in a standard API and accidentally scan an entire collection.

### 6.3. `null`, Missing Fields, and Type Filters

MongoDB allows a document to omit a field or store BSON `null`. A typical `{field: null}` predicate matches **both null values and missing fields**. To distinguish them:

```javascript
// Field present, whether null or non-null.
db.customers.find({ "profile.avatarUrl": { $exists: true } });

// Field explicitly has BSON null.
db.customers.find({ "profile.avatarUrl": { $type: "null" } });

// Field does not exist.
db.customers.find({ "profile.avatarUrl": { $exists: false } });
```

Do not use `eq(field, null)` to imply "field exists with null" when your contract differentiates them. In Java, `Document.get` returns `null` in both cases; use `containsKey` to check field presence on an already-fetched document.

### 6.4. Deterministic Pagination

Offset-based:

```java
customers.find(filter)
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .skip(2000)
    .limit(20);
```

Deep `skip` pagination has to scan past many skipped records, and concurrent inserts/deletes shift items across pages. For large lists, **seek/keyset pagination** ordered by `createdAt DESC, _id DESC` is usually much better.

```java
import java.util.Date;

Bson nextPageFilter = and(
    eq("tenantId", tenantId),
    eq("status", "PAID"),
    or(
        lt("createdAt", lastCreatedAt),
        and(eq("createdAt", lastCreatedAt), lt("_id", lastId))
    )
);

List<Document> nextPage = orders.find(nextPageFilter)
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

Assuming `lastCreatedAt` is a matching BSON `Date` and `lastId` matches the **stored `_id` type**; if `_id` is `ObjectId`, do not compare against a differently typed `String`. Cursor tokens should bind to the tenant, filter, sort, and API contract version. Keyset avoids offset drift costs, though it does not automatically yield a consistent point-in-time snapshot under concurrent updates or deletes.

## 7. REPLACE: Replacing the Entire Document, Not Editing One Field

### 7.1. Understanding an Easy Data-Loss Pitfall

Current document:

```json
{
  "_id": "customer-42",
  "tenantId": "tenant-a",
  "name": "Lan",
  "email": "lan@example.test",
  "profile": {
    "city": "Hà Nội",
    "avatarUrl": "https://example.test/lan.png"
  },
  "active": true,
  "version": 7
}
```

A call like the following (illustrating the hazard):

```java
customers.replaceOne(
    eq("_id", "customer-42"),
    new Document("name", "Mai")
);
```

**Consequence:** The resulting document retains only `name` and `_id` (per replacement rules); `tenantId`, `email`, `profile`, `active`, and `version` were absent from the replacement and **vanish**. This is not a MongoDB bug: it is the exact semantics of `replaceOne`. If you did not intend that, use `updateOne`.

### 7.2. When Is `replaceOne` Appropriate?

Full-document replacement fits when:

- The API explicitly defines a **replace entire representation** operation.
- The application holds every field to preserve rather than a partial-edit DTO.
- Version checking prevents overwriting concurrent updates.
- The replacement includes identity, tenancy, and required schema fields; `_id` is unchanged.
- Record existence is verified or the upsert policy is explicitly defined.

```java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Filters.*;

long expectedVersion = 7L;

Document replacement = new Document("_id", "customer-42")
    .append("tenantId", tenantId)
    .append("name", "Mai")
    .append("email", "lan@example.test")
    .append("profile", new Document("city", "Đà Nẵng")
        .append("avatarUrl", "https://example.test/lan.png"))
    .append("active", true)
    .append("version", expectedVersion + 1);

UpdateResult replaced = customers.replaceOne(
    and(
        eq("_id", "customer-42"),
        eq("tenantId", tenantId),
        eq("version", expectedVersion)
    ),
    replacement
);

if (replaced.getMatchedCount() == 0) {
    throw new IllegalStateException("Not found or version conflict");
}
```

`_id` in the replacement must match the target document; replace cannot change a document's identifier. This example builds the replacement from known values; production code must validate every value rather than copying uncontrolled fields from a user-supplied body.

**`matchedCount` and `modifiedCount` differ:** A document can match the filter while the replacement leaves content identical, giving `modifiedCount = 0`. In the version-incrementing example above, a write typically modifies the document; nonetheless, never treat `modifiedCount == 0` as a generic "record does not exist" signal.

## 8. UPDATE: Modifying Exact Fields with Operators

MongoDB provides update operators such as `$set`, `$unset`, `$inc`, `$addToSet`, `$pull`, or update pipelines in supported versions.

### 8.1. Modifying a Nested Field While Preserving Siblings

```java
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;

Bson selector = Filters.and(
    Filters.eq("_id", "customer-42"),
    Filters.eq("tenantId", tenantId),
    Filters.eq("version", 7L)
);

Bson change = Updates.combine(
    Updates.set("profile.city", "Đà Nẵng"),
    Updates.unset("profile.avatarUrl"),
    Updates.inc("version", 1L)
);

UpdateResult updated = customers.updateOne(selector, change);
if (updated.getMatchedCount() != 1) {
    throw new IllegalStateException("Not found or version conflict");
}
```

This snippet **preserves** `name`, `email`, `active`, and any other fields in `profile`. `$unset` removes the field completely; `$set(field, null)` keeps the field with a BSON null value, which is not equivalent.

Important distinction with dotted paths:

```javascript
// Right: changes only city.
db.customers.updateOne(
  { _id: "customer-42" },
  { $set: { "profile.city": "Đà Nẵng" } }
);

// Different: replaces the entire profile object; avatarUrl is lost.
db.customers.updateOne(
  { _id: "customer-42" },
  { $set: { profile: { city: "Đà Nẵng" } } }
);
```

In JSON Merge Patch APIs, `null` typically means removing a field per that spec; in JSON Patch APIs, `remove` and `replace` are distinct operations. Your Java application must translate **business intent** into exact operators rather than blindly turning omitted DTO fields into `$set null`.

### 8.2. Common Update Operators

| Operator | Purpose | Common Pitfalls |
|---|---|---|
| `$set` | Adds a missing field or sets a new value | `$set` on a parent object replaces the whole object |
| `$unset` | Removes a field | Distinct from setting null; on an array index may leave a null element |
| `$inc` | Adds an integer/numeric delta of a supported type | App retrying twice can increment twice |
| `$min`/`$max` | Updates only if the new value is smaller/larger under BSON ordering | Must check types, collation, and numeric domain |
| `$setOnInsert` | Sets fields only when an upsert inserts a new document | Has no effect on existing documents |
| `$push` | Appends an element to an array | Retries can append duplicates |
| `$addToSet` | Appends only if no equal element exists per MongoDB semantics | Does not replace document/collection-wide unique constraints |
| `$pull` | Removes array elements matching a condition | Not equivalent to `$unset` at an index |
| `$currentDate` | Writes a server-supplied timestamp | Retries can alter the timestamp even when business state did not change |

**Updating a single document is atomic for that document.** Never assume two `updateOne` calls on two separate documents commit together.

### 8.3. Arrays and Nested Elements

Updating by array index can target the wrong element if positions shift. When each element has its own ID, consider `arrayFilters` with `UpdateOptions` and exact predicates:

```java
import com.mongodb.client.model.UpdateOptions;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

UpdateOptions options = new UpdateOptions()
    .arrayFilters(List.of(
        new Document("line.id", "line-12")
    ));

customers.updateOne(
    eq("_id", "customer-42"),
    set("lines.$[line].quantity", 3),
    options
);
```

This example assumes the document contains a `lines` array; real code must include full authorization and tenant filters. `arrayFilters` targets only elements matching the condition without clobbering the array. To remove elements, `$pull` is usually preferable to `$unset` by index.

### 8.4. `updateMany` Does Not Guarantee All-or-Nothing

```java
UpdateResult result = customers.updateMany(
    Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("newsletterEnabled", true)
    ),
    Updates.set("marketingSegment", "SUBSCRIBED")
);

long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
```

`updateMany` can modify multiple documents; each individual document update is atomic, **but the entire set is not an atomic transaction by default**. Scripts and migrations must handle partial outcomes on failure, retries, and resumption.

Never run `updateMany(new Document(), ...)` in production unless it is an explicitly approved and scoped administrative action; an empty filter matches every document.

### 8.5. `findOneAndUpdate` When You Need the Post-Write State

In some flows, you need the updated document immediately without issuing a separate read:

```java
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;

Document after = customers.findOneAndUpdate(
    Filters.and(
        Filters.eq("_id", "customer-42"),
        Filters.eq("tenantId", tenantId),
        Filters.eq("version", 7L)
    ),
    Updates.combine(
        Updates.set("name", "Mai"),
        Updates.inc("version", 1L)
    ),
    new FindOneAndUpdateOptions()
        .returnDocument(ReturnDocument.AFTER)
);

if (after == null) {
    throw new IllegalStateException("Not found or version conflict");
}
```

This is a single-server-operation pattern returning the document as requested; it **does not create a multi-document transaction**. For wide documents, use a projection to return only needed fields.

## 9. UPSERT: Update If Present, Insert If Absent

`upsert` is an intentional branch, not the default of `updateOne` or `replaceOne`. If enabled unintentionally, an "update existing order" request can accidentally create a brand-new order when a filter misses due to a stale `version` or wrong `tenantId`.

### 9.1. Safer Pattern for Aggregates with a Unique Key

Suppose a service manages settings keyed by `(tenantId, key)` backed by a unique compound index on that pair.

```java
import com.mongodb.client.model.UpdateOptions;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

Bson keyFilter = and(
    eq("tenantId", tenantId),
    eq("key", "timezone")
);

Bson patch = combine(
    set("value", "Asia/Ho_Chi_Minh"),
    setOnInsert("createdBy", "system")
);

UpdateResult result = settingsCollection.updateOne(
    keyFilter,
    patch,
    new UpdateOptions().upsert(true)
);

if (result.getUpsertedId() != null) {
    // Inserted.
} else if (result.getMatchedCount() == 1) {
    // Document already existed; updated branch.
}
```

With `settingsCollection` as a `MongoCollection<Document>`, the unique index prevents two concurrent requests from inserting two documents with the same logical key. However, concurrent upserts can still trigger a duplicate-key race; classify the error and reconcile by ID/unique key rather than **blindly retrying a different update**.

### 9.2. Notes on `replaceOne(..., upsert=true)`

If an upsert creates a new document from a replacement, fields omitted from the replacement will not automatically appear simply because they were in the filter under some business assumption. Supply all required fields, validate the schema, and understand document-creation semantics for your driver and server version. For "update existing only" APIs, keep upsert off.

### 9.3. Upsert Does Not Guarantee Uniqueness Without an Index

If two concurrent requests both observe "record does not exist" and upsert with a filter lacking unique-index protection, two logical records can be created. **A unique index enforces the data constraint**; `upsert(true)` is merely single-statement behavior, not a constraint replacement.

## 10. DELETE: Delete One, Delete Many, or Mark as Deleted?

### 10.1. Hard Delete with a Tight Filter

```java
import com.mongodb.client.result.DeleteResult;

DeleteResult deleted = customers.deleteOne(
    Filters.and(
        Filters.eq("_id", "customer-42"),
        Filters.eq("tenantId", tenantId),
        Filters.eq("version", 7L)
    )
);

if (deleted.getDeletedCount() == 0) {
    // Missing, wrong tenant, or version changed.
}
```

`deleteOne` removes at most one document. If a filter matches multiple records, it can still delete a record the caller did not intend. Single-entity delete APIs should always filter by unique identifier and tenant.

`deleteMany` is suited for batch/admin/retention tasks with strict predicates:

```javascript
db.sessions.deleteMany({
  tenantId: "tenant-a",
  expiredAt: { $lt: ISODate("2026-01-01T00:00:00Z") }
});
```

This command is **not a batch-wide transaction by default** and does not instantly purge every replica or backup. For large datasets, use bounded batches/retention jobs and measure affected volume and recovery time. Never pass `{}` as a filter without formal approval and scope guards.

### 10.2. Soft Delete to Preserve Business History

Some applications mark records with `deletedAt` and a status instead of deleting immediately, enabling restoration or auditing:

```java
import java.util.Date;

UpdateResult softDeleted = customers.updateOne(
    Filters.and(
        Filters.eq("_id", "customer-42"),
        Filters.eq("tenantId", tenantId),
        Filters.eq("deletedAt", null)
    ),
    Updates.combine(
        Updates.set("deletedAt", new Date()),
        Updates.inc("version", 1L)
    )
);
```

Because `deletedAt: null` matches both missing and null fields, this works when the schema treats both as "not deleted." If you need to distinguish them, use explicit `$exists`/`$type` predicates.

When adopting soft delete:

- Every business query must filter out soft-deleted records **consistently** without leaking data across tenants.
- Unique indexes may need to be **partial unique indexes** if values can be reused after soft deletion; examine uniqueness semantics while old records still remain.
- Soft delete leaves data on disk; it does not satisfy policies requiring physical erasure of personal data.
- Restoring a soft-deleted record must check unique key collisions and business rules, not simply run `unset("deletedAt")`.

### 10.3. Do TTL Indexes Delete at the Exact Expiration Second?

MongoDB TTL indexes automatically expire documents based on field/index rules. TTL cleanup runs asynchronously in the background; **it does not guarantee deletion at the exact millisecond of expiration**. If an API must reject expired data immediately after expiry, filter on expiry time in query/business logic rather than relying solely on the TTL monitor. Backups and replicas follow separate retention rules.

## 11. Write Results: Understanding Matched, Modified, Deleted, and Acknowledged

Driver return objects provide essential signals that must be interpreted accurately:

| Result | Meaning | Does NOT Mean |
|---|---|---|
| `InsertOneResult.getInsertedId` | Requested document ID when write is acknowledged | All external business side effects completed |
| `UpdateResult.getMatchedCount` | Number of documents matching the update/replace filter | Those documents actually changed content |
| `UpdateResult.getModifiedCount` | Number of documents actually modified per the server | A value of 0 means the document does not exist |
| `UpdateResult.getUpsertedId` | Upsert branch inserted a new document and returned its ID | No need to handle duplicate keys/concurrency |
| `DeleteResult.getDeletedCount` | Number of documents deleted by the command | Removed from all backups, caches, or downstream systems |
| `wasAcknowledged` | Operation was acknowledged per write concern | Data survived every possible failure domain |

For instance, setting `status` from `PAID` to `PAID` matches one document with modified count 0. An update whose `version` filter fails also yields match count 0. The two cases carry different business meanings and require appropriate reconciliation without leaking cross-tenant information.

**Write concern and read concern:** `w:1`, `w:majority`, journaling options, `ReadConcern`, and read preferences govern durability, acknowledgement, and post-write visibility. Never assume a write acknowledged under one write concern is immediately readable from every replica under every configuration.

## 12. Concurrency: Predicates and Versions Instead of Blind Read-Modify-Write

### 12.1. What Is a Lost Update?

```text
T0: name=Lan, loyaltyPoints=350, version=7
A reads document (version=7)
B reads document (version=7)
B updates loyaltyPoints=400, version=8
A replaces document from stale snapshot changing only name=Mai
Outcome: loyaltyPoints reverts to 350 if A does not check version
```

Two ways to prevent this bug:

1. **Update only the intended field** via `$set("name", "Mai")`, leaving `loyaltyPoints` untouched.
2. When an entire aggregate must move cohesively, use **optimistic concurrency**: include `version` in the filter and increment it within the same atomic update/replace.

### 12.2. Version-Guarded Updates

```java
Bson selector = Filters.and(
    Filters.eq("_id", "customer-42"),
    Filters.eq("tenantId", tenantId),
    Filters.eq("version", expectedVersion)
);

UpdateResult result = customers.updateOne(
    selector,
    Updates.combine(
        Updates.set("name", requestedName),
        Updates.inc("version", 1L)
    )
);

if (result.getMatchedCount() != 1) {
    throw new ConflictOrNotFoundException();
}
```

`ConflictOrNotFoundException` is an illustrative application exception. To decide between `404` and `409`, you can re-read within the tenant and permission scope, keeping in mind state can continue changing concurrently. **All writers to an aggregate must honor the version convention**; a single writer updating without incrementing `version` weakens CAS protection.

### 12.3. Conditional Updates Within a Single Document

Suppose inventory has 1 item left and must never go negative:

```java
UpdateResult reserved = inventory.updateOne(
    Filters.and(
        Filters.eq("_id", sku),
        Filters.gte("available", quantity)
    ),
    Updates.combine(
        Updates.inc("available", -quantity),
        Updates.inc("reserved", quantity)
    )
);

boolean success = reserved.getModifiedCount() == 1;
```

The guard predicate and both increments execute in a single **single-document** update, preventing two Java threads from reading stock independently and overselling. Still validate `quantity > 0`, numeric types, overflow, and idempotency when retrying after timeouts.

### 12.4. Transactions When Multiple Documents Must Change Together

An `updateOne` on inventory followed by an `insertOne` on orders in another collection **is not automatically a single commit**. When both must commit or abort together, MongoDB supports multi-document transactions on eligible deployments. Java uses `ClientSession` and the transaction API, accounting for write concern, retryable callbacks, and lock/transaction costs.

Never trigger payments, emails, or Redis updates inside a MongoDB transaction callback that the driver might retry. When emitting events, write an outbox record inside the same transaction and process it post-commit with an idempotent worker. Whenever invariants can reasonably live inside one document, single-document atomicity is simpler than multi-document transactions.

## 13. Retries, Duplicate Keys, and Post-Send Timeouts

### 13.1. Three Distinct Scenarios to Separate

- **Clear pre-write failure:** validation failure, schema error, or permission denial. Do not retry automatically.
- **Duplicate key:** a record violates `_id`/unique index constraints. For idempotency keys, reconcile against the existing record and request fingerprint rather than blindly treating duplicates as success.
- **Timeout or disconnect after sending a command:** the server may have committed and only the response was lost; **the outcome is unknown**, especially during failovers.

MongoDB retryable writes cover eligible operations and topologies, but applications **must not treat driver retries as end-to-end API deduplication**. A new HTTP POST generating a new ID will create a second order even though each `insertOne` was retried cleanly by the driver.

### 13.2. Stable IDs and Reconciliation

```java
String operationId = request.operationId();  // Stable across retries.
Document order = new Document("_id", operationId)
    .append("tenantId", tenantId)
    .append("payloadHash", request.payloadHash())
    .append("state", "PENDING");

try {
    orders.insertOne(order);
} catch (com.mongodb.MongoException uncertain) {
    Document existing = orders.find(
        Filters.and(
            Filters.eq("_id", operationId),
            Filters.eq("tenantId", tenantId)
        )
    ).first();

    if (existing != null &&
        request.payloadHash().equals(existing.getString("payloadHash"))) {
        // Reconciled existing operation with matching ID/payload.
        return;
    }
    // Not seeing it does not prove the earlier command did not commit.
    throw uncertain;
}
```

This demonstrates a basic reconciliation step: production implementations must also handle duplicate-ID-with-different-payload, lookup errors, appropriate read concerns, in-flight states, and `PENDING/UNKNOWN` responses. Avoid retrying `$inc`, `$push`, or non-idempotent event emission solely because of a timeout.

## 14. Indexes, Execution Plans, and CRUD Costs

MongoDB serves queries quickly when filters and sorts match indexes:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});

db.orders.find({
  tenantId: "tenant-a",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

Inspect `winningPlan`, index vs. collection scan stages, `nReturned`, `totalKeysExamined`, `totalDocsExamined`, sort/spill behavior, and shard targeting (if sharded). An index can exist without being selected; adding too many indexes increases insert/update/delete overhead, memory/disk footprint, and operational cost.

For `tenantId + _id` filters, the default `_id` index locates the single document efficiently before checking the tenant predicate; you do not always need an extra compound index for every query. Design indexes based on workloads and actual `explain` plans, not operator checklists.

### 14.1. Performance Risks Differ Across CRUD Operations

| Group | Performance Questions | What to Measure |
|---|---|---|
| Insert | How many indexes must be updated? Are there hot shards/keys? | Insert latency, duplicate rate, write throughput |
| Find | Do indexes avoid scans/sorts? Are payloads large? | examined/returned ratio, p95/p99, bytes, pagination |
| Replace | Does rewriting the full document increase overhead? | Update latency, document size, index updates |
| Update | Do operators touch indexed fields or huge arrays? | Write amplification, contention, conflicts |
| Delete | Do bulk deletes hurt indexes, replication, and foreground traffic? | Deleted count, disk/latency, batch duration |

A logically correct query performing a full collection scan can still cause a production outage. Conversely, "optimizing" by dropping `tenantId` or reading stale replicas inconsistently breaks **correctness**, not performance.

## 15. Java Repository Example: Keeping Each Action Explicit

The snippet below illustrates a concise domain-facing boundary where every operation enforces `tenantId` and stable IDs. Connection setup is injected from bootstrap, and methods return explicit outcomes so callers can handle conflicts.

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.DeleteResult;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.Optional;

final class CustomerRepository {
    private final MongoCollection<Document> collection;

    CustomerRepository(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    void insert(String tenantId, String id, String name) {
        Document data = new Document("_id", id)
            .append("tenantId", tenantId)
            .append("name", name)
            .append("version", 1L);
        collection.insertOne(data); // Duplicate _id -> error, no upsert.
    }

    Optional<Document> find(String tenantId, String id) {
        Bson filter = Filters.and(
            Filters.eq("_id", id),
            Filters.eq("tenantId", tenantId)
        );
        return Optional.ofNullable(collection.find(filter).first());
    }

    boolean changeName(
        String tenantId, String id, String name, long version
    ) {
        Bson filter = Filters.and(
            Filters.eq("_id", id),
            Filters.eq("tenantId", tenantId),
            Filters.eq("version", version)
        );
        UpdateResult result = collection.updateOne(
            filter,
            Updates.combine(
                Updates.set("name", name),
                Updates.inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1;
    }

    boolean deleteIfVersion(
        String tenantId, String id, long version
    ) {
        DeleteResult result = collection.deleteOne(
            Filters.and(
                Filters.eq("_id", id),
                Filters.eq("tenantId", tenantId),
                Filters.eq("version", version)
            )
        );
        return result.getDeletedCount() == 1;
    }
}
```

This is **not** a complete service: it omits validation, external authorization checks, exception contracts, logging, retries, read/write concerns, auditing, and client lifecycle management. When `changeName` returns `false`, the caller must not blindly re-fetch the latest version and retry if the user has not approved overwriting concurrent changes.

### 15.1. Never Trust Payloads as Field Names or Operators

Never convert client-supplied JSON straight into an update document:

```text
Unsafe:
  updateOne(filter, requestBodyFromUntrustedClient)

Safer:
  Parse DTO / JSON Patch
  -> allowlist fields/paths and permissions
  -> validate values, types, ranges
  -> build Updates.set/Updates.unset per business command
  -> filter by tenant + _id + expectedVersion
```

Prevent mass assignment to `role`, `balance`, `tenantId`, or `version`. When building filters from input, prevent clients from injecting operators like `$ne` or `$gt` in place of expected scalar values. The driver encodes values safely, but it does not enforce authorization.

## 16. Error Handling Table and API Response Choices

| Situation | Signal | How to Handle |
|---|---|---|
| Insert collides on `_id`/unique field | Duplicate key server code `11000` | Reconcile by key/payload; return 409 or idempotent result |
| Find locates no record | `first() == null` | Return 404 per visibility rules; do not infer from prior write timeout |
| Update/replace matches nothing | `matchedCount == 0` | Check missing/wrong tenant/version conflict; do not auto-upsert |
| Update matches with no change | `matchedCount > 0`, `modifiedCount == 0` | Value may already match; evaluate per API contract |
| Delete removes nothing | `deletedCount == 0` | Decide whether delete is idempotent or returns 404/409 per contract |
| Wrong BSON type | Codec/schema/driver mapping error | Fix serializers and legacy data; do not retry indefinitely |
| Unauthorized/authentication error | Server/driver reports missing permissions | Verify credentials/roles; never escalate privileges automatically |
| Network/selection timeout | Cannot reach node or lost ACK | Classify as transient/unknown outcome; retry conditionally |
| Write concern timeout | ACK criteria not met in time | Never equate with "server definitely did not write" |
| Upsert race | Duplicate key when concurrent requests insert logical key | Unique constraint + controlled reconciliation/retry |
| Too many requests / pool exhaustion | Rising connection checkout wait | Shed load, tune pool and queries, avoid retry storms |

An API may return `201` for a new insert, `200` or `204` for an update, `404` when absent, `409`/`412` on conflicts, and `503` on outages. Remember, **HTTP status codes are not proof of commit**; ambiguous timeouts need operation IDs and reconciliation.

## 17. Testing CRUD Semantics

To prove your code behaves as intended, test both **fields that change** and **fields that must remain untouched**.

| Test Case | Setup and Action | Expected Result |
|---|---|---|
| Fresh insert | New `_id`, valid payload | Inserts exactly one document |
| Duplicate ID insert | Submit same `_id` twice | Fails with duplicate key; no second record created |
| Tenant-scoped find | Same logical ID in another tenant per schema | Cannot read cross-tenant data |
| Projected find | Document holds sensitive email, API needs name only | Email omitted from DTO/response |
| Missing vs. null find | One doc lacks field, one has BSON null | Filters and mapping distinguish both |
| Sorting/pagination | Multiple documents share `createdAt` | Sort uses `_id` tie-breaker stably |
| Intentional replace | Full snapshot and `expectedVersion` | New record conforms to full schema |
| Replace missing a field | Replacement omits `email` | Test confirms `email` disappears — highlights behavior |
| Update nested field | Change `profile.city` only | `profile.avatarUrl` and sibling fields remain intact |
| `$unset` vs. `$set null` | Clear avatar both ways | Resulting field presence differs |
| Unmatched update | Wrong version | `matchedCount=0`, no overwrite |
| UpdateMany | 100 matching records | Only matching tenant records modified; counts verified |
| Upsert new/existing | Same unique key | Inserts first time; updates second time; no duplicates |
| DeleteOne | Filter by unique ID and tenant | Exactly one document deleted |
| Soft delete | Set `deletedAt` | Default reads exclude record; other fields intact |
| DeleteMany | Retention filter by tenant/time | No out-of-scope deletions; counts verified |
| Concurrent update | Two callers share `expectedVersion` | At most one version-conditioned update matches |
| Post-insert timeout | Command committed, response blocked | Retry with same ID creates no second document |
| Post-`$inc` timeout | Increment succeeded, response blocked | Idempotency/ledger prevents double increment |
| Two-document transaction | Create order and deduct stock, fail before commit | No half-committed state remains |
| Query performance | Large dataset, present/missing index | `explain` and p95/p99 confirm expected plan |

### 17.1. Testing Lost Updates with Two Threads

```text
Given: customer version=7, name=Lan
When:
  A reads version=7
  B reads version=7
  A calls updateOne({id,tenant,version:7}, {$set: {name:"Mai"}, $inc:{version:1}})
  B calls updateOne({id,tenant,version:7}, {$set: {name:"Hoa"}, $inc:{version:1}})
Then:
  matchedCount(A) + matchedCount(B) == 1
  final.version == 8
  final.name is in {Mai, Hoa}, not overwritten a second time from stale version
```

Repeat across real threads/processes under real concurrency. For multi-document transactions, test aborts when the second step fails; never confuse "method returned without exception" with the end-to-end outcome of the workflow.

## 18. Practice Lab

**Scenario:** Build a multi-tenant Java order management API backed by MongoDB. Document shape:

```json
{
  "_id": "ord-104",
  "tenantId": "tenant-a",
  "customerId": "customer-42",
  "status": "PENDING",
  "amountMinor": 1999,
  "currency": "USD",
  "shipping": {
    "city": "Hà Nội",
    "addressLine": "Số 10"
  },
  "items": [
    { "lineId": "l-1", "sku": "S-42", "quantity": 1 }
  ],
  "version": 3
}
```

### Exercise A — Implement All Five CRUD Groups

1. **Insert:** Create a new order with a stable `_id` and authenticated `tenantId`; prevent duplicate `orderId`.
2. **Find:** Retrieve the 20 latest `PAID` orders, projecting only display fields, sorted with a tie-breaker and supported by an index.
3. **Replace:** Implement full shipping-address replacement *only when* the API holds a full representation; explain why `replaceOne` must not be called with a payload containing only `shipping.city`.
4. **Update:** Update only `shipping.city` and increment `version` via CAS; prove `shipping.addressLine` is preserved.
5. **Delete:** Design soft delete for orders and hard delete only after retention/legal requirements, guarded by tenant/ID/version filters.

### Exercise B — Choose the Exact Operator

For each requirement, pick `$set`, `$unset`, `$inc`, `$push`, `$pull`, `replaceOne`, or a transaction and explain why:

- Change city while keeping street address.
- Remove an optional note field.
- Add an item to an order's array.
- Remove a line item by `lineId`.
- Increment a view count that may experience retries.
- Transition order status from `PENDING` to `CONFIRMED` conditioned on previous status.
- Create an order while deducting stock stored in a different document.

### Exercise C — Failure and Duplicate Handling

Run two concurrent requests attempting to confirm `ord-104` at `version=3`, then block the winning response and have the client retry. Design versions, operation IDs, transaction/idempotency, and reconciliation so neither double confirmation nor double stock deduction happens. Label which outcomes are **definitely committed**, **conflicted**, and **indeterminate**.

### Exercise D — Evaluating Queries and Bulk Operations

Create a staging dataset with both large and small tenants; measure `find` on `tenantId + status + createdAt`, bulk-update 100,000 documents via `updateMany`, and purge via retention. Record `nReturned`, `docsExamined`, update matched/modified counts, p95/p99, index cost, and resumability if a bulk job fails midway.

## 19. Pre-Production CRUD Checklist

- [ ] Every operation specifies **exact document**, tenant, fields, and expected business result.
- [ ] Inserts use stable IDs/unique indexes and clear duplicate/idempotency policies on retry.
- [ ] Finds include authorization filters, minimal projections, stable sorts, limits/pagination, and measured indexes.
- [ ] `replaceOne` (full document replacement) is cleanly separated from `updateOne` (field-level operators).
- [ ] Nested field updates use dotted paths when preserving sibling fields.
- [ ] BSON null, missing fields, and `$unset` are never conflated.
- [ ] `updateMany`, `deleteMany`, and empty filters are restricted to controlled scopes.
- [ ] Upsert is enabled only when creation is permitted; unique keys prevent concurrent duplicates.
- [ ] Concurrency uses versions/CAS/conditions or transactions where needed.
- [ ] Outcomes inspect matched/modified/deleted/upserted counts and write acknowledgement accurately.
- [ ] Soft delete, hard delete, TTL, caches, backups, and audits each have explicit policies.
- [ ] Clients are prevented from injecting update operators, sensitive field names, or tenant IDs.
- [ ] Post-send timeouts are never treated as "definitely not written"; operation IDs enable reconciliation.
- [ ] Tests cover lost fields, lost updates, duplicates, bulk failures, failovers, and performance impact.
- [ ] Driver clients/pools, cursors/sessions, and timeouts follow application lifecycle rules.

**Completion Criteria:** Whenever you read an `insert`, `find`, `replace`, `update`, or `delete` statement, you should be able to answer: **(1)** which documents it targets, **(2)** which fields are preserved, replaced, or deleted, **(3)** what prevents conflicts or cross-tenant writes, **(4)** what the return value actually proves, and **(5)** what state retries or bulk failures can leave behind. Mastering these five points is essential for building safe Java MongoDB layers and comparing MongoDB with Redis, Cassandra, and Neo4j.
