# Cache Invalidation When Origin Data Changes

In Redis cache design, **cache invalidation** is the operation that prevents a cached copy from continuing to be served after the origin data has changed. It is part of the **data consistency** problem: Redis answers fast, yet the origin database or source service decides which value is authoritative.

This lesson focuses on applications using Redis as a cache for business data (products, profiles, permissions, query result lists), combined with database transactions, Java, and change events. The goal is to design a cache deletion or replacement mechanism whose latency, failure modes, and consistency boundaries are clearly explainable.

## 1. Why Must Cache Be Invalidated?

Suppose an API reads product 42's price from the `products` table and stores it in Redis under `catalog:product:vn:42` for five minutes. When staff update the price in the database, the Redis entry still holds the old price until it is deleted, replaced, or its TTL (time to live) expires. The system can return outdated information even though the origin write transaction succeeded.

Origin changes are not limited to single-row `UPDATE` statements. Consider at least four impact scopes:

- **Direct changes:** updating price, name, inventory, or order status; delete the cache key by ID.
- **Relational changes:** moving a product's category or reassigning a user role; may affect both old and new list pages.
- **Aggregate changes:** adding an order can invalidate daily revenue caches, leaderboards, and statistics.
- **Permission or policy changes:** revoking access or locking an account; tolerating even a brief stale window can create security risks.

Three concepts to distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| TTL / expiration | Redis treats a key as expired after a duration | `SET ... EX 300` |
| Invalidation | Application actively invalidates a cached entry when the origin changes | `DEL catalog:product:vn:42` |
| Eviction | Redis drops a key under memory policy, usually from `maxmemory` pressure | Key removed even though origin did not change |

TTL is a useful safety net, but cannot replace identifying **which events make cached entries wrong**. Conversely, a single cache deletion command is not enough to guarantee strict consistency under concurrent requests.

## 2. Choose Consistency Requirements Before Choosing Techniques

Different data types tolerate different levels of staleness. A design must state explicitly: how long users may see stale values, when reads must hit the origin, and what happens if an invalidation event fails.

| Data | Typical Target | Design Suggestion |
| --- | --- | --- |
| Product descriptions, rarely changing content | Short-lived staleness acceptable | Cache-aside, delete after commit, finite TTL |
| Listing pages, filters, aggregate metrics | Eventual consistency within measurable lag | Dependency-based invalidation, outbox events, TTL |
| Checkout pricing, balances used to authorize transactions | Must verify exact values at decision time | Read/verify at authoritative source in transaction; Redis assists lookup |
| Revoked access permissions | Depends on security policy and max revocation window | Check trusted origin or policy versioning, short cache TTL, and revocation flow |

**Eventual consistency** means the cache may temporarily diverge from the origin and converges once entries are invalidated or expire. **Read-your-writes** means a user who just updated data observes the new value on subsequent reads; this can be achieved by bypassing cache for the writing session/flow or checking origin versions. **Strong consistency** across all reads requires synchronous coordination with the authoritative source; `DEL` and TTL alone cannot provide it.

Example measurable target: "99% of product update events are applied to the cache within two seconds." That is an **invalidation latency** target, not an absolute guarantee that zero requests will read a stale price.

## 3. Baseline Flow: Cache-Aside and Delete After Commit

**Cache-aside** puts loading and invalidation responsibility in the application. Read path: fetch from Redis; on miss, read origin, populate cache with TTL, and return. Write path: update origin inside a transaction; only after the transaction **commits successfully** do you delete the related Redis keys.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as API
    participant R as Redis
    participant DB as Origin DB
    U->>API: GET /products/42
    API->>R: GET catalog:product:vn:42
    alt Cache hit
        R-->>API: ProductView
    else Cache miss
        R-->>API: nil
        API->>DB: SELECT product 42
        DB-->>API: Current record
        API->>R: SET key JSON EX 300
    end
    API-->>U: ProductView
    U->>API: PATCH /products/42
    API->>DB: BEGIN; UPDATE; COMMIT
    DB-->>API: Commit succeeded
    API->>R: DEL catalog:product:vn:42
    API-->>U: Updated
~~~

Illustrative Redis commands (JSON values for readability):

~~~redis
GET catalog:product:vn:42
SET catalog:product:vn:42 '{"id":42,"price":120000,"version":7}' EX 300
TTL catalog:product:vn:42
DEL catalog:product:vn:42
GET catalog:product:vn:42
~~~

Here `EX 300` sets a 300-second lifetime. `DEL` removes the key and returns the count actually deleted; returning 0 when the key does not exist is an acceptable outcome for an invalidation call. `UNLINK` also removes the key from the keyspace immediately while reclaiming memory asynchronously in the background, useful for very large values.

**Why delete after commit?** Deleting cache **before** commit allows another request to miss, read the uncommitted old value from DB, and repopulate stale cache. If the write transaction rolls back, deleting before commit also causes unnecessary cache misses. Deleting after commit is the right default order, though failure windows and race conditions remain.

### When Post-Commit Redis Deletion Fails

The DB and Redis are separate systems. A committed DB transaction cannot automatically roll back just because Redis `DEL` timed out. If the process crashes between commit and `DEL`, stale cache can survive until TTL expires. Therefore:

1. Set finite TTLs on keys that can become stale.
2. Measure and log invalidation failures instead of silently swallowing failed `DEL` calls.
3. When changes must **never be silently missed**, write an event into a **transactional outbox** in the same DB transaction (Section 6).
4. For flows requiring immediate read-your-writes after an update, query the origin or bypass cache per app rules.

Never treat "DB commit + Redis DEL" as one atomic transaction; Redis `MULTI/EXEC` coordinates only Redis commands, not external database commits.

## 4. Race Conditions: Deleting in Order Can Still Serve Stale Data

The trickiest scenario occurs when a **cache-filling read** overlaps a source update:

| Time | Reader A | Writer B | State |
| --- | --- | --- | --- |
| t1 | `GET` Redis → miss | | Key absent in Redis |
| t2 | Reads DB and receives version 7 | | A holds old result |
| t3 | | Writes version 8, commits | DB is now v8 |
| t4 | | `DEL` Redis key | Key absent in Redis |
| t5 | `SET` v7 into Redis with TTL | | **Cache repopulated with v7** |
| t6 | Next request reads Redis → v7 | | Stale read occurs |

Because A read DB before B committed yet wrote Redis after B deleted, "always delete after commit" **does not eliminate** this race. Another variant occurs when an app reads from a lagging DB replica and caches old data right after receiving a fresh update event.

Ways to mitigate or control this risk:

- **Zero staleness allowed:** read from origin at decision steps, or verify current `version`/revision with the authoritative source before accepting cached values. Querying DB version on every read reduces caching gains; weigh against consistency needs.
- **Versioned keys:** use keys like `catalog:product:vn:42:v8` when readers know a trustworthy current version. Version v7 may remain in Redis unused until TTL cleans it up. The challenge is fetching and propagating the new version promptly across processes.
- **Per-key fill and invalidation coordination:** use generation/fencing tokens or version checks before accepting a cache fill. Design write and read paths together; a bare `SET NX` lock does not establish cross-DB-and-Redis consistency.
- **Bounded staleness window:** shorter TTLs, outbox lag monitoring, and refresh workflows. Practical when business logic tolerates brief staleness.

The **double delete** trick (delete after write, sleep briefly, delete again) reduces the odds of stale fills from in-flight readers, yet the wait time is only a latency guess; it cannot eliminate all unfavorable execution schedules. Never rely on it as a strict consistency mechanism.

## 5. Organizing Keys for Accurate Invalidation

A single product change can affect far more keys than its ID key:

~~~text
catalog:product:vn:42
catalog:category:vn:shoes:page:1:sort:newest
catalog:category:vn:discount:page:1:sort:newest
catalog:featured:vn:homepage
catalog:stats:vn:active-products
~~~

If a product moves from category `shoes` to `discount`, you must invalidate **both the old and new category** caches; deleting only `catalog:product:vn:42` leaves stale list pages behind. Before coding event handlers, build a **dependency map between change types and cache families**:

| Origin Event | Potentially Affected Cache Groups |
| --- | --- |
| `ProductPriceChanged` | Product detail, price-sorted/filtered lists, related promotions |
| `ProductCategoryChanged` | Product detail, old and new category lists, category stats |
| `ProductDeleted` | Detail, search/listings, collections, existence caches |
| `UserRoleRevoked` | User effective permissions, permission caches, affected sessions |

Three common scope-management strategies:

1. **Delete predetermined keys:** cheap, simple, easy to test; prefer when affected IDs or pages are known explicitly.
2. **Maintain dependency index / cache tags:** when writing an aggregate result, record which source keys it depends on; on update, look up affected keys. Dependency indexes themselves need TTL management, size bounds, synchronization, and cleanup.
3. **Group version/generation:** keys embed a data generation or live under a versioned namespace; after changes, reads switch to the new generation. Requires a reliable version source and clear generation rollover rules.

Avoid running `KEYS catalog:*` in production for bulk deletes: it scans the whole keyspace and can stall Redis. `SCAN` iterates incrementally to limit per-call blocking, but does not give a consistent key snapshot under concurrent writes and is no substitute for explicit dependency tracking.

With Redis Cluster, keys can span different hash slots; multi-key commands and Lua scripts operate only on keys satisfying cluster slot rules. Use hash tags like `{tenantId}` only when co-locating keys in one slot is truly required, since packing too many keys of one tenant into a single slot skews load.

## 6. From Direct Handling to Transactional Outbox

### 6.1. Simple Pattern with Java and Spring

This snippet illustrates **component coordination**; `ProductRepository`, `CachePort`, and `ProductView` are application domain types. `CachePort` can wrap Spring Data Redis `GET`, `SET` with TTL, and `DEL`.

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;
    private final CachePort cache;

    public ProductQueryService(ProductRepository repository, CachePort cache) {
        this.repository = repository;
        this.cache = cache;
    }

    public ProductView get(String tenantId, long productId) {
        String key = "catalog:product:" + tenantId + ":" + productId;
        ProductView cached = cache.get(key);
        if (cached != null) {
            return cached;
        }
        ProductView fresh = repository.load(tenantId, productId);
        cache.put(key, fresh, Duration.ofMinutes(5));
        return fresh;
    }
}

public record ProductChanged(String tenantId, long productId) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(ProductRepository repository,
                                 ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(String tenantId, long productId, BigDecimal newPrice) {
        repository.updatePrice(tenantId, productId, newPrice);
        publisher.publishEvent(new ProductChanged(tenantId, productId));
    }
}

@Component
public class ProductCacheInvalidator {
    private final CachePort cache;

    public ProductCacheInvalidator(CachePort cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged event) {
        String key = "catalog:product:" + event.tenantId()
                   + ":" + event.productId();
        cache.delete(key);
    }
}
~~~

`@TransactionalEventListener(AFTER_COMMIT)` ensures the listener fires only once the origin transaction commits. This fits small projects and non-critical caches. However, the listener runs in-process; if the JVM crashes or Redis fails post-commit, **no durable queue guarantees event replay**. Also, the code only deletes the detail key; list caches must follow the dependency map in Section 5.

### 6.2. Outbox: Guaranteeing Replayable Invalidation Info

For multi-instance systems or flows that cannot drop events, write **the source change and an outbox event in the same DB transaction**.

~~~sql
BEGIN;

UPDATE products
SET price = :new_price, version = version + 1
WHERE tenant_id = :tenant_id AND id = :product_id;

INSERT INTO outbox_events (
    event_id, event_type, tenant_id, aggregate_id, payload, created_at
) VALUES (
    :event_id, 'ProductPriceChanged', :tenant_id, :product_id,
    :payload_json, CURRENT_TIMESTAMP
);

COMMIT;
~~~

Example event payload:

~~~json
{
  "eventId": "e4c1a8d0-1f2a-4ed0-9e8f-bd21a6f3c4e5",
  "type": "ProductPriceChanged",
  "tenantId": "vn",
  "productId": 42,
  "version": 8,
  "oldCategoryId": "shoes",
  "newCategoryId": "shoes"
}
~~~

In production, verify `UPDATE` affected the expected row, enforce tenant/authorization checks, and read the real committed `version` from DB before building the payload. If zero rows were updated, do not emit a success event.

A worker (or CDC + broker) reads the outbox and executes:

~~~text
1. Receive ProductPriceChanged(eventId, productId, version, ...).
2. Resolve exact cache keys and key groups affected.
3. DEL / UNLINK those keys; on Redis error, log failure and retry.
4. Mark outbox row processed only after invalidation succeeds.
5. Prune processed outbox rows per retention policy.
~~~

Outbox closes the **event-loss gap between DB commit and event emission**. It does not make DB and Redis atomic nor eliminate event propagation lag. Workers must assume **at-least-once** delivery: duplicate events can arrive, so deletions must be idempotent. Running `DEL` on an already-deleted key is safe. If workers **overwrite cache values** from event payloads instead of deleting, enforce ordering via `version` so older late-arriving events never replace newer data.

Systems can pair **best-effort synchronous deletion after commit** (for low normal-case latency) with **outbox retry** (for disconnect recovery). When read-your-writes is mandatory, still read from origin or verify versions on the writing path.

### 6.3. Where Other Approaches Fit

| Approach | Behavior | When Applicable |
| --- | --- | --- |
| Cache-aside + delete | App deletes cache on DB write; next read refills | Easy to manage per-ID keys |
| Write-through | All changes flow through a write layer updating DB and cache | Requires controlling all write paths; still handles dual-system partial failures |
| Event-driven invalidation | Update events trigger worker deletions | Multiple consumers or lag monitoring needed |
| Transactional outbox + consumer | Event recorded in origin transaction; consumer retries safely | Post-commit updates must not be dropped |
| TTL-only | Wait for cache expiration | Rarely changing data tolerating TTL staleness; often still paired with active invalidation |

Do not rely on Redis **keyspace notifications** as the source of truth for DB changes: they fire on **Redis key operations** using fire-and-forget Pub/Sub, dropping messages when subscribers disconnect. Plain Redis Pub/Sub also cannot replace a durable outbox/broker when retries after outages are required.

## 7. How TTL, Cache Misses, and Multi-Layer Caches Interact

**TTL must always align with the data contract.** Writing a key at 10:00 with `EX 300` lets it serve until roughly 10:05 unless deleted. Yet a 5-minute TTL **does not guarantee at most 5 minutes staleness from DB commit** under all conditions: an in-flight reader can refill old data post-deletion, or a lagging DB replica can populate stale data into fresh cache. Evaluate the entire read, write, and origin-replication chain.

Implementation rules:

- **Set TTL on write:** `SET key value EX seconds`; plain `SET key value` strips prior TTL unless a TTL-preserving option is intentionally used.
- **TTL jitter:** spread expirations across keys (e.g., 270–330s where acceptable) to avoid thousands of simultaneous misses.
- **Stampede protection:** coalesce concurrent misses on the same key (singleflight) or use a bounded-timeout fill lock with safe release; handle expired locks and late results. This reduces origin load, not staleness on its own.
- **Negative caching:** store "not found" markers only when business rules allow; keep TTL short and invalidate upon record creation. Distinguish "not found" from "DB error".
- **Multi-layer caches:** when using JVM in-process cache (L1), Redis (L2), CDNs, or API gateways, invalidate every affected layer. Deleting Redis does not purge copies alive in other JVMs.
- **Replica lag:** querying a DB replica immediately after an update event may fill stale values. For freshness-sensitive data, read the primary or use DB-compatible version/freshness checks.

With sliding TTL (extending expiration on each read), continuous traffic can keep stale entries alive indefinitely; avoid sliding TTL for data needing strict age caps.

## 8. Observing and Testing Correctness

Effective cache design measures **correctness and freshness**, not just hit rate. Useful signals include:

| Metric / Log | Question Answered |
| --- | --- |
| Latency from DB commit to successful key deletion | How fast does cache reflect updates? |
| Oldest outbox event age, retry count, backlog | Are any invalidation events stuck? |
| `DEL`/`UNLINK` errors, Redis timeouts, handler errors | Did any invalidations fail to complete? |
| `cache_hit`, `cache_miss`, origin load time | Is cache delivering value without overloading DB? |
| Returned data `version`/`updatedAt` vs. origin (sampled) | Is cache serving unexpected stale values? |

For each change event, log at least `eventId`, event type, `tenantId`, entity ID, origin version, affected key groups, commit timestamp, deletion timestamp, and retry count. Never log sensitive values or raw PII.

Integration tests should cover these cases:

| Scenario | Expected Outcome |
| --- | --- |
| Two consecutive reads, no updates | First misses and loads DB; second hits Redis |
| Update commits cleanly, Redis up | Affected keys deleted; next read gets new value |
| Transaction rolls back | No post-commit event fired; cache remains consistent with origin |
| DB commits, Redis disconnected | Unprocessed outbox event waits for retry; never falsely marked deleted |
| Duplicate or out-of-order events | Deletions are idempotent; cache overwrites never regress newer versions |
| Concurrent miss during update | Run schedule t1–t6 from Section 4 and verify promised consistency |
| Product category change | Detail cache, old category, new category, and aggregates all updated |
| Multiple instances with L1 cache | Every affected instance invalidates or expires per policy |
| Record deleted / recreated after negative cache | Does not return perpetual "not found" from stale negative entry |
| Consumer paused long then resumed | Clears backlog; alerts fire when lag breaches SLO |

To deliberately catch race conditions, place a barrier in integration tests: Reader A reads DB v7 before writing Redis; let Writer B commit v8 and delete cache; then allow Reader A to write cache v7. This exposes bugs that sequential tests routinely miss.

## 9. Design Case Study: Product Price Updates

Suppose a catalog service uses Redis to cache product details and search listings. The price update API handles 100 calls/sec while two app instances read the DB. Requirement: detail pages tolerate brief staleness, but **checkout pricing must be exact when creating an order**.

Appropriate design:

1. Catalog pages use cache-aside with finite TTL and `tenantId` in keys to prevent cross-tenant leaks.
2. On price updates, the DB transaction updates `price` and `version` while inserting `ProductPriceChanged` into the outbox. Workers delete detail keys and affected price-filtered/sorted list caches.
3. To lower normal-case lag, the write service may also attempt post-commit cache deletion while the outbox retains retry responsibility. Never report "Redis deleted" if the Redis call fails.
4. Checkout reads or verifies authoritative price inside the order-creation transaction and freezes the accepted price on the order line; never trust Redis-cached or client-submitted prices.
5. Track p95/p99 invalidation lag, outbox age, failed deletions, and sampled stale-version read rates.

Extension exercise: add a `ProductCategoryChanged` event carrying `oldCategoryId` and `newCategoryId`; list affected keys to delete, then simulate a consumer receiving two category-change events in reverse order. Explain why key deletion causes extra misses at worst, whereas payload overwrites risk corrupting state with stale data.

## 10. Pre-Production Checklist

- Identify the **authoritative source**, acceptable staleness, and steps requiring fresh origin data.
- Map **change types → affected cache keys/groups**, including aggregates, deletions, and relational moves.
- Enforce **origin commit → invalidation** ordering with retries for Redis or process failures.
- Where events must never be dropped, implement **outbox/CDC/durable broker** with deduplication, retries, and backlog alerts.
- Set appropriate TTLs and account for refill races, replica lag, negative caching, L1 caches, and stampedes.
- Test concurrency, rollbacks, timeouts, duplicate/out-of-order events, and multi-instance setups.

### References

- Redis, [SET command](https://redis.io/docs/latest/commands/set/) — how `EX` and `KEEPTTL` affect key lifetimes.
- Redis, [DEL command](https://redis.io/docs/latest/commands/del/) and [UNLINK command](https://redis.io/docs/latest/commands/unlink/) — key removal mechanisms.
- Redis, [Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — limits of Pub/Sub-based event emission.
