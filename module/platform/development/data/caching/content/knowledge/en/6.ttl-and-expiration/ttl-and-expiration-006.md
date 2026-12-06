# Impact of Extending TTL on Reads or Updates

## 1. Why Does TTL Renewal Behavior Matter?

In caching, **TTL** (*time to live*) defines how long a data entry is allowed to remain before being considered expired under the cache policy. Once expired, a normal read no longer returns that value as a valid cache hit; the application may have to reload from the database, call an API, or recompute the result.

An easily overlooked design question is: **when does the TTL clock restart?** Some systems count only from writes; some renew on every successful read; some renew when rewriting the same key; and some enforce an absolute expiration, even if the entry is accessed continuously.

This difference directly affects:

- **Latency and data-source load:** longer-lived entries can produce more cache hits and fewer origin queries.
- **Correctness and freshness:** an entry holding an old price or state may continue to be returned even after source data changes.
- **Capacity:** if many frequently accessed entries keep renewing, memory may stay occupied longer; capacity-based eviction can still remove entries before TTL.
- **Operability:** miss timing, cache stampede likelihood, metadata write volume, and observability of data age all change.

This lesson belongs to the **TTL and Expiration** chapter of the **DATA_CACHING** module, aiming to design caches that reduce latency and source load while controlling correctness, freshness, and capacity. We will connect TTL renewal rules with Caffeine, Redis, Spring Cache, and outcome measurement.

## 2. Distinguishing Three Timestamps

Consider a cache entry with key `product:SKU-42` and product info as value. Let:

- `t_write`: timestamp when the value was most recently written/updated in the cache.
- `t_access`: timestamp when the entry was most recently read successfully.
- `T`: configured TTL duration, e.g., 60 seconds.

Three common policies are:

| Policy | When Does the Entry Expire? | Does a Hit Read Renew? | Does a Value Update Renew? |
| --- | --- | --- | --- |
| **Expire after write** | `t_write + T` | No | Usually yes, as the new write timestamp changes |
| **Expire after access** (*sliding/idle expiration*) | `t_access + T` | Yes if the read counts as a qualifying access | Usually yes if the write counts as an access |
| **Absolute expiration** (*absolute deadline / hard TTL*) | A defined boundary timestamp, e.g., `t_created + H` | Cannot exceed the limit | Depends on contract: new writes may not be allowed to extend the limit |

These are **logical policies**, not uniform API names across all products. One library may let you combine multiple conditions; another cache only supports per-key TTL and the application must build sliding behavior itself.

### Reading the Formulas

```text
Expire-after-write:
  deadline = lastWriteAt + T

Sliding / expire-after-access:
  deadline = lastSuccessfulAccessAt + T

Sliding with absolute age limit:
  deadline = min(lastSuccessfulAccessAt + T, createdAt + H)
```

**Extending lifetime does not mean refreshing the value.** If an entry holds `price = 1.590.000` while the source changed to `1.690.000`, pushing the deadline back only allows the old price to keep being returned for longer.

## 3. Timeline: Same 60-Second TTL, Different Outcomes

Suppose entry `K → V1` is written to cache at `t = 0` with a 60-second TTL; there is no eviction, manual deletion, or source update. To make the difference clear, the table below **considers only the initial entry, without auto-reloading on miss**.

| Time | Action | Expire After Write (*fixed*) | Expire After Access (*sliding*) |
| --- | --- | --- | --- |
| `t = 0s` | Write `K → V1` | Deadline `60s` | Deadline `60s` |
| `t = 40s` | Read `K` | **Hit**, deadline stays `60s` | **Hit**, moves deadline to `100s` |
| `t = 80s` | Read `K` | **Miss**, original entry expired | **Hit**, moves deadline to `140s` |
| `t = 130s` | Read `K` | **Miss**, still no original entry | **Hit**, moves deadline to `190s` |
| `t = 200s` | Read `K` | **Miss** | **Miss**, past 190s with no further access |

Concise representation:

```text
TTL = 60s
Write t=0        Read t=40       Read t=80       Read t=130      Read t=200
   |----------------|---------------|---------------|----------------|
Fixed deadline:
   t=60 ── original entry expires; subsequent reads miss unless reloaded

Sliding deadline:
   t=60 → t=100 → t=140 → t=190 ── expires before the t=200 read
```

If the application uses *cache-aside*, a **miss** at `t = 80s` under fixed TTL may cause it to load `V2` from the source and write a new entry with a new deadline. From then on, subsequent reads must be analyzed against the newly loaded entry, not the `V1` entry in the table above.

### Value Update Case

Suppose the cache has `K → V1` at `t = 0`, 60-second TTL. At `t = 30s`, the application updates the true value `K → V2`:

| Update Handling | Deadline After `t = 30s` Operation | Meaning |
| --- | --- | --- |
| Write new value and **reset 60-second TTL** | `t = 90s` | `V2` gets a fresh lifetime window |
| Write new value while **keeping old deadline** | `t = 60s` | `V2` has only 30s left to be used |
| Only **extend TTL** without changing value | `t = 90s` yet value stays `V1` | **Does not reflect data update**; can prolong wrong data |
| Delete cache and let next read reload | Entry gone until reloaded | Next miss can read fresh data if source committed |

Thus, asking "does an update reset TTL?" always requires two parts: **which data is updated** and **whether the expiration mark is reset**.

## 4. Extending TTL on Read: Benefits and Trade-Offs

### 4.1. When Is Sliding TTL Useful?

Sliding TTL is a policy that keeps an entry until it is **unaccessed for a period of time**. Continuously used entries are retained, while unneeded entries expire.

Suitable examples:

- **Sessions with inactivity timeouts** (*idle session timeout*): valid user activity keeps the session alive.
- **Expensive computation caches reusable for long periods**: hot entries can be retained if business rules allow.
- **Caches of low-volatility reference data**: reduces reloads, provided updates occur when the source changes.

In these cases, extending on read can raise hit rates, cut source loads, and lower read-path latency.

### 4.2. When Does Extending on Read Become a Problem?

Suppose TTL is 60 seconds and a product is read every 5 seconds. With sliding TTL and no other limit, **the deadline keeps moving forward**. If the product price changes at the source without cache invalidation or refresh, the old price can be returned almost indefinitely.

This is the critical distinction between:

- **Entry age** (*age since loaded/created*): how long since the data came from the source.
- **Idle time**: how long since the last access.

Sliding TTL controls **idle time**; by itself it **does not bound data age**. If the business bounds result staleness, add a hard TTL/maximum age or verified invalidation/refresh.

Other impacts:

1. **More entries stay longer:** regularly read entries rarely expire via idle timeout. If cache capacity is bounded, eviction still runs, though replacement behavior can differ from fixed TTL.
2. **Read operation cost:** some time-to-idle mechanisms must update deadlines/metadata on every read; in distributed caches, this can add extra commands or metadata writes. Measure actual cost.
3. **Missed source updates:** rarely accessed entries expire naturally, while hot entries risk retaining stale data the longest.
4. **Negative caching results:** if caching "not found" for a non-existent ID, continuous extension on reads can make the system keep reporting non-existence after the record is created.
5. **No safety against failures:** a read only extends usage lifetime; it does not improve durability or database synchronization.

### 4.3. Only Extend When **a Read Yields a Valid Result**

If the cache returns a **miss**, the application cannot simply assume there is a value to extend. Clarify:

- Was the miss because **the key was absent** or the entry **expired**?
- Does reading create a new entry via a loader?
- Is a "not found" marker stored, and does it have its own TTL?
- If the value reloads from the source, when does the "new write" timestamp start?

Never turn "extend on access" into a policy that automatically recreates expired entries without checking the source data.

## 5. Extending TTL on Update: Value Accuracy Alone Is Not Enough

Extending TTL after **writing a new value** usually makes sense: freshly loaded or updated data can be given a new lifetime window. However, there are multiple types of updates:

| Update Type | Example | Policy to Consider |
| --- | --- | --- |
| **Fresh load from source** | After miss, read current price from database | Can start a new TTL from successful load |
| **Write a changed value** | `price=1590000 → 1690000` | Ensure new price comes from a trusted source, and decide whether to reset or keep deadline |
| **Rewrite the same value** | Retry `put(K, V)` | Resetting TTL can extend value age without verifying freshness |
| **Touch TTL without changing value** | `EXPIRE K 60` | Old entry lives longer; does not solve staleness |
| **Update only part of the data** | Price changed while cache stores price + stock | Maintain whole-value consistency; avoid overwriting fresh fields with old snapshots |
| **Source just committed** | Update price in database | Must update/invalidate cache properly with concurrency handling |

**TTL is not a data-synchronization mechanism.** If a source update succeeds while the cache still holds the old value, adding 60 seconds of TTL to that value prolongs the inconsistency. First decide how to replace the value or delete the entry, then choose the lifetime.

### Update Race: Cache Can Be Overwritten Backward

```mermaid
sequenceDiagram
    participant R as Reader Thread R
    participant DB as Database
    participant W as Writer Thread W
    participant C as Cache
    R->>C: GET K
    C-->>R: MISS
    R->>DB: SELECT K
    DB-->>R: V1
    W->>DB: UPDATE K = V2
    DB-->>W: COMMIT
    W->>C: PUT K = V2, TTL 60s
    R->>C: PUT K = V1, TTL 60s
    Note over C: Stale V1 overwrites V2 and gets TTL reset
```

This illustrates a **stale cache fill**: the reader fetched `V1` before the source changed, then wrote to cache after the writer wrote `V2`. Resetting TTL on the final write keeps `V1` alive for another full cycle.

Depending on consistency needs, solutions include version checks on cache writes (allowing only newer versions to overwrite), coordinating loads per key, and designing invalidation around source commit timing. Changing TTL alone, or merely adding distributed locks, does not automatically solve every race condition.

## 6. Expiration, Refresh, and Capacity Eviction Are Three Different Things

A cache entry can disappear or change value for several reasons:

| Mechanism | Primary Effect | Does It Necessarily Fetch Fresh Source Data? |
| --- | --- | --- |
| **Expiration / TTL** | Entry passes its deadline; subsequent reads do not use the expired value | No; application/loader must reload if needed |
| **Refresh** | Attempts to load a new value for an entry to replace old data | Yes if refresh succeeds and a loader exists |
| **Invalidation** | Proactively removes an entry upon knowing data changed | No; subsequent reads may need to reload |
| **Eviction** | Removes entries due to capacity, memory pressure, or replacement policy | No; evicted entries can miss even before TTL expires |

An option like `refreshAfterWrite` in Caffeine **is not** `expireAfterAccess`. Refresh aims to **reload the value** (via the loader) once eligible; expire-after-access aims to **shift the expiration time** based on access. Many technologies can combine refresh with expiration, but you must understand whether reads return old or new data during refresh.

## 7. Practicing with Caffeine

Caffeine is an in-process Java cache. These two configurations highlight the difference; these are illustrative snippets to place in a Java class/method with matching imports:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, String> fixedTtl = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build();

Cache<String, String> idleTtl = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterAccess(Duration.ofSeconds(60))
    .recordStats()
    .build();

fixedTtl.put("product:SKU-42", "V1");
idleTtl.put("product:SKU-42", "V1");

String fromFixed = fixedTtl.getIfPresent("product:SKU-42");
String fromIdle = idleTtl.getIfPresent("product:SKU-42");
```

- With `fixedTtl`, a `getIfPresent` returning a result **does not reset** the `expireAfterWrite` interval. Calling `put` changes the write timestamp and usually starts a new lifetime.
- With `idleTtl`, qualifying reads renew the activity timestamp for `expireAfterAccess`; writes also count when determining activity under cache mechanics.
- `recordStats()` tracks hits/misses, **not whether the value still matches the source**.
- Expiration cleanup may happen during library maintenance, yet compliant read operations must not return an expired entry as a valid hit merely because memory has not been reclaimed.

To limit **both idle time and age since write**, declare both conditions:

```java
Cache<String, String> bounded = Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5))
    .expireAfterWrite(Duration.ofMinutes(30))
    .maximumSize(10_000)
    .build();
```

In this setup, continuous reads keep an entry from expiring due to idleness, yet **cannot extend beyond 30 minutes from the most recent write** through reads alone. Note: a `put` or reload creates a new write timestamp. Thus, `expireAfterWrite` **is not a hard deadline from initial creation** if the entry is continuously rewritten.

Caffeine does not auto-sync data with the database. If the source changes while the cache is only read and extended via `expireAfterAccess`, values can go stale. You need invalidation, deliberate loader/refresh logic, or version checks depending on requirements.

## 8. Practicing with Redis

Redis stores TTL per key. Important commands:

```redis
# Create entry with 60-second TTL
SET product:SKU-42 "{\"price\":1590000}" EX 60

# Standard GET does not extend TTL
GET product:SKU-42
TTL product:SKU-42

# GETEX returns value and resets 60-second TTL in one operation
GETEX product:SKU-42 EX 60
TTL product:SKU-42

# Replace value and reset 60-second TTL
SET product:SKU-42 "{\"price\":1690000}" EX 60

# Replace value while intentionally preserving existing TTL (when key exists)
SET product:SKU-42 "{\"price\":1690000}" KEEPTTL

# Reset TTL only, without changing value
EXPIRE product:SKU-42 60
```

These commands are **independent behavioral examples**, not a sequence meant to be run sequentially: running two `SET`s back to back alters the state of the same key and makes `TTL` outputs depend on execution timing.

Points to remember:

1. **`GET` does not extend TTL** of a Redis key by default.
2. **`GETEX key EX 60`** retrieves the value and resets expiry if the key exists. It is a single Redis operation, avoiding a gap between separate `GET` and `EXPIRE` commands. `GETEX` was added in Redis 6.2.
3. **`SET key value EX 60`** writes a new value and starts a new expiration. A plain `SET key value` **removes existing TTL**, making the key non-expiring unless a suitable expiry option is used.
4. **`SET ... KEEPTTL`** preserves existing TTL when replacing the value. If the key had no expiration, this does not create one.
5. **`EXPIRE` only shifts the deadline**. It does not check whether the value is fresher than the source. `TTL` returns `-1` if the key exists without an expiry, and `-2` if the key does not exist.

For time-to-idle, the application can use `GETEX` on each valid access. Under very high read volume, account for command execution and expiry metadata updates rather than assuming "cache reads are always free." If a **hard deadline** capping data age is also required, store and check the boundary timestamp or use appropriate atomic operations so renewals never pass the limit; repeating `GETEX ... EX 60` alone does not create an absolute bound.

## 9. Spring Cache: TTL Policy Resides in the Provider

Spring Cache is a declarative abstraction for cache reads/writes, typically via `@Cacheable`, `@CachePut`, and `@CacheEvict`. The `@Cacheable` annotation **has no universal rule that every hit resets TTL**: behavior depends on `CacheManager`, the cache provider, and configuration.

```java
@Cacheable(cacheNames = "products", key = "#sku")
public ProductDto getProduct(String sku) {
    return repository.findProduct(sku);
}

@CachePut(cacheNames = "products", key = "#result.sku")
public ProductDto updateProduct(ProductUpdate update) {
    return repository.save(update);
}
```

In this illustrative snippet:

- For `getProduct`, on a hit, the business method body may not run. **Whether TTL extends** depends on how the cache provider handles `get`.
- For `updateProduct`, Spring Cache executes the method and updates the cache with the return value. **Whether rewriting resets TTL** depends on backend policy.
- The example assumes data types and repository exist, Spring caching is enabled, and calls pass through Spring's interceptor/proxy. In practice, design transaction boundaries, database commits, and cache publication timing.

For example, when the backend is Caffeine, `expireAfterWrite` and `expireAfterAccess` behave differently. When the backend is Redis, TTL is normally applied on writes and `GET` reads do not extend; some Spring Data Redis versions/configs support **time-to-idle** via `GETEX` if explicitly enabled. Do not infer from annotations that all Redis Cache or Spring Data Redis versions support identical sliding TTL.

If consistent behavior across environments is needed, document the **TTL contract** in configuration and test against the real provider: post-write expiration, whether hits push the deadline, whether updates alter TTL, and what happens when hitting a stale entry.

## 10. Choosing a Policy for Each Data Type

No single TTL renewal rule fits all caches. The table below is a starting point for business discussions:

| Data Type | Policy Worth Considering | Reason |
| --- | --- | --- |
| Selling prices, order status | Relatively short fixed TTL, event-driven invalidation, or controlled refresh | Heavy reads should not prolong stale info |
| Rarely changing catalog | Longer fixed TTL, with deletion when edited | Reduces read load while still proactively reflecting changes |
| Expensive computations, rarely changing source | Can combine idle TTL with maximum age cap | Retains hot entries while bounding staleness |
| Activity-based sessions | Idle timeout **plus absolute deadline** if security requires | Valid activity extends session without exceeding total cap |
| Negative cache ("not found") | Short TTL from source verification | Avoids keeping non-existence conclusions after new data appears |
| Idempotency keys, safety limits, tokens | Lifetime per security/business contract; do not extend arbitrarily | Extending on every read can alter deduplication semantics or usage windows |

Consider a session with a **20-minute idle timeout** and an **8-hour absolute limit**: each valid activity pushes the idle deadline by 20 minutes, yet the session still ends 8 hours from start even if the user is continuously active. These are two distinct limits. Authentication systems also need permission checks, session revocation, and other security controls; TTL alone does not replace them.

### Design Decisions via Three Questions

1. **How old may data be?** If at most 2 minutes since loading, sliding TTL alone is insufficient.
2. **Which requests are genuinely allowed to extend?** Only valid hits, only successful writes, or every access? Define and test it.
3. **When the source changes, how does the cache find out?** Invalidation, post-commit cache update, refresh, version checks, or simply waiting for TTL?

If you cannot answer the third question, extending TTL usually only increases the chance of retaining stale data.

## 11. Measuring Operational Impact

Do not measure hits alone. Compare two configurations using the same request workload:

| Metric | Question to Answer |
| --- | --- |
| **Hit rate / miss rate** | Did extending TTL reduce misses? |
| **p50/p95/p99 latency** | Did user latency genuinely drop? |
| **Source QPS / DB reads** | How much did origin queries drop? |
| **Stale read count / age of served data** | Were values returned older than the business limit? |
| **Cache size / eviction count** | Did retaining entries longer increase memory pressure or evictions? |
| **Expiration count / refresh failures** | Did churn or reload failures increase? |
| **TTL extension operations** | Did every read raise network/metadata overhead? |

Hypothetical example over the same 10-minute measurement window:

| Configuration | Hit Rate | DB Reads | API Read p95 | Stale Responses Over Limit |
| --- | ---: | ---: | ---: | ---: |
| Fixed TTL 60s | 82% | 1,800 | 42 ms | 5 |
| Sliding TTL 60s | 95% | 500 | 24 ms | 270 |

These figures are **illustrative**, not a benchmark of a specific technology. Sliding TTL may improve hit rate and p95 while causing far more freshness limit violations. When business rules demand freshness, a 95% hit configuration is not necessarily better than 82% hit.

For meaningful tests, keep read load, source update frequency, and cache capacity identical. Test **hot keys**, **rarely accessed keys**, and **source updates right after an entry loads**. With Redis, verify `TTL` after `GET` vs. `GETEX`; with Caffeine, verify miss timestamps of `expireAfterWrite` vs. `expireAfterAccess`. When multiple requests miss together, consider *single-flight/request coalescing*, TTL jitter, or cache stampede protections; extending TTL alone does not fully solve this problem.

## 12. Self-Check

**Question 1.** An entry is written at `t = 0s` with a 60-second TTL. If a hit occurs at `t = 40s`, what is the entry's expiration time under `expireAfterWrite` and `expireAfterAccess`, respectively?

**Question 2.** Redis has `SET K V EX 120`. After 90 seconds, the application calls `GET K`. Does the remaining lifetime automatically return to 120 seconds? What changes if `GETEX K EX 120` is used?

**Question 3.** A product price is read every 10 seconds with a 30-second sliding TTL. If the source changes price without invalidation or refresh, does this mechanism guarantee seeing the new price within 30 seconds?

**Question 4.** In Redis, what can happen to TTL when the application calls `SET K newValue` without specifying `EX` or `KEEPTTL`?

**Question 5.** Why is `@Cacheable` insufficient to conclude that every cache hit will extend TTL?

**Question 6.** A session has a 20-minute idle timeout and an 8-hour absolute limit. The user acts every 5 minutes for 9 hours. Should the session remain valid after the eighth hour?

**Suggested Answers:**

1. `expireAfterWrite`: `t = 60s`; `expireAfterAccess`: `t = 100s`.
2. `GET` does not extend TTL by default; `GETEX K EX 120` both reads and resets the 120-second TTL if the key exists.
3. No. Each hit can keep pushing the deadline forward, keeping the old price alive long-term if a refresh mechanism is missing.
4. A normal `SET` removes existing expiry; the key can become non-expiring.
5. Spring Cache abstracts cache operations; renewal behavior depends on the provider and TTL/time-to-idle configuration.
6. No. The idle timeout extends on activity, but the 8-hour hard deadline must still be enforced.

The key takeaway when implementing **DATA_CACHING** is to define **when TTL starts**, **which operations reset the clock**, and **what staleness limit the business accepts**. Extending on read mainly keeps entries still in use; extending on update can grant more time to new values. Both affect hit rate, source load, and memory, yet **neither automatically confirms a value is still accurate or the latest**.
