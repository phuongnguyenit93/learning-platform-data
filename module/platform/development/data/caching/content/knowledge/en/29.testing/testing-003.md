# Testing TTL With a Controllable Clock

## Learning Objectives

After completing this lesson, you will be able to:

- Explain cache TTL (*time-to-live*), distinguishing **physical expiration** from **no longer being permitted to serve** under business policy.
- Distinguish wall-clock time `java.time.Clock` from elapsed-time measurement `com.github.benmanes.caffeine.cache.Ticker`; choose the right time injection point when testing.
- Test exact **before-deadline, at-deadline, and after-deadline** instants without `Thread.sleep` or depending on CI runner speed.
- Write small, thread-safe `ManualClock` and `ManualTicker` utilities to reproduce `expireAfterWrite`, `expireAfterAccess`, soft/hard TTL, and races occurring during refresh.
- Understand `@Cacheable`, `CaffeineCacheManager`, Redis `EX/PX/PTTL`, and the limits of fake clocks against a Redis server.
- Design tests for stale-while-revalidate (SWR), stale-if-error (SIE), cache stampedes, stale refills, version guards, negative caching, and multi-tier Caffeine/Redis caches.
- Set distinct expectations for unit, component, integration, and chaos tests; measure correctness, source queries, latency, and hit/eviction metrics.

## 1. Why Are TTL Tests Often Flaky?

In the **DATA_CACHING** module, cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching reduce latency and source load while preserving freshness and correctness. When practicing with Caffeine, Redis, and Spring Cache, a common test pattern looks like:

```java
cache.put("p:42", product);
Thread.sleep(1001);
assertNull(cache.getIfPresent("p:42"));
```

This snippet looks straightforward: 1-second TTL, wait 1,001 ms, then check. Yet it has several drawbacks:

- **Slow:** hundreds of TTL tests can add minutes to CI runs.
- **Non-deterministic:** a thread may pause due to GC, the OS scheduler, or an overloaded CI host; `sleep` only enforces a *minimum* wait under environment conditions.
- **Hard to test boundaries:** you cannot reliably wait `999,999,999 ns` and then `1,000,000,000 ns`.
- **Hard to reproduce races:** making a loader finish right after a hard deadline or invalidation cannot be scheduled reliably with `sleep` alone.
- **Wrong time source:** changing the application's `Clock` does not advance TTL inside the Redis server.
- **Wrong conclusion:** a cache can still hold a key in internal data structures after it **stops returning it on lookup**; checking entry count instead of servability gives misleading results.

A good TTL test needs **controllable time**, **controllable event ordering**, and **clear invariants**.

## 2. TTL Has More Than One Meaning

A cached value can carry multiple deadlines:

| Boundary | Meaning | Where it usually lives |
| --- | --- | --- |
| **Time-to-live after write** | Entry is no longer returned once enough time elapses since write | Caffeine `expireAfterWrite`; Redis `PX` |
| **Time-to-idle** | Entry expires after a period without qualifying access | Caffeine `expireAfterAccess` |
| **Soft refresh deadline** | Refresh should start; stale copy may still be served during refresh | Application logic; `refreshAfterWrite` has distinct semantics |
| **Hard business deadline** | From this point onward, stale data must never be returned | Envelope and read coordinator |
| **Business validity** | Quote/license/policy expires per business domain | Authoritative source |
| **Physical retention** | Data may linger in cache/storage prior to cleanup | Caffeine/Redis memory, backups per policy |

A Redis TTL alone does not enforce all of these policies. A snapshot present in Redis with a low `sourceVersion`, wrong tenant, or past `businessValidUntil` must still be rejected.

### A Cache Value With Complete Metadata

```java
public record ProductSnapshot(
    String tenantId,
    long productId,
    long sourceVersion,
    String title,
    Instant loadedAt,
    Instant softRefreshAt,
    Instant hardExpiresAt,
    Instant businessValidUntil
) {}
```

This is an **immutable DTO** for illustration. In practice, locale, currency, schema version, or permission scope may also apply and should be factored into keys/authorization.

## 3. Setting Invariants at Three Time Points

Suppose a snapshot has:

```text
loadedAt      = 2026-12-05T10:00:00Z
softRefreshAt = 2026-12-05T10:01:00Z
hardExpiresAt = 2026-12-05T10:05:00Z
validUntil    = 2026-12-05T10:04:00Z
```

A contract can define:

- `now < softRefreshAt`: **FRESH**, served immediately if version/permissions match.
- `softRefreshAt <= now < min(hardExpiresAt, businessValidUntil)`: **SOFT_STALE**, served only if the read path allows, while refreshing or falling back per policy.
- `now >= min(hardExpiresAt, businessValidUntil)`: **INVALID**, never served.
- `sourceVersion < minimumSourceVersion`: **INVALID**, even before the soft deadline.
- Resource revoked or caller lacks permission: **INVALID**, regardless of remaining TTL.

**The standard boundary is half-open**: valid when `now.isBefore(deadline)`, invalid right at `now.equals(deadline)`. If the domain chooses a different convention, state it explicitly and test consistently.

| Inspection instant | Expectation |
| --- | --- |
| `10:00:59.999999999Z` | Still before soft deadline |
| `10:01:00Z` | Enters soft-stale window |
| `10:03:59.999999999Z` | Still before business validity |
| `10:04:00Z` | Business validity ended; must not be returned |
| `10:05:00Z` | Past hard deadline; definitely must not be returned |

Tests should verify the **exact equality boundary**, not just "1 second after expiry".

## 4. Two Time Axes: Clock and Ticker

**`java.time.Clock`** supplies instants on the calendar timeline, such as `Instant.now(clock)`. It suits comparing absolute deadlines like `validUntil`, source snapshot generation times, or published data age.

**Caffeine's `Ticker`** supplies **elapsed nanoseconds** along a relative axis. It suits testing retention rules like `expireAfterWrite(Duration)` or `expireAfterAccess(Duration)`.

| Criterion | `java.time.Clock` | Caffeine `Ticker` |
| --- | --- | --- |
| API | `instant()`, `millis()`, timezone | `read()` returns `long` nanoseconds |
| Axis | Wall-clock, can shift due to NTP/clock adjustments | Elapsed time per implementation |
| Typical use | `validUntil`, absolute hard deadlines, events | Internal Caffeine TTL, time-to-idle |
| How to fake | `Clock.fixed`, custom `Clock` | Inject auto-incrementing `Ticker` |
| Scope of control | Application using the injected `Clock` | Caffeine instance built with that ticker |
| Does not control | Redis server TTL, default Caffeine ticker | Redis TTL, `Instant.now()` calls elsewhere |

**Do not swap `Clock.systemUTC()` in a test and expect `Caffeine.expireAfterWrite` to follow it.** If Caffeine uses the system ticker, its time still advances in real wall time.

### Why Not Use Wall-Clock to Measure Elapsed TTL?

Suppose an admin or NTP steps the system clock backward by 30 seconds. If a TTL is calculated as `Instant.now() - lastWrittenAt`, stepping backward can unintentionally extend the value's lifetime. A monotonic ticker (according to its underlying time source) is better suited for elapsed durations. Conversely, a quote expiring at an absolute UTC timestamp still requires wall-clock/business time and a clock-skew strategy.

## 5. Design Time Injectability Before Writing Tests

To keep tests independent of the environment, the application must **explicitly accept time sources via dependency injection**:

```mermaid
flowchart TD
    T[Test] --> MC[ManualClock]
    T --> MT[ManualTicker]
    T --> EX[Deterministic executor]
    MC --> P[Read policy: soft/hard/business deadline]
    MT --> C[Caffeine expiration]
    EX --> R[Refresh and async callbacks]
    P --> CO[Read coordinator]
    C --> CO
    R --> CO
    CO --> DB[Fake or controlled source]
```

Dimensions to separate:

1. **Application TTL logic:** inject `Clock`.
2. **Caffeine expiration:** inject `Ticker` when building the cache.
3. **Async refresh/retry:** inject a controllable `Executor` or scheduler.
4. **Real Redis TTL:** cannot be fast-forwarded by a JVM `Clock`; requires integration tests with a Redis server/connection.
5. **Transaction/invalidation:** use controllable event ordering or appropriate transaction tests.

A test that controls `Clock` while running refresh on a real thread pool and expiring Redis via server clock can still be flaky.

## 6. Writing a Thread-Safe ManualClock for Unit Tests

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class ManualClock extends Clock {
    private final AtomicReference<Instant> now;
    private final ZoneId zone;

    public ManualClock(Instant initial) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)),
             ZoneOffset.UTC);
    }

    private ManualClock(AtomicReference<Instant> now, ZoneId zone) {
        this.now = now;
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new ManualClock(now, newZone); // Shares state, changes view.
    }

    @Override
    public Instant instant() {
        return now.get();
    }

    public void advance(Duration duration) {
        if (duration.isNegative()) {
            throw new IllegalArgumentException("No backward advance");
        }
        now.updateAndGet(t -> t.plus(duration));
    }

    public void set(Instant instant) {
        now.set(Objects.requireNonNull(instant));
    }
}
```

This code is for **testing the application**, not replacing the system clock for all libraries. `AtomicReference` ensures multiple threads see consistent values; event ordering still requires synchronization in concurrency tests.

In production, inject the real `Clock` via a bean:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Tests can instantiate `ManualClock` directly or override the `Clock` bean in the Spring test context. Do not scatter zero-arg `Instant.now()` calls across business logic if controllable TTL testing is needed.

## 7. Using Clock.fixed for Stateless Predicate Tests

If a test checks a single instant, `Clock.fixed` suffices and reduces mutable state:

```java
Instant instant = Instant.parse("2026-12-05T10:04:00Z");
Clock clock = Clock.fixed(instant, ZoneOffset.UTC);
assertEquals(instant, Instant.now(clock));
```

Benefits:

- No `sleep`.
- No scheduler needed.
- Identical results whether CI is busy or idle.
- Tests can create separate `Clock.fixed` instances at **just-before**, **at-boundary**, and **just-after** to verify logic.

When simulating **the same coordinator** across multiple reads/refreshes, step `ManualClock` forward incrementally.

## 8. Testing Hard Deadlines in Domain Policy

```java
public final class ProductFreshness {
    private final Clock clock;

    public ProductFreshness(Clock clock) {
        this.clock = clock;
    }

    public boolean canServe(
            ProductSnapshot snapshot,
            String expectedTenant,
            long minVersion) {
        Instant now = clock.instant();
        return snapshot != null
            && snapshot.tenantId().equals(expectedTenant)
            && snapshot.sourceVersion() >= minVersion
            && now.isBefore(snapshot.hardExpiresAt())
            && now.isBefore(snapshot.businessValidUntil());
    }

    public boolean isFresh(ProductSnapshot snapshot) {
        return clock.instant().isBefore(snapshot.softRefreshAt());
    }
}
```

A JUnit Jupiter test:

```java
@Test
void hardDeadlineIsExclusive() {
    Instant base = Instant.parse("2026-12-05T10:00:00Z");
    ManualClock clock = new ManualClock(base);
    ProductFreshness freshness = new ProductFreshness(clock);
    ProductSnapshot snap = new ProductSnapshot(
        "t9", 42L, 17L, "Desk",
        base,
        base.plusSeconds(60),
        base.plusSeconds(300),
        base.plusSeconds(240)
    );

    clock.advance(Duration.ofSeconds(239));
    assertTrue(freshness.canServe(snap, "t9", 17L));

    clock.advance(Duration.ofSeconds(1));
    assertFalse(freshness.canServe(snap, "t9", 17L));
    // 10:04:00 = businessValidUntil, even though hardExpiresAt is 10:05.
}
```

Also test:

- `minimumVersion=18` rejects v17 from the start.
- Tenant `t10` cannot use a `t9` snapshot.
- `isFresh` flips from true to false right at the soft deadline.
- When `hardExpiresAt` is earlier than `businessValidUntil`, the hard deadline wins.
- `null` values, UTC timezone, and timestamp precision (ns/ms) if a codec truncates.

**Security note:** this method checks only tenant ID and version; it **does not prove the caller currently has permission**—real authorization requires a policy step outside the cache.

## 9. Controllable Clock for Relative TTL Without Caffeine

Not every TTL lives in a library. A simple cache-aside implementation can store `expiresAt`:

```java
public record CachedValue<T>(T value, Instant expiresAt) {
    public boolean isValid(Clock clock) {
        return clock.instant().isBefore(expiresAt);
    }
}

static <T> CachedValue<T> cacheFor(
        T value, Duration ttl, Clock clock) {
    if (ttl.isNegative() || ttl.isZero()) {
        throw new IllegalArgumentException("TTL must be positive");
    }
    return new CachedValue<>(value, clock.instant().plus(ttl));
}
```

Test:

```java
ManualClock clock =
    new ManualClock(Instant.parse("2026-12-05T00:00:00Z"));
CachedValue<String> value =
    cacheFor("hello", Duration.ofSeconds(10), clock);

clock.advance(Duration.ofNanos(9_999_999_999L));
assertTrue(value.isValid(clock));

clock.advance(Duration.ofNanos(1));
assertFalse(value.isValid(clock));
```

This is a **logical TTL check**; it does not automatically delete the entry from a Map/Redis. If the code also uses Caffeine `expireAfterWrite` to evict entries physically, configure and test **both time sources** when they serve distinct roles.

## 10. Writing a ManualTicker for Caffeine

Caffeine accepts a `Ticker` via `.ticker(...)`. A minimal implementation:

```java
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

public final class ManualTicker implements Ticker {
    private final AtomicLong nanos = new AtomicLong();

    @Override
    public long read() {
        return nanos.get();
    }

    public void advance(Duration delta) {
        if (delta.isNegative()) {
            throw new IllegalArgumentException("No backward advance");
        }
        nanos.updateAndGet(n ->
            Math.addExact(n, delta.toNanos()));
    }
}
```

- `Ticker.read()` returns elapsed nanoseconds as a `long`, not Unix epoch milliseconds.
- `ManualTicker` here suits test time ranges that do not overflow and valid `Duration.toNanos()`; production Caffeine uses a real ticker.
- Do not step the ticker backward to simulate system clock jumps; use a separate `Clock` or dedicated injection for wall-clock skew scenarios.
- Share **one ticker instance** with the exact cache under test; never construct a new ticker before each lookup.

## 11. Testing expireAfterWrite at the Exact Boundary

```java
@Test
void expiresExactlyAfterWriteTtl() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(5))
        .build();

    cache.put("p:42", "v17");

    ticker.advance(Duration.ofNanos(4_999_999_999L));
    assertEquals("v17", cache.getIfPresent("p:42"));

    ticker.advance(Duration.ofNanos(1));
    assertNull(cache.getIfPresent("p:42"));

    // cleanUp() is needed only when testing maintenance/size/listener events.
    cache.cleanUp();
}
```

Caffeine treats an entry that has reached its elapsed lifetime as expired for valid lookups; there is no need to wait for background maintenance to assert `getIfPresent` returns `null`. However, cleanup, eviction listeners, and `estimatedSize()` have their own maintenance semantics and may need `cleanUp()` to test **physical eviction** state.

### Avoid Asserting Entry Count Immediately After Advancing the Ticker

```java
ticker.advance(Duration.ofMinutes(10));
assertEquals(0, cache.estimatedSize()); // May be unstable before maintenance.
```

Caffeine may purge expired entries lazily during operations or background maintenance; `estimatedSize()` does not necessarily reflect entries that are already unreadable immediately. To verify removal listeners, call `cleanUp()` with a controllable executor and inspect the actual removal cause per the real API.

## 12. Testing expireAfterAccess: Reads Can Extend Expiry

Idle-based TTL differs from after-write TTL:

```java
@Test
void accessExtendsIdleDeadline() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterAccess(Duration.ofSeconds(10))
        .build();
    cache.put("k", "value");

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("value", cache.getIfPresent("k"));
    // A successful read can extend idle expiry per access semantics.

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("value", cache.getIfPresent("k"));

    ticker.advance(Duration.ofSeconds(10));
    assertNull(cache.getIfPresent("k"));
}
```

Using `expireAfterAccess` to enforce a **hard business deadline** lets a hot cache stay alive indefinitely, violating maximum staleness. To enforce a hard TTL cap, keep an **immutable logical deadline** inside the value and check it on every read, or combine with an appropriate after-write/hard constraint.

### Important Distinctions

- `expireAfterWrite`: a `put` update generally resets the entry's write age.
- `expireAfterAccess`: valid accesses reset idle age.
- `refreshAfterWrite`: **not expiration**; once eligible, Caffeine may keep returning the old value while refresh runs.

Do not assume `refreshAfterWrite=1 minute` evicts the entry at exactly 1 minute.

## 13. Physical TTL and Serving Deadlines Can Differ

Suppose a Catalog API wants to:

- Start refreshing after 1 minute.
- Allow stale values for up to 5 minutes on source errors.
- Stop serving after 4 minutes of business validity.
- Keep entries physically in Caffeine for 7 minutes so a fallback candidate exists.

Example:

```java
ManualClock clock = new ManualClock(
    Instant.parse("2026-12-05T10:00:00Z"));
ManualTicker ticker = new ManualTicker();

Cache<Long, ProductSnapshot> local = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofMinutes(7))
    .build();
```

**Read eligibility** is checked by `ProductFreshness.canServe`. As the test advances both `Clock` and `Ticker`:

```text
T+2 min: Caffeine retains entry; business logic may serve soft-stale.
T+4 min: Caffeine still retains entry; businessValidUntil reached => REJECT.
T+5 min: hardExpiresAt also expired; still REJECT.
T+7 min: Caffeine physically expires entry.
```

A bad test uses `cache.getIfPresent(...) != null` alone to judge validity. Caffeine can still return a non-null reference when **the application must reject it** due to business deadlines.

### Do Not Reset Source Deadlines Across Tiers

A Redis GET at 10:03 does not turn `loadedAt=10:00` into 10:03. Creating a fresh DTO with `hardExpiresAt=now+5m` on every Redis → Caffeine copy lets the same old data survive forever across L1 warm-up cycles.

Keep `loadedAt`/`softRefreshAt`/`hardExpiresAt`/`businessValidUntil` as metadata carried with the snapshot, never recomputed at cache-hit time.

## 14. Stale-While-Revalidate Needs a Controllable Executor

SWR has at least two paths:

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Caffeine
    participant X as Refresh executor
    participant O as Origin
    R->>C: Read after softRefreshAt
    C-->>R: Return valid stale snapshot
    C->>X: Schedule refresh once/key
    X->>O: Load source
    O-->>X: Newer version snapshot
    X->>C: Guarded put if still valid
    R->>C: Next read
    C-->>R: New snapshot
```

`ManualTicker` or `ManualClock` controls only **when a refresh becomes eligible**, not **whether the async task has finished yet**.

If a test advances the ticker and immediately asserts the new value without synchronizing completion, CI will fail sporadically.

### Deterministic Executor for Small Tests

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        tasks.add(task);
    }

    int pendingTasks() {
        return tasks.size();
    }

    void runNext() {
        Runnable task = tasks.remove();
        task.run();
    }

    void runAll() {
        while (!tasks.isEmpty()) {
            runNext();
        }
    }
}
```

This implementation is **for single-threaded tests only**. If a concurrent source genuinely runs across multiple threads, use a thread-safe queue or compatible test scheduler; never assume an unsynchronized `ArrayDeque` is safe for concurrency tests.

A simple refresh abstraction:

```java
public interface RefreshScheduler {
    void refresh(String key);
}
```

The test setup can inject `ManualExecutor`, assert the stale version is still served before `runAll()`, and verify the new version only after `runAll()`.

### Do Not Force Caffeine to Handle Every SWR Detail

Caffeine's `refreshAfterWrite` has specific semantics with `LoadingCache`/`AsyncLoadingCache`; if policy requires source-driven `softRefreshAt` and `hardExpiresAt`, a dedicated read coordinator can be easier to test. When using Caffeine native refresh, build fixtures with `CacheLoader.reload(...)` and a deterministic executor to know precisely when old values are returned and when reload completes.

## 15. SWR Test Scenario With Explicit Event Ordering

Suppose version 17 is in the cache:

```text
Setup:
  clock=10:00:00, ticker=0
  soft=10:01, hard=10:05
  source.latestVersion=18
  manualExecutor.pending=0

T0: read
  expected v17 fresh
  expected refresh calls=0

Advance clock/ticker to 10:01:00.
T1: read
  expected v17 soft-stale if policy permits
  expected refresh tasks pending=1

T2: read 100 more times same key (without running executor)
  expected v17, pending still=1 with single-flight
  expected source calls unchanged

T3: run refresh task
  expected source load v18 exactly once
  expected version guard accepts v18

T4: read
  expected v18 fresh
  expected loadedAt/hard deadline metadata of v18 accurate
```

These assertions clarify the **lifecycle**. Do not use `Thread.sleep(100)` to "wait for the task" when you already have a manual executor; use `runNext`/`runAll`, or `Future`/`CountDownLatch` with a timeout when real concurrency is required.

### One Additional Risk to Test

If the refresher fetches v18, pauses before `cache.put`, and another writer commits v19 and invalidates, the v18 refresher **must not overwrite v19**. Clock control **is not enough**; you also need event-order control and a version/CAS guard.

## 16. Stale-If-Error: Advance the Clock During the Error Wait

With SIE, a snapshot can be valid **before calling the source** yet expire **while waiting for the timeout**.

```text
10:04:59.900  Reader has v17, hard=10:05:00.
10:04:59.910  Reader attempts source load.
10:05:00.010  Source returns timeout.
10:05:00.011  If TTL was checked only before calling source:
              incorrectly falls back to v17.
10:05:00.011  Correct: recheck Clock => REJECT.
```

The test does not need to wait a real 100 ms. A fake source can advance `ManualClock` inside the method:

```java
final class TimeoutAfterDeadlineSource {
    private final ManualClock clock;

    TimeoutAfterDeadlineSource(ManualClock clock) {
        this.clock = clock;
    }

    ProductSnapshot load(long productId) {
        clock.advance(Duration.ofMillis(200));
        throw new TransientSourceException("Simulated timeout");
    }
}
```

The read coordinator should:

1. Check the candidate and policy before calling the source.
2. Try the source with a bounded deadline/bulkhead.
3. Catch only defined transient errors.
4. **Re-read `clock.instant()` after the source fails.**
5. Serve stale only if `now < min(hardExpiresAt, businessValidUntil)` and version/permissions remain valid.
6. If expired, fail/defer; never extend the old copy's TTL.

Do not catch every exception and return stale: authoritative `NOT_FOUND` or `FORBIDDEN` from the source must be handled as business signals, not transient timeouts.

## 17. Testing Spring Cache With Caffeine and a Fake Ticker

An integration test using the Spring Cache abstraction must exercise calls **through the Spring proxy**. Test configuration idea:

```java
@TestConfiguration
@EnableCaching
class CacheTestConfiguration {
    @Bean
    ManualTicker manualTicker() {
        return new ManualTicker();
    }

    @Bean
    CaffeineCacheManager caffeineCacheManager(ManualTicker ticker) {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "catalog");
        manager.setCaffeine(Caffeine.newBuilder()
            .ticker(ticker)
            .expireAfterWrite(Duration.ofSeconds(5))
            .recordStats());
        return manager;
    }
}
```

Service:

```java
@Service
class CatalogLookup {
    private final CatalogRepository source;

    CatalogLookup(CatalogRepository source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "catalog",
               key = "#tenantId + ':' + #productId")
    public ProductView get(String tenantId, long productId) {
        return source.load(tenantId, productId);
    }
}
```

JUnit scenario with Spring bean `catalogLookup` injected from context and mock/spy `source`:

```java
@Test
void cacheableUsesConfiguredTicker() {
    ProductView first = catalogLookup.get("t9", 42L);
    ProductView second = catalogLookup.get("t9", 42L);
    verify(source, times(1)).load("t9", 42L);

    ticker.advance(Duration.ofSeconds(5));

    ProductView afterTtl = catalogLookup.get("t9", 42L);
    verify(source, times(2)).load("t9", 42L);
}
```

These snippets are **templates to combine with `@SpringBootTest`/`@Import` or the appropriate test slice for your Spring version**, with imports, fields, and fixtures defined by the project. Crucially, the test context's `CacheManager` **must actually use `ManualTicker`**; do not build a separate toy Caffeine cache while the service runs against a `RedisCacheManager` outside test config.

### Spring AOP Pitfalls

- `this.get(...)` (self-invocation) in default proxy mode can bypass `@Cacheable`; tests calling `this` directly do not verify production caching.
- `@Cacheable(sync = true)` depends on the `Cache` implementation's ability to synchronize loads per key; it does not create a cluster-wide distributed lock.
- With multiple `CacheManager` beans, explicitly select the one used by the service so tests do not accidentally pick another `@Primary` bean.
- With `@Transactional` and `@CacheEvict`, advice ordering and post-commit semantics require dedicated tests; a fake ticker does not make Redis and DB commit atomically.
- A `@Cacheable` hit can skip the method body: mandatory authorization must not reside solely inside that body.

## 18. Redis TTL Is Managed by the Redis Server, Not the Java Clock

Redis supports `SET key value EX seconds`, `PX milliseconds`, `EXPIRE`, `PEXPIRE`, and reading TTL via `TTL`/`PTTL` (depending on commands and version).

Illustrative example in a Redis test namespace:

```redis
SET test:ttl:42 "v17" PX 5000
PTTL test:ttl:42
```

`PTTL` behavior:

| Result | Meaning |
| --- | --- |
| Positive integer | Remaining time in milliseconds as of server response |
| `-1` | Key exists without expiration |
| `-2` | Key does not exist (expired or never existed) |
| `0` | May be right at the expiry instant; avoid asserting exact millisecond values in end-to-end tests |

**`ManualClock.advance(5s)` in the application does not expire a Redis key with `PX 5000`.** Redis uses server-side time and expiration mechanisms; actual TTL depends on the server clock, scheduling, network latency, and replication/failover.

### Redis Protocol Unit Tests vs Real-Time Integration Tests

- **Unit test:** fake `RedisCachePort` returns expected states, using `ManualClock` to test business hard deadlines; no real Redis needed.
- **Redis integration test:** start a version-matched Redis test server/container, use a short TTL with enough headroom, measure `PTTL` within tolerance, and verify state—do not put `sleep(5001)` into hundreds of unit tests.
- **Race/failover test:** use fault injection and inspect `sourceVersion`/guards; never rely on `Thread.sleep` alone to schedule events.

If a test requires a real Redis key to fully expire, wait using **bounded polling on server time** and recognize it as a real-time integration test, not a deterministic virtual-time test.

## 19. Writing PTTL Assertions With Tolerance

A test talking to real Redis can:

1. `SET test:ttl:42 v17 PX 5000`.
2. Call `PTTL test:ttl:42` right after `SET` returns.
3. Assert `0 < remainingMillis <= 5000` in an environment without severe delays; raise the TTL or omit the lower bound if network/CI delays could exceed 5 seconds.
4. Verify the proper key namespace/credentials; never touch production.
5. Once TTL passes, assert `GET == null` or `PTTL == -2` via bounded polling.

**Never assert `PTTL == 5000`:** time always elapses between `SET` and `PTTL`, even when both commands come from the same process. Measure or estimate elapsed time across both ends if tight bounds are needed.

### Check Semantics on Value Updates

Redis has important differences to verify against the actual operations used:

- Plain `SET key value` can **remove the previous expiration** unless configured to preserve TTL.
- `SET ... KEEPTTL` preserves TTL on supporting commands/server versions.
- `EXPIRE`/`PEXPIRE` resets the expiration when invoked.
- `PERSIST` removes expiration.
- Update operations may preserve or clear TTL depending on Redis semantics/version; do not assume every mutation resets TTL.
- `PTTL -1` is a **red flag** when a key ought to expire; metrics/tests must catch it.

In Spring Data Redis, verify TTL after `put` and `putIfAbsent` against the actual `RedisCacheManager`/`RedisCacheWriter` implementation rather than assuming from annotations.

## 20. Multi-Tier Caffeine + Redis: Do Not Reconstruct Expiry

Scenario:

```text
Source snapshot:
  loadedAt 10:00
  hardExpiresAt 10:05

Redis L2:
  GET at 10:04; snapshot is already 4 minutes old.

Caffeine L1:
  If put with expireAfterWrite=5 minutes,
  physical key could survive until 10:09.

Application:
  MUST reject at 10:05 based on snapshot.hardExpiresAt.
```

Tests should control two mechanisms independently:

- `ManualClock` to 10:05 to check domain eligibility.
- `ManualTicker` to 1 minute to check L1 retention since the Redis copy.

If L1 still physically holds the value while policy rejects it, that can be **correct**. Never "fix" a test by resetting `hardExpiresAt` at L1 put time.

### If You Want Physical TTL to Equal Remaining Lifetime

You can compute `remaining = max(0, hardExpiresAt - now)` to choose physical retention on put, using variable/per-entry expiration if the cache implementation supports it. However:

- With fixed Caffeine `expireAfterWrite`, a shared cache does not automatically give each key a different expiry.
- When `Clock` and `Ticker` come from different sources, account for precision and drift.
- Expiry checks on `get` must still enforce the business deadline when correctness matters.
- Redis `PEXPIRE` by remaining TTL does not replace an authoritative server-side clock for absolute-validity quotes.
- If `remaining <= 0`, do not put or serve the value.

Unit tests need both cases: values loaded fresh and values loaded from L2 right before expiration.

## 21. Negative Caching Must Be Tested Separately

A negative entry such as `NOT_FOUND` can have a shorter TTL than positive values:

```text
Positive product TTL = 5 minutes
Negative NOT_FOUND TTL = 10 seconds
```

A deterministic test:

```text
T=0    GET unknown id -> source NOT_FOUND, store negative.
T=9s   GET same id -> negative cache hit (if policy permits).
T=10s  Negative TTL expires; source is queried again.
T=11s  Source may return FOUND if item was just created.
```

**Never use an old positive cached value to override an authoritative `NOT_FOUND`.** Tests must represent explicit source outcome types (`Found`/`NotFound`/`TransientFailure`) rather than catching all exceptions and falling back to stale. For permission denial/revocation, do not casually replace immediate permission checks with a negative TTL.

If negative entries lack a positive payload, byte hit-ratio metrics should separate negative entries rather than assigning arbitrary sizes to flatter ratios.

## 22. TTL Jitter Requires Controllable Randomness

TTL jitter prevents thousands of hot keys from expiring together:

```text
Base TTL = 60 seconds
Random jitter = 0..10 seconds
Effective TTL = 60..70 seconds
```

If code calls `ThreadLocalRandom` directly, tests cannot predict exact expiry. Extract randomness into an injected interface/supplier:

```java
public interface JitterSeconds {
    long next();
}

public final class TtlJitter {
    private final JitterSeconds jitter;

    public TtlJitter(JitterSeconds jitter) {
        this.jitter = jitter;
    }

    public Duration compute() {
        long addition = jitter.next();
        if (addition < 0 || addition > 10) {
            throw new IllegalArgumentException("invalid jitter");
        }
        return Duration.ofSeconds(60 + addition);
    }
}
```

In tests:

```java
TtlJitter ttl = new TtlJitter(() -> 7L);
assertEquals(Duration.ofSeconds(67), ttl.compute());
```

**Design caveat:** if the domain hard deadline is 60 seconds, do not add positive jitter that lets a value be served past 60 seconds. Under a fixed hard cap, use jitter for **earlier soft refreshes** or subtract/cap TTL so it never exceeds the permitted window.

## 23. Testing Stale Refills: Valid TTL Can Still Have Wrong Version

TTL tests alone cannot prevent a reader that began loading old data before a writer committed from writing to cache **after the writer already invalidated**:

```mermaid
sequenceDiagram
    participant R as Old reader
    participant DB as Source
    participant W as Writer
    participant C as Cache / Version gate
    R->>C: GET key MISS
    C-->>R: MISS
    R->>DB: Load snapshot v17
    DB-->>R: v17
    Note over R: Pause before PUT
    W->>DB: COMMIT v18
    W->>C: Advance floor v18 and invalidate
    R->>C: Attempt late PUT v17
    C-->>R: REJECT, candidate below floor
```

If the writer only runs `DEL key`, an old loader can still `SET v17` into the empty key after `DEL`. You need a **version floor/tombstone** independent of the payload or an appropriate generation. A controllable clock picks the instant, whereas **commit/put ordering** must be controlled separately.

### Local Model for One Key in One JVM

```java
public record CacheState(
    long minimumVersion,
    ProductSnapshot value
) {}

public final class LocalVersionGate {
    private final AtomicReference<CacheState> state =
        new AtomicReference<>(new CacheState(0L, null));

    public void onCommit(long version) {
        state.updateAndGet(old -> {
            long floor = Math.max(old.minimumVersion(), version);
            ProductSnapshot kept = old.value();
            if (kept != null && kept.sourceVersion() < floor) {
                kept = null;
            }
            return new CacheState(floor, kept);
        });
    }

    public boolean tryStore(ProductSnapshot candidate) {
        CacheState after = state.updateAndGet(old -> {
            if (candidate.sourceVersion() < old.minimumVersion()) {
                return old;
            }
            if (old.value() != null
                    && old.value().sourceVersion()
                      > candidate.sourceVersion()) {
                return old;
            }
            return new CacheState(old.minimumVersion(), candidate);
        });
        return after.value() == candidate;
    }

    public CacheState snapshot() {
        return state.get();
    }
}
```

This is a **single-key, single-process** model using `AtomicReference` from `java.util.concurrent.atomic`. In multi-instance Redis, enforce the guard atomically at the sink or via an equivalent protocol; a local atomic check does not stop another JVM from writing v17. In Redis Cluster, multi-key Lua/CAS requires compatible hash slots and consideration of floor replication/failover.

Deterministic test:

```java
@Test
void staleLoaderCannotRefillAfterCommit() {
    LocalVersionGate gate = new LocalVersionGate();
    Instant t0 = Instant.parse("2026-12-05T10:00:00Z");
    ProductSnapshot stale = new ProductSnapshot(
        "t9", 42L, 17L, "Desk v17",
        t0, t0.plusSeconds(60),
        t0.plusSeconds(300), t0.plusSeconds(300));

    // Reader already fetched candidate v17 but has not put yet.
    gate.onCommit(18L);
    assertFalse(gate.tryStore(stale));
    assertEquals(18L, gate.snapshot().minimumVersion());
    assertNull(gate.snapshot().value());

    // Older event arriving later does not lower the floor.
    gate.onCommit(17L);
    assertEquals(18L, gate.snapshot().minimumVersion());
}
```

`after.value() == candidate` in this model only distinguishes the specific object attempted; production should determine outcomes by version/payload or CAS result rather than reference identity as an invariant proof.

## 24. Use Latches to Order Threads, Never Sleep

When real multi-threading is needed, combine `CountDownLatch` and `Future`:

```java
CountDownLatch sourceRead = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

Future<?> reader = pool.submit(() -> {
    ProductSnapshot candidate = source.load("p:42");
    sourceRead.countDown();
    if (!allowPut.await(2, TimeUnit.SECONDS)) {
        throw new AssertionError("Timed out at test barrier");
    }
    versionGate.tryStore(candidate);
    return null;
});

assertTrue(sourceRead.await(2, TimeUnit.SECONDS));
writer.commitAndAdvanceFloor(18L);
allowPut.countDown();
reader.get(2, TimeUnit.SECONDS);
assertFalse(cacheMayServeVersion(17L));
```

`pool`, `source`, `writer`, `versionGate`, and `cacheMayServeVersion` are test fixtures to implement. **The 2-second timeouts are purely anti-hang guards**, not TTL simulations or business clock changes. Barriers guarantee reproducible event ordering instead of hoping `sleep(100)` lands at the right moment.

With 100 concurrent requests for one hot key, put a barrier before the load and count actual `originLoadCount`. A cache with single-flight may log many lookup misses while calling the source only once per key/JVM; `@Cacheable(sync=true)` does not automatically create cluster-wide single-flight across Redis.

## 25. Retry/Backoff Needs a Virtual Scheduler, Not Just a Clock

Suppose a transient source failure retries at 100, 200, and 400 ms. Calling `Thread.sleep(700)` slows CI and cannot verify exact retry firing times.

Design an injectable scheduler:

```java
public interface TaskSchedulerPort {
    void schedule(Duration delay, Runnable action);
}
```

In production, the adapter wraps `ScheduledExecutorService` or a reactive scheduler. Tests use a fake scheduler storing tasks with `dueNanos`, advancing virtual time, and executing only tasks that have come due.

```text
T=0 ms    Initial load fails, schedules retry +100ms.
T=99 ms   No retry yet.
T=100 ms  Retry 1 fails, schedules retry +200ms.
T=299 ms  No retry 2 yet.
T=300 ms  Retry 2 succeeds.
T>300 ms  No remaining scheduled retries.
```

A `ManualClock` does not cause `ScheduledExecutorService` to run delayed tasks. With Project Reactor, Reactor Test's virtual time requires pipelines wired to a controllable scheduler; never assume all libraries share the same clock.

Tests must assert **retry budget**, **overall request deadline**, **source bulkhead**, and **rechecking hard TTL after timeout**. Never let retries stretch past a stale snapshot's expiry and still serve that snapshot.

## 26. Clock Skew, Jumps, and Unit Conversion

A controllable clock also tests abnormal time conditions:

| Scenario | Risk | Testing |
| --- | --- | --- |
| JVM wall-clock jumps backward | TTL computed as `Instant.now-lastWritten` gets extended | Use monotonic `Ticker` for elapsed TTL |
| JVM wall-clock jumps forward | Business validity appears expired early | Test drift policy/clock synchronization |
| A is 2s ahead of B | Two JVMs disagree on staleness | Define drift budget; route to authority when required |
| Nanosecond timestamp → Redis ms | Rounding up can extend past hard limit | Test boundaries and conservative rounding |
| UTC ↔ local timezone/DST | Wrong `validUntil` comparisons | Store/compare `Instant` at boundaries |
| Replica failover rolls back version | Clock is right yet `sourceVersion` is old | Test version guards and reconciliation |

### Converting Duration to Redis PX

`Duration.toMillis()` truncates sub-millisecond remainders. If `500_000 ns` remain before a hard deadline, converting yields `0 ms`: decide **not to put/serve or expire immediately**, rather than rounding up to 1 ms and exceeding the hard deadline.

Test `1 ns`, `999,999 ns`, `1 ms`, `999 ms`, `1 s`, zero, negative, and overflow. `Ticker.read()` is elapsed nanoseconds, **not Unix epoch milliseconds**.

If a deadline carries legal, payment, or authorization weight, a single JVM clock is not the transaction authority; the source owner must validate per contract.

## 27. Test Pyramid: Each Tier Proves a Distinct Guarantee

| Tier | Time source | What it proves |
| --- | --- | --- |
| Unit business | `Clock.fixed`/`ManualClock` | `soft`/`hard`/`validUntil`/`minVersion` and tenant |
| Unit Caffeine | `ManualTicker` | `expireAfterWrite`/`Access`, physical expiry |
| Component Spring | Test context + fake ticker | `@Cacheable` through proxy and right cache manager |
| Component refresh | `ManualExecutor`/virtual scheduler | SWR/SIE, backoff, and coalescing |
| Integration Redis | Real Redis server clock | `SET PX`, `PTTL`, `-1`/`-2`, TTL overwrite |
| Integration DB/events | Controlled commits/barriers | Post-commit invalidation, stale refill |
| Chaos/soak | Fault injection and real clocks | Failover, long outage, degraded SLO |

**Do not use a Redis integration test to assert a 1-nanosecond boundary.** Use virtual-time unit tests for exact boundary conditions; use Redis integration to verify real protocol behavior and reasonable TTL ranges.

### Conditions Spring Tests Must Satisfy

- The `Clock` bean uses the exact fake instance controlled by the test.
- `CaffeineCacheManager` is genuinely configured with `ManualTicker`.
- Tests call the service via the Spring proxy—no self-invocation bypassing `@Cacheable`.
- Cache instances and tickers are not shared without reset across parallel tests.
- Redis test namespaces are completely isolated from production; never mutate a shared Redis clock.
- `@TransactionalEventListener(AFTER_COMMIT)` tests perform a **real commit** when testing commit behavior; test-level auto-rollback prevents the callback from firing.
- To verify Caffeine maintenance listeners, invoke `cleanUp()` and control the executor/callback instead of inferring from `estimatedSize()`.

## 28. Mandatory TTL Test Scenario Matrix

| Case | Event | Pass condition |
| --- | --- | --- |
| Fresh just before soft | `softAt - 1ns` | No unnecessary refresh |
| Exactly soft | `softAt` | Transitions to soft-stale/refresh eligible |
| Before hard | `hardAt - 1ns` | Servable if domain permits |
| Exactly hard | `hardAt` | Not served |
| Exactly business validity | `validUntil` | Not served even if physical TTL remains |
| ExpireAfterWrite | `ticker = TTL` | `getIfPresent` returns nothing |
| ExpireAfterAccess | Read at `TTL-1` | Extends idle TTL, never extends business deadline |
| Refresh pending | Async task not yet run | Correct old/new behavior |
| Refresh fails | Transient source timeout | SIE only if still within eligible stale window |
| Timeout crosses hard | Error occurs after hard | Recheck TTL before fallback |
| NOT_FOUND | Source deletes resource | Does not resurrect cached positive |
| Version floor | Candidate v17, required v18 | Never return v17 |
| Cross tenant | t9 value, t10 request | No data leak |
| Stale refill | Writer v18, loader v17 late PUT | Guard rejects |
| Out-of-order events | Event v19 then v18 | Floor never decreases |
| Redis rehydration | L2 v17 near hard | L1 does not reset source deadline |
| Redis PTTL -1 | Key expected to have expiry | Catches config/update dropping TTL |
| Redis PTTL -2 | Key does not exist | Never treated as size=0 value |
| Negative TTL | NOT_FOUND then resource created | Re-queries source after expiry |
| Clock drift | Two JVMs skewed | Behavior matches drift policy |
| Jitter injected | Fake random 7s | Effective TTL matches configuration |
| Stampede | 100 concurrent misses | Source loads bounded |
| Long outage | Source down past hard deadline | Stale serving stops |
| Cache recovery | Source has new v18 | Does not hold v17 indefinitely |
| Capacity eviction | Value evicted before TTL | Miss classified as eviction |

Do not assert only `cache.estimatedSize() == 0` or "HTTP 200": assert **returned value/version**, source call counts, expiry timestamps, tenant/permission correctness, and business invariants.

## 29. Observability: TTL Tests Should Protect Operational Metrics

| Metric | Purpose |
| --- | --- |
| `cache_valid_hit_total` | Lookups passing freshness/tenant/version |
| `cache_physical_expired_total` | Lookups encountering physical TTL expiration |
| `cache_soft_stale_served_total` | SWR serving stale |
| `cache_stale_if_error_served_total` | SIE used during source error |
| `cache_hard_deadline_rejected_total` | Entries past hard deadline rejected |
| `cache_business_expired_rejected_total` | `validUntil` ended before physical TTL |
| `cache_version_rejected_total` | Below `minimumSourceVersion` |
| `cache_loader_started_total` | Actual source load count |
| `cache_loader_coalesced_total` | Duplicate refreshes coalesced |
| `cache_refresh_failure_total` | Background reload failures |
| `cache_stale_refill_rejected_total` | Old loader blocked after commit |
| `redis_pttl_no_expiry_total` | Keys missing TTL unintentionally |
| `source_qps` / `source_latency_p99` | How TTL/load affects the source |
| `api_p95_p99_latency` | Whether users actually benefit |

Metric names are **suggestions**, not all built-in across Caffeine/Micrometer/Redis. Eviction listeners can run after logical expiry due to lazy maintenance, so never use listener counts as an oracle for servability at the exact nanosecond boundary.

Avoid raw keys, tenant/customer IDs, or tokens in unbounded metric labels; use cardinality-controlled namespace, tier, reason, and endpoint class.

## 30. Hands-On Exercise: Three-Tier TTL and a Late Write

A Catalog system runs **8 Spring Boot instances**, per-JVM Caffeine L1, shared Redis L2, and PostgreSQL as the source of truth. All `Product` snapshots carry `sourceVersion` and metadata defined by the Catalog owner.

```text
T0 = 2026-12-05T10:00:00Z

Product 42 of tenant t9:
  sourceVersion      = 17
  loadedAt           = T0
  softRefreshAt      = T0 + 60s
  hardExpiresAt      = T0 + 300s
  businessValidUntil = T0 + 240s

Caffeine L1:
  expireAfterWrite = 7 minutes from put

Redis L2:
  SET ... PX 420000 (7 minutes physical)

Public catalog:
  May use soft-stale/SIE if authorized and before deadline.

Checkout:
  Must not rely on cached stock/price hints to decide transactions.
```

**Timeline:**

1. `T+59.999s`: request reads Product 42.
2. `T+60.000s`: 100 concurrent requests read key; source is healthy.
3. `T+120s`: source times out; Caffeine A still holds snapshot v17.
4. `T+239.999s`: Redis returns v17 to newly restarted JVM B.
5. `T+240.000s`: business validity expires.
6. `T+241s`: source continues failing.
7. `T+250s`: writer commits Product v18; invalidation event reaches cache.
8. A loader read v17 before commit, paused, and now attempts PUT.
9. `T+300s`: hard deadline of v17 ends.
10. `T+420s`: 7-minute retention of an entry put at T0 may expire.
11. A request requires `minimumSourceVersion=18` while a Redis replica still holds v17.
12. Redis failover occurs while the version marker may not have replicated.

**Tasks:**

1. Write `ProductFreshness.canServe` checking tenant, `sourceVersion`, hard deadline, and business validity.
2. Use `ManualClock` to assert `T+239.999s` is still valid and `T+240.000s` must be rejected.
3. Use `ManualTicker` to verify `expireAfterWrite` at exactly 7 minutes from `put`; no `sleep(420000)`.
4. Explain why B loading L2 v17 into L1 at `T+239.999s` **must not reset** `hardExpiresAt`.
5. For 100 requests at the soft deadline, use an executor/latch to prove per-key refresh is coalesced/bounded.
6. Hold the refresh task unexecuted, inspecting responses before and after running the task.
7. When the source times out at `T+241s`, what must SIE do with cached v17?
8. Write a test where writer commits v18 after reader loaded v17; how do version floor/generation block late PUT v17?
9. Deliver event v18 before v17; may the floor decrease?
10. Test `PTTL` on real Redis: why does Java `ManualClock.advance` not alter `PX`?
11. Test Redis `SET` without TTL on a key that already had `PX`: what to assert about `PTTL=-1`?
12. If App B lags 3 seconds behind A, which invariant is threatened, and when must the source be queried?
13. Write a Spring component test invoking a `@Cacheable` bean via proxy using `CaffeineCacheManager`'s `ManualTicker`.
14. Test a 10-second negative cache TTL when a new item is published.
15. Explain why Catalog GET may serve stale while Checkout must not confirm a purchase from cached stock.
16. Propose which CI tests belong in virtual-time unit tests vs real-clock Redis integration tests.
17. Propose a dashboard covering valid hits, hard rejects, source load counts, Redis TTL anomalies, and API p99.

### Reference Answers

| Scenario | Expectation |
| --- | --- |
| `T+59.999s` | Still fresh if version/tenant/permissions valid |
| `T+60.000s` | At soft deadline; SWR and coalesced refresh allowed |
| `T+239.999s` | Before business validity; Catalog may serve valid stale |
| `T+240.000s` | `now == businessValidUntil`, **must not serve v17** |
| `T+241s` | Source timeout does not extend expired data |
| `T+250s` | Writer v18 raises version floor; v17 loader rejected |
| `T+300s` | Hard deadline also expired; must not serve |
| `T+420s` | Physical expiration if put at T0 and never rewritten |
| Replica v17 below required v18 | Wait/read sufficiently fresh source or fail/defer; never downgrade version |
| Checkout | Authority verifies price, permissions, and stock; never trust cached hint TTL |

With Redis, `PX 420000` starts counting **when `SET` executes on the Redis server**, not necessarily at T0 when the source loaded. If tests tie business expiry to T0, compare `businessValidUntil`/`hardExpiresAt` in the application rather than treating the Redis PUT timestamp as truth.

## 31. Checklist for Reliable TTL Testing

- [ ] Distinguish soft refresh, hard business deadline, physical retention, and time-to-idle.
- [ ] Define whether exact boundary equality is invalid or valid per contract.
- [ ] Business code receives an injectable `Clock` instead of hardcoding `Instant.now()`.
- [ ] Caffeine instances under test receive `ManualTicker` via builder.
- [ ] Unit tests check `deadline - 1ns`, `deadline`, and `deadline + 1ns`.
- [ ] Never use `Thread.sleep` to prove exact TTL timing.
- [ ] Use latches/Futures with timeouts for concurrency coordination, not as TTL clocks.
- [ ] Async refresh and retry/backoff use controllable manual executors/virtual schedulers.
- [ ] Test `expireAfterWrite`, `expireAfterAccess`, and `refreshAfterWrite` with proper semantics.
- [ ] Never equate physical entry presence with permission to serve.
- [ ] Test soft-stale/SIE and verify stale data is never served past hard/business deadlines.
- [ ] When a source times out past the deadline, policy **rechecks current time** before fallback.
- [ ] Source `NOT_FOUND` and `FORBIDDEN` are classified differently from transient failures.
- [ ] Test `sourceVersion`/`requiredVersion` and reject v17 snapshots when v18 is required.
- [ ] Test that tenant and authorization scope are never bypassed on cache hits.
- [ ] Test old reader loads, writer commits newer, and reader attempts late PUT.
- [ ] Version floors are never lowered by late/duplicate events or cache deletion.
- [ ] L1 receiving an L2 snapshot never resets `loadedAt`/`hardExpiresAt`.
- [ ] Spring tests invoke `@Cacheable` via proxy against the ticker-injected `CacheManager`.
- [ ] Spring `AFTER_COMMIT` tests execute real commits when needed rather than rolling back the whole test.
- [ ] Redis tests use real server time, `PTTL` bounds, and `-1`/`-2`, not Java fake `Clock`.
- [ ] Verify whether `SET` overwrites preserve or clear TTL in real workflows.
- [ ] Test `Duration` ns→ms conversion never rounds up past hard caps.
- [ ] Clock skew, timezone, DST, and wall-clock jumps have clear policies and tests.
- [ ] TTL jitter uses injectable randomness and never exceeds hard business caps.
- [ ] Hot-key refreshes are single-flight/bounded; count actual source calls.
- [ ] Fake clocks/tickers do not create order dependencies between parallel tests.
- [ ] Redis outages/failovers never lower `requiredVersion` or open stale serving improperly.
- [ ] Track valid hits, TTL rejects, stale serves, loader calls, evictions, and source p99 metrics.
- [ ] Unit suite stays fast; only integration/chaos tests needing real time wait on wall-clock time.

## Conclusion

**Testing TTL with a controllable clock verifies exact expiration conditions without waiting in real time.** In `DATA_CACHING`, use `java.time.Clock` for absolute deadlines and `Caffeine Ticker` for elapsed time; use controllable executors/schedulers to test refresh, retries, and races. Check **just before, right at, and just after** soft/hard deadlines, alongside tenant, `sourceVersion`, stale-if-error, and invalidation. **Java fake `Clock` does not control Redis server TTL**: write dedicated `PTTL` integration tests with tolerances. Finally, a physically present cache value does not mean it is permitted to be served; permissions, business deadlines, and authoritative source invariants always take precedence over a cache HIT.
