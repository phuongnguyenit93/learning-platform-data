# Caching, Locality, and the Stale Data Invalidation Problem

## Learning objectives

After this lesson, you will be able to:

1. Explain how a cache operates as a copy layer and distinguish **cache hit**, **cache miss**, and **source of truth**.
2. Connect **temporal locality** and **spatial locality** to CPU memory, disk access, databases, and web applications.
3. Estimate cache benefits and costs using latency, hit ratio, capacity, miss rate, and backend load.
4. Select population, eviction, expiration, and update policies balancing performance with data freshness requirements.
5. Analyze **stale data** bugs caused by updates, deletions, concurrency, and delayed event propagation; state risk mitigations and tests.

This lesson belongs to the **Performance and Reliability** chapter of **Computer Science Fundamentals (COMPUTER_SCIENCE_FUNDAMENTALS)**. The concepts link algorithmic thinking, data structures, operating systems, networking, and databases with how programs behave in production.

## 1. Why use a cache?

Consider a product detail page. Every time a user opens the page, the server may need to query the name, description, images, price, and remaining stock. If one million views request the same rarely changing details, repeatedly recomputing or querying identical data wastes CPU, I/O, bandwidth, and time.

A **cache** temporarily stores previously obtained results so subsequent accesses can reuse them faster. It is typically a **copy** of data or computation results; original authoritative data remains managed elsewhere.

Example:

- **Source of truth:** the products table in the database.
- **Cache:** copies of product details in service RAM or a shared cache system.
- **Cache hit:** a valid copy exists per cache policy; returned quickly.
- **Cache miss:** no usable copy exists; fetch from the source of truth and optionally store the result.
- **Stale data:** the cache returns outdated data relative to the latest source state.

~~~mermaid
flowchart LR
    U[User] --> A[Application service]
    A -->|1. Lookup key| C[(Cache)]
    C -->|Hit: return data| A
    A -->|Miss: read source| D[(Database)]
    D -->|Result| A
    A -->|Populate cache| C
~~~

The diagram illustrates the **cache-aside** flow: the application checks the cache itself and reads the database on a miss. On a hit, the database read arrow never occurs.

Caching trades **memory and synchronization complexity** for speed. The goal is not keeping all data in cache forever, but cutting average access cost and shielding expensive components while still satisfying correctness requirements.

## 2. Locality: why caching usually works

Programs rarely access all data with uniform probability. Requests tend to cluster around a small subset of items or nearby addresses. That property is **locality**.

### 2.1. Temporal locality

If an item was just used, the likelihood it will be used again soon can be high.

Examples:

- Users opening the same product page repeatedly.
- A loop continually reading a counter or the same config entry.
- Many requests asking for exchange rates, product catalogs, or the homepage.
- A compiler or database repeating operations on the same structure.

Capacity-bounded caches often prioritize retaining recently accessed items based on temporal locality, though this pattern does not hold for every workload.

### 2.2. Spatial locality

If a program just accessed an address, it is likely to access nearby addresses soon.

Example: when scanning a contiguous array in memory, the CPU can load an entire **cache line** holding multiple adjacent elements. Subsequent elements are therefore already close to the processor.

~~~c
// Example 2D C-style array stored in row-major order.
for (int row = 0; row < ROWS; row++) {
    for (int col = 0; col < COLS; col++) {
        total += a[row][col];  // Contiguous traversal within each row.
    }
}

// Swapping the loop order can introduce large strides across memory.
for (int col = 0; col < COLS; col++) {
    for (int row = 0; row < ROWS; row++) {
        total += a[row][col];
    }
}
~~~

For large arrays exceeding cache capacity, row-wise traversal typically leverages spatial locality better. Actual speed differences depend on array dimensions, cache line size, hardware *prefetchers*, compiler, and CPU; measure rather than assuming every run behaves identically.

### 2.3. Locality appears across many layers

| Layer | Data stored near point of use | Benefits or notes |
|---|---|---|
| CPU L1/L2/L3 | Cache lines of main memory | Cuts RAM wait latency; largely managed by hardware. |
| Operating system | File pages in page cache | Reduces disk reads; does not mean data is durably flushed to disk. |
| Database | Data/index pages in buffer pool; sometimes query caches | Cuts I/O or repeated computation; depends on config and query patterns. |
| Application service | Objects, configs, query results | Avoids recomputation or downstream calls; requires expiration policies. |
| Distributed cache | In-memory copies in systems like Redis | Shared across processes; adds network and operational overhead. |
| Browser/CDN | Static files, HTTP responses | Cuts user latency and origin traffic; multiple replicas need sync. |

Distinguish two common terms: CPU **cache lines** exploit address-level locality; application **cache keys** look up logical data items. Both exploit reuse, yet carry different mechanisms and risks.

## 3. Does caching actually make a system faster?

Suppose:

- Hit probability is \(h\).
- A hit takes \(T_h\) milliseconds.
- A miss, including fetching from source, takes \(T_m\) milliseconds.

Approximate average latency:

\[
T_{\mathrm{avg}} = hT_h + (1-h)T_m
\]

If \(h=0.90\), \(T_h=2\) ms, and \(T_m=50\) ms:

\[
T_{\mathrm{avg}} = 0.9 \times 2 + 0.1 \times 50 = 6.8\ \mathrm{ms}
\]

This is a simplified model assuming uniform measurement conditions and that miss latency covers related work. Real systems also pay cache-check, serialization, network, cache-write, and resource-contention costs.

At **10,000 requests/second** and a 90% hit rate, the backend still receives roughly **1,000 misses/second**. If the database handles only 500 queries/second, the cache does not adequately protect the system even though average latency looks great.

Three takeaways to remember:

1. **High hit ratio does not guarantee a healthy system.** Hits may mostly cover cheap requests while expensive ones still miss.
2. **p95/p99 latency can remain high.** If 10% of requests miss and misses are slow, a major portion of tail percentiles reflects miss latency.
3. **Warm cache differs from cold cache.** On restarts or mass invalidations, simultaneous misses can spike database load.

Measure effectiveness using hit rate, hit/miss durations, cache capacity, percentile latencies, origin traffic, and error rate. Evaluate changes on representative access distributions, not a single favorable benchmark.

## 4. Three foundational decisions: keys, eviction, and freshness

### 4.1. Choosing proper cache keys

A **cache key** must distinguish every factor that can alter the output. For example, product search results depend on category ID, filters, language, page number, access permissions, and sometimes data version.

An overly coarse key like `search:shoes` can serve wrong results for another language or filter. For personalized content, omitting user ID or permission scope can leak data across accounts.

Intentional key examples:

~~~text
product:42:lang=vi
search:category=shoes:sort=price_asc:page=2:lang=vi
account:tenant_7:user_123:permissions_rev=9
~~~

Exact formatting depends on the system; what matters is including every parameter affecting data and access scope. Never place sensitive values like passwords or access tokens directly in keys likely to be logged.

### 4.2. Capacity and replacement policies

Caches have finite capacity. When full, systems must drop entries (*eviction*):

| Policy | Idea | When suitable / limitations |
|---|---|---|
| LRU (Least Recently Used) | Evicts least recently accessed entry | Exploits temporal locality; can degrade on large one-off scans. |
| LFU (Least Frequently Used) | Prefers retaining frequently accessed entries | Fits stable hot sets; needs aging to decay stale historical counts. |
| FIFO | Evicts oldest inserted entry | Easy to implement, ignores current usefulness. |
| TTL | Entry expires after a fixed duration | Bounds entry lifetime; **TTL is an expiration policy, not a popularity-based eviction algorithm**. |

Real systems often combine TTLs with capacity-based eviction. Short TTLs lower stale-data exposure but increase misses; long TTLs improve hit rates but prolong the lifetime of outdated copies.

### 4.3. Required freshness

No single TTL fits all data:

- Content-hashed images can be cached long-term when URLs change on content updates.
- Articles or rarely changing catalogs may tolerate tens of seconds of update lag.
- Promotional prices need crisp rules on effective timestamps.
- **Inventory, balances, permissions, payment status** may require reading or revalidating directly against the source of truth before critical actions.

**A cache hit only proves an entry is valid under *cache policy*. It does not prove the data matches the source's latest state.** That is the difference between *freshness* and *correctness*.

## 5. Populating and updating caches

### 5.1. Cache-aside (lazy loading)

The application reads the cache first. On a miss, it reads the database and writes the result to the cache.

- **Pros:** stores only accessed data; relatively easy to add to existing apps.
- **Cons:** initial misses are slow; app must handle invalidation, write races, and cache outages.
- **Common update flow:** write to the source of truth successfully, then delete related cache keys so subsequent reads reload fresh data.

### 5.2. Read-through

The cache component itself invokes a data loader on misses; the application requests strictly by key. This centralizes loading logic, yet still requires expiration rules and sync with source updates.

### 5.3. Write-through and write-behind

| Write pattern | Typical behavior | Trade-offs |
|---|---|---|
| Write-through | Writes pass through the cache layer, updating cache and source per designed protocol | Easier to keep copies fresher along one unified write path; adds write latency; does not solve out-of-band writes. |
| Write-behind / write-back | Writes to cache first, flushes to source later | Can speed up writes, yet risks losing unflushed data, ordering bugs, and complex recovery. |
| Cache-aside + invalidate | App updates source, then deletes cache | Simple for read-heavy apps; leaves a window for stale data and concurrent races. |

Do not assume write-through automatically guarantees strong consistency. That depends on acknowledgment order, partial-step failures, replicas, transactions, and whether external actors write directly to the database.

## 6. Why is cache invalidation hard?

**Invalidation** marks a cached copy as no longer usable under chosen policy. Difficulty arises when data changes in multiple places and operations overlap concurrently.

### 6.1. Updates and deletions

Suppose the cache holds `product:42 → price=100`, then the database changes the price to 120. Without updating or deleting the copy, the app keeps returning 100. Deletions behave similarly: the cache may continue showing a deleted product.

With multi-table updates or aggregates, a single mutation can affect many keys: product details, category lists, search results, statistics. Identifying **all affected keys** is often harder than deleting a key.

### 6.2. Race condition: stale data resurrected after cache deletion

Consider two concurrent requests; initially the database holds price 100:

| Step | Request A: read | Request B: update |
|---|---|---|
| 1 | Cache miss; starts reading DB and gets price **100** | |
| 2 | Has not written cache yet | DB writes price **120** and commits |
| 3 | | Deletes `product:42` from cache |
| 4 | Populates cache with price **100** read earlier | |
| 5 | Subsequent readers receive **100** until evicted or expired | |

Thus “write DB then delete cache,” though helpful, still has a race window. Adding a TTL alone bounds entry age per policy without guaranteeing immediate consistency.

### 6.3. Distribution and delayed events

If three servers keep separate in-RAM caches, deleting on server A does not automatically delete on B and C. Even with a distributed cache, browsers and CDNs can hold separate copies. When propagating events through queues, messages can arrive late, duplicate, or out of order; networks can also partition temporarily.

A dangerous bug: a user's permissions are revoked, yet a stale cached copy still permits sensitive actions. For security-critical decisions, designs must establish an authoritative check point and rules when freshness cannot be verified.

## 7. Techniques for controlling stale data

No single method solves every case; choose based on staleness tolerance and failure modes.

| Approach | Mechanism | Key limitations |
|---|---|---|
| TTL | Automatically expires entries after preset duration | Allows a stale window; short TTLs raise misses and origin load. |
| Invalidate on write | Delete affected keys after source update succeeds | Must find all keys, handle races and failures between commit and delete. |
| Update cache on write | Overwrite cache entry with new value | Can be overwritten by concurrent ops, missed updates, or reordering. |
| Versioned keys | Embed version number or content hash in key, e.g., `product:42:v8` | Must obtain the **current version** reliably; stale version pointers still serve stale data. |
| Change events | Emit events after updates so caches delete/refresh | Must handle lost, delayed, duplicate, reordered, and replayed events. |
| Revalidation | Re-check source via version/ETag or conditional queries | Adds round trips; reliability depends on accurate version metadata. |
| Bypass cache for critical decisions | Verify state at transactional source before acting | Raises latency and origin load, yet avoids relying on stale copies. |

Supporting techniques:

- **Commit-then-invalidate order:** never delete cache *before* the source transaction commits, as an interleaved read could reload the old value.
- **Generation/version tokens or compare-and-set:** record version at load start; verify version still matches before populating cache. Read/compare/write must be properly synchronized or races persist.
- **Outbox/CDC:** record change markers in the same transaction as data, then emit events; cuts the risk of committing without notifying, though consumers still handle delays and duplicates.
- **Idempotency and monotonic versions:** reprocessing an event causes no harm; prevents older events from overwriting newer state.
- **Content-addressed keys:** for static assets, URLs carrying content hashes give new versions distinct keys, reducing deletion needs; references to the new URL must still update.
- **Curb skewed locality:** monitor “hot” keys separately from one-off scans to avoid evicting useful items for rarely reused ones.

When **read-your-own-writes immediately** is required—such as password changes or payment approvals—design around source consistency guarantees and read paths. TTLs or async events only provide *bounded* staleness, not linearizability.

## 8. Programming example: cache-aside with TTL

The Python snippet below demonstrates an in-process memory cache. Database helpers are assumed to exist, and writes must commit before returning.

~~~python
from time import monotonic

TTL_SECONDS = 10
cache = {}  # key -> (expires_at, product)

def get_product(product_id):
    key = f"product:{product_id}"
    now = monotonic()
    entry = cache.get(key)

    if entry is not None:
        expires_at, product = entry
        if now < expires_at:
            return product                  # Cache hit

    product = db_get_product(product_id)    # Cache miss; may return None
    cache[key] = (monotonic() + TTL_SECONDS, product)
    return product

def change_price(product_id, new_price):
    db_update_price_and_commit(product_id, new_price)
    cache.pop(f"product:{product_id}", None)
~~~

Why `monotonic()`? A monotonic clock reliably measures intervals within the **same process**: system wall-clock jumps will not distort TTL expiration. Do not store monotonic timestamps for comparisons across machines or restarts.

This code has intentional simplifications for learning:

1. The dictionary is unbounded; production apps need eviction limits.
2. No synchronization locks across threads, no **cache stampede** protection, and vulnerable to the race in Section 6.2.
3. Cache exists only within one process; peer processes do not see invalidations.
4. `None` results are also cached for 10 seconds (*negative caching*), potentially hiding newly created products briefly. Use a separate shorter TTL if caching non-existence.
5. When caches fail or transactional consistency is needed, apps need a safe source fallback; the snippet omits fault-tolerance handling.

Across multiple processes, shared caches, invalidation broadcasts, or versioned keys help mitigate gaps. Still, swapping a dict for Redis **does not automatically fix races**: that requires managing update ordering, versioning, and consistency guarantees.

## 9. Networking and the web: HTTP, browser, and CDN caches

On the web, cached copies may live in browsers, proxies, CDNs, and application servers. HTTP responses can specify:

~~~http
Cache-Control: public, max-age=60
ETag: "product-list-v17"
~~~

- `max-age=60` allows treating the response as fresh under HTTP rules for up to 60 seconds; afterward, caches must revalidate or refetch before reuse.
- `ETag` identifies a resource representation's version. With `If-None-Match`, the server can return **304 Not Modified** if unchanged, saving bandwidth.
- `public` permits shared caches to store the response when other conditions allow; apply only to shareable content.
- For personalized data, choose `private`, `no-store`, or proper partitioning; `Vary` also shapes how cache keys differentiate response variants.
- `stale-while-revalidate` can allow temporarily serving a stale copy while refreshing in the background. Use only when the problem tolerates such staleness.

When updating shared JavaScript/CSS assets, a common strategy is content-hashed filenames like `app.3f8a.js`. New content gets a new URL, avoiding dependence on instant edge cache purges. For prices, permissions, or transactions, “changing URLs” alone does not solve dynamic state and authorization.

## 10. Caching boosts performance, yet can hurt reliability

Useful caches require defined behavior when either the cache or source fails:

**Cache stampede:** many requests simultaneously miss a hot key—such as right when TTL expires—and hit the DB together. Mitigations include coalescing in-flight loads (*single-flight*), short per-key locks, early refresh, or briefly serving stale data for non-sensitive values. Locks must expire so a crashed task never holds a lock forever.

**Cache avalanche:** huge numbers of keys expire together or the cache restarts empty. Stagger TTLs with small random jitter (*jitter*), pre-warm hot keys, and rate-limit fallback queries to the source.

**Cache penetration:** repeated requests for non-existent keys all bypass cache straight to the DB. Short-TTL negative caching or input validation reduces load; ensure newly created items are not masked too long by “not found” entries.

**Cache unavailable:** if a shared cache drops offline, bypassing it and sending 100% of queries to the DB can crush the DB. Use short timeouts, concurrency caps, *circuit breakers*, rate limits, and graceful degradation. For security or permission-critical data, never treat stale copies as authoritative solely to stay fast.

**Caches are not backups:** cached entries can be evicted or lost on restart. Never store critical data exclusively in cache unless explicitly engineered for durability and recovery.

## 11. Designing caches around business requirements

Consider a store with three data categories:

| Data | Locality / mutation frequency | Reference approach |
|---|---|---|
| Hash-named product images | High reuse, immutable per URL | Long browser/CDN cache; issue new URL when content changes. |
| Product titles and descriptions | Read-heavy, rarely edited | Cache-aside, policy TTL, delete/bump version on edit; measure event lag. |
| Sellable inventory count | Read-heavy yet mutates per order | Can cache for **approximate display**, but checkout must verify and decrement atomically via source transactions. |

Counterexample: two shoppers both see “1 left in stock” from cache. If both orders succeed based purely on that cached 1, the store oversells. The proper design uses conditional atomic updates at the source (e.g., decrement stock only if sufficient inside a transaction). Caching improves **display**, never replacing the invariant “do not oversell.”

Before adding a cache, answer:

1. Where is the **source of truth**? How many write paths update it?
2. How stale can copies be, per data type?
3. Do cache keys capture all parameters, account scopes, and permission versions?
4. After updates/deletes, which keys and cache layers must be handled?
5. If the cache loses all data or slows down, can the source survive miss load?
6. How will you measure hit rate, origin load, p95/p99 latency, errors, and **stale data age**?

Answers dictate strategy. Never pick an arbitrary TTL simply because another system used it.

## 12. Testing and observability

Valuable tests target **event ordering**, not merely verifying two calls return identical values:

- **Hit/miss/TTL:** first call misses, next hits, expired TTL reads source. Use a mock clock to test exact expiration boundaries.
- **Updates and deletes:** post-commit, related keys are invalidated; failed writes never trick the cache into claiming new data exists.
- **Repopulation race:** deliberately pause a reader between DB read and cache write, let a writer commit and invalidate, then resume the reader; verify version checks block the stale value from returning.
- **Distributed behavior:** simulate delayed, duplicate, out-of-order events, and consumer restarts.
- **High load / cold start:** send concurrent misses for a hot key; verify DB concurrency caps and degradation behavior.
- **Authorization isolation:** requests from distinct users/tenants never cross-contaminate copies; permission changes take effect within security rules.

In operations, monitor at least: hit/miss rates by key group, cache and DB latency, memory footprint, evictions/expirations, timeouts, error rate, backfill volume, **DB-commit-to-invalidation lag**, measured freshness, and user p95/p99. Never log private payloads merely to debug caching.

## 13. Self-check

**Question 1.** A cache has \(h=80\%\), \(T_h=1\) ms, \(T_m=41\) ms. What is average latency in the simple model?

**Answer:** \(0.8 \times 1 + 0.2 \times 41 = 9\) ms. Out of 1,000 requests, roughly 200 still take the miss path.

**Question 2.** Why is sequential array traversal generally faster than jumping randomly across memory locations?

**Answer:** Spatial locality brings neighboring elements into the same cache line; sequential scans also help hardware prefetchers work effectively.

**Question 3.** After the DB updates and the cache is deleted, can the cache still end up holding the old price again?

**Answer:** Yes. A reader can read the old price before commit and populate the cache after the writer deletes it. Consider coordinating via versions, generation tokens, conditional writes and synchronization, or accepting bounded staleness.

**Question 4.** A page displays stock using a 5-second cache. Can that cached value be used to approve selling the last item?

**Answer:** It should not. Verify and update stock using conditional/transactional operations at the source of truth.

**Question 5.** A cache achieves a 99% hit ratio yet the DB is constantly overloaded. What should you inspect?

**Hint:** Total requests/sec and absolute miss count, per-miss cost, synchronized miss waves, hot keys, traffic skew, and expensive queries bypassing the cache.

## 14. Key takeaways

- **Locality** explains why accesses frequently reuse recently read or nearby data.
- **Caching** cuts latency and source accesses, yet introduces one or more copies to manage.
- **TTL, eviction, invalidation, and consistency** are distinct problems: expiring or evicting an entry does not prove active copies are up to date.
- **The hardest bugs hide in mutations and concurrency:** deleting a cache entry does not always prevent stale data from returning; multi-tier caches heighten sync complexity.
- **Correctness first, optimization second:** define what data may be stale, protect critical operations at the source of truth, and verify both performance and staleness through realistic tests.

### Key terms

| Term | Meaning |
|---|---|
| Cache hit / miss | Finding / not finding a usable copy per cache policy. |
| Temporal / spatial locality | Locality in time / locality in address space. |
| TTL (Time to Live) | Policy-defined validity duration of a cache entry. |
| Eviction | Dropping entries to free capacity or per cache management rules. |
| Invalidation | Marking a copy unusable per defined rules. |
| Stale data | Copy data no longer reflecting the source's latest state. |
| Cache-aside | Application reads cache, loads from source on miss, and manages invalidation. |
| Stampede | Concurrent misses piling load onto the source. |
| Source of truth | Authoritative component determining valid data state. |
