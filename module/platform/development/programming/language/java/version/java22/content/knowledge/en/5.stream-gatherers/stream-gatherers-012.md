# Migrating Java 22 Preview Examples to the Official Gatherers API on Newer JDKs

Stream Gatherers extends the Stream API with developer-defined intermediate operations. A Gatherer can hold state across elements, aggregate multiple elements into one result, emit multiple outputs per input, stop processing early, or coordinate parallel execution. It is the right tool when `map`, `filter`, `flatMap`, and built-in Stream operations cannot express a required stateful processing step.

This feature appeared as a preview in JDK 22 via JEP 461, received a second preview in JDK 23 via JEP 473, and became an official API in JDK 24 via JEP 485. Starting in JDK 24, `Gatherer`, `Gatherers`, and `Stream.gather` are standard APIs; code using only Gatherers does not require enabling preview features. The examples in this lesson use the stable API introduced in JDK 24 and remain applicable on newer JDKs.

## 1. Identifying What Needs to Be Migrated When Upgrading

| Version | Stream Gatherers Status | Notes |
| --- | --- | --- |
| JDK 22 — JEP 461 | First preview | Compiling and running code using Gatherers requires enabling JDK 22 preview features. |
| JDK 23 — JEP 473 | Second preview | The API remained unchanged from the JDK 22 preview. |
| JDK 24 — JEP 485 | Official | The API can be used without enabling preview features. |
| JDK 25 and later | Standard API | Used directly in modern Java applications and libraries. |

For source code that only uses Stream Gatherers, the most important change when moving to JDK 24+ is the compilation and runtime configuration. Key API types such as `Gatherer`, `Gatherers`, `Gatherer.Integrator`, and `Stream.gather` remain the programming model to use. However, recompile from source on the newer JDK; class files generated for one JDK version's preview are not portable artifacts that can be carried to another version and run like normal class files.

Example configuration for JDK 22 preview code:

```bash
# Compile JDK 22 preview code
javac --release 22 --enable-preview StreamExample.java

# Run on JDK 22 with preview enabled
java --enable-preview StreamExample
```

After switching to the official API on JDK 24 or later:

```bash
# Compile with JDK 24 or later, no --enable-preview needed
javac --release 24 StreamExample.java

# Run as a normal Java application
java StreamExample
```

If a project still uses other preview features, `--enable-preview` can only be removed once those features have also moved to official APIs or been removed. When upgrading libraries, check compiler settings, test runners, build plugins, IDEs, and the deployment JVM.

## 2. Keeping Stream.gather Calls and Using Standard Gatherers

A Gatherer is an intermediate operation: it receives elements from upstream, can hold state, and sends results downstream. `Stream.gather(gatherer)` produces a new stream, so you can chain a Gatherer with other Stream operations and conclude with a terminal operation such as `toList()`.

Example grouping elements into fixed windows:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(windows);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
```

`windowFixed(3)` splits elements in encounter order into groups of three. The final group may have fewer than three elements. Returned window lists are unmodifiable; if you need to alter the contents, create a copy such as `new ArrayList<>(window)`.

If each subsequent window must advance by one element, use `windowSliding`:

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

For a stream shorter than the window size, `windowSliding` produces one window containing all available elements. Both `windowFixed` and `windowSliding` require `windowSize` to be greater than or equal to 1.

## 3. Choosing the Right Built-In Gatherer

The JDK provides the `Gatherers` utility class with common transformations. Prefer built-in implementations whenever their semantics already satisfy your requirements:

| API | Behavior | Use Case |
| --- | --- | --- |
| `Gatherers.windowFixed(size)` | Splits the stream into consecutive, non-overlapping windows. | Fixed-size batch data processing. |
| `Gatherers.windowSliding(size)` | Creates sliding windows; each next window drops the oldest element and adds a new element. | Calculations over consecutive data intervals. |
| `Gatherers.scan(initial, scanner)` | Emits each cumulative value after every input. | Running totals, cumulative state, prefix transformations. |
| `Gatherers.fold(initial, folder)` | Accumulates in order and emits the final result. | An order-dependent reduction-like transformation. |
| `Gatherers.mapConcurrent(maxConcurrency, mapper)` | Applies the mapper concurrently using virtual threads, preserving result encounter order. | Independent operations with wait time, such as I/O service calls. |

### Scan: Emitting Cumulative Results After Each Element

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class RunningTotalExample {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(3, 5, 2, 4)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(totals); // [3, 8, 10, 14]
    }
}
```

`scan` differs from `reduce`: it emits each accumulated state rather than returning only one terminal result. The supplier creates the initial value for each Gatherer execution; do not use a single mutable accumulator shared across multiple pipelines.

### Fold: When Only the Final Accumulated Result Is Needed

```java
import java.util.Optional;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FoldExample {
    public static void main(String[] args) {
        Optional<String> result = Stream.of("Java", " ", "Gatherers")
                .gather(Gatherers.fold(StringBuilder::new,
                        StringBuilder::append))
                .map(StringBuilder::toString)
                .findFirst();

        System.out.println(result.orElse("")); // Java Gatherers
    }
}
```

`fold` fits ordered accumulations that lack a suitable combiner. If you only need to collect terminal results using standard reduction rules, consider `reduce` or `collect`; do not use a Gatherer solely to replace a simple terminal operation.

### MapConcurrent: Limiting Concurrent Tasks

```java
import java.util.List;
import java.util.stream.Gatherers;

public class ConcurrentMappingExample {
    public static void main(String[] args) {
        List<String> customerIds = List.of("C-01", "C-02", "C-03");

        List<Customer> customers = customerIds.stream()
                .gather(Gatherers.mapConcurrent(8,
                        ConcurrentMappingExample::loadCustomer))
                .toList();

        System.out.println(customers);
    }

    private static Customer loadCustomer(String id) {
        // Replace with an independent I/O operation, e.g., calling a customer service.
        return new Customer(id);
    }

    record Customer(String id) {}
}
```

`mapConcurrent` runs the mapper using virtual threads within the concurrency cap set by `maxConcurrency` and preserves result ordering according to encounter order. This value must be greater than or equal to 1. The API attempts to cancel running tasks when downstream no longer needs results, but cancellation is best-effort. Therefore, the mapper should still have timeouts and cancellation handling suitable for the called service. This is a useful tool for I/O-waiting work; do not use it by default for all CPU-bound computations.

## 4. Migrating Custom Gatherers to the Stable API

A Gatherer has three type parameters:

- `T`: input element type.
- `A`: intermediate state type, which may be mutable.
- `R`: output element type emitted downstream.

A Gatherer can be described by four functions:

| Function | Role |
| --- | --- |
| `initializer()` | Creates a new state for an execution or a partition. |
| `integrator()` | Receives state, input element, and `Downstream`; updates state and may emit results. |
| `combiner()` | Merges two states when the Gatherer supports parallel execution. |
| `finisher()` | Performs final actions once upstream is exhausted, such as emitting buffered elements. |

If the Gatherer has order-dependent state and no way to merge two states accurately, use `Gatherer.ofSequential`. If you want the Gatherer to be able to execute in parallel, supply a valid combiner with `Gatherer.of`; each partition must have its own state, and the combiner must preserve result semantics according to encounter order.

### Example: Removing Consecutive Duplicate Elements

Stream `distinct()` removes all duplicate elements across the entire stream. A different requirement is removing only elements equal to the immediately preceding element; for example, `A, A, B, A, A` becomes `A, B, A`. This is a stateful transformation that depends on encounter order:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ConsecutiveDistinctExample {
    static <T> Gatherer<T, ?, T> distinctConsecutive() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.ofSequential(
                State::new,
                Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
                    if (!state.hasPrevious
                            || !Objects.equals(state.previous, element)) {
                        state.hasPrevious = true;
                        state.previous = element;
                        return downstream.push(element);
                    }
                    return true;
                })
        );
    }

    public static void main(String[] args) {
        List<String> values = Stream.of("A", "A", "B", "A", "A", "C")
                .gather(distinctConsecutive())
                .toList();

        System.out.println(values); // [A, B, A, C]
    }
}
```

`State` holds the most recent element. The integrator pushes an element downstream only when it differs from the previous element. `ofGreedy` expresses that the integrator does not decide to stop reading input on its own; it only propagates the stop signal when `downstream.push` returns `false`. `ofSequential` is appropriate because the state depends on order and the example supplies no combiner.

### When to Use of, ofSequential, and ofGreedy?

- `Gatherer.of(initializer, integrator, combiner, finisher)`: use when stateful and you have defined how to merge two independent states to support parallel streams.
- `Gatherer.of(integrator)` or overloads with a finisher: use for Gatherers without dedicated state that can execute in parallel.
- `Gatherer.ofSequential(...)`: use when state depends on encounter order or lacks a valid combiner.
- `Gatherer.Integrator.of(...)`: use when the integrator may terminate input processing itself by returning `false`.
- `Gatherer.Integrator.ofGreedy(...)`: use when the integrator keeps consuming input until exhausted unless downstream rejects further elements.

`Downstream.push(value)` returns `true` if downstream is ready for more data and `false` if the pipeline needs no more results. For non-greedy integrators, returning `false` also short-circuits upstream. Do not ignore this return value when the Gatherer's logic needs early termination.

Do not retain references to state or `Downstream` beyond the duration of the method invocation in which the API passes them. Specifically, never expose internal mutable state of a Gatherer externally or share it across threads.

## 5. Composing Multiple Gatherers with andThen

`andThen` connects the output of the preceding Gatherer to the input of the following Gatherer. This enables packaging a chain of intermediate operations into a single reusable Gatherer:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererCompositionExample {
    public static void main(String[] args) {
        Gatherer<Integer, ?, java.util.List<Integer>> windows =
                Gatherers.windowFixed(3);

        Gatherer<java.util.List<Integer>, ?, Integer> windowSizes =
                Gatherer.of((unused, window, downstream) ->
                        downstream.push(window.size()));

        var result = Stream.of(1, 2, 3, 4, 5, 6, 7)
                .gather(windows.andThen(windowSizes))
                .toList();

        System.out.println(result); // [3, 3, 1]
    }
}
```

In this example, the first Gatherer creates fixed windows; the second Gatherer maps each window to its size. `andThen` keeps both steps inside a single intermediate operation. For ordinary pipelines, you can also write two consecutive `gather` calls; `andThen` is useful when you want to name, reuse, or encapsulate logic into one Gatherer.

## 6. Deciding Whether to Write a Custom Gatherer

A Gatherer is a powerful extension point, but not the default choice for every transformation. Decide based on your needs:

| Requirement | API to Consider |
| --- | --- |
| Transform each element independently | `map` |
| Keep or drop elements by condition | `filter` |
| One input produces multiple elements | `flatMap` or `mapMulti` |
| Collect results into a collection or final value | `collect`, `reduce` |
| Need windowing, scan, fold, or concurrent mapping | `Gatherers` |
| Need a custom intermediate operation with state, buffering, multi-emission, or custom short-circuiting | Define a custom `Gatherer` |

When running parallel streams, provide a combiner only if you can merge states from two partitions while preserving semantics. An incorrect combiner can yield results different from a sequential stream. Without a valid merge operation, choose `ofSequential` or run the pipeline sequentially; do not add a fake combiner merely to try exploiting parallel streams.

For large windows, consider memory because implementations may allocate window storage eagerly and contiguously. For `mapConcurrent`, cap concurrency, set timeouts, and understand that canceling running tasks is best-effort. These design decisions matter more than merely renaming preview APIs.

## 7. Practical Migration Workflow

1. **Identify the target version.** Choose JDK 24 or later to use official Gatherers.
2. **Locate preview-dependent code.** Find usages of `Gatherer`, `Gatherers`, `Stream.gather`, and `--enable-preview` configurations.
3. **Verify API signatures.** Check method handles, generic types, integrators, combiners, and finishers of custom Gatherers.
4. **Switch to the official API.** Keep suitable logic, adopt built-in `Gatherers` where available, and remove preview dependencies.
5. **Update build and runtime.** Use the newer JDK, set the corresponding release target, and remove preview flags if the project has no other preview features.
6. **Recompile and verify results.** Do not reuse class files compiled for the JDK 22 preview; test sequential pipelines, parallel pipelines, empty streams, and short-circuiting cases.

Stream Gatherers became a standard API in JDK 24. When migrating a project from JDK 22, the focus is recompiling with the newer JDK, removing preview requirements, and reviewing custom Gatherer semantics—especially state, short-circuiting, and combiners. New applications should use the official API instead of JDK 22 preview settings.

## References

- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in JDK 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview in JDK 23.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — API finalization in JDK 24.
- [Gatherer, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — factory methods, state, integrator, combiner, finisher, and composition.
- [Gatherers, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html) — built-in Gatherers.
- [Stream, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — `Stream.gather(Gatherer)`.
- [Stream Gatherers, Java SE 22 Core Libraries Guide](https://docs.oracle.com/en/java/javase/22/core/stream-gatherers.html) — historical documentation for the JDK 22 preview API.
