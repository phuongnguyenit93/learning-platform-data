# Create, Read, Replace, Partial Update, and Delete Operations

CRUD is the most fundamental group of operations for an application using a database: **Create**, **Read**, **Update**, and **Delete**. In NoSQL, the U must be understood more explicitly: **full record replacement (replace)** and **partial update** have very different semantics. Choosing the wrong operation can drop fields, overwrite someone else's changes, deduct inventory twice on retry, or corrupt data across multiple services.

This lesson builds a product catalog with MongoDB to explain the five operation groups, then contrasts Redis, DynamoDB, and Cassandra. Examples are presented in mongosh, HTTP, Redis CLI, CQL, and pseudocode where appropriate. Transaction, TTL, query, and consistency capabilities depend on the actual database engine, version, and topology; you cannot assume that identical operation names provide identical guarantees.

## 1. Five operations to distinguish

| Operation | Goal | Illustrative MongoDB command | Risk |
|---|---|---|---|
| Create | New entity that does not yet exist | `insertOne` | Key collision, retry creating twice |
| Read | Return data matching key/filter | `findOne`, `find` | Reading wrong tenant, broad scan, stale read |
| Replace | Reset the entire record content | `replaceOne` | Field loss, lost update |
| Partial update | Change only specified fields/operators | `updateOne`, `updateMany` | Race condition, wrong path, unintended upsert |
| Delete | Remove record or deactivate it | `deleteOne`, `deleteMany`, soft delete | Accidental deletion, missing historical data |

An existing document:

~~~json
{
  "_id": "p100",
  "name": "Wireless Mouse",
  "priceMinor": 2999,
  "currency": "USD",
  "tags": ["wireless", "mouse"]
}
~~~

If you replace **the whole document** with one containing only `name` and `priceMinor`, any fields omitted from the replacement will be dropped. If you only `$set` these two fields, `currency` and `tags` are preserved. That is the central distinction of this lesson.

## 2. Sample data design and access patterns

The system manages products across multiple tenants; each product has a SKU, price, and stock.

~~~javascript
{
  _id: "p100",
  tenantId: "t01",
  sku: "MOUSE-01",
  name: "Wireless Mouse",
  description: "Ergonomic mouse",
  priceMinor: NumberLong("2999"),
  currency: "USD",
  availableStock: 12,
  tags: ["wireless", "mouse"],
  attributes: {
    color: "black",
    warrantyMonths: 12
  },
  status: "ACTIVE",
  version: 1,
  createdAt: ISODate("2026-11-14T08:00:00Z"),
  updatedAt: ISODate("2026-11-14T08:00:00Z")
}
~~~

In the example, `priceMinor=2999` means 29.99 USD; not every currency has two decimal places. `version` supports optimistic concurrency. `createdAt` and `updatedAt` support auditing, sorting, and pagination, but do not by themselves replace a change log.

Required access patterns:

- Create a product with an ID and a unique SKU within the tenant.
- Read a product by ID, returning only permitted fields.
- List ACTIVE products by tenant and update time.
- Replace the entire product description from an authoritative snapshot.
- Edit only name, price, tags, or a nested field.
- Conditionally decrement stock so it cannot become negative.
- Discontinue sales, preserve history, and eventually delete according to retention.

**Data boundary:** A product can be a single document and updating a single document is an atomic unit in MongoDB, but the stock-reservation workflow also needs to write Reservation/Order elsewhere. Do not equate single-document atomicity with an entire multi-document workflow.

## 3. Preparing the MongoDB practice environment

Run the following manipulation/deletion commands only in a practice database. In mongosh:

~~~javascript
use nosql_crud_lab

db.products.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "uq_tenant_sku" }
);

db.products.createIndex(
  { tenantId: 1, status: 1, updatedAt: -1, _id: 1 },
  { name: "ix_tenant_status_recent" }
);
~~~

`_id` already has a uniqueness constraint on the collection. The `tenantId + sku` index protects another invariant: no two products have the same SKU within one tenant. If violating records already exist, creating the unique index can fail and data cleanup is needed first.

The second index serves queries by tenant/status, followed by sorting by time and ID. Index design should be based on access patterns rather than creating as many as possible, since every index increases storage and write cost.

## 4. Create: creating a new record with insertOne

~~~javascript
db.products.insertOne({
  _id: "p100",
  tenantId: "t01",
  sku: "MOUSE-01",
  name: "Wireless Mouse",
  description: "Ergonomic mouse",
  priceMinor: NumberLong("2999"),
  currency: "USD",
  availableStock: 12,
  tags: ["wireless", "mouse"],
  attributes: { color: "black", warrantyMonths: 12 },
  status: "ACTIVE",
  version: 1,
  createdAt: ISODate("2026-11-14T08:00:00Z"),
  updatedAt: ISODate("2026-11-14T08:00:00Z")
});
~~~

If the operation succeeds, MongoDB returns metadata such as `insertedId`. If run again with the same `_id`, the command fails with a duplicate key error; if a different ID is used with the same SKU/tenant, the unique index can also block it.

### 4.1. Record creation and idempotency

If a client sends `POST /products` and loses connection after the server has committed, the client does not know whether the record was created. Retrying with a new ID could create a second product.

An API should use stable identifiers and rules:

- Same idempotency key + same payload → return the already created resource or an equivalent result.
- Same key + different payload → report a conflict.
- Duplicate ID error → look up the record again, verify the correct tenant and intent; do not blindly treat every duplicate as a success.
- Business ID and tenant must be validated/normalized on the server side.

Example request:

~~~http
POST /v1/products
Idempotency-Key: catalog-t01-mouse01-v1
Content-Type: application/json

{
  "sku": "MOUSE-01",
  "name": "Wireless Mouse",
  "priceMinor": 2999,
  "currency": "USD"
}
~~~

The server should not let clients arbitrarily supply `tenantId`, `version`, or any internal field outside their edit permissions.

### 4.2. insertMany is not implicitly all-or-nothing

~~~javascript
db.products.insertMany([
  {
    _id: "p101", tenantId: "t01", sku: "KB-01",
    name: "Keyboard", priceMinor: NumberLong("8999"),
    currency: "USD", availableStock: 5, status: "ACTIVE",
    version: 1, createdAt: new Date(), updatedAt: new Date()
  },
  {
    _id: "p102", tenantId: "t01", sku: "PAD-01",
    name: "Mouse Pad", priceMinor: NumberLong("999"),
    currency: "USD", availableStock: 20, status: "ACTIVE",
    version: 1, createdAt: new Date(), updatedAt: new Date()
  }
]);
~~~

If one item fails, some other items may already have been written depending on ordered/unordered mode and execution state. Do not treat a multi-document `insertMany` as equivalent to a full transaction; if all items must succeed together, consider a transaction or a reconcilable workflow.

## 5. Upsert: create if absent, update if present

An **upsert** operation combines create and update:

~~~javascript
db.productSettings.updateOne(
  { _id: "t01:catalog" },
  {
    $set: { locale: "vi", updatedAt: new Date() },
    $setOnInsert: {
      createdAt: new Date(),
      schemaVersion: 1
    }
  },
  { upsert: true }
);
~~~

`$setOnInsert` is only applied when the upsert creates a new record. If the record already exists, `$set` modifies the corresponding fields. Under contention with multiple writers, a unique index/primary key and duplicate/retry handling are needed.

**Do not use upsert in place of create-only** if the business logic requires rejecting duplicate creations. Upsert can modify an existing resource when the caller thinks it is creating a new one. For a PUT-as-upsert API, explicitly document the contract: create when missing or return `404`, and whether `If-Match`/`If-None-Match` is required.

## 6. Read by ID and tenant scope

Reading a single record:

~~~javascript
db.products.findOne({
  _id: "p100",
  tenantId: "t01"
});
~~~

Reading only the required fields:

~~~javascript
db.products.findOne(
  { _id: "p100", tenantId: "t01" },
  {
    _id: 1,
    sku: 1,
    name: 1,
    priceMinor: 1,
    currency: 1,
    status: 1
  }
);
~~~

Projection reduces transmitted data and avoids returning unnecessary internal fields. However, a `tenantId` filter in a query does not by itself create an authorization mechanism; the tenant must come from an authenticated context and all query/write paths must enforce access rules. Whether to return `404` or `403` should be designed so as not to leak resources belonging to other tenants.

Reads from a replica or projection may lag behind recently written data; the API must clearly specify its read-after-write and consistency contract.

## 7. Reading lists: filter, sort, limit

~~~javascript
db.products.find(
  {
    tenantId: "t01",
    status: "ACTIVE"
  },
  {
    name: 1,
    sku: 1,
    priceMinor: 1,
    updatedAt: 1
  }
).sort({
  updatedAt: -1,
  _id: 1
}).limit(20);
~~~

A good query has:

1. **Filter** that is sufficiently selective and enforces access permissions.
2. **Index** supporting the filter/sort path.
3. **Projection** returning only needed fields.
4. **Limit/pagination** bounding payload and resource usage.
5. **Deterministic ordering** when multiple records share the same sort key.

With large datasets, filtering on an unindexed field can cause scanning many documents. Use `explain("executionStats")` in a test environment to observe keys/docs examined, plan, and sort. Fast queries on 100 records do not prove fast execution on tens of millions of records.

### 7.1. Offset and seek pagination

Offset:

~~~javascript
db.products.find({
  tenantId: "t01",
  status: "ACTIVE"
}).sort({
  updatedAt: -1, _id: 1
}).skip(10000).limit(20);
~~~

At deep pages, `skip` can increase work. Data changing between requests can also cause some records to be duplicated or skipped.

Seek/cursor pagination uses the last key from the previous page, ordered by `updatedAt DESC, _id ASC`:

~~~javascript
const lastUpdatedAt = ISODate("2026-11-14T07:30:00Z");
const lastId = "p100";

db.products.find({
  tenantId: "t01",
  status: "ACTIVE",
  $or: [
    { updatedAt: { $lt: lastUpdatedAt } },
    {
      updatedAt: lastUpdatedAt,
      _id: { $gt: lastId }
    }
  ]
}).sort({
  updatedAt: -1, _id: 1
}).limit(20);
~~~

The cursor should be bound to the tenant, query filter, and sort. If a document's `updatedAt` changes between two pages, seek pagination does not implicitly provide an immutable snapshot; clear rules for mutable data are needed.

## 8. Querying nested objects and arrays

Example document:

~~~javascript
{
  _id: "p200",
  tenantId: "t01",
  variants: [
    { sku: "P200-BLACK-M", color: "black", size: "M", stock: 4 },
    { sku: "P200-WHITE-L", color: "white", size: "L", stock: 0 }
  ]
}
~~~

If you need **the same variant** to be both black and have stock at least 2, use:

~~~javascript
db.products.find({
  tenantId: "t01",
  variants: {
    $elemMatch: {
      color: "black",
      stock: { $gte: 2 }
    }
  }
});
~~~

Two independent conditions `"variants.color": "black"` and `"variants.stock": {$gte:2}` can match across **two different elements**. Do not choose a query just because of shorter syntax while losing the semantics of the requirement.

## 9. Replace: providing the entire new record

`replaceOne` uses a replacement document to replace the document matching the filter:

~~~javascript
db.products.replaceOne(
  {
    _id: "p100",
    tenantId: "t01"
  },
  {
    _id: "p100",
    tenantId: "t01",
    sku: "MOUSE-01",
    name: "Wireless Mouse V2",
    priceMinor: NumberLong("2799"),
    currency: "USD",
    availableStock: 12,
    status: "ACTIVE",
    version: 2
  }
);
~~~

Compared to the earlier example, fields not included in the replacement such as `description`, `tags`, and `attributes` are removed from the replaced document. `_id` is an identifier that cannot be changed via replace.

**Replace is suitable when** the caller owns the entire state to write, such as syncing a complete snapshot from an authoritative source or wanting to strip fields that are no longer valid. **It is not suitable when** a form only edits name/price, or an older application version does not know about new fields that another application recently added.

## 10. Conditional replace to prevent lost updates

Suppose two admins read the product at `version=4` at the same time. Admin A edits the name, and Admin B edits the price on the stale snapshot. If both replace unconditionally, the later write can wipe out the earlier writer's change.

Use optimistic concurrency:

~~~javascript
const expectedVersion = 4;

const replacement = {
  _id: "p100",
  tenantId: "t01",
  sku: "MOUSE-01",
  name: "Wireless Mouse Pro",
  description: "Updated description",
  priceMinor: NumberLong("2799"),
  currency: "USD",
  availableStock: 12,
  tags: ["wireless", "mouse"],
  attributes: { color: "black", warrantyMonths: 12 },
  status: "ACTIVE",
  version: expectedVersion + 1,
  createdAt: ISODate("2026-11-14T08:00:00Z"),
  updatedAt: new Date()
};

const result = db.products.replaceOne(
  {
    _id: "p100",
    tenantId: "t01",
    version: expectedVersion
  },
  replacement
);

if (result.matchedCount === 0) {
  print("NOT_FOUND_OR_VERSION_CONFLICT");
}
~~~

One writer increments the version, causing the other writer using the old version not to match. The application should re-read/display the conflict or merge according to business rules, rather than replacing the stale snapshot by bumping `expectedVersion` to force an overwrite.

Every critical writer must honor the version; even a single legacy worker writing unconditionally can break this mechanism.

## 11. Partial update: changing a few fields with $set

When only changing name/price, use `updateOne` instead of replace:

~~~javascript
db.products.updateOne(
  {
    _id: "p100",
    tenantId: "t01"
  },
  {
    $set: {
      name: "Wireless Mouse Pro",
      priceMinor: NumberLong("3299"),
      updatedAt: new Date()
    }
  }
);
~~~

The fields `tags`, `description`, `attributes`, and `availableStock` are preserved. However, partial updates must also control which fields the caller is allowed to modify and whether a version check is required.

### 11.1. Nested fields and dot notation

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  {
    $set: {
      "attributes.color": "silver",
      "attributes.warrantyMonths": 24
    }
  }
);
~~~

The two dot-paths only modify their respective fields. If replaced with:

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  {
    $set: {
      attributes: { color: "silver" }
    }
  }
);
~~~

the entire `attributes` object is replaced by the new object, and `warrantyMonths` can disappear. **Document-level partial update does not mean nested objects are automatically deep-merged**.

### 11.2. $unset vs assigning null

~~~javascript
// Remove the field from the document.
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $unset: { description: "" } }
);

// Keep the field with a BSON null value.
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $set: { description: null } }
);
~~~

Missing and explicit null can behave differently in validation, business defaults, indexes, and queries. In MongoDB, the predicate `{field:null}` can also match missing fields; to separate them, use `$exists` or `$type` appropriately.

## 12. Common partial update operators

| Operator | Effect | Example |
|---|---|---|
| `$set` | Assign field value | Rename, change status |
| `$unset` | Remove field | Delete optional attribute |
| `$inc` | Add/subtract number | Counter, conditional stock |
| `$min` / `$max` | Replace only when smaller/larger | Track statistical bounds |
| `$mul` | Multiply number | Numeric scaling under controlled rules |
| `$addToSet` | Add element if equivalent value is absent | Deduplicated tags |
| `$push` | Append element, duplicates allowed | Ordered list |
| `$pull` | Remove matching elements | Delete tag |
| `$currentDate` | Set date/timestamp via DB mechanism | updatedAt |
| `$setOnInsert` | Write only when upsert creates record | Default createdAt |

### 12.1. $inc and races when incrementing counters

If two requests both read `viewCount=10` and both write 11, one view is lost in total. Use:

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  {
    $inc: { viewCount: 1 },
    $currentDate: { updatedAt: true }
  }
);
~~~

An `$inc` operation on a document uses the current value for the update. But if the client times out after the commit and retries, the counter can be incremented **twice**. You must distinguish **atomic increment** from **exactly-once event processing**; for metrics, deduplicate by event ID or accept bounded drift per contract.

### 12.2. Arrays: $addToSet, $push, and $pull

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $addToSet: { tags: "bluetooth" } }
);

db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $push: { tags: "bluetooth" } }
);

db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $pull: { tags: "mouse" } }
);
~~~

`$addToSet` only checks for equivalent elements within the array and does not replace all business uniqueness constraints. `$push` allows duplicate values. With unbounded growing arrays, documents can grow larger over time and incur update/index overhead; consider moving click/log histories to a separate collection when appropriate.

## 13. Partial update of an element in an array

For `p200`'s variants:

~~~javascript
db.products.updateOne(
  { _id: "p200", tenantId: "t01" },
  {
    $set: {
      "variants.$[v].stock": 6
    }
  },
  {
    arrayFilters: [
      { "v.sku": "P200-BLACK-M" }
    ]
  }
);
~~~

`arrayFilters` lets you select array elements by condition. If multiple elements share the same SKU, one filter may match multiple elements; uniqueness within the aggregate must be designed intentionally.

If this is a stock allocation operation during concurrent requests, using a fixed `$set stock=6` is the wrong approach. You need a condition `stock >= q` and an atomic decrement on the right element, along with an idempotency mechanism for the order intent. Do not equate array update syntax with a safe inventory transaction.

## 14. Conditional updates to protect invariants

Suppose a user wants to reserve 3 items, and `availableStock` must not become negative:

~~~javascript
const qty = 3;

const result = db.products.updateOne(
  {
    _id: "p100",
    tenantId: "t01",
    status: "ACTIVE",
    availableStock: { $gte: qty }
  },
  {
    $inc: {
      availableStock: -qty,
      version: 1
    },
    $currentDate: { updatedAt: true }
  }
);

if (result.matchedCount !== 1) {
  print("NOT_AVAILABLE_OR_NOT_FOUND");
}
~~~

Both the `availableStock >= qty` condition and the decrement occur in a single document operation, so concurrent requests cannot pass based on a stale snapshot and over-deduct available stock.

**However, this example alone is not enough to create a Reservation.** If decrementing Product succeeds and the process crashes before writing the Reservation, stock is held with no record to release it. A correct workflow requires a multi-document transaction or a state machine/saga with reconciliation as designed.

### 14.1. Version CAS when editing price

~~~javascript
const expectedVersion = 7;

const result = db.products.updateOne(
  {
    _id: "p100",
    tenantId: "t01",
    version: expectedVersion
  },
  {
    $set: { priceMinor: NumberLong("3499") },
    $inc: { version: 1 },
    $currentDate: { updatedAt: true }
  }
);

if (result.matchedCount === 0) {
  print("CONFLICT_OR_NOT_FOUND");
}
~~~

Version-based CAS prevents a stale writer from overwriting a newer price. On mismatch, re-read and decide whether to merge or return a conflict; do not blindly change `expectedVersion` to force the write.

## 15. updateOne vs updateMany differ in scope

`updateOne` modifies at most one matching document:

~~~javascript
db.products.updateOne(
  { _id: "p100", tenantId: "t01" },
  { $set: { status: "INACTIVE" } }
);
~~~

`updateMany` modifies multiple matching documents:

~~~javascript
db.products.updateMany(
  {
    tenantId: "t01",
    category: "Discontinued"
  },
  {
    $set: { status: "INACTIVE" },
    $currentDate: { updatedAt: true }
  }
);
~~~

Do not assume an `updateMany` across thousands of documents is an all-or-nothing transaction; if interrupted, a subset may already be updated. Large migrations need batching, checkpointing, and idempotent retries, while monitoring write load.

**Do not accidentally use an empty filter.** `updateMany({}, ...)` can update the entire collection; a bad filter variable caused by an application bug can have major consequences.

## 16. Understanding operation results: matched, modified, upserted

MongoDB reports metrics such as:

- `matchedCount`: number of documents matching the filter.
- `modifiedCount`: number of documents actually modified.
- `upsertedId`: ID of the created record if an upsert inserted a document.

A document already having `status="ACTIVE"` can match `$set status="ACTIVE"` without changing content, so `matchedCount=1` and `modifiedCount=0` can be a normal result.

When `matchedCount=0` with condition `version=7`, the record may not exist, belong to another tenant, or already have a higher version. The API must return an appropriate status without leaking out-of-scope resources.

If you need to read the document **immediately after an update in a coordinated way**, look at `findOneAndUpdate` with driver options to return the before/after state. Doing an update followed by a separate GET can be interleaved by another request, so the GET result is not necessarily the state produced by your own update.

## 17. Delete: removing one or multiple documents

Deleting one document by key and tenant:

~~~javascript
db.products.deleteOne({
  _id: "p102",
  tenantId: "t01"
});
~~~

`deletedCount` indicates how many documents were deleted. Calling it a second time can return `deletedCount=0`; the API contract must define whether this is an idempotent success or "not found".

Deleting by broad filter:

~~~javascript
// Illustrative only in a learning environment with recoverable data.
db.products.deleteMany({
  tenantId: "t01",
  status: "ARCHIVED"
});
~~~

Do not run `deleteMany({})` in a real environment unless you intentionally want to wipe the entire collection. Batch deletion requires verifying scope, backups, permissions, retention, pre/post counts, replication monitoring, and a plan for partial completion.

### 17.1. Conditional delete by version

~~~javascript
db.products.deleteOne({
  _id: "p100",
  tenantId: "t01",
  version: 8
});
~~~

If the product has already changed to version 9, the delete does not match; the application can return a conflict instead of deleting data someone else just edited. This condition is only useful if all critical write paths properly maintain the version.

## 18. Soft delete, hard delete, and historical references

**Hard delete** asks the database engine to remove the record. **Soft delete** keeps the record but sets a deactivated state:

~~~javascript
db.products.updateOne(
  {
    _id: "p100",
    tenantId: "t01",
    deletedAt: { $exists: false }
  },
  {
    $set: {
      status: "DELETED",
      deletedAt: new Date()
    },
    $inc: { version: 1 }
  }
);
~~~

Public queries must exclude DELETED records:

~~~javascript
db.products.find({
  tenantId: "t01",
  status: "ACTIVE",
  deletedAt: { $exists: false }
});
~~~

Benefits of soft delete: auditability, recoverability, preserving references from old Orders. Drawbacks: code must filter consistently, records still consume storage/index space, and a unique index may prevent creating a new SKU matching a deleted product's SKU.

If business rules require reusing SKUs after soft delete, a partial unique index or another policy may be needed; you must also resolve what happens if an old record is restored. Do not alter uniqueness constraints without first defining the business invariant.

**Do not hard-delete a product still referenced by historical Orders** if Orders lack snapshots and retention obligations apply. Deletion decisions must account for Orders, auditing, caches, search, backups, and retention.

## 19. TTL does not mean immediate logical deletion

Some NoSQL systems provide TTL to automatically expire session, cache, or log data.

MongoDB example:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

The TTL monitor does not guarantee a record is deleted at the exact microsecond `expiresAt` is reached. Therefore, session authentication APIs must still check expiration at usage time rather than relying solely on the document having disappeared.

Similarly, an expired Reservation must transition state and return quota via workflow; **TTL deletion of a Reservation does not automatically increment Product's availableStock**. TTL deletion in Cassandra/Redis/DynamoDB has different semantics and latency; consult each product's documentation.

## 20. CRUD and multi-document transactions

A "reserve 2 products" workflow may require:

~~~text
1. Decrement Product's availableStock
2. Create Reservation
3. Change Order to HELD
4. Write OutboxEvent
~~~

An atomic single-document update does not prove all four steps succeed together. If a crash happens between 1 and 2, stock may remain held without a Reservation.

Design approaches:

- **Multi-document transactions:** when supported by the database/topology, checking isolation and cost.
- **Reasonable aggregate root:** group what needs to be atomic within a small enough boundary.
- **Saga/state machine:** stateful steps with compensation and reconciliation.
- **Outbox/CDC:** synchronize projections after commit, replayable and event-deduplicated.
- **CAS/conditional updates:** reject competing writes based on stale state.

A conditional decrement prevents negative stock **but does not automatically guarantee idempotency**. If a request to decrement 2 commits and the response is lost, a retry can keep deducting 2 while stock remains. Achieving "execute an intent at most once" requires an idempotency key and a durable result record, typically within the same transaction protocol.

## 21. Read-after-write, replicas, and projections

In distributed systems, data may be replicated or indexed asynchronously. A successful write on the authoritative source is not guaranteed to be immediately visible across all replicas, caches, or search indexes.

Contracts must be set for each use case:

- After editing a Product's name and opening the detail page: must the user see it immediately?
- Search index lags by 2 seconds: can an INACTIVE product still appear?
- After DELETE, for how long might a stale cache still return data?
- If a client times out after a write, can commit status be determined by ID/version?
- If a regional replica fails, which source is used when strong correctness is required?

Do not use potentially lagging search/cache data as the source of truth for deducting stock or processing payments. APIs must explicitly define freshness guarantees and product-specific read/write concerns or consistency levels.

## 22. CRUD over HTTP: POST, GET, PUT, PATCH, and DELETE

HTTP method names do not map one-to-one with database command names.

| HTTP method | Common meaning | Possible implementation |
|---|---|---|
| `POST /products` | Create new resource | `insertOne` + uniqueness/idempotency |
| `GET /products/{id}` | Read resource | `findOne` + projection |
| `PUT /products/{id}` | Replace representation | Conditional `replaceOne`/upsert |
| `PATCH /products/{id}` | Modify part of representation | `updateOne` with allowlist |
| `DELETE /products/{id}` | Request deletion | `deleteOne` or soft delete |

### 22.1. PUT replaces the entire representation

~~~http
PUT /v1/products/p100
If-Match: "7"
Content-Type: application/json

{
  "sku": "MOUSE-01",
  "name": "Wireless Mouse Pro",
  "priceMinor": 3299,
  "currency": "USD",
  "status": "ACTIVE"
}
~~~

If the API defines PUT as replace, omitted fields can be removed or reset. Server-managed fields such as `tenantId`, `version`, and `createdAt` must be preserved/managed under a separate contract; never let clients replace the entire DB document directly. `If-Match` with ETag/version blocks stale snapshots and can return `412 Precondition Failed` on mismatch.

### 22.2. PATCH modifies only a subset

~~~http
PATCH /v1/products/p100
If-Match: "7"
Content-Type: application/merge-patch+json

{
  "name": "Wireless Mouse Pro"
}
~~~

JSON Merge Patch and JSON Patch have different semantics. For example, in Merge Patch, a member set to `null` can act as a directive to delete that member; in JSON Patch, deletion is typically a `remove` operation. The server must publish its media type/format clearly rather than leaving clients to guess what `null` means.

### 22.3. HTTP idempotency does not replace server logic

In HTTP semantics, PUT and DELETE are designed to be idempotent toward the desired state. Yet an implementation that increments `viewCount`, sends an email, or creates a payment attempt every time PUT/DELETE is called still creates duplicate side effects. Increment-style PATCH is also non-idempotent unless wrapped in an intent with a stable ID. Actual system behavior must be verified.

## 23. Redis: operations on keys, strings, and hashes

Redis does not have a document `replaceOne` like MongoDB; update semantics depend on the data structure.

Create a string key **only if it does not exist**:

~~~redis
SET product:t01:p100 "{\"name\":\"Wireless Mouse\",\"status\":\"ACTIVE\"}" NX
~~~

Read:

~~~redis
GET product:t01:p100
~~~

Replace the entire string value if the key currently exists:

~~~redis
SET product:t01:p100 "{\"name\":\"Wireless Mouse Pro\",\"status\":\"ACTIVE\"}" XX
~~~

The `SET` command replaces the entire string and does not merge JSON. Additionally, `SET` affects TTL depending on options; to preserve expiry, check `KEEPTTL` or the corresponding mechanism.

Redis hashes support field-level edits:

~~~redis
HSET product-hash:t01:p100 name "Wireless Mouse" status "ACTIVE"
HSET product-hash:t01:p100 name "Wireless Mouse Pro"
HGETALL product-hash:t01:p100
HDEL product-hash:t01:p100 status
DEL product-hash:t01:p100
~~~

A single Redis command is atomic within the executing server, but multi-command read–check–write sequences can still race. In Redis Cluster, multi-key operations are constrained by hash slots; when durability/failover is required, evaluate replication and persistence rather than syntax alone.

## 24. DynamoDB: PutItem vs UpdateItem

A DynamoDB table uses items with a partition key and optional sort key. APIs serve distinct roles:

| API | Meaning and limitations |
|---|---|
| `PutItem` | Writes the full item; replaces old item with same key unless conditioned |
| `GetItem` | Reads by primary key; consistency depends on read mode |
| `Query` | Filters by appropriate key/index |
| `UpdateItem` | Modifies attributes, conditionally with SET/REMOVE/ADD... |
| `DeleteItem` | Deletes by key; supports conditions |
| `Scan` | Broad traversal; requires cost control |

Create-only via condition (pseudocode, not a full SDK request):

~~~text
PutItem(
  TableName = "Products",
  Item = {
    PK: "TENANT#t01",
    SK: "PRODUCT#p100",
    name: "Wireless Mouse"
  },
  ConditionExpression = "attribute_not_exists(PK)"
)
~~~

Updating an attribute with version check (pseudocode):

~~~text
UpdateItem(
  Key = { PK:"TENANT#t01", SK:"PRODUCT#p100" },
  ConditionExpression = "version = :expected",
  UpdateExpression = "SET #name = :name, version = version + :one",
  ExpressionAttributeNames = { "#name": "name" },
  ExpressionAttributeValues = { ... }
)
~~~

`PutItem` without a condition can overwrite an existing item and drop old attributes absent from the new item. `UpdateItem` without an existence condition can create an item containing only the key and updated fields per API semantics. For multi-item transactions, refer to `TransactWriteItems` and its specific limits. DynamoDB TTL is an asynchronous cleanup mechanism, not exact business expiration.

## 25. Cassandra: upsert-style INSERT and UPDATE

Cassandra organizes rows by partition key and clustering columns:

~~~sql
CREATE TABLE products_by_tenant (
    tenant_id text,
    product_id text,
    name text,
    price_minor bigint,
    status text,
    version int,
    PRIMARY KEY ((tenant_id), product_id)
);
~~~

Reading along the key path:

~~~sql
SELECT product_id, name, price_minor, status
FROM products_by_tenant
WHERE tenant_id = 't01'
  AND product_id = 'p100';
~~~

Writing:

~~~sql
INSERT INTO products_by_tenant
(tenant_id, product_id, name, price_minor, status, version)
VALUES ('t01', 'p100', 'Wireless Mouse', 2999, 'ACTIVE', 1);
~~~

In Cassandra, `INSERT` generally has upsert semantics by primary key; it does not fail on duplicates by default like `insertOne` in MongoDB. For create-only behavior, use the conditional form:

~~~sql
INSERT INTO products_by_tenant
(tenant_id, product_id, name, price_minor, status, version)
VALUES ('t01', 'p101', 'Keyboard', 8999, 'ACTIVE', 1)
IF NOT EXISTS;
~~~

Partial column update:

~~~sql
UPDATE products_by_tenant
SET name = 'Wireless Mouse Pro'
WHERE tenant_id = 't01'
  AND product_id = 'p100';
~~~

Key differences from MongoDB:

- No full-document replacement equivalent to `replaceOne`.
- `UPDATE` can also create row data by key if the row does not yet exist.
- `DELETE` creates tombstones in the LSM storage model; compaction/repair must be understood.
- Queries follow the designed keys/partitions rather than arbitrary JOINs or filtering on any field.
- Conditional writes/LWT have specific scope and cost; do not assume cluster-wide multi-partition transactions.
- TTL and tombstones affect operational and query cost.

## 26. When to choose replace, partial update, upsert, and delete?

| Scenario | Recommended choice | Reason |
|---|---|---|
| Receiving a complete snapshot from an authoritative source | Conditional replace | Explicitly defines the entire state |
| Form only edits the name | Partial `$set` | Avoids losing other fields |
| Adding a unique tag | `$addToSet` or equivalent | Matches set semantics |
| Incrementing view count | Atomic increment | Avoids read–set lost updates |
| Deducting available stock | Conditional decrement | Prevents negative values |
| Creating uniquely by SKU | Insert + unique constraint | Prevents overwriting on collision |
| Syncing projections from versioned events | Upsert/conditional write | Replayable and guards against out-of-order events |
| Removing expired data per retention | TTL/hard delete when appropriate | Controls lifecycle |
| Discontinuing sales while keeping historical Orders | Soft delete/status | Preserves audit and references |
| Replacing entire product from an older UI version | Usually avoid | Easily drops unfamiliar new fields |

Core rule: **Replace when the writer truly knows and owns the entire state; partially update when only changing a subset.** Under concurrent writes, both require conditions/versions/idempotency if required by the business logic.

## 27. Practicing a product lifecycle

On the `nosql_crud_lab` database:

1. **Create:** insert `p300` with tenant, SKU, price, status, and version; retry inserting the same ID and the same SKU with a different ID to observe uniqueness.
2. **Read:** read by ID/tenant, use projection, filter ACTIVE and sort, inspect the query plan with indexes.
3. **Replace:** back up the original in the practice environment; replace `p300` intentionally omitting `tags`, then read it back to see the dropped field.
4. **Partial:** change `attributes.color` via dot path; add a tag via `$addToSet`; increment `viewCount` via `$inc`; remove optional `description` via `$unset`.
5. **Delete:** soft-delete a product, verify it no longer appears in ACTIVE queries; hard-delete by exact key, then call delete again and observe `deletedCount`.

Example partial updates:

~~~javascript
db.products.updateOne(
  { _id: "p300", tenantId: "t01" },
  { $set: { "attributes.color": "blue" } }
);

db.products.updateOne(
  { _id: "p300", tenantId: "t01" },
  { $addToSet: { tags: "featured" } }
);

db.products.updateOne(
  { _id: "p300", tenantId: "t01" },
  { $inc: { viewCount: 1 } }
);

db.products.updateOne(
  { _id: "p300", tenantId: "t01" },
  { $unset: { description: "" } }
);
~~~

Explain the difference between `$set` on a nested path and `$set` on the entire `attributes` object.

## 28. Concurrency and retry experiments

### 28.1. Two admins editing concurrently

1. Create product `p400` with `version=1`.
2. Both clients read version 1.
3. Client A updates the name via CAS and increments the version.
4. Client B attempts to replace the stale snapshot with condition `version=1`.
5. Verify that only one operation wins and A's data is not overwritten.
6. Write out how Client B handles the conflict by re-reading/merging.

### 28.2. One hundred requests competing for 10 items

Simulate 100 concurrent requests, each decrementing `availableStock` by 1 from a pool of 10 items:

~~~text
for each request i = 1..100 concurrently:
  updateOne(
    filter: {
      productId: "p400",
      availableStock: { $gte: 1 }
    },
    update: {
      $inc: { availableStock: -1 }
    }
  )

assert availableStock >= 0
assert successfulDecrements <= 10
~~~

This tests counter safety, not "each intent is written once". If the same request retries when a response is lost, preventing double allocation requires storing a business ID/Reservation in an appropriate consistency mechanism.

### 28.3. Retrying create after a lost response

Send a request to create `p401` with a fixed ID, simulate server commit followed by lost response, and resend the same ID/payload. The API must return the previous result or a properly classified conflict instead of creating a new `p402`. Sending the same idempotency key with a different payload must be rejected.

### 28.4. Concurrent delete and update

Client A reads product version 3; Client B soft-deletes and increments to version 4; Client A tries to update the price with filter `status=ACTIVE, version=3`. A must fail the condition rather than accidentally reviving the deleted product.

## 29. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Replacing when only editing one field | Loss of other fields | Partial update |
| Unconditional update from a stale snapshot | Lost update | CAS/version |
| `$set` on entire nested object | Removes unsubmitted subfields | Dot-path |
| `$push` when unique tags are wanted | Duplicate values | `$addToSet` + business rule |
| Querying arrays with independent conditions | Matches across different elements | `$elemMatch` |
| GET then SET for a counter | Lost concurrent updates | `$inc` or atomic operation |
| Retrying decrement without a business key | Multiple deductions | Idempotency + durable state |
| Upsert in create-only flows | Overwrites existing data | Insert + uniqueness |
| Interpreting `modifiedCount=0` as not found | Confuses no-op | Check `matchedCount` |
| `deleteMany` missing tenant condition | Broad accidental deletion | Guarded allowlist/filter |
| Treating TTL as a business timer | Wrong expiry or unreturned quota | Conditional state transition |
| Old client PUT replacing newer DB document | Drops newer schema fields | Writer compatibility |
| Testing CRUD only sequentially | Misses races and hot keys | Concurrent/failure tests |

## 30. Monitoring CRUD in operations

| Group | Metrics |
|---|---|
| Create | Duplicate key, conflict, idempotency reuse, p95 |
| Read | p50/p95/p99, docs examined, index usage, bytes returned |
| Replace | Version conflict, payload size, field loss |
| Partial update | Matched/modified ratio, CAS retries, hot key, timeout |
| Delete | Soft/hard delete count, retention, propagation lag |
| Replication | Read freshness, replica lag, unknown commit |
| Projection | Search/cache lag, stale data, replay backlog |
| Resources | CPU/RAM/disk I/O, index size, connection pool |

Do not log sensitive information verbatim when unnecessary; use correlation IDs, error codes, tenant scope, and least privilege. Measure both offered load and achieved throughput; a system that rejects every operation to stay safe is not a useful system.

## 31. Self-check questions

1. How do replace and partial update differ in preserving fields that are not sent?
2. Why can a replacement not change an existing `_id`?
3. How does upsert differ from create-only insert?
4. Is `matchedCount=1, modifiedCount=0` necessarily an error?
5. Does query projection replace authorization?
6. What do deterministic sort and cursor pagination help with, and do they guarantee a snapshot?
7. When must `$elemMatch` be used on an array of objects?
8. How do the consequences of `$set` on a nested path differ from `$set` on the whole object?
9. How does `$unset` differ from assigning `null`?
10. Why does `$inc` reduce races but not prevent double counting on retry?
11. What kind of contention does version-based CAS solve?
12. Why is `updateMany` not implicitly a full transaction?
13. How do soft delete and hard delete differ in retention and recovery?
14. Does TTL perform deletion at the exact moment of expiration?
15. How do DynamoDB `PutItem` and MongoDB `insertOne` differ if the key already exists?
16. What upsert characteristics do Cassandra `INSERT`/`UPDATE` have?
17. How does Redis string `SET` differ from hash field `HSET`?
18. How must HTTP PUT and PATCH define missing/null fields?
19. Why is an atomic Product update insufficient for an Order/Reservation workflow?
20. After a commit with a lost response, how do you avoid creating extra records or double-deducting?

## 32. Conclusion

CRUD in NoSQL is **how you express the intent to change data**, not just five driver commands. Create needs uniqueness and idempotency; Read needs access patterns, indexes, projection, and security; Replace needs complete snapshots and version control; Partial update needs the right operators/paths along with invariant-protecting conditions; Delete needs data lifecycle policies and reference handling.

The key takeaway is that **an atomic operation on a single key/document does not automatically make a multi-entity workflow atomic**. When dealing with multiple writers, retries, inventory, payments, caches, and replicas, you must choose transactions, CAS, idempotency, state machines, or reconciliation workflows based on real requirements. A solid CRUD design does not merely execute queries—it prevents **dropping fields during replacement, losing updates under contention, duplicating effects on retry, and deleting out of scope**.
