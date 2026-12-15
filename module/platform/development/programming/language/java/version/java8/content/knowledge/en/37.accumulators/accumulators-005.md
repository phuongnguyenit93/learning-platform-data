# sum(), get(), and Snapshot Limitations Under Concurrent Writes

**Topic:** Java 8 → Accumulators → `sum`, `get`, and snapshot limitations under concurrent writes.

**LongAdder**, **DoubleAdder**, **LongAccumulator**, and **DoubleAccumulator** belong to the **java.util.concurrent.atomic** package, introduced in Java 8 and still supported in modern Java. They allow multiple threads to update a shared metric while potentially reducing contention when contention is high. However, reading **sum()** or **get()** is not guaranteed to be an **atomic snapshot** while multiple threads continue writing.

**Key point:** *Thread-safe updates* do not equate to *reading a sum at a single linearizable point in time*. When `sum`/`get` computes a value from multiple components, other updates can occur between reads. Some updates happening during summation may not appear in that read's result.

Conversely, **when there are no concurrent updates and prior writers have completed and synchronized properly**, `sum`/`get` returns an accurate result according to the operation and data type. This lesson focuses on the boundary between those two cases.

The standalone programs run on **Java 17+**. The accumulator classes belong to the Java 8 API; the example using **record** uses Java 17+ syntax, which is noted explicitly to avoid confusion with original Java 8.

## 1. Learning objectives

You will be able to:

1. Choose properly between **LongAdder.sum()**, **DoubleAdder.sum()**, **LongAccumulator.get()**, and **DoubleAccumulator.get()**.
2. Understand the contention-reduction mechanism based on multiple storage components.
3. Accurately explain the meaning of **NOT an atomic snapshot** in Java documentation.
4. Distinguish an observed sum while writers are running from a final sum after **quiescence**.
5. Use **Future.get**, **CountDownLatch**, and **Thread.join** to control when results are read.
6. Avoid using `sum`/`get` as an atomic check-and-update for quotas, sequences, or balances.
7. Understand the limitations of **sumThenReset**, **getThenReset**, and **reset** under concurrent writes.
8. Apply **ConcurrentHashMap<String, LongAdder>** for frequency maps without mistaking it for a map-wide snapshot.
9. Choose **AtomicLong** or **AtomicReference** when stronger consistency is required.
10. Recognize floating-point rounding error and the requirements for custom accumulation functions.

## 2. Four accumulator types and read methods

| Type | Update | Read | Data |
|---|---|---|---|
| **LongAdder** | `add(long)`, `increment()`, `decrement()` | **sum()** | `long` sum |
| **DoubleAdder** | `add(double)` | **sum()** | `double` sum |
| **LongAccumulator** | `accumulate(long)` | **get()** | Result of `LongBinaryOperator` |
| **DoubleAccumulator** | `accumulate(double)` | **get()** | Result of `DoubleBinaryOperator` |

**Adder** is an accumulator specialized for addition. **Accumulator** allows a combining function, such as `max`/`min`.

Other read methods:

- **LongAdder.longValue()** is equivalent to **sum()**.
- **DoubleAdder.doubleValue()** is equivalent to **sum()**.
- **LongAccumulator.longValue()** is equivalent to **get()**.
- **DoubleAccumulator.doubleValue()** is equivalent to **get()**.

Switching to these `Number` methods **does not make the result any stronger in atomicity**.

**Do not confuse APIs:** `LongAdder` does not have a `get()` like `AtomicLong.get()`; `LongAccumulator` does not have a `sum()` like `LongAdder`.

## 3. Why is there an atomic snapshot limitation?

When many threads contend on a single counter, an `AtomicLong` typically performs atomic updates on **one logical variable**. `Adder`/`Accumulator` classes can expand into **base and cells** to spread out contention.

Conceptual diagram:

~~~text
Thread A ── update ─► cell A
Thread B ── update ─► cell B
Thread C ── update ─► base
Thread D ── update ─► cell C
                            │
                         sum/get
                            │
            reads base and cells sequentially
                            │
                    aggregated result
~~~

Do not rely on the number of cells, scan order, or internal layout of a particular JDK release; those are not contracts for applications.

While **sum()** is reading `cell A`, another thread can update `cell A` immediately afterward. This read may omit the new update to A. Conversely, if `cell B` is updated before the reader reaches it, the read can capture the newer value of B. Thus, the result can combine data from **different points in time**.

### 3.1. Illustrative interleaving schedule

Suppose before the reader begins:

~~~text
base = 10
cell = 20
total = 30
~~~

One possible schedule is:

~~~text
Reader: reads base = 10
Writer: adds 5 to base  -> base = 15
Writer: adds 7 to cell  -> cell = 27
Reader: reads cell = 27
Reader: returns 10 + 27 = 37

Final state: 15 + 27 = 42
~~~

This is an **explanatory model for non-atomicity**, not guaranteed stdout of a specific JDK. The key takeaway: there is no guarantee that the result of `sum`/`get` corresponds to a single cut-off instant under concurrent updates.

**Do not misunderstand:** The methods remain useful for observing metrics. It does not mean there is an unsafe data race or that all results are meaningless. It simply means they are not strong enough to act as an atomic snapshot.

### 3.2. Three levels of consistency

| Level | Example | Guarantee |
|---|---|---|
| **Safe updates** | Multiple threads call `LongAdder.increment()` | No lost updates from plain `long` races |
| **Reading while writes continue** | Reader calls `sum()` while writers run | Observed value, **not an atomic snapshot** |
| **Reading after writers stop** | Wait for all `Future.get()` then call `sum()` | Exact result per the class's semantics |

That is why an observational metric for a dashboard can use `LongAdder`, whereas **ID generation**, **hard quota enforcement**, or **transaction settlement** usually require a different design.

## 4. Basic example with the four classes

Save as **AccumulatorBasicsDemo.java**:

~~~java
import java.util.concurrent.atomic.DoubleAccumulator;
import java.util.concurrent.atomic.DoubleAdder;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class AccumulatorBasicsDemo {
    public static void main(String[] args) {
        LongAdder hits = new LongAdder();
        hits.increment();
        hits.add(4);
        hits.decrement();

        DoubleAdder amount = new DoubleAdder();
        amount.add(1.25);
        amount.add(2.5);
        amount.add(-0.5);

        LongAccumulator maximum =
                new LongAccumulator(Long::max, Long.MIN_VALUE);

        maximum.accumulate(7);
        maximum.accumulate(2);
        maximum.accumulate(11);

        DoubleAccumulator peak =
                new DoubleAccumulator(
                        Double::max,
                        Double.NEGATIVE_INFINITY);

        peak.accumulate(1.5);
        peak.accumulate(3.25);
        peak.accumulate(-4.0);

        System.out.println("hits=" + hits.sum());
        System.out.println("longValue=" + hits.longValue());
        System.out.println("amount=" + amount.sum());
        System.out.println("doubleValue="
                + amount.doubleValue());
        System.out.println("maximum=" + maximum.get());
        System.out.println("peak=" + peak.get());
    }
}
~~~

~~~bash
javac -encoding UTF-8 AccumulatorBasicsDemo.java
java AccumulatorBasicsDemo
~~~

**Stdout:**

~~~text
hits=4
longValue=4
amount=3.25
doubleValue=3.25
maximum=11
peak=3.25
~~~

**Explanation:** 1+4−1=4; 1.25+2.5−0.5=3.25 in these simple numbers. `LongAccumulator` keeps the maximum 11, and `DoubleAccumulator` keeps the maximum 3.25. There are no concurrent writers during reads, so the output is deterministic.

## 5. LongAdder.sum() for frequently written statistics

Common pattern:

~~~java
import java.util.concurrent.atomic.LongAdder;

class RequestCounter {
    private final LongAdder counter = new LongAdder();

    void onRequest() {
        counter.increment();
    }

    long observedTotal() {
        return counter.sum();
    }
}
~~~

This is an illustrative class without `main()`. Request threads can call `onRequest` concurrently; a metrics-collection thread reads `observedTotal` periodically.

**Suitable for:** total call counts, total bytes, cache hits, processed event counts, per-key frequencies.

**Unsuitable on its own for:** unique sequence numbers, "allow one more request only if currently below N" gates, conditional balances, or a pair of numbers that must be read/updated atomically together.

### 5.1. Why can LongAdder be faster than AtomicLong?

Under high contention, updating across multiple cells can reduce contention on a single hotspot. That is the class's design goal.

**It is not guaranteed that LongAdder is always faster.** With few threads or very frequent reads, maintaining multiple cells and aggregating on read may yield no advantage; you must benchmark on your specific workload.

### 5.2. Is reading while writes happen allowed?

**Yes.** `sum()` may be called while other threads are updating. Just **do not advertise it as an atomic snapshot**. If a system plots charts by sampling every few seconds, observational semantics are usually appropriate.

### 5.3. Does longValue() provide a stronger snapshot?

**No.** It is equivalent to `sum()`. For `DoubleAdder`, `doubleValue` is also equivalent to `sum`. For `Accumulator`, `longValue`/`doubleValue` are equivalent to `get`.

## 6. DoubleAdder.sum() and floating-point arithmetic

With `DoubleAdder`, there is another issue independent of snapshots: **`double` addition is not strictly associative** due to rounding.

~~~text
(a + b) + c can differ from a + (b + c).
~~~

Save as **FloatingPointOrderDemo.java**:

~~~java
public class FloatingPointOrderDemo {
    public static void main(String[] args) {
        double firstOrder =
                (1e16 + 1.0) - 1e16;

        double secondOrder =
                (1e16 - 1e16) + 1.0;

        System.out.println("first=" + firstOrder);
        System.out.println("second=" + secondOrder);
    }
}
~~~

~~~bash
javac -encoding UTF-8 FloatingPointOrderDemo.java
java FloatingPointOrderDemo
~~~

**Stdout:**

~~~text
first=0.0
second=1.0
~~~

When values are very large, adding a small unit can be rounded away. `DoubleAdder` does not guarantee the order in which updates across threads are combined, so the result can differ from sequential addition in a chosen order.

**Do not use `DoubleAdder` for monetary settlement.** When exact monetary amounts are needed, use an appropriate data type and transaction mechanism, such as `long` in the smallest currency unit with overflow checks, or `BigDecimal` with an explicit rounding policy.

**NaN, Infinity, and signed zero** also require a validation policy if the application allows such inputs.

## 7. LongAccumulator.get() and DoubleAccumulator.get()

An accumulator has a **combining function** and an **identity**.

~~~java
LongAccumulator maximum =
        new LongAccumulator(
                Long::max,
                Long.MIN_VALUE);

maximum.accumulate(7);
maximum.accumulate(11);

long result = maximum.get(); // 11
~~~

~~~java
DoubleAccumulator peak =
        new DoubleAccumulator(
                Double::max,
                Double.NEGATIVE_INFINITY);

peak.accumulate(1.5);
peak.accumulate(3.25);

double result = peak.get(); // 3.25
~~~

These are two independent illustrative snippets; import the corresponding classes.

### 7.1. Identity must match the operation

**Long::max** over the full `long` range should use **Long.MIN_VALUE**. If the identity is `0` and only negative numbers are supplied, the max can stay `0` even though no input equaled `0`.

**Long::min** typically uses **Long.MAX_VALUE**. `Double::max` typically uses **Double.NEGATIVE_INFINITY** if the domain allows. For `double`, explicitly define expected behavior for `NaN` and signed zero.

### 7.2. Functions should be associative, commutative, and side-effect-free

Oracle explicitly notes that accumulation order across threads is not guaranteed. For predictable results, the function should be associative and commutative under data semantics.

**The function must be side-effect-free**, because the implementation may re-invoke it when an update fails due to contention.

~~~java
// Illustrative anti-pattern:
new LongAccumulator((a, b) -> {
    sendEmail(b);  // Do not perform side effects in an accumulator.
    return Math.max(a, b);
}, Long.MIN_VALUE);
~~~

This is a conceptual example; `sendEmail` is a hypothetical method. Retries can cause the email to be sent more than once.

**Do not use an Accumulator to store the "chronologically last updated value"** if the function depends on order; cross-thread order is not guaranteed. You need a sequence, timestamp, and a different state type with explicit comparison/update rules.

## 8. After writers finish: computing an exact total

Use **Future.get** to await completion of all updates before reading.

Save as **ConcurrentFinalTotalDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class ConcurrentFinalTotalDemo {
    public static void main(String[] args) throws Exception {
        int workers = 4;
        int iterations = 25_000;

        LongAdder visits = new LongAdder();
        LongAccumulator maximum =
                new LongAccumulator(Long::max, Long.MIN_VALUE);

        ExecutorService executor =
                Executors.newFixedThreadPool(workers);

        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int w = 0; w < workers; w++) {
                futures.add(executor.submit(() -> {
                    for (int i = 0; i < iterations; i++) {
                        visits.increment();
                        maximum.accumulate(i);
                    }
                }));
            }

            for (Future<?> f : futures) {
                f.get();
            }

            System.out.println("visits=" + visits.sum());
            System.out.println("max=" + maximum.get());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ConcurrentFinalTotalDemo.java
java ConcurrentFinalTotalDemo
~~~

**Stdout:**

~~~text
visits=100000
max=24999
~~~

**Why can the final numbers be verified?**

- 4 × 25,000 = 100,000 increments.
- Each thread feeds values from 0 through 24,999 into `max`.
- **Future.get() on all tasks completed** before `sum`/`get`.
- No remaining workers in the list continue writing.
- The `Future.get` contract provides memory-consistency guarantees, ensuring the reader sees the completed updates.

**If another producer shares the same adder/accumulator without being stopped or awaited**, the quiescence assumption fails. You must control all relevant write paths.

## 9. Quiescence: a stopping point before reading

A **quiescent point** means no concurrent updates occur on the object while reading. It can be achieved by:

- Waiting on all `Future.get` calls or `Thread.join`.
- Using `CountDownLatch`/`Phaser`/`CyclicBarrier` with a clear protocol that writers have paused.
- A lock protecting both readers and writers.
- Stopping admission of new writers and waiting for in-flight writers to finish.

**Do not use `Thread.sleep(10)`** to claim producers have stopped. Sleep duration creates no synchronization relationship, and the scheduler makes no promise a task finishes in that interval.

**`ExecutorService.shutdown()`** also does not mean all tasks have immediately finished. It only stops accepting new tasks. To confirm completion, wait on `Future.get`/`awaitTermination`.

### 9.1. Controlling a writer with latches

Save as **PausedWriterDemo.java**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.LongAdder;

public class PausedWriterDemo {
    public static void main(String[] args) throws Exception {
        LongAdder counter = new LongAdder();

        CountDownLatch firstDone = new CountDownLatch(1);
        CountDownLatch proceed = new CountDownLatch(1);

        ExecutorService pool =
                Executors.newSingleThreadExecutor();

        try {
            Future<?> writer = pool.submit(() -> {
                counter.add(3);
                firstDone.countDown();

                try {
                    proceed.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }

                counter.add(7);
            });

            firstDone.await();

            // Writer is waiting on the latch and not updating further.
            System.out.println("paused=" + counter.sum());

            proceed.countDown();
            writer.get();

            System.out.println("finished=" + counter.sum());
        } finally {
            proceed.countDown();
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 PausedWriterDemo.java
java PausedWriterDemo
~~~

**Stdout:**

~~~text
paused=3
finished=10
~~~

**What the example proves:** `sum()` is exact when the writer has been brought to a pause point and after the writer finishes.

**What the example does not prove:** that `sum()` provides an atomic snapshot when a writer actually updates concurrently during a read.

## 10. reset(), sumThenReset(), and getThenReset()

The reset methods are designed for periods **without concurrent updates**:

~~~text
LongAdder.reset()
LongAdder.sumThenReset()
DoubleAdder.reset()
DoubleAdder.sumThenReset()
LongAccumulator.reset()
LongAccumulator.getThenReset()
DoubleAccumulator.reset()
DoubleAccumulator.getThenReset()
~~~

**`sumThenReset()`/`getThenReset()` are not atomic drains while writers are writing.** They are equivalent in effect to reading the sum/value and then resetting the state-holding variables. Concurrent updates can interleave with that process, so the returned total is not guaranteed to be the exact final total before a reset boundary.

### 10.1. Reset demo without writers

Save as **QuiescentResetDemo.java**:

~~~java
import java.util.concurrent.atomic.DoubleAdder;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class QuiescentResetDemo {
    public static void main(String[] args) {
        LongAdder window = new LongAdder();
        window.add(5);

        System.out.println("window="
                + window.sumThenReset());
        System.out.println("afterWindow="
                + window.sum());

        LongAccumulator max =
                new LongAccumulator(
                        Long::max,
                        Long.MIN_VALUE);

        System.out.println("maxBefore="
                + max.get());

        max.accumulate(7);
        max.accumulate(2);
        max.accumulate(11);

        System.out.println("maxWindow="
                + max.getThenReset());
        System.out.println("maxAfter="
                + max.get());

        DoubleAdder measure = new DoubleAdder();
        measure.add(2.75);

        System.out.println("doubleWindow="
                + measure.sumThenReset());
        System.out.println("doubleAfter="
                + measure.sum());
    }
}
~~~

~~~bash
javac -encoding UTF-8 QuiescentResetDemo.java
java QuiescentResetDemo
~~~

**Stdout:**

~~~text
window=5
afterWindow=0
maxBefore=-9223372036854775808
maxWindow=11
maxAfter=-9223372036854775808
doubleWindow=2.75
doubleAfter=0.0
~~~

**LongAccumulator** resets to identity `Long.MIN_VALUE`, not to `0`, because it was initialized with `Long::max`.

### 10.2. Risk when resetting concurrently with writes

~~~text
Exporter                      Writer
--------                      ------
Reads one cell
                              Updates the cell just read
Resets that cell
                              Updates another cell
Resets the next cell
Outputs result
~~~

There is no guarantee that every event is classified cleanly into the previous or next period.

**Do not finalize financial figures or exact event windows with `sumThenReset` while producers are still writing.** You must coordinate writers at a quiescent point or use an epoch-closing mechanism that tracks in-flight updates.

Even **`AtomicReference.getAndSet(new LongAdder())`** alone is not enough to close a period: a writer already holding the old adder reference can keep writing after you swap to the new object.

## 11. Histograms with ConcurrentHashMap and LongAdder

An application can count events per key using:

~~~java
ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<>();

counts.computeIfAbsent(
        key,
        ignored -> new LongAdder()).increment();
~~~

This is an illustrative snippet assuming `key` already has a value. `ConcurrentHashMap` manages concurrent map access, while `LongAdder` handles each key's count.

### 11.1. Complete program

Save as **FrequencyMapDemo.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public class FrequencyMapDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, LongAdder> freqs =
                new ConcurrentHashMap<>();

        for (String key : List.of(
                "java", "go", "java",
                "rust", "go", "java")) {

            freqs.computeIfAbsent(
                    key,
                    ignored -> new LongAdder())
                    .increment();
        }

        Map<String, Long> snapshot = new TreeMap<>();

        freqs.forEach((key, value) ->
                snapshot.put(key, value.sum()));

        System.out.println("freq=" + snapshot);
    }
}
~~~

~~~bash
javac -encoding UTF-8 FrequencyMapDemo.java
java FrequencyMapDemo
~~~

**Stdout:**

~~~text
freq={go=2, java=3, rust=1}
~~~

The data is updated before the output step, so the result is exact. `TreeMap` ensures deterministic key order in the output.

**While writers continue adding keys or incrementing counts:** Iterating `ConcurrentHashMap` and calling `sum()` repeatedly **does not produce an atomic snapshot of the entire histogram**. Different keys may be observed at different times.

Do not replace `ConcurrentHashMap` with a plain `HashMap` across concurrent writers without synchronization.

## 12. Why don't two LongAdders form a snapshot of a two-field state?

Suppose:

~~~java
LongAdder accepted = new LongAdder();
LongAdder completed = new LongAdder();
~~~

And you want to compute **`inFlight = accepted − completed`**. If a thread reads `accepted.sum()` and then `completed.sum()`, updates can occur in between. The two observed values do not come from the same instant.

**Even two separate `AtomicLong`s do not automatically provide an atomic snapshot of the pair.** `AtomicLong` provides atomic operations **per object**, not a transaction across two separate objects.

### 12.1. Using AtomicReference to an immutable state

Save as **ConsistentCountsDemo.java**:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public class ConsistentCountsDemo {
    record Counts(long accepted, long completed) {}

    public static void main(String[] args) {
        AtomicReference<Counts> state =
                new AtomicReference<>(new Counts(0, 0));

        state.updateAndGet(old ->
                new Counts(
                        old.accepted() + 3,
                        old.completed()));

        state.updateAndGet(old ->
                new Counts(
                        old.accepted(),
                        old.completed() + 2));

        Counts snapshot = state.get();

        System.out.println("accepted="
                + snapshot.accepted());
        System.out.println("completed="
                + snapshot.completed());
        System.out.println("inFlight="
                + (snapshot.accepted()
                        - snapshot.completed()));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ConsistentCountsDemo.java
java ConsistentCountsDemo
~~~

**Stdout:**

~~~text
accepted=3
completed=2
inFlight=1
~~~

**Explanation:** `AtomicReference` points to an immutable `Counts` object. A reader reads a single reference and thus observes both fields from the same state version.

This is a consistent snapshot of **the state managed by `AtomicReference`**, not a database-wide or cross-service transaction. The `updateAndGet` function must be side-effect-free because it can be re-invoked during CAS retries.

**`record` is a Java 17+ feature** (available since Java 16). For pure Java 8, use an immutable `final` class with `final` fields and getters.

### 12.2. Locks are also suitable

If all readers and writers share the same `synchronized`/`ReentrantLock`, a group of fields can be protected together. **Locking only in the reader while writers update `LongAdder` outside the lock is insufficient.**

## 13. AtomicLong when atomic operations are needed

`AtomicLong` has the methods:

- **get()**.
- **getAndIncrement()**, **incrementAndGet()**.
- **getAndAdd()**, **addAndGet()**.
- **compareAndSet()**.
- **getAndSet()**.
- **updateAndGet()**, **getAndUpdate()**.

Example:

~~~java
AtomicLong seq = new AtomicLong();
long id = seq.getAndIncrement();
~~~

This is an atomic read-modify-write on `seq`. Contrast with:

~~~java
// Unsafe for allocating IDs:
long id = adder.sum();
adder.increment();
~~~

Two threads can obtain the exact same `id`.

### 13.1. Sequence allocation program

Save as **AtomicSequenceDemo.java**:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public class AtomicSequenceDemo {
    public static void main(String[] args) {
        AtomicLong sequence = new AtomicLong();

        System.out.println("id0="
                + sequence.getAndIncrement());
        System.out.println("id1="
                + sequence.getAndIncrement());
        System.out.println("id2="
                + sequence.getAndIncrement());
    }
}
~~~

~~~bash
javac -encoding UTF-8 AtomicSequenceDemo.java
java AtomicSequenceDemo
~~~

**Stdout:**

~~~text
id0=0
id1=1
id2=2
~~~

**Note:** This is a sequence on one `AtomicLong` within one JVM before overflow. It does not guarantee uniqueness across multiple processes or across restarts.

### 13.2. Hard quotas require atomic check-and-act

An anti-pattern:

~~~java
if (active.sum() < LIMIT) {
    active.increment();
    allowRequest();
}
~~~

Illustrative snippet with `active` as a `LongAdder`. The comparison and increment are not a single atomic action. Under multiple threads, the quota can be exceeded.

Use **Semaphore** for active request limits with proper lifecycle `acquire`/`release`, or `AtomicInteger`/`AtomicLong` CAS with an appropriate policy. For system-wide distributed quotas, use coordination at the corresponding scope.

## 14. Aggregation over time windows

To emit per-minute statistics, several approaches exist with different properties:

- **Non-resetting cumulative counter:** sample `sum()` periodically and compute the difference between two samples. During active writes, this is observational data with snapshot limits.
- **Buckets by epoch/timestamp:** route events to the appropriate bucket, define a policy for late events, and manage bucket close points.
- **Quiescent barrier:** pause or coordinate writers, wait for in-flight updates, then call `sumThenReset`.
- **Authoritative event store/transactions:** aggregate persisted data when auditability is required.

**No option is completely free:** stronger consistency typically demands synchronization, storage cost, or higher latency.

Merely swapping an `AtomicReference<LongAdder>` to a new `LongAdder` is insufficient if a writer already grabbed the old reference and has not finished. You need a protocol to know when the old adder can be safely finalized.

## 15. Performance and trade-offs

`LongAdder`/`DoubleAdder` are generally designed for a **write-heavy, read-light** model.

| Need | Typically suitable tool |
|---|---|
| Request counts for monitoring | `LongAdder` |
| Sum of `double` measurements | `DoubleAdder` |
| Contended maximum/minimum | `LongAccumulator`/`DoubleAccumulator` |
| Single-variable atomic sequence/quota | `AtomicLong`/CAS |
| Reading two fields from the same version | `AtomicReference<immutable state>` or lock |
| Final total after workers stop | `sum()`/`get()` after quiescence |
| Exact financial/audit records | Transaction/authoritative store |

Under low contention, `AtomicLong` can be simple enough. Under high contention, `Adder` typically offers better update throughput, at the cost of extra memory and reads potentially summing multiple cells.

**Never claim it is always faster.** Benchmark realistic workloads with JMH, measuring writer/reader counts, latency, CPU, memory, and GC rather than a tiny handwritten loop.

## 16. Arithmetic and data-type limits

**LongAdder** holds a `long` value; summing past `Long.MAX_VALUE` can wrap around per `long` arithmetic. It does not automatically switch to `BigInteger` or throw an overflow error.

~~~java
LongAdder adder = new LongAdder();
adder.add(Long.MAX_VALUE);
adder.add(1L);

long total = adder.sum();
// total equals Long.MIN_VALUE in this single-threaded example.
~~~

**DoubleAdder** and **DoubleAccumulator** are subject to IEEE floating-point limits: rounding, `NaN`, infinities, and signed zero. If business logic needs monetary calculations or quantities that must be exact, use an appropriate numeric type/algorithm.

`Number` conversions such as `intValue()` and `floatValue()` can lose precision due to narrowing and **do not improve snapshot semantics**.

## 17. Common mistakes

1. **Treating `sum()` or `get()` as an atomic snapshot while writers are still writing.** Oracle's documentation explicitly states there is no such guarantee.
2. **Confusing thread-safe updates with linearizable sum reads.** Those are two different concepts.
3. **Switching `sum()` to `longValue()` to "read atomically".** They are equivalent.
4. **Using `sum()+increment` to allocate sequences.** This is not an atomic fetch-and-increment.
5. **Using `sum()` to check a hard quota and then incrementing.** Check-and-act is not atomic.
6. **Asserting the final total before writers finish.** Requires `Future.get`/`Thread.join` or proper synchronization.
7. **Using `Thread.sleep` as proof writers have stopped.** Scheduling is not guaranteed.
8. **Waiting on only some workers while other writers remain.** Quiescence does not yet exist.
9. **Calling `sumThenReset` while producers run when exact windows are required.** Races can occur.
10. **Swapping to a new `LongAdder` without coordinating writers holding the old object.** Epoch closing becomes inaccurate.
11. **Using `DoubleAdder` for monetary ledgers.** Floating-point rounding is unsuitable.
12. **Putting side effects in an `Accumulator` function.** It may be re-invoked due to contention.
13. **Choosing a non-associative or non-commutative function** when order-independent results are required.
14. **Choosing the wrong identity**, such as `Long::max` with `0` when all inputs are negative.
15. **Using plain `HashMap` instead of `ConcurrentHashMap`** for multi-writer histograms.
16. **Treating multiple `sum()` calls across multiple counters as a same-version snapshot.** There is no such guarantee.
17. **Using two `AtomicLong`s and thinking the pair of fields is atomic.** Each object only has its own individual atomic access.
18. **Ignoring `long` overflow** or `double` `NaN`/`Infinity`.
19. **Measuring performance on a light test** and concluding `LongAdder` is always better than `AtomicLong`.
20. **Relying on a random race test to prove "`sum` always misses updates".** Behavior is unpredictable per schedule.
21. **Using transient metric values for authoritative settlement.** Requires a data source with appropriate consistency.
22. **Failing to document the semantics of metric-returning APIs**, leading callers to mistake observed samples for exact point-in-time counts.

## 18. Testing and production checklist

- [ ] Determined whether this figure is an **observational statistic** or a **mandatory exact value**.
- [ ] Used **`sum()` for Adder**, **`get()` for Accumulator**.
- [ ] When testing final totals, awaited **all writers**.
- [ ] Avoided asserting a specific in-progress value based on `Thread.sleep`.
- [ ] Called any reset methods only at quiescent points, or explicitly accepted race risk.
- [ ] When closing buckets, handled writers holding old-epoch references.
- [ ] Verified Accumulator functions are pure, associative/commutative in domain, with proper identity.
- [ ] For `double`, defined policies for rounding, `NaN`, `Infinity`, and signed zero.
- [ ] For `long`, accounted for overflow and narrowing conversions.
- [ ] When using `ConcurrentHashMap`, understood map-wide concurrent read limitations.
- [ ] For IDs/quotas, used atomic check-and-act or transactional admission.
- [ ] When a multi-field snapshot is needed, used a single atomic state/lock appropriately.
- [ ] Benchmarked under realistic contention rather than assuming performance.
- [ ] Ensured a mechanism to wait for writers to stop before emitting finalized period totals.
- [ ] Documented on dashboards/exports that results are observed samples while concurrent writes continue.

## 19. Self-practice exercises

**Exercise 1.** Use 4 workers, each incrementing a `LongAdder` 10,000 times, await `Future.get`, and assert total 40,000. Why should you not assert 40,000 while tasks are still running?

**Exercise 2.** Use `LongAccumulator(Long::max, Long.MIN_VALUE)` with -3, -5, -2. Predict `get()` after quiescence. What happens if identity is `0`?

**Exercise 3.** Run `FloatingPointOrderDemo` and explain why `DoubleAdder` does not promise a sum matching a specific addition order.

**Exercise 4.** After stopping writers, call `sumThenReset` and check the numbers before/after. Describe an interleaving schedule showing why resetting during active writes cannot close an exact period.

**Exercise 5.** Count frequencies with `ConcurrentHashMap<String,LongAdder>`. Why is exporting the map while writers are still adding keys not an atomic snapshot?

**Exercise 6.** Design a quota of 100 concurrent requests using `Semaphore`. When must you release, and why not use `sum()<100` followed by `increment`?

**Exercise 7.** Create two counters `accepted`/`completed` and convert them to `AtomicReference<Counts>` to read the same version. Explain the pros and cons.

**Exercise 8.** Design per-minute buckets that handle writers holding references to old buckets. Describe a barrier or event-store mechanism.

**Exercise 9.** Explain why placing a side effect inside a `LongAccumulator` function can execute the action more than once.

**Exercise 10.** Why must a `LongAdder` vs `AtomicLong` benchmark control thread count, read/write ratio, JIT, and GC?

## 20. Review questions

**1. How do you read a `LongAdder`?** — `sum()`.

**2. How do you read a `LongAccumulator`?** — `get()`.

**3. Are `sum`/`get` atomic snapshots while concurrent writers are active?** — No.

**4. Do thread-safe increments make `sum` linearizable?** — No, those are two different guarantee levels.

**5. When are `sum`/`get` exact?** — When there are no concurrent updates during aggregation, and prior updates have completed/synchronized properly.

**6. By what mechanism does `LongAdder` reduce contention?** — It can split updates across a base and cells.

**7. Is `LongAdder.longValue` stronger than `sum`?** — No, they are equivalent.

**8. Why does `DoubleAdder` have rounding dependent on combination order?** — Floating-point addition is not strictly associative.

**9. What properties does an `Accumulator` function need?** — Side-effect-free, and for predictability associative/commutative with a valid identity.

**10. Identity for `Long::max` over the full `long` range?** — `Long.MIN_VALUE`.

**11. Does `sumThenReset` guarantee exact period cutoffs while writers remain active?** — No.

**12. Why is `Future.get` needed for every writer before asserting the final `sum`?** — To confirm completion and establish visibility/happens-before.

**13. Can `Thread.sleep` be used to guarantee writers have finished?** — No.

**14. Can `LongAdder.sum()+increment` be used to issue unique IDs?** — No.

**15. How is `AtomicLong.getAndIncrement` different?** — Atomic read-modify-write on a single variable.

**16. Do two consecutive `LongAdder` reads belong to the same version?** — Not guaranteed.

**17. How does `AtomicReference<immutable state>` help?** — A reader receives one object carrying a pair of fields from the same version.

**18. Is iterating a `ConcurrentHashMap` and summing its values during writes a global snapshot?** — No.

**19. Does `LongAdder` automatically prevent overflow?** — No.

**20. What does `DoubleAccumulator` require regarding `NaN`?** — Domain validation or an explicit policy.

**21. Can an `Accumulator` function be invoked again under contention?** — Yes.

**22. Can an `Accumulator` be used as a "latest value by thread order"?** — Unsuitable.

**23. Is `LongAdder` useful for live metrics?** — Yes, when observed-sample semantics are acceptable.

**24. If you only wait for one of several writers, is it quiescent?** — Not yet.

**25. Does a race test that fails to reproduce a missing update prove `sum` is atomic?** — No; the API contract remains non-atomic.

## 21. Summary

**`LongAdder.sum()`, `DoubleAdder.sum()`, `LongAccumulator.get()`, and `DoubleAccumulator.get()` are safe APIs for concurrent accumulation, but they are not atomic snapshot operations while writers continue updating.**

Remember:

- Adders use **`sum()`**; Accumulators use **`get()`**.
- Concurrent updates are designed to be thread-safe, yet aggregate reads may omit updates occurring during the scan.
- **No concurrent writers** after proper synchronization is the condition for reading an exact total.
- **`sumThenReset`/`getThenReset`/`reset` are not atomic drains** while writers run; use them at quiescent points or with a dedicated period-closing protocol.
- `Double` has order-dependent rounding and special values; `Accumulator` requires pure functions and a proper identity.
- `ConcurrentHashMap` + `LongAdder` works well for histograms, though reading the entire map during writes does not produce a global snapshot.
- For IDs, quotas, or a single variable needing atomic check-and-update, consider **`AtomicLong`/CAS/`Semaphore`**.
- For same-version multi-field snapshots, use **`AtomicReference` to immutable state** or locks/transactions.
- **Observational metrics differ from audit data and exact settlement.** Choose the right consistency before optimizing throughput.
- Test using `Future.get`/latches/barriers with explicit protocols, not `Thread.sleep`.

### Official Oracle documentation

- [LongAdder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [DoubleAdder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAdder.html)
- [LongAccumulator — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html)
- [DoubleAccumulator — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/DoubleAccumulator.html)
- [AtomicLong — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html)
- [AtomicReference — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [ConcurrentHashMap — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Future — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html)