# TTL, Idle Expiration, and Eviction Policies

## 1. A Cache Is Intentional, Bounded Memory

Caches retain copies of data to reduce latency, lower database/service load, or avoid repeated computation. Cached data usually outlives a single request, making it part of the runtime resource budget.

A useful cache must answer four questions:

- How long is data retained?
- When is an entry considered stale or no longer used?
- When memory approaches capacity, which entries must be removed?
- When source data changes, how is the cache updated or invalidated?

TTL, idle expiration, and eviction are distinct mechanisms:

| Mechanism | Removal condition | Goal |
|---|---|---|
| TTL / expire after write | Time elapsed since write or refresh exceeded | Bound data staleness |
| Idle expiration / expire after access | Too long since last read or write | Remove infrequently used data |
| Size/weight eviction | Cache exceeds entry or weight limit | Keep memory usage within budget |
| Explicit invalidation | Event indicates data is no longer valid | Reflect changes from the source |
| Weak/soft reference collection | Garbage collector reclaims references per cache semantics | Allow GC to influence retention; not an exact budget |

An entry can be removed by any of these conditions. If both TTL and idle timeout are configured, the entry expires under whichever condition is reached first.

## 2. TTL: Bounding Age Since Write

TTL (time to live) typically expresses the maximum duration a value is considered valid from the time it is created or written into the cache.

Examples:

- Product metadata may use a 10-minute TTL.
- Features/configurations may use a shorter TTL if they change frequently.
- Country codes or infrequently changing reference data may use a longer TTL.
- Transient error results may be cached very briefly to prevent retry storms.

With expire-after-write, each write or replacement starts a new TTL interval. Simply reading an entry does not extend its TTL.

If an entry is written at time T0 with a 10-minute TTL, it expires after T0 + 10 minutes, even if read continuously throughout that period. This is a way to bound data age, not to measure popularity.

### 2.1. TTL is a stale-data budget

TTL should be chosen based on how much staleness the business tolerates:

- Can displayed data tolerate being a few minutes behind?
- Do access permissions or account state require near-real-time updates?
- When source data changes, is there active invalidation?
- When cache entries expire, how much load increases on the source?
- If the data source is unreachable, is serving stale values temporarily allowed?

A long TTL reduces load frequency but increases the window during which stale data may be returned. A short TTL improves freshness over time but increases miss rate, network/database load, and cache stampede risk.

TTL does not guarantee data is always fresh. If the source changes immediately after a cache write, the entry can still be stale until TTL expires or it is invalidated. If the business requires immediate reflection of changes, event-driven invalidation/versioning or reading the source directly for sensitive decisions is required.

## 3. Idle Expiration: Time Without Access

Idle expiration limits how long an entry is kept when nobody uses it. In Caffeine, expire-after-access counts from the most recent read or write.

For example, an entry has a 5-minute expire-after-access:

- Entry is written at 09:00.
- Read at 09:04.
- The idle expiration deadline shifts forward from that access.
- With no further reads or writes, the entry can expire after 5 minutes of idleness.

Idle expiration fits data that is only useful while actively used, such as session caches, active-tenant metadata, or per-session accessed objects.

### 3.1. Idle timeout is not TTL

If an entry is read continuously, expire-after-access can keep it alive for a very long time. Thus, idle timeout does not bound maximum age.

For example, a session cache has a 30-minute idle timeout, but the user remains active steadily for many hours. The entry stays alive across accesses. If policy requires sessions to expire absolutely after 8 hours, an absolute lifetime or separate expire-after-write/metadata expiry is needed.

A common combination:

- 8-hour TTL to cap maximum age.
- 30-minute idle timeout to evict inactive sessions.
- Explicit invalidation on logout, revocation, or permission change.

The entry is removed as soon as any limit is hit first.

### 3.2. Do reads refresh the idle timer?

This depends on the semantics of the cache implementation. With Caffeine, expire-after-access is reset when an entry is read or written. Some cache APIs have different policies or separate configuration options.

Do not assume every observation operation—such as iteration, stats, or metadata lookup—has the same effect on the idle timer. Read the contract of the cache in use and write tests for the expected behavior.

## 4. TTL and Idle Timeout in the Same Cache

Caffeine allows combining expire-after-write and expire-after-access. An entry expires when either deadline is reached.

Example:

~~~java
Cache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .expireAfterAccess(Duration.ofMinutes(2))
    .recordStats()
    .build();
~~~

Meaning:

- An entry cannot live longer than 10 minutes from its last write.
- An entry cannot remain idle for more than 2 minutes since its last access.
- Frequent reads do not bypass the 10-minute TTL.
- A new write resets the TTL and also updates the access timestamp.

This configuration fits when data needs a maximum age while inactive entries should be reclaimed early.

Do not pick durations by guesswork. Match them against freshness requirements, request rate, load cost, and average memory per entry.

## 5. Absolute Expiration and Business Expiration

Some data carries a business-determined expiration timestamp, such as signed URLs, vouchers, access tokens, or temporary permissions. This is absolute expiration.

For example, a token has a fixed `expiresAt` of 12:00. Reading the token at 11:59 must not extend its validity to 12:05. Therefore, expire-after-access cannot replace business expiration.

Expiration can be stored alongside the value:

~~~java
record CachedToken(Token token, Instant expiresAt) {
    boolean isExpired(Clock clock) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

On read, check business expiration before using it. The cache TTL is only a cleanup layer for expired entries; business logic must still reject overdue tokens even if the entry has not yet been physically reclaimed by the cache engine.

Use an injectable `Clock` in tests to control business time. For duration/timeout measurements within a process, use a monotonic clock such as `System.nanoTime` rather than a wall clock.

## 6. Logical Expiration vs. Physical Memory Reclamation

An entry can be logically expired without being removed from internal structures at the exact millisecond of the deadline.

Cache implementations typically perform maintenance during reads/writes, via a scheduler, or in batches to avoid a separate timer per entry. Caffeine uses amortized maintenance and can be configured with a scheduler to prompt expiration cleanup.

What must be distinguished:

- **Logically expired:** the entry is no longer returned as valid data.
- **Physically removed:** the entry has been deleted from cache structures and references can be reclaimed by GC if no other owner remains.

Therefore, do not assume memory drops immediately just because TTL has elapsed. If testing cleanup, use the cache's maintenance hook or wait for the scheduler per its contract, rather than sleeping an arbitrary amount and expecting GC to run.

Example configuring a scheduler with Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;
import java.time.Duration;

Cache<Key, Value> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(5))
    .scheduler(Scheduler.systemScheduler())
    .build();
~~~

A scheduler helps trigger cleanup of expired entries more promptly. It does not turn the cache into a real-time system and does not replace capacity bounds.

## 7. Eviction by Entry Count

TTL answers whether an entry is still valid in time. Size-based eviction answers whether the cache has room to keep a new entry.

Example:

~~~java
Cache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(15))
    .build();
~~~

When the cache exceeds its limit, the implementation selects entries to remove per its eviction policy. With Caffeine, the admission/eviction policy uses Window TinyLFU to balance recency and frequency, helping prevent scan workloads from pushing frequently used data out of the cache.

Do not interpret `maximumSize` as an exact byte limit. It bounds entry count. A 200-byte entry and an entry retaining a multi-megabyte object graph both count as one entry.

A size bound is an important safeguard even when TTL is configured. If entries are refreshed frequently or traffic continually creates new keys, TTL may not suffice to keep memory within budget.

## 8. Eviction by Weight and Memory Budget

When entries vary significantly in size, `maximumWeight` is more appropriate than `maximumSize`. The application provides a weigher to assign weight to each entry.

Example weighting by payload bytes:

~~~java
Cache<String, byte[]> payloads = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> value.length)
    .expireAfterAccess(Duration.ofMinutes(3))
    .build();
~~~

In this example, total maximum weight is roughly 64 MiB of payload as calculated by the application. This is not an exact measurement of the entire heap:

- Excludes object headers and references.
- Excludes keys, wrappers, map nodes, and cache metadata.
- Excludes other objects referenced by the value.
- Excludes temporary allocations during load/serialization.
- Excludes allocator or related native resource overhead.

If a real memory budget is needed, estimate per-entry overhead, measure heap histograms/JFR, and leave headroom for GC, in-flight requests, and other structures.

A weigher should be cheap, deterministic, and side-effect-free. Weight should reflect the relative cost the application wants to control; avoid expensive computation or remote calls inside a weigher.

## 9. Eviction Policies: LRU, LFU, and Admission

Eviction policies typically use access signals to decide which entries should stay:

- **LRU (Least Recently Used):** prioritizes keeping recently used entries; entries unaccessed for a long time are more likely to be evicted.
- **LFU (Least Frequently Used):** prioritizes keeping entries with high access frequency.
- **Segmented/adaptive policies:** combine recency and frequency to adapt to workloads.
- **Admission policy:** decides whether a new entry deserves space before evicting an old entry.

LRU can fit temporal locality well, but is easily polluted by large scans. LFU can retain historically popular keys for too long when workloads shift. Caffeine uses Window TinyLFU to combine frequency-based admission with a recency window.

No single policy is optimal for every workload. Measure actual hit rate, miss rate, eviction count, load cost, and key distribution.

### 9.1. Scan pollution

A batch job may read millions of keys only once. If the cache uses a policy based solely on most recent access, scan data can push hot entries out of the cache.

Ways to reduce impact:

- Separate batch workload caches from latency-sensitive request caches.
- Do not cache single-use results.
- Use an admission policy so new entries must prove usefulness before claiming capacity.
- Limit cache size separately per data class.
- Compare hit rates by route/tenant/resource type.

## 10. Cache Keys and Data Scope

A cache key must fully represent every factor that alters the result.

For example, a product result may depend on `productId`, `locale`, `currency`, `tenant`, or permission scope. If the key contains only `productId`, one tenant may receive cached data belonging to another tenant.

Check:

- Does the key include all business parameters?
- Does it distinguish tenant/principal when responses differ?
- Is there a version/schema in the key when formats change?
- Is canonicalization applied for case, Unicode, or query parameters?
- Does the key contain secrets or personal data that should not appear in logs/metrics?

A wrong key can cause correctness bugs or cross-tenant data leaks. A short TTL does not fix a key missing dimensions.

## 11. Cache Invalidation When Source Data Changes

TTL is a fallback mechanism for freshness; explicit invalidation reflects changes sooner.

Strategies:

- **Write-through:** write to the source and update the cache in the same flow.
- **Write-around:** write to the source and remove the cache entry so the next read reloads it.
- **Event-driven invalidation:** receive change events and invalidate related keys.
- **Versioned key:** attach a version to the key so new data uses a new namespace.
- **Short TTL:** accept update lag within a clear budget.

Example:

~~~java
productCache.invalidate(productId);
~~~

Invalidation should occur after the source change has committed successfully. If invalidated beforehand and the transaction rolls back, the cache may reload old values while the transaction is incomplete; if invalidated too late, callers may continue reading stale values.

With event-driven invalidation, events can be delayed or lost. You need idempotency, retries, versioning, or TTL as a final backstop.

## 12. Refresh Differs from Expiration

Expiration removes an entry from the cache when its deadline ends. Refresh proactively loads a new value while potentially keeping the old value to serve callers.

In Caffeine, refresh-after-write is a threshold enabling refresh when an entry is accessed; it does not automatically spawn a background refresh for every key. The cache must be accessed to trigger refresh. While the new load runs, the implementation may continue returning the old value per cache semantics.

Example:

~~~java
LoadingCache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofMinutes(2))
    .expireAfterWrite(Duration.ofMinutes(10))
    .build(this::loadProduct);
~~~

Here:

- After 2 minutes, the next access can trigger a refresh.
- The old value may be used during the refresh per contract.
- After 10 minutes, the entry expires if not updated.
- A refresh failure must not be treated as fresh data; log/metric it and decide whether the stale value may continue to be used.

Refresh is appropriate when short-term stale values are acceptable and new loads can run asynchronously. For authorization, balances, or strongly consistent data, do not use stale-while-refresh if business rules prohibit it.

## 13. Cache Stampedes and Synchronized Expiration

If many requests concurrently need a key whose TTL just expired, all of them may load the source simultaneously. This is a cache stampede or thundering herd.

Consequences:

- Database/service receives a burst of simultaneous requests.
- Downstream connection pools fill up.
- Request latency climbs and timeouts cascade.
- Retries amplify load further.
- Multiple identical results are produced and discarded.

Mitigations:

- Use atomic per-key loading/single-flight so one load serves multiple waiters.
- Add jitter to TTL so keys do not expire simultaneously.
- Use refresh ahead of hard expiry if stale values are acceptable.
- Bound loader concurrency and queues.
- Use timeouts, circuit breakers, and retries with backoff.
- Short-term negative caching for errors/not-found if appropriate.

Do not synchronize across the entire cache when only per-key coordination is needed. One slow key should not block loading other keys.

### 13.1. Single-flight example with Caffeine

~~~java
Cache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .build();

Product product = products.get(productId, this::loadProduct);
~~~

The cache API `get` with a mapping function coordinates computation for the same key per Caffeine's contract. The loader must have a timeout and must not block indefinitely. If the loader calls another service, bound concurrency and observe latency/failures separately.

## 14. Jitter to Spread Out Expiration Times

If thousands of entries are populated in a batch with the same 10-minute TTL, they can expire close together. Adding jitter spreads out expiry times.

For example, choosing a random TTL between 8–12 minutes instead of a fixed 10 minutes. Jitter needs clear bounds and must not exceed the maximum allowed freshness budget.

For data with a hard business expiration, jitter must not extend the valid deadline. You can shorten cache retention before hard expiry, but never use jitter to serve data after it has expired under business rules.

## 15. Negative Caching

Negative caching stores "does not exist" or certain transient error results to avoid repeatedly querying the source for the same key.

Examples:

- Non-existent product ID: cache not-found for a short duration.
- Transient DNS lookup failure: cache failure very briefly if retry storms are a risk.
- Permission denied: requires caution since permissions can change quickly and results depend on the principal.

Do not use the same TTL for positive and negative results if semantics differ. Do not cache 5xx errors or timeouts for too long; the dependency may have recovered. Negative cache keys must include tenant/principal if results depend on identity.

## 16. Cache Memory Is Long-Lived Data

Cache entries hold references to keys, values, and the entire object graph referenced by values. A small object can retain a large graph via collections, byte arrays, classloaders, or callbacks.

Memory budgets should account for:

- Maximum entry count.
- Average and high-percentile value sizes.
- Keys and object wrappers.
- Cache metadata, map nodes, and policy bookkeeping.
- Temporary objects during load/refresh.
- Concurrent in-flight loads.
- Headroom for heap and GC.

Do not set cache `maximumSize` to a large number and ignore the memory profile. If values vary in size, `maximumWeight` by byte estimate is usually more suitable.

### 16.1. A cache is not unbounded storage

A `ConcurrentHashMap` does not inherently have TTL, maximum size, or eviction. If using a map as a cache, the application must implement expiration, capacity bounds, concurrency, and cleanup itself. Missing any of those can turn the map into a source of unbounded memory retention.

### 16.2. Weak and soft references

Weak/soft references have different semantics from TTL and capacity:

- Weak references allow GC to reclaim objects when no strong references remain.
- Soft references grant GC authority to reclaim under memory pressure; reclamation timing is non-deterministic.
- Outcomes can vary across runtimes and workloads.

Do not use `SoftReference` as a primary memory budget or eviction policy. The application cannot control exact reclamation timing and may face unpredictable cache behavior. Use explicit size/weight bounds to control retention.

## 17. Local Caches vs. Distributed Caches

Local in-memory caches have low latency, but exist only within a single process. Each instance may hold a different version of the same key.

Distributed caches share data across multiple instances, but carry network latency, serialization, connection pools, and distinct failure modes.

| Attribute | Local cache | Distributed cache |
|---|---|---|
| Latency | Very low | Has network hops |
| Scope | Single process | Multiple processes/instances |
| Memory | Service heap or native memory | Cache cluster memory |
| Invalidation | Local events or write path | Requires broadcast/version/events |
| Failure | Process restart loses cache | Network/cluster outage |
| Consistency | Easily skewed across instances | Depends on protocol and topology |
| Resource cost | Application heap/GC | Connections, serialization, and remote quotas |

A system may use a local L1 and distributed L2. In that case, define TTL at each tier, invalidation propagation, and versioning to prevent L1 from holding stale data after L2 updates.

## 18. Eviction Does Not Replace Invalidation

Eviction is typically a capacity or policy decision; it does not mean data changed at the source. Invalidation is a correctness decision.

For example, a user has a permission revoked. Waiting for LRU eviction or TTL can leave old permissions active for too long. You must invalidate the key or use versioning/authorization checks at decision time.

Conversely, invalidation does not control memory if the cache continuously receives new keys. Both are needed:

- Invalidation/TTL to manage freshness.
- Size/weight eviction to manage capacity.

## 19. Observability for TTL and Eviction

Useful metrics:

| Metric | Meaning |
|---|---|
| `cache_size` | Current entry count |
| `cache_estimated_weight` | Total weight per weigher |
| `cache_hit_total` | Hit count |
| `cache_miss_total` | Miss count |
| `cache_hit_rate` | Hit ratio |
| `cache_eviction_total` | Evicted entry count |
| `cache_expiration_total` | Expired entry count |
| `cache_load_success_total` | Successful load count |
| `cache_load_failure_total` | Failed load count |
| `cache_load_duration` | Load duration |
| `cache_refresh_total` | Refresh count |
| `cache_refresh_failure_total` | Failed refreshes |
| `cache_invalidation_total` | Explicit invalidation count |
| `cache_load_inflight` | Currently running loaders |
| `cache_stale_served_total` | Stale values served if that policy exists |

Caffeine has `recordStats` to provide basic cache statistics. Metrics for stale serving, business expiration, or version mismatches usually need instrumentation at the application layer.

Do not use cache keys, user IDs, or full URLs as metric labels. Use cache name, data class, and bounded operation types to prevent cardinality explosion.

### 19.1. Reading metrics together

- High hit rate but continuously rising heap: entries may be too large or the cache lacks a weight bound.
- Rising misses alongside load duration: data source is slow or TTL is too short.
- High evictions with cache size always near max: capacity may be too small or workload has scan pollution.
- Spikes in expirations: synchronized TTLs or batch warm-up.
- Rising load failures and high in-flight loads: downstream may be overloaded.
- Low hit rate with high eviction: unsuitable policy or low key locality.

A high hit rate alone does not prove a cache is effective. Factor in memory cost, stale-data risk, and load cost.

## 20. Testing Time and Eviction

Do not use long `Thread.sleep` calls to test TTL because tests become slow and dependent on the machine scheduler.

With Caffeine, pass a custom `Ticker` in tests to advance simulated time. This enables deterministic testing of expire-after-write and expire-after-access. After advancing time, invoke cache maintenance via the appropriate API if the test needs to verify physical cleanup.

Cases to test:

1. Entries not yet past TTL are still returned.
2. Entries past expire-after-write are no longer returned.
3. Reads extend idle expiration but do not extend write TTL.
4. Entries past idle timeout are removed even if total TTL has not expired.
5. Exceeding size/weight limits triggers eviction.
6. Explicit invalidation removes the target key.
7. Loader errors do not store failed values as successes.
8. Multiple concurrent requests for the same key do not trigger load storms outside policy.
9. Refresh failures do not overwrite good values with error data.
10. Application-owned schedulers or executors are shut down by their owner when the service terminates.

Test business expiration separately from cache TTL. An entry may still reside in the cache yet be past its business deadline.
## 21. Example Cache Configuration by Freshness and Memory Budget

Combined example:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> value.length)
    .expireAfterWrite(Duration.ofMinutes(10))
    .expireAfterAccess(Duration.ofMinutes(2))
    .recordStats()
    .build();
~~~

How to read the policy:

- Payloads live no longer than 10 minutes from last write.
- Payloads are not kept if idle for over 2 minutes.
- Total payload weight is bounded at 64 MiB.
- Stats are enabled to observe hit/miss/eviction/load.

Weight covers payload bytes only; actual heap will be higher due to keys, array headers, cache metadata, and other objects. Set the budget lower than the actual memory limit and measure under representative load.

Do not apply the same policy to every cache. Session caches, product catalogs, authorization decisions, and binary payloads have different freshness, security, and size distributions.

## 22. Common Mistakes

- **Setting only TTL:** the cache can still exceed its memory budget when keys change continuously.
- **Setting only `maximumSize`:** data can live too long and become stale.
- **Using expire-after-access for hard expiration:** continuously read entries can live indefinitely.
- **Using expire-after-write for idle cleanup:** rarely used entries hold space until TTL expires.
- **Assuming logical expiration means instant physical cleanup:** references may remain until maintenance/GC.
- **Using `maximumSize` for wildly varying value sizes:** entry count does not reflect byte retention.
- **Using `SoftReference` as a capacity policy:** GC collection timing is unpredictable.
- **Too short a TTL:** misses and source load increase, easily causing stampedes.
- **Too long a TTL:** stale data persists beyond the business budget.
- **Assuming refresh is a background scheduler for all keys:** refresh-after-write typically requires an access to trigger.
- **No single-flight:** concurrent misses trigger duplicate loads.
- **No jitter:** many entries expire simultaneously.
- **Cache keys missing tenant/locale/version:** returning wrong data or leaking data across scopes.
- **Relying solely on eviction for revocations:** sensitive data may still be served after permissions change.
- **Not observing loaders and eviction:** blind to whether the cache reduces load or merely shifts the bottleneck to memory.

## 23. TTL and Eviction Design Checklist

- [ ] Define freshness/staleness budgets for each data type.
- [ ] Use expire-after-write when maximum age must be bounded.
- [ ] Use expire-after-access when idle entries should be removed.
- [ ] Combine TTL and idle timeout if both conditions are meaningful.
- [ ] Use separate business expiration for tokens/permissions/vouchers with hard deadlines.
- [ ] Set `maximumSize` or `maximumWeight` to bound retention.
- [ ] Estimate overhead beyond payload and leave headroom for heap/GC.
- [ ] Choose eviction/admission policy based on workload and scan patterns.
- [ ] Have explicit invalidation for source changes needing early reflection.
- [ ] Have single-flight, timeouts, and concurrency bounds for loaders.
- [ ] Add TTL jitter if many entries risk expiring together.
- [ ] Distinguish refresh, expiration, and invalidation.
- [ ] Do not use weak/soft references instead of capacity bounds.
- [ ] Control key scope by tenant, locale, permission, and version.
- [ ] Track hit/miss, load, eviction, expiration, weight, and stale serving.
- [ ] Test time using a simulated clock/ticker instead of long sleeps.
- [ ] Test stampedes, invalidation, refresh failures, and memory plateaus.

## 24. Guiding Principles

TTL bounds data age from write time; idle expiration bounds time without access; size/weight eviction keeps the cache within its memory budget. These three mechanisms complement one another and do not replace explicit invalidation when correctness requires prompt updates.

Choose TTL per freshness budget, idle timeout per access pattern, capacity per memory budget, and eviction policy per workload. Then verify with hit/miss, load latency, eviction, memory profiles, and controllable time tests. A cache is safe only when data is retained for the right duration, within the right key scope, and within resource limits the service can sustain.
