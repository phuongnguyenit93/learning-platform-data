# Batching and Sliding Windows with `windowFixed` and `windowSliding`

## 1. Objectives, Scope, and API Status

Given an ordered `Stream<T>`, you sometimes need to process **consecutive groups** rather than isolated elements: batching orders, averaging the three latest sensor readings, or comparing each record to its predecessor. Java 24 provides two built-in *gatherers*:

- **`Gatherers.windowFixed(k)`:** groups into **non-overlapping consecutive batches** of up to `k` elements each.
- **`Gatherers.windowSliding(k)`:** groups into **overlapping windows**, where each new window drops the oldest element and adds the next element.

These are **intermediate operations** in the Stream API, used via `Stream.gather(...)`. They transform a stream of `T` elements into a stream of `List<T>`, allowing you to chain `map`, `filter`, `forEach`, or `toList`.

**Version Status (11/2026):** Stream Gatherers became **official (final) in Java 24** under **JEP 485**, following preview stages in Java 22/23. `Stream.gather`, `Gatherers.windowFixed`, and `Gatherers.windowSliding` are all standard APIs starting in **JDK 24** and remain usable on newer JDKs such as Java 25. **`--enable-preview` is not needed**. Avoid confusing them with *other* Java 24 features still in preview, such as primitive patterns. Module `JAVA_VERSION_JAVA24` also covers the Class-File API, virtual threads, AOT, and post-quantum cryptography; each area has its own version requirements, so verify standardization status per JEP/API.

> **Documentation note:** Some Oracle Java 24 overview guide pages still carry a “preview feature” note from drafts written before JEP 485 was finalized. When discrepancies arise, rely on **JEP 485 final** and the **Java SE 24 API Specification** for `Gatherers`/`Stream.gather`: both windowing methods are stable APIs and require no preview flag.

## 2. Environment Setup and Understanding API Signatures

Ensure the program **compiles and runs on JDK 24 or newer**. With JDK 24:

```bash
java -version
javac -version
```

Common imports:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
```

Conceptual signatures (omitting API annotation syntax):

```java
// Two factory methods in java.util.stream.Gatherers
static <T> Gatherer<T, ?, List<T>> windowFixed(int windowSize);
static <T> Gatherer<T, ?, List<T>> windowSliding(int windowSize);

// Intermediate method on java.util.stream.Stream<T>
<R> Stream<R> gather(Gatherer<? super T, ?, R> gatherer);
```

`Stream.gather(...)` takes a `Gatherer` and returns a **new Stream**. To force evaluation and inspect results, use a terminal operation such as `.toList()`. The `windowSize` parameter of **both factories** must be **greater than or equal to 1**; `windowFixed(0)`, `windowSliding(0)`, or negative sizes throw `IllegalArgumentException`.

**Distinction:** `Gatherers.windowFixed(3)` creates **groups by element count and traversal order**, not by key value (`Collectors.groupingBy`) or time span (`Duration`). To group orders by customer, a separate key-grouping step is required.

## 3. `windowFixed(k)`: Grouping into Non-Overlapping Batches

For example, with 8 elements and a group size of 3:

```text
Input:  [1, 2, 3, 4, 5, 6, 7, 8]
          └─────┘  └─────┘  └──┘
Fixed: [1, 2, 3] [4, 5, 6] [7, 8]
```

Each element belongs to **exactly one window**; full batches contain `k` elements and **the final batch may be shorter**. On an empty stream, the result is an empty stream of windows (no batches).

**Java 24 code:**

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindows {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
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

**Why is `[7, 8]` present?** `windowFixed` **does not silently discard the remainder**. When the source ends, it emits the incomplete trailing batch. If business rules require processing only full batches of exact size `k`, filter by size **after the gather step**:

```java
var fullBatches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .filter(batch -> batch.size() == 3)
        .toList();

System.out.println(fullBatches); // [[1, 2, 3], [4, 5, 6]]
```

Dropping the final batch can cause **data loss**. When processing orders, sending notifications, or writing to a database, you typically want to process the final batch as well rather than silently discarding it.

## 4. `windowSliding(k)`: Element-by-Element Overlapping Sliding Windows

Unlike `windowFixed`, a sliding window advances by **one element at a time**:

```text
Input:    [1, 2, 3, 4, 5]
            └─────┘            [1, 2, 3]
               └─────┘         [2, 3, 4]
                  └─────┘      [3, 4, 5]
```

Example:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindows {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowSliding(3))
                .toList();

        System.out.println(windows);
    }
}
```

Output:

```text
[[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

**Mechanism:**

1. The gatherer collects elements until `k` elements are available to emit the first full window.
2. Each subsequent element shifts the window by one step: dropping the oldest element and appending the new element.
3. Once at least one full `k`-element window has been emitted, reaching the end of the source **does not emit trailing short windows** such as `[4, 5]` or `[5]`.
4. **Important exception:** if the entire source is **non-empty yet shorter than `k`**, it emits **exactly one window containing all elements of the source**. It does not emit a window for every prefix.

Special example:

```java
System.out.println(
    Stream.of(1, 2)
          .gather(Gatherers.windowSliding(3))
          .toList()
); // [[1, 2]]

System.out.println(
    Stream.<Integer>empty()
          .gather(Gatherers.windowSliding(3))
          .toList()
); // []
```

The rule “source shorter than window size → one short window” is explicitly specified in the **Java 24 API Specification**. Many sliding-window diagrams only illustrate full windows, making this edge case easy to overlook.

## 5. Comparing the Two Gatherers and Edge Cases

Assume input elements in order are `[1, 2, 3, 4, 5]` except where explicitly stated otherwise.

| Source | `k` | `windowFixed(k)` | `windowSliding(k)` |
| --- | ---: | --- | --- |
| `[1, 2, 3, 4, 5]` | 3 | `[[1, 2, 3], [4, 5]]` | `[[1, 2, 3], [2, 3, 4], [3, 4, 5]]` |
| `[1, 2, 3, 4, 5]` | 2 | `[[1, 2], [3, 4], [5]]` | `[[1, 2], [2, 3], [3, 4], [4, 5]]` |
| `[1, 2, 3, 4, 5]` | 1 | `[[1], [2], [3], [4], [5]]` | `[[1], [2], [3], [4], [5]]` |
| `[1, 2, 3, 4, 5]` | 5 | `[[1, 2, 3, 4, 5]]` | `[[1, 2, 3, 4, 5]]` |
| `[1, 2]` | 3 | `[[1, 2]]` | `[[1, 2]]` |
| `[]` | 3 | `[]` | `[]` |
| Any | 0 or negative | `IllegalArgumentException` | `IllegalArgumentException` |

### Window Count Formulas for Finite Inputs

Let `n` be the number of source elements and `k >= 1`:

- **Fixed:** if `n = 0`, there are 0 windows; if `n > 0`, there are **`ceil(n / k)`** windows, including a possibly partial trailing batch.
- **Sliding:** if `n = 0`, there are 0 windows; if `0 < n < k`, there is **1 window**; if `n >= k`, there are **`n - k + 1` windows**.
- If you want **only windows with exactly `k` elements**, add `.filter(w -> w.size() == k)` after `gather(...)`.

| Characteristic | `windowFixed` | `windowSliding` |
| --- | --- | --- |
| Do windows overlap? | No | Yes, except `k = 1` |
| Step size | `k` elements at a time | 1 element at a time |
| How many windows contain a given source element? | Exactly 1 | May appear in multiple windows |
| When `n >= k` with trailing remainder | Still emits final short window | Does not emit short tails after full windows |
| When `0 < n < k` | One short window | One short window |
| Used for | Batch processing, count-based pagination | Moving averages, trends, neighbor comparison |

## 6. Application 1 – Splitting Orders into Batches

For example, a system dispatches order IDs in groups of up to three:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class OrderBatches {
    public static void main(String[] args) {
        List<String> orders = List.of(
                "ORD-101", "ORD-102", "ORD-103", "ORD-104", "ORD-105");

        orders.stream()
                .gather(Gatherers.windowFixed(3))
                .forEach(batch -> System.out.println("Processing batch: " + batch));
    }
}
```

Output:

```text
Processing batch: [ORD-101, ORD-102, ORD-103]
Processing batch: [ORD-104, ORD-105]
```

In a real application, replace `println` with a batch-processing function. If an external API expects a **modifiable** list, make a copy with `new ArrayList<>(batch)`, because the `List` emitted by the gatherer **disallows adding, removing, or modifying elements**.

**Scope of the example:** these groups split by **element count**, without guaranteeing byte limits, time windows, same customer, or same transaction. When sending batch requests, you also need per-batch error handling, retries, and awareness of the target system's size limits.

## 7. Application 2 – Moving Average of the Three Most Recent Values

With consecutive measurements `[10, 20, 30, 40, 50]` and a three-element window:

- Window 1: `[10, 20, 30]` → average 20.
- Window 2: `[20, 30, 40]` → average 30.
- Window 3: `[30, 40, 50]` → average 40.

Java 24 code:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class MovingAverage {
    public static void main(String[] args) {
        List<Integer> temperatures = List.of(10, 20, 30, 40, 50);
        int windowSize = 3;

        List<Double> averages = temperatures.stream()
                .gather(Gatherers.windowSliding(windowSize))
                .filter(window -> window.size() == windowSize)
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages); // [20.0, 30.0, 40.0]
    }
}
```

Here `filter(window -> window.size() == windowSize)` prevents treating a **source shorter than three elements** as a full window. When the source has at least three elements, every window emitted by `windowSliding(3)` already has three elements, so the filter drops nothing.

**Complexity note:** computing the average by re-iterating each entire window is readable, but on large datasets it repeatedly sums the same elements across overlapping windows. If throughput requirements are very high and `k` is large, consider a **rolling sum** algorithm maintaining the sum as elements enter/leave, or write a custom gatherer. With floating-point numbers, a rolling sum also requires evaluating accumulated rounding error and precision policies.

### Comparing Two Consecutive Elements

With window size `k = 2`, you can detect changes between adjacent samples:

```java
List<Double> differences = List.of(20.0, 21.5, 19.0, 23.0)
        .stream()
        .gather(Gatherers.windowSliding(2))
        .filter(pair -> pair.size() == 2)
        .map(pair -> pair.get(1) - pair.get(0))
        .toList();

System.out.println(differences); // [1.5, -2.5, 4.0]
```

If there is only one sample, `windowSliding(2)` returns one short window; the filter in this example drops it because two samples are needed to compute a difference.

## 8. Windowing Is an Intermediate Operation: Continuing the Pipeline

`gather` is **not a terminal operation**. You can attach downstream transformations:

```java
var totals = List.of(2, 4, 6, 8, 10)
        .stream()
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream()
                .mapToInt(Integer::intValue)
                .sum())
        .toList();

System.out.println(totals); // [6, 14, 10]
```

The final `[10]` window still has its sum computed as 10. If you want to **drop incomplete trailing batches**, place `filter` before `map`.

### Be Careful Not to Reuse Streams

A `Stream` can only be used for **one chain of operations / terminal operation**. Do not hold a stream variable, call `toList()` after fixed windowing, and reuse that same stream for sliding windowing:

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

var fixed = values.stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

var sliding = values.stream() // create a new stream
        .gather(Gatherers.windowSliding(3))
        .toList();
```

### With `IntStream`: Convert to `Stream<Integer>` When Gathering

`gather` is a method on **`Stream<T>`**, not `IntStream`, `LongStream`, or `DoubleStream`. Example with `IntStream`:

```java
import java.util.stream.IntStream;
import java.util.stream.Gatherers;

var windows = IntStream.rangeClosed(1, 5)
        .boxed() // IntStream -> Stream<Integer>
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
// [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

`boxed()` boxes primitive values into wrapper objects. This cost should be weighed when processing massive numeric datasets; compare with array/loop-based algorithms or specialized primitive libraries if performance is the primary requirement.

## 9. Behaviors to Keep in Mind in Production

### 9.1. Input Order Determines Window Contents

Both factories build groups according to the source's **encounter order**. With ordered sources such as `List.stream()`, results follow list order. If data comes from a `HashSet`, calls `unordered()`, or has nondeterministic ordering, **do not rely on a fixed sequence of windows**. For time-series analysis, ensure the source is sorted by timestamp before gathering; **`windowSliding(k)` does not auto-sort, does not detect time intervals, and is not a time-based sliding window**.

### 9.2. Window Lists Are Unmodifiable

Per the Java 24 API Specification, **every created window `List` is unmodifiable**:

```java
var windows = Stream.of("A", "B", "C")
        .gather(Gatherers.windowFixed(2))
        .toList();

// windows.get(0) contains ["A", "B"]
// windows.get(0).add("D"); // throws UnsupportedOperationException

var mutableCopy = new java.util.ArrayList<>(windows.get(0));
mutableCopy.add("D"); // valid: ["A", "B", "D"]
```

This applies only to **structural mutability of the list**, not immutability of elements inside it. The API also **makes no promises** about the concrete list implementation type or serializability of returned lists.

### 9.3. Memory and Output Element Count

- Both gatherers retain enough state to construct windows; large window sizes can consume substantial memory.
- **The Javadoc warns** that windows may be allocated **eagerly and contiguously**. A very large `windowSize` even on a short stream can consume excessive memory while the pipeline runs.
- `windowFixed(k)` places each element into one group. With `n` elements, the total number of element slots across result lists (if all are retained) is `n`.
- `windowSliding(k)` produces **overlapping** windows. With `n >= k`, retaining all windows holds `k * (n - k + 1)` element references; calling `.toList()` on all windows can therefore consume significantly more memory.
- When possible, **process each window directly in the pipeline** (`map` then `forEach` or an appropriate collector) instead of always retaining `List<List<T>>`. Using `map` to compute sums or averages also shrinks the final output.

For instance, a source of 1,000,000 elements with `k = 100` creates **999,901 full sliding windows**, totaling nearly 100 million element slots if all lists are materialized. That is why you should not default to collecting all windows with `toList()` in production.

### 9.4. Parallel Streams Are Not Automatically Faster

Windows depend on ordering and multi-element state. Using `parallelStream()`/`parallel()` **does not guarantee** faster windowing; parallel gatherer execution also depends on the implementation's ability to combine state. Prefer **ordered** sources and benchmark on real data before optimizing. Do not replace `forEach` with `forEachOrdered` simply to “fix” input order that was already lost before the gather step.

### 9.5. Not a Key-Grouping Operation

`windowFixed(3)` on orders `A, B, A, A, B` splits by **three consecutive positions**; it does not group all `A`s together. If the requirement is `Map<Customer, List<Order>>`, use `Collectors.groupingBy` and then (if needed) apply `windowFixed` **separately to each key's list**. Clarify the ordering within each group before applying sliding windows.

## 10. Complete Verification Program on JDK 24

Create **`WindowDemo.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowDemo {
    public static void main(String[] args) {
        List<Integer> input = List.of(1, 2, 3, 4, 5);

        var fixed = input.stream()
                .gather(Gatherers.windowFixed(3))
                .toList();
        var sliding = input.stream()
                .gather(Gatherers.windowSliding(3))
                .toList();
        var tooShort = Stream.of(1, 2)
                .gather(Gatherers.windowSliding(3))
                .toList();
        var empty = Stream.<Integer>empty()
                .gather(Gatherers.windowSliding(3))
                .toList();
        var singletons = input.stream()
                .gather(Gatherers.windowFixed(1))
                .toList();

        var averages = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println("fixed = " + fixed);
        System.out.println("sliding = " + sliding);
        System.out.println("short sliding = " + tooShort);
        System.out.println("empty = " + empty);
        System.out.println("singletons = " + singletons);
        System.out.println("averages = " + averages);
    }
}
```

Compile and run (on JDK 24):

```bash
javac --release 24 WindowDemo.java
java WindowDemo
```

Expected output:

```text
fixed = [[1, 2, 3], [4, 5]]
sliding = [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
short sliding = [[1, 2]]
empty = []
singletons = [[1], [2], [3], [4], [5]]
averages = [20.0, 30.0, 40.0]
```

In source-file mode you can run `java WindowDemo.java` on JDK 24. Do not add `--enable-preview` for this example because these APIs are **already standardized**. Although `--release 24` sets the target API and class version, the compiler used must support `release 24`, and the JVM running the program must also be JDK 24 or a newer compatible version.

## 11. Common Errors and How to Handle Them

| Symptom | Common Cause | Solution |
| --- | --- | --- |
| `cannot find symbol: Gatherers` or missing `Stream.gather` | Compiler/API belongs to JDK 23 or earlier; or build sets `--release` below 24 | Use a JDK supporting Java 24, set release accordingly, check Project SDK / Gradle toolchain / Maven compiler. |
| `cannot find symbol: gather(...)` on `IntStream` | `IntStream` has no `gather` method | Use `.boxed()` to obtain `Stream<Integer>`, then call `gather(...)`. |
| `IllegalArgumentException` when creating gatherer | `windowSize <= 0` | Validate parameters and reject invalid values before calling. |
| `windowFixed` produces a short last group | This is the API contract, not a bug | Process the trailing batch or filter `size == k` if intentionally dropping incomplete batches. |
| `windowSliding` does not emit trailing `[4,5]`, `[5]` | Once full windows occur, it emits only full-sized windows | Design for true sliding semantics; if all prefixes/tails are needed, use a different mechanism. |
| `windowSliding(3)` on two elements still returns one group | API contract for non-empty sources shorter than `k` | Filter `window.size() == k` if only full groups are allowed. |
| `UnsupportedOperationException` on `window.add(...)` | Windows are unmodifiable `List`s | Create `new ArrayList<>(window)` if modification is needed. |
| Unstable results across runs | Source lacks deterministic encounter order | Sort data before gathering; avoid `unordered()` when order matters. |
| Rapid memory growth when calling `.toList()` on all sliding windows | Many overlapping windows, far larger than source size | Process/summarize each window inline, limit `k`, avoid materializing all windows unnecessarily. |
| IDE/tutorial suggests `--enable-preview` on JDK 24 | Misconfigured IDE/compiler or outdated preview docs | Check JDK/release; verify JEP 485 final and Java 24 Javadoc, remove unneeded preview flag. |

## 12. Self-Check Exercises

1. Given `[2, 4, 6, 8, 10, 12, 14]` and `k = 3`, predict all windows from `windowFixed` and `windowSliding`. Answer: fixed gives `[[2, 4, 6], [8, 10, 12], [14]]`; sliding gives `[[2, 4, 6], [4, 6, 8], [6, 8, 10], [8, 10, 12], [10, 12, 14]]`.
2. Given source `[7, 8]`, how many windows does `windowSliding(4)` produce? **One**, `[7, 8]`. How do you accept only four-element windows? Add `filter(window -> window.size() == 4)`, producing `[]`.
3. Why is `windowFixed(2)` usually better suited than `windowSliding(2)` when splitting an order list for batched API calls? Because fixed **does not process the same element repeatedly across multiple batches**, whereas sliding intentionally creates overlapping groups.
4. Why can `windowSliding(1000).toList()` be much more expensive than `windowFixed(1000).toList()` on millions of elements? Because each element can appear in many sliding windows; total result size scales by `k`.
5. Does Java 24 require `--enable-preview` to use `Gatherers.windowFixed/windowSliding`? **No**; JEP 485 was finalized in Java 24.

## Applicable Official Documentation

- [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): specification standardized in Java 24.
- [Oracle Java SE 24 — `Gatherers` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): contracts for `windowFixed`, `windowSliding`, short/empty sources, unmodifiable lists, and invalid sizes.
- [Oracle Java SE 24 — `Stream.gather` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): transforming a Stream into a resulting Stream and chaining operations.
- [Oracle Java SE 25 — `Gatherers` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): reference for checking the API after upgrading to a newer LTS JDK.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): confirms Stream Gatherers as a new feature of JDK 24.
