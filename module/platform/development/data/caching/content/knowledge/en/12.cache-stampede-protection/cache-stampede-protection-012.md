# Designing Backoff Retries and Avoiding Load Amplification

## 1. When Retries Turn a Cache Miss into a System-Wide Outage

In the **Stampede Protection** chapter of the **DATA_CACHING** module, the job goes beyond cutting database reads on cache hits. When a hot key hits its TTL, Redis errors out, or the data source times out, **retry** mechanisms themselves can amplify work far beyond original traffic.

Suppose 1,000 requests simultaneously read product `P123`. Redis lacks the key; every request calls the database. The database slows down and all 1,000 initial calls time out. If each request immediately retries three more times, up to **4,000 source calls** can occur within a tiny window. The DB clogs further, requests keep timing out, and layers keep retrying: that is a **retry storm**.

The desired outcome of DATA_CACHING is **reducing latency and data source load while controlling correctness, freshness, and capacity**. A good retry design must prevent cache stampedes, account for cache keys, TTLs, eviction, invalidation, Caffeine, Redis, and Spring Cache, and neither stall callers indefinitely nor serve stale data past business agreements.

After this lesson, you will:

1. Distinguish **source retries**, **cache rechecks**, **lock acquisition retries**, and **background refresh retries**.
2. Calculate potential **attempt amplification** when multiple layers retry independently.
3. Design **exponential backoff, full/equal jitter, caps**, max attempts, and total deadlines.
4. Classify retryable errors, handle `Retry-After`, and protect writes with side effects.
5. Combine **retry budgets, single-flight, bulkheads, circuit breakers**, and valid fallbacks.
6. Test worst-case loads and measure p95/p99, DB QPS, Redis QPS, and version drift.

## 2. Four Retry Behaviors Require Distinct Contracts

| Behavior | Purpose | Load Amplified on Tight Looping | Necessary Bounds |
| --- | --- | --- | --- |
| **Source retry** | Retry database/API after transient error | Directly spikes source load, connections, and I/O | Max attempts, timeout, deadline, retry budget |
| **Cache recheck** | Wait for another loader by re-reading Redis/Caffeine | Spikes cache QPS and resource-holding waiters | Backoff, jitter, max rechecks, wait deadline |
| **Lock acquisition retry** | Wait to load the same cache key | Spikes lock-store QPS and contention | Owner token/lease, deadline, backoff, waiter cap |
| **Background refresh retry** | Fetch fresh snapshot after refresh failure | Background storm crowding out user requests | Refresh budget, concurrency, cooldown, TTL/hard deadline |

**Failing to acquire a lock does not mean the database is broken.** When pod B misses a lease because pod A is already loading the same key, B should **wait and recheck the cache**, not turn a lock miss into three database queries.

**A cache miss does not mean Redis is unavailable.** A `GET` returning “no key” differs from a Redis timeout. Treating a Redis outage like a cache miss and letting every pod hit the DB directly can crash the source even when data still lives in some instances' caches.

### Protected Read-Path Diagram

~~~mermaid
flowchart TD
    A["Request reads K"] --> B{"Valid snapshot in cache?"}
    B -->|Yes| H["Return cache hit"]
    B -->|No| C{"Coordinated loader active?"}
    C -->|Yes| W["Wait/recheck with deadline and jitter"]
    C -->|No| L["Try load right or single-flight"]
    L --> D{"Permitted to load?"}
    D -->|No| W
    D -->|Yes| F["Double-check cache, then call source"]
    F --> G{"Source succeeded?"}
    G -->|Yes| P["Publish with freshness/revision check"]
    P --> H
    G -->|Error| R{"Transient + budget/deadline left?"}
    R -->|Yes| J["Backoff + jitter, conditional retry"]
    J --> F
    R -->|No| E["Fallback/error per contract"]
    W --> T{"Valid copy in cache?"}
    T -->|Yes| H
    T -->|Not yet, budget left| W
    T -->|Out of budget| E
~~~

This is a **logical** diagram, omitting lock-release and revision-update steps. In real code, retries on the source branch must cap both **attempts and concurrency**; the waiter branch must never poll unboundedly.

## 3. Calculating Load Amplification, Not Just Request Counts

### 3.1. One Retry Layer

Let `N` be original requests reaching the source and `r` be allowed **extra** retries. If every request exhausts all attempts, the upper bound on source calls is:

\[
A_{\max}=N(1+r)
\]

For example, `N=500`, `r=3`:

\[
A_{\max}=500\times4=2{,}000\text{ source attempts}
\]

This is a **worst-case count**, not a guaranteed outcome. Real requests may succeed early, hit deadlines, or be denied by retry budgets.

### 3.2. Independent Retry Layers Multiply Together

Suppose the gateway allows **2 total attempts**, service A allows **3 total attempts**, and service B allows **4 total attempts** to the DB:

\[
A_{\max\text{ per original request}}=2\times3\times4=24
\]

| Configuration | Illustrative Max Source Attempts |
| --- | ---: |
| No layer retries | 1 |
| Only B retries (4 total attempts) | 4 |
| A and B retry | 12 |
| Gateway + A + B retry | 24 |

When multiple layers use `@Retryable`, HTTP client retries, or driver auto-retries, **you cannot estimate totals from a single annotation**. Trace the entire call chain and distinguish `maxRetries` from `maxAttempts`: “retry 3 times” usually means **4 total attempts including the initial try**.

### 3.3. Waiting Work Is Also Load

By Little's Law in steady state, under suitable assumptions:

\[
L=\lambda W
\]

At `\lambda=200` requests/second and `W=0.5` seconds residence time, roughly **100 concurrent requests** are active. If retries/backoff stretch `W` to 2 seconds at the same arrival rate, roughly **400 concurrent requests** hold resources. Even if DB attempts drop, parking thousands of sleeping requests on thread pools can still breach SLOs.

Always manage **attempt counts, deadlines, active loaders, and waiter queues** together.

## 4. Why Immediate and Fixed-Delay Retries Trigger Load Surges

### 4.1. Immediate Retries

~~~text
t=0ms:   500 requests time out
t=1ms:   500 requests attempt retry 1
t=2ms:   500 requests attempt retry 2
t=3ms:   500 requests attempt retry 3
~~~

If the source just overloaded, a few milliseconds is rarely enough to recover; immediate retries just keep burning connections and CPU.

### 4.2. Fixed Delays

~~~text
500 clients fail together, each sleeps 100ms:
t=100ms: 500 concurrent requests
t=200ms: 500 concurrent requests
t=300ms: 500 concurrent requests
~~~

Delaying reduces **average** rate without breaking timing synchronization. The whole fleet keeps hammering the door in lockstep.

### 4.3. Exponential Backoff Without Jitter

With `base=100ms`, waits grow 100, 200, 400, 800 ms. Clients starting together still synchronize at 100, 300, 700, 1500 ms. **Jitter** spreads clients apart; it does not reduce **total attempt counts** on its own.

## 5. Exponential Backoff and Three Ways to Add Jitter

Let `b` be base delay, `c` be cap, and `k` be zero-based retry index:

\[
B_k=\min(c,\;b\cdot2^k)
\]

Example `b=100ms`, `c=1600ms`:

| Retry # | Unjittered Delay |
| ---: | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 1,600 ms, capped |

### 5.1. Full Jitter

\[
D_k\sim\operatorname{Uniform}(0,B_k)
\]

Each client independently picks a delay in `[0,B_k]`. Full jitter strongly disperses retries, especially when the whole cluster fails together.

### 5.2. Equal Jitter

\[
D_k=\frac{B_k}{2}+\operatorname{Uniform}(0,\frac{B_k}{2})
\]

With `B_k=400ms`, delays span **200–400 ms**. Compared to full jitter, this avoids near-zero waits while dispersing slightly less.

### 5.3. Decorrelated Jitter

A variant:

~~~text
nextDelay = min(cap, randomBetween(base, previousDelay * 3))
~~~

Delays depend on the previous wait, forming hard-to-synchronize sequences. Guard against bounds and overflow. No single jitter mode always wins; choose by measuring distributions, tail latency, concurrency, and dependency recovery.

### 5.4. Visual Comparison

~~~text
Without jitter:
Client A: 100ms -- 300ms -- 700ms -- 1500ms
Client B: 100ms -- 300ms -- 700ms -- 1500ms
Client C: 100ms -- 300ms -- 700ms -- 1500ms

With jitter (illustrative, not a fixed schedule):
Client A:  41ms -- 174ms -- 410ms -- 975ms
Client B:  88ms -- 256ms -- 532ms -- 1192ms
Client C:  16ms -- 131ms -- 298ms -- 1007ms
~~~

**Never use jitter as a substitute for max attempts.** If 10,000 clients retry four times each, total extra load can still reach **40,000 retries**, merely spread over time. Capping total load requires retry budgets and concurrency controls.

## 6. Classifying Errors Before Retrying

| Outcome | Suggested Handling | Why |
| --- | --- | --- |
| HTTP `429` | Bounded retry possible, honoring `Retry-After` | Server signals rate limit |
| HTTP `503` | Backoff/retry if transient | Source may be overloaded or in maintenance |
| HTTP `502/504` or network timeout | Retry only when outcome/idempotency permits | Server may have processed it and lost response |
| HTTP `500` | Classify per API contract | Not every 500 disappears on retry |
| HTTP `400` | Never retry same payload | Invalid request payload or preconditions |
| HTTP `401/403` | Usually stop, handle auth | Retrying with bad credentials is futile |
| Trustworthy HTTP `404` | Usually stop or short negative cache | Truly absent; distinguish replica/indexing lag |
| DB deadlock/serialization conflict | Bounded retry of **entire transaction** | Must start fresh transaction and protect side effects |
| Unique constraint/business conflict | Usually do not retry same command | Business state won't fix itself via retries |
| Redis GET miss | Not an error needing source retries | Route through loader coordination |
| Redis GET timeout | Cache unavailable, quota-bounded fallback | Treating as miss and hitting DB unboundedly spikes load |
| Failed to acquire Redis lock | Bounded wait/recheck | Another loader is running; avoid extra DB load |

### 6.1. `Retry-After` and Deadlines

HTTP `Retry-After` may be **seconds** or an **HTTP-date**. If a server requests waiting 60 seconds while the request deadline has 400 ms left, never sleep 60 seconds holding a thread, and never retry early to bypass throttling. Terminate cleanly or offload to an async job with its own budget when business permits.

Never treat client timestamps as idempotency proof. A `POST` order creation may have **committed** despite a client timeout; retrying without a durable idempotency key creates duplicate orders.

## 7. Overall Deadlines Matter More Than Per-Attempt Timeouts

A request with an 800 ms SLO cannot set “2-second per-attempt timeout, 3 retries” and expect to hit its SLO.

~~~text
Request deadline: 900 ms from API entry
  80 ms: validate / authorization
  70 ms: cache lookup + coordination
 650 ms: source load + retries + backoff
 100 ms: response & margin
~~~

These are **allocation examples** that must be measured in real systems. Propagate deadlines downstream using **remaining time**, rather than letting every tier start a fresh timeout equal to the entire initial budget.

### Pre-Attempt Check Rule

~~~text
remaining = deadline - monotonicNow()
if remaining <= minimumUsefulTime:
    stop

delay = jitteredBackoff(retryIndex)
if delay + minimumAttemptTime > remaining:
    stop

sleep(delay)                  # or async schedule
attemptTimeout = min(perAttemptTimeout, deadline - monotonicNow())
if attemptTimeout <= 0:
    stop
callSource(timeout=attemptTimeout)
~~~

Use `System.nanoTime()` or a suitable monotonic clock for **durations**; wall clocks can jump. Never call `Thread.sleep` on a reactive event loop. Avoid blocking threads during long waits when futures/conditions/schedulers work.

### Avoid Retries at Every Layer

A practical rule is **assigning one layer to own retry policy for a dependency**. For instance, the catalog service knows source QPS, cache keys, request deadlines, and stale eligibility; it owns source retries, while gateways and Redis drivers should not layer extra unbudgeted retries underneath.

## 8. Retry Budgets and Concurrent Loader Limits

`maxAttempts=3` caps only **a single request**. When 50,000 requests fail simultaneously, tens of thousands of retries can still fire. Enforce **dependency/cluster-level budgets**.

### 8.1. Ratio-Based or Token-Bucket Retry Budgets

Illustrative example for a DB dependency:

~~~text
Original read target: 400 attempts/s
Retry budget refill:  20 tokens/s
Burst retry capacity: 40 tokens

Each extra retry costs 1 token.
Out of tokens -> skip retry, take bounded fallback/error.
~~~

These are **lesson assumptions**, not production recommendations. Bound both retries relative to originals and an absolute ceiling matching source capacity.

**Watch scope:** 10 pods each refilling 20 tokens/second can generate **200 retries/second**, not 20 cluster-wide. To enforce cluster budgets, use an appropriate coordinator or divide quotas across pods/shards.

### 8.2. Bulkheads and Bounded Queues

If each pod allows 12 concurrent source loaders across 10 pods, up to **120 concurrent source calls** can run, excluding other services and background jobs. The DB may not survive that.

Bulkheads/semaphores cap **active source calls**. When full, requests must not queue indefinitely. Enforce queue capacity, wait timeouts, rate limits, and fast-fail or fallback policies.

### 8.3. Circuit Breakers Do Not Replace Retry Budgets

Breakers stop calls to a heavily failing dependency. When a breaker is open, **never retry via an alternate path to the same dependency**. During half-open recovery, allow only controlled probes; letting the entire cluster fire thousands of probes repeats the outage.

Exact ordering of timeouts, retries, bulkheads, and circuit breakers depends on the framework; check whether the breaker counts **each attempt** or **one logical operation**, and never let hidden retry wrappers multiply source calls.

## 9. Use Single-Flight Before Thinking About Retries

**Single-flight / load coalescing** merges concurrent same-key requests into one loader within a managed scope. This is often the highest-leverage way to cut load on a hot key.

~~~text
800 concurrent requests miss cache together
Without coalescing: up to 800 initial DB loads
Single-flight in 8 pods: at most ~8 initial loaders
Cluster-wide coalescing at L2 miss: potentially even fewer
~~~

This is idealized and depends on arrival timing, key existence, and loader/lock mechanics. Crucially, **prevent duplicate initial calls** before worrying about retrying them.

### 9.1. Caffeine Local Single-Flight

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build(key -> source.loadSnapshot(key));

ProductSnapshot result = cache.get(productKey);
~~~

`ProductKey`, `ProductSnapshot`, and `source` are application-defined. Caffeine coordinates computation for the same key within **one instance**; other JVMs do not share loaders automatically.

### 9.2. Spring Cache and the Limits of `sync = true`

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return source.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` asks the provider to coordinate same-key loads if supported. It **does not create a distributed lock across all Spring Boot pods**. Verify `CacheManager` semantics, provider behavior, Spring proxy paths, and framework version; intra-bean self-invocation normally skips the cache interceptor.

### 9.3. Single-Flight Does Not Protect Against Stale Data

A loader reading revision 10 may still be running when a writer commits revision 11 and evicts the key. After invalidation, the old loader can still put revision 10. Single-flight cuts duplicate loads yet **does not eliminate read–invalidate–put races**. Check revisions/freshness at publish or enforce explicit stale policies.

## 10. On Redis Miss: Lock Losers Must Never Create Extra DB Load

A common multi-pod hierarchy:

~~~text
Client → Caffeine L1 (per JVM)
       → Redis L2 (shared)
       → PostgreSQL (source of truth)
~~~

When Redis L2 lacks a key, a **per-key lease** can coordinate load ownership. This is a **duplicate-work reduction** technique, not a source data transaction mechanism:

~~~text
Data key:
  catalog:v4:tenant:42:product:P123

Lock key:
  lock:cache-load:v1:tenant:42:product:P123

Winner:
  acquire → double-check cache → load source with timeout
  → publish if version valid → release as verified owner

Loser:
  wait within deadline and recheck cache with jitter
  → receive valid copy or defined fallback/error
~~~

### 10.1. Acquiring and Releasing with Verified Ownership

Set the Redis lease atomically:

~~~redis
SET lock:cache-load:v1:tenant:42:product:P123 "unique-owner-token" NX PX 3000
~~~

`NX` acquires only if absent; `PX` sets a 3,000 ms lease. Generate a distinct owner token for **every acquisition**. Never split into `GET` → `SET` → `EXPIRE` across three commands, which races and can leave immortal keys on crashes.

On release, never run a blind `DEL lockKey`; the lease may have expired and a new pod may hold the lock. Use Lua compare-and-delete:

~~~lua
-- KEYS[1] = lock key, ARGV[1] = token from acquire
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Check and deletion run atomically on that Redis instance. This protects only against **deleting the current owner's lock**; it does not stop an old loader waking up after lease expiry and writing an old snapshot. When correctness demands it, the target resource must verify revision/fencing on publish.

### 10.2. Do Not Mistake a Redis Lease for Failover Safety

Async Redis replication can promote a replica that never received a lock already acknowledged by the old primary, leaving both A and B believing they hold the lease. For caching display data, leases work as a **bounded-risk load optimization**; for money, inventory, and permissions, rely on authoritative transactions/versions/consistency instead of leases alone.

### 10.3. Why Polling the Lock Key Too Frequently Also Causes Stampedes

Suppose 1,000 concurrent losers each recheck Redis **10 times/second** for one second. Waiting alone generates ~**10,000 Redis reads**, plus initial lookups. Apply:

- Coalesce same-key waiters **inside each pod** via futures/conditions where possible.
- Enforce a wait **deadline** and max recheck count.
- Use backoff with jitter to stagger checks.
- Read the **data cache** to see if a valid copy appeared, not just the lock key.
- When waiting times out, **never fall back unboundedly to the DB**.

## 11. Java Example: Loser Rechecking Cache with Deadline, Cap, and Full Jitter

This snippet illustrates a **blocking waiter** for servlet/request threads with bounded waiting. It **never retries the database**, only polling the cache being populated by another loader. In reactive/event-loop systems, replace `sleep` with async schedulers/signals so event loops never block.

~~~java
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

final class BoundedCacheWaiter {
    static <T> Optional<T> await(
        Supplier<Optional<T>> readValidCache,
        Duration waitBudget,
        long baseDelayMs,
        long capDelayMs,
        int maxRechecks
    ) throws InterruptedException {
        if (waitBudget.isZero() || waitBudget.isNegative()
                || waitBudget.compareTo(Duration.ofSeconds(10)) > 0
                || baseDelayMs <= 0 || capDelayMs < baseDelayMs
                || capDelayMs > 10_000 || maxRechecks < 0) {
            throw new IllegalArgumentException("Invalid wait policy");
        }

        long deadline = System.nanoTime() + waitBudget.toNanos();
        Optional<T> value = readValidCache.get(); // needs own I/O timeout
        if (value.isPresent()) return value;

        long backoffMs = baseDelayMs;
        for (int i = 0; i < maxRechecks; i++) {
            long remainingNs = deadline - System.nanoTime();
            if (remainingNs <= 0) break;

            // Full jitter in [1, upperMs] to avoid busy spinning.
            long upperMs = Math.min(capDelayMs, backoffMs);
            long jitterMs = ThreadLocalRandom.current()
                .nextLong(1, upperMs + 1);

            TimeUnit.NANOSECONDS.sleep(
                Math.min(remainingNs, TimeUnit.MILLISECONDS.toNanos(jitterMs))
            );
            if (System.nanoTime() >= deadline) break;

            value = readValidCache.get();
            if (value.isPresent()) return value;

            // Saturating doubling: prevent overflow.
            if (backoffMs >= capDelayMs / 2) {
                backoffMs = capDelayMs;
            } else {
                backoffMs *= 2;
            }
        }
        return Optional.empty();
    }
}
~~~

**Assumptions and limits of this example:**

- Input checks bound `waitBudget` and `capDelayMs` to keep time/jitter math small and overflow-safe for ordinary settings.
- `readValidCache.get()` can still hang on a Redis timeout. Enforce an **I/O timeout shorter than remaining deadline** or use deadline-cancelled async APIs; this snippet does not enforce timeouts on the supplier itself.
- If Redis throws an exception, callers must treat it as **cache unavailable** rather than `Optional.empty()`.
- Sleeping threads still occupy memory/threads. With thousands of waiters, prefer per-key futures, bounded queues, or async notifications.
- On `InterruptedException`, honor cancellation rather than swallowing the interrupt and polling on.
- `Optional.empty()` means **waiting yielded no result within budget**; it never authorizes callers to fire unbounded DB calls.

This is instructional input-validated code, not a complete retry framework. Production code needs integration with request deadlines, cancellation, circuit breakers, metrics, and fallback policies.

## 12. Source Retries: Every Attempt Must Pass the Same Limits

For the loader winning ownership, separate **retry decision policy** from SQL/HTTP logic. Protocol:

~~~text
loadWithBudget(key, deadline):
    check circuit breaker
    acquire bulkhead/source concurrency slot
    call source with timeout capped by remaining deadline
    if success -> validate snapshot, version, publish
    if failure:
        classify transient + idempotency
        if permanent -> stop
        if request deadline exhausted -> stop
        if max attempts reached -> stop
        if no retry token -> stop
        compute backoff+jitter, verify remaining time -> schedule next attempt
    finally -> release right resources and owner token
~~~

### 12.1. Every Attempt Must Be Measured

A common blind spot is measuring `loadWithBudget()` once per logical operation while ignoring 4 real DB calls inside. Separate metrics:

~~~text
logical_load_operations_total = 1
source_attempts_total = 4
source_retries_total = 3
logical_load_failed_total = 1
~~~

Here **attempt amplification** is 4, even though the app handled **one** logical request. Counting only HTTP requests or cache misses underestimates source load.

### 12.2. DB Transaction Retries Need Fresh Transactions

When retrying serialization conflicts/deadlocks, start a **fresh transaction** to re-read and recompute from valid state rather than blindly rewriting variables computed from an old snapshot. For writes with uncertain outcomes, require **durable idempotency keys/transaction IDs** rather than treating cache hits as proof a transaction never ran.

## 13. TTL Jitter, Refresh-Ahead, and Stale Fallbacks

### 13.1. TTL Jitter Addresses a Different Cause Than Retry Jitter

If 10,000 keys warm at deploy with identical 120-second TTLs, they expire together causing **synchronized misses**. Spread expirations:

~~~text
Hard freshness budget: 120s
jitter: random integer in [0,20]s
effectiveTTL = 120s - jitter
Actual TTL range: 100..120s
~~~

If 120 seconds is a **hard freshness limit**, adding +20 seconds **violates business rules**. TTL jitter disperses **multi-key expirations**; retry jitter disperses **post-error retries**. They complement without replacing each other.

### 13.2. Refresh-Ahead Can Also Trigger Load Storms

A job refreshing 50,000 keys at minute 00 every hour can saturate the DB even with zero API traffic. Batch/shard jobs, cap concurrent refreshes, randomize schedules, and enforce a **separate background retry budget** so background work never starves user requests.

In Caffeine, `refreshAfterWrite` means **eligible for refresh on access** within its loader mechanics; never assume it acts as a cron refreshing every cached key automatically.

### 13.3. Stale-While-Revalidate Helps Yet Requires a Hard Deadline

For display data tolerating brief staleness:

1. Return old snapshots **only within a business-approved stale window**.
2. A single loader refreshes in the background with deadlines, backoff/jitter, and budgets.
3. Once the hard freshness deadline passes, stop serving old snapshots as if fresh.
4. If the source keeps failing, return errors or approved fallbacks per contract without resetting data age.

Never set a 30-second TTL on Redis, load a 29-second-old snapshot into Caffeine, and grant a **fresh 30-second TTL** when the total freshness budget is 30 seconds. Propagate reliable `sourceReadAt`/`freshUntil` or revisions to bound age across tiers.

**Never use stale fallbacks** on permission checks, balances, checkout prices, or inventory decisions if business rules forbid staleness. Retries improve transient availability, yet must never turn wrong data into “successful” responses.

### 13.4. Negative Caching and Source Errors

A confirmed `NotFound` may be negative-cached with a short TTL, proper key scope, and invalidation. However, `timeout`, HTTP 503, exhausted pools, or unavailable Redis **do not mean non-existent**. Caching a transient error as “product missing” extends an outage past the source's recovery.

## 14. How Defenses Interact: Breaking the Amplification Loop

~~~mermaid
sequenceDiagram
    participant C as 1000 clients
    participant A as API pods
    participant R as Redis
    participant D as Database
    C->>A: 1000 requests for product K
    A->>R: GET K -> miss
    Note over A: No single-flight: 1000 loaders
    A->>D: Up to 1000 initial attempts
    D-->>A: Timeouts from overload
    Note over A: Immediate 3x retries
    A->>D: Up to 3000 more attempts
    Note over D: Queues lengthen, recovery slows
~~~

**Defense layers aligned by cause:**

| Before... | Required Control | Never Do |
| --- | --- | --- |
| Loading source after cache miss | Single-flight / per-key coordination | Let every waiter spawn a loader |
| Calling dependency | Timeouts + bulkheads + rate limits | Send extra attempts when pools are full |
| Retrying after error | Error classification + idempotency | Retry 400s or ambiguous-commit POSTs |
| Waiting for next attempt | Backoff + jitter + remaining deadline | Synchronized fixed sleeps or waiting past SLO |
| Sending a new retry | Token from retry budget | Uncoordinated per-pod quotas multiplying cluster budgets |
| When dependency fails broadly | Circuit breakers + bounded half-open probes | Let all requests probe the source |
| When loader fails to finish | Lock leases, recovery, wait deadlines | Delete others' locks or poll forever |
| Returning fallbacks | Freshness/authorization policies | Serve stale snapshots past hard budgets |

Configured mechanisms applied **in the wrong order** can backfire: e.g., a retry wrapper outside a circuit breaker keeps firing unneeded requests, or a retry loop with 2-second per-attempt timeouts stretches requests to 10 seconds. Verify total source calls empirically.

## 15. Four Design Scenarios with Different Trade-Offs

### Scenario A: Catalog Hot Key and Temporary DB Slowdown

**Input:** 15 pods, 900 concurrent misses on one key, DB load p99 200 ms, display descriptions tolerate brief staleness.

**Design direction:** Caffeine coalesces per pod, Redis shares L2, and Redis miss uses per-key loader coordination if payoff exceeds overhead. Losers perform bounded jittered waits/rechecks. Source retries apply only to safe transients with max attempts and budgets; serve stale inside grace window if contracted. Monitor loader concurrency and real source calls.

### Scenario B: Redis Outage, All Instances Fall Back to Database

**Input:** Redis GET times out for 2 seconds; service mistakes it for cache misses.

**Design direction:** Separate `cacheUnavailable` from `keyMissing`; trip Redis circuit breakers on sustained errors, cap **DB fallback concurrency**, and return `503` or approved fallbacks for excess load. Jitter Redis retries while accounting for client auto-retries; avoid multi-layer attempt multiplication.

### Scenario C: Transactional Command, Response Times Out After Commit

**Input:** Client receives no response after placing an order.

**Design direction:** Attach a durable idempotency key inside the appropriate transaction/ledger. On unknown outcome, query state by ID rather than re-sending non-idempotent commands. Cache and Redis leases optimize performance; they never prove transaction commit status.

### Scenario D: Refreshing Thousands of Keys on Deployment

**Input:** 50,000 keys refresh at once; source starts returning 429/503.

**Design direction:** Batch refreshes, randomize schedules, prioritize by reuse demand, and enforce a dedicated background budget and max concurrency. Honor `Retry-After`, throttle back under source load, and prevent refreshes from starving user-request connections.

## 16. Measuring Baseline Load, Amplified Load, and Recovery Lag

| Metric | Operational Meaning |
| --- | --- |
| `original_requests_total` | Total user requests for load normalization |
| `logical_source_operations_total` | Logical source operations needed, before retries |
| `source_attempts_total` | Actual calls hitting DB/API; measures amplification |
| `source_retries_total` | Extra attempts generated by retries |
| Retry tokens consumed/denied | Is the budget stopping retry storms? |
| Source inflight, queue depth, rejections | Are bulkheads and queues holding limits? |
| Retry delay distribution p50/p95/p99 | Is backoff/jitter synchronizing or stalling too long? |
| Single-flight waiters and duplicate loads | How much work was coalesced? |
| Lock wait time, lease expiry, owner release failures | Is coordination adding contention? |
| Redis GET QPS, L1/L2 hits/misses | Is polling overloading Redis even as DB QPS drops? |
| DB QPS/CPU/connection utilization | Was the source protected during outages/expirations? |
| API p95/p99, timeout/error rates | Are retries inflating user latency? |
| Circuit breaker open/half-open probes | Are retries blocked when the source breaks? |
| Revision mismatches, data age, stale responses | Did load shedding preserve freshness/correctness? |
| Cache evictions, memory, GC pauses, TTL expirations | Where did bulk miss waves originate? |

**Never treat falling retry counts as sole proof of success.** Retries may drop simply because all requests fail immediately. Inspect success rates, latency, source load, and data freshness together.

### 16.1. Three-Zone Dashboard

1. **Ingress/cache:** RPS, L1/L2 hits/misses, p95/p99 latency, request timeouts.
2. **Coordination/retry:** loader inflight, single-flight dedupe, attempt ratios, retry token denials, wait p99, Redis lock errors.
3. **Source/freshness:** DB QPS/CPU/connections, Redis QPS/memory, event/invalidation lag, data age, and revision mismatches.

Never use individual `productId`, user ID, or full cache keys as metric labels: cardinality and leak risks are severe. Use cache region, dependency, API route, shard, and tier; sample and access-control detailed traces/logs.

## 17. Testing Under Load and Deliberate Fault Injection

### Test 1 — Simultaneous Cache Misses

~~~text
Given:
  10 pods, 1 hot key K missing from Redis.
  1,000 requests arrive nearly simultaneously.
  DB load takes 150ms.
When:
  Fire all requests at the API.
Then:
  Source receives far fewer loaders than requests.
  Losers do not spawn 1,000 DB queries.
  Redis polling rate, wait times, p99, and load concurrency stay within budget.
~~~

### Test 2 — Source Failure and Recovery

~~~text
t=0s: DB times out on every attempt.
t=2s: DB begins recovering gradually.
t=5s: DB operates stably.

Measure per second:
  source attempts, retry token denials, inflight loads
  DB QPS, error rate, API p99, breaker transitions
  time until all services stabilize
~~~

If delays have jitter yet source attempts still surge, the system likely lacks **budgets or concurrency caps**. If attempts drop while requests fail en masse, review cache availability, grace policies, and capacity.

### Test 3 — Nested Retries

Give gateway, service A, and service B 2, 3, and 4 total attempts respectively. Verify empirically that up to **24 source attempts** can fire per request. Then move source retries to one owning layer while others propagate deadlines/budgets; compare success rates, tail latency, and load.

### Test 4 — Winner Crashes, Waiters Recover

1. Pod A acquires the load lease and crashes before publishing.
2. Losers recheck cache with jittered backoff and deadlines.
3. Lease expires; pod B acquires and loads per policy.
4. Confirm zero infinite wait loops or unbounded DB fallbacks.
5. A wakes late and attempts to publish a stale snapshot: revision/fencing blocks it if contract forbids stale.

### Test 5 — Transactional Data Must Never Be Retried Blindly

Client `POST` creates an order; server commits yet response times out. Retry with the same idempotency key and confirm no duplicate order. Retry with a distinct idempotency key per policy to prove API contract boundaries. Cache misses and Redis locks never ensure transaction idempotency.

## 18. Practice Exercise: Designing Anti-Amplification Policy for Spring Boot

Assumed system:

- **12 Spring Boot pods**, each with **Caffeine L1**, sharing **Redis L2** and PostgreSQL as source of truth.
- Normal traffic 600 requests/second; 150 hot keys drive 75% of reads.
- Snapshot load takes p50 20 ms, p99 180 ms; database capacity is known to operations.
- A deployment expires 5,000 keys nearly together; Redis/network suffers a 2-second intermittent glitch.
- Product descriptions tolerate stale serving within a specific budget; **order-confirmation prices must be accurate at transaction time**.

### Task A — Define Policy

Complete the design table without reusing one generic configuration for every operation.

| Operation | Max Attempts | Backoff/Jitter | Deadline | Global Budget / Bulkhead | When Budget Exhausted |
| --- | --- | --- | --- | --- | --- |
| Redis GET on network error | Per client contract | Conditional | Per request | Cache I/O quota | DB-quota fallback or error |
| Waiting for key K's loader | Finite rechecks | Full jitter, capped | Bounded wait | Per-key future/waiter | Valid copy or error |
| Source DB load | Safe transients only | Exponential + jitter | Under request deadline | Retry tokens + max inflight | Fail or approved stale |
| Background refresh | Separate retry policy | Random schedule/cooldown | Job deadline | Background batch/quota | Retry later or alert |
| Create order | Per idempotency contract | Outcome-dependent | Transaction budget | DB/queue quota | Query status, never blind resend |

### Task B — Compute Load and Explain Outcomes

1. If 800 original requests reach the database, each allowed **3 extra retries**, what is the maximum number of source attempts?
2. With three tiers allowing 2, 3, and 4 total attempts, how many leaf attempts can one request generate?
3. Why does jitter not lower either of those two counts?
4. If each pod has a 20 tokens/second retry budget across 12 pods, is the cluster budget truly 20 tokens/second?

### Task C — Add Single-Flight and Bounded Waiters

1. Coalesce same-key loads in Caffeine per pod; measure remaining loaders across 12 pods.
2. On Redis miss, test a per-key lease if benefits exceed overhead; losers only recheck cache within deadline without hitting DB.
3. Test an old owner releasing after lease expiry: compare-token-and-delete must never remove the new owner's lock.
4. Verify revisions/source deadlines before publish to prevent stale reloads after invalidation.

### Task D — Fault Injection and Evaluation

Inject DB timeouts, Redis outages, open breakers, winner crashes, 5,000 simultaneous TTL expirations, a pod GC pause, and a client `POST` timeout post-commit. Measure **attempts/second, source inflight, retry token consumption, Redis polling QPS, API p99, DB QPS, cache hits/misses, and stale reads**.

### Self-Check Questions

1. Why do fixed delays keep requests retrying in lockstep?
2. How does full jitter differ in effect from unjittered exponential backoff?
3. Does “3 extra retries” mean at most 3 or 4 total attempts?
4. Why can independent retry layers multiply source calls?
5. Is `maxAttempts` enough to stop cluster-wide retry storms? Why add retry budgets?
6. When failing to acquire a key's load lock, should a caller recheck Redis or query the database directly?
7. Why can polling Redis every 10 ms still cause overload?
8. When `Retry-After` exceeds the request deadline, what should the client/caller do?
9. Does Spring Cache `sync=true` coalesce loads across 12 pods automatically?
10. Do single-flight and Redis leases automatically prevent stale snapshots from publishing after invalidation?
11. Why must HTTP 400, 429, and timeouts never share the same retry policy?
12. Why does retrying an order-creation POST require a durable idempotency key?
13. How do TTL jitter and retry jitter act on two different phenomena?
14. Which dashboards prove source load dropped while data freshness remained intact?

**Completion criteria:** you select retryable errors carefully, use **exponential backoff + jitter** to space and disperse attempts, enforce **max attempts + deadlines + retry budgets + concurrency limits** to avoid amplification, and prevent cache-stampede losers from hitting the database. You measure real source attempts, p95/p99, hits/misses, Redis QPS, DB QPS, and data age. That is how **DATA_CACHING** achieves stampede protection while preserving correctness, freshness, and capacity rather than merely maximizing retry success rates.
