# Invalidating or Updating Cache After Successful Commit

## 1. Why Wait for Database Commit Before Touching the Cache?

In the **Transactions** chapter of the **DATA_CACHING** module, the problem is not merely writing data accurately into the database. The system must also guarantee that copies stored in **Caffeine**, **Redis**, or other cache layers do not serve data from a rolled-back transaction, while also not retaining stale data beyond the committed freshness limit.

Suppose `GET /products/42` returns cached product information. `PATCH /products/42/name` renames it from **A** to **B** in the database. If the cache is deleted **before the transaction commits**, a read request can reload A from the DB because B has not committed yet, and then keep A in the cache even after the transaction writing B succeeds:

~~~text
T1  Writer: BEGIN; UPDATE name = B (uncommitted)
T2  Writer: EVICT cache key 42
T3  Reader: cache miss; DB still shows A
T4  Reader: cache.put(42, A)
T5  Writer: COMMIT B
T6  Reader: cache hit A (stale)
~~~

If instead of deleting, the writer **puts B before commit**, the transaction might roll back and the cache still serves B even though the database never officially stored B.

This lesson explains two approaches **applied only after a successful commit**:

1. **Evict/invalidate:** delete a key or group of keys so subsequent requests reload committed data.
2. **Update/refresh:** place a newly committed copy into the cache with correctness and version-ordering checks.

The goal of DATA_CACHING remains **reducing latency and origin load** while controlling **cache keys, TTL, eviction, invalidation, cache stampedes, distributed cache consistency, and capacity**. After this lesson, you should be able to implement a safe write path using Spring transactions, choose between evict and update, and write tests covering commits, rollbacks, and network errors.

## 2. What Is the Commit Boundary, and What Does It Not Guarantee?

A database transaction may span multiple updates, checks, and audit writes. All changes in the same transaction commit or roll back according to the database's rules. **Standard Redis or Caffeine caches are not part of the same ACID transaction as the database.**

~~~mermaid
flowchart TD
    A[Receive update command] --> B[BEGIN transaction]
    B --> C[Validate and write DB data]
    C --> D{DB commit succeeded?}
    D -- No --> E[Rollback, do not apply new value to cache]
    D -- Yes --> F[After-commit action]
    F --> G[Evict key / group]
    F --> H[Or put new value with revision guard]
    G --> I[Reader miss reloads data]
    H --> J[Reader can hit new value]
~~~

Key points to remember:

| Stage | What Can Be Done? | Risks |
| --- | --- | --- |
| Before commit | Collect keys and dependency info, create event inside transaction, write outbox alongside DB | Do not expose uncommitted data to shared cache |
| Commit failed or rolled back | Discard invalidation/refresh tied to the uncommitted change | If deleted earlier, stale data may be reloaded at the wrong time |
| After commit | Evict or put per policy, emit/consume durable events | Redis failures, delayed events, concurrent readers loading stale copies |
| After commit but before all caches are processed | Stale cache hits can still happen | **After-commit does not equal strong read-after-write** |

There is a **gap** between DB commit time and when every cache copy stops returning old data. If the business requires users to immediately see their new version, dedicated consistency mechanisms are needed: reading an authoritative source after writing, revisions in keys, version watermarks, or bypassing the cache on appropriate flows.

TTL also does not prove a cache copy is always fresh: TTL starts from cache write time; a slow loader can write an old version **after** an evict and start a fresh TTL. LRU/eviction controls capacity, not value correctness.

## 3. Read Path, Write Path, and Invalidation Scope

In **cache-aside**, the application checks the cache first. On a miss, it reads the source and may populate the cache. On update, it writes to the DB first and then invalidates affected copies.

~~~text
READ:
  cache.get(key)
    -> hit: return shareable value
    -> miss: DB.load(key) -> cache.put(key, value) -> return value

WRITE:
  BEGIN
    validate + update DB
    identify dependent keys/groups
    write outbox event if durable emission is needed
  COMMIT
  AFTER COMMIT:
    evict or refresh affected copies
~~~

Detail key example:

~~~text
product-summary:v2:tenant=t17:id=42
~~~

If product names appear in category listings, a single rename can affect **multiple** keys:

~~~text
product-summary:v2:tenant=t17:id=42
category-list:v3:tenant=t17:cat=7:page=0:sort=name
search-list:v3:tenant=t17:q=keyboard:page=0
~~~

The system needs a dependency map, not just detail-key deletion. Moving a product from category 7 to 9 requires covering **both old group 7 and new group 9**, page/sort/locale variants, and related aggregates. Reads and deletes must normalize tenant, ID, and all dimensions affecting the value identically.

**Never use keys as an authorization layer.** Authentication and access checks must happen at a trusted point; a cache hit must never return data belonging to another tenant or user.

## 4. Two Post-Commit Choices: Evict vs. Update

### 4.1. Evict: Simple and Less Prone to Inconsistent Copies

After the DB saves B, delete the corresponding key:

~~~text
DB.commit(revision=12, name=B)
cache.evict(productKey)
next GET -> miss -> read B -> cache B
~~~

Advantages:

- The **query** path remains the single place constructing complete values/DTOs, avoiding writers building incomplete fields.
- For a specific key, re-deleting the same key is typically **idempotent**.
- Works well for complex DTOs or projections depending on multiple tables, languages, and view permissions.

Limitations:

- The first request after eviction pays reload cost; many concurrent misses risk a **cache stampede**.
- Does not itself prevent a reader that already loaded an older version before commit from writing it back after eviction.
- Delayed or lost events can let stale entries persist until TTL—or longer without TTL.

### 4.2. Update/Refresh: Fewer Misses, Requires a Revision Guard

Instead of deleting, after commit the application can write `ProductSummary(name=B, revision=12)` into the cache so subsequent requests hit immediately.

~~~text
DB.commit(revision=12, name=B)
afterCommit:
  cache.put(productKey, ProductSummary(B, revision=12))
~~~

The benefit is reducing cache misses and origin load after a write, especially for very hot keys or expensive reload queries. In return, the writer must construct **the exact value the read path produces**. A `ProductSummary` might include translated fields, converted prices, permission-scoped projections, or multi-table aggregates; missing a field makes the cached value inconsistent.

Crucially, **a plain put is an unconditional overwrite**. Two callbacks arriving out of order can overwrite new cache data with old data. To update safely under concurrency, values need a source revision and writes must perform an **atomic revision comparison**.

| Criterion | Post-Commit Evict | Post-Commit Update |
| --- | --- | --- |
| Need to build full value in writer | No | Yes, or must load authoritative projection after commit |
| Cost of read right after write | May miss and hit DB | Can hit immediately |
| Late old event arrives | Repeated delete usually only adds a miss | Can overwrite new version without a revision guard |
| Lists with many pages/sorts/locales | Group/generation eviction fits well | Hard to update every variant accurately |
| Initial simplicity | Usually easier to verify | More complex |
| Immediate read-after-write requirement | Not strictly guaranteed | Still not guaranteed across instances without coordination |

**Practical rule:** start with evict; switch to update only when measurements show significant benefit and projections, revisions, cache failures, and multi-instance behavior are handled.

## 5. Spring Cache: Proper Post-Commit Evict Example

### 5.1. Declaring the Cache and Read Path

Gradle dependencies for Spring Boot + Caffeine practice; add the Redis starter when switching to Redis:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.ben-manes.caffeine:caffeine")
    // Optional when deploying with Redis:
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
~~~

Caffeine configuration for a single JVM:

~~~java
@Configuration
@EnableCaching
public class LocalCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());

        return manager;
    }
}
~~~

Imports, entities, and repositories are omitted for clarity. `maximumSize` limits entry count (not RAM bytes); the 2-minute TTL is merely an experimental value and must be tuned to allowed freshness.

Read path:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

Here the Spring Cache key is `tenantId:productId`, such as `t17:42`; the cache name provides the provider-specific namespace. In real systems, tenant must come from a trusted authenticated context. `@Cacheable` applies through the Spring proxy; internal calls on the same object can bypass caching.

### 5.2. Writer Only Updates the DB in a Transaction and Publishes an Event

Java 17+ example using `record`; in practice, each top-level class/record has its own Java file:

~~~java
public record ProductChanged(
    String tenantId, long productId, long revision
) {}
~~~

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String tenantId, long productId, String newName) {
        Product product = repository.loadForUpdate(tenantId, productId);
        product.rename(newName);
        product.incrementRevision();
        repository.save(product);

        events.publishEvent(new ProductChanged(
            tenantId, productId, product.getRevision()));
    }
}
~~~

Assume `loadForUpdate` uses appropriate locking or optimistic concurrency, `incrementRevision` increments the revision in the DB, and all repository operations share the transaction. The event is **published inside the transaction**, while the listener in the next step executes only upon successful commit.

### 5.3. `@TransactionalEventListener(AFTER_COMMIT)` Listener

~~~java
@Component
public class ProductCacheInvalidation {
    private final CacheManager caches;

    public ProductCacheInvalidation(CacheManager caches) {
        this.caches = caches;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductCommitted(ProductChanged event) {
        Cache cache = caches.getCache("productSummary");
        if (cache == null) {
            throw new IllegalStateException("Missing productSummary cache");
        }

        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);
    }
}
~~~

Resulting flow:

- Transaction **commits successfully**: the listener triggers after commit and evicts `t17:42`.
- Transaction **rolls back**: the `AFTER_COMMIT` listener applies no cache change.
- Calling `events.publishEvent` **outside an active transaction**: by default `@TransactionalEventListener` is not triggered; `fallbackExecution` defaults to `false`.
- Process **crashes after commit before callback runs**: the in-memory event is gone and cannot replay; an outbox is needed if high reliability is required.

This listener clears only the detail cache of the **configured JVM or Redis**. It does not automatically discover dependent list/search groups, notify other JVMs, or turn DB + cache into an atomic transaction.

Spring notes:

1. `@TransactionalEventListener(AFTER_COMMIT)` is not `@Async` by default, yet still offers no durability guarantee. Adding `@Async` further delays completion and callback failures need dedicated monitoring.
2. When running an after-commit callback, some transaction resources may still be bound to the thread. If the callback **writes to the DB and must commit** another change, explicitly start a new transaction (`REQUIRES_NEW`); never assume a write inside the callback will auto-commit.
3. Cache eviction failures **cannot roll back** an already committed DB transaction. Define error reporting and retries without misleading clients into thinking the DB rolled back.
4. When using a transaction-aware `CacheManager`, verify how that specific manager behaves; never assume after-commit handles all errors without observability.

## 6. Why Combining `@Transactional` and `@CacheEvict` on the Same Method May Not Suffice

Easy to write, but requires verifying interceptor ordering:

~~~java
@Transactional
@CacheEvict(cacheNames = "productSummary", key = "#p0 + ':' + #p1")
public void rename(String tenantId, long productId, String name) {
    repository.rename(tenantId, productId, name);
}
~~~

`@CacheEvict(beforeInvocation = false)` defaults to running after the cache-advised method returns normally, yet **does not guarantee execution happens after DB commit**. The order between transaction interceptor and cache interceptor depends on configuration, proxies, and actual transaction boundaries.

Clearer ways to place the boundary:

| Approach | Suited For | Limitations |
| --- | --- | --- |
| `@TransactionalEventListener(AFTER_COMMIT)` | Single app or reliability levels tolerating in-process events | Lost on crash, must handle callback errors |
| `TransactionSynchronization.afterCommit()` | Explicitly registering work on the current transaction | Still a non-durable callback |
| Transaction-aware cache decorator/manager | Deferring certain `put/evict/clear` calls until successful commit | Not a DB+Redis transaction, API and config dependent |
| Transactional outbox + consumer | Replayability and multi-instance coordination | Lag, duplicates, needs idempotency/revisions |

With `@CachePut`, also check whether the method returns a **canonicalized** value and whether it is written **after commit**. Never wrap write commands with `@Cacheable`, as a cache hit would skip executing the write method. Splitting commands and queries into separate services is usually easier to reason about.

For nested transactional calls, an inner method with `@Transactional(propagation = REQUIRED)` can **join the outer transaction**, so its return does not mean the outer transaction committed. With `REQUIRES_NEW`, the inner transaction commits separately and can succeed even if the outer transaction later rolls back; events must attach to the right business boundary.

## 7. Rollbacks and Multi-Record Updates Inside One Transaction

### 7.1. Rollback Must Not Expose Uncommitted Values

~~~text
BEGIN
UPDATE product SET name='B'
INSERT audit_log ...
Constraint error -> ROLLBACK
Database still stores A
=> Do not put B; do not invalidate as if B committed
~~~

Using a properly phased listener, rolled-back events never invoke the after-commit handler. Invalidation might still happen from unrelated activity (TTL, eviction, concurrent updates), so tests only need to prove **rollback of the command produces no side effects caused by that command**.

### 7.2. Multiple Keys Depending on One Update

A transaction moving product 42 from category 7 to category 9:

~~~text
product-summary:tenant=t17:id=42
category-list:tenant=t17:category=7:*   // old group
category-list:tenant=t17:category=9:*   // new group
~~~

After commit, both list groups may change across pagination, sorting, and filtering. To safely clear groups, consider reverse group→key indexes, group generations, or controlled region clears; pattern-based Redis `SCAN` iterates incrementally and **does not** yield an atomic snapshot of the group.

Events should carry **both `oldCategoryId` and `newCategoryId`**; sending only post-commit data misses the old group. If thousands of keys are affected, mass deletion can trigger a cache stampede; track invalidated key counts and bound refreshes.

### 7.3. The Outermost Boundary Determines Commit

~~~text
outer @Transactional BEGIN
  inner REQUIRED: update product, publish ProductChanged
  inner returns normally
  outer hits error -> ROLLBACK
=> after-commit for the shared transaction does not run.
~~~

Never treat "writer method finished" as "DB committed." This is why hooking at the transaction boundary matters.

## 8. Race Conditions: Even Proper Post-Commit Deletion Can Produce Stale Data

### 8.1. Stale-Fill Race (Old Loader Overwrites After Evict)

| Time | Reader R | Writer W | Cache |
| --- | --- | --- | --- |
| t1 | Cache miss; starts reading version 10 (A) | | Empty |
| t2 | R received A, has not put yet | W commits version 11 (B) | Empty |
| t3 | R processing | After-commit evict key | Empty |
| t4 | R puts A | | **Version 10 reappears** |
| t5 | Next request hits A | | Stale |

Post-commit eviction removes the risk of evicting **before** commit, yet does not stop an old reader that already loaded data beforehand.

Mitigations depending on requirements:

- **Versioned keys:** embed an authoritative revision in the key; readers knowing revision 11 query only the revision 11 namespace.
- **Compare-and-set revision:** cache values carry a version and put only if `loadedRevision >= requiredRevision`; the check and write must be atomic across competing writers.
- **Read sufficiently fresh sources:** do not load from a lagging DB replica once the system already knows a newer revision exists.
- **Bypass the cache** on read paths requiring strong consistency if those conditions cannot be proved.

`@Cacheable(sync = true)` or single-flight reduces load when multiple requests miss simultaneously, **it does not automatically solve stale-fill between DB updates and loaders**. Nor does it turn Caffeine's in-process single-flight into a distributed lock.

### 8.2. Out-of-Order Update Callbacks

~~~text
W1: commits rev=11, name=B
W2: commits rev=12, name=C
Callback W2: cache.put(rev12=C)
Callback W1 (delayed): cache.put(rev11=B)
=> cache holds B if put does not check versions.
~~~

If the handler only **evicts**, a delayed W1 callback causes an extra miss without directly writing B. If the handler **updates**, an atomic revision guard is mandatory. Never perform separate `GET` then `SET` on Redis: two consumers could both read version 10, then version 12 puts first and version 11 puts second. Use atomic compare-and-set in Redis or an appropriate consistency mechanism.

For **group invalidation**, do not discard all older events merely because the product's version is lower than the latest version. An older category `7→9` event may still need to clear category 7 even if a `9→12` event arrived first. Inspect old/new dependencies or per-group revisions.

## 9. L1 Caffeine and L2 Redis: Post-Commit Must Reach the Right Tier

Caffeine is local to each JVM, whereas Redis can be a shared cache. Deleting Redis L2 **does not automatically clear** another JVM's L1.

~~~mermaid
sequenceDiagram
    participant A as Writer on JVM A
    participant DB as Database
    participant R as Redis L2
    participant L as Caffeine L1 on JVM B
    A->>DB: Commit revision=12
    DB-->>A: Commit succeeded
    A->>R: Evict product 42
    Note over L: JVM B L1 still has revision=11
    L->>L: L1 hits stale value
~~~

Choose freshness guarantees per system needs:

- **Multi-instance events:** broadcast notifications so each JVM clears L1. Redis Pub/Sub is fast, yet offline subscribers miss notifications; pair with TTL, version checks, or durable channels.
- **Short L1 TTL:** limits how long each entry persists, though useful only when L1 does not repeatedly reload stale entries from L2 and the business tolerates the stale window.
- **Version watermark/generation:** if a reader knows a newer version, never serve an older version from any tier.
- **Skip L1 for strictly fresh data:** choose simplicity when consistency cost outweighs latency gains.

When L1 pulls a value from L2, avoid granting it a new lifetime exceeding L2's **remaining TTL** if freshness relies on that lifespan. TTL/eviction policies and keys must align across both tiers. Spring's `CompositeCacheManager` does not automatically orchestrate L1→L2→DB read-through; use an adapter/service or a library whose behavior has been verified.

## 10. Recovering Crashes Between Commit and Invalidation: Transactional Outbox

`@TransactionalEventListener(AFTER_COMMIT)` is merely an in-JVM callback. If the application crashes after DB commit yet before evicting Redis, an in-memory event can be lost.

### 10.1. Writing Outbox Within the Data Write Transaction

**Transactional outbox** persists the business record and event in the same DB transaction:

~~~text
BEGIN
UPDATE products
  SET name='B', revision=12
  WHERE tenant_id='t17' AND id=42;

INSERT INTO outbox(event_id, event_type, product_id, revision, payload)
  VALUES ('stable-id', 'ProductChanged', 42, 12, '{...}');

COMMIT
~~~

After commit, a relay/CDC reads the outbox and publishes the event to a durable channel; the consumer applies invalidate/refresh and ACKs once required side effects finish.

~~~mermaid
flowchart LR
    W[Writer] --> DB[DB transaction]
    DB --> P[Update product]
    DB --> E[Insert outbox]
    P --> C[Commit]
    E --> C
    C --> RELAY[Outbox relay or CDC]
    RELAY --> BROKER[Durable broker]
    BROKER --> CONS[Consumer]
    CONS --> REDIS[Redis]
    CONS --> LOCAL[Caffeine across instances]
~~~

Outbox eliminates the gap "DB committed yet event never persisted." However, the relay may publish successfully and crash before checkpointing, re-emitting the event. Consumers must be **idempotent** and handle duplicates and out-of-order arrivals. Redis/Brokers can fail too; outbox does not turn DB + Redis into an atomic transaction.

Example event fields at minimum:

~~~json
{
  "eventId": "9c45a3ac-e118-4802-b5a2-f8a2943c02c4",
  "tenantId": "t17",
  "productId": 42,
  "revision": 12,
  "oldCategoryId": 7,
  "newCategoryId": 9,
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

`eventId` stays stable across replays, `revision` increases monotonically per product in the DB, and `oldCategoryId`/`newCategoryId` ensure both old and new groups are invalidated. Timestamps assist lag measurement, **never** replacing revisions for conflict resolution since clocks can skew.

### 10.2. Error-Handling and Retry Policy

| Failure | Handling | What to Monitor |
| --- | --- | --- |
| DB commit fails | Transaction rolls back both data and outbox | Transaction error rate |
| Crash after DB commit | Outbox event remains for relay replay | Unsent event age |
| Relay published without checkpointing | Duplicate publish possible; deduplicate/idempotent | Duplicate count |
| Redis evict fails | Do not ACK as success; retry/backoff | Errors, retries, lag |
| L1 subscriber offline | Replay via durable channel or fallback TTL/revision | Stale L1, consumer status |
| Event routed to DLQ | Investigate root cause, replay/reconcile | DLQ age, unprocessed event count |

Never mark an event "processed" **before** required side effects finish: crashing in the middle causes retries to skip unfinished work. If using a dedup store, coordinate the processed marker with side effects or keep steps idempotently replayable.

## 11. Testing Real Commits and Rollbacks in Spring

Unit tests invoking the listener directly do not prove Spring triggers the listener **after commit**. Integration tests running through the real transaction manager, cache manager, and production-compatible DB are needed.

A common pitfall: `@Transactional` on a test method normally tells Spring Test to **roll back after the test ends**. Because no commit occurs, `AFTER_COMMIT` listeners do not run. Use `TransactionTemplate` to explicitly commit/roll back, or configure test lifecycles clearly.

Test skeleton:

~~~java
@Test
void evictsOnlyAfterCommit() {
    ProductSummary initial = queries.getSummary("t17", 42L);

    txTemplate.executeWithoutResult(status -> {
        commands.rename("t17", 42L, "B");
        // TransactionTemplate has not committed inside the callback yet.
        // The AFTER_COMMIT listener must not have run here.
    });

    ProductSummary after = queries.getSummary("t17", 42L);
    assertThat(after.name()).isEqualTo("B");
}
~~~

This is an **illustrative skeleton**, not a standalone runnable test: it requires DB fixtures, imports, Spring beans, and observing query counts or cache misses. If the listener is `@Async`, await completion conditionally with a deadline rather than assuming callbacks finish before `TransactionTemplate` returns.

| Scenario | Test Setup | What to Verify |
| --- | --- | --- |
| Successful commit | Warm cache A, command updates DB to B and commits | Cache is evicted/put and API returns B |
| Rollback | Command throws before commit | B is not cached; no side effects from rolled-back change |
| Nested `REQUIRED` | Inner returns, outer rolls back | Listener does not run as if transaction committed |
| `REQUIRES_NEW` | Inner commits separately, outer rolls back | Side effect aligns strictly with inner boundary |
| Post-commit Redis timeout | Induce evict/put error | DB committed; retry and metrics trigger |
| Process dies right after commit | Crash before in-process callback | Outbox supports replay |
| Two updates out of order | W2 rev12 callback runs before W1 rev11 | Update does not overwrite newer version |
| Slow loader | Reader loads A, writer commits B + evicts, reader puts A | Stale-fill detected/blocked |
| Multi-instance | L1 A/B warm and Redis L2; writer on A | L1 B stays within freshness contract |
| Category change | Move category 7→9 | Detail, group 7, and group 9 refreshed |
| Mass evict | Clear hot key group, send concurrent requests | No stampede overloading DB |

Beyond asserting values, measure **DB query counts**, hit/miss ratios, and elapsed time from commit until APIs stop returning stale copies. One successful `evict` call alone does not prove multi-tier caches are synchronized.

## 12. Monitoring Operational Impact and Architectural Decisions

A post-commit strategy is judged on **both correctness and cost**:

| Metric | Value to Know |
| --- | --- |
| `commit_to_invalidation_ms` (p50/p95/p99) | How long after commit does the cache actually stop serving old data? |
| `stale_read_over_slo_total` | Did any response exceed committed freshness bounds? |
| `cache_invalidation_failed_total`, retry/consumer lag | Are post-commit side effects failing or lagging? |
| L1/L2 hit rate and post-update misses | Do evictions make the cache too cold? |
| DB read QPS, pool saturation, API p95/p99 | How do origin load and real latency shift? |
| Redis memory, JVM heap/GC, eviction | Does configuration exceed capacity budgets? |
| Keys/groups deleted per transaction | Is invalidation too broad or missing dependencies? |
| Duplicate/out-of-order events | Are idempotency and revision guards working? |

When using group generations, distinguish **logical invalidation** (readers switch to the new revision) from **physical deletion** (old entries remain in Redis until TTL/eviction). Many old generations can increase RAM usage even when no longer accessed.

To choose between evict and update, benchmark under **identical workloads**: no cache, cache-aside + post-commit evict, and cache-aside + revision-guarded put. Keep update frequency, instance count, and key distribution constant, testing warm caches, Redis failures, and miss bursts. An option with high hit rates whose staleness violates bounds fails DATA_CACHING's objective.

## 13. Comprehensive Practice Exercise and Self-Assessment

Build an application with `Product(id, tenantId, name, categoryId, revision)`, `GET /products/{id}`, and `PATCH /products/{id}/name`. Run one instance with Caffeine; then run two instances sharing Redis to observe differences between local and shared caches.

**Deliverables:**

1. Write a **data contract**: keys, TTL, freshness SLO, cacheable fields, and access control.
2. Implement **DB transaction + event publish + `AFTER_COMMIT` listener** to evict exact keys; test real commits and rollbacks.
3. Try **post-commit update** with a revisioned DTO; simulate out-of-order callbacks and block old-version puts.
4. Implement old→new category changes, invalidating affected list groups; avoid wiping all of Redis indiscriminately.
5. Address **stale-fill races** and simulate Redis failures, an offline JVM, and lost events; add outbox/retry/reconciliation as needed.
6. Write a **measurement report**: hit/miss, DB QPS, API p95/p99, invalidation time, and memory, along with the evict-vs-update decision.

**Self-check questions:**

- Why can evicting **before** DB commit leave old data back in the cache?
- Does `@CacheEvict(beforeInvocation = false)` automatically guarantee deletion **after commit**?
- Does `@TransactionalEventListener(AFTER_COMMIT)` run if the event is published outside a transaction?
- If the after-commit listener errors, can the database roll back?
- When W2 rev12 callback arrives before W1 rev11, how do put and evict differ?
- Why is clearing Redis L2 insufficient when Caffeine L1 exists on other JVMs?
- Do TTL, eviction, or `@Cacheable(sync = true)` prevent a reader from putting a stale copy after evict?
- How do you replay invalidations if the writer crashes right after DB commit?
- Why might a default rolling-back `@Transactional` integration test fail to exercise after-commit listeners?

**Conclusion:** Post-commit eviction or updates keep the cache respectful of transaction outcomes, yet do not automatically guarantee consistency when events lag, instances disconnect, or loaders run slowly. A complete design requires clear commit boundaries, accurate keys/dependencies, revision guards on updates, outbox or retries for durability, and metrics confirming improvements in latency, DB load, freshness, and capacity.
