# Choosing Task Granularity by Actual Cost with Fork/Join in Java

## 1. Goal: Not Just Splitting Element Counts Equally

`ForkJoinPool` and `ForkJoinTask` in `java.util.concurrent` decompose a CPU problem into parts that can be processed in parallel, combine results, and leverage **work-stealing**. When using `RecursiveTask<V>` or `RecursiveAction`, a crucial decision inside `compute()` is: **at what point do we stop splitting and process sequentially?**

This decision is choosing **task granularity** (or *grain size*). "Each task processes 1,000 elements" only makes sense when per-element cost is roughly uniform. If one element requires millions of operations while another needs a single addition, splitting the element count in half does not necessarily split the workload in half.

This lesson focuses on **"Choosing task granularity by actual cost"** under **Fork/Join**. By the end, you will be able to:

1. Understand the relationship between **useful leaf work**, **task creation/scheduling overhead**, **tree depth**, **critical path**, and actual available workers.
2. Write `RecursiveTask` problems with safe stopping conditions that never split a single item endlessly.
3. Call `fork()` on one branch, compute the other via `compute()`, and then `join()`; understand why you should not fork every tiny calculation.
4. Measure the difference between **256 small leaves** and **4 large leaves** without confusing leaf count with speed.
5. Pick an initial threshold from input size and target parallelism, then benchmark to tune.
6. Handle **uneven work costs** using cost estimates, prefix sums, and split points balanced by **work volume** rather than merely **item count**.
7. Keep write regions **disjoint**, reduce contention, ensure valid reducers, and avoid order-induced result bugs.
8. Distinguish CPU tasks from blocking I/O; understand the role and limits of `ForkJoinPool.managedBlock`.
9. Use `getStealCount()`, `getQueuedTaskCount()`, JFR, and JMH appropriately without treating estimated metrics as guarantees.
10. Test edge cases: empty input, single element, invalid thresholds, exceptions, overflow, and pool cleanup.

`ForkJoinPool`, `RecursiveTask`, `RecursiveAction`, `fork`, `join`, and `invoke` are all **currently supported** APIs. Examples run standalone on Java 17+ and do not rely on legacy mechanisms. Machine- or runtime-dependent details are presented as **heuristics to measure**, not guaranteed speed figures.

## 2. How Does Fork/Join Work?

The core pattern is **divide–conquer–combine**:

```text
                   entire input [lo, hi)
                             |
                   small enough by cost?
                       /           \
                     yes            no
                      |              |
              process sequentially  split into
                 at leaf         [lo,mid) [mid,hi)
                                     |       |
                                  fork    compute
                                     \       /
                                        join
                                         |
                                  combine results
```

Two common tools:

- `RecursiveTask<V>`: used when a task **returns a value `V`**, such as a sum, min/max, or result object.
- `RecursiveAction`: used when a task **returns no value**, e.g., writing into disjoint index ranges of a target array.

`ForkJoinPool` coordinates tasks via multiple queues and **work-stealing**. A busy worker can spawn subtasks while another worker takes unstarted work. However, "being stealable" does not mean tasks finish in creation order, nor is each branch guaranteed its own dedicated thread.

A useful pattern inside `RecursiveTask`:

```java
LeftTask left = new LeftTask(...);
RightTask right = new RightTask(...);
left.fork();
Result rightResult = right.compute();
Result leftResult = left.join();
return combine(leftResult, rightResult);
```

*This snippet illustrates the pattern, not a standalone runnable Java class.*

**Why fork one branch and compute the other?** The current worker immediately processes half the work instead of pushing both halves onto queues and waiting. The `fork`ed branch can be stolen by another worker; if no other worker is idle, `join` can assist completion progress. This pattern typically keeps overhead easier to control than forking two tasks and blocking to wait for both.

## 3. "Grain" and Cost Must Be Defined in the Right Units

A **leaf** is a subtask that stops splitting further and directly runs a sequential loop/algorithm. "Grain size" can be expressed in terms of:

- **Element count:** `hi - lo`. Suitable when work per element is nearly uniform.
- **Estimated operation count:** check counts, graph edge counts, matrix multiplications, or trial divisions in primality testing.
- **Bytes or memory regions:** useful when memory bandwidth/cache is the bottleneck, though not identical to CPU work.
- **Measured CPU cost:** `ns/task` or CPU cycles from profiling; noisy, and should not be measured inside every leaf if measurement itself adds overhead.
- **Remaining tree depth:** sometimes used to cap total tasks, though only a rough proxy for true work volume.
- **A combination:** stop when estimated cost is small enough **or** the range contains only one indivisible item.

Choosing the right unit is the most important part of the problem. For example, checking 100 huge integers for primality costs vastly more than 100 small integers. Splitting into exactly 50 numbers per branch will not necessarily create two equal-duration branches.

**Principle:** do not assume every `RecursiveTask` has a fixed cost; real cost includes object allocation, queuing, scheduling, cache misses, work-stealing, `join`, callbacks, and the computation itself.

### 3.1. A Cost Formula for Reasoning, Not Exact Time Prediction

Given total useful work `W`, worker count `P`, leaf count `L`, and average scheduling overhead `h`:

```text
T_parallel   is influenced by:
    W / P                      (ideal lower bound on CPU work)
    critical path              (longest sequential chain)
    L * h                      (task/leaf creation & scheduling overhead)
    contention + cache misses  (shared resources)
    idle time                  (uneven branches, workers out of work)

One cannot simply claim:
    T_parallel = W / P
```

If split **too finely**: `L` grows sharply, increasing overhead, allocation, task scheduling, cache misses, and contention. If split **too coarsely**: there may be fewer branches than workers, or one heavy branch stretches the critical path while other workers sit idle.

**The goal is usually just enough tasks to balance load while each task still performs substantial useful work.** Not "more tasks always equals faster."

`ForkJoinTask` Javadoc gives a very rough rule of thumb for computation inside a task (on the order of hundreds to thousands of basic steps). That is an **educational estimate**, not a rigid benchmark or direct constant for all operations, CPUs, JITs, data structures, or workloads. Always benchmark in the target environment.

## 4. Baseline Example: Range Sum Stopping by Element Count

This problem has **uniform cost per element**: one `long` addition per element, so a `hi-lo` threshold makes sense.

Save **`ForkJoinRangeSumDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.atomic.AtomicInteger;

public class ForkJoinRangeSumDemo {
    static class SumTask extends RecursiveTask<Long> {
        final int[] values;
        final int lo, hi, grain;
        final AtomicInteger leafCount;

        SumTask(int[] values, int lo, int hi, int grain,
                AtomicInteger leafCount) {
            this.values = values;
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
            this.leafCount = leafCount;
        }

        @Override
        protected Long compute() {
            int len = hi - lo;
            if (len <= grain) {
                leafCount.incrementAndGet();
                long sum = 0L;
                for (int i = lo; i < hi; i++) {
                    sum += values[i];
                }
                return sum;
            }

            int mid = lo + len / 2;
            SumTask left = new SumTask(
                    values, lo, mid, grain, leafCount);
            SumTask right = new SumTask(
                    values, mid, hi, grain, leafCount);

            left.fork();
            long rightSum = right.compute();
            return left.join() + rightSum;
        }
    }

    public static void main(String[] args) {
        int[] numbers = {1, 2, 3, 4, 5, 6, 7, 8};
        AtomicInteger leaves = new AtomicInteger();
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            long result = pool.invoke(new SumTask(
                    numbers, 0, numbers.length, 2, leaves));

            System.out.println("sum = " + result);
            System.out.println("leaves = " + leaves.get());
            System.out.println("correct = " + (result == 36L));
        } finally {
            pool.shutdown();
        }
    }
}
```

Run:

```bash
javac ForkJoinRangeSumDemo.java
java ForkJoinRangeSumDemo
```

Stdout:

```text
sum = 36
leaves = 4
correct = true
```

Explanation:

- Input has 8 elements and `grain=2`, splitting `8 → 4+4 → 2+2+2+2`.
- There are 4 leaves, each summing 2 elements sequentially.
- `left.fork()` pushes the left branch into scheduling; the current worker computes the right branch.
- `left.join()` retrieves the left result; addition combines the two halves. The total equals 36 regardless of execution order.

This is **not** proof that grain 2 is faster than grain 4 or 8. With only 8 elements, running sequentially would likely be much faster. The example primarily illustrates **split boundaries** and result correctness.

## 5. Too Fine vs. Too Coarse: Counting Tasks Instead of Fake Speedups

Splitting a 256-element range down to single items creates:

- 256 leaves.
- 255 internal splitting nodes.
- 511 task nodes total.

With grain 64 and even halving, there are only:

- 4 leaves.
- 3 internal nodes.
- 7 task nodes total.

Task counts differ drastically, yet **useful additions remain identical**. This task-organization cost must be factored in.

Save **`ForkJoinGrainCountDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.atomic.AtomicInteger;

public class ForkJoinGrainCountDemo {
    static class CountedSum extends RecursiveTask<Long> {
        final int lo, hi, grain;
        final AtomicInteger leaves, nodes;

        CountedSum(int lo, int hi, int grain,
                   AtomicInteger leaves, AtomicInteger nodes) {
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
            this.leaves = leaves;
            this.nodes = nodes;
        }

        @Override
        protected Long compute() {
            nodes.incrementAndGet();
            if (hi - lo <= grain) {
                leaves.incrementAndGet();
                long result = 0L;
                for (int x = lo; x < hi; x++) {
                    result += x;
                }
                return result;
            }
            int mid = lo + (hi - lo) / 2;
            CountedSum left = new CountedSum(
                    lo, mid, grain, leaves, nodes);
            CountedSum right = new CountedSum(
                    mid, hi, grain, leaves, nodes);
            left.fork();
            long rightValue = right.compute();
            return left.join() + rightValue;
        }
    }

    private static void run(String name, int grain,
                            ForkJoinPool pool) {
        AtomicInteger leaves = new AtomicInteger();
        AtomicInteger nodes = new AtomicInteger();
        long sum = pool.invoke(new CountedSum(
                1, 257, grain, leaves, nodes));
        System.out.println(name + " sum=" + sum +
                " leaves=" + leaves.get() +
                " nodes=" + nodes.get());
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            run("fine", 1, pool);
            run("coarse", 64, pool);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinGrainCountDemo.java
java ForkJoinGrainCountDemo
```

```text
fine sum=32896 leaves=256 nodes=511
coarse sum=32896 leaves=4 nodes=7
```

**Proper interpretation:** the example demonstrates potential overhead from **task counts**, without directly measuring latency. For an addition this cheap, splitting too finely rarely pays off, though conclusions require measuring on real datasets, environments, and pool usage.

### 5.1. Comparison Table of Approaches

| Choice | Advantage | Risk |
| --- | --- | --- |
| One leaf for entire input | No forking, minimal overhead | Fails to utilize multiple workers |
| Very few large leaves | Few tasks, better cache locality in many problems | Load imbalance, workers run out of work |
| Moderately more leaves than workers | Allows work-stealing to balance load | Still incurs scheduling overhead; must measure |
| One leaf per item | Ultra-fine splitting | Task allocation/scheduling can overwhelm work |
| Leaves by **estimated cost** | Balances uneven items | Estimation cost, inaccuracy, and requires fallback |

In practice, do not treat a fixed table like "P=8 always means 32 tasks" as a hard law. It can only serve as an **initial test point**.

## 6. Choosing a Preliminary Threshold from Worker Count and Input Size

For fairly uniform inputs, you can try a target leaf count **a small multiple of target parallelism** so work-stealing can absorb minor imbalances. Example:

```text
n = 100 items
targetParallelism = 2
targetLeaves = 2 * 4 = 8
initialGrain = ceil(100 / 8) = 13
```

The factor **4** is merely an **experimental heuristic**, not a JDK-mandated constant. Leaf cost, data type, core count, memory bandwidth, and CPU quotas can make the best factor completely different.

Save **`ForkJoinAdaptiveGrainDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.atomic.AtomicInteger;

public class ForkJoinAdaptiveGrainDemo {
    static class Sum extends RecursiveTask<Long> {
        final int lo, hi, grain;
        final AtomicInteger leaves;

        Sum(int lo, int hi, int grain, AtomicInteger leaves) {
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
            this.leaves = leaves;
        }

        @Override
        protected Long compute() {
            if (hi - lo <= grain) {
                leaves.incrementAndGet();
                long result = 0L;
                for (int x = lo + 1; x <= hi; x++) {
                    result += x;
                }
                return result;
            }
            int mid = lo + (hi - lo) / 2;
            Sum left = new Sum(lo, mid, grain, leaves);
            Sum right = new Sum(mid, hi, grain, leaves);
            left.fork();
            long rightSum = right.compute();
            return left.join() + rightSum;
        }
    }

    public static void main(String[] args) {
        int n = 100;
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            int parallelism = pool.getParallelism();
            int targetLeaves = parallelism * 4;
            int grain = Math.max(
                    1, (n + targetLeaves - 1) / targetLeaves);

            AtomicInteger leaves = new AtomicInteger();
            long sum = pool.invoke(
                    new Sum(0, n, grain, leaves));

            System.out.println("targetParallelism = " +
                    parallelism);
            System.out.println("initialGrain = " + grain);
            System.out.println("leaves = " + leaves.get());
            System.out.println("sum = " + sum);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinAdaptiveGrainDemo.java
java ForkJoinAdaptiveGrainDemo
```

```text
targetParallelism = 2
initialGrain = 13
leaves = 8
sum = 5050
```

**Note:** `ForkJoinPool.getParallelism()` is **target parallelism**, not a guarantee that two CPUs actually run concurrently in the host/container. Formulas based on `n` and `P` are only starting thresholds. Whether each element takes 1 µs or 1 ms yields very different optimal grains for the exact same element count.

Any formula like `(n + targetLeaves - 1) / targetLeaves` must also guard against overflow for very large `n`; production code can use `long` or division with remainder to compute ceiling safely. The example above uses `n=100`, so there is no risk.

## 7. Why Can Halving by Index Create Severely Skewed Branches?

Consider 8 jobs with **estimated costs**:

```text
index:      0   1  2  3  4  5  6  7
cost:      10   1  1  1  1  1  1  1
total cost = 17
```

If split by **item count** at `mid=4`:

```text
left  indices [0,4): cost 10+1+1+1 = 13
right indices [4,8): cost 1+1+1+1  = 4
```

If split by **total cost**, a cut at `cut=1` gives:

```text
left  [0,1): cost 10
right [1,8): cost 7
```

A 10/7 imbalance is smaller than 13/4. Splitting item counts equally is not the same as splitting work equally. Still, **the item at index 0 alone has cost 10**, exceeding leaf thresholds below 10. Because an item cannot be split further if the algorithm only handles whole items, the critical path still depends on that item. A good cost estimator cannot make a single heavy atomic task **parallel by itself**.

### 7.1. Verify Input Data Before Writing a Scheduler

Save **`ForkJoinUnevenBalanceDemo.java`**:

```java
public class ForkJoinUnevenBalanceDemo {
    private static long sum(long[] costs, int lo, int hi) {
        long result = 0L;
        for (int i = lo; i < hi; i++) {
            result += costs[i];
        }
        return result;
    }

    public static void main(String[] args) {
        long[] costs = {10, 1, 1, 1, 1, 1, 1, 1};
        int indexMid = costs.length / 2;
        int weightedCut = 1;

        System.out.println("total = " +
                sum(costs, 0, costs.length));
        System.out.println("byIndex = " +
                sum(costs, 0, indexMid) + "," +
                sum(costs, indexMid, costs.length));
        System.out.println("byCost = " +
                sum(costs, 0, weightedCut) + "," +
                sum(costs, weightedCut, costs.length));
    }
}
```

```bash
javac ForkJoinUnevenBalanceDemo.java
java ForkJoinUnevenBalanceDemo
```

```text
total = 17
byIndex = 13,4
byCost = 10,7
```

**Note:** `cost` here is a **model**, not actual measured CPU time. In practice, cost might be estimated check counts, input complexity, graph edge counts, or historical runtime stats. Always verify that estimated cost genuinely correlates with CPU work; otherwise "cost-balanced splitting" can make things worse.

## 8. Splitting by Total Cost Using Prefix Sums

If item ordering must be preserved in contiguous ranges, build a prefix-sum array:

```text
costs:  [10, 1, 1, 1, 1, 1, 1, 1]
prefix: [0,10,11,12,13,14,15,16,17]

estimatedWork(lo,hi) = prefix[hi] - prefix[lo]
```

For a range `[lo,hi)`, choose a cut between `lo+1` and `hi-1` so **estimated costs of the two halves are as close as possible**, instead of picking the index midpoint. If every cost is positive, prefix sums are strictly increasing, enabling **binary search** to find the boundary nearest half the cost; if inputs have negative costs, that algorithm is invalid. Negative costs do not represent "negative CPU work"; validate input data first.

Stopping rule:

```text
if range has <= 1 indivisible item:
    execute leaf
else if estimatedWork(lo,hi) <= costBudget:
    execute leaf
else:
    choose cost-balanced cut
    fork one side, compute other, join
```

Save **`ForkJoinWeightedCostDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinWeightedCostDemo {
    static int bestCut(long[] prefix, int lo, int hi) {
        long target = prefix[lo] +
                (prefix[hi] - prefix[lo]) / 2L;

        int low = lo + 1;
        int high = hi - 1;

        while (low < high) {
            int mid = (low + high) >>> 1;
            if (prefix[mid] < target) {
                low = mid + 1;
            } else {
                high = mid;
            }
        }

        int before = Math.max(lo + 1, low - 1);
        int after = low;

        long diffBefore = Math.abs(
                (prefix[before] - prefix[lo])
                - (prefix[hi] - prefix[before]));
        long diffAfter = Math.abs(
                (prefix[after] - prefix[lo])
                - (prefix[hi] - prefix[after]));

        return diffBefore <= diffAfter ? before : after;
    }

    static class Work extends RecursiveTask<Long> {
        final long[] costs, prefix;
        final int lo, hi;
        final long budget;

        Work(long[] costs, long[] prefix,
             int lo, int hi, long budget) {
            this.costs = costs;
            this.prefix = prefix;
            this.lo = lo;
            this.hi = hi;
            this.budget = budget;
        }

        @Override
        protected Long compute() {
            long estimated = prefix[hi] - prefix[lo];
            if (hi - lo <= 1 || estimated <= budget) {
                long operations = 0L;
                for (int i = lo; i < hi; i++) {
                    for (long j = 0; j < costs[i]; j++) {
                        operations++;
                    }
                }
                return operations;
            }

            int cut = bestCut(prefix, lo, hi);
            Work left = new Work(
                    costs, prefix, lo, cut, budget);
            Work right = new Work(
                    costs, prefix, cut, hi, budget);

            left.fork();
            long rightWork = right.compute();
            return left.join() + rightWork;
        }
    }

    public static void main(String[] args) {
        long[] costs = {10, 1, 1, 1, 1, 1, 1, 1};
        long[] prefix = new long[costs.length + 1];

        for (int i = 0; i < costs.length; i++) {
            if (costs[i] <= 0L) {
                throw new IllegalArgumentException(
                        "positive costs required");
            }
            prefix[i + 1] = Math.addExact(
                    prefix[i], costs[i]);
        }

        int rootCut = bestCut(
                prefix, 0, costs.length);

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            long done = pool.invoke(new Work(
                    costs, prefix, 0, costs.length, 4L));

            System.out.println("rootCut = " + rootCut);
            System.out.println("indexMid = " +
                    costs.length / 2);
            System.out.println("workDone = " + done);
            System.out.println("sameAsCostSum = " +
                    (done == prefix[costs.length]));
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinWeightedCostDemo.java
java ForkJoinWeightedCostDemo
```

```text
rootCut = 1
indexMid = 4
workDone = 17
sameAsCostSum = true
```

**Why does the program count via an `operations++` loop?** To build a tiny, deterministic workload without relying on timing or CPU speed. It proves only that the algorithm **splits by cost and covers the full range**, not that parallel execution is faster here.

Important caveats when applying this:

- Preparing `prefix` takes $O(n)$ time and $O(n)$ memory. If actual processing is very cheap, this step alone may outweigh any gain.
- `bestCut` uses binary search because `prefix` increases strictly with positive costs; zero costs need care, and negative costs must be rejected.
- `Math.addExact` catches `long` overflow when summing costs. The lesson's example has tiny costs.
- If an indivisible item's cost exceeds `budget`, `hi-lo<=1` prevents infinite splitting; that heavy leaf **cannot balance itself**.
- `Math.abs` on `Long.MIN_VALUE` has an overflow edge case; for huge costs, compare differences without overflow or use `BigInteger`/explicit total bounds. The example checks small cost sums.
- Knowing *estimated* cost does not equate to knowing exact CPU time; profiling and model calibration are necessary.

## 9. When Should You Split Inside a Heavy Element?

With inputs like `[10,1,1,1,...]`, a single heavy item can become the critical path. Three options exist:

1. **Decompose the item:** if an item contains 10,000 edges or 10,000 independent pixels, split that item itself into smaller units and apply Fork/Join within it.
2. **Create multiple independent tasks:** for item lists not requiring contiguous ranges, schedule tasks by cost (e.g., submitting large tasks early) and let work-stealing balance them.
3. **Stop splitting:** if the item is an indivisible sequential algorithm or resource, accept the heavy branch. Wrapping it in hundreds of tasks cannot parallelize its internals.

Distinguish **"high cost"** from **"splittable."** Do not apply extra recursion to a call that lacks independent sub-units.

Some workloads vary by **per-item data**: parsing, decompression, expression-tree evaluation, graph traversal, rendering complex image regions, or primality testing. In those cases, count-based thresholds are only proxies and must be tested with representative data.

## 10. `RecursiveAction`: Splitting Write Work Across Disjoint Ranges

Not every task returns a value. When transforming an output array, `RecursiveAction` fits well, provided each leaf writes only to its own owned region.

Safe pattern: split the array into **disjoint** `[lo,hi)` slices. Never share a single `ArrayList` or `StringBuilder` where multiple leaves call `add`/`append` without synchronization.

Save **`ForkJoinDisjointActionDemo.java`**:

```java
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;

public class ForkJoinDisjointActionDemo {
    static class SquareAction extends RecursiveAction {
        final int[] data;
        final int lo, hi, grain;

        SquareAction(int[] data, int lo, int hi, int grain) {
            this.data = data;
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
        }

        @Override
        protected void compute() {
            if (hi - lo <= grain) {
                for (int i = lo; i < hi; i++) {
                    data[i] = data[i] * data[i];
                }
                return;
            }

            int mid = lo + (hi - lo) / 2;
            SquareAction left =
                    new SquareAction(data, lo, mid, grain);
            SquareAction right =
                    new SquareAction(data, mid, hi, grain);

            left.fork();
            right.compute();
            left.join();
        }
    }

    public static void main(String[] args) {
        int[] data = {1, 2, 3, 4, 5, 6, 7, 8};
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            pool.invoke(
                    new SquareAction(data, 0, data.length, 2));
        } finally {
            pool.shutdown();
        }

        System.out.println("squared = " +
                Arrays.toString(data));
        System.out.println("sum = " +
                Arrays.stream(data).sum());
    }
}
```

```bash
javac ForkJoinDisjointActionDemo.java
java ForkJoinDisjointActionDemo
```

```text
squared = [1, 4, 9, 16, 25, 36, 49, 64]
sum = 204
```

Here leaves never write to the same index, avoiding **element-level write/write races**. Once `pool.invoke` completes normally, the caller can read the results published via task completion. If leaves mutate **a shared mutable object referenced inside the array**, index splitting alone does not make that object's internals thread-safe.

### 10.1. Data Locality and False Sharing

A worker processing a contiguous slice typically gets better cache locality than reading/writing scattered indices. However, two threads writing neighboring fields or elements on the **same cache line** can cause **false sharing**: the cache line bounces between cores even though values are logically independent.

Overly fine granularity increases the chance of multiple workers writing adjacent memory. Yet **not every array problem suffers from false sharing**, and you should not "pad every object" without profiling first. Tools like Java Flight Recorder and CPU/cache profilers verify real bottlenecks.

## 11. Combining Results: Avoid Shared Accumulators When Possible

Standard pattern for summing numbers:

```java
long leftResult = left.join();
long rightResult = right.compute();
return leftResult + rightResult;
```

*This is only an illustrative formula; in real code you must fork/compute/join in valid order. Do not use this snippet verbatim as a program.*

Prefer having each leaf produce a **local result**, then merging up the tree. If all leaves update a single `AtomicLong` or concurrent collection, correctness can still hold, yet contention on one shared variable can hurt scalability.

Not every reducer is valid:

- Overflow-checked integer sums, min/max, and bitwise OR/AND can use appropriate associative merges.
- Subtraction, order-sensitive string concatenation, or external state updates may **not suit** arbitrary merge trees.
- Floating-point addition is not **strictly associative** due to rounding rules. Changing merge order can alter results down to the last bit.

Save **`ForkJoinFloatingOrderDemo.java`**:

```java
public class ForkJoinFloatingOrderDemo {
    public static void main(String[] args) {
        double[] values = {
                10_000_000_000_000_000.0,
                1.0,
                -10_000_000_000_000_000.0,
                1.0
        };

        double sequential = 0.0;
        for (double value : values) {
            sequential += value;
        }

        double balanced =
                (values[0] + values[1])
                + (values[2] + values[3]);

        System.out.println("sequential = " + sequential);
        System.out.println("balanced = " + balanced);
        System.out.println("sameBits = " +
                (Double.doubleToLongBits(sequential) ==
                 Double.doubleToLongBits(balanced)));
    }
}
```

```bash
javac ForkJoinFloatingOrderDemo.java
java ForkJoinFloatingOrderDemo
```

```text
sequential = 1.0
balanced = 0.0
sameBits = false
```

This is IEEE-754 floating-point arithmetic, **not a data race**. If business rules require exact summation in a fixed order or bit-for-bit stability, pick a different numeric/reduction approach (e.g., smallest-unit integers with overflow checks, compensated summation, deterministic grouping, or `BigDecimal` where appropriate).

### 11.1. Watch for Overflow When Returning `Integer`

A summation tree whose leaves return `Integer` is subject to `int` overflow rules. If inputs or totals can exceed `int` range, use `RecursiveTask<Long>`/`long` and range checks.

Save **`ForkJoinOverflowDemo.java`**:

```java
import java.util.Arrays;

public class ForkJoinOverflowDemo {
    public static void main(String[] args) {
        int[] values = {
                Integer.MAX_VALUE,
                Integer.MAX_VALUE
        };

        int intSum = Arrays.stream(values).sum();
        long longSum = Arrays.stream(values)
                .mapToLong(Integer::longValue)
                .sum();

        System.out.println("intSum = " + intSum);
        System.out.println("longSum = " + longSum);
        System.out.println("correctInLong = " +
                (longSum == 4_294_967_294L));
    }
}
```

```bash
javac ForkJoinOverflowDemo.java
java ForkJoinOverflowDemo
```

```text
intSum = -2
longSum = 4294967294
correctInLong = true
```

Never treat overflowed output as valid business numbers. Overflow happens whether execution is sequential or parallel. Changing `grain` does not fix value-range issues.

## 12. Work-Stealing Helps Distribute Work but Does Not Erase All Imbalance

`ForkJoinPool` uses **work-stealing** so idle workers pick up unstarted tasks. It works best when:

- Enough independent subtasks exist for other workers to take.
- Work inside each task is large enough that stealing overhead does not dominate.
- Splitting tasks does not introduce blocking dependencies or heavy write contention.
- Work can genuinely run concurrently (not serialized by a lock, a connection, or a long merge step).

Work-stealing **cannot** make a single indivisible leaf run simultaneously across multiple cores. Nor does it guarantee perfect balance: a branch with an underestimated cost can still become the critical path.

### 12.1. When Should You Increase the Leaf Count?

Split more finely when:

- There are fewer leaves than workers, leaving many workers idle.
- Some leaves are vastly heavier than others.
- Profiling shows one worker busy for a long time while others sit nearly idle with nothing left to steal.

### 12.2. When Should You Increase Grain (Fewer Leaves)?

Reduce task counts when:

- Fork/join counts spike relative to useful work.
- Allocation/GC, scheduling, or queue contention dominates runtime.
- Adding workers does not improve throughput even with spare CPU.
- Leaves are so short that data/cache locality degrades.

Never jump to simplistic rules like "many steals = good" or "few steals = bad." `getStealCount()` is an **estimated metric** that must be read alongside throughput, active workers, queue depth, and critical path.

## 13. Tasks with Uneven Cost: Prime-Counting Example

Testing whether `n` is prime via trial division takes a number of divisions depending on `n` and when the first divisor is found. Even for two inputs with the same digit count, an even number exits almost immediately, while a prime tests many divisors.

Thus item count does not accurately reflect CPU work. A simple cost model can use `floor(sqrt(n))` as an **approximate upper bound on test iterations**; for composite numbers, testing may stop much earlier.

Save **`ForkJoinIrregularCpuDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.Arrays;

public class ForkJoinIrregularCpuDemo {
    static boolean isPrime(int n) {
        if (n < 2) {
            return false;
        }
        for (int divisor = 2;
             (long) divisor * divisor <= n;
             divisor++) {
            if (n % divisor == 0) {
                return false;
            }
        }
        return true;
    }

    static class PrimeCounter extends RecursiveTask<Integer> {
        final int[] values;
        final int lo, hi, grain;

        PrimeCounter(int[] values, int lo, int hi, int grain) {
            this.values = values;
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
        }

        @Override
        protected Integer compute() {
            if (hi - lo <= grain) {
                int count = 0;
                for (int i = lo; i < hi; i++) {
                    if (isPrime(values[i])) {
                        count++;
                    }
                }
                return count;
            }

            int mid = lo + (hi - lo) / 2;
            PrimeCounter left = new PrimeCounter(
                    values, lo, mid, grain);
            PrimeCounter right = new PrimeCounter(
                    values, mid, hi, grain);

            left.fork();
            int rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) {
        int[] numbers = {2, 4, 17, 18, 19, 20, 97, 99};

        long estimatedUpperWork = Arrays.stream(numbers)
                .mapToLong(n -> (long) Math.sqrt(n))
                .sum();

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int primes = pool.invoke(new PrimeCounter(
                    numbers, 0, numbers.length, 2));

            System.out.println("items = " + numbers.length);
            System.out.println("estimatedWork = " +
                    estimatedUpperWork);
            System.out.println("primeCount = " + primes);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinIrregularCpuDemo.java
java ForkJoinIrregularCpuDemo
```

```text
items = 8
estimatedWork = 37
primeCount = 4
```

The primes in the input are `2, 17, 19, 97`. The cost estimate `37` is merely a proxy derived from `sqrt` of 8 values; it is **not the actual division count** nor CPU time. This illustrates why cost models must be calibrated against real data.

With 100,000 large integers, you could build a prefix sum of estimated work to split ranges by total estimated cost, much like `ForkJoinWeightedCostDemo`. With only 8 numbers as above, preparing a prefix sum and splitting further offers no basis to expect a speedup.

## 14. Blocking I/O Differs from CPU-Bound Fork/Join

An ideal Fork/Join task consists of relatively short CPU computation with minimal unmanaged blocking. If each leaf:

- Makes synchronous HTTP/DB calls,
- Waits on a socket or lock for a long time,
- Calls `Thread.sleep` to simulate I/O, or
- Waits on another future/task queued later in the same small-worker pool,

then workers get held instead of running useful tasks. Work-stealing does not automatically compensate for every form of blocking I/O.

`ForkJoinPool.managedBlock(ForkJoinPool.ManagedBlocker)` is a **currently valid API** for blocking scenarios recognizable by the pool; it may allow the pool to compensate for blocked workers. However:

- There is **no guarantee** extra threads will always be created in every configuration.
- `ManagedBlocker.isReleasable()` and `block()` must follow their contract and handle interruption.
- It is **not** a general fix to make arbitrary slow I/O suitable for Fork/Join.
- For many HTTP/DB requests, an asynchronous client or bounded executor with explicit I/O policies, timeouts, and backpressure is usually preferable.

**Illustrative anti-pattern:**

```java
protected Integer compute() {
    int result = slowBlockingHttpCall();
    return result;
}
```

*Merely illustrates a non-standalone method; `slowBlockingHttpCall()` is undefined. Calling this type of task in large numbers on the common pool can tie up workers and cause uncontrolled I/O load.*

When the bottleneck is **network latency**, shrinking grain from 100 to 10 does not accelerate CPU work; you must address it at the **connection-limit, concurrency, timeout, rate-limit, and request-batching layer**.

## 15. Avoid Wasteful Blocking Waits and Circular Dependencies

Good pattern in many divide-and-conquer tasks:

```java
left.fork();                         // one branch can be stolen
Result rightValue = right.compute(); // compute the other directly
Result leftValue = left.join();      // wait only when truly needed
return merge(leftValue, rightValue);
```

*This is Java-style pseudocode, not a standalone program.*

Pattern to avoid by default:

```java
left.fork();
right.fork();
return merge(left.join(), right.join());
```

*Illustrates an approach that can add scheduling overhead; not a syntax error in all contexts.*

Both can compute the right answer, yet **forking both branches and doing nothing except waiting** easily adds overhead on small workloads. In many algorithms, forking one branch and computing the other directly is the pragmatic default.

**Logical deadlock risk:** if task A waits for B while B waits back on A, or tasks hold locks while waiting on one another, `ForkJoinPool` does not resolve circular dependencies. Never construct a dependency graph with unsatisfiable wait edges.

## 16. Observing Pools with Metrics — Do Not Turn Estimates into Assertions

`ForkJoinPool` currently offers useful observation APIs:

- `getParallelism()`: target parallelism level.
- `getPoolSize()`: number of created workers (not necessarily all running).
- `getActiveThreadCount()`: estimate of active workers.
- `getRunningThreadCount()`: estimate of workers not blocked on joins/managed synchronization.
- `getStealCount()`: estimate of tasks executed via stealing from another submitter.
- `getQueuedTaskCount()`: estimate of tasks in worker queues.
- `getQueuedSubmissionCount()`: estimate of unstarted external submissions.

These metrics can change while being read; a single sample is **not an atomic pool-wide snapshot**. Never write unit tests asserting `getStealCount()==4` for a small problem, as values depend on the scheduler and CPU.

Save **`ForkJoinPoolMetricsDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinPoolMetricsDemo {
    static class Sum extends RecursiveTask<Integer> {
        final int lo, hi;
        Sum(int lo, int hi) {
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected Integer compute() {
            if (hi - lo <= 2) {
                int total = 0;
                for (int x = lo; x < hi; x++) {
                    total += x;
                }
                return total;
            }

            int mid = lo + (hi - lo) / 2;
            Sum left = new Sum(lo, mid);
            Sum right = new Sum(mid, hi);
            left.fork();
            int rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int result = pool.invoke(new Sum(1, 17));

            System.out.println("parallelism = " +
                    pool.getParallelism());
            System.out.println("sum = " + result);
            System.out.println("stealsNonNegative = " +
                    (pool.getStealCount() >= 0L));
            System.out.println("queuedNonNegative = " +
                    (pool.getQueuedTaskCount() >= 0L));
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinPoolMetricsDemo.java
java ForkJoinPoolMetricsDemo
```

```text
parallelism = 2
sum = 136
stealsNonNegative = true
queuedNonNegative = true
```

The example checks only the computed result and basic metric validity, without fixing actual steal/queue counts. In production, record **time-series samples** and correlate them with throughput, latency, CPU utilization, GC, and workload.

### 16.1. What to Do When Seeing a High Steal Count?

Do not jump to "decrease grain" or "increase grain." It could mean:

- Many steals because there are many tiny tasks to steal.
- Many steals because load balancing is working effectively.
- Few steals because one worker finishes most tasks before others become idle.
- Few steals because the tree is too coarse, leaving nothing to steal.
- Few steals because the entire pool is blocked.

Combine metrics with **leaf durations**, **queue sizes**, **CPU idle/busy**, and task-tree structure.

## 17. Edge Cases: Empty Range, Single Element, Threshold <= 0

A sound stopping condition must prevent **infinite recursion** when a range shrinks to one element:

```java
if (hi - lo <= 1 || estimatedCost <= budget) {
    return computeSequentially();
}
```

*Illustrative snippet; `estimatedCost`, `budget`, and the processing method must be declared.*

For an expected positive `budget`, validate early. On an empty range, many reductions use identity `0`, though others require different identities (min/max use an empty result or `Optional`).

Save **`ForkJoinEdgeCasesDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinEdgeCasesDemo {
    static class Sum extends RecursiveTask<Integer> {
        final int[] values;
        final int lo, hi, grain;

        Sum(int[] values, int lo, int hi, int grain) {
            if (grain <= 0) {
                throw new IllegalArgumentException(
                        "grain must be positive");
            }
            this.values = values;
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
        }

        @Override
        protected Integer compute() {
            if (hi - lo <= grain) {
                int total = 0;
                for (int i = lo; i < hi; i++) {
                    total += values[i];
                }
                return total;
            }

            int mid = lo + (hi - lo) / 2;
            Sum left = new Sum(values, lo, mid, grain);
            Sum right = new Sum(values, mid, hi, grain);
            left.fork();
            int rightSum = right.compute();
            return left.join() + rightSum;
        }
    }

    public static void main(String[] args) {
        int[] data = {7};
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            int empty = pool.invoke(
                    new Sum(data, 0, 0, 1));
            int singleton = pool.invoke(
                    new Sum(data, 0, 1, 1));

            boolean rejected = false;
            try {
                new Sum(data, 0, 1, 0);
            } catch (IllegalArgumentException e) {
                rejected = true;
            }

            System.out.println("empty = " + empty);
            System.out.println("singleton = " + singleton);
            System.out.println("invalidGrainRejected = " +
                    rejected);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinEdgeCasesDemo.java
java ForkJoinEdgeCasesDemo
```

```text
empty = 0
singleton = 7
invalidGrainRejected = true
```

Besides the threshold, production code should validate bounds `0 <= lo <= hi <= values.length` when inputs come externally. The example focuses on grain and omits those checks in every constructor.

## 18. Exceptions, Cancellation, and Stopping Work

If a leaf in the tree throws a `RuntimeException`, the root `invoke()` can complete abnormally and propagate the exception per task semantics. However:

- Other branches may have **already run** or **be running** before the error is noticed.
- There is no automatic transactional rollback for side effects.
- Cancelling a task does not guarantee running computations halt immediately.
- If large work must stop promptly, implement cooperative cancellation/flags checked at suitable points; interrupt/cancellation semantics depend on specific APIs.
- `ForkJoinTask.join()` returns a value on normal completion, yet rethrows exceptions on task failure; never treat `join` as an infallible getter.

Save **`ForkJoinFailureDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinFailureDemo {
    static class ValidatedSum extends RecursiveTask<Integer> {
        final int[] data;
        final int lo, hi;

        ValidatedSum(int[] data, int lo, int hi) {
            this.data = data;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected Integer compute() {
            if (hi - lo <= 1) {
                if (hi == lo) {
                    return 0;
                }
                if (data[lo] < 0) {
                    throw new IllegalArgumentException(
                            "negative item");
                }
                return data[lo];
            }

            int mid = lo + (hi - lo) / 2;
            ValidatedSum left =
                    new ValidatedSum(data, lo, mid);
            ValidatedSum right =
                    new ValidatedSum(data, mid, hi);

            left.fork();
            int rightPart = right.compute();
            return left.join() + rightPart;
        }
    }

    public static void main(String[] args) {
        int[] values = {1, 2, -3, 4};
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            boolean failed = false;
            try {
                pool.invoke(
                        new ValidatedSum(
                                values, 0, values.length));
            } catch (RuntimeException e) {
                failed = true;
            }

            System.out.println("failed = " + failed);
            System.out.println("inputStillLength = " +
                    values.length);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinFailureDemo.java
java ForkJoinFailureDemo
```

```text
failed = true
inputStillLength = 4
```

**Do not assume all branches finished when the first exception is caught**, or that all side effects were undone. If tasks create files, write to databases, or send messages, handle commit/rollback policies explicitly in the business layer.

## 19. Common Pool or Custom Pool?

`ForkJoinPool.commonPool()` is a shared pool suitable for many applications. When isolating CPU workloads or controlling target parallelism is required, create `new ForkJoinPool(parallelism)`.

Do not confuse:

- **Parallelism**: target count of active workers (not exact task count).
- **Grain**: amount of work one leaf handles before returning.
- **Task count**: total nodes/leaves created in the tree.
- **CPU quota/`availableProcessors`**: usable CPU resources in container/JVM.
- **Blocking compensation**: pool may adjust staffing in certain situations, with no guarantee of eliminating I/O waste.

Changing a pool from `parallelism=2` to `parallelism=8` will not make a 2-leaf tree run across 8 cores. Shrinking grain from 1,000 to 1 will not give the machine extra cores either.

Save **`ForkJoinCustomPoolsDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinCustomPoolsDemo {
    static class Sum extends RecursiveTask<Integer> {
        final int lo, hi;

        Sum(int lo, int hi) {
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected Integer compute() {
            if (hi - lo <= 2) {
                int total = 0;
                for (int x = lo; x < hi; x++) {
                    total += x;
                }
                return total;
            }

            int mid = lo + (hi - lo) / 2;
            Sum left = new Sum(lo, mid);
            Sum right = new Sum(mid, hi);
            left.fork();
            int rightSum = right.compute();
            return left.join() + rightSum;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool one = new ForkJoinPool(1);
        ForkJoinPool two = new ForkJoinPool(2);

        try {
            int first = one.invoke(new Sum(1, 9));
            int second = two.invoke(new Sum(1, 9));

            System.out.println("poolOne = " +
                    one.getParallelism());
            System.out.println("poolTwo = " +
                    two.getParallelism());
            System.out.println("first = " + first);
            System.out.println("second = " + second);
            System.out.println("sameResult = " +
                    (first == second));
        } finally {
            one.shutdown();
            two.shutdown();
        }
    }
}
```

```bash
javac ForkJoinCustomPoolsDemo.java
java ForkJoinCustomPoolsDemo
```

```text
poolOne = 1
poolTwo = 2
first = 36
second = 36
sameResult = true
```

Output shows only that two pools have different target parallelism and produce the **same answer**, not that pool two is faster than pool one. For 8 additions, runtime is not meaningful for drawing conclusions.

### 19.1. Cleanup

`ForkJoinPool` is an `ExecutorService`. For temporary custom pools, call `shutdown()` inside `finally` after tasks finish. In long-lived apps, pools can be service-managed to avoid creating/destroying a pool per small request. `shutdown()` starts rejecting new submissions; if waiting for termination is needed, follow `awaitTermination` or proper lifecycle contracts.

**Do not shut down the common pool per request.** `ForkJoinPool.commonPool()` is a shared resource with special management; let the JVM manage its global lifecycle.

## 20. Benchmarking Properly: Compare Real Costs, Not One Guess Run

**JMH** is the Java benchmarking tool for comparing grains/pools/workloads under controlled conditions. `java.time` docs do not apply here; primary API docs are `java.util.concurrent`, and JMH is a dedicated Java benchmarking harness.

Preparation points:

1. **Representative data:** input sizes, heavy/light values, skew ratios, locality, and object sizes.
2. **Multiple grains:** e.g., sequential, `n` (one leaf), `n/2`, `n/8`, `n/32`, and corresponding cost thresholds. Pick points to **measure**, not declare optimal upfront.
3. **Multiple P levels:** 1, 2, 4, ... matching real resources; note container CPU quotas.
4. **Warmup/JIT:** run sufficient warmups and multiple JVM forks to reduce noise.
5. **Isolate setup:** do not allocate input arrays or pools inside the measured region if production reuses them; or measure setup explicitly if setup is truly on the critical path.
6. **Measure multiple metrics:** throughput, p50/p95 latency, allocation/GC, CPU utilization, idle workers, steal/queue counts, and tail latency.
7. **Consume results:** prevent JIT dead-code elimination of unused computations.
8. **Measure contention:** two benchmarks in one JVM can contend for the common pool; design realistic concurrent scenarios and fair comparisons.
9. **Repeatability:** never draw conclusions from a single `System.nanoTime` call in `main`.
10. **Separate CPU and I/O:** a blocking I/O case does not represent CPU leaf computation costs.

**Never produce a table claiming "grain=1 is 4x faster than grain=1000" without measurements.** In the demos, printed results are deterministic arithmetic; actual benchmarking belongs on the target machine with real data.

### 20.1. Initial Trial Formulas

For roughly uniform items:

```text
targetLeafCount ~= parallelism * trialFactor
trialFactor in {2, 4, 8}    // example three benchmark candidates
initialLeafItems ~= ceil(N / targetLeafCount)
```

For uneven work:

```text
estimatedTotalWork = sum(cost(item))
initialLeafBudget ~= ceil(estimatedTotalWork / targetLeafCount)
split by work budget, not merely item count
```

These formulas **pick trial configurations**, not fixed rules. If cost-estimation overhead is high, use cost-aware splitting only when its benefits outweigh preparation/sorting costs.

### 20.2. Using JFR and Profilers to Find the Real Bottleneck

When experimenting, do not measure total wall time alone:

- If allocations and GC rise at small grain, there may be too many tasks.
- If many cores sit idle while one worker stays busy, grain may be too coarse or input skewed.
- If CPU is near saturation and memory bandwidth is the bottleneck, adding tasks will not help much.
- If many workers wait on locks/IO, fix synchronization/I/O before tuning thresholds.
- If a single leaf takes too long, inspect whether computation inside it can be split.

**JFR (Java Flight Recorder)** is Java's current profiling tool. JMH can also be used for microbenchmarks. Analyze metrics in the target Java and infrastructure environment rather than guessing from thread names.

## 21. When Is Fork/Join Not the Right Tool?

| Problem | Direction to Think | Why |
| --- | --- | --- |
| CPU-heavy sum/map over large independent data | Fork/Join or parallel stream, benchmarked | Opportunity to split into independent leaves |
| Very small data, cheap additions | Sequential loop | Avoids scheduling overhead |
| Many HTTP/DB jobs needing bounded concurrency | Async client / I/O-configured executor | Fork/Join does not replace timeouts/connection pools |
| Tasks requiring strict execution order | Ordered or sequential pipeline | Work-stealing guarantees no ordering |
| Many tasks writing one shared mutable object | Redesign state/partitioning | Races and contention dominate |
| One massive indivisible item | Optimize item algorithm; accept critical path | Splitting wrapper adds no real parallelism |
| Bit-for-bit deterministic result with non-associative reducer | Sequential or deterministic reduction | Merge order affects the answer |
| Responding immediately as any job finishes | Event-driven Executor/`CompletionStage` | No need to wait for a reduction tree |
| Multi-system transactions | Transactional/idempotent workflow | Fork/Join only coordinates CPU work |

Merely "having many elements" is not enough to choose Fork/Join. There must be **genuinely parallelizable work**, large enough volume, minimal dependencies, and a valid combination method.

## 22. Common Mistakes When Choosing Grain

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using fixed `grain=1000` for every workload | Per-item cost can vary by thousands of times | Use work estimates/profiling |
| One `ForkJoinTask` per item | Task allocation/scheduling can swamp CPU work | Group multiple items into a leaf |
| Splitting into only 2 tasks for 32 workers | Workers starve; long branch becomes critical path | Produce more leaves if real work permits |
| Assuming work-stealing splits a heavy leaf itself | It only steals unstarted tasks | Decompose the leaf if possible |
| Treating `Runtime.availableProcessors()` as guaranteed running threads | Container quotas and resources affect actual CPU | Measure real CPU; treat target parallelism as config |
| Forking both branches and waiting without computing | Adds unnecessary overhead | Try forking one branch and computing the other |
| Splitting by item count when cost is heavily skewed | Branches have vastly unequal work | Prefix sums / estimated cost |
| Computing a cost model heavier than the actual work | Preprocessing destroys speedup | Use a cheap proxy or count split |
| Forgetting `hi-lo<=1` when budget is too small | Risks infinite splitting / empty branches | Proper base case |
| Sharing an `ArrayList` across all leaves | Not thread-safe; data race | Local results / disjoint ranges / concurrent collection |
| Assuming output order matches fork order | Scheduler gives no order guarantee | Combine structurally; sort if needed |
| Merging `double` and expecting bit-for-bit match with sequential | Floating-point is not strictly associative | Reduction structure / precision policy |
| Ignoring overflow in `int` sums | Wrong results even if atomic | `long`/`BigInteger` as required |
| Long blocking I/O on a CPU pool | Workers wait instead of doing useful work | Async I/O, bounded executor, or `managedBlock` when fitting |
| Reading `getStealCount()` as exact work done | Point-in-time estimate | Read alongside other metrics |
| Measuring `nanoTime` once and calling it a benchmark | JIT, GC, scheduler, and data create noise | JMH / warmup / multiple runs |
| Ignoring task exceptions/cancellation | Partial work/side effects may linger | Error policy, cooperative stopping |
| Creating a new pool per tiny request | Unnecessary management and isolation cost | Properly lifecycle-managed pool |
| Confusing grain with `ConcurrentHashMap`'s `parallelismThreshold` | Two different APIs | Focus on leaf budget in `RecursiveTask` |

## 23. Exercises and Solutions

**Exercise 1 — Too Fine:** You have 256 elements performing simple addition. Compare leaf/internal node counts for `grain=1` vs. `grain=64`. What can increase overhead? Can you automatically conclude `grain=64` runs faster?

**Exercise 2 — Cost Skew:** Given `costs={10,1,1,1,1,1,1,1}`, split by item midpoint and then by cost. Explain the difference and which element remains the critical path.

**Exercise 3 — Adaptive Budget:** With `n=100`, pool target parallelism=2, and `trialFactor=4`, compute target leaf count and initial grain. Why is this only a first benchmark candidate?

**Exercise 4 — Pure Reduction:** For range `1..16`, write a `RecursiveTask` returning `long`. Fork one side, compute the other, and join; test that the result equals 136.

**Exercise 5 — Empty Range:** Test `[0,0)` and `[0,1)`. Which base case prevents infinite recursion if threshold is 0? Should `threshold<=0` be rejected or handled by a separate stopping condition?

**Exercise 6 — Precision:** Use `[1e16,1,-1e16,1]`. Explain why sequential yields `1.0` and balanced pairing yields `0.0` despite zero data races.

**Exercise 7 — Blocking I/O:** Each leaf makes a synchronous 2-second HTTP request. Why can lowering grain tie up common pool workers and overload downstream? Propose a better concurrency/rate/timeout design.

### 23.1. Java Solution for Exercise 4

Save **`ForkJoinGrainPractice.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.atomic.AtomicInteger;

public class ForkJoinGrainPractice {
    static class Sum extends RecursiveTask<Long> {
        final int lo, hi, grain;
        final AtomicInteger leaves;

        Sum(int lo, int hi, int grain, AtomicInteger leaves) {
            this.lo = lo;
            this.hi = hi;
            this.grain = grain;
            this.leaves = leaves;
        }

        @Override
        protected Long compute() {
            if (hi - lo <= grain) {
                leaves.incrementAndGet();
                long result = 0L;
                for (int x = lo; x < hi; x++) {
                    result += x;
                }
                return result;
            }

            int mid = lo + (hi - lo) / 2;
            Sum left = new Sum(lo, mid, grain, leaves);
            Sum right = new Sum(mid, hi, grain, leaves);
            left.fork();
            long rightSum = right.compute();
            return left.join() + rightSum;
        }
    }

    public static void main(String[] args) {
        AtomicInteger leafCount = new AtomicInteger();
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            long sum = pool.invoke(
                    new Sum(1, 17, 4, leafCount));

            System.out.println("sum = " + sum);
            System.out.println("leaves = " + leafCount.get());
            System.out.println("matches = " + (sum == 136L));
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ForkJoinGrainPractice.java
java ForkJoinGrainPractice
```

```text
sum = 136
leaves = 4
matches = true
```

Short answers:

- Exercise 1: 256 leaves and 255 internal nodes vs. 4 leaves and 3 internal nodes; more tasks mean more overhead, **with no speed conclusion until benchmarked**.
- Exercise 2: by count it is 13/4, by cost it is 10/7; the cost-10 item still cannot be split further if indivisible.
- Exercise 3: `targetLeaves=8`, `grain=ceil(100/8)=13`; tune after profiling and benchmarking.
- Exercise 5: handle lengths 0/1 with proper identity and reject invalid thresholds; never let one item split into endless 0/1 ranges.
- Exercise 6: floating-point rounding depends on merge order.
- Exercise 7: use an async client or bounded I/O executor, deadlines, and connection/rate policies; `managedBlock` only helps with a valid blocker contract and does not guarantee solving all blocking.

## 24. Production Review Checklist

- Have I identified the **actual unit of work** and which variable correlates with CPU time?
- Are element costs roughly uniform? If not, do I need a cost-based splitter or special handling for heavy items?
- Do I have proper base cases for empty/singleton ranges and `threshold<=0`?
- Have I avoided creating a task for every tiny calculation?
- Have I created enough leaves to give workers stealing opportunities without bloating queues/task counts?
- Are `fork`, `compute`, and `join` in proper order with no circular dependencies?
- Is input data immutable or read-only throughout execution? Do leaves write to disjoint regions?
- Is the reducer valid if the tree merges in a different order than sequential? Is there floating-point drift or overflow risk?
- Does any shared accumulator/lock cause contention and defeat parallelism?
- Have I measured on **skewed data** as well as balanced inputs, rather than only uniform random numbers?
- Do benchmarks include warmup, multiple iterations, and separation of setup from real computation?
- Are CPU, allocations, GC, latency, and tail latency measured rather than a single total runtime number?
- If the workload is blocking I/O, have I considered a different design instead of shrinking grain on the common pool?
- Am I managing pool lifecycles properly, cleaning up custom pools without shutting down shared resources?
- Are `getStealCount/getQueuedTaskCount` metrics treated as estimates?
- Have exceptions and cancellation been tested? Does code avoid assuming all branches definitely stop immediately when the root fails?
- Is it clearly stated that **grain heuristics are not JDK-mandated constants**, and measurements depend on CPU/JDK/container/GC?
- Do examples use current `java.util.concurrent` APIs suitable for Java 17+ without relying on obsolete techniques?

## 25. Official, Currently Applicable Java Documentation

- Oracle Java SE 26 — `ForkJoinTask`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html
- Oracle Java SE 26 — `ForkJoinPool`, work-stealing, `managedBlock`, metrics, and pool lifecycle: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- Oracle Java SE 26 — `RecursiveTask<V>`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveTask.html
- Oracle Java SE 26 — `RecursiveAction`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveAction.html
- Oracle Java SE 26 — `ExecutorService`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Oracle Java SE 26 — `ForkJoinPool.ManagedBlocker`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html
- OpenJDK JMH project — current Java benchmarking framework: https://github.com/openjdk/jmh
- OpenJDK JFR documentation — JVM monitoring/profiling tooling: https://openjdk.org/jeps/328

**Remember:** choose Fork/Join granularity by **actual leaf cost**, not merely **element count**. Overly fine granularity wastes scheduling/allocation overhead; overly coarse granularity yields too few tasks and long critical paths. For uneven costs, a simple cost model and estimated-work split points help balance load, yet the cost model itself has cost and does not replace profiling. Keep `fork`/`compute`/`join` clean, state safe, reductions valid, avoid blocking I/O on CPU pools, and verify on real workloads before calling any threshold "optimal."