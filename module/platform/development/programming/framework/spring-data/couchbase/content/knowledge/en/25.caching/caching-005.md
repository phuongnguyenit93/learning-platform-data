# Configuring Per-Cache Expiration Times

## Learning Objectives

After this lesson, you will be able to:

1. Explain **time to live (TTL)** for a Spring Cache entry, distinguishing it from business Couchbase document TTLs, Java object lifetimes, and KV/SQL++ operation timeouts.
2. Design distinct expiration policies for different read models: rarely changing reference data, catalog listings, aggregate summaries, and preview quotes.
3. Configure `CouchbaseCacheManager` with `CouchbaseCacheConfiguration.entryExpiry(Duration)` **per cache name**, while setting defaults via `cacheDefaults(...)` when dynamic caches are permitted.
4. Choose cleanly between two configuration paths: **Spring Boot auto-configuration + `CouchbaseCacheManagerBuilderCustomizer`** or **a manually declared `CouchbaseCacheManager` bean**.
5. Understand `Duration.ZERO`, bucket/collection-level `maxExpiry`, write-anchored TTL behavior, and fixed TTL vs. sliding expiration.
6. Combine TTL with `@Cacheable`, `@CachePut`, `@CacheEvict`, transaction-aware eviction, and tenant security policies without mistaking TTL for a consistency guarantee.
7. Test per-cache TTLs, verify cache misses after expiry, and recognize cache stampedes, stale caches, configuration mistakes, and operational metrics.

**Module context:** `SPRING_DATA_COUCHBASE` covers building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries—alongside bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive API choices. In the **Caching** chapter, we use the Spring Cache abstraction to store **copies of method results** in Couchbase. The lifetime of those copies is an independent policy and must not be conflated with source document retention.

> **Principle:** Cache expiration must match each result's **staleness tolerance, reload cost, and invalidation capability**. Assigning a single TTL to every cache merely for convenience is rarely optimal.

## 1. Why Does Each Cache Need a Different Expiration Time?

An e-commerce platform has four read models:

| Cache Name | Data | Initial Example TTL | Rationale |
| --- | --- | --- | --- |
| `catalog.product-card.v1` | Title, image, short description, list price for display | 5 minutes | Changes under control; can be evicted on update |
| `catalog.category-summary.v1` | Product counts and category stats from SQL++ | 45 seconds | Expensive aggregation, yet changes frequently |
| `pricing.preview-quote.v1` | **Indicative** price quote for UI display | 20 seconds | Shrinks staleness window; never used to decide final payment |
| `reference.country-codes.v1` | Country code list from a standardized source | 12 hours | Rarely changes; updated/invalidated when source version changes |

These values are **illustrative defaults for practice**, not universal standards. Finalize TTLs only after defining freshness SLAs, update frequencies, change responsiveness, query costs, and real hit/miss measurements.

**Especially important:** Even though `pricing.preview-quote.v1` lives only 20 seconds, never trust cached values as the authoritative checkout price. Payment flows must verify prices and promotions against the source of truth at decision time, using CAS or transactions as needed.

### 1.1. Diagram of Multiple Caches with Individual TTLs

```mermaid
flowchart TD
    A["Caller / Spring Cache proxy"] --> B["CouchbaseCacheManager"]
    B --> C["catalog.product-card.v1<br/>5-minute TTL"]
    B --> D["catalog.category-summary.v1<br/>45-second TTL"]
    B --> E["pricing.preview-quote.v1<br/>20-second TTL"]
    B --> F["reference.country-codes.v1<br/>12-hour TTL"]
    C --> G["appdata.cache.entries"]
    D --> G
    E --> G
    F --> G
    G --> H["Cache miss -> execute real method"]
    H --> I["Repository / Template / source service"]
```

**A single `CacheManager` can manage multiple caches with distinct `CouchbaseCacheConfiguration` instances.** Cache names separate logical cache regions; they can share one physical bucket/scope/collection when prefixes/keys avoid collisions, or use separate collections when operational goals require it.

## 2. Cache Entry TTL, Document Expiry, and Timeout Are Three Distinct Concepts

| Concept | Where Is It Set? | Unit and Meaning | On Expiration |
| --- | --- | --- | --- |
| **Spring Cache entry TTL** | `CouchbaseCacheConfiguration.entryExpiry(Duration)` | Retention window for a **cached method-result copy** | Cache miss; method may re-execute |
| **Business document expiry** | `@Document(expiry...)`, `withExpiry(...)`, SDK `expiry(...)` | Lifecycle of **source data** | Document is no longer readable as active data |
| **KV/SQL++ timeout** | SDK timeout, Template/SDK query options, request deadline | How long the caller waits for an operation | Caller receives a timeout; mutation outcome may be ambiguous |
| **Transaction lifetime** | Spring transaction manager / Couchbase Transactions | Coordination window across mutations | Commit, rollback, or ambiguous outcome |
| **Cache key version** | Naming/key convention | Schema or caching algorithm version | Not a TTL timer |

Example:

```text
Source:
  appdata.catalog.products
  product::tenant-42::P1001
  -> no expiry set on active products

Cache:
  appdata.cache.entries
  catalog.product-card.v1::tenant-42::P1001
  -> TTL = 5 minutes

Request:
  GET /catalog/products/P1001
  -> HTTP request deadline = 2 seconds
```

After 5 minutes, only the **cache entry** expires; the product document does not disappear. A 2-second request timeout does not make the cache entry expire in 2 seconds. Once the cache expires, the source data may still exist or may have been modified/deleted per business logic.

### 2.1. Cache Entries Are Stored as Real Couchbase Documents

`CouchbaseCacheManager` stores entries in Couchbase. Expiration is enforced by Couchbase Server's document expiration mechanism—not a Java `ScheduledExecutor` scanning the entire cache every second. The exact moment an entry stops being returned depends on the TTL and server expiration behavior; never promise millisecond-exact disappearance.

### 2.2. TTL Is Not a CAS or Transaction Protection Mechanism

- `@Version`/CAS prevents conflicting overwrites on source documents; it does not refresh caches.
- KV mutation durability determines write acknowledgment guarantees; it does not remove stale cache entries.
- SQL++ `REQUEST_PLUS` forces queries to wait for indexes to catch up, yet **does not run** when `@Cacheable` hits.
- Transactions coordinate participating mutations under their contract; they do not turn arbitrary cache entries into transactional snapshots.

Expiration policies must be combined with invalidation and source verification whenever strong consistency is required.

## 3. What Components Does Spring Cache Need with Couchbase?

To apply per-cache-name TTLs, both **Spring Cache infrastructure** and an active **Couchbase provider** must be present.

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

`spring-boot-starter-web` is only needed for REST examples; caching works in services and background jobs without Spring MVC.

Enabling caching:

```java
package com.example.catalog;

import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableCaching
public class CacheEnablementConfiguration {
}
```

Base connection configuration:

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

Deployment prerequisites:

1. Couchbase Server has bucket `appdata`; scopes `catalog`/`cache` and collections `products`/`entries` are provisioned via migration/admin workflows.
2. The application account has appropriate KV permissions on those collections; source SQL++ queries have matching secondary indexes.
3. `@EnableCaching` resides in the application context scanning the cached Spring services.
4. The active `CacheManager` bean is `CouchbaseCacheManager`, not accidentally an in-memory `ConcurrentMapCacheManager`.
5. Cached DTOs have transcoders/serialization compatible with your dependency versions and can be recomputed from the source.
6. Never hardcode real passwords in source code; use secrets/environment variables. Never call `Cluster.connect()` per request.

### 3.1. Enabling Annotations vs. Selecting the Backend

`@EnableCaching` lets Spring proxies apply `@Cacheable`/`@CachePut`/`@CacheEvict`. It **does not enforce Couchbase as the backend**. When multiple cache libraries are on the classpath, Spring Boot may pick an unexpected provider or manager.

Always verify the active `CacheManager` before testing TTLs; otherwise `@Cacheable` may hit an in-memory cache **lacking the TTL you thought you configured**.

## 4. Option A: Spring Boot Auto-Configuration and Default TTL

Spring Boot supports `spring.cache.couchbase.expiration` to set a **default expiration** for the Couchbase cache manager. Example:

```yaml
spring:
  cache:
    type: couchbase
    cache-names: catalog.product-card.v1,catalog.category-summary.v1,pricing.preview-quote.v1,reference.country-codes.v1
    couchbase:
      expiration: 5m
```

Meaning:

- `spring.cache.type: couchbase` selects Couchbase when auto-configuration conditions pass.
- `spring.cache.cache-names` declares logical cache names to initialize.
- `spring.cache.couchbase.expiration: 5m` is a **shared default**, not a per-cache syntax—properties like `spring.cache.couchbase.productCards.expiration` do not work out of the box.
- This configuration does not auto-create buckets/scopes/collections; physical keyspaces must already exist.

With four caches needing distinct TTLs, do not stop at shared YAML defaults. Register a **builder customizer** or a **manual `CacheManager`**, as shown in the next two sections.

### 4.1. What Happens Without Overrides?

If every cache shares a 5-minute default TTL, preview quotes stay cached for 5 minutes instead of 20 seconds, while country codes reload far too often—raising staleness or source load unnecessarily.

Before configuring per-cache expirations, finalize cache names identically with your annotations; a typo silently prevents your custom TTL policy from applying.

## 5. Option A Extended: `CouchbaseCacheManagerBuilderCustomizer`

Spring Boot documents `CouchbaseCacheManagerBuilderCustomizer` for setting per-cache expirations while **keeping the Boot-managed `CacheManager`**.

### 5.1. Spring Boot 3.x Example

```java
package com.example.catalog;

import java.time.Duration;

import org.springframework.boot.autoconfigure.cache.CouchbaseCacheManagerBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;

@Configuration(proxyBeanMethods = false)
public class CacheTtlCustomizerConfiguration {

    @Bean
    public CouchbaseCacheManagerBuilderCustomizer catalogCacheTtls() {
        return builder -> {
            CouchbaseCacheConfiguration defaults =
                    CouchbaseCacheConfiguration.defaultCacheConfig()
                            .disableCachingNullValues();

            builder
                    .withCacheConfiguration(
                            "catalog.product-card.v1",
                            defaults.entryExpiry(Duration.ofMinutes(5)))
                    .withCacheConfiguration(
                            "catalog.category-summary.v1",
                            defaults.entryExpiry(Duration.ofSeconds(45)))
                    .withCacheConfiguration(
                            "pricing.preview-quote.v1",
                            defaults.entryExpiry(Duration.ofSeconds(20)))
                    .withCacheConfiguration(
                            "reference.country-codes.v1",
                            defaults.entryExpiry(Duration.ofHours(12)));
        };
    }
}
```

This defines four distinct policies. It does not enable caching on its own; the app still needs `@EnableCaching`, Couchbase connectivity, Spring Cache, and valid cache names.

**Import note:** On Spring Boot 3.x, the customizer interface lives in `org.springframework.boot.autoconfigure.cache`. On Spring Boot 4.x, documentation uses `org.springframework.boot.cache.autoconfigure.CouchbaseCacheManagerBuilderCustomizer`. The body is similar, yet the package must match your **project dependency version**—do not copy the wrong import blindly.

### 5.2. Why Is Reusing `defaultCacheConfig` Safe Here?

`CouchbaseCacheConfiguration.entryExpiry(...)` returns a **new configuration instance**. Calling:

```java
CouchbaseCacheConfiguration defaults =
        CouchbaseCacheConfiguration.defaultCacheConfig();

CouchbaseCacheConfiguration shortLived =
        defaults.entryExpiry(Duration.ofSeconds(20));

CouchbaseCacheConfiguration longerLived =
        defaults.entryExpiry(Duration.ofMinutes(5));
```

does not mutate `defaults` to 20 seconds and then 5 minutes. Immutability lets you derive per-cache configurations safely without leaking TTLs across caches.

### 5.3. Never Mix Auto-Config and Manual Beans Unintentionally

If the app defines `@Bean CouchbaseCacheManager cacheManager(...)`, Spring Boot typically **backs off** from creating its default `CacheManager`, meaning auto-configuration customizers will not run on your manual bean.

Pick explicitly:

- **Option A:** Boot creates the manager; add `CouchbaseCacheManagerBuilderCustomizer` for per-cache TTLs.
- **Option B:** Manually create **one** `CouchbaseCacheManager` and configure `withCacheConfiguration` on its builder.

Never declare two equivalent managers and assume annotations guess correctly. When using multiple intentional managers, select them explicitly with `cacheManager`/`@Qualifier` or `CachingConfigurer`.

## 6. Option B: Manual `CouchbaseCacheManager` with `cacheDefaults` and Per-Cache Settings

When you need explicit control over the cache collection, prefix, null policy, default TTL, and transaction-awareness, a manual bean is straightforward.

### 6.1. Complete Configuration Pattern

```java
package com.example.catalog;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;
import org.springframework.data.couchbase.core.CouchbaseOperations;

@Configuration(proxyBeanMethods = false)
public class ExplicitCouchbaseCacheConfiguration {

    @Bean
    public CouchbaseCacheManager cacheManager(
            CouchbaseOperations operations) {

        var factory = operations
                .getCouchbaseClientFactory()
                .withScope("cache");

        CouchbaseCacheConfiguration base =
                CouchbaseCacheConfiguration.defaultCacheConfig()
                        .collection("entries")
                        .prefixCacheNameWith("app:catalog:")
                        .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                // Default for newly created dynamic caches if allowed.
                .cacheDefaults(
                        base.entryExpiry(Duration.ofMinutes(3)))
                // Caches explicitly declared per business policy.
                .withCacheConfiguration(
                        "catalog.product-card.v1",
                        base.entryExpiry(Duration.ofMinutes(5)))
                .withCacheConfiguration(
                        "catalog.category-summary.v1",
                        base.entryExpiry(Duration.ofSeconds(45)))
                .withCacheConfiguration(
                        "pricing.preview-quote.v1",
                        base.entryExpiry(Duration.ofSeconds(20)))
                .withCacheConfiguration(
                        "reference.country-codes.v1",
                        base.entryExpiry(Duration.ofHours(12)))
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

**Use this instead of Boot's auto-configured bean**, not alongside Section 5 without verifying bean resolution.

Option breakdown:

1. `operations.getCouchbaseClientFactory()` reuses the Spring-managed SDK client.
2. `withScope("cache")` switches **scope** inside the factory's bucket without changing the bucket.
3. `collection("entries")` stores cache entries in a dedicated collection rather than `catalog.products`.
4. `prefixCacheNameWith("app:catalog:")` adds a physical namespace prefix; the effective prefix still includes the cache name per provider contract.
5. `cacheDefaults(...)` applies to dynamically created caches when permitted; it does not override explicit `withCacheConfiguration` entries.
6. `withCacheConfiguration(name, config)` sets the TTL for a specific **cache name**.
7. `disableCreateOnMissingCache()` prevents undeclared cache names from silently appearing with unintended defaults—great for catching typos.
8. `transactionAware()` synchronizes eligible cache puts/evicts with active Spring transactions; it **does not** make source document and cache commits atomic.

### 6.2. `cacheDefaults` vs. Explicit Configuration

| Cache Name | Applied Configuration | TTL |
| --- | --- | --- |
| `catalog.product-card.v1` | `withCacheConfiguration` | 5 minutes |
| `catalog.category-summary.v1` | `withCacheConfiguration` | 45 seconds |
| `pricing.preview-quote.v1` | `withCacheConfiguration` | 20 seconds |
| `reference.country-codes.v1` | `withCacheConfiguration` | 12 hours |
| `unknownCache` | Blocked by `disableCreateOnMissingCache` | No cache |
| Valid dynamic cache if disable is **removed** | `cacheDefaults` | 3 minutes |

Defaults help when applications intentionally create dynamic caches. In production systems where TTLs undergo review, a **fixed set of cache names** is safer because typos fail loudly instead of silently receiving the wrong TTL.

### 6.3. Sharing One Collection Does Not Mean Sharing One TTL

The four caches above can coexist in `appdata.cache.entries`, each writing entries with its own configured expiry. A collection can still enforce a server-side `maxExpiry`; verify it does not conflict with desired TTLs as discussed below.

### 6.4. Safe Key Prefix Model

With logical key `tenant-42::P1001`, cache name `catalog.product-card.v1`, and prefix `app:catalog:`, the physical key typically takes the form:

```text
app:catalog:catalog.product-card.v1::tenant-42::P1001
```

Never pass physical keys manually to `Cache.get/put/evict`; those APIs take the **logical key**, and the provider prepends the prefix. A cache name is not a Couchbase collection name and never auto-creates collections.

## 7. `Duration.ZERO`, Negative Values, and Very Long Expirations

`CouchbaseCacheConfiguration.entryExpiry(Duration)` takes a `Duration`. Per Spring Data Couchbase Javadoc, **`Duration.ZERO` means entries configured with it do not expire**.

```java
CouchbaseCacheConfiguration eternal =
        CouchbaseCacheConfiguration.defaultCacheConfig()
                .entryExpiry(Duration.ZERO);
```

This is not a recommendation to enable infinite caching everywhere.

| Configured Expiry | Intended Meaning | Considerations |
| --- | --- | --- |
| `Duration.ofSeconds(20)` | Short-lived entry | Hit rate and source load upon expiry |
| `Duration.ofMinutes(5)` | Short/medium catalog cache | Post-update invalidation |
| `Duration.ofHours(12)` | Slowly changing reference data | Schema evolution, permissions, refresh events |
| `Duration.ZERO` | Non-expiring per cache entry policy | Requires eviction, versioning, capacity control, and server `maxExpiry` checks |
| Negative `Duration` | Not a valid TTL to rely upon | Validate and reject in application config |
| Extremely long `Duration` | Increases staleness and storage footprint | SDK/server limits, retention policy, rolling deployments |

Never assume `Duration.ZERO` keeps entries forever **across every bucket/collection**: Couchbase enforces bucket/collection-level `maxExpiry` policies and inheritance/override rules depending on server configuration. Verify effective expiration rather than reading Java code alone.

### 7.1. Bucket and Collection `maxExpiry`

Couchbase Server supports `maxExpiry` on buckets and collections to cap document lifetimes. Depending on version and setup, a collection can inherit the bucket limit, set a tighter/custom limit, or disallow expiration where supported.

Conceptual example:

```text
Application wants:
  reference.country-codes.v1 → 12-hour TTL

Server cache collection limits:
  maxExpiry = 1 hour

Result:
  Cannot assume entries survive the full 12 hours.
  Must verify effective expiry and server configuration.
```

If one cache needs 12 hours and another needs 20 seconds, the collection policy must accommodate both. Use separate collections when retention policies or operational limits diverge.

**Never alter production `maxExpiry` just to "fix" a test:** That setting affects all documents sharing the keyspace. Changes require review, observability, and a rollback plan.

### 7.2. Long TTLs and SDK `Duration` Bounds

Modern Couchbase Java SDKs accept expiry as a `Duration` within documented limits; far-future timestamps may require `Instant`. For Spring Cache, `entryExpiry(Duration)` configures provider TTL—there is rarely any practical reason to set multi-decade TTLs on method-result caches.

When data must persist long-term, store it as a business document with retention and backup policies—**never treat an eternal cache as a substitute database**.

## 8. TTL Starts on PUT, Not "Extended on Every Read"

Under standard `entryExpiry(Duration)`, expiration is set when an entry **is written**. A cache hit should not be assumed to extend its lifetime automatically.

Example with a 5-minute TTL:

```text
10:00:00  @Cacheable miss -> method runs -> cache PUT, expiry ~10:05
10:01:00  @Cacheable hit  -> returns DTO, entry not rewritten
10:03:00  @Cacheable hit  -> returns DTO, entry not rewritten
10:05:00  Entry TTL expires (evaluated by server expiration)
10:05:01  @Cacheable miss -> method runs -> PUT new entry, expiry ~10:10
```

Conceptually, this is **fixed TTL / expire-after-write**. **Time-to-idle (TTI) / sliding expiration** is a separate policy where every read refreshes expiry. Never conflate the two names.

### 8.1. `@CachePut` Rewrites the Entry and Can Reset Expiry

```java
@CachePut(cacheNames = "catalog.product-card.v1",
          key = "#p0 + '::' + #p1")
public ProductCard reloadCard(String tenantId, String sku) {
    return loadCardFromSource(tenantId, sku);
}
```

`@CachePut` always runs the method and stores the result. Because it rewrites the entry, the cache name's configured expiry is applied anew. Frequent `@CachePut` calls therefore keep pushing expiration forward—do not assume an entry loaded at 10:00 will vanish at 10:05 if it was rewritten via PUT at 10:03.

### 8.2. TTI / Sliding Expiration Is Not `entryExpiry`'s Default

True sliding TTL requires provider/API support for "read and touch" or a controlled get/touch workflow. While the Couchbase SDK provides primitives like `getAndTouch`, Spring Cache annotations do **not** automatically invoke them on hits.

If you need idle-based session timeouts extending on each user action, use dedicated session management and security policies rather than stretching `CouchbaseCacheManager.entryExpiry` into an untested TTI assumption.

### 8.3. Do Not Confuse TTL with Request Timeouts

SDK `timeout(Duration.ofSeconds(2))` defines how long the caller waits for an operation. `entryExpiry(Duration.ofSeconds(20))` defines how long the cache entry lives. If a KV put times out, it **neither** guarantees the entry was written for 20 seconds nor proves it was never written.

A timed-out write has an ambiguous outcome; ensure logging/metrics and idempotency whenever side effects matter.

## 9. Java Example: Four Caches with Distinct Expiration Policies

Assume product data resides in `appdata.catalog.products`, with document IDs shaped like `product::tenant-42::P1001`, and the application service exposes multiple display read models.

### 9.1. Source Entity with CAS, Not a Cache Entry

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
    private String categoryId;

    @Field
    private String title;

    @Field
    private long priceCents;

    @Version
    private Long version;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }

    public String getCategoryId() { return categoryId; }
    public void setCategoryId(String value) { categoryId = value; }

    public String getTitle() { return title; }
    public void setTitle(String value) { title = value; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long value) { priceCents = value; }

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

Read DTOs:

```java
package com.example.catalog;

public record ProductCard(
        String sku, String title, long priceCents) {}

public record CategorySummary(
        String categoryId, long productCount) {}

public record PricePreview(
        String sku, long amountCents, String currency) {}
```

*Each `public record` belongs in its own `.java` file in a real project; they are grouped here solely to introduce the types. `ProductDocument` is source data, while cached DTOs can be rebuilt after misses.*

### 9.2. `@Cacheable` Service Targeting Individual Cache Names

```java
package com.example.catalog;

import java.util.List;
import java.util.NoSuchElementException;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Service;

@Service
public class CatalogReadModels {

    private final ProductRepository products;
    private final CouchbaseOperations operations;

    public CatalogReadModels(
            ProductRepository products,
            CouchbaseOperations operations) {
        this.products = products;
        this.operations = operations;
    }

    @Cacheable(
            cacheNames = "catalog.product-card.v1",
            key = "#p0 + '::' + #p1",
            unless = "#result == null")
    public ProductCard card(String tenantId, String sku) {
        ProductDocument doc = loadProduct(tenantId, sku);
        return new ProductCard(
                doc.getSku(), doc.getTitle(), doc.getPriceCents());
    }

    @Cacheable(
            cacheNames = "pricing.preview-quote.v1",
            key = "#p0 + '::' + #p1")
    public PricePreview previewPrice(String tenantId, String sku) {
        ProductDocument doc = loadProduct(tenantId, sku);
        // VND is fixed in this example; if currency is an input,
        // currency must be included in the key.
        return new PricePreview(
                doc.getSku(), doc.getPriceCents(), "VND");
    }

    @Cacheable(
            cacheNames = "catalog.category-summary.v1",
            key = "#p0 + '::' + #p1")
    public CategorySummary categorySummary(
            String tenantId, String categoryId) {

        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId)
                        .and("categoryId").is(categoryId));

        long count = operations
                .findByQuery(ProductDocument.class)
                .matching(query)
                .count();

        return new CategorySummary(categoryId, count);
    }

    @Cacheable(cacheNames = "reference.country-codes.v1")
    public List<String> countryCodes() {
        // In practice the source may be a separate service/catalog;
        // never put irreproducible data into the cache.
        return List.of("VN", "SG", "TH");
    }

    private ProductDocument loadProduct(
            String tenantId, String sku) {

        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and sku must be valid");
        }

        String id = "product::" + tenantId + "::" + sku;

        ProductDocument doc = products.findById(id)
                .orElseThrow(() -> new NoSuchElementException(
                        "Product not found"));

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }
        return doc;
    }
}
```

**Boundary of this example:** The tenant check in `loadProduct` only executes **when the method runs**. A `@Cacheable` hit skips the method body. Production systems must verify tenant and read permissions in a **filter/facade outside the Spring cache proxy**, deriving the tenant from the server-side security context rather than trusting client-sent strings.

For `categorySummary`, SQL++ may require a secondary index:

```sql
CREATE INDEX `idx_catalog_tenant_category`
ON `appdata`.`catalog`.`products`(tenantId, categoryId);
```

This index serves the source query on cache misses; cache hits skip SQL++ entirely. For real queries, inspect `EXPLAIN` plans, index coverage, scanned document counts, and latency.

### 9.3. Observing Four Caches with Matching Inputs

```text
card("tenant-42","P1001")
  -> catalog.product-card.v1, ~5-minute TTL

previewPrice("tenant-42","P1001")
  -> pricing.preview-quote.v1, ~20-second TTL

categorySummary("tenant-42","keyboards")
  -> catalog.category-summary.v1, ~45-second TTL

countryCodes()
  -> reference.country-codes.v1, ~12-hour TTL
```

Each cache name enforces an independent policy even when sharing `appdata.cache.entries`. When `previewPrice` expires at 20 seconds, `card` can still hit thanks to its longer expiration. Check business rules to ensure this is acceptable, as one page may display two read models reflecting slightly different points in time.

## 10. Invalidation: TTL Does Not Replace Eviction After Source Updates

TTL mainly caps how long a copy survives; it never detects that a source document changed. If staff update a price at 10:01 while `catalog.product-card.v1` has TTL remaining until 10:05, the cache can continue returning the old price.

On the write path, combine `@CacheEvict` across dependent caches:

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;
import org.springframework.stereotype.Service;

@Service
public class ProductPriceWriter {

    private final ProductRepository products;

    public ProductPriceWriter(ProductRepository products) {
        this.products = products;
    }

    @Caching(evict = {
        @CacheEvict(
                cacheNames = "catalog.product-card.v1",
                key = "#p0 + '::' + #p1"),
        @CacheEvict(
                cacheNames = "pricing.preview-quote.v1",
                key = "#p0 + '::' + #p1")
    })
    public void changePrice(
            String tenantId, String sku, long priceCents) {

        if (priceCents < 0) {
            throw new IllegalArgumentException(
                    "Price cannot be negative");
        }

        ProductDocument doc = products
                .findById("product::" + tenantId + "::" + sku)
                .orElseThrow(NoSuchElementException::new);

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        doc.setPriceCents(priceCents);
        products.save(doc);
    }
}
```

With default `@CacheEvict`, eviction runs after the method returns normally; if `save` throws, post-invocation eviction does not execute. Note:

- Both card and preview quote depend on source price despite having different TTLs, so **both** require invalidation on price updates.
- `categorySummary` in this example counts products per category; changing price **does not** alter counts, so it need not be evicted for price-only updates. If a summary summed prices, that dependency would require eviction.
- `reference.country-codes` does not depend on products and needs no eviction when prices change.
- All other write paths (batch jobs, SDK calls, secondary services) also need invalidation policies or an accepted staleness SLA.
- `@Version`/CAS on the source document alone is not enough to clear cache entries.

### 10.1. Transaction-Aware Eviction Improves Timing, Not Absolute Atomicity

When a workflow updates multiple documents inside Couchbase Transactions, an active transaction manager/context is required. `CouchbaseCacheManager.builder(factory).transactionAware()` coordinates puts/evicts with active Spring transactions per provider contract.

However:

1. Post-commit eviction can still fail.
2. A concurrent miss reading stale data can still put a stale value **after** eviction.
3. External writers bypass application service annotations.
4. `@Transactional` does not automatically enlist raw SDK calls issued outside the transaction context.

Consequently, cache-aside + TTL + eviction never guarantees every reader sees new prices instantaneously at commit time. Financial and inventory-locking decisions must read the source with business-level consistency.

### 10.2. `@CachePut` Does Not Extend Source Document Expiry

```java
@CachePut(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1")
public ProductCard refreshCard(String tenantId, String sku) {
    // Always read source and return fresh DTO to rewrite cache.
    return loadCardFromSource(tenantId, sku);
}
```

`@CachePut` resets the **cache entry's** expiry because it writes to the cache; it **never** extends `ProductDocument`'s expiry and never invokes `repository.save`. This illustrates a method inside a Spring service containing the helper.

## 11. Non-Existent Data, Negative Caching, and Short TTLs

Not every outcome deserves the same caching policy:

- A valid `ProductCard` can be cached for 5 minutes.
- "Product not found" can change moments later when the product is created.
- "Unauthorized" can change with permissions and **must not** be cached and shared across callers.
- A Couchbase timeout exception must never be treated as business "product not found".

A `@Cacheable` method returning null—or `Optional.empty()` under Spring Cache rules—can be cached if policy and provider permit. To avoid negative caching:

```java
@Cacheable(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1",
        unless = "#result == null")
public ProductCard findCardOrNull(String tenantId, String sku) {
    // Return null when document truly does not exist.
    return findFromSource(tenantId, sku);
}
```

*This is a service method outline; `findFromSource` must be implemented.*

When `CouchbaseCacheConfiguration.disableCachingNullValues()` is enabled, `Cache.put(key, null)` may be rejected rather than treated as eviction; never use null as an eviction signal.

### 11.1. If Negative Caching Is Needed, Isolate It in Its Own Cache

For instance, use `catalog.product-not-found.v1` with a 5-second TTL and an explicit status representation (never 403/401 responses). Evict the negative key when creating the product.

Even so, negative caching can cause false 404s during its TTL right after document creation. Define clear business SLAs first. In particular, if keys omit the tenant, a negative entry can hide another tenant's data.

**Per-cache TTL is not dynamic per-entry TTL.** When outcomes need distinct TTLs, using separate cache names is easiest to govern. Never assume `@Cacheable` offers a per-invocation `ttl` attribute.

## 12. When Per-Entry or Result-Driven TTLs Are Truly Needed

`entryExpiry(Duration)` configures **one cache**, not an expression evaluated dynamically per return value.

Policy example:

```text
Regular catalog card:       5 minutes
Promotional catalog card:   10 seconds
Product not-found:          5 seconds
Country code:               12 hours
```

If all share one cache name, a static expiry cannot express all four lifetimes. Options:

1. Split them into distinct cache names with separate policies.
2. When business logic genuinely demands response-driven expiry, build a dedicated cache adapter/writer verified against the SDK rather than expecting `CouchbaseCacheManager` to infer dynamic expiry.
3. For sessions/security tokens, use dedicated session/token storage designed for security rather than cramming ad-hoc expiry logic into read-model caches.
4. For irreproducible, mandatory-retention records, use source documents with proper retention, backup, and auditing—never a cache.

### 12.1. Do Not Confuse Static TTL with TTL Jitter

TTL jitter varies expirations slightly across entries so hot keys do not all expire simultaneously. Static `entryExpiry(Duration.ofMinutes(5))` **does not add jitter automatically**. True jitter requires provider/adapter support and testing to avoid violating staleness SLAs.

Without built-in jitter, simpler options include prewarming, bounding concurrency, or staggering cache population operationally.

## 13. Cache Stampedes and Choosing TTLs by Reload Cost

Short TTLs reduce staleness while increasing cache misses. For hot keys, concurrent misses can flood the Couchbase cluster with SQL++ or KV queries.

```mermaid
sequenceDiagram
    participant C1 as Request A
    participant C2 as Request B
    participant K as Couchbase cache
    participant DB as Source / SQL++
    Note over K: Entry TTL expires
    C1->>K: get(key)
    C2->>K: get(key)
    K-->>C1: MISS
    K-->>C2: MISS
    C1->>DB: Query/aggregate
    C2->>DB: Query/aggregate
    DB-->>C1: Result
    DB-->>C2: Result
    C1->>K: PUT
    C2->>K: PUT
```

Under thousands of concurrent requests, simultaneous misses can overload the source. Consider:

- Tuning TTLs per **cache name** based on mutation frequency and reload cost.
- `@Cacheable(sync = true)` when supported by the provider, without assuming it acts as a cross-JVM/instance distributed lock.
- Prewarming critical keys ahead of traffic surges.
- Limiting concurrent source calls and applying backpressure in reactive pipelines.
- Applying TTL jitter only when backed by real implementation, not comments.
- Combining a local L1 cache with a shared L2 cache when workload benefits justify two-tier invalidation.
- Measuring p95/p99 latency and source query rates during mass expiration windows.

### 13.1. When Long TTLs Hurt More Than They Help

A 1-hour TTL on category summaries cuts SQL++ load sharply, yet leaves UI statistics outdated far too long. A 12-hour TTL on country codes makes sense because they rarely change. Never pick long TTLs purely to chase high hit ratios.

**Balance:** shorten TTLs for volatile values, lengthen them for stable data, and evict on source updates. TTL decisions must also account for key counts, serialized payload size, memory quotas, and backend latency.

## 14. Verifying Configuration: `getExpiry` and Cache Names

Before waiting on live expirations, unit-test Java configuration with JUnit:

```java
package com.example.catalog;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.data.couchbase.cache.CouchbaseCacheConfiguration;

class CacheTtlPolicyTest {

    @Test
    void productAndQuoteHaveDifferentExpiry() {
        CouchbaseCacheConfiguration base =
                CouchbaseCacheConfiguration.defaultCacheConfig();

        var cards = base.entryExpiry(Duration.ofMinutes(5));
        var quote = base.entryExpiry(Duration.ofSeconds(20));

        assertEquals(Duration.ofMinutes(5), cards.getExpiry());
        assertEquals(Duration.ofSeconds(20), quote.getExpiry());
    }

    @Test
    void zeroMeansEternalInCacheConfiguration() {
        var config = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .entryExpiry(Duration.ZERO);

        assertEquals(Duration.ZERO, config.getExpiry());
    }
}
```

This tests the **Java configuration object**; it does not prove Spring chose the right `CacheManager`, entries land in the intended keyspace, or server `maxExpiry` matches.

### 14.1. Integration Tests with a Real `CacheManager`

Scenario:

1. Provision a test cluster or compatible Couchbase Testcontainers instance.
2. Inject the exact Spring `CacheManager` bean used by the application.
3. In a test profile, set short TTLs: `fastProbe = 2 seconds`, `slowProbe = 30 seconds`.
4. Write two entries via `Cache.put` and read them immediately to confirm hits.
5. Poll past the short expiry window until the fast key misses.
6. Verify the slow key still hits and the source document was not deleted.
7. Poll or inspect expiry metadata to verify server enforcement matches expectations.

Integration test outline checking configured cache names:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;

@SpringBootTest
class CacheTtlIntegrationTest {

    @Autowired
    CacheManager cacheManager;

    @Test
    void bothCachesArePresent() {
        assertThat(cacheManager)
                .isInstanceOf(CouchbaseCacheManager.class);

        Cache fast = cacheManager.getCache("pricing.preview-quote.v1");
        Cache slow = cacheManager.getCache("catalog.product-card.v1");

        assertThat(fast).isNotNull();
        assertThat(slow).isNotNull();
    }
}
```

This verifies provider and cache names only. To test real expiry, use **test-specific 1–2 second TTLs** and bounded polling—never assume a fixed `Thread.sleep(1000)` guarantees the server expires entries on the exact millisecond.

### 14.2. Testing Expiry with Polling Instead of Fixed Sleeps

With Awaitility in test scope (e.g., Gradle `testImplementation 'org.awaitility:awaitility'`), you can test an entry with a 2-second TTL:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import org.springframework.cache.Cache;

// Assume this is inside a @Test on a manager with "fastProbe" 2s TTL.
Cache fastProbe = cacheManager.getCache("fastProbe");
assertThat(fastProbe).isNotNull();

String key = "ttl-probe-key";
fastProbe.put(key, "value");

assertThat(fastProbe.get(key)).isNotNull();

await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(250))
        .until(() -> fastProbe.get(key) == null);
```

*Run only on a test cache configured with a 2-second TTL. A 20-second production cache cannot be tested with a 2-second expectation.*

Polling reduces test flakiness caused by scheduler, clock, or rounding differences, though you must still verify the slow cache and source document remain intact. Passing an expiry test also does not benchmark production endpoint latency or staleness SLAs.

### 14.3. Inspecting Expiry Metadata with the SDK When Needed

The Java SDK can read a document's expiry timestamp:

```java
import java.time.Instant;
import java.util.Optional;

import com.couchbase.client.java.kv.GetOptions;
import com.couchbase.client.java.kv.GetResult;

// collection is the SDK handle for the target cache scope/collection.
// physicalId must be the real document key created by the provider.
GetResult result = collection.get(
        physicalId, GetOptions.getOptions().withExpiry(true));

Optional<Instant> expiry = result.expiryTime();
long cas = result.cas();
```

This is a low-level **diagnostic** technique. You must know the exact physical ID produced by your provider's prefix and key converter—never pass raw logical keys if prefixes are enabled. If an entry already expired before reading, the SDK returns document-not-found, which is expected in an expiry check.

Never alter cache entry JSON/binary content directly with the SDK without understanding the transcoder, as Spring Cache may fail to deserialize it afterward.

## 15. TTL, Collection `maxExpiry`, Policy Changes, and Rollouts

### 15.1. Changing Configuration Does Not Retroactively Change Existing Entries

Suppose version A wrote `catalog.product-card.v1` with a 10-minute TTL, and you deploy version B lowering it to 2 minutes. **Entries written prior to deployment retain the expiry stamped at write time**; updating Java configuration does not rewrite existing Couchbase documents.

Cache hits under version B do not reset expiry either. To apply a new policy immediately:

- Bump the cache name/schema version (e.g., `catalog.product-card.v2`) so old entries are not served.
- Or selectively evict/clear following approved procedures, permissions, and index checks; avoid indiscriminate whole-cache wipes.
- Wait out the old TTL if the SLA permits.
- Controlled refresh via `@CachePut` once source data is verified.

### 15.2. When Multiple Instances Configure Different TTLs

Suppose two pods share a cache name/keyspace while pod A writes a 5-minute TTL and pod B writes a 30-second TTL:

```text
Pod A: Cache PUT -> expires in 5 minutes
Pod B: Cache PUT -> expires in 30 seconds
Pod A: Cache GET -> may hit the entry just written by B
```

An entry's effective expiry depends on whichever writer executed the PUT, not the reader's config. Therefore, **per-cache TTL is a contract that must stay synchronized across all instances**. Rolling deployments changing TTLs materially need a rollout plan to prevent conflicting writer lifetimes.

### 15.3. Cache Name/Version and Value Schema

When DTO schemas evolve, reflect the new version in the cache name to prevent deserialization errors during deployments. Long TTLs keep legacy entries around longer, making schema versioning, prefixes, and cleanup essential.

### 15.4. Collection Policies and Performance

Cache entries sharing a collection share KV traffic, memory, replication/compaction overhead, and collection `maxExpiry`. Caching excessive numbers of large 12-hour entries can strain memory and disk despite good hit rates. Measure entry sizes, key counts, eviction rates, and cluster resources rather than tuning TTL seconds in isolation.

## 16. Common Pitfalls and How to Resolve Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting only `spring.cache.couchbase.expiration` expecting per-cache TTLs | All caches share the default unless overridden | Use builder customizer or manual manager |
| Forgetting `@EnableCaching` | Annotations are ignored | Enable caching in Spring context |
| Active `CacheManager` is an in-memory provider | Designed Couchbase TTLs do not apply | Verify active bean and `spring.cache.type` |
| Confusing cache name with collection | Wrong keyspace accessed | Separate logical cache names from bucket/scope/collection |
| Mixing `cacheDefaults` and `disableCreateOnMissingCache` expecting unknown names to work | Undeclared names return null or error | Explicitly register `withCacheConfiguration` |
| Assuming `Duration.ZERO` means immediate miss | Entries never expire per Java config | Use a small positive TTL for short-lived entries |
| Setting TTL longer than server `maxExpiry` | Entries expire earlier than expected | Check effective bucket/collection policy |
| Using cache TTL to delete source documents | Source persists, or retention is misconfigured | Configure separate document expiry |
| Assuming cache GET extends TTL | Entries expire despite frequent reads | Distinguish fixed TTL from TTI; test it |
| Calling `@CachePut` excessively | Entries constantly rewrite and reset TTL | Refresh only deliberately |
| Using short TTLs on expensive SQL++ aggregations | Cache stampedes and source overload | Bound concurrency, prewarm, or adjust TTL |
| Long TTL without invalidation | Stale data after updates | Evict by dependency or via events/outbox |
| Thinking `transactionAware` guarantees atomic cache/source | Stale races or post-commit evict failures remain | Reconciliation, metrics, and consistency design |
| Checking permissions only inside `@Cacheable` body | Cache hits skip authorization | Place guards before the cache proxy |
| Using cached prices for checkout totals | Decisions based on stale data | Verify source directly at commit |
| Changing TTL on one pod only | Writers stamp inconsistent expiries | Synchronize policies and rollouts |
| Testing TTL with exact-duration `sleep` | Flaky due to network/clock/expiry granularity | Poll with timeout under short test profile |
| Caching nulls or throwing on null puts | Stale 404s or provider exceptions | Clarify negative cache policy and `unless` |
| Calling `cache.clear()` in production to fix one key | Stampedes and heavy query/scan cost | Evict exact key or use versioned caches |
| Confusing per-cache with dynamic per-entry TTL | Fails per-result SLA | Split cache names or use low-level adapter |

## 17. Per-Cache TTL Operations Checklist

- [ ] Clearly distinguish **source of truth**, recomputable DTOs, and non-cacheable data.
- [ ] Cache names reflect read models/schemas; readers, writers, and admin jobs use identical names.
- [ ] Every cache TTL is justified by freshness SLAs and source cost, not arbitrary guesses.
- [ ] Exactly one configuration path is active: Boot auto-config + customizer **or** manual `CouchbaseCacheManager`.
- [ ] `@EnableCaching` is active and the concrete `CacheManager` bean is verified.
- [ ] `withCacheConfiguration(name, ...)` matches annotation cache names verbatim.
- [ ] Default TTL, dynamic cache policy, and `disableCreateOnMissingCache` are explicitly understood.
- [ ] Bucket/scope/collection and server `maxExpiry` align with every cache TTL.
- [ ] `Duration.ZERO` is used only with reviewed retention, invalidation, and cleanup rules.
- [ ] Cache keys isolate tenants and all output-affecting inputs; authorization runs before hits.
- [ ] Every source mutation path either evicts or has an accepted staleness SLA.
- [ ] Transaction synchronization is configured properly and never treated as absolute atomicity.
- [ ] Stale repopulation, stampedes, TTL jitter, and multi-instance behavior are verified by tests.
- [ ] Rolling deployment plans exist for changes to TTLs, cache names, keys, or DTO schemas.
- [ ] Metrics cover hit/miss rates, entry age, get/put/evict errors, source queries, p95/p99, and cluster load.
- [ ] Sensitive raw keys/values are never logged; cache collection RBAC follows least privilege.

## 18. Comprehensive Lab

Prepare a test Couchbase environment with bucket `appdata`, scope `catalog` (collection `products`), scope `cache` (collection `entries`), and a properly scoped user. Never run `clear()` on production data.

1. **Four TTLs:** Assign lifetimes for `product-card`, `category-summary`, `preview-quote`, and `country-codes`, justifying each against SLAs.
2. **Auto-configuration:** Enable `@EnableCaching`, set `spring.cache.type=couchbase`, `spring.cache.cache-names`, and a 5-minute default TTL; verify the active manager class.
3. **Customizer:** On your matching Spring Boot version, implement `CouchbaseCacheManagerBuilderCustomizer` with 5m / 45s / 20s / 12h TTLs. Verify every cache name and policy.
4. **Manual manager:** Replace auto-configuration with a manual bean targeting `cache.entries`, prefix `app:catalog:`, per-cache TTLs, a 3-minute default, and disabled dynamic names. Avoid conflicting duplicate managers.
5. **Hit/miss:** Invoke `CatalogReadModels.card("tenant-42", "P1001")` twice via the Spring bean; prove the hit skips the repository.
6. **Separate TTLs:** In a test profile, set 2-second and 30-second TTLs, write two keys, and poll to confirm the short-lived key expires before the longer-lived one.
7. **Source intact:** After cache expiration, read `ProductDocument` directly by ID to prove the source document was not deleted.
8. **Expiry metadata:** Derive the prefixed physical cache ID and inspect `GetResult.expiryTime()` via the SDK in the test environment.
9. **`maxExpiry`:** Use test server settings to demonstrate how collection policies can cap desired expirations; do not alter production.
10. **Eternal:** Test `Duration.ZERO` on a test cache and explain why invalidation and schema versioning remain necessary.
11. **Put resets TTL:** Write an entry, refresh it with `@CachePut` before expiry, and observe its expiration shifting with the new put.
12. **No sliding TTL:** Hit `@Cacheable` repeatedly and verify the entry still expires on its fixed write-based TTL; do not assume TTI.
13. **Source updates:** Update price via the writer, evict card and preview quote, and explain why `categorySummary` need not be evicted for price-only edits.
14. **Stale race:** Reproduce an in-flight miss reading stale data, an update/evict, and stale repopulation; evaluate TTL and versioning mitigations.
15. **Multi-instance:** Point two instances with differing TTLs at the same cache collection, observe behavior, and propose a synchronized rollout plan.
16. **Null/404:** Contrast disabling null caching against a short-TTL dedicated negative cache; verify newly created products do not stay stale-404 for long.
17. **Stampede:** Trigger concurrent misses on `categorySummary`; measure query counts/latency and add concurrency bounds.
18. **Observability:** Collect hit/miss ratios, expiry policies, TTL mismatches, get/put/evict latencies, and cluster resource usage before and after caching.

### Self-Check Questions

- How do `spring.cache.couchbase.expiration` and `withCacheConfiguration(name, ...)` differ?
- Which caches are affected by `cacheDefaults(...)` when `disableCreateOnMissingCache()` is enabled?
- Why does `@EnableCaching` not guarantee Couchbase is the active backend?
- Why might `catalog.product-card.v1` have a longer TTL than `pricing.preview-quote.v1`?
- What does `entryExpiry(Duration.ZERO)` mean, and how can `maxExpiry` override it?
- Does a cache hit automatically extend a Couchbase cache document's TTL?
- Does `@CachePut` automatically save business documents or trigger eviction?
- Is a 20-second TTL sufficient to guarantee accurate checkout pricing?
- Why do `@Version`, durability, and SQL++ `REQUEST_PLUS` not directly make cache hits fresher?
- Do source modifications from an external writer automatically trigger `@CacheEvict`?
- During a rolling deployment, why can two pods sharing a cache name with different TTLs behave unpredictably?
- Why should TTL tests poll with a timeout margin rather than sleeping for the exact TTL duration?
- When each result needs a distinct TTL, why is static `entryExpiry` insufficient?
- How do you choose per-cache TTLs based on freshness requirements, hit ratio, and source load cost?

## Official References

- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase Javadoc — CouchbaseCacheConfiguration.entryExpiry](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheConfiguration.html).
- [Spring Data Couchbase Javadoc — CouchbaseCacheManager and Builder](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Boot — Caching, Couchbase provider, and cache customizers](https://docs.spring.io/spring-boot/reference/io/caching.html).
- [Spring Boot 3.x — Caching](https://docs.spring.io/spring-boot/3.4/reference/io/caching.html).
- [Spring Framework — Cache Annotations](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Couchbase Java SDK — KV operations and document expiration](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase — Durability, consistency, and maxExpiry](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html).
- [Couchbase Server — Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html).

> **Version note:** Check exact versions of Spring Boot, Spring Data Couchbase, Couchbase Java SDK, and Couchbase Server in your project—especially the package of `CouchbaseCacheManagerBuilderCustomizer` (Boot 3.x vs. 4.x), `entryExpiry`, cache key conversion, `maxExpiry`, transaction synchronization, and reactive caching. This is the **STEP 4** Knowledge draft; integration testing on a representative cluster and **Content QA STEP 6** are subsequent steps and should not be treated as completed here.
