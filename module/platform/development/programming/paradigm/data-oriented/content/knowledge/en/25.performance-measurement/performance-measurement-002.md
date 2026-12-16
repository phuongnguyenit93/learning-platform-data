# Designing Comparative Measurements with the Same Algorithm and Same Data

In **DATA_ORIENTED_PROGRAMMING**, there are many ways to represent and process the same dataset: primitive arrays, object lists, row-oriented data (AoS), columnar data (SoA), direct loops, the Stream API, batch processing, or SIMD. Yet a faster-running program does not prove **what made it faster**. If you simultaneously change the algorithm, data types, input sizes, and measurement method, the timing difference can no longer answer the original question.

This lesson belongs to the **Performance Measurement** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The focus is on **designing a controlled comparison**: the same problem, the same logical data, the same correctness rules, the same cost scope, and changing only **the single factor being evaluated**. We will build a Java 17 baseline, outline a JMH benchmark, and then extend the mindset to layout, locality, GC, parallel processing, ECS, batching, and SIMD.

**Key message:** benchmarking is not a race to find the smallest number. It is an **experiment** to test a hypothesis about cost causes, with results that are reproducible and falsifiable.

## 1. Learning objectives

After this lesson, you will be able to:

- Write **measurable hypotheses** instead of broad claims such as “SoA is always faster than AoS”.
- Define the **unit of work**, inputs, outputs, error policy, numeric precision, and timing scope.
- Design A/B test pairs with the same algorithm and same dataset, changing only the execution method under study.
- Identify confounding variables: data type conversion, allocation, GC, JIT warm-up, cache, CPU frequency, scheduler, I/O, and execution order.
- Write a Java 17 example performing the same filter–sum operation using a `for` loop and `IntStream`, verified against an independent oracle.
- Organize microbenchmarks with **JMH** using the same `int[]`, multiple sizes, and multiple filter-pass ratios.
- Interpret time, throughput, dispersion, and relative speed without exaggerating precision.
- Distinguish **in-memory kernel** measurements from **end-to-end** measurements covering parsing, copying, batching, I/O, and output emission.
- Plan measurements for AoS/SoA changes, batch processing, SIMD, and multithreading without inadvertently trading away correctness.

## 2. What does “same algorithm and same data” mean?

Suppose a program processes `N` integer samples. Business requirement:

> Traverse **each element exactly once**, skip negative elements, sum non-negative elements into a `long` total, without mutating the input array.

For the data `[4, -3, 7, 0, -2, 11]`, the result is `22L`.

We want to compare two ways of writing this on the **same `int[]`**:

```java
// A — direct loop.
long sum = 0L;
for (int value : values) {
    if (value >= 0) sum += value;
}
```

```java
// B — sequential primitive stream.
long sum = java.util.Arrays.stream(values)
    .filter(value -> value >= 0)
    .asLongStream()
    .sum();
```

Both traverse every element, apply the same condition `value >= 0`, accumulate in the `long` domain, and do not write to the array. **The variable under study** is the pipeline expression/execution style, not the storage container type.

A comparison is **unfair** if structured as:

```text
A: int[] + for + long sum
B: ArrayList<Integer> + Stream<Integer> + boxing + int sum
```

Branch B changed **the data structure, object count, numeric type, overflow behavior, and traversal API**. The result might be interesting, but it does not support concluding “`for` is faster than `Stream`”.

### Three levels of “holding constant”

| What to hold constant | Example | Why |
| --- | --- | --- |
| **Same operation and semantics** | Same filter, same `long` sum, same missing/error policy | Avoid measuring two different problems |
| **Same input data** | Both variants read **the exact same array** in one experiment | Avoid mixing value-distribution or layout costs |
| **Same measurement scope** | Both measure only the computation, or both measure parse→compute→output | Avoid “hiding” costs outside one side's timer |

If the goal **itself is to compare memory layouts**, you may replace `int[]` with AoS/SoA, but then you must keep **the same logical data**, the same task, and explicitly document layout as the intended independent variable. Do not simultaneously alter the algorithm and attribute all differences to layout.

## 3. From opinion to a falsifiable hypothesis

A weak statement:

> “Stream is slow; using a for loop will optimize CPU.”

A measurable hypothesis:

> “With the same `int[]` array of 65,536 elements, filtering non-negative numbers and summing into `long` with `for` has a different mean time per execution than sequential `IntStream` when measured in JMH after warm-up. The difference may vary with size and non-negative ratio.”

A good hypothesis specifies:

1. **Measurement target:** time or throughput of **one full scan over `N` elements**.
2. **Conditions:** `N`, data type, pass ratio through the filter, JDK, CPU, run mode.
3. **Independent variable:** `for` implementation versus primitive stream.
4. **Dependent variables:** `ns/op`, `ops/s`, allocations/op, and variability.
5. **Correctness requirement:** both results must be equal for all valid inputs.
6. **What would falsify the hypothesis:** no clear difference above noise or reversal of results on realistic workloads.

Do not measure when the question is unclear: if you do not know whether “per operation” means one element or one batch, `100 ns/op` is almost meaningless.

## 4. Experimental design: change one factor at a time

```mermaid
flowchart TD
    A["Define correctness contract"] --> B["Fix dataset and workload"]
    B --> C["Choose one factor to compare"]
    C --> D["Test A/B for identical results"]
    D --> E["Run warm-up and repeated measurements"]
    E --> F["Measure variance, GC, and environment"]
    F --> G["Draw conclusions within measured scope"]
    G --> H["Re-verify with end-to-end workload"]
```

A controlled plan for the filter–sum task:

| Factor | Main experiment | Reason |
| --- | --- | --- |
| Source type | **Same `int[]`** | Avoid boxing and locality differences |
| Algorithm | Single pass, condition `>= 0`, `long` sum | Preserve semantics |
| Array values | Generated once in `@Setup` and reused | Both variants read the same logical bytes |
| Size `N` | Test 128, 65,536, 1,048,576 **in separate scenarios** | Check behavior across working-set sizes |
| Non-negative ratio | 10%, 50%, 90% **in separate scenarios** | Branch/distribution conditions affect cost |
| Computation style | `for` vs. sequential `IntStream` | **Factor under investigation** |
| Result | `long` consumed by JMH | Avoid benchmarking eliminated work |
| Timing | Same JMH mode/warm-up/forks | Reduce harness-induced bias |

Different values of `N` and valid ratios are **separate test cases**, not giving A `N=128` and B `N=1,048,576`. Within each case, **the same data is supplied to both A and B**.

### Pre-run checklist

- Is there **a reference output** or independent oracle?
- Is there an **allocation/conversion** step timed on only one side?
- Does either function **mutate the input** so subsequent runs see different data?
- Does lazy evaluation cause one branch not to **actually compute all** data?
- Do both branches share the same **overflow, floating-point, and null** rules?
- Is there a **work-volume discrepancy**, such as one side stopping early while the other scans everything?

If these questions lack clear answers, defer performance conclusions.

## 5. Verifying correctness with an oracle before measuring

A benchmark that runs fast yet returns wrong values is a failure. For integer summation, we can verify both variants against an **oracle using `BigInteger`**, run only outside the timed path:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Random;

public final class ComparableWorkDemo {
    public static long indexedLoop(int[] values) {
        if (values == null) throw new IllegalArgumentException("values");
        long sum = 0L;
        for (int i = 0; i < values.length; i++) {
            int value = values[i];
            if (value >= 0) sum += value;
        }
        return sum;
    }

    public static long primitiveStream(int[] values) {
        if (values == null) throw new IllegalArgumentException("values");
        return Arrays.stream(values)
            .filter(v -> v >= 0)
            .asLongStream()
            .sum();
    }

    // Independent oracle: does not use Stream or the indexed algorithm above.
    private static long reference(int[] values) {
        BigInteger total = BigInteger.ZERO;
        for (int v : values) {
            if (v >= 0) {
                total = total.add(BigInteger.valueOf(v));
            }
        }
        return total.longValueExact();
    }

    private static void check(int[] values) {
        int[] before = values.clone();
        long expected = reference(values);
        long byLoop = indexedLoop(values);
        long byStream = primitiveStream(values);

        if (expected != byLoop || expected != byStream) {
            throw new AssertionError("Variants differ from reference result");
        }
        if (!Arrays.equals(values, before)) {
            throw new AssertionError("A variant mutated the input");
        }
    }

    public static void main(String[] args) {
        check(new int[0]);
        check(new int[] {-5, -1});
        check(new int[] {0});
        check(new int[] {4, -3, 7, 0, -2, 11});
        check(new int[] {
            Integer.MAX_VALUE, Integer.MAX_VALUE, -1
        });

        Random random = new Random(2026L);
        int[] randomData = new int[10_000];
        for (int i = 0; i < randomData.length; i++) {
            randomData[i] = random.nextInt(2001) - 1000;
        }
        check(randomData);
        System.out.println("All verification checks passed.");
    }
}
```

Save to `ComparableWorkDemo.java` and run with:

```text
javac ComparableWorkDemo.java
java ComparableWorkDemo
```

In this lesson, **no commands are executed**; the example is provided for learners to run themselves. `BigInteger` serves as an easy-to-inspect oracle that catches overflow, but **do not put the oracle inside the microbenchmark** because it performs different work from the two variants being compared.

### Why use `long` in both branches?

Each element is an `int`, but `IntStream.sum()` returns `int` and can overflow. Therefore, using `asLongStream().sum()` is essential to preserve **the exact same result** as the `for` loop accumulating into `long`.

Within practical Java array lengths represented by `int`, the sum of all non-negative `int` values in one array still fits within `long`. With `long` sources, multiple accumulated arrays, or financial totals, the range must be re-evaluated. Do not use “we are only measuring speed” to ignore overflow.

## 6. Why a single `System.nanoTime()` call is usually not enough

A simple measurement might look like:

```java
long begin = System.nanoTime();
long result = ComparableWorkDemo.indexedLoop(values);
long elapsed = System.nanoTime() - begin;
System.out.println(result + ": " + elapsed + " ns");
```

`System.nanoTime()` is suitable for **elapsed time** within the same process, but this single number can be dominated by:

- **JIT warm-up/tiered compilation:** code not yet compiled or still being optimized mid-flight.
- **Class loading and initialization:** the first call pays costs outside the algorithm.
- **Allocation and GC:** memory from prior phases causes pauses or changes cache state.
- **Scheduler:** the OS pauses the thread to run other work.
- **CPU frequency/thermal:** clock speed shifts due to turbo, power, or heat.
- **CPU cache:** whether data is in L1/L2/L3 or needs DRAM, and whether the first pass incurs page faults.
- **Timer resolution and overhead:** too small an operation can sit near the noise floor of the timing mechanism.
- **Dead-code elimination/constant folding:** the compiler may skip work if the output does not affect observable behavior.

Measuring one pass cannot separate these causes. Calling `Thread.sleep` before each pass or running “a million times in a loop” by hand does not properly handle JIT, inlining, GC, or eliminated work.

For Java, **JMH (Java Microbenchmark Harness)** is usually the right starting point to measure small operations in a controlled way. Yet JMH does not magically eliminate differences in data, hardware, or contracts: you must still design the experiment properly.

## 7. JMH: same `int[]`, same filter–sum

The snippet below is a **JMH benchmark template** for JDK 17 using the two methods from `ComparableWorkDemo` in section 5. It requires a project with JMH integrated and cannot be compiled with plain `javac` alone without the dependency and benchmark runner.

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class SameDataBenchmark {
    @Param({"128", "65536", "1048576"})
    public int size;

    @Param({"10", "50", "90"})
    public int nonNegativePercent;

    private int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        values = new int[size];
        Random random = new Random(
            2026L + size * 31L + nonNegativePercent
        );
        for (int i = 0; i < size; i++) {
            boolean accepted =
                random.nextInt(100) < nonNegativePercent;
            values[i] = accepted
                ? random.nextInt(1001)
                : -1 - random.nextInt(1000);
        }

        // Check once outside the recorded measurement window.
        long a = ComparableWorkDemo.indexedLoop(values);
        long b = ComparableWorkDemo.primitiveStream(values);
        if (a != b) throw new AssertionError("Result mismatch");
    }

    @Benchmark
    public long indexedLoop() {
        return ComparableWorkDemo.indexedLoop(values);
    }

    @Benchmark
    public long primitiveStream() {
        return ComparableWorkDemo.primitiveStream(values);
    }
}
```

### Design explanation

1. `@State(Scope.Thread)` creates state per benchmark thread. In a **single-threaded** measurement, each variant uses an array prepared with the same parameters/seed; neither method mutates the input. When measuring multiple threads, state scope must be specified explicitly rather than assuming threads share one array.
2. `@Setup(Level.Trial)` **generates data outside the timed region**. Because the question is the cost of **traversing existing data**, we should not time `new int[]`, `Random`, or data loading.
3. For each `(size, nonNegativePercent)` pair, both benchmarks use **the same array-generation rule** and the same computation; never give one side all-positive data and the other random data.
4. Benchmark methods return `long` so the harness can consume the result, reducing the chance that work is eliminated. This does not replace inspecting bytecode/machine code when misleading optimizations are suspected.
5. `@Warmup`, `@Measurement`, and `@Fork` separate warm-up, sampling, and independent JVM runs. These parameters are **illustrative starting points**, not mandatory standards for every CPU/workload.
6. `Mode.AverageTime` reports **average time per invocation**, where one invocation performs **one scan of the whole array**. Do not confuse whole-array time with per-element time.

To measure **allocation/op**, you can use JMH's GC profiler, for example depending on how the runner is packaged:

```text
java -jar benchmarks.jar SameDataBenchmark -prof gc
```

This command is only an example if the project has already built a JMH `benchmarks.jar`. Do not assume every project has that file or that every JMH/GC profiler version reports the exact same metrics.

### Scope limits of conclusions

This benchmark evaluates **how one `int[]` traversal is written and executed**; it does not benchmark receiving JSON events, converting `List<Integer>` to `int[]`, writing results, or computing in ECS. If the product performs those steps on every request, additional end-to-end experiments are needed.

## 8. Warm-up, forks, and test order

The JVM can recompile machine code after observing hot paths. Therefore we must separate:

- **Warm-up:** run enough iterations so JIT and allocation behavior reach a relatively stable state for the measurement target.
- **Measurement:** collect multiple samples and check variability.
- **Fork:** run in independent JVM processes to reduce dependence on a single process's history.
- **Invocation/iteration:** distinguish individual method calls from a JMH time window executing many invocations.

There is no universal “3 warm-up iterations are enough” rule. A small loop may optimize quickly, while benchmarks involving class loading, GC, large heaps, or complex compilation require different conditions. Inspect iteration-by-iteration scores and cross-fork stability.

### Why vary or balance A/B order?

If you always run **A before B**, B may benefit from warm cache data, or conversely suffer from a hot CPU throttling down. Better practices are:

1. Use the harness to run variants across **multiple forks**.
2. For large experiments, balance or randomize **the order of independent runs**.
3. Record configuration and environment conditions in each session.
4. Avoid deciding from the fastest run of A and the slowest run of B.

Do not manually place `A(); B();` in a single benchmark loop and divide the time without considering cache carry-over and compiler optimizations; such a “paired” loop can also be biased.

## 9. Test data: size and distribution are two separate variables

A single `N=1,000,000` array says too little about a workload:

| Data property variable | Test examples | Why it can change performance |
| --- | --- | --- |
| Element count `N` | 128, 65,536, 1,048,576 | Fixed overhead differs from bandwidth/working set |
| Filter pass ratio | 0%, 10%, 50%, 90%, 100% | Branch behavior and addition count |
| Spatial layout of matches | Alternating, clustered, seeded random | Branch prediction and locality |
| Value magnitude | Small/large values in `int` range | Affects mainly semantics/overflow; do not assume integer addition cost changes |
| Ordering | Ascending, descending, random | Can affect cache/branches and search algorithms |
| Duplicate key ratio | 10 keys, 1 million keys | Hashing/group-by depends on cardinality and skew |
| Query repetition | Once, 100 times on same input | Is layout conversion cost amortized? |
| Payload size | Small objects, objects with large byte arrays | Working set, GC, and retention |

A **fixed seed** reproduces the same dataset, but a single seed can accidentally produce an unusually favorable pattern. After establishing a shared fixed seed for A/B, test multiple representative seeds and report per-workload results; never let variants A and B generate two different seeds within the same comparison.

### What must remain constant?

For **each** parameter tuple `(N, nonNegativePercent, seed)`, create one exact logical dataset. If comparing on the exact same `int[]`, keep both methods **read-only** on it. If a method mutates data, reset state under a rule measured/disclosed on both sides, or redesign the benchmark.

A common mistake is variant A **sorting the input in place** to boost locality, leaving B to run on the already-sorted array. Then A and B no longer face the same data conditions; clone/re-generate input before each run per contract, and account for clone cost in the appropriate scope.

## 10. Computation performance and pipeline performance are two questions

A microbenchmark might measure only:

```text
existing int[]  →  filter + sum  →  long
```

Whereas a real request might be:

```text
HTTP/JSON bytes → parse → validate → object/list
               → convert to int[] → filter + sum
               → serialize result → network
```

If a layout change reduces the kernel from `20 ms` to `5 ms` while converting into arrays costs an extra `30 ms` per request, **total request time can increase**, even though the kernel is noticeably faster.

### Separating measurements without contradiction

| Measurement | Includes | Answers |
| --- | --- | --- |
| **Kernel-only** | Data already ready, run a defined computation | Which computation/layout works best for the kernel? |
| **Preparation-only** | Parse, validate, copy, or build index/layout | What is the preparation cost? |
| **End-to-end** | Real input → prepare → compute → output/commit | Does the change help the real system? |
| **Repeated-query** | Prepare once, compute `K` times | When is preparation cost amortized? |

A report can present all four results. Never compare SoA's `kernel-only` against AoS's `end-to-end` and call it a comparison of two memory representations.

## 11. Comparing AoS and SoA: same logical data, change only layout

For simulation data, an operation might be:

```text
for each entity i:
    newX[i] = oldX[i] + velocityX[i] * dt
```

Two representations:

```java
record Motion(float x, float velocityX) {}
Motion[] rows;          // Logical AoS: each record has x and velocityX.

float[] x;              // SoA: x column.
float[] velocityX;      // SoA: velocityX column.
```

To measure **layout** rather than two different algorithms:

1. Generate one set of `(x[i], velocityX[i])` pairs with a defined seed and numeric range.
2. Build **both representations from the same set of pairs**, not using two independent random generators yielding different numbers.
3. Keep the same formula `x + v * dt`, the same element count, and the same rounding/overflow policy.
4. Have both branches write **results to separate buffers**, or both update in place with identical reset rules; avoid letting the second branch read values modified by the first.
5. Verify outputs by individual entity ID, not just by comparing total sums because an accidental row permutation could preserve the sum.
6. Measure **conversion time** from the business source to the target layout separately.

### Float precision and FMA

When changing layout or enabling SIMD, the runtime/compiler may regroup operations differently, causing rounding differences. If the contract requires bitwise-identical results, control operation order, evaluation rules, and FMA policy; if error is acceptable, define a justified tolerance before measuring. Never dismiss a mismatched entity or wrong unit as “acceptable float error”.

### AoS on the JVM is not guaranteed to be contiguous objects

`Motion[]` is an **array of references to `Motion` objects**, not an inline contiguous region containing `x,velocityX` per row under current Java semantics. SoA with `float[]` stores contiguous primitive payloads; AoS via record objects incurs different pointer-chasing/allocation costs. If another platform provides inline/value types, document the actual physical layout.

**Valid conclusion:** “On this JDK/CPU/dataset, changing layout for the same operation changes kernel and allocation costs in a measurable way.” **Invalid:** “SoA is always faster than every AoS across all sizes and all queries.”

## 12. Layout conversion cost and break-even point

Suppose we need to compute `K` passes over the same source. Let:

- `B_A`: preparation cost for representation A.
- `B_B`: preparation cost for representation B.
- `C_A`: cost of one compute pass on A.
- `C_B`: cost of one compute pass on B.

Total cost:

```text
T_A(K) = B_A + K × C_A
T_B(K) = B_B + K × C_B
```

If B has a faster kernel (`C_B < C_A`) but higher preparation cost (`B_B > B_A`), then B saves total time only when:

```text
K > (B_B - B_A) / (C_A - C_B)
```

This is the **theoretical break-even point** when costs are treated as constants. In practice, JIT, GC, cache, memory bandwidth, and data volume can cause `C_A/C_B` to change with `K`. Confirm with a repeated-query experiment.

If the system computes once and discards the data, SoA may not justify conversion cost; if many ECS systems scan the same columns across thousands of frames, layout conversion may pay off. **Data reuse count** is a critical measurement parameter.

## 13. Comparing batch vs. per-element: measure up to the publish boundary

Batch processing often reduces call count, allocations, network round-trips, or synchronization operations. But if you only measure:

```text
A: one instruction computing 1 item
B: one instruction computing 1 batch of 1,000 items
```

then `ns/op` on the two sides **do not share the same unit of work**. Normalize:

```text
ns/item = processing time / items actually completed
items/s = items completed / measured duration
```

In addition, verify identical policies:

- Validation per item, without skipping error cases in one branch.
- Write/commit semantics are identical; `at-least-once`, idempotency, and retries must not change silently.
- Short final batches must still be processed, without double-counting or dropping items.
- Individual item latency may increase while waiting for a full batch; higher throughput does not mean better latency for every request.
- Peak memory can grow as `maxBatchRows × maxInFlightBatches`; monitor both peak heap and queue depth.

When comparing batch against per-item, **the output unit and completion boundary** must match. If B only writes to an internal buffer without flushing/committing before the timer stops, the result is skewed.

## 14. SIMD: prove equivalence before comparing lanes

A scalar loop and a vector/SIMD version need the same:

1. **Input data**, same dtype and layout (unless layout itself is the test variable).
2. **Operations** and numeric domain, with overflow/rounding defined.
3. **Element count** processed, including the tail when `N` is not divisible by vector width.
4. **Masks/filter conditions**, without adding invalid lanes.
5. **Aliasing and write rules**, ensuring output does not overwrite input still needed.
6. **Final result** after reduction; for floats, use a justified tolerance/bitwise rule.

A useful test set includes `N = 0, 1, W-1, W, W+1, 2W-1, 2W, 2W+1`, where `W` is the vector element count of **a specific execution path**. The goal is to catch tail/mask bugs, not to treat `W` as a portable constant across all CPUs.

**Do not infer “vectorized” simply because code is written column-wise.** JIT/hardware/compiler decide whether SIMD instructions are emitted. To confirm, inspect code-generation diagnostics or platform-appropriate profilers; faster timing **alone** does not prove SIMD was used.

## 15. Cache, locality, and hot/cold state

CPUs typically transfer memory in cache lines; cache hits/misses and working-set size strongly affect results. Two situations are both useful but answer different questions:

| Scenario | Characteristics | Question |
| --- | --- | --- |
| **Hot-cache** | Repeatedly scanning the same small array, data likely cached | How fast does the kernel run when data is close to CPU? |
| **Cold/large working set** | Reading many arrays or large sets exceeding cache | How do bandwidth, DRAM latency, and locality affect speed? |
| **Random access** | Touching scattered locations | Are pointer chasing, TLB, or prefetching limiting? |
| **Sequential access** | Scanning contiguously by column | Are spatial locality and bandwidth utilized? |

Do not let A read a hot array 10,000 times while B reads a newly allocated untouched array. If the goal is changing layout to optimize locality, **measure on the same logical record set**, treating hot and cold as **two separate test conditions**.

### Trap of forcing “cold cache”

Allocating a huge array and scanning it to “clear the cache” before every measurement adds bandwidth, TLB, and scheduler effects; nor does it guarantee every CPU cache level is cleared as expected. If a cold-cache experiment is needed, document the procedure, verify with profilers/counters if available, and **measure the preparation procedure's impact independently**.

On multi-socket/NUMA machines, allocation placement and execution core can change access cost. When pinning affinity/NUMA policy, record the measurement conditions explicitly; do not extrapolate from one test machine to all production hosts.

## 16. Allocation, GC, and data lifetime

Two variants with identical compute time in a microbenchmark can behave very differently in a long-running server:

- **Allocation rate:** bytes or objects allocated per request/batch.
- **Live set:** objects remaining alive across processing cycles.
- **GC pauses and GC CPU:** time/CPU spent on collection.
- **Peak heap/RSS:** peak memory, including off-heap native overhead.
- **Retention:** caches, listeners, queues, or snapshots holding data past its usefulness.

For example, a Stream API pipeline may allocate short-lived pipeline objects; JIT may inline or eliminate some allocations. Conversely, switching `int[]` to `List<Integer>` increases wrapper/reference footprint. **Do not deduce allocation volume from the number of `new` keywords in source code**.

When measuring, inspect `allocation bytes/op` and GC alongside timing; yet higher allocation alone does not prove the application is slower if the full pipeline meets its goals. For long-lived services, an unbounded retained cache can be more dangerous than high temporary allocation that is promptly reclaimed.

### Preserving data contracts when optimizing allocations

An “optimization” that returns **the same mutable buffer** instead of copying can speed up a benchmark, but changes data ownership. If callers are permitted to retain an immutable snapshot under the old contract, the two variants **are not equivalent** and cannot be compared as a valid optimization.

To evaluate ownership transfer or buffer pooling, design a **separate experiment** with the same updated contract: who may write, when it is published, when it is released, and how cancellation/retries behave. Then re-measure throughput, GC, and end-to-end performance.

## 17. Statistics: means, distributions, and certainty

A benchmark result is more than a mean. Inspect:

- **Sample count and independent forks:** JMH runs multiple iterations per JVM; they are not always independent statistical samples.
- **Dispersion:** variance across iterations, forks, or independent runs.
- **Outliers:** pauses, background load, thermal throttling; document criteria before excluding samples, never drop points simply because they contradict a conclusion.
- **Confidence intervals:** depend on statistical model and sampling; do not turn an interval estimate into “a 95% probability the next run falls inside”.
- **Effect size:** is the difference larger than noise and practically meaningful to users?
- **Stability:** does changing JDK, N, seed, thread count, or cache state invert the conclusion?

### Formulas for reading differences

When **smaller time is better**:

```text
speedup(B vs A) = time(A) / time(B)
time_reduction(%) = 100 × (time(A) - time(B)) / time(A)
```

As a **purely mathematical illustration**, not real measured data: if computation A takes `12 ms` and B takes `8 ms`, speedup is `1.5×`, and time reduction is `33.3%`. Do not treat “B is 50% faster” and “50% time reduction” as the same statement: throughput ratio and time ratio have different denominators.

When **larger throughput is better**, `throughput(B)/throughput(A)` is the direct improvement ratio of work completed per second. Only use simple inverse time↔throughput conversion when **work volume and concurrency conditions are identical**.

### When to conclude “insufficient evidence”?

If the difference is smaller than cross-fork variance, or the sign of the difference flips across runs, report **“no reliable difference detected under measured conditions”**. That does not prove A and B are always equal; you can test larger workloads, reduce noise, or define a minimum meaningful difference threshold.

## 18. Latency, throughput, tail behavior, and system load

For a sequential microbenchmark, `avg time/op` is often enough as the primary metric. For a service:

| Metric | Use when | Note |
| --- | --- | --- |
| **Throughput** (`ops/s`, `rows/s`) | Total processing capacity | Specify **completed** vs. merely enqueued |
| **Mean latency** | Average cost per request | Easily masked by a few very slow requests |
| **p95/p99 latency** | Experience in the slow tail | Requires sufficient samples, realistic load, and proper sampling |
| **CPU time / CPU utilization** | Determining CPU usage | 100% CPU does not by itself prove optimality |
| **Allocation/GC** | Analyzing pauses and throughput | Record heap/collector and measurement window |
| **Peak memory** | Memory budget and OOM risk | Heap differs from RSS/native memory |
| **I/O/network bytes** | Storage/batch pipelines | Count shuffle, spill, and commit as well |

**p99 from a single load test is not production p99**, especially if the load generator does not match request distributions or omits queueing time. A closed-loop test can throttle request rate when the server slows down, hiding tail latency (*coordinated omission*); design load generation and start/completion boundaries to match the goal.

If a change increases throughput while degrading p99 latency and peak memory, the final decision depends on **SLOs** and resource budgets, not “which benchmark won”.

## 19. Multithreading and false sharing: preserve equivalent concurrency

A multithreaded benchmark must specify:

- **Worker count** and available cores/hardware threads.
- **Data partitioning:** which slice each worker gets, and whether indices overlap.
- **Write ownership:** local accumulator, shared atomic counter, or a shared map?
- **Publication:** when partial results are merged, and when `join`/barrier/commit completes.
- **Total work:** identical number of records **successfully processed**, not just submitted tasks.

False sharing occurs when workers write to logically distinct variables that share the same cache line. If comparing two partitioning strategies where one causes false sharing and the other does not, that may be the **layout effect under study**, but name the test variable explicitly and verify with appropriate controls/counters.

**Single-threaded measurements do not prove multithreaded scalability.** Conversely, doubling workers with flat throughput may be caused by memory bandwidth, locks, GC, NUMA, or I/O. Do not attribute every scaling limit to false sharing.

### Warning on `parallelStream`

Comparing sequential `Stream` with `parallelStream` changes **execution model and thread count**, no longer isolating syntax. That is a valid question, but it requires a **separate concurrency experiment** with identical outputs, deadlines, data volume, and evaluation of common-pool impact on other tasks.

## 20. Explaining results with a profiler, not guesses

Benchmarks tell you **there is a difference**; profilers and counters usually help identify **why**. Diagnostic directions:

| Observation | Hypothesis | Additional measurement |
| --- | --- | --- |
| Large loops are much slower per ns/item than small loops | Working set, bandwidth, or cache | Cache/DRAM counters, throughput vs. N |
| Stream shows high allocation/op | Pipeline/objects not fully optimized away | JMH GC profiler, allocation trace |
| Adding threads does not raise throughput | Locks, memory bandwidth, false sharing, GC | CPU/lock/PMU/GC, partitioning |
| SoA has fast kernel but slower requests | Convert/copy/materialize cost | Preparation + end-to-end |
| SIMD is fast only on certain inputs | Tail, mask, branch, compiler | Platform disassembly/counters, test N around W |
| p99 grows with large batch size | Batch fill wait, queue, or GC | Queue latency, batch fill time, GC pauses |
| Cross-fork results fluctuate wildly | Scheduling, DVFS, thermal, background load | CPU frequency/thermal, isolated environment |

**Hardware performance counters** can help observe cache misses, branch misses, or coherence events, but event names and meanings depend on CPU/OS and PMU permissions. High cache misses alone do not prove pointer chasing or false sharing; cross-check against layout, access patterns, and test variants.

JIT compilation logs or disassembly can confirm whether the compiler inlined or vectorized a hot path, but these are **advanced diagnostic tools**, not prerequisites for every benchmark. In production, never enable heavy profiling or heap dumps without evaluating overhead and sensitive data exposure.

## 21. Limits of overall optimization: Amdahl's rule

If the kernel accounts for only a small fraction of a request, speeding up the kernel may have little impact on total time:

```text
Speedup_total = 1 / ((1 - p) + p / s)
```

where `p` is the original fraction of time spent in the improved portion (`0..1`), and `s` is the speedup factor **of that portion**. Mathematical example: computation takes 20% of total time (`p = 0.2`) and becomes twice as fast (`s = 2`); theoretical overall speedup:

```text
1 / (0.8 + 0.2 / 2) = 1 / 0.9 ≈ 1.111...
```

That is, the overall request is about **1.11×** faster, not **2×**. This model assumes remaining components stay constant and no new overhead is added; in reality, changing layout, memory pressure, or concurrency can alter other parts too.

This is why you should combine **hot-path profiling** with **end-to-end benchmarks** before investing in complex optimizations. Optimizing a rarely executed path may matter far less than improving one I/O access or removing one redundant materialization step.

## 22. Auditable measurement report template

A brief report, sufficient for others to reproduce, should include these fields:

| Item | What to record |
| --- | --- |
| **Question** | Comparing `for` and primitive stream **on the same `int[]`** for filtering and summing |
| **Correctness contract** | `value >= 0`, `long` sum, immutable input, matches oracle |
| **Variants** | Method names, commit/code revision, and actual differences |
| **Dataset** | N, seed, distribution, and creation/snapshot policy |
| **Environment** | CPU/architecture, RAM, OS, JDK version, GC, heap flags |
| **Harness** | JMH version, forks, warm-up, measurement, mode, and threads |
| **Timer scope** | Kernel-only vs. parse/convert/compute/output |
| **Results** | Units, central tendency, dispersion, per configuration; not just best score |
| **Resources** | Allocation/op, GC, working set, peak heap/RSS if relevant |
| **Verification** | Output equality, no input mutation, edge cases, and stability |
| **Limitations** | Hot-cache data, core count, background load, sample size, unmeasured factors |
| **Decision** | Which optimization fits SLO/maintenance; whether real-pipeline testing is needed |

### Example report template (left blank because not yet measured)

```text
Experiment: indexedLoop vs primitiveStream
Input: same int[], N=________, nonNegativePercent=____, seed=____
JDK/CPU/GC: _________________________________________________
JMH: ____ forks, ____ warm-up iterations, ____ measurements
Scope: 1 invocation = one full scan of N elements
Correctness: oracle PASS / FAIL; input unchanged PASS / FAIL

Variant          mean time/op       variation       allocation/op
indexedLoop      [not measured]     [not measured]   [not measured]
primitiveStream  [not measured]     [not measured]   [not measured]

Conclusion: no conclusion until the experiment is run.
```

**Never fabricate numbers in a real report.** Mathematical examples used to explain formulas must be labeled illustrative; measured results must carry configurations and measurement provenance.

## 23. Common mistakes

1. **Changing multiple factors at once:** going from `int[]` + `for` to `List<Integer>` + `parallelStream`, then attributing all differences to Stream.
2. **Comparing different inputs:** differing seeds, filter pass rates, ordering, or element counts.
3. **Skipping correctness checks:** one side uses `int` and overflows while the other uses `long`, yet speed is treated as the sole criterion.
4. **Including allocation inside the timed scope of one branch but not the other.**
5. **Timing a lazy Stream without a terminal operation:** one side performs none of the assigned work.
6. **Measuring unused results:** the compiler may eliminate or hoist the work.
7. **Timing once with `nanoTime` and reporting percentages to two decimal places.**
8. **Skipping warm-up/forks:** JIT history and runtime state dictate the numbers.
9. **Running A on an idle machine and B under heavy background load.**
10. **Picking only the best run:** ignoring variance, thermal throttling, and outliers.
11. **Collapsing all array sizes into one number:** small and large working sets hit different hardware limits.
12. **Assuming a fixed seed automatically represents production workloads:** multiple controlled distributions and seeds are needed.
13. **Confusing `ns/op` for a batch with `ns/op` for a single element.**
14. **Deciding pipeline-wide changes from kernel-only benchmarks:** conversion, parsing, GC, and commit costs can dominate.
15. **Assuming columnar loops automatically use SIMD:** compiler/hardware evidence or profiling is required.
16. **Blaming every cache miss on false sharing:** it may be random access, bandwidth, or working-set size.
17. **Comparing parallel with sequential and calling it a syntax comparison:** thread count and scheduling changed.
18. **Optimizing by skipping a copy and accidentally breaking immutable snapshots:** the two versions no longer share a contract.
19. **Reporting only the mean when the product is governed by p99 latency or peak memory.**
20. **Forgetting late arrivals or retries:** a fast batch that undercounts or double-counts is still wrong.
21. **Reading ratios backward:** smaller time is better; larger throughput is better—always state the denominator.
22. **Overstating differences smaller than noise:** insufficient evidence of difference is a valid outcome.
23. **Assuming results on one CPU/JDK generalize to every system.**
24. **Optimizing low-impact code instead of the hot path:** forgetting to measure end-to-end time shares.

## 24. Practice exercises

An online learning platform must process **20 million events/day**. Each event has `eventId`, `courseId`, `durationMs`, `occurredAt`, and metadata. The pipeline runs: receive JSON → validate → convert to intermediate structure → sum by batch → write summary. The team is evaluating:

- **A:** `for` and `IntStream` on the same `int[]`.
- **B:** AoS `Event[]` and SoA `durationMs[]`/other columns.
- **C:** per-record processing vs. batches of 1,000 records.
- **D:** scalar loop vs. vector/SIMD.
- **E:** one worker vs. four workers.

Complete the following:

1. **Write the logical contract** for an event: duration unit, numeric domain, missing state, `null` rules, exact sum, input mutability, and duplicate event handling.
2. For A, design a Java 17/JMH benchmark: same `int[]`, same `value >= 0`, `long` sum, multiple `N`, and multiple non-negative ratios. State which steps stay outside timing.
3. Write three input suites for A: all negative, alternating negative/positive, and containing `Integer.MAX_VALUE`. Use an independent oracle and verify input immutability.
4. For B, show how to build **both representations from one logical record set** and reconcile by `eventId`. Split measurements into preparation, kernel, and end-to-end.
5. Derive the break-even condition for layout conversion when paying a one-time setup cost while saving time per pass. Use symbolic variables first, then pick an illustrative set of numbers.
6. For C, define `op`, `item`, `batch`, `commit`, and throughput units. Prevent stopping the timer before outputs are actually finalized.
7. For D, test `N=0,1,W-1,W,W+1` and masks/tails. If using floats, define an error policy or bitwise equivalence.
8. For E, keep total record count, partitioning, and publication boundary identical; measure scaling, false sharing, bandwidth, and memory pressure. Do not attribute differences to “syntax”.
9. Select at least three data distribution variants (hot-cache, large working set, random access) and explain why they are **three independent scenarios**, not to be blended into one ratio.
10. Draft a report template containing CPU/JDK/GC, N, seed, forks, warm-up, measurement, correctness PASS, time/op, throughput, allocation/op, peak memory, and conclusion scope.
11. If A wins by 10% on the kernel but end-to-end improves by only 1%, use Amdahl's rule or phase-level measurement to explain why, rather than claiming the whole system is 10% faster.
12. Suppose the difference between A and B reverses across forks. Explain how to inspect noise, when to increase samples, and when to accept an **insufficient evidence** conclusion.
13. Design regression tests: identical logical data and outputs across layout versions, measurements do not mutate snapshots, batch sums after retries remain exact, and no unbounded memory retention occurs.

**Self-check:** if you want to know whether `IntStream` is slower than a `for` loop, **do not** simultaneously switch the source to `ArrayList<Integer>`, increase thread count, change `long` sum to `int`, and omit conversion cost. If you want to know whether SoA pays off, keep the logical records identical and vary only layout; measure both when **data is already prepared** and when **a new layout must be constructed**.

**Remember:** a trustworthy measurement must start with **the same algorithm, the same data, the same correctness contract, and the same cost scope**. Change only the factor under study, use an oracle to prove results, warm up and measure repeatedly in a documented environment, report variability and scope limits, and when a data-oriented application optimizes locality, ECS, batching, or SIMD, do not let fast microbenchmarks obscure conversion costs, GC, ownership, or end-to-end time. **Measure the right question before deciding to optimize.**
