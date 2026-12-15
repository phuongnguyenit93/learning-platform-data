# Stream Gatherers: Custom Intermediate Transformations in Java 27

A Stream pipeline typically consists of a data source, intermediate transformations, and a terminal operation. Built-in operations such as `map`, `filter`, `flatMap`, and `distinct` solve many problems, yet they are not always sufficient. For example:

- Grouping consecutive elements into **windows** to compute a moving average.
- Computing a **running total** after every element rather than only the final sum.
- Grouping records with the same **consecutive** key without collecting the entire dataset.
- Emitting more or fewer output elements than input elements.
- Stopping data reading when a business condition occurs.
- Transforming elements with multiple concurrent tasks while capping the number of active tasks.

**Stream Gatherers** provide an extension point for such intermediate transformations. In Java 27, this API comprises `Stream.gather(Gatherer)`, the `Gatherer<T,A,R>` interface, and built-in implementations in the `Gatherers` class.

**Version status:** Stream Gatherers were officially standardized by **JEP 485 in JDK 24** and remain part of Java SE 27. From JDK 24 onward, examples using this API **do not require** `--enable-preview`. Official references: [Gatherer (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html), [Gatherers (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html), [Stream.gather (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)).

## 1. Where Does a Gatherer Sit in a Stream Pipeline?

Example of a standard pipeline:

~~~~java
import java.util.List;

List<Integer> result = List.of(1, 2, 3, 4, 5).stream()
        .filter(n -> n % 2 == 1)
        .map(n -> n * 10)
        .toList();

System.out.println(result); // [10, 30, 50]
~~~~

`filter` keeps or drops each element, `map` turns one element into one element, and `toList` **terminates** the pipeline and returns a list. When a transformation needs **memory of prior elements**, multiple outputs, or an action at the **end of the stream**, combining only `map` and `filter` can make code convoluted.

With a Gatherer, we place a custom transformation in an **intermediate position**:

~~~~java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> batches = List.of(1, 2, 3, 4, 5, 6, 7).stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(batches);
// [[1, 2, 3], [4, 5, 6], [7]]
~~~~

Diagram:

~~~~text
Source Stream<T>
      |
      v
  filter / map
      |
      v
  gather(Gatherer<T, A, R>)
      |   - initializer: creates state A
      |   - integrator: accepts T, pushes 0..n R values
      |   - combiner: merges state when parallel is supported
      |   - finisher: can emit final results
      v
     Stream<R>
      |
      v
   map / limit / toList / collect / ...
~~~~

`gather` is **not** a terminal operation: it returns a new `Stream<R>` to which normal processing steps can still be chained. It also obeys Stream **laziness**: the operation actually runs only when a terminal operation is present, and the pipeline requests only the needed elements.

### 1.1. When to Use a Gatherer Instead of Existing APIs?

| Requirement | Standard Choice | When a Gatherer Helps |
| --- | --- | --- |
| One input to one output | `map` | Only need a Gatherer when building a larger custom composition |
| Keep or drop one element | `filter` | No Gatherer needed unless using state or special logic |
| Expand each element into multiple elements | `flatMap` | When output depends on **previous/next** elements or shared state |
| Remove duplicates across the entire stream | `distinct` | When only collapsing **consecutive duplicates** |
| Take the first N elements | `limit` | When the stopping point depends on custom integration logic |
| Compute a total or collect at the end | `reduce`, `collect` | When results must be emitted as **Stream elements** for further processing |
| Fixed/sliding windows, running scans | No direct single intermediate operation | Use `Gatherers.windowFixed`, `windowSliding`, `scan` |
| Bounded concurrent mapping | Manual task coordination or executor | Use `Gatherers.mapConcurrent` with virtual threads |

**Principle:** use `map`/`filter`/`collect` when they already express the business logic cleanly. Gatherer is a tool for intermediate transformations not directly provided by Stream, not a replacement for every existing operation.

## 2. Five Built-In Gatherers in Java 27

The `java.util.stream.Gatherers` class currently provides five main factory methods:

| Method | Consumes | Emits | Purpose |
| --- | --- | --- | --- |
| `windowFixed(int size)` | Individual elements | Non-overlapping `List<T>` batches | Size-based batching |
| `windowSliding(int size)` | Individual elements | Overlapping sliding `List<T>` windows | Time-series analysis, moving averages |
| `fold(initial, folder)` | Multiple elements | A single combined result | Ordered accumulation while staying in the Stream |
| `scan(initial, scanner)` | Sequential elements | One accumulated result per element | Running totals, state history |
| `mapConcurrent(maxConcurrency, mapper)` | Individual elements | Mapper results with bounded concurrency | Independent tasks typically involving I/O waits |

These methods are official APIs in `java.base`; no external libraries are required. Window-size and concurrency-limit parameters must be **1 or greater**.

### 2.1. `windowFixed`: Splitting Data into Fixed Batches

~~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(windows);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
~~~~

- Windows are **non-overlapping** and preserve the source's encounter order.
- If leftover elements at the end do not fill a full window, the remainder is still emitted.
- If the source is **empty**, no windows are produced.
- Emitted windows are **unmodifiable Lists**; calling `add` or `set` on a window is disallowed.
- Passing `windowSize < 1` throws `IllegalArgumentException`.

Example: an order with 8 product IDs, where each request sends at most 3 IDs:

~~~~java
List<String> ids = List.of(
        "P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08");

List<List<String>> requests = ids.stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[P01, P02, P03], [P04, P05, P06], [P07, P08]]
~~~~

**Performance note:** the Javadoc notes that windows may be allocated eagerly and contiguously for performance reasons. Picking a huge window size even for a small source can waste memory; never let untrusted input determine `windowSize` without an upper bound.

### 2.2. `windowSliding`: Overlapping Sliding Windows

~~~~java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> windows = List.of(10, 20, 30, 40, 50).stream()
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
// [[10, 20, 30], [20, 30, 40], [30, 40, 50]]
~~~~

Each window of size 3 keeps the last two elements of the previous window and appends one new element. A classic use case is a moving average:

~~~~java
List<Double> averages = List.of(10, 20, 30, 40, 50).stream()
        .gather(Gatherers.windowSliding(3))
        .map(window -> window.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();

System.out.println(averages); // [20.0, 30.0, 40.0]
~~~~

Unlike `windowFixed`, `windowSliding` does not emit partial windows **while** the desired window size has not yet been reached. However, there is an important exception: **if the entire Stream has fewer elements than `windowSize`**, the Gatherer emits **one window containing all elements** (if non-empty).

~~~~java
System.out.println(
        List.of(1, 2).stream()
                .gather(Gatherers.windowSliding(5))
                .toList());
// [[1, 2]]

System.out.println(
        Stream.<Integer>empty()
                .gather(Gatherers.windowSliding(5))
                .toList());
// []
~~~~

Sliding windows are also unmodifiable Lists; source element count and window size strongly impact output volume. With N elements and window W, when N ≥ W there will be **N - W + 1** windows. When processing an entire Stream where each window can hold many objects, account for memory and CPU cost in downstream steps.

### 2.3. `scan`: Accumulated Result After Every Element

`scan` takes a `Supplier<R>` creating the initial state and a `BiFunction<R,T,R>` applied to new elements. It emits **the new value after every received element**:

~~~~java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> runningTotals = List.of(3, 4, 5).stream()
        .gather(Gatherers.scan(
                () -> 0,
                Integer::sum))
        .toList();

System.out.println(runningTotals); // [3, 7, 12]
~~~~

**The initial value 0 is not emitted separately**: only three outputs correspond to the three inputs. On an empty source, `scan` emits nothing.

In business logic, you can compute credit-limit usage after each transaction:

~~~~java
record Balance(long amount) {
}

List<Balance> balances = List.of(100L, -20L, 40L).stream()
        .gather(Gatherers.scan(
                () -> new Balance(0L),
                (current, delta) ->
                        new Balance(Math.addExact(current.amount(), delta))))
        .toList();

System.out.println(balances);
// [Balance[amount=100], Balance[amount=80], Balance[amount=120]]
~~~~

`scan` is an **order-dependent** accumulation. When applied to financial transactions, choose numeric units and handle overflow appropriately—such as using `Math.addExact` to avoid silent integer overflow.

### 2.4. `fold`: Accumulating One Result at the End While Remaining an Intermediate Operation

`fold` also takes an initial state and an accumulation function, but **does not emit a value per input**. It produces **one combined output** when upstream finishes without exception.

~~~~java
import java.util.List;
import java.util.stream.Gatherers;

List<String> grouped = List.of("a", "b", "c").stream()
        .gather(Gatherers.fold(
                () -> new StringBuilder(),
                (builder, text) -> builder.append(text.toUpperCase())))
        .map(StringBuilder::toString)
        .toList();

System.out.println(grouped); // [ABC]
~~~~

In this example, `fold` accumulates into a per-evaluation `StringBuilder`, and then `map` converts the result into a String. Because a Gatherer returns a Stream, you can continue chaining intermediate operations after `fold`.

Differences:

| Criterion | `scan` | `fold` |
| --- | --- | --- |
| Output count for N inputs | N outputs | One combined output upon successful completion |
| When output is produced | After each input | When upstream finishes |
| Primary purpose | Observe state transitions over time | Produce a combined result to process further as a Stream element |
| vs. `reduce`/`collect` | Not terminal | `fold` stays intermediate, whereas `reduce`/`collect` are terminal |

Do not assume `fold` is faster than `reduce`. If you only need a final value, `reduce` or `collect` is usually simpler. `fold` is useful when you need an **order-dependent** accumulation as a component inside a larger pipeline.

### 2.5. `mapConcurrent`: Bounded Concurrent Mapper

`Gatherers.mapConcurrent(int maxConcurrency, Function mapper)` executes the mapper using **virtual threads** and caps concurrent tasks according to the parameter. Results are delivered downstream in the **source's encounter order**, even though individual mappers may finish at different times.

Complete program:

~~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class ConcurrentLookupDemo {
    static String lookup(String itemCode) {
        try {
            // Simulates waiting for I/O response; standalone example, no real network call.
            Thread.sleep(20);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Lookup was interrupted", exception);
        }
        return "stock:" + itemCode;
    }

    public static void main(String[] args) {
        List<String> result = List.of("P01", "P02", "P03", "P04")
                .stream()
                .gather(Gatherers.mapConcurrent(3, ConcurrentLookupDemo::lookup))
                .toList();

        System.out.println(result);
        // [stock:P01, stock:P02, stock:P03, stock:P04]
    }
}
~~~~

Key points:

- `maxConcurrency` must be **≥ 1**; otherwise `IllegalArgumentException` is thrown.
- Mappers execute concurrently, so they must be **thread-safe** if sharing resources or state.
- `mapConcurrent` preserves **output order** but does not guarantee **start, completion, or side-effect order** of the mappers.
- When downstream no longer wants elements, in-flight tasks may be **requested to cancel on a best-effort basis**; do not assume they stop instantaneously.
- If a mapper completes exceptionally when its result is due to be emitted, the exception propagates per API rules as a `RuntimeException`; remaining tasks are canceled.
- Virtual threads are typically beneficial when work involves **I/O wait times**. Do not automatically infer that parallelizing CPU-heavy code will be faster.

Do not use `mapConcurrent` to dispatch business operations with **strictly once** side effects relying solely on the Gatherer's task handling and cancellation. External transactions require their own idempotency, timeout, and error-control mechanisms.

## 3. Anatomy of a Custom Gatherer

The `Gatherer<T,A,R>` interface has three type parameters:

| Parameter | Meaning |
| --- | --- |
| `T` | **Input** element type to the gather step |
| `A` | **Intermediate state** type; may be mutable, internal to the Gatherer |
| `R` | **Output** element type pushed down the pipeline |

A Gatherer is described by up to four components:

| Component | Conceptual Type | Role |
| --- | --- | --- |
| `initializer` | `Supplier<A>` | Creates fresh state for each execution/branch |
| `integrator` | `Gatherer.Integrator<A,T,R>` | Receives a `T`, updates state, and may push 0, 1, or many `R` |
| `combiner` | `BinaryOperator<A>` | Merges states of segments if the Gatherer supports parallel execution |
| `finisher` | `BiConsumer<A, Downstream<? super R>>` | Processes remaining state or emits final results when upstream ends |

A Gatherer does not have to define all four explicitly. `Gatherer.ofSequential(...)` offers overloads for **sequential** Gatherers; `Gatherer.of(...)` supports **parallel-capable** Gatherers when supplied with an appropriate combiner. When state or a finisher is unneeded, shorter overloads can be used.

### 3.1. Logical Lifecycle

A simple mental model:

~~~~text
                    initializer()
                         |
                         v
                    fresh state A
                         |
       element T ------> integrator(state, T, downstream)
                               |                  |
                               | update A         +--> push(R) 0..n times
                               |
                         repeat as needed
                               |
                    upstream ends or stops
                               |
                               v
                     finisher(state, downstream)
                               |
                               v
                        downstream / terminal
~~~~

This is a **semantic model**, not a promise of the exact invocation count of each method. In a parallel pipeline, the engine may create multiple independent states, process segments, and merge them. Components with suitable defaults may be optimized by the engine and not physically invoked exactly as drawn.

**Important warning:** do not store or share references to `state` or `Gatherer.Downstream` outside the active callback invocation. Both are runtime-managed artifacts for a single evaluation, not shared services or things to save into global variables.

### 3.2. Integrator Controls Output Pushing and Early Stopping

The integrator accepts three arguments: `state`, `element`, and `downstream`.

~~~~java
(state, element, downstream) -> {
    // May update state and decide whether to push an element.
    return downstream.push(element);
}
~~~~

- `downstream.push(result)` sends an element to the next stage.
- The `boolean` return value of `push` indicates whether downstream wants to receive more elements.
- The `boolean` returned by `integrator` tells the engine whether to keep pulling elements from upstream.
- If `integrator` returns `false`, processing can **short-circuit** as though upstream were exhausted; subsequent elements do not need to be processed.
- When emitting nothing for an input while continuing, the integrator can return `true` without calling `push`.

Do not return `true` after `downstream.push` has returned `false` if your Gatherer must respect downstream termination. For Gatherers capable of stopping early, directly returning the result of `push` is common.

### 3.3. What Is a Greedy Integrator?

`Gatherer.Integrator.ofGreedy(...)` creates an integrator declared **never to short-circuit upstream**. The runtime can leverage this characteristic to optimize pipelines, which also means a Greedy integrator is **unsuitable** when you want to stop on an arbitrary condition or stop when downstream needs no more data.

Use Greedy only when the transformation's contract genuinely never short-circuits upstream. Do not mark an integrator that might return false as Greedy just to "speed things up."

## 4. Stateless Custom Gatherer: Stopping at a Marker

Suppose sensor readings begin with non-negative values; a negative number indicates the source sent an **end marker**, and elements after that marker are invalid for this read.

~~~~java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class StopAtMarkerDemo {
    static Gatherer<Integer, ?, Integer> untilNegative() {
        return Gatherer.<Integer, Integer>ofSequential(
                (ignored, number, downstream) ->
                        number >= 0 && downstream.push(number));
    }

    public static void main(String[] args) {
        List<Integer> values = Stream.of(4, 7, 2, -1, 99, 100)
                .gather(untilNegative())
                .toList();

        System.out.println(values); // [4, 7, 2]
    }
}
~~~~

In the example:

1. `Gatherer.ofSequential` receives a stateless integrator using an internal `Void` state type.
2. If the number is non-negative, it is pushed downstream.
3. If a negative number is encountered, the expression returns `false` and halts gathering.
4. If downstream stops accepting elements, `downstream.push` can also return `false`.

When you only need a prefix based on a simple condition, `Stream.takeWhile` is also a good choice. This example illustrates the **short-circuiting mechanism a custom Gatherer can use when combining richer rules**.

**Input contract:** the snippet assumes `Integer` elements are non-null. If the source can contain null, define a policy and check before comparing `number >= 0` to avoid unboxing `NullPointerException`.

## 5. Stateful Custom Gatherer: Deduplicating Only Adjacent Elements

`Stream.distinct()` removes duplicates across the **entire** Stream; sometimes business logic only wants to collapse **consecutive equal** elements. For example, a signal list:

~~~~text
Input:   [A, A, B, B, A, A, C]
Output:  [A, B, A, C]
~~~~

We keep state holding the most recent value and a flag indicating whether any value has been seen:

~~~~java
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;

public class AdjacentDistinctDemo {
    static <T> Gatherer<T, ?, T> distinctAdjacent() {
        class State {
            T previous;
            boolean seen;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, current, downstream) -> {
                    if (state.seen && Objects.equals(state.previous, current)) {
                        return true; // Skip adjacent duplicate, keep reading.
                    }

                    state.seen = true;
                    state.previous = current;
                    return downstream.push(current);
                });
    }

    public static void main(String[] args) {
        List<String> events = List.of("A", "A", "B", "B", "A", "A", "C");

        List<String> result = events.stream()
                .gather(distinctAdjacent())
                .toList();

        System.out.println(result); // [A, B, A, C]
    }
}
~~~~

**Why not store state externally?** Each Gatherer execution requires independent state. Using `State::new` lets the runtime allocate state per evaluation, rather than declaring a `static` variable holding `previous` that breaks when concurrent requests or multiple pipelines run.

The `seen` flag is necessary to distinguish "no prior element yet" from "saw a null element." Thanks to `Objects.equals`, the algorithm also has well-defined semantics when the source contains null, provided downstream and subsequent stages accept null. The main example uses `List.of`, so the source itself contains no nulls.

**Comparison with `distinct()`:**

~~~~java
List<String> input = List.of("A", "A", "B", "A");

System.out.println(input.stream().distinct().toList());
// [A, B]

System.out.println(input.stream().gather(distinctAdjacent()).toList());
// [A, B, A]
~~~~

`distinctAdjacent()` can process a long Stream retaining only the **previous value**. `distinct()` may need to store the set of all seen values. The two operations are not equivalent; choose according to business deduplication requirements.

### 5.1. Why Use `ofSequential` Instead of Writing a Custom Combiner?

The result depends on the relationship between the last element of the previous segment and the first element of the next segment. If segments ran in parallel, a correct combiner would have to reconcile that boundary. Simply merging "most recent value" states is **not enough** to preserve correctness.

`Gatherer.ofSequential` intentionally declares a Gatherer without a parallel-capable combiner. It still preserves the right ordered result for the example above, even if the pipeline source is marked `parallel()`: this Gatherer stage must be evaluated sequentially by contract.

## 6. Custom Gatherer with Finisher: Grouping Consecutive Records by Key

To understand `finisher`, consider chronological sensor readings:

~~~~text
(A, 3), (A, 4), (B, 9), (B, 11), (A, 5)
      |
      v
Run(A, [3,4]), Run(B, [9,11]), Run(A, [5])
~~~~

The requirement is **merging adjacent records with the same sensor ID**, not grouping all A records globally across all positions. Whenever the ID changes, the Gatherer emits the completed group. When upstream ends, the **remaining group** must be emitted by the finisher.

The program below can be saved as `ConsecutiveGroupDemo.java`:

~~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;

record Reading(String sensorId, int value) {
    Reading {
        Objects.requireNonNull(sensorId, "sensorId");
    }
}

record SensorRun(String sensorId, List<Integer> values) {
}

public class ConsecutiveGroupDemo {
    static Gatherer<Reading, ?, SensorRun> groupConsecutive() {
        class State {
            String sensorId;
            final List<Integer> values = new ArrayList<>();
        }

        return Gatherer.<Reading, State, SensorRun>ofSequential(
                State::new,
                (state, reading, downstream) -> {
                    Objects.requireNonNull(reading, "reading");

                    if (!state.values.isEmpty()
                            && !state.sensorId.equals(reading.sensorId())) {

                        SensorRun completed = new SensorRun(
                                state.sensorId,
                                List.copyOf(state.values));

                        state.values.clear();
                        if (!downstream.push(completed)) {
                            return false;
                        }
                    }

                    state.sensorId = reading.sensorId();
                    state.values.add(reading.value());
                    return true;
                },
                (state, downstream) -> {
                    if (!state.values.isEmpty()) {
                        downstream.push(new SensorRun(
                                state.sensorId,
                                List.copyOf(state.values)));
                    }
                });
    }

    public static void main(String[] args) {
        List<Reading> input = List.of(
                new Reading("A", 3),
                new Reading("A", 4),
                new Reading("B", 9),
                new Reading("B", 11),
                new Reading("A", 5));

        List<SensorRun> runs = input.stream()
                .gather(groupConsecutive())
                .toList();

        runs.forEach(System.out::println);
        // SensorRun[sensorId=A, values=[3, 4]]
        // SensorRun[sensorId=B, values=[9, 11]]
        // SensorRun[sensorId=A, values=[5]]
    }
}
~~~~

Examine the three parts closely:

1. **Initializer:** `State::new` allocates a fresh buffer.
2. **Integrator:** when the key changes, copy the buffer into a `SensorRun` and call `downstream.push`, then start the next group.
3. **Finisher:** if the buffer is non-empty when upstream ends, emit the final group.

`List.copyOf` ensures each emitted group does not share the **mutable structure** of `state.values`. Pushing `state.values` directly and calling `clear()` to reuse it could cause downstream recipients to observe mutated or empty data unexpectedly.

**Short-circuit detail:** the integrator clears the buffer **before** calling `push`. If `push` returns `false` and the finisher still runs, the buffer no longer holds the already-sent group to emit twice. State and finisher design must account for early termination paths, not just full-source consumption.

In this example, a group only starts when a new reading arrives; an empty stream yields an empty result. If a single consecutive run contains millions of readings, the buffer grows accordingly. Production applications may need group-size caps, chunked emission, or time-based partitioning depending on goals.

## 7. Combiner and Parallel Execution Capability

When processing a Stream in parallel, the runtime can split data into segments. With a stateful Gatherer, each segment needs its own state; the **combiner** defines how two processed states merge to yield a result equivalent to sequential execution.

You cannot just attach any combiner and consider the algorithm parallel-correct. A combiner must preserve **encounter-order** semantics if output depends on order, remain compatible with initializer and integrator, and avoid holding state references to mutate after handing them off to the next stage.

### 7.1. Example with Combiner: Summing Integers into One Stream Element

For summing small integers without overflow, each segment's state can track a **local total** and then add those totals together. Example showing all four components:

~~~~java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ParallelGathererDemo {
    static Gatherer<Integer, ?, Long> sumAsElement() {
        class State {
            long total;
        }

        return Gatherer.<Integer, State, Long>of(
                State::new,
                Gatherer.Integrator.ofGreedy(
                        (state, value, downstream) -> {
                            state.total = Math.addExact(state.total, value);
                            return true;
                        }),
                (left, right) -> {
                    left.total = Math.addExact(left.total, right.total);
                    return left;
                },
                (state, downstream) ->
                        downstream.push(state.total));
    }

    public static void main(String[] args) {
        List<Long> totals = Stream.of(1, 2, 3, 4, 5)
                .parallel()
                .gather(sumAsElement())
                .toList();

        System.out.println(totals); // [15]
    }
}
~~~~

Components:

- `State::new` initializes each segment's total to 0.
- The integrator is **Greedy** because it never proactively stops upstream and pushes nothing during accumulation.
- The combiner adds two local totals and returns a state containing the combined total.
- The finisher emits exact **one** combined `Long` upon completion.

For very large numbers that could overflow, `Math.addExact` detects errors. When data has large negative and positive numbers, segment addition order can affect when overflow is detected; do not treat behavior as identical in all overflow scenarios. If exact sums beyond `long` bounds are needed, use a numeric type with suitable range such as `BigInteger`.

**Purpose note:** this example illustrates combiner structure. For ordinary summation, `mapToLong(...).sum()`, `reduce`, or `collect` remains simpler. Furthermore, providing a combiner only makes a Gatherer **capable** of parallel execution; the runtime does not guarantee every evaluation will actually run in parallel or run faster.

### 7.2. Why Order-Dependent Gatherers Are Hard to Parallelize

Consider grouping consecutive records:

~~~~text
Segment 1: A, A, B
Segment 2: B, B, C
~~~~

If each segment emits results too early, the two B runs on either side of the boundary split into two groups even though they are contiguous across the whole source. A correct combiner must retain enough boundary information and reconcile it **before** emitting final results.

Hence `ofSequential` is usually the safer, clearer choice for order-dependent transformations, especially when the algorithm needs to push results eagerly or stop early. Design a combiner only when semantic correctness is proven and a real performance need exists.

## 8. Composing Multiple Gatherers with `andThen`

The `Gatherer` interface provides `andThen` to compose the logic of two Gatherers into one Gatherer:

~~~~java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererCompositionDemo {
    public static void main(String[] args) {
        Gatherer<Integer, ?, List<Integer>> pairs =
                Gatherers.windowFixed(2);

        Gatherer<List<Integer>, ?, Integer> sumEachWindow =
                Gatherer.<List<Integer>, Integer>of(
                        (ignored, batch, downstream) ->
                                downstream.push(
                                        batch.stream()
                                                .mapToInt(Integer::intValue)
                                                .sum()));

        List<Integer> sums = Stream.of(1, 2, 3, 4, 5)
                .gather(pairs.andThen(sumEachWindow))
                .toList();

        System.out.println(sums); // [3, 7, 5]
    }
}
~~~~

`pairs` transforms `Integer` into `List<Integer>`, while `sumEachWindow` transforms each list into `Integer`. `andThen` chains both transformations into `Gatherer<Integer, ?, Integer>`.

If you do not need reuse as a combined Gatherer, the clearer style is often:

~~~~java
List<Integer> sums = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream().mapToInt(Integer::intValue).sum())
        .toList();
~~~~

Both approaches achieve the same goal on the sample data. `andThen` is useful for building a **reusable transformation component** to plug into multiple pipelines, or combining two custom gatherers with complementary logic.

The API permits implementations to optimize consecutive gatherers, but makes no guarantee that every composition is fused into dramatic speedup. Prioritize correctness and readability before benchmarking optimizations.

## 9. Stream Gatherer vs. Collector and Spliterator

| Characteristic | `Gatherer` | `Collector` | `Spliterator` |
| --- | --- | --- | --- |
| Typical position | **Intermediate operation** via `gather` | **Terminal operation** via `collect` | Source traversal/splitting abstraction |
| Observable outputs | 0, 1, or many elements per input / at end | One terminal result value | Defines how elements are supplied to Stream |
| Has internal state? | Can have | Can have | Can have |
| Can chain `map`/`filter` afterward? | Yes | No, because the pipeline has terminated | Must construct a Stream from the Spliterator |
| Can short-circuit? | Yes, if the integrator is designed to | Depends on terminal and execution | Responsibility of the traversal process |
| Parallel execution | Possible when a valid combiner is provided | Depends on collector and source | Can split work via `trySplit` |
| Primary purpose | Transform a stream via custom intermediate logic | Collect/produce one final result | Low-level control of data traversal |

For instance, if you simply want to group all records by customer ID:

~~~~java
Map<String, List<Order>> ordersByCustomer = orders.stream()
        .collect(Collectors.groupingBy(Order::customerId));
~~~~

Here `Order` is a hypothetical business type with an `customerId()` accessor; the example illustrates the intent of `groupingBy`. Do not write a custom Gatherer to replace a built-in collector.

Conversely, if you want to **emit a group as soon as the customer ID switches to another ID** so `map`/`filter` can continue processing it, a Gatherer with state and finisher like `groupConsecutive` fits better.

`Spliterator` is useful when the **data source itself** has special traversal/splitting behavior. Gatherer is useful when you already have a Stream source and want to add a **custom intermediate transformation step**.

## 10. Ordering, State, and Stream Rules

### 10.1. Encounter Order Is Part of the Contract

Many Gatherers accumulate or window elements based on encounter order. With a `List` source, encounter order normally matches list order. With a plain `HashSet`, traversal order is not guaranteed; applying `windowFixed` on such a source does not guarantee identical groups across runs.

~~~~java
List<Integer> ordered = List.of(1, 2, 3, 4, 5);

System.out.println(ordered.stream()
        .gather(Gatherers.windowFixed(2))
        .toList());
// [[1, 2], [3, 4], [5]]
~~~~

If the requirement is grouping by **time**, establish ordering at the source or apply `sorted(...)` on the right key before `gather`. Do not depend on arbitrary set iteration order.

### 10.2. State Must Belong to the Evaluation

Example of **what not to do**:

~~~~java
// Design flaw: state is shared across pipelines.
static int runningTotal;

static int accumulate(int value) {
    return runningTotal += value;
}
~~~~

Using this static variable with `map` allows independent pipelines and different threads to interfere with each other, making results depend on call order. Instead, declare state inside a Gatherer via an `initializer` such as `Gatherers.scan` or `Gatherer.ofSequential`.

Internal state of a sequential Gatherer can be mutable; you do not automatically need `AtomicReference` or `synchronized` per element when the runtime guarantees sequential access to that state. For parallel Gatherers, the runtime manages per-segment states; the **combiner** must merge properly, while references to external resources still need their own thread-safety policy.

### 10.3. Do Not Modify the Stream Source Inside Callbacks

A general Stream requirement is that lambdas/callbacks must be **non-interfering** with the data source being traversed. For instance, do not add/remove elements in a source `ArrayList` from inside an integrator. Consequences can be `ConcurrentModificationException`, undefined results, or logic errors.

~~~~java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// Do not do this:
// values.stream().gather(Gatherer.ofSequential(
//     (ignored, value, downstream) -> {
//         values.add(99); // Directly interferes with the source
//         return downstream.push(value);
//     }
// )).toList();
~~~~

If you need to construct a new result, push new elements via `downstream.push` or hold Gatherer-internal state rather than mutating the source itself.

### 10.4. Short-Circuiting and Downstream Operation Results

Terminal or intermediate operations such as `findFirst`, `limit`, or another Gatherer can avoid consuming all of upstream. Therefore:

- Do not rely on a callback being called **exactly once per source element** when a pipeline can stop early.
- Do not rely on `finisher` to execute external business transactions in place of explicit resource/lifecycle management.
- Do not hold data or resources needing cleanup outside the Stream evaluation contract without a dedicated closing mechanism.
- When building a Gatherer, respect the boolean result of `downstream.push` if the integrator supports early stopping.

An example:

~~~~java
List<List<Integer>> firstTwoWindows = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.windowFixed(3))
        .limit(2)
        .toList();

System.out.println(firstTwoWindows);
// [[1, 2, 3], [4, 5, 6]]
~~~~

An infinite source can produce a finite result via downstream limiting, provided the pipeline/gatherer stops pulling data when downstream wants no more. Do not combine an infinite source with `fold`, which emits only at the end, and expect `findFirst` to return immediately: without a termination point or stopping mechanism, the final output may never be emitted.

## 11. Performance, Memory, and Error Handling

### 11.1. Do Not Assume "gather" Is Automatically Faster

Gatherers add expressiveness, not a promise to speed up every pipeline. Consider:

| Case | Cost / Limit to Consider |
| --- | --- |
| `windowFixed` with very large window | May allocate a large buffer even on small sources |
| `windowSliding` with many windows | Can allocate many lists/windows and reprocess overlapping elements |
| `fold`/custom accumulating gatherer | State can grow with dataset size if unbounded |
| `scan` storing mutable history | If outputs share the same mutable state object, aliasing and post-emit mutation can occur |
| `mapConcurrent` | Spawns and coordinates tasks; has scheduling overhead and risks overloading downstream services |
| `parallel()` with stateful Gatherer | Requires a valid combiner; no guarantee it runs in parallel or faster |
| `andThen` | May be fused by optimizations, with no specific cost guarantee |

For large datasets, consider **not collecting all results into `toList()`** if the goal is chunk-by-chunk processing; use another terminal operation or feed into a suitable batch processor. However, if performing I/O with side effects, define error handling, retries, and idempotency explicitly without relying on Stream optimizations.

### 11.2. Avoid Pushing a Mutable Object and Continuing to Mutate It

Counter-example:

~~~~java
// WRONG if each output must be an independent snapshot.
// State is an ArrayList, and state itself is pushed downstream.
// Later state.clear()/state.add(...) will corrupt previously emitted results.
downstream.push(state);
state.clear();
~~~~

Better approach:

~~~~java
downstream.push(List.copyOf(state));
state.clear();
~~~~

When elements inside state are mutable objects, `List.copyOf` only copies the **list structure**—it does not deep-copy elements. Consider element ownership and immutability models.

### 11.3. Errors in initializer, integrator, combiner, finisher

If a callback throws an exception, Stream evaluation may abort. Specifically with `mapConcurrent`, remaining tasks are requested to cancel, though cancellation is best-effort.

Some principles:

1. Validate Gatherer parameters before starting: e.g., `windowFixed(0)` or `mapConcurrent(0, mapper)` is invalid.
2. Choose a clear error policy: propagate exceptions, or emit a result type representing failure.
3. Do not catch and swallow exceptions if callers need to know a record failed.
4. When a concurrent mapper calls an external service, bound `maxConcurrency` by the service's capacity, not solely by CPU count.
5. Source resources like `Files.lines(path)` must be closed with `try-with-resources`, because `Stream` is `AutoCloseable` yet not every pipeline closes its source automatically upon terminal completion.

File-source example (syntax illustration only; handle `IOException` per application):

~~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

static List<List<String>> readBatches(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.gather(Gatherers.windowFixed(100)).toList();
    }
}
~~~~

The resulting `List<List<String>>` outlives closing the file Stream; the windows contain already-read Strings. Still, collecting all batches into a list retains memory proportional to the whole file; for very large files, consider processing each batch as it is emitted.

### 11.4. Do Not Use Gatherer as a General-Purpose Async Framework

`Stream.gather` is a Stream **intermediate** transformation API. `mapConcurrent` can run mappers on virtual threads, but does not replace message queues, durable retry systems, distributed transactions, or reactive streams with distinct backpressure contracts.

When work requires delivery guarantees, exactly-once processing, audit logging, or long-lived resource coordination, design those at the application or system layer. A Gatherer should stick to data transformation within a Stream pipeline.

## 12. Behavior Test Matrix and Edge Cases

Before shipping a custom Gatherer into a library, verify **result count**, **result order**, and **termination conditions**. Useful test inputs:

| Transformation | Input | Expected Result |
| --- | --- | --- |
| `windowFixed(2)` | `[1, 2, 3, 4, 5]` | `[[1, 2], [3, 4], [5]]` |
| `windowFixed(5)` | `[1, 2]` | `[[1, 2]]` |
| `windowFixed(3)` | `[]` | `[]` |
| `windowSliding(3)` | `[1, 2, 3, 4]` | `[[1, 2, 3], [2, 3, 4]]` |
| `windowSliding(5)` | `[1, 2]` | `[[1, 2]]` |
| `windowSliding(5)` | `[]` | `[]` |
| `scan(() -> 0, Integer::sum)` | `[2, 3, 4]` | `[2, 5, 9]` |
| `fold(() -> "", String::concat)` | `["A", "B"]` | Single output `"AB"` |
| `distinctAdjacent()` | `["A", "A", "B", "A"]` | `["A", "B", "A"]` |
| `untilNegative()` | `[2, 3, -1, 9]` | `[2, 3]` |
| `groupConsecutive()` | `[(A,1), (B,2), (B,3)]` | Two groups A and B |
| `mapConcurrent(3, mapper)` | `[A, B, C]` | Three results preserving encounter order |

Specific tests for custom Gatherers:

- **Empty source:** do initializer and finisher emit unexpected outputs?
- **Single element:** is it dropped because not enough data arrived to emit a result?
- **Group boundaries:** are the last/first elements of adjacent groups handled properly?
- **Early termination:** after the integrator returns false, what remains in state and what does the finisher emit?
- **Multiple independent runs:** is any state leaked across uses of the same Gatherer instance?
- **Mapper/integrator failures:** do exceptions propagate and are resources released properly?
- **Parallel:** do results match sequential execution when the Gatherer has a combiner?
- **Infinite sources:** does the pipeline actually have a stopping point, or is it waiting for upstream to end?

For `windowFixed` and `windowSliding`, also test `windowSize=0`, negative values, and sizes much larger than the source. Factory methods reject sizes below 1; oversized windows can cause unnecessary memory overhead even on tiny inputs.

## 13. Common Mistakes

| Mistake | Why It Causes Issues | Resolution |
| --- | --- | --- |
| Thinking Gatherer is a terminal operation | Misunderstands `gather` since it still returns `Stream<R>` | Chain `map`/`filter`/`toList` or another terminal after `gather` |
| Using `fold` on an infinite source with no end point | `fold` needs upstream completion to emit its final value | Use `scan` or design a stopping condition |
| Expecting `scan` to emit the initial seed separately | `scan` emits only after each input | Prepend initial state separately if needed |
| Assuming `windowSliding` always waits for W elements before emitting anything | If the source is shorter than W, it emits one window containing the entire source | Test the N < W case |
| Replacing `distinct()` with consecutive deduplication without checking requirements | The two have different semantics | Choose between global and adjacent deduplication |
| Storing state in a static field | Leaks state and causes data races across pipelines | Place state inside `initializer` |
| Pushing a mutable buffer then calling `clear` | Downstream observes mutated data | Create a snapshot before `push` |
| Forgetting to emit the final group | Integrator flushes only when a new key arrives | Use a `finisher` |
| Ignoring a `false` return from `downstream.push` | Can consume upstream unnecessarily | Return false when downstream accepts no more |
| Marking a short-circuiting integrator as Greedy | Runtime may assume it never short-circuits | Use `ofGreedy` only when semantically valid |
| Writing a combiner ignoring segment boundaries | Parallel runs can merge order/groups incorrectly | Prove merging rules or use `ofSequential` |
| Equating `mapConcurrent` with `parallel()` | One dispatches mappers on virtual threads; the other runs a parallel stream | Choose based on workload type and ordering contracts |
| Relying on mapper completion order | `mapConcurrent` guarantees only result encounter order | Do not depend on side-effect order |
| Setting maxConcurrency arbitrarily huge | Can overload downstream services or exhaust resources | Measure and bound according to external system limits |
| Retaining `Gatherer.Downstream` outside the callback | Violates lifecycle contract | Use downstream only within engine-invoked callbacks |
| Mutating the source collection while gathering | Interferes with the source and can corrupt traversal | Hold private state and emit new outputs |
| Using a Gatherer for logic covered by simple `map`/`collect` | Adds unnecessary complexity | Prefer simpler existing APIs |

## 14. Decision Guide

When choosing a tool, start from **output data characteristics**:

1. **One input element to one output element**, stateless: prefer `map`.
2. **Keep or drop** based on an element-independent predicate: prefer `filter`.
3. **One element to many elements** without needing cross-input state: prefer `flatMap`, or `mapMulti` when appropriate.
4. **Aggregate data at the end** with no remaining intermediate steps: prefer `collect`/`reduce`.
5. **Fixed or sliding windows:** use `Gatherers.windowFixed`/`windowSliding`.
6. **Step-by-step accumulation:** use `Gatherers.scan`.
7. **Accumulate to one output while staying in the Stream:** consider `Gatherers.fold`.
8. **Independent I/O-bound mappers** needing bounded concurrency: consider `Gatherers.mapConcurrent`.
9. **Custom intermediate transformation** needing state/buffer/finisher/early stop: build a `Gatherer` via `ofSequential`; add a combiner only when proven correct and beneficial.

### Checklist for a Custom Gatherer

- [ ] Clearly defined input type `T`, state `A`, and output `R`.
- [ ] Each evaluation gets isolated state; neither state nor downstream escapes callbacks.
- [ ] Integrator clearly specifies when 0, 1, or many elements are pushed.
- [ ] If short-circuiting, boolean return values are accurate and respect downstream.
- [ ] If buffering unpushed elements, finisher handles both normal completion and early termination.
- [ ] Outputs do not share mutable objects that change after push, unless explicitly contracted.
- [ ] Tested against empty sources, single elements, long streams, and group/window boundaries.
- [ ] If supporting parallel execution, combiner preserves equivalence to sequential results.
- [ ] Callbacks do not modify the Stream source or rely on exact side-effect execution counts.
- [ ] Resource usage is bounded when windows/buffers or concurrent mappers can grow load.
- [ ] Compared against simpler Stream operations to avoid reinventing existing features.

## Official References

- [Java SE 27 – Gatherer<T,A,R>](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): initializer, integrator, combiner, finisher model, `of`, `ofSequential`, `andThen`.
- [Java SE 27 – Gatherers](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): five built-in implementations, boundary conditions, and concurrent semantics.
- [Java SE 27 – Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): `Stream.gather`, lazy evaluation, non-interference, encounter order, and terminal operations.
- [Java SE 27 – Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): integration callback, boolean return value, and `ofGreedy`.
- [Java SE 27 – Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): pushing outputs and receiving stop signals.
- [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485): feature finalization in JDK 24.

**Conclusion:** Stream Gatherers extend Streams with **custom intermediate transformations**, including stateful transformations, emitting more or fewer elements, end-of-stream handling, and short-circuiting. Start with Java 27's built-in Gatherers; implement a custom `Gatherer` only when different semantics are required. Designing initializer, integrator, finisher, and combiner to obey the contract ensures accurate, reusable, and safe results across evaluation modes.
