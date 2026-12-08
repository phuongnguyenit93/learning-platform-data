# Cache Stampede and Single-Key Refresh Coordination in Redis

In cache design, a single value is often shared by many requests while the origin needs to be queried only once per refresh cycle. A **cache stampede** occurs when many requests simultaneously see a key expire or missing and all rush to query the backing database or service to rebuild it. Redis handles high read throughput effortlessly, yet shifting thousands of requests onto a database in a short burst can overwhelm the origin.

This lesson focuses on **coordinating single-key cache refreshes**: at any moment, only one actor actively rebuilds data for that key; other actors wait with a bounded budget, read usable stale data, or receive a controlled overload response per policy. The scope covers Redis as a key–value store with TTL, command atomicity, Lua scripts, distributed deployments, and Java applications.

## 1. Understanding the Stampede Phenomenon

Suppose `product:{42}:data` holds product info read at 2,000 requests/second. Rebuilding the record from the database takes 250 ms. When the key expires without coordination, concurrent queries hitting the database during one rebuild interval roughly equal:

```text
2,000 requests/second × 0.25 seconds ≈ 500 database queries
```

500 is an estimate assuming uniform arrivals and constant query time. In reality, connection pool contention, timeouts, and retries slow queries further, causing even more requests to pile up. Even when every individual request follows correct cache-aside logic, the system as a whole can destabilize.

Typical sequence:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Redis
    participant DB as Database
    A->>R: GET product:{42}:data
    B->>R: GET product:{42}:data
    R-->>A: nil (TTL expired)
    R-->>B: nil (TTL expired)
    A->>DB: SELECT product 42
    B->>DB: SELECT product 42
    DB-->>A: data
    DB-->>B: data
    A->>R: SET data + TTL
    B->>R: SET data + TTL
```

With 500 concurrent queries, the database repeats identical work; the final `SET` can also overwrite fresher data published by another worker.

Distinguishing related phenomena:

| Phenomenon | Primary Cause | Primary Protection |
| --- | --- | --- |
| **Cache stampede** (thundering herd) | Many requests miss **one key** simultaneously, usually a hot key | Request coalescing, per-key refresh lock, controlled stale serving |
| **Cache avalanche** | Many keys expire together or Redis goes unavailable | TTL jitter, staggered refresh schedules, origin load limits |
| **Cache penetration** | Continuous queries for keys absent in the origin | Short-TTL negative caching, input validation, rate limiting |
| **Hot key** | One key receives disproportionate read/write traffic | Traffic monitoring, read offloading, write coordination, payload size control |

A hot key with an active TTL serves fine; stampedes strike the moment it transitions to a miss. Increasing Redis throughput or extending cache lifetimes alone does not eliminate refresh-time spikes.

## 2. Defining Requirements Before Picking a Solution

For each dataset, establish these boundaries:

- **Required freshness:** prices, balances, permissions, or order statuses may demand tighter freshness than product descriptions.
- **Is serving stale data allowed:** catalog listings may tolerate 30 seconds of lag, whereas revoked permissions must never be granted from stale entries.
- **Origin query duration:** use p95/p99, including connection pool wait and network transit.
- **Tolerable origin load:** one rebuild per key, concurrent expiring keys, and total DB QPS ceiling.
- **Deployment scale:** single JVM versus multiple instances/pods needing coordination.
- **Failure policy:** when refresh fails, whether to serve stale, wait longer, return a retryable rejection, or return a business error.

Three primary mechanisms often used together:

| Mechanism | Miss Behavior | Coordination Scope | Trade-offs |
| --- | --- | --- | --- |
| **In-process singleflight** | One load per key for concurrent requests in one JVM | Single process | Multiple pods can still load concurrently |
| **Per-key distributed lock** | One pod refreshes; others wait with a bounded budget | Across pods sharing Redis | Needs lease, owner token, timeouts, and error handling |
| **Stale-while-revalidate (SWR)** | Returns stale value immediately; one actor refreshes in background | One or more pods per lock mechanism | Needs explicit stale cutoff, accepts bounded staleness |

Usually, **coalesce requests per JVM** and combine with cross-pod coordination. When staleness is permitted, SWR prevents most requests from blocking on the database.

## 3. Coordination Protocol Using a Redis Lock

Separate the data key and the refresh lock key:

```text
product:{42}:data          -> Product JSON, ~12–18 min TTL
product:{42}:refresh-lock  -> unique token string, 5s TTL
```

`{42}` is a **hash tag**. In Redis Cluster, keys sharing identical brace contents map to the same hash slot. This is necessary when a Lua script operates atomically on both the data key and lock key. Other products like `{43}` still distribute across slots normally.

Lock-coordinated cache-aside flow:

1. Read `data`. If present and valid, return immediately.
2. On miss, try acquiring refresh ownership atomically: `SET lockKey randomToken NX PX leaseMs`.
3. **If lock acquired**, re-read `data` (double-check). This handles the case where another actor populated the cache between your initial miss and acquiring the lock.
4. If still missing, only the lock holder queries the database. After loading, write the cache **only if the token is still the current owner**, then release the lock inside the same Lua script.
5. **If lock not acquired**, wait briefly and re-read `data` with jittered backoff. Once wait budget expires, serve valid stale data if available; otherwise return a controlled overload response instead of letting all requests hit the database.

```mermaid
flowchart TD
    A["Request reads a key"] --> B{"Valid data in cache?"}
    B -- Yes --> C["Return cache"]
    B -- No --> D{"SET lock NX PX succeeded?"}
    D -- Yes --> E{"Double-check shows data?"}
    E -- Yes --> F["Return cache and release lock"]
    E -- No --> G["Load from origin"]
    G --> H["Lua: check token, publish, release lock"]
    H --> I["Return loaded data"]
    D -- No --> J["Bounded wait + re-read"]
    J --> K{"Value appeared?"}
    K -- Yes --> C
    K -- No --> L["Valid stale or overload response"]
```

### 3.1. Why Tokens and Lease Timeouts Are Mandatory

Never run bare `SETNX` and forget TTL: a crashed process would leave the lock orphaned forever. `SET ... NX PX ...` **atomically** claims ownership and sets a bounded lease.

The token must be unique per lock attempt (e.g., a fresh UUID). Never release a lock with unconditional `DEL`. Dangerous failure scenario:

1. Request A acquires the lock with a 5-second lease and stalls for 6 seconds.
2. A's lease expires; Request B acquires a new lock.
3. A resumes, calls bare `DEL lockKey`, and deletes B's active lock.
4. Request C acquires the lock, resulting in multiple concurrent rebuilds.

Unlock via Lua comparing tokens:

```lua
-- KEYS[1]: lock key; ARGV[1]: token owned by this request
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Safety requires **verifying ownership on cache write too**. If A lost its lease and returned late with older data, A must not overwrite B's fresher value. Publish script:

```lua
-- KEYS[1]: data key
-- KEYS[2]: lock key (same hash slot as data key)
-- ARGV[1]: owner token
-- ARGV[2]: cache payload
-- ARGV[3]: data TTL in milliseconds, > 0
if redis.call('GET', KEYS[2]) ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'PX', ARGV[3])
redis.call('DEL', KEYS[2])
return 1
```

This script runs atomically on Redis: either the caller still owns the lock and publishes data, or it leaves the cache untouched. Size lock TTL to p99 load duration plus margin. Too short a TTL lets multiple loaders overlap while work is still running; too long delays recovery when a holder crashes. Queries with unbounded runtime need timeouts or token-verified lease renewal.

**Consistency boundary:** a leased Redis lock does not replace database transactions. Under failover, network partitions, or concurrent origin mutations, duplicate work or stale reads can still occur. When strict write ordering is required, enforce version/fencing checks at the authoritative destination (e.g., `WHERE version = expectedVersion` in SQL). The Lua token check above guards **cache against expired lock holders**, not every side effect as exactly-once.

## 4. Java Example: Single-Key Refresh Across Multiple Instances

This example uses **Java 17+**, Spring Data Redis, and `StringRedisTemplate`. The repository is represented as `Supplier<String>` returning product JSON or `null` if absent. Real applications should extract a repository interface and use a typed JSON serializer; this keeps focus on coordination.

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class ProductCache {
    // Marker must differ from any valid JSON object returned by repository.
    private static final String ABSENT = "__NO_SUCH_PRODUCT__";
    private static final Duration LOCK_LEASE = Duration.ofSeconds(5);
    private static final long WAIT_BUDGET_MS = 1_200L;

    private static final DefaultRedisScript<Long> PUBLISH_IF_OWNER = lua("""
        if redis.call('GET', KEYS[2]) ~= ARGV[1] then
            return 0
        end
        redis.call('SET', KEYS[1], ARGV[2], 'PX', ARGV[3])
        redis.call('DEL', KEYS[2])
        return 1
        """);

    private static final DefaultRedisScript<Long> RELEASE_IF_OWNER = lua("""
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """);

    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String getProductJson(long productId, Supplier<String> loadFromDb) {
        // Hash tag keeps both keys in the same slot in Redis Cluster.
        String tag = "{" + productId + "}";
        String dataKey = "product:" + tag + ":data";
        String lockKey = "product:" + tag + ":refresh-lock";

        String cached = redis.opsForValue().get(dataKey);
        if (cached != null) {
            return decode(cached);
        }

        String token = UUID.randomUUID().toString();
        Boolean acquired = redis.opsForValue()
            .setIfAbsent(lockKey, token, LOCK_LEASE);

        if (Boolean.TRUE.equals(acquired)) {
            try {
                // Another worker may have refreshed right before lock acquisition.
                String secondRead = redis.opsForValue().get(dataKey);
                if (secondRead != null) {
                    return decode(secondRead);
                }

                String loadedJson = loadFromDb.get();
                String payload = loadedJson == null ? ABSENT : loadedJson;
                // Present key: randomized 12–18 min TTL.
                // Missing key: short 30s negative cache TTL.
                long ttlMs = loadedJson == null
                    ? 30_000L
                    : ThreadLocalRandom.current()
                        .nextLong(12 * 60_000L, 18 * 60_000L + 1);

                // If lease expired, script returns 0 and skips cache write.
                Long published = redis.execute(
                    PUBLISH_IF_OWNER,
                    List.of(dataKey, lockKey),
                    token,
                    payload,
                    Long.toString(ttlMs)
                );

                // Even if published == 0, freshly loaded result may still satisfy
                // the current request depending on API freshness policy.
                return loadedJson;
            } finally {
                // Safe even if publish script already deleted the lock.
                redis.execute(RELEASE_IF_OWNER, List.of(lockKey), token);
            }
        }

        // Contention losers never hit the database directly.
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(WAIT_BUDGET_MS);
        while (System.nanoTime() < deadline) {
            String value = redis.opsForValue().get(dataKey);
            if (value != null) {
                return decode(value);
            }

            try {
                Thread.sleep(ThreadLocalRandom.current().nextLong(40, 81));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted while waiting for cache", e);
            }
        }

        // Map to HTTP 503/429 + Retry-After at API tier per context.
        throw new CacheRefreshBusyException(
            "Product cache is being refreshed: " + productId
        );
    }

    private static String decode(String payload) {
        return ABSENT.equals(payload) ? null : payload;
    }

    private static DefaultRedisScript<Long> lua(String source) {
        DefaultRedisScript<Long> script = new DefaultRedisScript<>();
        script.setScriptText(source);
        script.setResultType(Long.class);
        return script;
    }

    public static final class CacheRefreshBusyException
            extends RuntimeException {
        public CacheRefreshBusyException(String message) {
            super(message);
        }
    }
}
```

Service invocation example:

```java
String productJson = productCache.getProductJson(
    42L,
    () -> productRepository.fetchProductJson(42L)
);
```

Key integration notes:

- `loadFromDb` must only **read or build cached data**, never execute payments, credit balances, or place orders. Lease expiry can allow overlapping loads in failure cases; operations with side effects require independent idempotency and transactional constraints.
- `WAIT_BUDGET_MS` (1,200 ms) and `LOCK_LEASE` (5 s) are **illustrative values**. Measure actual p99 load times; if normal loads take longer than the wait budget, waiters fail with 503/429 while the holder is still working.
- Returning `loadedJson` when `published == 0` is safe only if that DB result still satisfies the current request's freshness policy. For strict freshness, re-read the current version or signal retry.
- The absent marker caches confirmed `null` results for 30 seconds. Never store this marker on DB errors or timeouts: **a query failure does not mean the record does not exist**.
- Enforce timeouts on DB, Redis, and API calls. When Redis goes unreachable, do not fall back all misses to the DB unboundedly; use bulkheads, circuit breakers, and concurrency caps to shield the origin.
- For high intra-JVM concurrency on one key, add `ConcurrentHashMap<Key, CompletableFuture<Value>>` to coalesce threads before touching Redis. Always remove entries on completion or failure so values never outlive TTL.

At the HTTP layer, emit `Retry-After` only with jittered client retry policies. Synchronized client retries can simply recreate the stampede moments later.

## 5. Stale-While-Revalidate: Refresh Without Blocking Requests

Distributed miss locks suit data where stale copies cannot be served or on initial cold fills. For read-heavy content tolerating brief lag, **stale-while-revalidate** (SWR) delivers smoother latency.

Instead of letting Redis purge the entry when refresh becomes due, embed logical expiry timestamps:

```json
{
  "value": {"id": 42, "name": "Keyboard"},
  "freshUntilEpochMs": 1795942800000,
  "staleUntilEpochMs": 1795943100000
}
```

Numbers above illustrate the structure. Serving rules:

| State | Clock Condition | Behavior |
| --- | --- | --- |
| Fresh | `now < freshUntil` | Return data immediately, no refresh |
| Allowed stale | `freshUntil ≤ now < staleUntil` | Return stale data immediately; one actor attempts background refresh |
| Hard expired | `now ≥ staleUntil` or Redis key missing | Stop serving stale; run coordinated cache-miss path |

Set Redis key's physical TTL to cover the **entire stale window** plus a small operational margin; never set physical TTL equal to `freshUntil`, or Redis deletes the key before stale reads can occur.

```mermaid
sequenceDiagram
    participant U as User
    participant S as Service
    participant R as Redis
    participant DB as Database
    U->>S: Read product 42
    S->>R: GET data
    R-->>S: stale but not hard-expired
    S-->>U: Return stale immediately
    S->>R: SET refresh-lock token NX PX ...
    Note over S,R: Only lock holder runs background refresh
    S->>DB: Query fresh version
    DB-->>S: Fresh data
    S->>R: Lua publish-if-owner
```

For asynchronous execution, the request simply **submits a refresh task to a bounded executor/queue** and returns stale data. The worker performs double-check, lock, and publish. Never spawn an unbounded thread per request; cap queue depth, deduplicate per key, and handle queue-full rejections. If refresh fails, retain stale data until `staleUntil`, log metrics, and retry with jittered backoff. Past hard expiry, reject or perform bounded origin loading per freshness policy.

Note that SWR is inappropriate by default for account balances, revoked permissions, or financially/security-sensitive state. Freshness contracts must come from business requirements.

## 6. Reducing Stampede Likelihood and Blast Radius

### TTL Jitter and Refresh-Ahead

If a batch job writes 50,000 keys at 12:00 with an exact 15-minute TTL, all 50,000 expire together at 12:15. Spread TTL around the target instead, e.g., uniformly random over 12–18 minutes. **Jitter desynchronizes expiration across keys**, though it does not stop concurrent traffic from hitting **one very hot key**; that still needs singleflight, locking, or SWR.

For known hot keys, a scheduled job can proactively refresh before expiration (*refresh-ahead*). That job must use the same lock acquisition and version checks to avoid racing live requests or other refreshers. Do not schedule refreshes for cold keys: background work may cost more than caching saves.

### Negative Caching and Retry Surge Control

For keys absent in the DB, cache a short-lived marker (e.g., 30 seconds) so repeated requests for invalid IDs do not hammer the origin. Separate `not found` from connection errors or timeouts. Waiting requests should use jittered sleeps and strict deadlines; once budgets expire, apply backpressure instead of letting thousands of threads hold connections or hammer retries.

### Multi-Tier Load Limits

A per-ID lock resolves contention only for that ID. If thousands of distinct IDs expire closely, lock holders can still saturate the database. Add a global semaphore capping concurrent rebuilds, connection-pool budgets, and origin rate limits. When the origin saturates, prefer allowed stale data or overload rejections per API contract.

## 7. Race Conditions and Failures to Account For

| Scenario | Risk | Handling |
| --- | --- | --- |
| Concurrent misses | Both query DB | `SET NX PX`, double-check after lock acquisition |
| Lock holder crashes pre-publish | Lock blocks refresh | Lease expires automatically; next request acquires lock |
| Load outlasts lease | Old holder overwrites newer holder's result | Lua publish checks token; timeouts or token-checked lease extension |
| Redis failover or network split | Multiple actors may think they hold the lock | Treat locks as best-effort coordination; enforce version/fencing at origin if needed |
| Database errors | Misclassified as "not found" | Negative-cache only confirmed `not found` results |
| Contention losers wait forever | Thread exhaustion, cascading latency | Deadlines, jittered backoff, valid stale fallback, or controlled rejection |
| Origin updated mid-rebuild | Stale snapshot written after change | Version in payload, CAS/version checks, or versioned invalidation |
| Many keys hard-expire together | DB saturated despite 1 loader per key | TTL jitter, selective refresh-ahead, global bulkhead |

Pay special attention to the race between **write/invalidation** and **cache rebuild**:

```text
T1: Loader reads database: product.version = 7
T2: API updates product in database: version = 8
T3: API DELs cache
T4: Loader (still holding refresh lock) SETs cache version = 7
```

A refresh lock token does not prevent this because the loader still holds a valid lock. To prevent version regressions, embed `version` in payloads and allow writes only if the new version is not lower than the current one, coordinating writes/invalidations with versioning. Because T3 deleted the cached key, comparing only against **whatever remains in cache** cannot tell you the latest DB version; you need an authoritative version source or write-path coordination. Alternatively, accept bounded lag with short TTLs and reliable invalidation. Define your consistency target before building.

## 8. Observing and Load-Testing Behavior

Average hit ratio hides stampedes: a system can average a 99% hit ratio while crushing the DB during brief expiry spikes. Track metrics by key family over short windows:

| Metric | Question Answered |
| --- | --- |
| `cache_hit_total`, `cache_miss_total`, `stale_served_total` | How many requests hit fresh, miss, or stale paths? |
| `refresh_started_total`, `refresh_completed_total`, `refresh_failed_total` | How often do origin loads occur and fail? |
| `lock_contended_total`, `lock_acquired_total` | Are many requests contending on one lock? |
| `publish_not_owner_total` | Are leases expiring too often before publish? |
| `refresh_duration_ms` (p50/p95/p99) | Do lease and wait budgets fit origin latency? |
| `cache_wait_duration_ms`, `refresh_busy_total` | How long do users wait or get rejected? |
| DB QPS, active connections, queue depth | Is origin protected rather than bottlenecked? |
| `stale_age_ms`, hard-TTL breach count | Are freshness limits respected? |

Avoid tagging metrics with **arbitrary key IDs** due to cardinality explosion. Tag by key family, service, and status, while tracking top hot keys via sampling or dedicated tooling.

High-value test scenarios:

1. **Single-key burst:** delete a key and send 200–1,000 concurrent requests across pods; under normal operation expect roughly one origin query per refresh cycle, measuring p99 latency and wait-budget timeouts.
2. **Crash:** kill a lock-holding process mid-load; verify lease expiry lets subsequent requests refresh.
3. **Lease expiry:** force loader A past its lease so B refreshes; confirm A neither overwrites B's cache nor deletes B's lock.
4. **Negative cache:** flood requests for a missing ID; verify marker creation, short TTL, and that DB errors are not negative-cached.
5. **Redis outage and slow DB:** inject disconnects/timeouts; confirm concurrency caps, deadlines, and fallback behavior.
6. **Concurrent update:** mutate origin data while a loader rebuilds; verify your versioning/invalidation contract holds.
7. **Redis Cluster:** confirm Lua key pairs map to the same hash slot; test scripts against a real cluster or equivalent setup.

Never aim for "strictly one DB query per miss under all failures." Lease timeouts, crashes, and retries can produce occasional extra loads; the realistic goal is **curbing duplicate queries in normal operation, bounding amplification during failures, and honoring your consistency contract**.

## 9. Solution Matrix by Use Case

| Requirement | Recommended Design |
| --- | --- |
| Single Java instance, fast loads | Local singleflight + TTL with jitter |
| Multi-pod hot key, staleness disallowed | Local singleflight + per-key Redis lock + double-check + bounded wait |
| Read-heavy catalog tolerating 1–5 min lag | SWR with soft/hard TTL + bounded background refresh + Redis lock |
| Missing products queried repeatedly | Short-TTL negative caching + query limits |
| Thousands of keys expiring together | TTL jitter + global rebuild concurrency bulkhead |
| Strong consistency on updates | Origin versioning/transactions; cache is a copy obeying version protocol |

### Applied Exercise

Design a cache for `GET /products/{id}` running across 8 pods, where a flash-sale item receives 3,000 requests/second, p99 DB read latency is 400 ms, and users tolerate catalog staleness up to 60 seconds. Specify soft TTL, hard TTL, lease duration, token-checked publishing, wait budget on a completely empty cache, and concurrent refresh limits. Then trace two failures: the lock holder crashes mid-refresh, and the DB updates the product while a loader is in flight. Explain expected outcomes in terms of staleness, ownership, and versioning.

A solid design ensures the database performs **minimal redundant rebuild work**, keeps read latency stable across TTL expirations, and defines clear behavior when refresh locks or origins fail.
