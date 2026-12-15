# Composing Gatherers with `andThen` and Managing Per-Pipeline State

## 1. Context: Composing Stream Transformations into One Gatherer

When processing orders, telemetry, or event streams, a pipeline often consists of **multiple steps that depend on the preceding step's results**: computing running totals, splitting into windows, folding a batch, then emitting records. `Stream.map`, `filter`, and `collect` cover many needs, but are awkward for transformations with **element-order-dependent state** or **one-to-many / many-to-one** cardinalities. Java adds `Gatherer` to write and compose these transformations inside Streams.

Since **JDK 24**, [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485) has been an **official** API in `java.base`, including `Stream.gather(...)`, `Gatherer`, and `Gatherers`. The API remains applicable on **JDK 25 LTS, 26, and 27** (updated **2026-11-29**). For new projects, choose a vendor-supported JDK; for long-term deployment, you can establish a **JDK 25 LTS** baseline. Note that JDK 22/23 offered Gatherers in **preview**, whereas **JDK 24+ requires no `--enable-preview`** specifically for Stream Gatherers. Do not follow outdated preview guides when writing applications on current JDKs.

Lesson objectives:

1. Understand the type signature of `Gatherer<T, A, R>` and how `andThen` connects one gatherer's output to the next gatherer's input.
2. Know when `stream.gather(a).gather(b)` is equivalent to `stream.gather(a.andThen(b))` and why composition order matters.
3. Design an **`initializer` that creates fresh state per evaluation/partition**, preventing state leaks across pipelines.
4. Use `Gatherers.scan`, `windowFixed`, `fold`, and `Gatherer.ofSequential` in examples compilable on JDK 24+.
5. Properly handle constraints around parallelism, stream termination, short-circuiting, reusability, and testing.

## 2. Principles: `Gatherer<T, A, R>` and Four Lifecycle Components

A gatherer represents a **transformation rule**, applied to a stream when `gather` is called. Its three type parameters are:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | Input element type | `Integer` from `Stream<Integer>` |
| `A` | Internal state type, may be mutable | `Long`, a counter record/class, buffer; often hidden with wildcard `?` |
| `R` | Element type pushed to the next step | `Long` or `List<Integer>` |

A custom gatherer has up to four components:

| Component | Role | What to Remember |
| --- | --- | --- |
| `initializer()` | Supplies **fresh state** for processing | State belongs to an evaluation/partition; avoid returning shared mutable objects. |
| `integrator()` | Receives `(state, element, downstream)`, updates state, may emit 0, 1, or many results | Emits results via `downstream.push(result)`; the integrator's boolean return controls whether to keep pulling from upstream. |
| `combiner()` | Merges two partition states if running in parallel | Must satisfy associativity, ordering, and semantics. `defaultCombiner()` means the gatherer evaluates sequentially only. |
| `finisher()` | Executes final work once upstream runs out of data; may emit extra results | Used to flush buffers, finalize `fold` results, or emit trailing windows; note downstream may already have stopped accepting. |

For example, a counting/running-sum gatherer uses `initializer` to allocate its state variable. As inputs arrive, each element updates the state and passes the result to the next gatherer. `initializer` is **not a function invoked once when declaring a `Gatherer` variable**; it is a recipe the runtime invokes to create state during terminal operation execution.

```mermaid
flowchart LR
    A["Stream<T>"] --> B["Gatherer<T, A, R><br/>state A"]
    B -->|push R| C["Gatherer<R, B, U><br/>state B"]
    C -->|push U| D["Terminal operation"]
    E["initializer A"] --> B
    F["initializer B"] --> C
```

The diagram shows two independent states. The letter `B` denotes the second state type in the diagram; it is **not** the same variable as `A` and does not imply one stage owns the other's state.

## 3. `andThen` Connects Output to Input While Preserving Order

Default method:

```java
<RR> Gatherer<T, ?, RR> andThen(
    Gatherer<? super R, ?, ? extends RR> that);
```

Explanation: if the first gatherer accepts `T` and emits `R`, the next gatherer must **accept `R`** (or a suitable supertype) and emit `RR`. The result is a **composed gatherer** accepting `T` and emitting `RR`. The composed gatherer's state type is hidden with `?` because actual state spans multiple internal stages.

The two forms below are **semantically equivalent**:

```java
stream.gather(first).gather(second);
stream.gather(first.andThen(second));
```

Note that `stream` in these two lines merely illustrates the equivalence formula; you must create **two separate streams** to execute both, as a `Stream` supports only one terminal operation.

`andThen` connects **gatherers**, whereas `Stream.gather` attaches a gatherer to a **pipeline**. Calling `first.andThen(second)` does not traverse data itself; execution only occurs when a terminal operation such as `toList()`, `count()`, or `findFirst()` runs.

### 3.1. Complete Runnable Example: Running Total Then Windowing

Save **`ComposedGatherersDemo.java`**:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ComposedGatherersDemo {
    // Stage 1: each output value is the running total up to the current position.
    static final Gatherer<Integer, ?, Integer> PREFIX_TOTAL =
            Gatherers.scan(() -> 0, Integer::sum);

    // Stage 2: build 3-element windows from Stage 1's output.
    static final Gatherer<Integer, ?, List<Integer>> PIPELINE =
            PREFIX_TOTAL.andThen(Gatherers.windowFixed(3));

    public static void main(String[] args) {
        List<List<Integer>> combined =
                Stream.of(1, 2, 3, 4, 5, 6, 7)
                        .gather(PIPELINE)
                        .toList();

        List<List<Integer>> separate =
                Stream.of(1, 2, 3, 4, 5, 6, 7)
                        .gather(PREFIX_TOTAL)
                        .gather(Gatherers.windowFixed(3))
                        .toList();

        System.out.println(combined);
        System.out.println(separate);
        System.out.println(combined.equals(separate));
    }
}
```

Compile/run on JDK 24, 25, 26, or 27:

```bash
javac --release 24 ComposedGatherersDemo.java
java ComposedGatherersDemo
```

Output:

```text
[[1, 3, 6], [10, 15, 21], [28]]
[[1, 3, 6], [10, 15, 21], [28]]
true
```

Step-by-step trace:

| Source Element | After `scan(() -> 0, Integer::sum)` | `windowFixed(3)` Window |
| --- | --- | --- |
| `1` | `1` | Starts first window |
| `2` | `3` | First window holds `[1, 3]` |
| `3` | `6` | Emits `[1, 3, 6]` |
| `4` | `10` | Starts second window |
| `5` | `15` | Accumulating |
| `6` | `21` | Emits `[10, 15, 21]` |
| `7` | `28` | When stream ends, emits final window `[28]` |

`scan` maintains the **running total**, while `windowFixed` maintains the **window buffer**. These two sets of state never collide just because we used `andThen`.

### 3.2. Composition Order Changes the Result

If you **window first**, and then compute the **sum of each window**, you obtain different data:

```java
Gatherer<List<Integer>, ?, Integer> sumEachWindow =
        Gatherer.ofSequential((ignored, window, downstream) ->
                downstream.push(
                        window.stream().mapToInt(Integer::intValue).sum()
                )
        );

List<Integer> batchTotals =
        Stream.of(1, 2, 3, 4, 5, 6, 7)
                .gather(Gatherers.<Integer>windowFixed(3)
                        .andThen(sumEachWindow))
                .toList();

System.out.println(batchTotals); // [6, 15, 7]
```

This snippet assumes the `import`s from the preceding example. Difference:

- `scan` then `windowFixed`: emits **windows containing running totals**.
- `windowFixed` then `sumEachWindow`: emits **one sum per window**.

Design rule: explicitly map out the **type and meaning of results after each stage** before writing `andThen`. Two gatherers whose generic types match can still produce wrong business logic if composed in reverse order.

## 4. State Management: A Gatherer Is Reusable, a Stream Is Not

A **`Gatherer` instance can be reused** as a transformation definition provided it obeys the API contract; each execution on a fresh stream receives **independent processing state**. Conversely, a **`Stream` instance cannot be reused** after a terminal operation.

Reusing `PIPELINE` defined in the main example:

```java
List<List<Integer>> first =
        Stream.of(1, 2, 3)
                .gather(PIPELINE)
                .toList();

List<List<Integer>> second =
        Stream.of(10, 20, 30)
                .gather(PIPELINE)
                .toList();

System.out.println(first);  // [[1, 3, 6]]
System.out.println(second); // [[10, 30, 60]]
```

The second run's `scan` starts from 0, **not carrying over `6` from the previous run**. `windowFixed` also gets a fresh buffer. The `static final PIPELINE` variable holds only the **transformation specification**, not computed lists.

Distinguish three levels clearly:

| Level | Example | Reusable? |
| --- | --- | --- |
| **Gatherer definition** | `PREFIX_TOTAL`, `PIPELINE`, a custom gatherer capturing no mutable state | Yes, across multiple new streams. |
| **Stream instance** | `Stream.of(1, 2, 3).gather(PIPELINE)` | No; consumed after terminal operation. |
| **Mutable state of one evaluation** | Running total, window buffer created by `initializer` | Never shared across independent evaluations/partitions. |

### 4.1. `initializer` Must Create Fresh State

Custom gatherer example computing a `long` sum after each element:

```java
import java.util.stream.Gatherer;

public final class RunningTotal {
    private RunningTotal() { }

    static final class SumState {
        long total;
    }

    static Gatherer<Integer, ?, Long> runningSum() {
        return Gatherer.<Integer, SumState, Long>ofSequential(
                SumState::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    state.total = Math.addExact(state.total, value.longValue());
                    return downstream.push(state.total);
                })
        );
    }
}
```

Note:

- `SumState::new` is a **supplier creating a new object** for every state requested by the runtime; it never grabs a shared mutable `SumState`.
- `state.total` is updated inside `integrator` rather than captured externally.
- `Math.addExact` surfaces `long` overflow via `ArithmeticException` (an example choice, not a Gatherer requirement).
- `ofSequential` states explicitly that summing follows element order, rather than pretending partitions can merge independently while preserving the prefix sequence.
- `Integrator.ofGreedy(...)` indicates the integrator does not self-short-circuit upstream; when downstream rejects further items, it still honors `downstream.push(...)`'s return value.

Using the same definition on two different streams:

```java
Gatherer<Integer, ?, Long> sums = RunningTotal.runningSum();

System.out.println(Stream.of(1, 2, 3).gather(sums).toList());
System.out.println(Stream.of(10, 20).gather(sums).toList());

// [1, 3, 6]
// [10, 30]
```

*This usage snippet requires `import java.util.stream.Stream;` and belongs inside an appropriate method or class.*

### 4.2. Composing Two Custom/Stateful Stages: Two Independent States

Combining `runningSum()` with `scan` starting at `100L`:

```java
Gatherer<Integer, ?, Long> firstStage = RunningTotal.runningSum();

Gatherer<Long, ?, Long> secondStage =
        Gatherers.<Long, Long>scan(() -> 100L, Long::sum);

Gatherer<Integer, ?, Long> twoStatePipeline =
        firstStage.andThen(secondStage);

System.out.println(Stream.of(1, 2, 3)
        .gather(twoStatePipeline).toList()); // [101, 104, 110]

System.out.println(Stream.of(10, 20)
        .gather(twoStatePipeline).toList()); // [110, 140]
```

In the first run, stage 1's state produces `1, 3, 6`; stage 2's **separate** state accumulates those values from `100`, producing `101, 104, 110`. In the second run, **both** stages re-initialize their states per gatherer semantics: stage 1 yields `10, 30`, and stage 2 yields `110, 140`. That is the essence of **per-pipeline state management**.

## 5. Dangerous Bug: Captured and Shared Mutable State

A common mistake is placing the accumulator **outside** `initializer` while assuming it belongs to each stream:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public final class LeakyGathererDemo {
    static Gatherer<Integer, ?, Integer> brokenGatherer() {
        int[] shared = {0}; // WRONG: mutable array captured in closure.
        return Gatherer.ofSequential((unused, value, downstream) -> {
            shared[0] += value;
            return downstream.push(shared[0]);
        });
    }

    public static void main(String[] args) {
        var broken = brokenGatherer();
        System.out.println(Stream.of(1, 2).gather(broken).toList());
        System.out.println(Stream.of(1, 2).gather(broken).toList());
    }
}
```

In a simple sequential run, the output can be:

```text
[1, 3]
[4, 6]
```

The second run does not reset to `0` because **the same `shared` array persists in the gatherer's closure**. Under concurrent execution, the problem worsens: runs share mutable data, causing race conditions and corrupted outputs. Even swapping in `AtomicInteger` or `ThreadLocal` to patch certain races **still fails to guarantee per-pipeline state isolation**.

The right fix moves the accumulator into state created by `initializer`:

```java
static final class SumState {
    int value;
}

static Gatherer<Integer, ?, Integer> correctGatherer() {
    return Gatherer.<Integer, SumState, Integer>ofSequential(
            SumState::new,
            Gatherer.Integrator.ofGreedy((state, x, downstream) -> {
                state.value = Math.addExact(state.value, x);
                return downstream.push(state.value);
            })
    );
}
```

Now the same `correctGatherer()` can be applied to fresh streams, starting a fresh sum each time. An equivalent bug also happens when writing `() -> sharedState` in `initializer`: syntactically it is a supplier, yet it **does not allocate a new object**. For mutable state, always use `State::new` or `() -> new State(...)`.

### What Must Not Escape the Invocation

Per the API contract, implementations must not capture, retain, or share across threads **references to state** or `Gatherer.Downstream` beyond the duration of the callback receiving them. Accordingly:

- Never store `state` in a static field, global collection, or background callback.
- Never retain `downstream` to call `push` after `integrate` or `finish` returns.
- Never rely on exact `initializer` or `finisher` invocation counts for business side effects; the library may optimize, partition, or short-circuit.
- Keep configuration parameters **immutable** (e.g., window size, threshold); allocate mutable buffer data via the supplier per evaluation.

If you need system-wide execution metrics, use dedicated metrics facilities with well-defined concurrency semantics. Metrics are **external pipeline observability**, not state belonging to the gather computation.

## 6. `finisher`, Buffered Data, and End-of-Chain Composition

Not every gatherer emits results immediately after each element:

- `scan` normally emits one result per input element.
- `windowFixed(n)` emits whenever `n` elements accumulate, and may emit an **incomplete final window** when upstream ends.
- `fold` accumulates the entire input and emits **one final value** (via finisher) if the pipeline is consumed far enough to need it.

Example composing `windowFixed` with `fold`:

```java
Gatherer<List<Integer>, ?, Integer> sumWindows =
        Gatherers.fold(
                () -> 0,
                (sum, window) ->
                        sum + window.stream().mapToInt(Integer::intValue).sum()
        );

List<Integer> result =
        Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.<Integer>windowFixed(2)
                        .andThen(sumWindows))
                .toList();

System.out.println(result); // [15]
```

The windows are `[1, 2]`, `[3, 4]`, and `[5]`. On completion, `fold` emits **one result** `15` to the pipeline. Do not confuse `fold` with `scan`: `scan` emits the prefix sequence, while `fold` emits only the final aggregated value.

### Short-Circuiting Case

The snippet below needs only the first result:

```java
var firstWindow =
        Stream.of(1, 2, 3, 4, 5, 6)
                .gather(Gatherers.windowFixed(2))
                .findFirst();

System.out.println(firstWindow.orElseThrow()); // [1, 2]
```

`findFirst()` can cause downstream to **need no more** elements. `Gatherer.Downstream.push(value)` returns a `boolean` indicating whether downstream still accepts data; `Downstream.isRejecting()` can be checked for rejection status. Custom integrators must respect this protocol instead of emitting endlessly or triggering side effects on unneeded items.

Do not assume every stage or finisher **definitely runs to completion** in pipelines containing `findFirst`, `limit`, or a self-short-circuiting gatherer. Likewise, if an earlier stage is `fold`, it must traverse input to produce its final result, so `findFirst` after `fold` cannot stop after the first source element.

## 7. `andThen` and Performance: Composition Does Not Imply Parallelism

`Stream.gather(first).gather(second)` and `Stream.gather(first.andThen(second))` are equivalent in **results and contract**. A Stream implementation **may** fuse adjacent `gather` stages (*fusion*) as an optimization, though there are **no guarantees regarding speedup**, object allocations, or exact callback counts.

For stateful custom gatherers:

- `Gatherer.ofSequential(...)` creates a **sequential** gatherer; without a valid `combiner`, the gatherer cannot be evaluated in parallel via state partitioning, even if the source stream has `parallel()`.
- `Gatherer.of(initializer, integrator, combiner, finisher)` lets you supply a state-merging rule to enable parallel execution. Each partition needs **independent state**, and `combiner` must produce correct results under any allowed split/merge tree.
- For prefix sums, cross-element state detection, or order-dependent sliding windows, never bolt on a combiner “to go faster” without proving encounter-order equivalence.
- Never conclude that `andThen` forces the entire Stream to “run single-threaded” or “auto-parallelize”: behavior depends on all stages, combiners, and Stream evaluation.
- `Gatherers.mapConcurrent(maxConcurrency, mapper)` runs mappers concurrently using virtual threads with bounded concurrency, but it is **not a state-management tool for `andThen`**. When needed, consider mapper thread safety, I/O, result ordering, overhead, and isolated resources.

Example to avoid:

```java
// Correctness cannot be proved by simply adding two prefix sums.
Gatherer.of(
        MyState::new,
        myPrefixIntegrator,
        (left, right) -> {
            left.total += right.total;
            return left;
        },
        myFinisher
);
```

This is **pseudocode illustrating a design flaw**: `MyState`, `myPrefixIntegrator`, and `myFinisher` are left undefined. Adding two final sums **does not retroactively fix emitted prefix values** from later partitions. Choose `ofSequential` for clearly ordered transformations like running sums, unless you have designed and verified an exact parallel algorithm.

## 8. Structuring Gatherers for Production Services

A reporting service processing batches of transactions might separate stages as:

```text
Integer source
    |
    v
runningSum()          (per-evaluation running sum state)
    |
    v
windowFixed(3)        (per-evaluation window buffer state)
    |
    v
toList()              (terminal operation)
```

You can write a factory returning a reusable **composed definition**:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class ReportPipeline {
    private ReportPipeline() { }

    static Gatherer<Integer, ?, List<Long>> forReports(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        return RunningTotal.runningSum()
                .andThen(Gatherers.windowFixed(batchSize));
    }

    static List<List<Long>> process(List<Integer> values, int batchSize) {
        return values.stream()
                .gather(forReports(batchSize))
                .toList();
    }
}
```

Here `batchSize` is **immutable configuration per factory call**; mutable state is still allocated inside the gatherer during stream evaluation. The same gatherer (or factory-produced gatherer) can serve multiple requests so long as it holds no reference to a prior request's state.

Design additional business validations:

- If inputs can be empty, decide explicitly: `scan` on empty input emits no prefixes, and `windowFixed` produces no windows.
- If `batchSize` can be large, bound memory for the window buffer; `windowFixed` may allocate structures proportional to window size.
- If numeric values can exceed `long`, pick a policy: `Math.addExact` to fail cleanly, or `BigInteger` for arbitrary precision.
- If streaming results per request, never retain state or `Downstream` past the terminal operation.
- To verify correctness under concurrency, test **multiple fresh streams running concurrently with the same gatherer definition**; do not treat `parallel()` as a substitute for that test.

### 8.1. Compilation, Runtime, and JDK Compatibility

Because Stream Gatherers are **final in JDK 24**, `--enable-preview` is not needed:

```bash
java -version
javac -version

javac --release 24 ComposedGatherersDemo.java
java ComposedGatherersDemo
```

If building on JDK 25/27 while targeting JDK 24+, keeping `--release 24` enforces API and bytecode bounds. If your product must support **Java 21**, you cannot use `java.util.stream.Gatherer` directly: keep loop/collector implementations or raise the minimum runtime. You **cannot** pass `--release 21` and expect APIs added in JDK 24 to exist.

Across Maven/Gradle/IDE/CI, ensure compiler, test runner, and production JVM are at least JDK 24. When deploying across multiple JDK vendors/versions, compare functionality and performance on realistic data rather than small demo timings.

## 9. Testing State Boundaries and Composition Semantics

At minimum, test these scenarios:

| Test | How to Test | Expected |
| --- | --- | --- |
| **Composition equivalence** | Same data, two fresh streams: `.gather(a).gather(b)` vs. `.gather(a.andThen(b))` | Semantically identical results. |
| **Transformation order** | Compare `scan -> windowFixed` vs. `windowFixed -> sumEachWindow` | Outputs differ as defined by each stage. |
| **Reuse of one gatherer definition** | Call `.gather(PIPELINE)` on two separate streams | Second pipeline carries no state from first pipeline. |
| **Concurrency** | Use the same safe custom gatherer on many fresh streams concurrently | No leaked state, no races when state is managed by initializer. |
| **Empty stream** | `Stream.<Integer>empty().gather(PIPELINE).toList()` | With `scan -> windowFixed`: empty list. |
| **Partial final batch** | 7 numbers grouped by 3 | Final group `[28]` emitted at end. |
| **Invalid batch size** | `Gatherers.windowFixed(0)` | `IllegalArgumentException`. |
| **Overflow** | Near `long` limits with `Math.addExact` | Detects overflow; does not wrap silently. |
| **Short-circuit** | `.gather(Gatherers.windowFixed(2)).findFirst()` | Returns first group; does not assume all integrators/finishers run to completion. |
| **Parallel** | Compare sequential vs. `parallel()` on custom gatherers with a combiner | Results match across partition splits/merges without shared mutable state. |

Practice exercises:

1. Change the main example to `Gatherers.scan(() -> 100, Integer::sum)` composed with `windowFixed(2)`. Write out each stage's results before running.
2. Create `Gatherer<Integer, ?, Long>` from `RunningTotal.runningSum()` and compose it with `Gatherers.scan(() -> 100L, Long::sum)`; run on two distinct streams and explain how state resets twice.
3. Write a custom gatherer removing **consecutive** duplicate values using supplier-created state. Prove results do not bleed across multiple fresh streams.
4. Change `State::new` to a supplier returning the same mutable object; observe the failure and fix it without using `AtomicInteger` merely to mask races.
5. With `windowFixed(4).andThen(fold(...))`, test empty, 2-element, 4-element, and 9-element inputs. Explain when `finisher` emits its result.
6. Try `parallel()` on a sequential gatherer and record your observations; explain why correctness and performance **cannot** be inferred solely from the method name `parallel`.

## 10. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “`andThen` returns the final result and runs the pipeline immediately.” | `andThen` returns a **new gatherer definition**; processing happens when the Stream is consumed. |
| “`andThen` is the same as `Stream.map(Function).andThen(...)`.” | `Gatherer.andThen` composes two **gatherers** that can be stateful, many-to-one, one-to-many, and have finishers; it is not a `Stream` method. |
| “`.gather(a).gather(b)` and `.gather(a.andThen(b))` give different results.” | Both are **semantically equivalent**; implementation/fusion differences do not guarantee different performance. |
| “A `static final` gatherer shares a single accumulator.” | `static final` holds an immutable definition; **per-evaluation state** must be created by `initializer`. |
| “Putting an `AtomicInteger` outside the supplier fixes everything.” | Atomicity does not isolate state across pipelines; results can still bleed together. |
| “`initializer` runs exactly once per Stream.” | With partitioning or optimizations, state counts can vary; never rely on a fixed call count. |
| “With `parallel()`, every gatherer runs in parallel.” | A gatherer with `defaultCombiner()` is not evaluated in parallel across state partitions. |
| “Both `fold` and `scan` emit results on every input.” | `scan` emits prefixes; `fold` emits the aggregated result upon completion. |
| “`findFirst()` still runs every stage to the end.” | Short-circuiting terminal operations can cause downstream rejection and stop upstream early. |
| “Stream Gatherers are still preview in Java 24.” | **JEP 485 is final in JDK 24**; preview notes from JDK 22/23 docs do not apply. |

## 11. Official Documentation for Verification

- [OpenJDK JEP 485 — Stream Gatherers (JDK 24)](https://openjdk.org/jeps/485): milestone making Gatherers a final API; describes use cases and design.
- [Oracle Java 24 — `Gatherer` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): defines `Gatherer<T,A,R>`, `andThen`, `initializer`, `integrator`, `combiner`, `finisher`, and state constraints.
- [Oracle Java 24 — `Gatherers` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `scan`, `fold`, `windowFixed`, `windowSliding`, and `mapConcurrent`.
- [Oracle Java 24 — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): intermediate transformation and potential fusion of consecutive `gather` calls.
- [Oracle Java 27 — `Gatherer` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): confirms non-shared state, sequential/parallel execution, and `andThen` contracts still apply on newer JDKs.
- [dev.java — The Gatherer API](https://dev.java/learn/api/streams/gatherers/): ecosystem examples of stateful gatherers, parallel state merging, and custom operations.

**Takeaway:** `andThen` connects the output of a preceding gatherer to the input of a following gatherer, creating **a reusable pipeline definition**. Each stage owns its own state; when a stream is evaluated, mutable state must be allocated via `initializer` for the **corresponding evaluation/partition**, never captured in shared variables outside closures. `Stream Gatherers` have been final since **JDK 24**; whether running on JDK 25 LTS or JDK 27, continue upholding contracts for state, short-circuiting, and combiners to prevent wrong results or cross-request data leaks.
