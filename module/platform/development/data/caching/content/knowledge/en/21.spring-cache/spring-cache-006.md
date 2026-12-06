# Combining Multiple Cache Operations with @Caching

## 1. Why might a single method need multiple cache operations?

In the **DATA_CACHING** module, Spring Cache is an abstraction helping Java applications reduce latency and load on data sources, while still controlling **cache keys, TTL, eviction, invalidation, freshness, and correctness**. For a single business action, one data mutation often affects **multiple cached representations**.

For example, a retail service maintains three caches:

- `productById`: product details by tenant and ID.
- `productBySku`: product details by tenant and SKU.
- `categoryProducts`: product list by tenant and category code.

When renaming a product, refreshing only the `productById` key is insufficient: reads by SKU or category lists can still return the old name. You could write three manual `CacheManager.getCache(...).evict(...)` calls, yet Spring supports **`@Caching`** to **group multiple cache annotations on the same method**.

~~~java
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId"),
    @CacheEvict(cacheNames = "productBySku",
                key = "#tenantId + ':' + #sku"),
    @CacheEvict(cacheNames = "categoryProducts",
                key = "#tenantId + ':' + #categoryId")
})
public ProductSnapshot renameProduct(
        String tenantId, long productId, String sku,
        String categoryId, String newName) {
    return repository.renameAndReturn(
            tenantId, productId, newName);
}
~~~

This example describes three keys to delete after the method completes normally by default, assuming **the supplied SKU and `categoryId` are already verified and unchanged during the rename**. This code **does not yet guarantee invalidation after database commit**: when `@Transactional` is present, interceptor ordering and commit timing must be designed explicitly, analyzed later.

> **Key point:** `@Caching` is an **annotation container** for declaring multiple cache operations—**not** Redis `MULTI/EXEC`, pipelining, a multi-cache transaction, or a mechanism that discovers all related keys automatically.

## 2. The three member annotations and their exact purposes

Before combining them, understand each annotation individually:

| Annotation | When does the method body run? | Effect on cache | Goal |
| --- | --- | --- | --- |
| `@Cacheable` | May be **skipped** when a result is found in cache | Reads and may write result on miss | Avoid repeated computation/source reads |
| `@CachePut` | **Always executes** method body when call reaches interceptor | Writes return value to cache under chosen key | Update/refresh cached copy |
| `@CacheEvict` | Method runs normally unless external logic blocks | Deletes one key or all entries in target cache | Invalidation when related data changes |
| `@Caching` | Does not decide method execution itself | Contains one or more annotations from the three groups above | Group multiple rules at one point |

With `@Cacheable`, a HIT can prevent the underlying logic from running; **never attach `@Cacheable` to a business write** expecting the database to always update. `@CachePut` fits methods that must run and return a fresh snapshot, yet does not guarantee the source transaction committed before writing the cache.

`@CacheEvict` defaults to `beforeInvocation = false`: eviction executes **after the method completes normally** per cache interception. If the method throws an exception, normal post-invocation evictions do not run. `beforeInvocation = true` deletes **before the method runs**, even if it subsequently throws; use very deliberately.

Actual semantics can be altered by `CacheManager`, `CacheResolver`, proxies/aspects, transaction-aware adapters, and cache providers. Always test against the real **Caffeine** or **Redis** backend rather than inferring from annotation names alone.

## 3. @Caching syntax and combinable attributes

`@Caching` has three member groups:

~~~java
@Caching(
    cacheable = {
        @Cacheable(cacheNames = "a", key = "#id"),
        @Cacheable(cacheNames = "b", key = "#id")
    },
    put = {
        @CachePut(cacheNames = "c", key = "#id")
    },
    evict = {
        @CacheEvict(cacheNames = "d", key = "#id")
    }
)
public Object operation(long id) {
    return service.doSomething(id);
}
~~~

**This is purely a syntax illustration; combining all three groups on a single business method is not recommended.** Combining `cacheable` and `put` on the same method often creates confusing semantics, since `@Cacheable` may skip the method while `@CachePut` expects the method to execute.

How to read each group:

- `cacheable = {...}`: defines multiple cache lookup rules; each rule can select its own cache/key/condition.
- `put = {...}`: performs multiple writes of the return value into different caches.
- `evict = {...}`: deletes multiple entries/caches per their key expressions and conditions.

Remember that `cacheNames` are **logical cache names inside `CacheManager`**, not automatically Redis hash slot names, database table names, or independent transactions. One cache name may map to local Caffeine in a single JVM or shared Redis depending on configuration.

## 4. When to use @Caching instead of one @CacheEvict with multiple cacheNames?

A single `@CacheEvict` can also specify multiple caches:

~~~java
@CacheEvict(
    cacheNames = {"productById", "productSummaryById"},
    key = "#tenantId + ':' + #productId"
)
public void invalidateById(String tenantId, long productId) {
    // Business operation or orchestration work.
}
~~~

This is concise when **the caches share the same key** and the same eviction policy. When caches have different keys, `@Caching` is needed:

~~~java
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId"),
    @CacheEvict(cacheNames = "productBySku",
                key = "#tenantId + ':' + #sku"),
    @CacheEvict(cacheNames = "categoryProducts",
                key = "#tenantId + ':' + #categoryId")
})
public void invalidateViews(
        String tenantId, long productId,
        String sku, String categoryId) {
    // Use only when the call path actually goes through the Spring cache proxy.
}
~~~

**Limitation:** annotations do not help the system **discover** which categories a product previously belonged to, which search result pages contain it, or which cache keys were formed from filter criteria. Those dependencies must be modeled via data models, events, version namespaces, or another invalidation strategy.

| Case | Suitable configuration |
| --- | --- |
| Delete same key in two caches | Single `@CacheEvict(cacheNames={...}, key=...)` |
| Delete distinct keys by ID, SKU, category | `@Caching(evict={@CacheEvict(...), ...})` |
| Write same result under ID and SKU | `@Caching(put={@CachePut(...), ...})` |
| Cache under distinct access conditions | Multiple `@Cacheable` with verified rules |
| Delete all search pages unenumerable by key | May need generations, event fan-out, or `allEntries` if cost permits |

## 5. Design consistent cache keys before combining annotations

An often-overlooked rule is that **keys on the read path and delete path must match identically**.

Example read path by ID:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId"
)
public ProductSnapshot findById(
        String tenantId, long productId) {
    return repository.findByTenantAndId(tenantId, productId);
}
~~~

If the delete path uses `key = "#productId"`, it deletes a **different** key from the one created, even though the cache name is `productById`. Spring normally does not throw an error because evicting a missing key is valid. Stale data remains.

An explicit convention:

~~~text
productById cache:
    key = tenantId + ":" + productId

productBySku cache:
    key = tenantId + ":" + sku

categoryProducts cache:
    key = tenantId + ":" + categoryId
~~~

Account for locale, market, schema version, permissions, or projection whenever they alter the result. With multiple tenants, omitting tenant from a key can leak another organization's data—a far worse bug than a cache miss.

**Do not rely on parameter names like `#tenantId` if compilation omits parameter metadata and Spring cannot resolve them.** Use build settings preserving parameter names or positional SpEL like `#p0`, `#a0` where fitting; standardize on a tested convention to avoid silent breakage after refactoring.

## 6. Example combining multiple @CacheEvict rules to invalidate related views

Suppose a **product rename** operation does not change SKU or category. The service has three cached read paths:

~~~java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #productId")
public ProductSnapshot findById(String tenantId, long productId) { ... }

@Cacheable(cacheNames = "productBySku",
           key = "#tenantId + ':' + #sku")
public ProductSnapshot findBySku(String tenantId, String sku) { ... }

@Cacheable(cacheNames = "categoryProducts",
           key = "#tenantId + ':' + #categoryId")
public List<ProductSummary> listByCategory(
        String tenantId, String categoryId) { ... }
~~~

Rename command:

~~~java
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId"),
    @CacheEvict(cacheNames = "productBySku",
                key = "#tenantId + ':' + #sku"),
    @CacheEvict(cacheNames = "categoryProducts",
                key = "#tenantId + ':' + #categoryId")
})
public ProductSnapshot renameProduct(
        String tenantId, long productId, String sku,
        String categoryId, String newName) {
    return repository.renameAndReturn(
            tenantId, productId, newName);
}
~~~

If the method finishes normally, each rule asks the cache backend to remove its entry. However, this is correct only if **SKU/`categoryId` are verified canonical values**. Never accept arbitrary client-supplied `categoryId` values on trust: you could evict the wrong key or miss the real view.

If the product **moves categories**, invalidate **both old and new categories**; if its SKU changes, delete **the old SKU** and handle the new SKU. `@Caching` cannot infer these keys unless the method provides both old and new state.

### List caches are derived result sets

`categoryProducts` may contain multiple pages, sort orders, locales, and filters. A simple `tenant:category` key cannot identify every view. Options:

- `allEntries=true` on the list cache if entries are few and clearing the whole cache is acceptable.
- Per-category version/generation so old keys stop being read.
- Maintaining an explicit dependency index, with update/cleanup overhead.
- Event-driven invalidation across affected view caches within the desired consistency window.

**You cannot guarantee cache consistency merely by listing three `@CacheEvict` rules when thirty unmodeled view variants exist.**

## 7. Example with multiple @CachePut rules to warm two indexes

When a method returns **the same value type** yet callers look it up by ID **and** by SKU, `@Caching(put=...)` helps:

~~~java
@Caching(put = {
    @CachePut(
        cacheNames = "productById",
        key = "#result.tenantId() + ':' + #result.id()",
        unless = "#result == null"
    ),
    @CachePut(
        cacheNames = "productBySku",
        key = "#result.tenantId() + ':' + #result.sku()",
        unless = "#result == null"
    )
})
public ProductSnapshot refreshProduct(
        String tenantId, long productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Assume `ProductSnapshot` is a `record` with `tenantId()`, `id()`, `sku()` accessors, and `repository.loadSnapshot` returns a fresh object or `null`. SpEL `#result` is available when computing keys/checking `unless` after method completion per `@CachePut` semantics.

Each `@CachePut` stores **that exact return value** into its target cache. If `productBySku` expects a **different summary DTO type**, putting `ProductSnapshot` directly breaks the contract; either convert inside the method or separate the caching paths rather than expecting `@Caching` to map DTOs.

**What is not promised:**

- The two puts are not necessarily **an all-or-nothing transaction**.
- TTL/serializer/eviction policies may differ between the two cache backends.
- If the first put succeeds and the second fails, state can be **fresh in one cache and stale in the other**.
- If the SKU changed, **the old SKU entry** still lingers and must be evicted separately.
- `@CachePut` does not automatically update cached lists containing the product.

When views must consistently observe the same generation, prefer snapshot versions and publication pointers/versioned namespaces over consecutive puts.

## 8. Combining multiple @Cacheable rules: useful, yet understand the HIT path

`@Caching(cacheable = {...})` can declare multiple cacheable rules on one method—for instance, logical caches sharing the same return type under different conditions:

~~~java
@Caching(cacheable = {
    @Cacheable(
        cacheNames = "productShortLived",
        key = "#tenantId + ':' + #productId",
        condition = "#preferFresh"
    ),
    @Cacheable(
        cacheNames = "productStandard",
        key = "#tenantId + ':' + #productId",
        condition = "!#preferFresh"
    )
})
public ProductSnapshot findByPolicy(
        String tenantId, long productId, boolean preferFresh) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

The two conditions are mutually exclusive on `preferFresh`, avoiding selecting both caches at once. **This example does not guarantee "freshness" merely because a cache is named `productShortLived`**; the backend must enforce matching TTL/freshness policies, and sensitive data must still be verified at the source.

If multiple `@Cacheable` rules match simultaneously, lookups and writes across caches follow Spring cache interceptor/provider mechanics. **Never treat array order as a priority algorithm or an L1 → L2 mechanism.** Across multiple backends, multi-tier read paths usually require explicit design.

`sync=true` on `@Cacheable` has constraints: it requires provider support for synchronized loading; standard usage requires **a single cache**, cannot be combined with other cache operations, and forbids `unless` per Spring constraints. Hence, do not "turn on sync inside a `@Caching` group" expecting distributed single-flight.

## 9. Why putting @Cacheable and @CachePut on the same method is a trap

Writing the following looks like "read cache and refresh cache too", yet is usually an **inconsistent design**:

~~~java
@Caching(
    cacheable = @Cacheable(cacheNames = "productById",
                           key = "#tenantId + ':' + #id"),
    put = @CachePut(cacheNames = "productById",
                    key = "#tenantId + ':' + #id")
)
public ProductSnapshot loadAndRefresh(String tenantId, long id) {
    return repository.loadSnapshot(tenantId, id);
}
~~~

`@Cacheable` wants to **skip the method on HIT**; `@CachePut` wants to **execute the method to fetch a new result and cache it**. Combining both on one method yields unpredictable semantics depending on rule conditions and interceptor behavior. Spring itself advises against combining these two annotations on the same method unless conditions are proven mutually exclusive.

Replace with two explicit use cases:

~~~java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #id")
public ProductSnapshot find(String tenantId, long id) {
    return repository.loadSnapshot(tenantId, id);
}

@CachePut(cacheNames = "productById",
          key = "#tenantId + ':' + #id")
public ProductSnapshot forceRefresh(String tenantId, long id) {
    return repository.loadSnapshot(tenantId, id);
}
~~~

Both methods must be called **through the Spring proxy** for annotations to apply. If a method in the same bean directly calls `this.forceRefresh(...)`, the call skips caching advice in standard proxy mode. That is why separating responsibilities into distinct beans helps when needed.

## 10. @Caching does not define precedence ordering across operations

Suppose a method has two annotations:

~~~java
@Caching(
    put = @CachePut(cacheNames = "productById", key = "#id"),
    evict = @CacheEvict(cacheNames = "productById", key = "#id")
)
public ProductSnapshot update(long id) {
    return repository.update(id);
}
~~~

This declares **two conflicting intents on the same entry**: both writing and deleting. Never rely on `put` appearing before `evict` in the annotation to assert "it always ends up deleted" or vice versa.

Spring's cache operation model may process operations by type, phase, and implementation/provider. **`@Caching` is not an orchestration language with application-designed step ordering.** When ordering is a correctness constraint, place operations at explicit command/after-commit boundaries or use an appropriate data protocol.

A safer pattern:

- `@CachePut` on **one canonical key** when publishing a snapshot safely after source commit.
- `@CacheEvict` on **derived views** that cannot be updated from the same return value.
- When multiple keys must switch together atomically, consider **generations/active pointers** or source-level guarantees instead of expecting multiple annotations to create a transaction.

Never infer from literal ordering in `@Caching` that Redis receives a pipeline or `MULTI/EXEC`; those are completely separate abstraction layers.

## 11. SpEL in @Caching: `#p0`, `#result`, `condition`, and `unless`

Commonly used attributes:

| Attribute | Used on | Meaning |
| --- | --- | --- |
| `cacheNames` / `value` | All cache operations | Selects logical caches |
| `key` | Cacheable/Put/Evict | SpEL computing the key |
| `keyGenerator` | All cache operations | Generates key when `key` is omitted |
| `condition` | Cacheable/Put/Evict | Condition determining if operation applies, normally before method call |
| `unless` | Cacheable/Put | Condition excluding cache write **after result is produced** |
| `allEntries` | Evict | Deletes all entries of specified cache |
| `beforeInvocation` | Evict | Shifts eviction timing before method runs |
| `sync` | Cacheable | Requests synchronized loading per provider capability |
| `cacheManager` / `cacheResolver` | All cache operations | Selects matching manager or resolver |

**`@CacheEvict` has no `unless`** like Cacheable/Put. To derive deletion keys from the result, `#result` can be used in certain **post-method** eviction contexts (`beforeInvocation=false`); for pre-method eviction, `#result` does not yet exist.

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productById",
        key = "#tenantId + ':' + #id"
    ),
    @CacheEvict(
        cacheNames = "categoryProducts",
        key = "#tenantId + ':' + #result.categoryId()"
    )
})
public ProductSnapshot rename(String tenantId, long id, String name) {
    return repository.renameAndReturn(tenantId, id, name);
}
~~~

Here `#result.categoryId()` makes sense only if the result is non-null and Spring evaluates SpEL post-method. Verify return schemas/types and ensure the old category is also evicted if category moves are possible.

**`condition` and `unless` are not freely interchangeable.** `unless="#result == null"` on Cacheable/Put inspects the return value; `condition` should rely on arguments/metadata available before the method runs. When nulls are not cached, providers may reject null; define an explicit negative caching policy.

## 12. Key deletion vs. `allEntries`: scope determines performance and correctness

A list cache often holds many keys that a command cannot enumerate completely:

~~~text
categoryProducts:
    t7:books:page1:sortByPrice
    t7:books:page2:sortByPrice
    t7:books:page1:sortByName
    t8:books:page1:sortByPrice
~~~

If only `categoryId=books` is known, `@CacheEvict(key="#tenantId + ':' + #categoryId")` will **not delete** keys carrying page/sort suffixes. Using `allEntries=true` is one option:

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productById",
        key = "#tenantId + ':' + #productId"
    ),
    @CacheEvict(
        cacheNames = "categoryProducts",
        allEntries = true
    )
})
public void changeDisplayPolicy(
        String tenantId, long productId) {
    repository.updateDisplayPolicy(tenantId, productId);
}
~~~

Yet `allEntries=true` wipes **every entry in `categoryProducts`**, not just the caller's tenant or category. In Caffeine that wipes the chosen cache instance; in Redis, clearing may scan/delete many Redis keys, impacting nodes, network, and downstream DB misses.

When you need to invalidate views for one tenant/category while keeping other tenants' views intact, consider **versioned namespaces**, controlled dependency lists, partitioned caches, or event-based invalidation. Never mistake `allEntries=true` for "delete all entries prefixed by `tenantId`".

Additionally, when `allEntries=true`, `key` does not act as a prefix filter. Avoid setting both expecting "delete all keys matching the key expression".

## 13. Spring proxies: annotations work only when calls are intercepted

Spring Cache typically uses **AOP proxies**. Placing an annotation on a method only declares intent; the cache interceptor must actually wrap the call.

~~~mermaid
flowchart LR
    C["Controller"] --> P["Spring proxy of ProductService"]
    P --> I["Cache interceptor @Caching"]
    I --> M["ProductService target method"]
    I --> B["CacheManager / CacheResolver"]
    B --> R["Caffeine or Redis"]
~~~

An easily overlooked bug:

~~~java
@Service
public class ProductService {
    public void updateAndInvalidate(String tenantId, long id) {
        // Internal call within the same object:
        invalidate(tenantId, id);
    }

    @CacheEvict(
        cacheNames = "productById",
        key = "#tenantId + ':' + #id"
    )
    public void invalidate(String tenantId, long id) {
        // No business logic in body.
    }
}
~~~

In **standard proxy mode**, `this.invalidate(...)` does not pass through the proxy, so `@CacheEvict` may not run. With `@Caching`, stacking three annotations on an internal method does not change this boundary.

A clear solution extracts invalidation into a **separate bean** and injects it:

~~~java
@Service
public class ProductCommandService {
    private final ProductCacheInvalidator invalidator;

    public ProductCommandService(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    public void updateAndInvalidate(String tenantId, long id) {
        // Illustrative: handle transactions/after-commit in a separate layer.
        invalidator.invalidateById(tenantId, id);
    }
}

@Service
public class ProductCacheInvalidator {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #id")
    public void invalidateById(String tenantId, long id) {
    }
}
~~~

The second snippet illustrates **cross-bean proxy invocation**, not yet an after-DB-commit protocol. Design timing explicitly to prevent premature invalidation, and remember Spring cache proxies best support public methods on Spring-managed beans; private/final/unproxied methods require checking framework support.

### `@EnableCaching` and `CacheManager` configuration

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    public CaffeineCacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager(
                        "productById",
                        "productBySku",
                        "categoryProducts");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats());
        return manager;
    }
}
~~~

This creates three caches **inside one per-JVM Caffeine `CacheManager`**, not a shared cache across replicas. Imports and Spring dependency setup are omitted to focus on concepts. With `@Caching`, every cache name must be recognized by the configured manager/resolver; a typo can fail or silently create an unintended cache depending on manager settings.

## 14. Adding `@Transactional` does not make `@Caching` run after commit

Suppose:

~~~java
@Transactional
@Caching(evict = {
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #id"),
    @CacheEvict(cacheNames = "categoryProducts",
                allEntries = true)
})
public void update(String tenantId, long id, String name) {
    repository.updateName(tenantId, id, name);
}
~~~

Although `@CacheEvict` by default runs after **the method body** finishes, that **does not necessarily** mean it runs after the database transaction committed. Proxy advice ordering and transaction-aware components dictate the true boundary. If Redis is deleted while the transaction is uncommitted, concurrent requests can MISS and populate **the old version** from the source.

~~~mermaid
sequenceDiagram
    participant A as Writer / Transaction
    participant DB as Database
    participant R as Cache
    participant B as Reader
    A->>DB: UPDATE v8 (uncommitted)
    A->>R: EVICT K prematurely
    B->>R: GET K -> MISS
    B->>DB: SELECT K -> v7
    DB-->>B: v7
    B->>R: PUT K=v7
    A->>DB: COMMIT v8
    Note over R: Cache holds v7 after COMMIT
~~~

Treat `@Caching` strictly as **declaring which keys need deletion**, while binding execution timing to **actual transaction commit**.

## 15. After-commit pattern: event invoking a separate `@Caching` bean

For clarity, publish a domain event inside the transaction and **invoke the cache invalidator only after commit**. Example illustrating a product rename **without changing SKU or category**:

~~~java
public record ProductRenamed(
        String tenantId,
        long productId,
        String sku,
        String categoryId) {}
~~~

~~~java
@Service
public class ProductCacheInvalidator {
    @Caching(evict = {
        @CacheEvict(
            cacheNames = "productById",
            key = "#event.tenantId() + ':' + #event.productId()"),
        @CacheEvict(
            cacheNames = "productBySku",
            key = "#event.tenantId() + ':' + #event.sku()"),
        @CacheEvict(
            cacheNames = "categoryProducts",
            key = "#event.tenantId() + ':' + #event.categoryId()")
    })
    public void invalidate(ProductRenamed event) {
        // Cache interceptor handles the evictions.
    }
}
~~~

~~~java
@Component
public class ProductCacheEvents {
    private final ProductCacheInvalidator invalidator;

    public ProductCacheEvents(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductRenamed event) {
        // Calls a different Spring bean so the cache proxy applies.
        invalidator.invalidate(event);
    }
}
~~~

The command service uses `@Transactional`, updates the source, verifies old/new metadata, and publishes `ProductRenamed` inside the transaction. The `AFTER_COMMIT` listener prevents invalidating from **an uncommitted transaction**.

**Yet this is not durable event delivery.** If the app dies right after DB commit or the listener fails calling Redis, the in-process event is lost; subsequent reads still see stale data. For strict contracts, use a **transactional outbox**, idempotent consumers, controlled retries, reconciliation, or versions/generations.

After-commit also does not block a **v7 loader that read the source before commit, paused, and then PUT v7 after eviction**. When freshness must be guaranteed, use version-aware conditional publishing/fencing at cache writes or re-read the authoritative source.

## 16. Transaction-aware `CacheManager`: fixes timing, not distributed transactions

Some cache providers or Spring wrappers such as **`TransactionAwareCacheManagerProxy`** defer certain cache operations like put/evict/clear until after the Spring transaction succeeds, per API and backend semantics.

This helps if you want to keep annotations directly on command methods, but understand its limits:

- Does not turn the database and Redis/Caffeine into an **atomic two-phase commit**.
- If the DB commits and the process crashes before cache mutations complete, a divergence window remains.
- With multiple caches, the first operation can succeed and the second fail; there is no automatic cross-cache rollback.
- Never infer from `@Transactional` in source code that all cache managers are transaction-aware.
- `beforeInvocation=true` evicts before the method and does not fit post-commit deletion rules.
- Read paths can still serve stale copies during commit → invalidation; maintain freshness budgets and metrics.

**Choose after-commit events or a transaction-aware cache manager according to infrastructure and required guarantees**, then test rollbacks, post-commit crashes, Redis network errors, and loader races. For financial or access-control data, **the authoritative source** remains the keeper of invariants.

## 17. Multiple `CacheManager`s: `@Caching` does not bridge Caffeine L1 and Redis L2

A multi-replica service might have:

~~~mermaid
flowchart TD
    U["Request"] --> A["Caffeine L1 in JVM A"]
    U --> B["Caffeine L1 in JVM B"]
    A -->|"MISS, if adapter supports"| R[("Shared Redis L2")]
    B -->|"MISS, if adapter supports"| R
    R -->|"MISS"| DB[("Authoritative data source")]
~~~

Suppose Spring configures both `CaffeineCacheManager` and `RedisCacheManager`. `@Caching(evict={@CacheEvict(cacheNames="productById",...), ...})` **does not mean** Spring automatically evicts both Caffeine and Redis just because they share a cache name.

Depending on how Spring selects `CacheManager`/`CacheResolver` for the operation:

- One `CacheManager` returns the logical cache matching the name.
- `CompositeCacheManager` normally checks managers **in order to find a named cache**; it does not build **read L1 → read L2 → promote L1**, nor fan out evictions across all managers sharing a name.
- `@CacheConfig(cacheManager=...)` or annotation attributes can select a manager, yet tier interaction still requires explicit design.
- Only a custom `Cache` adapter or proven library implements a true two-tier contract across get/put/evict/clear.

When using **Caffeine L1 per JVM**, evicting on JVM A **does not delete L1 on JVM B**. Shared Redis L2 may receive `DEL`, yet B keeps hitting local cache until TTL, invalidation events, or version checks trigger. This is a key boundary when using `@Caching` with distributed caches.

## 18. TTL, eviction, and invalidation are not configured by `@Caching` itself

`@Caching` describes operations; **it does not define Redis/Caffeine TTLs** per entry. TTL is governed by the specific backend and cache configuration:

~~~yaml
# Illustrative design contract, not runnable Spring configuration.
productById:
  backend: caffeine-local
  capacity: 20000-entries-per-jvm
  ttl: 30-seconds
productBySku:
  backend: redis-shared
  ttl: 2-minutes
categoryProducts:
  backend: redis-shared
  ttl: 45-seconds
~~~

If tier one holds values for 30 seconds and tier two for 2 minutes, a value **already stale in Redis** can be promoted to Caffeine on an L1 MISS. A 30-second L1 TTL **does not prove** data is at most 30 seconds behind the source.

Aspects to design alongside `@Caching`:

1. **Cache keys** covering tenant, locale, schema/permission dimensions when they alter output.
2. **TTL and refresh** aligned with the freshness budget, not just chosen to inflate hit rates.
3. **Capacity** with Caffeine `maximumSize`/`maximumWeight` or Redis `maxmemory`/eviction properly bounded.
4. **Invalidation graph**: ID, SKU, categories, searches, summary/detail views.
5. **Versioning/conditional publishing** so stale loaders cannot write v7 after v8 updates and evictions.
6. **Failure paths**: Redis timeouts or L1 misses are not `NOT_FOUND`.
7. **Replication/failover**: a promoted Redis primary may lack an acknowledged write under asynchronous replication.

`@Caching(evict={...})` expresses **known keys to remove**, without replacing the mechanisms above.

## 19. Partial failure: three evictions are not all-or-nothing

Suppose three cache operations sit in one `@Caching`:

~~~text
1. EVICT productById:tenant:t7:id:42       -> OK
2. EVICT productBySku:tenant:t7:sku:P42     -> Redis timeout error
3. EVICT categoryProducts:tenant:t7:books   -> may not even be called
~~~

Observed state may be:

- ID queries MISS and load version 8.
- SKU queries still HIT version 7.
- Category queries may hold version 7 or be in an unknown state.
- The DB transaction already committed version 8.

There is no guarantee Spring will **roll back eviction 1** because eviction 2 failed. Nor should you assume execution order strictly matches the annotation array order.

### Retries must preserve semantics

- Retrying `EVICT` can help eventual consistency, yet if the cache key was already reloaded with a fresh copy between retries, repeated eviction wipes fresh data and adds source load.
- For `PUT`, retrying an **old** snapshot can overwrite a newer version.
- For search results, bulk clears can trigger a **cache miss avalanche**.
- If the provider returns an error after the cache entry was actually deleted, the app must reconcile instead of assuming the whole batch never ran.

Stronger solutions usually involve **idempotent events carrying source versions**, consumers tracking processed views, backoff retries, and stale-read checks. If multiple entries must switch atomically as one snapshot, use **generations + an atomic publish pointer** in an appropriate authoritative store, not just `@Caching`.

## 20. Cache stampedes and `sync=true`: multiple annotations are not cluster-wide coalescing

A hot key's TTL expires just as 100 requests arrive together. With Caffeine:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductSnapshot loadProduct(
        String tenantId, long productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` asks the provider to synchronize same-key loads per backend capability, typically useful within **one Caffeine cache instance**. It **does not mean** other JVMs share one leader loader.

With `@Caching` containing multiple `@Cacheable` rules, `sync=true` has **restrictions on cache count and multiple operations**; never assume it merges every rule into a distributed lock. Nor use `@Caching(put=...)` in place of single-flight: parallel PUTs can all hit the DB and overwrite the same key.

Additional protections:

- Caffeine local atomic loading/coalescing callers per key within each JVM.
- Shared Redis cache to reduce origin misses across JVMs.
- Distributed per-key coordination when high duplicate loads are measured, with lease timeouts, token-safe releases, and stale-writer controls.
- TTL jitter to avoid simultaneous expirations across many keys, though not a substitute for single-key single-flight.
- Rate limiters/bulkheads protecting the database during Redis outages or miss avalanches.

**The goal is reducing actual source load and p99**, not reducing annotation count or creating a global lock that serializes distinct keys.

## 21. Negative caching and nulls: multiple operations cannot fix broken semantics

When the repository finds no product, the app may return `null`, `Optional.empty()`, or an explicit status object. Each choice must align with the cache provider:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductSnapshot findById(String tenantId, long productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Here `unless` skips caching if the method returns `null`. That **does not mean** all cache managers store nulls identically; Spring may wrap nulls in placeholders depending on manager, whereas standard Caffeine APIs do not retain raw null values.

If the app needs **negative caching** against cache penetration, model `FOUND` and `NOT_FOUND` explicitly rather than storing an ambiguous `"null"` string:

~~~java
public sealed interface ProductLookup {
    record Found(ProductSnapshot value) implements ProductLookup {}
    record NotFound() implements ProductLookup {}
}
~~~

When caching negative outcomes:

- Negative TTLs should be **short and bounded**, suited to record creation rates.
- Keys must include proper tenant/permission dimensions so "unauthorized" is never cached as universally "non-existent".
- On product creation, `@Caching(evict=...)` must clear negative entries in Redis and affected L1 caches.
- **Timeouts, DB errors, or HTTP 503s must never be turned into `NotFound`** and cached.
- Different caches may require distinct TTLs; `@Caching` does not assign negative/positive TTLs itself.

An inconsistent state example: `productById` caches `NotFound` while `productBySku` holds `Found(v8)`. If code only uses `@CachePut` for SKU and forgets ID, the two endpoints return conflicting HTTP statuses. Design the **invalidation graph** rather than annotating only the hottest read path.

## 22. How do `@CacheConfig`, `KeyGenerator`, and `CacheResolver` differ from `@Caching`?

Four Spring Cache tools are often confused:

| Tool | Responsibility | Does not do automatically |
| --- | --- | --- |
| `@Caching` | Groups multiple `@Cacheable`/`@CachePut`/`@CacheEvict` on one method | Atomic transactions, pipelining, cross-JVM events |
| `@CacheConfig` | Supplies class-level defaults like cache names, manager, key generator | Directly execute get/put/evict |
| `KeyGenerator` | Generates keys from target/method/args when `key` is omitted | Discover old derived keys to delete |
| `CacheResolver` | Selects logical cache sets for an operation per context | Turn multiple operations into Redis `MULTI/EXEC` |
| `CacheManager` | Provides cache instances/backends by name | Understand relationships across ID, SKU, and category |

Class-level default example:

~~~java
@Service
@CacheConfig(cacheNames = "productById")
public class ProductQueryService {
    @Cacheable(key = "#tenantId + ':' + #productId")
    public ProductSnapshot find(String tenantId, long productId) {
        return repository.loadSnapshot(tenantId, productId);
    }
}
~~~

`@CacheConfig` does not replace `@Caching`: the former shares common defaults, while the latter **lists multiple operations**. When two cache names have **different key contracts**, writing each operation explicitly is easier to review than hiding logic inside a complex `KeyGenerator`.

### Keep keys versioned when APIs/schemas change

~~~text
productById:
    product:v3:tenant:t7:id:42

productBySku:
    product:v3:tenant:t7:sku:P-42

categoryProducts:
    list:v4:tenant:t7:category:books:page:1:sort:price
~~~

A single `KeyGenerator` must align both read and invalidation paths. Never switch schemes/serializers in one deploy expecting v3 evictions to wipe v2 keys; plan **versioned namespaces**, dual-read/TTL cleanup, or migrations.

## 23. Cost of multiple operations: `@Caching` is not a single network round trip

Suppose each product rename triggers **three Redis `DEL`s** across three distinct cache keys. At **2,000 updates/second**, the ideal cache operation count is already:

\[
2{,}000\ \mathrm{updates/s}\times3\ \mathrm{evictions/update}
=6{,}000\ \mathrm{evictions/s}.
\]

This counts only ideal logical commands, excluding retries, post-MISS reloads, paginated derived lists, Redis Cluster routing, and invalidation traffic to Caffeine L1. Adding more caches can scale operations linearly or faster per affected key count.

Trade-off table:

| Approach | Benefit | Cost/risk |
| --- | --- | --- |
| Evict three exact keys | Minimal impact on unrelated keys | Must know exact three keys; stale if dependency missed |
| `allEntries` on list cache | Easy to ensure list has no stale entries in chosen cache | Cache miss avalanche, wipes other tenants, spikes Redis/DB QPS |
| Publish a new generation | Readers switch namespaces by version | Requires pointer/version design, cleanup, and migration |
| Write same result to two caches | Warms two lookup paths | Partial put failures; value type/schema must match |
| Invalidation events to all JVMs | Reduces L1 staleness | Delivery, ordering, retries, lag, and fan-out |
| Short TTL, fewer events | Lower messaging ops | Stale window, higher source misses/loads |
| Caffeine L1 + Redis L2 adapter | Cuts Redis round trips on hot set | Per-JVM heap/GC, multi-tier invalidation |

**There is no guarantee that "`@Caching` takes exactly one round trip".** Backends may optimize certain internal calls, yet annotations promise neither Redis pipelining, multi-key atomicity, nor hash-slot batching. Redis Cluster also imposes key co-location constraints for multi-key commands/scripts; forcing all cache keys into one hash tag for easy batching can create **hot slots**.

For write-heavy workloads, clearing entire search result sets on every update can cost more than caching saves. Place caches near high-reuse use cases, and measure **end-to-end API** cost rather than just cache interceptor time.

## 24. Monitoring effectiveness and correctness of `@Caching`

| Metric | Segmented by | Question to answer |
| --- | --- | --- |
| Cache hit/miss | Cache name, endpoint, instance | Are source loads genuinely avoided? |
| Cache put/evict/clear | Cache name and operation type | How many cache mutations does one update trigger? |
| Cache operation errors | Provider, failure class | Are partial updates or silent cache failures occurring? |
| Invalidation lag | Source commit → all views non-stale | How long does stale data linger? |
| Version mismatch | ID vs. SKU vs. category, L1 vs. L2 | Does the same entity return conflicting versions? |
| Redis QPS/latency | Node/command, Cluster slot if applicable | Does fan-out create a hot shard? |
| Caffeine heap/eviction | JVM, cache name | Is local caching causing GC and memory pressure? |
| Source QPS | Key type, endpoint, tenant class | Is `allEntries` causing a MISS cascade? |
| API p95/p99 and error rate | Request type, version, rollout | Is it faster while staying accurate? |
| Retry/outbox backlog | Event, consumer, age | Which invalidations are still pending? |

For example, a dashboard showing a 95% hit rate on `productById` while `productBySku` stays stale over 30 seconds: a nice hit rate **does not prove correctness**. Track `sourceVersion` and cross-view skew alongside hit rates.

**Never attach raw product IDs, user IDs, or tokens as per-key metric labels**: cardinality explodes and leaks data. Use controlled sampling/tracing and metrics grouped by cache/endpoint, version bucket, and tenant class.

### How should cache errors be handled?

Spring provides `CacheErrorHandler` to intercept get/put/evict/clear errors per provider and config. You may fall back on certain **read cache failures** if the source is healthy, yet never swallow post-commit eviction errors and claim "the system is consistent" when timely deletion is required.

When Redis is unavailable, every MISS hitting the DB directly can overload it. Use rate limiters/bulkheads, timeouts, circuit breakers, and backoff; distinguish **cache errors** from **cache misses** and `NOT_FOUND`.

## 25. Test suite reproducing common bugs

### A. Three keys evicted properly after update

1. Seed source data v7 and populate `productById`, `productBySku`, `categoryProducts`.
2. Call the `@Caching(evict=...)`-annotated method through the Spring-managed proxy.
3. Re-read all three lookup paths and verify v8 appears after source commit and invalidation.
4. Assert **source loader invocation counts**, not just final outputs.
5. Use another tenant's keys to verify unrelated entries are untouched under key-scoped policies.

### B. Wrong SpEL key or missing parameter metadata

1. Read path uses `tenantId:id`; eviction intentionally uses only `id`.
2. Verify eviction fails to remove the read entry and observe staleness.
3. Standardize key expressions or `KeyGenerator`, building with production parameter metadata settings.
4. For SpEL `#result`, test null returns and thrown exceptions so invalid keys are never generated randomly.

### C. Self-invocation bypassing the cache interceptor

1. A bean calls its own `@Caching` method directly.
2. Observe the backend is not invoked as expected in proxy mode.
3. Move to a proxied cross-bean public method.
4. Verify evict/put/loader counts and actual behavior.

### D. Transaction rollback and after-commit

1. Invoke a mutating command and intentionally throw before COMMIT.
2. With after-commit design, verify rolled-back transactions emit no invalidation.
3. Invoke a succeeding command and observe post-commit events/evictions.
4. Simulate a crash between DB commit and event delivery; verify outbox/reconciliation if required by contract.
5. Verify no slow loader can re-SET v7 after eviction using version-aware publishing if implemented.

### E. Partial failure when evicting multiple caches

1. Use a test `CacheManager`/`Cache` decorator that throws on one cache.
2. Observe other operations behave per actual provider semantics.
3. Never assume group rollback; assert each cache's individual state.
4. Test idempotent retries/event versioning to recover the un-evicted cache.
5. Verify errors never silently become `NOT_FOUND`.

### F. Caffeine JVM A and JVM B

1. Start two JVMs sharing the Caffeine cache name seeded with v7.
2. Have A run `@Caching(evict=...)`.
3. Verify B can still HIT L1 v7 without fan-out/version policies.
4. Add shared Redis L2 and multi-instance invalidation; measure convergence.
5. Simulate B offline during event delivery, then reconnecting; verify TTL or reconciliation.

### G. Stampedes and mixed Cacheable/Put

1. Send 100 concurrent MISS requests for one key on a single JVM.
2. Compare `@Cacheable(sync=true)` on a supported cache against manual `get→load→put`.
3. Repeat across multiple JVMs; verify `sync=true` does not create a shared distributed lock.
4. Try `@Caching(cacheable + put)` on one key in tests to observe semantics, then refactor into two separate methods.

### H. `allEntries` and Redis outages

1. Warm 10,000 entries across multiple tenants.
2. Run `@Caching(evict={..., @CacheEvict(allEntries=true)})` under realistic traffic.
3. Measure Redis `DEL`/`SCAN` (per provider), hit-rate collapse, origin QPS, and p99.
4. Inject Redis timeouts; verify recovery, retry/backoff, and outbox backlog.
5. Compare against versioned namespaces or targeted key invalidation.

Tests should not rely solely on single-JVM `@SpringBootTest` with an in-memory cache and claim cluster-wide consistency. Integrate real backends, network/fault injection, and barriers/hooks to reproduce races.

## 26. Case study: product changes SKU and moves category

A commerce API has three read endpoints:

~~~text
GET /products/id/42            -> productById[t7:42]
GET /products/sku/P-42          -> productBySku[t7:P-42]
GET /categories/books/products  -> categoryProducts[t7:books]
~~~

Product 42 initially has `sku=P-42`, `category=books`, `version=7`. In one transaction, the service updates it to `sku=P-42-B`, `category=office`, `version=8`.

Using only `@CachePut(productById)` by ID leaves the old SKU returning v7, `books` still listing the moved product, and `office` missing the new product. This is **cross-representation inconsistency**, not a mere cache expiry issue.

An after-commit event should include **both old and new identifiers**, not just post-update state:

~~~java
public record ProductMoved(
        String tenantId,
        long productId,
        String oldSku,
        String newSku,
        String oldCategory,
        String newCategory,
        long sourceVersion) {}
~~~

Dedicated invalidation bean:

~~~java
@Service
public class ProductMoveCacheInvalidator {
    @Caching(evict = {
        @CacheEvict(cacheNames = "productById",
                    key = "#p0.tenantId() + ':' + #p0.productId()"),
        @CacheEvict(cacheNames = "productBySku",
                    key = "#p0.tenantId() + ':' + #p0.oldSku()"),
        @CacheEvict(cacheNames = "productBySku",
                    key = "#p0.tenantId() + ':' + #p0.newSku()"),
        @CacheEvict(cacheNames = "categoryProducts",
                    key = "#p0.tenantId() + ':' + #p0.oldCategory()"),
        @CacheEvict(cacheNames = "categoryProducts",
                    key = "#p0.tenantId() + ':' + #p0.newCategory()")
    })
    public void invalidate(ProductMoved event) {
    }
}
~~~

This example assumes `categoryProducts` uses key `tenant:category`. If the real cache includes **page/sort/filter**, replace those evictions with a plan covering all derived views—such as per-category generations or an accurately invalidatable namespace; this snippet will not clear paginated variants by itself.

**A more reliable workflow:**

1. DB transaction reads prior state and updates product to v8 with proper constraints, capturing `oldSku/oldCategory`.
2. Write the event/outbox **in the same source transaction** so invalidation intent is not lost on crash.
3. After commit, the consumer reads the event and invokes the `@Caching` bean through its proxy with retries and metrics.
4. Read paths load snapshots with `sourceVersion`; stale v7 loaders cannot overwrite v8 when required by contract.
5. Caffeine L1 across JVMs receives invalidations or falls back to versions/TTLs.
6. Test concurrent requests: one reading old SKU, one updating category, and a paused loader.
7. Once processed, measure convergence lag across ID, SKU, and category—not just Redis ACKs.

This design uses `@Caching` to **declare known cache operations**. Source transactions, outbox, versioning, and multi-JVM delivery supply the missing guarantees.

## 27. Pre-production checklist for @Caching

~~~yaml
# Architectural specification, not runnable Spring Boot configuration.
service: DATA_CACHING
framework: spring-cache
operation:
  annotation: Caching
  uses: [Cacheable, CachePut, CacheEvict]
  cacheNames:
    - productById
    - productBySku
    - categoryProducts
keyContract:
  tenantAware: true
  versionedWhenSchemaChanges: true
  readWriteEvictExpressionsConsistent: true
lifecycle:
  ttl: defined-per-cache-provider
  eviction: bounded-by-capacity
  invalidation: after-source-commit
  negativeCaching: explicit-state-and-short-ttl
consistency:
  cacheGroupAtomicity: not-guaranteed
  sourceTransaction: authoritative
  lateLoader: version-aware-when-needed
  multiJVM: explicit-invalidation-or-freshness-policy
resilience:
  partialEviction: observable-and-retryable
  redisOutage: bounded-fallback
  stampede: single-flight-and-source-budget
observe:
  - cache-hit-miss
  - cache-evict-put-errors
  - invalidation-lag
  - source-version-mismatch
  - redis-qps-and-api-p99
  - jvm-heap-and-eviction
~~~

You should be able to answer:

1. **Why does one method need multiple operations?** Which views genuinely depend on the same change?
2. **Could one annotation with multiple `cacheNames` suffice?** Do the caches share the same key and policy?
3. **Do READ/PUT/EVICT SpEL keys match identically?** Are tenant, locale, and version/schema included?
4. **Is `#result` used in the right phase?** What if it is null, throws an exception, or `beforeInvocation=true`?
5. **Are conflicting `@Cacheable` and `@CachePut` combined?** Should they be split into separate methods?
6. **Is the method called through a Spring proxy?** Any self-invocation or beans outside Spring context?
7. **Do cache operations run strictly after DB commit?** Using transaction-aware manager/after-commit/outbox?
8. **What if partial deletion/put fails?** Are retries, idempotency, metrics, and version fencing in place?
9. **Are there unlisted list/derived keys?** Does `allEntries` delete too broadly and cause miss avalanches?
10. **Is Caffeine running across multiple JVMs alongside shared Redis?** Who keeps L1 A/B/C synchronized?
11. **Are TTL/eviction/negative caching** defined on each backend?
12. **Is the DB protected from stampedes** when many keys MISS together or Redis fails?
13. **Can a paused loader re-write an old entry after invalidation?** Is `sourceVersion`/generation enforced?
14. **Have p95/p99, source QPS, stale-read rate, and invalidation lag been measured** with before/after baselines?

## 28. Self-check questions

1. What problem does `@Caching` solve that a single `@CacheEvict` with one key cannot?
2. Compare `@Cacheable`, `@CachePut`, and `@CacheEvict` in terms of when the method runs and cache effects.
3. When is one `@CacheEvict(cacheNames={...}, key=...)` enough instead of `@Caching(evict={...})`?
4. Why is `@Caching` not equivalent to Redis `MULTI/EXEC` or pipelining?
5. A product has ID, SKU, and category; when SKU changes, should you invalidate **the old key or the new key**?
6. Where can `#result` be used, and how does `condition` differ from `unless`?
7. Why does combining `@Cacheable` and `@CachePut` on the same method produce confusing semantics?
8. Does `allEntries=true` delete by tenant/key prefix? What are the risks of clearing a large list cache?
9. In proxy mode, why can `this.invalidate()` skip caching advice?
10. Does `@Transactional` on the same method as `@Caching` prove eviction runs after commit?
11. How do `AFTER_COMMIT` events and a transactional outbox differ in reliability?
12. Are two `@CachePut` rules with the same result guaranteed to be all-or-nothing if Redis fails?
13. With Caffeine L1 across multiple JVMs, does a Redis `DEL` remove local entries on other JVMs immediately?
14. Does `@Cacheable(sync=true)` create cluster-wide distributed single-flight?
15. Why is a 30-second L1 TTL insufficient to guarantee source data is at most 30 seconds stale?
16. If a source times out, should you cache null/`NOT_FOUND` to shield subsequent requests?
17. Design a test where the DB rolls back yet the cache still gets prematurely cleared, and show how to fix it.
18. With 2,000 updates/s and 3 evictions/update, what is the ideal invalidation QPS?
19. If old SKU still hits v7 while ID returns v8, which metrics reveal the mismatch?
20. Why might a syntactically valid cache annotation fail to apply in production?

## 29. Conclusion: group declarations, not guarantees

**`@Caching` groups multiple `@Cacheable`, `@CachePut`, and `@CacheEvict` operations on one method to explicitly declare which cache views to read, write, or remove.** It is very helpful when one change impacts keys by ID, SKU, category, or other representations.

Yet a group of annotations **is not a transaction**: operations are not automatically atomic, array position guarantees no business execution order, and it does not clear Caffeine L1s across multiple JVMs. SpEL keys must align, calls must pass through Spring proxies, source transactions must commit before invalidation, and late loaders still require version checks when freshness is sensitive.

In **DATA_CACHING**, use `@Caching` to declare a **well-understood invalidation/refresh graph**, paired with TTLs, capacity eviction, single-flight, Redis/Caffeine backends, and measurements of latency, source QPS, and stale reads. Whenever strong consistency is required, enforce invariants at the authoritative source and implement after-commit/outbox/generations accordingly.

**Success is not writing fewer annotations, but ensuring every related read path converges on accurate data within acceptable bounds—and proving it through tests and operational metrics.**
