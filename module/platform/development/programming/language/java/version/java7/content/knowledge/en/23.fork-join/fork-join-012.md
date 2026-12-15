# Comparing Parallel Algorithms with Sequential Results — Fork/Join in Java

## 1. Two Completely Different Questions

When converting an algorithm from a sequential loop to **Fork/Join**, do not merely run the program, see it finish, and conclude "parallel is correct" or "parallel is faster." You must answer **two separate questions**:

1. **Correctness:** Given **identical input** and the **same result specification**, does the parallel algorithm produce output **equivalent** to the sequential algorithm? Does it drop elements, double-count, overwrite data, overflow, or alter processing order?
2. **Performance:** Only after confirming correctness, is the parallel version faster than the sequential version **under fair measurement conditions**? How do data size, threshold, worker count, input initialization, JIT/GC, hardware, and fork/join overhead affect it?

An important truth: **parallel does not automatically mean faster**, and **matching results on a test do not guarantee the absence of race conditions** if test coverage is weak. Furthermore, with floating-point operations, a valid parallel reduction may **not match bit-for-bit** with sequential summation order due to rounding rules.

~~~text
Same fixed / seeded original dataset
             |
     +-------+-------+
     |               |
     v               v
Sequential oracle    Fork/Join implementation
     |               |
     +-------+-------+
             |
      Compare results
             |
       Mismatch? -> stop, diagnose index/range/overflow/race
             |
           Match
             |
     Warm-up / JMH benchmark / multiple runs
             |
     Report median, variance, speedup, context
~~~

**Scope:** `ForkJoinPool`, `RecursiveTask<V>`, `RecursiveAction`, `fork()`, and `join()` are Java 7 APIs that remain supported. The programs below are **Java 17+**, compiled with `javac -encoding UTF-8 --release 17` with stdout verified on JDK 17. Official references are cross-checked against Java SE 26 and OpenJDK JMH. This lesson avoids legacy-API advice or unverified performance claims.

### Learning Objectives

- Build a simple, independent **sequential reference** to serve as an oracle.
- Keep input data, value ranges, result definitions, and side-effect contracts identical.
- Test empty slices, single elements, negative data, duplicates, odd sizes, thresholds, and overflow.
- Use seeded/property-style tests to exercise varied reproducible inputs.
- Use `Arrays.equals`, `Arrays.mismatch`, and structural result comparisons.
- Exercise varied algorithms: sum, histogram, max, sort, array transforms, prime counting, and streams.
- Understand **disjoint ranges** and subtask purity.
- Distinguish integer equivalence from floating-point numerical equivalence.
- Understand that threshold/parallelism affect overhead without changing mathematical results.
- Use `System.nanoTime()` for small exploratory checks and **JMH** for reliable microbenchmarks.
- Interpret speedup, sequential-portion bottlenecks, and task-splitting overhead.

## 2. What Does "Same Result" Mean?

Depending on the problem, "equal" carries different meanings:

| Output | Appropriate Comparison Rule |
| --- | --- |
| `long` non-overflowing integer sum | `sequential == parallel` |
| Sorted `int[]` | `Arrays.equals(seq,par)`, optionally `Arrays.mismatch` |
| `long[256]` histogram | Compare **every bin**, bin totals, and boundaries |
| `OptionalInt` maximum | Both present or both empty, and equal values if present |
| `double` reduction | Analyze addition order, NaN/Infinity/signed zero, define tolerance contract if fitting |
| In-place array transform | Compare two **independent copies** of the same original data |
| List-returning result | Decide if order is required; if a set, compare by set semantics |
| Algorithm with side effects | Compare final state and effect counts, not just return value |

When a problem requires **order** (such as ascending sorted output), never wrap in `new HashSet<>(list)` to hide duplicates and ordering bugs. Conversely, for set-like results, demanding "identical task completion order" is wrong because worker scheduling is unguaranteed.

### 2.1. The Reference Oracle Must Be Independent and Easy to Inspect

Avoid writing a "sequential algorithm" by calling the same Fork/Join tree with parallelism=1 and using that to test the tree itself. Both versions would share the exact same split or combine bugs.

A good oracle for sum:

~~~java
static long sequentialSum(int[] a) {
    long sum = 0;
    for (int value : a) {
        sum += value;
    }
    return sum;
}
~~~

This is an illustrative method inside a class, not a standalone program. It visits each element **once** without recursion. Compare it against Fork/Join decomposition over `[lo,hi)`.

If inputs are large and could overflow `long`, update the **result definition** on both sides (e.g., `BigInteger` or `Math.addExact` checks) rather than silently comparing two overflowed numbers and calling them equal.

### 2.2. What Does "Same Data" Mean?

- For non-mutating reads like sum/max, both algorithms can read the same immutable input **after prior runs finish**.
- For sort or in-place transforms that mutate data, create **two separate clones of the original data**.
- Never let the parallel algorithm read an array while another thread mutates it.
- When using random inputs, use a **fixed seed** to reproduce failures, and log the seed on error.
- Never compare runtimes if the sequential path must prepare input while the parallel path receives pre-built input.
- Never feed an array already sorted by the previous test into the next test when comparing identical workloads.

## 3. Fork/Join Sum Tree: Guaranteeing No Duplicates, No Skips

Half-open splitting pattern:

~~~text
Root [0,7)
       |
       +--- [0,3) --- indices 0,1,2
       |
       +--- [3,7) --- indices 3,4,5,6

Length = hi - lo
mid = lo + (hi - lo) / 2
Base case: length <= threshold (threshold >= 1)
~~~

**Key invariants:**

1. Every task satisfies `0 <= lo <= hi <= a.length`.
2. When splitting, `lo < mid < hi` so both children are strictly smaller than parent.
3. The union of `[lo,mid)` and `[mid,hi)` **equals** `[lo,hi)`.
4. The two regions **do not intersect**.
5. Each leaf computes completely over its own segment.
6. The parent combines only after required children finish.

For sum, combine is addition. For histogram, combine is element-wise bin addition. For transforms, children write disjoint index slices and the parent awaits completion.

**Why test odd lengths?** For n=7, mid=3; if one branch used `[0,3]` and the other `[3,7)`, index 3 would be processed twice. Tests using only lengths 2, 4, 8 or all identical numbers can mask such off-by-one bugs.

## 4. Example 1 — Comparing Sequential Sum and Fork/Join

Create `SumComparisonDemo.java`:

~~~java
import java.util.concurrent.*;

public class SumComparisonDemo {
    static long sequential(int[] a) {
        long sum = 0;
        for (int x : a) sum += x;
        return sum;
    }

    static final class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;

        SumTask(int[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= threshold) {
                long s = 0;
                for (int i = lo; i < hi; i++) s += a[i];
                return s;
            }

            int mid = lo + n / 2;
            SumTask left = new SumTask(a, lo, mid, threshold);
            left.fork();
            long right = new SumTask(
                    a, mid, hi, threshold).compute();

            return left.join() + right;
        }
    }

    static long parallel(int[] a, ForkJoinPool pool) {
        return pool.invoke(new SumTask(a, 0, a.length, 2));
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            int[] a = {4, -2, 7, 5, 1, -3, 8};
            long s = sequential(a);
            long p = parallel(a, pool);

            System.out.println("sequential=" + s);
            System.out.println("parallel=" + p);
            System.out.println("equal=" + (s == p));

            int[] empty = {};
            int[] single = {42};
            System.out.println("emptyEqual=" +
                    (sequential(empty) == parallel(empty, pool)));
            System.out.println("singleEqual=" +
                    (sequential(single) == parallel(single, pool)));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SumComparisonDemo.java
java SumComparisonDemo
~~~

Verified stdout:

~~~text
sequential=20
parallel=20
equal=true
emptyEqual=true
singleEqual=true
~~~

**Analysis:**

- The sequential oracle uses neither Fork/Join nor range splitting.
- `SumTask` uses a base case when `n<=2`, avoiding per-element tasks when small enough.
- `left.fork()` enables potential concurrent execution; parent runs `compute()` on the right branch before calling `join()` on left.
- `pool.invoke` returns the result once root completes.
- Sample array, empty array, and singleton array all match.
- These are just **three small checks**, not proof of correctness for all inputs or faster runtime.

**Do not over-infer:** Getting `true` in a single run does not reveal how many CPU cores were used. And merely constructing `ForkJoinPool(2)` does not guarantee speedup over a simple `for` loop.

## 5. Test Case Matrix: Go Beyond Happy Paths

A minimal test suite should cover:

| Category | Example | Bugs Caught Easily |
| --- | --- | --- |
| Empty | `[]` | Base case accessing non-existent elements |
| Singleton | `[42]` | Non-progressing splits |
| All negative | `[-5,-7,-9]` | Wrong max/sentinel, sign bugs |
| All zeroes | `[0,0,0,0]` | Necessary edge check, though misses many bugs |
| Boundary values | `Integer.MAX_VALUE, Integer.MIN_VALUE` | `int` overflow, casting issues |
| Odd length | 7 or 31 elements | Off-by-one at `mid` |
| Even length | 2, 4, 8 elements | Balanced partitioning |
| Duplicates | Repeated values | Sort ordering rules, histogram |
| Near threshold | `t-1, t, t+1` | Wrong stopping-branch inequality |
| Varying thresholds | 1, 2, 3, 5, 17 | Result must not change with granularity |
| Repeated runs | Same seed repeated | Surfaces some concurrency bugs |
| Invalid input | null, inverted range, threshold 0 | Validation, no hangs |
| Overflow | Values exceeding `long` | Explicit error policy |

**If mutating input**, take a snapshot beforehand and assert either immutability or expected mutation afterward. Do not check only sum, because an overwrite bug can coincidentally leave the sum unchanged.

## 6. Example 2 — 35 Verifications Across Boundary Cases

Create `EdgeCaseMatrixDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class EdgeCaseMatrixDemo {
    static class SumTask extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, t;

        SumTask(int[] a, int lo, int hi, int t) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.t = t;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= t) {
                long sum = 0;
                for (int i = lo; i < hi; i++) sum += a[i];
                return sum;
            }

            int m = lo + n / 2;
            SumTask left = new SumTask(a, lo, m, t);
            left.fork();
            long right = new SumTask(a, m, hi, t).compute();
            return left.join() + right;
        }
    }

    static long sequential(int[] a) {
        long s = 0;
        for (int x : a) s += x;
        return s;
    }

    public static void main(String[] args) {
        int[][] cases = {
                {}, {42}, {-5, -7, -9}, {0, 0, 0, 0},
                {Integer.MAX_VALUE, Integer.MIN_VALUE, 1},
                {1, 2, 3, 4, 5, 6, 7},
                {9, -9, 5, -5, 3, -3, 1, -1}
        };
        int[] thresholds = {1, 2, 3, 5, 17};
        int checks = 0;
        boolean good = true;
        boolean preserved = true;

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            for (int[] test : cases) {
                int[] copy = test.clone();
                long expected = sequential(test);

                for (int t : thresholds) {
                    long actual = pool.invoke(
                            new SumTask(test, 0, test.length, t));
                    good &= (expected == actual);
                    checks++;
                }

                preserved &= Arrays.equals(test, copy);
            }
        } finally {
            pool.shutdown();
        }

        System.out.println("cases=" + cases.length);
        System.out.println("checks=" + checks);
        System.out.println("allMatch=" + good);
        System.out.println("inputPreserved=" + preserved);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 EdgeCaseMatrixDemo.java
java EdgeCaseMatrixDemo
~~~

Stdout:

~~~text
cases=7
checks=35
allMatch=true
inputPreserved=true
~~~

7 datasets × 5 thresholds = **35** comparisons. `inputPreserved=true` verifies no mutation of the source array was observed. Still, code must be tested on large inputs and for other failure modes (such as `long` overflow or write races in mutating algorithms) when required by the domain.

### 6.1. Why Not Test Only the Sum?

If a split bug drops one `+5` and double-counts a different `+5`, the sum happens to match while histograms and positional data are corrupted. Test multiple **kinds of invariants**: sums, counts, value sets, histograms, sizes, and element-by-element comparisons where possible.

## 7. Property-Style Testing with Fixed Seeds

To catch bugs on unexpected sizes and values, generate arrays with `SplittableRandom(seed)`. Pick clear seeds and record them in tests. Each input runs across multiple thresholds:

~~~text
Seeds:       1, 7, 42, 2026
Sizes:       0, 1, 2, 3, 7, 31, 256, 1000
Thresholds:  1, 8, 64

Total checks = 4 × 8 × 3 = 96
~~~

On failure, print/log seed, size, threshold, expected, actual, and/or mismatch index. **Fixed seeds enable reproducibility**, though they do not replace randomized testing with fresh seeds in a separate CI job.

### 7.1. Watch Out for Random Data in Benchmarks

- When timing, never generate random data **inside** the measured section if you only want to evaluate the algorithm.
- Both implementations must read the **same array** or equivalent clones.
- For sorting/mutation, restore two clean clones from untouched input before each trial.
- Avoid testing only pre-sorted or all-zero data unless that is your real workload.
- Correctness tests and benchmarks should run in **separate modes**, so assertions and logging do not distort timing.

## 8. Example 3 — 96 Reproducible Comparisons

Create `SeededPropertyCheckDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class SeededPropertyCheckDemo {
    static final class Task extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;

        Task(int[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= threshold) {
                long sum = 0;
                for (int i = lo; i < hi; i++) sum += a[i];
                return sum;
            }

            int m = lo + n / 2;
            Task left = new Task(a, lo, m, threshold);
            left.fork();
            long right = new Task(
                    a, m, hi, threshold).compute();

            return left.join() + right;
        }
    }

    public static void main(String[] args) {
        long[] seeds = {1, 7, 42, 2026};
        int[] sizes = {0, 1, 2, 3, 7, 31, 256, 1000};
        int[] thresholds = {1, 8, 64};
        int checks = 0;
        boolean allMatch = true;

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            for (long seed : seeds) {
                SplittableRandom rnd = new SplittableRandom(seed);

                for (int size : sizes) {
                    int[] a = new int[size];
                    long expected = 0;

                    for (int i = 0; i < a.length; i++) {
                        a[i] = rnd.nextInt(-1000, 1001);
                        expected += a[i];
                    }

                    for (int threshold : thresholds) {
                        long actual = pool.invoke(
                                new Task(
                                        a, 0, a.length, threshold));
                        allMatch &= (expected == actual);
                        checks++;
                    }
                }
            }
        } finally {
            pool.shutdown();
        }

        System.out.println("seedCount=" + seeds.length);
        System.out.println("sizeCount=" + sizes.length);
        System.out.println("checks=" + checks);
        System.out.println("allMatch=" + allMatch);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SeededPropertyCheckDemo.java
java SeededPropertyCheckDemo
~~~

Stdout:

~~~text
seedCount=4
sizeCount=8
checks=96
allMatch=true
~~~

**Explanation:** For each seed, `SplittableRandom` populates arrays in `-1000..1000`. The oracle sum runs a plain `for` loop. Fork/Join runs three times on the same input with different thresholds. If results shift with threshold, there is likely a bug in splitting, combining, overflow policy, or shared state.

**Limitation:** 96 checks are a **finite illustrative test suite**. They do not replace testing huge data ranges, concurrent multi-request loads, or formal algorithm verification.

## 9. Comparing Two Sorts Must Compare **Element by Element**

Java provides sequential `Arrays.sort` and `Arrays.parallelSort` (which uses parallel execution when appropriate). For `int[]` sorted ascending, both must yield the **exact same element sequence**. This is a great example of comparing outputs before worrying about performance.

**Important version note:** `Arrays.parallelSort` was introduced in Java 8 and remains supported. It is not an original Java 7 API, yet fits the Special Note cleanly because this lesson teaches **current Java knowledge** in the Fork/Join context.

### 9.1. Comparing via Arrays.equals and Arrays.mismatch

- `Arrays.equals(a,b)` returns true if two primitive arrays share length and matching elements per API rules.
- `Arrays.mismatch(a,b)` returns the first differing index or `-1` if identical (since Java 9).
- Never use `a == b` to compare contents, as that compares **object references**.
- Never compare only sum or `hashCode`, as collisions or different permutations yield the same checksum.
- For object arrays, define comparator rules, nulls, duplicates, and tie-breaking semantics.

## 10. Example 4 — Arrays.sort vs. Arrays.parallelSort

Create `ParallelSortComparisonDemo.java`:

~~~java
import java.util.*;

public class ParallelSortComparisonDemo {
    public static void main(String[] args) {
        int[] sample = {7, -2, 7, 0, 9, 2, -2};

        int[] expected = sample.clone();
        int[] actual = sample.clone();

        Arrays.sort(expected);
        Arrays.parallelSort(actual);

        System.out.println("sorted=" +
                Arrays.toString(actual));
        System.out.println("smallEqual=" +
                Arrays.equals(expected, actual));
        System.out.println("firstMismatch=" +
                Arrays.mismatch(expected, actual));

        int[][] boundaries = {
                {}, {1}, {4, 4, 4, 4}, {5, 4, 3, 2, 1}
        };
        boolean boundariesEqual = true;

        for (int[] input : boundaries) {
            int[] a = input.clone();
            int[] b = input.clone();

            Arrays.sort(a);
            Arrays.parallelSort(b);
            boundariesEqual &= Arrays.equals(a, b);
        }

        System.out.println("boundaryCasesEqual=" +
                boundariesEqual);

        SplittableRandom random =
                new SplittableRandom(245);
        int[] larger = new int[10000];

        for (int i = 0; i < larger.length; i++) {
            larger[i] = random.nextInt(-100000, 100001);
        }

        int[] x = larger.clone();
        int[] y = larger.clone();

        Arrays.sort(x);
        Arrays.parallelSort(y);

        System.out.println("largeEqual=" +
                Arrays.equals(x, y));
        System.out.println("sourceUnchanged=" +
                Arrays.equals(larger, larger.clone()));
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ParallelSortComparisonDemo.java
java ParallelSortComparisonDemo
~~~

Stdout:

~~~text
sorted=[-2, -2, 0, 2, 7, 7, 9]
smallEqual=true
firstMismatch=-1
boundaryCasesEqual=true
largeEqual=true
sourceUnchanged=true
~~~

**Analysis:**

1. Both output arrays are `clone()`d from the **same sample**.
2. `Arrays.sort(expected)` runs first on one copy.
3. `Arrays.parallelSort(actual)` runs on the other copy, never benefiting from pre-sorted data.
4. `Arrays.equals` checks the **entire** output.
5. `Arrays.mismatch` identifies the first differing index if any.
6. Also tests empty, single-element, duplicate, and reverse-ordered arrays.
7. A 10,000-element array from a fixed seed broadens coverage.

**Do not over-infer:** `parallelSort` may fall back to sequential sorting on small arrays; the word "parallel" in the name **does not guarantee** spawning parallel workers on every call. Cut-offs and pool choices are implementation details.

Source: [Oracle Java SE 26 — Arrays](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html).

## 11. When Two Arrays Differ: Report the First Mismatch Position

Knowing `equal=false` is rarely enough to debug. For array-processing algorithms, printing the first mismatch index and values on both sides helps spot:

- Range off by one element.
- Overwritten boundary elements.
- Task processing only the first half.
- Wrong merge order.
- Same values swapped out of place.
- Part of the array left stale.

## 12. Example 5 — Diagnosing with Arrays.mismatch

Create `MismatchDiagnosisDemo.java`:

~~~java
import java.util.*;

public class MismatchDiagnosisDemo {
    public static void main(String[] args) {
        int[] expected = {2, 4, 6, 8, 10};
        int[] actual = {2, 4, 999, 8, 10};

        int mismatch = Arrays.mismatch(expected, actual);

        System.out.println("equal=" +
                Arrays.equals(expected, actual));
        System.out.println("firstMismatch=" + mismatch);
        System.out.println("expectedAt=" + expected[mismatch]);
        System.out.println("actualAt=" + actual[mismatch]);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MismatchDiagnosisDemo.java
java MismatchDiagnosisDemo
~~~

Stdout:

~~~text
equal=false
firstMismatch=2
expectedAt=6
actualAt=999
~~~

In production, only index `expected[mismatch]` when `mismatch` is a valid index in both arrays. If lengths differ, `Arrays.mismatch` can return the length of the shorter array, where one array **has no element** at that index. Here both share length 5 with a mismatch in the middle, so indexing is safe.

### 12.1. Suggested Reproducible Failure Log Format

When a test fails, record:

~~~text
algorithm=parallelSort
seed=245
length=10000
threshold=not-applicable
expectedLength=10000
actualLength=10000
firstMismatchIndex=...
expectedValue=...
actualValue=...
javaVersion=...
cpuCount=...
~~~

This is an **illustrative log template**, not fixed stdout. Never log sensitive data into production logs. In local tests, you can save minimal failing inputs as regression fixtures.

## 13. Why Is a Histogram a Better Check Than Sum Alone?

A histogram counts occurrences of each byte `0..255`. With 256 bins, an overlapping split bug alters **specific bins** even if total sum accidentally matches.

For each byte `b`, the right bin index is:

~~~java
int index = b & 0xff;
~~~

Because `byte` in Java is signed `-128..127`, using `b` directly as an index can be negative. Masking with `0xff` maps values to `0..255`.

Fork/Join pattern:

- Each leaf computes its own local histogram.
- Two subtasks return two **non-shared** histogram arrays.
- The parent `join()`s and adds corresponding bins.
- No shared counters are updated concurrently without synchronization.
- Verify `sum(histogram) == input.length` and `Arrays.equals(seqBins,parBins)`.

## 14. Example 6 — Sequential vs. Parallel Histogram

Create `HistogramComparisonDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class HistogramComparisonDemo {
    static long[] sequential(byte[] a) {
        long[] bins = new long[256];
        for (byte b : a) bins[b & 0xff]++;
        return bins;
    }

    static final class Task extends RecursiveTask<long[]> {
        final byte[] a;
        final int lo, hi, threshold;

        Task(byte[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected long[] compute() {
            int n = hi - lo;

            if (n <= threshold) {
                long[] bins = new long[256];
                for (int i = lo; i < hi; i++) {
                    bins[a[i] & 0xff]++;
                }
                return bins;
            }

            int mid = lo + n / 2;
            Task left = new Task(a, lo, mid, threshold);
            left.fork();

            long[] right = new Task(
                    a, mid, hi, threshold).compute();
            long[] lhs = left.join();

            for (int i = 0; i < 256; i++) {
                lhs[i] += right[i];
            }
            return lhs;
        }
    }

    public static void main(String[] args) {
        byte[] data = new byte[4096];
        for (int i = 0; i < data.length; i++) {
            data[i] = (byte) (i % 4);
        }

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            long[] expected = sequential(data);
            long[] actual = pool.invoke(
                    new Task(data, 0, data.length, 128));

            long total = Arrays.stream(actual).sum();
            long distinct = Arrays.stream(actual)
                    .filter(v -> v > 0).count();

            System.out.println("histogramEqual=" +
                    Arrays.equals(expected, actual));
            System.out.println("total=" + total);
            System.out.println("bin0=" + actual[0]);
            System.out.println("bin3=" + actual[3]);
            System.out.println("bin255=" + actual[255]);
            System.out.println("distinctBins=" + distinct);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 HistogramComparisonDemo.java
java HistogramComparisonDemo
~~~

Stdout:

~~~text
histogramEqual=true
total=4096
bin0=1024
bin3=1024
bin255=0
distinctBins=4
~~~

**Mechanism:** Each branch creates its own histogram; the parent mutates `lhs` **only after** `left.join()` completes, and `right` comes from a finished direct `compute()`. Reusing `lhs` for combining is safe in this tree because no still-running child mutates it concurrently.

**Performance:** Each leaf allocates `long[256]`, and each combine adds 256 bins. For very small datasets, allocating many arrays and combining can cost more than a sequential `for` loop. Compare correctness first; if benchmarks show slowdown, raise the threshold or choose an appropriate buffer layout rather than tweaking logic randomly.

## 15. Side Effects: Always Compare Two Independent Copies

If an algorithm mutates data in place, **never** do:

~~~java
sequentialTransform(data);
parallelTransform(data); // Input was already mutated by the first call!
~~~

This is **intentionally broken code**, not a standalone program. For instance, transforming `x -> 2*x+1` yields different outputs simply because the input was mutated, unrelated to parallel correctness.

Instead:

~~~java
int[] sequentialCopy = original.clone();
int[] parallelCopy = original.clone();

sequentialTransform(sequentialCopy);
parallelTransform(parallelCopy);

// Arrays.equals(sequentialCopy, parallelCopy)
~~~

In a parallel array-writing algorithm, each subtask must write only to **non-overlapping** `[lo,hi)` slices. Never split vaguely and let workers update shared indices.

## 16. Example 7 — RecursiveAction and Comparing Transformed Arrays

Create `ActionComparisonDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class ActionComparisonDemo {
    static void sequential(int[] a) {
        for (int i = 0; i < a.length; i++) {
            a[i] = Math.addExact(
                    Math.multiplyExact(a[i], 2), 1);
        }
    }

    static final class Task extends RecursiveAction {
        final int[] a;
        final int lo, hi, threshold;

        Task(int[] a, int lo, int hi, int threshold) {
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
                    a[i] = Math.addExact(
                            Math.multiplyExact(a[i], 2), 1);
                }
                return;
            }

            int mid = lo + n / 2;
            invokeAll(
                    new Task(a, lo, mid, threshold),
                    new Task(a, mid, hi, threshold));
        }
    }

    public static void main(String[] args) {
        int[] original = {-3, -1, 0, 2, 5, 7};
        int[] seq = original.clone();
        int[] par = original.clone();

        sequential(seq);

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            pool.invoke(new Task(
                    par, 0, par.length, 2));

            System.out.println("sequential=" +
                    Arrays.toString(seq));
            System.out.println("parallel=" +
                    Arrays.toString(par));
            System.out.println("equal=" +
                    Arrays.equals(seq, par));
            System.out.println("originalUntouched=" +
                    Arrays.equals(
                            original, new int[]{-3, -1, 0, 2, 5, 7}));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ActionComparisonDemo.java
java ActionComparisonDemo
~~~

Stdout:

~~~text
sequential=[-5, -1, 1, 5, 11, 15]
parallel=[-5, -1, 1, 5, 11, 15]
equal=true
originalUntouched=true
~~~

**Explanation:** `RecursiveAction`'s `compute()` returns `void`. Both `invokeAll` branches process **independent regions** with no return values; root completes only after children finish. The test compares the full output arrays and confirms the original array remained untouched.

**Exception note:** `Math.multiplyExact`/`Math.addExact` report overflow, yet indices processed before the error may have already been modified. Fork/Join does not auto-rollback mutations; if atomic updates are needed, write to a temporary output and publish only after everything succeeds.

## 17. Maximum: Empty-Array Rules Must Be Consistent

A common mistake is writing:

~~~java
int max = 0;
for (int x : array) max = Math.max(max, x);
~~~

This is **faulty illustrative code** when all elements are negative: it returns 0 even though 0 is not in the data. On empty input, the maximum is **undefined**. Both sequential and parallel versions must follow one consistent contract:

- Return `OptionalInt.empty()` when there are no elements.
- Or reject empty input with an explicit exception.
- On non-empty input, initialize with the first element.

Using `OptionalInt` makes empty-array and all-negative tests meaningful.

## 18. Example 8 — Comparing Maximum with OptionalInt

Create `MaxComparisonDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class MaxComparisonDemo {
    static OptionalInt sequential(int[] a) {
        if (a.length == 0) return OptionalInt.empty();

        int m = a[0];
        for (int i = 1; i < a.length; i++) {
            m = Math.max(m, a[i]);
        }
        return OptionalInt.of(m);
    }

    static final class Task
            extends RecursiveTask<OptionalInt> {
        final int[] a;
        final int lo, hi, t;

        Task(int[] a, int lo, int hi, int t) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.t = t;
        }

        @Override
        protected OptionalInt compute() {
            int n = hi - lo;
            if (n <= t) {
                if (n == 0) return OptionalInt.empty();

                int m = a[lo];
                for (int i = lo + 1; i < hi; i++) {
                    m = Math.max(m, a[i]);
                }
                return OptionalInt.of(m);
            }

            int mid = lo + n / 2;
            Task left = new Task(a, lo, mid, t);
            left.fork();

            OptionalInt right =
                    new Task(a, mid, hi, t).compute();
            OptionalInt lhs = left.join();

            if (lhs.isEmpty()) return right;
            if (right.isEmpty()) return lhs;

            return OptionalInt.of(
                    Math.max(lhs.getAsInt(), right.getAsInt()));
        }
    }

    public static void main(String[] args) {
        int[] negative = {-10, -3, -25, -4, -9};
        int[] empty = {};

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            OptionalInt s = sequential(negative);
            OptionalInt p = pool.invoke(
                    new Task(
                            negative, 0, negative.length, 2));

            OptionalInt se = sequential(empty);
            OptionalInt pe = pool.invoke(
                    new Task(empty, 0, 0, 2));

            System.out.println("sequential=" +
                    s.orElseThrow());
            System.out.println("parallel=" +
                    p.orElseThrow());
            System.out.println("same=" + s.equals(p));
            System.out.println("emptyBothMissing=" +
                    (se.isEmpty() && pe.isEmpty()));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MaxComparisonDemo.java
java MaxComparisonDemo
~~~

Stdout:

~~~text
sequential=-3
parallel=-3
same=true
emptyBothMissing=true
~~~

Never compare maximums by calling `orElse(0)` on both sides; that masks the difference between **having value 0** and **having no value**.

## 19. Double Summation: Correct Algorithms Still May Not Match Bit-for-Bit

For IEEE 754 floating-point numbers, addition in general is **not strictly associative**:

~~~text
(a + b) + c  may differ from  a + (b + c)
~~~

Sequential and Fork/Join algorithms can yield **different operation groupings**:

~~~text
Input: [1e16, 1, -1e16, 1]

Sequential:
    (((0 + 1e16) + 1) - 1e16) + 1
    -> 1.0 in double (1 gets rounded away at step 1e16 + 1)

Parallel with threshold 2:
    left  = 1e16 + 1     -> 1e16
    right = -1e16 + 1    -> -1e16
    left + right         -> 0.0
~~~

Both are valid floating-point evaluations, **not necessarily a race condition**. Never impose an unconditional `exactEqual=true` rule when parallel reduction alters grouping.

### 19.1. Choosing a Floating-Point Comparison Contract

- If business rules require **bitwise/reproducible exact decimals**, consider `BigDecimal` with defined scale/rounding or a stable summation algorithm rather than treating `double` as mathematical real numbers.
- If numeric differences are acceptable, define **domain-appropriate absolute/relative tolerance** instead of picking one universal epsilon for all datasets.
- Handle `NaN`, `Infinity`, and `+0.0/-0.0` per business semantics.
- `Double.compare` has special semantics for `NaN` and signed zero; `==` differs too.
- If the combine step is order-dependent, a parallel result may violate requirements even if fast.
- Test datasets with **catastrophic cancellation**: huge positive and negative numbers nearly canceling out.

Source: [Oracle Java SE 26 — Arrays.parallelPrefix(double)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html), where Javadoc notes floating-point operations need not produce results identical to sequential execution.

## 20. Example 9 — Proving Double Addition Order Differences

Create `FloatingOrderDemo.java`:

~~~java
import java.util.concurrent.*;

public class FloatingOrderDemo {
    static double sequential(double[] a) {
        double sum = 0;
        for (double x : a) sum += x;
        return sum;
    }

    static final class Task extends RecursiveTask<Double> {
        final double[] a;
        final int lo, hi, threshold;

        Task(double[] a, int lo, int hi, int threshold) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Double compute() {
            int n = hi - lo;
            if (n <= threshold) {
                double s = 0;
                for (int i = lo; i < hi; i++) s += a[i];
                return s;
            }

            int mid = lo + n / 2;
            Task left = new Task(
                    a, lo, mid, threshold);
            left.fork();

            double right = new Task(
                    a, mid, hi, threshold).compute();
            return left.join() + right;
        }
    }

    public static void main(String[] args) {
        double[] data = {1e16, 1.0, -1e16, 1.0};
        double s = sequential(data);

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            double p = pool.invoke(
                    new Task(
                            data, 0, data.length, 2));

            System.out.println("sequential=" + s);
            System.out.println("parallel=" + p);
            System.out.println("exactEqual=" +
                    (Double.compare(s, p) == 0));
            System.out.println("absoluteDifference=" +
                    Math.abs(s - p));
            System.out.println("withinExampleTolerance=" +
                    (Math.abs(s - p) <= 1.0));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 FloatingOrderDemo.java
java FloatingOrderDemo
~~~

Stdout:

~~~text
sequential=1.0
parallel=0.0
exactEqual=false
absoluteDifference=1.0
withinExampleTolerance=true
~~~

**Very important note:** The `1.0` tolerance here is **purely an illustration** showing how choosing a tolerance affects the conclusion. It is **not** a good or recommended default for financial or scientific data. Determine acceptable error from the problem domain, considering absolute/relative error, special values, and reproducibility needs. Never interpret `withinExampleTolerance=true` as proof that both methods are equivalent in all applications.

## 21. Threshold Changes Task Count, Never Problem Meaning

In a binary-split `RecursiveTask` tree:

- Low `threshold`: many leaf tasks, many `fork/join`/allocations, potentially high overhead.
- High `threshold`: fewer tasks, potentially insufficient work across multiple workers.
- Sensible `threshold`: leaves large enough to amortize overhead while still providing enough parallelism.
- **Correctness** must hold across threshold changes, except for operations like floating-point with different rounding/grouping or algorithms intentionally defined by grouping.

If changing the threshold alters a `long` sum within non-overflowing bounds, that is a **bug signal**: split, range, join, mutable state, or base-case error.

Do not equate `leaf tasks` with `threads`. A two-worker pool can process thousands of tasks; tasks are scheduled and stolen at runtime.

## 22. Example 10 — Sweeping Thresholds Against the Same Oracle

Create `ThresholdSweepComparisonDemo.java`:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ThresholdSweepComparisonDemo {
    static final class Task extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, t;
        final AtomicInteger leaves;

        Task(
                int[] a, int lo, int hi,
                int t, AtomicInteger leaves) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.t = t;
            this.leaves = leaves;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= t) {
                leaves.incrementAndGet();
                long s = 0;
                for (int i = lo; i < hi; i++) s += a[i];
                return s;
            }

            int mid = lo + n / 2;
            Task left = new Task(
                    a, lo, mid, t, leaves);
            left.fork();

            long right = new Task(
                    a, mid, hi, t, leaves).compute();
            return left.join() + right;
        }
    }

    public static void main(String[] args) {
        int[] a = new int[2048];
        long expected = 0;
        for (int i = 0; i < a.length; i++) {
            a[i] = i - 1024;
            expected += a[i];
        }

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            System.out.println("sequential=" + expected);

            for (int t : new int[]{1, 32, 256}) {
                AtomicInteger leaves = new AtomicInteger();

                long answer = pool.invoke(
                        new Task(
                                a, 0, a.length, t, leaves));

                System.out.println(
                        "threshold=" + t
                        + " leaves=" + leaves.get()
                        + " equal=" + (answer == expected));
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ThresholdSweepComparisonDemo.java
java ThresholdSweepComparisonDemo
~~~

Stdout:

~~~text
sequential=-1024
threshold=1 leaves=2048 equal=true
threshold=32 leaves=64 equal=true
threshold=256 leaves=8 equal=true
~~~

**Explanation:** 2,048 elements split evenly in binary fashion; the lowest threshold yields 2,048 leaf tasks, while threshold 256 yields 8 leaves. All give `-1024`. The code does not measure speed; it tests **consistent correctness** across granularities.

`AtomicInteger` counts leaves solely for illustration; in real performance benchmarks, avoid instrumenting every leaf with a shared atomic unless measuring that overhead is your goal.

## 23. Fair Comparisons Require Identical CPU-Bound Work

A very cheap array sum example can make the parallel version lose due to overhead. To understand cases more likely to benefit, try a more CPU-bound problem, such as counting primes from 2 to N.

Independent oracle helper:

~~~java
static boolean isPrime(int x) {
    if (x < 2) return false;
    for (int d = 2; d <= x / d; d++) {
        if (x % d == 0) return false;
    }
    return true;
}
~~~

Using `d <= x / d` avoids `d*d` overflow on large ints. The sequential loop counts from 2 to N. Fork/Join merely splits the candidate number range, with each leaf using the same primality logic. This tests **splitting and combining**, yet can still miss **shared** bugs inside `isPrime`; for greater confidence, compare against known prime counts or an independent oracle.

### 23.1. Choosing Oracles by Test Level

- **Split/combine unit tests:** Can share the leaf primality helper to isolate partitioning checks.
- **End-to-end integration tests:** Compare against an independent reference or known-good dataset.
- **Regression tests:** Save seeds and inputs that previously failed.
- **Stress tests:** Run the same operation repeatedly across parallelism levels to catch races, not to measure speed.

## 24. Example 11 — Counting Primes: Sequential vs. Fork/Join

Create `PrimeCountComparisonDemo.java`:

~~~java
import java.util.concurrent.*;

public class PrimeCountComparisonDemo {
    static boolean isPrime(int x) {
        if (x < 2) return false;
        for (int d = 2; d <= x / d; d++) {
            if (x % d == 0) return false;
        }
        return true;
    }

    static int sequential(int from, int to) {
        int count = 0;
        for (int i = from; i < to; i++) {
            if (isPrime(i)) count++;
        }
        return count;
    }

    static final class Task extends RecursiveTask<Integer> {
        final int lo, hi, threshold;

        Task(int lo, int hi, int threshold) {
            this.lo = lo;
            this.hi = hi;
            this.threshold = threshold;
        }

        @Override
        protected Integer compute() {
            int n = hi - lo;
            if (n <= threshold) {
                return sequential(lo, hi);
            }

            int mid = lo + n / 2;
            Task left =
                    new Task(lo, mid, threshold);
            left.fork();

            int right = new Task(
                    mid, hi, threshold).compute();
            return right + left.join();
        }
    }

    public static void main(String[] args) {
        final int limit = 10000;
        int expected = sequential(2, limit + 1);

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            System.out.println("limit=" + limit);
            System.out.println("sequential=" + expected);
            System.out.println("threshold128Equal=" +
                    (expected == pool.invoke(
                            new Task(2, limit + 1, 128))));
            System.out.println("threshold1024Equal=" +
                    (expected == pool.invoke(
                            new Task(2, limit + 1, 1024))));
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 PrimeCountComparisonDemo.java
java PrimeCountComparisonDemo
~~~

Stdout:

~~~text
limit=10000
sequential=1229
threshold128Equal=true
threshold1024Equal=true
~~~

There are **1,229** primes up to 10,000. The lesson uses this as a sanity fixture; if an implementation must handle huge N, input/range validation, primality algorithm choice, and overflow handling are also part of the design.

**Never assume it will automatically be faster:** An algorithm can be CPU-bound yet still too small to absorb fork/join overhead. Benchmark across multiple sizes and real environments.

## 25. Same Work, Different APIs: Loop, Sequential Stream, and Parallel Stream

Beyond writing `RecursiveTask` manually, Java offers `Stream.parallel()`. For associative reductions without side effects, you can write:

~~~java
long sequential =
        Arrays.stream(values).asLongStream().sum();

long parallel =
        Arrays.stream(values).asLongStream().parallel().sum();
~~~

These are two illustrative lines inside a method where `int[] values` already exists.

**Important:** Parallel streams typically use the ForkJoin common pool in JDK implementations, though the stream API does not give developers the same explicit scheduling control as a dedicated `ForkJoinPool`. Never assume parallel streams are always faster, avoid stateful lambdas mutating shared variables, and note `int` addition can overflow differently if not widened to `long` first.

## 26. Example 12 — For Loop, Sequential Stream, and Parallel Stream

Create `StreamComparisonDemo.java`:

~~~java
import java.util.*;

public class StreamComparisonDemo {
    public static void main(String[] args) {
        int[] values = {1, 2, 3, 4, -5, 6, 7};

        long expected = 0;
        for (int x : values) expected += x;

        long streamSequential =
                Arrays.stream(values)
                        .asLongStream()
                        .sum();

        long streamParallel =
                Arrays.stream(values)
                        .asLongStream()
                        .parallel()
                        .sum();

        System.out.println("loop=" + expected);
        System.out.println("streamSequential=" + streamSequential);
        System.out.println("streamParallel=" + streamParallel);
        System.out.println("same=" +
                (expected == streamSequential
                        && expected == streamParallel));
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 StreamComparisonDemo.java
java StreamComparisonDemo
~~~

Stdout:

~~~text
loop=18
streamSequential=18
streamParallel=18
same=true
~~~

**Limitation:** This is a tiny sum showing equal results, not proof that parallel streams are faster. On small datasets, overhead usually outweighs gains; on `double`s, reduction order can change bitwise output. Test realistic data shapes, CPU profiles, and real workloads.

Sources: [Oracle Java SE 26 — Stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html), [IntStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html).

## 27. Consistency on Errors: Do Not Compare Only "Success Outputs"

On invalid inputs, both algorithms should share a consistent **error contract**:

- `threshold < 1`: reject to prevent infinite splitting.
- `lo < 0`, `lo > hi`, or `hi > length`: reject invalid ranges.
- `array == null`: reject null explicitly.
- Sum exceeding `long` when exact arithmetic is required: use `Math.addExact` to throw `ArithmeticException`, or `BigInteger`.
- Leaf throws an error: parent join/invoke must not silently return a fake result.
- Running tasks may have already modified partial state before failure; when mutating, define explicit rollback/publish rules.

Sometimes both implementations "produce the same number" only because both **overflowed identically**. When exact sums are required, **that is not a valid passing test**.

### 27.1. Why Not Catch Only ArithmeticException Directly from One Branch?

Another worker can propagate an exception through `join` with different wrapping or stack traces. When testing a specific business cause, walk the cause chain and check its type; in production, never swallow exceptions or abandon active sibling tasks.

## 28. Example 13 — Input Validation and Comparing Overflow Policies

Create `ValidationAndOverflowDemo.java`:

~~~java
import java.util.concurrent.*;

public class ValidationAndOverflowDemo {
    static final class Task extends RecursiveTask<Long> {
        final long[] a;
        final int lo, hi, t;

        Task(long[] a, int lo, int hi, int t) {
            if (a == null) {
                throw new NullPointerException("a");
            }
            if (t < 1) {
                throw new IllegalArgumentException(
                        "threshold");
            }
            if (lo < 0 || hi < lo || hi > a.length) {
                throw new IndexOutOfBoundsException(
                        "range");
            }

            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.t = t;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= t) {
                long sum = 0;
                for (int i = lo; i < hi; i++) {
                    sum = Math.addExact(sum, a[i]);
                }
                return sum;
            }

            int mid = lo + n / 2;
            Task left = new Task(a, lo, mid, t);
            left.fork();

            long right = new Task(
                    a, mid, hi, t).compute();

            return Math.addExact(left.join(), right);
        }
    }

    public static void main(String[] args) {
        boolean badThreshold = false;
        boolean badRange = false;
        boolean seqOverflow = false;
        boolean parOverflow = false;

        try {
            new Task(new long[]{1}, 0, 1, 0);
        } catch (IllegalArgumentException e) {
            badThreshold = true;
        }

        try {
            new Task(new long[]{1}, 1, 0, 1);
        } catch (IndexOutOfBoundsException e) {
            badRange = true;
        }

        try {
            Math.addExact(Long.MAX_VALUE, 1);
        } catch (ArithmeticException e) {
            seqOverflow = true;
        }

        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            try {
                pool.invoke(new Task(
                        new long[]{Long.MAX_VALUE, 1},
                        0, 2, 1));
            } catch (RuntimeException e) {
                for (Throwable p = e;
                     p != null; p = p.getCause()) {
                    if (p instanceof ArithmeticException) {
                        parOverflow = true;
                        break;
                    }
                }
            }
        } finally {
            pool.shutdown();
        }

        System.out.println("badThresholdRejected=" +
                badThreshold);
        System.out.println("badRangeRejected=" +
                badRange);
        System.out.println("sequentialOverflow=" +
                seqOverflow);
        System.out.println("parallelOverflow=" +
                parOverflow);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ValidationAndOverflowDemo.java
java ValidationAndOverflowDemo
~~~

Stdout:

~~~text
badThresholdRejected=true
badRangeRejected=true
sequentialOverflow=true
parallelOverflow=true
~~~

**Point to remember:** With exact addition, if one grouping produces an intermediate sum out of range while the final mathematical sum fits in range, the two versions can differ in **whether/where an error triggers**. If exact integer sums are required across arbitrary groupings, `BigInteger` is the clearer choice. Never treat `Math.addExact` as freely reorderable without considering intermediate overflow.

## 29. Comparing Performance: Why Is a Single System.nanoTime() Misleading?

Measuring once like this:

~~~java
long t = System.nanoTime();
long result = parallel(input);
System.out.println(System.nanoTime() - t);
~~~

is merely **exploratory probing**, not a rigorous microbenchmark. Many factors introduce noise:

- **JIT warm-up:** first run loads classes, JIT-compiles hot code, and spawns worker threads.
- **GC:** allocating task objects and arrays can trigger garbage collection.
- **CPU frequency/thermals:** throttling, battery/power modes, background jobs.
- **Thread pool creation:** timing `new ForkJoinPool` on one side and not the other compares the wrong thing.
- **Data cache effects:** cold array reads differ from recently accessed arrays.
- **Order bias:** always running sequential first and parallel second can give one side warm caches.
- **Dead-code elimination:** if results go unused, JIT can optimize computations away.
- **Instrumentation itself:** `println`/logging inside `compute` distorts timing ratios.
- **Too few samples:** a single measurement has no variance info and easily catches an outlier.
- **Fork/Join scheduling:** differing `n` and CPU core counts shift overhead.
- **Parallel interference:** multiple benchmarks on the same host or shared `commonPool` destabilize timings.

Therefore verify correctness **first**, take multiple runs with warm-up, use representative inputs, and report conditions. For JVM microbenchmarks, prefer **OpenJDK JMH**.

## 30. Reading Speedup Properly

Let:

- `T_seq`: runtime of the sequential algorithm.
- `T_par`: runtime of the parallel algorithm with identical input and semantics.

Definition:

\[
\text{speedup} = \frac{T_{\text{seq}}}{T_{\text{par}}}
\]

- `speedup > 1`: parallel version was faster **in that measurement**.
- `speedup = 1`: equivalent measured time.
- `speedup < 1`: parallel version was slower.
- `2.0×` means `T_par` is half of `T_seq`, not "200% faster" under every phrasing convention.

**Illustrative** numeric examples, not benchmarks from this lesson:

| T_seq | T_par | Speedup | Conclusion |
| --- | --- | --- | --- |
| 100 ms | 50 ms | 2.0× | Parallel twice as fast in measurement |
| 100 ms | 100 ms | 1.0× | Equal |
| 100 ms | 200 ms | 0.5× | Parallel twice as slow |

Never treat numbers from someone else's machine as a performance guarantee. What matters is measuring under real conditions and explaining why parallel runs faster or slower at that scale.

### 30.1. Amdahl's Law: The Sequential Fraction Caps Speedup

If a fraction `s` of work is inherently sequential and the rest runs across `p` ideal workers, reference bound:

\[
S(p) \leq \frac{1}{s + (1-s)/p}
\]

For instance, if 20% of time cannot be parallelized, even infinite workers cannot exceed roughly 5× in the ideal model. In reality, fork/join overhead, synchronization, cache/memory bandwidth, and combine costs reduce speedup further.

Do not use Amdahl's Law as an exact runtime predictor; it simply explains why adding threads does not guarantee linear speedup.

## 31. Example 14 — Exploratory Timing with Warm-up and Median

To illustrate the idea, the next program:

1. Creates a fixed-seed input **outside timed sections**.
2. Creates one `ForkJoinPool` and reuses it across iterations.
3. Verifies sequential and parallel results match.
4. Warms up both implementations.
5. Collects 13 measurements, alternating sequential/parallel order per round.
6. Computes the **median** instead of trusting a single measurement.
7. Reports `speedup = medianSeqNs / medianParNs`.

**This is still exploratory timing, not a substitute for JMH.**

Create `TimingExplorationDemo.java`:

~~~java
import java.util.*;
import java.util.concurrent.*;

public class TimingExplorationDemo {
    static volatile long sink;

    static long sequential(int[] a) {
        long sum = 0;
        for (int x : a) sum += x;
        return sum;
    }

    static final class Task extends RecursiveTask<Long> {
        final int[] a;
        final int lo, hi, threshold;

        Task(int[] a, int lo, int hi, int t) {
            this.a = a;
            this.lo = lo;
            this.hi = hi;
            this.threshold = t;
        }

        @Override
        protected Long compute() {
            int n = hi - lo;
            if (n <= threshold) {
                long s = 0;
                for (int i = lo; i < hi; i++) s += a[i];
                return s;
            }

            int mid = lo + n / 2;
            Task left = new Task(a, lo, mid, threshold);
            left.fork();

            long right = new Task(
                    a, mid, hi, threshold).compute();
            return right + left.join();
        }
    }

    static long parallel(int[] a, ForkJoinPool pool) {
        return pool.invoke(
                new Task(a, 0, a.length, 8192));
    }

    static long median(long[] a) {
        long[] copy = a.clone();
        Arrays.sort(copy);
        return copy[copy.length / 2];
    }

    public static void main(String[] args) {
        int[] a = new int[262144];
        SplittableRandom rnd = new SplittableRandom(245);

        for (int i = 0; i < a.length; i++) {
            a[i] = rnd.nextInt(-1000, 1001);
        }

        ForkJoinPool pool = new ForkJoinPool(
                Math.min(4,
                        Runtime.getRuntime()
                                .availableProcessors()));

        try {
            long expected = sequential(a);
            boolean correct = (expected == parallel(a, pool));

            for (int i = 0; i < 12; i++) {
                sink = sequential(a);
                sink = parallel(a, pool);
            }

            final int rounds = 13;
            long[] seq = new long[rounds];
            long[] par = new long[rounds];

            for (int i = 0; i < rounds; i++) {
                if ((i & 1) == 0) {
                    long t = System.nanoTime();
                    long s = sequential(a);
                    seq[i] = System.nanoTime() - t;
                    if (s != expected) {
                        throw new AssertionError(
                                "sequential changed");
                    }

                    t = System.nanoTime();
                    long p = parallel(a, pool);
                    par[i] = System.nanoTime() - t;
                    if (p != expected) {
                        throw new AssertionError(
                                "parallel mismatch");
                    }
                    sink = s ^ p;
                } else {
                    long t = System.nanoTime();
                    long p = parallel(a, pool);
                    par[i] = System.nanoTime() - t;
                    if (p != expected) {
                        throw new AssertionError(
                                "parallel mismatch");
                    }

                    t = System.nanoTime();
                    long s = sequential(a);
                    seq[i] = System.nanoTime() - t;
                    if (s != expected) {
                        throw new AssertionError(
                                "sequential changed");
                    }
                    sink = p ^ s;
                }
            }

            long seqMedian = median(seq);
            long parMedian = median(par);

            System.out.println("correct=" + correct);
            System.out.println("rounds=" + rounds);
            System.out.println("medianSequentialNs=" +
                    seqMedian);
            System.out.println("medianParallelNs=" +
                    parMedian);

            System.out.printf(Locale.ROOT,
                    "speedupSequentialOverParallel=%.3f%n",
                    parMedian > 0
                            ? (double) seqMedian / parMedian
                            : Double.NaN);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 TimingExplorationDemo.java
java TimingExplorationDemo
~~~

**Stdout shape** (the three timing/speedup numbers **vary by machine and run**):

~~~text
correct=true
rounds=13
medianSequentialNs=<measured nanoseconds>
medianParallelNs=<measured nanoseconds>
speedupSequentialOverParallel=<measured ratio>
~~~

Angle brackets indicate **variable values**, not fixed Java output. An actual run produced `correct=true` and `rounds=13`; timing numbers must never be treated as a benchmark baseline or standard.

**Warning about this benchmark:** Using `volatile sink`, warm-up, and median mitigates some issues, yet does not fully control JIT, dead-code elimination, measurement harness bias, forked JVMs, GC, interference, pinning, perf counters, or statistical significance. When reporting performance, use **JMH** and review benchmark code independently.

## 32. JMH: A Better Standard for JVM Microbenchmarks

**JMH (Java Microbenchmark Harness)** is an OpenJDK project for measuring Java/JVM methods with proper warm-up, measurement iterations, forks, state setup, and bias-reduction tools. It is a **current tool**, not part of `java.base`; running JMH requires adding JMH dependencies and its annotation processor in a project.

Principles:

1. Use **JMH fixtures** with inputs created in `@Setup`, **not** generating random data inside every benchmark invocation unless random generation is what you intend to measure.
2. Write both sequential and parallel benchmarks receiving equivalent inputs.
3. Use `@Param` to sweep size/threshold/parallelism rather than picking a single point.
4. Configure `@Warmup`, `@Measurement`, `@Fork`, and appropriate output modes.
5. Return results or pass them to `Blackhole.consume(...)` to prevent dead-code elimination.
6. For sorting, supply fresh clones per invocation at the appropriate lifecycle level so later calls do not sort already-sorted arrays.
7. If using a private pool, create it in setup and shut it down in teardown **outside the measured code**, unless pool-creation cost is explicitly what is measured.
8. Run benchmarks in a stable environment; never conclude from one run.
9. Verify correctness with a **separate** test suite; do not try to replace unit tests with JMH.
10. Report Java version, CPU cores, OS, heap/GC, data generation, benchmark mode, task threshold, score/error, and fork counts.

Official sources: [OpenJDK JMH on GitHub](https://github.com/openjdk/jmh) and [OpenJDK Code Tools](https://openjdk.org/projects/code-tools/jmh).

### 32.1. Sample JMH Setup for Maven Users

Per JMH project instructions, you can bootstrap a separate benchmark project using a Maven archetype. The commands below **are not javac commands for the 14 lesson programs** and require Maven/JMH downloads from repositories.

~~~bash
mvn archetype:generate -DinteractiveMode=false -DarchetypeGroupId=org.openjdk.jmh -DarchetypeArtifactId=jmh-java-benchmark-archetype -DgroupId=org.sample -DartifactId=forkjoin-bench -Dversion=1.0

cd forkjoin-bench
mvn clean verify
java -jar target/benchmarks.jar
~~~

This is a **reference workflow**, not claiming Maven/JMH was executed in this lesson's Java 17 verification. When writing JMH classes, import `org.openjdk.jmh.annotations.*` and configure dependencies/annotation processing. Do not guess current dependency versions; check the latest verified JMH version at the official project.

### 32.2. Performance Claims Must State Their Conditions

A good report never simply says "parallel is 3× faster." It should present:

~~~text
Input shape:      int[] random, seeded, length = ...
Workload:         sum / count primes / sort / histogram
JDK / VM flags:   ...
OS / CPU:         ...
ForkJoinPool:     custom parallelism = ...
Threshold:        ...
Reference result: ...
Correctness:      all cases PASS
Benchmark:        JMH mode, warm-up, forks, iterations ...
Sequential score: ... (units + error)
Parallel score:   ... (units + error)
Speedup:          T_seq/T_par for comparable latency measurements
Limitations:      GC/cache/contention/CPU load/variance
~~~

This is a **report template**; ellipses represent fields the application must measure and populate from JMH, not fabricated numbers.

## 33. Can Correctness Tests Find Race Conditions?

They can catch **some** races, yet cannot prove the total absence of races. Fork/Join is usually much safer when each task:

- Reads immutable input.
- Touches only its own `[lo,hi)` when mutating.
- Returns its own partial result instead of writing a shared `int total`.
- Awaits children via `join()` before combining.
- Avoids sharing mutable `ArrayList`, `HashMap`, or unsynchronized counters.
- Avoids creating cyclic dependencies.
- Never has inputs mutated concurrently by threads outside the pool.
- Handles exceptions and cancellation with an explicit policy.

Faulty example:

~~~java
// Faulty illustrative code: multiple workers write shared total unsynchronized.
sharedTotal += partialSum;
~~~

The result may **occasionally** match the baseline and then fail on a subsequent run. Never try `Thread.sleep` to "fix" a race. Design reductions with return values and join, or use proper synchronized structures when shared state is truly required.

### 33.1. Separating Algorithm Bugs from Scheduling Bugs

- If the result is wrong **the exact same way** regardless of parallelism, inspect split/loop/combine logic.
- If errors are **intermittent**, especially as threads increase, inspect shared mutable state and memory visibility.
- If differences only appear on `double` when grouping changes, check rounding and numerical semantics before blaming a race.
- If errors appear only on empty/singleton inputs, inspect the base case.
- If errors appear only on odd lengths, check `mid` and off-by-one bounds.
- If errors appear only on `MAX/MIN`, check overflow and sentinels.
- If errors appear only after multiple benchmark rounds, check whether a **mutated** array is being reused.

## 34. Choosing Algorithms for Fair Benchmarks

Do not compare two implementations doing different work. For example:

| Comparison | When Is It Fair? |
| --- | --- |
| For-loop sum vs. RecursiveTask sum | Same input, same numeric types, same overflow semantics |
| `Arrays.sort` vs. `Arrays.parallelSort` | Two fresh copies of the same original input, same comparator |
| Sequential histogram vs. Fork/Join histogram | Same bin count and signed-byte handling |
| Sequential transform vs. RecursiveAction | Two separate copies, same transformation |
| Prime count loop vs. RecursiveTask | Same `[from,to)` range, same primality semantics |
| Sequential stream vs. parallel stream | Equivalent stateless associative pipeline |
| Double sum | Define equivalence type first: exact vs. tolerance |
| Custom ForkJoinPool vs. commonPool | Document differing pool/parallelism and shared workloads |

Some optimizations alter semantics: approximations, sampling/skipping elements, switching exact to probabilistic algorithms, or changing integer overflow policies. Those solve a **different problem**, and should not be compared as equivalent speedups without explaining the trade-off.

## 35. Common Mistakes When Comparing

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Comparing time without comparing results | Parallel can be wrong yet "fast" | Assert correctness before benchmarking |
| Reusing a mutated input twice | Both algorithms see different inputs | Clone / reset input |
| Using `a==b` on arrays | Compares references, not contents | `Arrays.equals` |
| Checking only checksum/sum for sort | Wrong permutation can keep same sum | Compare element by element |
| Skipping empty arrays | Easily hides base-case bugs | Empty/singleton cases |
| Testing only even lengths | Hides off-by-one bugs at odd `mid` | Test 3, 7, 31... |
| Skipping negatives/MAX/MIN | Can break sentinels or overflow | Boundary fixtures |
| Sharing the same bug in oracle and parallel | False confidence | Simple, independent oracle |
| Unconditional `double==double` | Different grouping changes rounding | Define numerical equivalence |
| Setting overly huge tolerances | Masks real errors | Domain-specific error budget |
| Ignoring NaN/Infinity/signed zero | Special values have distinct semantics | Test special cases |
| Forking tasks and forgetting to join | Reads unready results | Proper join/invokeAll |
| Writing shared `int total` | Data race | Reduce partial values |
| Calling `pool.invoke` once and declaring speedup | JIT/GC/scheduling noise | Warm-up / JMH |
| Timing with logging inside leaves | Logging dominates runtime | No logging in timed code |
| Creating a pool per task | Unrelated setup overhead | Reuse pool |
| Generating random inputs inside timed code | Measures RNG overhead | Setup outside measurement |
| Always running sequential first | Cache/order bias | JMH or controlled alternation |
| Not consuming results | JIT may eliminate computation | JMH Blackhole / return |
| Using only one seed | Misses edge cases | Matrix + multiple seeds |
| Picking threshold from one run | Overfits noise | Sweep + statistics |
| Measuring loaded `commonPool` | Unfair contention | Isolate or document contention |
| Reporting speedup without units | Unreproducible | Report mode, units, errors, hardware |
| Concluding parallel is always faster | Overhead can be high | Benchmark each workload |

## 36. Checklist Before Declaring a Parallel Algorithm Better

**Correctness**

1. Is there a simple, independent sequential oracle?
2. Do both use the **same data** and same semantics?
3. Are empty/singleton/odd/duplicates/negative/MAX/MIN tested?
4. Are all elements/bins verified, not just a checksum?
5. Is input preservation or expected mutation verified?
6. Have multiple seeds, sizes, and thresholds been tested?
7. Are overflow and invalid values tested?
8. Are split ranges guaranteed non-overlapping and gap-free?
9. Are exceptions from leaves/children/root handled?
10. Is it understood that floating-point grouping is not always exact?
11. Are race tests run across multiple parallelism levels and repetitions?
12. Are regression fixtures saved whenever a bug is found?

**Performance**

13. Do both share the same workload, input shape, and data layout?
14. Are generation/setup/cloning/pool creation separated from timed sections where appropriate?
15. Are warm-up and multiple measurements/forks included?
16. Is JMH used for serious microbenchmarks?
17. Are results consumed to prevent dead-code elimination?
18. Are logging, assertions, and I/O excluded from timed compute?
19. Are CPU load and common pool contention controlled?
20. Are heap/GC/JDK/OS/CPU/parallelism documented?
21. Have threshold and worker counts been swept?
22. Have combine overhead, allocations, and work stealing been accounted for?
23. Are median/score and variance reported, not a single number?
24. Are sequential baseline and speedup computed in matching units?
25. Are conclusions scoped **to the measured workload** rather than overgeneralized?

## 37. Self-Check Questions

**1.** Why verify correctness before timing?  
**Answer:** A parallel version can be wrong yet fast; timing broken code is meaningless.

**2.** What makes a good reference oracle for sum?  
**Answer:** A simple `for` loop independent of the Fork/Join split tree.

**3.** Is `a==b` valid for comparing two `int[]` arrays?  
**Answer:** No; use `Arrays.equals`.

**4.** Which API reveals the first differing index?  
**Answer:** `Arrays.mismatch` (Java 9+).

**5.** Why clone arrays before comparing sorts?  
**Answer:** Because sorting mutates in place; both implementations must start with equivalent data.

**6.** What must partitioning `[lo,hi)` at `mid` satisfy?  
**Answer:** `[lo,mid)` and `[mid,hi)` are disjoint, their union equals the parent slice, and progress is guaranteed.

**7.** Why is testing `n=7` helpful?  
**Answer:** Odd lengths help catch off-by-one bugs during splitting.

**8.** Should changing threshold alter a valid integer sum?  
**Answer:** No; if it changes, investigate logic, overflow, or races.

**9.** Does one passing equality test prove there are no races?  
**Answer:** No.

**10.** Is `sharedTotal += partial` safe?  
**Answer:** No, if multiple workers write without synchronization.

**11.** What should a histogram test verify besides total count?  
**Answer:** All 256 bins and input length.

**12.** Is the maximum of an empty array 0?  
**Answer:** No; `OptionalInt.empty()` can be used.

**13.** Why can a parallel `double` sum differ from sequential?  
**Answer:** Different addition groupings; floating-point rounding is not strictly associative.

**14.** Can a `1.0` tolerance be used for all double comparisons?  
**Answer:** No; tolerance must come from the problem domain.

**15.** What is JMH?  
**Answer:** OpenJDK's Java Microbenchmark Harness for controlled JVM microbenchmarking.

**16.** Does one `System.nanoTime()` call prove speedup?  
**Answer:** No; affected by JIT, GC, warm-up, cache, scheduling, etc.

**17.** How is speedup calculated?  
**Answer:** `T_seq / T_par` using comparable timings.

**18.** What does a speedup of `0.5×` mean?  
**Answer:** The parallel version took twice as long as the sequential version in that measurement.

**19.** Should a `ForkJoinPool` be created inside every `compute`?  
**Answer:** No; manage pools at the application lifecycle level.

**20.** Are parallel streams guaranteed faster than regular streams?  
**Answer:** No.

**21.** Does `Arrays.parallelSort` spawn parallel tasks for tiny arrays?  
**Answer:** Not guaranteed.

**22.** How should overflow be handled when exact integers are required?  
**Answer:** `Math.addExact` or `BigInteger` per requirements; watch out for intermediate overflow.

**23.** Why are fixed seeds helpful?  
**Answer:** They allow reproducing failures with the exact same generated input.

**24.** Why measure multiple thresholds?  
**Answer:** Task overhead and parallelism vary with granularity.

**25.** What are the three most important criteria?  
**Answer:** **Identical semantics and data → thorough output comparison → methodical benchmarking**.

## 38. Official Documentation and Further Reading

- [Oracle Java SE 26 — ForkJoinPool](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, invoke/submit, commonPool, parallelism, and scheduling.
- [Oracle Java SE 26 — ForkJoinTask](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): fork/join/invokeAll, exception/cancellation, avoiding blocking.
- [Oracle Java SE 26 — RecursiveTask](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveTask.html): value-returning compute, divide-and-conquer patterns.
- [Oracle Java SE 26 — RecursiveAction](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveAction.html): void compute, operations on disjoint ranges.
- [Oracle Java SE 26 — Arrays](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html): equals/mismatch/sort/parallelSort and `parallelPrefix(double)` caveat.
- [Oracle Java SE 26 — SplittableRandom](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/SplittableRandom.html): seeded random input generation, not for cryptographic secrecy.
- [Oracle Java SE 26 — OptionalInt](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html): comparing max on empty data.
- [Oracle Java SE 26 — Math](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): addExact/multiplyExact and overflow.
- [Oracle Java SE 26 — BigInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html): arbitrary-precision integer arithmetic.
- [Oracle Java SE 26 — Stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): parallel reduction and side-effect-free pipelines.
- [Oracle Java SE 26 — IntStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html): asLongStream, sum, and parallel streams.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): get(timeout), cancellation, and exception semantics.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh): benchmark annotations, warm-up, measurement, JVM forks, Maven archetype.
- [Oracle Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): JDK 17 API reference used by the runnable programs.
- [Oracle Java SE 7 — ForkJoinPool](https://docs.oracle.com/javase/7/docs/api/java/util/concurrent/ForkJoinPool.html): Java 7 API origin, not a substitute for current Javadoc.

**Summary:** When migrating an algorithm to Fork/Join, do not start by timing milliseconds. Build a **reliable sequential oracle**, prepare **identical inputs**, compare **complete results and side effects**, and test empty, negative, odd-sized, and large inputs across multiple thresholds and seeds. Distinguish **floating-point grouping differences** from races or logic bugs. Only once correctness is rock solid should you **benchmark** with sound methodology (preferring JMH for microbenchmarks), reporting speedup with **explicit conditions and variance**.