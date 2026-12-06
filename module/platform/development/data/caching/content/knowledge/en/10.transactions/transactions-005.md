# Handling Rollbacks and Cache Entries Created Inside Transactions

## 1. Why Database Rollbacks Alone Are Not Enough to Protect the Cache

A **database transaction** groups read/write operations under rules such as atomicity, consistency, isolation, and durability (ACID) as provided by the database management system. When a transaction **rolls back**, uncommitted data changes belonging to that transaction do not become committed database data.

**Caches usually sit outside that transaction boundary.** A `cache.put(K, V)` operation may write to Caffeine RAM or send a `SET` command to Redis immediately. If the program runs a cache command while the transaction is still uncommitted and the database later rolls back, the new value can remain in the cache and be served to other requests.

In the **Transactions** chapter of **DATA_CACHING**, the goal is to leverage caching to reduce latency and origin load while maintaining data correctness, freshness, and capacity. This lesson analyzes cache changes originating **within transactions**, commit/rollback timing, deferring cache effects, and limitations when using Caffeine, Redis, and Spring Cache.

After this lesson, you should be able to:

1. Explain why **database rollbacks do not automatically roll back caches**.
2. Distinguish dirty cache writes from an **update command** versus uncommitted data cached by a **read/load inside a transaction**.
3. Choose the right timing for `put`, `evict`, or invalidation events—specifically **after successful commit**.
4. Know the benefits and limits of `@TransactionalEventListener` and `TransactionAwareCacheManagerProxy` in Spring.
5. Recognize the gap between database commit and cache invalidation, races from in-flight loaders, and when to apply outbox/versioning.

## 2. Three States to Distinguish

For record `product:SKU-42`, suppose the database currently holds:

```text
Committed DB:  price = 1,590,000, version = 10
Current cache: price = 1,590,000, version = 10
```

An active transaction may alter the price to `1,690,000`, yet **that is not yet a committed version**.

| State | Database | What Should Shared Cache Reflect? |
| --- | --- | --- |
| Before transaction starts | `V10` committed | May retain `V10` per freshness contract |
| Inside transaction updating to `V11` | Transaction may read `V11` itself; other requests do not necessarily see it | Must not publish `V11` to all requests before commit |
| Transaction commits successfully | `V11` committed | Controlled update/evict so new reads converge to `V11` |
| Transaction rolls back | `V11` never became committed; source remains `V10` | Must not allow `V11` to be treated as committed data |

**Visibility of a value must rest on transaction state and consistency contracts**, not merely when a cache command happened to be called.

### Key Terms to Know

- **Commit:** confirming a transaction's changes at the database via the DBMS mechanism.
- **Rollback:** discarding uncommitted changes of a transaction; previously committed data remains the source of truth.
- **Dirty/uncommitted cache value:** a cached value reflecting uncommitted changes of a transaction.
- **Read-your-writes:** within an appropriate scope, the updating actor can read back its own change; this **does not require** publishing uncommitted values into a shared cache.
- **After-commit side effect:** effects external to the database (such as invalidation or event emission) executed after commit succeeds.
- **Transaction-aware cache:** an integration layer that can defer certain cache writes/deletes until transaction commit; it does not mean the cache and database share one ACID transaction.

## 3. Bug 1: Writing Uncommitted Data to Cache Followed by Rollback

Suppose a service updates the database and cache inside a transaction:

```text
BEGIN TRANSACTION
UPDATE product SET price = 1690000 WHERE sku = 'SKU-42'
cache.put("SKU-42", price=1690000)
-- business error occurs, transaction ROLLBACKs
ROLLBACK
```

In the database, the new price is not committed. Yet if `cache.put` writes directly to shared cache storage, it **is not automatically undone**.

```mermaid
sequenceDiagram
    participant W as Writer / transaction
    participant DB as Database
    participant C as Shared cache
    participant R as Other reader
    W->>DB: BEGIN, UPDATE price = V11
    W->>C: PUT K = V11 (before commit)
    C-->>W: Written to cache
    R->>C: GET K
    C-->>R: HIT V11 (uncommitted)
    Note over W: Business validation error
    W->>DB: ROLLBACK
    Note over DB: Source remains V10
    R->>C: GET K again
    C-->>R: May still return V11
```

**Consequence:** Another reader can observe `V11` even though it **was never committed**; the data persists after rollback depending on TTL, eviction, and subsequent cache repairs.

### Why Deleting Cache on Caught Exceptions Is Still Unsafe

An intuitive patch:

```text
try:
    updateDatabase()
    cache.put(K, V11)
catch:
    cache.evict(K)
    rollback()
```

Problems:

1. **Exposure gap:** other requests could already read `V11` before `catch` runs.
2. **Catch never runs:** the process crashes or is killed before compensation runs.
3. **Concurrent writes:** another transaction committed `V12` and cached `V12`; the old rollback handler evicting the key can wipe out the valid new version.
4. **Framework-driven rollback:** a transaction can be marked rollback-only, fail at commit time, or roll back via the transaction interceptor after the business method exits.

Therefore, **never publish uncommitted data intending to revoke it on rollback**. A better approach is keeping such data out of shared caches altogether or deferring publication until a committed milestone.

## 4. Bug 2: An In-Transaction Read Pushes an Uncommitted Snapshot Into Cache

`@CachePut` and manual `put` calls are not the only culprits. A cached read inside a transaction can also be hazardous.

Suppose a transaction updates a product and then calls a cached method:

```text
BEGIN
DB UPDATE K = V11                     -- uncommitted
getProduct(K)                         -- cache miss
    repository.findBySku(K)           -- same transaction may see V11
    cache.put(K, V11)                 -- shared cache immediately gets V11
ROLLBACK                               -- database reverts to V10
```

Depending on isolation level and query path, a transaction can usually **read its own modifications**. If that read result is stored into a shared cache, requests outside the transaction can see uncommitted data—even when the cache was originally intended only for read requests.

### Old Snapshots Read Inside Transactions Also Require Care

Conversely, under isolation levels such as repeatable read / snapshot isolation, a read transaction can keep seeing an **old snapshot** while another transaction has already committed a newer version. If we publish that snapshot to the cache **after the read transaction commits**, it can still be **older than the source's newer state**.

Thus:

- Deferring `put` until after-commit stops **publishing data from rolled-back transactions**.
- Yet after-commit **does not prove the published data is the latest version system-wide**.
- To prevent slow loaders from overwriting newer versions, you also need **versions**, **generations/epochs**, *fencing*, or appropriate concurrency checks.

## 5. Bug 3: Deleting Cache Before Commit Inadvertently Reloads Stale Data

Even when the operation is `evict` rather than `put`, timing still matters:

```mermaid
sequenceDiagram
    participant W as Writer W
    participant DB as Database
    participant C as Cache
    participant R as Reader R
    W->>DB: BEGIN, UPDATE to V11 (uncommitted)
    W->>C: INVALIDATE K too early
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: Committed V10
    R->>C: PUT K = V10
    W->>DB: COMMIT V11
    Note over C: Cache may still hold V10
```

Reader R did nothing wrong: when it read, the database had not committed and returned `V10` under normal isolation. Yet unless W invalidates **again after commit**, the cache can remain stale.

If W **rolls back** instead of committing, `V10` remains correct, while premature deletion caused unnecessary cache misses and extra origin load.

For cache-aside, a helpful rule is **commit source data successfully, then invalidate related caches**. That ordering is safer in many scenarios, though remaining gaps and races are addressed later.

## 6. Decision Matrix by Transaction Outcome

| Action | Transaction Commits | Transaction Rolls Back | Warning |
| --- | --- | --- | --- |
| Write database | Changes become committed data | Changes inside transaction are discarded | Outcome depends on the real transaction boundary |
| Direct `cache.put` inside transaction | Cache may contain new value before commit | Cache **can still contain** rolled-back value | No DB + cache atomicity |
| Direct `cache.evict` inside transaction | Causes misses before source commits | Cache cleared despite no source change | Reloading old value creates races |
| Defer `cache.put` to **`AFTER_COMMIT`** | Writes cache after commit | Deferred command is not executed | Still must guard against stale values and cache write errors |
| Defer `cache.evict` to **`AFTER_COMMIT`** | Deletes cache after commit | Does not delete cache since transaction rolled back | Gap exists between commit and eviction |
| Outbox event in same DB transaction | Event commits alongside record | Event rolls back with transaction | Consumers can still lag, retry, or run duplicates |

No single policy fits all requirements. For critical data, decide **the success confirmation milestone for clients** and **the maximum convergence latency across cache tiers**.

## 7. Safe Approach: Defer Cache Effects Until After Commit

Consider updating a price in the database with cache-aside. A reference flow:

```text
1. BEGIN transaction
2. Validate business rules and update database
3. Record key/version metadata needing invalidation
4. COMMIT database
5. After successful commit: invalidate affected cache keys
6. Next read misses and reloads the new value
```

If step 4 **rolls back**, step 5 **does not run**. This prevents rolled-back data from entering the cache via a deferred put/evict recorded in step 3.

```mermaid
flowchart TD
    A["Begin DB transaction"] --> B["Update and validate business rules"]
    B --> C{"How did transaction end?"}
    C -->|COMMIT| D["Publish changes and post-commit invalidation"]
    C -->|ROLLBACK| E["Discard unpublished cache effects"]
    D --> F["Cache miss / reload from source"]
    E --> G["Preserve cache of previously committed value"]
```

**Limitation:** After the database commits in step 4 but before step 5, other requests can see stale cache entries. If the process crashes right at that moment, in-RAM invalidations can be **completely lost**. Durable events, TTLs, and convergence monitoring may be needed.

### Avoid Shared Caching for Transaction-Private Reads

Practical rules:

- If a read helper can return uncommitted data, **never write that result directly into a shared cache**.
- Data serving only the current transaction can live in **transaction/request-local memory** scoped to that transaction's lifetime and discarded on completion. Do not treat that as a shared cache.
- For frequently updated cache-aside data, **post-commit invalidation** is usually easier to reason about than overwriting with snapshots read inside a transaction.
- If you still choose to cache read results after commit, check for stale snapshots and use version/fence guards against late writes.

## 8. Spring: `@Transactional` Does Not Coordinate Caches Automatically

In Spring, a `@Transactional` method can finish its body **before the interceptor actually commits the transaction**. Hence, stacking cache annotations along the same call chain does not guarantee DB/cache interactions align with the commit boundary.

Example to **avoid**:

```java
@Transactional
public ProductDto changePrice(String sku, long newPrice) {
    Product product = repository.findBySku(sku);
    product.changePrice(newPrice);
    Product saved = repository.save(product);

    // DANGER: writes shared cache before DB commit.
    cacheManager.getCache("products").put(sku, toDto(saved));

    validateBusinessRule(saved);  // may throw exception -> rollback
    return toDto(saved);
}
```

Here, `Product`, `ProductDto`, `repository`, and `validateBusinessRule` are illustrative project-defined components. If validation fails, the transaction can roll back after `put` already ran.

A clearer option is persisting changes inside the transaction and **publishing an internal event** to handle after commit:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductChanged(String sku, long version) {}

@Service
class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    ProductService(ProductRepository repository,
                   ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(String sku, long newPrice) {
        Product product = repository.findBySku(sku);
        product.changePrice(newPrice);
        repository.save(product);

        // Event is published inside the transaction;
        // AFTER_COMMIT listener runs only when commit succeeds.
        publisher.publishEvent(new ProductChanged(sku, product.getVersion()));
    }
}
```

Place the listener in a separate bean:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("products");
        if (cache != null) {
            cache.evict(event.sku());
        }
    }
}
```

**What must be understood accurately:**

1. `@TransactionalEventListener(AFTER_COMMIT)` binds event handling to the outcome of a Spring-managed transaction. When the transaction rolls back, the `AFTER_COMMIT` listener is not invoked for that event.
2. In standard synchronous transactions, the event is published **inside the method**, while the callback runs **after commit**, not immediately during `publishEvent`.
3. Event listeners **do not make Redis/Caffeine participants in the database transaction**. If eviction fails or the process crashes after commit, the database will not automatically roll back to compensate.
4. By default, transactional listeners do not run outside a transaction unless `fallbackExecution` is configured. If business code also invokes the method non-transactionally, define that contract explicitly.
5. Ensure update calls actually pass through the Spring transaction interceptor; self-invocation in a standard proxy bean may skip opening the expected transaction.
6. If the listener needs to **perform a new database write** after commit, do not assume it can reuse the just-committed transaction. Design an appropriate new transaction, e.g., `REQUIRES_NEW` propagation when needed.

This code demonstrates **aligning callbacks to the commit milestone**, not a sufficiently reliable solution for systems that cannot miss events. When stronger guarantees are needed, use the outbox in Section 11.

## 9. Spring Cache Annotations: `@CachePut`, `@CacheEvict`, `@Cacheable`

With Spring Cache:

- `@Cacheable` generally checks the cache first; on miss, runs the method and stores the result per provider rules.
- `@CachePut` invokes the method and places the result into the cache.
- `@CacheEvict` removes a key or region as configured.

Example:

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto findProduct(String sku) {
    return repository.findBySku(sku);
}

@CacheEvict(cacheNames = "products", key = "#sku")
@Transactional
public void updateProduct(String sku, ProductUpdate update) {
    repository.updateBySku(sku, update);
}
```

Distinguish **after method** from **after commit**:

| Configuration / Event | Meaning |
| --- | --- |
| Default `@CacheEvict` with `beforeInvocation = false` | Requests eviction after the method completes normally per cache interceptor |
| `@CacheEvict(beforeInvocation = true)` | Requests eviction before executing the method, even if it later throws |
| `@Transactional` | Commit/rollback boundary coordinated by transaction interceptor and actual invocation path |
| `@TransactionalEventListener(AFTER_COMMIT)` | Callback after the transaction has committed successfully |

**Never assume** that pairing `@CacheEvict` with `@Transactional` guarantees post-commit eviction across all interceptor orderings and providers. Inspect actual execution boundaries or explicitly defer work until after commit. Likewise, `@CachePut` can publish results **before commit** without a suitable transaction-aware mechanism.

For `@Cacheable`, a method incurring a cache miss **inside a transaction** can read uncommitted changes of that transaction and let the result leak into the shared cache. Test against your real transaction manager and cache provider rather than relying solely on annotations.

## 10. What Does `TransactionAwareCacheManagerProxy` Help With—and Not Help With?

Spring Framework provides `TransactionAwareCacheManagerProxy` to wrap a `CacheManager`. When transaction synchronization is active, the cache decorator can **defer standard `put`, `evict`, and `clear` operations until the after-commit phase**. When a transaction rolls back, deferred operations are not applied.

Illustrative configuration:

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheConfig {
    @Bean
    CacheManager transactionAwareCacheManager(CacheManager underlyingCacheManager) {
        return new TransactionAwareCacheManagerProxy(underlyingCacheManager);
    }
}
```

This assumes a backend `underlyingCacheManager` bean already exists in Spring, and you must avoid circular dependencies or ambiguity across multiple beans of the same type. Production apps require careful bean naming, `@Qualifier` usage, autoconfiguration alignment, and provider compatibility checks.

### Effectiveness and Limits

| Situation | Can Transaction-Aware Cache Help? | Remaining Issues |
| --- | --- | --- |
| `put(K,V11)` in transaction then rollback | **Yes**, for operations properly deferred by the decorator | If written directly via another provider reference, decorator cannot undo it |
| `evict(K)` in transaction then rollback | **Yes**, if eviction is deferred | Some operations needing immediate execution cannot be deferred |
| `clear()` in transaction then rollback | **Yes**, if clear is deferred | Cost of clearing an entire region and multiple tiers still applies |
| `get(K)` inside transaction | **Does not isolate** cache reads automatically | Stale cache may conflict with the transaction's own changes |
| `@Cacheable` loads old snapshot before transaction commits | Deferring publish avoids caching rolled-back data | **Does not** prove the snapshot is still fresh when the callback runs |
| Transaction commits then service crashes before invalidation | **Does not** provide a durable log | Requires outbox or event-recovery mechanism |

Operations like `putIfAbsent` or those requiring an immediate return value may have **different execution semantics** from deferred `put`. Never assume every method on every `Cache` implementation is identically transaction-aware. Read the documentation for your exact Spring and backend versions and test rollback, commit, and concurrent contention on the same key.

**Operational detail:** deferring `put` means the new value is **not yet in the shared cache while the transaction runs**. Usually that is desirable; if the transaction needs to read back its own updates, rely on the transaction/`EntityManager` or transaction-private memory rather than expecting the global cache to publish before commit.

## 11. Post-Commit Gap: Transactional Outbox

After a database commit succeeds, the application may fail to send invalidations because:

- The process crashes, times out, or loses connectivity to Redis or the message broker.
- The listener errors without retries, or the pod is replaced.
- An instance misses the event while disconnected.

**Transactional outbox** solves **durably persisting event emission intent** in the same transaction as source data:

```mermaid
flowchart LR
    A["BEGIN transaction"] --> B["UPDATE product: V10 to V11"]
    A --> C["INSERT outbox(ProductChanged, K, version=11)"]
    B --> D["COMMIT DB"]
    C --> D
    D --> E["Publisher reads outbox post-commit"]
    E --> F["Emit event to cache invalidator"]
    F --> G["Invalidate cache, record processed"]
```

When the transaction rolls back, **both the product update and the outbox record** roll back; no committed event exists for consumers to act on. When the transaction commits yet the publisher crashes, the record remains in the outbox for later processing.

### An Outbox Flow Can Deliver Multiple Times

```text
Transaction:
    UPDATE products SET version = 11 WHERE sku = K
    INSERT INTO outbox(eventId=E123, key=K, version=11)
    COMMIT

Publisher:
    fetch unsent event E123
    publish E123
    mark E123 sent

Consumer:
    receive E123
    if event already processed -> skip
    else -> invalidate / update version appropriately
    record event processed
```

This is **design pseudocode**, not an out-of-the-box exactly-once guarantee. The publisher can send the event and crash before marking it sent, causing retransmission. Consumers must be **idempotent** and handle **out-of-order arrivals**. For simple invalidation, repeated deletes are generally fine, though a delayed old event can wipe a newer entry and trigger reload load; for freshness-sensitive data, use versions/generations to decide what has already been applied.

Outbox improves **event emission recoverability**, yet **does not make the database and Redis commit atomically**. While waiting for the consumer, stale cache data can still be served without versioned reads or other guarantees.

## 12. Redis and Caffeine: Do Rollbacks Cover Cache Commands?

### 12.1. Redis

Example inside a Spring transaction on a relational database:

```redis
SET product:SKU-42 "{\"price\":1690000,\"version\":11}" EX 300
```

The `SET` command takes effect on Redis per Redis semantics as soon as it executes; a relational database transaction rollback **does not automatically send an UNDO command to Redis**. Similarly:

```redis
DEL product:SKU-42
```

if run before the database commits, can cause other requests to miss and reload old data.

Redis has `MULTI/EXEC` and its own transactional commands, yet **Redis transactions do not automatically join a relational database's ACID transaction**. Enabling transaction support on a Redis client or Spring Data Redis does not give you an atomic distributed transaction between Redis and the database. Redis persistence (RDB/AOF) is also orthogonal to database rollbacks.

### 12.2. Caffeine

```java
Cache<String, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

cache.put("SKU-42", new ProductDto("SKU-42", 1_690_000L));
// If the DB rolls back later, Caffeine does not automatically restore the old value.
```

Caffeine is an in-JVM cache. Calling `put` directly mutates that RAM store via the cache API without JDBC transaction management unless the application explicitly wraps it in a deferring integration layer. Database rollbacks also do not clear Caffeine copies on other JVMs.

### 12.3. With L1 + L2 Caching

```text
App A / Caffeine L1 ---+
                      +--- Redis L2 --- Database
App B / Caffeine L1 ---+
```

A transaction rollback can leave behind:

- An uncommitted value already published in App A's L1;
- An uncommitted value already published in Redis L2;
- An old version in App B's L1;
- Previously committed data still intact in the database.

Deleting only Redis L2 after rollback can leave App A's L1 serving wrong values. To be safe, identify **every tier capable of serving results**, enforce post-commit publication, and propagate versions/invalidations appropriately. With Redis or Caffeine acting as caches, **never treat cached copies as the sole source for critical transactional data**.

## 13. Races Still Exist Even When Deferring Eviction to After-Commit

An important scenario:

```text
T0: Cache K is empty, DB holds V10.
T1: Reader R misses cache, reads DB and holds V10, not yet put.
T2: Writer W commits V11.
T3: W's AFTER_COMMIT callback invalidates K.
T4: Reader R executes PUT K = V10.
T5: Next request GETs K => receives stale V10.
```

At `T3`, invalidation ran correctly and occurred **after commit**. Yet the delayed old reader still reloaded `V10`. Therefore:

- **After-commit invalidation** solves writer-side ordering between source update and cache deletion.
- **Generation/epoch or version fences** prevent old loaders from publishing after invalidation.
- **Outbox** prevents losing invalidation intent if an error occurs between commit and event emission.

These three mechanisms address **three distinct risk categories**.

### A Simple Generation Fence

```text
read(K):
    epochAtStart = sharedEpoch(K)
    value = database.read(K)
    atomicallyWithEpochCheck:
        if sharedEpoch(K) == epochAtStart:
            cache.put(K, value)
        else:
            discardStaleFill()

afterCommitInvalidate(K):
    atomically:
        incrementSharedEpoch(K)
        cache.evict(K)
```

This is **pseudocode**. For multi-JVM correctness, epochs must be managed in a **shared** store, and check + write must be atomic relative to epoch increment + cache eviction. In Redis Cluster, multi-key designs must respect hash slots/atomicity; per-JVM mutexes provide no global guarantee.

Even when discarding the stale `put`, Reader R might **already hold `V10` to return to its client**. If the business requires responses to always read versions newer than a commit point, add version verification, re-reads, or stronger consistency protocols. Never equate **keeping the cache clean** with **every response being fresh**.

## 14. Transaction Propagation, Isolation, and Hidden Boundaries

### 14.1. `REQUIRED` and `REQUIRES_NEW` Are Different

In Spring:

- With `Propagation.REQUIRED`, a method can **join the existing transaction**. Even if an event is registered after the inner method finishes, it remains part of the outer transaction and fires only after the **outer transaction commits**.
- With `Propagation.REQUIRES_NEW`, a method can open an independent transaction and commit before the outer transaction. Its after-commit event can fire even if the outer transaction later rolls back. This is **not a bug** if the inner data is genuinely independent, yet violates business expectations if boundaries were misdesigned.
- With nested transactions/savepoints, partial rollback rules and synchronization timing must be checked against your transaction manager and Spring version. Never assume callbacks automatically scope only to explicitly rolled-back fragments.

**Scenario:** an order-processing function opens an outer transaction, calls a `REQUIRES_NEW` inventory update that commits, and then the outer transaction fails. Because the inventory update committed independently, its invalidation may be valid even though the order rolled back. To make all changes atomic together, fix transaction boundaries rather than patching the cache.

### 14.2. Isolation Level Determines What Data Is Read

`READ_COMMITTED`, `REPEATABLE_READ`, snapshot isolation, and replica mechanisms can expose different read values. A transaction may see its own uncommitted writes or continue seeing an old snapshot while another transaction committed newer data. **The cache has no awareness of these isolation levels.**

Before placing a value read inside a transaction into a shared cache, evaluate:

1. Could it reflect an uncommitted change?
2. Could it already be stale by the time the read transaction commits?
3. Is it safe to share with requests outside the transaction?
4. What version protects it against late cache overwrites?

If you cannot answer these, the simplest option is **never shared-caching results derived from uncommitted state**.

## 15. Testing Rollbacks and Concurrent Contention

Happy-path sequential tests easily miss bugs. Use real data sources and caches at the integration level when possible, placing synchronization barriers in tests to force failure orderings.

### 15.1. Testing That Rollback Does Not Expose Uncommitted Data

```text
Setup:
  DB[K] = V10 (committed)
  Cache[K] = V10

Transaction W:
  BEGIN
  UPDATE K = V11
  trigger cache update per design
  forceRollback()

Assert:
  DB[K] remains V10
  Readers outside transaction never get V11 from cache
  No AFTER_COMMIT invalidation event runs for the rolled-back transaction
```

If using a transaction-aware decorator, also test `put`/`evict` pending commit. Test through the real Spring proxy, transaction manager, and cache provider used in production; never rely solely on a mock `CacheManager` that skips real callbacks and rollbacks.

### 15.2. Testing Commit and Invalidation

```text
Setup:
  DB[K] = V10; Cache[K] = V10

Transaction W:
  BEGIN
  UPDATE K = V11
  COMMIT

Assert:
  Valid reads after invalidation converges
  stop returning V10 within committed bounds.
```

If the system promises only eventual consistency, assert against the defined **convergence deadline**, rather than assuming "every node instantaneously sees V11 upon commit."

### 15.3. Testing Post-Commit Stale Fill

```text
R: Cache miss, DB reads => V10, pauses before cache.put
W: DB updates => V11, COMMIT, after-commit invalidation
R: resumes cache.put(V10)

Assert:
  Cache does not allow V10 to become a valid entry
  in the post-invalidation generation/version (if guaranteed by design).
```

### 15.4. Additional Failure Cases to Test

- Database commit succeeds, yet Redis is unreachable when the invalidation callback runs.
- Transaction is marked **rollback-only** even though the service method does not immediately throw.
- Listener receives **duplicate** or **out-of-order** events.
- One application replica misses events during a network partition.
- Inner `REQUIRES_NEW` transaction commits while outer transaction rolls back.
- Reader loads from a read replica lagging behind the primary after commit.
- Caffeine L1 is cleared while Redis L2 or another replica's L1 retains the old entry.

## 16. Operations: Measuring What Matters

| Metric | Question to Answer |
| --- | --- |
| `db_transaction_commits_total` / `rollbacks_total` | Commit/rollback rate and failure ratio |
| `cache_puts_before_commit_total` | Are any code paths publishing to cache prematurely? |
| `after_commit_invalidation_total` / `failures_total` | Are post-commit invalidations succeeding? |
| `outbox_backlog` / `oldest_event_age_seconds` | Are committed events delayed in emission or processing? |
| `cache_served_uncommitted_total` | Is there evidence the cache served uncommitted data? |
| `cache_stale_fill_rejected_total` | How many loaders were blocked due to changed epoch/version? |
| `cache_stale_age_seconds` / `version_mismatch_total` | How far does cached state lag behind the source? |
| `cache_hit_rate`, `db_qps`, `api_latency_p95_p99` | How do consistency measures impact speed and origin load? |

These metric names are **design suggestions**; they do not appear automatically in Caffeine, Redis, or Spring Cache. Measuring "whether cache returned uncommitted data" typically requires **version reconciliation or correlated logs**, since hit/miss metrics alone cannot tell.

If an invalidation callback fails after database commit, log **event ID, key, version, and transaction/correlation ID** within appropriate security boundaries. Maintain backlog alerts and retry/reconciliation procedures instead of assuming cache commands always succeed.

## 17. Scenario Exercises

**Scenario A — Product price rollback.** A writer updates `price=1,690,000` in a transaction, `@CachePut` writes the new price into the cache, and then validation throws an exception. The database rolls back to `1,590,000`. Show what other requests might see and why publication must be deferred. **Hint:** the cache is outside the database transaction, so the new price may already have leaked.

**Scenario B — Deleting too early.** A writer evicts the cache before committing; a reader misses and loads `V10`. The writer commits `V11` without evicting again. **Hint:** the cache still holds `V10`; post-commit invalidation and stale-fill controls are needed.

**Scenario C — Listener lost after commit.** The service committed `V11`, yet the process crashes before sending the event. **Hint:** an in-RAM after-commit callback is not a durable queue; consider an outbox.

**Scenario D — Nested transactions.** An outer transaction updates an order; an inner `REQUIRES_NEW` transaction updates inventory and commits; the outer transaction rolls back. **Hint:** the inner transaction is independent, so inventory cannot be assumed to roll back with the order. Business boundaries must be settled before choosing cache behavior.

### Self-Check Questions

1. Does a database **rollback** automatically revert a `cache.put` already executed on Redis or Caffeine? Why?
2. Why can `@Cacheable` invoked inside a transaction put uncommitted data into a shared cache?
3. What is the difference between `@CacheEvict(beforeInvocation = false)` and an `AFTER_COMMIT` listener?
4. Which operations does `TransactionAwareCacheManagerProxy` handle, and why is it insufficient for a loader carrying a stale snapshot?
5. If database commit succeeds yet the cache listener fails, does database rollback still happen automatically? What mechanism recovers invalidations?
6. Why is **version/epoch** control still necessary in some systems even with post-commit invalidation?
7. A `REQUIRES_NEW` transaction commits and then the outer transaction rolls back. Can both be considered rolled back together?

**Suggested answers:**

1. **No.** The database and cache are typically two resources with distinct transaction boundaries.
2. A transaction can read its own uncommitted changes; caching that miss result directly publishes it prematurely.
3. By default `@CacheEvict` times itself relative to **method invocation**, whereas `AFTER_COMMIT` binds to the transaction's commit outcome.
4. It can defer standard `put/evict/clear` until after commit, yet does not verify whether a freshly loaded snapshot is still current or enforce ordering against other transactions.
5. There is no automatic rollback for a completed commit; use outbox, idempotent retries, and monitoring to recover events.
6. An old reader can `PUT` `V10` **after** the writer commits `V11` and invalidates; a version fence rejects late cache writes.
7. No. `REQUIRES_NEW` has an independent commit boundary; inspect exactly which transaction committed.

## 18. Pre-Production Checklist

- [ ] Identify **which database is the source of truth** and where data versions are read from.
- [ ] Never publish **uncommitted** data into shared caches.
- [ ] Define clear rules for **read miss**, **update**, **delete**, **cache put**, **cache evict**, and **rollback**.
- [ ] Understand the exact timing of Spring interceptors and transaction synchronization when using annotations.
- [ ] Have a **post-commit** invalidation mechanism or equivalent matching the consistency contract.
- [ ] Where events must not be missed, include **outbox/retry**, deduplication, and backlog tracking.
- [ ] Where stale fills are unacceptable, include sufficiently scoped **version/generation/fencing** with atomic checks.
- [ ] Test **rollback**, **commit with cache failure**, **concurrent miss readers**, **multi-replica**, and **nested transactions**.
- [ ] Measure **freshness, version skew, and origin load** alongside hit rate and latency.

**Conclusion:** Rollback protects changes **inside the database transaction**—it does not automatically retract values written to a cache. Sound design starts from the rule **never share uncommitted data**, then chooses commit-aligned publish/invalidate mechanisms, ensures durable event emission when needed, and guards against delayed loaders. Only once these layers of guarantees are clearly separated can caching in **DATA_CACHING** cut origin load without losing control over correctness, freshness, and capacity.
