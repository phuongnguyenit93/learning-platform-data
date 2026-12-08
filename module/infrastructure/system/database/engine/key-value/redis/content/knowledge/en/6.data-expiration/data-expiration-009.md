# Spreading Data Expirations (TTL Jitter) to Avoid Synchronized Expiration in Redis

Redis is commonly used for caching via commands such as `SET`, `GET`, and key expiration (`TTL`). When keys are assigned the exact same time to live and written into Redis around the same time, they can **expire within a very short window**. A wave of subsequent cache reads then becomes cache misses, causing the application to query databases, call APIs, or recompute data simultaneously. This phenomenon is commonly called **synchronized expiration** (*expiration burst*), and can contribute to a **cache stampede**.

A simple design technique is adding random variance to each key's TTL, often called **TTL jitter**. Instead of setting 100,000 keys to live for exactly 300 seconds, we spread their lifetimes across a business-acceptable range, such as 270 to 330 seconds. As a result, expiration times tend to spread out over time, reducing peak cache misses and data-rebuilding load.

This lesson belongs to the **Data Expiration** chapter of the Redis module. It connects key design, String/Hash/Set/Sorted Set/Streams, caching, TTL, command atomicity, Java clients, and performance diagnostics. **TTL jitter is a load-smoothing measure**; it does not by itself guarantee zero stampedes, nor does it replace concurrency limits or data-correctness handling.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why many keys sharing the same TTL can expire nearly simultaneously, placing heavy load on systems behind Redis.
2. Distinguish **logical key expiration**, **memory reclamation**, **cache misses**, and **cache rebuilding**.
3. Choose a suitable TTL spreading approach: downward-only jitter, two-sided jitter, or bounded ranges.
4. Write Redis commands and Java code to set values with randomized TTLs **in a single atomic operation**.
5. Recognize cases where TTL should not be jittered, such as security token expirations, data with strict retention requirements, or business rules with fixed deadlines.
6. Combine jitter with cache-rebuild load control, monitor metrics, and verify correctness under load.

## 2. When Does Synchronized Expiration Occur?

Suppose a system runs a job at 12:00 that loads 100,000 products into Redis with the exact same TTL:

```text
12:00:00  SET cache:product:1   "..." EX 300
12:00:00  SET cache:product:2   "..." EX 300
...
12:00:10  SET cache:product:100000 "..." EX 300
```

All those keys can expire between roughly **12:05:00 and 12:05:10**. If read traffic is high at that moment, the application must query the origin store and rewrite Redis for many keys almost simultaneously. The effect is even stronger when workers share identical refresh schedules, when the entire cache is repopulated after a deploy/restart, or when multiple processes bulk-load data together.

```mermaid
flowchart LR
    A["Many keys cached<br/>at nearly the same time"] --> B["Identical TTL"]
    B --> C["Many keys expire<br/>within a short window"]
    C --> D["Many requests hit cache miss"]
    D --> E["Origin DB / API / recomputation<br/>suffers load spike"]
    E --> F["Latency rises, timeouts,<br/>retries may amplify load"]
```

**Distinctions to keep separate:**

- *Synchronized expiration across many keys*: many different keys expiring close together.
- *Cache stampede on a single hot key*: many requests simultaneously needing to rebuild **one key** that just expired, such as `cache:homepage`. Jitter reduces **different keys** expiring together, but does not stop 1,000 requests from hitting the origin store to rebuild **a single hot key**.
- *Cache avalanche*: a term commonly used when widespread cache misses or cache service outages occur together, flooding the underlying data source. Uniform TTLs are one possible contributor, not the only cause.

Redis manages TTL at the key level. Various Redis structures can have lifetimes attached to their **enclosing keys**; using Hashes or Sorted Sets does not inherently avoid synchronized TTL expiration.

## 3. How Does Redis Execute Expiration?

### 3.1. TTL and Foundational Commands

Examples:

```bash
redis-cli SET cache:product:9 '{"name":"Keyboard"}' EX 300
redis-cli TTL cache:product:9
redis-cli PTTL cache:product:9
redis-cli EXPIRE cache:product:9 180
redis-cli EXPIRETIME cache:product:9
```

- `SET ... EX 300` writes the value and sets a **300-second TTL in one command**.
- `TTL` returns remaining lifetime in seconds; `PTTL` returns milliseconds.
- `EXPIRE key seconds` updates the expiration of an existing key.
- `EXPIRETIME` (on supported versions) returns the absolute expiration timestamp as Unix seconds.

Special return meanings for `TTL`:

| Result | Meaning |
| --- | --- |
| Positive number or `0` | Key exists and has an expiration; remaining seconds rounded per Redis semantics |
| `-1` | Key exists but has **no TTL** |
| `-2` | Key does not exist, including when expired |

When `TTL` returns `-2`, that result alone cannot tell whether the key was explicitly deleted or expired.

### 3.2. Logical Expiration Does Not Mean Immediate RAM Reclamation

Redis has two primary expiration paths:

- **Passive expiration:** when a client accesses a key past its expiration timestamp, Redis detects the key is invalid and processes expiration.
- **Active expiration:** Redis periodically samples and sweeps expired keys even without client accesses.

Do not imagine Redis creates an individual timer and frees all memory **at an exact millisecond** for every key. A key can already be logically invalid to the application while memory cleanup happens at another time. Load from mass expirations can stem from **both application-layer cache misses and Redis expiration work**, though those two cost paths differ.

TTL jitter changes the **expiration timestamp** stored by Redis in metadata; it does not replace active/passive expiration and is not a knob controlling memory reclamation speed.

## 4. What Is TTL Jitter?

Let:

- `T`: base TTL, e.g., 300 seconds.
- `J`: maximum offset, e.g., 30 seconds.
- `U(a, b)`: random value drawn between `a` and `b` according to the selection rule.

Two common formulas:

**Two-sided jitter:**

\[
\mathrm{TTL}_i = T + U(-J,J)
\]

With `T = 300` and `J = 30`, each key's TTL lies in **270–330 seconds**. Under an ideal uniform distribution, the mean is about 300 seconds; maximum data staleness can reach **330 seconds**.

**Downward-only jitter from a hard cap:**

\[
\mathrm{TTL}_i = T - U(0,J)
\]

With the same parameters, TTL lies in **270–300 seconds**. This makes sense when **300 seconds is the maximum allowed cache lifetime** and no key may live past that cap.

```mermaid
flowchart TB
    Input["Each key written to cache"] --> Decide{"Business TTL limit?"}
    Decide -->|"Max 300 seconds"| Down["Pick randomly 270–300 seconds"]
    Decide -->|"Up to 330 seconds allowed"| Two["Pick randomly 270–330 seconds"]
    Down --> Write["SET key value EX ttl"]
    Two --> Write
    Write --> Dist["Keys spread out expiration times"]
```

### 4.1. Uniform Distribution, Percentages, and Fixed Ranges

| Selection method | Example | When appropriate | Notes |
| --- | --- | --- | --- |
| Fixed uniform range | `270–330s` | Cache group targeting 300s TTL | Can increase max cache age to 330s |
| Downward range | `270–300s` | 300s TTL is an absolute cap | Lower average TTL, slightly higher origin refresh rate over time |
| Percentage-based | `T ± 10%` | Cache groups with differing base TTLs | Must compute valid bounds per group |
| Tiered by data type | Products 4–5 min; configs 15–20 min | Data classes with different freshness needs | Avoid one formula for every key |
| Predetermined absolute timestamp | `EXAT deadline` | Tokens, business deadlines | Never randomize deadlines arbitrarily |

Jitter should be computed **independently per key write or refresh**. If all processes reuse one jitter value for an entire batch, keys in that batch can still expire together.

### 4.2. How Wide Should the Jitter Range Be?

A starting rule of thumb is a moderate relative spread, such as **5–20% of the base TTL**, then validate against real workloads. This figure is an **experimental starting point**, not a universal constant for every system.

Too narrow a range may fail to meaningfully lower peak misses. Too wide a range can serve overly stale data (if extending TTL) or cause frequent misses (if shortening TTL). Consider simultaneously:

1. Acceptable bounds on data staleness.
2. Cache write/refresh rate and read traffic distribution.
3. Load capacity of the origin DB or upstream service.
4. Cache miss ratio and peak-to-average traffic difference.
5. Object characteristics: hot keys, cold keys, rarely changing data, or strict-consistency data.

**Expected load illustration:** 60,000 keys written nearly together with an exact 300-second TTL can expire in a tiny window. If TTLs are chosen independently and fairly uniformly across **60 distinct integer-second values**, the idealized expectation is roughly **1,000 keys reaching deadline per second**. This is strictly an illustrative distribution calculation; real load also depends on write timing, per-key traffic, randomness, and Redis expiration activity. There is no guarantee of exactly 1,000 misses per second.

## 5. Hands-On with Redis CLI

### 5.1. Testing a Group of Keys with Equal TTLs

On a **dedicated practice Redis instance**:

```bash
redis-cli SET demo:ttl:fixed:1 v1 EX 300
redis-cli SET demo:ttl:fixed:2 v2 EX 300
redis-cli SET demo:ttl:fixed:3 v3 EX 300

redis-cli TTL demo:ttl:fixed:1
redis-cli TTL demo:ttl:fixed:2
redis-cli TTL demo:ttl:fixed:3
```

When written close together, remaining TTLs are usually nearly equal. `TTL` reads happen at different times, so exact identical outputs should not be expected.

### 5.2. Spreading TTLs for Sample Keys

To see the idea clearly, specify **three pre-chosen values** instead of a random function; in real applications, generate TTL independently on each write:

```bash
redis-cli SET demo:ttl:jitter:1 v1 EX 275
redis-cli SET demo:ttl:jitter:2 v2 EX 301
redis-cli SET demo:ttl:jitter:3 v3 EX 324

redis-cli TTL demo:ttl:jitter:1
redis-cli TTL demo:ttl:jitter:2
redis-cli TTL demo:ttl:jitter:3
redis-cli PTTL demo:ttl:jitter:2
```

Keys start with different lifetimes right from write time, so they no longer share the same deadline even when written together. The example uses `SET ... EX ttl` because writing value and TTL executes **atomically in one command**. Avoid running `SET` followed separately by `EXPIRE` when keys must always carry a TTL upon creation: a crash between commands can leave a key without an expiration.

### 5.3. When to Use `EXPIRE`?

On an existing key, you can change the expiration:

```bash
redis-cli SET demo:ttl:extend v EX 300
redis-cli EXPIRE demo:ttl:extend 285
redis-cli TTL demo:ttl:extend
```

Understand, however:

- `EXPIRE` replaces the **existing key's expiration timestamp** without modifying its stored data.
- Plain `SET key value` **clears the old TTL** unless an appropriate TTL option is included; the app must reapply expiration via `EX`/`PX` or consider `KEEPTTL` if genuinely intending to preserve the old deadline.
- `SET ... KEEPTTL` preserves the key's existing TTL and **does not generate a new jittered TTL**. Misusing it can cause a newly refreshed cache entry to expire immediately under the old deadline.
- `EXPIRE key seconds NX|XX|GT|LT` (on supported versions) sets or updates TTL conditionally; not every TTL policy needs this feature.

## 6. Java Pattern with Lettuce: Generating TTL on Cache Write

Suppose a Java application uses Lettuce and wants each product cache key to live at most **300 seconds** and at least **270 seconds**. The TTL must be a positive integer chosen at write time.

```java
import java.util.concurrent.ThreadLocalRandom;

import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class CacheWithTtlJitter {
    // Business rule: do not cache product data longer than 300 seconds.
    private static final long MIN_TTL_SECONDS = 270L;
    private static final long MAX_TTL_SECONDS = 300L;

    private static long randomTtlSeconds() {
        // nextLong(lower, upper) is inclusive of lower, exclusive of upper.
        return ThreadLocalRandom.current()
                .nextLong(MIN_TTL_SECONDS, MAX_TTL_SECONDS + 1L);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String productId = "9";
            String key = "cache:product:" + productId;
            String payload = "{\"name\":\"Keyboard\",\"price\":120}";

            long ttlSeconds = randomTtlSeconds();

            // Write value and TTL atomically on Redis.
            commands.setex(key, ttlSeconds, payload);

            System.out.println("Chosen TTL: " + ttlSeconds + " seconds");
            System.out.println("Remaining TTL: " + commands.ttl(key));
        } finally {
            client.shutdown();
        }
    }
}
```

Notes on the snippet:

- Include a compatible `lettuce-core` dependency in your project. This example assumes local Redis without authentication; real environments must configure URL/ACL/TLS per policy.
- `ThreadLocalRandom` provides pseudorandom values suitable for **load spreading**, not for generating secret tokens or cryptographic material.
- `nextLong(min, max + 1)` produces integers in **270–300**. For huge bounds, guard against overflow; this example uses small controlled TTLs.
- `setex` writes value and expiration in a single Redis command, leaving no logical gap between `SET` and `EXPIRE`.
- When many requests miss **one key** simultaneously, each request might compute a TTL and write the cache. Jitter does not resolve contention when rebuilding the same key; see the next section.

If policy allows symmetric TTLs from 270 to 330 seconds, change the bounds to `MIN_TTL_SECONDS = 270L` and `MAX_TTL_SECONDS = 330L`; only do so when retaining cached data up to 30 extra seconds is acceptable.

## 7. Jitter in the Cache-Aside Flow

**Cache-aside** typically works as follows:

1. Application reads cache via `GET`.
2. If a valid value is found, return it.
3. On a miss, application reads from the DB or origin service.
4. Application writes the new value to Redis with a TTL.
5. Subsequent reads are served from cache.

```mermaid
flowchart TD
    Request["Product read request"] --> Get["GET cache:product:id"]
    Get --> Hit{"Cache hit?"}
    Hit -->|"Yes"| Return["Return data"]
    Hit -->|"No"| Load["Read origin DB / API"]
    Load --> Select["Pick independent jitter TTL"]
    Select --> Set["SET key value EX ttl"]
    Set --> Return
```

When many keys expire together, jitter can **spread cache misses over time**. Yet for a very hot product, 1,000 requests can still take the miss branch before the first request writes the new value. Combine with other mitigations depending on context:

| Mitigation | What problem does it solve? | Limitation |
| --- | --- | --- |
| **TTL jitter** | Spreads expiration times across many keys | Does not ensure only one request rebuilds a hot key |
| **In-process single-flight** | Coalesces concurrent requests for the same key into one origin load per **process** | Does not coalesce across multiple instances |
| **Distributed rebuild coordination** | Reduces multiple instances rebuilding the same key | Requires lock/lease design, timeouts, idempotency, and error handling |
| **Refresh-ahead** | Rebuilds data before cache expires | Can increase background work and refresh rarely read keys |
| **Stale-while-revalidate** | Reduces origin-wait misses when slightly stale data is acceptable | Unsuitable where strictly fresh data is mandatory |
| **Rate limit, bulkhead, circuit breaker** | Protects origin DB/API during load spikes | May reject or degrade requests when thresholds are exceeded |

No single pattern fits every key. For product info caches, slight staleness may be fine; for account balances, exact inventory, or payment results, consistency must take priority over reducing cache misses.

### 7.1. Notes When Multiple Workers Refresh Data

If every application instance uses the **same formula while generating numbers independently**, TTLs tend to spread out. Avoid:

- Initializing an identical fixed random seed in every worker, causing workers to emit the **same TTL sequence**.
- Picking **one random number for an entire batch** and applying it to every key.
- Running preload jobs simultaneously on every deploy with a single hard-coded TTL across the batch.
- Using rounded system times (e.g., "expire right on every minute") as deadlines for all keys unless required by business logic.

For very large keyspaces, beyond jitter you can **stagger preload and refresh schedules** to avoid write spikes. TTL jitter only distributes invalidation times; rebuilding data also needs scheduling and resource bounds.

## 8. Important Limit: Do Not Randomize Every Kind of Expiration

Some keys have expirations carrying **business or security meaning** and must not be extended or shortened arbitrarily.

### 8.1. Tokens and Login Sessions

Suppose a token must expire strictly at 15:00 per security policy. Adding ±10% random TTL could leave some tokens alive past 15:00, violating requirements. The solution is an absolute deadline or an expiration computed precisely from current time and authentication rules.

Example Redis command supporting absolute timestamps:

```text
SET session:tokenA value EXAT <unix_timestamp_seconds>
```

`EXAT` passes an absolute timestamp to Redis on supported versions; in real applications, replace the placeholder with the timestamp computed from policy. Deadline formatting may need to consider system clocks, clock skew, and token issuance time.

Auxiliary caches related to tokens may use jitter only if they **never outlive the true validity deadline** and full authentication checks remain enforced.

### 8.2. Data with Maximum Retention by Law or Business Rules

If data may only be retained for at most 24 hours, never use symmetric jitter that could extend it to 26 hours. Downward-only jitter is an option, provided early removal does not break functionality. When requirements demand **deletion at an exact time** or auditable deletion workflows, add mechanisms beyond TTL because Redis physical memory reclamation need not occur at the exact millisecond of expiration.

### 8.3. Cases Where Jitter Should Not Be Used

- Payment windows, promotions, tickets, reservations, or access grants with exact deadlines.
- Rate limits requiring clearly defined fixed window boundaries; altering TTL changes counter semantics.
- Distributed locks/leases where duration is part of the safety protocol; arbitrary TTL shifts alter ownership invariants.
- Data deletion rules with audit requirements or strict deadlines.
- Keys that do not need TTLs or require long-term management; jitter is no excuse to slap TTLs onto keys blindly.

**Rule:** jitter is only appropriate when there is a **business-permitted lifetime window**. Never pick random values first and check correctness afterward.

## 9. Aligning TTL Jitter with Data Structure Design

TTL in these examples operates on **keys**:

| Key | Redis type | Meaning when TTL expires |
| --- | --- | --- |
| `cache:product:9` | String | Product data string becomes invalid |
| `cache:user:42` | Hash | The entire Hash at that key expires |
| `cache:tags:9` | Set | The entire tag set vanishes from keyspace |
| `leaderboard:weekly` | Sorted Set | The whole leaderboard at that key expires |
| `stream:events:temp` | Stream | The entire Stream expires; not just one event |
| `cache:product:9:v2` | String | New versioned key has its own expiration schedule |

If multiple fields in a Hash need independent lifetimes, key-level TTL will not expire fields separately. Some newer Redis versions provide field-level expiration for Hashes, though support must be verified against your deployment version. For other data types, never assume individual elements inherit separate TTLs just because their enclosing key has a TTL.

When using **Redis Cluster**, keys are distributed across primaries by hash slot. Apply TTL jitter in cache write paths across all relevant primaries/shards. Spreading TTL across keys remains valuable, yet observe cache misses and origin load **per shard**, especially if hot keys cluster under a single hash tag.

### 9.1. Cache Lifecycle and TTL Changes on Update

Suppose `cache:product:9` has 20 seconds of TTL left. The application writes a new value:

```bash
redis-cli SET cache:product:9 "new-value" EX 285
redis-cli TTL cache:product:9
```

After the command, the key gets a new TTL rather than continuing the 20-second countdown. This fits a **cache refresh starting a fresh lifetime** policy. If business rules require an absolute expiration measured from the origin data, refreshing may need to **keep or recompute the deadline from the origin**, rather than blindly assigning a fresh TTL.

Another case is changing only the value with `SET key new-value` without an expiration option: the TTL can be stripped and the key becomes **persistent without expiration**. Every cache write path must therefore apply TTL consistently.

## 10. How to Test and Measure Effectiveness

TTL jitter is a peak-load reduction technique and should be verified with measurements. In a test environment, compare two scenarios under identical workloads:

- **Scenario A (fixed):** a batch of 10,000 keys written within a short window with `EX 300`.
- **Scenario B (jittered):** the same 10,000 keys, same value types and sizes, with TTL chosen independently in **270–330 seconds**, under identical read traffic to Scenario A.

Metrics to observe:

| Metric | Why it matters | Suggested tracking source |
| --- | --- | --- |
| Cache hits/misses per second | Reveals miss spikes around expiration time | Metrics in Java client/cache layer |
| Origin DB queries or API calls per second | Directly measures cache-rebuild load | DB metrics, upstream API, traces |
| Request p50/p95/p99 latency | Determines user-facing impact | APM, tracing, service histograms |
| Single-key rebuild time and concurrent rebuild jobs | Detects multiple requests rebuilding the same key | Cache loader / single-flight metrics |
| `expired_keys` | Counts keys expired by Redis stats | `INFO stats` |
| `keyspace_hits` / `keyspace_misses` | Observes Redis-level hit/miss trends | `INFO stats` (understand metric scope) |
| `used_memory`, `evicted_keys` | Separates expiration from eviction pressure | `INFO memory`, `INFO stats` |
| Redis CPU and latency | Identifies active-expire or heavy-command overhead | `INFO cpu`, `LATENCY LATEST`, host metrics |

Suggested commands:

```bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO keyspace
redis-cli INFO cpu
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

**Reading metrics accurately:**

- `expired_keys`, `keyspace_hits`, and `keyspace_misses` are **instance cumulative counters**; to get per-second rates, take deltas over fixed measurement intervals.
- Redis command-level hits/misses do not always map 1:1 to **application business cache hits/misses**. For example, pipelines, multiple reads of the same key, existence checks, and other commands affect counts.
- `evicted_keys` reflects removals by memory policy, **distinct from `expired_keys`**. If Redis runs low on RAM, cache misses can climb from eviction even before TTL expires.
- `SLOWLOG` measures command execution time inside Redis, excluding full network time and application DB wait times. Jitter can reduce application-level latency without noticeably changing `GET` execution time inside Redis.

### 10.1. Acceptance Criteria

Do not look solely at average hit rate. A useful evaluation checks:

1. Did peak **cache misses/sec** and **DB queries/sec** drop compared to fixed TTL?
2. Did **p95/p99 request latency** and upstream timeouts improve?
3. Did cache refresh frequency and Redis bandwidth increase excessively?
4. Does maximum data staleness stay within business limits?
5. Do gains hold when key count, hot-key skew, and deploy times vary?

If the jitter range spans only a few seconds while 10,000 keys refresh in the same second, improvements may be negligible. Conversely, an overly wide range can elevate baseline misses or stale reads. Tune based on **measured distributions**.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every key uses `EX 300` and is loaded at 12:00 | Wave of keys expires near 12:05 | Choose independent TTLs within an allowed range; consider staggering preload schedules |
| Picking one random number for the entire batch | All keys in the batch still share one deadline | Generate jitter **per key/write** |
| Running `SET` then `EXPIRE` as two commands without guarantees | Crash in between leaves key with no TTL | Use `SET ... EX` or `SETEX` to set atomically |
| Symmetric jitter on data with a hard max lifetime | Some keys outlive the maximum limit | Use downward-only jitter or absolute deadlines |
| Jitter range too small relative to batch size | Significant expiration spike remains | Widen range in a controlled manner after measuring |
| Jitter range too wide, making TTLs very short | High baseline misses, higher DB load | Set a lower bound; monitor hit rate and rebuild cost |
| Refreshing cache with `SET` lacking `EX` | TTL lost; key may live indefinitely | Standardize TTL-enabled write APIs across all update paths |
| Using `KEEPTTL` when a fresh TTL is intended | New value still expires at the old deadline | Choose explicitly between keeping TTL and refreshing TTL |
| Assuming jitter stops concurrent rebuilds of one hot key | Cache stampede still happens | Add single-flight, rebuild coordination, load shedding |
| Measuring only `expired_keys` without DB/load metrics | Unaware of actual miss impact | Measure cache layer, upstream, and request latency together |
| Setting TTL on an entire Stream when wanting to trim old entries | Whole Stream vanishes on expiry | Configure Stream length/trimming separately per requirements |
| Treating TTL as an exact-time physical deletion mechanism | Fails auditable deletion requirements | Pair with policy-compliant deletion/audit workflows |

## 12. Suggested Practice Exercise

**Scenario:** an e-commerce app has 20,000 `cache:product:<id>` keys. A preload job runs after each deploy and sets TTL to exactly 5 minutes. Product data may be cached for at most 5 minutes; the database handles steady load well but times out when hit by too many reloads within a few seconds.

**Target design:**

1. Keep maximum TTL at **300 seconds**, avoiding overly stale caches.
2. Pick an independent TTL between **270–300 seconds** on each write.
3. Use `SET key value EX ttl` or the equivalent client API to avoid keys without TTLs.
4. For hot products, add single-flight or concurrency limits on rebuilds.
5. Stagger preload timing rather than writing all 20,000 keys in one tiny burst if workload permits.
6. Measure cache misses, DB query rate, and p99 latency before/after the change.

Suppose 20,000 keys are written within roughly the same second and TTL takes 31 integer-second values from 270 to 300; the simplified expectation is around **645 keys reaching deadline per second** across that window—not a guarantee of actual miss counts. If peak load must drop further without raising TTL above 300 seconds, consider staggering **cache creation times** or proactive refreshes rather than extending the lower end and causing excess baseline misses.

### 12.1. Check-Your-Understanding Questions

**Question 1.** Why does setting the same TTL on many keys not always cause synchronized expiration?

**Answer:** The deadline is write time plus TTL. If keys are written evenly over time, identical TTLs still yield distributed deadlines. Risk is high when writes synchronize, during bulk preloads, or with scheduled refresh jobs.

**Question 2.** Is `300 + U(-30,30)` suitable when data may be cached for at most 300 seconds?

**Answer:** No, because some keys can live up to 330 seconds. Pick TTLs not exceeding 300, such as `300 - U(0,30)`, or use an appropriate deadline policy.

**Question 3.** Does jitter across 5,000 distinct keys prevent 1,000 requests from simultaneously rebuilding `cache:homepage`?

**Answer:** No. Jitter spreads expirations across different keys, whereas a single hot key can still be reloaded concurrently by many requests. You need request coalescing, rebuild coordination, or controlled stale serving.

**Question 4.** `INFO stats` reports `evicted_keys` rising steeply while `expired_keys` stays fairly flat. What should you suspect?

**Answer:** Redis may be removing keys due to memory pressure/eviction policy rather than TTL expiration. Inspect `maxmemory`, keyspace size, and write load.

**Question 5.** After refreshing `cache:product:9` via `SET cache:product:9 new-value`, `TTL` returns `-1`. Why?

**Answer:** `SET` without an expiration option clears the previous TTL. Cache write paths must use `SET ... EX ttl` or the equivalent API.

**Question 6.** A Redis Cluster has multiple primaries. Can you inspect `INFO stats` on a single node and draw conclusions about TTL behavior for the entire system?

**Answer:** No. `INFO` reports statistics only for the queried instance/node. Aggregate across relevant primaries, while also measuring DB load and misses at the application tier.

## 13. Key Takeaways

- **TTL jitter** spreads lifetimes over an acceptable interval so keys written together do not all expire at the same instant.
- With a **hard maximum lifetime**, use a TTL range that never exceeds that cap; use two-sided jitter only if business rules tolerate extended cache age.
- **Generating TTL independently** per key/write and **setting TTL right inside the write command** are two essential implementation rules.
- **TTL jitter alone does not prevent a cache stampede on one hot key**. Pair with single-flight, refresh-ahead, or load limits when needed.
- **Expiration differs from eviction**, and logical expiration does not mean immediate physical RAM release. To confirm real improvement, measure cache hit/miss, DB RPS, p95/p99 latency, Redis, and workload together.
- **Never randomize business deadlines**, security expirations, or data with strict retention rules.

When designing Redis caches, base TTL on business freshness first, then choose the jitter range and origin-protection mechanisms. That gives controlled expiration spreading while preserving application correctness and performance observability.
