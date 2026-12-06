# Distinguishing Source of Truth, Cache, and Derived Data

## 1. Why Must Data Roles Be Distinguished?

A Java application may store the same piece of information in multiple systems: MongoDB holds orders, Redis speeds up order lookups, Cassandra serves purchase history per customer, and Neo4j supports analyzing relationships between customers and products. Even though the records look similar, **they do not have the same authority and are not updated in the same way**.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we explore how Java accesses NoSQL across document, key-value, wide-column, and graph models; choose drivers and design reads/writes with MongoDB, Redis, Cassandra, and Neo4j; and examine indexing, consistency, transactions, scalability, and error handling. Before choosing an API or database, one question must be answered: *If two places store the same information yet disagree, which one decides the true value?*

After this lesson, you can:

- Identify the **source of truth**, **cache**, and **derived data** (materialized view) by business responsibility.
- Design flows for reading, writing, refreshing, invalidating, and rebuilding data when a system fails.
- Explain why writing the same data to multiple databases does not automatically create cross-database consistency or transactions.
- Choose how to combine MongoDB, Redis, Cassandra, and Neo4j based on queries, data freshness, and recovery requirements.

## 2. Three Core Roles

### 2.1. Source of Truth: The Authoritative Store

The **source of truth** is the place designated by the system as having authority to confirm the state of a dataset or business event. Valid creations, modifications, and cancellations must be recorded here; remaining copies are reconciled against or rebuilt from here.

For example: in an ordering service, the `orders` collection in MongoDB is the authoritative source for `orderId`, order status, amount, and change version. If Redis reports `PENDING` while MongoDB has already recorded `PAID`, business logic must act on `PAID` from the source of truth.

A source of truth needs a clear contract:

- **Ownership scope:** who is allowed to update which data types, under which business rules.
- **Durability and recovery:** backups, restoration, replication, data loss bounds, and change history if needed.
- **Concurrency control:** using transactions, optimistic locking, and request/idempotency keys when concurrent updates occur.
- **Read contract:** which operations must read directly from the authoritative source, especially payment decisions or access permission changes.

“Source of truth” is a **role per data scope**, not a product name. Cassandra can be the source of truth for telemetry data; Neo4j can be the source of truth for user-edited relationships; Redis can hold short-lived session state if the design accepts Redis durability characteristics. An organization can have multiple sources of truth for **different datasets**. What must be avoided is two independent places both claiming authority to mutate *the exact same fact* without conflict resolution rules.

### 2.2. Cache: A Copy for Fast Access

A **cache** holds a disposable, reloadable copy to reduce latency, reduce queries against the source of truth, or save computation cost. Caches typically have a TTL (time to live), eviction policies under memory pressure, and can lose data on restart.

For example: key `order:v1:O-108` in Redis holds the JSON of order O-108 fetched from MongoDB for 60 seconds. When the cache entry is deleted or expires, the service fetches it again from MongoDB. If Redis goes down while MongoDB remains available, the application *can* continue serving through the source of truth, provided timeouts and load fallback have been properly designed.

A cache answers **“Where can I fetch this value faster?”**, not whether business state is valid or invalid. Cached values risk becoming stale right after the source changes. TTL only bounds the lifetime of *a single cache entry*; it does not guarantee every read sees the latest state.

### 2.3. Derived Data: A Model Built from Other Data

**Derived data** is the result of transforming, combining, aggregating, or reorganizing source data to serve a different query pattern from the original write model. It may be persisted durably with its own indexes, yet **its values must be explainable or rebuildable from the authoritative source and transformation rules**.

Examples:

- MongoDB stores orders by `orderId`; Cassandra stores an `orders_by_customer` table keyed by `customerId` and order timestamp for fast purchase-history listing.
- From orders and products, the system creates `(:Customer)-[:BOUGHT]->(:Product)` edges in Neo4j for graph queries.
- A pipeline computes `totalSpentLast30Days` from transactions for reporting.

Merely “putting data into a second database” does not create useful derived data. The distinction lies in **data creation rules, query purpose, update responsibility, and rebuildability**. Derived data is sometimes cached further; for example, an aggregated leaderboard is placed in Redis to return faster.

### 2.4. Comparison Table

| Criterion | Source of Truth | Cache | Derived Data |
|---|---|---|---|
| Purpose | Establish business truth | Reduce latency and read load | Serve a different query, analytics, or aggregation model |
| Update source | Validated business commands | Reads from source or computed results | Events, CDC, batch jobs, or computations from source |
| Authority on mismatch | Authoritative within ownership scope | None; must refresh or invalidate | None; must reconcile with source and transformation |
| Can data be lost? | Must meet committed loss/recovery requirements | Normally disposable and reloadable | Rebuildable **if** required source and history still exist |
| Freshness | Follows store consistency and read mode | May be stale until refresh/expiration | May lag behind update pipeline |
| Incident handling | Restore source, protect integrity | Bypass cache, reload, shed load | Backfill, replay, or rebuild projection |
| Example | MongoDB `orders` | Redis `order:v1:<id>` | Cassandra `orders_by_customer`, Neo4j purchase graph |

> **Identification rule:** Ask “If this store were wiped completely, could the exact information be recovered from elsewhere?”. If *no*, it likely holds the source of truth or part of it. If *yes*, ask next whether the data is just a copy for fast reads (cache) or transformed to serve a new query (derived). Consider source history as well, not only current state.

## 3. Running Example: An Order System

Suppose the requirements are:

1. Look up an order by ID, prioritizing fast response.
2. Update status `PENDING → PAID → SHIPPED` according to business rules.
3. Display the most recent orders by customer.
4. Query customers who bought the same product group for recommendations.

Illustrative design:

| Store | Model | Role in Example | Java Access Path |
|---|---|---|---|
| MongoDB, `orders` | Document | Source of truth for orders, status, and version | MongoDB Java Driver; `_id` queries, conditional updates, and transactions |
| Redis, `order:v1:{id}` | Key-value | Cache for order details by ID, short TTL | Jedis or Lettuce; `GET`, `SET EX`, `DEL` |
| Cassandra, `orders_by_customer` | Wide-column | Customer order history projection, sorted by time | Cassandra Java Driver; queries by partition key |
| Neo4j, `Customer-BOUGHT-Product` | Graph | Purchase relationship projection for path/relationship queries | Neo4j Java Driver; Cypher queries |

~~~mermaid
flowchart TD
    UI["Java application / API"]
    REDIS["Redis: cache order:v1:{id}"]
    MONGO["MongoDB: orders + outbox (authoritative source)"]
    RELAY["Outbox relay / CDC consumer"]
    CASS["Cassandra: orders_by_customer"]
    NEO["Neo4j: purchase relationships"]
    UI -->|"Fast read: try GET"| REDIS
    UI -->|"Cache miss: read; business command: write"| MONGO
    MONGO -->|"Committed events"| RELAY
    RELAY -->|"Upsert projection"| CASS
    RELAY -->|"Upsert relationship"| NEO
    UI -.->|"After successful write: best-effort DEL"| REDIS
    UI -->|"List queries"| CASS
    UI -->|"Relationship queries"| NEO
~~~

Here, we **choose** MongoDB as the order source of truth because we need per-document updates, version conditions, and multi-document transactions when required. That is an architectural choice for this example, not a mandatory property of all NoSQL systems. Cassandra and Neo4j provide suitable query paths, while Redis absorbs repeated reads.

**Note on indexes:** the `_id` index or query-supporting indexes in MongoDB are structures managed by the database alongside the source data itself. They are not equivalent to an application-maintained business projection in Cassandra. Projections have independent schemas, lag, operational procedures, and recovery mechanisms.

## 4. Timeline of Reads, Writes, and Synchronization

### 4.1. Reading via Cache-Aside

With *cache-aside* (lazy loading), the application coordinates reads:

1. Receive `GET /orders/O-108`; check `order:v1:O-108` in Redis.
2. On a cache hit and if the API permits that freshness level, return the result.
3. On a cache miss or Redis error, read the document from MongoDB.
4. If MongoDB returns a valid order, write to cache with TTL and return the data.
5. If MongoDB has no order, return `404`; negative caching for a very short duration is possible if acceptable to the design, though care is needed if a new order may be created immediately.

Illustrative Java code with MongoDB Java Driver and Jedis (driver objects are initialized and lifecycle-managed in the configuration layer):

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import redis.clients.jedis.JedisPooled;
import redis.clients.jedis.exceptions.JedisException;

import java.util.Optional;
import java.util.logging.Logger;

import static com.mongodb.client.model.Filters.eq;

public final class OrderReader {
    private static final Logger LOG = Logger.getLogger(OrderReader.class.getName());
    private final MongoCollection<Document> orders;
    private final JedisPooled redis;

    public OrderReader(MongoCollection<Document> orders, JedisPooled redis) {
        this.orders = orders;
        this.redis = redis;
    }

    public Optional<Document> findById(String orderId) {
        String key = "order:v1:" + orderId;

        try {
            String cached = redis.get(key);
            if (cached != null) {
                return Optional.of(Document.parse(cached));
            }
        } catch (JedisException ex) {
            LOG.warning("Redis unavailable; read from MongoDB");
        }

        // Query authoritative source. MongoDB errors must be surfaced to the API layer.
        Document order = orders.find(eq("_id", orderId)).first();
        if (order == null) {
            return Optional.empty();
        }

        try {
            redis.setex(key, 60, order.toJson()); // 60s TTL, illustrative only
        } catch (JedisException ex) {
            LOG.warning("Redis unavailable; response still uses MongoDB");
        }
        return Optional.of(order);
    }
}
~~~

This snippet is intentionally minimal: it omits policies for sensitive data, cache size limits, serialization versioning, timeouts, circuit breakers, or mitigation against concurrent cache misses (*cache stampede*). In real deployments, configure these explicitly. The 60-second lifetime is only an example, not a consistency guarantee.

### 4.2. Writing to the Source of Truth, Then Updating Replicas

Recommended sequence for the business command `markPaid(orderId)`:

1. Verify authorization, valid state, and idempotency request key.
2. Write the change to MongoDB using a status/version condition to prevent overwriting concurrent updates.
3. Write an **outbox record** in the same MongoDB transaction when it is necessary to guarantee the event will be published to projections. Confirm success only after the transaction commits.
4. After commit, attempt to delete the corresponding Redis cache key. If deletion fails, log the error for retry/alerting and rely on TTL as an additional safeguard.
5. A worker relays events from the outbox, updates Cassandra and Neo4j, and records progress after required targets succeed.

~~~text
MongoDB transaction:
    UPDATE orders
       SET status = "PAID", version = version + 1
     WHERE _id = "O-108" AND version = expectedVersion
    ASSERT matchedCount == 1
    INSERT outbox(eventId, orderId, newVersion, type = "OrderPaid")
COMMIT

try Redis.DEL("order:v1:O-108")   // post-commit, not part of the transaction

Outbox worker:
    read OrderPaid(eventId, orderId, newVersion)
    update/insert orders_by_customer in Cassandra
    update related relationships in Neo4j (if affected by event)
    save checkpoint; retry safely on error
~~~

This is **pseudocode illustrating the processing contract**, not a shared ACID transaction across MongoDB, Redis, Cassandra, and Neo4j. In MongoDB, multi-document transactions require a deployment configuration that supports transactions; if updating only a single document, the single-document update itself is already atomic at the document level. Using an outbox requires stable event IDs, an event relay mechanism, checkpoint storage, and replay handling.

Why not update MongoDB and then write directly to Cassandra and Redis in the same request? Because the request can fail after one system has committed. Without an explicitly designed distributed workflow, the application could return an error even though MongoDB changed, or return success while projections remain stale. **Transactional outbox** closes the gap of “data committed but event-to-publish not recorded”; it does not make every projection update instantaneously.

### 4.3. Where Does Lag Appear?

| Time | MongoDB (source) | Redis (cache) | Cassandra / Neo4j (derived) |
|---|---|---|---|
| `t0` | `PENDING` | May hold `PENDING` | Data associated with `PENDING` |
| `t1`: commit `PAID` | `PAID` | May still hold `PENDING` | May still be old state |
| `t2`: cache delete succeeds | `PAID` | Miss; next read loads from source | May still be old state |
| `t3`: worker processes event | `PAID` | Eventually holds `PAID` | Updated to new projection |

The interval `t1 → t2` creates cache staleness. The interval `t1 → t3` creates **projection lag**. If an API requires “after paying, the latest state must be visible immediately”, you can read directly from the source of truth on the confirmation step, or implement synchronization/waiting for the projection to reach the expected version with a clear timeout. Never promise *read-your-writes* via asynchronously updated projections without an explicit mechanism.

## 5. Consistency Traps to Recognize

### 5.1. TTL and Cache Deletion Do Not Eliminate Every Race Condition

Consider this scenario:

1. Request A gets a cache miss and reads `PENDING` from MongoDB.
2. Request B commits `PAID` and deletes the Redis key.
3. Request A finishes reading and writes `PENDING` back into Redis.

Result: the cache still holds the stale value **even after deletion ran**. TTL limits the lifetime of stale entries but does not completely eliminate the race. For sensitive cases, consider reading directly from the source of truth, including version numbers in cached values, applying conditional updates, or designing stricter invalidation/synchronization flows. Always evaluate the exact staleness window the business can tolerate.

Some common caching strategies:

| Strategy | How It Works | Points of Attention |
|---|---|---|
| Cache-aside | App reads cache; on miss, reads source and populates cache | Simple to implement; must handle invalidation actively and mitigate cache stampedes |
| Write-through | Every write goes through a layer updating cache/source | Must design ordering and failure outcomes; does not implicitly create a cross-store transaction |
| Write-behind | Writes go to cache/queue first and flush to source later | Risk of data loss or reordering if cache/queue lacks durability; use only when that risk is acceptable |
| TTL / refresh-ahead | Expire or refresh before expiration | May serve stale entries; must balance refresh load against freshness |

Caching helps most when repeated read ratios are high, data is regenerable, and the staleness window is well-defined. A high cache hit rate does not prove data correctness; also measure update lag, stale-read occurrences, and business impact.

### 5.2. Duplicate, Late, or Out-of-Order Events

Workers updating derived data typically operate with *at-least-once* delivery: an event may be redelivered after timeouts, retries, or failovers. Two events `OrderPaid(version=8)` and `OrderCancelled(version=9)` can also arrive at a consumer out of order. Unconditional updates would cause derived data to regress to an older version.

Mitigations:

- Every event carries `eventId`, `aggregateId`, and `version` or a meaningful per-aggregate sequence.
- Idempotent consumers: processing the same event again does not create duplicate orders/edges or double-count revenue.
- Projections apply an event only when the version is valid; define rules for missing-sequence gaps and out-of-order events. In some models, re-reading source state is necessary to rebuild the projection.
- Persist checkpoints and manage dead-letter/retry queues; size event retention long enough for recovery.

For example, with Cassandra, design tables around queries (`customerId` as partition key, timestamp/order ID for clustering) and determine how to control versions when the same row is updated multiple times. A plain `INSERT`/upsert **does not automatically guard against overwrites by older events**; conditional writes or an appropriate ordering check are required. With Neo4j, `MERGE` helps avoid duplicate relationships when schemas/constraints are properly designed, yet does not stop an older event from overwriting newer properties.

### 5.3. Not Every Copy Is Rebuildable

A projection built from `OrderPaid` events can be rebuilt if the system still retains source snapshots and sufficient change history. If events have been purged, source data lacks historical fields, or calculations depended on external data no longer stored, “rebuilding from current state” may yield different results from the original.

Therefore, define **what source it can be rebuilt from, as of what point in time, and with which logic version**, along with retention, snapshots, backups, and tested recovery drills.

## 6. Choosing Databases by Role Rather Than Fixing One Role per Database

### MongoDB: Documents and Entity-Level Updates

Fits when an entity has document structure and needs access by ID or attribute predicates. In our example, `orders` is the source of truth. Indexes can support business queries; conditional updates and `version` prevent lost updates. Critical operations require checking write concern, read concern, read node selection, and the application's consistency contract.

MongoDB can also hold only **derived data** (e.g., a `daily_sales_summary` collection). The role is dictated by the update source and ownership.

### Redis: Low-Latency Key-Value

Redis often serves as a cache for documents, rate-limit keys, or temporary data. Use key namespaces/versions, appropriate TTLs, size bounds, timeouts, and miss strategies. Redis persistence and replication depend on configuration; never assume Redis data is durable by default.

If Redis is chosen as the **source of truth** for a data type (such as short-lived session state), define the acceptable data-loss tolerance, restart/failover behavior, and whether backups are needed. “Using Redis” does not mean “cache-only”.

### Cassandra: Wide-Column for Query-Driven Partitioning

Cassandra suits high-volume distributed data, queries known upfront by partition key, and high write throughput. In our example, `orders_by_customer` is a projection updated from MongoDB. Design partition keys, clustering columns, partition sizes, and TTLs strictly around queries; do not lift-and-shift a MongoDB collection structure expecting ad-hoc queries.

Cassandra can also **be the source of truth** for device/telemetry events if the application writes directly to it. Read/write consistency depends on replication factor, consistency level, failure model, and write design; do not assume global ACID transactions like a traditional relational system.

### Neo4j: Relationship Modeling and Graph Queries

Neo4j fits when the core model revolves around nodes, edges, and paths: users, products, dependencies, multi-level access permissions. In our example, purchase relationships are built from order data. Design constraints/uniqueness and retry-safe relationship creation/update operations.

Conversely, if a product lets admins **edit relationships directly** in Neo4j and Neo4j is designated as the authoritative store, those relationships themselves are source-of-truth data. They must not be blindly overwritten by another projection.

## 7. Making Design Decisions Around Consistency and Recovery

Before storing a dataset, answer in order:

1. **Who is allowed to mutate it?** Name one authoritative source per entity/field; specify coordination when multiple services participate.
2. **Which queries must be optimized?** By ID, by customer and time, by graph relationships, or by aggregated statistics? Only then choose document, key-value, wide-column, or graph.
3. **How much staleness is acceptable?** For example, a recommendation list may lag by seconds, whereas “paid enough to ship” must check the confirmed source. These numbers must be decided by the business and measured.
4. **What happens if a copy disappears?** Reload cache, replay outbox, rebuild projection from snapshot, or restore backup? If there is no answer, do not treat the copy as disposable.
5. **What if the network partitions or a store goes down?** Define timeouts, bounded retries, idempotency, and error responses or conditional stale-data fallback.

Illustrative decision table:

| Need | Suggested Access Path | Why |
|---|---|---|
| Confirm an order was just paid | MongoDB `orders` by ID, with needed consistency level | Business decision relies on authoritative source |
| View frequently read order details | Redis cache-aside → MongoDB on miss | Reduces latency and load; accepts/bounds staleness |
| Fetch customer's 50 latest orders | Cassandra `orders_by_customer` | Optimized for partition/clustering queries, tolerates bounded projection lag |
| Find customers who bought related products | Neo4j projection | Optimized for graph queries; handles lagging data |
| Read loyalty point balance to deduct points | Source of truth with concurrency control | Prevents overwrites and double-spending; cache is advisory unless tightly synchronized |

**Security and data deletion** are also part of the design: requests to delete/modify personal data at the source of truth must propagate to related caches and projections. TTL expiration does not replace deletion policies; access control, encryption, retention limits, and masking of sensitive fields must apply at every store.

## 8. Real-World Incidents and Verification

| Incident | Desired Behavior | What to Monitor |
|---|---|---|
| Redis times out or is flushed | Read from source if capacity permits; bound concurrency and timeouts to avoid cascading overload | Cache hit/miss, Redis call latency, increased load on MongoDB |
| MongoDB unavailable | Operations needing fresh truth must fail appropriately; serve stale cache only if API and business explicitly allow | Read/write error rate, replication/availability, recovery time |
| Consumer updating Cassandra/Neo4j stops | Retain events for catch-up processing; do not advance checkpoint past unprocessed events per contract | Outbox backlog, oldest event age, projection lag, retry errors |
| Events delivered twice or out of order | Idempotent consumers, version checks, rebuild mechanism | Duplicate event count, version conflicts, dead-letter queue |
| Projection model needs changes | Create new schema, safe snapshot + replay/catch-up, compare, and gradually shift queries | Backfill progress, source-vs-projection diff, sync lag |

Minimum test scenarios for the example design:

1. **Cache hit/miss:** create an order in MongoDB; query first from source, subsequent read from Redis; delete key and verify result remains accurate.
2. **Concurrent updates:** send two status-change requests with the same `expectedVersion`; only one succeeds and the other receives a conflict or is intentionally handled.
3. **Cache failure:** stop Redis; verify MongoDB read path works and cache errors do not break order-write transactions.
4. **Consumer failure and retry:** stop consumer, emit events, restart; verify projection converges to source without duplicating data on replay.
5. **Race and out-of-order:** deliberately trigger a stale read writing cache after source changes; emit version 9 before version 8; verify staleness/version policy handles both properly.
6. **Rebuild:** wipe the test projection environment and reload from source snapshot/history; reconcile counts, versions, and key fields.

Cache hit rate or average latency cannot be the sole metrics. With polyglot NoSQL systems, add **data freshness**, **sync lag**, **reconciliation discrepancy**, **recoverability**, and **failed-retry counts**.

## 9. Self-Check

**Scenario A.** Redis holds `inventory:SKU-42 = 5`, while the authoritative store records stock `3`. May we rely on Redis to accept a purchase of 5 items?

**Answer:** No, if Redis is only a cache and this operation must prevent overselling. You must check and reserve/deduct stock at the authoritative source with concurrency control per the business contract.

**Scenario B.** Cassandra stores an orders-by-customer table updated from MongoDB events. Cassandra contains complete data and has replication. Does it become the source of truth?

**Answer:** Not merely because it holds complete data or has replication. In this architecture, business commands write to MongoDB, while Cassandra is rebuilt from events and has no independent authority to decide order state.

**Scenario C.** Redis stores a leaderboard computed from Cassandra, while Cassandra is populated from MongoDB transactions. Which category does Redis belong to?

**Answer:** With respect to origin, the leaderboard is **derived data**. Redis acts as a **cache** for that derived result. The two terms describe different dimensions, so both can be true simultaneously.

**Scenario D.** Cache was deleted immediately after updating MongoDB; will every subsequent read see the new state?

**Answer:** Not necessarily. An in-flight request reading the old value might repopulate the cache after deletion; a read replica may lag; an asynchronous projection may not have finished processing. Design according to the consistency level the API actually promises.

## 10. Takeaways

- The **source of truth** defines truth within its ownership scope and must have appropriate update and recovery procedures.
- A **cache** accelerates access using refreshable copies, yet must account for stale data, cache misses, eviction, and race conditions.
- **Derived data** optimizes new queries by transforming/aggregating data; it requires pipelines, idempotency, version control, and rebuildability.
- **MongoDB, Redis, Cassandra, and Neo4j are technologies; “source of truth”, “cache”, and “derived” are architectural roles**. Roles are determined by data ownership contracts and update flows.
- When combining multiple stores, design from the question **“Which data is authoritative, how is it synchronized, how stale can it be, and how is it recovered?”** before selecting drivers, indexes, and optimization techniques.
