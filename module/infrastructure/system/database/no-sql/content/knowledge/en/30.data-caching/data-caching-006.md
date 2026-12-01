# Cache Stampede and Coordinating Cache Refills

An API reads product information from a Redis cache and uses a NoSQL database as the source of truth. A featured product receives 12,000 reads per second. Normally, Redis responds very quickly, so NoSQL receives only a handful of queries. However, the moment a cache key's TTL expires, thousands of requests hit a cache miss simultaneously. If every request queries NoSQL on its own and writes back to the cache, a single expiration event triggers thousands of duplicate queries. As the source database slows down, waiting queries pile up, requests time out and retry, compounding the pressure.

This phenomenon is called a **cache stampede** (also known as the *dogpile effect* or *cache breakdown* in some literature). The problem is not merely a low cache hit ratio; **a miss on a hot key can create a massive short-duration load burst**, triggering queueing, connection exhaustion, retry storms, and degraded database availability.

This lesson belongs to **Database No SQL → Data Caching** and explains the causes and methods for coordinating cache refills across requests, threads, pods, and regions. Topics include in-process singleflight, Redis distributed refill leases, TTL jitter, stale-while-revalidate, soft/hard expiry, negative caching, version-aware fills, NoSQL consistency principles, Java 21, Caffeine, Redis, metrics, fault injection, and runbooks.

> **Principle:** When many requests concurrently need a key absent from the cache, **do not let every request reload from NoSQL independently**. Share a single load job, bound concurrency, spread retries/TTLs, and serve stale data only when the business contract permits. A cache-fill coordination mechanism is not a transaction lock for confirming bookings, payments, or access permissions.

> **Scope:** Numbers and TTLs in the examples are hypothetical learning assumptions. Specific refresh, expiration, locking, and consistency behaviors depend on the exact product, library, version, and topology. Do not treat illustrative parameters as default production configurations.

## 1. Seeing Stampedes Through the Request Flow

A basic cache-aside read:

~~~~text
HTTP GET /products/SKU9
    |
    v
cache.get(key)
    | HIT
    +----> return value
    |
    | MISS
    v
NoSQL read
    |
    v
cache.set(key, value, TTL)
    |
    v
return value
~~~~

For a single request, this flow looks sensible. Trouble strikes when many requests execute concurrently:

~~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant K as Cache
    participant D as NoSQL source
    A->>K: GET hot key
    B->>K: GET hot key
    C->>K: GET hot key
    K-->>A: MISS
    K-->>B: MISS
    K-->>C: MISS
    A->>D: Load hot key
    B->>D: Load hot key
    C->>D: Load hot key
    D-->>A: value v7
    D-->>B: value v7
    D-->>C: value v7
    A->>K: SET v7
    B->>K: SET v7
    C->>K: SET v7
~~~~

With 10,000 callers, the exact same database read can repeat thousands of times.

### 1.1. Why Are Stampedes Dangerous?

- **Source read amplification:** one needed load turns into thousands of reads.
- **Hot partitions:** the same document/partition gets hammered.
- **Connection exhaustion:** the NoSQL client pool fills with duplicate loads.
- **CPU/IO pressure:** serialization, index reads, and disk/cache misses multiply.
- **Queueing:** a slow source stalls many callers holding threads/futures.
- **Retry storms:** clients time out and resend requests.
- **Cascading failures:** unrelated systems sharing the database suffer.
- **Stale overwrites:** an old loader finishes after a newer update and writes stale data into the cache.
- **Slow recovery:** once the database recovers, backlogs and cache warming trigger fresh bursts.

### 1.2. Simple Estimation Formula

Suppose a hot key receives \(\lambda=10,000\) requests/s and a source load takes \(W=0.4\) seconds. In an uncoordinated model, the number of requests starting a load during that window is roughly:

\[
L \approx \lambda W=10,000 \times 0.4 = 4,000
\]

This is intuition from the throughput–latency relationship rather than an empirical measurement. The longer load time stretches, the larger the pile-up of overlapping loads and waiters grows.

### 1.3. Hourly Cache Hit Ratios Can Mislead

A 99.9% cache hit rate over an hour can hide a burst of 4,000 source requests within a few hundred milliseconds. Monitor **short-window miss bursts**, origin loads per key, p99, connection pool waits, and recovery time—not only the average hit ratio.

## 2. Distinguishing Stampede, Avalanche, Penetration, and Thundering Herd

| Phenomenon | Mechanism | Example | Primary prevention |
| --- | --- | --- | --- |
| **Cache stampede** | Many requests miss the same hot key together | Product SKU9 TTL just expired | Singleflight, per-key coordinated refill, SWR |
| **Cache avalanche** | Many keys vanish or expire together | One million keys warmed together, or Redis restarts | TTL jitter, staggered warmup, origin admission |
| **Cache penetration** | Repeatedly querying non-existent keys | Bot scanning random product IDs | Negative caching, validation, appropriate filters |
| **Thundering herd** | Many callers wake up on the same trigger | All retries fire after exactly 100 ms | Jitter, bounded retries, backpressure |
| **Hot-key pressure** | One key carries sustained high traffic | Flash sale product event | L1/L2, refresh-ahead, replication per contract |

These conditions can overlap. A Redis outage triggers an avalanche; a hot product causes a stampede; synchronized gateway retries create a thundering herd.

### 2.1. Stampedes Are Not Caused Only by TTL

Other causes include:

- Eviction from memory pressure before TTL expires.
- Manual invalidation after a source update.
- Deployments changing the cache namespace.
- Cache node crashes or failovers.
- Cold starts across many pods simultaneously.
- Read-through loader failures.
- Deleting a hot key after a publish event.
- Redis Cluster slot migrations changing cache mappings.
- Regional traffic failover onto a cold cache.

**Raising TTL does not solve all of these causes.**

## 3. Three Boundaries That Must Stay Distinct

1. **Source of truth:** the NoSQL database authoritative over which data/transaction state is committed.
2. **Cache:** derived data reducing latency/load; has expiration and can be stale.
3. **Refill coordinator:** prevents excessive duplicate loaders; never enforces business invariants.

A Redis refill lock does not on its own provide:

- A global serializable transaction.
- An exactly-once increment.
- A valid leader for booking a slot.
- Strong freshness after every update.
- Immediate security revocation.

Every endpoint must define its consistency contract before choosing a cache policy.

## 4. Cache-Aside Architecture in a Java Application

A two-tier design:

~~~~mermaid
flowchart LR
    API["Java HTTP request"] --> L1[("L1: Caffeine / local")]
    L1 -->|MISS| L2[("L2: Redis")]
    L2 -->|MISS| LOAD["Refill coordination"]
    LOAD --> D[("NoSQL source")]
    D --> LOAD
    LOAD --> L2
    L2 --> L1
~~~~

- **L1:** cuts RTT and Redis load per JVM.
- **L2:** shares results across pods.
- **Coordinator:** curbs duplicate loads.
- **NoSQL:** authoritative source.

### 4.1. Cache Keys Must Be Canonicalized

One logical product might be written under different keys:

~~~~text
product:SKU9
Product:SKU9
product:000SKU9
~~~~

If they actually refer to the same object without canonicalization, the system can load it three times. Conversely, never merge genuinely distinct results:

~~~~text
tenant:T42:product:SKU9:locale:vi-VN:currency:VND
tenant:T42:product:SKU9:locale:en-US:currency:USD
~~~~

Cache keys must capture dimensions affecting data:

- Tenant/authorization scope.
- Canonicalized entity ID.
- Locale/currency/price tier where needed.
- Query/view variant.
- Schema/cache namespace version.

**Coalescing two callers with different tenants or roles under a shared key can leak data**, not just break caching.

### 4.2. Read Source Differs from Decision Source

Cached available rooms can serve UI previews. When confirming a booking, however, the source must execute an appropriate conditional update or transaction rather than trusting a cached "available" status.

## 5. Stampede Mitigation Strategies

| Mechanism | How it reduces load | Limitations |
| --- | --- | --- |
| **In-JVM singleflight** | Shares one loading future per key | Each pod can still load once |
| **Distributed refill lease** | Elects few loaders across pods | Lease expiry, crashes/failover, waiters |
| **Stale-while-revalidate (SWR)** | Serves stale while refreshing | Must tolerate staleness |
| **Soft/hard TTL** | Separates refresh threshold from hard stale cutoff | Needs per-data-class policy |
| **TTL jitter** | Spreads expiration across many keys | Doesn't fix a single hot key expiring |
| **Refresh-ahead** | Reloads before needed | Wasted source load and scheduler coordination |
| **Negative caching** | Caches authoritative `NOT_FOUND` | Can hide newly created entities |
| **Origin admission** | Caps concurrent source loads | Callers must wait or fall back |
| **Circuit breaker** | Stops flooding a failing source | May require fast failure |
| **Versioned cache fill** | Stops old loaders from overwriting newer copies | Needs source version/generation |
| **L1/L2 caching** | Reduces traffic to each tier | Complex invalidation/freshness |

A production system usually needs a **combination** of more than one technique.

## 6. Singleflight: One Load, Many Waiters

Singleflight, or request coalescing, works like this:

~~~~text
Request A for K ─┐
Request B for K ─┼─> inFlight[K] ─> one NoSQL read
Request C for K ─┘                      |
                                        v
                               Shared result/failure
~~~~

Instead of three independent source reads, all callers for K receive the outcome of one shared load.

### 6.1. Scope per Key, Never Lock the Whole Cache

If K1 and K2 are independent, refreshing K1 must not block K2. A global lock causes **head-of-line blocking**, letting one hot tenant slow down the entire system.

### 6.2. In-Flight Map

~~~~text
inFlight:
    K1 -> CompletableFuture #101
    K2 -> CompletableFuture #102
    K3 -> CompletableFuture #103
~~~~

While K1 is loading:

- New requests for K1 join future #101.
- Requests for K2 do not wait on K1.
- Once K1 completes or fails, K1's `inFlight` entry is removed.

### 6.3. Separate JVMs Maintain Separate In-Flight Maps

With 100 pods:

- Local singleflight can shrink 10,000 loads down to roughly 100 in a burst.
- Yet it does not guarantee a single cluster-wide load.
- Distributed coordination or a shared L2 cache can reduce it further.

### 6.4. Never Let One Waiter Cancel Shared Work

One request timing out does not mean 99 other requests no longer need the result. Give callers a **dependent future** or locally cancellable wrapper so one waiter leaving never cancels the shared load.

### 6.5. Bounded Waiting Still Matters

One load with 10,000 waiters:

- The database executes only one read.
- Yet the application still holds 10,000 HTTP requests/futures.
- Memory, socket counts, and timeouts can still overload.

Enforce limits, deadlines, stale fallbacks, or fail-fast rules per contract.

## 7. Java 21: `SingleFlight` with `CompletableFuture`

A pure Java class illustrating per-key in-process singleflight:

~~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import java.util.function.Supplier;

public final class SingleFlight<K, V> {

    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();

    public CompletionStage<V> load(
            K key,
            Supplier<? extends CompletionStage<V>> loader
    ) {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(loader, "loader");

        CompletableFuture<V> flight = new CompletableFuture<>();
        CompletableFuture<V> existing =
                inFlight.putIfAbsent(key, flight);

        if (existing != null) {
            // Waiter cannot cancel the shared flight by
            // cancelling this dependent completion stage.
            return existing.thenApply(Function.identity());
        }

        try {
            CompletionStage<V> task =
                    Objects.requireNonNull(loader.get(), "loader stage");

            task.whenComplete((value, error) -> {
                try {
                    if (error != null) {
                        flight.completeExceptionally(error);
                    } else {
                        flight.complete(value);
                    }
                } finally {
                    inFlight.remove(key, flight);
                }
            });
        } catch (RuntimeException error) {
            flight.completeExceptionally(error);
            inFlight.remove(key, flight);
        }

        return flight.thenApply(Function.identity());
    }
}
~~~~

Usage example:

~~~~java
SingleFlight<String, Product> flights = new SingleFlight<>();

CompletionStage<Product> result = flights.load(
        "tenant:T42:product:SKU9",
        () -> repository.loadProductAsync("T42", "SKU9")
);
~~~~

`Product` and `repository` types are application-defined.

### 7.1. On Success

- The first caller creates a placeholder future and puts it in the map.
- Subsequent callers receive dependent futures.
- When the source load completes, the shared future completes.
- The map entry is removed so future loads can start fresh.

### 7.2. On Load Failure

- The error propagates to all waiters.
- The entry is removed so the failed future does not stick permanently.
- A subsequent wave of requests can attempt a new load.

**Singleflight does not stop continuous failure loops on its own**: add backoff, retry budgets, and circuit breakers.

### 7.3. Limitations of This Example

- Coordinates **only within one JVM**.
- Does not cache results; needs a separate cache store.
- Loaders must **not block indefinitely**.
- If a `CompletionStage` never finishes, the `inFlight` key leaks; add hard timeouts/watchdogs.
- Does not bound how many keys load concurrently; add semaphores/queue caps.
- Does not guard cache population against stale overwrites.
- Does not enforce permissions/tenant scope beyond the caller supplying the right key.
- Does not cancel source reads if all waiters vanish.
- I/O thread pools, cancellation, and shutdown require production implementation.
- Does not convert `NOT_FOUND` results into policy-compliant negative caches.

## 8. Combining `SingleFlight` with Cache-Aside

Pseudoflow:

~~~~text
getProduct(tenantId, sku):
    key = canonicalKey(tenantId, sku)
    cached = cache.get(key)

    if cached is fresh:
        return cached.value

    return flights.load(key, async () -> {
        again = cache.get(key) # double check
        if again is fresh:
            return again.value

        permit = originBudget.acquire(deadline)
        if no permit:
            fail or use allowed stale

        source = noSql.getProductWithVersion(tenantId, sku)
        cache.putIfCurrentVersionAllows(key, source)
        return source.value
    })
~~~~

### 8.1. Double-Check After Winning the Flight

The cache might have been populated between the initial miss and when the loader started. Re-reading the cache avoids redundant loads. **This is not enough** to resolve source update races that happen after the read starts.

### 8.2. Separate Errors from `NOT_FOUND`

- NoSQL returns authoritative `NOT_FOUND`: can negative-cache per policy.
- NoSQL returns timeout/throttle/quorum error: **must not be cached as `NOT_FOUND`**.
- Authorization denied: never return cached data from another principal.
- Source load cancelled: never infer the entity is absent.

### 8.3. Cache Writes Can Fail

If the source returns a value while Redis `SET` fails:

- Return the value to the caller if the consistency contract permits.
- Never assume the key is warmed.
- Do not retry `SET` indefinitely.
- Track source load successes and cache fill failures in separate metrics.

## 9. Caffeine in Java: Local Loading and Refreshing

Caffeine is a popular Java library for in-process caching. `AsyncLoadingCache` and `refreshAfterWrite` can help coordinate loading inside a single JVM.

Illustrative example:

~~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

public final class ProductLocalCache {
    private final AsyncLoadingCache<String, Optional<Product>> cache;

    public ProductLocalCache(ProductRepository repository) {
        this.cache = Caffeine.newBuilder()
                .maximumSize(20_000)
                .refreshAfterWrite(Duration.ofMinutes(3))
                .expireAfterWrite(Duration.ofMinutes(10))
                .buildAsync((key, executor) ->
                        CompletableFuture.supplyAsync(
                                () -> repository.loadOptional(key),
                                executor
                        )
                );
    }

    public CompletableFuture<Optional<Product>> get(String key) {
        return cache.get(key);
    }
}
~~~~

`Product` and `ProductRepository` types are hypothetical. Exact configuration and library methods must match your Caffeine version and operational behavior.

### 9.1. `refreshAfterWrite` Is Not a Guaranteed Cron

In caching libraries, refreshes may be triggered on access/maintenance per specific semantics—do not assume a scheduled refresh fires precisely at minute three even when nobody reads the key.

### 9.2. Why Use `Optional`?

A source read may return `Optional.empty` for `NOT_FOUND`. Many cache APIs do not store `null` as a regular value. `Optional` expresses absence cleanly, though negative results should have separate policy-driven TTLs where possible.

### 9.3. Blocking Source Calls and Executors

If `repository.loadOptional` is blocking:

- Size and cap the executor.
- Never run large numbers of source reads on an event loop.
- Configure timeouts and circuit breakers.
- Do not allocate a new executor per read.
- Do not confuse virtual threads with reducing database load.

### 9.4. L1 Does Not Coordinate Across Pods

100 pods can still trigger 100 loads when L2 misses. Use L1 to cut local contention, paired with L2/distributed origin budgets when load demands it.

## 10. Coordinating Refills Across Instances

A shared Redis cache can hold per-key refill leases:

~~~~mermaid
flowchart TD
    A["Pod A miss K"] --> L[("Redis lease K")]
    B["Pod B miss K"] --> L
    C["Pod C miss K"] --> L
    L -->|Winner| SRC["Bounded NoSQL load"]
    SRC --> SET["Version-aware cache fill"]
    SET --> L
    L -->|Losers| WAIT["Stale or bounded wait"]
    WAIT --> RETRY["Recheck Redis with jitter"]
~~~~

### 10.1. One Key, One Lease Namespace

~~~~text
cache:tenant:T42:product:SKU9
refill-lock:tenant:T42:product:SKU9
~~~~

Never use a global refill lock across all products and tenants.

### 10.2. Distributed Leases Are Not Absolute Single-Loader Guarantees

When:

- A holder pauses.
- A lease expires.
- A process crashes.
- Redis fails over.
- A network partition occurs.

multiple loaders can run concurrently. Designs must **tolerate duplicate loads** and enforce version-safe cache population rather than relying on a "strictly one writer" guarantee that leases cannot uphold under all faults.

### 10.3. Locks Only Reduce Duplicate Source Loads

Never use a Redis cache refill lease to protect:

- Booking slot uniqueness.
- Debit/credit balances.
- Inventory decrements.
- Idempotent order creation.
- ACL modifications.

Those require authoritative conditional writes, transactions, ledgers, or purpose-built allocation authorities.

## 11. Redis `SET NX PX` and Ownership Tokens

Illustrative command:

~~~~text
SET refill-lock:product:T42:SKU9 random-token NX PX 5000
~~~~

- **`NX`:** set only if the key does not already exist.
- **`PX 5000`:** lease expires after 5 seconds.
- **`random-token`:** identifies the lease holder, not the data version.

### 11.1. Flow

~~~~text
1. GET cache.
2. If miss, SET refill-lock token NX PX.
3. If acquired:
     GET cache again.
     If fresh -> skip load.
     If still miss -> read NoSQL with deadline.
     Populate cache with version guard.
     Release lock if token matches.
4. If not acquired:
     Return stale if policy permits.
     Or wait within bounds, re-GET with jitter.
     Deadline exceeded -> 503/429/pending per contract.
~~~~

### 11.2. Why Never `DEL` Unconditionally?

Timeline:

~~~~text
T0 A acquires 5s lease
T1 A hits 10s GC pause
T2 A's lease expires; B acquires a new lease
T3 A wakes up
T4 A unconditionally DELs lockKey -> accidentally deletes B's lock
~~~~

Solution: **compare the token before deleting**.

~~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
~~~~

Lua scripts execute atomically on the Redis key within supported cluster scopes.

### 11.3. Lease Expiration and Renewal

If source read p99 exceeds 5 seconds:

- The lease may expire before the fill completes.
- Another loader may start.
- You may need a lease duration matched to bounded source timeouts, or lease renewal.
- Renew only while still the owner.
- Long-running loads must never hold leases indefinitely.

### 11.4. Redis Failover

Lock state follows specific replication/failover semantics; do not claim a Redis lock is a distributed consensus lock under every fault model. For cache refills, occasional duplicate loads are acceptable as long as there are no business side effects and cache fills are version-safe.

### 11.5. A Random Token Is Not a Fencing Epoch

- Random token: verifies ownership on release.
- Monotonic epoch / fencing token: lets the protected resource detect older writers.
- Source version: lets the cache know which data is newer.
- OperationId: prevents duplicate business effects.

None of these four substitutes for another.

## 12. Lease Losers: Do Not Fall Straight Through to NoSQL

Options:

| Handling | When appropriate | Risks |
| --- | --- | --- |
| Return stale | Data allows a freshness window | Staleness |
| Bounded wait for cache fill | Caller needs fresh data and has time | Waiters/memory |
| Poll Redis with jitter | Fill is in progress | Redis polling burst |
| Return `202`/`PENDING` | API supports async semantics | Caller must poll |
| Return `429`/`503` | Source overloaded / no fresh data | Temporary availability drop |
| Use secondary source | Read consistency supported | Different freshness/cost |
| Allow second loader after timeout | Holder may have crashed | Duplicate work, stampede risk |

### 12.1. Do Not Poll on a Synchronized Interval

If 10,000 waiters all sleep exactly 100 ms, they wake up and hit Redis together. Use bounded randomized delays or backoff + jitter.

### 12.2. Deadline Exceeded

Never let a waiter fall back directly to the source when waiting too long on a lock—doing so **defeats coordination**. Fail, return permitted stale, or pass through controlled origin admission per contract.

### 12.3. Cap Waiters per Key

If 100,000 callers wait on one future:

- The application can run out of memory.
- Gateways time out.
- User retries spawn fresh waves.

Cap pending waiters, fail fast or serve stale, and monitor queue lengths.

## 13. Soft TTL, Hard TTL, and Stale-While-Revalidate

An entry can carry:

~~~~json
{
  "key": "product:T42:SKU9",
  "value": {"name":"Product A","priceMinor":120000},
  "sourceVersion": 42,
  "freshUntil": "2026-11-14T09:05:00Z",
  "serveStaleUntil": "2026-11-14T09:07:00Z"
}
~~~~

### 13.1. Three States

| Time | State | Behavior |
| --- | --- | --- |
| Before `freshUntil` | `FRESH` | Return immediately |
| Between `freshUntil` and `serveStaleUntil` | `STALE_ALLOWED` | Return stale and trigger **one** refresh |
| After `serveStaleUntil` | `HARD_EXPIRED` | Bounded wait for fresh or return unavailable |

### 13.2. Stale-While-Revalidate

~~~~text
Request GET K
  |
  +-- Fresh -> return cached value
  |
  +-- Stale but allowed:
  |     return cached value immediately
  |     trigger ONE coordinated refresh
  |
  +-- Hard expired:
        load/join with deadline
        or fail if cannot get fresh
~~~~

### 13.3. Pros

- Most callers do not wait on the source.
- Refresh loads are coalesced.
- p99 avoids spikes right at soft expiration.
- Can survive brief source outages.
- Cuts retries and sudden source load.

### 13.4. Trade-Offs

- Deliberately returns stale data.
- Prolonged source outages push stale age toward the hard limit.
- Rapid retries on repeated refresh failures still cause load storms.
- Sensitive data like ACLs, stock, or payments must never silently enable stale serving.

### 13.5. Stale-If-Error Differs from SWR

- **SWR:** serves stale while a refresh runs.
- **Stale-if-error:** serves stale when a refresh fails, within a permitted window.

A system can support both, yet the hard expiration cap must never stretch indefinitely if prohibited by contract.

### 13.6. HTTP `stale-while-revalidate` Does Not Configure Java Caches

An HTTP `Cache-Control` directive for `stale-while-revalidate` is handled by CDNs, proxies, or browsers per HTTP standards. It **does not implement** singleflight or refresh logic inside Redis, Caffeine, or the NoSQL layer.

## 14. When Can Stale Data Be Served?

| Data class | Typical possible policy | Boundary |
| --- | --- | --- |
| Product description | SWR within age bound | Does not affect transactions |
| Category metadata | Long TTL + invalidation | Schema version |
| Search facets | Eventual cache | Published freshness |
| Recommendations | SWR | Must not cross tenants |
| Display price | Product-dependent | Checkout must reprice from authority |
| Stock preview | Estimate only | Reserve/confirm never relies on stale |
| Booking availability | Display-only possible | Never `CONFIRMED` from stale |
| Wallet balance | No stale for strong balances | Authority |
| Permission revoke | Strict revocation bound | Never grant privileges from stale `ALLOW` |
| Order commit status | Never infer from stale | Operation ledger/source |
| User preferences | Scope-dependent | Tenant/user privacy |
| Negative `NOT_FOUND` | Short TTL | Entity may be newly created |

### 14.1. Security Policy Caches

If `WRITE` permission was just revoked while local cache still holds `ALLOW`:

- Returning `ALLOW` can be a security vulnerability.
- Never blindly "SWR every query" ignoring revocations.
- May require policy versions, short TTLs, strong revalidation, or fail-closed behavior.

### 14.2. Stale for Display, Never for Confirmation

A room listing may display "rooms available" from cache with a notice to verify, while the confirm step must execute a conditional reservation at the source.

## 15. TTL Jitter: Preventing Avalanches

If 100,000 cache keys are written at the same moment with an exact 600-second TTL, they can expire simultaneously.

A jitter policy:

\[
TTL_{\text{effective}}=TTL_{\text{base}}\times U(0.9;1.1)
\]

With a 600-second base TTL, results fall in 540–660 seconds in this model.

### 15.1. Benefits

- Spreads expirations across many keys.
- Dampens waves after deployments or cold warm-ups.
- Avoids too many simultaneous refreshes.

### 15.2. Does Not Fix a Single Hot Key

Whether hot SKU9 expires at 540s or 660s, 12,000 requests/s still hit it at that moment. You still need singleflight/SWR.

### 15.3. Hard Freshness Caps

If data must never exceed 600 seconds of age:

- Never jitter up to 660 seconds if it breaches the contract.
- Jitter within `[540, 600]` or randomize soft TTL under a fixed hard cap.

### 15.4. Jitter Distribution by Batch and Tenant

If a bulk load writes many keys for the same tenant or hot partition, consider shared source/failure domains. Jitter spreads expirations over time, yet a partition hotspot may still exist.

## 16. Proactive Refresh and Refresh-Ahead

Another approach: **reload keys before they expire**, usually for hot keys with predictable traffic.

~~~~text
Popular key age approaches soft TTL
  -> enqueue refresh if no active job
  -> rate-limited source read
  -> version-aware cache fill
  -> keep serving old within policy
~~~~

### 16.1. Pros

- Eliminates first-miss latency.
- Keeps hot keys ready.
- Prevents source bursts at hard expiration.
- Can prewarm caches after regional failover.

### 16.2. Costs

- Refreshes can run even when nobody is reading.
- Cold keys get fetched unnecessarily.
- Schedulers/queues consume budget.
- Source index/compaction pressure can rise.
- Synchronized refreshes across pods still create stampedes.

### 16.3. Pitfall: Running a Cron Job on Every Pod

If 100 pods run a cron refresh every 5 minutes:

- 100 requests still hit the source together.
- Pods synchronize in time.
- p99 can oscillate on a fixed schedule.

Use per-shard leaders, deduplicated work queues, distributed leases, or policy-based stagger/jitter.

### 16.4. Prewarming Does Not Mean Loading the Entire Dataset

Select top hot keys, enforce concurrency/rate budgets, prioritize critical endpoints, and abort if the origin saturates. Loading millions of cold keys after a restart can cause a self-inflicted avalanche.

## 17. Negative Caching and Cache Penetration

A request asks for a non-existent key:

~~~~text
GET product:unknown-id
  -> cache MISS
  -> NoSQL NOT_FOUND
~~~~

If a bot repeats the same key, every request hits NoSQL. **Negative caching** stores authoritative absence with a short TTL:

~~~~json
{
  "key": "product:T42:unknown",
  "resultType": "NOT_FOUND",
  "ttlSeconds": 20
}
~~~~

### 17.1. Cache `NOT_FOUND` Only When Confirmed by the Source

Never turn:

- `503`
- Timeouts
- Auth/permission denied
- Throttling
- No quorum

into `NOT_FOUND`. Those are errors, not proof of absence.

### 17.2. Short Negative TTLs

If an item is created right after a `NOT_FOUND` result, a long negative cache hides the new item. Use short TTLs or invalidate on creation per business needs.

### 17.3. Negative Cache Scope

If item 42 does not exist in tenant A yet exists in tenant B, negative keys must be tenant-aware. Never let a global `NOT_FOUND` cache hide valid data of another tenant.

### 17.4. Bloom Filters

A Bloom filter over existing keys can deflect part of unnecessary reads:

- A valid filter can have **false positives**, letting a non-existent key reach the database.
- On a fixed set updated properly, a Bloom filter has no false negatives.
- However, if the filter goes stale after new keys are added, the system may **wrongly drop a valid new key** if it trusts the filter as an authority.

Never treat a stale or un-updated filter as permanent proof of absence.

## 18. Cache Refill Races and Stale Overwrites

A subtle bug:

~~~~text
T0 A misses; starts reading NoSQL v7, slow response.
T1 B updates NoSQL to v8.
T2 B invalidates cache.
T3 A receives v7 data.
T4 A SETs cache=v7 with 10-minute TTL.
~~~~

**Singleflight does not prevent this bug. Neither does a Redis lease.** Coordination between source updates and cache population is required.

### 18.1. `DELETE` Cache Is Not Enough

`DELETE` only removes the currently stored value. It **does not block an in-flight loader** from arriving afterward and `SET`ting old data.

### 18.2. Versioned Envelopes

~~~~json
{
  "value": {"sku":"SKU9","priceMinor":120000},
  "sourceVersion": 8,
  "cachedAt": "2026-11-14T09:00:00Z"
}
~~~~

Enforce:

~~~~text
if candidate.sourceVersion < currentAllowedVersion:
    reject cache fill
else:
    store candidate
~~~~

### 18.3. Watermarks / Generation Markers

Watch out:

- If B invalidated v8 using `DELETE`, the v8 entry is gone for comparison.
- A arriving with v7 could write it back.

Therefore, keep an **invalidation fence/watermark** or equivalent mechanism retaining "at least v8 existed" long enough so stale loads cannot resurrect v7.

### 18.4. Atomic Comparison

If multiple loaders fill concurrently, version comparison and `SET` must be atomic inside the shared cache store to prevent write races.

### 18.5. Markers Have TTLs Too

Fencing markers must not be garbage-collected before old source loads can finish under system bounds. If loaders can run indefinitely, safe retention is hard to pick; **hard timeouts** on source loads are part of the solution.

### 18.6. When Invalidation Events Arrive Late

A version marker might not have reached Redis when the source commits v8. Under eventual invalidation, stale reads can still occur. If an API requires strong reads:

- Bypass the cache.
- Or verify versions with the source / read barrier per contract.
- Never assume an event bus delivers instantaneously.

### 18.7. Versions Must Come from the Source Authority

Do not use client wall-clock timestamps as `sourceVersion` under clock skew and concurrent writes. Use aggregate versions, commit sequences, or opaque generations from an appropriate authority.

If two independent regions both produce version=8 with different contents, comparing integers does not resolve causal conflicts; a different authority or versioning model is needed.

## 19. Write-Side Invalidation and Write-Through

### 19.1. Cache-Aside Writes

A common pattern:

~~~~text
Update NoSQL source
    -> invalidate cached key
    -> future reads refill
~~~~

Simple, yet prone to races with in-flight reads. Needs version fences or matching policies.

### 19.2. Write-Through

The application updates both source and cache:

- Can reduce post-write misses.
- Yet two writes across separate systems are not inherently atomic.
- Source commit + failed cache write requires reconciliation.
- Out-of-order cache writes can regress state.

Never assume "we use write-through" means versioning is unnecessary.

### 19.3. Write-Behind / Write-Back

The cache accepts writes first and flushes to the database later:

- Can be fast.
- Risks losing durability/ordering if the cache crashes.
- Requires deduplication/replay.
- High risk for bookings, balances, and payments.

Stampede mitigation does not turn write-behind into a safe transaction.

### 19.4. Event-Driven Invalidation

Outbox/CDC events can carry:

- `tenantId`/`aggregateId`.
- `sourceVersion`.
- `eventId`.
- `operationId`.
- Change type.

Consumers must handle duplicates, out-of-order delivery, and backlogs. Event arrival order is not guaranteed to match source commit order.

## 20. Origin Protection: When Many Distinct Keys Miss Together

Per-key singleflight protects one key. When 50,000 distinct keys miss together, there can still be 50,000 source loads.

### 20.1. Global / Cell Semaphores

Example:

~~~~text
Max concurrent origin cache fills per cell = 200
~~~~

When over 200 keys are loading:

- Remaining requests wait in a bounded queue.
- Serve stale if allowed.
- Fail fast past deadline.
- Never spawn unbounded tasks.

### 20.2. Per-Tenant Budgets

A large tenant can monopolize refill slots, causing noisy-neighbor effects. Enforce quotas/fairness per tenant tier, shard/cell, and workload class.

### 20.3. Circuit Breakers

When the source fails:

- Halt most new load attempts.
- Allow limited half-open probes during recovery.
- Stop every miss from retrying blindly.
- Scope breakers to the right failure domain so one bad shard does not block all shards.

### 20.4. Retry Budgets

Singleflight limits one wave to one loader, yet if the load fails and a new wave immediately retries, the DB still gets hammered. Use:

- Bounded attempts.
- Backoff + jitter.
- Total deadlines.
- Origin retry tokens.
- Error classification.
- Admission control.

### 20.5. Separate Budgets for Background Tasks

Prewarming, compaction-triggered refreshes, bulk reindexing, and analytics must never starve pool slots needed by interactive reads.

## 21. Timeouts and Caller Cancellation

A request may traverse:

~~~~text
Gateway deadline 1500 ms
  -> Redis GET
  -> Refill lock acquisition
  -> Wait on flight
  -> NoSQL read
  -> Cache SET
  -> Respond
~~~~

If each layer sets its own 1000 ms timeout, total time can far exceed the gateway deadline.

### 21.1. End-to-End Deadlines

\[
B_{\text{remaining}}=T_{\text{deadline}}-T_{\text{now}}
\]

Only start each step if budget remains. Measure elapsed durations inside the JVM with `System.nanoTime` rather than wall-clock time where appropriate.

### 21.2. Caller Cancellation

One waiter timing out must not abort the shared load. However, if all waiters vanish, the loader still needs a policy to avoid wasted source work—while possibly still populating the cache if the load is nearly done.

### 21.3. Hard Timeouts on Loaders

If a `Future` never completes, the per-key `inFlight` entry leaks. Enforce:

- Real underlying NoSQL read timeouts.
- Watchdogs / hard deadlines.
- `inFlight` cleanup.
- Metrics on stalled flights.
- Bounded concurrent source loads.

Never just time out the caller while leaving the background source load running forever.

## 22. Java: Representing Freshness Windows

A local entry can carry:

~~~~java
public record CachedValue<V>(
        V value,
        long sourceVersion,
        long freshUntilNanos,
        long serveStaleUntilNanos
) {
    public boolean isFresh(long now) {
        return now - freshUntilNanos < 0;
    }

    public boolean mayServeStale(long now) {
        return now - freshUntilNanos >= 0
                && now - serveStaleUntilNanos < 0;
    }
}
~~~~

**Notes:**

- `System.nanoTime` suits elapsed comparisons within a single JVM.
- Never serialize `nanoTime` deadlines across machines or restarts.
- `sourceVersion` must come from the data authority—never use `nanoTime` as a version.
- The record describes state only; it does not provide atomic cache replacement.
- Freshness policies must vary by data class.

### 22.1. SWR Flow

~~~~text
entry = localCache.get(key)
now = monotonicNow()

if entry fresh:
    return entry.value

if entry staleAllowed:
    refreshCoordinator.triggerIfAbsent(key)
    return response(entry.value, stale=true)

return refreshCoordinator.loadOrJoin(key, callerDeadline)
~~~~

If refresh fails:

- Keep serving stale within the permitted window.
- Back off before the next refresh.
- Never cache failures as `NOT_FOUND`.
- Past hard expiry, follow unavailable/force-fresh policies.

## 23. Multi-Tier Coordination: Caffeine L1, Redis L2

### 23.1. Different Kinds of Miss Waves

- 100 concurrent threads in one pod miss L1 together.
- 100 pods miss L2 together.
- A Redis node fails over and all L2 requests time out.
- 100 pods invalidate L1 simultaneously on an event.
- A new region receives traffic with both L1 and L2 cold.

Each tier requires its own metrics and protection.

### 23.2. L1 Can Mask Brief L2 Outages

If L1 holds a permitted stale entry:

- Serve per the SWR contract.
- Do not let every request bypass directly to NoSQL.
- Use bounded retries/backoff against L2.
- Past the hard age cap, fail if fresh data cannot be fetched.

### 23.3. L1 Invalidation

Pub/Sub invalidations can be dropped when a pod briefly disconnects. Consider:

- Short local TTLs.
- Version checks.
- Replayable changelogs where needed.
- Session `minVersion`.
- Periodic reconciliation.

Never promise strong consistency from best-effort event invalidation alone.

### 23.4. Avoid Cache Poisoning Across Scopes

A shared future or cached value for Tenant A must never be returned to Tenant B. Cache keys or ACL checks must enforce scope. For sensitive data, avoid exposing raw keys/values broadly in metrics.

## 24. Hot Keys and Hot Partitions

Hot product metadata may cache wonderfully. Yet inventory for that same SKU is mutable authoritative state.

### 24.1. Never Blindly Increase Stock TTLs

- Display may accept approximations.
- Reserve/checkout needs source conditional authority.
- Cached "in stock" is never enough proof to confirm an order.

### 24.2. Never Arbitrarily Shard an Invariant-Protecting Key

If a quota or booking slot lives on one atomic key, splitting it across multiple keys just to cut load can break invariants. Use distributed allocation/escrow models or purpose-built authorities where needed.

### 24.3. Memory Eviction

Under cache memory pressure:

- Hot keys can be evicted before TTL expires.
- Stampedes repeat despite long TTLs.
- Monitor eviction reasons, memory footprint, entry sizes, and policies.

## 25. Security and Data Classification

Not every cache is allowed to store every type of data.

| Risk | Mitigation |
| --- | --- |
| Cross-tenant value leak | Tenant-aware keys and authz |
| User permission leak | Scope caches by policy/version; no stale `ALLOW` past revocation |
| Excess PII retention | TTL/erasure/invalidation/backup policies |
| Secrets in cache | Avoid caching unnecessary secrets; encrypt + access controls if required |
| Cross-tenant cached `NOT_FOUND` | Tenant-scoped negative keys |
| Cache keys in logs | Redaction or policy-driven hashing |
| Unencrypted Redis traffic | TLS/auth/network ACLs |
| Poisoned refill values | Validate source/serializer/version |
| Replayed old invalidations | Event version guards/dedup |
| Over-privileged service principal | Least privilege for Redis/NoSQL |

**Cache miss coordination must never erode authorization boundaries.**

## 26. Cache Outages and Cold Starts

### 26.1. Redis Unavailable

If L2 Redis fails:

- L1 may absorb some keys.
- Keys absent from L1 may fall through to NoSQL.
- Never allow unbounded direct fallthrough.
- Use origin semaphores, circuit breakers, and stale policies.
- Return unavailable for data classes forbidding staleness.

### 26.2. Cold Start Across Many Pods

Autoscaling adds 100 pods:

- Every pod starts with an empty L1.
- Pods load top hot keys together.
- Shared L2 cushions origin loads.
- Still, L2 absorbs a burst; monitor hit ratio by pod age and warm with jitter.

### 26.3. Namespace Migration

A release changes key prefix `v3`→`v4`:

- `v4` starts completely cold.
- Every request can miss even while `v3` is full.

Use canaries, rate-limited prewarming, staged rollouts, and schema/freshness-safe dual-reads rather than flipping the entire namespace at once.

### 26.4. Regional Failover

Region B receives A's traffic while NoSQL is replaying/repairing:

- Cache B may be cold.
- Source B may have reduced capacity.
- If a stampede hits, RTO stretches out.

Cache warming belongs inside the **disaster recovery and capacity plan**, not just performance tuning.

## 27. Capacity Math in a 100-Pod System

Suppose:

- 100 pods.
- Each pod serves 2,000 req/s.
- 20% of traffic targets one product key.
- Source read latency is 200 ms.

Hot-key traffic:

\[
100\times2,000\times0.2=40,000\text{ req/s}
\]

If the key drops from cache and every request loads independently over 0.2 seconds:

\[
40,000\times0.2=8,000
\]

Roughly 8,000 concurrent source requests can hit in an ideal uncoordinated model.

### 27.1. Local Singleflight

If each pod loads at most once:

- Around 100 source requests can still fire.
- A major improvement, yet a hot source partition can still feel pressure.

### 27.2. Distributed Refill

If cluster-wide only one owner loads:

- Attempts to shrink source load toward one query.
- Lease expirations/failovers can still cause duplicate loads.
- 40,000 req/s of callers still need waiting, permitted stale, or fast failure.
- Never retain hundreds of thousands of waiters unboundedly.

### 27.3. 50,000 Keys Missing Together

Even one load per key is still 50,000 source loads. You need global/cell origin budgets, jitter, and bounded queueing.

### 27.4. Never Misread Benchmarks

A system with the lowest source QPS that serves expired stale data or leaks tenant data **cannot be called a win**. Measure performance and correctness together.

## 28. Observability

| Metric | Question |
| --- | --- |
| L1/L2 hit ratio | Which tier is missing? |
| Short-window miss rate | Are there 100 ms / 1 s bursts? |
| Distinct missed keys | One hot key or many keys? |
| Origin loads started | How many reads actually reach NoSQL? |
| Coalesced waiters | How many callers shared a flight? |
| In-flight keys | How many loads are active? |
| Waiters per key max/p95 | Are memory/queues strained? |
| Refill lease acquisition failures | Is there lock contention? |
| Lease expired while loading | Are lease timeouts sized right? |
| Source p50/p95/p99 | How is the database affected? |
| Connection pool wait time | Is there pool exhaustion? |
| Cache TTL expiration vs. eviction | Why are entries disappearing? |
| Refresh failures | Are source/loaders erroring? |
| Stale age p95/max | Is policy breached? |
| Negative cache hits | Is penetration happening? |
| Source-version rejected fills | Are stale overwrites blocked? |
| Invalidation lag | How late do events reach the cache? |
| Retry amplification | Is there a retry storm? |
| Circuit breaker state | Is the source protected? |
| User response p99/errors/deadlines | Actual UX/SLOs? |
| Booking/permission anomalies | Is caching breaking invariants? |

### 28.1. Cache Load Amplification

A metric:

\[
A=\frac{\text{Origin load attempts}}{\text{Logical cache miss requests}}
\]

If 10,000 requests miss a key and only one origin load fires: \(A=0.0001\). If 10,000 loads fire: \(A=1\).

Define the window, cache miss type, retries, and multi-tier semantics clearly. Never compare `A` across systems with differing definitions.

### 28.2. High-Cardinality Metrics

Never put raw cache keys, `userId`, or `operationId` into time-series labels. Use:

- Tenant tier / cell / region.
- Key class.
- Waiter histograms.
- Top-N hot keys via sampling or on-demand diagnostics.
- Access-controlled logs/traces for detail.

### 28.3. Hit Ratio Is Not Enough

A system with a 99% hit rate where all misses land inside the same 100 ms window can still suffer a database outage. Watch short-window peaks and load queues.

## 29. Fault Injection for Cache Stampedes

| Scenario | Simulation | Expected outcome |
| --- | --- | --- |
| Hot key expiry | Warm K then expire TTL with 10,000 concurrent callers | Duplicate loads coalesce |
| Mass expiry | Warm 100,000 keys with identical TTL | Jitter flattens peak |
| Redis restart | L2 unavailable | Origin admission holds, no flood |
| Holder crash | Kill process holding lease | Lease expires, new loaders progress |
| Early lease expiry | Pause holder > lease TTL | Old holder never deletes new holder's lock |
| Slow source query | Raise latency from 60 ms to 3 s | Bounded waiters/timeouts |
| Never-ending flight | Hung loader | Watchdog cleans up |
| Stale overwrite race | A reads v7, B updates v8, A SETs v7 | Version fence blocks stale fill |
| Lost invalidation | Drop v8 update event | Lag alert fires, freshness policy holds |
| Read-after-write | Client requires >=v8 | Never returns v7 under strong/session contract |
| Negative cache after create | `NOT_FOUND` then item created | TTL/invalidation prevents hiding long |
| Cache namespace migration | v3→v4 across 100 pods | Gradual warm-up |
| Hot tenant burst | One tenant dominates miss traffic | Other tenants remain protected |
| Permission revoke | Cache still holds `ALLOW` | Privileged action denied properly |
| DB no quorum | Source unavailable | Fail/backoff; never confirm stale booking |
| Redis network partition | Lease replication/failover | Duplicate loaders may run, data stays valid |
| CDC backlog | Invalidation delayed 30 s | Freshness SLO measured/violations detected |
| Retry storm | Synchronized API retries | Jitter/budgets curb amplification |

### 29.1. Correctness Pass/Fail

- Zero cross-tenant data returned.
- Zero bookings confirmed from stale availability.
- Zero `NOT_FOUND` results cached from source timeouts.
- Zero cache writes below known watermark version.
- Zero breaches of hard stale age policies.
- Refresh ability recovers after loader failures.
- Old tokens never delete new lease holders' locks.

### 29.2. Performance Pass/Fail

- Peak origin QPS stays below test threshold.
- Source pool waiters do not grow unboundedly.
- Per-key flight counts match expectations.
- API deadline misses stay under SLO or fail fast cleanly.
- Recovery duration meets target.
- No unexpected retry amplification.

### 29.3. Test Correlated Failure Scenarios

A random 1% miss rate does not represent a cluster-wide cache outage. Test:

- 100 pods starting cold together.
- 10,000 callers hitting one key.
- 100,000 keys expiring simultaneously.
- Losing one region and shifting traffic.
- Source slowing down right when the cache is lost.

## 30. Illustrative Benchmark Specification

~~~~yaml
experiment: cache-stampede-nosql
application:
  javaVersion: 21
  pods: 100
cache:
  l1: caffeine
  l2: redis
source:
  type: nosql
workload:
  logicalRps: 40000
  hotKeySharePercent: 80
  distribution: zipfian
policies:
  - naive_cache_aside
  - local_singleflight
  - distributed_refill_lease
  - stale_while_revalidate
  - ttl_jitter
  - all_with_origin_budget
faults:
  - hot_key_expiry
  - mass_ttl_expiry
  - redis_restart
  - stale_fill_after_invalidation
  - source_slowdown
  - lease_holder_crash
  - deployment_cold_start
measure:
  - origin_attempts_per_second
  - unique_origin_loads_per_key
  - coalesced_waiters
  - lock_contention
  - p50_p95_p99_end_to_end
  - connection_pool_waits
  - stale_age
  - rejected_stale_fills
  - source_error_rate
  - recovery_duration
~~~~

This is an **experiment specification**, not native configuration for Caffeine, Redis, or NoSQL.

### 30.1. Hypothetical Results Table

| Policy | Peak loads on K | p99 during miss spike | Notes |
| --- | ---: | --- | --- |
| Naive cache-aside | 5,000 | Very high / timeouts | Stampede |
| Local singleflight (100 pods) | ~100 | Still waits on source | Does not coalesce across pods |
| Distributed refill lease | ~1–a few | Waiters still need management | Lease/failover |
| SWR | ~1–a few refreshes | Low for stale-allowed data | Staleness |
| TTL jitter | Still bursts on single hot key | Improves mass expiry | Does not replace singleflight |
| Full combination | Bounded | Depends on load/SLO | Must test correctness |

Numbers in this table are **illustrative only**, not actual benchmarks or library guarantees.

## 31. Runbook During an Active Stampede

### Step 1 — Identify

- Did user QPS actually increase?
- When did the cache miss spike start?
- TTL, eviction, invalidation, deployment, or Redis restart?
- One hot key or many keys?
- Are NoSQL p99 and connection pools climbing?
- Is there a nested retry storm?

### Step 2 — Classify

- Single hot key → stampede.
- Mass keys → avalanche.
- Unknown IDs → penetration.
- Slow source → piling waiters.
- Redis outage → origin fallback.
- Version race → stale data corruption.

### Step 3 — Protect the Source

- Enable/tighten origin concurrency limits.
- Rate-limit hot tenants/keys.
- Engage per-shard/cell circuit breakers.
- Dial back background refreshes and prewarming.
- Enable SWR for permitted data.
- Fail fast on strong-read endpoints lacking a fresh source.
- Never expand pool sizes unboundedly.

### Step 4 — Inspect the Coordinator

- Does the `inFlight` map track per-key entries and clean up after failures?
- Are hard timeouts enforced?
- Are waiters bounded?
- Is distributed lease TTL sufficient relative to source p99?
- Does release compare ownership tokens?
- Do losers poll with jitter?
- Is any fallback calling NoSQL directly while bypassing the coordinator?

### Step 5 — Check Freshness

- Does `sourceVersion` flow through the cache envelope?
- Do watermarks/invalidation fences outlive slow loads?
- Is there an A-reads-v7 / B-updates-v8 race?
- Is CDC invalidation lagging?
- Do strong reads bypass or verify versions?
- Are negative caches hiding new keys?

### Step 6 — Recover Gradually

- Prewarm top hot keys under budgets.
- Stagger refreshes and deployments.
- Monitor origin p99 and database health.
- Ramp traffic gradually instead of releasing all waiters at once.
- Confirm stale age stays under hard bounds.
- Keep interactive workloads prioritized.

### Step 7 — Postmortem

- Has origin amplification returned to baseline?
- Have per-tier miss rates and hit ratios recovered?
- Were there any stale overwrites or cross-tenant leaks?
- Are p99 SLOs and error budgets back in bounds?
- Are cache memory and evictions stable?
- Document postmortem findings on TTL, bursts, capacity, invalidation, and retries.

## 32. Common Misconceptions That Cause Bugs

1. **"A long TTL eliminates stampedes."** Evictions and invalidations still occur.
2. **"TTL jitter fixes a single hot key."** It only spreads timestamps; it does not cut concurrent misses on one key.
3. **"Singleflight on one pod means one load cluster-wide."** Each pod has its own map.
4. **"A distributed refill lock is a transaction lock."** Insufficient to protect bookings or payments.
5. **"`SET NX` doesn't need a TTL."** A crashed process locks the key forever.
6. **"A TTL lock allows unconditional `DEL`."** It can delete a newer holder's lease.
7. **"A random lock token is a fencing token."** It lacks monotonic ordering.
8. **"A 5-second lease guarantees loading finishes within 5 seconds."** GC and network pauses happen.
9. **"Redis failover doesn't affect locks."** You must understand the fault model.
10. **"With only one loader, stale data can't enter the cache."** Source update races still exist.
11. **"`DELETE` cache after an update is enough."** An older in-flight loader can refill stale data.
12. **"Comparing versions only against the existing cache value is enough."** `DELETE` can erase the watermark.
13. **"Client timestamps always work as `sourceVersion`."** Clock skew and concurrency break this.
14. **"CDC events arrive immediately after commit."** Lag and reordering occur.
15. **"A cache hit guarantees the latest state."** TTLs and async invalidation can serve stale copies.
16. **"SWR works for all data."** ACLs, balances, and bookings have different invariants.
17. **"Stale-if-error means serving stale until the DB recovers."** Hard age caps must still be enforced.
18. **"HTTP SWR directives automatically configure Caffeine."** Those operate at a different tier.
19. **"A cache miss is a database failure."** Misses are normal; stampedes are load amplification.
20. **"A timeout equals `NOT_FOUND`."** Never negative-cache errors.
21. **"Longer negative TTLs are better."** They can hide newly created items.
22. **"A Bloom filter is always accurate as the dataset changes."** A stale filter can falsely drop new keys.
23. **"One waiter cancelling cancels the shared future."** Other callers still need that load.
24. **"Coalescing removes the memory cost of waiters."** HTTP requests and futures still occupy memory.
25. **"One loader per key means NoSQL is safe."** Many distinct keys missing together still cause an avalanche.
26. **"A global lock makes the system safer."** Head-of-line blocking and wide blast radius.
27. **"Shared cache keys don't need tenant IDs."** Risk of cross-tenant data leakage.
28. **"Caffeine refreshes run on an exact cron schedule."** Refreshes follow library trigger semantics.
29. **"Virtual threads eliminate source overload."** They do not reduce database QPS.
30. **"Running a refresh job on every pod is good proactive refresh."** It creates a scheduled herd.
31. **"Prewarming the entire dataset is always helpful."** It can trigger a self-inflicted source outage.
32. **"Serving stale on source failure is always better than 503."** Sometimes stale breaks business/security rules.
33. **"Coalescing guarantees read-after-write."** Not without version/session guards.
34. **"Cache-aside writes and invalidation form an ACID transaction."** Two systems have partial failure modes.
35. **"Write-behind is safe for payments by default."** No.
36. **"A 99.9% cache hit ratio proves there are no bursts."** Short-window metrics are required.
37. **"When Redis slows down, bypass everything straight to the DB."** Can trigger an avalanche.
38. **"Adding worker threads handles misses faster."** It can overload the source.
39. **"When a waiter times out, it should query the DB itself."** Defeats the coordinator.
40. **"Retrying immediately on source error recovers faster."** Creates a retry storm.
41. **"One global circuit breaker suffices for all shards."** One bad shard can block healthy shards.
42. **"Stale availability is enough to confirm bookings."** Authoritative conditional source writes decide.
43. **"A single version integer resolves multi-leader conflicts."** Concurrent updates can produce the same number.
44. **"Raw cache keys can go into every metric label."** Cardinality and PII hazards.
45. **"Testing only the happy path is enough."** Test crashes, lease expiry, stale fills, cold starts, and partitions.
46. **"Lowering origin QPS means the system is correct."** Correctness, freshness, and security still require verification.

## 33. Exercise: Designing Stampede Protection for a Booking SaaS

A system uses:

- Java 21 + Spring Boot.
- 100 pods.
- Redis L2, Caffeine L1.
- NoSQL source storing Product, Inventory, and Booking.
- Peak 40,000 product reads/s.
- 80% of traffic hits one featured SKU.
- Normal source read is 60 ms; under overload, 500 ms.
- Product TTL is 10 minutes.
- Search index is eventual.
- Each booking slot can be `CONFIRMED` for only one user.
- A region can fail over, and a release can make caches cold.

### Part A — Calculating the Stampede

1. Calculate hot-key RPS.
2. If all requests miss over 500 ms, estimate concurrent source attempts in a simple model.
3. With local singleflight across 100 pods, roughly how low does that drop?
4. Why is an origin concurrency budget still required?
5. How can an hourly hit rate hide this incident?

**Hint:** Hot traffic = 40,000 × 80% = 32,000 req/s; over 0.5 s, roughly 16,000 source load attempts can fire if unbounded.

### Part B — Singleflight

Design:

- Canonical key per tenant/SKU.
- `inFlight` map.
- Shared/dependent futures.
- Cache double-check.
- Bounded source loads.
- Hard timeouts.
- Failed flight cleanup.
- Bounded waiters.
- Metrics for active flights and coalesced callers.

Why does in-process singleflight not protect the whole cluster on its own?

### Part C — Redis Refill Lease

1. Create a per-product lock key.
2. `SET NX PX` with a random token.
3. Double-check the cache after winning.
4. Read the source with a deadline.
5. Populate version-aware.
6. Release via Lua compare-and-delete.
7. Losers serve stale or bounded-poll with jitter.
8. Trace holder A pausing longer than the lease, B acquiring the lease, and A waking up.
9. Why must this lease never be used to confirm a room reservation?

### Part D — SWR

Assume soft TTL is 2 minutes and hard TTL is 5 minutes:

- Request at minute 1?
- Minute 3 when DB is healthy?
- Minute 4 when DB is temporarily failing?
- Minute 6 when DB is still failing?
- When data is an ACL revocation, is stale serving allowed?

### Part E — TTL Jitter

100,000 keys are warmed together with a 600 s TTL:

- What happens without jitter?
- How does 540–660 jitter spread misses?
- If max stale age = 600 s, how should jitter be chosen?
- Why does a hot SKU still need singleflight?

### Part F — Stale Overwrite

Timeline:

- A loads v7 slowly.
- B updates to v8 and invalidates.
- A SETs v7.

1. Why is `DELETE` alone insufficient?
2. Design `sourceVersion`/fencing.
3. How long must the watermark live?
4. If CDC invalidation arrives late, what must strong reads do?
5. With multi-leader concurrent v8 updates, is a single version number sufficient?

### Part G — Negative Caching

A bot queries millions of non-existent keys:

- When is `NOT_FOUND` authoritative?
- How long should the negative TTL be?
- Should 503 be cached as `NOT_FOUND`?
- Can a Bloom filter have false positives?
- Why is a stale Bloom filter dangerous after item creation?
- Should tenant scope be in the key?

### Part H — Booking and Stock

1. Can cached availability be used to confirm?
2. What does a source conditional write protect?
3. How does a refill lease differ from a business transaction?
4. How does `operationId` resolve a post-commit timeout where the ACK is lost?
5. After source commit, how should the cache be invalidated or refreshed?

### Part I — Multi-Tier Failures

1. Redis is down while L1 holds stale within hard age: how should reads behave?
2. If L1 also misses, how do you stop flooding NoSQL?
3. After namespace `v3`→`v4`, how should keys be warmed?
4. What if one large tenant consumes all refill permits?
5. Region B's cold cache receives traffic from A: how does this impact RTO?

### Part J — Fault Injection

Design tests for:

1. Hot key TTL expiration.
2. Mass key expiration.
3. Lease holder crash.
4. Lease expiring while loader is still running.
5. A loading v7 while B updates to v8.
6. Redis failover.
7. NoSQL read timeout.
8. Stalled `CompletableFuture`.
9. Negative cache after item creation.
10. 100 pods cold-starting together.
11. Permission revoked while L1 still holds `ALLOW`.
12. Cache key missing tenant ID.
13. 30 s invalidation lag.
14. Database no-quorum.
15. Caller cancelling while joined to a shared future.

For each scenario, specify expected origin load, waiter behavior, freshness policy, correctness invariant, and pass/fail metrics.

### Part K — Design Critique

A colleague proposes:

> "Just raise TTL to one day and we're done. On a cache miss, let each request query the source; a global lock will stop contention. If a lock expires, just `DEL` it cleanly. When Redis is down, bypass everything to NoSQL. Regardless of data type, serve stale to avoid 503s."

Critique this proposal based on:

- Stampede vs. avalanche.
- Max stale age.
- Per-key coordination.
- Token ownership and lease expiration.
- Source admission / circuit breakers.
- Domain-specific stale policies.
- Cache refill version races.
- Security/booking invariants.
- Recovery benchmarking.

### Suggested Solution

A sound design combines:

- Caffeine L1 with per-JVM loading/coalescing.
- Shared Redis L2.
- Per-key singleflight/leases without treating locks as business authority.
- SWR for catalogs with a hard age cap.
- TTL jitter to dampen mass expirations.
- Negative caching only for authoritative `NOT_FOUND`.
- Per-cell/tenant source load limits, circuit breakers, and retry budgets.
- Source version/generation fences blocking stale fills.
- Conditional NoSQL writes deciding bookings.
- Metrics for origin amplification, p99, waiters, invalidation lag, stale age, and invariants.

## 34. Pre-Production Checklist

1. **Have stampedes, avalanches, and penetration been clearly distinguished?**
2. **Are cache keys canonicalized with proper tenant and auth scope?**
3. **Is per-key local singleflight active?**
4. **Is distributed coordination in place if multiple pods miss a hot key together?**
5. **Do refill leases have TTLs, ownership tokens, and compare-and-delete?**
6. **Can the system tolerate duplicate loaders on lease expiry or failover?**
7. **Are refill locks kept strictly away from business invariants?**
8. **Is there a hard timeout on loading futures?**
9. **Are waiters/queues bounded per key?**
10. **Does caller cancellation avoid aborting shared loads for other callers?**
11. **Does the loader double-check the cache before hitting the source?**
12. **Do source reads enforce timeouts, concurrency budgets, and circuit breakers?**
13. **Do retries use backoff + jitter and an overall deadline?**
14. **Does SWR enforce soft/hard expiration for appropriate data classes?**
15. **Is the hard stale age cap enforced?**
16. **Is stale serving prohibited for ACLs, bookings, and balances where disallowed by contract?**
17. **Does TTL jitter stay within freshness SLOs?**
18. **Is refresh-ahead restricted to hot keys with an origin budget?**
19. **Is negative caching applied only to authoritative `NOT_FOUND`?**
20. **Do negative TTLs match the likelihood of new item creation?**
21. **Do Bloom filters have an update/rebuild strategy?**
22. **Is `sourceVersion` stored in the cache envelope?**
23. **Do cache fills enforce generation/version fences?**
24. **Do watermarks outlive slow stale loaders?**
25. **Does CDC invalidation handle lag, duplicates, and reordering?**
26. **Do strong / read-your-writes APIs bypass the cache or check `minVersion`?**
27. **Do L1 and L2 report separate expiration, memory, and eviction metrics?**
28. **Are there plans for Redis outages, pod cold starts, and regional failovers?**
29. **Are tenants prevented from starving all refill slots?**
30. **Are short-window miss bursts and origin amplification monitored?**
31. **Are stale age, refresh failures, and version-rejected fills monitored?**
32. **Do metrics/logs avoid exposing raw keys/PII or unbounded cardinality?**
33. **Have lease expiration and stale overwrite races been tested?**
34. **Have mass expiration, Redis outage, and DB no-quorum fault injections run?**
35. **Is there a runbook for load shedding and gradual warm-up?**

**Conclusion:** A **cache stampede** occurs when many requests hit a cache miss simultaneously and reload the same value from NoSQL, turning a single expiration into thousands of duplicate queries. The remedy is coordinating per-key refills using **singleflight** in Java and appropriate **refill leases** across instances, paired with **TTL jitter, hard-capped stale-while-revalidate, negative caching, bounded proactive refreshes, admission control, and retry budgets** to curb burst load. Above all, never confuse a distributed refill lock with business write authority: bookings, inventory, balances, and ACLs still demand source authority and dedicated consistency rules. **Even a single loader can write stale data back into the cache after invalidation**, so data sources need `sourceVersion`/generation fences and controlled cache writes. Measure success using **origin load amplification, waiter counts, p99, stale age, invalidation lag, version correctness, and business invariants**—not merely average cache hit ratio.
