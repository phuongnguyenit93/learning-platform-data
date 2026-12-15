# `reset`, `sumThenReset`, `getThenReset`, and Usage Conditions (Java 8+)

> **Topic:** Accumulators. This lesson explains four current classes in `java.util.concurrent.atomic`: `LongAdder`, `DoubleAdder`, `LongAccumulator`, and `DoubleAccumulator`. The `reset`, `sumThenReset`, and `getThenReset` methods are useful when finishing a statistical batch. **Most important constraint:** they are **not atomic read-and-clear operations while other threads continue updating**. These APIs have existed since Java 8 and continue to apply on modern JDKs.

## 1. Objectives

After this lesson, you can:

1. Choose the right class supporting `reset`, `sumThenReset`, or `getThenReset` and understand its return type.
2. Distinguish summation with `LongAdder`/`DoubleAdder` from combining via a custom function with `LongAccumulator`/`DoubleAccumulator`.
3. Understand `sum`/`get` (read only), `reset` (discard data), and `sumThenReset`/`getThenReset` (read then reset).
4. Explain why `sum`/`get` are not atomic snapshots, and reset methods are not atomic exchanges under concurrent updates.
5. Arrange a *quiescent point*: block new writers, wait for all active writers to finish, and only then read-and-reset.
6. Compare `LongAdder.sumThenReset()` with `AtomicLong.getAndSet(0L)` when an exact exchange point is required.
7. Write self-contained runnable Java 8 examples verifying all four types, including non-zero identities.
8. Avoid mistakes regarding identity, associativity/commutativity, floating-point precision, and windowed metrics data.

## 2. Four classes: which methods are available?

| Class | Update | Read value | Discard old value | Read then reset | Value after reset |
| --- | --- | --- | --- | --- | --- |
| `LongAdder` | `add(long)`, `increment`, `decrement` | `sum(): long` | `reset(): void` | `sumThenReset(): long` | `0L` |
| `DoubleAdder` | `add(double)` | `sum(): double` | `reset(): void` | `sumThenReset(): double` | `0.0` |
| `LongAccumulator` | `accumulate(long)` | `get(): long` | `reset(): void` | `getThenReset(): long` | constructor identity |
| `DoubleAccumulator` | `accumulate(double)` | `get(): double` | `reset(): void` | `getThenReset(): double` | constructor identity |

Do not mix up the names: `LongAdder` **does not have** `getThenReset`, and `LongAccumulator` **does not have** `sumThenReset`. `reset` exists on all four classes and **does not return the old value**.

The Adder classes specialize in counting/summing; the Accumulator classes accept a combining function (such as `max`/`min`) and an identity upon object creation. They are optimized for **many threads updating frequently and reading less often**, especially under high contention. They are not designed to replace an atomic variable used for state synchronization or to provide exact snapshots at all times.

## 3. `reset()`: clearing state and reusing the object

```java
LongAdder count = new LongAdder();
count.add(5);
count.increment();
long before = count.sum(); // 6.

count.reset();
long after = count.sum();  // 0.
```

For an Accumulator, reset restores the **identity**, not necessarily zero:

```java
LongAccumulator maximum =
        new LongAccumulator(Long::max, Long.MIN_VALUE);
maximum.accumulate(42);
maximum.accumulate(105);
long peak = maximum.get(); // 105.

maximum.reset();
long now = maximum.get(); // Long.MIN_VALUE.
```

`DoubleAdder.reset()` sets the sum to `0.0`; `DoubleAccumulator.reset()` sets it to the identity supplied in the constructor. For example, a `double` min has identity `Double.POSITIVE_INFINITY`; after reset, `get()` returns `Infinity` until a suitable `accumulate` call arrives.

**When should you use `reset`?** At the end of a batch when **you are certain no writers remain** updating the object, or in completely single-threaded test setup/teardown. If you only want to display current metrics, use `sum()`/`get()` without resetting. If you need to retrieve the batch total before clearing, use `sumThenReset` / `getThenReset` as appropriate for the type.

## 4. `sumThenReset()` for LongAdder and DoubleAdder

```java
LongAdder clicks = new LongAdder();
clicks.add(10L);
clicks.increment();

long previous = clicks.sumThenReset(); // 11.
long next = clicks.sum();               // 0.
```

Similarly for `double`:

```java
DoubleAdder durations = new DoubleAdder();
durations.add(1.25);
durations.add(2.50);

double previous = durations.sumThenReset(); // 3.75.
double next = durations.sum();               // 0.0.
```

`sumThenReset` is equivalent **in effect** to `sum()` followed by `reset()`, but **lacks atomic guarantees like `getAndSet`**. If updates occur concurrently, the return value **is not guaranteed to be the exact final total right before the reset**; you cannot claim that value and post-reset values automatically form two non-overlapping intervals without lost data.

The numbers `1.25` and `2.50` have exact binary representations, so the example above gives `3.75`. With numbers like `0.1` and multiple `double` updates, floating-point addition can introduce rounding error and vary slightly with addition order. `DoubleAdder` fits statistical metrics with tolerance, **not** exact monetary amounts.

## 5. `getThenReset()` for LongAccumulator and DoubleAccumulator

```java
LongAccumulator maximum =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

maximum.accumulate(-8L);
maximum.accumulate(4L);

long oldMax = maximum.getThenReset(); // 4.
long emptyMax = maximum.get();        // Long.MIN_VALUE.
```

An Accumulator preserves its combining function and identity after reset, only clearing the accumulated state. For `double` min:

```java
DoubleAccumulator minimum = new DoubleAccumulator(
        Double::min, Double.POSITIVE_INFINITY);

minimum.accumulate(2.25);
minimum.accumulate(1.50);

double oldMin = minimum.getThenReset(); // 1.5.
double emptyMin = minimum.get();        // +Infinity.
```

An identity such as `Long.MIN_VALUE` or `Infinity` **is not a real measurement**. The UI should display "no data yet" rather than reporting `Long.MIN_VALUE` as the peak latency of the new period.

### 5.1. Combining function and identity must be valid

Under contended computation, the order in which the function is applied is not guaranteed; the function must be **associative**, **commutative**, and **side-effect-free**.

- Associative: `f(f(a,b),c) == f(a,f(b,c))`.
- Commutative: `f(a,b) == f(b,a)`.
- Identity `e`: `f(e,x) == f(x,e) == x`.

| Combining operation | Function | Identity |
| --- | --- | --- |
| `long` sum | `Long::sum` | `0L` |
| `long` max | `Long::max` | `Long.MIN_VALUE` |
| `long` min | `Long::min` | `Long.MAX_VALUE` |
| `double` max | `Double::max` | `Double.NEGATIVE_INFINITY` |
| `double` min | `Double::min` | `Double.POSITIVE_INFINITY` |

An accumulator function can be applied **multiple times** when internal updates retry under contention. Do not deduct money, write to a database, or increment another event counter inside the combining function. Subtraction, division, or order-sensitive concatenation are unsuitable for order-independent combining; for floating point, associativity/commutativity must be understood within acceptable numerical tolerance, because `double` addition is not strictly bit-for-bit associative.

## 6. `sum()` and `get()` are also not atomic snapshots

To reduce contention, accumulator classes may maintain **multiple internal variables** rather than a single variable. `LongAdder.sum()` and `LongAccumulator.get()` must combine that state to return a result. If other threads continue updating during the read, the result may omit the latest updates; it is **not an atomic snapshot at a single point in time**. `DoubleAdder.sum()` and `DoubleAccumulator.get()` carry the same caveat.

```java
LongAdder requests = new LongAdder();
// Other threads are calling requests.increment().
long approximateNow = requests.sum();
```

This value is reasonable for near-real-time dashboard statistics, yet **should not** be used as a synchronization point for money transfers, strict inventory limits, or audit snapshots.

**Once all writers have finished and no new writers exist**, reading the result reflects all completed updates (subject to numeric-type overflow/precision limits). This is the necessary condition when wanting exact `sumThenReset`/`getThenReset` results for a batch.

## 7. Why is resetting concurrently with updates dangerous?

Suppose thread A executes:

```java
long oldMinute = requests.sumThenReset();
```

while thread B executes:

```java
requests.increment();
```

No contract guarantees that B's increment will definitely appear in `oldMinute` or in `requests.sum()` after the reset. Updates can interleave with reading and clearing state across multiple locations. The Javadoc explicitly states `reset()` should only be used **when it is known no threads are updating**; `sumThenReset()` / `getThenReset()` are likewise reliable only at a *quiescent point*.

The name "get then reset" may sound like `AtomicLong.getAndSet(0)`, yet **does not carry atomic semantics**. With accumulator classes, you cannot assume a clean boundary where "all updates before time T are recorded in the previous period, and all updates after T in the next period".

### 7.1. What is a quiescent point?

*Quiescence* is a phase in which **no updates are currently running and no new updates are started** on the accumulator about to be reset. Procedure:

1. Stop admitting updates into the current batch's accumulator, or route producers to a staging mechanism with a clear protocol.
2. Wait for all workers already holding updates for the batch to finish (e.g., `Future.get()`/`join`/lifecycle barrier).
3. Only when no writers remain, call `sumThenReset()` or `getThenReset()`.
4. Begin the new batch.

**Waiting on one list of `Future`s is insufficient if other threads are still allowed to start updates.** You must account for all writer sources, including callbacks, schedulers, queue consumers, and retries.

### 7.2. "Two equal `sum` reads" does not prove quiescence

Reading `sum()` twice and getting the same number does not prove no thread will update immediately afterward. Even a transient `activeWriters` count of 0 is insufficient if new writers can enter without coordinating with the resetting thread. You need a batch open/close protocol, lock/barrier, or epoch tracking in-flight updates.

### 7.3. Per-minute counting under continuous traffic

Reading and resetting a `LongAdder` every minute while writers keep running **does not produce an atomic per-minute counter**. If telemetry accepts approximate error, you can sometimes read `sum()` periodically on a non-resetting cumulative counter and take the difference between two reads, though the difference is also not an atomic snapshot. If exact per-interval event accounting is required, you need a data/ledger/atomic-exchange design or explicitly synchronized windowed event processing.

## 8. Comparison with AtomicLong.getAndSet(0)

```java
AtomicLong exactCounter = new AtomicLong();
exactCounter.addAndGet(3L);

long old = exactCounter.getAndSet(0L); // 3.
long now = exactCounter.get();          // 0.
```

`AtomicLong.getAndSet(0L)` is an **atomic exchange of a single `long` variable**. Atomic updates on that same variable are logically ordered either before or after the exchange point. That is the difference from `LongAdder.sumThenReset()`, which can be faster under contention but does not provide a single linearizable exchange.

**Limitation to remember:** Multiple `AtomicLong`s do not automatically form an atomic snapshot of **the whole system or an entire group of counters**. If multiple metrics must be synchronized together, you need a snapshot/transaction mechanism or a dedicated protocol.

| Need | Suggested tool |
| --- | --- |
| Multi-writer counter, occasional reads, approximate telemetry | `LongAdder.sum()` |
| `double` sum for statistics tolerating floating-point error | `DoubleAdder.sum()` |
| Max/min of a multi-threaded batch | `LongAccumulator`/`DoubleAccumulator` |
| End of writer-free batch, wanting value before clearing | `sumThenReset`/`getThenReset` |
| Only discarding completed batch data | `reset()` |
| Single `long` counter requiring atomic cutover | `AtomicLong.getAndSet(0L)` + atomic updates |
| Multiple counters requiring simultaneous exact snapshot | Business-layer coordination/transaction |

## 9. Performance, precision, and production use

Adders/Accumulators are typically useful when **many threads update the same quantity frequently** and reads are rare: spreading contention can yield better throughput in some workloads than a single `AtomicLong`, at the cost of extra memory and no atomic snapshots. Never assume it is always faster; benchmark with realistic thread counts, read frequencies, and data sizes using JMH when needed.

`LongAdder` is a `long` and can overflow per Java arithmetic; `DoubleAdder` uses binary floating-point with rounding and `NaN`/`Infinity` cases; numeric representation and business bounds must be defined upfront. For money, use exact numeric types and consistent architecture rather than choosing a floating-point accumulator for convenience.

**Do not replace `reset` by creating a new object without accounting for old writers.** Swapping a reference to a new `LongAdder` while another thread still holds the old reference can send updates into the old object; for truly lossless intervals, you need an epoch-handoff/closing protocol that awaits in-flight updates, not merely a reference swap.

## 10. Example of a batch lifecycle

```java
LongAdder batchTotal = new LongAdder();
ExecutorService pool = Executors.newFixedThreadPool(4);
try {
    List<Future<?>> writers = new ArrayList<>();
    for (int worker = 0; worker < 4; worker++) {
        writers.add(pool.submit(() -> {
            for (int i = 0; i < 1_000; i++) {
                batchTotal.increment();
            }
        }));
    }
    // In this example no other producers exist.
    for (Future<?> writer : writers) {
        writer.get();
    }
    long completedBatch = batchTotal.sumThenReset(); // 4000.
} finally {
    pool.shutdown();
}
```

This is a **snippet inside a method that may throw `Exception`**, requiring appropriate imports. When no other writer sources exist, `Future.get()` waits for all batch tasks to complete before resetting; that is what guarantees quiescence. `pool.shutdown()` at the end does not replace calling `get` to await task completion. The full program below also uses a `CountDownLatch` so workers start close together.

## 11. Complete Java 8 program with result verification

Save as **`AccumulatorResetDemo.java`**. The program launches four writers, waits for all tasks to finish, and then calls `sumThenReset` **with no writer race**. Other sections test `DoubleAdder`, `LongAccumulator` max, `DoubleAccumulator` min, manual reset, and `AtomicLong.getAndSet(0)`. It performs no wall-clock timing and uses no `sleep`, so output is repeatable.


```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.DoubleAccumulator;
import java.util.concurrent.atomic.DoubleAdder;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class AccumulatorResetDemo {
    public static void main(String[] args) throws Exception {
        LongAdder requests = new LongAdder();
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            CountDownLatch start = new CountDownLatch(1);
            List<Future<?>> writers = new ArrayList<>();
            for (int worker = 0; worker < 4; worker++) {
                writers.add(pool.submit(() -> {
                    try {
                        start.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(ex);
                    }
                    for (int i = 0; i < 1_000; i++) {
                        requests.increment();
                    }
                }));
            }
            start.countDown();
            for (Future<?> future : writers) {
                future.get();
            }
            long before = requests.sum();
            long drained = requests.sumThenReset();
            long after = requests.sum();
            requests.add(7L);
            long reused = requests.sum();
            requests.reset();
            long afterManualReset = requests.sum();

            DoubleAdder duration = new DoubleAdder();
            duration.add(1.25);
            duration.add(2.50);
            double doubleBefore = duration.sum();
            double doubleDrained = duration.sumThenReset();
            double doubleAfter = duration.sum();
            duration.add(0.5);
            duration.reset();
            double doubleAfterManualReset = duration.sum();

            LongAccumulator maximum =
                    new LongAccumulator(Long::max, Long.MIN_VALUE);
            long longIdentity = maximum.get();
            maximum.accumulate(-8L);
            maximum.accumulate(4L);
            long longBefore = maximum.get();
            long longDrained = maximum.getThenReset();
            long longAfter = maximum.get();
            maximum.accumulate(12L);
            maximum.reset();
            long longAfterManualReset = maximum.get();

            DoubleAccumulator minimum = new DoubleAccumulator(
                    Double::min, Double.POSITIVE_INFINITY);
            double doubleIdentity = minimum.get();
            minimum.accumulate(2.25);
            minimum.accumulate(1.50);
            double minBefore = minimum.get();
            double minDrained = minimum.getThenReset();
            double minAfter = minimum.get();
            minimum.accumulate(-3.0);
            minimum.reset();
            double minAfterManualReset = minimum.get();

            AtomicLong precise = new AtomicLong();
            precise.addAndGet(3L);
            long preciseDrained = precise.getAndSet(0L);
            long preciseAfter = precise.get();

            System.out.println("LongAdder before cutoff: " + before);
            System.out.println("LongAdder sumThenReset: " + drained);
            System.out.println("LongAdder after cutoff: " + after);
            System.out.println("LongAdder after reuse: " + reused);
            System.out.println("LongAdder reset: " + afterManualReset);
            System.out.println("DoubleAdder before cutoff: " + doubleBefore);
            System.out.println("DoubleAdder sumThenReset: " + doubleDrained);
            System.out.println("DoubleAdder after cutoff: " + doubleAfter);
            System.out.println("DoubleAdder reset: " + doubleAfterManualReset);
            System.out.println("LongAccumulator identity: " + longIdentity);
            System.out.println("LongAccumulator max: " + longBefore);
            System.out.println("LongAccumulator getThenReset: " + longDrained);
            System.out.println("LongAccumulator after reset: " + longAfter);
            System.out.println("LongAccumulator manual reset: " + longAfterManualReset);
            System.out.println("DoubleAccumulator identity: " + doubleIdentity);
            System.out.println("DoubleAccumulator min: " + minBefore);
            System.out.println("DoubleAccumulator getThenReset: " + minDrained);
            System.out.println("DoubleAccumulator after reset: " + minAfter);
            System.out.println("DoubleAccumulator manual reset: " + minAfterManualReset);
            System.out.println("AtomicLong getAndSet: " + preciseDrained);
            System.out.println("AtomicLong after exchange: " + preciseAfter);

            if (before != 4_000 || drained != 4_000 || after != 0
                    || reused != 7 || afterManualReset != 0
                    || doubleBefore != 3.75 || doubleDrained != 3.75
                    || doubleAfter != 0.0 || doubleAfterManualReset != 0.0
                    || longIdentity != Long.MIN_VALUE
                    || longBefore != 4 || longDrained != 4
                    || longAfter != Long.MIN_VALUE
                    || longAfterManualReset != Long.MIN_VALUE
                    || doubleIdentity != Double.POSITIVE_INFINITY
                    || minBefore != 1.5 || minDrained != 1.5
                    || minAfter != Double.POSITIVE_INFINITY
                    || minAfterManualReset != Double.POSITIVE_INFINITY
                    || preciseDrained != 3 || preciseAfter != 0) {
                throw new AssertionError("Accumulator reset demo mismatch");
            }
            System.out.println("Checks passed.");
        } finally {
            pool.shutdown();
        }
    }
}
```

Compile with JDK 17+ targeting Java 8 compatibility (or use a JDK 8 compiler):

```bash
javac --release 8 AccumulatorResetDemo.java
java AccumulatorResetDemo
```

**Stdout verified on OpenJDK 24:**


```text
LongAdder before cutoff: 4000
LongAdder sumThenReset: 4000
LongAdder after cutoff: 0
LongAdder after reuse: 7
LongAdder reset: 0
DoubleAdder before cutoff: 3.75
DoubleAdder sumThenReset: 3.75
DoubleAdder after cutoff: 0.0
DoubleAdder reset: 0.0
LongAccumulator identity: -9223372036854775808
LongAccumulator max: 4
LongAccumulator getThenReset: 4
LongAccumulator after reset: -9223372036854775808
LongAccumulator manual reset: -9223372036854775808
DoubleAccumulator identity: Infinity
DoubleAccumulator min: 1.5
DoubleAccumulator getThenReset: 1.5
DoubleAccumulator after reset: Infinity
DoubleAccumulator manual reset: Infinity
AtomicLong getAndSet: 3
AtomicLong after exchange: 0
Checks passed.
```

### Output analysis

1. Four writers increment `LongAdder` 1,000 times each; the `Future.get()` loop waits for all of them to finish. With no writers left, `sum()` and `sumThenReset()` both return **4,000**, and after reset return 0. Adding 7 and then resetting manually returns 0 again.
2. `DoubleAdder` sums 1.25 and 2.50 to 3.75; `sumThenReset()` returns 3.75 and the sum resets to 0.0; manual reset also restores 0.0.
3. `LongAccumulator(Long::max, Long.MIN_VALUE)` starts at `Long.MIN_VALUE`, receives -8 and 4 so max is 4; `getThenReset()` returns 4 and `get()` is `Long.MIN_VALUE` again. Manual reset after updating with 12 also returns to identity.
4. `DoubleAccumulator(Double::min, Double.POSITIVE_INFINITY)` starts at `Infinity`, receives 2.25 and 1.5 so min is 1.5; `getThenReset()` returns 1.5 and resets to `Infinity`.
5. `AtomicLong.getAndSet(0L)` returns 3 and atomically sets a single `long` variable to 0. This part demonstrates **the method contract**, not using a random race to "prove" atomicity from a single run.

The program checks every value by throwing `AssertionError` on mismatch rather than relying on Java `assert` (which may be disabled if the JVM is launched without `-ea`). `CountDownLatch` only helps writers start nearly simultaneously; the guarantee that **no writers remain at reset time** comes from waiting on all `Future.get()` calls and having no other update sources.

## 12. Common mistakes

| Mistake | Problem | Solution |
| --- | --- | --- |
| Calling `sumThenReset` on `LongAccumulator` | No such method exists | Use `getThenReset` |
| Calling `getThenReset` on `LongAdder` | No such method exists | Use `sumThenReset` |
| Assuming `reset` returns the old value | It returns `void` | Read separately or use the matching read-and-reset method |
| Assuming resetting an Accumulator always yields `0` | Restores identity, which may be `MIN_VALUE`/`Infinity` | Design the identity properly |
| Resetting while multiple writers still update | Interval data is unreliable and updates can be lost | Coordinate quiescence |
| Treating `sumThenReset` as atomic `getAndSet` | No single linearizable exchange | `AtomicLong.getAndSet` for a single counter |
| Waiting for some writers while ignoring callbacks/other producers | Concurrent updates still occur | Close intake and wait for all in-flight updates |
| Reading two equal `sum` values and assuming quiescence | New writers may start | Use a real lifecycle/barrier |
| Using identity `0` for `max` with negative data | Returns wrong `max` | `Long.MIN_VALUE` |
| Displaying `Long.MIN_VALUE` as a real measurement | It is only the identity of an empty batch | Track whether data has arrived |
| Using a reducer with side effects | Function can be retried under contention | Pure function, associative/commutative |
| Using subtraction or division in a multi-threaded accumulator | Depends on application order | Order-independent combining function |
| Counting money with `DoubleAdder` | Floating-point rounding error | Exact numeric type and appropriate transaction |
| Using `sumThenReset` for per-minute accounting under continuous traffic | Does not guarantee exact intervals | Atomic exchange or batch coordination |
| Swapping references to a new Adder without managing old writers | Updates can still go to the old object | Epoch/rotation with an in-flight protocol |

## 13. Exercises with answers

**1.** On a `LongAdder` where 3 and 5 have been added, you need to retrieve 8 and reset to 0 with no active writers. — `long x = adder.sumThenReset();`; afterward `adder.sum()==0`.

**2.** 100 events were counted, and you only want to discard the data without needing the value. — `adder.reset()` at a quiescent point.

**3.** On `LongAccumulator(Long::max, Long.MIN_VALUE)` with values -7, 4, and 2, retrieve the max and start a new batch. — `getThenReset()` returns 4; `get()` afterward equals `Long.MIN_VALUE`.

**4.** On `DoubleAccumulator(Double::min, Double.POSITIVE_INFINITY)` with no observations yet, what does `get()` return? — `Double.POSITIVE_INFINITY`, representing the identity with no contributions yet.

**5.** Thread A runs `sumThenReset`, while thread B continues calling `increment`. Is the previous period's total guaranteed to include every increment before the reset instant? — **No**, this is an intrinsically racy operation.

**6.** Is `LongAdder.sum()` during updates an atomic snapshot at a single instant? — **No**, only an observation of the accumulating sum.

**7.** What should you choose for an atomic exchange of a `long` counter alongside atomic increments? — `AtomicLong.getAndSet(0L)` with `AtomicLong.incrementAndGet`/`addAndGet`.

**8.** Do three separate `AtomicLong` counters guarantee a consistent simultaneous snapshot when read one by one? — **No**, a multi-variable coordination mechanism is needed.

**9.** Why must the function passed to `LongAccumulator` not log or mutate external state? — The function can be reapplied under contention, so side effects can repeat.

**10.** A counter accumulates hourly, and you want to view requests/s on a dashboard. Should you reset it continuously? — Usually use a cumulative counter and read periodically to compute an approximate delta if telemetry allows, or design an interval with an atomic cutover if exact numbers are required.

## 14. Current official documentation

- [Oracle Java SE 26 — LongAdder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): `sum`, `reset`, `sumThenReset`; warnings on non-atomic snapshots and concurrent resets.
- [Oracle Java SE 26 — DoubleAdder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAdder.html): `sumThenReset`, floating-point rounding, and usage conditions.
- [Oracle Java SE 26 — LongAccumulator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html): identity, function, `get`, `reset`, `getThenReset`, and pure reducer requirements.
- [Oracle Java SE 26 — DoubleAccumulator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAccumulator.html): identity and `double` accumulation rules.
- [Oracle Java SE 26 — AtomicLong](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): `getAndSet` and atomic updates on a single `long` variable.
- [Oracle Java SE 8 — java.util.concurrent.atomic](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/package-summary.html): reference showing these APIs have existed since Java 8.

**Conclusion:** `reset` clears data without returning a value; `sumThenReset` reads the sum and clears on **Adder**; `getThenReset` reads the combined value and restores the identity on **Accumulator**. Use them to cut over batches only when **no concurrent updates are occurring**. When an atomic cutover of a live `long` counter is needed, `AtomicLong.getAndSet(0)` offers a stronger contract; do not infer atomicity from the phrase "ThenReset".