# Coalescing In-Flight Loads with Single-Flight

> **Module:** DATA_CACHING · **Chapter:** Concurrency
>
> Caching reduces latency and source load, yet when a key just expired on TTL, was evicted, or has never been loaded, many requests can **simultaneously observe a miss** and query the upstream database/API together. **Single-flight** (also called *request coalescing* or *in-flight deduplication*) merges concurrent loads for **the same key** into one task: one request becomes the *leader*, and the remaining requests wait for the leader's result instead of hitting the source themselves. This lesson explains how to apply this mechanism in Caffeine, Spring Cache, and Redis while protecting correctness, freshness, capacity, and fault tolerance.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe why concurrent cache misses produce a **cache stampede** or *thundering herd*.
2. Explain the states **leader**, **follower**, **in-flight task**, coalescing key, and the lifecycle of a single-flight.
3. Implement per-key single-flight within a single JVM using Caffeine or `ConcurrentHashMap` combined with `CompletableFuture`.
4. Distinguish local single-flight from **multi-instance** coordination using Redis leases/locks and their limitations.
5. Design timeouts, wait cancellation, loader errors, negative caching, invalidation, and load control so single-flight does not become a bottleneck or a source of stale data.
6. Measure coalesced loads, actual loaders, follower wait times, p95/p99, source QPS, and test races.

## 2. The problem: one missing key, hundreds of source queries

Suppose an API reads a tenant's public configuration with cache key `cfg:tenant:42:rev:7`. Normally every request hits Redis or Caffeine. Right as the key expires, 100 requests arrive within 20 ms:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant K as Cache
    participant D as Database
    par Look up key concurrently
        A->>K: GET K
        K-->>A: miss
    and
        B->>K: GET K
        K-->>B: miss
    and
        C->>K: GET K
        K-->>C: miss
    end
    A->>D: load(K)
    B->>D: load(K)
    C->>D: load(K)
    Note over D: Multiple loaders for the same data
~~~

If each miss runs a SQL query taking 100 ms, 100 concurrent requests can trigger nearly 100 duplicate queries even though they need the same result. This increases CPU, connections, source locks/contention, and tail latency. A slow source episode extends the window during which requests miss together, creating an amplification loop.

**Single-flight changes the number of loads, not the nature of the data**:

~~~mermaid
sequenceDiagram
    participant A as Request A - leader
    participant B as Request B - follower
    participant C as Request C - follower
    participant F as Per-key SingleFlight
    participant D as Database
    A->>F: load(K)
    F-->>A: You are leader
    B->>F: load(K)
    F-->>B: Wait on task K
    C->>F: load(K)
    F-->>C: Wait on task K
    A->>D: SELECT K
    D-->>A: Result v7
    A->>F: Complete(K, Result v7)
    F-->>B: Result v7
    F-->>C: Result v7
    Note over A,C: Only one source load within the same flight
~~~

Within **an active flight**, followers receive the same result or error state produced by the leader. Once the flight completes and is removed from the in-flight table, a **later** miss can start a new flight. This is not long-term result caching; single-flight is **coordination of in-progress work**.

### Estimating the benefit

If 100 requests for the same key miss together and loading from the source takes 80 ms:

| Approach | Source calls likely in the burst | What to keep in mind |
| --- | --- | --- |
| No coalescing | Close to 100 | Can overload source, increase latency |
| Single-flight **within one JVM** | Close to 1 in that JVM | If 10 JVMs miss together, roughly 10 loaders can still run |
| Effective cluster-wide coordination | Can drop near 1 per burst | Depends on lease, network, retries, expiry, and fallbacks; never promise exactly one |

Numbers are an illustrative model for the same key and overlapping flight window. Followers still have to **wait** for the load result; a cache miss does not become as fast as a cache hit just because of single-flight. The main benefit is reducing source load and preventing prolonged congestion waves.

## 3. State model and invariants to preserve

A simple single-flight registry looks like:

~~~text
inFlight: Map<CacheKey, Future<Result>>

lookup(K):
  if K already has a Future -> follower waits on same Future
  if K has no Future -> create Future, become leader
  leader loads data, completes Future
  remove mapping K after completion (success or failure)
~~~

**Key invariants**:

1. **Coalesce only semantically identical keys.** The key must include tenant, query type, locale, filters, data version, and permission context whenever they affect the result.
2. **One leader per key within the coordination scope and corresponding flight window.** This does not mean one leader for all time or strictly once-ever execution.
3. **Flights always complete or fail and get cleaned up.** Never leave a Future hanging forever when a loader throws or times out.
4. **Never hold a global lock while executing I/O.** Two independent keys must be able to load concurrently within the source budget.
5. **Bounded waiting.** Followers need deadlines and policies for slow leaders; do not hold unbounded threads, memory, or request connections.
6. **Shared results must be safe.** Do not return the same mutable entity so one follower mutates another's state; do not coalesce results across scopes.

### Single-flight key vs. cache key

On most cache-aside paths, both use the **same logical identity** so requests reading the exact same data item are coalesced. For example:

~~~text
Cache key:  product:tenant:42:id:982:locale:vi:projection:card:v2
Flight key: product:tenant:42:id:982:locale:vi:projection:card:v2
~~~

If you coalesce only on `productId=982` while omitting tenant, locale, or projection, a leader for tenant A could supply the wrong result to tenant B. That is a **security/correctness bug**, not just a hit-rate bug. Authentication and authorization checks must never be skipped because a follower is waiting on an existing Future.

Keys should not include a random request ID or current timestamp if those do not affect the result, because then every request gets a distinct key and never coalesces. For user-dependent data, either include the exact scope in the key with authorization enforced at the boundary, or do not use shared single-flight for that result.

## 4. Cache-aside flow with single-flight

Recommended sequence for a normal read request:

1. Authenticate, authorize, normalize parameters, and build a stable key.
2. **Check the cache first.** On a valid hit, return immediately; no need to join a flight.
3. On a miss, enter the per-key single-flight registry.
4. If follower, wait on the flight's result with a deadline.
5. If leader, **check the cache again** (*double-check*) before loading from the source, because another request may have finished and populated the cache between steps 2 and 3.
6. If still a miss, read the source with a timeout, verify scope/revision, decide cacheability, and write the cache per TTL and invalidation policies.
7. Complete the flight with the result or error and clean up the per-key entry; followers are released.

~~~mermaid
flowchart TD
    A["Auth + normalize + key"] --> B["GET cache"]
    B --> C{"Valid hit?"}
    C -->|Yes| D["Return cached DTO"]
    C -->|No| E["Join single-flight K"]
    E --> F{"Leader or follower?"}
    F -->|Follower| G["Wait on Future with timeout"]
    G --> H["Receive result/error from flight"]
    F -->|Leader| I["Second cache GET"]
    I --> J{"Already populated?"}
    J -->|Yes| K["Complete Future with cached value"]
    J -->|No| L["Read source with timeout"]
    L --> M["Verify result, scope, revision"]
    M --> N["Write cache if TTL/policy allows"]
    N --> K
    K --> O["Safely remove inFlight[K]"]
    O --> H
~~~

**Why check the cache a second time?** Two requests can miss at the start, yet an earlier flight completes before the second request wins the leader role of a *new* flight. The second check can avoid an unnecessary source query. With distributed Redis, rechecking after acquiring a lease is even more important.

**Never coalesce errors permanently.** When the source times out or returns 500, the flight must fail; later requests can retry per policy, but need backoff/circuit breakers to avoid launching back-to-back flights hammering the source.

## 5. Caffeine: coalescing same-key loads in one instance

Caffeine provides per-key atomic loading APIs such as `Cache.get(key, mappingFunction)`. Within a single cache instance, it helps coordinate same-key requests so they do not concurrently run the mapping function for the same in-progress load.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

// ProductCard is an immutable DTO; ProductRepository is the authoritative source.
public final class CatalogCardReader {
    private final ProductRepository repository;
    private final Cache<String, ProductCard> cards =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(Duration.ofSeconds(90))
                    .recordStats()
                    .build();

    public CatalogCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductCard get(String tenantId, long productId) {
        // tenantId must be authenticated/authorized before calling.
        String key = tenantId + ":" + productId;

        return cards.get(key,
                ignored -> repository.loadCard(tenantId, productId));
    }

    public void invalidate(String tenantId, long productId) {
        cards.invalidate(tenantId + ":" + productId);
    }
}
~~~

This is illustrative code requiring the Caffeine dependency and real business types. `tenantId` in the example must have a controlled format; if keys contain arbitrary strings, use an unambiguous encoder. Permission scopes must be enforced **before** using the cache and on every request, including followers.

Technical notes:

- `cards.get(key, loader)` lets threads requesting **the same key** wait on the same load result within the instance. When the loader returns `null`, it does not store a null entry; use typed negative caching to prevent repeated misses for non-existent items.
- If the loader errors, no successful entry is created; do not assume a failure is cached as a success. Handle repository exceptions per the application contract.
- `maximumSize` and `expireAfterWrite` remain active: entries can still be evicted or expire after loading. Caffeine does not make keys permanent.
- This coordination **applies only to the same cache object within one JVM**. Each application replica still has its own cache and leader.
- Synchronous loading can occupy threads waiting on I/O, so DB timeouts, connection pools, and concurrent load caps must still be configured.

### When is Caffeine alone enough?

If the application runs as a single instance, or each instance's source can tolerate up to one concurrent loader per instance, `Cache.get` is usually the simplest way to curb local stampedes. If a cluster has 100 pods and the same hot key expires on all pods together, loaders can still approach 100, so measure impact before deciding whether distributed coordination is needed.

## 6. Implementing per-key single-flight manually with CompletableFuture

When a cache client lacks a built-in coalescing loader API, a `ConcurrentHashMap<Key, CompletableFuture<Value>>` registry lets same-key requests share a load result. You must arbitrate the leader atomically, propagate errors to followers, and clean up the flight after **every** outcome.

~~~java
// LocalSingleFlight.java - Java 17
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

public final class LocalSingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    public V run(K key, Callable<V> loader, Duration followerTimeout)
            throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing = inFlight.putIfAbsent(key, mine);

        if (existing != null) {
            // Follower: wait for the same result, do not load from source.
            try {
                return existing.get(
                        followerTimeout.toMillis(), TimeUnit.MILLISECONDS);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (ExecutionException failed) {
                Throwable cause = failed.getCause();
                if (cause instanceof Error error) throw error;
                if (cause instanceof Exception exception) throw exception;
                throw new IllegalStateException(cause);
            }
        }

        // Leader: execute loader on calling thread.
        try {
            V value = loader.call();
            mine.complete(value);
            return value;
        } catch (Throwable failed) {
            mine.completeExceptionally(failed);
            if (failed instanceof Error error) throw error;
            if (failed instanceof Exception exception) throw exception;
            throw new IllegalStateException(failed);
        } finally {
            inFlight.remove(key, mine); // Remove only if it is still this Future.
        }
    }
}
~~~

`putIfAbsent` elects one leader within the map's scope; `existing.get` shares the result or error; `remove(key, mine)` avoids accidentally removing a newer flight. Loader errors do not stay in the map: once the flight ends, subsequent requests can retry per policy.

**Implementation warnings:**

- `followerTimeout` must be positive and not exceed the request deadline. Followers waiting too long receive `TimeoutException`; this **does not cancel the leader's loader**.
- The leader runs synchronously on the caller's thread and **has no automatic deadline** from `CompletableFuture`. Configure real timeouts on SQL/HTTP loaders and cap concurrent loaders across distinct keys.
- When a follower is cancelled or times out, do not arbitrarily call `cancel` on the shared Future because other followers still need the result.
- The loader may return null; do not conflate "not found" with timeouts or 500s. If needed, return a typed `Found/NotFound` and apply a separate negative TTL.
- If thousands of distinct keys miss concurrently, the map creates many Futures; single-flight is not a rate limiter or bulkhead. Limit concurrency and monitor active flight counts.
- If a source load hangs indefinitely, the leader and registry entry can also get stuck. Execution-layer timeouts and stuck-flight monitoring are mandatory.

### Combining with cache-aside and double-check

~~~java
// Method in a service with initialized cache, flights, and repository.
public ProductCard read(String tenantId, long productId) throws Exception {
    String key = tenantId + ":" + productId;
    ProductCard hit = cache.getIfPresent(key);
    if (hit != null) return hit;

    return flights.run(key, () -> {
        // An earlier flight may have just written the cache: recheck.
        ProductCard already = cache.getIfPresent(key);
        if (already != null) return already;

        ProductCard fresh = repository.loadCard(tenantId, productId);
        cache.put(key, fresh);
        return fresh;
    }, Duration.ofSeconds(2));
}
~~~

This snippet assumes `cache` is a Caffeine `Cache<String, ProductCard>`, `flights` is `LocalSingleFlight<String, ProductCard>`, DTO/repository exist, and tenant access was already checked. If you only need direct cache loading, Caffeine's `Cache.get(key, loader)` is usually simpler than adding a custom registry. This custom code **does not yet prevent stale-write races** between reader and writer: if a leader reads an old version and a writer then commits/invalidates, the leader can still SET the old version back.

### Why not use global `synchronized`?

~~~java
// Wrong direction: every key waits on a single lock when querying the DB.
public synchronized ProductCard loadAnyKey(String key) {
    return repository.loadByKey(key);
}
~~~

Key A stalled by a slow source will block independent key B. Single-flight must synchronize **per key**; cap total source load with a separate semaphore/bulkhead instead of serializing all keys under one global lock.

## 7. Spring Cache: how far does `sync=true` go?

Spring Cache provides `@Cacheable(sync = true)` to **ask the cache provider to coordinate same-key loads** when supported:

~~~java
// ProductQueryService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard get(String tenantId, long productId) {
        // Tenant/permissions must be checked before returning from cache.
        return repository.loadCard(tenantId, productId);
    }
}
~~~

When the provider is **Caffeine**, per-key atomic loading can reduce duplication within one JVM. You must enable `@EnableCaching` and configure `CacheManager`, TTL, and maximum size/weight. With Redis, **`sync=true` does not automatically create a distributed lock across all instances**. Verify actual behavior for your Spring version, cache adapter, and provider.

Things to keep in mind:

- `sync = true` is a load-synchronization directive to the provider; it does not create a DB transaction or guarantee fresh data.
- Spring restricts combining `sync` with attributes like `unless` or multiple cache names; verify your deployed version's contract.
- With proxy-based caching, self-invocation within the same bean bypasses the proxy so the annotation may have no effect.
- Loader errors, `null`, and not-found must be handled per policy; do not assume 500 or 404 errors are negative-cached automatically.
- If one pod holds Caffeine L1 and another holds its own cache, both can still query the DB when a key expires on both.

### Sharing values in Redis is not the same as sharing a flight

`RedisCacheManager` enables all instances to share **cached values** once an instance SETs successfully. Before the value exists, however, pod A and pod B can both GET a miss and call the source together. A `CompletableFuture` in JVM A does not carry over to JVM B. Distinguish **sharing loaded results** from **sharing in-progress load work**.

## 8. Multiple instances: Redis lease when cluster-wide load reduction is needed

If 40 pods miss a hot key together, local single-flight can still yield nearly 40 loaders. A common pattern uses Redis to coordinate a **per-key lease/lock**:

1. GET the data key; on a valid hit, return immediately.
2. On a miss, try acquiring the lease atomically with `SET lockKey randomToken NX PX leaseMillis`.
3. The pod acquiring the lease is the leader; **GET the data key again** because another pod may have just finished loading.
4. If still a miss, read the source with a timeout, verify scope/revision, and publish the value with a TTL.
5. Release the lease **only if still the owner**, using an atomic token-check and delete operation.
6. Pods that do not acquire the lease wait briefly with jitter and retry GET on the data key up to a bound; past the deadline, apply the defined error/fallback policy.

~~~text
read(K):
    data = redis.GET(dataKey(K))
    if valid(data): return data

    token = randomUniqueToken()
    acquired = redis.SET(lockKey(K), token, NX, PX, leaseMs)
    if acquired:
        try:
            data = redis.GET(dataKey(K))   # double-check
            if valid(data): return data

            fresh = source.loadWithTimeout()
            verifyScopeAndRevision(fresh)
            publishSafely(dataKey(K), fresh, ttl)
            return fresh
        finally:
            unlockOnlyIfOwner(lockKey(K), token)

    while beforeFollowerDeadline():
        waitWithJitterAndBackoff()
        data = redis.GET(dataKey(K))
        if valid(data): return data
    return explicitTimeoutOrSafeFallback()
~~~

This is **pseudocode** and omits full Redis, replica, TTL, serialization, and lifecycle error handling. It is not a production-ready distributed lock implementation.

### 8.1. Only the owner may unlock

Never run an unconditional `DEL lockKey` in `finally`, because the old leader's lease may have expired and been claimed by a new leader. An unlock that verifies the token **in one atomic operation** on Redis:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

The token must be random enough to resist collisions; the lease key name must be separate from the cache value key with an explicit namespace/scope. Check-and-delete keeps an old leader from deleting a new leader's lease, but **does not stop the old leader from writing stale data** after its lease expires.

### 8.2. Lease expiring while the loader is still running

~~~mermaid
sequenceDiagram
    participant A as Leader A
    participant R as Redis
    participant B as Leader B
    participant D as Source
    A->>R: SET lock NX PX 2000 - OK
    A->>D: Load, running slow
    Note over R: Lease A expires
    B->>R: SET lock NX PX 2000 - OK
    B->>D: Load newer revision
    D-->>B: Revision 8
    B->>R: SET cache = revision 8
    D-->>A: Revision 7 read earlier
    A->>R: SET cache = revision 7
    Note over R: Stale overwrite without fence
~~~

An overly short lease, JVM pause, network partition, or slow source can create **two overlapping leaders**. Therefore, never promise "strictly one loader across the whole cluster under all circumstances." Token-safe unlocking **does not stop** leader A from SETting an old revision after its permission expires.

If the goal is only to reduce QPS and bounded staleness is acceptable, TTL and error monitoring may suffice. If the requirement is **never overwriting a newer version**, you need a **revision/fencing token, current-version guard, or atomic conditional write** tied to the authoritative source.

### 8.3. When should you not add a distributed lock?

- Misses are rare or source reads are cheap; round trips and lease management cost more than the benefit.
- Key cardinality is so high that most keys are loaded once, leaving no duplicates to coalesce.
- There are no timeouts/fallbacks or Redis-outage handling; a lock introduces a new dependency.
- Data requires strong transactional consistency: a cache-load lease does not replace source-side transactions/CAS.

You can start with **local single-flight + TTL jitter + source concurrency limits**, and only later test distributed coordination for hot keys genuinely causing load spikes.

## 9. Do not let single-flight turn one error into a cascading failure

When 100 followers wait on one leader, a loader failure affects the entire group. That is not a flaw in coalescing, but it changes the **failure shape**: one source timeout can produce 100 nearly simultaneous error responses.

| Incident | Desired behavior | What to avoid |
| --- | --- | --- |
| Leader loads source successfully | Complete Future/flight, deliver valid result to followers | Leaving followers waiting when result is already ready |
| Leader throws exception | Complete flight in error state, clean up in-flight entry; followers receive error per contract | Keeping a failed Future indefinitely as a cached success |
| Follower exceeds deadline | Return controlled timeout/fallback; record metric | Unbounded independent source retries turning 1 leader into 100 loaders |
| Client cancels follower request | End that follower's wait, keep shared work if other callers need it | Cancelling the shared Future for everyone because of one follower |
| Loader hangs / DB disconnects | Source timeout, release resources, limit load | Using a Future that never completes, holding waiters forever |
| Redis lease expires | Accept possibility of a second leader and use fencing if freshness requires it | Assuming a lease provides exactly-once execution |
| Redis loses connectivity | Fall back within source load budget or fail explicitly | Letting all followers immediately fire unbounded DB queries |
| Genuine not-found result | Distinguish 404 from source error; optionally negative-cache sentinel with short TTL | Caching 500 or 403 errors as "does not exist" |
| Loader returns stale snapshot | Check revision/staleness contract before caching and returning | Thinking many followers agreeing on one value means it is fresh |

### Deadlines between leader and follower

Suppose the API has a 250 ms deadline, while the SQL loader has a 2-second timeout. If every request waits for the leader past 250 ms, the API misses its SLA. The source load path should have a deadline/budget compatible with requests or an explicit background-refresh design.

For synchronous requests, you might set:

~~~text
request budget       = 250 ms
cache GET + auth     =  15 ms
follower wait budget = 180 ms (min with remaining time)
source timeout       = per request/source, never unbounded
fallback + response  = remaining budget
~~~

These numbers are illustrative; real deadlines must account for network queues, DB pool wait, encoding, GC, and cache failover risks. If a leader performs work that remains valuable after a caller leaves, clearly define who owns that task's lifecycle and its time/resource bounds.

### Do not have every follower retry on its own

An anti-pattern:

~~~text
100 followers wait on one leader
leader hits DB timeout
100 followers immediately retry DB directly
=> 100 duplicate loads, source stays overloaded
~~~

Use **budgeted retries** at one chosen layer, exponential backoff with jitter, bounded concurrent loads, and circuit breakers/bulkheads where appropriate. If a retry is needed, start a new flight after a controlled wait; prevent retries from becoming a thundering herd.

### Should you serve stale data while the leader is loading?

Only when the business contract allows **stale-while-revalidate**. For instance, a public avatar might use an older copy for a few seconds while one leader refreshes. By contrast, checkout prices, immediately revocable permissions, and transaction states must never fall back to stale data automatically just to avoid waiting.

A design can pair a **soft TTL** to trigger refresh with a **hard TTL** putting an absolute cap on snapshot lifetime. If the read source is a lagging replica or observation timestamps are extended improperly, a load-time hard TTL **does not automatically guarantee** post-commit freshness.

## 10. Do not confuse single-flight with other tools

| Technique | Main problem solved | Does not replace |
| --- | --- | --- |
| **Per-key single-flight** | Multiple concurrent requests loading **one result** | Long-lived result caching, freshness, load limits across distinct keys |
| **Cache-aside** | Reusing values across requests separated in time | Coalescing concurrent misses if provider lacks support |
| **Semaphore / bulkhead** | Bounding concurrent work hitting the source | Deduplicating identical keys; 10 identical keys can still load redundantly |
| **Rate limiter** | Bounding request/operation start rate | Guaranteeing one loader per key |
| **Distributed lease** | Coordinating execution permission across instances | Exactly-once, transactional consistency, automatic fencing |
| **TTL jitter** | Spreading key expirations apart | Stampede protection when heavy traffic hits **one** key |
| **Refresh ahead** | Reloading before cache expires | Preventing all duplicate loads, especially if multiple nodes refresh together |
| **Stale-while-revalidate** | Reducing wait using stale copy within allowed window | Guaranteeing latest data, authorization checks at decision time |
| **Negative caching** | Reducing repeated loads for confirmed non-existence | Automatic coalescing of 500/timeouts or 403s |

Techniques can be combined, provided order and budgets are defined. For example: local Caffeine `get` coalesces 100 same-key requests in a JVM; a semaphore caps total concurrent loaders across **distinct keys** at 30; a Redis lease applies only to hot keys causing cluster-wide duplicate loads; TTL jitter prevents synchronized expiration. This is usually easier to operate than placing a distributed lock on every request without evidence of need.

## 11. Single-flight does not guarantee correct data when writers run concurrently

Suppose the leader just read revision 7, then a writer commits revision 8 and deletes the cache key. If the leader `SET`s revision 7 back, **both the cache and waiting followers can receive stale data**.

~~~mermaid
sequenceDiagram
    participant R as Reader leader
    participant D as DB Primary
    participant W as Writer
    participant C as Cache
    participant F as Followers
    R->>C: GET key - miss
    R->>D: SELECT
    D-->>R: Revision 7
    W->>D: UPDATE; COMMIT revision 8
    W->>C: DEL key
    C-->>W: OK
    R->>C: SET key = revision 7
    R-->>F: Complete flight with revision 7
    Note over R,F: Single-flight shares a stale result
~~~

Single-flight addresses **duplicate load**, not **freshness** by itself. You can reduce errors via:

- Reading from an authoritative source, checking revision and replica lag.
- Invalidating after commit; using events/outbox if intent must survive process crashes.
- Revision- or epoch-scoped keys, with the current revision obtained reliably.
- Conditional cache writes by revision/fencing in an atomic operation, using a fence marker that survives data-key deletion.
- Reading/writing at the source on transactional decision steps rather than relying on cached snapshots for fund transfers, final inventory reservation, or immediate permission revocation.

**CAS trap:** comparing revision only against the value currently at the cache key is insufficient if the writer just `DEL`eted the key. At that moment there is no newer revision in the cache to block an old leader from repopulating an earlier revision. Tight stale bounds require an appropriate protocol/version fence.

### Invalidation while a flight is still running

| Policy | Effect | Costs and limits |
| --- | --- | --- |
| Let the old flight finish | Followers receive the same result, simple | May receive a pre-commit snapshot |
| Mark flight invalid by epoch | Prevents publishing results from old revision | Needs ordering/fencing and retry-storm prevention |
| Start a new flight per revision | Old and new snapshots do not share identity | Readers must know the current revision |
| Source-only when immediate freshness required | Bypasses stale cache/flight | Adds source load; still needs transactions and right source routing |

Do not cancel all Futures blindly on invalidation, because followers could retry the DB all at once. Your freshness contract must specify when an old snapshot is acceptable, when reloading is mandatory, and how source failures are handled.

## 12. Measuring single-flight properly

A successful design must prove **fewer source queries without increasing errors, wait times, or freshness violations**.

| Metric group | Metric | Usage |
| --- | --- | --- |
| Cache | Hit/miss by cache name and L1/L2 tier | Know how many requests actually hit source loading |
| Flight | Leader count, follower joins, in-flight map size | Measure coalescing effectiveness and registry memory |
| Loader | Actual source loads, duration, errors, concurrent loads | Verify source load reduction |
| Waiter | Follower wait p50/p95/p99, timeouts, cancellations | See whether waiting exceeds deadlines |
| Redis lease | Acquired/contended/expired, duplicate leaders, lock-wait | Measure cluster effectiveness and races |
| Cache capacity | TTL expiration, capacity eviction, value size, negative entries | Explain misses and working set |
| Correctness | Revision gap, stale-writes prevented, invalidation lag | Ensure request coalescing does not return wrong data |
| Infrastructure | DB QPS/CPU/pool, Redis latency/QPS, API p95/p99 | Distinguish real cost savings from shifted bottlenecks |

Reference formulas:

~~~text
follower_join_ratio = follower_joins / (leaders_started + follower_joins)

source_load_reduction = 1 - source_loads_after / source_loads_before
    # Meaningful only when the two workloads being compared are equivalent.

follower_timeout_rate = follower_timeouts / follower_joins
~~~

If 1,000 misses over an interval consist of 100 leaders and 900 followers, the follower join ratio is 90%. That does not mean **exactly 900 DB queries** were saved: leaders may double-check into hits without querying, or retries and background loads may occur outside flights. Decisive metrics are **actual source reads, latency, freshness, and error rate**.

Never use raw cache keys, user IDs, tenant IDs, or tokens as metric labels. That causes massive cardinality and risks data leaks. Prefer cache name, query type, outcome, leader/follower, and error category; when investigating hot keys, use sampled/anonymized traces with access controls.

### Comparing under a representative load

Suppose an API serves 2,000 requests/sec and normally has a 90% hit rate. When a batch of hot keys expires, peak source reads jump from 200 to 900/sec. In a **hypothetical measurement** after enabling local single-flight, peak source reads drop to 300/sec and p99 stabilizes.

That suggests a reduction of 600 source reads/sec **at the peak of that measurement**, not proof that all cluster-wide stampedes are gone. Cross-check pod counts, concurrent leaders per key, follower wait p99, timeouts, and the impact of background refreshes. If DB QPS looks better yet follower p99 exceeds the SLA, revisit deadlines and fallback options.

## 13. Concurrency testing and fault injection

Testing single-flight must **force requests to overlap**, not just run 100 sequential requests and count cache hits. Use latches/barriers/test-double loaders so multiple threads observe a miss before the leader completes.

| Scenario | How to induce | Expectation |
| --- | --- | --- |
| 100 requests, same key in one JVM | Block first loader, launch 99 followers, then release | One loader in the flight, followers get same result, no hang |
| 100 requests, 100 distinct keys | Call concurrently against fake source | Parallel loading per key within bounds; no global lock |
| Error while loader runs | Loader throws timeout/exception | Followers released with error; in-flight entry cleaned up |
| Follower times out while leader runs | Hold loader past follower deadline | Follower ends wait; does not arbitrarily cancel shared work |
| Loader hangs | Source stops responding | Real source timeout and stuck-flight monitoring; no unbounded Futures |
| Returns not-found | Source confirms 404 | Does not keep a 404 Future forever; negative cache uses separate TTL if present |
| Cache populated between miss and leader run | Control timing at both steps | Double-check avoids calling source again |
| Cache invalidated while loader reads | Writer commits/DELs between SELECT and SET | Stale revision not published against contract; fencing or stale budget |
| Redis lease expires before source returns | Leader A slow, B claims lease | Does not unlock B's lease; stale-SET protection when needed |
| Redis outage with waiting followers | Sever Redis / distributed lock | Fallback bounds source QPS or fails cleanly; no stampede |
| Multiple pods cold-start together | Clear test cache and send hot-key burst | Cluster-wide loader count matches design; no pool exhaustion |
| Client cancels request | Cancel one follower before leader finishes | Other followers still served; registry cleaned after completion |
| Cross-tenant same product ID | Send two tenants' requests concurrently | Separate flights if results differ by scope; authorization always enforced |

### Test pseudocode with latches

~~~java
AtomicInteger loads = new AtomicInteger();
CountDownLatch loaderStarted = new CountDownLatch(1);
CountDownLatch allowFinish = new CountDownLatch(1);

Callable<ProductCard> slowLoader = () -> {
    loads.incrementAndGet();
    loaderStarted.countDown();
    if (!allowFinish.await(2, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Test loader timeout");
    }
    return new ProductCard(/* test data */);
};

// Use ExecutorService and barriers so requests invoke
// flight.run("tenant:42:product:982", slowLoader, Duration.ofSeconds(3)).
// Ensure loaderStarted has fired and followers have actually joined,
// then open allowFinish and await all requests.
// Verify loads == 1 in the flight and all results are valid.
~~~

This is **Java pseudocode** (DTO/constructors and test harness omitted), illustrating only how to pin timings to avoid flaky tests. If you just spawn threads and `sleep(100)`, threads may miss the flight and a single passing run proves nothing about concurrency protocol correctness.

When testing distributed coordination, deliberately simulate **pauses longer than the lease**, lost ACKs, source timeouts, and Redis failovers; verify that token-safe unlocking, revision guards, and deadlines hold under those interleavings. Run fault injection in controlled environments, never on real user data.

## 14. Diagnostic matrix when single-flight is enabled yet the system is slow

| Symptom | Likely cause | Investigation and remediation |
| --- | --- | --- |
| Source QPS does not drop | Most requests hit distinct keys; flight key contains request ID; loader finishes too fast before next request arrives | Measure unique key rate, actual overlap, derive semantic keys; single-flight unnecessary if no duplicate loads |
| QPS drops per JVM, cluster still spikes | 100 instances each start a leader for hot key | Measure leaders per pod; test selective Redis lease if benefit outweighs cost |
| Follower timeouts rise | Slow loader or wait deadline too short; DB pool already saturated | Measure source latency, queue wait, leader duration; cap total concurrent loads and align timeouts |
| In-flight map grows endlessly | Loaders do not complete, cleanup skipped, or too many distinct keys | Check `finally`, source timeouts, exception paths, and backpressure |
| Source errors turn into HTTP 500 storms | 100 followers receive same leader failure | Explicit error handling, budgeted retries, allowed fallback; do not let followers all hit source after failure |
| Very hot cache yet stale data | Loader reads lagging replica, reader SETs after invalidation, wrong key scope | Check source revision, races, TTL, and authorization policy; single-flight does not guarantee correctness |
| High Redis lock contention, no DB QPS drop | Lease contended without overlapping source loads, or leases expire too early | Measure duplicate leaders, lock wait, lease duration; consider dropping lock or changing strategy |
| p99 worsens after distributed lock | Tight Redis polling, long follower waits, Redis lock becomes bottleneck | Jitter/backoff, bound waits, consider local-only or stale caching per contract |
| Cache key still empty after leader succeeds | Cache SET failed, serializer error, different tenant scope, or immediate eviction | Measure PUT/SET errors, memory policy, TTL, and scope; prevent followers waiting endlessly for an uncacheable key |
| Periodic spikes every minute | Keys warmed/written together expire at the same TTL | Combine TTL jitter, refresh ahead, and single-flight; monitor expired/evicted keys and source QPS |

### Why do cache size and TTL also affect single-flight?

Single-flight only compacts **one in-progress load wave**. If the working set exceeds capacity, Redis/Caffeine continuously evicts keys and every request has to start a new flight. If TTL is too short or all keys are written at once, many distinct-key flights run concurrently, exceeding source capacity.

Therefore, still monitor `expired_keys`, `evicted_keys`, and Redis memory; `RemovalCause.EXPIRED`, `RemovalCause.SIZE`, and Caffeine hit/miss; alongside source-load metrics and key cardinality. Never try to fix RAM-starved eviction using single-flight alone, nor lengthen TTL just to cut loader calls when data must stay fresh.

## 15. Practical scenarios and solutions

### Scenario A — Hot product expires during peak traffic

A product API receives 8,000 requests/sec; every 60 seconds the hot product key expires. 20 pods each have Caffeine L1; Redis L2 also has a 60-second TTL. The DB suddenly receives several hundred identical SELECTs.

**Hint:** Measure hit/miss per tier and concurrent loaders for the same key. Start with Caffeine's loading API or per-pod single-flight, TTL jitter for multiple keys, and DB loader limits, and observe remaining cluster-wide source requests. If 20 same-key loaders still overload the DB, consider a Redis lease with double-check and timeouts; do not promise exactly-once.

### Scenario B — Coalescing across wrong tenants

Tenants 42 and 84 both have `productId=982` with different contents. A developer sets the flight key to `productId`, even though the cache key includes tenant. Concurrent requests can share a Future before writing to the cache.

**Hint:** The flight key must also reflect data identity and authorization context. Wrong coalescing can leak data across tenants even when the cache key is right. Enforce authorization on every request, including followers; build a canonical key encoder including scope, projection, locale, and version.

### Scenario C — One follower disconnects

A leader is loading a shared report while 30 followers wait. One user cancels their request and the framework triggers cancellation.

**Hint:** Cancel only that user's wait; do not automatically cancel the shared Future while 29 followers still need it. Give the loader explicit timeout/ownership and clean the registry upon completion. If zero followers remain, you may consider a **controlled** leader-cancellation policy, ensuring it does not affect data/events used elsewhere.

### Scenario D — Redis lease expires, stale copy overwrites newer copy

Pod A acquires a 2-second lease; the source takes 3 seconds. Pod B acquires a new lease and caches revision 8; A later SETs revision 7.

**Hint:** Token-safe unlock keeps A from deleting B's lease but does not stop A from SETting stale data. You need conditional cache writes, a revision fence/epoch, and an authoritative source, or approved bounded staleness. Extending lease duration reduces overlap but cannot eliminate all network/GC pauses.

### Scenario E — Source times out, then all followers retry

100 followers wait on one leader. The DB loader times out; each follower immediately calls the DB directly to "rescue" its request, exhausting the connection pool.

**Hint:** Propagate errors consistently, choose a shared retry budget and backoff with jitter, and apply circuit breakers/bulkheads. When the source cannot serve, return a transient error or a stale snapshot **only if the contract allows**. Never treat a timeout as not-found.

### Scenario F — Not-found starts a new flight on every request

A non-existent ID is requested 2,000 times/sec. Each concurrent wave coalesces a few calls, yet as soon as the flight ends, another batch hits the DB again.

**Hint:** Single-flight only coalesces **overlapping** loads. For confirmed not-found, consider a typed negative cache with a short TTL and invalidation upon creation. Never cache 403 as a shared 404 or cache 500 errors; scope keys properly to avoid leaking existence of sensitive data.

## 16. Single-flight design and operations checklist

- [ ] Identified **the root cause of cache misses** and verified multiple duplicate loads per key, not just a high miss rate.
- [ ] Flight key accurately reflects the requested data: tenant, permissions, locale, filters, projection, and relevant version.
- [ ] Every request is authenticated/authorized; followers are no exception.
- [ ] Cache checked first; leader checks **again after winning permission**, then calls the source.
- [ ] Within a single JVM, preferred provider APIs like Caffeine `Cache.get` where suitable before writing a custom registry.
- [ ] If using a custom Future map, leader/follower election is atomic, errors complete the Future, entries use compare-and-remove, and no global lock wraps I/O.
- [ ] Followers have timeouts, client cancellation does not break the shared Future, loaders have their own timeouts, and total concurrent loads are capped.
- [ ] Clear policies exist for null/not-found, source 500, Redis timeouts, retry budgets, and stale fallbacks; transient errors are never cached as valid data.
- [ ] Local single-flight is distinguished from distributed coordination; `@Cacheable(sync=true)` is not assumed to be a cluster-wide lock.
- [ ] If using Redis leases, `SET NX PX` uses a token, unlock checks ownership atomically, cache is double-checked, and lease expiry/failover are handled.
- [ ] Mechanism exists to stop an expired leader from writing an old revision when freshness requires it; token-safe unlock alone is not enough.
- [ ] Protected against invalidation/writer races, cache value versions, replica lag, and post-commit permissions.
- [ ] Considered TTL jitter, admission/eviction, size/weight, refresh, and concurrency limits across **distinct keys**.
- [ ] Measured leader/follower counts, in-flight count, follower wait p99, actual source loads, DB QPS, cache errors, staleness, and duplicate leaders across pods.
- [ ] Tested 100 requests on same key, 100 distinct keys, leader failures, timeouts/cancellations, Redis outages, lease expiry, rollback/invalidation, and cold starts.
- [ ] Have a rollback/feature flag if distributed coordination hurts p99 or yields insufficient benefit.

**Key takeaway:** Single-flight is **not a new cache, not a distributed transaction, and not an exactly-once guarantee**. It is a mechanism for multiple requests to await **one in-progress load for the exact same key**, curbing source load spikes on cache miss. Pair it with properly scoped keys, sensible TTL/eviction, timeouts, and load limits; when running multiple instances or concurrent updates, add appropriate consistency mechanisms and measurements so the system is both fast and right.
