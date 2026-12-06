# Using @CacheEvict to Delete Entries or Entire Cache Regions

> **Module:** DATA_CACHING · **Chapter:** Spring Cache
>
> When a record in the database is updated, its copy in the cache may no longer be valid to serve readers. Spring Cache provides the `@CacheEvict` annotation to **remove an entry by key** or **clear all entries in a cache name**. The syntax is brief, yet correctness depends on many factors: key generation in `@Cacheable`, DB commit timing, how Spring proxies intercept calls, the `CacheManager` type, JVM count, and concurrent readers loading data. This lesson progresses from basic usage to real-world scenarios involving Caffeine, Redis, invalidation, TTL, cache stampedes, and measurement.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `@CacheEvict(key=...)` deleting **a single entry** from `@CacheEvict(allEntries=true)` clearing **all entries of a cache region**.
2. Correctly use `cacheNames`/`value`, `key`, `condition`, `beforeInvocation`, `cacheManager`, `cacheResolver`, and know when `@Caching` is needed.
3. Design keys for `@Cacheable` and `@CacheEvict` that **match in semantics, types, and serialization**, including tenant, locale, and projection.
4. Explain proxy/AOP mechanics, self-invocation, and why calling a method within the same bean can skip the annotation.
5. Analyze invalidation **after DB commit**, exceptions/rollbacks, cache deletion failures, and races between slow loaders and writers.
6. Distinguish deletion in local Caffeine, shared Redis, and multi-pod Caffeine L1 + Redis L2.
7. Know when clearing an entire region triggers mass cache misses, DB overload, or loss of observability; evaluate epoch/versioned keys.
8. Build Java/Spring examples, write real integration tests through proxies, and measure hit/miss, evictions, latency, source QPS, and commit-to-visible.

**Central question:** When the source changes, exactly **which entries become invalid**, **when are they deleted**, and **how do we verify read paths do not keep serving stale copies beyond the allowed bound?**

## 2. Reviewing cache-aside and the role of eviction

In the cache-aside pattern, the application checks the cache first, queries the source DB/API on a miss, and stores the result. `@Cacheable` implements this pattern at the Spring method boundary, while `@CacheEvict` ensures subsequent reads reload the entry.

~~~mermaid
flowchart TD
    A["Client GET card 982"] --> B["CachedProductReader via Spring proxy"]
    B --> C{"Entry exists for cache key?"}
    C -->|Hit| D["Return cached value"]
    C -->|Miss| E["Repository queries DB"]
    E --> F["Cache value if valid"]
    F --> D
    W["Admin UPDATE card 982"] --> X["DB commit"]
    X --> Y["@CacheEvict matching key after commit"]
    Y --> Z["Next GET misses and reloads"]
~~~

Three concepts must be separated:

| Concept | Question | Example |
| --- | --- | --- |
| **Active eviction/invalidation** | When a value is known invalid, which cache entries do we drop? | `@CacheEvict` deletes `productCard:tenant42:id982` |
| **Expiration/TTL** | How long may an entry remain per policy? | Caffeine `expireAfterWrite(60s)`, Redis TTL |
| **Capacity eviction** | When storage is full, which entry gets evicted? | Caffeine `maximumSize`, Redis `maxmemory-policy` |

`@CacheEvict` only **invalidates cached copies**. It does not run `DELETE` on the DB, does not roll back committed transactions, and does not broadcast notifications to all other JVMs.

### 2.1. Not every deletion is an error

When `@CacheEvict` works properly, the next GET will **miss more often** and hit the source. That is an intentional trade-off to avoid stale values. A sound system measures both **freshness** and **source QPS**: deleting too little causes staleness; deleting too broadly overloads the DB.

## 3. @CacheEvict syntax and attribute meanings

~~~java
@CacheEvict(cacheNames = "productCards", key = "#p0")
public void invalidateOne(ProductKey key) {
    // Method body runs according to the application protocol.
}
~~~

| Attribute | Meaning | Notes |
| --- | --- | --- |
| `cacheNames` or `value` | Selects one or more cache names | It is a **cache region name**, not a literal Redis key |
| `key` | Spring SpEL expression identifying the entry to delete | Must match the reader's key generation |
| `keyGenerator` | Bean generating keys when SpEL `key` is omitted | Do not combine `key` and `keyGenerator` in the same operation |
| `allEntries` | `true` to delete every entry in the cache name | Not a single key; do not pair with `key` for selective filtering |
| `beforeInvocation` | `false` default: evict after method succeeds; `true`: before method runs | Changes behavior when the method throws an exception |
| `condition` | SpEL deciding whether eviction executes | A wrong condition retains stale data; do not confuse with `unless` |
| `cacheManager` | Selects a specific cache manager by bean name | Useful when both Caffeine and Redis exist in one app |
| `cacheResolver` | Bean dynamically choosing cache instances per invocation | Do not declare alongside `cacheManager` for the same operation |

**Distinction:** `@CacheEvict` is not equivalent to `@CachePut`. `@CachePut` writes the method result into the cache; `@CacheEvict` removes the mapping so the next request reads the source unless another cache tier serves a hit.

### 3.1. Default execution after successful invocation

~~~java
@CacheEvict(cacheNames = "productCards", key = "#p0")
public void update(ProductKey key) {
    repository.update(key);
}
~~~

With `beforeInvocation=false`, the standard caching interceptor performs eviction **after the target method completes normally**. If the method throws an exception, post-invocation eviction normally **does not happen**. That does not automatically mean the DB rolled back: if the DB already committed and another exception occurred afterward, stale cache data can remain. The real milestone must be **DB commit**, not just "the method returned".

### 3.2. What is a cache region?

If `cacheNames="productCards"`, a cache manager may manage one cache instance with that name:

~~~text
productCards
  key=tenant:42:id:982:locale:vi -> Card rev 7
  key=tenant:42:id:983:locale:vi -> Card rev 11
  key=tenant:84:id:982:locale:en -> Card rev 4
~~~

Evicting one key removes one mapping. `allEntries=true` deletes **every mapping in the `productCards` region managed by the selected cache manager**, across all tenants if they share that cache name. Never assume `allEntries` means "all entries for the calling tenant".

## 4. Deleting one entry by key: full read and write example

For `@CacheEvict` to genuinely delete the entry stored by `@Cacheable`, both annotations must target **the same cache name, the same key, and the same cache manager**.

### 4.1. Key and value models

~~~java
// ProductKey.java - Java 17
public record ProductKey(
        long tenantId,
        long productId,
        String locale
) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        String locale,
        long revision,
        String title
) {}
~~~

If the same product ID exists across multiple tenants, the cache key must include `tenantId`. If cards differ by locale, it must include `locale`. Key records should be immutable; values should also be immutable DTOs so callers cannot mutate cached references.

### 4.2. Repository and read service

~~~java
// ProductRepository.java
import java.util.Optional;

public interface ProductRepository {
    // Optional.empty() only when source confirms product does not exist.
    // DB errors must throw, never masquerade as NotFound.
    Optional<ProductCard> findFromPrimary(ProductKey key);

    // Update executes within the caller/service transaction.
    ProductCard updateTitle(ProductKey key, String newTitle);
}
~~~

~~~java
// CachedProductReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        unless = "#result == null"
    )
    public ProductCard read(ProductKey key) {
        // Caller must authenticate + check permissions before the cache proxy.
        return repository.findFromPrimary(key).orElse(null);
    }
}
~~~

Here `unless="#result == null"` merely illustrates avoiding storing null as NotFound. Depending on version/`CacheManager`, Spring may use a null-value sentinel adapter; **never** assume native Caffeine stores nulls or that all providers automatically skip nulls. In production, test negative caching and error mapping against your real provider.

### 4.3. Separating the transaction writer into its own bean

~~~java
// ProductTxWriter.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductTxWriter {
    private final ProductRepository repository;

    public ProductTxWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProductCard rename(ProductKey key, String newTitle) {
        return repository.updateTitle(key, newTitle);
    }
}
~~~

~~~java
// ProductMutationService.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductMutationService {
    private final ProductTxWriter writer;

    public ProductMutationService(ProductTxWriter writer) {
        this.writer = writer;
    }

    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public ProductCard rename(ProductKey key, String newTitle) {
        // Calls another bean through its transaction proxy;
        // writer's transaction completes before facade returns.
        return writer.rename(key, newTitle);
    }
}
~~~

The key point of this example: `CachedProductReader`, `ProductTxWriter`, and `ProductMutationService` are **separate beans**, with public methods called through appropriate Spring proxies. `ProductTxWriter.rename` finishes its transaction (including commit) before the facade `rename` returns normally; then default `@CacheEvict` can delete the key. This is not a crash-durable protocol: the process can still crash after commit before eviction, and Redis deletion can fail. The transaction/outbox sections below address those limits.

### 4.4. Both expressions generate the same key

~~~text
Reader:
  cacheNames="productCards"
  key="#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"

Writer:
  cacheNames="productCards"
  key="#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"

Input ProductKey(42, 982, "vi")
=> key "42:982:vi" in both places
~~~

If the writer used only `productId` or changed parameter order while keeping `#p0`, the annotation would delete **a different key** and the stale entry would survive. Larger systems should centralize key formatting in a helper/`KeyGenerator`, define explicit rules, and test key equality across both paths.

## 5. Clearing an entire region with `allEntries=true`

When an event invalidates **the entire contents of a cache name**, `allEntries=true` can be used:

~~~java
@CacheEvict(cacheNames = "catalogSummary", allEntries = true)
public void publishNewCatalogEdition() {
    catalogRepository.publishAndCommitNewEdition();
}
~~~

In this example, the repository method is assumed to have committed by the time it returns; if it runs inside an outer uncommitted transaction, cache clearing may not happen after commit. **Never use** this annotation merely because you do not know which keys to delete.

### 5.1. `allEntries` clears only the selected region, not every cache in the app

~~~text
CacheManager
  productCards:
    K1, K2, K3
  catalogSummary:
    S1, S2
  countryCodes:
    C1

@CacheEvict(cacheNames="catalogSummary", allEntries=true)
=> catalogSummary is empty.
=> productCards and countryCodes keep their entries.
~~~

If multiple cache names are specified, the operation applies to those regions per the chosen provider. There is no cross-region cache transaction guaranteed by a single annotation.

### 5.2. Never use `key` to narrow `allEntries`

~~~java
// Right: clear the entire region.
@CacheEvict(cacheNames = "catalogSummary", allEntries = true)
public void clearSummaries() {}

// Right: delete one entry by key.
@CacheEvict(cacheNames = "catalogSummary", key = "#p0")
public void clearSummary(String key) {}
~~~

`allEntries=true` does not mean "delete all entries whose key starts with tenant 42". The `key` attribute is not a prefix filter for full-region clears; in Spring Cache, avoid combining `allEntries=true` with `key` expecting a prefix scan. To delete **a subset belonging to one tenant**, consider selective eviction, per-tenant group epochs/namespaces, or scoped cache names.

### 5.3. Using `@Caching` when regions have different keys

~~~java
import org.springframework.cache.annotation.Caching;
import org.springframework.cache.annotation.CacheEvict;

@Caching(evict = {
    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    ),
    @CacheEvict(
        cacheNames = "tenantCatalogSummary",
        key = "#p0.tenantId()"
    )
})
public void onProductChanged(ProductKey key) {
    // Delete the specific card and the tenant summary.
}
~~~

A product change can affect both the per-ID card and the tenant-level aggregated summary. The two regions use different keys, so `@CacheEvict(cacheNames={"productCards","tenantCatalogSummary"}, key="#p0")` would not delete both properly. `@Caching(evict={...})` lets you declare each rule, yet does not make the evictions **atomic with DB commit** or across providers.

## 6. Keys must match exactly between read and delete paths

A `@CacheEvict` annotation can execute without error yet delete **the wrong entry** if its SpEL or key generator differs from the reader. This bug is dangerous: no exception is thrown, stale entries keep hitting, and the bug disappears only when TTL expires.

### 6.1. Default keys when no `key` is specified

Under Spring Cache's default `SimpleKeyGenerator`, the general rule is:

| Method call parameters | General default key |
| --- | --- |
| No parameters | `SimpleKey.EMPTY` |
| One non-null parameter | That argument itself |
| Multiple parameters | A `SimpleKey` wrapping the arguments |

For example:

~~~java
// Reader takes a single ProductKey parameter.
@Cacheable(cacheNames = "productCards")
public ProductCard read(ProductKey key) { /* ... */ }

// Writer takes ProductKey and title: default key will differ from reader.
@CacheEvict(cacheNames = "productCards")
public void rename(ProductKey key, String title) { /* ... */ }
~~~

The read path uses `ProductKey`, while the delete path defaults to `SimpleKey(ProductKey, String)`. Result: the cache retains the stale card. Specify the exact same `key` or a tested shared `KeyGenerator`.

### 6.2. Using positional SpEL parameters for stability

~~~java
@Cacheable(
    cacheNames = "productCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public ProductCard read(ProductKey key) { /* ... */ }

@CacheEvict(
    cacheNames = "productCards",
    key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
)
public void rename(ProductKey key, String title) { /* ... */ }
~~~

`#p0` or `#a0` references the first argument, avoiding dependence on whether parameter names were preserved at compile time. `#root.args[0]` also accesses arguments. Conversely, `#key` works only when Spring has parameter-name metadata from appropriate compiler configuration.

In real applications, keys must include every dimension affecting the value: currency, projection, visibility, data schema version, and tenant. If cached values vary by principal, never cache a shared entry while bypassing authorization.

### 6.3. Building keys in a shared helper

Instead of duplicating long SpEL strings everywhere:

~~~java
// ProductCacheKeys.java
public final class ProductCacheKeys {
    private ProductCacheKeys() {}

    public static String card(ProductKey key) {
        return "card:v3:tenant:" + key.tenantId()
                + ":id:" + key.productId()
                + ":locale:" + key.locale();
    }
}
~~~

~~~java
@Cacheable(
    cacheNames = "productCards",
    key = "T(com.example.cache.ProductCacheKeys).card(#p0)"
)
public ProductCard read(ProductKey key) { /* ... */ }

@CacheEvict(
    cacheNames = "productCards",
    key = "T(com.example.cache.ProductCacheKeys).card(#p0)"
)
public void rename(ProductKey key, String title) { /* ... */ }
~~~

`com.example.cache.ProductCacheKeys` is an **illustrative package**; replace it with your actual package and place the class accordingly. The main point is a single shared, unit-tested key function used by both reader and writer rather than brittle SpEL literals.

### 6.4. Custom `KeyGenerator` across multiple methods

~~~java
// ProductCardKeyGenerator.java
import java.lang.reflect.Method;
import org.springframework.cache.interceptor.KeyGenerator;

public final class ProductCardKeyGenerator implements KeyGenerator {
    @Override
    public Object generate(Object target, Method method, Object... params) {
        if (params.length == 0 || !(params[0] instanceof ProductKey key)) {
            throw new IllegalArgumentException("Expected ProductKey at p0");
        }
        return ProductCacheKeys.card(key);
    }
}
~~~

Register a bean named `productCardKeyGenerator` and use it:

~~~java
@Cacheable(
    cacheNames = "productCards",
    keyGenerator = "productCardKeyGenerator"
)
public ProductCard read(ProductKey key) { /* ... */ }

@CacheEvict(
    cacheNames = "productCards",
    keyGenerator = "productCardKeyGenerator"
)
public void rename(ProductKey key, String title) { /* ... */ }
~~~

If a writer method has a different first parameter or a reader takes a different DTO, this `KeyGenerator` fails loudly instead of silently deleting the wrong entry. **Never declare both `key` and `keyGenerator`** on the same cache operation.

### 6.5. Same logical key across different providers still may not match

Caffeine may use a record key with `equals/hashCode`; `RedisCacheManager` may encode keys to strings via conversion/serialization. Verify same cache manager, cache name, key type, and key prefix. An eviction targeting Caffeine does not delete a Redis key of the same name, and vice versa.

## 7. `beforeInvocation` and `condition`: timing and conditions of deletion

### 7.1. `beforeInvocation=false` — default

~~~java
@CacheEvict(
    cacheNames = "productCards",
    key = "#p0",
    beforeInvocation = false
)
public void performUpdate(String key) {
    repository.update(key);
}
~~~

When called through the proxy, eviction runs **after the method returns normally**. If `repository.update` throws an exception, the annotation typically does not delete the entry. This is the usual choice when you only want to evict after a successful update; however, if the actual transaction **has not committed** when the method returns, a race window still exists.

### 7.2. `beforeInvocation=true` — delete before the method runs

~~~java
@CacheEvict(
    cacheNames = "productCards",
    key = "#p0",
    beforeInvocation = true
)
public void performUpdate(String key) {
    repository.update(key);
}
~~~

Eviction is requested **before the target method runs**, even if the method later throws an exception. This can cause unnecessary misses when the UPDATE fails, or allow a concurrent reader to load an **uncommitted stale snapshot** and repopulate the cache. Thus `beforeInvocation=true` **is not a fix for staleness** and should not be the default for DB updates.

It can fit operations requiring the cache to be cleared **regardless of whether the method body subsequently succeeds or fails**, provided you prove early deletion does not compromise data or source QPS.

### 7.3. `condition` decides whether to delete

~~~java
@CacheEvict(
    cacheNames = "catalogOverview",
    allEntries = true,
    condition = "#p0"
)
public void publishIfChanged(boolean changed) {
    // Assumes 'changed' was reliably verified prior to calling the method.
}
~~~

Eviction runs only when the condition evaluates to true. If `changed=false` yet the method still mutates data, the cache goes stale. Never use `condition` merely to shave a few cache commands when business semantics are uncertain.

**Key difference:** `unless` is available on `@Cacheable`/`@CachePut` to inspect the return value after execution; `@CacheEvict` provides `condition` and `beforeInvocation`, without an equivalent `unless` for arbitrary post-execution result checks. For eviction decisions depending on **committed outcomes**, implement the condition in the service/after-commit event or another explicit design.

### 7.4. Exception behavior table

| Configuration | Method succeeds | Method throws exception |
| --- | --- | --- |
| Default `beforeInvocation=false` | Deletes after method completes normally | Normally does not delete |
| `beforeInvocation=true` | Deletes before invoking method | Already deleted before exception occurred |
| `condition=false` | Does not delete | Does not delete |
| `condition=true` | Follows `beforeInvocation` timing | Follows `beforeInvocation` timing |

These are semantics of **method-call cache interception**; they do not automatically reflect DB transaction commit/rollback in another layer, nor provide atomicity across multiple cache names.

## 8. Transactions: "method return" does not always mean "DB committed"

Two interceptor groups commonly coexist in a Spring service:

- Spring Transaction: starts transactions and commits/rolls back at `@Transactional` boundaries.
- Spring Cache: reads/writes/evicts cache at `@Cacheable`/`@CachePut`/`@CacheEvict` boundaries.

If both annotations sit on the same method, **advice/interceptor ordering** decides when eviction occurs relative to transaction commit. Never assume `@Transactional` + `@CacheEvict` automatically "always deletes after commit". Verify actual ordering in your framework config, or separate transaction boundaries explicitly.

### 8.1. Race when deleting before commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB primary
    participant C as Cache
    participant R as Reader
    W->>D: BEGIN; UPDATE rev 8 (uncommitted)
    W->>C: evict key (happens too early)
    R->>C: GET key
    C-->>R: miss
    R->>D: SELECT in another transaction
    D-->>R: rev 7 still committed
    R->>C: PUT rev 7
    W->>D: COMMIT rev 8
    Note over C,D: DB has rev 8 but cache holds rev 7
~~~

Once commit finishes without another invalidation, the cache can keep serving the stale revision until TTL expires. `beforeInvocation=true` makes this window even wider for source writes.

### 8.2. What does deleting after commit look like?

One option places the write transaction in a separate bean so the `@CacheEvict` facade only returns normally after the transactional bean's method has committed (as in Section 4). Another option registers an after-commit listener:

~~~java
// ProductChanged.java
public record ProductChanged(ProductKey key) {}
~~~

~~~java
// ProductCommandService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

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
    public void rename(ProductKey key, String newTitle) {
        repository.updateTitle(key, newTitle);
        events.publishEvent(new ProductChanged(key));
    }
}
~~~

~~~java
// ProductAfterCommitListener.java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductAfterCommitListener {
    private final ProductCacheInvalidator invalidator;

    public ProductAfterCommitListener(ProductCacheInvalidator invalidator) {
        this.invalidator = invalidator;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onProductChanged(ProductChanged event) {
        invalidator.evictCard(event.key());
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheInvalidator {
    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()"
    )
    public void evictCard(ProductKey key) {
        // Eviction occurs through cache proxy when listener calls this bean.
    }
}
~~~

This flow assumes an active Spring transaction when `publishEvent` runs. By default, `@TransactionalEventListener` does not execute for events published outside a transaction unless fallback is enabled. The listener fires in the `AFTER_COMMIT` phase, and `@CacheEvict` runs through **the proxy on the separate bean**.

**Limitation:** in-process Spring events are not durable. A process crash after DB commit and before the listener finishes can leave the cache un-evicted. Nor can an exception thrown by the listener "undo" the committed DB transaction. For crash-resilient invalidation, use a **transactional outbox**, retries/consumer checkpoints, or reconciliation, alongside TTL/hard stale age.

### 8.3. How far does a transaction-aware `CacheManager` help?

Some Spring cache setups support **transaction-aware cache decoration**, deferring eligible `put/evict/clear` calls until after successful transaction commit. This helps when operations run inside a transaction and the manager supports the mechanism.

However, never assume every `CacheManager` or every operation is automatically transaction-aware. Inspect manager wrapping, deferral capabilities, non-deferred operations, post-commit errors, and behavior when no transaction is active. **A transaction-aware cache manager does not enroll Redis/Caffeine in a DB transaction via atomic two-phase commit.**

### 8.4. What if cache deletion fails after commit?

~~~text
DB COMMIT rev 8: OK
Redis cache eviction: timeout
Caller receives response: depends on API contract
Cache may still hold rev 7
~~~

Never report "the DB transaction rolled back" when the commit actually succeeded. Design to separate **business write outcome** from **cache invalidation outcome**, with metrics, retries/outbox, and pending-reconciliation markers when needed. If policy chooses to fail the request because freshness cannot be assured, remember caller retries of the business operation can cause duplicate side effects.

## 9. Spring proxy and self-invocation: the annotation might never run

Spring Cache typically works via **AOP proxies**. Callers must go through a Spring-managed proxy. Here is a common bug:

~~~java
@Service
public class ProductService {
    @Cacheable(cacheNames = "productCards", key = "#p0")
    public ProductCard read(String key) {
        return loadFromDatabase(key);
    }

    public void rename(String key, String title) {
        updateDatabase(key, title);
        evict(key); // Direct internal call on the same object.
    }

    @CacheEvict(cacheNames = "productCards", key = "#p0")
    public void evict(String key) {}
}
~~~

When `rename` calls `this.evict(key)` (or implicitly `evict(key)`), the call **bypasses the proxy** in standard proxy caching mode, so the annotation performs no eviction. No error is necessarily logged; stale entries keep hitting.

### 9.1. How to fix it

- Extract `ProductCacheInvalidator` into a separate bean and invoke it via a Spring-injected dependency.
- Or access `CacheManager`/`Cache` directly to call `evict(key)` at the designated point.
- Check method visibility and bean lifecycle; never instantiate `new ProductService()` outside Spring expecting AOP.
- Alternative AOP modes (like AspectJ weaving) exist when environments demand them, though they should not mask unclear bean boundaries by default.

### 9.2. `@Cacheable` also suffers from self-invocation

If a `@Cacheable` method is called internally within the same bean, caching advice is likewise bypassed, causing repeated source reads despite the annotation. Tests must therefore include **real proxy call paths**, not just unit tests on plain Java objects.

### 9.3. Authorization must not live only inside a `@Cacheable` body

On a cache hit, the method body may **not execute**. If access checks reside only inside `CachedProductReader.read`, requests getting a hit risk bypassing authorization. Enforce authorization at a boundary executed for every request prior to cache lookup; keys must also reflect tenant/visibility semantics accurately.

## 10. Caffeine `CacheManager` and the scope of local deletion

Example Caffeine cache configuration in Spring Boot:

~~~java
// LocalCacheConfig.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class LocalCacheConfig {
    @Bean("localCacheManager")
    CaffeineCacheManager localCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager(
                        "productCards", "catalogSummary");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(60))
                .recordStats());
        return manager;
    }
}
~~~

~~~java
@CacheEvict(
    cacheManager = "localCacheManager",
    cacheNames = "productCards",
    key = "#p0"
)
public void invalidateLocalCard(String key) {}
~~~

In this example, each JVM manages local cache instances. `@CacheEvict` against `localCacheManager` on Pod A **does not delete** caches on Pod B. `allEntries=true` likewise clears only the corresponding region in **the cache manager of the pod running the operation**, without broadcasting.

### 10.1. Matching `cacheNames` does not create a global cache

With 30 service replicas, there can be 30 distinct copies of `productCards` in heap. Two pods can hit different revisions. With local caches:

~~~text
Pod A: productCards["42:982:vi"] = rev 8
Pod B: productCards["42:982:vi"] = rev 7
Pod C: productCards["42:982:vi"] = miss
DB:    product 982 revision 8
~~~

`@CacheEvict` on A does not force B and C to converge. You need multi-pod invalidation events, revision/epoch checks, or hard TTLs matched to freshness requirements. If events are dropped while a pod is offline, simply reconnecting the listener does not replay missed changes.

### 10.2. Two cache regions may need different TTLs and capacities

The config above shares **the same builder** for `productCards` and `catalogSummary`. Yet catalog summaries can be large and rarely accessed, while cards are small and hot. When distinct policies are needed, register individual `CaffeineCache` instances with separate builders or use distinct named cache managers; never apply identical TTL/size mechanically across all cache names.

### 10.3. Evicting a key or clearing a region does not free heap immediately

Caffeine manages entries, references, and maintenance inside the JVM; GC reclaims objects only when no strong references remain elsewhere. `@CacheEvict` removes the mapping from the cache region, which does not mean heap drops instantaneously at that millisecond. Monitor `estimatedSize`, heap usage, and GC instead of interpreting eviction as instant RAM reclamation.

## 11. Redis `CacheManager` and `allEntries` on shared caches

With Redis as the cache provider, `@CacheEvict` translates into delete operations against the Redis cache region managed by that manager. Redis keys are commonly prefixed by cache name (e.g., `productCards::...`), though prefix, serializer, and clear behavior depend on configuration.

~~~java
// RedisCacheConfig.java - Spring Data Redis illustration
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class RedisCacheConfig {
    @Bean("redisCacheManager")
    CacheManager redisCacheManager(
            RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration config =
                RedisCacheConfiguration.defaultCacheConfig()
                        .entryTtl(Duration.ofSeconds(90))
                        .disableCachingNullValues()
                        .computePrefixWith(name -> "app:v3:" + name + "::");

        return RedisCacheManager.builder(connectionFactory)
                .cacheDefaults(config)
                .build();
    }
}
~~~

~~~java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productCards",
    key = "#p0"
)
public void evictRedisCard(String key) {}

@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "catalogSummary",
    allEntries = true
)
public void evictAllRedisSummaries() {}
~~~

Here `computePrefixWith` sets namespace prefix `app:v3:` alongside the cache name. Inspect the actual key serializer, key conversion, and physical prefix written to Redis; never assume a SpEL string equals the physical Redis key when using a custom `RedisCacheConfiguration`.

### 11.1. Clearing Redis can scan many keys

In common Spring Data Redis versions/configs, clearing a whole region can discover keys by prefix/pattern and delete them—for example via `KEYS` or `SCAN` strategies inside `RedisCacheWriter`. The distinction matters greatly:

- `KEYS` on a large keyspace causes **blocking and latency spikes** on the Redis node.
- `SCAN` iterates incrementally yet must account for batching, duplicates, and new keys written during the scan.
- Redis Cluster has multiple primaries; verify the cache writer/driver supports clearing across the active topology rather than assuming scanning one node covers the cluster.
- Whole-region clearing is **not atomic**: concurrent readers/writers can insert keys mid-scan.

Avoid calling `allEntries=true` on hot paths for Redis caches with millions of keys purely for convenience. Benchmark, pick a strategy fitting your Redis client/version, and account for potential Redis and downstream DB overload.

### 11.2. Key prefixes are a critical safety boundary

If Redis is shared across multiple cache names or applications, **disabling prefixes** or making a prefix too broad can cause a region clear to wipe unintended keys. Always verify namespaces, serializers, deployment environments, and patterns used by the cache writer. Never design `allEntries=true` as "wipe all of Redis" unless that is explicitly the controlled goal.

### 11.3. Redis does not replace the DB as source

A successful Redis `@CacheEvict` only means the cache entry/region was processed by the provider. It does not confirm DB transaction commit, does not ensure L1 Caffeine caches received invalidation, and does not prove a Redis replica lacks an older snapshot. In Redis Cluster, node changes/failovers can also cause eviction timeouts with uncertain outcomes; use retries/repair per operation type.

## 12. Multiple `CacheManager`s and L1/L2 tiers

A Spring app might use:

~~~text
CatalogReader
  +-- Caffeine L1 (localCacheManager, per pod)
  +-- Redis L2 (redisCacheManager, shared)
  +-- DB primary/source
~~~

A single annotation:

~~~java
@CacheEvict(
    cacheManager = "redisCacheManager",
    cacheNames = "productCards",
    key = "#p0"
)
public void invalidate(String key) {}
~~~

targets only the selected Redis manager. If L1 still holds rev 7, GETs on Pod B can hit L1 and **never ask Redis** even though Redis has rev 8 or was deleted. Both tiers' policies must be synchronized.

### 12.1. Multi-tier invalidation approaches

| Approach | Advantage | Limitation |
| --- | --- | --- |
| Short L1 TTL only | Simple, no event system needed | Stale window can last up to TTL; no read-after-write guarantee |
| Invalidation events to all pods | Shrinks staleness faster than TTL | Events can lag, duplicate, or drop; needs catch-up/reconciliation |
| Redis Pub/Sub fan-out | Lightweight for real-time notices | Offline subscribers miss messages; no history replay |
| Durable outbox/event log + consumers | Supports replay, retry, lag monitoring | Higher ops complexity, needs idempotency/ordering |
| Revision/epoch in cache key/value | Cuts risk of serving wrong version | Must distribute epoch reliably without stale metadata; old keys await TTL/eviction |
| Read source when strong consistency needed | Guaranteed by transaction/source policy | Adds latency and source load |

### 12.2. `@Caching` with two `CacheManager`s has no atomic transaction

~~~java
@Caching(evict = {
    @CacheEvict(
        cacheManager = "localCacheManager",
        cacheNames = "productCards",
        key = "#p0"
    ),
    @CacheEvict(
        cacheManager = "redisCacheManager",
        cacheNames = "productCards",
        key = "#p0"
    )
})
public void evictBothAtThisPod(String key) {}
~~~

This can clear both cache managers **within the single JVM handling the method**, but does not clear Caffeine on other JVMs. If the second eviction fails after the first succeeds, there is no automatic cross-cache rollback transaction. The contract must specify retries/reconciliation and what clients observe during the convergence window.

## 13. Race: deletion succeeded yet stale data returns to the cache

`@CacheEvict` does not guarantee that an entry reloaded after deletion reflects only the new version. A reader may have started loading old data **before the writer committed**.

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as DB primary
    participant W as Writer
    R->>C: @Cacheable GET K
    C-->>R: miss
    R->>D: SELECT K
    D-->>R: revision 41
    W->>D: UPDATE and COMMIT revision 42
    W->>C: @CacheEvict(K)
    Note over C: K has been deleted
    R->>C: @Cacheable stores revision 41 after method
    Note over C: K holds stale snapshot again
~~~

This schedule can still happen **when eviction runs after commit**. `@Cacheable(sync=true)` coordinates same-key loaders within provider limits, yet **does not turn DB load + cache eviction into a transaction**. Across multiple pods, the same key can also be loaded independently on each instance.

### 13.1. Ways to reduce harm

| Approach | When suitable | Limitation |
| --- | --- | --- |
| Short TTL/hard stale age | UI tolerates bounded eventual consistency | Does not stop a stale response right after commit |
| Event-driven invalidation with retry | DB has outbox/events, multiple cache regions | Events have lag; window for stale reader still exists |
| Revision/epoch-based keys | Data has explicit source versions, namespace switching | Epoch propagation can lag; old entries occupy cache until expiry |
| Revision fence/conditional replace | Reliable revision source and safe compare ops | Fence must not vanish with data key; complex when distributed |
| Transactional/snapshot source read | Business requires correctness at decision time | Costs source load, yet cache lacks strong guarantees |

### 13.2. Versioned keys change how "deletion" works

Instead of keying solely by `productId`:

~~~text
product-card:v3:tenant42:id982
~~~

use an epoch/version:

~~~text
product-card:v3:epoch:41:tenant42:id982
product-card:v3:epoch:42:tenant42:id982
~~~

When the writer commits rev/epoch 42, readers **learning epoch 42 from a trusted source** stop using epoch 41 keys. However, ensure the epoch watermark itself is not cached stale at clients; if a pod reads epoch 41 from L1, it still serves old data. Old keys are not removed immediately either: TTL and eviction must bound old-namespace memory.

### 13.3. Why comparing against the current cached value is insufficient

If `cache.asMap().compute` only compares against the revision of a value **currently in the map**, an earlier `@CacheEvict` may have already deleted rev 42 from the map. When the rev 41 reader writes back, the map is empty so comparison has nothing to reject it against. Stronger protection requires **separate fence metadata** or a revision check source, plus distribution/failover handling.

### 13.4. Clearing an entire region also races with concurrent loaders

~~~text
t0 Batch reader R loads 1,000 keys from an old DB snapshot.
t1 Admin publishes new catalog epoch and clears catalog cache.
t2 R finishes and calls putAll with keys from the old epoch.
t3 UI may hit stale cache data even though clear succeeded.
~~~

`allEntries=true` removes entries **present per provider semantics at the time of clear**, without "freezing" all loaders and writers until requests finish. To switch atomically to a newly published dataset, use epoch/snapshot keys, gating, or source-consistency policies; never use whole-region clears as an atomic snapshot protocol.

## 14. CREATE, UPDATE, DELETE, and derived cache results

One record may appear across several cache regions:

~~~text
productCards["tenant42:id982:vi"]
productDetails["tenant42:id982"]
tenantCatalogSummary["tenant42"]
searchResults["tenant42:category5:sortPopular"]
negativeProductLookup["tenant42:id982"]
~~~

When the source changes, not every region has a single predictable key. Map out **data dependencies** and select an eviction strategy per region.

| Event | Minimum items to evaluate | Common mistake |
| --- | --- | --- |
| **CREATE 982** | Negative lookup 982, related lists/searches/summaries | Only evicting `productCards` even though `Missing` was cached earlier |
| **UPDATE title** | Cards across all locales, detail, search text, dependent summaries | Deleting only one locale while leaving other cards stale |
| **DELETE 982** | Positive card/detail, lists/searches, and permissions/visibility | Keeping `Found` for deleted item until TTL |
| **Price change** | Price UI, related summaries, derived quote caches | Using price cache as final transaction amount |
| **Permission change** | Caches depending on visibility/permissions | Relying on cache hits and skipping authorization |

### 14.1. Negative caching must be explicitly defined

If `@Cacheable` returns `null` and the Spring cache provider stores null via a sentinel, absent results become cache hits. If configured to ignore nulls, subsequent requests hit the source. Never rely on implicit defaults when NotFound matters; test your provider and version. A clear approach caches `Found(value) | Missing` via a typed result, with a shorter negative TTL than positive TTL when possible and invalidation on CREATE.

**Never** convert DB/Redis timeouts or 403 into a shared `Missing` entry across users. Cache keys must preserve tenant, permission scope, locale, and all value-affecting parameters. Run authorization where **both cache hits and misses pass through**.

### 14.2. Clearing entity-dependent query caches

One product can appear in hundreds of `searchResults` across filter combinations; enumerating every key from a product ID is impractical. Options:

- **Short TTL for query caches** if the UI tolerates bounded staleness.
- **Per-tenant/dataset/search-index epoch** so new queries use a fresh namespace and old keys expire naturally.
- **Explicit dependency/index key tracking** if cardinality is manageable and memory/consistency bounds are enforced.
- **Region clear** during rare batch publishes, planned to avoid overloading the source DB/API.

Never abuse `allEntries=true` every time a product edits a minor attribute. That wipes millions of unrelated cache hits and can overwhelm the source.

### 14.3. Tenant scope when using `allEntries`

If `productCards` holds multiple tenants, `@CacheEvict(cacheNames="productCards", allEntries=true)` affects **the whole region**, not just the calling tenant. To invalidate per tenant, design tenant-scoped regions/keys/epochs upfront; never add `condition="#tenantId"` thinking Spring filters keys automatically.

Creating dynamic cache names **per user/tenant** also carries metadata and management overhead; never let untrusted input spawn unbounded cache names. With Redis, evaluate namespaces, prefixes, key counts, and the provider's actual clear/expiry mechanics.

## 15. Cache stampedes after clearing an entire region

Suppose `catalogSummary` holds 100,000 hot keys. An admin executes:

~~~java
@CacheEvict(cacheNames = "catalogSummary", allEntries = true)
public void publishNewCatalog() { /* ... */ }
~~~

Immediately thousands of read requests arrive and miss together. **Freshness-accurate eviction can still slow down or take down the system** if the source DB/API cannot absorb the burst.

### 15.1. Why clearing readily causes load spikes?

~~~mermaid
flowchart TD
    A["Clear entire cache region"] --> B["Many requests cache miss concurrently"]
    B --> C["Multiple pods call source together"]
    C --> D["Source DB/API exhausts connections/CPU"]
    D --> E["Request timeouts and retries"]
    E --> F["Source load rises further, p99 degrades"]
~~~

`@Cacheable(sync=true)` can coalesce same-key loaders in **one cache instance** if supported by the provider, yet does not turn 30 pods into one leader. Across many distinct keys, many loaders still run. Likewise, clearing a Redis cache can cold-miss the entire cluster at once.

### 15.2. Preventive measures

1. Prefer deleting **exact entries** when dependent keys are known rather than clearing whole cache names out of habit.
2. Switch publishes via new epochs/versions and warm critical keys within source budgets before shifting traffic when business permits.
3. Cap concurrent source loads per pod and cluster-wide where needed; apply bulkheads, circuit breakers, and load shedding.
4. Use per-JVM single-flight for hot keys; for distributed loaders, evaluate coalescing/leases selectively.
5. Enforce request deadlines, retry budgets, and backoff+jitter; prevent layered retries from multiplying load.
6. Monitor DB QPS, queues, GC/memory, API p95/p99, and stale violations after clears.
7. Set TTL/hard age as a safety net when invalidation events drop, without extending TTL merely to mask broken invalidation.

### 15.3. Batch deletion is not an atomic snapshot

Deleting entries piecemeal lets requests observe mixed old and new versions within the same batch; clearing the whole region still allows old loaders to repopulate. When business requires **all cards from the same catalog edition**, enforce version/snapshot contracts at the source and check epochs when assembling responses rather than assuming atomicity from key deletion counts.

## 16. When to use `@CacheEvict`, `@CachePut`, TTL, or versioned keys?

Not every source change requires clearing caches. Different strategies fit different goals:

| Strategy | Action | Best suited for | Main risk |
| --- | --- | --- | --- |
| `@CacheEvict(key=...)` | Drops one snapshot by key | Updating/deleting one entity with known key | Old reader repopulates; cross-pod event drops |
| `@CacheEvict(allEntries=true)` | Clears a cache region | Dataset publish, migration invalidating whole region | Miss storm, overly broad wipe, expensive provider clear |
| `@CachePut` | Writes method result to cache | Method returns committed, complete projection DTO | Old/late puts can regress; wrong key/TTL |
| TTL/expiry | Expires automatically over time | UI accepts bounded eventual staleness | No guarantee updates show immediately after commit |
| Versioned key/epoch | Switches readers to new namespace | Snapshots/catalog editions with clear source versions | Must propagate epoch cleanly; old keys use memory |
| Bypass/authoritative source | Skips cache on sensitive paths | Checkout, revoked permissions, strong read-your-writes | Higher source load/latency |

### 16.1. Evict or Put after UPDATE?

~~~text
After DB UPDATE:
  Evict(K):
    + Avoids building full cache DTO on write path
    - Next request cache-misses and hits source

  Put(K, newValue):
    + Next request can hit immediately
    - Requires properly scoped, committed, complete revision/projection
    - Can still be overwritten by an older loader
~~~

If an update impacts multiple derived views (search index, summaries, locales), a single `@CachePut` on the card will not refresh all dependents. Enumerate dependencies or use epochs/invalidation for affected regions.

### 16.2. Never stack annotations relying on implicit ordering

Combining `@CachePut`, `@CacheEvict`, and `@Cacheable` on one method creates confusing ordering and conditional semantics, especially across differing cache names/keys. Good designs keep a **clear write path**: commit source → emit event/revision → update or evict exact needed caches, tested in real execution order.

### 16.3. A simple decision flow

~~~mermaid
flowchart TD
    A["Source changes"] --> B{"Exact affected keys known?"}
    B -->|Yes| C["Evict exact key(s) after commit"]
    B -->|No| D{"Dataset has epoch/version?"}
    D -->|Yes| E["Switch namespace by version; expire old entries by TTL"]
    D -->|No| F{"Source load acceptable for full-region clear?"}
    F -->|Yes| G["allEntries + load cap + warmup"]
    F -->|No| H["Design dependency index / TTL / alternative source route"]
    C --> I["Measure freshness, miss burst, and failures"]
    E --> I
    G --> I
    H --> I
~~~

**Prerequisite:** These steps do not replace authorization/transaction checks. If data must never be stale at decision time, keep an authoritative source path even with proper keys and invalidation in place.

## 17. Measuring eviction and investigating why data stays stale

A metric showing "evict method called 100 times" does not prove the 100 right keys were invalidated across every cache instance. Measure end-to-end from source commit to GET responses.

| Group | Signal | Question to answer |
| --- | --- | --- |
| Source writes | Commit count, new revisions, commit timestamps, failures | Did the source event actually occur? |
| Annotation/proxy | `@CacheEvict` invoked through Spring proxy? | Any self-invocation or `new`-created beans? |
| Key resolution | Cache name, key generator version, key representation | Do reader and writer produce identical keys? |
| Eviction | Attempts/success/failure per cache manager, scope/region | Did deletion hit the right region and instance? |
| Event transport | Outbox lag, delivery retries, duplicates, consumer watermarks | Did every pod receive invalidation? |
| L1/L2 | Hit/miss, invalidations, L1 age, L2 GET/DEL | Is L1 shadowing a fresher Redis? |
| Freshness | Commit-to-visible, min-revision violations, stale read rate | Are freshness SLOs satisfied? |
| Capacity | Caffeine entry count, expires/evictions, Redis bytes/keys | Did clears shrink memory/working set unexpectedly? |
| Source overload | DB/API QPS, pool saturation, loader duration, rejected tasks | Did clearing trigger a cache stampede? |
| API latency | p50/p95/p99, timeouts/503s, retries | Are users impacted after eviction? |

### 17.1. Hit rate must use the right denominator

~~~text
L1 hit ratio = L1 hits / (L1 hits + L1 misses)
L2 hit ratio = L2 hits / lookups actually reaching Redis L2
Source read ratio = DB reads / API requests
Stale read ratio = stale values / reads with verifiable revision
~~~

Active eviction temporarily lowers hit rate; that can be **the right outcome** because it prevents serving stale copies. Never maximize hit rate by dropping invalidation.

### 17.2. Latency from commit until every reader sees the new version

~~~text
t0 DB COMMIT rev 42
t1 Outbox event read by consumer
t2 Redis cache region/key deleted
t3 Caffeine L1 on pods receives invalidation
t4 Requests on every pod stop returning forbidden rev 41

commit_to_visible = t4 - t0 (within defined observation scope)
~~~

Time `t4` depends on cache loaders, replica lag, retries, network partitions, and stale repopulation. Measuring only `t2 - t0` ignores L1 and active readers.

### 17.3. Caffeine stats and Redis metrics

For Caffeine caches with `recordStats()`, inspect hit/miss/eviction via the native cache or Micrometer/Actuator bindings for your stack. In Spring:

~~~java
org.springframework.cache.Cache springCache =
        cacheManager.getCache("productCards");
if (springCache != null) {
    Object nativeCache = springCache.getNativeCache();
    // For CaffeineCache, native object may be a Caffeine Cache.
    // Avoid blind casts when provider is Redis or another wrapper.
}
~~~

For Redis, node `INFO stats`/`INFO memory` reveals commands/evictions/expired keys, yet cannot tell whether `@CacheEvict` deleted **the right business key**. Measure at the application/tracing layer and source revisions; avoid logging raw keys containing PII.

### 17.4. Metrics should not use unbounded key/tenant labels

Never attach every `productId`, `userId`, token, query string, or raw Redis key as a Prometheus label. That explodes cardinality and risks data leaks. Use bounded labels: `cache_name`, `provider=Caffeine/Redis`, `operation=evict/clear`, `result=success/error`, `scope=single/all`, `error_class`. To investigate a specific key, use sampled tracing with anonymization and access controls.

### 17.5. Quick troubleshooting table

| Symptom | Possible cause | Verification action |
| --- | --- | --- |
| UPDATE succeeds yet cache keeps hitting old value | Key mismatch, bypassed proxy, wrong manager cleared | Compare actual reader/writer keys and trace interceptor |
| Only one pod sees fresh data | Local Caffeine does not broadcast | Check event lag/TTL per pod |
| Redis cleared yet API returns old rev | L1 Caffeine hit before L2 | Inspect revisions in both L1 and L2, not just Redis |
| Deleted entry regresses back to old rev | Reader loaded before commit, put after evict | Barrier tests, revision guards/hard age |
| `allEntries` spikes DB QPS | Miss storm / missing source bulkhead | Measure concurrent loaders, warmup, retry budgets |
| `allEntries` very slow | Redis key scan/`KEYS`, huge cache region | Inspect cache writer batch strategy/prefix/topology |
| Errors right after publish | Cleared before commit or failed write | Inspect transaction advice order and rollbacks |
| Cached NotFound after CREATE | Negative entry not invalidated | Inspect negative caches, TTL/read-your-writes |

## 18. Integration testing @CacheEvict through the Spring proxy

A unit test directly calling `new ProductMutationService(writer).rename(...)` tests method logic yet **proves nothing about `@CacheEvict`**, because it bypasses the Spring caching proxy. Always have at least one test starting a Spring context and invoking beans from `ApplicationContext`.

### 18.1. Minimal test for key eviction and `allEntries`

The example below uses `ConcurrentMapCacheManager` to focus on **Spring annotation semantics**; production tests should use Caffeine/Redis in dedicated integration tests. Place related types in a Java 17 test file (required imports included):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

class CacheEvictProxyTest {

    static class Store {
        final ConcurrentHashMap<String, String> values =
                new ConcurrentHashMap<>();
        final AtomicInteger loads = new AtomicInteger();

        String load(String key) {
            loads.incrementAndGet();
            return values.get(key);
        }

        void update(String key, String value) {
            values.put(key, value);
        }
    }

    public static class Reader {
        private final Store store;
        public Reader(Store store) { this.store = store; }

        @Cacheable(cacheNames = "cards", key = "#p0")
        public String read(String key) {
            return store.load(key);
        }
    }

    public static class Writer {
        private final Store store;
        public Writer(Store store) { this.store = store; }

        @CacheEvict(cacheNames = "cards", key = "#p0")
        public void update(String key, String value) {
            store.update(key, value);
        }

        @CacheEvict(cacheNames = "cards", allEntries = true)
        public void clearCards() {
            // No body needed to clear the cache region.
        }

        @CacheEvict(cacheNames = "cards", key = "#p0")
        public void failAfterMethod(String key) {
            throw new IllegalStateException("Update failed");
        }

        @CacheEvict(
            cacheNames = "cards", key = "#p0",
            beforeInvocation = true
        )
        public void failAfterEarlyEviction(String key) {
            throw new IllegalStateException("Update failed");
        }
    }

    @Configuration
    @EnableCaching
    static class TestConfig {
        @Bean CacheManager cacheManager() {
            return new ConcurrentMapCacheManager("cards");
        }
        @Bean Store store() { return new Store(); }
        @Bean Reader reader(Store store) { return new Reader(store); }
        @Bean Writer writer(Store store) { return new Writer(store); }
    }

    @Test
    void evictsOnlySpecifiedKeyAfterSuccessfulUpdate() {
        try (var context =
                new AnnotationConfigApplicationContext(TestConfig.class)) {
            var store = context.getBean(Store.class);
            var reader = context.getBean(Reader.class);
            var writer = context.getBean(Writer.class);
            store.update("A", "rev7");
            store.update("B", "rev3");

            assertEquals("rev7", reader.read("A"));
            assertEquals("rev3", reader.read("B"));
            assertEquals("rev7", reader.read("A")); // cache hit
            assertEquals(2, store.loads.get());

            writer.update("A", "rev8");  // evict key A
            assertEquals("rev8", reader.read("A"));
            assertEquals("rev3", reader.read("B")); // B still hits
            assertEquals(3, store.loads.get());
        }
    }

    @Test
    void clearAllAndBeforeInvocationBehaveDifferently() {
        try (var context =
                new AnnotationConfigApplicationContext(TestConfig.class)) {
            var store = context.getBean(Store.class);
            var reader = context.getBean(Reader.class);
            var writer = context.getBean(Writer.class);
            store.update("A", "rev7");
            store.update("B", "rev3");
            reader.read("A");
            reader.read("B");

            store.update("A", "rev8");
            store.update("B", "rev4");
            writer.clearCards();  // allEntries=true
            assertEquals("rev8", reader.read("A"));
            assertEquals("rev4", reader.read("B"));

            assertThrows(IllegalStateException.class,
                    () -> writer.failAfterMethod("A"));
            store.update("A", "rev9");
            assertEquals("rev8", reader.read("A")); // Not evicted

            assertThrows(IllegalStateException.class,
                    () -> writer.failAfterEarlyEviction("A"));
            assertEquals("rev9", reader.read("A")); // Miss after early evict
        }
    }
}
~~~

**Test significance:** Accesses `Reader` and `Writer` **through the Spring context**, verifying cache hits followed by single-key eviction, whole-region clearing, and the difference when the target method throws an exception. The test file assumes Spring Cache, Spring Context, and JUnit 5 dependencies are configured; this is an educational example, not executed in a STEP 4 build.

### 18.2. Transaction tests cannot be replaced by mocking methods

Beyond the annotation test above, include integration tests using real database transactions or equivalent test infrastructure:

~~~text
Case 1:
  BEGIN UPDATE, COMMIT succeeds
  AFTER_COMMIT invalidation executes
  GET through proxy receives the new revision

Case 2:
  BEGIN UPDATE, ROLLBACK
  Never publish a cached copy of uncommitted data
  Eviction before or after rollback matches chosen contract

Case 3:
  DB COMMIT rev 8, simulate cache eviction failure
  Verify event/outbox retry, stale budget, and business response

Case 4:
  Reader A SELECTs rev 7, held at barrier
  Writer B COMMITs rev 8, evicts key
  Release Reader A to finish cache put
  Verify version guard/TTL and allowed staleness behavior
~~~

Test **concurrent schedules with barriers**, not `Thread.sleep(100)` hoping a race triggers. Also test after-commit callbacks across process crash/retry: an in-process listener alone does not prove crash durability.

### 18.3. Testing real Caffeine and Redis providers

| Test | Local Caffeine | `RedisCacheManager` |
| --- | --- | --- |
| Evict one key with tenant/locale | Two keys with distinct scopes: only target key misses | Physical prefix/serializer match between reader and writer |
| `allEntries=true` | Only that cache name in current JVM emptied | Correct region/prefix cleared; other namespaces untouched |
| Same cache name across two pods | Eviction on A does not affect B automatically | Shared Redis region visible to both pods per caching topology |
| L1 + L2 cache | Stale L1 can shadow fresh L2 | Redis clear does not automatically evict L1 |
| Redis Cluster / large datasets | Not directly applicable | Clear/`SCAN`/`KEYS` measured and supported across required nodes |
| Failed invalidation | Local exception or missing region | Timeout, redirect, retry, and unknown outcome |
| Cold start after clear | Many misses; coalesced per JVM key | Source QPS and multi-pod fan-out protected |

With Redis Cluster, test `allEntries=true` in a multi-primary environment with sample keys across slots; never prove correctness only against a tiny standalone Redis. Tests must verify **keys outside the cache name** are never accidentally deleted.

## 19. Practical scenarios and analysis

### A. UPDATE returns OK yet product still shows old title

Reader uses:

~~~java
@Cacheable(cacheNames = "productCards", key = "#p0")
public ProductCard read(ProductKey key) { /* ... */ }
~~~

Writer uses:

~~~java
@CacheEvict(cacheNames = "productCards")
public void rename(ProductKey key, String newTitle) { /* ... */ }
~~~

**Analysis:** Reader takes one `ProductKey`, while writer takes two arguments so its default key becomes `SimpleKey(ProductKey, newTitle)`. The annotation executes yet fails to delete the reader's entry. Specify the same SpEL/`KeyGenerator` and write tests across differing method signatures.

### B. `@CacheEvict` does not run when calling `this.invalidate()`

A bean's `rename` method calls `invalidate` annotated with `@CacheEvict` on the same bean. In direct tests, the method runs; at runtime the cache never changes.

**Analysis:** Standard AOP proxy mode does not intercept self-invocation. Extract the invalidator into an injected bean called through its proxy, or call `CacheManager.getCache(name).evict(key)` explicitly when suitable. Test through `ApplicationContext`, not plain Java unit tests.

### C. Cache clear happens before DB commit

A method carries both `@Transactional` and `@CacheEvict`; due to interceptor ordering, the cache clears before transaction commit. A reader misses and loads the old snapshot; the writer commits afterward.

**Analysis:** Never guess advice ordering. Separate the transactional write bean from the post-completion evict facade, or use an `AFTER_COMMIT` listener/tested transaction-aware cache setup. For post-commit event loss, design outbox/reconciliation as needed.

### D. Admin updates one label and empties the entire catalog cache

A developer puts `@CacheEvict(cacheNames="productCards", allEntries=true)` on every product title change. From a 99% hit rate, API hits plunge; DB QPS spikes and p99 breaches SLO.

**Analysis:** Region-wide eviction is too broad. Evict the exact `ProductKey` and genuinely affected derived regions; cap source load. Use full-region clears only when replacing the entire catalog with capacity planning/warmup and a stale budget.

### E. `allEntries` fails to restrict deletion to a specific tenant

Method `rebuildTenant(42)` has `@CacheEvict(cacheNames="productCards", allEntries=true, condition="#p0 == 42")`. The developer thinks only tenant 42's products are cleared, yet every entry in the region vanishes.

**Analysis:** `condition` only decides **whether eviction runs**, never turning `allEntries` into a prefix filter. Use bounded tenant-scoped regions, per-tenant key versions/epochs, or explicit keys/secondary indexes. Always test with two tenants sharing the cache name.

### F. Redis cache evicted yet Pod B returns stale data

The app runs Caffeine L1 per pod and shared Redis L2. The writer evicts only `redisCacheManager`. Pod B keeps hitting Caffeine rev 7 while DB/Redis have rev 8.

**Analysis:** Redis eviction does not automatically purge local caches on Pod B. Design multi-pod invalidation events, revisions/hard TTLs, or L1 bypass on read-your-writes paths; measure commit-to-visible per pod.

### G. Clearing a Redis cache region is slow and spikes CPU

A cache name holds millions of keys. `allEntries=true` triggers key scanning/pattern deletion, heating the Redis primary and raising API p99.

**Analysis:** Check Spring Data Redis cache writer, prefixes, `KEYS`/`SCAN` strategy, batch sizes, and Redis Cluster topology. Never assume a Redis cluster keyspace scan is time-bounded or atomic. Consider epoch namespaces with TTL cleanup for old keys, or rate-limited scheduled clears.

### H. CREATE succeeds yet API keeps returning NotFound

Before product 982 existed, a lookup cached `Missing` in the negative cache. After CREATE, the writer evicts `productCards` but forgets `negativeProductLookup`. The API still returns 404.

**Analysis:** CREATE events must invalidate matching negative caches and dependent lists/searches, paired with a read-your-writes policy. Short negative TTLs shrink staleness but do not ensure immediate post-commit visibility.

### I. `beforeInvocation=true` clears cache before a failing operation

An app sets `beforeInvocation=true` on an update method. The DB update throws an exception, yet the cache entry was already deleted. Subsequent requests miss and hit the DB.

**Analysis:** That is the documented semantics of early eviction, not a Spring bug. Usually DB updates want eviction only after success/commit; use the default post-invocation mode with proper transaction boundaries and test rollbacks/failures. Use `beforeInvocation` only when misses are intentionally acceptable even on failure.

### J. Invalidation event missed while a pod was offline

After DB commit, a Pub/Sub message asks pods to clear local caches. Online Pod A receives it; Pod B drops off the network briefly, reconnects, and keeps serving the stale entry.

**Analysis:** Reconnecting a subscriber does not replay missed messages. You need fallback TTLs, revisions/epochs, or durable event logs/outbox with reconciliation. If the data represents revoked permissions, never trust stale entries to authorize actions.

### K. Reader writes old rev after writer evicted the exact key

Reader R misses cache, reads DB rev 41, and stalls. Writer commits rev 42 and runs `@CacheEvict`. R finishes `@Cacheable` and caches rev 41 again.

**Analysis:** Evicting the right key after commit does not eliminate races. Use barrier tests; depending on the contract, choose TTL/hard age, revision fences, versioned keys, or strong source reads. `@Cacheable(sync=true)` does not bind DB transactions to the cache.

### L. One UPDATE affects many derived caches

Changing a product's price impacts `productCards`, `productPriceSummary`, search pages, and recommendation lists. The writer only uses `@CacheEvict` for the ID card, leaving stale prices across the UI.

**Analysis:** Map the dependency graph from source → derived cached values, use `@Caching(evict={...})` for known keys, and use dataset epochs or bounded TTLs for multi-filter query caches. Never wipe all of Redis for lack of dependency tracking.

### M. Cache eviction fails after DB commit and client retries write

The service commits to the DB, then a Redis eviction timeout causes a 500 response. The client retries the entire update method, producing duplicate business events or unintended increments.

**Analysis:** Decouple source commit outcomes from cache invalidation; make business writes idempotent when callers may retry, emit post-commit outbox events, and monitor backlog and stale SLOs. Never treat a Redis cache failure as a DB rollback.

### N. Dynamic keys and prefixes mismatch after schema upgrade

New readers key entries as `card:v4:tenant...`, while writers still evict `card:v3:tenant...`. Redis holds both old and new keys, and some pods during rolling deploy still read v3.

**Analysis:** Key schemas/versions need multi-version migration plans, aligned readers/evictors, or epochs with TTL cleanup for old namespaces. Measure per app version/pod instead of assuming all instances upgrade simultaneously.

## 20. Safe @CacheEvict rollout checklist

### 20.1. Syntax, keys, and scope

- [ ] Identify the source of truth and **which entries/cache names** store copies of changing data.
- [ ] Use `@CacheEvict(key=...)` to delete **one key**, and `allEntries=true` only to clear **an entire cache region**.
- [ ] Never treat `allEntries=true` as a prefix/tenant filter or a clear-all across every cache manager.
- [ ] Reader `@Cacheable` and writer `@CacheEvict` use the exact same **cache name, cache manager, key type, and key encoding**.
- [ ] When method signatures differ, never rely blindly on default `SimpleKeyGenerator`; use matching SpEL `#p0` or a shared `KeyGenerator`.
- [ ] Keys include tenant, locale, currency, projection, and permission/visibility when they alter values.
- [ ] Verify Redis prefixes/schema versions and region naming; avoid deleting unrelated namespaces.
- [ ] When changes affect multiple derived caches, list dependencies and scope `@Caching`/epochs/TTLs accurately.
- [ ] Never let unvalidated input create unbounded cache names or query keys.

### 20.2. Timing, transactions, and failures

- [ ] Identify precisely when DB **COMMIT** happens; never assume "method return = commit" if transaction boundaries sit outside.
- [ ] Understand `beforeInvocation=false` (default, evict after method succeeds) vs. `beforeInvocation=true` (evict before method, even if it later fails).
- [ ] Evaluate `condition` and test both true/false; never use `condition` expecting per-entry filtering under `allEntries`.
- [ ] Use bean boundaries/`AFTER_COMMIT`/transaction-aware caches as needed, while verifying actual ordering.
- [ ] When invalidations must survive crashes, use outbox/retry/reconciliation and measure event lag.
- [ ] Separate DB commit success from cache eviction failure; APIs must never claim rollback after DB commit.
- [ ] Business writes that callers may retry have idempotency/transaction guards as needed.
- [ ] Never cache null/NotFound from timeouts, 500s, or 403s; negative caches have bounded TTL/scope and CREATE invalidation.
- [ ] Account for slow readers putting stale snapshots **after** `@CacheEvict` and choose revision fences/epochs/hard stale age/source reads.

### 20.3. Spring proxy and cache providers

- [ ] `@EnableCaching`/auto-configuration properly enabled; cache interceptor wraps Spring-managed beans.
- [ ] `@CacheEvict` invoked **through proxy**, never via self-invocation inside the same bean.
- [ ] Method visibility, proxy mode, and test context match production invocation paths.
- [ ] With multiple `CacheManager` beans, annotations specify the right `cacheManager` or `cacheResolver`.
- [ ] For Caffeine, understand deletion affects only **the current JVM**, never notifying other pods automatically.
- [ ] For Redis, test key prefixes/serialization, Redis Cluster routing, and large-region clearing strategies.
- [ ] For L1 Caffeine + L2 Redis, enforce invalidation/hard age across **both tiers**, never treating Redis `DEL` as clean L1s.
- [ ] If Pub/Sub events can drop offline, provide convergence/replay/TTL mechanisms fitting freshness SLOs.

### 20.4. Capacity, operations, and testing

- [ ] Before enabling `allEntries=true`, evaluate key counts, clear duration, and post-miss source QPS.
- [ ] Enforce bounded loader concurrency, source timeouts, retry budgets, and load shedding during mass evictions.
- [ ] Data needing commit-time consistency (critical permissions, payments, inventory) is verified at the authoritative source.
- [ ] Instrument eviction attempts/errors, cache hits/misses, clear latency, DB QPS, p95/p99, and commit-to-visible.
- [ ] Never use raw cache keys/user IDs/tokens as unbounded-cardinality metric labels.
- [ ] Integration tests verify single-key eviction, `allEntries`, `condition`, `beforeInvocation`, exceptions, and Spring proxies.
- [ ] Tests cover real transactions: commit/rollback and post-commit cache eviction failures.
- [ ] Concurrency tests use barriers: old-rev loader completing after writer eviction.
- [ ] Multi-instance tests cover per-pod Caffeine, event lag, and shared Redis regions.
- [ ] Test Redis region clears at representative topology/volume, ensuring unrelated caches are untouched.
- [ ] Maintain canaries, rollback/cache-bypass switches, and runbooks for miss storms or SLO-breaching staleness.

### 20.5. Four final questions before approving a design

1. **What gets deleted?** One identified key, multiple dependent keys, or the whole region? Are cache name, prefix, and tenant right?
2. **When does deletion happen?** Relative to DB commit, exceptions/rollbacks, and event delivery?
3. **Who received the deletion?** Local pod Caffeine, shared Redis region, or all local caches? Do any clients still hold stale snapshots?
4. **What if deletion fails or causes a load spike?** Are TTLs/fences/reconciliation, source budgets, retries, and degraded API behavior defined?

**Takeaway:** `@CacheEvict` is a tool to **remove cached copies**, not an automatic protocol guaranteeing consistency across databases, Redis, and every JVM. Use `key` to remove exact entries; use `allEntries=true` only when an entire region must be cleared and miss storms are accounted for. Both must pass through the Spring proxy, share exact keys with `@Cacheable`, and sit inside a **resilient post-commit workflow**. Consider a design successful only when it reduces latency and source load **while preserving correctness, freshness, and capacity** under the business contract.
