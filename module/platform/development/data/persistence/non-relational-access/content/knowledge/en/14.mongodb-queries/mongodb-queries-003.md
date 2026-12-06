# Projection, Sort, Limit, and Keyset Pagination

## Learning Objectives

After completing this lesson, you will be able to:

- Build MongoDB queries combining **filter, projection, sort, and limit** with the exact semantics of each component.
- Distinguish reducing returned fields (*projection*) from bounding returned document count (*limit*), avoiding accidental leakage of unauthorized data.
- Design **deterministic** sort orders using primary sort fields and a unique tie-breaker.
- Explain why `skip`/offset slows down on deep pages and can shift pages when data changes.
- Write **keyset/seek pagination** predicates across multiple fields with mixed sort directions and generate safe cursors.
- Implement query APIs with the **MongoDB Java Sync Driver** and verify compound indexes using `explain("executionStats")`.
- Test equal timestamps, documents created/deleted between pages, invalid cursors, other tenants, and non-snapshot result changes.

## 1. Context of the Lesson

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses multiple NoSQL models: document via MongoDB, key-value via Redis, wide-column via Cassandra, and graph via Neo4j. This lesson in the **MongoDB Queries** chapter focuses on reading a set of documents matching conditions and returning paginated results through an API.

Suppose a sales system stores orders in the `orders` collection:

~~~javascript
{
  _id: "o-101",
  tenantId: "shop-a",
  orderNo: "SO-2026-0101",
  customerId: "c-21",
  status: "PAID",
  createdAt: ISODate("2026-11-29T08:30:00.000Z"),
  totalAmountMinor: NumberLong(780000),
  shippingAddress: {
    recipient: "Customer A",
    line1: "Shipping Address"
  },
  internalNote: "Requires manual review",
  version: NumberLong(7)
}
~~~

The API must satisfy the requirement:

> List the **20 newest `PAID` orders of the logged-in tenant**, allow advancing to the next page, and return only ID, order number, creation time, and amount.

Expected output:

~~~json
{
  "items": [
    {
      "id": "o-101",
      "orderNo": "SO-2026-0101",
      "createdAt": "2026-11-29T08:30:00Z",
      "totalAmountMinor": 780000
    }
  ],
  "nextCursor": "opaque-signed-token-or-null",
  "hasMore": true
}
~~~

Do not solve this by running `find()` unfiltered, fetching the whole collection into Java, sorting in memory, and slicing 20 items. MongoDB must perform **filtering, sorting, and limiting** server-side with an appropriate index; Java only decodes the data actually needed.

### 1.1. Query Pattern to Specify Explicitly

~~~text
Operation: orders.listPaid
Scope: tenantId from security context
Filter: tenantId = ? AND status = PAID
Sort: createdAt DESC, _id ASC
Projection: _id, orderNo, createdAt, totalAmountMinor
Page size: 1..100, default 20
Cursor: last createdAt + last _id + filter binding
Consistency: list may change between requests
Auth: do not allow caller to pick another tenantId
~~~

This design dictates index selection, cursor format, and pagination correctness. Simply saying "sort newest first" without specifying how ties on `createdAt` are resolved leads to nondeterministic ordering.

## 2. Stages of a MongoDB Query

### 2.1. `find`: Identifying Candidate Documents

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
});
~~~

Filters execute **on the server**. In multi-tenant systems, `tenantId` must come from the authenticated context—never trust an arbitrary value from a client query parameter.

Key operators to know:

| Operator | Meaning | Example |
| --- | --- | --- |
| Equality | Matches field value | `{status: "PAID"}` |
| `$in` | Belongs to value set | `{status: {$in:["PAID","SHIPPED"]}}` |
| `$gte`, `$gt` | Greater than or equal, greater than | `{createdAt: {$gte: ISODate(...)}}` |
| `$lte`, `$lt` | Less than or equal, less than | `{createdAt: {$lt: ISODate(...)}}` |
| `$and` | Combines conditions | `{$and:[{tenantId:"shop-a"},{status:"PAID"}]}` |
| `$or` | Any branch matches | Used for multi-field cursors |
| `$exists` | Field present or missing | `{deletedAt: {$exists:false}}` |

Never assemble JSON queries from raw user strings when builders and field allowlists can be used. Clearly separate **filtering** from **projection**: excluding a field from the projection does not exclude documents containing that field from search matches.

### 2.2. `projection`: Selecting Fields to Return

~~~javascript
db.orders.find(
  { tenantId: "shop-a", status: "PAID" },
  {
    _id: 1,
    orderNo: 1,
    createdAt: 1,
    totalAmountMinor: 1
  }
);
~~~

The output **omits** `shippingAddress`, `internalNote`, `customerId`, and `version` because the projection retains only the listed fields.

Projection limits returned data volume; it **does not replace authorization**. The user must be authorized to read those documents in the first place, and sensitive fields should never be queried or returned unconditionally on public API paths.

### 2.3. `sort`: Defining Order

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({
  createdAt: -1,
  _id: 1
});
~~~

- `1` means ascending.
- `-1` means descending.
- `createdAt: -1` puts the newest orders first.
- `_id: 1` acts as a **tie-breaker** when multiple documents share the same creation time.

Field order in `sort` matters. Reversing it to `{_id:1,createdAt:-1}` prioritizes ID ahead of timestamp, no longer yielding a newest-first list.

### 2.4. `limit`: Bounding Returned Documents

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({
  createdAt: -1, _id: 1
}).limit(20);
~~~

`limit(20)` caps results at up to 20 documents. It does not guarantee 20 results exist; the tenant might only have 8 `PAID` orders.

Calling **`limit` without `sort`** does not guarantee "the 20 newest orders". An order that appears right on a small dataset is not guaranteed to remain stable when the query planner changes or the collection grows.

### 2.5. Combining All Four Components

~~~javascript
db.orders.find(
  {
    tenantId: "shop-a",
    status: "PAID"
  },
  {
    _id: 1,
    orderNo: 1,
    createdAt: 1,
    totalAmountMinor: 1
  }
).sort({
  createdAt: -1,
  _id: 1
}).limit(20);
~~~

This is the baseline query for the lesson. MongoDB may physically optimize execution order via the query planner, but the **result semantics** are: the set of documents matching the filter, projected to the specified fields, sorted, and limited.

## 3. Projection: Smaller and Safer, but Rules Must Be Understood

### 3.1. Inclusion and Exclusion

Inclusion projection:

~~~javascript
// _id is included by default unless explicitly excluded.
db.orders.find(
  { tenantId: "shop-a" },
  { orderNo: 1, status: 1 }
);
~~~

If `_id` is not wanted:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { _id: 0, orderNo: 1, status: 1 }
);
~~~

Exclusion projection:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { internalNote: 0, shippingAddress: 0 }
);
~~~

**Do not mix inclusion and exclusion for regular fields in the same projection.** The well-known exception is `_id: 0` alongside included fields. Special projection operators have their own rules and should be checked in version-specific documentation.

| Projection | Accurate interpretation |
| --- | --- |
| `{orderNo:1,status:1}` | Only these fields plus `_id` |
| `{_id:0,orderNo:1}` | Only `orderNo`, without `_id` |
| `{internalNote:0}` | All other fields except `internalNote` |
| `{orderNo:1,internalNote:0}` | Not a valid standard inclusion/exclusion combination |
| `{}` | No projection field restriction; returns full document |

**Recommendation for public APIs:** Prefer allowlist inclusion projections. Exclusion projections can accidentally leak newly added schema fields if the exclusion list is not updated.

### 3.2. Nested Fields and Arrays

Document contains:

~~~javascript
{
  customer: {
    id: "c-21",
    displayName: "Nguyễn A",
    email: "example@example.com"
  },
  tags: ["fragile", "priority", "export"]
}
~~~

Select only one nested field:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { "customer.displayName": 1, _id: 0 }
);
~~~

The result retains the nested object structure, containing only `customer.displayName` along the projected path. To flatten field names or compute values, use aggregation `$project` with supported expressions.

Limiting array elements:

~~~javascript
db.orders.find(
  { tenantId: "shop-a" },
  { tags: { $slice: 2 }, orderNo: 1 }
);
~~~

`$slice` in a projection limits array elements inside each **returned document**. It **does not** limit the number of documents returned by the query. To get at most 20 documents, `limit(20)` is still required.

### 3.3. Covered Queries and Document Fetch Cost

An index can contain all fields needed by the filter, sort, and projection, allowing certain queries to be served purely from the index without fetching full documents (*covered query*). However:

- Adding every field to an index is not always beneficial: larger indexes increase write cost, RAM/disk usage, and maintenance overhead.
- Queries involving arrays, collations, special predicates, or projections outside the index may still require `FETCH`.
- For small documents and a page size of 20, fetching a few documents can be cheaper than maintaining a very wide index.

Therefore, **measure `totalDocsExamined`, `totalKeysExamined`, and `nReturned`** before optimizing by adding more fields to an index.

### 3.4. Projection Is Not the Sole Security Mechanism

Suppose a user is only allowed to view `shop-a` orders; an inclusion projection selecting the exact four fields is still broken if the filter allows reading `shop-b` documents.

Defense in depth requires combining:

1. Extracting the tenant from a trusted token/security context.
2. Enforcing the tenant predicate in the filter.
3. Allowing only API-defined fields, sorts, and filters.
4. Mapping to a dedicated DTO instead of serializing raw `Document` objects.
5. Controlling logs, traces, debug queries, and audits.

## 4. Sort Must Be Deterministic for Correct Pagination

### 4.1. A Timestamp Is Not Necessarily Unique

Suppose:

| `_id` | `createdAt` (UTC) |
| --- | --- |
| `o-102` | 08:30:00.000 |
| `o-103` | 08:30:00.000 |
| `o-101` | 08:30:00.000 |
| `o-104` | 08:29:00.000 |

Sorting solely by `{createdAt:-1}` leaves the order among `o-101`, `o-102`, and `o-103` undefined. MongoDB does not guarantee consistent ordering across repeated queries for documents sharing the same sort key.

Adding `_id:1`:

~~~text
Sort: createdAt DESC, _id ASC

08:30:00.000  o-101
08:30:00.000  o-102
08:30:00.000  o-103
08:29:00.000  o-104
~~~

Because `_id` is unique, every document has a deterministic position **as long as filter and sort values do not change**. This is essential for keyset pagination.

### 4.2. Tie-Breaker Must Have Consistent Data Types

If `_id` is stored as `ObjectId`, ordering follows BSON `ObjectId` comparison. If stored as string, ordering follows string comparison under the applicable collation. Never take `ObjectId.toHexString()` as a cursor and filter against a string if the stored field is actually a BSON `ObjectId`.

Examples throughout this lesson use **string** `_id` values so the Java code stays concise. In production projects, pick and keep a consistent `_id` codec across writes, sorts, cursors, and filters.

### 4.3. Sort Fields Should Be Immutable

If `createdAt` is mutable, a document shown on the first page could move past the cursor and reappear later; an unseen document could move ahead of the cursor and be skipped.

For creation-history pagination:

- `createdAt` is set server-side on creation and treated as **immutable**.
- `_id` is unique and immutable.
- If sorting by `updatedAt` or a continuously changing score, accept dynamic-list semantics or pick a snapshot/materialization strategy.

### 4.4. Collation and String Sorting

Sorting on `orderNo`, user names, or descriptions can depend on collation. A query collation incompatible with the index collation can prevent the sort from using the index as expected.

For cursors, value comparisons must use **the same collation and BSON type** as the sort. Otherwise, a token built under ordering A and queried on the next page under ordering B can drop or repeat items.

## 5. `skip`/Offset vs. Keyset/Seek Pagination

### 5.1. Offset Pagination

Example requesting page 101, 20 per page:

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({
  createdAt: -1, _id: 1
}).skip(2000).limit(20);
~~~

Offset is easy to grasp, yet has two drawbacks:

**Deep-page cost:** The server typically has to step through a number of results proportional to the skipped portion before returning the page. Having an index does not make `skip(200000)` a free jump straight to the logical offset.

**Page drift when data changes:** If a new order is inserted at the top of the list between page 1 and page 2, subsequent documents' offsets shift. Clients can observe duplicates or skipped items across two requests.

`skip` still fits small lists, internal tools, depth-limited pagination, or use cases truly needing random page-number jumps. But for long timelines, feeds, and large-data APIs, keyset pagination is usually preferable.

### 5.2. Keyset Pagination Anchors on the Last Returned Item

Instead of saying "skip 2000 documents", the client says:

> Give me up to 20 orders **after** `(createdAt, _id)` of the last element from the previous page, in the same order.

With sort:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

If the cursor is at `createdAt = T`, `_id = I`, an element **after the cursor** satisfies:

\[
(createdAt < T)
\quad \lor \quad
(createdAt = T \land \_id > I)
\]

Why:

- `createdAt` is descending: older timestamps have values **less than** `T`.
- On equal timestamps: `_id` is ascending, so IDs **greater than** `I` come later.

### 5.3. First Page and Subsequent Page Queries

First page:

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}, {
  _id: 1, orderNo: 1, createdAt: 1, totalAmountMinor: 1
}).sort({
  createdAt: -1, _id: 1
}).limit(21);
~~~

Why `limit(21)` when page size is 20? Read **one extra sentinel element** to know whether a next page exists. If 21 are returned, return 20 items and build `nextCursor` from **the 20th item**, not the 21st.

Suppose the last returned item has:

~~~text
createdAt = 2026-11-29T08:00:00.000Z
_id       = o-105
~~~

Next page:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  $or: [
    {
      createdAt: {
        $lt: ISODate("2026-11-29T08:00:00.000Z")
      }
    },
    {
      createdAt: ISODate("2026-11-29T08:00:00.000Z"),
      _id: { $gt: "o-105" }
    }
  ]
}, {
  _id: 1, orderNo: 1, createdAt: 1, totalAmountMinor: 1
}).sort({
  createdAt: -1, _id: 1
}).limit(21);
~~~

The `$or` predicate implements lexicographic comparison across two fields with opposite sort directions. Using only `{createdAt: {$lt:T}}` would **skip** every document sharing the cursor's timestamp that has a greater `_id`.

### 5.4. A Small Data Walkthrough

~~~text
Order: createdAt DESC, _id ASC     pageSize = 2

T = 10:00    o-001
T = 10:00    o-002      <- last item of page 1
T = 10:00    o-003
T = 09:59    o-004
T = 09:59    o-005

Page 1: o-001, o-002
Cursor: (10:00, o-002)

Page 2 filter:
  createdAt < 10:00
  OR (createdAt = 10:00 AND _id > o-002)

Page 2: o-003, o-004
Cursor: (09:59, o-004)
Page 3: o-005
~~~

Logically, item order does not depend on whether an index exists; indexes govern **performance**. However, if the query lacks the matching sort or the cursor compares with the wrong type, pagination breaks.

### 5.5. The Pagination Key Is Not Always Just `_id`

If the API sorts solely by `_id`:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  _id: { $gt: "o-105" }
}).sort({ _id: 1 }).limit(21);
~~~

This is also keyset pagination. Yet it does not mean "newest first" unless IDs are generated strictly in the required chronological order. `ObjectId` embeds an approximate creation timestamp, but it should not substitute for a business timestamp field with its own semantics, especially when IDs arrive from multiple sources.

**Calling it "keyset pagination" does not mean blindly appending `WHERE _id > lastId` to every query.** The predicate must mirror the **entire sort key**.

## 6. Designing Compound Indexes for Filter and Sort

### 6.1. Candidate Index

Given:

~~~javascript
db.orders.find({
  tenantId: "shop-a", status: "PAID"
}).sort({ createdAt: -1, _id: 1 }).limit(20);
~~~

A strong candidate index:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: 1
  },
  { name: "orders_tenant_status_created_id" }
);
~~~

The first two fields are **equality filters**; the trailing two match the sort order. MongoDB can seek to the key range for `(tenantId, status)` and traverse in `(createdAt DESC, _id ASC)` order.

**Note:** A secondary index does not automatically carry `_id` as a generally usable sort component; when relying on `_id` as a tie-breaker for deterministic sorting, include it explicitly in the index design and inspect the plan.

### 6.2. Field Order in an Index Is Not Arbitrary

| Index | Suitability for the query under study |
| --- | --- |
| `{tenantId:1,status:1,createdAt:-1,_id:1}` | Primary candidate for filter + sort |
| `{status:1,tenantId:1,createdAt:-1,_id:1}` | Can serve these two exact equality filters; evaluate other queries and prefix reuse |
| `{tenantId:1,createdAt:-1,_id:1,status:1}` | Prioritizes tenant order, but status is not in the equality prefix so it can scan more keys |
| `{createdAt:-1}` | Does not narrow tenant+status well on large collections |
| `{tenantId:1,status:1}` | Filters well, yet may require a separate sort |
| `{tenantId:1,status:1,createdAt:1,_id:-1}` | Can traverse index backward to support the exact opposite sort direction; verify real plan |

The **Equality–Sort–Range (ESR)** guideline is a helpful starting point, not an absolute law: selectivity, range predicates, other indexes, optimizer version, and data statistics all affect the chosen plan.

### 6.3. Using `explain` to Verify

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
}, {
  _id: 1, orderNo: 1, createdAt: 1, totalAmountMinor: 1
}).sort({
  createdAt: -1, _id: 1
}).limit(21).explain("executionStats");
~~~

Inspect:

- `winningPlan`: Which index is chosen? Is there `IXSCAN`, `FETCH`, `SORT`, `COLLSCAN`, or another plan shape?
- `totalKeysExamined`: How many index keys were traversed?
- `totalDocsExamined`: How many documents were fetched?
- `nReturned`: How many items were returned?
- `executionTimeMillis`: Timing for this test run, not a substitute for production API p95/p99.

A query returning 20 documents while scanning 500,000 keys warrants investigation. A query returning 20 documents while examining 20–30 keys is generally a good sign, though total workload and per-tenant distribution still matter.

Displayed stage shapes vary across MongoDB versions and query execution engines. Never treat the mere presence of `IXSCAN` as sufficient proof: **an index scan can still be very expensive** if the scanned key range is huge.

### 6.4. Partial Indexes and Soft Deletes

If the API **always** lists only non-deleted orders:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  deleted: false
}).sort({
  createdAt: -1, _id: 1
});
~~~

A partial index can help when most orders are soft-deleted:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: 1 },
  {
    name: "active_orders_by_tenant",
    partialFilterExpression: { deleted: false }
  }
);
~~~

The query must include predicates ensuring its result set is a subset of the documents covered by the partial index; otherwise, the optimizer cannot safely use that index. For example, normalizing `deleted:false` differs from treating a missing `deleted` field as active. Standardize the schema and keep filter semantics aligned.

Do **not** create a partial index for one predicate and forget that other APIs may also need to look up deleted orders.

### 6.5. Sharding and Scatter–Gather

In a sharded cluster, the index above aids access **within each shard**, while whether a query hits only one shard depends on the shard key and filter. If the filter does not allow targeted routing, the router may have to fan out to multiple shards and merge results.

Measure all of:

1. How many shards the query touches.
2. Keys/documents examined per shard.
3. Cluster-wide merge and sort cost.

Never assert "having a compound index guarantees querying only one shard".

## 7. Java Sync Driver: Implementing Cursor-Based Listing

### 7.1. Application-Layer Types

Example using Java 17, MongoDB Sync Driver, and `org.bson.Document`:

~~~java
import java.time.Instant;
import java.util.List;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
    }
}

record OrderCursor(Instant createdAt, String id) {
    OrderCursor {
        if (createdAt == null || id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order cursor");
        }
    }
}

record ListOrdersQuery(
        TenantId tenant,
        String status,
        int pageSize,
        OrderCursor after) {
    ListOrdersQuery {
        if (tenant == null || status == null || status.isBlank()) {
            throw new IllegalArgumentException("Invalid filter");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }
    }
}

record OrderSummary(
        String id,
        String orderNo,
        Instant createdAt,
        long totalAmountMinor) {}

record OrderPage(
        List<OrderSummary> items,
        OrderCursor nextCursor,
        boolean hasMore) {}
~~~

`OrderCursor` in code is a **validated internal structure**. Never let clients submit a raw JSON cursor and trust its `tenantId`, `status`, or conditions as valid.

### 7.2. Building Filters and Sorts with the Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderQueryAdapter {
    private final MongoCollection<Document> orders;

    MongoOrderQueryAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    OrderPage list(ListOrdersQuery query) {
        List<Bson> predicates = new ArrayList<>();
        predicates.add(Filters.eq("tenantId", query.tenant().value()));
        predicates.add(Filters.eq("status", query.status()));

        if (query.after() != null) {
            Date time = Date.from(query.after().createdAt());
            String id = query.after().id();

            predicates.add(Filters.or(
                    Filters.lt("createdAt", time),
                    Filters.and(
                            Filters.eq("createdAt", time),
                            Filters.gt("_id", id))));
        }

        Bson filter = Filters.and(predicates);
        Bson projection = Projections.include(
                "_id", "orderNo", "createdAt",
                "totalAmountMinor");
        Bson sort = Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.ascending("_id"));

        // Read 1 sentinel element to check if a next page exists.
        List<Document> documents = orders.find(filter)
                .projection(projection)
                .sort(sort)
                .limit(query.pageSize() + 1)
                .into(new ArrayList<>());

        boolean hasMore = documents.size() > query.pageSize();
        List<Document> visible = hasMore
                ? documents.subList(0, query.pageSize())
                : documents;

        List<OrderSummary> mapped = new ArrayList<>();
        for (Document doc : visible) {
            mapped.add(toSummary(doc));
        }

        OrderCursor next = null;
        if (hasMore && !mapped.isEmpty()) {
            OrderSummary last = mapped.get(mapped.size() - 1);
            next = new OrderCursor(last.createdAt(), last.id());
        }
        return new OrderPage(
                List.copyOf(mapped), next, hasMore);
    }

    private static OrderSummary toSummary(Document doc) {
        Date created = doc.getDate("createdAt");
        Number amount = doc.get("totalAmountMinor", Number.class);
        if (created == null || amount == null) {
            throw new IllegalStateException(
                    "Invalid stored order document");
        }
        return new OrderSummary(
                doc.getString("_id"),
                doc.getString("orderNo"),
                created.toInstant(),
                amount.longValue());
    }
}
~~~

Assumptions of the example:

- Collection `_id` uses **BSON string**, not `ObjectId`.
- `createdAt` is stored as a BSON Date with **millisecond** precision and is present on every paginated document.
- `totalAmountMinor` is an integer safely mappable to `long`; money is stored in minor units, never `double` for financial logic.
- `tenantId`, `status`, and `createdAt` follow a uniform schema; queries do not accept arbitrary operators from clients.
- Missing or wrong-typed fields are treated as **data corruption** to log and alert on, rather than silently skipping documents and shifting page boundaries.

`List.copyOf(mapped)` creates an immutable snapshot of the page in the application layer. It does **not** mean MongoDB provides a consistent snapshot across subsequent HTTP requests.

### 7.3. Why Must the Sentinel Not Be Returned to the Client?

Suppose page size is 3 and the query returns 4 documents:

~~~text
MongoDB returns: A, B, C, D
API returns:     A, B, C
nextCursor:      cursor(C)
hasMore:         true
~~~

`D` only proves more data follows; it must be returned on **the next page**, never used as the current page's cursor. Building the cursor from `D` would skip `D`.

When a query returns exactly 3 documents, you cannot tell whether a fourth exists without reading one extra item. That is why `limit(pageSize + 1)` is a standard pattern. With `pageSize` capped at 100, the query fetches at most 101 documents, avoiding excessive memory allocation.

### 7.4. Error Handling at the Boundary

Separate:

| Outcome | Interpretation |
| --- | --- |
| `items=[]`, query succeeded | No items matched the filter for the current page |
| `MongoTimeoutException` | Result unread; do not turn into an empty page |
| Infrastructure `MongoException` | `DEPENDENCY_UNAVAILABLE` or equivalent category |
| Wrong-typed `_id`/`createdAt` | `BAD_STORED_DATA`, do not pretend pagination ended |
| Invalid cursor signature | `INVALID_CURSOR`, do not query the database |
| Cursor from another tenant/status | `INVALID_CURSOR` per contract |

In particular, **an empty page after a cursor does not assert the whole collection has no orders**; it only means no more documents lie past that cursor under the filter/sort at read time.

## 8. A Cursor Is a Contract, Not Just Two Values

### 8.1. What Should a Cursor Carry?

A logical payload:

~~~json
{
  "formatVersion": 1,
  "tenantId": "shop-a",
  "status": "PAID",
  "createdAtMillis": 1795939200000,
  "lastId": "o-105",
  "pageSize": 20,
  "expiresAtEpochSeconds": 1795942800
}
~~~

These timestamps only illustrate the cursor schema. In implementation, the timestamp comes from the **last returned document** and token expiry is computed from server time. Never hardcode illustrative timestamps in code.

Necessary fields:

- **Format/schema version:** allows migrating or rejecting old cursors when the API changes sorting.
- **Sort keys:** `createdAt` and `_id` preserving exact BSON types.
- **Filter binding:** tenant, status, and any other API-supported conditions.
- **Page size:** can be bound so callers do not reuse tokens across mismatched queries.
- **Expiry:** prevents tokens from being reused long after data and API structures have evolved.

If the service supports multiple sort modes, the token must include the **sort mode** and every component of the sort key. If the API supports date-range filters, bind the cursor to that range too; prefer a **canonical filter fingerprint** over embedding sensitive values in tokens.

### 8.2. Opaque Cursors Must Resist Tampering

If an API returns raw JSON cursors that clients can edit (`_id`, `status`, `tenantId`), the service could execute requests outside the original query. Instead, **Base64URL-encode and HMAC-sign** the cursor (or store cursors server-side). Base64 is **not encryption**: anyone decoding it can read the payload, so never put secrets or sensitive PII inside tokens.

~~~text
Server:
  payloadBytes = UTF8(JSON cursor)
  signature = HMAC-SHA256(secretKey, payloadBytes)
  token = base64url(payloadBytes) + "." + base64url(signature)

Client:
  sends token back verbatim

Server:
  parse token structure
  verify signature using constant-time comparison
  validate expiry, formatVersion, tenant/filter/sort/pageSize
  build seek predicate
~~~

**Never trust the tenant field inside a cursor over the session tenant.** After verifying the token, the server must match it against the tenant from the security context. A validly signed token belonging to another tenant must still be rejected.

### 8.3. Java Example Signing and Verifying Tokens

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record CursorPayload(
        int formatVersion,
        String tenantId,
        String status,
        long createdAtMillis,
        String lastId,
        int pageSize,
        long expiresAtEpochSeconds) {}

final class SignedCursorCodec {
    private static final String HMAC = "HmacSHA256";
    private final byte[] secret;
    private final ObjectMapper mapper;
    private final Base64.Encoder encoder =
            Base64.getUrlEncoder().withoutPadding();
    private final Base64.Decoder decoder =
            Base64.getUrlDecoder();

    SignedCursorCodec(byte[] secret, ObjectMapper mapper) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Need strong HMAC key");
        }
        this.secret = secret.clone();
        this.mapper = mapper;
    }

    String encode(CursorPayload cursor) {
        try {
            byte[] body = mapper.writeValueAsBytes(cursor);
            byte[] mac = sign(body);
            return encoder.encodeToString(body)
                    + "." + encoder.encodeToString(mac);
        } catch (Exception ex) {
            throw new IllegalStateException("Cannot encode cursor", ex);
        }
    }

    CursorPayload decode(
            String token, String expectedTenant,
            String expectedStatus, int expectedPageSize) {
        try {
            if (token == null || token.length() > 4096) {
                throw new IllegalArgumentException("Invalid cursor size");
            }
            String[] pieces = token.split("\\.", -1);
            if (pieces.length != 2) {
                throw new IllegalArgumentException("Invalid token");
            }
            byte[] body = decoder.decode(pieces[0]);
            byte[] signature = decoder.decode(pieces[1]);

            if (!MessageDigest.isEqual(sign(body), signature)) {
                throw new IllegalArgumentException("Invalid signature");
            }
            CursorPayload value =
                    mapper.readValue(body, CursorPayload.class);

            if (value.formatVersion() != 1
                    || value.pageSize() != expectedPageSize
                    || !expectedTenant.equals(value.tenantId())
                    || !expectedStatus.equals(value.status())
                    || value.lastId() == null
                    || value.lastId().isBlank()
                    || value.expiresAtEpochSeconds()
                        <= Instant.now().getEpochSecond()) {
                throw new IllegalArgumentException("Expired or mismatched cursor");
            }
            return value;
        } catch (IllegalArgumentException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new IllegalArgumentException("Invalid cursor", ex);
        }
    }

    private byte[] sign(byte[] body)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance(HMAC);
        hmac.init(new SecretKeySpec(secret, HMAC));
        return hmac.doFinal(body);
    }
}
~~~

This is an instructional example using Jackson. In production, manage keys through a secret manager/KMS, rotate keys using a key ID, bound token size, handle codec errors uniformly, enforce short lifetimes, and keep sensitive tokens out of logs. HMAC-signed tokens provide **integrity**, not **confidentiality**.

`decode` here only checks tenant/status/pageSize; if real queries have additional filters or sort modes, **you must add corresponding validation**. Do not treat this snippet as supporting arbitrary dynamic filters.

### 8.4. Converting Cursor Payload to a BSON Filter

After verifying the token:

~~~java
import java.time.Instant;

static OrderCursor toCursor(CursorPayload payload) {
    return new OrderCursor(
            Instant.ofEpochMilli(payload.createdAtMillis()),
            payload.lastId());
}
~~~

For MongoDB Date, preserve exact **millisecond** precision. Encoding microseconds/nanoseconds and rounding during decode can break equality comparisons on `createdAt` against stored documents. Always preserve the exact precision stored by the database.

## 9. Limitations When Data Changes Between Pages

### 9.1. Keyset Is Not a Consistent Snapshot by Default

Keyset pagination solves many offset issues, yet **does not freeze the collection**. Suppose:

~~~text
Page 1 at 10:00:   A, B, C
Cursor taken from C

At 10:01 order X arrives newer than A
Page 2 after C:    D, E, F
~~~

`X` appeared **ahead of the cursor**, so it does not appear in a traversal started at page 1. That is usually **expected for a scrolling feed**, yet it is not a complete snapshot of the collection at 10:01.

In practice:

- Documents **newly inserted ahead of the cursor** will not appear on later pages.
- **Deleted** documents can vanish before the next page is read.
- Documents changing **filter status** can enter or leave the result set.
- Documents changing **sort keys** can appear twice or be skipped.
- Different replicas/caches can return results of differing freshness.

Thus keyset guarantees **key-ordered positioning**, not a snapshot across multiple HTTP requests.

### 9.2. Need to Bound a List to a Point in Time?

A common feed technique fixes an **upper bound** on `createdAt` on the first page:

~~~javascript
{
  tenantId: "shop-a",
  status: "PAID",
  createdAt: { $lte: ISODate("2026-11-29T09:00:00.000Z") }
}
~~~

Carrying `upperBound` in the cursor prevents receiving **records with `createdAt` newer than the cutoff**. Still, this **is not snapshot consistency**:

- A backfilled document with an older `createdAt` can still show up.
- Existing documents can change `status` or be deleted.
- A replica may not yet have applied writes up to that timestamp.

If business rules require an **exact point-in-time snapshot list**, design a read path/transaction/session or persist a frozen result set at cutoff according to backend capabilities and operational budget. Never hold a MongoDB transaction open across long sequences of user HTTP page turns without evaluating resources and timeouts.

### 9.3. Sorting by `updatedAt`

When sorting `{updatedAt:-1,_id:1}`, every document update can jump it back to the top of the list. For a client holding an older cursor, that document can be **skipped during the current scroll**.

For dashboards needing quick updates, this may be acceptable with a "Refresh" button. For reports that must not miss records, consider a **fixed time window, snapshot, or event log** instead of relying on a dynamic `updatedAt` cursor as an exactly-once guarantee.

## 10. Pagination Variants to Recognize

### 10.1. Forward and Backward Pagination

Original sort:

~~~javascript
{ createdAt: -1, _id: 1 }
~~~

**Next page (after cursor):**

~~~javascript
{
  $or: [
    {createdAt: {$lt: T}},
    {createdAt: T, _id: {$gt: I}}
  ]
}
~~~

**Previous page (before cursor):**

~~~javascript
{
  $or: [
    {createdAt: {$gt: T}},
    {createdAt: T, _id: {$lt: I}}
  ]
}
~~~

To fetch **the elements closest ahead of the cursor**, query in **reversed** order:

~~~javascript
{ createdAt: 1, _id: -1 }
~~~

After fetching `pageSize` items, reverse the list in the application to match the original display order. The previous-page cursor must come from the **first item of the current page**, never the last item as in forward pagination.

Backward pagination requires careful handling of `hasPrevious/hasNext`, boundaries, and filter changes across requests. Never just flip `$lt` to `$gt` on one field while leaving the remaining comparisons unchanged.

### 10.2. Multiple Statuses or Range Conditions

Suppose the filter is:

~~~javascript
{
  tenantId: "shop-a",
  status: {$in:["PAID", "SHIPPED"]},
  createdAt: {$gte: from, $lt: until}
}
~~~

To paginate by `createdAt DESC, _id ASC`, combine the cursor predicate with `$and` alongside the original filter while preserving `[from, until)`. The cursor payload must bind both the status list and normalized range, not just `"PAID"`.

With two statuses, `(tenantId,status,createdAt,_id)` may scan multiple key ranges and merge/sort; do not assume the exact same plan as a single status equality. Run `explain` separately for this query shape.

### 10.3. Paginating by Score or Text Relevance

With Atlas Search or a dedicated search engine, results may sort by **score** plus tie-breaker. You cannot apply `createdAt < T` to an ordering unrelated to time. Cursors must follow the search engine's pagination token mechanism or carry all sort keys and score semantics.

For ascending price order:

~~~javascript
{ totalAmountMinor: 1, _id: 1 }
~~~

After-cursor predicate:

~~~javascript
{
  $or: [
    {totalAmountMinor: {$gt: amount}},
    {totalAmountMinor: amount, _id: {$gt: id}}
  ]
}
~~~

**Each sort mode is its own pagination contract.** Never reuse cursors between a price-sorted list and a time-sorted list.

### 10.4. Aggregation Pipelines

When computed projections are needed, MongoDB offers aggregation:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "shop-a", status: "PAID" } },
  { $sort: { createdAt: -1, _id: 1 } },
  { $limit: 21 },
  { $project: {
      _id: 1,
      orderNo: 1,
      createdAt: 1,
      totalAmountMinor: 1,
      displayStatus: { $literal: "PAID" }
  }}
]);
~~~

The benefit is computing fields inside `$project`. Yet stage ordering affects both query plans and correctness: if `$project` drops `createdAt` before `$sort`, verify how sorting works; if `$limit` appears before `$sort`, the query sorts only the truncated subset and may **fail to return the 21 newest orders overall**. The optimizer can coalesce or reorder stages, but never rely on wrong assumptions about semantic stage order.

## 11. Result Bounds, Counting, and Network Cost

### 11.1. `batchSize` Is Not `limit`

A MongoDB cursor fetches documents in batches. `batchSize` governs how results are streamed across batch fetches, whereas `limit` caps the maximum number of documents returned by the query.

~~~java
orders.find(filter)
        .sort(sort)
        .limit(21)
        .batchSize(21);
~~~

Setting `batchSize(21)` does not replace `limit(21)`; without `limit`, the cursor keeps reading more batches. Conversely, an overly small batch size increases round-trips needed for one page.

Never hold a cursor open across multiple HTTP requests without explicit justification and timeout/cleanup policies.

### 11.2. `countDocuments` vs. `estimatedDocumentCount`

If the UI insists on `"total": 128930`, the system may have to execute an extra count operation:

~~~javascript
db.orders.countDocuments({
  tenantId: "shop-a",
  status: "PAID"
});
~~~

`countDocuments` counts documents matching the filter per MongoDB API semantics and carries real execution cost. `estimatedDocumentCount()` reads collection metadata to estimate **the entire collection**, and cannot replace filtered counts by tenant/status.

With keyset APIs, often all that is needed is:

~~~json
{
  "items": [],
  "hasMore": false,
  "nextCursor": null
}
~~~

without total page counts. Running a count on every page request can significantly increase database load with little user benefit.

### 11.3. Page Size Is a Resource Contract

A request with `limit=1000000` can overload the system even with a good index. Bound `pageSize`, projection payload, and timeouts. In multi-tenant systems, a single tenant with millions of records still needs defined pagination SLOs.

Set a sensible default and hard cap:

~~~text
pageSize:
  default = 20
  min = 1
  max = 100
~~~

These thresholds are examples; tune them to document sizes, p95 latency, network conditions, and real traffic.

## 12. Performance, Authorization, and Common Pitfalls

### 12.1. Pitfall Matrix

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `limit` without `sort` | Nondeterministic page order | Define a deterministic sort |
| Sorting only by `createdAt` | Tied timestamps cause unstable order | Add a unique tie-breaker |
| `$lt` on timestamp without ID | Skips documents sharing the timestamp | Two-field lexicographic predicate |
| Sorting `{createdAt:-1,_id:1}` but querying cursor on `_id` alone | Out-of-order pagination | Seek on the full sort key |
| Very large `skip` | Work to traverse skipped items grows | Switch to keyset when appropriate |
| `Projections.exclude("internalNote")` on public API | Newly added fields can leak | Allowlist inclusion + DTO |
| Returning raw `Document` to clients | Leaks schema, internal fields, BSON types | Map to DTO |
| Cursor not bound to tenant/status | Cross-scope data access risk | Sign token and validate filter |
| Unauthenticated Base64 cursor | Clients can tamper with offset/ID/filter | Sign or store cursor server-side |
| Building cursor from 21st sentinel | Skips the 21st item | Build from the 20th item |
| Rounding timestamp during encoding | Timestamp equality predicate fails to match | Preserve exact BSON Date precision |
| Single-field index on `status` | Fails to optimize tenant filter and sort | Compound index + `explain` |
| Index exists without measuring scans | Scans remain large | Measure `keysExamined/docsExamined`, p95/p99 |
| Changing `status` between pages | List is not a snapshot | Document semantics; use snapshots only when truly required |
| Hiding data via projection while omitting tenant filter | Cross-tenant data leak | Enforce auth scope in filter |
| Catching timeout and returning `items=[]` | Client thinks list ended | Propagate read error; allow safe retry |

### 12.2. Useful Metrics

- `orders_list_duration_seconds`: p50/p95/p99 latency per query shape.
- `orders_list_page_size`: distribution of returned item counts.
- `orders_list_cursor_invalid_total`: invalid signature, expired, or mismatched filter tokens.
- `mongo_keys_examined_per_returned`: index scan efficiency.
- `mongo_docs_examined_per_returned`: documents fetched per returned item.
- `mongo_query_timeout_total`: incomplete reads.
- `mongo_stale_read_indicators`: if the application has measurable version/freshness signals.

Never use raw `_id`, `tenantId`, or tokens as **metric labels** due to high cardinality and data exposure. Logs may include request IDs and query names, never cursors containing sensitive values.

### 12.3. Production Verification Process

1. Catalog query patterns and order distribution per tenant/status.
2. Confirm BSON types of `_id`, `createdAt`, amounts, and soft-delete fields.
3. Build candidate indexes matching filters/sorts and inspect `explain` on production-sized data.
4. Measure first pages, deep pages, huge tenants, common statuses, and rare statuses.
5. Inspect next-page `$or` queries to confirm no unexpected in-memory sorts occur.
6. Run benchmarks while new documents are concurrently created/deleted during pagination.
7. Measure API latency **including driver, decoding, mapping, and network**, not just `explain` `executionTimeMillis`.
8. Cap page size, token size, timeouts, and client-controlled filter conditions.
9. Alert if scan ratios spike after deployments or index migrations.
10. When changing sort orders or API contracts, bump cursor schema version to reject incompatible old tokens.

## 13. Testing Pagination Logic

### 13.1. Mandatory Test Cases

| Test case | Input | Expected |
| --- | --- | --- |
| Less than one page | 5 documents, pageSize=20 | 5 items, `hasMore=false` |
| Exactly one page | 20 documents, pageSize=20 | 20 items, `hasMore=false` |
| More than one page | 21 documents, pageSize=20 | 20 items, `hasMore=true`; page 2 has item 21 |
| Duplicate timestamps | 30 documents with same `createdAt` | No skips/duplicates on immutable data |
| Two tenants | Mix `shop-a`, `shop-b` | Never return other tenant's orders |
| Wrong-status cursor | `PAID` cursor sent to `SHIPPED` query | `INVALID_CURSOR` |
| One-byte tampered cursor | Invalid HMAC signature | Rejected before querying DB |
| Expired cursor | Past `expiresAt` | Rejected |
| `pageSize=10000` | Exceeds max | Validation error |
| Missing `createdAt` | Schema violation | Controlled data error, never silent skip |
| Insert ahead of cursor | Between page 1 and 2 | Does not appear in later pages |
| Delete upcoming document | Between pages | Document disappears per dynamic list semantics |
| Query timeout | Incomplete read | Never becomes an empty page |

### 13.2. End-to-End Testing on a Fixed Dataset

Prepare an isolated test collection with identical tenant and status:

~~~text
createdAt = 12:00 -> id a, b, c, d
createdAt = 11:59 -> id e, f
createdAt = 11:58 -> id g
~~~

When `pageSize=3`:

~~~text
Page 1 = a, b, c
Page 2 = d, e, f
Page 3 = g
~~~

Assert:

~~~text
Concatenate(all pages) == Full query sorted results
No duplicate IDs across pages
No missing IDs in immutable test dataset
Every page has at most pageSize elements
Cursor advances monotonically by sort keys
~~~

This verifies **correctness under immutable data**. Under concurrent mutations, requirements must explicitly define acceptable behavior instead of asserting an unguaranteed snapshot.

### 13.3. Testing the Predicate Builder Directly

Given cursor:

~~~text
T = 10:00, I = "b"
~~~

Documents:

| createdAt | `_id` | After cursor? |
| --- | --- | --- |
| 10:01 | `"z"` | No |
| 10:00 | `"a"` | No |
| 10:00 | `"b"` | No |
| 10:00 | `"c"` | Yes |
| 09:59 | `"a"` | Yes |

If the adapter returns `"a"` at 10:00 or omits `"c"`, the `$or` formula or comparison operators are wrong.

### 13.4. Property-Based Testing

Randomly generate hundreds of documents with:

- Many duplicate timestamps.
- Unique `_id` values.
- Multiple tenants and statuses.
- `pageSize` from 1 to 100.

Compare concatenated pages against the reference sorted result on the fixed dataset. Property-based tests complement real MongoDB integration tests; mocks cannot validate query planners, index bounds, BSON type ordering, or replica behavior.

## 14. Case Study Exercise: IoT Device History

A Java application stores device profiles in MongoDB:

~~~javascript
{
  _id: "pump-007",
  tenantId: "factory-a",
  siteId: "site-2",
  status: "ACTIVE",
  installedAt: ISODate("2026-09-15T09:00:00Z"),
  lastSeenAt: ISODate("2026-11-29T08:00:00Z"),
  critical: true,
  maintenanceNote: "Routine inspection",
  secretToken: "not-for-public-api"
}
~~~

API requirements:

1. List `ACTIVE` devices for a factory, oldest `installedAt` first, 30 devices per page.
2. Return only `_id`, `siteId`, `status`, `installedAt`; omit `secretToken` and `maintenanceNote`.
3. Paginate cleanly even when 10 devices share the exact same `installedAt`.
4. Tenant comes from the authentication token.
5. Collection holds over one million devices with continuous additions and deletions.
6. If total device counts per site must also be shown, evaluate whether to count on every request or use a separate projection.

### 14.1. Proposed Solution

**Filter:**

~~~javascript
{ tenantId: "factory-a", status: "ACTIVE" }
~~~

**Sort:**

~~~javascript
{ installedAt: 1, _id: 1 }
~~~

**Projection:**

~~~javascript
{ _id: 1, siteId: 1, status: 1, installedAt: 1 }
~~~

**Candidate index:**

~~~javascript
db.devices.createIndex(
  { tenantId: 1, status: 1, installedAt: 1, _id: 1 },
  { name: "devices_tenant_status_install_id" }
);
~~~

**Next-page cursor:** from `(installedAt=T, _id=I)` with both sort fields ascending:

~~~javascript
{
  $or: [
    { installedAt: { $gt: T } },
    { installedAt: T, _id: { $gt: I } }
  ]
}
~~~

**Limit:** read 31 items, return 30; build token from the 30th item. Do **not** take `_id` from the 31st sentinel.

**Authorization:** tenant supplied by the application; signed cursor bound to tenant, status, and sort direction; clients cannot override index hints or arbitrary sort fields.

**Total count:** if only listing pages, `countDocuments` may be unnecessary. If per-site totals must stay continuously updated, consider an indexed query or a summary projection/table synchronized with published freshness guarantees. Never use `estimatedDocumentCount()` as a tenant/site-filtered count.

### 14.2. Review Questions

1. Without `_id` in the sort, what happens when 10 devices share the same `installedAt`?
2. Why is inclusion projection preferred over exclusion for public APIs?
3. For ascending sort `(installedAt, _id)`, why does the next-page predicate use `$gt` in both branches?
4. Why is a single-field index on `status` insufficient for a tenant with huge device counts?
5. Why can inserting a new device between two requests prevent paginated results from acting as a snapshot?
6. Should a valid cursor issued to one tenant be accepted for another tenant?
7. Why does `batchSize(31)` not substitute for `limit(31)`?
8. On a one-million-document dataset, which `explain` and API latency metrics must be inspected?

### 14.3. Suggested Answers

- **Q1:** Documents sharing the sort key have undefined order, risking skipped or duplicated items across pages.
- **Q2:** Field allowlisting prevents data leaks when new fields are added to documents.
- **Q3:** Coming after a cursor in ascending order means having a value greater than `T`, or equal `T` with ID greater than `I`.
- **Q4:** Both tenant filtering and `installedAt` ordering are needed; a compound index is a much stronger candidate, though it must be measured.
- **Q5:** Keyset establishes a position anchor; it does not freeze data or filter state across requests.
- **Q6:** No. Match the security context's tenant against the cursor's filter binding after signature verification.
- **Q7:** `batchSize` tunes per-batch fetch size, not the total document limit.
- **Q8:** `totalKeysExamined`, `totalDocsExamined`, `nReturned`, whether the plan contains a sort stage, p95/p99 latency, large-tenant distribution, and index overhead.

## 15. Checklist for Designing Paginated MongoDB Queries

1. **Specify the filter and tenant scope** as a stable query pattern.
2. **Allowlist returned fields** via projection and map to DTOs.
3. **Define explicit sorting** with a unique tie-breaker.
4. **Preserve exact BSON types** of sort keys in filters and cursors.
5. **Use `limit(pageSize+1)`** when determining `hasMore`.
6. **Build the cursor from the last returned item**, never from the sentinel.
7. **Construct the lexicographic predicate** across all sort fields and directions.
8. **Sign and validate cursors** including tenant, filter, sort, page size, version, and expiry.
9. **Never treat keyset as a snapshot**; document how mutations between pages behave.
10. **Prefer compound indexes** serving equality filters + sort, and verify with `explain`.
11. **Measure deep pages and large tenants**, not just page 1 on small collections.
12. **Bound page size, timeouts, and token length**; reject malformed cursors before querying.
13. **Never return an empty page on timeout**; keep infrastructure failures separate from empty results.
14. **Evaluate count separately** if the UI truly requires total record counts.
15. **Test tied timestamps**, data types, null/missing fields, inserts/deletes between pages, and multi-tenant isolation.

## Conclusion

In MongoDB, **projection** decides which fields are returned, **sort** defines order, **limit** bounds documents per fetch, and **keyset pagination** resumes from the last key values of the previous page. All four must be designed **together**: tenant-scoped filters, tie-broken sorts, cursors carrying full sort keys, direction-matched predicates, and compound indexes supporting both filtering and sorting. With the Java Sync Driver, build queries using builders, map documents to DTOs, sign and validate cursors, read one sentinel item to determine `hasMore`, and measure both `explain` and p95/p99 latency. Keyset avoids deep-offset penalties yet **does not automatically provide a consistent snapshot** under concurrent changes; define freshness guarantees matching business needs and test thoroughly against tied timestamps, multiple tenants, failures, and concurrent writes.
