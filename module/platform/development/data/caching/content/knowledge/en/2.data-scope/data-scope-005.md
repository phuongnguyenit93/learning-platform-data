# Choosing the Storage Unit: Object, Query Result, Page, or Collection

> **Module:** DATA_CACHING · **Chapter:** Data Scope

In a cached system, the question "use Redis or Caffeine?" comes **after** a more fundamental question: **which unit of data does each cache entry represent?** You can store a single product object, an entire search result, a single paginated page, or a curated list of products in a category. On the exact same origin data, these four choices lead to very different key designs, entry counts, cache hit probabilities, update costs, and stale-data risks.

The goal of the DATA_CACHING module is to reduce latency and origin load **while keeping correctness, freshness, and capacity under control**. Selecting the storage unit is a data-scope design step that lays the foundation for lessons on cache keys, TTL, eviction, invalidation, cache stampede protection, distributed caching, Caffeine, Redis, Spring Cache, and operational measurement.

## 1. What Should You Decide After This Lesson?

For every data read flow, you should be able to answer:

1. Is the user requesting **a single record, a filtered query result, a paginated slice, or a business-meaningful group of items**?
2. Which requests may share the same entry, and which attributes must be part of the cache key?
3. When a record is created, updated, deleted, or has permissions changed, **which entries risk becoming wrong**?
4. How large is an entry, how many keys can be generated, and how many keys get accessed again before TTL expires?
5. If a cache miss occurs or the cache goes down, does the system still return the right result from the origin?

## 2. How Do the Four Storage Units Differ?

Suppose an e-commerce service has the following data:

- A product with `id`, `tenantId`, name, price, status, and `updatedAt`.
- `GET /products/735` returns product details.
- `GET /products?category=42&sort=newest&page=0&size=20` returns one category page.
- `GET /products/search?q=keyboard&brand=A` returns filtered search results.
- The homepage needs a curated group of "20 featured products" selected by business rules.

| Cache Unit | What Does an Entry Store? | Typical Key | Advantage | Primary Risk |
| --- | --- | --- | --- | --- |
| **Object** (*object/entity view*) | A single object or DTO by ID | `product:v3:t17:id735` | Multiple screens reuse one object; invalidation by ID | Does not reflect changes to list order, counts, or membership |
| **Query result** | List of IDs, records, or computed output from a filter set | `search:v2:t17:hash(filters)` | Avoids re-running expensive queries/computations | Huge key space; one record change can affect many queries |
| **Page** | A paginated slice or pre-built slice response | `category-page:v4:t17:c42:sort-newest:p0:s20` | Fast serving of the exact slice users open most | Inserts/deletes/reorders can shift items across multiple pages |
| **Collection** | A business-defined group of items, usually IDs and order | `featured:v2:t17:locale-vi` | Stable group key; convenient membership reuse | Must track items entering/leaving the group and sync with objects |

**Distinguishing two easily confused concepts:** A "query result" is tied to **arbitrary query inputs** like keywords, multiple filters, or price ranges; a "collection" is tied to a **named logical group** such as `featured-products`, `category:42:top20`, or a managed list of product IDs. A collection may be built using a query, yet its key, update mechanism, and reuse scope are usually driven by business semantics.

The word "page" in caching can also refer to a **full HTML/HTTP response**. This lesson focuses on **one page of paginated results**; Section 5 adds context on full HTTP response caching.

## 3. Object Caching: Small, Easily Reusable Units

### 3.1. When to Choose It

An object is a sensible unit when:

- It has a stable ID and is read across multiple flows: product details, cart, related items, category listings.
- Individual objects can be updated independently and changes can be detected.
- Certain "hot" IDs are read many times within the TTL window.
- The cached representation is safe to share with the intended user set.

For example, reading `productView(tenant=17, id=735)` creates a cache entry:

~~~text
Key:
  product-view:v3:tenant=17:id=735

Value:
  {
    "id": 735,
    "name": "Mechanical Keyboard",
    "displayPrice": 1250000,
    "currency": "VND",
    "updatedAt": "2026-01-12T08:30:00Z"
  }
~~~

In this example, `product-view` is a **read DTO** with explicitly scoped fields and access boundaries—not a JPA entity managed by a persistence session. Putting ORM entities with lazy proxies or bidirectional relationships directly into Redis can cause serialization failures, unexpected queries, or persistence-context coupling.

### 3.2. Caching Objects Is Not Caching Lists

Suppose category 42 is sorted by `updatedAt DESC`. When product 735 changes its name and `updatedAt`:

- Object entry `product:735` must be invalidated or updated.
- Product 735's **position** in the category may change.
- Previously cached ID lists or pages can also become wrong, **even if every individual object is re-read from the origin**.

This is a common bug: updating the object cache while forgetting to invalidate caches holding **membership, ordering, and counts**.

### 3.3. Choose a Small, Safe Representation

Cache immutable DTOs containing only fields actually needed. If pricing, inventory, or visibility varies by user, **do not share** a single `ProductView` keyed only by ID; you can:

- Separate public metadata (`ProductPublicView`) from personalized pricing.
- Add tenant, price tier, locale, currency, or permission version to the key **whenever they actually alter the value**.
- Avoid caching sensitive data unless backed by commensurate isolation, deletion, and freshness controls.

Remember that an object can have multiple representations: detail view, product card, mobile summary. Avoid stuffing unused fields into every entry, while also avoiding too many variants that fragment hit rate.

## 4. Query-Result Caching: Valuable for Expensive, Repeated Queries

### 4.1. What Gets Stored?

A search request can depend on keywords, filters, sorting, tenant, access rights, and data version. Two value patterns are common:

**A. Store full results**

~~~text
search-result:v2:t17:filterhash=8fd... ->
  [{id: 735, name: ..., price: ...}, {id: 918, ...}, ...]
~~~

Suitable when results are relatively small, change rarely, and response assembly is a significant cost. Drawback: the same product is duplicated across many entries; updating one product field can require broad invalidation.

**B. Store result IDs and metadata**

~~~text
search-ids:v2:t17:filterhash=8fd... ->
  {ids: [735, 918, 221], total: 3, generatedAt: "..."}
~~~

Then fetch each `ProductView` by ID (potentially from an object cache), **preserving the ID list order**. This avoids duplicating object content, but adds the fan-out cost of multiple object lookups; hydrating IDs one-by-one from the DB can trigger an N+1 problem. Use batch lookups when appropriate.

The `total` field also has its own correctness lifecycle. Validating the ID list does not mean total result counts, facets, or aggregations remain accurate.

### 4.2. Normalize Query Keys

Semantically identical requests must produce **the same key**:

~~~text
?brand=A&color=black&sort=price_asc
?sort=price_asc&color=black&brand=A
~~~

Illustrative key-generation workflow:

~~~text
1. Identify tenant and allowed data scope.
2. Normalize filters: field names, values, data types, default values.
3. Sort order-independent filters; preserve order where semantics require it.
4. Include explicit sort, locale, currency, projection, and algorithm version.
5. Serialize into a deterministic (canonical) format.
6. Hash the canonical representation, prepend prefix and cache key version.
~~~

Never use raw, unnormalized query strings directly. Never include tokens, passwords, or raw personal data in keys or logs. If using truncated hashes, evaluate collision probability; hashing **does not automatically add** tenant isolation or enforce authorization.

### 4.3. When to Avoid Query Caching

Suppose 100,000 search requests generate 95,000 distinct filter combinations within 5 minutes, while the planned TTL is 30 seconds. Many results expire before a second read ever happens. Storage, key generation, invalidation, and memory costs can exceed the queries saved.

Moreover, changing a single product can affect many queries: not only queries that previously **matched** the product, but also queries that previously **did not** (because the edit makes it match the filter). Hence, simply "finding queries containing this ID and deleting them" is often **not enough** for accurate invalidation.

Better candidates are a small set of repeated queries, very expensive analytical queries, constrained filters, or filters normalized into stable buckets.

## 5. Page Caching: A Specific Slice of Results

### 5.1. Paginated Pages

For an API:

~~~http
GET /products?category=42&sort=newest&page=0&size=20
~~~

You can store the 20 items of page 0 instead of the entire category. The key must include:

~~~text
product-page:v4:tenant=17:category=42:
sort=newest:page=0:size=20:locale=vi
~~~

For cursor pagination, the key can use the normalized `cursor` (or token hash) instead of `page`; query conditions, sort order, and data scope must still be included. Never mix pages with different sizes or sort orders.

**Page-shift problem:** If a new product appears at the top of a category, the 20th item may shift onto page 1. Both cached page 0 **and** cached page 1 become inconsistent. Invalidating only the new product's cache is not enough.

For frequently changing lists, consider:

- Short TTLs for heavily accessed initial pages.
- A category/filter version in the page key to create a new key "generation" when membership/order changes.
- Cursor pagination with a stable sort criterion and, if business requires, snapshot/consistency mechanisms across pages.
- Skipping caching for deep pages that receive almost no repeat hits.

A cursor alone does not automatically guarantee cross-page consistency when records are inserted, deleted, or reordered; that depends on the query and snapshot mechanism.

### 5.2. Caching Full HTML or HTTP Responses

For public pages such as landing pages or static catalog pages, you can cache the **entire rendered response**, including content, locale, and variants affecting output.

~~~text
http-page:v2:public:locale=vi:
path=/catalog/keyboard:theme=standard
~~~

Response caching requires evaluating HTTP semantics:

- `Cache-Control`, `ETag`, `Last-Modified`, and revalidation behave differently from an internal application cache.
- `Vary` specifies which request headers alter the response; it must align with reverse proxy/CDN keys.
- Cookies, login state, personalized pricing, or user info can make a response unsafe for public sharing.
- With full-page caching, changing even a small block can force rebuilding the entire response.

A **paginated page** is an API result unit; an **HTTP page** is a complete response. Both are called "page cache," yet their costs and safety boundaries differ.

## 6. Collection Caching: Managing Membership and Order

A collection is a business-named list or grouping, for example:

~~~text
featured-products:v2:tenant=17:locale=vi ->
  {
    "orderedIds": [735, 102, 918, 221],
    "selectionVersion": 41,
    "generatedAt": "..."
  }
~~~

Here the value can be an **ordered list of IDs**, using an object cache to hydrate details. When the group is very small and rarely changes, you can also store the DTOs directly to reduce lookup hops.

### 6.1. How Does a Collection Differ from a Query Result?

| Question | Business Collection | Flexible Query Result |
| --- | --- | --- |
| Who defines the group? | Explicit rule: "featured products", "category 42 top 20" | Filter combinations supplied per request |
| Key count | Usually known upfront or bounded | Can grow huge across filters and keywords |
| When does it update? | Membership events, re-curation schedule, group version | Origin data changes affecting filters |
| Can IDs be stored separately? | Very suitable | Suitable if expensive fan-out is avoided |
| Common discrepancies | Deleted IDs, changed order, missing new members | Results no longer match filter, wrong count/facets |

For instance, "featured products" curated daily as 20 IDs by editors can be cached under one key per tenant and locale. By contrast, "all in-stock black products priced 1–2M sorted by rating" is typically a query result with many variants.

### 6.2. Separating Membership from Item Data

A pragmatic architecture:

~~~text
GET /home/featured
       |
       v
Collection cache: featured:t17 -> [735, 102, 918]
       |
       v
Batch fetch ProductViews:
   object cache by ID -> miss reads DB in batch
       |
       v
Assemble results in exact order [735, 102, 918]
       |
       v
Response
~~~

Advantage: renaming a product does not necessarily force rebuilding the ID list. When an ID is removed from the group, invalidating the collection is mandatory. **Splitting caches does not eliminate synchronization needs:** version mismatches between membership and objects can produce inconsistent snapshots.

If a "featured group" represents a point-in-time snapshot, such as a leaderboard frozen at 09:00, you can store a **versioned snapshot containing both items and values**. Preserving intra-snapshot consistency then matters more than reusing standalone objects.

## 7. Each Unit Leads to a Different Invalidation Strategy

Consider an event: product 735 is renamed, increases in price, and moves from category 42 to 43.

| Unit | Which Changes Threaten Entry Validity? | Typical Response |
| --- | --- | --- |
| Object `product:735` | Any field in the DTO changes | Evict/update by ID after origin write commits |
| Price/category filter queries | Product starts/stops matching filter, or order/count changes | Evict related query families, bump data version, or rely on appropriate TTL |
| Category 42/43 pages | Membership or sort changes shift pages | Invalidate pages by group/version, not just the page that previously held 735 |
| Collection `category:42:top20` | Product leaves group or ranking changes | Recompute or invalidate category 42 membership; possibly 43 too |
| HTTP page using this data | Response renders the modified fields/groups | Purge/revalidate corresponding responses, minding CDNs and cache tiers |

### 7.1. TTL, Eviction, and Invalidation Do Not Replace Each Other

- **TTL** bounds how long an entry is considered valid by policy; it does not detect changes immediately.
- **Eviction** frees space based on size/popularity/budget; an evicted entry may still be fresh, while an un-evicted entry may already be stale.
- **Invalidation** proactively marks or deletes entries because the origin or rules changed.

If you need to cap data age from load time, use write-based expiration (`expire-after-write`) or versioning; relying solely on `expire-after-access` can keep "hot" entries alive indefinitely even after the origin changes.

Short TTLs reduce staleness windows under some conditions, yet also cause more misses, higher origin load, and the risk of synchronized expirations. Base the choice on **acceptable staleness**, update frequency, miss cost, and invalidation support.

### 7.2. Invalidation Must Respect Transaction Commit Timing

When updating the DB inside a transaction, ensure cache deletion/update corresponds to **committed data**, not merely when a service method returns. Deleting the cache too early allows a concurrent request to reload the old value before the DB commits.

Across multi-instance applications, publishing invalidation events, using an outbox, or versioning keys helps all instances see the same change. You still need to handle delivery failures and execution ordering; if strong consistency is required, never assume cache-aside + TTL meets it.

## 8. Process for Choosing a Cache Unit

A simple decision flowchart:

~~~mermaid
flowchart TD
    A["Identify expensive and repeated read path"] --> B{"Does user need a single object by ID?"}
    B -->|Yes| C["Evaluate object cache first"]
    B -->|No| D{"Is output a stable business group?"}
    D -->|Yes| E["Evaluate membership-based collection cache"]
    D -->|No| F{"Are the same pages accessed repeatedly?"}
    F -->|Yes| G["Evaluate page cache by filter + page/cursor"]
    F -->|No| H{"Are expensive queries/computations repeated with same params?"}
    H -->|Yes| I["Evaluate query-result cache"]
    H -->|No| J["Optimize origin; do not add cache yet"]
    C --> K["Verify permissions, TTL, invalidation, hits, memory"]
    E --> K
    G --> K
    I --> K
~~~

The diagram is a **starting point**, not a ban on combining units. One product can live in an object cache, inside an ID collection, and appear on page 0; when combining units, define invalidation relationships and measure total cost.

### 8.1. Six Checks Before Deciding

**1 — Reuse boundaries.** Who may read the same value? Does it vary by tenant, permission, locale, currency, price tier, or time? A key missing a dimension can leak data.

**2 — Access pattern.** Within a TTL-sized window, how many requests hit each key? What share of traffic do the top 1%, 5%, and 10% of keys generate? Measure by logical key, not just URL.

**3 — Freshness and dependencies.** When the DB changes, which objects, queries, pages, collections, or responses are affected? Are there reliable change events, or only TTL?

**4 — Capacity.** Estimate concurrent entries × value size, plus keys, metadata, serialization, overhead, replication, and headroom. Do not count JSON payload alone.

**5 — Miss cost.** How many SQL queries or downstream calls does a miss trigger? Will concurrent misses on one key cause a *stampede*? Consider single-flight/per-key locking, TTL jitter, or controlled refresh if needed.

**6 — Re-measurement criteria.** Do p50/p95/p99 latency, hit/miss, DB reads, CPU, cache memory, evictions, staleness, and failure error rates improve? Simply "getting cache hits" is not enough to declare success.

## 9. Example Object-Layer Implementation with Spring Cache

A Spring Boot example using Spring Cache on a DTO read method:

~~~java
@Service
public class ProductReadService {
    private final ProductRepository repository;

    public ProductReadService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productPublicViewV3",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPublicView getPublicProduct(long tenantId, long productId) {
        return repository.findPublicView(tenantId, productId)
            .orElse(null);
    }
}
~~~

This is an **illustration of cache scope**, not a complete production configuration. It assumes `ProductPublicView` contains no user-specific data and the query is always scoped by tenant. `null` is not cached here because `unless` excludes null results; if negative caching is used, it needs a short TTL and evaluation of newly created records.

- `cacheNames` isolates data representations; the version suffix supports schema/cache-format evolution.
- `key` includes tenant and ID because both determine the shareable value.
- The underlying provider can be **Caffeine** (local per instance) or **Redis** (shared across instances); sharing and invalidation mechanics differ.
- Spring Cache normally operates via AOP proxies: self-invocation within the same instance may bypass the proxy and skip the annotation. Verify actual application behavior.

**Note on writes:** This snippet omits update methods; in a real system, define post-commit invalidation paths and also account for related collections, queries, and pages. Adding `@CacheEvict` only for product IDs without handling categories can leave listing pages stale.

## 10. Selection Table for an E-Commerce Service

Suppose workload is measured over 10 peak minutes:

| Flow | Read Rate | Access Characteristics | Unit to Trial First |
| --- | --- | --- | --- |
| Product detail | 180 req/s | 80% of reads target top 5% IDs; metadata changes infrequently | **Object** by tenant + ID |
| Free-text search | 70 req/s | 92% of keyword/filter combinations do not repeat within planned TTL | **Do not cache query results yet**; optimize search, inspect popular queries |
| First page of category | 90 req/s | Page 0 is opened frequently; page 20 very rarely | **Page 0** or **top-ID collection** per category |
| "Featured" list | 50 req/s | Same 20 IDs for all public users in the same locale | **Collection** of IDs; optionally paired with object cache |
| Logged-in pricing | 100 req/s | Contract pricing per customer, updated near real-time | Evaluate correctness and permission keys first; possibly do not cache |

These numbers are **hypothetical for analysis**, not universal recommended thresholds. In practice, a low hit-rate setup may still pay off if it avoids an extremely expensive computation, while a high hit-rate setup may be unacceptable if stale errors carry severe consequences.

### 10.1. Estimating Entry Count

Suppose there are 40,000 products, each `ProductPublicView` taking 3 KiB of payload. Keeping all of them:

~~~text
40,000 × 3 KiB = 120,000 KiB ≈ 117.2 MiB payload
~~~

In reality, add key/value overhead, library structures, serializers, fragmentation, replication, and headroom. If just 4,000 hot products serve most requests, bounding the working set can cut memory substantially.

Conversely, a query cache with 10 keywords × 20 filters × 5 sort orders × 30 pages can produce **30,000 keys** before even factoring in tenant, locale, and permissions. Not all keys will coexist simultaneously, yet it illustrates why key cardinality must be estimated.

### 10.2. Estimating Average Time Saved on a Read Segment

With an object cache:

- Origin access cost `T_source = 75 ms`.
- Cache lookup `T_lookup = 3 ms`, incurred on both hits and misses.
- Expected hit ratio `h = 0.85`.

Ignoring write costs, secondary overhead, and load fluctuations:

~~~text
E[T_cached] ≈ T_lookup + (1 - h) × T_source
            ≈ 3 + 0.15 × 75 = 14.25 ms
~~~

This is an **average estimate for the read segment**, not full-endpoint p95. Measured hit rate in production and miss latency under peak load determine real gains. For a low-hit query cache, lookup, network, and memory overhead can make net benefit minimal.

## 11. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Caching entire result sets and paginating in the app | Huge values, expensive misses, wasted transfer | Choose page, bounded group, or ID list as appropriate |
| Caching objects individually while assuming lists stay fresh | Wrong membership, order, and counts | Trace relationships from updates to queries/pages/collections |
| Using raw URLs as query keys | Reordered params create duplicate keys or omit tenant/permissions | Normalize parameters, version representations |
| Caching page 0 without `sort` or `size` in key | Wrong item order or count returned | Include every output-determining dimension in the key |
| Putting personalized prices into a public cache | Possible data leak or wrong prices | Separate public data; scope keys by permitted boundary |
| Caching full ORM entities | Lazy-loading errors, serialization failures, bloated values | Cache immutable read DTOs and deliberate projections |
| Relying solely on eviction for freshness | Stale entries linger in memory | Policy-driven TTL plus invalidation/versioning |
| Invalidating before DB commit | Concurrent requests reload pre-commit stale data | Time invalidation after commit and handle races |
| Storing an ID list and fetching objects one by one from DB | N+1 problem, eroding cache gains | Batch hydrate; measure the miss path too |
| Using the same TTL for every unit | Excessive misses or excessive staleness | Classify by freshness, miss cost, and update frequency |

## 12. Case Study Exercise and Suggested Solution

An online learning service has:

1. `GET /courses/{id}`: view course metadata, accessed by many users.
2. `GET /courses?keyword=...&level=...&page=...`: search with many filters, few repeated combinations.
3. `GET /home`: shows 10 courses selected weekly by editors.
4. `GET /my-progress`: individual learning progress, changing after every completed lesson.

**Task:** Choose a cache unit for each flow. Identify keys, invalidation events, and correctness risks to handle.

**Suggested Solution:**

| Flow | Direction | Invalidation and Boundaries |
| --- | --- | --- |
| Course detail | Object DTO cache `course-public:{courseId}:{locale}` | Delete/update when public content changes; separate tuition/entitlement if personalized |
| Course search | Prioritize query/index optimization; trial only popular queries/pages | Full filter/sort/page key; adding/deleting courses also invalidates prior queries |
| 10 homepage courses | Ordered collection `featured-courses:{locale}` plus object cache | Invalidate when editors update list; ensure IDs still exist |
| Personal progress | Never share cache across common URL; if cached, scope by user/tenant | Lesson-completion events must refresh progress; correctness outweighs hit rate |

**Follow-up Question:** When a course is deleted, why is deleting `course:{id}` alone insufficient? Because featured collections and pages/queries may still contain the deleted ID, or counts and ordering still reflect the old record. You must track and handle membership, pages, totals, and response representations.

## 13. Practical Design Checklist

You can use this template in design reviews:

~~~text
Read flow / endpoint:
Data sources and measured expensive step:
Planned cache unit: object / query / page / collection / hybrid
Is value a DTO, ID list, snapshot, or full response?
Key includes: tenant / permissions / ID / filter / sort / page / locale / version
Key repetition rate within TTL:
Estimated entry count, bytes/entry, and working set:
Maximum acceptable staleness:
Which mutations invalidate object / membership / sort / count / page?
Invalidation strategy and post-commit timing:
How are cache miss / cache failure / stampede handled?
Storage layer: in-process Caffeine / Redis / HTTP cache / other:
Before-after KPIs: p95/p99, origin load, hits, memory, staleness, errors:
When to disable cache or narrow scope?
~~~

**Closing Principle:** Choose the smallest unit **that reuses frequently enough** while preserving accurate data semantics and update boundaries. Object caches optimize reuse by ID; query caches optimize repeated queries; page caches optimize heavily viewed slices; collection caches optimize business groups with manageable membership. Every unit choice must be validated by measurement—not merely convenience of an annotation or caching library.
