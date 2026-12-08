# Absolute TTL, Sliding Expiration, and Refresh-Ahead in Redis

In cache design, deciding when cached entries expire is just as important as choosing what to store. A Redis key can expire after a fixed interval, be extended on each valid access, or be refreshed proactively before expiration. These three approaches affect data freshness, latency, origin system load, and memory usage differently.

This lesson focuses on Redis used as a cache for application data, user sessions, configuration, and hot datasets. Examples use String keys for clarity, though key-lifetime principles apply equally to Hash, Set, Sorted Set, and other Redis structures. The goal is to pick the right policy and implement it without accidentally preserving stale data or flooding the origin with concurrent queries.

## 1. Distinguishing Lifetime from Data Trustworthiness

**TTL (time to live)** is the remaining duration before Redis considers a key expired. TTL answers *how long does the key stay alive?*, whereas a refresh policy answers *is the current value still fresh enough to use?* Those two questions can have different answers.

For instance, a cached product price has a 5-minute TTL. After 4 minutes, the key still exists, yet the origin price may already have changed. Conversely, data might still be valid after 20 minutes yet be deleted from Redis because memory ran low and the eviction policy removed the key.

| Policy | When Expiration or Refresh Happens | Behavior on Read | Best Fit |
|---|---|---|---|
| **Fixed TTL / absolute expiration** | Deadline fixed at write time; not shifted by reads | Normal read, no extension | Product catalogs, computed results, promo codes with end times |
| **Sliding expiration (sliding TTL)** | Expires after a period of *inactivity* | Valid access extends remaining lifetime | Active sessions, temporary user-bound state |
| **Refresh-ahead** | Proactively fetches fresh data as key nears expiry | Usually returns current cached value and refreshes asynchronously | High-read data with expensive origin queries needing smooth latency |

**Distinguish two common meanings of "absolute TTL":**

- *Fixed TTL from write time*: writing with `EX 300` expires the key 300 seconds after that write. `GET` calls do not shift this deadline.
- *Absolute expiration timestamp*: writing with `EXAT <epoch-seconds>` or `PXAT <epoch-milliseconds>` expires the key at a specific wall-clock time. This fits when all copies must obey one shared cutoff, such as when a promotion ends.

A fixed TTL also creates a deadline after writing. The difference is `EX` takes a **duration**, whereas `EXAT` takes a **point in time**. Avoid using `EX` to enforce a shared wall-clock cutoff when multiple machines may populate the cache at different times.

## 2. Fixed TTL and Absolute Expiration Timestamps

### 2.1. Creating a Key with a Fixed TTL

```redis
SET cache:product:42 '{"id":42,"price":199000}' EX 300
TTL cache:product:42
GET cache:product:42
TTL cache:product:42
```

`SET ... EX 300` sets a 300-second TTL atomically upon writing. `GET` only reads data; it never extends TTL. If written at 12:00:00, the key expires around 12:05:00. Whether read once or 10,000 times during that window, the deadline stays fixed unless another command alters the key or its TTL.

For a shared deadline—say epoch `1893456000` corresponding to 2030-01-01 00:00:00 UTC—write:

```redis
SET campaign:new-year-2030 '{"enabled":true}' EXAT 1893456000
```

Common Redis lifetime commands and options:

| Command or Option | Meaning |
|---|---|
| `SET key value EX n` | Expires `n` seconds after write |
| `SET key value PX n` | Expires `n` milliseconds after write |
| `SET key value EXAT t` | Expires at Unix timestamp `t` in seconds |
| `SET key value PXAT t` | Expires at Unix timestamp `t` in milliseconds |
| `EXPIRE key n` / `PEXPIRE key n` | Sets a duration-based expiration on an existing key |
| `EXPIREAT key t` / `PEXPIREAT key t` | Sets a timestamp-based expiration on an existing key |
| `TTL key` / `PTTL key` | Reads remaining lifetime in seconds / milliseconds |
| `PERSIST key` | Removes expiration; use only when a key should truly have no TTL |

`EXAT` and `PXAT` rely on Unix timestamps, requiring synchronized clocks and consistent timezone conversion. If the timestamp is already in the past, the key is treated as expired immediately. For legal or strict business cutoffs, enforce the deadline in business logic rather than relying solely on key presence in cache.

### 2.2. Operational Characteristics to Know

- `TTL` returns `-2` when the key does not exist, `-1` when it exists with no expiration, and remaining seconds otherwise. `PTTL` follows the same convention in milliseconds. An unexpected `-1` often indicates a cache write omitted its TTL.
- Redis expires keys both lazily on access and actively via background cleanup. Physical memory reclamation can lag slightly, though reads will not return keys past Redis's clock expiration.
- Plain `SET key value` **replaces the value and strips the old TTL** unless you specify a new expiration or `KEEPTTL`. Every `SET` update must deliberately choose its TTL behavior.
- TTL does not guarantee survival until expiration. Redis may still evict entries early when reaching memory limits.
- Modifying or deleting origin data usually requires **proactive cache invalidation** (`DEL` or versioning). Waiting for TTL alone lets users keep seeing stale values for the remainder of the window.

### 2.3. When to Choose Fixed TTL

Choose fixed TTL when frequent reads do not make cached data any fresher. Product prices, cached permissions, mutable configs, and external API responses typically fit here. Base TTL on mutation rate and staleness tolerance, not purely on read volume.

For example, product metadata tolerating a 5-minute lag can use a 300-second TTL paired with cache deletion on price-update events. Displayed prices can be cached briefly, while actual checkout totals must be recalculated or verified during order placement.

## 3. Sliding TTL: Expiring After Inactivity

With sliding TTL, every qualifying *active* access shifts the deadline to `access time + idle window`. With a 30-minute idle window, an actively used session can stay alive for hours; after 30 minutes of no qualifying activity, it expires.

Timeline example:

```text
12:00  Create session, TTL = 30 min   -> deadline 12:30
12:20  Valid activity                 -> deadline 12:50
12:45  Valid activity                 -> deadline 13:15
13:15  No new activity                -> session expires
```

### 3.1. Atomic Read and Extend with GETEX

For String keys on Redis 6.2+, `GETEX` returns the value and updates expiration in **one atomic command**:

```redis
SET session:user:42 '{"userId":42,"role":"viewer"}' EX 1800
GETEX session:user:42 EX 1800
TTL session:user:42
```

Each successful `GETEX ... EX 1800` grants a new 30-minute window. If the key already expired, it returns nil and does not recreate the session. Because `GETEX` mutates TTL metadata, it has write side effects; invoke it only on requests permitted to extend session lifetime.

Do not carelessly chain `GET key` followed by `EXPIRE key 1800`. Two separate commands leave a gap where another request may delete, replace, or recreate the key between them. For Hashes or other structures where `GETEX` does not apply, a Lua script can combine the read and `EXPIRE` atomically, weighing the read cost.

### 3.2. Sliding TTL and Maximum Session Lifetime Are Distinct Requirements

Session management often requires satisfying both simultaneously:

1. **Idle timeout**: expires after 30 minutes of inactivity.
2. **Absolute timeout**: even with continuous activity, expires at most 8 hours after login.

Calling only `GETEX session EX 1800` lets periodic requests extend a session forever. Compute the capped deadline instead:

```text
idleTimeout = 30 minutes
absoluteDeadline = loginTime + 8 hours
nextDeadline = min(currentTime + idleTimeout, absoluteDeadline)
GETEX session:<id> EXAT <nextDeadline_unix_seconds>
```

`absoluteDeadline` must be authenticated or tamper-protected and kept consistent across requests. Account for clock skew between application servers and Redis. In security-critical auth flows, the auth layer must still enforce absolute session limits and revocation; Redis TTL is only one enforcement layer.

**Which activities should extend a session?** User-initiated page requests may qualify, whereas automated background polling, telemetry, or health checks typically should not. If every read extends the TTL, an idle browser tab can keep a session alive indefinitely. Define this business rule before choosing Redis commands.

### 3.3. Limitations of Sliding TTL

Sliding TTL keeps frequently accessed keys alive longer than expected. If origin data mutates without invalidation, "hot" keys can serve stale data indefinitely. Never use plain sliding TTL for prices, inventory, permissions, or data with strict staleness ceilings. Furthermore, extending TTL on every read adds state-mutation load to Redis and replication traffic.

## 4. Refresh-Ahead

Refresh-ahead **proactively fetches a new version while the existing cached copy is still usable**, typically shortly before expiration. The goal is to prevent the first request after TTL expiry from stalling on a slow database or API query.

Suppose a key has a 300-second TTL and origin loading takes 200 ms. When remaining lifetime drops below 60 seconds, a request triggers a background refresh while still returning the current cached value. Once loaded, the worker swaps in the new value and resets TTL. If loading fails, the old entry survives until its current deadline, after which misses follow the normal miss path.

```mermaid
flowchart TD
    A[Cache read request] --> B{TTL Policy}
    B -->|Fixed| C[GET: return value or miss]
    B -->|Sliding| D[GETEX: read and extend]
    B -->|Refresh-ahead| E[GET and inspect PTTL]
    E --> F{Key exists and nearing expiry?}
    F -->|No| G[Return read result]
    F -->|Yes| H[Return current data]
    H --> I[Enqueue background refresh]
    I --> J{Acquired refresh lock?}
    J -->|No| K[Another worker handles it]
    J -->|Yes| L[Read data from origin]
    L --> M{Load succeeded and still owner?}
    M -->|Yes| N[Write new data with new TTL]
    M -->|No| O[Record error, keep fallback policy]
```

### 4.1. How Early Should Refresh Trigger?

A simple threshold starts refreshing when `PTTL <= 60_000` ms on a 300-second TTL. Base the threshold on origin response time, worker queue delay, and load variance. Refreshing too early wastes origin queries; refreshing too late lets the key expire before the new value arrives.

Not every expiring key deserves proactive refresh. For rarely accessed keys, letting the next read take a normal miss is cheaper. Combine conditions in practice: `low remaining TTL` **and** `active request arriving or key in hot set`. If many keys share the same write time and TTL, they may trigger refreshes simultaneously. Adding **jitter** to write TTLs or refresh thresholds spreads load, provided jitter never pushes TTL past hard business deadlines.

Checking a String cache's state:

```redis
SET cache:catalog:sku:42 '{"stock":10,"price":199000}' EX 300
GET cache:catalog:sku:42
PTTL cache:catalog:sku:42
```

`GET` followed by `PTTL` are two separate commands. They suffice as an advisory *hint* to trigger refresh, though the TTL can change before the worker starts. Never build atomic overwrite conditions solely on this pair.

### 4.2. Preventing Cache Stampedes with Single-Flight and Bounded Locks

If 1,000 requests see a key nearing expiry, they must not fire 1,000 heavy origin queries. Using a shared Redis instance, coordinate per key with a short-lived lock:

```redis
SET lock:cache:catalog:sku:42 worker-token-123 NX PX 15000
```

`NX` creates the lock only if absent; `PX 15000` caps lock lifetime at 15 seconds so a crashed worker does not block future refreshes permanently. Only the worker receiving `OK` loads from the origin. Other requests keep reading the still-valid cache entry.

**Never run an unconditional `DEL` on the lock.** If worker A stalls past the lease duration, worker B can acquire a fresh lock. When A resumes, a bare `DEL` deletes B's lock. Use a unique random token per lock acquisition and verify ownership atomically before deleting.

Similarly, to stop expired worker A from overwriting worker B's newer result, combine ownership check, cache write, and lock deletion in one Lua script:

```lua
-- KEYS[1]: lock:cache:catalog:sku:42
-- KEYS[2]: cache:catalog:sku:42
-- ARGV[1]: current worker token
-- ARGV[2]: new JSON value
-- ARGV[3]: new TTL (positive integer seconds)
if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0 -- lock lost or held by another worker
end

redis.call('SET', KEYS[2], ARGV[2], 'EX', tonumber(ARGV[3]))
redis.call('DEL', KEYS[1])
return 1
```

This illustrates **lock-owner-conditional cache publication**, not a complete refresh subsystem. Your code must generate unguessable tokens, check results of both lock acquisition and script execution, handle origin errors, bound background job queues, and verify tokens when releasing locks on failure. Size the lock lease to realistic execution times; jobs exceeding the lease need token-verified lease renewal or must accept rejection upon expiry.

Under Redis Cluster, keys in the same Lua script must map to the **same hash slot**. Use shared hash tags for cache and lock keys, such as `cache:{catalog:sku:42}` and `lock:{catalog:sku:42}`.

Equally important: locks coordinate only workers following the same lock protocol. Suppose a job reads version 5, the origin updates to version 6 and deletes the cache, and then the stale job writes version 5 back. Unless update and refresh paths share versioning rules, stale data can still reappear. For sensitive cases, compare monotonically increasing version/generation numbers before writing or coordinate invalidation with write ownership.

### 4.3. Refresh-Ahead vs. Stale-While-Revalidate

**Refresh-ahead** aims to load fresh data *before physical TTL expires*. If refresh fails and the cache expires, the next request blocks on reload or uses fallback.

**Stale-while-revalidate** permits serving data *past its fresh window (soft TTL)* during a grace window while refreshing asynchronously. Distinguish:

- `freshUntil`: past this time, data is stale and should trigger refresh.
- `hardUntil`: past this time, stale copies must never be served.
- Physical Redis TTL: must cover the full grace window through `hardUntil`, though key presence in Redis **does not imply permission to return it to users**.

For instance, weather data might have a 300s soft TTL, 60s grace, and 360s hard TTL. Between seconds 300 and 360, stale values may be served alongside background refresh per app rules. For authorization, checkout pricing, or high-impact data, avoid serving past soft expiry without explicit business approval.

## 5. Suggested Flow for Java Applications

Java services can implement this with Lettuce, Jedis, or an equivalent Redis client. Below is **pseudocode** showing the flow, independent of specific client APIs:

```text
readWithRefreshAhead(key):
    value = redis.GET(key)

    if value exists:
        remainingMs = redis.PTTL(key)  // advisory signal for refresh only
        if 0 < remainingMs <= refreshThresholdMs:
            enqueueRefreshIfNeeded(key) // deduplicate, do not block on worker
        return value

    // Cache miss: use single-flight or load-limiting mechanism
    return loadWithMissProtection(key)

backgroundRefresh(key):
    token = randomUniqueToken()
    if redis.SET(lockKey(key), token, NX, PX, leaseMs) != OK:
        return

    try:
        newValue = querySourceOfTruth(key)
        if newValue is valid:
            atomicPublishIfLockOwner(lockKey(key), key, token,
                                     newValue, ttlSeconds)
    finally:
        unlockOnlyIfTokenStillMatches(lockKey(key), token)
```

In production, `enqueueRefreshIfNeeded` must deduplicate so duplicate tasks for the same key do not flood the queue. Miss loading must bound concurrent origin calls and handle failed lock acquisition via bounded wait, controlled errors, or approved fallbacks. `SET ... NX PX` and the conditional publish script prevent expired workers from overwriting newer results.

Never make network calls to databases from inside Redis Lua; Lua is solely for brief, atomic Redis operations. Database queries always execute outside Redis. Under Redis Cluster, keep keys touched by atomic scripts in the same slot as noted above.

## 6. Choosing a Strategy by Data Type

| Scenario | Recommended Strategy | Rationale and Conditions |
|---|---|---|
| Slowly changing catalog | Fixed TTL 5–30 min, invalidate on update | High read traffic does not make stale entries fresher |
| Display prices and stock | Short fixed TTL, event-driven invalidation | Re-verify at origin during transactions; never treat cache as sole authority |
| Login sessions | Sliding TTL on valid user activity + absolute timeout | Enforces both inactivity cutoff and max session lifespan |
| Config with fixed effective time | `EXAT`/`PXAT` to deadline + change-event listeners | Writes at different times still share one expiration cutoff |
| Heavily read public profiles or leaderboards | Fixed TTL + refresh-ahead + single-flight + jitter | Prevents mass cache misses and smooths tail latency |
| Data from a slow upstream service | Refresh-ahead; consider soft/hard TTL if staleness allowed | Cuts read latency while bounding maximum staleness |
| Permissions, revocable tokens | Short lifetime, proactive invalidation, origin checks as needed | Avoid extending sensitive validity with sliding TTL |

Table numbers are **initial baselines for experimentation**, not rigid rules. Five minutes may suit product names yet be far too long for inventory changing every second.

## 7. Common Design Mistakes

### 7.1. Confusing Sliding TTL with Data Refresh

`GETEX` only extends the lifetime of the **existing cached value**; it never calls the database for updates. If the cache holds an outdated product price, every `GETEX` keeps that stale price alive longer. Use refresh-ahead or invalidation when the goal is keeping values current.

### 7.2. Stripping TTL Unintentionally with SET

```redis
SET cache:product:42 '{"price":199000}' EX 300
SET cache:product:42 '{"price":189000}'
TTL cache:product:42
```

The second `SET` clears the TTL, so `TTL` returns `-1`. To preserve the prior deadline, use `SET ... KEEPTTL`; if writing a fresh snapshot, explicitly set a new TTL. Decide intentionally whether updating data resets its lifetime or respects the old deadline.

### 7.3. Too Many Keys Expiring Simultaneously

Tens of thousands of keys bulk-loaded with `EX 300` can trigger a massive miss or refresh wave 5 minutes later. Spread TTLs with jitter inside business limits, paired with single-flight, bounded origin concurrency, and selective refresh focused on genuinely hot keys.

### 7.4. Treating a Redis Lock as a Freshness Guarantee

Locks curb duplicate work and guard refresh write ownership. They do not automatically resolve origin mutations, out-of-order arrivals, or concurrent invalidations. Where strong consistency matters, add version/generation comparisons and enforce clear source-of-truth boundaries.

### 7.5. Conflating Expiration with Eviction

A key with a 300-second TTL can still disappear early if Redis runs low on memory. Cache misses must be handled as normal events with controlled reload and load-shedding paths. If values must never be lost, store them in durable origins; Redis cache is an acceleration tier.

## 8. Observability, Testing, and Tuning

To verify your policy hits targets, monitor both Redis and the origin service:

| Metric | Question to Answer |
|---|---|
| Cache hit rate / miss rate | Does the cache actually offload origin reads? |
| Read p95/p99 latency | Do requests stall during misses or near expiration? |
| Refresh success / failure rate | Are new copies ready before keys expire? |
| Duplicate refreshes, lock contention | Is single-flight preventing redundant jobs? |
| Origin database/API load and latency | Does refresh-ahead create excessive or spiky background load? |
| Served data age | Is stale data exceeding allowed bounds? |
| `expired_keys`, `evicted_keys`, memory usage | Are keys expiring normally or being evicted early for RAM? |

Test suites should cover at least these cases:

1. **Fixed TTL**: write with `EX 300`, read repeatedly, confirm TTL keeps counting down; `SET` updates intentionally retain or reset TTL.
2. **Sliding TTL**: `GETEX` extends live keys; expired keys return nil; background requests do not extend sessions if disallowed.
3. **Absolute cap**: continuous activity never extends a session past `absoluteDeadline`.
4. **Successful refresh**: near expiry, reads still return current data while a worker loads fresh data and resets TTL.
5. **Failed refresh or stalled worker**: requests do not trigger a query storm, lock expires cleanly, and an expired worker cannot overwrite newer data.
6. **Origin change mid-refresh**: stale result is not republished when versioning rules require preserving the newer version.
7. **Redis eviction / concurrent misses**: system stays bounded with deterministic fallback behavior.

Use `TTL`, `PTTL`, `GET`, `GETEX`, and application logs to verify lifetime logic in staging. Automated tests need not wait real minutes: configure short test TTLs or inject controllable clocks. In load tests, burst requests to the same key both just before and right after expiration.

## 9. Decision Rules

Start from **maximum acceptable staleness** and **what an access means**:

- If reads do not alter freshness requirements, use fixed TTL or absolute expiration timestamps, paired with invalidation on early source updates.
- If the goal is expiring idle state, use sliding TTL; for user sessions, combine with an absolute lifetime cap.
- If data sees heavy reads and slow origin reloads, pair fixed TTL with refresh-ahead and per-key single-worker coordination.
- If serving stale data during origin outages is required, explicitly define soft TTL, hard TTL, and stale-eligible data classes. Keeping keys in Redis longer does not automatically create a safe stale-serving policy.

A solid cache design specifies **when entries expire**, **who may extend or refresh them**, **how duplicate refreshes are prevented**, and **what happens when Redis or the origin fails**. Only then does Redis lower latency without compromising data correctness.
