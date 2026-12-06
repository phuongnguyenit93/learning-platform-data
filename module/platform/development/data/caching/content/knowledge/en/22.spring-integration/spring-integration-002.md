# Integrating CaffeineCacheManager for Local Caching

## Learning Objectives

In the **Spring Integration** chapter of the **DATA_CACHING** module, this lesson guides you through introducing **Caffeine** into a Spring application via `CaffeineCacheManager` to build a **local in-memory cache per JVM**. The goal is to reduce latency for repeated reads and cut calls to databases, Redis, or origin APIs while keeping **cache keys, capacity, expiration, invalidation, and correctness** under control.

After this lesson, you will be able to:

- Explain the boundaries between the **Spring Cache abstraction**, `CacheManager`, `CaffeineCache`, and **native Caffeine cache**.
- Add dependencies, enable `@EnableCaching`, and choose between **Spring Boot auto-configuration** or **manual `CaffeineCacheManager` creation**.
- Configure cache names, `maximumSize`, `maximumWeight`, `expireAfterWrite`, `expireAfterAccess`, and `recordStats`; understand when per-cache policies are required.
- Write services using `@Cacheable`, `@CachePut`, and `@CacheEvict` with consistent keys, null handling, and loading semantics.
- Spot **self-invocation**, non-proxied beans, wrong `CacheManager` selection, missing cache names, or overridden configurations.
- Understand the limits of `@Cacheable(sync = true)` for single-JVM loader coalescing and cache stampede scenarios.
- Coordinate Caffeine L1 with Redis L2 or a database **without confusing local caches with shared caches**; recognize stale-data risks after updates or invalidations.
- Write integration tests with Spring Test/JUnit/Mockito to verify cache hit/miss, TTL, eviction, key isolation, rollback, and multi-instance behavior.
- Wire up stats/Micrometer and observe heap, GC, p95/p99, and origin QPS to determine cache sizing, TTL, and operational value.

## 1. Where Does CaffeineCacheManager Fit in Spring Architecture?

Spring Cache provides abstractions such as `Cache` and `CacheManager` so application code can use annotations without tightly coupling to a specific provider API.

```mermaid
flowchart TD
    A[REST controller / use case] --> B[Spring AOP Cache Interceptor]
    B --> C{CacheManager}
    C --> D[CaffeineCache wrapper]
    D --> E[(Native Caffeine cache in JVM)]
    B -->|Miss / update needing source| F[Service method]
    F --> G[Repository / Redis / Origin API]
```

Component responsibilities:

| Component | Responsible For | Does Not Automatically Guarantee |
| --- | --- | --- |
| `@Cacheable`, `@CachePut`, `@CacheEvict` | Declaring method caching behavior | Data consistency across multiple JVMs |
| Spring cache interceptor | Intercepting calls via the appropriate AOP mechanism | Intercepting internal `this.method()` calls |
| `CacheManager` | Looking up caches by **name** | Chaining L1→L2 across multiple providers |
| `CaffeineCacheManager` | Managing Spring `CaffeineCache` instances in-process | Redis, replication, or cluster-wide invalidation |
| `CaffeineCache` | Adapting Spring `Cache` to Caffeine | Atomic DB + cache transactions |
| Native Caffeine cache | Storing entries, managing hits/misses, expiration, eviction | Knowing when the source data changed |

Because **Caffeine stores values in the Java process RAM**, `CaffeineCacheManager` on Pod A and Pod B are **two completely separate memories**, even when using the same cache name.

### 1.1. Simple Read Path

```text
GET /products/SKU-123
   |
   v
Spring @Cacheable
   |
   +-- Caffeine HIT  -> returns cached snapshot; method may not execute
   |
   +-- Caffeine MISS -> calls repository/source
                        -> stores result per cache policy
                        -> returns response
```

Caching reduces repeated-read costs when keys have high reuse. It also retains objects on the heap, which can increase GC pressure and continue serving old values after origin data changes.

**Choosing to use Caffeine L1 must fit within the system's memory and freshness budgets**, not solely on a desire for high hit rates.

## 2. Spring Cache Abstraction vs. Direct Caffeine API

There are two common integration styles.

### 2.1. Going Through Spring Cache

```java
@Cacheable(cacheNames = "productDetail", key = "#p0")
public ProductView findProduct(String id) {
    return repository.findProduct(id);
}
```

With `CaffeineCacheManager` configured, the Spring cache interceptor uses Caffeine through the adapter. Pros:

- Minimal manual cache-aside boilerplate.
- Readable annotations for simple read methods.
- Easy to swap providers across profiles/architectures if contracts remain compatible.
- Shared cache names, key generators, cache resolvers, and metrics.

In return, operations needing **sourceVersion compare-and-swap**, per-result TTLs, or multi-tier consistency can exceed basic annotation capabilities.

### 2.2. Using Caffeine Directly

```java
import com.github.benmanes.caffeine.cache.Cache;

public ProductView read(String key) {
    return nativeCache.get(key, repository::findProduct);
}
```

This example assumes `nativeCache` is injected and `repository.findProduct(String)` matches the expected signature. Here the code calls native `Cache.get` directly without passing through Spring `@Cacheable` on that method.

Pros:

- Explicit control over the load path and per-key logic.
- Easy to combine version checks, negative cache wrappers, admission, and targeted invalidation.
- Well-suited for specialized cache adapters.

In return, you must maintain consistent keys, TTLs, metrics, and error semantics yourself. The two approaches are not mutually exclusive within one application, but **a single key must not have two write paths with conflicting contracts**.

### 2.3. When to Use CaffeineCacheManager?

It is a good choice when most requirements involve:

- One or a few cache names holding frequently read DTOs.
- Data that can be reloaded from the origin.
- Acceptable per-JVM local caching with suitable TTL/invalidation.
- Preference for `@Cacheable`/`@CacheEvict`.
- Ability to measure and bound heap, capacity, and staleness.

If requirements include atomic multi-key updates, reliable distributed invalidation, or multi-pod leases/fencing, **add dedicated protocols/adapters** rather than expecting `CacheManager` to handle them automatically.

## 3. Preparing Dependencies for Spring Boot

For a Gradle application using Spring Boot dependency management for compatible library versions:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.benmanes.caffeine:caffeine")

    // Optional for monitoring:
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-cache</artifactId>
    </dependency>
    <dependency>
        <groupId>com.github.benmanes.caffeine</groupId>
        <artifactId>caffeine</artifactId>
    </dependency>
</dependencies>
```

These examples assume **Spring Boot provides a suitable dependency management/BOM**; in a plain Spring application, declare explicit versions and appropriate Spring Cache/Jackson/Micrometer dependencies.

### 3.1. Enabling Annotation Caching

In application configuration:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CachingConfiguration {
}
```

`@EnableCaching` activates annotation-driven caching for Spring-managed beans. Merely adding the Caffeine dependency **does not mean annotated methods automatically cache** if caching infrastructure is not enabled in configuration.

### 3.2. Questions to Confirm Before Running

1. Does the app have `@EnableCaching` or an equivalent active mechanism?
2. Are there multiple `CacheManager` beans causing the wrong manager to be chosen?
3. Is the Caffeine dependency present on the runtime classpath?
4. Which cache provider is Spring Boot actually selecting?
5. Do runtime cache names match the annotations?
6. Is the application deployed across multiple pods/JVMs?
7. What TTL and data sensitivity rules govern cached values?

## 4. Option A: Letting Spring Boot Auto-Configure CaffeineCacheManager

When auto-configuration fits, the concise approach is to specify the provider and shared policy in `application.yml`:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productDetail
      - categoryList
    caffeine:
      spec: maximumSize=20000,expireAfterWrite=5m,recordStats
```

Meaning:

- `spring.cache.type: caffeine` requests the Caffeine provider when Boot auto-config can create the `CacheManager`.
- `spring.cache.cache-names` declares the required cache names.
- `maximumSize=20000` caps entry count per Caffeine's policy.
- `expireAfterWrite=5m`: lifetime from write, not extended merely by reads.
- `recordStats`: instructs Caffeine to collect statistics needed for observability.

**This sets a shared profile across cache names** in the example. Both `productDetail` and `categoryList` share the same size and expiration policy unless customized further.

### 4.1. Verifying Which Manager Was Selected

Spring Boot supports several `CacheManager` implementations matching libraries on the classpath. If the app defines a custom `@Bean CacheManager`, auto-configuration can **defer to the user-defined bean**, and the properties above may no longer take effect as expected.

Therefore:

- Inspect the Spring application context or startup logs.
- Check the runtime type of the `CacheManager` bean.
- Check `cacheManager.getCacheNames()` and actual cache instances.
- Write integration tests verifying hit/miss/TTL rather than trusting YAML alone.

### 4.2. When Is Property-Based Configuration Enough?

It is reasonable when:

- There are few cache names and they share the same TTL/size.
- No `weigher`, variable expiration, or custom removal listeners are required.
- You want to vary TTL/size per environment via externalized config.
- The app uses a single `CacheManager` and simple read paths.

If product details need 5 minutes while query lists should live only 20 seconds, **one shared spec** either leaves lists stale too long or hurts product hit rates. Configure caches individually instead.

## 5. Option B: Creating CaffeineCacheManager Manually with a Shared Policy

You can define a Spring bean:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;

import java.time.Duration;

@Configuration
@EnableCaching
public class LocalCacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "productDetail",
                "categoryList");

        manager.setAllowNullValues(false);

        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats());

        return manager;
    }
}
```

`CaffeineCacheManager` is a Spring class, while `Caffeine.newBuilder()` is Caffeine's native API. Spring uses this builder when creating caches managed by the manager.

### 5.1. Why Both `maximumSize` and `expireAfterWrite`?

They enforce two independent policies:

- **Capacity**: when entry counts grow too large, Caffeine evicts values even before TTL expires.
- **Expiration**: once an entry ages past TTL, it is no longer valid as a hit even if space remains.

With TTL alone, a million keys written in seconds can consume huge memory before expiring. With `maximumSize` alone, a hot entry can live indefinitely after the source has changed.

### 5.2. What Does `setAllowNullValues(false)` Do?

Native Caffeine caches do not store `null` values. The Spring Cache adapter can support `null` via a **special marker** if configured to allow it.

`manager.setAllowNullValues(false)` expresses that this lesson's cache **does not store nulls**. When a method can return `null`:

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#p0",
    unless = "#result == null"
)
public ProductView findById(String productId) {
    return repository.find(productId);
}
```

`unless` **skips caching null results**. If you want negative caching for non-existent entities, use a non-null `FOUND/NOT_FOUND` status wrapper with a dedicated TTL; never treat a DB timeout as `NOT_FOUND`.

### 5.3. What to Check with Manual Beans

Once a `@Bean CacheManager` is declared, do not assume `spring.cache.caffeine.spec` properties still apply to the bean you created. You own the configuration and must bind environment parameters explicitly if desired.

With multiple cache managers:

- Use `@Primary` or an explicit selection mechanism where appropriate.
- Specify `cacheManager` on annotations as needed.
- Prevent injection from accidentally picking the wrong manager, especially when the same cache name exists in both Redis and Caffeine.

## 6. Cache Names and Static vs. Dynamic Cache Mode

`CaffeineCacheManager` manages caches by requested name. Distinguish two modes:

- **Dynamic creation**: when no fixed set of names is configured, the manager can create a cache for an unseen name when the app calls `getCache(name)`.
- **Static names**: when configuring a fixed list via `new CaffeineCacheManager("productDetail", "categoryList")` or `setCacheNames(...)`, you constrain the managed set of caches through standard behavior.

### 6.1. Risk of Dynamic Cache Names

Suppose buggy code does:

```java
String name = "product-" + userProvidedId;
cacheManager.getCache(name);
```

If names vary across millions of user IDs, the manager can create numerous distinct **cache instances**, each with its own entry limit. This is a **cache-name-level cardinality problem** that `maximumSize=10000` per cache will not solve.

Instead:

- Use **static** cache names like `productDetail`.
- Put product/tenant identity into the **canonicalized key**, rather than creating a new cache name per item.
- Prefer static names for known domain caches.
- Add startup checks or tests to catch misspelled names.

### 6.2. A Cache Name Is Not a Key

```text
Cache name:  productDetail
Cache key:   tenant-42:SKU-123
Cache value: ProductView v42
```

Spring first resolves the `Cache` by cache name, then looks up the key inside that cache. Identical cache names on two pods **do not point to a shared memory map** when the provider is Caffeine.

### 6.3. Clearing an Entire Cache Has a Cost

`cache.clear()` or `@CacheEvict(allEntries=true)` wipes every entry in **a local cache**. On a hot path, this can trigger an origin burst. Avoid clearing a huge cache just to update one SKU unless dependencies truly require it.

## 7. Per-Cache Configuration: registerCustomCache

An application may hold different data profiles:

- `productDetail`: small, hot DTO, cacheable for a few minutes.
- `categoryList`: volatile list, short TTL.
- `negativeProduct`: `NOT_FOUND` marker, very short TTL.

Applying one shared policy lets an oversized or overly stale cache degrade the rest. `CaffeineCacheManager` supports registering individually configured native caches.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import java.time.Duration;

@Bean
CacheManager cacheManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setAllowNullValues(false);

    manager.registerCustomCache(
            "productDetail",
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofMinutes(5))
                    .recordStats()
                    .build());

    manager.registerCustomCache(
            "categoryList",
            Caffeine.newBuilder()
                    .maximumSize(1_000)
                    .expireAfterWrite(Duration.ofSeconds(30))
                    .recordStats()
                    .build());

    manager.registerCustomCache(
            "negativeProduct",
            Caffeine.newBuilder()
                    .maximumSize(5_000)
                    .expireAfterWrite(Duration.ofSeconds(15))
                    .recordStats()
                    .build());

    return manager;
}
```

**Note:** this example uses Spring Framework APIs that provide `registerCustomCache`. If a project uses an older version or different API, verify the exact dependency's method signatures rather than copying blindly.

### 7.1. Why Separate Cache Names?

| Cache | Characteristics | Illustrative Policy |
| --- | --- | --- |
| `productDetail` | Small values, high read reuse | 20,000 entries, 5-minute write TTL |
| `categoryList` | Aggregates/lists changing often | 1,000 entries, 30-second write TTL |
| `negativeProduct` | Small markers, keys may soon appear | 5,000 entries, 15-second write TTL |

These numbers merely illustrate configuration, **not default recommendations**. Measure workload, value size, update sources, and tolerable staleness to choose TTL and capacity.

### 7.2. Avoid Mixing Default and Custom Policies Accidentally

Calling both a shared `setCaffeine(...)` and `registerCustomCache(...)` makes some caches use the default builder and others use custom instances. This feature is useful but confusing if developers do not know which cache uses which policy.

Maintain a configuration table or test listing them:

```text
cache_name      provider   maximum_size   TTL
productDetail   Caffeine   20000          5m
categoryList    Caffeine    1000          30s
negativeProduct Caffeine    5000          15s
```

Never assume from the name alone that all caches have `recordStats()` enabled or identical invalidation capabilities.

## 8. maximumWeight, Weigher, and Variable Expiration

`maximumSize` bounds by **entry count**, not heap bytes. If a cache holds query results ranging from 1 KiB to 1 MiB, a 10,000-entry limit can retain vastly different memory footprints.

Caffeine lets you build a native cache with `maximumWeight` and a `weigher`, then register it with the manager.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, SearchResult> nativeSearchCache =
        Caffeine.newBuilder()
                .maximumWeight(64L * 1024 * 1024)
                .weigher((String key, SearchResult value) ->
                        value.estimatedBytes())
                .recordStats()
                .build();

manager.registerCustomCache("searchResult", nativeSearchCache);
```

Above, `SearchResult` and `estimatedBytes()` are hypothetical application types. The `weigher` returns an **application-defined weight**, not an automatic measurement of the heap object graph.

### 8.1. Two Caveats About Weight

1. `maximumSize` and `maximumWeight` are mutually exclusive capacity-bounding modes, not two caps to arbitrarily combine on the same Caffeine builder.
2. Values should be **immutable**; if someone mutates a collection inside a value after `cache.put` making it 10x larger, the recorded weight **does not automatically update**.

To cap individual entry sizes, add an admission check: reject oversized values from caching, or reduce page/query result sizes.

### 8.2. Per-Entry TTL

Native Caffeine caches support `expireAfter(Expiry)` when values require distinct lifetimes:

```java
Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(new Expiry<String, LookupResult>() {
            @Override
            public long expireAfterCreate(
                    String key, LookupResult value, long nowNanos) {
                return value.isNotFound()
                        ? TimeUnit.SECONDS.toNanos(15)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterUpdate(
                    String key, LookupResult value,
                    long nowNanos, long currentDuration) {
                return value.isNotFound()
                        ? TimeUnit.SECONDS.toNanos(15)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterRead(
                    String key, LookupResult value,
                    long nowNanos, long currentDuration) {
                return currentDuration;
            }
        })
        .build();
```

The example requires Caffeine/`Expiry`/`TimeUnit` imports, and `LookupResult` is an application DTO with `isNotFound()`. Callbacks return nanoseconds; `currentDuration` is the remaining duration. Never perform DB/network calls inside `Expiry`.

**Integration point:** when Spring annotations cannot express per-result TTLs, create a native Caffeine cache with `Expiry` and register it into `CaffeineCacheManager`. Do not expect `@Cacheable` to expose a `ttl` attribute directly.

## 9. Sample Service: Caching ProductView Reads

Suppose the origin provides an interface:

```java
public interface ProductRepository {
    ProductView findByTenantAndSku(String tenantId, String sku);
}
```

Immutable snapshot DTO:

```java
public record ProductView(
        String tenantId,
        String sku,
        long sourceVersion,
        long priceMinor,
        String currency
) {}
```

Service:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductReader {
    private final ProductRepository repository;

    public ProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetail",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductView getProduct(String tenantId, String sku) {
        return repository.findByTenantAndSku(tenantId, sku);
    }

    @CacheEvict(
        cacheNames = "productDetail",
        key = "#p0 + ':' + #p1"
    )
    public void invalidateProduct(String tenantId, String sku) {
        // No return value needed; Spring evicts the entry by key.
    }
}
```

When calling `getProduct("tenant-42", "SKU-123")` **through the Spring proxy**:

- First call: cache miss → repository runs → value is put.
- Subsequent call while valid: cache hit → method body may not run.
- After `invalidateProduct(...)` via proxy: the next read hits the repository again.

### 9.1. String-Concatenated Keys Only Fit Normalized IDs

`#p0 + ':' + #p1` is readable but **can collide** if `tenantId` or `SKU` contains unchecked `:` characters:

```text
tenantId="a:b", sku="c" -> a:b:c
tenantId="a", sku="b:c" -> a:b:c
```

In real systems, validate per an identity contract or use a `KeyGenerator`/immutable key object with proper equality. Keys must also include locale, currency, and permission scope whenever those factors alter responses.

### 9.2. Nulls and Negative Caching

`unless="#result == null"` avoids caching null values, but non-existent keys can keep hitting the DB repeatedly. To handle cache penetration, consider a wrapper:

```java
public record LookupResult(
        boolean found,
        ProductView product
) {
    public static LookupResult notFound() {
        return new LookupResult(false, null);
    }
}
```

Apply a short TTL for `NOT_FOUND`, invalidate on `CREATE`, and distinguish **confirmed non-existence from the source** vs. timeouts/errors. Never overload a single `null` to represent every outcome.

## 10. Shared KeyGenerator to Avoid Key Drift Across Methods

A common bug: the read method has two parameters, the update method has three, and both omit `key`.

```java
@Cacheable(cacheNames = "productDetail")
public ProductView getProduct(String tenantId, String sku) { ... }

@CachePut(cacheNames = "productDetail")
public ProductView updatePrice(
        String tenantId, String sku, long newPriceMinor) { ... }
```

Spring's default `SimpleKeyGenerator` can produce:

```text
getProduct  -> SimpleKey(tenantId, sku)
updatePrice -> SimpleKey(tenantId, sku, newPriceMinor)
```

**Two different keys** cause updates to put into an entry never read by the query path. Define **one logical key** for the same snapshot.

### 10.1. Explicitly Declared KeyGenerator

```java
import java.lang.reflect.Method;
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;

@Bean("productKeyGenerator")
KeyGenerator productKeyGenerator() {
    return (Object target, Method method, Object... params) -> {
        if (params.length < 2) {
            throw new IllegalArgumentException(
                    "expected tenantId and sku");
        }
        String tenant = (String) params[0];
        String sku = (String) params[1];
        return new ProductKey(tenant, sku);
    };
}

public record ProductKey(String tenantId, String sku) {}
```

`ProductKey` serves as a Java object key in **local Caffeine**; records provide component-based `equals/hashCode`. To share keys with Redis or other Java services, define a **canonical byte/string encoding**; do not rely on `ProductKey.toString()` as a portable Redis key.

Annotation usage:

```java
@Cacheable(
    cacheNames = "productDetail",
    keyGenerator = "productKeyGenerator"
)
public ProductView getProduct(String tenantId, String sku) { ... }

@CachePut(
    cacheNames = "productDetail",
    keyGenerator = "productKeyGenerator"
)
public ProductView updatePrice(
        String tenantId, String sku, long newPriceMinor) { ... }
```

If handling methods with different parameter orders, **do not reuse that generator without updating its contract**; it assumes the first two parameters are tenant and SKU.

### 10.2. key vs. keyGenerator

On an annotation, choose **one of** `key` or `keyGenerator` per operation; do not specify both and expect Spring to choose for you.

With tenant-scoped caches, a well-formed key object/value is still not enough. The service must still **check access permissions** before returning data to the caller per architecture, especially since cache interception skips the method body on hits.

### 10.3. Do Not Let Caching Bypass Authorization

If `@Cacheable` sits on a method that both **checks permissions** and reads data, a cache hit can skip the entire method, including the permission check inside its body.

A safer design:

- Enforce authentication/authorization in a layer that executes on **every request**.
- Cache the shareable snapshot under the proper scope.
- Include permission/visibility identity in the key whenever results genuinely depend on that scope.
- Never rely solely on the body of a `@Cacheable` method to decide who may view data.

## 11. AOP Proxy and Self-Invocation: Why Caching Appears Present Yet Does Nothing

Annotation caching usually flows through a Spring proxy. Example:

```java
@Service
public class ProductFacade {
    @Cacheable(cacheNames = "productDetail", key = "#p0")
    public ProductView find(String sku) {
        return repository.findBySku(sku);
    }

    public ProductView findFromInside(String sku) {
        return this.find(sku);
    }
}
```

In common proxy mode, `this.find(sku)` **does not go through the proxy**, so the interceptor may never use the cache. Result: the repository is called repeatedly even though `@Cacheable` is visible in code.

### 11.1. Other Pitfalls

- Instantiating via `new ProductReader(...)` instead of obtaining the bean from the Spring context.
- `private` or non-overridable/`final` methods in incompatible proxy modes.
- Proxy type/interception configuration differing from developer assumptions.
- Calling methods in a constructor or init phase before proxying applies.
- Missing `@EnableCaching`.
- Placing annotations where Spring does not recognize them under the current configuration.
- Multiple `CacheManager` beans where the service targets a different manager.

### 11.2. How to Handle This

- Move the annotated method into **another Spring bean** and inject/call that bean.
- Or use an explicit cache adapter in the application service.
- Test through `ApplicationContext` and verify repository invocation counts.
- When needed, inspect startup logs, proxy classes, and cache operation metadata.

**Never try to fix self-invocation by increasing `maximumSize` or TTL**: it is an interception issue, not a cache hit policy issue.

## 12. @Cacheable, @CachePut, @CacheEvict, and Relationship to the Origin

The three annotations often work together:

```text
READ:
    @Cacheable -> HIT skip source / MISS load source

UPDATE:
    @CachePut  -> method always runs, puts new result
    or
    @CacheEvict -> deletes key; next read reloads

DELETE / INVALIDATION:
    @CacheEvict -> removes key or cache namespace
```

### 12.1. Do Not Put @CachePut on Methods Returning boolean/void

```java
@CachePut(cacheNames = "productDetail", key = "#p0")
public boolean updatePrice(String id, long newPrice) {
    return repository.updatePrice(id, newPrice);
}
```

This can put a **boolean** into a cache expecting `ProductView`. Instead, if using `@CachePut`, the method should return the **updated source snapshot** with the right type and scope.

If the method returns only a success flag or `void`, `@CacheEvict` is usually better so the next read reloads.

### 12.2. @CacheEvict Before vs. After Invocation

By default, `@CacheEvict` evicts after the method completes normally. `beforeInvocation=true` evicts before the method runs, even if the method subsequently throws.

Choose timing according to transaction/consistency needs:

- If evicted before and the DB update rolls back, a concurrent cache miss can load old data and create a race.
- If evicted after, out-of-order DB commit/Redis/L1 updates can cause stale refills.
- For strict freshness data, use versioning/generation or after-commit events/reconciliation.

An annotation does not replace DB + cache transaction coordination.

### 12.3. List/Search Caches Do Not Update Automatically

Updating `productDetail[SKU-123]` does not automatically invalidate:

- `categoryList[electronics]`.
- `searchResult[price<...>]`.
- `topProducts[...]`.
- `inventorySummary[...]`.

When origin mutations alter membership, ranking, or aggregates, perform dependency invalidation via domain events, TTL/generation, or targeted cache eviction. Avoid broad `allEntries=true` without evaluating cold-miss and origin QPS impact.

## 13. Transactions: Spring Cache Does Not Form an ACID Unit with the Database

Example:

```java
@Transactional
@CachePut(cacheNames = "productDetail", key = "#p0")
public ProductView update(String id, UpdateCommand command) {
    return repository.updateAndReturnSnapshot(id, command);
}
```

Cache annotations and `@Transactional` both typically apply via AOP advice/proxies. **Do not assume** the execution order is always "DB commits first, then Caffeine puts" across all configurations.

What can happen:

| Scenario | DB State | Caffeine | Consequence |
| --- | --- | --- | --- |
| Cache put before commit, DB rolls back | Keeps old version | May hold uncommitted data | Wrong reads |
| DB commits, process crashes before put | New version | Still old version | Stale hits |
| DB commits, cache adapter fails | New version | Not updated | Stale/miss |
| Pod A puts to local L1 | New DB | Pod B still holds stale cache | Pods out of sync |
| Two updates v42/v43 finish out of order | v43 | Cache may revert to v42 | Data regression |

### 13.1. Transaction-Aware CacheManager

Spring provides `TransactionAwareCacheManagerProxy` to coordinate supported `Cache.put/evict/clear` operations with active **transaction synchronization**.

Configuration example:

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;

@Bean
CacheManager transactionAwareCacheManager() {
    CaffeineCacheManager delegate = new CaffeineCacheManager(
            "productDetail");

    delegate.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5)));

    return new TransactionAwareCacheManagerProxy(delegate);
}
```

This **can defer supported operations until after-commit** when a transaction synchronization is active. However:

- Not all methods or operations are deferred identically.
- There is no atomic DB + Caffeine commit.
- A crash between DB commit and the callback can still drop the cache update.
- When no transaction is active, operations may execute immediately.
- There is no automatic cross-pod propagation.

**Local caching may be simpler on the network than Redis, but it does not automatically provide stronger correctness.**

### 13.2. When to Use Outbox/Invalidation?

If product changes must propagate across multiple pods:

1. Write DB changes and outbox events in the same transaction.
2. Dispatcher/CDC emits events after commit with retries.
3. Consumers invalidate Caffeine L1 on each pod and/or Redis L2 by version/generation.
4. Readers enforce stale/read-after-write SLAs where required.

An in-process `@TransactionalEventListener(AFTER_COMMIT)` improves event emission timing, but **is not durable across crashes** like a transactional outbox.

## 14. @Cacheable(sync = true) and Per-Key Cache Stampede Protection

A hot key `SKU-123` just expired, and 500 concurrent requests arrive. If every thread sees a miss and queries the DB, the origin suffers duplicate queries.

Spring Cache allows requesting synchronized loading:

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#p0",
    sync = true
)
public ProductView getProduct(String id) {
    return repository.findProduct(id);
}
```

When the provider supports `Cache.get(key, Callable)` with atomic computation semantics, Caffeine can coalesce loads for the same key **within one cache object/JVM**.

### 14.1. Three Important Limitations

1. **Not distributed single-flight**: 10 pods can still load the same key simultaneously.
2. **Does not bound distinct keys**: 50,000 cold keys can still trigger many independent origin loads.
3. **Does not protect the origin from errors/timeouts**: waiters may incur high latency and need deadlines/backpressure.

If the origin has a hard QPS quota, combine rate/concurrency limits, bounded queues, and jittered retries. For cluster-wide coalescing, build explicit coordination/fencing rather than relying on `sync=true` alone.

### 14.2. Constraints of Sync Mode

Spring Cache imposes limits on `sync=true`, including:

- Only a single cache may be specified for a sync operation.
- `unless` cannot be used in sync scenarios where Spring disallows result-based vetoes incompatible with the synchronized loading protocol.
- Avoid arbitrarily combining other cache operations on the same method.
- Actual effectiveness depends on provider support for atomic loading.

That is why the `sync=true` example omits `unless`, unlike the standard read example. For nulls/negative caching, verify provider/version semantics and use an appropriate wrapper.

### 14.3. Atomic Loading Does Not Guarantee Fresh Data

If a loader queries a lagging read replica, multiple threads may share a stale value while "loaded exactly once". You still need `sourceVersion`, hard TTL/invalidation, and consistency-appropriate read routing; single-flight only solves **duplicate loads**, not freshness.

## 15. Caffeine L1 Is Not Redis L2: Distributed Boundaries

A multi-pod deployment:

```mermaid
flowchart TD
    A[Pod A / Spring] --> B[Caffeine L1 A]
    C[Pod B / Spring] --> D[Caffeine L1 B]
    B -->|MISS| E[(Shared Redis L2)]
    D -->|MISS| E
    E -->|MISS| F[(Database / Origin API)]
```

Configuring `CaffeineCacheManager` on both Pod A and Pod B **does not create a shared cache**. Each instance owns its own:

- Key/value map and memory budget.
- Entry expiration and eviction state.
- Stats, warmup, and load concurrency.
- Invalidation timing.
- Process lifecycle and GC.

### 15.1. @CacheEvict Affects Only the Selected CacheManager

When Pod A runs:

```java
@CacheEvict(cacheNames = "productDetail", key = "#p0")
public void deleteProduct(String id) { ... }
```

If the manager is local Caffeine, Pod B can **continue holding the stale snapshot** until its TTL expires or it receives invalidation via a separate protocol.

If using `RedisCacheManager`, the operation updates Redis L2 but does not automatically clear Caffeine L1 on any pod.

### 15.2. CompositeCacheManager Does Not Automatically Become L1→L2

Spring provides `CompositeCacheManager` to **look up a `Cache` by name** across multiple managers in order. This **differs** from a two-tier cache:

```text
GET L1
  MISS -> GET L2
            MISS -> LOAD origin
                 -> PUT L2
                 -> PUT L1
```

If the first manager dynamically creates caches for any unknown name, the composite may always return the first manager's cache for that name, so the trailing Redis manager **is never consulted**.

To build true multi-tier caching, use a **custom multi-tier `Cache` adapter/`CacheManager` with deterministic orchestration**, or write explicit cache-aside code with clear TTLs, versions, and invalidation.

### 15.3. Sizing L1 TTL Without Extending Origin Age

Suppose Redis L2 holds `Product v41` validated from the origin 4 minutes ago. A pod reads L2 and puts it into L1 with `expireAfterWrite(5m)`; L1 could serve that entry for another 5 minutes from write time, even though only 1 minute of hard freshness budget remains.

You need to:

- Carry `sourceUpdatedAt`, `validUntil`, or `sourceVersion` metadata.
- Set **remaining TTL** using variable `Expiry` or validate deadlines on the read path.
- If the origin freshness window has expired, skip L1 population and revalidate properly.
- Propagate source → Redis/L1 invalidations within SLA.

Comparing `TTL_L1 <= TTL_L2` numerically is insufficient because L2's TTL may already be partially elapsed before L1 is populated.

## 16. Null Values, Errors, and Negative Caching

Read outcomes fall into several categories:

```text
FOUND             -> ProductView
NOT_FOUND         -> Origin confirmed product does not exist
FORBIDDEN         -> Not authorized
TIMEOUT/ERROR     -> Origin failed to return a reliable result
STALE_BUT_ALLOWED -> Old snapshot within business bounds
```

Never collapse all cases into `null` and cache it.

### 16.1. Caffeine Does Not Store Java null Directly

Native Caffeine caches do not store `null` values. The Spring adapter can simulate null via a marker when `allowNullValues` is enabled. That **differs** from negative caching with versioning, dedicated TTLs, and invalidation on `CREATE`.

Wrapper example:

```java
public enum LookupStatus { FOUND, NOT_FOUND }

public record LookupResult(
        LookupStatus status,
        ProductView product,
        long sourceVersion
) {}
```

You can also use a dedicated `negativeProduct` cache name with a short TTL, or a native Caffeine cache with status-based variable `Expiry`.

### 16.2. Loader Exceptions

If the repository throws:

- Do not convert the exception into `NOT_FOUND`.
- Do not store a fake success value in cache.
- Return errors/fallbacks per SLA.
- Monitor source timeouts, load failures, and origin concurrency.

`@Cacheable` skips the method on hits, but on misses exceptions still propagate to the caller. Provider cache errors during operations must also be classified; `CacheErrorHandler` controls how they are handled but **cannot synthesize valid data from an error**.

### 16.3. Avoid Caching Mutable Entities

A JPA entity with lazy associations, large object graphs, or mutable fields can cause:

- Data races when multiple threads share a Caffeine object.
- Unexpected serialization failures if migrated to Redis.
- High memory retention and GC overhead.
- In-place mutations bypassing cache put/version policies.

Prefer **immutable DTO snapshots** containing identity, `sourceVersion`, and required fields.

## 17. JVM Capacity/Expiration and GC Impact

Caffeine is very fast on the HIT path, but data lives on the Java heap:

```text
L1 cache entries
  -> key objects
  -> value objects
  -> collection graphs
  -> Caffeine metadata
  -> live heap / GC pressure
```

### 17.1. Do Not Guess maximumSize

If each value averages 2 KiB of payload and there are 50,000 entries:

```text
50,000 × 2 KiB = 100,000 KiB ≈ 97.7 MiB payload
```

This is **not actual heap used**. Object headers, references, alignment, cache metadata, backing arrays, and graph sharing make actual heap footprint significantly different.

If a pod runs with `-Xmx=1GiB`, do not assume 1 GiB is available for cache. The app also needs space for request DTOs, JSON, buffers, and GC headroom; container RSS also includes non-heap/native memory.

### 17.2. Per-JVM Cost Multiplies by Pod Count

With 8 pods each holding 100 MiB of cached payload, there are **8 copies of the hot set** totaling ~800 MiB across the fleet (excluding overhead). Shared Redis L2 has a different memory profile.

When autoscaling from 8 to 32 pods:

- Total L1 RAM increases.
- Each new pod starts with a cold L1, increasing Redis QPS.
- Evaluate hit rates and memory budgets both fleet-wide and per pod.
- Do not use one pod's `estimatedSize()` to represent every pod.

### 17.3. Eviction vs. Expiration

- `maximumSize`/`maximumWeight`: capacity-based eviction.
- `expireAfterWrite`/`expireAfterAccess`/`Expiry`: policy-based expiration.
- `invalidate`/`clear`: explicit removal.
- JVM GC: reclaims objects once unreferenced; does not happen immediately upon TTL expiry.

Caffeine performs maintenance amortized across cache operations and scheduled tasks; `estimatedSize()` may not immediately exclude expired entries. In tests, use a fake `Ticker` and explicit `cleanUp()`, rather than calling `cleanUp()` on every request in production hot paths.

## 18. Wiring Observability with CacheManager and Caffeine

When `recordStats()` is enabled, native statistics can be inspected:

```java
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCache;

Cache springCache = cacheManager.getCache("productDetail");

if (springCache instanceof CaffeineCache caffeineCache) {
    CacheStats stats = caffeineCache.getNativeCache().stats();
    long hits = stats.hitCount();
    long misses = stats.missCount();
    long evictions = stats.evictionCount();
    double hitRate = stats.hitRate();
}
```

`cacheManager` is injected by the application. `recordStats()` must be enabled on the native cache; otherwise stats may not reflect real request traffic.

### 18.1. Stats and Units of Observation

- Caffeine stats reflect **cache operations** on the cache object, not necessarily HTTP request counts.
- One request may look up multiple keys.
- Some caches are queried by background jobs rather than user requests.
- Each JVM tracks its own stats.
- Cumulative counters should be converted to rates/increases over consistent windows.
- If no lookups have occurred, provider hit rate may return a default value; dashboards should display **N/A when the denominator is 0**.

### 18.2. Micrometer / Spring Boot Actuator

With Actuator/Micrometer properly bound, the system exports metrics by cache name and provider. Exact names and tags depend on Spring Boot and registry versions.

Illustrative manual binding for a native Caffeine cache:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

CaffeineCacheMetrics.monitor(
        meterRegistry,
        caffeineCache.getNativeCache(),
        "productDetail");
```

`meterRegistry` and `caffeineCache` come from the Spring context. If Spring Boot already auto-binds caches, **do not manually register the same cache/metric twice**; inspect existing instrumentation first.

### 18.3. Dynamically Created Caches and Metrics

Some auto-binding mechanisms only discover caches present at startup initialization. If cache names are created **dynamically later**, metrics might be missing unless bound explicitly.

This is another reason to **define static cache names at startup** whenever possible.

### 18.4. Never Use Cache Keys as Metric Labels

Use low-cardinality labels such as:

```text
cache_name, tier, outcome, environment, application
```

Never attach individual `sku`, `tenantId`, `userId`, or query digests as metric labels. Doing so explodes time-series cardinality and risks leaking sensitive data.

## 19. Dashboards: Good Caches Cut Cost While Staying Correct

A minimal metric set:

| Metric | Question |
| --- | --- |
| Caffeine hit/miss by cache name | Is the hot set served from L1? |
| Capacity evictions | Is the cache budget evicting hot entries? |
| Expired removals | Is TTL making the cache go cold too often? |
| `estimatedSize` or weight estimate | Is too much data retained? |
| JVM used heap / GC pause p95/p99 | Does caching increase live heap or pauses? |
| Redis L2 lookups/latency | Do L1 misses put heavy load on Redis? |
| Origin calls/s, load time | How much origin work are L1/L2 saving? |
| API p50/p95/p99 | Are users actually seeing faster responses? |
| DB error/retry/timeout | Are miss storms overloading the origin? |
| Invalidation lag / stale served | Does data meet freshness SLAs? |
| Cold-start time after deploy | How long until a new pod's L1 warms up? |
| Cache put/evict errors | Are update mechanisms working? |

### 19.1. Mean Hit Rate Is Not Enough

Consider two configurations:

| Config | L1 Hit | API Mean | API p99 | Used Heap |
| --- | ---: | ---: | ---: | ---: |
| A | 80% | 12 ms | 80 ms | 300 MiB |
| B | 90% | 9 ms | 250 ms | 780 MiB |

Numbers are **simulated**. B has higher hit rate and lower mean latency but far worse p99, possibly due to GC, lock contention, or memory pressure. If the SLO requires p99 under 100 ms, B **fails**.

Do not pick a cache configuration purely for hit rate; measure heap, GC, origin load, and tail latency.

### 19.2. Sizing TTL to the Freshness Budget

A 5-minute TTL on product details does not guarantee prices are accurate right after an update. If business rules require new prices within seconds:

- Implement invalidation events or version/revalidation.
- Choose conservative TTLs if events can be delayed.
- Never rely solely on `expireAfterAccess` for hot data, as continuous reads extend entry lifetime indefinitely.
- Never grant a fresh full TTL to old values copied from Redis.

### 19.3. Aggregating Fleet-Wide Hit Rates

Do not take a simple average of hit rates across pods with unequal lookup counts.

```text
Pod A: 9000 lookups, 9000 hits  -> 100%
Pod B: 1000 lookups,  100 hits  -> 10%

Fleet hit rate = (9000+100)/(9000+1000) = 91%
Not (100%+10%)/2 = 55%
```

Sum **hit counts** and **lookup counts** first, then divide. Ensure matching time windows, cache names, and workload scopes.

## 20. Integration Testing Through the Spring Proxy: Reads and Invalidation

To prove Caffeine actually works with Spring, tests must obtain beans from a Spring context. The JUnit 5 + Spring Test + Mockito example below is self-contained; in real codebases, types are typically top-level classes.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = LocalCacheIntegrationTest.Config.class)
class LocalCacheIntegrationTest {
    record View(String tenant, String sku, long version) {}

    interface Repo {
        View find(String tenant, String sku);
    }

    static class Reader {
        private final Repo repo;

        Reader(Repo repo) {
            this.repo = repo;
        }

        @Cacheable(
            cacheNames = "productDetail",
            key = "#p0 + ':' + #p1"
        )
        public View get(String tenant, String sku) {
            return repo.find(tenant, sku);
        }

        @CacheEvict(
            cacheNames = "productDetail",
            key = "#p0 + ':' + #p1"
        )
        public void invalidate(String tenant, String sku) {
            // Cache interceptor evicts this key.
        }
    }

    @Configuration
    @EnableCaching
    static class Config {
        @Bean
        CacheManager cacheManager() {
            CaffeineCacheManager manager =
                    new CaffeineCacheManager("productDetail");
            manager.setCaffeine(Caffeine.newBuilder()
                    .maximumSize(100)
                    .expireAfterWrite(Duration.ofMinutes(1))
                    .recordStats());
            return manager;
        }

        @Bean
        Repo repo() {
            return mock(Repo.class);
        }

        @Bean
        Reader reader(Repo repo) {
            return new Reader(repo);
        }
    }

    @Autowired Reader reader;
    @Autowired Repo repo;

    @Test
    void hitSkipsRepositoryAndEvictForcesReload() {
        View v41 = new View("t1", "SKU-123", 41);
        View v42 = new View("t1", "SKU-123", 42);

        when(repo.find("t1", "SKU-123")).thenReturn(v41, v42);

        assertEquals(v41, reader.get("t1", "SKU-123"));
        assertEquals(v41, reader.get("t1", "SKU-123"));
        verify(repo, times(1)).find("t1", "SKU-123");

        reader.invalidate("t1", "SKU-123");

        assertEquals(v42, reader.get("t1", "SKU-123"));
        verify(repo, times(2)).find("t1", "SKU-123");
    }
}
```

### 20.1. What This Test Proves

- `Reader` bean is created by Spring and invoked **through its proxy**.
- Second read hits the cache without calling the repository again.
- Key-scoped invalidation forces the next read to reload.
- Caffeine cache name and Spring Cache annotations are wired properly.

### 20.2. What This Test Does Not Prove

- Real TTL enforcement (requires fake ticker or dedicated test).
- Simultaneous invalidation across two pods (false for local-only Caffeine).
- Atomic DB transaction and cache invalidation.
- Correctness under concurrency or out-of-order refreshes.
- Whether TTL and GC suit real loads in Docker/Kubernetes.

Each requirement needs dedicated tests; never treat one "hit then evict" test as proof of the entire architecture.

## 21. Testing TTL, Eviction, and Simulated Time

Tests relying on `Thread.sleep(60_000)` are slow and flaky. Caffeine provides `Ticker` to control time in tests.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nowNanos = new AtomicLong();
Ticker fakeTicker = nowNanos::get;

Cache<String, String> nativeCache = Caffeine.newBuilder()
        .maximumSize(10)
        .expireAfterWrite(Duration.ofSeconds(10))
        .ticker(fakeTicker)
        .build();

nativeCache.put("K", "v41");
assert "v41".equals(nativeCache.getIfPresent("K"));

nowNanos.addAndGet(TimeUnit.SECONDS.toNanos(11));
assert nativeCache.getIfPresent("K") == null;

nativeCache.cleanUp();
```

### 21.1. Coordinating with Spring CacheManager

You can register a native cache using a fake ticker into `CaffeineCacheManager` during tests, then call the annotated service through the Spring proxy and verify repository invocation counts.

**Test both layers separately:**

1. Native Caffeine test: expiration and eviction semantics.
2. Spring integration test: keys, interceptors, cache names, and method invocations.

Separating these helps distinguish provider policy bugs from Spring configuration mistakes.

### 21.2. Do Not Write Tests Assuming FIFO/LRU

Caffeine uses sophisticated admission/eviction algorithms and does not guarantee "first inserted is always first evicted" under all workloads. Verify instead:

- The cache does not grow unboundedly.
- After maintenance, entry counts obey policy limits.
- Expired entries are never returned as hits.
- Hot-set hit rates perform well in controlled benchmarks.
- Origin QPS stays within budget during eviction/expiration.

### 21.3. Ticker Controls Only Caffeine Time

If `Expiry` also reads `Clock.systemUTC()` to calculate epoch deadlines, a fake `Ticker` does not advance that wall clock. Inject a testable `Clock` so source deadlines and cross-tier freshness remain consistent under test.

## 22. Spring + Caffeine Test Matrix

| Scenario | Pass Condition |
| --- | --- |
| Missing Caffeine dependency | Startup/test detects wrong provider rather than silently picking another |
| Missing `@EnableCaching` | Test catches that methods always invoke repository |
| Typo in cache name | With static names, unknown names fail fast appropriately |
| First `@Cacheable` call | Miss → method/repository executes |
| Second `@Cacheable` call, same key | Hit → method may be skipped |
| Different tenants | Entries are isolated across tenants |
| Read/update key generator | Both methods produce the same logical key |
| Self-invocation via `this` | Test exposes proxy bypass |
| Bean instantiated via `new` | Annotations are not assumed active |
| Method returns null | Null not stored when policy forbids it |
| Negative marker | Distinct `FOUND`/`NOT_FOUND` TTLs and `CREATE` invalidation |
| Exceeding `maximumSize` | Does not grow unboundedly; eviction observed |
| `expireAfterWrite` elapsed | No hits served past TTL boundary |
| `expireAfterAccess` | Hot keys stay alive across reads; separate hard freshness |
| `@Cacheable(sync=true)` | Same-key calls in one JVM coalesce when provider supports |
| 1,000 distinct keys miss | Global concurrency/rate limiter protects origin |
| `@CachePut` on update | Method always runs; puts result with correct type/scope |
| DB rollback | Cache holds no uncommitted snapshot per design |
| DB commit then cache put error | Fallback/retry/reconciliation, clear metrics |
| Price update affecting lists/searches | Dependency invalidation covers proper scope |
| Pod A evicts L1, Pod B hasn't | Multi-pod freshness contract verified |
| Redis L2 hit with stale value | L1 does not reset hard source deadline |
| New pod cold cache | Redis/origin QPS remains within budget |
| Per-pod Caffeine stats | Fleet hit ratio computed from counts, not averaged percentages |
| Dynamic cache name memory leak | Static cache names/metric alerts prevent cardinality explosion |
| Immutable record vs. JPA entity | No unsafe sharing of mutable objects |
| Actuator metrics | Caches bound properly, no duplicate meters |

### 22.1. End-to-End Data Path Testing

A strong practical test exercises:

```text
HTTP/API call
   -> Spring controller
   -> Spring service proxy
   -> CaffeineCacheManager
   -> Mock repository / test database
   -> DTO return
```

While observing:

- Number of repository invocations.
- Native cache object holding the expected key.
- Actual cache TTL/size matching policy.
- Responses never leaking wrong tenant/locale/permissions.
- Origin errors classified separately from cache errors.

## 23. Common Integration Incidents

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Annotated yet repository always runs | Missing `@EnableCaching`, self-invocation, bean created with `new` | Test via proxy, inspect configuration |
| Cache never expires | Spec not applied, wrong manager, different custom cache policy | Inspect native Caffeine cache / TTL test |
| 0% cache hit rate | Unstable key, changing query params, cold cache | Log redacted keys, per-name stats |
| Tenant A data leaked to Tenant B | Key missing tenant/permission scope | Golden key tests, security review |
| `@CachePut` doesn't refresh reads | Read/write key mismatch, different cache names | Compare key generators and `CacheManager` |
| Stale entries after another pod updates | Local Caffeine, missing distributed invalidation | Check events/TTL/versioning |
| Redis updated yet L1 stays stale | Caffeine not invalidated or source age reset | L1 `sourceVersion`/`validUntil` checks |
| Heap/GC spikes | Cache too large, huge value graphs, dynamic cache names | Heap profile, max size/weight, RSS |
| Metrics missing | Missing `recordStats()`/binding, dynamically created cache | Native stats, Actuator cache binding |
| Duplicated metrics | Auto-binding plus manual monitoring on same cache | Inspect `MeterRegistry` names/tags |
| Nulls not cached despite wanting negative cache | `allowNullValues=false`/`unless` | Use dedicated status wrapper |
| Errors cached as `NOT_FOUND` | Loader turns timeouts into null | Separate error handling from negative TTL |
| `sync=true` fails to prevent multi-pod overload | Coalesces only within one JVM | Rate/concurrency limits, distributed policy |
| Cache clear spikes DB QPS | Overly broad namespace eviction | Invalidate by key/group, bounded warmup |
| Boot properties ignored | Custom `CacheManager` bean defined | Inspect beans and Java config |
| Multiple managers pick wrong provider | Bean selection/annotation `cacheManager` | Specify manager name, `@Primary` |
| Native Caffeine record key mismatches Redis | No canonical cross-provider encoding | Key contract and explicit adapter |
| GC pauses hurt p99 despite high hits | Large heap/cache object footprint | Heap, allocation, GC, p99 |
| Stale snapshot after refresh | Out-of-order updates, missing version fencing | Versioned conditional publish |

### 23.1. Minimal Debugging Workflow

1. Verify annotation caching is actually enabled.
2. Print/inspect all `CacheManager` beans and active providers.
3. Check `cacheName`, key generator, and input scope.
4. Inspect native cache objects and stats.
5. Call read twice and verify repository invocation count.
6. Test invalidation via an external Spring bean/proxy call.
7. Verify TTL via fake ticker or short integration test rather than guessing from config.
8. Verify cache hits on **every pod**.
9. Check freshness metadata/`sourceVersion` when data changes.
10. Observe heap/GC, Redis/origin QPS, and API p99.

## 24. Case-Study Exercise

An e-commerce platform runs **8 Spring Boot pods**, each with Caffeine L1. The database is the authoritative source; Redis L2 reduces DB load. The team recently added:

```yaml
spring:
  cache:
    type: caffeine
    cache-names: productDetail, categoryList
    caffeine:
      spec: maximumSize=50000,expireAfterAccess=30m,recordStats
```

Service:

```java
@Cacheable(cacheNames = "productDetail")
public ProductView getProduct(
        String tenantId, String sku) { ... }

@CachePut(cacheNames = "productDetail")
public ProductView updatePrice(
        String tenantId, String sku, long newPriceMinor) { ... }

public ProductView getFromInside(String tenantId, String sku) {
    return this.getProduct(tenantId, sku);
}
```

Symptoms:

- Several pods show degraded p99 after running for days.
- Source product prices change, yet continuously accessed hot keys keep serving old prices.
- Price updates on Pod A do not refresh Pod B.
- Some reads through `getFromInside` always call the repository.
- `categoryList` holds many large entries, inflating heap usage.
- Redis L2 still retains keys after Pod A evicts Caffeine L1; some Redis keys are stale by `sourceVersion`.
- Actuator shows incomplete stats for some dynamically created caches.

### 24.1. Questions

1. What is the single most important difference between `CaffeineCacheManager` and `RedisCacheManager`?
2. What does `@EnableCaching` do? Is having Caffeine on the classpath sufficient?
3. With `expireAfterAccess=30m`, why can a hot SKU stay cached indefinitely despite price changes?
4. Why does `maximumSize=50000` not guarantee heap stays below a fixed MiB threshold?
5. Why is a shared spec unsuitable when `productDetail` is small and `categoryList` is large with a different TTL?
6. Propose a `registerCustomCache` configuration with separate TTLs and sizes for the two caches.
7. If both `@Cacheable` and `@CachePut` rely on default keys, why can the update key differ from the read key?
8. Write a `KeyGenerator` using tenant + SKU so both methods share the same key; what must it validate?
9. Why might `this.getProduct(...)` skip caching despite `@Cacheable`?
10. If Spring Boot already defines a custom `@Bean CacheManager`, will `spring.cache.caffeine.spec` always apply?
11. What does `@Cacheable(sync=true)` help with when 500 concurrent requests miss the same SKU? What does it fail to protect across 8 pods?
12. A method returns `null` when the DB lacks the SKU. What do `setAllowNullValues(false)` and `unless="#result == null"` mean?
13. If an SKU can be created 2 seconds after `NOT_FOUND`, how should negative caching be designed?
14. When Pod A runs `@CacheEvict`, does Pod B automatically receive the invalidation?
15. Does `CompositeCacheManager` automatically create a Caffeine L1→Redis L2 pipeline? Why or why not?
16. Why can copying a value from Redis with a fresh full TTL extend origin staleness?
17. What race does `TransactionAwareCacheManagerProxy` partially solve, and what does it not solve?
18. What must be measured to know whether increasing `maximumSize` is worth the heap/GC cost?
19. Which golden tests and integration tests prove correct keys, cache hits, and eviction?
20. If 16 more pods scale out, how do L1 RAM cost and cold-start impact change?

### 24.2. Reference Answers

1. Caffeine is local per JVM, while Redis is shared over the network; Spring `CacheManager` selects provider/cache names.
2. Enables annotation interception on managed beans; classpath dependencies alone do nothing.
3. Access TTL resets on hits, keeping hot keys alive; write TTL, hard deadlines, and invalidation are needed.
4. Entry counts do not measure object graph size; `maximumWeight`/weigher and heap profiling are needed.
5. Each cache differs in value size, hot set, source update rate, and freshness budget; per-cache config gives tighter control.
6. Example: `productDetail maximumSize=20000 expireAfterWrite=5m`; `categoryList maximumSize=1000 expireAfterWrite=30s`, then benchmark.
7. Read takes two arguments while update takes three; default `SimpleKeyGenerator` produces distinct keys.
8. Use immutable `ProductKey(tenantId, sku)`; validate nulls, canonical identity, and permission scope.
9. Self-invocation in proxy mode bypasses the interceptor.
10. No; custom beans typically cause Boot auto-config to back off from creating/applying its own manager.
11. Coalesces same-key loads within one Caffeine cache when supported; does not coalesce across pods or distinct keys, nor enforce a global source budget.
12. Do not store nulls; `unless` skips caching null results, which is not negative caching.
13. Use a `NOT_FOUND` wrapper, short TTL, and invalidation after `CREATE`; never cache timeouts as `NOT_FOUND`.
14. No; each JVM owns a separate cache and needs cross-pod events, TTLs, or generations.
15. No. It picks a `CacheManager` by cache name rather than executing per-key L1 miss→L2→origin.
16. The origin entry's TTL may already be partly elapsed in Redis before copying; enforce remaining hard deadlines.
17. Can defer supported operations until after-commit; does not make DB+cache atomic or ensure cross-pod sync.
18. L1 hit rate, Redis/DB QPS, heap/RSS, GC pause p99, evictions, API p99, and stale violations.
19. Test via Spring context, scoped keys, two gets with one repo call, evict then reload, and TTL via fake ticker.
20. Adding 16 L1 copies increases fleet RAM, and cold new pods load Redis L2; monitor fleet hot sets and warmup.

## Remember

**`CaffeineCacheManager` is an adapter bringing native Caffeine caches into Spring Cache per JVM**, not Redis or a distributed cache. With Spring Boot, you can use `spring.cache.type=caffeine` and `spring.cache.caffeine.spec` when auto-configuration suffices, or declare a `CaffeineCacheManager` bean to explicitly configure cache names, `maximumSize`/`maximumWeight`, TTLs, and stats. When caches have distinct characteristics, use `registerCustomCache` for per-cache policies. For annotations to work, you need `@EnableCaching`, calls routed through **Spring proxies**, and **consistent key contracts** across reads, writes, and evictions; `@Cacheable(sync=true)` only coalesces loaders within provider scope and does not replace distributed coordination. **Local caches do not sync across pods**, TTL does not replace invalidation/versioning, and Spring Cache does not make DB + cache transactions atomic. Verify with Spring integration tests, fake Tickers, Caffeine stats/Micrometer, plus heap/GC, Redis/origin QPS, p95/p99, and freshness metrics before taking Caffeine L1 to production.
