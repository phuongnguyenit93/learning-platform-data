# Comparing Read Strategies by Latency and Complexity

> **Chapter:** Lookup and Loading  
> **Module:** `DATA_CACHING`

## 1. Why Must You Choose a Read Strategy?

Suppose a catalog service receives thousands of requests per second for the same product. Reading directly from the database on every request is easy to reason about and usually observes the latest data at the source's consistency level, yet raises response times and query volume. Caching data can improve both metrics, in exchange for deciding **who loads data on a miss, when to refresh, whether stale copies may be returned, and how failures are handled**.

In the **DATA_CACHING** module, we learn to lower latency and source load using cache keys, TTL, eviction, invalidation, stampede mitigation, and distributed caches while controlling correctness, freshness, and capacity; tools include Caffeine, Redis, and Spring Cache. This lesson focuses on the core decision on the **read path**: which strategy wins on latency, which incurs higher implementation and operational cost, and when those trade-offs pay off.

Evaluation must separate at least three latencies:

- **Hit latency:** time to return a result when a valid cached entry exists.
- **Miss latency:** time to return a result when the source must be read or an active load awaited.
- **Tail latency (p95/p99):** response time of the slowest slice of requests, typically sensitive to stampedes, timeouts, queues, GC, and network errors.

No single read strategy is optimal for all data. A content page may tolerate data tens of seconds stale to keep p99 low; inventory confirmation or checkout pricing normally requires checking an authoritative source.

## 2. Five Common Ways to Organize the Read Path

### 2.1. Direct Source Read (No-Cache / Bypass)

Every incoming request calls the DB or origin API and returns the result. There is no cache lookup, loading, or invalidation.

```text
Client → Service → Database/Origin API → Service → Client
```

**Pros:** straightforward path, minimal secondary state, minimal expiration and sync logic. **Cons:** read latency directly tracks the source; every request hits the source, leaving it exposed under traffic spikes. Even direct source reads **do not automatically guarantee strictly current data** if the source is a lagging replica or eventually consistent store.

Fits infrequently accessed data, sensitive data needing authoritative reads, or endpoints with near-zero cache hit potential because nearly every request is unique.

### 2.2. Cache-Aside (Application-Controlled Lazy Loading)

The application actively checks the cache; on a miss, it calls the source and writes to cache before returning:

```mermaid
flowchart TD
    A[Request] --> B{App checks cache}
    B -- Hit --> C[Return cached result]
    B -- Miss --> D[App calls source]
    D --> E[Write eligible result to cache]
    E --> F[Return fresh result]
```

Pseudocode:

```text
read(id):
    key = makeKey(id, tenant, locale)
    value = cache.get(key)
    if value exists:
        return value

    value = source.read(id)
    if value is cacheable:
        cache.put(key, value, ttl)
    return value
```

The application owns miss logic: it can skip caching specific records, vary TTL by group, or pick authoritative reads for special actions. In return, code must handle get/put, errors, asynchrony, and contention. If concurrent requests miss the same key together, the naive version above can hit the DB multiple times.

### 2.3. Read-Through (Cache or Adapter Loads Data)

The caller only invokes the cache's read API, such as `LoadingCache.get(key)`. The cache or an adapter configured with a loader handles misses, queries the source, stores values, and returns results:

```text
Client → Service → Cache.get(key)
                    ├─ hit  → return entry
                    └─ miss → loader → source → cache stores → return entry
```

**Hit/miss latency** shares the same fundamental characteristics as cache-aside given the same cache, source, and policies. The main difference is **where loading and coordination responsibilities live**, keeping services cleaner and centralizing policy in one layer. Caffeine's `LoadingCache` supports this model directly. Raw Redis `GET` does not query a DB itself; achieving a read-through interface with Redis requires adding an application or infrastructure adapter/loader.

Read-through does not mean "always read from cache and always fresh"; hit entries can still be stale until invalidated or expired.

### 2.4. Refresh-Ahead / Stale-While-Revalidate

The cache retains loaded values and refreshes proactively or upon access before requests must block to load. With **stale-while-revalidate (SWR)**, the application may temporarily return the held stale version while refreshing in the background.

```mermaid
flowchart TD
    A[Read key] --> B{Fresh copy exists?}
    B -- Yes --> C[Return immediately]
    B -- No --> D{Stale copy within bounds?}
    D -- Yes --> E[Return stale copy and trigger controlled refresh]
    D -- No --> F[Read source or wait on loader]
    F --> G[Return fresh copy or handle error]
```

Strengths include reducing requests blocked on the source during hot-key refreshes. In return, you must manage **soft TTL**, **hard TTL**, background task coordination, when stale is prohibited, and refresh failures. This is an augmentation on top of cache-aside or read-through, not a separate kind of cache server.

**Warning about what "fast" means:** if stale data past the freshness budget returns HTTP 200, a fast answer can be a **contract violation**. Never use SWR to confirm transactions needing live state.

### 2.5. Multi-Tier Caching: L1 Local → L2 Distributed → Source

The application checks in-JVM Caffeine (L1), falls back to shared Redis (L2) on L1 miss, and hits the source only if both miss. Typical flow:

```text
              ┌─ L1 hit ───────────────────────→ return
Request → L1 ┤
              └─ L1 miss → L2 ─ L2 hit ─────────→ populate L1 → return
                              └─ L2 miss → DB → populate L2 → populate L1 → return
```

L1 hits usually deliver the lowest latency with zero network hops; L2 hits share data across instances; double misses pay multi-tier lookup overhead plus source latency. **Complexity is higher** due to dual TTLs, dual eviction policies, entry versions, and concurrent invalidation across JVMs.

Multi-tier designs typically pay off under very high traffic, hot keys, and noticeable Redis network costs. They do not inherently improve every request: low L1 hit rates or staleness can make the system slower or wrong.

## 3. Direct Comparison Table

The assessments below assume equivalent data sizes, sources, networks, and reasonable setups; "low/high" ratings are **qualitative** and do not replace benchmarks.

| Read Path | Hit Latency | Miss Latency | Source Load | Implementation/Ops Complexity | Common Pitfalls |
| --- | --- | --- | --- | --- | --- |
| Direct source read | No hits | Every request pays source cost | Highest without other controls | Low caching complexity | Source overload; replicas can lag |
| Cache-aside | Low locally; network hop if Redis | Cache lookup + source load + cache write | Reduced proportionally to hit rate | Moderate; app owns miss/load | Races, stampedes, missing invalidation |
| Read-through | Similar to cache-aside with same provider | Essentially similar; loader can coalesce misses | Reduced proportionally to hit rate | Moderate; centralized loader, provider-dependent | Loader errors, "null" handling, wrong sync scope |
| Refresh-ahead / SWR | Low while servable entry exists | Low when serving stale; high when waiting on source | Adds background refresh QPS | High; refresh triggers/schedules, stale rules | Serving stale past contract, refresh storms |
| L1 Caffeine + L2 Redis | Very low on L1 hit; L2 hit pays network | Adds tier lookups before hitting source | Low when L1/L2 hits are high enough | High; multiple state/eviction layers | Cross-tier invalidation, version skew, multiplied memory |

**Never assume read-through is inherently faster than cache-aside.** Given identical hit rates, Redis commands, loaders, and miss coalescing, latency is nearly identical; differences lie primarily in code ownership, reusability, and provider support.

### 3.1. Comparison Under Failure Modes

| Failure Mode | Direct Source | Cache-Aside / Read-Through | SWR | L1 + L2 |
| --- | --- | --- | --- | --- |
| Slow source | Every request impacted | Hits unaffected; misses impacted | May serve permitted stale, refresh in background | L1/L2 hits avoid source |
| Source down | Cannot serve source-dependent reads | Hits still work; misses fail unless fallback exists | Can serve bounded stale if copy exists and API allows | Can serve valid entries still in L1/L2 |
| Redis disconnected | Unaffected if Redis unused | Needs timeouts/bounded fallbacks | Check where stale entries live | L1 hits may still serve; L1 misses need safe fallback |
| Cold cache post-deploy | No cold-cache issue | Miss wave hits source | Must prewarm or load on miss | Cold L1 can pull from L2; both cold hits source |

In every case, **availability** counts only when results satisfy the business contract. Returning HTTP 200 with forbidden stale data is never a success.

## 4. Modeling Latency with Simple Math

### 4.1. Weighted Average

Suppose a read path has:

- `h`: cache hit ratio, between 0 and 1.
- `L_hit`: average hit latency.
- `L_miss`: average miss latency, including cache lookup and load if needed.

When grouping strictly into hits and misses, estimated average latency is:

```text
E[L] = h × L_hit + (1 − h) × L_miss
```

This is an expected-value formula under simplifying assumptions—**not a formula for p95/p99**. Never take a weighted sum of hit p95 and miss p95 and call it system p95. Percentiles must be measured over real requests.

Source load under a single-key, one-load-per-miss model:

```text
Origin QPS ≈ Request RPS × (1 − hit ratio) × source calls per miss
             + QPS from refreshes, retries, and other read paths
```

**Single-flight** can push actual source loads below miss-request counts by coalescing concurrent misses on the same key. Conversely, fan-out misses, refreshes, and retries push source load above simple estimates.

### 4.2. 1,000 RPS Scenario: Direct, Local, and Redis

Illustrative assumptions for comparison, **not benchmark measurements**:

| Parameter | Illustrative Value |
| --- | ---: |
| Traffic | 1,000 RPS |
| Direct source read (mean) | 80 ms |
| Hit rate of cached options | 90% |
| Caffeine L1 hit (mean) | 2 ms |
| Caffeine L1 miss incl. load + write | 90 ms |
| Redis hit (mean) | 8 ms |
| Redis miss incl. load + write | 95 ms |
| Source calls per miss | 1 |

Under the two-bucket model:

```text
Direct source read:
  E[L] ≈ 80 ms
  Origin QPS ≈ 1,000

Caffeine cache-aside or read-through:
  E[L] ≈ 0.90 × 2 + 0.10 × 90 = 10.8 ms
  Origin QPS ≈ 100

Redis cache-aside or adapter read-through:
  E[L] ≈ 0.90 × 8 + 0.10 × 95 = 16.7 ms
  Origin QPS ≈ 100
```

Under these assumptions, both cache options cut source load by roughly 90%; local hits beat Redis hits by skipping network hops. Yet **p95/p99 can still lie inside the miss group**, because misses account for 10% of requests. Miss latency worsens further if the database queues or many keys expire together.

Nor does this comparison **prove** Caffeine always beats Redis: Caffeine duplicates memory across JVMs, risks version drift across nodes, and cannot share entries across instances. Redis pays network overhead yet shares entries across instances; real workloads dictate the right fit.

### 4.3. With SWR, Measure Two Metrics Separately

If 90% of reads get fresh data, 8% get bounded stale data, and 2% block on the loader, overall latency drops; yet never merge all 98% into "good hits" while ignoring freshness.

Track separately:

- **Fresh response rate** and latency of fresh responses.
- **Stale response rate**, age of served entries, max stale threshold, and threshold violations.
- **Blocking load rate** alongside p95/p99 of requests waiting on the source.
- **Refresh QPS / refresh failures**, capturing origin load outside foreground reads.

If strict freshness is mandatory, stale responses never count as successes regardless of how fast they return.

## 5. Comparing Complexity by Responsibility

Complexity is not just lines of code in a controller. A "one-line annotation" strategy can still demand operating Redis, tuning TTLs, and handling consistency.

| Responsibility | Direct Read | Cache-Aside | Read-Through | SWR / Refresh-Ahead | L1 + L2 Cache |
| --- | --- | --- | --- | --- | --- |
| Miss load logic | None needed | Written by app | Provider loader or adapter | Loader plus refresh trigger | Loaders across multiple tiers |
| Invalidation on write | No cache | Mandatory design if freshness needed | Mandatory design if freshness needed | Plus stale rules | Must propagate across tiers |
| Duplicate-key request coordination | At source if needed | Added manually | May be provider-supported per instance | Must coalesce refreshes and curb retry storms | Must handle both JVM and Redis |
| Capacity management | At source | Cache size/TTL/eviction | Cache size/TTL/eviction | Plus space holding stale copies | L1 heap and L2 memory |
| New failure modes | No cache | Additional cache dependency | Cache + loader | Refresh workers/queues | L1, L2, and network |
| Verifiability | Query latency, QPS | Plus hit/miss/eviction | Plus load duration/failure | Plus stale age/refresh lag | Plus L1/L2 hits, cross-tier version drift |

Two teams may judge "complexity" differently based on libraries and experience. Spring Cache can keep service-level cache-aside concise, yet post-write versioning and self-invocation pitfalls remain. Judge **code cost, correctness, operability, and testability** rather than scoring solely on implementation length.

## 6. What Makes a Paper-Fast Approach Slow in Production?

### 6.1. Stampedes and Concurrent Miss Load

When a hot key's TTL expires, many requests miss together. If 300 requests invoke the loader simultaneously, the database receives 300 duplicate queries. Daily hit rate still looks high, while p99 and error rates spike for seconds.

**Fixes:** per-key request coalescing/single-flight, global loader caps, TTL jitter to avoid simultaneous expirations, and proactive refresh where suitable. Distinguish scopes:

- A Caffeine `LoadingCache` coalesces same-key loads **within that cache instance**.
- Multiple JVMs with separate local caches can still miss together and hit the source independently.
- Shared Redis shares stored entries, yet **a `GET` miss does not coalesce DB calls across applications**; add an adapter or distributed coordination for system-wide coalescing.

Never make every request wait on a distributed lock without deadlines. Leases can expire and lock holders can crash; handle stale results and late writes with versioning or appropriate protocols.

### 6.2. Tail Latency from Network, Serialization, and GC

Local L1 avoids Redis network hops yet consumes JVM heap. Large cached objects can lengthen GC pauses; even cache hits suffer during GC. With Redis, lookups pay round trips, serialization, connection pools, and network load. A 50 KB payload behaves vastly differently from 500 B at thousands of requests/sec.

Each multi-tier cache miss also pays extra L1 and L2 lookups before hitting the DB. Never assume adding more cache layers always lowers p99.

### 6.3. Cache Keys Causing Low Hit Rates or Wrong Data

Overly granular keys (capturing query variations that do not affect results) inflate cardinality and cut hit rates. Keys missing `tenant`, `locale`, or permission context leak one user's data to another. Both errors sway strategy selection:

- Canonicalize keys, including only factors that genuinely determine results.
- Partition sensitive outcomes by access scope or avoid shared caching.
- Never embed raw secrets in keys or logs; apply strict security rules.
- Monitor distinct key counts, entry sizes, and single-use key ratios.

### 6.4. Eviction and Cold Starts

A cache smaller than its working set constantly evicts entries, driving misses despite long TTLs. Simultaneous rollouts leave every L1 cold; if Redis is cold too, the source absorbs abnormal load.

Measure hit rates across warm and cold phases alongside evictions and DB QPS, rather than measuring only after prewarming.

## 7. Data Freshness and Invalidation Cost

A read strategy with tiny hit latency can still return stale data because **hits skip the loader**. Consider a product example:

| Time | Event | Possible Outcome |
| --- | --- | --- |
| `t=0` | Load price 100,000 VND with 60s TTL | Cache matches source |
| `t=1s` | DB updates price to 120,000 VND | Cache has not seen change yet |
| `t=5s` | User reads from cache | May still return 100,000 VND very quickly |
| `t=60s` | Old entry expires | Loader fetches new price if read source reflects update |

Reading the source directly avoids cache-induced staleness windows, yet still depends on primary vs. replica. Cache-aside, read-through, SWR, and multi-tier setups all require defining **allowable staleness**; TTL does not guarantee freshness throughout its duration.

### 7.1. Post-Write Invalidation

A common approach writes the source, waits for transaction commit, and deletes/updates the cache. This narrows the staleness window yet **does not eliminate every race**. For example:

1. Request A misses and starts loading version `v1`.
2. Request B writes `v2` cleanly and invalidates the entry.
3. Request A finishes late, writing `v1` back after invalidation.
4. New requests can read `v1` even though the DB holds `v2`.

For stronger consistency needs, evaluate versioned keys, version-checked conditional cache writes, ordered update controls, or reading the authoritative source directly at decision points. Never assume adding `@CacheEvict` resolves all multi-instance races.

### 7.2. Soft TTL and Hard TTL in SWR

Distinguish two boundaries clearly:

- **Soft TTL:** past this mark, an entry is eligible for refresh and considered stale.
- **Hard TTL:** past this mark, an entry may no longer be served even via fallback.

Suppose content has a 20-second soft TTL and 2-minute hard TTL. A read at second 35 can serve the 35-second-old copy while triggering a refresh if business-approved. Yet if the source changed at second 1, actual update visibility depends on more than soft TTL; measure when the new version appears. A hard TTL bounds only **cached copy age**, not whether the source stayed unchanged during that interval.

Never enable SWR by default for checkout prices, inventory confirmations, balances, or live access-control checks.

## 8. Caffeine, Redis, and Spring Cache: Practical Options

### 8.1. Caffeine: Convenient Local Read-Through

Caffeine offers `LoadingCache` to invoke a loader automatically on miss inside one JVM. Useful for hot reads that fit in heap where per-instance copies are acceptable.

```java
LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(productId -> repository.loadView(productId));

ProductView result = products.get("product-42");
```

Here `ProductView` and `repository` are application types/variables. `recordStats()` tracks cache statistics; `maximumSize` caps target entry count, not heap bytes. When concurrent threads hit `LoadingCache` for the same missed key, Caffeine coordinates the load, yet each JVM maintains a separate cache.

For hot-key refreshes, `refreshAfterWrite` makes entries eligible for refresh when accessed past the configured interval. It is not a scheduler sweeping every key every 30 seconds. Evaluate stale responses and refresh errors against the API contract.

### 8.2. Redis: Shared Cache, Application-Side Loader

Redis shares entries across instances, fitting workloads that must avoid duplicating the whole working set per JVM or require shared cache state. Still, a Redis `GET` miss does not query the DB automatically. A service can apply cache-aside or wrap an adapter presenting a read-through API:

```text
getProduct(id):
    key = cacheKey(tenant, locale, id)
    cached = redis.GET(key)
    if cached exists: return decode(cached)
    # Coordinate load / double-check if needed
    product = database.read(id)  # with deadline
    redis.SET(key, encode(product), EX=30)
    return product
```

This is simple illustrative pseudocode. Production designs handle exceptions, negative caching, concurrent misses, load caps, and write–load races. Redis also requires configuring `maxmemory`, eviction policies, connection pools, timeouts, security, and network bounds. Redis outages can send most traffic to the source: add bulkheads/rate limits to protect the DB.

### 8.3. Spring Cache: Consistent Interface, Provider-Driven Semantics

`@Cacheable` saves services from writing lookup/put boilerplate in every method:

```java
@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#productId")
    public ProductView findById(String productId) {
        return repository.loadView(productId);
    }
}
```

Spring Cache inspects the cache before calling the method; on miss, the method acts as the loader. It **does not turn Redis into a native read-through provider**. Hit times, TTL, sizing, eviction, and error handling depend on the `CacheManager`/provider.

With default Spring proxies, calling a `@Cacheable` method from **within the same object** can skip interception, bypassing the cache. `@Cacheable(sync = true)` requests coalescing for some same-key loads if supported by the provider, yet must not be treated as distributed single-flight across JVMs.

### 8.4. Selection Criteria Table

| Actual Conditions | Option to Try First | Caveats |
| --- | --- | --- |
| Few keys, heavy intra-JVM reuse, ultra-low hit latency needed | Local Caffeine | Heap bounds, GC, and cross-instance invalidation |
| Multiple instances needing shared working set | Redis + cache-aside/adapter | Network cost, Redis load, timeouts, cross-instance miss coalescing |
| Spring Boot wanting concise method-level rules | Spring Cache + matching provider | CacheManager setup, proxy boundaries, TTL, provider behavior |
| Hot keys demanding flat p99, bounded staleness acceptable | Refresh-ahead / SWR | Explicit freshness and refresh-QPS budgets |
| Huge traffic, high L1 hits, costly Redis hops | L1 Caffeine + L2 Redis | Multi-tier operational cost and staleness risk |
| Financial/permission/inventory decisions needing source truth | Read authoritative source at decision time | May still cache display views separately, never for final decisions |

Never choose an approach solely because it uses fewer annotations or looked fast in someone else's microbenchmark.

## 9. Process for Selecting and Verifying a Strategy

### Step 1. Define the Endpoint Contract

Document what data may be stale, required consistency level, whether fallbacks are allowed on source failure, latency percentiles, and measurement windows. For a catalog view API: "At 1,000 RPS, p95 ≤ 120 ms, 99% of updates visible within 30 seconds, origin QPS ≤ 200, and never serve stale over 2 minutes in degraded mode." All numbers are **illustrative target-setting examples**, not universal standards.

### Step 2. Profile Workload and Baseline

Measure average/peak/burst RPS, distinct key counts, hot-key skew, write rates, payload sizes, DB latency, replica lag, and source queries per miss. Use identical request sets when comparing strategies.

### Step 3. Test the Simplest Viable Option

If caching is unneeded, direct source reads minimize operational state. If load reduction is needed, test cache-aside or read-through with explicit TTL, size limits, invalidation, and loaders. Add refresh-ahead or L1+L2 only when measurements expose a specific bottleneck and the contract permits it.

### Step 4. Test Adverse Scenarios

Never stop at warm-cache benchmarks. Test:

1. **Cold start:** empty cache after deploy; can the source survive initial misses?
2. **Concurrent misses:** hot key expires; do instances issue duplicate loads?
3. **Bursts:** sudden RPS spikes; how do p95/p99 and connection pools respond?
4. **Write races:** new version written while old loads; does invalidation uphold the contract?
5. **Loader errors:** timeouts, HTTP 5xx, unreachable DB; are errors accidentally cached?
6. **Not found:** returns 404; is negative caching enabled and with what TTL?
7. **Cache failures:** Redis disconnects; do fallbacks overwhelm the source?
8. **Capacity pressure:** eviction, memory fragmentation, GC, network; how does hit rate shift?
9. **Refresh failures:** how long may stale serve, who alerts, and how do retries behave?

### Step 5. Monitor Performance, Freshness, Load, and Resources Together

| Group | Metrics to Watch |
| --- | --- |
| End-to-end latency | p50/p95/p99, timeouts, and error rates |
| Cache hit/miss | Hit rate by key/tier, miss rate, eviction, expiration |
| Data loading | Loader counts, duration p95/p99, failures, in-flight loads, single-flight waits |
| Source | Origin QPS, CPU, connection pool, retries, refresh QPS |
| Freshness | Entry age, `sourceVersion` vs. `servedVersion`, invalidation lag, stale rate |
| Resources | Caffeine heap/GC, Redis memory, network, client connections, buffers |

With two-tier caching, split **L1 hits**, **L2 hits after L1 miss**, and **origin misses**. A pretty overall hit rate can hide constant L1 thrashing where requests keep hitting Redis.

## 10. Scenario-Based Decision Table

**Scenario A — Article lookup:** featured articles change rarely, draw thousands of reads/sec, and tolerate ~1 minute update lag. Cache-aside or read-through suffices; if expirations spike p99, consider refresh-ahead/SWR with stale bounds and freshness metrics.

**Scenario B — Displayed pricing:** prices change occasionally; listing pages favor speed while checkout must use confirmed prices. Cache display pages within a freshness budget with post-update invalidation; at transaction decision time, verify the authoritative source.

**Scenario C — Search API with arbitrary filters:** nearly every request carries different filters, exploding key counts with minimal reuse. Cache-aside rarely helps much; bypass or cache only canonical/hot queries to avoid wasting memory and forcing evictions.

**Scenario D — Multi-region, multi-instance service:** heavy product reads; Caffeine L1 is fast yet instances drift into varying staleness. Consider shared Redis L2 with invalidation/versioning, measuring network overhead, replication costs, and blast radius during Redis outages.

**Scenario E — Access permission checks:** permission changes carry security impact. Never enable stale-if-error by default. Enforce strict freshness contracts; if unverifiable, fail closed or follow domain-approved rules.

## 11. Common Mistakes

- **Judging solely by hit rate:** a 95% hit rate can still yield terrible p99 from the 5% misses or DB timeouts.
- **Assuming read-through is faster algorithmically than cache-aside:** they differ mainly in who orchestrates miss loading.
- **Assuming Redis GET loads the DB automatically:** requires an external adapter/loader.
- **Enabling SWR without measuring freshness:** sleek latency bought with stale or contract-breaking data.
- **Stacking cache layers without an invalidation plan:** multiplies complexity and cross-tier version skew.
- **Assuming single-JVM single-flight works cluster-wide:** always verify actual synchronization scope.
- **Ignoring cache memory and refresh costs:** high hits can trade off huge heap, Redis RAM, or background QPS.
- **Summing component p95s:** total p95 does not equal the sum of component p95s; measure end-to-end request percentiles.

## 12. Self-Check

**Question 1.** Two services share identical Redis, TTLs, and DB. Service A implements `get → DB → put` manually; Service B calls a loader-backed `get(key)` adapter. Why can you not conclude Service B has lower latency?

*Hint:* Strategy names do not change network hops or source time. The structural difference is where miss/load logic lives.

**Question 2.** At 1,000 RPS with a 90% cache hit rate and 1 DB query per miss, what is the estimated average origin QPS before accounting for refreshes and retries?

*Hint:* `1,000 × (1 − 0.90) = 100 QPS`. Test concurrent misses to check for stampedes.

**Question 3.** A cache has 2 ms hit latency, 90 ms miss latency, and 90% hit rate. What is average latency under the two-bucket model, and can you deduce p99 from it?

*Hint:* `0.9 × 2 + 0.1 × 90 = 10.8 ms`. Never deduce p99 from averages.

**Question 4.** An L1 Caffeine + L2 Redis system shows low L1 hits while many requests hit L2. What should you measure before adding RAM to L1?

*Hint:* Key distribution, per-JVM working set, evictions, L2 network cost, GC, and why L1 hits are low.

**Question 5.** Why is refresh-ahead/SWR unsuitable by default for checking balances before money transfers?

*Hint:* The system may return stale copies fast yet violate transactional consistency requirements.

## Key Takeaways

Choose a read strategy using **data contracts and measurements**, never hit rates or line counts alone. Direct reads are simple yet load the source; cache-aside gives applications miss control; read-through centralizes loaders; refresh-ahead/SWR cuts source waits where staleness is permitted; L1 Caffeine + L2 Redis trims network hops on hot keys while raising sync and resource costs. For every choice, measure **hit/miss latency, end-to-end p95/p99, origin QPS, freshness, eviction, memory, and errors**, and align cache keys, TTL, invalidation, and stampede protection with business requirements.
