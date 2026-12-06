# Multiple Requests Reloading the Same Key Simultaneously (Cache Stampede)

> **Module:** DATA_CACHING · **Chapter:** Stampede Protection

When a very “hot” cache key suddenly becomes a **cache miss**, multiple requests may read the data source concurrently to rebuild the **exact same result**. Each request typically only sees that “there is no entry yet” and starts loading on its own. Instead of one database query to populate the cache, the system can generate dozens or hundreds of identical queries within a few tens of milliseconds. This phenomenon is called a **cache stampede**, sometimes described as a *thundering herd* or *dogpile effect*.

In the **DATA_CACHING** module, the goal of caching is to reduce latency and source load while keeping **correctness, freshness, and capacity** under control. A cache works well when the hit ratio is high, but if the **miss → load → cache put** path is left unprotected, the cache itself can cause source load to spike right during high traffic, leading to database timeouts, cascading retries, elevated p99 latency, and widespread outages. This lesson explains the origins of cache stampede, how to identify it through metrics, how to choose stampede protection strategies across Caffeine, Redis, and Spring Cache, and how to test failure scenarios that are often overlooked.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the timeline of multiple requests missing **a single key** concurrently and distinguish it from normal high traffic.
2. Estimate the number of duplicate loads and explain why a slow data source makes a stampede significantly worse.
3. Recognize common triggers: TTL expiration, post-update cache deletion, cold start, eviction, cache outages, and negative caching.
4. Use **single-flight/per-key request coalescing** within a single instance; understand the limitations of multi-instance caches.
5. Design load coordination via Redis using a lease/lock with a timeout, owner token, and mechanisms to prevent overwriting newer data.
6. Distinguish TTL jitter, refresh-ahead, stale-while-revalidate (SWR), stale-if-error (SIE), prewarming, and backpressure.
7. Test cache stampede under concurrency, crashes, invalidation, and replica lag, and measure hits/misses, duplicate loads, database QPS, and p95/p99 latency.

## 2. How Does a Cache Stampede Happen?

Consider the endpoint:

~~~http
GET /api/courses/735
~~~

This is a popular course, called 1,000 times per second. While the entry remains in the cache, Redis or Caffeine returns the result without needing to read PostgreSQL again. Right when the TTL expires, a burst of requests arrives concurrently:

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant R3 as Request C
    participant Cache
    participant DB as Source DB
    R1->>Cache: GET course:735
    R2->>Cache: GET course:735
    R3->>Cache: GET course:735
    Cache-->>R1: MISS
    Cache-->>R2: MISS
    Cache-->>R3: MISS
    R1->>DB: SELECT course 735
    R2->>DB: SELECT course 735
    R3->>DB: SELECT course 735
    DB-->>R1: Value X
    DB-->>R2: Value X
    DB-->>R3: Value X
    R1->>Cache: SET X + TTL
    R2->>Cache: SET X + TTL
    R3->>Cache: SET X + TTL
~~~

Three requests are doing the **same work**. A single request loading the data would have been enough to serve the rest, but they have no idea another loader is already running.

### 2.1. Four Critical Moments

1. **t0 — cache hits end:** the entry expires, is invalidated, or is evicted.
2. **t1 — first request misses:** one loader reads from the source.
3. **t2 — other requests also miss:** before the first loader writes the entry, concurrent requests generate duplicate loads.
4. **t3 — one loader writes the cache:** subsequent requests can hit; duplicate loads that have already started may still continue hitting the source.

Therefore, the primary danger window is from the **first miss** until a **new readable entry is available**, plus any requests already permitted to load earlier. If the database starts slowing down due to overload, this window stretches out and produces even more misses: a **positive feedback loop**.

### 2.2. How Is a Stampede Different from a Normal Cache Miss?

| Phenomenon | Characteristics | Conclusion |
| --- | --- | --- |
| Normal cache miss | One request finds no entry, loads once, then puts | Normal behavior |
| Very hot key | Very high number of GETs for the same key, mostly hits | Not a stampede yet if no duplicate source load occurs |
| **Cache stampede** | Many concurrent requests miss and reload the same key simultaneously | Duplicate work that can saturate the source |
| Expiry avalanche | Many **different keys** expire nearly simultaneously | May contain per-key stampedes, but broader in scope |
| Cache penetration | Requests repeatedly query non-existent keys | Can cause repeated source loads; if the same key misses concurrently, a stampede also occurs |
| Cache outage/bypass | Cache is unavailable; all requests fall back to the source | Can cause a similar broad effect, requiring dedicated error policies |

**Not every traffic spike is a cache stampede.** You must measure the **number of duplicate source loads for the same key** within a concurrency window, not just look at high QPS.

## 3. Estimating Stampede Severity

Suppose a key receives an average traffic rate of §λ = 1,000 requests/second§, and a single source load takes §T = 80 ms = 0.08 seconds§. If requests arrive relatively evenly and every request during a key miss starts reading from the source, the number of requests that can fall into the miss window is approximately:

~~~text
Duplicate-load candidates ≈ λ × T
                          ≈ 1,000 × 0.08
                          ≈ 80 requests
~~~

This is an **order-of-magnitude estimate**, not an exact query count prediction. Traffic may arrive in bursts; a request may be delayed before GET; the source may have queuing; Redis adds network round trips; and some loaders may finish earlier than others.

If the DB slows down from 80 ms to 400 ms during the stampede:

~~~text
1,000 × 0.4 ≈ 400 requests
~~~

A single key can multiply the number of source reads several-fold precisely because **load duration gets stretched**. In practice, you should measure loads started, concurrent loaders, DB queries, connection pool wait times, and tail latency.

### 3.1. Why Can p99 Be Poor Even with a Very High Hit Ratio?

Suppose a key hits 99% of the time. If the remaining 1% of requests fall into a concurrent miss wave and wait on an overloaded DB, the endpoint's p99 latency can suffer heavily. A 99% average hit ratio does **not** prove p99 is safe. You must monitor the latency distribution across hits, misses, refreshes, and expiration waves over time.

### 3.2. Distinguishing Load Reduction from Load Compression

A cache may reduce DB QPS most of the time while creating a **massive spike** right when a hot key is evicted. A successful design must optimize simultaneously for:

- **Total source reads** reduced through cache hits.
- **Peak source reads within a short window** kept within load-bearing capacity.
- **Tail latency** not rising uncontrollably when entries expire.
- **Correctness** preserved during invalidation and when loaders write results.

## 4. Stampede Triggers

### 4.1. TTL Expiration on a Hot Key

This is the classic scenario: a hot key is treated as expired by Redis/Caffeine, and every subsequent request misses until the load finishes. A long TTL does not eliminate this phenomenon; it merely makes each expiration wave occur less frequently.

### 4.2. Post-Write Invalidation

An administrator edits course 735, the DB commits, and the application deletes §course:735§. While reloading, multiple requests miss simultaneously. **Invalidation is right for freshness**, but the source must be protected from bursts caused by deleting a hot key. You should not drop invalidation just to avoid a stampede.

### 4.3. Cold Start and Scale-Out

A newly deployed application or a newly added instance does not yet have a populated Caffeine L1 cache. If Redis L2 is also cold, multiple instances start loading the same key. A local cache only coalesces requests within a single JVM; it does not prevent duplicate loaders across instances.

### 4.4. Capacity-Based Eviction

The cache has a memory limit and evicts a hot key or a key with an irregular access pattern. The entry disappears **before its TTL**, causing misses. If the working set exceeds the RAM budget, stampedes can occur frequently.

### 4.5. Cache Outage and Bypass Habits

When Redis times out, the application may bypass the cache and read the DB for every request to preserve availability. Without concurrency limits, a cache outage turns into **DB overload**. This is a related form of load surge, though its scope may cover many keys rather than just one.

### 4.6. Non-Existent Results

A missing ID is queried repeatedly without negative caching, so every request misses and hits the DB. If multiple requests query that ID concurrently before the first one concludes NOT_FOUND, a stampede can occur **even with negative caching** because the sentinel has not been populated yet.

## 5. Defining the "Same Key" Accurately

Coalescing is only safe if requests truly need the **exact same result**.

Example key:

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

Every factor that changes the representation must be included in the key or handled in a separate verification layer: tenant, locale, filters, permission scope, pricing tier, and cache schema version. If §course:735§ is used for all tenants, two requests might be coalesced even though they must receive different results — this is a **correctness and security bug**, not an optimization.

### 5.1. Authorization Checkpoints

Requests must be authenticated/authorized at the appropriate boundary. A loader returning a cached shared public DTO does not mean user A's authorization check result can be reused for user B. Do not coalesce operations with different side effects merely because their URLs look similar.

### 5.2. The Cache Key Itself Needs a Version Contract

If the application deploys a new DTO while still reading the same old key bytes, results may decode incorrectly. Use a stable namespace/contract version for the representation; this is independent of a record's §sourceVersion§ and a cache collection's generation.

## 6. Single-Flight: Only One Loader per Key per Instance

**Single-flight** (or *per-key request coalescing*) means: when one request has already started loading a key, other requests for the same key **wait for/share** that loader's result instead of each request calling the source independently.

~~~mermaid
flowchart TD
    A["Requests for the same key K"] --> B{"Is K still a cache hit?"}
    B -->|"Yes"| C["Return value"]
    B -->|"No"| D{"Is a load for K already running?"}
    D -->|"Yes"| E["Wait on K's future/load with timeout"]
    D -->|"No"| F["Become leader for K"]
    F --> G["Read source"]
    G --> H["Put in cache if valid"]
    H --> I["Complete shared future"]
    E --> I
    I --> J["Return result to requests"]
~~~

The system only coalesces requests **within the same key**; keys A and B can still load in parallel. This is an important distinction from using **a single global lock** that serializes all cache misses.

### 6.1. Pseudocode for a Coordinator

~~~text
inFlight: ConcurrentMap<Key, Future<Result>>

read(request):
    authorize(request)
    key = canonicalKey(request)

    hit = cache.get(key)
    if hit is valid:
        return hit.value

    (future, isLeader) = inFlight.getOrCreate(key)
    if isLeader:
        try:
            # Recheck cache because another request may have just filled it.
            secondHit = cache.get(key)
            if secondHit is valid:
                future.complete(secondHit.value)
            else:
                value = source.load(request)
                cache.putIfStillValid(key, value)
                future.complete(value)
        catch error:
            future.completeExceptionally(error)
        finally:
            inFlight.removeIfSame(key, future)

    return future.await(withRequestDeadline)
~~~

This is **architectural pseudocode**, not a complete implementation. §getOrCreate§ must be atomic; §removeIfSame§ avoids deleting a newer future instead of the old one. You must handle cancellation, timeouts, leader crashes, and whether a leader error should be propagated to all waiters in the same way.

### 6.2. Single-Flight Does Not Solve Everything

- It is confined to **a single process** unless there is cross-instance sharing.
- If the loader takes 5 seconds, all waiters may still wait 5 seconds; API latency and timeouts must have a defined policy.
- Many different keys can still miss together, leading to high source load.
- The leader can still fetch a **stale snapshot**, because single-flight only reduces loader count and does not verify freshness on its own.
- If the leader's source call fails, returning the same error to waiters is usually more accurate than turning the error into NOT_FOUND.

## 7. Caffeine: Atomic Per-Key Loading Within a JVM

Caffeine provides an API that combines lookup and loading with per-key synchronization within a single cache instance. For example:

~~~java
Cache<String, CoursePublicView> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(2))
    .maximumSize(20_000)
    .build();

CoursePublicView readCourse(
        long tenantId, long courseId, String locale) {

    String key = tenantId + ":" + locale + ":" + courseId;
    return cache.get(key,
        k -> repository.loadPublicView(tenantId, courseId, locale));
}
~~~

Assuming §repository.loadPublicView§ returns a single value for the same key and source errors are thrown per contract, Caffeine's §Cache.get(key, mappingFunction)§ guarantees atomic per-key loading within the scope of that cache instance per the provider API; other requests for the same key can share the loaded result instead of running multiple mapping functions concurrently. Do not write separate §getIfPresent§ → §load§ → §put§ calls and assume they coalesce load automatically.

**Notes:**

1. This mechanism only applies within **a single JVM/cache object**; eight instances can still spawn eight loaders.
2. If the repository can return null, you must define Caffeine and API behavior: null does not automatically become a negative entry with its own TTL.
3. The mapping function should avoid side effects and avoid blocking/branching recursively to the same key, which causes deadlocks/errors.
4. §expireAfterWrite§ limits entry age from load/write; the cache can still evict early due to §maximumSize§.
5. You must measure actual source loads and errors, not just the Caffeine hit rate.

### 7.1. LoadingCache

~~~java
LoadingCache<String, CoursePublicView> cache =
    Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(2))
        .maximumSize(20_000)
        .build(key -> repository.loadByCanonicalKey(key));
~~~

§LoadingCache.get(key)§ is a convenient option when you know how to load from the canonical key. The critical requirement remains that the key must be accurate for tenant/permissions/locale and the loader must load only a single matching representation.

## 8. Spring Cache: What Is the Scope of @Cacheable(sync = true)?

With Spring Cache, you can use:

~~~java
@Service
public class CourseQueryService {
    private final CourseRepository repository;

    public CourseQueryService(CourseRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "coursePublicV3",
        key = "#tenantId + ':' + #locale + ':' + #courseId",
        sync = true
    )
    public CoursePublicView loadPublic(
            long tenantId, String locale, long courseId) {
        return repository.loadPublicView(tenantId, courseId, locale);
    }
}
~~~

§sync = true§ asks the framework to synchronize concurrent loads for the same key **if the cache provider supports it**. In Spring Cache, this is a synchronization hint for the provider to apply the cache abstraction's callback-load; you must verify the actual provider, cached method, and framework version.

Do not infer that:

- “§sync=true§ creates a distributed lock for the entire cluster.” **No**: the mechanism and scope are determined by the provider; specifically, do not assume a Redis cache manager automatically coalesces loads across instances.
- “§sync=true§ fixes stale data bugs.” **No**: the loader can still read a lagging replica or an old transaction snapshot.
- “§sync=true§ works with every annotation combination on every method.” Spring imposes constraints on the sync feature; check the corresponding provider configuration/annotations.
- “Cache errors fall back to the DB safely by themselves.” The §CacheErrorHandler§ policy, provider, and source load must be explicitly designed; do not assume all errors are safely ignored by default.

In a typical proxy configuration, calling a method annotated with §@Cacheable§ from another method in the **same bean** may bypass the cache interceptor (*self-invocation*). Concurrency tests must go through the proxy/real API path.

## 9. Multiple Instances: Why Is Another Coordination Layer Needed?

Consider 8 Spring Boot instances, each with Caffeine L1 and sharing Redis L2:

~~~text
Request burst -> API 1 Caffeine MISS --+
              -> API 2 Caffeine MISS --+
              -> API 3 Caffeine MISS --+--> Redis MISS --> DB
              -> ...                  |
              -> API 8 Caffeine MISS --+
~~~

With single-flight inside each JVM, hundreds of concurrent requests can be reduced to **at most around eight loaders** for one key, rather than down to a single system-wide loader. Eight loads may be acceptable if the source is strong enough; if the source is very expensive, the system may need coordination via Redis or a shared loading service.

### 9.1. Do Not Add a Distributed Lock Immediately

Distributed locks increase latency, network round trips, and failure-mode complexity. Before using one, measure:

- How many duplicate loaders for the same key occur **across instances**?
- Is the DB actually overloaded by 8–16 duplicate loads or by 10,000 different keys missing at once?
- Are local single-flight, TTL jitter, and controlled refresh already sufficient?
- Are a few duplicate loads cheaper than the cost/risk of a distributed lock?

Only add distributed coordination when there is a quantified need and the correctness mechanism has been verified.

## 10. Coordination via Redis: Per-Key Loader Lease/Lock

A common approach is to use a short-lived lock with an **owner token** and a **time-to-live** so that only one instance is allowed to load a key at a time.

### 10.1. Flow Idea

~~~mermaid
flowchart TD
    A["Redis cache miss for key K"] --> B{"SET lock(K) token NX PX lease succeeded?"}
    B -->|"Yes: leader"| C["Recheck cache K"]
    C --> D{"New value already present?"}
    D -->|"Yes"| E["Release lock if owner matches"]
    D -->|"No"| F["Load source with deadline"]
    F --> G["Conditional put by version/generation"]
    G --> E
    B -->|"No: follower"| H["Wait with bound, jitter/backoff"]
    H --> I{"Cache has valid value?"}
    I -->|"Yes"| J["Return cache hit"]
    I -->|"Not yet"| K{"Deadline remaining?"}
    K -->|"Yes"| H
    K -->|"No"| L["Controlled fallback or return error"]
~~~

In Redis, a basic lease is requested with:

~~~text
SET load-lock:course:735 <random-unique-owner-token> NX PX 3000
~~~

- §NX§ writes only if the lock key does not already exist.
- §PX 3000§ sets an illustrative lifetime of 3,000 milliseconds; the actual value must be chosen based on load deadline, timeouts, and the failure model.
- A random/unique token verifies who has the right to **release** the lock.

If the lock is acquired: **recheck the value after acquiring the lock**, because another worker may have filled the cache between the miss and acquiring the lock. If it is still a miss, the loader reads the source and performs a conditional cache put. If the lock is not acquired: waiters wait/backoff and re-read the entry; they do not run unbounded duplicate source queries.

### 10.2. Releasing the Lock by Correct Owner

Do not use an unconditional §DEL lockKey§: if A's lease expires and B acquires a new lock, A finishing late and calling DEL will **delete B's lock**.

An atomic check-and-delete pattern using Lua:

~~~lua
-- KEYS[1]: lock key; ARGV[1]: owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

This illustrates releasing a lease when the token still belongs to the owner. You must account for the Redis version, cluster topology, and actual script invocation; Java/Redis client code must generate a new token for **each lock acquisition**, never reusing a shared token.

### 10.3. Lease Expiration Does Not Stop an Old Loader from Writing

Scenario:

~~~text
t0: A acquires a 3s lock and starts reading DB.
t3: A's lock expires because A is slow.
t4: B acquires the lock, reads new source version 42, and writes the cache.
t5: A finishes with version 41 and attempts to overwrite version 42.
~~~

**An expired lock cannot revoke A's running code.** The owner token only protects the unlock command; it is not enough to protect cache puts or DB side effects. You need **fencing/version checks** at the write point, for example:

- Values carry a monotonically increasing §sourceVersion§; only accept newer versions within the same generation.
- Invalidation increments §generation/epoch§; a loader may only publish if the epoch is still current.
- Conditional puts execute atomically; do not perform separate §GET version§ then §SET§ calls.
- For commands with business side effects, use transactions/idempotency at the source; a cache lock does not replace those guarantees.

And an additional caveat: if the cache key **is currently empty**, merely comparing versions against the current value cannot tell that the primary is already at a higher version. To prevent stale refills into an empty key, the loader must prove the read source is sufficiently fresh (primary, minVersion/commit watermark) or use an authoritative generation.

### 10.4. How Long Should Followers Wait?

Do not wait on a lock indefinitely. For example, if a request has 150 ms of deadline remaining:

1. Retry cache GET right after the miss or after a short jittered backoff.
2. If the lock holder finishes and a valid entry appears, return immediately.
3. If the deadline is about to expire, consider returning stale **only if permitted**, or return a controlled timeout error.
4. If the lease holder crashes, followers may attempt to acquire the lock after expiry, while still enforcing total load/concurrency limits.

Do not let every follower automatically **bypass the lock and read the DB** on timeout if doing so turns stampede protection into a new load wave. Fallback policies must consider SLOs and source capacity.

## 11. Should You Serve Stale or Make Requests Wait?

**Single-flight** and **distributed locks** primarily coalesce the number of loads. They do not guarantee low latency for every request during a cache miss. To respond faster, some data allows **stale-while-revalidate (SWR)**.

For example, a course metadata entry with three deadlines:

~~~text
loadedAt = 09:00:00
freshUntil = 09:01:00
swrUntil   = 09:01:30
sieUntil   = 09:03:00
~~~

| Interval | Illustrative Policy |
| --- | --- |
| Before 09:01 | Serve fresh |
| 09:01 → before 09:01:30 | Can serve stale immediately; only one loader refreshes |
| 09:01:30 → before 09:03 | Try source; if an eligible transient error occurs, consider stale-if-error |
| From 09:03 onward | Serving old entry is forbidden; fresh source or error only |

Redis/Caffeine must **still retain the payload** after the soft TTL if you want to serve stale. If Redis deletes the key immediately after 60 seconds, the application has no value to return during SWR. However, retaining the value for 180 seconds does not mean you may serve stale unconditionally for 180 seconds — you must enforce logical deadlines.

### 11.1. Stale-if-Error Differs from SWR

- **SWR:** serves stale within a defined window while a refresh is running/triggered, without requiring the source to have reported an error.
- **SIE:** only uses stale as a fallback when the source experiences an **eligible transient error**, and before the hard cutoff has passed.

Do not reset §loadedAt§ or §sieUntil§ every time a refresh fails; doing so extends an old version indefinitely. Never treat a source §404 NOT_FOUND§ or permission denial as a valid error for serving stale.

### 11.2. Data Types That Should Not Be Served Stale

- Recently revoked access permissions or locked account status.
- Balances/quotas used for transaction decisions.
- Inventory at checkout order-confirmation steps requiring exact counts.
- Prices/contract terms that must take effect at an exact timestamp.
- Sensitive results that the current tenant/user is no longer authorized to receive.

For these data types, choose a bounded wait, load from a sufficiently fresh source, or return an explicit error; never use reducing p99 as an excuse to bypass correctness requirements.

## 12. TTL Jitter: Reducing Simultaneous Expiration, Not Curing Every Stampede

Suppose 20,000 keys are all loaded at 09:00 with an exact 60-second TTL. By 09:01, many different keys expire together, forcing the DB to reload many results. If jitter is permitted, each key can receive a different TTL within a bounded range.

~~~text
Base TTL = 60s
Actual TTL = 50s + random(0..20s)  # e.g., 50–70s
~~~

Jitter helps **spread out expiration times across keys**, reducing *expiration avalanches*. If **a single key** receives 1,000 requests/second and its TTL just expired, every request to that key can still miss concurrently; jitter **does not automatically prevent a single-key stampede**.

### 12.1. Do Not Exceed the Freshness Budget

If the business limits maximum age to 60 seconds, setting a 50–70 second TTL violates the contract on the 70-second tail. In that case, choose jitter that **does not exceed 60 seconds**, such as §45–60 seconds§, or enforce a separate hard logical deadline. When data changes and requires invalidation, jitter must never replace events/versions.

### 12.2. TTLs with Multi-Tier Caches

If Caffeine L1 has a 30-second TTL and Redis L2 has a 120-second TTL, instances may miss L1 simultaneously yet hit Redis; the DB avoids the stampede. Conversely, when both L1 and L2 are cold or the Redis key also expires, local single-flight only reduces loaders per instance; you must consider whether Redis holds a value and how refills from the source are coordinated.

## 13. Refresh-Ahead and Proactively Warming Hot Keys

**Refresh-ahead** reloads an entry before it loses freshness according to a policy rather than waiting for a cache miss. You can use:

- A bounded refresh schedule for a set of genuinely hot keys.
- §refreshAfterWrite§ or an appropriate provider refresh API.
- Prewarming after deployment/scale-out or after invalidation of very hot keys.
- Selecting keys based on real access frequency, avoiding warming all data that may never be used.

### 13.1. Caffeine refreshAfterWrite Example

~~~java
LoadingCache<String, CoursePublicView> cache =
    Caffeine.newBuilder()
        .refreshAfterWrite(Duration.ofSeconds(45))
        .expireAfterWrite(Duration.ofMinutes(2))
        .maximumSize(20_000)
        .build(key -> repository.loadByCanonicalKey(key));
~~~

§refreshAfterWrite§ makes an entry **eligible** for refresh when accessed after this interval per Caffeine's mechanism; it does not run a scheduler at exact second 45 for every key by default. During refresh, Caffeine continues returning the existing value per the LoadingCache API; verify the actual version/provider behavior and error policy. §expireAfterWrite§ and §maximumSize§ can still remove entries, so do not treat this configuration as a complete SWR/SIE implementation with a hard cutoff.

### 13.2. Preventing Refresh Stampedes

A warming job can create massive source load itself if all keys refresh on the exact same minute. You must rate-limit and bound concurrent loaders, add jitter to schedules when appropriate, and avoid running independent refresh jobs for the same key across multiple instances without coordination when the source cannot absorb it.

## 14. Negative Caching and Stampedes on Non-Existent Keys

If 500 requests concurrently query a non-existent §course:9999§, every request can miss and read the DB. Once the source has **confirmed** the ID does not exist, you can store a sentinel with a short TTL:

~~~text
Key: course-public:v3:t17:id9999
Value: NOT_FOUND
Negative TTL: 10 seconds (example)
~~~

Requests **arriving after the sentinel appears** can hit NOT_FOUND; however, requests that missed concurrently beforehand can still trigger hundreds of source reads. Therefore, single-flight still needs to apply to **confirmed negative results**, not just positive ones.

### 14.1. Do Not Cache Source Errors as 404

~~~text
Source SELECT -> 0 rows, query succeeded       => may be NOT_FOUND
Source SELECT -> timeout/503/connection lost   => UNKNOWN/ERROR, not NOT_FOUND
Read replica has not caught up with create     => 0 rows may not be reliable enough
~~~

If a timeout is turned into null and negative-cached, the API may return false 404s **after the DB recovers**. If a product is created right after the sentinel is written, you must invalidate the sentinel or accept the contracted TTL; if read-your-writes is required, you must use a sufficiently fresh source or skip negative caching on that read path.

### 14.2. Caution with Permissions

An API may intentionally return 404 instead of 403 to avoid disclosing an object's existence. You must not share a 404 caused by **insufficient permissions** as a “non-existent” sentinel under an ID-only key, because an authorized user could receive the wrong response. Keys and negative-cache policies must preserve tenant/permission boundaries.

## 15. Ensuring Freshness When Stampedes and Invalidation Occur Together

Stampede protection reduces duplicate loads, but **does not fix a loader that already read stale data**. A common race:

~~~text
t0: Loader A gets a cache miss, reads snapshot version 41.
t1: Writer W commits version 42, evicts Redis key.
t2: Loader B reads version 42 and caches version 42.
t3: Loader A writes version 41 to the shared key, overwriting version 42.
~~~

If loader A holds a lock too long and its lease expires, it can still write after B. If Caffeine/Redis uses unconditional §put§/§SET§, the cache can **regress**.

### 15.1. Separating Three Requirements

| Requirement | Common Mechanism | Must Not Be Confused With |
| --- | --- | --- |
| Reduce loaders for the same key | Single-flight, per-key lease | Checking whether data is fresh |
| Prevent overwrites from old loaders | Source version/epoch + atomic conditional put | Only checking the lock's owner token |
| Avoid populating an empty key with an old snapshot | MinVersion/commit watermark/sufficiently fresh source or valid generation | Only CAS against an existing value |

Especially when reading from a **lagging replica**: the primary has committed v42, the cache was just evicted, and the replica still returns v41. Even a single loader can populate v41 with a fresh TTL. There is no longer a stampede, yet **correctness is still broken**. The solution must honor the endpoint's consistency requirements.

### 15.2. Group Generation for Queries/Pages

Example category cache:

~~~text
category-generation:t17:c42 -> 19
category-page:v3:t17:c42:g19:p0
~~~

When membership changes, the writer increments the generation to 20 after commit. Loaders that started with g19 only write to key g19; new readers must fetch g20 and not read g19. However, you must handle the delay from commit to bump, replicas that have not caught up, and instances holding a stale local generation. Generation does not replace fetching a **sufficiently fresh result** from the source.

## 16. Load Shedding, Circuit Breakers, and Source Load Limits

Even with single-flight, thousands of **different keys** can miss at the same time, or Redis can become completely unavailable. You need to protect the DB with a load budget:

| Measure | Goal | Limitation |
| --- | --- | --- |
| **Per-key single-flight** | Reduce same-key duplicate loads | Does not block many different keys |
| **Global loader semaphore/bulkhead** | Limit running source reads | Can make requests wait or be rejected |
| **Bounded queue/waiters** | Avoid holding unbounded requests in memory | Requires appropriate overload errors and deadlines |
| **Circuit breaker** | Reduce calls to a failing source | Must not turn source errors into NOT_FOUND |
| **Backoff + jitter** | Avoid synchronized retries | Retries must still fit within the total deadline |
| **Rate limiting** | Reduce repetitive traffic from faulty clients/bots | Must not mistake legitimate users for abuse |
| **Bounded stale-if-error** | Preserve availability for stale-tolerant data | Forbidden for sensitive data; requires a hard cutoff |
| **Controlled prewarming** | Reduce cold misses on hot keys | Has a cost and may load older versions |

### 16.1. Choosing to Return Errors Is Also a Protection Strategy

When the DB is already overloaded, letting every cache-missing follower “try reading the DB one last time” can collapse the entire system. Some requests should receive a retryable error or a contracted overload response instead of continuing to consume connections. For HTTP APIs, you can use §503 Service Unavailable§ and retry guidance where appropriate; however, you cannot promise that retries will succeed.

### 16.2. Do Not Hold Locks Until Request End Unconditionally

Resources are finite: threads, connection pools, Redis connections, lock keys, waiters, and memory. Leases must have TTLs; waiters must have deadlines; leaders must have timeouts when reading the source. If the source times out and nobody cleans up §inFlight§, all subsequent requests can stay stuck even after the source recovers.

## 17. Multi-Tier Architecture: L1 Caffeine, L2 Redis, Database

~~~mermaid
flowchart TD
    R["Many API requests"] --> L1["Per-JVM Caffeine L1"]
    L1 -->|"Local miss"| L2["Shared Redis L2"]
    L2 -->|"Shared hit"| L1
    L2 -->|"Shared miss"| CO["Per-key coordination"]
    CO -->|"Leader load"| DB["Database/source"]
    DB --> CO
    CO -->|"Publish versioned value"| L2
~~~

**Goal:** local requests are served quickly on L1 hits; if L1 misses but Redis hits, the DB is unnecessary; when both miss, coordinate loading per key and protect the DB.

### 17.1. Multi-Tier-Specific Failures

1. L1 single-flight in each instance does not automatically become cluster-wide single-flight.
2. Redis L2 TTL expiring simultaneously across multiple instances causes a shared miss.
3. Redis has evicted an entry while another L1 still holds the old value, requiring TTL/invalidation propagation or generation.
4. A Redis hit on a value loaded from a slow replica does not mean the value is fresh enough for read-your-writes requests.
5. Copying a value from L2 to L1 should not arbitrarily **reset source age**; preserve §loadedAt§, §sourceVersion§, and freshness deadlines as needed.
6. During a Redis outage, L1 stale fallback is only allowed per policy; without L1, you must choose bounded source loads or return errors.

### 17.2. Is a Lock Needed for L1 Cache Misses?

Not necessarily. If Redis L2 still has the value, simply reading L2 is usually cheaper than creating a distributed lock. **Only coordinate expensive loaders on shared cache misses** or when part of the computation/load is truly costly. Putting a lock on every GET can wipe out the latency benefits.

## 18. Measuring Cache Stampedes Properly

Hit ratio is not enough. A minimal dashboard should distinguish:

| Logical Metric | Breakdown / Unit | Question to Answer |
| --- | --- | --- |
| §cache_lookup_total§ | hit, miss, error by cache name/L1/L2 | At which tier are misses happening? |
| §source_load_started_total§ | Count by cache/loader type | How many source loads started? |
| §load_coalesced_total§ | Number of followers reusing leader result | Is single-flight effective? |
| §inflight_loads§ | Active loaders over time | Is there a spike in source loads? |
| §load_waiters§ | Requests waiting on the same key, total/histogram | Are too many requests being held? |
| §source_load_duration_seconds§ | p50/p95/p99 | How fast/slow is miss-to-source result? |
| §distributed_lock_total§ | acquired, contended, expired, error | Is there lock/lease contention? |
| §stale_fill_rejected_total§ | Count | Are old loaders trying to publish after invalidation? |
| §stale_served_total§, age histogram | fresh, SWR, SIE | Is stale data served outside the freshness SLO? |
| §source_error_total§ | timeout, connection, overload | Is the source collapsing from bursts? |
| DB QPS, CPU, connection wait | Queries/s, resources | Are duplicate loads actually reduced? |
| API p95/p99 and §5xx§ errors | By endpoint, hit/miss path | Is the stampede degrading user experience? |
| Redis/Caffeine memory, eviction | Bytes/entries/evictions | Are hot keys being evicted due to RAM pressure? |

These are **illustrative metric names**, applicable via Micrometer, OpenTelemetry, Prometheus, or existing systems. Do not put full cache keys, product IDs, user IDs, or tokens into high-cardinality metric labels; use cache name, operation type, tier, and outcome instead. For hot-key debugging, you can use sampled traces/logs and handle sensitive data according to permissions.

### 18.1. Two Important Additional Metrics

**Source load amplification on the same key** during a miss window:

~~~text
load_amplification(K, window) =
    number of source loads for K / expected valid refills for K
~~~

If a key expires once and has 80 duplicate source loads, amplification may be roughly **80x** by that definition. When multiple legitimate source changes/refreshes occur within the same window, the denominator must be adjusted rather than applying one simple formula to all workloads.

**Miss burst size:** the number of requests missing the same key from the moment the entry disappears until the refill completes. This is a useful metric to distinguish a single-key stampede from distributed cache misses across thousands of keys.

### 18.2. Before and After Protection Comparison

**Illustrative** targets when testing a 1,000 req/s endpoint with 1 very hot key:

| Criterion | Without Protection | Target After Protection |
| --- | --- | --- |
| Source loads when key expires | Possibly dozens–hundreds | Near 1 per JVM; clearly bounded across instances |
| Peak DB read concurrency | Spikes sharply | Below configured load budget |
| Endpoint p99 | Spikes toward source timeouts | Within agreed SLO |
| Request timeouts/5xx | May increase with load | Does not spike due to miss waves; controlled fallback |
| Returned data | Risk of stale-write regression race | Does not violate version/freshness SLO |
| Cache memory | Scales with cache size/TTL | Does not grow unboundedly due to in-flight waiters |

A system that reduces source loads yet makes every request wait 5 seconds still fails latency goals. You must balance **load, p95/p99, correctness, and availability**.

## 19. Cache Stampede Test Scenarios

A proper test must reproduce **concurrent requests for the same key**, rather than sending sequential requests and observing the second one hit.

### 19.1. Barrier-Based Test

~~~text
SETUP:
  cache key K = MISS
  source configured with ~200 ms delay
  start 100 concurrent requests for the exact same K

ASSERT:
  - Not 100 independent source loads if single-flight is enabled.
  - Every request receives the value with the right scope and version.
  - If the loader times out, waiters do not hang forever.
  - Source calls stay within the expected bound for the deployment scope.
  - Cache after refill holds the verified valid value.
~~~

With local Caffeine in **one instance**, you can expect one loader for the same key per the atomic loading API. With **8 instances**, you must not expect a single cluster-wide loader unless distributed coordination is in place and test conditions ensure all requests actually fall within the miss window.

### 19.2. Test Case Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| Hot key TTL expiry | 100 requests miss the same key concurrently | Duplicate loaders coalesced within mechanism scope |
| Two independent keys | 50 requests K1, 50 K2 | K1/K2 do not block each other under a global lock |
| L1/L2 cold start | Scale multiple instances on empty cache | Source concurrency remains within budget |
| Evict right after commit | Writer updates then deletes hot key | Refill is coordinated, does not read wrong version |
| Loader timeout | Source leader times out | Waiters receive error/wait per deadline; in-flight state cleaned up |
| Owner lease expires | A is slower than lease, B acquires lock | A does not delete B's lock; does not regress data |
| Redis GET/SET errors | Cache outage | Does not create unbounded miss storm against DB |
| DB overloaded | Source returns 503/timeout | Circuit breaker/bulkhead activates; errors not negative-cached |
| Negative hot key | 100 requests query missing ID concurrently | Coalesce source load; write sentinel only on source confirmation |
| Create after NOT_FOUND | Write sentinel then create ID | Invalidate sentinel; new requests meet read-after-write SLO |
| Replica lag | Primary v42, replica v41 after evict | Do not publish v41 for requests requiring v42 |
| Stale fill race | R reads v41, W commits v42/evicts, R puts late | Fencing/generation prevents regression write |
| Caffeine L1 missed event | Redis already evicted | Does not serve stale violating freshness SLO |
| Simultaneous TTL on many keys | 10,000 keys expire together | Jitter/refresh/throttling reduces system-wide burst |
| Refresh storm | Multiple instances refresh K concurrently | Loaders bounded, with deadlines |
| Different permissions | Same ID, different tenant or permissions | No cross-scope coalescing or caching |
| Schema change | New reader, old cache bytes | No contract deserialization mismatch |
| Memory pressure | Early Caffeine/Redis eviction | Source does not collapse from unexpected misses |

### 19.3. Controlled Failure Injection Testing

In a test environment:

~~~text
T0: Redis MISS, DB=sourceVersion 41.
T1: Leader A starts source.load(K), pauses before put.
T2: Writer W COMMITs sourceVersion 42, evicts and bumps generation.
T3: Follower/loader B can fetch v42 data.
T4: Release A, letting A attempt to publish v41.
T5: Re-read API with minVersion=42.
ASSERT: Does not return v41; no stuck lock/future; source loads remain bounded.
~~~

If you only mock §cache.get§/§cache.put§, you may fail to reproduce the atomicity of Redis scripts/transactions, Caffeine mapping, network latency, and lease races. When you need to verify guarantees, use real providers and databases in an integration environment; never intentionally break production for testing.

## 20. Case Study

An online learning platform has an endpoint §GET /courses/735§ receiving 1,200 req/s during peak study hours. The service runs 8 Spring Boot instances, Caffeine L1 on each instance, shared Redis L2, and a PostgreSQL read replica for cache misses. Each §CoursePublicView§ has a 5-minute Redis TTL; normal source read time is around 120 ms.

When an administrator updates the course title, the primary commits version 42 and the service evicts Redis. The replica may lag on version 41 for 2 seconds. At that moment, all L1 caches are near TTL expiry, and hundreds of requests miss both L1 and L2 simultaneously. Some workers read v41 while others read v42. The system plans to enable §@Cacheable(sync = true)§ and set a 3-second Redis lock for the key.

**Questions:**

1. Trace the chain of causes leading a single key to generate multiple DB queries. At §1,200 req/s§ and §120 ms§, estimate how many requests can fall into the miss window without coordination.
2. Does §@Cacheable(sync = true)§ guarantee only one loader across all 8 instances? Why or why not?
3. How does a Redis lock reduce load, and what risks arise if the owner dies or the lease expires?
4. Why do locks and single-flight **not** automatically guarantee the cache stores v42?
5. Propose a read flow fresh enough after an update while the replica is still on v41; if you do not want to route all traffic to the primary, how do you bound the fallback?
6. Is TTL jitter helpful in this scenario, or mainly for a different situation?
7. Should stale public metadata be served? If yes, what deadlines and invalidation policies must be defined?
8. Propose at least six metrics and five test cases to measure benefits and correctness.

### 20.1. Suggested Solutions

**1.** Cache misses after eviction cause every request to query the replica before a new value is SET. Initial estimate: §1,200 × 0.12 ≈ 144 requests§ entering the miss window together, excluding source slowdowns, queuing, and bursts.

**2.** Not by default. §sync = true§ depends on the cache provider and scope; single-flight via Caffeine L1 is only per JVM. You must measure and design explicitly if you want coordinated loading across all 8 instances.

**3.** A Redis lock lets one loader acquire the right to populate the shared key; followers wait with a deadline. The lease can expire while the old leader is still running; use an owner token for safe unlocking and sourceVersion/generation to prevent stale puts.

**4.** Because even a single loader can still read replica v41 and write v41 with a fresh TTL. To meet freshness requirements, you must read from the primary, wait for the replica to reach minVersion/commit watermark, or verify reliable progress before publishing.

**5.** After an update, for requests needing v42, ignore cached value v41 and route to primary or a verified replica; apply bounded waits + bounded primary fallback, single-flight, source concurrency limits, and an error policy on deadline expiry. For public data requiring only eventual consistency, use TTL/refresh within the freshness budget.

**6.** Jitter prevents many different keys from expiring simultaneously; it does not coalesce requests for **one hot key** after eviction. Use it within the permitted data age limit.

**7.** Yes for public metadata if business-approved: §freshUntil§, §swrUntil§, §sieUntil§, and a hard cutoff. Eviction/generation on source changes must take precedence; never serve stale for permissions or prices requiring immediate updates.

**8.** Measure source loads/peak concurrency, coalesced waiters, Redis lock acquisition/contention/expired, L1/L2 cache hits/misses, DB QPS, API p95/p99, sourceVersion lag, stale fills rejected, timeouts/5xx, and memory. Test hot-key bursts, Redis outages, owner lease expiry, replica lag, stale fills, negative keys, and permission isolation.

## 21. Pre-Deployment Checklist for Stampede Protection

~~~text
Unit of caching: object, query, page, collection, or negative entry?
Which hot keys have heavy repeated access and expensive source loads?
Does the key include tenant, locale, permissions, filters, and schema version?
On a miss, how many concurrent requests load the exact same key?
Miss causes: TTL, eviction, invalidation, cold start, outage?
Does local single-flight ensure atomic mapping and cleanup?
How many instances can load the key concurrently with local mechanisms alone?
Is distributed coordination needed based on real source load metrics?
Does the Redis lease have TTL, owner token, safe unlock, and deadlines?
If the lock owner dies or lease expires, can an old worker put stale data?
Is there sourceVersion/generation/fencing at the cache write point?
If the cache key is empty, does the loader verify the source is fresh enough?
How long do followers wait at most? What error/fallback is returned on timeout?
Are there global concurrent source read limits and backpressure?
Does negative caching distinguish confirmed not-found from source errors?
Are SWR/SIE truly permitted by the business and bounded by a hard cutoff?
Does TTL jitter stay within the freshness budget?
Do refresh/prewarm jobs run simultaneously across multiple instances?
Do Redis L2 and Caffeine L1 have consistent TTL/invalidation/loadedAt?
Is the source a primary or lagging replica? How is read-your-writes protected?
Do metrics measure in-flight loads, coalesced requests, locks, DB QPS, p95/p99?
Have same-key bursts, lock timeouts, cache outages, retries, and stale fills been tested?
~~~

**Key Takeaway:** **A cache stampede occurs when multiple requests simultaneously miss the cache and reload the same key before a new entry becomes reusable.** Stampede protection requires per-key loader coalescing, concurrency limits, and cross-instance coordination to the degree actually needed. TTL jitter spreads expiration across many keys, SWR can reduce wait times for stale-tolerant data, and Redis locks must include timeouts and fencing. Most importantly: **reducing duplicate loads must never compromise freshness, access control, or the correctness of cached data**.
