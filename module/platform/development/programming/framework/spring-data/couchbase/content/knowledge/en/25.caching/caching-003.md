# `@Cacheable`, `@CachePut`, and `@CacheEvict`

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish accurately how `@Cacheable`, `@CachePut`, and `@CacheEvict` affect **method execution**, **cached values**, and **business documents**.
2. Write `key` expressions in Spring Expression Language (SpEL), distinguish `condition` from `unless`, and know when `#result` is available.
3. Use `beforeInvocation`, `allEntries`, `@Caching`, and `@CacheConfig` appropriately without accidentally invalidating an entire cache when updating a single document.
4. Structure flows for **read cache → load source → build DTO → store cache**, update source with eviction, or recompute a DTO via put.
5. Ensure cache keys reflect the tenant and all inputs affecting the result, while placing authorization at a boundary that still executes on cache hits.
6. Explain how TTL, CAS, transaction synchronization, self-invocation, cache stampedes, and Couchbase consistency affect cached results.
7. Write tests proving hit/miss, put/evict, eviction timing, failures, stale caches, and multi-instance application behavior.

**Context:** The `SPRING_DATA_COUCHBASE` module teaches how to build a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries, tied to bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive API choices. This lesson in the **Caching** chapter focuses on the three annotations that **coordinate method-level caching**; do not confuse them with Couchbase CRUD operations.

> **Key takeaway:** `@Cacheable` decides **whether the method needs to execute**; `@CachePut` **executes the method and stores the new result**; `@CacheEvict` **deletes the cached copy**. None of the three writes or deletes source documents unless you write the corresponding repository/Template operations.

## 1. Scenario: One Product, Three Access Paths

Suppose an e-commerce system stores product source data in bucket `appdata`, scope `catalog`, collection `products`. For tenant `tenant-42` and SKU `P1001`, the document ID is:

```text
appdata.catalog.products
└── product::tenant-42::P1001
```

Source document:

```json
{
  "_class": "com.example.catalog.ProductDocument",
  "tenantId": "tenant-42",
  "sku": "P1001",
  "name": "Mechanical keyboard",
  "priceCents": 159900,
  "active": true
}
```

The catalog page only needs the read model `ProductCard(sku, name, priceCents)`. If every request had to run SQL++ aggregations, call external services, compute display pricing, or look up multiple documents, caching this DTO may be worthwhile.

Three business flows:

- **View product:** Prefer serving the cached `ProductCard` if present; on a miss, read the source document and construct the DTO → `@Cacheable`.
- **Proactively reload product:** Must read the source and rebuild the DTO even if already cached → `@CachePut`.
- **Update product price:** Write the source document, then drop the old cached copy so the next read reloads it → `@CacheEvict`.

```mermaid
flowchart TD
    A["A Spring bean method"] --> B{"Annotation"}
    B -- "@Cacheable" --> C{"Hit?"}
    C -- "Yes" --> D["Return cached result<br/>skip method body"]
    C -- "No" --> E["Execute method body"]
    E --> F["Put result if allowed"]
    B -- "@CachePut" --> G["Always execute method body"]
    G --> H["Put result if allowed"]
    B -- "@CacheEvict" --> I["Execute method with side effects/logic"]
    I --> J["Evict one key or entire cache<br/>before/after invocation per option"]
```

## 2. Semantics Table for the Three Annotations

| Characteristic | `@Cacheable` | `@CachePut` | `@CacheEvict` |
| --- | --- | --- | --- |
| Does a cache hit run the method body? | **No**, when caching conditions allow | **Yes**, never skips the method on hit | **Yes**, the method triggers eviction |
| On a cache miss | Runs method, may put result | Runs method, may put result | Does not need cached data to run method |
| Primary cache operation | Get, then put if missed | Put returned value | Evict key or entire cache |
| Must the method return a value? | Yes, to cache a result | Yes, to store a result | May return `void` |
| `condition` | Evaluated **before** invocation | Evaluated in annotation context; may reference result | Condition for performing eviction |
| `unless` | Prevents put **after** method returns | Prevents put of result | Does not have an `unless` attribute |
| `beforeInvocation` | Not supported | Not supported | Supported: defaults to `false` |
| `allEntries` | Not supported | Not supported | Supported: defaults to `false` |
| Direct impact on source document? | None | None | None |
| When method throws an exception | Typically skips caching result | No result exists to put | By default post-invocation **does not evict** on exception |

**Separate the two data types:** `repository.save(product)` modifies the business document; `Cache.put(key, card)` writes a `ProductCard` copy. Even when the cache backend is also Couchbase Server, these remain two independent contracts.

### 2.1. Cache-Aside Is Not a Durable Write

Source data is governed by business policies, CAS, durability, and appropriate transactions. Cache entries can be evicted, expire via TTL, or be wiped entirely and rebuilt. Never store unique data such as payment instructions, mandatory audit logs, or idempotency keys exclusively in a short-TTL cache.

### 2.2. Should One Method Carry Both `@Cacheable` and `@CachePut`?

**Normally no.** `@Cacheable` can skip method execution on a hit; `@CachePut` requires executing the method to update the cache. Spring Framework advises against combining both on the same method unless mutually exclusive conditions make the intent explicit. Separating a **cached read** method and a **forced refresh** method is much clearer.

## 3. Minimal Setup for Spring Data Couchbase and Spring Cache

Spring Boot can configure `CouchbaseCacheManager` when compatible dependencies are present and no custom `CacheManager` bean overrides it. Caching infrastructure still needs to be enabled explicitly via `@EnableCaching`.

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

`spring-boot-starter-web` is only for REST examples; a background service using caching does not require an HTTP controller.

### 3.1. Enabling `@EnableCaching`

```java
package com.example.catalog;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheInfrastructureConfiguration {
}
```

This bean must live in the Spring application context scanning the services that use cache annotations. `@EnableCaching` alone does not choose Couchbase, Redis, Caffeine, or an in-memory provider.

### 3.2. Selecting the Couchbase Backend and Default TTL via Spring Boot

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
  cache:
    type: couchbase
    cache-names: productCards,categorySummary
    couchbase:
      expiration: 5m
```

- `spring.cache.type: couchbase` selects the provider when Spring Boot's auto-configuration conditions are satisfied.
- `spring.cache.cache-names` lists **logical cache names**; Couchbase does not automatically create matching collections.
- `spring.cache.couchbase.expiration` sets expiry for Spring Cache entries; this is not the TTL of `ProductDocument` entities.
- Requires a Couchbase account with sufficient permissions, existing bucket/scope/collection, and configuration matching your Spring Boot version.
- Never hardcode real passwords in source; supply them via a secret manager or environment variables in production.

When you want cache entries stored in a collection different from source documents, declare `CouchbaseCacheManager` manually using the Spring-managed factory:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@Configuration(proxyBeanMethods = false)
public class CouchbaseCacheBackendConfiguration {

    @Bean
    CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var scopedFactory = operations
                .getCouchbaseClientFactory()
                .withScope("cache");

        var config = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .collection("entries")
                .entryExpiry(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return CouchbaseCacheManager.builder(scopedFactory)
                .withCacheConfiguration("productCards", config)
                .withCacheConfiguration(
                        "categorySummary",
                        config.entryExpiry(Duration.ofSeconds(30)))
                .transactionAware()
                .build();
    }
}
```

**Choose one configuration path:** When declaring a manual `CacheManager` bean, you do not ask Boot to create a second `cacheManager` bean. Builder/API names may differ by version; check the Javadoc of your pinned dependencies before deploying. Multiple caches can share `appdata.cache.entries` as long as keys are distinguished by the provider's cache name/prefix.

Spring Data Couchbase documentation notes that operations such as `cache.clear()`/`cache.invalidate()` may require an index on the keyspace. Provision only required indexes through operational governance rather than adding unrestricted primary indexes across production collections.

## 4. Source Entity and Cached DTO

The example uses source documents in `appdata.catalog.products`:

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
    private String name;

    @Field
    private long priceCents;

    @Field
    private String categoryId;

    @Field
    private boolean active;

    @Version
    private Long version;

    public ProductDocument() {}

    public ProductDocument(
            String id, String tenantId, String sku,
            String name, long priceCents,
            String categoryId, boolean active) {
        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.name = name;
        this.priceCents = priceCents;
        this.categoryId = categoryId;
        this.active = active;
    }

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }

    public String getName() { return name; }
    public void setName(String value) { name = value; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long value) { priceCents = value; }

    public String getCategoryId() { return categoryId; }
    public void setCategoryId(String value) { categoryId = value; }

    public boolean isActive() { return active; }
    public void setActive(boolean value) { active = value; }

    public Long getVersion() { return version; }
}
```

Source repository:

```java
package com.example.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
```

Display DTO:

```java
package com.example.catalog;

public record ProductCard(
        String sku,
        String name,
        long priceCents) {
}
```

Distinguish three kinds of keys:

| Key | Example | Role |
| --- | --- | --- |
| Document ID | `product::tenant-42::P1001` | KV key in `catalog.products` collection |
| Cache name | `productCards` | Logical namespace inside `CacheManager` |
| Cache key | `tenant-42::P1001` | Method call result for this tenant/SKU |

The provider may prepend a prefix such as `productCards::` to the physical key. Do not treat the physical key format as a public contract, and never overwrite cache documents directly via `repository.save(ProductDocument)`.

### 4.1. Helper for Source Data Identifiers

```java
package com.example.catalog;

public final class ProductIds {

    private ProductIds() {}

    public static String documentId(String tenantId, String sku) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and sku must not be blank");
        }
        return "product::" + tenantId + "::" + sku;
    }
}
```

Real systems must validate/canonicalize tenant IDs and SKUs to prevent delimiter collisions. Obtain the tenant from an authenticated security context rather than accepting arbitrary raw tenant values from clients.

## 5. `@Cacheable`: Read Cache First, Execute Method on Miss

This is where caching belongs for a **recomputable read model**:

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardReader {

    private final ProductRepository repository;

    public ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "productCards",
            key = "#p0 + '::' + #p1",
            condition = "#p0 != null && !#p0.isBlank()",
            unless = "#result == null")
    public ProductCard getCard(String tenantId, String sku) {
        ProductDocument doc = repository
                .findById(ProductIds.documentId(tenantId, sku))
                .orElseThrow(() -> new NoSuchElementException(
                        "Product not found"));

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        if (!doc.isActive()) {
            throw new NoSuchElementException(
                    "Product is not published");
        }

        return new ProductCard(
                doc.getSku(),
                doc.getName(),
                doc.getPriceCents());
    }
}
```

First call to `getCard("tenant-42", "P1001")` through the Spring proxy:

1. Builds key `tenant-42::P1001`.
2. Checks cache `productCards` in `CacheManager`.
3. On a miss, the real method queries the repository and maps the entity to `ProductCard`.
4. Spring stores `ProductCard` in the cache.
5. Subsequent calls with the same key: **a cache hit skips the entire method body**, including the repository read.

`unless = "#result == null"` helps when a service may return null. In this example, the method throws an exception when not found, so errors are not cached. Exceptions should not be collapsed into a long-TTL "product does not exist" DTO unless intentional negative caching is designed.

**Security warning:** The `tenantId` check inside the cached method body only runs on a miss. On a cache hit, the body is skipped. Authenticate callers and verify tenant authorization **before invoking this bean**, e.g., via an HTTP security filter or a Spring-managed facade. Tenant-scoped keys isolate cached values, but do not replace authorization.

### 5.1. Hit/Miss Scenarios and Actual Behavior

| Call | Prior Cache State | Method Body Runs? | Outcome |
| --- | --- | --- | --- |
| `getCard(A, P1)` first time | No key A/P1 | Yes | Reads source, then puts |
| `getCard(A, P1)` second time | Key A/P1 unexpired | No | Returns cached `ProductCard` |
| `getCard(B, P1)` | Only key A/P1 exists | Yes | Reads tenant B's source |
| `getCard(A, P2)` | Only key A/P1 exists | Yes | Reads different SKU's source |
| `getCard(A, P1)` after evict | Key deleted | Yes | Reloads from source |
| `getCard(A, P1)` after TTL | Key expired | Yes | Reloads from source |
| Cache backend error | Not a normal cache miss | Depends on `CacheErrorHandler` | Follows designed fail-open/fail-closed policy |

### 5.2. How `condition` Differs from `unless` in Timing

Both accept SpEL expressions, yet their semantics differ:

```java
@Cacheable(
    cacheNames = "productCards",
    key = "#p0 + '::' + #p1",
    condition = "#p0 != 'internal-test'",
    unless = "#result == null || #result.priceCents() <= 0")
public ProductCard getCard(String tenantId, String sku) {
    // Load from source.
}
```

- `condition` is evaluated **before invoking the method**. If false, caching is bypassed entirely for that invocation; the body runs normally.
- `unless` is evaluated **after the method returns**. If true, the result is not placed into the cache. It does not block an already-matched cache hit from returning early.
- `#result` is only available in expressions supporting method return values, such as `@Cacheable.unless`; do not reference `#result` in `@Cacheable.condition` prior to invocation.
- For `Optional<ProductCard>`, Spring Cache applies unwrapping rules for `#result`; use safe navigation when absence is possible.

The snippet above illustrates conditional caching; do not add it alongside `ProductCardReader`'s method with the same signature in the same class. For the record `ProductCard`, `#result.priceCents()` calls its public accessor.

### 5.3. Default Keys vs. Explicit Keys

Without `key`, Spring uses `SimpleKeyGenerator`:

- Zero parameters → `SimpleKey.EMPTY`.
- One parameter → that parameter itself.
- Multiple parameters → a `SimpleKey` wrapping the arguments.

This works reasonably for immutable inputs with proper `equals`/`hashCode`. However, whenever results depend on tenant, locale, currency, feature flags, roles, timestamps, or versions, ensure those inputs are represented in the key.

SpEL `#p0` and `#p1` do not depend on whether the compiler retains Java parameter names; `#tenantId` and `#sku` depend on parameter-name metadata or compiler flags. For complex keys, implement a tested `KeyGenerator` bean and reference `keyGenerator = "..."`. **Never specify both `key` and `keyGenerator`** on the same cache annotation.

## 6. `@CachePut`: Always Execute the Method, Then Store the Result

`@CachePut` fits **refreshing the cache from a validated source**. Unlike `@Cacheable`, an existing cached entry never skips the method.

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import org.springframework.cache.annotation.CachePut;
import org.springframework.stereotype.Service;

@Service
public class ProductCardRefresher {

    private final ProductRepository repository;

    public ProductCardRefresher(ProductRepository repository) {
        this.repository = repository;
    }

    @CachePut(
            cacheNames = "productCards",
            key = "#p0 + '::' + #p1",
            unless = "#result == null")
    public ProductCard refresh(String tenantId, String sku) {
        ProductDocument doc = repository
                .findById(ProductIds.documentId(tenantId, sku))
                .orElseThrow(NoSuchElementException::new);

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        return new ProductCard(
                doc.getSku(),
                doc.getName(),
                doc.getPriceCents());
    }
}
```

When `refresh("tenant-42", "P1001")` executes:

1. **It does not check the cache to skip the method**.
2. Queries the source document by ID.
3. Builds `ProductCard`.
4. Writes the result into `productCards[tenant-42::P1001]` if conditions pass.

If the method throws an exception before returning, Spring has no new value to store. If a read model can return null while `disableCachingNullValues()` is configured, guard with `unless` or a non-null contract to avoid invalid null puts.

**Do not confuse `@CachePut` with database writes:** `refresh` never calls `repository.save`. It only updates the **cached result**. Changing a product price requires a command service writing the source document via repository/Template while respecting CAS/transactions.

### 6.1. Can `@CachePut` Be Used on a Source-Write Method?

Yes, provided the method genuinely:

1. Executes a valid source mutation.
2. Returns the **exact cached value type** matching the agreed key.
3. Publishes the cached value only when transaction/commit state permits.

Conceptual example:

```java
@CachePut(cacheNames = "productCards",
          key = "#p0 + '::' + #p1")
public ProductCard updatePriceAndReturnCard(
        String tenantId, String sku, long newPriceCents) {
    // Load entity with CAS, verify permissions/state.
    // repository.save(...) to write source data.
    // Return ProductCard matching committed/publishable data.
    return updatedCard;
}
```

This is **pseudo-code**: `updatedCard` represents the business result, not a variable declared in an isolated snippet. In production—especially with transactions—a cache put executed before commit can expose uncommitted values or values from a rolled-back transaction. Use a transaction-aware manager or a post-commit invalidation/refresh design matching your contract; never assume the annotation alone guarantees atomicity.

### 6.2. Using `#result` in `@CachePut` Keys

A DTO-producing method may need a cache key derived from its return value (such as a server-assigned ID). `@CachePut` permits `#result` in appropriate SpEL positions:

```java
@CachePut(
    cacheNames = "productCards",
    key = "#result.tenantId() + '::' + #result.sku()",
    unless = "#result == null")
public TenantProductCard recalculate(String requestId) {
    // Return DTO with verified tenantId and sku.
    return calculateSourceReadModel(requestId);
}
```

Here `TenantProductCard` is a hypothetical DTO with `tenantId()`/`sku()` accessors and `calculateSourceReadModel` is an application helper. Only use this pattern when the returned result has a stable, non-null key and access rights are enforced.

**Never reference `#result` to compute keys for `@Cacheable` before lookup**, as no result exists yet at lookup time.

## 7. `@CacheEvict`: Removing a Cached Copy After Source Changes

Stale cached entries must be removed when source data changes and staleness policies forbid continuing to serve old values.

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class ProductPriceWriter {

    private final ProductRepository repository;

    public ProductPriceWriter(ProductRepository repository) {
        this.repository = repository;
    }

    @CacheEvict(
            cacheNames = "productCards",
            key = "#p0 + '::' + #p1")
    public void updatePrice(
            String tenantId, String sku, long newPriceCents) {

        if (newPriceCents < 0) {
            throw new IllegalArgumentException(
                    "Price cannot be negative");
        }

        ProductDocument current = repository
                .findById(ProductIds.documentId(tenantId, sku))
                .orElseThrow(NoSuchElementException::new);

        if (!tenantId.equals(current.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        current.setPriceCents(newPriceCents);
        repository.save(current);
    }
}
```

When invoked **through the Spring bean proxy**, the method saves the source document. With `beforeInvocation=false` (the default), eviction occurs after the method completes normally.

- If `repository.save` fails and throws an exception, post-invocation eviction does not execute.
- If the save succeeds but eviction fails, the source has changed while the cache remains stale. Add logs, metrics, and retry/reconciliation per SLA.
- If another process (SDK call, batch job, secondary service) modifies the same source outside this service, annotations do not automatically notice the change.
- If the use case uses multi-document transactions, method completion **does not mean commit succeeded**; see the transaction synchronization section.

### 7.1. `beforeInvocation`: Before vs. After Differences

```java
// Default: evict after method succeeds.
@CacheEvict(cacheNames = "productCards",
            key = "#p0 + '::' + #p1")
public void updatePrice(String tenantId, String sku, long price) {
    // Source mutation.
}

// Exception: evict before method runs, even if method fails later.
@CacheEvict(cacheNames = "productCards",
            key = "#p0 + '::' + #p1",
            beforeInvocation = true)
public void forceInvalidateBeforeRefresh(
        String tenantId, String sku) {
    // Another operation whose outcome does not govern eviction.
}
```

*The two methods above represent separate scenarios; do not place pre-invocation eviction on price updates and assume data is always consistent.*

| Case | Default `beforeInvocation=false` | `beforeInvocation=true` |
| --- | --- | --- |
| Method succeeds | Evicts after method | Evicts before method |
| Method throws exception | **Does not evict** per after-invocation contract | **Already evicted** before exception occurred |
| Source data not yet committed | Method may have exited prior to commit | Risks readers reloading old data even earlier |
| Typical use case | Source update succeeds, then drop cache | Mandatory cache clearing before an outcome-independent step |

Pre-invocation eviction occasionally fits a "reset cache then reload" job, but can let concurrent misses reload **old values** prior to transaction commit. It is not the default choice for source updates.

### 7.2. `allEntries`: Clearing the Entire Cache, Not Just One Key

```java
@CacheEvict(cacheNames = "categorySummary",
            allEntries = true)
public void invalidateAllCategorySummaries() {
    // Controlled administrative task.
}
```

`allEntries=true` evicts every entry in the specified cache name, ignoring `key`. This broad operation can drop hit ratios and induce cache stampedes.

With a Couchbase-backed cache, `clear()/invalidate()` may require an index to locate/delete entries. Never expose whole-cache eviction to public callers for a single-document change; prefer exact keys or well-designed dependency groups.

## 8. `@Caching` and `@CacheConfig`: When Multiple Cache Regions Are Involved

### 8.1. `@Caching` for Multiple Evictions with Distinct Keys

A price update might affect both the product card and the category summary. You can combine two evictions:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

@Caching(evict = {
    @CacheEvict(
        cacheNames = "productCards",
        key = "#p0 + '::' + #p1"),
    @CacheEvict(
        cacheNames = "categorySummary",
        key = "#p0 + '::' + #p2")
})
public void updateAndInvalidate(
        String tenantId,
        String sku,
        String categoryId,
        long priceCents) {
    // Validation, authorization, read source, and verify categoryId.
    // Perform price update via repository.save(...).
}
```

**Important:** `categoryId` must be derived/verified from the source document rather than trusting an arbitrary client-supplied string. If a product moves categories, both the **old and new categories** may need eviction. Handle that logic in the service layer or emit an event/outbox containing the affected keys instead of relying on unverified arguments.

You can combine multiple `@CachePut` or `@CacheEvict` entries via `@Caching`. However, do not mechanically mix `@Cacheable` and `@CachePut` on the same call; skipping on hit conflicts with always executing to put.

### 8.2. `@CacheConfig` for Class-Level Shared Configuration

```java
import org.springframework.cache.annotation.CacheConfig;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
@CacheConfig(cacheNames = "productCards")
public class ProductCardReadAdapter {

    @Cacheable(key = "#p0 + '::' + #p1")
    public ProductCard get(String tenantId, String sku) {
        // Read source and map to ProductCard.
        return loadAndMap(tenantId, sku);
    }
}
```

`@CacheConfig` shares cache names, key generators, cache managers, or cache resolvers across a class. It **does not automatically enable caching on every method**: each method still needs its own cache annotation.

*The class above is a sketch where `loadAndMap` is an application helper; the full lab uses `ProductCardReader` from Section 5.*

### 8.3. Avoid Key Collisions Across Cache Regions

`productCards[tenant-42::P1001]` and `categorySummary[tenant-42::keyboards]` belong to distinct caches; the provider must prefix cache names or manage separate keyspaces properly. Never store full source entities directly as cache entries and treat them as read models: converters, schemas, metadata, and update contracts of entities differ from DTO payloads.

## 9. Key Consistency: One Convention Across Read, Put, and Evict

Because the three annotations act at different stages, key generation must match **identically**:

```text
@Cacheable productCards -> key = tenantId :: sku
@CachePut  productCards -> key = tenantId :: sku
@CacheEvict productCards -> key = tenantId :: sku
```

If the reader uses `tenant-42::P1001` while the writer evicts `P1001`, eviction **will not remove** the entry served to readers.

Checklist for key design:

1. **Tenant from security context:** identical SKUs across two tenants must yield separate keys.
2. **All inputs affecting the output:** locale, currency, role, feature flags, version.
3. **Canonicalization:** eliminate ambiguity when keys contain delimiters or Unicode characters.
4. **Namespaces:** cache names/prefixes separate `productCards` from `categorySummary`.
5. **No secrets in keys:** tokens, passwords, and private addresses should not appear in keys or logs.
6. **Avoid mutable objects:** default keys built from objects whose `hashCode`/`equals` mutate cannot be looked up reliably later.
7. **Migration path:** if key formats or DTO schemas change across deployments, plan versioned namespaces and TTLs so new code does not fail decoding old entries.

### 9.1. `KeyGenerator` to Reuse Logic Across Methods

When multiple services share one rule, define a `KeyGenerator` bean. Simple illustration of bean declaration:

```java
import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CatalogKeyConfiguration {

    @Bean("productCardKey")
    KeyGenerator productCardKey() {
        return (target, method, args) -> {
            if (args.length < 2
                    || !(args[0] instanceof String)
                    || !(args[1] instanceof String)) {
                throw new IllegalArgumentException(
                        "String tenantId and sku are required");
            }
            String tenant = (String) args[0];
            String sku = (String) args[1];

            if (tenant.isBlank() || sku.isBlank()) {
                throw new IllegalArgumentException(
                        "tenantId/sku is blank");
            }
            return tenant + "::" + sku;
        };
    }
}
```

Usage:

```java
@Cacheable(cacheNames = "productCards",
           keyGenerator = "productCardKey")
public ProductCard getCard(String tenantId, String sku) {
    // ...
    return card;
}
```

This demonstrates **shared key generation**; production implementations should add canonicalization and delimiter escaping. `key` and `keyGenerator` are mutually exclusive; never specify both on one annotation.

## 10. TTL, Expiry, and Acceptable Staleness Windows

Cache entries expire independently from source documents. In a Couchbase-backed Spring Cache, `CouchbaseCacheConfiguration.entryExpiry(Duration)` sets cache entry TTL.

```text
12:00:00 ProductDocument.priceCents = 159900
12:00:10 @Cacheable miss -> ProductCard(159900), 5-minute TTL
12:01:00 Admin updates source price to 149900
12:01:01 Without eviction, cache hit may return 159900
12:01:02 After eviction, next miss reads the new price
12:05:10 Without eviction, stale cache entry TTL expires
```

Key implications:

- A 5-minute TTL bounds how long an entry survives **from the time it is put**, rather than guaranteeing every client sees mutations as an exact snapshot within 5 minutes.
- If the source changes while a cache miss is in flight, a stale entry can still be put back after an eviction.
- `@Document(expiry)`/`withExpiry` on source entities is distinct from cache entry TTL.
- `Duration.ZERO` in cache expiry config may mean non-expiring per Javadoc, though bucket/collection `maxExpiry` rules still apply.
- Never rely on caches for final checkout pricing, balances, or inventory at commit time when business rules require the latest state.

### 10.1. Why Couchbase Caching May Not Speed Up Simple KV Reads

When the source read is just a single small-document `findById` KV call, a cache hit on Couchbase is also a KV call to another entry—plus serialization and invalidation overhead.

Couchbase-backed caching pays off more for **aggregated read models**, expensive SQL++ queries, data shared across multiple app instances, or external service calls. Measure p50/p95/p99 latencies and hit ratios before caching simple CRUD endpoints.

## 11. Concurrency Issues: Concurrent Updates, Evictions, and Cache Misses

Consider cache-aside:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant B as Writer B
    participant D as Couchbase source
    participant C as Spring Cache
    A->>C: get(key)
    C-->>A: MISS
    A->>D: findById
    D-->>A: Old price 159900
    B->>D: save new price 149900
    D-->>B: Write succeeded
    B->>C: evict(key)
    A->>C: put old price 159900
    C-->>A: Done
```

Result: an in-flight cache miss loaded the old copy **after the writer evicted**, making the cache stale again.

**This can happen even with post-commit eviction enabled.** `@Cacheable` and `@CacheEvict` do not guarantee linearizability across independent reads and writes. Options to mitigate the risk:

- Cache DTOs that tolerate bounded staleness.
- Shorten TTLs, use event-driven invalidation after mutations, and monitor delivery failures.
- Embed source versions in payloads/keys and verify versions when the use case requires.
- Apply single-flight/locking at an appropriate scope when source load is heavy.
- **Avoid caching** data that must be verified as latest at business decision time.

### 11.1. Does `@Cacheable(sync = true)` Solve Everything?

`@Cacheable(sync = true)` asks the provider to synchronize recomputation for a key when multiple threads miss simultaneously within a supported scope. However, it **does not act as a distributed lock** across multiple JVMs/instances or form a transaction with Couchbase source writes.

It also carries restrictions when combined with multiple cache names, `unless`, and other Spring Framework options. Example:

```java
@Cacheable(cacheNames = "categorySummary",
           key = "#p0 + '::' + #p1",
           sync = true)
public CategorySummary loadSummary(
        String tenantId, String categoryId) {
    // Expensive SQL++ query, mapped to CategorySummary.
    return calculateSummary(tenantId, categoryId);
}
```

`CategorySummary`/`calculateSummary` are hypothetical read models/helpers. To prevent stampedes **across multiple instances**, check provider capabilities, benchmark under load, and add dedicated coordination. Do not combine `sync=true` with `unless` in unsupported configurations.

## 12. Transaction-Aware Caches and Commit Timing

A method modifying multiple documents may use Couchbase Transactions. In that case, reaching the end of the method body does not mean the transaction has committed yet. You can configure a transaction-aware cache manager:

```java
return CouchbaseCacheManager.builder(scopedFactory)
        .withCacheConfiguration("productCards", config)
        .transactionAware()
        .build();
```

Meaning: eligible puts/evicts are synchronized by Spring Cache with an active Spring transaction, typically executing upon successful commit rather than prematurely.

**Still, this is not a unified distributed transaction between source and cache.** Scenarios remain:

- Post-commit eviction can fail after the source already changed.
- An older in-flight cache miss can put a stale value after eviction.
- Another writer can modify the document outside the annotated path.
- A cache provider option may lack support, or no active transaction manager/transaction exists at runtime.
- An HTTP timeout leaves the caller uncertain whether mutation/commit completed.

### 12.1. Illustrating a Transactional Boundary

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.transaction.annotation.Transactional;

@Transactional
@CacheEvict(cacheNames = "productCards",
            key = "#p0 + '::' + #p1")
public void updateProductAndAudit(
        String tenantId, String sku, long price) {
    // Inside a configured Spring-managed Couchbase transaction:
    //   1) Read/update ProductDocument via supported operations/repository.
    //   2) Insert AuditDocument in the same transaction context.
    //   3) Return/throw; the manager handles commit/rollback.
}
```

This is a boundary sketch. Configure an appropriate `CouchbaseTransactionManager`/transaction support and verify that **every mutation** actually participates in the transaction. Never call raw `collection.upsert` outside the transaction context assuming `@Transactional` covers it.

**Critical for Spring AOP:** Calling a `@Transactional` or `@CacheEvict` method via `this.method(...)` in the same bean can bypass proxy advice. Place clear boundaries on public service beans invoked by external callers through the proxy.

## 13. Spring AOP, Self-Invocation, and Non-Executing Annotations

Under standard Spring proxy mode, caching only activates when calls enter **through the bean proxy**. Self-invocation bypasses the proxy:

```java
@Service
public class IncorrectService {

    public ProductCard outer(String tenantId, String sku) {
        // Self-invocation: bypasses caching advice on getCard.
        return getCard(tenantId, sku);
    }

    @Cacheable(cacheNames = "productCards",
               key = "#p0 + '::' + #p1")
    public ProductCard getCard(String tenantId, String sku) {
        return loadAndMap(tenantId, sku);
    }
}
```

`loadAndMap` is an assumed helper. Calling `outer` on the bean runs `this.getCard`, executing the method body every time. The standard fix is extracting the reader into a **separate bean** `ProductCardReader` and invoking it from the facade via dependency injection.

Checklist when caching appears inactive:

1. Is `@EnableCaching` present in the active context?
2. Was the bean created by Spring rather than instantiated with `new`?
3. Does the invocation pass through the Spring proxy?
4. Can the public method be advised? Are there `final`/visibility issues?
5. Does the cache name match the configured `CacheManager`?
6. Is `condition` evaluating to false, or `unless` blocking puts?
7. Are keys consistent across invocations?
8. Is TTL so short that every call misses?
9. Are multiple cache managers or cache resolvers picking the wrong one?
10. For reactive APIs, have you verified framework and provider version compatibility?

## 14. Reactive Caching and Behavioral Limits

The `SPRING_DATA_COUCHBASE` module can use `ReactiveCouchbaseOperations`/reactive repositories. Direct entity reads look like:

```java
import reactor.core.publisher.Mono;

public Mono<ProductDocument> loadSourceReactive(String id) {
    return reactiveOperations.findById(ProductDocument.class)
            .one(id);
}
```

`reactiveOperations` is assumed to be an injected `ReactiveCouchbaseOperations` bean.

Modern Spring Framework releases provide support for caching annotations on methods returning `CompletableFuture`/`Mono`/`Flux` under certain conditions. However:

- Verify cache provider compatibility with async/reactive caching for your **specific version**.
- Do not assume caching a `Flux` behaves like caching a single DTO; some integrations materialize the entire stream, consuming memory.
- Cache hits skip the source pipeline, meaning validation/authorization inside the pipeline can also be skipped. Place guards at a boundary that cache hits cannot bypass.
- `Mono.timeout(...)`/cancellation does not roll back an already-dispatched Couchbase mutation.
- Never call `block()` on a WebFlux event loop to force caching into blocking mode.
- Never call `subscribe()` inside a service and return the publisher, causing double execution.

If the provider does not meet your reactive caching needs, implement caching explicitly via an adapter at the application layer, or restrict annotation caching to synchronous read models where appropriate.

## 15. Null Values, `Optional`, and Negative Caching

A method may return `Optional<ProductCard>` or null when the source record is absent:

```java
@Cacheable(cacheNames = "productCards",
           key = "#p0 + '::' + #p1",
           unless = "#result == null")
public java.util.Optional<ProductCard> findOptional(
        String tenantId, String sku) {
    // Return Optional.empty() when not found.
    return findFromSource(tenantId, sku);
}
```

In Spring Cache, `Optional` follows special unwrapping rules: `#result` typically refers to the unwrapped value rather than the `Optional` wrapper. When empty, `#result` evaluates to null, so `unless = "#result == null"` avoids caching absent entries.

**Negative caching** (caching 404/not-found results) can shield the source from repeated lookups for missing IDs, at the risk that newly created documents appear missing until the negative cache expires. When negative caching is required:

- Use an explicit status wrapper type and a short TTL.
- Evict the key when creating the document.
- Never cache unauthorized responses (401/403) for reuse across users.
- Ensure keys isolate tenant/permissions and validation runs outside cache hits.
- Never confuse `Cache.put(key, null)` with `Cache.evict(key)`.

When `disableCachingNullValues()` is set, attempting to put null can raise an error instead of deleting an existing entry; verify exact behavior in your provider/Javadoc.

## 16. Error Handling and Observability

Spring Cache can raise errors across three operations: **get**, **put**, and **evict**. Design failure policies per objective:

| Error | Impact | Handling Strategy to Consider |
| --- | --- | --- |
| Cache GET timeout | Cannot retrieve copy; source may still be healthy | Fail open to source if business allows, emit metrics |
| Cache PUT failure after source read | Request can still return valid DTO; next request misses | Log/metric without losing source data |
| Cache EVICT failure after source update | Risk of continuing to serve stale cache | Alert, retry/reconcile, cap TTL, possibly fail closed |
| Mismatched cache name/key | Wrong eviction or perpetual misses | Test key parity between reader and writer |
| Cached DTO fails decoding after deploy | Schema/transcoder changed | Versioned cache names/keys, TTL, or migration |
| Source query missing index | Misses degrade into slow SQL++ scans | Optimize indexes instead of masking with long timeouts |
| CAS conflict on source update | Writer used stale entity/version | Reload source, re-check rules, bounded retry or 409 |
| Overly broad evict-all | Mass misses spike source load | Prefer per-key or grouped invalidation |
| Cross-tenant cache hit | Data leak | Halt serving, fix auth/key, run security incident response |

Use `CacheErrorHandler` to handle cache exceptions cleanly at the Spring layer; never convert every exception into `null` and confuse a cache failure with a missing product.

Metrics to monitor: hit/miss counts per cache name, cache get/put/evict latency, eviction failures, TTLs, data age, observed staleness rate, entry payload sizes, source query rate on misses, endpoint p95/p99, and Couchbase KV traffic.

### 16.1. Cache Is Not a Source of Truth for Critical Decisions

Questions like "is enough stock available?", "what is the final price to charge?", or "is a refund allowed?" must be verified against the source document using appropriate CAS/transactions. `@Cacheable` does not confer optimistic locking, durability, or scan consistency on a cache hit.

## 17. Integration Testing and Acceptance Criteria

A unit test mocking `ProductRepository` is not enough to prove a Couchbase-backed cache works. Test the **Spring proxy**, **real `CacheManager`**, **real collection**, and **Couchbase source** in an isolated test environment.

### 17.1. End-to-End Scenario

Setup:

```text
Bucket: appdata
Scope: catalog, Collection: products
Scope: cache,   Collection: entries

Source:
ID = product::tenant-42::P1001
priceCents = 159900
```

| Test | Action | Expected Result |
| --- | --- | --- |
| Activation | Inspect `@EnableCaching` and `CacheManager` class | Provider is Couchbase |
| Miss | First call to `ProductCardReader.getCard(A, P1)` via bean | Reads source and caches result |
| Hit | Second call with same arguments | Skips method body/source read |
| Different tenant | Call `getCard(B, P1)` | Does not receive A's data |
| CachePut | Call `ProductCardRefresher.refresh(A, P1)` | Method still reads source, cache entry replaced |
| CacheEvict | Update via `ProductPriceWriter.updatePrice(A, P1, ...)` | Source updated, card key evicted |
| Reload | Call `getCard` after eviction | Loads updated price |
| Update failure | Trigger `OptimisticLockingFailureException`/validation error | Does not evict under default after-invocation |
| `beforeInvocation` | Run test-cache method that throws intentionally | Eviction occurred before exception |
| `allEntries` | Run only against test cache collection | All entries for cache name removed; may need index |
| TTL | Configure short cache TTL while source does not expire | Cache misses after TTL; source intact |
| Self-invocation | Call annotated method via `this` | Advice may be bypassed |
| Multi-instance | Two apps share the cache keyspace | Entries shared, still enforce version/authorization |
| In-flight stale | Coordinate overlapping stale read and eviction | Observe stale put race after eviction |

### 17.2. Test Verifying the Selected `CacheManager`

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.CacheManager;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;

@SpringBootTest
class ProductCacheConfigurationTest {

    @Autowired
    CacheManager cacheManager;

    @Test
    void usesCouchbaseCacheManager() {
        assertThat(cacheManager)
                .isInstanceOf(CouchbaseCacheManager.class);

        assertThat(cacheManager.getCache("productCards"))
                .isNotNull();
    }
}
```

This test requires a Spring context with an active Couchbase connection. Use Testcontainers or a dedicated test cluster with pre-created fixtures; never run full-cache wipe tests in production.

### 17.3. Test Measuring Invocation Count Through the Bean

You can spy on the repository or increment a test-only counter inside the method body:

```java
// Test pseudo-code: caller uses the Spring bean, not a new service instance.
var first = reader.getCard("tenant-42", "P1001");
var second = reader.getCard("tenant-42", "P1001");

assert first.equals(second);
// Verify repository was called only once (cache miss then hit).
// Call refresher.refresh(...): repository is called once more.
// Call writer.updatePrice(...), then reader.getCard(...):
// verify a new cache miss and the updated returned price.
```

Never construct `new ProductCardReader(repository)` and conclude caching does not work. An object instantiated with `new` bypasses the Spring proxy.

## 18. Production Readiness Checklist

- [ ] Clearly separate source of truth from recomputable DTOs; never treat cache as the sole store for business data.
- [ ] `@EnableCaching` is enabled and `CacheManager` is verified to be Couchbase-backed.
- [ ] Dedicated cache keyspace or safe namespace/prefix rules exist; collections are pre-created with least-privilege RBAC.
- [ ] Every cache key includes the authenticated tenant and all parameters influencing output.
- [ ] Authorization runs **before** cache hits, not only inside `@Cacheable` method bodies.
- [ ] `@Cacheable` is used for reads; `@CachePut` for explicit refreshes; `@CacheEvict` to drop entries on source changes.
- [ ] Reader, refresher, and writer generate **identical** cache keys, verified with real data.
- [ ] `condition`/`unless` are placed with accurate timing; never reference `#result` before invocation.
- [ ] Post-invocation eviction is the default; `beforeInvocation=true` is used only deliberately.
- [ ] `allEntries=true` usage is strictly reviewed; index/permission/cost impact of clearing is verified.
- [ ] Cache TTL is independent of source document TTL; acceptable staleness window is defined per use case.
- [ ] Cache put/evict and transaction commit contracts are explicit; atomicity is never assumed without proof.
- [ ] External source writers (SDK/batch/other apps) participate in an invalidation strategy.
- [ ] `sync=true` is not treated as a cluster-wide distributed lock; multi-instance stampedes are tested.
- [ ] Metrics exist for hits/misses, staleness, provider errors, latency, and recovery after schema changes.

## 19. Hands-On Lab

Use test buckets/scopes/collections only. Start from `ProductDocument`/`ProductCard` and the services above.

1. **Enable caching:** Add dependencies, `@EnableCaching`, and a Couchbase-backed cache manager. Verify cache `productCards` has a 30-second TTL in the test environment.
2. **Miss/hit:** Insert `product::tenant-42::P1001` and call the reader twice through the Spring bean. Prove the second call does not read the source.
3. **`condition`:** Add a `condition` bypassing cache for an internal test tenant. Verify neither lookup nor put runs when the condition is false.
4. **`unless`:** Avoid caching `ProductCard` instances with price 0. Re-invoke the method to observe source loads every time; evaluate whether business logic should cache zero-price results.
5. **`CachePut`:** Modify the source through a test path, then invoke the refresher; confirm the method executes even though the key is cached and the entry receives the new price.
6. **`CacheEvict`:** Update price through the writer; confirm the source document persists, the cache entry is deleted, and the next read observes the new price.
7. **Exception:** Force `updatePrice` to throw before saving; verify default post-invocation eviction does not run. Compare with a test method using `beforeInvocation=true`.
8. **`allEntries`:** On the test cache, clear all of `productCards`; compare latency and impact against single-key eviction. Never run in production.
9. **Multiple caches:** Add `categorySummary` and use `@Caching` to evict read models genuinely dependent on the modified product.
10. **Keys:** Test two tenants sharing an SKU, varying locales/currencies, and delimiters in SKUs. Build a canonical key generator if required.
11. **Proxy:** Call a `@Cacheable` method via `this` vs. via a separate bean. Explain the behavioral difference.
12. **Transactions:** Simulate a source write followed by rollback using the Couchbase transaction manager; compare transaction-aware vs. non-transaction-aware cache managers.
13. **Concurrency:** Coordinate two requests A/B as in Section 11 and observe stale cache repopulation. Pick a risk mitigation strategy.
14. **TTL:** Wait for the cache entry to expire and confirm the source entity still exists. Tune TTL to balance hit rate and staleness.
15. **Operations:** Record hit/miss metrics, cache get/put/evict errors, and p95/p99; compare the API with and without caching under the same workload.

### Self-Check Questions

1. On a `@Cacheable` hit, does the method body execute? What happens to authorization checks inside the body?
2. Does `@CachePut` automatically save the source document? If not, who is responsible?
3. Does `@CacheEvict` delete the source document or only the cache entry? If the source update fails, does default eviction run?
4. How do `condition` and `unless` differ in evaluation timing and access to `#result`?
5. Why should `@Cacheable` and `@CachePut` normally not be placed on the same method?
6. If the reader uses cache key `tenant::sku` while eviction uses `sku`, what happens?
7. Why is `beforeInvocation=true` risky when the source transaction has not yet committed?
8. Does `allEntries=true` use a key, and why must you watch index requirements and cache size in Couchbase?
9. How does `@CacheConfig` differ in role from `@Caching`?
10. Does `transactionAware()` make source writes and cache operations strictly atomic?
11. Why do `REQUEST_PLUS` or source document CAS values not automatically refresh a cache hit?
12. Is `@Cacheable(sync=true)` a distributed lock across all application instances?
13. If a cached DTO changes between two deployments, what safeguards should the application prepare?
14. In a WebFlux application, what must be verified before applying caching annotations to `Mono`/`Flux`?

## Official References

- [Spring Framework — Declarative annotation-based caching](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Framework — Cache abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html).
- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — CouchbaseCacheManager Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.html).
- [Spring Data Couchbase — CouchbaseCacheConfiguration Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Boot — Caching](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Spring Data Couchbase — Template operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Couchbase Java SDK — KV operations and expiry](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).

> **Limitations and versions:** This lesson covers Spring Cache annotation contracts and how Couchbase stores cache entries via `CouchbaseCacheManager`. Builder syntax, Boot configuration, reactive caching support, and transaction advice ordering depend on dependency versions; verify against your dependencies and run integration tests. This is the STEP 4 authoring output and does not replace specialized QA review (STEP 6) or production load testing.
