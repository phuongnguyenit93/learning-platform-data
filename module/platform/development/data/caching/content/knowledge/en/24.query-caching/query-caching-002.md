# Entity Identity Cache vs. Query Result Cache

## Learning Objectives

In the **Query Caching** chapter of the **DATA_CACHING** module, this lesson compares two very common cache types that are easily confused as one: the **entity/identity cache** and the **query-result cache**. Both can reduce latency and database load, yet their **keys, data units, reuse patterns, and invalidation rules** differ significantly.

The DATA_CACHING module focuses on key design, TTL, eviction, invalidation, cache stampede prevention, distributed caching, and operating Caffeine/Redis/Spring Cache. For query caching, the goal is to reuse loaded data **without serving the wrong tenant, wrong filters, wrong ordering, or wrong record count** when the source changes.

After this lesson, you will be able to:

- Distinguish **entity-identity keys** from **query-function keys** and choose the right cache for each read path.
- Understand **identity caches**, **full-snapshot query caches**, and **ID-list query caches** along with their trade-offs.
- Design canonical keys covering filters, sorting, page/cursor, locale, tenant, visibility, index version, and projection version.
- Explain why updating one entity can affect **membership, ordering, totalCount, facets, and pagination** across many query results.
- Avoid placing **JPA managed entities**, mutable object graphs, or persistence-context-bound results directly into a shared cache.
- Coordinate **Spring Cache**, **Caffeine L1**, and **Redis L2** with TTLs, `sourceVersion`, generations, and properly scoped invalidation.
- Recognize risks of **stale refill, cache stampede, cache penetration, cache cardinality explosion, key collision, and cross-tenant leakage**.
- Write Java/Spring examples with stable keys and distinct policies for entity vs. query caches.
- Design metrics and tests covering INSERT/UPDATE/DELETE, filter/sort changes, rollbacks, races, Redis failures, and multi-pod deployments.
- Decide when **not to cache queries** because maintenance cost outweighs the benefit.

## 1. Two Different Questions a Cache Must Answer

Suppose an application exposes two APIs:

```http
GET /tenants/t1/products/SKU-123

GET /tenants/t1/products?category=keyboard&brand=A
    &sort=price_asc&page=2&size=20
```

The first API asks: **"What information does the product with identity SKU-123 in tenant t1 currently have?"**

The second API asks: **"Which products belong to the result set of this query, in the requested order and page?"**

The two corresponding caches:

```text
Entity/identity cache:
  product:t1:SKU-123 -> ProductSnapshot(v42)

Query-result cache:
  search:t1:<digest-canonical-query> ->
    QueryPage(ids=[SKU-123, SKU-999, ...], total=517, revision=18)
```

When product SKU-123 changes its name:

- The identity cache for SKU-123 needs to be updated/evicted.
- The query cache **might not** change membership if the query only filters by category and sorts by price.
- However, if the query searches by name, renaming can cause SKU-123 to **enter or leave** the result set.
- If the query sorts by name, ordering changes.
- If the query is paginated, an item changing position can alter **multiple pages**.

**This is the core distinction:** an identity cache protects **the value for one ID**; a query-result cache protects **the output of a selection/filtering/sorting/aggregation operation**.

```mermaid
flowchart TD
    A[GET Product by ID] --> B[Identity key: tenant + productId]
    B --> C[Entity snapshot]
    D[Search/list request] --> E[Canonical query: filter/sort/page/scope]
    E --> F[Query result key]
    F --> G[IDs or page snapshot + total/facets]
    G -.->|If storing IDs| B
    C --> H[Response projection]
    G --> H
```

## 2. Precise Definition of Each Cache Type

### 2.1. Entity identity cache

A cache entry represents an entity or stable read model identified by **one identity**:

```text
Key   = catalog:prod:product:detail:k3:tenant-t1:SKU-123
Value = ProductSnapshot(
          tenantId=t1,
          sku=SKU-123,
          name="Mechanical Keyboard",
          priceMinor=1090000,
          sourceVersion=42
        )
```

A logical ID typically includes the tenant/domain ID, entity ID, and any scopes that actually differentiate the data. If product IDs are only unique **within a tenant**, omitting the tenant from the key can cause leaks or return wrong data.

**Typically suited for:** product details, category metadata, store configuration, customer entitlement snapshots under explicit scope, or a read model shared by multiple endpoints.

### 2.2. Query-result cache

An entry represents the **output of a canonicalized query**, not necessarily corresponding to a single entity:

```text
Query:
  tenant=t1
  category=keyboard
  brands={A,B}
  stockOnly=true
  sort=price_asc
  page=2
  size=20
  visibility=public

Key:
  catalog:prod:product:search:k5:tenant-t1:sha256-...

Value:
  QueryPage(
      ids=[SKU-123, SKU-222, ...],
      total=517,
      queryRevision=18,
      generatedAt=...
  )
```

**Typically suited for:** multi-criteria filters, top-N lists, dashboard statistics, search results, listing pages, facets, or expensive aggregations.

### 2.3. "Query" does not always mean SQL

"Query cache" here means caching **the result of a parameterized question**, regardless of whether the origin is:

- An SQL/JPA repository.
- An Elasticsearch/OpenSearch index.
- A downstream REST/gRPC API.
- A service aggregating multiple sources.
- A filtered and grouped aggregation.
- A CPU-intensive in-memory query.

What determines the cache key is the **semantics of the query and output**, not whether the source uses SQL or an API.

## 3. Quick Comparison: Identity vs. Query Cache

| Criterion | Identity Cache | Query-Result Cache |
| --- | --- | --- |
| Key identity | Tenant + entity ID (+ projection scope) | Filter + sort + page/cursor + scope + revision |
| Typical output | An immutable DTO or `NOT_FOUND` | List of IDs, page snapshot, count/facets/aggregate |
| Reusability | Multiple APIs asking for the same ID | Multiple requests sharing the same canonical query |
| Cardinality | Bounded near the number of accessed entities | Can explode across filter/page combinations |
| Invalidation on UPDATE | Entity key is usually directly determinable | Must consider membership, sort, projection, aggregate |
| Invalidation on CREATE | May remove negative marker for the ID | Queries may gain items or change totals |
| Invalidation on DELETE | Delete the ID key | Queries may lose items and shift pages |
| TTL | Aligned with entity freshness | Aligned with query/index freshness, often shorter |
| Value size | Usually small and relatively stable | Can be large, depends on page size |
| Consistency risks | Version regression, stale entity | Stale membership/order/count/page |
| Distributed challenges | L1/L2 invalidation by ID | Dependency graph and query generation |
| Effectiveness metric | Hit ratio across hot IDs | Hit ratio by query class + origin cost saved |

**An application can and often should use both**, while avoiding caching two conflicting data versions without a synchronization strategy.

## 4. Choosing the Data Unit for an Identity Cache

Simply "putting the raw JPA Entity into Redis" is not proper entity caching.

A domain entity may:

- Be managed by a JPA persistence context.
- Have lazy collections, dirty tracking, or multi-directional object graphs.
- Be mutable; sharing the same reference in Caffeine lets one request mutate it directly.
- Contain sensitive fields unnecessary for the API.
- Lack an explicit `sourceVersion` or validity deadline.

An **immutable read model** is safer:

```java
public record ProductSnapshot(
        String tenantId,
        String sku,
        String title,
        long priceMinor,
        String currency,
        long sourceVersion,
        long validUntilEpochMillis
) {}
```

### 4.1. Identity still needs scope

```text
product:SKU-123                      <- error-prone in multi-tenant systems
product:t1:SKU-123                   <- tenant-scoped
product:t1:SKU-123:vi-VN             <- if title is localized
product:t1:SKU-123:VND:public        <- if projection depends on currency/scope
```

If the base snapshot **does not depend on locale/currency**, do not mechanically include those parts in the key; you can cache the shared snapshot and project per request.

### 4.2. Negative entity cache

When the origin confirms an SKU does not exist, you can cache:

```json
{
  "status": "NOT_FOUND",
  "sourceVersion": 75,
  "validUntil": "2026-12-05T03:00:20Z"
}
```

However:

- `NOT_FOUND` must come from the authoritative source, not a DB timeout.
- Use a short TTL and invalidate on CREATE/RESTORE.
- One tenant lacking an SKU differs from another tenant having that SKU.
- Permission denied is not the same as entity non-existence, unless the domain intentionally defines the response per security policy.
- Do not indiscriminately cache Java `null` if you need to distinguish miss, negative marker, and error.

## 5. Three Ways to Represent a Query-Result Cache

A query page can be cached under at least three models.

### 5.1. Cache the full result snapshot

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "total": 517,
  "items": [
    {
      "sku": "SKU-123",
      "title": "Mechanical Keyboard",
      "priceMinor": 1090000,
      "sourceVersion": 42
    }
  ]
}
```

**Pros:** a single cache hit can construct the response quickly with minimal round trips; fits stable pages and short TTLs.

**Trade-offs:**

- Many query pages hold **duplicate copies** of the same items.
- Updating one product leaves many snapshots across many query keys stale.
- Larger payloads and memory usage.
- Query results need their own version/freshness because individual item `sourceVersion`s do not reflect the query's full membership.

### 5.2. Cache only the ID list + metadata

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "total": 517,
  "ids": ["SKU-123", "SKU-222", "SKU-987"],
  "sort": "price_asc",
  "page": 2
}
```

Then hydrate from the identity cache:

```text
Query cache HIT -> [SKU-123, SKU-222, SKU-987]
                   |
                   +-> identity cache/multi-get
                   |       |
                   |       +-> missing IDs -> source
                   v
                 Assemble response
```

**Pros:** reduces payload duplication; updating a product detail may only require updating its identity entry.

**Trade-offs:**

- More cache/origin reads; N+1 if hydrating per ID without batching.
- Membership/ordering of the ID list still goes stale when filters/sorts change.
- An ID may have been deleted or lost visibility permissions.
- Items hydrated at different `sourceVersion`s can yield a view inconsistent with `total`/ranking.
- Query result freshness **is not guaranteed** merely because each entity is fresh.

### 5.3. Cache selective aggregates or projections

For example, top-10 best-selling products:

```text
top-products:t1:category-keyboard:revision18 ->
  [(sku, score, displayFields), ...]
```

You can cache a **lightweight projection**, containing only fields needed for the list, and fetch full details when a user opens an item. This balances memory, latency, and invalidation when the UI does not need every field.

### 5.4. Choose the model based on the read path

| Workload | Model to try |
| --- | --- |
| Detail API read repeatedly by ID | Identity cache |
| Low-churn page needing low latency | Full result snapshot |
| Many overlapping queries over same product set | IDs + identity cache or lightweight projection |
| Search results with rapidly changing rankings | Short TTL or skip query caching |
| Compute-heavy dashboard aggregates | Query/aggregate cache with revision |
| API needing an exact point-in-time snapshot | Revision/transaction-bound query snapshot, not ad-hoc hydration |

No choice is best without measuring **hit rate, payload bytes, round trips, origin QPS, consistency SLA, and memory**.

## 6. Query Keys Must Reflect the Full Query Function

An endpoint:

```http
GET /products?
    category=keyboard
    &brand=A&brand=B
    &inStock=true
    &minPrice=500000
    &maxPrice=2000000
    &sort=price_asc
    &page=2
    &size=20
```

Its result depends at least on:

- Tenant/data partition.
- Category, brands, stock filter, price range.
- Search keyword or normalized tokens.
- Sort fields, direction, tie-breaker.
- Page index/page size or cursor.
- Locale and currency if prices/titles/filters depend on them.
- Visibility/permission scope if the body or membership differs.
- Index/schema version and feature flags affecting query semantics.

**Omitting any field that changes the output causes a business-level cache key collision**: two distinct queries return the same result.

### 6.1. Do not use raw query strings

```text
?category=keyboard&brand=A&brand=B&page=2
?brand=B&page=2&category=keyboard&brand=A
```

Both strings can represent **one logical query** if `brands` is an unordered set. Taking the raw string as the key:

- Creates two entries for the same result.
- Lowers hit rate and increases memory usage.
- Different client libraries may emit different encodings or orders.
- Default values, nulls, and casing become inconsistent.

You need a **canonical query representation** before computing the key.

### 6.2. Do not sort everything blindly

- Sort fields `[(price,asc),(name,desc)]` have priority order; **reordering them changes the result**.
- Set-style brand filters can be sorted if order has no meaning.
- Search phrase `"java spring"` differs from `"spring java"` if the search engine considers position.
- Distinct cursors/offsets must be preserved as-is.
- SKUs may be case-sensitive according to the origin.

Canonicalization must follow **domain/index semantics**, not "sort every list alphabetically."

## 7. Designing a Canonical Query Representation

A canonical JSON form:

```json
{
  "tenantId": "t1",
  "category": "keyboard",
  "brands": ["A", "B"],
  "inStock": true,
  "price": {
    "minMinor": 500000,
    "maxMinor": 2000000,
    "currency": "VND"
  },
  "sort": [
    {"field": "priceMinor", "direction": "asc"},
    {"field": "sku", "direction": "asc"}
  ],
  "page": 2,
  "size": 20,
  "visibility": "public",
  "indexRevision": 18,
  "querySchemaVersion": 5
}
```

### 7.1. Normalization rules

1. **Use structured types** rather than raw URL concatenation.
2. **Keep field order stable** during serialization; with JSON, configure a canonical serializer.
3. **Normalize default values**: omitting `page` must equal `page=0` if the API defines it that way.
4. **Keep numbers as numbers** with explicit currency units; avoid floats for money.
5. **Sort/deduplicate sets** when the domain treats them as sets.
6. **Preserve sort priority order**.
7. **Normalize case/Unicode** strictly per the identity contract.
8. **Distinguish null, empty, and absent** when they carry different semantics.
9. **Include authorization scope** in the key if it affects the returned list.
10. **Attach query schema/index revision** to prevent reusing stale results after query semantics or indexes change.

### 7.2. Hash canonical bytes to keep keys compact

```text
logicalQuery = canonical JSON bytes UTF-8
digest       = SHA-256(logicalQuery)
physicalKey  =
  catalog:prod:search:result:q5:t1:sha256-<hex-digest>
```

Hashing only shortens and stabilizes keys; **it is not encryption for PII protection**. A query with a guessable email or phone number can still be dictionary-attacked under unsalted SHA-256. Prefer not caching sensitive data keyed by raw input, or use opaque IDs and appropriate privacy policies.

### 7.3. Be careful with truncated digests

Truncating a digest too short raises collision probability as the number of query keys grows. Full SHA-256 has negligible random collision probability at typical scale; if truncating, evaluate collision risk against distinct key count and tolerance.

**The key digest must cover the entire canonical query**, not just filters. Sort/page/tenant/schema all affect the result.

## 8. Java: Stable Query Key Builder

This illustrative example shows how to generate a key from a validated and normalized structure. It uses Java 17+ and does not automatically solve all search engine semantics.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;

public record SearchKeySpec(
        String tenantId,
        String category,
        List<String> brandIds,
        String sort,
        int page,
        int pageSize,
        long indexRevision) {

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");
    public SearchKeySpec {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(category);
        Objects.requireNonNull(brandIds);
        Objects.requireNonNull(sort);

        if (page < 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("invalid paging");
        }
        if (!SAFE_ID.matcher(tenantId).matches()
                || !SAFE_ID.matcher(category).matches()) {
            throw new IllegalArgumentException("invalid scope");
        }
        if (!List.of("price_asc", "price_desc", "newest")
                .contains(sort)) {
            throw new IllegalArgumentException("invalid sort");
        }

        // Contract: brandIds is a SET with no business ordering.
        List<String> brands = new ArrayList<>(brandIds);
        if (brands.stream().anyMatch(x ->
                x == null || !SAFE_ID.matcher(x).matches())) {
            throw new IllegalArgumentException("invalid brand");
        }
        Collections.sort(brands);
        brandIds = brands.stream().distinct().toList();
    }
}

public final class SearchKeys {
    private SearchKeys() {}

    // Illustrates simple canonical key construction for a constrained ID set.
    // Production should use unambiguous component encoding.
    public static String redisKey(SearchKeySpec q) {
        String canonical = String.join("|",
                "search-q5",
                q.tenantId(),
                q.category(),
                String.join(",", q.brandIds()),
                q.sort(),
                Integer.toString(q.page()),
                Integer.toString(q.pageSize()),
                Long.toString(q.indexRevision()));

        try {
            byte[] bytes = canonical.getBytes(
                    StandardCharsets.UTF_8);
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(bytes);
            return "catalog:prod:search:q5:"
                    + q.tenantId() + ":"
                    + HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
```

### 8.1. Limitations of the illustration

The example restricts tenant, category, and brand IDs to `[A-Za-z0-9_-]{1,80}`, so those components cannot contain `|` or `,`. That is merely the constrained ID contract of this example. For arbitrary Unicode identities or filter text that may contain delimiters:

- Use canonical structured JSON/CBOR or length-prefixed component encoding.
- Ensure the serializer stays stable across code versions.
- Include every field affecting output.
- Never derive keys from a DTO's `toString()` lacking a canonical contract.
- Test that equivalent requests yield **identical** bytes and semantically distinct requests yield **different** bytes.

In real applications, use a typed key builder taking validated `SearchCriteria` rather than parsing raw request strings from controllers.

### 8.2. Do not equate `indexRevision` with `sourceVersion`

`indexRevision` in the example is the **version of the dataset/query index or generation** managed by the application, not always equal to a single product's `sourceVersion`. Without a reliable revision source, choose appropriate TTL/invalidation/reconciliation rather than inventing a fake number.

## 9. Pagination Makes Query Caching Harder

A query cache often stores pages:

```text
search:q5:...:page0 -> IDs [A, B, C]
search:q5:...:page1 -> IDs [D, E, F]
search:q5:...:page2 -> IDs [G, H, I]
```

A new INSERT sorting at the front can shift all results:

```text
Before INSERT:
  page0 = [A, B, C]
  page1 = [D, E, F]

After INSERT X at the head:
  page0 = [X, A, B]
  page1 = [C, D, E]
  page2 starts with F
```

**Even though A, B, and C did not change their identity data**, page membership changed. Evicting only the identity cache of X or A **does not fix** query cache `page0`/`page1`.

### 9.1. Offset pagination

`page=10, size=20` relies on ordering at a point in time. On frequently changing datasets:

- Inserting/deleting items before the offset shifts subsequent pages.
- Unstable sorting can duplicate or skip items.
- Caching many page keys widens dependency invalidation.
- `totalCount` can change even when a page's ID list barely changes.

Usually, use a **deterministic sort with a unique tie-breaker**, such as `price ASC, sku ASC`, so the same snapshot/revision produces the same order.

### 9.2. Cursor/keyset pagination

A cursor can bind to:

```text
lastPriceMinor=1090000
lastSku=SKU-123
queryRevision=18
```

Cursors stabilize pagination across certain inserts compared to offsets, yet **do not automatically provide snapshot consistency** if prices/rankings change. Cursors must include query identity/revision when needed and must never serve as an unconditional authorization token.

### 9.3. A cached Page is more than a list

A Spring `Page<T>` or API response typically includes:

- `content`.
- `totalElements`.
- `totalPages`.
- `pageNumber` and `pageSize`.
- `sort`/cursor.
- Facets or aggregations.

Caching new `content` with a stale `totalCount` causes the UI to render broken pagination. If fields represent one logical snapshot, cache or version them **consistently**.

## 10. Filter Membership, Ranking, and Projection Have Different Invalidation Rules

When a product changes, ask: **how does the query result depend on that field?**

| Source change | Identity cache | Potentially affected query results |
| --- | --- | --- |
| Description changed; query filters/sorts only by category, price | Detail needs refresh | If storing IDs only, may stay valid; if storing full DTOs, must refresh |
| Category changed keyboard → mouse | New detail | Membership of both categories, counts/facets, page shifts |
| Price changed 1.0m → 1.2m | New detail/price | Price-range membership, sorting, ranking, facets |
| Stock 1 → 0 | New inventory snapshot | `inStock=true` lists, counts, availability sort |
| Name changed | New detail | Text search matching, name sort, locale view |
| Product added | Create identity entry / evict `NOT_FOUND` | Query membership, totals, pagination |
| Product deleted | Evict identity entry | Removal from queries, page shifts, counts |
| Permissions/visibility changed | New identity/entitlement scope | Query membership and security isolation |
| Index rebuild / relevance algorithm changed | Entity may be unchanged | Search order/scores and entire query revision |
| Exchange rate / currency conversion changed | Base entity may be unchanged | Price-filtered/sorted queries in target currency |

**Updating the entity cache does not automatically update the query-result cache.** Nor does evicting the query cache refresh entity snapshots in L1/Redis.

### 10.1. Three kinds of query dependency

1. **Projection dependency:** display fields change; query IDs may remain valid.
2. **Membership dependency:** items enter/leave because filtered attributes changed.
3. **Ordering/aggregate dependency:** ranks/pages/totals/facets change.

An optimal invalidation policy distinguishes dependency types; too narrow causes staleness, too broad causes cache storms and origin load spikes.

## 11. Incident Example: A Price Change Breaks Both Caches

Suppose:

```text
Product v41:
  SKU-123 price=900000, category=keyboard

Query:
  category=keyboard AND price<=1000000
  sort=price_asc
  -> [SKU-123, SKU-456, ...]

Entity cache:
  SKU-123 -> price=900000 v41
```

After DB commit v42:

```text
Product v42:
  SKU-123 price=1200000
```

If you only run:

```text
Evict entity cache SKU-123
```

the query cache **still retains SKU-123 under the `<= 1,000,000` filter**. Even though hydrating from the identity cache pulls v42, the UI may display a 1.2m product in a "under 1m" list.

**Hydrating fresh IDs does not fix stale membership.**

### 11.1. If caching full query snapshots

Beyond wrong membership, the entire `SKU-123 v41` object sits inside the query entry payload. You must evict/replace the query key, not only the entity key.

### 11.2. If the query cache stores only IDs

The identity cache may return v42 accurately, yet the list still violates the filter. You can add post-hydration filter re-checking, but:

- It cannot backfill replacements from the next page.
- `totalElements`/`totalPages` remain wrong.
- Rank/page ordering may remain wrong.
- It leaves the query cache inconsistent without fully solving the problem.

Post-hydration filter re-checking can be **defensive**, not a substitute for query invalidation/snapshot consistency when pages must be accurate.

## 12. Invalidation Strategies for Query Caches

No single strategy fits every query. Choose based on freshness, fan-out, keyspace size, and availability of dependency information.

### 12.1. Short TTL with accepted eventual consistency

```text
Identity cache TTL: 2 minutes
Query cache TTL:    15 seconds
```

These are **examples**, not default settings.

Pros: simple; query caches expire naturally. Cons: UPDATEs leave membership stale up to the TTL; tighter freshness requires events/versions.

If a query result is built from stale entity data, total staleness can **exceed a single tier's TTL**; compute hard freshness from source timestamps/revisions.

### 12.2. Direct invalidation of known query keys

When the set of views is bounded, such as:

```text
category-keyboard:top20
category-mouse:top20
product:SKU-123
```

you can evict exact keys after updates, especially when events carry both **old category and new category**.

Pros: precise when the dependency set is small. Cons: cannot enumerate arbitrary filter queries when combinations are large.

### 12.3. Reverse dependency index

Store a mapping:

```text
dep:product:SKU-123 -> {queryKeyA, queryKeyB, queryKeyC}
```

When a product changes, look up dependent query keys to invalidate.

Pros: more targeted eviction when affected query keys are bounded.

Trade-offs:

- Must maintain the reverse index as query keys are created, deleted, or expire.
- Risks dangling references and races between query registration and invalidation.
- A hot product can appear in vast numbers of queries.
- When CREATE makes an item **newly eligible for a query that previously did not contain it**, an index keyed only by "products that appeared in the result" **will not know which query to invalidate**.

**A reverse index of returned IDs cannot handle all membership changes**; you need predicate/domain dependency indexing or a different strategy.

### 12.4. Namespace generation / index revision

A fit for many arbitrary queries:

```text
Control:
  catalog:prod:search:tenant-t1:revision = 18

Data key:
  catalog:prod:search:q5:t1:r18:<digest>
```

When the domain mutates data affecting the query group, advance the trusted generation/revision:

```text
revision=19
=> all new query requests look up r19 keys
=> r18 keys stop being referenced and expire/clean up naturally
```

Pros: no need to enumerate/delete millions of keys at once; reduces races while old keys exist.

Trade-offs:

- Every query must know the current revision.
- If the control key is lost/reset, it can **point back to an old generation**.
- Bumping generations too frequently keeps the query cache perpetually cold.
- A small change can invalidate an entire group even if it affects only a few queries.
- Duplicate/out-of-order revision events require monotonic/idempotent handling.
- There is no automatic atomic transaction between DB commit and Redis revision updates.

### 12.5. Do not rely on `KEYS search:*` as transactional invalidation

`KEYS` on a large production Redis instance can cause heavy load/blocking. Incremental `SCAN` is useful for bounded operational cleanup, but:

- It does not provide a point-in-time keyspace snapshot.
- It can return duplicates.
- It does not stop stale loaders from writing keys after the scan passes.
- It does not create atomic updates across Redis Cluster and the database.

If correctness requires **new queries to immediately see the new revision**, explicit generation/validation/authoritative reads are better than prefix-scan deletion.

## 13. Data-Change Events Need Old State and New State

A message:

```json
{
  "type": "ProductPriceChanged",
  "tenantId": "t1",
  "sku": "SKU-123",
  "sourceVersion": 42,
  "oldPriceMinor": 900000,
  "newPriceMinor": 1200000,
  "categoryId": "keyboard",
  "committedAt": "2026-12-05T03:00:00Z"
}
```

Carrying **old + new** reveals:

- Queries filtering the old price band may lose the item.
- Queries filtering the new price band may gain the item.
- Price sorting may alter ranks.
- Band counts/facets/aggregates may change.

Similarly, on a category move: you need **oldCategory and newCategory**, because invalidating only the new category misses old queries still holding the item.

### 13.1. Events must be idempotent and version-aware

An event bus can often deliver duplicates or deliver out of order. Consumers must:

- Never lower generation or source watermarks when seeing an older event.
- Distinguish already-processed events from new ones.
- Record event lag, retries, and dead-letter metrics.
- Provide reconciliation if events are lost.
- Never assume `INCR generation` on every duplicate event is harmless; duplicates still chill the cache unnecessarily.
- Never compare one entity's `sourceVersion` against another entity's if versions do not share a total order.

### 13.2. Commit first, invalidate second

If caches are invalidated **before DB commit**, an in-flight reader can miss, load the old snapshot, and cache it. A common pattern:

```text
DB transaction:
  UPDATE product v42
  INSERT outbox ProductChanged(v42)
  COMMIT

Dispatcher/consumer:
  invalidate identity cache
  advance affected query revision(s)
  propagate L1 invalidation
```

A **transactional outbox** keeps events from being lost if the app crashes after DB commit, provided the dispatcher retries; an in-process `@TransactionalEventListener(AFTER_COMMIT)` is not durable like an outbox.

Consistency tighter than eventual invalidation requires additional read validation / source watermarks.

## 14. Race: Stale Query Loader Resurrects Old Results

A timeline:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant B as Writer / event
    participant DB as Database / index
    participant C as Query cache
    A->>DB: Search at revision 18
    DB-->>A: IDs [SKU-123,...], r18
    Note over A: A runs slowly
    B->>DB: Commit price change, index revision 19
    B->>C: Invalidate query cache/revision r19
    Note over C: New readers use r19
    A->>C: Write r18 result late
    Note over C: Using key r18 prevents r19 readers from reading stale data
```

With **generation keys**:

- A reads generation r18 and may only write to **key r18**.
- Readers that have selected r19 never consult key r18.
- Never let loader A read at r18 and then write under **generation r19**, as that pollutes the new namespace with stale data.

### 14.1. Generations are not magic

A reader might read generation r18 **just before** an event bumps it to r19. It can still complete its request at r18 under eventual consistency. If post-commit non-staleness is mandatory, use a stronger validation/read-barrier protocol.

Likewise, if a process crash drops revision control back to 18, old r18 keys could become visible again. Generation control needs a durable source, must not regress, and requires clear recovery semantics.

### 14.2. Entity caches also suffer stale refills

```text
Loader A reads Product v41
DB commits Product v42
Loader B writes cache v42
Loader A writes cache v41 late
```

Unconditional `cache.put` / Redis `SET` can cause **version regression**. If the domain requires non-decreasing `sourceVersion`:

- Caffeine requires atomic compute/entry updates comparing versions.
- Redis can use Lua compare-and-publish over metadata and TTL within the same slot.
- Once an entry is evicted/DELed, a version stored solely inside the entry disappears and cannot prevent resurrection; you may need generations/tombstones/watermarks.

**Query cache generation and entity cache `sourceVersion` solve related but distinct problems.**

## 15. Consistency Between the ID List and Hydrated Entities

The "ID-only query cache" pattern saves memory, but you must consider **whole-response consistency**.

Suppose a query page at revision 18 returns:

```text
Query IDs: [A, B, C]
totalElements=37
sort=price_asc
```

Upon hydration:

```text
A: price 900k v41
B: price 950k v42
C: price 1000k v38
```

If B's price has risen to 1.4m and no longer matches `price<=1m`, the hydrated page can be wrong.

### 15.1. Three common strategies

**A — Accept non-atomic snapshots within a short SLA:**

- Query cache has a short TTL.
- Identity cache has its own TTL/version.
- The UI tolerates small discrepancies within a window.
- Supported by event invalidation and monitoring.

**B — Bind results to an index snapshot/revision:**

- Query IDs, sort, facets, and detail projections come from the same index snapshot/revision.
- Readers retain the query's revision when assembling responses or serve the serialized page projection.
- Fits when the index/search engine supports point-in-time semantics.

**C — Revalidate membership or refetch:**

- If a hydrated item no longer matches predicates/versions, discard the query result and reload the page from origin.
- Bound retry counts; do not silently drop items without reconciling page count.
- Latency benefits may evaporate if queries churn continuously.

### 15.2. "All entities at latest" does not mean "correct page"

If the query cache holds the **exact ID list from r18** while every detail is updated to v43, r18's price ordering can still be wrong under r19.

For source-accurate pages, **query membership/order/count** must be consistent alongside data projections—not just each individual Product's freshness.

### 15.3. Hibernate first-level, second-level, and query caches

Distinguish clearly:

- **JPA/Hibernate first-level cache:** the per-`EntityManager`/transaction persistence context; retains managed entities by identity within that scope.
- **Hibernate second-level cache:** optionally configured to cache entities/collections across sessions, requiring a provider and concurrency strategy.
- **Hibernate query cache:** caches identifiers/scalars for query results in a dedicated region/mechanism; must coordinate with entity cache and provider timestamps/invalidations.

**Spring `@Cacheable` is not Hibernate L1/L2/query cache.** If enabling multiple layers simultaneously, understand what each stores, how provider invalidations work, and source transaction consistency.

Never "move a managed entity from an EntityManager into Redis and hydrate it as if managed": it is no longer a safe JPA persistence-context object. For API caches, prefer immutable read DTOs.

## 16. Spring Cache: Separating the Identity Reader and Query Reader

For relatively simple read paths, use two Spring beans or two methods with distinct cache names.

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class CatalogReadService {
    private final CatalogRepository repository;

    public CatalogReadService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSnapshot getProduct(
            String tenantId, String sku) {
        return repository.loadSnapshot(tenantId, sku);
    }

    @Cacheable(
        cacheNames = "productSearchPage",
        keyGenerator = "searchKeyGenerator",
        unless = "#result == null"
    )
    public SearchPage search(SearchCriteria criteria) {
        return repository.search(criteria);
    }
}
```

`CatalogRepository`, `SearchPage`, and `SearchCriteria` are illustrative application types, not built-in APIs. `SearchCriteria` must be immutable/canonical—containing tenant/visibility/filter/sort/page—avoiding hashes over mutable objects with unstable equality.

### 16.1. Why two cache names?

```text
productById:
  key = tenant+SKU
  value = ProductSnapshot
  TTL = can be longer
  capacity = hot product IDs

productSearchPage:
  key = canonical query + revision
  value = SearchPage
  TTL = usually shorter
  capacity = bounded search keys
```

Sharing one cache name and default key generator for both causes:

- Key collisions / wrong-type entries.
- Identical TTL/eviction policies for very different data.
- Inability to separate hit-rate metrics by type.
- Invalidation failing to distinguish entity vs. query dependencies.

### 16.2. Watch the security boundary

If `search` or `getProduct` includes steps **that must execute on every request**—authorization, quotas, auditing—wrapping the entire method in `@Cacheable` skips them on a HIT.

A safer structure:

```text
ProductQueryUseCase:
  authorize caller, tenant, visibility
  -> CachedCatalogReader.search(canonicalCriteria)
  -> per-request projection

CachedCatalogReader:
  @Cacheable method only loads the shared read model on MISS
```

If search results depend on user entitlements, keys must be scoped accordingly or the shared projection must not be cached. Tenant-level keying alone does not guarantee every user within a tenant can see the same data.

### 16.3. Spring proxy and self-invocation

```java
public SearchPage searchInside(SearchCriteria c) {
    return this.search(c);
}
```

In standard Spring proxy mode, an internal `this.search(c)` call **bypasses the cache interceptor**. To prove caching works, integration tests must invoke the **Spring-context bean**, not an instance constructed manually with `new`.

### 16.4. `@CachePut` for identity does not replace `@CacheEvict` for query results

For example, a force-refresh path updating only the **snapshot by ID**:

```java
@CachePut(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1"
)
public ProductSnapshot refreshProduct(
        String tenantId, String sku) {
    return repository.loadAuthoritativeSnapshot(tenantId, sku);
}
```

`@CachePut` always executes the method and uses its **return value** to update the entry. It **does not update** query results storing IDs, price ranges, ranks, or `totalCount`. When a query cache set is tiny and safe to wipe completely after writes, one might illustrate:

```java
@Caching(evict = {
    @CacheEvict(
        cacheNames = "productById",
        key = "#p0 + ':' + #p1"),
    @CacheEvict(
        cacheNames = "productSearchPage",
        allEntries = true)
})
public void updatePrice(
        String tenantId, String sku, long newPriceMinor) {
    repository.updatePrice(tenantId, sku, newPriceMinor);
}
```

This is an **annotation illustration**, assuming imports and repository exist. `allEntries=true` clears the **entire cache name** in the chosen `CacheManager`, potentially wiping results across tenants and causing heavy load; **not recommended for large search keyspaces**. These operations do not form a transaction with the database, do not guarantee after-commit execution in all setups, do not stop stale loaders, and do not propagate to Caffeine in other JVMs. For production with many query filters and pods, use **after-commit domain events, generations, versioning/fencing, or a cache adapter** per SLA rather than relying solely on `@Caching` for consistency.

## 17. Configuring Caffeine for Two Different Caches

An illustrative configuration:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager cacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager();
    manager.setAllowNullValues(false);

    manager.registerCustomCache(
            "productById",
            Caffeine.newBuilder()
                    .maximumSize(30_000)
                    .expireAfterWrite(Duration.ofMinutes(3))
                    .recordStats()
                    .build());

    manager.registerCustomCache(
            "productSearchPage",
            Caffeine.newBuilder()
                    .maximumSize(2_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .recordStats()
                    .build());

    return manager;
}
```

This example uses a Spring Framework version supporting `registerCustomCache`, Caffeine, and `@EnableCaching` enabled. The numbers **30,000 / 3 minutes** and **2,000 / 20 seconds** merely illustrate separation, not rigid recommendations.

### 17.1. Caffeine is strictly local L1

In an 8-pod cluster, there are **8 independent cache maps**. When Pod A evicts `productById`, Pod B can still hold the old entry.

You need:

- Local invalidation events delivered to every pod if freshness SLAs require it.
- Hard TTL/`sourceVersion` checks on the read path.
- Shared Redis L2 if cross-pod reuse is desired.
- Accounting for memory multiplied by pod count.
- Per-pod and fleet-wide stats normalized against total requests.

### 17.2. `expireAfterAccess` is risky for hot queries

If a query key is accessed continuously under `expireAfterAccess(30m)`, every HIT extends the entry's life. A search result whose membership has changed can keep getting served indefinitely without hard freshness or invalidation.

For queries with changing membership, **`expireAfterWrite`** or a hard deadline/epoch is an easier-to-control starting point, depending on SLA.

### 17.3. `@Cacheable(sync = true)` and cache stampedes

For a hot query missing on the same key inside one JVM:

```java
@Cacheable(
    cacheNames = "productSearchPage",
    keyGenerator = "searchKeyGenerator",
    sync = true
)
public SearchPage search(SearchCriteria criteria) {
    return repository.search(criteria);
}
```

When the provider supports atomic `Cache.get(key, Callable)`, Caffeine can coalesce multiple loaders **within one JVM**. Note:

- It does not coalesce loaders across 8 pods.
- It does not throttle thousands of queries with **different keys**.
- Spring `sync=true` restricts `unless` and multiple cache operations; this example intentionally omits `unless`.
- It does not guarantee the latest dataset/query revision when the origin or replica lags.

## 18. Redis L2 for Query Cache and Identity Cache

A clear Redis namespace:

```text
catalog:prod:product:detail:k3:t1:SKU-123
catalog:prod:search:page:q5:t1:r18:SHA256...
catalog:prod:search:revision:t1:category-keyboard
```

Redis should use:

- TTL on write: `SET key value EX ...` or an equivalent atomic TTL API.
- Serializers with explicit `schemaVersion`/type.
- Memory/eviction policies and payload limits.
- Metrics for decode errors and Redis GET/SET p95/p99.
- Invalidation/generations per domain/tenant/query group.

### 18.1. Spring `RedisCacheManager` is a separate provider

`RedisCacheManager` can be configured per cache name with different TTLs, yet a single `@Cacheable` targets one cache manager. **Do not assume `CompositeCacheManager` creates an L1→L2 pipeline**; a composite manager typically picks a cache by name rather than reading L1 then falling back to L2 per key.

For L1 Caffeine → L2 Redis → origin, build an explicit cache adapter:

```mermaid
flowchart TD
    A[Authorized + canonicalized request] --> B{Caffeine L1 HIT and fresh?}
    B -->|Yes| C[Return snapshot/page]
    B -->|No| D{Redis L2 HIT and fresh?}
    D -->|Yes| E[Populate L1 with remaining TTL]
    E --> C
    D -->|No| F[Per-key single-flight + source limiter]
    F --> G[Source query with revision]
    G --> H[Conditional publish under right revision]
    H --> C
```

### 18.2. An L2 hit does not prove the query is still valid

A cached query page `r18` in Redis can still have TTL left after the source index advances to `r19`. If the reader does not know the new revision:

- Redis returns a storage-level HIT.
- Query semantics may already be wrong.
- Caffeine L1 may subsequently "extend" the staleness.

Thus, the cache adapter may need to read a trusted revision/generation and verify result freshness before treating a Redis value as a **logical HIT**.

## 19. Key Variants: Data Keys vs. Control Keys

A generation-based query cache works in two steps:

```text
1. Read currentRevision(group=tenant:t1:category:keyboard)
   => r18

2. Build canonical query key using revision:
   search:q5:t1:keyboard:r18:<digest>

3. GET result from cache
   => HIT or MISS

4. On MISS, load from source and publish to key r18;
   an r18 loader must never "promote" its write to r19.
```

### 19.1. Controlling revision-read races

If the revision flips to r19 between step 1 and step 4, an r18 loader can still write to **key r18**, while new readers select r19 and ignore that stale entry.

If you must prevent serving stale results even to an in-flight request when the revision changes, **re-verify the revision before accepting the response**, or use a snapshot/read barrier matching the consistency SLA.

### 19.2. Lost or evicted control keys

Redis has `maxmemory`, TTLs, and failovers. If a revision control key is evicted or lost on Redis restart:

- Readers must never default to `r0` and accidentally read old `r0` keys if any exist.
- Maintain an authoritative source to reconstruct monotonic revisions, or enforce "unknown revision ⇒ bypass/rebuild."
- You can use namespace epochs from the source/index deployment with appropriate durability.
- Set retention/eviction policies for control state according to its role; if losing it breaks correctness, it is no longer ordinary cache data.

### 19.3. Canonical digest and revision are distinct components

`digest(criteria)` identifies the query; `revision` identifies the **data generation/query semantics**. The same query can exist under r18 and r19 with different results; keep them separate if you need inspectability and debugging.

## 20. Which Queries Actually Deliver Real Cache Value?

Not every query should be cached.

A search endpoint allowing:

- Free-form random keywords.
- 20 filters with hundreds of values each.
- Offsets/cursors reaching millions of rows.
- Real-time score sorting.
- Per-user personalized results.

can generate endless keys, most accessed **only once**.

### 20.1. Admission policy

Consider caching only when:

- The query belongs to a popular set (top categories, predefined reports).
- Results are reasonably sized.
- The query has significant origin cost and likely reuse.
- The TTL is long enough for at least one reuse.
- Invalidation/consistency has an acceptable plan.
- Data scope is not overly individualized.

Skip caching when:

- Page offsets are very deep.
- Queries return tens of MiB.
- Filters are ultra-rare or carry broad user-specific scopes.
- The origin responds faster than serialization/Redis/network overhead.
- Query membership mutates every few milliseconds.
- Invalidation fan-out cannot meet the SLO operationally.

### 20.2. Do not turn every miss into a cache entry just because you can

```text
New query 1:
    MISS -> query DB 30ms -> store 100KB
New query 2:
    MISS -> query DB 30ms -> store 100KB
...
Each query appears exactly once
```

The cache increases write QPS, memory, and evictions while **saving zero reads**. Measure **reuse rate / hit count per key or query class**, not merely entry count.

## 21. Cost and Benefit Estimation

An illustrative model:

```text
Entity cache:
  20,000 lookups/s
  90% HIT
  5ms/call origin cost

Query cache:
  1,000 lookups/s
  40% HIT
  70ms/call origin cost
```

Under a simple model where each miss triggers one origin call:

```text
Entity origin calls/s ≈ 20,000 × (1 - 0.90) = 2,000
Query origin calls/s  ≈  1,000 × (1 - 0.40) =   600
```

Without the entity cache:

```text
Theoretical entity origin calls/s increase ≈ 18,000
```

Without the query cache:

```text
Theoretical query origin calls/s increase ≈ 400
```

Yet those `400` query calls may be far more expensive individually than entity calls. Under hypothetical origin costs:

```text
Entity saved origin time/s:
  18,000 × 5ms = 90,000 ms CPU/service-time-equivalent

Query saved origin time/s:
     400 × 70ms = 28,000 ms CPU/service-time-equivalent
```

**Do not add these "service ms" together as real CPU time** when calls involve I/O, parallelism, locks, or waits. They merely illustrate relative origin work avoided; measure actual CPU, IOPS, DB query plans, memory, and end-to-end p95/p99.

### 21.1. Account for cache overhead too

- Redis network round trips and serialization.
- Caffeine heap/GC.
- Query result payload bytes.
- Invalidation and post-event reload frequency.
- Cold starts on deployment/eviction.
- Cache consistency errors.
- Origin load during synchronized misses.
- Cross-pod invalidation publishing/receiving cost.

A 40%-hit query cache can still be hugely valuable if the origin is expensive; a 95%-hit entity cache may yield little if the origin is cheap and caching hurts GC/p99.

## 22. Protecting Against Cache Misses and Query Stampedes

Suppose a popular dashboard query has a 20-second TTL, and 300 concurrent requests arrive upon expiry.

### 22.1. Same key within one JVM

Native Caffeine `Cache.get(key, mappingFunction)` provides appropriate atomic mapping semantics; Spring `@Cacheable(sync=true)` asks supporting providers to coalesce loaders within that cache instance.

### 22.2. Multiple pods running the same query

8 pods can miss Redis L2 on the same key simultaneously. Per-JVM single-flight only coalesces locally; you may need:

- Key-level single-flight/coalescing at the Redis/coordination tier.
- Short Redis leases with tokens/fencing or an appropriate distributed single-flight tool.
- Double-checking Redis after acquiring load ownership.
- Rate/concurrency limits against the database/search index.
- Timeouts, bounded queues, backoff + jitter.
- Fallbacks only when freshness SLAs permit.
- Never holding a distributed lock across arbitrary I/O without timeouts and fencing.

### 22.3. Many queries with different keys missing together

When search key cardinality is high, `single-flight(key)` cannot shield the origin from thousands of distinct queries. You need a global budget and an admission policy.

### 22.4. Cache penetration

A query yielding zero results can be invoked repeatedly:

```text
search(t1, category=unknown) -> []
```

You can cache an **EMPTY result** with a short TTL, provided you:

- Distinguish genuine empty results from search-service ERRORs.
- Remember CREATE can turn an empty query non-empty.
- Never mask permission denied as an empty list.
- Avoid holding empty results too long when inventory/indexes change rapidly.

## 23. `sourceVersion`, `indexRevision`, and Freshness Deadlines

A query cache entry may contain:

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "generatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:00:20Z",
  "total": 517,
  "ids": ["SKU-123", "SKU-222"]
}
```

An identity cache entry may contain:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 42,
  "validUntil": "2026-12-05T03:02:00Z",
  "payload": {
    "tenantId": "t1",
    "sku": "SKU-123",
    "priceMinor": 1090000
  }
}
```

**Do not confuse them:**

| Metadata | Purpose |
| --- | --- |
| Entity `sourceVersion` | Identifies which version an entity snapshot came from |
| Query `indexRevision` | Identifies which revision membership/order/facets reflect |
| `schemaVersion` | Identifies how to decode the payload |
| `querySchemaVersion` | Identifies query semantics / canonical key schema |
| `validUntil` | Hard freshness deadline per SLA/origin |
| `generatedAt` | Snapshot creation timestamp; does not by itself prove freshness |
| `cacheWrittenAt` | Time written to cache, not when origin changed |

### 23.1. Remaining TTL when promoting across tiers

```text
L2 Redis query result r18 is created at T0, hard deadline T0+20s.
At T+15s a new pod reads Redis and populates Caffeine.
If Caffeine gets a full 20s, it can serve until T+35s.
```

You need:

```text
remainingTTL = max(0, validUntil - now)
ttlL1        = min(localCacheMaxTTL, remainingTTL)
```

If the adapter/annotation lacks per-entry TTL support, check `validUntil` on every read or use Caffeine `Expiry` and Redis `SET PX/EX` with remaining TTL.

### 23.2. Source/index lag

Search indexes can update asynchronously after DB commit. A fresh query cached at `indexRevision=18` is not "database latest" if the index has not ingested product v42 yet. Freshness SLAs must account for **acceptable index lag**, not just cache TTL.

## 24. Testing Keys, Membership, and Races Properly

Testing an identity cache with simple get/put is insufficient. Query-result caches need tests covering result-set mutations.

### 24.1. Golden key tests

- Different filter orderings that are semantically equivalent → **same key**.
- Unordered brand sets → sorted/deduplicated identically.
- Different sort priorities → **different keys**.
- Different page/cursor → different keys.
- Tenant/locale/currency/visibility affecting results → different keys.
- Raw inputs with delimiters/Unicode/special characters → no collisions.
- Default page size and explicit default → same key if the API defines them equal.
- New query schema revision → different namespace/key.
- Search index revisions r18 and r19 → different data keys.
- Negative/empty responses not confused with Redis errors.

### 24.2. Membership and ordering tests

1. Cache `category=keyboard`, create a new keyboard product → total/page updates properly.
2. Move category keyboard→mouse → both old and new queries are invalidated.
3. Change price so a product crosses a price filter → query membership updates properly.
4. Change price altering sort order → ranks/pages update accurately.
5. DELETE the top item on page0 → page1 shifts or gets a new result revision.
6. RENAME a product → text search and name sorting update properly.
7. Change permissions/visibility → no cross-user/tenant leaks.
8. Update an unrelated field → no over-invalidation if designed selectively.
9. Cached IDs + updated identity → detects result no longer satisfies filters; reloads appropriately.
10. `Page` queries keep `content`, `totalElements`, and `sort` at the same revision.

### 24.3. Concurrency and failure tests

| Scenario | Pass criterion |
| --- | --- |
| Loader r18 finishes after r19 invalidation | Does not write r18 result into the key r19 readers use |
| Entity v41 finishes after v42 | Does not regress `sourceVersion` if invariant requires monotonicity |
| DB commit, delayed event | Stale window stays within SLA; monitoring captures event lag |
| Duplicate event | Idempotent; does not bump generation endlessly |
| Out-of-order event | Does not lower watermarks or query revisions |
| Redis generation control key evicted | Does not dangerously revert to an old revision |
| Query result TTL expires mid-load | Readers do not treat expired results as hits |
| Redis timeout | ERROR distinguished from MISS; fallback/circuit breaker triggers |
| Search index lag | Responses honor the revision contract |
| Concurrent hot query misses | Coalesces loaders where supported; caps origin load |
| Many distinct cold query keys | Global origin concurrency/rate limit holds |
| Multi-pod stale L1 cache | Invalidation/TTL/version keeps within SLO |
| Origin returns partial page or times out | Not cached as a complete successful result |
| Deserialization schema mismatch | Does not serve corrupt data; increments decode metric |
| Wrong-tenant query key | Isolation tests block leakage |
| Cache invalidation before transaction commit | Rollback/commit does not refill violating stale data |

### 24.4. Integration testing with Spring Cache

A JUnit 5/Mockito skeleton using a Spring-managed bean:

```java
// Pseudocode test fixture: declare @EnableCaching, CacheManager,
// mock CatalogRepository, inject CatalogReadService from Spring context.

ProductSnapshot p41 = new ProductSnapshot(
        "t1", "SKU-123", "Keyboard", 900000L,
        "VND", 41L, futureDeadline);

when(repo.loadSnapshot("t1", "SKU-123"))
        .thenReturn(p41);

assertEquals(p41, service.getProduct("t1", "SKU-123"));
assertEquals(p41, service.getProduct("t1", "SKU-123"));

verify(repo, times(1)).loadSnapshot("t1", "SKU-123");

// After UPDATE/evict with the exact cache name+key,
// the next read must reload from the origin.
```

This is a **test skeleton**, not a self-compiling Java class without fixtures, imports, and beans. To test annotations genuinely, invoke via the Spring proxy and verify cache keys.

For query results, add tests verifying **two equivalent `SearchCriteria` produce the same key**, different pages of the same query are never shared, INSERT/UPDATE/DELETE trigger invalidation, and pages/counts/ordering stay accurate.

## 25. Observability and Metrics: Separate Entity Hits from Query Hits

Aggregating all cache metrics into "95% cache hit rate" can hide:

- High entity cache hits while search query caches miss almost constantly.
- High query cache hits only because stale results are never invalidated.
- Redis decode errors miscounted as MISSes.
- Query cache memory/GC growing with minimal origin savings.
- A hot query key causing expiry stampedes despite a flattering average hit rate.

### 25.1. Minimal metric set

| Metric | Meaning |
| --- | --- |
| `entity_cache_hit/miss` | Reuse level by entity identity |
| `query_cache_hit/miss` | Reuse level by canonical query class |
| `query_cache_distinct_keys` | Cardinality / admission need |
| `query_result_bytes_p95` | Payload and network/memory footprint |
| `entity_snapshot_bytes_p95` | Identity DTO size |
| `query_origin_duration_p95/p99` | How expensive a query miss is |
| `entity_origin_duration_p95/p99` | Entity load cost |
| `query_invalidations_total` | Fan-out/churn after domain events |
| `query_generation_advance_total` | Revision bump rate / cache chilling |
| `query_stale_rejected_total` | Rejected for invalid revision/deadline |
| `entity_version_regression_prevented` | Whether stale loaders are being blocked |
| `origin_calls/s` | Whether caching actually reduces origin load |
| `Redis_GET/SET latency p95` | L2 overhead/network |
| `Caffeine_evictions, heap, GC p99` | Local L1 cost and capacity |
| `search_index_lag` | Query consistency vs. DB |
| `invalidation_lag` | Delay from commit to cache update |
| `negative_cache_hit` | Whether EMPTY/NOT_FOUND helps or masks CREATEs |
| `cache_error/decode_error` | Backend errors distinct from MISS |

Metric names are **instrumentation suggestions**, not built-in metrics emitted automatically by Spring/Caffeine/Redis.

### 25.2. Hit rate is only an intermediate metric

For each cache:

```text
successful_hit_rate
  = hits / (hits + misses)
```

Do not fold Redis errors into the denominator as MISSes if measuring lookup success rate; track **error rate separately**. With zero attempts, report **N/A** rather than defaulting to 100%.

**Cache benefit** should be evaluated by lower origin QPS/CPU/DB latency, better API p95/p99, reasonable bytes/heap, and **zero freshness/security violations**.

### 25.3. Never use raw query digests as metric labels

A search endpoint with millions of query keys will explode time-series cardinality if `queryKey` or `digest` is attached as a label.

Use low-cardinality labels:

```text
cache_name, provider, tier, query_class, outcome,
schema_version, environment
```

When investigating a specific key, use **sampled, redacted** logs/traces with proper access controls.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Caching queries like SKU-keyed entities | Loses filter/page/sort identity | Canonical query keys with all parameters |
| Caching entities without tenant | Tenant data can mix | Tenant/scope-aware keys |
| Using raw URL query strings | Same query yields multiple keys | Canonicalize before hashing |
| Sorting every list before hashing | Breaks sort priority / search phrases | Sort only unordered sets |
| Omitting `pageSize` or `cursor` from keys | Returns wrong pages | Include full pagination details |
| Omitting visibility/locale/currency | Returns wrong scope/variant | Contract-aligned keys/projections |
| Hashing email and treating it as secret | Vulnerable to dictionary guessing | Opaque IDs / HMAC per threat model |
| Caching JPA managed entities directly | Lazy/mutable/session races | Immutable DTOs |
| Caching full query payloads for all filters | Huge RAM/network & invalidation fan-out | IDs/light projections or selective caching |
| Assuming fresh hydrated entities make an ID page valid | Membership/order/count stay stale | Revision/snapshot consistency |
| Evicting only the entity on price changes | Price-filtered/search caches go stale | Dependency invalidation |
| Evicting only queries containing returned IDs | Misses queries gaining items after CREATE/update | Predicate/group revisions |
| Scanning for invalidation with `KEYS *` | Heavy Redis load; stale refill still occurs | Group generations / events / TTLs |
| Resetting generation on key eviction | Cache reverts to old `r` | Durable monotonic control or fail-safe |
| Loader r18 writing into key r19 | Resurrects old query results | Bind loader to the revision it read |
| Treating `sourceVersion` v42 as query index revision | Query membership may not match that version | Separate entity and query versions |
| Long query TTLs without events | Stale membership/ordering | Appropriate TTL + invalidation |
| L1 copying a fresh full TTL from L2 | Extends staleness | Remaining hard deadline |
| Putting authorization inside Spring `@Cacheable` | HIT skips permission checks | Authorize outside the cached method |
| Self-invocation via `this` | Interceptor bypassed | Separate bean/proxy/adapter |
| Assuming `CompositeCacheManager` does L1→L2 | No per-key multi-tier orchestration | Custom cache adapter |
| Relying on single-flight when all queries have distinct keys | Origin still overloads | Global limiters, admission policies |
| Caching DB timeouts as empty lists | Wrong results, masks outages | Separate EMPTY/MISS/ERROR |
| Not measuring per-cache metrics | Cannot tell if query cache helps | Hits, origin saved, cost, staleness |
| Caching every one-hit query | Cache churn and eviction | Reuse-based admission policy |
| Caching full `Page` with out-of-sync `total` | Broken UI pagination | Coherent snapshot/version metadata |
| Hiding PII via unsalted SHA-256 | Not safe against dictionary guessing | Do not cache PII or use opaque IDs |

## 27. Pre-Rollout Design Checklist

1. **Origin:** Which database/index/API is the authority for entities and for query results?
2. **Scope:** Do tenant, locale, currency, permissions, and personalization affect the value?
3. **Cache unit:** Entity snapshot, full page, ID list, or aggregate?
4. **Key identity:** Canonicalization, default normalization, sort/paging, index/query versions covered?
5. **DTO:** Immutable, schema version, `sourceVersion`/`indexRevision`, and hard deadline?
6. **Expiration:** Distinct entity and query TTLs aligned with freshness and reuse?
7. **Capacity:** Value bytes, `maximumSize`/`weight`, Redis `maxmemory`/admission?
8. **Negative results:** `NOT_FOUND`/`EMPTY` clearly separated from ERROR and permission denied?
9. **Membership:** Do CREATE/UPDATE/DELETE alter filters/sorts/pages/totals/facets?
10. **Invalidation:** Direct keys, domain dependencies, reverse index, generation, or TTL?
11. **Old/new state:** Do events carry enough metadata to invalidate both old and new groups?
12. **Races:** Stale refills, out-of-order events, and version regressions controlled?
13. **Control state:** How do evicted/restarted revisions/generations fail safely?
14. **Consistency:** Must hydrated IDs share one snapshot/revision, or is eventual view acceptable?
15. **Spring proxy:** Are `@Cacheable` beans/methods invoked properly without skipping auth/side effects?
16. **Distributed tiers:** Do Caffeine L1 and Redis L2 share the same key/TTL/version contracts?
17. **Stampedes:** Are hot queries and distinct query misses guarded by origin limiters?
18. **Error handling:** Are Redis/origin timeouts never treated as MISS or EMPTY?
19. **Golden tests:** Do semantically equivalent queries yield identical keys and distinct variants yield distinct keys?
20. **Fault tests:** Partial index lag, DB commit + event delay, cold restarts, evictions, rollbacks tested?
21. **Monitoring:** Entity/query hit rates separated, origin QPS, memory/GC, staleness, and query size tracked?
22. **Rollback:** During key schema/revision changes, will old and new pods clash on the same keys?
23. **Security:** Can any cache hit cross tenant or authorization boundaries?
24. **Value:** Does this cache save enough origin cost to justify storage, serialization, and invalidation?

## 28. Case Study Exercise

An e-commerce platform runs 8 Spring Boot pods with per-JVM Caffeine L1 and shared Redis L2. The database stores `Product`, while a search index updates asynchronously. APIs:

```http
GET /tenants/t1/products/SKU-123

GET /tenants/t1/search?category=keyboard
    &brand=B&brand=A
    &minPrice=500000&maxPrice=1000000
    &sort=price_asc&page=1&size=20
```

Currently, developers cache:

```text
Entity key:
  product:SKU-123

Query key:
  search:<raw-query-string>

Query value:
  IDs [SKU-123, SKU-456, ...], totalCount=517

TTL:
  Entity 5 minutes
  Search 2 minutes

Invalidation on price change:
  DEL product:SKU-123
```

After SKU-123 increases from 900,000 to 1,200,000, symptoms appear:

- GET detail returns the new price, yet the "max price 1m" search filter still lists SKU-123.
- One page displays 19 items while `totalCount` stays 517.
- Two search URLs swapping brand A/B order create two Redis keys.
- One pod serves search results from revision 18; another serves revision 19.
- An old search loader r18 finishes after invalidation already moved to r19.
- Redis memory grows as users issue non-repeating filters and deep pages.
- The team monitors only the global Redis hit rate and assumes everything is fine.

### 28.1. Questions

1. Distinguish the logical identity of Product detail from the logical identity of a search result.
2. Why is `product:SKU-123` unsafe in a multi-tenant system?
3. Why does `search:<raw-query-string>` hurt hit rates even when two requests have identical semantics?
4. Design a canonical query including tenant/category/brands/price range/sort/page/size and query revision.
5. When may brands be sorted before hashing, and why must sort-priorities never be sorted?
6. What are the latency, memory, and invalidation pros/cons of caching full page snapshots vs. IDs only?
7. Why does a fresh identity snapshot not guarantee page IDs still satisfy the filter?
8. Beyond entity details, what else can a price change affect?
9. What kind of invalidation from a product INSERT can a reverse index built on returned IDs **never detect**?
10. Why can deleting the first item on page0 make page1 stale?
11. What happens if `totalCount`/facets come from a different revision than the ID list?
12. Propose an initial entity/query TTL approach grounded in verification, without hardcoding magic defaults.
13. With generations r18/r19, why must a loader reading r18 write only to the r18 key?
14. What is the risk if the generation control key gets evicted and resets to r0?
15. If an r18 ID query cache hydrates Product v43 from the identity cache, where can it still be wrong?
16. When do you choose `@Cacheable` on a Spring query reader versus an explicit cache adapter?
17. Does Caffeine L1 automatically invalidate across 8 pods when Redis runs DEL on a key?
18. What load does `@Cacheable(sync=true)` coalesce, and what does it fail to solve?
19. List scenarios where arbitrary search queries should not be cached.
20. Propose at least 8 metrics and 6 tests required before rollout.

### 28.2. Reference Answers

1. Entity = tenant + SKU (+ scope); Query = canonical filter/sort/page/cursor/index revision (+ scope).
2. SKUs can collide across tenants, causing data leaks or cross-tenant collisions.
3. Differing parameter order creates distinct keys despite identical logical queries.
4. Canonical typed criteria, sorted brand set if unordered, deterministic sort tie-breaker, source/index revision, and schema version.
5. Unordered brand sets can be sorted; sort-priority lists carry business ordering and must be preserved.
6. Full snapshots need fewer round trips but duplicate payloads and widen invalidation; IDs are lighter yet need more hydration and complicate page consistency.
7. Query membership/ordering/count are determined at index revision time, independent of detail freshness.
8. Price filters, sorting/ranking, facets, page shifts, `totalCount`, and aggregates.
9. Queries **that previously excluded the new product** still need invalidation if the new item matches their predicates.
10. Offset pagination shifts items forward from later pages; stale cached pages do not self-heal.
11. Broken UI pagination/facets or mismatched item counts.
12. Set TTLs based on source freshness and query reuse, backed by event invalidation where needed; query results generally churn faster than details.
13. So r18 data does not pollute the r19 namespace used by new readers.
14. Readers could see/resurrect stale keys from old revisions; control state must be monotonic/fail-safe.
15. Filters/ordering/totals/facets from r18 may no longer be valid even though Product v43 is fresh.
16. Annotations for simple/pure reads with clear keys+TTLs; adapters for L1/L2, CAS generations, per-result deadlines, and complex invalidation.
17. No, each JVM has its own L1; requires event/version/TTL propagation.
18. Coalesces same-key loads within one provider/JVM; does not coalesce cluster-wide or cap many distinct queries.
19. High cardinality, one-offs, deep pages, huge payloads, personal/private scopes, ultra-fast-changing queries, cheap origins.
20. Entity/query hits/misses, distinct keys, bytes, origin QPS/latency, Redis p99, Caffeine GC/evictions, invalidation lag, stale versions, generation churn; golden key tests, price/category updates, INSERT/DELETE, rollback/event delay, r18/r19 race, Redis outage/eviction, multi-pod key isolation.

## Key Takeaways

An **entity identity cache** answers "what snapshot does this object ID hold?", whereas a **query-result cache** answers "which objects currently match this filter/sort/page, in what order, and with what metadata?" The two cannot be treated as one: **updating an identity entry does not fix query membership/order/count**, especially when prices, categories, inventory, permissions, or search indexes change. Query key design demands **canonicalization of filters, sorts, page/cursor, tenant, visibility, index revision, and schema**, never arbitrary raw URLs. Choosing between **full page snapshots, IDs + identity hydration, or lightweight projections** depends on latency, memory, and consistency SLAs; hydrating the newest entities still cannot rescue a wrong page ID list. Use **TTLs, domain events, dependency invalidation, or generation/versioned keys** to control freshness; guard against stale refills and out-of-order events, and never let control revisions regress. When combining **Spring Cache, Caffeine L1, and Redis L2**, keep proxy/auth boundaries clear, enforce per-tier TTLs and origin limiters, and monitor **separate entity/query hit rates, origin QPS, p95/p99, memory, and stale violations**. Good caching is not just fast: it preserves accurate result sets and strict data boundaries.
