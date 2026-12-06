# Time-Based Testing with Ticker Instead of Real Waiting

> **Chapter:** Caffeine  
> **Module:** `DATA_CACHING`

## 1. Why Testing TTL with `Thread.sleep` Is Usually a Bad Idea

Suppose an application uses **Caffeine** to cache product details inside the JVM:

```java
Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();
```

You want to verify that `P42` is returned before 5 minutes elapse and stops being returned after expiry. An intuitive approach looks like:

```java
cache.put("P42", product);
Thread.sleep(Duration.ofMinutes(5).toMillis());
assertNull(cache.getIfPresent("P42"));
```

This test has several flaws:

- **Very slow:** every TTL test waits real seconds or minutes. Dozens of cases slow CI down and hurt maintainability.
- **Easily flaky:** OS scheduling, GC, CPU contention, and assertion timing can drift away from expected thresholds.
- **Hard to test boundaries:** testing 4m 59s, exact 5m, and 5m + 1 ns is practically impossible with normal `sleep`.
- **Poor isolation:** the test depends on wall clocks and thread scheduling rather than expiration rules.
- **Hard to simulate long sequences:** "after two hours of intermittent accesses" should never take two real hours to run.

Caffeine lets you configure an abstract time source called **`Ticker`** to measure entry age. Swapping the system clock for a test-controlled ticker lets you **advance simulated time by minutes in a single line**, with zero real-world waiting.

In the **DATA_CACHING** module, we study cache keys, TTLs, eviction, invalidation, cache stampede defense, and distributed caching—practicing **Caffeine, Redis, and Spring Cache** to lower latency and source load while preserving correctness, freshness, and capacity. Ticker-based tests verify **local Caffeine timing semantics**, though they do not test Redis server clocks or multi-JVM consistency protocols.

### Learning Objectives

After this lesson, you can:

1. Explain `Ticker.read()` and the difference between **monotonic elapsed duration** and **wall-clock time**.
2. Write a thread-safe `ManualTicker` using `AtomicLong`, wired via `Caffeine.ticker(...)`.
3. Test `expireAfterWrite`, `expireAfterAccess`, and their combined interaction without `sleep`.
4. Distinguish **logically expired entries** from **physically reclaimed entries**, using `cleanUp()` properly.
5. Test loaders after expiration, TTL resets on `put`, negative entries, and per-entry expiry.
6. Understand how to test `refreshAfterWrite` without assuming refreshes finish the instant the ticker advances.
7. Inject a test ticker into Caffeine behind Spring Cache while avoiding proxy/local scope pitfalls.
8. Recognize the limits of fake time when testing concurrency, async execution, Redis, and data correctness.

## 2. What Is `Ticker`?

`Ticker` is a Caffeine interface supplying time readings for **elapsed-duration** policies:

```java
import com.github.benmanes.caffeine.cache.Ticker;

// Conceptual interface shape:
public interface Ticker {
    long read(); // time reading in nanoseconds
}
```

This illustrates the signature, **not an invitation to redeclare Caffeine's interface**. In real code, use `com.github.benmanes.caffeine.cache.Ticker` from the library.

Key characteristics:

- Units are **nanoseconds** on a relative time scale.
- Tickers typically wrap monotonic clocks to **compare elapsed intervals**, not report calendar date/time.
- Caffeine samples `read()` as needed to evaluate entry age; it does not invoke a callback every nanosecond.
- In production, leave the default system ticker enabled.
- In tests, inject a controllable ticker to simulate elapsed time **without real waiting**.

### 2.1. Distinguishing Ticker, Clock, and Scheduler

| Component | Used for | Do NOT confuse with |
| --- | --- | --- |
| Caffeine `Ticker` | Measuring elapsed durations for expiry/refresh policies | `Instant.now()`, calendar dates, or timezones |
| `java.time.Clock` | Obtaining dates/times, `Instant`, business timestamps | Caffeine's default internal ticker |
| `System.nanoTime()` | Relative time origin for elapsed-time math | Unix timestamps or absolute wall-clock instants |
| `Thread.sleep` | Real thread suspension | Deterministic TTL control |
| `ScheduledExecutorService` | Scheduling task execution | Ticker's internal time progression |
| Caffeine `Scheduler` | Assisting scheduled maintenance if configured | Assuming `ticker.advance` forces every task to run immediately |

**Ticker is not a calendar clock.** Never use `read()` to generate HTTP `Date` headers, compute contract expiration dates, or compare database timestamps. For calendar rules like "until 00:00 in timezone X", inject a `Clock` and test separately.

### 2.2. Diagram: Replacing Real Time with Fake Time

```mermaid
flowchart LR
    A[Test creates cache] --> B[Caffeine builder takes ManualTicker]
    B --> C[Put entry P42]
    C --> D[Advance ticker +4 minutes]
    D --> E[Assert still hits]
    E --> F[Advance ticker +2 minutes]
    F --> G[Assert logical miss]
    G --> H[No real sleep needed]
```

The test never shifts the OS system clock forward by 6 minutes; it merely alters the readings returned to **that specific cache instance**.

## 3. Writing a Small, Clear, Test-Safe `ManualTicker`

If your project avoids extra test dependencies, add a compact helper in your **test source set**:

```java
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

public final class ManualTicker implements Ticker {
    private final AtomicLong nanoseconds = new AtomicLong();

    @Override
    public long read() {
        return nanoseconds.get();
    }

    public void advance(Duration duration) {
        Objects.requireNonNull(duration, "duration");
        if (duration.isNegative()) {
            throw new IllegalArgumentException("Ticker must not go backwards");
        }
        long delta = duration.toNanos();
        nanoseconds.updateAndGet(current -> Math.addExact(current, delta));
    }
}
```

**Why does this fit tests well?**

1. `read()` returns a `long` in nanoseconds.
2. `advance` adds `Duration` deltas without sleeping.
3. `AtomicLong` prevents data races when multi-threaded tests read/advance time.
4. Rejecting negative advances preserves monotonic elapsed-time assumptions.
5. `Math.addExact` fails loudly on overflow rather than wrapping silently in test helpers.

### 3.1. Give Every Test Its Own Ticker and Cache

```java
ManualTicker ticker = new ManualTicker();

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();
```

Never share a `static ManualTicker` across a JUnit suite running tests in parallel: Test A advancing time breaks Test B. Instantiate fresh tickers and caches per test, or isolate fixtures cleanly per test lifecycle.

### 3.2. Mind the Nanosecond Scale

`Duration.ofSeconds(2).toNanos()` equals `2_000_000_000L`. Never pass `2` expecting 2 seconds to a nanosecond parameter. Accepting `Duration` prevents seconds/milliseconds/nanoseconds mix-ups.

Starting the ticker at `0` is completely valid for a relative duration clock. Only the **difference between two readings** matters; there is no need to initialize from Unix epoch nanoseconds.

## 4. Testing `expireAfterWrite` Without Real Waiting

`expireAfterWrite(Duration)` invalidates an entry once the duration elapses from its **relevant write/create/replace** event per policy. Normal hit reads **do not extend** write age.

### 4.1. JUnit 5: Before and After Threshold

```java
import static org.junit.jupiter.api.Assertions.*;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class ExpireAfterWriteTest {

    @Test
    void valueExpiresAfterWriteWithoutSleeping() {
        ManualTicker ticker = new ManualTicker();
        Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(ticker)
            .expireAfterWrite(Duration.ofMinutes(5))
            .build();

        cache.put("P42", "version-7");
        assertEquals("version-7", cache.getIfPresent("P42"));

        ticker.advance(Duration.ofMinutes(4));
        ticker.advance(Duration.ofSeconds(59));
        assertEquals("version-7", cache.getIfPresent("P42"));

        ticker.advance(Duration.ofSeconds(2));
        assertNull(cache.getIfPresent("P42"));
    }
}
```

Final fake time is **5 minutes 1 second** after `put`. The first assertions prove the entry survives before TTL; the last proves it stops returning after TTL. It executes instantaneously with **zero `Thread.sleep`**.

### 4.2. Should You Assert Exact Nanosecond Boundaries?

You can write:

```java
ticker.advance(Duration.ofMinutes(5).minusNanos(1));
assertNotNull(cache.getIfPresent("P42"));

ticker.advance(Duration.ofNanos(2));
assertNull(cache.getIfPresent("P42"));
```

This assumes **a fresh test** starting from `put` at time 0. Tight boundary checks help validate exact policy rules; in application tests, stepping **clearly past or before boundaries** avoids brittle coupling to internal provider precision/version details.

**Never append two examples back-to-back on a ticker already advanced past TTL** and expect the second example's pre-TTL assertion to pass. Each example assumes an independent fixture.

### 4.3. Reads Do Not Extend `expireAfterWrite`

```text
t = 0s:    put P42
t = 20s:   get P42 → hit
t = 40s:   get P42 → hit
t = 61s:   get P42 → miss when expireAfterWrite=60s
```

Despite repeated reads at 20s and 40s, expiration still anchors on the write at 0s. If business rules require extending from the last access, use **`expireAfterAccess`**.

## 5. Testing `expireAfterAccess`: Reads Extend Entry Lifetime

`expireAfterAccess(Duration)` retains entries accessed within the window per provider-recognized access operations. Valid `getIfPresent` calls refresh the access timestamp; once idle past the duration, the entry expires.

### 5.1. JUnit 5: Sliding Expiration

```java
@Test
void accessExtendsExpirationWindow() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterAccess(Duration.ofSeconds(10))
        .build();

    cache.put("P42", "v7");

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("v7", cache.getIfPresent("P42")); // accessed at t=9

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("v7", cache.getIfPresent("P42")); // accessed at t=18

    ticker.advance(Duration.ofSeconds(11));
    assertNull(cache.getIfPresent("P42"));         // t=29, 11s idle
}
```

Confusing `expireAfterWrite` with `expireAfterAccess` fails around second 18. Annotating each access timestamp keeps the timeline clear without flaky staggered sleeps.

### 5.2. Testing With Zero Reads

```java
@Test
void valueExpiresWhenNeverAccessed() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterAccess(Duration.ofSeconds(10))
        .build();

    cache.put("P42", "v7");
    ticker.advance(Duration.ofSeconds(11));
    assertNull(cache.getIfPresent("P42"));
}
```

The `getIfPresent` at second 11 **does not resurrect** an already expired entry; it returns a miss. Expiration is not a "read to extend even after death" rule.

### 5.3. Test Business Flow Without Accidental Probe Reads

Never sneak a `getIfPresent` into **test setup assertions** under `expireAfterAccess` "just to verify put worked", as that **resets the access clock**. Write explicit timelines; if you must inspect without touching access times, use setup data or non-mutating metrics rather than assuming every read is side-effect-free on access timers.

## 6. Fresh `put`s, Combined Policies, and Per-Key Time

### 6.1. Rewriting the Same Key Resets `expireAfterWrite`

```java
@Test
void newWriteStartsNewWriteExpirationWindow() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build();

    cache.put("P42", "v7");                     // t=0
    ticker.advance(Duration.ofSeconds(8));
    cache.put("P42", "v8");                     // t=8

    ticker.advance(Duration.ofSeconds(3));      // t=11
    assertEquals("v8", cache.getIfPresent("P42"));

    ticker.advance(Duration.ofSeconds(8));      // t=19
    assertNull(cache.getIfPresent("P42"));      // 11s since putting v8
}
```

**Writing a new value** resets the `expireAfterWrite` clock; a mere **read** does not. This distinction matters when refreshes or invalidations update entries.

### 6.2. Combining `expireAfterWrite` and `expireAfterAccess`

Example:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(60))
    .expireAfterAccess(Duration.ofSeconds(15))
    .build();
```

An entry must satisfy **both constraints**: at most 60 seconds since write and at most 15 seconds since last access. Whichever lapses first causes a miss.

```text
t=0:  put
t=10: get → hit, access window resets to ~t=25
t=26: get → miss (even though <60s since write)
```

Even with reads every 10 seconds extending access expiry continuously, the entry still expires at the **60-second write ceiling**. Test both paths explicitly so wrong policies do not slip by under generic TTL tests.

### 6.3. Do Not Infer P42's Age from P99

Every entry maintains its own write/access timestamps. If `P42` enters at t=0 and `P99` at t=8 under a 10-second TTL, at t=11:

- `P42` has expired.
- `P99` remains valid within TTL.

Test with multiple keys to confirm the implementation does not share a single global timestamp or run faulty bulk expiration sweeps.

## 7. Logical Expiration Differs from Physical Memory Reclamation

A widespread misconception: right after advancing the ticker past TTL, `estimatedSize()` must **immediately** drop to 0.

Not quite. Caffeine **stops returning expired entries on reads** immediately, whereas clearing internal data structures happens lazily during maintenance on cache operations. Thus two distinct questions exist:

1. **Read semantics:** does an expired entry still return as a cache hit?
2. **Memory/maintenance:** has the entry been purged from internal structures and have listeners fired?

### 7.1. Testing the Read-Path Contract

```java
@Test
void expiredValueIsNotReturnedEvenBeforeExplicitCleanup() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(5))
        .build();

    cache.put("P42", "v7");
    ticker.advance(Duration.ofSeconds(6));

    assertNull(cache.getIfPresent("P42"));
}
```

No real-world scheduler wait is needed to verify reads reject expired entries.

### 7.2. Testing Maintenance Explicitly When Needed

```java
@Test
void cleanupRemovesExpiredEntries() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(5))
        .build();

    cache.put("P42", "v7");
    cache.put("P99", "v1");
    ticker.advance(Duration.ofSeconds(6));

    cache.cleanUp(); // force processing of pending maintenance
    assertEquals(0L, cache.estimatedSize());
}
```

`cache.cleanUp()` is great for tests verifying maintenance runs. **Never call `cleanUp()` on every production request** just to force size counts down immediately: it adds overhead and hurts throughput.

### 7.3. Removal Listeners Can Run Asynchronously

If the cache uses a `removalListener` for logging or cleanup, callbacks may run via a configured executor. Advancing `ticker` and asserting the callback already fired is **a bad assumption**; fake time does not drive executor threads.

To test callbacks:

- Configure a controllable test executor and drain queued tasks.
- Trigger maintenance explicitly when needed.
- Synchronize or await a **completion signal with a short timeout**, avoiding long arbitrary sleeps.
- Separate **`EXPIRED`** from **`SIZE`** and other removal causes.

**Never equate `estimatedSize`, removal listener counts, and logical hits/misses at the exact same instant** without controlling/synchronizing maintenance.

## 8. Testing `LoadingCache` Reloading After Expiration

`LoadingCache` pairs lookup with a loader. Once a key expires, the next `get` triggers a reload. Use `Ticker` to prove **exact source call counts** without real-time waiting.

```java
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.atomic.AtomicInteger;

@Test
void expiredEntryIsLoadedAgainOnNextGet() {
    ManualTicker ticker = new ManualTicker();
    AtomicInteger sourceCalls = new AtomicInteger();

    LoadingCache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(10))
        .recordStats()
        .build(key -> "v" + sourceCalls.incrementAndGet());

    assertEquals("v1", cache.get("P42"));
    assertEquals("v1", cache.get("P42"));
    assertEquals(1, sourceCalls.get());

    ticker.advance(Duration.ofSeconds(11));
    assertEquals("v2", cache.get("P42"));
    assertEquals(2, sourceCalls.get());
}
```

This verifies **loader invocations within one instance**. If `repository` retries or fans out, one loader call may emit multiple SQL/API calls. Across four JVMs, four independent local loaders can still fire when the key expires.

### 8.1. Why Not Use `getIfPresent` to Test Auto-Loading?

`getIfPresent("P42")` inspects the cache **without triggering `LoadingCache`'s loader**. To test "after expiration, an API read reloads", invoke `get` on the read-through path. Using `getIfPresent` proves the miss, not the reload behavior.

### 8.2. Testing Source Errors Without Sleeping

Loaders can throw or time out. You need no real TTL wait to simulate the cycle:

```text
t=0: cache.get(P42) → loader returns v1
fake t=11s: entry expires
cache.get(P42) → loader throws error
→ assert caller receives error or fallback per contract
→ assert timeout error is never cached as NOT_FOUND
```

Caffeine does not decide "when the DB fails, how long is serving stale allowed?". That is a **business policy** requiring hard freshness limits and dedicated tests.

## 9. Testing `refreshAfterWrite`: Advancing Ticker Does Not Mean Refresh Finished

`refreshAfterWrite(Duration)` differs from `expireAfterWrite`:

- **Expire:** entry stops counting as a valid hit past age; next read loads fresh.
- **Refresh:** an entry past age becomes **refresh-eligible**, typically triggered by a read in `LoadingCache`; the stale copy can keep serving while the reload executes.
- Advancing fake time **changes only perceived age**; it does not force executor threads to run, network I/O to complete, or new values to publish.

### 9.1. Timeline to Test

```text
t=0:    load P42 → v7
t=29s:  get P42 → v7, below 30s refresh age
t=31s:  get P42 → may return v7 and trigger refresh
t=31s+: refresh loader finishes → v8
subsequent get → v8
```

With asynchronous refreshes, assertions right after advancing the ticker must match the **serve-stale-while-refreshing contract**, never demanding v8 before the executor has even run.

### 9.2. Controlling the Executor in Tests Instead of Sleeping

A simple queued test executor:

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

    void runAll() {
        Runnable task;
        while ((task = tasks.poll()) != null) {
            task.run();
        }
    }
}
```

Used in a **single-threaded** test (do not treat `ArrayDeque` as thread-safe):

```java
@Test
void refreshHappensOnlyAfterExecutorRuns() {
    ManualTicker ticker = new ManualTicker();
    ManualExecutor executor = new ManualExecutor();
    AtomicInteger versions = new AtomicInteger();

    LoadingCache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .executor(executor)
        .refreshAfterWrite(Duration.ofSeconds(30))
        .build(key -> "v" + versions.incrementAndGet());

    assertEquals("v1", cache.get("P42"));
    ticker.advance(Duration.ofSeconds(31));

    // Read makes entry eligible for refresh.
    String current = cache.get("P42");
    assertEquals("v1", current);

    // Drain queued refresh/maintenance tasks.
    executor.runAll();
    assertEquals("v2", cache.get("P42"));
}
```

This illustrates **controlling both ticker and executor** to test a synchronous-loader Caffeine cache refreshing via the supplied executor. Under other provider versions or loaders returning `CompletableFuture`, await the actual **completion signal/future** and verify final state rather than assuming one `runAll()` drains tasks scheduled elsewhere.

### 9.3. Refreshes Need Separate Version/Consistency Guards

A refresh can fetch stale data (v7) from a lagging replica after the DB committed v8. `Ticker` simulates **when refresh can start**, not **whether refreshed values beat source commits**. Applications still need `sourceVersion`, invalidations, generations, or conditional publishes per contract.

## 10. Per-Entry Expiration: Distinct TTLs for Positive and Negative Entries

Not every entry should live for the same duration. Example:

- Existing product: 5-minute TTL.
- ID confirmed absent by DB: 15-second negative-cache TTL, since it might soon be created.

Caffeine supports **`Expiry<K,V>`** for per-entry durations. Example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import java.time.Duration;
import java.util.Optional;

Expiry<String, Optional<String>> expiry = new Expiry<>() {
    @Override
    public long expireAfterCreate(
            String key, Optional<String> value, long currentTime) {
        return value.isPresent()
            ? Duration.ofMinutes(5).toNanos()
            : Duration.ofSeconds(15).toNanos();
    }

    @Override
    public long expireAfterUpdate(
            String key, Optional<String> value,
            long currentTime, long currentDuration) {
        return expireAfterCreate(key, value, currentTime);
    }

    @Override
    public long expireAfterRead(
            String key, Optional<String> value,
            long currentTime, long currentDuration) {
        return currentDuration;
    }
};

ManualTicker ticker = new ManualTicker();
Cache<String, Optional<String>> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfter(expiry)
    .build();
```

**Important points:**

- The three callbacks fire on distinct **create / update / read** events. `currentDuration` is remaining duration per provider semantics at callback time.
- Returning `currentDuration` in `expireAfterRead` **prevents reads from extending TTL**.
- 15 seconds for negative `Optional.empty()` is **illustrative**; tune to creation rates and freshness requirements.
- `Expiry` reads the cache's `Ticker`, so you can advance 16 seconds and verify negative entry misses.
- Never use `null` as a normal cached value in Caffeine.

### 10.1. JUnit for Positive and Negative Entries

With the cache configured above:

```java
cache.put("missing", Optional.empty());
cache.put("present", Optional.of("v7"));

ticker.advance(Duration.ofSeconds(16));
assertNull(cache.getIfPresent("missing"));
assertEquals(Optional.of("v7"), cache.getIfPresent("present"));

ticker.advance(Duration.ofMinutes(5));
assertNull(cache.getIfPresent("present"));
```

This test uses only the ticker, zero sleep. Yet if a new ID is inserted into the DB while the negative entry is alive, temporary 404s can still happen; **post-INSERT invalidation** or versioning/read-your-writes must be designed in the app.

### 10.2. Test Policies Without Misreading Semantics

If business rules say "each read of a positive entry extends TTL by 5 minutes", `expireAfterRead` above **does not do that**. Return an updated duration intentionally, or use `expireAfterAccess` when semantics are uniform.

To enforce "5 minutes from write regardless of read count", preserve remaining duration on reads. In tests, document the timeline explicitly and confirm the intended policy before shipping.

## 11. Ticker and Concurrency: Fake Time Does Not Replace Thread Control

When 50 threads miss the same key concurrently and you want to verify Caffeine single-flight, `ManualTicker` controls entry age yet **cannot force Thread A and Thread B to enter the cache simultaneously**.

Separate the two test axes:

```text
Time axis:
  ticker.advance(11s) → entry expires logically

Concurrency axis:
  block first loader with a latch
  verify sibling callers actually entered lookup
  release latch
  assert sourceCalls count and results
```

In concurrency tests, use `CountDownLatch`, `CyclicBarrier`, semaphores, or controllable schedulers to pin **execution order**, then use the ticker to advance **entry age**.

### 11.1. A Misleading Concurrency Test

```java
Future<String> a = pool.submit(() -> cache.get("P42"));
Future<String> b = pool.submit(() -> cache.get("P42"));
assertEquals("v1", a.get());
assertEquals("v1", b.get());
assertEquals(1, sourceCalls.get());
```

Here, Thread B may **not even start** until A finishes loading; `sourceCalls==1` proves zero contention occurred. Block the loader, verify B entered the same read path concurrently, and hold overlap until releasing the latch. A fake ticker cannot create concurrent misses for you.

### 11.2. Never Advance Ticker Arbitrarily While a Loader Is Running

In tests mixing fake time and real threads, advancing time **mid-load** shifts TTL start timestamps and callbacks unpredictably. Instead:

1. Know when the cache begins aging entries (normally after a successful write/load).
2. Gate/release loaders with explicit synchronization.
3. Advance the ticker only after confirming the load finished, then test expiry.
4. Never rely on unguaranteed thread execution order.

The aim is testing **exact contracts**, not forcing code through lucky thread timings and calling it reliable.

## 12. What Does Ticker Not Control?

| Component | Directly controlled by ManualTicker? | Appropriate testing method |
| --- | --- | --- |
| Caffeine `expireAfterWrite` | **Yes**, when cache uses injected ticker | `ticker.advance` + `getIfPresent` |
| Caffeine `expireAfterAccess` | **Yes** | Multi-read timeline |
| Caffeine per-entry `Expiry` | **Yes**, when policy uses ticker | Independent positive/negative TTLs |
| Refresh eligibility via `refreshAfterWrite` | **Yes** for entry age | Add executor/future control for completion |
| Caffeine cleanup/scheduled maintenance | **Does not force immediate execution** | `cleanUp()`, manual executor/scheduler as needed |
| `Thread.sleep` or OS scheduling | No | Latches, futures, executor control |
| Database/query latency | No | Stubs/controlled fakes or integration tests |
| Redis server TTL/`PEXPIRE` | **No** | Real Redis/Testcontainers or controlled test server |
| `Instant.now()` in business code | **No** | Inject separate `java.time.Clock` |
| Kafka/outbox retry delays | No | Component's own scheduler/clock |
| Caffeine on JVM B | No, unless B gets its own matching ticker | Multi-process integration tests |
| Network timeouts, connection pools | No | Fault injection, timeout tests, bounded waits |

### 12.1. Wrong Assumption About Redis

```text
Redis: SET product:P42 v7 EX 60
JVM A: ticker.advance(Duration.ofHours(2))

Conclusion: "Redis key TTL expired" → WRONG
```

Redis TTLs run on **Redis's own server clock**, completely independent of a JVM Caffeine ticker. Unit tests using `Ticker` **cannot replace** Redis `TTL/PTTL`, failover, or replication lag integration tests.

### 12.2. Wrong Assumption About Business Timestamps

```java
if (Instant.now().isAfter(order.expiresAt())) {
    // ...
}
```

When code calls `Instant.now()` directly, advancing `ManualTicker` does not expire the order. To test date/time business rules, inject a `Clock` into services and drive a test clock separately. You may need **both `Ticker` for cache age and `Clock` for business clocks**, without ever treating fake nanoseconds as Unix timestamps.

## 13. Spring Cache: Injecting a Ticker via CacheManager in Tests

A Spring Cache service:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public ProductView read(String id) {
        return repository.load(id);
    }
}
```

`ProductView` and `ProductRepository` are app types; requires `@EnableCaching`, Spring Cache, and real `CacheManager` configuration.

In tests, wire a `CaffeineCacheManager` with **`ManualTicker`**:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;

static CacheManager testCacheManager(ManualTicker ticker) {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("products");
    manager.setCaffeine(
        Caffeine.newBuilder()
            .ticker(ticker)
            .maximumSize(1_000)
            .expireAfterWrite(Duration.ofSeconds(10))
            .recordStats()
    );
    return manager;
}
```

This helper lives in a **test class/configuration**; register the `CacheManager` bean in the Spring test context with a mock/stub repository.

### 13.1. Expected Integration Test Flow

```text
1. Boot Spring context with @EnableCaching and test CacheManager.
2. Call ProductService.read("P42") through the Spring-managed bean.
3. Verify repository.load("P42") ran once.
4. Call read("P42") again; verify repository call count stays 1.
5. ticker.advance(Duration.ofSeconds(11)).
6. Call read("P42") again.
7. Verify repository.load("P42") ran a second time.
8. Assert API/results and stats if needed.
```

**Never call `this.read("P42")` from inside the same bean under default Spring proxy mode** and expect annotations to run. Self-invocation bypasses caching advice. Invoke from another bean or a Spring-managed proxy in tests.

### 13.2. Never Leak a Test Ticker into Production

In tests, isolate `ManualTicker`-backed `CaffeineCacheManager` beans inside `@TestConfiguration` or test profiles. Production should use default system tickers or properly monitored production tickers. Never bind a `ManualTicker` singleton in production: without someone calling `advance`, time never moves and entries never age out.

### 13.3. A Spring Cache Provider Mix-Up

If `@Cacheable` actually resolves to **`RedisCacheManager`**, injecting a ticker into a separate Caffeine bean **has zero effect on Redis TTLs**. Tests must confirm which `CacheManager` serves the annotation rather than constructing an unused Caffeine instance on the side.

## 14. Measuring Hits/Misses and Expiration Cleanly in Tests

Caffeine collects stats via `recordStats()`:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(10))
    .recordStats()
    .build();

cache.put("P42", "v7");
cache.getIfPresent("P42");       // hit
ticker.advance(Duration.ofSeconds(11));
cache.getIfPresent("P42");       // miss

var stats = cache.stats();
assertEquals(1L, stats.hitCount());
assertEquals(1L, stats.missCount());
```

Assumes a fresh cache with **no prior lookups**. Extra `getIfPresent` calls inside setup, logging, helpers, or assertions alter counters. With `LoadingCache.get`, misses accompany loads; `loadSuccessCount`/`loadFailureCount` reflect provider-recorded loads, **not automatically real downstream SQL/API counts**.

### 14.1. Raw Hits Do Not Prove Correctness

A 10-second entry can hold stale source data at second 1. `Ticker` only tests cache storage age; it **does not track `sourceVersion` or trigger invalidation** when the DB changes.

For read-after-write requirements:

- Mutate DB/source from `v7` to `v8` before TTL expires.
- Trigger post-commit invalidation or verify min-version in the read path.
- Assert `v7` is never served when business rules require `v8`.
- Test slow-loader vs. invalidation races using latches rather than treating fake time as a consistency solver.

### 14.2. Cache Stampedes Are Not Fixed by Raising TTL in Tests

Once advancing the ticker expires a hot key, 100 arriving requests hammer the source if using `getIfPresent → repository.load → put`. Caffeine's `LoadingCache.get` or `Cache.get(key, loader)` handles atomic lookup-and-compute **within one JVM**, yet cold key volume, total loader concurrency, and multiple JVMs still require explicit load limits and fallbacks.

**`Ticker` makes time deterministic in tests**, rather than preventing stampedes in production. To test stampedes, pair `Ticker` with concurrency controls and measure `origin QPS`.

## 15. Essential Tests Whenever TTL Policies Change

| Test | Setup | Expected outcome |
| --- | --- | --- |
| `expireAfterWrite` before TTL | `put`; advance less than TTL | Valid hit |
| `expireAfterWrite` after TTL | Advance past TTL | `getIfPresent` misses |
| Multiple reads with `expireAfterWrite` | Read at t=2, t=5; check past write TTL | Reads do not extend write deadline |
| `expireAfterAccess` | Read near edge, then wait idle | Reads within TTL extend; idle past TTL → miss |
| Rewriting same key | `put v7`, advance, `put v8` | New write timer starts for v8 |
| Both write and access expiry | One lapses first | Entry expires once either rule triggers |
| Loading cache | Hit, advance past TTL, `get` | Loader runs again once sequentially |
| Negative TTL | `Optional.empty` short TTL | Expires before positive entry |
| Refresh eligibility | Pass refresh threshold | Refresh triggers per policy on read |
| Refresh completion | Manual executor/future | New value publishes after task finishes, not merely on ticker advance |
| Cleanup | Advance past TTL; `cleanUp` | Runs maintenance, verifies physical removal properly |
| Removal listener | Dedicated executor | Callbacks observed after queue drains/synchronizes |
| Per-key TTL | Key A inserted before Key B | A expires before B |
| Spring Cache | Call Spring proxy with test CacheManager | Repository re-invoked post-expiry |
| Redis L2 | Test against real Redis | JVM ticker does not shift Redis `TTL/PTTL` |
| Invalidation race | Writer commits while old loader runs | Never overwrites/serves stale violating consistency contract |
| Parallel tests | Separate ticker/cache per test | Tests never interfere with each other's time |

### 15.1. Do Boundary Tests Always Need Nanosecond Precision?

Not every test needs `TTL - 1ns`. For standard cache classes, three checks usually suffice: **unexpired**, **just past expiry**, **rewritten/reset TTL**. Tight nanosecond boundary tests pay off when authoring custom expiry policies or verifying strict provider semantics—document precision and version assumptions clearly.

### 15.2. Managing Test Resources

Never leave executors or fixtures alive across tests where stale refresh tasks hit new tickers. For async tests:

- Create a dedicated executor per test.
- Control queues or completion futures explicitly.
- Clean up/shut down executors on teardown.
- Never allow unbounded future waits to hang CI.
- Avoid asserting OS thread callback ordering.

## 16. Timeline Simulation Exercise Without Sleep

A Caffeine cache has:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(30))
    .expireAfterAccess(Duration.ofSeconds(12))
    .build();
```

Operations:

```text
t=0:  put P42=v7
t=8:  get P42
t=15: get P42
t=26: get P42
t=31: get P42
```

**Question:** Which reads are hits vs. misses using this cache alone without auto-loading on misses? Why?

**Analysis:**

1. t=8: hit. 8s since write, 8s idle since put—both below limits.
2. t=15: hit. 7s idle since t=8; 15s since write.
3. t=26: hit. 11s idle since t=15; 26s since write.
4. t=31: miss. Even though only 5s idle since t=26, **30s since write at t=0** elapsed. `expireAfterWrite` enforces the hard cap.

**Follow-up:** After missing at t=31, if `put P42=v8` occurs at t=31, does reading at t=40 hit? Yes—barring other changes, it is 9s since write and 9s idle; a fresh `put` resets both timers per policy.

## 17. Optimizing Test Suite Speed and Cost

A test sleeping `Thread.sleep(30_000)` to wait out real TTLs is slow and balloons CI time:

```text
40 tests × 30 seconds wait = 1,200 seconds = 20 minutes,
excluding JVM startup, Spring contexts, and setup.
```

With a fake ticker, advancing time takes virtually zero time; **remaining runtime** is just cache creation, assertions, fake loaders, Spring context initialization, and any real I/O.

Yet faster unit tests never eliminate integration tests:

| Test type | Use Ticker? | Goal |
| --- | --- | --- |
| Caffeine expiration unit test | **Yes** | Fast, deterministic age-boundary checks |
| Per-entry `Expiry` unit test | **Yes** | Positive/negative TTLs, callback policies |
| Async executor refresh test | Yes, **with executor/future control** | Eligibility and completion |
| Concurrency test | Optional, **with latches/barriers** | Races and exact loader counts |
| Spring `CaffeineCacheManager` test | Yes, inject test ticker | Verify wiring, annotations, expiration |
| Redis TTL integration test | **Never replace server time with JVM ticker** | Verify real Redis `EX`/`PEXPIRE`/`PTTL` |
| Cluster failover / network | Insufficient | Measure timeouts, replica lag, fallbacks |
| Performance / JMH benchmarks | Fake ticker only if testing policy logic | Real latency/throughput needs real time |

**Layered testing:** use `Ticker` to eliminate needless waiting in unit tests while keeping representative integration/load tests for wiring, networking, GC, Redis, failover, and p95/p99.

## 18. Common Mistakes

**Mistake 1: "With a 5-minute TTL, unit tests must sleep 5 minutes."** Caffeine lets you inject `Ticker` to advance time instantly in tests.

**Mistake 2: "`Ticker.read()` returns Unix epoch milliseconds."** It returns relative nanoseconds; never use it for calendar dates/times.

**Mistake 3: "Advancing the ticker immediately removes every entry physically."** Logical expiration and maintenance differ; `getIfPresent` misses before physical cleanup finishes.

**Mistake 4: "Advancing past refresh interval means the source already finished reloading."** Refresh eligibility differs from completion; control executors/futures explicitly.

**Mistake 5: "`expireAfterAccess` and `expireAfterWrite` are identical."** One extends on accesses, the other anchors on writes.

**Mistake 6: "Every read resets TTL."** Only under access-based policies, not standard `expireAfterWrite`.

**Mistake 7: "`ManualTicker` expires Redis `EX 60` keys too."** Redis TTL runs on the Redis server clock, independent of JVM Caffeine tickers.

**Mistake 8: "Injecting a ticker into Caffeine affects a Spring app using `RedisCacheManager`."** Inject into the actual provider backing the cache name.

**Mistake 9: "FakeTicker replaces `CountDownLatch` in race tests."** Fake time never enforces thread execution ordering.

**Mistake 10: "`estimatedSize` not dropping means the entry hasn't expired."** Entries can logically miss while awaiting maintenance cleanup.

**Mistake 11: "A single static test clock across all tests is faster."** Parallel tests pollute each other's timelines; isolate fixtures per test.

**Mistake 12: "Hit/miss stats prove source freshness."** Ticker never tracks DB versions; test invalidation and consistency separately.

**Mistake 13: "`Thread.sleep(50)` safely waits for async refresh."** Busy CI schedulers make sleeps flaky; await explicit completion signals with deadlines or use manual executors.

**Mistake 14: "Leaving `ManualTicker` in production is harmless."** Without advancing it, entries never age out; production needs proper system-clock tickers.

## 19. Self-Check Questions

**Q1.** Why does `Thread.sleep` make TTL tests both slow and flaky?

*Hint:* Waits real wall time and depends on OS scheduling and GC/CI load; hard to hit tight boundaries.

**Q2.** What units does `Ticker.read()` return? Should it be compared directly against `Instant.now()`?

*Hint:* Relative nanoseconds; not a wall-clock timestamp.

**Q3.** An entry is `put` at t=0 with `expireAfterWrite(30s)`, read at t=29 and t=31. Does the read at t=31 hit?

*Hint:* No; reading at t=29 does not reset write time.

**Q4.** Under `expireAfterAccess(10s)`, `get` runs at t=9 and t=18, then at t=29. What happens at t=29?

*Hint:* Miss, since 11 seconds elapsed idle since t=18.

**Q5.** After `ticker.advance(6s)` with a 5s TTL, `estimatedSize` still reads 1. Is that possible?

*Hint:* Yes; logical expiration does not force immediate physical removal. Test `getIfPresent`, and call `cleanUp` if checking maintenance.

**Q6.** Why can't you assert a refresh completed immediately after advancing the ticker past `refreshAfterWrite`?

*Hint:* Ticker changes only entry age; the reload task may still sit in queues or incomplete futures.

**Q7.** How do `LoadingCache.get` and `getIfPresent` differ once a key expires?

*Hint:* `get` can invoke the loader; `getIfPresent` checks presence only and returns miss.

**Q8.** How do you test a 15-second negative cache without sleeping?

*Hint:* Cache `Optional.empty` under matching `Expiry`/TTL, advance 16 seconds, and assert miss.

**Q9.** Why doesn't `ManualTicker` help test Redis server expiration?

*Hint:* Redis stores and evaluates TTLs on its own server clock, independent of JVM tickers.

**Q10.** Two threads missing the same key yield one source call without latches. Does that prove single-flight?

*Hint:* No. The second thread may have started after the first finished, with zero true overlap.

**Q11.** In a Spring Cache test, advancing the ticker still fails to re-invoke the repository. What do you inspect?

*Hint:* Whether `CacheManager` uses Caffeine or Redis, whether the ticker was injected into the active instance, `@EnableCaching`, proxies/self-invocation, and cache keys/test windows.

**Q12.** Advancing the fake ticker 1 hour leaves `Instant.now()` unchanged. Is that a Caffeine bug?

*Hint:* No. Ticker tracks cache elapsed time; business wall clocks need a separately injected `java.time.Clock`.

**Q13.** Combining `expireAfterWrite(30s)` and `expireAfterAccess(12s)`, reads occur at t=8, t=15, t=26, and t=31 after put at t=0. Why does t=31 miss?

*Hint:* The 30-second write boundary acts as a hard ceiling despite recent accesses.

## Key Takeaways

**Testing TTLs in Caffeine should control time via `Ticker`, never `Thread.sleep`.** Implement a `ManualTicker` returning monotonic nanoseconds, wire it with `Caffeine.newBuilder().ticker(ticker)`, and call `advance(Duration)` to test **before and after expiration** in milliseconds instead of waiting minutes. `expireAfterWrite` is not extended by reads; `expireAfterAccess` resets on qualifying accesses; combining both enforces whichever limit lapses first.

**Never equate advancing time with finishing background work.** Logical expiration differs from memory cleanup; verify `cleanUp()` and removal listeners with controlled maintenance and executors. `refreshAfterWrite` only marks eligibility; updated values require loaders, executors, and futures to finish. `Ticker` does not drive Redis TTLs, `Instant.now()`, networking, or concurrency races. In **DATA_CACHING**, use `Ticker` for fast, repeatable unit tests alongside Spring Cache wiring tests, invalidation/version correctness tests, stampede tests, Redis integration tests, and **p95/p99, origin QPS, and memory/GC** measurements so caches stay fast **without serving wrong data**.
