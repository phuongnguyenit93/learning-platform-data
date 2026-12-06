# Tracking Relationships Between Source Records and Derived Results

> **Chapter:** Invalidation  
> **Module:** DATA_CACHING

A product can appear in a product-detail cache, category lists, search results, leaderboards, and summary reports. When a product's price changes, deleting only the detail key is not enough: **derived results** may also become wrong. To invalidate accurately without wastefully wiping the entire cache, the system needs to know **which source records affect which cached results**, including cases where a record *did not previously appear* in a result but satisfies the filter after an update.

This lesson belongs to the **DATA_CACHING** module, focused on designing caches that cut latency and database/API load while ensuring correctness, freshness, and capacity. The core focus is modeling and tracking **dependency relationships between source records and derived data**, then applying them to cache key design, TTLs, invalidation, eviction, cache stampede prevention, distributed caching, and implementations with Caffeine, Redis, and Spring Cache.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the dependency graph **source record → derived result → cache key** and determine the impact scope of a write operation.
2. Distinguish dependencies by **existing IDs**, **result sets/queries**, **groups**, and **aggregations**.
3. Choose a relationship-tracking strategy: direct mapping, reverse index, tags/namespaces, generation/versioning, or controlled TTLs.
4. Handle inserts, updates, deletes, group moves, and changes to filtering/sorting attributes without missing keys.
5. Design post-commit invalidation, prevent races with loaders, and synchronize across instances.
6. Measure invalidation latency, affected key counts, stale hits, origin load, and the memory footprint of dependency metadata.

## 2. Why Can a Single Write Invalidate Many Cache Keys?

Suppose the database holds a record:

~~~json
{
  "id": 42,
  "tenantId": "acme",
  "categoryId": "keyboard",
  "price": 159000,
  "stock": 12,
  "active": true
}
~~~

The application caches multiple views over the same product dataset:

~~~text
tenant:acme:product:42
tenant:acme:category:keyboard:page:1:sort:price
tenant:acme:search:active:true:price:max200000:page:1
tenant:acme:category:keyboard:count
tenant:acme:homepage:top-products
tenant:acme:inventory:total-by-category
~~~

If `price = 259000` is updated, at minimum the following can happen:

- **Product detail** must show the new price.
- **Price-sorted lists** may shift the product's position and alter pages.
- **Filter results for `price <= 200000`** may no longer include the product.
- **Leaderboards/top products** may reorder if ranking scores depend on price.
- **Category product counts** may remain **unchanged** if only price changed; invalidation is not necessarily required.
- **Total inventory** may remain **unchanged** if only price changed and the sum formula does not use price.

Therefore, you cannot default to a rule like "product changed ⇒ delete all caches." You must identify **which fields changed** and **which fields each result depends on** to balance accuracy against reload cost.

## 3. Distinguishing Source Data and Derived Results

**Source data** is the authoritative state in a database, API, or data-management system. A **derived result** is a value produced from one or more sources, such as a joined DTO, filtered/sorted query output, count, revenue total, or report.

| Entity | Example | Dependency Type |
| --- | --- | --- |
| Source record | `products(id=42)` | Original data updated within a transaction. |
| Detail DTO | `ProductDetails(42)` | Directly depends on product 42, possibly plus price/promotion tables. |
| Category list | `keyboard?page=1&sort=price` | Depends on the **set of records** matching category, conditions, and ordering. |
| Search result | `active=true, price<=200000` | Depends on a **predicate**; membership can change when data changes. |
| Count | `count(keyboard)` | Depends on set state, especially inserts/deletes/group moves. |
| Revenue report | `revenue(tenant=acme, day=...)` | Depends on many orders/transactions and aggregation rules. |

Logical graph:

~~~mermaid
flowchart LR
    P[products:42] --> D[ProductDetails:42]
    P --> L[Category keyboard - sorted pages]
    P --> S[Search active and price range]
    P --> H[Homepage ranking]
    P --> C[Category count]
    O[orders for tenant acme] --> R[Revenue report]
    P -. If calculation uses product info .-> R
    D --> K1[Cache detail key]
    L --> K2[Cache list keys]
    S --> K3[Cache search keys]
    H --> K4[Cache homepage key]
    C --> K5[Cache count key]
    R --> K6[Cache report key]
~~~

Arrows represent **potential dependencies**; they do not mean every product update must invalidate every node. A good mechanism inspects the **change type** or **modified fields**, without optimizing so aggressively that relationships are missed.

## 4. Direct Dependencies vs. Query Dependencies: The Core Difference

### 4.1. Dependencies by Already-Present ID

Cache `product:42` holds data from `products.id = 42`. If the record changes or is deleted, identifying the affected detail key is straightforward.

A list result can also record the IDs it currently contains:

~~~text
category:keyboard:page:1 -> [product:10, product:42, product:67]
~~~

When product 42 changes price, lists currently containing it likely need updating or invalidation. However, merely storing "which IDs the list contains" **is not enough** to cover query results.

### 4.2. Dependencies by Predicate, Including Previously Absent Records

Suppose you cache the result of:

~~~sql
SELECT id, price
FROM products
WHERE tenant_id = 'acme'
  AND active = TRUE
  AND price <= 200000
ORDER BY price ASC
LIMIT 20 OFFSET 0;
~~~

Product 99 costs `249000`, so it is **not in the cached list**. When its price drops to `179000`, it starts **matching the predicate** and may belong on page 1.

If the system only invalidates lists that previously contained ID 99, it **fails to delete this list** because ID 99 was never present. This is a *missing membership dependency* bug.

**Conclusion:** for set-based queries, dependencies must be tracked at the **query domain/predicate/group** level, not only by current member IDs. This is especially critical for **INSERT**, **DELETE**, foreign-key/category changes, active flags, and filter criteria.

### 4.3. Dependencies on Ordering and Pagination

If a list is sorted by price, a price update can move a product from page 3 up to page 1. In that case:

- Page 1 may gain a product.
- Page 3 may lose a product.
- Page 2 may also change due to positional shifts under `LIMIT/OFFSET`.

Never assume you only need to invalidate the page that previously held the record. With dynamically ordered pagination, you sometimes must invalidate **the entire query/page group** or share a generation across the result set.

## 5. Relationship Model: From Source Records to Dependent Caches

There are two fundamental directions of linkage:

~~~text
Forward dependencies:
  cacheKey -> {source records / domain groups / predicates}

Reverse dependencies:
  sourceRecordOrGroup -> {cacheKeys}
~~~

Example of a reverse index:

~~~text
dep:record:tenant:acme:product:42
  -> {
       "tenant:acme:product:42",
       "tenant:acme:category:keyboard:page:1:sort:price",
       "tenant:acme:homepage:top-products"
     }
~~~

A product update can look up the cache keys in that set to delete them. However:

1. The index must be updated whenever cache keys are created, replaced, expired, or evicted.
2. Query-dependent keys **cannot be fully determined solely from already-present IDs**.
3. One product can belong to countless search results across filters and pages.
4. Index metadata itself consumes memory and can drift out of sync.
5. When caches are built concurrently with source change events, races between **registering dependencies** and **publishing entries** must be prevented.

Consequently, exact per-ID tracking works best for **small, stable, enumerable** dependency sets, whereas dynamic queries typically require a **group/tag/generation** strategy.

## 6. Four Dependency-Tracking Strategies

| Strategy | Relationship Representation | Pros | Cons / Prerequisites |
| --- | --- | --- | --- |
| **Direct key** | Record ID → fixed key | Simple, fast deletion, minimal metadata. | Insufficient for lists, search, and aggregates. |
| **Reverse index** | Source ID/group → set of existing cache keys | Precisely invalidates multiple known results. | Metadata overhead; struggles with new query members; requires cleanup/race control. |
| **Dependency tag or group** | Source change → cache group needing refresh | Fits categories, tenants, daily reports; avoids storing every ID–key edge. | Can over-invalidate, causing more post-update misses. |
| **Generation/version in key** | Cache key embeds source group version | Bump generation so old keys are no longer read. | Old keys occupy memory until TTL/eviction; needs shared version source, race handling, and ordering. |

### Simple Decision Tree

~~~mermaid
flowchart TD
    A[Identify a source change type] --> B{Affects only identifiable direct keys?}
    B -->|Yes| C[Invalidate or update direct key]
    B -->|No| D{Small, manageable set of derived keys?}
    D -->|Yes| E[Reverse index / registry of dependent keys]
    D -->|No| F{Can group into sensible tags / groups?}
    F -->|Yes| G[Invalidate group or increment generation]
    F -->|No| H[Finite TTL + refresh + revisit data structure]
    C --> I[Test consistency and freshness]
    E --> I
    G --> I
    H --> I
~~~

Strategies can be **combined**, such as deleting the detail key directly while incrementing the generation for category lists. Not every place needs a fully persisted dependency graph.

## 7. Determining Changes From Before-and-After Write Data

A change event is more informative than merely emitting "product 42 was updated." To determine affected groups, include **before and after data** or at least dependency-relevant fields:

~~~json
{
  "eventId": "evt-0123",
  "type": "ProductUpdated",
  "tenantId": "acme",
  "productId": 42,
  "old": {
    "categoryId": "keyboard",
    "price": 159000,
    "active": true
  },
  "new": {
    "categoryId": "accessory",
    "price": 149000,
    "active": true
  },
  "version": 9
}
~~~

For example, when a product **moves from keyboard to accessory**:

- Product 42's detail key changes.
- The `keyboard` list group must drop the product; the `accessory` group may need to add it.
- Counts for both categories may change.
- Queries filtering by price/active may change membership, ordering, or both.
- Aggregated dashboards by category may change.

If you look only at `new.categoryId = accessory` without knowing the old value, the system may **miss the keyboard cache**. If you look only at cache keys currently holding product 42, it may **miss an accessory query that does not yet contain that product**.

### Basic Operations and Affected Scopes

| Change | Relationships to Inspect |
| --- | --- |
| **INSERT** | Queries **that could start containing** the new record; group indexes/counts/aggregates. |
| **UPDATE display attribute** | Direct key and results using that field. |
| **UPDATE filter/sort attribute** | Both old result set, new result set, and shifted pages. |
| **UPDATE foreign key/category** | **Both old and new groups**. |
| **DELETE** | Detail key, queries containing the record, related counts/aggregates. |
| **Multi-record changes in one transaction** | Merge dependency sets to avoid redundant invalidation waves. |

Old/new information must come from the authoritative transaction/source; never guess old state from the cache because the cache may already be stale.

## 8. Designing Cache Keys to Simplify Relationship Discovery

A cache key serves both as a data identifier and as a way to group dependent results:

~~~text
product:v2:tenant:acme:id:42
category-page:v3:tenant:acme:category:keyboard:sort:price:page:1
search:v4:tenant:acme:filter:8ce0...:sort:price:page:1
summary:v1:tenant:acme:day:2026-12-05
~~~

Practical rules:

1. Always isolate **tenant** and any context affecting results/permissions.
2. Canonicalize filters/sorts/pages so equivalent requests produce the same key; do not depend on arbitrary parameter order.
3. Include a schema/version when payload structure or calculation logic changes.
4. Separate prefixes by data type to simplify metrics and per-type TTL/capacity policies.
5. **Do not rely solely on pattern-scanning keys** to discover dependencies on write: wide scans consume I/O, may miss items, and introduce operational risk.

For search filters with many dynamic conditions, hashing filters keeps key length compact, yet the hash itself **does not reveal which records the query depends on**. Add metadata/tags/groups or accept bounded TTLs rather than trying to infer relationships from key names.

## 9. Reverse Index: Tracking Which Cache Keys a Source Record Feeds

Suppose an application caches a few known result types and wants to delete the exact keys related to product 42. It can store a dependency set in Redis:

~~~text
Data cache:
  cache:product:tenant:acme:id:42
  cache:homepage:tenant:acme

Reverse dependency set:
  dep:product:tenant:acme:id:42
      -> cache:product:tenant:acme:id:42
      -> cache:homepage:tenant:acme
~~~

Illustrating Redis commands:

~~~redis
SET cache:product:tenant:acme:id:42 '{"id":42,"price":159000}' EX 300
SET cache:homepage:tenant:acme '{"topIds":[42,7,13]}' EX 180

SADD dep:product:tenant:acme:id:42 cache:product:tenant:acme:id:42
SADD dep:product:tenant:acme:id:42 cache:homepage:tenant:acme
EXPIRE dep:product:tenant:acme:id:42 600

# When product 42 changes, fetch registered keys.
SMEMBERS dep:product:tenant:acme:id:42

# Application deletes returned keys (concrete illustration).
DEL cache:product:tenant:acme:id:42 cache:homepage:tenant:acme
~~~

**This is a conceptual example, not a complete production protocol.** Separate `SET` and `SADD` commands do not form a consistent transaction with the database, and the 600-second TTL on the reverse set is purely illustrative.

### Issues to Solve Before Taking a Reverse Index to Production

- **Register before or after writing the entry?** If a cache value is published before its dependency is recorded, an event arriving right then can miss the entry.
- **Cleaning stale edges:** entries that expire via TTL or get evicted yet remain in the reverse set create **stale dependencies**. Without cleanup, the index grows unboundedly.
- **Index TTL:** the reverse set should not expire **before** any entry it protects; yet a refreshed value with an extended TTL may outlive the original index. Re-register/renew index TTL properly.
- **Edges across many records:** a top-products page may depend on hundreds of records; storing every edge bloats metadata.
- **Adding new members:** a reverse index by ID **does not see** a record that just started matching a filter after previously being absent.
- **Load vs. invalidation races:** an old loader can register a dependency or write a cache entry **after** the delete event has already run.
- **Permissions, tenants, and sensitive data:** avoid storing raw filters containing secrets in the index; manage prefixes per tenant.

When entry creation and index registration must be atomic **within Redis**, you can use suitable Lua scripts/Redis transactions; however, this atomicity **does not extend to the external database**. To guard against races with source updates, you still need versions/generations or an additional consistency protocol.

## 10. Tag or Group Dependencies: Solving Query Membership

A simpler alternative to storing every ID–query edge is defining **dependency groups**:

~~~text
tag:tenant:acme:product:42
tag:tenant:acme:category:keyboard
tag:tenant:acme:category:accessory
tag:tenant:acme:products-active
tag:tenant:acme:catalog-search
tag:tenant:acme:inventory-summary
~~~

Rules for choosing tags by event type:

| Event | Groups to Consider |
| --- | --- |
| Product 42 description changed | `product:42` and any groups displaying descriptions. |
| Product 42 price changed | `product:42`, price-sorted category pages, price-filtered/sorted searches. |
| Product moved keyboard → accessory | **Both keyboard and accessory** groups, counts, and related searches. |
| New active product created | Lists/categories/searches/counts that may include the new record. |
| Product deleted | Detail key, lists containing the product, aggregated results. |

Tags can be implemented as **lists of keys to delete**, **generation tokens**, or group-based index structures. Not all caching libraries support tags natively. When tag APIs are absent, the application designs its own mapping or uses versioned keys.

**Trade-off:** one event may invalidate **many results that did not actually change**, increasing misses; yet this is generally safer than **missing** stale caches in freshness-sensitive domains. Choose group granularity based on key counts, reload cost, and write frequency.

## 11. Generation/Version in Keys: Rotating Namespaces Instead of Listing Keys

For thousands of pages/filters in the same category, listing every key to `DEL` can be costly. One solution is storing a **data-group generation** and embedding it into the cache key.

~~~text
Current generation for keyboard: 7

category-page:tenant:acme:keyboard:g7:sort:price:page:1
category-page:tenant:acme:keyboard:g7:sort:price:page:2

Database commits a product change affecting keyboard.
Application increments the keyboard group generation to 8.

New requests look up:
category-page:tenant:acme:keyboard:g8:sort:price:page:1

g7 keys are no longer used by new requests even though they remain in Redis.
~~~

Redis example:

~~~redis
# Initialize generation at provisioning time (assumed already present).
SET gen:tenant:acme:category:keyboard 7

# Before constructing the cache key, the application reads the active generation.
GET gen:tenant:acme:category:keyboard

# After the source transaction commits successfully and invalidation is needed.
INCR gen:tenant:acme:category:keyboard
~~~

Correctness requires every request reading the same group to obtain a **sufficiently fresh generation**, rather than continuing to use an old local generation without a synchronization policy. If both Redis and Caffeine are used, caching the generation inside each JVM can prolong exposure to old-version keys.

### What Does This Mechanism Solve?

- Eliminates enumerating/deleting all old query keys on the write path.
- New records **never previously in the result** still cause the query group to reload, resolving the gap in existing-ID indexing.
- Multiple queries can be bundled under a sensible tag; changing the tag affects all keys in the group.

### Costs and Limitations

- **Old keys do not disappear automatically:** `g7` versions occupy memory until TTL/eviction/cleanup. Finite TTLs are essential.
- **Generational cold misses:** upon incrementing generation, `g8` keys do not exist yet; stampedes may occur without single-flight/refresh controls.
- **Tag breadth:** incrementing generation for the entire catalog on a minor edit causes excessive misses.
- **Delayed events:** if generation increments only after an event is processed, caches may keep returning the old generation during **the window between commit and event handling**.
- **Reading stale source data:** a loader reading a lagging replica even under a new generation can store stale content. Generations do not fix source inconsistency.
- **Multiple tags:** if a query depends on multiple groups, the key must include all corresponding tokens or an overarching generation covering them; never rotate one token while forgetting the other group.

### Races When Loading Under Generations

Safer flow:

1. Read generation `g` **before** building/loading the result.
2. Build the cache key carrying `g`; read or load data.
3. Before publishing the result, verify generation is still `g` if policy requires preventing stale fills.
4. If generation changed, do not blindly store the result under a new-generation key; either discard the result, reload, or let the old `g` key expire.

**Note:** checking and then writing as two separate commands still leaves a **race between check and write**. When strong guarantees are needed, use atomic check-and-write in the same cache store, fencing tokens, or a versioned protocol. If you always write to **the key containing the generation read before loading**, a subsequent generation change ensures the old key is ignored by requests querying the new generation, even if the old entry gets created.

## 12. Collecting Dependencies While Building Results

Some systems record dependencies **dynamically** as the loader executes. For instance, a homepage loader reads featured IDs from the database and fetches each product's details:

~~~text
Homepage loader:
  1. Read current ranking.
  2. Read products {42, 7, 13}.
  3. Build homepage payload.
  4. Write dependency metadata:
       source:product:42 -> homepageKey
       source:product:7  -> homepageKey
       source:product:13 -> homepageKey
       group:ranking:tenant:acme -> homepageKey
  5. Publish/cache result under consistency protocol.
~~~

**Why also record `group:ranking`?** Because when product 99 suddenly breaks into the top list, the old homepage **never read product 99**. Indexing only read IDs cannot know the current ranking must change. A query result's dependencies are not just the returned rows, but also **predicates, ordering, limits, and the source set capable of influencing selection**.

### Atomicity When Publishing Results

Suppose an invalidation event arrives between building the data and writing dependencies. If dependencies are not registered yet, the event may delete **the wrong/incomplete keys**, and the loader still writes the stale copy to cache.

Defenses:

- Capture **version/generation** before loading and check conditions upon publishing.
- Write payload + dependency metadata via an atomic operation **within the same cache store** when feasible.
- If atomic cross-store transactions are impossible, use post-commit invalidation, fencing tokens, retries, and bounded TTLs.
- Clean up metadata when entries expire or are evicted; avoid retaining reverse edges forever.

Do not lock the database and Redis inside a distributed transaction just for a simple case unless cost and consistency requirements have been evaluated. Versioning and TTLs are usually easier to operate, provided **the exact guarantee level is documented**.

## 13. From Source Change to Invalidation: Commit Time and Reliability

A write should not emit invalidation as if data changed **before the database commits successfully**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Write service
    participant DB as Database
    participant E as Event / Outbox
    participant K as Cache / Generation
    U->>S: Update product 42
    S->>DB: Begin transaction, write change
    S->>DB: Commit
    DB-->>S: Commit succeeds
    S->>E: ProductChanged old/new, version
    E->>K: Invalidate keys or bump group generation
    K-->>E: Processing complete
~~~

The diagram shows the **logical order**. If publishing occurs after commit via a plain call, the process may crash **right after commit but before sending the event**. When eventual delivery must be guaranteed, use:

1. **Transactional outbox:** write the event row **in the same database transaction** as the source data, then have a worker deliver events with retries.
2. **Change Data Capture (CDC):** read committed changes from the database transaction log and turn them into invalidation events.
3. **`AFTER_COMMIT` listener:** useful for triggering post-commit invalidation within one process, though **alone it does not guarantee durable delivery across crashes**.

Events typically require `eventId`, tenant, change type, old/new keys/tags, and an appropriate version or commit timestamp. Consumers must handle **duplicate** events safely; when events arrive out of order, version logic must prevent overwriting newer data.

### Source Failures and Cache Failures Are Different

If the database commits but Redis times out, **source data has changed**. Never disguise this as a "database rollback." Separate logs/metrics, retries, dead-letter/alerts for overruns, and fallback TTLs are needed when bounded staleness is acceptable. For data needing strong transactional correctness, use an authoritative source rather than treating asynchronous invalidation as an instant guarantee.

## 14. Spring Cache: Direct Key Deletion vs. Query Result Deletion

Spring Cache provides `@Cacheable` and `@CacheEvict` for specific keys via expressions. Example:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto detail(String tenantId, Long productId) {
        return repository.findDetail(tenantId, productId);
    }

    @Cacheable(cacheNames = "categoryPages",
               key = "#p0 + ':' + #p1 + ':' + #p2 + ':' + #p3")
    public List<ProductDto> categoryPage(
            String tenantId, String category,
            int page, long generation) {
        return repository.findCategoryPage(tenantId, category, page);
    }
}
~~~

In `categoryPage`, the `generation` parameter must be fetched from a properly shared/synchronized version source **before calling the method through the Spring proxy**. It participates in the cache key, not necessarily in the SELECT query. Changing the category generation causes new calls to use a different key. If code **calls the method on `this` within the same bean**, default cache proxies may not apply, so test the actual call path.

Example of direct detail-key invalidation using `CacheManager`:

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    public void invalidateDetail(String tenantId, Long id) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Missing productDetails cache");
        }
        cache.evict(tenantId + ":" + id);
    }
}
~~~

`@CacheEvict(cacheNames = "productDetails", key = "...")` can also delete a direct key. However, an annotation on `productDetails` **cannot infer** which `categoryPages`, searches, counts, or reports used product 42. Those are **business relationships**, requiring event handlers, reverse indexes, tags, or generations as covered above.

### Spring Post-Commit Event (Condensed Example)

~~~java
public record ProductChanged(
    String tenantId, Long productId,
    String oldCategory, String newCategory) {}

@Component
public class ProductCacheEvents {
    private final ProductCacheInvalidator invalidator;
    private final GroupGenerationService generationService;

    public ProductCacheEvents(
            ProductCacheInvalidator invalidator,
            GroupGenerationService generationService) {
        this.invalidator = invalidator;
        this.generationService = generationService;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        invalidator.invalidateDetail(event.tenantId(), event.productId());
        generationService.bumpCategory(
            event.tenantId(), event.oldCategory());
        if (!event.oldCategory().equals(event.newCategory())) {
            generationService.bumpCategory(
                event.tenantId(), event.newCategory());
        }
    }
}
~~~

`GroupGenerationService` is a hypothetical abstraction implemented by the application using Redis or a suitable generation store. The example covers only **the detail key and category groups**, not other searches/reports. Handlers must add relationships for each change type. An `AFTER_COMMIT` listener avoids touching caches on transaction rollback, yet **does not guarantee delivery across crashes**; when durability is needed, use outbox/CDC. If category can be null, handle nulls per contract instead of calling `equals` unsafely.

### Local Caffeine vs. Shared Redis

If Spring Cache uses **`CaffeineCacheManager`**, a single `evict` deletes only within **one JVM**. Other instances keep old copies until they receive an invalidation event or TTL expires. With **`RedisCacheManager`**, multiple instances can share Redis keys; yet if an L1 local cache also exists, deleting Redis alone **does not clear L1**. Scope must be controlled across all tiers.

## 15. Caffeine and Redis in Distributed Systems

A common architecture:

~~~text
Request
   |
   v
Local Caffeine L1 (per instance)
   |
   v
Shared Redis L2
   |
   v
Database / Upstream
~~~

Consider a product update:

1. Database commits the new version.
2. Invalidation event is emitted/persisted durably.
3. Redis deletes or changes generation for related groups.
4. Each Caffeine instance receives notification to remove related L1 entries or let TTL expire per policy.
5. New read requests load the updated version from the source if no valid cache entry exists.

If an instance misses the event, L1 can still return an old copy even though Redis is up to date. Risk-reduction measures include **short L1 TTLs**, shared versions/generations, event consumers with replay/reconciliation, or accepting a defined staleness window. Never advertise "invalidating Redis suffices for all tiers" when local caches are present.

### Never Treat a Cache Hit as Proof of Consistency

A cache hit only means the key exists in the cache and is deemed valid by the provider under internal rules. It does not prove the version matches the database. For critical data such as transactional inventory, quotas, or permissions, verify against the authoritative source or an appropriate consistency mechanism at decision time.

## 16. Read–Write Race: Stale Repopulation

Even when invalidation events are processed properly **after commit**, a loader that started earlier can write back an old result:

~~~text
T1  Reader A misses cache, starts SELECT and gets snapshot version 8.
T2  Writer B commits product version 9.
T3  B invalidates detail and related groups.
T4  Reader A finishes loading and writes version 8 into cache.
T5  Reader C may hit version 8.
~~~

**This is the stale repopulation bug.** Deleting the key at T3 does not stop a late `SET` at T4.

Measures by guarantee level:

- **Generation in key:** loader writes to the key tagged with the generation read **before loading**; post-invalidation requests use the new generation and ignore old keys.
- **Version compare-and-set / fencing token:** publish results only if version/generation remains valid, using atomic check-and-write in the cache store where needed.
- **Serialize loads and updates over the same scope:** can require a complex protocol; local locks do not protect other nodes.
- **Finite TTL + invalidation:** bounds stale lifetime, though staleness caps hold only when source freshness and deadlines are controlled accordingly.

Specifically with **generations**, if a loader reads from a lagging replica after generation incremented, the result can still be stale despite the key carrying the new generation. Evaluate database/replica consistency and event publication ordering.

## 17. Dependency Accuracy and Operational Cost

Dependency tracking has two symmetrical failure modes:

| Error Type | Example | Consequence |
| --- | --- | --- |
| **Under-invalidation** | A search not containing product 99 is skipped when product 99 becomes eligible. | Serves wrong/stale results, violating freshness. |
| **Over-invalidation** | Every price change wipes the entire catalog cache. | Miss rate rises, heavy origin reloads, possible stampedes. |

In many systems, **under-invalidation poses greater correctness risk**, yet chronic over-invalidation can strip away caching benefits. Aim for a scope conservative enough to be right, yet narrow enough to stay efficient.

### Metadata Cost

Suppose there are 100,000 cached queries and each registers an average of 50 source IDs:

~~~text
100,000 × 50 = 5,000,000 logical dependency edges
~~~

That is **5 million relationships**, before counting key/set/metadata storage overhead, TTLs, or cross-node duplication. If query keys live 2 minutes while the reverse index lives for hours, stale metadata accumulates. Therefore:

- Measure dependency edge counts per key and per source.
- Clean metadata on key expiration/eviction, or design TTLs that do not drop live entries.
- Cap max edges and use groups/tags for high-fan-out relationships.
- Do not track individual ID–query edges when dynamic membership conditions leave them **incomplete anyway**.

**A perfectly exact dependency graph can cost more than the caching gains it yields.** When ad-hoc queries are highly diverse, choose short TTLs, coarse generation groups, or optimize origin queries instead of trying to track every edge.

## 18. Measuring Freshness and Invalidation Effectiveness

Track the following metrics:

| Metric | Question to Answer |
| --- | --- |
| `invalidation_events_total` by change type | How many source changes need processing? |
| `invalidation_keys_total` by cache group | How many cache keys does each event invalidate? |
| `dependency_edges` or index size | How is dependency metadata memory growing? |
| `generation_bumps_total` | Are any groups rotating versions too often? |
| **Commit-to-invalidation lag p50/p95/p99** | How long after commit does the cache start avoiding old copies? |
| **Event retries / dead-letter / backlog** | Are events failing or stuck? |
| **Stale-hit / version mismatch** | Are stale versions served past business limits? |
| **Cache hit/miss, origin loads** | Is invalidation causing excessive misses and reloads? |
| **Single-flight joins / load failures** | Are stampedes happening when a query group invalidates? |
| **Cache memory / eviction** | Are generations bloating old-version keys? |

Do not measure only **`DEL` counts**: that tells nothing about stale hits, missed queries, or whether L1 instances have converged. Nor measure only hit rate: a high hit rate can still serve old versions.

### An Experiment Comparing Two Strategies

Suppose a system holds 20,000 search keys; on each product change:

- **Clear-all strategy:** 20,000 keys affected, triggering heavy misses afterward.
- **Category-generation strategy:** only old/new categories rotate versions; fewer keys miss if queries are properly grouped.

Measure under the same traffic: affected key count, origin QPS, p95/p99 request latency, memory of old keys, event processing time, freshness, and stale hits. If searches span across categories, category-group strategies **are insufficient** unless search keys carry suitable generations or are invalidated separately.

## 19. Source-Change Test Matrix

| Scenario | Relationships to Reflect | What to Verify |
| --- | --- | --- |
| Product 42 description edited | Detail key and places showing description | Do not wipe unrelated counts unnecessarily. |
| Product 42 price changed | Detail, price sorts/filters, ranking per formula | New query results have both right **membership and order**. |
| Product 42 moves keyboard → accessory | **Old and new** groups | Both lists/counts refresh. |
| Product 99 newly matches filter | Queries that previously **lacked** ID 99 | Do not miss invalidations based on old membership. |
| INSERT new product | Queries that may contain new record, counts | Do not rely solely on reverse index by new ID. |
| DELETE product | Detail, lists, aggregates, negative cache | Do not serve old entry past freshness budget. |
| Loader running during invalidation | Pre/post-commit read tasks | No policy-violating stale repopulation; generations checked. |
| Two events arrive out of order | Generation/version and event ID | Old event does not overwrite newer cache. |
| Duplicate event processed | Invalidation idempotency | No corrupted data or unnecessary version inflation. |
| Cache evicted, reverse index uncleaned | Expired relationships | Index does not grow unboundedly; other entries not missed. |
| One L1 instance misses notification | Multi-tier sync | Proper TTL/replay/reconciliation in place. |
| Redis timeout after commit | Retry/outbox path and error observability | Do not falsely report that DB did not commit. |
| Tenants A and B share product ID | Namespace and isolation policy | No cross-tenant invalidation or data leak. |

For concurrency tests, use barriers/latches to force the sequence **loader gets old copy → writer commits → invalidation → loader writes result**, then verify the served version. Normal sequential read–write tests will not catch this race.

## 20. Applied Exercises

### Exercise A — Product Newly Appearing in Search Results

Query cache `price <= 200000` currently holds products 10 and 20; it does not contain product 99 priced at 250000. Writer changes 99's price to 180000. If a reverse index stores only IDs present in the query, what happens?

**Hint:** the index has no link between product 99 and the query, so it misses the invalidation. Queries capable of gaining new members need predicate/group/generation dependencies.

### Exercise B — Category Move

Product 42 moves `keyboard → accessory`. Why is invalidating only the `accessory` tag insufficient?

**Hint:** the keyboard group must also drop product 42 or update its count; both old and new values must be considered.

### Exercise C — Generation and TTL

The `keyboard` list from `g7` is cached with a 10-minute TTL. After commit, generation switches to `g8`. Are `g7` keys deleted from Redis immediately? Can `g7` still be returned?

**Hint:** old keys may persist until TTL/eviction; compliant requests look up `g8` and ignore `g7`. If an instance retains an old generation, it can still read `g7` — generation sync is required.

### Exercise D — Post-Commit Guarantee

The database commits successfully and then the service crashes before publishing `ProductChanged`. Can you rely solely on `@TransactionalEventListener(AFTER_COMMIT)` to guarantee the event reaches Redis?

**Hint:** no. An after-commit listener is not a crash-durable delivery channel. Consider transactional outbox or CDC, along with retries and duplicate handling.

### Exercise E — Large Reverse Index

A cache holds 300,000 query keys, each containing 100 product IDs. Estimate the number of dependency edges and name two risks.

**Hint:** roughly 30 million logical edges; high RAM consumption, difficult cleanup on expiration, registration races, and still misses new query membership. Consider groups/generations or TTLs.

### Exercise F — Delayed Event Processing

Writer commits version 10 then version 11. Event 11 arrives before event 10. If the consumer uses events to **write values into cache**, what risk appears? What if it only invalidates?

**Hint:** updating cache with event 10's stale payload can regress version 11 back to 10; fencing/versioning is needed. Repeated/late invalidation usually does not write old data, though it can cause extra misses or race with loaders; define idempotency and versioning per policy.

## 21. Design Checklist

- [ ] Maintain a mapping table: data source → changed fields → potentially affected derived result types.
- [ ] Account for **INSERT, UPDATE, DELETE** and old/new values, not just keys containing existing records.
- [ ] Separate **existing-ID** dependencies from **query predicate, ordering, pagination, and aggregate** dependencies.
- [ ] Choose direct keys, reverse indexes, tags, or generations based on fan-out and cost.
- [ ] Avoid scanning the entire Redis keyspace on the routine path of every write.
- [ ] Design dependency-index registration/cleanup and races when publishing cache entries.
- [ ] Emit only committed changes; use retries/outbox/CDC when durable delivery is required.
- [ ] Include event IDs, versions, and idempotent/ordered processing as needed.
- [ ] Guard against stale repopulation (generation/fencing/version or explicit consistency contract).
- [ ] Isolate tenants, permissions, and result parameters in both cache keys and dependency namespaces.
- [ ] Propagate invalidation to all L1/L2 tiers and relevant instances.
- [ ] Configure sensible TTLs/eviction for both cached data and dependency metadata.
- [ ] Protect the origin with single-flight/concurrency limits after a group of keys is invalidated.
- [ ] Measure commit-to-invalidation lag, stale hits, misses/loads, and memory cost.
- [ ] For critical transactional data, still consult the authoritative source at decision time.

## Summary

**Tracking relationships between source records and derived results** is the foundation for **accurately scoped** cache invalidation. For detail keys, ID-based relationships are usually enough. For lists, searches, pagination, and aggregates, you must evaluate **membership predicates, ordering, and data groups**, including records *not yet in the cached result* that may appear after updates. Reverse indexes suit clear, bounded dependencies; tags/group generations suit large, dynamic query sets; TTL is a fallback limit rather than a replacement for invalidation when freshness matters. Every choice must address **commit timing, late/duplicate events, stale repopulation, multi-instance caches, and metadata cost**. Evaluate designs by **actual freshness, stale hits, invalidated key counts, origin load, latency, and memory**, not cache hit rate alone.
