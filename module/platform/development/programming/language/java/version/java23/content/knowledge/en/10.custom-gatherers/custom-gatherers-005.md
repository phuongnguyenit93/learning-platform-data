# Finisher Handles Remaining Data at the End

In a custom Gatherer, the `integrator` processes each input element and may store data in state `A` rather than emitting it immediately to the next stage. When the upstream source ends, the Gatherer needs an opportunity to process whatever data remains in that state. That is the job of the **finisher**.

The finisher is commonly used to emit an incomplete final batch, output an aggregate result after all data has been read, or finalize a buffered structure. If there is no data to process at the end, the Gatherer can use the default finisher.

## 1. API Status and Scope

Stream Gatherers appeared as a preview feature in JDK 22 (JEP 461) and JDK 23 (JEP 473). JEP 485 made this API a stable feature starting in **JDK 24**. The examples in this article use `Gatherer`, `Gatherer.Downstream`, and `Stream.gather` from the current stable API, so `--enable-preview` is not needed on JDK 24 and later.

Do not confuse the preview status of Gatherer in JDK 22/23 with its current status. Finisher is an official part of the Gatherer API since JDK 24 and continues in JDK 25, JDK 26, and JDK 27.

## 2. Where Does Finisher Fit in the Gatherer Lifecycle?

A Gatherer can be described by four components:

| Component | Role |
| --- | --- |
| `initializer()` | Creates the initial state `A` |
| `integrator()` | Receives each element `T`, updates state, and may emit `R` |
| `combiner()` | Merges two states `A` when the Gatherer supports parallel processing |
| `finisher()` | Processes the final state and emits additional `R` when upstream ends |

For a sequential Gatherer, the lifecycle can be visualized as follows:

```mermaid
flowchart TD
    A[initializer creates state A] --> B[integrator receives each T]
    B --> C{More upstream elements?}
    C -->|Yes| B
    C -->|No| D[finisher receives final state]
    D --> E[Downstream.push remaining R]
    E --> F[Pipeline continues]
```

The finisher has the function type:

```java
BiConsumer<A, Gatherer.Downstream<? super R>>
```

The function takes two arguments:

- `state`: the final state of type `A` accumulated by the integrator.
- `downstream`: the next stage in the pipeline, where the finisher can send output elements of type `R`.

The finisher does not receive the last `T` element and does not return a value. It receives the accumulated state, performs the final action, and sends zero, one, or many `R` elements via `downstream.push(...)`. Those elements continue through the subsequent stages of the Stream pipeline.

## 3. When Is the Finisher Called?

`Stream.gather(...)` is an intermediate operation and is lazy. Merely constructing a pipeline does not cause the Gatherer to process data, and therefore does not invoke the finisher. Only when a terminal operation begins consuming the pipeline does the Gatherer process inputs. The finisher runs when the Gatherer's upstream processing completes.

An equivalent sequential description from the Javadoc is:

```java
Gatherer.Downstream<? super R> downstream = ...;
A state = gatherer.initializer().get();
for (T element : data) {
    gatherer.integrator().integrate(state, element, downstream);
}
gatherer.finisher().accept(state, downstream);
```

In actual execution, the library may split data into partitions if the Gatherer has a combiner. In that case, partitions are integrated separately, states are merged with the combiner, and the finisher receives the merged state. The finisher does not run once per element; it performs the final action on the state handed to it.

Several cases to keep in mind:

- **Empty source:** finisher logic must tolerate an empty state and emit no data if there is nothing to finalize.
- **Partially filled buffer:** the finisher can emit the remaining element or batch.
- **Source size divisible by batch size:** the buffer has already been flushed by the integrator; the finisher needs to emit nothing more.
- **Infinite source:** the finisher is not called just because the pipeline was created. It only gets a chance to run when upstream processing finishes, such as when the Gatherer proactively stops accepting input.
- **Downstream short-circuit:** a later stage may stop accepting more data. The finisher must check the result of `push` if it intends to emit multiple elements.

The default finisher (`Gatherer.defaultFinisher()`) does nothing and indicates that the Gatherer has no final action. By the API contract, the library may skip calling the default finisher. If you need to flush a buffer or emit a final result, provide a custom finisher.

## 4. Example: Emitting an Incomplete Final Batch

Suppose we need to group inputs into batches of size 3. With 8 elements, the desired result is two full batches and one final batch with only 2 elements:

```text
Input:  [10, 20, 30, 40, 50, 60, 70, 80]
Output: [[10, 20, 30], [40, 50, 60], [70, 80]]
```

The integrator emits a batch as soon as the buffer reaches 3 elements. The last two elements do not make a full batch, so they stay in the state. The finisher is responsible for emitting that remaining batch:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchFinisherDemo {

    static <T> Gatherer<T, ?, List<T>> batchesOf(int batchSize) {
        if (batchSize < 1) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        return Gatherer.ofSequential(
            ArrayList<T>::new,
            (buffer, element, downstream) -> {
                buffer.add(element);

                if (buffer.size() < batchSize) {
                    return true;
                }

                List<T> completeBatch = new ArrayList<>(buffer);
                buffer.clear();
                return downstream.push(completeBatch);
            },
            (buffer, downstream) -> {
                if (!buffer.isEmpty()) {
                    List<T> remainingBatch = new ArrayList<>(buffer);
                    buffer.clear();
                    downstream.push(remainingBatch);
                }
            }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(10, 20, 30, 40, 50, 60, 70, 80)
            .gather(batchesOf(3))
            .toList();

        System.out.println(batches);
    }
}
```

Output:

```text
[[10, 20, 30], [40, 50, 60], [70, 80]]
```

In this example:

1. `ArrayList<T>::new` is the initializer, creating a new buffer for state `A`.
2. The integrator adds each `element` to the buffer.
3. When the buffer reaches `batchSize`, the integrator creates a copy, clears the buffer, and sends the copy downstream.
4. When upstream ends, the finisher checks the buffer. If elements remain, it creates a copy and emits the final batch.
5. If the buffer is empty, the finisher emits nothing. This happens when the source is empty or the number of elements is a multiple of the batch size.

The example uses `Gatherer.ofSequential(...)` because batches are determined by encounter order across the entire source. Without a combiner, the Gatherer is evaluated sequentially even if the upstream Stream is marked `parallel()`.

## 5. A Finisher Can Emit Multiple Elements

A finisher is not limited to a single `push`. Some Gatherers buffer the entire input and only produce results once all data is known, such as sorting or global deduplication across the whole source. In those cases, the finisher can iterate through the state and emit multiple results one by one:

```java
import java.util.ArrayList;
import java.util.stream.Gatherer;

static <T extends Comparable<? super T>> Gatherer<T, ?, T> sortedSequential() {
    return Gatherer.ofSequential(
        ArrayList<T>::new,
        (buffer, element, downstream) -> {
            buffer.add(element);
            return true;
        },
        (buffer, downstream) -> {
            buffer.sort(null);
            for (T element : buffer) {
                if (!downstream.push(element)) {
                    break;
                }
            }
            buffer.clear();
        }
    );
}
```

The Gatherer above illustrates using a finisher to emit multiple results after reading the entire source. The type bound requires elements to have a natural ordering (`Comparable`); if a different sorting rule is needed, accept a `Comparator<? super T>` and use that comparator. The Gatherer also holds the entire input in memory, so it is only suitable for finite sources of manageable size.

When `downstream.push(element)` returns `false`, downstream accepts no more elements and subsequent `push` calls will also return `false`. Therefore, the loop in the finisher stops immediately once downstream rejects. The finisher has no boolean return value to pass back to the integrator; at this point there are no more upstream elements to request stopping.

## 6. Relationship Between Finisher and `Downstream`

`Gatherer.Downstream` is the port for emitting results to the next stage of the pipeline. The two methods to know are:

| Method | Meaning |
| --- | --- |
| `push(R element)` | Sends an element downstream; returns `true` if downstream still accepts more, `false` otherwise |
| `isRejecting()` | Best-effort check of whether downstream is already known not to want more elements |

The finisher should use `push` for every final element it needs to emit. If emitting a single element, a `false` result means downstream did not accept it or accepts no more elements; there is no need to continue emitting. If emitting in a loop, stop when `push` returns `false`.

`isRejecting()` is a best-effort optimization hint, not a substitute for checking the return value of `push`. A call returning `false` does not guarantee downstream will keep accepting; once `push` returns `false`, subsequent calls also return `false`.

Do not retain a reference to `downstream` for use after the finisher callback returns. A Gatherer must also never retain or share a state reference across threads outside the execution of the callback that received that state. This is an API lifecycle restriction, especially important when a Gatherer supports parallel processing.

## 7. Finisher in Sequential and Parallel Gatherers

For a sequential Gatherer, the finisher receives the state created by the initializer and updated by the integrator. `Gatherer.ofSequential(initializer, integrator, finisher)` is appropriate when state depends on encounter order and has no valid way to merge states.

For a Gatherer with a combiner, the library can split the source into partitions. Each partition has its own state, the integrator processes that partition's elements, and then the combiner merges the states. The finisher is applied to the merged state to emit the final results. Therefore, the finisher of a parallel Gatherer must understand the structure of the state after merging; it must not assume there is only a single local buffer from start to finish.

The batching example above chooses `ofSequential` because simply merging two independent buffers does not guarantee batch boundaries match processing the entire source in encounter order. To support parallelism, both partitioning and combining would need to be designed so the merged state produces the exact required batches; merely adding an arbitrary combiner is not enough.

Several important lifecycle rules:

- Once a state is passed to the combiner or finisher, it will never be passed back to the integrator.
- Under parallel execution, the finisher receives the state after partition states have been merged.
- If the integrator returns `false`, the library treats it as if there are no more input elements to pass to that integrator.
- When an earlier partition short-circuits, outputs and states from later parts of the encounter order may be discarded.
- If the default combiner is used, the Gatherer is evaluated only sequentially; calling `parallel()` on the Stream does not automatically make that Gatherer run in parallel.

## 8. When Is a Custom Finisher Not Needed?

Not every Gatherer needs a final action. If the integrator has already emitted all required results and the state holds no remaining data to flush, use the default finisher or a factory method that does not take a finisher.

Before writing a custom finisher, check whether `java.util.stream.Gatherers` already provides a suitable operation:

| Built-in Gatherer | Purpose |
| --- | --- |
| `Gatherers.windowFixed(size)` | Groups elements into fixed windows; the final window may have fewer elements |
| `Gatherers.windowSliding(size)` | Creates sliding windows in encounter order |
| `Gatherers.scan(initial, scanner)` | Emits accumulated values after each input |
| `Gatherers.fold(initial, folder)` | Produces an ordered accumulated result after processing the source |

If the requirement is simply standard fixed-size batching, `Gatherers.windowFixed(size)` is usually sufficient. A custom finisher is appropriate when you need custom flushing rules, a different output format, or domain-specific state finalization.

## 9. Distinguishing `Gatherer.finisher()` from `Collector.finisher()`

Both APIs share the finisher concept, but they have different contracts:

| Criterion | `Gatherer.finisher()` | `Collector.finisher()` |
| --- | --- | --- |
| Role | Final action of an intermediate operation | Converts accumulated state into a terminal result |
| Function type | `BiConsumer<A, Downstream<? super R>>` | `Function<A, R>` |
| Output | Can emit 0, 1, or many `R` elements downstream | Returns a single final result `R` |
| Position | Inside `stream.gather(...)`; pipeline can continue | Inside `stream.collect(...)`; terminates pipeline |

Use a Gatherer finisher when you need to flush remaining data to the next stage and continue transforming or consuming the Stream. Use a Collector when the goal is to produce a single final result such as a `List`, `Map`, or aggregate value.

## 10. Common Mistakes When Writing a Finisher

- **Emitting only full-sized batches in the integrator:** the incomplete final batch will be lost. Check and flush the buffer in the finisher.
- **Assuming the finisher receives the last element:** the finisher receives only the state and downstream; it does not take a `T` parameter.
- **Treating the finisher as returning a single value:** the finisher has type `BiConsumer`, so results must be sent via `downstream.push`.
- **Emitting data when state is empty:** an empty source or an element count divisible by batch size can leave the buffer empty; check before emitting.
- **Not checking `push` when emitting multiple elements:** downstream may reject results; stop the loop when `push` returns `false`.
- **Assuming the finisher always runs upon creating the pipeline:** Gatherers are lazy; the finisher only participates when the pipeline actually executes and upstream processing finishes.
- **Using an external mutable buffer:** the initializer should create fresh state for each evaluation or partition.
- **Writing a combiner incompatible with the finisher:** the merged state must still be valid for the finisher to process correctly.
- **Retaining a downstream reference after the callback:** only use `state` and `downstream` during the corresponding callback invocation.

## 11. Finisher Design Process

1. Identify what data may still remain in the state when the integrator stops receiving inputs.
2. Decide what type `R` the final outputs have and how many elements might be emitted.
3. Safely handle an empty state and the case where the buffer has already been flushed.
4. Create an output copy if you need an independent snapshot after clearing or reusing the buffer.
5. Use `downstream.push` to emit results and stop emitting if downstream returns `false`.
6. If parallelism is supported, verify the finisher works properly on a state merged by the combiner.
7. If there is no final work, use the default finisher; if a built-in operation meets the requirement, prefer reusing `Gatherers`.

The finisher completes the work that the integrator cannot finish while seeing only individual elements. Good design keeps state small, emits final data once, respects downstream rejection, and aligns with sequential or parallel Gatherer evaluation.

## References

- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — contract of initializer, integrator, combiner, finisher, and state lifecycle.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push` and `isRejecting`.
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — intermediate operation applying a Gatherer.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — built-in Gatherers.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — made Stream Gatherers a stable API in JDK 24.
- [The Gatherer API — Dev.java](https://dev.java/learn/api/streams/gatherers/) — practical examples of stateful and stateless finishers.
