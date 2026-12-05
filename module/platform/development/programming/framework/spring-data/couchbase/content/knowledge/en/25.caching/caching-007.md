# Null Data, Non-Existent Results, and Caching Policies

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cache miss**, **cached null**, **document not found**, **access denied**, **cache/provider failure**, and **stale cache entry**.
2. Understand the contracts of Spring's `Cache.get(key)`, `Cache.ValueWrapper`, `Cache.get(key, Class<T>)`, `Optional.empty()`, and `#result` semantics in `@Cacheable(unless = ...)`.
3. Use `CouchbaseCacheConfiguration.disableCachingNullValues()` properly without confusing `Cache.put(key, null)` with cache eviction.
4. Decide when **not to cache empty results**, when **negative caching** helps, and how to separate TTLs for positive vs. negative results to limit stale 404s.
5. Design a cache holding **read models recomputed from source documents** via Spring Data Couchbase, with tenant-isolated keys and authorization boundaries running before cache hits.
6. Maintain correctness across document creates, updates, deletes, visibility changes, invalidation, transactions, CAS, SQL++ scan consistency, and cache provider errors.
7. Write unit/integration tests for null/miss, `Optional`, not-found, TTL, create-after-miss, 403/404, provider errors, and multiple apps sharing one cache.

**Module scope:** `SPRING_DATA_COUCHBASE` builds a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++, along with buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. In the **Caching** chapter, we use the Spring Cache abstraction to store **copies of method results**. This lesson defines **the policy for caching or skipping empty/absent results**; that policy is entirely separate from whether a source document exists or was deleted.

> **Priority rule:** Never collapse `null` into one catch-all error state. Specifically, **"does not exist" ≠ "not authorized" ≠ "backend failure"**. Negative caching should only apply to a **verified business absence**, with the right key and an acceptable short TTL.

## 1. Six Scenarios That Look Like "No Data"

Suppose an API reads product `P1001` for `tenant-42`, with source data in `appdata.catalog.products` and cache in `appdata.cache.entries`.

| Scenario | Entry in Cache? | Source / Meaning | Behavior to Design |
| --- | --- | --- | --- |
| **Cache miss** | No matching entry | Unknown whether source exists | Run method, query source |
| **Cached null** | Entry representing `null` if provider permits | Previously stored a `null` return | Returns null, potentially **without running method** |
| **Not found** | May be uncached | Looked up exact document ID and it does not exist | Return `Optional.empty()`/404 per contract |
| **Forbidden** | Another user's entry may exist | Caller lacks permission to view resource | 403/404 per security policy; **never share negative cache** |
| **Provider failure** | Unknown; unreadable | Timeout, lost permissions, decode error | Log/metric, controlled fail-open or fail-closed |
| **Stale result** | Entry exists yet is outdated in business state | Source created/updated/deleted while cache wasn't invalidated | TTL, eviction, versioning, reconciliation |

**Note:** A cache miss only answers "does the cache hold a mapping for this key?"—it says nothing about whether the source document exists. Cache read errors should likewise never silently turn into a "cache miss" without an explicit failure policy and metrics.

### 1.1. Decision Flow on Read

```mermaid
flowchart TD
    A["Product read request"] --> B["Authenticate tenant and check permissions before cache"]
    B --> C{"Authorized?"}
    C -- "No" --> D["Deny per security policy"]
    C -- "Yes" --> E["Lookup cache by tenant + SKU"]
    E --> F{"Cache lookup outcome"}
    F -- "Hit value" --> G["Return DTO if still valid"]
    F -- "Hit negative marker" --> H["Return Not Found per policy"]
    F -- "Miss" --> I["Read source document"]
    F -- "Provider error" --> J["Error policy, metric, fallback"]
    I --> K{"Document exists and published?"}
    K -- "Yes" --> L["Cache valid DTO with positive TTL"]
    K -- "Does not exist" --> M["Do not cache or cache short-TTL marker"]
    K -- "Not viewable" --> D
```

Two notes on the diagram:

- "Hit negative marker" only exists when the application **explicitly** implements negative caching. It does not appear automatically from `@Cacheable` methods throwing exceptions.
- If a resource exists yet is unpublished, returning 404 vs. 403 is a security-policy choice. Never confuse that state with "no document exists" and store a broadly scoped negative marker.

## 2. How Does Spring Cache Distinguish a Cache Miss from Cached Null?

The `org.springframework.cache.Cache` interface defines:

```java
Cache.ValueWrapper wrapper = cache.get(key);
```

Under Spring Cache's contract:

- `wrapper == null`: **no mapping** for the key, i.e., a cache miss.
- `wrapper != null && wrapper.get() != null`: **cache hit with value**.
- `wrapper != null && wrapper.get() == null`: **cache hit storing null**, when provider and configuration permit nulls.

Example inspecting all three states:

```java
import org.springframework.cache.Cache;

public final class CacheProbe {

    public static String inspect(Cache cache, Object key) {
        Cache.ValueWrapper wrapper = cache.get(key);

        if (wrapper == null) {
            return "MISS";
        }

        if (wrapper.get() == null) {
            return "HIT_CACHED_NULL";
        }

        return "HIT_VALUE";
    }
}
```

The key lies in **`ValueWrapper`**: if you use the typed-return overload:

```java
ProductCard value = cache.get(key, ProductCard.class);
```

then `value == null` can mean either **miss** or **cached null**. That overload cannot distinguish the two cases; use `get(key)` whenever your logic genuinely needs to know whether a mapping exists.

### 2.1. API Outcome Table

| Cache State | `cache.get(key)` | `cache.get(key, T.class)` |
| --- | --- | --- |
| No entry | `null` wrapper | `null` |
| Entry holds null and provider supports it | Non-null wrapper, `get()==null` | `null` |
| Entry holds valid value | Non-null wrapper, `get()==value` | Cast/type-checked value |
| Entry exists with wrong type | Provider-dependent wrapper/error | May raise mismatch/type error |
| Provider timeout/decode failure | Exception per contract/provider | Exception, not a miss |

**Do not assume:** Not all cache providers support storing null identically. With a Couchbase-backed Spring Cache, verify your actual policy and transcoder—especially when null caching is disabled.

### 2.2. Why "Storing Null" Is Not "Not Caching"?

Suppose `findCard` returns `null` the first time and the cache manager permits caching nulls:

```text
T1: cache miss, method returns null
T2: cache stores sentinel/representation for cached null
T3: same key is called again
T4: Spring sees a cache hit and may return null immediately
    -> method does not read the source a second time
```

This is **null-based negative caching**, yet it loses the reason why data was absent. The source document could have been created right after T1 while callers still receive null until TTL expires or eviction succeeds.

If every "product not found" request must re-check the source, **forbid caching nulls** via configuration and annotations.

## 3. `Optional.empty()`: Java's Wrapper Is Not an Arbitrary Cached Value

Spring Cache supports `Optional<T>` as a return type on annotated methods.

Per Spring Framework:

- For `Optional.of(product)`, Spring caches the **unwrapped inner value**.
- For `Optional.empty()`, if null caching is enabled and not vetoed by `unless`, Spring can cache an equivalent of `null`.
- In SpEL for `@Cacheable(unless=...)`, `#result` refers to the **unwrapped business value**, not the `Optional` itself; when empty, `#result == null`.

Example:

```java
@Cacheable(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1",
        unless = "#result == null")
public java.util.Optional<ProductCard> findCard(
        String tenantId, String sku) {
    return loadOptionalFromSource(tenantId, sku);
}
```

*This illustrative method lives inside a Spring bean with `loadOptionalFromSource`. On cache hits, Spring reconstructs the `Optional` return wrapper per framework contract; test thoroughly with custom providers/transcoders.*

With `unless = "#result == null"`:

1. Source returns `Optional.of(card)` → `#result` is `card` → cached.
2. Source returns `Optional.empty()` → `#result` is null → **put is skipped**.
3. On a positive hit → method body is skipped.
4. While absent in source → subsequent calls execute the method rather than creating a negative entry.

### 3.1. Use Safe Navigation with Result-Based Conditions

```java
@Cacheable(
    cacheNames = "catalog.product-card.v1",
    key = "#p0 + '::' + #p1",
    unless = "#result == null || !#result.active()")
public java.util.Optional<ProductCard> findCard(
        String tenantId, String sku) {
    // ...
}
```

`ProductCard.active()` is an accessor on a declared record. For `Optional.empty()`, the leading null check short-circuits; for nested properties, `#result?.active()` safe navigation works in compatible SpEL versions.

**Never write** `unless="#result.isEmpty()"` on `Optional<T>` assuming `#result` is always the `Optional` wrapper. Under Spring Cache, `#result` is typically unwrapped to `T` or null.

### 3.2. Exceptions Do Not Automatically Become Cached Not-Found Markers

```java
@Cacheable(cacheNames = "catalog.product-card.v1")
public ProductCard requireCard(String sku) {
    throw new java.util.NoSuchElementException(
            "Product not found");
}
```

An invocation throwing an exception before returning **produces no successful result to cache** via standard `@Cacheable`. Spring Cache does not automatically store exceptions as negative markers.

**If you want to cache not-found results**, define an explicit value/result model or custom caching logic, distinguishing source absence (404) from security (403) and infrastructure errors (500).

## 4. `condition`, `unless`, and `disableCachingNullValues` Have Separate Roles

These three mechanisms govern distinct scopes:

| Mechanism | When Applied | What Does It Do? | What Does It Not Do? |
| --- | --- | --- | --- |
| `@Cacheable(condition="...")` | **Before** method invocation | Enables or skips caching for this call | Cannot inspect a non-existent result |
| `@Cacheable(unless="...")` | **After** method returns | Vetoes **putting** the result | Does not stop an already-matched hit |
| `CouchbaseCacheConfiguration.disableCachingNullValues()` | **In provider/cache config** | Rejects storing null values | Does not delete an old entry when put(null) is called |
| `@CacheEvict` / `Cache.evict` | Per eviction policy | Deletes an entry | Does not delete the source document |
| `entryExpiry(Duration)` | When cache entry is written | Sets TTL on cache entry | Does not guarantee fresh results after source edits |

### 4.1. `condition` Cannot See `#result`

```java
@Cacheable(
    cacheNames = "catalog.product-card.v1",
    key = "#p0 + '::' + #p1",
    condition = "#p0 != 'internal-test'",
    unless = "#result == null")
public ProductCard getCard(String tenantId, String sku) {
    return readFromSource(tenantId, sku);
}
```

- `condition` checks input tenant before touching the cache. When false, the method runs uncached for that invocation.
- `unless` checks the return value afterward. When null, it skips writing to cache.
- `#result` does not exist during `@Cacheable.condition`; never reference it there.

This demonstrates a technical condition, **not security authorization**. Cache hits skip the body, so authorization must run at a boundary before the cache proxy.

### 4.2. Disabling Null Caching in `CouchbaseCacheConfiguration`

Spring Data Couchbase Javadoc defines:

```java
CouchbaseCacheConfiguration config =
        CouchbaseCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues();
```

Crucially, once null caching is disabled, calling `Cache.put(key, null)` **can throw an error**; it **neither writes null, deletes the key, nor replaces the previous value**. This behavior is explicitly documented in Javadoc. Therefore:

```java
// WRONG: assuming put(null) means deleting the entry.
cache.put(key, null);

// RIGHT: explicitly evict the entry.
cache.evict(key);
```

In particular, when using `@CachePut` on a method that might return null, add `unless="#result == null"` or guarantee non-null returns. Otherwise, a null-disabled provider will error after invocation.

### 4.3. Interaction Between `@Cacheable` and Null-Disabled Configuration

Recommended pattern for **caching positive results only**:

```java
@Cacheable(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1",
        unless = "#result == null")
public ProductCard lookupCardOrNull(
        String tenantId, String sku) {
    return lookupNullableFromSource(tenantId, sku);
}
```

Meanwhile, `CouchbaseCacheConfiguration.disableCachingNullValues()` stops any direct cache write path from storing nulls. Both layers complement each other:

- `unless` states the **method policy**: null is not worth caching.
- `disableCachingNullValues` states the **provider policy**: any attempt to put null must be rejected.
- If multiple methods share a cache name, verify they share one contract; null from method A should never be interpreted differently by method B.

**Do not assume:** Writing `unless` on one method makes every other caller invoking `cache.put(key, null)` safe; the provider still rejects null puts when null caching is disabled.

## 5. Choosing a Strategy: No Null Cache, Cached Null, or Explicit Negative Marker

Three common strategies:

| Strategy | Cache Value When Absent in Source | Pros | Costs / Risks |
| --- | --- | --- | --- |
| **Do not cache negative results** | No entry stored | Re-checks source each time, avoids stale 404 | Extra KV/query cost on repeated missing IDs |
| **Cache null** | Sentinel/null if provider supports | Simple with `Optional.empty()` | Lacks reason; easy to confuse null, depends on provider serialization |
| **Explicit negative marker** | `NOT_FOUND` or typed outcome | Separate TTL, metrics, invalidation | Must manage key/name, prevent caching wrong errors and staleness |
| **Cache error responses** | Not recommended by default | Rarely justified | Turns 403/500 into 404, hides infrastructure failures |

### 5.1. When NOT to Negative Cache

- New records are created frequently and must become readable immediately after creation.
- The lookup source is eventually consistent, so "not visible yet" does not guarantee "does not exist".
- Resources have complex visibility rules where 404 hides existence.
- Timeouts or service unavailability risk being mistaken for not-found.
- No invalidation mechanism exists when resources are created.
- Transactional correctness demands immediate freshness and cannot tolerate stale 404s.

### 5.2. When Negative Caching Helps

- Many requests repeatedly look up invalid IDs or non-existent SKUs, wasting KV/query capacity.
- The source was queried by a **trustworthy document ID** and definitively returned "not found".
- Negative marker lifetimes are very short (e.g., 3–10 seconds), bounded by SLA and traffic profile.
- Markers are evicted on create/restore and negative hit rates are monitored.
- Authorization failures and infrastructure errors are never cached.

**Illustrative policy (example only):**

| Read Model | Cache Name | Suggested Test TTL | Storage Condition |
| --- | --- | --- | --- |
| Positive `ProductCard` | `catalog.product-card.v1` | 2 minutes | Document exists, viewable, valid DTO |
| Negative not found | `catalog.product-not-found.v1` | 5 seconds | Only when source lookup confirms document is absent |
| Positive product detail | `catalog.product-detail.v1` | 60 seconds | Document exists, permissions verified |
| Unauthorized response | Never create shared cache | N/A | Security checked before cache hit |
| Provider timeout/error | Never cache as not-found | N/A | Controlled logging/metrics/fallback |

TTLs are business decisions, not Spring Data Couchbase defaults. A 5-second negative cache can still serve stale 404s for up to 5 seconds if creation misses invalidation.

## 6. Configuring `CouchbaseCacheManager` with Two TTLs and Null Policy

Spring Cache annotations require `@EnableCaching`. The backend is Couchbase when Spring Boot or manual configuration supplies `CouchbaseCacheManager`.

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

`spring-boot-starter-web` is only needed for REST APIs; caching works in non-MVC services.

Connection configuration:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

Never commit real passwords; supply them via environment variables or a secret manager. Provision bucket `appdata`, scopes `catalog` and `cache`, and collections `products` and `entries` via your environment workflow.

### 6.1. Manual Cache Manager Bean

Example separating positive and negative caches into **distinct cache names**:

```java
package com.example.catalog.cache;

import java.time.Duration;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class ProductCacheConfiguration {

    public static final String POSITIVE =
            "catalog.product-card.v1";
    public static final String NEGATIVE =
            "catalog.product-not-found.v1";

    @Bean
    public CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var factory = operations
                .getCouchbaseClientFactory()
                .withScope("cache");

        var base = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .collection("entries")
                .prefixCacheNameWith("app:catalog:")
                .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                .withCacheConfiguration(
                        POSITIVE,
                        base.entryExpiry(Duration.ofMinutes(2)))
                .withCacheConfiguration(
                        NEGATIVE,
                        base.entryExpiry(Duration.ofSeconds(5)))
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

Key points:

1. `@EnableCaching` enables the annotation cache interceptor; it does not make an arbitrary provider use Couchbase.
2. `CouchbaseOperations.getCouchbaseClientFactory().withScope("cache")` reuses the Spring-managed factory and selects the cache scope.
3. `collection("entries")` isolates cache entries from source entities in `catalog.products`.
4. `POSITIVE` and `NEGATIVE` are **two distinct cache names** with different expirations and prefixes separating physical keys.
5. `disableCachingNullValues()` forbids storing nulls; negative caching stores a **non-null marker**.
6. `disableCreateOnMissingCache()` catches typos instead of silently creating unapproved caches.
7. `transactionAware()` defers eligible puts/evicts to match active Spring transactions; it does not make source and cache atomic.

**This manual configuration replaces Spring Boot's default auto-configuration.** Do not register two duplicate cache managers and expect annotations to pick the right one. Verify builder APIs and package names against your pinned Spring Data Couchbase version, as specifics vary across releases.

### 6.2. Default Null Caching Policy Must Be Verified

Never assume default behavior across providers or versions. `CouchbaseCacheConfiguration.getAllowCacheNullValues()` lets you inspect the configuration object's policy. Unit test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;

class NullPolicyConfigurationTest {

    @Test
    void explicitConfigurationDisablesNullCaching() {
        var config = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .disableCachingNullValues();

        assertThat(config.getAllowCacheNullValues()).isFalse();
    }
}
```

This tests the configuration object only, not live Couchbase entry behavior. Add integration tests with your active `CacheManager` and transcoder.

### 6.3. When Using Spring Boot Auto-Configuration

Spring Boot auto-configures `CouchbaseCacheManager` when Couchbase and Spring Cache are configured. Properties like `spring.cache.type=couchbase`, `spring.cache.cache-names`, and `spring.cache.couchbase.expiration` set the provider, cache names, and default expiry.

However, a single global TTL **cannot express** a 2-minute positive cache alongside a 5-second negative cache. Use `CouchbaseCacheManagerBuilderCustomizer` (matching your Boot version's package) or the manual bean from Section 6.1. Verify the active `CacheManager` before evaluating null/not-found behavior.

## 7. Source Entity and Lookup Contract by Document ID

Negative caching is only trustworthy when "not found" comes from a semantically authoritative lookup. Example `ProductDocument` keyed with tenant:

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String sku;

    @Field
    private String title;

    @Field
    private long priceCents;

    @Field
    private boolean published;

    @Version
    private Long version;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }

    public String getTitle() { return title; }
    public void setTitle(String value) { title = value; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long value) { priceCents = value; }

    public boolean isPublished() { return published; }
    public void setPublished(boolean value) { published = value; }

    public Long getVersion() { return version; }
}
```

Repository:

```java
package com.example.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
```

Positive cache DTO, not an entity:

```java
package com.example.catalog;

public record ProductCard(
        String sku,
        String title,
        long priceCents) {
}
```

Source key layout:

```text
Bucket: appdata
Scope: catalog
Collection: products
Document ID: product::tenant-42::P1001
```

Note that document ID differs from logical cache key. Two tenants sharing an SKU must have **distinct source document IDs** when sharing a collection. Every caller must be authorized prior to cache lookup; Couchbase RBAC and repository filters do not protect a method body skipped on `@Cacheable` hits.

### 7.1. Controlled Document ID Helper

```java
package com.example.catalog;

public final class ProductIds {

    private ProductIds() {}

    public static String id(String tenantId, String sku) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and sku must be valid");
        }
        // Example assuming domain-validated identifier formats.
        return "product::" + tenantId + "::" + sku;
    }

    public static String cacheKey(String tenantId, String sku) {
        // Shared tenant/SKU key for positive, negative, and invalidation.
        return tenantId + "::" + sku;
    }
}
```

In production, validate that `tenantId` and `sku` cannot contain delimiter characters causing collisions, or encode segments individually (URL-safe Base64 or length-prefixing). This example targets domain-controlled formats only.

## 8. Option A: Caching Positive Results Only with `@Cacheable`

The simplest and safest baseline: the reader returns `Optional<ProductCard>` and **never caches** absent results.

```java
package com.example.catalog;

import java.util.Optional;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardReader {

    private final ProductRepository repository;

    public ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "catalog.product-card.v1",
            key = "#p0 + '::' + #p1",
            unless = "#result == null")
    public Optional<ProductCard> find(
            String tenantId, String sku) {

        Optional<ProductDocument> source =
                repository.findById(ProductIds.id(tenantId, sku));

        if (source.isEmpty()) {
            return Optional.empty();
        }

        ProductDocument doc = source.get();

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        if (!doc.isPublished()) {
            return Optional.empty();
        }

        return Optional.of(new ProductCard(
                doc.getSku(), doc.getTitle(), doc.getPriceCents()));
    }
}
```

**Meaning:**

- When the document exists and is published, the annotation caches `ProductCard` and Spring returns `Optional<ProductCard>` per method contract.
- When `Optional.empty()` is returned, `#result == null` triggers `unless` to skip putting; subsequent misses keep checking fresh source state.
- If the repository throws a connectivity exception, no result is returned for `@Cacheable` to cache; handle errors explicitly rather than turning them into false not-found responses.
- Only one cache name for positive results is needed; no negative cache is required yet.

**Access control warning:** The method still checks tenant inside the body as defense-in-depth on misses. On cache hits, the body is skipped. Callers must pass through a facade or security filter validating tenant and read permissions **before invoking the `ProductCardReader` Spring bean**.

### 8.1. Hit/Miss Sequence Without Negative Caching

```text
T0: find(tenant-42, P1001) -> miss -> absent in source -> Optional.empty()
    -> nothing put into cache

T1: find(tenant-42, P1001) -> still misses -> reads source again

T2: source creates product::tenant-42::P1001

T3: find(tenant-42, P1001) -> miss -> present in source -> puts DTO

T4: find(tenant-42, P1001) -> hits DTO -> skips source read
```

Benefit: zero stale 404s from cached nulls after product creation. Tradeoff: repeated lookups for missing IDs hit the source each time. If a missing key becomes hot and meets eligibility rules, consider Option B with a negative marker.

### 8.2. "Unpublished" Does Not Necessarily Equal "Non-Existent"

Here `doc.isPublished() == false` returns `Optional.empty()` so public storefronts show 404. Because publication status changes and admin roles may view drafts, avoid storing long-lived negative markers for unpublished items. If admins can read drafts, separate read models/cache names and enforce permissions before cache hits.

## 9. Option B: Negative Caching with Explicit Markers and Separate TTLs

When high request volume repeatedly queries non-existent SKUs, **negative caching** can shed source load. Instead of storing `null` inside the positive cache, use two dedicated caches:

- `catalog.product-card.v1`: stores valid `ProductCard`, TTL **2 minutes**.
- `catalog.product-not-found.v1`: stores a non-null marker `"NOT_FOUND"` when the document **genuinely does not exist**, TTL **5 seconds**.

These are illustrative experimental policies, not fixed standards. Both caches share the same logical key while distinct cache names/physical prefixes keep them isolated.

### 9.1. Check Authorization Before Any Cache Lookup

To make the security boundary explicit, define an authorization contract:

```java
package com.example.catalog;

public interface CatalogAuthorization {

    /**
     * Verifies that the authenticated caller has permission to read
     * the catalog of the specified tenant.
     *
     * Throws a security exception when unauthorized.
     */
    void requireReadAccess(String authenticatedTenantId);
}
```

This is **not a permissive stub**. Implement it against your trusted server-side security context—never accept an arbitrary tenant from an HTTP request body and treat it as authenticated.

### 9.2. Service Reading Both Caches

```java
package com.example.catalog;

import java.util.Optional;

import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Service;

@Service
public class ProductLookupService {

    private static final String POSITIVE =
            "catalog.product-card.v1";
    private static final String NEGATIVE =
            "catalog.product-not-found.v1";

    private static final String NOT_FOUND = "NOT_FOUND";

    private final CatalogAuthorization authorization;
    private final ProductRepository repository;
    private final CacheManager cacheManager;

    public ProductLookupService(
            CatalogAuthorization authorization,
            ProductRepository repository,
            CacheManager cacheManager) {
        this.authorization = authorization;
        this.repository = repository;
        this.cacheManager = cacheManager;
    }

    public Optional<ProductCard> find(
            String authenticatedTenantId, String sku) {

        // Authorization check runs BEFORE any cache hit.
        authorization.requireReadAccess(authenticatedTenantId);

        String key = ProductIds.cacheKey(
                authenticatedTenantId, sku);

        Cache positive = requireCache(POSITIVE);
        Cache negative = requireCache(NEGATIVE);

        // Both caches forbid null values, so typed-get
        // here does not need to distinguish cached null from miss.
        ProductCard cached = positive.get(key, ProductCard.class);
        if (cached != null) {
            return Optional.of(cached);
        }

        String marker = negative.get(key, String.class);
        if (NOT_FOUND.equals(marker)) {
            return Optional.empty();
        }
        if (marker != null) {
            throw new IllegalStateException(
                    "Negative cache contains invalid marker");
        }

        Optional<ProductDocument> source = repository.findById(
                ProductIds.id(authenticatedTenantId, sku));

        if (source.isEmpty()) {
            negative.put(key, NOT_FOUND);
            return Optional.empty();
        }

        ProductDocument doc = source.get();

        if (!authenticatedTenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        if (!doc.isPublished()) {
            // Do not treat unpublished as missing document.
            return Optional.empty();
        }

        ProductCard result = new ProductCard(
                doc.getSku(),
                doc.getTitle(),
                doc.getPriceCents());

        // These two cache operations are NOT atomic with each other.
        negative.evict(key);
        positive.put(key, result);

        return Optional.of(result);
    }

    private Cache requireCache(String name) {
        Cache cache = cacheManager.getCache(name);
        if (cache == null) {
            throw new IllegalStateException(
                    "Cache is not configured: " + name);
        }
        return cache;
    }
}
```

This flow writes `NOT_FOUND` only when `repository.findById` genuinely returns `Optional.empty()`. It skips writing negative markers on authorization denials, unpublished items, or repository/SDK exceptions.

**Verification required:** `Cache.get(key, ProductCard.class)` must decode back into `ProductCard` with your configured transcoder. If the provider returns a `Map` or fails type checks, fix value serialization/type contracts via integration tests rather than unsafe casts. Calling `CacheManager` programmatically also bypasses the annotation interceptor's default error handler.

### 9.3. Why Are Two Caches Better Than One Nullable Cache?

| Characteristic | One Cache for Null and `ProductCard` | Two Caches (Positive + Negative Marker) |
| --- | --- | --- |
| Distinguishing negative hit from miss | Requires `ValueWrapper` and provider null support | Explicit named marker |
| Different positive/negative TTLs | Hard with static per-cache expiry | Easy: 2 minutes vs. 5 seconds |
| Not-found hit metrics | Must inspect value vs. null | Separate per cache name |
| Null serialization | Depends on sentinels/transcoder | No nulls stored |
| Invalidation on create | Evicts key in shared cache | Evicts negative key alongside positive handling |
| Stale 404 risk | Present | Still present, but bounded by shorter negative TTL |

Splitting into two caches **does not guarantee atomicity** or eliminate all races. Its primary benefit is **clearer policies and easier testing**.

### 9.4. Guarding Against Negative-Cache Pollution

If an attacker or bot probes random SKUs, negative caching can create hundreds of thousands of entries even with a 5-second TTL. Validate SKU syntax, cap input length, rate-limit per principal, monitor new keys/second, and watch collection size. Never allow unauthenticated requests to allocate unbounded cache entries.

## 10. Document Creates, Updates, and Deletes Must Invalidate the Right Cache Regions

### 10.1. Create After Caching `NOT_FOUND`

```mermaid
sequenceDiagram
    participant R as Reader
    participant N as Negative cache
    participant D as Source document
    participant W as Writer
    R->>N: get(key)
    N-->>R: Miss
    R->>D: findById
    D-->>R: Not found
    R->>N: put NOT_FOUND (5s)
    W->>D: insert new document
    D-->>W: Succeeded
    W->>N: evict(key)
    R->>N: get(key)
    N-->>R: Miss
    R->>D: findById
    D-->>R: ProductDocument
```

If an external writer skips `evict(key)` via SDK, batch job, or another service, the negative marker masks the newly created resource until TTL expires.

### 10.2. Command Service Evicting Both Caches After Successful Mutation

```java
package com.example.catalog;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final CouchbaseOperations operations;

    public ProductCommandService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    @Caching(evict = {
        @CacheEvict(
            cacheNames = "catalog.product-card.v1",
            key = "#p0 + '::' + #p1"),
        @CacheEvict(
            cacheNames = "catalog.product-not-found.v1",
            key = "#p0 + '::' + #p1")
    })
    public ProductDocument create(
            String tenantId, String sku,
            String title, long priceCents) {

        if (priceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        ProductDocument doc = new ProductDocument();
        doc.setId(ProductIds.id(tenantId, sku));
        doc.setTenantId(tenantId);
        doc.setSku(sku);
        doc.setTitle(title);
        doc.setPriceCents(priceCents);
        doc.setPublished(true);

        // Insert-only so existing documents are not overwritten.
        return operations
                .insertById(ProductDocument.class)
                .one(doc);
    }
}
```

This snippet omits full **write authorization, validation, and idempotency checks**; production services must enforce them. Methods annotated with `@Caching` must be called through the Spring bean proxy. Default `@CacheEvict` executes after normal completion and never deletes source documents.

### 10.3. Mutation Matrix

| Source Operation | Positive Cache | Negative Cache | Rationale |
| --- | --- | --- | --- |
| Create / restore | Evict matching key | **Evict** | Avoid stale 404 |
| Update title/price | **Evict** | Evict if using unified policy | Avoid stale positive DTO |
| Delete | **Evict** | May let next miss create marker | Stop returning deleted DTO |
| Publish draft document | Evict | Evict if present | Avoid hiding newly published item |
| Unpublish | **Evict** | Do not treat as hard not-found by default | Visibility changed |
| External SDK/batch | Requires notification/TTL | Requires notification/TTL | Local annotations do not fire |

If an item is unpublished yet admins retain read access to drafts, never store a generic 404 "document absent" marker shared with admins. A 404 is sometimes an API's way of concealing existence per permissions.

### 10.4. Limits of Transaction-Aware Eviction

`CouchbaseCacheManager.builder(factory).transactionAware()` aligns cache puts/evicts with active Spring transactions. However, source mutations and cache evictions **do not form one atomic commit**: post-commit eviction can fail, and concurrent readers can still put markers after eviction. Test against your project's actual transaction manager and cache setup.

## 11. HTTP 404, 403, 401, 503, and Empty List Results

| Outcome | Interpretation | Cache as `NOT_FOUND`? |
| --- | --- | --- |
| 404 because KV source truly lacks ID | Verified business not-found | Optional, short TTL |
| 404 hiding existence per security policy | Caller unauthorized to know | **Never** share negative marker |
| 403 due to missing permissions | Authorization failure | No |
| 401 due to unauthenticated caller | Authentication failure | No |
| 409 due to CAS conflict | Optimistic locking | No |
| 429 due to rate limit | Throttling | No |
| 500/503 due to Couchbase timeout/connect | Infrastructure failure | No |
| 200 with empty `List.of()` | Valid list query result | May cache per SLA; not null |

An empty list is **non-null**, so `disableCachingNullValues()` does not suppress `List.of()`. To skip caching empty lists:

```java
@Cacheable(
    cacheNames = "catalog.category-products.v1",
    key = "#p0 + '::' + #p1",
    unless = "#result == null || #result.isEmpty()")
public java.util.List<ProductCard> listProducts(
        String tenantId, String categoryId) {
    return queryCategoryFromSource(tenantId, categoryId);
}
```

`queryCategoryFromSource` is implemented by the service. For list queries, cache keys must include tenant, filters, sorting, and pagination whenever results depend on them.

## 12. SQL++ and Eventual Indexing Can Poison Negative Caches

KV `repository.findById(documentId)` looks up the exact document ID. Conversely, SQL++ queries backed by secondary indexes depend on scan consistency and index catch-up after mutations:

```sql
SELECT META(p).id AS id, p.*
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.sku = $sku;
```

If this query runs before the index catches up to a newly inserted document, it can return **temporarily empty** even though the KV document already exists. Negative-caching that empty result turns index lag into a stale 404 for the entire TTL.

For strong read-after-write needs, prefer KV lookups by ID or SQL++ consistency such as `REQUEST_PLUS`:

```java
var matches = operations
        .findByQuery(ProductDocument.class)
        .withConsistency(
            com.couchbase.client.java.query
                .QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();
```

`operations` and `query` are constructed in the service. `REQUEST_PLUS` increases latency waiting for indexes; ensure proper secondary indexes and inspect query plans. It **never refreshes a negative cache hit**, since hits skip executing the query entirely.

Never enable negative caching to mask an unoptimized query plan or inadequate query consistency.

## 13. Stale `NOT_FOUND` and Key Race Conditions

Common sequence:

```text
T0: P1001 does not yet exist in source.
T1: Lookup misses, then puts NOT_FOUND with a 5-second TTL.
T2: Writer creates P1001 successfully.
T3: Writer evicts negative marker.
T4: Subsequent lookup misses marker and reads P1001.
```

If an external writer skips T3, callers continue receiving 404 until the marker expires.

### 13.1. Negative Markers Reappearing After Eviction

```text
A: Lookup misses, starts reading source while P1001 does not exist.
B: Inserts P1001 successfully, evicts negative key.
A: Stale read completes, puts NOT_FOUND after eviction.
C: Negative cache hit, temporarily returns 404 even though source exists.
```

This is **stale repopulation**, not a key collision. Cache-aside + eviction does not provide strict linearizability. When business rules require "immediately readable right after creation", the safest choice is **skipping negative caching on that read path** or designing explicit tested read-your-writes source bypasses.

### 13.2. Negative TTL Is Not a Freshness Guarantee

A 5-second TTL only bounds marker lifetime from write time per Couchbase policy and effective expiration; it never guarantees newly created records appear immediately. Factor in bucket/collection `maxExpiry`, server expiration granularity, external write paths, concurrency, and SLAs.

### 13.3. CAS and Transactions Do Not Clear Markers Automatically

Source `@Version`/CAS protects source writes against stale versions; it never emits cache eviction events. `REQUEST_PLUS` only applies when source queries execute. On a `NOT_FOUND` cache hit, neither CAS nor SQL++ scan consistency runs.

## 14. Cache Provider Failure Is Not "Not Found"

Couchbase can time out, lose KV permissions, fail value decoding, or drop connections. None of these equals `repository.findById(...).isEmpty()`.

| Failure | Behavior to Design |
| --- | --- |
| Cache GET error | Fail open to source if business allows; emit metrics |
| Cache PUT error after valid read | Per policy, return valid DTO and record error |
| Cache EVICT error after source mutation | Alert/retry/reconcile since stale cache may remain |
| Cache decode error | Version/serializer issue, not a normal cache miss |
| Source KV/SQL++ timeout | Never cache `NOT_FOUND`; fail or retry within deadline |
| Security exception | Deny per policy; never negative-cache |
| CAS conflict | 409 / optimistic locking policy; never negative-cache |

Spring provides `CacheErrorHandler` to govern errors inside cache interceptors. However, **programmatic `CacheManager.getCache(...).get/put` calls are not automatically wrapped by the annotation interceptor's error handler**. A custom adapter must explicitly enforce fail-open/fail-closed policies, metrics, bounded retries, and separation of provider errors from misses.

Never catch `RuntimeException` and return `Optional.empty()`; that turns infrastructure, mapping, and authorization failures into fake 404s.

## 15. Null Sentinels, Value Transcoders, and Version Changes

Spring Cache can represent cached nulls with an internal sentinel. A Couchbase-backed provider also encodes values to bytes via its transcoder. Whenever toggling null caching or changing `CouchbaseCacheConfiguration.valueTranscoder(...)`, test writing and reading sentinels as well as DTOs.

Storing an explicit non-null `"NOT_FOUND"` marker can be easier to audit, yet that marker is still a **wire contract**: if schemas or formats change, bump the cache name (e.g., `catalog.product-not-found.v2`) so new readers never misinterpret old entries.

Switching from "allow null" to `disableCachingNullValues()` does not automatically purge pre-existing null entries before deployment. Options:

- Switch to a new cache name/version.
- Selectively evict known keys.
- Wait out the old TTL if SLA allows.
- Test rolling deployments mixing old and new readers/writers.

Never call `cache.clear()` in production just to fix one key without checking index/permission requirements and stampede risk.

## 16. Reactive APIs: `Mono.empty()` Is Not Simply Null

With `ReactiveCouchbaseOperations`:

```java
import reactor.core.publisher.Mono;

public Mono<ProductDocument> findDocumentReactive(String id) {
    return reactiveOperations
            .findById(ProductDocument.class)
            .one(id);
}
```

`reactiveOperations` is injected into the service. `Mono.empty()` is a **publisher that completes without emitting a value**, distinct from Java `null`. Modern Spring Framework versions apply dedicated semantics when caching `Mono`/`Flux` depending on version and provider:

- Never assume `unless="#result == null"` treats `Mono.empty()` identically to `Optional.empty()` across all setups.
- Never write blanket `onErrorResume(error -> Mono.empty())`: it turns backend timeouts into "not found" and poisons negative caches.
- Never call `block()` on a WebFlux event loop to force blocking-style caching.
- Reactive cache adapters require tests for cancellation, multiple subscriptions, empty publishers, error signals, timeouts, and concurrency.

If reactive negative caching is needed, prefer an explicit typed outcome (`FOUND` / `NOT_FOUND`) or a dedicated async/reactive cache adapter tested on your exact dependency version.

## 17. Testing Nulls, Negative Markers, and Source Mutations

### 17.1. Spring `Cache` Interface Test with In-Memory Provider

This demonstrates `Cache.ValueWrapper` semantics only—it **does not** replace Couchbase integration tests:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.cache.Cache;
import org.springframework.cache.concurrent.ConcurrentMapCache;

class NullCacheContractTest {

    @Test
    void distinguishesMissFromCachedNull() {
        Cache cache = new ConcurrentMapCache("test");

        assertNull(cache.get("missing"));

        cache.put("cached-null", null);

        Cache.ValueWrapper wrapper = cache.get("cached-null");
        assertNotNull(wrapper);
        assertNull(wrapper.get());

        // Typed-get does not distinguish a null hit from a miss.
        assertNull(cache.get("cached-null", String.class));
        assertNull(cache.get("missing", String.class));
    }
}
```

### 17.2. Null-Disabled Integration Test with `CouchbaseCacheManager`

```java
import static org.assertj.core.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;

@SpringBootTest
class CouchbaseNullCacheIntegrationTest {

    @Autowired CacheManager manager;

    @Test
    void putNullCannotBeUsedToEvictAnExistingEntry() {
        assertThat(manager)
                .isInstanceOf(CouchbaseCacheManager.class);

        Cache cache = manager.getCache(
                "catalog.product-not-found.v1");
        assertThat(cache).isNotNull();

        String key = "test-tenant::test-sku";
        cache.put(key, "NOT_FOUND");

        assertThatThrownBy(() -> cache.put(key, null))
                .isInstanceOf(RuntimeException.class);

        assertThat(cache.get(key, String.class))
                .isEqualTo("NOT_FOUND");

        cache.evict(key);
    }
}
```

This test relies on the null-disabled configuration from Section 6 and targets a test cache collection. Exception subtypes vary by provider; verify the core invariant that **`put(null)` never deletes or overwrites the existing entry**.

### 17.3. Critical Integration Test Matrix

| Test | Expectation |
| --- | --- |
| Source returns `Optional.empty()`, `unless="#result == null"` | Nothing put; next call re-reads source |
| Source returns `Optional.of(card)` | Positive put; next call hits cache |
| Null disabled and `put(key, null)` called | Throws error; prior cached value remains intact |
| First negative lookup | Reads source, puts marker |
| Second negative lookup | Hits marker, skips source read |
| Product created after negative hit | Evicts marker, next read returns new product |
| External writer skips eviction | Stale 404 window lasts until TTL |
| Same SKU across different tenants | Distinct cache keys and zero data leakage |
| Unauthorized caller against warm cache | Guard denies before touching cache |
| Repository timeout | Never puts `NOT_FOUND` marker |
| Cache GET timeout | Follows fail-open/closed policy; metrics separate from miss |
| Product unpublished | Evicts positive card; never caches global 404 |
| SQL++ index lag | Never caches empty query as hard not-found |
| Miss/insert/evict race | Reproduces stale marker repopulation |
| Schema/codec version change | Decode errors never disguised as 404 |

### 17.4. Testing TTL with Polling Instead of Fixed Sleeps

In a test profile, set negative TTL = 2 seconds. With Awaitility:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.springframework.cache.Cache;

// Snippet inside @Test, negative cache with 2s TTL.
Cache negative = cacheManager.getCache(
        "catalog.product-not-found.v1");
assertThat(negative).isNotNull();

String key = "ttl-test-tenant::P1";
negative.put(key, "NOT_FOUND");

assertThat(negative.get(key)).isNotNull();

await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(250))
        .until(() -> negative.get(key) == null);
```

This snippet does not configure the 2-second TTL itself—your test profile must set that up. Polling avoids flakiness across server expiration granularities.

### 17.5. Remember the Spring Proxy

When testing `@Cacheable` or `@CacheEvict`, invoke services through the Spring bean. Calling `new ProductCardReader(repository)` or calling annotated methods via `this.method()` in the same bean bypasses standard caching proxies.

## 18. Operations, Observability, and Security

| Metric | Purpose |
| --- | --- |
| `positive_cache_hit_total` | Track positive cache effectiveness |
| `negative_cache_hit_total` | Verify negative caching reduces source reads |
| `cache_miss_total` | Separate misses from errors |
| `cache_provider_error_total` | Prevent hiding timeouts/decode errors as not-found |
| `not_found_from_source_total` | Track genuine source document absence rate |
| `negative_key_count` / bytes | Detect key pollution |
| `negative_eviction_error_total` | Track stale 404 risk after creation |
| `stale_404_incidents` | Evaluate SLAs and races |
| `source_kv_query_count` | Measure source load before and after caching |
| Hit/miss p95/p99 | Compare caching gains against direct KV reads |

Never attach raw tenants, SKUs, or cache keys as metric labels. Enforce authorization before cache access, lock down collection RBAC, and never log markers or payloads containing PII. Negative caches must never become an oracle allowing callers to probe whether resources exist in another tenant.

### 18.1. A Cache Hit Does Not Automatically Save Significant Cost

When the source is a fast KV `findById` and the cache also lives in Couchbase, both positive and negative cache hits still cost a KV round trip to the same cluster. Negative caching is worthwhile only when it meaningfully cuts expensive source queries or heavy repeated missing-key load. Measure p95/p99, hit ratio, key cardinality, and invalidation cost before deciding.

### 18.2. Never Promise Strong Consistency via TTL

Short TTLs narrow staleness windows without eliminating concurrency races. When business logic requires immediate read-your-writes after creation or exact payment validation at commit time, read from the source with appropriate consistency/CAS/transactions rather than relying solely on cache results.

## 19. Pre-Deployment Checklist

- [ ] Clearly distinguish miss, cached null, true not-found, forbidden, provider error, and stale.
- [ ] Understand why `Cache.get(key)` requires `ValueWrapper` to separate misses from null hits.
- [ ] Test `Optional.empty()` and unwrapped `#result` behavior in `unless`.
- [ ] Verify `disableCachingNullValues()` and never substitute `put(null)` for `evict`.
- [ ] Negative cache (if used) stores markers solely for verified non-existent documents.
- [ ] Positive and negative TTLs are justified by SLAs rather than sharing one arbitrary default.
- [ ] Keys include the authenticated tenant; source document IDs and cache keys are generated consistently.
- [ ] Authorization runs prior to both positive and negative hits, not merely inside method bodies.
- [ ] All create/update/delete/publish/restore paths perform proper invalidation.
- [ ] External writers, transactions, and in-flight read races are evaluated.
- [ ] Timeouts, 401/403, and CAS conflicts are never cached into a shared 404.
- [ ] Negative caching over SQL++ accounts for index lag and scan consistency.
- [ ] Null sentinels, transcoders, and schema versions have integration tests.
- [ ] Provider errors emit metrics and follow per-operation fail-open/closed policies.
- [ ] Key cardinality and negative-cache pollution are bounded.
- [ ] Tests cover real `CouchbaseCacheManager`, Spring proxies, TTLs, and multiple tenants.

## 20. Hands-On Lab

Use a test Couchbase cluster and keyspace only.

1. Classify scenarios using the six-state table from Section 1; explain why all six cannot collapse into `Optional.empty()`.
2. Use `ConcurrentMapCache` to test `Cache.get(key)` vs. `Cache.get(key, T.class)` with cached nulls.
3. Apply `@Cacheable(unless="#result == null")` on `Optional<ProductCard>`; verify empty results are not cached.
4. Configure a 2-minute positive cache and a 5-second negative cache in `CouchbaseCacheManager`.
5. Enable `disableCachingNullValues()`, attempt `put(key, null)`, and confirm the prior value stays intact.
6. Create a source document and invoke the reader twice to prove a positive hit.
7. Query a non-existent SKU twice; inspect the negative marker and repository call count.
8. Create the product after a negative hit, evict the marker, and confirm the next read returns the new product.
9. Simulate an external writer skipping eviction; observe the stale 404 window until the marker TTL expires.
10. Test two tenants sharing an SKU, verifying isolated positive and negative keys.
11. Have an unauthorized caller hit a warmed key; confirm the security guard runs before the cache.
12. Simulate a repository timeout; verify no negative marker is written and no fake 404 is returned.
13. Contrast KV document-ID lookup against a SQL++ query while indexes lag behind a mutation.
14. Update, publish, and unpublish a source item; identify which caches must be evicted.
15. Reproduce the reader miss / writer create / evict / stale marker repopulation race.
16. Use Awaitility to verify a 2-second TTL on the test cache while the source document persists.
17. Test mismatched marker/DTO schemas when changing serializers; never swallow errors as not-found.
18. Measure positive/negative hit ratios, cache provider errors, source call counts, and key cardinality.
19. Share the negative cache across multiple app instances; verify uniform TTLs and key formats.
20. Decide whether to keep or drop negative caching based on observed SLAs, load, and staleness.

### Self-Check Questions

- How does `Cache.get(key) == null` differ from `Cache.get(key).get() == null`?
- Can `Cache.get(key, T.class)` distinguish a cache miss from a cached null?
- For `Optional.empty()`, what does `#result` represent in `@Cacheable(unless=...)`?
- Why does throwing `NoSuchElementException` from `@Cacheable` not automatically cache the exception?
- How do `condition` and `unless` differ in timing and responsibility?
- What happens when `disableCachingNullValues()` is enabled and `put(key, null)` is called on an existing key?
- When should you avoid negative-caching an empty result?
- Why do negative markers need short TTLs and eviction upon creation?
- How does a 404 from an absent document differ from a 404 hiding a resource for security reasons?
- Is an empty `List.of()` considered a cached null?
- How can SQL++ index lag corrupt negative caching?
- Do source CAS and `REQUEST_PLUS` automatically clear negative markers?
- Can an in-flight cache miss write `NOT_FOUND` after a writer already evicted?
- How should fail-open/closed policies differ between cache read errors and source read errors?
- Why do positive/negative caches sharing the same cluster not always improve speed?

## Official References

- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html).
- [Spring Framework — Annotation-based Caching and Optional](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Framework — Cache API: ValueWrapper, typed get](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/Cache.html).
- [Spring Framework — Cacheable: condition/unless](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/annotation/Cacheable.html).
- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — CouchbaseCacheConfiguration Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase — CouchbaseCacheManager Builder Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Boot — Caching and Couchbase Provider](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Couchbase Java SDK — Key/Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).

> **Scope and version note:** This lesson presents Spring Cache and Spring Data Couchbase using modern APIs. Verify null sentinel/`Optional` behavior, transcoders, `CacheErrorHandler`, transactions, and reactive APIs against your exact dependency versions. Code samples were not compiled or executed in integration tests during STEP 4. This completes the **STEP 4** Knowledge draft and does not replace **Content QA STEP 6**, security testing, or load testing on a representative cluster.
