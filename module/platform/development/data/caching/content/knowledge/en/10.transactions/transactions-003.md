# Risks of Publishing Data to Cache Before Commit

> **Chapter:** Transactions  
> **Module:** DATA_CACHING

An application stores product prices in a database and Redis. A developer writes: **update database → immediately write new price to Redis → return success**. This flow looks reasonable, yet the database may **not have committed** when Redis receives the new price. If the transaction subsequently rolls back, the database retains the old price while Redis has already published the new price to every other request. A transaction intended to leave no trace instead produced a wrong cached copy.

This lesson belongs to **DATA_CACHING**, a module on designing caches to reduce latency and origin load while maintaining correctness, freshness, and capacity. In the **Transactions** chapter, we focus on the boundary between **uncommitted in-transaction state** and **cached data already published to other readers**, then connect that to Caffeine, Redis, Spring Cache, TTL, invalidation, eviction, cache stampedes, and multi-instance operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **executing an UPDATE statement**, **SQL flush**, **successful commit**, and **publishing a cache entry**.
2. Explain why updating the cache before commit causes **dirty publication**, post-rollback inconsistency, or exposure of data that never existed in a committed state.
3. Recognize the symmetric risk when **deleting the cache before commit**, allowing another request to reload the old version.
4. Choose how to synchronize the cache after commit using orchestration, Spring transaction synchronization, `@TransactionalEventListener(AFTER_COMMIT)`, or an outbox.
5. Handle races between readers/loaders and writers, post-commit failures, multi-tier caches, and lagging read replicas.
6. Build concurrent tests and measure the latency from commit until the cache reflects new data.

## 2. What Does a Database Transaction Guarantee?

Consider a product price change:

~~~sql
BEGIN;
UPDATE products SET price = 149000, version = version + 1
WHERE tenant_id = 'acme' AND id = 42;
-- Additional checks, constraints, or operations may follow.
COMMIT;
~~~

Before the transaction commits, the price 149,000 VND may already exist in the **transaction's private state**, yet it is not necessarily visible to independent transactions. A transaction can end in `ROLLBACK` upon business-rule errors, constraint violations, deadlocks, timeouts, or exceptions triggering rollback per framework policy.

| Milestone | Meaning | Safe to Treat as Committed Data? |
| --- | --- | --- |
| Calling repository `save()` | May only record in the persistence context without issuing SQL. | **No.** |
| Flush/execute `UPDATE` | SQL has reached the database inside the transaction. | **No.** |
| Business method ends | Code inside the method finished running. | **Not necessarily:** the transaction may wrap outside the method and commit later. |
| Database confirms commit | Change is committed per the data source's guarantees. | **Yes**, per database contract. |
| Redis `SET`/`DEL` finishes | Cache changed on Redis. | Says nothing about database commit. |

**Critical boundary:** a database transaction typically **excludes** Redis, Caffeine, or other cache servers. Database transaction isolation does not automatically prevent other requests from seeing a cache `SET` executed too early.

### What Does "Publishing" Mean?

In this lesson, **publishing data to the cache** means creating/replacing an entry that other requests can read before the source transaction succeeds. Publication can happen through:

- Redis `SET`, `HSET`, or a shared cache API.
- Caffeine `put` in a JVM shared across multiple threads.
- Spring `@CachePut` or an explicit `Cache.put` call.
- Pushing uncommitted payloads into a near-cache, CDN, or another shared cache layer.

Even a local cache poses risk: **other threads in the same process** can see the value, and if those requests forward the result externally, uncommitted data leaks at the application level.

## 3. First Accident: Rollback Leaves the New Price in Cache

Suppose both the database and Redis initially hold version 8 at 159,000 VND.

~~~text
T1   Transaction A BEGIN.
T2   A UPDATEs database: price = 149000, version = 9 (uncommitted).
T3   A SETs Redis product:42 = {price:149000, version:9}.
T4   Request B GETs Redis and returns price = 149000 to the user.
T5   A encounters an error and ROLLBACKs.
T6   Database reverts to version 8, price = 159000.
T7   Redis still holds version 9 unless repaired.
~~~

Dangerous consequences:

1. **Request B observed uncommitted data.** Deleting Redis after rollback cannot retract the response B already sent.
2. **The cache contains invalid state** relative to the authoritative source.
3. Redis can keep returning wrong data until TTL expiry, invalidation, or corrective action.
4. If the data is prices, inventory, quotas, or access rights, the mismatch can cause wrong business decisions.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Database
    participant K as Redis / Cache
    participant R as Reader B
    W->>DB: BEGIN + UPDATE version 9
    Note over W,DB: Change is UNCOMMITTED
    W->>K: SET product:42 = version 9
    R->>K: GET product:42
    K-->>R: Uncommitted version 9
    W->>DB: ROLLBACK
    Note over DB,K: DB at version 8; cache still at version 9
~~~

This is not caused by an overly long TTL or a low cache hit rate. **The publication order is wrong.** Increasing TTL prolongs the impact; reducing TTL only narrows the bad window without **preventing requests from reading the uncommitted value right at T4**.

## 4. Second Accident: Deleting Cache Before Commit Reloads the Old Version

One team avoids an early `SET` by deleting the cache right after `UPDATE`, yet **before `COMMIT`**. That can also fail:

~~~text
T1   A BEGINs, UPDATEs database to version 9 (uncommitted).
T2   A DELs Redis product:42.
T3   Reader B gets a cache MISS.
T4   B reads database in its own transaction, seeing committed version 8.
T5   B SETs Redis product:42 = version 8.
T6   A COMMITs version 9.
T7   Redis still holds version 8 because there is no post-commit invalidation.
~~~

The delete at T2 intended to "invalidate the old copy" but happened **too early**. Request B had a window to **republish the old version** before the writer committed.

~~~mermaid
sequenceDiagram
    participant W as Writer A
    participant DB as Database
    participant K as Cache
    participant R as Reader B
    W->>DB: BEGIN + UPDATE version 9
    W->>K: DEL product:42 before COMMIT
    R->>K: GET product:42
    K-->>R: MISS
    R->>DB: SELECT (independent transaction)
    DB-->>R: Committed version 8
    R->>K: SET product:42 = version 8
    W->>DB: COMMIT version 9
    Note over K,DB: Cache may continue holding version 8
~~~

**Takeaway from both accidents:** both **cache updates** and **cache invalidations** should be bound to the **commit boundary**. "Deleting is safer than writing" holds only in limited respects (not injecting a new payload oneself); deleting **before commit** still creates stale-reload opportunities.

## 5. Another Trap: Reading Inside a Transaction and Caching Uncommitted Results

Command handlers are not the only source of trouble. Suppose a method executes inside a transaction:

~~~text
Transaction A BEGIN
  UPDATE products SET price = 149000
  call product reader to build response
  reader sees price 149000 from Transaction A itself
  cache.put(product:42, price 149000)
  exception in payment step -> ROLLBACK
~~~

Many databases allow a transaction to **read its own uncommitted changes**. That is valid inside the transaction, yet if the read result is immediately stored in a shared cache, uncommitted data escapes isolation.

A typical example is a `@Cacheable` read path triggered inside a write flow, or code calling `cache.get(key, loader)` where the loader fetches data within the current transaction. On a miss, the loader can place the uncommitted version into the cache.

**Mitigation:** control when an **entry is published** on every code path, not only those with an explicit `cache.put`. For read paths inside a write transaction, avoid caching intermediate results, use a transaction-scoped cache, or publish only after commit once the value is confirmed valid to share.

## 6. Four Outcomes When a Transaction Ends

| Database Outcome | Cache Operation Outcome | Interpretation | Handling to Consider |
| --- | --- | --- | --- |
| **Rollback** | Cache untouched | Desired outcome for uncommitted changes. | Return write error; existing valid cache may still be served. |
| **Rollback** | Cache updated with new value | **Dirty publication.** | Must repair cache, though exposed responses cannot be recalled. |
| **Commit** | Cache update/invalidate succeeded | Good in simple cases. | Still consider read–write races, replicas, and derived keys. |
| **Commit** | Cache update/invalidate failed | Source is new, cache may be stale. | Retry/outbox/fallback TTL; do not claim the database rolled back. |

The last two states share a **non-atomic gap** between database commit and cache commands. Moving cache operations after commit eliminates one class of bugs, **it does not turn database + Redis into one shared transaction**.

A network failure while receiving the `COMMIT` result can also leave a **commit outcome unknown** state from the client's perspective: do not assume rollback merely because the ACK was lost. Verification/idempotency mechanisms per the system's write protocol are needed.

## 7. Foundational Principle: The Database Is the Authoritative Source

In standard **cache-aside**:

1. Validate conditions and write data to the database inside a transaction.
2. **Only after a successful commit**, initiate publishing or deleting the corresponding cache entries.
3. Ensure every related cache key is updated or invalidated per the consistency policy.
4. If cache synchronization fails, record the error and trigger recovery according to the chosen guarantee level.

~~~mermaid
flowchart TD
    A[Receive write request] --> B[Begin transaction]
    B --> C[Validate constraints and write DB]
    C --> D{Commit succeeded?}
    D -->|No| E[Rollback / handle error; do not publish new cache value]
    D -->|Yes| F[Execute or schedule post-commit cache action]
    F --> G{Cache sync succeeded?}
    G -->|Yes| H[Read path uses new version or misses to reload]
    G -->|No| I[Retry / outbox / alert / fallback per contract]
~~~

**Note:** if a write request is merely queued asynchronously without committing yet, returning `202 Accepted` may be more accurate than `200 OK saved`. Do not enforce "reads after ACK must see the new version" if the ACK only confirms job acceptance; the API contract must state its exact meaning.

## 8. Spring: `@Transactional` Does Not Make the Cache Part of the Transaction

With Spring Boot using Spring Cache, two examples are easily misunderstood:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;
    private final CacheManager cacheManager;

    public ProductService(ProductRepository repository,
                          CacheManager cacheManager) {
        this.repository = repository;
        this.cacheManager = cacheManager;
    }

    @Transactional
    public void changePrice(String tenantId, Long productId,
                            BigDecimal newPrice) {
        repository.updatePrice(tenantId, productId, newPrice);

        // DANGER: the method is still inside the transaction.
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Missing cache");
        }
        cache.put(tenantId + ":" + productId,
                  new ProductDto(productId, newPrice));

        // A subsequent failure can still roll back the entire DB transaction.
        verifyOtherBusinessConstraints();
    }
}
~~~

`@Transactional` coordinates transactions across **resources enlisted with that transaction manager**. A direct `Cache.put` to standard Caffeine or Redis **does not automatically wait for commit**. Constructing a stripped-down `ProductDto` also risks missing fields if the real cache holds full DTOs—here it only illustrates the timing boundary.

### Do `@CachePut` and `@CacheEvict` Automatically Run After Commit?

Never assume that:

- `@CachePut` executes the method and writes the return value into the cache by key.
- `@CacheEvict` with `beforeInvocation = false` executes eviction **after the method completes successfully**.
- **"After the method" does not equal "after the transaction committed"** if an outer layer manages the transaction or interceptor ordering differs from expectations.
- `beforeInvocation = true` even deletes the cache **before the method executes**, which is even less suitable when post-commit invalidation is required.

For example, an outer service opens a transaction, calls a bean with `@CacheEvict`, and continues processing; eviction can happen while the outer transaction **remains open**. Verify transaction boundaries, interceptor order, proxies, and provider execution rather than inferring from annotation names.

### Note on Self-Invocation

With standard Spring proxy AOP, a method in the same bean directly calling another method annotated with `@Transactional` or `@CacheEvict` typically **bypasses the interceptor**. When implementing, structure services so calls pass through the Spring proxy or coordinate via framework-supported patterns; do not rely on annotations without testing runtime behavior.

## 9. Basic Safe Pattern: Post-Commit Events

In a Spring application with database transactions, you can publish an event inside the write method and handle the cache only in the **`AFTER_COMMIT` phase**:

~~~java
public record ProductChanged(
    String tenantId, Long productId,
    long committedVersion) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(
            String tenantId, Long productId, BigDecimal price) {
        long newVersion =
            repository.updatePriceAndReturnVersion(
                tenantId, productId, price);

        // Published inside transaction; listener runs only AFTER_COMMIT.
        publisher.publishEvent(
            new ProductChanged(tenantId, productId, newVersion));
    }
}

@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    public ProductCacheListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Missing productDetails cache");
        }
        cache.evict(event.tenantId() + ":" + event.productId());
    }
}
~~~

In this example, the repository performs a versioned update inside the transaction; application types and imports are assumed present. When the transaction **rolls back**, an `AFTER_COMMIT` listener normally **does not process the event**. When commit succeeds, the listener runs after the commit point to evict the corresponding detail entry.

**Limitations to state explicitly:**

1. An in-process listener is not a durable queue. The process can crash **after commit but before the listener executes**.
2. If Redis/Caffeine fails, the listener can fail while source data is **already committed**.
3. If the event dispatcher is configured asynchronously, ordering, retries, and latency must be understood separately.
4. `@TransactionalEventListener` binds by default to an active transaction; without a matching transaction, delivery behavior differs from the transactional path (unless fallback is intentionally configured).
5. During the after-commit phase, transaction resources may still be bound to the thread; if the listener needs to **write to the database in a new transaction**, specify a new boundary (such as `REQUIRES_NEW`) rather than expecting a post-commit DB write to commit with the finished transaction.
6. The example only evicts the **detail key**. Dependent list/search/count keys must be handled separately.

This is a good way to **get timing right** within one process, not a durable event delivery or cluster-wide consistency solution.

## 10. Transaction-Aware `CacheManager`: Deferring Cache Operations

Spring provides mechanisms such as `TransactionAwareCacheManagerProxy` so supported cache operations (e.g., `put`/`evict`/`clear` through the wrapper) are **deferred until the after-commit phase** of the active Spring transaction.

Idea:

~~~text
Service opens transaction
  -> DB UPDATE
  -> cache.put(...) via transaction-aware wrapper
  -> wrapper records operation, DOES NOT publish yet
  -> transaction COMMITs
  -> post-commit callback executes cache.put(...)
~~~

Distinctions to keep in mind:

- This is **application-side coordination**, not two-phase commit between the database and cache.
- It does not guarantee durable retries of cache operations if the process crashes after commit.
- APIs requiring an immediate return value such as `putIfAbsent` or `evictIfPresent` may **not be deferrable** in the same way due to their immediate-execution semantics.
- The cache provider, wrapper, and transaction-aware usage must be tested under rollback and concurrent contention.
- Holding a **reference to the underlying raw cache** and calling `put` directly can bypass the transaction-aware wrapper.

**Selection guideline:** use the wrapper when a concise solution is needed for known cache operations; use `AFTER_COMMIT` events to express post-commit actions explicitly; use **outbox/CDC** when sync intent must survive crashes. Do not treat them as completely interchangeable names.

## 11. When High Reliability Is Required: Transactional Outbox

Suppose the database commits successfully, then the server crashes **before calling Redis DEL**. Redis may keep the stale entry for the entire TTL. If the requirement is merely "best effort," this failure may be conditionally acceptable; if **synchronization events must reliably retry**, use a **transactional outbox**.

### Typical Flow

~~~mermaid
sequenceDiagram
    participant API as Command service
    participant DB as Database
    participant P as Outbox publisher
    participant K as Redis / Cache
    API->>DB: BEGIN
    API->>DB: UPDATE product version 9
    API->>DB: INSERT outbox ProductChanged(v9)
    API->>DB: COMMIT both product and outbox
    DB-->>API: Commit OK
    P->>DB: Read committed outbox
    DB-->>P: Event ProductChanged(v9)
    P->>K: Evict / bump generation
    K-->>P: Processed
    P->>DB: Mark event sent/processed
~~~

Critical property: **the record change and the outbox event insert share the same database transaction**. If the transaction rolls back, neither the record change nor the event exists. On successful commit, the event persists durably and a publisher can read it again after process restart.

### Pseudocode

~~~java
@Transactional
public void changePrice(String tenantId, long id, BigDecimal price) {
    long newVersion =
        repository.updatePriceAndReturnVersion(tenantId, id, price);

    outboxRepository.insert(new OutboxEvent(
        UUID.randomUUID().toString(),
        "ProductChanged",
        tenantId,
        id,
        newVersion
    ));
}
~~~

`OutboxEvent` is a conceptual application type. A separate publisher reads unprocessed events and performs invalidation with retries, backlog monitoring, and dead-letter/alerting on overdue items.

### At-Least-Once Delivery and Redelivery

The publisher may update the cache successfully yet crash **before marking the outbox record complete**, causing the event to be re-emitted. Thus consumers must be **idempotent** or safely handle duplicates:

- `DEL key` is generally idempotent regarding deletion outcome, though a delayed DEL event can cause extra misses.
- Overwriting the cache with an old event's payload **is unsafe** if a newer event was already applied.
- Processing an `INCR generation` event twice bumps generation more than intended; while not necessarily serving old data, it creates extra misses. To increment strictly once per event, use deduplication/an event ledger or an ordered generation token from the source.
- Use `eventId`, `aggregateVersion`, and version comparisons to prevent regressions and handle replays.

**Outbox protects event publication; it does not automatically provide strong consistency.** Between commit and consumer processing there remains a **stale window**. Reads requiring read-your-writes or strict freshness need additional barriers/read paths.

## 12. CDC: Deriving Events from Committed Changes

**Change Data Capture** reads the database's committed change log and generates invalidation events without forcing the application to call Redis during transactions.

Potential advantages:

- Events stem from committed source changes.
- Reduces the chance of forgetting to emit an event in a code path, provided table/log coverage is configured completely.
- Log readers can resume from saved checkpoints.

Trade-offs:

- Requires operating connectors, offsets, retries, and lag monitoring.
- Must map table changes to **dependent cache keys**; knowing only row IDs is insufficient for list/aggregate queries.
- Multi-table/multi-statement transaction events may need ordering and grouping.
- Consumers can still lag, reprocess duplicates, or need coordination during Redis outages.

**CDC differs from transaction-aware caches:** CDC originates from committed database changes; wrappers merely defer certain cache calls inside the application process. Both have distinct use cases.

## 13. Redis: `SET` and `DEL` Are Individually Atomic, Not Shared Transactions with the DB

Redis commands can execute after commit:

~~~redis
# Option 1: delete so the next read loads from source.
DEL tenant:acme:product:42

# Option 2: update with latest confirmed DTO and TTL.
SET tenant:acme:product:42 '{"id":42,"price":149000,"version":9}' EX 300
~~~

These two commands are **alternatives**, not necessarily invoked in sequence. `DEL` is usually suitable when the full fresh DTO is unavailable; `SET` can reduce misses if the fresh value is ready and trustworthy.

**A Redis command applying atomically inside Redis does not mean the database and Redis commit atomically together.** Redis `MULTI/EXEC` groups Redis operations; it **does not include independent database transactions**. If `SET` runs inside a DB transaction that later rolls back, Redis does not roll back along with it.

### Value Ordering Across Concurrent Writers

Even if all `SET` operations run **only after commit**, a race still exists:

~~~text
Writer A: DB commits version 9; prepares to SET cache version 9.
Writer B: DB commits version 10; SETs Redis version 10.
Writer A: due to network delay, SETs Redis version 9 last.

Cache ends up at version 9 even though database is at version 10.
~~~

This is a **post-commit stale overwrite**, distinct from pre-commit dirty publication. If you choose post-commit cache updates under concurrent writers, adopt a version-aware policy:

1. Carry a source-guaranteed ordered version in the cache payload.
2. Permit publishing only a version no lower than the highest valid known version.
3. Use atomic compare-and-set at the cache store (appropriate script/transaction), avoiding separate "GET check → SET" if preventing races.
4. Account for keys removed by TTL/DEL: **absence of a version in cache does not mean the incoming version is the latest at the source**. Generation/fencing or ordered event streams may be needed.

With event-driven `DEL` only, replayed old events can raise misses while avoiding "writing backward"; however, they still do not solve races with readers that already loaded old values.

## 14. Caffeine: Local Caches Also Suffer Dirty Publication

Caffeine typically runs inside a single JVM:

~~~java
Cache<String, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();

// Wrong if called inside an uncommitted transaction
// and the new value reflects unconfirmed changes:
cache.put("tenant:acme:product:42", uncommittedDto);
~~~

Other threads in the same JVM can read `uncommittedDto` immediately. Neither `maximumSize` nor `expireAfterWrite` prevents this. Each instance's Caffeine cache is also independent:

~~~text
Instance A: puts/invalidates product:42.
Instance B: still holds the old copy in its own Caffeine.
Instance C: has not received the event from the writer yet.
~~~

**A post-commit cache action on A does not mean all instances are synchronized.** When local L1 sits in front of Redis L2, define how invalidations/updates reach each L1 and bound staleness via TTL/versioning.

### Should You Use a Temporary In-Transaction Cache?

If business processing genuinely needs to reuse uncommitted data **strictly within the same transaction**, keep temporary state in a private object/context isolated from other requests and discard it on rollback. Never place it in an application-wide cache before commit. Publish only after the transaction succeeds and the value is confirmed valid.

## 15. Post-Commit Race: An Old Loader Can Republish Stale Data

Moving `DEL` after commit is essential, yet **does not eliminate all races**:

~~~text
T1  Reader A cache MISS, starts SELECT and reads snapshot version 8.
T2  Writer B commits database version 9.
T3  B DELs cache product:42.
T4  Reader A finishes slowly and SETs cache version 8.
T5  Reader C GETs cache -> may receive version 8.
~~~

Here B invalidated **properly after commit**, yet A still causes **stale repopulation** from its earlier load. Approaches:

| Mechanism | Idea | Limitation |
| --- | --- | --- |
| **Short TTL and measured stale budget** | Old copy eventually expires. | Does not prevent an immediate post-write read from seeing stale data. |
| **Key/group generation** | Loader reads the generation-tagged key **before** loading; after update new requests use another generation. | Needs a sufficiently fresh generation source and cleanup of old keys. |
| **Version-aware cache writes** | Reject publishing results older than the valid watermark. | Needs atomic compare/write and handling of absent keys. |
| **Source read with commit watermark** | For RYW requirements, skip replicas/caches below the target version. | Raises primary load or replica wait time. |
| **Same-scope read–write coordination** | Coordinate loads and updates to avoid hazardous overlaps. | Local locks do not span instances; contention risk. |

Do not confuse `single-flight` with protection against this race. Single-flight only coalesces **concurrent requests missing the same key**; it does not prevent a stale loader from writing after an invalidation.

## 16. Multi-Step, Multi-Table, and Multi-Key Transactions

Moving a product from category `keyboard` to `accessory` may update:

- The `products` row.
- Category mapping tables.
- Counts/summaries or audit records.
- Detail cache `product:42`.
- List caches for **both old and new** categories.
- Related search, ranking, and reporting caches.

If code deletes the `keyboard` cache after the first update but before the full transaction commits, other requests can reload the old list; if the transaction rolls back, that invalidation was wasted work and can leave the cache exposing mixed state.

**Better design:** collect needed **old/new values** during the transaction, persist source changes, and emit **one post-commit business event** to update the entire related cache group.

~~~json
{
  "eventId": "evt-42-9",
  "type": "ProductChanged",
  "tenantId": "acme",
  "productId": 42,
  "oldCategory": "keyboard",
  "newCategory": "accessory",
  "version": 9
}
~~~

For lists, sorts, and filters, invalidating only keys **currently containing** the product is insufficient: after the change, the product may **newly satisfy** a predicate and belong in the results. Thus, group/predicate dependencies or versions/generations are needed for derived results.

## 17. Special Cases: Negative Caches, Nulls, and DELETE

Three scenarios prone to bugs when transactions have not committed:

| Source Operation | Published Too Early | Possible Bug |
| --- | --- | --- |
| **INSERT** | Writing `FOUND` before commit. | Readers see an entity that does not truly exist; transaction rolls back yet cache stays FOUND. |
| **DELETE** | Writing `ABSENT`/`DELETED` before commit. | Readers receive 404 even if the delete ultimately rolls back. |
| **UPDATE** | Writing new DTO before commit. | Readers see uncommitted state potentially violating end-of-transaction constraints. |

Only touch the cache after commit, and maintain explicit policies for **negative caching**:

- `ABSENT` only means the source **successfully confirmed no data exists**, distinct from a cache miss.
- After creating an entity, an old `ABSENT` sentinel must be deleted or replaced with the new record.
- After deleting an entity, a stale `FOUND` entry must no longer be served when the contract requires freshness.
- Loader errors/timeouts must never be treated as `ABSENT` or an empty list `[]` and cached as success.
- For DELETEs, if a version is needed after the row disappears, consider a **tombstone/event watermark** to distinguish "deleted" from "never existed."

Sensitive transactional data (balances, inventory, quotas, permissions) generally requires checking and updating **at the authoritative source** at the decision point; caching assists reads rather than replacing DB atomicity.

## 18. Post-Commit Read-Your-Writes: Does the Writer See Their Own New Version?

A common UX requirement: a user who just saved successfully must **read back their own written data** (*read-your-writes*, RYW).

Running `DEL` after commit alone is insufficient if:

- The next read hits an instance still holding a **stale Caffeine L1**.
- Redis misses, yet the loader queries a **replica that has not applied the commit**.
- A slow reader just **wrote a pre-commit copy back into the cache**.
- Derived caches (search/reports) have not yet processed the event.

A workable contract:

~~~text
PUT /profile returns committedVersion = 12 after commit.
GET /profile from the same session carries minRequiredVersion = 12.

If cache has version >= 12: usable if authorization and other rules pass.
If cache version < 12: bypass and read primary or a replica at the watermark.
If >= 12 cannot be reached before deadline: return temporary error, never stale data
  when RYW is a mandatory guarantee.
~~~

Thus, **post-commit invalidation** reduces stale probability and lowers cost for subsequent reads, while **version/session barriers** verify freshness per request requiring the guarantee. RYW does not require seeing exact version 12 if a newer version 13 validly committed.

## 19. When Cache Synchronization Fails After Database Commit

Suppose a product price transaction committed version 9, but Redis times out on `DEL`. This state is fundamentally different from a transaction rollback:

~~~text
Database: COMMITTED version 9.
Redis:    DEL timed out; uncertain whether key was deleted.
API:      Cannot claim the database did not write.
~~~

The system needs a clear **response contract**:

1. If the API only promises DB commit, it may return write success while clearly recording delayed cache sync and running recovery; ensure critical read paths do not rely on the stale entry.
2. If the API promises "after ACK, all reads see the new version," it must not return an ACK implying fulfillment when the system cannot guarantee it; use an appropriate consistency protocol or return status reflecting actual bounds.
3. If an after-commit callback throws an exception, the request might receive an error even though the database **already committed**. Blind client retries can cause duplicate writes unless commands are idempotent.
4. Track failed events, outbox backlogs, backoff retries, alerts, and reconciliation when Redis/cache recovers.

**Never attempt to undo a committed transaction by "throwing an exception and assuming the DB will roll back."** If business logic needs to reverse a change, that is **a new compensating business action**, not an automatic rollback of the prior transaction.

## 20. Comparing Cache and Commit Synchronization Approaches

| Approach | Avoids Pre-Commit Publication? | Durable Across Post-Commit Crash? | Points to Verify |
| --- | --- | --- | --- |
| Calling `cache.put` directly inside `@Transactional` | **No** by default. | No. | Uncommitted data leaks, rollbacks. |
| `@CacheEvict(beforeInvocation=true)` | **No**. | No. | Evicts even before write logic runs. |
| `@CacheEvict` after method | **Uncertain** if an outer transaction stays open. | No. | Proxy/interceptor order and outer transactions. |
| Service calls cache **after transaction returns and commits** | Yes, if boundaries are structured properly. | **Not by default**. | Crash between commit and cache call. |
| `@TransactionalEventListener(AFTER_COMMIT)` | Yes, tied to the matching Spring transaction commit. | **Not by default**. | Crash, cache errors, callbacks. |
| Transaction-aware `CacheManager` wrapper | Defers supported operations until after commit. | **Not by default**. | Non-deferred APIs, raw cache references, callbacks. |
| Transactional outbox + consumer | Yes, event written in same source transaction and processed post-commit. | **Has event persistence/retry** when implemented properly. | Duplicate events, ordering, lag, cache races. |
| CDC from commit log | Captures committed changes. | Depends on log retention/offsets/consumers. | Lag, event mapping, ordering. |

**No approach in this table automatically gives the database and Redis a shared atomic commit** or prevents all stale reads. Guarantees also depend on cache reads, database replicas, and races with concurrent loaders.

### Why Not Default to Distributed Transactions?

A multi-system commit coordination protocol can carry heavy operational cost, and not all cache providers support participating as transaction resource managers. Usually, caches are rebuildable layers backed by an authoritative source; **post-commit + outbox/CDC + version barriers where required** is easier to operate, though it must be verified against actual consistency requirements.

## 21. Practice: Writing Rollback and Concurrency Tests

### Test A: DB Rollback Must Not Introduce New Value into Cache

~~~text
Given: DB product:42 version 8; cache product:42 version 8.
When:
  Start transaction changing to version 9.
  Force an exception causing transaction rollback.
Then:
  DB remains version 8.
  Cache does not contain version 9.
  Concurrent readers never observed version 9.
~~~

Checking only that **the cache eventually ends up back at 8** is insufficient! An implementation that "writes 9 before commit, rolls back, and rewrites 8" may still **have exposed 9** to readers in between. Inject read requests **before rollback**.

### Test B: Pre-Commit Deletion Causes Stale Reload

~~~text
Given: DB + cache at version 8.
When:
  Writer opens transaction and updates to version 9 (uncommitted).
  Delete cache product:42.
  Another reader MISSes, SELECTs version 8, and SETs cache version 8.
  Writer COMMITs version 9.
Then:
  Without post-commit invalidation, cache may remain at version 8.
~~~

Use latches/barriers to enforce this exact ordering. Sequential "update then read" tests will not catch this bug.

### Test C: `AFTER_COMMIT` Events

~~~text
Scenario 1: transaction commits -> listener evicts key.
Scenario 2: transaction rolls back -> listener does not evict key.
Scenario 3: commit finishes, Redis fails -> DB stays committed; log/alert/retry triggered.
Scenario 4: crash after commit before listener -> verify outbox/CDC mechanism
            when contract demands durable event delivery.
~~~

### Test D: Stale Repopulation Even With Post-Commit Invalidation

~~~text
T1: Reader A starts loading version 8, pauses before SET.
T2: Writer B commits version 9.
T3: B invalidates key after commit.
T4: Release Reader A to SET version 8.
T5: Verify requests needing RYW do not receive version 8;
    with version-aware writes, cache does not regress.
~~~

### Test E: Multi-Instance + Replica

~~~text
Instance A writes primary and commits version 12.
Instance B still holds Caffeine version 11.
Read replica has only applied version 11.
Writer's session requires minVersion = 12.

Expectation: read bypasses stale cache/replica and reads fresh source
or returns an error per contract—never returns version 11.
~~~

### Additional Test Matrix

| Case | Verification |
| --- | --- |
| INSERT then rollback | Do not publish `FOUND` for a nonexistent entity. |
| DELETE then rollback | Do not publish false `ABSENT`/tombstone. |
| Two writers commit version 9 then 10, events arrive reversed | Prevent version 9 cache update from overwriting version 10. |
| Outbox event redelivered | Consumer handles safely without needlessly bumping generations. |
| Category updated old → new | Invalidate **both old and new groups** after commit. |
| Caffeine L1 and Redis L2 caches | After commit, tiers sync per chosen guarantee level. |
| Loader reads lagging replica after DEL | Do not cache stale copy violating freshness/RYW. |
| Transaction rolls back on constraint/deadlock | No post-commit updates/invalidations fire. |
| Cache store down | DB outcome is clear; outbox/retry/alerts fire. |
| Many cache keys deleted at once | Single-flight/capacity limits prevent origin load spikes. |

## 22. Operational Observability

A system may pass functional tests cleanly yet still serve stale data under load. Observe at least:

| Metric | Meaning |
| --- | --- |
| `db_commit_total`, `db_rollback_total` | Know how many transactions actually succeeded/failed. |
| `cache_after_commit_update_total` / `evict_total` | How many cache operations executed after commit. |
| `cache_sync_failure_total` | Count of cache sync failures when DB committed. |
| `commit_to_invalidation_lag` | p50/p95/p99 duration from commit until cache reflects invalidation. |
| `outbox_pending`, `outbox_retry_total` | Backlog and retries when durable event delivery is required. |
| `stale_cache_read_total` or version mismatch | Requests receiving/observing entries older than known source watermark. |
| `cache_hit/miss`, `origin_load_total` | Effect of invalidation on read efficiency and DB/API load. |
| `singleflight_join_total`, `inflight_loads` | Cache stampede behavior after mass key deletion. |
| `redis_latency`, Redis errors, heap/GC | Cache infrastructure cost. |
| Read/write API p50/p95/p99 | Sync overhead on user latency. |

Do not use raw user IDs, tokens, or every cache key as metric labels due to high cardinality and exposure risk. Aggregate by cache name, endpoint group, operation type, and consistency tier.

### A Useful Measurement

Suppose there are 1,000 write transactions per minute. In one measurement window:

~~~text
Successful commits:        1,000
Post-commit cache sync OK:   997
Cache sync error/transient:    3
Outbox pending after 1 min:    2
Commit->invalidate p95:       80 ms
Commit->invalidate p99:      450 ms
~~~

These are **illustrative figures**, not default SLOs. If the business contract requires every read immediately after ACK to see new data, even an 80 ms stale window may be unacceptable; version barriers or sufficiently fresh sources are required. If only eventual convergence within seconds is required, these figures may be acceptable with retries and monitoring.

## 23. Case Exercises

### Exercise 1 — Save Does Not Equal Commit

Inside `@Transactional`, code calls `repository.save(product)` then `cache.put(key, product)`, and subsequently hits an exception causing rollback. Why is it wrong to say "`save` already finished so the cache has the right data"?

**Hint:** `save` might not even have flushed, and even a flush has not committed. An external cache already published changes that could roll back. Publish only after commit.

### Exercise 2 — `CacheEvict` Before Commit

A method is wrapped inside an outer transaction. The method annotated with `@CacheEvict` completes normally and deletes the key; the outer transaction runs several more steps before committing. What bug can another reader cause?

**Hint:** the cache miss leads to reading the old DB version, refilling the old version before commit. "After method" does not mean "after commit."

### Exercise 3 — Redis and the Database Are Two Systems

A developer wraps Redis `SET` inside `MULTI/EXEC` and assumes that when the database rolls back, Redis will automatically roll back too. Is that assessment correct?

**Hint:** no. Redis transactions cover only Redis commands; they do not join an independent DB transaction.

### Exercise 4 — Commit Succeeds, Listener Fails

The database committed version 10; the `AFTER_COMMIT` listener times out calling Redis `DEL`. Should the DB transaction be considered rolled back? What should be done?

**Hint:** no. The DB has committed. Record the failure, use retry/outbox and monitoring, and provide read paths guaranteeing contract freshness.

### Exercise 5 — Post-Commit Delete Still Yields Stale Data

Reader A reads version 8, Writer B commits version 9 and runs `DEL` properly after commit, and then A runs `SET` version 8. Is moving `DEL` after commit enough?

**Hint:** not enough. This is stale repopulation; generation, version-aware writes, or read barriers are required.

### Exercise 6 — Two Writers and Out-of-Order Events

The version 11 event is processed before the version 10 event. If the consumer `SET`s the value from the event, why can the system still break even though both events fired after commit?

**Hint:** a late old event can roll back the cache. Ordering/versioning/fencing is needed; post-commit event emission does not inherently guarantee delivery order.

### Exercise 7 — Rollback Test That Misses the Bug

A test verifies "when the transaction rolls back, Redis ends up with the old price." The implementation earlier `SET` the new price and then restored the old price upon rollback. Does this test prove there is no dirty publication?

**Hint:** no. A reader can observe the new version between the two steps; concurrent tests targeting the pre-commit window are needed.

## 24. Pre-Production Checklist

- [ ] Clearly define the **successful commit** point and the meaning of the write API's ACK.
- [ ] Do not publish DTOs or negative-cache results produced from an uncommitted transaction into shared caches.
- [ ] Do not unconditionally `SET` or `DEL` before commit when the cache must reflect committed data.
- [ ] Verify `@CachePut`, `@CacheEvict`, `@Transactional`, interceptor ordering, and actual self-invocation behavior.
- [ ] Put a **post-commit** cache mechanism in place: method orchestration, transaction-aware wrapper, or `AFTER_COMMIT` events.
- [ ] Where losing events after a crash is unacceptable, use **outbox/CDC** with retries, replay, and backlog monitoring.
- [ ] Include event IDs, versions, tenants, and old/new dependencies when invalidating result sets.
- [ ] Consumers handle duplicate and out-of-order events safely, preventing stale overwrites.
- [ ] Protect against old loaders republishing results after invalidation.
- [ ] Account for L1/L2 caches, Redis, and Caffeine across instances in the consistency policy.
- [ ] Read replicas/indexes must not silently refill stale copies in violation of RYW requirements.
- [ ] Negative caches, null/empty values, and INSERT/DELETE are handled with explicit states.
- [ ] Configure reasonable TTLs/evictions, without treating TTL as proof of correctness.
- [ ] Protect the source with single-flight, timeouts, and backpressure after invalidation bursts.
- [ ] Test rollbacks + concurrent readers **inside the pre-commit window**, not only final state.
- [ ] Measure commit-to-invalidation lag, stale responses, cache sync failures, p95/p99, and origin metrics.

## Summary

**Publishing data into a cache before a transaction commits is a consistency-boundary bug.** The database can roll back while Redis/Caffeine keeps the new entry or another request already observed the uncommitted value. **Deleting the cache before commit** can also cause other readers to miss and reload the old copy. Therefore, in standard cache-aside, handle updates/invalidations **after a successful commit** using clear code boundaries, Spring `AFTER_COMMIT`/transaction-aware caching, or transactional outbox/CDC when durability is required. Remember that **races still exist after commit**: late events, Redis failures, old loaders writing back stale data, lagging replicas, and other instances' L1 caches still holding entries. Enforcing strict freshness requires combining versioning/generation, sufficiently fresh read sources, and read-your-writes contracts. Measure success by **incorrect/stale reads, commit-to-invalidation lag, origin load, latency, and failure recoverability**—not cache hit rate alone.
