# Startup, Caching, and Reproducible Measurement Conditions

A Java snippet takes longer on its first run than on subsequent runs. A newly deployed API responds slowly at first, then speeds up after a few minutes. A database query may take only a few milliseconds when data sits in cache, then slow noticeably after a restart. Measuring only once or failing to record startup and cache state makes it very easy to draw wrong performance conclusions.

In the **Performance and Resources** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson explains how **startup**, **warm-up**, **caching**, and **experimental conditions** affect measurements. This supports the module's goal: understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. Code that looks fast in an irreproducible benchmark does not guarantee good experience in production.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish startup time, first-call latency (*cold path*), and post-warm-up performance (*steady state*).
2. Recognize the effects of class loading, JIT compilation, GC, connections, and caches in Java applications.
3. Identify cache hits, cache misses, cold/warm states, and risks of stale data, request bursts, or unbounded memory.
4. Design reproducible measurements with clearly documented datasets, environments, loads, and cache states.
5. Know when to use JMH for JVM code versus when startup, integration, or load benchmarks are required.
6. Interpret response times, throughput, percentiles, memory, and GC without over-extrapolating.

## 1. Why Can the Same Program Yield Very Different Results?

Suppose a quote service exposes `GET /quotes/SKU-42`. Calls can encounter very different system states:

| Execution Moment | System State | Potential Cost Sources |
| --- | --- | --- |
| Right after process creation | JVM and application are starting up. | Class loading/initialization, object wiring, config parsing, framework init, dependency connections. |
| First request after readiness | Some paths have never run. | Lazy initialization, JIT compilation, connection/TLS/DNS setup, cache miss, data query. |
| Repeated requests on prior data | Many resources are ready. | Cache hits, reused connections, optimized hot code paths. |
| Request after cache expiry | Process is warm, yet entry is absent from cache. | Re-reading DB/external service, recomputation, extra allocation. |
| Request during peak load | High concurrent work. | Queuing, lock contention, pool exhaustion, CPU/GC, upstream limits. |

These five situations are not interchangeable measurements. If the requirement targets **first-request response time**, reporting only steady-state numbers is insufficient. If the requirement targets **sustained throughput under load**, the first call after process boot is equally unrepresentative.

### Timing Labels to Keep Distinct

- **Startup time:** from a defined start milestone until the application is considered ready. Clarify whether start means process creation, entering `main`, container launch, or another point.
- **Time to first successful request:** from launch until the first request succeeds; may include readiness waits, networking, and first-time initialization.
- **Cold request latency:** latency of a request when relevant caches/resources are not warmed up, under a documented scenario.
- **Warm/steady-state latency:** latency after warm-up when key conditions are relatively stable. "Warm" does not guarantee load or memory state is completely static.
- **Throughput:** operations or requests completed per unit time at a defined load and condition.

Do not collapse metrics with different purposes into a single claim that "the app runs fast".

## 2. JVM Warm-Up: Class Loading, JIT, and Optimized Code

Java typically runs on a JVM capable of optimizing code dynamically at runtime. Measurements depend on how many times a path has executed, though speed changes cannot be reduced solely to "JIT warming up".

### What Can Happen Early On

1. **Class loading, linking, and initialization:** some classes load/initialize on first use; static initializers can introduce extra cost or side effects.
2. **JIT compilation:** the JVM observes hot execution paths and compiles them into more optimized native code. Optimization depth and timing depend on the JVM, flags, and program behavior.
3. **Library/framework initialization:** metadata generation, JSON mappers, proxies, validators, template compilers, or runtime helpers.
4. **Memory allocation and collection:** heap shifts with live objects and GC behavior. GC pauses or allocation cycles affect latency distributions.
5. **Connection and data initialization:** building connection pools, TLS handshakes, external service authentication, or cache population.

JIT can re-optimize or deoptimize code at runtime; shifting load or data characteristics can also vary performance after "warm-up". Thus, **a fixed number of warm-up iterations does not prove steady state has been reached**.

### Avoid Confusing Warm-Up with "Run a Few Times and Discard"

A misleading manual benchmark pattern:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

This is a **pattern not to rely on for performance conclusions**. The compiler may eliminate calculations whose results are unused; early and late iterations run under different JIT/cache states; the loop may measure unintended overhead; and noise from GC, OS, and background tasks is uncontrolled.

`System.nanoTime()` measures elapsed time within a process, yet **does not by itself create a trustworthy benchmark**. For JVM microbenchmarks, use tools designed against common pitfalls, such as JMH; for APIs, use proper load generators and end-to-end latency collection.

### When Is Cold Start the Primary Requirement?

Short-lived jobs, command-line tools, scale-to-zero services, or serverless workloads can spend most of their lifetime starting up. There, shaving 2% off an already-hot function matters far less than reducing dependency loading or connection setup times.

Conversely, a long-running process serving millions of requests focuses on steady-state throughput, upper latency percentiles, and CPU efficiency. **What to measure must follow operational goals**, not whichever benchmark is easiest to write.

## 3. Caching Has Many Layers, Not Just One `Map`

A **cache** stores data or computed results to avoid repeating expensive work. A single request may traverse multiple caching layers:

```mermaid
flowchart LR
    A["HTTP client"] --> B["Java application"]
    B --> C["Application cache"]
    C --> D["Database client / pool"]
    D --> E["Database buffer cache"]
    E --> F[("Persistent storage")]
```

This diagram is simplified: in reality there are also CPU caches, OS caches, CDNs, proxies, DNS, TLS sessions, prepared statement/plan caches, and library caches. **Caches at different layers have different lifecycles and scopes**; clearing an application cache does not automatically cool down the database buffer cache or filesystem page cache.

### Hit, Miss, Cold, and Warm

- **Cache hit:** a request finds valid data in the cache, skipping part of the origin work.
- **Cache miss:** usable data is absent; the system must fetch, compute, or apply a fallback.
- **Cold cache:** the cache does not yet hold entries needed for the measured workload.
- **Warm cache:** many entries relevant to the workload are populated, though misses still happen from expiration, eviction, key changes, or unseen items.

Hit ratio is commonly defined as:

```text
hitRatio = hits / (hits + misses), when denominator > 0
```

For instance, 950 hits and 50 misses give a 95% hit ratio. That 95% **does not tell you how fast requests are**: the 5% misses can dominate p99 if each miss hits a slow service, and even hits can be slow due to lock contention or post-processing.

### Hypothetical Quantitative Example

Suppose a hit takes 1 ms, a miss takes 101 ms, steps are sequential, and there is no other overhead. At 95% hits:

```text
Average time under simplified model
  = 0.95 × 1 ms + 0.05 × 101 ms
  = 6 ms
```

This is strictly an **illustrative model**: real systems add queuing, concurrency, miss clustering, DB variance, and networking. Never derive p95 or p99 from this average; percentiles must be measured from actual latency distributions.

## 4. Choosing a Cache Is a Trade-Off Between Performance and Correctness

Caching cuts I/O calls, yet introduces state, memory overhead, expiration timing, and the risk of reading stale data.

| Decision | Desired Benefit | Trade-Off / Risk |
| --- | --- | --- |
| Cache pure computations | Avoid recomputing identical inputs. | Consumes memory; key must include all input parameters. |
| Cache DB data | Lower query latency and DB load. | Data becomes stale if rows update outside the cache. |
| TTL (time to live) | Bounds how long stale entries live. | Simultaneous expiry can trigger miss spikes; TTL does not guarantee freshness. |
| Size cap / eviction | Prevents unbounded cache growth. | Eviction raises misses; measure actual effectiveness. |
| Preload / warm-up cache | Cuts latency on initial accesses. | Lengthens startup, uses resources, and may warm unused keys. |
| Distributed cache | Shares data across instances. | Adds network hop, dependency failures, and consistency policies. |

### Key Correctness Matters More Than Hit Ratio

Suppose a tax cache uses only region code as its key:

```text
key = region
```

Yet tax calculation also depends on **effective date** and **product type**. The cache can then serve stale or wrong results to another request despite a high hit ratio. A more accurate key would be:

```text
key = (region, effectiveDate, productType)
```

Likewise, never let multiple tenants share keys if data depends on tenant, permissions, or user context. **A cache that returns wrong data quickly is still a code-quality and security defect.**

### Stale Data and Refresh Policies

Several choices exist, each needing an explicit contract:

- **Invalidate on write:** after updating source data, delete or bump the version of related cache entries.
- **TTL:** retain entries for a fixed period before reloading. Decide explicitly whether stale values are acceptable within the TTL window.
- **Versioned keys:** embed data or rule versions in the key so older versions' results are never reused.
- **Stale-while-revalidate:** temporarily serve stale values while refreshing in the background, **only when business rules allow**.

Never serve stale data for authorization, balances, or critical inventory without analyzing the impact. For every cache, define the **source of truth** and acceptable staleness bounds.

## 5. Java Example: A Small Cache and Testing Hit/Miss Behavior

The example below shows an in-memory cache backed by `ConcurrentHashMap`. It is **not production-ready** because it lacks TTL, eviction, size limits, and refresh mechanisms. Use such patterns only when key domains and lifecycles are tightly bounded, or to practice observing hits and misses.

**`PriceCache.java`:**

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

public final class PriceCache {
    private final ConcurrentHashMap<String, BigDecimal> values =
            new ConcurrentHashMap<>();
    private final Function<String, BigDecimal> loader;

    public PriceCache(Function<String, BigDecimal> loader) {
        this.loader = Objects.requireNonNull(loader, "loader");
    }

    public BigDecimal price(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        return values.computeIfAbsent(sku, key ->
                Objects.requireNonNull(loader.apply(key),
                        "Loader must return a price"));
    }

    public void invalidate(String sku) {
        if (sku != null) {
            values.remove(sku);
        }
    }

    public int size() {
        return values.size();
    }
}
```

In this model, the first `price("SKU-42")` invokes the loader; subsequent calls reuse the cached value. `ConcurrentHashMap.computeIfAbsent` performs an atomic update for that key, though **it should not be treated as a general solution for all network reads**: a slow loader can block other callers requesting the same key; keys must not grow unboundedly; and the loader must not mutate the same map in ways violating `computeIfAbsent`'s contract. If the loader throws, no mapping is stored for that key.

### JUnit 5: Distinguishing Cold Miss vs. Warm Hit Behavior

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class PriceCacheTest {
    @Test
    void loadsOnceThenReusesCachedPrice() {
        AtomicInteger loadCalls = new AtomicInteger();
        PriceCache cache = new PriceCache(sku -> {
            loadCalls.incrementAndGet();
            return new BigDecimal("129900");
        });

        assertEquals(new BigDecimal("129900"), cache.price("SKU-42"));
        assertEquals(1, loadCalls.get()); // Miss then loaded.

        assertEquals(new BigDecimal("129900"), cache.price("SKU-42"));
        assertEquals(1, loadCalls.get()); // Hit; not reloaded.
        assertEquals(1, cache.size());

        cache.invalidate("SKU-42");
        assertEquals(new BigDecimal("129900"), cache.price("SKU-42"));
        assertEquals(2, loadCalls.get()); // Miss after invalidate.
    }

    @Test
    void rejectsBlankKeyWithoutCallingLoader() {
        AtomicInteger calls = new AtomicInteger();
        PriceCache cache = new PriceCache(sku -> {
            calls.incrementAndGet();
            return BigDecimal.ONE;
        });

        assertThrows(IllegalArgumentException.class,
                () -> cache.price(" "));
        assertEquals(0, calls.get());
    }
}
```

These tests verify the **behavioral contract**: missing entries invoke the loader; present entries do not re-invoke it sequentially; invalidation triggers a reload next time. They **do not measure speed** and **do not prove the cache is safe under every concurrent update schedule**.

### Avoiding Stale Reads Under Concurrent Invalidation

If one thread is loading an old key while another invalidates it and updates source data, the final cached value can depend on execution order. Calling `remove` alone **does not create a transaction** spanning cache, DB, and loader. When staleness risk is high, introduce versioning, locks/consistency protocols, or a dedicated caching library supporting proper policies, and test concurrency at integration boundaries.

## 6. Cache Stampedes and Warm-Up Costs

A popular cache entry expires right during a traffic surge. Hundreds of requests observe a miss at once and simultaneously reload the same data from the DB; API latency spikes and the DB can overload. This is commonly called a **cache stampede** or *thundering herd*.

Common mitigations:

1. **Single-flight / per-key coordination:** synchronize loading per key to avoid duplicate origin work, with clear timeouts and error paths.
2. **Randomized TTL jitter:** prevent large numbers of keys from expiring at the exact same instant.
3. **Selective preloading:** populate critical data ahead of known spikes without trying to pre-warm every key.
4. **Load limiting, backpressure, and controlled retries:** shield the DB when mass misses happen.
5. **Conditional stale-serving policy:** serve stale values only where business contracts permit.

Cache warming often **shifts cost from first requests to startup** rather than eliminating it. Clarify whether the app reports *ready* before or after preloading, and whether preloading overwhelms dependencies when multiple instances start simultaneously.

## 7. Reproducible Measurement Conditions: Designing a Fair Experiment

**Reproducible measurement** means someone else has enough information to recreate the environment, workload, and measurement procedure, obtaining comparable results within realistic variance. Runs do not need to produce the **exact same single digit**.

A credible measurement must record:

| Condition Group | Must Record or Fix |
| --- | --- |
| Code & build | Commit/version, build config, debug/production mode, dependencies. |
| Java runtime | JDK vendor/version, JVM flags, `-Xms/-Xmx` heap, GC, thread counts if relevant. |
| Host machine | CPU, RAM, OS, container/VM, CPU/memory limits, shared resources. |
| Data | Record counts, payload sizes, key distribution, read/write ratio, query selectivity. |
| Initial state | Fresh or already-running JVM; which caches are cold/warm; pools, DB buffer cache, DNS. |
| Load | Client count, concurrency, request/arrival rate, request order, warm-up, sustained duration. |
| Measurement method | Start/end points, clock/timestamp source, iteration count, tools, timeouts, percentile calculation. |
| Supporting results | CPU, allocation, heap, GC pauses, hit/miss, miss latency, DB QPS, error/timeout rate. |

Even a single detail like "whether the cache was warm" can create gaps far larger than the optimization you are evaluating.

### Choosing Independent and Controlled Variables

Suppose you want to know whether caching speeds up the quote API:

- **Independent variable:** enabling/disabling the app cache or changing a specific cache setting.
- **Held constant:** identical business code, dataset, request mix, client load, JVM settings, DB, and load conditions.
- **Additional metrics:** hit ratio, DB call count, CPU, p50/p95/p99, throughput, and errors.
- **Repeat trials:** run independent trials; avoid picking a single best result.

If you enable caching while also enlarging connection pools, adding a DB index, and switching hosts, you cannot tell which factor caused the improvement.

### Avoid Concluding from a Single Run

An **illustrative** table, not real measurements:

| Trial | Before (p95 ms) | After (p95 ms) |
| --- | ---: | ---: |
| 1 | 82 | 61 |
| 2 | 79 | 64 |
| 3 | 97 | 66 |
| 4 | 86 | 62 |
| 5 | 84 | 70 |

These numbers show a trend in the example yet do not prove causality or production impact. You still need sample counts behind p95, sampling rules, cache states, error counts, and environmental variance. If "after" trials always ran warm while "before" ran cold, that comparison is unfair for answering "how does caching improve steady state?".

## 8. JMH: Measuring Post-Warm-Up Java Microbenchmarks Properly

**JMH (Java Microbenchmark Harness)** supports JVM benchmarking with explicit warm-up iterations, measurement iterations, independent JVM forks, threads, and result consumption to prevent misleading optimizations. It is suited for measuring **small Java operations** relatively isolated from external services.

Example JMH benchmark measuring reading an existing key from `HashMap` across sizes. This is an **in-memory cache-hit benchmark**, not a startup or DB-miss measurement.

**`MapLookupBenchmark.java`:**

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class MapLookupBenchmark {
    @Param({"1024", "65536"})
    public int entries;

    private Map<Integer, Long> prices;
    private int index;

    @Setup(Level.Trial)
    public void setup() {
        prices = new HashMap<>();
        for (int i = 0; i < entries; i++) {
            prices.put(i, (long) (i + 1));
        }
        index = 0;
    }

    @Benchmark
    public long readCachedPrice() {
        int key = index++ & (entries - 1);
        Long price = prices.get(key);
        return price == null ? -1L : price;
    }
}
```

To compile and run, the project needs **JMH core** and **JMH annotation processor** dependencies configured and executed via the build's JMH runner. The snippet uses power-of-two `@Param` sizes so `& (entries - 1)` generates valid keys; that is a benchmark convenience, not a general indexing algorithm.

Because the benchmark returns a value consumed by JMH, the JVM cannot simply discard the computation as it could if results went unused. Even so, **microbenchmarks remain limited**: simulated `HashMap.get` calls do not represent HTTP load, thread contention, DB queries, serialization, or real key distributions. If a workload suffers frequent cache misses, measuring only hits will misdirect optimization.

### Meaning of Key Annotations

| Configuration | Meaning |
| --- | --- |
| `@Warmup` | Runs warm-up iterations before recording numbers. |
| `@Measurement` | Runs iterations used for reporting results. |
| `@Fork(2)` | Executes in independent forked JVMs to limit carryover state from other benchmarks. |
| `@State(Scope.Thread)` | Gives each benchmark worker thread its own state; does not simulate shared contention. |
| `@Setup(Level.Trial)` | Prepares data at the start of each trial, outside the measured operation. |
| `@Param` | Tests multiple data configurations within one benchmark class. |

Changing `@State(Scope.Benchmark)` shares state across benchmark threads, altering contention and correctness behavior. Choose settings deliberately for your goal rather than copying annotations blindly.

### Do Not Use JMH to Answer the Wrong Question

JMH normally measures methods after warm-up; it **does not directly answer** "how long from process launch until the API is ready?". For startup/cold-start, measure **fresh independent process launches** with a defined readiness milestone. For performance under load, use request generators, observability tools, and representative workloads.

## 9. Measuring Cold Start and Warm State with Separate Procedures

### 9.1. Measuring Startup / Cold Path

1. Define the start milestone: e.g., JVM process creation.
2. Define the end milestone: e.g., the application returning `200` on its readiness probe after required dependencies are ready.
3. Prepare initial state: fresh JVM; state whether DB, caches, connection pools, DNS, and container images are cold.
4. Run multiple trials **with fresh processes**, recording startup time, time to first successful request, and errors separately.
5. Check whether measurements include image pulls, container startup, network setup, or loading libraries from disk, and state it explicitly.

You cannot measure "fresh JVM startup" by calling `main()` again inside **an already-running JVM**: class loading, JIT, heap, and many resources already exist. Nor can you declare "caches are completely cold" merely by calling `clear()` on one `Map`; OS, DB, and infrastructure caches may still be warm.

### 9.2. Measuring Steady State Under Load

1. Launch the process; warm up paths and datasets according to a **documented script**.
2. Ramp load gradually to find stable thresholds instead of testing only one arbitrary concurrency.
3. Sustain load long enough to observe GC, pools, cache evictions, and dependency fluctuations.
4. Collect p50/p95/p99 latency, throughput, error rates, CPU, memory, GC, and cache hit/miss metrics.
5. Repeat across multiple trials or equivalent deployments; record variance.

Avoid overloading the system in unrepresentative ways. Under heavy load, most latency may reflect **queuing** rather than code execution time; interpret results relative to load level. If a load tool uses fixed concurrent threads waiting for responses before sending the next, send rates drop when the server slows; document the load model so this effect is not missed.

### Recommended Experiment Matrix

| Scenario | JVM/Process | App Cache | Connection/DB | Question Answered |
| --- | --- | --- | --- | --- |
| A — Cold start | Fresh | Empty or not preloaded | Documented state | How long until ready and serving the first request? |
| B — Warm JVM, cache miss | Warm | Intentional misses on chosen keys | Fixed conditions | How expensive is a miss? |
| C — Warm JVM, cache hit | Warm | Hits on defined dataset | Fixed conditions | How much faster is a hit on the same workload? |
| D — Steady-state mix | Warm | Realistic hit/miss distribution | Concurrent load | What are overall latency and throughput? |
| E — Mass cache expiry | Warm | Many keys expire simultaneously | Under test load | Does a stampede or service degradation happen? |

These are **distinct scenarios**; never take metrics from one scenario and extrapolate them to all others.

## 10. Metrics to Inspect Together

### Latency and Percentiles

**p50** is the value not exceeded by roughly 50% of observations; **p95** and **p99** highlight the distribution tail. If an API has low p50 yet high p99, most requests are fast while a subset hits cache misses, GC pauses, or contention.

Do not directly average per-instance p95 values and treat that as the system-wide p95. Aggregate over raw observations or mergeable histograms; percentiles are functions of data distributions, not linearly additive quantities.

### Throughput and Errors

High requests/second proves little if requests time out or fail. Always report alongside:

- Successful vs. failed request counts.
- Incoming arrival rate vs. completion rate.
- Timeouts, retries, and queued requests.
- Load level and concurrent client counts.

### Memory and GC

Caching normally **trades RAM for CPU/I/O**. Measure:

- Entry count and estimated cache memory footprint.
- Heap usage, allocation pressure, and GC pauses.
- Process RSS when approaching container limits.
- Hit/miss rates after evictions and data mutations.

A cache that lowers average latency while driving unbounded heap growth, frequent GCs, or eventual OOM under sustained load is not a durable win. Run soak tests long enough to catch these trends.

### Observing Caches Properly

Do not track only a single global hit ratio when keys carry very different costs. Segment cache metrics by data type or miss cost, while avoiding high-cardinality keys or sensitive data inside metric labels.

For private data, telemetry/logs must never expose tenants, tokens, or sensitive keys. The goal is performance visibility without introducing new leak surfaces.

## 11. Common Misconceptions That Skew Conclusions

**"The second run was faster, so the algorithm is good."** The second run may simply have benefited from JIT, caches, or connection pools. Identify which variable changed.

**"10 warm-up iterations are always enough."** No fixed iteration count fits all apps. Check stability, workload properties, and how your tooling handles warm-up.

**"A high cache hit ratio guarantees good p99."** Rare but very slow misses can dominate p99; even hits can be slow under locks or GC.

**"Clearing the app cache makes the whole system cold."** Database buffers, OS page caches, DNS, and pooled connections may still be warm.

**"Using `System.nanoTime()` is a proper benchmark."** Elapsed-time clocks do not prevent dead-code elimination, JIT skew, warm-up bias, GC, or system noise.

**"Making the cache bigger never hurts."** Large caches consume RAM, add GC pressure, and can worsen recovery when evictions or workloads shift.

**"Comparing averages is enough."** Averages conceal tail latency, errors, and instability under load. Match metrics to user goals.

**"Running tests on a laptop and production must yield the same numbers."** Hardware, CPU governors, networking, container limits, and dependencies differ. Use comparable test environments and state applicability bounds.

**"JMH tells you how fast the production API is."** JMH answers only the configured microbenchmark question; real latency includes serialization, I/O, networking, queues, and concurrency.

**"The more we preload, the faster it gets."** Preloading lengthens startup, increases memory, can stampede the DB, and warms data nobody reads.

## 12. Practical Workflow for Evaluating an Optimization

1. **Set an observable measurement target.** E.g., reduce quote API p95 under a defined workload, not just "make code faster".
2. **Identify the phase to optimize.** Startup, cold request, cache miss, steady state, or tail latency under load.
3. **Isolate costs.** Use metrics, profiling, and tracing to tell whether CPU, I/O, DB, GC, or network dominates.
4. **Record a reproducible baseline.** Commit, JDK, heap, data, cache state, load level, trial count, and tools.
5. **Change one primary factor.** E.g., enable a cache with explicit key, TTL, and size cap; avoid overhauling the entire stack at once.
6. **Measure across scenarios.** Compare cold/warm, hit/miss, steady-state mix, and high load, especially when caching alters behavior.
7. **Measure resource costs.** CPU, RAM, GC, DB load, startup time, and data staleness.
8. **Verify correctness.** Test stale data, invalidation, concurrent misses, security-scoped keys, and source mutations.
9. **Report results with conditions.** Never quote just a percentage "faster"; state workload, trial count, and variance.
10. **Monitor after deployment.** If production key distributions or traffic diverge from benchmarks, re-evaluate cache assumptions and limits.

## 13. Self-Check Questions

**Question 1.** A Java method takes 40 ms on its first run and 2 ms afterward. Can we conclude JIT compilation is the sole cause?

*Hint:* No. Class loading, library initialization, connections, caches, GC, and data also contribute. Measure and separate each cost source.

**Question 2.** A cache hits a 99% hit ratio, yet p99 remains slow. Is this contradictory?

*Hint:* No. A small percentage of very slow misses, lock contention, or GC can inflate the tail. Hit ratio does not directly dictate p99.

**Question 3.** Calling `cache.clear()` on a map before timing a DB query—does that prove a "cold database"?

*Hint:* No. DB buffer caches, OS page caches, connection pools, and query plans may already be warm.

**Question 4.** Why is the `PriceCache` test checking the loader runs once not a benchmark?

*Hint:* It verifies hit/miss behavior, not controlled timing. Comparing performance requires workloads, warm-up, multiple trials, environment control, and suitable metrics.

**Question 5.** What can go wrong when caching by `sku` alone if prices also depend on currency, tenant, and effective date?

*Hint:* Cache hits serve wrong data across contexts, risking data leaks or mispricing. Keys must encompass all factors determining the result.

**Question 6.** When measuring startup, why is calling `main()` again inside the same JVM not equivalent to starting a new process?

*Hint:* The JVM, class metadata, JIT state, heap, and many resources already exist; run fresh process trials with an explicit readiness milestone.

**Question 7.** If version B is faster than version A in a single run while using triple the RAM, what should you conclude?

*Hint:* More trials, longer load tests, heap/GC data, and resource budget checks are needed. A single average latency reading cannot prove an overall improvement.

## Key Takeaways

- **Startup, cold requests, and steady state are distinct measurement targets.** Define exactly what is being measured and its initial state.
- **JVM warm-up** involves class loading, JIT, GC, and library initialization; **cache warm-up** also depends on data, keys, and multiple storage layers.
- **Caching is a trade-off** among CPU/I/O, RAM, data freshness, and consistency complexity. Hit ratio is only one signal, not the final verdict.
- **Trustworthy measurements require reproducible conditions:** matching workload, matching environment, explicit cold/warm state, multiple trials, and proper latency and resource metrics.
- **JMH is valuable for Java microbenchmarks**, while startup and APIs under load require their own measurement procedures. Never extrapolate results from one measurement tier to the entire system.

**Question to ask before optimizing:** "Which state of the JVM, caches, data, and load do these numbers represent; and if repeated on another process or machine, which conclusions still hold?"
