# Stale-While-Revalidate and Controlled Stale Data Serving in Redis

## 1. The Problem: Cache Expiring Right During Traffic Spikes

Redis frequently serves as a high-speed cache in front of PostgreSQL, an HTTP service, or an expensive data pipeline. Earlier in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, we saw that Redis stores `String`, `Hash`, `Set`, `Sorted Set`, and `Streams`, with TTL and persistence mechanisms. In **cache design**, picking data types and setting TTLs is not enough: you must decide what users receive when cache expires, the origin slows down, or the origin is temporarily unreachable.

Suppose a product read API receives 1,000 requests/second for a popular SKU:

- While cache is valid, Redis responds in a few milliseconds.
- The instant TTL expires, many requests see a cache miss and hit the database together.
- Database load jumps suddenly; latency and errors climb even though **the just-expired value was still good enough to display briefly**.

**Stale-while-revalidate (SWR)** addresses cases where business rules allow bounded update lag: once data passes its *fresh* window but stays within its maximum *stale* window, the application **returns the stale cached copy immediately** and **triggers asynchronous background refresh**. Once refresh succeeds, subsequent reads receive the fresh copy.

Lesson objectives:

1. Distinguish `fresh`, `stale`, and `expired`; compute stale-serving windows accurately.
2. Implement SWR using Redis TTL, value metadata, background refresh, and concurrency control.
3. Guarantee that overly stale data is never served, origin load stays bounded, and older versions never overwrite newer ones.
4. Integrate read logic in Java, build tests and metrics, and define error-handling workflows.

SWR is **not suitable for all data**. Reporting screens may tolerate several minutes of lag; revoked permissions, order execution prices, or transaction-deciding balances may tolerate zero lag.

## 2. Three-State Model of a Cached Value

Instead of binary "hit" and "miss," the application distinguishes three states:

| State | Condition at Read Time | Response | Origin Action |
|---|---|---|---|
| **Fresh hit** | `now < freshUntil` | Return cached value immediately | No refresh needed on read |
| **Stale hit** | `freshUntil ≤ now < staleUntil` | Return stale cached value per policy | Schedule background refresh if no valid refresh is already running |
| **Hard expired / miss** | Key absent or `now ≥ staleUntil` | Must not serve stale copy from this cache | Load origin with timeout and concurrency limits; fall back or error per business policy |

Where:

- **Fresh TTL** is the window where data is trusted directly.
- **Stale window** is the period *after fresh TTL* during which business rules still allow serving the stale copy.
- **Hard TTL / hard expiry** is the cutoff beyond which stale copies are forbidden by policy.

Example: a record is fetched at **10:00:00**, fresh TTL = **60 seconds**, and stale window = **5 minutes**.

~~~text
10:00:00                 10:01:00                           10:06:00
   |------------------------|----------------------------------|
       FRESH: 60 seconds        STALE: up to 5 minutes
       return cache now         return stale, refresh in bg
                                                            ^
                                             HARD EXPIRE: never return stale past here
~~~

At 10:02:00, requests immediately receive the 10:00:00 copy and trigger refresh. If refresh finishes at 10:02:01, the new value gets fresh/stale bounds computed from **when the new data was fetched/written** (or origin update timestamp when policy requires). If the origin stays down, the stale copy serves only until before 10:06:00; **never extend it infinitely** on reads or failed refreshes.

Distinguish **data age** (elapsed time since fetched/updated at the origin) from **time since Redis write**. Reading from a lagging DB replica can put already-stale data into Redis. If strict freshness matters, compare `sourceUpdatedAt` or origin revisions instead of only cache write timestamps.

### 2.1. Why One Plain Redis TTL Is Not Enough

Redis only knows "key exists or expired" via physical TTL. If you write:

~~~redis
SET product:42 "{...}" EX 60
~~~

Redis deletes or stops returning the key after 60 seconds; the app **no longer has a stale copy** to serve over the next 5 minutes. SWR therefore needs two boundaries:

1. **Soft expiry:** stored inside the payload or companion metadata, e.g., `freshUntilEpochMs`.
2. **Hard expiry:** Redis physical key TTL set to fresh TTL plus stale window, alongside `staleUntilEpochMs` in metadata for application-layer enforcement.

Example JSON envelope:

~~~json
{
  "schemaVersion": 2,
  "value": {
    "productId": "42",
    "name": "Desk Lamp",
    "displayPrice": 219000
  },
  "fetchedAtEpochMs": 1793500000000,
  "freshUntilEpochMs": 1793500060000,
  "staleUntilEpochMs": 1793500360000,
  "sourceRevision": 812
}
~~~

Timestamps and revisions above are illustrative. Redis stores this JSON as a `String` (or equivalent app structure). For `Hash`, `Set`, or `Sorted Set` data with multi-part state, wrap in a `String` envelope or use a dedicated snapshot/version protocol so reading values and metadata never mixes two versions.

When writing the envelope, set Redis TTL to **360 seconds** (60s fresh + 300s stale) using `SET ... PX 360000` or the Java client equivalent. The app still checks `staleUntilEpochMs`; Redis TTL handles memory cleanup and upper-bound retention, while metadata acts as the logical guard against clock drift, operation latency, or copy delays.

**Never call `GETEX` to extend TTL on stale reads** when an absolute hard expiry is required: doing so could keep stale data alive forever while the origin is down.

## 3. Read and Background Refresh Flow

~~~mermaid
flowchart TD
    A["Request GET /products/42"] --> B["Read Redis cache"]
    B --> C{"Valid envelope exists?"}
    C -- "No" --> M["Miss: load origin with concurrency limit"]
    C -- "Yes" --> D{"now < freshUntil?"}
    D -- "Yes" --> F["Return fresh value"]
    D -- "No" --> E{"now < staleUntil?"}
    E -- "No" --> M
    E -- "Yes" --> S["Return stale value immediately"]
    S --> Q["Attempt to schedule bg refresh"]
    Q --> L{"Refresh / lock already active?"}
    L -- "Yes" --> X["Do not spawn duplicate task"]
    L -- "No" --> R["Call origin with timeout"]
    R --> H{"Refresh succeeded and valid version?"}
    H -- "Yes" --> W["Write value + new bounds + hard TTL"]
    H -- "No" --> Z["Keep stale copy until hard expiry, log metrics"]
    M --> N{"Origin returned valid data?"}
    N -- "Yes" --> W
    N -- "No" --> Y["Fallback / error per business policy"]
~~~

This diagram separates the **request response path** from the **refresh path** on stale hits:

- Stale requests never block on the database; they return immediately after reading Redis and kick off refresh.
- A failed refresh never promotes stale data back to fresh; original expiration timestamps remain unchanged.
- Past hard expiry, never silently serve the old copy as if unbounded. You may configure `stale-if-error` as a **separate policy** with its own caps and eligible datasets, never by silently stretching SWR's stale window.
- Hard misses may wait briefly on a loader; past the wait budget, return the agreed fallback or controlled error.

### 3.1. Comparing SWR, Cache-Aside, and Stale-If-Error

| Strategy | On Cache Expiration | Strengths | Limitations |
|---|---|---|---|
| **Standard cache-aside** | Request synchronously loads origin and updates cache | Simple, easy to reason about | Latency spikes and cache stampedes at TTL expiry |
| **SWR** | Within stale window, returns stale copy and refreshes in background | Keeps latency low, smooths origin spikes | Bounded staleness window; requires refresh and hard-expiry control |
| **Stale-if-error** | Uses stale copy only when origin fails and age stays within cap | Improves availability during origin outages | Requires strict max-age cap and separation from revoked data |
| **Refresh-ahead** | Proactively refreshes before fresh TTL expires | Keeps most reads fresh | Wastes work on low-traffic keys; needs scheduling/demand prediction |

SWR can be combined with refresh-ahead for selected hot keys. Never enable SWR across every namespace purely for speed; cache policy must follow the impact of **serving stale data**.

## 4. Choosing Fresh TTL and Stale Window from Business Requirements

### 4.1. Questions to Align On

Before picking numbers, document:

- **Source of truth:** PostgreSQL, pricing service, search index, Redis primary store, or elsewhere?
- **Maximum update lag:** how stale may users see data after an origin mutation?
- **Staleness consequences:** minor display lag, or granting revoked access, overselling stock, or mischarging money?
- **Refresh cost:** DB query, rate-limited API call, report aggregation, or cross-region RPC?
- **Access pattern:** a few ultra-hot keys or millions of cold keys? Diurnal peaks or sudden spikes?
- **Origin failures:** timeouts, `5xx`, disconnects, invalid payloads, `404`; which allow keeping stale data?
- **Proactive updates:** do change events exist to invalidate keys promptly upon origin mutation?

Guiding classification by data type:

| Data in Redis | SWR Suitable? | Conditions / Cautions |
|---|---|---|
| Catalogs, descriptions, images, product tags | Usually yes | Bounded display lag acceptable; invalidate on major edits |
| `Sorted Set` leaderboards, view summaries | Yes if display-only | Show "as-of" timestamp; never settle financial accounts from stale aggregates |
| Non-sensitive feature flags | Depends on rollout needs | Account for emergency kill-switch propagation speed |
| Reference display prices | Conditionally | Checkout price must re-verify against authoritative source at checkout |
| Inventory counts | Very cautiously | Display reference only; inventory deduction must check authoritative source |
| Sessions, permissions, revoked tokens | Generally **no** | Stale values can reopen revoked access or bypass revocation |
| Distributed locks, payment idempotency | **Never** use as stale reads | Requires real-time accuracy and replay safety; use durable consistent stores |

**TTL does not cap total age if the origin itself was already stale.** If data was computed at 09:00 but an upstream API returned an 08:55 snapshot and Redis sets a 60s fresh TTL, users at 09:00 see 5-minute-old data. If the SLA specifies "at most 2 minutes old since origin mutation," enforce origin timestamps/versions or event-driven invalidation.

### 4.2. Staleness Budget Formula

When the origin returns fresh data at fetch time and Redis stores it immediately, maximum age without a successful refresh is roughly:

`maxCacheAge ≈ freshTTL + staleWindow`

For example, 60s fresh + 300s stale => users can see data fetched **nearly 360 seconds** ago. Setting `staleWindow=300s` **does not mean** total age caps at 300 seconds.

If the origin itself has lag `sourceLag`, maximum observed age approaches:

`maxObservedDataAge ≈ sourceLag + freshTTL + staleWindow`

This is a simplified planning model; verify against real `sourceUpdatedAt` values, clock skew across hosts, and invalidation policies. Distinguish "updates reach users within X seconds" from "API latency stays below Y milliseconds."

### 4.3. TTL Jitter and RAM Limits

If one million keys are written simultaneously with a 60s fresh TTL, all may turn stale together. Adding small jitter to **fresh TTL**, such as:

`freshTTL = baseTTL × U(0.9, 1.1)`

where `U` is uniform over 0.9–1.1, spreads refresh waves. Recompute `staleUntil` and physical Redis TTL from each key's **actual** fresh TTL; never set hard TTL shorter than the advertised stale window. Jitter desynchronizes expiration **across keys**; it does not stop thousands of concurrent stale reads on **one hot key**.

Keeping keys extra minutes increases resident key count and RAM footprint. Monitor via `MEMORY USAGE`, `INFO memory`, `used_memory`, eviction counters, hot-key distributions, and load tests. Redis may evict keys before hard TTL under `maxmemory-policy`, turning reads into hard misses. Never assume stale copies always survive to hard expiry.

## 5. Preventing Cache Stampedes and Duplicate Refreshes

### 5.1. Two Concurrency Guard Layers

SWR needs at least two guards:

1. **In-process JVM coordination:** at most one queued/active refresh per key inside each instance; use a bounded executor with timeouts and rejection metrics.
2. **Cross-instance coordination:** use a short Redis lease via atomic `SET lockKey token NX PX leaseMs` so only one instance refreshes a given key per window.

Redis command example (illustrative; generate a unique UUID per attempt):

~~~redis
SET cache:refresh-lock:product:42 "uuid-unique-per-attempt" NX PX 30000
~~~

`OK` grants a 30-second lease. `nil` means another process holds the lock, so the caller **skips spawning another refresh** and returns the still-eligible stale value. Set lease duration longer than the origin call deadline plus write margin; long refreshes require safe lease extension. Never split `SETNX` and `PEXPIRE` into two commands, as crashing between them leaks an immortal lock.

### 5.2. Releasing Locks Safely by Owner

Never call blind `DEL lockKey` after refreshing. Your lease may have expired and another process acquired a fresh lock; bare `DEL` deletes the new owner's lock. Compare token and delete atomically in Lua:

~~~lua
-- KEYS[1] = refresh lock
-- ARGV[1] = token created during SET NX PX
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0
~~~

In Redis Cluster, Lua executes on the node owning the key, so multi-key scripts require shared hash slots. This script touches **only one lock key**, avoiding cross-slot issues. If your Redis version supports built-in compare-and-delete, a tested equivalent can be used.

Locks **curb duplicate refreshes**, yet cannot prevent stale overwrites alone: if process A holds the lease, stalls past lease expiry, B refreshes and writes newer data, and A finishes late, A could overwrite B. Version control (next section) closes this gap.

### 5.3. Hard Misses and Bounded Waiting

Once a key vanishes, no stale copy remains. If all requests hit the DB together, a stampede strikes. Strategy:

1. One request wins single-flight/lease and queries the origin.
2. Other requests **wait up to a short cap** (e.g., 50–200 ms per SLO) and re-read Redis.
3. If still empty, apply a bounded fallback: return `503 Retry-After`, approved fallback content, or quota-limited origin reads. Never wait indefinitely on locks.
4. On load success, cache with TTL; on failure, release the lock matching your token and record metrics.

If the origin confirms "not found," consider short-TTL **negative caching** to blunt hot misses; distinguish valid `404` from timeouts/`500` errors. Never long-cache transient errors as valid data.

### 5.4. Backoff After Failed Refreshes

A hot stale key receives continuous traffic. If refresh fails fast and releases the lock immediately, the very next request immediately retries refresh. Apply per-key cooldown or jittered exponential backoff, paired with circuit breakers when the origin is unhealthy. Cooldown differs from extending stale TTL: **retry attempts back off**, while the stale entry's hard expiry stays fixed.

Set an overall timeout on origin loading and cache updates; if refresh runs right up against hard expiry, subsequent requests should follow the miss/hard-expiry policy instead of assuming refresh succeeded.

## 6. Race Conditions Between Refresh, Invalidation, and Writes

### 6.1. Newer Data Overwritten Scenario

~~~text
T0  Product price revision=50 is cached
T1  Refresh A reads origin revision=50 but stalls
T2  Admin changes price; origin commits revision=51
T3  Update/invalidation B writes or deletes cache for revision=51
T4  Refresh A resumes, SETs cache revision=50
T5  Subsequent requests see stale price despite origin update
~~~

**Deleting cache right after write is insufficient** to prevent this race: a refresh started prior to deletion can write stale data afterward. For important data, enforce an overwrite-protection protocol:

- Origin returns a **monotonically increasing revision** (row version or event offset) alongside data.
- Cache writers perform conditional updates: accept only revisions **not lower than** the key's known revision via atomic Lua/CAS on the same shard.
- On invalidation, store a **version watermark** or use **versioned cache keys** so pre-update refreshes cannot resurrect older data onto the active key. Plain `DEL` erases the known revision, making bare cache-side revision checks on empty keys **insufficient**.
- Refreshes must validate appropriate fencing tokens/generations; without origin versions, system-managed generations require durable storage and strict multi-node update coordination.

Generation-keyed layout example:

~~~text
catalog:product:42:current-version -> 51
catalog:product:42:v50             -> envelope for revision 50
catalog:product:42:v51             -> envelope for revision 51
~~~

The app resolves the current version before reading; a delayed v50 refresh can only write to key v50, leaving v51 untouched. This adds a Redis lookup and requires letting TTL clean old keys; if `current-version` lives in Redis, updates to it and the origin must still stay properly ordered. In Redis Cluster, keys involved in atomic operations need shared hash tags or non-cross-slot designs.

**Match consistency to business needs:** display product sheets may only need SWR + solid invalidation; checkout and payment totals must re-verify against the authoritative source rather than trusting cached revisions alone.

### 6.2. Cache Keys Must Carry Full Context

A key like `product:42` is safe only when content is identical for every reader. If output varies by tenant, locale, currency, permissions, or API version, include all those dimensions:

~~~text
cache:product:v3:{tenantA}:en-US:USD:42
cache:product:v3:{tenantB}:vi-VN:VND:42
~~~

`{tenantA}` serves as a Redis Cluster hash tag so keys sharing the tag land in one hash slot. Avoid slapping a broad hash tag onto every key of a huge tenant if it creates shard hot spots; use hash tags only when multi-key Lua/transactions genuinely require co-location. For personalized or permission-gated data, evaluate **not sharing cache**, or enforce isolated scoped keys, payload encryption, and strict invalidation.

## 7. Implementation in a Java Application Using Redis

### 7.1. Data Model and Main Flow

A Java/Spring service using `StringRedisTemplate` or Lettuce can store JSON envelopes. Below is **Java-syntax pseudocode** highlighting policy placement; implement and test `cache.read`, `refreshCoordinator`, `loadWithSingleFlight`, and `cache.writeIfVersionValid` against your real Redis client and topology.

~~~java
record CacheEntry<T>(
    T value,
    long fetchedAtEpochMs,
    long freshUntilEpochMs,
    long staleUntilEpochMs,
    long sourceRevision
) {}

Product getProduct(String tenant, String productId) {
    String key = "cache:product:v3:" + tenant + ":" + productId;
    long now = clock.millis();
    CacheEntry<Product> entry = cache.read(key, Product.class);

    if (entry != null && now < entry.freshUntilEpochMs()) {
        metrics.increment("cache_hit_fresh");
        return entry.value();
    }

    if (entry != null && now < entry.staleUntilEpochMs()) {
        metrics.increment("cache_hit_stale");
        metrics.observe("cache_stale_age_ms", now - entry.fetchedAtEpochMs());

        // At most one queued/running job per JVM; bounded queue.
        refreshCoordinator.trySubmitUnique(
            key,
            () -> refreshWithRedisLease(key, tenant, productId)
        );

        // Current response does not wait on database.
        return entry.value();
    }

    metrics.increment("cache_hard_miss");
    // Prevent stampede, bound waiting, enforce timeout and defined fallback.
    return loadWithSingleFlight(key, tenant, productId);
}
~~~

Inside `refreshWithRedisLease`, execute sequentially:

1. `SET refreshLockKey randomToken NX PX leaseMs`; exit if lock not acquired.
2. Query authoritative origin with timeout, deadline, and bounded retry; collect `sourceRevision` if available.
3. Verify revision/generation and write the new envelope **atomically per version rules**, setting physical Redis TTL to the matching hard expiry.
4. Record duration, success/failure, version, and failure reason; release the token-verified lock in `finally`.
5. If the executor rejects the task or the origin fails, leave the existing stale copy intact until hard expiry without extending `freshUntil` or hard TTL.

Never spawn `CompletableFuture.runAsync(...)` on an unbounded default executor for every stale request. On hot keys with a slow origin, queued tasks can explode before even attempting to acquire the Redis lock.

### 7.2. Writing the Envelope with Hard TTL

Java example with Spring Data Redis showing the basic write; add `sourceRevision` and version checks per Section 6:

~~~java
// Illustrative method inside a class injected with StringRedisTemplate, ObjectMapper, Clock.
void storeEnvelope(
    String key,
    Product value,
    long sourceRevision,
    Duration freshTtl,
    Duration staleWindow
) throws JsonProcessingException {
    long now = clock.millis();
    long freshUntilMs = Math.addExact(now, freshTtl.toMillis());
    long staleUntilMs = Math.addExact(freshUntilMs, staleWindow.toMillis());

    CacheEntry<Product> entry = new CacheEntry<>(
        value, now, freshUntilMs, staleUntilMs, sourceRevision
    );

    // Value and TTL set atomically in one Redis SET command.
    redis.opsForValue().set(
        key,
        objectMapper.writeValueAsString(entry),
        freshTtl.plus(staleWindow)
    );
}
~~~

This method demonstrates **writing value + TTL**, without overwrite protection for concurrent revisions. In systems with concurrent invalidations and refreshes, production writers require CAS/Lua or generation keys for correctness. `Duration` values must be positive and bounded; if origin fetches are slow, base age timestamps on what honors your real business freshness SLA.

Inspecting TTLs:

~~~bash
# Check physical remaining lifetime of a key.
redis-cli -h redis.internal -p 6379 PTTL cache:product:v3:tenantA:42

# Inspect existence and payload in a test environment.
redis-cli -h redis.internal -p 6379 GET cache:product:v3:tenantA:42

# Check Redis memory limits and eviction stats.
redis-cli -h redis.internal -p 6379 INFO memory
redis-cli -h redis.internal -p 6379 INFO stats
~~~

`PTTL` returns remaining milliseconds; `-2` means key absent, `-1` means key exists with no expiry. An SWR key returning `-1` indicates a cache-write bug to fix. Note that under Redis Cluster, reads must target the key's slot or use a cluster-aware client.

### 7.3. HTTP Integration Example

Suppose a Spring controller serves `GET /api/products/{id}`. It can expose data age per API policy, such as internal metadata:

~~~json
{
  "productId": "42",
  "name": "Desk Lamp",
  "dataUpdatedAt": "2026-11-29T02:00:00Z",
  "cacheState": "STALE",
  "stalenessSeconds": 74
}
~~~

Expose `cacheState`/`stalenessSeconds` only if required by the API contract and safe against leaking internal infrastructure details. UIs might display "Updated 74s ago" on dashboards, but should never mislead users into thinking stale previews are real-time transaction confirmations.

**Redis SWR and HTTP SWR are two separate layers.** The HTTP header:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=300
~~~

governs HTTP caches (browsers/CDNs/proxies supporting it) and **does not trigger** background refreshes inside Redis. For personalized or permissioned APIs, `public` is dangerously wrong; use `private`/`no-store` or appropriate directives. When stacking CDN and Redis caches, budget total staleness **across both layers**; never blindly add two stale windows past your business SLA.

## 8. Error Handling: When Can You Keep Serving Stale Data?

Define exact behavior for each refresh failure mode:

| Scenario | Within Stale Window | Past Hard Expiry |
|---|---|---|
| Origin timeout or `5xx` | Return stale immediately; retry refresh with backoff | Wait on origin with timeout; fall back / `503` per policy |
| Redis temporarily disconnected | Cannot fetch stale from Redis then; run fallback design | Fallback or rate-limited origin load; prevent load spikes |
| Origin returns valid `404` (deleted object) | Verify correctness and **invalidate stale entry** per business needs | Stop serving stale; consider short negative cache |
| Origin returns older revision than cached | Discard refresh result; log replica-lag metrics | Reload from authoritative source or raise data error |
| Access change, token revocation, sensitive deletion | Prioritize immediate revocation/invalidation; never serve stale if it leaks | Deny per authorization policy |
| Redis evicts key before hard TTL | Treated as miss; SWR has no stale entry left | Bounded origin load and fallback |
| Refresh outlasts lock lease | Old worker must not delete new worker's lock; check version pre-write | Never assume expired refresh still owns write permission |

SWR does not replace **circuit breakers**, **bulkheads**, bounded retries, timeouts, and origin rate limits. It merely defers waiting on the origin within business-approved staleness bounds. Past hard expiry during real origin outages, choose explicitly between returning errors or an **approved, time-bounded** `stale-if-error` policy—never for sensitive data.

## 9. Designing Metrics and Alerts

A healthy SWR setup tracks **speed**, **staleness**, and **refresh health**. Tag metrics by key family/namespace, avoiding high-cardinality labels like product ID, session ID, or tenant ID.

| Metric | Meaning | When to Investigate |
|---|---|---|
| `cache_hit_fresh_total`, `cache_hit_stale_total` | Fresh vs. stale share of total requests | Rising stale share points to slow refreshes or origin lag |
| `cache_hard_miss_total` | Requests forced to wait on origin | Sudden spikes indicate stampede risk |
| `cache_refresh_started_total`, `cache_refresh_success_total`, `cache_refresh_failed_total` | Refresh pipeline reliability | Low success rate or climbing failures |
| `cache_refresh_duration_seconds` | Latency of origin call + cache write | p95/p99 nearing or exceeding lease/timeout |
| `cache_stale_age_seconds` | Age of returned stale values | Exceeding budget; compare against `sourceUpdatedAt` if available |
| `cache_refresh_lock_contended_total` | Instances competing to refresh a key | Normal on hot keys, still worth monitoring |
| `cache_refresh_queue_depth`, `refresh_jobs_rejected_total` | Background refresh execution headroom | Full queues push stale keys past hard expiry |
| `cache_origin_requests_total`, `origin_error_rate` | Load on origin DB/API | Stampedes, saturation, bottlenecks |
| `cache_rejected_old_revision_total` | Refreshes dropped due to older version | Invalidation races or origin replica lag |
| `redis_evicted_keys`, `used_memory` | Whether Redis has RAM to keep stale copies | Early evictions drive up hard misses |

Example **workload-specific** SLO targets (not generic Redis defaults):

- 99% of product description lookups respond within 100 ms when Redis is healthy.
- No product description response comes from cache older than 360 seconds assuming timely origin responses, or tighter bounds via `sourceUpdatedAt`.
- 99% of background refreshes finish within 2 seconds when the origin is healthy; error retries are capped per key.
- At most 1 concurrent refresh per cache key across coordinated instances; expired leases are logged and blocked from overwriting newer versions.

Measuring staleness accurately requires bounded clock skew. Never use Redis `TTL` as a proxy for `fetchedAt` or `sourceUpdatedAt`; TTL measures only remaining key lifetime.

## 10. Full Design Case Study: Product Catalog API

### 10.1. Requirements

A Java/Spring service queries PostgreSQL through a repository to assemble product details. Traffic averages 200 requests/second with spikes to 1,000 requests/second concentrated on popular SKUs. Catalog views tolerate **stale data up to 6 minutes from the time the origin returned valid data**. Checkout pricing must re-query PostgreSQL or the pricing service at checkout time.

Sample design:

| Component | Decision |
|---|---|
| Redis value | JSON `String` envelope with `value`, `fetchedAt`, `freshUntil`, `staleUntil`, `sourceRevision` |
| Cache key | `cache:product:v3:{tenant}:locale:currency:productId` (adjust hash tags as needed) |
| Fresh TTL | 60 seconds with 10% jitter |
| Stale window | 300 seconds |
| Redis hard TTL | Actual fresh TTL + 300 seconds |
| Background refresh | Bounded executor, in-process single-flight, Redis `SET NX PX` lease |
| Origin deadline | Sized from repository p99 and SLO; shorter than lease with safety margin |
| Refresh errors | Keep stale copy until hard expiry, per-key cooldown/backoff |
| Hard misses | Single-flight, bounded wait; fallback/`503` if origin unavailable |
| Product updates | Ordered invalidation/versioning; checkout verifies price with origin |
| Observability | Fresh/stale/miss ratios, origin QPS, refresh p95/p99, stale age, lock contention, Redis eviction |

### 10.2. Timeline Walkthrough

At 10:00:00, the app loads product revision 812 and writes the envelope. From 10:00 until before 10:01:00, reads return fresh. At 10:01:20, 300 requests arrive together inside the stale window:

1. All requests immediately get revision 812 at Redis-read latency.
2. Java instance A starts one refresh job; Redis lock blocks instances B/C from duplicating it.
3. The repository returns revision 813 after 600 ms; A writes the new envelope after validating the version. Subsequent reads receive fresh revision 813.
4. If the repository fails, the 10:06:00 hard cutoff on the old copy stays unchanged. Retries wait out cooldown; past hard TTL, requests switch to the hard-miss flow.

For permission updates, policy takedowns, or urgent revocations, invalidation must take precedence over SWR. Document safety invariants as business rules: "Never serve a banned product," regardless of remaining TTL.

### 10.3. Post-Rollout Evaluation

Compare under identical datasets and spiky traffic:

| Metric | Cache-Aside 60s TTL | SWR 60s + 300s | How to Evaluate |
|---|---|---|---|
| p95/p99 latency at expiry | Spikes when requests miss together | Remains low inside stale window | Measure directly with k6/JMeter or similar load tool |
| PostgreSQL QPS when hot keys expire | Risk of sharp bursts | Bounded if single-flight/leases work | Track origin query counts |
| Stale response ratio | Lower when only fresh data served | Intentionally non-zero | Must stay inside freshness SLA and UI rules |
| Concurrent background refreshes | No dedicated refresh path | Capped per key and globally | Track lock contention, executor depth |
| Redis RAM cost | Keys live shorter | Higher because keys live to hard TTL | Check memory, evictions, and eviction policy |

These are architectural expectations, **not benchmark numbers**. SWR does not automatically lower origin QPS if every stale read spawns a refresh, dedupe breaks, or cold keys get refreshed needlessly. Always validate both performance and **data correctness** empirically.

## 11. Mandatory Tests Before Production Rollout

| Test Case | Input Conditions | Expected Result |
|---|---|---|
| Fresh hit | `now` before `freshUntil` | Returns cache, spawns zero refreshes |
| Stale hit | `now` past soft expiry, before hard expiry | Returns cache immediately, schedules at most one valid refresh |
| Hard expired | `now ≥ staleUntil` or Redis key gone | Does not return stale; triggers load/fallback |
| 1,000 concurrent stale reads on 1 key | Multiple JVMs reading together | Refreshes do not scale with request count; origin stays protected |
| 1,000 concurrent hard misses | Lock holder still loading | Bounded waiting, no infinite blocking, fallback/timeout works |
| Refresh returns `500` | Stale copy still valid | Serves stale until hard expiry, logs error and backs off; never extends TTL |
| Refresh loses lease mid-flight | Worker A stalls, B takes lease | A neither deletes B's lock nor overwrites newer version |
| Origin update + invalidation mid-refresh | Revision 813 arrives after 812 | Revision 812 never resurrects on the active key |
| Early Redis eviction | Key evicted before hard TTL | App handles miss cleanly; never assumes stale copy persists |
| Product deletion / permission revocation | Origin commits banned state | Stale cache never exposes or publishes revoked data |
| Clock skew | Two JVMs with skewed clocks | Verify policies use reliable timestamps/versions without breaching age cap |
| Two layers: CDN + Redis | CDN has own `stale-while-revalidate` | Combined end-to-end staleness stays within SLA |

For time-dependent tests, inject fake clocks in unit tests and test against real Redis in integration suites. Cover Redis replicas, Redis Cluster, and origin disconnects if deployed; slot distribution, replica lag, and client connections all impact refresh visibility.

### 11.1. Frequent Implementation Bugs

- **Setting Redis TTL equal to fresh TTL:** by the time the stale window begins, Redis has already deleted the value.
- **Resetting TTL on stale hits or failed refreshes:** turns a bounded stale window into infinite staleness.
- **Omitting single-flight/leases:** every stale request hits the origin, defeating SWR's database protection.
- **Locking without version checks:** slow refreshes overwrite recently invalidated or updated data.
- **Ignoring origin lag:** a freshly fetched response from a lagging replica is already stale.
- **Putting sensitive data in shared cache:** missing tenant/user/permission scope leaks data across users.
- **Unbounded refresh queues:** balloons memory, starves thread pools, and delays updates past hard expiry.
- **Assuming AOF/RDB/replication guarantees freshness:** persistence aids Redis recovery, not origin freshness.
- **Using stale prices or stock for checkout:** transactional steps must re-verify against the authoritative origin.

## 12. Hands-On Exercise

An ordering system uses Java, PostgreSQL, and Redis. The product display API uses fresh TTL = 90 seconds and stale window = 4 minutes. A cache update succeeds at **14:00:00**. At **14:02:15**, 200 concurrent requests hit the same key while the origin lags by 2 seconds. At **14:05:10**, another request arrives while the origin is still failing. At exactly **14:05:20**, Redis evicts the key.

Answer the following:

1. Until when is the entry fresh, and when does it **hard expire**? What should the 14:02:15 requests return?
2. At 14:05:10, may the app return the original cached value? If refreshes keep failing, what happens after hard expiry?
3. At 14:05:20, once evicted, how must the system respond even though logical hard expiry lies in the future?
4. How do `SET NX PX` and a bounded executor keep 200 requests from firing 200 PostgreSQL queries?
5. A refresh worker fetched revision 101 before the product updated to revision 102 and finishes late after invalidation. How do you stop revision 101 from overwriting revision 102?
6. Should this stale price be used to charge payment and finalize an order? Why or why not?

**Answer hints:** fresh until 14:01:30; stale allowed from 14:01:30 **until before 14:05:30** (90s + 240s = 330s). Hence 14:02:15 and 14:05:10 fall inside the stale window, allowing stale reads and policy-driven refresh attempts. At 14:05:20, eviction leaves no stale value despite future logical expiry; treat as a hard miss. Past 14:05:30, never serve the 14:00:00 copy under the SWR contract. Use local single-flight + Redis lock + bounded executor + version watermark/generation keys to prevent races. Checkout pricing must be verified at the origin.

## 13. Key Takeaways and Application

- **SWR = bounded stale serving + background refresh.** The staleness cap is part of the data contract, not an accidental side effect of Redis TTL.
- Implement **soft expiry** in metadata and **hard expiry** via Redis TTL plus application-side checks. `freshTTL + staleWindow` sets max fetch age in the basic model.
- Stampede protection must cover both stale hits and hard misses via single-flight, Redis leases, bounded waiting, timeouts, and backoff.
- Locks coordinate refreshes; **revisions/generations and proper invalidation** protect newer data from stale overwrites.
- Decide stale eligibility from business impact; never use stale data to bypass authorization, revocations, idempotency, or transaction validation.
- Validate rollouts with latency, origin QPS, fresh/stale/miss ratios, data age, refresh errors, Redis memory, and race/recovery tests.
