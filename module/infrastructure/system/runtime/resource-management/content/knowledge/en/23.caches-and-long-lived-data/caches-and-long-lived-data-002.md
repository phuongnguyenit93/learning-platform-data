# Bounding Caches by Entry Count and Data Weight

## 1. Why Does a Cache Need Both Entry Count and Weight Limits?

Caches keep data in memory to reduce latency, avoid repeated queries, and lower load on databases or downstream services. However, cached data usually outlives a single request. Without bounds, a cache can hold an object graph that grows with every distinct key ever accessed and gradually consume heap or native memory.

Limiting entry count alone is not enough. A cache with 10,000 small entries may use only a few megabytes, whereas 10,000 entries containing JSON, thumbnails, or large lists can occupy gigabytes. Conversely, limiting total weight alone can allow too many tiny entries, increasing object headers, hash table metadata, keys, nodes, listeners, and GC overhead.

A well-budgeted cache must consider at least two dimensions:

- **Entry count:** the number of keys/values held by the cache.
- **Weight:** the estimated weight of each entry, typically in bytes or a unit approximating memory cost.

You also need limits on retention time, maximum size of a single entry, concurrent loads, and budgets per tenant or data group. These limits address different risks; TTL does not replace size bounds, and size bounds do not replace admission control.

## 2. Caches Retain Object Graphs, Not Just Visible Payloads

When caching an object, the JVM retains that object and every object reachable through strong references in its object graph. The actual weight may include:

- Key and value objects.
- String backing storage, byte arrays, and primitive arrays.
- Collections, maps, list nodes, and inner elements.
- Object wrappers, references, headers, and alignment.
- Internal cache structures: hash tables, nodes, queues, and policy metadata.
- Shared objects referenced by multiple entries.

For example, a value containing a `List<Product>` of 500 products. Counting one entry as a single object or counting only the raw JSON size underestimates retained heap. Conversely, if many entries reference the same large immutable dictionary, adding the entire dictionary to every entry double-counts it.

### 2.1. Shallow size vs. retained size

- **Shallow size** is the direct size of a single object, excluding objects it references.
- **Retained size** is the amount of memory that could be freed if that object and the objects kept alive solely by it were no longer reachable.

Retained size depends on the entire reference graph and can change when objects are shared across caches, requests, and other components. Therefore, there is no simple addition from `object.getClass()` or field counts to compute an entry's exact memory.

In operations, caches typically use an **estimated weight** to enforce a consistent budget. Treat weight as an application-defined admission/eviction unit, not exact JVM-measured bytes.

## 3. Bounding by Entry Count (`maximumSize`)

Entry count limits are appropriate when:

- Values are relatively uniform in size.
- Key cardinality is the primary risk.
- An easy-to-understand limit with low estimation overhead is needed.
- Per-entry metadata memory is a significant portion.

For example, caching country code lookups or small configurations can use an entry count limit. If every entry is roughly comparable in size, entry count is a useful enough proxy for memory.

However, `maximumSize=10_000` does not mean the cache uses a fixed number of bytes. When values change from 1 KiB to 2 MiB, the same entry count can cause memory usage to grow massively.

## 4. Bounding by Weight (`maximumWeight`)

For variable-sized data, assign a weight to each entry and bound total weight. Weight can be based on:

- Byte count of serialized or encoded payloads.
- Backing array/buffer capacity.
- Child element count multiplied by a measured factor.
- Estimated object graph plus average overhead.
- A custom cost unit reflecting memory or load cost.

For example: a thumbnail cache can compute weight as `width × height × bytesPerPixel`; a JSON response cache can use the payload byte length plus estimated overhead for parsed objects.

Do not use a single formula for every value type. Caches holding multiple data types should use type-specific estimators or be split into separate caches so weight remains meaningful.

## 5. Using Caffeine with `maximumSize` or `maximumWeight`

Caffeine is a Java caching library supporting limits by entry count or weight. Example of a cache with small, relatively uniform values:

```java
Cache<String, Country> countries = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterAccess(Duration.ofMinutes(30))
        .recordStats()
        .build();
```

For differently sized values, use `maximumWeight` and a `Weigher`:

```java
Cache<String, ImageData> thumbnails = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ImageData value) ->
                estimateImageWeight(value))
        .expireAfterAccess(Duration.ofMinutes(10))
        .recordStats()
        .build();
```

In this example, weight is calculated in estimated bytes and the cache aims to keep total weight within roughly 64 MiB per Caffeine's policy. This is not a guarantee that exact retained heap size is always at or below 64 MiB; cache metadata, shared objects, temporary allocations, and memory outside the cache still consume memory.

`maximumSize` and `maximumWeight` are mutually exclusive bounding modes in the Caffeine builder; do not configure both simultaneously on the same cache. If two independent bounds are needed, design a multi-dimensional admission/policy layer or choose a weight with a minimum floor per entry to reflect both slot cost and payload.

### 5.1. Weighers must be fast and deterministic

`Weigher<K,V>` is invoked when an entry is added or updated. This function should:

- Compute quickly and never block.
- Never call databases, HTTP services, or read files.
- Never mutate the value or cache state.
- Return a non-negative weight per the library contract.
- Use the same unit for all entries in the cache.
- Not depend on mutable state that can change without re-writing to the cache.

In Caffeine, `Weigher` returns `int`, while `maximumWeight` accepts `long`. An entry whose weight exceeds the `int` range must be rejected or handled by a suitable cache/storage mechanism; never silently cast and overflow the weight.

## 6. Estimating Weight by Data Type

Weight should include both the payload and estimated overhead. Example:

```java
static int estimateImageWeight(ImageData image) {
    long pixels = (long) image.width() * image.height();
    long pixelBytes = pixels * image.bytesPerPixel();
    long metadataBytes = 256; // Estimate for object/metadata.
    long total = pixelBytes + metadataBytes;

    if (total > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Image is too large for this cache");
    }
    return (int) Math.max(1L, total);
}
```

This is just an example estimator. If `ImageData` retains both encoded bytes, a decoded pixel array, and object metadata, all actually retained regions must be counted; do not add `width × height × bytesPerPixel` if the value only holds compressed bytes. Conversely, if the decoder creates an additional pixel array, counting only encoded size underestimates it.

Other examples:

| Value type | Potential estimation approach | Estimation risks |
|---|---|---|
| `byte[]` | `array.length` plus object overhead | Excludes wrappers and cache nodes |
| `String` | Estimated backing storage bytes per JDK/encoding | Compact Strings, coder, and object layout vary by runtime |
| Parsed JSON | Payload bytes plus factor measured from heap profiling | Object graph can be multiples larger than raw payload |
| Lists | Element count × average retained cost | Elements may share objects or vary in size |
| Images | Pixel count × bytes per pixel, plus encoded/metadata if also retained | May retain both compressed and decoded data simultaneously |
| Buffers | `capacity()` or allocator charge | `remaining()` is not backing memory |
| Query results | Row count × average row/object cost | Rows may contain blobs or nested collections |

Measure with a heap profiler/JOL or heap dump on representative data to calibrate estimators. You do not need exact retained size per entry on the hot request path; typically use representative samples and conservative multipliers.

## 7. Combining Count and Weight When Two Limits Are Needed

If a cache needs both entry count and total memory limits, there are several options:

1. Use a cache that natively supports both limits.
2. Use a weighted cache with a minimum weight per entry so total weight reflects both payload and caps cardinality.
3. Split data into multiple caches with separate policies and budgets.
4. Use a multi-dimensional admission controller wrapping the cache, synchronized across all insert, update, eviction, and invalidation paths.

Do not simply add an `AtomicInteger` incremented on put and decremented in an eviction listener without handling races. Entries can be replaced, evicted asynchronously, or invalidated concurrently; a separate counter can drift from actual entry count.

### 7.1. Combining via minimum weight

Suppose the memory budget is `M` bytes and the desired maximum entry count is `N`. Set a minimum weight per entry:

\[
W_{min} = \left\lceil \frac{M}{N} \right\rceil
\]

Each entry is charged:

\[
W_i = \max(EstimatedBytes_i, W_{min})
\]

If total weight does not exceed `M`, total estimated bytes also do not exceed `M`; simultaneously, entry count cannot exceed `N` because each entry consumes at least `W_min`. This protects both dimensions, though it can use memory less efficiently when many entries are tiny because every entry is charged at least one slot charge.

This encodes two limits into a single weighted budget rather than two independent metrics. If exact count limits and maximum memory utilization are required, use a cache/policy supporting two dimensions or a thoroughly tested admission controller.

## 8. Do Not Confuse TTL with a Memory Bound

TTL (`expireAfterWrite`, `expireAfterAccess`) limits entry age or idle time. It does not place a bound on total memory.

For example, a cache with a 1-hour TTL can receive millions of keys in the first 10 minutes and hold them until expiration. If data arrives quickly, the cache can still exhaust the heap before TTL takes effect.

Different mechanisms:

| Mechanism | Controls | Does not guarantee |
|---|---|---|
| Maximum size | Entry count | Actual total bytes |
| Maximum weight | Estimated total weight | Exact retained heap |
| Expire after write | Age since write | Maximum memory |
| Expire after access | Time without access | Maximum cardinality under continuous traffic |
| Weak/soft references | Object retention subject to GC/reference strength | Deterministic and stable memory budget |
| Manual invalidate | Removing entries on business events | Automatic bounding under continuous new keys |

A production cache usually combines size/weight bounds with expiration to both control capacity and limit stale data.

## 9. Eviction and Admission Are Two Different Decisions

When a cache is full, **eviction** selects existing entries to remove. **Admission** decides whether a new entry should be placed into the cache at all.

If a key is read only once during a large batch scan, admitting everything into the cache can push hot data out. An admission policy can reject entries unlikely to be reused. Caffeine uses a combined admission/eviction policy to reduce cache pollution across many workloads.

Eviction is not a business error if the cache is a regenerable copy from a source of truth. Callers must tolerate cache misses and reload data. Do not use cache eviction to delete durable data or replace database transactions.

## 10. Oversized Entries Need Their Own Policy

A single entry can consume nearly the entire cache budget. Before inserting, compare estimated weight against the limit:

- Reject caching oversized entries while still returning the result to the caller.
- Cache only metadata/summaries instead of full payloads.
- Store large payloads in object storage/disk and cache small references.
- Use a separate cache with its own quota for large-data classes.
- Chunk data if frequently accessed partially.

Do not let a single 200 MiB response take over most of the cache just because it was accessed once. A cache should only hold data whose retention cost is lower than the reuse benefit.

## 11. Mutating Values Can Cause Incorrect Weights

Weighers are typically evaluated when an entry is added or updated. If a mutable value changes after the cache stores it, the cache does not automatically know the new weight.

Example:

```java
MutableDocument document = new MutableDocument();
cache.put("doc-1", document); // Weight is computed at put time.

document.addLargeSection(section); // Cache does not automatically recompute weight.
```

The cache may retain a much larger object than its recorded weight. Safe practices:

- Prefer immutable values.
- Create a new value and `put()` it again to recompute weight.
- If in-place mutation is necessary, have a mechanism to update weight synchronously with cache policy.
- Do not let multiple threads mutate cached values without clear ownership/locking.

Immutable values also prevent one request from modifying data that another request is reading from the cache.

## 12. Keys Also Consume Memory

Caches often focus on weighing values and forget keys. However, keys can be long Strings, composite keys, objects with many fields, or tenant-specific metadata.

Weight estimators should account for keys if key sizes vary significantly. Also bound key-space cardinality: caching by arbitrary URLs, query strings, user IDs, or request IDs can create huge numbers of keys with zero reuse.

Canonicalize keys to avoid multiple representations of the same data, such as URLs with irrelevant query parameters, casing, or whitespace. However, canonicalization must respect business semantics and never merge two distinct resources.

## 13. Per-Tenant Caches and Resource Fairness

A shared cache can have most of its capacity consumed by a single high-traffic tenant. If isolation is needed, you can:

- Separate caches by tenant tier or workload class.
- Reserve minimum quotas for critical groups.
- Set per-tenant maximum entries/weight.
- Use an admission policy accounting for tenant and access frequency.
- Limit the number of tenant caches created to avoid an unbounded cache-of-caches.

Separate per-tenant caches carry metadata overhead and can create many small, inefficient pools. If tenant cardinality is very high, using a shared cache with key namespacing and bounded admission budgets is usually easier to manage.

## 14. Cache Loading and Cache Stampedes

When many requests miss an expensive key simultaneously, they may all fetch data from the database or HTTP service at once. This is a cache stampede. It both spikes downstream load and increases temporary tasks, responses, and buffers.

Mitigations:

- Use a loading cache or per-key single-flight to coalesce concurrent loads.
- Limit running loads and waiters.
- Set timeouts/deadlines on loaders.
- Do not hold cache locks during long network calls unless the library is designed for it.
- Use stale-while-revalidate when business rules allow.
- Use jitter on refresh/expiration to prevent keys from expiring together.
- Limit negative caching so transient errors are not retained too long.

Per-key single-flight does not replace global concurrency limits: many different keys can still miss simultaneously. Loader admission control is needed at the cache/downstream level.

## 15. Cache Refresh and Data Currently in Use

Eviction from a cache does not mean the object immediately disappears from the heap. A request may still hold a reference to an evicted value; the object can only be GC'd when no strong references remain.

This is normal and must be factored into peak memory. Cache weight describes the data the cache manages, but does not necessarily include every copy currently being used by requests after retrieval.

If values hold closeable resources such as streams, file handles, native buffers, or client sessions, eviction must coordinate ownership. Do not close/delete the resource immediately upon eviction if a borrower is still using it. Generally, caches should store regenerable immutable data, not resources with complex lifecycles unless a dedicated reference/lease protocol exists.

## 16. Caches Are Not Storage for Data Requiring Durability Guarantees

Entries can be evicted at any time per policy, TTL expiration, invalidation, or process restart. Therefore:

- The source of truth must reside in a database or durable storage.
- Cache misses must have a reload path.
- Do not use a cache as a durable queue or the sole place storing transaction state.
- Do not rely on eviction order to drive business logic.
- Do not use a local cache to enforce cluster-wide uniqueness.

If data must survive restarts, use a persistent store and keep the cache purely as an acceleration layer.

## 17. Metrics to Verify the Cache Is Within Budget

Track both entry count and weight simultaneously:

| Metric | Meaning |
|---|---|
| `cache_estimated_entries` | Number of entries held by the cache |
| `cache_estimated_weight` | Total weight in weigher units |
| `cache_max_entries` | Entry count limit if configured |
| `cache_max_weight` | Total weight limit |
| `cache_hit_total` / `cache_miss_total` | Hit and miss counts |
| `cache_eviction_total` | Number of evicted entries |
| `cache_eviction_weight` | Total weight evicted |
| `cache_load_total` | Number of loader executions |
| `cache_load_duration` | Time spent loading data |
| `cache_load_failure_total` | Number of failed loads |
| `cache_load_in_flight` | Number of currently running loads |
| `cache_refresh_total` | Number of refreshes |
| `cache_oversize_rejected_total` | Entries rejected due to being oversized |
| `cache_tenant_weight` | Weight per tenant/tier if cardinality is bounded |

Correlate cache metrics with heap used/committed, allocation rate, GC pauses, old-generation occupancy, and process/container RSS. If cache weight is stable while heap continues growing, memory may be sitting in in-flight requests using values, other caches, queues, buffers, or object graphs unaccounted for in the estimator.

With Caffeine, `recordStats()` enables hit/miss/load/eviction statistics; expose them via a metrics framework. Some size/weight APIs are estimates and maintenance updates asynchronously with cache activity, so do not treat a single `estimatedSize()` call as an exact heap measurement.

## 18. Choosing Policy by Cache Type

| Cache type | Appropriate limit | Guidance |
|---|---|---|
| Small, uniform lookups | Maximum size | Bound key cardinality and TTL |
| Variable JSON/API responses | Maximum weight | Estimate payload plus object overhead |
| Thumbnails/images | Maximum weight by pixels/decoded bytes | Reject oversized images, separate size classes |
| Query results | Weight by row count and average row size | Limit row counts, do not cache unbounded results |
| Per-tenant metadata | Count + per-tenant quota | Prevent a single tenant from monopolizing the cache |
| Negative cache | Maximum size/weight + short TTL | Do not retain transient errors long |
| Objects with resource lifecycles | Usually avoid caching directly | Use leases/ref-counts and separate cleanup if mandatory |

## 19. Testing Cache Bounds

A test suite should cover small, large, and time-varying data:

1. Insert many small entries and verify count/weight stay within policy.
2. Insert a large entry and verify appropriate eviction or rejection.
3. Insert many variable-sized entries and compare estimated weight against profiler samples.
4. Update with a larger value and verify weight is recalculated.
5. Verify mutable values do not silently cause stale weights.
6. Feed many non-repeating keys into the cache to simulate scan pollution.
7. Have multiple requests miss the same key and verify single-flight/load limits.
8. Have multiple keys miss concurrently and verify global loader concurrency is bounded.
9. Verify expiration and maintenance are not relied upon instead of size bounds.
10. Test eviction while requests still hold references to values.
11. Verify a large tenant cannot consume the entire quota if per-tenant policies exist.
12. Run a soak test to confirm heap/weight stabilize across multiple load, refresh, and eviction cycles.

Estimators should be calibrated with representative production-like workload data. Tests using only empty objects or tiny payloads will miss cache weight underestimations.

## 20. Common Mistakes

- **Setting only maximumSize:** large entries can push the cache over its memory budget. Use weight for variable data.
- **Setting only maximumWeight:** many tiny entries can still create metadata/cardinality pressure. Have a count bound or minimum slot charge.
- **Treating weight as exact heap bytes:** retained graphs and shared objects are hard to measure exactly. Use conservative estimators and verify with profilers.
- **Using serialized payload as retained size:** parsed objects can be much larger. Measure the amplification factor.
- **Forgetting to account for keys:** long keys or composite keys also retain memory.
- **Treating TTL as a memory limit:** traffic can create many entries before expiration. Combine with size/weight bounds.
- **Mutating values after put:** weight does not update automatically. Prefer immutable values or re-put.
- **Weigher doing I/O or expensive computation:** slows down the cache write path. Use fast, pure estimators over ready data.
- **Caching oversized entries:** a single value can consume most of the budget. Reject or store payloads outside the cache.
- **Using soft references instead of size bounds:** GC behavior does not yield predictable quotas. Set explicit limits.
- **Creating unbounded per-tenant caches:** the number of caches and metadata also grows. Bound tenant caches or use a shared quota.
- **Assuming eviction means GC'd:** other requests may still hold references. Monitor cache weight and heap separately.
- **Closing cache resources immediately on eviction:** borrowers may still be using them. Use an ownership/lease protocol or avoid caching those resources.

## 21. Design Checklist

- Are cached values uniform or highly variable in size?
- Was `maximumSize` or `maximumWeight` chosen based on data characteristics?
- Does weight reasonably account for keys, payloads, object graphs, and overhead?
- Is the estimator fast, non-blocking, and free of side effects?
- Is there a separate limit for a single oversized entry?
- Are values immutable, or re-inserted into the cache when weight changes?
- Does TTL accompany size/weight bounds?
- Is there an admission policy against scan pollution and cache stampedes?
- Are loader concurrency and waiters bounded?
- Are per-tenant quotas or workload isolation in place when needed?
- Is cache eviction safe when borrowers still hold references?
- Does the source of truth live outside the cache?
- Do metrics track entry count, estimated weight, eviction, hit/miss, and loaders?
- Have weights been verified against a heap profiler and soak-tested?

## 22. Conclusion

Caches must be bounded by both entry count and weight because entry count reflects cardinality/metadata, while weight reflects uneven data sizes. `maximumSize` fits small, relatively uniform values; `maximumWeight` with a `Weigher` fits variable payloads. Weight is an application-policy estimate, not an exact retained heap size.

Account for keys, object graphs, and overhead; reject oversized entries; prefer immutable values; combine expiration with size/weight bounds; and bound cache loading. When two independent limits are required, use a multi-dimensional policy synchronized across all insert/update/eviction paths. Monitor counts, weights, evictions, loader concurrency, and heap/GC to confirm the cache truly stays within budget during both bursts and long-running operation.
