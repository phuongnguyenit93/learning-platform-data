# Handling Remaining Data in Finisher When the Source Ends

A custom `Gatherer` often holds temporary data in state and only emits results once enough elements have been collected. However, when the source ends, the state may still contain data that did not meet the condition to be emitted during integration. `finisher` is the place to handle that remaining data: it receives the final state and can push additional results downstream.

For example, a gatherer splits a stream into batches of 3 elements. With an 8-element input, the integrator emits two full batches `[1, 2, 3]` and `[4, 5, 6]`; when the source ends, the finisher emits the final batch `[7, 8]`. As a result, data at the end of the stream is not left behind.

Stream Gatherers were introduced in preview in Java 22 and became an official API starting in JDK 24 under JEP 485. This article uses the stable `java.util.stream.Gatherer` API from JDK 24 and later.

## 1. Role of the finisher in the Gatherer lifecycle

A gatherer can consist of the following components:

| Component | Responsibility |
| --- | --- |
| `initializer` | Creates the initial state for an evaluation. |
| `integrator` | Receives each input element, updates state, and may emit results immediately downstream. |
| `combiner` | Combines two states when the gatherer supports parallel processing. |
| `finisher` | Processes the final state after integration ends and emits any remaining results. |

For a sequentially running gatherer, you can use `Gatherer.ofSequential(initializer, integrator, finisher)`. `finisher` has type `BiConsumer<A, Downstream<? super R>>`: it receives the state of type `A` and downstream to emit results of type `R`.

Overall processing flow:

```mermaid
flowchart TD
    A[Initialize state] --> B[Receive input element]
    B --> C[Update state in integrator]
    C --> D{Condition to emit result met?}
    D -- Yes --> E[downstream.push result]
    D -- No --> F[Keep data in state]
    E --> G{More input elements?}
    F --> G
    G -- Yes --> B
    G -- No --> H[Run finisher]
    H --> I[Emit remaining data]
    I --> J[End pipeline]
```

The integrator processes elements as they arrive. The finisher does not receive any more input elements; it only looks at the accumulated state to finish the work.

## 2. Example: grouping elements into batches and emitting the final batch

Create a custom gatherer to group elements into batches of up to `batchSize`. Full-sized batches are emitted immediately in the integrator. If a partial batch remains when the source ends, the finisher emits that batch.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchGathererDemo {
    private static <T> List<T> snapshot(List<T> values) {
        return Collections.unmodifiableList(new ArrayList<>(values));
    }

    static <T> Gatherer<T, ?, List<T>> batchesOf(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be greater than 0");
        }

        return Gatherer.ofSequential(
                () -> new ArrayList<T>(),
                (buffer, element, downstream) -> {
                    buffer.add(element);

                    if (buffer.size() < batchSize) {
                        return true;
                    }

                    List<T> batch = snapshot(buffer);
                    buffer.clear();
                    return downstream.push(batch);
                },
                (buffer, downstream) -> {
                    if (!buffer.isEmpty()) {
                        downstream.push(snapshot(buffer));
                        buffer.clear();
                    }
                }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(batchesOf(3))
                .toList();

        System.out.println(batches);
    }
}
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

The first two batches are emitted in the integrator when the buffer reaches 3 elements. After the 8th element, the buffer still holds `[7, 8]`. Once all input from the source has been integrated, the finisher emits a snapshot of this buffer.

`snapshot(buffer)` creates an unmodifiable copy, so already emitted batches are not mutated when the buffer is `clear()`ed and reused for the next batch. This snapshot approach also allows input elements to be `null`; `List.copyOf` would reject null elements.

## 3. Why not emit the final batch directly in the integrator?

While the integrator is receiving an element, it cannot know whether that element is the last element of the source. If you only emit a batch when the buffer is full, any remainder smaller than `batchSize` will never be emitted without a finisher.

Example with `batchSize = 3`:

| Step | Element just received | Buffer after update | Action |
| --- | ---: | --- | --- |
| 1 | `1` | `[1]` | Not emitted yet |
| 2 | `2` | `[1, 2]` | Not emitted yet |
| 3 | `3` | `[]` | Emit `[1, 2, 3]`, clear buffer |
| 4 | `4` | `[4]` | Not emitted yet |
| 5 | `5` | `[4, 5]` | Not emitted yet |
| 6 | `6` | `[]` | Emit `[4, 5, 6]`, clear buffer |
| 7 | `7` | `[7]` | Not emitted yet |
| 8 | `8` | `[7, 8]` | Not emitted yet |
| Source ends | — | `[7, 8]` | Finisher emits `[7, 8]` |

The finisher solves the exact part of the task that depends on knowing for sure that input integration has ended. There is no need to predict the source size or hold one lookahead element to detect the last element.

## 4. Understanding Downstream.push and stop signals

`downstream.push(result)` passes a result from the gatherer to the next step in the pipeline and returns a `boolean`:

- `true`: downstream still accepts results and the integrator can continue processing.
- `false`: downstream no longer wants more results, usually because a short-circuiting operation like `limit` already has enough data.

Therefore, the integrator in the example directly returns the result of `downstream.push(batch)` when emitting a batch. When not emitting a batch, the integrator returns `true` to continue reading input.

The finisher has return type `void`, so it does not return a boolean signal to the framework. It can call `downstream.push(...)` to emit the remainder. If downstream has already stopped accepting results, the push call will report `false`; the gatherer cannot force downstream to accept more data. The integrator can also return `false` to finish reading input early. In that case, check `downstream.isRejecting()` to see whether downstream is rejecting results; if it is already rejecting, anything the finisher attempts to push further will not be forwarded. `isRejecting()` is a best-effort check, though once it returns `true`, downstream will not transition back to an accepting state.

Do not ignore the return value of `downstream.push` in the integrator and always return `true`. Doing so can cause the gatherer to keep reading and processing input even after downstream has requested to stop, wasting work and violating the integration protocol.

## 5. Handling empty sources and sources shorter than one batch

The finisher must also handle the empty-state case. For example, in `batchesOf`, the `!buffer.isEmpty()` check prevents emitting an empty batch when the source has no elements or when the element count is divisible by the batch size.

| Input | `batchSize` | Result |
| --- | ---: | --- |
| `[]` | 3 | `[]` |
| `[1]` | 3 | `[[1]]` |
| `[1, 2]` | 3 | `[[1, 2]]` |
| `[1, 2, 3]` | 3 | `[[1, 2, 3]]` |
| `[1, 2, 3, 4]` | 3 | `[[1, 2, 3], [4]]` |
| `[1, 2, 3, 4, 5, 6]` | 3 | `[[1, 2, 3], [4, 5, 6]]` |

If the source is shorter than one batch, the integrator has not emitted any results yet; the finisher emits all remaining elements as one small batch. If the source is empty, the finisher emits nothing.

## 6. Finisher for data that must be aggregated before emitting

A finisher is not only for flushing collections. It is also suited for tasks that can only complete once all input has been seen, such as emitting final statistics or producing a summary report.

The following example counts elements and computes their sum in the integrator, then emits only a single summary when the source ends:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

record Summary(long count, long total) {}

public class SummaryGathererDemo {
    static Gatherer<Integer, long[], Summary> summary() {
        return Gatherer.ofSequential(
                () -> new long[2],
                (state, value, downstream) -> {
                    state[0]++;
                    state[1] += value;
                    return true;
                },
                (state, downstream) -> {
                    downstream.push(new Summary(state[0], state[1]));
                }
        );
    }

    public static void main(String[] args) {
        Summary result = Stream.of(10, 20, 30, 40)
                .gather(summary())
                .findFirst()
                .orElseThrow();

        System.out.println(result); // Summary[count=4, total=100]
    }
}
```

In this example, the integrator only updates state and emits no results. The finisher creates a single `Summary` from the final state. If the input is empty, the finisher still creates `Summary[count=0, total=0]`, so the resulting stream has one summary element. If you want an empty stream when there is no input, check `state[0]` before calling `push`.

## 7. When is a finisher needed and when is it not?

Not every custom gatherer needs a finisher. If the integrator already emits all results immediately upon receiving elements and holds no data awaiting processing, you can use an overload without a finisher.

| Situation | Approach |
| --- | --- |
| Each input element immediately produces a result | Emit in the integrator; no finisher needed. |
| Collect N elements before emitting a group | Emit full groups in the integrator; finisher emits the final partial group. |
| Compute whole-source statistics | Update state in the integrator; finisher emits the summary. |
| Hold the last element to pair with the next data | Process the pending element in the integrator when the next element arrives; finisher processes the remaining pending element when the source ends. |

If a gatherer needs to run in parallel, you must also design a combiner to combine the states of input partitions while preserving result semantics. The finisher will operate on the final state after the states have been combined. `Gatherer.ofSequential` always describes a sequential gatherer; calling `parallel()` on the stream does not add a combiner to this gatherer. For order-dependent batching algorithms, this is usually the simpler and clearer choice.

## 8. Common mistakes

- **Forgetting to emit remaining state:** emitting only when the buffer is full causes a trailing slice shorter than the batch size to be lost.
- **Emitting a mutable collection and continuing to modify it:** downstream may observe the same mutated buffer. Emit an independent snapshot like `snapshot(buffer)`.
- **Emitting an empty batch:** a finisher that does not check for an empty buffer can produce a meaningless result when the source length is divisible by the batch size or when the source is empty.
- **Not respecting the downstream signal:** the integrator should return the result from `downstream.push(...)` when emitting data.
- **Confusing finisher with a Stream terminal operation:** finisher belongs to the Gatherer lifecycle and can emit additional elements into downstream; it is not a Stream terminal operation.
- **Using shared state:** initializer should create a separate state for each evaluation, especially when the state is mutable.
- **Assuming every gatherer runs sequentially:** if using a factory that supports parallelism, you must provide a valid combiner and consider how remainders at partition boundaries are combined.

## 9. Use built-in APIs when they already meet requirements

If the goal is simply to split a stream into fixed windows and keep a final window smaller than the requested size, consider `Gatherers.windowFixed(size)` before writing your own gatherer. The built-in API already handles emitting the final incomplete window.

A custom finisher is appropriate when the application's own completion logic is more complex, such as emitting multiple types of final results, validating the final state, building a summary, or flushing a data structure that has no matching built-in gatherer.

## 10. Compiling and running

`Gatherer`, `Gatherer.ofSequential`, and `Stream.gather` are official APIs starting in JDK 24. On JDK 24 and later, compile and run the example without `--enable-preview`:

```bash
javac --release 24 BatchGathererDemo.java
java BatchGathererDemo
```

If the project uses a newer JDK, compile targeting the project's version. Do not use Java 22 preview instructions as the configuration for the official Gatherer API.

## 11. References

- [Java SE 24 — Gatherer](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — initializer, integrator, combiner, finisher, and `ofSequential`.
- [Java SE 24 — Gatherer.Downstream](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — emitting results and signals from `push`.
- [Java SE 24 — Gatherers](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — built-in gatherers such as `windowFixed`.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — Stream Gatherers becoming an official feature in JDK 24.
