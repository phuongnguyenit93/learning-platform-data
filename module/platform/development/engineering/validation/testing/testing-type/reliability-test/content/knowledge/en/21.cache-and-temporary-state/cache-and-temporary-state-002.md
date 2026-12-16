# Cold Cache and Origin Load Surge

Cache helps reduce latency and the number of accesses to a database or dependency. However, when the cache is cold, cleared, restarted, or many keys expire simultaneously, requests are no longer served from cache and instead surge toward the data source. If multiple requests load the same key without coordination, each request may query the origin independently. This phenomenon is commonly known as a cache stampede or thundering herd. A cache designed to reduce load can become the very reason the database overloads right when the system needs to recover.

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, cache and temporary-state testing must treat a cache miss as a failure mode capable of amplifying load. This lesson explains why a cold cache puts pressure on the data source, how to protect the origin, how to warm up the cache in a controlled way, and how to design reliability tests to measure SLIs/SLOs, data correctness, and recovery.

## 1. Cold Cache and Load Surge Phenomena

A cold cache is a state where the cache does not yet hold the entries required by the current workload. This state can occur when:

- The application or cache cluster has just restarted and cache memory is empty.
- The cache was flushed during maintenance or a schema/key version change.
- Many entries reach TTL expiration at the same time.
- A cache node is lost and traffic shifts to another node or shard that lacks hot data.
- A deployment changes the namespace/cache key, making old data no longer reusable.
- Workload shifts suddenly, accessing many new keys or a new group of tenants.
- Cache eviction occurs due to memory pressure or eviction policies.

On a cache hit, requests are typically served quickly from the cache. On a cache miss, the application must read from an origin such as a database, another service, or an object store. If a hot key just expired and hundreds of requests arrive together, all of them may load the same data simultaneously. If many keys expire together, query volume to the origin can surge broadly.

Related terms:

- **Cold cache:** cache lacks the entries needed for the workload.
- **Cache stampede:** multiple concurrent requests reload the same missing/expired entry.
- **Thundering herd:** multiple clients or workers wake up simultaneously and call a dependency after a shared event.
- **Cache avalanche:** many entries expire around the same time, causing a sudden widespread spike in miss rate across keys.
- **Hot key:** a key receiving a large share of requests; a miss or refresh on this key can generate significant load.

## 2. Why Cache Misses Can Amplify Load

Suppose an application receives 8,000 requests/second. When the cache is warm, the hit ratio is 98%, so only a small fraction of requests need to read the origin. If the cache is cold and the hit ratio drops to 20%, the volume of requests needing to read the origin increases sharply. If each data load also calls multiple dependencies or multiple requests load the same key concurrently, actual fan-out is even higher.

A simple estimate:

\[
Origin\ QPS \approx Incoming\ QPS \times Miss\ Ratio \times Read\ Fanout
\]

Where `Read Fanout` is the average number of origin calls per cache miss before accounting for duplicate requests, retries, or batching. This formula is only a general approximation; for a stampede, an amplification factor must be added because multiple loaders fetch the same key concurrently.

For example: 8,000 requests/second, 80% miss ratio, and an average of 1.5 origin queries per miss yields an estimated load of 9,600 queries/second. If a single hot key has 200 concurrent requests and each loads independently, one logical cache miss can create 200 duplicate queries instead of one.

This creates a dangerous feedback loop:

1. Cache misses rise, sending more queries to the origin.
2. The origin slows down, extending the time to load a cache entry.
3. Requests wait longer and more incoming requests continue missing.
4. Application thread pools, connection pools, or queues become saturated.
5. Timeouts and retries add even more load.
6. The origin overloads, the cache cannot warm back up, and the miss rate remains high.

Therefore, hit ratio alone is insufficient to assess fault tolerance. You must measure origin QPS, concurrent loaders, refresh wait time, queues, latency, and data source health.

## 3. Distinguishing Cold Start, Stampede, and Cache Avalanche

These three phenomena are related, but require different mitigations:

| Phenomenon | Pattern | Primary Risk | Priority Mitigations |
|---|---|---|---|
| Cold start | Cache empty after restart/deploy | Many keys need to be reloaded | Bounded warm-up, rate limiting, staged traffic ramp |
| Stampede | Concurrent requests load the same key | Duplicate origin queries | Request coalescing, singleflight, controlled locking |
| Avalanche | Many keys expire around the same time | Broad spike in miss ratio | TTL jitter, refresh-ahead, stale serving, origin protection |

A system can experience all three at once. For instance, a cache cluster restart creates a cold start; identical TTLs cause many keys to expire simultaneously; and popular keys suffer stampedes as bursts of requests arrive.

## 4. Request Coalescing and Singleflight

Request coalescing (or singleflight) merges multiple load requests for the same key into a single load operation. The first request becomes the loader; remaining requests wait for the result or receive a stale value if policy allows.

Basic flow:

1. Request reads cache by key.
2. If a valid entry exists, return a cache hit.
3. On miss, check whether a loader is already processing this key.
4. If yes, register as a waiter and wait within a bounded timeout.
5. If not, the current request becomes the loader and reads the origin.
6. The loader writes the entry to cache safely, then notifies waiters of the result.
7. If the loader fails, waiters receive an error or stale value per policy; do not trigger an unbounded wave of new loaders.

In-process singleflight only coalesces requests on the same instance. If an application has 20 instances, each instance can still spawn one loader for the same key. For heavy-load hot keys, consider cross-instance coordination via distributed locks, a refresh service, or a cache mechanism supporting atomic coordination.

Do not apply distributed locks blindly. A lock's lease can expire while the loader is still running; old and new loaders could both write. If using locks, enforce owner identity tokens, sensible leases, token-checked releases, and fencing/versioning to stop an old loader from overwriting newer data. When these guarantees cannot be assured, sharded request coalescing or stale serving may be safer.

## 5. TTL Jitter to Avoid Simultaneous Key Expiration

If all cache entries are created together with identical TTLs, they may expire en masse. TTL jitter adds randomness to lifetime to spread out refresh times.

Example:

\[
TTL_{effective} = TTL_{base} + Random(-j, +j)
\]

Where `j` is the jitter amplitude chosen per policy. Percentage-based jitter can be used instead of fixed seconds. Jitter must keep TTL within permitted freshness bounds; it must not extend data beyond what business logic accepts.

TTL jitter helps reduce avalanches across many keys. It does not stop stampedes on a single hot key when that key expires. For hot keys, combine it with request coalescing, stale-while-revalidate, or refresh-ahead.

## 6. Stale-While-Revalidate and Stale-If-Error

For data allowed to be stale for a bounded window, the system can continue returning stale values while one loader updates the cache.

- **Stale-while-revalidate:** an entry past its soft TTL but before its hard TTL is still returned to callers; a background loader refreshes the data.
- **Stale-if-error:** when the origin fails, the system may return an older entry within a defined limit rather than failing the request.
- **Soft TTL / hard TTL:** soft TTL marks when refresh should occur; hard TTL defines the final boundary beyond which data may no longer be served.

For example, a catalog page may tolerate product descriptions being stale by tens of seconds, whereas checkout prices or account balances may require reading a more consistent source. Never use stale values if they can cause wrong business decisions, violate access controls, or execute transactions at invalid prices/states.

Each cache entry should carry enough metadata to determine freshness: `created_at`, `soft_expires_at`, `hard_expires_at`, version, or source revision. Do not rely solely on the cache backend's TTL if the application needs to distinguish fresh from stale.

## 7. Refresh-Ahead and Controlled Cache Warming

**Refresh-ahead** renews entries before expiration, often based on popularity, origin load time, or probability of imminent access. This reduces user-facing misses, but can waste load if every key is refreshed.

**Cache warming** preloads a set of keys expected to be accessed after a restart, deployment, or traffic shift. Warming should target a list of hot keys or critical data rather than scanning the entire database unboundedly.

Safe warming principles:

- Select key sets based on actual traffic, tenant distribution, and critical journeys.
- Limit concurrency and QPS to the origin.
- Split into batches with pauses/backoff when origin latency or error rates increase.
- Prioritize high-benefit data that can be cached safely.
- Do not warm up by overwriting newer entries with stale data from a slow job.
- Measure progress, errors, cache hit ratio, and origin load throughout the process.
- Ramp traffic gradually as cache and origin stabilize.

Warming should not be the sole condition for system readiness. If cache warm-up is incomplete, the application must still protect the origin and provide reasonable degraded behavior.

## 8. Protecting the Origin During Cold Cache

Even with coalescing and TTL jitter, cache misses can still exceed the data source's capacity. Safeguards are needed on the origin call path:

- **Concurrency limit:** cap concurrent cache-fill queries.
- **Rate limit:** cap QPS by dependency, key class, or tenant.
- **Bulkhead:** isolate cache-fill pools/threads from critical request paths.
- **Bounded queue:** cap pending refreshes; reject or drop low-priority refreshes when full.
- **Circuit breaker:** temporarily stop calling the origin when errors/latency cross thresholds.
- **Load shedding:** reject requests early that cannot be served safely instead of holding workers indefinitely.
- **Timeouts and deadlines:** bound load duration; never let loaders hang indefinitely.
- **Retry budget with backoff/jitter:** prevent retry storms when the origin degrades.
- **Admission control:** allow refreshes only when sufficient capacity and quota remain.

When queues fill up, the system must have a clear policy: return a stale value, return a temporary error, or drop background refreshes. Never queue unboundedly because queues simply convert overload into latency and memory consumption.

## 9. Negative Caching and Key Cardinality

A data source can be overloaded by nonexistent keys. If every request for an invalid ID hits the database, malicious callers or application bugs can generate massive wasted queries.

Negative caching stores "not found" results briefly to reduce repeated queries. Use caution:

- TTL is typically shorter than for existing data so newly created records appear on time.
- Distinguish not-found from timeout/5xx errors; never cache transient failures as nonexistent data.
- Limit key cardinality to prevent attackers from filling the cache with random keys.
- Enforce authorization before returning cache entries; cache keys must include tenant/permission scope if data depends on permissions.
- When a resource is newly created, invalidation or versioning must invalidate old negative entries.

Key design must be stable, namespaced, and include all data-differentiating dimensions. Keys missing tenant or locale can serve wrong data; keys with unnormalized parameters inflate cardinality and degrade hit ratio.

## 10. Invalidation and Cache Data Correctness

Cache protection is not just keeping the origin healthy. A rapidly warmed cache holding wrong data can cause business errors. Define the consistency model:

- Cache-aside: application reads cache; on miss, loads origin and writes cache.
- Write-through: updates data and cache via a designed synchronous mechanism.
- Write-behind: writes cache first and updates origin later; requires dedicated durability and replay handling.
- Event-driven invalidation: origin changes emit events to delete or update cache.
- Versioned keys: embed version into the key so old entries are no longer referenced after changes.

With cache-aside, write/invalidation order matters. If the origin write succeeds but invalidation fails, stale cache data can keep being served. If the cache is deleted first and an old loader finishes later, that loader can write old data back. Use versions, compare-and-set, or fencing tokens to prevent stale loaders from overwriting newer entries.

Invariants to define:

- Tenant/user-sensitive data is never shared across wrong cache keys.
- Data after invalidation does not revert via an old loader.
- Stale values do not exceed the hard freshness limit.
- Negative caches do not hide newly created resources.
- The cache never becomes the sole data source for critical state unless durability is guaranteed.

## 11. Cache as Temporary State: What Is Allowed to Be Lost?

Caches can usually be reconstructed from the authoritative data source. However, not all temporary in-memory state can be safely lost. Distinguish:

| State | Reconstructible? | What to Verify |
|---|---|---|
| Catalog cache | Usually yes, from database/search index | Freshness, key scope, and warming load |
| Session cache | Depends on architecture | Do users get logged out or lose workflows? |
| Idempotency/deduplication record | Should not be treated as normal cache within retry window | Records require appropriate durability and retention |
| Distributed lock/lease | Can expire or be re-acquired per protocol | Owner/fencing token prevents two sides from executing together |
| Local queue/checkpoint | May not be reconstructible if unpersisted | No loss of ACKed messages/work |
| Rate-limit counter | Depends on policy | Does restart bypass limits or permit bursts? |

Never place idempotency records, payment states, or sole checkpoints in a flush-prone cache. If a cache stores business-meaningful state, treat it as data with explicit durability/consistency requirements rather than applying standard read-cache eviction policies.

## 12. Designing Reliability Tests for Cold Cache

A testable hypothesis:

> When the cache is empty or a group of hot keys simultaneously reaches soft TTL expiration under the specified workload, coalescing and refresh limits keep origin QPS/concurrency within thresholds; critical requests still meet SLOs; stale data does not exceed hard TTL; and the cache warms back up without producing incorrect data.

Test phases:

1. **Baseline:** run a representative workload with a warm cache; measure hit ratio, origin QPS, latency, and resource utilization.
2. **Cold start:** clear or isolate the cache in the test environment within approved scope; verify entries are truly gone.
3. **Burst:** generate workload with defined key distribution and concurrency, including hot keys and many new keys.
4. **Expiry wave:** expire soft TTLs on many keys close together to test avalanche; also test a single hot key with many waiters.
5. **Origin degradation:** increase latency or constrain origin capacity to observe circuit breakers, stale serving, and bounded queues.
6. **Recovery/warm-up:** restore origin, enable rate-limited refreshes, and continue the workload.
7. **Verify:** check cache hits, origin QPS, queue drain, freshness, data accuracy, and SLIs/SLOs.

Use open-loop load if the goal is simulating request arrival independent of response time. With closed-loop load, throughput naturally drops as requests slow down, masking incoming load levels. Record offered load, achieved throughput, and generator scheduling delay.

## 13. Specific Test Scenarios

| Scenario | Fault or Condition | Expected Result |
|---|---|---|
| Cache cluster restart | Empty cache or lose one shard | Bounded warming; origin stays within capacity; app recovers hit ratio |
| Hot key TTL expiration | Many concurrent requests for the same key | One loader or bounded loaders; waiters do not fan out to origin |
| Simultaneous multi-key expiry | Create an expiry wave | TTL jitter/refresh policy spreads load; origin QPS stays within bounds |
| Origin latency spike | Slow down database/service | Timeouts, bulkheads, and circuit breakers protect workers; stale used only within freshness limits |
| Cache backend unavailable | Disconnect cache | Miss fallback does not create unbounded load; origin protection still holds |
| Loader slower than lock lease | Let refresh exceed lock lease | Old loader does not overwrite newer entry; fencing/versioning takes effect |
| Cache holds negative entry | Create new resource after not-found | Invalidation/versioning makes new resource visible on time |
| Many random tenants/keys | Increase cardinality and miss rate | Cache memory and origin remain bounded; other tenants unaffected |

Do not test only warm caches and single misses. Important failure modes involve concurrent misses, unavailable cache backends, or slow origins under continuous workload.

## 14. Metrics and SLIs/SLOs to Monitor

| Group | Metrics | Question |
|---|---|---|
| Cache | Hit/miss ratio, eviction, entry age, memory usage | How cold is the cache and are there abnormal evictions? |
| Refresh | Refresh attempts, active loaders, coalesced waiters, refresh errors | How many duplicate loads occur and how many requests are coalesced? |
| Origin | QPS, concurrency, p95/p99 latency, connection pool, error rate | Is the origin experiencing load surges or exceeding capacity? |
| Application | Request success, p95/p99, timeout, thread/worker utilization | How are users affected? |
| Queue | Refresh queue depth, oldest age, drain rate | Is warming work backing up? |
| Correctness | Stale age, version mismatch, invalidation lag, wrong-tenant hit | Is returned data within correct scope and freshness? |
| Recovery | Time to stable hit ratio, origin load normal, SLI restored | How long do cache and origin take to stabilize? |

Define hit ratio by request type and key class. A high average hit ratio can hide critical hot keys continuously missing. Track hit/miss distributions by endpoint, tenant class, or cache namespace; avoid using high-cardinality individual keys as metric labels.

Origin amplification can be measured as origin reads over incoming requests, though legitimate queries, background refreshes, retries, and duplicate requests should be separated. Track active loader count and waiter count for hot keys to detect stampedes directly.

## 15. PASS, FAIL, and INCONCLUSIVE Criteria

**PASS** when:

- Cold/miss cache conditions are verified per scenario.
- Origin QPS, concurrency, and queues do not exceed approved safety thresholds.
- Coalescing/refresh policy bounds the number of loaders for the same key as designed.
- Critical requests meet SLIs/SLOs or defined degraded behavior.
- Stale data does not exceed hard freshness limits; cache keys and tenant scopes are accurate.
- The cache warms back up and the origin returns to stable load within target.
- No loss of authoritative data or critical state stored solely in ephemeral cache.

**FAIL** if there is evidence of stampede overloading the origin, retries/refreshes amplifying the incident, requests breaching SLOs, stale data exceeding limits, old loaders overwriting new data, or cache serving wrong-tenant data.

**INCONCLUSIVE** when the load generator fails to reach target arrival rate, the cache is not actually cold, origin/refresh telemetry is missing, or the fault injector misses its intended scope; with no other mandatory violations verified.

Do not declare PASS solely because the final cache hit ratio is high. Inspect peak origin QPS, latency during the cold phase, duplicate loader counts, served data correctness, and stabilization time.

## 16. Stop Conditions and Safety Limits

Cache tests can push shared databases or services into overload. Before running, restrict namespaces, tenants, key sets, origin endpoints, duration, and concurrency.

Stop conditions may include:

- Origin CPU/connection pool/replication lag exceeds safety thresholds.
- Error rate or p99 exceeds stop thresholds.
- Refresh queue grows continuously or oldest age exceeds limits.
- Stale data exceeding hard TTL or wrong-tenant data is detected.
- Fault injector impacts the wrong environment or cache namespace.
- Load generator/collector becomes unreliable.

When stopping, halt faults/refresh bursts per runbook, preserve metrics/logs, restore cache/origin within test scope, and verify authoritative data was not corrupted. Never flush production caches or force cold starts on shared systems just to obtain a clear test signal.

## 17. Practical Example: Cold Catalog Cache After Deployment

An online store deploys a new version using a new cache namespace. Immediately upon opening traffic, the cache is nearly empty. Many users access the same group of popular products; every request misses and hits the catalog database.

**Test design:** use a test environment with a representative key set containing both hot products and less popular keys. Run a warm-cache baseline, then switch to an empty namespace. Keep arrival rate and key distribution constant for comparison.

**Observations:** measure hit/miss, origin QPS, query concurrency, database CPU, connection pool wait, p99 catalog latency, active refresh loaders, and queue depth. Verify that a single hot key has only bounded loaders and waiters are coalesced.

**Protection:** enable TTL jitter, stale-while-revalidate for catalog data allowed to be stale, limit refresh concurrency, and ramp traffic in stages. As database latency rises, circuit breakers and bounded queues must stop refreshes from piling onto the origin.

**Recovery:** maintain workload during warming; watch hit ratio climb, origin QPS drop back to steady state, queues drain, and p99 return to SLO. Confirm newly updated products are not overwritten by old loaders using version/revision checks.

If hit ratio rises while the database still overloads because a refresh job scans too many keys, the warming policy fails. If p99 passes while stale product prices exceed freshness limits, the result still FAILS on the data invariant.

## 18. Cold-Cache Test Plan Template

```yaml
cache_reliability_experiment:
  experiment_id: catalog-cold-cache-01
  cache_scope:
    namespace: isolated-test-namespace
    key_profile: approved_catalog_key_distribution
    initial_state: cold
  workload:
    model: open_loop
    arrival_rate: approved_rate
    hot_key_share: approved_distribution
    continue_during_recovery: true
  protection:
    request_coalescing: enabled
    ttl_jitter: approved_policy
    stale_while_revalidate: approved_for_catalog_only
    origin_concurrency_limit: approved_limit
    refresh_queue_limit: approved_limit
    circuit_breaker: approved_policy
  fault:
    type: cache_cold_start_and_expiry_wave
    fault_id: cold-cache-fault-01
  measurements:
    - cache_hit_miss_ratio
    - active_loader_and_waiter_count
    - origin_qps_and_concurrency
    - origin_latency_and_error_rate
    - request_p99_and_success_rate
    - stale_age_and_version_mismatch
    - refresh_queue_depth_and_oldest_age
  acceptance:
    origin_within_capacity: true
    critical_journey_within_slo: true
    stale_age_within_hard_limit: true
    cache_and_origin_recover: true
  stop_conditions:
    - origin_safety_threshold_exceeded
    - out_of_scope_impact
    - data_scope_or_freshness_violation
```

The `approved_*` values must be replaced with limits measured from capacity testing and the service's freshness contract. Do not use this template as a default production configuration.

## 19. Common Mistakes

- **Measuring hit ratio only.** Misses origin amplification, duplicate loaders, or latency spikes.
- **Warming the entire cache at once.** The warming job itself can overload the database.
- **Using identical TTLs for all keys.** Many entries can expire simultaneously.
- **Relying solely on in-process singleflight.** Multiple instances can still load the same hot key concurrently.
- **Using distributed locks without fencing.** An old loader can overwrite newer data after lease expiry.
- **Serving stale data unboundedly.** Risks returning old data that leads to wrong business decisions.
- **Retrying cache fills without a budget.** A slow origin increases query count further.
- **Unbounded refresh queues.** Backlogs consume memory and prolong recovery.
- **Negative caching transient errors.** Timeouts/5xx may be retained as nonexistent data.
- **Storing critical state solely in cache.** Flushes/evictions can lose idempotency, checkpoints, or business state.
- **Stopping workload during recovery.** Fails to measure the system's ability to serve new traffic while warming the cache.
- **Skipping invalidation/version checks.** Old loaders can put stale data back into the cache.

A cold cache is not just a low hit-ratio condition; it is a condition that can amplify load and degrade the data source. Reliability tests must reproduce cold starts, expiry waves, and hot-key stampedes under continuous workload while measuring origin pressure, request latency, freshness, and correctness. Request coalescing, TTL jitter, bounded stale serving, rate-limited warming, and origin protection mechanisms help the system recover without turning cache misses into cascading failures.
