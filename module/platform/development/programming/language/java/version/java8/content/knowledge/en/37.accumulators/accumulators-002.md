# Comparing with AtomicLong When an Atomic Value Is Needed

> **Java 8 — Accumulators.** This lesson focuses on deciding when to use `AtomicLong` when **an atomic read/update value** is needed, versus `LongAdder` and `LongAccumulator` when **accumulating metrics under high contention** is needed. The APIs presented have been available since Java 8 and remain applicable in modern Java.

## 1. Why are they both counters yet not interchangeable?

Consider two problems:

**Problem A — metric counting:** 100 threads concurrently increment a request counter. Every few seconds a dashboard reads the total. The goal is frequent updates with reasonable overhead; it does not require every read while writers are running to be a **linearizable snapshot at a single point in time**. `LongAdder` can be a good fit.

**Problem B — quota control:** Only 2 reservation slots remain. Each thread must check that a slot is available and decrement by exactly one so that three people can never book the two slots. Or the system needs to issue **unique sequence numbers**. `AtomicLong` provides CAS, get-and-increment, and conditional update primitives for a single value.

The core differences:

- `AtomicLong` provides **atomic operations on a single `long` variable**: `get()`, `set()`, `compareAndSet`, `getAndIncrement`, `incrementAndGet`, `getAndSet`, and `updateAndGet`.
- `LongAdder` specializes in summation. It has `add`, `increment`, `decrement`, `sum`, and `sumThenReset`, but **no CAS or atomic old/new value return from each increment**.
- `LongAccumulator` applies a **combining function** such as `Long::max` or `Long::min` instead of only addition. `get()` aggregates state and is **not an atomic snapshot** when writers are active.
- All three are designed for concurrency, yet they do not share the same read, update, aggregation, and reset contracts.

~~~text
Requirement
  |
  +-- Must return a distinct ID per operation? ---> AtomicLong
  |
  +-- Check-and-update one variable with CAS? ----> AtomicLong
  |
  +-- Count many requests, read sum periodically? -> LongAdder
  |       (accepting sum is not an atomic snapshot)
  |
  +-- Compute max/min from many writers? ----------> LongAccumulator
  |
  +-- Need a transaction across multiple variables/DB? -> Lock/transaction/
                                                          appropriate atomic state
~~~

**Do not start by asking "which class is faster".** First identify the invariants and consistency guarantees your business logic requires.

## 2. Comprehensive comparison table

| Property | `AtomicLong` | `LongAdder` | `LongAccumulator` |
| --- | --- | --- | --- |
| Package | `java.util.concurrent.atomic` | Same package | Same package |
| Logical value | Single `long` variable | Sum of internal parts | Combines parts via a function |
| Increment | `incrementAndGet`/`getAndIncrement` | `increment()` | `accumulate(1)` when function fits |
| Add | `addAndGet`/`getAndAdd` | `add(long)` | `accumulate(long)` |
| Read | `get()` | `sum()` | `get()` |
| Does each increment return old/new value? | **Yes** | **No, void** | **No, void** |
| CAS | `compareAndSet` | No | No |
| Update function | `updateAndGet`/`getAndUpdate`/`accumulateAndGet` | Summation | Accumulation function supplied at construction |
| Atomic snapshot while updates continue? | `get()` is an atomic read of one variable | `sum()` is not an atomic snapshot | `get()` is not an atomic snapshot |
| Reset and read together | Atomic `getAndSet(0)` | `sumThenReset()` is not atomic with updates | `getThenReset()` is not atomic with updates |
| Suitable for sequence IDs? | Yes, if overflow and persistence are managed | No | No |
| Multi-threaded updates to a hot counter | Correct, though contention may be high | Often increases throughput under high contention | Can increase throughput depending on function |
| Memory | Usually compact | Can use extra internal cells | Can use extra internal cells |
| Read cost | Read one `long` | Sum across cells | Aggregate via function |
| When to choose | Quotas, CAS, IDs, atomic state | High-writer metrics/counters | Max/min or associative reductions |

A `LongAdder.increment()` call is still **thread-safe**. "`sum()` is not atomic" does not mean the counter updates erroneously at random; it means a reader may not observe a single simultaneous snapshot of all parts while writers are running.

## 3. What does AtomicLong guarantee?

### 3.1. A single increment returns the exact old or new value

~~~java
AtomicLong sequence = new AtomicLong(10);

long old = sequence.getAndIncrement();  // 10
long now = sequence.get();             // 11
long next = sequence.incrementAndGet(); // 12
~~~

This is a Java 8 illustrative snippet; it requires `import java.util.concurrent.atomic.AtomicLong;`.

- `getAndIncrement()` returns **the value before incrementing**.
- `incrementAndGet()` returns **the value after incrementing**.
- Each call performs an atomic read-modify-write on one variable, not two independent Java operations.

Before overflow, multiple threads calling `getAndIncrement()` on the same instance will receive distinct numbers. Using it to issue tickets within a single JVM is reasonable. **Do not infer** that request/network completion order must match the order of those IDs.

### 3.2. get, set, and check-then-act bugs

~~~java
AtomicLong total = new AtomicLong();

long snapshot = total.get();
total.set(snapshot + 1);
~~~

Each `get` or `set` individually has valid semantics, but the read-then-write combination **is not atomic**. Two threads reading 0 can both write 1, even though two updates occurred.

**The right way** to increment a variable is `incrementAndGet()` or `getAndIncrement()`. Using `volatile long` with `x++` also does not turn read/add/write into a single atomic operation.

### 3.3. getAndSet is an atomic exchange

~~~java
AtomicLong window = new AtomicLong();

window.addAndGet(10);
long previous = window.getAndSet(0); // 10
long current = window.get();         // 0
~~~

A `getAndSet(0)` call has an atomic point of effect on the variable. When other updates occur concurrently, each update and swap has a logical ordering; you can delineate bucket boundaries using this primitive if all writers adhere to the appropriate contract.

### 3.4. compareAndSet is the primitive for condition and change

~~~java
AtomicLong quota = new AtomicLong(2);

boolean ok = quota.compareAndSet(2, 1); // true
boolean stale = quota.compareAndSet(2, 0); // false
~~~

`compareAndSet(expected,next)` replaces the value only if it still equals `expected` at the moment of the CAS. Under contention, the caller can re-read and retry.

A quota check must not be written like this:

~~~java
// COUNTEREXAMPLE: check and decrement are not atomic together.
if (quota.get() > 0) {
    quota.decrementAndGet();
}
~~~

Two threads can both observe `quota=1` and both decrement, driving it down to -1. Even though `decrementAndGet` is atomic on its own, the two lines do not form a critical section.

### 3.5. CAS loop protecting a single-variable quota

~~~java
static boolean tryReserve(AtomicLong available) {
    while (true) {
        long current = available.get();
        if (current <= 0L) {
            return false;
        }
        if (available.compareAndSet(current, current - 1L)) {
            return true;
        }
    }
}
~~~

This **illustrative method** is also used verbatim in the runnable program below.

- Read the quota.
- If exhausted, return `false`.
- If available, decrement only if another thread has not changed the value.
- If CAS fails, re-read rather than blindly decrementing a second time on stale data.

It protects **the invariant of one `AtomicLong` within one JVM**. If a payment database, out-of-process resource, or multiple counters are involved, appropriate transactions, idempotency, and protocols are required.

### 3.6. updateAndGet and accumulateAndGet

~~~java
AtomicLong value = new AtomicLong(20);

long updated = value.updateAndGet(x -> x + 5); // 25
long max = value.accumulateAndGet(30, Long::max); // 30
long before = value.getAndUpdate(x -> x - 2); // 30
~~~

These APIs have existed since Java 8. However, **the computation function can be re-executed if CAS encounters contention**. The callback must be **side-effect-free**: do not call a payment API, send an email, or increment another counter requiring exactly-once semantics inside the update function.

~~~java
// COUNTEREXAMPLE: this is not the place to send an exactly-once email.
value.updateAndGet(x -> {
    sendEmail();
    return x + 1;
});
~~~

`sendEmail` is a placeholder name for a side effect, not standalone code. If CAS retries, the callback may be invoked multiple times. Separate the atomic update decision from external side effects and design idempotency at the boundary.

## 4. When does LongAdder optimize best?

### 4.1. Simple accumulation API

~~~java
LongAdder requests = new LongAdder();

requests.increment();
requests.add(5);
requests.decrement();

long total = requests.sum(); // 5, assuming only the above thread.
~~~

`LongAdder.increment()` does not return the old or new sum. It returns `void`; it cannot be used like `AtomicLong.getAndIncrement()` to issue IDs or determine the sequence number of each update.

### 4.2. The idea of spreading contention

When many threads update one `AtomicLong`, they compete for write ownership of a single logical location. `LongAdder` can distribute updates across internal state cells and combine them on `sum()`.

~~~text
AtomicLong                      LongAdder (conceptual model)
----------                      ---------------------------------
Thread A ----+                  Thread A ---> cell A ----+
Thread B ----+--> one value     Thread B ---> cell B ----+--> sum()
Thread C ----+                  Thread C ---> cell C ----+
Thread D ----+                  Thread D ---> cell D ----+
~~~

This is a mental model, **not an API promise regarding the number or layout of internal cells**. Implementation details may change across JDK versions.

Common advantages when updates are frequent and reads are rare:

- Multiple writers do not necessarily contend on the same update location.
- Update speed under high contention can exceed `AtomicLong`.
- Reasonable for metrics such as request count, retry count, and cache hit count.

Trade-offs:

- Multiple cells can require **more memory**.
- `sum()` must combine multiple parts and can be more expensive than a single `get()`.
- No CAS, atomic get-and-increment, or atomic swap of the sum.
- With few writers or continuous reads, `AtomicLong` may perform better. **Benchmark your actual workload** before drawing performance conclusions.

### 4.3. sum() is not an atomic snapshot during concurrent updates

~~~java
LongAdder adder = new LongAdder();

// Multiple threads call adder.increment().
// A reader thread occasionally calls:
long observed = adder.sum();
~~~

The Javadoc states that `sum()` **is not an atomic snapshot**. Updates happening concurrently with the summation may not be reflected in the read. There is no guarantee that `observed` represents a single linearization point across all cells.

**What is guaranteed in test design:** once **you have waited for all writers to finish**, and no other source is updating, `sum()` reflects the accumulated total. The program in Section 12 verifies that exact property.

### 4.4. Do not use sum+increment to allocate IDs

~~~java
// COUNTEREXAMPLE: two threads can receive the same "id".
long id = adder.sum();
adder.increment();
~~~

Neither is there an atomic snapshot, nor is check-and-update atomic. The right primitive for issuing sequences is `AtomicLong.getAndIncrement()` provided the system also manages overflow and persistence.

### 4.5. Do not use sum as a hard quota

~~~java
// COUNTEREXAMPLE: check + increment is not atomic.
if (activeCount.sum() < LIMIT) {
    activeCount.increment();
    beginWork();
}
~~~

This is an illustration with application-provided `activeCount`, `LIMIT`, and `beginWork()`. Two threads can both pass the check when only one slot remains; `LongAdder` has no CAS to tie the condition to the mutation. Use `AtomicLong` CAS, a semaphore, or a transaction depending on the invariant.

### 4.6. longValue does not create an atomic read

`LongAdder` extends `Number`. `longValue()` returns a sum equivalent to `sum()`; it is no stronger in atomicity. `intValue()` can also narrow a 64-bit number down to 32 bits and discard high bits. For large counters, keep the `long` type when reporting.

## 5. reset and sumThenReset: a critical difference

### 5.1. AtomicLong.getAndSet(0) is an atomic exchange

~~~java
AtomicLong counter = new AtomicLong();
counter.addAndGet(10);

long finishedWindow = counter.getAndSet(0); // 10
~~~

When other writers update the same `AtomicLong` using atomic operations, the swap and each update have a logical order, allowing clean window boundaries on **a single variable**.

### 5.2. LongAdder.sumThenReset is not equivalent

~~~java
LongAdder counter = new LongAdder();
counter.add(10);

long finishedWindow = counter.sumThenReset(); // 10 with no writers.
long newWindow = counter.sum(); // 0
~~~

According to the Javadoc, `sumThenReset()` **is not atomic with concurrent updates**. `reset()` is also only appropriate when no threads are updating. If writers remain active, you cannot promise that every event falls cleanly into exactly one bucket.

`sumThenReset()` can be a very good choice when there is a true pause in updates or a barrier ensuring no old writers remain. The issue is not that the method always loses data, but that **there is no atomic read-and-reset transaction under concurrent writes**.

### 5.3. Swapping references does not necessarily isolate two windows

~~~java
AtomicReference<LongAdder> current =
        new AtomicReference<>(new LongAdder());

LongAdder previous = current.getAndSet(new LongAdder());
long count = previous.sum();
~~~

This is **a counterexample of an overly strong assumption**. An atomic reference swap does not prevent a worker that already obtained the old reference before the swap from calling `previous.increment()` **after `previous.sum()` was read**. Exact bucketing requires coordination with writers or epoch-based ownership.

### 5.4. Practical selection cases

| Goal | Choice |
| --- | --- |
| Scrape live counter metrics | `LongAdder.sum()` if non-snapshot reads are acceptable |
| Count a batch and verify after writers stop | Either `LongAdder` or `AtomicLong` can work |
| Per-window event counts must be exact despite concurrent writers | Atomic swap or a properly designed epoch/barrier mechanism |
| Accumulate increments within the same thread | No contention optimization needed; simple `AtomicLong` or `long` under appropriate synchronization |
| Only one worker updates and multiple readers need atomic `get` | `AtomicLong` provides direct semantics |

## 6. LongAccumulator and when a combining function is needed

`LongAccumulator` generalizes accumulation: instead of always adding, the caller supplies a `LongBinaryOperator` and an identity value.

~~~java
LongAccumulator maximum =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

maximum.accumulate(-9);
maximum.accumulate(4);
maximum.accumulate(2);

long max = maximum.get(); // 4 with no other writers.
~~~

### 6.1. Choosing the right identity

For `max`, the identity is `Long.MIN_VALUE` because:

~~~text
max(x, Long.MIN_VALUE) = x
~~~

For `min`, `Long.MAX_VALUE` is normally chosen:

~~~java
LongAccumulator minimum =
        new LongAccumulator(Long::min, Long.MAX_VALUE);

minimum.accumulate(10);
minimum.accumulate(3);
minimum.accumulate(9);

// minimum.get() == 3 with no other writers.
~~~

**Counterexample:** choosing identity `0` for `min` of all-positive numbers can leave the result stuck at `0` instead of the minimum of the inputs.

### 6.2. Associative and side-effect-free

The accumulation function should be **associative**, meaning changing the grouping does not alter the result. It must also be **side-effect-free**, because `LongAccumulator` may invoke it during internal update mechanisms that must not be treated as exactly-once callbacks.

Suitable: `Long::max`, `Long::min`, addition within the `long` domain by contract. Unsuitable if you need a fixed result regardless of grouping: subtraction `(a,b) -> a-b`.

~~~java
// COUNTEREXAMPLE because subtraction is not associative:
LongAccumulator wrong =
        new LongAccumulator((a, b) -> a - b, 0);
~~~

In a multi-threaded system, do not rely on **input order** to define business state using a distributed accumulator. The function should also be **commutative** when ordering across writers is not part of the contract, such as `max`/`min`.

### 6.3. get() and getThenReset are still not atomic snapshots

`LongAccumulator.get()` must combine parts; it does not have the same guarantee as `AtomicLong.get()` under concurrent updates. `getThenReset()` and `reset()` are not atomic with writers. If you need the "max seen so far" for **an immediate atomic decision**, you can use `AtomicLong.accumulateAndGet(candidate, Long::max)` on a single state.

### 6.4. Identity vs. a state that received input

A newly created `max` accumulator has `get() == Long.MIN_VALUE`. That cannot distinguish "no numbers seen yet" from "received the exact input `Long.MIN_VALUE`". If the distinction matters, track additional state or a result model with a presence flag; remember that two separate atomic variables also do not automatically form a joint consistent snapshot.

### 6.5. When only addition is needed, consider LongAdder

You could create `LongAccumulator(Long::sum,0)`, but `LongAdder` has clearer `increment`/`add`/`sum` APIs for summation. Choose `LongAccumulator` only when a combining function like `max`/`min` is central, or when the design needs a thoroughly verified custom combining function.

## 7. DoubleAdder and DoubleAccumulator: floating-point error

Java 8 also provides:

~~~java
DoubleAdder total = new DoubleAdder();
total.add(0.5);
total.add(1.25);

// total.sum() == 1.75 in this example.
~~~

And:

~~~java
DoubleAccumulator minimum =
        new DoubleAccumulator(Double::min,
                Double.POSITIVE_INFINITY);

minimum.accumulate(4.5);
minimum.accumulate(-2.0);

// minimum.get() == -2.0 when there are no concurrent writes.
~~~

However, `double` arithmetic in Java follows floating-point rules and has **rounding**. `double` addition is not strictly associative:

~~~text
(1e16 + (-1e16)) + 1  can equal 1
1e16 + ((-1e16) + 1) can equal 0
~~~

Because accumulated parts may be combined in different orders, `DoubleAdder.sum()` can differ in low-order bits from a sequential loop in a fixed order.

**Do not use `DoubleAdder` by default for money requiring exact precision.** Consider integer smallest currency units or `BigDecimal` with appropriate concurrency/transactions. In addition, define a policy for `NaN`, `Infinity`, and `-0.0` when using `DoubleAccumulator`.

## 8. Memory model, visibility, and linearizability

### 8.1. An AtomicLong is a single atomic state

`AtomicLong.get()` is a read of the protected value under its corresponding memory semantics, while `compareAndSet` and update methods perform read-modify-write on that state. In concurrency, these operations can be placed in a valid effective order, rather than inferred from thread log order.

### 8.2. Thread-safe update vs. atomic aggregate

`LongAdder.add()` and `LongAccumulator.accumulate()` are designed to be thread-safe. However, `LongAdder.sum()` and `LongAccumulator.get()` aggregate across multiple parts and do not promise an atomic snapshot. The same object can expose **operations with different guarantees**.

### 8.3. Locking only on the reader does not help if writers bypass it

~~~java
// Insufficient if writers do not synchronize on the same lock:
synchronized (lock) {
    observed = adder.sum();
}
~~~

This snippet illustrates caller-supplied `lock` and `observed`. If writers do not participate in the lock, they can still update while `sum` is executing; do not expect reader-only `synchronized` to alter `LongAdder`'s contract.

### 8.4. Waiting for writers to finish before calling sum

~~~java
for (Future<?> writerTask : tasks) {
    writerTask.get();
}

long finalCount = adder.sum();
~~~

This is **an illustrative snippet** for the case where `tasks` contains all writer tasks and no other update sources exist. `Future.get()` also serves as a completion/visibility boundary; after tasks finish, reading the sum accurately reflects the updates made during that phase.

Do not use `Thread.sleep(100)` to assume writers are finished. Sleep is not a completion barrier.

## 9. Quotas, ticket IDs, and hard invariants

### 9.1. Ticket IDs

~~~java
AtomicLong nextId = new AtomicLong(0);
long id = nextId.getAndIncrement();
~~~

Each thread gets a distinct value from the same object before overflow. However, if two JVMs both create `AtomicLong(0)`, IDs can still collide; if the process restarts, the counter can also revert to its seed. You need a distributed/persistent scheme if uniqueness spans beyond a single JVM lifetime.

### 9.2. Hard quotas

An `AtomicLong` CAS loop fits a quota represented by a single state. With multiple simultaneous rules such as "tickets remaining, tickets sold, money collected" across multiple objects, CAS on one variable **does not** create a transaction across everything.

Consider `AtomicReference<ImmutableState>` updated via CAS, `synchronized`, `ReentrantLock`, a semaphore, or a DB transaction depending on the problem.

### 9.3. Side effects occur outside AtomicLong

Suppose a CAS successfully decrements quota, and then the network request to submit the order fails. `AtomicLong` does not automatically roll back a DB/request. Conversely, a retry can send duplicate side effects without an idempotency key. **Single-variable atomicity is not system-wide exactly-once processing.**

### 9.4. Multi-variable snapshots

Two separate `AtomicLong` instances can be read at **two different points in time**. If a thread increments A and then B, a reader may see A incremented while B is not. Each `get()` is atomic, yet **the pair is not a joint snapshot**.

Similarly, reading multiple `LongAdder.sum()` values in a `ConcurrentHashMap` does not automatically produce an exact point-in-time snapshot of the entire map.

## 10. Per-key counting with ConcurrentHashMap

A common Java 8 pattern:

~~~java
ConcurrentHashMap<String, LongAdder> hits =
        new ConcurrentHashMap<>();

hits.computeIfAbsent("api/login", key -> new LongAdder())
        .increment();

hits.computeIfAbsent("api/login", key -> new LongAdder())
        .increment();

long count = hits.get("api/login").sum();
// 2 if there are no competing writers.
~~~

`ConcurrentHashMap.computeIfAbsent` creates a counter for the key under the map's concurrency contract; `LongAdder` receives updates from multiple threads.

### 10.1. What must not be assumed

- The map having thread-safe operations **does not mean** iterating the whole map to call `sum` yields an atomic snapshot.
- If a thread holds a reference to an old `LongAdder`, and another thread calls `remove`/`replace` on the entry, the writer can still increment an object already removed from the map.
- If exact per-window resets are needed, do not merely swap the `LongAdder` in the map without coordinating with writers.
- If each key requires CAS/threshold enforcement rather than just metrics, `ConcurrentHashMap<K,AtomicLong>` with an appropriate contract can be used.

### 10.2. The metrics pattern is not a transaction

Counters for request counts, HTTP statuses, or cache hits per key typically tolerate observed snapshots while running. However, billing, inventory quantities, or strict audit event counts require stronger business-level guarantees.

## 11. Performance: when does LongAdder win, and when does it not?

### 11.1. Contention is a decisive factor

If only a single writer increments a counter, an `AtomicLong` can be very cheap. If many writers update one hot counter concurrently, `LongAdder` can spread contention and deliver better throughput.

However, the trade-offs are real:

- `LongAdder` can consume extra memory for multiple cells.
- Reading `sum` is typically more expensive than an atomic `get`.
- Excessively frequent reads can erode the benefit.
- With millions of rarely used counters, the memory overhead of `LongAdder` must be measured.
- For a flag/quota/state needing a CAS condition, even if `LongAdder` is faster, **it is the wrong primitive**.

Do not claim a universal speedup number. JDK, CPU, scheduler, writer count, read/write ratio, and actual workload all matter.

### 11.2. Benchmarking properly

Use JMH or a proper benchmark harness; include warmup, avoid dead-code elimination, and inspect allocations, memory, throughput, and latency. Run with the same thread counts and work volume, and measure update-only workloads separately from update + `sum` workloads.

A `for` loop in `main` timed with `currentTimeMillis` is not sufficient to draw concurrency performance conclusions.

### 11.3. Correctness matters more than benchmarks

Selection order: semantics → invariants → implementation → concurrent unit tests → performance measurement → tuning. If the goal requires CAS, you cannot switch to `LongAdder` merely because a benchmark looks good.

## 12. Runnable Java 8 demo: AtomicLong, LongAdder, LongAccumulator, and multithreading

Save the following code as **AccumulatorVsAtomicDemo.java**. The program demonstrates four writers updating concurrently, using `CountDownLatch` as a start gate and `Future.get` to ensure updates have stopped before reading the final sum. It also verifies CAS quota enforcement, ticket uniqueness, and reset methods in a writer-free state.

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class AccumulatorVsAtomicDemo {
    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
    }

    private static boolean tryReserve(AtomicLong available) {
        while (true) {
            long current = available.get();
            if (current <= 0L) {
                return false;
            }
            if (available.compareAndSet(current, current - 1L)) {
                return true;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        AtomicLong single = new AtomicLong(10);
        System.out.println("getAndIncrement returns = "
                + single.getAndIncrement());
        System.out.println("after increment = " + single.get());
        System.out.println("CAS 11 to 20 = "
                + single.compareAndSet(11, 20));
        System.out.println("CAS 11 to 30 = "
                + single.compareAndSet(11, 30));
        System.out.println("updateAndGet +5 = "
                + single.updateAndGet(x -> x + 5));

        LongAdder sequentialAdder = new LongAdder();
        sequentialAdder.add(10);
        sequentialAdder.increment();
        sequentialAdder.decrement();
        System.out.println("adder sum = " + sequentialAdder.sum());
        System.out.println("adder sumThenReset = "
                + sequentialAdder.sumThenReset());
        System.out.println("adder after reset = "
                + sequentialAdder.sum());

        LongAccumulator maxValue =
                new LongAccumulator(Long::max, Long.MIN_VALUE);
        maxValue.accumulate(-9);
        maxValue.accumulate(4);
        maxValue.accumulate(2);
        System.out.println("accumulator max = " + maxValue.get());
        System.out.println("accumulator getThenReset = "
                + maxValue.getThenReset());
        System.out.println("accumulator identity = "
                + maxValue.get());

        DoubleAdder doubles = new DoubleAdder();
        doubles.add(0.5);
        doubles.add(1.25);
        System.out.println("double sum = " + doubles.sum());

        final int workers = 4;
        final int perWorker = 5000;
        AtomicLong exactCount = new AtomicLong();
        LongAdder highContentionCount = new LongAdder();
        LongAccumulator maxSeen =
                new LongAccumulator(Long::max, Long.MIN_VALUE);
        AtomicLong ticketSequence = new AtomicLong();
        Set<Long> uniqueTickets = ConcurrentHashMap.newKeySet();
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();
        try {
            for (int worker = 0; worker < workers; worker++) {
                final int workerId = worker;
                tasks.add(pool.submit(() -> {
                    ready.countDown();
                    await(start);
                    for (int i = 0; i < perWorker; i++) {
                        exactCount.incrementAndGet();
                        highContentionCount.increment();
                        maxSeen.accumulate(workerId * perWorker + i);
                        uniqueTickets.add(ticketSequence.getAndIncrement());
                    }
                }));
            }
            await(ready);
            start.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
        System.out.println("atomic final count = " + exactCount.get());
        System.out.println("adder final count = "
                + highContentionCount.sum());
        System.out.println("max accumulated value = " + maxSeen.get());
        System.out.println("all tickets unique = "
                + (uniqueTickets.size() == workers * perWorker));
        System.out.println("ticket sequence count = "
                + ticketSequence.get());
        System.out.println("post-quiescence sumThenReset = "
                + highContentionCount.sumThenReset());
        System.out.println("post-quiescence next window = "
                + highContentionCount.sum());

        AtomicLong inventory = new AtomicLong(2);
        System.out.println("reserve first = " + tryReserve(inventory));
        System.out.println("reserve second = " + tryReserve(inventory));
        System.out.println("reserve third = " + tryReserve(inventory));
        System.out.println("inventory remaining = " + inventory.get());

        AtomicLong wrap = new AtomicLong(Long.MAX_VALUE);
        System.out.println("overflow wraps = "
                + (wrap.incrementAndGet() == Long.MIN_VALUE));
    }
}
~~~

Compile with a JDK supporting Java 8 target:

~~~bash
javac --release 8 AccumulatorVsAtomicDemo.java
java AccumulatorVsAtomicDemo
~~~

**Verified actual stdout:**

~~~text
getAndIncrement returns = 10
after increment = 11
CAS 11 to 20 = true
CAS 11 to 30 = false
updateAndGet +5 = 25
adder sum = 10
adder sumThenReset = 10
adder after reset = 0
accumulator max = 4
accumulator getThenReset = 4
accumulator identity = -9223372036854775808
double sum = 1.75
atomic final count = 20000
adder final count = 20000
max accumulated value = 19999
all tickets unique = true
ticket sequence count = 20000
post-quiescence sumThenReset = 20000
post-quiescence next window = 0
reserve first = true
reserve second = true
reserve third = false
inventory remaining = 0
overflow wraps = true
~~~

### 12.1. First part: AtomicLong

`getAndIncrement` returns the old value 10, then `get` is 11. `compareAndSet(11,20)` succeeds; `compareAndSet(11,30)` fails because state is already 20. `updateAndGet(x -> x+5)` gives 25.

### 12.2. LongAdder and LongAccumulator do not become atomic values just because a test passes

In the single-threaded part, `LongAdder` 10 + 1 - 1 = 10. `sumThenReset` returns 10 and the next sum is 0. `LongAccumulator` with `max` returns 4 and resets to identity `Long.MIN_VALUE`.

The multi-threaded part performs **4*5000=20000** increments. After `Future.get()` confirms writers have finished:

- `AtomicLong.get()` = 20000.
- `LongAdder.sum()` = 20000.
- `LongAccumulator(Long::max)` returns 19999 because the inputs are numbers from 0 to 19999.
- `AtomicLong.getAndIncrement()` produces 20000 non-duplicate tickets, verified via a concurrent set.
- `sumThenReset()` after all writers stop returns 20000, and the next sum is 0.

This is not evidence that `sum()` provides an atomic snapshot during execution; all primary reads in the demo occur **after the barrier**.

### 12.3. Quota and overflow

With `inventory=2`, three CAS reservations return `true, true, false` and the remaining state is 0. This does not require a specific thread to run first in the demo; when called from multiple threads, the CAS loop still protects the single-variable condition.

Calling `incrementAndGet()` on `Long.MAX_VALUE` wraps to `Long.MIN_VALUE` due to 64-bit `long` arithmetic. Do not use an unboundedly incrementing `AtomicLong` as an ID scheme without an overflow/restart policy.

### 12.4. This is a correctness test, not a benchmark

The program also uses a concurrent set to verify uniqueness. Set overhead renders elapsed-time measurements meaningless for comparing `AtomicLong`/`LongAdder` performance. When evaluating performance, design a separate benchmark.

## 13. Overflow, negative signs, and reset

### 13.1. Long has a finite range

`AtomicLong`, `LongAdder`, and `LongAccumulator` operate on 64-bit `long` numbers and do not automatically upgrade to `BigInteger`. When addition exceeds bounds, `long` arithmetic can wrap. Atomic updates do not imply overflow detection.

### 13.2. LongAdder allows negative numbers

~~~java
LongAdder delta = new LongAdder();
delta.add(10);
delta.add(-4);
// delta.sum() == 6 with no other writers.
~~~

`LongAdder` is not restricted to increasing only. However, if state must remain "non-negative at all times", `LongAdder` lacks an appropriate CAS primitive to reject out-of-bounds updates.

### 13.3. A zero counter does not say whether input has occurred

A newly created `LongAdder` has `sum=0`. A `LongAdder` that received `+1` and `-1` also has `sum=0`. If business logic needs to know **whether any record has ever arrived**, a separate presence/history model is required.

With `LongAccumulator(max)`, identity `Long.MIN_VALUE` cannot distinguish "no input yet" from an exact input of `Long.MIN_VALUE`. When that distinction is needed, design separate state and consider joint atomicity.

### 13.4. Reset requires true quiescence

Do not call `reset` on a `LongAdder` with active writers if business expectations forbid lost or misclassified updates. Use a completion barrier, writer-managed lifecycle, or a primitive supporting atomic windows.

## 14. Twenty-four common mistakes

### Mistake 1. Allocating IDs with LongAdder using sum then increment

There is no atomic check-and-increment. Multiple threads can receive the same number. **Use `AtomicLong.getAndIncrement()`.**

### Mistake 2. Using LongAdder as a hard quota

`sum()<limit` followed by `increment` is not a transaction. **Use CAS, a semaphore, or a transaction.**

### Mistake 3. Thinking LongAdder.sum() is atomic

There is no atomic snapshot across multiple cells while writers are running. **Define metrics consistency properly.**

### Mistake 4. Thinking LongAdder updates are unsafe

Wrong. Updates have an appropriate concurrency design; reading the sum has different guarantees. **Separate thread-safe updates from snapshot consistency.**

### Mistake 5. Writing AtomicLong.get()+set() for an increment

A separate read and write do not guarantee read-modify-write atomicity. **Use `incrementAndGet`.**

### Mistake 6. Writing volatile long x++ instead of AtomicLong

`volatile` does not make addition atomic. **Use `AtomicLong` or an appropriate lock.**

### Mistake 7. Using sumThenReset under concurrent load

It does not guarantee that every event belongs to exactly one period. **Use a valid barrier/epoch or an atomic exchange.**

### Mistake 8. Believing swapping a LongAdder reference closes the window

Old writers may hold the old reference. **Manage writer ownership.**

### Mistake 9. Thinking LongAccumulator.get() is an atomic getter

It aggregates multiple parts. **Choose `AtomicLong` if atomic state reads are needed.**

### Mistake 10. Non-associative accumulator function

Subtraction yields results that depend on grouping. **Choose a valid combining operation such as `min`/`max`.**

### Mistake 11. Wrong identity

`min` with `identity=0` when data is positive can always return 0. **Use `Long.MAX_VALUE` for `min`.**

### Mistake 12. Side effects in CAS/accumulator functions

Functions can be re-executed or coordinated by the runtime. **Keep functions pure.**

### Mistake 13. Using DoubleAdder for exact money

Floating-point has rounding errors. **Use smallest-unit integers or `BigDecimal`.**

### Mistake 14. Believing DoubleAdder always adds to the exact same bits as sequential order

Grouping changes rounding. **Define tolerance or use a deterministic algorithm.**

### Mistake 15. Assuming LongAdder is always faster than AtomicLong

Not true for all workloads. **Benchmark with realistic read/write/contender/memory ratios.**

### Mistake 16. Using AtomicLong when a multi-variable transaction is needed

One atomic variable does not protect an invariant across two variables. **Use shared atomic state, a lock, or a DB transaction.**

### Mistake 17. Confusing CAS with exactly-once I/O

Network, DB, or email does not roll back automatically. **Idempotency/transactions are a separate concern.**

### Mistake 18. Using Thread.sleep to wait for writers

There is no completion guarantee. **Use `Future.get` or a synchronization barrier.**

### Mistake 19. Reading sum while writers are still running and asserting the exact final total

Reading before completion can miss updates. **Test after all writers have finished.**

### Mistake 20. Forgetting overflow/restart for AtomicLong sequences

`AtomicLong` does not guarantee unique IDs across JVMs/restarts or upon wraparound. **Design an ID scheme at the system scope.**

### Mistake 21. Thinking ConcurrentHashMap has a map-wide snapshot

The map and counters can still change while the reader iterates. **Use a snapshot protocol if strict consistency is required.**

### Mistake 22. Removing a counter from a map without managing old references

A writer holding the old object can increment after removal. **Design bucket and writer lifecycles.**

### Mistake 23. Confusing LongAdder.longValue() with AtomicLong.get()

`LongAdder.longValue` still relies on `sum`. **Do not treat a `Number` conversion as a new guarantee.**

### Mistake 24. Ignoring the memory of very many LongAdder instances

Multiple internal cells under contention can increase footprint. **Measure allocations and memory.**

## 15. Selection checklist

| Question | Impact on choice |
| --- | --- |
| Does each update need to return the old/new value? | `AtomicLong` |
| Is CAS/threshold needed to make decisions? | `AtomicLong` |
| Mostly incrementing a counter from many writers? | Consider `LongAdder` |
| Infrequent sum reads and no atomic snapshot needed? | `LongAdder` is usually suitable |
| Need `max`/`min` instead of a sum? | `LongAccumulator` if contract permits |
| Is the accumulation operation associative and side-effect-free? | Mandatory to verify for accumulators |
| Need exact resets while writers are running? | `AtomicLong.getAndSet` or bucket protocol |
| Need an exact total after a batch? | Wait for writers, then `LongAdder.sum()` |
| Is the data monetary? | Do not default to `DoubleAdder` |
| Multi-key counters? | Consider `ConcurrentHashMap<K,LongAdder>` |
| Snapshot comprising multiple fields? | Joint atomic state/lock/transaction |
| Running across multiple JVMs? | Local atomics are insufficient for system-wide uniqueness |
| Near `long` overflow? | Value-range policy |
| Has throughput actually been measured? | Benchmark after choosing the right semantics |

### 15.1. Recommended concurrency test suite

1. Multiple threads increment the same `AtomicLong` object; verify the final count.
2. Multiple threads acquire tickets via `getAndIncrement`; verify no duplicates.
3. CAS quota loop with multiple contenders; verify no more than the permit count is granted.
4. Multiple threads increment `LongAdder`, **wait for completion**, and verify `sum`.
5. `LongAdder.sum()` while writers are running: **do not** assert it equals an atomic snapshot.
6. `sumThenReset()` only after quiescence; verify the next window equals 0.
7. `LongAccumulator(max)` receiving data across multiple threads; verify final `max`.
8. `LongAccumulator` identity is correct before any input arrives.
9. Test `Long.MAX_VALUE` overflow.
10. Verify no writers remain after removing/swapping a counter in a map.
11. For `DoubleAdder`, test rounding/tolerance policies on large and small values.
12. For multi-variable transactions, verify atomicity at the appropriate data layer.

## 16. Self-check exercises and answers

**Question 1.** Why is `LongAdder` not a good choice for issuing sequence numbers?

**Answer:** Because `increment()` returns `void`, `sum()` is not an atomic snapshot, and the `sum()+increment()` pair is not atomic; `AtomicLong.getAndIncrement()` can atomically issue the old value.

**Question 2.** Multiple threads increment a metrics counter concurrently, but it is read only once every few seconds; what should you consider?

**Answer:** `LongAdder`, if requirements accept that `sum()` is not an atomic snapshot while updates are occurring.

**Question 3.** How does `AtomicLong.get()` differ from `LongAdder.sum()`?

**Answer:** `get()` reads a single atomic state, whereas `sum()` aggregates multiple parts and does not guarantee an atomic snapshot under concurrent writes.

**Question 4.** Does `LongAdder.increment()` return the sum after incrementing?

**Answer:** No. It returns `void`.

**Question 5.** Why is `get()+set(get()+1)` unsafe?

**Answer:** Another thread can interleave between the read and write steps and cause a lost update.

**Question 6.** When you need CAS to check `quota > 0` and decrement by 1, what should you use?

**Answer:** `AtomicLong.compareAndSet` in a loop, or an appropriate synchronization/transaction tool.

**Question 7.** Does `LongAdder.sumThenReset()` guarantee atomicity with writers?

**Answer:** No. You must stop writers or use another design if exact period boundaries are required.

**Question 8.** Is `AtomicLong.getAndSet(0)` different from `sumThenReset()`?

**Answer:** Yes, it is an atomic exchange on a single `AtomicLong`.

**Question 9.** What does `LongAccumulator(Long::max,Long.MIN_VALUE)` initially return?

**Answer:** `Long.MIN_VALUE`, the identity for `max`.

**Question 10.** Should `LongAccumulator((a,b)->a-b,0)` be used as a deterministic parallel subtractor?

**Answer:** No. Subtraction is not associative.

**Question 11.** Does `LongAccumulator.get` provide an atomic snapshot?

**Answer:** Not while threads are still calling `accumulate`.

**Question 12.** Why is `DoubleAdder` not used by default for money?

**Answer:** Floating-point rounding can cause monetary amounts to drift from exactness; choose smallest-unit integers or `BigDecimal` with a concurrency contract.

**Question 13.** After all writer tasks complete, can `LongAdder.sum` equal the total increments performed?

**Answer:** Yes, assuming no other writers exist and considering `long` arithmetic bounds.

**Question 14.** Is a thread issued a smaller ID guaranteed to finish first?

**Answer:** No. `AtomicLong` only assigns sequence numbers at the increment point, whereas work/I/O order can differ.

**Question 15.** Do two `AtomicLong` instances form a joint transaction?

**Answer:** No; a shared atomic state, lock, or transaction is needed when an invariant spans multiple variables.

**Question 16.** Does `AtomicLong` automatically prevent overflow?

**Answer:** No; `long` updates can wrap at the 64-bit boundary.

**Question 17.** Does `ConcurrentHashMap<K,LongAdder>` help with per-key counting?

**Answer:** Yes. `computeIfAbsent` and `increment` are a Java 8 pattern, though snapshot/reset/removal require a clear lifecycle.

**Question 18.** Why is `AtomicReference.getAndSet(new LongAdder)` not enough to close a bucket?

**Answer:** Because a writer holding the old reference can still increment after the swap; you must coordinate with writers.

## 17. Summary

- **`AtomicLong` is for a single variable with atomic operations**: CAS, conditional updates, get-and-increment, get-and-set, and local sequence allocation.
- **`LongAdder` specializes in multi-writer summation**, often improving throughput under high contention; `sum()` is not an atomic snapshot while updates are running.
- **`sumThenReset()` is not equivalent to `AtomicLong.getAndSet(0)`** under concurrent updates. Use `LongAdder` resets when writers are guaranteed stopped or a coordination protocol is in place.
- **`LongAccumulator` supports `max`/`min` and associative/side-effect-free combining functions**, though `get()` is also not an atomic snapshot while writers are active.
- **`DoubleAdder` and `DoubleAccumulator` do not guarantee order-independent floating-point sums** and are not suitable by default for exact monetary data.
- **Atomicity does not automatically become a transaction across multiple variables, JVMs, or external systems**; overflow and idempotency require separate design.
- **The Java 8 test suite** verifies final totals after a completion barrier, `AtomicLong` ticket uniqueness, CAS quotas, and safe resets after quiescence.
- Choose primitives by **business correctness first, benchmarks second**. All of these are concurrency APIs still supported in current Java.

### Official references

- [Oracle Java SE 8 — AtomicLong](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/AtomicLong.html)
- [Oracle Java SE 8 — LongAdder](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/LongAdder.html)
- [Oracle Java SE 8 — LongAccumulator](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/LongAccumulator.html)
- [Oracle Java SE 8 — DoubleAdder](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/DoubleAdder.html)
- [Oracle Java SE 8 — DoubleAccumulator](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/DoubleAccumulator.html)
- [Oracle Java SE 8 — ConcurrentHashMap](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentHashMap.html)
- [Oracle Java SE 8 — Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html)
- [Oracle Java SE 25 — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html)
- [Oracle Java SE 25 — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)