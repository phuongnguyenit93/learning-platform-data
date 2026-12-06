# Invalidating Lists, Pages, and Search Results

## Learning Objectives

In the **Invalidation** chapter of the **DATA_CACHING** module, this lesson helps you manage caching for results that **depend on multiple records**: lists, paginated pages, search results, total counts, and facets. After this lesson, you will be able to:

- Distinguish single-entity cache invalidation from **collection/query-result cache** invalidation.
- Explain why creating, updating, or deleting one record can affect **many lists and pages**, even when that record is not yet present in the cached result.
- Design cache keys with sufficient parameters: tenant, permissions, filters, sort, locale, cursor or page number, version, and search scope.
- Choose among **direct key deletion**, **group eviction**, **dependency indexes**, **generation/version in cache keys**, **TTLs, and revalidation**.
- Handle common pitfalls: offset pagination page shifts, cursor inconsistency, search ranking changes, delayed events, stale repopulation after invalidation, and multi-tier caches.
- Understand the roles of **Caffeine, Redis, and Spring Cache**, and how to test and measure freshness, hit ratio, latency, origin load, and storage cost.

## 1. Why Is Invalidating Collection Results Harder Than One Record?

For a product-detail cache, if record `SKU-123` changes, a key like the following can usually be identified directly:

```text
catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:vi
```

However, one product can also appear in many results:

- Page 1 of the active product list.
- Page 2 of the accessories category.
- Search results for the keyword `"keyboard"`.
- Lists filtered by price, brand, and stock availability.
- Lists sorted by ascending price or popularity.
- Result counts, brand facets, price ranges, and dynamic filters.
- Lists personalized by tenant, region, or access permissions.

For example, the cache stores a page:

```json
{
  "items": ["SKU-101", "SKU-123", "SKU-205"],
  "total": 126,
  "page": 1,
  "pageSize": 3,
  "sort": "price_asc"
}
```

If `SKU-123` increases in price, it may **leave page 1**, a product from page 2 may **move up**, and the contents of each page change even though `total` stays the same. Deleting only the detail cache for `SKU-123` **does not** update the stored list.

If a new product is added at a lower price than all three above, page 1 changes **even though the new product never appeared in the cached list**. This is why you cannot rely solely on the list of IDs currently inside the cached value to determine all dependencies.

**Collection-result cache invalidation** is the process of identifying which cached query copies no longer satisfy the freshness/correctness contract after a data change, and ensuring they can no longer be served as valid values.

## 2. Classifying the Impact of Source Data Changes

To determine invalidation scope, separate three impact patterns.

### 2.1. Item Content Changes Without Changing Membership

For example, editing a product's short description while the query only filters by category, sorts by price, and the response includes name/description.

Impact:

- The product detail cache may be stale.
- Pages containing the product may be stale **if the cached value stores description fields**.
- ID-only pages might not need changing **if** filtering, ordering, and count do not depend on description and detail reads are fetched fresh separately.

Therefore, you must know whether the cache stores **an ID list**, **full DTOs**, or another aggregated record.

### 2.2. Result-Set Membership Changes

For example, a product switches from `status=DRAFT` to `ACTIVE`, leaves a category, changes brand, shifts price band, or goes out of stock.

Impact:

- A query that previously excluded the product may start including it.
- A query that previously included the product may stop including it.
- `totalCount`, facet lists, and page counts may change.

**Evicting only pages currently containing the modified ID is not enough**. You must analyze filters **before and after** the change or use group/generation invalidation.

### 2.3. Ordering or Ranking Score Changes

For example, updating price when sorting by `price_asc`, increasing purchase count when sorting by `popular_desc`, or changing attributes used by search ranking.

Impact:

- An item can jump from page 4 to page 1.
- Other items shift positions across multiple pages.
- `nextCursor` or query ranking results may change.

Even when `totalCount` stays constant, paginated content and cursors may no longer reflect the new source state.

### 2.4. Initial Impact Matrix

| Source Operation | Item Detail | ID List | Page Storing DTOs | Count/Facet/Search |
| --- | --- | --- | --- | --- |
| Edit description not used in filter/sort | May need deletion | May keep if IDs only | Needs update if storing description | Search may change if description is indexed |
| Edit price used in filter/sort | Needs deletion | Membership/order may change | May affect multiple pages | Price ranges, order, and facets may change |
| Create new product | New key | May add member | May shift multiple pages | Count/search/facets may change |
| Delete or unpublish | Needs deletion | May remove member | May shift pages | Count/search/facets may change |
| Inventory change | Depends on value | Affects `inStock`-filtered lists | Affects pages if stock included | Status facets and availability may change |

The table above lists **possibilities to examine**, not an exhaustive automatic rulebook. Actual dependencies are governed by query contracts, schemas, and indexes.

## 3. Designing Cache Keys for Lists and Search Results

Goal: **the same logical query and data scope must produce the same key; queries with different results must never collide**.

A template:

```text
<app>:<env>:<domain>:<schemaVersion>:<scope>:<queryHash>:<pageOrCursor>
```

Examples:

```text
catalog:prod:product-list:v2:tenant-42:qh-ae103:page-1:size-20
catalog:prod:product-search:v4:tenant-42:qh-c4b9e:cursor-h82
```

`queryHash` should be computed from a **canonicalized** representation of all influencing parameters:

```json
{
  "tenant": "42",
  "locale": "vi",
  "search": "ban phim",
  "filter": {
    "category": "accessories",
    "minPrice": 100000,
    "maxPrice": 600000,
    "inStock": true
  },
  "sort": [
    ["price", "asc"],
    ["id", "asc"]
  ],
  "pageSize": 20,
  "querySchemaVersion": 4
}
```

Key design points:

1. **Result scope:** tenant, locale, region, currency, authorization group, or visibility policy whenever relevant.
2. **Query inputs:** search phrase, filters, sort, page size, offset/page or cursor; defaults must be canonicalized.
3. **Deterministic sort order:** add a tie-breaker such as `id ASC` when needed; sorting solely by price with ties can produce unstable order.
4. **Hashing does not replace authorization:** if two users with the same keyword are allowed to see different data, keys must separate permission scopes or avoid shared caching.
5. **Never place raw tokens, emails, or sensitive data in keys/logs**. If hashed inputs come from a guessable domain, do not treat the hash as a security layer.
6. **Do not mix page numbers and cursors** into the same key structure if their semantics differ.
7. **Consistency across read, write, and invalidation:** share a single contract-compliant builder/canonicalizer.

A static `queryHash` **does not indicate whether the underlying dataset changed**. Invalidation/generation/TTL policies must still be built separately.

## 4. Offset Pagination: One Change Can Shift Many Pages

Suppose data is sorted by ascending price with `pageSize=3`:

```text
Before adding X:

Page 1: [A, B, C]
Page 2: [D, E, F]
Page 3: [G, H, I]
```

If X is added with the lowest price:

```text
After adding X:

Page 1: [X, A, B]
Page 2: [C, D, E]
Page 3: [F, G, H]
Page 4: [I]
```

Even though X lands only on page 1, **every subsequent page in this example shifts content**. Invalidating only page 1 or only pages containing X leaves the other pages serving stale copies.

Similarly, deleting A or changing C's price so order changes can affect many trailing pages.

### 4.1. Why Does Offset Easily Duplicate or Skip Items Across Requests?

Even **without caching**, if a client loads page 1 and then page 2 at two different times while data is inserted or deleted, `OFFSET` can cause an item to appear twice or be skipped between fetches.

Caching multiple pages populated at different times compounds that effect. Accurate invalidation is necessary, yet **does not automatically create a consistent snapshot across multiple requests**.

Solutions based on requirements:

- Use **cursor/keyset pagination** with deterministic ordering where appropriate.
- If browsing an unchanging snapshot is required, store a snapshot ID or version supported by the source.
- Shorten TTLs for fast-changing pages, prioritizing caching high-traffic early pages when deeper pages are rarely viewed.
- Define the UX contract: continuously updating list or point-in-time snapshot?

### 4.2. Sort/Filter Results Depend on Both Sides of a Change

When item B moves category from `phones` to `accessories`, check:

- `category=phones` lists may lose B.
- `category=accessories` lists may gain B.
- Pages sorted by price/popularity in **both categories** may change.
- Counts/facets of both groups may change.

Therefore, update events should carry sufficient **before/after state**, or consumers should have a way to query impact, rather than emitting only `entityId` and hoping every affected query is cleared.

## 5. Cursor Pagination: Better Than Offset in Some Ways, Not Exempt From Invalidation

With keyset pagination, a cursor typically encodes position along the sort key, for example:

```text
sort = created_at DESC, id DESC
cursor = (created_at=2026-12-05T02:00:00Z, id=SKU-123)
```

Next-page requests fetch items whose `(created_at, id)` pair is less than the cursor under the defined ordering.

Advantage: inserting a new item at the top of the list does not necessarily shift items behind the cursor as offset does. However:

- An item can update its sort field and **cross the cursor boundary**.
- Deletions, status changes, or permission adjustments can alter results.
- Cursors can become invalid when schemas/filters/sorts change.
- Cached results for a cursor still have TTLs and can go stale after updates.

**Cursors do not guarantee a fixed snapshot** unless the source provides corresponding snapshot/versioning. When cursors rely on an asynchronous search index, account for index synchronization lag as well.

Design cursors with complete context, expiration or query versioning where needed, and **never mistake a cursor for a token that bypasses permission checks**.

## 6. Search Results Are More Complex Than Lists Due to Indexing and Ranking

A search result can depend on:

- Indexed field contents: name, description, tags.
- Filters: category, region, availability, price range.
- Ranking algorithms: relevance, recency, popularity, sponsorship.
- Facets: counts by brand, category, price band.
- Access permissions, tenant, locale, and when the index was updated.

For example, if a product is renamed from `"wireless mouse"` to `"gaming mouse"`:

- Searches for `"wireless"` may lose the product.
- Searches for `"gaming"` may gain the product.
- Relevance scores and result positions may shift across other queries.
- Facets/counts may update late if the search index syncs asynchronously.

In many systems, it is infeasible to enumerate **every cached query potentially affected by one document edit**. Search queries can also combine arbitrary keywords and filters.

Thus, search-result caching typically combines one or more techniques:

1. **Short, bounded TTLs** for rapidly changing query results.
2. **Generations per index/tenant/data group** when changes are confirmed and a result set needs refreshing.
3. **Selective invalidation** for popular queries where dependencies can be determined.
4. **Snapshot/index versions** when supported by the search engine.
5. **Not caching** highly personalized, low-reuse, or strictly real-time queries.

**Key point:** a clean cache does not guarantee search results match the database if the **search index itself lags behind**. Measure *indexing lag* and *cache invalidation lag* separately.

## 7. Common Invalidation Strategies

### 7.1. Direct Deletion of Exact Keys

Suitable when affected queries are few and known:

```text
DEL catalog:prod:category:v2:tenant-42:category-phones:page-1
DEL catalog:prod:category-count:v2:tenant-42:category-phones
```

Pros: limits blast radius, leaves unrelated caches intact. Cons: requires knowing **the exact key set** upfront; with millions of query variants, key lists easily fall short.

### 7.2. Group-Level Invalidation

If a change can affect all pages in category `phones`, clear the entire group's cache or **increment generation** for that group. Example:

```text
Group: catalog:prod:list:tenant-42:category-phones
Affected: pages, sorts, filters belonging to this group
```

Pros: safer than guessing only a few pages. Trade-off: broader cold caches and higher origin QPS; accuracy of group boundaries is vital.

### 7.3. Reverse Dependency Index

When caching a query, record the relationship:

```text
product SKU-123 -> query keys currently containing/depending on SKU-123
```

When `SKU-123` changes, look up query keys from the index and evict them.

**Limitation:** storing **only queries currently containing the product** fails to catch cases where the product previously did not match and **joins the result** after a change. For better accuracy, track dependencies by **predicate**, category, range, or result generations, or combine with group-level invalidation.

Reverse indexes also carry RAM costs, mapping cleanup on TTL/eviction, and races when concurrent requests load or invalidate.

### 7.4. Generation/Version in the Cache Key

Instead of deleting every key in a group, store the active generation number:

```text
Generation of tenant-42/category-phones: 17

Result key:
catalog:prod:category-list:v3:tenant-42:phones:g17:sort-price:page-1

After a change affecting the group:
Generation increments to 18

Key read next:
catalog:prod:category-list:v3:tenant-42:phones:g18:sort-price:page-1
```

Queries reading the new generation **no longer access `g17` entries**. Old entries continue occupying RAM until TTL/eviction or planned cleanup.

Design prerequisites:

- **Atomic generation increment** in a sufficiently reliable state store.
- Readers must fetch the properly scoped generation; if generation is cached too long in L1, readers may still use old keys.
- With multiple dependent groups, establish consistent snapshot/generation-reading rules.
- Never turn generation into a new key on **every request**; rotate only when relevant data changes.
- Enforce TTLs/cleanup and monitor memory of old generations, especially for query-heavy groups.

**Generations are a mechanism to avoid reusing old keys, not a standalone provider of strong consistency**: database update timing, generation-bump event emission, and when readers see the new generation require a clear contract.

### 7.5. TTL and Revalidation as a Safety Layer

Short TTLs cap how long an entry can be reused after storage, which helps when all dependencies cannot be tracked. However, data can go stale **right after the source updates**; TTL does not create immediate synchronization guarantees.

You can use `sourceVersion`, `indexVersion`, `ETag`, or a `validatedAt` timestamp to decide when to revalidate, keeping in mind that querying the origin on every hit may erase load-reduction benefits.

| Strategy | Potential Precision | Cost / Limitations |
| --- | --- | --- |
| Exact-key eviction | High if **all** affected keys are known | Hard to enumerate fully for search/filters |
| Group eviction | Safer for a defined broad scope | More misses, cold caches, origin load |
| Reverse dependency | Selective for recorded dependencies | Complex metadata & cleanup; misses items newly joining a query |
| Generation | Fast key-generation rotation without scanning millions of keys | Requires consistent generation; leaves old-generation keys |
| TTL/revalidation | Easy when dependencies are unknown | Does not guarantee freshness; increases origin reads |

No single choice fits every workload; you typically **combine approaches**.

## 8. Designing the Update and Invalidation Flow

Product update example:

```mermaid
flowchart TD
    A[Receive product edit command] --> B[Validate permissions and input]
    B --> C[Transaction writes DB and outbox event]
    C -->|Commit succeeds| D[Publisher emits ProductChanged]
    C -->|Rollback| E[Do not emit committed update notice]
    D --> F[Consumer identifies affected domain/query groups]
    F --> G[Increment generation or delete exact keys]
    G --> H[Notify L1 caches as needed]
    H --> I[New reads load from source under active generation]
```

### 8.1. Post-Commit Does Not Mean Events Can Never Be Lost

If code simply calls `cache.evict(...)` in-process **after database commit**, the process can still crash between commit and eviction. When reliability is required, use a **transactional outbox** to record the event in the same transaction as the changed data, then publish asynchronously with retries and reconciliation.

An event might carry:

```json
{
  "eventId": "evt-8274",
  "entityType": "PRODUCT",
  "entityId": "SKU-123",
  "tenantId": "42",
  "sourceVersion": 51,
  "before": {
    "category": "phones",
    "priceBand": "mid",
    "status": "ACTIVE"
  },
  "after": {
    "category": "accessories",
    "priceBand": "high",
    "status": "ACTIVE"
  }
}
```

`before` and `after` contain **the minimal attributes needed for dependency classification**, not necessarily the entire record. Access permissions and sensitive fields must obey security contracts.

### 8.2. Events Can Duplicate and Arrive Out of Order

Do not assume a message broker guarantees exactly-once delivery and global total order. You should:

- Use `eventId` to recognize already-processed events; retain dedup state for an appropriate window.
- Use a monotonically increasing `sourceVersion` **per entity/aggregate** when distinguishing newer vs. older changes.
- Compute affected groups from a trusted event, or cross-check the source when details are missing.
- On duplicate events, avoid regressing caches to older values or triggering uncontrolled mass deletions.
- On lost events, rely on TTL/reconciliation to limit how long stale results persist.

**With incrementing generations**, a duplicate event can increment generation multiple times without dedup, needlessly chilling the cache. For correctness, define rules for when an old event arrives after a new event, especially when events carry `before/after`.

### 8.3. Changes in One Tenant Should Not Chill All Tenants

If query results are partitioned by tenant, group invalidation should include the corresponding tenant as well. Calling `allEntries=true` on a cache name shared across tenants can wipe everyone's copies and spike origin load, even if it does not directly leak data.

Invalidation scope should align with permission and key scope: app, environment, domain, tenant, category, or version per contract.

## 9. Race Condition: Old Results Written Back After Invalidation

This is a classic cache-aside failure mode:

```text
T1  Request A misses cache, starts querying page 1 from DB
T2  DB returns old-generation data; A has not written cache yet
T3  Request B updates product, commits
T4  B evicts page 1 cache
T5  A writes the **old** page 1 result back to the same key
T6  Request C hits stale page despite eviction at T4
```

**Deleting the cache once after commit does not stop A from writing back the old copy.**

### 9.1. Generations Limit "Resurrection" of Old Keys

A generation-aware flow:

```text
T1  A reads generation=17 and uses key ...:g17:page-1
T2  A queries source
T3  B commits change, increments group generation 17 -> 18
T4  A may write old result into key ...:g17:page-1
T5  C reads current generation=18 -> looks up key ...:g18:page-1
```

Reader C **does not hit the generation-17 key**, provided it sees generation 18 and builds the exact corresponding key. However:

- If generation is cached too long in L1, readers may still use `g17`.
- If A fetched generation from an unsynchronized source, consistency behavior must be defined.
- If reading generation and reading the source are not from the same snapshot, clarify when data is considered valid.
- `g17` values need TTLs or cleanup so they do not occupy memory long-term.

### 9.2. Is a Second Eviction Enough?

An approach occasionally seen is **double deletion** (deleting before/after a delay). This is not a general guarantee because a slow request can finish outside the wait window and race timings vary. For strict freshness requirements, use versioning/fencing, generations, or an authoritative sync/source mechanism meeting the contract.

### 9.3. Two Cache Tiers Complicate Races

Suppose L1 is per-JVM Caffeine and L2 is Redis:

1. Consumer deletes query key in Redis.
2. Instance A still holds the old page in L1.
3. Instance B misses L2 and loads the new page.
4. Two users receive different results depending on routing.

With multiple tiers, propagate invalidation/generation to L1 or keep L1 TTL short enough for accepted staleness. **Deleting Redis does not automatically delete Caffeine on other instances.**

## 10. Redis: From Exact-Key Eviction to Generations

### 10.1. Exact Key Deletion

```text
DEL catalog:prod:category-list:v2:tenant-42:phones:page-1
DEL catalog:prod:category-count:v2:tenant-42:phones
```

This command has clear scope and is cheaper than scanning large keyspaces when keys are known. For many keys, `UNLINK` can be used where appropriate to offload memory reclamation from the main thread; verify actual Redis behavior and load impact.

### 10.2. Do Not Use `KEYS` on Production Request Paths

Avoid doing:

```text
KEYS catalog:prod:product-search:*
DEL <every key found>
```

`KEYS` scans the entire keyspace and can cause severe blocking at scale. `SCAN` iterates incrementally by cursor, yet **does not guarantee a consistent snapshot or atomic namespace-wide deletion**; when keys change mid-scan, handle duplicates/omissions per `SCAN` semantics. Large prefix scans on request paths increase Redis latency and load.

Consider group generations or purposefully designed dependency indexes rather than scanning every search key on every product change.

### 10.3. Generations in Redis

Example metadata keys:

```text
GET catalog:prod:gen:tenant-42:category-phones
INCR catalog:prod:gen:tenant-42:category-phones
```

`INCR` atomically increments **one key's** generation inside Redis. The application uses that value to construct the corresponding generation's query-result key.

Implementation constraints:

- When generation metadata **does not yet exist**, it can default to 0 by contract, but avoid deleting/resetting metadata in a way that reverts readers to old generations.
- Reading generation adds an extra lookup; if cached in L1, control invalidation lag.
- Reading a new generation before the search/index source is ready can populate values from an old index; coordinate event emission order with index application timing.
- Redis Cluster distributes keys across hash slots; multi-key operations must respect slot rules and avoid hot slots caused by poorly chosen hash tags.
- Generation metadata is critical control state and must not be arbitrarily evicted like cache results if resetting it causes readers to return to old keys.

### 10.4. Dependency Indexes in Redis

One option is maintaining sets of related query keys per entity or group using Redis Sets, then reading members on update to evict them.

Trade-offs:

- Writing the **mapping** on entry creation; handle races between entry creation and invalidation.
- Mappings must be cleaned up on entry TTL/eviction, otherwise member sets grow even after results vanish.
- A group with many variants can hold hundreds of thousands of keys; memory cost, large-set reads, and bulk deletes grow rapidly.
- Redis Cluster restricts atomic operations across keys in different slots.
- An index recording **already-present** entities misses entities **about to appear** due to filter/ranking updates.

For highly dynamic queries, group generations combined with TTLs are often simpler and safer than comprehensive reverse indexes.

## 11. Caffeine: In-Process Invalidation and Multi-Instance Limits

Caffeine lets you delete one entry by key, multiple entries by key collection, or the whole cache object. Example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;

Cache<String, ProductListPage> listPages = Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .build();

listPages.invalidate("tenant-42:phones:price-asc:page-1");
listPages.invalidateAll(List.of(
        "tenant-42:phones:price-asc:page-2",
        "tenant-42:phones:price-asc:page-3"
));
```

This example assumes keys follow the contract and affected keys are known. No-arg `invalidateAll()` clears **the entire cache object**, not just a single category or tenant if those share the cache.

Points to watch:

- TTL bounds stale duration, not a substitute for invalidation when high freshness is required.
- `invalidate` in JVM A does not notify JVM B.
- With asynchronous list loading, results returning after invalidation can still race depending on flow/provider; use generations or proper locking/versioning.
- Separate cache objects per domain/tenant can narrow `invalidateAll` blast radius, though too many cache objects complicate configuration and memory management.

If Redis L2 is also present, consistency requirements must cover invalidation or generation rotation across both tiers.

## 12. Spring Cache: Scoped Eviction, Not Mistaking Annotations for a Complete Strategy

Spring Cache uses annotations to mark cache and eviction operations. Example:

```java
@Cacheable(
    cacheNames = "product-list",
    key = "#tenantId + ':' + #category + ':' + #page + ':' + #size"
)
public ProductListPage listProducts(
        String tenantId, String category, int page, int size) {
    return repository.findPage(tenantId, category, page, size);
}
```

This is a **condensed example**: if results also depend on sort, filters, locale, or permissions, the key above is **insufficient** and must be extended. `@Cacheable` does not automatically track which entities impact each page.

You can clear an entire cache name:

```java
@CacheEvict(cacheNames = "product-list", allEntries = true)
public void evictAllProductLists() {
    // Command to evict the entire product-list cache per provider.
}
```

**Warning:** `allEntries = true` can drop **every page of every tenant** in that cache name. It can be a useful fallback when scope is small, yet in multi-tenant/high-traffic systems it causes cold caches and origin QPS spikes.

Additionally:

- `@CacheEvict` does not automatically guarantee the change has **committed**; control transactions and ordering explicitly.
- In standard Spring proxy configurations, internal `this.method()` calls bypass the cache interceptor; test actual call paths.
- With `RedisCacheManager`, prefix conventions and clear strategies per cache name impact performance; never assume `allEntries` is cheap or non-blocking.
- With `CaffeineCacheManager`, eviction on one instance does not remove copies on other instances.
- Complex sorting/filtering/searching usually needs a **domain invalidation service**, generations, outbox, and separate TTLs outside annotations.

### 12.1. Listening to Post-Commit Events

Spring's `@TransactionalEventListener(phase = AFTER_COMMIT)` can execute logic after a transaction succeeds within the same application:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onProductChanged(ProductChanged event) {
    invalidationService.invalidateAffectedGroups(event);
}
```

This illustrates **post-commit in-process event timing**, not durable event delivery. If the process crashes after commit before the listener executes or publishes, invalidation can be lost. When guarantees are needed, use a transactional outbox and consumers with retries/idempotency/reconciliation.

## 13. Choosing a Strategy by Data Pattern

| Case | Approach to Try | Trade-Off |
| --- | --- | --- |
| Category list with few filters, clear owner | Evict category group or increment generation on create/update/delete | Group cache turns cold after changes |
| Page 1 of public list, fast-changing | Short TTL, event invalidation where feasible | Higher origin QPS if TTL is too short |
| Deep offset page 20 rarely read | Consider not caching or very short TTL; verify real hits | Saves few origin requests |
| Ad-hoc search results across vast queries | Bounded TTL, index/tenant generation if fitting, hot-query admission | Cannot pinpoint every query with a simple entity-ID index |
| Personalized/ranked results | Isolate scope, weigh TTL/risk; possibly skip shared cache | High key cardinality, leak risk if scope incomplete |
| Filter counts/facets | Cache and invalidate under same contract as query, or versioned separate cache | Counts and items must stay compatible |
| Pages storing IDs only, details read separately | Keep ID list when only display fields change, evict detail | Extra reads and assembly consistency requirements |

**Cache by real benefit:** if deep pages get one view and never repeat, caching them wastes RAM and complicates invalidation for little gain.

## 14. Setting Freshness Targets and Measuring Operational Effectiveness

A complete design should state:

- **Allowed staleness:** e.g., "category pages may lag up to 30 seconds," unlike "every read is accurate immediately after commit."
- **Event milestones:** source commit, search index update, generation bump, L1/L2 invalidation, result reload.
- **Failure behavior:** retries, reconciliation, TTL bounds, and alerts.
- **Max blast radius:** invalidating one category/tenant vs. the whole app; origin QPS rise on cold cache.
- **Read-path reliability:** whether key generation is uniform across instances, whether versions can reset/vanish, and whether sorts/filters are canonicalized.

### 14.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| **Query-result hit ratio** by domain | How many list/search lookups are served from cache |
| **Origin/search QPS** | Load on DB and search index after eviction or generation bump |
| **p50/p95/p99 latency** | User experience, especially when many pages miss together |
| **Eviction/invalidation count** | Intentional removals vs. RAM-pressure evictions |
| **Invalidation lag** | Time from source commit until readers stop using old generation per contract |
| **Indexing lag** | Time from source commit until search index reflects the change |
| **Stale query-result rate** | Rate of results mismatching authoritative source/index at reference checks |
| **Affected key count / group cold misses** | Is overly broad invalidation causing reload storms? |
| **Generation metadata health** | Resets or generation divergence across instances, old-generation key backlog |
| **Cache memory / key cardinality** | Are query variants and old generations consuming excessive RAM? |
| **Count/items/facets mismatch** | Are response parts built from compatible states? |

A cache with a high hit ratio can still be **wrong** if it returns stale lists. Conversely, invalidating every page on every update yields good freshness yet overloads the origin and raises p99. Measure **correctness, freshness, latency, origin load, and capacity together**.

### 14.2. Mandatory Tests

| Scenario | Outcome to Verify |
| --- | --- |
| Create low-priced product at start of offset list | Page 1 and shifted pages do not continue serving stale data beyond budget |
| Delete item on page 1 | Subsequent pages and counts/facets handled properly |
| Move category A → B | Groups A and B invalidated, including queries previously lacking item |
| Price change affecting sort/filter | Price queries refreshed; deterministic tie-breaker in sort |
| Description edit not affecting sort/filter | If list stores DTOs, refresh content; if IDs only, evaluate separately |
| Search index updates slowly | Cache invalidation alone is not treated as search sync |
| Duplicate or out-of-order events | No generation reset or serving old version |
| Slow load completes after eviction | Does not resurrect old key used by new-generation readers |
| Redis evicted while L1 still holds entry | L1 invalidation/TTL meets SLA |
| Simultaneous TTL expiry of many hot queries | Concurrent load limits and stampede protection active |
| Tenant A updates item | No data leak or wrong-tenant key hit on B; review eviction scope |
| Redis memory near limit | Old-generation keys have TTL/cleanup; control metadata not arbitrarily dropped |

## 15. Case Study

An e-commerce service caches product list results by `tenant`, `category`, `sort`, `page`, and `size`. There are two offset pages (three products per page), sorted by ascending price:

```text
Page 1: [A=100, B=200, C=300]
Page 2: [D=400, E=500, F=600]
Total products: 6
```

The cache has a 5-minute TTL. After both pages are loaded, an admin adds product `X=150` to the same category.

**Questions:**

1. What are the correct contents of page 1, page 2, and total product count after creating X?
2. Why does deleting detail `product:X` not fix the cached pages?
3. Why can deleting only page 1 still leave page 2 incorrect?
4. If B is updated from category `phones` to `accessories`, which groups may need invalidation?
5. A `"gaming"` search holds a set of items. When editing the description of an absent item makes it match the keyword, does a reverse index storing only already-present items find every query needing eviction?
6. Briefly describe using generation `g17 → g18` to prevent an in-flight old page load from writing an entry that new readers continue using.
7. In Redis, why shouldn't you run `KEYS catalog:prod:search:*` on production request paths?
8. If Spring Cache runs `@CacheEvict(allEntries=true)` on `product-list`, how wide can the blast radius be?
9. If the database updated but the search index hasn't caught up yet, does deleting the search cache ensure new data appears immediately?
10. Which metrics indicate a group is **over-invalidating** or **under-invalidating**?

**Reference Hints:**

- After adding X: page 1 `[A=100, X=150, B=200]`, page 2 `[C=300, D=400, E=500]`; `total=7`. F shifts to page 3 under offset pagination.
- `product:X` is not the key of query-result caches; pages 1 and 2 stored old IDs/collection data.
- Inserting an item in the middle shifts multiple pages, so invalidating only page 1 is insufficient.
- Both the old category `phones` and new category `accessories` can change membership, order, and counts.
- A reverse index based only on IDs in results **does not** catch an item newly becoming a match; predicate/group generations or supporting TTLs are needed.
- Readers include generation in the key; after commit, incrementing generation makes readers seeing g18 skip g17 keys even if an old request writes late into g17. Ensure correct generation reads and g17 cleanup.
- `KEYS` can trigger blocking/resource-heavy scans on large keyspaces; `SCAN` does not provide an atomic namespace-wide invalidation transaction.
- It can clear the entire `product-list` cache name on the provider, including unrelated pages/scopes sharing that cache name.
- No; the index has its own lag, so measure both indexing lag and cache lag.
- Over-invalidation: origin QPS, cold misses, p99, and evicted key/group counts spike. Under-invalidation: stale query-results, wrong counts/facets, invalidation lag, and correctness alerts increase.

## Takeaway

**Lists, pages, and search results cache a query operation, not merely a set of already-present records.** Creating, deleting, or changing a filter/sort attribute of one item can change multiple pages, result counts, and facets. Therefore, analyze **query dependencies**, design keys with complete scope/filter/sort/page, and choose exact eviction, group invalidation, reverse indexes, generations, or TTLs based on manageability and freshness needs. Generations prevent new-generation readers from reusing old keys, provided metadata stays consistent and old-generation caches are cleaned up. Redis, Caffeine, and Spring Cache provide storage/deletion primitives, **not automatic inference of business dependencies**. Finally, verify correctness across source/index/event changes, defend against races/stampedes, and measure **hit ratio, latency, origin load, freshness, and capacity** together.
