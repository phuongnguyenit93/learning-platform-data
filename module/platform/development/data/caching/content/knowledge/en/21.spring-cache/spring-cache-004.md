# Using @CachePut When the Method Must Still Execute

## Learning objectives

In the **Spring Cache** chapter of the **DATA_CACHING** module, this lesson analyzes when to use `@CachePut` to **always execute business logic and then update the cache with the returned result**. The focus is distinguishing it from `@Cacheable`, keeping read/write keys consistent, understanding transaction boundaries, and ensuring correctness when combining **Caffeine, Redis, TTL, invalidation, and distributed caching**.

After this lesson, you will be able to:

- Explain precisely why `@CachePut` **does not skip the method** even when the key already has a value in the cache.
- Choose between `@Cacheable`, `@CachePut`, `@CacheEvict`, and direct `Cache.put` operations per business flow.
- Write a service with a `@Cacheable` read path and a `@CachePut` update path using **the same cache name and same key**, returning a source-confirmed value.
- Understand `key`, `condition`, `unless`, `#result`, keys generated after entity creation, and differences between cache keys and method arguments.
- Identify **Spring AOP proxy** limits, self-invocation, method interceptability, exceptions, and async methods.
- Explain why `@CachePut` **does not create an atomic transaction** between the database and Redis/Caffeine, nor protect against out-of-order updates by itself.
- Design after-commit cache updates, conditional publishing by `sourceVersion`, or safe invalidation when high freshness is required.
- Separate record cache updates from invalidating list, page, search, and derived data caches.
- Test invocation counts, key alignment, cached values, rollbacks, cache failures, concurrency, and multi-instance setups; measure latency, hit rate, and correctness.

## 1. Core question: read from cache or still execute business logic?

Suppose an API has two operations:

- `GET /products/SKU-123`: only needs to **read** product details.
- `PATCH /products/SKU-123/price`: must **write the new price to the database**, check the version, and return the new snapshot.

For the read method, if the cache holds a valid snapshot, you can avoid calling the repository. For the price-update method, **you must never skip the DB update just because the cache already has the key**.

```mermaid
flowchart LR
    A[GET product] --> B{Cache hit?}
    B -->|Yes| C[Return cached snapshot]
    B -->|No| D[Execute source read method]
    D --> E[Put result into cache]
    E --> C
    F[PATCH price] --> G[Always execute update method]
    G --> H{Update succeeded?}
    H -->|Yes| I[Return new snapshot]
    I --> J[CachePut updates cache]
    H -->|No| K[Do not cache false success result]
```

Use:

- `@Cacheable` for **method-level read-through**: can serve from cache and **skip calling the method** on a cache hit.
- `@CachePut` for **logic that must execute**: once a result is returned, attempts to update the cache per the annotation.
- `@CacheEvict` when the old value **is no longer valid** and should be removed so the next read reloads it.
- `Cache.put(...)` or a custom cache adapter when you need a complex operation protocol that annotations cannot express.

**Lesson takeaway:** `@CachePut` is a tool for coordinating **method invocation and cache update**, not for replacing a business write with a cache write.

## 2. Comparison table: @Cacheable, @CachePut, and @CacheEvict

| Annotation | Is method called when key already exists in cache? | Primary cache effect | Typical use case |
| --- | --- | --- | --- |
| `@Cacheable` | **No**, if a valid cache hit occurs and interceptor actually runs | Miss → call method → cache valid result | Reading data |
| `@CachePut` | **Yes**, when method is called through cache interception | After method returns → update value per key/policy | Updating or proactively refreshing value |
| `@CacheEvict` | Method still runs, unless exceptions/other proxies interfere per app logic | Deletes one key/entire cache; default usually after method succeeds | Deleting/changing data or invalidation |
| `@Caching` | Depends on child annotation combination | Groups multiple cache operations | Write detail + evict list |
| `@CacheConfig` | Does not cache methods by itself | Shared settings like cache name | Reducing annotation repetition |

Several exceptions to note clearly:

- If `@CachePut` has a false `condition` or true `unless`, **the method still runs** while the put operation may be skipped.
- If the method throws an exception, there is normally no successful result to put into the cache via `@CachePut`; do not treat this as a system-wide rollback mechanism.
- The cache interceptor may not run due to **self-invocation, proxy configuration, or unsuitable methods**. In that case the method still executes, but **no annotation cache operation occurs**.
- `@CacheEvict(beforeInvocation = true)` deletes before invocation; do not confuse it with the default behavior of deleting after normal method completion.
- When the provider/backend fails, the outcome depends on `CacheErrorHandler` and app configuration; never assume cache writes always succeed.

### 2.1. A minimal comparison

```java
@Cacheable(cacheNames = "productById", key = "#p0")
public ProductView read(String id) {
    return repository.findView(id);
}

@CachePut(cacheNames = "productById", key = "#p0")
public ProductView refresh(String id) {
    return repository.findView(id);
}
```

If `productById["SKU-123"]` already has data:

- Calling `read("SKU-123")` through the Spring proxy: can return a cache hit **without running `repository.findView`**.
- Calling `refresh("SKU-123")` through the Spring proxy: still runs `repository.findView`, and uses the result to write to the cache.
- If `refresh` returns an old version from reading a lagging replica, `@CachePut` does not check versions itself and can overwrite with a regression.

## 3. In what order does @CachePut execute?

For a call processed by the Spring cache interceptor, the general flow is:

```text
Caller
  |
  v
Spring AOP cache interceptor
  |
  v
Evaluate applicability conditions per contract
  |
  v
Method always executes (business logic/repository)
  |
  +-- throws exception -> no successful result to cache put
  |
  +-- returns result
         |
         v
    Resolve key, put/unless conditions, and CacheManager
         |
         v
    Cache.put(key, result) if operation applies
         |
         v
    Return result to caller
```

Exact expression timing and interaction with other advice, especially `@Transactional`, depend on Spring version/configuration. This diagram is a **semantic model**, not a promise that every cache operation runs **after database commit**.

### 3.1. The method still runs whether or not a cache entry exists

Suppose the cache is empty:

```text
updatePrice("SKU-123", 1090000)
 -> real database UPDATE
 -> returns ProductView
 -> cache.put("SKU-123", new ProductView)
```

Suppose the cache already has a value:

```text
updatePrice("SKU-123", 1190000)
 -> real database UPDATE
 -> returns ProductView
 -> cache.put("SKU-123", new ProductView, replacing old value)
```

In both cases, **the business update must execute**. Never use `@Cacheable` on a write method because a cache hit could prevent the DB update **from running**.

### 3.2. The put operation uses the return value, not an automatic DB re-read

`@CachePut` does not re-query the repository for the newest data. It takes **the method's return value** per the annotation contract.

Therefore, the update method should return:

- A snapshot/DTO confirmed as successfully saved.
- All fields required by the read method.
- `sourceVersion`/timestamp if the system checks ordering and freshness.
- No lazy object graphs or session-bound references that serialize poorly.
- Data matching the tenant/locale/currency scope of the cache key.

If the method only returns boolean `true`, `@CachePut` risks putting a **boolean** into a cache expecting `ProductView`. If the method returns `void`, there is no meaningful snapshot to cache.

## 4. Standard example: updating price and caching the saved snapshot

Assume Java 17+, Spring Cache enabled, and a repository with an update method returning an **authoritatively confirmed snapshot**. `ProductRepository` and `ProductView` are application examples, not built-in Spring APIs.

```java
public record ProductView(
        String id,
        long priceMinor,
        String currency,
        long sourceVersion
) {}
```

Service:

```java
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView getById(String id) {
        return repository.findView(id);
    }

    @CachePut(
        cacheNames = "productById",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductView updatePrice(
            String id, long newPriceMinor, long expectedVersion) {

        return repository.changePriceAndReturnSnapshot(
                id, newPriceMinor, expectedVersion);
    }
}
```

Here:

1. `getById(id)` caches under key `id`.
2. `updatePrice(id, ...)` **always runs** `changePriceAndReturnSnapshot` when called through the proxy.
3. If the repository succeeds and returns `ProductView`, the annotation updates **the same key `id`**.
4. If the repository throws an exception on a version conflict, the method has no successful result and does not put a snapshot from that call.
5. `unless="#result == null"` prevents storing null values under this config; it does not turn source errors into `NOT_FOUND` and does not stop method execution.
6. The repository return value must be the **source-confirmed new snapshot**, not simply `new ProductView(id,newPrice,...)` assembled from request inputs before transaction success.

### 4.1. Why use `#p0`?

`#p0` references **the first parameter** in Spring Expression Language (*SpEL*). Using it avoids depending on whether parameter name `id` is retained in bytecode for reflection. If the project enables parameter-name metadata, `#id` is also readable.

Most importantly: **both read and update must use the same identity**. In this example, `#p0` is always the product ID; `newPriceMinor` and `expectedVersion` are **never** included in the product-ID snapshot's cache key.

### 4.2. This is not an atomic DB + cache transaction

The code above only illustrates `@CachePut` semantics. If DB commit fails **after** cache put, or cache put fails **after** DB commit, divergence can occur. Sections 11–14 cover ways to reduce that risk.

## 5. An especially dangerous bug: mismatched read and write keys

If you omit explicit `key`:

```java
@Cacheable("productById")
public ProductView getById(String id) { ... }

@CachePut("productById")
public ProductView updatePrice(
        String id, long newPriceMinor, long expectedVersion) { ... }
```

With the common default key generator:

- `getById("SKU-123")` derives its key from one argument `"SKU-123"`.
- `updatePrice("SKU-123",1090000,42)` derives its key from **all three arguments**, likely a `SimpleKey` of three values.

Thus `updatePrice` writes **a completely different cache entry**, while `getById` keeps hitting the stale value at key `"SKU-123"`.

**This bug makes teams believe `@CachePut` refreshed the cache while users keep seeing stale data.**

### 5.1. Alignment rule

Every cache name needs a **single key contract**:

```text
Cache name: productById
Logical key: canonical product ID
Read key:   canonical product ID
Write key:  canonical product ID
Evict key:  canonical product ID
```

If tenants can share SKUs, the key must include tenant:

```text
productByTenantAndSku(tenantId, sku)
 -> tenantId + ":" + sku, with escaping/validation
```

Share one `KeyGenerator` or canonical key builder across read/write/delete paths. Never build keys from raw user input containing unvalidated delimiters.

### 5.2. Golden tests for keys

Verify these cases:

- `getById("SKU-123")` and `updatePrice("SKU-123",...)` hit the exact same entry.
- Two tenants with the same SKU never share a key.
- Different locale/currency/permission scopes produce distinct keys if they alter the response.
- Entity ID case sensitivity is preserved per source rules.
- Raw tokens/emails never enter keys or logs.
- Rolling out a new key schema has a migration/invalidation plan so old/new pods do not mix keys unpredictably.

## 6. @CachePut with a key generated after creating a record

With `createProduct(...)`, the ID may only exist after insert, so it cannot always be taken from input arguments.

Spring supports accessing `#result` in **`@CachePut`'s key expression**, because the method has already executed and produced a return value.

Example (method defined to **always return a non-null `ProductView` or throw**):

```java
@CachePut(
    cacheNames = "productById",
    key = "#result.id()"
)
public ProductView createProduct(CreateProductCommand command) {
    return repository.insertAndReturnSnapshot(command);
}
```

`ProductView` is a Java record with an `id()` accessor. For a standard JavaBean DTO, use the appropriate property accessor, such as `#result.id` if the bean has `getId()`.

**Mandatory conditions:**

- Successful execution must return a non-null result; if `#result` is null, `#result.id()` will fail.
- The ID/result must be source-confirmed after insert.
- If the newly created entity changes lists/searches, dependent caches must also be invalidated.
- Cache write after creation is not an atomic transaction with the DB.
- If the created record has tenant/permission scoping, the key needs full scope, not just `id`.

### 6.1. `#result` does not behave identically across all attributes

- `@CachePut.key` can reference `#result` per annotation semantics.
- `unless` checks after the result is produced and can use `#result` to skip putting.
- `condition` normally relies on information available before processing the result; **do not design it around `#result`**.

Check the Spring Cache documentation for your project's version when writing complex SpEL or using reactive/async return types.

## 7. `@CachePut.condition` and `@CachePut.unless` differ

Both can restrict the **cache operation**, yet **neither skips the business method** like a `@Cacheable` cache hit.

Example:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0",
    condition = "#p1 >= 0",
    unless = "#result == null"
)
public ProductView updatePrice(
        String productId, long newPriceMinor, long expectedVersion) {
    return repository.changePriceAndReturnSnapshot(
            productId, newPriceMinor, expectedVersion);
}
```

- `condition`: decides whether the cache operation applies, using appropriate arguments/context.
- `unless`: prevents writing the result to cache **after the method returns** when true.
- `condition=false` still **does not skip the business method**.
- `unless=true` still **does not revert the DB update**.
- Business validation **must live in the service/domain layer**, not just in an annotation `condition`.

**Note on the example:** `newPriceMinor >= 0` here illustrates SpEL syntax, **not a reliable price validation mechanism**. The repository/domain must still reject invalid prices. Never rely on a cache condition to protect a database write.

### 7.1. Skipping cache updates when the result is unsuitable

Some methods return values in `DRAFT` or `PENDING` state or sensitive data that should not be cached:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0",
    unless = "#result == null || #result.sourceVersion() <= 0"
)
public ProductView refreshFromAuthoritativeSource(String id) {
    return repository.findAuthoritativeSnapshot(id);
}
```

In this example, `ProductView` is a record with `sourceVersion()`, and the contract assumes **valid source versions are greater than 0**. If your system allows version 0, replace the check with your source's validity rule. `unless` only controls the cache put; it does not replace validating `sourceVersion`, TTL/deadlines, or business success in the service.

### 7.2. "Do not cache null" does not mean "misses handled safely"

If an update method returns null on timeout, `unless="#result == null"` avoids storing null, yet the HTTP handler must still handle the failure properly. Never turn nulls from arbitrary errors into `NOT_FOUND`. For negative caching, use explicit status wrappers and separate TTLs.

## 8. @CachePut for "force refresh" when you still want to read the source

Not every method with `@CachePut` mutates the DB. A valid use case is **proactively refreshing the cache by re-reading the source**:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0",
    unless = "#result == null"
)
public ProductView forceReload(String id) {
    return repository.readFromAuthoritativePrimary(id);
}
```

When a caller invokes `forceReload("SKU-123")`, the method **must run** to re-read the source. Placing `@Cacheable` on the same method would let a cache hit skip the repository call, making "force" meaningless.

### 8.1. Force reload does not guarantee newer data

If the read source has:

- Replica lag.
- An un-updated search index.
- Downstream APIs with stale caches.
- Unaligned snapshot reads across partitions.
- An older version finishing later than a newer one.

then re-invoking the method **does not prove** the result is newer than the existing entry. If monotonic versioning is required, compare `sourceVersion` before publishing or read from a source with fitting consistency guarantees.

### 8.2. Do not force-refresh every request just because `@CachePut` exists

If every request calls `forceReload`:

- Cache hits never bypass repository/source execution.
- You still pay serialization and cache put overhead.
- Latency/source-load benefits drop and write churn rises.
- Hit rates on the `@Cacheable` path hide the cost of the force-refresh path.

Use `@CachePut` on flows that **genuinely must run the method**, rather than mechanically replacing `@Cacheable` on read-heavy APIs.

## 9. Should you put @CachePut and @Cacheable on the same method?

Usually **no**:

```java
@Cacheable(cacheNames = "productById", key = "#p0")
@CachePut(cacheNames = "productById", key = "#p0")
public ProductView find(String id) {
    return repository.findView(id);
}
```

The two annotations express conflicting intents:

- `@Cacheable` wants to skip the method on hit.
- `@CachePut` wants the method to run and overwrite the value.

Spring Cache documentation discourages combining them on the same method unless conditions are crafted so cases are mutually exclusive and evaluable beforehand. **Do not rely on `unless` over `#result` to reconcile them**, because `@Cacheable`'s decision may need to happen **before** the method runs.

Replace with two clearly separated methods:

```java
@Cacheable(cacheNames = "productById", key = "#p0")
public ProductView getById(String id) { ... }

@CachePut(cacheNames = "productById", key = "#p0")
public ProductView forceReload(String id) { ... }
```

This separation clarifies contracts, tracing, testing, and authorization.

## 10. Spring AOP proxy: why might the annotation not run?

Spring Cache typically relies on **AOP proxies** to intercept method calls. Only when an annotated method is called through a Spring-managed proxy does the interceptor handle caching.

### 10.1. Self-invocation

```java
@Service
public class ProductService {
    @CachePut(cacheNames = "productById", key = "#p0")
    public ProductView refresh(String id) {
        return repository.findView(id);
    }

    public ProductView refreshFromInside(String id) {
        return this.refresh(id);
    }
}
```

In standard proxy mode, `this.refresh(id)` is an internal call on the same object and **bypasses the proxy**. `refresh` still executes, yet `@CachePut` may **not be applied**.

The consequence is deceptive: the business update runs, HTTP returns the new response, yet the stale cache entry remains.

### 10.2. Solutions

- Move the annotated behavior into a **separate bean** and call it through a Spring-injected dependency.
- Or use an explicit cache adapter inside the application service instead of relying on annotations for complex orchestration.
- Write integration tests fetching the bean from **`ApplicationContext`** and asserting against the real cache.
- Understand your interception config (proxy-based vs. AspectJ weaving) before assuming any self-call is or is not intercepted.

### 10.3. Other limitations

- Methods not managed by Spring (objects created with `new`) do not go through proxies.
- `private` methods and certain `final`/non-overridable methods may not be intercepted under your active proxy configuration.
- Annotations on interfaces vs. implementations may behave differently depending on proxy type and config.
- `@EnableCaching` and `CacheManager` must be configured properly.
- With multiple `CacheManager` beans, confirm which manager handles the cache name.
- Annotation semantics for reactive/`CompletableFuture` return types vary by Spring/provider version; never assume Future wrappers, resolved values, and cache timing behave identically across versions.

**Testing actual execution matters more than merely seeing an annotation in source code.**

## 11. @CachePut does not create an atomic transaction between database and cache

A product update method typically does two things:

```text
Database: UPDATE product SET price=...
Cache:    PUT productById[SKU-123] = freshSnapshot
```

The database and Caffeine/Redis do not participate in **a single ACID transaction** created by `@CachePut`.

Even with:

```java
@Transactional
@CachePut(cacheNames = "productById", key = "#p0")
public ProductView updatePrice(String id, long priceMinor) {
    return repository.updatePrice(id, priceMinor);
}
```

**Do not conclude** the cache PUT necessarily happens **after the database commit succeeds**. The ordering of Spring advice (caching, transaction), transaction-aware cache wrappers, and project configuration determines when the cache operation runs.

### 11.1. Divergence scenarios

| Scenario | Database | Cache | Consequence |
| --- | --- | --- | --- |
| DB succeeds, cache put fails | Updated | May still hold old value | Readers hit stale data |
| Cache put happens before commit, DB rolls back | Update not saved | Holds uncommitted value | Readers receive invalid data |
| DB commits, process crashes before put | Updated | Lacks new version | Cache stale or miss |
| Cache put succeeds, invalidation message arrives later | Updated | Some pods still have old v | L1/L2 inconsistent |
| Two updates to same key finish out of order | v43 last in DB | Cache may be put with v42 last | Version regression |
| Cache put updates detail, list remains old | Updated | Fresh detail, stale list | Search/list results inconsistent |

Not all of these occur in every application, yet **`@CachePut` does not rule out any of these states by itself**.

### 11.2. What is the guaranteed contract?

`@CachePut` guarantees at the annotation level: when the operation applies to a suitably completed invocation, Spring asks the cache backend to perform a put with the corresponding key and result.

It does **not** guarantee:

- Durability of the put across process crashes.
- Redis cluster synchronization across all replicas.
- Simultaneous updates to Caffeine across all JVMs.
- Prior or atomic database commit.
- Protection against stale refills from older loaders.
- Invalidation of list/search caches.
- Read-after-write or linearizable consistency.

## 12. TransactionAwareCacheManagerProxy: deferring puts until after-commit

Spring provides `TransactionAwareCacheManagerProxy` to wrap a `CacheManager` and align certain cache operations with the active synchronized transaction. For supported operations, `put` can be **deferred until after the transaction commits successfully** instead of executing immediately.

Conceptual configuration example with Caffeine:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;
import org.springframework.context.annotation.Bean;
import java.time.Duration;

@Bean
CacheManager cacheManager() {
    CaffeineCacheManager delegate = new CaffeineCacheManager(
            "productById");

    delegate.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3)));

    return new TransactionAwareCacheManagerProxy(delegate);
}
```

**This is a configuration option, not a distributed protocol.**

### 12.1. Benefits

- Reduces the chance of a business method's `put` executing **before its enclosing transaction commits** when using supported cache operations with active transaction synchronization.
- If the transaction rolls back, corresponding deferred operations are not applied.
- Useful for a baseline guarantee of "do not cache results from rolled-back transactions" on update methods.

### 12.2. Limitations to understand

- If no synchronized transaction is active when the operation runs, the cache may put immediately.
- Still no single ACID transaction across DB and Redis: DB can commit, then cache put fails.
- The process can crash between commit and the cache callback; there is no durable retry by default.
- Operations such as `putIfAbsent` or immediate invalidations have distinct API semantics; never assume every operation defers like `put`.
- If another bean uses an unwrapped `CacheManager` or writes to Redis directly, that path bypasses the policy.
- With Redis backends, Spring Data Redis/`RedisCacheManager` transaction support and transaction-aware wrappers are separate configuration concerns that must be checked individually, not equated.

**Conclusion:** after-commit shrinks one class of races, but still does not guarantee the cache was updated successfully after every commit.

## 13. @TransactionalEventListener and transactional outbox

Another approach separates **business writes** from **cache publication**:

```text
DB Transaction:
    update Product v42
    save outbox event ProductChanged(v42)
    COMMIT

Event consumer / after-commit handler:
    invalidate productById[SKU-123]
    (or conditional put snapshot v42)
```

### 13.1. Event listener running after commit

```java
import org.springframework.context.event.EventListener;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onProductChanged(ProductChanged event) {
    cacheInvalidationService.invalidateProduct(event.productId());
}
```

`ProductChanged` and `cacheInvalidationService` are hypothetical types/services that the application must supply. This handler reduces premature in-process invalidation when a transaction rolls back.

**However, an in-process listener is not a durable event bus.** If the process crashes after commit before the event finishes processing, the cache update can be lost. Never equate `@TransactionalEventListener` with a transactional outbox.

### 13.2. Durable outbox

For reliable cross-service/cross-pod synchronization:

1. Write the product change and outbox event **in the same DB transaction**.
2. A dispatcher/CDC reads the outbox after commit and publishes to a broker.
3. Consumers process **idempotently**, with retry/backoff, dead-lettering, and observability.
4. Caffeine L1 and Redis L2 are invalidated or updated according to proper versions/generations.
5. Readers verify freshness or source versions if stronger consistency than eventual invalidation is needed.

**Not every project needs an outbox.** If short TTLs and eventual consistency are acceptable, simple invalidation or cache-aside may suffice. An outbox is appropriate when business guarantees and distributed topology demand higher reliability.

## 14. Two updates to the same key arriving out of order: @CachePut does not stop regressions

Suppose the DB uses optimistic locking and products have monotonically increasing `sourceVersion`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    participant C as Cache
    A->>DB: Update product to v42
    DB-->>A: Return Product v42
    Note over A: Thread A pauses before cache put
    B->>DB: Update product to v43
    DB-->>B: Return Product v43
    B->>C: CachePut v43
    A->>C: Late CachePut v42 arrives
    Note over C: Cache holds v42 if put ignores version
```

**By default, `@CachePut` writes unconditionally by key/result without atomically comparing `sourceVersion`** against the current entry.

### 14.1. Solutions by requirement level

- If the system tolerates **brief eventual consistency**: use `@CacheEvict` instead of proactively putting snapshots; reads after invalidation reload from the source.
- If the cache must keep versions **non-regressing**: use a cache adapter supporting **version-conditional publishing**. For Caffeine, implement atomic per-entry updates appropriately; for Redis, use same-slot Lua/transactions to compare versions before writing.
- If keys can be deleted/evicted: storing a version **only inside the missing entry** cannot block stale refills; consider reliable generations/tombstones/watermarks or re-reading the source.
- With multiple tenants/locales: version comparisons must match the exact entity and scope; never compare versions across independent sources.

### 14.2. When should you avoid @CachePut?

When the update flow requires:

- Compare-and-swap by `sourceVersion`.
- Atomic updates of payload, metadata, and TTL together.
- Fencing tokens, generations, or multi-key coordination.
- Preventing resurrection after DELETE/RESTORE.
- Guarding against overwrites from stale refreshes/replicas.
- Propagating invalidations across tiers and services where events may be dropped.

In such cases a bare annotation is not enough. Use a **cache publication service** calling an adapter with conditional write logic, or cache-aside with invalidation and reconciliation.

## 15. @CachePut does not replace @CacheEvict for lists, pages, and searches

When a product's price changes, dependent caches may include:

```text
productById[SKU-123]              <- detail
productList[category=keyboard]    <- list
searchResult[filter=price_range]  <- search results
topProducts[category=keyboard]    <- ranking
priceSummary[category=keyboard]   <- aggregate
```

`@CachePut(cacheNames="productById", key="#p0")` affects only **its declared cache name and key**. It **does not deduce** dependent lists/searches needing invalidation.

### 15.1. Using @Caching for simple scopes

```java
import org.springframework.cache.annotation.CachePut;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

@Caching(
    put = {
        @CachePut(
            cacheNames = "productById",
            key = "#p0",
            unless = "#result == null")
    },
    evict = {
        @CacheEvict(
            cacheNames = "productList",
            allEntries = true)
    }
)
public ProductView updatePrice(String id, long newPriceMinor) {
    return repository.updatePrice(id, newPriceMinor);
}
```

This flow **can** update the detail entry and clear the entire `productList` cache after the method. Note, however:

- This is not an atomic transaction across the two caches.
- Child operation ordering must not be relied upon for strong business invariants without a dedicated protocol.
- `allEntries=true` on list caches can trigger **large cold-cache storms**; measure and use only when the contract allows.
- Other search/ranking/category caches are not evicted unless explicitly declared.
- Updates outside this process/bean still bypass the annotation.

### 15.2. When dependencies are numerous and distributed

For search results with many filters and pages, `allEntries=true` on shared Redis can be prohibitively expensive or trigger stampedes. Consider:

- Domain events carrying old/new categories and relevant dependencies.
- Cache group generations/versioned query keys.
- Outbox events + idempotent consumers.
- TTLs matching the freshness budget.
- Prewarming hot keys and origin rate limits.

Never sprinkle `@CacheEvict(allEntries=true)` "just to be safe" without calculating the impact on hit rate and origin QPS.

## 16. Redis and Caffeine: which tier does @CachePut affect?

In a two-tier application:

```text
                 +-----------------------+
Client -> Pod A ->| Caffeine L1 (Pod A)   |
                 +-----------------------+
                            |
                         Redis L2
                            |
                         Database
```

A `@CachePut` targeting `CaffeineCacheManager` updates **the cache object in the JVM of the pod running the method**. It **does not update Caffeine on Pod B, Pod C...** and does not update Redis.

A `@CachePut` targeting `RedisCacheManager` writes to Redis via that manager, yet Caffeine L1 on pods **does not automatically drop its entry**.

**Do not assume adding multiple cache names to an annotation automatically builds a consistent L1 → L2 protocol.** The Spring Cache abstraction must be paired with an adapter/composite cache explicitly managing read order, write/invalidation propagation, and failure semantics.

### 16.1. Multi-tier scenarios to test

| Scenario | What can happen | Mitigation |
| --- | --- | --- |
| Pod A updates Caffeine L1, Pod B hasn't received event | Pod B still returns old value | L1 invalidation events, conservative TTL |
| Redis L2 gets v42, L1 still holds v41 | L1 hit shadows newer L2 | Versioning/generation or L1 invalidation |
| Pod A updates L1, Redis L2 still v41 | Pod B misses L1 and reads stale Redis | Ordered L2 publish/invalidate |
| Redis PUT fails after DB commit | Some readers remain stale | Retry/reconciliation/TTL, error observability |
| Redis L2 populated from lagging replica | Newer version can be regressed | Source-version conditional publish |
| Pod restarts, cold Caffeine L1 | Redis L2 absorbs spike | Monitor L2 QPS, origin limiter |
| `@CachePut` runs via self-invocation | Cache update skipped | External proxy call or explicit adapter |

### 16.2. TTL and cache re-writes

`@CachePut` typically creates or replaces an entry; provider TTL/expiry applies from **the cache write time**, ignoring the source data's age.

If a result carries a source `validUntil` with only 30 seconds left, putting it into Redis/Caffeine with a fixed 5-minute TTL can **extend the lifetime of stale data**.

For hard freshness:

- Carry `sourceVersion` and `validUntil` alongside the snapshot.
- Set **remaining TTL** when writing to Redis/Caffeine.
- If the provider/annotation lacks dynamic per-result TTL, use an adapter or per-entry expiry checks.
- Never serve a value past its deadline even if the cache returns a hit under storage TTL.

## 17. Cache errors: DB write succeeded yet put failed

When caching is an optimization, the backend can be unavailable. For example:

```text
PATCH price
 -> DB commit v42 succeeded
 -> Redis SET timed out
 -> Business method/operation already succeeded
```

The system must choose a policy:

- **Fail open** for non-critical cache writes: preserve business success, record telemetry, and enqueue repair/invalidation as appropriate.
- **Fail closed** if the cache genuinely enforces business invariants (usually indicating it is no longer a pure cache).
- **Conditional retry** that prevents regressions (requires versioning/fencing).
- **Fallback** reading the source directly on critical read paths when cache consistency is uncertain.

### 17.1. CacheErrorHandler

Spring Cache provides `CacheErrorHandler` to handle errors in cache operations. A custom handler can customize how exceptions surface to callers.

**Do not automatically swallow all exceptions**:

- If Redis PUT fails silently in a handler, callers assume all is well; emit metrics and trigger remediation.
- If Redis GET fails, policy may fall back to the source; never label errors as cache misses in metrics.
- If the cache holds authorization or strong-consistency business data, fail-open is not always safe.
- If required cache updates retry, prevent old retries from overwriting newer versions.

Providers fail in different ways (serialization, network, timeout, codec, transaction). Classify root causes rather than catching `Exception` uniformly and ignoring everything.

### 17.2. Do not infer cache put success from the return value

A method can return successfully while the subsequent cache operation fails. To measure accurately, track separately:

```text
business_update_success_total
cache_put_attempt_total
cache_put_success_total
cache_put_failure_total
cache_read_hit_total
cache_read_miss_total
cache_stale_served_total
```

These are **illustrative application-defined metric names**; Spring/Caffeine/Redis do not necessarily emit all of them out of the box.

## 18. Do not cache void, command status, or unstable objects

`@CachePut` stores the **return value**, not arbitrary details of the source mutation.

### 18.1. Avoid placing on void methods

```java
@CachePut(cacheNames = "productById", key = "#p0")
public void changePrice(String id, long newPriceMinor) {
    repository.updatePrice(id, newPriceMinor);
}
```

There is no new `ProductView` to put. Depending on the provider and null-caching policy, this may fail expectations or store the wrong type.

Instead:

- Return the **exact snapshot** from the update method when using `@CachePut`.
- Or use `@CacheEvict` if no new snapshot is returned and the next read can reload.
- Or call a dedicated cache publication adapter after source confirmation.

### 18.2. Avoid methods returning status instead of snapshots

```java
@CachePut(cacheNames = "productById", key = "#p0")
public boolean changePrice(String id, long price) {
    return repository.updatePrice(id, price);
}
```

If `productById` expects `ProductView` while the result is a boolean, readers can suffer cast/deserialization errors or wrong data.

**Write flows returning command-status results** should generally evict or separate read models; never use `@CachePut` as a shortcut to "mark as updated".

### 18.3. Avoid caching mutable JPA entities

A JPA entity can contain:

- Uninitialized lazy-loaded associations.
- Complex bidirectional graphs.
- Mutable collections.
- Sensitive fields that should not be exposed.
- State bound to a persistence context.

Putting it straight into Redis can fail serialization or create massive payloads. In Caffeine, multiple threads sharing the mutable object can cause data races.

Use **immutable DTOs/snapshots** that are confirmed, with clear identity and `sourceVersion`.

## 19. Monitoring @CachePut effectiveness and cache impact

An update-heavy API might attach `@CachePut` to every write. That does not automatically raise hit rates, because:

- Writes do not generate new read traffic by themselves.
- Newly put entries may never be read again before TTL expires.
- High update churn across many keys creates write amplification.
- Redis network/serialization takes extra load.
- Each pod's Caffeine L1 serves only a fraction of read traffic.
- List/search caches can stay stale despite fresh detail puts.

### 19.1. Metrics to monitor

| Metric | Question to answer |
| --- | --- |
| Business method invocations/s | Is `@CachePut` genuinely never skipping methods? |
| Successful DB commits/s | How many updates became authoritative state? |
| Cache put attempts/s, success/failure | Are cache operations executing and succeeding? |
| Cache hit/miss on read paths | Do updates reduce source reads on subsequent requests? |
| Key mismatch/cross-tenant tests | Do readers hit the exact identity and scope? |
| Redis SET latency p95/p99 | Are extra puts creating network/serialization pressure? |
| Caffeine evictions/heap/GC | Is update churn displacing the hot set in L1? |
| Remaining TTL/source freshness | Are puts granting excessive lifetimes to old snapshots? |
| Version regressions/stale served | Are out-of-order puts or stale refills occurring? |
| Invalidations and event lag | Are lists/searches/other Caffeine caches updated in time? |
| Origin QPS and update latency | Does caching cut reads while slowing writes? |
| Cache error/fallback rate | Do Redis outages break update APIs? |

### 19.2. Counting at the business boundary

Illustrative Spring/Micrometer snippet:

```java
import io.micrometer.core.instrument.MeterRegistry;

public ProductView updatePrice(
        String id, long newPriceMinor, long expectedVersion) {
    registry.counter("product.price.update.attempt").increment();

    ProductView saved = repository.changePriceAndReturnSnapshot(
            id, newPriceMinor, expectedVersion);

    registry.counter("product.price.update.success").increment();
    return saved;
}
```

This code focuses solely on business counters; to measure **cache put success/failure**, instrument the `Cache` adapter/`CacheManager` appropriately. Never place a `cache.put.success` counter inside the method body and claim the interceptor succeeded: Spring applies the cache operation **outside the method body**, potentially after return or after commit.

### 19.3. Post-deployment analysis

After adding `@CachePut` to an update method, compare:

- Do subsequent GET requests experience fewer origin misses?
- How do Redis SET volume, write latency, and `used_memory` change?
- Does DB update p95 rise due to cache writes on the critical path?
- Are stale responses increasing due to older `v` puts or key mismatches?
- Through cold starts, expiry, and invalidation, does the cache still meet freshness SLAs?

**Increasing cache put count is not a performance goal**, merely an intermediate activity.

## 20. Testing semantics through Spring proxies and real caches

Tests instantiating `new ProductService(...)` directly **do not test annotations**. Obtain the bean from a Spring `ApplicationContext` or use a test framework enabling caching with `@EnableCaching` and an appropriate `CacheManager`.

### 20.1. Testing read-cache and write-cache behavior

Suppose the test repository defines:

```text
getById("SKU-123") 1st time -> repository.findView -> v41
getById("SKU-123") 2nd time -> cache HIT, findView not called
updatePrice("SKU-123",...) -> repository.changePriceAndReturnSnapshot -> v42
getById("SKU-123") next time -> cache HIT v42, findView not called
```

Expectations:

- `findView` is called **exactly once** before the update.
- `changePriceAndReturnSnapshot` is called **exactly once** even though the cache already held v41.
- `getById` after update returns v42.
- Read and update keys are identically `"SKU-123"`.
- Cache name is `productById` and backend matches the intended provider.

### 20.2. Spring test with an in-memory CacheManager

Compact JUnit 5 example combining test config with a mock repository:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = ProductCacheTest.Config.class)
class ProductCacheTest {

    @Configuration
    @EnableCaching
    static class Config {
        @Bean
        CacheManager cacheManager() {
            return new ConcurrentMapCacheManager("productById");
        }

        @Bean
        ProductRepository productRepository() {
            return mock(ProductRepository.class);
        }

        @Bean
        ProductService productService(ProductRepository repository) {
            return new ProductService(repository);
        }
    }

    @Autowired ProductService service;
    @Autowired ProductRepository repository;

    @Test
    void cachePutExecutesMethodAndUpdatesSameEntry() {
        ProductView v41 = new ProductView(
                "SKU-123", 100000L, "VND", 41L);
        ProductView v42 = new ProductView(
                "SKU-123", 120000L, "VND", 42L);

        when(repository.findView("SKU-123")).thenReturn(v41);
        when(repository.changePriceAndReturnSnapshot(
                "SKU-123", 120000L, 41L)).thenReturn(v42);

        assertEquals(v41, service.getById("SKU-123"));
        assertEquals(v41, service.getById("SKU-123"));

        assertEquals(v42,
                service.updatePrice("SKU-123", 120000L, 41L));
        assertEquals(v42, service.getById("SKU-123"));

        verify(repository, times(1)).findView("SKU-123");
        verify(repository, times(1))
                .changePriceAndReturnSnapshot(
                        "SKU-123", 120000L, 41L);
    }
}
```

This tests Spring Cache semantics; real projects require full Spring Test, JUnit, Mockito configuration, and the presented interfaces/DTOs. When tests share a context, clear caches and reset mocks between tests to avoid state bleed.

**Why is this test important?** It uses the **Spring-managed proxy** of the service and proves the update method runs despite an existing cache entry. A plain unit test calling the method body directly can miss key-mismatch or self-invocation bugs completely.

## 21. Test matrix for errors, transactions, and concurrency

| Scenario | Passing criteria |
| --- | --- |
| First read, empty cache | `@Cacheable` executes method and caches result |
| Second read, valid entry | `@Cacheable` skips method, returns cache hit |
| Update when cache already has key | `@CachePut` **still executes** update method |
| Update returns new snapshot | Cache under same key holds saved snapshot |
| Default read/update keys with different args | Golden test catches mismatch |
| Create with generated ID | `#result` computes right key after method returns |
| Null result with `unless` | Null not put into cache; business method still ran |
| Condition false | No put; method still ran and domain validation still applied |
| Method throws before return | No false success snapshot cached |
| Repository optimistic-lock conflict | Rejected candidate not put |
| Method returns void/boolean | Wrong type never placed in snapshot cache |
| Self-invocation | Test demonstrates annotation can be bypassed |
| Bean created with `new` | No Spring interception |
| DB rollback with transaction-aware cache | Cache holds no rolled-back snapshot on configured path |
| DB commits then Redis put times out | Error/retry/repair policy applies; errors not hidden |
| Two updates v42/v43 complete out of order | No regression if invariant requires monotonic versions |
| DELETE after update | Cache entry not resurrected by old loader |
| Update detail and search list | Dependent caches invalidated in proper scope |
| Pod A updates Caffeine, Pod B holds old v | Events/TTL/revalidation resolve within SLA |
| Redis L2 updated, other L1 un-invalidated | No stale hits violating freshness |
| Redis unavailable | Fallback/error classification matches data criticality |
| Older source snapshot re-put | Remaining TTL/version controlled |
| Concurrent cache misses after evict | Single-flight/origin limiter within budget |
| Test with multiple `CacheManager`s | Annotation targets right manager/namespace |
| Warmup and short TTL | p95/p99 and origin QPS stay within SLO |

### 21.1. Controlled concurrency test

A critical test:

```text
1. Seed productById[SKU-123] = v41.
2. Thread A runs update -> DB returns v42, paused before cache put.
3. Thread B runs update -> DB returns v43 and cache puts v43.
4. Resume Thread A to complete putting v42.
5. Assert cache never returns v42 if monotonic versions are required.
```

**With bare `@CachePut`, this test can FAIL.** That signals the need for conditional publish/generation or invalidate + reload designs, not something short TTLs alone can fix.

### 21.2. Testing post-commit cache failure

Inject a Redis `SET` timeout:

- Does the DB update commit?
- What does the API return per its published contract?
- How long does the stale cache entry survive?
- Are there retry/reconciliation events, or only TTL bounding?
- Must read-after-write fall back to source when the cache write fails?
- Do metrics distinguish cache errors from business errors?

This test separates **cache optimization** from **business durability dependencies**. If cache write success is mandatory to confirm an update, reconsider the architectural boundary.

## 22. Checklist when choosing @CachePut

Before adding `@CachePut` to a method, check:

1. **Must the method actually run** even if the cache has a value? If it is read-only, use `@Cacheable`.
2. **Does the method return the exact value to cache?** If it returns void/boolean, eviction is usually more suitable.
3. **Has the repository/source confirmed the result?** Never cache snapshots guessed from inputs.
4. **Are read and update keys identical?** Do not let the default key generator key off extra arguments.
5. **Do tenant, locale, permissions, and currency** affect the response? Include scope in the key.
6. **Can the result be null?** Handle `unless`/wrappers and error logic properly.
7. **Is the proxy active?** Avoid internal `this` calls and verify annotations execute.
8. **Is transaction timing verified?** Never assume the annotation is after-commit.
9. **Is there a cache failure policy?** DB commit + Redis timeout must still be handled.
10. **Does concurrent update order matter?** If so, design version compare/fencing.
11. **Are other caches affected?** Lists/searches/rankings need separate invalidation.
12. **Are there multiple JVMs/tiers?** Local Caffeine puts do not refresh the whole cluster.
13. **Is source TTL reset erroneously on put?** Carry `validUntil` and remaining lifetime.
14. **Is the value immutable/serializable** and schema-compliant? Avoid mutable JPA entities.
15. **Is observability sufficient?** Measure DB success, put success/failure, hit/miss, staleness, and p99.
16. **Do proxy tests prove** both method execution and accurate cache updates?
17. **Can deployments/failovers** cause old readers to read a different schema? Keep version/namespace contracts explicit.
18. **If strong correctness is needed**, is the annotation still sufficient? Be ready to switch to an explicit adapter protocol.

## 23. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `@Cacheable` on DB updates | Hits can skip writes | Use `@CachePut` or write + invalidate |
| Thinking `@CachePut` checks cache before running | Misunderstands annotation purpose | Method always runs; put is a side effect |
| Omitting `key` on read/update with differing arg counts | Writes different cache key; readers stay stale | Share canonical key builder |
| Caching boolean/void return values | Wrong value type cached | Return new DTO or evict |
| Assembling new value from input before DB confirms | May cache uncommitted state | Return authoritative snapshot |
| Using `condition` for business validation | Method still executes even when condition is false | Validate in domain/service layer |
| Expecting `unless` to roll back DB | Only skips cache put | Proper transactions/exceptions |
| Using `#result` in unsupported expressions | SpEL failure or missing result | Follow `@CachePut`/`unless` contract |
| `#result.id()` when result is null | Evaluation error | Non-null contract or explicit handling |
| Calling annotated method via `this.method()` | Bypasses proxy | External bean call or adapter |
| Caching mutable JPA entities directly | Lazy serialization/mutable races | Immutable DTOs |
| Assuming `@Transactional + @CachePut` is atomic | DB/cache diverge on rollback/failure | After-commit, retry/outbox/TTL |
| Enabling transaction-aware and assuming puts never drop | Crash after commit still loses operations | Reconciliation/durable outbox if needed |
| Unconditional puts for concurrent updates v42/v43 | Cache regresses | Version-based compare-and-publish |
| Updating only detail on price change | Lists/searches/rankings stay stale | Dependency invalidation |
| Putting Redis while forgetting pod Caffeines | L1 hits serve old values | Distributed invalidation/generations |
| Putting local Caffeine and thinking Redis updated | Other pods read stale Redis | Orchestrate L1/L2 |
| Granting full fresh TTL to an older snapshot | Exceeds hard freshness | Remaining TTL/source deadline |
| Swallowing all Redis exceptions | Cache failures hidden | Metrics, controlled fallback/retries |
| Equating put counters with put success | Unknown if interceptor/provider succeeded | Instrument Cache adapter |
| Attaching cache key/tenantId as metric labels | Unbounded time-series cardinality | Low-cardinality labels |
| Using `@CachePut` on every force-refresh read | Eliminates origin-load savings | Force only when necessary |
| Not testing through Spring context | Unit tests miss proxy bugs | Integration test `CacheManager` and bean proxies |

## 24. Case study exercise

A catalog service provides read and update APIs. The system uses **Spring Cache + Caffeine L1 across 6 pods and Redis L2**, with database optimistic locking via `sourceVersion`. It caches details, category lists, and search results.

A developer writes:

```java
@Cacheable("productById")
public ProductView getById(String id) {
    return repository.findView(id);
}

@CachePut("productById")
@Transactional
public boolean updatePrice(
        String id, long newPriceMinor, long expectedVersion) {
    repository.updatePrice(id, newPriceMinor, expectedVersion);
    return true;
}
```

Observed issues:

- Updates succeed yet subsequent GETs keep returning the old price.
- Redis L2 is fresh, yet some pods return v41 from Caffeine L1.
- Two back-to-back updates produce v42 and v43; the cache sometimes reverts to v42.
- After a price update, price-filtered product lists keep showing the old order.
- When Redis `SET` times out, the database committed yet the API returns an error.
- Another method inside the same bean calls `this.updatePrice(...)`.
- An UPDATE returns boolean instead of a snapshot.

### 24.1. Questions

1. Why is using `@Cacheable` on `updatePrice` semantically wrong?
2. With the current code, do `getById("SKU-123")` and `updatePrice("SKU-123", 120000, 41)` share the same default cache key?
3. If `@CachePut` puts boolean `true` into `productById`, what can happen when GET expects `ProductView`?
4. Rewrite the update method to return the new `ProductView` and use `key="#p0"`.
5. Does `@CachePut` ever skip the method if the key already exists in the cache?
6. Do `condition=false` and `unless=true` cause the DB update to be skipped?
7. If a new ID is only assigned after CREATE, how can `@CachePut.key` be built?
8. Why can `this.updatePrice(...)` fail to apply `@CachePut`?
9. Do `@Transactional` and `@CachePut` guarantee the put runs after DB commit or rolls back cleanly with the DB?
10. Which risk does `TransactionAwareCacheManagerProxy` mitigate, and what does it not solve?
11. If the DB commits v42 and then Redis `PUT` times out, state an appropriate fallback/reconciliation policy.
12. If two threads update v42/v43 and annotation puts finish out of order, what mechanism should be used?
13. Why is updating `productById` insufficient to refresh category lists/search results?
14. If Redis L2 has v43 while Pod B still holds L1 v41, what additional design is required?
15. When copying a source value with 30 seconds of hard TTL left into L1, should L1 receive a fresh 5-minute TTL?
16. In tests, how many times should `repository.updatePrice` be verified as called when the cache already has an entry?
17. Why do cache put metrics recorded inside the method body not prove the cache put succeeded?
18. Propose a test suite covering transaction rollback, Redis failure, self-invocation, and concurrent versions.
19. When should `@CacheEvict` be chosen over `@CachePut`?
20. Name six metrics confirming the solution is both correct and lowers latency/source load.

### 24.2. Reference answers

1. `@Cacheable` can skip the method on hits; business writes must always execute.
2. Not necessarily. One arg typically uses the ID string; three args likely produce `SimpleKey(id,price,version)`.
3. Wrong value type cached; casts/deserialization or reader logic can fail.
4. `@CachePut(cacheNames="productById",key="#p0")` and return an authoritative `ProductView`, never a boolean.
5. No; the method still executes on intercepted calls and is never skipped by a cache hit.
6. No. They constrain cache operations, never replacing business validation or updates.
7. Use `key="#result.id()"` on a method returning a non-null record carrying the source-assigned ID.
8. Calls via `this` can bypass the Spring proxy in proxy mode.
9. No. Advice/cache operation timing depends on configuration; DB + cache are not atomic.
10. Can defer supported puts until after-commit; crash windows and post-commit put failures still exist.
11. Emit metrics; retry/repair/invalidate or temporarily bypass cache on appropriate read paths. Never swallow errors unconditionally.
12. Conditional publish using `sourceVersion`/generation/fencing, or invalidate + reload where appropriate.
13. Detail keys do not cover membership, sorting/ranking, pagination, or aggregates.
14. Distributed L1 invalidation, TTL/version checks, or generations designed per SLA.
15. No. Grant only the **remaining hard TTL** or enforce the source deadline.
16. Once per successful update request, even if the cache already has an entry; test through the Spring proxy.
17. Puts run in the interceptor/provider, potentially after the body and with failures; instrument the cache adapter.
18. Test rollback avoids putting false snapshots; DB commit + Redis error; `this` bypass; out-of-order v42/v43; verify eventual reconciliation.
19. When no snapshot is returned or source reload is preferred, when concurrency risks regressions, or when dependent invalidations and freshness matter more than keeping an old candidate.
20. Business DB commit success, cache put attempts/success/failure, read hit/miss, stale/version regressions, Redis latency, origin QPS, end-to-end p95/p99, and invalidation lag.

## Takeaways

**`@CachePut` fits cases where a method must execute even if the cache holds the key**, using its **return value** to update the cache. It differs from `@Cacheable`—which can avoid method execution on cache hits—and `@CacheEvict`—which removes invalid entries. Using `@CachePut` safely requires **returning an authoritative snapshot**, sharing **identical cache names/keys** across reads and writes, understanding `condition`/`unless`/`#result`, and verifying the **Spring AOP proxy** actually intercepts invocations. **`@CachePut` does not make DB + cache an atomic transaction**, does not stop concurrent stale writes, does not invalidate lists/searches, and does not sync Caffeine across JVMs or other tiers. Where strict freshness is required, pair it with after-commit hooks, durable outboxes, `sourceVersion`/fencing, invalidations, and remaining TTLs; when annotations are too restrictive, use a **cache adapter with an explicit protocol**. Measure business method invocations, cache PUT outcomes, read hits/misses, origin QPS, p95/p99, and stale violations together to ensure caching lowers latency **while preserving accurate data**.
