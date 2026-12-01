# Soft Deletes, Inactive States, and Exclusion Queries in NoSQL

A discontinued product, a temporarily suspended account, and a record a user requested to delete may all **stop appearing on certain screens**, yet their meanings and lifecycles differ. If a NoSQL design only has a single delete command or an `active` flag, the system can easily end up losing historical records, leaking deleted items through another API, or restoring records after their identifiers have already been reused.

**Soft delete** is a technique that keeps a record physically while marking it **logically deleted**. **Inactive states** (*inactive, disabled, retired*) indicate that an entity still exists yet cannot be used in certain business operations. **Exclusion queries** are the rules ensuring those records do not slip into inappropriate result sets.

This lesson progresses from state modeling, MongoDB queries, indexes, and unique constraints to restoration, purging, replica synchronization, and testing. The focus is on the **NoSQL data lifecycle**, not just `$set` or `deleteOne` syntax.

## 1. Distinguishing hiding, deactivating, soft deleting, and physical deletion

| Action | Meaning | Physical data | Appropriate access paths |
| --- | --- | --- | --- |
| **Hide / unpublish** | Not public, still in editorial workflow | Preserved | Editors, admins |
| **Deactivate** | No longer usable for new actions, still a valid entity | Preserved | Admins, history, can be reactivated |
| **Suspend** | Blocks a set of behaviors due to policy or risk | Preserved | Admins and dedicated review workflows |
| **Archive** | Moved out of the frequently used dataset | Preserved or moved to archival tier | Authorized historical queries |
| **Soft delete** | Treated as removed from the normal data space | Kept under controlled retention | Restore, audit, purge cleanup |
| **Hard delete / purge** | Removes the record from the active store | No longer present at that location | Only audit trails or copies per separate policy |

Example product management application:

- **ACTIVE:** product on sale, discoverable in the catalog.
- **INACTIVE:** discontinued from sale yet still manageable; new orders cannot be placed.
- **SOFT_DELETED:** logically deleted, excluded from standard operational APIs.
- **PURGED:** physically erased after the retention period and required checks.

An **INACTIVE product is not a deleted product**. It may still reserve its SKU and be reactivated later, whereas a soft-deleted product may begin releasing its identifiers or purging sensitive details.

### Illustrative lifecycle diagram

~~~mermaid
flowchart LR
    A[ACTIVE] -->|Pause| B[INACTIVE]
    B -->|Reactivate| A
    A -->|Soft delete| C[SOFT_DELETED]
    B -->|Soft delete| C
    C -->|Valid restore| A
    C -->|Retention elapsed, eligible| D[PURGED]
~~~

This diagram is an **example contract**, not a universal rule across all systems. Some businesses restore to the pre-deletion state; some disallow restoration once an account is revoked for security reasons; some require approval before purging.

## 2. Hard delete versus soft delete in a document database

### Physical deletion

~~~javascript
db.products.deleteOne({
  _id: "product-101",
  tenantId: "tenant-a"
});
~~~

If the operation succeeds, the document is gone from the active collection. Other documents referencing `product-101` are not automatically updated or deleted simply because they have a field named `productId`. Recoverability depends on backups, event history, and retention rules.

**Hard delete is appropriate** when data is genuinely permitted to be erased, no recovery from the live record is needed, and related entities have been handled.

### Soft delete

~~~json
{
  "_id": "product-101",
  "tenantId": "tenant-a",
  "name": "Helmet A",
  "businessStatus": "ACTIVE",
  "isDeleted": true,
  "deletedAt": "2026-11-14T08:00:00Z",
  "deletedBy": "admin-07",
  "version": 6
}
~~~

The document remains stored yet **must not appear** in queries meant only for active records. Note that `deletedAt` is shown as a string in the JSON illustration; in MongoDB storage, use **BSON Date**.

**Benefits:** allows undoing accidental deletes, retains change trails, defers physical deletion until eligible, and supports valid historical reporting.

**Costs:** every access path must respect deletion status; indexes and unique keys must account for deleted records; caches/search/read models must synchronize; records continue consuming storage until purged.

Soft delete is not a universal substitute for hard delete. When permanent data erasure is required, setting `isDeleted:true` **does not prove the requirement has been fulfilled**.

## 3. State modeling: one field or multiple dimensions?

### 3.1. Minimal deletion flag

~~~json
{
  "_id": "p1",
  "isDeleted": false
}
~~~

This only expresses "whether logically deleted." It does not tell you whether `p1` is currently on sale or paused.

### 3.2. Single combined status field

~~~json
{
  "_id": "p1",
  "lifecycleState": "INACTIVE"
}
~~~

Possible values might be `ACTIVE`, `INACTIVE`, `SOFT_DELETED`. The advantage is mutually exclusive states; the drawback is needing to store the **pre-deletion state** for accurate restoration, and a single field quickly gets overloaded once independent dimensions like visibility, moderation, or fulfillment exist.

### 3.3. Separating business status from deletion status

In this lesson, we choose two fields:

~~~json
{
  "_id": "p1",
  "tenantId": "tenant-a",
  "businessStatus": "INACTIVE",
  "isDeleted": false,
  "version": 3
}
~~~

- `businessStatus`: `ACTIVE` or `INACTIVE` in this illustrative scenario.
- `isDeleted`: `true` or `false`, stating solely whether the record is soft-deleted.
- `version`: version number protecting against concurrent updates.
- Upon deletion, add `deletedAt`, `deletedBy`, `deleteReason`, and optionally `purgeAfter` per policy.

These two dimensions answer:

| businessStatus | isDeleted | Meaning |
| --- | --- | --- |
| ACTIVE | false | Currently active and in use |
| INACTIVE | false | Still valid yet paused from active use |
| ACTIVE | true | Soft-deleted; state prior to deletion was ACTIVE |
| INACTIVE | true | Soft-deleted; state prior to deletion was INACTIVE |

Using two fields can produce inconsistent combinations if services write arbitrarily. Enforce a **schema contract**, validators, and standardized state-transition operations.

### 3.4. Invariant rules

Example rule set:

1. `isDeleted` is always a boolean, never omitted on new documents.
2. `isDeleted:true` must have a valid `deletedAt`.
3. `isDeleted:false` must not carry an active `purgeAfter`.
4. `businessStatus` belongs strictly to the defined enum set.
5. Normal mutation operations must reject records with `isDeleted:true`.
6. Each state change increments `version` to prevent writes from stale copies.
7. In multi-tenant systems, all queries and mutations must preserve tenant scope.

Equivalent rules can be implemented with an enum state instead of a boolean, provided semantics are applied consistently.

## 4. Inactive status is an independent business concept

Examples:

| Data type | What inactive may mean | Why retain it? |
| --- | --- | --- |
| Product | Not available for new sales | Historical orders, reports, reactivation |
| Account | Cannot log in | Audits, request handling, preventing identifier reuse |
| Configuration | Version no longer active | Diff reconciliation, deployment rollback |
| Device | Temporarily offline | Telemetry history, maintenance records |
| Document | Unpublished from public view | Editing, content review |

An old `lastActiveAt` timestamp **does not automatically imply** `businessStatus:"INACTIVE"`. Automatic deactivation requires an explicit **state-transition policy** and audit event.

When a product is merely paused from sale, keeping `isDeleted:false` also keeps **its SKU protected**, preventing accidental reassignment of an active identifier.

## 5. Exclusion queries must fit each read path

Suppose three documents exist:

~~~json
{ "_id": "p1", "businessStatus": "ACTIVE", "isDeleted": false }
~~~

~~~json
{ "_id": "p2", "businessStatus": "INACTIVE", "isDeleted": false }
~~~

~~~json
{ "_id": "p3", "businessStatus": "ACTIVE", "isDeleted": true }
~~~

The **on-sale** catalog page requires both conditions:

~~~javascript
db.products.find({
  isDeleted: false,
  businessStatus: "ACTIVE"
});
~~~

Only `p1` qualifies. Filtering `isDeleted:false` without checking status lets `p2` appear even though it is paused. Filtering only on status lets `p3` slip into the catalog even though it is soft-deleted.

### 5.1. $ne:true is not equivalent to isDeleted:false

Consider legacy data:

~~~json
{ "_id": "a", "isDeleted": false }
~~~

~~~json
{ "_id": "b", "isDeleted": true }
~~~

~~~json
{ "_id": "c" }
~~~

In MongoDB:

~~~javascript
// Matches only explicit boolean false.
db.products.find({ isDeleted: false });

// Also includes documents missing the isDeleted field.
db.products.find({ isDeleted: { $ne: true } });
~~~

- `false` matches **a**.
- `$ne:true` matches **a and c**.

If `c` came from an older schema, whether it counts as "not deleted" **must be decided through a migration policy**, never by an accidental negation operator. Similarly, `{deletedAt:null}` in MongoDB matches both explicit `null` **and missing fields**, whereas `{deletedAt:{$exists:false}}` matches only missing fields.

This lesson follows the **strict `isDeleted:false`** convention. Legacy records must be backfilled and writers constrained so every new record has a valid boolean field.

### 5.2. Each purpose has its own predicate

| Read path | Typical predicate |
| --- | --- |
| Live catalog | `tenantId + isDeleted:false + businessStatus:"ACTIVE"` |
| Admin list of non-deleted items | `tenantId + isDeleted:false` |
| Paused products | `tenantId + isDeleted:false + businessStatus:"INACTIVE"` |
| Trash / restore view | `tenantId + isDeleted:true` with appropriate permissions |
| Public single-product lookup by ID | `_id + tenantId + isDeleted:false + businessStatus:"ACTIVE"` |
| Historical orders | Driven by committed transaction data; do not drop orders just because source product was deleted |

Never expose a public `includeDeleted=true` query parameter to arbitrary clients. Endpoints viewing or acting on deleted records should be **separated by role and authorization**.

### 5.3. Tenant isolation and soft delete are distinct boundaries

~~~javascript
db.products.findOne({
  _id: "p1",
  tenantId: "tenant-a",
  isDeleted: false
});
~~~

Filtering `tenantId` prevents cross-tenant reads; filtering `isDeleted` prevents reading deleted records. **Neither condition replaces authentication or authorization.** `tenantId` must come from a trusted access context, never solely from an arbitrary caller-supplied query parameter.

## 6. Indexes supporting exclusion queries

Frequent query:

~~~javascript
db.products.find({
  tenantId: "tenant-a",
  isDeleted: false,
  businessStatus: "ACTIVE"
})
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

A **candidate compound index**:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  isDeleted: 1,
  businessStatus: 1,
  createdAt: -1,
  _id: -1
});
~~~

Equality filter fields precede the two sort fields. However, whether the optimizer actually selects the index depends on statistics, planner choices, selectivity, and database configuration.

### 6.1. Partial indexes

MongoDB supports **partial indexes** containing only documents matching a filter predicate:

~~~javascript
db.products.createIndex(
  {
    tenantId: 1,
    businessStatus: 1,
    createdAt: -1,
    _id: -1
  },
  {
    partialFilterExpression: {
      isDeleted: false
    }
  }
);
~~~

When a document transitions from `false` to `true`, its index entries update accordingly. Yet an **index does not automatically inject filter predicates into queries**. Application queries still must include `isDeleted:false`. If a query fails to guarantee it only targets non-deleted documents, the optimizer cannot safely use the partial index to return complete results.

Admin trash views may need their own index if deleted records accumulate in large numbers. Never optimize only the public catalog path and leave restore/admin jobs scanning millions of documents.

### 6.2. Unique indexes and identifier reuse after deletion

Suppose `normalizedSku` must be unique **per tenant among non-deleted products**, including `INACTIVE` ones:

~~~javascript
db.products.createIndex(
  { tenantId: 1, normalizedSku: 1 },
  {
    unique: true,
    partialFilterExpression: { isDeleted: false }
  }
);
~~~

| Record | Rule |
| --- | --- |
| tenant-a / sku-bike / false | Allowed if no duplicate `false` record exists |
| tenant-a / sku-bike / false again | Rejected |
| tenant-a / sku-bike / true | Can coexist with the same SKU |
| tenant-b / sku-bike / false | Allowed because it belongs to another tenant |

**Crucial consequence:** once a product is soft-deleted, its SKU can be claimed by a new product. Later, restoring the old product will be **rejected** by the unique index because the SKU is already taken.

If business rules demand **SKUs never be reused**, do not use a partial unique index under that policy. Instead, enforce a tenant-wide unique index, an identifier registry, code-reserving tombstones, or aliasing rules per requirements.

## 7. MongoDB hands-on: datasets with active, inactive, and deleted records

Use `mongosh` with a dedicated practice database `nosql_soft_delete_lab`. The sample data is hypothetical and does not represent a real store.

> The seed script **drops the `products` collection inside the practice database** to start from a known state. Never run it against a collection holding data you want to keep.

~~~javascript
const lab = db.getSiblingDB("nosql_soft_delete_lab");

lab.products.drop();

lab.products.insertMany([
  {
    _id: "p1",
    tenantId: "tenant-a",
    normalizedSku: "sku-bike",
    name: "Bicycle A",
    businessStatus: "ACTIVE",
    isDeleted: false,
    createdAt: new Date("2026-11-01T08:00:00Z"),
    version: 1
  },
  {
    _id: "p2",
    tenantId: "tenant-a",
    normalizedSku: "sku-helmet",
    name: "Helmet B",
    businessStatus: "INACTIVE",
    isDeleted: false,
    createdAt: new Date("2026-11-02T08:00:00Z"),
    version: 1
  },
  {
    _id: "p3",
    tenantId: "tenant-a",
    normalizedSku: "sku-scooter",
    name: "Scooter C (deleted)",
    businessStatus: "ACTIVE",
    isDeleted: true,
    deletedAt: new Date("2026-11-10T08:00:00Z"),
    deletedBy: "admin-1",
    createdAt: new Date("2026-10-15T08:00:00Z"),
    version: 2
  },
  {
    _id: "p4",
    tenantId: "tenant-b",
    normalizedSku: "sku-bike",
    name: "Bicycle D",
    businessStatus: "ACTIVE",
    isDeleted: false,
    createdAt: new Date("2026-11-03T08:00:00Z"),
    version: 1
  },
  {
    _id: "p5",
    tenantId: "tenant-a",
    normalizedSku: "sku-scooter",
    name: "Scooter E (reused SKU)",
    businessStatus: "ACTIVE",
    isDeleted: false,
    createdAt: new Date("2026-11-11T08:00:00Z"),
    version: 1
  }
]);

lab.products.createIndex({
  tenantId: 1,
  isDeleted: 1,
  businessStatus: 1,
  createdAt: -1,
  _id: -1
});

lab.products.createIndex(
  { tenantId: 1, normalizedSku: 1 },
  {
    unique: true,
    partialFilterExpression: { isDeleted: false }
  }
);
~~~

The dataset contains **5 physical documents**, yet not all 5 belong in the public catalog.

### 7.1. Catalog query

~~~javascript
lab.products.find(
  {
    tenantId: "tenant-a",
    isDeleted: false,
    businessStatus: "ACTIVE"
  },
  {
    _id: 1,
    name: 1,
    normalizedSku: 1,
    createdAt: 1
  }
)
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .toArray();
~~~

Before running subsequent updates, expected results are **p5 then p1**. `p2` is excluded because it is `INACTIVE`; `p3` because it is soft-deleted; `p4` because it belongs to `tenant-b`.

### 7.2. Admin and trash queries

~~~javascript
// All non-deleted products for tenant-a.
lab.products.find({
  tenantId: "tenant-a",
  isDeleted: false
}).toArray();

// Currently inactive products.
lab.products.find({
  tenantId: "tenant-a",
  isDeleted: false,
  businessStatus: "INACTIVE"
}).toArray();

// Trash: use only in authorized admin paths.
lab.products.find({
  tenantId: "tenant-a",
  isDeleted: true
}).toArray();
~~~

| Query | Expected IDs |
| --- | --- |
| Non-deleted | p1, p2, p5 |
| Non-deleted and INACTIVE | p2 |
| Soft-deleted | p3 |

### 7.3. Counts and lists must share the same predicate

~~~javascript
lab.products.countDocuments({
  tenantId: "tenant-a",
  isDeleted: false,
  businessStatus: "ACTIVE"
});
~~~

If the UI displays 2 products while the "Total" badge shows 3 because the count function filtered only `isDeleted:false`, that is a **query contract bug**. Lists, counts, exports, and pagination must align on the same predicate.

## 8. Deactivating and reactivating

Deactivate product `p1`:

~~~javascript
const deactivateResult = lab.products.updateOne(
  {
    _id: "p1",
    tenantId: "tenant-a",
    isDeleted: false,
    businessStatus: "ACTIVE",
    version: 1
  },
  {
    $set: {
      businessStatus: "INACTIVE",
      inactivatedAt: new Date()
    },
    $inc: { version: 1 }
  }
);

printjson(deactivateResult);
~~~

The record stays **`isDeleted:false`**. The partial unique index continues reserving `sku-bike`, preventing another product in the same tenant from claiming it while `p1` is paused.

Reactivate after validating business preconditions:

~~~javascript
lab.products.updateOne(
  {
    _id: "p1",
    tenantId: "tenant-a",
    isDeleted: false,
    businessStatus: "INACTIVE",
    version: 2
  },
  {
    $set: { businessStatus: "ACTIVE" },
    $unset: { inactivatedAt: "" },
    $inc: { version: 1 }
  }
);
~~~

When executed in sequence, `p1` returns to `ACTIVE` at **version 3**. `matchedCount = 0` signals the condition failed—due to a version conflict, wrong ID, wrong tenant, or prior deletion. Applications must handle this explicitly instead of silently reporting success.

## 9. Conditional soft deletes and metadata

A soft-delete operation should guard on tenant, current state, and version:

~~~javascript
const now = new Date();
const retentionDays = 30;
const purgeAfter = new Date(
  now.getTime() + retentionDays * 24 * 60 * 60 * 1000
);

const deleteResult = lab.products.updateOne(
  {
    _id: "p1",
    tenantId: "tenant-a",
    isDeleted: false,
    version: 3
  },
  {
    $set: {
      isDeleted: true,
      deletedAt: now,
      deletedBy: "admin-07",
      deleteReason: "Duplicate listing",
      purgeAfter
    },
    $inc: { version: 1 }
  }
);

printjson(deleteResult);
~~~

If `p1` is at version 3 and not yet deleted, it transitions to deleted at version 4. Thereafter `p1` is excluded from `isDeleted:false` queries.

Each metadata field has a distinct role:

| Field | Purpose |
| --- | --- |
| `deletedAt` | Logical deletion timestamp per convention |
| `deletedBy` | Actor who performed the deletion |
| `deleteReason` | Reason for administrative traceability |
| `purgeAfter` | Scheduled eligibility timestamp for physical purge |
| `version` | Prevents updates from stale copies |
| `deleteOperationId` (if needed) | Distinguishes delete requests and supports idempotency |

`purgeAfter` does not promise physical erasure at that exact instant. Nor does inline document metadata **automatically replace** a tamper-evident audit log when strict auditing is required.

### 9.1. Writes arriving after deletion

A lagging pricing worker must not modify a deleted record:

~~~javascript
lab.products.updateOne(
  {
    _id: "p1",
    tenantId: "tenant-a",
    isDeleted: false
  },
  {
    $set: { price: 150000 }
  }
);
~~~

Once `p1` is deleted, this update matches nothing. Never enable `upsert:true` casually on such update paths: a stale writer could accidentally **recreate the record** under the same ID after deletion.

### 9.2. Idempotency when requests are retried

Filtering `isDeleted:false` prevents applying the soft delete twice, yet a retry sees `matchedCount = 0`. To fulfill a "delete once, safe to retry" API contract, store `deleteOperationId`, look up current state, and confirm retries matching the same operation ID rather than assuming every `0` match means success.

## 10. Restoration: checking version, identifiers, and deadlines

A bare `$set:{isDeleted:false}` command is insufficient because it might:

- Restore another tenant's record.
- Restore past the allowed recovery window.
- Overwrite newer changes.
- Forget to remove `purgeAfter`, causing TTL to physically delete it post-restore.
- Collide on SKU or another business key.
- Restore an entity whose child links and dependencies were already purged.

A conditional restore operation:

~~~javascript
const restoreResult = lab.products.updateOne(
  {
    _id: "p1",
    tenantId: "tenant-a",
    isDeleted: true,
    version: 4
  },
  {
    $set: { isDeleted: false },
    $unset: {
      deletedAt: "",
      deletedBy: "",
      deleteReason: "",
      purgeAfter: ""
    },
    $inc: { version: 1 }
  }
);

printjson(restoreResult);
~~~

This example assumes policy allows restoration and `p1` was just deleted in section 9. In production, deadline and permission checks must be **enforced reliably at execution time**, not solely in the UI.

### 10.1. Partial unique indexes can block restoration

In the seed dataset:

~~~text
p3: tenant-a / sku-scooter / isDeleted=true
p5: tenant-a / sku-scooter / isDeleted=false
~~~

Attempting to restore `p3` moves it back into `isDeleted:false`, so the **partial unique index** rejects it because `p5` now owns that SKU. That is uniqueness protection working as designed, not an error to bypass.

Valid resolution policies include:

1. Reject restoration and require manual resolution.
2. Rename the old record's SKU before restoring.
3. Merge entities if business rules permit.
4. Design upfront never to reuse deleted SKUs if restoring old codes is important.

Never disable a unique index to force-restore a conflicting record and leave two live entities sharing the same identifier.

### 10.2. Restore to ACTIVE or INACTIVE?

If the record was `INACTIVE` prior to deletion, restoring directly to `ACTIVE` can accidentally put it back on sale. Two options:

- **Preserve `businessStatus`** across deletion and restoration to return to its prior state.
- Store `previousBusinessStatus` and apply an explicit rule on restore.

Either way, validate current invariants: is the product still eligible for sale, is the tenant active, and do referenced documents still exist?

## 11. Soft delete must be enforced across all query paths

A properly filtered catalog API can still leak deleted records through other paths:

- `GET /products/{id}` looking up by `_id` while forgetting `isDeleted`.
- Search/autocomplete reading an un-updated index.
- Featured lists or recommendations serving cached copies.
- Aggregations with `$lookup` joining deleted records.
- Caches returning objects stored prior to deletion.
- Reports or exports using different predicates from APIs.
- Graph traversals walking through deleted nodes.
- Totals and pagination computed before filtering.

### 11.1. Filter before aggregating

~~~javascript
lab.products.aggregate([
  {
    $match: {
      tenantId: "tenant-a",
      isDeleted: false,
      businessStatus: "ACTIVE"
    }
  },
  {
    $group: {
      _id: "$businessStatus",
      count: { $sum: 1 }
    }
  }
]).toArray();
~~~

If a pipeline uses `$lookup` into another collection, filters on the outer collection **do not automatically filter the joined collection**. For example, a post may still be public while its author is suspended: define whether the post should be hidden and apply that filter in the appropriate pipeline stage.

### 11.2. Preserving accurate business history

Paid orders should store snapshots of SKU, name, and price at purchase time per business needs. If the source product is later soft-deleted, **valid historical orders must not be dropped** from revenue reports. Conversely, new-order UIs must never allow selecting a soft-deleted product merely because an old order still references it.

**"Current" and "historical" read paths require distinct contracts.**

### 11.3. Default repository layer

Data access methods can be separated clearly:

~~~text
findVisibleProduct(tenantId, productId)
  -> isDeleted=false, businessStatus=ACTIVE

findManagedProduct(tenantId, productId)
  -> isDeleted=false, verify admin permissions

findDeletedProductForRestore(tenantId, productId)
  -> isDeleted=true, verify restore permissions
~~~

This structure reduces the chance of omitting predicates. However, aggregations, batch jobs, and raw queries can bypass the repository; test the entire read surface.

## 12. Pagination and indexes as deleted data accumulates

This pattern preserves deterministic ordering:

~~~javascript
lab.products.find({
  tenantId: "tenant-a",
  isDeleted: false,
  businessStatus: "ACTIVE"
})
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .toArray();
~~~

`_id` acts as a tie-breaker when multiple products share `createdAt`. For deep pagination, use **keyset pagination** on the pair (`createdAt`, `_id`) instead of large `skip` offsets.

~~~javascript
// Illustrative cursor; application must read values from last item of previous page.
const lastCreatedAt = new Date("2026-11-02T08:00:00Z");
const lastId = "p2";

lab.products.find({
  tenantId: "tenant-a",
  isDeleted: false,
  businessStatus: "ACTIVE",
  $or: [
    { createdAt: { $lt: lastCreatedAt } },
    {
      createdAt: lastCreatedAt,
      _id: { $lt: lastId }
    }
  ]
})
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .toArray();
~~~

Fetching 20 records first and **filtering `isDeleted` in application code** leaves pages with only 7 items and breaks cursors. Filter at the database layer before sorting and limiting.

When a collection has a high ratio of deleted records, inspect execution plans, examined docs/keys, storage costs, and purge plans. A partial index lowers active read costs yet does not replace a retention policy.

## 13. Retention, TTL, and purge

**Logical deletion** and **physical deletion** can be separated by days or months. An example lifecycle:

~~~text
Active entity
   |
   v
Valid deletion request
   |
   +--> Set isDeleted=true
   +--> Emit audit event
   +--> Hide from active queries
   +--> Sync search/cache/read models
   |
   v
Retention / recovery window
   |
   +--> Restorable if policy permits
   +--> Subject to legal hold or disputes
   |
   v
Eligible for purge
   |
   +--> Check dependencies and copies
   +--> Delete or anonymize per policy
   +--> Record result, retries, reconciliation
   |
   v
PURGED
~~~

### 13.1. TTL is not soft delete

TTL (*time to live*) is time-based expiration. In MongoDB, you can create a TTL index on a Date field dedicated to cleanup:

~~~javascript
lab.products.createIndex(
  { purgeAfter: 1 },
  { expireAfterSeconds: 0 }
);
~~~

Points to understand accurately:

- TTL sweeps data via a **background process**, without guaranteeing exact-second erasure at `purgeAfter`.
- If an `ACTIVE` document accidentally holds an expired `purgeAfter`, this simple TTL index can **physically delete** that live document too.
- On restore, you must **remove `purgeAfter`**.
- TTL does not automatically clean up referenced records, attachments, caches, search indexes, or backups.
- When legal holds or approval gates apply before deletion, a conditional purge worker is safer and easier to control than automatic TTL.

Therefore, use TTL only when you can guarantee **the expiration field exists solely on records eligible for deletion** and restore/hold workflows are properly designed. Never make it a blind default for every soft delete.

### 13.2. Purge workers recheck conditions

Pseudocode:

~~~text
for each document where:
    isDeleted == true
    and purgeAfter <= now
    and legalHold == false

    lock or validate purge ownership
    re-check lifecycle version and eligibility
    handle dependent copies under defined policy
    hard-delete with a condition that still requires isDeleted=true
    persist result / checkpoint
    retry transient failures idempotently
~~~

**Why recheck?** An admin might restore a document right after the worker queued it. If the worker simply calls `deleteOne({_id})`, it can permanently destroy the newly restored record.

### 13.3. Backups, retention, and "deletion" promises

Removing a document from the active collection **does not mean** data vanished immediately from:

- Snapshots/backups.
- Event logs, CDC/outbox tables.
- Search indexes.
- Caches and read models.
- External files outside the database.
- Analytics pipelines, exports, or reports.

A retention policy must specify every copy location, its retention window, and system behavior when restoring from backups. When personal data erasure requests apply, reconcile against applicable policies and obligations; **soft delete is never proof of completed permanent deletion**.

## 14. Tombstones and the risk of "zombie data"

In distributed systems, an older event can arrive **after** a deletion event:

~~~text
T=10: p1 version 5 = ACTIVE
T=11: p1 version 6 = SOFT_DELETED
T=12: Worker receives delayed event version 5 and upserts ACTIVE
~~~

If consumers overwrite unconditionally, `p1` can **reappear** despite being deleted. An application **tombstone** is minimal metadata recording that an entity was deleted at a specific version/generation so other components reject older events.

Example event:

~~~json
{
  "eventId": "evt-p1-delete-v6",
  "tenantId": "tenant-a",
  "entityType": "PRODUCT",
  "entityId": "p1",
  "sourceVersion": 6,
  "type": "PRODUCT_SOFT_DELETED",
  "occurredAt": "2026-11-14T08:00:00Z"
}
~~~

Example rule:

~~~text
if event.sourceVersion <= lastAppliedVersion(entity):
    ignore stale/duplicate event
else:
    apply event according to its type
    persist lastAppliedVersion
~~~

Versions must increase monotonically **per entity**; if an ID can ever be reused for a new entity, add a generation/incarnation counter or forbid ID reuse. Timestamps across independent machines are not reliably totally ordered.

Application-level "tombstones" are not identical to internal tombstones in Cassandra or LSM storage engines. They share a name, yet semantics, lifetimes, and cleanup processes differ.

## 15. Caches, search, and derived data

A single product may exist concurrently across:

~~~text
Canonical NoSQL products
  |
  +-- Cache keyed by productId
  +-- Search index / autocomplete
  +-- Featured-products view
  +-- Recommendation feed
  +-- Export and analytics pipelines
~~~

After soft delete:

- Caches may keep serving the old object.
- The search index may still list the product.
- Featured views may still point to the deleted ID.
- Reporting workers may read stale snapshots.

A synchronization design can use **outbox or CDC**, emitting logical-delete events to consumers to invalidate or suppress entries:

~~~mermaid
flowchart TD
    A[Soft delete canonical] --> B[Outbox or CDC]
    B --> C[Event publisher]
    C --> D[Cache invalidation]
    C --> E[Search suppression]
    C --> F[Read model update]
    D --> G[Monitor lag and retries]
    E --> G
    F --> G
~~~

If business rules require **revoked records to disappear immediately**, waiting solely for asynchronous workers may fall short. Read paths need an **authoritative visibility check** or equivalent guarantee.

Consumers must also handle **restores** and **purges**, not just creates and deletes. Use idempotent events and versions so stale events never overwrite newer state.

## 16. Soft deletes and referenced data

NoSQL databases do not automatically enforce foreign keys just because two documents share an ID. When an entity is soft-deleted, explicitly define what happens to related documents.

### 16.1. Orders referencing deleted products

A historical order should keep snapshots of price, name, or SKU at purchase time per business rules. When the source product is soft-deleted:

- Live catalogs stop returning the product.
- Paid orders still display valid historical line items.
- Revenue reports must never drop transactions merely because the source product changed state.

### 16.2. Accounts and posts

Soft-deleting an account may require:

- Hiding all posts by that account from public feeds.
- Retaining certain published content per policy.
- Masking or deleting names, avatars, and sensitive attributes.
- Cleaning up linked records in batches.

With millions of posts, you cannot assume the whole change is **one atomic update**. Use parent state to block access immediately, then clean up child copies asynchronously while validating performance and consistency.

### 16.3. Soft cascades and selective restoration

Suppose parent folder `F` contains files `A`, `B`, `C`. File `B` was previously deleted by the user. Later, `F` is soft-deleted with cascade. When restoring `F`, **you should not automatically restore `B`** since it was deleted independently earlier.

A design can record `deleteOperationId` or `deletionGeneration` to identify items deleted together under the same operation. Restoration only brings back items matching that operation.

That is why "soft-delete parent and flip a flag on all children" usually requires an explicit **restoration contract**.

## 17. Race conditions: concurrent deletes, edits, restores, and purges

### 17.1. Edit concurrent with soft delete

~~~text
Editor reads p1 version 5, prepares price edit.
Admin soft-deletes p1: version 5 → 6.
Editor sends update with version 5.
~~~

If the writer filters `{_id, tenantId, isDeleted:false, version:5}`, the late edit matches nothing and avoids mutating a deleted record. Filtering only `_id` lets it overwrite and complicates audits/restores.

### 17.2. Restore concurrent with purge

~~~text
Worker selects p1 because purgeAfter elapsed.
Admin restores p1 and clears purgeAfter, incrementing version.
Worker deletes by _id without rechecking.
~~~

This is a dangerous race. Physical deletion must guard on **current state, deadline, and version/ownership**, or use an appropriate cross-system coordinator.

### 17.3. Two simultaneous delete requests

The first request flips `isDeleted:false` → `true`. The second misses the predicate. The API may return "already in target state" if verified as a valid retry, or return conflict. Never overwrite the original deletion reason, emit duplicate audit events, or push `purgeAfter` further forward on retries.

### 17.4. Restoring with a reused key

If a partial unique index allowed reassigning an SKU, restoring the older document is rejected. Handle this via an explicit business resolution flow rather than temporarily dropping the unique constraint.

## 18. APIs and access control

A public API can return **404 Not Found** for soft-deleted documents, since from an unauthorized client's perspective the resource is unavailable. Some APIs return **410 Gone** to signal a resource once existed and was removed, though revealing resource existence is itself a security decision.

Separate actions clearly:

~~~text
POST   /admin/products/{id}/deactivate
POST   /admin/products/{id}/activate
DELETE /admin/products/{id}
POST   /admin/products/{id}/restore
POST   /admin/products/{id}/purge
~~~

This is an API sketch, not a mandatory standard. Each action needs proper **authorization**, **state-transition guards**, **versioning**, **idempotency**, and **auditing**.

Never let arbitrary public endpoints accept `includeDeleted=true`. Admin endpoints inspecting deleted records must enforce separate role checks and tenant scoping.

For bulk deletes, report succeeded IDs, nonexistent IDs, unauthorized IDs, already-deleted IDs, and partial failures. Returning "all deleted" when only part of a batch succeeded is incorrect.

## 19. Verifying with representative datasets

A test suite containing only `ACTIVE` records cannot catch soft-delete bugs. Include cases for:

| Data state | Public catalog | Admin non-deleted | Trash |
| --- | --- | --- | --- |
| ACTIVE + false | Yes | Yes | No |
| INACTIVE + false | No | Yes | No |
| ACTIVE + true | No | No | Yes |
| INACTIVE + true | No | No | Yes |
| Missing/mistyped isDeleted | Violates strict contract | Needs migration | Do not guess |
| Different tenant | No | No | No unless authorized |

Also test:

- Nonexistent IDs.
- Business keys reused after soft delete.
- Restoring past the allowed window.
- Document restored while cache/search remain stale.
- Stale writer sending events after soft delete.
- Concurrent purge worker and admin restore.
- Very high ratio of deleted records to live records.
- Lists and totals using identical predicates.

### 19.1. Inspecting execution plans

~~~javascript
printjson(
  lab.products.find({
    tenantId: "tenant-a",
    isDeleted: false,
    businessStatus: "ACTIVE"
  })
    .sort({ createdAt: -1, _id: -1 })
    .limit(20)
    .explain("executionStats")
);
~~~

Fields such as `winningPlan`, `nReturned`, `totalKeysExamined`, `totalDocsExamined`, and `executionTimeMillis` reveal access efficiency (varying by MongoDB version). Small lab samples only teach syntax; real performance evaluation requires **representative data distributions and workloads**.

### 19.2. Observing lifecycle costs

Measure:

- Ratio of soft-deleted documents.
- Storage size of data, indexes, and replicas.
- p95/p99 latency for catalog, admin, and trash paths.
- Lag until search/cache stop returning deleted records.
- Restore success vs duplicate-key failures.
- Records past `purgeAfter` awaiting cleanup.
- Purge worker error/timeout and retry rates.
- Stale events dropped via versions/tombstones.

Soft delete delivers value when it enforces **lifecycle policies**, not merely by making deletes look instant in the UI.

## 20. Common design mistakes

### 20.1. Filtering only on list screens

The catalog filters `isDeleted:false`, yet the get-by-ID endpoint omits the filter, letting anyone with an ID read deleted products. Enforce predicates across all relevant read paths.

### 20.2. Confusing INACTIVE with DELETED

Pausing sales triggers logical deletion, complicating administration and causing conflicts when identifiers are reused. Keep the two concepts distinct.

### 20.3. Using negation on missing fields

`$ne:true` matches records lacking the flag; unhandled legacy schemas can leak unintended rows. Pick explicit conventions and migrations.

### 20.4. Forgetting unique indexes during restoration

After deletion, an SKU is assigned to another record. Restoration fails or collides. Decide key-reuse rules upfront.

### 20.5. Putting TTL on active documents

`purgeAfter` accidentally stays on an `ACTIVE` document and TTL physically deletes it. Control field creation, validation, hold workflows, and consider guarded workers.

### 20.6. Leaving auxiliary stores uncleaned

MongoDB marks the record deleted, yet caches and search keep serving the product. Add events, invalidation, read-time suppression, and lag monitoring.

### 20.7. Treating soft delete as data erasure

Records persist, grow over time, and sit inside backups/exports. Implement retention and purging under valid policies.

### 20.8. Purging without rechecking state

A worker deletes by `_id` after an admin already restored the item. Guard on state and version at physical-deletion time.

### 20.9. Cascading and restoring without tracking cause

Restoring a parent resurrects children that had been independently deleted earlier. Use operation IDs/generations or explicit selection logic.

### 20.10. Upserting from stale events

A consumer receives a delayed create/update event and recreates a deleted entity. Enforce tombstones, versions, and identifier guards.

### 20.11. Filtering after limiting results

Fetching 20 products then filtering out deleted ones in Java leaves partial pages and broken cursors/counts. Filter in the database before sorting and limiting.

### 20.12. Conflating logical delete with permanent erasure rights

Logical deletion leaves data in backups, indexes, and downstream stores. Track each lifecycle stage and never claim complete erasure before completion.

## 21. Practice exercises

### Exercise 1: choosing states

A product pauses sales for one month and is expected to reopen; historical orders must remain lookup-able. Should you set `businessStatus:"INACTIVE"` or `isDeleted:true`?

**Hint:** Choose `INACTIVE` and keep `isDeleted:false`, since there is no intent to logically delete it.

### Exercise 2: querying with $ne

Given three documents: `a` (`false`), `b` (`true`), and `c` (missing flag). Which IDs does `{isDeleted:{$ne:true}}` return?

**Hint:** `a` and `c`. To match only explicit `false`, use `{isDeleted:false}` under a strict contract.

### Exercise 3: filtering non-deleted ACTIVE records

Using section 7's seed data, write a query returning non-deleted `ACTIVE` products for `tenant-a`, newest first.

~~~javascript
lab.products.find({
  tenantId: "tenant-a",
  isDeleted: false,
  businessStatus: "ACTIVE"
})
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

Before running post-seed updates, expected results are `p5` then `p1`.

### Exercise 4: INACTIVE products and unique keys

`p2` in `tenant-a` has `sku-helmet`, `isDeleted:false`, yet is `INACTIVE`. Can you create another non-deleted product in the same tenant with that SKU?

**Hint:** No, because the partial unique index still includes `p2` within `isDeleted:false`.

### Exercise 5: conflicting restore

Why can restoring `p3` fail when `p5` shares the same `normalizedSku`?

**Hint:** Flipping `p3` to `false` puts it back into the partial unique index and collides with `p5`. You need renaming rules or conflict resolution.

### Exercise 6: TTL

If an `ACTIVE` document accidentally holds an expired `purgeAfter`, does section 13's TTL index automatically check `isDeleted:false` before deleting?

**Hint:** Not under that simple index; the document can be physically deleted. That is why field assignment must be controlled or a conditional purge worker used.

### Exercise 7: get-by-ID API

A soft-deleted product disappears from the catalog yet remains readable via `GET /products/p3`. What must be reviewed?

**Hint:** Predicates and authorization on the get-by-ID path, not only list views.

### Exercise 8: reading historical orders

A product is soft-deleted, yet a paid order from last year includes a line item for it. Should the order be excluded from revenue reports?

**Hint:** No if the transaction remains valid; reporting relies on order/snapshot data and accounting rules, not the product's current active flag alone.

### Exercise 9: restore–purge race

A worker selects a document for purge; an admin restores it before physical deletion executes. If the worker runs only `deleteOne({_id})`, what risk occurs?

**Hint:** It can delete the newly restored document. Guard on status, purge deadline, and version at delete time.

### Exercise 10: system-wide verification

Design tests ensuring a soft-deleted product never leaks into catalogs, search, caches, recommendations, or public exports. Which metrics should be tracked?

**Hint:** Result-set correctness, invalidation/suppression lag, stale-read rate, sync errors, and out-of-order events.

## 22. Adoption checklist for a new NoSQL model

1. **Classify states:** what specifically do `inactive`, `hidden`, `suspended`, `archived`, `deleted`, and `purged` mean?
2. **Define schema contract:** field types, metadata, version, missing/null rules, and valid state transitions.
3. **Design every query:** how do catalog, get-by-ID, admin, search, aggregates, reports, and history exclude or include records?
4. **Design indexes and unique keys:** tenant scope, active/inactive items, post-delete identifier reuse.
5. **Protect write paths:** soft delete, restore, versioning, idempotency, no accidental upserts.
6. **Handle linked data:** child documents, references, read models, caches, search indexes.
7. **Define retention and purge:** physical deletion criteria, legal holds, backups, sync ownership.
8. **Test failure modes:** restore–purge races, delayed events, concurrent writes, broken replicas.
9. **Benchmark on representative data:** deleted/inactive ratios, index paths, maintenance costs, sync lag.
10. **Communicate states clearly:** hidden, logically deleted, pending purge, and purged are distinct milestones.

**Conclusion:** Soft delete works properly only when the entire system agrees **which entities are deleted, who may still view them, under what conditions they can be restored, and when physical erasure occurs**. Inactive business states must remain distinct from logical deletion; exclusion predicates must become part of the data contract rather than ad-hoc UI filters.
