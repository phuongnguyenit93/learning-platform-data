# Limiting Rate and Capacity During Preloading

## 1. Preloading Speeds Things Up, Yet Can Also Overload the System

In the **Data Refresh** chapter of **DATA_CACHING**, caching aims to lower latency and data source load **while controlling correctness, freshness, and capacity**. One way to reduce latency is **preloading (prewarming / cache warming)**: preparing entries likely to be accessed before users send matching requests.

Suppose a service has 300,000 products, of which 5,000 bestsellers appear frequently on the home page. After a Spring Boot instance restarts, its Caffeine L1 is empty; if Redis L2 is also cold, early requests all query the database. Selective preloading warms critical entries ahead of peak hours.

However, an **unbounded** preload task creates another problem:

~~~text
16:00:00  Deploy 4 new instances simultaneously.
16:00:01  Each instance tries to preload 50,000 products.
16:00:02  Workers query DB and write Redis and Caffeine simultaneously.
16:00:03  Connection pools saturate; Redis memory climbs rapidly.
16:00:04  User requests wait on DB; p99 spikes or times out.
~~~

Preloading has turned into **load competing against live traffic**, potentially triggering an effect akin to a cache stampede. Therefore, the lesson question is not "preload as much as possible," but:

> Load **which keys, how fast, how many tasks concurrently, up to how many bytes**, and when to throttle or stop?

After this lesson, you should be able to design a preload pipeline with rate, concurrency, queue, and memory budgets; separate per-JVM limits from cluster limits; practice with **Caffeine, Redis, and Spring Cache**; and measure whether preloading truly lowers API p95/p99 without raising DB QPS or evictions excessively.

## 2. Distinguishing Preloading, Prefetch, Refresh, and Cache-Aside

Related concepts that are not identical:

| Activity | Trigger | Example | What Must Be Bounded |
| --- | --- | --- | --- |
| **Cache-aside on miss** | Request needs data absent from cache | GET product 42 misses | Concurrent loaders, DB QPS |
| **Preloading / warming** | Startup, deploy, or scheduled plan | Load 5,000 hot products before sale launch | Preload QPS, concurrency, RAM/Redis |
| **Prefetch** | Predicting the next upcoming request | User opens page 1; lightly load page 2 | Prediction accuracy, waste if unused |
| **Refresh** | Existing entry nears expiration or schedule | Reload product 42 before TTL ends | Refresh rate, stale window, version |
| **Invalidation** | Source data changes | Commit price update then invalidate related keys | Deletion scope, event propagation |

In this lesson, **preloading** covers both predicted-list warming and bounded prefetch. It never implies loading an entire table into cache. A **warm cache** is a state holding useful keys, not an end in itself; a cache at 100% RAM full of rarely re-read keys reflects poor preload selection.

### 2.1. Preloading Does Not Replace Correctness Checks

Every preloaded entry still requires:

- A cache key scoped cleanly so tenants, locales, view permissions, or other variants never collide.
- A value from a sufficiently fresh source within stale policy.
- TTL/expiration, eviction, and invalidation matching data requirements.
- Protection when updates happen **while the preload task is loading**.

Preloading is a performance optimization, **not an authorization mechanism**. Never use a privileged worker to load sensitive data into a shared cache accessible by unprivileged requests.

## 3. Four Budgets to Manage Independently

You cannot bound preloading with a single "thread count" knob. Four separate budgets usually need explicit limits:

| Budget | Meaning | Trial Limit Example |
| --- | --- | --- |
| **Rate budget** | Keys or load operations started per second | Max 20 product loads/second |
| **Concurrency budget** | Tasks actively running or awaiting source resources | Max 4 executing tasks |
| **Queue/backlog budget** | Candidates allowed to wait for preload | Max 500 keys in memory |
| **Memory/admission budget** | Capacity or entry count allowed | Max 64 MiB estimated payload for warm set |

These numbers are **design examples**, not defaults of Spring Cache, Redis, or Caffeine.

**Rate and concurrency are not interchangeable.** Launching 20 tasks/second with 150 ms average latency gives average active tasks by Little's Law:

~~~text
L ≈ λ × W
  ≈ 20 tasks/second × 0.15 seconds
  ≈ 3 concurrent tasks on average
~~~

A concurrency limit of 4 may suffice here, yet you must measure actual latency distributions, bursts, and p95/p99. If DB latency climbs to 500 ms, four execution slots cannot sustain 20 tasks/second steadily; the system must **slow down** instead of piling tasks into an unbounded queue.

### 3.1. Quotas Must Never Be Sized in Isolation from Live Traffic

Suppose the DB handles 200 queries/second under current conditions, user requests consume 150, and spike headroom is needed. Do not hand all 50 remaining queries/second to preload: writes, backups, complex queries, and measurement variance also share capacity. Size preload quotas from **remaining safe headroom after prioritizing business traffic**.

If loading one product triggers multiple queries/joins, "20 keys/second" does not equal "20 DB queries/second." Measure **DB reads, query time, pool saturation, and CPU/I/O**, not just processed keys.

### 3.2. Prioritize User Traffic

A practical rule:

~~~text
If API p95/p99 or DB pool saturation exceeds warning threshold:
    throttle preload or pause
If source stays healthy for a sustained interval:
    ramp rate back up gradually to configured cap
~~~

This is **backpressure**, not a rigid loop running at a fixed speed no matter what. A successful preload **yields resources** when the source heats up; never fail user requests just to hit a "warmed 50,000 keys" target.

## 4. Pick the Right Key Set Before Optimizing Speed

Not every key in the database deserves preloading. Selecting poorly raises DB QPS and memory usage without improving hit rates.

Candidate sets can come from:

1. **Recent hot keys:** keys repeatedly accessed within a 5–30 minute window, depending on workload.
2. **Upcoming event lists:** launch products, promotional campaigns, or home-page categories.
3. **Expensive-miss data:** valid aggregations, CPU/I/O-heavy source queries, frequently reused keys.
4. **Bounded-variant data:** actually needed tenant/locale/view combinations; avoid loading unused permutations.
5. **High-fan-in data:** one good cache entry preventing many source reads.

A reference prioritization heuristic:

~~~text
priority(key)
    = recent_request_rate(key)
      × expected_miss_cost_ms(key)
      × probability_of_reuse(key)
      / max(estimated_weight_bytes(key), minimum_weight)
~~~

This is an **estimated ranking score**, not a universal optimality formula. If reuse probability is unknown, start with `recent_request_rate × miss_cost` and filter out oversized payloads. Keep observation windows short enough that formerly hot keys naturally drop off once they cool.

### 4.1. Ensure Fairness Across Tenants and Cache Types

Suppose tenant A generates 90% of traffic, while tenant B runs critical APIs needing low cold-start latency. Taking global top keys lets A's preload consume every slot and RAM byte.

Consider **per-tenant/cache-group quotas**, giving each tenant a reasonable baseline before allocating remaining capacity by demand. Prevent a list group with thousands of page/sort/locale permutations from crowding out popular detail keys.

When per-user data appears, explicitly decide whether preloading into shared cache is allowed. For sensitive data, generally skip broad prewarming and keep access checks on the live read path.

### 4.2. Do Not Preload Every Paginated Page

For `GET /products?page=N`, pages 0 and 1 receive far more traffic than deep pages; preloading tens of thousands of pages wastes resources.

Set explicit caps:

~~~text
maxPagesPerQuery = 3
maxLocalesPerResource = locales actually reused
maxKeysPerTenant = measured quota
maxWarmupCandidates = 5,000
~~~

These are policy examples; base actual parameters on request traces. Know **why a key was chosen** and when it stops qualifying.

## 5. Rate Limiting: Token Buckets, Pacing, and Bursts

### 5.1. How a Token Bucket Works

A token bucket has two parameters:

- `R`: token refill rate, e.g., 20 tokens/second.
- `B`: max stored tokens, e.g., 10 tokens; this is the **burst budget**.

Each preload task takes one token before starting. Without a token, the worker waits, skips, or defers per policy.

~~~mermaid
flowchart LR
    S[Candidate list] --> T{Rate limiter has token?}
    T -- No --> W[Wait / defer / skip]
    T -- Yes --> C{Concurrency slot free?}
    C -- No --> W
    C -- Yes --> L[Load source data]
    L --> V[Check version and budget]
    V --> P[Populate cache if valid]
~~~

A token bucket **does not** limit concurrent running tasks if tasks take multiple seconds; pair it with a concurrency limiter. Conversely, a semaphore only caps active tasks without stopping ultra-fast tasks from launching at excessive QPS.

### 5.2. Fixed Pacing for a Batch

If targeting 20 tasks/second on a simple worker, **space launches at least 50 ms apart**. This avoids large bursts unlike a token bucket and is easy to control for batch preloads. Production rate limiters should also evaluate fairness, cancellation, timeouts, and distributed coordination.

Importantly, apply rate limits to **actual source loads**, not mere cache checks. Skipping a key already cached and valid should not consume a DB-load token. Where queries vary heavily in cost, consider **weighted** tokens by expected cost rather than 1 token per key.

### 5.3. Per-Instance Limit or Cluster-Wide Limit?

A cap of **20 tasks/second per JVM** yields nearly **80 tasks/second** theoretically when four JVMs warm together, before variance. That breaks if the DB allows only 20 preload loads/second **cluster-wide**.

Cluster-wide control patterns:

- **Single coordinator/leader:** only one worker preloads Redis L2; other JVMs do not duplicate it.
- **Distributed rate limiter:** token bucket or quota window updated atomically in shared storage; include fallback if Redis is down.
- **Static or dynamic quota splitting:** sum of per-instance quotas stays within cluster budget, handling instance scale-up/down.
- **Bounded-consumer queue:** distributes keys across workers, deduplicates by key, and bounds aggregate rate/concurrency.

If using Redis to coordinate tokens, remember Redis also receives cache writes; limiter overhead must not choke Redis. Never confuse `maxmemory-policy` with a distributed rate limiter—they solve entirely different problems.

## 6. Concurrency and Queue Limits: Avoid Unbounded Backlogs

An anti-pattern:

~~~java
for (WarmKey key : millionsOfKeys) {
    executor.submit(() -> loadAndPopulate(key));
}
~~~

If the executor uses an unbounded queue, millions of tasks pile up on the heap. Setting a small thread count **is insufficient** if the producer keeps submitting endlessly.

### 6.1. Java Pattern Using Pacing + Semaphore

This is **a single-JVM batch prewarming worker**, illustrating two bounds: at most 20 starts/second and at most 4 admitted-but-unfinished tasks. Imports and bean wiring are omitted.

~~~java
public final class WarmupRunner implements AutoCloseable {
    private final WarmupLoadPort loader;
    private final ExecutorService pool = Executors.newFixedThreadPool(4);
    private final Semaphore inFlight = new Semaphore(4);

    public WarmupRunner(WarmupLoadPort loader) {
        this.loader = loader;
    }

    public void run(List<WarmKey> candidates) throws InterruptedException {
        long intervalNanos = TimeUnit.MILLISECONDS.toNanos(50); // 20/s
        long nextStart = System.nanoTime();

        for (WarmKey key : candidates) {
            // Do not wait forever when the source slows down.
            if (!inFlight.tryAcquire(200, TimeUnit.MILLISECONDS)) {
                recordDeferred(key);
                continue;
            }

            long waitNanos = nextStart - System.nanoTime();
            if (waitNanos > 0) {
                TimeUnit.NANOSECONDS.sleep(waitNanos);
            }
            nextStart = Math.max(
                nextStart, System.nanoTime()) + intervalNanos;

            try {
                pool.execute(() -> {
                    try {
                        loader.loadAndPublishIfCurrent(key);
                    } catch (Exception error) {
                        recordFailed(key, error);
                    } finally {
                        inFlight.release();
                    }
                });
            } catch (RejectedExecutionException error) {
                inFlight.release();
                recordDeferred(key);
            }
        }
    }

    @Override
    public void close() {
        pool.shutdown();
    }

    private void recordDeferred(WarmKey key) { /* metric/log */ }
    private void recordFailed(WarmKey key, Exception error) { /* metric/log */ }
}
~~~

Scope notes:

- `WarmupLoadPort.loadAndPublishIfCurrent` is an **application-defined interface** that must verify entry validity, revision/generation, and admission rules before writing cache. The snippet does not implement those itself.
- `candidates` must be **size-bounded before passing in**. To scan millions of IDs, use keyset/cursor pagination and a bounded queue—never materialize a giant `List`.
- The semaphore caps **both running and submitted tasks** because permits release only after task completion. Production needs cancellation, shutdown handling, interrupt handling, error metrics, and pool lifecycle management; never run this runner inside a servlet request.
- Pacing is **per-JVM**, not cluster-wide QPS. Add a coordinator/distributed limiter ahead of it if multiple instances coordinate.
- `close()` requires lifecycle management to await/cancel active tasks per policy; never shut down the pool mid-batch without defining shutdown behavior.

`newFixedThreadPool(4)` internally uses an unbounded queue, yet here submitted tasks **are already capped at 4 by the semaphore**. Removing `inFlight.acquire` or submitting from another path invalidates that guarantee.

### 6.2. Queues and Full-Queue Policies

A preload job must define what happens when its queue fills:

| Option | Suitable When | Risk |
| --- | --- | --- |
| **Defer** | Key likely still useful shortly | Backlog grows and keys cool down |
| **Skip** | Preload is purely an optimization; live requests still have cache-aside | Some keys stay cold until accessed |
| **Evict lower-priority candidate** | Hot-key feed updates continuously | Needs bounded priority queue without starvation |
| **Stop batch** | Live request SLOs are degrading | Leaves warming incomplete while protecting the system |

Never retry a failed key **immediately and endlessly**. Apply backoff, jitter, attempt limits, and dead-letter/observability when tracking failed preloads matters operationally.

## 7. Capacity Limits: Entry Count Differs from RAM Bytes

Preloading "only 10,000 keys" can still be too large if each value is bulky.

### 7.1. Rough Estimation

Suppose each serialized key + value averages **2 KiB**, and we preload 5,000 entries:

~~~text
5,000 × 2 KiB = 10,000 KiB ≈ 9.77 MiB raw payload
~~~

This is **not** real heap or Redis footprint. Add object headers, references, map entries, allocator overhead/fragmentation, TTL metadata, serializers, GC headroom, and replication. Across three JVMs, Caffeine L1 represents **three separate memory pools**; warming the same 5,000 keys in each JVM nearly triples total L1 memory compared to one JVM, depending on key overlap.

Total RAM budget to evaluate:

~~~text
memory_for_cache
    <= memory_available
       - runtime_and_application_headroom
       - GC / allocator / buffer headroom
       - other_workloads
~~~

Never exhaust heap just to raise hit rates. A few extra megabytes can amplify GC pauses and p99 even with modest key counts.

### 7.2. Caffeine: `maximumSize` or `maximumWeight`

Caffeine bounds **entry count** via `maximumSize`:

~~~java
Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(3))
    .recordStats();
~~~

When value sizes vary widely, use `maximumWeight` and a `weigher`:

~~~java
Caffeine<ProductKey, ProductView> builder =
    Caffeine.<ProductKey, ProductView>newBuilder()
        .maximumWeight(64L * 1024 * 1024)  // weight budget ≈ 64 MiB
        .weigher((key, value) -> estimateWeightBytes(key, value))
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats();
~~~

`estimateWeightBytes` is application-defined, returning a non-negative `int` estimating key/value cost; handle values exceeding `Integer.MAX_VALUE` per policy (e.g., reject admission) to avoid overflow. `maximumWeight` tracks **estimated weight**, not exact heap bytes directly. Weight is calculated at insert/replace time and does not auto-update if you mutate a stored object.

**Do not configure `maximumSize` and `maximumWeight` together** on the same Caffeine builder: they are mutually exclusive capacity modes.

### 7.3. Preload Budget Must Be Smaller Than Total Cache Budget

`maximumSize(10_000)` or `maximumWeight(64 MiB)` only caps total cache size; it **does not distinguish entries loaded by live requests from preloaded ones**. A preload batch can evict currently hot entries from Caffeine, causing more user misses.

Therefore, enforce a **dedicated preload admission budget** on top of the main cache limit:

- Preload only high-priority candidates.
- Cap **newly added** entries/bytes per batch.
- Throttle or stop loading if evictions surge or user hit rates drop.
- Reject payloads exceeding a size threshold even if `maximumSize` still has room.
- Consider separate cache regions with dedicated quotas if warm-up and live traffic need isolated budgets, weighing hit-sharing trade-offs.

Once a preloaded entry takes a real hit, it stops being distinguishable as "preload-only" unless policy stores explicit metadata. Do not build measurements relying on entry origin without verification hooks.

## 8. Redis: RAM Limits and Eviction Policies Do Not Replace Admission Control

Redis is shared across instances and typically constrained by `maxmemory` and `maxmemory-policy`. Example in a **dedicated cache test environment**:

~~~conf
maxmemory 256mb
maxmemory-policy allkeys-lru
~~~

Under memory pressure, `allkeys-lru` evicts less recently used keys via **approximated LRU**, not strict global LRU. `allkeys-lfu` weighs access frequency; `volatile-lru` considers only keys with expirations; `noeviction` fails memory-allocating writes once full.

Consequences for preloading:

1. **Preloads are not immune to eviction.** Freshly warmed keys can be evicted quickly if Redis is under memory pressure.
2. **Preloading can evict important keys** belonging to other workloads sharing Redis. Thus `maxmemory` does not automatically protect user hit rates.
3. Near `maxmemory`, enforce a **soft budget** below the hard cap to keep headroom for live requests, metadata, replication/AOF buffers, and Redis internals.
4. In multi-app Redis, `evicted_keys` is an **instance-level** metric. Add app-level metrics to tell whether your preload evicted your own service's entries.

Useful inspection commands:

~~~text
INFO memory
INFO stats
CONFIG GET maxmemory maxmemory-policy
MEMORY USAGE product-summary::t17:42
~~~

`MEMORY USAGE` estimates memory for one key in Redis; do not run it on every request—use bounded sampling. `used_memory` is not physical RSS, so also monitor fragmentation and node headroom.

### 8.1. Do Not Scan All of Redis as a Default Warm List

`KEYS *` on a large Redis can block noticeably; `SCAN` iterates incrementally yet still burns CPU and yields no atomic snapshot. Build prewarm lists from **aggregated telemetry/access logs** or bounded business catalogs instead of scanning all of Redis or the DB on every deploy.

When reading from the DB, use **keyset pagination** on a stable indexed ID and bounded batch sizes; avoid a `SELECT *` pulling hundreds of thousands of rows into preloader RAM.

## 9. Preloading in Spring Cache: Load Path Must Match Key Semantics

Spring Cache provides `@Cacheable`, `@CachePut`, and `@CacheEvict` to integrate caching with service methods. Yet it **does not decide** candidates, warm rate, memory budgets, or tenant quotas.

Query cache example:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

Two basic warm approaches:

1. **Invoke the read path via Spring bean/proxy** to share cache keys/serializers/TTLs, provided authorization checks and source freshness hold.
2. **Load separately and put safely** via `CacheManager`/adapter when you need generation guards, admission budgets, or preloading decoupled from request paths.

Approach 1 is simpler yet prone to **self-invocation**: calling a `@Cacheable` method from inside the same bean skips the interceptor in Spring proxy mode. It can also waste DB loads if workers cannot check budgets beforehand.

Approach 2 must construct **identical keys to the read path**. For instance, `@Cacheable(key = "#p0 + ':' + #p1")` with `t17` and `42` produces key suffix `t17:42`. With Redis, `RedisCacheManager` can prepend the cache name prefix automatically; do not double-prefix or diverge key formats between reads and preloads.

**Never bypass authorization:** for tenant- or user-specific values, worker context must be server-authenticated and explicitly shareable; cache hits must still pass required permission checks. Never preload private user data into public cache regions.

### 9.1. Suggested Service Structure

~~~text
WarmupCandidateSource
    -> select top keys, apply tenant quotas, cap candidate count
    -> WarmupRateLimiter (cluster-wide if needed)
    -> WarmupConcurrencyLimiter + bounded queue
    -> ProductCacheWarmupService
         -> check if entry needs loading
         -> read sufficiently fresh source
         -> verify revision/generation
         -> admission/memory budget
         -> CacheManager or Redis/Caffeine adapter
    -> metrics + checkpoint
~~~

Avoid having preloaders **hammer public HTTP endpoints in bulk** if that trips rate limits or triggers unwanted side effects. Calling a dedicated warmup application service gives better control and source-query visibility.

## 10. Multiple Instances: Prevent Multiplied Preloads After Deployment

### 10.1. Which Scope Should Warm Redis L2?

If four JVMs see an empty Redis L2 and each preloads the same 5,000 keys, the database may be queried four times for the exact same dataset. One pattern is having **one coordinator warm shared L2**, while each JVM's Caffeine L1 warms a tiny local subset by demand or reads from L2.

~~~mermaid
flowchart TD
    A[Deploy 4 JVMs] --> K[Coordinator / distributed ownership]
    K --> B[Bounded queue: top keys]
    B --> R[Global rate + concurrency budget]
    R --> DB[Source DB]
    DB --> L2[Redis L2 warmed with right keys]
    L2 --> L1A[Caffeine L1 JVM A on demand]
    L2 --> L1B[Caffeine L1 JVM B on demand]
    L2 --> L1C[Caffeine L1 JVM C on demand]
~~~

If Redis already holds a sufficiently fresh key, **there is no need** to read the DB again to preload Redis. Still, non-atomic existence-check-then-put can race with invalidation; the publish path must guard revision/generation when data can mutate.

### 10.2. Leader/Lease and Cluster-Wide Limits

A worker can try claiming job ownership:

~~~text
SET cache:warmup:leader <unique-owner-token> NX PX <lease-ms>
~~~

On release, delete the key only if the token matches; never run unconditional `DEL` after the lease might have expired and passed to another worker. For long jobs, implement reliable lease renewal/heartbeats plus **fencing** or version checks on write. Leases prevent duplicate loading in normal cases, not late writes from a paused former owner.

Common scenarios:

| Event | Handling |
| --- | --- |
| Two JVMs start together | One coordinator claims the batch; the other skips starting duplicate work |
| Leader dies mid-batch | Lease expires; another coordinator resumes from a safe checkpoint |
| Old leader wakes up past lease expiry | Fencing/revision guard rejects stale publishes |
| Redis timeout | Never assume lock acquired or write succeeded; pick safe recovery policy |
| Scale-out / scale-in | Global rate stays steady rather than multiplying by node count |
| Live user traffic surges | Coordinator throttles or pauses job to free capacity |

If source data spans multiple shards, enforce **per-shard** rate/concurrency budgets so work does not pile onto one DB shard.

## 11. Correctness During Preload: Commits, Invalidation, and Stale-Fill

A preload loader can read before a writer updates the DB and finish **after** the cache was invalidated:

~~~text
Preloader: reads Product 42 rev10 from DB, not yet put.
Writer: COMMITs Product 42 rev11.
Writer: evicts or bumps generation of Product 42.
Preloader: finishes and tries to put rev10 into cache.
~~~

This is a **stale-fill race**. Rate limiting alone does not fix this bug.

One approach:

1. Before loading, the worker reads the **cache generation** or expected minimum version.
2. Writers bump generation/invalidate only **after a successful DB commit**.
3. On publish, the worker performs an **atomic guarded put**: write only if generation has not changed and `loadedRevision >= requiredRevision` (if any).
4. If rejected, discard the result and optionally perform a **bounded retry** if the key remains high-priority. Never extend TTL for an old copy.
5. If the source is a lagging replica, read primary or enforce revision checks before populating.

In Redis, use Lua scripts / compare-and-set to combine check + put atomically; in Caffeine L1, use a coordinator/lock or versioned keys. **Checking epoch with a separate `GET` followed by `SET` is racy** without an atomic boundary.

With Caffeine L1 + Redis L2, deleting from Redis **does not automatically evict** stale Caffeine entries on other JVMs. Short L1 TTLs, broadcast invalidation, revision checks, or omitting L1 for critical data are options to weigh.

### 11.1. When Invalidation Events Arrive Late or Get Lost

If a writer process crashes after DB commit before emitting its event, a preloader can still cache stale data. For durable delivery, consider a **transactional outbox** written in the same DB transaction, with retrying relays and idempotent consumers. Redis Pub/Sub alone does not replay missed events to offline subscribers.

Preloading must know when **stale data is disallowed**: checkout prices, authoritative inventory, or access permissions must check the authoritative source on business-critical paths. A warm batch is never a valid excuse to violate freshness guarantees.

## 12. When Should Preload Stop, Defer, or Skip?

A sound design enforces operational **backpressure** and **circuit breakers**, not a loop blindly running to the end of the key list.

| Signal | Appropriate Action | Reason |
| --- | --- | --- |
| DB connection pool near saturation | Lower rate, cut concurrency, or stop | User requests take priority |
| API p99 climbs noticeably after warmup starts | Pause and investigate | Preload may be causing contention |
| Redis `used_memory` hits soft cap | Stop writing new preloads | Avoid evicting hot entries and RSS spikes |
| `evicted_keys` surges | Throttle preload and review admission | Useful keys are being pushed out of Redis |
| Preload reuse ratio is very low | Narrow candidate list | Misallocated DB/RAM budget |
| Backlog overdue, keys no longer hot | Drop stale candidates | Don't load data past its predicted value window |
| High loader failure or timeout rate | Back off, cap retries | Avoid amplifying source incidents |
| Deploy/routing changes cache schema | Pause or target new key version | Avoid populating the wrong format |

**Never force 100% completion of the preload list at all costs.** When live traffic enjoys healthy p95/p99, halting a warm batch is often better than forcing the DB through background work.

### 12.1. Checkpoints and Recovery

Long batches should save a **lightweight checkpoint**: candidate list version, cursor position, success/skip/failure counts, and timestamps. On crash recovery, reloading a key should be idempotent without spawning unbounded duplicate tasks.

Never mark a key "preloaded successfully" right when submitting to an executor. Mark it only after verified cache publication succeeds, or clearly separate `scheduled`, `loaded`, and `published`. If the candidate list has gone stale, recompute hot keys before resuming from a checkpoint.

## 13. Measuring Effectiveness: Before and After Preloading

Good preloading is not measured by "loaded 5,000 keys." Prove user benefit and bounded source impact.

### 13.1. Metric Groups

| Group | Suggested Metrics | Interpretation |
| --- | --- | --- |
| Input | `candidates_total`, `eligible_total`, `skipped_total` | How many keys were truly worth warming? |
| Progress | `warmup_started_total`, `warmup_success_total`, `warmup_failed_total` | How are tasks executing and publishing? |
| Rate | `warmup_loads_per_second`, rate limiter wait | Is QPS staying within budget? |
| Concurrency | `warmup_inflight`, `warmup_queue_depth` | Are active tasks or backlogs exceeding bounds? |
| Capacity | Caffeine weight/size, Redis `used_memory`, evictions | Is preloading pushing out other keys? |
| Effectiveness | Live hit rate, preloaded-key reuse rate | Are warmed entries actually reused? |
| Latency | API p50/p95/p99 and cold-start p99 | Are users seeing latency gains? |
| Source | DB QPS, pool saturation, query p95, CPU/I/O | Is the source being overloaded? |
| Correctness | Stale reads, guarded-put rejections, invalidation errors | No stale writes during concurrent updates |
| Distributed | Leader job count, duplicate candidates, Redis timeouts | Are multiple nodes duplicating work? |

**Preloaded-key reuse rate** can be measured as the fraction of warmed entries **read by live requests before expiration/eviction**. Never count a preloader's own existence check as a user hit. If tooling cannot separate caller types, instrument the warmup path and API read path separately.

### 13.2. Example Experiment Table

Hold the hypothetical workload constant across a deploy with three JVMs, 5,000 hot candidates, and 150 ms average DB load latency:

| Option | Configuration | Post-Deploy API p99 | Peak DB QPS | Evictions | Reused Warm Keys |
| --- | --- | --- | --- | --- | --- |
| A — No preload | Cache-aside on miss | Measure | Measure | Measure | N/A |
| B — Unbounded preload | Every JVM loads all candidates | Measure | Measure | Measure | Measure |
| C — Budgeted preload | Global 20 loads/s, max 4 in-flight, warm budget | Measure | Measure | Measure | Measure |
| D — Hot-set preload | Like C, plus ranking/quotas and admission | Measure | Measure | Measure | Measure |

No synthetic numbers are assumed as experimental outcomes. Judge by **peak DB QPS, cold-start p95/p99, useful hit rate, and RAM consumed**, not entry write counts alone.

### 13.3. A Starting Budget Calculation

Suppose 5,000 candidates at a cluster rate of 20 keys/second:

~~~text
Ideal minimum launch duration
    = 5,000 / 20 = 250 seconds
~~~

This is **not a guaranteed completion time**: concurrency, DB latency, retries, adaptive throttling, and skipped keys all affect duration. If warming must finish before a hard deadline, size budgets from observed load data and prune the candidate set. Never push rates past DB headroom just to hit an arbitrary schedule.

## 14. Mandatory Test Scenarios

| Scenario | Simulation | What to Verify |
| --- | --- | --- |
| Multi-instance simultaneous startup | Deploy 4 JVMs, cold Redis L2 | Global preload rate does not multiply 4x |
| Slow DB load | Inflate query latency in test | In-flight/queue stays bounded; no unbounded task growth |
| Redis near full | Lower memory soft budget | Preload stops before triggering uncontrolled evictions |
| Too many candidates | Feed millions of keys | Paginated scan and bounded queues |
| One very hot tenant | Skew top keys to tenant A | Tenant B still gets its designed quota |
| Fast-changing hot set | Flip top keys after 60s | Old candidates lose priority; no wasted refreshes |
| Oversized entry | Inject multi-MB payload | Admission rejects or applies proper weight policy |
| DB changes mid-preload | Pause rev10 loader, writer commits rev11, resume loader | Rev10 is not written into newer generation |
| Replica lag | Reader queries lagging replica | Revision guard protects freshness contract |
| Lost event | Stop consumer after DB commit | Outbox/retry/revision/TTL behave per policy |
| Coordinator lease expires | Pause leader A, leader B takes over | A cannot overwrite new state after losing ownership |
| Live cache miss during warmup | Send concurrent hot-key requests | Live requests prioritized; source not flooded |
| Pool/Redis timeouts | Inject random failures | Backoff, bounded retries, metrics, safe fallbacks |
| Batch rerun | Re-trigger same list | No unbounded duplicates or unnecessary source multiplication |

For concurrency tests, use `CountDownLatch` or barriers to force exact ordering: preloader reads old copy → writer commits and invalidates → preloader attempts put. Random sleeps cannot reliably prove stale-fill protection.

In Spring integration tests, note that `@Transactional` test methods auto-roll back by default, preventing `@TransactionalEventListener(AFTER_COMMIT)` listeners from firing. Use a real committed transaction to test after-commit behavior.

## 15. Capstone Practice Exercise

Build a minimal service with:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}
GET   /categories/{id}/products
PATCH /products/{id}/name
~~~

Use **Spring Boot**, **Caffeine** for local cache, and **Redis** for shared cache; DB is the primary source. Implement:

1. **Candidate collection:** build a hot-key list from synthetic request traces, capped at 1,000–5,000 candidates, ranked by recent frequency and miss cost, isolated by tenant.
2. **Rate budget:** enforce 10/20/40 keys/s via a coordinator; measure actual QPS, not just submitted tasks.
3. **Concurrency/queue budget:** max 4 in-flight tasks, 500 queued candidates; defer/skip by priority when full.
4. **Memory/admission budget:** Caffeine `maximumSize` or `maximumWeight`, Redis soft budget; never evict live hot entries just to hit warm counts.
5. **Data safety:** tenant-scoped keys, sound TTLs, post-commit invalidation; preloads use guarded puts so stale snapshots never overwrite newer revisions.
6. **Multi-JVM test:** one coordinator warms Redis L2 while L1s warm lightly on demand; test crash/lease timeouts and duplicate candidates.
7. **Report results:** post-startup API p95/p99, hit rate, reuse rate, peak DB QPS, Redis memory/evictions, retries, and preload time; justify which rate/budget to choose.

### Self-Assessment Questions

- Why is Caffeine `maximumSize` insufficient to control capacity consumed **by preload** specifically?
- What is the difference between **20 keys/second** and **4 concurrent tasks**?
- If four JVMs each cap at 20 tasks/second, does the DB see at most 20 tasks/second cluster-wide?
- Why is an unbounded queue still dangerous even when a thread pool has only four threads?
- When a key is very large yet `maximumSize` still has room, what admission policy is needed?
- Does Redis `allkeys-lru` stop preload from evicting other hot entries?
- Why shouldn't a cold key be refreshed on a timer forever?
- If preload reads version 10 and a writer commits version 11, what prevents preload from writing version 10 after invalidation?
- When a slow source pushes API p99 up, should you speed up the warm batch to finish sooner or lower the rate?
- How do you prove preloaded keys were **reused by live requests**, rather than merely loaded into cache and left to expire?

**Conclusion:** Limiting rate and capacity during preloading is a **shared-resource protection** problem. Simultaneously bound rate, concurrency, backlog, and memory; preload only keys with reuse potential; prioritize user requests; and maintain revision/TTL/invalidation safety when writers update concurrently. In DATA_CACHING, a successful warmup is not warming the most keys, but **cutting cold-start latency and source load within memory budgets without sacrificing correctness or freshness**.
