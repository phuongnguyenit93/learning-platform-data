# Distinguishing Document Persistence from the Spring Cache Abstraction

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **document persistence** in Couchbase from the method-level **Spring Cache abstraction**, even when both use Couchbase Server to store data.
2. Explain the roles of `@Document`, `CouchbaseRepository`, `CouchbaseOperations`/`CouchbaseTemplate`, `CacheManager`, and `@Cacheable` in an architecture with a primary data source and a cache.
3. Use `@EnableCaching`, `@Cacheable`, `@CachePut`, and `@CacheEvict` with an explicitly configured cache provider, avoiding confusion between a cache hit and reading a business document directly.
4. Design cache keys with namespaces and tenants, time-to-live (TTL), post-update invalidation, and stale data handling strategies.
5. Evaluate cost, consistency, CAS, the Query Service, secondary indexes, transactions, and cache limitations when multiple applications access data concurrently.
6. Implement a Spring Boot example with a Couchbase-backed Spring Cache, read/write business documents, and test scenarios for hits, misses, expiry, updates, errors, and multiple instances.

**Module scope:** `SPRING_DATA_COUCHBASE` builds the Couchbase access layer through document mapping, repositories, `CouchbaseTemplate`, and SQL++. The module also covers buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices. In the **Caching** chapter, this lesson establishes the conceptual foundation so you do not confuse **Couchbase as the database storing business documents** with **Spring Cache as an acceleration mechanism that may use Couchbase to store copies of results**.

> **Core principle:** Saving an entity with `repository.save(entity)` **does not automatically make it a cache entry**. Conversely, a result held by `@Cacheable` **does not automatically become reliable business data for updates, transactions, or CAS checks**.

## 1. Two Layers Can Share Couchbase Yet Have Different Contracts

Suppose an e-commerce system has a product `product::tenant-42::P1001`. The primary data is stored in the `catalog.products` collection:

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

The document ID `product::tenant-42::P1001` lives in Couchbase metadata. In a multi-tenant example, the ID includes the tenant so two tenants with the same SKU do not collide on document keys. The data in this document is the business **source of truth**: product updates, version checks, audit logging, and retention rules must rely on the persistence model.

Meanwhile, the catalog listing page only needs to return a small object:

```json
{
  "sku": "P1001",
  "displayName": "Mechanical keyboard",
  "priceCents": 159900
}
```

This read result can be **computed from the entity** and temporarily stored via Spring Cache. If you use `CouchbaseCacheManager`, the cached copy can also be stored in Couchbase, but under a **different namespace and lifecycle** from the product document.

| Criterion | Business Document Persistence | Spring Cache Abstraction |
| --- | --- | --- |
| Contract | Read/write business state of a document | Hold and reuse **method invocation results** |
| Typical APIs | `repository.save/findById`, `operations.insertById/findByQuery` | `@Cacheable`, `@CachePut`, `@CacheEvict`, `CacheManager` |
| Key | Document ID in bucket/scope/collection | Cache name + key generated from parameters/method |
| Data correctness | Must preserve invariants, CAS, transactions, retention | May miss, go stale, be evicted, or expire; must be reloadable |
| Data source | **Source of truth** or well-defined domain record | **Copy/recomputable** from the source of truth |
| TTL | Governed by business data lifecycle policy | Governed by how long cached results are allowed to be served |
| On data loss | Can be a severe business incident | Must generally be recomputable/fetchable from source |
| Consistency | Determined by KV/CAS/transaction/SQL++ consistency | Depends on TTL, invalidation, races, and cache provider |
| Provider | Couchbase Server via SDK/Spring Data | Can be Couchbase, Redis, Caffeine, in-memory cache, etc. |

**Note:** Couchbase can store documents with a TTL to act as a cache in an application sense. However, **only when data goes through Spring's `Cache`/`CacheManager` interface or configured cache annotations** does it belong to the Spring Cache abstraction. The two concepts can share the same storage technology without being the same programming layer.

### Architecture Visualization

```mermaid
flowchart TD
    A["HTTP / Application caller"] --> B["ProductReadService.getView(tenant, sku)"]
    B --> C["Spring Cache interceptor"]
    C --> D{"Does cache key exist?"}
    D -- "Hit" --> E["Return cached ProductView"]
    D -- "Miss" --> F["Execute actual method"]
    F --> G["CouchbaseRepository / Template"]
    G --> H["catalog.products<br/>Source-of-truth document"]
    F --> I["Map entity to ProductView"]
    I --> J["Store result in Spring Cache"]
    J --> K["cache_entries<br/>Cache value with expiry"]
    E --> L["Response"]
    J --> L
```

The diagram illustrates **cache-aside via an interceptor** at a conceptual level. On a hit, the body of a method annotated with `@Cacheable` may not run; on a miss, the method reads the data source, computes the result, and the provider stores the result under the key.

## 2. Document Persistence: Reading/Writing with Spring Data Couchbase

### 2.1. An Entity Is a Persistence Contract, Not a Cache Entry

Example product entity:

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
    private boolean active;

    @Version
    private Long version;

    public ProductDocument() {}

    public ProductDocument(
            String id, String tenantId, String sku,
            String name, long priceCents, boolean active) {
        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.name = name;
        this.priceCents = priceCents;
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

    public boolean isActive() { return active; }
    public void setActive(boolean value) { active = value; }

    public Long getVersion() { return version; }
}
```

- `@Document` marks the entity as mapped to a Couchbase document.
- `@Scope` and `@Collection` specify the default location within the configured bucket.
- `@Id` maps the document key without requiring a typical `id` field inside the JSON body.
- `@Version` holds CAS metadata so Spring Data's optimistic locking mechanism detects conflicts on supported writes.
- The other properties are **source data** that business logic can validate and update.

Example repository:

```java
package com.example.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
```

Reading by ID:

```java
ProductDocument product = repository
        .findById("product::tenant-42::P1001")
        .orElseThrow();
```

This call goes straight to the source KV document, whether or not the application has `@EnableCaching` enabled. **There is no automatic cache creation simply by declaring `@Document` or extending `CouchbaseRepository`.**

### 2.2. Templates Can Still Use TTL Without Being Spring Cache

Suppose a token should only be stored for 15 minutes:

```java
CheckoutToken stored = operations
        .insertById(CheckoutToken.class)
        .withExpiry(java.time.Duration.ofMinutes(15))
        .one(token);
```

In this example, `CheckoutToken` is a separate entity, `token` is a valid instance, and `operations` is an injected `CouchbaseOperations`. The `withExpiry` option sets the TTL **on the written document**. That does **not** mean any method is being cached via Spring Cache.

Similarly, `@Document(expiry = 900)` is a lifecycle policy on the mapped entity. Both ways of setting expiry use Couchbase Server's expiration feature, yet serve **different contracts** from a cache entry's TTL.

### 2.3. A Document ID Is Not a Cache Key

In the `catalog.products` collection, the document has ID `product::tenant-42::P1001`. A cache named `productById` with key `tenant-42:P1001` may produce a physical storage key with the cache name prefix, for example:

```text
productById::tenant-42:P1001
```

This is only illustrative; exact prefixing/serialization details depend on `CouchbaseCacheConfiguration` and the cache provider's converter. Do not rely on that format as a stable API or manually edit cache documents directly through the product repository.

Using a dedicated cache collection (such as `cache_entries`) makes observability, access control, and lifecycle management clearer than mixing cache entries with business documents in one collection.

## 3. The Spring Cache Abstraction Operates at the Method Level

Spring Framework provides `org.springframework.cache.Cache`, `CacheManager`, and caching annotations. It **does not mandate where the provider stores entries**; the provider can reside in the JVM, Redis, Couchbase, or elsewhere.

### 3.1. `@Cacheable`: When Cached, the Body Does Not Execute

```java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #sku")
public ProductView getView(String tenantId, String sku) {
    // Read the data source, map, and return the result.
}
```

When the interceptor is triggered by the Spring proxy:

1. Build the key from parameters.
2. Query the `productById` cache.
3. **Hit:** return the stored value; the method body is not executed.
4. **Miss:** invoke the method body, then store the result if configuration allows.

This does **not** guarantee the cached value is always up to date with the source document. A modified record can remain in the cache until its TTL expires or it is evicted.

### 3.2. `@CachePut`: The Method Always Runs and Updates the Cache

```java
@CachePut(cacheNames = "productById",
          key = "#tenantId + ':' + #sku")
public ProductView rebuildView(String tenantId, String sku) {
    return loadFromSourceAndMap(tenantId, sku);
}
```

`@CachePut` **always executes the method** and puts the result into the cache upon successful completion. It **does not automatically call `repository.save`** and does not persist source documents on its own. Therefore, if `rebuildView` only builds a computed DTO, it only refreshes the cached result.

### 3.3. `@CacheEvict`: Removes the Cached Copy, Not the Entity

```java
@CacheEvict(cacheNames = "productById",
            key = "#tenantId + ':' + #sku")
public void invalidateView(String tenantId, String sku) {
    // Illustrates triggering eviction only.
}
```

Evicting a cache key **does not delete** `product::tenant-42::P1001` from `catalog.products`. To delete the product document, you must issue a separate business operation such as `repository.deleteById(...)` or `operations.removeById(...)` along with authorization and business checks.

By default, `@CacheEvict` runs after the method completes normally. There is a `beforeInvocation = true` option, but evicting before knowing whether the mutation succeeded usually does not solve consistency issues. Choose eviction timing based on your transaction and cache manager setup.

### 3.4. Annotation Decision Table

| Annotation/API | Executes Method Body? | Which Data Changes? | Guarantees DB Commit? |
| --- | --- | --- | --- |
| `@Cacheable` | **No** on cache hit | Cache miss may write cached result | No |
| `@CachePut` | **Yes** | Writes/overwrites cached result | No |
| `@CacheEvict` | **Yes** (unless caller logic skips it) | Deletes cache entry by key, or allEntries if configured | No |
| `@Caching` | Follows component annotations | Combines multiple cache actions | No |
| `CacheManager.getCache(...).evict(key)` | Independent of method body | Evicts directly via provider | No |
| `repository.save(entity)` | Normal CRUD call | Business document | Only per database/transaction contract |

## 4. Enabling Spring Cache and Selecting the Actual Provider

To use cache annotations, you must enable cache infrastructure with `@EnableCaching` and select an appropriate `CacheManager`.

### 4.1. Spring Boot Auto-Configuring a Couchbase-Backed Cache

In a project with the proper Spring Cache and Spring Data Couchbase dependencies, Spring Boot can auto-configure `CouchbaseCacheManager`. Example configuration:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheSupportConfig {
}
```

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
    cache-names: productById,catalogSummary
    couchbase:
      expiration: 5m
```

On Spring Boot versions supporting these properties, `spring.cache.type: couchbase` explicitly specifies the provider; `spring.cache.cache-names` declares cache names, and `spring.cache.couchbase.expiration` sets the default expiration time for cache entries.

**Pay attention to:**

- You must include the required Spring Cache dependency (e.g., `spring-boot-starter-cache`) alongside Spring Data Couchbase.
- If the application has multiple providers or a custom `CacheManager`, verify the actual bean Spring uses. Simply having Couchbase as your data source **does not mean every cache annotation writes to Couchbase**.
- Exact property names and auto-configuration behavior can vary across Spring Boot branches; check against your project's version.
- Pre-create the corresponding bucket/scope/collection and grant permissions. Never hardcode real passwords in source code.

### 4.2. Configuring Per-Cache Settings Explicitly with `CouchbaseCacheManager`

When you need per-cache control over TTL and collections, you can declare the bean manually:

```java
package com.example.catalog;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CatalogCacheConfig {

    @Bean
    public CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var factory = operations.getCouchbaseClientFactory();

        CouchbaseCacheConfiguration productCache =
                CouchbaseCacheConfiguration.defaultCacheConfig()
                        .collection("cache_entries")
                        .entryExpiry(Duration.ofMinutes(5))
                        .disableCachingNullValues();

        CouchbaseCacheConfiguration summaryCache =
                CouchbaseCacheConfiguration.defaultCacheConfig()
                        .collection("cache_entries")
                        .entryExpiry(Duration.ofSeconds(30))
                        .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                .withCacheConfiguration("productById", productCache)
                .withCacheConfiguration("catalogSummary", summaryCache)
                .transactionAware()
                .build();
    }
}
```

**Pick one approach:** This bean configuration **replaces** Boot's default auto-configuration, rather than being an extra step run alongside a framework-created `CouchbaseCacheManager`. With a manually declared bean, ensure there are no duplicate cache managers with the same name or conflicting configurations.

- `CouchbaseCacheConfiguration.entryExpiry(Duration)` controls the **cache entry TTL**.
- `collection("cache_entries")` selects the collection for the cache within the bucket/scope managed by the client factory. It does not move `@Collection("products")` entities into the cache collection.
- `disableCachingNullValues()` prevents caching null; verify the contracts of cached methods that might return null.
- `transactionAware()` synchronizes **put/evict** operations with compatible Spring transactions, but **does not turn cache reads into transactional snapshots or make DB writes and cache writes a single atomic commit across both mechanisms**.
- Method names reflect modern Spring Data Couchbase Javadoc; verify your dependency version before running in production.

**Collection configuration precondition:** A factory is usually bound to one bucket and scope. If the cache lives in a different scope from the source data, use a factory/template configured with the proper scope or a dedicated writer setup. Do not assume `collection("cache_entries")` automatically switches to a new scope.

### 4.3. Choosing a Provider Is an Architectural Decision

You can use Couchbase to store both source data and cache data, but each cache hit then still requires **a KV round trip to Couchbase**; it is not like an in-process JVM RAM cache.

Couchbase-backed Spring Cache is useful when:

- You need a shared cache across multiple application instances.
- The original computation is expensive (e.g., multiple SQL++ queries, aggregations, or external API calls).
- You already operate a healthy Couchbase cluster that can absorb the additional cache load.

In-memory caches like Caffeine can provide lower latency within a single instance, but cached entries are not automatically shared across instances. In a system with both L1 and L2 caches, invalidation requires even clearer design. Do not pick a cache provider solely because the database uses the same technology.

## 5. Complete Example: Source Entity and Cached DTO

Continuing with `ProductDocument` and `ProductRepository`, let us define a **read model** for display rather than an entity to write back to the database:

```java
package com.example.catalog;

public record ProductView(
        String sku,
        String displayName,
        long priceCents) {
}
```

### 5.1. Read Service: Results Are Cached, Not the Source Entity

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductReadService {

    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "productById",
            key = "#tenantId + ':' + #sku",
            unless = "#result == null")
    public ProductView getView(String tenantId, String sku) {
        ProductDocument doc = repository
                .findById("product::" + tenantId + "::" + sku)
                .orElseThrow(() -> new NoSuchElementException(
                        "Product not found: " + sku));

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException(
                    "Not authorized to view product");
        }

        if (!doc.isActive()) {
            throw new NoSuchElementException(
                    "Product is not published");
        }

        return new ProductView(
                doc.getSku(),
                doc.getName(),
                doc.getPriceCents());
    }
}
```

Explanation:

1. The first call to `getView("tenant-42", "P1001")` misses; the method reads the source product document and builds `ProductView`.
2. Spring Cache stores the result under the chosen cache name and key.
3. Subsequent calls can return `ProductView` from the cache, **without re-running `repository.findById`**.
4. `unless = "#result == null"` prevents caching null results; this example throws an exception when not found, so missing data is not cached.
5. `ProductView` contains no CAS, document metadata, or internal fields. Do not use it to replace `ProductDocument` in update flows.

**Limitations to address before production:** In multi-tenant systems, key structure must be designed so keys cannot collide or let one caller infer another tenant's data. Simple colon-concatenated strings are only suitable when `tenantId` and `sku` are validated to follow a fixed format. For arbitrary inputs, use a canonical `KeyGenerator` or unambiguous encoding. Authorization must run **before accepting a cached value**; a cache hit skips the method body, so do not put authorization checks solely inside the body as in this simplified example. Your controller/filter/security layer must validate tenant and permissions before invoking the method, or separate the key and authorization wrapper.

### 5.2. Write Service: Update the Source Entity First, Then Invalidate the Cache

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductWriteService {

    private final ProductRepository repository;

    public ProductWriteService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    @CacheEvict(
            cacheNames = "productById",
            key = "#tenantId + ':' + #sku")
    public void updatePrice(
            String tenantId, String sku, long newPriceCents) {

        if (newPriceCents < 0) {
            throw new IllegalArgumentException(
                    "Invalid product price");
        }

        ProductDocument doc = repository
                .findById("product::" + tenantId + "::" + sku)
                .orElseThrow(() -> new NoSuchElementException(
                        "Product not found"));

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException(
                    "Cannot modify another tenant's product");
        }

        doc.setPriceCents(newPriceCents);
        repository.save(doc);
    }
}
```

Key distinctions:

- `repository.save(doc)` is the step that **persists the source document** and can use optimistic locking via `@Version`.
- `@CacheEvict` only invalidates a single `productById` copy by key; it **does not** save or delete the source document.
- If you want an "evict after commit" policy, you need a **properly configured Spring transaction manager**, and a cache manager that supports transaction synchronization (such as `transactionAware()`). Otherwise, cache annotations and transactions may execute at different times.
- Even with post-commit eviction, races remain with concurrent cache misses loading stale data and putting it into the cache. Measure the risk and choose TTL/versioning or another coordination approach when strict consistency is required.
- Updates from **other services** or directly via the SDK do not automatically trigger annotations on `ProductWriteService`. All write paths must share an invalidation strategy.

Do not rely solely on cached price or inventory values as the authoritative check to accept payment. Business-critical values must be validated against the source of truth at commit time.

### 5.3. An Alternative Path Using `@CachePut` Instead of Eviction

In some cases, a service already produces the accurate new DTO and wants to place it straight into the cache:

```java
@CachePut(cacheNames = "productById",
          key = "#tenantId + ':' + #sku")
public ProductView rebuildProductView(String tenantId, String sku) {
    // The method actually runs and reads the data source.
    return readFromSourceAndMap(tenantId, sku);
}
```

This snippet is a method outline inside a service that already defines `readFromSourceAndMap`, not a standalone Java class. `@CachePut` updates the cached value, but does not commit document changes. Use it only when you are certain the returned value is fresh, the cache key is accurate, and the transaction state permits publishing the result.

## 6. Cache Keys: Right Tenant, Right Parameters, Right Version

Cache lookup is a key comparison. If the key omits an input that determines the output, you can serve the wrong value to another caller.

Suppose a product has different prices depending on `tenantId` and `currency`:

```java
// WRONG: tenant and currency are not included in the cache key.
@Cacheable(cacheNames = "priceQuote", key = "#sku")
public PriceQuote quote(String tenantId, String sku, String currency) {
    // ...
}

// CONCEPTUALLY CORRECT: the key captures all inputs that affect the result.
@Cacheable(cacheNames = "priceQuote",
           key = "#tenantId + ':' + #sku + ':' + #currency")
public PriceQuote quote(String tenantId, String sku, String currency) {
    // ...
}
```

*Both methods share a signature only to contrast wrong vs. right approaches; do not place them side by side in the same class.*

Practical key design should account for:

- **Tenant:** eliminate cross-tenant cache hits; verify tenant authorization before reading the cache.
- **Parameters affecting output:** locale, currency, user permissions, feature flags, data version.
- **Namespace/cache name:** prevent cache collisions across methods and environments.
- **Data type separation:** `productById` cannot share a result schema with `catalogSummary`.
- **Key length:** long keys or keys containing sensitive data increase memory usage and risk leaking data in logs/metrics.
- **Serialization/converter:** custom key/object types need stable mappings rather than relying on `toString()`, which can change.

**Important:** On a cache hit, a cached value is returned **before entering the method body**. If authorization checks live solely inside the body, a cache hit can bypass them. Place authentication, tenant isolation, and cache-key policy at a boundary that the interceptor cannot skip.

## 7. Source Document TTL and Cache Entry TTL Are Not the Same

Couchbase supports expiration in document metadata. However, TTLs for these two kinds of data usually serve different purposes:

| Attribute | Source Document in `catalog.products` | Cache Entry in `cache_entries` |
| --- | --- | --- |
| Who decides? | Business retention/lifecycle policy | Cache staleness/performance policy |
| Example | Active products do not auto-expire | Expires after 5 minutes |
| Typical setting | `@Document(expiry)`, `withExpiry(Duration)`, SDK expiry | `CouchbaseCacheConfiguration.entryExpiry(Duration)` or Boot property |
| After expiration | Business document is gone/invalid; may affect functionality | Cache miss and reload/recompute from source |
| On `@CacheEvict` | No effect | Deletes the corresponding cache entry |
| On `repository.deleteById` | Deletes the source document | Cache entry **may still remain** unless evicted |

### 7.1. Stale Data During the TTL Window

Suppose the source price changes from 159900 to 149900 at 10:01. A cache entry was created at 10:00 with a 5-minute TTL. Without eviction, a read at 10:02 can still return 159900 until the cache entry expires.

**TTL is an approximate upper bound on a copy's lifetime, not a guarantee of immediately seeing new mutations.** Mutation frequency and staleness risk should determine the TTL value.

When a cache entry is deleted or expires, it does not remove the source document—unless you configured both into the same keyspace and accidentally created colliding keys, which is why separate namespaces/collections and access controls matter.

### 7.2. If the Cache Is Lost, the Application Must Be Able to Reload

If the entire `cache_entries` collection is flushed, entries expire, or the provider fails, business correctness must not depend on the cache. The application may run slower or temporarily error depending on fail-open/fail-closed design, but it **must not** lose the primary data source.

If a cache holds irreproducible data (a one-time payment token, a mandatory audit event), it is no longer a discardable cache copy. Store it in a business collection/document with appropriate durability, CAS, and backup policies.

## 8. Cache-Aside, Invalidation, and Key Race Conditions

Reading through Spring Cache usually follows *cache-aside*: hits serve the cached copy, misses query the source and write the copy.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service/Spring Cache
    participant K as Cache entry
    participant D as Source document
    C->>S: getView(key)
    S->>K: get(key)
    alt Cache hit
        K-->>S: Cached ProductView
    else Cache miss
        K-->>S: Not found
        S->>D: findById
        D-->>S: ProductDocument
        S->>K: put ProductView + TTL
    end
    S-->>C: ProductView
```

### 8.1. Updating the Source Without Evicting

```text
T1: cache(productById, P1001) = 159900
T2: update Couchbase document P1001 = 149900
T3: getView(P1001) hits cache, returns 159900
```

This is normal stale-cache behavior without invalidation. Spring Cache **does not automatically track all mutations to Couchbase** coming from repositories, the SDK, SQL++, or external systems.

Mitigation: unify writes through a service that performs eviction, or use events/outbox/CDC to publish invalidations when changes occur outside the app; keep TTLs reasonable to bound staleness if an invalidation notification is missed.

### 8.2. Evicting Before Commit or Before Write Completion

If you evict too early, a concurrent read request can miss and load the **old value** from the database before the transaction commits, then write it back to the cache. After the DB commits, the cache still holds the stale copy.

Using post-commit eviction (when supported by the framework and an active transaction context) reduces this risk, though it does not eliminate all races.

### 8.3. An In-Flight Cache Miss Can Write Stale Data After Eviction

```text
A: Cache miss, starts reading old price 159900
B: Updates DB to 149900, then evicts cache
A: Finishes reading stale version, puts 159900 into cache
C: Cache hit receives 159900 even though eviction already ran
```

This is why cache-aside + eviction does not provide linearizability. For data requiring strong consistency:

- Avoid caching critical decision data at commit time.
- Use versioned keys or embed a version in the payload and verify against the source when needed.
- Build event-driven invalidation/reloading or a dedicated synchronization strategy.
- Lower TTLs and accept bounded staleness if business requirements allow.

Never promise that "update + evict guarantees every request immediately after commit sees the new price" without a consistency design that enforces it.

### 8.4. Cache Stampede and `sync = true`

When a hot entry expires, many concurrent requests can miss simultaneously and execute expensive SQL++ queries. `@Cacheable(sync = true)` synchronizes value computation for a key within a provider that supports it, but **does not by default create a distributed lock across multiple JVMs or application instances**.

To prevent cluster-wide stampedes, check provider capabilities, bound concurrency, add TTL jitter, prewarm, or implement explicit single-flight coordination.

## 9. What Do CAS, Transactions, and Scan Consistency Actually Solve?

Caching problems often blur Couchbase's guarantees:

| Mechanism | What Does It Guarantee? | What Does It Not Guarantee? |
| --- | --- | --- |
| CAS / `@Version` | Detects conflicts when updating **one source document** by version | Cached results do not automatically disappear when CAS changes |
| Couchbase Transactions | Atomicity for a group of mutations participating in an eligible transaction | Spring Cache entries do not automatically participate in every business transaction |
| Durability | Replication/persistence acknowledgment level for mutations | Cache is always fresh and has the right key |
| TTL/expiry | Lifetime of a document/entry | Every reader immediately sees new values when the source changes |
| SQL++ `REQUEST_PLUS` | Query index catches up to mutations per consistency level | Cache hits do not bypass stale cached copies |
| `@CacheEvict` | Removes a cache entry by key | Modifying business documents or protecting CAS |

### 9.1. `@Version`/CAS Does Not Automatically Clear the Cache

If two workers update `ProductDocument` concurrently, Spring Data can reject a mutation with a stale CAS. That protects the source. Once another mutation succeeds, the cache can still hold the old result until evicted or expired.

CAS and cache invalidation must be treated as **separate responsibilities**. For balances, quotas, checkout prices, or inventory, validating against the source of truth within a transaction is mandatory; caches mainly serve UI views, recommendations, or data that tolerates staleness.

### 9.2. `REQUEST_PLUS` Only Affects Source Queries on a Cache Miss

Suppose the source comes from SQL++:

```java
var products = operations
        .findByQuery(ProductDocument.class)
        .withConsistency(
                com.couchbase.client.java.query.QueryScanConsistency.REQUEST_PLUS)
        .matching(query)
        .all();
```

`REQUEST_PLUS` makes the query wait for secondary indexes to catch up with mutations, but **only when the method actually executes**. On a Spring Cache hit, this query is skipped; the stale cached value is still returned. Neither `REQUEST_PLUS` nor `MAJORITY` automatically solves stale caches.

### 9.3. A Transaction-Aware Cache Is Not a Unified Transaction

`CouchbaseCacheManager.builder(factory).transactionAware()` coordinates puts/evicts with an active Spring transaction according to the provider's contract. Even when cache entries are stored in Couchbase:

- Do not assume a `cache.put` is a mutation inside the same Couchbase transaction context as `repository.save`.
- Errors can still occur when cache operations run after commit.
- Another process modifying the source or rewriting the cache concurrently can still cause staleness.
- If source data and cache must be strictly atomic, design appropriately and verify with integration tests; in many cases, simply not caching critical decisions is cleaner.

## 10. Cache Names, Collections, and Indexes: Operational Separation

Couchbase uses the hierarchy **bucket → scope → collection → document ID**. Spring Cache uses the logical hierarchy **cache name → cache key → cached value**. With `CouchbaseCacheManager`, the provider maps the latter onto the Couchbase keyspace.

One organizational layout:

```text
Bucket: appdata
├── Scope: catalog
│   ├── Collection: products          # Business document
│   └── Collection: cache_entries     # Spring Cache result
└── Scope: commerce
    └── Collection: orders            # Other business document
```

Separating a dedicated cache collection is helpful to:

- Avoid document ID and schema collisions between the two kinds of data.
- Grant separate RBAC permissions and monitor TTL/throughput independently.
- Manage temporary data easily without touching business documents.
- Separate backup/retention policies and migrations.

### 10.1. A Cache Name Does Not Automatically Create a Collection

`@Cacheable(cacheNames = "productById")` does not cause Couchbase to create a `productById` collection automatically. With `CouchbaseCacheConfiguration.collection("cache_entries")`, the cache name is a logical namespace while the physical collection is `cache_entries`. The collection must already exist and the user needs permissions on it.

If no collection is specified, the provider uses the default collection per the factory/provider configuration. In multi-bucket/multi-scope apps, verify the actual keyspace before running.

### 10.2. Evicting Individual Keys vs. Clearing an Entire Cache

When updating a single product, evicting **one key** is usually much safer than clearing all of `productById`. Clearing/invalidating all entries can run queries/key scans and require appropriate indexes; Spring Data Couchbase documentation notes cases where a primary index is needed to support `cache.clear()`/`cache.invalidate()`.

Do not expose arbitrary `cache.clear()` calls to end-user APIs. Clearing all entries can trigger cache stampedes and spike query/DB load.

### 10.3. Cache Entries Also Consume Cluster Resources

When the same cluster stores both source and cache data, cache writes/evictions/expiries add KV traffic, memory, replication, compaction, disk usage, and can impact SQL++ workloads. Therefore:

- Verify a sufficiently high hit ratio before increasing TTLs.
- Evaluate cached value sizes and total key counts.
- Do not cache entire large entities when consumers only need small DTOs.
- Monitor memory/quota pressure and expiry cleanup times.
- With an in-memory L1 cache, measure per-instance hit rates and design dedicated invalidation policies.

## 11. Nulls, Errors, and Missing Cache Entries

A cache miss can occur for several reasons:

- Never created.
- Entry TTL expired.
- Entry deleted by `@CacheEvict` or `Cache.evict`.
- Provider unreadable or connection failure.
- Key or cache name differs from the write path.

Never turn every cache error into "source document does not exist"; provider exceptions and cache misses are distinct cases.

### 11.1. Should You Cache Null / 404?

Caching non-existence (*negative caching*) can reduce load when the same missing ID is requested repeatedly. However, risks include:

- A newly created product may still return 404 if the negative cache has not expired.
- A null value carries no distinction between not found and not authorized.
- Cache keys must isolate tenants and permissions; never cache 403/401 results for arbitrary reuse.

If negative caching is needed, use a dedicated cache with a short TTL, an explicit status wrapper, and invalidation when documents are created. In the baseline example, `disableCachingNullValues()` and `unless = "#result == null"` prevent storing nulls.

### 11.2. What Should the Application Do When the Cache Errors?

Spring Cache provides the `CacheErrorHandler` hook to govern handling of certain cache get/put/evict failures. Choosing "fail open" (ignore cache error, read source) versus "fail closed" must be driven by business requirements.

- For a catalog page where absolute freshness is non-critical, falling back to the source when cache reads fail may be acceptable.
- For a price update, if cache eviction fails, log, retry with bounds, and/or alert, because readers may observe stale data.
- Never silently swallow cache update/evict errors without observability and recovery paths.
- Do not retry cache operations infinitely, which can blow HTTP deadlines or overload the cluster.

## 12. Spring AOP: Why Annotations Sometimes Do Not Run

In typical configurations, cache annotations are applied via Spring proxies/interceptors. Only **external calls passing through the proxy** trigger advice; calling an annotated method from another method on the **same instance** can bypass caching.

```java
@Service
public class CatalogFacade {

    public ProductView getAndLog(String tenantId, String sku) {
        // If this is a this.getView(...) call within the same bean,
        // @Cacheable on getView may be bypassed.
        return getView(tenantId, sku);
    }

    @Cacheable("productById")
    public ProductView getView(String tenantId, String sku) {
        // ...
    }
}
```

Common solution: place `@Cacheable` on a separate service bean and invoke that bean via dependency injection from the facade. Do not rely on ad-hoc internal proxy workarounds.

Also keep in mind:

- The method must be Spring-managed and properly proxied/advised.
- Annotations on private methods should not be expected to behave like public service methods.
- `@EnableCaching` must be enabled in the relevant application context.
- If multiple `CacheManager` beans exist, specify the target provider/cache manager when needed.
- With Kotlin/`final` classes or methods, proxy strategy and compiler plugin configuration can affect behavior; test thoroughly.
- When methods return `Mono`/`Flux`, reactive caching semantics depend on Spring Framework and provider versions. Do not assume `@Cacheable` on a publisher always caches the **post-subscription value** identically to synchronous methods; verify reactive caching documentation and test.

## 13. Performance: When Is Couchbase-Backed Caching Worth It?

If the data source is a single document with a known ID, `repository.findById(id)` is **one KV round trip to Couchbase**. If the cache also resides in Couchbase, a cache hit can still be **one KV round trip to the same cluster**. Thus, for small documents and fast KV reads, gains may be minimal—or even outweighed by serialization/eviction overhead and complexity.

Couchbase-backed Spring Cache is more valuable when caching:

- Aggregated results from multiple documents or CPU-heavy SQL++ queries.
- Results from high-latency external APIs.
- Frequently read, rarely changing configuration/read models shared across multiple app instances.
- Response DTOs produced after multi-step transformations, permission filtering, and complex calculations.

**Do not blindly cache**:

- Final checkout prices, balances/inventory at commit time, or CAS check conditions.
- Highly sensitive data lacking proper authorization and key isolation.
- Rapidly changing results that yield low hit rates and heavy invalidation traffic.
- Irreproducible values where eviction/expiry means true data loss.

### 13.1. Metrics to Measure

| Metric | Meaning |
| --- | --- |
| Cache hit ratio and miss ratio per cache name | How many reads avoided executing the method body |
| Hit/miss latency p50, p95, p99 | Real benefit compared to reading the source |
| `@CacheEvict` count and eviction error rate | Reliability of invalidation |
| TTL and observed data age | Staleness bounds relative to business requirements |
| Cached value size and key count | Resource footprint in Couchbase |
| Query latency/index load on misses | Whether the source access path is already optimized |
| Retries/cache stampedes | Load spike risk when entries expire |
| DB/CAS conflicts and transaction timeouts | Source data correctness during updates |

A sound experiment measures both **with cache** and **without cache**, under identical workloads and multiple application instances if deployed as a cluster. Do not generalize a synthetic benchmark to every system.

## 14. Hands-On Lab with Verification Criteria

Prepare a test Couchbase environment with bucket `appdata`, scope `catalog`, collections `products` and `cache_entries`; configure Spring Data Couchbase, Spring Cache, and `CouchbaseCacheManager`. Use test data only.

1. **Source of truth:** Insert `product::tenant-42::P1001` with price `159900` via the repository. Verify the key and JSON in `catalog.products`, with no corresponding cache entry prior to reading.
2. **Enable caching:** Add `@EnableCaching` and configure the `productById` cache with a 5-minute TTL pointing to collection `cache_entries`; confirm the active `CacheManager` bean is Couchbase-backed.
3. **Miss → hit:** Call `ProductReadService.getView("tenant-42", "P1001")` twice through the Spring bean. Confirm the first call runs the method/repository and the second skips the body.
4. **Cache is not persistence:** Call `CacheManager.getCache("productById").evict(key)` and verify the document `product::tenant-42::P1001` still exists.
5. **Source update:** Update the price via the repository through a path **without eviction**; observe the cached copy remains stale until TTL. Then use the service with `@CacheEvict` and verify the next read loads the updated price.
6. **Distinct TTLs:** Set a 10-second cache TTL in the test environment while keeping the source document non-expiring. After the TTL elapses, confirm a cache miss occurs while the source document remains readable.
7. **Tenants:** Add another tenant's product with the same SKU or test data matching your keyspace design; verify keys, authorization, and that tenant A's cached copy is never returned to tenant B.
8. **Transactions:** Intentionally trigger a rollback inside a `@Transactional` mutation. Compare eviction behavior with a `transactionAware()` cache manager; do not assume absolute atomicity.
9. **Races:** Simulate concurrent cache-miss and update threads; observe how a stale read can repopulate the cache after eviction, and evaluate mitigations.
10. **Multi-instance:** Run two application instances pointing to the same Couchbase cache collection. Confirm cache entries are shared and key-specific invalidation affects subsequent reads.
11. **AOP:** Compare self-invocation within the same bean against calling through a separate Spring bean; verify the difference in `@Cacheable` behavior.
12. **Performance:** Measure direct KV read speed, Couchbase cache hit speed, and cache miss with a SQL++ aggregation. Base conclusions strictly on observed measurements.
13. **Operational safety:** Test `cache.clear()` in the test collection; check permissions/indexes for your version and compare against per-key eviction.

### Self-Check Questions

- Why do `@Document` and `CouchbaseRepository` not mean methods are already `@Cacheable`?
- Does `@CacheEvict` delete the business document in `catalog.products`?
- Does using Couchbase for both source and cache guarantee a cache hit is faster than `findById`?
- How does `@CachePut` differ from `repository.save`?
- Who sets cache entry TTL vs. source entity TTL, and what are the consequences when each expires?
- Why do `@Version`/CAS and `REQUEST_PLUS` not automatically refresh Spring Cache?
- Does a cache hit execute validation inside the method body? Where should authorization be enforced?
- If an update succeeds but eviction fails, how should the system observe and handle it?
- What timing problem does `transactionAware()` address, and which races does it **not** solve?
- When multiple instances miss the same cache entry concurrently, is `@Cacheable(sync = true)` a distributed lock?
- Why should you prefer caching read DTOs over using projected entities to write back to the source?

## 15. Common Pitfalls and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating every document with expiry as Spring Cache | Misses interceptor/method-key role | Separate persistence APIs from `CacheManager` |
| Assuming `save(entity)` auto-evicts cached methods | Reading stale copies after updates | Shared invalidation strategy across all write paths |
| Calling `@CacheEvict` to delete a source document | Source document still exists | Use repository/Template for business deletion |
| Cache key only contains SKU when output varies by tenant | Cross-tenant data leak | Canonical key + pre-cache authorization |
| Checking permissions only inside `@Cacheable` body | Cache hits can skip checks | Place guards in proxy/filter or unskippable wrapper |
| Caching full entities and using them for updates | Stale CAS or missing fields on write | Cache read DTOs; load source with CAS for mutations |
| Assuming Couchbase starter means Couchbase is the active provider | App may be using another provider | Inspect the actual `CacheManager` and configure explicitly |
| Mixing cache and source in the same collection/IDs carelessly | Key collisions or accidental deletions | Dedicated namespaces and collections when appropriate |
| TTL too long for frequently changing data | Stale data | Align TTL with SLA + invalidation |
| TTL too short for expensive queries | Misses/stampedes, high load | Measure hit rate, prewarm, coordinate concurrency |
| Evicting before DB commit | Readers reload old data | Transaction-aware eviction and race testing |
| Trusting `transactionAware()` for atomic cache/DB | Stale data or post-commit errors remain | Design consistency levels; avoid caching critical data |
| Thinking `REQUEST_PLUS` applies on cache hits | Cache stays stale | Invalidation/TTL is independent of scan consistency |
| Calling annotated method via `this` | Cache advice can be bypassed | Call through a Spring bean/proxy |
| Catching and silencing all cache errors | Hard to detect staleness and eviction failures | Log/metric/retry per policy |
| Using `cache.clear()` in production to fix one key | Load spikes and broad failure impact | Evict the specific key; check indexes and permissions |

## Official References

- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html).
- [Spring Boot — Caching and the Couchbase provider](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Javadoc — CouchbaseCacheManager](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.html).
- [Javadoc — CouchbaseCacheManagerBuilder](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Javadoc — CouchbaseCacheConfiguration: collection, entryExpiry, null values](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Couchbase Java SDK — Document expiration and KV operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).

> **Verification scope:** This lesson illustrates common concepts and APIs of modern Spring Data Couchbase / Spring Boot. Verify configuration properties, builder syntax, null caching behavior, transaction synchronization, and reactive caching against your project's exact dependency versions. The Knowledge writing step (STEP 4) does not replace specialized Content QA (STEP 6) or integration testing under real load.
