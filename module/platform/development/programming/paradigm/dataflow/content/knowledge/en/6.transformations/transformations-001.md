# Mapping Values with `map`

In **dataflow** programming, data is passed between processing nodes through graph edges. **`map`** is the fundamental transformation: it takes an element, applies a mapping function to that element, and produces a corresponding output value. If the source emits multiple elements, the same transformation is applied repeatedly to each element.

For example, an order contains an order ID, quantity, and unit price. A `map` operation can transform that order into a record containing the order ID and line total. Each order is transformed independently, without waiting for the total revenue of other orders.

This lesson belongs to the **Transformations** chapter of the `DATAFLOW_PROGRAMMING` module. We will connect the meaning of `map` in a dataflow graph with pipeline design, scheduling, backpressure, distributed processing, and common implementation styles: Java `Stream`, `CompletableFuture`, and Reactive Streams libraries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the semantics of `map` as a function `f: A → B` and the one-to-one relationship for successfully processed elements.
2. Distinguish `map` from `filter`, `flatMap`, `reduce`, `groupBy`, and Java's `Map<K,V>` data structure.
3. Design pipelines consisting of multiple mapping operations, choose input/output types, and preserve data provenance information when needed.
4. Use `Stream.map` and `CompletableFuture.thenApply`, and accurately interpret `map` semantics in Reactive Streams.
5. Analyze purity, ordering, parallelizability, errors, retries, duplicate data, and backpressure.
6. Write tests to verify transformation correctness in practical scenarios.

## 2. Mathematical Model and Semantics

### 2.1. A Function Applied to Each Element

Given a function:

\[
f: A \rightarrow B
\]

For a sequence of values `[a₁, a₂, …, aₙ]`, the ideal mapping is:

\[
\operatorname{map}(f,[a_1,\ldots,a_n])
=[f(a_1),\ldots,f(a_n)]
\]

If `f` processes every element successfully and returns a value, each input produces **exactly one output**. The number of elements remains unchanged, while the type and content may change.

Example `f(x) = x × 10`:

| Input | Transformation | Output |
| ---: | --- | ---: |
| 2 | `map(x → x × 10)` | 20 |
| 5 | `map(x → x × 10)` | 50 |
| 8 | `map(x → x × 10)` | 80 |

~~~mermaid
flowchart LR
    A["Source: 2, 5, 8"] --> M["map: x × 10"]
    M --> B["Sink: 20, 50, 80"]
~~~

The diagram depicts a **logical operator**. The `map` node may be scheduled to run once per record, process in batches, or have multiple subtasks across partitions. The diagram does not specify the number of threads or execution machines.

### 2.2. One-to-One Is the Contract of the Success Path

Carefully interpret the statement "`map` does not change the number of elements":

- If the function returns normally, one input produces one output.
- If the function throws an exception, the pipeline may stop with an error or route the element to an error branch, depending on the framework.
- If the subscription is cancelled midway, not all inputs are guaranteed to be processed.
- If the source sends duplicate records, `map` applies to each delivery and can also produce duplicate outputs.

Therefore, `map` **does not guarantee on its own** that every initial element always reaches the sink under all conditions of errors, retries, cancellations, or disconnections.

### 2.3. The Output Can Have a Completely Different Type

Some common mappings:

| Function | Input → Output Types | Purpose |
| --- | --- | --- |
| `Integer::toString` | `Integer → String` | Convert to text |
| `String::trim` | `String → String` | Normalize whitespace |
| `order → order.id()` | `Order → String` | Extract attribute |
| `order → toAmount(order)` | `Order → AmountLine` | Create result record |
| `reading → toFahrenheit(reading)` | `ReadingC → ReadingF` | Convert units |
| `customer → toResponse(customer)` | `Customer → CustomerDto` | Convert to DTO |

Mutating the original object is not necessary. With immutable types like Java `record`, we typically create a new object and use it as the result.

## 3. Running Example: Transforming Orders into Revenue Lines

The input data has three orders:

| Order ID | Quantity | Unit Price (USD) | Amount (USD) |
| --- | ---: | ---: | ---: |
| `S-01` | 2 | 10.50 | 21.00 |
| `S-02` | 1 | 7.00 | 7.00 |
| `S-03` | 3 | 2.25 | 6.75 |

We define:

~~~text
Sale(id, quantity, unitPrice)
     |
     | map(toAmount)
     v
AmountLine(sourceId, amount)
~~~

With the formula:

\[
\text{amount}=\text{quantity}\times\text{unitPrice}
\]

~~~mermaid
flowchart LR
    A["Sale(S-01, 2, 10.50)"] --> M["map: toAmount"]
    M --> B["AmountLine(S-01, 21.00)"]
~~~

The transformation function uses only data already available in the order; each record can be processed independently. Keeping `sourceId` in the result helps trace back to the source record during audits or error investigation.

If we need to compute the **total revenue of 34.75 USD**, `map` must be followed by an aggregation operation such as `reduce/aggregate`. On its own, `map` only produces individual revenue lines.

~~~mermaid
flowchart LR
    SRC["Source: Sale"] --> VAL["Validate"]
    VAL --> M["map: Sale → AmountLine"]
    M --> R["reduce: sum amount"]
    R --> S["Sink: total 34.75"]
~~~

## 4. Distinguishing `map` from Other Transformations

| Operator | Typical Output Cardinality | Question Answered | Example |
| --- | --- | --- | --- |
| **`map`** | One input → one output on success | "What does this value become?" | Order → line amount |
| **`filter`** | One input → 0 or 1 | "Should this value be kept?" | Keep orders with positive quantity |
| **`flatMap`** | One input → 0, 1, or many | "What elements does this value expand into?" | Order → individual line items |
| **`reduce`/`aggregate`** | Many values → accumulated state/result | "How are these values combined?" | Total revenue |
| **`groupBy`/`keyBy`** | Route/group by key | "Which group does this value belong to?" | Group by date |
| **`join`** | Combine multiple sources | "Which records correspond to each other?" | Order + exchange rate |

A common confusion is calling Java's `Map<K,V>` the `map` operation in dataflow. `java.util.Map<K,V>` is a **key-value storage data structure**; the `map` operation is a **transformation operator**. The two concepts can be used together, but they are not synonymous.

### 4.1. `map` Differs from `flatMap`

Suppose we have two sublists:

~~~java
List<List<String>> data = List.of(
    List.of("A", "B"),
    List.of("C")
);

List<Integer> sizes = data.stream()
    .map(List::size)
    .toList(); // [2, 1]

List<String> items = data.stream()
    .flatMap(List::stream)
    .toList(); // [A, B, C]
~~~

`map(List::size)` produces two results from two lists. `flatMap(List::stream)` expands the inner elements, producing three results. Using `map(List::stream)` would yield a stream of streams, not yet flattened.

### 4.2. `map` Does Not Automatically Filter Out Invalid Elements

Example:

~~~java
List<String> values = List.of("12", "x", "5");

// Fails when encountering "x":
List<Integer> numbers = values.stream()
    .map(Integer::parseInt)
    .toList();
~~~

`map` does not mean "keep if convertible, drop if not". For potentially invalid data, an error policy must be designed: fail the pipeline, represent success/failure results explicitly, or split into an error branch.

One way to preserve information for each record is to map to a result type:

~~~java
sealed interface ParseResult permits Parsed, Rejected {}
record Parsed(int value) implements ParseResult {}
record Rejected(String source) implements ParseResult {}

static ParseResult parse(String text) {
    try {
        return new Parsed(Integer.parseInt(text));
    } catch (NumberFormatException ex) {
        return new Rejected(text);
    }
}
~~~

When using `map(YourClass::parse)`, each input string produces a `Parsed` or `Rejected`. Downstream decides how to handle those cases.

## 5. Java 17: Complete Example with `Stream.map`

The program below uses `BigDecimal` for decimal currency values, creates amount lines from a list of orders, and then computes the total. The code compiles standalone on Java 17.

~~~java
import java.math.BigDecimal;
import java.util.List;

public class OrderMappingExample {
    record Sale(String id, int quantity, BigDecimal unitPrice) {}
    record AmountLine(String sourceId, BigDecimal amount) {}

    static AmountLine toAmount(Sale sale) {
        if (sale.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive: " + sale.id()
            );
        }
        BigDecimal amount = sale.unitPrice().multiply(
            BigDecimal.valueOf(sale.quantity())
        );
        return new AmountLine(sale.id(), amount);
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("S-01", 2, new BigDecimal("10.50")),
            new Sale("S-02", 1, new BigDecimal("7.00")),
            new Sale("S-03", 3, new BigDecimal("2.25"))
        );

        List<AmountLine> lines = sales.stream()
            .map(OrderMappingExample::toAmount)
            .toList();

        System.out.println(lines);
        // [AmountLine[sourceId=S-01, amount=21.00],
        //  AmountLine[sourceId=S-02, amount=7.00],
        //  AmountLine[sourceId=S-03, amount=6.75]]

        BigDecimal total = lines.stream()
            .map(AmountLine::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Total: " + total); // Total: 34.75
    }
}
~~~

Here:

1. `sales.stream()` creates an element source from the list.
2. `map(OrderMappingExample::toAmount)` describes the transformation from `Sale` to `AmountLine`.
3. `toList()` is a terminal operation that consumes the stream and produces the result list.
4. `map(AmountLine::amount)` in the subsequent step extracts each amount.
5. `reduce(BigDecimal.ZERO, BigDecimal::add)` is the aggregation that combines multiple elements into a single value.

**`Stream.map` is a lazy intermediate operation**: constructing a pipeline with `map` does not necessarily execute the function immediately; the function is applied when the terminal operation consumes elements.

If `toAmount` throws an exception, the terminal `toList()` operation may fail. `map` does not automatically undo side effects that already occurred prior to the error.

## 6. `map` with `CompletableFuture`

`CompletableFuture<T>` represents **a single asynchronous result**, rather than a stream of multiple elements. `thenApply` is the mapping operation applied to a single result when the preceding stage completes successfully.

~~~mermaid
flowchart LR
    A["CompletableFuture<Sale>"] --> B["thenApply(toAmount)"]
    B --> C["CompletableFuture<AmountLine>"]
~~~

Standalone example:

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FutureMappingExample {
    record Sale(String id, int quantity, BigDecimal unitPrice) {}
    record AmountLine(String id, BigDecimal amount) {}

    static AmountLine toAmount(Sale sale) {
        return new AmountLine(
            sale.id(),
            sale.unitPrice().multiply(BigDecimal.valueOf(sale.quantity()))
        );
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Sale> input =
                CompletableFuture.supplyAsync(
                    () -> new Sale("S-01", 2, new BigDecimal("10.50")),
                    executor
                );

            CompletableFuture<AmountLine> output =
                input.thenApply(FutureMappingExample::toAmount);

            System.out.println(output.join());
            // AmountLine[id=S-01, amount=21.00]
        } finally {
            executor.shutdown();
        }
    }
}
~~~

If the preceding stage completes exceptionally, `thenApply` does not apply the function as on the success branch; the dependent future also completes exceptionally unless another error handler is attached.

**Do not equate `thenApply` with automatically running on a new thread.** The function may execute on the thread that completes the preceding stage or on another thread according to `CompletableFuture` execution rules. If you need to configure an executor for the dependent stage, see `thenApplyAsync(fn, executor)`.

### 6.1. When the Mapping Result Itself Is a Future

If the synchronous function has type `A → B`, use `thenApply`:

~~~java
CompletableFuture<B> mapped = future.thenApply(a -> f(a));
~~~

If the asynchronous function returns `CompletableFuture<B>`, use `thenCompose` to chain and flatten:

~~~java
CompletableFuture<B> composed = future.thenCompose(a -> fetchAsync(a));
~~~

If you use `thenApply(a -> fetchAsync(a))`, the result is `CompletableFuture<CompletableFuture<B>>`. `thenCompose` is the appropriate way to chain dependencies when the next step itself returns a future.

This is an example of **mapping a single asynchronous result**; it does not automatically provide backpressure or guarantee exactly-once processing for external business side effects.

## 7. Composing `map` Operations and Purity

### 7.1. Function Composition

Given two functions `f: A → B` and `g: B → C`, we have:

\[
\operatorname{map}(g,\operatorname{map}(f,X))
=\operatorname{map}(g\circ f,X)
\]

where `(g ∘ f)(x) = g(f(x))`, when the transformations have compatible semantics.

Example:

~~~java
List<String> labels = List.of("  an ", "Bình ", " chi")
    .stream()
    .map(String::trim)
    .map(s -> s.toUpperCase(java.util.Locale.ROOT))
    .map(s -> "USER: " + s)
    .toList();
// [USER: AN, USER: BÌNH, USER: CHI]
~~~

The three steps can be read as a pipeline: normalize whitespace → normalize uppercase → format label. A runtime may fuse operators to reduce overhead, but **one must not assume fusion is always safe** if functions have side effects, time dependencies, or different exception-handling behavior.

### 7.2. Prefer Pure, Deterministic Functions

A mapping function that is easy to reason about typically:

- Produces the same result for the same input and deterministic configuration.
- Does not mutate shared external variables.
- Does not directly write to a database, send emails, or invoke services with side effects.
- Returns a clearly typed value that is easy to test.

Appropriate example:

~~~java
String normalizeCode(String code) {
    return code.trim().toUpperCase(java.util.Locale.ROOT);
}
~~~

Conversely, the following style risks causing duplicate effects on retry:

~~~java
// Example illustrating what to avoid in a replayable map.
String mapAndWrite(String code) {
    auditService.write(code);  // side effect
    return code.trim();
}
~~~

`map` does not forbid side effects at the language level; however, if a record is reprocessed, `write` may be called again. When business side effects are needed, design appropriate sinks, idempotency keys, and transactions.

### 7.3. Mutable State Is a Trap

Consider a mapper incrementing a shared counter:

~~~java
int sequence = 0;

// Unsafe idea if multiple tasks run in parallel:
// map(order -> new TaggedOrder(++sequence, order))
~~~

Unsynchronized increments can cause nondeterministic ordering or lost updates. If keyed state is required, choose a runtime-supported operator/state store with clear consistency rules; do not treat mutable variables in a closure as a distributed state mechanism.

## 8. `map` and Processing Order

### 8.1. In an Ordered Java Stream

With a `List` source, `stream().map(...).toList()` preserves the corresponding element order when processing succeeds:

~~~java
List<Integer> result = List.of(3, 1, 2).stream()
    .map(x -> x * 10)
    .toList();
// [30, 10, 20]
~~~

With `parallelStream()` on a source that has encounter order, order-preserving terminal operations like `toList()` can still return results in source order. However, task execution itself may occur in a different order, and parallel `forEach` does not provide the same ordering guarantee.

### 8.2. In Distributed Systems

~~~text
Partition P0: S-01 ── slow map ──> AmountLine(S-01)
Partition P1: S-02 ── fast map ──> AmountLine(S-02)
~~~

If downstream receives results from multiple partitions, `S-02` may arrive before `S-01`, depending on merge and ordering policies. **A one-to-one relationship does not imply global ordering.**

Distinguish among:

- **Logic:** which function maps each record.
- **Scheduling:** which mapper runs first or concurrently.
- **Ordering:** in what order downstream is guaranteed to observe results.

When business logic requires ordering, use sequence/key fields and an appropriate ordering mechanism rather than inferring ordering from the `map` operator name.

## 9. `map` in Reactive Streams

Reactive Streams process multi-element streams over time. In libraries like Project Reactor, `map` performs a synchronous per-element transformation:

~~~java
// Requires Reactor library; Flux is not in Java SE.
import reactor.core.publisher.Flux;

Flux<Integer> output = Flux.just(2, 5, 8)
    .map(x -> x * 10); // 20, 50, 80 when subscribed/requested
~~~

In terms of relationships:

~~~mermaid
flowchart LR
    PUB["Publisher<A>"] --> MAP["map(f): A → B"]
    MAP --> SUB["Subscriber<B>"]
~~~

In Java SE's `java.util.concurrent.Flow`, there are `Publisher`, `Subscriber`, `Subscription`, and `Processor`, but **no built-in `Publisher.map(...)` method**. To perform mapping with plain `Flow`, you need an appropriate `Processor` or a Reactive Streams library that provides operators.

### 9.1. How Does Backpressure Affect `map`?

A Subscriber can signal demand for elements via `Subscription.request(n)`. With a synchronous 1:1 `map` in a library that properly supports backpressure, demand can propagate upstream according to how many elements downstream needs. However, concrete behavior also depends on:

- Whether the source respects demand.
- Whether operators before/after `map` buffer, prefetch, or switch schedulers.
- How much CPU, memory, or I/O the mapping function consumes.
- How the library propagates errors, cancels subscriptions, and handles fast producers.

`map` does not automatically throttle an external system that does not support demand. If the producer emits faster than the consumer, buffers can grow; monitor throughput, latency, queues, and runtime configuration.

### 9.2. Asynchronous Mapping Is a Different Case

If transforming a record requires an asynchronous HTTP or database call:

~~~text
Order → async lookup price → AmountLine
~~~

A synchronous `map` whose function returns `Future<Price>` typically produces **an element containing a future**, rather than waiting and returning `Price`. Reactive libraries typically use `flatMap`, `concatMap`, or dedicated async operators to flatten inner publishers/futures according to specific contracts.

You must decide concurrency limits, max in-flight requests, timeouts, retries, and ordering. `flatMap` should not be assumed to always preserve source order or output element count.

## 10. Errors, `null`, and Data Identity

### 10.1. Explicitly Define the Mapper Contract

Before implementing, answer:

1. What are the input and output types?
2. Which fields are required? Are `null` or missing values allowed?
3. Which errors can the function throw, and what does downstream do on error?
4. Must source ID or event timestamp be preserved for traceability?
5. Can calculations overflow or lose precision?
6. On retry, does the same data produce the same result and the same effects?

For example, for monetary data, `BigDecimal` is usually more appropriate than `double` for decimal arithmetic; rounding rules and scale must still be defined per requirements.

### 10.2. `null` Does Not Have the Same Semantics Across Libraries

Java `Stream.map` can produce `null` values in some cases; many Reactive Streams libraries such as Reactor **forbid emitting `null` elements**. Use an explicit result type, `Optional`, or an error stream when representing "no value", rather than assuming `null` can pass through every pipeline.

### 10.3. `map` Does Not Automatically Detect Duplicate Data

Suppose a broker delivers the same logical event twice:

~~~text
eventId=EV-42, amount=100  // delivery #1
eventId=EV-42, amount=100  // delivery #2
~~~

After `map(event -> event.amount())`, we may receive two `100` values. `map` does not know that those two values originated from the same `eventId`. If downstream sums both, the result may be wrong. Apply deduplication/idempotency by **event identifier**, or ensure appropriate stateful/processing guarantees. Do not automatically drop identical monetary amounts, because two distinct valid events can also have the same amount.

## 11. Performance, Optimization, and Operations

A mapper that only changes letter case is cheap; a mapper that decodes images, hashes large payloads, or makes network calls can be expensive. Measure actual cost before optimizing.

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| High CPU in `map` | Heavy computation, too few partitions | CPU, time per record, parallelism |
| Increasing latency | Blocking I/O, slow downstream | Per-stage latency, scheduler, timeout |
| Increasing memory | Large object allocation or excessive buffering | Allocations, queues, prefetch, backpressure |
| Different results after replay | Reading clock, randomness, mutable state, or external API | Determinism, side effects, configuration data |
| Out-of-order output | Merging partitions, async processing | Ordering by key/sequence |
| Duplicate records | Retries or redeliveries | Dedup ID, checkpoint, and idempotent sink |
| Loss of provenance | Mapper drops ID, version, or metadata | Preserve required lineage in output |

A runtime may **fuse/chain** consecutive operators to reduce overhead, but optimizations must preserve semantics—especially regarding errors, ordering, state, and side effects. Optimizing CPU in `map` will not resolve a database or network bottleneck if that is the slow component.

## 12. Hands-On Exercise

A pipeline receives sensor records:

| `sensorId` | `eventId` | Temperature °C |
| --- | --- | ---: |
| `T-01` | `E-101` | 0.0 |
| `T-02` | `E-102` | 20.0 |
| `T-03` | `E-103` | 30.5 |
| `T-02` | `E-102` | 20.0 (redelivery) |

Requirement: convert to Fahrenheit:

\[
F=C\times \frac{9}{5}+32
\]

Tasks:

1. Define input `ReadingC` and output `ReadingF`, preserving `sensorId` and `eventId`.
2. Draw the graph `source → map(toFahrenheit) → sink`; explain why `map` produces one output per successful delivery.
3. Compute the four output values and determine the number of **unique logical events**.
4. Write Java `Stream.map` code to transform the list of records while preserving order.
5. If fetching sensor data requires a slow 500 ms API call, analyze concurrency, timeouts, and backpressure.
6. If a temperature value is the string `"unknown"`, propose a way to retain error information without turning it into `0°C`.

Implementation hint:

~~~java
record ReadingC(String sensorId, String eventId, double temperatureC) {}
record ReadingF(String sensorId, String eventId, double temperatureF) {}

static ReadingF toFahrenheit(ReadingC reading) {
    return new ReadingF(
        reading.sensorId(),
        reading.eventId(),
        reading.temperatureC() * 9.0 / 5.0 + 32.0
    );
}
~~~

**Reference answer:** four deliveries produce four results `32.0°F`, `68.0°F`, `86.9°F`, `68.0°F`. However, there are only **three unique `eventId`s**. If downstream needs to count each logical event once, duplicate deliveries must be filtered by ID; do not apply `distinct` on temperature, because different sensors can report the same value. For invalid data, use an error branch or a `Success/Failure` type to preserve processing trace. Policies for `NaN`, infinity, precision, and rounding should also be specified when handling real measurements.

## 13. Summary

- **`map`** applies a function `A → B` to each element; on the success path, it normally has a **1 input → 1 output** relationship.
- **`filter`** selects/drops elements, **`flatMap`** flattens multi-element outputs, **`reduce/aggregate`** summarizes, and `java.util.Map<K,V>` is a data structure.
- Functions that are **pure, deterministic, and have clear types and error policies** are easier to test, parallelize, and replay.
- `Stream.map` transforms multiple elements in a Java Stream; `CompletableFuture.thenApply` transforms **a single asynchronous result**; Reactive Streams libraries provide `map` and demand mechanisms depending on the implementation contract.
- `map` does not automatically guarantee global ordering when distributed, does not automatically deduplicate events, and does not prevent side effects from occurring multiple times during retries.

When designing a `map` node in a dataflow pipeline, clearly define **data types, transformation function, error policy, ordering requirements, and side-effect boundaries** before deciding on scheduling and operations.
