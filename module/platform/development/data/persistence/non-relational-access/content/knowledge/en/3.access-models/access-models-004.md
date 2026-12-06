# Embedding vs. Referencing Based on Access Patterns

In NoSQL access design, the question "should we **embed** or **reference** data?" cannot be answered solely from one-to-one or one-to-many cardinalities. How the application **reads, writes, and updates data in practice** is the true starting point. A layout that simplifies a read API can make updates costlier; a layout that reduces duplication can force a Java service to perform multiple queries.

This lesson belongs to the **Access Models** chapter of `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, focusing first on document databases like MongoDB before contrasting with data organization in Redis, Cassandra, and Neo4j. The goal is to design suitable read/write paths and understand impacts on indexing, consistency, transactions, scaling, and error handling—rather than assuming one universal rule fits all NoSQL stores.

## 1. Start from Access Patterns, Not Data Tables

An **access pattern** describes how the application retrieves or mutates data: which parameters it passes, which fields it returns, how many records it fetches, how they are sorted, how often it runs, and what consistency level it requires.

Consider a sales system with these APIs:

| Access Pattern | Required Data | Frequency and Characteristics |
| --- | --- | --- |
| `GET /orders/{orderId}` | Order, line items, price at purchase, shipping address | Common read, needs to reflect consistent order state |
| `GET /customers/{customerId}/orders?limit=20` | List of latest orders with summaries | A customer may have very many orders; requires pagination |
| `GET /products/{productId}` | **Current** product name, description, price | Read independently from orders |
| `PATCH /products/{productId}/price` | Update new selling price | Must not alter prices in historical orders |
| `PATCH /orders/{orderId}/status` | Delivery status, processing timestamp | Needs protection against concurrent updates and retry errors |

Looking only at an entity diagram `Customer — Order — OrderItem — Product`, it is tempting to embed or reference by gut feel. Looking at the APIs reveals that **line items and purchase-time prices are usually read with the order**, whereas **the current product has its own lifecycle**. These two kinds of data have clear reasons to be stored differently.

Before each decision, answer:

1. **Co-read?** Are two data groups normally returned in the same request? Is optimizing single-read latency required?
2. **Co-changed?** Must multiple fields update atomically? Who owns and updates each part?
3. **How large?** Is element count reliably bounded, or does it grow continuously with user activity?
4. **How shared?** Is an object referenced and updated independently by many other objects?
5. **Queried separately?** Is there a need to search, filter, sort, or paginate child elements as an independent dataset?
6. **How consistent?** Is the data a historical snapshot, or must it always reflect the live source? Is a few seconds of sync lag acceptable?

## 2. Two Ways to Organize Data in Document Databases

### 2.1. Embedding: Child Data Lives Inside the Parent Document

Example MongoDB document for an order:

```javascript
// collection: orders
{
  _id: "o1001",
  customerId: "u42",
  placedAt: ISODate("2026-11-20T09:30:00Z"),
  status: "PAID",
  shippingAddress: {
    recipient: "An",
    city: "Đà Nẵng"
  },
  items: [
    {
      productId: "p10",
      productNameAtPurchase: "Bàn phím cơ",
      unitPriceAtPurchase: 1250000,
      quantity: 1
    },
    {
      productId: "p11",
      productNameAtPurchase: "Lót chuột",
      unitPriceAtPurchase: 150000,
      quantity: 2
    }
  ],
  totalAmount: 1550000,
  version: 1
}
```

`items` and `shippingAddress` are **embedded** in the order. The product name and price at purchase time are kept as a **business snapshot**; subsequent price or name edits in the catalog do not rewrite history. A single read by `_id` returns all data needed to display order details. MongoDB guarantees **single-document write atomicity**, even when updating multiple fields in that document.

Embedding fits well when child data shares the parent's lifecycle, is frequently read with the parent, and its count or size is controlled. However, "in the same document" **does not mean** every business operation is atomic: updating `orders` and `products` still involves two separate documents.

**Critical limit:** MongoDB caps a BSON document at **16 MiB**. An `items` array of thousands of elements or an unbounded activity list can bloat documents, raising transfer overhead, update cost, and write contention. The 16 MiB cap is a technical ceiling, not a target document size.

### 2.2. Referencing: Documents Store Identifiers of Other Objects

In the same example, `customerId` and `items[].productId` are **logical references** to customer and product data:

```javascript
// collection: customers
{ _id: "u42", displayName: "An", membershipTier: "SILVER" }

// collection: products
{
  _id: "p10",
  name: "Bàn phím cơ",
  currentPrice: 1350000,
  inventoryAvailable: 24
}

// In orders, store customerId: "u42" and items[].productId: "p10"
```

When the application needs **current** customer details or **current** inventory, it reads the referenced document. Referencing gives an object its own lifecycle, avoids duplicating shared data everywhere, and lets each collection be queried independently. In return, assembling full data may need extra reads, `$lookup` aggregation stages, or Java-side assembly.

In MongoDB, an ID field **does not automatically create a foreign key** as in relational databases: the application needs rules to validate references, handle deleted targets, and maintain data integrity. MongoDB supports multi-document transactions when required; references alone do not carry transactions or referential integrity guarantees.

### 2.3. One Document Can Combine Both Approaches

The design above is **hybrid**: it embeds line-item attributes that must be frozen while referencing active products. There is no need to force every relationship in a system into a single strategy.

```mermaid
flowchart LR
    O["Order o1001<br/>customerId: u42<br/>items: [{productId: p10, snapshot}, ...]"]
    C["Customer u42<br/>current profile"]
    P["Product p10<br/>current price and inventory"]
    O -->|references customerId| C
    O -->|references productId| P
    O --- I["Embedded: line items, purchase-time price,<br/>shipping address, and status"]
```

## 3. Decision Table: Embed vs. Reference

| Criterion | Usually Favors **Embedding** | Usually Favors **Referencing** |
| --- | --- | --- |
| Read frequency | Child is nearly always read with parent | Child is frequently fetched separately or via multiple access paths |
| Size/growth | Small, strictly bounded element count | Large, continuously growing, or hard-to-bound lists |
| Cardinality | One-to-one, one-to-few, owned by parent | Very large one-to-many, many-to-many, shared objects |
| Updates | Fields change together; needs single atomic update | Child changes independently, frequently, by other flows |
| Child-field queries | Mostly fetching the entire cluster of info | Needs filtering, searching, or paginating individual elements |
| Consistency | Want to observe a group of fields consistently in one document | Want a single authoritative source for independently updated data; handle or accept multi-document ops |
| History | Want a point-in-time snapshot | Want current state of the source object |
| Load and scale | Controlled document size and edit frequency | Need to split read/write load, shard data, reduce hot spots |

This table is a **directional guide**, not a rigid law. A bounded one-to-many relationship such as at most 3 contact methods can be embedded; a one-to-one relationship between two independently managed and updated objects can be referenced. Decisions also depend on latency targets, write costs, engine limits, and consistency risks.

## 4. Clarifying Differences with Three Scenarios

### 4.1. User Profile and UI Preferences: Usually Embed

```javascript
{
  _id: "u42",
  displayName: "An",
  preferences: {
    language: "vi",
    theme: "dark",
    notifyByEmail: false
  }
}
```

If opening the profile page always requires name and settings, and `preferences` is small, owned by the user, and unshared, embedding keeps queries simple. Nested fields can be updated individually via `$set` without replacing the whole document. Storing a separate `preferences` document can still make sense if another team owns it, settings grow huge, or special lifecycle rules apply.

### 4.2. Users and Activity History: Usually Separate

**Problem-prone design:**

```javascript
{
  _id: "u42",
  displayName: "An",
  activities: [ /* grows forever over time */ ]
}
```

If every interaction `$push`es an element into `activities`, documents bloat, active users create write hot spots, and paginating history becomes hard to optimize. Split into an activities collection:

```javascript
// collection: activities
{
  _id: "evt9001",
  userId: "u42",
  occurredAt: ISODate("2026-11-25T10:00:00Z"),
  type: "LESSON_COMPLETED",
  lessonId: "lesson17"
}
```

Querying recent activities uses `userId` and sorts by `occurredAt`; a suitable index could be `{ userId: 1, occurredAt: -1, _id: -1 }`. Keeping the **5 most recent activities** inside the profile for quick display is viable if the app accepts maintaining a summary and handling transient divergence. That is **embedding a bounded subset**, rather than embedding the entire history.

### 4.3. Product Catalog and Order Lines: Snapshots Plus References

At order placement, if product `p10` costs 1,250,000 VND, the line item should retain `unitPriceAtPurchase = 1250000`. Later the catalog updates `currentPrice = 1350000`; paid order details must still display the purchase-time price. The `productId` reference enables opening the current product page, yet **current price must never be used to recalculate past orders**.

Data that looks "duplicated" is often a **frozen business event**. Conversely, copying an active customer's name onto millions of orders can create needless sync cost if the product truly intends to display their current name. Distinguish **intentional snapshots** from **duplicates needing synchronization**.

## 5. Impact on Reads/Writes from Java and MongoDB

Examples use the **MongoDB Java Sync Driver**, assuming `mongoDatabase` is a configured connection, collections use `String` `_id`, and imports are present. Code snippets illustrate access patterns; production systems still need validation, timeouts, logging, and proper exception handling.

### 5.1. Embedding: Reading an Order in One Query

```java
MongoCollection<Document> orders = mongoDatabase.getCollection("orders");

Document order = orders.find(Filters.eq("_id", "o1001")).first();
if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

List<Document> items = order.getList("items", Document.class);
String status = order.getString("status");
```

Since `items` already resides inside `orders`, reading an `order_items` collection is unnecessary for the order detail screen. Still, if an API only needs a few fields for a list display, use **projections** to reduce payload size instead of always shipping large arrays over the wire.

### 5.2. Referencing: Reading Additional Current Data

```java
MongoCollection<Document> customers = mongoDatabase.getCollection("customers");

Document order = orders.find(Filters.eq("_id", "o1001")).first();
if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

String customerId = order.getString("customerId");
Document customer = customers.find(Filters.eq("_id", customerId)).first();
// customer may be null if data was deleted or the reference is invalid.
```

A referenced design requires the application to define a policy when `customer` is missing: return default info, return a business error, or proactively repair data. Do not skip the `null` branch assuming an automatic foreign-key constraint exists.

When displaying **20 orders alongside customer names**, do not blindly issue one customer query per order (the **N+1 queries** anti-pattern). Collect unique `customerId` values, query customers via `$in`, and join by ID in Java; or evaluate a MongoDB `$lookup` pipeline. Both approaches require measuring latency, query count, payload size, and shard/index compatibility.

Example joining current product data via MongoDB aggregation:

```javascript
db.orders.aggregate([
  { $match: { _id: "o1001" } },
  {
    $lookup: {
      from: "products",
      localField: "items.productId",
      foreignField: "_id",
      as: "currentProducts"
    }
  }
]);
```

`currentProducts` contains matched product documents, **not** a list aligned to each line item's order. The app must correlate by `productId` to display data beside each `items[]` entry. Historical prices still come from `unitPriceAtPurchase` inside the order. `$lookup` can be convenient, yet it is no guarantee that joins across large datasets are cheap; check execution plans and real traffic.

### 5.3. Updating Embedded Fields and Anti-Overwrite Conditions

```java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

UpdateResult result = orders.updateOne(
    and(eq("_id", "o1001"), eq("version", 1), eq("status", "PAID")),
    combine(set("status", "PACKING"), inc("version", 1))
);

if (result.getMatchedCount() == 0) {
    // Order does not exist or was updated by another operation.
    throw new IllegalStateException("Order changed; reload before retry");
}
```

This is **optimistic concurrency control**: the filter checks expected `version` and status; updating and incrementing the version happen atomically on one document. When two threads race to transition from `PAID`, only one matches the initial version condition. If updating **two different documents** simultaneously—such as order and product inventory—single-document atomicity is insufficient to ensure both succeed together.

### 5.4. When Are Transactions Needed vs. Other Sync Mechanisms?

For instance, "confirming an order while deducting inventory" may require a MongoDB multi-document transaction if all edits fall within supported transaction boundaries and operational limits allow. Conversely, display-only updates such as "total new orders" on a customer profile can use asynchronous updates and periodic reconciliation if stale reads are acceptable.

When using references or data copies for fast reads, document the **authoritative source**, sync timing, failure handling, message replayability, and repair procedures for drifted copies. Non-idempotent write retries can record an event or increment a counter twice.

## 6. Indexing, Pagination, and Data Distribution

Embedding vs. referencing dictates **query paths**. Whenever queries change, indexes and data distribution must also be revisited.

### 6.1. Querying an Order List

For an `orders` collection referencing customers by `customerId`:

```javascript
db.orders.createIndex({ customerId: 1, placedAt: -1, _id: -1 });

db.orders
  .find({ customerId: "u42" }, { _id: 1, placedAt: 1, status: 1, totalAmount: 1 })
  .sort({ placedAt: -1, _id: -1 })
  .limit(20);
```

The index field order supports filtering by customer and returning a sorted list. `_id` breaks ties when two orders share `placedAt`, essential for implementing **cursor pagination**. Use `explain()` and query metrics to verify actual results. In multi-tenant systems, `tenantId` must typically be included in both query patterns and index designs to ensure proper tenant scoping.

**Do not embed all orders inside the customer document** solely because this API needs an order list: unbounded order growth, pagination needs, separate status queries, and update churn all justify keeping orders in their own collection.

### 6.2. Considerations for Querying Array Elements

MongoDB can index fields inside arrays (multikey indexes), such as `items.productId`. However, that index does not solve unbounded growth of `items` or allow querying/paginating individual items independently. Distinguish **indexable queries** from **data models that scale cleanly**.

### 6.3. Relationship to Sharding

When `orders` is sharded, the **shard key** routes and distributes documents. If most queries filter by `customerId`, evaluate shard key choice against customer distribution, per-customer volume, uniqueness, and other query shapes. Embedding does not guarantee queries "always stay on one machine": that depends on routing, chunk distribution, and cluster topology. Placing referenced documents on different shards can add cross-node traffic and impact multi-document transaction considerations.

## 7. Comparing Mindset Across Redis, Cassandra, and Neo4j

The terms *embedding* and *referencing* are most intuitive in document databases. When translating to other NoSQL models, adapt to each engine's storage unit, access keys, and consistency mechanics.

| Technology | What Does "Grouping Together" Look Like? | What Does "Splitting/Referencing" Look Like? | Points to Verify |
| --- | --- | --- | --- |
| **Redis** (key–value) | One key holding a hash of a few attributes or a JSON string of a profile | Keys `user:u42:profile`, `user:u42:sessions`, sets holding related IDs | TTL, multi-key updates, cache sync, Redis Cluster multi-key restrictions |
| **Cassandra** (wide-column) | Rows sharing a partition key stored together; small collections/UDTs in a row when suitable | Multiple query tables with duplicated data and separate access keys | Partition key, clustering key, partition size, consistency, multi-table maintenance |
| **Neo4j** (graph) | Properties belonging to the same node/relationship | Separate nodes connected via relationships like `(:User)-[:FOLLOWS]->(:User)` | Traversal capability, query depth, start-node indexes, uniqueness constraints |
| **MongoDB** (document) | Nested fields and subarrays within one BSON document | IDs to other documents; extra queries or `$lookup` | Document size, indexes, per-document atomicity, transactions if needed |

### 7.1. Redis: Key-Based Access and Copy Management

For example, a profile can live in a Redis hash:

```text
HSET user:u42:profile displayName "An" theme "dark"
SADD user:u42:following u13 u17 u25
```

The hash groups co-used fields; the set stores referenced IDs. When `u42` unfollows `u17`, the app must update the set. If **following count** is also stored in another key for quick display, that is a data copy requiring a sync strategy.

A single Redis command typically executes atomically, whereas coordinated multi-key updates require transactions, scripts, or matching structures; in Redis Cluster, many multi-key operations require keys to share a hash slot. Redis is also commonly used as a cache: TTLs and cache misses must be accounted for when picking the read source.

### 7.2. Cassandra: Query-Driven Tables Without Joins

To fetch a user's 20 most recent activities by month, place rows in the same partition:

```sql
CREATE TABLE activities_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_month), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Reads must specify the full partition key to reach the target slice of data. If an API requires "view activities by event type across the whole tenant," another query-driven table may be needed; duplicating data across tables is **intentional denormalization**, requiring update rules and handling or tolerating drift. Cassandra does not provide general relational joins like SQL; do not translate MongoDB embed/reference patterns literally into Cassandra syntax.

### 7.3. Neo4j: Relationships as First-Class Data

To find "users that `u42` follows," a graph database models relationships natively:

```cypher
MATCH (u:User {id: 'u42'})-[:FOLLOWS]->(v:User)
RETURN v.id AS followedUserId
LIMIT 20;
```

Here `FOLLOWS` is a **relationship**, not an array of IDs stuffed inside the `User` node. Each node holds its own properties while relationships connect nodes and can carry properties such as `since`. An index/constraint on `User.id` locates the starting node; the engine then traverses matching patterns. If the application relies on multi-hop connectivity queries, graph modeling fits better than deeply nested ID arrays in documents.

## 8. Intermediate Patterns Balancing Reads and Updates

Choices are not always purely binary. Common hybrid strategies include:

| Strategy | Usage | Risks to Manage |
| --- | --- | --- |
| **Bounded embedded subset** | Store the 5 latest posts on a profile while keeping all posts in a separate collection | Syncing on new posts, edits/deletes, and summary freshness |
| **Point-in-time snapshot** | Store product name and price at order placement inside order items | Clearly distinguishing snapshots from live catalog data |
| **Denormalized read model** | Maintain tables/documents optimized for list views or reports | Multi-place update cost, sync lag, data rebuild procedures |
| **Reference + batch read** | Store IDs, batch-query child documents when needed | N+1 traps, batch size limits, missing target objects |
| **Reference + aggregation** | Use `$lookup` or native datastore query mechanisms | Join performance, indexing, network traffic, shard locality |

When mixing strategies, name fields explicitly—such as `currentPrice`, `unitPriceAtPurchase`, `recentActivitiesPreview`—to avoid confusing meaning and data source. For business-critical correctness, never rely on a potentially lagging cache or read model when approving payments, stock counts, or access permissions.

## 9. Common Mistakes and How to Spot Them

| Mistake | Symptom | Remedy |
| --- | --- | --- |
| Embedding unbounded lists | Documents keep growing; heavy reads/writes; hard pagination | Move ever-growing parts to separate collection/partition indexed for APIs |
| Referencing every tiny attribute | One request triggers many sequential reads | Embed small co-read data or use batch reads |
| Duplicating data without defining a source of truth | Names or counts differ across screens | Define ownership, sync mechanism, repair flow, and acceptable lag |
| Using live data instead of historical data | Old order prices mutate with catalog edits | Save snapshots at transaction time |
| Assuming referenced IDs are always valid | Reads return `null`, orphaned data | Validate in business logic and define delete/recovery policies |
| Assuming multi-document updates are atomic | Part A succeeds, Part B fails | Use transactions where needed/supported or controlled compensating workflows |
| Ignoring indexes and data distribution | List queries scan widely, latency degrades with scale | Design indexes from filter/sort predicates, inspect `explain()`, check shard key |
| Updating based on stale reads | Concurrent requests overwrite each other's status | Use version predicates, check update counts, and define retry rules |

## 10. Design Decision Workflow

```mermaid
flowchart TD
    A[List APIs and read/write patterns] --> B{Does child data have a clear size bound?}
    B -->|No| R[Prefer splitting data and key-based access]
    B -->|Yes| C{Frequently read with parent and updated within one document?}
    C -->|Yes| E[Consider embedding]
    C -->|No| D{Independent lifecycle or shared across parents?}
    D -->|Yes| R
    D -->|No| H[Compare queries and benchmark performance]
    E --> Q[Check indexes, size, consistency, and write load]
    R --> Q
    H --> Q
    Q --> F[Test with realistic data and traffic]
```

To make decisions verifiable, document at least: **primary APIs**, filter predicates and sort orders; **size distribution** and growth rates; **read/write round trips** per flow; **atomicity and freshness requirements**; expected **indexes/partition/shard keys**; and **error handling for multi-place updates**. Then measure under representative data and traffic rather than inferring performance from collection or document counts alone.

## 11. Practice Exercise

A Java learning platform provides these APIs:

- `GET /courses/{courseId}`: course description and a list of 12 chapters.
- `GET /courses/{courseId}/lessons?cursor=...`: paginate through thousands of lessons in order.
- `GET /users/{userId}/progress?courseId=...`: view a learner's progress per course.
- `POST /users/{userId}/progress/{lessonId}`: mark a lesson complete; may be retried on network errors.
- `GET /users/{userId}/recent-lessons`: display the 5 most recently studied lessons.

Propose where to store fields, read paths, and data protections. Use these questions to self-evaluate:

1. Should the 12 chapters be embedded in the course document? Should the thousands of lessons also be embedded? Why?
2. Should learning progress belong to the user document, the lesson document, or a separate collection keyed by `(userId, courseId, lessonId)`? Which APIs drive this choice?
3. If storing `recentLessons` on the user profile to cut latency, what edge cases must be handled so the summary does not drift permanently?
4. If `POST` is retried, how do you prevent creating duplicate completion records or double-counting completed lessons?
5. Which indexes would you create for lesson lists, learner progress, and recent lessons? As data grows, what could cause hot spots or broad scans?

**Design hints:** The 12 small, stable chapters frequently read alongside course intro can be embedded; split out lessons due to independent lifecycles and pagination needs. Each learner's progress should have a unique identifier key matching idempotent update needs, with indexes for lookups by learner and course. Storing the 5 latest lessons as a bounded preview optimizes reads, provided an authoritative source and update/repair mechanism exist. Before finalizing concrete collections or tables, measure lesson counts, learner counts, write rates, and target latencies.

## 12. Practical Conclusion

**Embedding** generally groups small data sharing a lifecycle, reduces read trips, and supports atomic updates within a single document. **Referencing** usually fits unbounded data, shared entities, independent lifecycles, or independently queried datasets. **Intentional combination** typically outperforms applying a single strategy blindly across an entire domain.

When programming Java with MongoDB, Redis, Cassandra, or Neo4j, translate this decision into measurable questions: **which key will each API use, how much data will it read, how many nodes will it hit, how many consistency units will it write, and how will it recover when a step fails?** Storage structures must serve those access patterns while preserving the business meaning of the data.
