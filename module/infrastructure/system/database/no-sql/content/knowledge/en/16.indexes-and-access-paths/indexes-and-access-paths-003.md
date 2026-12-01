# Single-Field, Compound Indexes, and Component Ordering Rules

In NoSQL databases, a query returning 20 orders may have to read **20, 2,000, or 2 million records** depending on how data is stored and indexed. Therefore, choosing **single-field indexes**, **compound/composite indexes**, and **component ordering** directly governs latency, I/O volume, storage footprint, and write cost.

Suppose an API requires:

~~~text
For tenant T1 and status PAID:
    fetch the 20 newest orders;
    sort by createdAt descending;
    use a cursor for pagination.
~~~

An index solely on **status** may locate many PAID orders yet still have to filter by tenant and sort. A compound index on **(tenantId, status, createdAt DESC, orderId DESC)** can provide a read path aligned closely with the request: narrow to the tenant/status scope and traverse in the required return order.

However, indexing rules are **not identical across all NoSQL systems**. A MongoDB compound B-tree index differs from DynamoDB's partition key and sort key; a Cassandra clustering key differs from a secondary index; and Redis sorted sets and search-engine inverted indexes have their own distinct properties. This lesson first explains ordering rules on ordered index models, then contrasts individual technologies to prevent misapplication.

## 1. An Index Is an Access Path, Not the Query Itself

Suppose there are one million documents:

~~~json
{
  "orderId": "O-9001",
  "tenantId": "T1",
  "customerId": "C42",
  "storeId": "S12",
  "status": "PAID",
  "createdAt": "2026-11-14T10:30:00Z",
  "totalMinor": 250000
}
~~~

To find C42's orders, the system may have to inspect many documents if no suitable access path exists. A secondary index locates documents containing the `customerId` field:

~~~text
Source documents:
    O-9001 -> customerId C42
    O-9002 -> customerId C77
    O-9003 -> customerId C42

Single-field index customerId:
    C42 -> O-9001, O-9003
    C77 -> O-9002
~~~

An index can store keys and document locators. A query reads index entries and may then need to fetch source documents to obtain fields not present in the index.

| Concept | Role |
| --- | --- |
| **Primary key** | Identifies records or routes to a storage scope. |
| **Secondary index** | Provides an alternate access path on one or more attributes. |
| **Single-field index** | An index on a single field. |
| **Compound index** | An index on multiple fields with a defined declaration order. |
| **Partition/shard key** | Distributes data across partitions or nodes. |
| **Clustering/sort key** | Organizes ordering within a partition or item collection. |
| **Covering index** | Can return needed fields without reading source documents, when engine conditions allow. |
| **Index selectivity** | The degree to which a predicate reduces candidates that must be examined. |
| **Index intersection** | Combining multiple indexes to find a result set, when supported by the optimizer. |

Having an index does not mean the optimizer will definitely use it: if most documents match, a scan may be the better plan. Decisions must rely on **the query plan and the actual number of records/entries read**.

## 2. Single-Field Indexes: When Are They Sufficient?

In MongoDB:

~~~javascript
db.orders.createIndex({ customerId: 1 });

db.orders.find({
  customerId: "C42"
});
~~~

An index on `customerId` helps fetch orders belonging to this customer, but does not by itself serve a more complex query:

~~~javascript
db.orders.find({
  tenantId: "T1",
  customerId: "C42",
  status: "PAID"
})
.sort({ createdAt: -1 })
.limit(20);
~~~

If C42 has 30 orders, post-index filtering and sorting after reading the `customerId` index may be negligible. If the customer has 200,000 orders, the exact same access path can be far too expensive.

**Single-field indexes** generally suffice when:

- One field is the primary predicate and has good selectivity.
- Queries do not frequently sort over large candidate sets.
- The read path on that field is reused across multiple places.
- A compound index increases write cost without yielding a measured benefit.
- Data growth remains within SLOs.

An index on **status** can have poor selectivity if 80% of orders are PAID. Do not add an index for every field appearing in a filter purely on intuition.

## 3. A Compound Index Is an Ordered Key

Example:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  orderId: -1
});
~~~

The conceptual key is ordered component by component:

~~~text
(tenantId, status, createdAt DESC, orderId DESC)

T1, PAID, 2026-11-14 10:30, O-9001
T1, PAID, 2026-11-14 10:20, O-9002
T1, PAID, 2026-11-14 10:10, O-9003
T1, PENDING, ...
T2, PAID, ...
~~~

When `tenantId` and `status` are pinned with equality predicates, the index yields a contiguous range where `createdAt` is already in the desired order. The query can traverse entries and stop early once enough matching results are found.

These two indexes are **not equivalent**:

~~~javascript
// A: group by tenant/status first, then time.
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});

// B: time first, status and tenant afterward.
db.orders.createIndex({
  createdAt: -1,
  status: 1,
  tenantId: 1
});
~~~

For a query filtering **tenantId + status + sorting by createdAt**, A locates data much more efficiently. For a query fetching **the 20 newest orders system-wide**, B may make more sense. No single ordering is optimal for every access pattern.

## 4. The Leftmost Prefix Rule

For an ordered compound index:

~~~text
(A, B, C, D)
~~~

Favorable prefixes are:

~~~text
(A)
(A, B)
(A, B, C)
(A, B, C, D)
~~~

Why: given A, the engine can seek to the entry region containing A; adding B narrows that region further. Given only C, entries containing C are scattered across many A/B groups, so there is usually no single contiguous range to seek directly.

Example:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});
~~~

| Filter | Prefix utilization |
| --- | --- |
| tenantId = T1 | Has prefix `tenantId`. |
| tenantId = T1 and status = PAID | Has prefix `tenantId + status`. |
| tenantId = T1, status = PAID, and createdAt range | Can narrow all three fields. |
| status = PAID only | Missing leading field `tenantId`. |
| Recent createdAt only | Missing both leading fields. |
| tenantId = T1 and recent createdAt, without status | Can narrow `tenantId`, but `createdAt` is not a single contiguous slice across all statuses. |

**Note:** this does not mean the optimizer can never touch the index when leading fields are missing. Some engines can scan the index broadly, apply filters, or use other optimizations. The accurate rule is that **it cannot exploit prefix seeking the way a query with all preceding components can**.

If a critical API frequently filters by `status` without knowing `tenantId`, you may need another index, another read model, or to revisit why the API lacks `tenantId`.

## 5. Equality, Sort, Range: The ESR Rule

When designing ordered compound indexes for MongoDB, a helpful guideline is:

1. **E – Equality:** fields with equality predicates.
2. **S – Sort:** fields used for result ordering.
3. **R – Range:** fields with range predicates such as >=, <=, >, <.

Example:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "PAID",
  totalMinor: { $gte: 100000 }
})
.sort({
  createdAt: -1,
  orderId: -1
})
.limit(20);
~~~

Two candidate indexes:

~~~javascript
// ESR: equality -> sort -> range.
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  orderId: -1,
  totalMinor: 1
});

// ERS: equality -> range -> sort.
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  totalMinor: 1,
  createdAt: -1,
  orderId: -1
});
~~~

### When ESR Is Advantageous

If the total-amount predicate is not very selective and the query wants the newest orders first, sorting by `createdAt` directly in the index avoids sorting a large candidate set.

However, placing `totalMinor` after the sort fields can force the engine to examine many entries to find 20 orders exceeding the threshold.

### When ERS Can Be Better

If `totalMinor >= 100000` matches only 0.01% of orders, putting the range field early drastically reduces candidates. In return, because entries are ordered by `totalMinor` before `createdAt`, the query may need a post-filter sort.

**ESR is a heuristic, not a law.** Compare index entries examined, documents fetched, sort cost, memory, latency, and real selectivity. When a range predicate is highly selective, **ERS** can outperform ESR.

## 6. Do Two Equality Fields Have a Mandatory Order?

Given the query:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "PAID"
})
.sort({ createdAt: -1 });
~~~

Both indexes:

~~~text
(tenantId, status, createdAt DESC)
(status, tenantId, createdAt DESC)
~~~

can yield a narrow slice when **both `tenantId` and `status` have equality predicates**.

Yet they differ in reusability:

- Putting `tenantId` first also serves queries that only know `tenantId`.
- Putting `status` first serves another query that only knows `status`, even though `status` may have low selectivity.
- If every query in a multi-tenant system requires `tenantId`, placing `tenantId` first is usually worth considering.
- When queries add `IN`, ranges, and sorts, the execution plan can differ significantly from pure equality.

You cannot decide solely by "which field has higher cardinality." Look at **which prefixes the full set of queries needs**.

## 7. A Range Before a Sort Can Break Global Ordering

Index:

~~~text
(tenantId ASC, totalMinor ASC, createdAt DESC)
~~~

Data within T1 is grouped by amount first, and only then by time within each amount:

~~~text
T1, 100000, 11:00
T1, 100000, 10:00
T1, 150000, 14:00
T1, 150000, 09:00
T1, 200000, 13:00
T1, 200000, 12:00
~~~

When querying:

~~~javascript
db.orders.find({
  tenantId: "T1",
  totalMinor: { $gte: 100000, $lte: 200000 }
})
.sort({ createdAt: -1 });
~~~

the query wants global order **14:00, 13:00, 12:00, 11:00, 10:00, 09:00**, whereas the index groups by `totalMinor` first. The engine may need a separate sort stage or pick a different index.

**Range predicates generally prevent subsequent fields from providing a global sort order**, barring specific cases and optimizations. Never equate "the field is in the index" with "no sort stage is needed."

## 8. ASC/DESC Directions in Compound Indexes

In MongoDB, the index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  orderId: -1
});
~~~

supports sorting by:

~~~javascript
db.orders.find({ tenantId: "T1" })
  .sort({ createdAt: -1, orderId: -1 });
~~~

and can also be traversed in reverse to serve the exact inverted order. However, a query with mixed directions:

~~~javascript
db.orders.find({ tenantId: "T1" })
  .sort({ createdAt: -1, orderId: 1 });
~~~

is not automatically equivalent to the pattern above. You need an index with matching mixed directions:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  orderId: 1
});
~~~

An ordered index can be **traversed forward or backward**; it cannot independently flip the direction of individual components at will. Equality fields preceding the sort must also be pinned properly.

### Needing a Tie-Breaker for Stable Pagination

Two orders can share the exact same timestamp:

~~~text
2026-11-14T10:30:00.000Z -> O-101
2026-11-14T10:30:00.000Z -> O-102
~~~

Sorting solely by `createdAt` does not deterministically order those two orders. Add **orderId** or **_id** as a stable, unique tie-breaker within the result scope:

~~~javascript
db.orders.find({ tenantId: "T1" })
  .sort({ createdAt: -1, orderId: -1 });
~~~

The ordering defined in the API must align with both the index and the cursor.

## 9. Sorting on a Suffix When Skipping a Middle Field

Index:

~~~text
(tenantId, status, createdAt DESC)
~~~

Query:

~~~javascript
db.orders.find({ tenantId: "T1" })
  .sort({ createdAt: -1 });
~~~

You cannot assume the index returns all T1 orders sorted by newest `createdAt`, because entries are split into groups by `status`:

~~~text
T1, CANCELLED, ...
T1, PAID, ...
T1, PENDING, ...
~~~

To serve a timeline across **all statuses**, another candidate index is:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1
});
~~~

Conceptual rule: to sort by fields that are not at the leading edge of an index, **preceding fields before the sort portion typically must be fixed via equality** so the remainder forms a contiguous ordering.

## 10. Cardinality and Selectivity Are Different

**Cardinality** is the number of distinct values; **selectivity** is the fraction of data retained by a predicate.

Hypothetical example with 10 million orders:

| Predicate | Matching documents | Observation |
| --- | ---: | --- |
| orderId = O-101 | 1 | Highly selective |
| customerId = C42 | 50 | High selectivity |
| tenantId = T1 | 300,000 | Depends on tenant |
| status = PAID | 8,000,000 | Low selectivity |
| createdAt within one hour | 15,000 | Depends on write rate |
| tenantId=T1, status=PAID, most recent createdAt | Perhaps a few hundred | Depends on combined distribution |

These are illustrative numbers only. A status with only three values can still be heavily skewed. In tenant T1, PAID might be 95%; in T2, only 10%. Planners and index strategies must be tested against datasets with **skew and hot tenants**, not only uniform distributions.

## 11. Covering Indexes and Document FETCH Cost

If a query needs only four fields, an index containing those fields can sometimes spare the engine from reading source documents.

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  orderId: -1,
  totalMinor: 1
});

db.orders.find(
  {
    tenantId: "T1",
    status: "PAID"
  },
  {
    _id: 0,
    tenantId: 1,
    status: 1,
    createdAt: 1,
    orderId: 1,
    totalMinor: 1
  }
)
.sort({ createdAt: -1, orderId: -1 })
.limit(20);
~~~

If filtering, sorting, and projection are all satisfied by the index under MongoDB's rules, the query can run as a **covered query**; inspect `explain` to see whether a `FETCH` stage occurs. In `executionStats`, an indicator of an index-only covered plan is **totalDocsExamined = 0**.

However, do not stuff the entire payload into an index just to avoid a `FETCH`:

~~~text
shippingAddress
paymentDetails
items
largeDescription
notes
~~~

Larger indexes consume disk, cache, and write maintenance. Multikey arrays, nulls, collations, `_id`, and other conditions can also affect covering eligibility. Never judge covering behavior solely by seeing field names listed in the index.

## 12. Does Index Intersection Replace a Compound Index?

Two single-field indexes:

~~~javascript
db.orders.createIndex({ tenantId: 1 });
db.orders.createIndex({ status: 1 });
~~~

can assist certain queries:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "PAID"
});
~~~

An optimizer may pick one index and filter the remaining field, or occasionally intersect indexes if the feature is supported and cost-effective.

However, intersection is **not automatically equivalent** to:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});
~~~

A compound index maintains combined keys and ordering in one structure. Intersection may need to read and merge two candidate sets and does not natively provide sorting by `createdAt`. Moreover, the planner may choose not to use intersection even when both indexes exist.

**Conclusion:** never replace an important compound index with two single-field indexes based on guesswork; inspect the query plan and measure.

## 13. How Many Queries Can One Index Serve?

Suppose a system has:

~~~text
Q1: tenantId + status, sort createdAt DESC.
Q2: tenantId + customerId, sort createdAt DESC.
Q3: tenantId, sort createdAt DESC.
Q4: tenantId + orderId, lookup one order.
Q5: tenantId + totalMinor range, sort createdAt DESC.
~~~

Some candidates:

~~~javascript
// Q1
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  orderId: -1
});

// Q2
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  orderId: -1
});

// Q3
db.orders.createIndex({
  tenantId: 1,
  createdAt: -1,
  orderId: -1
});

// Q4
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
~~~

This is a **list for evaluation**, not a mandate to create every index. If Q3 is very rare, its `SORT` cost might be acceptable; if Q3 powers a critical dashboard, a dedicated index is more worthwhile. Before adding an index, know **query frequency, cardinality, latency targets, and write cost**.

| Query | Equality | Range | Sort | Candidate |
| --- | --- | --- | --- | --- |
| Q1 | tenantId, status | None | createdAt, orderId | tenantId/status/createdAt/orderId |
| Q2 | tenantId, customerId | None | createdAt, orderId | tenantId/customerId/createdAt/orderId |
| Q3 | tenantId | None | createdAt, orderId | tenantId/createdAt/orderId |
| Q4 | tenantId, orderId | None | None | unique tenantId/orderId |
| Q5 | tenantId | totalMinor | createdAt | Compare ESR vs ERS |

## 14. Partial, Sparse, and Unique Indexes

A MongoDB **partial index** includes only documents matching the declared filter expression:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    createdAt: -1,
    orderId: -1
  },
  {
    partialFilterExpression: {
      status: "PENDING"
    }
  }
);
~~~

If PENDING is a small slice of the collection, this index shrinks storage and serves queue queries well. However, it cannot serve queries needing **all statuses**, because the index omits other documents.

A **sparse index** filters based on field presence, which differs from a partial index. A **unique index** enforces uniqueness across keys in the indexed set. These index options cannot be substituted interchangeably.

Example username uniqueness per tenant:

~~~javascript
db.users.createIndex(
  {
    tenantId: 1,
    usernameNormalized: 1
  },
  {
    unique: true
  }
);
~~~

Define **usernameNormalized** using explicit Unicode normalization and case-folding rules. For unique indexes, audit missing/null values, sparse/partial semantics, and historical data before creation; do not assume records missing a field are always allowed to coexist.

When an index already starts with `tenantId`, a standalone single-field index on `tenantId` can sometimes be redundant. Still, drop it only after checking usage/plans and confirming they do not differ in **unique, partial, sparse, collation**, or operational purpose.

## 15. Arrays and Multikey Indexes

MongoDB creates a **multikey index** when an indexed field is an array:

~~~json
{
  "productId": "P-100",
  "tenantId": "T1",
  "tags": ["steel", "vacuum", "bottle"]
}
~~~

~~~javascript
db.products.createIndex({
  tenantId: 1,
  tags: 1
});
~~~

A multikey index supports querying elements of `tags`, though many array items generate many index entries. When indexing multiple array fields, MongoDB enforces **specific compound multikey constraints**; do not assume arbitrary combinations of two array fields are valid.

A logical scenario:

~~~json
{
  "variants": [
    { "color": "red", "size": "S" },
    { "color": "blue", "size": "L" }
  ]
}
~~~

If you need a variant that is simultaneously **red** and **size L**, do not allow `red` to match the first element and `L` to match the second. Use **$elemMatch** to bind conditions to the same array element:

~~~javascript
db.products.find({
  variants: {
    $elemMatch: {
      color: "red",
      size: "L"
    }
  }
});
~~~

Compound multikey indexes can affect sorting, covering eligibility, and index size; always check `explain` for the real query.

## 16. Collation, Unicode, and Data Types Affect Ordering

An index sorts strings using the database's comparison rules and collation. For example:

~~~text
"An"
"an"
"Án"
"Anh"
~~~

Ordering and equality can vary by locale, case sensitivity, and accent sensitivity. If a query specifies a collation incompatible with the index, filter/sort effectiveness can change.

Things to standardize:

- Is a field a string or a number? **"100"** and **100** do not share the same ordering or type.
- Are dates stored as Date types or strings? Timestamp strings with mixed timezones or precision can sort incorrectly.
- Is Unicode normalized before storing usernames/keys?
- Are null, missing, and mixed types permitted?
- Do the query and index share the same collation?
- When changing schema or collation, does the index need rebuilding?

Never index unnormalized date strings and assume chronological order will always hold.

## 17. Indexes and Keyset Pagination

API fetching the 20 newest orders by tenant/status:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "PAID"
})
.sort({
  createdAt: -1,
  orderId: -1
})
.limit(20);
~~~

The index can be:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  orderId: -1
});
~~~

The cursor holds **lastCreatedAt** and **lastOrderId** of the last record on the page. The next page can use the predicate:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "PAID",
  $or: [
    {
      createdAt: {
        $lt: new Date("2026-11-14T10:30:00Z")
      }
    },
    {
      createdAt: new Date("2026-11-14T10:30:00Z"),
      orderId: { $lt: "O-9001" }
    }
  ]
})
.sort({
  createdAt: -1,
  orderId: -1
})
.limit(20);
~~~

This illustrates keyset pagination; the `$or` condition and index usage must be verified with `explain`. If `orderId` is not a string, compare using its actual type.

With deep **OFFSET/SKIP**, the engine may have to walk through many index entries just to discard them; additionally, inserts/deletes between pages can shift positions. Keyset mitigates that issue, though it **does not automatically provide a consistent snapshot** across a sequence of requests. Cursors should be signed/validated so callers cannot tamper with tenant or sort conditions.

## 18. Multi-Tenancy and Index Boundaries

In multi-tenant systems, most queries should carry `tenantId` derived from authenticated context:

~~~text
tenantId + orderId
tenantId + customerId + createdAt
tenantId + status + createdAt
tenantId + categoryId + price
~~~

A compound index starting with `tenantId` is often a strong choice because many queries share that prefix. However, **putting `tenantId` in an index does not automatically provide authorization**; the backend must verify the caller has permission on that tenant.

Also keep in mind:

- One large tenant can dominate index entries and traffic.
- System-wide admin queries may omit `tenantId` and need a separate path.
- Uniqueness may be per-tenant or global and must be stated explicitly.
- The shard key is not necessarily the same as a compound index key.
- A good per-shard index does not eliminate network fan-out if queries hit many shards.

Never confuse a **logical access path** with **physical distribution**.

## 19. DynamoDB: PK/SK Is Not a MongoDB Compound B-Tree Index

DynamoDB uses a **partition key (PK)** and optional **sort key (SK)**. It does not let you declare arbitrary multi-field compound B-tree indexes like MongoDB.

Example:

~~~text
PK = TENANT#T1#CUSTOMER#C42
SK = ORDER#2026-11-14T10:30:00Z#O-9001

status = PAID
totalMinor = 250000
~~~

Query:

~~~text
KeyConditionExpression:
    PK = TENANT#T1#CUSTOMER#C42
    AND begins_with(SK, ORDER#)

ScanIndexForward = false
Limit = 20
~~~

Core principles:

1. A Query requires equality on the **partition key** of the table or index being queried.
2. You can add supported conditions on the sort key: equality, prefix, range, etc.
3. Order within the same partition follows SK; **ScanIndexForward** sets traversal direction.
4. **FilterExpression** filters items after reading via key conditions; it does not turn non-key predicates into an index seek.
5. `Limit` does not guarantee that many rows remain after filtering; handle **LastEvaluatedKey**.
6. Querying multiple partitions does not provide a global sort order automatically.

### Packing Multiple Components Into SK

~~~text
SK = STATUS#PAID#DATE#2026-11-14T10:30:00Z#ORDER#O-9001
~~~

Component order inside the SK string dictates prefix queryability:

- **STATUS before DATE** favors knowing the status first and reading by time.
- **DATE before STATUS** favors time ranges, but cannot contiguously locate all items of a single status.
- Date format, timezone, sort direction, and tie-breakers must align with **lexicographical order** of the key.

This is an analogy in **prefix thinking**, not the same internal mechanism as a MongoDB compound index.

## 20. DynamoDB: GSI, LSI, Projection, and Consistency

If the base PK serves lookups by `orderId`:

~~~text
PK = TENANT#T1#ORDER#O-9001
SK = META

GSI1PK = TENANT#T1#CUSTOMER#C42
GSI1SK = ORDER#2026-11-14T10:30:00Z#O-9001
~~~

A **GSI** on `GSI1PK/GSI1SK` provides a customer history query path. However, GSIs incur storage/write costs and update **asynchronously**. Queries on a GSI use **eventually consistent reads**; strongly consistent reads are not supported on GSIs.

| Structure | Role | Trade-off |
| --- | --- | --- |
| Base PK/SK | Exact lookup and Query on primary key | Cannot arbitrarily query non-key fields |
| GSI | Access by alternate key | Write/storage overhead; async updates |
| LSI | Alternate sort path within the table's partition key | Different limits/lifecycle from GSI |
| Projection | Fields available directly in index | Increases index size or requires another read path |
| FilterExpression | Post-key-access filtering | Does not eliminate read cost like key conditions |
| Scan | Traversal without key condition | Usually unsuitable for high-frequency APIs |

Do not blindly create a GSI partition key **STATUS#PAID** across all tenants if it funnels load onto a hot key. Consider tenant/store/time bucketing.

DynamoDB uses **a single SK** with forward/reverse scan; you cannot independently specify mixed ASC/DESC directions for multiple logical components inside SK like a MongoDB compound index. If mixed sorting is required, design appropriate key encoding or a dedicated read model.

## 21. Cassandra/ScyllaDB: Partition and Clustering Keys

In CQL:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

Query:

~~~sql
SELECT created_at, order_id, status, total_minor
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 50;
~~~

Meaning:

- **(tenant_id, customer_id, month_bucket)** is the composite partition key: routes to the partition.
- **created_at** is the first clustering column: orders by time within the partition.
- **order_id** is the next clustering column: deterministic tie-breaker on equal timestamps.
- **CLUSTERING ORDER BY** defines traversal order across clustering columns.
- Reading history spanning more than one month may require querying multiple partitions and merging/paginating in the application tier.

### Prefix Rules in Clustering

A range condition on **created_at** within an identified partition can be an efficient access path:

~~~sql
SELECT created_at, order_id, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
LIMIT 50;
~~~

If a query needs to filter only **status=PAID** system-wide, this customer/month table does not natively support it because it lacks a routing path. You need an **access-pattern-specific table**, a suitable secondary index, or a search/read model.

CQL enforces specific rules for equality, `IN`, ranges, and `ORDER BY` by version. **Cassandra/ScyllaDB secondary indexes or SAI cannot be treated as identical to a MongoDB compound B-tree.** Indexing and optimizer features vary across products and versions—verify against specific documentation.

## 22. Redis: Key Patterns and Sorted Sets

Redis has no automatic compound B-tree collection index over arbitrary hash fields. Access paths are typically engineered via **key names** or auxiliary structures:

~~~text
order:T1:O-9001             -> Hash/String details.
orders-by-customer:T1:C42  -> Sorted set of order IDs.
orders-by-status:T1:PAID   -> Sorted set or Set.
~~~

Example:

~~~redis
ZADD orders-by-customer:T1:C42 1763000000 O-9001
ZREVRANGE orders-by-customer:T1:C42 0 19
~~~

The score is illustrative only; do not assume it matches a specific timestamp unit without verification. When scores collide, Redis orders members lexicographically; if stable multi-dimensional sorting is needed, design the member/score encoding or pagination strategy accordingly.

Considerations:

- Sorted sets must be updated whenever source items are added, deleted, or modified.
- One system-wide key can become a huge hot key.
- TTLs and auxiliary read models do not stay synchronized with sources automatically.
- Using **`KEYS order:*`** for regular queries easily causes severe load issues.
- Set/ZSET intersections are not equivalent to compound B-tree indexes in sorting behavior or cost.

**The shared mindset is designing structures for access patterns**, not blindly applying ESR rules to Redis keys.

## 23. Search Engines: Inverted Indexes Differ from Ordered Compound Indexes

In Elasticsearch/OpenSearch, fields such as `category`, `status`, and `brand` are looked up via **inverted indexes**. Filters are combined over document sets, without needing a MongoDB-style compound key **(category, brand, price)**.

~~~text
category=drinkware -> document IDs
brand=alpha        -> document IDs
price 100..250     -> document IDs in range
~~~

However, sorting by price, date, or relevance carries its own costs. Inspect mappings, doc values, index sorting, shard distribution, and pagination methods like `search_after` per product capabilities. For full-text fields, analyzers and tokenization behave differently from exact keyword equality.

Search indexes are usually **lagging mirrors** of the source of truth. Never rely on a filtered search result to decide uniqueness, inventory availability, or transaction permissions when stronger consistency is required.

## 24. Index Types Are Not Interchangeable

| Index/structure type | Typically fits | Does not automatically fit |
| --- | --- | --- |
| Ordered B-tree | Equality, range, key-order sorting | Arbitrary filter/sort combinations |
| Hashed | Equality/routing by hash | Range sorting on original values |
| Inverted/text | Tokens, keywords, full-text | Leftmost-prefix B-tree seeking |
| Geospatial | Distances and geographic regions | Arbitrary sorting on other fields |
| Multikey | Array membership | Scalar-equivalent sorting/covering in all cases |
| Partial | Queries strictly inside filter predicate | Queries needing records outside the filter |
| Unique | Key uniqueness constraints | Multi-record cross-entity invariants |
| TTL/expiration | Lifecycle management | General-purpose multi-dimensional sort index |
| Sorted set | Ordering by score/member | Ad-hoc multi-attribute queries |

Before choosing an index, verify **how the actual engine organizes keys**, rather than inferring from generic names.

## 25. Explain: Evidence Instead of Guesswork

In MongoDB:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "PAID",
  createdAt: {
    $gte: new Date("2026-11-01T00:00:00Z")
  }
})
.sort({
  createdAt: -1,
  orderId: -1
})
.limit(20)
.explain("executionStats");
~~~

Things to examine:

| Metric/operator | Question |
| --- | --- |
| **IXSCAN/indexName** | Which index was selected? |
| **indexBounds** | Do predicates bound the key range tightly? |
| **COLLSCAN** | Is a full collection scan occurring? |
| **FETCH** | Are source documents being fetched? |
| **SORT** | Is there an in-memory sort outside the index? How much data? |
| **nReturned** | How many records are returned? |
| **totalKeysExamined** | How many index entries were inspected? |
| **totalDocsExamined** | How many source documents were read? |
| **executionTimeMillis** | Latency of this run in the current environment? |

Illustrative comparison:

~~~text
Query A:
    nReturned = 20
    totalKeysExamined = 45
    totalDocsExamined = 20

Query B:
    nReturned = 20
    totalKeysExamined = 850000
    totalDocsExamined = 180000
~~~

Both return 20 rows, yet their access costs differ enormously. Never judge from a single `executionTimeMillis` reading on a warm cache; inspect the plan and p95/p99 latency on a realistic dataset with concurrent writes.

## 26. Many Indexes Increase Write Amplification

When inserting or updating a document, the engine must maintain every affected index. Multi-field indexes, multikey indexes, or numerous auxiliary structures can increase:

- Disk, RAM/page cache, and metadata usage.
- CPU for inserts, updates, and deletes.
- Index entries added/removed when `status` or `category` changes.
- Replication and background/compaction activity depending on the engine.
- Index build/rebuild durations.
- Backup, operational, and migration costs.

Hypothetical calculation:

~~~text
10 million orders
One logical index entry ~80 bytes

One index:
    10,000,000 * 80 bytes ~= 763 MiB logical payload

Five similar indexes:
    ~= 3.73 GiB logical payload
~~~

This is **not actual physical disk usage**, because compression, index structures, multikey fan-out, replication, and engine overhead also apply.

A rarely queried index still consumes write resources. Yet **never drop an index solely for low query count**: it may serve a rare but critical job or enforce a unique constraint.

## 27. Index Keys Differ from Shard Keys

In a distributed cluster:

~~~text
Client query
    |
    v
Query router
   / | \
Shard1 Shard2 Shard3
   \ | /
 Merge / sort / limit
~~~

A compound index can optimize finding and sorting **within each shard**, yet if the query lacks a matching shard key, it may still have to hit multiple shards. Network and merge overhead can dominate.

Distinguish:

- **Index key:** orders/locates entries to serve queries.
- **Shard/partition key:** determines physical data distribution.
- **Query predicate:** does it carry enough information for narrow routing?
- **Global order:** taking top-N across shards requires appropriate merging.

In DynamoDB/Cassandra, the partition key is directly part of the access path. In a MongoDB sharded cluster, the shard key and secondary compound indexes can be independent designs. A locally optimal query can still be slow under scatter-gather.

## 28. Workload-Based Index Benchmarking

Suppose test data contains 10 million orders, several very large tenants, and `status = PAID` dominates. The test suite should include:

| Test | Query | What to verify |
| --- | --- | --- |
| A | Lookup `tenant + orderId` | Exact lookup and uniqueness |
| B | `tenant + status + sort time` | ESR and prefix behavior |
| C | `tenant + sort time`, no status | Whether a suitable timeline index exists |
| D | `tenant + total range + sort time` | ESR vs ERS |
| E | Customer history, multi-page cursor | Stability of order and latency |
| F | Rare vs common status | Selectivity difference |
| G | Mixed inserts/updates | Write amplification |
| H | Very large tenant | Hot key/shard and p99 |
| I | Index build under traffic | Operational impact |
| J | Drop/rebuild with rollback | Service continuity |

Metrics to capture:

~~~text
query_latency_p50/p95/p99
offered_rps
successful_rps
timeout_ratio
keys_examined
docs_examined
rows_returned
sort_stage_memory
index_size_bytes
index_cache_hit_ratio
write_latency
shard_fanout
hot_partition_utilization
index_build_duration
~~~

Measurements must be tied to **dataset, query shape, topology, version, and load**. An index that is "faster in a demo" is not enough to finalize production design.

## 29. Illustrative Acceptance Matrix

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Lookup returns correct record and tenant | Auth + query tests |
| AC-02 | Stable `createdAt/orderId` ordering | Tests with identical timestamps |
| AC-03 | Critical query p95 within SLO | End-to-end load test |
| AC-04 | Keys examined within budget | `explain` across multiple tenant profiles |
| AC-05 | Index-sorted queries avoid unexpected large `SORT` stages | `explain` / operator metrics |
| AC-06 | Read/write latency meets targets under mixed workload | Concurrent workload test |
| AC-07 | Index size and build cost within budget | Storage/build benchmark |
| AC-08 | Hot tenant does not destabilize cluster | Key-skew stress test |
| AC-09 | Unique constraints hold under concurrent writes | Concurrent insert test |
| AC-10 | Index rollout/rebuild causes no data loss | Migration + rollback drill |

Concrete thresholds must be approved by the project. Do not treat this table as an actual benchmark.

## 30. Index Selection Process

~~~mermaid
flowchart TD
    A[List queries and frequencies] --> B[Classify equality, range, sort, limit]
    B --> C[Choose database and access paths]
    C --> D{Ordered compound index?}
    D -->|Yes| E[Prefix, ESR/ERS, sort directions]
    D -->|No| F[PK/SK, secondary index, or read model]
    E --> G[Measure selectivity, skew, multikey, collation]
    F --> G
    G --> H[Explain/tracing on representative data]
    H --> I[Benchmark mixed reads and writes]
    I --> J{Meets correctness, latency, and cost?}
    J -->|No| K[Adjust index or data model]
    K --> H
    J -->|Yes| L[Roll out, monitor, and document contract]
~~~

Practical workflow:

1. **Specify complete queries:** inputs, filters, ranges, sorts, projections, limits, and cursors.
2. **Group access patterns:** which queries can share an index?
3. **Account for the product:** MongoDB ordered index, DynamoDB PK/SK/GSI, CQL partition/clustering, Redis, or search.
4. **Choose component order:** equality prefix, sort, and range via ESR/ERS candidates.
5. **Check edge cases:** null/missing, unique, partial, multikey, collation, hot tenants.
6. **Inspect plans:** index bounds, scans, sorts, fetches, shard fan-out.
7. **Benchmark under load:** p95/p99, throughput, resources, write amplification.
8. **Roll out safely:** build indexes per product capabilities, monitor, and keep a rollback plan.
9. **Monitor long-term:** as dataset and query shapes evolve, old optimizations may stop fitting.

## 31. Exercise: Designing Indexes for a Product Catalog

Given document:

~~~json
{
  "productId": "P-100",
  "tenantId": "T1",
  "categoryId": "drinkware",
  "brandId": "B12",
  "status": "ACTIVE",
  "priceMinor": 125000,
  "ratingAverage": 4.6,
  "createdAt": "2026-11-14T10:30:00Z",
  "tags": ["steel", "vacuum"]
}
~~~

Queries:

~~~text
Q1: lookup product by tenantId + productId.
Q2: tenant + category, sort price ASC.
Q3: tenant + status ACTIVE, sort createdAt DESC.
Q4: tenant + category + price range, sort rating DESC.
Q5: tenant + tags containing steel.
Q6: tenant + brand, sort createdAt DESC.
~~~

### Task A — Propose a Candidate Index for Q2

~~~javascript
db.products.createIndex({
  tenantId: 1,
  categoryId: 1,
  priceMinor: 1,
  productId: 1
});
~~~

Explain why `tenant/category` equality predicates come first, `price` provides the sort, and `productId` acts as a tie-breaker. Determine which queries can still use this index when `category` is omitted.

### Task B — Compare ESR vs ERS for Q4

~~~javascript
// A: sort rating before price range.
db.products.createIndex({
  tenantId: 1,
  categoryId: 1,
  ratingAverage: -1,
  productId: 1,
  priceMinor: 1
});

// B: price range before rating sort.
db.products.createIndex({
  tenantId: 1,
  categoryId: 1,
  priceMinor: 1,
  ratingAverage: -1,
  productId: 1
});
~~~

If the price range is wide, A may be better for returning results in rating order. If the price range is very narrow, B may shrink candidates first and sort afterward. Verify with `explain` and benchmarks.

### Task C — Choose Paths for Q3/Q5

~~~javascript
db.products.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  productId: -1
});

db.products.createIndex({
  tenantId: 1,
  tags: 1
});
~~~

Discuss multikey behavior, cost of updating `tags`, sorting capability, and how to avoid adding redundant indexes.

### Task D — Measure

Across both large and small tenants, record:

- `nReturned` / `totalKeysExamined` / `totalDocsExamined`;
- Whether `SORT`/`FETCH` stages appear;
- p95/p99 latency for each query;
- Index storage, write throughput, and field update cost;
- Behavior when 20 products share identical `price` or `createdAt`;
- Ability to paginate without duplicates or gaps per contract.

## 32. Common Misconceptions

**"A query has three fields, so create an index in the order they appear in the request."** JSON filter order is not a rule for compound index design. Analyze equality, sort, range, and workload.

**"The most selective field must always go first."** Not universally; query prefixes, sort order, and index reuse also matter.

**"Index (A, B, C) works just as well for (B, C)."** Without the leading prefix, range seeking on B, C is not directly supported.

**"Having a single-field index on every field equals a compound index."** Intersection does not automatically provide sort order and carries its own cost.

**"A range before a sort still guarantees sorted output."** Not by default when the range spans multiple values.

**"Declaring DESC means it cannot be read ASC."** Reverse traversal can invert the full order; mixed sort directions across multiple fields require a matching pattern.

**"LIMIT 20 means the engine reads only 20 entries."** When filters/sorts do not align with the index, far more entries may be scanned before returning 20.

**"Having the field names in the index makes it a covered query."** Covering also depends on projection, multikey arrays, `_id`, and engine rules.

**"A unique index protects every invariant."** It enforces key uniqueness, not inventory counts or multi-record transactions.

**"Every NoSQL database has compound B-trees like MongoDB."** DynamoDB, Cassandra, Redis, and search indexes operate on different mechanisms.

**"The more indexes, the better."** Every index adds storage, write, and operational cost.

**"Fast on a small dataset means the query is already optimized."** Measure key skew, concurrent writes, and p99 on representative data.

## Conclusion

**Single-field indexes** fit when queries access a selective field without complex sorting. **Compound indexes** organize multiple fields in a defined order to serve queries that **filter, sort, limit, and paginate**. On ordered compound indexes, the **leftmost prefix rule** determines which predicates can bound key ranges efficiently; **Equality–Sort–Range (ESR)** guides field placement, though it should always be compared against ERS when range predicates are highly selective.

In NoSQL, the most important rule is **never applying one index rule blindly across every technology**: MongoDB provides ordered compound indexes; DynamoDB uses PK/SK/GSIs; Cassandra/ScyllaDB rely on partition and clustering keys; Redis relies on keys and auxiliary structures; search engines rely on inverted indexes and distinct algorithms.

A reliable workflow is to **list queries first, design access paths around equality/range/sort, inspect explain plans, benchmark on large datasets under mixed load, and only then finalize component order**. A good index does not merely make a query faster; it returns the right data in the promised order within acceptable read, write, and operational budgets.
