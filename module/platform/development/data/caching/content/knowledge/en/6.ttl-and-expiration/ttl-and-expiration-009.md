# Handling Time Boundaries, Clock Skew, and TTL Units

> **Chapter:** TTL and Expiration  
> **Module:** DATA_CACHING  
> **Focus:** Precisely specifying when a cached value is permitted to be used, avoiding unit-conversion bugs, and handling differing clocks across JVMs, Redis, databases, and multiple instances.

## Learning Objectives

After this lesson, you can:

1. Distinguish **relative TTL**, **absolute expiration timestamp**, **expire-after-write**, **expire-after-access**, and **refresh**.
2. Determine the exact boundary between a valid entry and an expired one, while understanding why physical deletion does not necessarily happen at expiration time.
3. Choose **monotonic** clocks for elapsed intervals and **wall-clock** time for calendar timestamps, recognizing the effects of clock skew, NTP, and timezones.
4. Safely convert durations across seconds, milliseconds, and nanoseconds; handle zero, negative, tiny, or huge TTLs.
5. Avoid extending stale serving duration when coordinating **Caffeine L1, Redis L2, Spring Cache**, refreshes, and invalidations.
6. Build test suites that verify TTL boundary edge cases and measure actual data freshness.

TTL (time to live) helps caches release values over time and limits opportunities to serve stale copies. However, **configuring a TTL does not automatically guarantee the business sees new copies within the desired window**. You must examine the start point, measurement units, active clocks, multiple cache tiers, and every write/invalidation path.

## 1. What Does TTL Actually Represent?

**TTL** is a *duration*: for example, "2.5 seconds from cache write." **Expiration time** is a *point in time*: for example, "2026-12-06T00:00:00Z."

A simple model:

\[
t_{\text{expire}} = t_{\text{start}} + \Delta t_{\text{TTL}}
\]

Where:

- `t_start` is when the cache backend begins counting TTL per its mechanism: write time, access time, refresh time, or expiry-set time.
- `Δt_TTL` is the duration in the backend's exact unit and resolution.
- `t_expire` is the boundary beyond which the entry is no longer considered valid under expiration policy.

Read `t_start` accurately. Two caches configured with "10-second TTL" can expire at different moments if one starts counting when data is written and the other resets after every read or refresh.

### Timeline Example

An entry is written at `t = 0 s` with `expire-after-write = 5 s`:

| Relative Time | Logical State |
| --- | --- |
| `t = 0` | Entry just written |
| `t = 4.999 s` | Boundary not yet reached; can hit unless evicted/invalidated |
| `t = 5.000 s` | Expiration duration reached; must be treated as expired under this rule |
| `t = 5.001 s` | Miss or reload required; expired value must not be served as fresh |

This example idealizes millisecond-accurate clocks. Real providers vary in resolution, timeout handling, rounding, and check mechanisms; always test the specific cache type, version, and API in use.

**Expired** differs from **removed from memory**. Many caches drop expired entries on read or during background cleanup. An expired entry may briefly remain in memory, yet lookups must not treat it as a valid copy.

## 2. Commonly Confused Timing Policies

| Policy | Start Point / Behavior | Consequence |
| --- | --- | --- |
| **Expire after write** | Expires after an interval from the last write/update that resets expiry | Heavy reads do not extend entry age |
| **Expire after access (idle TTL)** | Expires after an interval without qualifying access | Hot keys can survive long because reads keep extending TTL |
| **Absolute expiration** | Expires upon reaching a fixed timestamp | Fits scheduled cutoffs or release boundaries |
| **Refresh after write** | After an interval, entry becomes eligible for refresh per provider rules | Not synonymous with expiration; old copy may still be served during refresh |
| **Capacity eviction** | Entry removed due to memory/management policy | Can be lost before TTL; normally not a bug |
| **Invalidation** | Proactively removes entry when source changes | Needed when TTL cannot satisfy freshness limits |

For instance, rarely changing catalog data may use a 10-minute expire-after-write plus invalidation when admins edit categories. Conversely, a 10-minute expire-after-access on a hot key can let old copies live very long without invalidation or an absolute age cap.

In Caffeine, `refreshAfterWrite` enables reloading when an entry is eligible and accessed; it does not necessarily run in the background at exact second N if no requests arrive. Check how the provider handles stale copies and refresh failures before using it for tightly bounded data.

## 3. Handling TTL Boundaries Properly

Suppose a backend uses the rule "entry expires once elapsed time is **greater than or equal to** TTL":

```text
elapsed < ttl  -> valid in terms of time
elapsed >= ttl -> expired
```

This boundary yields clear tests. However, two other boundaries matter equally:

1. **Data-visibility boundary:** a request arriving right as an entry expires may miss, reload, or receive a copy undergoing refresh depending on policy.
2. **Source-effect boundary:** a source update can commit right after the entry is written, making the cached copy outdated **before TTL ends**.

Using `TTL = 60 seconds` does not mean data is "younger than 60 seconds since the last DB update." If cache loads v1 at `t=0` and DB commits v2 at `t=0.1 s`, the cache may return v1 nearly until `t=60 s` without invalidation. Staleness since source change is then nearly 59.9 seconds.

**Distinguish carefully:**

- *Entry age*: time since the cache wrote/loaded the entry.
- *Source staleness*: time since the source held a newer version than the returned value.
- *Data age*: time since the original info was created/updated, which can differ from both above.
- *Response age*: time since the response was formed; HTTP/CDN layers can apply their own age rules.

If the business requires "new copy visible within 5 seconds after commit," a 30-second TTL alone is insufficient. You need event invalidation, version checks, or a read path capable of verifying the authoritative source.

## 4. Monotonic Clocks vs. Wall Clocks Differ

Two ways of measuring time serve different purposes:

### 4.1. Monotonic Clock: Measuring Elapsed Intervals

Clocks like `System.nanoTime()` in Java are suited for measuring elapsed time. Values are not Unix timestamps and carry no calendar meaning. Standard computation:

```java
long start = System.nanoTime();

// ... operation to measure ...

long elapsedNanos = System.nanoTime() - start;
long elapsedMillis =
    java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
```

Never compare `System.nanoTime()` directly with `Instant.now()` or transmit nanoTime values between JVMs as shared deadlines. Its origin/zero point is arbitrary and meaningful only for durations within the appropriate context.

**Benefit:** calendar adjustments such as system clock changes or NTP jumps generally do not cause elapsed measurements to leap accordingly. This is the sensible choice for local TTLs and execution timings.

### 4.2. Wall Clock: Representing a Calendar Timestamp

When requirements say "expire at 00:00 UTC" or "promotion ends at a specific Instant," use a calendar clock:

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC();
Instant now = Instant.now(clock);
Instant expiresAt = Instant.parse("2026-12-06T00:00:00Z");

boolean expired = !now.isBefore(expiresAt);
```

Using `Instant`/UTC for timestamps exchanged across systems avoids timezone ambiguity. If a business rule states "midnight local time," **specify the concrete ZoneId**, explicitly convert that calendar point to an `Instant`, and then use that timestamp.

Never use timezone-less `LocalDateTime` as a distributed deadline. On daylight-saving transition days in some timezones, certain local times do not exist or occur twice. Nor is every "local day" always 24 hours long.

### 4.3. NTP Adjustments and Clock Jumps

Wall clocks can slew, jump forward, jump backward, or be misconfigured. That can cause absolute deadlines to appear early or late. Monotonic clocks avoid many of these issues when measuring duration inside one process, yet do not resolve differences across machines and are not an authority for calendar time.

| Need | Preferred Clock / Representation |
| --- | --- |
| Measure request latency | Monotonic time difference |
| 2.5-second local TTL | Duration + provider's monotonic ticker/clock |
| Expire at system-wide calendar milestone | UTC Instant + managed time source |
| Compare freshness across instances | Source revision/version or timestamps with known skew bounds |
| Validate expiring tokens | Instant with explicit protocol clock-skew rules |
| Compute remaining TTL across tiers | Remaining duration/deadline with trusted reference and safety margin |

No single clock type is optimal for every need.

## 5. Clock Skew Across Application, Redis, and Database

Suppose three clocks exist:

```text
DB clock:     12:00:00
App A clock:  12:00:08  (+8 seconds)
Redis clock:  11:59:58  (-2 seconds)
```

If App A computes "expire in 30 seconds" using its own absolute clock and tells Redis to expire at `12:00:38`, Redis may calculate a different remaining duration because it sees current time as `11:59:58`. In this idealized case, a 10-second discrepancy makes Redis's effective duration longer than intended.

**Way to eliminate one error source:** when needing a relative TTL, prefer sending a relative duration write command to the cache server (e.g., Redis `PX 30000`) so the cache server determines expiration from its own clock. Avoid sending absolute deadlines computed on a skewed application clock when the goal is simply "30 seconds from when the cache processes the command."

Still, Redis stores expiry internally as absolute timestamps on its server clock; major jumps on Redis's own clock can still cause keys to appear expired early or late. Keep system clocks healthy, monitor NTP, and test clock-skew scenarios when freshness constraints are tight.

### Same Instant, Different Representations

These represent the exact same point in time:

```text
2026-12-06T00:00:00Z
2026-12-06T07:00:00+07:00
```

By contrast, a bare string `2026-12-06 00:00:00` lacks timezone info and cannot be safely compared across machines.

### Clock Skew Is Not Just an Expiration Bug

If cache metadata carries `updatedAt` generated on App A while source timestamps come from DB B, subtracting them can yield *negative data age* or artificially inflated ages. When versioning is required, prefer monotonically increasing `revision` numbers issued by the source; if timestamps must be used, declare maximum allowed skew and handle uncertainty explicitly.

## 6. TTL Units: Seconds, Milliseconds, Nanoseconds

Essential conversion table:

| Duration | Seconds (s) | Milliseconds (ms) | Nanoseconds (ns) |
| --- | ---: | ---: | ---: |
| 1 second | 1 | 1,000 | 1,000,000,000 |
| 2.5 seconds | 2.5 | 2,500 | 2,500,000,000 |
| 1 minute | 60 | 60,000 | 60,000,000,000 |
| 1 hour | 3,600 | 3,600,000 | 3,600,000,000,000 |
| 1 24-hour day | 86,400 | 86,400,000 | 86,400,000,000,000 |

With configs like `ttl: 300` lacking a unit-specifying schema, three developers may read it as 300 ms, 300 s, or 300 minutes. The outcome can be near-zero cache hits or retaining wrong values thousands of times longer.

**Recommended convention:** at configuration boundaries and Java methods, use duration types like `java.time.Duration` or explicitly unit-tagged strings; convert to provider units **only at the API call site**.

```java
import java.time.Duration;

Duration ttl = Duration.ofMillis(2_500);
long ttlMillis = ttl.toMillis();    // 2500
long ttlSeconds = ttl.getSeconds(); // 2 (truncates fractional part)
```

`getSeconds()` or `toSeconds()` drops sub-second fractions of TTL. Never extract whole seconds and assume a 2.5-second TTL remains accurate.

### Rounding Risks

Suppose the requirement caps TTL at 2.5 seconds, yet a provider accepts only **integer seconds**:

- Truncating to 2 seconds: expires **earlier** than planned.
- Rounding up to 3 seconds: may serve stale data for 0.5 extra seconds, **violating** a 2.5-second upper bound.
- Using an API supporting milliseconds: preserves 2,500 ms at suitable resolution.

When a backend lacks sufficient resolution, pick rounding rules based on the **business contract**, not convenience. For hard freshness limits, never silently round up past the limit. For minimum retention requirements, rounding down may fall short.

### Overflow Risks

30 days in milliseconds:

\[
30 \times 24 \times 60 \times 60 \times 1000 = 2\,592\,000\,000\text{ ms}
\]

This exceeds the signed 32-bit `int` limit (2,147,483,647). Code like `int timeoutMs = 30 * 24 * 60 * 60 * 1000;` overflows in integer arithmetic before the result is even stored. Use `Duration`/`long` and validate backend bounds:

```java
Duration ttl = Duration.ofDays(30);
long millis = ttl.toMillis();    // 2592000000L
```

Large durations can still overflow when converted to nanoseconds, added to deadlines, or passed through SDKs with smaller caps. Validate allowed ranges rather than merely changing `int` to `long`.

## 7. Redis: EX, PX, EXAT, PXAT, and Returned TTL Values

Redis provides several ways to express lifetime, for example:

```redis
SET cache:product:t42:p17 "payload-v28" EX 30
SET cache:product:t42:p18 "payload-v17" PX 2500
EXPIRE cache:product:t42:p17 60
PEXPIRE cache:product:t42:p18 5000
```

Key meanings:

| Command / Option | Meaning |
| --- | --- |
| `SET ... EX 30` | Sets relative expiration of 30 **seconds** |
| `SET ... PX 2500` | Sets relative expiration of 2,500 **milliseconds** |
| `EXPIRE key 60` | Sets TTL in **seconds** on an existing key |
| `PEXPIRE key 5000` | Sets TTL in **milliseconds** |
| `EXAT` or `EXPIREAT` | Expires at Unix timestamp in **seconds** |
| `PXAT` or `PEXPIREAT` | Expires at Unix timestamp in **milliseconds** |

If the goal is storing for roughly 2.5 seconds, use `PX 2500` or a client API expressing `Duration` appropriately. If the goal is expiring at a clearly defined absolute point, `EXAT/PXAT` can fit, provided timestamp math and clock reliability are verified.

### Reading Remaining TTL

```redis
TTL cache:product:t42:p17
PTTL cache:product:t42:p18
```

Return values mean:

- Non-negative number: remaining duration, with `TTL` in seconds and `PTTL` in milliseconds.
- `-1`: key exists but **has no expiry set**.
- `-2`: key **does not exist** (may have expired or been deleted).

Do not confuse `-1` with "1 second left" or `-2` with "2 seconds left." `TTL` has 1-second resolution, insufficient to verify a 100–500 ms limit; use `PTTL` when millisecond inspection is needed. Even `PTTL` reflects **when Redis processed the command**, not a guarantee of remaining time when the request reaches users.

### Pitfall When Setting TTL to 0

Do not expect `SET key value EX 0` to create an "immediately expiring" entry across all clients/versions. In Redis, non-positive expire times in `SET EX/PX` options are invalid; separate expire APIs have command-specific semantics. Define upfront in your domain:

- Does TTL = 0 mean **do not cache**, delete immediately, or reject as invalid configuration?
- Is a negative TTL rejected as a validation error or used as a special sentinel?
- Is no TTL (infinite cache) permitted or forbidden?

The safest practice is usually **rejecting non-positive TTLs** when an API requires finite lifetimes, or explicitly bypassing caching per policy. Never let 0 or negative numbers leak unchecked to the backend.

## 8. Caffeine: Ticker and Expire-After-Write

Local JVM Caffeine caches support duration-based entry age limits. Illustrative configuration:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMillis(2_500))
    .build();

cache.put("product:t42:p17", "payload-v28");
```

**Characteristics to understand:**

1. With expire-after-write, `getIfPresent` calls do not automatically extend TTL.
2. Upon expiration, lookups follow Caffeine's mechanics; memory cleanup may occur at another time.
3. `expireAfterAccess` has different semantics and can prolong hot-key existence under continuous reads.
4. Local TTLs do not auto-sync with Redis or other JVMs. The same key loaded on instances at different times has different expiration boundaries.
5. Caffeine uses a suitable ticker to compute elapsed intervals, avoiding manual wall-clock timestamp math when only relative TTL is needed.

In applications with multi-tier caches, the freshness goal applies to the **returned value**, not merely each isolated entry.

### Testing TTL Boundaries Without Sleeping

Pass a controllable ticker into Caffeine to simulate time accurately:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong(0L);

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(nanos::get)
    .expireAfterWrite(Duration.ofMillis(2_500))
    .build();

cache.put("k", "v");

nanos.set(Duration.ofMillis(2_499).toNanos());
assertEquals("v", cache.getIfPresent("k"));

nanos.set(Duration.ofMillis(2_500).toNanos());
assertNull(cache.getIfPresent("k"));
```

This snippet is an illustrative excerpt to place **inside a JUnit test** with Caffeine/JUnit dependencies, not a standalone runnable Java file. It avoids `Thread.sleep()` and machine-speed flakiness. The simulated ticker is scoped only to the cache under test, never used as a system-wide clock.

## 9. Spring Cache: TTL Configured on CacheManager / Provider

Example:

```java
@Cacheable(cacheNames = "product-details", key = "#tenantId + ':' + #productId")
public ProductDto getProduct(String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
```

`@Cacheable` specifies **that calls are cached**; this annotation does not mandate one uniform TTL across all providers. TTL depends on `CacheManager` and the cache implementation. The key snippet is illustrative; include all fields altering results and enforce authorization.

Example Caffeine CacheManager configuration:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;

CaffeineCacheManager manager = new CaffeineCacheManager("product-details");
manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30)));
```

A Spring Data Redis CacheManager config can use `RedisCacheConfiguration.entryTtl(Duration)` per the deployed library version:

```java
import java.time.Duration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;

RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMillis(2_500));
```

These are illustrative configuration fragments; integrate proper beans, serialization, cache names, library versions, and runtime environments. Never assume every backend shares identical resolution or rounding just because both accept `Duration`.

**Real verification:** after writing a key via Spring, read `PTTL` directly from Redis to confirm remaining milliseconds (slightly under the configured duration due to elapsed time). If `PTTL = -1`, the key has no expiry; verify exact cache name and Spring key generation.

## 10. Multiple Cache Tiers Can Compound Data Age

This is an especially easy design bug to miss with Caffeine L1 and Redis L2.

Suppose both tiers have a 10-second TTL counted from **when each tier loads the value**:

```text
t = 0s    Redis L2 stores product v1 (expires at t=10s)
t = 1s    DB commits product v2, yet invalidation is lost
t = 9s    Caffeine L1 misses, reads v1 still valid per Redis TTL
          L1 stores v1 with its own 10s TTL (expires at t=19s)
t = 10s   Redis L2 expires v1
t = 18s   L1 can still serve v1
t = 19s   L1 expires
```

Here, v1 can continue being returned nearly 18 seconds after DB committed v2, even though **every tier had a 10-second TTL**.

**Root cause:** each tier starts its TTL from a different timestamp; local TTL gets "re-granted" when L1 loads from L2.

### Stopping Validity Extension Across Tiers

One approach is for L2 to provide **remaining TTL** or deadline metadata; when populating L1, L1 uses a TTL less than or equal to the remaining budget minus transit time and a safety margin.

\[
TTL_{L1} \leq \min(TTL_{L1,\text{max}},\ TTL_{L2,\text{remaining}} - \text{safety margin})
\]

If remaining TTL is non-positive, skip caching at L1. Reading `PTTL` and Redis value via separate commands can race; if strict correctness is needed, design consistent atomic reads of value plus expiry/version.

Moreover, **L2's remaining TTL does not guarantee the source hasn't changed**. For a commitment like "everywhere sees the new copy within 5 seconds of DB commit," invalidation/versioning, source-relative staleness bounds, and cross-instance checks remain necessary. Never treat the formula above as a standalone strong-consistency guarantee.

## 11. Relative TTL vs. Absolute Deadline Across Systems

Suppose business rules require a promo code to expire at **00:00 on January 1 in the market's timezone**. If every instance sets TTL = 24 hours at load time, an entry loaded the evening before can outlive the promotion. In this case, compute a calendar deadline from the exact `ZoneId` and convert to `Instant`.

Conversely, for a cache rule "keep for 30 seconds from Redis write," relative TTL `PX 30000` is usually appropriate and avoids direct dependence on the sender's application clock.

| Requirement | Easily Controlled Representation |
| --- | --- |
| "Entry lives at most 2.5 seconds after storage" | Relative Duration 2,500 ms |
| "Expires at 00:00 UTC" | Instant / Unix timestamp with explicit units |
| "Expires at end of day in market X" | Local date + ZoneId + calendar rules, then convert to Instant |
| "New copy visible 5 seconds after DB commit" | Source-based freshness contract, versioning/invalidation, not TTL alone |
| "Do not keep rarely accessed keys over 10 minutes" | Expire-after-access if that is genuinely the desired condition |
| "Refresh after 1 minute yet temporarily return old copy" | Refresh policy plus separate stale bound |

When sending application-computed absolute deadlines to Redis, account for clock skew between the deadline generator and the server. For invariant business timestamps, use UTC timestamps provided/computed by an authoritative time source and explicitly define clock-skew handling.

## 12. Freshness Limits, TTL, and Refresh Differ

**TTL is an entry retention policy**; **a freshness contract is a condition on data accuracy relative to the source**. They are related, not identical.

Consider two configs:

**Config A:** `expireAfterWrite = 30s`. If the DB changes 1 second after a cache put, the cached copy may still be used for nearly 29 more seconds unless invalidated.

**Config B:** `refreshAfterWrite = 30s`, yet refreshes run slowly or fail. Depending on the mechanism, the application may keep using the old copy past 30 seconds; refresh is not inherently a stale-blocking boundary.

Therefore, write contracts such as:

> After an administrator updates configuration confirmed by DB commit, new reads on any replica must see the new version within at most 5 seconds; when freshness cannot be verified, do not serve expired copies.

From that contract, design:

1. Invalidation/events on source changes.
2. Versioning or generations to stop old loaders from writing stale copies back.
3. TTL as a fallback layer and capacity bound.
4. Retries, alerts, and read fallbacks for lost events.
5. Measurements of actual lag from commit until readers stop seeing old copies.

### Stale-While-Revalidate and Stale-If-Error

Some designs allow returning values past a refresh threshold while reloading or during source errors. Define **two separate limits**:

- *Duration an entry is considered fresh.*
- *Maximum duration stale serving is still permitted.*

If stale fallback runs unbounded during a Redis/DB outage, data can stay stale for hours despite an advertised "60-second TTL." Never apply stale fallback to payment/inventory decisions needing an authoritative source unless the business designed proper consistency mechanisms.

## 13. Edge Cases to Specify Upfront

| Edge Case | Design Question | Handling Direction |
| --- | --- | --- |
| TTL = 0 | Skip caching or delete immediately? | Define explicitly; validate before calling provider |
| Negative TTL | Sentinel or invalid config? | Never pass unchecked to expiry APIs |
| TTL smaller than resolution | What happens to 500 µs on a ms-only backend? | Reject/bypass or round under control; never silently change meaning |
| Very large TTL | Risk of overflow or unbounded memory? | Cap duration; verify provider and eviction |
| Source load takes 3 seconds | Does TTL start at fetch start or cache put? | Document provider start point; measure source-based freshness |
| Entry evicted before TTL | Is it a bug? | Usually normal; measure misses/loads and capacity |
| Redis returns `PTTL = -1` | Does value live forever? | Currently has no expiry; audit policy |
| Redis returns `PTTL = -2` | Why is key gone? | May be expired, deleted, or never existed; inspect events |
| Source updates right at expiry boundary | Which copy do pre/post-update loaders get? | Use versioning and race tests |
| Single instance restarts | Local deadlines lost, cache reloads | Never reuse old nanoTime; protect source freshness |
| System timezone changes | Do calendar deadlines shift? | Use explicit ZoneId/Instant; avoid default timezone |
| Redis clock jumps | Can expirations fire early/late? | Sync/monitor clocks; never use TTL as sole consistency mechanism |

**Especially for negative caching:** caching a "does not exist" result for 10 seconds is still an entry with freshness. If the entity is created after 1 second, readers may continue receiving "does not exist" without invalidation; TTL does not automatically detect newly added source data.

## 14. Preventing Stampedes When Many TTLs End Together

A warm-up wave can load 20,000 keys into Redis within a few seconds, all with TTL = 60 seconds. After 60 seconds, huge numbers of keys expire near-simultaneously, spiking DB requests.

Mitigations can include:

- **TTL jitter:** spread expiration timestamps to avoid simultaneous misses. When freshness has a *hard upper bound*, use downward jitter (e.g., random reduction up to 10%) instead of extending past the bound.
- **Single-flight:** coalesce misses for the same key into one load per instance.
- **Cross-instance coordination:** when needed, use distributed coalescing with deadlines and stale-overwrite protection; shared Redis does not automatically coalesce app DB loads.
- **Concurrency-bounded refresh:** reload hot keys ahead of the boundary without overloading the source.
- **Admission / capacity planning:** avoid caching unique keys that are never re-read.
- **Graceful degradation:** return stale only when business rules allow; otherwise handle errors/bypass appropriately.

TTL jitter is a load-smoothing tool; **it does not fix clock skew, missing key dimensions, or lost invalidations**.

## 15. Designing Safe TTL Configuration in Applications

Define configs with **explicit units and bounds**, for example:

```yaml
cachePolicy:
  productDetailsTtl: "PT30S"
  categoryListTtl: "PT5M"
  shortLookupTtl: "PT2.5S"
```

These values use `Duration`'s ISO-8601 format, avoiding unitless numeric strings. When parsing, validate per data class:

```java
import java.time.Duration;

public static Duration validateTtl(String configured) {
    Duration ttl = Duration.parse(configured);
    Duration max = Duration.ofDays(7);

    if (ttl.isZero() || ttl.isNegative() || ttl.compareTo(max) > 0) {
        throw new IllegalArgumentException("TTL must be > 0 and <= 7 days");
    }
    return ttl;
}
```

The 7-day cap here is an **illustrative rule**, not a universal recommendation. Choose limits from actual freshness, source load, and capacity.

Once using `Duration`, avoid passing unitless `long` numbers through multiple layers:

```java
// Ambiguous: callers don't know if 30000 means ms or s.
cacheStore.put(key, value, 30000);

// Clearer: API accepts Duration.
cacheStore.put(key, value, Duration.ofSeconds(30));
```

If method signatures cannot change, use explicitly unit-named variables like `ttlMillis` and validate bounds before calling SDKs. Also add tests to catch default-TTL changes in providers during library upgrades.

## 16. Deterministic Time Testing

Time tests relying on `Thread.sleep(2500)` are slow and flaky under heavy CI load. For accurate testing:

1. Use a **fake ticker** for local TTLs, like the Caffeine example in Section 8.
2. Inject `java.time.Clock` for business deadlines and test multiple timestamps.
3. Use real Redis in integration tests to verify `EX/PX`, `TTL/PTTL`, round-trips, and actual semantics; never extrapolate fake-Caffeine behavior to Redis.
4. Test **clock skew** between the application and Redis if absolute-deadline logic exists.
5. Test load–update–invalidate races and multi-tier caches as well.

### Suggested Test Matrix

| Test | Verification Step | Expectation |
| --- | --- | --- |
| 2,500 ms boundary | Lookup at 2,499 ms and 2,500 ms with fake ticker | Hit before boundary, expired at boundary per policy |
| Passing 2.5 s to Redis | Write with `PX 2500`; read `PTTL` right after write | Near 2,500 ms minus elapsed; not truncated to 2 seconds |
| TTL 0 / negative config | Validate config | Rejected or handled explicitly per contract |
| 30-day TTL | Convert to ms as `long` | No `int` overflow |
| Absolute deadline | Use `Clock.fixed` before/at/after deadline | Consistent behavior at boundary |
| Timezones | Compute same Instant under UTC and +07:00 | Identical global timestamp |
| Local midnight | Test a ZoneId with DST | Do not assume every day is 24 hours |
| NTP / clock skew | App clock +10 s ahead when sending absolute expiry | Discrepancy caught or relative commands used appropriately |
| Multi-tier L1/L2 | L1 loads when L2 is near expiration | L1 is not extended past remaining budget |
| Refresh failure | Simulate slow/throwing load | Does not serve stale past business limit |
| Source write near expiry | DB commits new version during stale load | No backward overwrite; readers get appropriate version |
| Lost invalidation event | One L1 instance misses update | Fallback/version check meets SLO |
| Eviction before TTL | Fill capacity | Requests may miss yet never return wrong values |

### Real-Time Testing Pitfalls

Do not assert that Redis `PTTL` always returns exact 2,500 right after `SET`: network and processing time already elapsed. In integration tests, use justified tolerances and verify `PTTL` decreases over time rather than asserting exact milliseconds.

When verifying hard deadlines, use deterministic clocks/snapshots rather than extrapolating from random CI timing runs.

## 17. Measuring Operational TTL Effectiveness

To design TTL well, track both **cache efficiency** and **staleness of served data**.

| Metric | Question to Answer |
| --- | --- |
| `cache_hit_total`, `cache_miss_total` | How many reads is TTL letting the cache reuse? |
| `cache_expiration_total` | How many entries expired due to time? |
| `cache_eviction_total` | How many entries were evicted for capacity before TTL ended? |
| `cache_load_duration_seconds` | How much latency and source load does a miss incur? |
| `cache_refresh_failures_total` | How many refreshes failed? |
| `cache_stale_served_total` | How often were copies stale relative to source returned? |
| `cache_stale_age_seconds` | How long after source changes were old copies returned? |
| `cache_clock_offset_seconds` | Which hosts show significant clock skew vs. sync source? |
| `cache_l1_l2_ttl_gap_seconds` | Is L1 extending lifetimes beyond L2? |
| `cache_memory_bytes` | Are long TTLs pushing the working set past memory budget? |

Some metrics require custom service instrumentation or probes; they do not appear automatically in every `CacheManager`. Never attach raw cache keys or user data as metric labels; high cardinality overloads observability systems and risks leaking info.

### Evaluating Configurations

- Compare TTL settings under matching traffic, measuring hit rate, p95/p99 latency, DB/API QPS, and memory.
- Test cold caches, mass simultaneous expirations, and source updates mid-TTL.
- Measure lag from **source commit** to **last observation of old copy**, across all instances and cache tiers.
- Monitor host clock skew and record age via trustworthy revisions/metadata.
- Never pick a TTL just because hit rate rose; a long TTL may boost hit rate while violating freshness.

## 18. Case Study Exercise: Finding Bugs in TTL Config

A service has this configuration:

- Redis L2 stores catalog entries with a 10-second TTL.
- Caffeine L1 on each replica also has 10-second expire-after-write.
- On an L1 miss at `t=9 s`, the app reads from Redis and grants 10 seconds to the L1 copy.
- DB commits catalog v2 at `t=1 s`, yet the invalidation event is lost.
- Another module converts `2,500 ms` into whole seconds and calls `EXPIRE`.
- Another service sends `EXAT` using a timestamp from an app clock running 8 seconds fast relative to Redis.
- Business contract: new copies must appear within 5 seconds after DB commit.

**Questions:**

1. Why do two 10-second TTLs fail to guarantee old data disappears within 10 seconds after commit?
2. If L1 keeps returning v1 near `t=19 s`, roughly how long is stale lag since the v2 commit?
3. What happens when converting `2,500 ms` to whole seconds? Which Redis API is more suitable?
4. When the client runs 8 seconds faster than Redis, how can client-computed absolute deadlines skew?
5. Which mechanisms must be added to meet the 5-second limit, even when events are lost?
6. Propose three time tests and five metrics to verify the fix.

### Reference Hints

- **Multi-tier TTL:** L1 starts a new 10-second cycle at `t=9 s`, keeping v1 alive near `t=19 s` even though Redis expired at `t=10 s`.
- **Stale age:** with v2 committed at `t=1 s`, v1 served near `t=19 s` is nearly **18 seconds** stale, breaching the 5-second contract.
- **Units:** 2,500 ms truncates to 2 seconds; `PX 2500` or `PEXPIRE 2500` accurately represents millisecond requirements.
- **Clock skew:** absolute deadlines computed on a faster client can make Redis retain keys longer than intended. For relative TTLs, prefer Redis `PX`; for business deadlines, use managed clocks/timestamps.
- **5-second freshness:** reliable invalidation, version/generation checks, or source-verifying read paths past thresholds, alongside protecting slow loaders and every L1. Use suitable TTL as a fallback; if freshness cannot be proven, bypass cache or error per contract.
- **Tests:** fake ticker at boundaries, simulating L1 loading when L2 nears expiry, testing lost events/skewed clocks and source-write races. **Metrics:** stale age, stale-served, invalidation lag, clock offset, L1/L2 TTL gap, hits/misses, and DB QPS.

## 19. Pre-Production TTL Checklist

- [ ] Documented whether TTL is a duration or absolute deadline, with units and start point.
- [ ] Selected expire-after-write, expire-after-access, or refresh matching real needs.
- [ ] Defined handling for 0, negative, tiny, and huge TTLs plus overflow risks.
- [ ] Avoided passing `int` or unitless numbers across application layers.
- [ ] Confirmed whether APIs/providers expect seconds, milliseconds, or Unix timestamps.
- [ ] Distinguished monotonic elapsed time from wall-clock/Instant for calendar milestones.
- [ ] Checked clock synchronization across DB, app, and Redis, especially for absolute deadlines.
- [ ] Established multi-tier TTL rules so stale copies are not granted full fresh lifetimes.
- [ ] Defined freshness contracts from source change time, not merely from cache put time.
- [ ] Designed invalidation/versioning compatible with the source and all replicas.
- [ ] Explicitly capped how long refresh/stale fallbacks may serve old data.
- [ ] Tested time boundaries using simulated tickers/Clocks and real backends.
- [ ] Tested mass key expirations, cache stampedes, and upstream errors.
- [ ] Measured latency, source load, memory, and stale age under operational conditions.

## Conclusion

TTL is a **duration with a specific unit and start point**; absolute expiration is a **timestamp requiring shared understanding of clocks and timezones**. Bugs at boundaries, second/millisecond conversions, clock skew, or re-granting TTLs across tiers can make caches return stale data far longer than the visible config implies.

When applying Caffeine, Redis, and Spring Cache, use `Duration` and monotonic tickers for elapsed time, `Instant` for calendar deadlines, verify expire commands use the right units, and maintain a freshness contract independent of TTL. Combine invalidation, version/fencing, refresh controls, and stale-age measurement so caching genuinely lowers latency and source load while using capacity efficiently and preserving correctness.
