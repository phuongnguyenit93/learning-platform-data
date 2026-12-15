# Stream.gather and How to Choose a Gatherer, Collector, or Built-in Intermediate Operation

## 1. Objectives and API Status

After this lesson, you will be able to:

1. Recognize `Stream.gather(Gatherer)` as an **intermediate operation** and distinguish it from `Stream.collect(Collector)`, which is a **terminal operation**.
2. Choose `map`, `filter`, `flatMap`, `mapMulti`, `distinct`, `sorted`, `limit`, `takeWhile`, `reduce`, or `collect` when those operations already satisfy the requirement.
3. Use the five built-in Gatherers: `windowFixed`, `windowSliding`, `scan`, `fold`, `mapConcurrent`.
4. Recognize when to write a custom `Gatherer` to handle multi-element state, emit 0–n outputs, or stop the stream on a custom condition.
5. Evaluate laziness, encounter order, short-circuiting, parallel execution, and memory cost before making a choice.

> **Current Status (11/2026):** Stream Gatherers are a **standard API starting in JDK 24 under JEP 485**, following preview stages in JDK 22 (JEP 461) and JDK 23 (JEP 473). In JDK 24 and later, `Stream.gather`, `Gatherer`, and `Gatherers` **do not require `--enable-preview`**. These APIs continue to appear in JDK 25 and later documentation. Some sections of Oracle JDK 24's *Core Libraries / Stream Gatherers* page still carry preview notes from the earlier period; prioritize **JEP 485, the JDK 24+ API Specification, and release notes** when verifying standardization status. JDK 24 is a non-LTS release past its regular update cycle; for new projects, choose a still-supported JDK and test on the exact deployment version.

This lesson belongs to the **Stream Gatherers** section of module `JAVA_VERSION_JAVA24`. Gatherers extend how Streams process data; they can combine with the standard Class-File API, input from virtual thread tasks, or services using AOT/post-quantum cryptography, but they do **not** implicitly enable those mechanisms. In `Gatherers.mapConcurrent`, virtual threads are genuinely used to support mapper tasks that may wait on I/O.

## 2. Three Groups of Operations in a Stream

A pipeline typically looks like:

```text
Stream<T>
   | intermediate: map / filter / flatMap / distinct / gather ...
   | intermediate: map / limit / sorted / gather ...
   + terminal:    toList / collect / reduce / count / findFirst ...
                -> final result or side effect
```

- **Intermediate operations** transform a `Stream<T>` into another stream. They are typically **lazy**: data processing happens when a terminal operation executes, subject to pipeline optimization and evaluation constraints.
- **Terminal operations** trigger pipeline evaluation and return a final result, such as a `List`, `Map`, `Optional`, number, or `void`.
- A **Gatherer** is an intermediate extension point. It can accept an element and produce 0, 1, or many outputs, retain state across elements, buffer data, emit results when upstream completes, or actively signal to stop accepting further input.

Example:

```java
List<Integer> answer = Stream.of(1, 2, 3, 4)
    .filter(n -> n % 2 == 0)     // built-in intermediate
    .map(n -> n * n)             // built-in intermediate
    .toList();                   // terminal

// [4, 16]
```

For filtering even numbers and squaring them, **no Gatherer is needed**. Code using built-in operations is easier to read, holds less state, and avoids building extra abstractions.

When you need groups of three consecutive values for further processing with `map`, a Gatherer fits better:

```java
List<Integer> groupTotals = Stream.of(1, 2, 3, 4, 5, 6, 7)
    .gather(Gatherers.windowFixed(3)) // Stream<List<Integer>>
    .map(window -> window.stream().mapToInt(Integer::intValue).sum())
    .toList();

// [6, 15, 7]
```

Here, `gather` produces a **stream of windows** so you can continue calling `map`. Achieving the same grouping into `List<List<Integer>>` with a custom collector turns grouping into a terminal step, ending the pipeline before you can build a new stream from that result.

## 3. Decision Table: Which One to Use?

| Real-World Problem | What to Choose | Why |
|---|---|---|
| Transform each element independently (normalize string, convert type, compute formula) | `map` | One input → one output; no cross-element state needed. |
| Drop elements by condition | `filter` | 0 or 1 output per element. |
| One element produces multiple elements, independent of prior elements | `flatMap` or `mapMulti` | Already handles stateless 1→n expansion. |
| **Global** deduplication by `equals` | `distinct` | Built-in with the exact semantics. |
| Keep consecutive elements until a condition or cap count | `takeWhile`, `dropWhile`, `limit` | Standard intermediate operations already provide suitable stopping/skipping behavior. |
| Sort the entire stream | `sorted` | Optimized for sorting; do not build a Gatherer just to sort. |
| Compute a sum, min/max, group by key, partition, or build a `Map` or `List` at the **end of a pipeline** | `reduce` / `collect(Collector)` / `toList` | Terminal operations clearly express the final result; rich set of standard collectors. |
| Split a data stream into **consecutive windows** and process those windows further | `gather(Gatherers.windowFixed/windowSliding)` | Produces an intermediate `Stream<List<T>>` in encounter order. |
| Compute **step-by-step accumulated** values, such as a running total | `gather(Gatherers.scan)` | Emits one result after **each** input element. |
| Order-dependent accumulation emitting **one result at the end** with more operations afterward | `gather(Gatherers.fold)` | A stateful intermediate step; if only a final result is needed, `reduce`/collector is usually clearer. |
| Call multiple independent blocking services with a concurrency limit | `gather(Gatherers.mapConcurrent)` | Coordinates mappers using **virtual threads** and a concurrency cap. |
| Remove **adjacent** duplicate elements, handle custom windowing rules, or stop on custom state | Custom `Gatherer` | Needs to remember prior data or control 0–n emissions by domain rules. |

**Order of selection:** look for a suitable standard operation → if a terminal result is needed, look for a standard `Collector` → if a specialized intermediate transformation is needed, use built-in `Gatherers` → only then write a custom `Gatherer`. Every new Gatherer must be maintained, tested, and evaluated for performance; using a new API brings no benefit if the problem already has a concise operation.

## 4. Five Built-in Gatherers in JDK 24+

Imports:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
```

### 4.1. `windowFixed(n)`: Non-Overlapping Consecutive Batches

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
    .gather(Gatherers.windowFixed(3))
    .toList();

System.out.println(batches);
// [[1, 2, 3], [4, 5, 6], [7]]
```

- Each window contains at most `n` elements.
- The **final window may be shorter** than `n`.
- An empty stream produces no windows.
- `n` must be at least 1, otherwise `IllegalArgumentException` is thrown.
- Each emitted window list is **unmodifiable**; do not call `add` or `set` on it.

Use when processing records in batches of 100, chunking data, or sending small pages downstream. However, if batch processing involves side effects (DB writes, HTTP calls), consider retries, ordering, and idempotency rather than assuming the gatherer coordinates transactions.

### 4.2. `windowSliding(n)`: Sliding Windows over Adjacent Elements

```java
List<List<Integer>> windows = Stream.of(2, 4, 6, 8, 10)
    .gather(Gatherers.windowSliding(3))
    .toList();

System.out.println(windows);
// [[2, 4, 6], [4, 6, 8], [6, 8, 10]]
```

- Each subsequent window drops the first element of the previous window and appends the new element.
- If the total number of elements is less than `n` but non-empty, **only one short window** containing all inputs is emitted.
- If the stream has at least `n` elements, no trailing short windows are emitted.
- Window lists are also **unmodifiable**.

Use for moving averages, anomaly detection over recent events, or comparing adjacent pairs/segments. Memory and copying/retention costs grow with `n`; avoid creating huge windows and calling `toList()` on very large sources.

### 4.3. `scan(initial, scanner)`: Emitting Every Accumulated Value

```java
List<Integer> running = Stream.of(5, 2, 7)
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList();

System.out.println(running);
// [5, 7, 14]
```

`initial` supplies the starting value (here 0); for each element, `scanner` updates the accumulated value and **emits the new value**. `scan` differs from `reduce`: it emits every intermediate total, not just the final total. This operation is order-dependent; if business logic requires exact prefixes by encounter order, use an ordered stream and test with realistic inputs.

### 4.4. `fold(initial, folder)`: Emitting One Accumulated Value at the End

```java
String summary = Stream.of("red", "green", "blue")
    .gather(Gatherers.fold(
        () -> "",
        (acc, color) -> acc.isEmpty() ? color : acc + "/" + color
    ))
    .findFirst()
    .orElse("");

System.out.println(summary);
// red/green/blue
```

`fold` is a Gatherer whose output is an **intermediate** Stream, unlike `reduce` and `collect` which terminate the pipeline. `fold` is typically used when the accumulated result **needs to flow through another intermediate operation**. If you only need one final string, a simpler solution is:

```java
String summary = Stream.of("red", "green", "blue")
    .collect(java.util.stream.Collectors.joining("/"));
```

Do not pick `fold` merely to replace standard `reduce`/collectors. When joining many elements into a string, `Collectors.joining` also avoids creating many intermediate strings from repeated concatenation.

### 4.5. `mapConcurrent(maxConcurrency, mapper)`: Bounding Blocking Mappers

```java
List<String> responses = Stream.of("req-a", "req-b", "req-c")
    .gather(Gatherers.mapConcurrent(2, key -> {
        try {
            // Simulate I/O wait task: in real apps, this is a service call.
            Thread.sleep(30);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", ex);
        }
        return key.toUpperCase(java.util.Locale.ROOT);
    }))
    .toList();

System.out.println(responses);
// [REQ-A, REQ-B, REQ-C]
```

`mapConcurrent` uses **virtual threads** to execute mappers concurrently, accepts `maxConcurrency >= 1`, and **preserves encounter order** on output. If a mapper throws an error, it may be propagated as a `RuntimeException`, and remaining tasks are canceled on a best-effort basis. When downstream wants no more data, cancellation of running tasks is **best effort**, with no guarantee of interrupting every task immediately or rolling back side effects.

Suitable for **independent** blocking HTTP/database/I/O calls where active task count must be bounded. Do not assume it is faster than `map` for short CPU computations; `maxConcurrency` should match service limits, bandwidth, connection pools, rate limits, and request volume. `mapConcurrent` does not replace timeout control, retries, idempotency, or error observability.

## 5. Runnable Example: Choosing the Right Operation for the Same Dataset

Create `GatherChoiceDemo.java`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Gatherers;

public class GatherChoiceDemo {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3, 4, 5, 6, 7, 8);

        // Built-in intermediate operations: filter, 1 -> 1 transform.
        List<Integer> evenSquares = values.stream()
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .toList();

        // Terminal collector: group and return a Map at the end of the pipeline.
        Map<Boolean, List<Integer>> byParity = values.stream()
            .collect(Collectors.partitioningBy(n -> n % 2 == 0));

        // Gatherer: produce intermediate batches that can still be mapped afterward.
        List<List<Integer>> batches = values.stream()
            .gather(Gatherers.windowFixed(3))
            .toList();

        // Gatherer: produce intermediate sliding windows.
        List<List<Integer>> sliding = values.stream()
            .gather(Gatherers.windowSliding(3))
            .toList();

        // Gatherer: need running total after each element.
        List<Integer> running = values.stream()
            .gather(Gatherers.scan(() -> 0, Integer::sum))
            .toList();

        // Pure terminal operation: final sum, no Gatherer needed.
        int total = values.stream()
            .mapToInt(Integer::intValue)
            .sum();

        // Comparison example: fold is intermediate, ending with a terminal operation.
        int folded = values.stream()
            .gather(Gatherers.fold(() -> 0, Integer::sum))
            .findFirst()
            .orElse(0);

        System.out.println("Even squares: " + evenSquares);
        System.out.println("Odd count: " + byParity.get(false).size());
        System.out.println("Fixed: " + batches);
        System.out.println("Sliding count: " + sliding.size());
        System.out.println("Running: " + running);
        System.out.println("Total: " + total);
        System.out.println("Folded: " + folded);
    }
}
```

Run with JDK 24 or a newer Java version that includes Gatherers:

```bash
java --version
javac --version
javac GatherChoiceDemo.java
java GatherChoiceDemo
```

Expected output:

```text
Even squares: [4, 16, 36, 64]
Odd count: 4
Fixed: [[1, 2, 3], [4, 5, 6], [7, 8]]
Sliding count: 6
Running: [1, 3, 6, 10, 15, 21, 28, 36]
Total: 36
Folded: 36
```

There is no `--enable-preview` flag in this example because **Stream Gatherers are already standardized in Java 24**. Note that the `Map` returned by `partitioningBy` should not be relied on for key iteration order; the example only queries the `false` bucket.

## 6. Example Requiring a Custom Gatherer: Collapsing **Consecutive** Duplicates

Suppose status values arrive over time:

```text
OK, OK, WARN, WARN, OK
```

We want:

```text
OK, WARN, OK
```

`Stream.distinct()` is **incorrect**: it deduplicates globally and would drop the final `OK`, whereas the requirement only merges **consecutive** identical values. This problem requires remembering the immediately preceding element — a stateful Gatherer is the right fit.

Create `ConsecutiveDemo.java`:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ConsecutiveDemo {

    private static final class Previous {
        boolean seen;
        String last;
    }

    static Gatherer<String, ?, String> collapseConsecutive() {
        return Gatherer.ofSequential(
            Previous::new,
            (state, current, downstream) -> {
                if (!state.seen || !Objects.equals(state.last, current)) {
                    state.seen = true;
                    state.last = current;
                    return downstream.push(current);
                }
                return !downstream.isRejecting();
            }
        );
    }

    public static void main(String[] args) {
        List<String> compact = Stream
            .of("OK", "OK", "WARN", "WARN", "OK")
            .gather(collapseConsecutive())
            .toList();

        List<String> globalDistinct = Stream
            .of("OK", "OK", "WARN", "WARN", "OK")
            .distinct()
            .toList();

        System.out.println("Adjacent: " + compact);
        System.out.println("Global:   " + globalDistinct);
    }
}
```

Run:

```bash
javac ConsecutiveDemo.java
java ConsecutiveDemo
```

Output:

```text
Adjacent: [OK, WARN, OK]
Global:   [OK, WARN]
```

Key points to note:

- `Previous::new` creates **private state per gather evaluation**. Do not share a global mutable `Previous` across pipelines.
- `integrator` receives `state`, `current`, and `downstream`, updates the state, and decides whether to emit the element.
- `downstream.push(current)` both forwards the element to the next stage and returns a `boolean` indicating whether downstream still accepts more elements. When not emitting an element, `!downstream.isRejecting()` is used to respect stop signals.
- `ofSequential` states explicitly that this gatherer **processes in order**. Adding `.parallel()` does not automatically turn a stateful gatherer lacking a combiner into a safe parallel gatherer.
- The code handles `null` as well if the stream source allows it, thanks to the `seen` flag distinguishing “no element yet” from “previous element was null”.

When you need a domain-specific Gatherer, pick the appropriate `Gatherer.ofSequential(...)` or `Gatherer.of(...)` factory instead of forcing everything into `map` with mutable variables captured outside the stream.

## 7. Four Components of a Gatherer and Parallelism Rules

`Gatherer<T, A, R>` has type parameters:

- `T`: input element type;
- `A`: **internal state** type (often hidden with `?`);
- `R`: output element type.

A Gatherer describes up to **four behaviors**:

| Component | Function |
|---|---|
| `initializer()` | Creates state `A` for an evaluation/partition. |
| `integrator()` | Receives an input element, may mutate state, and calls `downstream.push` zero to many times; returns `boolean` to continue or stop consuming. |
| `combiner()` | Merges partition states when the algorithm **supports** parallel processing. |
| `finisher()` | May emit final output when upstream finishes, such as flushing a remaining partial batch. |

Unneeded behaviors can use default implementations. For instance, `Gatherer.ofSequential(Previous::new, integrator)` suffices for the adjacent-deduplication problem; there is no need to write a hard-to-verify `combiner`.

### Constraints to Verify

**1. Lazy evaluation does not mean zero memory.** `windowFixed`, `windowSliding`, and `sorted` may all need to buffer data. `toList()` retains the entire final result in memory. For very large streams, consider terminal operations that process one item at a time and configure backpressure when data comes from external systems.

**2. `Downstream.push` and short-circuiting.** If it returns `false`, downstream wants no more items; custom integrators must propagate this signal to avoid redundant work. `isRejecting()` is only a *best-effort* hint; gatherer correctness must not rely solely on it.

**3. Parallelism requires a proper combiner.** A Gatherer with `defaultCombiner()` is **only evaluated sequentially**, even when the stream uses `parallel()`. To support parallelism, design a semantically valid state-merging operation and verify partition ordering. Never share an external `ArrayList` or counter across parallel branches. `mapConcurrent` has its own mechanism using virtual threads; it is not synonymous with calling `parallelStream()`.

**4. State must stay within the gatherer lifecycle.** Do not retain references to state or `Gatherer.Downstream` after integrator/finisher returns, and do not pass them arbitrarily to other threads; the API enforces requirements on processing safety and state isolation.

**5. Ordering and side effects.** `windowFixed`, `windowSliding`, `scan`, and `fold` are tied to encounter order; `mapConcurrent` preserves emission order, **but mapper completion order may differ**. Do not rely on them to guarantee ordering of writes to external DBs/services if mappers have side effects.

**6. Compare costs and profile.** For small datasets or simple operations, allocating window lists or coordinating concurrency can cost more than `map/filter/reduce`. Benchmark only after confirming requirements; correctness and maintainability come first.

## 8. Alternatives That Look Similar but Differ in Semantics

### `distinct()` vs. a Gatherer Remembering the Previous Element

```java
Stream.of("a", "a", "b", "a").distinct().toList();
// [a, b]

// Custom gatherer collapseConsecutive (Section 6 example):
// [a, b, a]
```

Distinguish **global duplicates** from **adjacent duplicates**; if the intent is keeping each unique value once, `distinct` is enough.

### `collect(groupingBy)` vs. `windowFixed`

```java
Map<Integer, List<String>> byLength = Stream.of("a", "bb", "c")
    .collect(java.util.stream.Collectors.groupingBy(String::length));
// Groups by KEY: string length.

List<List<String>> windows = Stream.of("a", "bb", "c")
    .gather(Gatherers.windowFixed(2))
    .toList();
// [[a, bb], [c]]; splits into CONSECUTIVE SEGMENTS.
```

`groupingBy` produces a `Map` by key, potentially grouping elements that are far apart. `windowFixed` segments **by position in stream order**, without needing a grouping key.

### `mapMulti` vs. a Custom Gatherer

```java
List<Integer> duplicated = Stream.of(2, 3)
    .<Integer>mapMulti((n, out) -> {
        out.accept(n);
        out.accept(n * 10);
    })
    .toList();

// [2, 20, 3, 30]
```

If emitting multiple elements depends solely on the **current element**, use `mapMulti`/`flatMap` instead of writing a `Gatherer`. You only need a Gatherer when transformation also depends on **previous/subsequent elements**, custom stopping conditions, or emitting results when upstream ends.

### `scan` vs. `reduce`

```java
List<Integer> prefixes = Stream.of(2, 3, 4)
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList(); // [2, 5, 9]

int finalSum = Stream.of(2, 3, 4)
    .mapToInt(Integer::intValue)
    .sum(); // 9
```

If only `9` is needed, prefer the final sum. If **2 → 5 → 9** is needed to detect threshold crossings or plot time-series data, `scan` fits.

## 9. Troubleshooting and Common Limitations

| Symptom | Cause | Solution |
|---|---|---|
| `cannot find symbol: method gather(...)` or `Gatherers` | Using a JDK older than 24 or wrong import. | Check both `java --version` and `javac --version`; use JDK 24+ and import `java.util.stream.Gatherers`. |
| Calling `IntStream.gather(...)` fails | `gather` is a method on `Stream<T>`, not directly on primitive stream `IntStream`. | Consider built-in primitive operations; if needed, use `.boxed().gather(...)` and measure boxing overhead. |
| `windowFixed(0)` or `windowSliding(-1)` throws error | Window size must be `>= 1`. | Validate configuration before creating the gatherer. |
| `windowFixed` has a final batch of only 1–2 elements | This is **standard behavior** for an incomplete trailing batch. | If business logic rejects partial batches, add `.filter(batch -> batch.size() == n)` after `gather`. |
| `windowSliding(3)` on 2 elements returns one group of 2 | For streams shorter than the window size, the API emits **one short window**. | Filter by `size()` if full-sized groups are required. |
| Modifying a window list throws `UnsupportedOperationException` | Windows emitted by built-in gatherers are **unmodifiable Lists**. | Copy via `new ArrayList<>(window)` when mutation is truly needed. |
| Adding `.parallel()` does not speed up a stateful gatherer | Gatherer lacks a suitable combiner, or split/merge overhead outweighs gains. | Check `combiner` and parallel evaluation correctness; benchmark first. |
| `mapConcurrent` fails or tasks do not stop immediately | Mapper error; task cancellation is only **best effort**. | Apply timeouts/retries/idempotency around I/O calls; do not assume instant cancellation. |
| Writing a Gatherer for simple grouping makes code verbose | Problem already has a standard collector/intermediate operation. | Return to `map/filter/collect/reduce` or built-in Gatherers. |

## 10. Exercises and Checklist

**Hands-on exercises:**

1. Use `windowFixed(4)` with 10 numbers. Predict group sizes before running, then explain why the last group has 2 numbers.
2. Use `windowSliding(3)` on `3, 6, 9, 12, 15` to compute the average of each window and compare against a standalone `map` operation.
3. Use `scan(() -> 0, Integer::sum)` to find the **running total** of transactions; compare with `mapToInt().sum()`.
4. Replace `Gatherers.fold` in Section 4 with `Collectors.joining` and explain the difference between intermediate and terminal operations.
5. Pass statuses `READY, READY, ERROR, READY` into `collapseConsecutive`; compare with `distinct()`.
6. With the simulated I/O mapper in Section 4, vary `maxConcurrency` across 1, 2, and 4. Verify **result ordering** and observe timing carefully without drawing speed conclusions from a single run.
7. Explain why you should not write a new `Gatherer` for `filter(n -> n > 0).limit(10).toList()`.

**Completion checklist:**

- [ ] Know that `Stream.gather` is a standard intermediate operation since JDK 24, requiring no preview flag.
- [ ] Can choose `map/filter/flatMap/mapMulti` for transformations without cross-element state.
- [ ] Can choose `reduce/collect` for final results; `gather` when continuing a pipeline through a specialized intermediate transformation.
- [ ] Understand edge cases of `windowFixed` and `windowSliding`, and know window lists are unmodifiable.
- [ ] Distinguish `scan` (emits each prefix) from `fold` (accumulates then emits result).
- [ ] Know `mapConcurrent` uses virtual threads, preserves encounter order, and cancels best effort.
- [ ] Can write a sequential Gatherer using `initializer`, `integrator`, and `Downstream.push`.
- [ ] Know parallel evaluation requires a valid combiner; test ordering, short-circuiting, and state.
- [ ] Ran examples on a supported JDK and verified expected outputs.

## Official References

1. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): specification **standardized in JDK 24**.
2. [Oracle Java 24 — `Stream.gather(Gatherer)`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): Stream return type and intermediate operation semantics.
3. [Oracle Java 24 — `Gatherer` interface](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): initializer, integrator, combiner, finisher, and parallelism rules.
4. [Oracle Java 24 — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): five built-in Gatherers and edge cases.
5. [Oracle Java 24 — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push` and `isRejecting`.
6. [Oracle Java 25 — `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): confirms the API continues from Java 24.
7. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): distinguishes finalized features from other JDK 24 previews.
8. [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): JEP 485 under standard library enhancements.
