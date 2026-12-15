# Concurrent Event Counting with Maps and Accumulators in Java

## 1. Problem: Multiple Threads Recording Events Simultaneously

Applications often need to count occurrences of each event kind: requests per endpoint, logins, transactions per status, messages per topic, or errors per code. When multiple threads process events concurrently, multiple threads may update the same counters.

For instance, suppose we track two metrics:

- **Per-key counters:** a map storing how many times each event type occurred.
- **Total accumulator:** a counter tracking the total number of processed events.

If you use an ordinary `HashMap` and a plain `long` variable and let multiple threads increment them, updates can be lost. Two threads read the same old value, both add one, and each overwrites the other's write. The final count is smaller than the actual number of events.

Java provides the right concurrency tools: `ConcurrentHashMap` for thread-safe map updates, `LongAdder` for high-contention counters, `AtomicLong` for a single atomic counter, and `Collectors.groupingByConcurrent()` when the problem can be expressed as a Stream reduction.

**Goal:** choose the right data structures for maps and accumulators, guarantee zero lost updates, read results at the right boundary, and verify with a deterministic program.

## 2. Why `count++` Is Unsafe Across Multiple Threads

The expression:

```java
count++;
```

looks like a single operation, but on an ordinary integer variable it is semantically a read-add-write sequence:

```java
long current = count;
long next = current + 1;
count = next;
```

Suppose `count` starts at 10:

1. Thread A reads 10.
2. Thread B also reads 10.
3. Thread A computes 11.
4. Thread B also computes 11.
5. Thread A writes 11.
6. Thread B writes 11.

Two events happened, yet the counter increased only once. This is a lost-update bug.

`volatile` does not fix this. `volatile` provides visibility and ordering guarantees for the variable, not atomicity for a read-modify-write sequence.

```java
volatile long count = 0L;
count++; // Still loses updates when multiple threads run concurrently.
```

You need an atomic operation such as `AtomicLong.incrementAndGet()`, `LongAdder.increment()`, or synchronized access over a critical section.

## 3. Why `HashMap` Is Unsuitable for Concurrent Updates

`HashMap` does not support concurrent modification by multiple threads without external synchronization. When multiple threads call `put`, `compute`, `merge`, or structurally modify the map simultaneously, the program can suffer race conditions, wrong results, or undefined behavior.

Unsafe example:

```java
Map<String, Long> counts = new HashMap<>();

events.parallelStream().forEach(type -> {
    Long oldValue = counts.get(type);
    counts.put(type, oldValue == null ? 1L : oldValue + 1L);
});
```

There are two bugs here:

- `HashMap` is not thread-safe for concurrent writes.
- The `get`-then-`put` sequence is a read-modify-write; even if each individual operation were synchronized, the two steps could still interleave.

Do not use `Collections.synchronizedMap()` and assume multi-step call sequences become automatically atomic. The wrapper synchronizes individual methods; if you need read-then-update as one atomic step, either synchronize on the map's monitor explicitly or use a concurrent map's atomic APIs.

## 4. `ConcurrentHashMap`: A Thread-Safe Map for Concurrent Operations

`ConcurrentHashMap` is a map designed for concurrent access. Multiple threads can read and update entries through its API without locking the entire map inside a single `synchronized` block.

Creating a map:

```java
ConcurrentMap<String, Long> counts = new ConcurrentHashMap<>();
```

Useful methods for atomic per-key updates:

- `putIfAbsent(key, value)`.
- `computeIfAbsent(key, mappingFunction)`.
- `compute(key, remappingFunction)`.
- `merge(key, value, remappingFunction)`.
- `replace(key, oldValue, newValue)`.
- `remove(key, value)`.

These methods perform per-key updates under the concurrent map's atomic semantics. They do not turn arbitrary sequences of separate method calls into a multi-step transaction.

### 4.1. Do not use `get` then `put` to increment a counter

Easy to write, wrong under concurrent updates:

```java
Long oldValue = counts.get(type);
counts.put(type, oldValue == null ? 1L : oldValue + 1L);
```

Two threads can read the same old value and overwrite each other. Use `merge`, `compute`, or a map storing a thread-safe counter object.

### 4.2. Using `merge` with immutable `Long` values

Concise approach:

```java
counts.merge(type, 1L, Long::sum);
```

`merge` atomically updates the mapping for that key. If absent, the value becomes `1L`; if present, `Long::sum` adds the old value and `1L`.

This is easy to read and works well for moderate update rates. When a hot key receives heavy updates, writes to that key still coordinate with each other, and a new boxed `Long` is produced on each addition.

### 4.3. Using `compute` for richer update rules

```java
counts.compute(type, (key, oldValue) ->
    oldValue == null ? 1L : oldValue + 1L);
```

The remapping function receives the key and current value and returns the new value. Returning `null` removes the mapping. Never perform recursive map updates on the same map inside a remapping function; keep the function short, simple, and free of external side effects.

## 5. `LongAdder`: Accumulator for High-Concurrency Increments

`LongAdder` lives in `java.util.concurrent.atomic` and was added in Java 8. It is designed for scenarios where many threads frequently add to or increment a counter. Instead of forcing all threads to contend on a single variable like `AtomicLong`, `LongAdder` can spread updates across internal cells and sum them on read.

Usage:

```java
LongAdder total = new LongAdder();

total.increment();
total.add(5L);

long current = total.sum();
```

Common methods:

| Method | Meaning |
| --- | --- |
| `increment()` | Add one |
| `decrement()` | Subtract one |
| `add(long x)` | Add a given amount |
| `sum()` | Read the current sum |
| `reset()` | Reset the counter |
| `sumThenReset()` | Read the sum then reset |

### 5.1. When to choose `LongAdder`?

Choose `LongAdder` when:

- Many threads update the same counter.
- High update throughput under contention is desired.
- Results are mainly read after a processing phase.
- The read value is not used as an exact synchronization condition mid-update.

It is a great fit for metrics, event counters, request counts, error counts, and cumulative statistics.

### 5.2. `sum()` during active updates is not an atomic snapshot

`LongAdder.sum()` sums internal cells to compute the total at read time. While threads are still updating, the result is not an atomic snapshot at a single instant. It works well for live monitoring metrics, not for synchronization checks requiring an exact linearizable value.

Once all workers finish and updates cease, `sum()` returns a stable final total. The complete example below waits for all `Future`s to finish before reading.

### 5.3. `reset()` and `sumThenReset()` require a synchronization boundary

Do not reset a counter while other threads are still incrementing if you cannot afford losing or misattributing events across interval boundaries. `sumThenReset()` is not an atomic transaction across concurrent updates. Design explicit snapshot/reset boundaries, synchronize appropriately, or swap epoch-scoped counters.

### 5.4. `LongAdder` does not replace all `AtomicLong` use cases

`LongAdder` does not provide `compareAndSet`, `getAndIncrement`, or conditional updates based on the current value. If you need unique sequence generation, threshold enforcement, exact token buckets, or state coordination, look at `AtomicLong`.

## 6. `AtomicLong`: Atomic Counter with Exact Reads

`AtomicLong` has been available since the introduction of `java.util.concurrent.atomic` and remains a current API.

```java
AtomicLong total = new AtomicLong();

long next = total.incrementAndGet();
long current = total.get();
boolean changed = total.compareAndSet(10L, 11L);
```

Useful methods:

- `incrementAndGet()` and `getAndIncrement()`.
- `addAndGet(delta)` and `getAndAdd(delta)`.
- `get()`, `set(value)`.
- `compareAndSet(expected, update)`.
- `updateAndGet(function)` and `getAndUpdate(function)`.

`AtomicLong` fits when every read must observe an atomic value and the application requires CAS or conditional updates. Under high write contention from many threads on a single counter, `LongAdder` typically offers higher throughput, though with different read/update semantics.

### 6.1. Quick choice between `LongAdder` and `AtomicLong`

| Need | Typically Suitable Choice |
| --- | --- |
| Counting metrics with many writers | `LongAdder` |
| Summing after workers complete | `LongAdder` |
| Issuing unique sequence numbers | `AtomicLong` |
| CAS or conditional updates | `AtomicLong` |
| Reading exact atomic values for decisions | `AtomicLong` |
| Low-contention counter needing a simple API | Either can work |

Do not choose solely by class name. Choose by required semantic guarantees and measure on real workloads when performance matters.

## 7. Map Holding `LongAdder`: A Common Per-Key Counting Pattern

For multiple event kinds, use `ConcurrentHashMap<K, LongAdder>`:

```java
ConcurrentMap<String, LongAdder> counts = new ConcurrentHashMap<>();

counts.computeIfAbsent(type, key -> new LongAdder())
      .increment();
```

The two steps serve distinct roles:

1. `computeIfAbsent` creates and registers a `LongAdder` for the key if absent.
2. `increment()` updates that key's thread-safe counter.

When multiple threads see the same event type, they retrieve the same `LongAdder` instance and increment it using `LongAdder`'s API.

This is a standard frequency-map idiom:

```java
ConcurrentHashMap<String, LongAdder> frequencies =
    new ConcurrentHashMap<>();

for (String word : words) {
    frequencies.computeIfAbsent(word, ignored -> new LongAdder())
               .increment();
}
```

In `ConcurrentHashMap`, `computeIfAbsent` installs the mapping atomically. The mapping function should be short, simple, and avoid mutating the same map recursively. Constructing a new `LongAdder` fits well.

### 7.1. A thread-safe map does not make value objects thread-safe

`ConcurrentHashMap` protects map operations. If the value is an arbitrary mutable object, operations on that object still need their own thread safety.

For example:

```java
ConcurrentMap<String, ArrayList<String>> map =
    new ConcurrentHashMap<>();

map.computeIfAbsent(type, key -> new ArrayList<>()).add(event);
```

`computeIfAbsent` safely inserts the mapping, yet `ArrayList.add()` does not become thread-safe simply by living inside a `ConcurrentHashMap`. Multiple threads adding to the list still cause race conditions.

For counters, use `LongAdder` or `AtomicLong` as values so the value itself also supports concurrent updates.

### 7.2. Never remove mappings while threads still hold references to the adder

If one thread retrieves an old `LongAdder`, another thread removes the key, and a third thread inserts a fresh adder for the same key, increments split across two objects. Some updates will be absent from the current map entry.

If keys must be removed or reset, use an explicit synchronization boundary or an epoch/snapshot design. Do not freely mix `remove` with `computeIfAbsent` and `increment` while writers are active.

## 8. Counting Both Total and Per-Type Events Together

A frequent requirement is counting both per-type counts and an overall total. You can maintain:

```java
ConcurrentMap<String, LongAdder> byType =
    new ConcurrentHashMap<>();
LongAdder total = new LongAdder();
```

When handling each event:

```java
byType.computeIfAbsent(type, key -> new LongAdder()).increment();
total.increment();
```

Once all workers finish, read `total.sum()` and each `LongAdder.sum()` in the map.

**Snapshot note:** the two increments are two separate operations. While workers are running, a reader inspecting `total` and `byType` may observe them at slightly different moments; `total` and the sum of map entries need not match mid-flight. After waiting for all workers to complete, the data stabilizes and can be asserted:

```text
total == sum(byType.values())
```

If the business requires a strictly consistent snapshot while events are actively arriving, design a dedicated snapshot/locking mechanism or single-writer event log; two independent `LongAdder`s do not form a shared transaction.

## 9. Using `Collectors.groupingByConcurrent()` When Input Is a Stream

If data already resides in a collection and you want to group via a parallel stream, use a collector instead of sharing an external map:

```java
ConcurrentMap<String, Long> counts =
    events.parallelStream().collect(
        Collectors.groupingByConcurrent(
            Function.identity(),
            Collectors.counting()
        )
    );
```

`groupingByConcurrent` returns a `ConcurrentMap` and is a concurrent, unordered collector. `Collectors.counting()` computes counts per key. This expresses grouping directly and lets the Stream framework manage the reduction.

### 9.1. When to use a collector instead of an external mutable map?

Use `groupingByConcurrent` when:

- The data source is a `Stream`.
- Results are needed only once `collect` completes.
- You do not need to update the map from independent threads outside the pipeline.
- You want to avoid shared side effects inside `forEach`.

For sequential streams, `Collectors.groupingBy()` is also appropriate. On parallel streams, `groupingBy()` may merge intermediate maps; `groupingByConcurrent()` can reduce map merging depending on data and contention.

### 9.2. `groupingByConcurrent` does not guarantee speedup in all cases

If most events hit a single hot key, contention on that key can still be high. With high key cardinality, map and object overhead increases. Measure with production-like key distributions before concluding which collector is faster.

### 9.3. Framework-managed collector vs. side effects in `forEach`

The code below updates a shared map unnecessarily when a collector would suffice:

```java
ConcurrentMap<String, LongAdder> counts = new ConcurrentHashMap<>();

events.parallelStream().forEach(type ->
    counts.computeIfAbsent(type, key -> new LongAdder()).increment()
);
```

It may produce correct counts because both map and value support concurrency, yet the pipeline relies on external side effects. `groupingByConcurrent` usually expresses aggregation intent more cleanly and is easier to test.

## 10. Local Variables in Lambdas and the Effectively Final Error

Java requires local variables captured by a lambda to be `final` or effectively final. Thus the following does not compile:

```java
long total = 0L;

events.forEach(event -> total++);
```

`total` is modified after declaration, so it is not effectively final. This rule also prevents one kind of unsafe shared mutable local state.

Some developers try a single-element array to bypass the compiler:

```java
long[] total = {0L};
events.parallelStream().forEach(event -> total[0]++);
```

This is still not thread-safe. The array holds a single mutable slot; multiple threads incrementing it still lose updates.

Use an object with an appropriate concurrent API:

```java
LongAdder total = new LongAdder();

events.parallelStream().forEach(event -> total.increment());
```

The reference `total` never changes, so it can be captured, while internal state updates safely through `LongAdder`. Even so, if simply summing stream elements, `mapToLong(...).sum()` or `collect()` is usually a cleaner expression.

## 11. Choosing a Counting Strategy by Problem Shape

| Problem | Approach to Consider |
| --- | --- |
| Count one event kind, many writers | `LongAdder` |
| Count one event kind, need CAS/sequences | `AtomicLong` |
| Count by key, many writers | `ConcurrentHashMap<K, LongAdder>` |
| Count by key with immutable values | `ConcurrentHashMap.merge()` |
| Group a collection via parallel stream | `groupingByConcurrent()` |
| Group sequentially | `groupingBy()` |
| Simple sum on a numeric stream | `mapToLong(...).sum()` |
| Aggregate multiple fields per element | `collect()` with appropriate accumulator/combiner |

Do not introduce a concurrent map if only a single total is needed. Conversely, do not use a single global `LongAdder` if distinct keys must be tracked.

## 12. Complete Java 8 Program: Counting 10,000 Events Across 4 Workers

The program below creates 10,000 events with a deterministic distribution, splits them into four ranges, and assigns them to four workers. Each worker updates both the per-type map and a total counter.

- `ConcurrentHashMap<String, LongAdder>` tracks per-type counts.
- `LongAdder total` tracks the total event count.
- `Future.get()` waits for each worker to complete and propagates worker exceptions to the main thread.
- `TreeMap` produces an ordered snapshot so stdout is easy to inspect.
- The program verifies the total and each per-type count before printing.

Create file **`ConcurrentEventCounterDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

public class ConcurrentEventCounterDemo {
    private static List<String> createEvents() {
        List<String> events = new ArrayList<>(10000);

        for (int i = 0; i < 10000; i++) {
            int slot = i % 10;

            if (slot < 4) {
                events.add("LOGIN");
            } else if (slot < 7) {
                events.add("PURCHASE");
            } else {
                events.add("LOGOUT");
            }
        }

        return events;
    }

    public static void main(String[] args) throws Exception {
        final List<String> events = createEvents();
        final ConcurrentMap<String, LongAdder> byType =
            new ConcurrentHashMap<>();
        final LongAdder total = new LongAdder();

        final int workerCount = 4;
        ExecutorService pool =
            Executors.newFixedThreadPool(workerCount);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int worker = 0; worker < workerCount; worker++) {
                final int from =
                    worker * events.size() / workerCount;
                final int to =
                    (worker + 1) * events.size() / workerCount;

                futures.add(pool.submit(() -> {
                    for (int i = from; i < to; i++) {
                        String type = events.get(i);

                        byType.computeIfAbsent(
                            type, key -> new LongAdder()
                        ).increment();

                        total.increment();
                    }
                }));
            }

            for (Future<?> future : futures) {
                future.get();
            }

            pool.shutdown();
            if (!pool.awaitTermination(1, TimeUnit.MINUTES)) {
                throw new IllegalStateException(
                    "workers did not terminate");
            }

            Map<String, Long> snapshot = new TreeMap<>();
            for (Map.Entry<String, LongAdder> entry
                    : byType.entrySet()) {
                snapshot.put(entry.getKey(), entry.getValue().sum());
            }

            if (total.sum() != events.size()) {
                throw new AssertionError("total count mismatch");
            }
            if (!Long.valueOf(4000L).equals(snapshot.get("LOGIN"))) {
                throw new AssertionError("LOGIN count mismatch");
            }
            if (!Long.valueOf(3000L).equals(snapshot.get("LOGOUT"))) {
                throw new AssertionError("LOGOUT count mismatch");
            }
            if (!Long.valueOf(3000L).equals(snapshot.get("PURCHASE"))) {
                throw new AssertionError("PURCHASE count mismatch");
            }

            System.out.println("total=" + total.sum());
            for (Map.Entry<String, Long> entry : snapshot.entrySet()) {
                System.out.println(
                    entry.getKey() + "=" + entry.getValue());
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Compile and run using a modern JDK supporting `--release`:

```bash
javac --release 8 -encoding UTF-8 ConcurrentEventCounterDemo.java
java ConcurrentEventCounterDemo
```

If using JDK 8 directly, omit `--release 8` from the `javac` command; all classes and methods in this example exist in Java 8.

**Exact stdout:**

```text
total=10000
LOGIN=4000
LOGOUT=3000
PURCHASE=3000
```

## 13. Why Does This Program Produce Deterministic Results?

### 13.1. Deterministic input distribution

In every group of ten events:

- Four events are `LOGIN`.
- Three events are `PURCHASE`.
- Three events are `LOGOUT`.

Across 10,000 events, expected counts are 4,000, 3,000, and 3,000. The total is 10,000.

### 13.2. Workers process disjoint slices

With four workers, each worker receives an index range. The ranges do not overlap and cover the full list. Every event is processed exactly once in this program.

### 13.3. `Future.get()` establishes a completion boundary

The main thread calls `get()` on every future. Once all calls return, worker execution is complete; any worker exception is also propagated to the caller via `ExecutionException`.

After this boundary, no writers in the example continue updating the map or `LongAdder`. Reading `sum()` and building the snapshot at this point produces a stable final result.

### 13.4. `TreeMap` is used only to sort display output

`TreeMap` is constructed after workers complete, strictly on the main thread. It does not participate in concurrent updates. Its purpose is deterministic key ordering, independent of `ConcurrentHashMap`'s iteration order.

## 14. Variant Using `ConcurrentHashMap.merge()`

If `LongAdder` is not needed as the value, a map of `Long` counts can be used:

```java
ConcurrentMap<String, Long> counts = new ConcurrentHashMap<>();

for (String type : events) {
    counts.merge(type, 1L, Long::sum);
}
```

In parallel processing:

```java
events.parallelStream().forEach(type ->
    counts.merge(type, 1L, Long::sum)
);
```

Each `merge` updates the key's mapping atomically. Note, however, that `parallelStream().forEach` still mutates a map outside the pipeline. If the goal is purely grouping a stream, prefer `groupingByConcurrent()`.

Choose `merge` when:

- You want a concise update expression.
- You want the map value type to be `Long`.
- Per-key update frequency is not excessively hot, or performance has been measured.
- You want to read values directly from the map after writers finish.

Choose `ConcurrentHashMap<K, LongAdder>` when:

- Certain keys receive heavy concurrent updates.
- Counters are primarily incremented and summed.
- Non-atomic `sum()` read semantics while writers are active are acceptable.

## 15. Variant Using `groupingByConcurrent()`

When data is already in a collection, let a collector manage accumulation:

```java
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

ConcurrentMap<String, Long> counts =
    events.parallelStream().collect(
        Collectors.groupingByConcurrent(
            Function.identity(),
            Collectors.counting()
        )
    );
```

You can verify the total:

```java
long total = counts.values().stream()
    .mapToLong(Long::longValue)
    .sum();
```

Here `total` is computed after `collect` finishes, eliminating any shared mutable counter inside the pipeline. For simple frequency statistics, this is often the cleanest and easiest form to test.

If multiple metrics per type are needed, use an appropriate downstream collector or a custom accumulator type. Never nest multiple external shared maps/counters if a single collector can express the same aggregation.

## 16. Using `LongAccumulator` for General Accumulation

Java 8 also includes `LongAccumulator`, allowing a custom accumulation function and identity value:

```java
LongAccumulator max =
    new LongAccumulator(Long::max, Long.MIN_VALUE);

max.accumulate(12L);
max.accumulate(35L);

System.out.println(max.get());
```

It is useful for operations like `max`/`min` or others with a valid identity. For results to remain independent of order and grouping, the accumulation function should be associative and commutative, and the identity must match the operation.

Counting events only adds one, so `LongAdder` is usually simpler. Do not use `LongAccumulator` merely as an alias for a basic counter.

## 17. Testing Correctness of Concurrent Counters

A solid test computes expected counts beforehand, runs multiple workers, waits for all workers to finish, and checks both each key and the total.

Things to verify:

1. Each input event is processed exactly once in the test.
2. Total count equals the number of input events.
3. Sum of per-key counts equals the overall total after workers complete.
4. Absent keys never get spurious mappings.
5. Duplicate keys increment accurately.
6. Value suppliers follow the API properly; never share one `LongAdder` improperly across keys.
7. Exceptions inside workers are never ignored.
8. Snapshots are read after a completion boundary when exact final counts are asserted.

Never use `Thread.sleep()` to guess that workers finished. Use `Future.get()`, `CountDownLatch`, `Phaser`, or another completion mechanism with explicit happens-before semantics.

### 17.1. Testing across multiple runs and key distributions

A single passing run does not prove the absence of race conditions. Repeat tests with:

- A single key to maximize contention.
- Uniformly distributed keys.
- A few very hot keys plus many rare keys.
- Empty input and single-element input.
- Event counts not divisible by the worker count.
- More workers than keys.
- More workers than events.

Testing with a single key is particularly effective at exposing lost updates in `get`-then-`put` implementations.

### 17.2. Testing snapshots while writers are active

If the product needs a dashboard or endpoint reading metrics while writers are active, define the expected consistency guarantee. `LongAdder.sum()` and iterating over `ConcurrentHashMap` can reflect in-progress state; they suit near-real-time metrics rather than a transactionally consistent map-wide snapshot.

If an exact snapshot is needed, design an explicit synchronization point, copy-on-write, or epoch scheme. Never call `sum()` repeatedly assuming all readings represent one frozen instant.

## 18. Performance, Contention, and Memory

### 18.1. Hot keys

If most events share one key, many threads update the same value. `LongAdder` is designed to reduce contention on hot counters. `AtomicLong` is simpler, though it can create a contention hotspot on a single variable.

### 18.2. High cardinality

If every event generates a new key, the map grows continuously. One `LongAdder` per key also consumes memory. Define:

- Whether keys have a bounded domain.
- When keys expire.
- Whether keys can be normalized or grouped.
- Whether key count must be capped.
- Whether eviction/resets coordinate safely with active writers.

### 18.3. Do not reset arbitrarily to slice time windows

Calling `sumThenReset()` during active updates blurs event boundaries between windows. If per-minute or per-hour metrics are needed, consider bucketed/epoch maps, periodic accumulator swaps with coordinated handoff, or a metrics library that natively supports windowed aggregation.

### 18.4. Benchmark with realistic workloads

Never assume `LongAdder` always beats `AtomicLong`, or `groupingByConcurrent` always beats `merge`. Performance depends on thread count, key distribution, read/write ratio, event creation cost, GC, and hardware.

Use JMH for microbenchmarks with warm-up, measurement, and forks. Benchmarks must compare identical data and semantics; never mix console I/O into counter-update measurements.

## 19. Common Mistakes and Fixes

1. **Using `count++` on a shared `long`.** Non-atomic read-modify-write; use `LongAdder`, `AtomicLong`, or locking.
2. **Thinking `volatile long` makes `count++` safe.** `volatile` provides visibility/ordering, not atomic increment.
3. **Using `HashMap` across multiple writers.** Use `ConcurrentHashMap` or proper external synchronization.
4. **Using `get()` then `put()` to increment counts.** Steps interleave; use `merge`, `compute`, or `LongAdder`.
5. **Assuming `ConcurrentHashMap` makes value objects thread-safe.** Mutable values need their own thread safety.
6. **Putting an `ArrayList` inside a concurrent map and calling `add`.** A thread-safe map does not protect the list.
7. **Using `LongAdder.sum()` for exact mid-update decisions.** In-flight reads are not atomic snapshots.
8. **Using `LongAdder` to issue unique sequences.** Use `AtomicLong` with `incrementAndGet()`.
9. **Resetting an adder while writers still run.** Can lose or misclassify updates; use a synchronization boundary.
10. **Using a single-element array to work around effectively final.** The array is still unsafe shared mutable state.
11. **Using `parallelStream().forEach` with an ordinary map.** Choose a collector or concurrent map/value.
12. **Assuming every map method call combines into a multi-step transaction.** Only individual atomic API semantics are guaranteed.
13. **Removing keys while threads still hold old `LongAdder` references.** Updates split between old and new adders.
14. **Ignoring exceptions in `Future`.** Call `get()` to surface worker failures.
15. **Using `sleep` to wait for completion.** Use `Future`/latches/phasers.
16. **Reading the map while writers run and comparing it against `total` as a snapshot.** Compare only after a barrier or use a snapshot protocol.
17. **Counting retried events without deduplication.** Retries can double-count.
18. **Treating a counter as an exactly-once mechanism.** Counters count executions; deduplication requires event IDs/idempotency stores.
19. **Leaving key cardinality unbounded.** Map and per-key counters can grow memory without bound.
20. **Using `LongAdder` for conditional updates.** Use `AtomicLong` or locks when CAS/threshold semantics are needed.
21. **Using `groupingByConcurrent` without measuring hot keys.** A single hot key still experiences contention.
22. **Summing with a shared counter when a collector already does it.** Use `collect`, `count`, or numeric reductions where suitable.
23. **Assuming updating two counters creates a consistent snapshot.** Updating the map and `total` are two separate operations.
24. **Not defining an overflow policy.** `long` counters can overflow; if overflow detection is needed, design checked updates and synchronization.
25. **Judging performance from a single run.** Use repeatable benchmarks on realistic workloads.

## 20. Choosing Semantics Based on Business Requirements

Before picking an API, answer these questions:

- Are you counting one total or per multiple keys?
- How many writers update concurrently?
- Are keys hot or evenly distributed?
- Do you read during updates or only after completion?
- Must reads be atomically exact or are near-real-time metrics acceptable?
- Do you need sequence numbers or threshold checks?
- Can retries or duplicate events occur?
- Do you need a consistent snapshot across `total` and all groups?
- Can keys grow without bound?
- Can the task be expressed as a Stream collector instead of side effects?

These answers determine whether to use `LongAdder`, `AtomicLong`, `ConcurrentHashMap.merge`, a map of adders, or `groupingByConcurrent`.

## 21. Review Questions and Answers

**1. Why is `count++` unsafe across multiple threads?**  
Because it is a read, add, and write sequence; two threads can read the same value and overwrite each other's result.

**2. Does `volatile` fix lost updates?**  
No. `volatile` handles visibility/ordering, not making increments atomic.

**3. Why is `HashMap` unsuitable for multiple writers?**  
It does not support concurrent structural modification without external synchronization.

**4. What does `ConcurrentHashMap` protect?**  
Concurrent map operations; mutable values still need their own thread safety.

**5. Which API atomically increments a `Long` value in a concurrent map?**  
`merge(key, 1L, Long::sum)` or `compute(...)`.

**6. Why is `get` then `put` still wrong?**  
Because the combined sequence is not atomic; another thread's update can interleave in between.

**7. When is `LongAdder` a good fit?**  
When many threads frequently update a counter and totals are mostly read afterward or as monitoring metrics.

**8. When should you choose `AtomicLong`?**  
When CAS, unique sequences, conditional updates, or exact atomic reads for decisions are required.

**9. Is `LongAdder.sum()` an atomic snapshot while writers are running?**  
No. Once writers finish, the sum stabilizes for reading final results.

**10. Why does a map of `LongAdder`s fit frequency maps?**  
The map manages per-key entries; each `LongAdder` supports concurrent increments for that key.

**11. Does `ConcurrentHashMap` make an `ArrayList` value thread-safe?**  
No. The value must provide its own synchronization.

**12. What should a `computeIfAbsent` mapping function look like?**  
Short, simple, without recursive updates on the same map; creating `new LongAdder()` fits well.

**13. What result type does `groupingByConcurrent()` return?**  
A `ConcurrentMap<K, D>`, and it is a concurrent, unordered collector.

**14. When should you use `groupingByConcurrent` instead of a shared map?**  
When the input is a stream and the goal is grouping/aggregating at the end of the pipeline.

**15. Why cannot a local `long total` be incremented inside a lambda?**  
Captured local variables must be `final` or effectively final.

**16. Does a single-element array solve concurrency?**  
No. It only bypasses the capture restriction; incrementing still has a race condition.

**17. Why call `Future.get()` in the example?**  
To wait for workers to finish and propagate worker exceptions to the main thread.

**18. Why is `TreeMap` built only after workers finish?**  
To create an ordered snapshot on a single thread, not as a map for concurrent writes.

**19. Does a counter guarantee events are processed exactly once?**  
No. Retries or duplicate events can increment multiple times; deduplication requires event IDs and idempotency tracking.

**20. What is needed if a consistent snapshot between `total` and all keys is required while running?**  
Design a barrier, lock, or epoch/snapshot protocol; separate `LongAdder`s do not form a joint transaction.

## 22. Official API Documentation

- [ConcurrentHashMap — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic operations `compute`, `computeIfAbsent`, `merge`, and concurrent access semantics.
- [LongAdder — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): `increment`, `add`, `sum`, `reset`, contention, and sum-reading semantics.
- [AtomicLong — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): CAS, increment, add, and atomic updates.
- [LongAccumulator — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html): general accumulation with an identity.
- [Collectors — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `groupingBy`, `groupingByConcurrent`, `counting`, and downstream collectors.
- [ConcurrentHashMap — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentHashMap.html): confirms the concurrent map APIs used in the example exist since Java 8.
- [LongAdder — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/LongAdder.html): confirms the striped counter has existed since Java 8.
- [Stream — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `collect`, parallel streams, and reduction operations.

All APIs in the sample program date back to Java 8. You do not need `Hashtable`, `Vector`, internal JDK APIs, or deprecated libraries for concurrent event counting.

**Final rule:** the map must be safe for per-key updates, the values must be safe for concurrent accumulation, and totals should only be treated as a final snapshot after an explicit completion boundary. With many writers and metrics counters, `ConcurrentHashMap<K, LongAdder>` is a practical pattern; for CAS/sequences use `AtomicLong`, and for stream aggregations consider `groupingByConcurrent()`.