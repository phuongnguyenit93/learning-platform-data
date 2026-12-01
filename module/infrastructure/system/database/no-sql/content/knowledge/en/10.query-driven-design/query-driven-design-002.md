# Determining Filter Keys, Sort Order, and Result Limits

## 1. Why design NoSQL from queries?

In NoSQL databases, the data model is typically determined by **the questions the application must answer frequently**. A document may represent a domain very naturally yet still cause slow queries if filter conditions lack indexes; a wide-column table may write efficiently yet fail to serve "fetch the 20 newest records for this customer" if the wrong partition key is chosen.

Three components must be defined together before choosing storage structures:

1. **Filter keys:** does the user search by identifier, tenant, status, type, date range, or another attribute? Which conditions are always present, and which are optional?
2. **Sort order:** newest first or oldest first? If multiple records share the same sort value, which field breaks ties?
3. **Result limit:** at most how many records does each page return? Is further pagination supported? How much data is needed per record?

API example:

~~~http
GET /customers/customer-42/orders?status=PAID&limit=20
~~~

Desired business behavior: "Display the **20 most recent paid orders** for customer `customer-42`, sorted by creation time descending, and allow reading the next page."

This requirement implies a query contract:

~~~text
Equality filters:
  customerId = "customer-42"  (required)
  status     = "PAID"         (supported filter)

Sort:
  createdAt DESC
  orderId   DESC             (tie-breaker, stable)

Limit:
  pageSize = 20
  continue via cursor

Fields needed:
  orderId, createdAt, status, totalVnd
~~~

If you simply store full-featured order documents without designing access paths, the DBMS may have to scan large amounts of data and sort in memory. Conversely, if keys and indexes are chosen to match those conditions, reads can be bounded to an appropriate data range.

**Principle:** data model, partition keys, indexes, ordering, and pagination are **an interconnected set of design decisions** and should not be determined independently.

## 2. Distinguishing filter keys, partition keys, and sort keys

The same word "key" serves several roles:

| Concept | Role | Example |
|---|---|---|
| **Identifier / primary key** | Identifies a record or combination of records | `orderId` |
| **Filter key** | Attribute used by a query to select results | `customerId`, `status` |
| **Partition / shard key** | Determines where data is distributed | `customerId`, or `(customerId, month)` |
| **Sort / clustering key** | Determines how records are ordered within a key scope | `createdAt` with `orderId` |
| **Index key** | Field or combination of fields structured by an index for lookup/sorting | `(customerId, status, createdAt, _id)` |
| **Cursor key** | Value locating the next page in exact query order | `(lastCreatedAt, lastOrderId)` |

Three points to remember:

- **A filter key is not necessarily the primary key.** For example, looking up orders by `customerId`, while each order is still identified by `orderId`.
- **A filterable field does not automatically have an index.** Having a field in JSON does not mean the DBMS queries it efficiently.
- **String ID order is not necessarily business order.** When sorting by `createdAt`, you must also handle multiple orders having the exact same timestamp.

Specific mechanisms differ across NoSQL DBMSs. MongoDB commonly uses indexes for filtering and sorting. Cassandra focuses on partition keys and clustering keys. DynamoDB provides partition keys, sort keys, and secondary indexes. Therefore, the same API contract can lead to different physical structures.

## 3. Start with an access-pattern table

Instead of listing "we have Customer, Order, Product entities", list the queries the system must serve.

| ID | Business question | Required filters | Optional filters | Sort | Limit |
|---|---|---|---|---|---|
| Q1 | Get one order | `orderId` | None | None | 1 |
| Q2 | Customer order list | `customerId` | `status` | `createdAt DESC, orderId DESC` | 20/page |
| Q3 | Customer orders in date range | `customerId`, `createdAt` range | `status` | `createdAt DESC, orderId DESC` | 50/page |
| Q4 | Latest orders of a status within tenant | `tenantId`, `status` | Start date | `createdAt DESC, orderId DESC` | 100/page |
| Q5 | Device event history | `deviceId`, time range | Event type | `occurredAt DESC, eventId DESC` | 200/page |
| Q6 | Monthly revenue statistics | `tenantId` and month | Order type | By day/month | Aggregation, not an order page |

This table shows that not every query is optimized by a single key. Q1 looks up by ID, Q2 reads customer history, Q4 fetches by tenant/status, and Q6 is an aggregation problem. One DBMS may solve them using different indexes; a wide-column system may need multiple tables organized per access pattern.

### 3.1. Classify frequency and performance requirements

Alongside query structure, you should record:

- How many times per second does the query occur at average and peak load?
- What are the average and maximum record counts belonging to one customer/tenant?
- What is the read/write ratio?
- What p95/p99 latency does the API accept?
- Must the data update immediately, or is bounded lag acceptable?
- Do results include large fields such as long text, sub-arrays, or blobs?
- Are authorization checks required so one customer cannot view another customer's data?

For example, Q2 might account for 70% of reads and require p95 under 100 ms, while Q6 runs hourly and can be batch-processed. In this example, optimizing Q2 directly is usually more valuable than designing a complex index solely for a rarely run report.

These numbers merely illustrate how to set criteria, not universal NoSQL thresholds.

## 4. Step 1: determine filter keys

### 4.1. Equality conditions

Conditions such as:

~~~text
customerId = "customer-42"
status = "PAID"
tenantId = "tenant-7"
~~~

are usually useful starting points when selecting keys or index prefixes. In a compound index, equality fields placed first typically narrow down the search range.

However, you must look at **cardinality** and data distribution:

- `customerId` may have millions of values, helping distribute access across customers.
- `status` typically has only a few values like PENDING, PAID, CANCELLED; using it alone as a partition key can create huge data groups or hot spots.
- `tenantId` may have thousands of values, yet one large tenant may generate many times more traffic than others.

**High cardinality does not always imply good distribution.** A multi-tenant system where a single tenant accounts for most traffic still suffers severe skew.

### 4.2. Range conditions

Queries frequently need:

~~~text
createdAt >= from AND createdAt < to
price >= minPrice AND price <= maxPrice
score > threshold
~~~

Range conditions work well with ordered indexes, clustering keys, or sort keys, **if the filter targets the right index range**.

For example:

~~~text
customerId = customer-42
createdAt >= 2026-11-01T00:00:00Z
createdAt <  2026-12-01T00:00:00Z
~~~

A half-open interval `[from, to)` makes it easy to stitch consecutive periods without overlapping boundary timestamps. When working with time, standardize on UTC or define the business timezone before computing boundaries.

### 4.3. Optional filters

An API may allow:

~~~text
GET /orders?customerId=customer-42
GET /orders?customerId=customer-42&status=PAID
GET /orders?customerId=customer-42&from=...&to=...
~~~

These are **multiple query shapes**, even though they share one endpoint. A compound index that works well when `status` is present does not necessarily optimize the query when `status` is omitted.

For example, an index on `(customerId, status, createdAt)` organizes data by status **before** time. When filtering on a single status, fetching the newest records is straightforward; when wanting **all statuses sorted by time**, the data may sit across multiple status groups rather than one simple global time range.

Therefore, you must decide:

1. Which filter combinations are supported?
2. Which combinations occur frequently and have strict SLOs?
3. Which combinations are rare and allowed to read slower or move to reporting queries?
4. Is a separate index or read table needed for an important query variant?

Do not promise low-latency support for arbitrary filter combinations using a single compound index.

### 4.4. Filter fields must reflect authorization

A multi-tenant system may query:

~~~text
tenantId = callerTenant
customerId = requestedCustomer
~~~

`tenantId` is not merely an optimization: it relates to **the scope of data allowed to be read**. The application must extract the authenticated tenant from the security context and enforce permissions; never blindly trust a `tenantId` passed by the user in a URL.

Even when the partition key contains the tenant, authorization checks still need to be enforced at the application layer and/or storage access policies.

## 5. Step 2: determine sort order

### 5.1. Every query needs clearly defined sort semantics

"Fetch latest orders" is ambiguous:

- Latest by `createdAt` (creation time)?
- Latest by `paidAt` (payment time)?
- Latest by `updatedAt` (last modification time)?
- Latest by `ingestedAt` (ingestion time)?
- Or by a business sequence?

For example, an order created yesterday that was just refunded has a newer `updatedAt` than an order created today. If the goal is transaction history by creation time, sorting by `updatedAt` produces semantically wrong results.

**The sort field name must be part of the API contract**, and its data type and timestamp semantics must remain consistent.

### 5.2. Ascending, descending, and index constraints

A timeline usually requires:

~~~text
ORDER BY createdAt DESC
~~~

In databases with ordered indexes, forward or reverse index scans can be efficient depending on the index, filters, and DBMS.

For a compound index, **column order and sort directions** affect whether a separate sort stage can be avoided. You cannot assume that having an index on `createdAt` makes every query filtering by `customerId` and sorting by `createdAt` efficient.

### 5.3. Tie-breaker fields for deterministic ordering

Suppose three orders share the exact same `createdAt` down to the millisecond:

| orderId | createdAt |
|---|---|
| order-A | 2026-11-14T08:15:27.123Z |
| order-B | 2026-11-14T08:15:27.123Z |
| order-C | 2026-11-14T08:15:27.123Z |

Sorting by `createdAt` alone leaves their relative order indeterminate. Use a complete sort specification:

~~~text
createdAt DESC, orderId DESC
~~~

If `orderId` is unique within the query scope and the comparator is stable, every record has a deterministic position. This is essential for cursor-based pagination.

**A tie-breaker guarantees stability of the sorted sequence**; it does not prove that `order-C` was actually created after `order-B` when timestamps are equal.

### 5.4. Avoid relying on natural order

In many DBMSs, a query without an explicit sort **does not guarantee** records are returned in insertion order or primary key order. This remains true even if test runs on a developer machine appear consistent.

Never define a "latest" API based on accidental engine ordering or collection scan order.

## 6. Step 3: determine result limits and response shape

### 6.1. How many records should one read return?

A list API needs explicit limits:

~~~text
default pageSize: 20
maximum pageSize: 100
unbounded list queries are not allowed on this endpoint
~~~

These values are illustrative only. Appropriate limits depend on record size, target latency, client device, and pagination mechanism.

If each result averages 2 KB, 20 records equal roughly 40 KB of raw payload before overhead. If documents contain multi-MB arrays while the UI only needs a few fields, you need **projection** or a compact read model to avoid loading excess data.

### 6.2. LIMIT reduces returned data, not always prior work

Compare two scenarios:

~~~text
Scenario A:
  Index matches filters and ordering
  -> reads the first entries in the matching range
  -> returns 20 records

Scenario B:
  No suitable index
  -> reads/scans many records
  -> filters and sorts
  -> returns 20 records
~~~

Both queries specify `LIMIT 20`, yet their costs differ vastly. An engine may use top-K algorithms to reduce sort memory while still inspecting huge numbers of candidate records.

**Limiting the result count is not a promise limiting how many records the DBMS must read or process.**

### 6.3. Distinguish three types of limits

| Limit | Meaning | Example |
|---|---|---|
| Returned row limit | Number of records the API gives the caller | 20 orders/page |
| Query work limit | Query budget, timeout, scanned volume, partitions touched | 500 ms timeout or appropriate quota |
| Allowed data scope limit | Authorization, date range, historical window | Current tenant's data within 90 days only |

Using `LIMIT` alone does not replace timeouts, authorization, partition boundaries, or workload-control mechanisms.

### 6.4. Separate list APIs from detail APIs

You can design:

~~~text
GET /customers/{id}/orders
  -> orderId, createdAt, status, totalVnd, cursor

GET /orders/{orderId}
  -> address, line items, status history, full details
~~~

When the list returns a small projection, network and deserialization costs are typically much lower than fetching full large documents. The detail API uses a lookup by ID or a dedicated single-order read path.

## 7. Document database example: MongoDB

Suppose the `orders` collection contains:

~~~json
{
  "_id": "order-1001",
  "tenantId": "tenant-7",
  "customerId": "customer-42",
  "status": "PAID",
  "createdAt": "2026-11-14T08:15:27.123Z",
  "totalVnd": 1050000,
  "currency": "VND",
  "items": [
    { "productId": "product-8", "quantity": 2, "unitPriceVnd": 450000 },
    { "productId": "product-21", "quantity": 1, "unitPriceVnd": 150000 }
  ]
}
~~~

In MongoDB, the `createdAt` field is shown here as a JSON string for readability. When implementing the date/time queries below, store it as a **BSON Date** (e.g., created with `new Date(...)`) and use a consistent data type. Mixing strings and Dates in the same field can cause unexpected filtering/sorting results.

### 7.1. Query orders by customer and status

~~~javascript
db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    status: "PAID"
  },
  {
    _id: 1,
    status: 1,
    createdAt: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Here:

- `tenantId`, `customerId`, and `status` are equality conditions.
- `createdAt DESC` expresses newest first.
- `_id DESC` is the tie-breaker when timestamps match.
- Projection fetches only the fields needed for the list.
- `limit(20)` caps the number of documents returned in the read.

### 7.2. Compound index matching the query

An index to consider:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

Equality fields come first, followed by sort fields. Once equality values are fixed, entries can be traversed in order by `createdAt` and `_id` within the exact group.

This is a favorable case of the guideline often phrased as **Equality → Sort → Range (ESR)** when designing MongoDB compound indexes. However, ESR is a **rule of thumb to evaluate**, not an immutable formula: if a range condition is highly selective, placing range before sort can sometimes be more efficient even if a separate sort is needed. Decisions should rely on `explain()` and workload testing.

### 7.3. What if status is no longer filtered?

Query:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  customerId: "customer-42"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

An index placing `status` before `createdAt` does not necessarily provide a single unified `createdAt` ordering across **all statuses**. If this query is important, another index may be needed:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
});
~~~

In return, adding an index incurs storage and write-maintenance overhead. Do not automatically create indexes for every filter combination; prioritize frequent queries with clear SLOs and measurable benefits.

### 7.4. Adding a time-range filter

~~~javascript
const from = new Date("2026-11-01T00:00:00.000Z");
const to = new Date("2026-12-01T00:00:00.000Z");

db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    status: "PAID",
    createdAt: { $gte: from, $lt: to }
  },
  {
    _id: 1,
    createdAt: 1,
    status: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

The time range is filtered inside the DBMS instead of pulling all data into the application and slicing it. Inspect the execution plan to check the index scan bounds, number of documents examined, and whether an expensive sort stage appears.

### 7.5. Using `explain` to understand cost

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  customerId: "customer-42",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

Points to observe:

- Does it use an appropriate index rather than a broad collection scan?
- How does `totalKeysExamined` compare to the number of returned results?
- Is `totalDocsExamined` unusually high?
- Is there a sort stage not effectively supported by the index?
- How do execution time and examined counts change for a customer with very many orders?

Exact metrics and operator names depend on the MongoDB version, configuration, and query plan. Do not declare an index good simply because a test query with 10 documents ran fast.

## 8. Pagination: offset vs. cursor

### 8.1. Offset pagination

An easy-to-write approach:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  customerId: "customer-42"
})
.sort({ createdAt: -1, _id: -1 })
.skip(2000)
.limit(20);
~~~

Pros: intuitive when jumping to page 101. Cons: large offsets may force the DBMS to walk through many results before returning the page; when new data is inserted between two reads, users may see duplicate or skipped records.

Offset can make sense for small datasets or cases requiring direct page jumping, but for continuously growing timelines, **keyset/cursor pagination** is usually preferred.

### 8.2. Cursor based on sort key pair

Suppose we are sorting by:

~~~text
createdAt DESC, _id DESC
~~~

The first page returns 20 records. Take the values of the **last record on the page**:

~~~json
{
  "createdAt": "2026-11-14T08:15:27.123Z",
  "id": "order-1001"
}
~~~

The next page only fetches records appearing **after this position** in descending order, i.e., key pairs smaller than the cursor:

~~~javascript
const cursorTime = new Date("2026-11-14T08:15:27.123Z");
const cursorId = "order-1001";

db.orders.find(
  {
    tenantId: "tenant-7",
    customerId: "customer-42",
    $or: [
      { createdAt: { $lt: cursorTime } },
      { createdAt: cursorTime, _id: { $lt: cursorId } }
    ]
  },
  {
    _id: 1,
    createdAt: 1,
    status: 1,
    totalVnd: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

This condition illustrates the case where `_id` is a **string** with a stable comparator. If actual ObjectIds are used, `cursorId` must be of type BSON ObjectId as well; comparing mismatched types produces unintended results.

With a `status` filter, you must pass the **exact same status condition** from the first page into subsequent pages. Other filters must also stay identical. A cursor should be bound to the filter and sort version, not reused arbitrarily for a different query.

### 8.3. Why is a tie-breaker required?

If you only use `createdAt < cursorTime`, records sharing the same timestamp as the last record on the page that were not yet returned **may be skipped**. If you use `createdAt <= cursorTime`, records already returned may be duplicated.

The pair `(createdAt, _id)` with a unique `_id` pinpoints the exact boundary even when timestamps collide.

### 8.4. A cursor does not automatically create an immutable snapshot

If a record is inserted during pagination:

- A new record positioned **before** the cursor may not appear in subsequent pages.
- A late-arriving record carrying an older timestamp may appear on a later page.
- If a record's sort field is updated, that record may shift position between reads.

Keyset pagination typically reduces offset cost and improves stability during inserts, but **does not replace snapshot/transactional reads** if business logic requires a fixed result set across multiple API calls.

### 8.5. What should an API cursor contain?

A cursor may contain:

~~~json
{
  "v": 1,
  "lastCreatedAt": "2026-11-14T08:15:27.123Z",
  "lastId": "order-1001",
  "sort": "createdAt_desc_id_desc",
  "filters": {
    "customerId": "customer-42",
    "status": "PAID"
  }
}
~~~

This illustrates the **structural payload**. An actual API may encode the cursor as an opaque string; validate it, bind it to the authenticated tenant, prevent users from tampering with the cursor for unauthorized access, and avoid putting unnecessary sensitive data into the cursor.

If the cursor protects query constraints, appropriate integrity verification is required; plain Base64 is **not a security signature**. Clients also need to handle cursor expiration or incompatibility when sort/filter policies change.

## 9. Wide-column: filter keys and clustering in Cassandra

In Cassandra, table models must be designed specifically for the supported queries. Consider "orders by customer in a month, newest first".

### 9.1. Choose a bounded partition key

A design:

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id text,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_vnd bigint,
    PRIMARY KEY (
        (customer_id, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

- `(customer_id, order_month)` is the **composite partition key**: one customer in one month forms a logical partition.
- `created_at` and `order_id` are **clustering columns**: ordering rows within the partition.
- `order_id` distinguishes orders with identical timestamps.
- `status` is a regular column in this table; it is not yet a filter key optimized for general queries.

Month is an example of a **time bucket**; shorter or longer periods may be needed depending on load and partition size. If a single customer places huge numbers of orders per month, a monthly bucket can still grow too large or hot.

### 9.2. Querying the right partition and order

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE customer_id = 'customer-42'
  AND order_month = '2026-11'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

The query provides all components of the partition key; the sort matches the clustering order. This query shape aligns with the table design.

A range query:

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE customer_id = 'customer-42'
  AND order_month = '2026-11'
  AND created_at >= '2026-11-10T00:00:00Z'
  AND created_at <  '2026-11-15T00:00:00Z'
ORDER BY created_at DESC
LIMIT 50;
~~~

When bounding the first clustering column, Cassandra can read a slice within the partition; version-specific CQL rules still apply, especially with multiple clustering columns and additional ordering constraints.

### 9.3. What happens if we want to filter `status = PAID`?

With the table above, the question:

~~~text
Get the 20 newest PAID orders of customer-42 in 2026-11.
~~~

is not automatically solved simply by adding `status = 'PAID'` to `WHERE`. `status` is not in an appropriate partition/clustering key; depending on Cassandra version and configured indexes, the query may be rejected or forced to filter lots of data with undesirable performance.

**Do not use `ALLOW FILTERING` as a default fix** for online queries needing predictable latency. It can hide an unsuitable key design and incur unpredictable scan costs.

If Q2 by status is a dominant query, a **second read table** can be designed:

~~~sql
CREATE TABLE orders_by_customer_status_month (
    customer_id text,
    status text,
    order_month text,
    created_at timestamp,
    order_id uuid,
    total_vnd bigint,
    PRIMARY KEY (
        (customer_id, status, order_month),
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
SELECT order_id, created_at, total_vnd
FROM orders_by_customer_status_month
WHERE customer_id = 'customer-42'
  AND status = 'PAID'
  AND order_month = '2026-11'
LIMIT 20;
~~~

This places the required filter values into the partition key and orders time via clustering keys. However, **order status can change**. The application must design how to delete/update the record in the old status group and write to the new one, with appropriate consistency guarantees. Two tables cannot be assumed to synchronize atomically in all cases.

In wide-column systems, **intentional data duplication per access pattern** is a common technique; in return, synchronization and table count must be managed.

### 9.4. Reading across multiple time buckets

If the API needs the 20 newest orders without knowing which month they belong to, the application may need to:

1. Read the current month with `LIMIT 20`.
2. If not enough results are found, read the previous month.
3. Merge results by `created_at DESC, order_id DESC`.
4. Return 20 records and a cursor containing sufficient month/key position info.

If querying multiple buckets or shards concurrently, merging multiple sorted sequences may be required. **`LIMIT 20` per partition does not automatically mean the API returns the exact 20 newest records across all partitions** without global order comparison.

### 9.5. When is a partition too small or too hot?

- Partitioning by `order_id` is good for querying one order by ID, but does not help query customer history over time.
- Partitioning by `status` has very low cardinality and heavy writes, easily creating huge or hot partitions.
- Partitioning by `(customer_id, order_month)` bounds growth, yet an exceptionally large customer can still get hot.
- Adding hash buckets can spread writes, but reads must fan out to assemble the latest timeline.

Design must balance **load distribution**, **number of partitions read**, and **size of each partition**.

## 10. DynamoDB: partition key, sort key, and query limits

DynamoDB is an example of a NoSQL store with **partition key** and **sort key** (for composite-key tables or indexes), useful for seeing how result limits have product-specific semantics.

Suppose the design:

~~~text
PK = CUSTOMER#customer-42#MONTH#2026-11
SK = 2026-11-14T08:15:27.123Z#ORDER#order-1001
~~~

Data per customer and month is grouped by partition key; records have sort keys formatted as UTC-normalized timestamps so they can be queried in lexicographical order within that partition key.

For a list query:

~~~text
KeyConditionExpression:
  PK = :customerMonth
  AND SK BETWEEN :startKey AND :endKey

ScanIndexForward = false
Limit = 20
~~~

Idea:

- Equality condition on `PK` locates the key group.
- Range condition on `SK` bounds time within the month.
- `ScanIndexForward = false` reads in descending sort-key order.
- `Limit = 20` caps **the number of items evaluated in that Query call** per DynamoDB semantics, not necessarily 20 items returned after `FilterExpression`.

**Common pitfall:** in DynamoDB Query, `FilterExpression` is applied after reading items matching `KeyConditionExpression` in that pass. Consequently, `Limit = 20` with a status filter can return fewer than 20 items—or even 0—while still returning a `LastEvaluatedKey` to continue. Never assume an empty page guarantees the end of data.

DynamoDB also enforces a data-size limit per Query call and has its own pagination mechanism. The application must check `LastEvaluatedKey` and loop queries per the API contract until enough results are gathered or pages run out, while setting a budget limit to avoid scanning too many items.

If `status` is a frequent query condition, a **GSI** with suitable keys can be considered. However, GSIs have write/storage costs and consistency characteristics that must be checked against service documentation; do not assume a GSI shares the same consistency level as base-table queries.

## 11. Filters, sorting, limits: a complete query flow

~~~mermaid
flowchart TD
    A["API Request"] --> B["Identify tenant and authorization scope"]
    B --> C["Identify required and optional filter keys"]
    C --> D["Define sort and tie-breaker"]
    D --> E["Choose partition key, sort key, or index"]
    E --> F["Filter on server and read in order"]
    F --> G["Limit result count and projection"]
    G --> H["Return list and cursor"]
    H --> I["Measure execution: index, scanned records, p95/p99"]
    I --> J["Refine model from metrics"]
~~~

The diagram illustrates the **design decision order**, not the physical execution order of every operator inside the DBMS. A query optimizer may reorder operators as long as query semantics are preserved.

Distinguish clearly:

- **Server-side filtering** avoids transferring excessive unnecessary data to the client.
- **Suitable indexes/partitions** limit how much data must be examined before producing results.
- **Stable sorting** ensures pagination has well-defined boundaries.
- **Limit and projection** bound response size.
- **Observability** reveals whether the design actually holds up under load.

## 12. Common mistakes when combining filters, sorts, and limits

### 12.1. Fetching all data then filtering in the application

Example anti-pattern:

~~~javascript
const allOrders = await fetchAllOrdersFromDatabase();
const result = allOrders
  .filter(o => o.customerId === customerId && o.status === "PAID")
  .sort((a, b) => b.createdAt - a.createdAt)
  .slice(0, 20);
~~~

The issue is that the application loads massive amounts of data into memory before filtering. It may work on small datasets, but with millions of orders it wastes network, CPU, and RAM and risks data leakage if authorization filters are not enforced in the source query.

Push filters, sorts, and limits down to the DBMS, and design keys/indexes so the DBMS executes them efficiently.

### 12.2. Choosing a low-cardinality filter field as partition key

`status = PAID` has only a handful of values, so using `status` as the sole partition key of a table with hundreds of millions of orders creates a few enormous partitions. Consider composite keys with tenant/customer/time bucket if appropriate for queries and load distribution.

### 12.3. Index mismatch with sort order

An index `(customerId, status, createdAt)` works well when `status` has an equality filter, yet does not automatically sort all orders of a customer by `createdAt` when `status` is omitted. List every query variant instead of assuming one index optimizes all of them.

### 12.4. Using LIMIT without ORDER BY

~~~text
Fetching any 20 orders ≠ fetching the 20 newest orders.
~~~

If the API asks for "newest", explicitly sort by a semantically valid timestamp plus a tie-breaker. Do not rely on natural insertion order.

### 12.5. Sorting on insufficient timestamp resolution

Multiple records can share the exact same timestamp, especially at millisecond precision. Paginating by timestamp alone risks duplicates or skipped rows. Add a unique ID to the sort and keep the comparator consistent across pages.

### 12.6. Filtering after LIMIT

Suppose 20 newest records are fetched first, and only then is `status = PAID` filtered in the application. If only 3 of the 20 newest orders are paid, the API returns 3 orders even though thousands of older PAID orders exist.

Per the semantics of "20 newest PAID orders", **PAID must be filtered within the candidate set before taking the top 20**. If the DBMS applies filters after a read pass with its own `Limit`—as in certain Query/FilterExpression mechanisms—the application must handle additional pagination loops per the DBMS contract.

### 12.7. Too many indexes

Every index increases storage, write cost, build/rebuild cost, and operational overhead. Do not create an index for every field and combination. Prioritize user-impacting queries, measure which indexes are selected, and drop indexes that no longer provide value when changes are safe.

### 12.8. Ignoring skewed data

One large tenant may have tens of millions of orders while others have only a few hundred. Benchmarking on small customers does not represent large customers. Test extreme expected cases and track p99 rather than average latency alone.

## 13. Stateful pagination, mutating data, and consistency

On a timeline receiving continuous writes, pagination is rarely just a performance issue.

### 13.1. Is reading a fixed snapshot required?

Two business styles:

- **Activity feeds:** acceptable for new records to appear at the top after a user refreshes. Sort-key cursors usually serve this well.
- **Audit exports:** need an exact dataset as of a point in time or a consistent session; may require snapshot semantics or a dedicated export workflow.

A cursor lets you resume from a known position, **not create snapshot consistency**. If a record changes status between two pages, it may appear or disappear from results depending on filters. Business rules must be defined upfront.

### 13.2. When ordering is not purely physical time

A distributed system can receive late-arriving events: event A occurred at 08:00 but reached the database at 09:00; event B occurred at 08:30 and was written at 08:31. Sorting by `occurredAt` differs from sorting by `ingestedAt`.

An ID embedding a timestamp does not automatically guarantee commit order or causal order. If the business requires strict transactional ordering, use a sequence/log/transaction source with an explicit contract rather than timestamp sorting alone.

### 13.3. Tenant and retention boundaries

An API may only permit reading data within 90 days. Enforce all of:

- Scope checks for authorized tenant/identity.
- Allowed query date-range boundaries.
- Maximum page size and timeout.
- Rules preventing cursors from crossing out-of-bounds ranges.
- Indexes or buckets matching the access path.

Business limits and query limits must be applied consistently across pages.

## 14. Performance testing an access pattern

To evaluate whether "filter key + sort + limit" performs well, build a representative dataset:

- Multiple tenants, including several very large tenants.
- Uneven per-customer order counts.
- Many orders sharing the same timestamp to verify tie-breakers.
- Rare statuses alongside dominant statuses.
- Both recent records and multi-year history.
- Read mixes reflecting the ratio of status-filtered vs. unfiltered queries.

Then measure:

| Metric | Evaluation question |
|---|---|
| p50/p95/p99 latency | How fast do users receive the first page and deep pages? |
| Index keys / documents examined | Is the DBMS scanning too much data to return 20 records? |
| Sort stages or disk spills | Is an expensive CPU/RAM/disk sort occurring? |
| Response payload size | Does projection constrain payload size appropriately? |
| Partition count / fan-out | How many partitions/shards/buckets does one query touch? |
| Per-tenant skew | Do large tenants or hot keys drive up p99? |
| Write amplification | How much do extra indexes/read tables raise write cost? |
| Cursor correctness | Are there duplicates or skips across equal-timestamp boundaries? |
| Timeouts and retries | Under high load, how do client and server handle limits? |

Do not test only page one with 10 orders. Compare first pages, deep pages, large customers, common statuses, and cases where data updates mid-pagination.

## 15. End-to-end practice example: device event feed

An IoT system has hundreds of thousands of devices. Each event contains:

~~~json
{
  "eventId": "evt-109",
  "deviceId": "sensor-01",
  "type": "TEMPERATURE",
  "severity": "WARN",
  "occurredAt": "2026-11-14T08:15:27.123Z",
  "ingestedAt": "2026-11-14T08:15:30.005Z",
  "temperatureC": 32.5
}
~~~

Required API:

~~~http
GET /devices/sensor-01/events?type=TEMPERATURE&severity=WARN&limit=50
~~~

Must return the **50 newest temperature warning events by occurrence time**, with cursor pagination and date-range filtering.

### 15.1. Define the contract

| Part | Proposal |
|---|---|
| Event identifier | Immutable `eventId` |
| Required filter | `deviceId` |
| Supported filters | `type`, `severity`, `occurredAt` range |
| Sort | `occurredAt DESC, eventId DESC` |
| Limit | 50 default, max per API budget |
| Cursor | `(lastOccurredAt, lastEventId)` plus filters |
| Returned fields | `eventId`, `type`, `severity`, `occurredAt`, `temperatureC` |
| Data partitioning | Partition by device and time bucket to avoid unbounded partitions |

### 15.2. Document option with compound index

If `type` and `severity` filters frequently appear together, consider:

~~~javascript
db.deviceEvents.createIndex({
  deviceId: 1,
  type: 1,
  severity: 1,
  occurredAt: -1,
  eventId: -1
});
~~~

Query:

~~~javascript
db.deviceEvents.find(
  {
    deviceId: "sensor-01",
    type: "TEMPERATURE",
    severity: "WARN",
    occurredAt: {
      $gte: new Date("2026-11-01T00:00:00Z"),
      $lt: new Date("2026-12-01T00:00:00Z")
    }
  },
  {
    _id: 0,
    eventId: 1,
    type: 1,
    severity: 1,
    occurredAt: 1,
    temperatureC: 1
  }
)
.sort({ occurredAt: -1, eventId: -1 })
.limit(50);
~~~

If the API allows omitting `severity` or `type`, those variants must be evaluated separately because an omitted field in the middle of an index prefix can affect index usage for sorting.

### 15.3. Wide-column option for a well-defined query pattern

Suppose the query almost always requires both `type` and `severity`:

~~~sql
CREATE TABLE events_by_device_type_severity_day (
    device_id text,
    event_type text,
    severity text,
    event_day date,
    occurred_at timestamp,
    event_id text,
    temperature_c double,
    PRIMARY KEY (
        (device_id, event_type, severity, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

Query:

~~~sql
SELECT event_id, occurred_at, temperature_c
FROM events_by_device_type_severity_day
WHERE device_id = 'sensor-01'
  AND event_type = 'TEMPERATURE'
  AND severity = 'WARN'
  AND event_day = '2026-11-14'
LIMIT 50;
~~~

Reads quickly within a single partition matching the chosen keys. However, if results spanning multiple days are needed, the application must read relevant buckets and merge in order. If `severity` changes after write, the model and sync logic must handle moving across status groups.

### 15.4. Which option is better?

You cannot conclude from syntax alone. Inspect:

- How many events does one device produce per day?
- Is `severity = WARN` rare or frequent?
- Does the API often omit type/severity filters?
- Do users typically view one day or an entire year?
- Is cross-bucket pagination needed?
- How much do extra indexes affect peak write throughput?
- Are there late-arriving events with old `occurredAt` but recent `ingestedAt`?

With a document database, different queries can be served by multiple indexes if the cost is acceptable. With wide-column, certain queries may require **separate read tables**. Each option must be measured under representative conditions.

## 16. Self-practice exercises

### Exercise 1: Ask questions before choosing an index

An API displays 30 active products of a store:

~~~http
GET /shops/shop-7/products?category=book&sort=price_asc&limit=30
~~~

Identify:

1. Required filters and optional filters.
2. Sort order with a tie-breaker for stable pagination.
3. Which fields are needed in the list response.
4. A MongoDB index suitable for the query with category.
5. Whether the query **without category** requires another index.

Approach to consider: `shopId` and `category` are equality; `price ASC, productId ASC` is the sort. Consider index `(shopId, category, price, productId)`; if category is omitted while still sorting by price across the whole shop, evaluate another index. Also consider filtering `active = true` or inventory availability if business rules require it.

### Exercise 2: Find bugs in a pagination query

A developer writes:

~~~javascript
db.orders.find({ customerId: "customer-42" })
  .sort({ createdAt: -1 })
  .skip(100000)
  .limit(20);
~~~

Explain:

- Why can deep pages be expensive?
- Why can missing a tie-breaker make results unstable?
- If new data is inserted between two reads, what problem can offset cause?
- Provide a valid cursor for the sort order `createdAt DESC, _id DESC`.

### Exercise 3: Fix CQL table keys for the query

Table:

~~~sql
PRIMARY KEY ((status), customer_id, created_at, order_id)
~~~

The system primarily queries the 20 newest orders **of one customer**. Evaluate:

- Does `status` have too few distinct values to be the sole partition key?
- Must the query know `status` to pick a partition?
- Is sorting by `created_at` for one customer convenient with this structure?
- Should `(customer_id, order_month)` be used as the partition key, plus a separate status table if status queries matter?

There is no single fixed answer without knowing the load; what matters is explaining queryability, data distribution, and cost.

### Exercise 4: Result limits after filtering

In a DBMS that reads up to 20 items and only then applies `severity = ERROR`, the first page returns 0 items yet includes a continuation token. What should the API conclude?

**Guidance:** it cannot conclude there are no errors yet. It must continue following the DBMS continuation token/pagination within a defined budget to find enough matching items or reach the end of data.

### Exercise 5: Design an endpoint with three sort modes

A product catalog page allows:

- Newest: `createdAt DESC, productId DESC`.
- Lowest price first: `price ASC, productId ASC`.
- Best selling: `salesScore DESC, productId DESC`.

Different sorts may require different indexes or read tables. Build a matrix of common filters against each sort order, flag which query variants must be optimized first, and note whether `salesScore` mutates too frequently to serve as a primary sort key.

## 17. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| "If a field exists in the document, filtering on it will be fast." | Efficiency depends on indexes, selectivity, and how much data must be scanned. |
| "The primary key is always the best filter key for every API." | Looking up by ID vs. by tenant/customer/time are different access patterns. |
| "Status has few values, so using it as a partition key makes sense." | Low cardinality can cause huge or hot partitions. |
| "An index containing all fields is guaranteed to be optimal." | Field order, sort directions, equality/range conditions, and query plans determine usability. |
| "LIMIT 20 means the DBMS reads exactly 20 records." | The DBMS may scan, filter, or sort many candidates before returning 20. |
| "Without ORDER BY, results usually follow insertion order." | There is no ordering guarantee unless the query explicitly specifies it. |
| "Sorting by timestamp alone suffices for pagination." | Equal values require a unique tie-breaker and stable comparator. |
| "A cursor always provides a consistent snapshot." | A cursor marks an order position; underlying data can still change between reads. |
| "One compound index solves every filter combination." | Omitting a condition mid-prefix can alter filter/sort execution plans. |
| "ALLOW FILTERING is a Cassandra optimization." | It can trigger expensive scans; review the query-driven key model instead. |
| "Adding more buckets always improves performance." | Writes may spread better, but reads must fan out and merge multiple results. |
| "DynamoDB Query Limit always returns the desired item count after FilterExpression." | Limit applies to evaluated items; check `LastEvaluatedKey`. |

## 18. Conclusion

Query-driven NoSQL design must begin with three interconnected questions:

1. **Filter by which keys?** Determine equality conditions, range conditions, required fields, optional filters, cardinality, skew, and authorization boundaries.
2. **Sort in what order?** Choose fields with accurate business semantics, ascending/descending direction, and a unique tie-breaker for deterministic pagination.
3. **Return at most how many results?** Specify page size, projection, cursor, timeouts, and policy for data changing between pages.

These three questions lead to choosing **partition/shard keys, clustering/sort keys, compound indexes, or dedicated read tables**. MongoDB commonly uses compound indexes for filter-and-sort patterns; Cassandra ties queryability to partition/clustering keys; DynamoDB has its own key conditions and pagination rules. Every system has limits that must be verified.

**Query efficiency is not decided by `LIMIT` alone, but by the DBMS's ability to locate the right data group and read in the right order with minimal work.** Measure execution plans, examined records/partitions, p95/p99, index cost, and pagination correctness on realistically distributed data, then refine the model before load outgrows capacity.
