# Distinguishing Theoretical Bounds from Measurements on One Dataset

## 1. Two Different Questions About Algorithm Cost

When evaluating an algorithm, we must distinguish:

1. **Theoretical bound:** As input size `n` varies, how can the number of operations or memory required by the algorithm grow, and under which assumptions? This is a statement about a **family of inputs** and a computational model.
2. **Empirical measurement:** How much time, memory, or resources does a specific implementation take when run on a **specific dataset**, device, JVM, and configuration? This is a conditional observation affected by the measurement environment.

For example, binary search on a sorted array has worst-case time bound O(log n), whereas linear search has bound O(n). That **does not mean** every binary search run takes fewer nanoseconds than every linear search run. For very short arrays, targets near the front, or cache-friendly access, linear search may be faster in a measurement. These two facts do not contradict each other: one describes asymptotic growth as `n` grows large in a defined model; the other describes actual time on a particular instance.

| Criterion | Theoretical bound | Measurement on a dataset |
| --- | --- | --- |
| Subject | Algorithm and family of valid inputs | Implementation, dataset, machine, and run |
| Quantity | Operation counts, accesses, auxiliary space... | ns, ms, throughput, allocated memory... |
| Dependence on `n` | Function analysis in terms of size `n` | Observation at one or a few specific sizes |
| Result | O, Ω, Θ, or tighter formulas | Measured values with units, variance, conditions |
| Basis | Reasoning, operation counting, proofs | Experimentation and measurement |
| Limitations | Depends on model and assumptions | Depends on data, setup, noise |
| Cannot conclude | Does not give absolute wall-clock time | Does not by itself prove bounds for all inputs |

Both are useful: theoretical analysis tells us scalability in principle; measurement helps select and tune an implementation in a real usage context.

## 2. You Must Define `n`, Input Domain, and Cost Model

Before writing O(n) or O(log n), answer three questions:

- **What is `n`?** Array element count, vertex count V and edge count E, string length, digit count, query count, or total data size? For graphs we usually need T(V, E), rather than forcing everything into a vague `n`.
- **What properties do valid inputs have?** Already sorted, nonnegative weights, acyclic, balanced structure... These assumptions govern which bounds apply.
- **Which cost is counted?** Key comparisons, additions, array operations, memory accesses, auxiliary space cells, or RAM-model time. An operation treated as "constant" in a simple model may not have fixed latency on real hardware.

The cost of a specific input `x` can be written C(x). Once size is fixed, worst-case cost has the form:

~~~text
T_worst(n) = max { C(x) : x is a valid input of size n }
~~~

This is the maximum **across the entire family of valid inputs of size `n`**. A single measurement C(x₀) reveals only the cost of x₀; it does not determine the maximum over all `x`.

If processing `n` array elements and inspecting each element once with constant cost, inspection count grows linearly with `n`. However, if "inspecting an element" includes processing variable-length strings, that cost must be included too. Choose a cost model only after understanding the actual behavior.

## 3. Understanding O, Ω, and Θ Accurately

For a cost function T(n) that is nonnegative for sufficiently large `n`, and a positive function f(n):

- **O(f(n)) — asymptotic upper bound:** there exist constants c > 0 and n₀ such that T(n) ≤ c·f(n) for all n ≥ n₀.
- **Ω(f(n)) — asymptotic lower bound:** there exist c > 0 and n₀ such that T(n) ≥ c·f(n) for all n ≥ n₀.
- **Θ(f(n)) — asymptotic tight bound:** belongs to both O(f(n)) and Ω(f(n)), meaning growth is sandwiched above and below by constant multiples of f(n) for sufficiently large `n`.

These notations **do not automatically mean worst case**. We can say T_best(n) = Θ(1), T_worst(n) = Θ(n), and T_average(n) = Θ(n) for linear search under appropriate assumptions. Always state which variant is under analysis.

An algorithm with T(n) = 3n + 7 is O(n), Ω(n), and Θ(n). Thus saying "the algorithm's complexity is O(n²)" only states an upper bound; for T(n) = 3n + 7, O(n²) is also true yet looser than O(n). When claiming tight growth rate, use Θ and supply the matching reasoning. Saying "lower bound Ω(n)" also does not mean "every algorithm for the problem needs Ω(n)": concluding a **problem lower bound** requires proving it for all algorithms in the active model, not just one specific algorithm.

Asymptotic notation drops fixed constant multipliers, lower-order terms, and a finite size prefix. Thus:

~~~text
T_A(n) = 100n
T_B(n) = n log₂ n
~~~

Both have different growth expressions, yet for small `n`, the factor 100 can make A perform more operations than B. When `n` is very large, `n log n` grows faster than `n`. A single value of `n` cannot determine an asymptotic relationship.

## 4. Best Case, Worst Case, Average Case, and Amortized

**Best case** is the valid input of size `n` with minimum cost. **Worst case** has maximum cost. **Theoretical average case** requires an **explicitly declared probability distribution** over inputs; without a distribution, saying "average" can be meaningless.

Example with linear search in an `n`-element array:

- When `target` is at the very first slot, elements checked = 1: best case Θ(1).
- When `target` is absent, all `n` elements must be checked: worst case Θ(n).
- If `target` is guaranteed present, each slot has probability 1/n, and elements are distinct, average checks = (n + 1)/2: average case Θ(n).
- If `target` has a high probability of absence, the mean depends on that probability as well; `(n + 1)/2` cannot be used blindly.

**Amortized analysis** is a separate concept: evaluating average cost over a **specified sequence of operations** and proving total cost is bounded, even though occasional single operations are expensive. For instance, a dynamic array growing capacity by a fixed factor has an append operation that occasionally copies many elements, yet append cost is *amortized* O(1) in the right model. This does not mean every append is O(1) in the worst case, nor is it "average time measured over 10 runs."

A statistic from an empirical dataset — such as "mean 12 μs over 100 chosen queries" — is a **sample mean**. It represents future operation only when the data selection and measurement conditions are truly representative.

## 5. Comparison Example: Linear Search vs. Binary Search

Assume the data is an ascending `int` array with distinct elements and random access. Both algorithms return the index of `target`, or `−1` if absent.

| Condition / property | Linear search | Binary search |
| --- | --- | --- |
| Requires sorted data? | No | Yes |
| Check strategy | Scan left to right | Compare middle element of remaining interval |
| Best case | Θ(1) | Θ(1) |
| Worst case | Θ(n) | Θ(log n) for sufficiently large `n` |
| Auxiliary space (iterative) | Θ(1) | Θ(1) |
| Experiments may be affected by | Memory contiguity, target position | Conditional branches, memory access pattern, cache |

When `n` is a power of 2 and `target` is the **last element**, linear search inspects `n` positions. The binary search variant using a closed index interval and halving inspects `log₂(n) + 1` positions for these `n`:

| n | Linear positions checked | Binary positions checked |
| ---: | ---: | ---: |
| 128 | 128 | 8 |
| 4,096 | 4,096 | 13 |
| 65,536 | 65,536 | 17 |

These are **algorithm step counts on one chosen input**, not nanoseconds. Each binary step may involve multiple branch comparisons and non-contiguous memory accesses; each linear step can benefit from contiguous cache lines. Do not convert the ratio 65,536/17 into a promise of "3,855× faster" on real hardware.

Also consider the overall workflow: if the array is **unsorted**, using binary search may require paying sorting cost upfront, typically O(n log n) with an appropriate comparison sort, followed by O(log n) per query. For `q` queries on the same reused data, total bound can be O(n log n + q log n). If there is only one query, an O(n) linear scan may be more sensible. Comparing them without counting data preparation compares two **different operational problems**.

## 6. Empirical Timing Must Be Placed in Context

A measurement outcome can be thought of as:

~~~text
observedTime = measure(implementation, dataset, environment, procedure)
~~~

It depends at least on:

1. **Dataset:** size `n`, value distribution, hit/miss ratio, duplicate rate, target placement, ordering, whether data is already cached.
2. **Implementation:** language, data structure, error checking, library choice, optimization level, memory allocations.
3. **Environment:** CPU, RAM, background load, power limits, cache state, OS, JVM version, garbage collector.
4. **Procedure:** startup time, warm-up, repetition count, execution order of candidates, aggregation method, whether input creation/file I/O is included in timing.

A freshly started Java program may not yet be JIT-optimized like a warmed-up program. Garbage collection pauses or background OS tasks can make occasional runs spike. For very short operations, loop, timer, and call overhead can dominate. Thus, a single measurement is usually unreliable for close comparisons.

**System.nanoTime()** is suitable for measuring elapsed intervals between two points within the same process; its absolute value has no wall-clock meaning. **System.currentTimeMillis()** is a calendar clock whose resolution and time adjustments make it unsuitable for microbenchmarking. However, using `nanoTime()` does not automatically turn a manual loop into a valid benchmark: the JVM can still optimize code, warm up differently, and introduce noise.

When observing memory, clarify whether referring to **theoretical auxiliary space**, **allocated heap**, **live heap used**, **process RSS**, or **peak memory usage**. Different metrics cannot substitute for one another.

## 7. Java 17 Practice: One Query Set, Two Approaches

The standalone program below creates an ascending integer array and an identical list of 3,000 queries for each size. One-fifth of the queries intentionally miss (`target = −1`), while the rest query existing elements. Both algorithms process the **exact same query set**. The program verifies that both return matching answers, warms up each method, measures 5 repetitions, and takes the median of **time per repetition / query count**.

Save as **TheoryVsMeasurement.java**:

~~~java
import java.util.Arrays;
import java.util.Locale;

public final class TheoryVsMeasurement {
    private static volatile long sink;

    private TheoryVsMeasurement() {}

    static int linearSearch(int[] a, int target) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] == target) {
                return i;
            }
        }
        return -1;
    }

    static int binarySearch(int[] a, int target) {
        int left = 0;
        int right = a.length - 1;
        while (left <= right) {
            int mid = left + (right - left) / 2;
            int value = a[mid];
            if (value < target) {
                left = mid + 1;
            } else if (value > target) {
                right = mid - 1;
            } else {
                return mid;
            }
        }
        return -1;
    }

    // Number of array positions probed for this specific target.
    static int binaryProbes(int[] a, int target) {
        int left = 0;
        int right = a.length - 1;
        int probes = 0;
        while (left <= right) {
            int mid = left + (right - left) / 2;
            probes++;
            int value = a[mid];
            if (value < target) {
                left = mid + 1;
            } else if (value > target) {
                right = mid - 1;
            } else {
                return probes;
            }
        }
        return probes;
    }

    static long timeBatch(int[] a, int[] targets, boolean useBinary) {
        long checksum = 0;
        long start = System.nanoTime();
        for (int target : targets) {
            checksum += useBinary
                    ? binarySearch(a, target)
                    : linearSearch(a, target);
        }
        long elapsed = System.nanoTime() - start;
        sink = checksum; // Make the computed answers observable.
        return elapsed;
    }

    public static void main(String[] args) {
        int[] sizes = {128, 4096, 65536};
        final int queryCount = 3000;

        for (int n : sizes) {
            int[] data = new int[n];
            for (int i = 0; i < n; i++) {
                data[i] = i * 2;
            }

            int[] targets = new int[queryCount];
            for (int i = 0; i < queryCount; i++) {
                // These sizes are powers of two. Make repeatable queries.
                int index = (int) (((long) i * 1103515245L + 12345L)
                        & (n - 1L));
                targets[i] = i % 5 == 0 ? -1 : data[index];
            }

            for (int target : targets) {
                int linear = linearSearch(data, target);
                int binary = binarySearch(data, target);
                if (linear != binary) {
                    throw new AssertionError("Search result mismatch");
                }
            }

            for (int warmup = 0; warmup < 3; warmup++) {
                timeBatch(data, targets, false);
                timeBatch(data, targets, true);
            }

            long[] linearSamples = new long[5];
            long[] binarySamples = new long[5];
            for (int rep = 0; rep < 5; rep++) {
                linearSamples[rep] = timeBatch(data, targets, false);
                binarySamples[rep] = timeBatch(data, targets, true);
            }
            Arrays.sort(linearSamples);
            Arrays.sort(binarySamples);

            double linearNs = linearSamples[2] / (double) queryCount;
            double binaryNs = binarySamples[2] / (double) queryCount;

            System.out.printf(Locale.ROOT,
                    "n=%d | last probes: linear=%d, binary=%d"
                    + " | median: linear=%.1f ns/query, binary=%.1f ns/query%n",
                    n, n, binaryProbes(data, data[n - 1]),
                    linearNs, binaryNs);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac TheoryVsMeasurement.java
java TheoryVsMeasurement
~~~

The program prints **three lines**, each showing the number of positions probed on the last-element target and measured timings. The probe-count part is deterministic:

~~~text
n=128   -> last probes: linear=128, binary=8
n=4096  -> last probes: linear=4096, binary=13
n=65536 -> last probes: linear=65536, binary=17
~~~

The arrows above **extract only the step-count portion**, not verbatim stdout: actual lines also include timing fields, such as "median: linear=... ns/query, binary=... ns/query". **The `ns/query` values have no fixed numeric answer** and must be taken from the machine running the code; never fabricate timings in reports. The probe-count pair also applies to the "target is last element" query, whereas timing measures a mixed query workload; do not directly compare the last-element probe ratio with the mixed-workload time ratio.

Because this program only illustrates how to structure a measurement, its output should not be treated as a publishable rigorous benchmark. For serious JVM microbenchmarking, use **JMH (Java Microbenchmark Harness)** with proper warm-up, measurement, fork, state, and blackhole settings; JMH is an external library/tool, **not** bundled simply by installing JDK 17. Even with JMH, inputs and test environments must still be designed to fit the goal.

## 8. A More Reliable Experimental Workflow

1. **State the exact question to measure.** For instance, "for ascending arrays with 80% hit queries and 20% miss queries, how does median time/query change as `n` grows?" The question must reflect realistic workloads.
2. **Verify correctness.** Compare against a simple oracle or property checks on valid inputs before measuring. A fast yet wrong algorithm is not a valid contender.
3. **Choose meaningful sizes `n`.** Pick multiple small and large scales, preferably spaced multiplicatively to observe trends. Do not infer a growth curve from a single data point.
4. **Control input characteristics.** Same size does not imply same difficulty: targets at front, back, absent, or skewed distributions can differ dramatically.
5. **Define measurement boundaries.** If array creation or sorting happens in the real system, report it separately or measure end-to-end; if measuring queries only after preprocessing, state so explicitly.
6. **Repeat and report dispersion.** Proper warm-up, multiple runs/forks, report median along with range or quantiles; record repetition count. Avoid picking only the single best timing.
7. **Reduce noise and dead-code elimination.** Limit background load, monitor GC/JIT, ensure computed outputs are consumed, avoid overly short measurements; vary execution order to detect cache or ordering bias.
8. **Report reproducibility details.** Java version, OS, CPU, JVM flags, input specification, generation seed, units, iterations, and aggregation method all matter.
9. **Compare theory with experiment.** An observed trend may *align* with a predicted bound, yet is not an asymptotic proof. If they diverge, inspect data domain, cost units, code, JIT, and preprocessing.

A useful experiment report separates **hypothesis**, **conditions**, **measurement units**, **observed numbers**, **uncertainty**, and **scoped conclusion**. For example: "In environment X, on query set Y and sizes `n` in Z, implementation A has a lower median than B" is a testable claim. Saying "A is always faster than B because O(log n) < O(n)" overgeneralizes.

## 9. Interpreting Numbers and Avoiding Wrong Conclusions

### One Data Point Does Not Determine Growth Order

Suppose two algorithms both take 2 ms at n = 1,000 in a test. This does not prove they share the same Θ(n), the same worst-case bound, or the same cost at n = 1,000,000. Two functions can intersect at one point while differing completely in growth. To explore trends, measure across multiple sizes and control distributions; to establish bounds, analyze the algorithm.

### Speedup Ratios Apply Only to the Measured Context

If on the same dataset and procedure A takes t_A and B takes t_B (both positive), the ratio t_A / t_B describes the speed **of that specific test**. That ratio is not an asymptotic operation-count ratio and does not automatically transfer to other inputs or machines. For small measurements, inspect variance before interpreting a few-percent difference.

### Theoretical Models Are Not CPU Cycles

An O(log n) bound may count probed elements, whereas a memory read hitting a different cache region has far higher latency than sequential reads. Hardware performance also depends on branch prediction, vectorization, memory allocations, and GC interaction. Conversely, an algorithm with a worse asymptotic bound can still perform well for typical data sizes. Consider correctness, real data, development time, and implementation simplicity together.

### Distinguish Single-Query Cost from Sequence Cost

If 10,000 queries run on an unchanging dataset, investing in sorting or building an index can be amortized across many queries. If only 1 query is needed, preprocessing cost may dominate. When reporting, state `n`, query count `q`, data update frequency, and structure build/maintenance cost.

## 10. Common Pitfalls

- **Reading O(n) as "takes `n` milliseconds."** Big-O has no time units; it describes the growth rate of the chosen metric.
- **Looking at a chart and "proving" Θ(n).** A finite set of measured points does not prove a statement for all sufficiently large `n`.
- **Omitting best/worst/average.** Finding a match right at the start does not represent linear search's worst case.
- **Confusing O and Θ.** O(n²) can be a valid yet loose upper bound for an algorithm actually taking Θ(n); do not claim exact growth rate from an upper bound alone.
- **Using data violating preconditions.** Binary search results on an unsorted array cannot validate the algorithm.
- **Measuring two methods on two different datasets.** Compare on identical distributions, sizes, and conditions, or explain the difference.
- **Timing data generation in one method and omitting it in the other.** Use identical boundaries or report each stage separately.
- **Skipping JVM warm-up, running once, or failing to prevent computation elimination.** Easily produces noisy readings or fails to measure the intended computation.
- **Changing units without noting it.** Distinguish `ns/query`, `ms/batch`, `queries/s`; throughput and latency are different quantities.
- **Assuming lower measured time means better in every respect.** Consider memory, stability, edge cases, preparation cost, and correctness.

## 11. Checklist When Reading an Analysis or Benchmark Result

Before trusting a claim that "algorithm A is better than B," ask:

- What is size `n`, and does the data satisfy both algorithms' preconditions?
- Does the O/Ω/Θ statement refer to best, worst, average, or amortized? What is the cost model?
- Are preprocessing, allocations, and query counts accounted for consistently?
- On which machine/JVM, which inputs, and over how many runs were measurements taken?
- Are units, median, dispersion, and measurement error reported?
- Do both versions return **equivalently correct results** on the same data?
- Is the conclusion scoped to measured conditions or overgeneralized?

**Core principle:** Theoretical bounds explain growth rates and provable limits; measurements show observed performance on specific data and hardware. Use bounds to reason about scalability, use experiments to choose implementations in real contexts, and always state the assumptions behind every conclusion.
