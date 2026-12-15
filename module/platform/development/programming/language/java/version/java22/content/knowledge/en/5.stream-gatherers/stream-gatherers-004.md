# Gatherers.windowFixed for Splitting Streams into Non-Overlapping Windows

When processing data in batches, we often need to group consecutive elements of a stream into fixed-size groups. For example, a service ingesting 1,000 records might send batches of 100 records at a time to a storage system. Previously, Java Streams had no built-in intermediate operation dedicated to splitting a stream into such windows.

`Gatherers.windowFixed(int windowSize)` provides that capability. The gatherer receives elements in encounter order, collects up to `windowSize` elements into a `List`, emits the list to the next step, and starts a new window. The windows are **non-overlapping**; if fewer elements than the requested size remain at the end of the stream, the final window is still emitted with the remaining elements.

Stream Gatherers was introduced as a preview feature in Java 22 under JEP 461 and became a stable API in Java 24 under JEP 485. On JDK 24 and later, `Gatherers.windowFixed` is a final API and does not require `--enable-preview`.

## 1. How windowFixed Splits Data

Suppose the input stream contains the numbers 1 through 8 and the window size is 3:

```text
Input:         1  2  3  4  5  6  7  8
                \____/  \____/  \__/
Windows:       [1,2,3] [4,5,6] [7,8]
```

Elements within a window preserve their encounter order. After a window is emitted, the next element starts the following window. Therefore, an element does not appear in multiple windows as it does with a sliding window.

| Characteristic | Behavior of `windowFixed(3)` |
| --- | --- |
| Window size | At most 3 elements |
| Windows | Non-overlapping |
| Element order | Preserves stream encounter order |
| Empty stream | Creates no windows |
| Remainder at end of stream | Creates a smaller final window if elements remain |
| `windowSize` less than 1 | Throws `IllegalArgumentException` |

For example, with 8 elements and size 3, the result has 3 windows: two full windows of 3 elements and one final window of 2 elements.

## 2. First Example with Stream.gather

The following program splits an integer stream into groups of 3 elements:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

public class WindowFixedExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = IntStream.rangeClosed(1, 8)
                .boxed()
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(windows);
    }
}
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

Step-by-step explanation:

1. `IntStream.rangeClosed(1, 8)` creates an integer stream from 1 to 8, inclusive of both endpoints.
2. `boxed()` converts the `IntStream` into a `Stream<Integer>` so `List<Integer>` lists can be created.
3. `gather(Gatherers.windowFixed(3))` groups three consecutive elements into a window.
4. `toList()` is the terminal operation, triggering the pipeline and collecting the windows into a list.

The result type is `List<List<Integer>>`: the outer list holds the windows, and each window is a list of input elements.

## 3. Internal Processing Flow in the Pipeline

`gather(...)` is an intermediate Stream operation. It does not need to process the entire stream at the moment the pipeline is constructed; data traversal happens when a terminal operation such as `toList()`, `forEach()`, or `count()` runs.

For `windowFixed(3)`, the flow can be visualized as follows:

```mermaid
flowchart TD
    A[Receive next element] --> B[Add to current window]
    B --> C{3 elements reached?}
    C -- No --> A
    C -- Yes --> D[Emit List downstream]
    D --> E[Create new window]
    E --> A
    A --> F[Upstream ends]
    F --> G{Elements left in window?}
    G -- Yes --> H[Emit incomplete final window]
    G -- No --> I[Finish gatherer]
    H --> I
```

The gatherer maintains state for the currently open window. The integrator receives each element and updates that state. When the count reaches the target size, the window is pushed downstream. When upstream finishes, the finisher emits the remaining items if the current window is non-empty.

Example with `windowSize = 3`:

| Incoming Element | Accumulated Window | Action |
| --- | --- | --- |
| 1 | `[1]` | Not emitted yet |
| 2 | `[1, 2]` | Not emitted yet |
| 3 | `[1, 2, 3]` | Emit `[1, 2, 3]`, open new window |
| 4 | `[4]` | Not emitted yet |
| 5 | `[4, 5]` | Not emitted yet |
| 6 | `[4, 5, 6]` | Emit `[4, 5, 6]`, open new window |
| 7 | `[7]` | Not emitted yet |
| 8 | `[7, 8]` | Not emitted yet |
| End of data | `[7, 8]` | Finisher emits the final window |

If the number of elements is divisible by `windowSize`, every window is full-sized. If not divisible, only the final window can be shorter.

## 4. Application: Batch Data Processing

A common scenario is splitting a list of orders into batches to call a processing service. The example below groups up to 100 orders into each batch:

```java
import java.util.List;
import java.util.stream.Gatherers;

record Order(long id, long amountInCents) {}

class OrderBatchJob {
    static void processOrders(List<Order> orders) {
        orders.stream()
                .gather(Gatherers.windowFixed(100))
                .forEach(OrderBatchJob::sendBatch);
    }

    private static void sendBatch(List<Order> batch) {
        System.out.println("Sending batch with " + batch.size() + " orders");
        // Call repository or batch-ingestion API here.
    }
}
```

If there are 235 orders, `sendBatch` is called three times with sizes 100, 100, and 35, respectively. There is no need to write index loops manually or manage temporary lists.

In real-world applications, the batch-processing method should have its own strategy for errors, retries, and transactions. `windowFixed` is only responsible for splitting elements into groups; it does not handle transactions, retries, or guarantee that a batch is persisted successfully.

## 5. Combining with Other Intermediate Operations

The position of `gather` in the pipeline determines which elements enter the windows. Intermediate operations placed before `gather` affect the input stream; operations placed after `gather` work on each window list.

### 5.1. Filtering Before Windowing

```java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> windows = List.of(1, 2, 3, 4, 5, 6, 7, 8, 9)
        .stream()
        .filter(number -> number % 2 == 0)
        .gather(Gatherers.windowFixed(2))
        .toList();

System.out.println(windows);
// [[2, 4], [6, 8]]
```

`filter` runs before `gather`, so only even numbers enter the windows. The windows are formed from the sequence `[2, 4, 6, 8]`.

### 5.2. Filtering Windows After Splitting

```java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> windows = List.of(1, 2, 3, 4, 5, 6, 7, 8)
        .stream()
        .gather(Gatherers.windowFixed(3))
        .filter(window -> window.size() == 3)
        .toList();

System.out.println(windows);
// [[1, 2, 3], [4, 5, 6]]
```

Here, `filter` receives each `List<Integer>`. The final window `[7, 8]` is excluded because it has fewer than 3 elements.

### 5.3. Distinguishing limit Before and After gather

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

// Take at most 6 input elements before splitting into windows.
var firstSix = Stream.of(1, 2, 3, 4, 5, 6, 7, 8, 9)
        .limit(6)
        .gather(Gatherers.windowFixed(3))
        .toList();
// [[1, 2, 3], [4, 5, 6]]

// Split into windows first, then take at most 2 windows.
var firstTwoWindows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8, 9)
        .gather(Gatherers.windowFixed(3))
        .limit(2)
        .toList();
// [[1, 2, 3], [4, 5, 6]]
```

The two examples produce the same output for this dataset, but their meanings differ: `limit` before `gather` limits the number of input elements; `limit` after `gather` limits the number of output windows.

## 6. Handling the Final Window and Empty Streams

Two edge cases should be clearly understood when using the API:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

var empty = Stream.<Integer>empty()
        .gather(Gatherers.windowFixed(3))
        .toList();
// []

var shortStream = Stream.of(10, 20)
        .gather(Gatherers.windowFixed(3))
        .toList();
// [[10, 20]]

var exactWindows = Stream.of(10, 20, 30, 40, 50, 60)
        .gather(Gatherers.windowFixed(3))
        .toList();
// [[10, 20, 30], [40, 50, 60]]
```

- An empty stream does not produce an empty inner list; the result is simply an empty list of windows.
- If a stream has fewer elements than the window size, a single window containing all elements is emitted when the stream ends.
- If a stream ends right after a full window, no extra window is created.

For infinite streams, upstream never ends, so no incomplete trailing window is emitted. Only full-sized windows are pushed downstream. You can use `limit` after `gather` to request a finite number of windows.

## 7. Differences Between windowFixed and windowSliding

Both methods create windows in encounter order, but their shifting rules differ.

| Input `[1, 2, 3, 4, 5, 6, 7]`, size 3 | Result |
| --- | --- |
| `Gatherers.windowFixed(3)` | `[[1, 2, 3], [4, 5, 6], [7]]` |
| `Gatherers.windowSliding(3)` | `[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6], [5, 6, 7]]` |

`windowFixed` consumes elements in disjoint batches. `windowSliding` advances the window one element at a time; each subsequent window retains the most recent prior elements and appends the new element. Therefore:

- Choose `windowFixed` when you need non-overlapping batches, such as sending batches of records or processing groups of events.
- Choose `windowSliding` when you need to analyze a continuous range of data, such as computing a moving average or comparing adjacent measurements.

Do not use `windowSliding` as a substitute for fixed batching if the requirement is that each element belongs to only one batch.

## 8. Limitations and Usage Notes

### 8.1. Window Size Must Be Positive

`windowFixed` throws `IllegalArgumentException` if `windowSize` is less than 1. If the size comes from configuration or user input, validate it and report a clear error:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

static <T> Stream<List<T>> fixedWindows(Stream<T> source, int windowSize) {
    if (windowSize < 1) {
        throw new IllegalArgumentException("windowSize must be greater than 0");
    }

    return source.gather(Gatherers.windowFixed(windowSize));
}
```

### 8.2. Returned Windows Are Unmodifiable Lists

Each `List` emitted by `windowFixed` is unmodifiable. Mutating operations such as `add`, `remove`, or `clear` throw `UnsupportedOperationException`.

```java
import java.util.ArrayList;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

var windows = Stream.of(1, 2, 3)
        .gather(Gatherers.windowFixed(2))
        .toList();

// windows.get(0).add(99); // UnsupportedOperationException

var mutableCopy = new ArrayList<>(windows.get(0));
mutableCopy.add(99); // Valid because this is a new ArrayList.
```

If the next processing step only reads data, use the window directly. Create a modifiable copy only when you genuinely need to alter its contents.

### 8.3. Memory Considerations with Large Windows

The API documentation notes that windows may be allocated contiguously and eagerly for performance reasons. Choosing a very large window size can consume substantial memory while the operation is evaluated. In addition, calling `toList()` on the entire pipeline causes the outer list to retain all windows and their elements.

For large data sources, consider processing each window as soon as it is emitted downstream rather than always collecting all results into a `List<List<T>>`. Choose a batch size based on memory limits, target service request limits, and per-batch processing cost.

### 8.4. Ordering and Parallel Processing

`windowFixed` groups elements in encounter order. If business logic depends on order, use a source with a defined encounter order and avoid stripping order with `unordered()` before windowing.

Windowing depends on element boundaries before and after in the stream. The `windowFixed` gatherer does not provide a combiner to merge the states of parallel partitions; hence, the grouping step itself executes sequentially. Calling `parallel()` on the stream does not turn this batching operation into independent groupings that can be merged arbitrarily. If higher throughput is needed, profile the entire pipeline and consider processing the batches in parallel after clearly establishing ordering, independence, and task resource limits.

## 9. When Should You Use Gatherers.windowFixed?

| Requirement | Suitable? | Explanation |
| --- | --- | --- |
| Split a list into batches of at most N elements | Yes | This is the direct purpose of the API |
| Send records to an API in batches | Yes | Each downstream step receives a size-bounded list |
| Group consecutive events into fixed-size chunks | Yes | Preserves encounter order and does not overlap |
| Compute a moving average of the last N measurements | Not suitable | Use `windowSliding(N)` because overlapping windows are required |
| Group elements by a key value such as customer ID | Not suitable | Requires key-based grouping rather than positional splitting |
| Split data into variable-size groups based on a condition | Not suitable | Requires custom grouping logic or a different transformation |

`Gatherers.windowFixed` fits best when the grouping rule is determined by a count of consecutive elements. If the group-ending condition depends on element content, timestamps, or business keys, choose an operation suited to that rule.

## 10. References

- [JEP 461 — Stream Gatherers (Preview in Java 22)](https://openjdk.org/jeps/461)
- [JEP 485 — Stream Gatherers (Final in Java 24)](https://openjdk.org/jeps/485)
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather%28java.util.stream.Gatherer%29)
