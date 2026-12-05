# Benchmarking Lock Overhead Before Choosing ReadWriteLock

## 1. ReadWriteLock Is Not Automatically Faster Than an Exclusive Lock

`ReadWriteLock` allows multiple threads to hold the read lock concurrently, whereas the write lock requires exclusive access. This model looks attractive for data that is read often and updated rarely. However, adding a second lock mode also adds overhead for state management, memory contention, and coordination between readers and writers.

Therefore, do not choose `ReadWriteLock` solely because of a high read ratio. Measure on a workload close to the real application, compare against options with the same semantics, and evaluate both throughput and latency.

A read lock can be more expensive than `synchronized` or `ReentrantLock` in low-contention scenarios, because every read still must participate in the reader management protocol. When many readers update the lock state concurrently, the cache line holding synchronization state can become a contention point. If the critical section is very short, lock overhead can exceed the duration of the protected work.

Conversely, when multiple threads read the same data structure for a sufficiently long time, concurrent read capability can offset the overhead. Writers still require exclusivity and may have to wait for current readers to finish.

This lesson belongs to the **ReadWriteLock** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations still used in modern Java, including collections, concurrency, locks, and the Java Memory Model. The content focuses on measuring lock overhead and choosing locks based on evidence.

## 2. Understand the Workload Before Measuring

A benchmark is only meaningful when it accurately represents the work the application performs. Before writing a benchmark, identify at least the following factors.

| Factor | Question to Answer | Impact on Choice |
| --- | --- | --- |
| Read/write ratio | What percentage of operations are reads vs. writes? | `ReadWriteLock` has a potential advantage when reads dominate |
| Concurrent thread count | How many readers and writers are active simultaneously? | Contention increases with concurrency level |
| Critical section duration | How long does each operation hold the lock? | Too short a section can cause lock overhead to dominate |
| Cost of inner work | Is there computation, memory access, or I/O? | I/O inside a lock often prolongs blocking of other threads |
| Data size | Is the data small or large, with good locality? | Cache, allocation, and access cost can dominate results |
| Access pattern | Do all threads hit one key or spread across many keys? | A single global lock can create unnecessary contention |
| Latency requirements | Is throughput alone enough or must p95/p99 stay low? | High throughput can still come with high tail wait times |
| Fairness | Can writers tolerate waiting long when readers arrive continuously? | Fairness affects waiting order and throughput |

### 2.1. Read/Write Ratio Is Not the Only Factor

You can start with several scenarios:

- 99% reads, 1% writes.
- 90% reads, 10% writes.
- 70% reads, 30% writes.
- 50% reads, 50% writes.
- 10% reads, 90% writes.

These ratios are starting points for exploration, not universal decision thresholds. A 99%-read workload where each read merely fetches a very fast field may not benefit from `ReadWriteLock`. A 70%-read workload where each read traverses a large data structure may yield different results.

You also need to check access distribution. If all threads focus on the same object or key, contention differs from the case where each thread accesses an independent region of data.

### 2.2. Measure Lock Hold Time, Not Only Method Duration

A method may take 10 ms yet hold the lock for only 100 µs; the remainder is processing outside the critical section. Conversely, a method taking 200 µs that holds the lock the entire time can significantly block other writers or readers.

Distinguish between:

- **Wait time:** time a thread spends waiting to acquire the lock.
- **Hold time:** time a thread holds the lock.
- **Operation latency:** total time from the start of an operation until completion.
- **Throughput:** number of operations completed per unit of time.

If you only measure total latency, you will not know whether delay comes from lock waiting, work inside the critical section, or the remaining processing.

Do not place logging or `System.out.println` inside the benchmarked region. Console I/O can overwhelm lock overhead and skew conclusions.

## 3. Alternatives to Include in the Comparison

Do not compare `ReadWriteLock` against only a single implementation. Depending on data semantics, viable alternatives may include:

| Synchronization Approach | Characteristics | When to Include in Benchmark |
| --- | --- | --- |
| `synchronized` | Language-built-in exclusive lock | Simple baseline for short critical sections |
| `ReentrantLock` | Exclusive lock with `Lock` API, supporting `tryLock`, interruptible acquisition, and `Condition` | When the application needs `Lock` control capabilities |
| `ReentrantReadWriteLock` | Multiple readers or one writer | When the workload has many concurrent reads and relatively few writes |
| `ConcurrentHashMap` | Map structure supporting concurrent access under its own contract | When the problem is truly map operations and does not require a multi-step invariant protected by a global lock |
| `StampedLock` | Read/write lock with optimistic read and lock stamps | When optimistic reads can be validated and a more complex API model is acceptable |

These choices are not always direct drop-in replacements for one another. For instance, `ConcurrentHashMap` does not automatically protect an invariant spanning multiple keys or multiple objects. A benchmark must preserve operation correctness; never drop synchronization merely to produce a faster number.

### 3.1. Baselines Must Have the Same Semantics

Suppose the data is a shared map. When comparing `synchronized`, `ReentrantLock`, and `ReentrantReadWriteLock`, all three variants must:

- Protect the same data.
- Perform the same read and write operations.
- Use the same reader/writer counts.
- Have the same initialization and data state.
- Return or consume results so the JIT cannot eliminate the work.
- Add no differing logging, allocations, or I/O between variants.

If one variant uses an exclusive lock to protect `HashMap` while another reads `HashMap` without a lock, the comparison is invalid because the semantics differ.

### 3.2. Do Not Assume ReadWriteLock Fits Every Structure

If data can be represented as an immutable object and replaced with a new snapshot, a snapshot-publishing model can reduce the need for read locks. If the problem is key-based concurrent map access, `ConcurrentHashMap` may fit better. If critical sections are short and contention is low, a simple exclusive lock is usually easier to reason about and can be faster.

Measure options that truly fit the data model, rather than turning the benchmark into a race between APIs with different semantics.

## 4. Specific Overheads of ReadWriteLock

### 4.1. Reader Management Is Still Synchronization Work

Multiple readers can hold the read lock concurrently, yet each acquire/release still requires updating or checking lock state. When many readers run across multiple cores, updating shared state can cause cache-coherence traffic.

Hence, "multiple readers running together" does not mean "free read lock." If a read operation is just a simple field lookup, lock management overhead can exceed the protected work.

### 4.2. Writers Wait for Readers and Readers Wait for Writers

The write lock is exclusive. When a writer needs to update, it must wait for readers holding the read lock to finish. While the writer holds the write lock, new readers also cannot proceed to read through the read lock.

If reader critical sections are long, writer latency can rise. If writers arrive frequently, reader throughput and latency can also degrade.

### 4.3. Fairness Can Trade Throughput for Wait Time

`ReentrantReadWriteLock` has a non-fair default mode and can be constructed with fair mode:

```java
ReadWriteLock nonFair =
        new ReentrantReadWriteLock();

ReadWriteLock fair =
        new ReentrantReadWriteLock(true);
```

- Non-fair mode generally gives better throughput, though a reader or writer can be delayed for a very long time under sustained contention.
- Fair mode uses a policy close to the waiting order of threads acquiring the lock. It can reduce the risk of a group of threads starving, but generally reduces throughput.
- Fairness is not a maximum wait-time guarantee or hard deadline.
- Non-blocking `tryLock()` can still acquire the lock immediately even when configured as fair, if the lock is available.

If the system requires writers not to wait too long, measure writer wait time and tail latency separately. Do not infer fairness from total throughput alone.

### 4.4. Read-to-Write Upgrade Is Not a Default Safe Conversion

`ReentrantReadWriteLock` allows a writer to acquire the read lock to downgrade: the writer acquires the write lock, then acquires the read lock, and only then releases the write lock. That way, the thread retains read access while other writers cannot yet slip in.

In the opposite direction, holding the read lock and calling `writeLock().lock()` to upgrade can deadlock because the thread holding the read lock prevents any writer from acquiring the write lock, while that thread itself waits for the write lock.

If an update is needed based on read data, you can release the read lock, acquire the write lock, and re-check the predicate/state before writing. Do not assume data remained unchanged in the gap between the two lock acquisitions.

`StampedLock` has its own stamp conversion operations, but it is a different API from `ReadWriteLock`, is non-reentrant, and must be used according to its own contract.

## 5. Choosing an Appropriate Benchmarking Tool

JVM microbenchmarks are very easy to get wrong due to JIT compilation, dead-code elimination, warmup, garbage collection, CPU frequency scaling, and thread interactions.

For modern Java benchmarking, `Java Microbenchmark Harness (JMH)` is the dedicated tool to consider. JMH is not part of the JDK and is not a Java 5 API; it is the benchmarking tool used in the modern Java ecosystem. You can use JMH to measure Java 5 concurrency APIs on any supported JDK.

JMH helps organize warmup, measurement, forking, and benchmark thread synchronization. It does not automatically turn a synthetic workload into a perfect proxy for production.

### 5.1. Concepts to Configure

| Component | Purpose |
| --- | --- |
| Warmup iterations | Give the JVM time to compile and stabilize behavior |
| Measurement iterations | Collect results after warmup |
| Forks | Run the benchmark in fresh JVM processes to reduce influence of prior JVM state |
| Thread groups | Simulate reader and writer counts in a workload group |
| Benchmark mode | Measure throughput or time per operation |
| State scope | Define the scope at which data is shared across benchmark threads |
| Profiler | Observe allocation, GC, CPU, or other relevant metrics |

Do not treat the result of a single short run as a conclusion. Run multiple forks, sufficiently long warmup and measurement phases, and keep the environment equivalent across variants.

## 6. JMH Example: Reader and Writer Group Using ReadWriteLock

The following example simulates seven readers and one writer accessing a map concurrently. `Scope.Group` causes threads in the same benchmark group to share state.

Create the benchmark in a modern JMH project:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Group;
import org.openjdk.jmh.annotations.GroupThreads;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Group)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class ReadWriteLockBenchmark {

    private final Map<Integer, Integer> data =
            new HashMap<Integer, Integer>();

    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    @Setup
    public void setup() {
        data.put(Integer.valueOf(1), Integer.valueOf(0));
    }

    @Benchmark
    @Group("mixed")
    @GroupThreads(7)
    public int read() {
        readLock.lock();
        try {
            return data.get(Integer.valueOf(1)).intValue();
        } finally {
            readLock.unlock();
        }
    }

    @Benchmark
    @Group("mixed")
    @GroupThreads(1)
    public void write() {
        writeLock.lock();
        try {
            int current = data.get(Integer.valueOf(1)).intValue();
            data.put(Integer.valueOf(1), Integer.valueOf(current + 1));
        } finally {
            writeLock.unlock();
        }
    }
}
```

How to read the example:

- Seven threads invoke the `read` benchmark and one thread invokes the `write` benchmark in group `mixed`.
- Readers hold the read lock concurrently so they can execute in parallel.
- The writer acquires the write lock, excluding other readers and writers inside the critical section.
- `HashMap` is accessed strictly inside the corresponding lock.
- The read result is returned for JMH to consume, preventing the read from being optimized into work with no observable result.

The seven-readers-to-one-writer ratio is the configured thread ratio, **not a guarantee that exactly 87.5% of completed operations are reads**. The completion rate of each method depends on wait time and execution time. Record the thread group configuration alongside benchmark results so readers understand the measured workload.

### 6.1. Comparing Against synchronized and ReentrantLock

Create equivalent benchmark variants, changing only the synchronization mechanism:

- `synchronized`: same map and same critical section; both readers and writers enter the same monitor.
- `ReentrantLock`: same map; both readers and writers acquire the same exclusive lock.
- `ReentrantReadWriteLock`: readers acquire the read lock, writers acquire the write lock.

Do not change data size, read/write logic, thread counts, warmup, forks, or benchmark mode across variants. Label results by implementation and workload to avoid confusion.

To evaluate fairness, compare `new ReentrantReadWriteLock(false)` and `new ReentrantReadWriteLock(true)` using the same thread group configuration.

### 6.2. Vary the Workload Instead of Only Changing the Lock

Run multiple distinct configurations:

| Configuration | Readers | Writers | Goal |
| --- | ---: | ---: | --- |
| Read-heavy | 15 | 1 | Test scalability when reads dominate |
| Mixed | 7 | 1 | Observe a mixed read/write group |
| Balanced | 4 | 4 | Measure two-sided contention |
| Write-heavy | 1 | 7 | Determine overhead when the write lock is used frequently |

These are thread ratios, not operation ratios. You can vary thread counts, critical section length, and read/write work volume to create more realistic workloads.

## 7. Measure Throughput and Latency Together

High throughput indicates the system completes more operations per unit of time. However, it does not fully tell how long an individual request has to wait.

Measure at least:

- **Throughput:** number of operations completed per second or per time unit.
- **Average latency:** mean time per operation; easily masked by outliers.
- **Percentile latency:** p50, p95, p99, or SLA-relevant percentiles.
- **Writer wait time:** time a writer waits to acquire the write lock.
- **Reader wait time:** time a reader waits for the read lock, especially when writers contend.
- **Hold time:** duration holding the read/write lock.
- **CPU utilization:** CPU usage and whether contention causes threads to spin/wait.
- **Allocation and GC:** whether the benchmark creates unnecessary objects or causes memory pressure.

In JMH, run throughput mode and sample-time mode as separate benchmark runs to understand both operation counts and time distributions. For production latency, use appropriate telemetry or profilers and measure at the right request boundaries; measurement overhead must also be accounted for.

### 7.1. Why Does p99 Matter?

Suppose two options yield these results:

| Metric | Exclusive lock | ReadWriteLock |
| --- | ---: | ---: |
| Throughput | 100,000 op/s | 125,000 op/s |
| p50 | 20 µs | 18 µs |
| p99 | 2 ms | 15 ms |

The numbers above only illustrate how to interpret results, not actual benchmark measurements. `ReadWriteLock` has higher throughput but significantly worse p99. If the application has strict deadlines, this trade-off may be unacceptable.

A benchmark reporting only throughput can hide writer starvation or elevated tail latency.

### 7.2. Measure Readers and Writers Separately

Aggregated results can hide the fact that writers wait for a long time while readers still achieve good throughput. If business logic has important periodic updates, record writer latency separately.

Similarly, when the write lock appears frequently, reader latency can rise despite a large number of readers. Inspect the wait-time distribution of both groups.

## 8. Long vs. Short Critical Sections Change Results

`ReadWriteLock` has a chance to shine when multiple readers have enough work to run in parallel. However, the longer the critical section, the longer writers may have to wait for readers to complete.

Examine at least two cases:

1. **Short critical section:** reading a field or looking up an entry. Acquire/release overhead may account for most of the cost.
2. **Long critical section:** traversing a structure or computing over a protected snapshot. Allowing multiple readers simultaneously may show clearer benefits, though writer latency also increases.

Do not arbitrarily add `Thread.sleep()` inside a critical section to simulate workload. Sleep alters thread scheduling in a way unrepresentative of CPU cost and can exaggerate lock hold times. If the application genuinely has I/O waiting work, measure that exact scenario at integration level and consider moving I/O outside the lock region.

### 8.1. Do Not Hold a Lock While Calling External Services

Risky pattern:

```java
readLock.lock();
try {
    return remoteService.fetchData();
} finally {
    readLock.unlock();
}
```

If the network call is slow, the reader holds the read lock for a long time. Writers may have to wait for all external calls to finish. Multiple readers waiting on I/O together also do not allow a writer to make progress.

An often better design is:

1. Acquire the lock to read or copy the needed data.
2. Release the lock.
3. Perform external I/O.
4. If state must be updated, acquire the write lock and re-check data/predicates before writing.

Hold locks strictly around the portion accessing state that actually needs protection.

## 9. Fair and Non-Fair: Measure Starvation Risk Too

With `ReentrantReadWriteLock`, the constructor lets you choose fairness:

```java
ReadWriteLock nonFair =
        new ReentrantReadWriteLock(false);

ReadWriteLock fair =
        new ReentrantReadWriteLock(true);
```

In non-fair mode, throughput is usually higher because the lock scheduler can grant the lock to new threads without strictly following arrival order. In return, some readers or writers can be delayed very long under contention.

Fair mode attempts to process closer to FIFO waiting order. It can reduce the risk of a group of threads starving, but reduces the opportunity to batch new readers into the same round and typically lowers throughput.

Fairness does not guarantee deadlines and does not eliminate all causes of starvation from the scheduler or operating system. In particular, non-blocking `tryLock()` can acquire the lock immediately when available, even when fair mode has waiting threads.

## 10. Mistakes That Invalidate Lock Benchmarks

| Mistake | Why Results Are Skewed | Fix |
| --- | --- | --- |
| Running only once | JIT, GC, and machine state can make results fluctuate | Use warmup, multiple measurements, and forks |
| Measuring with a simple `nanoTime()` loop | Easily affected by dead-code elimination, warmup, and scheduling | Use JMH or a controlled harness |
| Printing logs inside the critical section | I/O dwarfs lock cost | Remove logging from measured regions |
| Using different workloads across locks | No longer comparing the same semantics | Keep data and logic identical |
| Measuring with only one thread | Does not show parallel read benefits or contention | Scale threads per realistic scenarios |
| Measuring only a single read/write ratio | Conclusions depend on a single workload | Test multiple ratios and access distributions |
| Reporting only throughput | Ignores writer latency and tail latency | Measure latency by group and percentiles |
| Using unprotected data in one variant | Benchmark is no longer equivalent in correctness | Protect every access under the same invariant |
| Creating random objects on every operation | Allocation/GC can dominate results | Separate data creation cost from lock cost unless part of workload |
| Using only empty critical sections | Measures mostly lock overhead, not real work | Measure both realistic operations and a simple micro-case |
| Using sleep to create long critical sections | Alters scheduling and wait behavior unlike CPU/I/O workloads | Use operations with representative cost |
| Looking only at averages | Slow requests are hidden | Inspect p95/p99 and writer wait time |

## 11. Repeatable Benchmarking Process

A practical workflow:

1. **Document the current workload:** read/write ratio, thread count, data size, critical section, and target latency.
2. **Choose a baseline:** usually start with `synchronized` or `ReentrantLock` if exclusive access is needed.
3. **Create the ReadWriteLock variant:** change only the locking mechanism, preserving semantics.
4. **Run a load matrix:** vary reader/writer ratios, thread counts, and critical section durations.
5. **Warmup and fork:** to reduce effects of prior JVM state.
6. **Collect metrics:** throughput, latency percentiles, reader/writer wait times, CPU, and GC.
7. **Repeat in an equivalent environment:** same JDK, JVM flags, CPU, container quotas, and data.
8. **Verify correctness:** confirm data results are accurate under concurrent reads and writes.
9. **Test in controlled staging/production:** verify the benchmark reflects real workloads.
10. **Document the decision:** state the workload, numbers, trade-offs, and conditions requiring re-evaluation.

### 11.1. Environment Configuration Must Be Recorded

A benchmark result without context is hard to reuse. Record at minimum:

- JDK version and relevant JVM flags.
- CPU, number of cores/processors visible to the JVM, and container CPU quota.
- Operating system, architecture, and runtime environment.
- JMH version and benchmark source revision.
- Number of forks, warmup iterations, and measurement iterations.
- Reader/writer counts, lock type, and fairness mode.
- Data size, read/write ratio, and load generation method.
- Metrics and units reported.

When upgrading the JDK or changing runtime environments, re-benchmark if lock performance is critical. Do not extrapolate numbers from one machine to every machine.

## 12. How to Decide Once You Have Data

You can use these guidelines to interpret results:

| Observed Result | Decision Direction |
| --- | --- |
| Exclusive lock is similarly fast with stable latency | Keep the simpler solution |
| `ReadWriteLock` increases throughput noticeably and reader/writer latency meets requirements | Justified to consider `ReadWriteLock` |
| `ReadWriteLock` increases throughput but writer p99 breaches SLA | Unacceptable if writer latency is mandatory; test fairness or change design |
| `ReadWriteLock` is slower across all realistic workloads | Do not use it on that code path |
| Fair mode reduces starvation with moderate throughput loss | Weigh against writer/reader progress requirements |
| `ConcurrentHashMap` performs better and operations are strictly per-key | Consider a concurrent collection instead of an external lock |
| Locks are held too long due to I/O or unrelated work | Shorten the critical section before switching lock types |

Do not set a fixed percentage threshold for deciding. The improvement should be large enough relative to benchmark variance and meaningful for SLAs, operational cost, and code complexity.

### 12.1. Interpretation Example

Suppose measurements on a realistic workload show:

- `ReentrantLock` achieves the best throughput with few threads.
- `ReentrantReadWriteLock` improves throughput in scenarios with many readers and few writers.
- As writers increase, write lock wait time rises sharply.
- Fair mode reduces the wait-time gap between readers and writers, though throughput drops.

A sound conclusion is not "`ReadWriteLock` is faster" or "`ReentrantLock` is faster." The conclusion must be tied to the workload: `ReadWriteLock` benefits read-heavy paths, whereas frequently updated paths may better suit an exclusive lock or a different data design.

Numbers must come from your own system's benchmarks. This example only illustrates the reasoning process, not pre-measured results.

## 13. Questions to Answer Before Choosing ReadWriteLock

- Do reads genuinely dominate in the production workload?
- Do multiple readers concurrently access the same state requiring locking?
- Are critical sections long enough for concurrent reading benefits to offset overhead?
- Does writer latency meet requirements when readers operate continuously?
- Can critical sections be shortened or I/O moved outside?
- Can immutable snapshots or a more suitable concurrent collection be used?
- Is fairness needed to reduce the risk of delayed writers?
- Did the benchmark measure p95/p99, wait time, and hold time?
- Do variants share identical semantics and have correctness verified?
- Are results reproducible on the target JDK and environment?

If these questions cannot be answered yet, there is insufficient evidence to replace an exclusive lock with `ReadWriteLock`.

## 14. Self-Check Exercises

1. Why is a 99% read ratio insufficient to conclude `ReadWriteLock` will be faster?
2. Distinguish wait time, hold time, and operation latency.
3. Why does a read lock still have overhead even though multiple readers are allowed to run concurrently?
4. While a writer holds the write lock, can new readers continue reading through the read lock?
5. Why can a short critical section make an exclusive lock faster than `ReadWriteLock`?
6. What issues might a benchmark that reports only throughput miss?
7. What problem does `ReentrantReadWriteLock`'s fair mode aim to solve, and what is its trade-off?
8. Does `tryLock()` always obey the waiting order of a fair lock?
9. Why should you not hold a read lock while calling a network service?
10. Which JVM benchmarking factors does JMH help control?
11. Why is an unlocked benchmark not a valid baseline if mutable data is shared?
12. When can `ConcurrentHashMap` be more appropriate than an external lock?
13. Does `ReadWriteLock` support safely upgrading directly from a read lock to a write lock?
14. What environment details should be recorded for reproducible benchmark results?

**Suggested Answers:**

1. Because it still depends on thread counts, critical section duration, read cost, contention, caching, and writer frequency.
2. Wait time is time spent waiting to acquire the lock; hold time is time holding the lock; operation latency is the total duration of the operation.
3. Readers still must participate in the acquire/release protocol and can contend on shared lock state.
4. No. The write lock excludes other readers and writers.
5. Because the overhead of managing read/write state can exceed the protected work.
6. Writer starvation, tail latency, reader latency, and per-group wait times.
7. Fair mode reduces the risk of a group of threads suffering prolonged delays under roughly FIFO policy, but usually lowers throughput and does not guarantee deadlines.
8. No. Non-blocking `tryLock()` can acquire the lock immediately if available.
9. Slow I/O prolongs lock hold times and blocks writers.
10. Warmup, measurement, forks, thread groups, and benchmark modes.
11. Because results no longer guarantee correctness when multiple threads modify data concurrently.
12. When operations are per-key map accesses/updates and do not require a broader invariant protected together.
13. No. Holding the read lock while waiting for the write lock can deadlock; release read, acquire write, and re-check state.
14. JDK/JVM, CPU and quota, OS, JMH version, forks/warmup/measurement, workload, lock mode, and metrics.

## 15. References

- [Java SE API — ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): contract for read lock and write lock.
- [Java SE API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): fairness, reentrancy, lock downgrading, and lock behavior.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): exclusive lock and fairness policies.
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent collection option for map operations.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmarking tool with warmup, forking, and measurement modes.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): synchronization rules and memory relationships.

**Key takeaway:** `ReadWriteLock` is only worth choosing when concurrent execution of multiple readers produces measurable gains on a realistic workload. Measure read/write ratio, thread counts, critical-section duration, throughput, reader/writer latency, and tail latency; compare against exclusive locks or concurrent collections with the same semantics. Fairness can reduce starvation risk at the cost of throughput. Benchmarks with warmup, forks, representative workloads, and correctness verification provide solid evidence for the decision.
