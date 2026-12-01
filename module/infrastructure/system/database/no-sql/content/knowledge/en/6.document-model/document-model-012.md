# MongoDB Example with Concrete Deployment Limits of the Document Model

## 1. Context and Scope

**Document databases** store data as **documents** consisting of field-name–value pairs. Values can be strings, numbers, dates/times, nested objects, or arrays. MongoDB is a flagship document database: documents look similar to JSON but are stored internally as **BSON**, and documents of the same kind are typically grouped into a **collection**.

We will build a bounded example for a bookstore system. The `orders` collection stores orders and supports:

1. Creating an order with recipient, shipping address, and multiple line items.
2. Fetching full details of a single order by ID.
3. Listing a customer's orders by status, timestamp, and newest-first order.
4. Finding orders containing a specific product with a minimum quantity.
5. Conditionally updating order status.
6. Aggregating revenue from paid orders.

This example uses **MongoDB and the `mongosh` CLI** to demonstrate the document model directly. It is a local learning setup, **not a production payment or inventory system**. We will explicitly call out limits related to document size, indexes, atomicity, schemas, replication, sharding, and deployment security.

## 2. Preparing a Local MongoDB Environment

If you have Docker installed and can pull images, start a MongoDB instance bound only to your local loopback interface:

```powershell
docker run -d --rm --name mongo-doc-demo -p 127.0.0.1:27017:27017 mongo:7.0
docker exec -it mongo-doc-demo mongosh
```

Inside the `mongosh` shell:

```javascript
use doc_model_demo
```

The collection creation and insert commands below are meant to run **once against an empty test database**. When you want to stop the demo:

```powershell
docker stop mongo-doc-demo
```

**Boundaries of this setup:** MongoDB is running standalone without authentication, TLS, a replica set, multi-document transactions, or a persistent volume. Because the container uses `--rm`, stopping it deletes container storage; this setup is not for storing important data. Never expose this unsecured MongoDB port to a network or use it in production.

## 3. Designing an Order Document

Applications routinely view shipping details and line items **together with** the order. We can place those fields together inside a single document:

```javascript
{
  _id: "ORD-1001",
  customerId: "CUS-007",
  status: "PAID",
  createdAt: ISODate("2026-11-10T08:30:00Z"),
  paidAt: ISODate("2026-11-10T08:35:00Z"),
  shipping: {
    recipient: "Mai",
    city: "Ha Noi",
    district: "Cau Giay",
    addressLine: "Sample Street 1"
  },
  items: [
    { sku: "BK-101", name: "Book A", quantity: 2, unitPriceVnd: 150000 },
    { sku: "BK-202", name: "Book B", quantity: 1, unitPriceVnd: 220000 }
  ],
  totalVnd: 520000
}
```

Rationale behind these design choices:

- `_id` uniquely identifies an order within the `orders` collection. MongoDB automatically builds a unique index on `_id` for standard collections.
- `customerId` references a customer stored separately. One customer can place many orders; never embed all orders inside the customer document.
- `shipping` is an **embedded document**: a nested object describing the delivery destination.
- `items` is an **array of embedded documents**: one order has multiple line items.
- `name` and `unitPriceVnd` are **point-in-time snapshots taken at checkout**. If the catalog product's current price or title changes later, historical transaction records stay accurate.
- `totalVnd` is calculated by business logic from the line items plus applicable fees/discounts; never blindly trust totals submitted by the client.

Storage relationship diagram:

```text
customers collection                 orders collection

  Customer CUS-007 <---customerId--- Order ORD-1001
                                         |
                                         +-- shipping (object)
                                         |      recipient, city, ...
                                         |
                                         +-- items (array)
                                         |      +-- BK-101, qty=2, price=150000
                                         |      +-- BK-202, qty=1, price=220000
                                         |
                                         +-- totalVnd=520000
```

Compared to splitting every line item into its own document and always joining when viewing details, embedding lets you read a complete order with **a single key lookup**. Conversely, if `items` grows too large or items are frequently processed independently, revisit document boundaries.

## 4. Setting Schema Constraints on the Collection

The flexibility of the document model does not mean data can be arbitrary. For example, an order should require a customer ID, status, creation timestamp, shipping address, at least one item, and a total amount.

Create the `orders` collection with a `$jsonSchema` validator:

```javascript
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["customerId", "status", "createdAt", "shipping", "items", "totalVnd"],
      properties: {
        customerId: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        createdAt: { bsonType: "date" },
        paidAt: { bsonType: "date" },
        shipping: {
          bsonType: "object",
          required: ["recipient", "city"],
          properties: {
            recipient: { bsonType: "string" },
            city: { bsonType: "string" }
          }
        },
        items: {
          bsonType: "array",
          minItems: 1,
          items: {
            bsonType: "object",
            required: ["sku", "quantity", "unitPriceVnd"],
            properties: {
              sku: { bsonType: "string" },
              quantity: { bsonType: ["int", "long"] },
              unitPriceVnd: { bsonType: ["int", "long"] }
            }
          }
        },
        totalVnd: { bsonType: ["int", "long"] }
      }
    }
  },
  validationAction: "error"
})
```

This rule checks only **types and certain required fields**. It does not verify that `totalVnd` equals the sum of item totals, that quantities are positive, that SKUs exist in the catalog, or that `paidAt` appears only on paid orders. Those invariants must be enforced by the business layer and appropriate write operations.

The example uses `NumberInt` for small quantities and VND values. Whenever values risk exceeding 32-bit bounds, choose an appropriate numeric type such as `NumberLong` or `Decimal128`, define rounding rules, and keep representations consistent across services, database, and reports. Avoid storing money as unnormalized strings.

## 5. Inserting Sample Data

```javascript
db.orders.insertMany([
  {
    _id: "ORD-1001",
    customerId: "CUS-007",
    status: "PAID",
    createdAt: ISODate("2026-11-10T08:30:00Z"),
    paidAt: ISODate("2026-11-10T08:35:00Z"),
    shipping: {
      recipient: "Mai",
      city: "Ha Noi",
      district: "Cau Giay",
      addressLine: "Sample Street 1"
    },
    items: [
      {
        sku: "BK-101",
        name: "Book A",
        quantity: NumberInt(2),
        unitPriceVnd: NumberInt(150000)
      },
      {
        sku: "BK-202",
        name: "Book B",
        quantity: NumberInt(1),
        unitPriceVnd: NumberInt(220000)
      }
    ],
    totalVnd: NumberInt(520000)
  },
  {
    _id: "ORD-1002",
    customerId: "CUS-007",
    status: "PENDING",
    createdAt: ISODate("2026-11-11T10:00:00Z"),
    shipping: {
      recipient: "Mai",
      city: "Da Nang",
      district: "Hai Chau",
      addressLine: "Sample Street 2"
    },
    items: [
      {
        sku: "BK-101",
        name: "Book A",
        quantity: NumberInt(1),
        unitPriceVnd: NumberInt(150000)
      },
      {
        sku: "BK-303",
        name: "Book C",
        quantity: NumberInt(3),
        unitPriceVnd: NumberInt(90000)
      }
    ],
    totalVnd: NumberInt(420000)
  }
])
```

Both orders belong to customer `CUS-007` with different statuses and cities. Corresponding totals:

```text
ORD-1001 = 2 × 150,000 + 1 × 220,000 = 520,000 VND
ORD-1002 = 1 × 150,000 + 3 ×  90,000 = 420,000 VND
```

If you re-run `insertMany` with these same `_id` values, a duplicate key error is expected. There is no need to drop the collection when re-running read queries.

## 6. Querying by Key and Nested Fields

### 6.1. Finding One Document by Key

```javascript
db.orders.findOne({ _id: "ORD-1001" })
```

This is a **point lookup**, returning one order by a known identifier. Querying by `_id` is ideal for detail screens.

### 6.2. Filtering by Multiple Fields

```javascript
db.orders.find({
  customerId: "CUS-007",
  status: "PAID"
})
```

Two conditions in the same filter object imply **AND**: the order must belong to `CUS-007` *and* have status `PAID`. On the initial dataset, only `ORD-1001` matches.

### 6.3. Accessing Sub-Fields with Dot Notation

```javascript
db.orders.find({
  "shipping.city": "Ha Noi"
})
```

`"shipping.city"` is the path to `city` inside `shipping`. There is no need to match the entire `shipping` object, which may also contain `district`, `addressLine`, and other fields.

Querying total amount in a range:

```javascript
db.orders.find({
  totalVnd: { $gte: 400000, $lt: 600000 }
})
```

Common operators include `$eq`, `$ne`, `$gt`, `$gte`, `$lt`, `$lte`, `$in`, and `$or`. Always keep numbers, strings, and dates type-consistent when comparing.

### 6.4. Conditions on Arrays of Objects

```javascript
// Find orders with at least one item carrying SKU BK-101.
db.orders.find({ "items.sku": "BK-101" })
```

Both orders match. However, if you want **a single line item that is both BK-101 and has quantity >= 2**, bind the conditions to **the same element**:

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      sku: "BK-101",
      quantity: { $gte: 2 }
    }
  }
})
```

Only `ORD-1001` matches. Compare that with:

```javascript
db.orders.find({
  "items.sku": "BK-101",
  "items.quantity": { $gte: 2 }
})
```

The second query also matches `ORD-1002`: item `BK-101` has quantity 1 while item `BK-303` has quantity 3. Separate array predicates written via dot notation **do not require matching the same element**. This is a crucial query-semantics boundary to understand.

### 6.5. Projection Avoids Returning Unneeded Data

```javascript
db.orders.find(
  { customerId: "CUS-007" },
  {
    _id: 1,
    createdAt: 1,
    status: 1,
    "shipping.city": 1,
    totalVnd: 1
  }
)
```

Projection shrinks data sent back to the application. However, selecting fewer fields **does not guarantee** the database avoids reading the underlying document; that depends on indexes and the execution plan.

## 7. Sorting, Pagination, and Compound Indexes

A common listing screen needs a customer's 20 newest orders:

```javascript
db.orders
  .find({ customerId: "CUS-007" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

`-1` means descending. The secondary key `_id` creates deterministic ordering when multiple orders share the same `createdAt`. On large datasets, using `skip(100000)` to reach deep pages is expensive because the engine must traverse all skipped matches. One alternative is **cursor/keyset pagination**:

```javascript
const lastTime = ISODate("2026-11-11T10:00:00Z");
const lastId = "ORD-1002";

db.orders
  .find({
    customerId: "CUS-007",
    $or: [
      { createdAt: { $lt: lastTime } },
      { createdAt: lastTime, _id: { $lt: lastId } }
    ]
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

This cursor preserves both components of the sort key. The example assumes `_id` values are strings with a stable comparison order. When data is continuously inserted or edited, cursor pagination still needs an appropriate consistency strategy if the app expects an immutable snapshot.

If the primary query is "customer's PAID orders, newest first," create a **compound index**:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})

db.orders
  .find({ customerId: "CUS-007", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

Equality filter fields typically precede sort keys. Still, this index is tailored for a **specific query shape**, and does not automatically optimize arbitrary date filters or other sorts. If the app frequently queries by `customerId` without filtering `status`, evaluate whether another index is warranted.

Index on an array path:

```javascript
db.orders.createIndex({ "items.sku": 1 })
```

Because `items` is an array, MongoDB builds a **multikey index** to accelerate element lookups. `find` still returns whole order documents, not one row per item. MongoDB enforces limits on compound indexes involving multiple array fields; never assume arbitrary array combinations can be indexed together.

To inspect how a query executes:

```javascript
db.orders
  .find({ customerId: "CUS-007", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .explain("executionStats")
```

Inspect fields such as `nReturned`, `totalDocsExamined`, `totalKeysExamined`, and `IXSCAN`/`COLLSCAN` stages. In a collection with only two documents, a full scan may still be chosen; evaluate against representative data sizes and load before drawing performance conclusions.

**Index trade-offs:** higher storage usage, maintenance cost on inserts/updates/deletes, and no guarantee every grouping/sort is cheap. Create indexes based on observed query patterns rather than indexing blindly because documents have many fields.

## 8. Conditional Updates on a Single Document

For example, allow updating the address only while the order is still pending:

```javascript
db.orders.updateOne(
  { _id: "ORD-1002", status: "PENDING" },
  { $set: { "shipping.addressLine": "Sample Street 3" } }
)
```

**Dot notation** lets you update one nested field without replacing the entire object. The following command means something very different:

```javascript
db.orders.updateOne(
  { _id: "ORD-1002" },
  { $set: { shipping: { city: "Hue" } } }
)
```

This replaces the **entire** `shipping` field; `recipient`, `district`, and `addressLine` are lost because they were omitted from the new object. With the validator from Section 4, this update is rejected for missing `shipping.recipient`. When you only want to change the city, write `$set: { "shipping.city": "Hue" }`.

Status transition example:

```javascript
db.orders.updateOne(
  { _id: "ORD-1002", status: "PENDING" },
  { $set: { status: "PAID", paidAt: new Date() } }
)
```

The filter predicate and update **on a single document** execute atomically. If two concurrent requests both try to transition from `PENDING`, whichever runs first succeeds and the second no longer matches `status: "PENDING"`. The `updateOne` result provides `matchedCount` and `modifiedCount` so the app knows whether the operation actually applied.

**Business boundary:** the command above illustrates only a conditional update. In a real system, mark `PAID` only after verifying payment settlement from a trusted source. MongoDB does not independently know whether a bank confirmed a payment.

## 9. Aggregation: Revenue Reporting

Aggregate revenue from paid orders in November 2026 grouped by customer:

```javascript
db.orders.aggregate([
  {
    $match: {
      status: "PAID",
      createdAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: "$customerId",
      orderCount: { $sum: 1 },
      revenueVnd: { $sum: "$totalVnd" }
    }
  },
  { $sort: { revenueVnd: -1, _id: 1 } }
])
```

The `$match` → `$group` → `$sort` pipeline expresses three operations: filter, group-and-sum, and sort results. The date range uses **[start of month, start of next month)** so it does not rely on month-end milliseconds; the example assumes UTC timestamps.

If you ran the Section 8 update turning `ORD-1002` into `PAID` before running this aggregation, `ORD-1002` is included in revenue. Otherwise, the report counts only `ORD-1001`. Output reflects live data state rather than staying fixed across exercises.

With millions of orders, aggregation can still scan and process many records even when `$match` uses an index. Continuously polled dashboards may need **materialized summaries** by day/customer, batch jobs, or streaming aggregations—trading off lag management and recomputation on cancellations or refunds.

## 10. Embed vs. Reference: Customer and Product Examples

Inside an order, shipping details and line items are typically read together, making embedding sensible. A customer profile, however, has an independent lifecycle:

```javascript
db.customers.insertOne({
  _id: "CUS-007",
  displayName: "Mai",
  loyaltyTier: "SILVER"
})
```

`orders.customerId` references the customer. When you genuinely need to display current customer info alongside an order, you can use `$lookup`:

```javascript
db.orders.aggregate([
  { $match: { _id: "ORD-1001" } },
  {
    $lookup: {
      from: "customers",
      localField: "customerId",
      foreignField: "_id",
      as: "customerInfo"
    }
  },
  {
    $project: {
      _id: 1,
      status: 1,
      totalVnd: 1,
      "customerInfo.displayName": 1
    }
  }
])
```

`$lookup` returns `customerInfo` as an **array**, even when the customer ID matches only one document. Joins also carry cost: watch indexes, document counts, and cluster data locality.

A practical design guide:

| Data | Example Design | Reason |
|---|---|---|
| Shipping address at checkout | Embed in `orders.shipping` | Read with order and must preserve history |
| Line items of a standard order | Embed in `orders.items` | Read/updated with order; bounded size |
| Customer profile | Separate `customers` collection; order stores `customerId` | Changes independently and shared by many orders |
| Live product catalog | Separate `products` collection; order stores name/price snapshot | Current catalog price must not alter past invoices |
| Customer's full order history | Many `orders` documents indexed by `customerId` | Avoids an unbounded array in the customer document |

## 11. Concrete Technical Limits of the MongoDB Model

### 11.1. 16 MiB Limit per BSON Document

MongoDB limits the size of **a single BSON document to 16 MiB**. A customer document holding an ever-growing `orders` array will eventually exceed that limit. Therefore, store each order as an independent document and query by `customerId`. Even `orders.items` should have a business-enforced maximum item count; an order with hundreds of thousands of lines is no longer a compact embedded fit.

### 11.2. Single-Document Atomicity vs. Multi-Document Operations

MongoDB guarantees atomicity for **each single-document write**, even when modifying multiple fields within that document. However, if an application creates an order and decrements stock across two documents:

```text
1. INSERT orders[ORD-1003]         -> succeeds
2. UPDATE products[BK-101].stock   -> fails
```

data can drift out of sync without explicit handling. **Multi-document transactions** are supported by MongoDB on appropriate replica set or sharded cluster topologies; the local standalone instance from Section 2 is not configured for them. Even with transactions, external payment gateway calls do not automatically participate in MongoDB's ACID transaction. Production systems must design conditional inventory checks, idempotency, retries, reservation states, and/or compensating workflows.

### 11.3. Index Growth and Write Costs

A collection with indexes on every field combination wastes memory/disk and increases write overhead. Queries filtering deeply inside arrays or aggregating across large groups still read substantial data. Indexing pays off only when aligned with **access patterns** and real selectivity.

### 11.4. Flexible Schemas and Version Transitions

Suppose the app renames `shipping.city` to `shipping.provinceCity`. Existing documents do not transform automatically:

```javascript
// Old version:
{ shipping: { city: "Ha Noi" } }

// New version:
{ shipping: { provinceCity: "Ha Noi" } }
```

The application may need to read both fields compatibly during transition, run controlled backfills, track `schemaVersion`, or build migration tooling. Synchronize validation rules with new code deployments. **Having no rigid storage-layer table schema does not remove the duty to manage data contracts.**

### 11.5. Limits on Relational Traversal

MongoDB supports `$lookup`, yet queries repeatedly traversing many complex relationship hops become resource-intensive. If an application's primary workload is multi-hop graph traversal, evaluate whether the data model or storage engine fits—never embed unboundedly or assume arbitrary joins are always cheap.

## 12. Deployment Boundaries: Demo vs. Production

| Topic | In This Lesson | In Production Applications |
|---|---|---|
| Topology | Single standalone MongoDB process | Replica set for high availability and transaction support; sharding only when needed |
| Connectivity | Bound only to `127.0.0.1`, no auth/TLS | Authentication, TLS, network policies, least privilege, secrets management |
| Persistence | Ephemeral test container with no persistent volume | Persistent storage, capacity planning, tested backups and restores |
| Load testing | Two sample documents | Representative datasets, load tests, p95/p99 latency, index profiling |
| Atomicity | Single-document writes | Multi-component transactions and idempotency definitions |
| Scaling | Unsharded | Evaluate shard keys, load distribution, hot partitions, cross-shard costs |
| Data protection | Synthetic data | Access controls, PII policies, safe logging, retention windows |
| Data types | VND integers, basic fields | Overflow checks, decimal precision, schema migrations, API compatibility |
| Observability | Ad-hoc `explain` queries | Metrics, slow-query logs, alerts, recovery time objectives, runbooks |

### A Replica Set Does Not Evenly Spread Write Load

A replica set has a primary and secondaries for data replication, high availability, and transaction support. It does not magically turn one heavily written key or hot document into multiple independent records writable in parallel across primaries. Distinguish **replication** from **sharding**.

### Sharding Does Not Automatically Solve Every Bottleneck

When partitioning a collection across shards, **shard key** selection heavily impacts query routing, data distribution, and hotspots. If the app frequently queries orders by customer and timestamp, evaluate partition keys against those query patterns. A poor shard key forces scatter-gather queries across all shards or overloads one shard.

### Read and Write Consistency Depend on Topology

On a cluster, durability and read visibility depend on **write concern**, **read concern**, sessions, and replication lag. Never assume every read immediately observes every newly written value from any replica under any configuration. Trade-offs among availability, latency, and consistency must be driven by business requirements.

### Restricting Sensitive Data

Orders can contain recipient names and addresses. Define who can query which fields, how data is redacted in logs, and when records must be deleted or anonymized. Never embed payment tokens or sensitive card details inside documents merely because flexible schemas let you add fields.

## 13. What to Do When Orders and Inventory Change Together

Consider a new requirement: a user buys two copies of `BK-101`. Besides creating the order, the app must decrement stock in the product document and submit a payment request. Here the boundaries of our simple example become clear:

1. **Order:** one document can store the complete order state and items.
2. **Inventory:** the product/inventory document must enforce non-negative checks before decrementing.
3. **Payment:** external gateway services require idempotency and asynchronous result handling.

You can use a MongoDB transaction when multi-document updates stay within supported boundaries and must commit/roll back together. Or design a state workflow like `PENDING → RESERVED → PAID` with reservation expirations and explicit compensating steps. Calling bank APIs cannot participate in the same database transaction; handle late responses, timeouts, retries, and duplicate webhooks.

**Design takeaway:** embedding data with shared lifecycles reduces the need for multi-document transactions, yet it cannot eliminate all relationships or cross-system consistency requirements.

## 14. Practice Exercises

On the `doc_model_demo` database after inserting the sample data:

1. Find `ORD-1001` returning only `status`, `shipping.city`, and `totalVnd`.
2. Find orders for `CUS-007` shipped to `"Da Nang"`.
3. Find orders having **a single item** matching `sku = "BK-101"` and `quantity >= 2`; compare with filtering `items.sku` and `items.quantity` independently.
4. List orders sorted by `createdAt` descending, one order per page, using `(createdAt, _id)` to fetch the next page.
5. Update `ORD-1002` from `PENDING` to `PAID`. Re-run the exact same command and explain why `matchedCount` is 0 on the second run.
6. Compute total revenue from `PAID` orders before and after completing Exercise 5.
7. Run `explain("executionStats")` before and after creating an appropriate index; explain why a two-order collection is insufficient for real performance conclusions.

Example solution for Exercise 1:

```javascript
db.orders.find(
  { _id: "ORD-1001" },
  { _id: 0, status: 1, "shipping.city": 1, totalVnd: 1 }
)
```

Note: exercises that mutate statuses affect revenue totals in subsequent steps. Practice against a dedicated test database—never run experimental writes against production data.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Embedding every order inside one customer document | Unbounded array growth, risking the 16 MiB limit | Store each order as its own document indexed by customer |
| Referencing only live product prices | Historical order totals change retroactively | Store title and unit-price snapshots inside each order |
| Placing two separate predicates on `items.*` | Can match two different array elements | Use `$elemMatch` when matching the same item |
| Replacing all of `shipping` when editing one field | Drops sub-fields or fails schema validation | Use `$set` on the nested dotted path |
| Indexing every field | Inflates storage and write overhead | Index based on real queries and verify with `explain` |
| Treating two updates on two documents as atomic | Business state drifts if the second step fails | Use transactions or compensating workflows |
| Using a standalone demo setup in production | Risks data loss, unauthorized access, and downtime | Design proper topology, security, backups, and monitoring |
| Treating flexible documents as needing no rules | Mixed types and broken reads across versions | Enforce validation, versioning, and migrations |

## 16. Conclusion

This MongoDB example shows how the document model fits entities whose data **is read together**: an order can embed its shipping address and line items, be retrieved by key, filtered via nested paths, queried element-wise with `$elemMatch`, sorted via indexes, and updated atomically within **one document**.

Key deployment limits include the **16 MiB BSON document cap**, index and aggregation overhead, the atomicity boundary between single-document and multi-document operations, schema management across evolving versions, and the sharp gap between a standalone learning MongoDB instance and a secured, backed-up, observable production cluster.

When implementing a real NoSQL feature, first define **primary read/write operations, which data belongs together, required consistency guarantees, and growth rates**. Only then choose embedding vs. referencing, indexes, and topology—and validate everything with representative data and realistic load.
