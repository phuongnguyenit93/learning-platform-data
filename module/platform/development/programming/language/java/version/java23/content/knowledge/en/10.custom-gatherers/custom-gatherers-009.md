# Composing Gatherers with `andThen`

`Gatherer.andThen` lets you connect the output of one gatherer to the input of the next gatherer, creating a multi-stage transformation. This composition is useful when each stage has a distinct responsibility, such as normalizing data, filtering elements, computing accumulated values, and formatting results.

Stream Gatherers appeared as a preview feature before being finalized in Java 24 via JEP 485. Consequently, `Gatherer.andThen` and `Stream.gather()` are stable APIs starting in Java 24; on JDK 24 and later, `--enable-preview` is not required. When studying Java 23 materials, remember that the API was still in preview at that time, while current examples should target the stable release of the JDK you are deploying.

## 1. Syntax and Type Meaning

Method signature in Java SE 27:

```java
default <RR> Gatherer<T, ?, RR> andThen(
        Gatherer<? super R, ?, ? extends RR> that)
```

For `Gatherer<T, A, R>`:

- `T` is the input element type of the first gatherer.
- `A` is the internal state type of the gatherer; it is usually hidden with `?` when declaring variables.
- `R` is the output element type of the first gatherer and must be compatible with the input type of the next gatherer.
- `RR` is the final output type after applying the second gatherer.

`andThen` connects the output of the current gatherer into the input of `that`. Processing proceeds from left to right: the left gatherer runs first, and the right gatherer receives the elements that the preceding stage actually emits. Do not assume each input produces exactly one output: the first gatherer may filter elements out, emit multiple elements, or hold data in state to emit later when a condition is met or when the finisher runs. The subsequent stage only processes elements emitted by the preceding stage.

General example:

```java
Gatherer<T, ?, R> first = ...;
Gatherer<R, ?, U> second = ...;
Gatherer<T, ?, U> combined = first.andThen(second);
```

The output type `R` of `first` must be compatible with the input type of `second`. Wildcards can be used to accept compatible super/subtypes according to the API signature, but you cannot arbitrarily compose two gatherers with unrelated types.

## 2. Example: Building Two Custom Gatherers and Composing Them

Suppose an application receives customer names from a file or API. We want to trim leading and trailing whitespace, drop empty strings, and then add a label before sending them downstream. Splitting the two operations into two gatherers lets each step be reused independently.

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ComposeGatherersExample {
    public static void main(String[] args) {
        Gatherer<String, ?, String> normalizeAndFilter =
                Gatherer.<String, String>of((unused, raw, downstream) -> {
                    String value = raw.strip();
                    return value.isEmpty() || downstream.push(value);
                });

        Gatherer<String, ?, String> addLabel =
                Gatherer.<String, String>of((unused, value, downstream) ->
                        downstream.push("customer:" + value));

        Gatherer<String, ?, String> prepareCustomer =
                normalizeAndFilter.andThen(addLabel);

        List<String> result = Stream.of(" An ", "   ", " Bình ")
                .gather(prepareCustomer)
                .toList();

        System.out.println(result);
    }
}
```

Output:

```text
[customer:An, customer:Bình]
```

In the first gatherer, `strip()` normalizes the string. If the string is empty, the integrator returns `true` to keep receiving subsequent elements without emitting anything downstream. If the string has content, `downstream.push(value)` emits the normalized value; the boolean returned by `push` is forwarded to respect downstream stop requests. The second gatherer simply adds a prefix to strings that passed the first step.

Both gatherers are created using the stateless `Gatherer.of` form. They retain no state between elements. For gatherers that need to remember data, you can use the `Gatherer.of(...)` overloads with `initializer`, `combiner`, and `finisher`, or `Gatherer.ofSequential(...)` if only sequential processing is supported.

## 3. Composing Built-In Gatherers: `scan` Then `fold`

Not only custom gatherers can be composed. You can combine built-in gatherers from `Gatherers` to build multi-stage pipelines. For example, `scan` produces running totals after each element, and `fold` joins those totals into a single string:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

Gatherer<Integer, ?, Integer> runningTotals =
        Gatherers.scan(() -> 100, Integer::sum);

Gatherer<Integer, ?, String> joinTotals =
        Gatherers.fold(
                () -> "",
                (result, value) -> result.isEmpty()
                        ? Integer.toString(value)
                        : result + ";" + value);

String summary = Stream.of(1, 2, 3, 4, 5, 6, 7, 8, 9)
        .gather(runningTotals.andThen(joinTotals))
        .findFirst()
        .orElse("");

System.out.println(summary);
```

Output:

```text
101;103;106;110;115;121;128;136;145
```

`scan` starts from `100` and emits a running total after each element. `fold` receives those totals in order, combines them into one string, and emits a single result upon completion. Because `fold` is a many-to-one gatherer, `findFirst()` is used to retrieve the single result; `toList()` also works if you want a list of at most one element.

## 4. `andThen` Is Equivalent to Multiple `Stream.gather` Calls

The following two ways of writing have the same processing semantics:

```java
Stream.of(1, 2, 3, 4, 5)
        .gather(runningTotals)
        .gather(joinTotals)
        .findFirst();
```

```java
Stream.of(1, 2, 3, 4, 5)
        .gather(runningTotals.andThen(joinTotals))
        .findFirst();
```

The first style explicitly shows each stage directly inside the stream pipeline. The second style packages the stages into a single gatherer that can be named, passed to other methods, or reused across multiple pipelines. Choose the style based on readability and reuse needs in your application.

You can chain more than two gatherers by calling `andThen` repeatedly:

```java
Gatherer<T, ?, FinalResult> pipeline =
        validate.andThen(normalize)
                .andThen(enrich)
                .andThen(toResult);
```

The output type of each step must match the input type of the next step. If the chain gets long, name the stages or extract them into clearly typed variables to make generic errors easier to diagnose and data flow easier to follow.

## 5. State, Finisher, and Early Termination

Each gatherer still retains its own responsibility for its state:

- A stateful gatherer uses its initializer to create state for the pipeline evaluation.
- The integrator receives that stage's input, updates state, and can emit zero, one, or many elements.
- A stage's finisher can emit extra elements when upstream ends; those elements continue into the next stage before the pipeline completes the corresponding downstream finisher.
- If downstream signals it needs no more data, the stop signal propagates through the pipeline according to the Gatherer contract.

Therefore, composing two gatherers does not mean merging two state variables into one. Each stage still maintains its own state and lifecycle. When writing custom gatherers, never share or retain references to state or `Gatherer.Downstream` beyond the function invocation lifetime permitted by the API.

Pay attention to gatherers with finishers. For example, `windowFixed` can emit a final partial window when input ends; if you compose a subsequent gatherer that processes lists, that gatherer will also receive the final partial window. When testing a composed pipeline, include empty streams, single-element streams, an exact full batch, and a partial trailing batch to verify both normal paths and finishers.

## 6. `andThen` Does Not Automatically Enable Parallelism

`andThen` only describes how transformations are chained. It does not automatically convert a sequential gatherer into one capable of parallel processing. Parallel capability depends on how each gatherer is constructed, particularly its `combiner`:

- A gatherer using `defaultCombiner()` is evaluated only sequentially, even if the stream calls `parallel()`.
- A gatherer with a custom combiner can support parallel execution if partitioning and state combination are properly defined.
- Do not assume composing two gatherers will automatically yield an efficient parallel strategy. Read each gatherer's contract and benchmark with real data.

Furthermore, the API does not guarantee that using `andThen` is always faster than calling `.gather(first).gather(second)`. A Stream implementation may recognize consecutive gatherers and fuse them into a single operation, though such optimization is not required. Use `andThen` to express the relationship between steps; draw performance conclusions only after benchmarking.

## 7. When to Compose vs. Keep the Pipeline Separate?

| Situation | Style to consider | Reason |
| --- | --- | --- |
| Two steps always go together and form a named transformation | `first.andThen(second)` | Encapsulates them into a reusable gatherer |
| You want readers to clearly see each stage in a short pipeline | `.gather(first).gather(second)` | Easy to trace types and intermediate results per step |
| One step is just a simple map or filter | `map` or `filter` | Standard Stream API is more concise |
| Complex transformation with state, buffering, or finisher is needed | Custom gatherer composed via `andThen` | Models operations unsuitable for `map`/`filter` |
| Parallel processing is needed | Check each gatherer's combiner first | `andThen` does not create parallel capability |

There is no need to create a gatherer just to wrap a simple `map` or `filter`. Gatherers show their value when a stage requires state, emits multiple results, combines multiple inputs into one result, or performs an action at the end of the stream. Composing gatherers breaks logic into small steps while preserving composability within the Stream API.

## 8. Common Mistakes When Using `andThen`

- **Type mismatch in composition:** the previous stage's output is incompatible with the next stage's input. Declare `Gatherer<T, ?, R>` types explicitly at composition points so the compiler catches errors early.
- **Reversing the order:** `a.andThen(b)` means `a` runs first and then `b`, not the other way around.
- **Misunderstanding output cardinality:** a gatherer can filter out or emit multiple elements; the downstream gatherer receives the actual outputs of the preceding stage rather than necessarily one element per original input.
- **Overlooking the finisher:** data emitted at the end of the stream must also pass through downstream stages; test trailing windows or data flushed on completion.
- **Assuming `andThen` parallelizes automatically:** inspect the gatherers' combiners; the default combiner permits sequential execution only.
- **Expecting guaranteed fusion optimizations:** do not infer performance from syntax alone; run benchmarks if performance matters.
- **Passing `null`:** `andThen(null)` throws `NullPointerException`; initialize and validate gatherer configuration before building the pipeline.

## References

- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): signature, generic types, and contract of `andThen`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): `gather` method applying a gatherer to a stream.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): built-in gatherers such as `scan` and `fold`.
- [Stream Gatherers — Java SE 25 Developer's Guide](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html): example of composing gatherers with `andThen` and the equivalent multiple `gather` calls.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): finalization of Stream Gatherers in Java 24.
