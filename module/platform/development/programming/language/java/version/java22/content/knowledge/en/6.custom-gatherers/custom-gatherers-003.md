# Emitting Zero, One, or Multiple Output Elements via Downstream.push

**Gatherer** is an intermediate operation of the Stream API that allows a single input element to produce zero, one, or multiple output elements. In a custom Gatherer, the **integrator** function receives each element and uses **Gatherer.Downstream.push(...)** to pass results to the next stage of the pipeline.

Stream Gatherers appeared as a preview feature in Java 22 via JEP 461, continued in preview in Java 23, and became a stable API starting in Java 24 via JEP 485. The examples in this article use the final API in **java.util.stream**, running directly on JDK 24 and later, including JDK 25 LTS and JDK 27; preview does not need to be enabled.

## 1. Downstream is the next stage of the pipeline

A Gatherer transforms an input stream into an output stream. The results it emits are passed to the next operation, such as **map**, **filter**, **limit**, or a terminal operation.

In the integrator, the **downstream** parameter has type **Gatherer.Downstream**. Call **downstream.push(value)** to send an element to the next stage:

~~~java
downstream.push(result);
~~~

A single integrator invocation can:

- Not call **push**: the input element produces no output.
- Call **push** once: one input element produces one output element.
- Call **push** multiple times: one input element produces multiple output elements.

Gatherer therefore supports multiple transformation shapes: one-to-one, one-to-many, many-to-one, and many-to-many. Intermediate state allows an input element to affect the output of subsequent elements.

## 2. Distinguishing the two boolean values

A common point of confusion is that both **Downstream.push(...)** and **Integrator.integrate(...)** return a boolean, yet the two values express two different things.

| Method | Returns true | Returns false |
|---|---|---|
| **downstream.push(element)** | Downstream accepted the element and can still accept more | Downstream will accept no more elements |
| **integrate(state, element, downstream)** | The Gatherer wants to continue receiving the next input element | The Gatherer stops consuming input, i.e., short-circuiting |

Practical rules:

1. If no output is emitted for the current element, the integrator usually returns **true** to process the next input element.
2. If you call **push** and receive **false**, stop emitting further output immediately and return **false** from the integrator.
3. If you finish emitting one or more outputs and downstream still accepts more, return **true** to continue.

Example Gatherer that emits only even numbers; odd numbers do not call **push**:

~~~java
static Gatherer<Integer, ?, Integer> evenOnly() {
    return Gatherer.<Integer, Integer>of(
            Gatherer.Integrator.<Void, Integer, Integer>of(
                    (unused, element, downstream) -> {
                        if (element % 2 != 0) {
                            return true;
                        }
                        return downstream.push(element);
                    }
            )
    );
}
~~~

Once downstream has returned **false**, subsequent **push** calls will also return **false**. Do not ignore the return value of **push**, because the Gatherer could continue working on input even though the next stage has stopped accepting data.

## 3. Example of a Gatherer emitting zero, one, or multiple elements

You can define a Gatherer that repeats each input element a configurable number of times. The same implementation illustrates all three cases: emitting zero times, emitting once, and emitting multiple times.

~~~java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

class RepeatGatherer {
    static <T> Gatherer<T, ?, T> repeat(int copies) {
        if (copies < 0) {
            throw new IllegalArgumentException("copies must be >= 0");
        }

        return Gatherer.<T, T>of(
                Gatherer.Integrator.<Void, T, T>of(
                        (unused, element, downstream) -> {
                            for (int i = 0; i < copies; i++) {
                                if (!downstream.push(element)) {
                                    return false;
                                }
                            }
                            return true;
                        }
                )
        );
    }

    public static void main(String[] args) {
        System.out.println(
                Stream.of("A", "B").gather(repeat(0)).toList()
        );

        System.out.println(
                Stream.of("A", "B").gather(repeat(1)).toList()
        );

        System.out.println(
                Stream.of("A", "B").gather(repeat(3)).toList()
        );
    }
}
~~~

Output:

~~~text
[]
[A, B]
[A, A, A, B, B, B]
~~~

Explanation:

- **repeat(0):** the loop does not run, and the integrator does not call **push**. Each input produces 0 output elements, yet the integrator still returns **true** to process the next input.
- **repeat(1):** each input calls **push** once, creating a one-to-one relationship.
- **repeat(3):** each input calls **push** three times, creating a one-to-many relationship.
- If downstream stops accepting data, **push** returns **false**; the integrator stops the loop and returns **false** to stop consuming input.

This Gatherer has no state, so it uses the **Gatherer.of(integrator)** overload with state type **Void**. This is a stateless Gatherer, and this factory method supports parallel evaluation.

## 4. Practical example: one line of text produces multiple words

A line of text may contain zero, one, or multiple words. The following Gatherer splits each line into words and emits each word downstream:

~~~java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

class WordGatherer {
    static Gatherer<String, ?, String> words() {
        return Gatherer.<String, String>of(
                Gatherer.Integrator.<Void, String, String>of(
                        (unused, line, downstream) -> {
                            if (line.isBlank()) {
                                return true;
                            }

                            for (String word : line.strip().split("\\s+")) {
                                if (!downstream.push(word)) {
                                    return false;
                                }
                            }

                            return true;
                        }
                )
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(
                    "Java 22",
                    "",
                    "Custom Gatherer"
                )
                .gather(words())
                .toList();

        System.out.println(result);
    }
}
~~~

Output:

~~~text
[Java, 22, Custom, Gatherer]
~~~

In this example:

- The line **"Java 22"** emits two elements: **"Java"** and **"22"**.
- The blank line does not call **push**, so it emits 0 elements.
- The line **"Custom Gatherer"** emits two elements.
- The Gatherer holds no state between lines, because each line is processed independently.

When an input has one word, the loop calls **push** only once. Thus, the same processing logic supports 0, 1, and multiple results per input element.

In cases where you only need to split a string into a substream, **flatMap** may be a more concise choice. A custom Gatherer is useful when you need to combine multi-element emission with state, short-circuit logic, or custom emission rules.

## 5. Stopping emission when downstream needs no more data

Downstream can refuse to accept more elements when a subsequent operation already has enough results. For example, **limit(3)** needs only three output elements.

~~~java
import java.util.stream.Stream;

class WordLimitExample {
    public static void main(String[] args) {
        var result = Stream.of(
                    "one two three",
                    "four five"
                )
                .gather(WordGatherer.words())
                .limit(3)
                .toList();

        System.out.println(result);
    }
}
~~~

Output:

~~~text
[one, two, three]
~~~

Once downstream has received three elements, the next **push** call can return **false**. The integrator in WordGatherer checks that result, breaks out of the loop, and returns **false**. The Gatherer therefore does not continue splitting the remaining words or consuming additional input lines.

This signal propagation allows downstream short-circuiting operations to cooperate with the Gatherer. It is especially useful when upstream is a large or infinite stream.

### isRejecting() for early checking

**downstream.isRejecting()** indicates whether downstream is already known not to want more data. This method can be used to avoid unnecessary work:

~~~java
if (downstream.isRejecting()) {
    return false;
}
~~~

This is a best-effort check. If it returns **true**, downstream is known to be rejecting further data. If it returns **false**, that does not guarantee downstream will keep accepting every subsequent push. Therefore, you must still check the boolean returned by **push**.

## 6. Emitting output in the finisher

Not all results are emitted immediately when an integrator receives an element. With a stateful Gatherer, the integrator can accumulate data and then emit the final results in the **finisher**.

The following example groups input into fixed-size batches. When enough elements are collected, the integrator emits a batch. When upstream ends, the finisher emits the final batch if elements remain that do not fill a full batch.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;

class BatchGatherer {
    static <T> Gatherer<T, ArrayList<T>, List<T>> batchesOf(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }

        return Gatherer.<T, ArrayList<T>, List<T>>ofSequential(
                ArrayList::new,

                Gatherer.Integrator.<ArrayList<T>, T, List<T>>of(
                        (state, element, downstream) -> {
                            state.add(element);

                            if (state.size() < batchSize) {
                                return true;
                            }

                            List<T> batch = new ArrayList<>(state);
                            state.clear();

                            return downstream.push(batch);
                        }
                ),

                (state, downstream) -> {
                    if (!state.isEmpty() && !downstream.isRejecting()) {
                        downstream.push(new ArrayList<>(state));
                    }
                }
        );
    }
}
~~~

Usage:

~~~java
import java.util.stream.Stream;

class BatchExample {
    public static void main(String[] args) {
        var batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
                .gather(BatchGatherer.batchesOf(3))
                .toList();

        System.out.println(batches);
    }
}
~~~

Output:

~~~text
[[1, 2, 3], [4, 5, 6], [7]]
~~~

In this Gatherer:

- The initial elements of a batch are only stored in **state**, with no output emitted yet.
- Once state reaches **batchSize**, the integrator creates a copy of the batch, clears state, and calls **push** once.
- If input ends before a batch is full, the finisher emits the remainder via **push**.
- **ofSequential(...)** is used because the example provides no combiner; this Gatherer is evaluated sequentially.

The finisher also uses the same **Downstream** and can emit zero, one, or multiple elements. The finisher is not a place to continue reading upstream; it only processes the remaining state after input has ended.

## 7. Creating a Gatherer with factory methods

You do not always need to create a separate class that implements **Gatherer**. The interface provides factory methods to define a Gatherer using lambdas:

| Factory method | Use case |
|---|---|
| **Gatherer.of(integrator)** | Stateless Gatherer; can run in parallel |
| **Gatherer.of(integrator, finisher)** | Stateless Gatherer with an end-of-stream action |
| **Gatherer.of(initializer, integrator, combiner, finisher)** | Stateful Gatherer with a combiner to support parallel evaluation |
| **Gatherer.ofSequential(initializer, integrator)** | Stateful Gatherer that runs only sequentially |
| **Gatherer.ofSequential(initializer, integrator, finisher)** | Sequential stateful Gatherer with end-of-stream state handling |

**Integrator.of(...)** creates an integrator that can actively short-circuit by returning **false**. If you are certain the integrator always wants to consume all input and only needs to forward the downstream signal from **push**, you can use **Integrator.ofGreedy(...)**. Do not use a greedy integrator for logic that needs to stop input on its own under custom conditions.

## 8. Notes on state, finisher, and parallel evaluation

A Gatherer is described by three types:

- **T:** input element type.
- **A:** intermediate state type managed by the Gatherer.
- **R:** output element type.

When a Gatherer has state, **initializer** creates a new state for an evaluation or a partition. Do not share a single mutable state across independent executions.

When running in parallel, **combiner** merges two intermediate states. Provide a combiner only when you can properly combine the results of two partitions according to the Gatherer's semantics. If a correct merge cannot be defined, use **ofSequential(...)**.

Important rules:

- The state passed to integrator, combiner, and finisher must have been created by initializer or combiner.
- After a state has been passed to combiner or finisher, do not reuse that state in integrator.
- Do not retain references to state or **Downstream** longer than the execution of the method that receives them.
- If the integrator returns **false**, input consumption stops there; subsequent processing must not assume it will receive all data as if the entire stream ran to completion.
- The finisher can emit end-of-stream output, but if downstream has already short-circuited, that final output may not be forwarded.

For a Gatherer that emits multiple elements, pay close attention to order. If one input produces multiple outputs, emit them in the desired order before moving to the next input. When using parallel evaluation, the combiner must preserve the semantics and encounter order required by the application.

## 9. When should you use Downstream.push?

| Requirement | Implementation approach |
|---|---|
| Skip some inputs | Do not call **push**, return **true** to read the next input |
| Transform each input into one output | Call **push** once |
| One input produces multiple outputs | Call **push** in a loop; stop if **false** is returned |
| Accumulate multiple inputs before emitting output | Store in state, emit with **push** when conditions are met |
| Emit remaining data when upstream ends | Use finisher and **push** |
| Stop when downstream needs no more | Check the result of **push** and return **false** from the integrator |
| No valid combiner for state | Choose **Gatherer.ofSequential(...)** |

A custom Gatherer is suitable when you need a stateful intermediate transformation or one that emits varying numbers of outputs per input. If you only need common operations, prefer built-in operations like **map**, **filter**, **flatMap**, or **Gatherers**. Standard APIs are easier to read and avoid having to manage Gatherer rules yourself.

## Official References

- [JEP 461 — Stream Gatherers (Preview)](https://openjdk.org/jeps/461): first preview in JDK 22.
- [JEP 473 — Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473): second preview round in JDK 23.
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): API finalized in JDK 24.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): state, integrator, combiner, finisher, and factory methods.
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): semantics of integrate and Integrator.of/ofGreedy.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): push, return values, and isRejecting.
- [Stream Gatherers — Java 24 Core Libraries Guide](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html): custom Gatherer examples and how components work together.
