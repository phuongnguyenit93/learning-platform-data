# Common Pool Overhead and Appropriate Data Thresholds for Array Processing in Java

## 1. Problem: `parallel` Does Not Mean Faster

Java provides **array** operations with both sequential and parallel versions, notably since Java 8:

- **`Arrays.sort(array)` and `Arrays.parallelSort(array)`**: in-place sorting. The parallel version can split the array into smaller chunks, sort the chunks, and merge them.
- **`Arrays.setAll(array, generator)` and `Arrays.parallelSetAll(array, generator)`**: assigns each element's value based on its index. The parallel version can process indices concurrently.
- **`Arrays.parallelPrefix(array, operator)`**: computes an in-place *prefix* accumulation using an **associative** operator, e.g. turning `[1,2,3,4]` into `[1,3,6,10]` under addition.

These APIs remain supported on modern JDKs. What they share: **parallelism pays fixed and variable costs before delivering any benefit**. With small arrays or simple operations, the sequential version can be faster. With large arrays, genuinely idle CPU cores, and enough work per branch, parallel execution *has a chance* to perform better.

This lesson analyzes two practical questions:

1. **Where does ForkJoin common pool overhead come from, and why can it slow down array operations?**
2. **How do you determine an appropriate array size threshold** for `parallelSort`, `parallelSetAll`, or `parallelPrefix` without inventing a fixed magic number?

> There is no universal rule like "arrays of 8,192 / 10,000 / 100,000+ elements should call `parallelSort`". Internal constants of a particular OpenJDK version are not speedup thresholds guaranteed by the Java API.

### 1.1. Matching APIs to Goals

| Goal | Sequential approach | Parallel-capable approach |
| --- | --- | --- |
| Sort `int[]` | `Arrays.sort(a)` | `Arrays.parallelSort(a)` |
| Sort `T[]` with comparator | `Arrays.sort(a, cmp)` | `Arrays.parallelSort(a, cmp)` |
| Fill values by index | `Arrays.setAll(a, i -> ...)` | `Arrays.parallelSetAll(a, i -> ...)` |
| Cumulative total at each position | Sequential accumulation loop | `Arrays.parallelPrefix(a, Integer::sum)` |
| Need only the final total | Loop or `Arrays.stream(a).sum()` | Can try parallel primitive stream; **no need** to build a whole prefix array |

`parallelSort` and `parallelSetAll` update **the passed-in array**, without automatically creating a copy. To preserve the input, use `clone()` or an appropriate copy method. `parallelPrefix` also modifies the array in place.

## 2. What Is the ForkJoin Common Pool?

`ForkJoinPool` is an execution mechanism for divide-and-conquer (*fork/join*) tasks in `java.util.concurrent`. It supports *work-stealing*: workers can take tasks from other workers when pending work remains.

`ForkJoinPool.commonPool()` is a pool **shared across the JVM** by many activities using the Fork/Join mechanism. Per the `Arrays.parallelSort` contract, **the ForkJoin common pool is used to execute parallel tasks for this algorithm**. When an array is small enough, the implementation can take the sequential `Arrays.sort` path instead of spawning Fork/Join tasks.

Conceptual diagram for sorting an array:

```text
Original array
   |
   +-- split left segment --------> worker A: sort left segment
   |
   +-- split right segment -------> worker B: sort right segment
                                               |
                merge both sorted segments <---+
                           |
                      sorted array
```

This figure only illustrates the workflow; task count, branch count, execution order, and degree of parallelism depend on the JDK, size, and environment.

### 2.1. What Are the Consequences of Sharing the Pool?

- **There is no dedicated new worker per element.** Many elements are handled within one task; task scheduling is not free.
- **The pool may already be busy** with other Fork/Join work. If those tasks also demand CPU or block, array-processing latency can increase.
- **There is contention for CPU, caches, and memory bandwidth.** Adding workers does not guarantee more data processed per second.
- **Multiple requests calling parallel operations concurrently** can degrade overall service throughput even when each individual request performs well in an isolated test.
- **The pool is not a transaction manager.** A failing task does not automatically roll back array mutations.
- **You cannot pass a custom `Executor`/`ForkJoinPool` to `Arrays.parallelSort(a)`** via standard overloads. If a system requires strict resource isolation, consider a different parallel architecture instead of assuming a hidden pool parameter exists.

Some other Java APIs may also use the common pool under their own mechanisms and conditions; do not infer that **all** asynchronous tasks default to sharing that pool.

### 2.2. Inspecting Pool Info, Without Inferring Speedup

```java
import java.util.concurrent.ForkJoinPool;

int targetParallelism =
    ForkJoinPool.getCommonPoolParallelism();
int visibleProcessors =
    Runtime.getRuntime().availableProcessors();
```

This is an illustrative snippet inside a method. `getCommonPoolParallelism()` describes the **target parallelism** level of the common pool, not how many workers are running the current operation. `availableProcessors()` is the processor count visible to the JVM in that environment, **not** idle CPU capacity or a guaranteed speedup factor.

Runtime configuration, container CPU quotas, concurrent requests, and other workloads all impact actual available capacity. Do not arbitrarily tune the JVM-wide `java.util.concurrent.ForkJoinPool.common.parallelism` property just to speed up one array: it affects a shared resource, and pool configuration/observability details vary across JDKs.

## 3. Breaking Down Parallel Costs: Splitting, Scheduling, Merging, and Memory

With sequential operations, cost comes mainly from the array algorithm itself. With parallel operations, additional terms apply:

```text
T_sequential ≈ T_sequential_algorithm

T_parallel   ≈ T_splitting
             + T_ForkJoin_scheduling
             + T_branch_work
             + T_merging
             + T_memory_sync_and_contention
```

Another qualitative model:

```text
T_parallel ≈ Overhead + Work / P_effective + Merge + MemoryCost

P_effective <=? available cores, often below the ideal;
no simple formula accurately predicts all array types.
```

Concrete cost components:

1. **Splitting the array:** calculating subranges, creating/dispatching tasks, and deciding when to stop splitting.
2. **Fork/Join scheduling:** pushing tasks to queues, stealing work, synchronizing join points; work-stealing helps, yet is not free.
3. **Work on branches:** sorting subranges, invoking comparators, or computing values from generators.
4. **Merging:** for `parallelSort`, sorted subarrays must be merged; this is real work and carries memory cost.
5. **Caches and bandwidth:** multiple workers reading/writing large arrays can increase cache misses or saturate memory bandwidth.
6. **Contention with other work:** the common pool and CPUs may be serving other parts of the application; impact grows sharply under concurrent load.
7. **Allocation and GC:** parallel sorting may use extra working buffers; for object types, comparators or key extractors can also allocate temporary objects.

**Important trade-off:** parallel sorting does not necessarily save **total CPU time**. It can reduce the *latency* of a single sort by consuming **more CPUs simultaneously**, affecting throughput and latency of other requests.

### 3.1. Memory Cost of `Arrays.parallelSort`

`Arrays.parallelSort` documentation describes a **parallel sort-merge** algorithm, which may require additional working storage **not exceeding the size of the array or range being sorted**, as stated in the corresponding overloads.

Therefore, consider the RAM budget when sorting multiple large arrays concurrently. Do not look only at CPU cores: heap limits, GC, and merge buffers can determine whether parallelism is viable.

`Arrays.sort` can also require temporary memory depending on array type and implementation; do not claim it allocates strictly zero memory. Choose the right approach only after accounting for actual memory cost.

## 4. Which "Appropriate Data Threshold" Do You Mean?

There are **two distinct concepts** frequently conflated:

### 4.1. Internal Splitting Threshold in the Implementation

In the `Arrays.parallelSort` specification, when subarray size reaches a **minimum granularity**, the algorithm sorts that subarray using `Arrays.sort`. If the initial array is smaller than the splitting threshold, execution can directly take the sequential path.

This is an **algorithmic detail described by the JDK**, not a public application setting or a guarantee that "above the threshold is faster". Exact sizes, task counts, and heuristics vary across JDK versions, array types, and environments. Do not hard-code a constant read from JDK source code as a **universal business threshold**.

### 4.2. The Application's Performance Break-Even Point

The *break-even point* is the size or workload at which:

```text
Parallel time (including overhead)
           <
Sequential time
```

The actual threshold depends on at least:

- **Element count `N`** and array type: `int[]`, `long[]`, `double[]`, `String[]`, custom objects.
- **Comparison cost:** comparing integers is cheap; comparators computing multiple fields or complex attribute extraction can be heavier.
- **Data distribution:** random, ascending/descending, nearly sorted, or heavily duplicated values.
- **Effective parallelism:** CPU cores, container limits, common pool load, and scheduler.
- **Memory cost:** array size, merge buffers, GC, and memory bandwidth.
- **Measurement goal:** single-operation latency, throughput per second, p95/p99 under load, or CPU utilization.

A dataset of `N=100_000` might be a good candidate on an unloaded multi-core machine yet ineffective in a CPU-throttled container or saturated service. Thus, **benchmarking across multiple data sizes** is what establishes an operational threshold.

### 4.3. Do Not Use One Threshold Across All APIs

`parallelSort` pays **sort + merge** overhead. `parallelSetAll` does not merge elements into sorted order, yet if the generator just returns `i+1`, the work is too trivial and can lose to `setAll`. `parallelPrefix` coordinates cumulative partial results, giving yet another break-even point.

The same `N` does not imply the same workload. Instead of asking "how many elements in the array?", ask "how much CPU does each element cost, is the work cleanly splittable, and what merging does the algorithm require?".

## 5. `Arrays.sort` and `Arrays.parallelSort`: Choosing by Data

### 5.1. Direct Comparison on Primitive Arrays

```java
int[] original = {5, 1, 4, 2, 3};
int[] sequential = original.clone();
int[] parallel = original.clone();

Arrays.sort(sequential);
Arrays.parallelSort(parallel);

boolean same = Arrays.equals(sequential, parallel); // true
```

This is a snippet inside a method (requiring `import java.util.Arrays;`). Both results are `[1,2,3,4,5]`. `clone()` matters because both `sort` and `parallelSort` mutate the passed array; running sequential first and parallel second on the same array means the two runs **no longer have the same input**.

For primitives, the default order is the corresponding numeric order; types like `float`/`double` add comparison rules for `NaN` and signed zero, so follow the `Arrays.sort` contract instead of substituting a naive `a < b`.

### 5.2. Sorting Object Arrays and Comparator Cost

```java
Employee[] employees = { /* valid Employees */ };

Arrays.parallelSort(employees,
    Comparator.comparingInt(Employee::score)
              .thenComparing(Employee::id));
```

This is an **illustrative snippet**, requiring an `Employee` class with `score()` and `id()`, plus imports for `Arrays` and `Comparator`. If the comparator is very light, splitting/merging overhead may dominate on small arrays. If the comparator is heavy, each branch does more work, provided the comparator is contract-compliant, **stateless**, and does not mutate inputs or compared data.

`Arrays.parallelSort(T[], Comparator)` **guarantees a stable sort**: elements considered equal by the comparator (`compare == 0`) keep their initial relative order. Yet "stable" does not mean the comparator automatically breaks ties between distinct IDs with equal scores; if business rules need a unique order, add an explicit tie-breaker.

To avoid boxing when comparing integer fields, `Comparator.comparingInt` is usually preferable to `Comparator.comparing` with `Integer` keys, though actual performance impact still needs measurement.

### 5.3. Sorting a Range: `fromIndex` Inclusive, `toIndex` Exclusive

```java
int[] a = {9, 5, 4, 1, 8};
Arrays.parallelSort(a, 1, 4);
// a = [9, 1, 4, 5, 8]
```

Only elements at indices `1,2,3` are sorted. There is no guarantee `parallel` is better for short ranges; in practice, small ranges are usually where sequential execution should be preferred when you have the choice.

### 5.4. Different Data Distributions Yield Different Speeds

Nearly sorted arrays can give `Arrays.sort` (especially for objects) opportunities to exploit existing structure; on large random arrays, parallel may gain more. Arrays with many duplicates, complex comparators, or large object values change merge and cache costs.

Therefore, benchmarks should test **multiple distributions**, rather than generating one random array and declaring a universal threshold.

## 6. `Arrays.parallelSetAll` and `Arrays.parallelPrefix`: Same Arrays, Different Costs

### 6.1. `parallelSetAll`: Generator Computes Each Position

```java
int[] values = new int[6];
Arrays.parallelSetAll(values, index -> index * index);
// [0, 1, 4, 9, 16, 25]
```

`parallelSetAll` invokes the generator by index to assign values in the array. The generator should be a **deterministic function of the index and immutable inputs**, independent of thread order or shared counters. If the generator is too cheap, parallel overhead can outweigh all useful work.

**Avoid:**

```java
AtomicInteger counter = new AtomicInteger();
Arrays.parallelSetAll(values, i -> counter.getAndIncrement());
```

This snippet illustrates using `AtomicInteger`, not an optimal pattern. Per-slot results depend on callback execution order, so it is no longer a verifiable function of the index. Atomicity only protects the counter update, without making ordering deterministic; contention on a shared variable also hurts performance. To get `values[i] = i`, write `i -> i` directly.

Per the API docs, if the generator throws an exception, `parallelSetAll` propagates an unchecked exception and **the array may be left in an indeterminate state** upon termination; do not expect rollback. Where all-or-nothing is needed, compute into a temporary array and publish only after success.

### 6.2. `parallelPrefix`: Associative Operator Requirement

`parallelPrefix` computes cumulative totals (prefix scan):

```java
int[] prefix = {1, 2, 3, 4, 5};
Arrays.parallelPrefix(prefix, Integer::sum);
// [1, 3, 6, 10, 15]
```

The value at index `i` is the accumulation from the first element through index `i`. To split ranges and combine results without changing semantics, the operator must be **associative**:

```text
op(op(a,b),c) == op(a,op(b,c))
```

Integer additions over controlled data ranges and suitable associative aggregations are common candidates. **Subtraction** is non-associative: `(10-3)-2 = 5` whereas `10-(3-2) = 9`, so do not pass `(a,b)->a-b` to parallel prefix when expecting sequential equivalence. The operator must also avoid side effects because it may run under varying partitions.

**Floating-point:** `double`/`float` addition involves rounding and is not strictly associative; `parallelPrefix(double[])` documentation permits results differing from sequential addition. When exact decimal results are required, pick an appropriate data model or aggregation method instead of relying on thread counts.

If the problem needs only **a single final sum**, `Arrays.stream(a).asLongStream().sum()` (for `int[]`) expresses that intent directly without computing an entire prefix array. To avoid `int` overflow on large sums, widen types or constrain value ranges.

## 7. Complete Java Example: Correct Output Does Not Prove Speedup

The code below uses only Java 8 APIs and runs on modern JDKs. It verifies:

1. `Arrays.sort` and `Arrays.parallelSort` yield identical order on **two copies of the same data**.
2. The original array stays intact when sorting copies.
3. `parallelSort` works properly on small arrays and index range `[fromIndex,toIndex)`.
4. **Stable** object sorting when multiple elements share the same score.
5. `parallelSetAll` and `parallelPrefix` produce predictable results with pure functions and associative operators.
6. Observing target parallelism without **using it as a performance conclusion**.

Create the file **`ArrayCommonPoolThresholdDemo.java`**:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.concurrent.ForkJoinPool;

public class ArrayCommonPoolThresholdDemo {
    static final class Student {
        final String name;
        final int score;

        Student(String name, int score) {
            this.name = name;
            this.score = score;
        }

        @Override
        public String toString() {
            return name + ":" + score;
        }
    }

    static boolean nonDecreasing(int[] values) {
        for (int i = 1; i < values.length; i++) {
            if (values[i - 1] > values[i]) {
                return false;
            }
        }
        return true;
    }

    static long checksum(int[] values) {
        long total = 0;
        for (int value : values) {
            total += value;
        }
        return total;
    }

    public static void main(String[] args) {
        int[] original = new int[20_000];

        // Deterministic initialization, avoiding unseeded randomness.
        Arrays.setAll(original,
            i -> ((i * 37 + 11) % 10_007) - 5_000);

        int[] sequential = original.clone();
        int[] parallel = original.clone();

        Arrays.sort(sequential);
        Arrays.parallelSort(parallel);

        System.out.println("Sort gives same result: "
            + Arrays.equals(sequential, parallel));
        System.out.println("Result is non-decreasing: "
            + nonDecreasing(parallel));
        System.out.println("Total value preserved: "
            + (checksum(original) == checksum(parallel)));
        System.out.println("Original array untouched: "
            + !Arrays.equals(original, sequential));

        int[] small = {5, -3, 1, 5, 0};
        Arrays.parallelSort(small);
        System.out.println("Small array: " + Arrays.toString(small));

        int[] range = {9, 4, 7, 2, 8};
        Arrays.parallelSort(range, 1, 4);
        System.out.println("Sorted range [1,4): "
            + Arrays.toString(range));

        Student[] students = {
            new Student("Lan", 90),
            new Student("An", 95),
            new Student("Binh", 90),
            new Student("Hoa", 88)
        };
        Arrays.parallelSort(students,
            Comparator.comparingInt(s -> s.score));
        System.out.println("Stable object sort: "
            + Arrays.toString(students));

        int[] generated = new int[6];
        Arrays.parallelSetAll(generated, i -> i * i);
        System.out.println("parallelSetAll: "
            + Arrays.toString(generated));

        int[] prefix = {1, 2, 3, 4, 5};
        Arrays.parallelPrefix(prefix, Integer::sum);
        System.out.println("parallelPrefix: "
            + Arrays.toString(prefix));

        int target = ForkJoinPool.getCommonPoolParallelism();
        System.out.println("Common parallelism >= 1: "
            + (target >= 1));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ArrayCommonPoolThresholdDemo.java
java ArrayCommonPoolThresholdDemo
```

**Exact stdout:**

```text
Sort gives same result: true
Result is non-decreasing: true
Total value preserved: true
Original array untouched: true
Small array: [-3, 0, 1, 5, 5]
Sorted range [1,4): [9, 2, 4, 7, 8]
Stable object sort: [Hoa:88, Lan:90, Binh:90, An:95]
parallelSetAll: [0, 1, 4, 9, 16, 25]
parallelPrefix: [1, 3, 6, 10, 15]
Common parallelism >= 1: true
```

**Why are the results reliable?**

- `Arrays.setAll` creates deterministic input. Both sorting algorithms run on **two identical copies**; `Arrays.equals` checks the entire resulting order rather than only comparing sums.
- Comparing checksums in `long` checks that no values were lost in the example; it is an auxiliary check, not a substitute for checking the full array.
- `Arrays.parallelSort(range,1,4)` affects only indices `1,2,3`. Other regions must stay unchanged.
- `Comparator.comparingInt(Student::score)` compares only scores. The order `Lan` before `Binh` is preserved for the tied score `90`, illustrating stable sort.
- `parallelSetAll` uses an **index-based** generator; output does not depend on execution schedule. `parallelPrefix` uses associative addition, producing predictable prefixes.
- `ForkJoinPool.getCommonPoolParallelism()` only verifies that the JVM reports a valid target parallelism level; it proves neither multi-thread execution nor faster speed.

The program **does not print timings** because there is no universal "standard performance stdout" across all machines. It is designed to verify **correctness** before measuring speed.

## 8. Benchmarking to Find the Practical Break-Even Point

To answer "how big is big enough?", benchmark on **your own application's data and environment**.

### 8.1. Setting Up an Experiment Matrix

Vary factors in a controlled manner:

| Factor | Cases to test | Question |
| --- | --- | --- |
| Size | `256`, `2_048`, `16_384`, `131_072`, `1_048_576`, or real sizes | When is parallel overhead paid back? |
| Array type | `int[]`, `long[]`, `double[]`, `T[]` | Do primitives and objects share the same break-even point? |
| Distribution | Seeded random, sorted, nearly sorted, many duplicates | Which shapes affect sort/merge? |
| Comparator | Light integer, multi-field, string compare, high CPU cost | Does work intensity shift the threshold? |
| CPU | Limited 1–2 vCPUs, many idle CPUs, saturated CPU | Does it help when effective parallelism is low? |
| Load | Single sort operation, many concurrent requests | Does it raise tail latency or hurt throughput? |
| Resources | Heap, allocation rate, GC, bandwidth | Does memory overhead degrade results? |

The sizes in the table **are only sample test points**, not Java-guaranteed thresholds. Each operation (`sort`, `setAll`, `prefix`) must be measured separately.

### 8.2. Fair Measurement: Identical Input Data, Never Sort an Array Twice

**Wrong:**

```java
long start1 = System.nanoTime();
Arrays.sort(data);
long t1 = System.nanoTime() - start1;

long start2 = System.nanoTime();
Arrays.parallelSort(data); // data was already sorted by the first call!
long t2 = System.nanoTime() - start2;
```

This is a **wrong illustration**, assuming variable `int[] data`. The two runs process two different input states. Draw no conclusions from `t1` and `t2`.

**Fair input setup:**

```java
int[] copyA = data.clone();
int[] copyB = data.clone();

long start1 = System.nanoTime();
Arrays.sort(copyA);
long t1 = System.nanoTime() - start1;

long start2 = System.nanoTime();
Arrays.parallelSort(copyB);
long t2 = System.nanoTime() - start2;

if (!Arrays.equals(copyA, copyB)) {
    throw new AssertionError("Different sort result");
}
```

This is a snippet inside a method needing `data` and `import Arrays`. It is better because both methods receive **identical data** and cloning happens before timing begins. However, this is still only **a rough measurement**: JIT, warm-up, GC, CPU scaling, scheduler, and cache state can make measurements fluctuate. For production environments, also account for copy cost if application design requires preserving the original.

### 8.3. Use JMH for Reliable Microbenchmarks

**JMH (Java Microbenchmark Harness)** is the appropriate tool when measuring differences between very short Java operations. A valid benchmark setup typically:

1. Prepares data in `@Setup` for the chosen size/config, with a fixed seed and representative distribution.
2. Uses **an unsorted copy** for each `sort` measurement; never runs repeatedly on the already-sorted array.
3. Compares `Arrays.sort` and `Arrays.parallelSort` under identical conditions. If the benchmark includes `clone` cost per invocation, **explicitly state** that the result measures total clone + sort cost for both options.
4. Includes warm-up, multiple measurement iterations, and multiple forks to reduce JIT/JVM state bias.
5. Avoids dead-code elimination: feeds results into JMH's consumption mechanism or returns benchmark outputs properly.
6. Separates **isolated latency** from **throughput under concurrent load**. The common pool can look fast for a single task yet contend under concurrent requests.
7. Records JDK, OS, vCPU count/CPU quota, heap, GC, common pool parallelism, and data sizes for reproducibility.

Without JMH, `System.nanoTime()` can assist preliminary exploration, yet **must not** be used from a single run to draw absolute conclusions.

### 8.4. Computing Speedup and Choosing a Threshold with a Safety Margin

```text
speedup = T_sequential / T_parallel

speedup > 1  -> parallel was faster in that measurement
speedup = 1  -> equivalent in that measurement
speedup < 1  -> parallel was slower in that measurement
```

**Hypothetical example, not a real benchmark:**

| Size | Sequential | Parallel | Speedup |
| --- | ---: | ---: | ---: |
| `1_000` | 0.1 ms | 0.6 ms | 0.17× |
| `100_000` | 8 ms | 6 ms | 1.33× |
| `1_000_000` | 100 ms | 42 ms | 2.38× |

From this illustrative table, **you cannot conclude a universal threshold** for all array types. Even for one application, choose a switching point only when repeated runs show gains **well above noise**, CPU/memory usage is acceptable, and real load remains suitable. Adding a *safety margin* helps avoid mode thrashing from minor metric fluctuations.

An application can actively pick `Arrays.sort` for small inputs and `Arrays.parallelSort` for large inputs **per a verified threshold**. Do not rely on a number measured on a laptop if deploying on servers or different containers.

## 9. When the Common Pool Is Contended: Looking at the Whole System

Suppose a web service handles many concurrent requests, each with an array of a few hundred thousand elements. In a single-request benchmark, `parallelSort` might lower latency. Yet when many requests do so simultaneously, all demand CPU and can contend for the common pool, causing:

- Increased task queuing delays or CPU saturation.
- Increased memory bandwidth/GC pressure from multiple concurrent merge buffers.
- Latency jitter on other requests, especially at p95/p99.
- Flat or lower total system throughput, even though an isolated sort ran faster.

Therefore, separate two goals:

- **Single-operation latency:** does `parallelSort` reduce completion time for one array when the system is lightly loaded?
- **Service throughput:** under concurrent load, are total requests/second and latency stability better?

No single choice optimizes both in every case. When you need **concurrency limits or resource isolation**, you can keep per-request `Arrays.sort` or move to an architecture with a dedicated executor and backpressure. `Arrays.parallelSort` itself does not accept a caller-supplied executor; never describe it as able to "swap the common pool" via a nonexistent overload.

`ForkJoinPool` fits CPU-bound divide-and-conquer work; long-running blocking I/O in the same pool can hinder workers from maintaining effective parallelism. Do not increase JVM-wide parallelism to mask I/O bottlenecks.

## 10. Decision Scenarios

| Practical problem | Initial hypothesis | Verification plan |
| --- | --- | --- |
| Sort `int[]` of tens/hundreds of elements | Very small task; parallel cost unlikely to pay off | Start with `Arrays.sort` |
| Sort `int[]` of millions of random elements | Opportunity to utilize multiple cores | Benchmark `sort` vs `parallelSort` on same input |
| Sort object array with multi-field comparator | Per-comparison work may be heavy; comparator must be pure | Measure comparator cost, GC, and stability |
| Sort nearly ordered array | Sequential algorithm can leverage structure | Test nearly-sorted distributions, not just random |
| Fill array with `i -> i * 2` | Very light generator | `Arrays.setAll` is usually a sound baseline |
| Fill values with heavy independent CPU math | Substantial work per index | Try `parallelSetAll` after verifying purity |
| Compute prefix sums on large array | Associative addition; all prefixes needed | Compare loop vs `parallelPrefix` |
| Need only final sum, not prefixes | Building full prefix array is wasted work | Use direct sum API appropriately |
| Service handling many arrays concurrently | Common pool, CPU, and memory contention | Measure service-wide throughput and tail latency |
| Container with small CPU quota | Little effective parallelism | Prioritize benchmarking directly in target environment |

The hypotheses in the table are only **engineering hypotheses**, not substitutes for real measurements.

## 11. Common Mistakes to Avoid

### 11.1. Treating "JDK Internal Milestones" as Business Rules

`Arrays.parallelSort` has a splitting threshold to avoid creating excessive tasks, yet that number is not a speedup promise. Do not write `if (n >= SOME_JDK_INTERNAL_NUMBER)` just because you saw that constant in a particular JDK's source code.

### 11.2. Measuring on an Array Already Sorted by the Previous Run

`sort` mutates the array in place. Benchmarks must clone/reset inputs so both approaches are measured on identical starting states.

### 11.3. Concluding Solely from `getCommonPoolParallelism()`

Target parallelism does not tell you how much CPU is free, how many tasks actually split, queue contention, or data speed. Do not print the parallelism number and assume speedup scales by that factor.

### 11.4. Generators or Comparators with Side Effects

`Arrays.parallelSetAll(a, i -> sharedCounter++)` is both unsafe and order-dependent. A comparator mutating state during comparisons can violate its contract and mis-sort. Use deterministic functions that do not interfere with the source being processed.

### 11.5. `parallelPrefix` with Non-Associative Operations

Subtraction, division, or `double` addition require careful review: results may diverge from sequential accumulation due to grouping or precision. Choose operators with appropriate semantics and test edge data.

### 11.6. Forgetting Memory Cost and Concurrent Load

One large array may utilize multiple cores, yet requires extra working storage. When processing many arrays concurrently, RAM, GC, and common pool contention all need measurement; lower single-operation latency does not guarantee better throughput.

### 11.7. Thinking Every "parallel" Call Forces Multiple Workers

The implementation may choose a sequential path for small data, CPU-limited machines, or specific conditions. An API named `parallelSort` promises **correct sorted output**, not a specific worker thread count or fixed percentage speedup.

### 11.8. Testing Unrepresentative Data

Random distributions do not resemble nearly-sorted data, high-duplicate arrays, or complex object comparators. Benchmarks must match production data and be reproducible.

## 12. Pre-Selection Checklist for `parallel`

1. **Right API:** need `sort`, `setAll`, or `prefix`? Should the original array be mutated?
2. **Right result:** do sequential/parallel sorts produce equal arrays? Is the comparator consistent? Is the prefix operator associative and side-effect-free?
3. **Workload:** how many elements, what array type, how heavy is the comparator/generator?
4. **Data shape:** random, ascending, descending, nearly sorted, many duplicates, nulls, or boundary values?
5. **Pool overhead:** does it split well, and are task creation and merge overheads significant?
6. **Resources:** actual available CPUs/vCPUs, heap, bandwidth, current common pool load?
7. **Fair benchmark:** two copies of identical input; warm-up, multiple iterations/forks, output validation?
8. **Goal:** optimizing single-operation latency or overall service throughput/p95?
9. **Threshold:** are gains clear and stable enough across loads/JDKs to set an operational threshold?
10. **Monitoring:** if data, hardware, or load changes, will you re-measure and adjust?

**Conclusion:** For arrays, treat `Arrays.sort` and sequential operations as the **baseline to measure against**, not "obsolete" approaches. `Arrays.parallelSort`, `Arrays.parallelSetAll`, and `Arrays.parallelPrefix` are valuable modern APIs when workloads are large enough, computations are splittable, and parallel resources genuinely help. **Appropriate thresholds must come from benchmarks and system-wide requirements**, not from method names or internal constants of one JVM version.

## 13. Official Documentation

The APIs and contracts in this lesson date from Java 8 and continue to be maintained; modern JDK documentation provides full details:

- [`Arrays` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html): `sort`, `parallelSort`, minimum granularity, ForkJoin common pool, `setAll`, `parallelSetAll`, and `parallelPrefix`.
- [`ForkJoinPool` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool, work-stealing, parallelism, and resource characteristics.
- [`Comparator` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): comparator consistency requirements when sorting objects.
- [`IntStream` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html): numeric operations without needing to allocate a full prefix array.
- [JMH — OpenJDK Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): microbenchmark methodology with warm-up, measurement, and forks.
