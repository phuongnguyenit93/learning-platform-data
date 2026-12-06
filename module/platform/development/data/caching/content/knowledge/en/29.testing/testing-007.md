# Testing Request Coalescing and Concurrency Limits on the Same Key

> **Module:** DATA_CACHING · **Chapter:** Testing

Suppose a course detail page has a very hot cache key: `course-detail:v4:tenant=17:id=735`. Normally, Caffeine L1 or Redis L2 responds in a few milliseconds. Yet right as the key's TTL expires, 500 requests arrive nearly simultaneously. If all 500 query PostgreSQL to build the same DTO, a single cache miss turns into a **cache stampede**, exhausting the connection pool and spiking p99 across the application. So we add **same-key request coalescing (single-flight)** and a **concurrent loader limit (concurrency limit/bulkhead)**. But how do we prove both mechanisms actually work when requests truly run in parallel?

A unit test calling `getCourse(735)` twice sequentially and asserting the repository ran once **does not prove** single-flight. By the second call, the cache already holds the value and zero contention occurs. Conversely, firing 100 threads without controlling start/pause points can pass or fail randomly depending on CI host speed.

In the **DATA_CACHING** module, we design caches to reduce latency and data source load while guaranteeing correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching with Caffeine, Redis, and Spring Cache, then measuring operational impact. This lesson focuses on **reproducible testing of same-key coalescing and concurrency limits**, from local JVM to Redis Cluster, covering happy paths, timeouts, exceptions, cancellations, stale fills, and production-like load testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **cache stampede**, **single-flight**, **per-key concurrency limits**, **global bulkheads**, and **distributed coordination** without conflating their goals.
2. Define **key equivalence**: which requests may share a loader/result and which must remain separate by tenant, locale, permission, projection, and version.
3. Design **genuine concurrency tests** using `CountDownLatch`, `CyclicBarrier`, `Phaser`, and `CompletableFuture` with timeouts so CI never hangs.
4. Quantitatively verify source load counts, max in-flight per key, max in-flight per JVM, waiter counts, rejection rates, and p95/p99.
5. Distinguish testing **100 callers on one key** from **100 callers across many keys**, including fairness and head-of-line blocking.
6. Understand the guarantee boundaries of Caffeine `Cache.get(key, mappingFunction)`, async cache loaders, and Spring `@Cacheable(sync=true)`.
7. Test **exception propagation, retries, cancellation, timeouts, and null/negative results** without leaving stuck in-flight entries or retry storms.
8. Orchestrate races across source loads, invalidation, generation bumps, and stale fills, verifying `sourceVersion`/fencing.
9. Test coordination across multiple JVMs/Redis without falsely concluding from a local test that the entire cluster executes only one source load.
10. Build chaos/load test matrices, metrics, runbooks, and clear production acceptance criteria.

## 2. Concepts and Guarantee Boundaries

| Mechanism | Goal | Typical scope | **Does not guarantee on its own** |
| --- | --- | --- | --- |
| **Cache hit** | Skip source load because value is valid | Cache tier | Whether concurrent misses ever happened |
| **Single-flight** | N callers on same key share **one in-flight computation** | One JVM / one coordinator | Only one source load across all JVMs |
| **Per-key permit** | At most K concurrent loaders per key | Per key and coordinator | Total loaders across all keys |
| **Global bulkhead** | At most G concurrent loaders overall | One JVM / one dependency pool | Fairness across keys |
| **Rate limit** | At most R starts per time window | Per caller/key/service | How many tasks are currently in-flight |
| **Distributed lease/lock** | Limit concurrent reloads across JVMs | Multiple JVMs with Redis/coordinator | Correctness when leases expire or old owners write late |
| **Version/fencing** | Block stale loaders from overwriting newer data | DB/cache protocol | Reducing load/stampedes by itself |
| **TTL jitter** | Spread expiration times | Key sets | Coalescing a single hot key |

**Single-flight is not a cache.** It is a registry of **currently running** loads. Once a load finishes, the mechanism must clean up the in-flight state properly; subsequent requests either hit the cache or reload if uncached.

**Single-flight is not a global concurrency limit.** If 10,000 distinct keys miss simultaneously, an implementation guaranteeing one loader per key can still launch **10,000 source loads**. You also need a global bulkhead, bounded queue, or load shedding to protect the database.

### 2.1. Define "Same Key" Explicitly

~~~text
course-detail:v4:tenant=17:id=735:locale=vi:rev=42
course-detail:v4:tenant=18:id=735:locale=vi:rev=42
course-detail:v4:tenant=17:id=735:locale=en:rev=42
course-detail:v4:tenant=17:id=735:locale=vi:rev=43
~~~

These are **four distinct keys** if tenant, locale, or source revision affects the representation. Coalescing them merely because they share `courseId=735` leaks wrong data or breaks consistency. The single-flight key factory must match the cache/source key across every dimension **that affects output**.

### 2.2. Loader Leader and Waiters

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant SF as Single-flight(K)
    participant DB as PostgreSQL
    A->>SF: load K
    SF->>DB: 1 source load (leader)
    B->>SF: load K (join)
    C->>SF: load K (join)
    DB-->>SF: value v42
    SF-->>A: value v42
    SF-->>B: same logical value v42
    SF-->>C: same logical value v42
~~~

"Same logical value" does not require the exact same object reference: APIs may copy DTOs on return for immutability. Tests should assert **value and revision** rather than `assertSame` unless required by contract.

### 2.3. Notation Used in Tests

~~~text
N = concurrent callers
K = same cache key
D = distinct keys
L(K,t) = active source loader executions for K at time t
G(t) = total active source loads at time t
W(K,t) = waiters awaiting loader K at time t
C(K) = total source loads started for K in the test window
R(K) = callers rejected / timed out waiting for K
~~~

For a local single-flight contract, the desired invariant is:

$$
\forall t,\quad L(K,t)\le 1
$$

within **one coordinator/JVM**; when $N$ callers genuinely overlap on a cold $K$, acceptance is typically $C(K)=1$. Observing $C(K)=1$ when requests do not overlap is not proof of coalescing.

For a per-key cap $P=3$:

$$
\forall K,t,\quad L(K,t)\le 3.
$$

For a global bulkhead $G=24$:

$$
\forall t,\quad \sum_K L(K,t)\le 24.
$$

These two bounds are **distinct** and require separate tests.

## 3. Three Common Mistakes When Testing Coalescing

### 3.1. Running Sequentially and Assuming Concurrency

~~~java
service.getCourse(735);
service.getCourse(735);
verify(repository, times(1)).loadCourse(735);
~~~

Call 1 queries DB and fills the cache; call 2 hits the cache. This tests a **cache-aside hit**, not whether 100 concurrent misses share one loader.

### 3.2. Spawning Threads Without Ensuring They Hit the Loader Together

~~~java
for (int i = 0; i < 100; i++) {
    executor.submit(() -> service.getCourse(735));
}
~~~

Without a start barrier, the first loader can finish before later tasks start; the test passes due to caching, not in-flight coalescing. **Hold the first loader mid-flight**, let the other callers arrive during the cold miss window, then release.

### 3.3. Using `Thread.sleep` to "Wait for the Race"

~~~java
Thread.sleep(100);
assertEquals(1, repository.calls());
~~~

Sleeping does not prove 100 tasks reached the same point. Slow CI hosts, GC pauses, or thread-pool sizing make tests non-deterministic. Use **latches, barriers, and explicit signals** to control execution.

### 3.4. Concurrency Testing Principles

- Explicitly define the **concurrency point** (crossing a start gate together, awaiting the source loader together).
- Attach **timeouts** to every `await`/`get` and cleanup block.
- Measure **actual source calls**, not just incoming request counts.
- Assert **`maxInFlight`** via thread-safe counters or blocking test doubles.
- Verify **result, version, and error** for every caller.
- Run tests repeatedly in CI and add integration/load suites for multi-instance checks.
- Never extrapolate distributed behavior from single-JVM results.

## 4. Designing a Blocking Test Source

A fake source with latches lets tests hold a loader in-flight deliberately:

~~~java
public final class BlockingCourseSource {
    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicInteger starts = new AtomicInteger();

    public CourseView load(long courseId) {
        starts.incrementAndGet();
        entered.countDown();
        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("source gate timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("source interrupted", ex);
        }
        return new CourseView(courseId, 42L, "Redis Basics");
    }

    public boolean awaitEntered() throws InterruptedException {
        return entered.await(5, TimeUnit.SECONDS);
    }

    public void release() {
        release.countDown();
    }

    public int starts() {
        return starts.get();
    }
}

public record CourseView(long id, long revision, String title) {}
~~~

Requires `CountDownLatch`, `TimeUnit`, `AtomicInteger` imports. This fake blocks the source; it **does not by itself prove every waiter arrived at the single-flight registry**. Proper tests should instrument a "joined in-flight" signal, or hold the leader alongside a start barrier and inspect outcomes to minimize races.

### 4.1. Why Put a Timeout Inside the Fake?

If a test assertion fails before calling `release()`, the loader could wait forever and hang CI. The 5-second timeout is a **test safety guard**, not a production Redis/DB threshold. Still release latches and shut down executors in `finally`.

### 4.2. Count Source Starts, Not Cache Misses

Place `starts.incrementAndGet()` **inside the real source loader**. Putting it before the registry checks the key counts 100 callers even when only one source execution ran. Measure both:

~~~text
cacheMissRequests = 100
coalescedWaiters  = 99 (if genuinely joined)
sourceLoads       = 1
~~~

Distinguishing these counters explains effectiveness and catches leaks or abnormal cold starts.

### 4.3. Put Test Hooks on Adapters, Never Sleeps in Production Code

An injected `SourcePort` interface lets tests supply a latch-gated fake while production uses the repository. You can add `onLeaderStarted` and `onWaiterJoined` listener/metrics hooks for tests, avoiding "sleep 1s" hacks in business code.

## 5. Caffeine `Cache.get`: Testing Single-Flight Within One JVM

In Caffeine's synchronous `Cache.get(K, mappingFunction)`, computing a value for a given key happens atomically per cache contract; multiple callers share the in-flight computation's result. Still verify **actual provider/version behavior**, key equality, and loader exceptions.

~~~java
Cache<Long, CourseView> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();

BlockingCourseSource source = new BlockingCourseSource();

CourseView getCourse(long courseId) {
    return cache.get(courseId, source::load);
}
~~~

`getCourse` is pseudocode inside a service/method holding `cache` and `source` fields. If the source returns null or throws, check the cache loader contract and whether anything gets cached; never assume null means "key absent".

### 5.1. What to Prove

1. Initially the key is **absent** from the cache.
2. $N$ callers start concurrently while the loader is held in-flight.
3. Source starts while leader is blocked equals **1**.
4. After release, every caller receives the right result (or matching error outcome per contract).
5. After completion, a new request hits the cache and source starts do not increase.
6. A **different key** proceeds independently (verifies absence of head-of-line blocking).

### 5.2. Right Outcomes Mean More Than `verify(1)`

If followers block forever, `verify(source, times(1))` still passes while the system is broken. Always **await all futures**, checking values/revisions and absence of deadlocks/timeouts. If a reject policy exists, verify accepted/rejected counts match contract.

### 5.3. A Hot Key Is Not a License to Keep Stale Data Forever

Once cached, test TTL and invalidations. Single-flight does not replace `sourceVersion`/freshness policies; a v42 loader finishing after DB committed v43 can still store stale data without generations/fencing.

## 6. Testing "Same Key" and "Different Keys" Separately

To tell whether single-flight is overly coarse, test two groups:

~~~text
Scenario A:
  100 callers -> K1
  expected active loaders for K1 <= 1

Scenario B:
  50 callers -> K1
  50 callers -> K2
  expected:
    K1 loader <= 1
    K2 loader <= 1
    K1/K2 can run concurrently (if global budget permits)

Scenario C:
  100 callers -> 100 distinct keys
  per-key single-flight alone cannot prevent 100 source loads
  global bulkhead must cap total
~~~

If the whole `get` method is locked by `synchronized` on one service instance, Scenario A passes while Scenario B serializes unnecessarily. A system balancing correctness and latency must preserve **independence across keys** within source limits.

### 6.1. Do Not Test Different Keys With Identical Values

If a cache key factory drops `tenantId`, tenant 17 and 18 requests might coalesce—that is an **isolation bug**, not a win. Assert every response matches its tenant, locale, schema, and representation, not just "repository called fewer times".

### 6.2. Key Equality / `hashCode`

With a Java record key:

~~~java
public record CourseCacheKey(
    long tenantId,
    long courseId,
    String locale,
    long sourceRevision
) {}
~~~

Java records implement `equals`/`hashCode` over components. Mutable key objects whose fields change after put break map/registry lookups; test key immutability and locale/identifier normalization. Two "semantically identical" keys with different representations fail to coalesce and trigger duplicate loads.

## 7. JUnit 5: Testing a Local Caffeine Cold-Miss Storm

This example runs **N callers through the same Caffeine instance**, holding the source with a latch. It tests results and source start counts, without pretending to be a distributed test.

~~~java
@Test
void manyCallersOfColdKeyCauseOneSourceLoad() throws Exception {
    int n = 16;
    ExecutorService pool = Executors.newFixedThreadPool(n);
    CountDownLatch ready = new CountDownLatch(n);
    CountDownLatch start = new CountDownLatch(1);
    BlockingCourseSource source = new BlockingCourseSource();

    Cache<Long, CourseView> cache = Caffeine.newBuilder()
        .maximumSize(100)
        .build();

    List<Future<CourseView>> results = new ArrayList<>();
    try {
        for (int i = 0; i < n; i++) {
            results.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start gate timeout");
                }
                return cache.get(735L, source::load);
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(source.awaitEntered());
        assertEquals(1, source.starts());

        source.release();

        for (Future<CourseView> result : results) {
            CourseView value = result.get(5, TimeUnit.SECONDS);
            assertEquals(735L, value.id());
            assertEquals(42L, value.revision());
        }
        assertEquals(1, source.starts());
        assertEquals(42L, cache.getIfPresent(735L).revision());
    } finally {
        source.release();
        start.countDown();
        for (Future<?> f : results) {
            f.cancel(true);
        }
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

Assumes JUnit Jupiter imports, Caffeine, Java 17+, and `BlockingCourseSource` from Section 4. This tests **one cold key in one JVM**. Since executor scheduling is asynchronous and `ready.countDown()` runs **before** `cache.get`, some callers may reach the cache after the source releases. It still checks correctness and one-loader cache semantics; to **prove all followers genuinely joined in-flight**, add registry instrumentation as shown in Section 9.

### 7.1. Factors Making This Test Reproducible

- Pool size ≥ $N$ threads so `ready` never deadlocks.
- Start latch ensures no caller enters lookup until all $N$ tasks are ready.
- Source `entered` latch confirms the leader **genuinely started loading**.
- `release` holds the loader incomplete during inspection.
- `Future.get(timeout)` forces every caller to resolve rather than counting source calls alone.
- `finally` releases latches and stops the executor on assertion failure.

### 7.2. Never Share Static Caches Across Tests

Tests can pass accidentally from cached entries left by earlier tests or fail from leftover evictions. Create a fresh cache per test or isolate key namespaces, verifying `getIfPresent(K) == null` initially. For Redis integration, use dedicated prefixes/test DBs and scoped cleanup—never `FLUSHALL` on a shared Redis.

### 7.3. Asserting Before Release Does Not Prove Every Caller Is Waiting

`assertEquals(1, source.starts())` while the loader is blocked proves **no second leader ran yet**, not that all 15 followers reached `get`. To prove "$N$ joined the same flight", instrument `onFollowerJoined` right after `putIfAbsent`/registry lookup as shown next.

## 8. Designing an Explicit Single-Flight Registry

To understand and test deeper behavior, we can build a small local coordinator. This is **not a suggestion to reimplement Caffeine**, rather an illustration of in-flight state needing observability in custom loaders.

~~~java
public final class LocalSingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> flights =
        new ConcurrentHashMap<>();
    private final Consumer<K> onFollowerJoined;

    public LocalSingleFlight(Consumer<K> onFollowerJoined) {
        this.onFollowerJoined = onFollowerJoined;
    }

    public V run(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing = flights.putIfAbsent(key, mine);
        if (existing != null) {
            onFollowerJoined.accept(key);
            try {
                return existing.get();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause();
                if (cause instanceof Exception problem) throw problem;
                if (cause instanceof Error fatal) throw fatal;
                throw new IllegalStateException(cause);
            }
        }

        try {
            V value = loader.call();
            mine.complete(value);
            return value;
        } catch (Throwable error) {
            mine.completeExceptionally(error);
            if (error instanceof Exception problem) throw problem;
            if (error instanceof Error fatal) throw fatal;
            throw new IllegalStateException(error);
        } finally {
            flights.remove(key, mine);
        }
    }

    public int inFlightKeys() {
        return flights.size();
    }
}
~~~

Java 17+ code assuming imports for `ConcurrentHashMap`, `CompletableFuture`, `Consumer`, `Callable`, `ExecutionException`. **This is a teaching skeleton**, lacking follower wait timeouts, cancellation handling, source bulkheads, TTL, version fencing, and self-deadlock detection. `onFollowerJoined` is a **test/metrics hook** that must never block or throw in production; if it throws, the follower fails unexpectedly.

### 8.1. Why `putIfAbsent` Instead of `computeIfAbsent` With a Long Loader?

`putIfAbsent` inserts a lightweight placeholder future quickly while running the loader outside map operations. Executing a slow source query inside `ConcurrentHashMap.computeIfAbsent` can stall other map operations due to bin locks or trigger recursive-update errors. A single-flight registry should coordinate briefly without holding map locks across DB queries.

### 8.2. Why `remove(key, mine)`?

~~~java
flights.remove(key, mine);
~~~

Conditional removal prevents deleting a newer flight if the key's state was replaced by another owner. Unconditional `remove(key)` can drop a next-generation flight in implementations with timeouts or replacements.

### 8.3. Completed Futures vs Cache Storage

The skeleton removes the in-flight future right after loading. Without a **cache put** before followers/new callers need the value, a request arriving right after cleanup starts a second loader. A real service needs:

~~~text
Step 1: cache GET
Step 2: MISS -> enter single-flight
Step 3: leader recheck cache (optional, per contract)
Step 4: source load + validate version
Step 5: publish/put cache under right generation
Step 6: complete shared future
Step 7: cleanup in-flight state
~~~

Completing the future before putting into cache leaves a "gap" where the flight is gone yet the cache is still empty. Test the late-arrival boundary. This also demonstrates that **a single-flight registry alone does not guarantee right cache storage**.

### 8.4. Do Not Share Mutable Results Carelessly

$N$ followers may receive the **exact same Java object reference**. If the DTO is mutable and follower A mutates an internal list, follower B observes corrupted state outside cache policy. Use immutable snapshots/defensive copies; test concurrency for **result isolation** when outputs contain collections.

## 9. Testing Exact Follower Join Counts

With `LocalSingleFlight`, use the callback to signal **after** a follower finds an active flight, while the leader blocks on the fake source.

~~~java
@Test
void allFollowersJoinTheSameInFlightValue() throws Exception {
    int followers = 15;
    int callers = followers + 1;
    CountDownLatch joined = new CountDownLatch(followers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    BlockingCourseSource source = new BlockingCourseSource();
    LocalSingleFlight<Long, CourseView> sf =
        new LocalSingleFlight<>(key -> joined.countDown());

    ExecutorService pool = Executors.newFixedThreadPool(callers);
    List<Future<CourseView>> futures = new ArrayList<>();
    try {
        for (int i = 0; i < callers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start gate timeout");
                }
                return sf.run(735L, source::load);
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(source.awaitEntered());
        assertTrue(joined.await(5, TimeUnit.SECONDS));
        assertEquals(1, source.starts());
        assertEquals(1, sf.inFlightKeys());

        source.release();
        for (Future<CourseView> f : futures) {
            assertEquals(42L, f.get(5, TimeUnit.SECONDS).revision());
        }
        assertEquals(1, source.starts());
        assertEquals(0, sf.inFlightKeys());
    } finally {
        source.release();
        start.countDown();
        for (Future<?> f : futures) f.cancel(true);
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

Here **15 join events** prove followers observed the placeholder future **before the leader was released**, unlike sequential cache tests. `inFlightKeys() == 0` after all futures complete verifies cleanup. If this fails in an overloaded CI runner, do not delete assertions to turn CI green; tune timeouts, scheduling, and runner capacity.

### 9.1. Do Not Let Test Callbacks Introduce Observer Effects

Callbacks should only call `countDown` or increment a thread-safe counter. Blocking or heavy logging inside callbacks alters timing and masks races. In production, metrics hooks must be lightweight, use bounded labels, and never throw.

### 9.2. Do Not Force Follower Counts Everywhere With Sleep

Built-in Caffeine does not expose a standardized `onFollowerJoined` callback across providers; never treat a custom registry's test hook as native Caffeine API. Test Caffeine via source-start counts, result correctness, and stress tests, while verifying "every follower joined" on instrumented custom adapters.

## 10. When Many Keys Miss Together: Testing the Global Cap

Per-key single-flight handles 100 callers on the **same $K$**, yet 100 distinct cold keys launch 100 leaders. You need a global bulkhead with a permit cap:

~~~java
public final class LoaderBulkhead {
    private final Semaphore slots;

    public LoaderBulkhead(int maxInFlight) {
        this.slots = new Semaphore(maxInFlight);
    }

    public <T> T execute(Callable<T> task) throws Exception {
        if (!slots.tryAcquire()) {
            throw new LoadRejectedException("source capacity reached");
        }
        try {
            return task.call();
        } finally {
            slots.release();
        }
    }
}
~~~

`LoadRejectedException` is an application-defined exception. This bulkhead **fails fast** when out of permits rather than queuing; that fits APIs with fallback/retry contracts, though other policies exist. For bounded waiting, use `tryAcquire(timeout, unit)` bounded by the **remaining request deadline**. Never call unbounded `acquire()` on web thread pools.

### 10.1. Order Single-Flight and Bulkhead Properly

Commonly recommended order:

~~~text
REQUESTS with same key
    -> single-flight registry
    -> leader only acquires source permit
    -> source
    -> shared result to waiters
~~~

If **every follower** acquires a global permit before joining the flight, 99 waiters consume permits needed by a single loader, causing self-inflicted overload. Tests should confirm permits consumed equal **leader count**, not total caller count.

### 10.2. Fairness and Starvation

One hot key $K$ with thousands of waiters must not starve key $J$ when source permits are free and no per-tenant admission blocks $J$. With non-fair semaphores, certain contention patterns can starve; fair semaphores/queues trade off throughput. Check **p99 per key class** and rejection ratios between hot and cold groups rather than aggregate RPS alone.

### 10.3. Bounded Queues and Deadlines

If queuing is used:

~~~text
active leaders <= 24
queued leaders <= 100
wait time <= remaining request budget
on overflow: reject / eligible stale / degrade
~~~

Instrument `queue_depth`, `wait_duration`, `rejected_total`, and `deadline_exceeded_total`. Never pile 10,000 unique-key misses into an unbounded queue and execute queries after clients timed out.

## 11. Testing Max Source Concurrency per Key

Track **in-flight** and **peak observed in-flight** inside a source test double:

~~~java
public final class CountingSource {
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    public CourseView load(long id, CountDownLatch release) {
        int now = active.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("source wait timed out");
            }
            return new CourseView(id, 42L, "Redis Basics");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted", ex);
        } finally {
            active.decrementAndGet();
        }
    }

    public int maxActive() {
        return peak.get();
    }
}
~~~

When multiple keys run concurrently, one shared `CountingSource` tracks **global peak**, not per-key peak for $K$. To test per-key bounds, use `ConcurrentHashMap<K, AtomicInteger>` or a recorder with `onStart(K)`/`onFinish(K)`. Decrement in `finally` so exceptions never leave a stuck gauge.

### 11.1. Invariants to Assert

~~~text
single-flight P=1:
    maxActivePerKey[K] <= 1

per-key limiter P=2:
    maxActivePerKey[K] <= 2

global bulkhead G=16:
    maxGlobalActive <= 16

independence:
    while K1 loader is blocked, K2 can start if permits remain

completion:
    every accepted caller completes/times out per contract,
    never hanging indefinitely.
~~~

### 11.2. Testing the Cap Is Not the Same as Reaching Utilization

`peak <= 16` can pass trivially if the executor only has 2 threads—the test never applied real pressure. To test meaningfully, use **many unique keys**, barriers, and source gates, confirming the cap is **actually reached at least once** or triggers `rejection`/`queue`. Example:

~~~text
100 distinct cold keys
source permit cap = 8
executor workers = 100
start simultaneously
hold accepted source calls until 8 active
observe:
  peak == 8
  other leaders rejected/queued according to policy
release all gates
  no permit leakage
~~~

If the fake source does not hold calls, `peak` may stay at 1 despite cap = 8. Thus **pausing inside the source** is critical.

## 12. JUnit 5: Bulkhead Never Exceeds Eight Loaders

This example uses 64 distinct keys, a `Semaphore(8)`, and a source blocking until released. It measures **acceptance/rejection**, not just completion time:

~~~java
@Test
void globalBulkheadNeverExceedsEightSourceLoads() throws Exception {
    int callers = 64;
    int limit = 8;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch entered = new CountDownLatch(limit);
    CountDownLatch release = new CountDownLatch(1);
    AtomicInteger active = new AtomicInteger();
    AtomicInteger peak = new AtomicInteger();
    Semaphore permits = new Semaphore(limit);

    List<Future<String>> futures = new ArrayList<>();
    try {
        for (int i = 0; i < callers; i++) {
            final int key = i; // 64 unique cold keys
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start timeout");
                }
                if (!permits.tryAcquire()) return "REJECTED";
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                try {
                    entered.countDown();
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("source timeout");
                    }
                    return "OK-" + key;
                } finally {
                    active.decrementAndGet();
                    permits.release();
                }
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(entered.await(5, TimeUnit.SECONDS));
        assertEquals(limit, peak.get());

        release.countDown();
        long successes = 0;
        for (Future<String> f : futures) {
            if (f.get(5, TimeUnit.SECONDS).startsWith("OK-")) successes++;
        }
        assertTrue(successes >= limit);
        assertTrue(peak.get() <= limit);
        assertEquals(0, active.get());
    } finally {
        release.countDown();
        start.countDown();
        for (Future<?> f : futures) f.cancel(true);
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

This tests **non-blocking admission capped at 8**, not single-flight, because all keys differ. To assert exact rejected counts, signal after every caller has **attempted permit acquisition** before releasing. Releasing too early lets late callers acquire freed permits and succeed; the test above asserts **never exceeding 8 active** and at least 8 succeeded.

### 12.1. Apply Enough Pressure

Running 8 callers with cap=8 never tests saturation or rejection. Send several times more callers than the cap, hold accepted loaders, and observe rejections per policy. If 64 OS threads are too heavy for unit CI, run large bursts in an integration/stress suite and use 12–20 callers in unit tests—still well above the cap.

### 12.2. Test Zero Permit Leaks After Exceptions

~~~text
Arrange: 8 permitted source loads currently in-flight.
Inject: one loader throws RuntimeException.
Assert:
  active decrements in finally
  permit is returned
  another request is accepted afterward
  source_load_error metric increments
~~~

Omitting `finally` lets rare failures permanently "wedge" a bulkhead after days in production.

## 13. Per-Key Concurrency Limits Greater Than One

Not every system wants strictly **one** leader per key. Some workloads allow **up to $P=2$** executions per key to avoid one slow loader stalling all waiters (*hedged loads*, parallel source routes, adaptive concurrency):

~~~text
P = 1  -> strict per-key single-flight
P = 2  -> up to two concurrent loaders per key
G = 16 -> total loaders across all keys in JVM <= 16
~~~

Setting $P=2$ makes sense only with an **explicit reason**, because two loaders can read different source snapshots. Add version arbitration so a slow loader's v42 never overwrites a fast loader's v43.

### 13.1. Testing a Per-Key Limiter

~~~text
K1: 50 callers
K2: 50 callers
per-key max loaders P=2
global max loaders G=3
source gates hold accepted loaders

Assert throughout:
  L(K1,t) <= 2
  L(K2,t) <= 2
  L(K1,t)+L(K2,t) <= 3
  neither key starves if policy promises fairness
~~~

**Do not** assert `L(K1) <= 2` while ignoring the total; with 100 keys, total loads can still overwhelm the source. Fairness tests should also verify **progress**: K2 finishes at least one load within deadline while K1 traffic keeps arriving.

### 13.2. Hedging Does Not Mean Returning the First Response Regardless of Version

If two loaders for $K$ query primary v43 and replica v42, "first response wins" can return v42 despite `requiredMinVersion=43`. Tests must verify:

~~~text
Request requires minRevision=43.
Loader A returns v42 in 10 ms.
Loader B returns v43 in 100 ms.

Expected:
  v42 must be rejected for this request;
  no cache put of v42 under revision43 namespace.
~~~

### 13.3. Per-Key Semaphore Lifecycle

A `Map<K, Semaphore>` design leaks memory as millions of unique keys appear. If using a local per-key permit map, clean up once users/waiters reach 0 without removing a semaphore that still has waiters and accidentally creating a second semaphore for $K$ (breaking the cap). Test high key churn and verify registry memory returns to budget after operations finish.

## 14. Exception Propagation: One Loader Fails, Many Waiters

When the leader's source throws an exception, single-flight must decide:

- All waiters receive the current flight's **failure outcome**.
- The shared future completes exceptionally so nobody hangs indefinitely.
- The in-flight entry is cleaned up properly.
- Subsequent requests may **retry/reload** per policy (never cache exceptions arbitrarily long).
- Retries have a budget so one failure does not trigger a 100-load storm.

### 14.1. Testing Leader Errors

~~~text
1. Cold key K.
2. Start 16 callers; leader source pauses at latch.
3. Verify 15 joined (if coordinator exposes onFollowerJoined).
4. Release source via throwing SourceUnavailableException.
5. Assert all callers receive the exception/outcome per contract.
6. Assert source starts = 1 for the first flight.
7. Assert inFlightKeys = 0 after completion.
8. Send a new request for K once source recovers.
9. Assert the new request starts a fresh load rather than sticking on the old error.
~~~

### 14.2. What Must Never Happen?

~~~java
// Anti-pattern: loader fails yet shared future never completes.
try {
    return loader.call();
} catch (Exception ex) {
    log.error("failed", ex);
    return fallback; // forgot to complete the shared future
}
~~~

The leader finishes while followers hang forever. `Future.get(timeout)` catches this hang. Another anti-pattern is **caching null as `NOT_FOUND`** on a source timeout; distinguish confirmed absence from transient failures.

### 14.3. Source Failures Are Not Always Negative-Cached

| Source outcome | How to cache? | What tests must prove |
| --- | --- | --- |
| `FOUND(v43)` | May cache per TTL/freshness | Right version/scope |
| `CONFIRMED_NOT_FOUND` | Short negative cache if policy allows | Never equated with timeout |
| `TIMEOUT` | Never cache as "missing" | Bounded retries |
| `PERMISSION_DENIED` | Never coalesce across different users | Right key/authorization |
| `SCHEMA_INVALID` | Never cache unvalidated payload | Fail safely, emit metric |
| `SOURCE_UNAVAILABLE` | May use allowed stale LKG | Hard deadline and exception propagation |

### 14.4. When Callers Handle Exceptions Differently

Within one flight, leader and waiters may have **different deadlines, auth contexts, or `requiredMinVersion`**; do not force identical fallback behavior onto everyone. A shared load can produce a **reusable raw source snapshot**, yet each caller must enforce its own scope, version, and authorization before returning. If requests lack compatible semantics, they **must not coalesce under the same key**.

## 15. Timeouts: Flight Wait Time Differs From Source Timeout

There are at least three deadlines:

~~~text
HTTP caller deadline          : when must the request finish?
waiter wait deadline          : how long may a follower wait on the shared future?
leader source timeout         : how long may the upstream DB/Redis call run?
~~~

A late-arriving waiter may have only 30 ms left even though the leader was granted 200 ms. Waiting past 30 ms breaches the API SLA; yet cancelling a waiter **should not necessarily cancel the leader** when 99 other callers still need the result.

### 15.1. Testing Waiter Timeout While Leader Continues

~~~text
Arrange:
  leader begins K, source blocked by gate.
  follower joins K with a 30ms request deadline.
Act:
  follower stops waiting at deadline.
Assert:
  follower receives TIMEOUT/DEGRADED outcome.
  leader remains running and can finish for remaining callers.
  no second source load started solely from follower timeout.
  when source gate releases, result publishes if still fresh.
~~~

A custom single-flight calling unbounded `existing.get()` **fails** this contract; production needs `get(remaining, unit)` or non-blocking stages with timeout wrappers. Tests should **not rely solely on exact 30 ms wall-clock scheduling**: use a fake deadline clock or async test scheduler to avoid CI flakiness; integration tests measure real bounds with tolerance.

### 15.2. Leader Deadline and Source Cancellation

If the leader's HTTP caller expires while other waiters remain, the source load can continue on a dedicated budgeted executor; if the source task is tied to the request thread and gets cancelled, all waiters may fail. There is no universal answer: define **source task ownership**, max lifetime, cancellation/reference counting, and test it.

### 15.3. Never Unconditionally Delete a Flight on Timeout

~~~text
T0: Leader A starts load K (slow)
T1: coordinator local timeout -> remove flight K
T2: Leader B starts load K
T3: A completes late and writes old result
T4: B completes and writes new result
~~~

Timeout can let **two loaders overlap**, breaking "max 1 loader/key" unless fenced or explicitly permitted. If replacement is permitted by contract, tests must **define when the old leader loses permission to publish**; a follower timeout must never automatically release a source permit.

### 15.4. Deadline Propagation

A request with a 300 ms budget that spent 20 ms on auth and 10 ms on cache lookup must not grant the source a fresh 500 ms timeout. Propagate remaining deadline when queuing, waiting on flights, and calling sources. In tests, pass a nearly exhausted deadline and assert no pointless source query starts.

## 16. Cancellation: One Waiter Leaving Does Not End the Flight

With `CompletableFuture`, returning **the exact same future object** to multiple callers lets one caller calling `cancel(true)` **cancel every caller**. Production typically needs **per-subscriber wrappers** or protection around the shared future:

~~~text
Leader/source task -> shared internal future
Follower A        -> derived response stage A
Follower B        -> derived response stage B
Follower C        -> derived response stage C

Cancel B -> only B's response stage stops waiting;
            shared source continues for A/C.
~~~

### 16.1. Testing Cancellation Isolation

~~~text
1. Launch leader and 3 followers for key K.
2. Confirm followers joined.
3. Cancel follower B / trigger HTTP client disconnect.
4. Assert B is cancelled/terminated as designed.
5. Assert A/C keep waiting without exception.
6. Release source, verify A/C get right value.
7. Source starts == 1; in-flight registry cleaned.
~~~

### 16.2. When No Waiters Remain

If both leader and all callers cancel, the application may cancel the source to save resources **if the source supports cancellation** and cache warming is not desired. Still, cancelling a request does not automatically abort an already-sent DB query; driver timeouts, cancellation protocols, and source permit releases are required. Tests must distinguish **cancellation requested** from **source execution actually stopped**.

### 16.3. Cancellation Mid-Publish

If the last waiter leaves right as the leader receives v43, should cache put proceed? Follow policy; a version-valid cache fill helps subsequent requests, provided version validation is never bypassed. Test this race so completed futures are not removed erroneously and caches never end up with stale values.

## 17. `AsyncCache` and `AsyncLoadingCache`: Do Not Block the Event Loop

With Caffeine's async API, the cache holds `CompletableFuture<V>` or async loading semantics. Crucially, the same key must **share the underlying computation**, rather than launching $N$ HTTP/DB calls and caching only one outcome.

~~~java
AsyncLoadingCache<CourseCacheKey, CourseView> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> source.load(key), executor));

CompletableFuture<CourseView> future =
    asyncCache.get(new CourseCacheKey(17, 735, "vi", 42));
~~~

`source.load(key)` is a source adapter method with timeouts and typed outcomes; configure a bounded executor/pool rather than using the unbounded common pool for blocking DB calls in production. Verify async cache semantics and failure/cancellation handling against your Caffeine version.

### 17.1. Two Distinct Counts

~~~text
asyncCache.get(K) calls                  = 100
shared future / in-flight computation    = 1 (desired)
source.load(K) starts                    = 1
completed cache entries after load       = 1 (if success and valid)
~~~

Verify source starts using an `AtomicInteger` inside the async loader while a gate holds the future pending. Assert futures resolve with right values and zero duplicate loads. **Never** assume every caller receives the exact same future object reference if an abstraction/provider wraps stages.

### 17.2. `CompletableFuture` Cancellation

Do not assume `CompletableFuture.cancel(true)` reliably interrupts an in-flight DB query on the executor. With many subscribers, cancelling a shared future can break all waiters or cache state; test cancellation isolation and document expected behavior. To cancel callers independently, wrap derived response stages instead of returning the internal shared future directly.

### 17.3. Exceptionally Completed Futures

When an async loader fails, the future completes exceptionally and must not retain a failed flight indefinitely. Caffeine async caches handle failed computations per policy, yet tests should confirm that once the source recovers, `get(K)` retries loading per contract. Never write a custom cache that caches exceptional futures into a permanent outage.

### 17.4. Async Loaders Must Not Secretly Run Blocking I/O on the Event Loop

In Spring WebFlux/Reactor, blocking DB calls on event-loop threads spike latency for every request. Run blocking work on a dedicated executor/scheduler, bound concurrency, and test event-loop responsiveness. Naming an API `AsyncCache` **does not turn** blocking JDBC into non-blocking I/O.

## 18. Spring Cache `@Cacheable(sync=true)`: Boundaries to Verify

Spring Cache offers:

~~~java
@Cacheable(
    cacheNames = "courseDetailsV4",
    key = "@courseKeyFactory.key(#tenantId, #courseId, #locale)",
    sync = true
)
public CourseView loadCourse(
        long tenantId, long courseId, String locale) {
    return repository.loadCourse(tenantId, courseId, locale);
}
~~~

`sync=true` is a **request/hint to the cache provider** to synchronize cache-miss computation for the same key. Actual guarantees depend on the `Cache` implementation and version; it never creates a distributed lock across all Spring Boot instances automatically. With a Redis-backed `Cache`, check how the provider implements synchronized loading—never assume Redis acts as distributed single-flight from the annotation alone.

### 18.1. Limitations of `@Cacheable(sync=true)`

- Does not support `unless` under Spring Cache constraints.
- Requires Spring caching enabled (e.g., `@EnableCaching`) and calls routed through the proxy/interceptor.
- Self-invocation like `this.loadCourse(...)` typically bypasses caching advice.
- With sync loading, cache names/resolvers must match supported patterns; never assume multiple cache names work seamlessly with sync calls.
- Does not provide global source bulkheads, group generation fences, or automatic security freshness.

### 18.2. Integration Testing Through the Spring Context

~~~text
@SpringBootTest
@EnableCaching configured
Service bean injected from context (never constructed manually with new)
Cold cache name/key
16 parallel calls with exact same key, source blocked
Verify source invocation count, results, error paths
Repeat on the exact provider used in production
~~~

Testing against in-memory Caffeine and assuming `RedisCacheManager` behaves identically **proves nothing** about Redis semantics. If you build a custom two-tier composite/cache decorator, test your adapter directly.

### 18.3. Spring Proxy Self-Invocation Test

~~~java
// Inside the same bean:
public CourseView viaThis(long tenantId, long courseId) {
    return this.loadCourse(tenantId, courseId, "vi");
}
~~~

In standard proxy mode, internal calls bypass the caching interceptor. Tests should check source invocation counts via `viaThis` to detect bypasses. Never assume an externally proxied test result guarantees behavior across all AOP modes (AspectJ weaving has different semantics).

### 18.4. Authorization Must Sit Outside the Cached Method

If permission checks live inside `loadCourse`, cache hits skip the method and skip auth. Single-flight also shares results across callers; if keys omit user/tenant/audience, unauthorized sharing occurs. Test cross-tenant/cross-user denial and revocations even when cache hits; concurrency optimizations must never break isolation.

## 19. Redis L2 and Multiple JVMs: Local Tests Are Insufficient

Suppose 12 Spring Boot instances load the same hot key:

~~~mermaid
flowchart LR
    A["JVM A: local leader"] --> Redis["Redis L2 MISS"]
    B["JVM B: local leader"] --> Redis
    C["JVM C: local leader"] --> Redis
    D["JVM D: local leader"] --> Redis
    Redis --> DB["PostgreSQL: 4 loads without coordination"]
~~~

Caffeine inside each JVM coalesces 100 local callers into **one leader**, yet the cluster still launches **up to 12 leaders**, one per instance. To reduce cross-node duplication, add shared L2 snapshots, Redis leases/coordinators, or source admission budgets. Choice depends on duplicate load cost, throughput, consistency, and failure modes.

### 19.1. Minimum Multi-Instance Test

~~~text
12 independent application processes
Shared test Redis / test cluster
Shared DB test service with atomic source-call counter
One cold, versioned key K
Out-of-process barrier synchronizing request start time
Hold first source load in-flight long enough
Collect source starts per process and across the DB
Assert per system guarantee:
  Local-only single-flight: total starts may exceed 1.
  Distributed coordinator: starts stay within budget/contract.
  Source safety: total in-flight <= global cap if configured.
~~~

**Never** spin up 12 beans inside one JVM and call it "12 instances". They can accidentally share static registries, classloaders, or `CacheManager`s and yield false passes. Integration harnesses need **independent processes** or containers with separate identities, ports, and local caches.

### 19.2. Distributed Coalescing Does Not Have to Mandate "Exactly 1 DB Call"

Under crashes, failovers, and network partitions, many systems accept **at most a small bounded number of concurrent loaders** rather than promising exactly-once execution. If a lease owner dies mid-load, a new owner must take over; if the old owner merely paused, two executions may overlap. A practical contract is usually:

~~~text
At normal operation:
  aim for 1 source loader per key across cluster.
Under lease expiry / failure:
  duplicate loads may happen.
But:
  stale writes must be fenced,
  source concurrency must remain bounded,
  request availability/timeout policy must hold.
~~~

Never cite `sourceCalls == 1` in a happy-path test as proof of "exactly once under all failures".

## 20. Distributed Leases in Redis: Testing Ownership and Expiry

A common pattern:

~~~text
Acquire:
  SET lock:{K} ownerToken NX PX leaseMs

If acquired:
  recheck cache/version
  load source (bounded timeout)
  publish valid versioned result
  release lock only if token still matches

If not acquired:
  wait/backoff for cache value or owner outcome
  respect own deadline, avoid tight polling
~~~

`ownerToken` is an unpredictable random token distinguishing owners. Lock keys in Redis Cluster can use hash tags for atomic multi-key ops, while avoiding packing all tenants into one hot slot.

### 20.1. Testing Ownership: Old Owner Must Not Delete New Owner's Lock

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant R as Redis
    participant B as JVM B
    A->>R: Acquire lock K token=A, lease=1s
    Note over A: A pauses > 1s
    R-->>R: TTL A expires
    B->>R: Acquire lock K token=B
    B-->>R: B owns lock
    A->>R: Release only if token=A
    R-->>A: No-op (token mismatch)
    Note over B: B still owns lock
~~~

If release runs unconditional `DEL lockK`, A deletes B's lock. Tests must assert **token B remains intact** when A attempts release and that B finishes and releases its own lock cleanly.

### 20.2. Atomic Compare-and-Delete

Illustrative Redis Lua script:

~~~lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
~~~

Test owner-match, owner-mismatch, missing lock, and retries. Never do `GET lock` followed by `DEL lock` across two round trips; ownership can change between commands. Multi-key scripts/functions in Redis Cluster must obey slot co-location rules.

### 20.3. Owner Tokens Do Not Solve Stale Publishes

Even if A does not delete B's lock, A can still hit the DB or write stale data:

~~~text
T0 A acquires lease, reads source revision 42.
T1 A pauses, lease expires.
T2 B acquires lease, source now revision 43.
T3 B publishes cache revision 43.
T4 A resumes, attempts to publish revision 42.
~~~

If A executes `SET cache K v42` after T3, the cache regresses. Pair lock ownership with a **fencing token/epoch or `sourceVersion` compare-and-publish** at write time. **Never** allow stale writes just because A held a valid lock at T0.

### 20.4. Simulate Pauses Instead of Risky Sleeps

In real Redis tests, you can use short lease timeouts on the test instance while avoiding brittle `Thread.sleep(1001)` timing. A stable approach:

1. A acquires the lock and pauses at a test barrier.
2. Verify lock TTL, or use a coordinator fake clock for unit contracts.
3. In integration tests, **conditionally poll with generous deadline** until the lock genuinely expires rather than assuming after sleep.
4. B acquires and verifies token B.
5. Resume A, run release; assert B still owns the lock.

When the Redis provider/harness lacks a deterministic clock, classify this as a timing-tolerant integration test and run it separately with bounded harness retries—never turn it into a flaky unit test.

## 21. Fencing Tokens and Compare-and-Publish

A fencing token is a number that **increases monotonically with publish authority** or an ordered revision from an authoritative source. It differs from a random owner token: random UUIDs compare **equality**, whereas `>` compares which owner is newer.

~~~text
Lease owner A: token=randomA, fence=101
Lease owner B: token=randomB, fence=102

Result from A, fence=101 -> reject if current fence>=102.
Result from B, fence=102 -> accept if sourceVersion also valid.
~~~

**Important note:** Redis `INCR` as a fence can work in deployments with suitable durable state, yet Redis failovers, restores, or rollbacks can break monotonicity depending on persistence/replication settings. When correctness requires strict ordering, the fencing authority must be reliable with a recovery protocol. Never assume Redis `INCR` is automatically linearizable/durable across all failovers.

### 21.1. Testing Stale Publish Rejection

~~~text
Given:
  cache current sourceVersion=43, generation=8
  old loader A: sourceVersion=42, generation=7

When:
  A tries to publish after B has published v43/g8.

Then:
  Cache continues serving v43 under g8.
  Old generation g7 may linger physically until TTL,
    but new readers cannot select it.
  stale_publish_rejected_total increments.
~~~

### 21.2. Compare-and-Publish Must Check Conditions Atomically

~~~text
BAD:
  GET currentVersion -> 42
  (another writer updates to 43)
  SET value v42 under current key

GOOD concept:
  atomically verify currentGeneration/currentVersion
  before storing the candidate for the active namespace.
~~~

Use Lua/Redis Functions on co-located keys or immutable versioned entries + an authoritative pointer; the goal is **zero TOCTOU gap** between checking and publishing. Redis atomicity does not create a transaction across PostgreSQL; tests must obtain trusted `sourceVersion`s and handle read replica lag.

### 21.3. In Redis Cluster

If a script checks `versionKey` and writes `dataKey`, both must share a compatible hash slot for atomic multi-key execution. Hash tags co-locate keys yet risk hot slots. Never change hash-tag schemes solely to make a single-key test pass without evaluating traffic/slot skew.

## 22. Invalidation While a Loader Is Running

This is the most critical race in stampede protection:

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant W as Writer
    participant Cache as Cache L1/L2
    A->>DB: Read K revision 42
    DB-->>A: v42 (A paused)
    W->>DB: COMMIT revision 43
    W->>Cache: Invalidate K / bump generation 8
    A->>Cache: PUT v42 (late)
    Note over Cache: Must reject old generation/source revision
~~~

If the cache only runs `DEL K` without a generation/`sourceVersion` fence, Loader A fills v42 back after `DEL`. `SET NX` does not block writing into an emptied key. Without forcing **the exact T0–T4 ordering**, tests rarely catch this bug.

### 22.1. Testing the Race With Latches

~~~text
Arrange:
  source.Read(K) returns version42 yet pauses before cache put
  current generation=7

Act:
  Start reader A -> enters load K under generation7.
  Wait until source result v42 ready, A blocked before put.
  Writer updates source to v43 and commits.
  After-commit outbox consumer publishes generation8.
  New reader B gets v43 via versioned key or authoritative source.
  Release loader A to attempt its old cache put.

Assert:
  Current key/generation8 never serves v42.
  B and subsequent readers requiring minVersion43 receive >=43.
  Old loader cannot overwrite newer pointer/entry.
  No stuck single-flight remains after invalidation.
~~~

### 22.2. Testing Source Replica Lag

~~~text
T0 Primary DB commits version43.
T1 App/Redis pointer advances to generation8, minVersion43.
T2 Read replica still at version42.
T3 Loader C reads replica v42 for generation8.

Expected:
  C must not publish v42 under generation8.
  Adapter routes primary/waits for watermark or rejects.
~~~

"Read from source" does not imply "read sufficiently fresh". If validation checks `loadedAt=now` instead of `sourceVersion`, tests must catch that flaw.

### 22.3. Testing Late Invalidation Events

~~~text
Consumer receives revision43 event, applies generation8.
Consumer then receives delayed revision42 event.

Expected:
  current generation/revision stays at least 43.
  older event does not revert pointer or republish stale K.
~~~

Outboxes/event buses can redeliver duplicates or reorder during failures. Single-flight coalesces loads; it **does not solve ordering**—test both.

### 22.4. Testing Mutable Snapshots

If a leader returns a shared `List<Course>` and a follower mutates it, other callers see their result change mid-processing. Test defensive immutability/atomic swaps and version consistency; never cache mutable shared objects in Caffeine and let callers mutate them.

## 23. Coalescing by Key Group Rather Than a Single Key

A query cache may hold:

~~~text
search:t17:category42:sort=popular:p0
search:t17:category42:sort=popular:p1
search:t17:category42:sort=recent:p0
~~~

These keys differ yet share **dependency group** category 42. When that category is invalidated, many keys miss at once. **Per-key single-flight** coalesces each key individually, yet cannot prevent a **group-wide storm** across 1,000 distinct keys.

### 23.1. Testing a Group Burst

~~~text
1 group = category42
1,000 unique query keys (page/sort/filter)
100,000 requests following Zipf-like distribution
global source loader cap = 24
optional group cap = 8

Assert:
  per-key leader count <= contract
  per-group active <= 8
  global active <= 24
  hot category does not starve other critical groups
  no cross-tenant or cross-filter key collision
~~~

### 23.2. Group Permits Differ From Per-Key Permits

~~~text
per-key cap=1, group cap=8, global cap=24
100 unique keys in same category:
  at most 1 source load per specific key
  at most 8 source loads for all keys in this category
  at most 24 source loads across every group in this JVM
~~~

Apply group limits **to leaders, not every waiter**. If 500 callers for one hot key coalesced into one leader, they must not consume 500 group permits. Nor can a group cap replace a global cap: thousands of groups can be active simultaneously.

### 23.3. Fairness Across Key Groups

Keep group A busy with a continuous stream of requests, then send requests to group B; verify B still acquires global permits when policy promises fairness. Non-fair limiters can starve B if A immediately re-acquires permits. Fairness tests need deadline/progress signals and repeated workloads, not just max-concurrency assertions.

### 23.4. Group Membership Changes After Mutations

When a course moves from category 42 to 99, cached search results for **both old and new groups** can change. Coalescing tests should use proper group generations and prove a loader reading pre-mutation never refills old results. Never coalesce queries across two groups merely because filters/sorts/pages look similar.

## 24. Negative Caching and Multiple Callers Querying Non-Existent Keys

A hot key need not contain data. Bots or buggy clients can fire thousands of GETs for `courseId=999999`. If the source returns confirmed `NOT_FOUND` yet the service **never caches negative results**, every subsequent burst hits the source. Single-flight coalesces only overlapping callers within one load window; right after the flight ends, the next burst launches a fresh load.

### 24.1. Distinguishing Three Outcomes

~~~text
FOUND(course v43)       -> may cache value per TTL.
CONFIRMED_NOT_FOUND     -> may cache short bounded absent marker.
SOURCE_UNAVAILABLE      -> must never be cached as absent marker.
~~~

If caching null, specify whether null represents a **value sentinel** or "no mapping" in the provider. Caffeine forbids null values in standard cache loaders; Spring Cache handles nulls per manager/config. A typed `Result<Found, NotFound, Error>` or immutable sentinel avoids ambiguity.

### 24.2. Testing a Hot Missing Key

~~~text
N=100 concurrent requests K=missing-course.
source blocked, then returns CONFIRMED_NOT_FOUND.
Expected:
  overlapping callers share 1 source execution per scope;
  all return domain not-found, not source timeout;
  negative result cached only if policy allows;
  next request before short TTL does not reload;
  after CREATE course K, invalidation removes negative marker;
  next request returns FOUND v44.
~~~

### 24.3. Never Cache Errors as Negative

Test sources returning `timeout` or lagging replicas that do not yet see a newly created row. Never cache "not found" for long and hide a newly created course. If a source reports confirmed absent under replication lag, check source watermarks before negative-caching—especially when callers demand read-your-writes.

## 25. Stale-If-Error and Single-Flight: Load Reduction Never Permits Infinite Staleness

For public catalogs, you can keep an immutable last-known-good (LKG) snapshot with `loadedAt` and `hardExpiresAt`. During Redis timeouts or source overload, callers can receive an allowed stale copy **within the hard deadline**.

~~~text
T0 source snapshot v42 verified.
T0+30s softExpire -> refresh begins.
T0+31s N=100 callers same key:
  1 refresh leader, 99 callers may receive valid stale v42
  or wait depending on freshness policy.
T0+120s hardExpire:
  must no longer return v42.
~~~

### 25.1. Testing Stale-While-Refresh

1. Fake clock at `T0+31s`, snapshot v42 still inside the allowed stale window.
2. 100 callers arrive while loader v43 is held.
3. Assert **refresh source starts** stays within limit.
4. Callers permitting stale receive v42 promptly (without blocking on the shared future) if contracted.
5. Callers requiring `minVersion=43` wait for v43 or fail at deadline—never receiving v42.
6. Release source; assert v43 publishes atomically with no mixed payloads.

### 25.2. Testing Hard Expiry

Advance fake clock to `T0+120s` and inject a source timeout. Assert v42 is **never** returned even though Caffeine still holds the object physically. Never extend freshness when copying from Redis L2 to L1 or upon a fresh GET.

### 25.3. Authorization Must Never Be Coalesced Into Stale Results

A cached `ALLOW` permission at v42 may already be revoked; 100 callers asking simultaneously does not authorize serving a stale `ALLOW`. Test authorization **outside shared cache methods** and ensure requests enforce current scope/permissions. High hit ratio is never an excuse to relax correctness contracts.

## 26. Metrics: Proving Coalescing Without Unbounded Cardinality

| Suggested metric | Interpretation | Appropriate labels |
| --- | --- | --- |
| `cache_lookup_total` | GET attempts/HIT/MISS/ERROR/BYPASS | family, tier, outcome |
| `singleflight_leader_started_total` | Flight leaders genuinely started | family, group class |
| `singleflight_follower_join_total` | Requests joining an active flight | family, group class |
| `singleflight_flight_active` | Currently active flights | family |
| `singleflight_waiter_active` | Currently waiting callers | family, group class |
| `singleflight_wait_duration_seconds` | Wait latency for leader | family, outcome |
| `singleflight_exception_total` | Flights ending in failure | family, error class |
| `singleflight_cleanup_error_total` | Abnormal registry cleanup | family |
| `source_loader_started_total` | **Actual** DB/source executions | family, query class |
| `source_loader_duration_seconds` | Source duration | family, outcome |
| `source_loader_inflight` | Concurrent source loads | source class |
| `source_loader_peak_inflight` | Window peak if measured accurately | source class |
| `loader_bulkhead_rejected_total` | Rejected leaders | family, reason |
| `loader_bulkhead_wait_seconds` | Time waiting for permit | source class |
| `loader_per_key_limit_rejected_total` | Per-key capacity rejections | group class |
| `cache_stale_publish_rejected_total` | Old loaders blocked by version fence | family, source role |
| `cache_invalidation_lag_seconds` | Commit → readers apply new version | family |
| `cache_source_fallback_total` | Cache errors falling back to source | family, outcome |
| `http_request_duration_seconds` | Endpoint p95/p99 | route template |
| `db_pool_wait_seconds` | DB contention from miss/load storms | pool/source |

Metric names are **suggestions**, not built-in defaults across Caffeine/Spring/Redis versions. Instrument precisely where **requests join flights**, **leaders start sources**, and **sources finish**.

### 26.1. Coalescing Ratio

Over a sufficiently uniform measurement window:

$$
\text{CoalescingRatio}
  =1-\frac{\text{source loader starts}}{\text{cache miss requests eligible for load}}.
$$

For example, 1,000 miss requests on shared keys producing 40 source loads:

$$
1-\frac{40}{1000}=96\%.
$$

This ratio **cannot be interpreted in isolation** if misses include negative caches, source bypasses, retries, rejections, or non-source cache fills. Report `eligible misses`, `follower joins`, `source starts`, `rejections`, and the window separately.

### 26.2. "Exactly One Source Load" Differs From "One Database Query"

A single loader may run **two SQL SELECTs**, or retry a query. `source_loader_started_total` counts loader invocations, whereas DB query count can be higher. Tests and capacity planning must monitor **loader starts, DB query QPS, pool wait, and query duration**; single-flight coalesces loaders, yet each loader can still be expensive.

### 26.3. Never Put Raw Keys in Metric Labels

~~~text
OK:
  cache_family=courseDetailsV4
  group_class=course_detail
  result=leader|follower|rejected

NOT OK:
  cache_key=course:tenant17:studentEmail@example.invalid
  user_id=123456
  request_query=fullText...
~~~

To investigate a specific hot key, use **bounded top-K samples or opaque aliases** in restricted diagnostics—never generate Prometheus series per key. Even an HMAC alias explodes cardinality if emitted per user.

### 26.4. Counters and Gauges Must Have Clear Units

`singleflight_follower_join_total` counts **requests that joined**, not active waiters. `singleflight_waiter_active` is a gauge of **currently waiting callers**, incremented/decremented inside `try/finally`. Timeouts or cancellations must never leave the gauge stuck positive.

### 26.5. Measure Latency Under Coalescing

Single-flight can cut DB calls by 99% while forcing 99 followers to wait on a slow 2-second leader. Measure:

~~~text
leader source duration p95/p99
follower wait duration p95/p99
HTTP endpoint p95/p99
source throughput/DB pool wait
timeout/rejection rate
~~~

A system that slashes source QPS while blowing latency-sensitive p99 may still fail its goal. You may need valid stale-if-error, fenced hedged loads, or deadline-aware fallbacks depending on contract.

## 27. Quantitative Load and Capacity Calculation

Suppose one hot key receives **5,000 requests/s**, expires simultaneously, and source loading takes 200 ms:

- If 100% of requests hit the source over 200 ms, roughly $5{,}000 \times 0.2 = 1{,}000$ requests arrive while the source runs.
- If local single-flight coalesces all callers inside one JVM, only **one source loader** runs for that key in that JVM, alongside waiter tasks/continuations.
- Across 20 independent JVMs, each can open one loader—total **up to ~20** if traffic hits all JVMs without L2 coordination.
- If every source load takes 200 ms, concurrency comes from more than one hot key: 1,000 distinct keys can launch 1,000 loaders without a global cap.

These numbers assume an idealized uniform traffic model with a fixed 200 ms hold; real arrival bursts, L1 hits, Redis L2 hits, invalidations, retries, and cancellations alter outcomes. **Measure actual source starts and peak in-flight.**

### 27.1. Little's Law to Sanity-Check Source Capacity

$$
L=\lambda W
$$

With 500 loader starts/s and mean execution $W = 0.1$ s, average in-flight loads are $L = 50$ in steady state. Do not treat 50 as an automatic safe cap; latency variance, DB pool contention, and arrival bursts drive peaks much higher.

### 27.2. Per-Key Budgets vs Global Budgets

~~~text
per-key P=1
group cap B=8
global cap G=24
source connection pool = 40 connections
~~~

Capping cache fallback at 24 source loads illustrates reserving pool capacity for writes and critical operations. **A per-JVM cap of 24** does not mean 20 JVMs share a 24 cap; total concurrency can hit 480. Plan capacity system-wide including autoscaling.

### 27.3. Waiters Consume Resources Too

Coalescing 5,000 callers onto one shared future cuts DB load, yet blocking 5,000 **platform threads** in `Future.get()` still exhausts HTTP thread pools and memory. In async/reactive stacks, use non-blocking waits and request deadlines. Monitor `waiters_active`, queue depth, thread-pool saturation, and memory pressure.

### 27.4. Why Not Simply Raise Cache TTL?

Raising TTL from 20 seconds to 10 minutes reduces miss frequency while making course status, category membership, or permissions stale. Single-flight and bulkheads manage **load during reloads**, whereas TTL, freshness, and invalidation govern **when data is valid to serve**. The two are related yet non-interchangeable.

## 28. Stress Testing: Realistic Workloads Over Raw Thread Counts

A meaningful load test specifies **key and mutation distributions**, not just total RPS:

~~~text
60% requests: top 10 hot keys (Zipf-like skew)
25% requests: 1,000 warm keys
10% requests: 100,000 cold keys
 5% requests: confirmed absent keys

Events:
  periodic TTL expiry
  category publishes causing group invalidation
  Redis L2 30s partial outage
  application rolling restart
  source read replica lag
~~~

These proportions are illustrative; derive real workloads from anonymized/bounded production aggregates without exporting raw user keys to test clusters. Test **steady state, cold starts, expiry cliffs, invalidation storms, and recovery**.

### 28.1. Load Profiles

| Profile | Goal | Success signal |
| --- | --- | --- |
| **All same key** | Single-flight effectiveness | Source starts ~1 per active flight in scope |
| **All distinct keys** | Global bulkhead | Source peak ≤ G, proper rejections/queuing |
| **Few hot + many cold** | Fairness | Cold/important keys do not starve |
| **Hot key expires** | Stampede protection | Bounded refresh, p99 within SLO |
| **Many keys expire together** | TTL jitter/source capacity | No DB connection storm |
| **Group invalidated repeatedly** | Churn/version correctness | No stale fill, bounded loaders |
| **Redis unavailable** | L2 failover & load shedding | Source budget and auth stay intact |
| **Source slow/timeout** | Cleanup/waiter policy | No infinite waits or permit leaks |
| **Partial JVM crash** | Distributed recovery | New owner liveness, old owner fenced |
| **Rolling deploy** | Cross-version key schema | No mismatched DTO/revision sharing |

### 28.2. Never Test Throughput Alone

Collect at least:

~~~text
offered requests/s, admitted/s, completed/s, rejected/s
end-to-end response p50/p95/p99, timeouts
source loads/s and total DB queries/s
per-key/per-group/global max in-flight
follower wait p95/p99
Caffeine L1 hit, Redis L2 hit/error/bypass
stale read/source-version violations
Redis CPU/network and PostgreSQL pool wait
JVM heap/GC/thread pool, queue length
~~~

If a service rejects 90% of requests, source throughput looks low and **success** p99 looks artificially clean—while user experience fails. Report **offered vs admitted vs successful** alongside tail latency and error rates.

### 28.3. Coordinated Omission

A load generator that sends the next request only after the previous one completes throttles offered load during server stalls, masking real queuing latency. To evaluate stampedes under peak load, consider **open-loop offered load** or workload replay, measuring queuing and dropped requests to avoid coordinated omission.

### 28.4. Separate Warm-Cache and Cold-Cache Runs

Warm-cache benchmarks show high hit ratios without testing cold misses. Every run should document:

~~~text
Cache initially empty/warm?
TTL distribution?
Source current revision?
Number of app instances?
Redis primaries/replicas topology?
Key popularity distribution?
Concurrent load limit configuration?
~~~

Never compare p99 of a pre-warmed run against a cold-start run and claim one single-flight implementation is faster.

### 28.5. Safe Fault Injection

In authorized test environments, use test-controlled network fault proxies or fake sources to induce timeouts, disconnects, slow responses, lease expirations, and node restarts. **Never** run `FLUSHALL` on production Redis or kill production DBs to prove correctness. Isolate Redis test namespaces and synthetic data.

## 29. Test Matrix for Request Coalescing and Concurrency Limits

| Case | Setup | Mandatory assertion |
| --- | --- | --- |
| Cache warm, same key | 100 callers, K present | 100 valid results, source loads = 0 |
| Cache cold, same key | 100 callers, leader blocked | Local source starts ≤ 1 and all finish |
| Follower joined | Custom hook on registry | $N-1$ followers join before release |
| Cache cold, two keys | 50 callers K1, 50 K2 | One loader/key; K2 not needlessly blocked by K1 |
| 100 unique cold keys | Start barrier | Global cap never exceeded |
| Same key, diff tenants | `t17:course735` and `t18:course735` | Never share wrong futures/results |
| Same key, diff locales | `vi` and `en` differ | Key semantics clearly separated |
| Same key, diff revisions | Required v42 vs v43 | Never serve v42 for v43 |
| Same key, different auth | Permitted vs denied users | Auth runs outside cache hit/shared loader |
| Mutable key | Key object mutates field | Immutable identity, no registry leak |
| Source fast | Loader finishes very quickly | No leaked future/permit; subsequent hit works |
| Source slow | Loader blocks long | Waiters have deadlines, no hangs |
| Source throws | One leader, $N$ waiters | All get error outcome, cleanup runs |
| Retry after exception | Source recovers | New flight permitted |
| Confirmed `NOT_FOUND` | Hot absent K | Negative caching per policy |
| Source `TIMEOUT` | $N$ callers | Never turn timeout into `NOT_FOUND` |
| Cancellation one follower | Follower B leaves | A/C still receive shared load |
| Cancellation all callers | No subscribers remain | Cancel/retain source per contract; permits released |
| Waiter timeout | One waiter short deadline | Waiter times out; leader continues if needed |
| Leader timeout | Lease/source timeout | Map/future not retained forever |
| Loader replacement | A expired, B starts | Old result cannot overwrite |
| Per-key $P=2$ | 50 callers K | Max active(K) ≤ 2 |
| Per-group $B=8$ | 1,000 keys same category | Max group active ≤ 8 |
| Global $G=24$ | Many groups/keys | Max global active ≤ 24 |
| Saturation fairness | Hot K1, cold K2 | K2 makes progress per policy |
| Queue overflow | Overload | Bounded queue/rejection, no OOM |
| Bulkhead exception | Loader throws | Permits returned, gauge returns to 0 |
| Bulkhead cancellation | Source task cancelled | No permit leaks |
| Caffeine sync get | Real Caffeine provider | Source count, result, error semantics |
| Caffeine async get | Pending async future | Shared computation and completion |
| Async future cancelled | One subscriber cancels | Does not break independent callers |
| Spring `sync=true` | Call through Spring proxy | Same-key coalescing in provider |
| Spring self-invocation | `this.cachedMethod()` | Detects bypassed caching advice |
| Spring multiple `CacheManager`s | Caffeine/Redis | Right manager/caching path selected |
| Redis L2 shared value | Multiple processes | Shared cache hit/fill works |
| Local-only vs distributed | 12 JVMs cold K | Never assume cluster `sourceStarts == 1` |
| Distributed lease acquired | A leader, B waiter | B opens no extra loader beyond contract |
| Lease expires mid-load | A paused, B acquires | Liveness and stale-publish fencing |
| Old owner release | Token A differs from token B | A never deletes B's lock |
| Lock server disconnect | Uncertain acquire outcome | Never publish with invalid owner/fence |
| Redis failover | Cluster state recovery | Revision/fence never regresses against contract |
| DB read replica lag | Primary v43, replica v42 | Never store v42 under revision 43 |
| Invalidation after read | A reads v42, writer v43 | Never stale-fill active generation |
| Event duplicated | Rev43 twice | Idempotent, no infinite fanout loop |
| Event reordered | Rev44 before rev43 | Keeps newer version |
| Source schema error | Invalid DTO | Never cache unvalidated result |
| L1 stale allowed | Catalog within hard age | Serve stale per policy, bounded refresh |
| L1 stale not allowed | Permissions/payments | Reject/authoritative source, no stale |
| Synchronized TTL | Thousands of keys expire | Source budget and miss burst within SLO |
| Group generation churn | Many writes in group | Source cap and consistency |
| Hot key p99 | 99 waiters and 1 slow leader | Measure p99 accurately, not only source QPS |
| Metrics cardinality | 1 million unique keys | Never spawn 1 million time series |
| Telemetry exporter outage | Metrics backend down | Hot path never blocks indefinitely |
| Rolling deploy | Key schema v4/v5 | Never share mismatched DTOs/revisions |

### 29.1. Separating Test Layers

| Test level | Tools used | Proves | Does not prove |
| --- | --- | --- | --- |
| Unit contract | Fake clock, fake source, latches | State machine, cleanup, policy | Real Redis/network |
| Component | Real Caffeine/Cache port | Per-JVM behavior | Cross-JVM coordination |
| Spring integration | `ApplicationContext`, proxies, `CacheManager` | Interceptors/`sync`, lifecycle | Full Redis failover |
| Redis integration | Redis test container, real client | GET/SET/lease scripts, TTL | Production cluster topology/capacity |
| Multi-process | $N$ app processes, shared Redis, DB counter | Distributed duplicate loads | All production failure modes |
| Load/chaos | Representative traffic + fault injection | SLOs, source headroom, recovery | Formal proof of linearizability |

### 29.2. Test Observability

Do not assert source call counts alone. A thorough test records:

~~~text
offeredRequests = 100
acceptedRequests = 100
leaderStarts = 1
followersJoined = 99
maxSourceInFlightForK = 1
maxGlobalSourceInFlight = 1
completedSuccess = 100
completedFailure = 0
waiterLeak = 0
inFlightRegistryKeysAfter = 0
cacheEntrySourceRevision = 43
~~~

These are expected values for **one specific test** that genuinely forced all followers to join; do not treat them as default targets for every workload. When deadlines/cancellations apply, outcomes must sum across successes, errors, rejections, and cancellations.

### 29.3. Checking "Not Many Source Calls" Alone Is Insufficient

An implementation returning one cached value from the **wrong tenant** to every caller also achieves `sourceStarts = 1`. Tests must combine:

- Identity isolation.
- Freshness version/generation.
- Authorization.
- Success/error outcomes.
- Throughput/p99 and load bounds.
- Registry/permit cleanup.

## 30. Hands-On Scenario: 12 JVMs and One Hot Course

An endpoint `GET /api/tenants/17/courses/735` has:

- **12 JVMs**, each with a Caffeine L1 and a local single-flight registry.
- **Shared Redis L2**, without a distributed loading lock.
- PostgreSQL primary + replica, where the replica may lag.
- Current key `course-detail:v4:tenant17:735:vi:rev42`.
- **6,000 GET/s** for this course during registration opening.
- Caffeine L1 TTL 30 seconds; Redis L2 TTL 90 seconds.
- One source load building the DTO takes **200 ms** under high load.
- Multiple instances can expire nearly simultaneously after deployment.
- Team caps **1 loader/key/JVM** and global source cap **16 leaders/JVM**.
- Read-your-writes policy forbids returning rev42 to callers requesting `minVersion=43` after rev43 publishes.
- After an update, writer commits DB rev43 and an event bumps generation; Loader A had read v42 and paused before cache put.

The team currently has one test:

~~~java
assertEquals(
    service.getCourse(735),
    service.getCourse(735));
verify(repository, times(1)).loadCourse(735);
~~~

This test passes, yet during a Redis timeout the database spikes to 9,000 queries/s and API p99 hits 1,500 ms. Some requests even receive rev42 after rev43 published.

### 30.1. Questions

1. Why does the sequential test above fail to prove single-flight?
2. Design a test with 100 callers on key $K$ using a start barrier, source gate, and outcome verification.
3. How do you prove **99 followers joined in-flight** rather than hitting cache after the loader finished?
4. If each of the 12 JVMs coalesces $K$ into one loader, how many source loads can run concurrently without distributed coordination?
5. At 6,000 GET/s and 200 ms source duration, roughly how many requests arrive while one source load runs?
6. Does per-key limit = 1 keep total in-flight source loads ≤ 16 when 1,000 unique keys miss together?
7. With cap 16/JVM across 12 JVMs, why can we not assume a cluster cap of 16?
8. If a leader times out at `T0+100ms`, removes the in-flight entry, and lets another loader start, what is the risk?
9. If Redis lock A expires and B holds a new token, why is A calling `DEL lockK` a bug?
10. Why does compare-and-delete on owner tokens **still not** prevent v42 from overwriting v43?
11. How must you test the case where DB primary has v43 while replica stays at v42?
12. A follower has a 50 ms deadline while the leader takes 200 ms. Should the source be cancelled for the remaining 99 callers?
13. If the value is an immutable public DTO, how can stale-if-error apply? What changes if it is a revoked access permission?
14. Which metrics prove effectiveness and catch starvation/permit leaks?
15. Outline a test plan covering Caffeine, Spring `sync=true`, cross-process Redis, and failure/lease recovery.

### 30.2. Suggested Answers

**1.** Call 1 misses and fills the cache; call 2 hits. With zero overlap or waiters, it verifies only cache-hit logic.

**2.** Start with a cold cache, 100 tasks with `ready`/`start` latches, a fake source pausing at `entered`/`release`, then assert `source starts <= 1`, all futures return matching `courseId`/`revision`, zero deadlocks, and cleanup. All `await`/`get` calls have timeouts and release in `finally`.

**3.** Add an `onFollowerJoined` hook in the registry right after `putIfAbsent` sees an existing flight. Hold the source blocked until the callback counts 99; on native Caffeine without such a hook, verify source counts, results, and stress runs rather than claiming 99 explicit joiners.

**4.** Up to **12 source loads**, one leader per JVM, if all 12 JVMs suffer cold misses simultaneously. Redis L2 hits or timing differences may lower it; a local guarantee is not a global guarantee.

**5.** $6{,}000/\text{s} \times 0.2\text{ s} = 1{,}200$ requests in an idealized 200 ms window, before accounting for L1/L2 hits and arrival distribution.

**6.** No. 1,000 distinct keys can launch 1,000 leaders without a global bulkhead. With global cap 16/JVM, at most 16 leaders run per JVM while others queue or reject per policy.

**7.** 12 instances each capped at 16 permit a theoretical **total of 192** concurrent source loads without distributed coordination or global quotas. HPA scaling increases that ceiling further.

**8.** Loader A may still be running after the flight is removed; Loader B starts a second load, breaking the per-key cap and risking out-of-order writes of v42/v43. Add source cancellation/fencing/ownership rules and test late completion.

**9.** A's lease expired and B owns the lock. Unconditional `DEL` by A deletes B's lock; use **atomic** compare-and-delete by `ownerToken`.

**10.** Owner tokens protect only lock release. A can still write v42 without holding the lock—especially after a pause. Enforce `sourceVersion`/generation/fencing at cache publish time.

**11.** Commit primary rev43, keep replica at rev42, ask loader for `minVersion=43`, and attempt to publish v42. Assert rejection, primary routing/watermark wait, or consistency failure; never cache v42 under the rev43 key.

**12.** Not by default. Followers have individual deadlines; cancel the follower's response stage while letting the shared source continue for other waiters. Test cancellation isolation and zero permit leaks.

**13.** Public DTOs can serve stale inside the soft-to-hard window per policy with `sourceRevision` and `hardExpiresAt`; revoked permissions must never return stale `ALLOW` arbitrarily. Run authorization on a path that always executes.

**14.** Leader starts, follower joins, per-key/global peak in-flight, wait duration, actual source loads, DB pool wait, timeouts/rejections/cancellations, post-cleanup registry size, stale publish rejections, p95/p99, and freshness violations—using bounded labels for keys/tenants.

**15.** Unit: deterministic latches, errors/timeouts/cancellations/fences; Component: Caffeine sync/async; Spring integration: proxy/`CacheManager`/`sync=true`; Redis integration: token CAS/TTL/leases; multi-process: 12 JVMs/DB load counter; chaos/load: Redis outage, leader crash, expiry storm, source lag, recovery. Measure both performance **and correctness**.

## 31. Runbook When Coalescing Cannot Save the Database

### 31.1. Detection

1. Identify the hot route/cache family and current cache hit/miss/error rates across L1 and L2.
2. Compare leader starts/s, follower joins/s, source loads/s, and in-flight/queue gauges.
3. Find key groups experiencing miss bursts, synchronized TTLs, generation churn, or oversized values.
4. Inspect PostgreSQL QPS, pool wait, query duration, CPU/IO, and API p99/503s.
5. Correlate with recent deployments, Redis outages, or invalidation spikes.

### 31.2. Protecting the Source

1. Confirm global bulkheads/rate budgets are active on **every instance**.
2. Do not crank up retries during Redis timeouts; engage circuit breakers and bounded fallbacks.
3. Enable scoped local single-flight for hot keys; ensure followers never hold source permits.
4. If the source remains overloaded, shed/degrade read endpoints permitted by the API contract.
5. Never serve stale permissions or data past hard freshness just to keep returning 200.

### 31.3. Root-Cause Triage

~~~text
Source starts roughly equal miss requests?
  -> single-flight not applied / keys not canonicalized.

Source starts ~ JVM count for a single key?
  -> local single-flight working; evaluate cross-JVM coordination.

Source starts low yet DB QPS high?
  -> loader executes multiple queries/retries or unrelated workload exists.

Source active <= cap yet p99 high?
  -> wait queues, slow leaders, deadlines/hedging.

In-flight registry fails to drop after errors?
  -> cleanup / future completion bug.

Late v42 served after v43 invalidation?
  -> missing generation/sourceVersion fencing.
~~~

### 31.4. Recovery and Canary

1. Pick a mitigation with a measurable hypothesis (key normalization, per-key single-flight, global bulkhead, invalidation scope, TTL jitter, source query tuning).
2. Canary on one cache family or tenant tier, tracking per-group metrics and freshness signals.
3. Compare source QPS, in-flight, p99, error rates, memory/GC, and violations before vs after.
4. On Redis recovery, reconcile generations/versions before warming hot keys; ramp controllably.
5. Roll back if throughput improves while `sourceVersion`/authorization breaks or cold groups starve.

### 31.5. What Never to Infer From One Metric Alone

High hit ratio does not prove coalescing. `sourceStarts = 1` does not prove 99 waiters did not hang. Low DB CPU does not prove you are not rejecting too many requests. An existing Redis lock does not prove an old owner cannot write stale data. **Only combining outcomes, concurrency, latency, scope, and versions gives the full picture.**

## 32. Designing Tests That Do Not Flake on CI

Concurrency tests flake due to OS schedulers, CPU quotas, GC, or container limits. The cure is not "add sleeps until green", but **controlling execution order** and separating unit from integration suites.

### 32.1. Table of Required Synchronization Points

| Signal name | When emitted | What it verifies |
| --- | --- | --- |
| `ready` | Task scheduled by executor and about to start | $N$ callers present |
| `start` | Test releases all tasks together | Shared contention window |
| `sourceEntered` | Leader entered real source | Cold source load started |
| `followerJoined` | Follower observed existing flight | Shared in-flight computation |
| `sourceRelease` | Test lets source return or throw | Ordered flight completion |
| `invalidationApplied` | New generation/epoch published | Old publisher must be fenced |
| `sourceLoadFinished` | Loader exited `finally` | Permits/counters cleaned up |

Add only necessary hooks; adding heavy synchronization into production adapters complicates code and hurts performance. Keep test hooks on fake sources/coordinators or non-blocking metrics callbacks.

### 32.2. Every Wait Has a Bound

~~~java
assertTrue(ready.await(5, TimeUnit.SECONDS));
assertTrue(sourceEntered.await(5, TimeUnit.SECONDS));
assertEquals(expected, resultFuture.get(5, TimeUnit.SECONDS));
~~~

Timeouts make CI fail loudly instead of hanging. Still, 5 seconds is a **test-environment guard**; if slow runners hit timeouts, tune timeouts by profile and capture diagnostics before changing thresholds. Never write tests requiring an event within 5–10 ms of OS scheduling.

### 32.3. Cleanup and Exceptions in `finally`

~~~text
try:
    start all callers
    assert concurrent behavior
finally:
    release all source gates
    cancel pending futures
    close/shutdown executors
    await executor termination with timeout
    close Redis/test resources
~~~

If a test fails before `start.countDown()` or `sourceRelease.countDown()`, tasks may wait indefinitely. Release both gates in `finally`. For Redis lease tests, clean up **only test-owned keys/namespaces**, never the whole server.

### 32.4. Never Reuse Another Test's Cache

Unit tests construct fresh `CacheManager`s or delete test-owned keys; integration tests use unique namespaces/versions. Never depend implicitly on test execution order or shared suite-wide `ApplicationContext` state.

### 32.5. Stress vs Deterministic Tests

- **Deterministic unit tests:** test state machines, cancellations, errors, fencing, cleanup.
- **Component tests:** Caffeine/async provider behavior with latches/barriers.
- **Spring integration tests:** proxies, `CacheManager`, `sync=true`.
- **Multi-process Redis integration:** leases, failover, source starts across instances.
- **Load/chaos tests:** offered load, p99, jitter, source capacity, partial failures.

If a race surfaces once in 10,000 stress iterations, extract a **deterministic barrier schedule** into the fast regression suite instead of keeping a flaky stress test in CI.

### 32.6. Never Use Sleep to Establish Correctness

Latency remains a test variable in real environments, yet:

~~~text
Right: latch/barrier determines "loader A read v42",
       then writer publishes v43, then release A.

Poor: Thread.sleep(10) hoping A reads before B.
~~~

Fake clocks also test deadlines/TTL/soft-expiry without waiting real minutes. For Redis TTL or network timeouts, integration tests can use real time paired with **observable conditions** and tolerances.

## 33. Checklist Before Declaring Coalescing Production-Ready

~~~text
SCOPE AND KEY IDENTITY
Distinguished local single-flight, per-key limit, global bulkhead, and distributed lease?
Key includes tenant, locale, projection, authorization scope, and schema/revision?
Key factory canonicalizes semantically equivalent inputs into identical keys?
Never coalesces results across different users/tenants/permissions?
Single-flight registry uses immutable keys with proper equals/hashCode?

BASIC CONCURRENCY TESTS
Test starts with a genuinely cold key, not warmed by an earlier test?
Uses start barrier and source gate for reproducible concurrent misses?
Measures source loader starts right at the source boundary?
If claiming N-1 followers joined, is there a registry-level hook?
All futures complete/fail with timeouts and result assertions?
Loader failures complete the shared future exceptionally?
In-flight registry returns to 0 after success, failure, and cancellation?
Tested single key and many distinct keys separately?
Does K1 blocking still let K2 proceed when permits remain?
Measures both per-key and global maxActive?

CONCURRENCY LIMITS
Per-key cap P never exceeded at any test instant?
Group/source caps independent of per-key cap?
Only leaders hold source permits, never waiters?
Global cap accounts for JVM count and HPA scaling rather than single instances?
Queues bounded in size and wait time with explicit reject/degrade behavior?
Tests apply enough pressure to hit caps rather than accidentally observing low peaks?
Permits and gauges return cleanly on source exceptions and cancellations?
Continuous hot keys do not starve other keys against policy?

ERROR, TIMEOUT AND CANCELLATION
Source timeouts separated from confirmed NOT_FOUND?
Negative cache has TTL/invalidation and never caches transient errors?
Waiter timeouts have deadlines independent of leaders?
Cancelling one follower does not cancel the shared source for other callers?
Leader death/cancellation wakes waiters or permits takeover per protocol?
Timed-out/replaced flights block old loaders from publishing stale data?
Every deadline/await/gate in tests has a timeout to prevent CI hangs?
Retries have a bounded budget without triggering 100 loads after one failure?

CAFFEINE AND SPRING CACHE
Caffeine Cache.get tested on the actual deployed provider/version?
AsyncLoadingCache tested for in-flight futures, exceptions, and cancellation?
Blocking source calls dispatched on a dedicated executor/scheduler?
Spring @EnableCaching and @Cacheable(sync=true) verified through real proxy?
Tests catch self-invocation bypassing advice?
Avoided combining sync=true with unsupported unless clauses?
Multiple CacheManagers explicitly selected without mistaking CompositeCacheManager for L1/L2?
Single-flight/caching separated from authorization checks on cache hits?

REDIS AND DISTRIBUTED
Tested across real multi-process instances, not just multiple beans in one JVM?
Measured cluster-wide source loads rather than local calls alone?
Lease acquire uses random owner tokens and appropriate TTL?
Lock release uses atomic compare-and-delete on owner token?
Expired old owners never delete a new owner's lock?
Distinguished owner tokens from monotonic fencing/source revisions?
Under Redis failover/restore, fence/epoch cannot regress against policy?
Cache publish validates sourceVersion/generation atomically?
Read replica lag never puts v42 under v43 namespace?
Redis Cluster multi-key scripts respect slots without hot-slot skew?
Never treats distributed locks as exactly-once proof under all failures?

INVALIDATION AND FRESHNESS
Orchestrated loader reading v42 paused before v43 commit and completing after invalidation?
Old generation never overwrites active pointer/value?
Duplicate/out-of-order events reconciled by revision?
Stale-if-error limited to approved families within hard deadlines?
Permissions/sessions/critical quotas never serve arbitrary stale ALLOWs?
Cached values use immutable DTOs and consistent snapshot revisions?
Data source/replica routing satisfies minVersion/read-your-writes?

OBSERVABILITY AND CAPACITY
Metrics leaderStarted, followerJoined, actualSourceLoads have clear units?
Tracks per-key/per-group/global peak active and DB pool wait?
Measures follower wait duration, API p95/p99, and rejection/cancel rates?
Raw keys/PII/tokens excluded from metric labels and traces?
Tested 1 million keys so cardinality/registry memory stays bounded?
Global source load controlled across Redis outages and rolling deploys?
Load tests report offered vs admitted vs completed, avoiding coordinated omission?
CI concurrency tests clean up in finally, use bounds, and use fake clocks where appropriate?
Benchmarked before/after for both load and correctness/freshness?
Canary, rollback, dashboards, and hotspot runbooks ready?
~~~

## 34. Conclusion

**Testing request coalescing and same-key concurrency limits** does not end at verifying a cache hit or counting one repository call across two sequential requests. Real tests must **generate genuine contention**, hold loaders mid-flight, confirm followers join the flight, and check **every caller outcome, source execution count, peak concurrency, exceptions, timeouts, cancellations, and cleanup**.

Within one JVM, Caffeine `Cache.get`, async loading, or Spring `@Cacheable(sync=true)` can coalesce identical keys per provider semantics; yet that **never means one load across 12 JVMs**. With Redis distributed coordination, test lease ownership, expiry/takeover, and **version/fencing** so old owners cannot delete new locks or overwrite v43 with v42. When thousands of keys miss together, add **per-group/global bulkheads, bounded queues, deadlines, source headroom, and fairness**—per-key single-flight alone cannot protect the source system-wide.

Measure **leader starts, follower joins, per-key/group/cluster peak in-flight, source QPS, waiter wait p99, rejections, stale publishes, and freshness violations** under representative workloads. A design succeeds only when it **cuts duplicate source loads** while preserving **scope, authorization, versions, and resource bounds** across synchronized TTLs, invalidations, Redis outages, source timeouts, and rolling deployments.
