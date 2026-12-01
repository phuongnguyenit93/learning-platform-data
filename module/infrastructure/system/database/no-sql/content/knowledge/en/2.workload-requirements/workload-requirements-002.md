# Data Access Patterns in NoSQL: Key Lookup, Filtering, Sorting, Aggregation, and Relationship Traversal

## 1. What Is a Data Access Pattern?

An **access pattern** describes how an application frequently requests and retrieves data: which keys are known upfront, what filter conditions apply, what ordering is required, whether computations span multiple records, and whether relationships between entities must be traversed. This is a critical input when designing NoSQL systems, because each database family supports and optimizes different types of access.

For example, a retail application needs to:

- Fetch details of order `O1001`.
- List paid orders for customer `C001` within a month.
- Display the 20 newest orders of a customer.
- Calculate monthly revenue per customer.
- Find products ever purchased by customer `C001` via the relationship customer → order → product.

These five requirements may read the same dataset yet correspond to **five distinct access patterns**. Simply storing data in NoSQL does not make every access pattern fast: speed also depends on keys, indexes, partitioning strategy, relationship layout, and the volume of data scanned.

### Illustrative Dataset

The primary examples use **MongoDB (`mongosh`)** syntax with an `orders` collection. An order document looks like:

```javascript
{
  _id: "O1001",
  customerId: "C001",
  status: "PAID",
  createdAt: ISODate("2026-11-08T09:30:00Z"),
  total: 780000,
  items: [
    { productId: "P11", quantity: 2, unitPrice: 250000 },
    { productId: "P15", quantity: 1, unitPrice: 280000 }
  ]
}
```

Assume `total` is the order total in VND; `status` takes values such as `PENDING`, `PAID`, and `CANCELLED`. The `customers` collection stores customer profiles, while `products` stores product details. Dates, IDs, and values in this lesson are illustrative only.

MongoDB is used to clearly express document query patterns; the relationship traversal section also includes **Cypher/Neo4j** examples. MongoDB syntax and performance characteristics do not automatically apply to Redis, Cassandra, DynamoDB, or every other NoSQL system.

## 2. Key Lookup (Point Lookup)

**Goal:** Locate a single record or a small group of data using a known key.

For example, the API `GET /orders/O1001` already knows order ID `O1001`. In MongoDB, the `_id` field has a default index:

```javascript
db.orders.findOne({ _id: "O1001" })
```

In a key–value system such as Redis, the application can store the entire order under the key `order:O1001` and read it with:

```text
GET order:O1001
```

This is a direct access pattern that typically has low cost because the system can locate the record from the key instead of inspecting every order.

**Distinguishing primary keys from search attributes:** Querying `findOne({ customerId: "C001" })` is not a direct single-order lookup by primary key; a customer can have many orders. Likewise, looking up a customer by `email` is only fast with an appropriate index (and should enforce a unique constraint if email serves as a business identifier).

```javascript
db.customers.createIndex({ email: 1 }, { unique: true })
db.customers.findOne({ email: "lan@example.com" })
```

In distributed systems, the **partition key** also determines which node stores the data. A query missing the partition key may force the system to query multiple partitions. You must also avoid an abnormally hot key (`hot key`) that overloads a single node.

**When suitable:** Detail screens, session state lookups, shopping carts by user ID, configuration retrieval by key name.

## 3. Filtering (Range Query)

**Goal:** Retrieve records matching one or more conditions. Conditions can be equality (`=`), set membership (`IN`), time ranges, numeric comparisons, or combinations using `AND`/`OR`.

Example: retrieve `PAID` orders for customer `C001` created in November 2026:

```javascript
db.orders.find(
  {
    customerId: "C001",
    status: "PAID",
    createdAt: {
      $gte: ISODate("2026-11-01T00:00:00Z"),
      $lt: ISODate("2026-12-01T00:00:00Z")
    }
  },
  { _id: 1, createdAt: 1, total: 1 }
)
```

In this example, `customerId` and `status` are **equality** predicates, while `createdAt` is a **range** predicate. Using a half-open interval `[start of month, start of next month)` avoids relying on millisecond precision or end-of-day boundary timestamps. Explicitly specify the reporting timezone; the example above uses UTC.

A suitable compound index for this kind of query could be:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1
})
```

Equality fields are placed before the range field so the database narrows the index slice it needs to read. However, the optimal order depends on **actual queries**, data cardinality/selectivity, and sorting requirements; no single index works efficiently for every combination of conditions.

Several design considerations:

- Filtering with an index differs from scanning the entire collection and testing every document. On large datasets, full collection scans can incur very high I/O.
- A condition that occurs rarely generally selects data better than one appearing on most records; examine both **selectivity** and the number of returned results.
- Returning only needed fields via **projection** reduces network payload; an index may or may not cover the entire query.
- In Cassandra or some wide-column systems, query predicates are tightly constrained by the partition key and clustering columns; never assume arbitrary filters behave as efficiently as in document stores with secondary indexes.

**When suitable:** Searching orders by status and date, transaction lists per account, events within a time window, multi-criteria filters.

## 4. Sorting and Top-N (Ordered Reads)

**Goal:** Read data in a meaningful order, such as newest first, lowest price first, or highest rating first. In practice this is usually paired with result limits and pagination.

Example: fetch the 20 newest `PAID` orders for customer `C001`:

```javascript
db.orders
  .find({ customerId: "C001", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

`createdAt: -1` sorts timestamps descending; `_id: -1` acts as a tie-breaker for **deterministic ordering** when multiple orders share the exact same creation timestamp. Without a secondary sort rule, the order among records tied on the sort key can be nondeterministic.

Illustrative compound index:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
```

With equality conditions on `customerId` and `status`, MongoDB can traverse `createdAt`, `_id` order directly in the index to read only a small set of records. Without a compatible index, the system may have to gather and sort many results in memory or on disk.

### Deep Pagination: `skip` and Cursor

Fetching the first page with `limit(20)` is straightforward. However, calling `skip(100000).limit(20)` typically does heavy work because it must walk past many preceding results. When paging through long lists, consider **keyset/cursor pagination**: pass the sort-key pair of the last item on the previous page as the bookmark.

```javascript
// Values taken from the last record of the previous page.
const lastCreatedAt = ISODate("2026-11-08T09:30:00Z");
const lastId = "O1001";

db.orders
  .find({
    customerId: "C001",
    status: "PAID",
    $or: [
      { createdAt: { $lt: lastCreatedAt } },
      { createdAt: lastCreatedAt, _id: { $lt: lastId } }
    ]
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
```

This example assumes `_id` shares a single comparable data type and follows descending order. The cursor must retain both components to handle duplicate `createdAt` values. On mutating datasets, pagination can still observe shifting result sets; when a consistent snapshot is required, the application must design additional mechanisms.

**When suitable:** Latest feeds, activity logs, notification lists, leaderboards, paginated order lists.

## 5. Data Aggregation

**Goal:** Compute results across multiple documents, such as counts, sums, averages, min/max, grouped by customer, status, or time window.

Example: rank the top 10 customers with the highest revenue from `PAID` orders in November 2026:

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
      revenue: { $sum: "$total" }
    }
  },
  { $sort: { revenue: -1, _id: 1 } },
  { $limit: 10 }
])
```

Processing pipeline:

1. `$match` keeps matching orders, ideally narrowing the dataset before heavier stages.
2. `$group` groups by `customerId` to compute order counts and total revenue.
3. `$sort` orders groups by revenue; `$limit` returns only the top 10 groups.

An index can be created to support the filter stage:

```javascript
db.orders.createIndex({ status: 1, createdAt: 1 })
```

However, **having an index for `$match` does not mean the entire aggregation is cheap**: the system may still need to read many orders, group them, and sort the results. Analytical queries spanning many months or years differ drastically from a single-order key lookup.

When aggregations are invoked frequently over very large datasets, consider:

- **Pre-aggregation / materialized view:** Pre-store `dailyRevenueByCustomer` or daily counters; reads become faster, though derived results must be updated whenever underlying data changes.
- **Batch or streaming:** Compute statistics on a schedule or event-driven basis rather than rescanning all orders on every request.
- **Choosing the right consistency level:** Real-time metrics must account for update lag, duplicate event handling, and recomputation upon refunds or cancellations.

**When suitable:** Dashboards, time-series statistics, total revenue, view/visit counters, product-group reports.

## 6. Relationship Traversal

**Goal:** Starting from one entity, follow links to other entities, potentially across multiple steps (`hops`). For instance: from a customer, find the orders they placed, then find the products appearing in those orders.

This differs from filtering orders by `customerId`: the result must traverse **multiple entity types and relationships**.

### Modeling with a Graph Database

Suppose we have nodes `Customer`, `Order`, `Product` and edges `PLACED`, `CONTAINS`:

```text
(Customer C001) -[:PLACED]-> (Order O1001)
                                   |
                             [:CONTAINS]
                                   v
                              (Product P11)
```

In Neo4j, a Cypher query traverses two relationships:

```cypher
MATCH (c:Customer {id: 'C001'})-[:PLACED]->(o:Order)-[:CONTAINS]->(p:Product)
RETURN DISTINCT p.id AS productId, p.name AS productName
ORDER BY productId
LIMIT 50;
```

The starting point is customer `C001`; the engine follows `PLACED` edges to orders, then `CONTAINS` edges to products. Finding friends-of-friends, shortest paths, or deep dependency chains may require multi-hop traversals and cycle-avoidance rules.

An index on the identifier helps locate the starting node:

```cypher
CREATE INDEX customer_id IF NOT EXISTS
FOR (c:Customer) ON (c.id);
```

An entry-point index does not replace controlling **fan-out**: a node with too many relationships, or unbounded hop depth, can still cause the result set to explode rapidly.

### Relationship Traversal in a Document Database

Document NoSQL databases do not force you to adopt a graph database to answer multi-entity questions. There are two common approaches:

1. **Embedding:** `orders.items` already contains `productId`, quantity, and unit price at placement time. Reading one order immediately yields its line items without any join.
2. **Referencing:** `productId` points to a document in the `products` collection. To fetch current product names, MongoDB can use `$lookup`:

```javascript
db.orders.aggregate([
  { $match: { _id: "O1001" } },
  {
    $lookup: {
      from: "products",
      localField: "items.productId",
      foreignField: "_id",
      as: "productDetails"
    }
  }
])
```

`$lookup` performs a cross-collection join, not an edge-traversal engine optimized for every multi-hop problem. For broad graphs or complex path queries, a graph model may fit better. Conversely, if the application mainly reads an **entire order** together with its line items, embedding items in the document is usually simpler.

**When suitable:** Relationship-based recommendations, social networks, service dependencies, organizational hierarchies, inherited permissions, related-product discovery.

## 7. Comparing the Five Access Patterns Side by Side

| Pattern | Typical Input | Output | Key Mechanism to Watch | Common Risk |
|---|---|---|---|---|
| **Key Lookup** | `orderId`, `sessionId` | Single record or value | Primary key, partition key | Hot key; queries missing the partition key |
| **Filtering** | `customerId`, status, date range | Matching record set | Secondary/compound index; selectivity | Full collection scan, returning too much data |
| **Sorting** | Filter conditions + order + limit | Ordered page of data | Index-backed sort; cursor | In-memory sort overhead; deep offset pagination |
| **Aggregation** | Date range, grouping, aggregate functions | Metrics or summary tables | Early match, grouping, pre-aggregation | Large-volume scans, slow reports, or stale numbers |
| **Relationship Traversal** | Root node, edge type, hop count | Related nodes/paths | Adjacency, embed/reference, fan-out | Path explosion; excessive joins/lookups |

Patterns often occur together. For example, "the 20 most recent `PAID` orders for customer `C001`" combines **filtering + sorting + limit**; "top 10 highest-spending customers this month" combines **filtering + grouping + aggregation + sorting**. During requirements analysis, describe the *entire operation pipeline*, not just a single label.

## 8. From Business Requirements to NoSQL Design

Do not choose a NoSQL category solely because data looks like JSON, tables, or a graph. First, describe each read operation with a concrete specification:

| Question | Example for the Order List Screen |
|---|---|
| What does the caller already know? | `customerId = C001` |
| What are the mandatory filters? | `status = PAID` |
| Are there range predicates? | `createdAt` within the month |
| Is ordering and limiting required? | Newest first, 20 orders/page |
| Data size and read frequency? | Potentially millions of orders; list screen called frequently |
| Desired freshness and consistency? | Newly paid orders must appear on the timeline required by business |
| Does data span one or multiple entities? | List uses `orders`; detail screen may need `products` |

From there, design following these steps:

1. **Identify dominant queries.** Prioritize optimizing latency-critical and high-frequency operations; also document rare but heavy queries such as month-end reports.
2. **Choose data grouping and partitioning.** If queries always start with `customerId`, organizing data by customer provides locality; however, evaluate load distribution and the risk of customers with huge order counts.
3. **Decide embed vs. reference.** Embed data commonly read together; reference when entities change independently or must be shared. Duplicated data speeds up reads but introduces update cost and inconsistency risk.
4. **Create indexes aligned with real filters and sort orders.** Indexes consume storage and add write overhead; avoid indexing every field indiscriminately.
5. **Quantify load and inspect execution plans.** Inspect records scanned, records returned, execution duration, partitions touched, memory usage, and latency under projected load.

In MongoDB, you can inspect query execution statistics:

```javascript
db.orders
  .find({ customerId: "C001", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")
```

Metrics such as `totalDocsExamined`, `totalKeysExamined`, `nReturned`, and the chosen index plan reveal how much data the engine is reading. A query returning 20 documents while scanning hundreds of thousands of documents usually signals an unsuitable index or predicate layout. In Neo4j, `EXPLAIN` and `PROFILE` help inspect graph traversal plans.

## 9. Synthesis Scenario: Designing Five Endpoints

Suppose the engineering team is preparing the following five APIs:

| Business API | Access Pattern | Initial Design Idea |
|---|---|---|
| `GET /orders/O1001` | Key lookup | Read `orders._id` |
| `GET /customers/C001/orders?status=PAID&from=...&to=...` | Filtering | Index starting with `customerId`, `status`, then `createdAt` |
| `GET /customers/C001/orders/latest?limit=20` | Filtering + sorting | Sort by `createdAt`, `_id`; cursor for next page |
| `GET /reports/top-customers?month=2026-11` | Filtering + aggregation + sorting | Monthly range aggregation; consider pre-aggregated table as load grows |
| `GET /customers/C001/purchased-products` | Relationship traversal | Read items from orders or traverse `Customer → Order → Product`, depending on data and depth |

Remember that **no single data structure simultaneously optimizes every access pattern**. A self-contained order document works well for detail views; compound indexes support filtered, ordered lists; derived summary tables suit continuously queried reports; graphs fit multi-hop relationship queries. Every choice trades off read speed, write cost, storage footprint, data freshness, and operational complexity.

Whenever you receive a new data retrieval requirement, state it explicitly: **"Starting from which key or entity, applying what filters, needing what sort order or aggregation, traversing which relationships, and returning at most how much data?"** Answering these questions gives you the access pattern specification needed to choose and validate the right NoSQL model and queries.
