# Distinguishing refresh, reload, preload, and warm-up

> **Module:** DATA_CACHING · **Chapter:** Data Refresh

A cache system that aims to be both fast and sufficiently fresh must answer two different questions: **when should fresh data be fetched from the source?** and **how do we keep the cache ready before requests need that data?** In technical discussions, the four terms **refresh**, **reload**, **preload**, and **warm-up** are often used interchangeably. In reality, they describe **different purposes or steps** in the cache lifecycle. Confusing them can lead a team to deploy a job that warms the entire dataset while believing they have a refresh policy, or to use a synchronous delete-and-reload operation while believing it is a non-disruptive refresh.

In the **DATA_CACHING** module, the goal is to design caches to reduce latency and data source load while maintaining control over correctness, freshness, and capacity. This lesson distinguishes the terms, builds read/write flows, analyzes TTL, eviction, invalidation, cache stampede, and distributed caching, and describes how to apply them with **Caffeine, Redis, and Spring Cache**. Finally, we design tests and metrics to verify effectiveness.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the differences between **refresh**, **reload**, **preload**, and **warm-up**, even when a library uses these terms with its own specific semantics.
2. Identify the triggers, execution timing, purpose, and risks of each approach.
3. Distinguish between **cache miss → load**, **force reload**, **refreshing an existing entry**, and **preloading ahead of traffic**.
4. Design soft TTL/hard TTL, stale-while-revalidate (SWR), stale-if-error (SIE), and refresh failure handling without extending stale data indefinitely.
5. Apply Caffeine `LoadingCache`, Spring Cache `@Cacheable`/`@CachePut`/`@CacheEvict`, and Redis within the exact boundaries of each tool.
6. Protect the source from stampedes and protect the cache from late-arriving new results, replica lag, or incorrect authorization.
7. Measure warm-up readiness, refresh success, hit ratio, data staleness, source load, and p95/p99 latency.

## 2. Comparison Table of the Four Concepts

| Concept | Primary Question | Common Triggers | Existing Value During Execution | Primary Goal |
| --- | --- | --- | --- | --- |
| **Refresh** | "How do we renew an existing entry?" | Refresh age reached, event, schedule, or manual request | Can be kept to serve during refresh if the contract allows | Increase freshness while reducing disruption/misses |
| **Reload** | "Fetch the value from the source right now?" | Cache miss, forced reload, refresh callback, or error recovery | May not exist, or intentionally bypassed | Produce a fresh copy of the data from the source |
| **Preload** | "Which keys should be loaded **before** users access them?" | Startup, pre-campaign, post-deploy, predictive job | Usually no entry yet or preparing a new generation | Reduce cold misses for a selected key set |
| **Warm-up** | "How do we bring the cache to a state hot enough to serve?" | Startup, rollout, autoscale, outage recovery | May combine load/refresh/preload and natural traffic | Meet hit rate, latency, and readiness targets |

**Key takeaway:** The four terms are not mutually exclusive APIs. A **refresh** may invoke a function named `reload` to fetch new data; a **preload** job performs many loads; and that entire job may be part of a **warm-up** plan. Describe behavior, not just method names.

### 2.1. Distinguishing by Subject of Action

~~~text
                 CACHE LIFECYCLE

  Cold / no value ---- preload/load ----> Existing entry
         |                                       |
         |    Request cache miss -> reload/load  |
         |                                       v
         |                                Entry fresh enough
         |                                       |
         |                          Refresh threshold reached
         |                                       v
         |                           Refresh source -> new entry
         |                                       |
         +--------- TTL expire / eviction <------+

  Warm-up = the entire process of bringing the key set + infrastructure to readiness,
            which may go through one or more of the branches above.
~~~

Here, "reload" is used broadly to mean **re-reading the source to build the value**. Some libraries name the callback `load` for the initial load and `reload` for refreshing an existing value; therefore, **the provider's API semantics must be verified separately**.

## 3. Reload: Fetching Fresh Data from the Source

In general usage, **reload** is the operation of re-reading or recomputing data, typically to replace an old value or fill a gap caused by a cache miss. A reload can be initiated by a user request, a refresh scheduler, or the cache provider itself. The core aspect is **the task of accessing the source**, not the policy of retaining an old entry.

### 3.1. Reload on Cache Miss

Cache-aside example with key `course-public:v3:t17:id735:vi`:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API
    participant Cache
    participant Source as Database/source
    C->>API: GET /courses/735
    API->>Cache: GET canonical key
    Cache-->>API: MISS
    API->>Source: Load course 735
    Source-->>API: Value version 42
    API->>Cache: SET value v42 + TTL
    API-->>C: Return v42
~~~

This is a **synchronous reload/load triggered by a miss**: the client typically waits for the source to respond. If 100 requests miss the same key simultaneously, all 100 may start duplicate reloads unless single-flight is used.

### 3.2. Force Reload Even on a Cache Hit

An administrative command may request:

~~~text
reloadNow(course:735):
  bypass cached value
  read authoritative source
  publish verified result if not superseded
~~~

Force reload is commonly used after data fixes, during debugging, or for incident recovery. It does not mean you must `DEL` before loading; you can keep the old value while **bypassing it for requests that require strong freshness**, and only replace the value after reading the source succeeds. The design must specify whether other requests may continue reading the old value in the meantime.

### 3.3. Reload vs. Cache Invalidate

**Invalidate** makes the old copy unusable; **reload** builds a new copy from the source. These are two distinct actions:

~~~text
DB commit version 43
-> invalidate old key
-> next GET misses and reloads
~~~

Or:

~~~text
DB commit version 43
-> fetch authoritative v43
-> conditionally replace cache v42 with v43
~~~

The second approach can avoid a gap, but it must guard against races. There is no single ordering suitable for every system; the decisive point is that the final published value must have the right version/generation and must never contain uncommitted data.

## 4. Refresh: Renewing an Entry Without Necessarily Deleting It Immediately

**Refresh** describes the policy of bringing an old value to a fresher state. In many cache loaders, refresh can run **asynchronously**; requests reading during the refresh may receive the old value, **if** the freshness contract permits it.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API
    participant Cache
    participant Source
    C->>API: GET course:735
    API->>Cache: GET key that reached refresh threshold
    Cache-->>API: Existing value v42
    API->>API: At most one refresh loader per key
    API-->>C: Return v42 if stale is allowed
    API->>Source: Load new version
    Source-->>API: v43
    API->>Cache: Conditional replace v42 -> v43
~~~

Unlike reload after a miss, the entry **can continue to exist during refresh**. However, this is not guaranteed by every system called "refresh": some products implement refresh synchronously or delete the entry before reloading. Therefore, you must always verify the specific behavior of the provider.

### 4.1. Age-Based Refresh vs. Expiration

| Milestone | Meaning | What Requests May Encounter |
| --- | --- | --- |
| Fresh threshold | Value is still fresh enough; no refresh needed | Fast cache hit |
| Refresh eligibility | Value is old enough to attempt renewal | Conditional stale hit; refresh begins |
| Expiration / hard TTL | Cache provider no longer allows using the entry, or business rules forbid exceeding max age | Miss, reload, or error response |

Suppose an entry is loaded at 09:00, eligible for refresh after 60 seconds, and hard-expires after 180 seconds:

~~~text
09:00                  09:01                         09:03
  |----------------------|-----------------------------|
         Fresh             Eligible for refresh        Hard cutoff
                           (may serve stale)           do not serve stale
~~~

In Caffeine, `refreshAfterWrite` and `expireAfterWrite` are two separate policies. Refreshing after a threshold does not mean the value is immediately expired; expiration does not guarantee that a successful refresh occurred beforehand.

### 4.2. Refresh Success and Refresh Failure

If refresh succeeds, the system can write the new version and set a new freshness milestone based on the successful load/verification. If refresh fails:

- Do not automatically turn a source error into `NOT_FOUND`.
- You may continue serving the old entry **only within its allowed age**.
- Record metrics and bound retries/backoff; do not spawn a new refresh on every request.
- Do not "reset the TTL" of an old entry merely because the source could not be read.
- Once past the hard cutoff, you must load sufficiently fresh data from the source or return an appropriate error—never keep stale data indefinitely.

### 4.3. Event-Driven Refresh vs. Time-Based Refresh

A DB update can emit `CourseChanged(version=43)` and request an immediate refresh without waiting for a time threshold. In that case:

~~~text
DB COMMIT v43
-> event-driven refresh(key, requiredVersion=43)
-> fetch from a sufficiently fresh source
-> publish cache v43 if generation/version is valid
~~~

If the refresh loader reads from a replica that has not yet replayed v43, it may fetch v42 and inadvertently "refresh" with **stale data**. You must verify `minVersion`/commit progress or use the primary when read-after-write is required.

## 5. Preload: Populating Known Keys Before They Are Needed

**Preload** (*pre-populate*) is proactively loading a set of keys when there are no real requests yet or ahead of an expected traffic surge. The goal is to avoid cold misses at sensitive times.

For example, before an online class with 10,000 attendees, the system knows course 735 is popular. A job runs before class starts:

~~~text
selectedKeys = hottestCourses(next30Minutes)
for each key in selectedKeys:
    loadFromAuthoritativeSource(key)
    putIfVersionValid(key, value, ttl)
~~~

Preload **does not need to load every key**; the key set should be based on traffic/importance and RAM/QPS budgets.

### 5.1. Suitable Scenarios

- Before campaigns, peak hours, online exams, or high-viewership events.
- When deploying a new release with a new cache namespace/serializer.
- After Redis restarts/loses data or a cluster has just failed over across regions.
- When scale-out creates cold local Caffeine L1 caches that need a core set of keys populated.
- After a large batch update at the source when a new projection needs to be prepared.

### 5.2. Preload Does Not Guarantee Always-Fresh Data

If preload runs at 08:30 but the source changes at 08:59, by 09:00 the data may already be stale. Preload only decides **when to load ahead of requests**; you still need TTL, refresh, invalidation, and the right read source. A preload job running **after a mutation while reading a lagging replica** can even create a stale entry with a fresh TTL.

### 5.3. Risks of Overly Broad Preloading

Suppose raw data for 100,000 entries at 2 KiB each:

~~~text
100,000 * 2 KiB = 200,000 KiB
                  ≈ 195.3 MiB of raw value data
~~~

This figure excludes keys, metadata, serializer overhead, allocator overhead, replication, fragmentation, and JVM overhead. If only 5% of keys are actually used, preloading everything increases DB reads, consumes RAM, and can push **hot keys** out of the cache via eviction. Measure *preload usefulness* and bound frequency/concurrency.

## 6. Warm-up: The Process of Reaching a Cache-Ready State

**Warm-up** is not a single GET/SET operation. It is the process of bringing **a cache set or an entire service** from a cold state to a threshold ready to serve traffic.

Warm-up can include:

1. **Selecting important keys** via access logs/frequency statistics.
2. **Preloading** selected keys from a sufficiently fresh source.
3. **Refreshing** overdue entries during warming.
4. **Loading via canary traffic or controlled synthetic traffic**.
5. **Throttling source load** via batching, rate limits, and concurrency limits.
6. **Measuring readiness**: hit ratio of critical keys, p95/p99, source QPS, errors, and memory.

### 6.1. Preload Is a Technique; Warm-up Is an Operational Goal

For example:

~~~text
Preload job:
  "Loaded 500 course keys."

Warm-up acceptance:
  "Under representative traffic, 95% of catalog requests are served
   within the latency budget without exceeding DB QPS, with no policy-violating
   stale reads, and with the working set within memory limits."
~~~

A "successful" preload job does not prove warm-up succeeded, because it may have loaded **the wrong keys**, stale versions, or entries that get evicted right before traffic arrives.

### 6.2. Warm-up Before Routing Traffic to an Instance

A rollout plan:

~~~mermaid
flowchart TD
    A["New instance technically ready"] --> B["Dependency health check"]
    B --> C["Bounded preload of hot keys subset"]
    C --> D["Canary traffic / synthetic reads"]
    D --> E{"Readiness SLO met?"}
    E -->|"Yes"| F["Ramp traffic gradually"]
    E -->|"No"| G["Throttle load, continue warm-up with deadline"]
    G --> D
    F --> H["Monitor hit/miss, QPS, p99, memory"]
~~~

Do not block an entire deployment indefinitely because one key failed to load. Establish deadlines and tiered readiness by key criticality, with business-appropriate fail-open/fail-closed policies; never route critical traffic onto a "falsely warm" cache populated from an insufficiently fresh source.

### 6.3. Local Cache Warm-up vs. Shared Cache Warm-up

- **Shared Redis L2:** preloading a shared key set benefits multiple instances together.
- **Local Caffeine L1:** a new JVM is still cold even if Redis has keys; warm-up can read through Redis to warm the needed keys per instance.
- **Preloading once on API 1** does not automatically populate Caffeine L1 on API 2.
- A scale-out of 20 instances warming simultaneously can **trigger a stampede against Redis or the DB** if uncoordinated.

## 7. Same Scenario, Four Terms Used Properly

Suppose `GET /api/courses/735` is called repeatedly during a class.

| Time / Condition | Behavior | Recommended Term |
| --- | --- | --- |
| Before 09:00, class has not started | Job loads course 735 ahead of time | **Preload** |
| 08:55–09:00, preparing Redis and JVMs | Warming the key set, measuring readiness, admitting instance to traffic | **Warm-up** |
| 09:01, entry is old enough to renew but still servable | A loader re-reads the source and replaces the value upon success | **Refresh** |
| 09:02, entry was evicted; request misses and must read source | Re-loading the value into cache | **Reload/load** |
| 09:03, admin demands fetching the current version immediately | Bypassing cache and reading primary | **Force reload** |

**Refresh may perform a reload internally.** When a library method named `reload` is invoked by a refresh mechanism, the method's actual job is loading the new value, while the request-serving strategy during the wait is decided by the refresh mechanism.

## 8. Decision Flowchart for Choosing an Approach

~~~mermaid
flowchart TD
    A["Incoming read request?"] -->|"Yes"| B{"Valid cache entry?"}
    B -->|"Absent"| C["Load/reload with single-flight"]
    B -->|"Present, still fresh"| D["Return cache hit"]
    B -->|"Present, nearing freshness limit"| E{"Business allows stale?"}
    E -->|"Yes"| F["Coordinated refresh + hard cutoff"]
    E -->|"No"| G["Read/verify sufficiently fresh source"]
    A -->|"Not yet, traffic upcoming"| H["Select hot keys"]
    H --> I["Rate-limited preload"]
    I --> J["Measure warm-up readiness"]
    J --> K{"Hit/latency/memory met?"}
    K -->|"Yes"| L["Roll out traffic"]
    K -->|"No"| M["Adjust key set or loading source"]
~~~

This is an illustrative diagram; not every application needs all four operations. For small immutable tables, a one-time preload and long TTL may suffice. For access permissions requiring immediate decisions, avoid serving stale data and consider reading the authoritative source rather than asynchronous refresh.

## 9. Caffeine: Distinguishing Load, Refresh, and Expire

Caffeine provides local in-JVM caching and loader mechanisms that prevent multiple requests from loading the same key concurrently within a cache instance.

### 9.1. LoadingCache for Initial Load and Refresh

Java example:

~~~java
LoadingCache<String, CoursePublicView> localCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(60))
        .expireAfterWrite(Duration.ofMinutes(3))
        .build(key -> repository.loadByCanonicalKey(key));

// First access when key is absent: loads one value.
CoursePublicView first = localCache.get("t17:vi:course735");

// Subsequent request: can read the existing entry;
// when eligible for refresh, the provider triggers the corresponding refresh.
CoursePublicView next = localCache.get("t17:vi:course735");
~~~

**Exact explanation:**

- `LoadingCache.get(key)` loads when absent, with per-key loading synchronization scoped to that cache instance.
- `refreshAfterWrite(60s)` makes an entry **eligible for refresh when accessed** after that duration; it does not guarantee a background timer scans and refreshes every key at second 60.
- During an asynchronous refresh, the existing value may continue to be served according to `LoadingCache` behavior; check your Caffeine version and loader failure rules.
- `expireAfterWrite(3m)` is a separate expiration policy. Entries may also be evicted early by `maximumSize`.
- The loader performs a **real** source access. If it reads a lagging replica or uses the wrong scope, refresh can still put stale data into the cache.

### 9.2. Custom Reload Callback When `oldValue` Is Needed

Some `CacheLoader`/provider APIs use `load(key)` for misses and `reload(key, oldValue)` for refreshing an existing entry. Example illustrating the callback idea:

~~~java
CacheLoader<String, CoursePublicView> loader = new CacheLoader<>() {
    @Override
    public CoursePublicView load(String key) {
        return repository.loadByCanonicalKey(key);
    }

    @Override
    public CoursePublicView reload(
            String key, CoursePublicView oldValue) {
        // Can use oldValue for delta / conditional fetch
        // if the source and contract truly support it.
        return repository.loadByCanonicalKey(key);
    }
};
~~~

This example only illustrates the **callback name**; return types and `reload` overloads can differ across Caffeine/Guava and versions. Do not copy APIs from one library to another without checking the actual signature. If applying incremental refresh, verify that the delta is complete and `oldValue` belongs to the expected `sourceVersion`.

### 9.3. Caffeine Refresh Is Not Distributed Refresh

With 8 JVMs, each having its own `LoadingCache`, 8 requests can trigger 8 refreshes of the same key. If the source is very expensive, consider coordinating via Redis, using a shared L2, or accepting duplicate loads if measured to be safe. Do not trade away system latency and stability for a distributed lock without a quantified need.

### 9.4. Do Not Use `expireAfterAccess` as a Max-Age Guarantee

`expireAfterAccess` extends the lifetime whenever an entry is accessed. A very hot key may never expire under that policy even if the source data has changed. To bound age from load/write time, use `expireAfterWrite` or deadline logic. If the system uses SWR/SIE, a separate policy layer must enforce soft/hard TTLs rather than relying on provider refresh/expire settings to infer every business rule.

## 10. Spring Cache: Which Annotation Maps to Which Operation?

Spring Cache is a caching abstraction; its annotations describe **when to read/write/delete cache entries**, not how to build an asynchronous refresh pipeline with queues, deadlines, or distributed locks.

| Annotation / Mechanism | Primary Behavior | What It Does Not Do Automatically |
| --- | --- | --- |
| `@Cacheable` | Returns on hit; invokes method and caches result on miss | Does not run scheduled refreshes or guarantee a fresh source |
| `@Cacheable(sync = true)` | Requests the provider to coalesce loads for the same key if supported | Does not create distributed single-flight or a hard stale policy |
| `@CachePut` | Executes the method and writes its return value into the cache | Does not verify the method reloaded from a trustworthy source |
| `@CacheEvict` | Removes matching entries | Does not trigger reload or evict all dependencies |
| `CacheManager` / cache provider config | Controls cache names, TTL/size/serializer per provider | Does not know business invalidation rules or `sourceVersion` |

### 10.1. Cache-Aside with `@Cacheable`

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
    public CoursePublicView getPublic(
            long tenantId, String locale, long courseId) {
        return repository.loadPublicView(tenantId, courseId, locale);
    }
}
~~~

This snippet illustrates **loading on miss**. `sync=true` depends on provider support for synchronized callbacks and only applies within the supported scope. A shared Redis cache does not automatically gain a distributed lock merely because the method specifies `sync=true`.

### 10.2. `@CachePut` Is Not a "Reload" Button

~~~java
@CachePut(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public CoursePublicView updateCacheFromSource(
        long tenantId, String locale, long courseId) {
    return authoritativeRepository.loadPublicView(
        tenantId, courseId, locale);
}
~~~

This method **can serve as a refill step** when it genuinely calls a sufficiently fresh source and the cache interceptor writes the result to the right key. However, `@CachePut` only guarantees invoking the method and storing its return value per Spring Cache semantics; if the method returns a stale copy from a replica, the cache will be updated with that stale copy. If DB writes use transactions, the timing of cache publication relative to commit/rollback must be designed explicitly; annotations do not create an atomic transaction with Redis.

### 10.3. `@CacheEvict` and Reload-on-Next-Access

~~~java
@CacheEvict(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public void evictCourse(long tenantId, String locale, long courseId) {
    // Example: service only requests evicting a specific cache entry.
}
~~~

After eviction, the next GET can miss and invoke the loader. That is **reload on miss**, not proactive refresh. If data has locale/filter variants or dependent query/page caches, all affected keys must be handled; evicting one key does not automatically clear related projections.

### 10.4. Proxy and Transaction Boundaries

- Under standard Spring proxy configuration, calling `this.getPublic(...)` inside the same bean may bypass `@Cacheable`. A preload/warm-up job must call through the proxy or use a properly designed cache API directly.
- `@Transactional` does not make `@CachePut`/`@CacheEvict` atomic with the DB.
- Evicting before commit can open a window where readers load pre-commit data. Evicting after commit can still suffer **stale fill** if an older loader finishes late.
- For durable post-commit event delivery, consider a **transactional outbox** or equivalent mechanism; in-process events risk loss on crash.
- `@Transactional(readOnly=true)` does not automatically route to a replica unless configured; conversely, routing to a lagging replica can make refreshes return stale data.

## 11. Redis: Shared Storage and TTL Without a Built-In Refresh Coordinator

Redis stores values across multiple instances:

~~~text
SET course-public:v3:t17:vi:id735 "<serialized-value>" EX 180
GET course-public:v3:t17:vi:id735
TTL course-public:v3:t17:vi:id735
~~~

`EX 180` is an illustrative 180-second physical TTL; the actual payload must be serialized per contract. Redis **does not automatically** call your repository to refresh upon expiration; once the key disappears, the application is responsible for reloading and resetting TTL.

### 11.1. Preloading with Redis

A job can load a set of hot keys and `SET` them with an appropriate TTL. Before publishing, it must:

1. Verify the key includes the appropriate tenant/locale/permissions/schema scope.
2. Read from a source fresh enough for the endpoint's policy.
3. Check `sourceVersion` or generation if concurrent writers exist.
4. Perform a **conditional put** so it does not overwrite a newer value backward.
5. Bound batch size, rate, and concurrent loads.

If a preload job uses an unconditional `SET`, a slow job can write v41 **after** a request-serving worker has already published v42.

### 11.2. Soft TTL / Hard TTL with Redis

If SWR or SIE is needed, the application can store an envelope:

~~~json
{
  "loadedAt": "2026-01-12T09:00:00Z",
  "sourceVersion": 42,
  "freshUntil": "2026-01-12T09:01:00Z",
  "swrUntil": "2026-01-12T09:01:30Z",
  "sieUntil": "2026-01-12T09:03:00Z",
  "value": {
    "courseId": 735,
    "title": "Cache Design"
  }
}
~~~

To still serve the value during the SWR/SIE window, Redis must **retain the bytes long enough**; the physical TTL must not be shorter than the period you want to keep the value. However, the mere existence of the key does not mean stale data may be served at all times. The application must verify logical deadlines, invalidation state, and authorization. If the source times out during SIE, never reset `loadedAt`/`sieUntil` to extend the old value indefinitely.

### 11.3. Redis Lock for Refresh and Its Limits

Across multiple JVMs, you can use a per-key lease:

~~~text
SET refresh-lock:course:t17:id735 <owner-token> NX PX 3000
~~~

- `NX` acquires the lock only if it does not already exist.
- `PX 3000` is an illustrative 3-second lease; it is not a universal duration for all sources.
- `owner-token` is a unique token identifying who may release the lock.
- The lock-holding worker must **recheck the cache** after acquiring the lock and load only if still needed.
- Waiting followers must have a deadline/backoff; never hold threads or connections indefinitely.

Release the lock by **atomically comparing the owner token and deleting**, never via unconditional `DEL`. Even with proper lock release, an old worker whose lease expired can still write a late value; **fencing/`sourceVersion`/generation** is required at publish time.

You do not need a distributed lock on every GET: typically consider it only for **shared cache miss/refresh** when the source is too expensive to tolerate a few duplicate loaders.

## 12. Lifecycle Coordinating Refresh, Reload, Preload, and Warm-up

A general cache-aside design uses these states:

~~~text
ABSENT / EVICTED
   |  (reload on miss, preload before traffic)
   v
FRESH
   |  (refresh threshold reached)
   v
REFRESH_ELIGIBLE
   |  (one refresh loader)
   +----------------------> FRESH (source confirms new version)
   |                                  |
   +-- source error ------------------+--> OLD_VALUE_ALLOWED (if policy permits)
   |
   +-- hard cutoff / invalidation --------> ABSENT_OR_UNUSABLE
~~~

**Warm-up** encompasses selecting and loading many keys along with measuring results. It is not a state of a **single** entry because some critical keys may meet their target while many other keys remain cold.

### 12.1. An Illustrative Read Policy

~~~text
read(request, consistencyRequirement):
    authorize(request)
    key = canonicalKey(request)
    e = cache.getBestEffort(key)

    if e exists and schemaAndScopeMatch(e)
        and notInvalidated(e)
        and satisfiesMinVersion(e, consistencyRequirement):

        if now < e.freshUntil:
            return e.value

        if now < e.swrUntil and policy.allowsStale(request):
            scheduleAtMostOneRefreshPerKey(key, e.sourceVersion)
            return e.value

    # Only load synchronously when needed; coalesce requests for the same key.
    try:
        loaded = singleFlight(key, lambda:
            loadFromSourceMeetingRequirement(request))
        if loaded is CONFIRMED_NOT_FOUND:
            handleNegativeCacheWithSeparatePolicy(key)
            return NOT_FOUND
        publishIfNotSuperseded(key, loaded)
        return loaded.value

    catch TransientSourceError error:
        if e exists and now < e.sieUntil
            and policy.allowsStaleIfError(request, error)
            and stillNotInvalidated(e)
            and satisfiesMinVersion(e, consistencyRequirement):
            return e.value
        throw error
~~~

This is **pseudocode**, not production code. Operations like `publishIfNotSuperseded`, `stillNotInvalidated`, `singleFlight`, and `minVersion` checks require proper concurrency guarantees and an authoritative source. Never implement an unprotected `GET version` followed by `SET` in Redis when multiple loaders exist.

### 12.2. Choosing Synchronous vs. Asynchronous

| Situation | Reasonable Approach | Trade-off |
| --- | --- | --- |
| Miss with no value and immediate result needed | Synchronous reload, wait with deadline | Increases p95/p99 when source is slow |
| Entry still within SWR | Background refresh, return stale if permitted | Introduces a window of stale data |
| Entry just underwent critical invalidation | Do not serve known-invalid stale data; load fresh source | May increase latency |
| Ahead of expected traffic surge | Bounded batch preload | Consumes RAM and source capacity ahead of traffic |
| New instance or freshly started Redis | Warm-up with readiness goal | Slower traffic ramp; requires capacity planning |
| Source failure within SIE window | Bounded stale fallback | Better availability, lower freshness |
| Source failure after hard cutoff | Return error / shed load per contract | Never mask errors with expired data |

## 13. Invalidation, Refresh, and Race Conditions

Renewal is not only about latency: two loaders can return **two different versions**.

### 13.1. Stale Refresh Completing After a Writer

~~~text
T0: Cache holds v41; refresh A starts loading v41 from replica.
T1: Writer COMMITs v42 on primary.
T2: Invalidation deletes v41 from Redis.
T3: Reload B reads v42 from primary and writes cache v42.
T4: Refresh A completes late and writes v41 to the same key.
T5: New requests hit v41 with a fresh TTL if no fencing exists.
~~~

**Ways to mitigate risk:**

- Monotonically increasing source version/epoch, checked conditionally at cache write time.
- Key carries a new generation after mutation; old loaders only write to old generation keys.
- After commit, refreshes must read a source at least at the new `minVersion`/commit progress.
- Protect **empty keys** after eviction as well: CAS against an existing value does not know the minimum source version when no entry is present.
- For sensitive decisions, bypass cache or verify against the source on the read path.

### 13.2. Invalidation Does Not Always Require Eager Reload

When a write invalidates cache data, **evicting** and waiting for the next read to reload is a valid policy if the key is not hot. Eagerly reloading every invalidated key can cause write amplification and overload the DB during batch updates. Proactive preload/refresh should only run on keys with measured demand.

### 13.3. Queries, Pages, and Collections Must Also Be Renewed

A course moves from category 42 to 43:

~~~text
course-view:735                    (if DTO contains category)
category-page:c42:*                (lost a member)
category-page:c43:*                (gained a member)
course-count:category42/43         (counts changed)
search-results:<related filters>   (membership/sort changed)
featured-courses                  (if dependency exists)
~~~

Refreshing only `course-view:735` does not automatically fix pages or counts. A query that previously **did not contain** course 735 can also become wrong once 735 matches its filter. Use dependency mapping, group generations, or TTL policies aligned with each value type's freshness requirements.

## 14. Refresh When the Read Source Is a Lagging Replica

A common design: writes go to primary; GET misses/refreshes read from a read replica. If the replica has not yet replayed the mutation, a "refresh" can actually **reload stale data**.

~~~text
09:00:00.000  Primary has v42.
09:00:00.100  Primary COMMITs v43.
09:00:00.120  Redis is invalidated.
09:00:00.150  Refresh/reload reads replica still at v42.
09:00:00.160  Redis SETs v42 with TTL 300s.
09:00:01.500  Replica finally catches up to v43.
~~~

Result: replication lag was only ~1.4 seconds, yet the cache can hold v42 for minutes. Avoid this bug by:

1. **Reading primary** for refreshes requiring read-after-write.
2. **MinVersion/commit watermark:** trust a replica only if proven to have replayed up to the required mark.
3. If not caught up, bounded wait followed by primary fallback or controlled error.
4. **Never publish stale results** into cache keys/generations intended for a newer version.
5. For public metadata requiring only eventual consistency, define and monitor a staleness budget rather than promising instant freshness.

A preload job reading from a replica must check the same conditions. **Loading ahead of time does not mean loading the right version.**

## 15. Negative Caching During Reload and Refresh

If `GET /courses/9999` returns no record from a trustworthy source, you can store a `NOT_FOUND` sentinel with a short TTL to prevent repeated misses on the same key:

~~~text
Key: course-not-found:v1:t17:id9999
Value: CONFIRMED_NOT_FOUND
TTL: 10 seconds (example)
~~~

However:

- Timeout/503/connection loss is **UNKNOWN/ERROR**, not `NOT_FOUND`.
- A read replica that has not replayed a create may return 0 rows; do not negative-cache that as absolute proof if clients require read-your-writes.
- A sentinel becomes stale when the object is later created; invalidate on create/restore or use a sufficiently short negative TTL per contract.
- If a 403 from the source is mapped to 404 to hide existence, do not share that 404 as "does not exist" across other users/tenants.
- A failed refresh of a sentinel is no reason to extend the sentinel indefinitely.

Single-flight also helps for **the same non-existent key**, since concurrent requests arriving before the sentinel is written could otherwise query the DB simultaneously.

## 16. Preventing Cache Stampedes During Load and Refresh

A hot key receives `1,000 requests/s`; a single DB load takes `80 ms`. If the key expires and every request loads independently, a rough order-of-magnitude estimate is:

~~~text
1,000 req/s * 0.08s = ~80 requests
~~~

Dozens of source loads for the same key can occur before a new entry appears. If the DB slows to 400 ms under overload, the number of requests falling into the miss window can rise toward ~400 by the same estimate. Do not treat these numbers as exact predictions—traffic bursts, queuing, and timeouts also affect the outcome.

### 16.1. Anti-Stampede Toolkit

| Technique | Primary Effect | Limitation |
| --- | --- | --- |
| Per-key single-flight | One loader / group of waiters per key within one instance | Does not coalesce across other JVMs |
| Caffeine atomic loading | Reduces duplicate loads for the same key in local cache | Does not automatically coordinate a Redis cluster |
| Spring `sync=true` (when provider supports) | Requests synchronized load callback | Not a distributed lock by default |
| Redis lease + owner token | Coordinates a single loader for a shared key | Needs timeout, safe unlock, version fencing |
| SWR | Serves permitted stale data during refresh | Unsuitable for permissions/balances needing instant accuracy |
| TTL jitter | Spreads expiration across many keys | Does not handle a single hot key after eviction |
| Preload/prewarm hot keys | Reduces cold misses on predicted keys | Costs memory/source load; may go stale before traffic |
| Global bulkhead/load rate limit | Protects DB when many distinct keys miss | Some requests must wait or be rejected |

### 16.2. Warm-up Can Also Cause Its Own Stampede

Suppose a deployment starts 20 JVMs, each preloading the same 500 keys while L2 Redis has just lost data:

~~~text
20 instances * 500 keys = 10,000 potential loads
~~~

Not every load necessarily hits the DB due to coalescing and cache fills, but it is a **real risk**. You need coordination, preloading L2 first, QPS/concurrency limits, batching, jitter, and traffic ramping. A good warm-up reduces cold misses **without causing cold-start overload**.

## 17. Operating During Source or Cache Failures

| Incident | What Can Happen | Required Behavior |
| --- | --- | --- |
| Source timeout on reload | Requests wait long or fail | Deadline, bounded retries, never cache errors as not-found |
| Source timeout on refresh | Old value stays in cache | Serve stale only within stale/hard-cutoff policy; record metric |
| Redis outage | L1 misses may flood straight to DB | Bulkhead/circuit breaker and business-appropriate fallback |
| Early Caffeine eviction | Hot keys vanish before TTL | Coordinate loads, monitor memory/admission/evictions |
| Preload job fails halfway | Partial key set remains cold | Report per-key/batch results; readiness is not just "job finished" |
| Overlapping preload jobs | Multiple batches load the same keys | Job lease/idempotency, coalescing, and capacity limits |
| Old loader arrives late | Can regress `sourceVersion` | Conditional put/generation |
| Delayed invalidation | Stale entry still hits | TTL safety net, event lag metric, strong consistency path |
| Replica lag | Reload/refresh returns pre-commit value | MinVersion, primary/verified replica, never publish stale |
| Warm-up deadline missed | Instance may still be cold | Ramp slowly or keep off sensitive traffic routes |

**Never respond to refresh failures with an unbounded retry loop.** A retry storm can prolong an outage and prevent the source from recovering. For expensive sources, consider circuit breakers, exponential backoff with jitter, concurrency caps, and DLQ/reconciliation jobs for background tasks.

## 18. Choosing a Strategy by Data Type and SLA

| Data Group | Suitable Loading Approach | Refresh / TTL | Fallback When Missing |
| --- | --- | --- | --- |
| Low-churn public metadata | Cache-aside; preload hot keys before peak | Access-triggered refresh, short SWR if permitted | Single-flight reload |
| Top course lists | Versioned batch preload/refresh | Group generation, hard cutoff | Serve stale within approved budget |
| Multi-filter paginated queries | Load on demand; preload top queries only | Short TTL or dependency-based invalidation | Do not try to preload every variant |
| Per-user personal data | Load on demand, full-scope key | Permission-aware TTL and invalidation | Never bulk warm-up sensitive data |
| Access permissions / account lock | Authoritative source for decisions | Never serve stale if immediate effect required | Fail closed / consistent verification path per policy |
| Inventory at checkout | Read/check inside source transaction | Cache only for approximate display if allowed | Never finalize sales using stale cache |
| Content-hashed immutable assets | Preload CDN/edge when useful | Long TTL with versioned URL | Reload asset on cache miss |

Choices depend on product requirements and failure models. "Warm-up for speed" is unjustified if it populates the cache with wrong-tenant data or reads from an unverified source.

## 19. Metrics That Distinguish Each Goal

If you only track hit ratio, you cannot tell whether preload was useful, whether refresh is failing, or whether warm-up caused a source load spike.

| Logical Metric | Purpose | How to Read It |
| --- | --- | --- |
| `cache_lookup_total`: `fresh_hit`, `stale_hit`, `miss`, `error` | Distinguish served data types | High hits with high stale may fail SLOs |
| `reload_total`: `started`/`success`/`failure` | Source loads on miss/force reload | Spikes on TTL expiry or eviction |
| `refresh_total`: `started`/`success`/`failure`/`skipped` | Background refresh effectiveness | Refresh errors must never be hidden |
| `refresh_duration_seconds` p95/p99 | Time to refresh a value | Slow loaders widen the stale window |
| `preload_attempt_total` / `preload_success_total` | How many keys the job attempted and succeeded to load | Technical success does not mean useful keys |
| `preload_useful_hit_ratio` | Fraction of preloaded keys actually accessed in target window | Low ratio means wasteful preload |
| `warmup_ready_ratio` | Share of hot keys sufficiently ready | Did we meet threshold before rollout? |
| `warmup_duration_seconds` | Time to reach readiness | Easy to compare across deployments |
| `source_load_inflight` / `coalesced_total` | Active loaders and waiters merged per key | Stampede control |
| `stale_fill_rejected_total` | Loaders blocked due to old version/generation | Are races occurring? |
| `stale_age_seconds` and `source_version_lag` | Freshness of served data | Is freshness budget exceeded? |
| Redis/Caffeine memory, evictions, entries | Storage cost | Is preload evicting hot keys? |
| DB QPS, CPU, pool wait | Is source actually protected? | Warm-up must not push source into overload |
| API latency p50/p95/p99, errors | User experience | Fast but wrong data fails |

Metric names are illustrative. Do not put event IDs, user IDs, full cache keys, or tokens into metric labels due to high cardinality and data exposure risks. To inspect a specific hot key, use access-controlled sampled tracing/logs.

### 19.1. Example Readiness Criteria

A team might set **illustrative** thresholds before ramping traffic:

~~~text
Hot key coverage:  95% of critical keys have sufficiently fresh values
Preload source QPS: at most 200/s
Cache memory:     at most 75% of budget during warm-up
API p95:          <= 180 ms on representative canary traffic
Freshness:        accept no entry below required minVersion
~~~

Numbers should come from benchmarks and business SLOs, not defaults. If 95% of keys are preloaded but the remaining 5% account for 80% of traffic, the system is still not ready. Measure **access-frequency/importance-weighted coverage**, not just key count.

### 19.2. Comparing Effectiveness Across the Four Areas

- **Reload:** measure per-load latency, duplicate load count, error rate.
- **Refresh:** measure age before/after, success rate, stale serves, DB QPS impact.
- **Preload:** measure loaded key count, usage ratio, memory cost, and pre-traffic source load.
- **Warm-up:** measure readiness, p95/p99 during traffic ramp, hit-ratio convergence speed, completion time, and correctness.

## 20. Mandatory Test Matrix

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Reload on miss | Cache absent, source succeeds | One valid value published; request receives right data |
| Concurrent miss on hot key | 100 GETs for same key | Source loads coalesced per design scope |
| Refresh eligible | Entry > 60s old, not yet expired | Refresh starts per mechanism without violating hard TTL |
| Refresh failure | Source timeout within valid stale window | `loadedAt` not reset, error metric recorded, proper fallback |
| Refresh past hard cutoff | Source keeps failing when entry exceeds max age | Never serve stale indefinitely |
| Force reload | Cache hits v41, source has v42 | Verified source read; v41 not used for strict freshness request |
| Old refresh finishes late | Loader A v41, writer commits v42, loader B publishes v42 | A does not overwrite v42 |
| Preload before traffic | 100 hot keys, 80 loaded | Readiness reports 80/100, does not falsely report complete |
| Unused preload | Low-access key set, constrained RAM | Track usefulness and eviction; adjust key selection |
| 8-instance warm-up | All JVMs cold, shared Redis warm | Do not confuse L2 readiness with L1 readiness |
| Simultaneous warm-up | 20 instances preload 500 keys each | Source stays within limit and avoids miss storm |
| Redis outage | L1 miss and Redis unavailable | Backpressure/deadline applied; no unbounded DB bypass |
| Negative hot key | Missing ID, concurrent requests | Coalesced load; cache not-found only when source confirms |
| Create after negative cache | ID newly created after sentinel | Invalidation and read-your-writes per contract |
| Replica lag | Primary v42, replica v41 during reload | Do not publish v41 for requests requiring v42 |
| Post-commit invalidation | Writer updates object and dependent pages | Related caches refreshed/evicted per SLO |
| Multi-tenant cache | Two tenants with same ID | Never coalesce loaders or serve values cross-scope |
| Spring self-invocation | Job calls internal cache method in same bean | Test detects interceptor bypassed under proxy config |
| New DTO deployment | Cache holds old schema bytes | Reader does not deserialize against wrong contract |
| Memory pressure | Too many keys preloaded | Evictions measured; hot keys not pushed out |

### 20.1. Barrier Race Test

~~~text
T0: DB primary = course v41; Redis MISS.
T1: Refresh loader A reads v41; pause right before cache SET.
T2: Writer commits course v42; invalidates and bumps generation.
T3: Loader B reads sufficiently fresh source, publishes v42.
T4: Release loader A to attempt publishing v41.
T5: GET requiring minVersion=42 from another instance.

ASSERT:
  - Returns v42 or appropriate error; never returns v41.
  - A cannot overwrite newer entry/current generation.
  - No futures/locks leak forever.
  - Source loads, p99, and error rate remain within targets.
~~~

Test against real DB/Redis/Caffeine in integration environments when verifying atomic compare-and-set, Spring proxies, and propagation. Simple mocks cannot fully capture network, source, and cache provider races.

## 21. Case Study

An online learning platform has:

- 8 Spring Boot instances, each with Caffeine L1.
- Shared Redis L2, PostgreSQL primary + one read replica.
- 20,000 courses, with 300 courses generating 80% of traffic.
- L1 TTL = 30 seconds, L2 TTL = 180 seconds.
- Normal source read latency = 120 ms.
- At 08:59, preparing for 6,000 users entering class at 09:00.

The team plans to deploy:

1. A cron job loading **all 20,000 keys** at 08:59.
2. Spring `@Cacheable(sync=true)` for `GET /courses/{id}`.
3. Caffeine `refreshAfterWrite(60s)` combined with `expireAfterWrite(180s)`.
4. When an admin edits a course, Redis `DEL`s the key and all GET misses read the read replica; the replica sometimes lags by 2 seconds.
5. The service reports "warm-up completed" as soon as the cron job ends, without checking cache hits or memory.

**Questions:**

1. Which steps are preload, refresh, reload, and warm-up? Is "cron finished" equivalent to "warm-up achieved"?
2. Why might preloading all 20,000 keys perform worse than preloading the 300 hot keys?
3. Does `@Cacheable(sync=true)` guarantee a single source load across all 8 JVMs?
4. When L1 is cold but Redis L2 is already warm, must every instance preload directly from the DB?
5. If a Caffeine entry is eligible for refresh but receives no requests, is refresh guaranteed to run immediately?
6. Why can a reload after Redis `DEL` write back an old version?
7. Design a warm-up plan with rate limits, readiness criteria, and rollback/traffic-ramping principles.
8. Choose at least six metrics and five test cases to verify latency, DB load, freshness, and memory.

### 21.1. Suggested Solutions

**1.** The cron proactively loading ahead of time is preload; Caffeine renewing existing entries on threshold is refresh; cache miss/force source read is reload; warm-up is **the overall process** of preparing the key set and verifying readiness. Cron completion does not prove the system is ready.

**2.** 300 keys generate 80% of traffic; loading 20,000 keys wastes source capacity, consumes memory, and risks evicting hot keys. Select top hot keys and measure access ratio and QPS.

**3.** Not by default. `sync=true` depends on the provider; Caffeine L1 coalesces only within a single instance, and Redis L2 is not automatically protected by a cluster-wide distributed lock.

**4.** Not necessarily. L1 can be populated via shared Redis hits without having 8 JVMs simultaneously query the DB. Only prewarm locally the keys truly needed and bound total load.

**5.** No. `refreshAfterWrite` typically makes an entry eligible for refresh upon access/provider refresh handling; it does not schedule exact-time background refreshes by default.

**6.** The read replica has not yet replayed the mutation; a cache miss can load an old snapshot with a fresh TTL. Use primary/verified replica, `minVersion`/commit watermark, and conditional put/generation per consistency SLO.

**7.** Preload hot keys ahead of traffic from a sufficiently fresh source using rate limits/batching, verify weighted hit coverage and memory, run canary traffic then ramp gradually. If readiness is not met, hold traffic at a safe level instead of opening the floodgates.

**8.** Measure preload useful-hit ratio, warm-up readiness/duration, refresh success/failure, source load concurrency, Redis/Caffeine hit/miss, DB QPS, p95/p99, cache memory/eviction, stale age/`sourceVersion`, and stale fill rejected. Test multi-instance cold start, refresh error/hard cutoff, replica lag, stale fill, negative keys, and memory pressure.

## 22. Cache Refresh Design Checklist

~~~text
Is the term used refresh, reload, preload, or warm-up?
Is the action a load callback or a request-serving policy?
Does the cache key include tenant, locale, permissions, filters, and schema version?
Which source supplies the value: primary, replica, index, or projection?
Does the source satisfy the request's minVersion/commit progress?
Is refresh triggered by access, timer, event, or manual action?
During refresh, may the old entry be served, and until when?
Are hard cutoff, SIE, and SWR defined against actual loadedAt?
Can failed refreshes reset value age indefinitely?
Does reload on cache miss have single-flight/bulkhead/deadline?
Which key set is preloaded, from which stats, and how far ahead of traffic?
Does preload prioritize hot keys and limit batch/source QPS?
Is warm-up readiness based on key count or weighted hit/latency?
Can multi-JVM warm-up stampede Redis or the DB?
Do Redis L2 and Caffeine L1 share consistent source/freshness bounds?
Do Spring @Cacheable/@CachePut/@CacheEvict execute through proxies properly?
Does the cache provider support sync=true/refresh, and with what limits?
Can after-commit invalidation be lost if the process crashes?
Can an old loader SET a pre-mutation value after a writer evicts?
Do sourceVersion/generation/conditional put protect against regression and empty keys?
Does negative caching distinguish confirmed not-found from source errors?
Do TTL, eviction, and memory pressure continually drop hot keys?
Do metrics distinguish preload success from preload usefulness?
Have refresh timeout, Redis outage, concurrency, replica lag, and rollout been tested?
Were p95/p99, DB QPS, freshness SLO, and capacity measured before and after?
~~~

**Remember:** **Reload** is the work of fetching a value from the source; **refresh** is the strategy for renewing an existing entry while optionally serving the old copy within bounds; **preload** is proactively loading keys ahead of demand; **warm-up** is the process of preparing the cache to serve reliably, potentially using all three operations above. Good design does not just pick terminology—it specifies triggers, publish points, TTL/hard cutoffs, authorization, concurrency, read sources, consistency, and load budgets. Only by measuring **freshness, latency, source reads, and memory** together does cache refresh truly fulfill the goals of DATA_CACHING.
