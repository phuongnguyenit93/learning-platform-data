# The Input, State, and Output Model of Gatherer

`Gatherer<T, A, R>` is an interface in `java.util.stream` used to define a custom intermediate operation for the Stream API. A Gatherer accepts elements of type `T`, can maintain internal state of type `A`, and emits elements of type `R` to the next stage of the pipeline. You apply it using `Stream.gather(gatherer)`.

The key point is that a Gatherer describes **a single transformation step in a pipeline**. Its result is still a `Stream<R>`, so you can continue chaining `filter`, `map`, `gather`, or a terminal operation such as `toList`, `count`, or `findFirst`. Because `gather` is an intermediate operation, data is only processed when a terminal operation begins consuming the pipeline. A Gatherer can emit zero, one, or many elements per input; it can also hold data temporarily and emit the remainder only when the source ends.

## API Version to Use

Stream Gatherers went through two preview phases: JEP 461 in JDK 22 and JEP 473 in JDK 23. JEP 485 made this feature a stable API starting in **JDK 24**. Therefore, the code in this article uses the official API available since JDK 24 and continuing in JDK 25 and JDK 26; `--enable-preview` is not required when compiling or running on these JDKs.

The examples below use `Gatherer`, `Gatherer.Integrator`, `Gatherer.Downstream`, `Stream.gather`, and `Gatherers` according to the Java SE 26 Javadoc. Guides requiring preview flags to be enabled for Gatherer only reflect JDK 22/23 releases before the API was finalized.

## 1. The Three Type Parameters `T`, `A`, and `R`

The general declaration of the API is:

```java
public interface Gatherer<T, A, R>
```

| Parameter | Role | Question to answer during design |
| --- | --- | --- |
| `T` | Type of each element entering the Gatherer from upstream | What type of data do we receive on each integration? |
| `A` | Type of intermediate state managed by the Gatherer | Which data needs to be remembered between input elements? |
| `R` | Type of each element emitted by the Gatherer downstream | What type of data will the next stage receive? |

For example, when grouping integers into batches, you might choose:

- `T = Integer`: each input is an integer.
- `A = ArrayList<Integer>`: the state holds the group of numbers currently being accumulated.
- `R = List<Integer>`: each output is a group of numbers.

`A` is an implementation detail of the Gatherer. Callers usually do not need to know the exact state type, so the return type of a Gatherer factory method is typically written `Gatherer<T, ?, R>`. The `?` indicates that the state type is hidden from calling code.

Do not confuse `A` with `R`: the state is internal data used to process subsequent inputs; the output is data sent to the next stage of the pipeline. These two types may be the same, but they do not have to be.

## 2. Overall Processing Flow

A Gatherer is described by up to four functions: `initializer`, `integrator`, `combiner`, and `finisher`. Among them, `integrator` is mandatory; the remaining components can use default implementations when appropriate.

```mermaid
flowchart TD
    T[Input element T] --> I[Integrator]
    S[Initializer creates state A] --> I
    I -->|updates| S
    I -->|Downstream.push R| D[Downstream receives R]
    I -->|source ends| F[Finisher]
    F -->|emits remaining data| D
    S1[Partition 1 state A] --> C[Combiner]
    S2[Partition 2 state A] --> C
    C -->|combined state| F
```

For sequential processing, the sequence can be visualized as follows:

1. `initializer()` provides the initial state.
2. For each element `T`, `integrator()` can read or update state `A`, then send `R` results downstream.
3. When upstream runs out of data, `finisher()` can emit any remaining data stored in the state.

When a Gatherer supports parallel processing, the library can split the source into multiple partitions. Each partition has its own state; after integration finishes, `combiner()` merges the intermediate states before finalizing the result. This is why a stateful Gatherer needs to explicitly design how states are combined if it wants to support parallelism.

## 3. Role of Each Function

### `initializer()` — creating new state

The function type is `Supplier<A>`. This function creates a state object for a single Gatherer execution or for a single partition during parallel processing. For example, a batching Gatherer can create an empty `ArrayList` to store the current group.

State that changes during processing must be placed inside the `A` object, rather than in a shared mutable variable outside the Gatherer. The supplier must create a new state each time it is called; do not return the same mutable object across multiple initializations. This keeps executions and partitions independent of one another.

For a Gatherer that does not need to remember data between inputs, the state type can be `Void` and you can use a factory method for stateless Gatherers.

### `integrator()` — integrating an input and emitting results

The function type is `Gatherer.Integrator<A, T, R>`. Each time it is called, the integrator receives three arguments:

- `state`: the current state of type `A`.
- `element`: the input element of type `T`.
- `downstream`: the receiver for output elements of type `R`.

The integrator can update the state and call `downstream.push(result)` zero, one, or many times. Consequently, one input can produce zero outputs, one output, or multiple outputs. Conversely, a Gatherer can accumulate multiple inputs in `A` before emitting a single output.

The `integrate` method returns a `boolean`:

- `true`: the Gatherer still wants to receive subsequent elements.
- `false`: the Gatherer does not want to integrate further inputs; this allows the Gatherer to stop early, for example when the desired result has already been found.

`downstream.push(value)` also returns a `boolean`. A value of `false` means the next stage is not accepting more elements. In that case, the integrator usually returns `false` as well to stop reading inputs. Do not ignore the return value of `push` and continue processing as if downstream were still accepting data.

### `combiner()` — merging two states

The function type is `BinaryOperator<A>`. During parallel processing, each partition can produce its own state. The combiner receives two accumulated states and returns a merged state.

The combiner must preserve the exact semantics of the transformation when data is split into partitions. Combining must be compatible with how the integrator updates state, yield consistent results when states are merged under different groupings, and handle encounter order properly if the result depends on order. A combiner that is syntactically valid does not necessarily produce correct results when executed in parallel.

If there is no reliable way to combine states, use a sequential Gatherer. The `Gatherer.ofSequential(...)` factory method makes this choice explicit. The default combiner of `Gatherer` also marks that the operation is only evaluated sequentially; calling `parallel()` on a Stream does not automatically make that Gatherer parallel.

### `finisher()` — processing the final state

The function type is `BiConsumer<A, Gatherer.Downstream<? super R>>`. The finisher is called once the Gatherer has finished processing inputs and can emit additional results based on the final state.

The finisher is especially useful for buffering Gatherers. For instance, if you need to group 2 elements per batch and the source has 5 elements, the integrator can emit two full batches, and the finisher emits the final batch containing only one element. If there is no data to finalize, the default finisher can be used.

## 4. Example: Creating a Gatherer That Groups Elements into Batches

The following example creates `fixedBatches(batchSize)`. The Gatherer receives each element `T`, stores it in an `ArrayList<T>`, emits a `List<T>` when the batch reaches full size, and emits the final partial batch in the finisher.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchDemo {

    static <T> Gatherer<T, ?, List<T>> fixedBatches(int batchSize) {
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

                List<T> batch = List.copyOf(buffer);
                buffer.clear();
                return downstream.push(batch);
            },
            (buffer, downstream) -> {
                if (!buffer.isEmpty()) {
                    downstream.push(List.copyOf(buffer));
                    buffer.clear();
                }
            }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> result = Stream.of(10, 20, 30, 40, 50)
            .gather(fixedBatches(2))
            .toList();

        System.out.println(result);
    }
}
```

Output:

```text
[[10, 20], [30, 40], [50]]
```

In this example, the three type parameters are defined as follows:

| Parameter | Actual type | Role in the example |
| --- | --- | --- |
| `T` | `Integer` | Each number read from the Stream |
| `A` | `ArrayList<Integer>` | The batch currently being accumulated |
| `R` | `List<Integer>` | The batch emitted downstream |

`ArrayList<T>::new` is the initializer, so each state starts with an empty list. The integrator adds each input to the list. When the list reaches `batchSize`, it creates an unmodifiable copy using `List.copyOf`, clears the buffer to start the next batch, and pushes the copy downstream. If downstream does not want more data, the `false` result from `push` is returned immediately to the Stream pipeline.

The finisher checks the buffer when the source ends. If the buffer still has elements, it emits the final batch. This step is necessary so the trailing elements are not lost when the total number of inputs is not divisible by the batch size.

The example uses `ofSequential` because grouping by encounter order creates partition boundaries that must be handled carefully. Simply merging two local buffers might produce batches that no longer match the sequential result. Therefore, the example does not declare support for parallelism.

## 5. Choosing the Right Factory Method

`Gatherer` provides factory methods to clearly express the processing model:

| Factory method | When to use | Characteristics |
| --- | --- | --- |
| `Gatherer.of(integrator)` | Transformation needs neither state nor finisher | Stateless Gatherer; can run in parallel |
| `Gatherer.of(integrator, finisher)` | Transformation needs no state but needs a final action | Stateless Gatherer; can run in parallel |
| `Gatherer.ofSequential(initializer, integrator)` | Stateful, sequential processing only | No combiner required |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Stateful, sequential processing, needs to emit final data | Suitable for buffering such as batching |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Stateful and a way to merge partition states is defined | Can process in parallel |

If you want to write a stateless transformation similar to `map`, you can create a Gatherer like this:

```java
import java.util.function.Function;
import java.util.stream.Gatherer;

static <T, R> Gatherer<T, ?, R> mapWithGatherer(
        Function<? super T, ? extends R> mapper) {
    return Gatherer.of(
        (unused, element, downstream) ->
            downstream.push(mapper.apply(element))
    );
}
```

In practice, if you only need a simple one-to-one mapping, `Stream.map` is usually easier to read. Gatherers are useful when you need more complex intermediate behavior such as buffering, emitting multiple results, depending on previous elements, or stopping early.

Gatherers can also be composed using `andThen`. The output `R` of the first Gatherer becomes the input to the next Gatherer; this allows packaging multiple transformation steps into a single reusable Gatherer.

## 6. Points to Note for Parallel Processing

A Gatherer can only be processed in parallel when it has an appropriate combiner. When a Stream runs in parallel, the library may create multiple states `A`, each serving one partition. After integrating the partitions, the combiner merges the states to produce the overall result.

When designing a Gatherer that supports parallelism, check the following points:

1. **State must be independent:** the initializer creates a separate state for each initialization; do not share a mutable list or counter across partitions.
2. **Combiner must be semantically correct:** merging two states must produce a result equivalent to sequential processing. If the result depends on encounter order, the combiner must preserve that order semantics.
3. **Finisher must handle the merged state:** remaining data after combining partitions still needs to be emitted exactly once.
4. **Do not retain `state` or `downstream` beyond the invocation:** a Gatherer implementation must not keep or share these references to another thread after the integrate, combine, or finish call returns.
5. **Measure actual performance:** splitting partitions and merging states has overhead. Having a combiner does not mean every data source will run faster with `parallel()`.

If the transformation strictly depends on order and has no correct combiner, choose `ofSequential`. This is a valid choice and much easier to reason about than trying to merge incompatible states.

## 7. Gatherer Output Can Take Many Shapes

The difference between a Gatherer and a simple mapping lies in how inputs are transformed into outputs:

| Transformation kind | Behavior | Common example |
| --- | --- | --- |
| One-to-one | Each `T` produces one `R` | Normalizing each record |
| One-to-zero or one-to-many | One `T` may be dropped or produce multiple `R` | Splitting an event into multiple messages |
| Many-to-one | Multiple `T` are accumulated into one `R` | Grouping elements into batches or window aggregation |
| Many-to-many | Gatherer both accumulates and emits multiple results | Stateful event sequence processing |

The integrator decides when to emit results; `A` keeps information between integrations; the finisher handles data that can only be finalized once upstream completes. Thus, `R` does not necessarily have the same number of elements as `T`.

## 8. Prefer Built-In Gatherers When They Already Meet Requirements

The JDK provides `java.util.stream.Gatherers` with common intermediate operations. The methods in the current API include:

| Method | Purpose |
| --- | --- |
| `Gatherers.windowFixed(size)` | Groups elements into fixed-size batches; the final batch may have fewer elements |
| `Gatherers.windowSliding(size)` | Creates sliding windows where each subsequent window retains prior elements and adds a new one |
| `Gatherers.scan(initial, scanner)` | Emits accumulated values step by step (prefix scan) |
| `Gatherers.fold(initial, folder)` | Accumulates in order and produces at most one result after processing the source |
| `Gatherers.mapConcurrent(maxConcurrency, mapper)` | Maps elements with bounded concurrency using virtual threads |

Example using a built-in Gatherer to create groups of three elements:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

var windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
    .gather(Gatherers.windowFixed(3))
    .toList();

// [[1, 2, 3], [4, 5, 6], [7, 8]]
```

Only write a custom Gatherer when built-in operations do not match the required behavior. Reusing `Gatherers` reduces state management code, lowers the risk of boundary bugs, and leverages the JDK's existing implementations.

## 9. Distinguishing Gatherer from Collector

Both APIs can use intermediate state, but they sit at different positions in a Stream pipeline:

| Criterion | `Gatherer<T, A, R>` | `Collector<T, A, R>` |
| --- | --- | --- |
| Position | Intermediate operation | Terminal operation |
| Invocation | `stream.gather(gatherer)` | `stream.collect(collector)` |
| Direct result | A `Stream<R>` to continue the pipeline | A final result of type `R` |
| Emitting results | Can emit incrementally, emit nothing, or emit many times | Accumulates to produce a terminal result |
| Early termination | Integrator can return `false` | Not part of Collector's input-control model |

Use a Collector when the goal is to collect the entire pipeline into a single final result, such as a `List`, `Map`, or aggregate value. Use a Gatherer when you need a stateful intermediate transformation step and want to continue processing the output stream.

## 10. Common Design Mistakes

- **Using `R` to store state:** `R` is the type of elements emitted downstream; data remembered across inputs belongs in `A`.
- **Returning the same mutable state from the initializer:** executions or partitions can mutate each other's state. Always create a new state object.
- **Forgetting to emit remaining data in the finisher:** partially filled buffers will be lost when the source ends.
- **Not checking the return value of `downstream.push`:** downstream may reject further data; the integrator needs to propagate the stop signal appropriately.
- **Assuming `parallel()` automatically makes a Gatherer parallel:** a Gatherer with the default combiner is only evaluated sequentially. A proper combiner is required for stateful parallel processing.
- **Combining states while ignoring order:** a combine operation might compile and run yet still produce wrong results when output depends on encounter order.
- **Retaining a reference to `Downstream` or state for later use:** references passed to Gatherer functions should only be used during the corresponding invocation.

## 11. Process for Designing a Custom Gatherer

Before writing code, answer these questions in order:

1. What input type `T` does the operation accept and what output type `R` is desired?
2. Does the operation need to remember data between element arrivals? If so, what is the minimal state model `A`?
3. How many results does each input emit? Is buffering or emitting final data in a finisher needed?
4. Is there an early-termination condition? When downstream rejects results, how will the integrator return `false`?
5. Can the operation be processed in parallel correctly? If yes, define a combiner and test with data split across multiple partitions. If not, use `ofSequential`.
6. Does the JDK already provide a built-in Gatherer that satisfies the requirement?

The `T → A → R` model makes it clear what data enters, what data is retained, and what data is emitted. When `initializer`, `integrator`, `combiner`, and `finisher` are properly combined, a Gatherer becomes a reusable, composable intermediate step with explicit control over Stream pipeline behavior.

## References

- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Downstream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream.gather — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Stream Gatherers — Java SE 23 Documentation (preview)](https://docs.oracle.com/en/java/javase/23/core/stream-gatherers.html)
