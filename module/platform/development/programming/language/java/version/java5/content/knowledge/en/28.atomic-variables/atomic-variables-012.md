# Performance Impact of High Contention and CAS Retry Loops

## 1. Atomic does not mean zero cost

Classes such as `AtomicInteger`, `AtomicLong`, and `AtomicReference` provide atomic operations on a variable shared among multiple threads. They often help avoid explicit locking for simple updates such as incrementing a counter, swapping a reference, or updating state using compare-and-set (CAS).

However, an atomic operation must still coordinate with other threads. When many threads continuously update the same variable, they contend for write access to the same memory location. A thread may have to retry because the value changed since its previous read. This cost grows with contention and can sharply reduce throughput.

Therefore, two questions must be separated:

- **Correctness:** is the operation atomic and does it have appropriate memory visibility?
- **Performance:** does the operation maintain acceptable throughput and latency under concurrent load?

An atomic solution can work very well under low contention, yet is not necessarily the fastest choice when hundreds of threads update one hot variable simultaneously. In some workloads, exclusive locking can be more efficient because it limits the number of threads competing on CAS and allows threads to wait rather than continuously retrying.

This lesson belongs to the **Atomic Variables** chapter of the `JAVA_VERSION_JAVA5` module. Atomic classes were introduced in Java 5 and are still used in modern Java. It focuses on contention cost, CAS retries, ways to reduce hotspots, `LongAdder`, and benchmarking methodology.

## 2. How do CAS and retry loops work?

CAS (compare-and-set) takes three pieces of information:

1. The expected current value.
2. The new value to write.
3. The operation succeeds only if the actual value still equals the expected value at the time of the atomic update.

Example:

```java
AtomicInteger count = new AtomicInteger(10);

boolean updated = count.compareAndSet(10, 11);
```

If the current value is still 10, the operation updates it to 11 and returns `true`. If another thread changed the value, CAS does not write the new value and returns `false`.

CAS does not automatically retry on failure. Code wanting to update based on the new value must re-read and retry:

```java
AtomicInteger count = new AtomicInteger(0);

int incrementAndGetWithCas() {
    while (true) {
        int current = count.get();
        int next = current + 1;

        if (count.compareAndSet(current, next)) {
            return next;
        }

        // Thread khác đã cập nhật trước CAS.
        // Đọc lại giá trị rồi thử lại.
    }
}
```

The loop above illustrates how to implement an increment. In application code, prefer built-in methods like `incrementAndGet()` or `getAndIncrement()` instead of writing a CAS loop manually when there is no custom update logic.

### 2.1. When must CAS retry?

Suppose two threads both read the value 5:

```text
Thread A                         Thread B
--------                         --------
current = 5                      current = 5
next = 6                          next = 6
CAS(5, 6) -> true
                                 CAS(5, 6) -> false
                                 đọc lại current = 6
                                 next = 7
                                 CAS(6, 7) -> true
```

Only one thread can succeed expecting 5. The remaining thread must read the new value and recompute.

When there are many threads:

- Many threads can read the same value simultaneously.
- Only one CAS matching that old value can succeed.
- Failed threads must re-read and keep trying.
- A single thread may fail many consecutive times even while the system is making progress.

This is why CAS loops can consume significant CPU under contention.

### 2.2. Not every atomic operation necessarily runs as a Java-level CAS loop

Atomic classes may be implemented by the JVM using intrinsics or hardware primitives appropriate to the platform. Do not assume every call to `incrementAndGet()` executes the exact Java loop illustrated above.

What matters is that **contention still carries cost**: multiple threads updating one location must coordinate in an atomic order. Implementation details can vary across JDKs, CPUs, and architectures.

## 3. How does contention degrade performance?

### 3.1. Multiple threads contending on the same variable

Suppose a service has 32 workers and all of them increment the same `AtomicLong requestCount`. Each increment is atomic, yet every worker must update the same memory location.

As thread count increases:

- Threads must contend for write access to the same memory location.
- CAS can fail because the value was changed by another thread.
- Threads re-read and retry many times.
- The CPU spends extra cycles on coordination and retries instead of business processing.
- Throughput may grow slowly, plateau, or drop as threads increase.

More threads does not mean more completed updates per second. A shared hotspot can become the bottleneck of the whole system.

### 3.2. Cache coherence and cache line ownership transfer

Modern CPUs usually keep data in private caches. When multiple cores write to one location, the cache coherence protocol must coordinate ownership of the cache line containing that location.

An update can cause cache line ownership to transfer between cores. If many threads continuously write the same variable, these transfers add latency and interconnect traffic between caches.

This is why a single atomic variable can become a bottleneck even though the computation itself is just adding an integer.

Not every failed CAS has the same cost, and the degree of impact depends on CPU, JDK, data placement, and workload. Treat cache-coherence contention as a cause to check when benchmarks show performance failing to scale with thread count.

### 3.3. CAS retries can waste CPU

A CAS loop generally does not block the thread on failure. It continues reading and retrying. The advantage is avoiding putting the thread into a waiting state on each conflict. The disadvantage is that under high contention, many threads may continuously perform work that yields no progress for those individual threads.

A handwritten loop like the following can be especially CPU-intensive:

```java
while (!atomic.compareAndSet(expected, update)) {
    expected = atomic.get();
    update = calculate(expected);
}
```

If many threads run the loop on a hot variable concurrently, retry counts can climb rapidly. Measure actual workloads instead of assuming CAS is always cheaper than locking.

### 3.4. Locks also have cost, but can perform better under high contention

Exclusive locks such as `synchronized` or `ReentrantLock` also have acquire/release overhead and can cause context switches when threads must wait. However, a lock limits how many threads execute the critical section simultaneously. When contention is sustained, organized waiting can sometimes be more efficient than having many threads continuously retry CAS.

There is no rule that atomics are always faster than locks or locks are always faster than atomics. Results depend on:

- Concurrent thread count.
- Update duration.
- Read/write ratio.
- Contention level on the same variable.
- Processing cost inside the critical section.
- Scheduler behavior and hardware platform.

## 4. Distinguishing lock-free, wait-free, and starvation

These terms describe algorithm progress properties, not a promise that every thread has low latency.

- **Lock-free:** the system guarantees at least one thread completes an operation in a finite number of steps; an individual thread may still fail many times.
- **Wait-free:** every thread completes its operation in a bounded finite number of steps, independent of other threads' progress.
- **Starvation:** a thread can be delayed for a prolonged time while other threads continuously succeed.

CAS loops are typically designed to be lock-free, not wait-free by default. One thread can lose CAS many times because other threads update first.

Therefore, looking only at total successful updates across the system is not enough. If business requirements care about per-request response time, measure percentile latencies and variance across threads as well.

## 5. LongAdder reduces contention for statistics counters

`AtomicLong` fits when a single atomic value is needed, such as a sequence number, state, or conditional update. However, for a statistics counter incremented simultaneously by very many threads, a single variable can become a hotspot.

`LongAdder` is designed to improve update throughput when many threads contend. Instead of forcing every increment to update a single cell, the implementation can spread updates across multiple internal cells and sum them when reading.

Example:

```java
import java.util.concurrent.atomic.LongAdder;

final class RequestMetrics {
    private final LongAdder completedRequests = new LongAdder();

    void requestCompleted() {
        completedRequests.increment();
    }

    long completedCount() {
        return completedRequests.sum();
    }
}
```

`LongAdder` fits metrics such as:

- Total completed requests.
- Cache hit/miss counts.
- Number of processed events.
- Error counts by category.
- Telemetry counters updated frequently and read periodically.

### 5.1. Trade-offs of LongAdder

`LongAdder.sum()` sums internal cells at read time. While other threads are still updating, the result is **not an atomic snapshot** of all increments at a single point in time.

Therefore:

| Need | More suitable choice |
| --- | --- |
| Statistics counter accepting reads that may not reflect all concurrent updates | `LongAdder` |
| Need a single atomic value to make business decisions | `AtomicLong` |
| Need to issue unique sequence numbers with an atomic increment | `AtomicLong` |
| Need to check and conditionally update a state | `AtomicLong`/`AtomicReference` with CAS or a lock |
| Need to update multiple fields that must stay consistent together | A lock or an atomically replaced immutable state |

Do not use `LongAdder.sum()` as a condition for issuing unique IDs or checking exact limits. Spreading updates improves scalability but changes read semantics compared to `AtomicLong.get()`.

### 5.2. LongAccumulator enables accumulation with a combining function

`LongAccumulator` generalizes accumulation using a combining function and an identity value. For example, it can be used to accumulate a maximum value:

```java
import java.util.concurrent.atomic.LongAccumulator;

LongAccumulator maxLatency =
        new LongAccumulator(
            new java.util.function.LongBinaryOperator() {
                @Override
                public long applyAsLong(long current, long sample) {
                    return Math.max(current, sample);
                }
            },
            Long.MIN_VALUE
        );

maxLatency.accumulate(120);
maxLatency.accumulate(85);
maxLatency.accumulate(240);

long maximum = maxLatency.get();
```

`LongAccumulator` also spreads updates to reduce contention. The accumulation function must suit combining values in an unfixed order; do not use functions with side effects or call-order dependencies.

`LongAdder` is a specialized, simpler case when only summing increments is needed.

## 6. Atomic update functions must be safe when re-invoked

Methods such as `updateAndGet`, `getAndUpdate`, and `accumulateAndGet` allow expressing update logic as a function. Under contention, the implementation may invoke the function again after CAS fails.

Therefore, the update function should have **no side effects** and be safe to evaluate multiple times:

```java
AtomicInteger balance = new AtomicInteger(100);

int next = balance.updateAndGet(
    new java.util.function.IntUnaryOperator() {
        @Override
        public int applyAsInt(int current) {
            return current - 10;
        }
    }
);
```

The function above only computes a new value from the current value. If CAS fails, it may be called again with the new value.

Do not perform side effects inside the function:

```java
// Không nên: callback có thể được gọi nhiều lần khi có contention.
AtomicInteger count = new AtomicInteger();

count.updateAndGet(
    new java.util.function.IntUnaryOperator() {
        @Override
        public int applyAsInt(int current) {
            sendEmail(); // Side effect có thể lặp.
            return current + 1;
        }
    }
);
```

If a side effect must execute exactly once, separate it from the atomic callback and design a dedicated protocol to handle successful updates, retries, or failures. Do not rely on the callback invocation count to infer the number of successful updates.

These update function APIs exist since Java 8; they remain current in modern Java. If code must run on Java 5, use a CAS loop with a pure computation function or basic atomic methods compatible with that version.

## 7. Reducing contention by changing data structures

Before changing atomic types, check whether having all threads update a single variable can be avoided.

### 7.1. Partitioning counters by category

Instead of one global counter, split into multiple counters by tenant, partition, event type, or shard. Each group has its own update point and is aggregated only when needed.

Example:

```java
ConcurrentMap<String, LongAdder> counters =
        new ConcurrentHashMap<String, LongAdder>();

void record(String category) {
    LongAdder adder = counters.get(category);

    if (adder == null) {
        LongAdder candidate = new LongAdder();
        LongAdder existing = counters.putIfAbsent(category, candidate);
        adder = existing == null ? candidate : existing;
    }

    adder.increment();
}
```

This distributes contention by category. It also increases object count and map management overhead; if `category` has very high cardinality, memory usage can grow substantially. A bounding or eviction policy for unused categories is needed if the key set is unbounded.

### 7.2. Batching: combining multiple updates into one

If a thread processes many events, it can count locally and add to the shared counter in batches:

```java
final class WorkerCounter {
    private long localCompleted;
    private final LongAdder globalCompleted;

    WorkerCounter(LongAdder globalCompleted) {
        this.globalCompleted = globalCompleted;
    }

    // Mỗi worker sở hữu một WorkerCounter riêng.
    void onRequestCompleted() {
        localCompleted++;

        if (localCompleted >= 100) {
            globalCompleted.add(localCompleted);
            localCompleted = 0;
        }
    }
}
```

This snippet illustrates the idea; `localCompleted` must belong exclusively to a single worker or be managed by an appropriate mechanism, without sharing this mutable counter across threads.

Batching reduces updates to the shared variable, at the trade-off that global figures lag and unflushed counts can be lost if a worker stops abruptly. For business metrics requiring durable accuracy, do not replace transaction recording with in-memory counters.

### 7.3. Using local variables or ThreadLocal intentionally

A local counter needs no synchronization if owned by only one thread. Counts can be aggregated periodically or when the worker finishes.

`ThreadLocal` helps associate data with individual threads, but lifecycles must be managed when using long-lived thread pools. Do not leave per-request data indefinitely in thread-locals after a request finishes. For worker-distributed counters, an explicit collection and reset mechanism is needed.

## 8. False sharing can also reduce scalability

False sharing occurs when independent variables reside on the same cache line. Two threads update two different variables, yet cache coherence must still coordinate the shared cache line.

Conceptual example:

```text
Cache line X
+----------------------+----------------------+
| counter của thread A | counter của thread B |
+----------------------+----------------------+
          ^                         ^
        Core A                    Core B

Hai counter khác nhau, nhưng cùng nằm trong một cache line.
```

This is not a logical race condition; each thread can update its own variable. The issue is that the cache line transfers back and forth between cores because both are writing.

Notes:

- False sharing cannot be deduced solely from variable names or field declaration order.
- Object layout depends on JVM, version, architecture, and allocation patterns.
- `LongAdder` uses internal cells to reduce contention; exact layout details are an implementation detail.
- Do not add manual padding before measuring, as it can increase memory footprint without improving the workload.
- Use a specialized profiler or benchmark to confirm false sharing before changing the design.

## 9. When to use Atomic, LongAdder, or Lock?

| Scenario | Usually suitable choice | Reason |
| --- | --- | --- |
| An independent increment or value swap | `AtomicInteger`/`AtomicLong` | Atomic operation on a single variable |
| Many threads updating a statistics counter | `LongAdder` | Spreads updates to reduce hotspots |
| Accumulating max/min or a suitable combining operation | `LongAccumulator` | Allows defining an accumulation function |
| Updating multiple fields that must stay consistent together | `synchronized` or `Lock` | Protects invariants across multiple operations |
| Updating immutable state via a single reference | `AtomicReference` with CAS | Replaces the whole snapshot as one unit |
| High-contention critical section with complex logic | Measure atomic vs. lock on real workload | Locking can be more efficient than CAS retries |
| Only need a concurrent map by key | `ConcurrentHashMap` | Provides map-level concurrency, avoiding unnecessary external locks |

### 9.1. AtomicReference and immutable state

If multiple fields must change as a unit, encapsulate them in an immutable object and use `AtomicReference` to replace the whole reference:

```java
final class AccountState {
    final long balance;
    final long version;

    AccountState(long balance, long version) {
        this.balance = balance;
        this.version = version;
    }
}

AtomicReference<AccountState> state =
        new AtomicReference<AccountState>(
            new AccountState(1000, 1)
        );

void deposit(long amount) {
    while (true) {
        AccountState current = state.get();
        AccountState next =
                new AccountState(
                    current.balance + amount,
                    current.version + 1
                );

        if (state.compareAndSet(current, next)) {
            return;
        }
    }
}
```

Each CAS replaces a complete snapshot. Readers obtain a single reference and read a consistent state of both `balance` and `version`.

However, contention can still cause loop retries and create many discarded snapshot objects. If logic must coordinate multiple resources or external side effects, a lock and explicit transaction boundary may fit better.

### 9.2. Avoid misusing atomics for multi-variable invariants

The following snippet is not atomic even though each field is atomic:

```java
if (available.get() > 0) {
    available.decrementAndGet();
    reserved.incrementAndGet();
}
```

Two threads can both read `available > 0`, and then both decrement. Additionally, between decrement and increment, the overall state is temporarily inconsistent.

You can use a single lock protecting both variables, or encapsulate the state in an immutable object and CAS on a single `AtomicReference`. Which approach to choose must depend on complexity, contention, and consistency requirements.

## 10. Retries, backoff, and spin hints

A custom CAS loop sometimes needs tuning under high contention. Several strategies exist:

- **Immediate retry:** simple, usually suitable when contention is low or the CAS operation is short.
- **Backoff:** wait for an increasing or jittered interval before retrying to reduce colliding threads.
- **Switch to a lock:** if contention persists, using a lock can reduce CPU wasted on retries.
- **Reduce sharing:** partitioning or batching often addresses the root cause better than tuning the loop.

Do not blindly add `Thread.sleep()` or `Thread.yield()` on every CAS failure. They alter scheduling and can worsen latency. Backoff must be measured on the specific workload.

In Java 9 and later, `Thread.onSpinWait()` is a hint to the JVM/CPU when a thread is in a short spin loop:

```java
while (!conditionMet()) {
    Thread.onSpinWait();
}
```

This is only an optimization hint, does not alter correctness, and does not force the thread to yield the CPU. Do not use an unbounded spin loop to wait for events that may arrive slowly; when long waits are needed, use a lock, condition, semaphore, queue, or appropriate blocking mechanism.

## 11. Measuring contention instead of looking only at retry counts

When benchmarking atomics, collect metrics that explain why performance changes:

- Update throughput per second.
- Latency of the operation or the request containing the operation.
- Participating thread count and actual concurrent running threads.
- Reader/writer ratio if there are both reads and writes.
- CPU utilization and runnable thread time.
- Failed CAS count if the algorithm manages retries manually.
- Allocation rate and GC when using immutable snapshots or object-allocating callbacks.
- Result variance across runs.

Do not add a shared `AtomicLong failedCas` directly inside the loop just to count retries and assume that metric has no impact on the benchmark. That measurement counter can become a new contention hotspot and distort what is being measured.

If counting retries in an experiment is needed, use thread-local counters and aggregate afterward, or run a separate profiling session. Clearly document whether instrumentation was present during measurement.

## 12. JMH example: comparing AtomicLong, LongAdder, and synchronized

JVM microbenchmarks easily go wrong due to JIT compilation, dead-code elimination, warmup, garbage collection, and scheduling. For modern Java benchmarks, JMH is the dedicated tool to consider. JMH is a benchmark library external to the JDK; `LongAdder` is in the JDK since Java 8. The example below runs on modern JDKs and measures update throughput.

Create a benchmark in a JMH project:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Group;
import org.openjdk.jmh.annotations.GroupThreads;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Group)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class AtomicContentionBenchmark {

    private final AtomicLong atomicCounter = new AtomicLong();
    private final LongAdder adderCounter = new LongAdder();
    private long synchronizedCounter;

    @Benchmark
    @Group("atomic")
    @GroupThreads(8)
    public void atomicIncrement() {
        atomicCounter.incrementAndGet();
    }

    @Benchmark
    @Group("adder")
    @GroupThreads(8)
    public void adderIncrement() {
        adderCounter.increment();
    }

    @Benchmark
    @Group("synchronized")
    @GroupThreads(8)
    public void synchronizedIncrement() {
        synchronized (this) {
            synchronizedCounter++;
        }
    }
}
```

How to read the example:

- Each group has eight threads concurrently updating a shared counter in that group's state.
- Group `atomic` measures `AtomicLong.incrementAndGet()`.
- Group `adder` measures `LongAdder.increment()`.
- Group `synchronized` measures incrementing protected by a monitor.
- Each variant has separate state per benchmark group; they do not update the same counter together.
- Results should be run across multiple forks and on the same environment.

This measurement focuses on **update throughput**. It does not fully compare the cost of reading values, snapshot semantics, or business requirements. `LongAdder.sum()` has different consistency characteristics from `AtomicLong.get()`, so if the application frequently reads after every increment, add a benchmark reflecting that read frequency as well.

### 12.1. Load matrix to investigate

Run benchmarks across multiple thread counts instead of a single configuration:

| Updating threads | What to observe |
| ---: | --- |
| 1 | Baseline overhead when there is no contention |
| 2 | Beginning of contention between threads |
| 4 | Scalability on common workloads |
| 8 | Higher contention level |
| 16 or more | Identify saturation point and performance under overload |

Suitable thread counts depend on core count, CPU quota, and workload. Do not draw conclusions solely from thread counts exceeding core counts.

### 12.2. Warmup, forks, and environment

A reproducible result should record:

- JDK version and JVM flags.
- CPU, core count, and container CPU quota.
- Operating system, architecture, and runtime environment.
- JMH version and source revision.
- Fork count, warmup iterations, measurement iterations.
- Thread count and benchmark group organization.
- Metrics, units, and read/write configuration.

Do not use a handwritten `System.nanoTime()` loop as sole evidence. JIT can optimize code away, GC and scheduler can cause results to fluctuate, and the measurement may inadvertently measure harness overhead rather than atomic operations.

## 13. How to interpret results and choose a solution

| Observation | Interpretation |
| --- | --- |
| AtomicLong is good at few threads but throughput drops as threads increase | The shared variable may have become a contention hotspot |
| LongAdder improves update throughput under high contention | Spreading updates benefits statistics workloads |
| LongAdder shows no improvement at one thread | Distributed structure overhead may be unnecessary without contention |
| `synchronized` or `ReentrantLock` performs better under high contention | Cost of organized waiting is lower than retry cost in that workload |
| High throughput but tail latency increases | The system processes many operations overall, yet some threads/requests wait longer |
| CPU climbs sharply without throughput increasing | CPU may be consumed by retries or cache-coherence traffic |
| Immutable CAS loop creates heavy allocations | Snapshots are recreated many times due to retries |
| Partitioning counters by key improves results | A single global variable was a hotspot; partitioning data reduces contention |

There is no universal thread-count or contention-ratio threshold for choosing `LongAdder`, atomics, or locks. Choose based on exact semantics and measurements of the real workload.

### 13.1. Controlled optimization process

1. Identify which variables are updated concurrently by multiple threads.
2. Determine whether the operation needs atomicity on one variable or a multi-variable invariant.
3. Measure a baseline with `AtomicLong`/`AtomicInteger` or an appropriate lock.
4. Increase thread count and vary the read/write ratio.
5. Observe throughput, latency, CPU, and allocation.
6. If it is only statistics, try `LongAdder`.
7. If data can be partitioned, try sharding or batching.
8. If CAS retries persist, compare against a lock instead of adding custom spin/backoff.
9. Verify correctness after every change.
10. Re-measure in a production-like environment and document trade-offs clearly.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming atomics are always faster than locks | Ignores CAS retry and cache coherence costs | Benchmark both atomics and locks |
| Increasing threads expecting throughput to always rise | Increases contention and wasted CPU | Find the saturation point for the workload |
| Using a single global AtomicLong for high-frequency statistics | One location becomes a hotspot | Try LongAdder or partitioning |
| Using LongAdder to issue unique IDs | `sum()` is not an atomic snapshot for concurrent updates | Use AtomicLong |
| Using an update function with side effects | Callback may re-run on CAS failure | Use pure functions, perform side effects after update |
| Writing a CAS loop manually when an API already exists | Increases complexity and bug risk | Use `incrementAndGet`, `updateAndGet` appropriately |
| Thinking CAS loops are wait-free | A thread can lose retries many times | Evaluate per-thread latency and contention |
| Adding sleep/yield after every CAS failure | Scheduling and latency can worsen | Try backoff only after measuring |
| Using unbounded spin loops for slowly arriving events | Unnecessary CPU consumption | Use a blocking mechanism |
| Counting CAS failures with a shared atomic counter | Measurement counter becomes a new contention hotspot | Count locally or profile separately |
| Manually padding objects to fix false sharing | Increases memory and depends on JVM layout | Confirm with a profiler first |
| Measuring only throughput | Misses tail latency and starvation | Measure latency and distribution across groups |
| Benchmarking variants with different semantics | Results are not comparable | Keep the same workload and invariants |

## 15. Self-check exercises

1. Why might only one thread succeed when two threads read the same value before CAS?
2. When CAS fails, what must code updating based on the new value typically do?
3. Why can CAS retries increase CPU usage while throughput fails to rise proportionally?
4. How does cache coherence affect performance when multiple cores write to one atomic variable?
5. In what situations can a lock be faster than a CAS loop?
6. Distinguish lock-free from wait-free.
7. Why can a thread still experience starvation in a lock-free algorithm?
8. What problem of shared counters does `LongAdder` solve?
9. Why is `LongAdder.sum()` unsuitable for issuing unique IDs?
10. Why must callbacks passed to `updateAndGet` avoid side effects?
11. How does batching reduce contention and what is its trade-off?
12. How does false sharing differ from a race condition?
13. When should `AtomicReference` with an immutable snapshot be used?
14. Why should retries not be counted using a global atomic counter inside the benchmark itself?
15. Which factors does JMH help control when measuring contention?

**Suggested answers:**

1. CAS updates only if the actual value still equals the expected value; after the first success, the value has changed.
2. Re-read, compute a new value, and attempt CAS with the new expectation.
3. Many threads repeat failed operations, consuming CPU cycles and contending on cache lines.
4. Cache lines may have to transfer ownership between cores, increasing latency.
5. When contention is sustained and the critical section is large enough, waiting on a lock can consume less CPU than many threads continuously retrying.
6. Lock-free guarantees progress of the overall system; wait-free guarantees each thread finishes within a bounded finite number of steps.
7. Other threads can repeatedly win CAS ahead of that thread.
8. Spreads counter updates to reduce contention on a single cell.
9. `sum()` is not an atomic snapshot while threads keep updating; use `AtomicLong` for exact sequential values.
10. Callbacks can be invoked multiple times when CAS fails, so side effects can repeat.
11. Combines many local updates into one shared update; the trade-off is delayed global metrics and potential loss of unflushed counts.
12. False sharing is cache-line contention between independent variables; a race condition is improperly synchronized concurrent access leading to unsafe logical results.
13. When multiple fields must be observed as a consistent state and the entire snapshot can be replaced with a single CAS.
14. A shared counter alters the very contention being measured and skews results.
15. Warmup, forks, measurement, thread groups, and benchmark modes; representative workloads and comparable environments are still needed.

## 16. References

- [Java SE API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic operations on integers.
- [Java SE API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): atomic updates on `long` and CAS.
- [Java SE API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): reference updates and update functions.
- [Java SE API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): high-performance counter under contention and semantics of `sum`.
- [Java SE API — LongAccumulator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html): scalable associative accumulation.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmarking tool with warmup, forks, and measurement modes.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): memory relationships and synchronization.

**Takeaway:** Atomics guarantee atomic operations on variables, yet contention still has a cost. CAS loops may have to retry many times; cache coherence and shared hotspots can limit throughput. Use `AtomicLong` when an exact atomic value is needed, `LongAdder` for statistics counters with heavy updates, and locks when complex invariants must be protected or CAS retries become too expensive. Benchmark real workloads, measure both throughput and latency, and verify correctness before choosing a solution.
