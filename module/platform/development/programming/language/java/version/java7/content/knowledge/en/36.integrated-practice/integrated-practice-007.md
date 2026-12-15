# Divide-and-Conquer Computing and Tuning Fork/Join Thresholds in Java

**Parent topic:** Integrated Practice  
**Lesson:** Divide-and-Conquer Computing and Tuning Fork/Join Thresholds  
**Environment:** Java 17+; `java.util.concurrent.ForkJoinPool`, `ForkJoinTask`, and `RecursiveTask` remain supported in modern Java.

When a CPU-bound computation can be split into **independent** parts, Fork/Join partitions data into small tasks, processes them across a worker pool, and combines the results. The real practice challenge is not just calling `fork()`/`join()`, but picking a sensible **splitting threshold**: splitting too little leaves insufficient parallelism; splitting too much makes task creation, scheduling, work stealing, and result combination overhead outweigh the gains.

This lesson builds a divide-and-conquer checksum over a `long[]` array, verifies equivalence against a sequential implementation, tests multiple threshold values, interprets logs/timings, and outlines how to tune for real workloads. The focus is on mechanisms still relevant in Java today.

## 1. Which Problems Fit Fork/Join?

A problem shaped as **divide → compute → combine** typically fits well when:

- Each data slice can be processed independently—for example, summing, counting, finding a maximum, region-based image transforms, array analysis, or tree processing.
- Results from two branches have a valid, well-defined combine operation, such as `sumLeft + sumRight` or `Math.max(left, right)`.
- Work per slice is substantial compared to task coordination overhead.
- Multiple physical CPU cores can actually execute concurrently and memory/cache bandwidth can sustain them.
- Tasks have no cyclic dependencies among one another and do not block for long on I/O.

Not every loop should be parallelized. A simple loop adding a few elements may run faster sequentially. If the job is **waiting on databases, networks, or files**, CPU-oriented Fork/Join is not the first choice; choose asynchronous APIs, bounded executors, or virtual threads depending on architecture and requirements. `ForkJoinPool.ManagedBlocker` exists for deliberate blocking inside Fork/Join, yet it does not turn I/O waits into multi-core compute efficiency.

## 2. How `ForkJoinPool` Works

`ForkJoinPool` implements **work stealing**: workers maintain task deques; each worker executes its own work while idle workers can steal eligible tasks from busy workers. This balances load when divide-and-conquer branches take uneven amounts of time.

Core classes and methods:

| API | Role |
|---|---|
| `RecursiveTask<V>` | Task returning a value of type `V`; override `compute()` to implement logic. |
| `RecursiveAction` | Task returning no result; also overrides `compute()`. |
| `ForkJoinPool` | Pool executing `ForkJoinTask` instances, supporting work stealing and `invoke`/`submit`. |
| `ForkJoinPool.invoke(task)` | Submits the root task, awaits completion, and returns the result; task failures propagate to caller. |
| `fork()` | Marks a task for potential asynchronous execution in the pool; does not spawn a new Java thread per task. |
| `compute()` | Executes task logic directly on the current thread via a direct call. |
| `join()` | Awaits a forked task's result and returns it; may assist by executing work to make progress. |
| `getParallelism()` | Target parallelism configured for the pool; not proof that all workers are constantly busy. |
| `shutdown()`, `awaitTermination(...)` | Manages custom pool lifecycle and awaits worker termination. |

In Java 17 programs, clean up custom `ForkJoinPool` instances with `shutdown()`/`awaitTermination(...)`; do not use `try (pool)` in code compiled with `--release 17`, since `ExecutorService.close()` arrived in Java 19. `ForkJoinPool.commonPool()` is a shared pool managed by the JVM; **never shut down the common pool** from a library or individual task.

### How to split and combine a data range

```text
Task [0, n)
     |
     +-- size <= threshold ? -- yes --> process current slice sequentially
     |
     no
     |
     +-- fork [0, mid) ------------+
     |                              |
     +-- compute [mid, n)           |
     |                              |
     +-- join left branch result <--+
     |
     +-- combine(left, right)
```

The pattern **fork one branch, compute the other directly, then join** keeps the current thread doing useful work while giving other workers a chance to steal the forked branch. Avoid forking both branches immediately and waiting on one, which adds unnecessary overhead. Once a task is forked, ensure it is properly awaited/combined rather than discarding its result.

**Split only when slice size exceeds the threshold**. With half-open intervals `[from, to)`, a safe midpoint is `from + (to - from) / 2`. The two subranges `[from, mid)` and `[mid, to)` neither overlap nor skip elements. `threshold > 0` is required so recursion is guaranteed to terminate.

## 3. Meaning of the Threshold

Suppose the dataset has `n` elements and each leaf task processes at most `T` elements:

- **Very small `T`:** many leaf tasks, task objects, and `fork/join` operations; workers have plenty to steal, yet coordination overhead can dominate.
- **Balanced `T`:** slightly more tasks than parallelism to distribute work, while each task performs enough CPU work to amortize overhead.
- **Very large `T`:** few tasks, possibly fewer than worker count; some workers finish everything while others find nothing to steal.
- **`T >= n`:** the root task processes the whole range inside `compute()` without calling `fork()`; if invoked via `pool.invoke()`, root task submission overhead still applies.

Total computation complexity typically remains **O(n)** for O(1) per-element work, while coordination overhead scales with branch count. Balanced tree depth is roughly **O(log(n/T))**. For an array of `n = 262144` (2^18), halved evenly with power-of-two thresholds:

| Threshold T | Leaf tasks | Total `RecursiveTask` nodes in full tree | Interpretation |
|---:|---:|---:|---|
| 256 | 1024 | 2047 | High granularity, heavy management overhead |
| 1024 | 256 | 511 | Plenty of branches available for stealing |
| 4096 | 64 | 127 | Lower overhead |
| 16384 | 16 | 31 | Small branch count, possibly enough for a few workers |
| 262144 | 1 | 1 | No splitting; single task |

These are **exact tree counts for this example** because both array size and thresholds are powers of two. For arbitrary `n` and `T`, the tree may not balance evenly by element count; do not hardcode this table as a universal formula for all workloads.

There is no "standard" threshold guaranteed by Java. A task doing 1024 simple additions differs completely from one decoding 1024 CPU-heavy records. **Threshold is an application performance decision**, measured against real work units and typical data sizes.

## 4. Complete Java 17+ Example: Divide-and-Conquer Checksum

### Program Goal

We generate **262,144 `long` values with a deterministic seed**, apply a pure compute function `work(long)` to each element, and sum all results into a `long` checksum. `work` intentionally performs multiple bitwise and multiplication operations to create meaningful CPU work.

The exact same array is computed using:

1. `sequential(long[])` to establish a reference result.
2. `RecursiveTask<Long>` on a `ForkJoinPool` with fixed parallelism for a run.
3. Five thresholds: `256`, `1024`, `4096`, `16384`, `262144`.

Each threshold runs **two warmup iterations** and **five measured iterations**, taking the median of five `System.nanoTime()` durations. Every run must produce the **exact reference checksum**, throwing `AssertionError` on mismatch. Measured timings here are **exploratory observations**, not rigorous scientific benchmarks; Section 8 explains proper benchmarking.

We use `long` and `long` addition rather than `double` because `long` addition has deterministic overflow modulo 2^64; the sum is independent of branch combination order under Java integer semantics. With `double`, addition is **not strictly associative** due to rounding; combining in different orders can produce different results even without races.

Create UTF-8 file **`ForkJoinThresholdDemo.java`**:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;

public final class ForkJoinThresholdDemo {
    private static final int SIZE = 1 << 18;
    private static final int[] THRESHOLDS = {256, 1024, 4096, 16384, SIZE};
    private static volatile long resultSink;

    private static long work(long value) {
        long x = value;
        for (int i = 0; i < 12; i++) {
            x ^= x >>> 30;
            x *= 0xbf58476d1ce4e5b9L;
            x ^= x >>> 27;
            x *= 0x94d049bb133111ebL;
            x ^= x >>> 31;
        }
        return x;
    }

    private static long sequential(long[] values) {
        long sum = 0;
        for (long value : values) {
            sum += work(value);
        }
        return sum;
    }

    private static final class SumTask extends RecursiveTask<Long> {
        private final long[] values;
        private final int from;
        private final int to;
        private final int threshold;

        private SumTask(long[] values, int from, int to, int threshold) {
            this.values = values;
            this.from = from;
            this.to = to;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int size = to - from;
            if (size <= threshold) {
                long sum = 0;
                for (int i = from; i < to; i++) {
                    sum += work(values[i]);
                }
                return sum;
            }

            int mid = from + size / 2;
            SumTask left = new SumTask(values, from, mid, threshold);
            SumTask right = new SumTask(values, mid, to, threshold);
            left.fork();
            long rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    private static long parallel(ForkJoinPool pool, long[] values, int threshold) {
        if (threshold <= 0) throw new IllegalArgumentException("threshold");
        return pool.invoke(new SumTask(values, 0, values.length, threshold));
    }

    private static double medianMillis(
            ForkJoinPool pool, long[] values, int threshold, long expected) {
        for (int i = 0; i < 2; i++) {
            if (parallel(pool, values, threshold) != expected) {
                throw new AssertionError("Warmup mismatch for " + threshold);
            }
        }

        long[] nanos = new long[5];
        for (int i = 0; i < nanos.length; i++) {
            long start = System.nanoTime();
            long actual = parallel(pool, values, threshold);
            nanos[i] = System.nanoTime() - start;
            if (actual != expected) {
                throw new AssertionError("Result mismatch for " + threshold);
            }
            resultSink = actual;
        }
        Arrays.sort(nanos);
        return nanos[nanos.length / 2] / 1_000_000.0;
    }

    public static void main(String[] args) throws InterruptedException {
        long[] values = new long[SIZE];
        long state = 0x1234abcd5678ef90L;
        for (int i = 0; i < values.length; i++) {
            state ^= state >>> 12;
            state ^= state << 25;
            state ^= state >>> 27;
            values[i] = state * 0x2545f4914f6cdd1dL;
        }

        long expected = sequential(values);
        int workers = Math.max(1,
                Math.min(4, Runtime.getRuntime().availableProcessors()));
        System.out.println("LENGTH=" + values.length);
        System.out.println("EXPECTED_CHECKSUM=" + expected);
        System.out.println("POOL_PARALLELISM=" + workers);

        ForkJoinPool pool = new ForkJoinPool(workers);
        try {
            for (int threshold : THRESHOLDS) {
                double ms = medianMillis(pool, values, threshold, expected);
                System.out.printf(Locale.ROOT,
                        "THRESHOLD=%d MEDIAN_MS=%.3f MATCH=true%n",
                        threshold, ms);
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Pool did not terminate");
            }
        }
        System.out.println("ALL_MATCH=true");
    }
}
```

Compile and run from the file's directory with **JDK 17 or later**:

```bash
javac --release 17 -encoding UTF-8 ForkJoinThresholdDemo.java
java ForkJoinThresholdDemo
```

**Deterministic** portions of stdout from the example data:

```text
LENGTH=262144
EXPECTED_CHECKSUM=-4389990420511303985
POOL_PARALLELISM=<depends on CPUs visible to JVM, capped at 4>
THRESHOLD=256 MEDIAN_MS=<varies> MATCH=true
THRESHOLD=1024 MEDIAN_MS=<varies> MATCH=true
THRESHOLD=4096 MEDIAN_MS=<varies> MATCH=true
THRESHOLD=16384 MEDIAN_MS=<varies> MATCH=true
THRESHOLD=262144 MEDIAN_MS=<varies> MATCH=true
ALL_MATCH=true
```

Items in `<...>` are **descriptions of variable fields**, not literal strings printed by the program. The program actually prints the worker count and measured milliseconds (formatted to three decimal places under `Locale.ROOT`). On one test environment with 4 workers, a run recorded **approximately** 0.824 ms (256), 0.757 ms (1024), 0.742 ms (4096), 0.763 ms (16384), and 2.938 ms (262144); these are **not guaranteed speeds** and hold no value for selecting thresholds on another machine.

**Interpreting the results:**

- `EXPECTED_CHECKSUM` is negative because `long` arithmetic wraps deterministically in Java. A negative value is **not a bug**; it is the reference checksum computed from the fixed seed data.
- Every `MATCH=true` line proves the parallel version matches sequential calculation on **this dataset**; it does not prove optimal speed.
- `THRESHOLD=262144` does not split tasks, yet still runs through `pool.invoke`; it serves as a **single-task baseline**, not a pure measurement of the `sequential` loop.
- `POOL_PARALLELISM` is the target worker count of our custom pool, capped at 4 so the experiment does not monopolize CPUs. If the JVM sees only 1 CPU, parallelism is 1 and **multi-core speedup cannot be expected**.
- Child tasks only **read** the shared array; each computes a local `sum` and returns it; the caller combines via `join()`. There is no shared mutable accumulator written concurrently, so no `synchronized` is needed inside the loop.
- `resultSink` is updated outside the timed window after each iteration so results have an observable consumer. This is not a replacement for full benchmark dead-code elimination defenses; the checksum comparison remains the main verification.

## 5. Why Is `fork()`/`compute()`/`join()` Placed This Way?

The core lines in `SumTask.compute()`:

```java
SumTask left = new SumTask(values, from, mid, threshold);
SumTask right = new SumTask(values, mid, to, threshold);
left.fork();                      // May run on another worker
long rightResult = right.compute(); // Current thread keeps working
return left.join() + rightResult; // Merge after left completes
```

This is an **excerpt inside `compute()`**, not a standalone compilable program.

The key is **not** calling `left.join()` right after `left.fork()` before processing `right`. Waiting too early prevents the current thread from doing available work directly, hurting distribution. Ordering fork-one, compute-the-other, then join suits divide-and-conquer problems with a clean dependency DAG.

For balanced branches with uneven work, work stealing helps idle workers pull tasks from the pool; it **does not guarantee** perfect distribution or 100% core utilization. If one branch depends on the result of another, they cannot simply run independently; design the proper dependency graph first.

Runtime exceptions from a branch propagate when `join()`/`invoke()` completes abnormally. Never swallow exceptions and emit wrong results; enforce proper error propagation/cancellation at the caller. `ForkJoinTask.cancel(true)` also does not guarantee interrupting an actively running task the way many expect with ordinary threads; long-running tasks need **cooperative cancellation** if required by the application.

## 6. Correctness Rules When Splitting and Combining Results

**Interval boundaries:** Use `[from, to)` so the element at index `to` is excluded. Two subtasks cover the parent range exactly without overlap or gaps. Falling back to sequential execution when `size <= threshold` and computing `mid = from + size / 2` guarantees strictly smaller subranges whenever `size > threshold > 0`.

**Immutable data during execution:** Tasks only read `values[]`. If another thread modifies the array while tasks compute, a data race occurs and results become unstable. For correct parallel computation, ensure input data is not concurrently mutated or protect it with proper structures/synchronization.

**Pure leaves or disjoint ownership:** `work(long)` in the example reads/writes no shared mutable state. For tasks writing into a destination array, each task must own a **non-overlapping** slice; any shared state requires proper synchronization, avoiding lock contention on hot paths.

**Valid combine operation:** `long` integer addition is deterministic modulo 2^64, so combining branches in any order yields identical bits. With floating-point numbers, `(a+b)+c` can differ from `a+(b+c)` due to rounding; strings require order preservation; side-effecting operations can break when reordered. Never excuse "slightly different numbers in parallel" when business contracts require bit-exact output.

**Edge cases:** An empty array sums to 0 in this implementation; non-positive thresholds are rejected via `IllegalArgumentException`; very large arrays require validating size/index/memory bounds at the caller. Halving keeps stack depth logarithmic in the example; avoid heavily skewed splits that create uncontrolled recursion depth.

**Overflow:** `long` operations in `work` and the checksum can wrap. This checksum problem deliberately uses bit-level wrap semantics; if summing **currency amounts, critical counts, or non-overflowing data**, use checks like `Math.addExact` or appropriate numeric types instead of silently accepting wraparound.

## 7. Choosing Thresholds from Evidence Instead of Guessing

Before tuning, define the **goal**: single-request latency, throughput under concurrent requests, average CPU usage, or tail latency. A threshold optimal for single-task latency can degrade overall system performance when dozens of requests compete for CPU.

A practical workflow:

1. **Build a correct sequential version.** Test small/edge inputs, empty arrays, single elements, non-power-of-two lengths, and large inputs.
2. **Write correct divide-and-conquer.** Verify `[from, mid)` and `[mid, to)` cover the parent completely, with no write races and a valid combine operation.
3. **Pick exponential threshold candidates.** E.g., `256 → 1024 → 4096 → 16384`, plus `>= n` to compare against a single task. These are **experimental candidates**, not universal magic numbers.
4. **Keep worker count and data fixed** across trials, accounting for `Runtime.availableProcessors()` and container CPU limits. Never crank pools to hundreds of workers merely because a tree spawns thousands of tasks.
5. **Warm up, then measure repeatedly.** Account for JIT compilation, garbage collection, frequency scaling, OS scheduler, CPU thermals, and run ordering. Rotate/randomize threshold order in controlled benchmarks to avoid order bias.
6. **Keep results alive and verify correctness.** Verify checksums during and after measurements; prevent the JIT from eliminating dead code whose result is unused.
7. **Compare against real sequential loops.** For very small workloads, the fastest choice may be **not creating any `ForkJoinTask`**. Measure direct sequential loops too to quantify single-task submission overhead.
8. **Pick the threshold holistically.** When differences fall inside measurement noise, pick the simpler configuration with lower overhead and predictable behavior. Then measure on real production payloads, not just demo arrays.

### Qualitative Cost Heuristic

A qualitative way to frame the trade-off:

```text
Total time ≈ useful work / effective parallelism
           + task splitting, fork/join, and steal overhead
           + memory/cache access and coordination cost
           + JIT/GC/scheduler effects
```

This is only an **explanatory model**, not a precise predictive formula: parallel scaling is bounded by non-parallelizable sections, memory bandwidth, and load balance. Adjusting `T` shifts management overhead against load-distribution granularity; it cannot exceed the machine's CPU/memory limits.

## 8. Rigorous Performance Measurement with JMH

Timing with `System.nanoTime()` like in the demo suffices to **observe learning trends**, not to publish optimal production thresholds. For serious benchmarking, use OpenJDK's **JMH (Java Microbenchmark Harness)**, an actively maintained tool managing warmup, measurements, JVM forks, and compiler optimizations.

Benchmark setup:

- Generate inputs **outside the measurement region**, controlling seeds, sizes, and memory state.
- Use `@Param` for thresholds and input sizes, plus worker counts if relevant; hold other variables constant.
- Return the checksum or consume it properly with `Blackhole`; never let code be eliminated due to unused outputs.
- Use warmups, multiple measurement iterations, and multiple forks; inspect GC allocations and variance (percentiles/deviation), not a single median.
- Compare against both `sequential` and an unsplit `ForkJoinPool` task to isolate parallel speedup from coordination overhead.
- Run under representative load on the target JDK/CPU/container limits; do not treat dev-laptop timings as Java guarantees.
- If multiple requests arrive concurrently, measure **overall system throughput and latency**; excessive parallel splitting on a shared pool can worsen tail latency.

No JMH dependency is needed to **run the standalone Java program** in Section 4. JMH is a separate harness for serious benchmarking; do not drop `@Benchmark` annotations into a dependency-free file expecting plain `javac` to compile it.

## 9. Shared Pool, Dedicated Thread Pools, and Lifecycle

`ForkJoinPool.commonPool()` fits many shared-resource situations, while this practice program uses `new ForkJoinPool(workers)` to control target parallelism and avoid interference from unrelated tasks on the common pool.

**Dedicated pools** carry worker-creation and lifecycle costs, so real applications usually create a long-lived pool and **reuse** it across tasks instead of creating one per small computation. Never create a dedicated pool per request; doing so can explode worker counts under load.

In Java 17+, the `try/finally` pattern with `shutdown()` and `awaitTermination(...)` remains valid. On newer Java with `ExecutorService.close()`, you still must pick the right shutdown point, and this lesson keeps source compatible with `--release 17`.

Never call `commonPool().shutdown()` to "clean up" when a shared library finishes. Other parts of the application may rely on it. When combining parallel streams or async common-pool tasks, account for resource contention against active Fork/Join workloads.

### Blocking and task structure

- Ideal Fork/Join tasks are **CPU-bound**, without long lock, network, or disk waits.
- If blocking is unavoidable, redesign the flow or evaluate `ForkJoinPool.ManagedBlocker` where appropriate; never assume the pool automatically compensates infinitely for uncontrolled I/O blocking.
- Never hold `synchronized` across `join()` in a way that creates cyclic dependencies; `ForkJoinTask` requires an **acyclic** dependency graph to avoid deadlocks.
- `join()` awaits completion; it is not a timed API. If business rules need timeouts or cancellation, use higher-level coordination and cancellation contracts.

## 10. Common Practice Mistakes

| Mistake | Consequence and fix |
|---|---|
| `threshold = 0` or negative | Can cause infinite recursive splitting in some implementations; validate `threshold > 0`. |
| Wrong `mid`, overlapping ranges | Elements computed twice or skipped; use `[from, to)` and safe midpoint math. |
| Forking both branches and immediately joining each | Unnecessary overhead, current worker does less directly; fork one, compute one, join. |
| Joining before computing the remaining branch | Reduces effective parallelism. |
| Threshold too small | Too many objects/tasks; scheduling/GC overhead outweighs gains. |
| Threshold too large | Too few tasks to distribute across workers. |
| Sharing a mutable `sum` variable across tasks | Data race, wrong results; accumulate locally and combine. |
| Assuming `double` stays bit-identical across combine trees | False due to floating-point rounding; choose suitable numeric contracts. |
| Creating a pool per item/request | Worker explosion and pool creation cost; use properly scoped long-lived pools. |
| Calling `shutdown` on the shared common pool | Breaks unrelated components; close only pools you own. |
| Drawing conclusions from a single `nanoTime()` run | Skewed by JIT/GC/OS/scheduling noise; benchmark multiple iterations/forks with JMH. |
| Timing without verifying output | Might look "fast" because work was skipped or optimized away. |
| Setting parallelism far above available CPUs without reason | Can increase context switching, contention, and cache misses. |
| Assuming work stealing guarantees speedup | Helps load balance, yet cannot overcome tiny tasks, severe skew, or bandwidth limits. |

## 11. Additional Tests for Your Algorithm

Beyond the main demo, add tests with clear expectations in your project:

| Case | Expected check |
|---|---|
| Empty array, positive threshold | Sum is 0; terminates without infinite forking. |
| Single-element array | Returns exact `work(value)`. |
| Odd `n`, e.g., 7, threshold 2 | Matches sequential; no missed/duplicated midpoint element. |
| Threshold greater than `n` | Single leaf task handles whole range, returns exact checksum. |
| Threshold zero or negative | `IllegalArgumentException`. |
| Array containing `Long.MAX_VALUE`/`Long.MIN_VALUE` causing overflow | Matches `long` contract; never accidentally switches to `double`. |
| Repeated runs on same input | Checksum stays identical regardless of scheduling order. |
| Parallelism 1 and multi-worker | Both stay correct; timings may differ. |
| Leaf task throws a runtime exception | Caller observes the error; no fake checksum returned. |
| Concurrently mutated input | Design/synchronization must eliminate data races rather than asserting checksums over races. |

To test unbalanced workloads, vary per-element CPU work **deterministically**, then compare results against sequential execution. The goal is observing task distribution and work stealing in action; never use sleep to simulate CPU-bound work.

## 12. Key Concepts to Remember

- **Correct divide-and-conquer** starts with disjoint range splits and a valid combine operation.
- **Fork/Join** executes many tasks on bounded workers via work stealing; a task is not a thread.
- **Threshold** balances **enough tasks for parallelism** against **low enough coordination overhead**. There is no single optimal threshold for all problems.
- **Correctness** must be verified independently of speed; e.g., use a stable `long` checksum to catch skipped or duplicated items.
- **Timings** in small loops are only hints; choose production configurations with JMH and representative load tests.
- **Pool lifecycle** and CPU-bound vs. blocking choices must be designed deliberately in real applications.

**Current documentation:** [ForkJoinPool — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html), [ForkJoinTask — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinTask.html), [RecursiveTask — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RecursiveTask.html), [Oracle Java Concurrency](https://docs.oracle.com/en/java/javase/25/core/concurrency.html), [OpenJDK JMH](https://github.com/openjdk/jmh). These APIs and principles remain applicable; the example compiles directly on Java 17 without legacy APIs or techniques.
