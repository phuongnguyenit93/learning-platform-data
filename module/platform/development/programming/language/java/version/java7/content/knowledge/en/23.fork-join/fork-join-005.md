# Choosing Fork/Join Splitting Thresholds Based on Real Cost

> **Lesson Goal:** Choose and verify the `threshold` (or *cutoff/grain size*) so you know when `RecursiveTask.compute()` should **stop splitting** and execute work sequentially. A good threshold is not a preset number mandated by Java: it depends on the real cost of each data unit, task creation and coordination overhead, parallelizability, load skew, memory locality, and the runtime environment. This lesson belongs to **Fork/Join** in Java 7; the APIs `ForkJoinPool`, `ForkJoinTask`, `RecursiveTask`, and `RecursiveAction` still apply in Java 17+. Illustrative code uses JDK 17 with compile/run commands and deterministic outputs where appropriate; any timing measurements are observations in a single environment, not universal optimal thresholds.

## 1. What Does Threshold Control?

Fork/Join executes a large piece of work by **splitting into subtasks**, letting workers process them concurrently, and **combining results**. A familiar structure:

```text
Work [lo, hi)
       |
       | size > threshold?
       |        \
       |         yes -> split [lo,mid) + [mid,hi)
       |                    /              \
       |               left task        right task
       |                    \              /
       |                     combine results
       |
       no
       |
       v
  process sequentially in a leaf task
```

A small `threshold` produces **many leaf tasks** and **many splits/forks/joins**. A large `threshold` produces **fewer tasks**, which may not provide enough parallel work to keep workers busy.

Example with a 16,384-element array and uniform midpoint splitting:

| Threshold in Elements | Leaf Tasks | Splits | Max Split Depth |
| ---: | ---: | ---: | ---: |
| 1 | 16,384 | 16,383 | 14 |
| 64 | 256 | 255 | 8 |
| 1,024 | 16 | 15 | 4 |
| 16,384 | 1 | 0 | 0 |

These numbers are exact for **that binary-split algorithm and dataset**, not a general property of all ForkJoinTasks. An unevenly split problem or different stopping condition will yield different task counts.

### 1.1. Leaf Work and Task Overhead

Let:

- `N`: total data units or work units.
- `T`: threshold, maximum work units a leaf processes sequentially.
- `L`: number of leaf tasks (approximately `N/T` if work is uniformly distributed).
- `P`: number of workers eligible to do CPU work (not necessarily equal to all physical cores).
- `c`: cost of processing one work unit in a leaf (in time units, possibly data-dependent).
- `h`: average overhead for splitting, task allocation, queuing, forking, stealing, joining, and scheduling.
- `m`: memory/cache/GC/merge cost, which can vary with workload and parallelism.

An **intuitive model**, not an exact law:

\[
\text{time} \approx \frac{\text{useful work}}{\text{effective parallelism}}+
   \text{task overhead}+\text{memory/merge costs}+\text{load imbalance}.
\]

Lowering `T` can increase parallelism yet also increases task count and overhead. Raising `T` saves overhead yet may leave workers waiting on large leaves. Good performance is a **sweet spot**, often shifting with input size and data characteristics.

### 1.2. Choosing Threshold by **Cost** Instead of Length Alone

Two data slices of 1,000 elements each can differ dramatically:
- One slice simply sums 1,000 integers.
- Another slice runs decoding, JSON parsing, or repeated state checks on every element.
- One branch hits CPU cache; another touches scattered RAM.
- One branch contains "heavy" elements requiring many computation loops.

For uniform workloads, `hi-lo` is a useful proxy. For skewed workloads, estimate **work units** using weights/cost estimators or design cost-based splitting rather than element counts. `Threshold=4096` says nothing on its own about microseconds if elements do not have equal cost.

## 2. Why Do Too Many Tasks Slow Execution Down?

`ForkJoinPool` uses worker threads and work-stealing queues to distribute `ForkJoinTask`s. Creating, queuing, and completing each task is not free:

1. Allocating the task object and storing `lo`/`hi` fields.
2. Pushing a task onto the queue via `fork()`.
3. Another worker potentially finding and "stealing" the task; coordination has cost.
4. After execution, the caller or worker must `join()` and combine results.
5. Task objects put pressure on the allocator and Garbage Collector.
6. Tiny leaves can lose cache locality or contend on cache lines.
7. Instrumentation/atomic counters placed in every leaf can raise contention and skew benchmark results.

Suppose a leaf adds 4 elements in a few nanoseconds while incurring significant task coordination overhead; creating tens of thousands of such tasks is rarely beneficial. Conversely, if a leaf runs thousands of complex CPU operations, fork/join overhead becomes a smaller fraction.

There is no fixed overhead constant `h`: it varies by JDK/JIT, CPU, queue contention, thread load, memory topology, GC, and computation length. **Measure on the real workload** rather than taking a "task cost" from an article and assuming it holds on every machine.

### 2.1. Qualitative Guidelines

- **Leaf too small** → high total overhead/GC/stealing, many tasks, runtime can be worse than sequential.
- **Leaf moderate** → enough work inside each task to amortize overhead, while still enough leaves for work stealing.
- **Leaf too large** → fewer tasks than workers, idle workers, high load imbalance.
- **N too small** → generally do not fork in parallel, even if `P` is large.
- **N very large but memory-bandwidth-bound** → adding tasks/threads may not speed things up.
- **Uneven real work cost** → element-count-only threshold easily creates "stragglers" that stretch tail latency.

## 3. Current `RecursiveTask` Pattern and fork/compute/join Order

A widely used pattern:

```java
@Override
protected Long compute() {
    int length = hi - lo;
    if (length <= threshold) {
        return computeSequentially(lo, hi);
    }
    int mid = lo + length / 2;
    Task left = new Task(lo, mid, threshold);
    Task right = new Task(mid, hi, threshold);
    left.fork();
    long rightResult = right.compute();
    return rightResult + left.join();
}
```

This is an **illustrative snippet**, where `Task`, `lo`, `hi`, `threshold`, and `computeSequentially` are defined by the specific problem; it is not a complete Java file. This order:
- `fork`s **one** half so another worker has a chance to take work.
- Processes the other half directly via `compute()` on the current worker.
- `join`s the forked half when the result is needed.

This is usually better than forking **both** halves and joining both, because it can reduce queuing overhead and keep the current worker from sitting idle while ready work exists.

### 3.1. Always Guarantee the Algorithm Progresses to a Leaf

- `threshold` must be positive, or the base case must guarantee `hi-lo<=1`.
- For an empty range `[lo,lo)`, return the empty result and **do not split further**.
- Use `int mid = lo + (hi-lo)/2` to avoid overflow from `(lo+hi)/2`.
- Child ranges should be `[lo,mid)` and `[mid,hi)`: no overlap, no gaps.
- Avoid infinite recursion where one child has size 0 and the parent branch does not shrink.
- Never split just for "more parallelism" when subproblems are not independent or have dangerous shared mutable state.

### 3.2. `RecursiveTask` or `RecursiveAction`?

`RecursiveTask<V>` returns a result that can be joined/merged (e.g., sum). `RecursiveAction` fits tasks with no return value (e.g., transforming an *independent* array region), though side effects must still be thread-safe. Both follow the same real-work cutoff principles rather than being completely different algorithms.

`ForkJoinPool.commonPool()` is a shared pool that can be loaded by other workloads. When measuring thresholds, using a **dedicated ForkJoinPool** with a deterministic worker count reduces noise. Do not call `shutdown()` on the common pool as though the application owned it; if you create a custom pool, manage its lifecycle explicitly.

## 4. Program 1 — Directly Observing Task Counts Produced by Threshold

This program uses `RecursiveTask<Shape>` to count leaves, splits, max depth, and largest leaf. **Instrumentation in the result** is for observing tree structure, **not for timing benchmark code**.

Save as `ThresholdTreeShapeDemo.java`:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ThresholdTreeShapeDemo {
    record Shape(long sum, int leaves, int forks, int maxLeaf, int depth) {}

    static final class ShapeTask extends RecursiveTask<Shape> {
        final int[] values;
        final int lo, hi, threshold;
        ShapeTask(int[] values, int lo, int hi, int threshold) {
            this.values = values; this.lo = lo; this.hi = hi; this.threshold = threshold;
        }
        @Override protected Shape compute() {
            int length = hi - lo;
            if (length <= threshold) {
                long sum = 0;
                for (int i = lo; i < hi; i++) sum += values[i];
                return new Shape(sum, 1, 0, length, 0);
            }
            int mid = lo + length / 2;
            ShapeTask left = new ShapeTask(values, lo, mid, threshold);
            ShapeTask right = new ShapeTask(values, mid, hi, threshold);
            left.fork();
            Shape b = right.compute();
            Shape a = left.join();
            return new Shape(a.sum + b.sum, a.leaves + b.leaves,
                    a.forks + b.forks + 1,
                    Math.max(a.maxLeaf, b.maxLeaf),
                    1 + Math.max(a.depth, b.depth));
        }
    }
    public static void main(String[] args) {
        int[] values = new int[16_384];
        java.util.Arrays.fill(values, 1);
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            for (int threshold : new int[]{1, 64, 1024, 16384}) {
                Shape shape = pool.invoke(new ShapeTask(values, 0, values.length, threshold));
                System.out.printf("threshold=%d leaves=%d forks=%d depth=%d maxLeaf=%d sum=%d%n",
                        threshold, shape.leaves, shape.forks, shape.depth,
                        shape.maxLeaf, shape.sum);
            }
        } finally {
            pool.shutdown();
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 --release 17 ThresholdTreeShapeDemo.java
java ThresholdTreeShapeDemo
```

Verified stdout:

```text
threshold=1 leaves=16384 forks=16383 depth=14 maxLeaf=1 sum=16384
threshold=64 leaves=256 forks=255 depth=8 maxLeaf=64 sum=16384
threshold=1024 leaves=16 forks=15 depth=4 maxLeaf=1024 sum=16384
threshold=16384 leaves=1 forks=0 depth=0 maxLeaf=16384 sum=16384
```

**Explanation:**
- Threshold 1 forces the entire array to split down to individual elements: 16,384 leaf tasks, 16,383 internal splits, depth 14.
- Threshold 64 produces 256 leaves, at most 64 elements per leaf.
- Threshold 1,024 produces 16 leaves, at most 1,024 elements per leaf.
- Threshold equal to N does not split; the root task computes sequentially directly.

This program **does not measure speed** and **does not claim 1,024 is optimal**; leaf counts only help predict granularity. Because `Shape` objects are allocated/merged at every leaf and internal node, they **distort true overhead** if used to benchmark an addition-only algorithm.

### 4.1. Why Is `leaves≈N/T` Not an Exact Formula?

Halving creates similarly sized ranges that are not necessarily equal to T. For instance, N may not be a power of 2; the leaf count comes from the split tree and can differ slightly from integer division `ceil(N/T)`. In cost modeling during planning, use `N/T` as an **estimate**, while production metrics should be measured on the actual algorithm.

## 5. Program 2 — Sum Problem with Threshold and Correctness Verification

An example closer to real code uses `RecursiveTask<Long>` to sum 100,000 elements. Here `long` avoids integer overflow when summing 1..N.

Save as `RangeSumForkJoinDemo.java`:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.atomic.AtomicInteger;

public class RangeSumForkJoinDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final long[] data;
        final int lo, hi, threshold;
        final AtomicInteger leaves;
        SumTask(long[] data, int lo, int hi, int threshold, AtomicInteger leaves) {
            this.data = data; this.lo = lo; this.hi = hi;
            this.threshold = threshold; this.leaves = leaves;
        }
        @Override protected Long compute() {
            int length = hi - lo;
            if (length <= threshold) {
                leaves.incrementAndGet(); // Educational instrumentation, not for timing.
                long result = 0;
                for (int i = lo; i < hi; i++) result += data[i];
                return result;
            }
            int mid = lo + length / 2;
            SumTask left = new SumTask(data, lo, mid, threshold, leaves);
            SumTask right = new SumTask(data, mid, hi, threshold, leaves);
            left.fork();
            long rightResult = right.compute();
            return rightResult + left.join();
        }
    }
    public static void main(String[] args) {
        int n = 100_000;
        long[] data = new long[n];
        for (int i = 0; i < n; i++) data[i] = i + 1L;
        long expected = (long)n * (n + 1) / 2;
        AtomicInteger leaves = new AtomicInteger();
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            long actual = pool.invoke(new SumTask(data, 0, n, 4096, leaves));
            System.out.println("sum=" + actual);
            System.out.println("sumMatches=" + (actual == expected));
            System.out.println("threshold=4096");
            System.out.println("leaves=" + leaves.get());
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 RangeSumForkJoinDemo.java
java RangeSumForkJoinDemo
```

Verified stdout:

```text
sum=5000050000
sumMatches=true
threshold=4096
leaves=32
```

A threshold of `4096` means **each leaf is allowed to compute at most 4096 elements**, not that Java creates 4096 tasks. Halving 100,000 elements yields 32 leaves, about 3,125 elements each. The sum matches `5,000,050,000` per the arithmetic series formula.

**Important when measuring:** `AtomicInteger leaves.incrementAndGet()` is placed in the code purely for observation. If this version is used to measure throughput, atomic contention and `Long` object boxing can skew results. In performance benchmarks, **remove counters and non-workload side effects**, measuring task structure separately when needed.

## 6. Building an Initial Threshold Selection Model

Before measuring anything, you still need **a starting point for experiments**. A common heuristic is creating several times more leaves than workers, e.g., targeting `P*k` leaf tasks where `k` is a "plenty of stealable jobs" factor (2, 4, 8...). With uniform input and balanced splits:

\[
T_{\text{parallelism}} \approx \left\lceil \frac{N}{P\cdot k} \right\rceil.
\]

This is an **experiment-generation heuristic**, not an "officially recommended Java formula" and not a speed guarantee. A threshold large enough to offset overhead may be larger than what this yields; running small N or ultra-cheap per-element costs can make sequential faster than any Fork/Join cutoff.

### 6.1. Why Are More Leaves Than Workers Needed?

If P=4 and there are only 2 leaf tasks, at most two large chunks can run concurrently; two workers sit idle. If P=4 and there are 16 leaf tasks, the scheduler has spare tasks to distribute when a worker finishes early or steals. Yet increasing to 100,000 tiny leaves makes overhead exceed gains.

Larger `k` is not automatically better. Work stealing needs **enough** granularity, not one task per element.

### 6.2. Program 3 — Heuristic by N and P with Input Validation

Save as `ThresholdSizingHeuristicDemo.java`:

```java
public class ThresholdSizingHeuristicDemo {
    static int thresholdFor(int n, int workers, int tasksPerWorker) {
        if (n <= 0 || workers <= 0 || tasksPerWorker <= 0)
            throw new IllegalArgumentException("positive inputs required");
        long desiredLeaves = (long) workers * tasksPerWorker;
        long ceil = ((long) n + desiredLeaves - 1) / desiredLeaves;
        return (int) Math.max(1, Math.min((long) n, ceil));
    }
    static int countLeaves(int n, int threshold) {
        if (n <= threshold) return 1;
        int left = n / 2;
        return countLeaves(left, threshold) + countLeaves(n - left, threshold);
    }
    public static void main(String[] args) {
        int t = thresholdFor(100_000, 4, 4);
        System.out.println("heuristicThreshold=" + t);
        System.out.println("modelLeaves=" + countLeaves(100_000, t));
        System.out.println("smallThreshold=" + thresholdFor(10, 4, 4));
        System.out.println("smallLeaves=" + countLeaves(10, thresholdFor(10, 4, 4)));
        try {
            thresholdFor(100, 0, 4);
        } catch (IllegalArgumentException expected) {
            System.out.println("zeroWorkers=REJECTED");
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ThresholdSizingHeuristicDemo.java
java ThresholdSizingHeuristicDemo
```

Executed stdout:

```text
heuristicThreshold=6250
modelLeaves=16
smallThreshold=1
smallLeaves=10
zeroWorkers=REJECTED
```

With N=100,000, P=4, k=4: 100,000/(4×4)=6,250 elements/leaf, yielding 16 leaves under even splits. For N=10, threshold clamps to 1; the model still yields 10 leaves without trying to "invent" elements to reach 16 tasks. Invalid input P=0 is rejected instead of dividing by 0.

**Do not blindly copy P=4/k=4 into production as truth.** `P` must reflect workers genuinely dedicated to the workload, and `k` must be tested. Even when `Runtime.getRuntime().availableProcessors()` reports many CPUs, container quotas, CPU contention, cgroup limits, and other applications sharing `commonPool` can make usable parallelism lower.

## 7. "Real Cost" Is Not Simply Proportional to Element Count

In a simple `long[]` sum, 100 elements represent nearly identical work. However, a document processor might encounter:
- 100 short records checking a single flag;
- 100 long records parsing thousands of characters;
- elements skewed by tree structure and recursion depth;
- one data group cached while another causes cache misses;
- computations with early returns, so equal element counts have different work.

Simply splitting the array at midpoint `(lo+hi)/2` gives halves of equal element count yet **heavily skewed total cost**. Work stealing only helps while splittable tasks remain; a single "overly heavy" leaf left behind can stall the entire request even with idle workers.

### 7.1. Work Units and Prefix Cost

If each element's estimated cost `w[i]` is a positive integer, we can compute prefix sums:

\[
C(0)=0,\qquad C(i+1)=C(i)+w[i].
\]

Total estimated work in `[lo,hi)` is `C(hi)-C(lo)`. A balanced split picks `mid` so `C(mid)-C(lo)` is close to half of total work. Then **threshold is measured in work units**, not merely element length.

Note that a cost estimator also has overhead. If computing exact `w[i]` requires parsing/reading the entire input up front, the net gain of preprocessing must be measured. For small data or uniform costs, prefix/weighted splitting may cost more than it saves.

### 7.2. Skewed Load Example

Consider weights:

```text
index :   0  1  2  3 | 4   5   6   7
weight:   1  1  1  1 | 32  32  32  32
```

Splitting by element count at index 4 gives work 4 and 128; one side is tiny, the other huge. Splitting near half of **total 132 work units** at index 6 gives 68 and 64 — far more balanced.

### 7.3. Program 4 — Splitting by Prefix Work Cost

Save as `WeightedWorkThresholdDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class WeightedWorkThresholdDemo {
    static int[] prefix(int[] weight) {
        int[] p = new int[weight.length + 1];
        for (int i = 0; i < weight.length; i++) p[i + 1] = p[i] + weight[i];
        return p;
    }
    static int bestSplit(int[] prefix, int lo, int hi) {
        int desired = prefix[lo] + (prefix[hi] - prefix[lo]) / 2;
        int at = Arrays.binarySearch(prefix, lo + 1, hi, desired);
        if (at < 0) at = -at - 1;
        at = Math.max(lo + 1, Math.min(hi - 1, at));
        int before = at - 1;
        if (before <= lo) return at;
        int a = Math.abs((prefix[at] - prefix[lo]) * 2 - (prefix[hi] - prefix[lo]));
        int b = Math.abs((prefix[before] - prefix[lo]) * 2 - (prefix[hi] - prefix[lo]));
        return b < a ? before : at;
    }
    static long work(int index, int units) {
        long x = index * 0x9E3779B97F4A7C15L + 13L;
        for (int k = 0; k < units * 20; k++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }
        return x;
    }
    static final class CostTask extends RecursiveTask<Long> {
        final int[] weight, prefix;
        final int lo, hi, budget;
        CostTask(int[] weight, int[] prefix, int lo, int hi, int budget) {
            this.weight = weight; this.prefix = prefix;
            this.lo = lo; this.hi = hi; this.budget = budget;
        }
        @Override protected Long compute() {
            if (hi - lo <= 1 || prefix[hi] - prefix[lo] <= budget) {
                long result = 0;
                for (int i = lo; i < hi; i++) result += work(i, weight[i]);
                return result;
            }
            int mid = bestSplit(prefix, lo, hi);
            CostTask a = new CostTask(weight, prefix, lo, mid, budget);
            CostTask b = new CostTask(weight, prefix, mid, hi, budget);
            a.fork();
            long right = b.compute();
            return a.join() + right;
        }
    }
    public static void main(String[] args) {
        int[] weight = {1, 1, 1, 1, 32, 32, 32, 32};
        int[] p = prefix(weight);
        int countMid = weight.length / 2;
        int costMid = bestSplit(p, 0, weight.length);
        System.out.println("countSplitWork=" + p[countMid] + "/" + (p[8] - p[countMid]));
        System.out.println("costSplitWork=" + p[costMid] + "/" + (p[8] - p[costMid]));
        long sequential = 0;
        for (int i = 0; i < weight.length; i++) sequential += work(i, weight[i]);
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            long parallel = pool.invoke(new CostTask(weight, p, 0, weight.length, 32));
            System.out.println("sumMatches=" + (parallel == sequential));
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 WeightedWorkThresholdDemo.java
java WeightedWorkThresholdDemo
```

Verified stdout:

```text
countSplitWork=4/128
costSplitWork=68/64
sumMatches=true
```

Here each element runs `work(...)` iterations proportional to its weight; the exact same formula is used in the sequential path and Fork/Join. Sums match. The 4/128 vs. 68/64 contrast is **estimated work**, not actual timing of the two branches. Because the loop is short and subject to CPU/JIT effects, actual runtime does not necessarily scale strictly as 4:128.

### 7.4. Limitations of bestSplit in the Example

- Weights in the example are **positive**, so prefix sums increase monotonically, allowing `Arrays.binarySearch` to pick a cost-balanced split.
- The code uses `int` because the fixture is tiny; for large data, prefix sums can overflow `int`, so use `long[]` and check for overflow.
- A single element with huge work cost cannot be split below one index; you need an intra-element splitting algorithm or accept the straggler.
- Cost estimates can be inaccurate: input distributions shift or JIT/cache behavior differs; re-measure on representative data.
- Building prefix sums and running binary search has overhead, justified only if skew is large enough to pay it back.

## 8. From Overhead and Unit Cost to a "Threshold Window"

Suppose average overhead to split/coordinate one leaf-equivalent is estimated at `h` nanoseconds, while processing one element takes `c` nanoseconds. If you want a leaf to have at least `q` times as much work as overhead:

\[
T_{\text{overhead}} \gtrsim \frac{q\cdot h}{c}.
\]

This is just a way to think about **minimum useful work**, not a JDK-guaranteed formula. Meanwhile, to have roughly `P*k` leaf jobs for load balance:

\[
T_{\text{parallelism}} \lesssim \frac{N}{P\cdot k}.
\]

Sometimes both goals conflict: a leaf large enough to amortize overhead leaves too few leaves. When that happens, **there is no magic cutoff** making parallel execution worthwhile for small input — sequential execution may be best.

### 8.1. Practical Usage

1. Measure a sequential leaf on representative data to estimate "useful work."
2. Measure the effects of higher task count, allocation, GC, and stealing in the same environment.
3. Choose several candidate thresholds so both leaf count and per-leaf cost look reasonable.
4. Test across multiple input sizes and worker counts, not a single N.
5. With varied workloads, consider **choosing thresholds by data group** or estimated cost.
6. Always keep a serial fallback for very small inputs and verify correctness.

### 8.2. Do Not Take One Nanosecond "h" and Apply It Everywhere

Queuing/stealing cost per task differs when the pool is idle, when all workers are busy, under concurrent requests, or during GC/CPU throttling. The `h/c` model is helpful for guidance, yet numbers must be verified with representative benchmarks and profiling.

## 9. Program 5 — Heuristic Combining Sufficient Parallel Work and Cost Per Leaf

An initial policy can pick a threshold satisfying the stricter of two constraints:
- Enough leaves so roughly `P*k` units of work can be distributed.
- Each leaf carries at least an **estimated useful work** amount to offset overhead.

For example, `minUsefulWork=10_000` is purely an **input parameter illustrating the model**, not a fixed number recommended by Java. When an item costs 1 unit, about 10,000 items are needed to reach 10,000 units; if an item costs 100 units, about 100 items suffice, so the cutoff can be smaller.

Save as `AdaptiveThresholdPolicyDemo.java`:

```java
public class AdaptiveThresholdPolicyDemo {
    record Inputs(int n, int workers, int targetTasksPerWorker,
                  int estimatedCostPerItem, int minimumUsefulWork) {}
    static int choose(Inputs in) {
        if (in.n() <= 0 || in.workers() <= 0 || in.targetTasksPerWorker() <= 0
                || in.estimatedCostPerItem() <= 0 || in.minimumUsefulWork() <= 0)
            throw new IllegalArgumentException("positive inputs");
        long desiredTasks = (long) in.workers() * in.targetTasksPerWorker();
        long byParallelism = ((long) in.n() + desiredTasks - 1) / desiredTasks;
        long byWork = ((long) in.minimumUsefulWork() + in.estimatedCostPerItem() - 1)
                / in.estimatedCostPerItem();
        long wanted = Math.max(byParallelism, byWork);
        return (int) Math.min((long) in.n(), Math.max(1L, wanted));
    }
    public static void main(String[] args) {
        Inputs cheap = new Inputs(100_000, 4, 4, 1, 10_000);
        Inputs costly = new Inputs(100_000, 4, 4, 100, 10_000);
        System.out.println("cheapThreshold=" + choose(cheap));
        System.out.println("costlyThreshold=" + choose(costly));
        System.out.println("costlierNeedsNoLargerThreshold=" +
                (choose(costly) <= choose(cheap)));
        System.out.println("guardOne=" +
                choose(new Inputs(1, 4, 4, 1, 10_000)));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 AdaptiveThresholdPolicyDemo.java
java AdaptiveThresholdPolicyDemo
```

Verified stdout:

```text
cheapThreshold=10000
costlyThreshold=6250
costlierNeedsNoLargerThreshold=true
guardOne=1
```

For N=100,000, P=4, target 4 leaves/worker, `byParallelism=6,250`. Cheap work at 1 unit/item sets `byWork=10,000`, so 10,000 is chosen. Expensive work at 100 units/item sets `byWork=100`, so 6,250 is chosen. The message is that **an element-count threshold can change when per-element cost changes**, not that this formula has found the fastest threshold.

### 9.1. Considerations When Taking Heuristics to Production

- `estimatedCostPerItem` must be measured/calibrated from telemetry or profiling, not guessed as "100" because the code looks 100 lines long.
- `minimumUsefulWork` must reflect actual overhead (and CPU environment), not stay fixed across every node.
- If both constraints cannot easily be met together, run sequentially.
- If data is skewed, estimate cost per range/record rather than assuming uniform per-item cost.
- Use wide numeric types when multiplying `N`, `P`, `k`, and total work to avoid overflow.
- Estimates degrade when tasks involve locks, I/O, or external calls; Fork/Join does not cure blocking workloads.
- Reconfiguring thresholds while requests are in flight must avoid inconsistent splitting states. Usually take a "snapshot" of the threshold when initializing the root task and pass it down to all children.

## 10. Measuring Performance Properly: Warmup, Representative Input, Multiple Runs

Picking a threshold by gut feel or a single `System.nanoTime()` call is error-prone due to:
- JVM JIT compilation and warmup;
- CPU frequency scaling, thermals, power modes;
- GC and heap pressure;
- CPU load from other processes, container quotas;
- newly spawned fork/join threads on the first run;
- varying cache state and data locality across runs;
- non-deterministic OS scheduler and work stealing;
- varying data distributions, where short inputs **aren't worth forking**.

### 10.1. Minimum Responsible Procedure

1. Create **immutable, representative** input and prepare it outside the timed region.
2. Compute a **sequential baseline** and verify checksum/results for every threshold.
3. Use the same pool size, worker count, and hardware across configurations.
4. **Warm up** JIT/classes/task paths before collecting metrics.
5. Measure multiple iterations after warmup; use median and inspect variance, not just min.
6. Prevent JIT from dead-code eliminating work by consuming results (blackhole/volatile) and avoid invalid constant folding.
7. Do not allocate/initialize input inside timing if measuring compute only.
8. Avoid logging/Atomic counters/metrics in every leaf during the main benchmark.
9. Monitor GC, allocation rate, CPU saturation, and run-to-run variance.
10. Repeat across multiple N, multiple cost/element settings, skewed data, and multiple P values.
11. Run across multiple JVM forks/iterations; for production conclusions, use a dedicated harness like **JMH**.
12. Verify in the real deployment environment (CPU limits, NUMA/cache, JDK version) rather than treating a developer laptop as ground truth.

### 10.2. Why Compare Against Sequential?

A threshold `T>=N` runs **one** leaf inside `ForkJoinPool`; it still submits/invokes a root task, so it differs from a direct `for` loop outside the pool. If a workload is too small, every Fork/Join threshold can be slower than a plain `for` loop. The right design decision is sometimes "**do not split, do not enter the pool**" rather than "pick a huge T."

### 10.3. Sweep Candidate Thresholds Exponentially First

Do not test thresholds 1024, 1025, 1026 one by one before knowing the good region. Start with distinct points like 256, 2048, 16384, 131072; once a promising region emerges, test more densely across multiple JVM forks. The goal is finding a **stable performance plateau**, not overfitting noise at one lucky point.

## 11. Program 6 — Simple Benchmark, Transparent About Limitations

This is a JDK-only harness you can run immediately to observe how cutoffs affect **cheap work (0 rounds)** vs. **costlier work (24 rounds)**. It:
- creates `int[]` outside timed sections;
- uses one `ForkJoinPool(4)`;
- warms up twice per configuration;
- measures five runs via `System.nanoTime()`, reporting median ms;
- verifies against a sequential checksum;
- stores results into a `volatile blackhole`;
- avoids Atomic counters per leaf;
- reports the fastest threshold **observed in this run**.

**Limitations:** this is a quick lesson demo, not a rigorous benchmark. Very short timings (under 1 ms) are especially noisy; threshold order is fixed, it runs in a single JVM process, and it does not control GC or the scheduler. **Do not use it in place of JMH when choosing production thresholds**.

Save as `ThresholdMeasurementDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ThresholdMeasurementDemo {
    static volatile long blackhole;
    static final int[] THRESHOLDS = {256, 2048, 16384, 131072};
    static final int N = 120_000;

    static long element(int value, int rounds) {
        long x = value * 0x9E3779B97F4A7C15L + 17;
        for (int j = 0; j < rounds; j++) {
            x = Long.rotateLeft(x ^ (x >>> 19), 13) * 0xBF58476D1CE4E5B9L + j;
        }
        return x;
    }

    static long sequential(int[] data, int rounds) {
        long total = 0;
        for (int value : data) total += element(value, rounds);
        return total;
    }

    static final class Worker extends RecursiveTask<Long> {
        final int[] data;
        final int lo, hi, threshold, rounds;
        Worker(int[] data, int lo, int hi, int threshold, int rounds) {
            this.data = data; this.lo = lo; this.hi = hi;
            this.threshold = threshold; this.rounds = rounds;
        }
        @Override protected Long compute() {
            int length = hi - lo;
            if (length <= threshold) {
                long total = 0;
                for (int i = lo; i < hi; i++) total += element(data[i], rounds);
                return total;
            }
            int mid = lo + length / 2;
            Worker left = new Worker(data, lo, mid, threshold, rounds);
            Worker right = new Worker(data, mid, hi, threshold, rounds);
            left.fork();
            long a = right.compute();
            return a + left.join();
        }
    }

    static double medianMillis(ForkJoinPool pool, int[] data,
            int threshold, int rounds, long expected) {
        for (int i = 0; i < 2; i++) {
            long observed = pool.invoke(new Worker(data, 0, data.length, threshold, rounds));
            if (observed != expected) throw new AssertionError("warmup mismatch");
            blackhole = observed;
        }
        long[] samples = new long[5];
        for (int i = 0; i < samples.length; i++) {
            long start = System.nanoTime();
            long observed = pool.invoke(new Worker(data, 0, data.length, threshold, rounds));
            samples[i] = System.nanoTime() - start;
            if (observed != expected) throw new AssertionError("mismatch");
            blackhole = observed; // Make result observable.
        }
        Arrays.sort(samples);
        return samples[samples.length / 2] / 1_000_000.0;
    }

    public static void main(String[] args) {
        int[] data = new int[N];
        for (int i = 0; i < data.length; i++) data[i] = i + 1;
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            for (int rounds : new int[]{0, 24}) {
                long expected = sequential(data, rounds);
                double fastest = Double.POSITIVE_INFINITY;
                int fastestThreshold = -1;
                System.out.println("rounds=" + rounds);
                for (int threshold : THRESHOLDS) {
                    double med = medianMillis(pool, data, threshold, rounds, expected);
                    System.out.printf(java.util.Locale.ROOT,
                            "threshold=%d medianMs=%.3f correct=true%n", threshold, med);
                    if (med < fastest) {
                        fastest = med;
                        fastestThreshold = threshold;
                    }
                }
                System.out.println("fastestObservedThreshold=" + fastestThreshold);
            }
            System.out.println("allChecksPassed=true");
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ThresholdMeasurementDemo.java
java ThresholdMeasurementDemo
```

**Sample stdout recorded from a run on JDK 17** (these measurements **vary across runs**, not fixed expected output):

```text
rounds=0
threshold=256 medianMs=0.211 correct=true
threshold=2048 medianMs=0.032 correct=true
threshold=16384 medianMs=0.025 correct=true
threshold=131072 medianMs=0.030 correct=true
fastestObservedThreshold=16384
rounds=24
threshold=256 medianMs=0.594 correct=true
threshold=2048 medianMs=0.560 correct=true
threshold=16384 medianMs=0.580 correct=true
threshold=131072 medianMs=1.996 correct=true
fastestObservedThreshold=2048
allChecksPassed=true
```

**Only the following are stable properties of the program:**
- `correct=true` for every threshold if the implementation is right.
- `allChecksPassed=true` when no errors occur.
- There are two round groups and four thresholds, yet **median numbers and `fastestObservedThreshold` can change**.
- At `rounds=0`, tiny task creation can be a relatively large overhead.
- At `rounds=24`, heavier per-element computation creates more opportunity for parallelism.
- `Threshold >= N` creates one leaf running on a worker, which is **not identical to** a sequential `for` loop on the caller.

### 11.1. Interpreting the Numbers Properly

In this run, threshold=16,384 was fastest **for rounds=0**, while threshold=2,048 was fastest **for rounds=24**. This illustrates that **when cost/element changes, the optimal cutoff can change**. Yet the 0.025 vs. 0.030 ms difference is tiny and noisy; a single run is not enough for production decisions. Do not declare 16,384 or 2,048 "optimal for Java 17."

### 11.2. Why Use `volatile blackhole`?

If a benchmark computes a result and never uses it, JIT can optimize away or simplify the computation. Comparing against `expected` and assigning to a `volatile` makes the result observable, reducing dead-code elimination risk in the demo. It **does not** turn this harness into a benchmark as rigorous as JMH; the compiler still has many other valid optimizations.

### 11.3. Why Pick the Median?

The median of five runs dampens the effect of a single pause/outlier compared to a single mean, though it does not eliminate JIT, CPU frequency, GC, drift, or test-order bias. JMH with separate forks, warmup, measurement, distribution reporting, and error bars is much more reliable.

### 11.4. What If the "Fastest Threshold" Flips on the Next Run?

That can certainly happen, especially when differences are small. Conclusions should rest on a **stable plateau** across multiple iterations, input sizes, and JVM forks. If two thresholds perform equivalently within noise, prefer the simpler, more readable one with fewer allocations and better p95/p99 latency.

## 12. Production Benchmarking with JMH: What to Know

**JMH (Java Microbenchmark Harness)** is an OpenJDK project for building JVM benchmarks, supporting configuration of warmup, measurement, forks, threads, benchmark modes, and state. It is commonly used to compare cutoffs on the JVM; running it requires adding JMH dependencies and build plugins in a separate project.

An intended benchmark should:
- Use `@State(Scope.Benchmark)` to prepare inputs outside the hot loop.
- Use `@Param` for candidate thresholds, `n`, work cost, and data distributions.
- Use `@Benchmark` for the compute path; keep a separate serial baseline.
- Configure `@Warmup`, `@Measurement`, `@Fork`, and appropriate `AverageTime` or `Throughput` mode.
- Use `Blackhole.consume(result)`, never logging in the benchmark body.
- Record JDK version/flags, CPU model, pool size, RAM/GC, OS, and CPU quotas.
- Repeat with skewed inputs and inputs larger than CPU cache, not just one array sitting in L1/L2.
- Measure allocations, GC, CPU utilization, and steal counts if relevant, avoiding instrumentation that alters the hot path.
- For server throughput, measure **end-to-end p95/p99 latency under concurrent load**, not just single-task microbenchmark latency.

**No fake JMH code claiming to compile with plain javac is included**: JMH annotations/classes are not in `java.base`; they require declared project dependencies. The seven JDK-only programs in this lesson were tested standalone; this section provides advanced benchmarking guidance without assuming JMH is already installed.

## 13. Choosing Thresholds by **Bottleneck Category**

### 13.1. Compute-Bound, Uniform Cost

When each element performs heavy, independent CPU work, splitting into enough leaves for workers can raise throughput. With more CPU cores, a slightly smaller cutoff can help, **provided** leaves remain large relative to overhead. Measure actual speedup to confirm.

### 13.2. Memory Bandwidth-Bound

With a loop simply reading/summing `long[]`, the CPU can become bottlenecked by memory read bandwidth before saturating all cores. Adding workers can saturate bandwidth, increasing cache misses and memory traffic without increasing throughput. A larger threshold or sequential execution may perform better.

### 13.3. Cache Locality and False Sharing

Two leaves accessing non-overlapping array regions generally enjoy good locality compared to multiple threads interleaving writes on a small region. If tasks write to shared counters sitting next to each other on the same cache line, false sharing/cache coherence can slow execution despite having no data race. Design data ownership over contiguous ranges, minimize shared writes, and verify with a profiler.

### 13.4. Unbalanced Work

A few heavy leaves can drag out tail completion. Lowering the threshold lets heavy tasks split further, at higher overhead. When cost skew is extreme, cost-aware splitting or dynamic chunks are more effective than reducing `T` endlessly.

### 13.5. Expensive Merge/Combine

If each internal node performs an `O(length)` merge or array copy, total combine cost can be high. Threshold affects not only leaf cost, but also **merge tree depth**, temporary allocations, and cache behavior. Measure the full algorithm, not just the leaf function. Fork/Join merge sort is a prime example: the best threshold depends on both leaf sorting and merging.

### 13.6. Blocking I/O Inside `compute()`

`ForkJoinPool` is primarily optimized for splittable CPU-bound workloads; blocking I/O or unbounded lock waits on workers can starve threads. If blocking inside a ForkJoin task is unavoidable, examine `ForkJoinPool.managedBlock(ManagedBlocker)` where appropriate, or separate I/O from the CPU pool. **Do not "fix" blocking by lowering the threshold** and spawning thousands of blocked tasks.

### 13.7. Concurrent Requests Competing for the Same Pool

A single request in a 4-worker pool behaves very differently from 100 concurrent requests sharing `commonPool`. If all spawn huge task counts, queue contention and GC can spike. Optimize thresholds under **real application throughput and tail latency**, not just single-request microbenchmark speedup.

## 14. Why Is `Runtime.availableProcessors()` Not Always the Optimal Default Worker Count?

`Runtime.getRuntime().availableProcessors()` reports an estimate of processors available to the JVM, yet:
- container environments enforce different CPU quotas/limits;
- hyperthreading does not equal full physical cores;
- the JVM may observe varying CPU counts depending on runtime configuration;
- part of CPU capacity is used by the OS and other tasks;
- pool size and concurrent workloads determine usable workers.

Hence `P` in heuristics should represent the **parallelism allocated to this workload**, typically `ForkJoinPool.getParallelism()` of a custom pool, rather than blindly assuming total machine CPUs. If production runs with CPU throttling, benchmark under actual cgroup/container limits.

### 14.1. Common Pool vs. Custom Pool

`ForkJoinPool.commonPool()` is convenient yet shared; measurements on `commonPool` can suffer noise from external activity. A custom pool:
- fits when you want a fixed `P` in benchmarks;
- can isolate resources across services/subsystems;
- requires clear lifecycle management: `shutdown()`/`awaitTermination` when tasks finish;
- should not be created/closed **per leaf** or per element.

The programs in this lesson create **one pool** for the whole demo, then call `pool.shutdown()` in `finally`. Because `pool.invoke` awaits task completion, no pending work remains when shutting down in these programs.

## 15. A Poorly Chosen Threshold Can Alter Floating-Point Calculations

When combining results, an algorithm must not only be fast, it must remain **correct under the intended contract**. For `long` integers, addition is associative modulo `2^64` bit patterns in Java on wraparound; still, applications must address overflow per business rules. For `double`, addition is **not associative** due to rounding. Changing the threshold alters the split tree and summation order, which can change the numerical result.

### 15.1. Program 7 — Combine Order Changes Double Results

Save as `FloatingPointOrderDemo.java`:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class FloatingPointOrderDemo {
    static final class Sum extends RecursiveTask<Double> {
        final double[] data;
        final int lo, hi, threshold;
        Sum(double[] data, int lo, int hi, int threshold) {
            this.data = data; this.lo = lo; this.hi = hi; this.threshold = threshold;
        }
        @Override protected Double compute() {
            if (hi - lo <= threshold) {
                double sum = 0.0;
                for (int i = lo; i < hi; i++) sum += data[i];
                return sum;
            }
            int mid = lo + (hi - lo) / 2;
            Sum left = new Sum(data, lo, mid, threshold);
            Sum right = new Sum(data, mid, hi, threshold);
            left.fork();
            double b = right.compute();
            return left.join() + b;
        }
    }

    public static void main(String[] args) {
        double[] data = {1e16, 1.0, -1e16, 1.0};
        double sequential = 0;
        for (double x : data) sequential += x;
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            double pairwise = pool.invoke(new Sum(data, 0, data.length, 2));
            double unsplit = pool.invoke(new Sum(data, 0, data.length, 4));
            System.out.println("sequential=" + sequential);
            System.out.println("threshold2=" + pairwise);
            System.out.println("threshold4=" + unsplit);
            System.out.println("sameResult=" + (sequential == pairwise));
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FloatingPointOrderDemo.java
java FloatingPointOrderDemo
```

Verified stdout:

```text
sequential=1.0
threshold2=0.0
threshold4=1.0
sameResult=false
```

Because `1e16+1` rounds to `1e16` in `double`, summing by halves produces a different result from left-to-right sequential summation. Both are valid floating-point sums under different evaluation orders. If exact reproducibility is required, specify a fixed reduction order, use compensated summation or an appropriate numeric type, or check error within domain tolerance; never rely on `==` as a general check for parallel `double` results.

### 15.2. What Must Be Verified Whenever Threshold Changes?

- Is every element processed exactly once?
- Are `[lo,hi)` ranges free of overlaps and gaps?
- Is the merge operation genuinely associative under the data and business semantics?
- Are there order-dependent side effects?
- Are there data races on shared arrays, maps, or counters?
- Can overflow occur when summing or computing prefix work?
- Is deterministic order/reproducibility required?
- Do invariants hold for `N=0`, `N=1`, `threshold=1`, and `threshold>=N`?
- Are leaf exceptions detected at `join` instead of swallowed into partial results?

A threshold can only be called "good" once **correctness is guaranteed**, and only then compared for speed.

## 16. When Should You Change the Algorithm Instead of the Threshold?

There are cases that lowering or raising `T` cannot fix:
- A sequential loop is already faster because input is very small.
- Throughput is capped by memory bandwidth.
- A single element accounts for nearly all work and cannot be split.
- Subtasks contain a lock serializing all workers.
- All tasks block on I/O or external resources.
- Combine/merge complexity is too high.
- Data distribution is heavily skewed; index splitting is unbalanced.
- Pool concurrency is capped by quotas, other services, or nested parallelism.

In those cases, optimize the algorithm, data layout, cache usage, batching, allocation avoidance, I/O separation, partitioning strategy, or fall back to sequential execution. Do not force Fork/Join onto every loop simply because the CPU has multiple cores.

## 17. What Data Should Be Recorded to Make a Decision?

An empirical table should capture at least:

| Metric Group | What to Record |
| --- | --- |
| Workload | N, data distribution, cost/record, input cache locality |
| Threshold | T, estimated leaf count, actual task count if measured outside hot path |
| Pool | P, custom/common, number of concurrent requests |
| Correctness | Checksum or sequential baseline comparison, error tolerance |
| Time | Median/p95, throughput, number of JVM forks/warmup/measurements |
| CPU | Utilization, throttling, context switches |
| Memory | Allocation, GC pauses, cache misses, bandwidth |
| Stealing | Queue/steal metrics as **diagnostics** only, not an independent objective |
| Environment | JDK, GC, heap, OS, CPU, cgroup limits, JVM flags |
| Decision | Stable high-performance threshold region, serial fallback, benchmark date |

### 17.1. Using ForkJoinPool Metrics Properly

`ForkJoinPool.getStealCount()` provides an estimate of total stolen tasks; `getQueuedTaskCount()` estimates tasks waiting in queues; `getActiveThreadCount()`/`getRunningThreadCount()` are status metrics. They are valuable for **diagnosing** underutilization, contention, or imbalance, yet you cannot directly conclude "more steals is better" or "fewer steals is better." Measurements shift while threads run concurrently and are generally not consistent point-in-time snapshots.

Do not call every metrics method inside **every leaf** during timed benchmarks. Take coarse-grained snapshots or use separate profiling so instrumentation overhead does not pick the wrong threshold winner.

### 17.2. False Sharing and Shared Counters

If tasks update a single `AtomicLong` per element, the bottleneck can shift from leaf computation to cache coherence and CAS contention. Accumulate locally within each leaf and combine afterward; if telemetry is needed, sampling or `LongAdder` reduces contention, though overhead remains. Do not add counters and then blame lower speedup purely on the Fork/Join threshold.

## 18. Very Common Tuning Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking T=1 for every algorithm | Nearly one task per item, massive overhead/GC | Measure granularity, raise cutoff |
| Picking T=N/P and calling it optimal | Little work to steal, load imbalance | Try k>1, measure skew |
| Hard-coding "threshold=1000 is always fast" | Workload/hardware varies | Benchmark by input/cost/P |
| Splitting both halves via fork | Unnecessary queue work | Fork one half, compute the other, join |
| Threshold=0 with unguarded recursion | Infinite splitting on size-1 ranges, stack overflow | Enforce T>=1, base case |
| Splitting by index under heavy cost skew | Stragglers | Weighted/cost-aware partitioning |
| Putting Atomic counters in benchmarks | Contention masks real effects | Separate instrumentation from timed path |
| Measuring only the first run | JIT/pool initialization bias | Warmup, multiple iterations/forks |
| Measuring only 1 N and 1 pool size | Does not generalize | Matrix across multiple N, P, distributions |
| Skipping sequential baseline | Parallel may actually be slower | Measure direct sequential path |
| Not consuming results | JIT may optimize work away | Validate checksum, Blackhole/volatile |
| Focusing on a median diff of a few microseconds | Noise picks fake winners | Measure variance / stable plateau |
| Creating a new pool per request | Thread/resource churn | Reuse a dedicated pool |
| Measuring commonPool under uncontrolled load | Noise and contention | Isolate or measure realistic load explicitly |
| Blocking I/O in leaves | Worker starvation | Separate I/O, managedBlock if needed |
| Ignoring data races | Wrong results, hard to debug | Immutable ranges / local accumulators |
| Treating floating-point sum as associative | Different T yields different results | Reduction policy / tolerance |
| Counting only element numbers | Misses cost variance | Cost model, profiles, weighted split |
| Ignoring GC/cache | Worse overall despite fast leaf CPU | Profiling and full-workload tests |
| Treating one JDK 17 run as truth for all hosts | Unreliable | JMH and per-environment verification |

## 19. Practical Workflow for Picking Threshold on a Real Workload

### Step 1 — Define Correctness and Data

Build test cases for N=0, 1, 100, 10,000, 1,000,000 (as appropriate), uniform and skewed data, boundary values, and real system distributions. Build a sequential baseline with checksums and overflow/precision checks.

### Step 2 — Identify the Unit of Cost

For summing an array, the work unit is an element. For parsing documents, it may be byte count, token count, tree depth, or proxy metrics. If work units are uneven, measure cost per partition and consider weighted splitting.

### Step 3 — Design the Pool and Splitting Properly

Choose `RecursiveTask` or `RecursiveAction`, ensure the base case terminates at leaves, fork one child and compute the other, structure returns/joins cleanly, and avoid unsynchronized mutable shared state. Use a custom pool with bounded `P` during tests.

### Step 4 — Pick Candidate Thresholds

Use the `ceil(N/(P*k))` heuristic with k=2..8 as a starting point, combined with minimum useful work. Sweep exponentially around that region, including `T>=N` and the sequential baseline; never omit the non-forking case.

### Step 5 — Benchmark Under Control

Warm up, run multiple iterations, consume results, verify correctness, avoid background load, and record GC/CPU/JDK/OS. Never rely on a single `nanoTime`. For production, use JMH and full application benchmarks.

### Step 6 — Diagnose Root Causes

If low `T` yields huge task counts and high allocation/GC: increase `T`. If high `T` yields fewer leaves than `P`, idle workers, and long critical paths: lower `T` or split by cost. If all `T` values perform similarly, prefer simplicity and lower overhead; if sequential wins, do not fork for that input.

### Step 7 — Adopt a Policy Rather Than a Blind Constant

A policy might state:
- For `N < smallInputCutoff`, run sequentially.
- For large `N` and uniform cost, select threshold from a measured table by `N/P`.
- For variable cost, use estimated work units or weighted partitioning.
- Under resource contention/cgroups, limit `P` and cap outstanding tasks.
- Document assumptions, monitor performance drift, and re-benchmark when JVM/hardware/input changes.

### Step 8 — Regression Testing and Deployment

Confirm outputs stay accurate, memory/GC do not spike abnormally, request p95/p99 latency does not regress, and the application does not starve under concurrent workloads. Never deploy purely based on a few percent gain in a dev-machine microbenchmark.

## 20. Code Review Checklist

1. Does the base case enforce `threshold>=1` and handle size 0/1?
2. Does splitting guarantee `lo<=mid<=hi` and strictly smaller children?
3. Is `mid = lo + (hi-lo)/2` used to prevent overflow?
4. Is leaf work independent or properly synchronized?
5. Does it fork one child and compute the other?
6. Are all forked children joined and exceptions propagated properly?
7. Is it correct when `N < T` and when `T >= N`?
8. Is there a checksum/sequential baseline for every candidate threshold?
9. Is the merge operation associative/commutative enough for business semantics?
10. Is floating-point precision controlled?
11. Are contention and Atomic counters avoided on the timed hot path?
12. Has the real cost of each element/leaf been identified?
13. If costs are skewed, are naive count-based splits avoided?
14. Are cost estimators more expensive than weighted splitting's benefit avoided?
15. Have GC and allocations from higher task counts been evaluated?
16. Have cache locality and false sharing been considered?
17. Are CPU-bound vs. memory-bandwidth-bound workloads distinguished?
18. Is blocking I/O avoided on worker threads?
19. Does pool size `P` reflect deployment CPUs and quotas?
20. Is a custom pool reused and shut down by its owner?
21. Has it been compared against a direct sequential loop, not just a single root task?
22. Do benchmarks include warmup, multiple iterations, and result consumption?
23. Are JDK/CPU/GC/heap/OS/input/`P` documented?
24. Have multiple `N` and cost/element levels been tested?
25. Is variance measured, rather than only a single run's minimum?
26. Is JMH used for production-level conclusions?
27. Are throughput and p95/p99 latency evaluated under concurrent requests?
28. Are steals/queues used as diagnostic metrics rather than targets?
29. Are unsubstantiated hard-coded thresholds avoided?
30. Are benchmarks re-run when hardware, JVM, or workloads change?

## 21. Review Questions with Answers

**Q1.** What does `threshold` mean in `RecursiveTask`?  
**Answer:** The condition to stop splitting; when work is small enough, process sequentially in a leaf.

**Q2.** Is a smaller `T` always faster?  
**Answer:** No, task overhead/GC/stealing can exceed useful work.

**Q3.** Is a larger `T` always faster because there are fewer tasks?  
**Answer:** No, it can starve parallelism and create stragglers.

**Q4.** Why is there no "standard Java 7 threshold"?  
**Answer:** Per-element cost, pool size, data distribution, hardware, and JIT vary.

**Q5.** With `N=16,384` and `T=64`, how many leaves does binary splitting create in the demo?  
**Answer:** 256, with that specific uniform splitting algorithm.

**Q6.** With `P=4`, `k=4`, `N=100,000`, what heuristic `T` is produced?  
**Answer:** 6,250, purely as an experimental starting point.

**Q7.** Is `N/T` always the exact leaf count?  
**Answer:** No; it is an estimate under uniform splitting.

**Q8.** Why fork one child and compute the other?  
**Answer:** The current worker stays busy instead of queuing both and waiting; this can reduce overhead.

**Q9.** Why avoid `AtomicInteger` in every leaf during benchmarks?  
**Answer:** Contention and allocation/instrumentation skew timing.

**Q10.** What if per-element cost is uneven?  
**Answer:** Use cost-aware splitting / weighted work units if the gain outweighs estimator overhead.

**Q11.** With 4 light elements and 4 heavy ones, does a midpoint split balance cost?  
**Answer:** No; the example yields 4/128 work units, whereas weighted splitting yields 68/64.

**Q12.** Why must a benchmark include a sequential baseline?  
**Answer:** To catch small or memory-bound inputs where Fork/Join is slower than a `for` loop.

**Q13.** Do five runs and a median guarantee production-reliable results?  
**Answer:** No; multiple forks, warmup, and representative environments/inputs are needed; use JMH.

**Q14.** Can changing threshold alter `double` output?  
**Answer:** Yes, because floating-point addition is not strictly associative.

**Q15.** Is a rising `getStealCount()` always good?  
**Answer:** No; many steals can indicate overly fine tasks or high overhead.

**Q16.** Does `Runtime.availableProcessors()` always equal usable workers?  
**Answer:** No; containers, hyperthreads, and other workloads affect availability.

**Q17.** Why use `System.nanoTime` for measurements?  
**Answer:** It measures elapsed duration between two points, avoiding wall-clock time shifts.

**Q18.** Can blocking I/O in leaves be fixed by lowering `T`?  
**Answer:** No; proper concurrency/I/O design or `managedBlock` (when appropriate) is needed.

**Q19.** When `T >= N`, is benchmark timing identical to direct sequential execution?  
**Answer:** No, there is still pool invoke / root task overhead.

**Q20.** When should serial fallback be chosen?  
**Answer:** When work is too small, task cost isn't offset, or measurements show sequential performs better.

## 22. Practice Exercises

### Exercise A — Verify Task Counts

Run `ThresholdTreeShapeDemo` with thresholds 2, 32, 512 and `N=16,384`. Calculate leaves/splits in advance and compare.

### Exercise B — Try Different T Values with Sum

Run `RangeSumForkJoinDemo`, replacing 4096 with 256 and 16,384. `sumMatches=true` must hold every time; compare leaf counts. Do not use the `AtomicInteger` leaf counter to infer speed.

### Exercise C — Parallelism Heuristic

Run `ThresholdSizingHeuristicDemo` with `P=2,4,8` and `k=2,4,8`. Observe leaf counts; explain why this is not yet an optimal choice.

### Exercise D — Weighted Split

Run `WeightedWorkThresholdDemo`, changing weight 32 to 4 and 256. Compare work split by midpoint count vs. prefix cost; analyze when an estimator pays off.

### Exercise E — Cheap vs. Expensive Cost

Run `AdaptiveThresholdPolicyDemo`, changing `estimatedCostPerItem=2,20,200`. Explain why element-based threshold can drop as per-item work increases.

### Exercise F — Benchmark on Real Data

Run `ThresholdMeasurementDemo` three times; record medians and `fastestObservedThreshold` for rounds 0 and 24. Note differing winners as **noise/distribution effects** instead of altering the algorithm over one run.

### Exercise G — Compare Against Sequential Baseline

Extend `ThresholdMeasurementDemo` to measure `sequential(data,rounds)` under the same warmup/measurement setup, then compute speedup. Account for `pool.invoke` cost when `T >= N`.

### Exercise H — JMH

Create a separate JMH benchmark project with `@Param` for threshold and `@Fork` across multiple JVMs. Compare results against the simple harness and explain JIT/pool/GC biases.

### Exercise I — Floating-Point Correctness

Run `FloatingPointOrderDemo`. Explain why `threshold2=0.0` and `threshold4=1.0`; propose an appropriate error-tolerance check contract.

### Exercise J — Memory Bandwidth

Replace the simulated work in `ThresholdMeasurementDemo` with a loop just reading/summing a huge `long[]` and test multiple `P` values. Observe whether adding workers saturates bandwidth.

### Exercise K — Production Scenario

Design a processor for millions of records with skewed parsing cost: add telemetry, cost estimation, per-input-group thresholds, serial fallback, and p95/p99 evaluation.

### Exercise L — Regression Tests

Write tests for `N=0,1,2`, `threshold=1`, `threshold>=N`; verify no infinite recursion, no dropped elements, no overlapping ranges, and proper exception propagation.

## 23. Official Java Documentation and Measurement Tools

- [Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work stealing, parallelism, pool lifecycle, and diagnostic counters.
- [Java SE 17 — ForkJoinTask](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): fork, join, invoke, computation design.
- [Java SE 17 — RecursiveTask](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveTask.html): return results and split/merge.
- [Java SE 17 — RecursiveAction](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveAction.html): tasks without return values.
- [Java SE 17 — ForkJoinPool.ManagedBlocker](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html): coordinating blocking when needed.
- [Java SE 17 — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): processor estimate.
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic clock for elapsed measurement.
- [OpenJDK — JMH](https://openjdk.org/projects/code-tools/jmh/): microbenchmarking framework for the JVM.

**Conclusion:** Choosing a Fork/Join threshold is a **quantitative trade-off between useful work and task overhead**, not picking an arbitrary element count. First ensure algorithm correctness and that the task tree progresses to the base case; then estimate cost/leaf to supply enough jobs for `P` workers without creating too many; measure multiple thresholds, input sizes, and workloads against a sequential baseline with proper warmup. If cost is skewed, consider weighted splitting; if work is too small or memory-bound, do not hesitate to run sequentially. Only publish a "good threshold" alongside its benchmark conditions and re-verify whenever the deployment environment changes.