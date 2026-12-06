# Determining When a Cached Result Is No Longer Valid

> **Module:** DATA_CACHING · **Chapter:** Invalidation

A result stored in a cache may still exist technically, yet **no longer be permitted to serve a request**. For example, the cache holds a product price of 1,200,000 VND while the database has recorded 1,100,000 VND; a product has moved to another category yet still appears on the old category page; or access permissions have been revoked even though the entry still has TTL remaining. In these situations, the critical question is not just "does the cache key exist?", but **"is this result still valid for the current query and business requirements?"**

In the **DATA_CACHING** module, caching aims to reduce latency and data-source load **while controlling correctness, freshness, and capacity**. This lesson lays the foundation for invalidation: identifying which changes make a result invalid, determining the point in time at which it must be invalidated, enumerating affected entries, and choosing execution mechanisms in Spring Cache, Caffeine, Redis, or a distributed cache.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Define the validity of a cache entry by **content, semantics, authorization, and point in time**, rather than by TTL alone.
2. Identify source events that invalidate **objects, query results, paginated pages, collections, or negative caches**.
3. Distinguish between **DB commit time**, **the time invalidation is applied**, and **the time a request can observe the new data**.
4. Map dependency relationships to decide which keys or key groups must be deleted, updated, or rotated to a new generation.
5. Detect race conditions across cache miss, source write, invalidation, and refresh.
6. Choose a consistency policy and measure **the window during which stale data can be served** in a multi-instance system.

## 2. What Makes a Cached Result Valid?

Suppose the API is:

~~~http
GET /api/products/735?locale=vi
~~~

The user belongs to tenant 17 and the system returns `ProductPublicView`. An entry can be considered valid **for that request** when it satisfies at least the following conditions:

- **Matching identity and scope:** the key and value correspond to `tenantId=17`, `productId=735`, `locale=vi`, and the requested representation.
- **Compatible schema/semantics:** the application can read the value with a compatible contract/serializer; fields still carry their committed meaning.
- **Valid authorization:** the caller is still permitted to read that data, with no permission changes requiring immediate effect.
- **Valid data state:** the value has not been rendered incorrect by a mutation under the endpoint's consistency model.
- **Valid time policy:** the maximum allowed data age has not been exceeded, and no invalidation requires stopping usage before TTL expiration.

This can be conceptualized as:

~~~text
usable(entry, request, now) =
    matchingIdentityAndScope(entry, request)
    AND compatibleSchema(entry)
    AND authorizedForThisRead(request, entry)
    AND notInvalidated(entry)
    AND freshnessPolicyAllows(entry, now)
~~~

This is a **logical definition**, not a built-in function of Redis or Spring Cache. For data requiring strong consistency, verifying `notInvalidated` may require checking a version or source at a trusted authority. If the system accepts *eventual consistency*, it may only guarantee that "old entries will be removed after a defined period."

### 2.1. Remaining TTL Does Not Mean Still Correct

Suppose a key is loaded at 09:00 with a 10-minute TTL. At 09:02, the database commits a price change. Without invalidation, from 09:02 until nearly 09:10, requests may hit the old price. TTL only limits **the lifetime of the copy**; it does not track source mutations.

### 2.2. Expired TTL Does Not Prove Data Is Wrong

Conversely, by 09:10, the product name may **not have changed at all**. An expired TTL still results in a miss by policy, because the system no longer guarantees freshness rather than having proved the data wrong. Some systems use validation/`ETag` or stale-while-revalidate to revalidate; these mechanisms must have a clear contract and must not implicitly treat expired data as valid.

### 2.3. Validity Is Always Tied to the *Query*

If a product changes price but not name, a `ProductNameView` cache containing only the name may remain valid, whereas `ProductPriceView` must definitely be re-evaluated. Similarly, an object cache that does not include category may not change when a product moves categories, but the category page cache will have wrong **membership** and ordering.

Therefore, before invalidating, determine **what the value represents** and **what conditions cause that representation to differ from the correct result**.

## 3. Causes That Make a Result Invalid

| Cause Category | Example | Why Is the Old Result No Longer Valid? |
| --- | --- | --- |
| **Content update** | Name, price, or product status changes | Cached fields differ from the source |
| **Creation or deletion** | Adding a product to a category | Queries/lists/pages/counts and negative caches may be wrong |
| **Relationship change** | Product moves from category 42 → 43 | Membership in both old and new categories changes |
| **Order/ranking change** | Rating score, update date, or priority changes | An item may shift pages or change position |
| **Business computation change** | Recommendation algorithm or price rounding changes | Same input data, but cached result is no longer semantically valid |
| **Permission/scope change** | Access revoked, tenant changed, price group changed | The value may no longer be allowed to be shared or returned |
| **Cache contract change** | DTO `price` changes from number → object | New readers can no longer interpret old bytes properly |
| **Freshness budget exhausted** | Entry exceeds maximum allowed age | No longer servable by policy, even if source change is unknown |
| **Asynchronous source/read path** | Replica/index receives new record late | Cache may be populated from an already stale snapshot from the start |
| **External dependency change** | Exchange rate, tax table, or promotion config changes | Computed result needs refresh even when the main object is unchanged |

**Do not infer invalidation solely from the name of the UPDATED table.** A value may depend on multiple tables, configurations, external services, and user permissions. Conversely, a change that does not affect the fields or semantics of a projection may not require deleting that cache.

## 4. Classify the Cached Unit Before Finding Dependencies

Suppose a commerce service stores four cache types:

~~~text
product-view:v3:t17:id735
search-results:v2:t17:filtersHash=ab9
category-page:v4:t17:c42:sort=newest:p0:s20
featured-ids:v2:t17:locale=vi
~~~

| Unit | Typical Value | When Can It Be Wrong? |
| --- | --- | --- |
| **Object** | `ProductView(id=735, price=...)` | A field in the DTO or permission scope changes |
| **Query result** | ID list, facets, total count by filter | Records start/stop matching the filter; sort or computation changes |
| **Page** | First 20 IDs/DTOs of a category | Inserts/deletes/updates to sort keys shift ordering or count |
| **Collection** | List of "featured products" IDs | An ID is added/removed, ranking changes, or selection rules change |
| **Negative entry** | Sentinel "ID 9999 does not exist" | ID is created, restored, moved in scope, or source returned incomplete results due to replica lag |

For example, moving product 735 from category 42 to 43 can affect multiple items simultaneously:

~~~text
Product 735: category 42 -> 43
   |
   +-- product-view:735         (if DTO contains category)
   +-- category-page:c42:*      (loses a member, pages may shift)
   +-- category-page:c43:*      (gains a member, pages may shift)
   +-- search-results:<filters> (both queries that previously included and excluded 735)
   +-- category-counts          (totals for c42, c43)
   +-- featured-ids             (if selection rules involve category)
~~~

**A common mistake:** Evicting only query caches that currently *contain ID 735*. This is **insufficient**, because once 735 begins matching a new filter, queries that previously **did not contain** 735 have also become wrong.

### 4.1. Dependency Model

A cache can be viewed as a graph:

~~~mermaid
flowchart LR
    P["Product 735"] --> O["ProductView:735"]
    P --> C42["Category 42 membership"]
    P --> C43["Category 43 membership"]
    P --> S["Search results by filter"]
    P --> R["Ranking/top products"]
    C42 --> PG42["Category 42 pages"]
    C43 --> PG43["Category 43 pages"]
    P --> COUNTS["Category counts"]
~~~

Arrows represent **semantic dependencies**, not that the cache must store a reverse-index key for every edge. Invalidation can be executed through specific keys, group generations, short TTLs, or events carrying both old and new metadata.

### 4.2. Where Do Changes Need *Before* and *After* State?

If you only emit `ProductUpdated(id=735, category=43)`, the consumer may not know it needs to evict category **42**. An event used for invalidation should consider including:

~~~json
{
  "eventId": "product-735-change-208",
  "tenantId": 17,
  "productId": 735,
  "sourceVersion": 208,
  "changedFields": ["categoryId", "price"],
  "oldCategoryId": 42,
  "newCategoryId": 43
}
~~~

For systems requiring protection of sensitive data, events should carry only the identifiers/change classifications needed, without broadcasting unauthorized detailed payloads. Old/new metadata helps identify dependent groups, while `sourceVersion` supports handling duplicate or out-of-order events.

## 5. Determining the **Time** of Invalidation

There are at least four milestones worth distinguishing:

~~~text
t0: Entry A is created from source version 100
t1: Transaction writing version 101 begins
t2: Transaction version 101 COMMITS successfully
t3: Invalidation is recorded/emitted
t4: Redis deletes key / bumps generation
t5: Other Caffeine L1 instances receive invalidation
t6: A new request reads source version 101 and writes entry B
~~~

Key point: under a "DB is the source of truth" model, from **t2** onward, A may no longer represent the latest state. However, **not until t4/t5** is the old copy removed from the cache tiers. The interval between these two milestones is the **stale window caused by invalidation latency** if the system allows reads through those tiers.

### 5.1. Why Not Evict Right Before Commit?

~~~text
Writer begins transaction to write price B.
Writer evicts cache while DB still holds A.
Reader R misses cache, reads DB and sees A.
Reader R writes A into cache.
Writer commits B.
=> Cache holds A even though price has changed to B.
~~~

Normally, with cache-aside, invalidation should occur after the source change **commits successfully** to avoid readers reloading an uncommitted snapshot. Even so, this alone does not eliminate races with a reader that started reading earlier.

### 5.2. Evicting After Commit Still Has Races

~~~text
Reader R                         Writer W
-------------------------------- -----------------------------------
cache miss, starts reading A
                                 writes B and commits source
                                 evicts key
R finishes reading snapshot A
R SET key = A
Subsequent request hits A (wrong)
~~~

This is the *stale fill after invalidation* race. Simply moving the evict call to `AFTER_COMMIT` **does not automatically prevent** an older loader from writing A afterward.

### 5.3. When "New Data Must Be Seen" Is Decided by Contract

A system may expose one of the following consistency levels:

| Read Contract | Post-Commit Requirement | Common Approaches |
| --- | --- | --- |
| **Bounded eventual consistency** | May return A for an accepted stale window | TTL/epoch, event invalidation, measuring propagation lag |
| **Read-your-writes** | The writer sees B on subsequent reads | Session token/minVersion, routing reads to a sufficiently fresh source or pending overlay |
| **Strong/read-after-write for all readers** | Reads starting after commit must see B or newer | Corresponding source/version guarantees; do not rely solely on cache-aside + async events |
| **Low-criticality public data** | May serve A while refreshing within max age | Contract-bound SWR/SIE and invalidation |
| **Access control/security** | Revocation must take effect per security policy | Check permissions at a trusted authority, typically without serving stale |

**You cannot promise "immediately fresh" just because TTL is short or because Redis is shared.** Guarantees depend on source write timing, source read consistency, invalidation flow, and mechanisms preventing stale fills.

## 6. TTL, Eviction, and Invalidation Are Different

| Mechanism | Trigger Condition | What Question Does It Answer? |
| --- | --- | --- |
| **TTL / expiration** | Elapsed time since write/load or access per configuration | "Is this entry still within its time limit?" |
| **Eviction** | Capacity shortage, admission/recency/frequency policy | "Which entry gets dropped to free space?" |
| **Invalidation** | A change makes the copy wrong or disallowed | "Which entry is no longer semantically valid?" |
| **Version/generation check** | Inspecting or changing data/group version | "Does this entry belong to the active state/generation?" |
| **Revalidation** | Checking again against the authoritative source | "Is this copy still equivalent to the source?" |

For example, setting a `300s` TTL only limits an entry's lifetime according to the chosen expiration policy. With `expireAfterAccess`, a "hot" key can stay alive indefinitely via reads; to bound age since write, use `expireAfterWrite` or a logical deadline. For a query cache valid only for ranking algorithm version 12, remaining TTL does not make it valid if the algorithm has changed.

### 6.1. Can Stale Be Served Once a Value Is Known to Be Wrong?

*Stale-while-revalidate* (SWR) permits returning an old copy while refreshing within a bounded window; *stale-if-error* (SIE) permits fallback when the source fails per policy. However, once permissions are known to be revoked, an ID is deleted, or a value belongs to an invalidated generation, **SWR/SIE must not be used as a bypass** to serve old data. A system requiring strong consistency may have to avoid caching that read path or require verification against the source.

### 6.2. An Invalidation Event Does Not Equal Immediate Byte Deletion

Bumping a generation causes new readers to use a different key group; old keys may remain in Redis until TTL or eviction. Validity is protected by **ceasing to reference the old keyspace**, not because old bytes were physically deleted immediately. If code still reads old keys directly, the generation mechanism is incomplete.

## 7. Strategies to Transition from Valid → Invalid

| Approach | How It Works | When to Use | Limitations |
| --- | --- | --- | --- |
| **Evict key by ID** | Delete specific entry when object changes | Stable keys, modified object is known | Does not automatically delete related queries/pages/collections |
| **Invalidate by tag/group** | Delete/ignore a dependent cache group | Bounded number of groups, old/new relations known | Completeness of dependencies is mandatory |
| **Generation/epoch** | Increment group version so old keys are no longer read | Lists/pages with many hard-to-enumerate keys | Old keys consume RAM until TTL; requires consistent generation |
| **Update entry** | Write new value from confirmed result | Post-commit payload available, clear 1-to-1 relation | Out-of-order write races; requires version fence |
| **Bounded TTL** | Let old copies expire on their own | Bounded staleness acceptable, complex invalidation | Cannot guarantee "immediately fresh" |
| **Revalidate/source version** | Check ETag/version before trusting entry | Reliable token and tight SLO | Adds source reads/checks, reducing cache benefit |
| **Do not cache read path** | Always read authoritative source | Permissions, payments, high-consistency decisions | Higher latency/source load |

Systems commonly combine **ID-based eviction + group generation + TTL as a safety net**. Not every mutation requires wiping all of Redis.

### 7.1. Why Not Delete by Wildcard Indiscriminately?

Redis keys matching `category-page:t17:c42:*` can span many pages and filters. Scanning and deleting keys one by one can consume significant resources and race with writers. Do not use `FLUSHALL` or `FLUSHDB` to handle a single product change; do not use `KEYS pattern` on large production keyspaces as a routine operation. If key cleanup is required, use a bounded process such as `SCAN` + batched deletion, noting that `SCAN` is not a point-in-time snapshot and may return duplicates; cleanup must be idempotent. For list data requiring fast invalidation, generations can be simpler.

## 8. Version and Generation: How to Avoid Returning Stale Entries?

### 8.1. Contract Version vs. Source Version

~~~text
product-public:v3:t17:id735
               ^^
               contract version: structure/semantics of DTO

value.sourceVersion = 208
                      ^^^
                      source state version
~~~

`v3` does not change every time a product's price changes. A mutation may advance `sourceVersion` from 207 to 208 while keeping cache contract v3. When the application changes its serializer or field semantics, the contract version must be incremented separately.

### 8.2. Group-Level Generation

Suppose category 42 has generation 19:

~~~text
category-gen:t17:c42 -> 19
category-page:v4:t17:c42:g19:p0:s20 -> [735, 812, ...]
~~~

When a product moves into category 42, after commit the system increments generation from 19 to 20. New requests construct `category-page:...:g20:...` and no longer read old `g19` pages. This handles even pages that **did not yet contain** the new product, which have also become invalid.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant G as Generation store
    participant R as Reader
    participant C as Cache
    W->>DB: Update category 42 membership
    DB-->>W: Commit v208
    W->>G: Increment c42 generation to 20
    R->>G: Read current generation
    G-->>R: 20
    R->>C: GET page key g20
    C-->>R: Miss or value from g20
    R->>DB: Load page on miss
~~~

**Note the limitation:** There is a window between DB commit and generation increment; during that window, readers can still obtain g19. If data must always be fresh immediately after commit, stronger coordination/transaction/validation mechanisms are needed. Generations must also be issued at an authoritative point and shared properly across instances, not incremented independently per JVM.

### 8.3. Preventing Old Loaders from Writing Late Results

~~~text
R reads generation g19 and starts loading page.
Writer commits change, generation increments to g20.
R writes loaded page into key with g19.
New requests read generation g20 and do not see the g19 page.
~~~

This case is generally safe **if** all readers fetch the active generation and never fall back to key g19. It still incurs the cost of storing old entries. For caches sharing **the same key** without a generation, CAS/conditional writes or source-version comparisons at write time are required to prevent old values from overwriting new ones.

## 9. Post-Commit Invalidation and Distributed Events

### 9.1. Spring Boot Example: Emitting Events on Write

Illustrative transactional product update method:

~~~java
public record ProductChanged(
    long tenantId,
    long productId,
    long oldCategoryId,
    long newCategoryId
) {}
~~~

~~~java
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
    public void moveCategory(long tenantId, long productId, long newCategoryId) {
        Product product = repository.findByTenantIdAndId(tenantId, productId)
                .orElseThrow();
        long oldCategoryId = product.getCategoryId();
        product.setCategoryId(newCategoryId);

        // Assumes the entity is JPA-managed within the transaction.
        events.publishEvent(new ProductChanged(
            tenantId, productId, oldCategoryId, newCategoryId));
    }
}
~~~

Listener using the **after-commit** phase:

~~~java
@Component
public class ProductCacheInvalidation {
    private final CacheManager cacheManager;

    public ProductCacheInvalidation(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged e) {
        Cache cache = cacheManager.getCache("productPublicViewV3");
        if (cache != null) {
            cache.evict(e.tenantId() + ":" + e.productId());
        }
        // Still must handle generations for old/new categories
        // and dependent queries/pages/collections per actual architecture.
    }
}
~~~

Example assumptions:

- Spring transactions and Spring caching are enabled; imports, repositories, and entities are omitted for brevity.
- The eviction key must **exactly match** the key used by `@Cacheable`.
- The event is published within the active transaction; if the transaction rolls back, the `AFTER_COMMIT` listener does not run invalidation.
- The illustrative listener evicts only the **object cache**; a real system needs invalidation for categories/queries/pages, including the old category.

**Crucial limitation:** In-process events do not guarantee delivery across crashes. The application can commit to the DB and crash before the listener runs, or the listener may fail when calling Redis. With local Caffeine, the listener affects only the **running instance's** cache and does not automatically evict other instances. Thus, this is an **event-flow illustration**, not a strong system-wide synchronization guarantee.

### 9.2. When More Reliable Event Delivery Is Needed: Transactional Outbox

A common approach:

~~~text
DB transaction:
  UPDATE product ...
  INSERT outbox_event(ProductChanged, version, old/new category)
  COMMIT both in the same transaction

Outbox publisher:
  read committed event -> publish to broker -> retry on error

Consumer:
  invalidate Redis / bump generation / broadcast to L1
  record eventId or version to handle duplicates safely
~~~

Outbox reduces the risk of "DB committed but forgot to emit event," yet consumers can still receive duplicates or lag, and the broker/Redis can experience transient failures. Therefore, idempotency, retries, propagation lag monitoring, and supportive TTL/validation are needed.

**Outbox does not by itself guarantee all readers stop serving stale right at commit time.** If the contract requires that, consistency mechanisms on the read path are needed rather than an asynchronous event bus alone.

## 10. Redis, Caffeine, and Multi-Tier Caches

### 10.1. Redis Is a Shared Cache, Not a Complete Invalidation Solution

With Redis as a shared cache, deleting a key in Redis ensures new `GET` calls to Redis do not see that entry. However:

- A request that already read the old value via `GET` before deletion may still be processing and return it after commit.
- A loader experiencing a miss may `SET` the old value **after** the key is deleted.
- An L1 local cache may still hold another copy.
- A query/page cache under another key still holds the old object or list.

Redis does not know the dependency between `product:735` and `category:42:page:0` unless the application models it.

### 10.2. Local Caffeine Across Multiple Instances

~~~text
                +-- API 1: Caffeine L1 --+
Client ---------+                       +--> Redis L2 --> DB
                +-- API 2: Caffeine L1 --+
~~~

API 1 evicting its own L1 does not evict API 2's L1. You can use pub/sub, a message broker, shared generations, or short L1 TTLs as part of the design. For systems that cannot afford missed invalidations, **non-durable** pub/sub alone may be insufficient when instances go offline: upon reconnecting, there must be a mechanism to obtain the current generation or resynchronize.

### 10.3. Multi-Level Caches Have Different Timelines

| Milestone | Redis L2 | API 1 Caffeine | API 2 Caffeine |
| --- | --- | --- | --- |
| Before update | Holds v7 | Holds v7 | Holds v7 |
| DB commits v8 | Holds v7 | Holds v7 | Holds v7 |
| Evict Redis | Miss | Holds v7 | Holds v7 |
| API 1 receives event | Miss | Miss | Holds v7 |
| API 2 receives event | Miss | Miss | Miss |

If API 2 is offline during broadcast or processes events too slowly, it can keep serving v7 longer than committed. Hence the need for a **stale threshold**, propagation lag metrics, and a mechanism to discard old copies when an instance recovers.

## 11. Invalidation and Sensitive Data

A key containing only `productId` is insufficient if data varies by tenant, user, price group, or access permissions. For example:

~~~text
cacheKey = product-price:v2:productId=735
~~~

If tenants A and B have different prices, sharing a key is not just "stale cache" — it is **returning out-of-scope data**. Keys must include all dimensions that determine representation/authorization; permission checks must still run per contract even on a cache hit.

### 11.1. Permission Revocation Is a Special Mutation

Systems requiring immediate permission revocation should not rely on a 5-minute TTL or unguaranteed async events. One approach is checking permissions/permission versions from an authoritative source on every request, or narrowing cache scope to public data that does not vary by permissions. Never use stale data to bypass a `403`/revocation decision.

### 11.2. Negative Caches Must Also Be Invalidated

Suppose at 09:00, `GET product 9999` is confirmed non-existent by the source and writes a `NOT_FOUND` sentinel for 30 seconds. At 09:00:05, an admin creates product 9999 and commits. Without deleting the sentinel, subsequent requests may keep returning 404 even though the product exists. Invalidate on create, or use a very short TTL if business requirements allow eventual consistency. Note that a reader that saw `NOT_FOUND` before commit can still write the sentinel back after invalidation; evaluate this race just like positive caches.

## 12. From Business Requirements to Invalidation Rules

Every cache should have a **validity contract** documented as a table:

| Review Question | Example Answer for `ProductPublicView` |
| --- | --- |
| What does the entry represent? | Public DTO of a product per tenant/locale |
| What does the key include? | `tenantId:productId:locale` and cache contract version |
| What is the source of truth? | PostgreSQL product + localization tables |
| Which fields determine the value? | Name, description, status, publicly displayed price |
| Which events invalidate the value? | Updates to those fields, delete, visibility scope change |
| When must usage stop? | Per staleness budget and invalidation application time |
| What is the invalidation mechanism? | Evict by ID after commit; supported by version/TTL |
| Are there dependent caches? | Related pages/queries/rankings/counts |
| How are multiple instances handled? | Shared Redis; L1 receives events or validates generation |
| Which races must be tested? | Miss before commit, stale fill after evict, late/duplicate events |

For a category page, the contract differs: `sort`, `page`, `size`, filters, permissions, and **membership** all determine the value. Updating individual object caches alone is not enough to keep the page valid.

### 12.1. Impact Matrix for a Mutation

| Mutation | Object | Query/filter | Page/ranking | Collection/count | Negative |
| --- | --- | --- | --- | --- | --- |
| Description changed | Yes if containing description | Yes if searching by description | Yes if page embeds description DTO | Depends on value | Usually no |
| Price changed | Yes | Yes if filtering/sorting by price | Yes if sorted by price | Yes if top list by price | Usually no |
| Category moved | Yes if containing category | Yes, both old and new filters | Yes for old and new categories | Yes, membership/count | Depends on key |
| Record deleted | Yes | Yes | Yes | Yes | May generate new sentinel |
| Record created | Entry did not exist before | Yes, including queries not yet containing ID | May shift pages | Yes | **Yes: delete NOT_FOUND** |
| Schema/computation changed | Cache contract/calculation affected | Depends on query type | Depends on representation | Depends on group | Depends on encoding |
| Permission revoked | Must enforce immediately per permission SLO | Must filter per user/tenant | Must handle proper scope | Must handle proper scope | Do not mix 403/404 with NOT_FOUND |

This table is a guide; in actual design, trace back to the fields and relationships that genuinely build the response.

## 13. Measuring Correctness: Don't Just Count Evictions

A system reporting `cache_invalidation_total=1000` does not prove those 1,000 evictions removed the right entries or that users never read stale values. You must measure:

| Logical Metric | Interpretation | What to Alert On |
| --- | --- | --- |
| `invalidation_events_total` | Mutations emitting events | Mismatch with number of source changes |
| `invalidation_processing_total` | Processed, retry, failed, duplicate | Consumer errors or dropped events |
| `invalidation_lag_seconds` | Time from commit to invalidation applied | Exceeding freshness SLO |
| `cache_entry_version_lag` | Current source version minus served entry version | Detecting stale/regressed data served |
| `stale_response_total` / age histogram | How many stale responses, and how old | Staleness exceeding budget |
| `cache_hit_total` / `cache_miss_total` | Impact on hit rate | Overly broad invalidation causing miss storms |
| `generation_bumps_total` | Group version changes | Bumping at wrong cadence or creating too many old keys |
| `cache_evictions_total` / memory | Entries evicted due to capacity | Unusual spikes after version/generation bumps |
| DB queries/s, connection wait, p95/p99 | Cost paid on refill | Stampede after bulk key deletion |
| Security/correctness checks | Wrong tenant, permission, price, or membership | Never sacrifice correctness for hit rate |

Metric names are illustrative; teams can use Micrometer, OpenTelemetry, or Prometheus. Do not put `productId`/`userId`/full cache keys into metric labels if cardinality is high; investigate via access-controlled and retention-managed traces/logs.

### 13.1. Quantifying the Stale Window

If:

~~~text
DB commit at             09:02:00.000
Redis invalidated at     09:02:00.120
API 2 Caffeine receives  09:02:01.900
~~~

then there is at least a **1.9-second** window from commit until API 2's L1 processes the invalidation. This is an illustrative example, not proof that every API 2 response in that interval was stale. In practice, there are also requests that read before commit and respond after commit, or loaders writing late. For a freshness SLO, clearly define the start time/latency calculation and suitable observation methods, including cases where no event exists.

### 13.2. Overly Broad Invalidation Also Has a Cost

Evicting the entire product cache after one description change can cause widespread "cache coldness," simultaneous misses across requests, and elevated DB p99. The solution is not reducing correctness, but **choosing accurate invalidation scopes**, controlled batch refreshes, concurrency limits, and re-measuring working set and hit ratio.

## 14. Mandatory Test Scenarios

| Case | Setup | Expected Outcome |
| --- | --- | --- |
| DTO field changed | Cache product, update field | Entry for exact ID is invalidated or updated |
| Non-DTO field changed | Update field not affecting projection | Deletion not required if no indirect dependency |
| Category moved | 42 → 43 | Both old/new categories, counts, and pages addressed |
| New product created | Query/page previously lacked ID | Related queries/pages refreshed |
| Product deleted | ID appears in top list | Deleted ID/DTO no longer present within SLO |
| Create after NOT_FOUND | Negative-cache first, create commits | Sentinel does not mask new ID beyond SLO |
| DB transaction rollback | Event created during transaction | Not invalidated as a committed mutation |
| Reader loads before commit | Evict completes, then SETs old value A | Does not serve stale outside contract |
| Writer/consumer crash | DB commits, event not yet emitted | Outbox/retry/TTL enforces designed bounds |
| Duplicate or out-of-order events | Deliver v208 before v207 | Does not regress generation/cache to old version |
| Caffeine L1 misses event | Redis already evicted | L1 does not serve stale past freshness SLO |
| Redis outage | Evict fails | Error recorded and retry/read path enforces policy |
| Schema changed | v3 reader reads v2 bytes | Does not deserialize across incompatible contracts |
| Permission revoked | Cache still has long TTL | Does not return data violating permission policy |
| Mass TTL expiration | Many keys expire together | Source withstands load without uncontrolled miss storm |

Race tests should control execution timing: pause the loader before `SET`, let the writer commit and invalidate, then release the loader. Simple mocks rarely reproduce real races across DB, Redis, transactions, and multi-tier caches.

## 15. Case Study Exercise

An online learning platform has:

- `GET /courses/{id}`: returns public name, description, and publish status.
- `GET /courses?category=42&page=0&size=20`: returns category page sorted by update time.
- `GET /home/featured`: returns a list of 10 featured courses.
- `GET /my-courses`: returns courses the learner is authorized to access.
- Shared Redis cache, Caffeine L1 across 6 instances, 10-minute object TTL, 1-minute page TTL.

An administrator moves course 735 from category 42 to 43 and revokes learner 991's access. The DB commits at t0. The current code path only runs `evict("course:735")` on a single instance.

**Questions:**

1. Which cached results are likely invalid immediately after t0? Why?
2. Why is deleting `course:735` alone insufficient?
3. If the page cache uses category-based generation, which groups need generation increments?
4. Why can't learner 991's access rely solely on the 10-minute TTL?
5. What problem can a reader that missed before t0 but `SET`s after eviction cause?
6. To survive a crash after DB commit before event publishing, how should the write flow change?
7. Choose at least five metrics/test cases to prove correctness.

### 15.1. Solution Hints

**1.** Course 735's DTO may be wrong if it includes category; pages in categories 42 and 43 may have wrong membership/order/counts; the featured list if selection rules depend on category or recency; and learner 991's `my-courses` authorization cache must definitely be re-evaluated.

**2.** `course:735` is only one object unit. ID lists, pages, total counts, and authorization projections have different keys; they do not automatically know the object changed.

**3.** Increment generation for both category **42 and 43** after commit; new requests must read the current generation and not fall back to old-generation page keys. If the change affects other groups, handle them as well.

**4.** Permission revocation carries security requirements. Long TTLs allow continued use of old permission values; enforcement must use authoritative authorization/source checks or sufficiently strong invalidation per contract.

**5.** A reader can read the old snapshot before t0 and write it back to the cache after the evict command. Use generation/version validation or appropriate read-write coordination; evicting after commit alone does not eliminate the race.

**6.** Write the mutation and outbox event in the same DB transaction, then have a publisher deliver durably with retries; consumers process idempotently. Note that outbox still does not guarantee instant invalidation when event delivery lags.

**7.** Test 42 → 43 move, create after negative entry, stale fill after evict, L1 missing broadcast, source rollback, delayed/replayed events, and permission revocation; measure commit→invalidation lag, stale responses/version lag, hit/miss, DB QPS, p95/p99, and failed event counts.

## 16. Checklist for Determining When Cache Becomes Invalid

~~~text
Endpoint and cached value type (object/query/page/collection/negative):
Does cache key include tenant, permissions, locale, filter, sort, schema version?
Source of truth and dependencies (tables, fields, config, external services)?
Which mutations change the value's semantics or membership?
Are old/new relations needed to invalidate both old and new groups?
When is a mutation considered committed/effective?
Freshness contract: eventual, read-your-writes, or strong?
Does TTL/expire-after-write bound staleness appropriately?
Which events must invalidate immediately regardless of TTL?
Does the write path emit post-commit events? Outbox if reliability is required?
How do L1 instances and Redis L2 receive invalidation?
What prevents old miss requests from SETting after invalidation?
Are queries/pages gaining a new member invalidated?
Are negative entries deleted on create/restore?
Are generations/versions issued by an authority and checked consistently?
If invalidation events are lost/delayed, how does the system recover from stale state?
Are commit-to-invalidation lag, stale age, and version lag measured?
Are concurrency, crash, replay, permission revocation, and miss storm tests in place?
~~~

**Takeaway:** A cached result **is no longer valid when it is no longer an acceptable answer for the current request**, considering source data, membership/ordering, schema, permissions, and freshness budget together. Commit time, invalidation time, and the time readers stop using the old copy are **distinct points in time**. Good invalidation design explicitly states the consistency contract, captures all dependencies, defends against races, and measures the real stale window; TTL and cache technology alone will not solve those for you.
