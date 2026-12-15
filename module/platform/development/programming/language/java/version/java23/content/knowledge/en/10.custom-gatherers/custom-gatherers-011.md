# Testing Sequential, Parallel Equivalence, and Early Termination

A Custom Gatherer can run sequentially or be processed in parallel if it supplies a suitable state-combining function. Beyond checking the final output, you need to verify the correctness of each state part, output order, and behavior when the pipeline does not need to read the entire source. These are areas easily overlooked when a Gatherer works on a small stream but fails when switched to `parallelStream()` or when downstream terminates early.

`Gatherer` is an official API since Java 24 via JEP 485. Java 22 (JEP 461) and Java 23 (JEP 473) were preview stages prior to API finalization. The examples in this article use the stable API on JDK 24 and later without requiring `--enable-preview`.

## 1. Four Functions That Determine Gatherer Behavior

A Gatherer is described by three types and up to four functions:

```java
Gatherer<T, A, R>
```

| Component | Role | What to verify |
| --- | --- | --- |
| `T` | Input element type | Does not skip or double-integrate elements within the source portion consumed by the Gatherer; short-circuiting may terminate the rest |
| `A` | Intermediate state type | Fresh state is created independently for each initialization/partition |
| `R` | Output element type | Results have the expected values, count, and order |
| `initializer()` | Creates initial state | Never returns the same shared mutable object across multiple evaluations |
| `integrator()` | Processes an input element, updates state, and may emit output | Returns `false` when wanting no more elements; propagates `downstream.push` result when downstream rejects further data |
| `combiner()` | Merges two partition states | Merge preserves semantics; typically requires associativity and must preserve order if results depend on input order |
| `finisher()` | Performs the final step after upstream completes | Emits final results only from fully integrated or combined state |

Two key factory methods:

- `Gatherer.of(initializer, integrator, combiner, finisher)` creates a Gatherer capable of parallel processing. The combiner must genuinely merge two independent states.
- `Gatherer.ofSequential(initializer, integrator[, finisher])` creates a sequential-only Gatherer. This is the right choice when logic depends on a single ordered state or lacks a valid way to combine states.

If the default combiner (`Gatherer.defaultCombiner()`) is used, the Gatherer is evaluated only sequentially. Calling `.parallel()` on a stream does not automatically turn a sequential Gatherer into one that combines in parallel.

## 2. Testing a Parallel-Capable Gatherer

The first example builds a Gatherer that computes the count and sum of a stream of numbers. The result is emitted once in `finisher`, after all elements have been processed. We use `BigInteger` for the sum to keep test cases from breaking due to `long` overflow.

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.LongStream;

public class GathererParallelTest {
    record Summary(long count, BigInteger sum) {}

    static final class SummaryState {
        long count;
        BigInteger sum = BigInteger.ZERO;

        void add(long value) {
            count = Math.incrementExact(count);
            sum = sum.add(BigInteger.valueOf(value));
        }

        SummaryState combine(SummaryState other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }
    }

    static Gatherer<Long, SummaryState, Summary> summarize() {
        return Gatherer.of(
                SummaryState::new,
                (state, value, downstream) -> {
                    state.add(value);
                    return true;
                },
                SummaryState::combine,
                (state, downstream) -> {
                    downstream.push(new Summary(state.count, state.sum));
                }
        );
    }

    public static void main(String[] args) {
        List<Long> values = LongStream.rangeClosed(1, 100_000)
                .boxed()
                .toList();

        Gatherer<Long, SummaryState, Summary> gatherer = summarize();

        Summary sequential = values.stream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        Summary parallel = values.parallelStream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        if (!sequential.equals(parallel)) {
            throw new AssertionError(
                    "Sequential and parallel results differ: "
                            + sequential + " vs " + parallel);
        }

        System.out.println(sequential);
        System.out.println("Sequential and parallel results match.");
    }
}
```

Expected output:

```text
Summary[count=100000, sum=5000050000]
Sequential and parallel results match.
```

`SummaryState::combine` adds the right state's count and sum into the left state and returns the merged state. Integer count and `BigInteger` addition are associative, so splitting the source into different partitions does not alter the final result. Each partition has its own state created by `SummaryState::new`; no shared static mutable variable exists between integrators.

`findFirst()` retrieves the single result emitted by the finisher. It cannot make this Gatherer stop reading the source after the first element, because computing the sum and count requires the Gatherer to process all inputs before creating `Summary`.

## 3. Testing Order When Combining Partitions

The sum example above is order-independent. If the output depends on encounter order, the combiner must merge the left part before the right part. The example below illustrates this principle with a Gatherer that builds a string from elements:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;

public class GathererOrderTest {
    static Gatherer<String, List<String>, String> joinInEncounterOrder() {
        return Gatherer.<String, List<String>, String>of(
                ArrayList::new,
                (state, value, downstream) -> {
                    state.add(value);
                    return true;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                (state, downstream) -> {
                    downstream.push(String.join(" -> ", state));
                }
        );
    }

    public static void main(String[] args) {
        List<String> words = List.of("đỏ", "xanh", "vàng", "tím");
        Gatherer<String, List<String>, String> gatherer = joinInEncounterOrder();

        String sequential = words.stream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        String parallel = words.parallelStream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        if (!sequential.equals(parallel)) {
            throw new AssertionError("Encounter order was not preserved");
        }

        System.out.println(sequential);
    }
}
```

The combiner `left.addAll(right)` preserves the order between the two partitions. Writing it backward as `right.addAll(left)` and returning `right` could reverse segment order. This is an example for testing combiner correctness, not a replacement for `Collectors.joining` or `Stream.toList()` in typical application code: the state keeps all elements in memory and only emits the string once the source ends.

For a Gatherer with order-dependent output, test at least:

- Streams with encounter order, such as `List.stream()` and `List.parallelStream()`.
- Sequential and parallel results matching in both values and order.
- Empty, single-element, and multi-element sources to verify the combiner with small states.
- The combiner always merging in the data's true semantic direction, without relying on thread execution order.

## 4. Testing a Sequential-Only Gatherer

Not every Gatherer can combine states correctly. For example, a transformation that needs to maintain a single state and stop right at the first element failing a condition can be built with `ofSequential`:

`ofSequential` keeps the Gatherer in sequential mode even if the source pipeline is marked `.parallel()`. Do not use `.parallel()` expecting this Gatherer's integrator to run concurrently.

```java
import java.util.function.Predicate;
import java.util.stream.Gatherer;

static <T> Gatherer<T, ?, T> takeWhile(Predicate<? super T> predicate) {
    return Gatherer.<T, T>ofSequential(
            (unused, element, downstream) ->
                    predicate.test(element) && downstream.push(element)
    );
}
```

The integrator emits the element only while the predicate holds. When encountering an element that does not satisfy the condition, it returns `false`; the Stream delivers no further elements to that sequential Gatherer's integrator. If `downstream.push(element)` returns `false`, that result is also propagated back to stop integration.

We can test this behavior with an infinite source:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger inspected = new AtomicInteger();

List<Integer> prefix = Stream.iterate(1, n -> n + 1)
        .peek(ignored -> inspected.incrementAndGet())
        .gather(takeWhile(n -> n <= 5))
        .toList();

if (!prefix.equals(List.of(1, 2, 3, 4, 5))) {
    throw new AssertionError("Unexpected prefix: " + prefix);
}

if (inspected.get() != 6) {
    throw new AssertionError("Expected to inspect the boundary element too");
}

System.out.println(prefix);          // [1, 2, 3, 4, 5]
System.out.println(inspected.get()); // 6
```

The source must read up to `6` to evaluate the predicate and discover that this element is the stopping boundary. Element `6` is not emitted downstream. This tests early termination initiated by the integrator itself.

## 5. Testing When Downstream Stops Accepting Data

Another case is when downstream finishes early, such as with the terminal operation `findFirst()`. Once downstream has the first element, `downstream.push` returns `false`. The integrator should return that exact value so the pipeline stops consuming the source:

```java
AtomicInteger inspected = new AtomicInteger();

var first = Stream.iterate(1, n -> n + 1)
        .peek(ignored -> inspected.incrementAndGet())
        .gather(takeWhile(n -> true))
        .findFirst();

if (first.orElseThrow() != 1 || inspected.get() != 1) {
    throw new AssertionError("findFirst did not stop the sequential source");
}
```

In both of these examples, `peek` is used strictly as a counter observing how many source elements passed through in a sequential test. Do not use side effects in `peek` as business logic; Streams can optimize pipelines, and parallel execution does not guarantee the order or number of times side effects are observed as in a sequential loop.

## 6. What Are the Limits of Early Termination on Parallel Streams?

When running in parallel, the source may be split into multiple partitions processed concurrently. A later partition may already integrate several elements before an earlier partition returns `false`. Under the Gatherer contract, if an earlier partition short-circuits, outputs and states belonging to data after the stopping point may be discarded during combination.

That leads to two testing rules:

1. Assert the observable output of the pipeline, rather than asserting an assumption that parallel execution invokes the integrator only up to the exact boundary element.
2. Do not place irreversible side effects in the integrator and rely on invocation counts or call order to determine business outcomes.

If the requirement is to halt the source as early as possible at a deterministic ordered boundary, use a sequential Gatherer and a sequential stream. If the requirement is parallel processing, design the combiner so the final result remains correct regardless of partition scheduling; do not rely on short-circuiting to control external effects.

## 7. Testing Checklist for a Custom Gatherer

| Test category | What to verify |
| --- | --- |
| State isolation | Every evaluation or partition gets fresh state; reusing the same Gatherer does not leak state from prior runs |
| Sequential baseline | Sequential results are correct for small, empty, single-element, and boundary datasets |
| Parallel equivalence | Gatherers with combiners produce the same result as sequential on sources with encounter order |
| Combiner | Merge preserves semantics and is associative; for order-dependent results, merges left before right |
| Finisher | Emits final results once or the designed number of times; do not use finisher like `finally` to clean up resources when a pipeline might throw or cancel |
| Integrator stop | Returns `false` at the right moment and integrates no further in sequential evaluation |
| Downstream cancellation | Propagates `false` from `downstream.push` to stop when terminal operations need no more data |
| Reuse | Using the same Gatherer definition across multiple pipelines does not share mutable state |
| Parallel side effects | Does not depend on specific threads, integrator call order, or call counts during parallel short-circuiting |

Tests should compare business-meaningful results. For Gatherers emitting sequences, compare order as well. For order-independent aggregating Gatherers, compare the entire result record. If real concurrency testing is required, use sufficiently large datasets and dedicated concurrency tools/benchmarks; `parallelStream()` does not guarantee every run executes across multiple threads simultaneously.

## 8. Common Design Mistakes

- **Using a shared mutable state:** placing an `ArrayList`, `HashSet`, or counter in a static field and updating it from the integrator. Partitions can access the state concurrently and corrupt results or cause race conditions.
- **Initializer returning the same instance:** `() -> SHARED_STATE` makes pipelines or partitions share one object. Create a new instance inside the supplier, such as `ArrayList::new` or `SummaryState::new`.
- **Semantically broken combiner:** concatenating states in the wrong order, dropping half the data, or performing a non-associative merge. Results may pass sequentially yet fail in parallel.
- **Arbitrarily declaring a Gatherer parallelizable:** `Gatherer.of` requires a valid combiner. If you cannot prove and test the combiner, use `ofSequential`.
- **Ignoring return values:** if downstream rejects more data, the integrator must propagate `false` to terminate properly. Only use `Gatherer.Integrator.ofGreedy` when the integrator always consumes input and never self-short-circuits.
- **Expecting the finisher to always run:** the finisher is the final step when upstream processing finishes normally; external resource cleanup should not rely solely on it if pipelines can be canceled or throw exceptions.
- **Using side effects to infer order:** a parallel stream can call integrators across multiple threads, and execution order is not encounter order. Express results in state and combiners rather than logging or mutating shared variables and relying on log order.

## 9. Versions and References

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | First preview |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Second preview |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | Official API |
| Java 25–27 | Java SE API | Stable API in `java.base` |

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — background and design goals of Stream Gatherers.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — four functions, `of`/`ofSequential` factories, requirements for state, combiner, and short-circuiting.
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — boolean return contract, `of`, and `ofGreedy`.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push` and `isRejecting`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `gather(Gatherer)` and interaction with sequential/parallel pipelines.

When building a Custom Gatherer for modern JDKs, start with a sequential version that produces correct results, then add a combiner only when you have a clear way to merge independent states. Test sequential/parallel results and early-termination paths separately; never infer parallel correctness solely from a passing sequential example.
