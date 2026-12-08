# Reading Marble Diagrams to Describe Data, Time, and Termination

In reactive programming, a pipeline does more than transform values. It also determines which values are emitted, in what sequence and timing cadence they appear, and how the stream terminates. **Marble diagrams** represent those behaviors using a timeline and concise symbols. This makes it possible to visualize the effect of an operator before reading or writing code.

This is a foundational skill in the **Stream Model** chapter of REACTIVE_PROGRAMMING. The module covers handling asynchronous event streams, the Publisher–Subscriber contract and backpressure of Reactive Streams; and then practicing `Mono`, `Flux`, combining operators, schedulers, error handling, and pipeline testing in the Java ecosystem. When reading a marble diagram, always track three questions simultaneously: what data flows through, how the relative timing of each emission changes, and which terminal signal is sent to the Subscriber.

## Basic structure of a marble diagram

A marble diagram usually has a horizontal line representing a stream and circles or labels on that line representing emitted elements. Time progresses from left to right. Termination symbols usually appear at the end of the line. There is no single visual convention used across all documentation; therefore, before reading a diagram in a specific document or library, check its legend.

In the examples of this lesson, we use the following conventions:

| Symbol | Meaning |
|---|---|
| `──` | Timeline; a longer segment represents a relatively longer interval in the illustration |
| `(A)` | An element with value `A` is emitted (`onNext`) |
| `\|` | The stream completes normally (`onComplete`) |
| `X` | The stream terminates with an error (`onError`) |
| `↓ cancel` | The Subscriber cancels the upstream subscription; this is a control annotation, not a data element |
| `...` | Continuation omitted or unspecified in the figure |

Example of a stream emitting three values and then completing:

```text
time   ──────────────────────────────────────────────────►
source ───(A)────(B)──(C)─────────────────────────────────|
```

We read from left to right: the source emits `A`, then `B`, then `C`, and finally sends the completion signal. The spacing between elements illustrates the relative cadence; it does not imply exact milliseconds by default. If the diagram does not specify a time scale, you cannot conclude that `A` and `B` are exactly one second apart based solely on line length.

A diagram can draw multiple lines to compare an input source with an operator's output:

```text
source    ──(1)────(2)────(3)────────────────────────────|
map(x10)  ──(10)───(20)───(30)───────────────────────────|
```

The two lines are aligned along the timeline. `map(x10)` transforms each value and in this example does not intentionally add latency, drop elements, or reorder them. When comparing two lines, examine both values and emission positions, not just the list of results.

## Reading data: elements preserved, transformed, or dropped

Data-transforming operators are usually described by aligning the source line and the result line.

### `map`: replacing the value of each element

`map` applies a function to each element. If the function returns normally, each input element produces a corresponding output element:

```text
source      ──(1)────(2)────(3)──────────────────────────|
map(n * 2)  ──(2)────(4)────(6)──────────────────────────|
```

The element count and order are preserved in the example; values change according to the function. `map` does not automatically create a parallel stream. If the mapping function throws an exception, the pipeline switches to terminating with an error at that element and stops emitting subsequent elements for that subscription.

```java
import reactor.core.publisher.Flux;

Flux<Integer> doubled = Flux.just(1, 2, 3)
    .map(number -> number * 2);
```

### `filter`: keeping only elements matching a condition

`filter` drops elements that do not satisfy the predicate. Retained elements remain in source order:

```text
source          ──(1)────(2)────(3)────(4)──────────────|
filter(even)    ─────────(2)───────────(4)──────────────|
```

The blank spaces at positions `1` and `3` indicate no corresponding output element is emitted. They do not mean the pipeline emits an empty value (`null`). In Reactive Streams, `null` is not a valid element of an `onNext` signal.

```java
Flux<Integer> evenNumbers = Flux.range(1, 4)
    .filter(number -> number % 2 == 0);
```

### `take`: limiting element count and completing early

`take(2)` forwards at most the first two elements downstream and then completes the resulting stream:

```text
source       ──(A)────(B)────(C)────(D)───────────────►
take(2)      ──(A)────(B)────| 
                              ↓ cancel upstream
```

The key point is that two different events occur on the two sides of the operator. Downstream receives `onComplete` after the second element; at the same time, the operator cancels the upstream subscription so it no longer needs to receive more data. Some diagrams draw only the terminated result line and omit the cancellation arrow. Therefore, one should not infer that the original source spontaneously emitted `onComplete` at that exact point.

```java
Flux<String> firstTwo = Flux.just("A", "B", "C", "D")
    .take(2);
```

## Reading time: order, spacing, and delay

The horizontal axis represents ordering and timing relationships between signals. There are three things to distinguish:

1. **Order:** which element is emitted earlier and which is emitted later.
2. **Relative spacing:** whether emissions are drawn close together or far apart.
3. **Actual duration:** how many milliseconds or seconds elapsed. This can only be concluded if the diagram has a time scale or explicit notes.

For example, the two diagrams below both emit `A`, `B`, `C` in the same order, yet illustrate different cadences:

```text
even cadence   ──(A)──(B)──(C)──────────────────────────|
uneven cadence ──(A)────────(B)─(C)─────────────────────|
```

The uneven diagram shows that the wait between `A` and `B` is longer than the wait between `B` and `C`. Without a scale legend, this is only a relative comparison.

### `delayElements`: shifting emission time later

The `delayElements` operator delays the emission of each element. The resulting diagram shows elements appearing later than in the source:

```text
source                 ──(A)──(B)──(C)──────────────────|
delayElements(200 ms)  ────────(A)──(B)──(C)────────────|
```

This is a conceptual illustration: each output element is emitted after the configured delay. Actual observed latency is also affected by the scheduler and system load; the diagram is not an exact real-time guarantee.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<String> delayed = Flux.just("A", "B", "C")
    .delayElements(Duration.ofMillis(200));
```

### `interval`: source self-emitting on a timed cadence

`Flux.interval` produces counter values at fixed time intervals. This is an example of a source where emission timing is part of its behavior:

```text
time (1s per tick) ─────────────────────────────────────►
interval           ──(0)──(1)──(2)──(3)── ...
```

This source typically continues until the subscription is cancelled or another termination condition occurs. If a Subscriber processes slowly, do not assume a simple illustration fully describes how the scheduler, queue, and `request(n)` demand interact. Both the source contract and the pipeline's backpressure policy must be read.

## Reading terminal signals: completion, error, and cancellation

A Reactive Streams stream does not only emit data. It also has termination signals so the Subscriber knows how the source stopped. The two terminations sent by a Publisher are `onComplete` and `onError`; the Subscriber can actively cancel via `cancel`.

### Normal completion (`onComplete`)

```text
finite source ──(A)────(B)──────────────────────────────|
```

The `|` symbol indicates that the Publisher completed normally. There may be many preceding elements or none at all. For example, `Flux.empty()` completes without emitting `onNext`:

```text
Flux.empty()  ──────────────────────────────────────────|
```

Thus, a line with no data marbles but ending in `|` is an empty stream that has completed, not a stream waiting forever.

### Termination due to error (`onError`)

```text
source        ──(A)────(B)──────────────────────────────X
```

The `X` symbol indicates that the Publisher sent `onError`. Elements emitted before the error were still observed by the Subscriber; after the error, that subscription receives no further `onNext` or `onComplete`. An error is a terminal signal, not a data element within the stream.

Example of a pipeline that can error when a `map` function cannot handle an input:

```java
Flux<Integer> values = Flux.just(1, 2, 0, 4)
    .map(number -> 10 / number);
```

In this example, dividing by `0` throws `ArithmeticException`. The pipeline emits the results of the preceding elements, then terminates with an error at the exception-throwing calculation; the subsequent element `4` is not processed in that subscription.

### Subscription cancellation (`cancel`)

Cancellation is an action by the Subscriber through the Subscription to indicate it no longer wants to receive data. `cancel` is not a terminal signal sent down by the Publisher like `onComplete` or `onError`. Therefore, detailed diagrams can represent it with an arrow pointing from downstream back to upstream:

```text
Publisher    ──(A)────(B)────(C)────(D)───────────────►
                         │
Subscriber   ── recv A, B┘
                         ↑ cancel sent upstream
```

After cancellation, the Publisher must stop emitting further for that subscription per the contract. The Subscriber should not wait for `onComplete` as confirmation of cancellation. In simplified diagrams, a line might simply stop without `|` or `X`; check the legend to know whether it represents cancellation, omitted continuation, or a source that has not emitted more yet.

## Distinguishing empty streams, unemitted streams, and non-terminating streams

Three cases can look similar when looking at a horizontal line segment, yet carry different meanings:

| Case | Conceptual diagram | Meaning |
|---|---|---|
| Empty and completed | `────────────────\|` | No elements, normal termination |
| No signals emitted yet | `────────────────` | Within the drawn interval neither data nor termination has been observed; insufficient evidence to conclude |
| Never emits or terminates | `Flux.never()` | Emits neither `onNext`, `onComplete`, nor `onError` |
| Continuous | `──(0)──(1)──(2)──...` | Still emitting data; continuation represented by ellipsis |

`Flux.never()` is useful when needing to represent or test a Publisher that emits no signals at all. It differs from `Flux.empty()`: an empty source terminates immediately, whereas a never source does not terminate. A diagram line cut off at the page edge also does not prove the source is infinite; the author may simply not be showing the rest.

## Reading diagrams of source-combining operators

When a pipeline has multiple sources, examine the diagram of each source and how the operator arranges output signals.

### `concat`: sequential consumption

`concat` waits for the preceding source to complete before moving to the next source:

```text
source A  ──(A1)────(A2)──|
source B  ───────────────────(B1)────(B2)──|
concat    ──(A1)────(A2)────(B1)────(B2)──|
```

Values from source B appear only after A completes. If A never terminates, B may never be subscribed to or consumed. This is an important timing consequence of sequential concatenation.

### `merge`: allowing sources to interleave

`merge` combines signals according to the time they arrive from the sources:

```text
source A  ──(A1)────────────(A2)──────────────|
source B  ───────(B1)──(B2)───────────────────|
merge     ──(A1)─(B1)──(B2)──(A2)─────────────|
```

In the illustration, B emits `B1` and `B2` while A is waiting, so the elements interleave. With real asynchronous sources, the interleaving order depends on emission timing; do not assume a fixed order without synchronization mechanisms or explicit sequence data.

## Step-by-step guide to reading a marble diagram

When encountering a new diagram, read in the following sequence to avoid missing meaning:

1. **Read the legend:** identify symbols for elements, errors, completion, cancellation, subscription, and the timeline.
2. **Identify the sources:** how many Publishers exist, what data type each emits, and whether they are finite.
3. **Track each element:** note the value, order, and relative position before passing through the operator.
4. **Compare input and output:** identify which elements are transformed, kept, dropped, delayed, or interleaved.
5. **Find terminal signals:** check whether the output completes, errors, or is cancelled; do not confuse upstream cancellation with downstream `onComplete`.
6. **Check diagram boundaries:** see if there is a time scale, which parts are omitted, and whether the diagram depicts `request(n)` or backpressure.

A marble diagram can summarize an operator's behavior without necessarily showing every implementation detail. If the figure does not depict request flow, queues, or schedulers, do not infer that it describes those aspects.

## From diagrams to Reactor code and tests

Diagrams help form predictions about a pipeline; code and tests confirm those predictions. For example, from a diagram of `filter` followed by `take`, we predict only the first even numbers are emitted and the stream terminates after taking two numbers:

```text
source       ──(1)──(2)──(3)──(4)──(5)──(6)──────────►
filter even  ───────(2)──────(4)──────(6)─────────────►
take(2)      ───────(2)──────(4)──|
```

```java
import reactor.core.publisher.Flux;

Flux<Integer> firstTwoEven = Flux.range(1, 6)
    .filter(number -> number % 2 == 0)
    .take(2);
```

Results can be verified with `StepVerifier` in a project with the `reactor-test` dependency:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class MarbleBehaviorTest {
    @Test
    void emitsFirstTwoEvenNumbersThenCompletes() {
        Flux<Integer> result = Flux.range(1, 6)
            .filter(number -> number % 2 == 0)
            .take(2);

        StepVerifier.create(result)
            .expectNext(2, 4)
            .verifyComplete();
    }
}
```

`expectNext(2, 4)` verifies the data and order; `verifyComplete()` verifies the completion signal. If the diagram predicts an error, use `expectError(...)` or `expectErrorMatches(...)` to verify the error type. For time-based pipelines, `StepVerifier.withVirtualTime` enables testing timing milestones without waiting for a real wall clock to run through delays; in that case, create the Publisher inside the supplier passed to the verifier so the virtual scheduler is applied properly.

## Common mistakes when reading diagrams

**Treating drawn spacing as exact duration.** Unless there is a time scale or legend, length represents only relative relationships.

**Treating blank space as a null value.** Blank space usually means no element was emitted at that position, for instance because `filter` dropped an element.

**Confusing `|` with `X`.** `|` is normal completion; `X` is termination due to error. These two signals are mutually exclusive within a single subscription.

**Confusing cancellation with completion.** `cancel` is a request sent from Subscriber to upstream. `onComplete` is a signal sent by the Publisher to the Subscriber. An operator like `take` can complete downstream while simultaneously cancelling upstream.

**Assuming a terminated line means the source emitted all its data.** A downstream line can terminate early due to `take`, timeout, or cancellation. Identify which line is being drawn and which side the signal comes from.

**Inferring parallelism or backpressure from a diagram that does not show them.** Basic marble diagrams describe elements and time. To conclude anything about schedulers, thread count, or `request(n)` demand, corresponding symbols or details are required.

## Self-check

1. On a diagram, the source emits `(A)`, `(B)`, `(C)` followed by `|`. What does the Subscriber receive and how does the stream terminate?
2. A `filter` diagram has blank space where an input element was dropped. Why does that blank space not represent `null`?
3. If the source line continues with `(C)` and `(D)` while the `take(2)` line already has `|`, what happens to the upstream subscription?
4. Distinguish two diagrams ending with `|` and `X`. Which signal can the Subscriber expect in each case?
5. Two sources A and B are combined with `merge`. Why is the interleaved order in the diagram not a guarantee of a fixed order across all runs?
6. A horizontal line has no marbles and no terminal symbol yet. Can we conclude the Publisher has completed? Why?

When you can read data, timeline, and terminal signals together on the same diagram, you can predict the behavior of Reactor operators, recognize the difference between completion and cancellation, and translate those predictions into meaningful pipeline tests.
