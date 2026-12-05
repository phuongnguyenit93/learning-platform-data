# Cache Invalidation After Updates and Transaction Boundaries

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **succeeding at writing source data** does not mean **the cache is refreshed**, and identify which cache keys must be invalidated after each mutation type.
2. Distinguish `@CacheEvict` default **post-method** execution, `beforeInvocation=true` **pre-method** execution, and eviction actually running **after transaction commit** when using a compatible transaction-aware cache.
3. Combine `@CacheEvict`, `@Caching`, `@CachePut`, `Cache.evict(key)`, and `CouchbaseCacheManager.transactionAware()` properly; avoid wiping an entire cache when only one document changes.
4. Design command services using repositories/`CouchbaseTemplate` and `@Version`/CAS while keeping **cache identity** consistent across readers, writers, and consumers.
5. Understand Spring AOP boundaries, self-invocation, advice ordering, transaction propagation, rollbacks, and cases where exceptions occur **after the source document was already written**.
6. Analyze the **source commit / cache eviction** failure matrix, intra-transaction stale reads, in-flight cache misses repopulating stale entries, external writers, and multi-instance concerns.
7. Choose the right invalidation approach: simple annotations for single-KV mutations, transaction-aware caching, after-commit events, or a **transactional outbox** for distributed systems.
8. Write tests for commits/rollbacks, hits/misses, exact-key eviction, eviction failures, creates/deletes, transaction synchronization, races, and operational monitoring.

**Context:** The `SPRING_DATA_COUCHBASE` module teaches how to build a Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++, covering buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices. In the **Caching** chapter, Spring Cache can store method read results in Couchbase, yet **never automatically learns about source document changes**. This topic focuses on **when and what to invalidate**, especially when source mutations happen inside transactions.

> **Principle:** Only allow a stale cached copy to be served when **your business SLA tolerates staleness**. If immediate post-commit reads must see the update, `@CacheEvict` and TTL alone do not automatically guarantee it; analyze concurrency, transaction boundaries, and all external write paths.

## 1. Scenario: Source Price Updates Yet the Website Shows the Old Price

Product source data lives at:

```text
Bucket: appdata
Scope: catalog
Collection: products

Document ID: product::tenant-42::P1001
ProductDocument.priceCents = 159900
```

Cached `ProductCard` read model:

```text
Cache name: catalog.product-card.v1
Logical key: tenant-42::P1001
Cache value: ProductCard("P1001", "Keyboard", 159900)
TTL: 5 minutes
```

An admin lowers the price to 149900 and saves the source via `repository.save(product)`. Without invalidation, subsequent `@Cacheable` reads hit the stale entry:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Spring Cache
    participant R as Reader service
    participant D as Couchbase source
    U->>C: get product card
    C-->>U: hit 159900
    Note over D: Admin updates source price
    D-->>D: commit price=149900
    U->>C: get product card
    C-->>U: hit 159900 (stale)
    Note over C: TTL expires or exact key evicted
    U->>C: get product card
    C-->>R: miss
    R->>D: findById
    D-->>R: price=149900
    R->>C: put ProductCard 149900
    C-->>U: 149900
```

More than one cache region is often involved: a single price change can affect `productCard`, `pricePreview`, `categoryPriceSummary`, search result pages, and aggregate reports. **Choosing which keys to evict is a dependency problem**, not merely sprinkling annotations on write methods.

### 1.1. Source of Truth and Cache Have Distinct Responsibilities

| Aspect | Source Document in Couchbase | Spring Cache Entry in Couchbase |
| --- | --- | --- |
| Meaning | Business state managed via repository/Template | Copy of a read/computed result |
| Identifier | Document ID, scope, and collection | Cache name, logical key, and prefix/keyspace |
| Write | `save`, `insertById`, `replaceById`, or contract-compliant SDK | `Cache.put`, `@CachePut`, `@Cacheable` on miss |
| Delete | `repository.deleteById`, `removeById` | `Cache.evict`, `@CacheEvict`, TTL |
| Concurrency | CAS/`@Version`, Couchbase Transactions when appropriate | Not automatically atomic with source mutations |
| Freshness | Depends on source read/write consistency | Depends on TTL, invalidation, and races |
| On loss | Potential business data loss | Read models are normally recomputable |

Cache entries can reside in `appdata.cache.entries` while source documents reside in `appdata.catalog.products`. Sharing a cluster does not make them join the same commit automatically.

## 2. `@CacheEvict` Contract and Options That Affect Correctness

`@CacheEvict` marks a method as triggering cache entry removal when invoked through Spring's caching interceptor.

| Attribute | Common Value | Meaning |
| --- | --- | --- |
| `cacheNames` | `"catalog.product-card.v1"` | Logical cache region(s) to invalidate |
| `key` | `"#p0 + '::' + #p1"` | Logical key to evict |
| `keyGenerator` | `"productCacheKey"` | Shared key-generator bean; mutually exclusive with `key` |
| `condition` | Boolean SpEL | Evict only when condition evaluates to true |
| `allEntries` | `false` | When true, clears the **entire cache name** |
| `beforeInvocation` | `false` | Defaults to evicting **after method succeeds** |
| `cacheManager` / `cacheResolver` | Specific bean name | Selects backend when multiple regions/providers exist |

**`@CacheEvict` has no `unless` attribute.** Eviction supports `condition`, not `unless` like `@Cacheable` or `@CachePut`.

### 2.1. Default: Eviction After Normal Method Return

```java
@CacheEvict(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1")
public void changePrice(String tenantId, String sku, long priceCents) {
    // Validate, read source, repository.save(...)
}
```

Key facts:

- `@CacheEvict` **never writes source documents**. Your method body must perform the repository/Template mutation.
- If the method throws an exception, default post-invocation eviction does **not** execute.
- If the method returns normally yet an outer transaction **has not committed**, eviction timing may be premature.
- If the source write succeeded yet subsequent code in the method throws, default eviction does **not** run even though the source changed.
- If cache eviction fails after source completion, **the source is updated** while the stale cache entry remains.
- Calls must enter through the Spring bean proxy; self-invocation bypasses caching advice.

### 2.2. `beforeInvocation=true`: Evicting Before Execution, Even If the Method Throws

```java
@CacheEvict(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1",
        beforeInvocation = true)
public void resetBeforeRebuild(String tenantId, String sku) {
    // A task already determined the cache must be reset
    // regardless of the outcome of subsequent logic.
}
```

Without a transaction-aware cache or active transaction, eviction executes right **before the method**, even if the method later throws. This suits operations where clearing the cache is the **primary intent**, independent of whether subsequent work succeeds.

**Never choose `beforeInvocation=true` as the default for price updates:** Another reader can miss right after eviction, load the old price **before the source commits**, and put the stale copy back; or the update can roll back after the cache was wiped. Under a transaction-aware cache, `evict` can still be deferred until after-commit, so annotation `beforeInvocation` **does not guarantee physical KV deletion occurs prior to the method**. Separate when advice **requests** eviction from when the provider **executes** it.

### 2.3. `allEntries=true` Is Only for Broad Invalidation

```java
@CacheEvict(
        cacheNames = "catalog.category-summary.v1",
        allEntries = true)
public void invalidateAllCategorySummaries() {
    // Controlled administrative task.
}
```

With `allEntries=true`, `key` is ignored. `Cache.clear()` may require scans/queries/indexes on the Couchbase cache keyspace, causing high load, mass misses, and cache stampedes. Never wipe an entire cache every time one product's price changes.

### 2.4. `@CachePut` vs. `@CacheEvict`

| Scenario | Consider | Notes |
| --- | --- | --- |
| Write source and let next read reload DTO | `@CacheEvict` | Simple; turns next read into cache miss |
| Verified new DTO already built and ready for cache | `@CachePut` | Method always executes; must return **exact type/value** and key |
| Multiple read models depend on source | `@Caching(evict={...})` or invalidation orchestrator | Covers every dependent key |
| Region-wide maintenance purge | `allEntries=true` / `Cache.clear()` | Operational procedure, restricted scope |
| Writer lives outside the Spring app | Event/outbox/invalidation consumer | Local annotations do not fire |

`@CachePut` is not a source-write command and can publish uncommitted values if placed on the wrong boundary; whenever uncertain whether a new DTO is committed and complete, prefer eviction so the next read reloads from source.

## 3. Design Cache Keys and Dependencies Before Writing Annotations

A classic bug is caching by `tenant::sku` while evicting by `sku` alone. The annotation is syntactically valid yet never removes the entry.

Example conventions:

```text
ProductCard key: tenantId + "::" + sku
PricePreview key: tenantId + "::" + sku
CategorySummary key: tenantId + "::" + categoryId
SearchResultPage key: tenantId + filter + sort + cursor + schemaVersion
```

These are **distinct** identities. Evicting a product card never refreshes category or SQL++ summaries automatically. For filtered/sorted/paginated lists, one mutation can impact many pages and requires an explicit dependency strategy or versioned cache keys.

### 3.1. Share One `KeyGenerator` Contract Between Reader and Writer

When delimiter collisions are a risk or multiple methods have different signatures, centralize key construction instead of duplicating SpEL:

```java
package com.example.catalog.cache;

import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class ProductCacheKeys {

    private ProductCacheKeys() {}

    public static String product(String tenantId, String sku) {
        return "v1.t." + encode(tenantId) +
                ".s." + encode(sku);
    }

    private static String encode(String s) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId/sku must not be blank");
        }
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(
                        s.getBytes(StandardCharsets.UTF_8));
    }
}
```

```java
package com.example.catalog.cache;

import org.springframework.cache.interceptor.KeyGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ProductKeyConfiguration {

    @Bean("productCacheKey")
    KeyGenerator productCacheKey() {
        return (target, method, args) -> {
            if (args.length < 2
                    || !(args[0] instanceof String tenant)
                    || !(args[1] instanceof String sku)) {
                throw new IllegalArgumentException(
                        "tenantId and sku required as first two parameters");
            }
            return ProductCacheKeys.product(tenant, sku);
        };
    }
}
```

Both read and write methods take `(tenantId, sku)` as their first two arguments. The third parameter `newPriceCents` does not belong in the product cache identity. If another method adds currency/locale affecting the DTO, **this generator is insufficient**—define a new rule.

URL-safe Base64 separates segments cleanly; it **never encrypts secrets**. Derive tenants from a trusted security context and enforce authorization **before cache hits**, since `@Cacheable` skips the method body.

### 3.2. Mutation Dependency Matrix

| Source Mutation | `product-card` | `price-preview` | `category-summary` | `search-results` |
| --- | --- | --- | --- | --- |
| Price change | Typically evict | Evict | Evict if summary uses price | Affected if sorted/filtered/displayed with price |
| Title change | Evict | Often unnecessary | Affected if summary uses title | Text search/sort affected |
| Category change | Evict | Depends | Evict **both old and new category** | May affect multiple pages |
| Create | Evict stale negative if any | May evict | Evict product's category | Invalidate matching queries |
| Delete | Evict | Evict | Evict product's category | Invalidate queries possibly containing ID |
| Publish/unpublish | Evict public read models | Per visibility | Changes visible count | Affects result lists |

"Evict everything" is not dependency design. List which read models genuinely depend on each field, resolve affected keys from the **source of truth** (such as old/new category), and pick TTLs/fanout per SLA.

### 3.3. `@Caching` for Two Caches Sharing One Key Identity

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;

@Caching(evict = {
    @CacheEvict(
        cacheNames = "catalog.product-card.v1",
        keyGenerator = "productCacheKey"),
    @CacheEvict(
        cacheNames = "pricing.preview-quote.v1",
        keyGenerator = "productCacheKey")
})
public void changePrice(
        String tenantId, String sku, long newPriceCents) {
    // Source update precedes default eviction.
}
```

This snippet represents a public method on a Spring-managed bean. Two distinct cache names can hold separate TTLs while still evicting using the **exact logical key** used on put. Never trust a client-supplied `categoryId` to invalidate category summaries; read old and new categories from the source document.

## 4. Spring Data Couchbase: Source Entity, Repository, and Cache DTO

In this example, source data lives in `appdata.catalog.products`:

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
    private String categoryId;

    @Field
    private long priceCents;

    @Field
    private boolean published;

    @Version
    private Long version;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String v) { id = v; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String v) { tenantId = v; }

    public String getSku() { return sku; }
    public void setSku(String v) { sku = v; }

    public String getTitle() { return title; }
    public void setTitle(String v) { title = v; }

    public String getCategoryId() { return categoryId; }
    public void setCategoryId(String v) { categoryId = v; }

    public long getPriceCents() { return priceCents; }
    public void setPriceCents(long v) { priceCents = v; }

    public boolean isPublished() { return published; }
    public void setPublished(boolean v) { published = v; }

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

DTO holding only UI fields, not an entity with CAS:

```java
package com.example.catalog;

public record ProductCard(
        String sku,
        String title,
        long priceCents) {
}
```

Document ID:

```text
product::<tenantId>::<sku>
```

Notice that delimiters in source IDs also require canonicalization/escaping if tenant or SKU can contain `::`. Never let Couchbase caches overwrite the source collection with colliding physical IDs.

### 4.1. Source ID Helper

```java
package com.example.catalog;

public final class ProductIds {

    private ProductIds() {}

    public static String sourceId(String tenantId, String sku) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and sku must not be blank");
        }
        // Use only when domain validates formats to prevent collisions.
        return "product::" + tenantId + "::" + sku;
    }
}
```

Production code should use canonical IDs with validation/encoding comparable to cache keys and avoid leaking tenant IDs in logs or metric labels.

## 5. Reader with `@Cacheable`: Authoritative Source vs. Potentially Stale Cached Result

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
        cacheNames = "catalog.product-card.v1",
        keyGenerator = "productCacheKey",
        unless = "#result == null")
    public ProductCard card(String tenantId, String sku) {

        ProductDocument doc = repository
                .findById(ProductIds.sourceId(tenantId, sku))
                .orElseThrow(NoSuchElementException::new);

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        if (!doc.isPublished()) {
            throw new NoSuchElementException(
                    "Product is not published");
        }

        return new ProductCard(
                doc.getSku(),
                doc.getTitle(),
                doc.getPriceCents());
    }
}
```

On a cache miss, the method loads the source, maps the DTO, and stores the entry. On a cache hit, **the body does not execute**, meaning:

- No fresh `published` check runs.
- No fresh repository query or SQL++ scan consistency runs.
- No fresh CAS check runs.
- No permission check placed **solely inside the body** runs.

Verify tenant and permissions at a boundary **before cache lookup** (security filter or authorized facade). Setting `published=false` must evict the positive cache so public cards are not served after unpublishing.

## 6. Single-Document Writer: `@CacheEvict` After Successful Save

For single KV documents, Spring Data repositories save with CAS when the entity carries `@Version`; that provides optimistic locking on the **source**, not a cache lock.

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
        cacheNames = "catalog.product-card.v1",
        keyGenerator = "productCacheKey")
    public void changePrice(
            String tenantId, String sku, long newPriceCents) {

        if (newPriceCents < 0) {
            throw new IllegalArgumentException(
                    "priceCents must not be negative");
        }

        ProductDocument doc = repository
                .findById(ProductIds.sourceId(tenantId, sku))
                .orElseThrow(NoSuchElementException::new);

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        doc.setPriceCents(newPriceCents);
        repository.save(doc);
    }
}
```

Assuming the method is invoked **through the Spring proxy** with no unintended enclosing transaction:

1. The method receives tenant/SKU/price; the app **must** verify write authorization at the facade/command boundary.
2. The repository reads the source by ID; the `@Version` entity saves with CAS.
3. `save` succeeds → body returns normally.
4. Spring Cache advice invokes `evict` on `catalog.product-card.v1[productCacheKey(tenant, sku)]`.
5. The next `@Cacheable` call misses and loads the updated price.

**Limit:** Even in the single-document case, source write and cache eviction are not atomic. An eviction timeout after `save` leaves the cache stale. A concurrent read miss can still load the old version and write it back after eviction.

### 6.1. How Do CAS Conflicts Relate to Eviction?

Suppose two admins read the same prior document version:

```text
A: read version=CAS-1; change price to 149900
B: read version=CAS-1; change price to 139900
A: save succeeded -> CAS-2
B: save failed due to CAS mismatch
```

When method B throws `OptimisticLockingFailureException`, default post-invocation `@CacheEvict` skips eviction for B. A is the writer whose mutation succeeded and triggers invalidation.

**Never retry blindly:** On CAS failure, reload the document, re-check business rules/authorization, and perform bounded retries or return a conflict. If code swallows the CAS exception and returns normally, cache advice treats the method as successful and may evict even though the source did not change.

### 6.2. Source Write Succeeds Yet Subsequent Code Throws

```java
@CacheEvict(cacheNames = "catalog.product-card.v1",
            keyGenerator = "productCacheKey")
public void problematicUpdate(String tenantId, String sku,
                              long newPriceCents) {
    // repository.save(doc);  // already written successfully
    // sendNotification();    // throws exception
    // post-method @CacheEvict does NOT run because method threw.
}
```

This is a classic flaw in **non-transactional mutations**: the source was updated, yet cache eviction is skipped because a later step failed. Fixes:

- Do not mix fallible secondary side effects after a source mutation inside the same non-transactional method.
- Put audits/outbox records inside a real transaction context when atomicity with the mutation is needed.
- Use events/outbox for external notifications.
- Place invalidation at the appropriate commit/transaction boundary with retries/alerts on cache failure.

## 7. Three Distinct Moments: Method Return, Commit, and Physical Eviction

Never conflate:

- **Method return:** The Java method completes normally; caching annotations can trigger after-invocation advice.
- **Transaction commit:** The Spring transaction manager / Couchbase Transactions confirms commit per contract.
- **Physical eviction:** The cache provider sends and completes deletion in the Couchbase cache collection.

A method can return **before an enclosing transaction commits**. A cache eviction can be **scheduled** after commit and fail during actual execution. Important workflows need separate traces/metrics for all three.

### 7.1. Illustration Without a Transaction-Aware Cache

```mermaid
sequenceDiagram
    participant T as Caller/outer transaction
    participant W as Writer @CacheEvict
    participant S as Couchbase source
    participant C as Cache
    T->>W: updatePrice()
    W->>S: save inside transaction
    S-->>W: mutation staged
    W-->>T: method returns normally
    W->>C: evict (if advice runs inside transaction)
    Note over C: Entry already removed before source commit
    T->>S: commit / rollback
    Note over T,C: Race: reader may put stale data after evict
```

This is one **possible timeline**, not a fixed advice ordering across all projects. Ordering between `@Transactional` and `@CacheEvict` on the same method depends on proxy/advice ordering and how transaction boundaries are structured. Always verify whether a transaction is active when cache advice invokes `evict`.

### 7.2. Illustration with a Transaction-Aware Cache

```mermaid
sequenceDiagram
    participant T as Spring Transaction
    participant W as Writer
    participant C as Transaction-aware Cache
    participant S as Couchbase source
    T->>W: invoke writer inside transaction
    W->>S: write source
    S-->>W: mutation inside transaction
    W->>C: evict(key)
    C-->>W: register afterCommit
    W-->>T: return
    alt Commit succeeds
        T->>S: commit
        S-->>T: success
        T->>C: afterCommit callback
        C->>C: execute evict(key)
    else Rollback
        T->>S: rollback
        Note over C: Deferred eviction is not executed
    end
```

Also distinguish a **deferred eviction request** from a **guaranteed physical eviction success**. Spring's transaction-aware decorator does not enroll the cache as an atomic participant inside the Couchbase source transaction.

## 8. Configuring `CouchbaseCacheManager.transactionAware()`

Create a `CouchbaseCacheManager` using a dedicated cache scope/collection with transaction-awareness enabled:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation 'org.springframework.boot:spring-boot-starter-cache'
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
```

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
public class CatalogCacheConfiguration {

    @Bean
    CouchbaseCacheManager cacheManager(CouchbaseOperations ops) {

        var factory = ops.getCouchbaseClientFactory()
                .withScope("cache");

        var defaults = CouchbaseCacheConfiguration
                .defaultCacheConfig()
                .collection("entries")
                .prefixCacheNameWith("app:catalog:")
                .entryExpiry(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return CouchbaseCacheManager.builder(factory)
                .withCacheConfiguration(
                        "catalog.product-card.v1", defaults)
                .withCacheConfiguration(
                        "pricing.preview-quote.v1",
                        defaults.entryExpiry(Duration.ofSeconds(30)))
                .disableCreateOnMissingCache()
                .transactionAware()
                .build();
    }
}
```

**Meaning:** `transactionAware()` tells eligible cache puts/evicts to synchronize with an **active** Spring-managed transaction. Within an active transaction, `put`, `evict`, and `clear` run during the **afterCommit** phase. Outside a transaction, they execute immediately.

Prerequisites:

1. `@EnableCaching` enables annotation interception; it **does not enable transaction management**.
2. A compatible Couchbase transaction manager must be configured and a real transaction must be active.
3. Source operations must **join the active transaction context**; never assume raw SDK calls outside the managed context participate solely because `@Transactional` is present.
4. This is a **manually declared `CacheManager` bean**. Do not leave competing auto-configured managers active without explicit selection.
5. Scope/collection `cache.entries` must exist and the account must hold appropriate RBAC permissions.
6. `transactionAware()` does not defer `@CacheEvict` if the method runs **outside** a transaction; without a transaction, eviction executes immediately.

### 8.1. Which Operations Are Actually Deferred?

Per Spring Framework's `TransactionAwareCacheDecorator`:

| Cache Operation | Inside Spring-Managed Transaction | Outside Transaction |
| --- | --- | --- |
| `Cache.put(key, value)` | Deferred until `afterCommit` | Executes immediately |
| `Cache.evict(key)` | Deferred until `afterCommit` | Executes immediately |
| `Cache.clear()` | Deferred until `afterCommit` | Executes immediately |
| `Cache.get(key)` | Reads current provider cache state | Reads cache |
| `Cache.putIfAbsent(key, value)` | Immediate contract; not deferred like `put` | Executes per provider |
| `Cache.evictIfPresent(key)` | Immediate contract; not deferred like `evict` | Executes per provider |
| `Cache.invalidate()` | Immediate cleanup per contract | Executes per provider |

**Critical consequence:** Inside a transaction that called `cache.evict(key)` yet has not committed, a `cache.get(key)` in the same transaction still sees the **old value**. Transaction-aware caching does not provide an isolated transactional view to intra-transaction readers.

Never assume `putIfAbsent`, `evictIfPresent`, or `invalidate` defer like `put`/`evict`/`clear`. Check exact Spring Framework and provider Javadoc before using immediate operations, especially inside `afterCommit` callbacks.

### 8.2. Without a Transaction, `afterCommit` Does Not Exist

If a service invokes `@CacheEvict` without `@Transactional` and outside any caller transaction, `transactionAware()` **does not start a transaction automatically**. Eviction runs immediately during caching advice—which is often fine for single-document KV mutations that do not require multi-document transactions.

### 8.3. `transactionAware()` Does Not Fix Post-Commit Eviction Failures

Four outcomes:

| Source Transaction | `afterCommit` Eviction | Outcome |
| --- | --- | --- |
| Commit succeeds | Eviction succeeds | Next miss reloads fresh source |
| Commit succeeds | Eviction fails | Source is new; cache stays stale |
| Rollback | Eviction was deferred | Registered eviction does not execute |
| Transaction not genuinely active | Eviction was not deferred | May evict prematurely before intended outer commit |

**There is no source + cache atomicity.** When you must recover from crashes between commit and eviction, use a durable invalidation mechanism such as a transactional outbox.

## 9. `@Transactional`: Multi-Document Source Mutations and Rollbacks

A change may need to update a product and insert an audit document in the **same Couchbase transaction**. Here, "the method did not throw" does not prove the source committed if called inside an outer transaction.

### 9.1. Configuring Spring-Managed Couchbase Transactions

Spring Data Couchbase supports `@Transactional`, `CouchbaseTransactionManager`, and integrated Template/repository operations. Verify your dependency and server versions, transaction manager bean, Spring transaction management setup, and how each operation joins transactions.

Important conditions:

- Entities participating in Couchbase Transactions per Spring Data Couchbase docs require `@Version Long` for CAS.
- Repositories/Templates must join the active transaction context; **raw SDK mutations do not auto-enlist** simply because `@Transactional` is on the method.
- Couchbase Transactions have their own model, distinct from JPA/Hibernate or JDBC transactions.
- Spring Data Couchbase has specific caveats on rollback attributes and isolation compared to generic Spring Transactions (e.g., certain versions note limitations on `rollbackFor`/`noRollbackFor`). Check your version's docs and test commits/rollbacks.
- Never assume SQL++ queries, raw SDK calls, or remote HTTP calls automatically enlist in the Couchbase transaction.

### 9.2. Example Audit Document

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
@Collection("price_audits")
public class PriceAuditDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String sku;

    @Field
    private long previousPriceCents;

    @Field
    private long newPriceCents;

    @Version
    private Long version;

    public PriceAuditDocument() {}

    public PriceAuditDocument(
            String id, String tenantId, String sku,
            long previousPriceCents, long newPriceCents) {
        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.previousPriceCents = previousPriceCents;
        this.newPriceCents = newPriceCents;
    }

    public String getId() { return id; }
    public void setId(String v) { id = v; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String v) { tenantId = v; }

    public String getSku() { return sku; }
    public void setSku(String v) { sku = v; }

    public long getPreviousPriceCents() {
        return previousPriceCents;
    }
    public void setPreviousPriceCents(long v) {
        previousPriceCents = v;
    }

    public long getNewPriceCents() { return newPriceCents; }
    public void setNewPriceCents(long v) { newPriceCents = v; }

    public Long getVersion() { return version; }
}
```

Collection `appdata.catalog.price_audits` must be pre-created before testing. Grant appropriate permissions and define retention/audit policies; never treat cache entries with TTL as audit records.

### 9.3. Transactional Service + Cache Eviction

```java
package com.example.catalog;

import java.util.NoSuchElementException;
import java.util.UUID;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalPriceWriter {

    private final ProductRepository products;
    private final CouchbaseOperations operations;

    public TransactionalPriceWriter(
            ProductRepository products,
            CouchbaseOperations operations) {
        this.products = products;
        this.operations = operations;
    }

    @Transactional
    @CacheEvict(
        cacheNames = "catalog.product-card.v1",
        keyGenerator = "productCacheKey")
    public void updateWithAudit(
            String tenantId, String sku, long newPriceCents) {

        if (newPriceCents < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        ProductDocument doc = products
                .findById(ProductIds.sourceId(tenantId, sku))
                .orElseThrow(NoSuchElementException::new);

        if (!tenantId.equals(doc.getTenantId())) {
            throw new SecurityException("Tenant mismatch");
        }

        long oldPrice = doc.getPriceCents();
        doc.setPriceCents(newPriceCents);
        products.save(doc);

        PriceAuditDocument audit = new PriceAuditDocument(
                "price-audit::" + UUID.randomUUID(),
                tenantId, sku, oldPrice, newPriceCents);

        operations.insertById(PriceAuditDocument.class)
                .one(audit);
    }
}
```

In production, verify write permissions from the security context, validate currency/pricing rules, define API idempotency, and confirm both `products.save` and `operations.insertById` **actually join the same Couchbase transaction**. Never mix raw out-of-transaction SDK writes with Template calls assuming rollback reverts both.

**Advice boundary:** If cache advice runs **inside** the transaction, `transactionAware()` defers eviction until `afterCommit`. If cache advice runs **outside** the transaction advice, it evicts right after the transaction advice finishes (i.e., post-commit). Both achieve sound timing, yet you must test rather than guess ordering. If called from an **enclosing parent transaction** that stays open, evicting on inner return before parent commit is unsafe unless the cache is transaction-aware.

### 9.4. Rollback

Suppose the audit insert fails after `products.save` joined the Couchbase transaction:

- The transaction manager marks the transaction for rollback.
- The source price must not be considered committed simply because `products.save` did not throw immediately.
- Eviction registered with a transaction-aware cache must **not execute** on rollback.
- If the cache evicted prematurely (non-transaction-aware manager or broken transaction context), caches miss and reload old data unnecessarily.
- Conversely, if a source mutation ran **outside the transaction**, rollback cannot undo it—leaving the cache stale due to a boundary bug.

Never mock the repository in unit tests and claim real transactions work. Run integration tests on a Couchbase test cluster with supported operations.

## 10. Why Combining `@Transactional` and `@CacheEvict` Still Needs Testing

Both Spring transactions and Spring Cache typically rely on proxy advice. Beyond ordering, several pitfalls apply:

### 10.1. Self-Invocation and Non-Spring-Managed Objects

```java
@Service
public class BrokenUpdateFacade {

    public void outer(String tenant, String sku, long price) {
        // this.changePrice(...) bypasses proxy advice on changePrice.
        changePrice(tenant, sku, price);
    }

    @Transactional
    @CacheEvict(
        cacheNames = "catalog.product-card.v1",
        key = "#p0 + '::' + #p1")
    public void changePrice(String tenant, String sku, long price) {
        // Source mutation.
    }
}
```

In standard proxy mode, invoking an annotated method via `this` **bypasses both transaction and caching advice**. Move the command into a separate Spring bean, inject it into the facade, and verify callers pass through the real proxy.

### 10.2. Method Returns Before the Parent Transaction Commits

```text
OuterService @Transactional begin
  ├── calls InnerWriter.changePrice(...) with @CacheEvict
  ├── InnerWriter returns OK
  ├── outer continues processing
  └── outer commits OR rolls back
```

Relying solely on "inner returned OK" can fire eviction before the outer transaction decides to commit or roll back. A transaction-aware cache manager defers eviction only when the cache operation runs **while a Spring-managed transaction synchronization is active**.

### 10.3. `REQUIRES_NEW` and Nested Transactions

When an inner method uses `Propagation.REQUIRES_NEW`, the inner transaction commits independently of the outer one. If the outer rolls back after the inner commits, the inner mutation **is not rolled back**. Cache invalidation must bind to the transaction **actually owning the mutation**.

Never assume "evict only after the outermost transaction" or "evict only after inner return" fits every topology. Test the exact propagation used. In some Spring Data Couchbase versions, certain propagation/isolation options are unsupported—consult docs for your version.

### 10.4. When Is Pre-Invocation `@CacheEvict` Permitted?

`beforeInvocation=true` is useful for "invalidate cache regardless of whether the subsequent step succeeds". It is not a mechanism to "guarantee pre-commit eviction". When a transaction-aware decorator intercepts `evict`, physical eviction may still be deferred until `afterCommit`.

### 10.5. `@CacheEvict(condition=...)` Must Rely on Trustworthy Data

Example:

```java
@CacheEvict(
    cacheNames = "catalog.product-card.v1",
    keyGenerator = "productCacheKey",
    condition = "#p2 > 0")
public void changePrice(String tenantId, String sku,
                        long newPriceCents) {
    // ...
}
```

This condition is a **bad policy** if a price of 0 is valid: saving `price=0` skips eviction and leaves stale prices cached. Only use `condition` when a mutation genuinely cannot affect the cache. When dependency hinges on a **prior source field** rather than an input argument, inspect the source and invalidate based on business outcome instead of guessing from `#p2`.

## 11. Immediate Operations and After-Commit Listeners: Avoid Double Deferral

Spring Framework's transaction-aware cache decorator synchronizes `put`/`evict`/`clear` with `afterCommit`. Sometimes an app already coordinates post-commit events via `@TransactionalEventListener(phase=AFTER_COMMIT)`.

**Never stack both blindly as two independent deferral layers.** Inside an after-commit callback, transaction resources/synchronizations may still be tearing down; calling `evict` on a transaction-aware decorator that tries to register another `afterCommit` callback can behave unexpectedly. Test the lifecycle explicitly or route through an immediate eviction API/adapter outside the transaction context.

### 11.1. In-Process After-Commit Events

Event carrying only invalidation identifiers:

```java
package com.example.catalog.cache;

public record ProductChanged(
        String tenantId,
        String sku) {
}
```

Command service publishes the event inside the transaction:

```java
import org.springframework.context.ApplicationEventPublisher;

// Inject publisher into command service.
publisher.publishEvent(new ProductChanged(tenantId, sku));
```

Listener:

```java
package com.example.catalog.cache;

import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheInvalidationListener {

    private final CacheManager cacheManager;

    public ProductCacheInvalidationListener(
            CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void onCommitted(ProductChanged event) {

        Cache cache = cacheManager.getCache(
                "catalog.product-card.v1");
        if (cache == null) {
            throw new IllegalStateException(
                    "Cache is not configured");
        }

        String key = ProductCacheKeys.product(
                event.tenantId(), event.sku());

        // Immediate operation per Spring Cache contract,
        // must be tested against actual provider and callback context.
        cache.evictIfPresent(key);
    }
}
```

**This is an alternative to `@CacheEvict` on the same mutation.** Do not combine `@CacheEvict` and a listener evicting the exact same key without justification (while eviction is usually idempotent, doing both adds overhead and skews metrics).

Limits:

- With default `fallbackExecution=false`, `@TransactionalEventListener` runs only when a matching transaction is active; publishing outside a transaction **skips the listener**.
- It is an in-process callback; a JVM crash between commit and listener execution loses the event.
- An exception inside an after-commit listener **does not roll back the committed source**.
- `cache.evictIfPresent` is immediate per Spring Cache's contract rather than deferred like `evict`; verify Couchbase provider implementation and error metrics.
- Inside an `afterCommit` callback, **do not** assume you can append mutations to the committed transaction via repository calls; any new write requires a new controlled transaction.
- `ApplicationEventPublisher` alone does not broadcast across instances; while a shared Couchbase cache makes a successful eviction visible cluster-wide, event dispatch/storage remains local.

### 11.2. When Is a Listener Unnecessary?

For a standard Spring-managed service, `@CacheEvict` with a tested transaction-aware cache manager is usually simpler. Use a listener only when cleanly decoupling post-commit concerns or notifying multiple subsystems.

When events must never be lost, move to a **durable outbox**—never mistake `@TransactionalEventListener` for a persistent message broker.

## 12. Transactional Outbox: Recovering When Commit Succeeds Yet Eviction Fails

A gap `transactionAware()` alone cannot close:

```text
1. Source transaction commits successfully.
2. Process crashes, or cache backend times out.
3. Cache is not evicted; stale entry persists until TTL.
4. No durable record of the pending invalidation.
```

A **transactional outbox** inserts an "invalidation needed" record **inside the same transaction as the source mutation**. A post-commit worker/consumer processes records with at-least-once delivery.

### 12.1. Standard Flow

```mermaid
flowchart TD
    A["Product update command"] --> B["Couchbase Transaction"]
    B --> C["Update ProductDocument"]
    B --> D["Insert OutboxEventDocument"]
    C --> E{"Commit both?"}
    D --> E
    E -- "Rollback" --> F["No update or new outbox event"]
    E -- "Commit" --> G["Outbox consumer/poller"]
    G --> H["Evict productCard, pricePreview, summaries"]
    H --> I{"Eviction succeeded?"}
    I -- "Yes" --> J["Ack/mark processed"]
    I -- "No" --> K["Retry with backoff + alert"]
    K --> G
```

**Mandatory requirement:** Both the source update and the outbox insert must join the **same supported Couchbase transaction**. Updating the source via out-of-transaction raw SDK calls while inserting the outbox via Template breaks transactional protection.

### 12.2. Illustrative Outbox Schema

```json
{
  "eventId": "evt-4cc1a1",
  "eventType": "PRODUCT_PRICE_CHANGED",
  "aggregateId": "product::tenant-42::P1001",
  "tenantId": "tenant-42",
  "sku": "P1001",
  "oldCategoryId": "keyboards",
  "newCategoryId": "keyboards",
  "occurredAt": "2026-11-25T10:00:00Z",
  "status": "PENDING",
  "attempts": 0
}
```

This is a sample schema. `eventId` must be unique; workers need status/lease/attempt metadata. If ordering matters, include a domain version/sequence. **Couchbase CAS is not a monotonically increasing wall-clock order**—never compare CAS numbers numerically to order events.

### 12.3. Consumers Must Be Idempotent

Evicting the same key multiple times is harmless: evicting an already-absent key is normally a safe no-op. Consumer design:

1. Receive an outbox/broker event with a unique ID.
2. Derive the exact cache names and logical keys for affected read models.
3. Evict; emit outcome/latency metrics.
4. Ack / mark processed only after policy-compliant completion.
5. On timeouts or unknown outcomes, retry safely with backoff and bounded concurrency.
6. After repeated failures, route to a dead-letter backlog with alerts and replay tooling.
7. Deduplicate events, handle ordering when needed, and avoid broad wipes when targeted keys suffice.

Never **ack** an event merely because an SDK request was dispatched; follow the provider's response contract and SLO.

### 12.4. Outbox Does Not Completely Eliminate Stale Caches

Even with durable events, latency exists between commit and consumer eviction, and an in-flight miss can still repopulate stale data after eviction. When absolute freshness is mandatory, add **version fencing**, read the source directly at critical decision points, or avoid caching that read path.

Outbox raises **eventual invalidation reliability**, not linearizability.

## 13. Read/Write Contention: Stale Repopulation After Eviction

A fundamental race:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Cache
    participant S as Source
    participant B as Writer B
    A->>C: get(key)
    C-->>A: MISS
    A->>S: load ProductDocument
    S-->>A: old price=159900
    B->>S: commit price=149900
    S-->>B: success
    B->>C: evict(key)
    C-->>B: evict complete
    A->>C: put old price=159900
    Note over C: Stale entry reappears
```

**Core point:** Evicting the right key after commit does not guarantee every subsequent read sees the new price if an older miss was already in flight.

### 13.1. Mitigation Layers

| Measure | What It Helps | What It Does Not Guarantee |
| --- | --- | --- |
| Short TTL | Caps lifetime of stale entries | Does not prevent races |
| `afterCommit` eviction | Stops readers from loading pre-commit data after eviction | Does not block earlier in-flight reads |
| Outbox + retry | Recovers from eviction errors/crashes | Event delivery still has lag |
| Versioned cache key | Isolates snapshots when reliable versions exist | Requires accurate version tracking & invalidation |
| CAS / `@Version` | Protects source writers | Does not lock cache readers |
| `@Cacheable(sync=true)` | Reduces stampedes per provider capability | Not a cross-pod distributed lock by default |
| Read-your-writes bypass | Caller who just mutated reads source directly | Does not apply automatically to other callers |
| Skip cache on critical decisions | Eliminates stale view risk | Adds source read cost |

**Never promise:** "`transactionAware()` makes stale caches impossible." It aligns cache operations with commit timing, not across independent concurrent cache misses.

### 13.2. `@CachePut` Also Has Write-Ordering Races

Suppose A updates the price to 149900 and B updates it to 139900. If both `@CachePut` their returned DTOs and cache puts arrive **out of order relative to source commits**, A's put can land after B's, leaving 149900 cached while the source holds 139900.

Consider:

- Evicting instead of putting so the next read loads the latest source.
- Embedding source revision/version in payloads with version fencing.
- If write-through is mandatory, enforcing ordering or compare-and-set on cache entries with tests—never assuming source SDK CAS protects a separate cache entry automatically.
- Reading the source directly at decision time for final prices or inventory.

### 13.3. `allEntries` Eviction Does Not Solve Races for Free

Clearing an entire cache drops existing stale entries, yet an in-flight miss can still write stale data right after the clear. It also triggers mass misses and stampedes against SQL++ aggregations and remote dependencies. When mutations have scoped dependencies, prefer targeted key eviction with reliable delivery.

## 14. Failure Matrix: Source and Cache Can Succeed or Fail Independently

A request can hit a cache exception **after the source already committed**. Without separating outcomes, client retries can trigger duplicate side effects.

| Source | Eviction | Consequence & Handling |
| --- | --- | --- |
| Unchanged | No eviction needed | Baseline |
| Commit succeeded | Eviction succeeded | Next read misses and reloads source |
| Commit succeeded | Eviction failed | Cache can stay stale; needs retry/event/metrics/TTL |
| Commit succeeded | Eviction skipped by external writer | Add event/outbox or bound staleness |
| Rollback | Eviction deferred | Properly discarded per transaction-aware contract |
| Rollback | Evicted prematurely | Unnecessary misses; risks re-caching old source |
| Commit outcome ambiguous | Eviction unclear | Verify source state/idempotency; never retry blindly |
| Commit + eviction succeeded | In-flight reader re-puts old copy | Stale repopulation; add version fencing/TTL |
| One cache evicted, another failed | Read models diverge | Retry per cache name/key |
| Cache timeout after mutation | Unknown if physical eviction completed | Monitor and reconcile; never assume source rolled back |

### 14.1. Post-Commit Exceptions Cannot Roll Back Committed Source Documents

Once a commit succeeds, an exception thrown by post-commit eviction **does not** revert the source transaction. Distinguish them clearly in logs/traces:

```text
source_commit_outcome  = SUCCESS | ROLLBACK | AMBIGUOUS
cache_evict_outcome    = SUCCESS | FAILURE | NOT_ATTEMPTED
outbox_event_status    = PENDING | PROCESSED | RETRY
```

If clients see a post-commit error and retry the mutation, idempotency and source outcome verification are mandatory—especially for non-repeatable side effects.

### 14.2. Never Conflate Source Timeouts with Cache Timeouts

- **KV mutation timeout:** Mutation may have succeeded; inspect via idempotency/CAS/status.
- **Cache eviction timeout:** Source may have committed; stale cache may persist.
- **SQL++ timeout after miss:** No valid result to cache; never turn into not-found.
- **Transaction commit timeout:** Outcome may be ambiguous; verify and reconcile.
- **Post-commit evict failure:** Never report the source rolled back or "not updated".

A catch-all `catch (RuntimeException e) { return Optional.empty(); }` is a severe bug turning infrastructure errors into fake 404s.

## 15. Testing Transaction-Aware Caching Within Its True Scope

Verify two distinct layers: (1) whether Spring Cache actually defers operations until `afterCommit` and discards them on rollback; (2) whether source mutations and audits actually participate in the Couchbase transaction.

### 15.1. Verifying the Real `CacheManager`

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.CacheManager;
import org.springframework.data.couchbase.cache.CouchbaseCacheManager;

@SpringBootTest
class CacheProviderConfigurationTest {

    @Autowired
    CacheManager cacheManager;

    @Test
    void usesCouchbaseCacheManager() {
        assertThat(cacheManager)
                .isInstanceOf(CouchbaseCacheManager.class);
        assertThat(cacheManager.getCache(
                "catalog.product-card.v1"))
                .isNotNull();
    }
}
```

Checking the manager class alone does not prove `transactionAware()`, scope/collection/TTL, or live transaction synchronization. Verify those in the next tests.

### 15.2. `TransactionTemplate`: Commit and Rollback

This test requires a Spring context with a Couchbase-compatible `PlatformTransactionManager` and a transaction-aware `CacheManager`. **Do not annotate the test method itself with `@Transactional`** if Spring Test rolls it back by default; let `TransactionTemplate` own the commit.

```java
package com.example.catalog.cache;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class CacheEvictionTransactionTest {

    @Autowired CacheManager cacheManager;
    @Autowired PlatformTransactionManager transactionManager;

    private Cache cache;
    private TransactionTemplate tx;

    private final String key =
            ProductCacheKeys.product("test-tenant", "P1");

    @BeforeEach
    void prepare() {
        cache = cacheManager.getCache("catalog.product-card.v1");
        assertThat(cache).isNotNull();
        tx = new TransactionTemplate(transactionManager);
        cache.evict(key);
    }

    @Test
    void evictIsDeferredUntilCommit() {
        cache.put(key, new ProductCard("P1", "Old", 159900));

        tx.executeWithoutResult(status -> {
            cache.evict(key);
            // Eviction registered but not yet executed physically.
            assertThat(cache.get(key)).isNotNull();
        });

        // TransactionTemplate has committed.
        assertThat(cache.get(key)).isNull();
    }

    @Test
    void evictIsDiscardedOnRollback() {
        cache.put(key, new ProductCard("P1", "Old", 159900));

        tx.executeWithoutResult(status -> {
            cache.evict(key);
            status.setRollbackOnly();
        });

        assertThat(cache.get(key)).isNotNull();
    }
}
```

**Prerequisites:** The cached DTO serializes/deserializes cleanly via the real transcoder; the manager has `transactionAware()`; test keyspace is isolated from production; transaction synchronization is active. On a non-transaction-aware manager, asserting an intra-transaction hit will typically fail.

### 15.3. Integration Test for Source + Audit with Real Rollback

Using `ProductDocument`, `PriceAuditDocument`, and `TransactionalPriceWriter` from Section 9:

1. Create a product with the old price and warm the card cache.
2. Intentionally fail the audit insert inside the transaction after `products.save`.
3. Verify neither product price nor audit committed, and the prior cache entry remains intact upon rollback.
4. Run the command cleanly and confirm both price and audit commit together.
5. Verify eviction ran after commit and subsequent reads miss and load the new price.

Inject faults into **operations genuinely inside the transaction**—never use out-of-transaction raw SDK writes assuming rollback reverts them.

### 15.4. Outer Transactions and Advice Ordering

Scenario:

```text
OuterService @Transactional:
  - calls InnerWriter (with @CacheEvict)
  - InnerWriter returns normally
  - OuterService throws RuntimeException
  - Outer transaction rolls back
```

Expected behavior when properly configured: source rolls back, and deferred cache eviction does **not** run. If the cache was cleared prior to rollback, inspect bean proxies, transaction synchronization, transaction manager, advice ordering, and `REQUIRES_NEW`.

### 15.5. Immediate Operations Have Separate Contracts

Test `Cache.evictIfPresent` and `Cache.invalidate` independently. They do not carry deferred semantics like `Cache.evict`/`Cache.clear` in Spring's transaction-aware decorator. When deferral is required, never swap in immediate APIs without careful justification and testing.

## 16. Business, Multi-Cache, and Multi-Instance Test Matrix

| Test | Expected Verification |
| --- | --- |
| First / second reader call | Miss → hit; source queried only on miss |
| Writer updates price | Source updated; old card cache evicted |
| Two tenants with same SKU | Evicting A never deletes or leaks B |
| CAS conflict | Failing writer does not report success |
| Method throws before save | Default post-invocation eviction does not run |
| Source saves, notification throws | Detects source changed while cache stayed un-evicted |
| `@Caching` two caches | Both product card and preview keys evicted; tracks partial failure |
| Move category | Evicts both old and new categories |
| Outer transaction rollback | Deferred cache eviction discarded |
| Transaction commit | Cache evicted after commit |
| Two `@CachePut` writers | Detects out-of-order puts causing staleness |
| Reader miss before writer commit | Reproduces stale repopulation after evict |
| External SDK/batch update | Local annotations skipped; events/TTL govern staleness |
| Two pods sharing cache keyspace | Pod B observes Pod A's eviction via backend |
| Outbox crash/replay | Zero lost events; consumer idempotent |
| Schema/cache name change | v1/v2 writers/readers never misread DTOs |

### 16.1. Testing Annotations Through Spring Beans

```java
@Autowired ProductCardReader reader;
@Autowired ProductPriceWriter writer;

// Pseudo-code: source and permissions are already set up.
var first = reader.card("tenant-42", "P1001");
var hit = reader.card("tenant-42", "P1001");

writer.changePrice("tenant-42", "P1001", 149900);

var reloaded = reader.card("tenant-42", "P1001");

// Assert price, final cache miss, and repository invocation count.
```

Calling through the proxied Spring bean is mandatory. `new ProductCardReader(repository)` or `this.annotatedMethod()` inside the same class bypasses both caching and transaction advice.

### 16.2. Controlled Race Test

Use latches/barriers rather than `Thread.sleep`:

```text
A: cache miss, reads source price 159900, pauses before cache put
B: updates price to 149900, commits, and evicts exact key
A: resumes, puts old DTO 159900 into cache
C: cache hit receives 159900 -> stale
```

This demonstrates the **limits** of cache-aside, not a failure of annotations to solve races by themselves. When staleness is unacceptable, add version fencing or bypass caching for that flow and test the solution.

### 16.3. Testing External Writers

Modify a document via the Couchbase Java SDK or a batch job from a separate process. Spring writer cache advice **does not run**. Verify your event/outbox/invalidation consumer handles it, or verify staleness remains within the approved TTL SLA.

## 17. Read Models from SQL++: Indexes, Old/New Categories, and Query Caches

A `category-summary` may be computed with SQL++:

```sql
SELECT p.categoryId, COUNT(*) AS total
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId AND p.published = TRUE
GROUP BY p.categoryId;
```

The source query needs a matching secondary index, `EXPLAIN` verification, and business-appropriate scan consistency. When `categoryId` changes `keyboards → accessories`, invalidate both:

```text
categorySummary[tenant-42::keyboards]
categorySummary[tenant-42::accessories]
```

If you only evict the new category, the old category overcounts by one. Capture both old and new categories from the source document into the command outcome or outbox event—never trust an old category supplied by the client.

**`REQUEST_PLUS` does not automatically refresh cache hits**: SQL++ runs only when the `@Cacheable` method executes. Similarly, CAS protects source mutations without automatically evicting summary caches.

### 17.1. Paginated / Sorted / Filtered Lists

Changing title, price, or published status can shift an item across multiple pages of a cached query result. Identifying a single key to evict is not always straightforward. Consider:

- Short TTLs for volatile list queries.
- Versioned query-cache namespaces keyed by an explicit domain revision token.
- Dependency tracking when filter/query spaces are bounded.
- Event/outbox consumers computing affected query keys.
- Not caching list queries whose invalidation cost exceeds caching benefits.

Never run `allEntries=true` across all query caches on every product edit unless scope and cost are explicitly approved.

## 18. Post-Commit Operations and Incident Handling

| Metric / Event | Purpose |
| --- | --- |
| `source_update_total{outcome}` | Distinguish success, conflict, timeout |
| `transaction_commit_total{outcome}` | Track commit, rollback, ambiguous |
| `cache_evict_total{cache_name,outcome}` | Track eviction requests and failures |
| `cache_evict_after_commit_delay_ms` | Lag between commit and eviction |
| `cache_get_total{cache_name,outcome}` | Hit, miss, error |
| `cache_stale_detected_total` | Detect cached DTOs diverging from source |
| `outbox_pending_count` | Pending outbox events |
| `outbox_oldest_pending_age_seconds` | Backlog lag |
| `outbox_retry_total{reason}` | Alert on failing providers |
| `source_load_after_miss_total` | Source load triggered by invalidations |
| p95/p99 get/put/evict and source read | Measure latency and regressions |
| `cas_conflict_total` | Concurrent writes / retries |
| `security_denied_total` | Separate authorization denials from cache errors |

Never put raw SKUs, tenants, user IDs, or full cache keys into metric labels. Track cache name, version, operation, outcome, and safe correlation IDs.

### 18.1. Runbook: Source Changed, Cache Still Stale

1. Verify the source document via a KV read in the exact bucket/scope/collection/tenant.
2. Confirm the commit outcome rather than relying solely on HTTP status codes.
3. Inspect cache name, key, prefix, and TTL used by the hitting reader.
4. Check whether the writer went through a Spring proxy or an external SDK/batch path.
5. Verify `transactionAware()`, active transactions, advice ordering, and outer transactions.
6. Check for cache eviction errors, pending outbox events, or consumer backlogs.
7. If keys mismatched, fix the shared generator and add a regression test.
8. If eviction failed, retry/replay events with backoff and idempotency.
9. If a race occurred, reproduce the miss/commit/evict/put timeline—never merely wipe the cache and declare it fixed.
10. For sensitive or time-critical data, temporarily bypass caching per runbook.

### 18.2. Never Clear Whole Cache Regions Carelessly

`Cache.clear()` in Couchbase can require indexes and RBAC permissions while placing load on the collection. Clearing all entries also triggers simultaneous SQL++ miss storms against the source. Prefer `Cache.evict(key)` for scoped mutations.

## 19. Production Checklist

- [ ] Source of truth, read models, and staleness SLAs are defined per cache.
- [ ] Readers, writers, and consumers share identical key generators, cache names, and tenant isolation.
- [ ] Authorization runs prior to cache hits, not solely inside `@Cacheable` bodies.
- [ ] Every source mutation maps all affected cache keys and read-model dependencies.
- [ ] `@CacheEvict` executes through Spring bean proxies without self-invocation.
- [ ] Default post-invocation eviction is understood **not** to equal post-commit eviction automatically.
- [ ] `beforeInvocation=true` is avoided on mutations unless race/rollback risks are evaluated.
- [ ] `allEntries=true` is strictly deliberate with load, index, and permission checks completed.
- [ ] `@CachePut` writes valid DTOs only after publishable source outcomes.
- [ ] CAS conflicts are handled cleanly without unbounded retries.
- [ ] Multi-document mutations share a valid Couchbase transaction context.
- [ ] Active `CacheManager` is Couchbase-backed with `transactionAware()` where needed.
- [ ] Tests cover `afterCommit`, rollbacks, outer transactions, propagation, and advice ordering.
- [ ] `Cache.evictIfPresent` is never confused with deferred eviction.
- [ ] `afterCommit` listeners are never blindly layered over transaction-aware decorators without testing.
- [ ] Recovery exists when source commits succeed yet cache eviction fails.
- [ ] Durable invalidation uses an idempotent outbox/consumer with retries and alerts.
- [ ] External writers, multiple instances, and stale repopulation races are tested.
- [ ] Source consistency (CAS / SQL++ `REQUEST_PLUS`) is never mistaken for cache invalidation.
- [ ] Cached prices/stock are never the sole source at payment decision points.
- [ ] Metrics exist for hits/misses, evict errors, outbox lag, p95/p99, plus an operational runbook.

## 20. Comprehensive Lab

Use a dedicated test Couchbase cluster with `appdata.catalog.products`, `appdata.catalog.price_audits`, and `appdata.cache.entries`; never run clears or fault injection in production.

1. Build a `@Cacheable` reader and demonstrate miss → hit.
2. Build a default `@CacheEvict` writer, update a price, and read the fresh value.
3. Test two tenants with identical SKUs and verify eviction does not affect or expose the other tenant.
4. Have two writers race on the same source CAS version and observe optimistic locking conflicts.
5. Simulate a successful source save followed by a notification exception in a non-transactional method: observe the stale cache.
6. Compare `beforeInvocation=true` vs. `false` when the method throws.
7. Test `allEntries=true` in the test keyspace and measure cost against single-key eviction.
8. Use `@Caching` to evict both card and preview caches and verify keys in both caches.
9. Add the audit document, enable `@Transactional`, and verify real commit and rollback behavior.
10. Use `TransactionTemplate` to verify deferred eviction and rollback discard.
11. Call the writer inside an outer transaction and roll back the outer transaction; inspect cache state.
12. On supported versions, test `REQUIRES_NEW` and verify which transaction commits.
13. Trigger self-invocation bypassing cache and transaction advice, then fix it with a separate bean.
14. Test `@TransactionalEventListener(AFTER_COMMIT)` and contrast local callbacks with durable events.
15. Write an outbox event alongside the source mutation; simulate consumer crash, replay, and idempotent eviction.
16. Fail eviction on one of two caches and exercise metric-backed retries.
17. Coordinate reader miss / commit / evict / stale put to reproduce stale repopulation.
18. Compare `@CachePut` vs. eviction when two writers execute out-of-order puts.
19. Update a source document via external SDK/batch and confirm local Spring annotations do not fire.
20. Build a SQL++ category summary and evict both old and new categories upon category moves.
21. Configure `REQUEST_PLUS` on miss queries and explain why cache hits skip the query.
22. Create a product after a negative `NOT_FOUND` hit and evict the marker to prevent stale 404s.
23. Measure source commits, cache evictions, outbox backlog, and p95/p99 latencies.
24. Document a mutation → affected caches → policy → retry/alert table for a real workflow.

### Self-Check Questions

1. Does default `@CacheEvict` run after the method returns or after transaction commit?
2. Does `beforeInvocation=true` always delete immediately in Couchbase when the cache manager is transaction-aware?
3. How do `Cache.evict` and `Cache.evictIfPresent` differ regarding deferral?
4. Why must keys between readers and writers match identically?
5. When changing a product's category, why must both old and new category keys be evicted?
6. How can `@CachePut` leave a cache stale via out-of-order writes?
7. What advice-ordering risks arise when `@Transactional` and `@CacheEvict` sit on the same method?
8. Which advice layers can self-invocation bypass?
9. If an outer transaction rolls back after an inner method returns, what should happen to the cache?
10. What does `REQUIRES_NEW` commit vs. outer rollback imply for invalidation?
11. If source commit succeeds and eviction fails, can the failure roll back the source?
12. Does `transactionAware()` make source writes and cache updates strictly atomic?
13. Is `@TransactionalEventListener(AFTER_COMMIT)` durable if the process crashes?
14. What advantages does an outbox have over local callbacks, and why must consumers be idempotent?
15. Why can an outbox still experience stale repopulation?
16. Does source `@Version`/CAS automatically delete cache entries?
17. Does SQL++ `REQUEST_PLUS` execute on `@Cacheable` hits?
18. Why do commit/rollback tests require a real transaction manager and Couchbase cluster?
19. Which metrics distinguish commit failures from eviction failures?
20. When is skipping caching altogether better than maintaining complex invalidation?

## Official References

- [Spring Framework — Declarative Annotation-based Caching](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html).
- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html).
- [Spring Framework — TransactionAwareCacheDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/transaction/TransactionAwareCacheDecorator.html).
- [Spring Framework — Cache API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/Cache.html).
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html).
- [Spring Data Couchbase — Caching](https://docs.spring.io/spring-data/couchbase/reference/couchbase/caching.html).
- [Spring Data Couchbase — CouchbaseCacheManager Builder](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/cache/CouchbaseCacheManager.CouchbaseCacheManagerBuilder.html).
- [Spring Data Couchbase — Couchbase Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html).
- [Spring Data Couchbase — Template operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html).
- [Couchbase Java SDK — KV operations/CAS](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).

> **Limitations:** Syntax and behavior depend on Spring Framework, Spring Boot, Spring Data Couchbase, and Couchbase Java SDK/Server versions; verify transaction managers, propagation/rollback attributes, advice ordering, immediate vs. deferred cache operations, and reactive context behavior against your pinned dependencies. Snippets were not compiled or integration-tested during STEP 4. Completing **STEP 4** Knowledge authoring does not replace **Content QA STEP 6**, transaction/concurrency testing, or production security review.
