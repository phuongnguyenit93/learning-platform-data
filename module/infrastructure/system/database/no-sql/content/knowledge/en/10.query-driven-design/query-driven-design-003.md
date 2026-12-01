# Choosing the Storage Unit from Data Commonly Read or Written Together

In NoSQL, the key design question is usually not "what tables exist?" but **"which pieces of data does each business request need to fetch or modify together?"** If data frequently read together is scattered across many objects, a single request must perform multiple lookups or combine data. If data that must always be updated as a consistent unit is split apart, a write operation may have to coordinate across multiple records, multiple partitions, or even multiple services.

From those read/write patterns, we determine the boundary of a **storage unit**: a document in a document database, an item in a key–value/document store, a key holding a data structure, or a partition and its clustered rows in a wide-column database. This decision is also shaped by **size, growth rate, ownership, data age, write contention, and the atomicity guarantees the system provides**.

This lesson uses an e-commerce system as a running example, then compares MongoDB, Redis, and Cassandra. The goal is to learn how to reason from **real queries and write operations** to **sensible data boundaries**, rather than forcing one embedding or referencing style onto every NoSQL database.

## 1. What is a "storage unit" in each NoSQL model?

A storage unit here is **the scope of data that the application decides to manage, read, or update together**. That concept relates to physical storage objects and transactions, though it does not always map one-to-one to a single physical unit inside the engine.

| System or model | Unit typically chosen during design | Why does the boundary matter? |
|---|---|---|
| **MongoDB / document** | One document, possibly containing nested objects/arrays | Read an aggregate via a single document; writes within one document are atomic at document scope |
| **DynamoDB / key–value and document** | One item identified by primary key | Read/update item by key; single-item changes have atomic/conditional mechanisms, while multi-item changes need explicit coordination |
| **Redis / key–value** | One key and value: String, Hash, List, Set... | Access by key; each command has specific semantics, and multi-key constraints require dedicated design |
| **Cassandra / wide-column** | One partition key and rows ordered by clustering columns | The partition key determines routing and read scope; row count in a partition affects size, pagination, and load |
| **Graph database** | Nodes/relationships and commonly traversed neighborhoods | Focuses on relationships to traverse; does not imply "embedding the whole graph" in one record |

Related terminology:

- **Aggregate**: a set of entities/values belonging to one business boundary, typically protecting certain invariants on change. This is a domain-design concept, not a MongoDB-specific data type.
- **Embedding**: placing child data inside a parent document or value.
- **Reference**: storing an ID to access an object with its own independent identity.
- **Co-location**: organizing data so parts used together are convenient to access; does not automatically guarantee the same node or a single transaction.
- **Access pattern**: how the application actually searches, filters, sorts, limits, reads, and writes data.
- **Consistency boundary**: the scope within which changes must be observed as a consistent operation per the business contract.

**Data read together** is a strong signal to consider placing items close together. **Data written together that must preserve invariants** is a signal to consider sharing an atomic update boundary. Both signals often align, but sometimes conflict: the same piece of information appears on many screens while having only a single authoritative source of updates.

## 2. Start from user behavior, not entity diagrams

Consider an online store with customers, carts, products, inventory, orders, and payments. Key operations:

1. Customer opens **My Cart**, seeing product names, per-item quantities, and subtotal.
2. Customer clicks **Place Order**. The system snapshots line items, unit prices at purchase time, and the order total.
3. Customer opens **Order Details**, needing all line items and historical totals.
4. Customer opens **Order History**, needing the 20 most recent orders over time.
5. Admin changes a product's name or price in the catalog; past orders must keep the original transaction info.
6. The payment system updates status; the inventory system controls stock across many different orders.

An entity diagram like "Customer — Order — Product" alone is insufficient to choose storage boundaries. We need to record **which fields are read together, written together, at what frequency, and with what consistency**.

| Access pattern | Data commonly used together | Operation type | Key characteristics |
|---|---|---|---|
| View one cart | userId, SKUs, quantities | Read whole cart, edit one line | Volatile data, has TTL or expiration rules |
| Finalize an order | customerId, line items, unit prices at purchase, total | Write a new order | Fields must be consistent within the order |
| View order details | orderId, total, line items | Read whole order | Very frequent read path |
| View 20 newest orders | customerId, createdAt, orderTotal, paymentStatus | Filter and sort multiple orders | Needs summary fields only, must paginate |
| Rename product | productId, current title | Update catalog | Change must reflect when reading catalog |
| Decrement inventory | productId, availableStock | Concurrent updates across many orders | Needs write-contention control, must not oversell rules |
| Receive payment | orderId, payment event, status | Write with retries | Must prevent applying the same event twice |

To decide properly, you also need to know:

- **Scale**: does one order have at most a few dozen or hundreds of thousands of line items?
- **Load pattern**: do 90% of requests view order details or read history? Are there peak hours?
- **Freshness**: must catalog price changes be visible immediately, and how much lag can analytics tolerate?
- **Identity**: does a product exist independently of orders, or is it merely an invoice line?
- **Lifecycle**: how do cancellations, refunds, record retention, and data deletion work?
- **Access control**: does each customer read only their own orders, or do admins query across the entire store?

These are inputs for choosing documents, items, keys, or partitions—not an afterthought after schema design.

## 3. First rule: group data commonly read as a single result

Suppose when opening order details, the API always needs:

~~~text
orderId
createdAt
currency
orderTotal
paymentStatus
items[]:
  sku
  titleAtPurchase
  quantity
  unitPriceAtPurchase
~~~

If each line item is stored as a separate document, an order-detail request must read the header and then fetch multiple items. This approach can fit when items grow very large, but increases queries/assembly work compared to when an order has only a few lines.

Assuming **each order has a reasonably bounded number of lines** and all lines are usually read together, a single MongoDB document is a natural choice:

~~~javascript
{
  _id: "order-2026-101",
  customerId: "customer-17",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  currency: "VND",
  paymentStatus: "PENDING",
  orderTotal: 260000,
  items: [
    {
      sku: "BOOK-01",
      titleAtPurchase: "Sổ tay",
      quantity: 2,
      unitPriceAtPurchase: 80000
    },
    {
      sku: "PEN-02",
      titleAtPurchase: "Bút ký",
      quantity: 1,
      unitPriceAtPurchase: 100000
    }
  ]
}
~~~

Here, **orderTotal = 2 × 80,000 + 1 × 100,000 = 260,000 VND**. The line items belong to the same invoice, while current catalog prices and names are **not** used to recalculate past orders.

Key observation: a single document holds both the **order entity** and embeds the **child values belonging to the same transaction**. When opening details, the application already has every field without fetching multiple product documents to reconstruct the invoice.

Contrast this with splitting them:

~~~text
orders:
  order-2026-101 { customerId, orderTotal, ... }

order_items:
  item-1 { orderId: order-2026-101, sku: BOOK-01, ... }
  item-2 { orderId: order-2026-101, sku: PEN-02, ... }

Read details:
  1) fetch order
  2) fetch items by orderId
  3) join/merge data
~~~

**Fewer reads is an advantage, but not proof that a model is always better.** You must also weigh document size, item update frequency, pagination, security, and write contention.

## 4. Second rule: group fields that must preserve invariants in one write

An order typically has a business invariant:

\[
\text{orderTotal}
=\sum_{i=1}^{n}(\text{quantity}_i\times\text{unitPriceAtPurchase}_i)
\]

If the application writes a header totaling 260,000 VND while only successfully saving one line item worth 160,000 VND, the order details contradict the finalized amount.

In MongoDB, **a write operation on a single document is atomic at document scope**. When the application creates an order with all `items` and `orderTotal` in a single insert, the system never exposes a partial state of that operation where "header is written but only part of items is present".

Single-document insert example:

~~~javascript
db.orders.insertOne({
  _id: "order-2026-101",
  customerId: "customer-17",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  currency: "VND",
  paymentStatus: "PENDING",
  orderTotal: 260000,
  items: [
    {
      sku: "BOOK-01",
      titleAtPurchase: "Sổ tay",
      quantity: 2,
      unitPriceAtPurchase: 80000
    },
    {
      sku: "PEN-02",
      titleAtPurchase: "Bút ký",
      quantity: 1,
      unitPriceAtPurchase: 100000
    }
  ]
});
~~~

This is an illustrative example on a test database, assuming the application already authenticated the customer, verified prices, and constructed a valid order. Embedding **does not automatically verify total arithmetic**, negative quantities, or price validity. Those invariants must be enforced by the application and data validation mechanisms.

When transitioning payment status, we can also use a **conditional update** on the same document:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-2026-101",
    paymentStatus: "PENDING"
  },
  {
    $set: {
      paymentStatus: "PAID",
      paidAt: ISODate("2026-11-14T09:02:00Z")
    }
  }
);
~~~

The **paymentStatus: "PENDING"** condition ensures the transition only applies while the order is in the expected state. The application must check **matchedCount/modifiedCount**, validate the payment event, and handle webhook retries/idempotency. Keeping fields in one document facilitates certain updates, but **does not make every step of an external payment workflow atomic**.

### When should concurrent writes still be separated?

Inventory for product **BOOK-01** is affected by many orders, not owned exclusively by **order-2026-101**. Embedding stock counts into every order would create error-prone copies. Therefore:

~~~text
Order aggregate:
  header + item snapshots + order status

Inventory aggregate:
  productId + availableStock + reservation state

Payment provider:
  transaction status and confirmation info from external system
~~~

The ordering process may need to coordinate multiple aggregates. The system should use transactions where conditions and the database support them, or design reservations, workflows, events, retries, and compensation according to consistency requirements. **"Usually written in the same use case" does not mean "all data must live in one giant document".**

## 5. Shared data differs from transaction-owned data

A catalog product is viewed by many customers and referenced by many orders. Two kinds of information must be distinguished:

| Data | Identity and lifecycle | Reasonable storage place in the example |
|---|---|---|
| Current product name/selling price | Belongs to `productId`, managed by catalog, mutable | Independent **products** document |
| Name/price at purchase time | Belongs to a finalized transaction's line item, must keep history | Embedded in **orders.items** |
| Available stock count | Shared across many orders, changes frequently | Dedicated inventory model |
| Quantity of an SKU in cart | Belongs to one person's cart, changes while shopping | Can live in a cart document/Hash |
| Order ID, payment status | Belongs to a specific order | Same order document |

Suppose tomorrow product **BOOK-01** changes its name to "Sổ tay A5" and its price to 90,000 VND. Old orders must still display **80,000 VND** from purchase time. Therefore, **titleAtPurchase** and **unitPriceAtPurchase** are not caches synchronized with the catalog; they are **historical snapshots**.

A product name used in a cart list before checkout is different: if business rules require showing the current name and price, it can reference the catalog and fetch fresh data. If prices are cached for fast reads, freshness, invalidation, and re-verification timing before charging must be clearly defined.

**Embedding shared information** is only appropriate when you know it is an immutable snapshot or derived data with a clear synchronization contract.

## 6. A good boundary for one read path may not be good for another

Order details and order history are two different access patterns:

**Order details** uses **orderId** and needs all items. An order document embedding items is a convenient choice.

**Order history** uses **customerId**, needs the newest orders, yet displays only a few fields. If the backend fetches all items of 20 orders, transferred and decoded payload size may be larger than needed.

With MongoDB, you can keep the same order model and use **projection** when reading lists:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  createdAt: -1,
  _id: -1
});

db.orders.find(
  { customerId: "customer-17" },
  {
    _id: 1,
    createdAt: 1,
    paymentStatus: 1,
    orderTotal: 1,
    currency: 1
  }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

The index is designed from the customer filter condition and history ordering. Projection retrieves only the fields needed for display. Do not infer that the query is **covered by index**: the index in the example does not include all projected fields, so MongoDB may still need to fetch the underlying documents.

Detail read path:

~~~javascript
db.orders.findOne({
  _id: "order-2026-101",
  customerId: "customer-17"
});
~~~

The **customerId** condition enforces owner scope; a real API must take this identifier from the authenticated context rather than trusting a customer ID supplied by the request. **A unique `_id` does not automatically enforce access control**.

The difference between these two queries shows that **the storage unit** and **the returned data shape** do not have to match identically. A document with many fields can still be selectively projected; however, for very large documents, I/O cost and engine fetch behavior should be measured in practice.

## 7. When not to embed: an unbounded growing subset

A common proposal is embedding **all orders inside the customer document**:

~~~javascript
// Option risking unbounded growth
{
  _id: "customer-17",
  name: "An",
  orders: [
    { orderId: "order-001", ... },
    { orderId: "order-002", ... },
    // more and more orders over time...
  ]
}
~~~

The idea comes from the fact that a customer often views their own orders. However:

- Order history can grow without bound over years of activity.
- Every new order requires modifying the single customer document.
- Other queries and updates for the same customer may contend on the large document.
- Paginating the 20 newest orders requires operating on an ever-larger array.
- Deleting/refunding/updating a single order becomes coupled to the document holding the entire history.
- MongoDB has a BSON document size limit of **16 MiB**, though many performance issues arise long before hitting that limit.

In this example, a more natural choice is **one document per order**, with **customerId** and an index serving history. We group together what belongs to **one order**, then use an index to fetch multiple orders of **one customer**.

The same applies to:

- Embedding every comment on a popular post into the post document.
- Embedding every account transaction into an account document.
- Embedding every message of a chat room into the room document.
- Embedding every IoT measurement of a device into the device document.

These sets can become huge, arrive continuously, and require time-based pagination. In such cases, the storage unit is usually **an individual event/message/comment record**, or a **size-bounded bucket**, rather than an unboundedly growing array.

## 8. When should child data be split into a separate collection?

An order does not always have a small number of line items. Suppose a B2B marketplace allows **a single order to have hundreds of thousands of lines** and the detail UI displays only 50 lines per page.

In that case, the requirements have changed:

~~~text
Read order header:
  orderId, status, total, itemCount

Read items page:
  orderId, cursor, limit=50

Edit/reconcile individual line:
  orderId, lineId
~~~

Split option:

~~~javascript
// orders
{
  _id: "bulk-1001",
  customerId: "business-7",
  orderTotal: 950000000,
  itemCount: 120000,
  status: "CONFIRMED"
}

// order_items
{
  _id: "bulk-1001#line-000001",
  orderId: "bulk-1001",
  lineNo: 1,
  sku: "PART-01",
  quantity: 100,
  unitPriceAtPurchase: 2500
}
~~~

Index for pagination:

~~~javascript
db.order_items.createIndex({
  orderId: 1,
  lineNo: 1
});

db.order_items.find({
  orderId: "bulk-1001",
  lineNo: { $gt: 500 }
})
.sort({ lineNo: 1 })
.limit(50);
~~~

Benefits: fast header reads without carrying 120,000 lines; clean pagination; updating or checking a single line touches a small data scope.

Trade-off: order header and items are **multiple documents**. If business rules require never exposing a confirmed order missing a line item, you need an appropriate **order creation and finalization workflow**, potentially using staging, **BUILDING → CONFIRMED** states, checksums/control totals, transactions where supported, or idempotent batch completion workflows. A single insert no longer protects the entire dataset.

**Choosing a storage unit is finding a balance between reading together and bounding growth—not cramming as much data as possible into one document.**

## 9. Scale, heat, and write contention change design conclusions

Two datasets can share a "read together" pattern yet have completely different load profiles:

| Characteristic | Group of one order with 5 lines | Group of one chat room with 2 million messages |
|---|---|---|
| Growth | Usually stops once order is finalized | Keeps growing every second |
| Read pattern | Details usually read all items | Reads newest pages or time ranges |
| Write pattern | Create order, a few status changes | Many users continuously sending messages |
| Write contention | Usually bounded per order | One room document easily becomes a hotspot |
| Pagination | May not be needed for small items | Essential |
| Viable boundary | One order document | One message document or bounded bucket |

A chat room works much better with:

~~~javascript
// conversations
{
  _id: "room-42",
  title: "Study Group",
  memberCount: 120
}

// messages
{
  _id: "msg-9001",
  conversationId: "room-42",
  sentAt: ISODate("2026-11-14T09:05:00Z"),
  senderId: "user-8",
  text: "Hello everyone"
}
~~~

Querying one page of messages:

~~~javascript
db.messages.createIndex({
  conversationId: 1,
  sentAt: -1,
  _id: -1
});

db.messages.find({
  conversationId: "room-42"
})
.sort({ sentAt: -1, _id: -1 })
.limit(50);
~~~

An index fetches a room's messages in time order without modifying the room document on every message. Still, the application must verify that the viewer belongs to the room and is authorized to read messages. For extreme workloads, you also need to examine partitioning, long-term archival, sharding, deletion policies, and derived data such as **lastMessagePreview**.

## 10. Key–value case: choosing a key and structure for data read/written together

With Redis, a shopping cart is typically addressed by **userId**. If the business frequently updates **per-SKU quantities**, a Hash can be convenient:

~~~redis
HSET cart:customer-17 BOOK-01 2 PEN-02 1
HGETALL cart:customer-17
HINCRBY cart:customer-17 BOOK-01 1
HGET cart:customer-17 BOOK-01
EXPIRE cart:customer-17 3600
~~~

In this example:

- **cart:customer-17** is one key locating the entire cart.
- Each **field** is an SKU, and its value is a quantity usable with **HINCRBY**.
- **HGETALL** reads all lines of a short cart.
- **HINCRBY** increments one field without the application reading and rewriting the whole Hash.
- **EXPIRE** sets a TTL on the cart key, suitable if policy expires abandoned carts.

If you replace the Hash with a JSON String:

~~~redis
SET cart:customer-17:json "{\"BOOK-01\":2,\"PEN-02\":1}"
GET cart:customer-17:json
~~~

The application typically needs **GET → deserialize → modify → serialize → SET** when changing a single SKU. With two concurrent requests, lost-update prevention such as WATCH/MULTI, scripting, or another design is needed. Redis Hash has advantages for field updates, yet does not automatically enforce non-negative quantities, current prices, stock availability, or cross-key consistency.

This is precisely reasoning from operations:

> "Users usually view the whole cart; each action increments/decrements one SKU" → "place cart fields under one key, choose a structure supporting field-level updates."

However, if a cart holds millions of SKUs or many clients mutate it simultaneously, a single key can become a hotspot or oversized. In that case, change the boundary or product constraints. A key is a **convenient unit of access**, not a promise that all of a person's data must always be stuffed into one key.

## 11. Wide-column case: choosing partitions for data read in ranges

With Cassandra, the question is not just "which fields are read together?" but also **"which partition key does the request know, and which rows inside that partition are needed?"**

Suppose an IoT platform wants the 100 newest events for a device in one day. Each event has **tenantId, deviceId, eventTime, eventId, severity, payload**.

We can partition by **tenant + device + day** and cluster by time descending:

~~~sql
-- CQL illustration on an appropriately configured test keyspace.
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    severity text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

Querying one day:

~~~sql
SELECT event_time, event_id, severity, payload
FROM events_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'sensor-01'
  AND bucket_day = '2026-11-14'
LIMIT 100;
~~~

Here:

1. **Composite partition key** is **(tenant_id, device_id, bucket_day)**.
2. **Clustering columns** are **event_time, event_id**.
3. The query supplies the full partition key, pinpointing one logical partition.
4. Events inside the partition are ordered suitably to fetch the newest points.

To read 30 days, the application must query multiple **bucket_day**s. If you want "all CRITICAL alerts across all sensors in 30 days", the per-device table is no longer the natural read path. You may need a table keyed by **tenant + severity + time bucket**, a benchmarked suitable index, or an analytics store.

### Choosing a large or small bucket?

Suppose a sensor writes **10 events/second**:

\[
10 \times 86\,400 = 864\,000\ \text{events/day}
\]

A daily partition can hold nearly **864,000 rows** for that sensor before accounting for missing/duplicate data. Using hourly buckets yields an average of:

\[
10 \times 3\,600 = 36\,000\ \text{events/hour}
\]

Smaller buckets reduce rows per partition, but reading multiple days touches more partitions. Larger buckets reduce fan-out over long ranges, yet can create wide partitions, compaction pressure, or hot partitions.

In Cassandra, a **partition** is not equivalent to a **document**, and grouping rows in the same partition does not automatically guarantee multi-row atomicity like a MongoDB document. You must understand the product's specific write and consistency semantics; this lesson uses partitions purely to illustrate **access boundaries and load distribution**.

## 12. One dataset may need multiple shapes for multiple queries

Consider two requirements:

**Read path A**: "Get the 100 newest events for a device."

**Read path B**: "Get the 50 newest critical alerts for a tenant, regardless of device."

If you only build a table keyed by **deviceId**, read path B must scan across many devices. If you only build a table keyed by **severity**, read path A must filter through lots of irrelevant data.

A NoSQL architecture can maintain **two read models**:

~~~text
Validated and normalized events
                  |
                  v
         Primary write source
                  |
         +--------+---------+
         |                  |
         v                  v
events_by_device_day    alerts_by_tenant_day
  by device/time         by tenant/severity/time
         |                  |
         v                  v
  Device history          Alert dashboard
~~~

Each read path gets a fitting storage unit and access key. The trade-offs are:

- Extra storage for copies and indexes.
- Additional write or derived-data update work.
- Potential lag between primary source and read models.
- Need for retries, duplicate-write protection, and reconciliation when pipelines fail.
- Need to manage deletion across both source and replicas.

This is **intentional query-driven denormalization**. Do not replicate every piece of data everywhere; only add a storage path when there is a clear access pattern, measurable benefit, and acceptable synchronization rules.

## 13. Three common options: embed, reference, read-model copy

When a UI needs information from multiple entities, there are usually three options:

| Organization style | Mechanism | When typically appropriate | Primary cost |
|---|---|---|---|
| **Embedding** | Child data lives inside the same document/item/key | Shared lifecycle, bounded size, commonly read/written together | Large document/key, concentrated update contention |
| **Referencing** | Store ID, fetch separate entity when needed | Shared entity, independent updates, potentially large cardinality | Extra queries or joins |
| **Read model / denormalize** | Store pre-shaped data for a read path | Very frequent read path, expensive join queries | Sync, freshness, reconciliation, and deleting copies |

You do not have to pick only one:

~~~javascript
// An illustrative order combining all three ideas:
{
  _id: "order-2026-101",
  customerId: "customer-17",       // reference to customer
  items: [
    {
      productId: "BOOK-01",        // reference to current product
      titleAtPurchase: "Sổ tay",   // order-owned snapshot
      unitPriceAtPurchase: 80000,
      quantity: 2
    }
  ],
  orderTotal: 160000,
  customerDisplayNameSnapshot: "An" // store only with clear business reason
}
~~~

This example is an **independent illustrative document**, not the `order-2026-101` inserted earlier; if reusing the same ID in a real database, pick one consistent data variant. **customerDisplayNameSnapshot** is only appropriate if the application needs the name at transaction time; if the goal is showing the latest profile name, access the authoritative source or sync the copy.

### Should you use `$lookup` every time?

MongoDB supports **$lookup** and applications can do two-phase queries for referenced IDs. However, if a page returns 20 orders and each order triggers a separate product query, it can lead to **N+1 queries**.

Alternatives include:

- Fetching only embedded info sufficient for the page's purpose.
- Collecting the page's **productId**s and querying once with **$in**.
- Using aggregation **$lookup** after filtering/limiting the set to join, if semantics permit.
- Building a compact read model if join cost is too high and sync rules are acceptable.

To choose, measure database commands, bytes transferred, latency, index sizes, and required data freshness. **A join is not inherently bad; a copy is not inherently good.**

## 14. When reading together and writing together give conflicting decisions

Suppose the order detail page always displays **the buyer's latest name** alongside the order. Yet the buyer's name changes in the customer profile and may appear on thousands of orders.

If you embed the changing name into every order:

~~~text
Reads:
  fast because the name is already there

Writes:
  renaming a customer requires updating thousands of orders
  risks showing different names across orders during slow sync
~~~

If you reference **customerId**:

~~~text
Reads:
  must fetch current profile (directly or via cache)

Writes:
  renaming a customer only updates the authoritative source
~~~

Thus, priority must follow **data semantics**:

- Customer's *current* name → normally owned by the customer profile.
- Name *on the invoice at purchase time* → can be an order-owned snapshot.
- Name cached to reduce lookups → needs TTL/invalidation/versioning and freshness policy.

This conflict cannot be resolved merely by saying "if read together, embed". You must ask **who owns the data, who modifies it, when stale copies are permissible, and which copies carry business meaning**.

## 15. Data boundaries and transaction boundaries are related, yet distinct

One business operation may touch multiple storage units:

~~~text
Customer clicks Place Order
     |
     +--> create order with item snapshots
     +--> reserve/decrement stock of multiple products
     +--> process payment via external system
     +--> emit event to update dashboard
~~~

Do not cram all inventory, payment provider info, and dashboard metrics into the order document just to "write at once".

Within each scope:

| Scope | Example invariant | Handling approach |
|---|---|---|
| **One order document** | Line items and finalized total match | Write full document; conditional status updates |
| **One inventory record** | Do not decrement stock beyond allowed rules | Conditional update/transaction suited to the database |
| **Multiple documents in same database** | Move multiple records under one consistent decision | Transactions if supported, weighing limits and cost |
| **Multiple services / payment gateways** | Never charge twice, handle retries safely | Idempotency, workflow state, events, and reconciliation |
| **Asynchronous read model** | Data eventually reflects primary source | Duplicate protection, replay/backfill, lag monitoring |

Small storage units isolate contention yet can increase coordination steps. Large units reduce read/write round-trips for an aggregate yet can cause overly broad updates.

### Avoid misunderstandings about "atomic"

MongoDB guarantees **single-document** updates are atomic, yet does not verify total arithmetic if the application writes wrong numbers. Redis provides **atomic commands** with specific scopes/semantics; issuing multiple commands sequentially does not automatically form a single transaction. Cassandra offers a partition model and batches with specific guarantees; you cannot assume multiple rows in a partition always have semantics equivalent to one MongoDB document.

Therefore, before choosing boundaries, list the **invariants that must hold** and determine **for which operations** atomicity is required, rather than relying on a label like "NoSQL supports transactions".

## 16. Estimate sizes and access counts before locking in

An estimation table turns gut-feel debates into verifiable decisions:

| Factor | How to ask or measure | Impact on storage boundary |
|---|---|---|
| **Child element count** | How many items does an order have at p95/p99? | Large arrays may need a separate collection |
| **Size** | Average total bytes, p99, monthly growth rate | Avoid hitting document/value limits or heavy I/O |
| **Co-read frequency** | How many requests need all fields at once? | If high, embedding can cut queries |
| **Independent write frequency** | Which fields change without the rest? | Split or use structures supporting small updates |
| **Write contention** | How many clients mutate the same document/key? | Hot documents/keys require boundary adjustment |
| **Reverse-direction reads** | Do we need to find all orders containing an SKU? | May need another index/read model |
| **Shared data freshness** | How much lag is allowed for copies? | Decides reference vs. denormalize |
| **Data age** | Do parts have different retention periods? | Data with separate lifecycles may need splitting |
| **Sensitivity & authorization** | Which fields may only special roles read? | Separating data scopes sometimes reduces leakage risk |
| **Operational cost** | Indexes, replication, compaction, backups, payload | Oversized units or excessive copies raise cost |

Example: an average cart has 8 SKUs, p99 is 45 SKUs, sees thousands of single-SKU edits per day, and is usually read as a whole cart. A cart document or Redis Hash may fit well.

However, if a "corporate cart" has a p99 of hundreds of thousands of SKUs, and users only view pages of 50 SKUs, the storage unit must be re-evaluated. A system should not blindly reuse a retail cart schema for B2B volumes without measuring load.

## 17. Trade-offs around hot data, cold data, and deletion rights

Two groups of information frequently read together may have **different lifetimes**. For example:

- Unchecked-out carts may expire after a period of inactivity.
- Paid orders may need retention under accounting rules for much longer.
- Auth sessions must be revoked individually upon logout.
- Telemetry history may move to archive after its hot-query window closes.

If sessions, carts, and order history are stuffed into one customer document because "they all belong to the customer", enforcing independent retention and deletion becomes difficult. These datasets should be evaluated by **purpose and lifecycle**.

In MongoDB, TTL indexes can be used for appropriate document types; they do not automatically purge every replica, backup, or derived dataset. Redis has key-level TTL per Redis mechanics. Cassandra has TTL with tombstone and compaction semantics. **Do not pick the same storage unit solely because records share a `userId` if their lifetimes and deletion rules differ.**

When user-deletion requests exist, identify access paths to all records containing `userId`, read models, caches, and archives. A layout optimized for global reads may be inconvenient for finding and deleting one subject's data; this requirement must appear in access patterns from the start.

## 18. Design changes when a new query appears

Suppose initially the product only needs:

> Customer views their 20 newest orders.

An index **(customerId, createdAt DESC, _id DESC)** on `orders` serves this well. Later, operations adds:

> Find all orders in the last 90 days containing SKU **BOOK-01**, filtered by payment status and sorted by time.

This is a **product-centric query across many orders**. Even with items embedded inside order documents, MongoDB can query on **items.sku** and evaluate an appropriate multikey index:

~~~javascript
db.orders.find({
  "items.sku": "BOOK-01",
  paymentStatus: "PAID",
  createdAt: {
    $gte: ISODate("2026-08-16T00:00:00Z"),
    $lt: ISODate("2026-11-15T00:00:00Z")
  }
})
.sort({ createdAt: -1, _id: -1 })
.limit(50);
~~~

Which index is effective for the combination **array + status + time range + sort** depends on the **query plan** and MongoDB's multikey index rules. Do not assume adding **items.sku** to an index automatically makes every filter and sort step index-optimal.

If this is just a report run a few times per week, an analytics job may suffice. If it is a critical API called thousands of times per second, evaluate a **read model / `order_items_by_sku`** or a separate storage path to lower scan and join costs.

When a new requirement appears, do not rush to split all orders into separate documents. Compare the impact on existing read/write paths, measure indexes, access frequency, and the cost of maintaining a new copy.

## 19. Practical workflow for choosing a storage unit

A workflow applicable across multiple NoSQL types:

**Step 1 — Write business questions as access patterns.** Do not merely list entities. For each operation, specify input, filter, sort, limit, fields returned, consistency level, and frequency.

**Step 2 — Group fields always read together.** If the same small set is routinely read in full, consider placing them together, embedding, or sharing one key.

**Step 3 — Group changes that must be atomic.** Lock down invariants like totals, quantities, or statuses. Check what the database guarantees at document/item/key/transaction scope.

**Step 4 — Separate data with independent identity or broad sharing.** Products, customers, inventory, or permissions usually have their own authoritative sources and lifecycles.

**Step 5 — Estimate growth limits and load.** p95/p99 element counts, bytes, write rate, hot keys, pagination, and partition fan-out. Avoid unbounded arrays/partitions.

**Step 6 — Pick a defensible initial model.** Embedded document, reference, linked collection, structured key, or access-pattern partition. Record why it was chosen and what conditions require revisiting it.

**Step 7 — Design real indexes and queries.** Which key queries it? Does it need ordering, range reads, joins, projections, or read models?

**Step 8 — Handle update and delete paths.** Concurrent writes, retries, idempotency, migrations, retention, authorization, and derived data.

**Step 9 — Observe results.** Measure query counts, bytes transferred, documents/partitions touched, p95/p99 latency, conflict rates, and sync lag.

~~~mermaid
flowchart TD
    A["Business Requirements"] --> B["Read and Write Access Patterns"]
    B --> C["Group Fields Read Together"]
    B --> D["Group Invariants Written Consistently"]
    C --> E["Candidate: document/item/key/partition"]
    D --> E
    E --> F{"Growth, load, lifecycle suitable?"}
    F -->|Yes| G["Design keys, indexes, queries"]
    F -->|No| H["Split high-growth parts or independent data"]
    H --> G
    G --> I["Measure results and cost"]
    I -->|Unsatisfied| B
    I -->|Satisfied| J["Monitor as workload evolves"]
~~~

This workflow does not necessarily produce an unchanging schema. Query-driven design is the process of reconciling the model with existing workloads and new requirements, then making controlled changes when evidence shows the old model no longer fits.

## 20. Verifying with a concrete scenario

For **order-2026-101** from the beginning, we expect:

| Scenario | Expected outcome | What is verified |
|---|---|---|
| Read details of order-2026-101 | Two line items, total 260,000 VND, status PENDING before payment | Order and item snapshots read from one document |
| Update catalog BOOK-01 to 90,000 VND | Old order still displays 80,000 VND for BOOK-01 | Historical price independent from current catalog |
| Valid webhook transitions PENDING → PAID | Transitions only from allowed state; retries handled | Single-document update and idempotency logic |
| Fetch 20 newest orders of customer-17 | Ordered createdAt DESC, _id DESC; omits full items | List read via index/projection |
| B2B order with 120,000 lines | Header read separately, items paginated | Storage-unit boundary adapted to cardinality |
| Query all orders containing BOOK-01 | Uses appropriate filter/index/read model; measure plan | New read path may require different structure |

A single query returning right results on a few sample documents **does not prove** the schema meets production load. Measure with realistic data and concurrency.

For MongoDB, a technical inspection:

~~~javascript
db.orders.find(
  { customerId: "customer-17" },
  { _id: 1, createdAt: 1, paymentStatus: 1, orderTotal: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
~~~

Inspect **winningPlan**, **nReturned**, **totalKeysExamined**, **totalDocsExamined**, and whether a separate sort stage appears. With Redis, measure latency and command count for cart reads/writes; with Cassandra, measure partitions/buckets, rows/tombstones traversed, and latency. Tools differ, but the common question is:

> **To return one correct business result, how much data must the system touch and how many steps must it coordinate?**

## 21. Common misconceptions

| Misconception | Real problem | Accurate view |
|---|---|---|
| "If it belongs to the same user, embed into one customer document" | Orders/sessions/logs grow unboundedly and have different lifecycles | Group by operation unit and aggregate, not solely by owner |
| "Read together means must embed" | Shared data may change in thousands of places | Check authoritative source, lifecycle, and sync cost |
| "Written in one use case means same document" | Inventory, order, and payment are independent domains | Identify invariants and proper transaction boundaries |
| "Larger documents mean fewer queries and always faster" | Update/contention, pagination, I/O, size limits | Measure actual sizes and access patterns |
| "Referencing always slows things down" | Avoids data duplication and mass updates | Use indexes, batch reads, lookups, or caches properly |
| "One schema serves every query" | Reading along another axis becomes a huge scan | Create read models/indexes for key access patterns |
| "Same partition is atomic like a document" | Atomicity semantics differ across systems | Verify database-specific guarantees |
| "Snapshots must sync when source data changes" | Overwrites historical snapshots and breaks meaning | Distinguish snapshots from derived caches |
| "Small LIMIT means low I/O" | May scan/filter many records before yielding results | Measure keys/docs/partitions/rows actually read |
| "Schema is decided once" | Access patterns, scale, and business rules evolve | Observe and adjust the model deliberately |

## 22. Applied exercises

### Exercise 1 — Order details and order history

A system has 500,000 customers; each order averages 6 lines, p99 is 45 lines. The detail screen almost always displays all items, while order history only needs total, timestamp, and status. Propose:

- Document boundaries for orders and line items.
- Query/index for a customer's 20 newest orders.
- Reason not to embed all orders in the customer document.
- Growth scenario that would force you to split items out.

### Exercise 2 — Read together but updated independently

A product page displays **title, category, price, inventory**. Title changes a few times a month; inventory changes thousands of times per minute. Analyze whether to store all fields in one document, split inventory out, or use a read model. State invariant boundaries and concurrent write impact.

### Exercise 3 — Shopping cart across multiple devices

Users can edit their cart from two devices simultaneously, usually incrementing/decrementing one SKU, with at most 100 SKUs per cart. Compare Redis String JSON, Redis Hash, and MongoDB cart document on field operations, lost-update prevention, TTL, and reading the full cart.

### Exercise 4 — Group chat messages

A chat group can accumulate 10 million messages. The UI displays only the 50 newest messages, with pagination into the past. Propose documents, keys/indexes, and explain why a **messages[]** array inside the group document no longer fits.

### Exercise 5 — Wide-column data

A device emits 10 events/second. Compare partitioning by **device + day** vs. **device + hour** in terms of rows per partition and number of partitions queried to retrieve 7 days of data. If viewing all alerts for a tenant is needed, propose an additional access table.

### Exercise 6 — Shared data and history

A product's price increases by 15% today. Customers must see the new price in the catalog, while last month's invoice must retain the purchased price. Identify which fields are shared data, which are snapshots, and what goes wrong if orders always join current prices.

### Exercise 7 — Cross-aggregate transactions

The ordering workflow creates an order, reserves stock, and captures payment. Identify invariants to preserve, steps outside one document, where idempotency/compensation is needed, and how to detect an incomplete operation after a timeout.

### Exercise 8 — Evidence-based model selection

A team proposes embedding 100,000 child objects per document because "the detail page needs all of them." Ask questions about p95/p99 size, full-set read frequency, independent updates, pagination, contention, engine limits, and retention before accepting the decision. Specify a test query and metrics to guide the decision.

When answering the exercises, follow the chain **read/write requirements → data belonging together → invariants and ownership → growth limits → document/item/key/partition → queries/indexes → observed results**. This reasoning lets you choose NoSQL storage units from real system behavior while recognizing when to split or add read paths as load and requirements evolve.
