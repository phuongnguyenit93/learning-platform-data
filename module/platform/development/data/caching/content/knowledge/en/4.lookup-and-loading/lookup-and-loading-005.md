# Single-Key Loading and Bulk Loading

## Learning Objectives

After this lesson, you will be able to:

- Describe **single-key lookup/loading** and **multi-key/bulk loading** flows when using cache-aside.
- Distinguish full cache hit, full miss, and **partial hit** within a multi-key request.
- Write an algorithm that queries the source only for **missing keys**, batches source queries, and returns results in the original input order.
- Distinguish **bulk loading**, **pipelining**, **prefetch**, and caching an entire list under a single key.
- Apply Caffeine, Redis, and Spring Cache while controlling batch limits, TTL, eviction, errors, consistency, and cache stampedes.
- Measure when bulk loading genuinely lowers latency and data source load.

## 1. What Does Cache Loading Do?

In the **DATA_CACHING** module, the purpose of caching is to lower latency and load on the database or source service while controlling **correctness, freshness, and capacity**. Cached data is typically populated via *lazy loading*: fetching from the source only when a request needs it and the key is absent or no longer valid.

A lookup has three main outcomes:

| State | Result in Cache | Typical Action |
| --- | --- | --- |
| **Hit** | Has a value valid per cache policy | Return cached copy; no need to call source |
| **Miss** | Key absent, expired, or evicted | Read source; if valid, insert result into cache |
| **Present but stale** | Entry has not hit TTL yet source changed | Apply freshness/invalidation contract; a hit does not prove the value is correct |

For a single key, a simple algorithm applies:

```text
readOne(key):
    cached = cache.get(key)
    if cached exists:
        return cached
    value = source.loadOne(key)
    if value is eligible for cache:
        cache.put(key, value, ttl)
    return value
```

For a list of 100 keys, repeating `readOne` 100 times without batching queries can cause a single request to trigger dozens of cache and source calls. That is why you need both **single-key loading** and **bulk loading** as distinct read-path design patterns.

## 2. Two Lookup Strategies: Single-Key and Bulk

### 2.1. Single-Key Loading

A request needs one object, e.g., `GET /products/42`:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Product API
    participant K as Cache
    participant D as Database
    C->>A: GET product 42
    A->>K: GET product:42
    alt Cache hit
        K-->>A: Product 42
    else Cache miss
        K-->>A: Not found
        A->>D: SELECT ... WHERE id = 42
        D-->>A: Product 42
        A->>K: PUT product:42
    end
    A-->>C: Product 42
```

**Pros:** easy to understand, simplifies per-key error handling, suitable for independent lookups or requests needing few keys. With local caches, per-key lookup cost is usually tiny.

**Limitations:** when one request needs many objects, each miss can trigger a separate database query. This is a variant of the **N+1 queries** problem. For instance, 40 missing products can produce 40 `SELECT ... WHERE id = ?` queries even when the source supports `WHERE id IN (...)`.

### 2.2. Bulk Loading

A request needs multiple products, e.g., `GET /products?ids=11,12,13,14,15`. Instead of loading everything from the source, the application looks up multiple keys and **loads only what is missing**:

```mermaid
flowchart TD
    A[Input ID list] --> B[Normalize, bound, deduplicate for lookup]
    B --> C[Read multiple keys from cache]
    C --> D{Any missed keys?}
    D -->|No| H[Assemble and return results in input order]
    D -->|Yes| E[Batch-read source for missed keys]
    E --> F[Validate results, populate valid values]
    F --> H
```

Suppose the request needs `[11, 12, 13, 14, 15]` and the cache already has `[11, 13, 15]`:

| Key Set | Values | Action |
| --- | --- | --- |
| Input request | 11, 12, 13, 14, 15 | Preserve original order to build response |
| Cache hits | 11, 13, 15 | Use existing values |
| Cache misses | 12, 14 | Combine into one source read |
| Source result | 12, 14 (if truly present) | Populate cache per individual key |
| Response | 11, 12, 13, 14, 15 | Merge according to output contract |

**Bulk loading does not mean always reloading the whole list.** If 80% of keys are already cached, querying the source for 100% wastes resources and increases the risk of overwriting newer cached copies.

### 2.3. Quick Comparison

| Criterion | Single-Key Loading | Bulk Loading |
| --- | --- | --- |
| Request unit | One key | Multiple keys |
| Cache hit/miss | Per single key | Per individual key, supports partial hits |
| Source read on miss | One call per key if using a naive loop | Can run one query for many missed keys |
| Input order | Less relevant | Must restore input order and duplicate keys |
| Errors / not found | Handled per key | Can be partially successful and partially not found |
| Risks | N+1 when invoked repeatedly | Oversized batches, waiting on slowest item, memory or source overload |
| Best suited for | Single object details, isolated lookups | Product lists, profiles by multiple IDs, reference lookups |

## 3. Closely Related Yet Distinct Concepts

| Concept | Practical Meaning |
| --- | --- |
| **Bulk lookup** | Reading multiple keys from cache in one logical operation, e.g., Redis `MGET` or Caffeine `getAllPresent`. |
| **Bulk source loading** | Source has an API/query fetching multiple objects, e.g., `SELECT ... WHERE id IN (...)`. |
| **Batching** | Grouping small requests into a batch; formed either from one request or a time window. |
| **Pipelining** | Sending multiple commands to the cache without waiting for each reply, reducing network round trips; each command remains separate. |
| **Prefetch/warm-up** | Proactively loading data before requests arrive, based on predictions or known key lists. |
| **Caching a whole list** | Storing `[11,12,13]` under a single key like `list:11,12,13`; distinct from storing each product under its own key. |

Specifically, **Redis MGET** can reduce round trips to Redis, yet it does not automatically reduce database queries: missed keys must still be combined into a single source query. Conversely, an application can pipeline multiple `GET` commands and then execute one source query. Measure both cache calls and database queries.

Caching an entire list under a single key makes sense only when the exact list is requested repeatedly almost verbatim. For arbitrary ID sets, varying orders or combinations generate endless keys and complicate invalidation. Caching individual entities improves reuse across requests, at the cost of merging results and handling partial hits.

## 4. Designing a Correct Bulk-Loading Algorithm

A solid workflow handles **duplicate keys, ordering, missing records, errors, and batch limits**. Recommended steps:

1. **Validate input:** authorize tenant/read permissions, reject invalid IDs, cap maximum IDs per request (e.g., 200 IDs, depending on SLA).
2. **Keep the original list:** the response may need original ordering and duplicate occurrences preserved.
3. **Deduplicate only for lookup:** `[2, 2, 5, 7]` needs cache/source lookups for 3 keys, while output still has 4 positions if the API promises that.
4. **Bulk cache lookup:** output is a key-to-value map; never assume every key is present.
5. **Compute misses:** take the set difference between requested keys and actual hits.
6. **Batch source queries:** send **only the missed keys**, splitting into sub-batches if exceeding driver, database, or source service limits.
7. **Classify results:** found records can be put into cache; non-existent keys must be handled explicitly without fabricating fake values.
8. **Assemble response:** restore original input order; distinguish non-existent IDs from network/source errors.
9. **Measure and bound contention:** monitor hit ratio, misses, batch sizes, and source read counts.

### Java Example with Caffeine: Coalescing Misses into One Source Read

The following code illustrates **cache-aside** for a multi-product request within one tenant. Assume `ProductRepository.findByTenantAndIds` returns permitted `ProductView`s for the tenant without guaranteeing order. Caller authentication occurs at the API layer before invoking the service.

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.util.*;

record ProductKey(String tenantId, long productId) {}
record ProductView(long id, String name) {}

interface ProductRepository {
    List<ProductView> findByTenantAndIds(
        String tenantId, Collection<Long> ids
    );
}

final class ProductLookupService {
    private final Cache<ProductKey, ProductView> cache;
    private final ProductRepository repository;

    ProductLookupService(
            Cache<ProductKey, ProductView> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    // Each output element corresponds to one input ID;
    // Optional.empty() means not found at source.
    List<Optional<ProductView>> findMany(
            String tenantId, List<Long> ids) {
        if (tenantId == null || tenantId.isBlank()
                || ids == null || ids.size() > 200
                || ids.contains(null)) {
            throw new IllegalArgumentException("Invalid lookup request");
        }
        if (ids.isEmpty()) {
            return List.of();
        }

        List<ProductKey> requested = ids.stream()
            .map(id -> new ProductKey(tenantId, id))
            .toList();
        Set<ProductKey> unique = new LinkedHashSet<>(requested);

        // Hits: only keys currently present in cache.
        Map<ProductKey, ProductView> found =
            new HashMap<>(cache.getAllPresent(unique));

        List<Long> missingIds = unique.stream()
            .filter(key -> !found.containsKey(key))
            .map(ProductKey::productId)
            .toList();

        if (!missingIds.isEmpty()) {
            // Single source query for the missed portion of the request.
            List<ProductView> rows =
                repository.findByTenantAndIds(tenantId, missingIds);

            Map<ProductKey, ProductView> loaded = new HashMap<>();
            Set<Long> requestedMissing = new HashSet<>(missingIds);
            for (ProductView row : rows) {
                if (!requestedMissing.contains(row.id())) {
                    throw new IllegalStateException("Unexpected source row");
                }
                loaded.put(new ProductKey(tenantId, row.id()), row);
            }

            cache.putAll(loaded);
            found.putAll(loaded);
        }

        // Restore input ordering and duplicate IDs.
        return requested.stream()
            .map(key -> Optional.ofNullable(found.get(key)))
            .toList();
    }
}
```

In this example:

- `getAllPresent` **only reads existing entries** and never queries the database itself.
- Only missing IDs are sent to `findByTenantAndIds`.
- Source results are mapped by ID because `SELECT ... IN (...)` **does not guarantee order** matching input.
- `Optional.empty()` represents "not found", yet **must not swallow source errors**. If the repository times out or fails, the error must be handled per the API contract.
- `cache.putAll` inserts only found entries, so IDs absent from the database may be looked up again on the next request.
- This pattern targets **small bounded batches**. A request for several thousand IDs needs chunking or a different retrieval protocol.

**Concurrency limitation:** the sequence `getAllPresent → loadMany → putAll` above is **not atomic with respect to other requests**. Two concurrent requests can both query a missing ID; a request reading an older value can also write to the cache after an update flow invalidated it. For keys needing stronger guarantees, add single-flight/lock coordination, version checks with conditional writes, or verify directly at the source for business decisions.

## 5. Caffeine: Choosing Single-Key vs. Multi-Key Loading APIs

Caffeine is an in-JVM-memory cache, suited for fast lookups where network latency to the cache must be near zero. Key APIs:

| Caffeine API | Behavior |
| --- | --- |
| `Cache.getIfPresent(key)` | Reads key only if present; does not load |
| `Cache.get(key, mappingFunction)` | Retrieves key or computes to load on miss; Caffeine prevents duplicate concurrent computations for **the same key** in standard cases |
| `Cache.getAllPresent(keys)` | Returns a map of present keys **without hitting the source** |
| `Cache.putAll(map)` | Inserts multiple loaded entries into the cache |
| `LoadingCache.get(key)` | Loads one key via `CacheLoader.load` on miss |
| `LoadingCache.getAll(keys)` | If loader supports `loadAll`, can load missed keys in a batch |

### Using CacheLoader with Batch Loading Support

When all keys belong to **one tenant fixed to this cache's scope**, a loader can be illustrated as:

```java
LoadingCache<Long, ProductView> productCache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .build(new CacheLoader<Long, ProductView>() {
            @Override
            public ProductView load(Long id) {
                return repository.findOne(id).orElse(null);
            }

            @Override
            public Map<? extends Long, ? extends ProductView> loadAll(
                    Set<? extends Long> ids) {
                return repository.findAll(ids).stream()
                    .collect(Collectors.toMap(
                        ProductView::id,
                        Function.identity()));
            }
        });

Map<Long, ProductView> result = productCache.getAll(List.of(11L, 12L, 13L));
```

The snippet assumes Caffeine imports, `CacheLoader`, `LoadingCache`, `Duration`, `List`, `Map`, `Set`, `Collectors`, `Function`, and a matching repository API. It **only illustrates loader logic**; in multi-tenant systems, **never use a bare ID as the key** if the same ID can hold different data across tenants. Use keys including tenant and batch per tenant at the source layer.

Things to check when designing a loader:

- If you define only `load(key)` **without overriding `loadAll(keys)`**, do not assume `getAll` equals one SQL query. Caffeine may have to load missing keys individually.
- `loadAll` can return a map **omitting non-existent keys**; the application must define how missing results are represented.
- Loaders can throw exceptions on source failures; **an exception does not equal "ID does not exist"**.
- Cap the size of lists passed to `getAll`; still configure `maximumSize` or `maximumWeight`, TTL, and monitor stats.
- Under concurrent requests, a bulk loader does not create a shared transaction across all keys, nor guarantee all values come from the same database snapshot.

For complex batch-loading needs, `Cache.getAllPresent + repository.findMany + Cache.putAll` has the advantage of separating every step cleanly. Conversely, `LoadingCache.getAll` is convenient when batch logic fits neatly inside `CacheLoader`.

## 6. Redis: MGET, Pipelining, and Per-Key TTL

When multiple instances must share a cache, Redis cuts duplicate local copies and simplifies invalidation scope. For string values, Redis provides `MGET`:

```redis
MGET product:v2:t9:11 product:v2:t9:12 product:v2:t9:13
```

The result contains one element for **each key in requested order**; missing keys appear as `nil`. The application zips returned elements with original keys and determines the misses.

Example:

```text
MGET [key11, key12, key13]
  -> [value11, nil, value13]
missing = [key12]
source.findMany([12]) -> value12
SET key12 value12 EX 120
response = [value11, value12, value13]
```

**Important distinctions:**

1. `MGET` reads multiple string keys in **one Redis command**, yet does not batch database queries for misses if the application loops over keys calling the source one by one.
2. `MSET` writes multiple keys without **setting individual TTLs per entry**. To give each entry a TTL, pipeline multiple `SET key value EX seconds` commands or use client TTL-aware batch writes.
3. **Pipelining** reduces round-trip latency when sending multiple commands. It **does not make those commands an atomic transaction** and does not resolve races with other writers.
4. In **Redis Cluster**, multi-key commands like `MGET` require keys to belong to the same hash slot. Keys across slots can raise `CROSSSLOT`; client libraries may split requests by node/slot if supported. Do not assume every `MGET` executes as one cluster-wide command.
5. Using hash tags to force all keys into one slot satisfies multi-key commands yet **can create hot shards** if too many keys cluster together. Decide based on actual traffic distribution.
6. Never send an unbounded list to `MGET`: request/response sizes, CPU, and serialization costs can spike latency for other clients.

With Redis, batches may need sharding or chunking by key count or byte thresholds. Thresholds like 100–500 keys/batch are only **starting points for testing**, not fixed rules. Measure p95/p99 payloads and processing times before locking in limits.

## 7. Spring Cache: A Method Taking a List Is Not Automatically a Bulk Loader

In Spring, `@Cacheable` by default caches **the return value of one method invocation** under a key derived from the method and its arguments. Example:

```java
@Cacheable(cacheNames = "productById",
           key = "#tenantId + ':' + #id")
public ProductView getOne(String tenantId, Long id) {
    return productRepository.findOne(tenantId, id);
}
```

This method serves single-object lookups. If you create `getMany(List<Long> ids)` and annotate it with `@Cacheable`, Spring caches **the entire returned list under one call key**, instead of splitting it into separate `productById` entries:

```java
// Illustrating caching the entire input set as one entry:
@Cacheable(cacheNames = "productList", key = "#tenantId + ':' + #ids")
public List<ProductView> getMany(String tenantId, List<Long> ids) {
    return repository.findMany(tenantId, ids);
}
```

With that approach, `[11,12]` and `[12,11]` become two distinct keys; updating product 11 can affect countless cached lists. If the intent is **one entry per product**, build a dedicated batch path using provider APIs (Caffeine `getAllPresent/putAll`, Redis `MGET`/pipeline) or a multi-key abstraction, then batch misses at the repository.

Calling `getOne` in a loop does not turn into a single source query. Furthermore, Spring proxy-based cache annotations suffer from **self-invocation** limits: internal calls between methods in the same bean can bypass cache advice. Always inspect actual call paths rather than relying on annotation names.

Spring Cache does not determine all TTL, eviction, and max-entry policies itself; those depend on `CacheManager` and the provider. Ensure keys built by batch and single-key paths share **the same namespace, schema, tenant context, and serialization** when accessing the same entry set.

## 8. Designing Source Batches: More Than Just Grouping Network Requests

Batch cache misses pay off only when the source system supports true bulk loading, such as:

```sql
SELECT id, name, price
FROM product
WHERE tenant_id = :tenantId
  AND id IN (:missingIds);
```

This syntax illustrates repository parameter binding; always pass parameter lists properly instead of concatenating SQL strings from input. Sources may limit parameter counts, query sizes, or result bandwidth. For large inputs, chunk batches and bound concurrent queries, preferring a stable ordering for easier tracing.

Suppose a request asks for 1,200 IDs while the empirical limit is 200 IDs per query:

```text
input: 1,200 IDs
unique: 1,050 IDs
cache hits: 650 IDs
misses: 400 IDs
source query batches: [200, 200]
```

The application executes **2 source queries**, not 1,200, while still handling non-existent IDs. However, those 2 batches may need sequential or bounded-concurrency execution matching source capacity; firing thousands of parallel queries can destabilize the database.

When a batch query contains one unusually slow ID, the entire batch can wait up to the timeout. **Composite request latency** is often governed by the slowest element. Thus larger batches are not always faster: balance round trips, payload size, connection usage, and tail latency.

### Define Missing Results and Partial Errors

| Case | Meaning | Handling |
| --- | --- | --- |
| Key absent from cache | Cache miss | Try source |
| Source confirms ID does not exist | Data not found | Per API: `404`, `Optional.empty`, or defined `null` slot |
| Transient source error/timeout | Cannot confirm value | Return proper error or conditional fallback; **do not pretend "does not exist"** |
| Some IDs unauthorized | Authorization issue | Block or filter per contract; never leak data from another tenant |
| Batch retrieves part before failing | Incomplete result | Choose explicit all-or-nothing or declared partial response policy |

**Negative caching:** if a non-existent ID is queried repeatedly, you can store a "NOT_FOUND" sentinel with a shorter TTL than normal entries, while distinguishing it from source errors. Cap negative entries so bots sending random IDs cannot bloat cardinality and evict useful data.

## 9. Consistency When Loading Multiple Keys

Even when batch lookups reduce query counts, data read at different times may **not belong to the same business snapshot**.

Suppose a request needs prices 11 and 12:

1. Price 11 has been in Redis since T0.
2. Pricing updates both 11 and 12 inside one transaction at T1.
3. The request reads Redis at T2: price 11 hits the old value, price 12 misses and loads the new value.
4. The response returns a **mixed-version set**.

If this is an informational screen whose contract allows short-term staleness, it can be acceptable. If used for **order checkout**, verify at the source with appropriate transactional guarantees. Bulk loading alone does not provide snapshot consistency.

Another race:

| Time | Load Request R | Writer W |
| --- | --- | --- |
| T1 | Cache miss, reads source `version=3` | — |
| T2 | R has not put to cache yet | Commits `version=4` |
| T3 | — | Successfully invalidates key |
| T4 | R puts `version=3` into cache | — |

Bulk loading can also write stale values back after invalidation. Control options include:

- Using **source versions** and conditional cache writes safe under concurrency.
- Using TTL as a safety net alongside post-commit invalidation, accepting a staleness window.
- Bypassing cache or verifying versions/values at the source when business decisions disallow staleness.
- Accounting for reading from a **lagging replica**: the cache can reload an older copy even after the primary committed.

In multi-instance deployments with **local Caffeine + Redis**, populating each tier must follow identical key definitions and freshness policies; deleting from Redis does not automatically delete Caffeine across every process.

## 10. Bulk Loading and Cache Stampedes

A cache stampede occurs when many requests see cache misses and hit the source simultaneously to load hot keys. Bulk loading lowers **queries per request**, yet does not necessarily lower **concurrent requests** loading the same key.

For example, 500 requests simultaneously need 20 products whose TTL just expired. Even if each issues one `IN (...)` SQL query, the database still receives **500 concurrent batch queries**, though better than up to 10,000 single-key queries. Extra coordination is needed:

- **Per-key or key-group single-flight:** concurrent requests await an active load task; in batch flows, handle overlapping key sets without excessive duplicate loading.
- **Concurrency/queue limits:** use semaphores, connection pools, and timeouts to cap concurrent batch source queries.
- **TTL jitter:** stagger expiration times of hot entries to prevent synchronized miss waves.
- **Selective refresh-ahead/prefetch:** refresh hot keys before TTL expiry if the source tolerates the load and the contract permits it.
- **Controlled stale-while-revalidate:** return stale copies during refresh only when the business tolerates staleness.
- **Circuit breaker/fallback:** stop retry storms when the source is overloaded; source failures must not be cached as "not found".

**Caffeine's `Cache.get(key, mappingFunction)`** coordinates same-key computations in many cases; however, a manual `getAllPresent → repository → putAll` flow does not provide that coordination for parallel requests. With distributed Redis, per-process single-flight still allows other instances to load concurrently; depending on requirements, add distributed coordination, timeouts, and fencing/version mechanisms.

## 11. When to Prefer Single-Key vs. Bulk Loading?

| Context | Recommended Starting Design | Rationale |
| --- | --- | --- |
| Single-product detail endpoint | Single-key lookup | Fewer moving parts, easy latency reduction |
| Endpoint listing 20–100 IDs | Multi-key cache lookup then bulk load misses | Leverages partial hits, avoids N+1 at source |
| Search query with complex filters | Cache search results by canonical query or cache referenced entities | Balances cardinality vs. response assembly cost |
| Frequently read, rarely changing reference data | Bounded prefetch or bulk warm-up | Avoids initial misses if dataset fits memory |
| Single batch of tens of thousands of IDs | Chunking, pagination/streaming, and backpressure | Prevents timeouts, huge payloads, and source overload |
| Price used at checkout | Read/verify authoritative source at decision time | Transactional consistency cannot be inferred from hits or bulk loads |

No single batch size is universally optimal. Tune based on network latency to cache/source, value size, SQL limits, hit ratio, contention, CPU, RAM, and freshness demands. Test on production-like data rather than comparing code alone.

## 12. Measuring Bulk Loading Effectiveness in Numbers

Suppose an endpoint requests 40 products, average per-key hit rate is 75%, and a typical request sees 10 misses:

| Implementation | Cache Lookups | Source Queries in Example Request |
| --- | --- | --- |
| Loop 40 `cache.get` calls and load each miss individually | 40 logical lookups (potentially 40 round trips with unpipelined Redis) | 10 `SELECT id = ?` queries |
| `MGET` or pipeline + read source per missed ID | Reduces Redis network round trips | Still 10 `SELECT id = ?` queries |
| `MGET` or `getAllPresent` + `SELECT ... IN (10 IDs)` | Multi-key lookup in one logical operation | 1 bulk source query |

With local Caffeine, 40 memory lookups are already cheap; **the major win often comes from cutting source queries**. With remote Redis, cutting Redis round trips matters too. Still, 1 SQL query for 10 IDs reads more rows and can take longer than 1 single-ID query; compare **total time, total load, and p95/p99**, not just SQL query counts.

### Minimum Metric Set

| Metric | Why Needed |
| --- | --- |
| `requested_keys_per_request` / `unique_keys_per_request` | Detects duplicate inputs or oversized batches |
| `cache_hits_per_batch` / `cache_misses_per_batch` | Measures partial hits, not only aggregate hit ratio |
| `source_batch_size` / `source_queries_per_request` | Confirms N+1 elimination |
| `cache_lookup_latency` / `source_load_latency` / API p95-p99 | Separates lookup cost from source loading |
| `bulk_load_errors` / `source_timeouts` | Spots batch failures and source pressure |
| `cache_evictions` / `value_bytes` / `memory_used` | Are batches overfilling cache or causing evictions? |
| `stale_response_rate` / `invalidation_lag` | Speed optimizations must not sacrifice correctness and freshness |

A batch of 100 keys with only 2 misses shows healthy cache effectiveness. Conversely, if most batches have 100 unique misses never read again, populating all 100 entries wastes capacity for little hit return. Consider an **admission policy** or skipping low-reuse queries.

## 13. Testing Error-Prone Scenarios

1. **Full hit:** 20/20 keys cached → zero source calls; complete ordered result.
2. **Full miss:** 20/20 keys missing → source queried in bounded batches; only valid records cached.
3. **Partial hit:** 12 hits, 8 misses → source receives only the 8 keys, never re-reading the 12 hits.
4. **Duplicate keys:** request `[7, 7, 9]` → 2 keys looked up, yet response matches the 3-slot contract.
5. **Non-existent ID:** source lacks 9 → does not corrupt 7's result; missing handled differently from source error.
6. **Different tenants:** same `productId` across tenants → keys and source queries never mix data.
7. **Oversized input:** 10,000 IDs → rejected or chunked/paginated within bounds, never sent raw straight into Redis and SQL.
8. **Mid-batch source failure:** never store incomplete responses as successes; avoid caching errors as not-found.
9. **Concurrent update:** source commits new version while old batch loads → verify stale, invalidation, and versioning behavior.
10. **Concurrent multi-request misses:** measure actual source queries and effects of single-flight and concurrency limits.
11. **Redis Cluster:** keys span multiple hash slots → verify how the client handles multi-key ops rather than assuming one cross-shard `MGET`.
12. **Oversized values / synchronized TTLs:** ensure batches do not trigger memory spikes, evictions, or timeouts.

## 14. Practice Exercise

An API returns details for 60 products given an ID list. Redis currently caches 36 keys; the database holds 21 of the 24 missing keys, while 3 IDs genuinely do not exist. A single-item DB call costs roughly 4 ms fixed overhead plus row processing; a batch query pays the same fixed overhead plus scanning the larger result set.

**Tasks:**

1. Sketch both the single-key lookup flow and bulk lookup flow; mark hit counts, miss counts, found-at-source counts, and not-found counts.
2. Calculate source query counts loading misses one by one versus one `SELECT ... IN (...)` for 24 keys. Explain why fewer queries alone does not prove p99 is strictly faster.
3. Write pseudocode preserving input ID order, including duplicates.
4. Propose handling for the 3 non-existent IDs: skip caching or short-TTL negative caching? Explain how to prevent random requests from generating excessive negative keys.
5. Add a scenario where 200 requests hit simultaneously right after TTL expiry; propose concurrency limits and one metric to verify.
6. Suppose the request scales to 5,000 IDs averaging 3 KiB per value; propose a chunking and payload-bounding policy. Never treat a batch size number as pre-validated without measuring.

**Quantitative Answer Hint:** 36 hits, 24 misses, 21 records loaded from source, 3 non-existent IDs. Loading each miss individually causes up to 24 source queries; bulk loading can reduce this to 1 query if the source and parameter limits permit. Round trips drop, yet actual latency still depends on result size and database capacity.

## 15. Project Adoption Checklist

- [ ] Distinguished single-key, multi-key, whole-list caching, and prefetching.
- [ ] Keys include full tenant/context; bulk and single-key paths share identical key formats.
- [ ] Bounded key count, byte size, and concurrent source queries.
- [ ] Deduplicated for lookups while returning exact ordering, element count, or API-defined deduplication rules.
- [ ] Only missed keys are fetched from the source; source genuinely supports batch queries.
- [ ] Distinguished missing keys, source errors, and unauthorized data.
- [ ] Configured appropriate negative caching, TTL, eviction, and admission policies.
- [ ] Did not assume Spring `@Cacheable` on a `List` populates per-entry cache items.
- [ ] With Redis, accounted for MGET, pipelining, per-key TTL, and Cluster hash slots.
- [ ] With Caffeine, understood the difference between `getAllPresent` and `LoadingCache.getAll`.
- [ ] Handled concurrent miss contention, invalidation races, and lagging read sources.
- [ ] Measured source queries/request, batch sizes, p95/p99, miss rate, memory, and staleness.

## Conclusion

Single-key loading is straightforward and fits independent reads; bulk loading shines when a single request needs many keys and the source can load multiple records at once. Good batch design **reads the cache first, loads only missing keys, preserves result semantics, and bounds load**, while governing TTL, capacity, cache stampedes, and consistency. Caffeine, Redis, and Spring Cache offer different primitives for the lookup path, yet effectiveness must be proven through latency, source query counts, and correctness of returned data.
