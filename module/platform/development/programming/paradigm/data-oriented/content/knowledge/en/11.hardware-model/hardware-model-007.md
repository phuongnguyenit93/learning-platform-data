# Branch Prediction and How Data Affects Control Flow

With the exact same loop, element count, and arithmetic, **different data ordering** can yield different runtimes. The reason sometimes lies in **branch prediction**: the CPU attempts to predict the next execution path before knowing the outcome of a branch condition for certain. When it mispredicts, speculative work must be discarded and the pipeline redirected along the true path.

In **Data Oriented Programming (DOP)**, performance depends not only on algorithmic complexity but also on **data representation, value distributions, traversal order, and batch organization**. An SoA or ECS design may allow processing distinct data groups separately, reducing repeated condition checks and improving memory locality. However, fewer `if` statements are not automatically faster: the CPU, JIT, caches, and data preparation cost all participate in the outcome.

This lesson belongs to the **Hardware Model** chapter. We will explore how data shapes control flow, why a branch can be easy or hard to predict, how to evaluate branchy vs. branchless processing, and how to measure properly on Java 17. The goal is to **keep data contracts explicit, minimize shared mutable state, and optimize only with evidence**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe conditional branches, pipelines, speculative execution, and mispredictions.
2. Explain why **the sequence of outcomes over time**, not just the true/false ratio, determines predictability.
3. Construct examples of two arrays holding identical values in different orders and verify correctness.
4. Distinguish a branchless expression in **source code** from actual machine code emitted by the JIT.
5. Evaluate trade-offs of branchless computation, data partitioning, compaction, and active sets.
6. Connect branch prediction with AoS/SoA, cache locality, ECS archetypes, batch processing, and SIMD.
7. Design benchmarks that isolate sorting, data initialization, GC, and JIT warmup.
8. Avoid optimizations that break semantics, hoist unsafe operations out of guard branches, or leak secrets.

## 2. What Is a Control-Flow Branch?

Consider an example counting passing student scores:

~~~java
if (score >= 80) {
    passedCount++;
} else {
    failedCount++;
}
~~~

The condition decides which code executes. At the CPU level, a conditional branch can make the next instruction address depend on the comparison result.

Meanwhile, modern CPUs typically overlap multiple instruction stages: fetching, decoding, scheduling, executing, and retiring architecturally. Some processors also execute instructions out of order to keep execution units busy. Stalling instruction fetch until every branch condition resolves would severely underutilize the CPU.

The **branch predictor** estimates the upcoming path so the CPU can keep fetching and executing speculatively.

~~~text
                 Condition: score >= 80
                           |
                     Predict branch
                           |
                +----------+----------+
                |                     |
          Predict TRUE          Predict FALSE
                |                     |
        Fetch branch A          Fetch branch B
                |                     |
                +----------+----------+
                           |
                  Condition resolved
                           |
            +--------------+--------------+
            |                             |
     Correct guess                   Misprediction
            |                             |
     Keep useful work             Discard wrong work
                                  and redirect to the
                                  correct execution path
~~~

This diagram illustrates **the concept**, not the exact pipeline of every CPU. Speculation depth, prediction algorithms, and recovery costs are specific to each microarchitecture.

### 2.1. Misprediction Does Not Produce Wrong Program Results

The CPU must ensure architectural results obey **the actual condition**. Speculative work along a wrong path never becomes committed architectural state. The visible effect is **wasted time and execution resources**, not `passedCount` changing according to a wrong CPU guess.

However, speculative execution can leave microarchitectural traces such as cache side effects. That is why software protecting secrets against timing channels must follow dedicated security designs; merely deleting an `if` keyword in Java **is not enough** to prove secret-independent timing.

### 2.2. Branches Do Not Come Only from `if`

| Control Source | Example | Notes |
| --- | --- | --- |
| `if / else` | `if (active) update();` | Explicit conditional branch |
| Loops | `i < size` | Usually predictable repeating pattern, yet still checks termination |
| `switch` | Dispatch by event type | JIT may emit comparison chains, jump tables, or other structures |
| Short-circuiting | `valid && authorized` | Right-hand side can be skipped |
| Dynamic dispatch | `handler.apply(event)` | Call target depends on runtime type or dispatch data |
| Function returns | `return` | Many CPUs use return-address predictors |

**There is no one-to-one mapping between Java constructs and machine jump instructions.** The JIT can inline calls, merge branches, emit conditional select instructions without changing control flow, or vectorize. Thus, counting `if` keywords is not a direct measure of hardware branches.

## 3. What Patterns Do CPUs Predict From?

Modern branch predictors generally combine signals such as recent branch history, correlations across branches, and target prediction tables. Details vary by CPU design and are not a fixed contract a Java application can rely upon.

What matters is that the CPU observes a **dynamic sequence of branch outcomes**:

~~~text
T = taken
F = not taken
~~~

For example, a mostly-true condition:

~~~text
T T T T T T T T T F T T T T
~~~

Predictors can learn a bias toward one direction. If a branch almost always takes the same path, it is usually easier to predict than one whose outcomes are nearly independent across iterations.

### 3.1. Grouping Records by Condition

A grouped sequence:

~~~text
F F F F F F F F T T T T T T T T
~~~

has only a single transition from `F` to `T`. If elements are not continuously reshuffled, the CPU gets a chance to recognize long stable runs.

### 3.2. Nearly Random Shuffled Data

~~~text
T F F T T F T F F T F T T F F T
~~~

With roughly half true/false and nearly independent outcomes, the branch can be harder to predict. As the CPU guesses wrong more often, more speculative work gets discarded.

**Yet a 50/50 ratio alone tells an incomplete story.** A regular alternating pattern:

~~~text
T F T F T F T F T F T F
~~~

can still be learned by many predictors. **Outcome frequency** of `T/F` and **outcome ordering** are two distinct properties.

### 3.3. Same Ratio, Different Structure

Both sequences below have 8 `T`s and 8 `F`s:

~~~text
A: F F F F F F F F T T T T T T T T
B: T F F T T F T F F T F T T F F T
~~~

A controlled experiment may show a program running on A behaves differently from B. Even so, from elapsed time alone **you must not jump to the conclusion** that the branch predictor is the sole cause: data order can also affect locality, vectorization, and JIT-compiled machine code.

## 4. Data Dictates the Execution Path

Consider a DOP loop over a collection of events:

~~~java
long total = 0L;
for (LearningEvent event : events) {
    if (event.active()) {
        total += event.secondsSpent();
    }
}
~~~

If `active` values appear in long uniform runs, the condition sequence has a different structure than when active and inactive records are randomly mixed.

~~~text
Data representation + traversal order
                |
                v
     Sequence of condition values
                |
                v
      Branch predictor behavior
                |
                v
  Amount of discarded speculative work
                |
                v
  Observed throughput and latency
~~~

This diagram shows **one possible causal chain**. Simultaneously, the system is influenced by:

- Cache residency and memory access counts.
- Object allocations, boxing, and garbage collection.
- Number of additions or conditional writes.
- Pipeline depth, instruction dependencies, and parallelism.
- JIT warmup, inlining, vectorization, and machine-code transformations.
- Multi-thread contention, I/O, or external queries.

DOP encourages examining **the overall access pattern**, rather than fixating on one conditional statement.

## 5. Java 17 Experiment: Identical Values, Different Order

Let us construct two arrays containing **the exact same multiset of values**: half `-1` and half `+1`. The first array groups negatives before positives; the second shuffles order without changing counts or values.

The following is a standalone program. Save it as `BranchPredictionDemo.java` and run on Java 17 or newer:

~~~java
import java.util.SplittableRandom;

public final class BranchPredictionDemo {
    private BranchPredictionDemo() {}

    static int[] groupedSigns(int n) {
        if (n <= 0 || (n & 1) != 0) {
            throw new IllegalArgumentException(
                    "n must be positive and even"
            );
        }

        int[] result = new int[n];
        for (int i = 0; i < n; i++) {
            result[i] = i < n / 2 ? -1 : 1;
        }
        return result;
    }

    static int[] shuffledCopy(int[] input) {
        int[] result = input.clone();
        SplittableRandom random = new SplittableRandom(1729);

        for (int i = result.length - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);

            int temp = result[i];
            result[i] = result[j];
            result[j] = temp;
        }
        return result;
    }

    static long positiveSumBranch(int[] values) {
        long sum = 0L;
        for (int value : values) {
            if (value > 0) {
                sum += value;
            }
        }
        return sum;
    }

    static long positiveSumMax(int[] values) {
        long sum = 0L;
        for (int value : values) {
            sum += Math.max(value, 0);
        }
        return sum;
    }

    static long positiveSumMask(int[] values) {
        long sum = 0L;
        for (int value : values) {
            int signMask = value >> 31;
            int nonNegative = value & ~signMask;
            sum += nonNegative;
        }
        return sum;
    }

    public static void main(String[] args) {
        int[] grouped = groupedSigns(100_000);
        int[] shuffled = shuffledCopy(grouped);

        long a = positiveSumBranch(grouped);
        long b = positiveSumBranch(shuffled);
        long c = positiveSumMax(grouped);
        long d = positiveSumMask(shuffled);

        if (a != 50_000L || a != b || b != c || c != d) {
            throw new AssertionError("Results must be equal");
        }

        System.out.println("Positive sum: " + a);
        System.out.println("Results match: " + (a == b));
    }
}
~~~

### 5.1. What Does This Experiment Test?

Both arrays have the same length and equal counts of `-1` and `+1`. `positiveSumBranch` visits every element once, checks the same condition, and sums positive values. All variants produce `50_000`.

Order is kept reproducible by using `SplittableRandom` with a fixed seed. This makes the experiment repeatable, though **it does not turn a single timing check in `main` into a reliable benchmark**.

If the generated machine code genuinely branches on `value > 0`, differing condition sequences can affect branch prediction. If the JIT eliminates the branch or emits another computation form, that difference may not appear.

### 5.2. Two Alternative Calculations with Equivalent Results

`Math.max(value, 0)` directly expresses keeping only the non-negative part:

~~~java
sum += Math.max(value, 0);
~~~

Bitwise variant:

~~~java
int signMask = value >> 31;
int nonNegative = value & ~signMask;
~~~

relies on Java's 32-bit signed `int` semantics:

- If `value < 0`, arithmetic right shift yields `signMask = -1`, so `value & ~signMask` equals `0`.
- If `value >= 0`, `signMask = 0`, preserving `value`.
- For `Integer.MIN_VALUE`, the result is still `0`.

This is a branchless selection **at the source-code level**. There is no guarantee the JIT emits the exact CPU instructions we imagine. `Math.max` may already be heavily optimized; bitwise tricks may offer no benefit and harm readability.

**Never port this formula mechanically** to `long`, floating-point, or conditions built around `value - threshold` without re-checking type limits. Integer subtraction can overflow, and floating-point comparisons have special rules for `NaN` and `-0.0`.

## 6. How Does Misprediction Affect the Pipeline?

A processor may have already:

1. Predicted the branch goes to path A.
2. Fetched and decoded multiple instructions along path A.
3. Speculatively executed several of those instructions.
4. Only afterward determined the condition actually demands path B.

At that point, instructions on the wrong path must be squashed from architectural commitment, and the CPU restarts fetching along path B. Time spent on discarded work reduces useful work completed.

~~~text
Prediction: go left
             |
             v
   Did partial left-path work
             |
             v
  Actual condition: go right
             |
             v
    Discard wrong work
             |
             v
   Begin right-path work
~~~

**There is no fixed cycle penalty** across all CPUs and scenarios. Cost depends on microarchitecture, speculation depth, how the condition resolves, and independent instructions still able to proceed. Furthermore, if slow memory accesses are the main bottleneck, branch mispredictions may explain little of the runtime.

### 6.1. Misprediction Rate vs. Total Mispredictions

| Option | Dynamic Branches | Miss Rate | Total Misses |
| --- | ---: | ---: | ---: |
| A | 1,000,000 | 2% | 20,000 |
| B | 100,000 | 8% | 8,000 |

Option B has a higher miss rate yet fewer total misses. To judge overall performance, you must also inspect total cycles, instruction count, memory operations, and the cost of the executed paths.

Similarly, if a "branchless" optimization adds substantial arithmetic to eliminate branch misses, it **can still run slower**.

## 7. Does Sorting Data Make Branches More Predictable?

If data is sorted by the field a condition tests:

~~~text
Before: active = T F T F F T T F
After:  active = F F F F T T T T
~~~

a loop checking `active` sees a different sequence. With identical values grouped into long runs, a predictor can handle it more easily.

However, preparation cost must be accounted for:

- A linear filtering pass typically takes `O(n)` steps.
- General comparison sorting typically takes `O(n log n)` steps.
- For a single scan, branch prediction gains may not pay back the sort cost.
- Across hundreds of scans, preparation cost may amortize.
- If data ordering carries business meaning, sorting may **change results**.

If the goal is merely separating active and inactive items, **partitioning** may suffice without full sorting. Still, partitioning requires a contract for order stability and movement cost.

### 7.1. Break-Even Formula

Suppose:

- `Tp` is the time to prepare/group the data.
- `Ta` is the time for one processing pass on original data.
- `Tb` is the time for one processing pass on grouped data.
- `k` is the number of processing passes over the same dataset.

Grouping wins on total time when:

~~~text
Tp + k * Tb < k * Ta
~~~

If `Ta > Tb`, the pass-count threshold is:

~~~text
k > Tp / (Ta - Tb)
~~~

This is a decision model, not a pre-measured law. `Tp`, `Ta`, and `Tb` must be measured on the real workload; caching and JIT behavior themselves can shift them across scenarios.

### 7.2. Never Break Contracts to Optimize Order

If a report must preserve chronological event order, sorting by `active` changes the output order. You can preserve an `originalIndex` or ID, process in groups, and reconstruct order, though that adds cost and memory.

An order/layout change is valid only when **before-and-after data semantics are preserved**, or when the API explicitly specifies that order is meaningless.

## 8. Hot Path, Cold Path, and Rare Conditions

Consider an event processing flow:

~~~java
if (isValid(event)) {
    aggregate(event);
} else {
    recordValidationError(event);
}
~~~

If almost all events are valid, `aggregate` is the **hot path** and error handling is the **cold path**. A condition that is nearly always true can be quite predictable even though it contains a branch.

Sound design choices:

1. **Validate at boundaries:** turn external input into valid records before entering hot compute loops.
2. **Separate valid and invalid batches:** if multiple systems process the data, grouping avoids re-checking repeatedly.
3. **Avoid redundant validation:** once an invariant is guaranteed by a trusted owner, do not re-check the same bounds after every addition.
4. **Keep structured error reporting:** never trade correctness or auditability solely to eliminate a branch.
5. **Measure as error rates shift:** a 1% error workload and a 40% error workload can differ substantially in allocations, logging, and processing.

Separating hot and cold paths does not mean deleting safety checks. With untrusted data, skipping validation causes far worse failures than occasional mispredictions.

## 9. Branchless: Not Every Branch-Free Expression Is Fast

These two snippets have the same intent:

~~~java
int result;
if (condition) {
    result = a;
} else {
    result = b;
}
~~~

and:

~~~java
int result = condition ? a : b;
~~~

Yet the `?:` operator **does not guarantee** branch-free machine code. The JVM may pick a branch, a conditional move, or another lowering preserving semantics.

Branchless selection can help when a condition is highly unpredictable, both sides are cheap to compute, and the compiler emits efficient instructions. Yet if a branch is nearly always true, the predictor may perform very well; adding extra computation to avoid the branch can perform worse.

### 9.1. Do Not Evaluate Both Sides When Side Effects Exist

These two snippets are **not equivalent**:

~~~java
// Executes only one computation.
if (condition) {
    return computeA();
}
return computeB();
~~~

~~~java
// Executes both computations before selecting!
int a = computeA();
int b = computeB();
return condition ? a : b;
~~~

In the second snippet, both `computeA` and `computeB` run. If either writes to a database, throws an exception, accesses an array out of bounds, or is expensive, results and behavior change.

Even when both functions are pure and always return numbers, running both paths can cost more CPU than a well-predicted branch.

### 9.2. Guard Branches Can Be Mandatory

~~~java
if (index >= 0 && index < values.length) {
    sum += values[index];
}
~~~

This checks validity before reading the array. Reading `values[index]` first and using a bit mask to "ignore" bad indices can throw an exception **before** selection happens.

To restructure this, you can filter valid indices into a batch and process that batch. Even then, handling of invalid indices must match the original contract, and filtering overhead must be measured.

## 10. Turning Conditions into Data Representations

A key DOP technique is **organizing data so processors see only matching records**, rather than repeatedly asking each record whether it qualifies.

Suppose:

~~~text
index:     0  1  2  3  4  5  6  7
active:    T  F  T  F  F  T  T  F
~~~

Instead of every system scanning all 8 elements:

~~~java
for (int i = 0; i < size; i++) {
    if (active[i]) {
        process(i);
    }
}
~~~

a preparation step can build an index list:

~~~text
activeIndices = [0, 2, 5, 6]
~~~

Subsequent systems iterate over it:

~~~java
for (int index : activeIndices) {
    process(index);
}
~~~

The second loop no longer checks `active[index]`, because the constraint has been encoded into **the structure of the input set**.

### 10.1. Building an Active Index List in Java

~~~java
import java.util.Arrays;

static int[] collectActiveIndices(boolean[] active) {
    int[] temporary = new int[active.length];
    int count = 0;

    for (int i = 0; i < active.length; i++) {
        if (active[i]) {
            temporary[count++] = i;
        }
    }

    return Arrays.copyOf(temporary, count);
}

static double sumActive(
        double[] values, int[] activeIndices
) {
    double sum = 0.0;

    for (int index : activeIndices) {
        sum += values[index];
    }
    return sum;
}
~~~

**Limitations:** building the index array still branches, needs temporary storage, and copies the output array. For a single pass, scanning directly may be faster.

An index list also creates indirect accesses `values[index]`. If positions are far apart, locality can suffer compared to sequential scanning. Another option is **compacting active data** into a dense region and scanning only that region.

### 10.2. Comparing Filtering Strategies

| Strategy | Advantages | Costs |
| --- | --- | --- |
| Full scan with `if` | Simple, no auxiliary index | Evaluates condition every iteration |
| Active index list | Reused across multiple systems | Index allocation, indirect access |
| Compact active data | Contiguous scan, few wasted elements | Data movement/copying, must preserve ID mapping |
| Partition by state | Cuts condition checks in hot loops | Must maintain partitions on state changes |
| Bitset / mask | Compact condition encoding | Bit extraction/iteration and mapping to elements |

Partitioning is especially worth considering when data **changes state rarely yet is scanned many times**.

## 11. AoS and SoA: Layout Changes Accesses, Not Automatically the Predictor

**Array of Structures (AoS)** groups fields of the same entity:

~~~text
Entity(id=101, active=true,  x=1, vx=0.5)
Entity(id=205, active=false, x=5, vx=0.0)
Entity(id=307, active=true,  x=2, vx=1.0)
~~~

**Structure of Arrays (SoA)** groups values of the same field:

~~~text
ids:     [101, 205, 307]
active:  [ T,   F,   T ]
xs:      [1.0, 5.0, 2.0]
vxs:     [0.5, 0.0, 1.0]
~~~

If a system only needs `active` to filter, SoA avoids reading unrelated fields. If it updates only `xs` and `vxs`, contiguous primitive arrays create access patterns favorable to caching and batching.

Yet SoA **does not turn a random `active` sequence into a predictable one**. If the hot loop still runs `if (active[i])` on unpatterned data, the branch remains just as hard to predict.

In Java, `List<EntityRecord>` does not automatically place primitive fields contiguously like a C struct array. `double[]` creates an explicit primitive array, though relative placement of separate arrays remains JVM-managed.

### 11.1. Locality Gains Can Mask Predictor Behavior

An SoA variant may beat AoS because it loads fewer bytes even while branch misses remain unchanged. Conversely, compacting active data may cut branches while creating extra writes and allocations.

**When one variant runs faster, never jump to "because of the branch predictor."** Inspect cache statistics, total instructions, branch counts, and elapsed time together.

## 12. ECS: Grouping Entities by Component to Reduce Hot-Loop Branches

In **Entity–Component–System (ECS)**, a system processes entities carrying required components. For example, a physics system needs `Position` and `Velocity`:

~~~text
for each entity:
    if hasPosition(entity) && hasVelocity(entity):
        updatePosition(entity)
~~~

If all entities live in one mixed list, the system must check component presence per entity. An ECS can organize data by **archetype**: grouping entities with the exact same component set.

~~~text
Archetype A: Position + Velocity
    -> process all

Archetype B: Position
    -> skip

Archetype C: Position + Velocity + Health
    -> process all
~~~

The system selects matching archetypes once, then scans their data without re-checking component presence for each entity.

This is another example of moving control decisions from **per-element** to **group selection**.

**Important trade-off:** adding or removing a component on an entity may require moving it to another group, updating ID-to-index maps, copying data, and maintaining tables. If component shapes churn rapidly, that cost can outweigh branch-free scanning gains.

Not every ECS uses archetypes: sparse sets, independent component stores, and entity-ID joins are also valid options.

## 13. Batching, SIMD, and Masking

**SIMD** (*Single Instruction, Multiple Data*) processes multiple same-typed elements using suitable hardware instructions. A simple loop:

~~~java
for (int i = 0; i < count; i++) {
    xs[i] += vxs[i] * dt;
}
~~~

is uniform and sequentially accessed. Depending on CPU, compiler/JIT, and floating-point rules, this loop may be vectorized or otherwise optimized.

Adding a branch:

~~~java
for (int i = 0; i < count; i++) {
    if (active[i]) {
        xs[i] += vxs[i] * dt;
    }
}
~~~

introduces extra constraints for the compiler, though there is no rule that "any `if` prevents SIMD." Some architectures support **masking/predication**: updating lanes whose condition holds while leaving other lanes unchanged.

~~~text
value:  [10, 20, 30, 40]
mask:   [ T,  F,  T,  F]
result: [11, 20, 31, 40]
~~~

How masking executes and what it costs depend on hardware and compiler. **Do not assume Java automatically uses SIMD just because data sits in primitive arrays.**

### 13.1. GPU Divergence Is Related but Mechanically Different

On GPUs, many lanes often execute in lockstep groups. When lanes take divergent paths, hardware may handle **divergence** by executing masked paths across lanes.

Grouping data by condition can sometimes reduce GPU divergence. However, CPU branch prediction and GPU lockstep lane execution **are not the same mechanism**, so performance conclusions cannot be equated across them.

## 14. The Java JIT and Indirect Branches

A polymorphic loop:

~~~java
for (Operation operation : operations) {
    operation.apply(state);
}
~~~

has a call target depending on the runtime type of each `operation`. The JVM can use **type profiling**, inline dominant types, devirtualize calls, or keep dynamic dispatch depending on polymorphism degree and execution environment.

If many types interleave, optimization opportunities differ from a nearly monomorphic stream. Yet a loop with virtual calls **is not guaranteed** to suffer a mispredicted machine branch on every element. Inspect real profiles and emitted machine code.

A DOP design may encode operation kinds as data and dispatch in batches, yet you must weigh:

- Cost of building and maintaining operation groups.
- Clarity of domain contracts.
- Code size after inlining and instruction-cache impact.
- Frequency of operation-type changes.
- Sequential data access once grouped.

**Do not replace all polymorphism with a giant `switch` merely assuming fewer branches.** Measure the specific workload.

## 15. Benchmarking on Java: Separating Correctness from Measurement

A single `System.nanoTime()` call in `main` is rarely adequate. Timing is influenced by:

- JIT warmup and recompilation after profile collection.
- Warm vs. cold caches and execution order of trials.
- Garbage collector, scheduler, CPU clock scaling, and other processes.
- Dead-code elimination if results go unused.
- Compiler hoisting or constant folding in overly simplistic cases.
- Array size relative to the machine's caches.
- Semantic drift from rounding or elided checks.

### 15.1. Setting Up a Fair Experiment

Sample hypothesis:

> Given the same multiset of `-1` and `+1`, does a conditional sum loop change throughput when data is grouped vs. shuffled on a specific JVM/CPU?

Steps:

1. Build two arrays from **the exact same value set**, differing only in order.
2. Prepare and shuffle data outside the timed region.
3. Verify every variant returns **the exact same result**.
4. Use a fixed seed for reproducibility; test multiple seeds if needed.
5. Measure both cache-resident sizes and larger sizes.
6. Use sufficient warmup, iterations, and independent forks.
7. Record compiler, CPU, and input data details so others can reproduce.

### 15.2. JMH Skeleton

JMH (*Java Microbenchmark Harness*) standardizes warmup, multi-iteration runs, and mitigates several JIT traps. The snippet below is an **illustrative skeleton** requiring the JMH library to be configured separately. Place it in the same package as `BranchPredictionDemo` from Section 5:

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class PositiveSumBenchmark {
    @Param({"grouped", "shuffled"})
    public String order;

    @Param({"1024", "1000000"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        int[] grouped = BranchPredictionDemo.groupedSigns(size);
        values = order.equals("shuffled")
                ? BranchPredictionDemo.shuffledCopy(grouped)
                : grouped;
    }

    @Benchmark
    public long branch() {
        return BranchPredictionDemo.positiveSumBranch(values);
    }

    @Benchmark
    public long maxVersion() {
        return BranchPredictionDemo.positiveSumMax(values);
    }

    @Benchmark
    public long maskVersion() {
        return BranchPredictionDemo.positiveSumMask(values);
    }
}
~~~

Benchmarks return their computed values so JMH consumes them instead of discarding work. Configure appropriate fork counts, warmup times, and measurement iterations; **never** turn a few noisy numbers into universal claims.

### 15.3. Metrics to Inspect

| Category | Metric / Question | Why Needed |
| --- | --- | --- |
| Correctness | Do sums and inputs match across variants? | Avoid benchmarking non-equivalent computations |
| Time | Throughput or latency per operation | Measure overall gain |
| Branching | Branch instructions and branch misses | Test predictor hypotheses |
| Pipeline | CPU cycles, instructions, and IPC | See CPU work executed |
| Memory | Cache misses, bandwidth | Separate memory limits from branch limits |
| JVM | Compilation, deoptimization, GC | Understand runtime effects |
| Workload | Size, seed, distribution, and ordering | Reproduce results |

Some OS/hardware setups expose performance counters via tools like `perf`. Support and permissions vary across machines, especially in virtualized environments.

A drop in branch misses alongside reduced runtime is helpful evidence, yet deeper causal analysis still requires inspecting codegen, cache behavior, and auxiliary work.

### 15.4. Measure the Whole Pipeline, Not Only the Hot Loop

If option B requires sorting or partitioning data, real elapsed time is:

~~~text
Total B = preparation time + processing time
~~~

If data is reused across `k` passes:

~~~text
A: k * processing time on original data
B: preparation time + k * processing time on grouped data
~~~

Measure both components. Optimizing a single loop can slow down the total pipeline if data preparation is costly or state mutates continuously.

## 16. Common Mistakes

**1. Assuming source `if` count equals CPU branch count.** The JIT may emit branchless selections or different code.

**2. Equating a 50% true rate with unpredictability.** Repeating structured patterns can be learned; order matters.

**3. Assuming every misprediction costs the exact same cycles.** Depends on microarchitecture and execution context.

**4. Assuming branchless is always faster than branchy.** Alternative arithmetic can cost more than a well-predicted branch.

**5. Assuming `?:` guarantees no branch.** Lowering is decided by the JVM.

**6. Sorting to group data while ignoring sort cost.** A faster pass does not guarantee lower total cost.

**7. Assuming SoA automatically fixes branch prediction.** SoA changes memory layout, not the distribution of branch conditions.

**8. Assuming primitive arrays guarantee SIMD.** Depends on runtime, CPU, instruction dependencies, and vectorization conditions.

**9. Timing only once.** Warmup, GC, and JIT optimizations cause instability.

**10. Looking only at branch-miss rate.** You also need total branch count, cycles, instructions, and cache metrics.

**11. Applying bit tricks beyond type bounds.** Overflow or floating-point rules can violate contracts.

**12. Dropping validation to avoid branches.** Optimizations must never allow untrusted data past safety boundaries.

**13. Benchmarking only on idealized inputs.** Test realistic error rates, selectivities, and production sizes.

## 17. Practical Exercises

### 17.1. Conditional Outcome Prediction

Given three sequences:

~~~text
A: T T T T T T T T T T T T
B: F F F F F F T T T T T T
C: T F T F T F T F T F T F
~~~

Determine:

1. Which sequence has the highest true ratio?
2. Which sequence has the fewest transition points?
3. Can you claim C is harder to predict than B on every CPU?
4. If a predictor learns alternating patterns, how do your expectations change?

**Hint:** A is always true; B has only one transition; C flips frequently yet has a clear period. There is insufficient information to assert exact runtimes across all microarchitectures.

### 17.2. Grouped vs. Shuffled Benchmark

Using `BranchPredictionDemo`:

1. Prepare a 1,000,000-element array half `-1` and half `+1`.
2. Keep one grouped copy and one shuffled copy from the same multiset.
3. Verify `positiveSumBranch`, `positiveSumMax`, and `positiveSumMask` return identical results.
4. Run JMH across both orders and at least two sizes.
5. If available, inspect branch-misses/cycles counters.
6. List three reasons why the two orders might yield nearly equal times.

**Hint:** The JIT may eliminate the branch, the CPU may predict the pattern well, or the bottleneck may lie primarily in reading the array from memory.

### 17.3. Maintaining an Active Set

A collection of 1,000,000 entities is `10%` active. Three systems per frame need only active entities.

Compare:

- Each system scans all entities and checks `active`.
- Once per frame, build `activeIndices` for the three systems to reuse.
- Maintain a dense active group and move entities between groups when state changes.

Evaluate condition checks, index build cost, add/remove overhead, extra RAM, and locality. Test both rarely changing and rapidly changing active states.

**Hint:** reusable groups tend to win when state is stable and scan count is high; when state churns constantly, maintenance overhead can be high.

### 17.4. ECS Archetype

An ECS system contains:

~~~text
A: 60,000 entities with Position + Velocity
B: 30,000 entities with Position only
C: 10,000 entities with Position + Velocity + Health
~~~

A system updates entities with both Position and Velocity.

1. If scanning all 100,000 entities, up to how many times must component presence be checked?
2. With archetypes, which groups can the system process directly?
3. If 5,000 entities move from B to A, which mappings might need updating?
4. When do group migrations erase the benefit of branch-free hot loops?
5. How can you measure group-management cost separately from processing cost?

**Hint:** the system processes A and C, totaling 70,000 entities. For each entity changing archetype, data and indices may need moving, so cost scales with churn frequency.

### 17.5. Preserving Semantics When "Eliminating Branches"

Given:

~~~java
if (index >= 0 && index < values.length) {
    total += values[index];
}
~~~

Explain why reading `values[index]` first and masking out invalid results may not be equivalent. Propose building a list of valid indices for batching, while specifying how invalid indices are handled.

**Hint:** accessing an array before bounds checking can throw an exception. Filtered batches must preserve error behavior and incur preparation cost.

## 18. Self-Test Questions

1. Which pipeline stall does branch prediction help the CPU avoid?
2. How does the CPU handle mispredicted speculative work?
3. Why can the same true/false ratio lead to different predictor behavior?
4. Is a `T F T F` sequence guaranteed to be hard to predict?
5. Does the `if` keyword in Java force the CPU to execute a conditional branch?
6. When can branchless selection be slower than an ordinary branch?
7. Why can sorted data pay off across multiple passes yet lose on a single pass?
8. How does SoA affect cache/locality differently from branch prediction?
9. To which boundary do ECS archetypes move component presence checks?
10. How does SIMD predication/masking differ from branch prediction?
11. Why do benchmarks need warmup, forks, and a consumed return value?
12. Which metrics besides branch misses should be monitored?
13. Why is removing source-level branches insufficient to guarantee secret-independent timing?
14. How do you prove a bitwise formulation remains correct at boundary values?

## 19. Summary

**Branch prediction** lets the CPU keep executing before a conditional path is known for certain. Data ordering and distributions can produce easy or hard condition sequences, affecting misprediction penalties. Yet pipeline complexity and memory effects make it impossible to forecast exact performance from source code alone.

In **Data Oriented Programming**, look at **how data governs control flow**: are records grouped, can only the active set be scanned, does layout aid locality, must ECS systems check components per entity, and can compute steps leverage batching/SIMD? These choices also alter data construction and maintenance costs.

**Preserve contract correctness before optimizing, and measure the full workload rather than just counting `if` keywords.** Branchless code is not automatically faster, sorting is not automatically worth it, and SoA does not automatically solve the main bottleneck. Performance comes from **data representations aligned with access patterns and target hardware**, not from mechanically applied tricks.
