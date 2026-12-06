# Trade-offs Between Caching Full Objects vs. Lists of IDs

## 1. Why Are There Two Very Different Ways to Store Query Results?

In the **Query Caching** chapter of the **DATA_CACHING** module, a product listing page typically does not fetch one product by ID, but executes a filtered query:

~~~http
GET /products?category=ssd&brand=Acme&sort=price_asc&page=1&size=20
~~~

Suppose the database returns 20 products sharing the `ProductSummary` structure. The system can cache the result in two ways:

**Approach A — Store full objects (materialized result/page):**

~~~text
query:products:v4:tenant:42:category:ssd:brand:acme:
sort:price_asc:page:1:size:20
    -> {
         total: 148,
         items: [
           {id: "P101", name: "...", priceMinor: 540000, revision: 11},
           {id: "P205", name: "...", priceMinor: 660000, revision: 7},
           ...
         ]
       }
~~~

**Approach B — Cache a list of IDs, then hydrate details via an entity cache:**

~~~text
query:products:v4:tenant:42:category:ssd:brand:acme:
sort:price_asc:page:1:size:20
    -> {
         total: 148,
         ids: ["P101", "P205", ...]
       }

product:v5:tenant:42:locale:vi:id:P101 -> ProductSummary(P101, revision=11)
product:v5:tenant:42:locale:vi:id:P205 -> ProductSummary(P205, revision=7)
...
~~~

This is not merely a choice of Redis data types. Approach A caches **a complete representation of the query answer**; Approach B caches **result membership and ordering**, then stitches details together at response time. The choice directly impacts:

- Cache-hit latency: one read or N additional object lookups?
- Memory usage: how many pages/filter combinations does the same product appear in?
- Invalidation: does editing a product's name/price require deleting every query page containing it?
- Consistency: do the ID list and entity details come from **the same data version**?
- Pagination: how do you handle deleted items, category moves, sort shifts, or hidden items?
- Operations: cache misses, stampedes, Redis/Caffeine evictions, schema versions, and origin QPS.

**Learning objective:** select the cache structure based on access patterns, consistency/freshness contracts, and real costs—never force one choice across every query.

### 1.1. Two terms to keep distinct

- **Query result cache:** stores a query's output (pages, ID lists, or full objects). Keys depend on filters, sorting, pagination, tenant, and dimensions determining output.
- **Entity/object cache:** stores an entity representation keyed by ID and relevant scopes such as tenant, locale, currency, visibility/price tier, and schema version.

An application can use **both**, only one, or skip query caching altogether for queries with excessive cardinality or strict consistency.

### 1.2. Do not confuse query caches with database buffer caches

PostgreSQL has shared buffers, the OS has page cache, and ORMs have persistence contexts/second-level caches depending on configuration. None of those **automatically store** application JSON responses keyed by URL/filters. This lesson examines query result caching at the application/Redis/Caffeine layer; DB plan/index/query costs still matter on cache misses.

## 2. Read Flow: Full-Result Cache vs. ID-List Cache

~~~mermaid
flowchart TD
    U["GET /products?category=ssd&page=1"] --> Q["Normalize query descriptor/key"]
    Q --> C{"Query cache strategy?"}
    C -->|Full objects| F{"Full-page cache hit?"}
    F -->|Yes| FR["Validate age/scope; return page DTO"]
    F -->|No| FD["DB/search query full page"]
    FD --> FP["Cache page snapshot + TTL"]
    FP --> FR
    C -->|ID list| I{"ID-page cache hit?"}
    I -->|No| ID["DB/search query IDs + order + count"]
    ID --> IP["Cache ordered IDs + metadata"]
    IP --> H["Resolve entity cache for multiple IDs"]
    I -->|Yes| H
    H --> M{"Missing entities/insufficient revision?"}
    M -->|Yes| B["Batch load + bounded fallback"]
    M -->|No| Z["Assemble page in ID order"]
    B --> Z
    Z --> V["Validate membership, scope, freshness"]
    V --> R["Return response or requery per policy"]
~~~

The diagram illustrates **two logical flows**; it does not promise every provider includes batch loaders, query versioning, or consistency checks by default. When an ID becomes invalid after its query was cached, the system must have an **explicit policy**: drop item, backfill, requery, or return an error—never silently return wrong counts or ordering.

### 2.1. Full objects: one cache hit can serve immediately

~~~text
Request
  -> Redis GET queryKey
  -> Deserialize full SearchPage<ProductSummary>
  -> Return HTTP response
~~~

The biggest advantage is that **reading one cache entry** supplies items, ordering, total count, and metadata. When queries are expensive, the same pages are read often, and data changes rarely, this works very well.

Downside: one product appearing in many query pages can be **duplicated many times**. When that product changes price, many full-page entries holding the old price do not update automatically via the entity cache.

### 2.2. ID list: cache membership once, reuse details

~~~text
Request
  -> Redis GET queryKey -> [P101, P205, ...]
  -> Redis MGET / pipelined entity GETs / local Caffeine gets
  -> Batch fetch missing objects from DB if needed
  -> Reorder per ID list, check scope and business rules
  -> Return HTTP response
~~~

A single `ProductSummary(P101)` can be shared across search, categories, recommendations, and top-selling lists instead of being serialized separately in every cached page. In return, each request must resolve multiple keys, spend extra round trips/CPU, and risk **stale membership paired with fresh object details**.

### 2.3. Initial decision table

| Question | Store full objects | Store ordered IDs + object cache |
| --- | --- | --- |
| Does one query-cache read suffice for the response? | Usually yes | Usually no; requires resolving objects |
| Are objects reused across many queries? | Data may repeat | Yes, if sharing representation/scope |
| Editing one field of an object | Many page snapshots go stale | Entity cache updates separately, **yet membership/sort can still be stale** |
| Query membership/order changes | Must invalidate/rebuild query | Must also invalidate/rebuild query ID list |
| Small payload/results, very few query variants | Simple, usually effective | Extra complexity may not pay off |
| Large pages, heavy query overlap | Duplication can be high | Memory savings if reuse is high |
| Needs one coherent response snapshot | Easier to store one page version | Must synchronize ID list with entity versions |
| Network reads on hit | Usually 1 key/response | 1 query key + N entity lookups or batch |
| Missing/deleted ID | Full snapshot may retain old object | Must handle missing entities and pagination |
| Cache invalidation | Query dependencies tricky, but self-contained results | Query dependencies **and** entity cache dual lifecycles |

This is an analytical guide, not a claim that "ID lists are always better." Quantify query variants, overlap, object sizes, per-tier hit ratios, and freshness requirements.

## 3. Identify What You Are Caching: Query Identity vs. Result Identity

A query must normalize into a business-meaningful **query descriptor** before building a cache key. Example:

~~~json
{
  "tenantId": "42",
  "locale": "vi",
  "currency": "VND",
  "visibilityScope": "public",
  "categoryId": "ssd",
  "brandIds": ["acme", "northstar"],
  "sortField": "priceMinor",
  "sortDirection": "ASC",
  "page": 1,
  "size": 20,
  "catalogSchema": 4
}
~~~

### 3.1. Dimensions required in the key

- **Tenant/organization:** never serve another tenant's lists or entities.
- **Role/visibility/price tier:** if filters or projections depend on permissions/segments, separate keys or **skip shared caching**.
- **Locale/currency:** if names, prices, or sorting vary by language/currency, both query keys and entity representations must match scope.
- **Filters:** category, tags, availability, brand, price range, search text, feature flags affecting results.
- **Sort:** field, direction, null handling, collation, deterministic tie-breaker.
- **Pagination:** page/offset/limit or cursor, plus query snapshot token if any.
- **Schema/algorithm version:** whenever filter/sort/projection semantics change across deploys.

A key missing `tenantId`, `currency`, or access scope risks severe **cross-tenant data leaks**; a short TTL does not make a broken cache key safe.

### 3.2. Canonicalize inputs before building keys

These two queries can be equivalent:

~~~text
?brand=acme&brand=northstar&size=20&page=1
?page=1&size=20&brand=northstar&brand=acme
~~~

If `brand` is a **set filter**, sort and deduplicate brand IDs before generating the key. If parameter order carries business **meaning**, never sort arbitrarily. Canonicalize Unicode/casing, whitespace, default page sizes, nulls/empties, decimal price bounds, and percent-encoding under a single consistent rule.

**Never concatenate unbounded raw JSON/query strings** directly into Redis keys. Hash/encode a versioned serialized canonical descriptor; hash collision risks must stay acceptable or carry fingerprint checks for sensitive data.

### 3.3. Query keys and entity keys must share the scope contract

~~~text
query:v4:tenant:42:scope:public:loc:vi:cur:VND:sha256:...
product:v5:tenant:42:scope:public:loc:vi:cur:VND:id:P101
~~~

If the list query exposes only public products while the object cache returns `internalCostMinor` or personalized discounts, assembling ID + object **escalates access privileges**. Only use projections scoped cleanly for the endpoint; consider a dedicated public DTO cache instead of caching raw JPA entities.

## 4. Payload Design: Full Pages and ID Pages Must Carry Metadata

### 4.1. Full-page snapshot

~~~json
{
  "schemaVersion": 4,
  "queryFingerprint": "sha256:...",
  "queryGeneratedAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:30Z",
  "totalCount": 148,
  "pageNumber": 1,
  "pageSize": 20,
  "items": [
    {
      "id": "P101",
      "name": "SSD 1 TB",
      "priceMinor": 540000,
      "currency": "VND",
      "entityRevision": 11
    }
  ]
}
~~~

`queryGeneratedAt` marks when the query ran/snapshotted, **not automatically the database commit timestamp**. `freshUntil` is the business/application serving deadline; if displayed prices have a tighter budget than descriptions, pick the strictest deadline or split fields into separate representations.

### 4.2. Ordered-ID page

~~~json
{
  "schemaVersion": 4,
  "queryFingerprint": "sha256:...",
  "queryGeneratedAt": "2026-12-05T02:00:00Z",
  "membershipFreshUntil": "2026-12-05T02:00:20Z",
  "sort": ["priceMinor:ASC", "productId:ASC"],
  "totalCount": 148,
  "pageNumber": 1,
  "pageSize": 20,
  "ids": ["P101", "P205", "P309"],
  "querySnapshotToken": null
}
~~~

**Important:** `membershipFreshUntil` bounds **membership/ordering**, not each individual `ProductSnapshot`'s freshness. `querySnapshotToken` is meaningful only if the DB/search layer genuinely provides matching snapshot/version semantics; **never fabricate a "global revision" from `max(entityRevision)`**, because unreturned products can still affect results.

### 4.3. An ID list alone is not a complete page

Pages often require `totalCount`, `hasNext`, facet counts, cursors, and sort metadata. Caching only `[P101,P205,...]` forces querying the database every request for totals/facets, eroding cache gains.

Conversely, keeping `totalCount=148` inside an ID-page without invalidating on additions/deletions/filter changes makes the UI show wrong totals. **Shrinking value payloads does not keep metadata accurate automatically.**

## 5. Memory Math: Duplication Across Multiple Queries

Suppose `Q` query pages are cached, each containing `N` products; each serialized `ProductSummary` takes `S` bytes on average. One ID plus metadata/delimiters averages `I` bytes. There are `U` **unique** products across all pages, and the entity cache stores one copy of each.

**Ignoring overhead to show the trend:**

\[
M_{\mathrm{full}} \approx Q N S
\]

\[
M_{\mathrm{ids+entities}} \approx Q N I + U S
\]

Both formulas exclude key metadata, JSON wrappers, allocators, Redis internal encodings, TTL metadata, Caffeine object graphs, replication, and extra DTO copies. They are **rough cost models**, not exact production RAM estimates.

### 5.1. Numerical example with high product overlap across pages

Assumptions:

- `Q = 500` cached query pages.
- `N = 20` products per page.
- `S = 1,200` bytes per serialized `ProductSummary`.
- `I = 24` bytes per ID in a metadata-carrying structure (assumed).
- `U = 1,500` unique products.

Full objects:

\[
M_{\mathrm{full}} \approx 500 \times 20 \times 1{,}200
= 12{,}000{,}000\text{ bytes} \approx 12\text{ MB}
\]

ID lists + entity snapshots:

\[
M_{\mathrm{ids+entities}}
\approx 500 \times 20 \times 24
+1{,}500 \times 1{,}200
= 2{,}040{,}000\text{ bytes} \approx 2.04\text{ MB}
\]

With high overlap, Approach B cuts payload bytes substantially. However, if `U` approaches `Q×N` because pages barely overlap, ID + entities can **cost more than full pages** due to two-layer overhead and ID metadata.

### 5.2. Overlap ratio and object size drive most of the gain

| Workload characteristic | Effect on full objects | Effect on ID + entities |
| --- | --- | --- |
| Many distinct filters with overlapping results | Many duplicated object copies | Strong entity reuse |
| Query returns 3 items, tiny DTOs | Compact single payload, low cost | Extra lookups aren't worth it |
| Very large entities, many fields | Every query copy costs RAM/network | Reusable, though object fetches stay large |
| All users view the same top-20 page | One cached page is already great | Splitting IDs adds complexity |
| Extreme query cardinality, low repeat reads | Both strategies churn | Smaller IDs, yet still need query admission bounds |
| Products change often, query order stable | Full pages hold stale fields | Entity updates easier, yet order still needs management |

### 5.3. TTL and capacity make practice differ from formulas

If full-page TTL is 10s while entity snapshot TTL is 5m, fewer than `Q` query pages may live concurrently. If entity `maximumSize` is small, retained `U` drops, causing **repeated misses for the same entities**.

For a fair comparison, keep workload, time window, and freshness identical:

~~~text
memory:
  Redis bytes + local heap + serialized buffers,
  not merely logical JSON payloads.

cache effectiveness:
  query-page hit rate
  entity-cache hit rate on ID lookups
  DB query rate + DB batch load rate

correctness:
  served sourceRevision, membership age, out-of-order updates
~~~

### 5.4. Caching all objects unboundedly carries risk too

With ID lists, the entity cache could accumulate 10 million keys from query pages. **Do not eagerly materialize every ID across all pages** when traffic never visits them. Typically load only **requested page items**, bounded, letting cache admission policies choose what stays.

Caching only accessed entity keys reduces write amplification; the trade-off is that query page hits with entity misses still call the origin. Measure per-tier L1/L2 hit distributions rather than checking `queryCache.hitRate()` alone.

## 6. Latency and Network: One Large GET vs. Many Small GETs

**Full-page cache:**

~~~text
GET queryKey
  -> one serialized page ~24 KiB
  -> deserialize one page
  -> serve
~~~

**ID page + entity cache:**

~~~text
GET queryKey
  -> 20 IDs ~0.5 KiB
GET P101, P205, ... P999
  -> 20 snapshots ~24 KiB (if all present)
  -> reorder, merge, validate
~~~

ID lists **save retained memory** without necessarily reducing bytes transferred to the app per request if all 20 objects still ship. When Caffeine L1 already holds most objects, resolution is nearly free. When all entity reads cross the network to Redis, costs can exceed one full-page GET.

### 6.1. N+1 cache lookups vs. N+1 database queries

20 sequential Redis `GET`s cost ~20 round trips; yet they **do not cause 20 DB SELECTs** when entity keys hit Redis. Conversely, 20 entity misses falling back to per-ID `findById` calls turn into **20 database queries**, even though the ID list hit.

A solid pipeline:

1. `GET queryKey` to fetch the ID page.
2. Multi-get or pipelined entity cache GETs, **matched to topology and client support**.
3. Collect missed IDs.
4. `SELECT ... WHERE id IN (...) AND tenant_id = ...` **once / in batches** to load missing objects.
5. Check permissions, revisions, freshness, and reassemble in exact ID order.
6. Write entity cache per TTL/revision policy.

### 6.2. `MGET`, pipelining, and Redis Cluster

~~~redis
MGET product:tenant42:P101 product:tenant42:P205 product:tenant42:P309
~~~

`MGET` reduces round trips where supported by Redis server/topology. In **Redis Cluster**, multi-key commands must obey hash-slot rules; a raw cross-slot `MGET` fails with `CROSSSLOT`. Cluster-aware clients may offer APIs splitting/batching/scattering across nodes; confirm client version/contract rather than assuming cross-slot `MGET` "just works."

Pipelining multiple `GET`s cuts round-trip latency, though:

- Keys across shards still need routing/batching.
- Total network bytes still resemble a full-page read.
- A 5,000-key request pressures buffers, sockets/connections, and event loops.
- Results must be reordered; network response order must not replace business sort order.

**Never hash-tag an entire tenant's products into one Redis Cluster slot** just for easy `MGET`: a single hot slot bottlenecks that primary shard.

### 6.3. Deserialization and allocation cost

Full pages parse one 20-object JSON page; ID lists parse 1 ID list plus multiple entity JSON values. The latter can benefit from **Caffeine immutable object reuse** when the JVM already holds entity DTOs. Still, constructing fresh page DTOs and reserializing HTTP JSON per request can keep CPU/GC high.

Benchmarks must measure **end-to-end API latency**, not just Redis command latency. Inspect p95/p99 under:

- ~100% entity cache hit.
- 50% entity cache hit.
- Cold/evicted Redis L2.
- Query page expiring simultaneously across many pods.
- Redis/DB tail-latency spikes.

### 6.4. Partial results and timeouts

If a 20-ID list hits 18 cached objects while the origin times out fetching the remaining 2, define an explicit policy: return an error, allow stale items if permitted, or return partial results if the API contract supports them. **Never silently return 18 items while keeping `totalCount`/`pageSize` unchanged as if it were a valid full page** when callers expect 20 consistent items.

### 6.5. Simple latency illustration

Illustrative assumptions, **not a Redis benchmark**:

| Component | Full page | ID + entities |
| --- | ---: | ---: |
| Query-cache lookup | 1 Redis GET | 1 Redis GET |
| Entity-cache lookups | 0 | 20 logical lookups |
| Redis round trips without batching | ~1 | ~21 |
| Redis round trips with pipelining & matching topology | ~1 | Potentially ~2 or a few batches |
| DB queries on all-cache hit | 0 | 0 |
| DB queries on 5 entity misses | Only page miss hits DB | One batch load if well-designed |
| Cross-query reuse | Reuses whole page | Reuses individual `ProductSnapshot`s |

Rows showing "~2" describe achievable network conditions, **not a guarantee** that Redis Cluster/Lettuce always uses two round trips.

## 7. Choosing Redis Data Types and Storage Structures

### 7.1. Storing full pages as Redis Strings

~~~redis
SET query:v4:t42:q:A1 "{\"totalCount\":148,\"items\":[...]}" EX 30
GET query:v4:t42:q:A1
TTL query:v4:t42:q:A1
~~~

This is an **opaque JSON String snapshot**; Redis does not interpret individual object fields inside. `SET ... EX` sets value and TTL atomically in one command, avoiding keys stuck without TTL if the client crashes between `SET` and `EXPIRE`.

### 7.2. Storing ordered IDs as Strings

~~~redis
SET query:v4:t42:q:A1 "{\"totalCount\":148,\"ids\":[\"P101\",\"P205\"]}" EX 20
GET query:v4:t42:q:A1
~~~

Pros: one operation yields **exact ordering**, cursor/total, and metadata, with simple versioning/serialization. Cons: adding/removing an ID requires re-serializing and replacing the snapshot; yet since DB queries govern membership, "patching" one entry manually rarely preserves correctness anyway.

### 7.3. Sets are not ordered pages

~~~redis
SADD category:v2:t42:ssd P101 P205 P309
SISMEMBER category:v2:t42:ssd P205
~~~

Redis `Set` models **unordered** membership. It **cannot preserve `ORDER BY price ASC, id ASC`** or replace an ordered ID page for deterministic pagination. Sets work as **auxiliary membership indexes**, not general query results.

### 7.4. Sorted Sets when ranking is genuinely score-based

~~~redis
ZADD ranking:v3:t42:daily 98 P101 84 P205 73 P309
ZRANGE ranking:v3:t42:daily 0 19 REV WITHSCORES
EXPIRE ranking:v3:t42:daily 300
~~~

`Sorted Set` fits score-updatable rankings like popularity. However:

- Scores are numeric (typically double semantics); **not every multi-column SQL `ORDER BY`** maps cleanly.
- Rank tie-breaking must match business sorting rules.
- `ZADD` score updates are not transactional with DB commits or entity caches.
- `ZSET`s do not atomically bundle `totalCount`/cursors/snapshot revisions stored in separate keys.
- A ZSet holding millions of items becomes a big key/hot slot; monitor memory/latency and partition carefully.

Never reach for a ZSet merely because you have "a list of IDs"; when order comes from a complex filtered query snapshot, a serialized ordered list is usually easier to reason about.

### 7.5. Lists preserve insertion order without solving query semantics

Redis `List` supports append/push order and range slicing, suiting simple feeds, while dynamic re-sorting and total/membership management get messy. Never assume a List mirrors SQL `ORDER BY` automatically across DB writes.

### 7.6. Key-level TTL and invalidation

`EXPIRE queryKey 20` applies to **the entire ID-list or full-page key**, not per ID inside a String/List/ZSet. Entity keys have independent TTLs and can evict independently.

Consequently:

~~~text
ID page is still fresh, entity P205 expired/evicted.
Entity cache holds fresh P309, ID page invalidated.
Redis eviction drops queryKey while keeping all product keys.
~~~

All are valid states in multi-region caches; the read path must handle every case gracefully.

## 8. Caffeine L1, Redis L2, and Dual Cache Lifecycles

A common topology:

~~~mermaid
flowchart TD
    API["API Request"] --> LQ{"Caffeine L1 query result?"}
    LQ -->|Hit| R["Full objects or IDs + metadata"]
    LQ -->|Miss| RQ{"Redis L2 query key?"}
    RQ -->|Hit| R
    RQ -->|Miss| DBQ["Query source for page"]
    DBQ --> QPUT["Cache query result with TTL"]
    QPUT --> R
    R -->|Full objects| RETURN["Validate + respond"]
    R -->|IDs| LE["Resolve Caffeine L1 entity entries"]
    LE --> RE["Batch Redis L2 entity reads"]
    RE --> MISS["Bounded batch DB load for misses"]
    MISS --> JOIN["Assemble order + validate membership"]
    JOIN --> RETURN
~~~

This is a **conceptual flow**; not every request hits all three entity lookup layers. When every ID hits Caffeine, neither Redis nor the DB is touched.

### 8.1. Two cache regions, two key shapes

~~~text
queryPages:
  maximumSize=2,000 entries
  expireAfterWrite=20s

productSummaries:
  maximumSize=50,000 entries
  expireAfterWrite=60s
~~~

TTLs are illustrative. Query pages face **high cardinality** from filter/page permutations, so `maximumSize` on the query region is usually kept tighter/workload-sized. Entity regions focus on hot entity reuse; protect heap if product ID counts are huge.

### 8.2. Do not let multiple tiers "stretch" data age

~~~text
T0 DB query produces page IDs at 10:00:00, freshUntil=10:00:20.
T+19s Redis L2 serves ID page to Caffeine L1.
L1 starts a fresh expireAfterWrite=20s.
T+38s L1 can still serve stale ID page unless freshUntil is checked.
~~~

That is **cross-tier TTL reset**, breaching the 20-second membership budget. Carry an absolute `membershipFreshUntil` checked at serve time, or use variable expiry based on remaining time. Likewise, entity `freshUntil` must never reset when loaded from Redis.

### 8.3. Queries and entities have separate freshness contracts

A T0 query ID page may assert "which products are in category ssd" for 20 seconds; an entity snapshot may assert "P101's name and display price" for 5 seconds. Combined responses remain valid only while **all governing constraints** hold.

If filtering/sorting relies on `priceMinor` while entity prices update independently, query ordering goes stale as soon as prices move—having fresh prices in the entity cache is not enough.

### 8.4. Distributed Caffeine invalidation is not automatic

Pod A evicting `queryPages[queryKey]` in Caffeine **does not evict** Pod B. Redis `DEL` on a query key also leaves Pod A/B's L1 untouched on local hits. Use domain event fan-out, properly implemented Redis client-side tracking, short TTLs within stale budgets, or revision checks.

Pub/Sub drops events when pods are offline; Redis Streams within **a single shared consumer group** load-balance messages across consumers rather than broadcasting every invalidation to all pods. Design event delivery and reconciliation around business SLAs.

## 9. Object Changes and Membership Changes Are Distinct Invalidations

### 9.1. A price change impacts at least three things

Query:

~~~sql
SELECT product_id, name, price_minor
FROM product
WHERE tenant_id = :tenant
  AND category_id = :category
  AND active = true
ORDER BY price_minor ASC, product_id ASC
LIMIT 20 OFFSET 0;
~~~

Suppose `P101`'s `priceMinor` changes from 540,000 to 900,000. Consequences:

1. **Detail:** price inside `ProductSummary(P101)` must update.
2. **Order:** `P101`'s position on the page may change.
3. **Membership/page boundary:** another product may enter page 1 while `P101` shifts to page 2.
4. **Pagination:** `hasNext`/cursor may change.
5. **Filters:** if the query has a price range, `P101` may drop out of the result set.

With a **full-page cache**, the page holds both price and ordering: invalidate the page or rebuild from origin snapshot. With an **ID-only cache**, updating `P101.price` fixes displayed prices, yet **ID ordering and page boundaries stay stale**. Assuming "ID caching avoids query invalidation" is a fundamental error.

### 9.2. Classifying writes by impact

| DB/source change | Full-page cache | ID-list + entity cache |
| --- | --- | --- |
| Edit description unused in filter/sort | Pages containing description go stale | May invalidate entity detail only if query projection/order is unaffected |
| Edit price used for sorting | Page values and ordering go stale | Entity price stale **and** ID ordering/pages go stale |
| Change category | Items enter/leave pages | ID membership stale even if entity category updated |
| Change `active`/visibility | Risk serving hidden items | ID list may retain item; must enforce visibility and invalidate query |
| Delete product | Full page keeps deleted object | ID lingers while entity hits miss/tombstone |
| Insert matching new product | Cached page misses new item | ID list misses new item |
| Edit field unused in projection/filter/sort | Page likely unaffected | Both likely unaffected |
| Change locale/currency policy | Variants/pages need invalidation/versioning | Entity representations and query order/filters may need invalidation |

### 9.3. Limits of dependency tracking by returned IDs

Suppose cached page 1 of SSDs contains `P101..P120`. Product `P999`—currently **absent from that cached page**—drops its price into the top 20. If tracking knows only "this page depends on its stored IDs," it **fails to invalidate that page**, even though the true result changed.

Thus, `productId → cached query keys containing productId` is **necessary yet insufficient** for range/filter/sort queries. Account for:

- Products **never previously in the cached page** that qualify after an update.
- Range boundaries and cursor/page offsets.
- Changes in authorization/visibility scopes.
- Search index lag and query engine snapshots.

### 9.4. Query invalidation options

1. **Short TTL:** tolerates stale membership/ordering within a budget; easy to implement, does not stop staleness right after DB commits.
2. **Broad region/tag invalidation:** updating a category clears queries in that category; simpler than per-ID tracking, triggers more misses.
3. **Query fingerprint/tag index:** tag cached pages by tenant/category/brand; must still cover newly inserted items and price edits.
4. **Versioned namespace/revision token:** query keys carry a trusted `catalogGeneration`/index version. When relevant origin data updates, generation bumps and readers abandon old keys; needs reliable version state.
5. **Incremental index maintenance:** update a Redis Set/ZSet/view via events; fits only when query semantics can be maintained incrementally with full accuracy.
6. **Skip query caching:** when invalidation is too hard or consistency too strict relative to gains.

**Never claim `@CacheEvict(key=productId)` updates all cached search pages.** Entity keys and query keys live in two separate domains.

### 9.5. Outbox events enable domain-driven invalidation

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant E as Outbox relay
    participant C as Cache invalidator
    W->>D: UPDATE P101 + INSERT outbox ProductChanged
    D-->>W: COMMIT
    E->>D: Read committed outbox event
    E->>C: ProductChanged(tenant=42,id=P101,rev=12)
    C->>C: Evict entity cache P101
    C->>C: Evict affected query pages/tags
    Note over C: Fanout L1 pods / bump query generation
~~~

Outbox rows must be written **inside the same DB transaction before COMMIT**. Relays can emit duplicates or out-of-order messages; consumers need idempotency, revision checks, retries, and reconciliation. Event invalidation is not atomic with Redis writes or in-flight HTTP responses.

### 9.6. Is changing an "unused query field" really harmless?

If an ID list comes from `SELECT id WHERE category=ssd ORDER BY price`, editing `description` spares query membership **under that explicit origin query**, while changing entity detail projections. Yet if a search engine full-text-indexes `description`, editing it **can change results** even if simplified SQL examples omit it. Dependencies must reflect **actual query semantics**, not just visible columns.

## 10. Consistency When Combining Stale ID Lists with Fresh Entity Snapshots

### 10.1. Mixed-version responses

~~~text
T0 Query database -> ordered IDs [P101, P205], sorted by price.
T1 Cache query IDs, source revision context V10.
T2 DB updates P101 price + category; fresh entity cache P101 v11.
T3 Request hits T0 ID list + entity P101 v11 + P205 v7.
T4 UI shows [P101, P205] with potentially broken order or filter match.
~~~

**Entity-by-entity accuracy** does not equal **query result accuracy**. Approach B can blend snapshots from different points in time, including products whose visibility changed between query and hydration.

### 10.2. Is full-page caching automatically more consistent?

Storing full-page snapshots makes "fields within one serialized page were materialized together" easier, yet **does not automatically guarantee a single database transaction snapshot**. If the repository queries IDs first and details in a separate transaction, even a full page starts out mixed-version.

Coherent snapshots require origin-level design: **one SQL query under appropriate isolation**, `REPEATABLE READ` transactions for multi-SELECT reads, or search index snapshot/cursor contracts. Then cache the **verified result** alongside its snapshot metadata.

### 10.3. Choose the consistency contract first

| Contract | Full page | ID + entities |
| --- | --- | --- |
| Display staleness ≤ 30s, minor sort drift okay | TTL/validation usually enough | Query membership + entity deadlines; verify scope |
| One response must reflect one DB snapshot | Materialize at origin snapshot, cache full page | Resolve IDs at same snapshot or via version-aware protocol; harder |
| Read-your-writes for updating user | Bypass/revalidate page or version token | Bypass/revalidate both query and affected entities |
| Never return hidden/revoked products | Check authorization/visibility on serve | Never trust stale ID lists or entity caches for access control |
| Exact checkout pricing at transaction | Never use cached pages as authority | Never use ID+entity caches as authority |

For sensitive data, **never rely on "post-assembly filtering" over a DTO that already holds secrets**. Enforce permissions before emitting data; scope keys and projections so boundaries never leak.

### 10.4. Does re-checking membership solve everything?

One approach checks each resolved object's `active`/`categoryId`/`price` and drops items failing the filter. While that blocks some invalid items, it:

- Leaves the page shorter than `size=20` when items drop out.
- Fails to discover **newly qualifying products** absent from the cached ID list.
- Leaves `totalCount`, `hasNext`, and cursors inaccurate.
- Fails if the entity snapshot itself is stale.

Re-checking fields is **defensive hardening**, not a replacement for query invalidation/requerying when exact pages are required.

### 10.5. Snapshot tokens and revision watermarks: never invent global order

`entityRevision(P101)=11` and `entityRevision(P205)=7` **do not constitute** a global query snapshot. When an origin supports snapshot isolation/tokens, confirm whether the token covers **every predicate, sort, count, and object read** or merely acts as a transient pagination cursor.

A `queryGeneration` can be maintained in a reliable source or invalidation protocol; readers must reject ID lists from older generations. Yet if the generation lives solely in a Redis key that gets `DEL`ed, evicted, or lags across replicas, protection breaks. Where consistency matters, anchor version checks in trustworthy sources.

### 10.6. Acceptable anomalies must be specified explicitly

Saying "eventual consistency" does not tell you whether the UI tolerates:

- Missing items while count stays higher?
- 20 IDs listed yet only 17 rendered?
- Wrong ordering when the user sorted by price?
- Current price shown in an old price position?
- Duplicate or skipped products across cursor pages?

Document **user-visible invariants** and freshness windows. Product discovery pages may tolerate tens of seconds of sort drift; transaction-eligible or permission-scoped lists may tolerate zero wrong membership.

## 11. Pagination, Sorting, and Vanished IDs

### 11.1. Offset pagination: individually cached pages can skew against each other

~~~sql
SELECT id
FROM product
WHERE category_id = :category
ORDER BY price_minor ASC, id ASC
LIMIT :limit OFFSET :offset;
~~~

When a new product enters at the head of the sort order between page 1 and page 2 requests, users can observe **a duplicate ID** or **a skipped ID**, even if each cached page was accurate when created. Caching pages at different timestamps makes this skew more visible.

### 11.2. Keyset/cursor pagination reduces some errors without guaranteeing snapshots

~~~sql
SELECT id, price_minor
FROM product
WHERE tenant_id = :tenant
  AND category_id = :category
  AND (
    price_minor > :lastPrice
    OR (price_minor = :lastPrice AND id > :lastId)
  )
ORDER BY price_minor ASC, id ASC
LIMIT :limit;
~~~

Cursors must carry the full sort tuple (including tie-breaker), filters/scope, and—when needed—a **snapshot/version token**. Keyset paging avoids high-OFFSET scans and reduces insert-driven duplicates before the cursor, yet **price updates, deletes, or membership changes** can still skip or duplicate items without snapshot semantics.

### 11.3. Cached ID page references a deleted ID

~~~text
Cached query IDs: [P101, P205, P309, ...]
Database: DELETE P205 committed.
Entity cache: P205 expired / invalidated.
Resolve: P205 missing.
~~~

Define the choice explicitly:

1. **Requery whole page:** fits when responses require exact membership/ordering; higher DB cost.
2. **Drop P205:** faster, yet page holds 19 items and `totalCount`/cursor may disagree.
3. **Over-fetch candidates:** cache 25–30 IDs to backfill 20 display slots; still needs validation and is not exact across all write races.
4. **Serve stale page with tombstone:** only if business/UX permits and nothing hidden/revoked is exposed.

**Never serve stale cached P205 to display a deleted or security-hidden product just to pad the page to 20 items.**

### 11.4. Order preservation during batch loading

SQL `WHERE id IN (...)` **does not guarantee returning rows in the input IDs' order** without explicit ordering. For example:

~~~text
Ordered IDs:   [P101, P205, P309]
Batch DB rows: [P309, P101, P205]
API order:     [P101, P205, P309]
~~~

Index loaded objects into `Map<Id, ProductSummary>` and iterate the **ordered IDs** to assemble the response. Preserve duplicates if query semantics allow (product lists normally require unique IDs); never swap an ordered list for a `HashSet` and lose order accidentally.

### 11.5. Count and facet data need consistency too

Search pages may carry `totalCount`, category facets, min/max prices, cursors, and `hasNext`. An ID-list-only cache saves product snapshots only; querying the DB per request for `totalCount`/facets still incurs origin cost. When storing metadata alongside the ID list, apply **freshness and invalidation policies** matching the predicates.

## 12. Full Objects Are Not "Pack and Forget": Payloads, PII, and Schemas

### 12.1. Pick the right page projection

Never cache an entire JPA `ProductEntity` with dozens of relationships when the UI needs only `id, name, price, thumbnail`. Full-page caches can store **small, immutable, properly scoped DTOs**:

~~~java
record ProductCard(
    String id,
    String name,
    long displayPriceMinor,
    String currency,
    String thumbnailUrl,
    long sourceRevision
) {}
~~~

Caching a full-page **DTO projection** differs from caching an entire domain aggregate. A 20-`ProductCard` page can be quite compact and served in a single Redis GET, eroding ID-list memory advantages.

### 12.2. Serialization schemas and backward compatibility

When deploying `ProductCardV4` → `ProductCardV5`, old Redis entries remain live. Ensure:

- Namespace/schema versions in query keys or payloads.
- Backward-compatible decoders or clean cache invalidation/rollout plans.
- Zero mutable JPA entities with lazy proxies, open sessions, or PII.
- Stable enums, money types, decimal precision, and timezones across versions.
- Validation during deserialization with fallback distinct from **NotFound**.

### 12.3. Sensitive fields must never enter shared projections

Full-page caches can accidentally serialize `internalCost`, private discounts, or staff-only flags. ID + entity isn't safe either if the entity cache exposes full objects to public APIs. Define separate DTOs/visibility scopes and enforce authorization **at serve time**; tenant-aware keys are only one layer of defense.

### 12.4. Compression trade-offs

Compressing a large full page saves Redis/network bytes at the cost of compression/decompression CPU, and **N small compressed objects** often compress worse than one combined page. Benchmark your workload, mitigate decompression-bomb/untrusted-payload risks, and judge by total memory and latency rather than raw JSON size alone.

## 13. Spring Cache: Both Full Pages and ID Pages Can Use `@Cacheable`

Spring Cache does not distinguish "query result" from "entity cache": it works solely with `CacheManager`, cache names, and keys. Annotations can serve both representations, provided **you never mix both under one cache name/key**, because serializers and invalidation semantics differ.

### 13.1. Domain DTOs and repository contracts

~~~java
import java.time.Instant;
import java.util.List;

record QuerySpec(
    String tenantId,
    String categoryId,
    String locale,
    String currency,
    String sort,
    int page,
    int size
) {}

record ProductCard(
    String id,
    String tenantId,
    String categoryId,
    String name,
    long priceMinor,
    String currency,
    long sourceRevision,
    Instant freshUntil
) {}

record IdPage(
    List<String> ids,
    long totalCount,
    Instant membershipFreshUntil,
    String sourceSnapshotToken
) {}

record FullPage(
    List<ProductCard> items,
    long totalCount,
    Instant freshUntil
) {}

interface CatalogReadRepository {
    // Repository checks tenant/visibility, ORDER BY with tie-breaker.
    // Implement with matching DB snapshot when coherent snapshots are required.
    FullPage findFullPage(QuerySpec query);
    IdPage findOrderedIds(QuerySpec query);
    List<ProductCard> findCardsByIds(QuerySpec query, List<String> ids);
}
~~~

**These records/interfaces are business examples**, not built-in Spring classes. `findCardsByIds` is expected to return objects matching tenant/visibility scope, while **DB return order must not be assumed**; the caller reorders by the ID list.

### 13.2. Full-page service

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class FullPageQueryService {
    private final CatalogReadRepository repository;

    FullPageQueryService(CatalogReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "queryFullPages",
        key = "@queryCacheKeys.page(#query)"
    )
    public FullPage search(QuerySpec query) {
        return repository.findFullPage(query);
    }
}
~~~

`queryCacheKeys` is an **application-provided Spring bean** generating canonical keys covering tenant, category, locale, currency, sorting, pagination, visibility scope, and schema version. To run this code, implement that bean and configure the `queryFullPages` region.

On a cache hit, `repository.findFullPage` skips execution on standard proxy calls. Note that **Spring `@Cacheable` does not inspect `FullPage.freshUntil`**, unless backed by a custom validator or variable-expiry provider. When origin age has a hard bound, wrap lookups to check deadlines at serve time or configure provider variable expiry.

### 13.3. Ordered ID-page cache service

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class IdPageQueryService {
    private final CatalogReadRepository repository;

    IdPageQueryService(CatalogReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "queryIdPages",
        key = "@queryCacheKeys.page(#query)"
    )
    public IdPage searchIds(QuerySpec query) {
        return repository.findOrderedIds(query);
    }
}
~~~

Both methods may share **the same string key value** since they target different cache regions, though explicit physical Redis key prefixes aid debugging and prevent serializer collisions under custom managers.

### 13.4. Call through the Spring proxy, never self-invocation

Calling `this.searchIds(query)` within the same class bypasses the proxy interceptor in standard Spring proxy mode and hits SQL every time. Separate `IdPageQueryService` from response assembly or inject the proxy properly. Unit tests calling the method directly without a Spring proxy do not verify caching.

### 13.5. Per-region TTLs do not live inside annotations

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.List;
import org.springframework.cache.Cache;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryCachesConfiguration {
    @Bean
    SimpleCacheManager cacheManager() {
        Cache fullPages = new CaffeineCache(
            "queryFullPages",
            Caffeine.newBuilder()
                .maximumSize(1_000)
                .expireAfterWrite(Duration.ofSeconds(20))
                .recordStats()
                .build()
        );
        Cache idPages = new CaffeineCache(
            "queryIdPages",
            Caffeine.newBuilder()
                .maximumSize(4_000)
                .expireAfterWrite(Duration.ofSeconds(15))
                .recordStats()
                .build()
        );
        Cache entities = new CaffeineCache(
            "productCards",
            Caffeine.newBuilder()
                .maximumSize(30_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build()
        );

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(fullPages, idPages, entities));
        return manager;
    }
}
~~~

Enable `@EnableCaching` on an appropriate configuration. This is a **local Caffeine demo**, not Redis L2 or automatic multi-level caching. `maximumSize` caps **each cache instance**; 15s for ID pages and 30s for entities **do not replace** absolute origin deadlines. Under `RedisCacheManager`, configure per-region TTLs via `RedisCacheConfiguration`.

### 13.6. Why keep both `queryFullPages` and `queryIdPages` in the same lab?

In production, a read path can select **one** strategy per use case or run observed A/B tests. If the same API dynamically switches between full pages and ID+entity assembly depending on hits, design clear fallbacks and **never emit conflicting representations** under the same freshness/consistency contract.

Usually, benchmark endpoints/traffic cohorts independently before adopting hybrid paths.

## 14. Batch Entity Resolver: Avoid N+1 and Preserve Order

Putting `@Cacheable` on `findById(id)` and calling it 20 times creates **20 logical lookups**—and up to 20 DB queries on cold caches. Build a batch resolver that checks multiple IDs and fetches misses in one batch.

### 14.1. An adapter using Spring's `Cache` API

~~~java
import java.time.Clock;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

final class ProductCardBatchResolver {
    private final Cache cards;
    private final CatalogReadRepository repository;
    private final QueryCacheKeys keys;
    private final Clock clock;

    ProductCardBatchResolver(
        CacheManager manager,
        CatalogReadRepository repository,
        QueryCacheKeys keys,
        Clock clock
    ) {
        this.cards = Objects.requireNonNull(manager.getCache("productCards"));
        this.repository = repository;
        this.keys = keys;
        this.clock = clock;
    }

    List<ProductCard> resolve(QuerySpec query, IdPage page) {
        if (!clock.instant().isBefore(page.membershipFreshUntil())) {
            throw new StaleQueryPageException();
        }

        Map<String, ProductCard> byId = new HashMap<>();
        List<String> missing = new ArrayList<>();
        for (String id : new LinkedHashSet<>(page.ids())) {
            String key = keys.card(query, id);
            ProductCard cached = cards.get(key, ProductCard.class);
            if (cached != null &&
                    clock.instant().isBefore(cached.freshUntil())) {
                byId.put(id, cached);
            } else {
                missing.add(id);
            }
        }

        if (!missing.isEmpty()) {
            // Repository must cap ID count and verify matching tenant/scope.
            List<ProductCard> loaded =
                repository.findCardsByIds(query, missing);
            for (ProductCard card : loaded) {
                if (!query.tenantId().equals(card.tenantId())) {
                    throw new SecurityException("Cross-tenant card");
                }
                if (!clock.instant().isBefore(card.freshUntil())) {
                    continue; // Do not publish already-expired snapshot.
                }
                byId.put(card.id(), card);
                cards.put(keys.card(query, card.id()), card);
            }
        }

        List<ProductCard> ordered = new ArrayList<>();
        for (String id : page.ids()) {
            ProductCard card = byId.get(id);
            if (card == null) {
                throw new StaleQueryPageException();
            }
            ordered.add(card);
        }
        return List.copyOf(ordered);
    }
}
~~~

`QueryCacheKeys` and `StaleQueryPageException` are **application-defined types**, not Spring APIs. The example calls Spring's `Cache.get(key, ProductCard.class)` and loads missing IDs **in batch** rather than one query per ID.

### 14.2. Critical assumptions and limitations

This is an **educational batch-loading skeleton**, not production-grade consistency/authorization code:

1. This `CacheManager` represents a single tier. Combining Caffeine L1 + Redis L2 requires an explicit coordinator or composite `Cache` with well-defined semantics.
2. `QueryCacheKeys.card` must carry exact scope; the snippet checks only tenant, **not locale, price tier, active/visibility, or query predicate/sort**.
3. `IdPage.membershipFreshUntil` can expire **mid-batch-fetch**; re-check deadlines before returning if required by contract.
4. `repository.findCardsByIds` might return duplicates or wrong IDs; production code must verify returned IDs match requested IDs, scope, schema, and tombstones.
5. `cards.put` is not atomic with DB commits/invalidations; stale loaders can overwrite post-invalidation. Use revision guards/fencing or bounded staleness contracts.
6. Network errors on `Cache.get` throw exceptions; **never treat timeouts as misses** without a fallback budget.
7. Reading 20 Redis keys sequentially can be slow; use multi-get/pipelining when latency requires.
8. This method does not verify SQL sort order remains valid after price/category changes; requery or version-validate at serve time.

### 14.3. Preventing duplicate loading

When concurrent requests hit the ID list and miss `P101`, parallel `findCardsByIds` calls can fire. Use:

- Local per-key single-flight Caffeine/loading coordination when JVM-scoped suffices.
- Bounded batch queues/coalescers per tenant/scope with deadlines and backpressure.
- Cluster-wide coordination if origin budgets demand it, accounting for lease timeouts, fencing, and races.
- Rate-limited prewarming for hot product keys.

**`@Cacheable(sync=true)` is not a cluster-wide distributed lock** across pods; exact behavior depends on the provider. A Redis outage causing every pod to fall back unconditionally can overwhelm the origin.

### 14.4. Never reuse wrong-scope prices or permissions

If `ProductCard` carries display prices per currency/price tier, entity keys **must include** those dimensions. If responses personalize per user, shared entity caching likely does not fit; use public projections or strictly isolated scopes preserving authorization.

## 15. Hybrid Caching: Selectively Combining ID Lists, Projections, and Top-N

Not every endpoint needs to be 100% full objects or 100% IDs. A **hybrid** architecture chooses per traffic pattern and business contract.

### 15.1. Full objects for hot pages, IDs for long-tail queries

~~~text
Homepage /top-products?locale=vi
    -> full ProductCard page, short TTL, very high read traffic.

/products?brand=...&filter=...&page=8
    -> ordered IDs + shared entity cards, shorter TTL.

/products/P123
    -> single entity/ProductDetail cache by ID + scope.
~~~

A homepage 20-item slice read millions of times is often served best as **one compact serialized page**. High-overlap long-tail queries suit ID pages where entity caching reuses product cards.

### 15.2. Full-page "preview" + ID list

A query payload can include IDs alongside **minimal preview fields**:

~~~json
{
  "ids": ["P101", "P205", "P309"],
  "preview": {
    "P101": {"name": "SSD 1TB", "thumbnail": "/img/P101.jpg"},
    "P205": {"name": "SSD 2TB", "thumbnail": "/img/P205.jpg"}
  },
  "membershipFreshUntil": "2026-12-05T02:00:20Z"
}
~~~

This saves lookups for hot fields yet creates **two sources for the same fields** if the entity cache also holds names/thumbnails. Maintain separate revisions/deadlines for previews and clear precedence rules when they disagree—otherwise hybrid caching merely shifts staleness bugs into a new format.

### 15.3. Materialized views for narrow, stable queries

A "today's top sellers" board can be computed by a batch job and stored as a **full top-20 DTO snapshot**. When the job publishes a new revision, rotate versioned keys:

~~~text
top:v3:tenant:42:day:2026-12-05:generation:83
top:v3:tenant:42:day:2026-12-05:currentGeneration -> 83
~~~

Readers read the trusted generation and handle races between reading the pointer and the data key; non-atomic separate Redis keys can observe missing or mismatched generations. Mind Redis Cluster cross-slot rules too. Never cache pointer keys indefinitely in L1 and expect to see new generations.

### 15.4. Cache hot queries only

Free-text searches have millions of permutations:

~~~text
q="ssd"
q="ssd nvme"
q="ssd nvme 1tb"
q="ssd nvme 1tb sale"
...
~~~

If each query runs once, caching query pages causes **write amplification**: extra serialization, memory, and network writes for zero hits. Consider admission thresholds ("store only after ≥K reads"), frequency sketches, or capped Caffeine/Redis regions.

Entity caching can still pay off for products appearing across many uncached queries.

### 15.5. Choose policy per endpoint, not for uniform code aesthetics

| Endpoint | Reasonable starting strategy | When to switch |
| --- | --- | --- |
| Public top-20, few variants | Full DTO page | Duplication/invalidations grow or live entity fields needed |
| Category browse with many filters | IDs + entity cache | Low entity hits, lookup overhead hurts p99 |
| Public long-tail search | No query cache or hot-only cache | Query repetition rises and origin SQL is costly |
| Personalized recommendations | Isolated scope, short TTL, or bypass | Verified auth/data isolation and real reuse |
| Checkout-eligible items | Origin validation, never treat query cache as truth | Cache acts only as UI-latency hint |

These are **benchmarking starting points**, not universal defaults for every business.

## 16. Concurrency: Stale Loaders Can Still Overwrite Post-Invalidation

### 16.1. Race: stale query page published late

~~~mermaid
sequenceDiagram
    participant A as Query loader A
    participant D as Database
    participant W as Writer B
    participant Q as Query cache
    A->>D: SELECT ID page
    D-->>A: [P101, P205], snapshot at v10
    Note over A: Pause before cache.put
    W->>D: COMMIT category/price change v11
    W->>Q: Invalidate query page/category
    A->>Q: PUT ID page v10 after invalidate
    Note over Q: Stale membership resurrects
~~~

Both `Cache.evict(queryKey)` and `Cache.put(queryKey,pageV10)` succeed. Because `put` happens **after** invalidation, the stale page survives until TTL. Full-page caches face the **exact same race**, differing only in payload.

### 16.2. Version-aware keys and atomic conditional publish

Techniques:

- **Generation-stamped query keys:** cached pages for generation 10 use different keys from generation 11; readers query only the current generation.
- **Atomic version guard:** at publish time, compare a `queryGeneration`/revision floor against the incoming value and reject older versions atomically on the protected resource.
- **Per-key local epoch:** Caffeine loaders capture the epoch before loading; if invalidation bumps the epoch before `put`, reject. Epoch check and local `put` must be atomic with the handler.
- **Short bounded TTLs:** accept staleness within an explicit window when strong consistency is infeasible or unnecessary.

A guard stored solely inside an **entry that gets DELed/expired** disappears; Redis failovers can lose ACKed writes/metadata. Never claim a Lua script checking a `revision` field inside a potentially missing key guarantees absolute global monotonicity.

### 16.3. Race between a new ID page and a stale entity cache

~~~text
T0 DB commits P101 v12, query cache refreshes new ID page.
T1 Query cache holds fresh membership.
T2 Entity cache still holds ProductCard(P101) v11.
T3 Reader joins new ID with entity v11.
~~~

A fresh ID page does not guarantee every entity entry is fresh. If query snapshot metadata carries minimum required entity revisions per ID, readers can reject older entity entries—though that inflates metadata and demands a coherent origin. For most public browse pages, **deadlines + event invalidation** suffice if bounded staleness is accepted.

### 16.4. Ordering invalidations and DB commits

Evicting caches before database commit lets a reader miss, read **old committed data**, and refill the cache right before the new commit lands. A safer pattern:

~~~text
BEGIN DB TRANSACTION
    UPDATE product ...
    INSERT outbox ProductChanged(...)
COMMIT

relay post-commit event -> invalidate query/entity regions
~~~

Even this pattern carries **propagation lag** and in-flight loader races; add event versioning and publication guards where needed. `@CacheEvict(beforeInvocation=false)` after method return does not guarantee running after DB commit if transaction/proxy ordering differs.

### 16.5. Out-of-order and duplicate events

~~~text
ProductChanged(P101, rev=12) processed first.
ProductChanged(P101, rev=11) arrives late.
~~~

If a consumer receives `rev=11` and **writes back object `rev=11`** or rebuilds queries from an older snapshot, the cache regresses. Use idempotent invalidations, per-aggregate revision checks, event deduplication, and version-bounded origin reloads. Unconditional `DEL` turns duplicates into extra misses rather than value regressions, though you still must shield the origin from stampedes and handle overlapping generations.

### 16.6. Stampedes after broad query invalidation

When a `CatalogChanged` event wipes 50,000 cached query keys, thousands of requests hit the DB at once. Protect via:

1. Targeted invalidation by tags/predicates where feasible.
2. Per-query-key single-flight **inside** each pod.
3. Cluster-level coordination/retry budgets if origin capacity requires.
4. Bounded query concurrency/connection pools and timeouts.
5. Bounded TTL/warmup jitter without exceeding hard freshness budgets.

**Never use a single global lock across all search queries**, as it creates severe head-of-line blocking. Scope coordination narrowly and monitor contention.

## 17. Origin Queries, ORMs, and Batching: Good Caches Do Not Cure Bad SQL

### 17.1. Full-page loads need clean projections

~~~sql
SELECT p.id, p.name, p.price_minor, p.currency, p.revision
FROM product p
WHERE p.tenant_id = :tenant
  AND p.category_id = :category
  AND p.active = true
ORDER BY p.price_minor ASC, p.id ASC
LIMIT :limit OFFSET :offset;
~~~

Example full-page DTO query. Many apps run an extra `COUNT(*)` for `totalCount`; counting can be expensive and read a different origin snapshot unless wrapped consistently. **Caching count metadata** requires its own compatible staleness policy.

### 17.2. ID-only loads cut DB bytes yet may not cut DB CPU

~~~sql
SELECT p.id
FROM product p
WHERE p.tenant_id = :tenant
  AND p.category_id = :category
  AND p.active = true
ORDER BY p.price_minor ASC, p.id ASC
LIMIT :limit OFFSET :offset;
~~~

Selecting only `id` shrinks result rows, yet the database still **filters, sorts, joins, and scans indexes** to find top-N—and may gain or lose covering-index eligibility depending on schema/planner. Never assume `SELECT id` is automatically N× faster. Inspect `EXPLAIN (ANALYZE, BUFFERS)` in authorized labs to verify actual plans, rows, and I/O.

### 17.3. Batch-loading entities by ID

~~~sql
SELECT id, tenant_id, category_id, name, price_minor,
       currency, revision
FROM product
WHERE tenant_id = :tenant
  AND id IN (:ids)
  AND active = true;
~~~

One batch SQL call avoids N+1, provided you:

- Bind parameters safely—never concatenate IDs into SQL strings.
- Cap batch sizes instead of sending unbounded ID lists.
- Respect vendor/driver parameter limits.
- Reorder results at the application layer per the ordered ID page.
- Handle missing/deleted/hidden IDs without weakening authorization checks.
- Never batch across distinct tenants/visibility scopes when query semantics differ.

### 17.4. ORM lazy loading destroys full-page cache benefits

If full pages hold JPA entities with lazy relationships, serializers can trigger N+1 SQL per item or throw detached-session errors. Use **explicit DTO projections** with fixed query shapes; never serialize whole entity graphs into Redis merely because Java types permit it.

### 17.5. Search indexes are a separate source from the DB

If ID lists come from eventually consistent Elasticsearch/OpenSearch indexes while `ProductCard`s load from PostgreSQL, the two sources can **disagree in time**. An ID returned by search may already be deleted/hidden in DB; a newly committed product may not yet be indexed. Account for index lag, visibility revalidation, and snapshot semantics—never treat ID lists as infallible DB truth.

## 18. Negative Caching, Partial Caches, and Multi-Tier Failures

### 18.1. Separate "no query results" from "cache miss"

~~~text
Query cache MISS:
  No valid cached snapshot exists for this filter/category/page.

Query result EMPTY:
  Origin confirmed this valid query currently matches zero items.

Entity NOT_FOUND:
  DB confirmed the requested ID does not exist or is invisible
  in the current scope; keep those two conclusions separate.

Cache UNAVAILABLE:
  Redis timeout/connection/codec failure; never treat as MISS.

Source UNAVAILABLE:
  DB/search index failed to respond reliably; never conclude EMPTY.
~~~

Never cache an empty ID list just because the database timed out, or users keep seeing "no products" after recovery. Empty-result caching helps rare queries when backed by **dedicated short TTLs, origin verification, and invalidation when new qualifying products appear**.

### 18.2. Empty queries can turn non-empty quickly

~~~text
T0 Query category=ssd,brand=newbrand -> EMPTY.
T1 Cache EMPTY, TTL=5 minutes.
T2 Writer inserts P999 under newbrand.
T3 Query keeps returning EMPTY because cache wasn't invalidated.
~~~

Even though a cached empty page has zero "dependent IDs," new inserts alter membership. Never assume empty queries need no invalidation.

### 18.3. Entity cache misses inside a fresh ID page

Design whether to **batch-read the DB** or hit Redis L2 first; if the DB returns not-found, the ID page is stale. When the entity cache is unavailable, govern retries by origin/circuit-breaker budgets and deadlines. Never turn 500 IDs into 500 independent retries against a failing Redis node.

### 18.4. Cache poisoning and schema mismatches

If an ID page written under schema v4 is read by a v5 service deployment, decoders might drop `membershipFreshUntil` or misread sort semantics. That is a schema failure, **not proof of an empty query**. Version namespaces, fail closed on sensitive data, and rate-limit deletion/reload fallbacks.

### 18.5. L1/Caffeine, L2/Redis, and origin fail differently

| Failure | Impact on full pages | Impact on ID + entities |
| --- | --- | --- |
| Redis L2 down, Caffeine L1 hit | Can serve if freshness contract allows | Needs sufficient L1 entities or bounded fallback |
| Query key evicted in Redis | Reload full page query | Reload ID page; entity keys may still hit |
| One entity key evicted in Redis | Full page unaffected until deadline/invalidation | Single ID resolver misses; batch origin load handles |
| Origin query timeout | Cannot refresh full page | Cannot refresh ID membership |
| Origin entity batch timeout | Irrelevant if page already full-cached | Missing IDs; apply partial/requery/error policy |
| Redis failover rolls back snapshot | Full page may regress version | Query IDs and entity versions may regress **out of sync** |
| Broad invalidation | Many pages cold-miss | Many ID pages cold-miss; entity cache may stay warm |

Under asynchronous Redis replication/failover, cache loss or version regression is a real risk; never treat cached revisions as authoritative truth.

## 19. Benchmarking Both Strategies with Workload and Correctness Metrics

### 19.1. Conditional cost model

Let:

- `R`: requests/s to a query endpoint.
- `H_q`: query-cache hit ratio.
- `N`: average IDs per page.
- `H_e`: entity-cache hit ratio **across entity lookups actually issued**, per evaluated tier.
- `S_q`: serialized full-page size.
- `S_i`: serialized ID-page size.
- `S_e`: average serialized entity size.

Simplified read bytes on a **full-page hit**:

\[
\text{Full-page data read bytes/request} \approx S_q
\]

On an ID-list hit, if every Caffeine entity miss hits Redis L2 (ignoring batching compression):

\[
\text{ID strategy bytes/request} \approx
S_i + N(1-H_{\mathrm{L1,entity}}) S_e
\]

This measures **logical data bytes read from the remote entity tier**, not total real network traffic: protocol framing, Redis key bytes, value compression, partial fetches, batching, and retries all shift numbers. It shows **small ID lists do not guarantee lower total bytes** when entity L1 hits are low.

### 19.2. Origin query count model

For full-page caching, ignoring refresh/invalidation retries:

\[
\mathrm{QueryLoads/s} \approx R(1-H_{\mathrm{fullPage}})
\]

For the ID strategy:

\[
\mathrm{IdQueryLoads/s} \approx R(1-H_{\mathrm{idPage}})
\]

And entity entries needing reload after entity cache misses:

\[
\mathrm{EntityMisses/s} \approx R N (1-H_{\mathrm{entity}})
\]

**`EntityMisses` does not equal DB queries.** A batch resolver collapses 20 misses into one SQL query, whereas a per-ID repository fires 20 queries. Concurrency, duplicate loads, TTL refreshes, failed DB fetches, and admission policies alter real counts.

### 19.3. Benchmark workload matrix

| Workload | Full page likely favored | ID + entities likely favored |
| --- | --- | --- |
| 80% requests hit same page, 4 KiB DTO | Minimal reads, fast deserialize | Extra ID + entity lookups likely wasteful |
| 100,000 query variants, 80% overlap | High duplication, cache churn | Strong entity reuse, compact ID lists |
| 100,000 query variants, ~0% overlap | Better not to cache so many pages | Entity cache also cold, extra lookups |
| 95% read / 5% write editing unused name | Many stale full pages need invalidation | Update entity once, ID list stays valid |
| Price filters/sorts change rapidly | Full pages go stale fast | ID list membership/order also goes stale |
| High Redis L2 RTT, low L1 entity hits | One full-page GET wins | Multiple remote lookups hurt p99 |
| High local L1 entity hits, tight Redis RAM | Heavy full-page duplication | Local object reuse shines |

### 19.4. Separate metrics by cache type

| Group | Metrics | Why |
| --- | --- | --- |
| Query region | Hit/miss, admission, evictions, TTL expiries, size/bytes, key cardinality | Are queries genuinely reused? |
| Entity region | Hit/miss on ID lookups, distinct IDs, entity evictions, schema size | Is object reuse working? |
| Redis | GET/MGET/pipeline QPS, bytes, p50/p95/p99, used memory, evictions, timeouts | Round trips and capacity |
| JVM | Caffeine stats, heap/GC, deserialize allocations, CPU | Does object reuse cut total cost? |
| Origin | DB query QPS, batch sizes, rows scanned, execution plans, connection pressure | Are N+1s or misses overloading DB? |
| Correctness | Query membership age, source revision mismatches, out-of-order sorts, missing IDs | Do responses still match query/filters? |
| Resilience | Stale-fills rejected, retries, single-flight coalescing, circuit-breaker events | Stampede and outage behavior |
| User impact | End-to-end p50/p95/p99, error rate, `totalCount` mismatches | Real UX/API outcome |

Never put raw search text, tenant IDs, product IDs, or full cache keys into high-cardinality metric labels. Use cache region, provider/tier, key schema version, status, and error category; inspect individual keys via controlled sampled traces.

### 19.5. Fair benchmarking procedure

1. Use **identical datasets, origin schemas, sorts, filters, public/private scopes, and freshness budgets**.
2. Seed 500–5,000 query pages across controlled overlap levels.
3. Compare three setups: full pages, ID pages + entity cache, and no-query-cache indexed DB baseline.
4. Measure read-only baselines, then introduce writes mutating projections, filters, sorts, and categories.
5. Measure warm caches, cold caches, mixed 50%/90% entity hits, and Redis failovers.
6. Count **every DB query**, including `SELECT COUNT` and batch entity loads—not just `@Cacheable` method misses.
7. Measure real Redis/Caffeine memory, not just JSON payload bytes.
8. Verify **response membership/order, revisions, `totalCount`, and visibility**; broken correctness invalidates fast numbers.
9. Match workloads and time windows; run long enough to observe evictions and TTL churn.
10. Document **residual stale windows** and invalidation/reconciliation costs per strategy.

### 19.6. Break-even is more than memory

Even if ID+entity cuts Redis memory by 80%, it can increase:

- CPU spent parsing many small values.
- Cold-cache network requests and p99 latency.
- Origin DB QPS on entity misses.
- Invalidation coordination and operational complexity.
- Requeries from missing IDs or cursor discrepancies.

If those costs outweigh memory savings, **full DTO pages or skipping query caching** may win. Decide on end-to-end SLOs and correctness, not bytes/keys alone.

## 20. Correctness and Resilience Test Suite for Both Strategies

### 20.1. Test A — Equivalent query keys yield identical identity

~~~text
Given:
  Query Q1 = tenant 42, category ssd, brand [A,B], sort price ASC,
             locale vi, currency VND, page 1, size 20.
  Query Q2 = same logical query with brand input ordered [B,A].
Then:
  Canonicalize to same key if brand is a set filter.
  Q1 and Q2 must never collide with tenant 99 or currency USD.
~~~

Test key encoders against delimiter collisions and invalid inputs. If `brand` has order-dependent semantics, Q1 and Q2 **must not** merge; rules come from business behavior.

### 20.2. Test B — Full-page snapshot hit/miss/expiry

~~~text
T0: Query Q misses cache -> repository.findFullPage called once.
T1: Query Q hits -> repository not called again.
T2: Advance clock/ticker past expiration -> query reloads.
T3: Page sourceFreshUntil expired even though provider TTL remains ->
    service must not serve it as fresh.
~~~

Use fake `Ticker`s in Caffeine unit tests; with Redis, run against a test server verifying physical keys/TTLs and serialization. Invoke **through the Spring proxy** to verify `@Cacheable` actually executes.

### 20.3. Test C — Warm ID page and warm entity cache

~~~text
1. Load Q -> IDs [P101,P205,P309].
2. Load three ProductCards into entity cache, matching tenant/locale/currency.
3. Call Q again.
4. Assert:
   query DB loads = 0 on second call,
   entity DB loads = 0,
   order [P101,P205,P309] preserved,
   totalCount/cursor unaltered outside contract.
~~~

Count Redis operations: one ID-page hit and entity cache hits—never assume a single network round trip without Caffeine L1.

### 20.4. Test D — Cold entity cache, batch DB loading

~~~text
1. Query IDs cached [P101, P205, ..., P120].
2. Entity cache empty.
3. One request resolves 20 IDs.
4. Assert: repository.findCardsByIds called once / in bounded batches,
   not firing 20 individual SELECTs when contract mandates batching.
5. Assert response preserves exact ID order even if DB rows return shuffled.
~~~

Test duplicate IDs in inputs if query semantics allow them, confirming dedup loading **preserves intended output order**.

### 20.5. Test E — Entity field changes while query order is unaffected

~~~text
Given: Query IDs sorted by stable creationDate, independent of name.
When: DB commit changes P101's name, event invalidates entity P101.
Then: ID membership may stay cached per contract,
      entity resolver loads new name,
      no need to wipe the entire query region.
~~~

This highlights where the ID strategy shines: **projection-only** edits do not force reloading hundreds of unaffected query pages.

### 20.6. Test F — Price change alters ordering and page boundaries

~~~text
Given: Page 1 IDs by price: [P101(100), P205(200), P309(300)].
When:  P999 on page 2 drops price to 50, DB commits.
Then:  Correct page 1 = [P999, P101, P205].
Assert:
  Evicting only entity P999 while keeping the old ID page FAILS.
  Query invalidation/rebuild must yield the exact reordered page.
~~~

This catches the bug of "tracking query dependencies solely via IDs already returned." `P999` wasn't on page 1 yet its update **changed page 1**.

### 20.7. Test G — Deletion or visibility change after ID-page caching

~~~text
1. Cache ID page containing P205.
2. DB deletes or hides P205 per tenant/visibility policy.
3. Entity cache for P205 is invalidated.
4. Resolving P205 from origin -> unavailable for scope.
5. Assert:
   Stale ProductCard P205 is NOT served to client.
   Response follows API policy: requery or documented partial/error.
   totalCount, hasNext, cursor are not silently wrong.
~~~

For authorization, fail **closed** whenever scope cannot be verified; never pull stale cached items just to "fill up 20 items."

### 20.8. Test H — Stale loader writes after invalidation event

~~~text
1. Query loader A reads DB -> ID page version/generation 10.
2. Pause A before cache.put.
3. Writer commits predicate-affecting update -> generation 11.
4. Invalidation has been processed.
5. Resume A.
6. Assert: generation 10 does not re-enter cache seen by active readers.
~~~

Use latches/barriers and fake repositories for **deterministic** interleavings rather than `Thread.sleep` races. Test both full-page and ID-page paths.

### 20.9. Test I — Out-of-order change events

~~~text
1. ProductChanged(P101,rev=12) arrives first.
2. ProductChanged(P101,rev=11) arrives second.
3. Assert: cache never regresses to entity v11 or old query generation.
4. Duplicate rev=12 is safe/idempotent.
~~~

If using key deletion and origin reloads, verify **origin load budgets** under thousands of duplicate events; semantic idempotency is not automatically performance-free.

### 20.10. Test J — 100 concurrent misses on a hot query

~~~text
Given: Hot query Q whose TTL just expired.
When: 100 concurrent API requests ask for Q.
Then:
  Local single-flight and origin bulkheads keep query/origin load
  within budget.
  No 100 unbounded large DB sorts/COUNTs.
  Bounded retries; responses obey deadline/consistency contracts.
~~~

Test across **8 pods** to prove local `sync=true` does not create distributed single-flight. For ID lists, also check duplicate entity batch loads.

### 20.11. Test K — Redis unavailable with warm/cold Caffeine

~~~text
Warm L1:
  Caffeine holds fresh Q and entities -> may serve if contract permits.

Cold L1:
  Redis timeout -> must distinguish UNAVAILABLE from MISS.
  Origin fallback has concurrency/deadline caps; never floods DB.
~~~

Never write empty query results when Redis is unavailable, and never return `NotFound` just because Redis threw an exception.

### 20.12. Test L — Schemas, tenants, and localization

~~~text
Q(tenant=42,locale=vi,currency=VND) -> Vietnamese public ProductCard.
Q(tenant=99,locale=en,currency=USD) -> separate scope.

Assert:
  No entity key collisions across queries.
  Never deserialize v4 DTOs as v5 missing required fields.
  Different filter/sort/page/scope yields different query keys.
  Never cache internalCost/PII inside public projections.
~~~

### 20.13. Test M — Pagination changes mid-traversal

~~~text
1. Reader fetches cached page 1 from t0.
2. Writer inserts P999 at head of sort order at t1.
3. Reader fetches page 2 from t2.
4. Observe duplicates/skips under offset pagination.
5. Test keyset cursors with tie-breakers and snapshot tokens where supported.
6. Document residual anomalies in the API contract.
~~~

Never claim keyset pagination alone creates a transactional snapshot when sort fields themselves can mutate.

### 20.14. Test N — Measuring memory, network, and tail latency

~~~text
Scenario 1: 1,000 query pages, 90% overlap, 95% entity L1 hit.
Scenario 2: 1,000 query pages, 5% overlap, 10% entity L1 hit.
Scenario 3: 100,000 mostly-once queries, active write load.

For each:
  full page vs ID page + entity vs no-query-cache.
  measure Redis bytes, retained memory, app GC, origin QPS,
  p50/p95/p99, missing IDs, stale membership, and order errors.
~~~

Test small/large values and real Redis Cluster topologies; observe scaling as ID arrays grow from 20 to 200 or 2,000. Never extrapolate production from a warm single-laptop benchmark.

## 21. Capstone Lab: Building a Catalog API with Both Query Cache Strategies

### 21.1. Lab scenario

You are implementing **DATA_CACHING** for a catalog with:

- PostgreSQL holding **500,000 products** across 50 tenants, multiple categories/brands.
- 8 Spring Boot pods with per-pod Caffeine L1 and shared Redis L2.
- 20,000 distinct query pages/day; 500 hot query pages dominate read traffic.
- One serialized `ProductCard` averages 1.2 KiB; one serialized ID averages 24 bytes (assumed measurements).
- 20 items per page, sorted by price or popularity; API returns `totalCount` and cursor.
- Prices update every minute, descriptions less often, product visibility can change immediately.
- Some search queries have 80% product-ID overlap; others have near-zero overlap.
- Display catalog allows bounded staleness per agreed budget; **checkout and permissions** always consult authoritative business sources.

The team evaluates:

**Design A:**

~~~text
Redis/Caffeine queryFullPages:
  (QuerySpec) -> FullPage<ProductCard>
  Initial region TTL 15 seconds.
~~~

**Design B:**

~~~text
Redis/Caffeine queryIdPages:
  (QuerySpec) -> IdPage(ids, totalCount, metadata)
  Initial region TTL 15 seconds.

Redis/Caffeine productCards:
  (tenant,scope,locale,currency,id) -> ProductCard
  Initial region TTL 30 seconds.
~~~

TTLs are **initial experimental assumptions**, not final freshness guarantees. If API pricing requires a 5-second budget, both designs must add origin age/revision checks or tighten lifetimes/representations.

### Task A — Build the query descriptor and cache keys

Create canonical `QuerySpec` covering:

~~~text
tenantId, auth/visibility scope, locale, currency,
categoryId, brandIds, price range, activeOnly,
sortField, sortDirection, tieBreaker,
page/size OR cursor,
querySchemaVersion.
~~~

Verify:

1. Two brand inputs representing the same set yield the **same key**.
2. Queries differing in tenant/currency/visibility yield **different keys**.
3. Default values normalize before hashing.
4. User-supplied raw search text is canonicalized and length-capped.
5. Sensitive tokens, emails, and private details never appear in metric labels.

### Task B — Implement Design A

~~~text
@Cacheable(queryFullPages, queryKey)
    -> origin returns full ProductCard page with total/count
    -> immutable DTO, sourceReadAt/freshUntil
    -> Redis/Caffeine with TTL and bounded capacity
~~~

Measure:

- Latency/bytes of a full-page cache hit.
- Serialized page size across page sizes 20/50/100.
- Object copies when P101 appears across 200 query pages.
- Cached pages needing invalidation when P101 edits name/price/category.

### Task C — Implement Design B

~~~text
@Cacheable(queryIdPages, queryKey)
    -> DB/search query returns ordered IDs + total + membership deadline.

BatchResolver:
    -> multi-get entity cards
    -> batch DB load missing IDs with tenant/scope validation
    -> reorder exactly per ID page
    -> validate data age, membership, and sort
    -> serve or requery/fail per contract.
~~~

Measure:

- Query ID-page bytes.
- Entity cache distinct-ID reuse/hit ratio.
- Redis GET/MGET/pipeline count and total bytes.
- Batch SQL queries versus N+1.
- Missing/deleted ID counts and page requery rate.

### Task D — Document three failure timelines

**Timeline 1 — Edit a field not affecting membership:**

~~~text
T0 Query IDs [P101, P205, P309] sorted by createdAt.
T1 Writer edits ProductCard(P101).name, commits.
T2 Entity cache invalidates P101.
T3 Query IDs may stay reusable if sort/filter/visibility unchanged
   and membership deadline has not expired.
~~~

**Timeline 2 — Price edit affecting sort:**

~~~text
T0 Query IDs page 1 by price: [P101,P205,P309].
T1 Writer lowers P999's price into top 3.
T2 Evicting only entity P999 leaves the old ID page wrong.
T3 Needs query invalidation/generation/rebuild.
~~~

**Timeline 3 — Old loader arrives late:**

~~~text
T0 Loader A reads full/ID page from origin.
T1 Writer commits update and consumer invalidates queryKey.
T2 A runs cache.put with old result.
T3 Stale fill may be served unless guarded.
~~~

For each timeline, record **invariant, defense mechanism, cost, and residual risk**.

### Task E — Design domain-event invalidation

Emit `ProductChanged(tenant,id,oldCategory,newCategory,changedFields,revision)` from outbox post-DB-commit. Define rules:

| Event field | Entity cache | Query page cache |
| --- | --- | --- |
| `name` | Evict/refresh relevant entity projection | If search text/sort depends on name, invalidate affected queries |
| `priceMinor` | Evict/refresh price DTO | Price filter/sort/range pages may change |
| `categoryId` | Evict entity category | Old and new category queries may change |
| `active/visibility` | Evict entity and enforce authorization | Affected query scopes must invalidate/revalidate |
| New product | Cache entity when read | Queries can be affected even without prior product ID |
| Delete product | Tombstone/not-found policy | ID pages holding ID and affected filters/ranges |

Evaluate **invalidation index coverage**: tracking only query pages containing the ID fails for inserts and price edits bringing new objects onto a page. If predicate coverage is hard, use broad region/tag invalidation or short TTLs per business contract.

### Task F — Benchmark capacity and latency

Run three variants:

1. Full DTO pages, fixed TTL + bounded size.
2. ID pages + entity cache, multi-get/pipelining + DB batch loader.
3. No query cache, indexed DB query per request (baseline).

Measure each under:

~~~text
Warm cache, 95% read, 5% write.
Cold start after rolling restart.
Entity L1 hit 95%, 50%, 10%.
High-overlap vs. low-overlap queries.
Hot page TTL expiry across 8 pods simultaneously.
Redis timeout/failover and DB origin pressure.
User requests page 1 -> page 2 while writer inserts products.
~~~

Require **DB SQL queries per API call** and `totalCount`/sort correctness alongside p99—never compare memory while ignoring reassembly costs.

### Task G — Select architecture and write an ADR

~~~text
Context:
  Query variants, overlap, serialized object size,
  read/write patterns, origin query cost, staleness contract.

Decision:
  Full page / ID list + entity / hybrid / no query cache.

Cache identity:
  QuerySpec canonicalization, object key projection/scope,
  schema version, ordered IDs, count/cursor metadata.

Consistency:
  FreshUntil, membership vs entity revision,
  DB snapshot semantics, invalidation dependency coverage.

Failure behavior:
  Deleted ID, missing entity, Redis unavailable,
  stale-fill race, out-of-order event, cache stampede.

Capacity and performance:
  Redis bytes, Caffeine heap, query/entity hit rates,
  p50/p95/p99, DB QPS, batch size, retry budget.

Rollout:
  Canary traffic comparison, correctness probes,
  rollback to origin queries if cache assumptions fail.
~~~

**A strong answer** specifies under which measured conditions to switch between full pages and ID lists, instead of merely saying "use Redis because it is fast."

## 22. Runbook: When the Query Cache Is Fast Yet Returns Wrong Lists

### 22.1. Users see fresh prices yet products are out of order

**Symptom:** ID strategy updated `ProductCard.price`, yet the old sorted ID list retains pre-update positions.

**Investigation:**

1. Does the query sort by `priceMinor`?
2. When was the query page generated; what are `membershipFreshUntil` and `queryGeneration`?
3. Which change event did the writer emit, and did the query invalidator process it?
4. Was there a product **not previously in the cached page** that now qualifies?
5. Has the origin DB/search index reflected the commit?
6. Did invalidation reach every pod's Caffeine L1?

**Resolution:** invalidate/requery affected query pages or use an origin/versioned query snapshot protocol. Refreshing entity prices alone does not fix query ordering.

### 22.2. Page has 18 items even though `size=20`

**Symptom:** cached ID page lists 20 IDs, yet the resolver finds only 18 objects due to deletions/visibility changes.

**Investigation:** were missing IDs caused by cache expiry, Redis timeout, DB not-found, or authorization denial? Is the query page still valid under membership rules? Are cursors/`totalCount` still trustworthy?

**Resolution:** requery the page if the contract requires exactly 20 items, or serve documented partial results. Never pull 2 stale objects from a different tenant/visibility scope.

### 22.3. Redis memory dropped yet API p99 spiked

**Symptom:** switching full pages to ID lists cut Redis bytes by 70%, yet p99 jumped from 20 ms to 90 ms.

**Checks:**

- Is the entity Caffeine hit ratio low?
- Are 20 Redis `GET`s firing **sequentially**?
- Is Redis Cluster routing across many shards?
- Is the DB loader running N+1 queries on entity misses?
- Is JSON decoding 20 values inflating heap/GC?
- Are bounded batch loaders queuing too long?

**Resolution:** batch reads, rate-limit hot-entity prewarming, slim DTOs, inspect cluster routing, or revert hot pages to full-page caching if p99 beats memory savings.

### 22.4. One update turns the entire cache cold

**Symptom:** `ProductChanged` wipes all query keys, spiking DB QPS.

**Checks:** is invalidation scope overly broad? Are cache tags/category buckets missing? Are origin concurrency limits/circuit breakers guarding the DB? Do high cardinality and synchronized TTLs trigger thundering herds?

**Resolution:** targeted predicate invalidation where safe, scoped generation namespaces, per-key single-flight, and rate-limited recovery. Never "just increase TTL" if origin freshness budgets break.

### 22.5. Some pods still serve old pages after an event

**Symptom:** Redis query key is gone, Pod A's Caffeine L1 cleared, yet Pod B still hits the stale query page.

**Checks:** event fan-out / offline pods, local cache TTLs, Redis client-tracking reconnects, query key canonicalization/versions, `sourceReadAt`.

**Resolution:** ensure reliable local event delivery, reconciliation, or version validation; if events can drop, cap residual staleness with TTLs or validate versions against a trusted store.

### 22.6. Cached results look right yet `totalCount` is wrong

**Symptom:** entity counts changed after inserts/deletes; cached ID lists keep stale totals, or counts came from a different DB snapshot.

**Resolution:** treat counts/facets as **query result metadata** with matching freshness and invalidation. If counts are approximate by product spec, communicate that in the API; never claim exactness when indexes/eventual consistency disagree.

### 22.7. Redis/cache errors interpreted as empty queries

**Symptom:** during a Redis outage, endpoints quickly return `{"items":[],"totalCount":0}` and persist doing so after Redis recovers.

**Resolution:** distinguish MISS/EMPTY/UNAVAILABLE states, prevent cache error handlers from swallowing exceptions into empty successes, enforce bounded origin fallbacks, and never cache negative snapshots on timeouts.

### 22.8. Policies must adapt as query variants grow

Measure **distinct cached query keys** over a window and repeat-hit ratios per key. If millions of query keys get one hit each, don't force long TTLs: apply admission policies, hot-query allowlists, capped Caffeine caches, or skip query caching. Throwing RAM at **low reuse** solves nothing.

## 23. Architecture Checklist and Self-Check Questions

### 23.1. Pre-decision checklist: full objects vs. ordered IDs

| Item | What to prove |
| --- | --- |
| Cache goal | Cutting latency, DB CPU, Redis bytes, heap, or all of them? |
| Query access pattern | How many distinct query/page/tenant/sort combinations occur? |
| Result overlap | How many cached pages contain each `ProductCard` on average? |
| Page size/projection | Is a full DTO page smaller than or comparable to multiple entity lookups? |
| Key identity | Do canonical filters/sort/page/tenant/locale/currency/visibility align? |
| Object identity | Can entity keys/projections safely be reused across distinct queries? |
| Ordering | Do ordered IDs carry tie-breakers, avoiding `Set`s for ordered lists? |
| Pagination | Are `totalCount`/`hasNext`/facets/cursors and boundaries covered by policy? |
| Entity misses | Does a batch resolver prevent N+1 DB queries and preserve ID order? |
| Redis topology | Have `MGET`/pipelining/Cluster hash slots and round trips been measured? |
| Query freshness | Do `membershipFreshUntil` and query generations match the contract? |
| Entity freshness | Are per-object `freshUntil`/`sourceRevision` checked? |
| Origin consistency | Are DB snapshot semantics and search index lag understood? |
| Invalidation coverage | Does it catch objects **not previously in cached results** entering via updates? |
| Inserts/deletes | Are query invalidation, negative empty caches, and ID tombstones handled? |
| Concurrency | Do stale-fill guards cover both query pages and entity updates? |
| Multi-pod | Are Caffeine L1 invalidation/fan-out/reconnects defined by contract? |
| Capacity | Are Redis `maxmemory`, Caffeine `maximumSize`/Weight, and key cardinality bounded? |
| Failures | Are Redis/DB unavailable distinct from MISS/EMPTY/NOT_FOUND with bounded fallbacks? |
| Security | Zero cross-tenant/user leaks, zero serving revoked/hidden items? |
| Metrics | Query hits, entity hits, DB batch QPS, p99, memory, stale membership tracked? |
| Recovery | Redis failover, cold caches, and out-of-order events explicitly tested? |

### 23.2. Misconceptions to avoid

1. **"Storing IDs always saves memory."** Not when query overlap is low, entities are tiny, or two-tier overhead dominates.
2. **"Storing IDs always lowers latency."** Not when resolving many remote keys or hitting cold entity caches.
3. **"A fresh entity price fixes sorted query pages automatically."** No; membership and ordering have their own lifecycles.
4. **"Invalidating only pages holding the mutated product suffices."** Insufficient for inserts/ranges/sorts bringing **new** products onto pages.
5. **"A Redis Set is an ordered ID list."** No; Sets do not preserve SQL ordering.
6. **"A Redis ZSet equals any SQL `ORDER BY`."** No; score, tie-breaking, and snapshot semantics differ.
7. **"`MGET` always works cross-slot on Redis Cluster."** No; requires hash-slot compatibility or proper cluster-aware routing/aggregation.
8. **"SQL `WHERE id IN (...)` returns rows in the input ID order."** Not guaranteed automatically.
9. **"A fresh ID page means every `ProductCard` is fresh."** No; entities carry separate TTLs/revisions.
10. **"Fresh entity caches mean ID-page membership/ordering is valid."** No; inserts, deletes, and price edits break it.
11. **"Caching full pages guarantees a single DB transaction snapshot."** Not if built from uncoordinated reads.
12. **"Summing entity revisions yields a global query revision."** No; queries depend on entities that were not returned too.
13. **"When an entity is deleted, just drop its ID and keep `totalCount`."** API contracts rarely allow silent count mismatches.
14. **"`@Cacheable` automatically builds two-level Caffeine + Redis."** No; requires an explicit coordinator/provider.
15. **"L1 TTL can reset regardless of origin age."** Not when hard freshness budgets exist.
16. **"Empty query caches need no invalidation."** False whenever new inserts satisfy the filter.
17. **"High hit ratio means query results are accurate."** No; measure ordering, membership, revisions, and scopes.
18. **"Spring `@CacheEvict(productId)` clears all cached search pages."** Not unless explicit dependency mapping is built.

### 23.3. Self-check questions

1. How do full-page caching and ordered-ID-page caching differ in representation and request path?
2. Why does a `ProductCard` appearing across many query variants inflate full-page memory?
3. Which overheads do `Q×N×S` and `Q×N×I + U×S` ignore?
4. When does a single-GET full-page cache outperform ID+entities?
5. When is `ProductCard` reuse high enough to favor the ID strategy?
6. Which dimensions belong in both query keys and entity keys to prevent leaks?
7. Why must query IDs preserve sort order, and why can't Redis `Set` replace them?
8. How do you batch-load missed entity IDs without N+1 DB queries?
9. Why can batch SQL return rows out of order relative to the input ID list?
10. If a product absent from page 1 drops to the lowest price, what must the query invalidator do?
11. A product's description changes while filters/sorts ignore description: must the ID list be invalidated?
12. An ID page is cached for 20s and L1 loads it at second 19: may L1 grant another fresh 20s?
13. Why can a DB snapshot token never be inferred from `max(entityRevision)`?
14. When an entity is deleted yet its ID lingers in a cached page, responses lose an item; how should APIs with `totalCount` and cursors handle it?
15. Which anomalies does keyset pagination reduce, and which does it leave unsolved?
16. Why is caching an empty query result on DB timeout a bug?
17. Does `@Cacheable(sync=true)` shield the origin when eight pods miss the same key together?
18. How can the read–invalidate–put race hit both full-page and ID-page caches?
19. If a Redis failover returns an older entity version, which guard catches it?
20. Which metrics prove the ID strategy cut memory without hurting p99, DB QPS, or result accuracy?

### 23.4. Conclusion

**Caching full objects in query caches** buys convenient single-read lookups, self-contained representation/page metadata, and low hit latency, at the cost of duplicating `ProductCard`s across filters/pages, inflating memory, and widening field-update invalidations. **Caching ordered ID lists** decouples query membership/order from entity details, cutting duplication and boosting entity snapshot reuse; in exchange, you must batch-resolve IDs, preserve sorting/pagination, handle missing/deleted IDs, and avoid blending conflicting versions or scopes.

Right choices emerge from **real query patterns, overlap, object sizes, conditional hit rates, TTLs/eviction, predicate invalidation capability, and consistency contracts**. Within **DATA_CACHING**, combine canonicalized cache keys, Caffeine L1, Redis L2, Spring Cache, batch origin loaders, events/outboxes, and revision/freshness guards where needed; always test races and cache outages. Finally, measure **end-to-end p95/p99, Redis bytes/heap, DB QPS, membership/order accuracy, `sourceRevision`, and stale age** before concluding your design cuts latency and origin load while keeping correctness, freshness, and capacity under control.
