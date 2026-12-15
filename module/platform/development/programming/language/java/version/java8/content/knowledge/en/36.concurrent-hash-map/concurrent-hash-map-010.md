# Testing Update Frequency, Contention, and Scalability of ConcurrentHashMap

`java.util.concurrent.ConcurrentHashMap<K,V>` is a map structure supporting concurrent access, still used in modern Java versions. It is useful for caches, per-key state, statistics, and event counters. However, **a thread-safe map does not automatically make every sequence of application operations atomic**, and **correctness under concurrency does not automatically scale linearly with thread count**.

A hit-counting system can be correct on one thread yet lose thousands of updates when multiple threads use `get` then `put`. Another approach may keep the exact total yet bottleneck when every worker updates the same hot key. Therefore, three aspects must be tested together:

1. **Correctness:** are the total updates, key count, and invariants exact after all workers complete?
2. **Contention:** how much do threads contend when updating the same key, multiple keys, or mutable values?
3. **Scalability:** how do throughput, latency, CPU, memory, and allocations change as thread count increases and key distribution varies?

This lesson uses `ConcurrentHashMap.merge`, `computeIfAbsent`, `AtomicLong`, `LongAdder`, `CountDownLatch`, and `ExecutorService`, paired with measurement methodology using OpenJDK JMH. All APIs remain current. Standalone examples run on **JDK 17+**, with stdout verified in practice.

## 1. Defining the workload to test

Suppose an application counts events by product ID. Each request performs one update, meaning incrementing the count of exactly one key. We need to know **updates that actually completed**, not just tasks submitted.

| Parameter | Meaning | Example |
|---|---|---|
| `threads` | Concurrent workers | 1, 2, 4, 8 |
| `iterations` | Updates per worker | 10,000 |
| `keySpace` | Number of distinct keys | 1, 16, 1,024 |
| `hotKeyRatio` | Fraction of updates targeting hot keys | 0%, 50%, 99% |
| `readWriteRatio` | Read vs. update ratio | 90/10 or 10/90 |
| `prePopulated` | Whether keys exist before measurement | Yes or no |
| `updateAlgorithm` | Update strategy | `merge`, `AtomicLong`, `LongAdder` |
| `completedUpdates` | Updates completed without error | Must equal expected total |
| `elapsedNanos` | Measured JVM duration | Do not hardcode a fixed number |
| `allocatedBytes` | Memory allocated during workload | Depends on algorithm/VM |

**Expected total updates** when each worker runs the same number of iterations with zero failed updates:

~~~text
expectedTotal = threadCount * iterationsPerThread
~~~

For example, 8 workers × 10,000 updates = 80,000 updates. After all workers finish, the sum of counts across all keys must equal 80,000. If each worker updates its own key, each key must equal exactly 10,000.

Note that **map size is not total updates**: a map can hold just one key while its value is wrong due to lost updates.

## 2. What does ConcurrentHashMap guarantee?

`ConcurrentHashMap` supports individual operations such as `get`, `put`, `putIfAbsent`, `replace`, `compute`, and `merge` per its concurrency contract. It has no whole-map lock serializing all readers and writers together.

Properties to remember:

- `get(key)` and `put(key,value)` are individually safe under concurrent use.
- `compute` and `merge` are atomic **for updating the mapping of the key** in a single call, not multi-key transactions.
- `null` keys and values are forbidden.
- Iterators and traversals are **weakly consistent**, not an atomic snapshot while writers run.
- `size()`, `mappingCount()`, and traversal/aggregation results during updates may reflect transient states, unsuitable for checking final cross-thread invariants.
- If a value is a mutable object, the map does not automatically make operations **inside the value** thread-safe.

### 2.1. Non-atomic read-modify-write bug

The snippet below is **not safe enough** for a counter updated by multiple threads:

~~~java
int old = counts.getOrDefault("hot", 0);
counts.put("hot", old + 1);
~~~

This snippet assumes `counts` is `ConcurrentHashMap<String,Integer>`. Both operations are safe alone, yet between `get` and `put` another worker can read the same value. For example, all four workers read 0 and write 1: expected 4, actual 1.

Simpler approach:

~~~java
counts.merge("hot", 1, Integer::sum);
~~~

`merge` updates the mapping atomically per `ConcurrentHashMap`'s contract. There is no gap between read and write introduced by splitting into two application calls.

### 2.2. No transaction across two keys

Suppose transferring 5 units from `A` to `B`. Although each `compute` is atomic for its own key, two calls `compute(A,...)` and `compute(B,...)` do not form a single transaction over the whole map. A reader can observe one change before the other.

If business rules require a multi-key invariant (exact balances or quotas), use an appropriate synchronization/transaction protocol. Never treat `ConcurrentHashMap` as a default replacement for database transactions.

## 3. Choosing an appropriate update strategy

### 3.1. merge: incrementing counters with immutable values

~~~java
ConcurrentHashMap<String, Long> counts =
        new ConcurrentHashMap<>();

counts.merge("click", 1L, Long::sum);
~~~

For an absent key, `merge` can insert the initial value into the map. When the key exists, it applies the remapping function and updates the mapping atomically. `Long` values are immutable and usually involve boxing/allocation; measure under high update frequencies.

`Long` is wider than `Integer` yet still bounded to 64 bits, and `Long::sum` does not check for overflow. If business ranges risk overflow, design an explicit policy or use checked arithmetic.

### 3.2. LongAdder: reducing contention for statistical increments

~~~java
ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

counts.computeIfAbsent(
        "click", key -> new LongAdder()).increment();

long now = counts.get("click").sum();
~~~

This is the frequency-map pattern noted in official `LongAdder` documentation. `computeIfAbsent` creates the counter when the key is absent; `LongAdder.increment` is thread-safe and can stripe internal updates under heavy contention.

**Trade-off:** `LongAdder.sum()` **is not an atomic snapshot** while other threads are writing; memory footprint can be higher than a single atomic variable. It fits statistical counts where instantaneous reads do not need strong linearizability.

### 3.3. AtomicLong: a counter with atomic read/update

~~~java
ConcurrentHashMap<String, AtomicLong> counts =
        new ConcurrentHashMap<>();

long after = counts.computeIfAbsent(
        "click", key -> new AtomicLong()).incrementAndGet();
~~~

`AtomicLong` holds one atomic `long` value with read/compare-and-set operations suited for logic updating a single variable atomically. With many workers incrementing **one counter**, contention on a single variable can be high; `LongAdder` is often considered for heavier write-only statistics.

### 3.4. Decision table

| Strategy | Is count increment atomic? | Testing notes |
|---|---|---|
| `get` then `put` | Not for the sequence | Intentionally reproduce lost updates |
| `merge(key,1L,Long::sum)` | Yes for the mapping | Check hot keys and boxing/GC |
| `compute(key, fn)` | Yes for the mapping | Function must be short, must not mutate the map |
| `computeIfAbsent` + `LongAdder.increment` | Yes for mapping creation and corresponding counter increment | `sum()` is not an atomic snapshot while writers run |
| `computeIfAbsent` + `AtomicLong.incrementAndGet` | Yes for mapping creation and corresponding counter increment | Single atomic variable may contend |
| Shared unsynchronized `HashMap` | Unsafe | Never use as a correctness baseline |
| `Collections.synchronizedMap` | Wrapper methods are synchronized | Compound actions still need external sync |

Never conclude `LongAdder` is always fastest: with few threads or uniform key spread, overhead and footprint can invert results. The choice must satisfy both **semantics** and real traffic profiles.

## 4. Special conditions on compute/merge

`ConcurrentHashMap` remapping functions should be **short and simple**. Under the current contract, some attempted updates on the map by other threads may be blocked while the function computes.

~~~java
cache.computeIfAbsent(
        key, k -> blockingRemoteServiceCall(k));
~~~

This is an **anti-pattern snippet** with a hypothetical application call: do not default to calling potentially slow HTTP/DB operations inside a mapping function. When loading a cache from a slow source, consider storing a future and managing single-flight, errors, and timeouts explicitly.

**Never modify the same map inside a mapping/remapping function**; recursive operations can be rejected per contract. Never put hard-to-roll-back side effects (money transfers, emails) inside callbacks expecting map atomicity to act as an external transaction.

`computeIfAbsent` can call the mapping function when the key is absent, yet a key can be recreated later if removed or if the function returned null. It does not promise a factory runs **at most once forever** across the system's lifetime.

`ConcurrentHashMap` stores no null keys/values. In remapping methods with a null-return contract, returning null can mean do not create or remove the mapping. Clearly define the difference between "never had a count," "count is 0," and "key was removed."

## 5. Verify correctness before measuring speed

A good concurrency test asserts invariants independent of scheduler luck:

~~~text
expected = threads * loops
sumAfterWorkersDone == expected

hot key:
  map.size() == 1
  map["hot"] == expected

spread keys:
  map.size() == threads
  map["worker-i"] == loops for each i
~~~

Other valuable checks:

- With increment-only workloads, counts are non-negative (assuming no overflow).
- No accidental updates to the wrong key.
- Every worker truly executed the full loop count.
- Every worker exception propagates to the coordinator.
- No tasks remain running when reading the final sum.
- Futures have sensible timeouts so tests do not hang forever on deadlocks.
- After cleanup, the executor leaks no threads into later tests.

Never assert `LongAdder.sum()` on an actively mutating map as a final invariant. `sum()` reads multiple internal cells without an atomic snapshot; read after quiescence to check totals.

### 5.1. Why is map.size not enough?

A map has `size()==1` even after 100,000 increments on the same key. If 3,000 updates were lost, `size` is still 1. You must check the **counter values** against total updates.

If each worker updates its own key, check both key count and per-key counts to catch misrouted updates. A matching global total can still hide updates written to key A instead of key B.

## 6. Reproducing lost updates via forced interleaving

A test merely running `get`/`put` fast a million times **may happen to miss the race** on that run. Use `CountDownLatch` to create a deterministic scenario:

~~~text
map["hot"] = 0

worker 1 reads 0 ─┐
worker 2 reads 0 ─┼── all finished reading ──► open write gate
worker 3 reads 0 ─┤                            all write value 1
worker 4 reads 0 ─┘                            final result: 1
                                               expected: 4
~~~

`showLostUpdate` in the full program uses `allRead` and `allowWrite`. Only once all four workers have read 0 does the coordinator open the write gate. The final result is **guaranteed wrong per increment semantics**, not an internal bug of `ConcurrentHashMap`.

**Do not replace latches with `Thread.sleep`**: sleep only nudges timing without guaranteeing each worker reached a specific point. For tests reproducing bugs reliably, step coordination is the sound approach.

## 7. Generating real update contention in tests

`Executors.newFixedThreadPool(threads)` provides workers for the experiment. To avoid near-sequential execution, use two latches:

~~~java
CountDownLatch ready = new CountDownLatch(threads);
CountDownLatch start = new CountDownLatch(1);

for (int t = 0; t < threads; t++) {
    executor.submit(() -> {
        ready.countDown();
        start.await();
        // Perform the defined number of updates.
        return null;
    });
}
if (!ready.await(10, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Not ready");
}
long begun = System.nanoTime();
start.countDown();
~~~

This is an **illustrative snippet**, with `threads` and `executor` already created. Submitting a `Callable` can throw `InterruptedException`, surfaced through the `Future`.

**Deadlock warning:** if the pool has 2 workers yet 8 tasks all wait on `ready` for 8 workers before the gate opens, the first 2 tasks occupy the pool and the other 6 never start. The demo matches thread count to worker count, and adds timeouts to fail instead of hanging forever.

After opening the gate, the coordinator must store each task's `Future<?>` and call `get(timeout)` to:

- Wait for **the entire update round** to finish.
- Propagate worker exceptions, preventing false passes.
- Establish a clean boundary to measure elapsed time and read the true sum.
- Prevent tasks from an old run from leaking into the next run.

`get` in a **test coordinator** is intentional waiting; what to avoid is calling `get` on the hot path inside a task when results can be chained or structured differently.

## 8. Key distribution and realistic scenarios

You cannot evaluate contention from worker count alone. Compare at least two cases:

**Hot key:** every worker increments `"hot"`. This is the worst case for one shared mapping/counter, like one product receiving most events.

**Spread keys:** each worker increments its own `"worker-i"`. Direct counter contention drops, yet hash, cache, and allocation costs remain.

Expand the matrix further:

| Distribution | Simulated scenario | Purpose |
|---|---|---|
| 1 hot key | 100% updates to same key | Single-counter contention |
| Uniform 16 keys | Fairly even spread | Multiple keys with moderate contention |
| Uniform 1,024 keys | Rare key collisions | Throughput under low contention |
| Zipf/skew | 80–99% concentrated on a hot group | Realistic skewed traffic |
| Many new keys | Inserts / cold cache | Allocation / resizing |
| Existing keys | Steady-state updates | Separate updates from mapping creation |
| 90% read, 10% write | Read-heavy cache | Reads while writers are active |
| Remove/reinsert | Eviction and lifecycle | Counter semantics and races |
| Hash collisions | Different keys sharing hashes | Impact of hash distribution |
| Huge key cardinality | Many IDs, few updates each | Heap and GC pressure |

Real systems usually exhibit **skew**: a few very hot keys and many rarely touched keys. Uniform measurements alone miss this. Measure real traffic distributions (where permitted) and parameterize tests accordingly.

### 8.1. Prepare keys outside the hot path

If you want to isolate map update cost, avoid building strings, generating complex random numbers, or logging stdout inside the timed loop; those costs can dwarf `merge`. Pre-generate keys or an index array in `setup`.

However, if the goal is **measuring an end-to-end pipeline** where production really parses/generates keys, explicitly note you are measuring that cost too. The two measurements do not replace each other.

## 9. Measuring throughput and computing scalability

Choose the monotonic clock `System.nanoTime()` for intervals within one JVM:

~~~text
opsPerSec = completedOps / (elapsedNanos / 1_000_000_000.0)

speedup(p) = throughput(p) / throughput(1)

efficiency(p) = speedup(p) / p
~~~

Nanoseconds from a single run are **not stable**. JIT, GC, CPU thermals, OS scheduling, OS noise, and heap size strongly affect numbers. Never take the fastest single run and claim a method is "X times faster" without repeated measurements.

### 9.1. Strong scaling vs. weak scaling

- **Strong scaling:** keep **total work** fixed, vary worker count. Asks whether adding workers shortens completion time for the same volume of updates.
- **Weak scaling:** keep **updates per worker** fixed; total work grows with worker count. Asks how system throughput grows when load and resources scale together.

In the demo program, each worker runs 10,000 loops, so it is a **scaled workload**. When drawing speedup conclusions, use normalized throughput and report load rather than comparing raw elapsed times across different total work.

### 9.2. Illustrative arithmetic example, not a benchmark

Suppose single-thread throughput is 100,000 ops/s and four-thread throughput is 300,000 ops/s:

~~~text
speedup(4) = 300000 / 100000 = 3
efficiency(4) = 3 / 4 = 0.75
~~~

This is a **formula illustration**, not empirical `ConcurrentHashMap` results. Adding workers does not guarantee linear throughput scaling, especially once contention, memory bandwidth, or GC becomes the bottleneck.

### 9.3. Metadata to publish alongside results

| Group | Information |
|---|---|
| Runtime | JDK vendor, version/build, GC, and JVM flags |
| Hardware | CPU model, physical cores and logical threads, RAM |
| Limits | Container quotas, CPU affinity, heap |
| Input | Keyspace, hot ratio, map size, read/write ratio |
| Algorithm | `merge`/`compute`/`LongAdder`/`AtomicLong`, key/value types |
| Work | Threads, iterations, total updates |
| Methodology | Warmup, measurement, forks, initial data |
| Results | Throughput, variance, latency, allocation/GC |
| Correctness | Totals, per-key distribution, worker exceptions |
| Reproducibility | Run command and benchmark version |

This context is required to compare two runs across different JDKs or machines. If CI has noisy background load, treat numbers as rough trends and re-run in a controlled environment.

## 10. Complete verified Java example

Create the file **`ConcurrentMapLoadDemo.java`**. The program runs on **JDK 17+** with no external libraries. It combines an intentional lost-update test with multiple correct update scenarios.

- `MERGE` uses `ConcurrentHashMap.merge`.
- `LONG_ADDER` uses `computeIfAbsent(..., new LongAdder()).increment()`.
- `ATOMIC_LONG` uses `computeIfAbsent(..., new AtomicLong()).incrementAndGet()`.
- `hot` uses one shared key; `spread` uses one key per worker.
- `ready` and `start` coordinate start timing.
- `Future.get` enforces timeouts and propagates worker exceptions to the test.
- Each run reads totals **only after all tasks finish**.
- Duration is stored in `Result.elapsedNanos` with an `ops/s` helper, without printing unstable timing numbers into expected stdout.

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ConcurrentMapLoadDemo {
    enum Algorithm { MERGE, LONG_ADDER, ATOMIC_LONG }

    record Result(Algorithm algorithm, int workers, String distribution,
                  long expected, long actual, int distinctKeys, long elapsedNanos) {
        boolean valid() {
            return expected == actual && elapsedNanos > 0;
        }
        double operationsPerSecond() {
            return expected * 1_000_000_000.0 / elapsedNanos;
        }
    }

    static int showLostUpdate(int workers) throws Exception {
        ConcurrentHashMap<String, Integer> map = new ConcurrentHashMap<>();
        map.put("hot", 0);
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch allRead = new CountDownLatch(workers);
        CountDownLatch allowWrite = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();
        try {
            for (int t = 0; t < workers; t++) {
                futures.add(pool.submit(() -> {
                    int stale = map.get("hot");
                    allRead.countDown();
                    allowWrite.await();
                    map.put("hot", stale + 1);
                    return null;
                }));
            }
            if (!allRead.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers did not read");
            }
            allowWrite.countDown();
            for (Future<?> f : futures) f.get(10, TimeUnit.SECONDS);
            return map.get("hot");
        } finally {
            allowWrite.countDown();
            pool.shutdownNow();
            pool.awaitTermination(10, TimeUnit.SECONDS);
        }
    }

    static Result exercise(Algorithm algorithm, int workers,
                           int iterations, boolean hot) throws Exception {
        ConcurrentHashMap<String, Integer> merge = new ConcurrentHashMap<>();
        ConcurrentHashMap<String, LongAdder> adders = new ConcurrentHashMap<>();
        ConcurrentHashMap<String, AtomicLong> atomics = new ConcurrentHashMap<>();
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();
        try {
            for (int t = 0; t < workers; t++) {
                final String key = hot ? "hot" : "worker-" + t;
                tasks.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    for (int i = 0; i < iterations; i++) {
                        switch (algorithm) {
                            case MERGE -> merge.merge(key, 1, Integer::sum);
                            case LONG_ADDER -> adders.computeIfAbsent(
                                    key, k -> new LongAdder()).increment();
                            case ATOMIC_LONG -> atomics.computeIfAbsent(
                                    key, k -> new AtomicLong()).incrementAndGet();
                        }
                    }
                    return null;
                }));
            }
            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers did not start");
            }
            long tick = System.nanoTime();
            start.countDown();
            for (Future<?> task : tasks) task.get(10, TimeUnit.SECONDS);
            long elapsed = Math.max(1L, System.nanoTime() - tick);
            long actual = switch (algorithm) {
                case MERGE -> merge.values().stream()
                        .mapToLong(Integer::longValue).sum();
                case LONG_ADDER -> adders.values().stream()
                        .mapToLong(LongAdder::sum).sum();
                case ATOMIC_LONG -> atomics.values().stream()
                        .mapToLong(AtomicLong::get).sum();
            };
            int keys = switch (algorithm) {
                case MERGE -> merge.size();
                case LONG_ADDER -> adders.size();
                case ATOMIC_LONG -> atomics.size();
            };
            long expected = (long) workers * iterations;
            int expectedKeys = hot ? 1 : workers;
            if (actual != expected || keys != expectedKeys) {
                throw new AssertionError("Incorrect total or key count");
            }
            return new Result(algorithm, workers,
                    hot ? "hot" : "spread", expected, actual, keys, elapsed);
        } finally {
            start.countDown();
            pool.shutdownNow();
            pool.awaitTermination(10, TimeUnit.SECONDS);
        }
    }

    static void print(Result value) {
        if (!value.valid()) throw new AssertionError("Bad sample");
        System.out.printf("%s %s t=%d total=%d valid=true%n",
                value.algorithm(), value.distribution(),
                value.workers(), value.actual());
        if (!Double.isFinite(value.operationsPerSecond())) {
            throw new AssertionError("Invalid throughput");
        }
    }

    public static void main(String[] args) throws Exception {
        int wrong = showLostUpdate(4);
        if (wrong != 1) throw new AssertionError("Expected lost update");
        System.out.println("Non-atomic read-then-put: 1 of 4");

        int loops = 10_000;
        print(exercise(Algorithm.MERGE, 1, loops, true));
        print(exercise(Algorithm.MERGE, 4, loops, true));
        print(exercise(Algorithm.ATOMIC_LONG, 4, loops, true));
        print(exercise(Algorithm.LONG_ADDER, 4, loops, true));
        print(exercise(Algorithm.MERGE, 4, loops, false));
        print(exercise(Algorithm.LONG_ADDER, 4, loops, false));
        print(exercise(Algorithm.MERGE, 8, loops, true));
        print(exercise(Algorithm.LONG_ADDER, 8, loops, true));
        System.out.println("All completed counts exact");
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ConcurrentMapLoadDemo.java
java ConcurrentMapLoadDemo
~~~

Verified output:

~~~text
Non-atomic read-then-put: 1 of 4
MERGE hot t=1 total=10000 valid=true
MERGE hot t=4 total=40000 valid=true
ATOMIC_LONG hot t=4 total=40000 valid=true
LONG_ADDER hot t=4 total=40000 valid=true
MERGE spread t=4 total=40000 valid=true
LONG_ADDER spread t=4 total=40000 valid=true
MERGE hot t=8 total=80000 valid=true
LONG_ADDER hot t=8 total=80000 valid=true
All completed counts exact
~~~

### 10.1. Line-by-line explanation

`Non-atomic read-then-put: 1 of 4` is the intentionally coordinated race: four workers all read 0 and write 1. This bug stems from **composing `get`/`put` without atomicity**, not a bug in the map.

`MERGE`, `ATOMIC_LONG`, and `LONG_ADDER` scenarios all output `valid=true` because all updates were recorded accurately once workers finished. `hot t=4` puts 40,000 updates on one key, while `spread t=4` splits 40,000 updates across 4 keys. With 8 workers and a hot key, the total must be 80,000.

The final line `All completed counts exact` confirms all invariants passed assertions. There is **no** claim in stdout that `LongAdder` beats `merge`; speed ranking depends on the environment and requires JMH.

### 10.2. Why not print elapsedNanos?

Actual elapsed time varies on every run, so printing concrete timings would prevent deterministic expected stdout. The demo records and validates finite `operationsPerSecond()` to demonstrate measurement; numbers can be collected into a separate report on target hardware.

This is a **correctness sanity test and orchestration demo**, not a full benchmark. It lacks multi-iteration warmups and isolated JVM forks.

### 10.3. About cleanup

In each scenario, the `finally` block releases `start` if needed so workers cannot remain stuck on failure, calls `shutdownNow`, and awaits termination with a timeout. In real applications, use a long-lived managed executor rather than creating a new fixed pool per production request.

### 10.4. When is LongAdder.sum checked?

`LongAdder.sum` can miss concurrent updates occurring while it reads multiple internal cells. The demo **waits for all futures to succeed** before traversing values and summing, so no updates remain in-flight. Reading mid-loop produces a transient number, not an atomic snapshot.

## 11. Measuring more reliably with OpenJDK JMH

**JMH (Java Microbenchmark Harness)** is OpenJDK's tool for JVM performance measurement. It configures warmup, measurement, JVM forks, multiple threads, and state scopes. It is far more appropriate than manually bracketing a tiny loop with `System.nanoTime()`.

**The code below requires a JMH project and is outside the standard JDK**; it is separate from the zero-dependency runnable program above. In a JMH project, create `FrequencyBenchmark.java`:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;
import org.openjdk.jmh.annotations.*;

@State(Scope.Benchmark)
public class FrequencyBenchmark {
    @Param({"1", "16", "1024"})
    public int keySpace;

    private ConcurrentHashMap<Integer, Long> merged;
    private ConcurrentHashMap<Integer, LongAdder> added;

    @Setup(Level.Iteration)
    public void setup() {
        merged = new ConcurrentHashMap<>();
        added = new ConcurrentHashMap<>();
    }

    @State(Scope.Thread)
    public static class Worker {
        int cursor;
    }

    @Benchmark
    public void merge(Worker worker) {
        int key = ++worker.cursor & (keySpace - 1);
        merged.merge(key, 1L, Long::sum);
    }

    @Benchmark
    public void longAdder(Worker worker) {
        int key = ++worker.cursor & (keySpace - 1);
        added.computeIfAbsent(
                key, k -> new LongAdder()).increment();
    }
}
~~~

`@State(Scope.Benchmark)` makes the maps **shared across benchmark threads**, required to measure contention. `@State(Scope.Thread) Worker` holds a per-thread cursor so no global counter becomes an artificial bottleneck. `@Param` selects `keySpace` 1, 16, or 1,024—all powers of 2 so `& (keySpace - 1)` indexes cleanly; do not apply this bitmask formula to arbitrary keyspaces.

`@Setup(Level.Iteration)` reinitializes the maps before each iteration. If you want to benchmark updates on existing keys only, **pre-populate the map in setup** without mixing in cold-insert costs. For workloads with many new keys, write a separate test.

Per OpenJDK JMH README, generate a Maven project using the JMH archetype and build the annotation-processed benchmark artifact.

~~~bash
mvn clean verify
java -jar target/benchmarks.jar FrequencyBenchmark -t 1 -wi 5 -i 5 -f 3
java -jar target/benchmarks.jar FrequencyBenchmark -t 4 -wi 5 -i 5 -f 3
java -jar target/benchmarks.jar FrequencyBenchmark -t 8 -wi 5 -i 5 -f 3
~~~

These are **illustrative JMH commands**, not benchmarks executed during this task. `-t` is threads; `-wi` warmup iterations; `-i` measurement iterations; `-f` forks. Adjust settings for your goals, duration, and resources.

### 11.1. Only compare semantically equivalent alternatives

`LongAdder` provides no atomic snapshot when `sum` runs alongside writes, whereas `merge` updates a mapping with a `Long` value. These two storage approaches have different trade-offs. Never use throughput benchmarks alone to recommend `LongAdder` when business logic requires atomic values on every read.

If counts are both updated and read frequently, include a read/write ratio in the benchmark rather than testing increments alone.

### 11.2. Common microbenchmark pitfalls

1. Creating a fresh map inside `@Benchmark` instead of before the iteration.
2. Giving each worker its own map, eliminating shared contention.
3. Benchmarking 1 key when production has millions of keys.
4. Including random generation or string formatting inside a pure map-update measurement.
5. Skipping warmup, letting JIT compilation pollute results.
6. Running one fork, one measurement, and reporting the fastest sample.
7. Ignoring heap/GC/allocation profiling.
8. Benchmarking inside a debugger/IDE with noisy background tasks.
9. Failing to record CPU quotas and actual core counts.
10. Misconfigured tests: huge keyspace with 1 worker and an unincremented cursor.
11. Skipping separate correctness verification.
12. Extrapolating end-to-end service latency from a nanobenchmark when I/O, queues, and serialization dominate.

### 11.3. Read-heavy and hot-key are different questions

When 99% of accesses are `get` on existing keys, update cost may not be the bottleneck. In a telemetry system with 99% writes to one key, heavy contention becomes the main issue. Separate both workloads and measure throughput/latency for operations meaningful to your domain.

## 12. When do you need OpenJDK jcstress?

JMH mainly answers **fast or slow**. When building custom algorithms combining multiple operations or complex visibility constraints, **OpenJDK jcstress** specializes in observing allowed vs. disallowed outcomes of concurrency interleavings in the JVM.

| Tool | Purpose | What not to conclude from it |
|---|---|---|
| Unit test / JUnit | One specific correctness scenario | That every possible interleaving is proven |
| Deterministic latch test | Forcing a specific dangerous schedule | Production performance |
| jcstress | Exhaustively observing outcomes across concurrent actors | Application throughput |
| JMH | Benchmarking time/throughput | Correctness of business invariants |
| Integration / load test | End-to-end service SLA under traffic | Isolated cost of a tiny method |

Never treat 100,000 passing iterations of a basic test as proof a custom algorithm is linearizable. Race tests depend on scheduling; jcstress increases coverage across outcomes, yet still requires sound models and adequate samples.

## 13. Reading during writes is not a transactional snapshot

### 13.1. LongAdder.sum

~~~java
long observed = counts.get("hot").sum();
~~~

While other threads call `increment()`, `sum()` is not an atomic snapshot. It serves as **near-current telemetry**, not for quota or financial decisions needing an exact single-instant read.

`sumThenReset()` is likewise not atomic with ongoing updates. To count accurately per time window, design an epoch swap or stop/switch writers before snapshotting; never call reset mid-stream assuming every event lands cleanly in one bucket.

### 13.2. size and iterators

`ConcurrentHashMap` offers weakly consistent traversal. While updates continue, a `forEach` pass is not guaranteed to see every new mapping in a single snapshot; `mappingCount` for monitoring key count can also reflect transient states.

If a business invariant needs a whole-map snapshot, enforce an external protocol. If the goal is near-real-time metrics, measure accordingly and document them as approximate while writers run.

### 13.3. AtomicLong atomic scope

`AtomicLong.get` provides an atomic read of **one counter**, yet sequentially reading 100 `AtomicLong`s from 100 keys does not create an atomically consistent snapshot across all 100 keys. Distinguish per-counter atomicity from whole-map aggregate atomicity.

## 14. Factors that alter performance

### 14.1. Hash collisions

If many distinct keys share the same `hashCode()`, lookups and updates require extra work. Keys must implement consistent, contract-compliant `equals` and `hashCode`. Never mutate a mutable key after inserting it into the map.

Example key deliberately causing hash collisions to test worst-case behavior:

~~~java
record BadHash(int id) {
    @Override
    public int hashCode() {
        return 1;
    }
}
~~~

This is Java 17+ syntax; the record's `equals` still distinguishes by `id`. Test collisions separately rather than treating them as normal application distribution.

### 14.2. Resizing and initial capacity

`ConcurrentHashMap(initialCapacity)` hints initial capacity. If an application stores many keys upfront, proper sizing can reduce resize costs during insertion. Sizing way too large wastes memory unnecessarily.

The constructor accepting `concurrencyLevel` still exists in current APIs as a **sizing hint**. Do not use the outdated "concurrencyLevel equals fixed segment lock count" model to explain modern JDK internals.

### 14.3. Allocations and GC

`merge(key,1L,Long::sum)` allocates many new `Long` objects. `AtomicLong` and `LongAdder` retain one object per key, though `LongAdder` allocates extra internal cells as contention rises. Measure **bytes allocated/op, GC pauses, and heap footprint**, not just ops/s.

With millions of rarely updated keys, a map of `LongAdder`s can consume significant memory even if each key increments only once. With one ultra-hot key, `LongAdder`'s striped updates may be worth that memory cost.

### 14.4. Hardware and JVM

Physical CPU cores, hyper-threading, memory bandwidth, cache coherence, GC, tiered compilation, and CPU quotas all affect results. If raising threads from 8 to 64 on a machine with few cores drops throughput, do not blame the algorithm blindly; profile and check saturation.

## 15. Recommended test matrix

| Test case | Condition | Invariant / Question |
|---|---|---|
| One worker, one key | 10,000 updates | Total 10,000 |
| Four workers, one key | 40,000 updates | No lost updates |
| Eight workers, one key | 80,000 updates | No lost updates |
| Four workers, four keys | One key per worker | Each key exactly 10,000 |
| Many uniform keys | 1,024 keys | Exact total and distribution |
| 99% hot key | Heavy skew | How does throughput change? |
| 90% read | Readers + writers | Contract compliance, no fake snapshots |
| Cold insert | Absent keys | Allocation/resizing and correctness |
| Pre-populated | Existing keys | Steady-state cost |
| Colliding hashes | Distinct keys sharing hash | Lookup/update degradation |
| Worker throws exception | Fault injection | Coordinator fails instead of passing |
| Stuck task | Fails to reach latch / finish | Timeout, safe cleanup |
| Remove/reinsert | Updates and eviction | Well-defined counter lifecycle |
| Multiple forks | JMH | Stable numbers or noisy? |
| Different JDKs | Same workload | Implementation/VM differences |
| Memory pressure | Very large keyspace | GC, OOM, and system limits |

### 15.1. Do not benchmark before correctness passes

`get+put` can run faster than `merge` while producing the **wrong total**. Throughput numbers for a broken calculation are not a valid optimization. Compare only implementations whose semantics meet requirements, and explicitly note `LongAdder`'s snapshot read trade-off vs. `AtomicLong`.

### 15.2. Statistical interpretation

Across multiple benchmark runs, inspect the mean and variance/confidence intervals rather than cherry-picking the best run. When JMH reports higher throughput with overlapping uncertainty intervals, evidence may be insufficient to claim a difference. Supplement with GC/memory profiling and production-like workloads.

### 15.3. Scalability does not replace whole-system performance

An ultra-fast counter will not help a service meet its SLA if most latency sits in network, DB, or serialization. Across distributed multi-JVM systems, `ConcurrentHashMap` manages state **within one process**, not a transactional global counter. When quotas or balances span nodes, choose a datastore with suitable consistency.

## 16. Common mistakes

**1. Using `get` then `put` to increment counts.** Two calls do not form an atomic RMW; use `merge`/`compute` or atomic counters.

**2. Checking only `size()`.** `size` counts keys, not event frequency; check totals and individual keys.

**3. Running only one thread.** Generates no real contention.

**4. Using `sleep` to force races.** Does not guarantee interleaving; use latches and verify conditions.

**5. Sizing the thread pool smaller than the latch count.** Initial workers fill the pool waiting on unstarted workers; match pool size to ready count.

**6. Ignoring exceptions from `Future.get`.** Workers fail silently while the test reports pass.

**7. Not waiting for workers before summing.** Reads transient counts and misdiagnoses wrong data.

**8. Treating `LongAdder.sum` as an atomic snapshot while writers increment.** No such guarantee exists.

**9. Using `sumThenReset` as an atomic period-cutoff transaction.** Not atomic while writers run.

**10. Putting blocking HTTP/DB work inside a mapping callback.** Can stall other updates and increase contention.

**11. Mutating the map from inside a `compute` callback.** Violates guidance/contract and risks recursive update errors.

**12. Misunderstanding `null`.** `ConcurrentHashMap` stores no null keys/values.

**13. Assuming `LongAdder` is always faster than `AtomicLong`.** Depends on contention and memory.

**14. Picking `LongAdder` for quotas needing exact instantaneous reads.** `sum` does not satisfy that requirement.

**15. Using an unsynchronized shared `HashMap` as a baseline.** Both data and benchmark numbers are invalid.

**16. Benchmarking a hot key and generalizing to spread keys.** Two completely different contention profiles.

**17. Mixing cold inserts with steady updates.** Allocation/resizing distorts comparison.

**18. Skipping warmups/forks on tiny loops.** JIT/GC/scheduler noise dominates.

**19. Using one `System.nanoTime` measurement to declare a winner.** Repeated benchmarks in controlled conditions are required.

**20. Comparing raw times across different total work.** Distinguish strong scaling from scaled workloads.

**21. Omitting JDK and CPU metadata.** Results become irreproducible.

**22. Looking solely at throughput.** Ignoring tail latency, allocations, and heap.

**23. Treating `concurrencyLevel` as a fixed modern segment-lock count.** Current APIs make no such promise.

**24. Treating live iterators/size as consistent snapshots.** CHM offers weak consistency.

**25. Ignoring integer overflow.** High update rates over long runs can wrap around.

**26. Skipping executor cleanup.** Leaked test threads distort subsequent measurements.

## 17. Self-study questions

1. Why is `ConcurrentHashMap` thread-safe yet `get+put` can lose updates?
2. With four workers all reading 0 and writing value + 1, what is the final value?
3. What problem does `merge` solve?
4. When is `LongAdder` well suited, and what is `sum`'s limitation?
5. How does `AtomicLong` differ from `LongAdder` when exact reads between updates are needed?
6. With 8 workers each incrementing the same key 10,000 times, what is the expected total?
7. Why does `map.size() == 1` not prove the update count is right?
8. How do `CountDownLatch` `ready`/`start` help test contention?
9. Why must you check `Future.get` and timeouts?
10. How does a hot key differ from spread keys in contention?
11. Why test Zipf/skewed distributions?
12. How do strong scaling and weak scaling differ?
13. If 1-worker throughput = 100k and 4-worker = 300k, what is efficiency at 4?
14. Why measure with JMH instead of a single `System.nanoTime` run?
15. How do `@State(Scope.Benchmark)` and `@State(Scope.Thread)` differ in benchmarks?
16. What different questions do JMH and jcstress answer?
17. Why is `LongAdder.sumThenReset` unsuitable as an atomic snapshot mid-write?
18. Why does `merge` not form a transaction when modifying two keys?
19. When key cardinality grows very large, which resources must be monitored?
20. Why can't `ConcurrentHashMap` in one JVM provide a consistent global counter across multiple nodes?

**Suggested answers:** (1) Compound read-modify-write is not atomic. (2) 1, because all four write from the stale value. (3) Atomic per-mapping update. (4) High-write statistics; `sum` is not an atomic snapshot during updates. (5) `AtomicLong` holds one atomic value, `LongAdder` distributes updates. (6) 80,000. (7) `size` counts keys. (8) Ensures all workers are ready to start together. (9) To avoid missing task failures or hangs. (10) Hot shares one counter, spread separates keys. (11) Real traffic is often skewed. (12) Fixed total work vs. work scaling with workers. (13) 0.75. (14) JMH provides warmup, forks, and multiple iterations. (15) Shared map vs. per-thread state. (16) Performance vs. interleaving/correctness. (17) Not atomic while writers run. (18) Atomic per key, not across keys. (19) Heap, allocations, GC, cache. (20) State lives inside one process without distributed coordination or transactions.

## Summary

**Correctness first, performance second.** `ConcurrentHashMap` protects individual operations yet does not turn `get+put` into an atomic increment. Use `merge`/`compute` for mapping updates; `LongAdder` for heavy-write statistics when non-atomic live `sum` is acceptable; `AtomicLong` when atomic operations on a single counter are required. In tests, use latches, propagate exceptions, and await all futures before checking totals. In benchmarks, separate hot/spread/skewed distributions, use warmup/forks, and measure both throughput and resource usage. Never promise linear scaling or a single best implementation for every workload.

### Official documentation, still applicable

- [Oracle Java SE 26 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Oracle Java SE 26 — LongAdder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Oracle Java SE 26 — AtomicLong](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html)
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh)
- [OpenJDK — Java Concurrency Stress (jcstress)](https://github.com/openjdk/jcstress)
