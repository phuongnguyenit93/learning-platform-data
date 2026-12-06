# Receiving Changes From the Data Source via CDC

A cache system may configure a 5-minute TTL for product details, yet a product's price or status can change immediately after the value is loaded. Waiting for TTL expiration leaves users seeing stale copies. One solution is **proactively invalidating the cache** when source data changes. However, not all changes flow through a single service: data can be modified by imports, batch jobs, admin tools, or another service. How do affected caches still learn that the source changed?

**Change Data Capture (CDC)** is a technique for capturing data changes, typically from a **database's transaction log**, and emitting them as an event stream for downstream processing. In this lesson, CDC serves as an **invalidation signal source**: detecting committed changes, identifying affected cache keys, and deleting or invalidating them.

This lesson belongs to the **Invalidation** chapter of the **DATA_CACHING** module. The goal is designing caches to reduce latency and origin load while controlling **correctness, freshness, and capacity**. We move from CDC mechanics, event-to-cache-key mapping, latency, and consistency, to implementations with **Redis, Caffeine, and Spring Cache**, replay handling, stampede prevention, and operational observability.

## 1. What Is CDC and Which Blind Spot Does It Solve?

Suppose product data lives in PostgreSQL while the API uses Redis to cache display views:

```text
PostgreSQL:
  tenant-A / product-42 / price=250000

Redis:
  productView:v3:t:tenant-A:id:product-42 -> price=250000, 240 seconds TTL remaining
```

A batch job updates the price to 240,000 VND without going through the application's `updatePrice()` method. If invalidation lives only in that method, the cache never learns the source changed.

CDC observes **changes recorded in the source's log** and translates them into a message:

```text
Product row changed:
  tenantId = tenant-A
  productId = product-42
  operation = UPDATE
  sourceRevision = 18
```

A consumer receives the message, derives cache keys, and deletes old values so the next read loads the fresh copy. Thus, regardless of which write path changed the data, the cache has a chance to be invalidated.

**Important distinction:** CDC is a mechanism for **detecting and transporting changes**, not a cache-management system itself. It **does not automatically know** whether the `products` table feeds list caches, search pages, tenant pricing, or authorization views. Translating source changes into cache keys must be designed by the system.

### What CDC Does Not Automatically Guarantee

- **Does not guarantee invalidation happens at commit time.** Latency can always occur across logs, connectors, brokers, consumers, and caches.
- **Does not automatically create read-after-write consistency.** A `GET` right after a `PUT` can still see an old entry if the event has not arrived yet.
- **Does not eliminate races** between a reader loading an old value and a consumer that just deleted the key.
- **Does not replace TTLs or failure policies.** Connectors, brokers, or consumers can go down.
- **Does not guarantee exactly-once event delivery.** Replays and duplicate deliveries must be handled safely.
- **Does not replace authorization checks.** Keys must match the tenant and callers must still be authorized.

## 2. Where Does CDC Capture Changes?

There are several ways to observe changes, though for relational databases **log-based CDC** often holds advantages by reading change logs already recorded by the database.

| Approach | Mechanism | Pros | Limitations |
| --- | --- | --- | --- |
| **Log-based CDC** | Reads PostgreSQL WAL or MySQL binary log via connector | Covers multiple DB write paths, reduces per-service code edits | Requires log/replication config, permissions, lag monitoring, retention management |
| **Polling by `updated_at`** | Periodically queries tables for modified rows | Easy to grasp, minimal log-specific coupling | Periodic polling delay; easily misses `DELETE`s, bad timestamps, or changes between polls |
| **Application events** | Services emit events after writing | Carries rich business semantics | Other writers may omit events; events can be lost on process crash |
| **Transactional outbox** | Writes data and event row in same DB transaction, then relays | Ties business change and event in same commit | Requires outbox, relay, cleanup; does not catch external DB changes bypassing app |

Common implementations:

- **PostgreSQL:** changes are recorded in the **Write-Ahead Log (WAL)**; connectors use logical decoding/replication per database capabilities and configuration.
- **MySQL:** connectors read the **binary log (binlog)** when configured appropriately.
- **Debezium:** a widely used connector ecosystem converting these changes into events on Kafka or compatible event transports.

Connector names, snapshotting behavior, message envelopes, offset management, and DDL coverage vary across **databases, versions, and configurations**. Never assume every CDC setup emits identical formats or identical guarantees.

### Why Is Log-Based CDC Often Well Suited for Invalidation?

A transaction that updates data and commits in the DB is an **authoritative source change**. A connector tailing the log can observe that change even when the writer is an admin script or batch job, provided the source records the operation in the log in a form the connector supports.

Still, CDC only tells you **something changed**, not that the cache must immediately write a new value. With cache-aside, **evicting and reloading on demand** is usually simpler than shipping entire rows across the bus and forcing consumers to update caches per event.

## 3. Architecture From Source Transaction to Cache Invalidation

```mermaid
flowchart LR
    W[API / batch / admin job] --> DB[(PostgreSQL primary)]
    DB --> WAL[WAL / logical decoding]
    WAL --> CDC[CDC connector]
    CDC --> BUS[(Event broker)]
    BUS --> C[Invalidation consumer]
    C --> MAP[Table and key mapping]
    MAP --> REDIS[(Redis cache)]
    C --> FAN[Fan-out to Caffeine L1]
    FAN --> L1[Per-instance Caffeine]
    REQ[API GET] --> L1
    L1 --> REDIS
    REDIS --> DB
```

The change path includes:

1. **Writer modifies source data** and commits successfully.
2. **Database writes log entries** supporting CDC.
3. **Connector reads the log** and emits events; optionally normalizes into minimal internal events.
4. **Broker delivers events** to consumers; events can arrive late or be replayed.
5. **Consumer identifies affected cache keys/regions**, calls invalidation or updates versions/generations.
6. **Cache-aside read path** misses, queries a sufficiently fresh source, rebuilds the value, and caches with a TTL.

**Key takeaway:** CDC flows normally execute **asynchronously after commit**. "The change is saved in the DB" and "all caches are invalidated" are two separate states. The application must establish explicit contracts for timing and behavior between them.

## 4. Understanding CDC Events: CREATE, UPDATE, DELETE, Snapshot

Connectors like Debezium typically provide metadata on source table, primary key, operation, and **before/after** values. The example below approximates a CDC-style envelope; exact fields depend on connector and serialization mode:

```json
{
  "op": "u",
  "before": {
    "tenant_id": "tenant-A",
    "id": "product-42",
    "price_minor": 250000
  },
  "after": {
    "tenant_id": "tenant-A",
    "id": "product-42",
    "price_minor": 240000
  },
  "source": {
    "schema": "public",
    "table": "products"
  }
}
```

Common operation codes in Debezium envelopes:

| `op` | Meaning | Typical Invalidation |
| --- | --- | --- |
| `c` | INSERT/CREATE | Delete `NOT_FOUND` marker if negative-caching; invalidate lists/counts that may gain the record |
| `u` | UPDATE | Delete detail cache and derived caches depending on changed fields |
| `d` | DELETE | Delete positive ID cache and all related aggregates/lists |
| `r` | READ from snapshot | Record observed during initial snapshot; **do not blindly treat as a brand-new business update** |

Depending on the connector, there can also be transaction metadata, heartbeats, tombstones, or truncates. **Do not pipe every message on a topic straight into "delete by ID" without inspecting the event type.**

### Which Field Supplies the Key on Delete?

On `DELETE`, `after` is typically `null`; primary keys must be read from the **record key** or `before` depending on configuration:

```json
{
  "op": "d",
  "before": {
    "tenant_id": "tenant-A",
    "id": "product-42"
  },
  "after": null
}
```

If code reads only `after.id`, it can crash or skip deletion precisely when invalidation is critical. Record keys may also be stored separately from the payload. Test against real connector output rather than only `UPDATE` fixtures.

### When Primary Keys or Tenants Change

Suppose a record moves from tenant A to tenant B or its identifier changes. In that case, **both old and new keys** are relevant:

```text
oldKey = productView:v3:t:tenant-A:id:product-42
newKey = productView:v3:t:tenant-B:id:product-42
```

Invalidate both and their related cache regions. Some connectors represent primary-key updates as a DELETE/CREATE sequence. Never assume every `UPDATE` preserves the record key. Tenant moves are also authorization-sensitive and require strict business controls.

## 5. Translating CDC Row Events Into Proper Invalidation Signals

A **physical event** states "a row in `products` changed"; a **logical cache key** may carry multiple dimensions:

```text
productById:v3:t:tenant-A:id:product-42
productCard:v2:t:tenant-A:id:product-42:lang:vi-VN
categoryPage:v4:t:tenant-A:category:bags:page:1
searchResult:v3:t:tenant-A:q:balo:sort:price:page:1
productCount:v1:t:tenant-A:category:bags
```

These values **are not one key**. A single price `UPDATE` may affect product cards, price-sorted category pages, and search results, yet not necessarily every cache for that tenant.

### Dependency Map by Change Type

| CDC Operation / Changed Field | Caches to Examine | Notes |
| --- | --- | --- |
| INSERT product | Negative cache by ID, category lists, searches, counts | Detail key may not exist yet, but cached lists can become wrong |
| UPDATE name/price/status | Detail, card, dependent lists, sorts, search results | Inspect **old/new category, price, status** to know which groups changed |
| DELETE product | Detail, card, lists, aggregates; sometimes negative metadata | `DELETE` must extract ID from record key/`before` |
| UPDATE tenant/ID | Old key **and** new key, related lists in both scopes | Never mix data across tenants |
| INSERT/DELETE product–category relation | Category pages, counts, and related searches | Does not necessarily modify the `products` table |
| UPDATE permissions/membership | Membership caches or personalized responses, per design | Never treat cache as authorization proof when immediate revocation is required |

**Usually a strong pattern:** build an **adapter layer** converting physical CDC events into meaningful internal events, for example:

```json
{
  "eventType": "ProductCacheInvalidationRequested",
  "tenantId": "tenant-A",
  "productId": "product-42",
  "oldCategoryId": "bags",
  "newCategoryId": "backpacks",
  "sourceRevision": 18,
  "sourceOperation": "UPDATE"
}
```

This is an **application-defined contract**, not a default Debezium payload. The adapter must validate required fields, schema version, and event type before publishing. If consumers only need to delete caches, avoid forwarding full personal data or sensitive business payloads downstream.

### Avoid Clearing the Entire Cache Unnecessarily

A policy of "`clear()` the entire cache on every `UPDATE`" is easy to code, yet slashes hit rate, triggers **cache stampedes**, and affects unrelated tenants. Choose strategies matched to dependency scope:

- **Exact-key eviction** when IDs and variants are known.
- **Eviction via tracked derived-key indexes** or generation-tagged keys.
- **Incrementing group generations** when all dependent queries/filters cannot be enumerated.
- **Short TTLs as fallback** when exact dependencies are too expensive to track.

For instance, ad-hoc lists with millions of filter combinations cannot feasibly be `SCAN`ned every time a price changes. You can embed a tenant- or group-managed `catalogGeneration` in keys so future reads switch to a fresh namespace, letting TTLs clean old-generation keys.

## 6. Read Path / Consumer Example With Spring Cache and Redis

Suppose `productByIdV3` is the Spring Redis cache name and logical keys are built identically on both read and invalidation paths.

```java
package com.example.catalog.cache;

import java.util.UUID;

public final class ProductCacheKeys {
    private ProductCacheKeys() {}

    public static String byId(UUID tenantId, UUID productId) {
        if (tenantId == null || productId == null) {
            throw new IllegalArgumentException("Missing tenantId/productId");
        }
        return "t:" + tenantId + ":p:" + productId;
    }
}
```

Illustrative reader:

```java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productByIdV3",
        key = "T(com.example.catalog.cache.ProductCacheKeys).byId(#p0, #p1)",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

**Important:** this is a **reference skeleton**, missing imports, constructors, DTOs, repositories, and configuration to compile standalone. **Verify actor permissions before calling** the reader. `@Cacheable` can return a cache hit without executing the method body, so putting authorization **only** inside the reader body is a bug. Source queries must also filter by tenant.

### Consumer Processing Normalized Events

For simplicity, assume an adapter already consumed the raw CDC event, validated schema, and emitted `ProductChanged` with UUIDs:

```java
public record ProductChanged(UUID tenantId, UUID productId,
                             long sourceRevision) {}

@Component
public class ProductCacheInvalidationConsumer {
    private final CacheManager cacheManager;

    // Actual listener/ack shape depends on Spring Kafka configuration.
    @KafkaListener(
        topics = "cache.products.changed",
        groupId = "product-cache-redis-invalidator"
    )
    public void onMessage(ProductChanged event, Acknowledgment ack) {
        Cache cache = cacheManager.getCache("productByIdV3");
        if (cache == null) {
            throw new IllegalStateException("Cache region missing");
        }

        String key = ProductCacheKeys.byId(
            event.tenantId(), event.productId());

        cache.evict(key);  // do not overwrite cache with CDC payload
        // Invalidate related list/aggregate caches via
        // dependency map or generation/version.
        ack.acknowledge(); // acknowledge only after processing succeeds
    }
}
```

This snippet illustrates **processing order** only; manual acknowledgment, retry/error handlers, serializers, transaction boundaries, and event definitions must be configured accordingly. `ack.acknowledge()` does not mean "deleted across all nodes" if the cache is local Caffeine. A single `Cache.evict()` also does not replace durable event delivery or verifying when caches actually reflect changes.

**Using Redis with Spring Cache:** the cache name commonly becomes part of the physical key prefix (e.g., `productByIdV3::...`) per `RedisCacheManager` settings. Do not manually delete guessed Redis keys by logical name when prefixes/serializers differ; use the same `CacheManager` and key-builder function everywhere.

### Why Do Consumers Usually Evict Rather Than Write CDC Values Directly?

CDC events may arrive **out of order relative to other events** or reflect table shapes unsuitable for display DTOs. Writing CDC payloads directly into cache risks:

- Writing an **older version** after a newer version.
- Writing un-normalized fields or bypassing projection/authorization policies.
- Missing joined data from other tables needed to construct the DTO.
- Accidentally extending the TTL of a stale value.

**Evicting and letting readers rebuild from a sufficiently fresh source** is usually simpler and easier to recover. Still, eviction has races and miss costs; at high throughput, version guards or ordered updates may be needed.

## 7. Local Caffeine: Do Not Confuse Consumer Groups With Broadcast

This is a critical distributed-cache trap.

Suppose a service runs **6 instances**, each with a Caffeine L1 cache. If all 6 instances join **the same Kafka consumer group** on the invalidation topic, Kafka assigns **each record to one consumer in the group** (under normal partition distribution), **not to all 6 instances**.

Result: only one instance clears its L1; the other 5 can retain stale values.

```text
Kafka topic ProductChanged
       |
       +--> group = service-invalidator
                 |
                 +--> instance A receives event, clears L1 A
                 +--> instance B misses event, L1 B stays stale
                 +--> instance C misses event, L1 C stays stale
```

Suitable options depending on the system:

| Approach | Idea | What Must Be Controlled |
| --- | --- | --- |
| **Shared Redis L2, short L1 TTL** | CDC consumer group clears Redis; L1 expires quickly via short TTL | No instant L1 invalidation; budget total staleness |
| **Fan-out to all instances** | Central consumer broadcasts notice via pub/sub or broadcast channel | Non-durable pub/sub can drop messages; needs TTL/reconciliation |
| **Independent per-instance subscription** | Each node consumes events for its own L1 | Group/offset/lifecycle management and per-instance consumers add complexity |
| **Version/generation check** | L1 entry usable only while metadata matches shared generation | Lookup overhead and failure handling for the generation store |
| **Skip L1 for fast-changing data** | Use only shared Redis or read authoritative source | Higher latency than L1, but simplifies consistency |

**Never claim "CDC reached Redis" means every Caffeine cache is clean.** When using pub/sub to notify L1, design for offline nodes, reconnects, and missed notices. An appropriate TTL/hard age cap limits blast radius; for sensitive decisions, use a more consistent read path.

## 8. At-Least-Once Delivery, Replay, and Idempotency

A CDC pipeline stores offsets at multiple points: the connector tracks source log position, the broker stores records, and consumer groups track processing offsets. On crashes or rebalances, events can be **redelivered**.

```text
Consumer receives UPDATE product-42
  -> DEL Redis succeeds
  -> crashes before committing offset
Consumer restarts
  -> receives UPDATE product-42 again
  -> DEL Redis a second time
```

For **key-deletion** invalidation, reprocessing is **idempotent with respect to deletion**: deleting an absent key is safe in terms of not corrupting values. Even so, replaying an old event can delete a freshly cached value, causing unnecessary misses. At high event volumes, duplicate deletes can degrade hit rates significantly.

Distinguish:

- **At-least-once delivery:** events may duplicate, yet the system tries to avoid dropping events when components recover properly.
- **At-most-once delivery:** events can be lost if acknowledged before invalidation runs.
- **Exactly-once within certain broker/stream scopes:** does not automatically create a unified atomic transaction across PostgreSQL, Kafka, and Redis/Caffeine; never use "exactly once" as a slogan to skip retry/idempotency design.

### Processing Acknowledgment Rules

1. **Validate the event** for valid schema, type, and keys.
2. **Identify all invalidations required.**
3. **Execute retryable invalidations**, surfacing errors clearly if the cache/bus is unreachable.
4. **Commit offset/ACK only after processing succeeds** per your chosen consumer mechanics.
5. On transient errors, retry with bounded backoff; on permanent data errors, use **dead-letter/quarantine** and operational recovery rather than silently skipping.
6. When some caches are cleared and others fail, retries must **tolerate partial re-execution**.

If you choose to ignore Redis errors and ACK anyway, you are accepting lost invalidations; pair with bounding TTLs and alerts on invalidation failures.

## 9. Event Ordering and Data Versioning

Events can arrive **out of sync** across tables, partitions, or consumers. Kafka preserves order **within a single partition**, not globally across partitions. To preserve change order for **the same entity**, use a stable partition key for that entity (e.g., `tenantId + productId`) on pipeline stages you control.

A multi-table raw CDC stream may not deliver every business change in a single tidy sequence: changes to products, categories, and join tables can land on separate topics.

### Deletion vs. Update: Different Ordering Risks

```text
DB: v10 -> v11 -> v12
Event v11 arrives after event v12

If consumer only evicts:
  v12: DEL key
  v11: DEL key again
  => mainly causes extra cache misses

If consumer uses payload to cache.put:
  v12: SET value v12
  v11: SET value v11
  => data regresses to v11 (wrong)
```

If you must update caches directly from event payloads, compare source versions and execute **atomic compare-and-set/fencing**. Separate `GET currentVersion` followed by `SET newValue` can race across concurrent consumers. In Redis, consider suitable Lua scripts/transactions; in Caffeine, coordinate per instance.

**Never rely on event timestamps or Kafka offsets alone as global record order across partitions.** Event timestamps can suffer clock skew, and offsets are meaningful only within a partition. Prefer a monotonically increasing **business revision** per entity or a well-defined source position; when reliable ordering is lacking, evicting and reloading from the source is usually safer than direct updates.

## 10. Two Critical Races Even When CDC Reads Committed Logs

CDC sees changes after commit, yet **post-commit cache deletion is not enough to prove every subsequent read sees the new value**.

### Race A: Old Reader Refills After Deletion

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    participant CDC as CDC consumer
    R->>C: GET -> miss
    R->>DB: SELECT product-42
    DB-->>R: Version v10
    W->>DB: UPDATE v11 + COMMIT
    CDC->>C: DEL product-42
    R->>C: SET version v10
    Note over C: Old value revives after invalidation
```

This is the **stale-fill race**. CDC worked as designed, yet a read request started before commit writes the old copy back after the consumer deletes the key.

Mitigation levels:

- Short TTLs / hard deadlines as a **blast-radius cap** if eventual consistency is acceptable.
- **Generation/version guard:** requests capture generation before querying the source; refills succeed only if generation has not changed, using atomic check-and-write.
- **Revision-checked reads:** if `sourceRevision` is below the minimum known watermark, do not cache or serve it.
- **Authoritative read path for read-after-write needs:** bypass unverified caches or wait for the source/replica to reach the required revision.

A plain Redis `DEL` **provides no generation guard**. If choosing fencing, design where generations live and ensure true atomicity.

### Race B: Cache Deleted, but Reader Loads From a Lagging Replica

```text
T0  PostgreSQL primary commits v11
T1  CDC consumer DEL key
T2  Reader misses cache, reads lagging read replica still at v10
T3  Reader SETs v10 with a fresh TTL
T4  Replica finally applies v11
```

Result: CDC detected the change accurately, yet reloading from an **out-of-date source** puts stale data back in cache.

When strong freshness is required, read from the **primary**, wait for the replica to reach the necessary replication position, or verify minimum revision before caching. If "see changes within a few seconds" suffices, TTLs and bounded replication lag may work, provided they are measured.

## 11. Initial Snapshots, Restarts, and Log Loss

When setting up CDC initially, the connector may need to **snapshot** existing rows before tailing the log. This differs from newly committed business change events.

For instance, a 20-million-row table can generate massive snapshot read events. If the consumer treats every `op=r` as a delete, the cache gets **mass-chilled**, spiking origin QPS even though no business updates occurred.

Decide explicitly:

- **Initial bootstrap:** is there an existing cache or will a new namespace be used? Is a single planned region invalidation cleaner than 20 million delete commands?
- **Snapshot `r`:** treated as initial state or invalidation signal? Do not blindly treat it like normal `UPDATE`s.
- **Snapshot → stream continuity:** configure the connector so changes occurring during snapshotting are not missed per connector capabilities.
- **Restart/resnapshot:** are source log offsets and consumer offsets preserved accurately? How many events can be replayed?
- **Log retention:** if a connector is down too long and needed WAL/binlog segments are purged, you cannot assume resuming from the old position is possible.

If an **unrecoverable event gap** occurs, affected caches may be stale silently. A recovery plan might:

1. Move consumer/connector to a safe state and declare an incident.
2. Identify the affected data/time range.
3. **Invalidate by namespace/generation** or perform rate-limited chilling of untrusted regions.
4. Run snapshot/reconciliation per appropriate mechanisms.
5. Resume normal traffic once trustworthiness is restored or apply controlled degradation.

**Retaining WAL/binlog** carries storage cost and disk-full risk if connectors stall. Monitor replication slots, connector positions, and retention health as part of CDC operations.

## 12. Calculating Latency From Commit to Cache Invalidation

Let:

- `t_commit`: time the source transaction commits.
- `t_captured`: time the connector reads and emits the event.
- `t_published`: time the event becomes available to consumers on the broker.
- `t_processed`: time the consumer finishes invalidating the target cache tier.
- `t_visible`: time the actual read path begins reflecting the new version.

Invalidation latency:

\[
L_{\text{invalidate}}=t_{\text{processed}}-t_{\text{commit}}
\]

User-visible freshness latency:

\[
L_{\text{visible}}=t_{\text{visible}}-t_{\text{commit}}
\]

**These two numbers are not necessarily equal.** Caffeine L1 may still be stale, readers may load from an unsynchronized replica, or in-flight requests may return old copies even after Redis was cleared.

An illustrative latency budget (hypothetical, not a universal benchmark):

| Hop | Illustrative Design Budget |
| --- | ---: |
| Commit → CDC connector capture | 200 ms |
| Connector → broker / queue | 300 ms |
| Broker → consumer starts processing | 300 ms |
| Consumer → Redis invalidation | 100 ms |
| L1 propagation and origin reload | 600 ms |
| **Nominal target total** | **1,500 ms** |

This is a **target allocation**, not a guarantee: connector delays, consumer backlogs, broker retries, GC pauses, or DB replica lag can exceed the budget. If the business requires a **hard bound**, asynchronous CDC alone is insufficient; the read path must enforce rejecting/degrading stale entries past the limit.

### What Role Does TTL Still Play Alongside CDC?

TTL is a **safety net** when events are delayed or lost. For example, a 60-second Redis TTL limits how long an old key persists **in a single-tier cache populated from a sufficiently fresh source**, yet does not prove the entire system reflects updates in 60 seconds when L1 caches, replica lag, faulty refreshes, or stale-fills exist.

Define **SLOs** such as "99.9% of catalog updates visible within 2 seconds" along with **fallback behavior** when missed, instead of claiming CDC always updates caches instantaneously.

## 13. What Should Be Monitored in the Pipeline?

Track metrics across **both the pipeline and the cache**:

| Group | Metrics / Signals | Why It Matters |
| --- | --- | --- |
| **CDC connector** | Running/failed status, events read, decode/serialize errors | Detect connectors stalled reading logs |
| **Log source** | WAL/binlog lag, replication slot lag, log retention/disk | Prevent event loss and disk exhaustion |
| **Broker** | Publish rate, publish errors, queue size, retention | Detect transport bottlenecks |
| **Consumer** | Consumer lag, retries, DLQ/quarantine, ack errors | Detect un-invalidated events |
| **Invalidation** | `invalidation_attempt_total`, `success_total`, `failure_total` by cache region | Verify cache deletion actually executes |
| **Latency** | Commit-to-invalidate p50/p95/p99; commit-to-visible | Separate fast pipeline from truly fresh data |
| **Cache** | Hit/miss, TTL expiration, eviction, key cardinality, memory | Overly broad invalidation lowers hit rates |
| **Read source** | QPS, p95/p99 latency, DB errors, stampedes | Detect concurrent origin reloads when caches chill |
| **Correctness** | Stale-read sampling, version mismatches, tenant-scope errors | Detect stale sources reloading cache |
| **L1 fan-out** | Nodes receiving invalidations, reconnects/missed messages | Clean Redis does not mean clean L1s |

**Do not rely solely on "Kafka consumer lag = 0."** That only indicates the consumer kept up with offsets in its measured scope; it does not verify that all right keys were deleted, mappings were error-free, L1 tiers were notified, or stale-fills didn't happen.

Tag metrics with **cache name, event type, connector/topic, error class**; avoid unbounded labels like `tenantId`, `productId`, or `userId`. For specific failures, keep access-controlled structured logs while omitting raw payloads and unnecessary PII.

### Minimum Alerts and Runbooks

- Connector/consumer stopped or lag exceeding threshold.
- CDC event rate drops abnormally while DB writes continue.
- Invalidation failures or DLQ > 0 beyond threshold.
- WAL/binlog retention approaching limit.
- Event-to-visible exceeds SLO.
- Hit rate drops sharply and DB QPS spikes after snapshot/replay/deploy.
- L1 subscribers disconnect or miss heartbeats.

Runbooks must trace: source → connector → broker → consumer → cache → read path; and define when to retry, replay, bump generation, clean cache safely, or fall back to origin reads.

## 14. Security and Data Minimization in CDC

Log-based CDC can expose **before and after row values**, including customer details, identifiers, or sensitive fields. Never treat CDC as a harmless internal topic.

Principles:

1. **Least privilege** for CDC accounts; restrict tables, schemas, and columns read where feasible.
2. **Restrict topics and consumers** allowed to receive events; enforce authentication and encryption in transit and at rest per policy.
3. **Minimize data before fan-out:** invalidation usually needs only event type, tenant ID, record ID, revision, and minimal metadata.
4. **Never dump raw CDC payloads** into general log systems; control log retention and access.
5. **Enforce tenant scope** when constructing invalidation keys; never use tenant-less IDs in multi-tenant caches.
6. **Authorize on GET:** a valid CDC event **does not authorize** a caller to read cached values.
7. **Plan schema changes:** table/column renames or event-format shifts can cause consumers to silently miss invalidations unless verified.

If a cache depends on permissions or revocation status, never assume "CDC will arrive soon" suffices for security decisions. Sensitive checks may require reading the authoritative source directly or checking versions synchronously per request.

## 15. When to Choose CDC, Outbox, or Direct Invalidation?

| System Characteristic | Design Direction to Consider |
| --- | --- |
| Multiple apps, batch jobs, and admin tools write to the same DB | **CDC** excels at capturing table-level changes across writers |
| One service owns all writes and needs fast reflection at write time | Post-commit invalidation may be simpler, paired with TTL fallback |
| Need **business-semantic events** like `OrderPaid`, `CustomerMerged` | **Transactional outbox** is often clearer than row events, since single-table CDC may not represent a full business action |
| Want to catch table edits from jobs bypassing the service | CDC supplements signals missed by application events |
| Caches depend on multiple tables, dynamic filters, or aggregates | Use adapters/dependency maps and generations; not just `DEL table:id` |
| Require immediate read-after-write with zero staleness | Async CDC alone is **insufficient**; need authoritative reads or version/fencing |
| Rarely changing data, long staleness OK, simple stack | Service-side invalidation/TTL may suffice without CDC complexity |

**CDC and outbox can be combined.** An application writes outbox rows in the same transaction as business updates, and a CDC connector relays the outbox rows; consumers receive business-meaningful events. This differs from reading every raw product-table row update and guessing business intent.

Before adopting, weigh infrastructure cost, offset/replay ops, schema evolution, lag, freshness, security, event volume, and outage procedures when connectors stall.

## 16. Case Study: Multi-Tenant Catalog With Redis and Caffeine

A catalog service has the following setup:

```text
PostgreSQL primary
  |-- Debezium CDC -> Kafka -> invalidation consumer
  |
  +-- Read replica (occasionally lags by 4 seconds)

API has 4 instances:
  Caffeine L1 per instance, 15-second TTL
  Shared Redis L2, 90-second TTL

Caches:
  productById:v3:t:<tenantId>:id:<productId>
  categoryPage:v2:t:<tenantId>:category:<id>:page:<n>
  productCount:v1:t:<tenantId>:category:<id>
```

An admin of tenant A moves `product-42` from category `bags` to `backpacks` and updates its price from 250,000 VND to 240,000 VND. The transaction commits. The CDC `UPDATE` event arrives in Kafka after 800 ms. The consumer group currently has 4 consumers, one per API instance; each consumer clears only its own local Caffeine cache.

**Answer the following:**

1. Why is one instance receiving the CDC event in a consumer group **insufficient** to clear all four Caffeine L1 caches?
2. Which cache keys must be evaluated for invalidation when both **`oldCategory`** and **`newCategory`** change? Why is deleting only one product key insufficient?
3. If Redis is cleared at `T=800ms` yet a read at `T=1s` hits the lagging replica, what can happen?
4. How do you prevent a request started before commit from writing the old version back into Redis after invalidation?
5. If the consumer crashes **after deleting Redis but before ack**, what must hold when the event is replayed?
6. If the connector is offline for 3 hours and required WAL segments are deleted before recovery, how should cache trustworthiness be handled?
7. Is an SLO of "99% of updates visible within 2 seconds" sufficient to authorize checkout pricing decisions from cache?
8. Which metrics prove the pipeline receives events, deletes the right keys, and end users actually observe fresh copies?

### Solution Hints

- **Consumer groups do not broadcast.** Use one consumer group to maintain shared Redis, paired with fan-out/TTLs or generations protecting all L1s, or an alternative subscription topology with matching guarantees.
- Invalidate product detail/cards, **both old and new category pages**, counts for both categories, and dependent search/sort caches if any. `before` and `after` fields define the scope.
- When replicas lag, **clearing cache is not enough**. Read primary, wait for replica revision, or verify version before filling if strict freshness is required.
- To prevent **stale fills**, use atomic generation/revision guards when strong guarantees are required; short TTLs only limit blast radius.
- Replaying an evict must be safe and idempotent; ack after successful execution, with retry/backoff and lag monitoring.
- Once a **log gap occurs**, never assume caches remain trustworthy; use namespace generations, controlled chilling, or reconciliation.
- Display pricing may accept a 99% SLO, whereas **checkout pricing** requires authoritative transactional validation.

### Checklist for Implementing CDC Invalidation

- [ ] Identify source tables, change types, and relationships to every derived cache key.
- [ ] Test `CREATE / UPDATE / DELETE / snapshot` events, record keys, `before`/`after`, PKs, and tenant changes.
- [ ] Define a contract converting raw CDC events into internal invalidation events with versioning and schema validation.
- [ ] Consumers handle replays/duplicates and ack **after** invalidation succeeds.
- [ ] Put retries, DLQ/quarantine, lag alerts, and log-loss runbooks in place.
- [ ] Distinguish shared Redis from per-instance Caffeine L1; design fan-out or suitable TTLs/generations.
- [ ] Address stale-fill races, replica lag, and delayed invalidations.
- [ ] Configure fallback TTLs, cold-cache/stampede plans, and business-accepted staleness limits.
- [ ] Measure commit-to-invalidate **and** commit-to-visible, not just Kafka consumer lag.
- [ ] Secure CDC data, strip PII from messages/logs, and enforce permissions before cache hits.

## Conclusion

**CDC lets you detect source changes even when they bypass application write methods**, emitting proactive invalidation signals instead of waiting for TTLs. However, CDC is an **asynchronous pipeline**: events can lag, replay, reorder, or drop during infrastructure outages. A correct system maps events to **the exact keys and derived data**, separates shared Redis from per-instance Caffeine, and manages replays, snapshots, replica lag, and stale-fill races. Combining CDC with **fallback TTLs, versions/generations where needed, stampede protection, and commit-to-visible observability** allows caches to cut latency and origin load while keeping freshness within true business tolerances.
