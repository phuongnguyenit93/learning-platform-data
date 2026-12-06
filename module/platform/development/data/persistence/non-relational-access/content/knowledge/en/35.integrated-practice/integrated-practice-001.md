# Access Pattern Analysis for Product Catalog, Orders, and Customer Relationships

Choosing a NoSQL database starts with the questions the application must answer, how data changes, and what must never go wrong. A product catalog may fit documents, a frequently read product card may benefit from a key-value cache, order history may need a wide-column table keyed by customer, and multi-hop relationship queries may fit a graph. However, the name of an entity alone is not enough to decide the technology.

This lab analyzes an online store with a Java application. The goal is to turn product requirements into data access contracts, and from there decide when to use MongoDB, Redis, Cassandra, and Neo4j. The reference design uses MongoDB to hold authoritative business data; the remaining stores serve specific read needs. This is one option for comparison and practice, not a requirement that every commercial system run four databases.

After this lesson, you should be able to:

- Describe each operation by keys, filters, ordering, result size, and data freshness requirements.
- Distinguish authoritative data from query projections; identify where business invariants are enforced.
- Design MongoDB indexes, Redis keys, Cassandra partitions, and Neo4j relationships from the same set of requirements.
- Explain behavior during timeouts, duplicate writes, out-of-order/late events, or when a read store is down.
- Choose a Java driver and transaction boundaries suitable for each model.

## 1. Scenario and Business Boundaries

The store serves multiple business units, distinguished by `tenantId`. Customers browse products in a category, open detail pages, place orders, view past orders, and follow customers with public profiles. The system can recommend customers within two hops in the follow network.

The lab scope includes:

| Data group | Facts to manage | Important characteristics |
|---|---|---|
| Product catalog | Name, primary category, sales status, attributes, price, and offer version | Read-heavy; attributes may vary across product types |
| Inventory | Available-to-sell quantity and reserved quantity | Contended writes; must not reserve beyond available quantity |
| Orders | Customer, line items, accepted price, status, and creation timestamp | Needs deduplication; price history must remain stable |
| Customers | Identifier, public profile, and account status | Has access control requirements |
| Relationships | Customer A follows B; block relationships are managed separately | Directed; can be created, removed, and traversed across multiple hops |

Payment is an asynchronous process outside the order creation transaction. A new order starts in `PENDING_PAYMENT` and holds inventory for a defined business duration. Failed or expired payment requires a state transition that releases the reserved inventory. A MongoDB transaction cannot include a call to a payment provider.

Each tenant uses one currency for an offer at a given time. Prices are represented as integers in the smallest currency unit, such as `priceMinor`, accompanied by `currency`. Do not directly compare or sort prices of different currencies. Multiplying quantity by unit price and summing totals require overflow checks.

## 2. From Screens to Access Contracts

A requirement like "need to manage products" is too broad for design. Rewrite it into measurable and testable operations.

A minimal access pattern looks like:

```text
Operation name:
Caller and tenant scope:
Key or entry point:
Filters:
Ordering:
Maximum records:
Frequency and concurrency:
Data freshness requirement:
Write invariants:
Behavior on not found, timeout, or retry:
```

For example, "browse category" becomes:

```text
Name: listActiveProductsByCategory
Scope: one tenant, one primary category, one currency
Filter: status = ACTIVE
Ordering: priceMinor ascending, _id ascending as tie-breaker
Result: up to 24 product cards per request
Pagination: cursor containing price and _id of the last item on the page
Consistency: accepts list changes while the user paginates
Notes: checkout page must re-verify price and sales availability
```

The number 24 is a UI decision in this lab, not a MongoDB limit. Likewise, latency, load, and sync lag targets must be defined jointly by the product and operations teams rather than inferred from a technology's name.

### Initial Access Matrix

| Code | Operation | Entry point and ordering | Correctness requirements | Candidates |
|---|---|---|---|---|
| C1 | Get single product details | `tenantId + productId` | Display info can be cached; checkout must re-read authoritative data | MongoDB; Redis as cache |
| C2 | List active products | Tenant, primary category, currency; price and ID ascending | Stable pagination on equal prices; no full-session snapshot required | MongoDB with suitable index |
| C3 | Update an offer | Product ID and expected version | Detect concurrent updates | MongoDB with version condition |
| O1 | Place order and reserve inventory | Customer, request key, line items | Prevent duplicates; never over-reserve inventory; all lines succeed or all fail | MongoDB transaction |
| O2 | View a specific order | Tenant, order ID, authorized viewer | Accurate business status at read time | MongoDB |
| O3 | View customer order history | Tenant, customer ID; newest first | Can accept an eventually updated projection within an agreed threshold | MongoDB initially; Cassandra when justified |
| O4 | Change order status | Order ID, expected status and version | Only allow valid state transitions; prevent duplicate processing | MongoDB |
| R1 | Follow or unfollow | Tenant, follower, followee | At most one active directed relationship per pair; check permissions at source | MongoDB holding authoritative data |
| R2 | List following | Tenant and customer ID | Bounded results; can read projection | MongoDB or Neo4j |
| R3 | Two-hop customer recommendations | Tenant and customer ID; path up to two edges | Exclude self and already followed; check visibility rules | Neo4j if graph traversal provides clear benefit |

This matrix shows that a single entity can appear in multiple models. An order is a document when storing the complete checkout snapshot, and also a row in a table serving per-customer history. The two representations answer two different questions.

## 3. Define Invariants Before Choosing Data Stores

Invariants are rules that must hold true even when multiple requests run concurrently or a connection drops.

### 3.1. Order Invariants

1. Each `(tenantId, customerId, requestId)` tuple creates at most one order.
2. Reusing the same `requestId` with different content must be rejected rather than returning a misleading success result.
3. Prices on an order are a snapshot accepted by the customer at checkout time, never looked up retroactively from the current product for history display.
4. A reservation request must check and update inventory via a conditional operation, not split into "read available" and "subtract later".
5. Creating the order and creating the order event must succeed together in the authoritative data source.
6. Releasing inventory due to cancellation or expiration must happen at most once for the corresponding reservation.

The `requestId` key must live long enough to cover the business retry window. Deleting deduplication records too early can turn a late retry into a new order.

### 3.2. Customer Relationship Invariants

- Follow pairs are directed: A following B does not imply B follows A.
- Cross-tenant relationships or self-follows must be disallowed if prohibited by business rules.
- A pair cannot have multiple active relationships.
- Blocking or privacy changes must be checked against the authoritative source when performing sensitive actions.

A recommendation graph can lag behind the data source. Therefore, recommendation results do not themselves prove that a user has permission to view a private profile or perform an action.

## 4. Identify Authoritative Data and Projections

The reference design assigns roles as follows:

| Store | Role in the lab | Rebuildable from source? |
|---|---|---|
| MongoDB | Source for products, inventory, orders, accounts, and business relationships; stores outbox | Needs its own backup and recovery policy |
| Redis | Cache for product cards or details | Yes, from MongoDB |
| Cassandra | Order history projection by customer and time bucket | Yes, if sufficient source data and replay mechanism remain |
| Neo4j | Follow-graph projection for relationship traversal | Yes, from relationship state or events in MongoDB |

"Rebuildable" is only true if the team retains sufficient source data, handles deletions properly, and has tested the rebuild procedure. It should not be assumed as an automatic property of any cache or projection.

```mermaid
flowchart LR
    J[Java Application] --> M[(MongoDB: authoritative data)]
    M --> O[Outbox relay]
    O --> B[Event stream]
    B --> RC[Cache invalidator]
    B --> CP[Order projector]
    B --> GP[Relationship projector]
    RC --> R[(Redis)]
    CP --> C[(Cassandra)]
    GP --> N[(Neo4j)]
    J --> R
    J --> C
    J --> N
```

The diagram does not mean an order placement request waits for all four stores to respond. The business outcome is decided by the transaction at the source. Projections update asynchronously afterward, with observable status and lag.

In a small system, a reasonable starting point may be using only MongoDB for all three data groups. Redis, Cassandra, or Neo4j are added when access patterns, latency, or query expressiveness yield measurable benefits over operational cost.

## 5. Product Catalog: Document and Key-Value

### 5.1. Documents Shaped by Read and Update Boundaries

A product can be represented as follows; this is illustrative JSON, not a mandatory convention for driver ID types:

```json
{
  "_id": "p-101",
  "tenantId": "shop-a",
  "primaryCategoryId": "keyboard",
  "name": "Bàn phím K1",
  "status": "ACTIVE",
  "offerVersion": 7,
  "currency": "VND",
  "priceMinor": 1250000,
  "attributes": {
    "layout": "75%",
    "connection": ["usb", "bluetooth"]
  }
}
```

Embedding attributes commonly read with the product allows operation C1 to fetch complete information in a single read. Do not embed all orders or every customer who ever bought the product into the product document: those lists grow unboundedly and update at different cadences.

Inventory is split into separate documents by SKU and stock location if the business has multiple warehouses. In this simplified lab, one product has one inventory record. When scaling to variants or multiple warehouses, the reservation key must match the inventory unit, not just the product ID.

### 5.2. Indexes Must Match Filters and Ordering

For C2, assuming `primaryCategoryId` is single-valued, a candidate index is:

```javascript
db.products.createIndex({
  tenantId: 1,
  primaryCategoryId: 1,
  status: 1,
  currency: 1,
  priceMinor: 1,
  _id: 1
})
```

The next-page query uses the same equality conditions and the same ordering:

```javascript
db.products.find({
  tenantId: "shop-a",
  primaryCategoryId: "keyboard",
  status: "ACTIVE",
  currency: "VND",
  $or: [
    { priceMinor: { $gt: 1250000 } },
    { priceMinor: 1250000, _id: { $gt: "p-101" } }
  ]
})
.sort({ priceMinor: 1, _id: 1 })
.limit(24)
```

The first page omits the cursor condition. The cursor should be bound to the tenant, category, currency, and ordering used; the server validates or signs the cursor to prevent reuse with a different query. `_id` types and comparison rules must be consistent across stored data, cursor, and driver.

Keyset pagination avoids skipping large numbers of records like deep offset pagination does. It does not create a fixed snapshot across the entire browsing session: when product prices change, items may shift across page boundaries. Contract C2 accepts this characteristic. If exporting a report over a fixed set is needed, an export workflow with separate snapshot semantics must be designed.

Do not create indexes on every attribute inside `attributes` merely because they exist. Every new filter or sort option must be weighed against write load, index size, and execution plans. Querying the same category sorted by update time may require a different index.

### 5.3. Redis for a Single Value with a Known Key

Redis fits the question "get this product card" when the application knows the key and wants to avoid repeating expensive card assembly.

```text
Key: catalog:card:v1:{shop-a:p-101}
Value: JSON containing name, priceMinor, currency, offerVersion, imageUrl
Expiry: determined by staleness contract and source load capacity
```

`v1` in the key name is the cache structure version; `offerVersion` in the value is the business version. These two fields do not replace each other. The braced portion serves as a hash tag in Redis Cluster; use it only when key distribution has been intentionally designed.

Cache-aside flow:

1. Read the Redis key.
2. If present, return the display card per the staleness contract.
3. If absent, read MongoDB, build the card, and write the cache with an expiration.
4. When the product changes, an outbox event triggers a consumer to delete or refresh the key.

Deleting the cache after an update does not eliminate all races. A request may read stale data before the update transaction commits, then write back to the cache after the deletion. TTL limits impact under normal operating conditions; refresh and invalidation flows must be designed if stronger guarantees are needed. Always re-verify price and sellability when placing an order.

For hot keys that just expired, limit concurrent requests hitting the source using in-application request coalescing, jittered expirations, and concurrency limits. Across multiple instances, in-process synchronization does not guarantee cluster-wide coalescing. When Redis fails, consider MongoDB's load budget; bypassing the cache does not mean the source can absorb unlimited traffic.

Redis does not replace MongoDB indexes for arbitrary category filters. Nor should cached inventory values be used to make reservation decisions.

## 6. Orders: Business Snapshots and Source Transactions

### 6.1. Embed Data That Must Remain Immutable Over Time

```json
{
  "_id": "o-9001",
  "tenantId": "shop-a",
  "customerId": "c-12",
  "requestId": "checkout-83",
  "requestFingerprint": "hash-of-normalized-request",
  "createdAt": "2026-11-29T03:00:00Z",
  "status": "PENDING_PAYMENT",
  "version": 1,
  "currency": "VND",
  "totalMinor": 2500000,
  "lines": [
    {
      "productId": "p-101",
      "nameAtPurchase": "Bàn phím K1",
      "acceptedOfferVersion": 7,
      "unitPriceMinor": 1250000,
      "quantity": 2
    }
  ]
}
```

Name, price, and offer version on an order line are business snapshots. Product ID is kept for traceability, but later product name or price changes do not alter order history.

Limiting the number of lines per order is part of the input contract. Do not let documents or transactions grow unboundedly. Shipping, payment, and personal data require separate access, retention, and deletion policies.

The deduplication key is enforced at the database level:

```javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, requestId: 1 },
  { unique: true }
)
```

This index design must be revisited alongside the shard key if the collection is sharded, because unique constraints on sharded collections carry requirements tied to the shard key. Do not wait until cluster migration to discover that the key choice cannot uphold the required invariant.

### 6.2. Order Placement Sequence

The application normalizes duplicate product lines, validates positive quantities, enforces request size limits, and computes a content fingerprint deterministically. Do not use arbitrary raw JSON strings whose field order can vary as a deduplication contract.

Inside a MongoDB transaction configured appropriately for durability and consistency requirements:

1. Look up the order by deduplication key. If found and fingerprint matches, return that order; if mismatched, return a conflict error.
2. Read the authoritative offers and verify status, currency, and the price version accepted by the customer.
3. For each inventory unit, conditionally update `available >= quantity`, decrementing `available` and incrementing `reserved`. If any update fails, abort the entire transaction.
4. Create the order with line snapshots, total amount, and initial status.
5. Create an outbox event containing `eventId`, `orderId`, and `aggregateVersion`.
6. Commit the transaction, and only then return success.

A single inventory update may look like:

```javascript
db.inventory.updateOne(
  {
    tenantId: "shop-a",
    productId: "p-101",
    available: { $gte: 2 }
  },
  { $inc: { available: -2, reserved: 2 } },
  { session: checkoutSession }
)
```

The application checks matched/modified counts and handles failure within the same transaction boundary. This snippet illustrates a single step; it is not a complete checkout workflow.

The price contract here is the price at the transaction snapshot verified to match the version sent by the customer. If business rules require that prices cannot change concurrently with checkout, stronger mechanisms are needed, such as time-bounded immutable price quotes or coordinated conditional writes on offer version. Reading a price once does not automatically lock subsequent price edits.

When two requests with the same deduplication key race, the unique index is the final line of defense. The conflicting branch must look up the committed result or retry per error semantics, never generate a new request ID to bypass the conflict.

### 6.3. Keep External Side Effects Out of Retryable Callbacks

The driver may support retrying transactions or commits based on error labels. Transaction callbacks must tolerate re-execution: do not send emails, call payment gateways, or publish events directly to external systems inside a callback.

Outbox solves storing business changes and event publication intent in the same transactional source. The relay can still publish duplicates if it crashes after sending an event and before marking completion. Therefore, consumers must handle duplicates safely; outbox does not turn the entire path into exactly-once processing.

## 7. Order History: When Wide-Column Is Needed

First, O3 can be served by a MongoDB index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
})
```

If data volume and history load grow large, queries always start from a customer, and the operations team is ready to run another store, Cassandra can be evaluated as a dedicated projection for O3.

### 7.1. Query-Driven Table Design

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    currency text,
    source_version bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

The partition key is tenant, customer, and UTC month of order creation. Within a partition, the clustering key supports newest-first reads with a tie-breaker. An order's `created_at` and `order_id` must be immutable so update events always locate the same row.

```sql
SELECT created_at, order_id, status, total_minor, currency
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT ?;
```

The application reads buckets from newest to oldest until the page is filled or data is exhausted. The cursor needs to track the bucket state and read progress within the bucket. If using the driver's paging state, treat it as opaque server-owned data bound to the query and protected when passed over the API.

Monthly buckets are an empirical starting point. Customers with a very large number of orders in a single month can still create oversized or hot partitions. Splitting into finer buckets reduces per-partition load but increases query count and result merging work. Measure customer distributions, not just average order counts.

Do not use `ALLOW FILTERING` to turn this table into a system-wide order search across all statuses. A requirement like "all unpaid orders for a tenant" is a different access pattern requiring a different design or separate processing service.

### 7.2. Right Partition Alone Is Not Enough for Correct Data

An order status consumer can receive duplicate or out-of-order events. For instance, version 5 (`PAID`) is already projected; a delayed version 4 (`PENDING_PAYMENT`) event must not overwrite the status.

A practical approach is:

- Insert the initial row using `INSERT ... IF NOT EXISTS`.
- On updates, only accept an `aggregateVersion` newer than the stored version.
- Use a compare-and-set loop with a lightweight transaction comparing the read version; on contention, re-read and re-evaluate.
- Ignore events with a version less than or equal to the applied version.

Reading the version and then issuing a normal write is insufficient when multiple consumers race. Lightweight transactions carry overhead, so compare against designs guaranteeing per-aggregate sequential processing with clear recovery and replay rules. Do not arbitrarily convert business version numbers into write timestamps without proving the mapping and write/delete behavior across the entire data lifecycle.

Cassandra consistency levels control replica participation per operation. They do not make a projection fresher than the events the consumer has received. Even with stronger read/write consistency configured in Cassandra, an event that has not arrived yet cannot appear in history.

The post-checkout screen can read the newly placed order directly from MongoDB, or display the checkout result while waiting for history to catch up. Declare this behavior explicitly in the O3 contract.

## 8. Customer Relationships: Entry Points and Traversal Hops

A single-hop follower list can usually be served by an edge table or indexed collection. A graph becomes worth considering when the product needs multi-hop combinations, multiple edge types, or frequently changing traversal questions.

In the Neo4j projection:

```text
(:Customer {tenantId, customerId})
(:Customer)-[:FOLLOWS]->(:Customer)
```

Node identity is constrained to prevent duplicates during replay:

```cypher
CREATE CONSTRAINT customer_identity IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
```

Having two nodes with the same customer ID in two different tenants is valid; the same tenant and customer ID must resolve to a single node. The consumer needs an appropriate transaction to update the graph and the relationship pair's version tracking.

### 8.1. Two-Hop Queries Must Have Business Bounds

The example below recommends customers followed by those whom `me` follows. Parameters are bound by the Java driver; queries never concatenate user input strings.

```cypher
MATCH (me:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (me)-[:FOLLOWS]->(middle:Customer)
      -[:FOLLOWS]->(candidate:Customer)
WHERE middle.tenantId = $tenantId
  AND candidate.tenantId = $tenantId
  AND candidate <> me
  AND NOT EXISTS {
    MATCH (me)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.customerId AS customerId,
       count(DISTINCT middle) AS sharedConnections
ORDER BY sharedConnections DESC, customerId ASC
LIMIT $limit;
```

The query fixes traversal at two hops, excluding self and direct followees. `count(DISTINCT middle)` counts distinct intermediate customers; it does not inherently measure closeness or trustworthiness.

`LIMIT` caps returned results, not the number of traversed edges. An account following too many people or an intermediate node with a very high degree can still make traversal expensive. Inspect execution plans, degree distributions, timeouts, and policies for high-degree accounts. If sampling or truncating intermediate sets is needed, explicitly document that recommendations become approximate.

### 8.2. Edge Deletions Also Need Versioning

If an unfollow event at version 8 arrives before a create event at version 7, simply deleting the edge and discarding all traces lets version 7 recreate the stale edge. Consumers must persist the applied version per relationship pair—including the state where no active edge exists—under a retention policy covering the replay window.

The MongoDB source should manage the relationship pair's lifecycle with monotonically increasing versions across follows and unfollows. Recreating a document and resetting its version to 1 breaks comparisons if consumers retain older versions.

If the graph lags on block relationships or privacy changes, the service must verify visibility at the authoritative source before returning sensitive data. Over-fetching a bounded set of candidates to filter is possible, while still capping total work. The graph is a candidate finder, not an automatic authorization mechanism.

## 9. Integration Boundaries in the Java Application

The design should make explicit which operations use the source and which may use projections. The example below is a Java interface sketch, not a full driver implementation:

```java
interface CatalogQueries {
    ProductCard findCard(TenantId tenant, ProductId product);
    ProductPage listActive(CategoryQuery query);
}

interface CheckoutCommands {
    OrderReceipt placeOrder(PlaceOrderCommand command);
}

interface OrderQueries {
    OrderDetails findAuthoritative(OrderLookup lookup);
    OrderPage listHistory(CustomerHistoryQuery query);
}

interface CustomerConnections {
    void follow(FollowCommand command);
    void unfollow(UnfollowCommand command);
    RecommendationPage recommend(RecommendationQuery query);
}
```

`OrderDetails` reads from MongoDB in this design; `OrderPage` can read from Cassandra. Method names and contract docs should help callers understand freshness differences. Do not hide everything behind a generic `findAll()` and let each adapter choose its own semantics.

### Choosing a Driver by Execution Model

| Store | Common Java choices | Decisions to make |
|---|---|---|
| MongoDB | MongoDB Java Driver sync or Reactive Streams | Threading model, session and transaction; read/write concern; timeouts |
| Redis | Lettuce or Jedis | Sync/async, pooling, cluster or sentinel topology, serializer |
| Cassandra | Cassandra Java driver matching the cluster | Prepared statements, consistency level, paging, timeouts, speculative execution, and idempotency |
| Neo4j | Neo4j Java Driver | Driver/session lifecycle, transaction functions, routing, and transaction timeout |

Pin driver versions against server, JDK, and project compatibility docs at implementation time. Do not choose reactive just because multiple databases are present. If the HTTP layer is synchronous and other libraries are blocking, synchronous drivers can make the model easier to reason about. If using reactive, preserve backpressure and avoid blocking event-loop threads with blocking drivers.

Connection-owning clients/drivers are typically reused for the application lifetime and closed on shutdown. Sessions, transactions, and result resources must follow each driver's scoping rules; never share them across concurrent requests by default.

Set timeout budgets from outside in: overall request, pool wait, connection, per-operation, and retry count. Multi-layer retries can multiply call volume and overload the source. For every write operation, answer: "If the server wrote the change but Java did not receive the result, will the next retry cause an extra side effect?"

## 10. Events and Cross-Store Consistency

An event envelope may include:

```json
{
  "eventId": "evt-9001-1",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "tenantId": "shop-a",
  "aggregateId": "o-9001",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-29T03:00:00Z",
  "payload": {
    "customerId": "c-12",
    "createdAt": "2026-11-29T03:00:00Z",
    "totalMinor": 2500000,
    "currency": "VND",
    "status": "PENDING_PAYMENT"
  }
}
```

`eventId` identifies a specific event emission; `aggregateVersion` orders changes within a single aggregate. The two fields serve distinct purposes. `occurredAt` is not a reliable ordering key to replace version, because clocks and transport delays can vary.

An order's version cannot be compared with a product's version or a relationship pair's version. Only check ordering within the same aggregate boundary. `schemaVersion` lets consumers distinguish message structures as event contracts evolve.

| Reader | Read source | Guarantee to state explicitly |
|---|---|---|
| Customer who just placed an order | Write response or MongoDB | Can see the newly created order after commit per chosen read configuration |
| Catalog browser | MongoDB and/or Redis | May see stale display prices; checkout re-verifies |
| Order history viewer | Cassandra in the projection option | May miss newly placed orders or show delayed status within agreed lag |
| Recommendation recipient | Neo4j | Results reflect current graph version; sensitive permissions checked separately |

The MongoDB cluster must run a topology supporting transactions for multi-document lab flows. Choose read concern, write concern, and read preference for specific requirements; use sessions and matching settings when read-your-writes is required. Do not assume every replica read returns the latest state simply because a prior write succeeded.

## 11. Failure Scenario Analysis

| Scenario | Desired behavior | Signals to observe |
|---|---|---|
| Timeout after order transaction may have committed | Retry with same request ID; resolve stored outcome; never reserve inventory twice | Duplicate request count, unresolved outcome duration |
| Order saved successfully, relay stops | Order still exists; event remains in outbox for later publication | Age of unpublished events, backlog depth |
| Consumer receives duplicate event | Do not duplicate history rows or graph edges | Duplicate event rate, safe skip count |
| Status event arrives out of order | Do not regress projection version | Version gaps, compare-and-set conflicts |
| Redis goes down | Controlled load shedding or read source within budget | Cache errors, source load, rate-limited requests |
| Cassandra slow or down | Order placement stays on source; history reports temporary unavailability or bounded fallback | Projection lag and per-endpoint errors |
| Neo4j query times out | Omit recommendations in response or return degraded status | Traversal duration, processed nodes/edges, high-degree accounts |
| Unfollow event delayed | Do not use stale graph to authorize sensitive actions | Relationship lag and source permission check outcomes |
| Order cancellation processed twice | Do not release inventory a second time | State transition conflicts and duplicate processing counts |

Do not automatically route all Cassandra queries back to MongoDB when Cassandra fails if the source lacks capacity and index provisioning. Fallbacks must bound rate, page size, and concurrency budget, or gracefully suspend a read feature.

## 12. Step-by-Step Lab Execution

### Step 1: Write Contracts Before Implementing

Choose at least C2, O1, O3, and R3. For each operation, specify inputs, access control, ordering, result bounds, acceptable staleness, and timeout behavior. Set an assumed latency and load target for the lab, clearly labeled as a test target.

Prepare test data with edge cases:

- Multiple products with identical prices and one product changing price between two pages.
- An order with multiple lines where only one product has insufficient stock.
- Two concurrent requests with the same request ID; plus one request with the same ID but different quantity.
- Two orders with identical `createdAt` to verify tie-breaking.
- A customer with zero orders, a customer buying steadily across months, and a customer with heavily concentrated orders.
- A graph with cycles, self-follows, duplicate relationship pairs, and high-degree nodes.
- Two tenants sharing the same customer ID to verify data isolation.

### Step 2: Implement the Minimal Source Design

Implement products, orders, and business relationships in MongoDB. Create exact indexes derived from access patterns. Place orders using transactions with conditional reservations and outbox. Verify inventory release via conditional state transitions.

For C2, inspect the execution plan and keys/documents examined vs. returned results. For O3, measure the MongoDB query before concluding Cassandra is needed. Do not measure only a single run with a warm cache.

### Step 3: Add Caching for One Explicit Operation

Cache only C1 initially. Record cache hit ratio, hit/miss latency, source query volume, and behavior during simultaneous expiration. Change a price and verify the catalog screen can be stale while checkout enforces the defined price contract.

### Step 4: Build the History Projection

Read the outbox or event stream, create the Cassandra table, and project orders by customer/month. Measure single-month reads, multi-month reads, and extreme-load customers. Replay identical events multiple times and reorder status events.

When rebuilding a projection from source state, avoid missing changes occurring during the scan. Require a stream resume point or mechanism coordinating snapshot and change stream, using versions to merge safely. Simply scanning and starting the stream afterward can leave data gaps.

### Step 5: Build the Graph and Recommendation Queries

Project relationships into Neo4j; verify node identities and relationship pair versions. Compare one-hop and two-hop queries. Evaluate using the same dataset containing high-degree nodes rather than only a small uniform graph.

Test the sequence: follow version 7, unfollow version 8, re-receive version 7. The final result must have no active edge. Verify tenant isolation and privacy rules on the response path.

### Step 6: Inject Faults and Record Results

Pause the relay, consumers, and each read store in the lab environment. Retry requests when outcomes are unknown; observe source data, inventory, outbox, and projections. Document whether the system self-recovers or requires intervention, and how long catch-up takes.

These are lab steps for learners to implement and gather evidence. Code snippets in this guide do not represent a pre-run or pre-benchmarked system.

## 13. What to Measure to Make Decisions

| Design question | Measurement or evidence |
|---|---|
| Is the catalog index effective? | Execution plan, keys/documents examined, latency percentiles, write overhead after adding the index |
| Does Redis provide real value? | Hit ratio, miss latency, source load reduction, observed staleness, behavior on cache failure |
| Is Cassandra necessary? | O3 load and latency on source, partition size/distribution, buckets read, projection storage, operational cost |
| Is the graph a good fit? | Query expressiveness, traversed edges, node degree distribution, query latency, projection update cost |
| Does checkout preserve invariants? | Orders per request ID, total reserved inventory, outcomes under contention and retries |
| Are events recoverable? | Outbox-to-store lag, catch-up speed after failure, duplicate/out-of-order handling, rebuild results |

Measure percentiles such as p50, p95, and p99 alongside load, connection counts, payload sizes, and error rates. A latency number without measurement conditions cannot compare two models. Separate pool wait time, network time, and processing time if observability tools allow.

Track skewed distributions as well: a very hot product, a customer with many orders, or a node with millions of relationships can dominate system behavior even when averages look small. Partition keys, shard keys, and cache keys must be evaluated against these cases.

## 14. Deliverables

The lab is complete when the team produces the following documents and evidence:

1. Access pattern matrix with data freshness, authorization, pagination, and retry contracts.
2. Diagram of authoritative data, projections, and event flows; each data group has clear ownership.
3. Document/index, cache key, partition/clustering key, and node/edge designs matched to the chosen operations.
4. Order placement flow with deduplication, conditional inventory reservation, price snapshot, and outbox in the same transaction.
5. Versioning rules, duplicate event handling, relationship deletion, and projection rebuild procedure.
6. Measurements under test load; rationale for keeping or omitting each technology from the deployment plan.

You do not need to keep all four stores if evidence shows a simpler setup satisfies requirements. What must be protected is the access contract: what users read, at what point in time, what they can write, and what remains true when the system fails.