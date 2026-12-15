# Integrator Processes Elements and Pushes Results Downstream

In the Stream API, **Integrator** is the component that receives each element from a Gatherer's input stream, processes that element, and can send results to the next stage. A single Integrator invocation may emit zero results, one result, or multiple results. It also decides whether the Gatherer continues accepting input elements or stops early.

The Gatherer API was standardized in Java 24 via JEP 485. Java 22 and Java 23 had preview versions of this API, but new code should use the stable API from Java 24 onward. This article focuses on the current contract of Integrator, Downstream, and how they coordinate with state, combiner, and finisher.

## 1. Position of Integrator in a Stream Pipeline

A Gatherer is an intermediate operation: it receives elements from upstream, performs a transformation, and passes results downstream. Upstream is the part of the pipeline before the Gatherer; downstream is the part of the pipeline after the Gatherer.

    Source
      |
      v
    Upstream operations
      |
      v
    Gatherer
      |
      +-- Integrator receives one element T
      |       |
      |       +-- reads/updates state A
      |       |
      |       +-- Downstream.push(R) zero, one, or many times
      |       |
      |       +-- returns boolean to continue or stop receiving input
      |
      v
    Downstream operations
      |
      v
    Terminal operation

A Gatherer is described by three generic types:

    Gatherer<T, A, R>

| Type | Role |
|---|---|
| T | Element type received by the Integrator from upstream |
| A | Internal state type, which may be mutable; may be stateless |
| R | Element type sent by the Gatherer downstream |

The core signature of Integrator:

    boolean integrate(
            A state,
            T element,
            Gatherer.Downstream<? super R> downstream
    );

Integrator is a functional interface, so it can be written as a lambda or method reference. The three parameters represent the current state, the input element being processed, and the port for sending results to the next stage.

## 2. The Three Parameters of integrate

### State

The **state** parameter is the private state area that a Gatherer uses to remember information between element processing steps. For example:

- A counter of elements received so far.
- A HashSet storing keys already seen to remove duplicates.
- A temporary list to group elements into batches.
- An accumulated value for computing a running total.

If the Gatherer needs no state, type A is typically **Void**. If mutable state is needed, the state is created by the initializer and passed back to subsequent Integrator calls within the same processing branch.

Do not store state in static variables or shared mutable variables outside the Gatherer. Owning state inside the Gatherer keeps executions independent and supports the partitioning model during parallel execution.

### Element

The **element** parameter is an element T that upstream has just delivered. The Integrator can:

- Inspect element and skip it.
- Transform element into a value R.
- Update state based on element.
- Use element together with state to decide whether to emit a result.
- Produce multiple R results from a single T element.

The Integrator is not required to emit the input element itself. T and R can be different types—for example, receiving a CSV line as a String and emitting Record objects.

### Downstream

The **downstream** parameter is the port for sending results to the next step in the pipeline. Its most important method is:

    boolean push(R element)

In the Integrator signature, Downstream has type **Downstream<? super R>**, so it accepts result values of type R. You can call push multiple times inside a single integrate call to emit multiple results.

Do not instantiate or replace Downstream yourself. It is an object provided by the Stream API to connect to the next operation.

## 3. A Single integrate Call Can Emit 0, 1, or Many Results

The Integrator controls the number of outputs by how many times it calls **downstream.push(...)**.

| Behavior | Implementation | Outcome |
|---|---|---|
| Emit no result | Do not call push | Input element is filtered out or held inside state |
| Emit one result | Call push once | One input produces one output |
| Emit many results | Call push multiple times | One input expands into multiple outputs |

The following code snippets are declarations that can be placed in the same Java class. They use these imports:

    import java.util.HashSet;
    import java.util.List;
    import java.util.Locale;
    import java.util.Objects;
    import java.util.Set;
    import java.util.function.Function;
    import java.util.stream.Gatherer;
    import java.util.stream.Stream;

### Emitting no result: filtering elements

The following example forwards only even numbers downstream:

    Gatherer<Integer, Void, Integer> evenNumbers =
            Gatherer.of((Void state,
                         Integer element,
                         Gatherer.Downstream<? super Integer> downstream) -> {
                if (element % 2 != 0) {
                    return true;
                }
                return downstream.push(element);
            });

    List<Integer> result = Stream.of(1, 2, 3, 4, 5, 6)
            .gather(evenNumbers)
            .toList();

The result is **[2, 4, 6]**. For odd numbers, the Integrator does not call push, but returns true because it still wants to receive the next element. For even numbers, it forwards the value downstream and returns the exact status reported by push.

This is only an example to understand Integrator. In application code, if you only need to filter by a Predicate, **Stream.filter(...)** is simpler and easier to read.

### Emitting one result: transforming elements

Example converting each string to uppercase:

    Gatherer<String, Void, String> uppercase =
            Gatherer.of((Void state,
                         String element,
                         Gatherer.Downstream<? super String> downstream) ->
                    downstream.push(element.toUpperCase(Locale.ROOT)));

    List<String> names = Stream.of("java", "stream", "gatherer")
            .gather(uppercase)
            .toList();

The result is **[JAVA, STREAM, GATHERER]**. Each input String element produces exactly one output String element. When only a one-to-one mapping is needed, **Stream.map(...)** remains the better choice.

### Emitting many results: splitting a line into tokens

The following example receives lines containing comma-separated words. The Integrator splits each line, discards empty tokens, and pushes each token downstream:

    static Gatherer<String, Void, String> splitTokens() {
        return Gatherer.of((Void state,
                            String line,
                            Gatherer.Downstream<? super String> downstream) -> {
            for (String part : line.split(",")) {
                String token = part.strip();
                if (!token.isEmpty() && !downstream.push(token)) {
                    return false;
                }
            }
            return true;
        });
    }

    List<String> tokens = Stream.of(
                    "java, streams",
                    "gatherers,,integrator")
            .gather(splitTokens())
            .toList();

The result is **[java, streams, gatherers, integrator]**. One input can emit multiple outputs; an input containing only empty tokens may emit no output at all.

When downstream does not accept more elements, push returns false. The Integrator exits the loop and returns false so that upstream also stops sending new elements. This is an important point when a transformation can emit multiple results.

## 4. Two Different Booleans: push and integrate

Both **Downstream.push(...)** and **Integrator.integrate(...)** return boolean, but they control two opposite directions.

| Method | Meaning of true | Meaning of false |
|---|---|---|
| downstream.push(result) | Downstream can still accept more results | Downstream rejects further results |
| integrate(state, element, downstream) | Gatherer wants to continue receiving input | Gatherer stops receiving input from upstream |

You can visualize the information flow as follows:

    Upstream -- element --> Integrator
                                |
                                | downstream.push(result)
                                v
                            Downstream
                                |
                                | push returns false if accepting no more
                                v
    Upstream <-- integrate returns false to stop receiving input

If an Integrator emits one result per input, the standard implementation returns the result of push directly:

    return downstream.push(mappedValue);

If an Integrator skips an input while wanting to continue, it returns true:

    if (shouldSkip(element)) {
        return true;
    }

    return downstream.push(convert(element));

If one input produces multiple outputs, check the result of every push call:

    for (R output : outputs) {
        if (!downstream.push(output)) {
            return false;
        }
    }
    return true;

Do not ignore the boolean from push and always return true. Once downstream has rejected results, continuing to compute and send more outputs wastes resources, and the Integrator fails to propagate the stop signal upstream.

Once an Integrator returns false, it has declared it will not accept further input. Do not design logic where a subsequent call returns true. Under the Gatherer contract, after an Integrator returns false, the operation is treated as having no more elements to deliver to that Integrator.

## 5. Downstream.push and isRejecting

Downstream provides two ways to observe capacity to receive results:

    boolean push(R element)
    boolean isRejecting()

**push(element)** both sends a result and indicates whether downstream can accept more results. Once push returns false, subsequent push calls on the same Downstream will also return false.

**isRejecting()** checks whether downstream is already known not to want more elements. This is a best-effort check. If it returns true, the rejecting state will not revert to false on the same instance; if it returns false, there is no guarantee that downstream will always accept the next result.

While an Integrator is being invoked, downstream is usually not yet in a rejecting state. When an Integrator pushes results, it should use the boolean from push to propagate the stop signal. In a finisher, checking isRejecting can be useful before performing an expensive computation or emitting a batch of final results.

Do not retain a reference to Downstream for use after the integrate or finisher method finishes. Also do not pass Downstream to another thread. The API requires that Gatherers only use state and Downstream during the corresponding method invocation; Downstream is not a thread-safe shared sink.

## 6. Stateful Integrator: Deduplicating Elements by Key

The following example keeps only the first element with a given key. The state is a Set containing keys already encountered:

    static <T, K> Gatherer<T, Set<K>, T> distinctBy(
            Function<? super T, ? extends K> keyExtractor) {
        Objects.requireNonNull(keyExtractor);

        return Gatherer.ofSequential(
                HashSet::new,
                (Set<K> seen,
                 T element,
                 Gatherer.Downstream<? super T> downstream) -> {
                    K key = keyExtractor.apply(element);
                    if (!seen.add(key)) {
                        return true;
                    }
                    return downstream.push(element);
                });
    }

    List<String> unique = Stream.of(
                    "Java", "STREAMS", "java", "Gatherer")
            .gather(distinctBy(value -> value.toLowerCase(Locale.ROOT)))
            .toList();

The result is **[Java, STREAMS, Gatherer]**. The Set stores keys already seen; if the key is a duplicate, the Integrator skips the element and returns true to continue. If the key is new, the element is sent downstream and the result of push determines whether to continue receiving input.

The example uses **Gatherer.ofSequential(...)** because the Set is updated in encounter order and there is no combiner to merge states from multiple partitions. This Gatherer operation processes sequentially; other operations before and after it in a parallel stream can still execute in parallel as orchestrated by the Stream API.

## 7. How Integrator Cooperates with Other Gatherer Components

An Integrator does not work in isolation. A Gatherer can be constructed from four functions:

| Component | Role |
|---|---|
| Initializer | Creates initial state A |
| Integrator | Receives each element T, updates state, and may emit results R |
| Combiner | Merges two states when the Gatherer is executed in parallel |
| Finisher | Emits remaining results after upstream finishes |

For a stateless Gatherer, you can use the **Gatherer.of(integrator)** factory. With state and no need for parallel support, use **Gatherer.ofSequential(initializer, integrator)**. With state that can be merged properly, use the **Gatherer.of(initializer, integrator, combiner, finisher)** overload.

The finisher also receives Downstream to emit results. For example, the Integrator may simply add elements to a buffer; when upstream finishes, the finisher iterates over the buffer and calls push. Inside the finisher, check the boolean from push or isRejecting to stop emitting results if downstream does not accept more.

### Rules for parallel execution

If a Gatherer has a valid combiner, the Stream API can split input into partitions. Each partition has its own state; the Integrator processes elements of that partition, and then the combiner merges the states. This does not mean the Integrator is allowed to share a single mutable state across threads.

If there is no semantically correct way to merge states, use a sequential Gatherer. Do not assume that an Integrator processing one partition can see another partition's state. Also do not use mutable static variables or a shared Downstream to exchange results across threads.

The Integrator receives inputs as orchestrated by the Gatherer implementation. For streams with an encounter order, preserve order if the algorithm requires it. Gatherers with order-dependent logic usually need a sequential design or a specialized combiner; do not add a combiner just to enable parallelism if you cannot prove correctness.

## 8. Greedy Integrator

The API also includes **Gatherer.Integrator.Greedy**, a subtype of Integrator. A Greedy Integrator commits to never deciding to stop early on its own. It only propagates downstream's refusal to accept more results via its return value; if it emits no results, it returns true.

Example of a one-to-one mapping Greedy Integrator:

    Gatherer.Integrator.Greedy<Void, String, String> uppercaseIntegrator =
            Gatherer.Integrator.ofGreedy(
                    (Void state,
                     String element,
                     Gatherer.Downstream<? super String> downstream) ->
                            downstream.push(element.toUpperCase(Locale.ROOT)));

    Gatherer<String, Void, String> uppercaseGatherer =
            Gatherer.of(uppercaseIntegrator);

Marking an Integrator as Greedy is a behavioral contract, not an arbitrary optimization toggle. Do not use ofGreedy if your logic can return false due to its own condition, such as reaching a result limit, encountering a sentinel marker, or detecting invalid data that requires stopping all of upstream. When unsure, use a regular Integrator.

## 9. Common Mistakes When Writing an Integrator

| Mistake | Consequence | Fix |
|---|---|---|
| Always returning true after push | Ignores downstream signal rejecting further results | Return boolean from push or stop when push returns false |
| Emitting multiple outputs without checking every push | Continues computing and sending data no longer accepted | Check push inside the loop and return false immediately when needed |
| Returning false when only skipping one element | Stops the entire Gatherer even though useful input remains | Return true when skipping an input while wanting to continue |
| Using Integrator.ofGreedy for logic that can self-short-circuit | Violates the Greedy contract and can break optimizations | Use a regular Integrator |
| Saving Downstream in a field or passing it to another thread | Violates lifecycle and thread-safety rules | Only use Downstream within the provided invocation |
| Using shared mutable state across multiple streams | Causes state leakage and race conditions | Create state via initializer for each execution |
| Writing a Gatherer for simple map/filter operations | More complex code than built-in APIs | Use Stream.map, filter, or flatMap |
| Using a stateful Gatherer without a combiner in parallel mode | Cannot merge state properly | Choose ofSequential or design a combiner with clear semantics |

## 10. When Should You Write a Custom Integrator?

A Gatherer is suitable when you need a complex intermediate operation that standard operations cannot express clearly. For example:

- One input produces multiple outputs and must stop immediately when downstream stops accepting.
- State must be maintained between elements, such as deduplicating by key or grouping according to custom rules.
- Data must be buffered and results emitted when a condition is met or when upstream finishes.
- Multiple processing steps need to be combined into a single operation with a clear domain name.

Do not use Gatherer to replace map, filter, or flatMap just because you can. Familiar Stream APIs are shorter, easier to optimize, and easier to understand. Only use a custom Integrator when state, output cardinality, short-circuiting, or group-based processing logic truly requires it.

## 11. API Status and Compatibility

| Version | JEP | Gatherer API Status |
|---|---|---|
| Java 22 | JEP 461 | First preview |
| Java 23 | JEP 473 | Second preview |
| Java 24 | JEP 485 | Standardized API |
| Java 25 and later | Java SE API | Use Gatherer, Integrator, and Downstream without enabling preview |

The examples in this article use the API stabilized since Java 24. For projects on Java 23, either upgrade the JDK or keep preview flags only on intentional experimental branches; do not configure old preview flags as defaults for modern applications.

## 12. References

1. [Oracle Java SE 27 — Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — signature of integrate, state, element, and boolean return value.
2. [Oracle Java SE 27 — Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — push, isRejecting, and output rejection rules.
3. [Oracle Java SE 27 — Gatherer.Integrator.Greedy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html) — contract of Greedy Integrator.
4. [Oracle Java SE 27 — Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — initializer, integrator, combiner, finisher model and execution rules.
5. [Oracle Java SE 27 — Stream.gather](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — position of Gatherer in a Stream pipeline.
6. [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — API standardized in Java 24.
7. [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — Java 23 preview stage.
8. [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in Java 22.
9. [Dev.java — The Gatherer API](https://dev.java/learn/api/streams/gatherers/) — guide to integrating elements, Downstream, short-circuiting, and Greedy Integrators.
