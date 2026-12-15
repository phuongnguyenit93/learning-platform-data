# Parallel Processing Conditions and Combiner Correctness

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Stream Gatherers.
>
> **Objective:** recognize when a `Gatherer` can be evaluated across parallel partitions; design a `combiner` that preserves transformation outcomes; verify associativity, identity elements, ordering, state isolation, and short-circuit scenarios.

**Current status:** **Stream Gatherers (JEP 485) are a standard API since JDK 24**, in `java.util.stream`, and remain usable on newer JDKs. `--enable-preview` is not needed when compiling or running code that only uses `Stream.gather`, `Gatherer`, and `Gatherers` on JDK 24+. Java 22 and 23 previously shipped Gatherers in preview; docs or examples requiring preview flags for Gatherers on JDK 24 are outdated.

`Gatherer` is an extension point for Stream **intermediate operations** such as windowing, stateful processing, multi-element emission, or end-of-stream emission. This lesson focuses on a critical constraint of `Gatherer`: **simply calling `.parallel()` or writing any combiner does not guarantee valid parallelization**.

## 1. Recognizing the Roles of the Four Functions

A gatherer has type `Gatherer<T, A, R>`, where:

- `T`: input element type.
- `A`: intermediate state type, which may be mutable.
- `R`: transformed output element type.

Four functions make up a gatherer:

| Component | Typical Interface Type | Responsibility |
| --- | --- | --- |
| **Initializer** | `Supplier<A>` | Creates a **private** state per partition or evaluation |
| **Integrator** | `Gatherer.Integrator<A,T,R>` | Receives each element, updates state, and may call `downstream.push(...)` |
| **Combiner** | `BinaryOperator<A>` | Merges two **independently** computed states into an equivalent state |
| **Finisher** | `BiConsumer<A,Downstream<? super R>>` | Produces final output from merged state, if needed |

A processing flow can be visualized as:

```text
                               ordered data source
                                        │
                  ┌─────────────────────┼────────────────────┐
                  │                     │                    │
               partition A          partition B           partition C
                  │                     │                    │
              initializer           initializer           initializer
                  │                     │                    │
              integrator            integrator            integrator
                  │                     │                    │
               state A               state B              state C
                  │                     │                    │
                  └────────── combiner ──┴──── combiner ──────┘
                                        │
                                  merged state
                                        │
                                     finisher
                                        │
                                   downstream
```

The diagram illustrates a case where an implementation **actually splits work into partitions**. Partition count, combining strategy, and whether execution truly runs in parallel depend on the stream library, data source, workload size, and runtime environment; do not treat the diagram as a mandatory execution schedule.

### 1.1. Difference Between “Parallel-Capable” and “Executed in Parallel”

Under the JDK 24 API contract:

- `Gatherer.defaultCombiner()` marks a gatherer as **sequential-only**.
- `Gatherer.ofSequential(...)` creates a sequential gatherer using the default combiner.
- `Gatherer.of(initializer, integrator, combiner, finisher)` supplies an explicit combiner, so the gatherer **can** be partitioned and merged.
- `Gatherer.of(integrator)` creates a **stateless, parallel-capable** gatherer suitable for independent per-element transformations.
- `parallelStream()` or `.parallel()` requests parallel stream mode; they **do not guarantee** every gatherer splits into multiple tasks or executes faster.

A sequential gatherer can become a pipeline bottleneck; however, this **does not mean all other pipeline stages cannot run in parallel**. Real assessment requires benchmarks and profiling, not guesswork from a `.parallel()` call.

## 2. Conditions for a Semantically Correct Combiner

**Most important contract:** processing the entire input sequentially and processing chunks separately then merging states must yield **observationally equivalent results** under the gatherer's semantics.

Let `S(X)` be the state after a partition containing element sequence `X` is processed from initial state. Denote the combiner by `merge`, and encounter-order concatenation of two partitions by `++`. The desired conditions are:

```text
merge(S(X), S(Y))  equivalent to  S(X ++ Y)

merge(merge(S(X), S(Y)), S(Z))
    equivalent to
merge(S(X), merge(S(Y), S(Z)))
```

This yields the properties to verify:

1. **Associativity:** changing parenthesization when merging three partitions must not change the defined result.
2. **Identity:** an empty partition's state must not distort another partition's state. It is usually created by `initializer`.
3. **Order preservation when order-sensitive:** `merge(left, right)` must treat `left` as preceding `right`; **commutativity is not required**. List concatenation is associative but not commutative.
4. **No shared or leaked state:** each initializer creates independent state. A combiner may mutate one input state and return it if semantically valid, but must not rely on those states outliving the callback.
5. **Valid emitted outputs:** if the integrator already called `push` based on local state, a combiner receiving only states **cannot retroactively fix invalid outputs already pushed earlier**.
6. **No scheduling assumptions:** code must not assume thread counts, partition counts, combiner call counts, callback ordering, or a fixed input split.

**Mathematical note:** associativity applies to **state merging and observable effects**, not merely whether the combiner syntax uses `+`. In floating-point arithmetic, `double` addition is not strictly associative due to rounding; different merge trees can yield close approximations differing by a few bits.

## 3. Valid Example: Summing Gatherer from Independent State

This example accumulates `long sum` per partition; the combiner adds two subtotals and the finisher emits **one** final total. To focus on parallelism, sample values are small enough not to overflow `long`.

```java
import java.util.List;
import java.util.stream.Gatherer;

public class ParallelSumGatherer {
    static final class SumState {
        long total;
    }

    static Gatherer<Integer, ?, Long> summing() {
        return Gatherer.<Integer, SumState, Long>of(
            SumState::new,

            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                state.total += value;
                return true; // do not self short-circuit
            }),

            (left, right) -> {
                left.total += right.total;
                return left; // merged state; right is no longer needed
            },

            (state, downstream) -> {
                downstream.push(state.total);
            }
        );
    }

    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4, 5);

        System.out.println(numbers.stream()
            .gather(summing())
            .toList());                // [15]

        System.out.println(numbers.parallelStream()
            .gather(summing())
            .toList());                // [15]
    }
}
```

**Explaining the conditions:**

- `SumState::new` produces a **fresh object** whenever the initializer is invoked. Two partitions never share a `SumState`.
- Integrator mutates only `state.total` and **emits no partial outputs**. It is marked `ofGreedy` because it never initiates early input termination.
- Combiner `left.total += right.total` is associative on the sample values: `(1 + 2) + (3 + 4 + 5)` and `1 + (2 + 3) + (4 + 5)` both sum to 15.
- Empty state has `total = 0`, the additive identity.
- Finisher emits only from the **post-accumulation, post-merge state**. Thus partition count does not multiply output count.
- Both `summing()` calls create gatherers for two independent evaluations. Reusing one configuration-stateless gatherer is also fine if its callbacks and closures obey the contract; never hold global mutable state inside a gatherer instance.

### 3.1. Overflow Issues Do Not Disappear with a Combiner

With `long`, Java addition can wrap silently without throwing, so the **mathematical sum** can become wrong on large inputs. `long` addition follows modular arithmetic and remains bitwise associative, yet that may **violate business requirements**.

If unbounded integer sums are required, store `BigInteger` in state and merge via `BigInteger.add`. If overflow must throw, use `Math.addExact` while defining the exception contract carefully, since different partition groupings may or may not overflow at intermediate states. For floating-point numbers, consider required precision, suitable types, error tolerances, or controlled accumulation structures.

## 4. Broken Example: Combiner Taking the Average of Two Averages

Suppose partitions have unequal lengths:

```text
Data:            [10, 20, 30, 40]
Left partition:  [10]          => avg = 10,  count = 1
Right partition: [20, 30, 40]  => avg = 30,  count = 3

WRONG:   (10 + 30) / 2 = 20
RIGHT:   (10 + 20 + 30 + 40) / 4 = 25
```

Combiner `(left.average + right.average) / 2` treats **two groups** as **two elements**. It discards element count information, making the result depend on how the JVM splits the stream.

A valid design retains **sum and count**:

```text
state A: { sum = 10, count = 1 }
state B: { sum = 90, count = 3 }

combine(A, B) -> { sum = 100, count = 4 }
finisher      -> 100 / 4.0 = 25.0
```

Complete gatherer example:

```java
import java.util.List;
import java.util.stream.Gatherer;

public class AverageGatherer {
    static final class AverageState {
        long sum;
        long count;
    }

    static Gatherer<Integer, ?, Double> averaging() {
        return Gatherer.<Integer, AverageState, Double>of(
            AverageState::new,
            Gatherer.Integrator.ofGreedy((state, number, downstream) -> {
                state.sum += number;
                state.count++;
                return true;
            }),
            (left, right) -> {
                left.sum += right.sum;
                left.count += right.count;
                return left;
            },
            (state, downstream) -> {
                if (state.count > 0) {
                    downstream.push((double) state.sum / state.count);
                }
            }
        );
    }

    public static void main(String[] args) {
        List<Integer> values = List.of(10, 20, 30, 40);
        System.out.println(values.stream().gather(averaging()).toList());         // [25.0]
        System.out.println(values.parallelStream().gather(averaging()).toList()); // [25.0]
    }
}
```

In this example, an empty stream produces an **empty output list** because the finisher emits nothing when `count == 0`; that is an explicit policy rather than arbitrarily returning 0 or `NaN`.

Similarly, to compute variance, do not simply average partial variances. State must carry sufficient information (such as `count`, `mean`, and `M2` with the proper merge formula) and be checked for numerical stability. **Combiner design determines correctness far more than line count.**

## 5. Associativity Does Not Imply Commutativity: Preserving Encounter Order

For ordered sources, two partitions `A = [a, b]` and `B = [c, d]` must yield `[a, b, c, d]` in order. Combiners may combine along various tree shapes, but must never **swap `left` and `right`** when computation depends on order.

For example, ordered list concatenation:

```java
// Example combiner logic on List<String> state.
(left, right) -> {
    left.addAll(right);
    return left;
}
```

This is associative: `(A ++ B) ++ C == A ++ (B ++ C)` as element sequences. However, `A ++ B` **differs from** `B ++ A`; merging is non-commutative. It is valid only because `left` and `right` correspond to consecutive chunks in exact order.

When the source or pipeline is `unordered()`, applications **must not expect** a fixed output order. Decide explicitly whether output requires ordering, then design the algorithm and tests accordingly. When only per-key sums/counts/tallies are needed, commutative merges are often simpler, though not every gatherer fits that mold.

### 5.1. Positional Decomposition vs. Key-Based Decomposition

- **Positional:** operations like rolling windows, prefix scans, and consecutive run lengths typically need boundary context across partitions.
- **Key-based:** operations like total spend per customer can merge per-key states if state holds a key → sum map and the combiner sums matching keys without losing data.

If a positional algorithm stores only a sum or last element in state, information may be insufficient to handle **partition boundaries**. Combiner associativity must be proved over the entire state used by the algorithm, not just part of it.

## 6. When a Combiner Cannot Rescue Already-Emitted Output: Prefix Scan

Consider the running sum problem:

```text
Input:          [1, 2, 3, 4]
Right output:   [1, 3, 6, 10]
```

If input is split into `[1,2]` and `[3,4]` and each partition runs an integrator starting from `sum=0`, the elements emitted could become:

```text
Partition A: [1, 3]
Partition B: [3, 7]
Naive merge: [1, 3, 3, 7]  // WRONG
```

Even if the combiner adds the two partition subtotals to 10, the values `3` and `7` already emitted from partition B **do not magically become** `6` and `10`. A Gatherer's combiner receives **two states**, not a `Downstream` to revise previously pushed elements.

**Current solution:** use `Gatherers.scan` already in the standard API since JDK 24:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class PrefixScanExample {
    public static void main(String[] args) {
        List<Integer> running = List.of(1, 2, 3, 4).stream()
            .gather(Gatherers.scan(() -> 0, Integer::sum))
            .toList();

        System.out.println(running); // [1, 3, 6, 10]
    }
}
```

`Gatherers.scan` is an example that **depends on encounter order** and uses the gatherer's sequential execution model. Calling `.parallel()` before or after `gather` does not make a globally prefix-dependent math problem naturally decompose under the same per-element emission interface.

True *parallel prefix scan* algorithms exist, but they require multi-phase computation and prefix adjustment across partitions, not merely replacing `defaultCombiner()` with addition while letting the integrator emit raw subtotals.

**Similar cases:** sliding windows, adjacent deduplication, and detecting state transitions across partition boundaries all require boundary context; never add a combiner just to satisfy the “parallelizable” signature.

## 7. Finisher Timing and Never Letting State Escape

In parallel-capable evaluation, the API guarantees:

- Each partition gets its own state, processed independently by the integrator before being merged by the combiner.
- Once a state has been passed to the combiner or finisher, the implementation never passes that same state back to the integrator.
- The finisher processes the **final state** after combining to emit final outputs, if any.
- States and `Gatherer.Downstream` objects must never be **stored, retained past callbacks, or shared across threads** after callback ownership ends.

Accordingly, a valid pattern is:

```java
// Integrator: updates private state, does not emit premature totals.
(state, x, downstream) -> {
    state.total += x;
    return true;
}

// Finisher: emits final output once the gatherer finishes accumulating.
(state, downstream) -> {
    downstream.push(state.total);
}
```

A broken design pattern:

```java
// Do NOT do this:
static final SumState GLOBAL_STATE = new SumState();

// initializer: () -> GLOBAL_STATE
// Partitions may share a single mutable object.
```

Even if some runs appear to succeed, a shared object introduces thread-order dependence, race conditions, and nondeterministic failures. **You do not need `synchronized` or `AtomicLong` around a properly isolated per-partition state**, as the implementation isolates partition states and combines them only after accumulation completes.

However, if lambdas call external services, mutate global collections, write ordered logs, or share an externally captured non-thread-safe object, state isolation **does not protect those side effects**.

## 8. Short-Circuiting, Downstream Rejection, and False Parallel Assumptions

An integrator can request stopping by returning `false`, or observe that downstream wants no more results via `downstream.push(...)` returning `false` or `downstream.isRejecting()`.

Two integrator kinds:

| Kind | Meaning | Fits |
| --- | --- | --- |
| `Gatherer.Integrator.of(...)` | May actively short-circuit | Collecting up to a first condition, capping input |
| `Gatherer.Integrator.ofGreedy(...)` | Never initiates short-circuiting; only reacts when downstream stops accepting | Scanning full input for sums, counts, final stats |

Example of `Gatherer.Integrator.ofGreedy` with a stateless transform:

```java
Gatherer<Integer, ?, Integer> doubled = Gatherer.of(
    Gatherer.Integrator.ofGreedy(
        (unused, value, downstream) -> downstream.push(value * 2)
    )
);
```

Here `downstream.push` returns `false` when downstream wants no more elements; `ofGreedy` remains appropriate because the integrator **never stops early on a business condition**.

With **parallel gatherers**, the runtime may start processing multiple partitions; when an earlier partition short-circuits, outputs/states from later partitions may be discarded. Consequently, never assume:

- `integrator` is called exactly N times when a terminal operation like `findFirst`, `limit`, or `anyMatch` stops early.
- Side effects in later partitions will always be observed or never happen.
- A global counter increments once per input even when downstream rejects.

**Proper design:** outputs must depend on data as defined by stream semantics and gatherer results, never on whether side effects inside partitions happened to execute. Never use a short-circuiting gatherer to coordinate critical **exactly-once** external side effects.

## 9. Built-in Gatherers and Applicability Conditions

Before building a custom combiner, prefer standard operations with clear semantics:

| Standard API (JDK 24+) | Purpose | Parallelism Considerations |
| --- | --- | --- |
| `Gatherers.fold(initial, folder)` | Accumulates into a final output, even for order-dependent merges | May require sequential execution without a valid combiner |
| `Gatherers.scan(initial, scanner)` | Emits each cumulative value in encounter order | Prefix scan depends on previously processed context |
| `Gatherers.windowFixed(size)` | Splits elements into fixed-size groups | Group boundaries depend on order, especially across partitions |
| `Gatherers.windowSliding(size)` | Creates sliding windows | Groups require elements across partition boundaries |
| `Gatherers.mapConcurrent(maxConcurrency, mapper)` | Runs mappers with bounded concurrency using virtual threads; preserves encounter order | This is mapper concurrency, distinct from stream splitting via `parallel()` |

Example with `mapConcurrent`:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class ConcurrentFetchExample {
    static String fetch(String id) {
        // Illustrative example: controlled blocking I/O can happen here.
        return "result-" + id;
    }

    public static void main(String[] args) {
        List<String> result = List.of("A", "B", "C").stream()
            .gather(Gatherers.mapConcurrent(3, ConcurrentFetchExample::fetch))
            .toList();

        System.out.println(result); // [result-A, result-B, result-C]
    }
}
```

`mapConcurrent` suits mappers with significant I/O wait time; it does not automatically speed up CPU-bound work. Enforce connection limits, timeouts, cancellation, and error handling appropriate for real systems. Choosing built-in gatherers avoids many state-merging bugs, though you still must check ordering, memory, and cancellation contracts for the method used.

**Do not guess** how many partitions or carrier threads built-in gatherers will internally use: the API guarantees result semantics, not a fixed execution schedule.

## 10. Testing Correctness Independently of Partition Count

A test that only calls `.parallel()` once may **miss** combiner bugs: small sources can prevent the runtime from splitting into multiple partitions or happen to split favorably.

### 10.1. Testing Associativity at the State Level

Suppose `SumState` holds subtotals `a`, `b`, and `c`. Test directly:

```text
combine(combine(a,b),c) == combine(a,combine(b,c))

combine(empty,a) == a
combine(a,empty) == a
```

For mutable state, each test branch must **construct fresh states** before merging; never reuse an object already mutated by the combiner and compare against it.

Beyond associativity, verify the law “sequential accumulation equals merging partial results”:

```text
stateOf(X ++ Y) == combine(stateOf(X), stateOf(Y))
```

Ensure consistent finisher output policies and ordering for ordered sources.

### 10.2. Recommended Test Data Matrix

| Test Category | Data to Include | Bugs Likely Caught |
| --- | --- | --- |
| Empty and single element | `[]`, `[5]` | Missing proper identity, buggy finisher |
| Two/three simulated partitions | `[1]` + `[2,3]` + `[4,5]` | Combiner depends on grouping |
| Skewed partition sizes | `[10]` + `[20,30,40]` | Average-of-averages bug |
| Ordering | `[A,B]` + `[C,D]` | Swapped left/right, wrong concatenation order |
| Boundary numbers | negatives, 0, `Long.MAX_VALUE`, huge/tiny floats | Overflow and arithmetic precision bugs |
| Multiple runs | sequential and parallel with 10, 100, 10,000 elements | Global state usage, varying partition splits |
| Short-circuit terminals | `limit`, `findFirst` | Side effects or callback-count assumptions |

### 10.3. Comparing Sequential vs. Parallel via Observable Results

```java
import java.util.List;

public class CompareEvaluation {
    public static void main(String[] args) {
        List<Integer> values = java.util.stream.IntStream
            .rangeClosed(1, 10_000).boxed().toList();

        List<Long> sequential = values.stream()
            .gather(ParallelSumGatherer.summing())
            .toList();

        List<Long> parallel = values.parallelStream()
            .gather(ParallelSumGatherer.summing())
            .toList();

        if (!sequential.equals(parallel)) {
            throw new AssertionError(
                "Different results: " + sequential + " vs " + parallel);
        }
        System.out.println(sequential); // [50005000]
    }
}
```

This example assumes `ParallelSumGatherer` from Section 3 is compiled in the same project. **The goal is comparing outputs**, not proving the runtime definitely invoked the combiner. For higher confidence, unit-test the combiner directly on states with various manual splits alongside randomized/edge-case datasets. Benchmark performance only after verifying correctness.

## 11. Performance: Valid Parallelism Can Still Be Slower

Even an algebraically valid combiner can perform poorly:

- **Small data / cheap operations:** splitting and merging overhead can exceed computation cost.
- **Large state:** copying or merging complex data structures consumes CPU and heap.
- **Expensive combiner:** repeated array concatenation or full collection copying at every tree level is costly.
- **Hard-to-split sources:** some sources/spliterators split poorly, yielding little parallelism.
- **Mandatory ordering:** encounter-order requirements or boundary dependencies limit optimization.
- **I/O tasks:** blocking I/O does not scale well merely via `parallelStream`; consider `mapConcurrent` with controlled concurrency.
- **System limits:** CPU, GC, connection pools, downstream resources, or noisy-neighbor workloads cap gains.

When benchmarking, compare the **same JDK, same workload, and same resource limits**; inspect throughput, p95/p99 latency, CPU, allocation, GC, and useful work completed. Use JMH for controlled microbenchmarks; use integration benchmarks for I/O/GC interactions. Never use `System.nanoTime()` in a naive loop to declare “parallel is always faster”.

## 12. Combiner Design Checklist Before Production

1. Is a custom transformation truly needed? Can standard `map`, `filter`, `reduce`, `collect`, or `Gatherers.*` solve it?
2. Can every partition start from an independent state created by the initializer?
3. Does state hold enough information to compute the exact result **regardless of how input is split**?
4. Does the combiner preserve semantics under re-parenthesization? Is an empty state an identity element?
5. For ordered streams, does combining preserve order and handle boundaries properly?
6. Does the integrator emit outputs before combining? Would those outputs need adjustment by a preceding partition's prefix?
7. Is there any shared mutable state, side effect, or retained reference to `Downstream` or state past callbacks?
8. Is `ofGreedy` used in line with its contract, are `push=false`/short-circuits handled properly, and are callback counts never assumed?
9. Have results been verified across empty, short, skewed, three-way splits, boundary values, and both sequential and parallel modes?
10. Do measurements on real workloads prove a net win over partitioning and combining overhead?

**Whenever correctness under partitioning and combining cannot be proved, use `Gatherer.ofSequential(...)` or an appropriate built-in gatherer.** Performance gains can never justify wrong or flaky results.

## 13. Self-Practice Exercises

**Exercise 1 — Spotting a combiner bug.** A gatherer tracks `long count`; its combiner returns `left` without adding `right.count`. Identify the smallest dataset where parallel execution can fail, and fix the lambda.

**Exercise 2 — Grouping by key.** Given `record Order(String customerId, long cents) {}`, design a fresh `Map<String, Long>` state per partition; the combiner must sum values for matching keys rather than overwriting subtotals. Explain when `Math.addExact` or `BigInteger` is needed.

**Exercise 3 — Order and associativity.** Compare ordered `List<String>` concatenation with `Set<String>` union. Explain why associativity does not imply commutativity.

**Exercise 4 — Checking prefixes.** Find the incorrect output when a custom gatherer accumulates prefixes on partitions `[1,2]` and `[3,4]`. Explain why summing states in the combiner cannot fix already-pushed outputs.

**Exercise 5 — Split-independent result testing.** Write a test generating several integer lists, splitting each into 1/2/3 parts at varying indices, computing per-part state, and merging via different trees. Compare with sequential processing over the full list.

**Exercise 6 — Choosing a strategy.** A pipeline calls a network API for 300 items where wait time dominates CPU. Evaluate `parallelStream()` vs. `Gatherers.mapConcurrent(maxConcurrency, mapper)`, noting timeout, rate-limit, and result-quality testing needs.

## 14. Official Sources and Version Compatibility

- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): API standardized in JDK 24.
- [Oracle JDK 24 API — `Gatherer<T,A,R>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): contracts for initializer, integrator, combiner, finisher; partition/isolation and short-circuit rules.
- [Oracle JDK 24 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) and [`Greedy`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html): boolean return rules and no active short-circuiting.
- [Oracle JDK 24 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push`, `isRejecting`, and downstream stop signals.
- [Oracle JDK 24 API — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `fold`, `scan`, `windowFixed`, `windowSliding`, `mapConcurrent`.
- [Oracle JDK 24 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): parallelizability of intermediate state.
- [Oracle JDK 26 API — `Gatherer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html): verifying contract on newer JDKs.

> **Reference note:** some Oracle JDK 24 topic guides still show a “preview feature” introduction from prior to standardization. To verify JDK 24 status, prioritize **JEP 485** and **Java SE 24 API** docs marked `Since: 24`, rather than copying JDK 22/23 preview flag advice.

**Takeaway:** A proper `combiner` merges **intermediate state** while preserving full stream semantics across arbitrary partition splits and merge trees. **Having a combiner** enables parallelization; **a valid combiner** protects correctness; **realistic benchmarks** prove performance gains.
