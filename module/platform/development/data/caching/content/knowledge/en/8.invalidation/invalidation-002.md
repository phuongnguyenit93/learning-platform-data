# Key-Level and Key-Group Invalidation

## 1. Real-World Problem: Data Changes While Cache Keeps Returning Stale Results

In the **DATA_CACHING** module, caching reduces latency and data-source query count, yet the system must still control **correctness, freshness, and capacity**. Designing a proper cache key and choosing a reasonable TTL is not enough: when source data changes, affected copies must undergo **cache invalidation** at the appropriate scope.

Suppose a commerce service exposes three APIs:

~~~http
GET /products/42
GET /categories/7/products?page=0&sort=popular
GET /search/products?q=keyboard&page=0
~~~

Data might be cached as:

~~~text
product-summary:v2:tenant=t17:id=42
category-list:v2:tenant=t17:category=7:page=0:sort=popular
search-list:v2:tenant=t17:q=keyboard:page=0
~~~

When product 42 changes its name, the **detail record** and possibly **lists** containing that name need to be refreshed. When a product moves from category 7 to 9, lists for **both the old and new categories** may be affected. Deleting too little shows users stale data; deleting every cache on every edit slashes hit rate and forces the database to reload too much.

This lesson in the **Invalidation** chapter focuses on two levels of control: **by a specific key** and **by a group of related keys**. After this lesson, you should be able to explain the impact scope of an update, choose an invalidation mechanism suited to Caffeine/Redis/Spring Cache, understand concurrency bugs, and measure real-world impact.

## 2. Three Invalidation Scopes to Distinguish

| Invalidation Level | Example | When Appropriate | Cost/Risk |
| --- | --- | --- | --- |
| **Single key** | Delete `product-summary:t17:42` | A detail view depends directly on a single entity | Precise and cheap; easy to overlook dependent lists or aggregates |
| **Key group** | Delete all pages/sorts of `category-list:t17:category=7:*` | Many variants share a dependency on one category, tenant, filter, or dataset | Requires managing group membership and handling races when creating new keys |
| **Entire cache** | Delete all entries of cache `productList` | Broad changes, small caches, or rarely updated data | Simple logic; causes cold cache, stampedes, and higher source load if used frequently |

**A key** identifies one stored value. **A group** is a set of keys sharing a business dependency, such as the same category or same tenant; a group does not necessarily match a key-string prefix. **An entire cache** refers to the scope of a cache name/region or an instance depending on the API, not all of Redis.

For instance, one product can appear in multiple groups: category 7, promotional lists, search results, and a "featured products" page. Thus, relying solely on the prefix `product:42` cannot find every dependent copy.

### Invalidation Differs from Expiration and Eviction

- **Invalidation:** the application proactively marks or deletes copies when it knows source data changed; this can occur even before TTL expires.
- **Expiration (TTL):** a copy becomes invalid upon exceeding its time-to-live; it is a retention limit, not an accurate signal that the source just updated.
- **Eviction:** the cache removes entries due to memory/entry limits and policies such as LRU/LFU; it does not reflect whether source data is right or wrong.

A frequently accessed entry can still be **stale** if the product name just changed. Eviction does not solve staleness, and TTL can only cap staleness duration under a defined policy.

## 3. Start From the Dependency Map, Not From the Delete Command

Before writing invalidation code, determine **which data sources** produce each cache entry. Record variants by tenant, language, page, sort order, or view permissions.

Example dependency table:

| Source Data Event | Detail Key | List Groups to Review | Notes |
| --- | --- | --- | --- |
| Product 42 renamed in tenant t17 | Product 42 detail | Current category, name search, suggestions showing name | Lists may embed a copy of the name |
| Product 42 moves from category 7 to 9 | Product 42 detail | **Categories 7 and 9**, related search/filter groups | Requires both **before** and **after** update context |
| Product 42 deleted | Product 42 detail and negative cache (if any) | All lists/aggregates containing 42 | Remove cached copies containing the deleted entity |
| New product added to category 7 | New detail key if any | Category 7 lists, related pagination/sorts | Lists that never included the new product still need refresh |
| Vietnamese translation edited | Detail variant `lang=vi-VN` | Lists rendered in Vietnamese | Locale fallback may depend on that translation |
| Promotional price changed | Values containing computed price | Promotion/price-sorted groups | May require stricter freshness than descriptions |
| Resource access permission changed | Personalized entries if any | Permission-shared projections | Authorization must be checked at an authoritative source |

**Rule:** the groups to invalidate are derived from **result dependencies**, not solely from API paths or cache names.

Relationships can be represented as a diagram:

~~~mermaid
flowchart TD
    P["Product 42 changes"] --> D["Detail cache 42"]
    P --> C7["Old category group 7"]
    P --> C9["New category group 9"]
    P --> S["Affected searches"]
    P --> A["Related collections/aggregates"]
    D --> R["Next read loads new version"]
    C7 --> R
    C9 --> R
    S --> R
    A --> R
~~~

If you cannot pinpoint exactly which search lists are affected, you may opt for broader-region invalidation or use a **revision/namespace** for the entire result set, measuring the hit rate and memory costs.

### Keys Must Be Consistent From Write Time to Delete Time

Example valid keys:

~~~text
product-summary:v2:tenant=t17:id=42
category-list:v3:tenant=t17:category=7:lang=vi-VN:page=0:sort=popular
~~~

In implementation, build keys using **a single canonical function**, including trusted tenant, ID, effective locale, and every factor that alters the value. If cache reads use `t17:42` while deletes use `42`, invalidation will fail to locate the entry to remove.

Never take tenant or authorization roles directly from unvalidated query parameters. Isolating data by tenant in the key is only a secondary safeguard; authorization must still run when needed, even on a cache hit.

## 4. Exact Single-Key Invalidation

This is typically the simplest approach when an update affects only one cached record. A cache-aside lifecycle:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    W->>DB: Write new version
    DB-->>W: Commit succeeds
    W->>C: Evict(key)
    R->>C: Get(key)
    C-->>R: Miss
    R->>DB: Read new data
    DB-->>R: New result
    R->>C: Put(key, result)
~~~

The diagram illustrates the **desired order**. In practice, updating the DB and deleting from cache **do not occur in a single atomic transaction**; you must handle the gap between commit and evict, deletion failures, and concurrent read requests.

### 4.1. Spring Cache: `@CacheEvict(key = ...)`

Suppose a query service caches a `ProductSummary` by tenant and ID:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

You can declare a key-eviction method:

~~~java
@Service
public class ProductCacheCommands {
    @CacheEvict(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1"
    )
    public void evictOne(String tenantId, long productId) {
        // Spring Cache performs eviction through the proxy.
    }
}
~~~

Calling `evictOne("t17", 42)` through the **Spring bean/proxy** instructs the cache to remove key `t17:42`. By default, `@CacheEvict` runs after the method returns successfully, depending on Spring interceptor ordering; placing the annotation directly on a `@Transactional` method **does not automatically guarantee eviction happens after DB commit** due to interceptor/proxy ordering.

For applications requiring clear ordering, separate transactional updates from **post-commit invalidation**. Also note that calling an annotated method from **within its own class** (self-invocation) may bypass the proxy cache interceptor.

### 4.2. Ensuring Invalidation Only Runs After Commit

Below is **a Java sketch for Spring Boot**; imports, repository classes, and domain data types are omitted. Each class/record belongs in its own Java file:

~~~java
public record ProductChanged(String tenantId, long productId) {}
~~~

~~~java
@Service
public class ProductWriter {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductWriter(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String tenantId, long productId, String newName) {
        repository.rename(tenantId, productId, newName);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

~~~java
@Component
public class ProductInvalidationListener {
    private final CacheManager cacheManager;

    public ProductInvalidationListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productSummary");
        if (cache != null) {
            cache.evict(event.tenantId() + ":" + event.productId());
        }
    }
}
~~~

Meaning: only when the transaction producing the event commits successfully does the listener evict the corresponding entry. If the transaction rolls back, the event triggers no invalidation from this listener. The example uses `CacheManager` to make the operation explicit; which cache beans exist and whether Redis or Caffeine is used depends on application configuration.

**Critical limitation:** in-process events and `AFTER_COMMIT` listeners **are not crash-durable**. If the application dies right after commit and before deleting the cache, old data may persist. An exception in the listener also cannot "undo" an already completed DB commit. When reliability is required, consider a **transactional outbox** (writing the event in the same DB transaction and having a worker publish it), idempotent event handling, retries, and TTL as a fallback barrier.

## 5. Group Invalidation: A Key Group Is a Business Concept

Consider the list endpoint `GET /categories/7/products` with multiple paginated, sorted, and localized variants:

~~~text
category-list:v3:tenant=t17:cat=7:page=0:sort=name:lang=vi-VN
category-list:v3:tenant=t17:cat=7:page=1:sort=name:lang=vi-VN
category-list:v3:tenant=t17:cat=7:page=0:sort=price:lang=vi-VN
category-list:v3:tenant=t17:cat=7:page=0:sort=name:lang=en-US
~~~

After adding or removing a product in category 7, **multiple pages** can change because pagination and sorting shift product positions. Deleting only the key of the page currently holding that product is not necessarily enough.

Name the group semantically, for example:

~~~text
group = category-list | tenant=t17 | category=7
members = all pages/sorts/locales containing category 7 lists
~~~

There are four common ways to clear a group. Choose based on key count, update frequency, and freshness requirements, as each has trade-offs.

### 5.1. Approach A — Clear an Entire Cache Region

Spring Cache supports:

~~~java
@CacheEvict(cacheNames = "productList", allEntries = true)
public void evictEveryProductList() {
    // Call via Spring proxy; clears the entire productList region.
}
~~~

`allEntries = true` means deleting **every entry of the `productList` cache**, not just category 7 or tenant t17. This is a reasonable choice when the cache is small, updates are infrequent, or a data change renders all lists stale.

Pros: no need to enumerate group members. Cons: can cause widespread misses, push load onto the DB, and trigger cache stampedes. With Redis, Spring Data Redis's clear behavior also depends on `RedisCacheWriter`'s **batch strategy**; under default settings it may use `KEYS` to identify keys in the region, which is very expensive on large keyspaces. Avoid assuming `allEntries` is always cheap; inspect and configure an appropriate deletion strategy before using it in production.

### 5.2. Approach B — Reverse Index From Group to Keys

Instead of scanning Redis, the application can maintain a set of members per group:

~~~text
Cache entries:
  productList::v3:t17:cat7:page0:sortName:vi-VN
  productList::v3:t17:cat7:page1:sortName:vi-VN

Group index (Redis SET):
  group:index:category:t17:7
      -> [productList::v3:t17:cat7:page0:sortName:vi-VN,
          productList::v3:t17:cat7:page1:sortName:vi-VN]
~~~

When caching a list, the application writes the entry and registers the key in the index (e.g., `SADD groupKey cacheKey`). When the category changes, read the keys in the index and request their deletion (e.g., `UNLINK`/`DEL`), then clean up the index per policy.

Design details requiring care:

- **Entry write and registration must coordinate safely.** If a writer stores a key after the group was cleared but before registration completes, an old copy can slip back in. Separate sequential commands do not provide atomic guarantees.
- **The index can grow large.** Redis SETs also consume RAM; use sharding, appropriate TTL/cleanup, and avoid `SMEMBERS` returning huge sets in one request. Sets can be iterated in batches when gradual deletion is acceptable.
- **One key may belong to multiple groups.** For example, search results relate to both category and brand; you must register every dependency that could alter the value.
- **A cache entry may expire via TTL while remaining in the index.** Cleanup or index TTL is needed, while ensuring the index TTL does not drop live keys from the invalidation list.
- Redis operations can be coordinated with Lua/transactions within Redis under appropriate constraints, but **do not automatically become an atomic transaction with the DB**. On Redis Cluster, multi-key scripts must also obey same-hash-slot constraints.

Group indexes are useful when you need to delete a known set of keys and membership tracking is relatively stable. For frequent updates, unbounded variants, and high consistency needs, the revision strategy below is often easier to control.

### 5.3. Approach C — Change the Group's Generation/Revision

Instead of deleting individual entries, include the group's **generation** as a component of the cache key:

~~~text
Group: category-list:t17:cat7
Current generation: 18

category-list:v3:tenant=t17:cat=7:gen=18:page=0:sort=name
category-list:v3:tenant=t17:cat=7:gen=18:page=1:sort=name
~~~

After data in category 7 changes and commits successfully:

~~~text
generation(category-list:t17:cat7): 18 -> 19

From the moment readers see generation 19:
category-list:v3:tenant=t17:cat=7:gen=19:page=0:sort=name
~~~

Generation 18 keys remain until TTL/eviction removes them, but **are no longer used by readers once they see generation 19**. Switching generations can be done via a shared counter, such as `INCR` in Redis, with a reliable version management strategy. This is **logical invalidation**: changing key construction to bypass the old group without requiring immediate physical deletion.

Advantage: invalidation cost does not scale linearly with the number of pages, locales, and sorts in the group. Limitations:

1. Readers **must obtain the new generation** before constructing keys. If generation is cached too long in L1, readers continue using generation 18 and return stale data.
2. Old entries still occupy capacity until TTL expires or they are cleaned up. A frequently updated group can spawn many generations and increase memory usage.
3. Counters/revisions must be managed across restarts, failovers, or source syncs to avoid accidentally reusing old generations; unreliable numbering causes readers to use divergent generations.
4. A reader may read old source data during an update transaction. Incrementing generation isolates values created under old generations, but **does not automatically solve all races/event propagation delays** or stale source snapshot reads.

Generation in this example is the **group's content version**; it differs from `v3`, the schema/key-format version. Both can be combined, provided there is a clear policy.

### 5.4. Approach D — Scan Keys by Prefix/Pattern

If all group members share a stable prefix in Redis, they can be iterated in batches using `SCAN MATCH`:

~~~text
SCAN 0 MATCH productList::v3:tenant=t17:cat=7:* COUNT 500
# Continue SCAN with returned cursor until cursor returns to 0.
# Delete discovered keys in batches with UNLINK/DEL as appropriate.
~~~

`SCAN` is an incremental iterator: `COUNT` is only a hint, each call may return few or zero keys; when the dataset changes during iteration, the same key may appear multiple times and there is no atomic snapshot guarantee. Deletion must be idempotent, and one `SCAN` pass must not be assumed to block newly created keys.

**Avoid `KEYS pattern` on large Redis instances serving traffic**, as scanning the entire keyspace can cause substantial blocking. `SCAN` splits up the work but still consumes CPU/network and does not guarantee instant invalidation. Redis Cluster requires handling each node/slot appropriately. For very large caches with strict staleness requirements, generations or explicitly designed member indexes are usually preferred.

Actual key names in Redis may include a prefix from `RedisCacheManager` (such as `cacheName::`), serializers, and escaping; inspect real keys before using patterns. Constrain tenant, category, and encoded segments so you do not accidentally delete other groups.

## 6. Choosing a Strategy by Group Characteristics

| Situation | Starting Approach | When to Change |
| --- | --- | --- |
| Updating one `ProductSummary` by ID | Exact key deletion | If dependent lists/searches/aggregates exist, add group handling |
| Dozens of list keys, very rare updates | Clear cache region or small group index | When broad deletion drives up misses/DB QPS |
| A category with many pages, locales, and sorts | Per-category generation | If old entries must be freed immediately, add cleanup |
| Need to delete exact keys spanning multiple groups | Reverse index group → keys | When the index consumes too much memory or races become hard to control |
| Legacy system with clear prefix but no index | Batched `SCAN MATCH` with progress tracking | When key count is large or staleness requirements tighten |
| Data highly sensitive to correctness | Read from authoritative source or suitable version/consistency mechanism | Do not rely solely on asynchronous invalidation |

Do not treat key prefixes as the sole dependency contract. A product search entry may not contain the product ID in its key yet still be affected when a product is renamed; design group mappings or choose an intentionally broad invalidation strategy.

## 7. Multi-Instance Distribution: Deleting Redis Does Not Delete Caffeine

In a **per-JVM L1 Caffeine → shared L2 Redis → database** deployment, the following can happen:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant DB as Database
    participant R as Redis L2
    participant B as Instance B (Caffeine L1)
    A->>DB: Commit edit to Product 42
    A->>R: Evict Product 42
    Note over B: L1 still holds old value
    B->>B: GET Product 42, L1 hit
    Note over B: Returns stale data without a sync mechanism
~~~

Therefore, you must define the **eviction scope at each tier**:

- **L1 Caffeine:** entries belong to **each JVM process**. In-process events received on A do not automatically execute on B.
- **L2 Redis:** shared keys can be deleted from any instance; subsequent misses at L2 will read the source.
- **Data source:** must read the right tenant and post-commit version; keys across tiers must have compatible semantics.

Options for L1:

1. **Short TTL and bounded staleness acceptance.** Easy to operate; suitable only when allowed by the business contract.
2. **Broadcast invalidation events** by key/group to all instances. Redis Pub/Sub delivers quickly, but offline subscribers **miss lost messages**; combine with TTL/revisions or use durable queues/events if replay is required.
3. **Check shared group generation/revision.** L1 must not continue using values from an old revision beyond the staleness limit; checking revisions also incurs network overhead.
4. **Skip L1 for critical data** if freshness cannot yet be guaranteed.

Note: Spring's `CompositeCacheManager` selects a manager that can provide a cache by name; **by itself it does not implement L1 → L2 → DB read-through or cross-tier invalidation**. True two-tier behavior requires a coordinating adapter/logic or a library with verified eviction, TTL, and error behavior. Do not assume adding two `CacheManager` beans solves consistency.

### Group Events Must Carry Enough Information

When a product moves from category 7 to 9, the event should include **tenant ID, product ID, old category, and new category** (and revision if available). If the listener only knows the new category, it will miss list caches for the old category.

~~~java
public record ProductMoved(
    String tenantId,
    long productId,
    long oldCategoryId,
    long newCategoryId,
    long revision
) {}
~~~

After commit, the consumer can invalidate detail 42, category 7 group, and category 9 group. Deliver events **idempotently**: receiving a duplicate event should produce the same outcome. With `INCR`-style generations, do not blindly increment on every duplicate event if the system requires processing each revision once; use an event ID/dedup or conditional revision-based generation update.

## 8. Race Conditions to Understand Before Trusting Invalidation

### 8.1. A Reloading Miss Can Write Back Stale Data

Consider one read `R` and one write `W`:

| Order | Action | Result |
| --- | --- | --- |
| 1 | R misses cache, reads old `name = A` from DB | R holds A in memory |
| 2 | W commits `name = B` | DB now has B |
| 3 | W evicts detail key | Cache is empty |
| 4 | R writes A into cache after evict | Cache holds **A** again |
| 5 | Next request hits | May serve stale data |

This is a **stale-fill race**. "Evict after commit" only orders the **writer**; it does not lock readers that queried the source earlier.

Depending on requirements, consider:

- **Version/revision on the value:** compare revisions when writing cache; disallow an old version from overwriting a newer one if atomic checks and a reliable revision source exist.
- **Group/entry generation:** readers bind to the known generation; invalidation switches keys to a new generation, so an old copy written into the old namespace is ignored by readers that see the new revision.
- **Per-key load coordination:** reduces concurrent loaders, though a lock alone does not replace version checking while the DB is changing.
- **Data requiring strong consistency:** skip caching or use a read/write path with dedicated consistency guarantees rather than cache-aside with async eviction.

### 8.2. Commit Succeeds but Event Is Lost

If the process dies after DB commit and before evicting Redis, the old copy remains until TTL or longer if expiration is missing. To reduce risk, write events in a **transactional outbox** within the same DB transaction, then have a worker process/retry idempotently and monitor unpublished event counts. A single DB commit still cannot atomically commit Redis and every JVM without an appropriate protocol.

### 8.3. Two Events Arrive Out of Order

W1 updates product to version 11, then W2 updates to version 12. If event 12 arrives before 11, plain `evict(key)` is usually safe regarding **repeated deletion**, whereas mechanisms that **pre-refresh and write values** can let the older event overwrite newer data unless revisions are checked.

If using events to **put values into cache**, require monotonically increasing versions or revision-based compare-and-set; a consumer must not write version 11 over version 12.

### 8.4. Invalidation Succeeds, Followed by Cache Stampede

After clearing a group of 5,000 popular keys, many requests miss immediately and reload from DB simultaneously. Load can be mitigated with narrower invalidation scopes, controlled refreshes, per-key single-flight, source load limits, and staggering/jitter. **Avoid clearing the entire cache on a frequent schedule** if it causes massive load spikes.

Spring `@Cacheable(sync = true)` can support single-flight within the cache provider's scope, but **is not by default a cluster-wide distributed lock**, and cannot be combined with `unless` on the same annotation. Across multiple instances, regulate source load at the appropriate level.

## 9. TTL Is a Fallback Limit, Not a Consistency Guarantee

Suppose `product-summary` has a 120-second TTL and an invalidation event is lost. Under a simple `expireAfterWrite` model, a recently written copy can be served until TTL expires, even if the DB changed immediately afterward.

Items to specify in the data contract:

- **Acceptable staleness:** e.g., public descriptions may lag by tens of seconds, whereas access rights/prices/inventory require different rules.
- **TTL scope:** Redis L2 and Caffeine L1 may have different lifetimes; reading from L2 and assigning a fresh L1 TTL can extend copy age unless remaining TTL is accounted for.
- **Behavior when events are lost:** TTL limits staleness while the cache behaves normally, but does not detect or resolve every race accurately.
- **Behavior on cache failure:** timeouts, bounded fallback, and DB protection; if revisions cannot be verified for critical data, choose the business-safe fallback.

Never use TTL as a substitute for **updated authentication/authorization checks**. When access is revoked, an unexpired entry must not leave a path open for unauthorized access.

## 10. Operational Observability and Validation

A proper invalidation design must be proved by both **correctness** and **system cost**. Do not measure only `DEL` or `UNLINK` command counts.

| Metric Category | What to Measure | Meaning |
| --- | --- | --- |
| Correctness | Stale reads beyond limit; requests still seeing old values after updates | Whether freshness contract is met |
| Propagation | Time from DB commit until L1/L2 stop serving old values | Multi-instance event latency |
| Reliability | Failed invalidation events, retries, outbox lag, consumer lag | Are deletion failures detected and repaired? |
| Scale | Keys deleted per update, keys/group, scan duration | Is invalidation scope overly broad? |
| Performance | API p50/p95/p99, per-tier hit/miss rates, DB reads/s | Does cache clearing raise latency and source load? |
| Capacity | Redis/Caffeine memory, surviving old generations, evictions | Does versioning leave too many old copies? |
| Overload protection | Concurrent DB loads on a hot key, timeouts, circuit breakers | Is there a stampede after invalidation? |

**Quantitative example:** a category has 20 cached pages, each with 3 sorts and 2 locales → up to about **120 variant keys** for that category, excluding filters and tenants. If renaming one product clears the entire `productList` cache of 100,000 keys, the deletion scope can be hundreds of times broader than needed. However, clearing only 120 keys is still insufficient if the product appears in searches/aggregates in other groups. Cross-check against the dependency map.

Build dashboards showing **hit ratio before/after updates**, miss-spike durations, and DB QPS. In Redis, `keyspace_hits` and `keyspace_misses` are instance-level counters, not per-cache-name hit rates. Instrument at the application level if multiple workloads share Redis.

## 11. Mandatory Test Scenarios

| Test | Steps | Expectation |
| --- | --- | --- |
| Single-key deletion | Warm summaries 42 and 43; update 42 | Only 42 reloads; 43 still hits if independent |
| Transaction rollback | Update 42 then force rollback | No post-commit event emitted; cache not deleted by this listener |
| Category change | Move 42 from 7 to 9 with multiple pages/sorts warmed | Detail 42, group 7, and group 9 all serve appropriate versions |
| Multi-language | Warm `vi-VN` and `en-US`; edit Vietnamese translation | Evict variants that actually depend on that translation |
| Multi-tenant | Cache tenants A and B with same ID 42; edit A | B's data is not mixed; group scope does not evict wrong tenant |
| Multi-instance | Warm L1 on A/B and L2 Redis; update on A | B does not stay stale beyond published limit |
| Lost event | Block consumer/event during a commit | Measured retry/replay or TTL fallback kicks in |
| Stale-fill race | Have R read A and pause; W commits B and evicts; R resumes and puts A | Versioning or test detects staleness |
| Multi-key invalidation | Concurrently add new keys and SCAN/delete group | Do not claim scan is atomic; races handled per design |
| Stampede | Evict hot key under 200 concurrent requests | DB loads bounded; cache failure does not crash source |
| Duplicate/out-of-order events | Replay events 11, 12, 11 | Old version does not overwrite new; idempotency holds |
| Redis incident | Redis times out or fails to delete a group | Alerts, retries, and bounded fallback trigger |

For generation-based groups, add tests for **readers holding an old generation in L1**, **Redis restarts**, and **old generation cleanup**. Do not merely assert that the key string contains `gen=19`; verify API responses after updates and interleaved requests across instances.

## 12. Comprehensive Lab Exercise

Build a minimal product service with two read APIs and two write operations:

~~~http
GET   /products/{id}
GET   /categories/{id}/products?page=0&sort=name
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

Requirements:

1. **Design cache keys:** tenant + product ID for summary; tenant + category + page + sort + locale for list if responses depend on those dimensions. Set TTLs according to allowed staleness.
2. **Single-key invalidation:** update product name, evict summary after commit. Use Spring Cache or `CacheManager` and verify read/delete keys match.
3. **Group invalidation:** when changing categories, invalidate both old and new groups, not just a single page. Try one of: region, group index, or generation; explain your choice.
4. **Two-instance deployment:** test Redis L2 and optionally Caffeine L1; verify invalidation events reach each instance, or measure the stale window when using a short L1 TTL.
5. **Test races and failures:** rollbacks, lost events, slow miss loaders writing cache late, duplicate updates, Redis unavailability, and bulk hot-key eviction.
6. **Write a report:** compare accuracy, API p95/p99, hit rate, DB QPS, affected key counts, memory, and invalidation propagation lag before/after improvements.

### Self-Check Questions

- When a product changes category, why must **both old and new groups** be considered?
- Does `@CacheEvict(allEntries = true)` delete only the **`category=7` group** or the entire `productList` cache?
- Why is `@TransactionalEventListener(AFTER_COMMIT)` insufficient to guarantee events are never lost?
- Why does `SCAN MATCH` not guarantee atomic deletion of an entire group?
- How do you prevent a reader that already read an old value from writing stale data back after eviction?
- In L1 Caffeine + L2 Redis, does deleting a Redis key immediately make data fresh across all instances?
- When switching group generation, where do old-generation keys go and how much memory do they occupy?

A solid invalidation strategy has **accurate scope matched to data dependencies**, **ordering aligned with DB commits**, **handling for failures and concurrency**, and **metrics proving its impact**. Deleting too narrowly breaks correctness; deleting too broadly defeats caching. In DATA_CACHING, balance both sides based on business freshness requirements, load capacity, and memory budget.
