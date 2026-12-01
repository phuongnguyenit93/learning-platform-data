# Designing Tables, Documents, and Keys per Query Group

When designing a NoSQL database, simply knowing the system has entities like **Customer**, **Product**, **Order**, or **Inventory** is not enough. The same **Order** entity may need to be read by order ID, listed by customer, filtered for pending orders of a store, searched by multiple conditions, or aggregated into revenue. Each read pattern has different input keys, filter conditions, ordering, result sizes, and consistency requirements.

**Query-driven data modeling** is the process of listing important read–write paths, grouping them by access shape, and then selecting **tables, documents, keys, indexes, or data projections** to serve each group. One structure can serve multiple queries that share an access path. When queries require different keys, intentionally duplicating stored data can sometimes have more predictable cost than scanning large volumes of data.

Across NoSQL systems, this choice takes different forms:

- **Wide-column model** such as Cassandra/ScyllaDB: designing **partition keys**, **clustering keys**, and per-access-pattern tables.
- **Document model** such as MongoDB: deciding **embed vs. reference**, document boundaries, and **compound indexes**.
- **Key–value/item** such as Redis/DynamoDB: choosing **key formats**, item shapes, sort keys, TTLs, and secondary access paths.
- **Graph model**: choosing starting nodes, edge types and directions, traversal bounds; sometimes adding precomputed read structures.

Examples in this lesson are illustrative to teach the methodology. Exact syntax, indexing features, and transactions must be verified against **the product, version, topology, and configuration in use**.

## 1. From requirements to a query catalog

Suppose an e-commerce application has the following features:

| ID | Feature | Typical query or operation | Primary inputs |
| --- | --- | --- | --- |
| **Q1** | View order details | GET /orders/{orderId} | tenantId, orderId |
| **Q2** | View purchase history | GET /customers/{customerId}/orders | tenantId, customerId, cursor |
| **Q3** | View pending orders at store | GET /stores/{storeId}/orders?status=PENDING | tenantId, storeId, status, cursor |
| **Q4** | View product | GET /products/{productId} | tenantId, productId |
| **Q5** | Search products with filters | GET /products?category=...&priceMin=... | tenantId, category, price, keyword |
| **Q6** | View and edit cart | GET/PATCH /customers/{customerId}/cart | tenantId, customerId |
| **Q7** | Reserve stock for order | POST /reservations | tenantId, orderId, SKU, quantity |
| **Q8** | View daily revenue | GET /reports/daily-revenue | tenantId, storeId, date range |

This catalog is a **design input**, not a mandatory list of tables to create. For example, Q1 and Q2 might be served by the same MongoDB collection with two different indexes; Cassandra might need **orders_by_id** and **orders_by_customer_month**; DynamoDB might use primary items plus a GSI or separate item feeds.

### Questions to ask for every query

1. **Can the primary key be determined from the request?** For example, Q1 has `orderId`; Q5 may only have category and price range.
2. **How much data is returned?** One item, 20–50 items per page, an entire month's data, or a report scanning millions of records?
3. **Is sorting needed?** Newest first, ascending price, relevance, or unordered?
4. **What is the selectivity?** An email matching one person differs from status ACTIVE matching 90% of orders.
5. **What is the read–write load?** A hot API called 2,000 times/second differs from an overnight report.
6. **Is key distribution skewed?** One large store or a promotional product can be a hot key.
7. **How fresh must data be?** Must read-after-write see the change immediately, or is an asynchronously updated projection acceptable?
8. **Where do business invariants live?** Not overselling stock or avoiding duplicate reservations must be resolved on the write path.
9. **How does data grow over time?** Does a customer have 20 orders, or does a tenant have hundreds of millions of orders?
10. **What is the security boundary?** Does every query filter by tenant and check caller permissions?

## 2. Group queries by access shape

Instead of saying "query orders" generically, group by **access pattern**:

| Group | Characteristics | Structures commonly considered |
| --- | --- | --- |
| **Lookup by ID** | One identifier input, one record | Key/item/document by ID |
| **List by owner** | Customer/store known, time ordering needed | Partition key + sort/clustering key, compound index |
| **List by status** | Tenant/store/status known | Status-oriented table, GSI, or appropriate secondary index |
| **Multi-condition filter** | Price, name, brand, category, flexible sort | Compound/multikey index or search engine |
| **Aggregate read** | Fetch cart and cart lines together | Embedded document, Hash, or bounded key structure |
| **Conditional write** | Must check stock/version before writing | Atomic item/document update, CAS, transaction |
| **Counter/rate limit** | Increment/decrement by key or time window | Atomic increment, TTL, stats key |
| **Analytics** | GROUP BY day, aggregate across many orders | Pre-aggregation, streaming, or analytical store |
| **Relationship traversal** | Find connections across multiple nodes | Graph traversal, query-oriented relationship tables |

**There is no rule saying "create one table per query".** Consolidate queries that can share keys and read paths, but do not force queries with different orderings or scopes into one structure that triggers full data scans.

## 3. Write measurable query contracts

Example specification for Q2:

~~~yaml
queryId: Q2
purpose: "Latest order history of a customer"
requiredInputs:
  - tenantId
  - customerId
optionalInputs:
  - cursor
sort: "createdAt DESC, orderId DESC"
pageSize: 50
cardinality:
  medianOrdersPerCustomer: 20
  highestOrdersPerCustomer: 100000
workload:
  peakRequestsPerSecond: 800
consistency: "Freshness agreed with business"
retentionYears: 5
acceptance:
  p95LatencyMs: 150
  p99LatencyMs: 400
~~~

These numbers are **illustrative assumptions**, not an approved SLO for any product. The spec also needs measurement region, topology, total system record count, retry conditions, and latency calculation method. Still, it already surfaces three critical decisions:

- **tenantId + customerId** is the required scope to locate data.
- **createdAt + orderId** produces deterministic ordering when two orders share a timestamp.
- Some customers have huge histories, so **time buckets** and cursors should be considered instead of letting a partition grow unboundedly.

Each query needs a **concrete access path**, **measurement thresholds**, **a plan for handling new/deleted data**, and **a recovery strategy for read models**.

## 4. One source dataset may need multiple views

Suppose an order is:

~~~json
{
  "orderId": "o-9001",
  "tenantId": "tenant-a",
  "storeId": "store-12",
  "customerId": "customer-42",
  "createdAt": "2026-11-14T10:10:30Z",
  "status": "PENDING",
  "currency": "VND",
  "totalAmount": 250000,
  "items": [
    {
      "sku": "P-100",
      "quantity": 2,
      "unitPrice": 125000
    }
  ]
}
~~~

This order needs to be accessed in several ways:

~~~text
Q1: orderId
       -> Read an exact single order.

Q2: tenantId + customerId + time
       -> List customer's orders, newest first.

Q3: tenantId + storeId + status + time
       -> Order queue per store.

Q8: tenantId + storeId + day
       -> Aggregate revenue and order count.
~~~

If stored only by **orderId**, Q1 is fast, while Q2, Q3, and Q8 need extra indexes, read copies, or aggregation logic. If stored everything under **storeId** to serve Q3, Q1 and Q2 become hard to locate.

This is why **denormalization** exists: storing a subset of the same order's information across multiple predefined read paths.

### Source of truth and read models

An example:

~~~text
orders_by_id                 -> authoritative state record
orders_by_customer_month     -> purchase history
orders_by_store_status_day   -> pending fulfillment list
daily_revenue                -> aggregated metrics
orders_search                -> flexible search
~~~

Not every place needs to store all fields. A list table usually only needs ID, status, amount, date, and a short name; when the user opens a specific order, Q1 fetches full details.

You must answer clearly: **which record is the source of truth, which are projections, and who is responsible for syncing when an order changes status?**

## 5. Designing tables per query group in Cassandra/ScyllaDB

In the CQL model, a table is typically laid out by **partition key** (to locate a data group) and **clustering key** (to define ordering within the group). Examples here use Cassandra-style syntax. Specific capabilities and limits must be checked against the running product and version.

### 5.1. Q1 — Order lookup by ID

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    store_id text,
    customer_id text,
    created_at timestamp,
    status text,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Query:

~~~sql
SELECT store_id, customer_id, status, total_amount
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Here each **tenant_id + order_id** combination identifies a small partition. Using only `tenant_id` as the partition key for all orders of a tenant could cause large tenants to create oversized partitions and hotspots. However, the `order_id` table **does not directly support** listing orders by `customerId` or status.

### 5.2. Q2 — Customer order history, newest to oldest

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    placed_at timeuuid,
    order_id uuid,
    store_id text,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        placed_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id ASC
);
~~~

Read path:

~~~sql
SELECT placed_at, order_id, store_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 50;
~~~

**month_bucket** can be formatted as **YYYY-MM** in a specified timezone (typically UTC when storing). It bounds the row count per customer in each partition. When reading history spanning multiple months, the application reads the newest month first and steps back to earlier months. The cursor must carry **both the bucket and current read position**, not just a page number.

Do not bucket by day for all customers if most have only a few orders per year, as that creates too many tiny partitions and complicates the read path. Conversely, a customer with millions of orders per month may need a finer bucket. Granularity must be based on **partition size in the extreme cases**.

### 5.3. Q3 — Orders by store and status

~~~sql
CREATE TABLE orders_by_store_status_day (
    tenant_id text,
    store_id text,
    status text,
    day_bucket date,
    placed_at timeuuid,
    order_id uuid,
    customer_id text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, store_id, status, day_bucket),
        placed_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id ASC
);
~~~

Query:

~~~sql
SELECT placed_at, order_id, customer_id, total_amount
FROM orders_by_store_status_day
WHERE tenant_id = ?
  AND store_id = ?
  AND status = ?
  AND day_bucket = ?
LIMIT 50;
~~~

This table serves **store + status + day** queries via a direct access path. When status changes PENDING → PAID, the data must leave the old partition and appear in the new partition. If the application issues two independent delete/insert operations, one might succeed while the other fails.

**Query-oriented tables do not automatically keep data consistent across multiple tables.** You must define the source of truth, event ordering, idempotency, retries, reconciliation, and acceptable lag. Do not mistake Cassandra's **BATCH** for an RDBMS multi-partition transaction with general isolation and rollback.

### 5.4. Choosing partition keys must account for load skew

| Key | Favorable read path | Risk |
| --- | --- | --- |
| (tenantId) | List tenant data | Large tenants create gigantic partitions |
| (tenantId, orderId) | Single-order lookup | Cannot list directly by customer |
| (tenantId, customerId) | Customer history | Heavy-history customers cause unbounded partition growth |
| (tenantId, customerId, month) | Bucketed history | Long-range queries must read multiple buckets |
| (tenantId, status) | Orders by status | Common values create hot partitions |
| (tenantId, storeId, status, day) | Daily store queue | Status transitions require insert/delete; may need multiple buckets |

**A table keyed cleanly for a query can still be slow if partitioning is overly skewed.** Benchmarks must measure partition size, per-key request rate, tombstones, and hot nodes—not just total row counts.

### 5.5. Why not use ALLOW FILTERING instead of a proper model?

~~~sql
SELECT *
FROM orders_by_tenant
WHERE status = 'PENDING'
ALLOW FILTERING;
~~~

Depending on schema and version, this style of query can force reading large numbers of rows before filtering. **ALLOW FILTERING is not an indexing mechanism** and does not turn a scan into a cheap access path. If status queries are important and run frequently, evaluate a query-oriented table, an engine/version-appropriate secondary index, or a search system.

## 6. MongoDB: using document shape and indexes to serve multiple queries

MongoDB supports lookups by document ID, compound indexes, and richer conditional queries than many key–value engines. **You do not have to create a separate collection per query.** The same **orders** collection can serve Q1 and Q2 via different indexes.

### 6.1. Q1/Q2 on one collection

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);

db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  orderId: -1
});

// Q1: lookup
db.orders.findOne({
  tenantId: "tenant-a",
  orderId: "o-9001"
});

// Q2: customer history
db.orders.find({
  tenantId: "tenant-a",
  customerId: "customer-42"
})
.sort({ createdAt: -1, orderId: -1 })
.limit(50);
~~~

The second index reflects equality conditions on tenant/customer and ordering on `createdAt`/`orderId`. It does not automatically optimize **all** filters and sorts, such as querying by amount or product name. Use **explain** on realistic workloads and inspect documents examined vs. returned.

For deep pagination, a cursor based on **(createdAt, orderId)** avoids heavy skip costs and reduces duplicate/skipped items during inserts. However, pages do not automatically form a consistent snapshot unless the DB provides such a contract.

### 6.2. Q4 — Reading a product and frequently used fields

~~~javascript
db.products.insertOne({
  _id: "tenant-a:P-100",
  tenantId: "tenant-a",
  productId: "P-100",
  name: "Insulated Bottle",
  categoryId: "drinkware",
  price: 125000,
  tags: ["steel", "vacuum"],
  updatedAt: ISODate("2026-11-14T10:10:30Z")
});

db.products.findOne(
  { _id: "tenant-a:P-100" },
  { name: 1, categoryId: 1, price: 1, tags: 1 }
);
~~~

Here the ID includes the tenant to avoid collisions. If a product has huge descriptions or rarely used fields, they can be split out to shrink payloads; however, splitting introduces another read or join requirement. Choose according to the field groups APIs actually need.

### 6.3. Q5 — Searching by category and price range

~~~javascript
db.products.createIndex({
  tenantId: 1,
  categoryId: 1,
  price: 1,
  _id: 1
});

db.products.find({
  tenantId: "tenant-a",
  categoryId: "drinkware",
  price: { $gte: 100000, $lte: 250000 }
})
.sort({ price: 1, _id: 1 })
.limit(30);
~~~

This is an access path for **category + price range**. If users want **full-text search**, multiple optional filters, relevance ranking, faceting, and tag queries, consider additional indexes or a search engine. Creating compound indexes for every combination can cause uncontrolled disk usage and write amplification.

### 6.4. Q6 — Embed the cart when read/written together

~~~json
{
  "_id": "tenant-a:customer-42:cart",
  "tenantId": "tenant-a",
  "customerId": "customer-42",
  "version": 7,
  "items": [
    {"sku": "P-100", "quantity": 2, "unitPrice": 125000},
    {"sku": "P-200", "quantity": 1, "unitPrice": 89000}
  ]
}
~~~

If users usually open the **entire cart** and a cart has bounded lines, **embedding** lines into one document reduces read round-trips and updates multiple fields as one atomic unit. Still, do not embed unboundedly or pack independently mutating high-velocity fields into one hot document.

When two browser tabs edit the cart concurrently, use **conditional updates/versioning** or suitable array-update primitives to prevent lost updates. **Global SKU stock** is shared across many carts; you cannot guarantee against overselling merely because a cart updates atomically.

### Embed or reference?

| Characteristic | Embedding fits better | Referencing fits better |
| --- | --- | --- |
| Read together | Frequently | Rarely |
| Child set size | Small, bounded | Large or unbounded growth |
| Lifecycle | Tied to parent | Independent |
| Updates | Needs atomicity in same document | Multiple entities updated independently |
| Relationship | One-to-few, clear ownership | Many-to-many, shared |
| Child pagination | Rarely needed | Frequently needed |

Just because "data is related" does not mean you must embed. What matters are **read paths, write paths, and size limits**.

## 7. DynamoDB: PK/SK/GSI as direct parts of query design

In DynamoDB, **GetItem** reads by full key; **Query** uses the partition key and can constrain the sort key. **Scan** is not a default strategy for high-load APIs. Gather sufficient access patterns before designing primary keys and secondary indexes.

### 7.1. One table holding multiple item types

For example, a **Commerce** table with two string key attributes **PK** and **SK**:

| Item type | PK | SK | Meaning |
| --- | --- | --- | --- |
| ORDER | TENANT#t1#ORDER#o9001 | META | Order details by ID |
| CUSTOMER_ORDER | TENANT#t1#CUSTOMER#c42 | ORDER#2026-11-14T10:10:30Z#o9001 | Customer history feed |
| STORE_PENDING_ORDER | TENANT#t1#STORE#s12#PENDING#2026-11-14 | ORDER#2026-11-14T10:10:30Z#o9001 | Daily PENDING list per store |
| PRODUCT | TENANT#t1#PRODUCT#p100 | META | Product details |

Q1 uses `GetItem` with the ORDER's exact **PK/SK**. Q2 uses `Query` on **PK=TENANT#t1#CUSTOMER#c42**, `begins_with` on `SK` with `ORDER#`, and **ScanIndexForward=false** provided the timestamp format is normalized so string sort matches chronological order. Q3 queries the partition containing tenant/store/status/day.

This is an example of **multi-item read models in one table**, not an automatically synchronized operation. If one order exists as three items, creation and updates must be coordinated deliberately. You can use **TransactWriteItems** within the limits and transaction scope supported by the API, or use events/CDC and allow read models to update asynchronously per contract.

### 7.2. GSI instead of separate feed items

Another option: the order item carries attributes used as GSI keys:

~~~json
{
  "PK": "TENANT#t1#ORDER#o9001",
  "SK": "META",
  "GSI1PK": "TENANT#t1#CUSTOMER#c42",
  "GSI1SK": "ORDER#2026-11-14T10:10:30Z#o9001",
  "status": "PENDING",
  "totalAmount": 250000
}
~~~

GSI1 with keys **GSI1PK/GSI1SK** lets you list orders by customer directly from order items. The upside is less custom feed-maintenance logic, yet a GSI adds storage/write cost; updates to GSIs are **asynchronous** and **Queries on GSIs use eventually consistent reads**. If UX requires seeing a newly written order immediately, define an appropriate strongly consistent read path or accept an updating state.

### 7.3. PK/SK design pitfalls

- Using **PK=TENANT#t1** alone for all orders can concentrate traffic onto a few partition keys.
- Using `orderId` as PK distributes Q1 well but does not solve Q2; a GSI or separate read model is needed.
- Time-based sort keys must have uniform timezone/precision formatting and a **tie-breaker** such as `orderId`.
- A global GSI on **STATUS#PENDING** across the entire system can concentrate too many reads/writes. Consider tenant/store/time buckets or another structure based on workload.
- GSI projection determines which attributes are available on the index; reading unprojected fields may require another read path.
- Changing status may change an item's GSI key or require deleting/inserting a feed item; account for propagation delay and stale states.
- GSIs and LSIs have different limits; do not treat them as interchangeable.
- Single-Region transactions do not automatically extend into atomic transactions across Regions or between DynamoDB and external systems.

**Single-table design** can be an effective option when access patterns are clear, not a mandatory rule for every service.

## 8. Redis: designing keys by operation, TTL, and data structure

Redis typically serves caches, sessions, counters, or paths needing fast lookups. **Key names** must be designed alongside data types and lifecycles.

| Category | Illustrative key | Suggested structure | Operation |
| --- | --- | --- | --- |
| Product detail cache | product:t1:p100 | String/Hash | GET/HGETALL |
| Shopping cart | cart:t1:c42 | Hash/String | Read/write aggregate |
| View count | views:article:42 | Integer string | INCR |
| Windowed rate limit | rate:t1:u42:20261114T10 | Counter + TTL | Atomic check/increment |
| Customer's latest orders | recent-orders:t1:c42 | Sorted set | ZRANGE/ZREVRANGE |
| Deduplication | idempotency:t1:order:o9001 | String/Hash | SET NX + status |

Example:

~~~redis
INCR views:article:42
SET idempotency:t1:order:o9001 "PROCESSING" NX EX 600
~~~

**INCR** is atomic on the key, yet not idempotent if a request retries. **SET NX EX** creates a temporary TTL-bounded claim in one command, though a `PROCESSING` claim does not automatically form a transaction with inventory deduction or payment. The design must specify how to look up results after a timeout, how to release claims, when to retry, and whether key expiration could allow late duplicates.

Never design an API that regularly runs **KEYS product:\*** to search by category: a key pattern is not an attribute index. If you need **category → list of productIds**, evaluate auxiliary sets/sorted sets, another database's index, or a search engine depending on query scope.

Also avoid funneling every request to update one ultra-hot summary key. Sharded counters can work for **eventually convergent statistics**, but should not be used naively for quotas or inventory requiring an atomic check against the total.

## 9. Flexible search queries need a separate path

Q5 can evolve into:

~~~text
/products?
  category=drinkware&
  brand=alpha&
  minPrice=100000&
  maxPrice=300000&
  name=thermal&
  sort=relevance&
  pageSize=30
~~~

Creating dedicated tables for **every combination** of category, brand, price range, name, rating, and sort order causes read structures to multiply uncontrollably. Group them instead:

1. **A few stable, selective filters:** compound indexes in a document database may suffice.
2. **Fixed read path, high QPS:** query-oriented tables or indexes with clear sort keys.
3. **Full-text, faceting, ranking, free-form filtering:** dedicated search engines are usually better suited, though they introduce a sync pipeline.

A search index is typically a **projection of the product source**. Search APIs can tolerate a few seconds of staleness; the checkout step must verify inventory and pricing against an authoritative source with appropriate guarantees before confirming. Never rely on search-index freshness in place of transactional checks.

## 10. Summary reports: reading from precomputed data

Q8 "daily revenue" should not scan every order whenever a dashboard opens. A read model can be used:

~~~text
daily_revenue:
  tenantId
  storeId
  day
  currency
  paidOrderCount
  grossAmount
  refundedAmount
  netAmount
  computedAt
  sourceWatermark
~~~

The read model updates from **payment and refund events** per a predefined policy. If a consumer receives the same event multiple times, unconditional addition double-counts; use **eventId/idempotency/versioning** or rebuildability from the authoritative ledger.

Before designing the schema, align on:

- Do PENDING orders count toward revenue, or only PAID/COMPLETED?
- Are refunds booked on the original transaction date or the refund date?
- Which timezone defines "day"?
- Are multiple currencies and exchange rates involved?
- How much lag is acceptable in reports?
- When the read model drifts, which source is used to reconcile and recompute?

This shows how **a proper data model** also depends on business semantics, not just GROUP BY syntax or key names.

## 11. Write flow: multiple read models must have a synchronization mechanism

An order may appear in multiple places:

~~~text
                       +--> orders_by_customer_month
orders_by_id --event---+--> orders_by_store_status_day
                       +--> search_orders
                       +--> daily_revenue
~~~

A fuller logical diagram:

~~~mermaid
flowchart LR
    API[Order Write API] --> SRC[Authoritative Data Store]
    SRC --> EVT[Outbox / CDC / Event Log]
    EVT --> CON[Idempotent Consumers]
    CON --> H[Customer History]
    CON --> S[Store Queue]
    CON --> X[Search Index]
    CON --> R[Daily Revenue]
    H --> READ[Read APIs]
    S --> READ
    X --> READ
    R --> READ
~~~

Common approaches:

- **Synchronous write inside a transaction:** use when changes fall within supported transaction scope and cost is acceptable.
- **Transactional outbox:** write business state and outbox record in the same local transaction, with a worker publishing events; requires idempotent consumers because deliveries may retry.
- **CDC / change stream:** capture changes from the source when product capabilities and limits fit; requires checkpointing, disconnect handling, and replay management.
- **Dual writes without transactions:** prone to partial failures where one side succeeds and the other fails. Must have a recovery/reconciliation protocol if used.
- **Batch / rebuild:** reasonable for reports or search indexes that do not require immediate updates.

### Status updates require versioning

~~~json
{
  "orderId": "o-9001",
  "status": "PAID",
  "version": 5,
  "updatedAt": "2026-11-14T10:12:00Z"
}
~~~

If event v5 arrives before v4 due to retries or disconnects, the consumer must not silently overwrite PAID back to PENDING. Enforce rules such as **accept only newer versions**, track processed states, use idempotency, or apply validated state-transition logic.

When status changes, **orders_by_store_status_day** must remove the old PENDING entry and insert the new PAID entry. If these operations are separate, a brief convergence window may occur; the API must define what results are observable during that window.

### Where does read-your-writes come from?

An order creation API may return **SUCCESS** right after writing the source, while the history read model has not synced yet. If the client immediately reads history and does not see the order, the UX becomes confusing.

Options include:

- Returning `orderId` and letting the status API read directly from the authoritative source.
- Using product-appropriate session/read consistency mechanisms.
- Showing a bounded "updating" state rather than pretending the order vanished.
- Waiting for the projection to reach the contract watermark/version if cost allows.

There is no single consistency level for all read models; design per feature.

## 12. Business invariants must not be delegated to read models to enforce

Suppose two customers simultaneously reserve the last unit of a product. Both read `stock = 1` and write `stock = 0` if code uses unconditional read-then-write. Having **orders_by_customer** and **orders_by_store** tables does not solve this race.

You need the right primitive where stock is protected:

~~~text
Reserve(sku, qty, orderId):
    If orderId was already processed:
        return previous result, do not deduct again.

    If stock >= qty:
        atomically decrement stock and record reservation
    Else:
        return OUT_OF_STOCK.
~~~

This snippet expresses business intent, not a universal API. If stock and reservation live in **the same item/document** and the DB supports atomic conditions, they can be guarded in that scope. If across **multiple items/documents**, an appropriate transaction is needed. If across **multiple services**, use a state machine/saga, idempotency, compensation, and reconciliation.

A query-oriented read model can converge slowly within acceptable limits; **an anti-oversell invariant** normally cannot rely solely on an asynchronous projection.

## 13. Sorting and pagination must be designed upfront

A list needs deterministic ordering. Sorting by `createdAt` alone may fail when multiple orders share a timestamp:

~~~text
2026-11-14T10:10:30.000Z -> o1
2026-11-14T10:10:30.000Z -> o2
~~~

Use a composite sort key like **(createdAt DESC, orderId DESC)** or an equivalent ordering key, if supported by the engine and schema. For key–value stores, string timestamps must share a uniform format, timezone, and precision; in CQL, clustering keys must follow expected query order.

### Keyset/cursor pagination

~~~text
First page: fetch 50 newest orders by (createdAt DESC, orderId DESC).

Cursor:
    lastCreatedAt
    lastOrderId

Next page:
    fetch records whose key pair is less than cursor
    in the same order.
~~~

DynamoDB provides **LastEvaluatedKey**, which must be passed back per its API and cannot be replaced directly with a timestamp. In bucketed CQL tables, the cursor must carry both bucket info and read position. In MongoDB, seek predicates with a suitable index can be used.

**Large offsets** perform poorly across many data models and drift easily when new records are inserted. Cursors manage read positioning cleanly, yet **do not automatically provide snapshot consistency across requests** unless the database offers that guarantee.

## 14. TTL, state changes, and deletions are part of the schema

Many designs only describe **INSERT**, overlooking **UPDATE/DELETE/EXPIRE** cases.

| Change | Consequence to handle |
| --- | --- |
| Order PENDING → PAID | Remove/close old status entry, insert new entry, update projections. |
| Product changes category | Update category indexes or lists; avoid leftover stale entries. |
| Cart expires | TTL must match cart lifecycle; avoid stale carts reappearing. |
| Customer deleted | Delete/anonymize per policy across source, caches, indexes, and read models. |
| Late event arrives after delete | Avoid accidentally recreating a deleted record. |
| Retention period ends | Define how long data remains in backups/indexes. |

Every read model needs a lifecycle plan: when it is created, which version updates it, how it is deleted, whether it has its own TTL, and what source can backfill or rebuild it. **TTL in one system does not automatically sync TTL in another.** Deleting a source document also does not guarantee deleting Redis keys or independent search indexes.

## 15. Hot keys, large partitions, and uneven load

A query-driven schema can be syntactically valid yet fail under skewed traffic:

~~~text
Small tenant: 500 orders/day
Large tenant: 2,000,000 orders/day

If PK = tenantId:
  large tenant concentrates massive data and requests.

If PK = (tenantId, status):
  common PENDING/PAID statuses can become hot partitions.
~~~

Key selection must consider both **record count** and **traffic per key**, not just global cardinality.

Common strategies to consider:

- Bucket by day/month when queries always carry time ranges.
- Add `storeId`/`customerId` or partitioning dimensions aligned with APIs.
- Spread keys with hash/suffixes when hot partitions must be relieved, accepting multi-bucket fan-out reads.
- Separate heavy-read analytics models from critical transactional records.
- Use caching with explicit invalidation and freshness policies.
- Cap page sizes and expensive query costs.
- Measure p95/p99 for extreme tenants and keys.

Adding synthetic shards can relieve write bottlenecks, yet forces read queries to fan out and merge results. Decisions must rest on real workloads.

## 16. Estimating data duplication costs

Suppose there are 10 million orders:

~~~text
Average source record:              1,024 bytes / order
Customer history feed:                250 bytes / order
Store and status feed:                220 bytes / order
Search projection:                    400 bytes / order
~~~

Rough logical payload size:

| Structure | Estimate |
| --- | ---: |
| Order source | ~9.54 GiB |
| Customer feed | ~2.33 GiB |
| Store/status feed | ~2.05 GiB |
| Search projection | ~3.73 GiB |
| **Total illustrative payload** | **~17.65 GiB** |

These numbers are **not actual disk usage**: there are also metadata, internal indexes, replication, compression, journals, tombstones, and backups. Still, they show that extra read models carry real cost. When an order changes status four times, a status-keyed table incurs multiple delete/insert operations rather than just one final record.

~~~text
Fewer read models:
    Fewer writes / less storage
    Yet secondary queries may scan heavily or need multiple round-trips.

Many read models:
    Primary queries route cleanly with predictable latency
    Yet writes/updates/deletes, reconciliation, and backfills are more complex.
~~~

The goal is **total cost aligned with read/write ratio and SLOs**, not minimizing table count or maximizing index count.

## 17. Multi-tenancy and authorization in the access path

If an application serves multiple tenants, every query must ensure it never returns another tenant's data.

~~~text
Request:
  GET /orders/o-9001

Backend:
  Authenticate caller and resolve trusted tenant.
  Lookup order by (tenantId, orderId).
  Enforce permissions per business contract.
~~~

Placing `tenantId` in a partition key or compound index aids routing and logical isolation, **not replacing authorization**. If a client can send an arbitrary `tenantId`, the backend must verify the caller's permissions for that tenant.

In MongoDB, a unique index on email can be collection-wide unique or unique per **(tenantId, email)**; choose the right contract. In Redis, tenant-prefixed keys prevent naming collisions yet do not enforce access control by themselves. In all read models—including search indexes—preserve `tenantId` and constrain scope right at the entry of the access path.

## 18. Benchmarking per query group and full workload

A model passing Q1 yet failing Q3 still fails the application. Measure each query shape individually, then test a realistic mix while writes and background jobs run concurrently.

| Query | Assumed peak load | Result size | Illustrative threshold |
| --- | ---: | --- | --- |
| Q1 Order lookup | 1,000 req/s | 1 item | p95 ≤ 80 ms |
| Q2 Customer history | 600 req/s | 50 items | p95 ≤ 150 ms |
| Q3 Pending by store | 250 req/s | 50 items | p95 ≤ 180 ms |
| Q4 Product lookup | 1,500 req/s | 1 item | p95 ≤ 100 ms |
| Q5 Product filters | 400 req/s | 30 items | p95 ≤ 300 ms |
| Q7 Reserve stock | 150 req/s | 1 write result | Zero oversell; latency per contract |
| Q8 Daily revenue | 30 req/s | Per day/store | Freshness ≤ 60 seconds if acceptable |

These numbers are **synthetic to illustrate setting criteria**, not measured benchmarks of Cassandra, MongoDB, DynamoDB, or Redis.

### What must be measured

1. **Offered RPS, successful RPS, and error rate** per query group.
2. **p50, p95, p99 latency**, timeouts, and client-to-full-response time.
3. **Rows/items scanned** compared to rows returned.
4. **Partition/shard/node fan-out** touched by a query.
5. **Read/write resource cost**: CPU, RAM, network, disk I/O, and cache.
6. **Hot partitions**, resource utilization of the hottest node, and per-tenant skew.
7. **Read-model update cost**, consumer backlog, and index lag.
8. **Result correctness**: no overselling, no duplicates on retry.
9. **Recoverability** when rebuilding indexes, replaying events, or failing over.
10. **Storage cost and growth** when data exceeds RAM and spans years of retention.

MongoDB provides `explain` to inspect index plans and documents examined. Cassandra/ScyllaDB offers per-query and per-partition tracing/metrics. DynamoDB exposes capacity consumption, Query/Filter metrics, and hot-partition telemetry. Redis provides latency, memory, and command/network metrics. Tool names vary by product; the target is measuring **real access cost**, not just how fast a tiny demo runs.

**Avoid benchmarking with uniformly distributed keys** if production has a few giant tenants or promotional products receiving most requests.

## 19. When query needs change, how does the schema evolve?

Suppose six months later the application adds a query: "all refunded orders by date range and partner ID." You do not necessarily modify the source table immediately for one new query. The workflow should be:

1. Document query shape, inputs, sort, limit, QPS, and freshness.
2. Check whether existing indexes/structures can serve it efficiently.
3. Compare secondary indexes, GSIs, denormalized tables, or search models.
4. Select the data source and change stream feeding the new structure.
5. **Backfill** historical data from a reliable source.
6. Verify versions, record counts, accuracy, and consumer catch-up.
7. Shift traffic gradually while monitoring latency, errors, and resources.
8. Keep a rollback plan; retire old structures only when no queries depend on them.

A **CREATE INDEX** or new table does not automatically mean historical data is populated, the index build is finished, or the sync pipeline has caught up. Require an evidence-based "ready" check rather than schema metadata alone.

## 20. Structure selection matrix per query group

| Requirement | Wide-column | Document | Key–value/item |
| --- | --- | --- | --- |
| Get one record by ID | Exact partition key | `_id` or unique compound index | GetItem / GET by key |
| Customer history over time | Customer + time-bucket table, clustering | Compound index customer/time | Customer PK + time SK; GSI/feed if base key differs |
| Orders by store + status | Table by store/status/day | Compound index if workload fits | GSI or feed item by store/status/day |
| Read cart with all lines | Groupable by partition, workload dependent | Embed bounded lines | Hash/item or single aggregate value |
| Multi-filter product search | Tables for finite shapes or secondary search | Compound/multikey/search index | Secondary index/GSI for fixed queries; search for flexible |
| Deduct stock if sufficient | Engine-appropriate conditions/transactions | Atomic conditional document update | Conditional UpdateItem or atomic script/primitive |
| Statistics counters | Engine-specific counters/models | `$inc` on document | INCR/ADD per key/item |
| Summary reports | Updated aggregate tables | Aggregations/precompute/indexes per load | Counter/summary items, analytics pipelines |

This table is an **options map**, not a guarantee that every product in a category supports identical features. Final decisions must rely on actual queries, versions, consistency, benchmarks, and operational readiness.

## 21. Practice exercise: ticket booking system

Suppose you need to manage **Event**, **Seat**, and **Reservation** with requirements:

- View ticket details by `ticketId`.
- List a user's latest tickets.
- List available seats by event and section.
- Hold a seat for five minutes without double-booking.
- Aggregate ticket sales per day.
- Search events by name, venue, and time window.

### Grouping queries into read/write models

| Group | Suggested access path | Key issues |
| --- | --- | --- |
| Ticket details | `ticketId` → ticket | Lookup, tenant/security |
| User's tickets | `userId` + time → list | Sort, cursor, multi-year data |
| Available seats | `eventId` + `section` + status → list | Hot events, rapid churn |
| Hold seat | `eventId` + `seatId` → conditional claim | Prevent double-hold, TTL/idempotency |
| Daily ticket sales | `daily_sales` summary | Aggregation, event replay |
| Search events | Filtered search/index | Full-text, geospatial, freshness |

### Invariants and lifecycle

~~~text
One (eventId, seatId) has at most one active reservation.
One reservationId must not hold the seat a second time on retry.
Expired reservations must be released safely.
Valid paid orders must be recorded in the authoritative source.
The search index may lag on updates,
but seat-hold decisions must never trust search alone.
~~~

If seat-hold keys use TTL while events expire independently, clarify **who updates seat status and order status**; TTL on one key does not automatically run transactions across related structures. A blockbuster event can create hot partitions when everyone tries to hold seats in one section; partitioning by section/seat may be needed while still enforcing seat-level invariants.

Learners can sketch three designs: **MongoDB with conditional document updates and indexes**, **Cassandra with event/seat tables and user read tables**, and **DynamoDB/Redis with conditional keys and auxiliary read models**. Then compare round-trips, contention, transaction scope, TTL, recovery, and cost at peak load.

## 22. Final decision workflow

~~~mermaid
flowchart TD
    A[List APIs and query shapes] --> B[Group by keys, filters, sort, limit]
    B --> C[Mark invariants and consistency]
    C --> D[Choose document / partition / item / key]
    D --> E{Any query need a different access path?}
    E -->|Yes| F[Index, GSI, read-model table, or search]
    E -->|No| G[Existing read path]
    F --> H[Design updates, deletes, TTL, replay]
    G --> I[Benchmark representative workload]
    H --> I
    I --> J{Meets latency, correctness, cost?}
    J -->|No| D
    J -->|Yes| K[Document contract and operations]
~~~

Summary of decisions required in the design document:

1. Every critical query must state **inputs, keys, access path, and ordering**.
2. Every structure must have **one or more queries it serves directly**.
3. Every replica/read model must specify its **source of truth and sync rules**.
4. Every key business operation must define **invariants, atomic boundaries, and retry/idempotency**.
5. Every partition/key must be evaluated under **extreme data sizes and traffic skew**.
6. Every schema/index change needs **backfill, rollout, recovery, and rollback**.
7. Every decision must be validated by **latency, throughput, correctness, freshness, and cost**, not merely table or index counts.

## Conclusion

Designing **tables, documents, and keys per query group** enables NoSQL systems to locate data the exact way the application uses it: direct lookups, owner/time lists, status filters, flexible search, aggregate reads, or conditional updates. For wide-column stores, the focus is **partition/clustering keys and per-pattern tables**; for documents, **document boundaries, embed/reference, and indexes**; for key–value/items, **key patterns, PK/SK, TTL, and secondary access paths**.

A design is sound when it clearly answers: **how queries find data quickly, where data is updated and deleted, how fresh projections are, where business invariants are protected, and how to recover when synchronization fails**. The fewest tables or the most indexes is never the goal; the goal is serving the workload with defined performance, correctness, and cost.
