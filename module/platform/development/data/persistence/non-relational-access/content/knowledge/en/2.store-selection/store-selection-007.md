# When to Use Multiple Store Types and the Cost of Data Coordination

## 1. Context: One Application, Multiple Access Needs

In a Java application, selecting a data store is not just comparing Redis, MongoDB, Cassandra, and Neo4j and picking the "fastest" product. A single feature often has multiple read/write paths with distinct traits: transactional data needs accuracy, cached data needs fast responses, event streams grow continuously, and entity relationships require multi-hop traversal.

**Polyglot persistence** is the deliberate use of multiple storage models/stores, each serving a well-defined set of needs. This can improve performance or simplify certain queries, while simultaneously introducing costs for replication, synchronization, observability, debugging, and preserving data correctness.

This lesson centers on one practical question:

> **When are the benefits of adding a new data store large enough to justify the cost of coordinating data across stores?**

After this lesson, learners will be able to:

- Identify situations where keeping a single store makes sense versus situations worth considering multiple stores.
- Designate the **source of truth** and read-only data copies.
- Analyze **cache-aside**, **transactional outbox**, **idempotent** consumers, and **eventual consistency**.
- Estimate costs stemming from data copies, event traffic, propagation lag, and operations.
- Design Java applications to cope with partial writes, retries, stale data, duplicate events, and out-of-order events.

### Running Example

An e-commerce marketplace has the following needs:

| Need | Primary Access | Potentially Suitable Store |
| --- | --- | --- |
| Edit product details, update listed prices | Read/write entity by ID; filter product attributes | **MongoDB** for primary product data |
| Return popular product info in a few milliseconds | Key lookup, tolerates cache misses | **Redis** as a cache |
| Store and query high-volume product view events by device/day | Continuous writes; read by partition key and time | **Cassandra** for event records / time-based queries |
| Find products commonly viewed together or related | Multi-hop traversal across links | **Neo4j** as a graph model for recommendations |

These are **architectural candidates**, not mandatory choices. At small scale, a single MongoDB instance with proper indexes plus an in-process cache may suffice. Every added store must solve a measurable bottleneck.

## 2. Start with One Store, Split Only When Clearly Needed

Using multiple storage technologies should be an **evidence-based decision**, not a goal in itself. A single, simpler store usually offers advantages: fewer connections, fewer failure modes, fewer copies to sync, and clear visibility into whether a transaction succeeded.

### 2.1. Signs Worth Considering an Additional Store

1. **Sharply different query patterns.** The current store handles entities well, yet multi-hop graph traversals are prohibitively expensive; or scanning billions of time-series events degrades transactional queries.
2. **Distinct load profiles.** A cache shields the primary store from read spikes, or an event store isolates analytical write load from transactional writes.
3. **Different retention goals.** Sessions need short TTLs; orders need long-term retention; analytical events follow separate retention policies.
4. **Different scaling axes.** The product service scales with entity count; event ingestion scales with events per second; recommendations scale with traversed edges.
5. **Independent availability and performance requirements.** A slow recommendation engine must not break checkout APIs; paused analytics updates must not block core product lookups.

These signs are criteria to **evaluate**. Measure queries, costs, and simpler alternatives before splitting.

### 2.2. When Should You Not Use Multiple Stores Yet?

| Situation | What to Try First |
| --- | --- |
| Slow queries due to missing indexes | Design/tune indexes, inspect query plans and pagination |
| Data volume is still small, light load | Use one data system, keep a simple consistency model |
| Only a few periodic analytical queries are needed | Try aggregations, batch exports, or an existing shared analytics system |
| Relationships involve only one or two simple joins | Evaluate queries and indexes in the current store |
| Multi-entity updates must **all succeed or all fail together** | Prefer keeping them within a transaction boundary supported by the primary store |
| No monitoring, backup, or recovery capability exists for a second store | Build operational readiness before expanding architecture |

**Principle:** introduce a new store only after defining the exact queries it will serve, success metrics, and mechanisms to repair copies when they drift from the source.

## 3. Data Ownership: One Truth, Many Views

Multi-store architectures break most easily when multiple stores **are allowed to independently mutate the same business attribute**. Suppose product price lives in MongoDB, Redis, and Neo4j. If each store accepts independent price updates, which price is right when they disagree?

A clear ownership layout is:

- **MongoDB** owns the primary product record and decides updates to name, price, and status.
- **Redis** holds a copy with TTL to speed up reads; it can be evicted and rebuilt.
- **Neo4j** holds nodes/relationships needed for recommendation queries; product attributes on nodes are merely a *projection* serving the graph.
- **Cassandra** stores view events and serves device/day queries; this can be distinct business data with its own **event source**, not automatically a copy of MongoDB documents.

### 3.1. Reference Data Flow Diagram

```mermaid
flowchart LR
    API["Java API"] -->|Product write command| Mongo[("MongoDB\nprimary products")]
    API -->|Read by key| Redis[("Redis\nproduct cache")]
    API -->|Cache miss| Mongo
    Mongo -->|Post-commit outbox| Publisher["Outbox publisher"]
    Publisher --> Bus[("Event stream / broker")]
    Bus --> Graph["Neo4j consumer\nprojection"]
    Bus --> Cache["Cache invalidation consumer"]
    Cache --> Redis
    API -->|Product view event| Ingest["Ingestion pipeline"]
    Ingest --> EventBus[("Event stream")]
    EventBus --> History["Cassandra consumer\nevents by device/day"]
    EventBus --> Graph
```

Do not interpret this diagram as requiring all four stores or identical data across them. There are two distinct kinds of relationships:

**Data projection:** the same source truth represented in a different structure to serve another query shape. For example, a product name in Neo4j can be updated from MongoDB's `ProductRenamed` event.

**Distinct business data:** a `ProductViewed` stream originates from viewing behavior, owned by the event ingestion system. Cassandra stores history; Neo4j can build `VIEWED`/`SIMILAR` links from that stream. MongoDB does not need to own every individual view event.

### 3.2. Build an Ownership Matrix Upfront

| Data Type | Owner / Source of Truth | Copies, Secondary Indexes | Who Writes Directly? | Recovery Method |
| --- | --- | --- | --- | --- |
| Product name/price/status | MongoDB | Redis cache; metadata in Neo4j | Product service | Rebuild cache/graph projections from source or events |
| Login sessions | Redis or chosen session service | Usually no product copy needed | Identity/Session service | Re-login policy or durable persistence as required |
| Product views | Event ingestion system | Cassandra; links in Neo4j | Event ingestor | Replay retained event log or rebuild from authoritative event store |
| User-created relationships | Must designate one clear owner | Graph projection if source lives elsewhere | Designated relationship service | Replay or rebuild from chosen source |

Explicitly document the **authoritative write path**, **rebuildability**, and **source retention period**. If the event stream retains only 7 days yet rebuilding the entire graph requires a full year of history, rebuilds will miss data. Rebuildability must be verified against a sufficiently retained source or reliable snapshots.

## 4. The Core Challenge: One Request Does Not Create a Cross-Store Transaction

Suppose a seller renames a product from "Blue Shirt" to "Navy Shirt". The system wants to update:

1. MongoDB: the product document.
2. Redis: the cached value.
3. Neo4j: the label/name on the product node.
4. An event system notifying downstream consumers of the change.

Calling four write APIs sequentially in a single request can hit this failure state:

```text
MongoDB:  write succeeded
Redis:    cache delete succeeded
Neo4j:    connection lost -> failed
Broker:   event not sent yet
```

What has the API done? If it returns an error and the client retries, MongoDB may be updated again; if it returns success, Neo4j is stale. A `try/catch` block in Java **cannot roll back** commits already applied in another store.

### 4.1. Do Not Infer Cross-Store ACID

- MongoDB supports transactions within MongoDB when deployment config meets prerequisites.
- Redis has atomic commands and its own transaction mechanism, yet it does not join a MongoDB transaction simply because two clients are called inside the same Java method.
- Cassandra has its own write, consistency, and conditional-operation model and does not automatically synchronize commits with MongoDB.
- Neo4j has transactions inside Neo4j, which likewise do not automatically join a MongoDB transaction.

**Distributed transactions / 2PC** are only viable when all participating components genuinely support the protocol and the team accepts its complexity. In a typical MongoDB–Redis–Cassandra–Neo4j stack, do not assume an atomic transaction across all four stores.

### 4.2. Choose Consistency Levels per Feature

| Data / Feature | User Expectation | Handling Approach |
| --- | --- | --- |
| Checkout price and amount due | Exact at order confirmation | Fetch/verify from the authoritative business source inside an appropriate transaction boundary |
| Edited product list in admin portal | Editor sees changes immediately | Read from primary store or use session consistency |
| Product page cache for shoppers | Can tolerate brief staleness within business bounds | TTL, invalidation, and bounded staleness |
| "Related products" recommendations | May lag by a few seconds per requirements | Asynchronous projection, eventual consistency |
| Total views dashboard | May lag per event processing cadence | Event stream and materialized views |

Never rely on a **cache or lagging projection** to make decisions that must be exact at transaction time, unless re-verified against the source of truth.

## 5. Three Common Data Coordination Patterns

### 5.1. Cache-Aside with Redis: Fast Reads, Must Handle Stale Data

Read path:

1. Java queries Redis by key `product:{id}`.
2. If a valid value exists, return it.
3. On a cache miss, read MongoDB, populate Redis with a TTL, and return the result.

Common write path:

1. Commit the change in MongoDB.
2. Issue a delete or update for the cache key.
3. The next read misses and reloads from the source.

Simplified Java example (clients initialized and lifecycle-managed elsewhere):

```java
public Product findProduct(String productId) {
    String key = "product:" + productId;

    String cachedJson = redis.get(key);
    if (cachedJson != null) {
        return jsonCodec.fromJson(cachedJson, Product.class);
    }

    Product product = mongoProductRepository.findById(productId);
    if (product != null) {
        redis.setex(key, 60, jsonCodec.toJson(product));
    }
    return product;
}
```

**Race condition risk:** request A reads an old version from MongoDB and pauses; request B updates MongoDB and deletes the cache key; then A writes the old version into Redis. The cache can serve stale values until TTL expires. Thus, "write source then delete cache" lowers staleness probability but **does not guarantee stale reads never occur**.

Safety can be improved by keying by `version`, updating cache only when the version is newer, keeping TTLs short, re-reading the source for sensitive operations, or using sync mechanisms aligned with the SLA. Versioning must be consistent across both the key and current-version resolution; placing a version inside the payload alone does not stop stale overwrites.

### 5.2. Transactional Outbox: Writing Source State and Event Intent in One Transaction

The flaw with "commit MongoDB then publish event" is that the app can crash **between the two steps**: source data changed, yet no event exists to rebuild Neo4j or evict caches.

**Transactional outbox** writes an event record into an *outbox collection* **in the same transaction** as the MongoDB product update. After commit, a separate publisher reads the outbox and publishes events to a broker. Once the broker acknowledges, the publisher marks the record as published.

```mermaid
sequenceDiagram
    participant API as Java Product API
    participant DB as MongoDB
    participant P as Outbox publisher
    participant Q as Event broker
    participant C as Consumers
    API->>DB: Begin transaction
    API->>DB: Update product + Insert outbox event
    DB-->>API: Commit succeeds
    API-->>API: Return source write result
    P->>DB: Read unpublished events
    P->>Q: Publish event(id, aggregateId, version)
    Q-->>P: ACK
    P->>DB: Mark published
    Q->>C: Deliver event (may duplicate)
    C->>C: Check version/id and update projection
```

If the publisher fails, the outbox record remains for retry. If the broker receives the event yet the publisher crashes before marking it sent, the event **may be published again**. Outbox ensures **publishing intent is not lost after commit**, rather than magically giving end-to-end **exactly-once** processing.

Java example with the MongoDB Sync Driver; assumes `products` and `outbox` are `MongoCollection<Document>`, product documents have an initialized `long` `version` field, and the MongoDB deployment supports transactions:

```java
public void renameProduct(String productId, String newName) {
    String eventId = UUID.randomUUID().toString();

    try (ClientSession session = mongoClient.startSession()) {
        session.withTransaction(() -> {
            Document updated = products.findOneAndUpdate(
                session,
                Filters.eq("_id", productId),
                Updates.combine(
                    Updates.set("name", newName),
                    Updates.inc("version", 1L)
                ),
                new FindOneAndUpdateOptions()
                    .returnDocument(ReturnDocument.AFTER)
            );

            if (updated == null) {
                throw new IllegalArgumentException("Product not found");
            }

            Document event = new Document("_id", eventId)
                .append("type", "ProductRenamed")
                .append("aggregateId", productId)
                .append("version", updated.getLong("version"))
                .append("name", newName)
                .append("createdAt", new Date())
                .append("published", false);

            outbox.insertOne(session, event);
            return null;
        });
    }
}
```

This snippet illustrates the **atomic write boundary in MongoDB**. Production applications must configure sessions/transactions for the topology, create required indexes, set timeouts, enforce permissions, handle write conflicts, update versions, and make the **business request** idempotent. If a client resends the same rename command after losing the response, incrementing `version` again could become a second write; outbox alone does not make the incoming operation idempotent. A `requestId`/idempotency key and unique constraint can identify duplicate requests.

The publisher may poll the outbox, use change streams when supported, or use a suitable CDC platform. Regardless of mechanism, handle resume checkpoints, prevent unintended concurrent processing by multiple publishers, and manage retries, permissions, and backlog accumulation.

### 5.3. Idempotent Consumers: Tolerating Duplicates, Delays, and Out-of-Order Events

Suppose the same product emits these events:

```text
event-31: ProductRenamed, productId=P7, version=12, name="Navy Shirt"
event-32: ProductRenamed, productId=P7, version=13, name="Black Shirt"
```

If a consumer receives `version=13` and later receives `version=12`, unconditional overwriting will revert Neo4j to the old name. Therefore, projections must **apply only newer versions**. Version comparison and data writes must happen atomically or be serialized by a suitable processing mechanism.

A Java interface can express that intent clearly:

```java
public void onProductRenamed(ProductRenamed event) {
    boolean applied = graphProjection.applyIfNewer(
        event.productId(),
        event.version(),
        event.newName()
    );

    // applied == false when the already-applied version is newer or equal.
    // ACK only after durable processing, even when skipping stale events.
}
```

`applyIfNewer` is a business method **you must implement**, not a built-in Neo4j API. Implementations must ensure the version check and projection update sit inside a safe atomic boundary. With Cassandra, store projections by deterministic keys and apply suitable deduplication/ordering mechanisms; conditional writes like LWT carry latency that must be measured. Relying solely on arrival time or `createdAt` is unsafe when clocks and networks skew.

At minimum, each event should carry: a stable `eventId`, `aggregateId`, `aggregateVersion` (if per-entity ordering applies), `eventType`, `schemaVersion`, creation timestamp, and minimal payload. To help preserve order, brokers should partition by `aggregateId` when supported; consumers must still handle retries and replays safely.

**Choose rules for missing events:** if `version 15` arrives before `version 14` was ever seen, a projection storing **full state** can apply the latest snapshot; a projection applying **incremental deltas** (such as "increment count by 1") may need strict ordering, complete event history, or mathematically commutative operations. Never apply the same algorithm blindly to both types.

## 6. Coordination Cost Does Not Stop at Storage Capacity

### 6.1. Capital and Operational Costs

| Cost Item | Where It Comes From | What to Measure / Control |
| --- | --- | --- |
| **Infrastructure** | Additional clusters, replicas, disk, memory, and connections | Minimum resources, peak load, autoscaling policies |
| **Data duplication** | Product exists in MongoDB, Redis cache, and Neo4j projection | Copy volume, growth per object, backup costs |
| **Data transport** | Broker, outbox polling, CDC, network traffic | Events/s, event size, egress, backlog |
| **Sync lag** | Queues, retries, batches, under-resourced consumers | P95/P99 propagation lag, display delay |
| **Code complexity** | Multiple drivers, mapping, versioning, retries, error handling | Number of integration points, required contract tests |
| **Operations and on-call** | Monitoring, upgrades, backups, restores, on-call rotation | Mean time to repair, staffing, availability levels |
| **Security and compliance** | User data replicated across multiple places | Access controls, encryption, retention limits, PII deletion |
| **Schema evolution** | Every source change affects multiple consumers | Schema compatibility, backfills, rollouts, and rollbacks |

Sometimes the highest cost is **debugging where a data discrepancy originated**. If a displayed price is stale, operators must determine whether MongoDB updated, outbox wrote, the broker received the event, consumers lagged, or the cache still holds an old copy.

### 6.2. Sample Data Load Calculation

Assume the system receives **1,000 events/second**, averaging **1 KB** payload each (convention: 1 KB = 1,000 bytes). Raw volume:

```text
1,000 events/s × 1,000 bytes/event = 1,000,000 bytes/s ≈ 1 MB/s
1 MB/s × 86,400 s/day = 86.4 GB/day
86.4 GB/day × 30 days = 2,592 GB ≈ 2.59 TB / 30 days
```

If stored concurrently in a broker, a Cassandra table, and another projection, total writes and storage can multiply substantially. This is only a **raw payload estimate**; real storage depends on encoding, indexes, compression, replication factor, cross-region copies, metadata, retention, and backups. **Never** estimate real monetary cost by multiplying raw TB directly by a generic unit price.

For every incoming event, if two consumers each write a projection, the system can generate an extra **2,000 projection writes/second** before accounting for batching, coalescing, or retry duplicates. Thus a small rise in event rate can amplify load across multiple components.

### 6.3. "Total" Latency and Consistency Budget

For an asynchronous projection, the time until data appears in the target store is roughly:

```text
Propagation lag =
  outbox detection delay
+ broker publish and queue time
+ consumer queue wait time
+ projection processing/write time
+ invalidation/TTL wait time (if applicable)
```

These components are measurable latencies, not fixed constants. For instance, an **illustrative** SLA is "99% of product name updates appear on the recommendation page within 5 seconds". In that case, measure **end-to-end p99 lag**, not just Neo4j consumer write time.

Meanwhile, "checkout price always verifies against the latest transactional source" cannot accept an asynchronous projection for final decisions. Two features require **different consistency contracts** even though they reference the same product.

## 7. Failure Handling Mapped to Real Failure Points

A synchronization diagram is only credible when it specifies what happens after failures occur.

| Failure Point | Common Impact | Mitigation |
| --- | --- | --- |
| MongoDB transaction fails | Product and outbox do not commit together | Return error / follow retry policy; never emit phantom events |
| MongoDB commits, yet API loses connection before replying | Client does not know if command succeeded | Use request ID/idempotency key; query status rather than blindly retrying |
| Outbox publisher pauses | Primary is fresh, projections are stale | Monitor outbox record age, retry, and replay upon recovery |
| Publisher sends then crashes before marking sent | Broker may receive duplicate events | Use stable event IDs and idempotent consumers |
| Consumer receives out-of-order events | Projection risks reverting to older state | Per-aggregate versioning, key partitioning, and atomic processing |
| Neo4j temporarily unavailable | Recommendations lag or fail | Bounded queues/retries, graceful degradation |
| Redis serves stale copy | Users see outdated info | TTL/invalidation, race guards, re-read source for critical decisions |
| Cassandra has oversized partitions | Slow queries, resource strain | Bound partitions by time period, monitor cardinality and hot spots |
| Consumer hits unknown event schema | Part of stream stalls | Schema versioning, dead-letter queue, and fix/replay runbook |
| Personal data must be deleted | Source deleted, yet cache/projections still retain it | Tracked cascading deletion workflow, verification, and reconciliation |

### 7.1. Retries Are Not Always Safe

When a request times out, the client does not know whether the server executed it. For placing orders, transferring funds, or incrementing usage counts, resending can cause **duplicate writes**.

Distinguish:
- **Idempotent**: re-running the same request yields the same business outcome; e.g., updating product state by version or processing an already-recorded `eventId`.
- **Non-idempotent**: each re-execution can alter the outcome; e.g., incrementing a `counter` without a deduplication key.
- **Retryable**: the error is classified as transient and the operation has a safe retry mechanism; apply exponential backoff with jitter, max attempts, and timeouts.

Avoid infinite retries, which amplify overload and swell queues. Once thresholds are exceeded, retain events for reprocessing, route to controlled error handling, or surface an appropriate pending status to the business.

### 7.2. Reconciliation and Rebuilds Are Essential Capabilities

Even with an outbox, stores can drift due to consumer bugs, missed events, schema changes, or bad deployments. You need:

1. **Reconciliation:** periodic checks comparing source and projections—such as product counts, grouped checksums, latest versions, and drift rates.
2. **Repair:** idempotently re-syncing drifted entities; recording failure trails for investigation.
3. **Backfill:** loading historical data when launching new projections or changing models; requires adequate source retention and handling concurrent updates during load.
4. **Replay:** reprocessing events from a known offset; avoid re-triggering external side effects if consumers are not idempotent.

For example, to rebuild Neo4j from MongoDB, you can snapshot product state at a checkpoint, apply changes occurring after that checkpoint, and switch reads to the rebuilt projection. How a consistent checkpoint is established depends on topology and CDC support; you cannot simply "scan once" and assume no in-flight updates were missed.

## 8. Organizing Java Code to Isolate Coordination

A single service class calling four drivers directly mixes business logic with data transport. Separate boundaries cleanly:

```text
ProductCommandService
  -> ProductRepository (MongoDB, write source)
  -> OutboxRepository  (MongoDB, same transaction)

OutboxPublisher
  -> EventBroker

ProductCacheReader
  -> RedisCache
  -> ProductRepository (cache miss)

ProductProjectionConsumer
  -> Neo4jProductProjection

ProductViewConsumer
  -> CassandraViewEventStore
  -> Neo4jRecommendationProjection
```

### 8.1. Interfaces Should Speak Business Terms, Not Expose Drivers

```java
interface ProductRepository {
    Product findById(String id);
    Product rename(String id, String newName, String requestId);
}

interface ProductCache {
    Optional<Product> find(String productId);
    void put(Product product, Duration ttl);
    void evict(String productId);
}

interface ProductGraphProjection {
    // Must enforce safe version updates in the target store.
    boolean applyIfNewer(ProductChanged event);
}
```

You do not need an overly generic abstraction like `UniversalNoSqlRepository`, because Redis, Cassandra, and Neo4j have different structures and capabilities. The goal is to prevent business code from depending on store-specific commands while letting each repository leverage its engine's strengths.

### 8.2. Avoid "Dual Writes" Inside Command Handlers

An error-prone approach:

```java
// DOES NOT GUARANTEE JOINT SUCCESS:
mongoProducts.save(product);
neo4jProducts.save(product);
redisCache.delete(product.id());
```

If the second line fails, the first store has already committed. The request enters an ambiguous state with no durable record to replay the Neo4j update.

A design can ensure **MongoDB commit + outbox event** inside one transaction, then rely on consumers to update Neo4j and caches. The API returns success once the authoritative business write is durable; the UI can indicate that recommendation data updates asynchronously. If the business requires every target store to finish before reporting success, design a stateful workflow with compensation or adjust ownership boundaries; an outbox cannot turn the entire cross-store flow into one atomic transaction.

### 8.3. Choosing Coordination Strategies for Multi-Domain Changes

**Eventual projection** fits when target stores are rebuildable read views.

**Stateful sagas/workflows with compensation** fit better when coordinating multiple **business actions with distinct owners**, such as ordering, inventory reservation, and payment. Sagas do not create atomicity; compensation steps can fail and must be tracked, retried, and reconciled.

**Direct source reads** fit when immediate accuracy is required and read volume is moderate. If every API always waits synchronously on both MongoDB and Neo4j, the system inherits both failure domains; define which components are mandatory for each feature.

## 9. Decision Gate Before Adding a Store: Effectiveness Test

Write a brief **decision record** for each proposed store addition:

| Question | Example Required Answer |
| --- | --- |
| Which query/feature is failing targets? | "P95 reading 50 latest events per device exceeds target under load growth." |
| How was the current store optimized? | "Tested indexes, logical partitioning, result limits, and execution plans." |
| What measurable gain does the new store bring? | "Cassandra organizes by device/day partitions to read within latency bounds." |
| Where does authoritative data live? | "Ingestor owns events; Cassandra is the queryable history store." |
| Who syncs it and when? | "Consumer reads stream, writes by event key; lag is measured." |
| What if updates lag or fail? | "Backlog, retries, replay; lag dashboard and graceful API degradation." |
| What is the estimated cost? | "Total compute/storage, traffic, backups, deployment, on-call, and incident effort." |
| How do we remove the new store if ineffective? | "Plan to stop writes, reroute queries, and safely drop copies." |

Start with a **vertical slice** rather than migrating the whole system: pick one query, load sample data, benchmark under realistic skew, deliberately stop the broker/consumer, and measure recovery time. If gains do not exceed new operational costs, keep the simpler architecture.

### 9.1. Metrics to Collect

| Group | Useful Metrics |
| --- | --- |
| API experience | P50/P95/P99 latency, throughput, error rate |
| Write source | Commit latency, transaction errors, version conflicts |
| Outbox/broker | Unpublished event count, oldest event age, publish failures, consumer lag |
| Projections | P95/P99 propagation lag, duplicate/skipped event count, version drift |
| Cache | Hit/miss rate, sampled staleness rate, eviction rate |
| Operations | Storage growth, backup/restore success, resource cost, incident handling hours |

Tie metrics to **business SLOs**. For example, set illustrative targets like "99% of changes appear on the recommendation page within 5 seconds" and "never use projection data to finalize checkout prices". These two rules tell engineers how long lag can go before alerting and which read paths must verify against the source.

## 10. Security, Privacy, and Data Lifecycle

Replicating personal records across multiple stores widens the attack surface and complicates updates/deletes. Design for:

- **Data minimization:** if Neo4j only needs entity IDs and relationship attributes, do not copy sensitive user details into it.
- **Separate privileges:** Java APIs and consumers should use least-privilege accounts, never sharing one admin credential across all stores.
- **Encryption and secrets:** TLS in transit, encryption at rest policies, and managed credentials/keys per deployment environment.
- **Deletion and mutation propagation:** deletions at the source must cascade to Redis, Cassandra, Neo4j, backups, and logs per policy. Replaying old events must not resurrect deleted data; tombstones or suppression lists may be required.
- **Retention periods:** cache TTL expiration does not delete data from brokers, backups, or other projections.
- **Auditing:** track actor, timestamp, version, and source update decisions without dumping sensitive payloads into logs.

A sync pipeline that merely "works on happy paths" is insufficient; it must support updates, deletes, recovery, and traceability throughout the data lifecycle.

## 11. Case Study Exercise: Should We Add Neo4j to an Existing System?

The system currently uses **MongoDB** for products and **Redis** for caching. Product management wants to add "customers who bought product A often browse product B" while keeping checkout price accuracy intact.

**Tasks:**

1. Does the recommendation feature immediately require Neo4j? Propose a benchmark or prototype comparing it against existing queries/aggregations.
2. If Neo4j is selected, which fields from MongoDB documents should be replicated? Which should not?
3. Trace the flow when a product name changes and explain what happens if Neo4j loses connectivity for 10 minutes.
4. Two events for the same product arrive out of order; what data must the consumer use to identify the newer event?
5. A user deletes their product view history. Which stores and event streams must be checked to prevent deleted data from reappearing?
6. List three metrics to decide whether the new store is worth keeping.

**Solution hints:**

- First measure recommendation query latency, traffic, relationship depth, result quality, and cost on the current solution. Prototype on real data with Neo4j only once multi-hop traversal proves a clear bottleneck.
- Replicate only `productId`, visibility status, and minimal attributes needed for relationships; **checkout prices** remain verified against the authoritative business source.
- On rename, write MongoDB + outbox in one transaction. The publisher emits `ProductRenamed(eventId, productId, version, newName)`; the projection consumer updates Neo4j by version. When Neo4j is down, events remain queued for retry/replay and recommendation UI can serve stale data within stated thresholds or gracefully hide the widget.
- The consumer uses `aggregateVersion` and conditional updates to prevent regressions; duplicate `eventId` deliveries must cause no extra side effects.
- Deletion must cover the history source, Cassandra/Neo4j projections if present, caches, stream retention, and replay paths; maintain proper deletion markers.
- Measure recommendation p95/p99 latency, propagation lag, and operational/resource cost, along with recommendation accuracy or conversion effectiveness if required by the business.

## 12. Key Takeaways

- **Add stores only to serve distinct, measurable access patterns**, such as key caches, time-series events, and multi-hop relationship queries.
- **Designate sources of truth and write boundaries** per data type; projections are derived copies that may lag and must be rebuildable.
- **Sequential writes in Java do not form cross-store transactions.** Use source transactions + outbox for change messages, idempotent consumers, versions, and replays where appropriate.
- **Coordination costs** encompass storage, bandwidth, consistency lag, code effort, monitoring, recovery, security, and on-call incident labor.
- **Design for failure:** bounded retries, backlog queues, out-of-order events, stale caches, backfills, and deletions must be solved before production launch.
- **Keep the fewest stores that meet SLOs and correctness.** Adding a store requires evidence that benefits outweigh coordination costs.
