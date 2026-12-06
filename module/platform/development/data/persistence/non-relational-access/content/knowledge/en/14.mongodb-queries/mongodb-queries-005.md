# Index Field Ordering and Alignment with Real Queries

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — Java applications accessing document, key-value, wide-column, and graph NoSQL storage models via MongoDB, Redis, Cassandra, and Neo4j; practicing read/write design, index evaluation, consistency, transactions, scaling, and error handling.  
> **Chapter:** MongoDB Queries. This lesson focuses on **field ordering in compound indexes**, compatibility across **filter – sort – projection – pagination**, and inspecting **query plans and execution stats** instead of guessing merely from an index existing.

A developer creates `{ tenantId: 1, status: 1, createdAt: -1 }` and assumes every query filtering by `tenantId` is optimized because "it has all the fields". Yet the API lists *all* statuses ordered by `createdAt DESC`, with no fixed `status` filter. Because the index is ordered **tenant → status → time**, it does not produce a single time-sorted range across all statuses. MongoDB may have to scan many keys, perform an extra sort, or pick another plan.

The core truth: **A compound index is an ordered arrangement of keys**, not an unordered set of fields. Index design must follow real queries, data distribution, comparison operators, and output ordering.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain key ordering in compound indexes and **leftmost prefixes**, distinguishing an index merely containing fields from one that **efficiently supports the access path**.
2. Apply the **Equality – Sort – Range (ESR)** guideline as a conditional starting point rather than a universal formula for every workload.
3. Analyze the impact of `1`/`-1` sort directions, `_id` tie-breakers, `$in`/`$or`/`$ne` predicates, multi-field sorting, and pagination queries.
4. Recognize when multikey indexes, collations, partial indexes, projections, BSON types, or shard keys change execution plans from expectations.
5. Read `explain("queryPlanner")`, `explain("executionStats")`, `IXSCAN`/`FETCH`/`COLLSCAN`/`SORT`, `totalKeysExamined`, `totalDocsExamined`, and `nReturned` to test assumptions.
6. Write MongoDB Java Sync Driver code with clear filters, sorts, and indexes, enforcing tenant bounds and input validation.
7. Design experiments comparing indexes on representative data, factoring in write amplification and Java-tier p95/p99 latency.

## 2. Start from Queries, Not from Index Names

Consider a document in `orders`:

```json
{
  "_id": "ord-104",
  "tenantId": "tenant-a",
  "status": "PAID",
  "createdAt": "2026-11-20T09:00:00Z",
  "amountMinor": 1999,
  "currency": "USD",
  "customerId": "cust-42",
  "tags": ["priority", "gift"]
}
```

`createdAt` is shown as an ISO string in readable JSON; **when actually stored**, assume it is a **BSON Date**, not a string. Ordering and index bounds depend on the stored BSON type. `amountMinor` is a signed integer matching the domain range; never use `double` for exact money.

Suppose the product has five queries:

| Query name | Filter | Sort | Limit / output |
| --- | --- | --- | --- |
| `recent_paid_orders` | `tenantId = ?`, `status = PAID`, `createdAt >= ?` | `createdAt DESC, _id DESC` | 20 orders |
| `recent_orders_any_status` | `tenantId = ?` | `createdAt DESC, _id DESC` | 20 orders |
| `paid_orders_by_amount` | `tenantId = ?`, `status = PAID`, `amountMinor >= ?` | `amountMinor ASC, _id ASC` | 50 orders |
| `paid_orders_by_date_with_min_amount` | `tenantId = ?`, `status = PAID`, `amountMinor >= ?` | `createdAt DESC, _id DESC` | 20 orders |
| `orders_by_customer` | `tenantId = ?`, `customerId = ?` | `createdAt DESC, _id DESC` | 20 orders |

These are **five distinct query shapes**, not five aliases for one query. One index may serve a few shapes well, yet struggle to optimize all of them when filters and sorts conflict.

Before designing, establish:

- **Target entity** read: single order by ID, paginated list, or count report?
- **Predicates**: equality, range, `$in`, array membership, text search?
- **Sort**: which fields, which directions, unique tie-breaker?
- **Projection**: which fields truly need to be returned?
- **Selectivity**: huge/tiny tenants, common/rare statuses, wide/narrow ranges?
- **Frequency and SLO**: queries per second, p95/p99 targets, write load, acceptable latency?
- **Security and consistency requirements**: mandatory tenant filter, read preference/concern, sharding if any.

An index only makes sense when evaluated against these factors.

## 3. Compound Indexes Are Ordered Left to Right

Creating an index in `mongosh`:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "ix_orders_tenant_status_recent" }
);
```

Index keys are ordered left to right as tuples:

```text
(tenantId ASC, status ASC, createdAt DESC, _id DESC)

tenant-a / CANCELLED / 2026-11-29 / ord-9
tenant-a / CANCELLED / 2026-11-28 / ord-7
tenant-a / PAID      / 2026-11-29 / ord-8
tenant-a / PAID      / 2026-11-27 / ord-6
tenant-b / PAID      / 2026-11-29 / ord-3
...
```

These lines illustrate **how keys are grouped and ordered**, not a raw MongoDB dump. The essence is: only when leading keys are fixed do trailing keys form a useful ordered range.

### 3.1. How Leftmost Prefixes Help

| Query filter / sort | Initial assessment against above index | Why |
| --- | --- | --- |
| `tenantId = ?` | Can use `tenantId` prefix | Accesses one tenant's range, though that range may be huge |
| `tenantId = ? AND status = ?` | Fits two-field prefix | Narrows by tenant then status |
| `tenantId = ? AND status = ? ORDER BY createdAt DESC, _id DESC` | Can use ordering directly within the range | Both leading fields are equalities |
| `status = ?`, no tenant filter | Lacks contiguous tenant prefix | Cannot default to an efficient seek on the second field |
| `tenantId = ? ORDER BY createdAt DESC`, no status filter | Can use tenant prefix, yet **has no global date order** across all statuses | Date sits behind an unfixed status |
| `tenantId = ? AND status = ? AND createdAt >= ?` | Index can bound date range within tenant/status | Effectiveness depends on selectivity and sort |

**Important:** MongoDB's optimizer does not strictly forbid using an index when a leading field is missing; it may scan the index or pick other strategies. What to avoid is assuming an index yields a **narrow seek or natural sort** on a suffix when leading equality fields are missing.

### 3.2. Field Order in Query JSON Is Not Index Key Order

For commutative predicates, these two queries usually express identical conditions:

```javascript
db.orders.find({ tenantId: "tenant-a", status: "PAID" });

db.orders.find({ status: "PAID", tenantId: "tenant-a" });
```

You do not need to reorder keys in a JSON filter to "match" an index. What matters is the **index structure and predicate types** after the query planner parses them, not whether `tenantId` or `status` appears first in code.

## 4. ESR: Equality – Sort – Range as a Starting Point

ESR serves as a compound index design guideline:

1. **E — Equality:** Fields matched with equality (`=`), e.g., `tenantId` and `status`.
2. **S — Sort:** Fields defining result ordering, e.g., `createdAt DESC, _id DESC`.
3. **R — Range:** Fields constrained by bounds (`$gt`, `$gte`, `$lt`, `$lte`), e.g., `amountMinor >= 1000`.

For the query:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  amountMinor: { $gte: 1000 }
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Candidate **ESR** index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1,
  amountMinor: 1
});
```

Both equalities isolate tenant/status, and the index walks in chronological order to return 20 results **already sorted**; `amountMinor >= 1000` can be checked against index keys, yet because it trails the sort fields, it **does not narrow the scan to a tight range**. If very few orders meet the amount threshold, the query may scan many keys to find 20 matches.

Candidate **ERS** (Equality – Range – Sort) index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  amountMinor: 1,
  createdAt: -1,
  _id: -1
});
```

This index tightens the amount range, yet once `amountMinor` spans **multiple values**, results are no longer globally sorted by date. The query may require a `SORT`/top-k step over matching records.

### 4.1. Choosing ESR or ERS Based on Data Distribution

| Scenario | Candidate to test | Why |
| --- | --- | --- |
| Most PAID orders meet the amount threshold; newest page needed | **ESR** | Walks in sort order and stops early once enough results are found |
| Only 0.01% of orders meet the amount threshold; query still sorts | **ERS** may win | Shrinks candidate set dramatically before sorting |
| Filter `tenantId, status` then sort by time | Equality + sort index | No extra range predicate; straightforward design |
| No sort, filtering amount within a tight range | Equality + range | Prioritize tightening the key range |
| Tenants/statuses vary wildly in selectivity | Measure across parameter sets | A single hint or index may not suit every tenant |

**There is no universal "always sort before range" or "always put highest-cardinality field first".** ESR is a heuristic; a highly selective range condition can make ERS worth testing. Base decisions on actual keys/docs examined and latency, including sort cost.

### 4.2. Ordering Among Multiple Equality Fields

When **both `tenantId` and `status` are always equalities**, their relative order may serve the same query shape equally well, yet differ in **prefix reusability**:

- `{ tenantId: 1, status: 1, createdAt: -1 }` better supports queries filtering only by tenant at the prefix.
- `{ status: 1, tenantId: 1, createdAt: -1 }` gives a `status` prefix, potentially fitting system-wide status workloads.
- On multi-tenant data, the `tenantId` security filter must always be applied; never drop the tenant check just for speed.

Never treat "highest-cardinality field always goes first" as an ironclad rule. Equality ordering is also shaped by **other query shapes, shared prefixes, sharding, sorting, and index governance**.

## 5. Sort Directions (`1`/`-1`) and Sort Matching

In index:

```javascript
{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }
```

With `tenantId` and `status` fixed, remaining keys are ordered `createdAt DESC, _id DESC`. Queries sorting by these two fields can follow the index.

An index can also be traversed **in reverse**; for example:

```javascript
// Within a fixed tenant/status range:
.sort({ createdAt: -1, _id: -1 })  // matches index direction
.sort({ createdAt:  1, _id:  1 })  // exact reverse of full suffix
```

Both directions can be supported. However:

```javascript
.sort({ createdAt: -1, _id: 1 })
```

is neither the original direction nor the reverse of **both** fields together, so you cannot assume the index serves it directly. A dedicated index may be needed if this shape is critical.

### 5.1. Sorting on Fields Missing from the Prefix

Index `{ tenantId: 1, status: 1, createdAt: -1 }` helps sort `createdAt` when the query fixes **both `tenantId` and `status`**. Without equality on `status`, chronological order splits into per-status groups. This is a common mistake when an API wants "all newest orders", not "newest orders per status".

To support that second query:

```javascript
db.orders.find({ tenantId: "tenant-a" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

a separate index can make sense:

```javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  { name: "ix_orders_tenant_recent" }
);
```

This illustrates **two query shapes needing two access paths**, not a rule to "create one index for every statement". If traffic is tiny and datasets are small, a controlled scan/sort can beat extra write overhead.

### 5.2. Tie-Breakers Ensure Stable Pagination

Many orders can share `createdAt` down to the millisecond. Sorting solely by creation date:

```javascript
.sort({ createdAt: -1 })
```

leaves relative order among same-timestamp documents undefined. Adding `_id` in the same direction:

```javascript
.sort({ createdAt: -1, _id: -1 })
```

establishes a total order over existing data because `_id` is unique. If the sort diverges from the API contract, update the index to match. With string IDs, verify type and collation rules; with `ObjectId`, never turn cursor tokens into strings and compare against the wrong BSON type.

## 6. Design Matrix Mapped to Real Queries

From the five queries in Section 2, a **candidate** index set:

| Query | Candidate index | Expected benefit | What to verify |
| --- | --- | --- | --- |
| `recent_paid_orders` | `{tenantId:1,status:1,createdAt:-1,_id:-1}` | Equality prefix + date range/sort | Narrow `IXSCAN` bounds, no large sort |
| `recent_orders_any_status` | `{tenantId:1,createdAt:-1,_id:-1}` | Sort across statuses within tenant | Returns 20 items with reasonable keys examined |
| `paid_orders_by_amount` | `{tenantId:1,status:1,amountMinor:1,_id:1}` | Amount range, sorted with amount and ID | Does not scan wide ranges as threshold varies |
| `paid_orders_by_date_with_min_amount` | ESR or ERS, must measure | Balance range selectivity and sort | Keys examined, sort stage, latency across thresholds |
| `orders_by_customer` | `{tenantId:1,customerId:1,createdAt:-1,_id:-1}` | Return customer history | Does actual traffic justify this extra index? |

Do not rush to build all five indexes. Evaluate **query frequency, collection size, insert/update rates, RAM, and data distribution** first. Overlapping-prefix indexes may be redundant for some shapes, yet drop indexes cautiously because unique, partial, collation, TTL constraints, or other queries may depend on them.

### 6.1. Example: Filtering One Tenant While Sorting by Status

Consider:

```javascript
db.orders.find({ tenantId: "tenant-a" })
  .sort({ status: 1, createdAt: -1 })
  .limit(20);
```

Index `{tenantId:1,status:1,createdAt:-1}` **can actually support this sort**, even though `status` is absent from the filter, because the query explicitly sorts by `status` first and then `createdAt`. This differs from `sort({createdAt:-1})`, which skips `status`. Distinguish **field missing from filter** from **field missing from sort**.

### 6.2. Querying by `_id` Only

When an API reads a single specific order:

```javascript
db.orders.findOne({ _id: "ord-104", tenantId: "tenant-a" });
```

MongoDB has the default unique index on `_id`. The query can locate the single document by `_id` and then verify `tenantId`; a new compound index is not necessarily required solely because `tenantId` is in the filter. Even so, **the tenant predicate remains mandatory for authorization**. Check the real plan before adding unnecessary indexes.

## 7. Range Predicates, `$in`, `$or`, and Low-Selectivity Operators

### 7.1. Ranges Can Halt Index Ordering for Trailing Fields

`$gt`, `$gte`, `$lt`, `$lte` define ranges. Given index:

```javascript
{ tenantId: 1, status: 1, amountMinor: 1, createdAt: -1 }
```

the filter `amountMinor >= 1000` spans many distinct amounts within the same tenant/status. A query sorting purely by `createdAt` no longer has global chronological ordering across that amount range, so an extra sort may be required. Never infer from "both amount and date are in the index" that sorting is automatically satisfied.

### 7.2. Do Not Equate `$in` Strictly with Single-Value Equality

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: { $in: ["PAID", "SHIPPED"] }
}).sort({ createdAt: -1, _id: -1 });
```

The optimizer can scan multiple index ranges and merge sorted results under favorable conditions. Performance depends on **`$in` element count, sort structure, planner, and server version**. Never assume `$in` always behaves identically to a single equality, especially for long lists. Inspect actual merge/sort stages in `explain` instead of relying on word-of-mouth thresholds.

### 7.3. `$or` Can Use Multiple Access Branches

```javascript
db.orders.find({
  tenantId: "tenant-a",
  $or: [
    { status: "PAID" },
    { amountMinor: { $gte: 100000 } }
  ]
});
```

An `$or` query can utilize different indexes per branch when suitable; if one branch lacks an efficient path, the overall plan can disappoint. Check each branch, examined counts, and union/dedup stages.

### 7.4. `$ne`, `$nin`, Regex, and Negation

- `$ne`/`$nin` often have low selectivity because most documents match; index scans can still be wide.
- Fixed-prefix anchored regexes under compatible conditions can exploit certain indexes better than unanchored regexes; never assume all regexes are index-friendly.
- Filters applied after fetching many documents inflate `totalDocsExamined` even when an index appears in the plan.
- Filters relying on computed expressions, runtime casts, or transformations should be checked to verify whether the optimizer can use indexes on underlying fields.

**The goal is not banning these operators**, but understanding which data and structures make them expensive and measuring with real output.

## 8. Multikey Indexes: Arrays Change Query Paths

MongoDB creates a **multikey index** when an indexed field holds an array. Example:

```javascript
db.orders.createIndex({ tenantId: 1, tags: 1 });

db.orders.find({
  tenantId: "tenant-a",
  tags: "priority"
});
```

A document with multiple tags generates multiple index keys. This helps array-element lookups yet differs from scalar indexes in cardinality and in certain sorting and covering capabilities.

### 8.1. Compound Multikey and "Parallel Arrays" Pitfall

For compound multikey indexes, MongoDB restricts **multiple indexed fields containing arrays within the same document**. Never design an index spanning two independent arrays assuming MongoDB builds an arbitrary Cartesian product of keys; index creation or document inserts can be rejected for violating multikey limits. Design data models and indexes around actual query patterns.

### 8.2. Multiple Conditions on the Same Object Array

Suppose `items` contains:

```json
[
  { "sku": "A", "quantity": 1 },
  { "sku": "B", "quantity": 10 }
]
```

The query:

```javascript
db.orders.find({
  "items.sku": "A",
  "items.quantity": { $gte: 10 }
});
```

can be satisfied by **two different elements** of the array (`A` with quantity 1 and `B` with quantity 10). When requiring **the same element** to have both sku A and quantity >= 10, use `$elemMatch`:

```javascript
db.orders.find({
  items: {
    $elemMatch: { sku: "A", quantity: { $gte: 10 } }
  }
});
```

This affects not only correctness but also how multikey index bounds combine. No index can fix the semantics of a wrong predicate.

### 8.3. Array Sorting and Covered Queries

Sorting with multikey fields follows specific restrictions: the optimizer may still require a `SORT` stage despite an index depending on bounds and sort paths. A multikey index also does not implicitly cover projections returning the array values themselves. **Verify** via `explain` instead of mechanically applying scalar rules to arrays.

## 9. Collation, BSON Types, Partial, and Sparse Indexes

### 9.1. Collation Must Match Comparison Semantics

For example, customer names requiring locale-specific and case-insensitive matching/sorting. Index with collation:

```javascript
db.customers.createIndex(
  { tenantId: 1, displayName: 1 },
  {
    name: "ix_customers_tenant_name_locale",
    collation: { locale: "vi", strength: 2 }
  }
);
```

Query using matching collation:

```javascript
db.customers.find({
  tenantId: "tenant-a",
  displayName: "Lan"
}).collation({ locale: "vi", strength: 2 });
```

An index with a different collation than the query may fail to accelerate string comparisons or sorts as expected. In some compound indexes, non-string prefixes might still help conditionally, yet **never assume full key utilization** when collations mismatch. Verify `winningPlan` and actual results.

### 9.2. Inconsistent BSON Types

If `createdAt` is a string in some documents and a BSON Date in others, date sorts and ranges behave unexpectedly. Similarly, mixing `NumberLong` and strings for `amountMinor` breaks domain-wide range comparisons. Standardize schemas, validate on write, and migrate legacy records before blaming indexes.

### 9.3. Partial Indexes Cut Costs When Filters Imply the Condition

Suppose the schema requires boolean `isDeleted` and most APIs inspect only active orders:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  {
    name: "ix_active_orders_status_recent",
    partialFilterExpression: { isDeleted: false }
  }
);
```

This index **contains only documents matching the partial predicate**. To use it safely without missing data, the optimizer must prove the query **implies the partial index predicate**. Queries omitting the deletion predicate, or phrasing it differently semantically, may be ineligible to use this index.

Example compatible filter:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  isDeleted: false
}).sort({ createdAt: -1, _id: -1 }).limit(20);
```

**A partial index does not automatically match queries filtering `deletedAt: null`**: that matches both missing and explicit null, which does not imply `isDeleted: false` in query semantics. Standardize soft-delete flags and align predicates with partial indexes; never put `$exists: false` inside `partialFilterExpression` assuming it is supported.

### 9.4. Sparse, Unique, TTL, Hashed, and Wildcard Indexes Have Distinct Contracts

- **Sparse index:** omits documents missing the indexed field per sparse rules, so queries needing every record cannot safely use it.
- **Unique index:** enforces uniqueness per key/index semantics; compound unique `{tenantId:1,externalId:1}` guards the pair, unlike non-unique performance indexes.
- **TTL index:** handles time-based deletion, not general sorting/ranging, and never guarantees instant expiration removal.
- **Hashed index:** supports equality/distribution patterns, not range/sort ordering.
- **Wildcard index:** suits dynamic schemas yet still requires analyzing access paths, size, and usage limits.

Never drop or replace an index solely because it shares field names with another; it may enforce a **data constraint** or distinct **query semantics**.

## 10. Covered Queries and Projections: When Can FETCH Be Avoided?

A query is **covered** when MongoDB can satisfy both filter fields and projected fields solely from the index without reading base documents, subject to index and query constraints.

Given index:

```javascript
{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }
```

and query:

```javascript
db.orders.find(
  { tenantId: "tenant-a", status: "PAID" },
  { _id: 1, createdAt: 1, status: 1, tenantId: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
```

This is a **candidate** covered query because filter, sort, and projection rely solely on indexed fields. Verify low `totalDocsExamined`—zero when truly covered. Adding `shipping.addressLine` (outside the index) to the projection typically forces the engine to `FETCH` documents.

Notes:

- In projections, `_id` is returned by default unless excluded with `_id:0`.
- **Covering is not a reason to stuff every field into a compound index.** Overly wide indexes waste RAM/disk, slow writes, and hurt cache residency.
- Multikey, partial, collation indexes, and expression filters have covering restrictions; check plans per version.
- Projection only shrinks returned data, **not authorization checks**; the API must still enforce permissions and tenant scope.

## 11. Reading `explain` Properly: Seeing `IXSCAN` Is Not Enough

### 11.1. Using `queryPlanner` and `executionStats` Purposefully

In `mongosh`:

```javascript
const q = db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20);

q.explain("queryPlanner");

// Measure execution only after assessing scope/load; never run
// heavy explain queries recklessly on production.
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Common verbosity modes:

| Mode | Purpose | Limitations |
| --- | --- | --- |
| `queryPlanner` | Inspect winning plan, index, and rejected candidates | Lacks full runtime statistics |
| `executionStats` | Inspect keys/docs examined, returned count, execution stats | Incurs query execution cost; not equivalent to app p95 |
| `allPlansExecution` | Inspect candidate plan trial stats when available | Engine/version-dependent; overhead and partial execution metrics |

Stage names and output shapes vary across the **classic execution engine**, **slot-based execution (SBE)**, MongoDB versions, and query types. Never write parsing logic coupled to one unverified JSON path.

### 11.2. Signals to Watch

| Signal | Questions to ask | Warning |
| --- | --- | --- |
| `IXSCAN` | Which index? Are bounds narrow by tenant/status/date? | `IXSCAN` can still scan huge key ranges |
| `COLLSCAN` | Why was collection scan chosen? | May be reasonable for tiny collections or low selectivity |
| `FETCH` | How many documents are read from the collection? | Needed for unindexed fields or post-index filtering |
| `SORT`/top-k sort | Are many candidates being sorted? | Not every sort is bad; depends on volume and memory |
| `totalKeysExamined` | How many index entries scanned? | Not always close to `nReturned` with unselective residual predicates |
| `totalDocsExamined` | How many documents inspected? | Can be 0 when truly covered |
| `nReturned` | Final result count | `LIMIT 20` never promises reading only 20 candidates |
| `indexBounds` | What scan range maps to equality/range? | Must understand collation and BSON types |
| Sort memory/disk spill | Is high intermediate overhead incurred? | Must measure on representative data |
| Shard targeting/merge | Scatter-gather and cross-shard merge sort? | Good per-shard index does not fix poor routing |

### 11.3. Interpreting Scan Amplification Ratios

**Illustrative** example, **not real system measurements**:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 900000,
    "totalDocsExamined": 120000
  }
}
```

An index was used yet scanned 900,000 keys to return 20 documents. That is a strong signal to investigate index bounds and query shape. Compare with an **illustrative** output after changing the index:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 24,
    "totalDocsExamined": 20
  }
}
```

Better numbers show **reduced read work for the exact measured parameters**. They do not prove API p95 under load, nor do they account for index build and maintenance costs. For queries returning zero results, `examined/returned` ratios are undefined (division by zero); report raw examined counts directly.

### 11.4. What `explain` Alone Cannot Answer

- Java pool wait time, server selection, network round-trips, deserialization, and batch fetches.
- Consistency levels, failover behavior, and write-concern impacts from concurrent operations.
- Other parameter sets with skewed tenants or ranges.
- Tail latency p95/p99 under concurrent clients.
- Maintenance overhead of updating a new index across inserts/updates/deletes.
- Business correctness of sorting/pagination amid concurrent writes.

**A query plan is evidence about the access path, not the complete SLO.**

## 12. MongoDB Java Sync Driver Example: Filter, Sort, Create Index, and Explain

### 12.1. Connecting and Building Indexes via Migrations

Assume `database` is a `MongoDatabase` configured with proper URI/TLS and pooling, and `orders` is `MongoCollection<Document>`. Create indexes in migrations or deployment steps, **not on every HTTP request**:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

MongoCollection<Document> orders =
    database.getCollection("orders");

String indexName = orders.createIndex(
    Indexes.compoundIndex(
        Indexes.ascending("tenantId", "status"),
        Indexes.descending("createdAt", "_id")
    ),
    new IndexOptions().name("ix_orders_tenant_status_recent")
);
```

Before production rollout, evaluate build time, resources, index footprint, and rollback needs. The index name is metadata, not proof the planner will pick it.

### 12.2. Reading a Page with Proper Tenant and Ordering

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;
import static com.mongodb.client.model.Projections.*;

import org.bson.conversions.Bson;
import org.bson.Document;
import java.util.Date;
import java.util.ArrayList;
import java.util.List;

Bson filter = and(
    eq("tenantId", tenantId),
    eq("status", "PAID"),
    gte("createdAt", fromDate)
);
Bson sort = orderBy(
    descending("createdAt"),
    descending("_id")
);

List<Document> page = orders.find(filter)
    .sort(sort)
    .projection(fields(
        include("_id", "tenantId", "status", "createdAt", "amountMinor")
    ))
    .limit(20)
    .into(new ArrayList<>());
```

`tenantId` must come from authentication/authorization; `fromDate` is a `java.util.Date` matching BSON Date, not an unvalidated time string. The projection includes `amountMinor` outside the index, so the query is **not necessarily covered**. When returning via HTTP, also encode a stable cursor and omit unauthorized fields.

### 12.3. Running `explain` from Java

On driver APIs supporting `FindIterable.explain`:

```java
import com.mongodb.ExplainVerbosity;
import org.bson.Document;

Document explanation = orders
    .find(filter)
    .sort(sort)
    .limit(20)
    .explain(ExplainVerbosity.EXECUTION_STATS);

Document stats = explanation.get("executionStats", Document.class);
long returned = stats.get("nReturned", Number.class).longValue();
long keys = stats.get("totalKeysExamined", Number.class).longValue();
long docs = stats.get("totalDocsExamined", Number.class).longValue();

System.out.printf(
    "query=recent_paid_orders returned=%d keys=%d docs=%d%n",
    returned, keys, docs
);
```

This snippet is for **staging or controlled diagnostics**; never execute `explain` per API request. On some versions/engines, stats paths or stage shapes differ; verify actual output and query conditions. Never dump raw explain documents containing sensitive filter values or identifiers into unrestricted logs.

### 12.4. Comparing with `hint` When Needed

In test environments, you can force an index as an experiment:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.hint("ix_orders_tenant_status_recent")
.limit(20)
.explain("executionStats");
```

**`hint` is a hypothesis-testing tool**, not proof an index is optimal for every tenant, range, and version. Hardcoded hints can backfire when data, skew, or indexes change. Compare identical workloads **with and without `hint`**, log parameter sources, and verify result correctness.

## 13. Pagination: Field Order Must Match Seek Cursors

Suppose the API sorts by:

```javascript
.sort({ createdAt: -1, _id: -1 }).limit(20);
```

The next page after the last document at `createdAt = T` and `_id = I` uses:

```javascript
db.orders.find({
  tenantId: "tenant-a",
  status: "PAID",
  $or: [
    { createdAt: { $lt: T } },
    { createdAt: T, _id: { $lt: I } }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

**`T` and `I` here are parameters decoded to proper BSON types**, not arbitrary strings. Sorting by date then ID handles multiple documents sharing the same timestamp. In Java:

```java
Bson cursorFilter = or(
    lt("createdAt", lastCreatedAt),
    and(
        eq("createdAt", lastCreatedAt),
        lt("_id", lastId)
    )
);

Bson pageFilter = and(
    eq("tenantId", tenantId),
    eq("status", "PAID"),
    cursorFilter
);

List<Document> next = orders.find(pageFilter)
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

The candidate index remains `{tenantId:1,status:1,createdAt:-1,_id:-1}`; however, **`$or` predicates can produce complex access paths**. Inspect `explain` across first, middle, and deep pages, especially when timestamp collision rates are high.

Embed or bind `sort`, primary filters, and tenant into the token—and sign/verify tokens—so clients cannot tamper with cursors to read unauthorized data. Seek/keyset pagination avoids deep offset scans, yet **does not create a snapshot** while documents are concurrently added, edited, or deleted. When snapshot consistency is required, pick appropriate MongoDB read contracts and mechanisms instead of only changing indexes.

## 14. Validating from Query Planner to Real Latency

### 14.1. Fair Measurement Procedure

1. Record the **query shape** (filter, sort, projection, limit, collation, read preference/concern) and test parameters.
2. Record dataset stats: total documents, large/small tenants, `status` ratios, date span, tag counts, soft-deleted records, schema versions.
3. Run `explain` for a baseline plan; save index name, bounds, `nReturned`, keys/docs examined, sort stages, and shard targeting.
4. Propose **one** specific index or query change; never change filter, projection, concurrency, and index in the same trial and claim causality.
5. Re-run on the same data/load and varied parameter distributions; record before/after evidence.
6. Measure Java end-to-end p50/p95/p99 and timeout rates, not just `executionStats` milliseconds.
7. Check write cost, index size, memory/I/O, cache impact, build overhead, write amplification, and replica lag.
8. Test **correctness**: tenant isolation, global sort order, no paging drops/duplicates, BSON types, filter output, and authorization.
9. Test concurrency, elevated load, cold/warm caches, and failover in authorized environments.
10. Keep, adjust, or revert the index based on SLOs and the **entire workload**, not a single plan screenshot.

### 14.2. Parameter Matrix to Measure

| Case | Example | Why measure |
| --- | --- | --- |
| Small tenant | 500 orders | Full scan may still be fast; optimizer chooses differently |
| Huge tenant | 10 million orders | Index prefix and sorting become decisive |
| Common status | PAID = 80% | Equality barely narrows the set |
| Rare status | FAILED = 0.1% | Status-leading or status-included index helps more |
| Low amount threshold | `amount >= 100` matches 95% | ESR can be favorable |
| Very high amount threshold | `amount >= 1,000,000` matches 0.02% | ERS is worth testing |
| First page | LIMIT 20 | Can stop early |
| Deep page / seek | Very old cursor date | Scan breadth and skew differ |
| Array/collation sort | tags/name | Index constraints differ from scalars |
| High concurrent writes | Parallel inserts/updates/deletes | New indexes raise write overhead |

Numbers in the table are **illustrative hypotheses**, not production measurements. On sharded clusters, also observe whether a query is **targeted** or `scatter-gather` plus router merge sort. A great per-shard index cannot cure bad shard-key routing.

### 14.3. Measuring from Java

```java
long started = System.nanoTime();
try {
    List<Document> result = orders.find(filter)
        .sort(sort)
        .limit(20)
        .into(new ArrayList<>());
    recordResultCount("recent_paid_orders", result.size());
} finally {
    recordLatency(
        "mongodb",
        "recent_paid_orders",
        System.nanoTime() - started
    );
}
```

`recordLatency` and `recordResultCount` are application metric helpers (e.g., via Micrometer/OpenTelemetry), not driver APIs. Measuring latency captures pool wait, network, and deserialization; with reactive drivers, measure until **result consumption completes**, not merely when creating the publisher. Never use `userId` or raw tenant IDs as high-cardinality metric tags.

## 15. Index Write Cost: Optimizing Reads Can Slow Writes

Every insert, delete, and many updates on indexed fields must update affected indexes. If a collection carries many wide compound indexes:

- Write latency and throughput can degrade, especially under write-heavy workloads.
- Indexes consume extra RAM and storage, increasing cache pressure and disk I/O.
- Creating/rebuilding indexes requires resource planning, staged rollout, and monitoring.
- Updating indexed fields and changing multikey arrays can amplify write work.
- Unique, partial, and TTL indexes enforce distinct constraints; never drop them purely to save space.
- In sharded clusters, index design interacts with shard routing, data skew, load distribution, and deployment requirements.

Record decisions explicitly:

```text
queryName: recent_paid_orders
indexCandidate: tenantId,status,createdAt(desc),_id(desc)
before: examined/returned, sort, p95, p99
after:  examined/returned, sort, p95, p99
writeImpact: insert/update/delete latency, index size, memory
correctness: filters, pagination, tenant isolation
decision: keep / revert / another experiment
```

Speeding up a rarely called endpoint at the cost of severely slowing critical writes may not be worth keeping.

## 16. Case Analysis: Index Has All Fields Yet Remains Slow

**Illustrative scenario:** Collection holds 8 million orders; 60% are `status=PAID`, and the largest tenant holds 30% of the data. Existing index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  amountMinor: 1,
  createdAt: -1,
  _id: -1
});
```

Actual API query:

```javascript
db.orders.find({
  tenantId: "tenant-largest",
  status: "PAID",
  amountMinor: { $gte: 100 }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

Wrong initial hypothesis: "The index contains every field, so MongoDB will read just 20 sorted rows." In reality, `amountMinor` is a range predicate ahead of `createdAt`, meaning walking the index does not yield a global chronological order.

**Two candidate options:**

- **A — Range before sort:** keep the current index; narrows amount yet must sort qualifying rows.
- **B — Sort before range:** test `{tenantId:1,status:1,createdAt:-1,_id:-1,amountMinor:1}`; can walk in date order checking amount in the index and stop once 20 matches are found.

If `amountMinor >= 100` matches 99% of orders, B may win; if `amountMinor >= 10,000,000` matches only a few dozen orders, A may win. Measure **both thresholds** and avoid trusting results from a single tenant or date.

Suggested report table:

| Measure | Candidate A | Candidate B | Conclusion |
| --- | --- | --- | --- |
| Does query filter tenant/status? | Yes | Yes | Preserves auth/query scope |
| Does amount range cut the leading scan? | Potentially better | May scan wider | Depends on selectivity |
| Is sort by createdAt/_id directly index-supported? | Usually not on wide amount ranges | Candidate can satisfy | Inspect `winningPlan` |
| Keys/docs examined | Measure live | Measure live | Never fabricate numbers |
| p95/p99 | Measure live | Measure live | Behavior under load |
| Write overhead / index size | Measure live | Measure live | Final trade-off |

You can optimize further by **adjusting the API/query shape** if users do not actually need global chronological sorting alongside amount ranges; however, never silently break the sort contract just to improve numbers.

## 17. Common Mistakes

1. **Treating a compound index as an unordered field set:** `{a:1,b:1,c:1}` is not equivalent to `{c:1,b:1,a:1}`.
2. **Looking only at `IXSCAN`:** An index scan can still examine hundreds of thousands of keys for 20 results.
3. **Skipping an equality prefix before sort:** An index with `status` ahead of `createdAt` does not provide global date sort unless the query fixes or sorts by `status`.
4. **Always putting the highest-cardinality field first:** Ignores prefix reuse, sorting, and other query shapes.
5. **Treating ESR as an absolute rule:** Highly selective ranges can make ERS perform better.
6. **Assuming every `$in` acts like single-value equality:** Inspect list length, plan, merge/sort stages, and server version.
7. **Confusing sort directions:** Full reverse traversal works; reversing only one of two fields usually does not.
8. **Omitting a tie-breaker:** Pages with tied timestamps lack a deterministic total order.
9. **Mixing string/Date/Decimal128:** Mismatched BSON types break filter, sort, and comparison semantics.
10. **Forgetting collation or partial predicates:** The index exists yet is ineligible for the real query.
11. **Applying scalar rules to arrays:** Multikey indexes have distinct bounds, sorting, and covering limitations.
12. **Putting `hint` on every request to "guarantee index use":** Fixed plans backfire as data skew evolves.
13. **Measuring only p50:** Slow queries on large tenants or deep pages hide behind the median.
14. **Indexing every filter field:** Insert/update/delete costs, RAM usage, and rollout times surge.
15. **Dropping `tenantId` to make an index faster:** Optimizations that break data correctness or authorization are unacceptable.
16. **Assuming `LIMIT 20` means scanning only 20:** Huge candidate sets may be filtered or sorted before returning 20.

## 18. Practice Exercises

**Context:** A multi-tenant Java order management service. Mandatory queries:

```text
Q1: tenantId=?, status=PAID, createdAt>=?, sort(createdAt DESC,_id DESC), limit 20
Q2: tenantId=?, sort(createdAt DESC,_id DESC), limit 20
Q3: tenantId=?, status=PAID, amountMinor>=?, sort(amountMinor ASC,_id ASC), limit 50
Q4: tenantId=?, status=PAID, amountMinor>=?, sort(createdAt DESC,_id DESC), limit 20
Q5: tenantId=?, customerId=?, sort(createdAt DESC,_id DESC), limit 20
```

### Exercise A — Query-Driven Index Design

1. Propose **at least two** compound indexes to serve Q1 and Q2 well; explain why an index with `status` in the middle cannot support date sorting across all statuses.
2. Propose an index for Q3 and identify the roles of the amount range and tie-breaker.
3. For Q4, construct **ESR and ERS**; state which data distributions favor each option.
4. Decide whether Q5 needs a dedicated index if the endpoint is rarely used. Explain the write-cost trade-off.
5. Show how `find({_id,tenantId})` can leverage the default `_id` index without dropping the tenant filter.

### Exercise B — Reading `explain`

Run `explain("executionStats")` on staging and record for each query:

- Winning index name and index bounds.
- `nReturned`, `totalKeysExamined`, `totalDocsExamined`.
- Presence of sort/scan/fetch stages and why.
- Differences between rare and common statuses, small and large tenants.
- Which queries remain slow despite `IXSCAN`, and whether the cause is range width or fetches.

### Exercise C — Special Cases

1. Query `tags="priority"` uses a multikey index; when is `$elemMatch` required?
2. Query sorting customer names with collation `vi`—what must align between index and query?
3. Partial index covering `isDeleted:false`: is a query filtering only `deletedAt:null` eligible for MongoDB to safely use this index?
4. Seek-paged API with `createdAt` and `_id` cursors: write the exact next-page predicate for descending sort.
5. If a client passes `createdAt` as a string instead of a BSON Date, what failures can occur?

### Exercise D — Production Cost Evaluation

Create a before/after comparison report for Q4: two thresholds `100` and `1,000,000`, two skewed tenants, and at least two concurrency levels. Report p95/p99, keys/docs examined, sort cost, index size, and insert/update impact. Do not declare an approach optimal if it corrupts filters/sorts or breaches latency budgets for critical writes.

**Grading criteria:** Solutions must justify field ordering using **query shapes and data**, provide real plan measurements, and clearly identify cases where an index cannot satisfy sorting as expected.

## 19. Checklist Before Approving a Compound Index

- [ ] Cataloged real queries, filters, sorts, projections, limits, and traffic share.
- [ ] Every query enforces mandatory tenant/authorization predicates, never removed for performance.
- [ ] Understood leftmost prefixes and left-to-right field ordering.
- [ ] Designed equality + sort + range with explicit rationale, without treating ESR as absolute law.
- [ ] Verified `1/-1` directions, sort field order, and `_id` tie-breaker compatibility.
- [ ] Checked queries omitting an equality prefix, such as listing all statuses.
- [ ] Evaluated range selectivity, `$in`/`$or`/`$ne`, regex, and actual key distributions.
- [ ] Checked multikey, `$elemMatch`, array sorting, and covering limitations.
- [ ] Checked BSON types, collations, partial predicates, and any unique/TTL invariants.
- [ ] Verified `IXSCAN`/`FETCH`/`SORT`/`COLLSCAN`, index bounds, and keys/docs examined via `explain`.
- [ ] Avoided concluding from one `explain` or parameter set; tested small/large tenants, deep pages, and data skew.
- [ ] Measured Java end-to-end latency through full result consumption, p95/p99, and retries/timeouts under load.
- [ ] Evaluated index build/maintenance cost, write amplification, RAM/disk, and rollout plan.
- [ ] Avoided hardcoding hints in production without cross-shape proof.
- [ ] Documented before/after reports, business correctness tests, rollback plans, and index ownership.

**Completion criteria:** For any MongoDB compound index, you must be able to explain **why fields appear in that exact order**, **which queries benefit and which do not**, **whether sorting is satisfied by the index or requires extra work**, and **whether `explain` metrics and Java latencies confirm the hypothesis**. Only when answers rest on real data do index choices support safe, scalable systems.
