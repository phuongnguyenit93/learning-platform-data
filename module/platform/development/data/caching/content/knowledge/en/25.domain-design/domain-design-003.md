# Caching Paginated Lists and Search Results

## 1. Business Problem: A Result Page Is Not a Single Entity

In **DATA_CACHING**, caching reduces latency and data source load while still controlling **correctness, freshness, and capacity**. With **Caffeine, Redis, and Spring Cache**, caching a single product by ID is fairly straightforward; caching **paginated lists or search results** is harder because responses depend on multiple entities, sort order, visibility scope, and index state.

~~~http
GET /api/public/categories/office/products?page=0&size=20&sort=price,asc
GET /api/public/products/search?q=ban+hoc&sort=relevance&page=0
GET /api/me/orders?status=PAID&page=0
GET /api/inventory/available?sku=P42
~~~

All four requests are GETs yet have **different staleness tolerances**: public product descriptions can be tens of seconds old; relevance results depend on indexing/ranking; orders are bound by permissions; and inventory used to reserve items must be checked at the authoritative source.

When a product’s price changes, it can **leave page 0 and appear on page 1**, while also affecting counts, facets, and price-range filtered queries. Therefore, **invalidating the cache by product ID alone is insufficient**.

> **Design invariant:** Before caching a page, determine *who may share it, which conditions define the list and ordering, maximum acceptable staleness, invalidation strategy, and failure behavior*. A fast cache HIT for the wrong user, wrong order, or wrong snapshot is a failure.

This lesson belongs to the **Business Design** chapter. Its focus is deciding which pages to cache and how to protect correctness, not merely choosing cache key syntax.

## 2. Classify Lists Before Choosing Technology

| List type | Factors changing results | Starting choice |
| --- | --- | --- |
| Public products by category | Publish/unpublish, category change | Cache hot pages, TTL + generation |
| Keyword search | Analyzer, index, ranking, synonyms | Cache hot normalized queries with index generation |
| Popular Top-N | Trending window, business score | Cache by time bucket/version |
| Facets and total count | Membership/filter scope | Separate keys, contract-based TTL |
| Autocomplete | Prefix, locale, index | Admission for hot prefixes, short TTL |
| Order history | Tenant, user, role, status | Private scoped cache or bypass |
| Audit reports | Snapshot and completeness | Authoritative snapshot; never stitch pages from different times |
| Inventory for checkout reservation | Concurrent transactions | Transactional read/write at source |

**Even a single endpoint may need data splitting**: cache public descriptions at CDN/Redis, while verifying checkout prices or current permissions at the source. Never raise TTLs just to make hit rates look good on operations with business consequences.

## 3. One Record Affects Queries That Do Not Currently Contain It

Suppose page 0 of the office category is:

~~~json
{
  "items":[
    {"id":42,"name":"Desk","price":120},
    {"id":51,"name":"Lamp","price":150},
    {"id":74,"name":"Chair","price":190}
  ],
  "page":0,
  "size":3,
  "totalElements":87
}
~~~

Product 51’s price increases to 300. It can disappear from page 0 and pull the fourth product onto the page, while counts in the 100–200 price range and facets also change.

~~~mermaid
flowchart TD
    W["Product 51 changes price/status"] --> I["Detail by ID"]
    W --> A["List category office page 0"]
    W --> B["List category office page 1"]
    W --> C["Search price 100..200"]
    W --> D["Search price 200..400"]
    W --> E["Count and facets"]
    W --> F["Ranking/trending"]
~~~

Merely storing a **dependency index from product → pages currently containing that product** can still fail: a product can **move into** a page that did not previously contain it, requiring invalidation of that page too. When updates happen continuously, tracking every affected query may cost more than namespace generations or TTLs.

## 4. Store Full Page DTOs, Ordered IDs, or Candidate Sets?

Three common architectures:

**A. Cache full page DTO**

~~~text
queryKey -> {items:[ProductSummary...], total:87, page:0, generation:27}
~~~

HITs usually need one GET; convenient for hot pages. However, multiple pages duplicate fields of the same product, go stale easily, and increase memory/serialization cost.

**B. Cache ordered IDs**

~~~text
queryKey -> {ids:[42,51,74], total:87, generation:27}
ids -> batch fetch ProductSummary from entity cache / source
~~~

Reduces field duplication when entities are reused across views, yet membership and order **can still go stale**; hydration adds GET/batch calls and may mix entities from different snapshots.

**C. Cache small candidate sets and process in the application**

~~~text
candidateKey -> [42,51,74,80,91,...]
sort/filter/page bounded candidate set in application
~~~

Useful when the candidate set is small, complete, and shared across many views, yet dangerous if fetching only top-100 candidates and then filtering/sorting as if it were the entire dataset.

| Criterion | Full page | Ordered IDs | Candidate set |
| --- | --- | --- | --- |
| Network calls on HIT | Few | Potentially many | Algorithm-dependent |
| Memory/payload | Larger | Smaller | Potentially very large |
| Stale membership/order | Yes | Yes | Yes if set is incomplete |
| Ease of consistent snapshot | Requires design | Hard if hydrated across versions | Requires design |
| Best fit | Hot public pages | High ID reuse | Bounded candidates with clear logic |

**No data structure solves invalidation automatically.** Choose based on reuse, payload size, source characteristics, snapshot requirements, and measured p95/p99.

## 5. Paginated List Cache Contract

~~~yaml
# Business specification example, not directly runnable Spring configuration.
useCase: published-product-search
authority: published-catalog-index-and-database
shareScope: PUBLIC_BY_MARKET_AND_LOCALE
identity:
  - market
  - visibilityScope
  - normalizedFilters
  - orderedSort
  - pageMode
  - pageIndexOrCursor
  - pageSize
  - locale
  - projectionVersion
  - searchPolicyVersion
freshness:
  maxStaleness: business-agreed
  ttl: bounded
  invalidation: publish-event-or-generation
result:
  items: immutable-page-DTO
  metadata: count-and-sourceGeneration
failure:
  cacheUnavailable: bounded-source-fallback
metrics:
  - cache-hit-miss
  - source-qps
  - api-p99
  - stale-read
~~~

TTL **does not** promise data is at most TTL old: DB commit → index refresh → Redis fill → Caffeine L1 → CDN can introduce separate delays and “age resets”. Freshness contracts must measure from **business event/commit** until read paths stop serving old values.

## 6. Cache Keys Represent Membership, Order, Page, and Permissions

A logical key:

~~~text
list:v4:
  market=VN
  visibility=PUBLIC_PUBLISHED
  locale=vi-VN
  indexGeneration=g27
  filter=status:ACTIVE,category:office,price:[100,400]
  sort=price:ASC,id:ASC
  mode=OFFSET
  page=0
  size=20
~~~

Can be stored as a digest:

~~~text
catalog:list:v4:sha256:<digest-of-canonical-query>
~~~

Yet hashing does not fix missing dimensions. Canonical inputs must contain **every factor that can alter results**:

| Dimension | Bug if omitted |
| --- | --- |
| Tenant/market | Dataset mixing, data exposure |
| Visibility/ACL policy | Returning data user is not permitted to see |
| Normalized filter | Wrong membership |
| Sort direction/priority/tie-breaker | Wrong order/page |
| Page/cursor + size | Wrong slice |
| Locale/collation | Wrong language/ordering |
| Projection/schema | Wrong value type |
| Index/ranking version | Reusing stale rankings |
| As-of/time bucket | Queries like `last24h` shift meaning over time |

Merge two raw URLs with reordered params **only when** the query engine treats them as equivalent. Never merge `price ASC` with `price DESC` or page 0 with page 1. Hashing is not encryption; do not log raw keywords, PII, or tokens/permissions.

## 7. Normalize Filters and Sorts Under the Same Source Contract

~~~http
GET /products?status=active&category=office&size=20
GET /products?category=office&size=20&status=ACTIVE
~~~

If the status enum is case-insensitive, both requests can produce the same `NormalizedSearch`. However:

- List `status IN(A,B)` can be sorted/deduplicated when it is an OR set; a **priority list** must not be sorted.
- `minPrice=0` is not always equivalent to omitting the filter, especially when SQL has `price IS NULL`.
- `10.0` and `10.00` may be equivalent for `BigDecimal` in the same currency; USD and VND are not.
- Trim/lowercase keywords, strip Vietnamese diacritics, or expand synonyms only when the search analyzer has those exact semantics.
- `day=2026-12-05` in Asia/Ho_Chi_Minh differs from the same local date in UTC.
- Default page/sort changes across API versions must bump `queryPolicyVersion`.
- Sorts preserve **field priority order**, ASC/DESC direction, collation, and NULLS FIRST/LAST.

**Repositories and key factories must share the same validated DTO**, rather than normalizing differently on each side. ACL scope comes from security context, never client-asserted roles.

## 8. Stable Sorting Is a Prerequisite for Pagination

~~~sql
-- Missing tie-breaker; equal-priced products have unstable ordering.
SELECT id, price FROM products
WHERE category_id = :category
ORDER BY price ASC
LIMIT 20 OFFSET 20;

-- Total order within a snapshot when id is unique.
SELECT id, price FROM products
WHERE category_id = :category
ORDER BY price ASC, id ASC
LIMIT 20 OFFSET 20;
~~~

Keys must preserve `sort=price ASC,id ASC`. Never sort `ORDER BY` field lists alphabetically because `price,name` differs from `name,price`.

Tie-breakers **do not** freeze the database. If a new product is inserted at the head of the list between two requests, page 0 cached at T0 and page 1 fetched at T1 can still produce duplicate or missing IDs.

## 9. Offset and Cursor Pagination Serve Different Contracts

**Offset pagination:**

~~~http
GET /products?sort=createdAt,desc&page=0&size=20
GET /products?sort=createdAt,desc&page=1&size=20
~~~

Page index and size must appear in the key. Cap `size` and deep `offset`; rare deep pages have low hit rates and bloat entry counts.

**Cursor/keyset pagination:**

~~~http
GET /products?sort=createdAt,desc&limit=20
GET /products?sort=createdAt,desc&limit=20&cursor=OPAQUE_TOKEN
~~~

Cursors encode position in a total order such as `(createdAt,id)`, query fingerprint, tenant/ACL, expiry, and optionally generation/snapshot. Tokens must be integrity-checked, not blindly base64-decoded and trusted.

| Criterion | Offset | Cursor |
| --- | --- | --- |
| Jump to page N | Easy | Usually hard |
| Deep pages | Can be expensive | Usually better with indexes |
| Head inserts | Prone to duplicates/skips | Reduces some anomalies, does not freeze snapshots |
| Cache reuse | Hot page 0 easily reused | Distinct cursors can generate many keys |
| Full export | Needs snapshot if promising no duplicates/gaps | Still needs snapshot if data mutates |

Caching results does not automatically provide snapshot-consistent pagination. If business rules require complete duplicate-free exports, use snapshot tokens/index generations or real transaction snapshots, not just page caching.

## 10. Relevance Search: Ranking Is Versioned Data

~~~http
GET /search?q=caffeine+cache&sort=relevance&page=0&size=20
~~~

Rankings can change due to analyzers, index refreshes, synonyms, boosting, click/popularity signals, relevance models, experiment buckets, locales, and personalization. **Results/ordering can change even without any product row update.**

Keys typically require `searchPolicyVersion`, `indexGeneration`, market/locale, and bucket/ranking version whenever they alter results. For real-time-trend searches:

1. Cache by **versioned time bucket** or explicit as-of.
2. Cache candidate IDs and compute fresh scores over a bounded set.
3. Very short TTLs/admission restricted to hot queries.
4. Do not cache personalized rankings with huge cardinality.
5. Precompute top-N in batches with atomic publish cutovers.

**An unexpired TTL does not guarantee latest relevance results** when index refreshes lag.

## 11. Facets, Counts, and Page Items Do Not Share the Same Key

~~~json
{
  "items":[{"id":42,"name":"Desk"},{"id":51,"name":"Chair"}],
  "page":0,
  "size":2,
  "totalElements":857,
  "facets":{"category":{"office":220,"books":180}},
  "indexGeneration":27
}
~~~

They can be separated:

~~~text
catalog:list:v4:<hash(scope+filter+sort+page+size+generation)>
catalog:count:v3:<hash(scope+filter+generation)>
catalog:facets:v4:<hash(scope+facetPolicy+facetFilters+generation)>
~~~

Counts omit sort/page **when they only count membership**; facets must specify which filters apply before vs. after aggregation. If items come from index g28 while count comes from g27, the response can be inconsistent; discovery UIs may tolerate approximate counts, whereas accounting reports do not.

**Cached values must match the query contract:** never return `totalPages` computed for size 20 on a size-50 key, or reuse an editor role’s facets for public users.

## 12. Permission Scope: Same URL Does Not Mean Same Result

~~~http
GET /me/orders?status=PAID&page=0
GET /admin/products?status=DRAFT&page=0
~~~

A shared cache keyed only by URL risks exposing data. Include tenant and user/row-level visibility policies, or bypass shared caching. If editors have permission to view two different subsets, writing only `role=EDITOR` into the key may still be insufficient.

Options:

- Cache **public published results** by market/locale with proper access checks.
- Use scoped keys with a trusted permission fingerprint, short TTLs, and invalidation on permission change.
- Use private per-user caches when reuse justifies it and capacity budgets allow.
- Bypass cache for overly sensitive or rapidly changing permissions.

Even with scoped keys, **authorization must still execute before a HIT**. Never trust client-supplied `tenantId` query params as proof of access. Search keywords themselves can be sensitive; avoid placing raw keywords into Redis keys, logs, and metric labels.

## 13. Choosing Contracts Across Pages Over Time

Timeline:

~~~text
T0: Page 0 at generation g27 is cached: IDs 100..81.
T1: Insert ID 101 at head of list.
T2: Page 1 at generation g28: IDs 81..62.
T3: Caller sees ID 81 twice while paging continuously.
~~~

Three contracts with distinct cost profiles:

| Contract | Design | Trade-off |
| --- | --- | --- |
| Best-effort browsing | Independent pages + TTL + stable sort | Duplicates/skips possible when data mutates |
| Snapshot per session | Index generation/as-of inside cursor/key | Requires retaining snapshots/generations |
| Complete export/audit | Read authoritative snapshot/transaction | Expensive retention and coordination |

**Never promise “no duplicate rows ever” solely because an `id` tie-breaker was added.** It ensures total order within a single snapshot, not across separate HTTP requests.

## 14. Cache Reusable Pages, Not Every Page

Hypothetical traffic distribution:

~~~text
category=office, sort=popular, page=0  -> 40000 requests/day
category=office, sort=popular, page=1  -> 12000 requests/day
category=office, sort=popular, page=60 -> 7 requests/day
~~~

Page 60 may be expensive to query, yet without a second request within its TTL, the entry merely consumes space and evicts hot data. Admission policies should consider **query frequency**, page depth, payload size, shareability, source query cost, and acceptable staleness.

Starting heuristics:

- Cache pages 0–N for common, reusable hot queries.
- Validate filters, size, and offset before cache lookup.
- Bypass deep/random/personalized queries with high cardinality.
- Enforce max payload/entry weight and bound query key counts.
- Cache counts/facets separately when reused across multiple pages.
- Measure rather than hardcoding one universal `pageDepth` threshold for every product.

A **logically correct** cache can still be **economically wrong** if nearly every request mints a unique fingerprint with ~0% hit rate.

## 15. Page Values Must Be Immutable and Carry Metadata

~~~java
public record ProductSummary(
        long id,
        String name,
        long priceMinorUnits,
        long entityVersion) {}

public record CachedPage<T>(
        List<T> items,
        int pageIndex,
        int pageSize,
        long totalElements,
        long indexGeneration,
        Instant generatedAt) {
    public CachedPage {
        items = List.copyOf(items);
    }
}
~~~

`List.copyOf` protects the list from direct mutation; items should also be immutable so Caffeine never returns in-place mutable objects. Redis requires compatible serializer/schema versions. You can add `queryPolicyVersion`, `nextCursor`, and source watermarks when the contract requires them.

`generatedAt` is business/application metadata and **is not automatically equivalent to HTTP `Age`**. If counts/facets come from a different snapshot than `items`, disclose it clearly or enforce synchronization.

## 16. TTLs, Empty Pages, and Multi-Tier Freshness

| Result type | Illustrative trial TTL | Additional guard |
| --- | --- | --- |
| Slowly changing public category page | 60–180 s | Publish event/generation |
| Hot search page | 30–90 s | Index generation/ranking policy |
| 5-minute trending | Until bucket end or shorter | Time bucket in key |
| Hot autocomplete prefix | 10–30 s | Admission and key limits |
| Legitimate empty result | 10–30 s | Invalidate when products are created |
| Personal orders | Consider bypass | ACL and after-commit |
| Checkout inventory | Never cache to commit | Source transaction |

These are **hypothetical experimental numbers**, not default SLOs. A 90-second index lag plus a 30-second query cache TTL can serve data older than 30 seconds from DB commit. Caffeine, Redis, and CDNs maintain independent lifetimes.

**An empty page is not an error:** valid 0-item query results can take a short TTL. DB timeouts, index unavailability, permission denials, or HTTP 503s **must never be cached as empty lists**.

**TTL jitter** keeps multiple keys from expiring together, yet does not stop 100 concurrent callers from missing the same hot key. Stampede prevention requires separate mechanisms.

## 17. Invalidation by Entity, Category, and Generation

A single product change can affect hundreds of query combinations. Three strategy families exist:

| Strategy | Principle | Best fit | Trade-off |
| --- | --- | --- | --- |
| TTL-only | Let entries expire naturally | Low-sensitivity, high-churn lists | Stale until TTL |
| Scoped invalidation | Bump category/tenant index version or delete subset | Queries with well-defined scopes | Must identify every affected scope |
| Dataset/index generation | Readers switch to new generation in keys | Many filters/rankings, batch publishes | Higher cache churn, version/snapshot management |

Namespace generation example:

~~~text
catalog-search:g27:<hash-of-normalized-query>
catalog-search:g28:<hash-of-normalized-query>
~~~

Once product data is published and index g28 is ready, new readers use `g28`. Old g27 keys may remain briefly yet are ignored by g28 readers; TTL/eviction reclaims their space later.

~~~mermaid
sequenceDiagram
    participant W as Catalog writer
    participant DB as Database
    participant I as Search index
    participant G as Generation registry
    participant R as Redis
    participant Q as Search reader
    W->>DB: COMMIT product version 8
    W->>I: Publish/reindex product
    I-->>W: Index generation g28 queryable
    W->>G: Publish activeGeneration=g28
    Q->>G: Read activeGeneration g28
    Q->>R: GET key(g28, query)
    R-->>Q: MISS
    Q->>I: Query generation g28
    Q->>R: SET key(g28, result)
~~~

**Critical detail:** never bump the active generation *before index g28 holds the data*, or search results from g27 will get cached under key g28. The generation registry must have durable, consistent semantics; placing it in a single asynchronously replicated Redis key does not prevent version rollbacks upon failover.

Bumping tenant-wide generation on every single product edit can destroy hit rates. You can scope generations by category/collection/snapshot or vary TTL by query type; measure trade-offs so caching does not turn into constant source load.

## 18. After-Commit Does Not Solve Races with Async Search Indexes

A typical flow:

~~~text
T0  DB transaction COMMITs product v8.
T1  App emits product.updated(v8).
T2  Redis invalidates by ID.
T3  Search index still holds v7 because consumer has not run yet.
T4  List cache MISSes, queries index -> v7.
T5  List cache is refilled with v7.
T6  Index finally updates to v8.
~~~

This is **invalidating too early relative to index publishing**. Remedies depend on the contract:

1. If eventual consistency is acceptable, use short TTLs and measure index lag/source freshness windows.
2. If lists must reflect the latest publish, allow **cache fills only from an index generation announced as ready**.
3. For read-your-writes use cases, read the authoritative source, require a minimum watermark on the search index, or temporarily bypass cache for the updating actor.
4. Record events via **transactional outbox** so sync intent survives post-commit crashes; idempotent consumers handle retries and reconciliation.
5. Separate “DB committed” from “search published” as **two distinct operational milestones**; never mark publish complete before the index is queryable.

A `@TransactionalEventListener(phase=AFTER_COMMIT)` avoids acting pre-commit, yet in-memory events lack durable delivery guarantees. Outboxes preserve sync intent durably, **without creating an atomic transaction** across DB, index, Redis, and CDN.

## 19. Late Loaders and Stale Data Resurrection After Eviction

Cache-aside has a fundamental race:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant D as Source/index
    participant C as Redis
    participant B as Writer B
    A->>C: GET queryKey
    C-->>A: MISS
    A->>D: SELECT page at g27
    D-->>A: Page g27
    Note over A: Paused before cache fill
    B->>D: Publish generation g28
    B->>C: Evict queryKey
    A->>C: SET queryKey=Page g27
    Note over C: g27 written back after invalidation
~~~

If the key **omits generation**, stale results can resurrect after DELETE. When the key includes `generation`:

~~~text
A cache fill -> key(g27, query)
B new reads  -> key(g28, query)
~~~

A does not overwrite g28’s key. Still, keep in mind:

- Generation must be captured **before querying and before building the key**, never fetching a newer version at PUT time while the payload is g27.
- To prevent readers from seeing stale data after g28 publishes, readers must observe the active new generation or verify minimum versions.
- When using conditional publish by `sourceVersion`, comparison and write must be **atomic at the sink**, e.g., optimistic CAS or Lua on the exact Redis key/slot; storing a version field in JSON without checking on PUT is useless.
- For list keys, gating solely on `productVersion` may be insufficient: a list depends on multiple products and index operations. **Dataset/index generation** is usually more suitable than a single entity version.
- Redis failover can lose unreplicated generation metadata writes; primary guarantees must anchor on an authoritative generation source.

Cache keys are part of the consistency protocol, not merely tidy hash strings.

## 20. Designing Spring Cache with an Admission Policy

Assume an immutable `NormalizedSearch` containing verified scope, filters, sort, page, size, locale, and generation. Define a condition caching only eligible queries:

~~~java
public record NormalizedSearch(
        String tenantId,
        String visibilityScope,
        String locale,
        String queryPolicyVersion,
        long activeIndexGeneration,
        String canonicalFilter,
        String canonicalSort,
        int pageIndex,
        int pageSize,
        boolean personalized) {

    public boolean cacheEligible() {
        return !personalized
                && visibilityScope.equals("PUBLIC_PUBLISHED")
                && pageIndex >= 0
                && pageIndex <= 3
                && pageSize > 0
                && pageSize <= 50;
    }
}
~~~

Example service:

~~~java
@Service
public class ProductSearchService {
    private final SearchRepository searchRepository;

    public ProductSearchService(
            SearchRepository searchRepository) {
        this.searchRepository = searchRepository;
    }

    @Cacheable(
        cacheNames = "catalogSearchPage",
        cacheManager = "redisCacheManager",
        key = "@searchKeyFactory.key(#p0)",
        condition = "#p0.cacheEligible()",
        unless = "#result == null"
    )
    public CachedPage<ProductSummary> search(
            NormalizedSearch query) {
        return searchRepository.execute(query);
    }
}
~~~

`SearchRepository`, `searchKeyFactory`, and `CachedPage` are illustrative types/beans. `condition` is evaluated before the cache operation using available arguments; `unless` inspects the method’s result afterward. When a query is ineligible for caching, the method still executes and must query the source with appropriate **rate limits and permissions**.

**Never let a client-supplied `personalized=false` flag decide authorization.** Scope must come from security context or server policy. The key factory must operate on the **exact same `NormalizedSearch`** as the repository and include every factor affecting output.

### TTL configuration belongs on CacheManager, not @Cacheable

~~~java
RedisCacheConfiguration pagePolicy =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(45))
                .disableCachingNullValues();

RedisCacheManager manager =
        RedisCacheManager.builder(redisConnectionFactory)
                .cacheDefaults(pagePolicy)
                .withInitialCacheConfigurations(
                        Map.of("catalogSearchPage", pagePolicy))
                .build();
~~~

This example needs imports and serializer/prefix/connection factory matching your Spring Data Redis version. **45 seconds TTL is hypothetical**; configure according to real freshness and traffic.

When multiple `CacheManager`s exist, specify the manager/resolver explicitly. `CompositeCacheManager` does not build a Caffeine L1 → Redis L2 pipeline by default.

## 21. Canonical Keys with Versions and Stable Fingerprints

A key factory can produce:

~~~text
catalog-search:v4:<HMAC-or-SHA256-of-canonical-query>
~~~

Canonical input:

~~~json
{
  "schema":"qkey-v4",
  "queryPolicy":"catalog-rank-v7",
  "tenant":"t7",
  "scope":"PUBLIC_PUBLISHED",
  "locale":"vi-VN",
  "indexGeneration":28,
  "filters":{"category":"office","statuses":["ACTIVE"]},
  "sort":[{"field":"price","direction":"ASC"},{"field":"id","direction":"ASC"}],
  "paging":{"type":"OFFSET","page":0,"size":20},
  "projection":"product-summary-v3"
}
~~~

A Java key factory can serialize via Jackson using a **fixed-field-order structure** and compute SHA-256:

~~~java
public final class SearchKeyFactory {
    private final ObjectMapper mapper;

    public SearchKeyFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String key(NormalizedSearch q) {
        Map<String, Object> canonical = new LinkedHashMap<>();
        canonical.put("schema", "qkey-v4");
        canonical.put("tenant", q.tenantId());
        canonical.put("scope", q.visibilityScope());
        canonical.put("locale", q.locale());
        canonical.put("policy", q.queryPolicyVersion());
        canonical.put("generation", q.activeIndexGeneration());
        canonical.put("filter", q.canonicalFilter());
        canonical.put("sort", q.canonicalSort());
        canonical.put("page", q.pageIndex());
        canonical.put("size", q.pageSize());

        try {
            byte[] bytes = mapper.writeValueAsBytes(canonical);
            byte[] digest = MessageDigest
                    .getInstance("SHA-256").digest(bytes);
            return "catalog-search:v4:" +
                    HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException |
                 NoSuchAlgorithmException e) {
            throw new IllegalStateException("Key encoding failed", e);
        }
    }
}
~~~

This snippet is illustrative with Java/Jackson imports and an `ObjectMapper` configured for deterministic serialization; no project files or commands were run. `NormalizedSearch` must carry all needed dimensions, or the key factory must accept additional verified metadata. In particular, `canonicalFilter`/`canonicalSort` must never be raw URL strings or rely on arbitrary `Map.toString()` ordering.

**SHA-256 does not encrypt data**; predictable queries risk brute-force recovery of raw keywords. HMAC with a securely managed secret may suit threat models needing key obfuscation. Regardless of hash choice, missing scope/page/generation still causes **semantic** cache collisions.

## 22. Limitations of Caffeine L1 and Redis L2

~~~mermaid
flowchart TD
    U["HTTP request"] --> L["Caffeine L1: per JVM"]
    L -->|"MISS"| R[("Redis L2: shared")]
    R -->|"MISS"| I[("Search index / Database")]
    I -->|"Page + generation"| R
    R -->|"Promote hot result"| L
~~~

One canonical key can span both tiers, yet **two TTLs do not coordinate automatically**:

- L1 retains a stale object after L2 DEL triggered by an update on another JVM.
- Stale L2 copies caused by replication lag/failover can be promoted into L1 on L1 MISS.
- Loading 50-item pages adds heap overhead; every JVM duplicates the hot set.
- Having both `CaffeineCacheManager` and `RedisCacheManager` does not create automatic multi-tier read-through; an explicit adapter/service is needed.
- When an HTTP CDN hits, requests never reach Spring to read L1/L2, making CDN purges and server-side invalidation distinct concerns.
- Redis serializes/deserializes objects while Caffeine holds Java references; keep DTOs immutable and serializers versioned.

Add L1 only when measured **conditional hit rate on traffic reaching the JVM**, reduced Redis QPS, improved p99, and heap/GC budgets justify it.

## 23. Cache Stampedes on Hot Search Queries

A popular query:

~~~http
GET /search?q=spring+boot&category=books&page=0&size=20
~~~

When the cache entry expires, 100 concurrent callers MISS, potentially triggering 100 search index queries. This is a **cache stampede** even with a valid canonical key.

Mitigations:

1. **Per-key local single-flight** inside each JVM: Caffeine `cache.get(key, loader)` or `@Cacheable(sync=true)` where supported by the provider within Spring constraints.
2. **Shared Redis cache** lets JVMs share entries, though concurrent misses can still hit the source multiple times.
3. **Distributed coordination** when duplicate-load metrics justify it, using lease TTLs, token-safe releases, and version fencing for late writers on sensitive workloads.
4. **TTL jitter** spreads expiration across multiple keys, though it does not prevent 100 callers on the same key.
5. **Rate limiters/bulkheads** prevent search index/DB overload during Redis outages or cold starts.
6. **Coordinated hot-query prewarming** instead of every JVM warming the entire list concurrently.
7. **Stale-while-revalidate** only for stale-tolerant data, still bounded by end-to-end freshness budgets.

`@Cacheable(sync=true)` does not create a distributed lock across 8 JVMs by default, and combining multiple `@Cacheable` annotations inside `@Caching` carries restrictions when `sync` is enabled. Never use a single global mutex blocking unrelated queries.

## 24. Cardinality Cost: Filter × Sort × Page × Tenant

Suppose possible variants within one TTL window are:

| Dimension | Variants |
| --- | ---: |
| Category | 10 |
| Status groups | 4 |
| Sort modes | 3 |
| Pages | 30 |
| Page sizes | 2 |
| Tenant/market cohorts | 20 |

Theoretical combinations:

\[
K = 10\times4\times3\times30\times2\times20=144{,}000\ \text{keys}.
\]

At **8 KiB** average page payload, payload alone is:

\[
144{,}000\times8\ \mathrm{KiB}
=1{,}152{,}000\ \mathrm{KiB}
\approx1.10\ \mathrm{GiB}.
\]

This is an **illustrative upper bound** if all combinations are requested and live concurrently, not a production measurement. It excludes Redis key/allocator/serialization/replication overhead and Caffeine heap/GC. Access patterns typically follow a Zipf skew: a few hot queries and a long tail with minimal reuse.

**Levers:** admit only hot/early pages, cap size/offset/filters, keep short TTLs for the long tail, configure `maximumSize`/`maximumWeight`, configure Redis `maxmemory` + eviction policies, avoid caching low-reuse personalized views, and never log individual query fingerprints as metric labels.

## 25. Measuring Effectiveness and Correctness of List Caches

| Metric | Question | Useful breakdown |
| --- | --- | --- |
| Cache hit/miss | Are pages genuinely reused? | Page depth, query family |
| Distinct query fingerprints | How many result variants exist? | Filter bucket, market |
| Raw-to-canonical ratio | Is normalization collapsing synonyms? | Policy version |
| Source QPS | Are DB/index queries reduced? | Query template/endpoint |
| API p50/p95/p99 | Is tail latency reduced? | HIT/MISS/fallback |
| Cache fill size/latency | Are values too heavy? | Page size/content type |
| Redis `used_memory`/`evicted_keys` | Is churn happening before TTL? | Namespace/node |
| Caffeine size/heap/GC | Is L1 worth its cost? | JVM/cache name |
| Index publish lag | Time from DB commit to queryable index? | Dataset/region |
| Cache invalidation lag | Time from publish to zero stale reads? | Scope/generation |
| Cross-page duplicates | Are paging contracts violated? | Offset/cursor/snapshot |
| Version mismatch | Do items/count/facets drift generations? | Query family |
| Authorization isolation | Are scopes ever mixed on cache hits? | Security tests |
| Stampede/source amplification | How many loaders per MISS? | Hot query bucket |

Never use raw keywords, high-cardinality user/tenant IDs, tokens, or individual digests as metric labels. Use controlled sampling/tracing and aggregate metrics by query group, policy, and cache/backend.

An illustrative calculation: at 10,000 search requests/s with hit rate `h=0.8`, roughly 2,000 source queries/s occur **if each MISS triggers one source query with zero load amplification**. During a Redis failure, actual source queries can jump toward 10,000/s or higher due to retries; thus hit rate alone cannot size source capacity.

## 26. Testing Cache Keys and Content Together

Test suite:

| Scenario | Two queries | Expectation |
| --- | --- | --- |
| URL param order changes | status before category vs. after | Same key if semantics match |
| OR-list order changes | [ACTIVE,DRAFT] vs. [DRAFT,ACTIVE] | Same key if treated as a set |
| Sort direction changes | price ASC vs. DESC | Different key |
| Sort priority changes | price,name vs. name,price | Different key |
| Page changes | page 0 vs. 1 | Different key |
| Size changes | size 20 vs. 50 | Different key |
| Tenant/visibility differs | t7-public vs. t7-editor | Different key |
| Locale differs | vi-VN vs. en-US | Different when representation changes |
| Ranking policy differs | rank-v6 vs. rank-v7 | Different key |
| Generation differs | g27 vs. g28 | Different key |
| Invalid input | size 10000, invalid sort field | Reject before cache lookup |
| Empty valid result | Successful query, 0 items | Cacheable with policy-defined short TTL |
| Source timeout | DB/search failure | Do not store fake empty result |

Add a **query equivalence oracle test**: over a controlled dataset, execute two raw queries collapsed by the normalizer and compare **items, order, count, and page metadata**. Unit tests asserting identical hashes do not prove the source returns identical results.

Include integration tests with real Redis serialization, per-JVM Caffeine heap, `sourceGeneration` fields, and a real Spring proxy so `@Cacheable` intercepts. Check self-invocation because `this.search(...)` inside the same bean in proxy mode bypasses caching advice.

## 27. Testing Mutations, Failover, and Races

1. **Price change:** product moves from page 0 to page 1; verify scope invalidation/generation updates properly.
2. **Insert/new document:** new item matches a previously empty query; negative entry must expire/invalidate.
3. **Category/status change:** both old queries *and new queries that may now contain the item* are handled.
4. **Ranking policy rollout:** v6/v7 have distinct keys, never reusing stale results.
5. **Index lag:** DB commits v8 while index is at g27; never cache g27 under a prematurely published g28 generation.
6. **Late loader:** reader g27 pauses before PUT; writer publishes g28; reader must not overwrite namespace g28.
7. **Offset concurrent insert:** verify duplicates/gaps are either allowed or rejected per contract.
8. **Cursor tampering:** tokens with wrong scope/expiry or query fingerprint must be rejected.
9. **Redis outage/failover:** MISS differs from timeout; source QPS is bounded, cache version does not regress past SLA.
10. **Multi-JVM:** B’s L1 can be stale when A deletes Redis; test fanout/TTL/reconciliation.
11. **Cache stampede:** 100 concurrent callers on the same query; measure duplicate loads and single-flight effectiveness.
12. **Cardinality attack:** many random pages/filters must not exhaust memory.
13. **Partial failure:** one cache evicts while another times out; verify retry/outbox and observability.
14. **Permission revoke:** cached HIT queries must never bypass new scope checks.

Use **barriers/latches/fake clocks** to deterministically reproduce races instead of random sleeps. In production-like testing, measure p99 and source QPS during and after failures, not just HTTP 200 status.

## 28. Case Study: SaaS Catalog with Search, Lists, and Recommendations

An e-commerce application runs **8 Spring Boot replicas**, a shared Redis cache, and local Caffeine caches for certain configurations. The catalog has 100,000 products, multiple tenants/markets, and two search modes: category browse and full-text. The database is the authoritative source; the search index updates asynchronously after publishing.

Use cases:

~~~text
GET /public/products?category=office&sort=popular&page=0&size=20
GET /public/search?q=ban+hoc&sort=relevance&page=0&size=20
GET /public/search?q=ban+hoc&sort=price,asc&page=1&size=20
GET /me/favorites?page=0
POST /admin/products/42/publish
POST /checkout/hold-inventory
~~~

**Illustrative business requirements:**

- Public browse/search tolerates short-term staleness, yet must never leak unpublished products.
- Requests sharing market, locale, visibility, filters, sort, and page should reuse results.
- Users paging across two consecutive pages **may** see minor drift because the catalog is not frozen, except in dedicated snapshot-based export modes.
- Publishing a product must separate DB commit from **search index becoming queryable** before announcing the new generation.
- Personalized pages (favorites) must never enter public shared Redis keys.
- Checkout never uses cached results to decide inventory reservations.

**Proposed design:**

1. Define `NormalizedSearch` after parsing/validation/authorization; both repository and cache keys use it.
2. Cache `catalogSearchPage` in Redis with a trial 45-second TTL; admit only pages 0–3, size ≤50, and non-personalized queries.
3. Produce the same fingerprint for semantically identical queries with reordered URL params; produce distinct fingerprints when sort/page/tenant differ.
4. Page DTO includes items, total, generation, generatedAt, and projectionVersion; keep DTOs immutable to prevent side effects.
5. Include `searchPolicyVersion` whenever synonyms, rankings, or default sorts change.
6. After DB publish, write an outbox event; the indexer updates and confirms generation g28 is queryable before updating the active generation.
7. Readers fetch g28 from a trustworthy generation registry; g27 keys are never selected for requests requiring g28.
8. If Redis is unavailable, query the search index under concurrency/QPS limits without returning fake empties; correctness-first endpoints can return controlled errors.
9. Local Caffeine holds feature configs and a measured hot set only, not all search pages across 8 JVMs.
10. If an HTTP CDN caches public pages, configure `Cache-Control`/ETag/`Vary` and purge per publish policy; do not assume HTTP TTL equals Redis TTL.
11. Monitor hot query HIT/MISS, p99, source QPS, index lag, stale reads, and memory/cache churn.
12. Test role/tenant isolation, late loaders, index refresh races, cache outages, and publish bursts.

### A change propagating across tiers

~~~mermaid
sequenceDiagram
    participant W as Admin publish
    participant DB as DB + outbox
    participant I as Search index
    participant G as Active generation
    participant R as Redis query cache
    participant CDN as CDN/browser
    W->>DB: COMMIT product version 8 + event
    DB->>I: Consumer indexes event v8
    I-->>G: Generation g28 queryable
    G->>G: Publish g28
    Note over R: New readers use key g28, no need to DEL every g27 key
    G-->>CDN: Purge/refresh signal if SLO requires
    CDN->>R: Request page in g28
    R-->>CDN: MISS -> index -> new result
~~~

The diagram is a **business model**, not a promise that these systems participate in a single transaction. Outboxes require idempotent consumers with explicit retry/lag tracking; generation publishing requires authoritative management; and CDN purging is a separate distributed system with its own latency.

**Metrics to prove:** on cache HIT, p95/p99 and index QPS drop; on publish, stale windows stay within SLA; on Redis/index/CDN failures, no unauthorized data leaks and sources do not overload.

## 29. Anti-Patterns in List and Search Caching

| Anti-pattern | Consequence | Alternative |
| --- | --- | --- |
| Cache every `GET` by raw URL | Duplicate keys from param order, scope leaks | Canonical normalized query |
| Key contains only keyword | Sort/page/tenant collide wrongly | Filter+sort+page+scope+policy |
| Omit page size/cursor from key | Wrong slice and metadata | Include mode and paging parameters in key |
| SQL sort without tie-breaker | Pages vary across executions | Total order with unique ID |
| Store raw search keywords in Redis/logs | May expose sensitive terms | Fingerprints, privacy controls |
| Use hashes as authorization | Users can read wrong data | Authorization and scoped keys |
| Store full DTOs on every deep page | Bloated memory/serialization | Admission and IDs/DTO choice per workload |
| Invalidate only product-by-ID entry | Lists/counts/facets stay stale | Generation or invalidation graph |
| Delete all query keys on every update | Miss avalanche and costly scan/DEL | Measured scope/generation/TTL |
| Bump generation before new index is queryable | Stale results cached in new namespace | Publish version after index ready |
| Rely on 30 s TTL to promise stale ≤30 s | Index/CDN/server caches add separate lags | End-to-end freshness SLO |
| Serve 304/ETag from stale Redis | HTTP validates wrong business copy | Validators tied to representation/source version |
| Cache timeouts as empty results | Fake “No products found” | Separate cache errors from legitimate empty |
| Treat `@Cacheable(sync=true)` as cluster-wide lock | Multi-JVM stampedes still happen | Source budget, coordination when needed |
| Return ordered IDs ignoring consistency | Hydrates values from mismatched versions | Snapshot/generation or eventual contract |
| Promise cursor is always snapshot-consistent | Row updates still cause drift | Snapshot tokens/DB isolation |
| Cache personalized rankings under public key | Cross-user data leaks | Private scoped keys or bypass |
| Measure only HIT rate | Hides staleness/security/cost bugs | Measure correctness, lag, p99, source QPS |

**Flawed design cannot be fixed with a stronger Redis cluster.** A query cache key missing tenant or ranking policy produces logic bugs even when Redis runs flawlessly.

## 30. Pre-Enablement Checklist for Search Result Caching

~~~yaml
# Architectural checklist, not a production configuration file.
service: DATA_CACHING
chapter: Business Design
topic: Caching Paginated Lists and Search Results
purpose: reduce-latency-and-source-load-with-controlled-freshness
query:
  normalizedBy: shared-validator
  tenantScope: trusted
  acl: checked-before-cache-hit
  filter: canonical
  sort: deterministic-with-tie-breaker
  paging: offset-or-cursor-with-scope
  rankingVersion: explicit-if-needed
value:
  type: immutable-page-or-ordered-ids
  metadata: count-and-generation-if-needed
  projectionSchema: versioned
cache:
  admission: hot-public-bounded-pages
  backend: redis-shared-with-optional-caffeine-L1
  ttl: measured-and-bounded
  capacity: bounded-by-size-or-weight
freshness:
  source: authoritative
  indexLag: measured
  invalidation: after-publish-or-generation
  staleWriter: version-aware-protection
  cdn: separately-managed-if-present
resilience:
  sourceFallback: bounded
  cacheFailure: not-negative-result
  hotMiss: coalescing-and-backoff
observability:
  - cache-hit-miss
  - unique-key-count
  - source-qps
  - api-p95-p99
  - index-publish-lag
  - stale-read-and-acl-isolation
~~~

Practical verification:

1. **Is this a paginated list or search result?** Which factors alter membership/ordering/ranking?
2. **Who is authorized to share results?** Tenant, market, role, user-level permissions, locale, experiment bucket?
3. **Are filters/sorts/paging normalized before both key building and source query?** Are both implementations truly equivalent?
4. **Is there a unique tie-breaker?** If clients read two pages at different times, does the contract allow duplicates/gaps?
5. **What does the page result include?** Do items, count, facets, and `nextCursor` share a generation or consistency policy?
6. **Cache full DTOs or ordered IDs?** What are the GET/fanout/serialization costs and field staleness implications?
7. **Which pages have enough reuse to cache?** Is there admission control for deep pages, rare keywords, and personalization?
8. **Where does TTL come from?** Does the freshness budget sum index lag, Caffeine, Redis, and CDN?
9. **Which change events must invalidate?** Are items moving *out of* as well as *into* computed query lists covered?
10. **When does generation publish?** Is the new index queryable? Can the registry regress after failover?
11. **Can a paused loader write stale results after invalidation?** Are versioned keys/fencing in place?
12. **How many source loads does one cache MISS trigger?** Are single-flight, limiters, and coordinated warm-up present?
13. **When Redis times out, is there a fallback budget?** Are legitimate empties distinguished from source errors?
14. **Have multi-JVM and permission tests run?** Can cache HITs bypass authorization?
15. **Are both cost and correctness measured?** p99, index QPS, memory, unique keys, stale reads, lag?

## 31. Self-Check Questions

1. Why is a cached page usually harder to invalidate than a single product by ID?
2. When a product changes price and leaves page 0, why can a dependency index tracking only pages currently containing the product still miss entries?
3. Compare caching full page DTOs vs. ordered IDs: which saves storage yet increases round trips?
4. Can an incomplete candidate set accurately compute pages for arbitrary filters/sorts?
5. Why must cache keys carry permission scope even when endpoint URLs look identical?
6. When may two URLs with reordered filter params share the same cache key?
7. Is `minPrice=0` always equivalent to omitting `minPrice`? Give a NULL example.
8. Why must `ORDER BY` field lists not be sorted alphabetically during canonicalization?
9. What does tie-breaker `id ASC` solve, and what does it fail to solve when the dataset mutates?
10. How must cursor tokens bind filters/sorts/tenants/generations?
11. In relevance search, when can result order change even though no product record changed?
12. Under what conditions can counts and facets be cached without page/sort in their keys?
13. When the DB committed v8 while the index is still on v7, why is bumping the active generation early dangerous?
14. How do g27/g28 versioned keys handle late loaders?
15. If a new Redis primary after failover loses the latest generation write, what protection is needed?
16. What is `@Cacheable(condition=...)` evaluated against? How does it differ from `unless`?
17. Does `@Cacheable(sync=true)` provide single-flight across all Spring Boot replicas?
18. With 10 categories, 4 status groups, 3 sorts, 30 pages, 2 page sizes, and 20 tenant cohorts, how many maximum key combinations exist by multiplication?
19. Does a 30-second TTL guarantee data staleness never exceeds 30 seconds from DB commit? Why?
20. How does a legitimate empty search result differ from a search index failure?
21. Why is a system with a high cache HIT rate yet unauthorized, stale, or mis-paginated data still broken?
22. Design a test for late loaders and cross-page duplicates using barriers/fake clocks.
23. When is it better to skip list caching altogether, and why does adding more cache managers not fix that issue?
24. If a CDN was purged while Caffeine/Redis remained stale, what might users receive from origin?

## 32. Conclusion: Caching Derived Results Is a Business Decision

**Caching paginated lists and search results** is worthwhile only when those results see sufficient reuse and have an explicit contract for **membership, ordering, paging, visibility, ranking version, and freshness**. These constraints cannot be inferred from a bare URL or a single `@Cacheable` annotation.

Caching full page DTOs typically optimizes network HITs at the cost of data duplication; ordered IDs reduce field duplication yet do not automatically keep order/membership fresh; candidate sets fit only when bounded and complete. TTLs do not fix source-index lag, late loaders, pagination snapshots, or access control. Scope/generation invalidation must be published at the exact milestone where **indexes/data are ready**, paired with outboxes when durability is required.

In **DATA_CACHING**, combine **shared Redis**, local Caffeine only where benefits justify it, and Spring Cache with proper keys and admission policies, then measure **source QPS, API p95/p99, hit/miss, key cardinality, index lag, stale reads, and memory**. Transaction-committing data remains the responsibility of authoritative databases and services.

**A good list-caching design does not merely return pages fast: it returns the right result set to the right user, in the right order and version, within measured staleness and cost bounds.**
