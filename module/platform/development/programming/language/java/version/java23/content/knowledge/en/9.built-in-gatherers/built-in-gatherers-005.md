# Grouping with `Gatherers.windowFixed`

## Objectives

After this lesson, you will be able to:

- Explain how `Gatherers.windowFixed` splits a stream into consecutive groups.
- Use the stabilized Gatherers API from JDK 24 without enabling preview.
- Handle the final window when it has fewer elements than the requested size.
- Distinguish fixed windows from sliding windows and from key-based grouping operations.
- Avoid common pitfalls regarding window size, immutability, and memory.

## API Status in Modern Java

`Gatherer` is a type of intermediate operation in the Stream API: it receives elements from an input stream, can maintain state during processing, and emits a result stream. Unlike `map`, which typically transforms each element individually, a gatherer can combine multiple elements into one result or emit multiple results from a group of inputs.

Stream Gatherers were introduced as a preview in JDK 22 via JEP 461 and continued in preview in JDK 23 via JEP 473. JEP 485 finalized the feature in JDK 24. `Gatherer`, `Stream.gather`, and the `Gatherers` class are therefore stable APIs as of JDK 24; applications running on JDK 24 or later do not need `--enable-preview` to use `Gatherers.windowFixed`.

The Java SE 27 documentation continues to publish `Gatherers.windowFixed(int)` and lists the `Gatherers` class as available since JDK 24. When reading older examples targeting JDK 22 or 23, check whether those examples require enabling preview. For modern projects, use the stable API of JDK 24 and later and configure source/release according to the JDK supported by the project.

## What Problem Does `windowFixed` Solve?

`Gatherers.windowFixed(int windowSize)` splits stream elements into fixed-size windows. Each window takes consecutive elements according to the stream's encounter order. Windows do not overlap: once a window receives enough elements, the next window starts at the following element.

For example, splitting eight numbers into windows of at most three elements each:

```java
List<List<Integer>> windows =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(3))
          .toList();

System.out.println(windows);
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

The input stream has type `Stream<Integer>`. After `gather(Gatherers.windowFixed(3))`, the result type is `Stream<List<Integer>>`: each output element is a list containing at most three elements from the input stream.

```mermaid
flowchart LR
    A[1 2 3 4 5 6 7 8] --> B[windowFixed 3]
    B --> C[1 2 3]
    B --> D[4 5 6]
    B --> E[7 8]
```

This is a count-based partitioning, not a time-based interval. `windowFixed(3)` always groups up to three elements per batch, regardless of whether they were produced one millisecond or one hour apart.

## Usage

The API resides in the `java.util.stream` package. Complete example:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows =
            Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                  .gather(Gatherers.windowFixed(3))
                  .toList();

        windows.forEach(System.out::println);
    }
}
```

Run on JDK 24 or later by compiling and running a standard Java application. No preview flags needed:

```bash
javac FixedWindowDemo.java
java FixedWindowDemo
```

`windowFixed` returns a `Gatherer<TR, ?, List<TR>>`. The type parameter `TR` is the input element type and also the element type inside each window. The `?` represents the internal state type managed by the implementation; the application does not need to create or access that state directly.

## Window Splitting Rules

`windowSize` must be greater than or equal to 1. If 0 or a negative number is passed, the method throws `IllegalArgumentException` immediately when creating the gatherer.

| Input Stream | `windowFixed(3)` Produces |
|---|---|
| Empty | No windows |
| `[1, 2]` | `[[1, 2]]` |
| `[1, 2, 3]` | `[[1, 2, 3]]` |
| `[1, 2, 3, 4]` | `[[1, 2, 3], [4]]` |
| `[1, 2, 3, 4, 5, 6]` | `[[1, 2, 3], [4, 5, 6]]` |
| `[1, 2, 3, 4, 5, 6, 7, 8]` | `[[1, 2, 3], [4, 5, 6], [7, 8]]` |

If the stream is empty, no empty window is emitted. If the number of elements is not divisible by `windowSize`, the final window is still emitted with the remaining elements. This is an important behavior to note during batch processing: the last batch can be smaller than the preceding batches.

### Accepting Only Full-Sized Windows

Some systems only accept batches with the full number of records. You can filter out an under-filled final window after grouping:

```java
int batchSize = 3;

List<List<Integer>> completeBatches =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(batchSize))
          .filter(batch -> batch.size() == batchSize)
          .toList();
```

The result is `[[1, 2, 3], [4, 5, 6]]`; the `[7, 8]` window is excluded. Only do this when business logic truly requires dropping the remainder. For general data processing, keeping the final window is usually safer because no records are lost.

## Practical Application: Summing by Batch

`windowFixed` can sit between other intermediate operations. For example, splitting numbers into groups of three and then summing each group:

```java
List<Integer> batchTotals =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(3))
          .map(batch -> batch.stream()
                             .mapToInt(Integer::intValue)
                             .sum())
          .toList();

System.out.println(batchTotals);
```

Output:

```text
[6, 15, 15]
```

The final group `[7, 8]` is still included, so the last total is `15`. The pipeline has three steps: read elements, group into windows, and then transform each window into a sum.

In data-processing applications, a similar pattern applies to batching records before batch writes, sending multiple messages in one request, or processing work groups with a bounded element count. Example of batch-by-batch processing:

```java
List<String> records = List.of("R1", "R2", "R3", "R4", "R5");

records.stream()
       .gather(Gatherers.windowFixed(2))
       .forEachOrdered(batch -> System.out.println("Batch: " + batch));
```

`forEachOrdered` invokes the handler in the encounter order of the batches. In a real application, you can replace `println` with a database write or request-sending call. Each batch has at most the configured number of elements; the last batch may be smaller. For write operations or requests, be sure to define clear error-handling and retry strategies per batch.

## Distinguishing `windowFixed` and `windowSliding`

Both methods are available in `Gatherers`, but they produce different groupings:

| Characteristic | `windowFixed(3)` | `windowSliding(3)` |
|---|---|---|
| Movement | Starts a new group every three elements | Each new group shifts by one element |
| Overlap | No | Yes |
| Example with `[1, 2, 3, 4, 5, 6]` | `[[1, 2, 3], [4, 5, 6]]` | `[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]` |
| Suitable use case | Batches, chunks, consecutive record groups | Computations over consecutive segments sharing elements |

Choose `windowFixed` when each element belongs to only one group. Choose `windowSliding` when an element needs to appear in multiple consecutive windows, such as calculations over sequences of three consecutive values.

## Difference from `Collectors.groupingBy`

`windowFixed` splits by element position in encounter order. `Collectors.groupingBy` groups by a key computed by the application from each element.

For example, if you need to group orders by customer ID, use `groupingBy`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class OrderGrouping {
    record Order(String customerId) {}

    static Map<String, List<Order>> groupByCustomer(List<Order> orders) {
        return orders.stream()
                     .collect(Collectors.groupingBy(Order::customerId));
    }
}
```

If you need consecutive groups of 100 orders to send for batch processing, use `windowFixed(100)`. The two operations solve different problems and are not interchangeable.

## Ordering and Consuming Results

`windowFixed` creates groups according to encounter order. With ordered sources such as `List.stream()` or `Stream.of(...)`, the elements in each window and the order of windows follow that order. If the source does not have a defined order, such as a stream from a collection that does not guarantee encounter order, do not assume the batches will have a stable business order. If a specific order is required, sort by the appropriate criteria before grouping.

Because `gather` is an intermediate operation, the pipeline only actually executes when there is a terminal operation such as `toList()`, `forEachOrdered()`, or `count()`. If `toList()` is used, the outer list holds all windows in memory. For large datasets, you can process each window in a terminal operation instead of collecting all windows into a large list.

If the input is an infinite stream, full-sized windows can still be emitted one by one. However, an incomplete final window is only emitted when the stream ends. An infinite stream never ends and therefore cannot emit a final remainder.

## Immutability of Output Lists and Memory

Each window created by `Gatherers.windowFixed` is an unmodifiable `List`. Operations such as `add`, `remove`, `clear`, or `set` will throw `UnsupportedOperationException`. The API does not guarantee a specific implementation type or serializability for those lists.

If you need to modify the structure of a window, create a mutable copy:

```java
import java.util.ArrayList;
import java.util.List;

public class BatchCopies {
    static List<Integer> mutableCopy(List<Integer> window) {
        List<Integer> mutableBatch = new ArrayList<>(window);
        mutableBatch.add(99);
        return mutableBatch;
    }
}
```

This immutability applies to the list structure; it does not automatically make the objects inside immutable. If a window contains mutable objects, code can still invoke methods that mutate the state of those objects themselves.

The Javadoc also notes that for performance reasons, windows may be allocated contiguously and eagerly. Choosing an excessively large window size, especially with small streams, can significantly increase memory usage while the pipeline is evaluated. Choose `windowSize` based on practical batch limits and measure memory when processing large data.

## Common Pitfalls

- **Assuming every window is full-sized:** the final window may be shorter. Check `batch.size()` if business logic requires the full element count.
- **Passing a size of 0 or a negative number:** `windowFixed` throws `IllegalArgumentException`; validate configuration before building the pipeline.
- **Directly mutating the window list:** these lists are unmodifiable. Create `new ArrayList<>(window)` when a mutable copy is needed.
- **Using it to group by property:** `windowFixed` does not group by key; use `Collectors.groupingBy` for property-based classification.
- **Confusing element count with time:** a window of size 100 means 100 elements, not 100 seconds. Time-window problems require an appropriate time-based processing model.
- **Collecting too many results with `toList()`:** the outer list retains all windows. For large data, consider processing each window directly in a terminal operation.
- **Assuming order from an unordered source:** group order is only meaningful when the source has encounter order or the pipeline enforces an order beforehand.

## Conclusion

`Gatherers.windowFixed` is a stable intermediate operation as of JDK 24, used to split a stream into consecutive non-overlapping groups in encounter order. The size of each group is determined by `windowSize`; an empty stream produces no groups, while the final group may contain fewer elements. Window lists are unmodifiable, and overly large window sizes can consume significant memory. When you need to split data into batches by element count, this is the standard built-in API in the modern Stream API.

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — finalizes Stream Gatherers in JDK 24.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in JDK 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview in JDK 23.
- [Java SE 27 API — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — current API contract for `windowFixed`, including final window, unmodifiable lists, and memory notes.
- [Java SE 27 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — intermediate operation method that applies a Gatherer to a stream.
- [Oracle Java 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — records Stream Gatherers among the JDK 24 library changes.
