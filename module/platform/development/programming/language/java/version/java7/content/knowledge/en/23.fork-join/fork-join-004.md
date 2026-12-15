# Designing compute with Clear Stopping Conditions — Fork/Join in Java

## 1. Why Are Stopping Conditions the Most Important Part of Fork/Join?

Fork/Join is a model that divides a large problem into independent subproblems, processes them on a `ForkJoinPool`, and combines the results. Unlike a sequential `for` loop, a `compute()` call can spawn additional child tasks. Therefore, if a stopping condition is missing or splitting fails to shrink the problem, the system can:

- Recurse endlessly and trigger a `StackOverflowError`.
- Create far too many `ForkJoinTask`s, increasing scheduling overhead, memory allocation, and GC pressure.
- Double-process or skip elements due to faulty range splitting.
- Wait on a circular task dependency that never completes.
- Return wrong results because the base case overlooks empty or all-negative arrays.
- Run slower than sequential execution if each piece of work is too tiny.

**A well-designed `compute()` must prove three things:** (1) When do we **stop splitting**? (2) If not yet stopped, does every step actually **move closer to the stopping point**? (3) Do the leaf results and combine step **preserve the problem's semantics**?

~~~text
compute([lo, hi))
      |
      v
n = hi - lo
      |
      +-- n <= threshold --> base case --> compute directly --> return
      |
      +-- n > threshold --> mid = lo + n / 2
                               |
                      +--------+--------+
                      |                 |
                [lo, mid)           [mid, hi)
                      |                 |
                   compute            compute
                      |                 |
                      +--------+--------+
                               |
                        combine results
                               |
                             return
~~~

**Version context:** `ForkJoinPool`, `RecursiveTask<V>`, and `RecursiveAction` date from Java 7 and remain supported. This lesson prioritizes **Java 17+** examples compilable with `javac --release 17`, cross-checked against current contracts in **Oracle Java SE 26**. Content is not built on deprecated or legacy APIs.

**Verification:** All 13 standalone programs below compiled with `javac -encoding UTF-8 --release 17` and ran on JDK 17. Stdout outputs reflect verified values; thread order or worker names are never used to fix output.

### After This Lesson, You Should Be Able To

1. Distinguish `RecursiveTask<V>` (returns a result) from `RecursiveAction` (no return value).
2. Write `protected V compute()` or `protected void compute()` correctly.
3. Build base cases for size `0`, `1`, and `n <= threshold`.
4. Use half-open intervals `[lo, hi)` to avoid duplicating or dropping elements.
5. Maintain a progress invariant: **every subproblem is smaller than its parent** when splitting.
6. Validate `threshold > 0` and boundaries before submitting.
7. Use `fork` on one branch, `compute` on the other, then `join`.
8. Use `invokeAll` for `RecursiveAction` where appropriate.
9. Choose base-case results and combine operations matching sums, counts, maximums, and products.
10. Handle empty inputs without defaulting to `0` as the maximum of negative numbers.
11. Understand how threshold affects leaf task counts and overhead.
12. Manage `ForkJoinPool`, exceptions, blocking, shared state, and shutdown.

## 2. Core Components of Fork/Join

| Component | Role |
| --- | --- |
| `ForkJoinPool` | Executor using a **work-stealing** strategy to process many ForkJoinTasks |
| `ForkJoinTask<V>` | Base class for tasks that can be forked, joined, and invoked |
| `RecursiveTask<V>` | Implement `compute()` returning a result of type `V` |
| `RecursiveAction` | Implement `compute()` with no return value, used for controlled side-effect operations |
| `fork()` | Schedules a subtask to execute asynchronously in the running pool |
| `join()` | Waits for subtask completion and retrieves the result, or propagates unchecked errors |
| `compute()` | Method **you define** containing base case, split, and combine |
| `ForkJoinPool.invoke(task)` | Submits the root task and awaits the result |
| `ForkJoinPool.submit(task)` | Submits the root task, returning a Future/task handle to await later |
| `invokeAll(left,right)` | Schedules and awaits multiple subtasks, convenient for `RecursiveAction` |

Structural example:

~~~java
static final class MyTask extends RecursiveTask<Long> {
    @Override
    protected Long compute() {
        // 1. Measure work size.
        // 2. Base case: compute directly and return.
        // 3. If not stopped: split into 2 smaller parts.
        // 4. Fork one branch, compute the other, join.
        // 5. Combine results and return.
        throw new UnsupportedOperationException(
                "This is only an illustrative skeleton");
    }
}
~~~

This is an **illustrative skeleton**, not a runnable program; complete examples with real code follow in subsequent sections.

### 2.1. What Does Work-Stealing Solve?

Workers in a `ForkJoinPool` can take work from another worker's queue when idle, helping balance forked subtasks. However, the pool **does not automatically know** at which index to split an array, what threshold to pick, or what the business stopping condition is. All of that is the responsibility of `compute()`.

Fork/Join is best suited when a task splits into relatively independent computational parts. It is **not** a good default choice for blocking I/O, waiting on databases, or prolonged network calls.

Sources: [ForkJoinPool Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html), [ForkJoinTask Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html).

## 3. Contract of a Terminating compute

Let us describe an array-segment task by:

~~~text
Task(array, lo, hi, threshold)

Invariants:
    0 <= lo <= hi <= array.length
    threshold >= 1

Progress measure:
    n = hi - lo

Base case:
    n <= threshold
    -> process segment [lo, hi) sequentially
    -> create no further subtasks

Recursive case:
    n > threshold
    mid = lo + n / 2
    create [lo, mid) and [mid, hi)

Postcondition:
    combining both parts yields the result for the entire segment
~~~

### 3.1. Why Use Half-Open Intervals?

The interval `[lo, hi)` includes indices `lo, lo+1, …, hi-1` and **excludes `hi`**. Advantages:

- Element count is `hi - lo`.
- An empty array is represented by `lo == hi`.
- The whole array is `[0, array.length)`.
- Splitting at `mid` yields `[lo, mid)` and `[mid, hi)`.
- The two segments do not overlap and omit no element.
- The leaf loop writes cleanly as `for (int i = lo; i < hi; i++)`.

Example with a 7-element array:

~~~text
Index:        0  1  2  3  4  5  6
Values:       A  B  C  D  E  F  G

Root: [0,7)         n=7
    mid = 0 + 7/2 = 3
    left  [0,3)     A B C
    right [3,7)     D E F G

If threshold=3:
    [0,3) is a leaf (3 elements)
    [3,7) still has 4 elements -> split further
        [3,5) D E
        [5,7) F G
~~~

Do not pair `[lo, mid]` with `[mid, hi]` when both are closed; index `mid` would be processed **twice**. Do not recurse on `[lo, hi)` unchanged, since size does not decrease.

### 3.2. Proving Progress

Assume `threshold >= 1` and we are in the recursive case:

- `n = hi - lo > threshold >= 1`, so `n >= 2`.
- `mid = lo + n / 2` using integer division.
- Since `1 <= n/2 < n`, it follows that `lo < mid < hi`.
- `leftLength = mid - lo` and `rightLength = hi - mid` **are both greater than 0 and strictly less than n**.
- Because sizes are non-negative integers that strictly decrease, after finitely many splits we reach `n <= threshold`.

This is a simple **termination argument** that is very helpful during code review. If `threshold=0` is chosen and `n=1` continues splitting, `mid=lo`, leaving one branch still of length 1; progress is no longer guaranteed. Therefore, **validate a positive threshold** rather than writing a check just for show.

### 3.3. Why Compute mid as lo + n/2?

Prefer:

~~~java
int n = hi - lo;
int mid = lo + n / 2;
~~~

over:

~~~java
int mid = (lo + hi) / 2;
~~~

For large integer indices, `lo + hi` can exceed `int` bounds; `lo + (hi-lo)/2` avoids adding two large numbers directly when the input satisfies valid range bounds.

### 3.4. A Base Case Is More Than a Single if

For a base case to be correct, it must simultaneously:

1. Have a condition guaranteeing termination (**e.g., `n <= threshold`**).
2. Perform accurate sequential work for that segment.
3. Produce the right neutral/boundary result when the segment is empty.
4. `return` immediately without accidentally falling through into the split branch.
5. Not `fork` child tasks once small enough.
6. Not depend on thread ordering or shared mutable variables unless synchronized.

## 4. Example 1 — Summing with RecursiveTask and a Clear Base Case

A summation problem fits well because:

- The array splits into independent segments.
- The sum of a segment equals the sum of its two subsegments.
- The base case for an empty segment is `0`.
- `long` can be used to reduce overflow risk compared to `int`.
- Counting **leaf tasks** and **split tasks** is straightforward.

Create `SumBaseCaseDemo.java`:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class SumBaseCaseDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;
        final AtomicInteger leaves, splits;

        SumTask(
                int[] a, int lo, int hi, int threshold,
                AtomicInteger leaves, AtomicInteger splits) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
            this.leaves = leaves;
            this.splits = splits;
        }

        @Override
        protected Long compute() {
            int size = hi - lo;

            if (size <= threshold) {
                leaves.incrementAndGet();
                long sum = 0;
                for (int i = lo; i < hi; i++) {
                    sum = Math.addExact(sum, a[i]);
                }
                return sum;
            }

            splits.incrementAndGet();
            int mid = lo + size / 2;

            SumTask left = new SumTask(
                    a, lo, mid, threshold, leaves, splits);
            SumTask right = new SumTask(
                    a, mid, hi, threshold, leaves, splits);

            left.fork();
            long rightSum = right.compute();

            return Math.addExact(left.join(), rightSum);
        }
    }

    public static void main(String[] args) {
        int[] data = {4, -2, 7, 5, 1, -3, 8};
        AtomicInteger leaves = new AtomicInteger();
        AtomicInteger splits = new AtomicInteger();
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            long sum = pool.invoke(new SumTask(
                    data, 0, data.length, 3, leaves, splits));

            System.out.println("sum=" + sum);
            System.out.println("leaves=" + leaves.get());
            System.out.println("splits=" + splits.get());
            System.out.println("nodes=" +
                    (leaves.get() + splits.get()));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SumBaseCaseDemo.java
java SumBaseCaseDemo
~~~

Verified stdout:

~~~text
sum=20
leaves=3
splits=2
nodes=5
~~~

### 4.1. Explaining the Task Tree

With seven elements and threshold = 3:

~~~text
             [0,7)              (split #1)
             /   \
        [0,3)     [3,7)         (split #2 at [3,7))
          |        /    \
         leaf   [3,5)  [5,7)
                   |      |
                  leaf   leaf

Total: 3 leaves, 2 splits, 5 task nodes.
~~~

- `if (size <= threshold)` is the **base case**, stopping splitting below the threshold.
- `mid` partitions into two disjoint segments, ensuring progress.
- `left.fork()` schedules the left branch in the pool.
- `right.compute()` executes the right branch **directly on the current worker**, without submitting a separate Future.
- `left.join()` awaits the result from the left branch.
- `Math.addExact` signals `ArithmeticException` if the `long` sum overflows rather than silently returning an overflowed value.
- `AtomicInteger` here is **only for measuring the task tree in the demo**; production code can omit counters to avoid contention.

**Do not confuse:** `compute()` is *overridden* to define the work; `right.compute()` is a direct method call, **not** a `fork()` call. The common rule is **fork one branch, directly compute the other, then join**.

### 4.2. Why Not Fork Both and Join Immediately?

You could use `invokeAll(left,right)` or fork both, yet if the parent task simply needs to compute one branch on the same worker, `left.fork(); right.compute(); left.join()` often avoids some queuing overhead. This is an **idiom**, not a mandatory requirement or a guarantee of always being faster.

Javadoc notes that subtasks with `join` dependencies should be joined in an appropriate order, avoiding dependency cycles. Do not mechanically write `left.fork(); left.join(); right.compute();` expecting both branches to run in parallel.

## 5. Base Cases for Empty Data, Single Elements, and Threshold Boundaries

An algorithm tested only on large arrays can hide bugs at boundary inputs:

| Size n | Threshold = 3 | Expectation |
| --- | --- | --- |
| 0 | n <= 3 | Do not access a[0]; return the empty-set result |
| 1 | n <= 3 | Process the single element |
| 3 | n <= 3 | Do not split; process directly |
| 4 | n > 3 | Split into 2 and 2 |
| 5 | n > 3 | Split into 2 and 3 |
| 7 | n > 3 | Split into 3 and 4; the 4-element branch splits further |

Not every problem uses `0` as the empty-set result. Sum/count use `0`; product uses `1`; finding maximum on an empty sequence should represent **no value present** instead of unconditionally returning `0`.

## 6. Example 2 — Thoroughly Testing Boundary Cases

Create `RangeEdgeCasesDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class RangeEdgeCasesDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;

        SumTask(int[] a, int lo, int hi, int threshold) {
            this.a = Objects.requireNonNull(a);
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;

            if (threshold < 1) {
                throw new IllegalArgumentException(
                        "threshold must be positive");
            }
            if (lo < 0 || lo > hi || hi > a.length) {
                throw new IndexOutOfBoundsException("invalid range");
            }
        }

        @Override
        protected Long compute() {
            int length = hi - lo;
            if (length <= threshold) {
                long result = 0;
                for (int i = lo; i < hi; i++) {
                    result += a[i];
                }
                return result;
            }

            int mid = lo + length / 2;
            SumTask left = new SumTask(a, lo, mid, threshold);
            SumTask right = new SumTask(a, mid, hi, threshold);

            left.fork();
            long rightValue = right.compute();
            return left.join() + rightValue;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            System.out.println("empty=" +
                    pool.invoke(new SumTask(
                            new int[]{}, 0, 0, 3)));
            System.out.println("single=" +
                    pool.invoke(new SumTask(
                            new int[]{9}, 0, 1, 3)));
            System.out.println("equalThreshold=" +
                    pool.invoke(new SumTask(
                            new int[]{1, 2, 3}, 0, 3, 3)));
            System.out.println("aboveThreshold=" +
                    pool.invoke(new SumTask(
                            new int[]{1, 2, 3, 4}, 0, 4, 3)));
            System.out.println("oddLength=" +
                    pool.invoke(new SumTask(
                            new int[]{1, 2, 3, 4, 5}, 0, 5, 3)));
            System.out.println("negatives=" +
                    pool.invoke(new SumTask(
                            new int[]{-10, 2, -3}, 0, 3, 3)));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 RangeEdgeCasesDemo.java
java RangeEdgeCasesDemo
~~~

Stdout:

~~~text
empty=0
single=9
equalThreshold=6
aboveThreshold=10
oddLength=15
negatives=-11
~~~

The empty slice `[0,0)` does not run the loop; the empty sum is 0. Odd-length arrays still split as evenly as possible via integer division. The condition `threshold < 1` is rejected in the constructor so no input can cause improper progress in the recursive case.

**Note on overflow:** The boundary example uses `long` with regular addition. When the result must never overflow `long`, use `Math.addExact` as in the first example and fail on overflow, or choose `BigInteger` if values can be very large.

## 7. Proving Recursion Terminates with Leaf/Split Statistics

Adding an invariant check inside `compute()` is very helpful:

~~~java
if (!(lo < mid && mid < hi)) {
    throw new AssertionError("split failed to progress");
}
~~~

This snippet sits inside the **recursive case** with `mid` computed and `threshold > 0`. If the invariant is violated, do not keep creating children. Even after proving the formula and validating input, an assertion acts as a defensive/testing safeguard, not a substitute for sound design.

For a full binary split where every internal node has exactly two children: if there are `L` leaf tasks, there are `L - 1` internal splits and `2L - 1` total tasks. Leaf count depends on data size and threshold.

### 7.1. Example 3 — Counting Leaves and Splits by n

Create `TerminationCountDemo.java`:

~~~java
import java.util.concurrent.*;

public class TerminationCountDemo {
    record Stats(int leaves, int splits) {}

    static final class CountTask extends RecursiveTask<Stats> {
        final int lo, hi, threshold;

        CountTask(int lo, int hi, int threshold) {
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Stats compute() {
            int size = hi - lo;

            if (size <= threshold) {
                return new Stats(1, 0);
            }

            int mid = lo + size / 2;
            if (!(lo < mid && mid < hi)) {
                throw new AssertionError(
                        "split failed to progress");
            }

            CountTask left =
                    new CountTask(lo, mid, threshold);
            CountTask right =
                    new CountTask(mid, hi, threshold);

            left.fork();
            Stats rs = right.compute();
            Stats ls = left.join();

            return new Stats(
                    ls.leaves() + rs.leaves(),
                    ls.splits() + rs.splits() + 1);
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            for (int size : new int[]{0, 1, 2, 3, 4, 7}) {
                Stats stats = pool.invoke(
                        new CountTask(0, size, 2));
                System.out.println(
                        "n=" + size
                        + " leaves=" + stats.leaves()
                        + " splits=" + stats.splits());
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 TerminationCountDemo.java
java TerminationCountDemo
~~~

Stdout:

~~~text
n=0 leaves=1 splits=0
n=1 leaves=1 splits=0
n=2 leaves=1 splits=0
n=3 leaves=2 splits=1
n=4 leaves=2 splits=1
n=7 leaves=4 splits=3
~~~

**Why does n=0 have 1 leaf?** We still instantiate **one root task** with an empty range. The root creates no children and executes the base case itself, so the *leaf task* count is 1 despite having zero elements. This counts **tasks**, not data elements.

The example uses `record Stats` (available since Java 16, supported on Java 17) to combine counts without shared mutable counters. Each branch returns a `Stats`, and the parent combines after joining. This demonstrates the `RecursiveTask<V>` contract while avoiding result race conditions.

## 8. How to Choose a Threshold That Is Both Correct and Performant?

**Threshold** is the cutoff for switching from splitting tasks to sequential execution in a leaf:

~~~java
if (hi - lo <= threshold) {
    return sequentialCalculation();
}
~~~

When the threshold is too small:

- Too many tasks, objects, and fork/join cycles.
- The CPU can spend more time scheduling than computing.
- Task queue/work-stealing overhead and GC rise.
- Deeper recursion adds memory and cache pressure.

When the threshold is too large:

- Too few tasks for workers to pick up.
- Large chunks are not split evenly, making load balancing difficult.
- One worker can end up doing most of the work while others sit idle.

**There is no fixed threshold that is always best** across all CPUs and algorithms. It depends on element count, per-element cost, cache locality, combine cost, core count, parallelism, invocation frequency, and pool activity. Measure on real data.

`ForkJoinTask` Javadoc very roughly suggests an ideal task performs more than 100 and fewer than 10,000 basic operations. This is a **heuristic**, not a hard rule or an element count applicable to every algorithm.

### 8.1. Sensible Optimization Order

1. Ensure the base case is **correct** and guaranteed to terminate.
2. Verify a sequential baseline.
3. Choose a **positive** initial threshold large enough for meaningful leaf work.
4. Measure total time, throughput, allocations, and CPU.
5. Test different thresholds on both small and large datasets.
6. Do not benchmark by printing logs inside `compute`; I/O skews results.
7. Test across various core counts and realistic loads.
8. When the dataset is very small, consider **not running in parallel** because overhead may outweigh gains.

## 9. Example 4 — Threshold Determines Leaf Task Count

With `n=1024` and even halving, thresholds 1, 16, and 128 produce vastly different leaf counts even though the sum stays unchanged.

Create `ThresholdTuningDemo.java`:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ThresholdTuningDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;
        final AtomicInteger leaves;

        SumTask(
                int[] a, int lo, int hi,
                int threshold, AtomicInteger leaves) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
            this.leaves = leaves;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= threshold) {
                leaves.incrementAndGet();
                long s = 0;
                for (int i = lo; i < hi; i++) {
                    s += a[i];
                }
                return s;
            }

            int mid = lo + n / 2;
            SumTask left = new SumTask(
                    a, lo, mid, threshold, leaves);
            left.fork();

            return new SumTask(
                    a, mid, hi, threshold, leaves).compute()
                    + left.join();
        }
    }

    public static void main(String[] args) {
        int[] a = new int[1024];
        for (int i = 0; i < a.length; i++) {
            a[i] = i + 1;
        }

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            for (int threshold : new int[]{1, 16, 128}) {
                AtomicInteger leaves = new AtomicInteger();
                long total = pool.invoke(new SumTask(
                        a, 0, a.length, threshold, leaves));
                System.out.println(
                        "threshold=" + threshold
                        + " leaves=" + leaves.get()
                        + " sum=" + total);
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ThresholdTuningDemo.java
java ThresholdTuningDemo
~~~

Stdout:

~~~text
threshold=1 leaves=1024 sum=524800
threshold=16 leaves=64 sum=524800
threshold=128 leaves=8 sum=524800
~~~

**Key takeaway:** For this input and splitting algorithm, leaf count is a property of the decomposition tree, not a number determined by worker scheduling. However, **runtime duration** can vary across machines and runs; the demo intentionally omits hard timings in output so it does not claim which threshold is fastest.

`AtomicInteger` is used for measurement, not for accumulating the sum. Each task returns its own value and the parent combines, keeping a shared counter from becoming the main algorithm's bottleneck.

## 10. RecursiveTask: Choosing the Right Combine Operation for the Problem

Not every problem sums numbers. When designing `compute`, explicitly define:

| Problem | Base Case on Empty Segment | Combine Two Branches |
| --- | --- | --- |
| Integer sum | `0` | `left + right` |
| Count elements matching predicate | `0` | `leftCount + rightCount` |
| Product | `1` | `leftProduct * rightProduct` |
| Maximum | No max on empty set | `max(left,right)` if both have values |
| Minimum | No min on empty set | `min(left,right)` if both have values |
| Merge sort | Empty/1-element segment already sorted | Merge two sorted halves |
| Array transformation | No return value needed | Each branch writes a disjoint region |

A common bug is using `0` as the identity for **max**. If an array contains only negative numbers, `max(0,-3)` returns 0 even though 0 is absent from the array. Either reject empty inputs or return `OptionalInt.empty()` for empty sets.

## 11. Example 5 — Counting Elements with RecursiveTask<Long>

Create `CountMatchesDemo.java`:

~~~java
import java.util.concurrent.*;

public class CountMatchesDemo {
    static final class Task extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, needle, threshold;

        Task(
                int[] a, int lo, int hi,
                int needle, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.needle = needle;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;

            if (n <= threshold) {
                long count = 0;
                for (int i = lo; i < hi; i++) {
                    if (a[i] == needle) {
                        count++;
                    }
                }
                return count;
            }

            int mid = lo + n / 2;
            Task left = new Task(
                    a, lo, mid, needle, threshold);
            left.fork();

            long right = new Task(
                    a, mid, hi, needle, threshold).compute();

            return left.join() + right;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int[] data = {0, 1, 0, 1, 2, 1, 3, 1, 4, 1};

            System.out.println("ones=" +
                    pool.invoke(new Task(
                            data, 0, data.length, 1, 3)));
            System.out.println("zeroes=" +
                    pool.invoke(new Task(
                            data, 0, data.length, 0, 3)));
            System.out.println("missing=" +
                    pool.invoke(new Task(
                            data, 0, data.length, 999, 3)));
            System.out.println("empty=" +
                    pool.invoke(new Task(
                            new int[0], 0, 0, 1, 3)));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CountMatchesDemo.java
java CountMatchesDemo
~~~

Stdout:

~~~text
ones=5
zeroes=2
missing=0
empty=0
~~~

The base case does not rely on threads; it only inspects `[lo,hi)`. Segments are disjoint, so every element is checked exactly once. Match counts use `long`; for massive data, check overflow. With CPU-expensive predicates, distributing work can help; for a trivial comparison, fork/join overhead easily exceeds gains on small inputs.

## 12. RecursiveAction: compute Returns void Yet Still Requires a Base Case

`RecursiveAction` fits when a task processes data **in place** without needing to return a value, for instance:

- Transforming each element of an independent array region.
- Normalizing data blocks.
- In-place divide-and-conquer sorting.
- Applying an operation affecting only the data region owned by the task.

For `RecursiveAction`, the signature is:

~~~java
@Override
protected void compute() {
    if (enoughSmall()) {
        performSequentialWork();
        return;  // Void base case must still return.
    }
    // Split work and coordinate subtasks.
}
~~~

This is an illustrative skeleton; placeholder methods must be defined in a real class. Never split the same data region across multiple tasks that overwrite each other. For arrays, each task should receive **non-overlapping** index intervals.

## 13. Example 6 — RecursiveAction Doubling Each Element

Create `ActionTransformDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class ActionTransformDemo {
    static final class DoubleTask extends RecursiveAction {
        final int[] a;
        final int lo, hi, threshold;

        DoubleTask(
                int[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected void compute() {
            int n = hi - lo;

            if (n <= threshold) {
                for (int i = lo; i < hi; i++) {
                    a[i] = Math.multiplyExact(a[i], 2);
                }
                return;
            }

            int mid = lo + n / 2;
            invokeAll(
                    new DoubleTask(a, lo, mid, threshold),
                    new DoubleTask(a, mid, hi, threshold));
        }
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7};
        int[] empty = {};

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            pool.invoke(new DoubleTask(
                    a, 0, a.length, 2));
            pool.invoke(new DoubleTask(
                    empty, 0, empty.length, 2));

            System.out.println("doubled=" +
                    Arrays.toString(a));
            System.out.println("empty=" +
                    Arrays.toString(empty));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ActionTransformDemo.java
java ActionTransformDemo
~~~

Stdout:

~~~text
doubled=[2, 4, 6, 8, 10, 12, 14]
empty=[]
~~~

**Why is there no write data race?** Subtasks operate on **disjoint** intervals `[lo,mid)` and `[mid,hi)`; no two tasks write the same `a[i]`. The parent calls `invokeAll`, waiting for children to complete before returning; main prints only after `pool.invoke`.

**Note:** On multiplication overflow, `Math.multiplyExact` throws an exception, and if some branches already modified part of the array before the error, data will **not roll back automatically**. Fork/Join does not provide transactions. If atomic updates are needed, write to a separate buffer and publish only after everything succeeds.

## 14. Handling Empty Sequences Properly in Maximum Problems

The sum of an empty set is normally defined as 0. However, the **maximum of an empty set is undefined**. Using `0` as a sentinel causes bugs on arrays of negative numbers.

A safe approach is representing a result that **may not exist** using `OptionalInt`:

~~~text
[ ]                -> OptionalInt.empty()
[-10, -3, -25]     -> OptionalInt.of(-3)
[42]               -> OptionalInt.of(42)

Combine:
empty + X -> X
X + empty -> X
Some(a) + Some(b) -> Some(max(a,b))
~~~

## 15. Example 7 — Maximum with OptionalInt

Create `ParallelMaxDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class ParallelMaxDemo {
    static final class MaxTask
            extends RecursiveTask<OptionalInt> {
        final int[] a;
        final int lo, hi, threshold;

        MaxTask(int[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected OptionalInt compute() {
            int n = hi - lo;

            if (n <= threshold) {
                if (n == 0) {
                    return OptionalInt.empty();
                }

                int max = a[lo];
                for (int i = lo + 1; i < hi; i++) {
                    max = Math.max(max, a[i]);
                }
                return OptionalInt.of(max);
            }

            int mid = lo + n / 2;
            MaxTask left =
                    new MaxTask(a, lo, mid, threshold);
            left.fork();

            OptionalInt right =
                    new MaxTask(a, mid, hi, threshold).compute();
            OptionalInt l = left.join();

            if (l.isEmpty()) {
                return right;
            }
            if (right.isEmpty()) {
                return l;
            }

            return OptionalInt.of(
                    Math.max(l.getAsInt(), right.getAsInt()));
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int[] negative = {-10, -3, -25, -4, -9};

            System.out.println("negativeMax=" +
                    pool.invoke(new MaxTask(
                            negative, 0, negative.length, 2))
                            .orElseThrow());

            System.out.println("emptyPresent=" +
                    pool.invoke(new MaxTask(
                            new int[0], 0, 0, 2))
                            .isPresent());

            System.out.println("singleton=" +
                    pool.invoke(new MaxTask(
                            new int[]{42}, 0, 1, 2))
                            .orElseThrow());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ParallelMaxDemo.java
java ParallelMaxDemo
~~~

Stdout:

~~~text
negativeMax=-3
emptyPresent=false
singleton=42
~~~

**Key point:** Problem size only decides **when to stop**, whereas the **combine operator** determines correctness. A `compute` with a terminating base case that uses the wrong identity in combine will still return wrong results.

## 16. Product Problem: Using BigInteger to Avoid Integer Overflow

Factorial `n!` is the product `1 × 2 × … × n`, with `0! = 1`. Both `int` and `long` overflow quickly. With `BigInteger`, we can split the product range and combine using `multiply`.

~~~text
factorial(10)
= product([1,11))
= product([1,6)) × product([6,11))

Base case [lo,hi) with hi-lo <= 3:
    product = BigInteger.ONE
    for i in [lo,hi): product *= i
~~~

Stopping at threshold 3 means multiplying at most three numbers directly, with no infinite recursion.

## 17. Example 8 — Factorial with RecursiveTask<BigInteger>

Create `FactorialProductDemo.java`:

~~~java
import java.math.*;
import java.util.concurrent.*;

public class FactorialProductDemo {
    static final class ProductTask
            extends RecursiveTask<BigInteger> {
        final int lo, hi, threshold;

        ProductTask(int lo, int hi, int threshold) {
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected BigInteger compute() {
            int n = hi - lo;

            if (n <= threshold) {
                BigInteger product = BigInteger.ONE;
                for (int i = lo; i < hi; i++) {
                    product = product.multiply(
                            BigInteger.valueOf(i));
                }
                return product;
            }

            int mid = lo + n / 2;
            ProductTask left =
                    new ProductTask(lo, mid, threshold);
            left.fork();

            BigInteger right =
                    new ProductTask(mid, hi, threshold).compute();

            return left.join().multiply(right);
        }
    }

    static BigInteger factorial(int n, ForkJoinPool pool) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
        return pool.invoke(new ProductTask(1, n + 1, 3));
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            System.out.println("factorial0=" +
                    factorial(0, pool));
            System.out.println("factorial1=" +
                    factorial(1, pool));
            System.out.println("factorial10=" +
                    factorial(10, pool));
            System.out.println("factorial20=" +
                    factorial(20, pool));

            boolean negativeRejected = false;
            try {
                factorial(-1, pool);
            } catch (IllegalArgumentException e) {
                negativeRejected = true;
            }
            System.out.println("negativeRejected=" +
                    negativeRejected);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 FactorialProductDemo.java
java FactorialProductDemo
~~~

Stdout:

~~~text
factorial0=1
factorial1=1
factorial10=3628800
factorial20=2432902008176640000
negativeRejected=true
~~~

**Why does `factorial(0)` return 1?** The interval `[1,1)` is empty; the leaf initializes product = `BigInteger.ONE` and the loop does not run. This is the **proper** identity element for multiplication.

**Illustrative limitation:** `n + 1` can overflow if `n == Integer.MAX_VALUE`, and huge factorials consume significant CPU/RAM. Production code must validate size limits and resource budgets so arbitrary inputs cannot trigger unbounded runtime or out-of-memory errors.

## 18. Merge Sort: Base Case Returns by Sorting Sequentially

In merge sort:

1. If the segment is small enough, call `Arrays.sort(array,lo,hi)`.
2. If large, split into two non-overlapping halves.
3. Sort both halves (possibly concurrently).
4. **Only after both have finished**, merge the two sorted halves.
5. Parent returns once the whole `[lo,hi)` segment is sorted.

Diagram:

~~~text
[7,2,9,1,0,-2,7,5]
          |
       split
      /     \
[7,2,9,1] [0,-2,7,5]
      \     /
     join + merge
          |
[-2,0,1,2,5,7,7,9]
~~~

Empty and single-element segments are **already sorted** and require no subtasks.

## 19. Example 9 — Merge Sort with RecursiveAction

Create `MergeSortBaseCaseDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class MergeSortBaseCaseDemo {
    static final class SortTask extends RecursiveAction {
        final int[] a, work;
        final int lo, hi, threshold;

        SortTask(
                int[] a, int[] work,
                int lo, int hi, int threshold) {
            this.a = a;
            this.work = work;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected void compute() {
            int n = hi - lo;

            if (n <= threshold) {
                Arrays.sort(a, lo, hi);
                return;
            }

            int mid = lo + n / 2;

            invokeAll(
                    new SortTask(
                            a, work, lo, mid, threshold),
                    new SortTask(
                            a, work, mid, hi, threshold));

            int i = lo;
            int j = mid;
            int k = lo;

            while (i < mid && j < hi) {
                work[k++] = (a[i] <= a[j])
                        ? a[i++]
                        : a[j++];
            }

            while (i < mid) {
                work[k++] = a[i++];
            }
            while (j < hi) {
                work[k++] = a[j++];
            }

            System.arraycopy(work, lo, a, lo, n);
        }
    }

    static void sort(int[] a, ForkJoinPool pool) {
        pool.invoke(new SortTask(
                a, new int[a.length], 0, a.length, 2));
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int[] values = {7, 2, 9, 1, 0, -2, 7, 5};
            int[] empty = {};
            int[] single = {42};

            sort(values, pool);
            sort(empty, pool);
            sort(single, pool);

            System.out.println("sorted=" +
                    Arrays.toString(values));
            System.out.println("empty=" +
                    Arrays.toString(empty));
            System.out.println("singleton=" +
                    Arrays.toString(single));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MergeSortBaseCaseDemo.java
java MergeSortBaseCaseDemo
~~~

Stdout:

~~~text
sorted=[-2, 0, 1, 2, 5, 7, 7, 9]
empty=[]
singleton=[42]
~~~

### 19.1. Why Can `work[]` Be Shared?

`work` is a shared **scratch array**, yet each subtask writes only into **its own index range** during merging. Sibling tasks at the same level have disjoint ranges `[lo,mid)` and `[mid,hi)`; only after `invokeAll` does the parent merge the larger segment. No two tasks concurrently write the same `work[k]` element under this structure.

If you changed the logic so two children merged/wrote into overlapping regions, sharing the array would become a data race. Arrays are not magically thread-safe; safety comes from **partitioning and joining**.

### 19.2. Memory and Performance

- Small segments use `Arrays.sort` to avoid creating unnecessary tasks.
- A scratch array of the input's length must be allocated; this is `O(n)` memory cost.
- Merging a segment must wait until both halves are sorted; merging early produces wrong results.
- Threshold 2 is **for clear tree-splitting demonstration**, not production optimization.
- For large primitive arrays, compare against `Arrays.parallelSort` (a current standard API) and benchmark before maintaining a custom complex merge sort.

## 20. Validate Threshold and Range Before compute

Some infinite-recursion bugs stem not from the sum formula, but from bad inputs:

- `threshold=0` or negative.
- `lo > hi` causing negative size so the base case might run as if empty.
- `hi > a.length` causing leaves to access out of bounds.
- `lo < 0` or parameters mismatched to the array.
- `array == null`.
- Wrong `mid` calculation making a subtask identical to its parent.
- Forking both tasks without joining or propagating errors.

A constructor guard validates before submitting the task to the pool, rather than letting a worker thread discover the bug deep in the tree.

## 21. Example 10 — Rejecting Invalid Thresholds and Ranges

Create `ThresholdGuardDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class ThresholdGuardDemo {
    static final class Task extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;

        Task(int[] a, int lo, int hi, int threshold) {
            this.a = Objects.requireNonNull(a);
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;

            if (threshold < 1) {
                throw new IllegalArgumentException(
                        "threshold must be positive");
            }
            if (lo < 0 || hi < lo || hi > a.length) {
                throw new IndexOutOfBoundsException(
                        "invalid range");
            }
        }

        @Override
        protected Long compute() {
            int n = hi - lo;

            if (n <= threshold) {
                long s = 0;
                for (int i = lo; i < hi; i++) {
                    s += a[i];
                }
                return s;
            }

            int mid = lo + n / 2;
            if (!(lo < mid && mid < hi)) {
                throw new AssertionError(
                        "nondecreasing subproblem");
            }

            Task left = new Task(a, lo, mid, threshold);
            left.fork();

            return new Task(
                    a, mid, hi, threshold).compute()
                    + left.join();
        }
    }

    public static void main(String[] args) {
        boolean thresholdRejected = false;
        boolean rangeRejected = false;

        try {
            new Task(new int[]{1, 2, 3}, 0, 3, 0);
        } catch (IllegalArgumentException e) {
            thresholdRejected = true;
        }

        try {
            new Task(new int[]{1, 2, 3}, 2, 1, 1);
        } catch (IndexOutOfBoundsException e) {
            rangeRejected = true;
        }

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            System.out.println("badThresholdRejected=" +
                    thresholdRejected);
            System.out.println("badRangeRejected=" +
                    rangeRejected);
            System.out.println("emptySum=" +
                    pool.invoke(new Task(
                            new int[0], 0, 0, 1)));
            System.out.println("sum=" +
                    pool.invoke(new Task(
                            new int[]{1, 2, 3, 4, 5}, 0, 5, 1)));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ThresholdGuardDemo.java
java ThresholdGuardDemo
~~~

Stdout:

~~~text
badThresholdRejected=true
badRangeRejected=true
emptySum=0
sum=15
~~~

**Why not deliberately run an infinite-recursion demo to prove the bug?** It can exhaust stack/heap and make workers/tests hard to recover. Instead, use the constructor to **reject invalid inputs up front**, then test the exception and invariant.

## 22. Two Common Faulty compute Patterns

### 22.1. Failing to Guarantee Work Shrinks

**Intentionally broken code, do not run:**

~~~java
@Override
protected Long compute() {
    int n = hi - lo;
    if (n == 0) {
        return 0L;
    }
    int mid = lo + n / 2;
    // When n=1, mid==lo, so [mid,hi) still has length 1!
    BadTask left = new BadTask(lo, mid);
    BadTask right = new BadTask(mid, hi);
    left.fork();
    return right.compute() + left.join();
}
~~~

The code above illustrates a logic bug, not a standalone class. When `n==1`, the recursive branch still runs and the right subproblem **does not shrink**, risking an infinite loop. Fix with base case `n<=1` or a positive threshold:

~~~java
int n = hi - lo;
if (n <= threshold) {
    return sequentialSum(lo, hi);
}
int mid = lo + n / 2;
~~~

`sequentialSum` in this illustrative snippet must be defined in the real class.

### 22.2. Forking Without Joining Before Combine

**Intentionally broken code, do not run:**

~~~java
left.fork();
right.fork();
return left.result + right.result; // Fields may not be ready yet.
~~~

Non-standalone illustration: never assume calling `fork()` means completion. You must `join`/`invokeAll` or use a valid completion mechanism before reading results. With `RecursiveTask<V>`, it is clearer to combine return values from `join()` and direct `compute()`.

### 22.3. Avoid Creating Wait Cycles

If task A waits on B while B waits on A, there is no valid completion path. `ForkJoinTask.join()` is designed for **acyclic** dependencies. A divide-and-conquer tree naturally avoids cycles because every parent only awaits descendants and no child waits on its parent.

## 23. fork, compute, join, and invokeAll: Differences

| Call | What Happens |
| --- | --- |
| `child.fork()` | Schedules child and typically returns right away; child may run on another worker |
| `child.compute()` | Calls the child's computation code **directly on the current thread** |
| `child.join()` | Waits for child completion and obtains its result or unchecked exception |
| `pool.invoke(root)` | Submits root externally and awaits the result |
| `pool.submit(root)` | Submits root, returning `ForkJoinTask<V>`/Future to retrieve the result later |
| `invokeAll(a,b)` | Forks and joins subtasks per framework convention |

For tree reduction, this pattern is usually clear:

~~~java
Task left = new Task(/* left range */);
Task right = new Task(/* right range */);
left.fork();
Result rightResult = right.compute();
Result leftResult = left.join();
return combine(leftResult, rightResult);
~~~

This is **Java-like pseudocode**, not a runnable class: `Task`, `Result`, and `combine` must be defined in the application. The main point is **giving one branch a chance to run concurrently while the current worker handles the other**, then joining before combining.

### 23.1. Why Not Call pool.invoke for Every Child Inside compute?

Inside a `ForkJoinTask`, we are already running in a pool. Calling `fork()` on one child and `compute()` on the other uses the active scheduler. Repeatedly creating `new ForkJoinPool(...)` inside every `compute` explodes thread/pool counts and complicates shutdown; it is **not** the right way to split subtasks.

### 23.2. A Task Object Is Not Arbitrarily Re-Forkable

Per `ForkJoinTask` Javadoc, forking a task **multiple times** is misuse unless it has completed and been `reinitialize`d. In ordinary recursive trees, create a **new task object for each node**, never having multiple parents fork the same instance. Reuse/reinitialize is an advanced API unnecessary for basic base-case design.

## 24. Calling Tasks from Outside the Pool: submit and Future

The main program may wish to start a computation and do other work before collecting the result. In that case:

- `pool.invoke(task)` fits if you want to wait immediately and get the result.
- `pool.submit(task)` returns the submitted `ForkJoinTask`; you can use `get(timeout,unit)` and handle exceptions.
- `task.join()` returns the result and throws unchecked errors directly on failure; `get()` follows Future semantics with `InterruptedException`, `ExecutionException`, and timeout.
- How you submit does not alter the meaning of the base case or split rules.

## 25. Example 11 — Submitting Root from a Thread Outside the Pool

Create `ExternalSubmitDemo.java`:

~~~java
import java.util.concurrent.*;

public class ExternalSubmitDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final long[] a;
        final int lo, hi;

        SumTask(long[] a, int lo, int hi) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= 2) {
                long s = 0;
                for (int i = lo; i < hi; i++) {
                    s += a[i];
                }
                return s;
            }

            int mid = lo + n / 2;
            SumTask left = new SumTask(a, lo, mid);
            left.fork();

            return new SumTask(a, mid, hi).compute()
                    + left.join();
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            long[] values = {1, 2, 3, 4, 5, 6, 7, 8};

            ForkJoinTask<Long> future =
                    pool.submit(new SumTask(
                            values, 0, values.length));

            System.out.println("submitResult=" +
                    future.get(5, TimeUnit.SECONDS));
            System.out.println("doneAfterGet=" +
                    future.isDone());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ExternalSubmitDemo.java
java ExternalSubmitDemo
~~~

Stdout:

~~~text
submitResult=36
doneAfterGet=true
~~~

**Important:** `future.get(5,SECONDS)` can block the calling thread. On timeout, the operation may keep running; a timeout **does not** prove the task was cancelled. You need a cancellation/shutdown policy if the program must bound processing time.

## 26. Managing ForkJoinPool and commonPool

There are two main choices:

**Shared pool:**

~~~java
ForkJoinPool.commonPool();
~~~

**Custom pool:**

~~~java
ForkJoinPool pool = new ForkJoinPool(2);
try {
    // submit/invoke root tasks.
} finally {
    pool.shutdown();
}
~~~

These are illustrative snippets. `commonPool()` is a shared pool managed by the JDK; do not shut down `commonPool` from business code. A private pool is useful when you want to control parallelism or isolate workloads from other components.

`ForkJoinPool` uses a work-stealing strategy so workers share tasks. That **does not** guarantee linear speedup with thread count; if data is small, memory is contended, or combining is costly, more threads may not help.

### 26.1. Do Not Create a Pool Inside Every compute

Wrong:

~~~java
protected Long compute() {
    ForkJoinPool other = new ForkJoinPool(8);
    // Submitting children via a new pool at every node...
    return 0L;
}
~~~

This snippet is **intentionally architecturally wrong**, not a sample program. One computation can spawn thousands of nodes; creating a pool per node causes thread and resource explosion. Choose the pool once at the **application boundary**, submit the root, and let subtasks `fork` within that pool.

### 26.2. The Common Pool May Be Shared

Other mechanisms such as parallel streams or `CompletableFuture` tasks without an explicit Executor can use the common pool per configuration. Submitting a heavy workload to `commonPool` can compete for resources with other components. When isolation is needed, use a custom pool; do not arbitrarily tweak JVM-wide parallelism without measurement.

## 27. Example 12 — Pool with Parallelism 2 and Shutdown

Create `PoolLifecycleDemo.java`:

~~~java
import java.util.concurrent.*;

public class PoolLifecycleDemo {
    static final class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi;

        SumTask(int[] a, int lo, int hi) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;

            if (n <= 3) {
                long s = 0;
                for (int i = lo; i < hi; i++) {
                    s += a[i];
                }
                return s;
            }

            int mid = lo + n / 2;
            SumTask left = new SumTask(a, lo, mid);
            left.fork();

            return new SumTask(a, mid, hi).compute()
                    + left.join();
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};

            System.out.println("parallelism=" +
                    pool.getParallelism());
            System.out.println("result=" +
                    pool.invoke(
                            new SumTask(a, 0, a.length)));
        } finally {
            pool.shutdown();
            System.out.println("terminated=" +
                    pool.awaitTermination(
                            5, TimeUnit.SECONDS));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 PoolLifecycleDemo.java
java PoolLifecycleDemo
~~~

Stdout:

~~~text
parallelism=2
result=55
terminated=true
~~~

`getParallelism()` is the pool's **target parallelism**, not the exact number of actively running threads at every instant. `shutdown()` rejects new submissions and lets already-submitted tasks finish per policy; `awaitTermination` waits for pool termination. On Java 17, the shutdown/await pattern is used to avoid depending on newer lifecycle APIs unnecessary for this lesson.

**Note:** If the application uses a pool as a long-lived service, do not mechanically create and shut it down for every request. The pool can be retained and reused across the service lifecycle. Never shut down the common pool.

## 28. When a Leaf Throws an Exception, What Happens?

If `compute()` throws a `RuntimeException` or `Error`:

- The task can complete **abnormally**.
- `join()` normally rethrows the unchecked exception.
- `pool.invoke(root)` also propagates the unchecked error to the caller.
- `Future.get()` uses `ExecutionException` semantics wrapping the task's cause.
- Sibling tasks may still be running or cancelled depending on execution path; do not assume state was rolled back.
- If a leaf modified shared mutable state, Fork/Join does not guarantee atomicity for the overall job.

Do not catch errors inside a leaf and return `0` as if the task succeeded when the error actually invalidates the result; doing so hides missing data from the caller.

## 29. Example 13 — Leaf Exception Propagating to Root

Create `ExceptionPropagationDemo.java`:

~~~java
import java.util.concurrent.*;

public class ExceptionPropagationDemo {
    static final class CheckTask extends RecursiveTask<Integer> {
        final int[] a;
        final int lo, hi;

        CheckTask(int[] a, int lo, int hi) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected Integer compute() {
            int n = hi - lo;

            if (n <= 2) {
                int sum = 0;
                for (int i = lo; i < hi; i++) {
                    if (a[i] == -99) {
                        throw new IllegalArgumentException(
                                "bad value");
                    }
                    sum += a[i];
                }
                return sum;
            }

            int mid = lo + n / 2;
            CheckTask left = new CheckTask(a, lo, mid);
            left.fork();

            return new CheckTask(a, mid, hi).compute()
                    + left.join();
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            boolean detected = false;

            try {
                pool.invoke(new CheckTask(
                        new int[]{1, 2, 3, -99, 5, 6, 7},
                        0, 7));
            } catch (RuntimeException e) {
                for (Throwable p = e;
                     p != null;
                     p = p.getCause()) {
                    if (p instanceof IllegalArgumentException
                            && "bad value".equals(p.getMessage())) {
                        detected = true;
                        break;
                    }
                }
            }

            System.out.println("badLeafPropagated=" +
                    detected);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ExceptionPropagationDemo.java
java ExceptionPropagationDemo
~~~

Stdout:

~~~text
badLeafPropagated=true
~~~

**Why walk the cause chain?** Depending on which worker ran the task, exceptions can be rethrown with different stack traces or wrappers. Check the **business cause** rather than comparing raw stack traces or arbitrary worker messages. In production code, avoid catching every `RuntimeException` and ignoring it; log context and report the failure to the submitter.

## 30. Two Commonly Overlooked Safety Issues: Shared State and Blocking

### 30.1. A Correct Base Case Is Not Enough for Thread Safety

For example, every leaf increments a shared `int total`:

~~~java
// Unsafe illustrative code if multiple tasks concurrently update total.
total += partialSum;
~~~

This is a **race condition** if `total` is a mutable variable written by multiple workers without synchronization. Better approaches:

- Have each `RecursiveTask<V>` return its **own** result, with the parent combining via `join` (preferred).
- Use `AtomicLong`/`LongAdder` only when shared telemetry/aggregation is genuinely needed and contention is understood.
- For `RecursiveAction` mutating arrays, partition into **non-overlapping ranges**.
- Allocate scratch buffers following disjoint-region rules, as in merge sort.
- Do not modify input arrays from another thread while Fork/Join is computing if results require a stable snapshot.

### 30.2. Why Avoid Blocking ForkJoin Workers on I/O?

`ForkJoinTask` Javadoc states that ideal tasks are short-to-medium CPU computations, avoiding `synchronized`, blocking I/O, and waits unmanaged by the pool. If many workers wait on databases, files, or networks, work-stealing cannot synthesize extra CPUs or finish external waits; the pool can starve for workers to handle other tasks.

When blocking synchronization is truly unavoidable, `ForkJoinPool.ManagedBlocker`/`managedBlock` can assist in some cases by compensating workers, yet this is an advanced API that does not remove the responsibility to design proper base cases.

For long I/O-bound workloads, consider a more suitable executor or concurrency model. On newer Java, virtual threads can be an option; meanwhile Fork/Join remains valuable for CPU-bound divide and conquer.

### 30.3. Cancellation Does Not Replace the Stopping Condition

Calling `ForkJoinTask.cancel(...)` flags an attempt to cancel, but must not be viewed as a fix for an infinitely recursing algorithm. Running CPU tasks may need to intentionally check cancellation state; stopping/cancelling does not guarantee rolling back data mutations.

To guarantee termination, use a **base case + progress invariant**, reserving cancellation for operational requests.

### 30.4. Do Not Hold a Lock While Joining a Cyclic Dependency

If a parent waits on a child while the child needs a lock held by the parent, deadlock can occur even with valid range partitions. Minimize shared locks and blocking operations inside `compute`. Never create cyclic dependency graphs; `join` fits acyclic trees/DAGs best.

## 31. Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| `threshold=0` stopping only at n=0 | Segment n=1 makes no progress | Validate threshold >=1, base n<=threshold |
| Ignoring empty arrays | Accessing a[0] crashes | Base case n=0 returns appropriate identity |
| Calling child with same [lo,hi) | Recursion never shrinks | Split with lo<mid<hi |
| Using wrong closed intervals | Duplicate/dropped elements | Use [lo,hi) consistently |
| Computing mid via (lo+hi)/2 | Can overflow | Use lo+(hi-lo)/2 |
| Base case still calls fork | Extra tasks / termination bug | Return immediately from leaf |
| Forking too many tiny tasks | Heavy queue/GC overhead | Increase threshold after benchmarking |
| Threshold too large | Hard to utilize multiple workers | Benchmark multiple levels |
| Forgetting to join before combine | Reading unready results | Use join/invokeAll properly |
| Forking both branches and immediately joining first | Can reduce parallelism opportunity | Fork one branch, compute the other |
| Using 0 as max of a negative sequence | Wrong result | OptionalInt / reject empty |
| Overflowing sum/product | Wrong result | long / BigInteger / Math.addExact |
| Writing overlapping array regions | Data race | Separate region per task |
| Using plain shared mutable counter | Race condition | Return results or use atomics |
| Creating a pool inside every compute | Thread/resource explosion | One pool, fork children |
| Forking the same instance multiple times | Misuse of ForkJoinTask | New task per node |
| Task A joins B, B joins A | Deadlock | Acyclic dependencies |
| Blocking network/file I/O in leaves | Starvation / poor performance | Separate I/O or ManagedBlocker |
| Using join/get yet swallowing exceptions | Lost errors, untrustworthy results | Propagate and handle at boundary |
| Assuming cancel guarantees interrupt/rollback | Data may already be altered | Cooperative cancellation |
| Benchmarking with println inside compute | Meaningless timings | Measure real compute without per-node logging |

## 32. Pre-Merge Code Review Checklist for compute

**Inputs and invariants**

1. Is `array`/source validated non-null?
2. Is `0 <= lo <= hi <= size` enforced?
3. Is threshold **positive** and documented as element count or cost?
4. Is the empty-dataset result properly defined?
5. Do numeric types/precision fit the domain without unaddressed overflow risk?
6. Is there a progress measure such as `hi-lo`?

**Base case**

7. Is the base case `n <= threshold` always reached in finitely many steps?
8. Does the leaf perform the **complete sequential work** on its segment?
9. Does the leaf `return` without falling through to subtask creation?
10. Are n=0, 1, threshold, threshold+1, and odd lengths tested?
11. Is the identity/neutral result right for the operation?
12. Are blocking I/O and long locks avoided inside leaves?

**Recursive case**

13. Does `mid=lo+(hi-lo)/2` avoid dropping or duplicating indices?
14. When splitting, does `lo<mid<hi` always hold?
15. Are both children strictly smaller than the parent and covering the whole segment?
16. Does each child have clear data/parameter ownership?
17. Does it fork one branch and compute the other (or intentionally use invokeAll)?
18. Does the parent join before using child results?
19. Does combine compute correctly regardless of worker schedule order?
20. Are dependency cycles and re-forking the same instance avoided?
21. For mutations, are write regions non-overlapping?

**Pool, errors, and measurement**

22. Is the root submitted to the proper `ForkJoinPool`?
23. Are pool creations avoided inside `compute`?
24. Is a private pool shut down at the end of its lifecycle?
25. Are exceptions handled at root or via `Future.get`?
26. Are sibling failure/cancellation states accounted for?
27. Are memory, task counts, and data sizes bounded?
28. Is the threshold benchmarked realistically instead of copied from demo numbers?
29. Is there a sequential baseline for comparison?
30. Has it been tested across multiple parallelism/core counts?
31. Are non-deterministic logs/timings avoided in stdout tests?
32. Is it understood that `commonPool` may be shared by other workloads?

## 33. Self-Check Questions

**1.** What is the stopping condition of `compute` in the array-processing examples?  
**Answer:** `hi-lo <= threshold`, with a positive threshold.

**2.** Why must the threshold be positive?  
**Answer:** So that whenever splitting occurs, n>=2, ensuring both children strictly shrink in size.

**3.** What is the simplest progress measure for `[lo,hi)`?  
**Answer:** `n = hi-lo`.

**4.** With `[0,7)` and threshold 3, how does the root split?  
**Answer:** `[0,3)` and `[3,7)`; the 4-element segment splits further.

**5.** Why use half-open intervals?  
**Answer:** Easy length calculation, empty representation, and no overlaps or gaps.

**6.** For an empty array, what does sum return?  
**Answer:** 0.

**7.** For an empty array, what does maximum return?  
**Answer:** No max exists; `OptionalInt.empty` can be used.

**8.** How does `RecursiveTask<Long>` differ from `RecursiveAction`?  
**Answer:** RecursiveTask `compute` returns `Long`; RecursiveAction `compute` returns `void`.

**9.** Does `child.fork()` mean the child is already finished?  
**Answer:** No, it only schedules it.

**10.** Does `child.compute()` create a new `Future`?  
**Answer:** No, it invokes the method directly on the current thread.

**11.** What does `child.join()` do?  
**Answer:** Waits for the child to complete and returns its result or unchecked error.

**12.** Why not fork and immediately read the result?  
**Answer:** The child may not have finished computing yet.

**13.** With `threshold=1` on 1024 elements, how many leaves does the binary split create?  
**Answer:** 1024 leaves.

**14.** With `threshold=128` and `n=1024`, how many leaves are created?  
**Answer:** 8 leaves.

**15.** Is there a single threshold that is always fastest?  
**Answer:** No, it depends on workload/CPU/pool; you must benchmark.

**16.** What does `Math.addExact` help with?  
**Answer:** Throws `ArithmeticException` when addition overflows the type.

**17.** Why is the factorial empty-product base case 1?  
**Answer:** 1 is the multiplicative identity, and 0!=1.

**18.** When must merge sort wait?  
**Answer:** Wait until both halves are sorted before merging.

**19.** Can children concurrently modify the same array index?  
**Answer:** Not without proper synchronization and explicit ownership rules.

**20.** If a task throws a `RuntimeException`, does the root always return a default value?  
**Answer:** No, the error propagates through `join`/`invoke`/`get`.

**21.** Is `ForkJoinPool` suitable for long blocking file/network I/O?  
**Answer:** Not ideal; it easily starves the pool of workers.

**22.** Should a new `ForkJoinPool` be created at every `compute` node?  
**Answer:** No; one pool manages many subtasks.

**23.** Does `commonPool()` need manual shutdown?  
**Answer:** No, it is a shared pool managed by the runtime.

**24.** Does `Future.get(timeout)` expiring automatically cancel the task?  
**Answer:** No.

**25.** Should a shared `int` counter accumulate results across workers?  
**Answer:** Not without synchronization; prefer having each task return a partial result.

**26.** What determines the split count in a binary-split tree?  
**Answer:** Initial size, threshold, and split rule — not scheduling order.

**27.** Why is `lo+(hi-lo)/2` better than `(lo+hi)/2`?  
**Answer:** Avoids overflow risk when adding two large indices.

**28.** Is reusing a `ForkJoinTask` instance to fork multiple times safe?  
**Answer:** No; create a new task per node.

**29.** How do you prove progress?  
**Answer:** When n>threshold>=1, it splits into two positive lengths both strictly smaller than n.

**30.** What are the three most fundamental steps of `compute`?  
**Answer:** **Clear base case → progressing split → proper combine after join**.

## 34. Official References

- [Oracle Java SE 26 — RecursiveTask](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveTask.html): result-bearing compute, fork-one/compute-one/join idiom.
- [Oracle Java SE 26 — RecursiveAction](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveAction.html): non-returning compute, divide-and-conquer array example.
- [Oracle Java SE 26 — ForkJoinTask](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): fork/join/invokeAll, exceptions, task-size heuristic, avoiding blocking and dependency cycles.
- [Oracle Java SE 26 — ForkJoinPool](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, invoke/submit, commonPool, parallelism, and shutdown.
- [Oracle Java SE 26 — ForkJoinPool.ManagedBlocker](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html): special support for certain blocking cases.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancel.
- [Oracle Java SE 26 — OptionalInt](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html): representing a max result that may not exist.
- [Oracle Java SE 26 — AtomicInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): safe counters for statistical testing.
- [Oracle Java SE 26 — Math](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): addExact/multiplyExact and overflow checking.
- [Oracle Java SE 26 — BigInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html): arbitrary-precision integer multiplication.
- [Oracle Java SE 26 — Arrays](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html): sort/parallelSort for considering already-optimized algorithms.
- [Oracle Java SE 17 — RecursiveTask](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveTask.html): Java 17 reference for runnable programs.
- [Oracle Java SE 17 — RecursiveAction](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveAction.html): reference for `compute` and `invokeAll` signatures.
- [Oracle Java SE 7 — RecursiveTask](https://docs.oracle.com/javase/7/docs/api/java/util/concurrent/RecursiveTask.html): confirms Java 7 API origin, though current behavior should be checked against newer Java docs.

**Key takeaway:** `compute()` in Fork/Join **must not split work by guesswork**. Pick a **progress metric** (such as `hi-lo`), define a **clear base case** (such as `n<=threshold` with a positive threshold), split into **smaller, non-overlapping** parts, do sequential work at the leaves, and then **join and combine properly**. Test empty arrays, single elements, near-threshold sizes, negative data, odd splits, errors, and overflow; only afterward measure threshold/parallelism to decide on performance optimizations.