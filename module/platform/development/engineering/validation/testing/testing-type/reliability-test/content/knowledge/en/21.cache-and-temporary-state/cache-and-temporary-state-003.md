# Cache Stampede When Multiple Requests Rebuild Data Simultaneously

Cache reduces load on databases and dependencies by temporarily storing results so multiple requests can read them quickly. However, when a cache key expires or is lost while many requests need that data at the same time, those requests can simultaneously query the data source and rebuild the same value. This phenomenon is called a **cache stampede**. It can turn an ordinary cache miss into a sudden load spike on the database, increasing latency, exhausting connection pools, triggering cascading retries, and causing widespread service degradation.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, which focuses on SLIs/SLOs, long-running soak tests, fault injection, failover, and post-incident recovery. Within the Cache and Temporary State chapter, it explores how cache stampedes arise when multiple requests rebuild data simultaneously, how to detect and bound their impact, and how to design tests verifying that the system still protects dependencies when the cache expires, is cleared, or becomes unreachable.

## 1. What Is a Cache Stampede?

A cache stampede occurs when multiple requests simultaneously receive a cache miss for one or more keys that are expensive to rebuild, and then concurrently execute the same read or computation against the origin. For example, an aggregation page takes 2 seconds querying multiple tables and computing results. Its cache expires. If 2,000 requests arrive in a short window and all query the database to rebuild the exact same result, the database may receive 2,000 heavy queries instead of one.

A typical sequence of events:

1. A key is actively read from the cache by many requests.
2. The key's TTL expires or the cache entry is evicted.
3. Multiple requests concurrently read the same key and all experience misses.
4. Every request calls the data source or runs the rebuild computation.
5. Dependency load spikes abruptly, slowing down or timing out queries.
6. Request retries add more load; other keys begin missing as well.
7. The service may lose the ability to serve even requests unrelated to the original key.

The danger is that cache stampedes typically happen at the exact moment the cache stops absorbing load. The data source must shoulder concurrent load from requests that were expected to be served from cache.

### 1.1. Distinguishing Cache Stampede from Ordinary Cache Misses

A single cache miss is normal behavior: a key does not exist yet, expired, or was not cached; one request queries the origin and may store the new result. A cache stampede is a concurrency and amplification problem: many requests concurrently rebuild the same data within a short time window.

| Scenario | Characteristics | Typical Impact |
|---|---|---|
| Ordinary cache miss | One or a few requests rebuild a key | Small load increase, usually within capacity |
| Cache stampede | Many requests concurrently rebuild the same key | Origin load scales with concurrency |
| Cache avalanche | Many keys expire or are lost simultaneously | Broad groups of data miss at once, widespread load surge |
| Cache penetration | Requests repeatedly ask for nonexistent or uncacheable keys | Origin is queried repeatedly for missing data |
| Hot key | A key with a very high access rate | One entry or partition becomes a hotspot; missing can trigger a stampede |

These phenomena can combine. For example, a deployment flushes many cache keys (avalanche), among which a few keys have very high traffic (hot keys) and together trigger a stampede.

## 2. Why Do Multiple Requests Rebuild the Same Key?

### 2.1. Uniform TTLs

If many keys are created in the same batch with identical TTLs, they may expire nearly simultaneously. If traffic fluctuates periodically, many requests will hit those keys at the same time.

For example, a warm-up job populates cache for 5,000 products at 09:00, all with a 30-minute TTL. Around 09:30, a large number of keys expire within the same window. If many product pages are accessed frequently, the data source can take a heavy burst.

### 2.2. A Key with High Fan-In

One key may be read by multiple endpoints or many users simultaneously—such as pricing configuration, permission lists, tenant metadata, or aggregated dashboard data. When the key expires, all consumers may rebuild it together.

High fan-in allows a single key to generate greater load than many rarely accessed keys. Therefore, total cache miss count alone may not reflect true risk; miss requests should be measured per key or hot-key group in controlled logging/tracing.

### 2.3. Cache Cold Start or Cache Flush

When a service restarts, new nodes scale out, a cache cluster fails over, or the cache is flushed, many keys lack data. Normal traffic becomes heavy cold-cache load. If all instances warm up a key list in the exact same order, they can create an additional query burst.

### 2.4. Data Source Failures Preventing Cache Rebuild

If the database slows down or fails while many requests are missing, requests may keep retrying. If every retry queries the origin without bounds, load keeps growing even while the dependency is losing capacity. A cache stampede can turn into a retry storm.

### 2.5. Multiple Instances Lacking Shared Coordination

A service running 20 instances might use separate local caches. Even if each instance has internal singleflight, all 20 instances can still rebuild the same key, creating 20 origin queries. If the cache is distributed while locks reside only in process memory, they fail to coordinate across nodes as well.

## 3. Load Model During a Cache Stampede

Suppose a key receives $N$ requests in a short window. Without coordination, each request can issue an origin query. The number of rebuild queries can then approach $N$, depending on arrival timing, query duration, and whether the cache is written before other requests check it.

With singleflight inside one process, concurrent requests for the same key can wait on one rebuild task. Origin queries in that process drop toward 1 per miss wave. However, if there are $M$ independent instances, origin queries can still approach $M$ for the same miss wave.

Illustrative example:

| Configuration | Concurrent Requests | Instances | Estimated Rebuild Queries |
|---|---:|---:|---:|
| No coordination | 1,000 | 1 | Can approach 1,000 |
| Local singleflight | 1,000 | 1 | Near 1 |
| Local singleflight | 1,000 | 10 | Can approach 10 |
| Proper distributed coordination | 1,000 | 10 | Near 1 per key within shared lock scope |

This is a simplified model to understand amplification. Actual numbers also depend on cache write latency, origin query duration, key distribution, retries, lock expiry, and requests arriving while the value is being written.

### 3.1. Load on the Data Source

If a rebuild query consumes 100 ms of database CPU and reads 20 MB of data, 500 concurrent queries put intense pressure on CPU, I/O, connection pools, and network. As the database slows down, each query takes longer; the window during which other requests still observe a cache miss also widens. This forms an amplification loop: more misses, longer queries, higher concurrency, and rising timeouts.

### 3.2. Queues and Concurrency

If request handlers spawn a rebuild task per cache miss, origin work concurrency can grow with incoming requests. An unbounded queue can turn a stampede into a massive backlog. Bounded queues and backpressure protect the origin, though policies must specify how requests wait, get rejected, or receive stale data.

## 4. Strategies to Prevent Cache Stampedes

No single measure fits every cache type. Choose based on data criticality, permitted staleness, rebuild cost, multi-instance scope, and origin load tolerance.

### 4.1. Request Coalescing / Singleflight

Request coalescing merges concurrent requests for the same key into a single rebuild operation. The first request starts querying the origin; later requests wait for the same result. Once the new value is ready, the result is shared across waiting requests.

Advantages:

- Reduces duplicate origin queries for the same key.
- Needs no distributed lock when scoped to a single process.
- Easy to apply to data-fetching or computation functions whose results can be shared.

Limitations:

- In-memory singleflight coordinates requests only within the same process.
- If the rebuild task hangs, all waiting requests can be held up.
- Individual waiter cancellation must be handled without accidentally canceling the shared task while other waiters still need the result.
- Timeouts and concurrency of leader tasks must be bounded.

A solid design maps cache keys to an in-flight future/promise. The first request creates the future; subsequent requests join and await it. Upon completion or error, the coordination entry is cleaned up properly so the next miss can retry.

### 4.2. Distributed Lock or Lease

When multiple instances share a cache key and data source, a distributed lock can ensure only one instance has the right to rebuild a key at a time. The lock-holding instance executes the query; other instances wait, re-read the cache after a brief pause, or serve a stale value if policy permits.

A lock requires:

- A lock key tied to the cache key or resource group.
- A unique owner token so only the owner can release the lock.
- A lease/TTL so locks do not persist forever if the owner crashes.
- Lock wait timeouts and limits on waiter counts.
- Fencing or versioning to prevent an old owner from overwriting newer results after lease expiration.
- Fallback behavior when the lock service is unavailable.

Do not use a naive `SETNX` followed by unconditionally deleting the lock key. If owner A's lease expires and owner B acquires a new lock, slow owner A could delete B's lock or write stale results. Owner tokens and fencing/versioning prevent this behavior.

### 4.3. Stale-While-Revalidate

Stale-while-revalidate retains the old value for a grace period after soft expiration. Requests can receive the stale value while a single background task rebuilds fresh data. Once ready, the cache is updated.

This model works when business rules tolerate bounded staleness—such as product catalogs, display configurations, or aggregated dashboards. It is unsuitable when immediate correctness is required, such as balances, sensitive access permissions, or transaction states where stale values cause business errors.

Distinguish between:

- **Fresh TTL:** duration for which the value is considered fresh.
- **Stale grace:** window during which the stale value may still be served.
- **Hard expiry:** point beyond which stale serving is prohibited and a rebuild or error is required.

If the origin does not recover before hard expiry, define clear behavior: controlled rejection, appropriate error, or approved fallback. Do not keep serving stale data indefinitely without limits.

### 4.4. TTL Jitter

TTL jitter adds random variation to cache lifetimes so keys do not expire simultaneously. For instance, instead of giving all keys a 30-minute TTL, pick a TTL within a range around the target duration.

Jitter reduces cache avalanches when many keys are created together. It does not prevent many requests from hitting a single hot key when that key expires. Thus, jitter is usually combined with singleflight, stale-while-revalidate, or locking.

Jitter needs an appropriate seed/bounds for testability. If jitter is too wide, data freshness may fail requirements; if too narrow, keys still expire in clusters.

### 4.5. Probabilistic Early Expiration

Probabilistic early expiration chooses to refresh a key before its hard TTL expires based on a probability that rises with proximity to expiration and rebuild cost. This spreads out refresh timing rather than waiting for all requests to hit a cache miss together.

An illustrative formula triggers early refresh when a random value meets a condition based on remaining time and estimated rebuild cost. Algorithm variants differ; no single formula suits every cache. Ensure early refreshes remain coordinated so multiple requests do not launch simultaneous refreshes.

### 4.6. Background Refresh and Cache Warming

A background worker can refresh critical keys before expiration or upon receiving invalidation events. This spares user requests from waiting on rebuilds. However, refreshing too many keys can create substantial background load, especially after deploys or cache cluster restarts.

Cache warming should:

- Choose key sets based on access frequency and criticality.
- Bound concurrency and origin call rate.
- Stagger refresh schedules to avoid all instances running simultaneously.
- Enforce deadlines and retry budgets.
- Pause or throttle down when dependencies degrade.
- Log keys that fail to warm and define fallbacks.

## 5. Comparing Strategies and Combining Them

| Strategy | Coordination Scope | Advantages | Limitations / Conditions |
|---|---|---|---|
| Singleflight | Single process | Simple, cuts duplicate queries within an instance | Does not coordinate across multiple instances |
| Distributed lock/lease | Multiple processes/nodes | One owner rebuilds a key within lock scope | Must handle leases, fencing, lock service failure |
| Stale-while-revalidate | Cache and request path | Keeps latency low during background refresh | Only usable when business permits stale data |
| TTL jitter | Multiple keys | Spreads out expirations | Does not solve stampedes on a single hot key |
| Probabilistic early refresh | Single key or key group | Refreshes before hard expiration | Requires probability tuning and refresh coordination |
| Background warming | Background worker/job | Proactively refreshes important data | Can create background load and warm-up bursts |
| Rate limit/bulkhead | Dependency or key group | Caps maximum load on origin | Requests may have to wait, get stale data, or be rejected |

In practice, designs combine multiple measures. For example, TTL jitter reduces simultaneous expirations; stale-while-revalidate preserves UX; in-process singleflight eliminates local duplication; distributed leases coordinate across instances; and semaphores cap database concurrency.

## 6. Designing Behavior When Rebuild Fails

Preventing stampedes is not enough if the rebuild task itself can fail. Define cache state and request behavior when the data source times out, errors, or is inconsistent.

Questions to answer:

- Can old values still be served, and for how long?
- If the rebuild leader fails, do waiters fail immediately or retry?
- Is a waiter allowed to become the next leader?
- Are locks released on exceptions or process crashes?
- Are retry counts and total retry duration bounded?
- If multiple instances lose the lock service together, will they query the origin simultaneously?
- Are new cache entries written atomically to prevent partial values?
- How do we stop old results from overwriting newer ones?

### 6.1. Bounded Retries and Backoff

Retries must have attempt limits, deadlines, and jittered backoff. Do not let all waiters independently retry the origin when a leader fails. A coordination mechanism can designate a single subsequent rebuild while other requests receive stale data or controlled errors.

If a dependency returns 503 or times out, retrying immediately can worsen overload. Circuit breakers and bulkheads keep a burst of cache misses from exhausting connection pools or workers needed by other features.

### 6.2. Per-Key and System-Wide Concurrency Limits

Singleflight limits work to one task per key, yet if 10,000 distinct keys miss at once, the system can still spawn 10,000 rebuild tasks. Enforce both:

- Per-key limits to stop duplicate work for a single key.
- Global or per-dependency limits to protect the origin.
- Bounded queues with rejection/backpressure policies.
- Prioritization for critical keys or core business functions.
- Limits on waiter counts and wait duration.

### 6.3. Atomic Cache Writes and Stale Overwrite Protection

A slow rebuild task may finish after a newer task and overwrite the cache with stale data. Use versions, source sequences, generation tokens, or compare-and-set to accept only newer results.

When a lock lease expires, the old owner may still be running. Monotonically increasing fencing tokens issued per lock grant allow the cache/storage to reject writes from stale owners. Relying solely on lock TTL without write-permission checks leaves race conditions open.

## 7. Measuring Cache Stampedes

Do not measure cache hit ratio alone. A system with a 99% hit ratio can still suffer a severe stampede on a hot key if the 1% misses concentrate within a few seconds. Measure concurrency, origin load, and business outcomes.

### 7.1. Key Metrics

| Group | Metrics | Meaning |
|---|---|---|
| Cache | Hit, miss, stale hit, eviction, expiration | How many requests is the cache serving and why do misses happen? |
| Rebuild | Rebuild started/completed/failed, duration | How many rebuilds run and how long do they take? |
| Coalescing | Waiter count, coalesced request count, singleflight leader count | How many requests are merged into one rebuild? |
| Lock | Lock acquire success/failure, wait time, lease expiry, fencing rejection | Is coordination operating stably? |
| Dependency | Query rate, connection pool, CPU, I/O, timeout, 5xx | Is the origin experiencing load amplification? |
| Queue | Pending rebuild, queue age, worker saturation | Is rebuild work piling up? |
| User-facing | Request success, p95/p99 latency, timeout, stale response | Are users impacted? |
| Correctness | Version regression, stale overwrite, duplicate rebuild side effect | Is data stale or written wrongly? |

Avoid using full cache keys as metric labels when key cardinality is high or keys contain sensitive data. Group by namespace, data type, hotness tier, or endpoint; use sampled traces/logs to investigate specific keys.

### 7.2. Measuring Load Amplification

A useful metric is the number of origin calls per logical cache rebuild. If a key refreshes once while 1,000 requests receive the result, amplification is low. If 1,000 requests trigger 1,000 origin queries, amplification is high.

We can define:

\[
Amplification = \frac{\text{Origin calls for rebuild}}{\text{Necessary logical refreshes}}
\]

The denominator must be defined per key/version and time window. A key may legitimately need multiple refreshes if the source changes during attempts; not all valid refreshes are duplicates.

### 7.3. Hot-Key Analysis

Measure request distributions by key or key group in sampled traces. Look for keys with high fan-in, long rebuild durations, and large waiter counts. Per-key analysis distinguishes whether one hot key triggered the stampede or many keys expired together.

Never place customer IDs or cache values containing personal information into metrics. Use test IDs/hashes and limit retention on detailed logs.

## 8. Designing SLIs/SLOs for Cache and Dependencies

SLIs must reflect user concerns while identifying whether cache stampedes impair data sources and core functionality.

Example SLIs:

- Share of valid requests completing within deadline.
- p95/p99 latency of cached endpoints.
- Share of requests served from cache or policy-compliant stale cache.
- Share of logical rebuilds completing successfully.
- Share of rebuilds generating duplicate origin queries within threshold.
- Share of requests hitting dependencies during cache expiration windows.

Do not set an SLO solely on hit ratio. High hit ratios do not guarantee correctness or latency; hit ratio drops can be normal when new keys are created. SLOs should bind to specific endpoints and data types.

### 8.1. Freshness and Stale Response SLOs

If stale-while-revalidate is used, define the maximum allowed age of served data. For example, product catalogs might tolerate up to 2 minutes of staleness; access permissions or balances might disallow stale data per business policy.

Measure `data_age` or source version on responses. A stale hit counts as compliant only when data age is within bounds and the data type permits it.

### 8.2. Dependency Protection SLOs

Set concurrency, query rate, or CPU budgets for rebuild tasks. During a cache stampede, dependencies must not lose capacity reserved for core transactions. Monitor latency of both cached and non-cached features to detect spreading incidents.

## 9. Designing Fault Injection for Cache Stampedes

Fault injection should create concurrent cache-miss conditions in a controlled manner, then verify that the system reduces rebuild counts and keeps dependencies within limits. Use test namespaces/tenants, isolated keys, and controllable data sources.

### 9.1. Core Scenarios

| Scenario | How to Induce Condition | What to Verify |
|---|---|---|
| Single hot key expires | Set short TTL on a key with high concurrent traffic | Rebuild count, waiters, latency, and origin queries |
| Many keys expire simultaneously | Create batch keys with identical TTLs | Cache avalanche, global concurrency, and dependency saturation |
| Cache cluster restart | Clear state on test cache node | Cold start, warm-up rate, and origin load |
| Cache unavailable | Reject cache connections for a bounded time | Does fallback create a bypass storm? |
| Slow rebuild leader | Increase origin latency for one key | Waiter timeouts, lock lease, and stale policy |
| Rebuild leader crash | Stop process holding the lock | Lease expiry, new leader, and duplicate rebuilds |
| Lock service unavailable | Fail lock dependency in test environment | Does fallback open a flood to the origin? |
| Rebuild failure | Have origin return 5xx/timeout | Retry budget, stale responses, and circuit breaker |
| Late old owner completion | Slow rebuild A, let lease expire, let B rebuild | Does fencing/versioning prevent stale overwrites? |
| Multi-instance deployment | Boot multiple nodes simultaneously with empty cache | Is warm-up staggered and rate-limited? |

### 9.2. Testing Singleflight in a Single Instance

1. Create a test key not yet in cache.
2. Send a concurrent request burst to the same instance.
3. Slow down the rebuild function to hold requests inside the same miss window.
4. Count origin calls and concurrent waiters.
5. Verify only one rebuild leader runs for that key per process.
6. Verify all requests receive accurate results or defined error behavior.

Do not rely solely on "singleflight joined" logs. Cross-check origin query counts and the version written to cache.

### 9.3. Testing Multi-Instance Coordination

Run multiple instances after a shared cache miss. Verify whether local singleflight spawns one leader per instance. If the goal is one cluster-wide rebuild, test the distributed coordination mechanism.

Inject faults into the lock service or crash the owner process. Confirm the lease expires automatically, a new owner is elected, the old owner cannot overwrite newer data, and the dependency remains protected when the lock service fails.

### 9.4. Testing Stale-While-Revalidate

Create an entry with a soft TTL and stale grace window. After soft TTL expires, send a burst of requests. Confirm requests receive stale values within allowed bounds while only one refresh executes. After refresh succeeds, confirm the new version is served. After hard expiry, verify fallback or error behavior per contract.

### 9.5. Testing TTL Jitter and Avalanche

Create many keys in the same batch. Run two trials: uniform TTL vs. jittered TTL. Compare expiration distribution, concurrent rebuilds, peak query rate, and dependency saturation. Jitter must flatten load peaks without violating the freshness policy.

## 10. Example: Aggregated Dashboard Cache

A dashboard aggregates data across multiple tables and dependencies, taking 1.5 seconds to rebuild. Results are cached for 5 minutes. During peak hours, 800 requests/second read the same dashboard key for a large tenant.

### 10.1. Without Coordination

When the key expires, many requests miss simultaneously. If every request queries the origin, the database receives a burst of aggregation queries. CPU and connection pools spike; query duration can stretch to 8 seconds. Clients time out after 3 seconds and retry, driving requests higher. Other endpoints sharing the same database also begin slowing down.

### 10.2. Singleflight and Stale-While-Revalidate

The revised design keeps the old cache copy for a 60-second stale grace period. The first request after soft expiry starts a refresh; others receive stale values per policy and await the new result if required. Singleflight guarantees one refresh per instance. A distributed lease coordinates across instances so only one cluster-wide owner runs the rebuild.

Refreshes enforce a 2-second timeout, bounded concurrency, and budget-capped retries. The owner writes results tagged with a version/fencing token. If the lease expires while the old owner is still running, storage rejects writes bearing the stale fencing token.

### 10.3. Metrics to Measure

Compare:

- Database calls per logical refresh.
- Peak query rate and connection pool utilization.
- Dashboard p95/p99 latency.
- Age of served stale data.
- Refresh success/failure ratio.
- Counts of requests waiting, served stale, timed out, or rejected.
- Latency of other endpoints sharing the same database.

A good result is not merely a faster dashboard. It must prove the data source did not overload, stale responses stayed within business limits, and fresh refreshes were not overwritten by an old owner.

## 11. Edge Cases and Race Conditions

### 11.1. Request Arrives Right as Cache Is Written

A request may check the cache right before the refresh leader writes the new value. Having observed a miss, it might proceed to query the origin even though the new value was just saved. Re-checking the cache after acquiring the lock or joining singleflight avoids redundant work.

### 11.2. Leader Hangs Before Lock Expires

Waiters may block until timeout while the leader makes no progress. Enforce rebuild timeouts, bounded leases, and owner health signals. Once a leader is considered lost, a new owner can take over; fencing protects data from a late-completing old owner.

### 11.3. Lock Expires Before Rebuild Completes

If a rebuild takes longer than the lease, a second owner can acquire the lock and begin another rebuild. Lease renewal helps reduce this case, but does not fully solve network partitions or process pauses. Fencing tokens and version-conditional writes remain necessary.

### 11.4. Cache Write Fails After Origin Query Succeeds

If the origin query succeeds but the cache write fails, subsequent requests keep missing and rebuilding. Monitor cache write failures, use local fallbacks or queued refreshes per policy, and avoid letting requests loop origin queries infinitely.

### 11.5. Invalidation Occurs Mid-Rebuild

A new event may invalidate a key while an old rebuild is running. If the old rebuild writes after invalidation, the cache can hold outdated data. Use generations/versions or compare-and-set to accept only results derived from valid source versions.

### 11.6. Waiter and Leader Cancellation

A single waiter whose client disconnects should not cancel a shared refresh if other waiters remain or refreshes run in the background. Conversely, the leader must have its own deadline and release its lock upon completion. Manage cancellation separately for each waiter and for the shared refresh lifecycle.

## 12. Protecting Dependencies and Core Functions

Cache stampedes commonly affect shared data sources. Without limits, one hot key can exhaust connection pools and break unrelated features.

Safeguards:

- **Bulkhead:** reserve separate pools or concurrency budgets for rebuilds and core transactions.
- **Rate limit:** cap rebuild query rate per dependency or key group.
- **Bounded queue:** prevent rebuild backlogs from growing infinitely.
- **Circuit breaker:** pause origin calls when dependency error rates spike.
- **Backpressure:** slow down or reject new work when queues/capacity exceed thresholds.
- **Priority:** prioritize refreshes for critical data and core business paths.
- **Stale fallback:** serve older data within acceptable bounds.
- **Jittered retry:** avoid multiple instances retrying at the same instant.

When dependencies degrade, behavior may be serving stale data, failing fast, or bounded waiting. The choice depends on data and business logic. Never assume stale is always safe; permissions, pricing, balances, or transaction states may require strict freshness.

## 13. Test Matrix and Acceptance Criteria

| Condition | Technical Criteria | Business Criteria |
|---|---|---|
| Hot key expires | One logical rebuild within coordination scope; origin concurrency within budget | Requests complete or receive stale within limits |
| Cache cluster restart | Warm-up rate bounded, no query burst above threshold | Core functions remain within SLO |
| Lock service failure | Bounded fallback, no flood opened to origin | Requests yield clear outcomes without corrupting data |
| Rebuild timeout | Leader stops or yields safely; lock handled properly | No wrong results or stale beyond hard expiry |
| Old owner finishes late | Fencing/version rejects stale writes | Cache does not regress to old data |
| Many keys expire | TTL jitter spreads rebuilds; global concurrency bounded | Latency and availability of critical features stay within SLO |
| Dependency overload | Circuit breaker/backpressure active; queue bounded | Controlled fallback or error returned |
| Cache write failure | Metrics and retry budget active; no infinite rebuild loop | Returned data conforms to contract |
| Invalidation during rebuild | Version/generation stops old result overwriting after invalidation | Users do not receive out-of-bounds stale data |
| Soak test | No growing waiters, orphaned locks, or backlogs | SLIs stable and dependencies do not degrade over time |

## 14. Cache Stampede Testing Procedure

1. **Select data and keys:** identify endpoints, cache namespaces, hot keys, rebuild cost, and allowed freshness.
2. **Define SLIs/SLOs:** request success, latency, data age, rebuild success, and dependency capacity.
3. **Measure baseline:** hit/miss, rebuild rate, source query rate, latency, queues, and resources.
4. **Prepare cache state:** create keys, set TTLs, or clear cache in the test namespace.
5. **Generate concurrency:** send concurrent request bursts to one key or multiple keys per scenario.
6. **Inject faults:** slow down origin, stop cache nodes, fail lock service, or crash the leader.
7. **Observe coordination:** measure leaders, waiters, lock leases, rebuild counts, and source query amplification.
8. **Reconcile data:** check versions, stale age, invalidation, and duplicate side effects.
9. **Recover:** remove faults, drain queues, verify cache repopulation and dependency return to baseline.
10. **Report:** document request counts, logical rebuilds, origin load, SLIs/SLOs, limits, and remediation actions.

High-level flow:

```mermaid
flowchart TD
    A[Select keys and freshness policy] --> B[Measure cache and dependency baseline]
    B --> C[Configure TTL/cache state]
    C --> D[Generate concurrent request burst]
    D --> E[Observe misses and rebuild coordination]
    E --> F[Inject cache/lock/source faults]
    F --> G[Measure waiters, source load, and user SLIs]
    G --> H[Reconcile versions and stale age]
    H --> I[Recover, drain, and verify]
    I --> J[Report evidence]
```

## 15. Common Mistakes

- **Tracking cache hit ratio only:** misses concurrency and origin load driven by a hot key.
- **Using local singleflight and assuming cluster-wide single rebuild:** each instance can still spawn its own leader.
- **Using locks without owner tokens:** one worker can delete a lock owned by another.
- **Lacking fencing or versioning:** an old owner finishes late and overwrites newer results.
- **Adding TTL jitter alone:** mitigates avalanches but does not solve single hot-key stampedes.
- **Serving stale without hard expiry:** outdated data can persist beyond business limits.
- **Letting all waiters independently retry origin:** retry storms degrade dependencies further.
- **Failing to cap total concurrent key rebuilds:** per-key singleflight can still create massive load across many keys.
- **Canceling refresh when one waiter disconnects:** harms other requests still needing the shared task.
- **Ignoring cache write failures:** queries repeat at the origin even when rebuild computation succeeds.
- **Skipping invalidation race tests:** old results get written after source data has changed.
- **Testing only one instance:** misses cross-node races and lock-service interactions.
- **Ignoring non-cached features:** stampedes can exhaust shared dependencies and cause cascading errors.

## 16. Completion Criteria and Reporting

A reviewable cache stampede test report must record:

1. Tested cache keys/namespaces or key groups, data types, and freshness policies.
2. Workload, request rate, concurrency, instance count, and hot-key distribution.
3. Configured TTL, jitter, stale grace, hard expiry, and refresh mechanisms.
4. Coordination mechanisms: singleflight, distributed lock/lease, fencing/version, and fallbacks.
5. Counts of cache misses, logical rebuilds, waiters, source queries, and amplification factor.
6. Dependency query rate, connection pool, CPU/I/O, queues, and errors during the stampede.
7. User-facing success, p95/p99 latency, stale response age, and request timeouts.
8. Fault injection outcomes: cache restart, lock loss, leader crash, source latency, and invalidation races.
9. Evidence that data suffered no stale overwrites, version regressions, or duplicate side effects.
10. Drain/recovery duration, cleanup, and any telemetry limitations.

Do not conclude a system is stampede-resistant merely because cache misses are low. You must prove logical rebuilds are bounded, dependencies are not overloaded, requests behave properly within freshness bounds, and cached data never regresses. If tests ran on only one instance, explicitly state that multi-instance coordination remains unverified.

Cache stampede is a concurrency issue: multiple requests simultaneously rebuilding the same data can amplify origin load and cause cascading failures. Combining request coalescing, fenced locks/leases, stale-while-revalidate, TTL jitter, concurrency limits, and measurement per logical rebuild enables teams to keep dependencies within capacity, uphold SLIs/SLOs, and prove safe data refreshes when caches expire or fail.
