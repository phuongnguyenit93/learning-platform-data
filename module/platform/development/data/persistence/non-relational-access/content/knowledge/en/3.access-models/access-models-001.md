# Designing Data Units Around Frequently Co-Read or Co-Written Operations

In NoSQL design, a **data unit** is the chunk of information that an application primarily looks up, reads, writes, or protects for consistency as a single block. This unit can be a MongoDB document, a Redis key and value, a Cassandra partition, or a group of nodes/relationships processed within a Neo4j transaction. That boundary should originate from **actual business operations**, not directly from a list of Java classes or an entity diagram.

This lesson belongs to the **Access Models** chapter of `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. In a Java system accessing document, key–value, wide-column, and graph stores, defining the right data boundaries helps reduce the number of reads/writes, preserve critical invariants, index in the right direction, and control costs as data grows.

After this lesson, learners will be able to:

- Build a read/write operations table to identify which fields are frequently processed together and which fields must be updated atomically.
- Distinguish between a business unit, a physical storage unit, a consistency unit, and an aggregated read model for each API.
- Decide when to embed data, separate records, store read replicas, or use graph relationships.
- Apply those decisions to MongoDB, Redis, Cassandra, and Neo4j, accounting for transaction, partition, index, and synchronization failure constraints.
- Design Java interfaces and test scenarios to prove their choices.

## 1. Access Models Start from Business Behavior

Suppose a sales service supports the following APIs:

| Operation | Fields Frequently Used Together | Illustrative Frequency | Requirements to Consider |
| --- | --- | --- | --- |
| `GET /orders/{id}` | Order ID, customer, line items, quantities, total amount, status | Very frequent reads | Return an order in few round trips, with sufficiently consistent data |
| `POST /orders` | Order header, line items, total amount, initial status | Write on order placement | Do not allow an order missing line items or having an incorrect total |
| `PATCH /orders/{id}/status` | Status, version, update timestamp | Multiple writes/order | Prevent concurrent updates from losing status changes |
| `GET /customers/{id}/orders` | ID, creation date, status, total amount of multiple orders | List reads | Sort and paginate by creation date |
| `GET /orders/{id}/events` | Status events over time | Infrequent reads, continuously growing | Do not let history cause the order to bloat indefinitely |
| `GET /carts/{customerId}` | Active shopping cart, expiration time | Short-term reads/writes | Access by key, TTL, contention on updates |
| Related product recommendations | Relationships between products and customers | Multi-edge traversal | Traversal depth and branching factor |

The frequencies above are assumptions for reasoning; a real project must measure using query logs, traces, write counts, and latency targets. A storage structure optimized for `GET /orders/{id}` is not necessarily suitable for event history or the list of all customer orders.

**First rule:** fully describe *what is read, what is written, alongside what, by which key, and at what consistency level* before choosing storage boundaries.

### Survey Checklist Usable for Each API

For each operation, document at least:

1. **Lookup inputs:** tenant ID, primary key, time range, filters, sorting, and expected result count.
2. **Read set:** which objects/fields are retrieved together; is it necessary to load all of them or only a subset?
3. **Write set:** which objects/fields change within the same business command.
4. **Invariants:** conditions that must hold true after an update, such as total amount equaling the sum of line items.
5. **Consistency:** is it necessary to read the just-written result immediately; what is the maximum acceptable synchronization lag?
6. **Distribution:** number of line items/order, events/order, orders/customer, and customers with anomalous traffic.
7. **Load:** average/peak frequency, P95/P99 latency, read/write ratio, number of repeated operations due to retries.

If the write set and invariants are ignored, a very fast read model can lead to a series of unsafe multi-place updates. Conversely, relying solely on transactions can make a clean write model force read APIs to combine hundreds of records.

## 2. Distinguishing Four Types of Boundaries

These concepts are related but not identical:

| Boundary | Question Answered | Example |
| --- | --- | --- |
| **Business entity** | Which object has its own identity and lifecycle? | Order `O-100`, customer `C-7` |
| **Aggregate / invariant unit** | Which changes must together uphold a set of business rules? | Order and line items when finalizing the total amount |
| **Storage/access unit** | Which portion can the datastore retrieve or update efficiently by key? | Document, Redis key, Cassandra partition, node and edge |
| **Read model / projection** | Which view of the data does an API need to respond quickly? | Customer's order list containing only date, total amount, status |

For example, `Customer` and `Order` are both entities, yet they do not necessarily belong to the same aggregate: a customer can create thousands of orders; changing a customer's display address should not force rewriting every order. When it is necessary to preserve the shipping address **at the time of order placement**, storing an address snapshot inside the order can make sense. That snapshot is historical data of the order, not an implication that all subsequent address changes must be synchronized.

An aggregate is a **decision about business rules and consistency**. MongoDB conveniently implements many aggregates as a single document; Redis can represent a shopping cart with a single key; Cassandra can organize co-queried data within a single partition; Neo4j allows manipulating a group of nodes and relationships inside a transaction. However, engines provide different guarantees; do not deduce that "residing in the same partition" or "reading together in one command" equals a general-purpose ACID transaction.

### What Characteristics Do Good Boundaries Usually Have?

- **Co-read:** most APIs fetch sufficient data from few access units; if only a few fields are needed, appropriate projections or indexes exist.
- **Co-written:** critical invariants are enforced inside a unit supporting atomicity or within a clearly designed transaction.
- **Bounded growth:** history, comments, or relationship lists that can grow without bound are not embedded into a fixed record.
- **Natural query keys:** accessed by `orderId`, `customerId + dateBucket`, or starting node ID instead of scanning the entire dataset.
- **Few hot spots:** load is not concentrated onto a single key or partition beyond its processing capacity.
- **Easy evolution:** fields/event types can be added and read models changed without migrating the entire history.

Two requirements often conflict: *reading multiple objects together* and *updating them independently*. In such cases, one typically keeps the write boundary aligned with invariants and creates an auxiliary read model for queries; read model synchronization needs a clear process.

## 3. Designing Aggregates: Which Data Belongs in the Same Document?

For the order example, a feasible MongoDB structure is:

```json
{
  "_id": "O-100",
  "tenantId": "T-1",
  "customerId": "C-7",
  "version": 4,
  "status": "CONFIRMED",
  "currency": "VND",
  "items": [
    {"sku": "BOOK-1", "quantity": 2, "unitPriceVnd": 150000}
  ],
  "totalVnd": 300000,
  "shippingAddressSnapshot": {
    "city": "Hanoi",
    "street": "12 Example Street"
  },
  "createdAt": "2026-11-20T07:00:00Z"
}
```

In this example, `items`, `totalVnd`, and `status` are frequently read together; the number of line items in a typical order has a business limit. Therefore, a single document can be a good boundary for creating and displaying an order.

**Do not embed by default** all status events, support messages, or customer feedback into an ever-growing array inside that document. They have a different lifecycle, volume, and query pattern, so they can be stored in an `order_events` collection:

```json
{
  "orderId": "O-100",
  "eventId": "E-921",
  "occurredAt": "2026-11-20T07:03:00Z",
  "type": "PAYMENT_CONFIRMED",
  "details": {"provider": "sample"}
}
```

Querying history uses an appropriate index, for example `{ orderId: 1, occurredAt: -1 }`. When paginating, there should be a stable tie-breaker key such as `eventId` if multiple events share the same timestamp. A document has a 16 MiB BSON size limit in MongoDB, but the decision to split arrays must also consider update overhead, hot writes, and latency well before hitting that limit.

### Atomic Writes and Concurrent Updates

MongoDB guarantees that updating **a single document** is atomic. When two requests modify the status concurrently, optimistic locking can be implemented using the `version` field:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public class OrderStatusRepository {
    private final MongoCollection<Document> orders;

    public OrderStatusRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public boolean changeStatus(
            String tenantId, String orderId, long expectedVersion, String newStatus) {
        UpdateResult result = orders.updateOne(
            and(eq("_id", orderId),
                eq("tenantId", tenantId),
                eq("version", expectedVersion)),
            combine(set("status", newStatus), inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
```

With `version` having a consistent numeric type and every change checking the version, only one request with the expected version succeeds. When `false` is returned, the business layer needs to re-read the state and decide whether to retry or report a conflict. If there are state transition rules (for example, `PAID` cannot revert to `CREATED`), those rules must be checked beforehand and in the appropriate write condition; merely incrementing `version` does not automatically enforce all invariants.

If a business operation updates both **the order and inventory** simultaneously, that is an invariant crossing a single-document boundary. Multi-document transactions can be considered when both reside in MongoDB and atomicity is genuinely required, or a reservation/ordering workflow with intermediate states and compensating actions can be designed. Single-document atomicity of an order does not extend to Redis, Cassandra, or other services.

### Read Model for the Order List

`GET /customers/{id}/orders` typically needs only `orderId`, `createdAt`, `status`, `totalVnd`. There are two approaches:

- **Query the `orders` collection directly:** use an index on `tenantId, customerId, createdAt`, apply projection and cursor pagination. Simple when performance meets requirements.
- **Maintain a separate read model table/collection:** store one order summary row per customer and date to optimize heavy read loads or specialized UIs. This is derived data that requires synchronization, recovery, and refresh lag measurement.

Do not create a second read model before queries or SLOs prove its benefit.

## 4. Redis: Grouping by Session or Shopping Cart Key

In a key–value store, "together" usually means fields retrieved/modified via **one key** or a specifically designed group of atomic commands. For a shopping cart:

```text
Key: cart:{C-7}
Type: hash
Fields:
  BOOK-1 -> 2
  PEN-4  -> 5
TTL: 30 minutes from last activity according to session policy
```

When the application mostly needs the entire cart, a Redis hash is often more convenient than numerous keys per product. `HGETALL cart:{C-7}` reads the cart contents; `HINCRBY cart:{C-7} BOOK-1 1` increments the quantity of an item in a single atomic command. However, if a cart has tens of thousands of fields, `HGETALL` returns everything and can incur high network cost; the number of line items must be bounded by business rules and large-key behavior analyzed.

TTL applies to the cart **key**, not automatically per individual field in this illustrative model. Both incrementing quantity and extending TTL via two independent commands does not guarantee atomicity of *both operations together*. If that requirement matters, use a Lua script or appropriate transaction mechanism, along with retry and error-handling evaluation. With Redis Cluster, multi-key operations must follow hash slot rules; the `{C-7}` syntax in the example creates a hash tag useful when related keys must reside in the same slot.

Redis is well suited for fast key-based access or short-lived data, yet a cart can be lost due to expiry/eviction or durability configuration. If the application treats the cart as critical data that must be recovered, an authoritative data source and persistence strategy must be defined. Product prices and inventory must be re-verified at checkout; the cart stores purchase intent, not final pricing or sellability.

### When Not to Group Many Things Under One Key?

Do not pack all carts of a tenant into `carts:{tenantId}` just to read a large set quickly: the key becomes too hot, per-customer TTL is hard to set, and update operations contend with one another. It is better to scope keys per customer's cart. Nor should a single shared counter be used if write load exceeds a single key's capacity; in that case, sharding or an aggregation design must be considered.

## 5. Cassandra: The Access Unit Is a Query-Driven Partition

Cassandra organizes rows by **partition key** and **clustering columns**. Rows that need to be read in the same query should usually reside in a small number of partitions of controlled size; this is a locality and performance decision, not a general ACID transaction guarantee across all rows.

Suppose the primary requirement is "list a customer's orders within a month, newest first." A read table can be built:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Here, the partition key consists of `tenant_id, customer_id, month_bucket`; each partition holds one customer's orders for one month. `created_at` is a clustering column enabling time-range queries and pre-sorting within the partition; `order_id` acts as a tie-breaker when multiple orders share the same timestamp.

A corresponding query:

```sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?;
```

If a customer has an extremely high number of orders, a monthly partition can still grow large or hot; P95/P99 partition sizes must be measured and buckets can be narrowed to daily or additional distribution applied. In exchange, reading across multiple days/months requires querying multiple partitions and merging results. No single bucket size is optimal for every workload.

Full order data can live in an `orders_by_id` table keyed by `tenant_id, order_id`. **Duplicating writes** of `status` and `total_vnd` into the customer-list table is a choice to optimize queries, but it obligates the application to have an update and reconciliation mechanism across both tables. `BATCH` does not turn multi-partition writes into an isolated relational-style transaction; Cassandra has specific consistency and conditional-update limits that must be evaluated for the version in use.

### Java Must Query Using the Partition Key Properly

With the Cassandra Java Driver, repositories should explicitly express the partition and time range rather than exposing an API that scans all orders:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.time.Instant;

public final class CustomerOrderFeed {
    private final CqlSession session;
    private final PreparedStatement byCustomerMonth;

    public CustomerOrderFeed(CqlSession session) {
        this.session = session;
        this.byCustomerMonth = session.prepare(
            "SELECT order_id, created_at, status, total_vnd " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id=? AND customer_id=? AND month_bucket=? " +
            "AND created_at>=? AND created_at<?"
        );
    }

    public ResultSet load(
            String tenantId, String customerId, String monthBucket,
            Instant fromInclusive, Instant toExclusive) {
        return session.execute(byCustomerMonth.bind(
            tenantId, customerId, monthBucket, fromInclusive, toExclusive
        ));
    }
}
```

This snippet illustrates using a prepared statement for one bucket; a real system must configure `CqlSession`, timeouts, retries, paging, and data mapping. Do not silently allow an API to request an entire year and scan an unbounded number of partitions. Maximum bucket counts or service-layer pagination must be defined.

## 6. Neo4j: Accessing a Connected Subgraph

With a graph database, the read unit is usually a **subgraph**: starting from a quickly locatable node, traversing relationships, and retrieving the needed properties. There is no need to embed all relationships into one object or store the entire network as one giant JSON document.

For example, an application recommending products based on the interests of followed users:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
MATCH (friend)-[:LIKES]->(product:Product)
RETURN product.id AS productId, count(*) AS score
ORDER BY score DESC, productId
LIMIT 20
```

Before running at scale, there should be a constraint/index locating `User.id`, checks on node degrees, and execution plan analysis. Two-hop graph traversal can be efficient when the number of relationships per hop is controlled. If an account follows millions of users or a product has an excessive number of relationships, the query may still have to expand millions of edges.

When creating a relationship with accompanying business rules, use a Neo4j transaction to update the required nodes/relationships. Neo4j supports in-database transactions; however, that transaction does not simultaneously update MongoDB or Redis. To prevent duplicate nodes under concurrent requests, proper unique keys matching identifiers and appropriate `MERGE` operations are needed; if **no duplicate edges** are required under high contention, appropriate conditions/constraints must be designed instead of assuming every `MERGE` resolves races on its own.

Graphs shine when the primary operation is multi-hop relationship traversal. For an API like `GET /orders/{id}` that only fetches a single record by ID, a simple document structure may be more suitable.

## 7. Co-Reading and Co-Writing Pull in Different Directions

Consider three co-occurring needs:

1. Checkout needs to finalize `Order` and its `OrderLine` items as a consistent aggregate.
2. The account screen needs to quickly read a list of orders without needing line-item details.
3. Customer support needs to view status change history, which may contain very many events.

Do not cram the entire customer, all orders, and all events into one document or one key because of these three screens. The design can separate them as follows:

```text
                         +-----------------------+
POST /orders ----------> | Source order          |
                         | Order + items         |
                         +-----------+-----------+
                                     |
                         Events with ID/version
                                     |
                       +-------------+--------------+
                       |                            |
                       v                            v
             +------------------+         +-------------------+
GET /customers/{id}/orders     |         | Event history     |
             | Order read model |         | By orderId/time   |
             +------------------+         +-------------------+
```

In the diagram, each branch is **an access decision**: the write model upholds invariants; the read model can reflect results within an acceptable lag; event history supports sequential queries. This is only an example architecture and does not mandate three different database engines. The read model and history can live in the same database as the order if requirements are met.

### When Data Must Be Duplicated, Synchronization Must Be Specified

A business command might write an order successfully yet fail when updating a read model. To avoid losing update events:

- Write the order and an **outbox** message in the same source-store transaction when supported, then dispatch the message to read-model processors; or use CDC with equivalent guarantees.
- Attach `eventId`, `aggregateId`, and `version`; consumers deduplicate idempotently and reject out-of-order version regressions.
- Allow replay from the event source, have reconciliation tooling comparing source state against projections, and measure update lag.
- Make consistency behavior explicit in the API: return the newly written state directly from the source store or inform the client when the list view has not caught up yet.

If an operation strictly requires seeing fully synchronized data across multiple entities, evaluate transactions within **one** system before splitting across multiple stores; "eventual consistency" does not solve immediate atomicity requirements.

### Notes When a Java Application Calls Multiple Stores

Sample interfaces illustrating the separation between write model and read model:

```java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface OrderStore {
    Optional<OrderSnapshot> get(String tenantId, String orderId);
    boolean changeStatus(
        String tenantId, String orderId, long expectedVersion, String nextStatus);
}

public interface CustomerOrderQueries {
    List<OrderSummary> recentOrders(
        String tenantId, String customerId, Instant before, int limit);
}

record OrderSnapshot(String id, long version, String status, long totalVnd) {}
record OrderSummary(String id, Instant createdAt, String status, long totalVnd) {}
```

The application layer can use the MongoDB Java Driver to implement `OrderStore`, the Cassandra Driver for a read table, a Redis client for caching, or the Neo4j Java Driver for graph queries. These interfaces illustrate **access intent**; they do not imply deploying all four technologies. Driver choice depends on the selected engine, sync/async needs, connection pooling, timeouts, and query requirements.

For write operations, only retry automatically when idempotency and connection-loss effects are clearly understood. A timeout **does not prove** a transaction failed: the server may have already written successfully. Use request identifiers, version checks, and state re-reads before replaying a side-effecting command.

## 8. Choices That Commonly Cause Problems

| Common Pitfall | Problem at Scale | How to Evaluate/Fix |
| --- | --- | --- |
| Embedding all comments in a ticket document | Record keeps growing, overlapping updates, reading one ticket loads huge history | Keep current info in ticket; paginate comments/events separately |
| One Redis key storing all carts of a tenant | Hot key, no per-cart TTL, one customer's operation affects all | Scope key by `customerId` and bound cart size |
| Partitioning Cassandra by `tenantId` for all events | Large tenants create giant partitions and concentrated load peaks | Add entity and time buckets matching queries |
| Using one Cassandra table for every lookup type | Queries missing partition key, relying on expensive scan/filter | Design tables per primary query, use read models when needed |
| Using a graph for ID-only reads | Does not leverage relationship queries, adds operational overhead | Choose document/key–value if better suited to workload |
| Replicating state across stores while ignoring retries | Screens show conflicting states, events processed twice/out of order | Outbox/CDC, IDs and versions, reconciliation |
| Fetching all records to filter in Java | Latency, bandwidth, and memory pressure grow with total data | Push filtering and pagination into keys/indexes/queries |

No approach eliminates all costs. Embedding makes fetching a whole unit faster, but can increase size and write contention. Separating data keeps each piece small, but increases round trips or requires application-side joins. Replicating for reads optimizes queries, but requires synchronization, replay, and lag observability.

## 9. How to Verify Chosen Boundaries

A proposed design should be tested with representative data and queries:

1. **Build an access matrix:** list the most critical APIs and tabulate access keys, read sets, write sets, consistency, fan-out, and SLAs/SLOs.
2. **Create tail-heavy test data:** normal orders, multi-item orders, high-volume customers, tickets with tens of thousands of comments, hot keys, high-degree nodes.
3. **Implement a full read/write path:** use the real Java driver, along with real indexes, partition keys, transactions/conditional updates, and serialization.
4. **Measure under concurrent load:** round-trip counts, bytes/query, P95/P99 latency, throughput, error counts, contended operations, and over-fetched data.
5. **Inject deliberate failures:** post-write timeouts, duplicate event delivery to consumers, lagging read models, node loss, out-of-order commands. Record results and recovery behavior.
6. **Check growth:** measure sizes of documents, Redis keys, Cassandra partitions, and graph fan-out across 6–12 month horizons and traffic growth scenarios.
7. **Document decisions:** describe boundaries, rationale, optimized operations, penalized queries, invariants, and scaling plans.

Useful indicators:

- How many queries and how many bytes from the database does a typical `GET /orders/{id}` require?
- Can an order status update cause conflicts when two requests run concurrently?
- Is the customer's order list paginated via an index/bucket, or is it scanning everything?
- How many times larger is the largest array/partition/key than P50, and does it continue growing with data age?
- When the read model lags by 30 seconds, do the UI and business workflow behave in a defined manner?

Do not invent a universal "how many KB is good" threshold for all systems. Product limits are hard constraints; operational limits must derive from benchmarks, SLOs, and actual costs.

## 10. Case Study Exercise

A customer support system written in Java has:

- `GET /tickets/{id}`: reads title, assignee, status, priority, and the 10 most recent comments.
- `POST /tickets/{id}/comments`: adds a comment; some tickets accumulate 100,000 comments.
- `PATCH /tickets/{id}/assign`: changes assignee; two concurrent updates must not silently overwrite each other.
- `GET /agents/{id}/tickets`: lists tickets currently assigned to an agent, filtered by status and sorted by update time.

**Requirements:** propose data boundaries for tickets, comments, and the agent's list; identify which invariants require atomicity; compare MongoDB and Cassandra options for each query; explain how the application handles failures when updating the list view.

**Reference solution:**

1. Keep `ticket` as the current-state aggregate (ID, title, status, assignee, `version`, `updatedAt`). Do not embed all 100,000 comments into one document. Store comments as separate records, queried by `ticketId + createdAt + commentId`, reading a page of the 10 newest comments. If `POST comment` must simultaneously increment a comment counter, determine whether the counter needs immediate strict accuracy or can be updated as derived data.
2. Use conditional updates on `version` when changing assignee to prevent lost updates. The business boundary must uphold the invariant "a ticket has one current assignee"; the agent's list view is a secondary view that can update asynchronously if the system accepts it.
3. With MongoDB, use `tickets` and `ticket_comments` collections, an index on comments `(ticketId, createdAt)`, and an index for listing tickets by assignee/status/timestamp. With Cassandra, design a comment table keyed by `ticketId` + time bucket, and a summary table keyed by `agentId` + bucket/query attributes; check for hot partitions and status/assignee update needs (since wide-column stores optimize different write/read patterns than conditional updates).
4. If maintaining `tickets_by_agent` separately, emit assignee/version change events from the authoritative source; an idempotent consumer deletes/marks the old entry and inserts the new one, with recovery when a step fails. Measure sync lag and maintain a reconciliation process. Do not let the read model decide ticket ownership when it has not caught up with the source.

**Key takeaway:** keep together fields that must frequently be read or changed as a single unit **while size and load remain controlled**. For unbounded data, differently oriented queries, or differing consistency requirements, split into appropriate units and explicitly design how they coordinate.
