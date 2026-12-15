# LongAdder, DoubleAdder, and Reducing Update Contention in Java

## 1. The problem: multiple threads updating one variable

Suppose a system receives tens of thousands of requests per second, and multiple workers all need to increment a request counter. If you use a regular `long` variable and write `count++`, the read-add-write operation is not atomic. Two threads can both read 10, both compute 11, and both write 11: one increment is lost. Using `volatile long` also does not turn an increment into an atomic operation.

One safe option is **AtomicLong.incrementAndGet()**. Every thread updates a single atomic value, preserving every increment and allowing the caller to immediately obtain the new value after incrementing. However, when many threads continuously contend over **the same data location**, updates can become a hotspot.

Since Java 8, **LongAdder** and **DoubleAdder** in `java.util.concurrent.atomic` provide an optimization for the case where **many threads update the same sum, but reading the sum happens less frequently**. Instead of forcing every update to contend on a single variable, the implementation can expand into **multiple internal accumulation components** to spread out contention. When read, `sum()` combines the components into a single value.

These APIs still apply in modern JDKs. They are well suited for **statistics, metrics, event counting, and weighted sums**, but they are **not** a drop-in replacement for `AtomicLong` in every synchronization problem.

### Learning objectives

After studying this lesson, you can:

1. Explain **lost updates**, contention, and why an accumulation variable is distributed across multiple components.
2. Use the methods of **LongAdder**: `add`, `increment`, `decrement`, `sum`, `longValue`, `reset`, and `sumThenReset`.
3. Use **DoubleAdder.add(double)** for floating-point sums and explain floating-point rounding error.
4. Understand why **sum() is not an atomic snapshot** while threads are still updating.
5. Know when **sumThenReset/reset are only reliable in result when there are no concurrent updates**.
6. Compare **AtomicLong** and `LongAdder` by read/write requirements, atomic return values, compare-and-set, memory, and throughput.
7. Count correctly across multiple threads using `ExecutorService`, `Future.get`, and explicit synchronization points.
8. Build **ConcurrentHashMap<K,LongAdder>** as a frequency map/histogram.
9. Distinguish **LongAdder** from **LongAccumulator**, and **DoubleAdder** from **DoubleAccumulator**.
10. Choose the right approach for live metrics, time-windowed statistics, monetary amounts, monotonic sequence IDs, and active-count limits.
11. Avoid making performance claims without benchmarks; understand the mechanisms, JMH measurement conditions, and practical trade-offs.
12. Verify 7 standalone Java 17 programs with deterministic stdout output.

**Special Note and version:** The content covers only APIs and techniques that remain supported in modern Java. The classes `LongAdder`, `DoubleAdder`, `LongAccumulator`, and `DoubleAccumulator` are APIs introduced in Java 8; the standalone examples compile with **javac --release 17**. Legacy APIs are not recommended.

## 2. Atomicity and contention: two different problems

**Increment atomicity** is the guarantee that no update is lost when multiple threads perform increments concurrently. **Contention** is the condition in which multiple threads simultaneously try to update the same resource, reducing throughput due to write coordination or retries.

Counterexample:

~~~java
// COUNTEREXAMPLE: count++ is not atomic when multiple threads share the variable.
private long count = 0;
void increment() {
    count++;
}
~~~

With two threads executing concurrently, the increment is not a single atomic operation. Changing it to `volatile long` only improves value access/visibility properties; **it does not turn read-modify-write into an atomic increment**.

Traditional atomic solution:

~~~java
// Code snippet, requires import java.util.concurrent.atomic.AtomicLong.
AtomicLong count = new AtomicLong();
count.incrementAndGet(); // returns the new value in one atomic operation
long current = count.get();
~~~

`AtomicLong` provides atomic updates and reads on a single value, making it suitable when you need **exact update ordering, the immediate return value after incrementing, `compareAndSet`, `getAndSet`**, or state used for decision-making.

`LongAdder` also preserves accumulated updates according to its API when used properly, but **it does not have a single atomic value to read/`compareAndSet` like `AtomicLong`**. Thus, the two classes solve different problems: one provides atomic state on a single scalar, while the other optimizes **multi-writer accumulation throughput**.

## 3. How does LongAdder reduce contention?

According to the Javadoc, `LongAdder` maintains **one or more components holding a `long` sum**, starting at 0. When many threads contend on updates, the set of internal variables **can grow dynamically** to reduce the chance that every update must operate on the same location.

Conceptual diagram (not a guarantee of memory layout or cell count across all JDKs):

~~~text
Multiple threads incrementing a single counter:

Single-hotspot model:
Thread A -----\
Thread B ------> [AtomicLong: one value] -> atomic read
Thread C -----/
Thread D ----/

Contention-spreading model:
Thread A ------> [accumulation component 1]
Thread B ------> [accumulation component 2]
Thread C ------> [accumulation component 3]
Thread D ------> [accumulation component 4]
                         |
                         v
               sum() combines the components
~~~

OpenJDK implementations typically maintain a base value along with a set of cells to distribute updates when needed, using internal atomic operations. However, **base/cells and the specific distribution strategy are implementation details**, not a contract for application code to access or assume that the number of cells always equals the number of threads.

**Trade-offs:** `LongAdder` can consume more memory than `AtomicLong`, and `sum()` must read and combine multiple components. Under high contention and more updates than reads, expected throughput can be better. When contention is low or the sum is read very frequently, the benefit can be small or worse than a simple atomic variable. **There is no guarantee that `LongAdder` is always faster for every workload.**

### One update does not mean a full atomic snapshot

`LongAdder.add(1)` performs the update using the appropriate mechanism. However, because the total may reside across multiple components, `sum()` must combine them. While threads are still updating, reading the components sequentially **is not guaranteed by the Javadoc to be an atomic snapshot at a single point in time**. This detail determines when you should use `LongAdder`.

## 4. Essential LongAdder APIs

| API | Role | Notes |
|---|---|---|
| new LongAdder() | Creates a `long` sum variable initially equal to 0 | No initial value is passed via the constructor |
| add(long delta) | Adds a signed delta | Negative deltas can be used |
| increment() | Equivalent to `add(1)` | Returns `void`, **does not return the new sum** |
| decrement() | Equivalent to `add(-1)` | Returns `void` |
| sum() | Combines the components into a `long` | Not an atomic snapshot under concurrent updates |
| longValue() | Equivalent to `sum()` | Not an atomic read like `AtomicLong.get` |
| intValue() | Casts the `sum` result to `int` | Can lose data on narrowing conversion |
| reset() | Resets the sum to 0 | Only reliably meaningful when **there are no writers** |
| sumThenReset() | Gets the sum and then resets to 0 in effect | Not atomic with active writers updating concurrently |
| toString() | String representation of the current sum | Does not produce an atomic snapshot |

**Important:** `LongAdder` **does not have** `incrementAndGet()`, `getAndIncrement()`, `compareAndSet()`, or `getAndSet()`, nor does it have `AtomicLong.get()` with the same semantics. Do not invent a `sum()`-then-`add()` recipe to simulate compare-and-set or sequence-number allocation.

### Negative values and integer type

`LongAdder.add(-4)` is valid. You can use `increment`/`decrement` to track a statistical gauge, but you cannot use **`sum()` + condition then `add()`** to enforce an atomic constraint such as "allow at most 10 active users".

`LongAdder` uses a **64-bit signed `long`** and does not automatically check for integer overflow on every addition. If you need an exact sum larger than the `long` range, choose a numeric model with bounds/overflow detection or `BigInteger` with an appropriate synchronization strategy. **LongAdder does not automatically widen precision beyond `long`.**

## 5. Full Example 1 — Basic LongAdder, negative add, and reset without writers

Create the file **LongAdderBasicsDemo.java**:

~~~java
import java.util.concurrent.atomic.LongAdder;
public class LongAdderBasicsDemo {
    public static void main(String[] args) {
        LongAdder count = new LongAdder();
        System.out.println("initial=" + count.sum());
        count.add(10);
        count.increment();
        count.decrement();
        count.add(-4);
        System.out.println("sum=" + count.sum());
        System.out.println("longValue=" + count.longValue());
        System.out.println("flushed=" + count.sumThenReset());
        System.out.println("afterFlush=" + count.sum());
        count.add(3);
        count.reset();
        System.out.println("afterReset=" + count.sum());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~text
javac --release 17 LongAdderBasicsDemo.java
java LongAdderBasicsDemo
~~~

Stdout:

~~~text
initial=0
sum=6
longValue=6
flushed=6
afterFlush=0
afterReset=0
~~~

**Explanation:**

- Initialization starts at 0.
- After `add(10)`, `increment`, `decrement`, `add(-4)`, the sum = 10 + 1 - 1 - 4 = 6.
- `longValue()` equals `sum()` by contract.
- `sumThenReset()` returns 6 and then resets the adder to 0.
- After `add(3)` and `reset()`, the sum is 0 again.
- **In this demo only `main` updates**, so the reset operations do not race with writers. Do not use this demo as proof that `sumThenReset` is atomic when multiple threads call `add` concurrently.

## 6. AtomicLong vs. LongAdder: choose by business goal

| Criterion | AtomicLong | LongAdder |
|---|---|---|
| Nature | A single atomic `long` value | A sum across one or more components |
| Update + return new value | `incrementAndGet`/`addAndGet` | No atomic equivalent |
| Read value at a linearization point | Atomic `get()` | `sum()` is **not an atomic snapshot** |
| Compare-and-set | `compareAndSet` | Not supported |
| Swap value and get old value | `getAndSet` | Not available |
| High-volume updates from many threads | Yes, may contend on the same scalar | Designed to reduce contention |
| Memory cost | Usually more compact | Can be larger due to expanded components |
| Very frequent reads | Simple `get()` | `sum()` may have to sum multiple components |
| Use for metrics/frequencies | Can be used | Often suitable when writers are many and reads are infrequent |
| Use for sequence IDs / CAS control | Suitable | **Not suitable** |
| Reset concurrently with writers | `getAndSet(0)` is an atomic operation on a scalar | `sumThenReset` is not atomic with writers |
| Guaranteed always faster | No | No |

Concrete throughput numbers depend on CPU, thread count, read/write ratio, memory layout, JDK, and benchmark methodology. Under low contention, the two types may perform similarly; actual benchmarking shows which choice fits best.

**Selection examples:**

- Counting total requests to plot metrics every 10 seconds: `LongAdder` usually makes sense.
- Generating a sequence number that must be unique within a process: `AtomicLong.incrementAndGet` has the right semantics.
- Limiting running tasks to at most N with an atomic decision: `AtomicLong` CAS or a semaphore; do not use `LongAdder.sum()` as a control gate.
- Finalizing exact transaction totals while writers remain active: requires a consistent synchronization/snapshot protocol, not just calling `LongAdder.sum()`.

## 7. Full Example 2 — Multiple threads updating LongAdder and AtomicLong

Create the file **ConcurrentAdderDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ConcurrentAdderDemo {
    public static void main(String[] args) throws Exception {
        final int workers = 4;
        final int perWorker = 10_000;
        LongAdder striped = new LongAdder();
        AtomicLong atomic = new AtomicLong();
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        try {
            List<Future<?>> results = new ArrayList<>();
            for (int w = 0; w < workers; w++) {
                results.add(pool.submit(() -> {
                    start.await();
                    for (int i = 0; i < perWorker; i++) {
                        striped.increment();
                        atomic.incrementAndGet();
                    }
                    return null;
                }));
            }
            start.countDown();
            for (Future<?> result : results) result.get();
            System.out.println("expected=" + workers * perWorker);
            System.out.println("longAdder=" + striped.sum());
            System.out.println("atomicLong=" + atomic.get());
            System.out.println("matches=" + (striped.sum() == atomic.get()));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 ConcurrentAdderDemo.java
java ConcurrentAdderDemo
~~~

Stdout:

~~~text
expected=40000
longAdder=40000
atomicLong=40000
matches=true
~~~

**Explanation:**

1. Four workers wait together on the start latch, then each increments **10,000 times**.
2. Each iteration updates both `LongAdder` and `AtomicLong` to compare results. This is **not a throughput benchmark**, because the same loop performs both updates.
3. `Future.get()` waits for all four workers. After the writers finish, calling `LongAdder.sum()` no longer competes with updates, so the result reflects 4 × 10,000 = 40,000.
4. Getting the same result after quiescence **does not** mean `LongAdder.sum()` is an atomic snapshot while writers are active.
5. `shutdownNow` in `finally` cleans up the pool if a task fails; in a real service, use an owner-managed lifecycle, handle interrupted tasks, and shut down according to policy.

**Do not conclude** "LongAdder is faster than AtomicLong" just from this demo: the program does not measure time, JIT warmup, or contention distribution. Its goal is to test **addition correctness after all updates have completed**.

## 8. DoubleAdder: accumulating floating-point numbers under contention

**DoubleAdder** serves a purpose similar to `LongAdder`, but holds a **double**:

- `new DoubleAdder()` starts at `0.0`.
- **add(double)** adds a floating-point number, including negative numbers.
- **sum()** and **doubleValue()** return the current `double` sum.
- **sumThenReset()** returns the sum and then resets the adder to `0.0` in effect, **reliable only when there are no concurrent updates**.
- **reset()** resets the sum to `0.0`, also only for use in a quiescent state.
- `DoubleAdder` **does not have convenience `increment`/`decrement` methods** like `LongAdder`; to add `1.0`, use `add(1.0)`.

`DoubleAdder` is well suited when multiple workers accumulate measurements such as total duration as a `double`, weights, and statistical data. If you need to **count integer events**, `LongAdder` is usually simpler because it avoids floating-point rounding error.

### Update speed does not mean decimal precision

`DoubleAdder` is not "a fast BigDecimal". It still uses **IEEE 754 `double`**. Floating-point addition **is not strictly associative** because numbers are rounded during representation:

~~~text
In mathematics: (a+b)+c = a+(b+c)

In floating-point:
(1e16 + 1.0) + (-1e16) can differ from
1e16 + (1.0 + -1e16)
~~~

When multiple threads update concurrently, the order of addition within each component and when combining components **is not guaranteed by the Javadoc**. Two runs can produce slightly different `double` values. Concurrency performance does not solve arithmetic rounding error.

**If you need exact decimal numbers**, such as payment amounts, taxes, settlements, or auditable ledgers, `DoubleAdder` is not suitable merely because it is thread-safe. Consider `BigDecimal` with auditable synchronization/aggregation, or integer counts of the smallest currency unit with overflow checks and rounding rules.

### Special double values

`DoubleAdder` accepts any `double` and does not automatically filter out **NaN** or **Infinity**. If an input source contains special values, the sum can become `NaN`/`Infinity` according to floating-point arithmetic. For metrics, you must enforce a validation policy:

~~~java
// Code snippet, sample is double, measurements is DoubleAdder.
if (Double.isFinite(sample)) {
    measurements.add(sample);
} else {
    // Record or discard the sample according to data policy.
}
~~~

Always normalize **units of measurement** before adding. `DoubleAdder` has no way of knowing whether 500 milliseconds and 0.5 seconds are in the same unit.

### DoubleAdder.sum is also not an atomic snapshot

Like `LongAdder`, `DoubleAdder.sum()` does not guarantee a point-in-time snapshot result if updates are still ongoing. In addition, because floating-point addition is non-associative, **even after all writers have stopped**, the result may differ from a fixed sequential update order.

Do not test concurrent floating-point addition by requiring bit-for-bit equality with a sum from a single sequential order. Use an appropriate epsilon/tolerance, or choose a deterministic and higher-precision summation algorithm if the domain requires it.

## 9. Full Example 3 — DoubleAdder and decimal precision

Create the file **DoubleAdderDemo.java**:

~~~java
import java.math.BigDecimal;
import java.util.concurrent.atomic.DoubleAdder;

public class DoubleAdderDemo {
    public static void main(String[] args) {
        DoubleAdder total = new DoubleAdder();
        total.add(1.25);
        total.add(2.5);
        total.add(-0.5);
        System.out.println("sum=" + total.sum());
        System.out.println("flushed=" + total.sumThenReset());
        System.out.println("afterFlush=" + total.sum());
        total.add(0.1);
        total.add(0.2);
        System.out.println("fraction=" + total.sum());
        System.out.println("exactDecimal="
                + new BigDecimal("0.1").add(new BigDecimal("0.2")));
    }
}
~~~

Run:

~~~text
javac --release 17 DoubleAdderDemo.java
java DoubleAdderDemo
~~~

Stdout:

~~~text
sum=3.25
flushed=3.25
afterFlush=0.0
fraction=0.30000000000000004
exactDecimal=0.3
~~~

**Explanation:**

1. The numbers 1.25, 2.5, and -0.5 are represented exactly as `double`, so the sum is 3.25.
2. In this single-threaded example, `sumThenReset()` returns 3.25; afterward `sum()` is 0.0.
3. Adding 0.1 and 0.2 incurs binary representation error, so the printed sum is `0.30000000000000004`.
4. `BigDecimal` constructed from the **decimal strings** `"0.1"` and `"0.2"` yields the exact sum `0.3`.
5. A single-threaded test produces deterministic stdout; in a concurrent application, `DoubleAdder` does not promise the same `double` bit pattern across all schedules.

`BigDecimal` is immutable and has appropriate decimal semantics, but **it does not automatically make updating a shared reference atomic**. With multiple workers, you must synchronize or collect per-worker results and reduce at a consistent point.

## 10. Write-heavy, read-light statistics

A workload well suited to `LongAdder`:

~~~text
Worker 1 -> increment() \
Worker 2 -> increment()  \
Worker 3 -> increment()  --> [LongAdder: requestCount]
Worker 4 -> increment()  /             |
Worker 5 -> increment() /              v
                                  metrics exporter
                                  reads sum() periodically
~~~

The counter is written continuously across many threads, while the exporter only needs to read every few seconds. This **write-heavy/read-light** ratio lets `LongAdder` trade read cost and memory for better update throughput under contention.

### From observational metrics to business control

A number such as "how many requests have been processed" can be used for a dashboard if a non-atomic snapshot is acceptable. By contrast, a number used to **make synchronization decisions** such as "do not allow more than 100 running tasks" must have an atomic check-and-update operation or a permit mechanism.

Counterexample:

~~~java
// COUNTEREXAMPLE: not atomic even though activeUsers is a LongAdder.
if (activeUsers.sum() < 100) {
    activeUsers.increment();
    allowLogin();
}
~~~

Two threads can both see 99 and both increment, exceeding the threshold of 100. That is a **check-then-act race**; even if each `sum` were read accurately, `sum + increment` still does not form an atomic transaction.

**Better approach:** Use `Semaphore` to manage permits, or `AtomicInteger`/`AtomicLong` with CAS and a release policy, depending on requirements. `LongAdder` can continue serving as an observational metric in parallel, not as a control gate.

## 11. Frequency map: one adder per key

The `LongAdder` and `ConcurrentHashMap` Javadocs present this pattern:

~~~java
// Code snippet, freqs is ConcurrentHashMap<String, LongAdder>.
freqs.computeIfAbsent(key, k -> new LongAdder()).increment();
~~~

Here:

1. **ConcurrentHashMap** allows multiple threads to access the map safely and create a value for a key when needed.
2. **LongAdder** allows multiple threads to increment the same **hot key** with reduced contention.

`computeIfAbsent` only guarantees map handling according to its contract; the **`increment()` call happens afterward**, not in the same atomic transaction with arbitrary `remove`/`replace` operations. A simple example that never removes keys is fine.

**If keys are removed/replaced/cleared concurrently with updates**, a worker may still hold a reference to an old `LongAdder` and then increment it after the map value has changed; the new entry in the map will miss that update. You must design key/epoch lifecycles and proper synchronization.

### Cardinality and memory

Creating a key for every user ID, trace ID, or URL containing dynamic values easily leads to huge cardinality. Each entry holds a `LongAdder` object, which may also hold multiple internal components under contention. Before creating metrics:

- Normalize routes (for example `/users/{id}` instead of one key per ID).
- Bound uncontrolled dynamic labels.
- Define a lifecycle/retention policy.
- When publishing metrics, convert to a `long` value or DTO instead of sharing the adder reference.
- Do not use `LongAdder` as a map **key**: it is mutable and does not define `equals`/`hashCode` based on its sum.

## 12. Full Example 4 — ConcurrentHashMap<String, LongAdder>

Create the file **FrequencyMapDemo.java**:

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

public class FrequencyMapDemo {
    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, LongAdder> counts = new ConcurrentHashMap<>();
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<Future<?>> jobs = new ArrayList<>();
            for (int w = 0; w < 4; w++) {
                jobs.add(pool.submit(() -> {
                    for (int i = 0; i < 1_000; i++) {
                        counts.computeIfAbsent("api", key -> new LongAdder())
                              .increment();
                        if ((i & 1) == 0) {
                            counts.computeIfAbsent("db", key -> new LongAdder())
                                  .increment();
                        }
                    }
                }));
            }
            for (Future<?> job : jobs) job.get();
            Map<String, Long> snapshot = new TreeMap<>();
            counts.forEach((key, adder) -> snapshot.put(key, adder.sum()));
            System.out.println("frequency=" + snapshot);
            System.out.println("api=" + counts.get("api").sum());
            System.out.println("db=" + counts.get("db").sum());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 FrequencyMapDemo.java
java FrequencyMapDemo
~~~

Stdout:

~~~text
frequency={api=4000, db=2000}
api=4000
db=2000
~~~

**Analysis:**

- Four workers, each incrementing `api` 1,000 times: `api = 4000`.
- Each worker increments `db` on 500 even indices `i`: `db = 2000`.
- `computeIfAbsent` allocates a `LongAdder` for a new key when needed; subsequent calls reuse that object.
- `Future.get` waits for all workers to finish **before** building the snapshot. Therefore `sum` does not compete with writers and produces a deterministic result.
- `TreeMap` sorts keys so stdout does not depend on `ConcurrentHashMap` iteration order.
- If an exporter iterates the map **while writers are still active**, the result is only an observed total, not an atomic snapshot across all keys.

### Is adding LongAdder enough for a histogram?

You can count samples per histogram bucket with `LongAdder`. However, if the system updates multiple buckets or related metrics across multiple operations, **there is no multi-counter atomic transaction**. To obtain a globally consistent snapshot, you must design quiescent points or a snapshot protocol suited to the exporter and consumers.

## 13. sum() is a read, not an atomic snapshot

This is the most commonly misunderstood aspect of `LongAdder`:

- **When no thread is updating** at the time `sum` runs, `sum` returns the exact accumulated result for the current state.
- **While threads are still updating**, the Javadoc does not guarantee that `sum` is an **atomic snapshot**. Updates occurring during `sum` calculation may not be included in the result.
- If the sum spans multiple components, `sum` reads each component sequentially, so there is **no single instant in time** corresponding to all parts read.
- Do not use `sum` in place of an atomic read-modify-write operation or to establish a "cut-off point" where all updates before it must be included and all updates after it must be excluded.

### Conceptual example

~~~text
Initially: cellA=10, cellB=20  -> total 30

Thread X: starts sum(), reads cellA=10
Thread Y: increments cellA to 11
Thread Z: increments cellB to 21
Thread X: reads cellB=21 -> sum returns 31

Meanwhile, the total after both updates is 32.
~~~

This diagram illustrates non-atomicity, **not a simulation of actual JDK layout**. What matters is understanding that `sum` does not lock all writers while reading components.

If only positive updates are used, once all workers have finished and reached quiescence, the sum will reflect the updates (barring overflow issues); however, reading while writers are active cannot be treated as a consistent point. With interleaved positive and negative deltas, observed values can fluctuate in even less predictable ways.

### "Thread-safe" does not mean "atomic getAndSet"

`LongAdder` is a thread-safe class for accumulation as intended by its API. However, **thread-safe updates** do not imply that every read method provides a linearizable snapshot, nor do they mean that combining `sum() + add()` forms an atomic operation. You must separate two contracts:

1. **Updates**: multiple threads may safely call `add`/`increment`.
2. **Observing the sum**: `sum` provides the sum value, but has snapshot limitations under concurrent updates.

If business logic requires exact results at a **transaction boundary** while writers are active, you must add synchronization across the entire update/snapshot pipeline, or choose a different atomic state mechanism.

### Why don't we use Thread.sleep to test sum during updates?

With multiple freely running threads, the result of `sum` during concurrent execution can differ from run to run. Do not present `"sum=1234"` as promised stdout for an uncontrolled race; it is both flaky in CI and wrongly teaches that it behaves like a snapshot.

To demonstrate deterministic results, the next program uses `CountDownLatch` to **pause writers between two phases**, then reads `sum` when no writer is actually updating.

## 14. Full Example 5 — Controlling two update phases and reading the sum

Create the file **PhaseSnapshotDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

public class PhaseSnapshotDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        LongAdder count = new LongAdder();
        CountDownLatch firstPhase = new CountDownLatch(3);
        CountDownLatch resume = new CountDownLatch(1);
        try {
            List<Future<?>> jobs = new ArrayList<>();
            for (int i = 0; i < 3; i++) {
                jobs.add(pool.submit(() -> {
                    count.increment();
                    firstPhase.countDown();
                    resume.await();
                    count.increment();
                    return null;
                }));
            }
            firstPhase.await();
            System.out.println("pausedSum=" + count.sum());
            resume.countDown();
            for (Future<?> job : jobs) job.get();
            System.out.println("finalSum=" + count.sum());
        } finally {
            resume.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 PhaseSnapshotDemo.java
java PhaseSnapshotDemo
~~~

Stdout:

~~~text
pausedSum=3
finalSum=6
~~~

**Detailed explanation:**

1. Three workers each increment `count` **once**, then call `countDown` on `firstPhase` and wait on `resume`.
2. `main` waits for `firstPhase` to reach 0, meaning all three phase-one increments happened before `main` reads; meanwhile, workers are waiting for release and not executing phase-two increments.
3. `pausedSum = 3` is read while writers are **paused**. This is a moment with no active updates, not proof that `sum` is atomic under a race.
4. `main` releases `resume`; each worker performs its second increment.
5. `main` waits for all `Future.get` calls, then `finalSum = 6`.
6. `finally` releases the latch if an exception occurs to avoid leaving workers blocked indefinitely.

**In real production:** Pausing all writers at once just to read a metric may hurt performance. If numbers are only for a dashboard, an approximate observed snapshot during ongoing updates is usually acceptable. If an exact boundary is needed, design a handoff/communication mechanism between producers and consumers with clear semantics.

## 15. reset() and sumThenReset(): do not use carelessly while writers are active

`LongAdder` provides:

~~~java
// Code snippet:
long snapshot = count.sumThenReset();
count.reset();
~~~

In a single-threaded sequence or when you **know for certain no thread is updating**:

- `sumThenReset` returns the sum before resetting and sets the new sum to 0.
- `reset` only zeroes the components without returning the old sum.
- You can reuse the object between two computation batches.

However, the Javadoc explicitly warns that `reset` is **intrinsically racy** and only effective when there are no concurrent updates; `sumThenReset` is only equivalent in effect to `sum` followed by `reset`, **not an atomic `getAndSet`**.

### Why can concurrent sumThenReset lose data?

Suppose a thread begins adding to component A while the exporter thread reads A, B, and then resets. An update occurring between the read and the clear can be cleared **without having been included in the returned value**; or the observed total may not correspond to the time window you intended to close. When updates and resets overlap, the API **does not guarantee** that every update belongs to exactly one of the two windows, even though each update was executed with a valid `add()`.

**Do not use `sumThenReset` for live per-second rates** if you require a ledger that never loses or double-counts events. For best-effort telemetry, observed totals may be acceptable depending on requirements; however, you must document the inaccuracy and never treat it as a transactional counter.

### How is AtomicLong.getAndSet(0) different?

`AtomicLong` has `getAndSet(0)` as a single atomic operation on a scalar. It can provide a linearizable boundary for the value accumulated at the moment of the swap, provided **all writers update that `AtomicLong`** by contract. `LongAdder.sumThenReset` has no equivalent guarantee while writers are running.

In return, `AtomicLong` can suffer higher contention when many threads compete to increment. This is a trade-off of **semantics first, performance second**: if an atomic window handoff is required, do not replace it with `LongAdder` just to boost throughput.

### When the system needs "every event in exactly one window"

Possible approaches include:

- Phase synchronization: pause incoming updates, wait for all writers to finish, finalize the sum, reset, and then open the next phase.
- Producers tag events with an epoch/window ID and send them to a queue; the old window's consumer must **drain** completely before finalizing.
- Use an atomic primitive with appropriate semantics if a single scalar suffices for modeling.
- Separate per-worker/per-partition accumulators, finalize synchronously after workers finish, and aggregate at a barrier.

**Do not assume swapping `AtomicReference<LongAdder>` to a new object is completely safe.** A writer may still hold a reference to the old adder from before the swap and update it after you finalize/discard it, causing updates to drop out of the window. If rotation is used, there must be a mechanism controlling **in-flight writers** and clear epoch ownership.

## 16. Full Example 6 — Two windows with a quiescent barrier

Create the file **QuiescentWindowDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

public class QuiescentWindowDemo {
    static void runPhase(ExecutorService pool, LongAdder adder,
                         int workers, int iterations) throws Exception {
        List<Future<?>> jobs = new ArrayList<>();
        for (int w = 0; w < workers; w++) {
            jobs.add(pool.submit(() -> {
                for (int i = 0; i < iterations; i++) adder.increment();
            }));
        }
        for (Future<?> job : jobs) job.get();
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        LongAdder count = new LongAdder();
        try {
            runPhase(pool, count, 3, 1_000);
            long first = count.sumThenReset();
            System.out.println("phase1=" + first);
            System.out.println("afterFirstReset=" + count.sum());

            runPhase(pool, count, 2, 1_000);
            long second = count.sumThenReset();
            System.out.println("phase2=" + second);
            System.out.println("afterSecondReset=" + count.sum());
            System.out.println("total=" + (first + second));
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 QuiescentWindowDemo.java
java QuiescentWindowDemo
~~~

Stdout:

~~~text
phase1=3000
afterFirstReset=0
phase2=2000
afterSecondReset=0
total=5000
~~~

**Explanation:**

- Phase 1 creates three tasks, each incrementing 1,000 times. `runPhase` returns only after all `Future`s complete, so no writers remain from that phase.
- `main` calls `sumThenReset` with no writers active: 3,000 is the exact result of phase 1.
- Phase 2 starts **after** the phase 1 reset finishes; two tasks increment 1,000 times each, giving 2,000.
- The two-phase total = 5,000, with no lost updates.
- **Important:** This example uses two **non-overlapping** phases with barriers explicitly created in code. It does not prove `sumThenReset` is safe with concurrent updates in production.

## 17. Does calling sum() frequently ruin throughput?

`LongAdder` is optimized for a ratio of **very many updates compared to reads of the sum**. However, `sum()` still has to combine internal components; under high contention, the component set can expand and reading costs more work.

If you read `sum()` right **after every `increment()`** in every thread, you can:

1. Increase read overhead excessively, negating the benefit of distributing writers.
2. Still fail to get an atomic value for that individual increment.
3. Introduce code that implicitly assumes a linearizable sequence even though the API does not provide one.
4. Reduce throughput when summing many components.

If each update must return the new value to the caller, **`AtomicLong.addAndGet`/`incrementAndGet`** is the right API. If only periodic statistics are needed, separate the update path from the export path.

### Number of writers is not the only factor

A `LongAdder` does not suffer much contention if each thread updates **different keys**; a map with many hot keys also has a different load profile from a single shared adder. Expected performance also depends on:

- Duration and frequency of updates.
- Number of physical cores and actual active threads.
- Frequency of `sum`/reads.
- Key distribution in a frequency map.
- Cache/memory/GC limits.
- JDK/OS runtime and thread scheduling policy.

Do not take a single measurement on a laptop as proof for production.

## 18. Counters, gauges, and metric types

Distinguish **metric semantics** from data types:

- **Cumulative counter:** increases with event count. `LongAdder` is suitable for counting requests, errors, or access counts if an atomic snapshot is not required.
- **Gauge that can increase/decrease:** `LongAdder.add(negative/positive delta)` can give an observed value; however, if the gauge is used for constraint enforcement, `sum` is insufficient.
- **Weighted `double` sum:** `DoubleAdder` may be suitable if measurements tolerate floating-point error.
- **Histogram:** `Map<bucket,LongAdder>` counts samples per bucket; cardinality must be controlled.
- **Sequence/ID numbers:** require a distinct value per increment, typically using `AtomicLong` or a suitable distributed ID allocator.
- **Monetary amounts/ledgers:** require exactness, auditing, and transactional settlement; do not simply use `DoubleAdder`.

Names like `requestsTotal`, `activeSessions`, or `sumLatencySeconds` should clearly describe units and semantics. Do not merely swap `AtomicLong` for `LongAdder` without checking how downstream code uses the numbers; code relying on `compareAndSet` or atomic read-after-write may no longer be correct.

## 19. When to use AtomicLong and when to use LongAccumulator?

`LongAdder` does not replace `AtomicLong` in all cases; nor is it an arbitrary accumulator for any operation.

### AtomicLong: a scalar with atomic updates

If you need **to issue sequence numbers**, an atomic increment can return the number right inside the operation:

~~~java
// Code snippet, requires import java.util.concurrent.atomic.AtomicLong.
AtomicLong id = new AtomicLong(100);
long nextId = id.incrementAndGet(); // 101
~~~

If you need an atomic condition:

~~~java
// Illustrative snippet: change if current = 5.
boolean changed = id.compareAndSet(5, 6);
~~~

`LongAdder` **does not provide** an equivalent operation with a linearization point for the entire sum. Writing `if (adder.sum() == 5) adder.add(1)` is not `compareAndSet`.

### LongAccumulator: generalized accumulation variant

When you need the **maximum value** instead of a sum, use `LongAccumulator` with the appropriate operation:

~~~java
// Code snippet:
LongAccumulator maximum =
        new LongAccumulator(Long::max, Long.MIN_VALUE);
maximum.accumulate(-3);
maximum.accumulate(12);
maximum.accumulate(7);
long result = maximum.get(); // 12
~~~

`LongAccumulator` can spread contention for an accumulation operation; however, the supplied function must be **side-effect-free**, and for predictable results when ordering varies it should be **associative and commutative**. The function may be reapplied when updates contend. For ordinary addition, `LongAdder` is the convenient specialized choice; for `max`/`min` or combining operations with a proper identity, `LongAccumulator` is worth considering.

Similarly, **`DoubleAccumulator`** performs generalized `double` accumulation. Floating-point associativity, ordering, numerical stability, and atomic snapshot considerations still apply.

### Distinguishing result types

| Need | Suitable API |
|---|---|
| An atomic number sequence, each thread receives a new number | `AtomicLong.incrementAndGet` |
| Atomic check-and-change | `AtomicLong.compareAndSet` |
| Write-heavy event counting, periodic reads | `LongAdder.increment` |
| Integer sum with signed deltas | `LongAdder.add` |
| Floating-point measurement sum, `double` precision acceptable | `DoubleAdder.add` |
| Max/min value under high contention | `LongAccumulator` or `DoubleAccumulator` with proper function |
| Window counter requiring atomic handoff | `AtomicLong.getAndSet` or proper barrier/queue protocol |
| Revenue sum requiring exact decimal precision | `BigDecimal` or integer smallest currency units, plus proper synchronization |

**Do not replace `AtomicLong` with `LongAdder` solely because an increment benchmark is faster.** First confirm that the problem only needs a sum and does not require atomic read-modify-write.

## 20. Full Example 7 — sequence, CAS, metrics, and LongAccumulator

Create the file **AtomicVsAdderDemo.java**:

~~~java
import java.util.concurrent.atomic.*;

public class AtomicVsAdderDemo {
    public static void main(String[] args) {
        AtomicLong sequence = new AtomicLong(40);
        LongAdder metrics = new LongAdder();
        metrics.add(40);
        System.out.println("allocated=" + sequence.incrementAndGet());
        System.out.println("old=" + sequence.getAndIncrement());
        System.out.println("current=" + sequence.get());
        System.out.println("cas=" + sequence.compareAndSet(42, 100));
        System.out.println("atomicNow=" + sequence.get());
        metrics.increment();
        System.out.println("metricTotal=" + metrics.sum());
        LongAccumulator maximum = new LongAccumulator(Long::max, Long.MIN_VALUE);
        maximum.accumulate(-3);
        maximum.accumulate(12);
        maximum.accumulate(7);
        System.out.println("max=" + maximum.get());
    }
}
~~~

Run:

~~~text
javac --release 17 AtomicVsAdderDemo.java
java AtomicVsAdderDemo
~~~

Stdout:

~~~text
allocated=41
old=41
current=42
cas=true
atomicNow=100
metricTotal=41
max=12
~~~

**Analysis:**

1. `AtomicLong` starts at 40. `incrementAndGet` increments to 41 and **returns 41** to the caller.
2. `getAndIncrement` returns the old value 41, then `current` becomes 42.
3. `compareAndSet(42,100)` succeeds, atomically setting the new value to 100.
4. `LongAdder` starts at 0, `add(40)`, `increment` becomes 41, but **has no method to return 41 directly from the increment**. `sum` with no writers gives 41, and cannot replace an atomic sequence allocator.
5. `LongAccumulator` uses `Long::max` and identity `Long.MIN_VALUE`, obtaining the maximum value 12.
6. The demo runs single-threaded for deterministic stdout; the key point is **the difference in API and contracts**, not single-threaded uncontended performance.

## 21. Proper benchmarking: how much faster is LongAdder?

Do not cite a fixed throughput multiplier like "LongAdder is X times faster" because no universal number exists. The Javadoc states that **under low contention, `LongAdder` and `AtomicLong` may be comparable**; under high contention, the expected throughput of `LongAdder` can be significantly higher, at the cost of more memory.

For a meaningful evaluation, use a maintained Java benchmark harness such as **JMH** and design appropriate variants. These are experimental guidelines, not runnable code in this lesson:

- Compare the same kind of work: increment exactly one counter, without mixing in I/O, logging, or DB access.
- Test varying worker counts: 1, 2, 4, 8, 16... matching cores and environment.
- Test varying read/write ratios: increment-only, periodic `sum` exporter, and read-heavy.
- Evaluate a single hot key versus many distributed keys in a frequency map.
- Include sufficient warmup for JIT stabilization and enough iterations/forks to reduce noise.
- Avoid dead-code elimination: the benchmark must properly consume or publish results according to JMH.
- Verify correctness against expected totals **after all workers complete**, separate from the throughput benchmark.
- Observe allocation, memory footprint, garbage collection, and cache contention.
- Do not run `AtomicLong` and `LongAdder` inside the same loop and use the total elapsed time to deduce each type's individual speed.
- Do not use `System.currentTimeMillis` to measure a few nanosecond increments; choose an appropriate benchmark harness.

**Benchmark conclusions must specify the workload.** An API optimized for many writers and few readers does not necessarily suit a workload that reads the sum after every write. Having many cells improves contention but can make `sum()` slower due to combining components.

## 22. Memory footprint and object lifecycle

`LongAdder` does not allocate a new object on every increment. It maintains internal state and can expand its components when contention increases, so you should not worry about object allocation per increment; however, you also cannot claim its footprint is always that of a single `long`.

Production notes:

1. **Reuse counters** for stable metrics/keys; do not create `new LongAdder` on every write.
2. **Avoid cardinality explosion** if maintaining a `Map<String,LongAdder>`.
3. Do not expose raw `LongAdder` references to untrusted code that might call `reset` or `add(-delta)`.
4. Plan lifecycle management when removing metrics/tenants/keys; writers holding an old reference can still update it after the map changes.
5. If exporting periodic snapshots, creating DTOs holding **`long`/`double` values** helps decouple consumers from mutable adders.
6. Do not use mutable adders as map keys expecting `equals`/`hashCode` to compare numeric contents; per the Javadoc, they do not define value-based comparison.
7. When serialization or storage requires consistency, save **the finalized value at a non-updating point**, rather than assuming serializing a hot object yields a system-wide atomic snapshot.

## 23. Common mistakes to avoid

### 23.1. Using count++ on a shared variable

`count++` is not atomic and can lose updates; `volatile` does not fix read-modify-write.

### 23.2. Assuming LongAdder is always better than AtomicLong

No. `LongAdder` optimizes under contention with many updates and few reads, trading memory and `sum` cost. When CAS or sequence numbers are needed, `AtomicLong` is more appropriate.

### 23.3. Using sum() to allocate IDs or limit resources

`sum` is not an atomic snapshot while writers update; `sum + add` is not atomic. Use `AtomicLong`/CAS or `Semaphore` when correctness is required.

### 23.4. Treating sum() as a final value while writers are still running

An update occurring during `sum` may not be included. Wait for writers to finish or use a boundary synchronization mechanism when exact results are needed.

### 23.5. Calling sumThenReset every second while producers are adding, and treating it as an exact window sum

`sumThenReset` is not atomic with concurrent updates; updates can fall into the wrong window or be lost during reset. If exactness matters, use a phase barrier/queue draining or an atomic handoff with an appropriate primitive.

### 23.6. Thinking reset() is an atomic exchange

`reset` does not return the old value and has no atomic guarantee under concurrent updates. Do not use it to roll over statistical windows without stopping writers.

### 23.7. Swapping AtomicReference<LongAdder> without handling in-flight updates

A writer that already fetched the old adder can increment it after finalization. You need epoch handoff/quiescence, not just a reference swap.

### 23.8. Using DoubleAdder for exact monetary amounts

`double` undergoes binary rounding and addition order is not guaranteed. You need exact decimal arithmetic plus an appropriate synchronization/auditing protocol.

### 23.9. Comparing concurrent double sums with == against sequential results

Floating-point addition order affects precision. Use meaningful tolerance or a deterministic summation algorithm when needed.

### 23.10. Assuming DoubleAdder has increment()/decrement()

`DoubleAdder` has `add(double)`, `sum`, `reset`, and `sumThenReset`; use `add(1.0)` or `add(-1.0)`.

### 23.11. Assuming every sample is finite

`NaN`/`Infinity` can make statistical results meaningless; validate incoming data before adding if the domain requires it.

### 23.12. Reading sum after every increment to get the new value

`LongAdder.increment` returns `void` and `sum` is not an atomic return for that increment. Reading too often also diminishes update throughput benefits.

### 23.13. Failing to wait for workers to finish before asserting the final count

Concurrency tests must not rely on `Thread.sleep`. Use `Future.get`, `CountDownLatch`, or a deterministic synchronization point.

### 23.14. Treating ConcurrentHashMap + LongAdder as a cross-key transaction

The map and adders are thread-safe, but a snapshot across all keys is not atomic. An exporter may observe different keys at different points in time.

### 23.15. Removing a key while writers are still using that key's adder

Workers can increment an old object no longer in the map. Define lifecycle and safe map update/eviction policies.

### 23.16. Failing to bound the number of keys in metrics

One key per user ID/path ID causes massive memory consumption. Normalize and bound labels to avoid high cardinality.

### 23.17. Assuming LongAdder automatically detects overflow

`LongAdder` holds a `long` and does not automatically promote to `BigInteger`. For large ranges, define overflow rules and data bounds.

### 23.18. Using LongAccumulator with a function that has side effects

The function may be reapplied, and order is not guaranteed. Choose a pure, associative, commutative function for predictable results.

### 23.19. Forgetting that LongAdder is mutable when shared

Being safe for concurrent updates under its contract does not mean arbitrary code should be allowed to reset or alter the sum. Protect the reference or expose only a controlled read/write interface.

### 23.20. Measuring once and making architectural conclusions

Task duration, JIT, core count, GC, read/write ratio, and environment all affect performance; benchmark the actual workload with JMH before deciding.

## 24. Production readiness checklist

1. Does the value need to be a **metric/sum** or an **atomic state used for decisions**?
2. Are multiple writers contending on the same key/counter?
3. What is the ratio of updates to reads of the sum?
4. Does the caller need the value immediately after each increment?
5. Is `compareAndSet` or atomic `getAndSet` required?
6. Is a non-atomic `sum` acceptable while writers are running?
7. If exact finalized metrics are required, is there a barrier, epoch ownership, or the right primitive?
8. If calling `reset`/`sumThenReset`, is it certain that no concurrent updates are occurring?
9. For `DoubleAdder`, have floating-point stability, ordering, and `NaN`/`Infinity` been considered?
10. Have monetary values avoided `double` where exact decimal precision is needed?
11. Does the frequency map use `ConcurrentHashMap` and `computeIfAbsent` properly?
12. Does the map replace/remove keys concurrently; if so, are writers holding old references handled?
13. Is label cardinality bounded to avoid uncontrolled keys?
14. Has the final sum been tested after workers finish using `Future.get`/barriers?
15. Has it been benchmarked on the target workload with memory and read costs observed?
16. Are the executor and metric registry lifecycles clear?
17. Are counters, gauges, histograms, sequences, and ledgers distinguished by semantics?

## 25. Self-check exercises

**Question 1.** Why is `count++` on a shared `long` unsafe?

*Answer:* It is a non-atomic read-modify-write; two threads can write the same result and lose an update.

**Question 2.** How does `LongAdder` address contention?

*Answer:* It can expand accumulation components as contention increases so not all writers must update one location; `sum` combines the components.

**Question 3.** Does `LongAdder.increment()` return the new value like `AtomicLong.incrementAndGet()`?

*Answer:* No. `increment()` returns `void`; there is no atomic return-value equivalent.

**Question 4.** Is `sum()` an atomic snapshot while writers are calling `add`?

*Answer:* No. The Javadoc does not guarantee it; concurrent updates may not be reflected in the result.

**Question 5.** When is `sumThenReset()` appropriate?

*Answer:* When the system has reached a quiescent point and it is certain no writers are updating concurrently; for example, after `Future.get` has waited for all tasks of a phase.

**Question 6.** Can `LongAdder` be used to cap active users at a maximum of 100?

*Answer:* You should not use `sum + increment` as an atomic condition; use `Semaphore` or a proper atomic/CAS primitive.

**Question 7.** Does `DoubleAdder` guarantee that the decimal sum `0.1 + 0.2` equals exactly `0.3`?

*Answer:* No. `double` has binary representation error; `BigDecimal` or a more exact numeric model is required if business logic demands it.

**Question 8.** Why can concurrent `DoubleAdder` results differ from a fixed sequential addition?

*Answer:* Because floating-point addition is not strictly associative and the order of addition within/across components is not guaranteed.

**Question 9.** How do you build a per-key frequency map?

*Answer:* `ConcurrentHashMap<K,LongAdder>` and `computeIfAbsent(key, ...).increment()`, with managed map/key lifecycles.

**Question 10.** Is it safe to delete a key from a frequency map while writers already hold a reference to its adder?

*Answer:* Coordination is required. If removed/replaced while a writer still increments the old object, the current map entry may miss updates.

**Question 11.** How does `AtomicLong.getAndSet(0)` differ from `LongAdder.sumThenReset()`?

*Answer:* `getAndSet` is an atomic exchange of a single scalar; `sumThenReset` is not atomic with concurrent writers.

**Question 12.** What operations besides addition is `LongAccumulator` suited for?

*Answer:* For example `Long::max` with identity `Long.MIN_VALUE`, provided the function is pure and meets appropriate associativity/ordering requirements.

**Question 13.** Is it necessary to measure the speed of `LongAdder`?

*Answer:* Yes, if performance is a goal. Use JMH, multiple workers, realistic read/write ratios, and a realistic environment rather than a single isolated measurement.

**Question 14.** When does `sum` return a reliable final result?

*Answer:* When writers have finished / there are no concurrent updates during `sum`; assuming no overflow and correct input logic, the sum reflects the performed updates.

**Question 15.** When should `DoubleAdder` not be used for telemetry?

*Answer:* When very high precision/determinism is required, data contains uncontrolled `NaN`/`Infinity`, or vastly different orders of magnitude cause excessive rounding error.

**Question 16.** Should `LongAdder` be used as a `HashMap` key?

*Answer:* It is unsuitable as a value-based key; `LongAdder` is mutable and does not define `equals`/`hashCode` based on `sum`.

**Question 17.** Why is a quiescent window not the same as a live window?

*Answer:* A quiescent window waits for all writers to finish before `sumThenReset`; a live window reset while writers continue adding has no guarantee of exact update partitioning.

**Question 18.** What should be done for metric counters with millions of keys?

*Answer:* Design bounded labels/cardinality, safe lifecycle/eviction, and an appropriate aggregation policy.

## 26. Official maintained documentation

- Oracle Java SE 25 — **LongAdder**, contention-reduction design and `sum`/`reset` contracts: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- Oracle Java SE 25 — **DoubleAdder**, addition order and numerical stability: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/DoubleAdder.html
- Oracle Java SE 25 — **AtomicLong**, `incrementAndGet`, `compareAndSet`, `getAndSet`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html
- Oracle Java SE 25 — **LongAccumulator**, custom functions: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html
- Oracle Java SE 25 — **DoubleAccumulator**, accumulator for `double`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/DoubleAccumulator.html
- Oracle Java SE 25 — **ConcurrentHashMap**, frequency map example: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- Oracle Java SE 25 — **CountDownLatch**, deterministic waiting point: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html
- Oracle Java SE 25 — **Future**, `Future.get` for awaiting tasks: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html
- OpenJDK Java Microbenchmark Harness — JMH: https://github.com/openjdk/jmh

**Conclusion:** `LongAdder` and `DoubleAdder` are designed to reduce contention when many threads update a sum, especially for write-heavy, read-light workloads. The trade-off is memory overhead and the fact that **`sum` is not an atomic snapshot under concurrent updates**. `reset`/`sumThenReset` should only finalize at a point with no active writers if exact results are required. `AtomicLong` is for IDs/CAS/atomic exchange; `DoubleAdder` cannot replace exact decimal arithmetic. Choose according to business semantics, measure on real workloads, and test with well-defined concurrency boundaries.