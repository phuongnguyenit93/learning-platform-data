# Combining Gatherers with filter, map, limit, and Terminal Operations

`Stream.gather(...)` is an intermediate operation that lets you insert a `Gatherer` into the middle of a pipeline. You can place `filter`, `map`, and `limit` before or after a gatherer, and then conclude the pipeline with a terminal operation such as `toList`, `count`, `reduce`, `findFirst`, or `forEach`.

The key thing to understand is that a gatherer can transform an input stream into an output stream with a different element count: one input element can produce zero, one, or many output elements; a gatherer can also hold state across multiple elements. Consequently, the position of each operation changes the data seen by the next operation. `limit` before a gatherer limits the number of input elements, while `limit` after a gatherer limits the number of elements emitted by the gatherer.

Stream Gatherers appeared in Java 22 as a preview feature, was previewed again in Java 23, and became an official API in Java 24 via JEP 485. The examples in this lesson use the stable API from JDK 24 onward without `--enable-preview`.

## 1. Position of a Gatherer in a Stream Pipeline

A pipeline typically has the form:

```text
Source
  -> filter/map before gatherer
  -> gather(gatherer)
  -> filter/map/limit after gatherer
  -> terminal operation
```

`filter` and `map` remain the familiar intermediate operations. `gather` is also an intermediate operation, but the difference is that a gatherer can group multiple elements, maintain state, emit multiple results, or decide not to emit any result yet.

| Operation | Role When Placed Before Gatherer | Role When Placed After Gatherer |
|---|---|---|
| `filter` | Selects which input elements the gatherer will receive. | Filters the elements emitted by the gatherer. |
| `map` | Transforms each element before the gatherer processes it. | Transforms each output result produced by the gatherer. |
| `limit(n)` | Caps at most `n` source elements entering the gatherer. | Caps at most `n` results taken from the gatherer. |
| Terminal operation | Not an intermediate pipeline step. | Terminates the pipeline, consumes final results, and triggers processing. |

Do not treat the positions before and after a gatherer as equivalent. If the gatherer produces windows, running totals, or groups of elements, downstream operations work on those windows, totals, or groups rather than directly on the individual source elements.

## 2. Combining `filter` and `map` Before a Gatherer

The following example filters out negative numbers, doubles the remaining values, and groups them into fixed windows of two elements:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherBeforeAfterDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, -1, 2, 3, 4, 5)
            .filter(number -> number > 0)
            .map(number -> number * 2)
            .gather(Gatherers.windowFixed(2))
            .toList();

        System.out.println(windows);
        // [[2, 4], [6, 8], [10]]
    }
}
```

Processing sequence:

1. The source emits `1, -1, 2, 3, 4, 5`.
2. `filter` drops `-1`, leaving `1, 2, 3, 4, 5`.
3. `map` doubles them, producing `2, 4, 6, 8, 10`.
4. `windowFixed(2)` groups elements into non-overlapping windows. The final window may have fewer than two elements if the remaining source lacks enough items for a full window.
5. `toList()` collects the windows emitted by the gatherer.

Here, the gatherer receives filtered and transformed data. Moving `filter` or `map` after `gather` would make them operate on each window list instead of each integer.

## 3. Combining `filter` and `map` After a Gatherer

You can continue processing the results produced by a gatherer. For example, keeping only full windows, summing each window, and collecting the first two sums:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FilterAfterGathererDemo {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(1, -1, 2, 3, 4, 5)
            .filter(number -> number > 0)
            .map(number -> number * 2)
            .gather(Gatherers.windowFixed(2))
            .filter(window -> window.size() == 2)
            .map(window -> window.get(0) + window.get(1))
            .limit(2)
            .toList();

        System.out.println(totals); // [6, 14]
    }
}
```

After the gatherer, the pipeline's element type changes from `Integer` to `List<Integer>`. Therefore, the lambda in `filter` receives a list, and the lambda in `map` sums the elements of that list.

The result `[6, 14]` is produced as follows:

| Window | `filter(window -> window.size() == 2)` | `map` Sum Calculation |
|---|---|---:|
| `[2, 4]` | Kept | `6` |
| `[6, 8]` | Kept | `14` |
| `[10]` | Dropped because it has fewer than two elements | Not executed |

This is a common composition pattern: use operations before the gatherer to normalize input data; use the gatherer to group or produce stateful results; then use operations after the gatherer to filter and transform those results.

## 4. `limit` Placement Changes the Meaning

`limit` always restricts the number of elements in the pipeline at the point where it appears. With a gatherer that can combine multiple input elements into one output, placing `limit` in the two positions has different meanings.

### Limiting Input Before the Gatherer

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class LimitBeforeGathererDemo {
    public static void main(String[] args) {
        List<List<Integer>> firstFive = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
            .limit(5)
            .gather(Gatherers.windowFixed(2))
            .toList();

        System.out.println(firstFive); // [[1, 2], [3, 4], [5]]
    }
}
```

`limit(5)` feeds at most five source elements into the gatherer. Thus, `windowFixed(2)` produces two full windows and one trailing window containing a single element.

### Limiting Results After the Gatherer

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class LimitAfterGathererDemo {
    public static void main(String[] args) {
        List<List<Integer>> firstTwoWindows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
            .gather(Gatherers.windowFixed(2))
            .limit(2)
            .toList();

        System.out.println(firstTwoWindows); // [[1, 2], [3, 4]]
    }
}
```

Here, `limit(2)` caps the output to two windows. In this sequential pipeline, once downstream has received two windows, it can request stopping processing and avoid consuming the remaining source elements.

### When Combined with filter After the Gatherer

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FilterThenLimitDemo {
    public static void main(String[] args) {
        List<List<Integer>> fullWindows = Stream.of(1, 2, 3, 4, 5, 6, 7)
            .gather(Gatherers.windowFixed(2))
            .filter(window -> window.size() == 2)
            .limit(2)
            .toList();

        System.out.println(fullWindows); // [[1, 2], [3, 4]]
    }
}
```

`limit(2)` at the end requests two windows **that passed the filter**. If a window is discarded, the pipeline may need to read more source data to find the next window meeting the condition. Thus, the number of source elements consumed is not necessarily equal to `2` or `2 × windowSize` in every pipeline.

Use `limit` before the gatherer when the business requirement specifies the number of input elements to process. Use `limit` after the gatherer when the requirement specifies the number of produced results. If a gatherer must read multiple elements to produce a single result, it may have to consume many source elements before downstream receives the requested number of results.

## 5. Combining with a Cumulative Gatherer Using `scan`

`Gatherers.scan` maintains cumulative state and emits a result after every input element. Operations after the gatherer therefore work on the sequence of cumulative values rather than the original values.

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ScanPipelineDemo {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(5, -2, 4, 1)
            .filter(number -> number > 0)
            .gather(Gatherers.scan(() -> 0, Integer::sum))
            .filter(total -> total >= 8)
            .map(total -> "Current total: " + total)
            .limit(2)
            .toList();

        System.out.println(totals);
        // [Current total: 9, Current total: 10]
    }
}
```

The pipeline operates as follows:

1. `filter` removes `-2`, so the gatherer receives `5, 4, 1`.
2. `scan` starts at `0`, adds each element, and emits `5, 9, 10`.
3. The downstream `filter` keeps only totals of `8` or greater, leaving `9, 10`.
4. `map` converts each total into a string.
5. `limit(2)` caps the output at two strings; `toList()` collects them.

If `filter(total -> total >= 8)` were placed before the gatherer, the lambda would receive individual source numbers rather than cumulative totals. Placing operations on the right side accurately expresses the meaning of the data being processed.

## 6. Combining a Gatherer with Terminal Operations

A gatherer does not terminate a stream. It transforms data within the pipeline; a terminal operation triggers processing and consumes the final results.

| Terminal Operation | Effect After a Gatherer |
|---|---|
| `toList()` | Collects all elements emitted by the gatherer and operations following it. |
| `collect(collector)` | Collects outputs using a `Collector`, such as gathering into a set or map. |
| `count()` | Counts the output elements after the gatherer, not the original source element count. |
| `reduce(...)` | Folds output elements into a single aggregated value. |
| `findFirst()` | Finds the first output element in encounter order if the stream is ordered. |
| `anyMatch(...)`, `allMatch(...)`, `noneMatch(...)` | Tests a condition on output elements; can short-circuit once the result is determined. |
| `forEach(...)` | Performs an action for each output element. On parallel streams, execution order is not guaranteed. |

For example, counting the number of full windows instead of counting source elements:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class CountGatheredResultsDemo {
    public static void main(String[] args) {
        long fullWindowCount = Stream.of(1, 2, 3, 4, 5)
            .gather(Gatherers.windowFixed(2))
            .filter(window -> window.size() == 2)
            .count();

        System.out.println(fullWindowCount); // 2
    }
}
```

The source has five numbers, yet the gatherer produces three windows (`[1, 2]`, `[3, 4]`, `[5]`). The filter drops the incomplete trailing window, so the `count()` terminal operation returns `2`.

Example using `reduce` to sum the window totals:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ReduceGatheredResultsDemo {
    public static void main(String[] args) {
        int sumOfWindowTotals = Stream.of(1, 2, 3, 4, 5, 6)
            .gather(Gatherers.windowFixed(2))
            .filter(window -> window.size() == 2)
            .map(window -> window.get(0) + window.get(1))
            .reduce(0, Integer::sum);

        System.out.println(sumOfWindowTotals); // 21
    }
}
```

The full windows yield sums `3`, `7`, `11`; `reduce` adds those three results to produce `21`.

## 7. Short-Circuiting and Processing Limits

Operations such as `limit`, `findFirst`, `anyMatch`, and `noneMatch` can terminate early. When downstream needs no further results, the stop signal can propagate backward through the pipeline so the gatherer and source stop processing.

However, how early stopping behaves depends on how the gatherer emits results:

- A gatherer that emits a result after each element can satisfy `findFirst` or `limit` early.
- A gatherer that groups multiple elements before emitting one result must read enough data before downstream receives an output.
- A gatherer that emits only upon completion (such as a fold-style gatherer) may have to consume the entire input before `findFirst` receives a result.
- A gatherer may emit multiple results from one input element; downstream can stop mid-emission when no more results are needed.

Therefore, do not assume `limit(1)` always means reading only one source element. It only requests at most one element at the pipeline point where `limit` is placed; a preceding gatherer may require multiple inputs to produce that element.

Avoid putting critical side effects inside lambdas of `map`, `filter`, or a gatherer to count how many elements were read. Streams are lazy, can short-circuit, and some pipelines can be optimized. If you need to observe performance or read volume, use profiling or proper instrumentation instead of relying on side effects in the pipeline.

## 8. Choosing Operation Order by Requirement

| Requirement | Pipeline Arrangement |
|---|---|
| Group only valid elements | `filter(...).gather(...)` |
| Normalize each element before grouping | `map(...).gather(...)` |
| Filter groups/windows after grouping | `gather(...).filter(...)` |
| Convert each group into a simpler result | `gather(...).map(...)` |
| Process at most N source elements | `limit(N).gather(...)` |
| Take at most N results emitted by the gatherer | `gather(...).limit(N)` |
| Count or aggregate generated results | `gather(...).count()` or `gather(...).reduce(...)` |
| Find the first result matching a condition | `gather(...).filter(...).findFirst()` |

Before writing a pipeline, identify the data type at every stage: the source type, the type received by the gatherer, the type emitted by the gatherer, and the type consumed by the terminal operation. Explicitly noting these types helps prevent placing `filter` or `map` on the wrong side of `gather`.

## 9. Notes When Combining with Parallel Streams

Operations before and after a gatherer still obey Stream API rules. If `.parallel()` is used, understand the source characteristics, encounter order, and the gatherer's combiner capability. Some gatherers can run in parallel effectively via a combiner; sequential gatherers or those with order-dependent state can limit parallel benefits.

Do not assume `forEach` preserves encounter order when running in parallel. If ordered action execution is needed, consider `forEachOrdered` or keep the pipeline sequential. Also avoid sharing external mutable state among lambdas without appropriate synchronization.

## 10. Conclusion

`gather` composes with `filter`, `map`, `limit`, and terminal operations by preserving the Stream API's pipeline model while enabling a stateful step that can alter element counts. Remember three rules:

1. Operations before a gatherer process the input data the gatherer receives; operations after a gatherer process the data the gatherer emits.
2. `limit` caps elements at its exact position: before a gatherer it limits inputs, after a gatherer it limits outputs.
3. Terminal operations consume the final results; short-circuiting can stop early, though a gatherer may need multiple source elements before emitting a result.

Stream Gatherers has been an official API since Java 24. When developing with a modern JDK, use `Stream.gather` and `java.util.stream.Gatherers` without enabling preview features; the Java 22/23 preview phases are strictly historical context.

## References

- [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 461 – Stream Gatherers (Java 22 Preview)](https://openjdk.org/jeps/461)
- [JEP 473 – Stream Gatherers (Java 23 Second Preview)](https://openjdk.org/jeps/473)
- [Stream – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Gatherer – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherers – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html)
