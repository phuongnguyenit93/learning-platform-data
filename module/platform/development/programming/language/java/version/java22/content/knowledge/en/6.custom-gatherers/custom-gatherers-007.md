# Chaining Multiple Gatherers with `andThen` and Separating Responsibilities per Step

`Gatherer.andThen(...)` allows chaining multiple gatherers into a single intermediate transformation. The output of the preceding gatherer becomes the input of the following gatherer. As a result, we can break a data-processing workflow into small steps, each responsible for one task such as normalizing, filtering, parsing, validating, or formatting.

Stream Gatherers appeared as a preview feature in Java 22 under JEP 461, continued in a second preview round in Java 23 under JEP 473, and became an official feature starting in Java 24 under JEP 485. `andThen` remains present in Java SE 27. Therefore, when applying it to modern projects, use the `java.util.stream` API standardized in JDK 24 and later; the mentions of Java 22 in this article explain the historical milestone and how to run code in the preview release.

After this lesson, you will be able to:

- Understand how `andThen` connects the output type of the preceding gatherer with the input type of the following gatherer.
- Split a custom pipeline into small steps with clear responsibilities.
- Distinguish composition with `andThen` from consecutive calls to `Stream.gather(...)`.
- Understand how state, finisher, short-circuiting, and combiner affect the composed pipeline.
- Choose a pipeline organization that is easy to test, maintain, and suited for sequential or parallel processing.

## 1. How does `andThen` connect two gatherers?

A gatherer has three type parameters:

```java
Gatherer<T, A, R>
```

Where:

- `T` is the input element type.
- `A` is the intermediate state type that the gatherer uses to track data during processing.
- `R` is the output element type pushed downstream.

The `andThen` method has the signature:

```java
default <RR> Gatherer<T, ?, RR> andThen(
        Gatherer<? super R, ?, ? extends RR> that)
```

Calling `a.andThen(b)` means input enters `a` first; each element emitted by `a` is passed to `b`; the final result is the output of `b`.

```text
Input stream
    |
    v
Gatherer A: T -> R
    |
    | output R
    v
Gatherer B: R -> RR
    |
    | output RR
    v
Downstream stream
```

The output type `R` of the left gatherer must be compatible with the input type of the right gatherer. The return type `Gatherer<T, ?, RR>` preserves the initial input type `T` and the final output type `RR`, while `?` hides the internal state of the composed gatherer. Each gatherer's state remains the separate responsibility of its respective step; `andThen` does not require them to share a single state object.

Order matters. `normalize.andThen(parse)` normalizes strings and then parses them into objects. Reversing it to `parse.andThen(normalize)` will be type-incompatible if `parse` has already converted strings into another object type.

## 2. Why separate responsibilities into small gatherers?

One large gatherer might normalize data, validate it, convert types, and group elements all at once. When a result is wrong, it is hard to pinpoint which step caused the error. If split into small gatherers, each step has an easy-to-state contract:

| Step | Responsibility | Illustrative data type |
|---|---|---|
| Normalize | Strip leading and trailing whitespace | `String -> String` |
| Filter | Drop blank lines | `String -> String` |
| Parse | Convert a line into a domain object | `String -> Product` |
| Validate | Keep only products with price greater than 0 | `Product -> Product` |
| Format | Produce display text | `Product -> String` |

This separation lets you test each step independently, reuse gatherers in other pipelines, and change one step without rewriting the entire workflow. `andThen` composes the steps so callers see a single named transformation with clear domain meaning.

Not every simple operation needs its own gatherer. For ordinary one-to-one transformations, built-in `map` is usually clearer. Create custom gatherers when you need group processing, state retention, emitting zero or multiple elements, early stopping, or encapsulating a reusable intermediate workflow.

## 3. Creating small gatherers for `map` and `filter`

The following example creates two reusable factory methods. Neither gatherer needs its own state:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Gatherer;

static <T, R> Gatherer<T, ?, R> map(
        Function<? super T, ? extends R> mapper) {
    return Gatherer.of((unused, element, downstream) ->
            downstream.push(mapper.apply(element)));
}

static <T> Gatherer<T, ?, T> filter(
        Predicate<? super T> predicate) {
    return Gatherer.of((unused, element, downstream) ->
            !predicate.test(element) || downstream.push(element));
}
```

In `map`, each input element is transformed via `mapper` and pushed to the next step. The boolean value from `downstream.push(...)` is returned directly so the gatherer knows whether downstream still wants data.

In `filter`, if an element does not satisfy the predicate, the integrator returns `true` to continue reading the next element. If the element satisfies the condition, it is pushed downstream and the boolean result from `push` is propagated. This style preserves short-circuit signals.

`Gatherer.of(Integrator)` creates a stateless gatherer that can run in parallel. That does not mean every mapper or predicate is automatically safe to run in parallel: the supplied function should still have no contending side effects, not mutate the data source, and not depend on invocation order.

## 4. Practical example: processing order data rows

Suppose the input consists of lines in the format `SKU:PRICE`. The pipeline needs to normalize whitespace, skip blank lines, parse data into `Product`, filter out non-positive prices, and produce display strings.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;
import java.util.function.Function;
import java.util.function.Predicate;

public class OrderImport {
    record Product(String sku, BigDecimal price) {}

    static <T, R> Gatherer<T, ?, R> map(
            Function<? super T, ? extends R> mapper) {
        return Gatherer.of((unused, element, downstream) ->
                downstream.push(mapper.apply(element)));
    }

    static <T> Gatherer<T, ?, T> filter(
            Predicate<? super T> predicate) {
        return Gatherer.of((unused, element, downstream) ->
                !predicate.test(element) || downstream.push(element));
    }

    static Product parseProduct(String line) {
        int separator = line.indexOf(':');
        if (separator <= 0 || separator == line.length() - 1) {
            throw new IllegalArgumentException(
                    "Expected SKU:PRICE but got: " + line);
        }

        String sku = line.substring(0, separator).strip();
        String rawPrice = line.substring(separator + 1).strip();
        if (sku.isEmpty() || rawPrice.isEmpty()) {
            throw new IllegalArgumentException(
                    "SKU and price must not be blank: " + line);
        }

        try {
            return new Product(sku, new BigDecimal(rawPrice));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Invalid price in row: " + line, ex);
        }
    }

    public static void main(String[] args) {
        Gatherer<String, ?, String> normalize = map(String::strip);
        Gatherer<String, ?, String> skipBlank = filter(line -> !line.isEmpty());
        Gatherer<String, ?, Product> parse = map(OrderImport::parseProduct);
        Gatherer<Product, ?, Product> positivePrice =
                filter(product -> product.price().signum() > 0);
        Gatherer<Product, ?, String> format = map(product ->
                product.sku() + " -> " + product.price().toPlainString());

        Gatherer<String, ?, String> importPipeline = normalize
                .andThen(skipBlank)
                .andThen(parse)
                .andThen(positivePrice)
                .andThen(format);

        List<String> summaries = Stream.of(
                        " SKU-101 : 120.00 ",
                        " ",
                        "SKU-102:0.00",
                        "SKU-103:80.50")
                .gather(importPipeline)
                .toList();

        System.out.println(summaries);
    }
}
```

Output:

```text
[SKU-101 -> 120.00, SKU-103 -> 80.50]
```

Each gatherer has a single responsibility: `normalize` only normalizes, `skipBlank` only filters, `parse` only converts strings into `Product`, `positivePrice` only validates the price rule, and `format` only formats the output. If the output format changes, only `format` needs to change; if the price rule changes, only `positivePrice` needs to change.

In this example, a malformed line causes `parseProduct` to throw `IllegalArgumentException` and terminate the pipeline. This is a *fail-fast* policy. If the business requirement is to continue importing valid rows, represent the parse outcome with a type such as `ParseResult<Product>` holding either the successful data or error details, then explicitly decide which step collects errors, logs them, or drops records. Avoid catching a broad `RuntimeException` and silently discarding lines, as programming bugs could also be hidden that way.

## 5. `andThen` is equivalent to multiple `gather` calls

Suppose `source` has type `Stream<T>`, `a` has type `Gatherer<T, ?, R>`, and `b` has type `Gatherer<R, ?, RR>`. The following two forms are semantically equivalent:

```java
Stream<RR> first = source
        .gather(a)
        .gather(b);

Stream<RR> second = source
        .gather(a.andThen(b));
```

The difference lies in API organization:

- Calling `.gather(a).gather(b)` is suitable when an inline pipeline needs to show each step explicitly.
- Using `a.andThen(b)` is suitable when you want to package a sequence of steps into a single named gatherer, pass it across layers, or reuse it across multiple pipelines.

Multiple steps can be chained in order:

```java
Gatherer<T, ?, D> pipeline = first
        .andThen(second)
        .andThen(third)
        .andThen(fourth);
```

At each link, the output type of the current gatherer must be compatible with the input type of the next step. If the two types do not match, add an explicit conversion step rather than unsafe casts.

Do not treat `andThen` as a performance guarantee. It provides composition at the API level. The `Stream` documentation allows implementations to recognize consecutive `gather` calls and fuse them into a single operation, but does not require them to do so. Measure performance on real data and the target JDK if performance is the reason for restructuring a pipeline.

## 6. Composition with gatherers that have state and finishers

Not every gatherer processes each element independently. A gatherer may hold state, wait for multiple inputs before emitting a result, or emit additional results when upstream ends.

For example, `Gatherers.scan` produces a sequence of running totals. `Gatherers.fold` combines received values into a single final result:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

Gatherer<Integer, ?, Integer> runningTotals =
        Gatherers.scan(() -> 100, Integer::sum);

Gatherer<Integer, ?, String> joinTotals =
        Gatherers.fold(
                () -> "",
                (result, element) -> result.isEmpty()
                        ? element.toString()
                        : result + ";" + element);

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

Here, `runningTotals` owns the running-sum state and emits each intermediate sum. `joinTotals` owns the string state and only emits the complete string in its finisher when upstream ends. `andThen` forwards the values emitted by the scan step into the fold step. This example illustrates that composition connects the entire data flow between steps, including data emitted by finishers.

Each gatherer still manages its own state lifecycle. When designing a step with a finisher, define clearly what additional elements it emits, when it emits them, and how the next step will interpret them. In particular, a gatherer like `fold` may emit only a single final result; do not assume every gatherer emits one element per input element.

## 7. Short-circuiting and signals from downstream

`Gatherer.Integrator` returns `boolean`:

- `true`: the gatherer can continue receiving input elements.
- `false`: the gatherer signals that it does not need to receive further input.

`Gatherer.Downstream.push(...)` also returns `boolean` to indicate whether downstream is still ready to accept more elements. Therefore, when a gatherer simply forwards or transforms elements, return the result of `push` as in the `map` factory above.

For filter, when an element does not match, the integrator returns `true` because it is only skipping the current element. When an element matches, it returns the result of `push` to honor downstream's stop request.

In an `a.andThen(b)` chain, stop signals from downstream can propagate backward through intermediate steps. A gatherer must not ignore this signal and continue producing unnecessary output. If a step short-circuits on its own, subsequent input elements will no longer be passed to that gatherer.

Terminal operations such as `findFirst()` may also not need all data. When writing a gatherer, check `downstream.isRejecting()` if the algorithm needs to know whether downstream has already rejected further output, especially in a finisher or when one element can produce multiple results.

## 8. Composing gatherers and parallel processing

A gatherer can only be processed in parallel if it has a valid combiner to combine partition states. If it uses `Gatherer.defaultCombiner()` (the default), that gatherer is evaluated only sequentially; calling `.parallel()` on the stream does not automatically create a combiner.

When composing multiple gatherers:

- Stateless gatherers created with `Gatherer.of(Integrator)` can run in parallel if the mapper/predicate logic is safe for it.
- Stateful gatherers need a combiner that merges two states so the result is equivalent to sequential processing according to the encounter order required by the contract.
- Order-dependent gatherers, such as keeping a sliding window or emitting results based on the previous element, may need sequential processing if there is no valid way to combine state.
- Check the parallelism capability of each step before using `parallel()`. Composition does not automatically make an order-dependent algorithm parallel-safe.

Do not share an external mutable state across gatherers or across pipeline executions. State must be created from the initializer for each evaluation/partition per contract; do not retain references to state or `Downstream` beyond the invocation duration allowed by the API. If steps have side effects such as writing files, updating a database, or incrementing a shared counter, design explicit synchronization and error policies rather than assuming Stream will protect them automatically.

## 9. Common design mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Chaining two type-incompatible gatherers | Does not compile or requires hard-to-control casts | Check `R` of the preceding step and `T` of the following step; add an explicit mapper if needed. |
| One gatherer doing too many things | Hard to test and hard to identify which step corrupts data | Split by responsibility, keeping each step's contract simple. |
| Using `andThen` just to replace simple `map` or `filter` | Adds complexity without increasing expressiveness | Prefer built-in intermediate operations when they meet requirements. |
| Ignoring the result of `downstream.push` | Continues processing when downstream has requested to stop | Return the boolean from `push` or handle it explicitly. |
| Assuming finishers emit no data | Misses results that are only produced at the end of the stream | Define each step's finisher role and how the next step consumes that data. |
| Calling `.parallel()` even when a gatherer lacks a valid combiner | Fails to achieve parallelism or yields wrong results if state is split improperly | Provide a valid combiner or keep the pipeline sequential. |
| Using mappers/predicates with side effects | Results depend on call counts or execution order | Prefer pure functions that do not interfere with the source and do not depend on order. |
| Swallowing data parsing errors | Invalid records are lost without trace | Choose a fail-fast policy or an explicit error-carrying result model. |

## 10. Java versions and compilation

`Gatherer`, `Gatherers`, and `Stream.gather` were already in Java 22 as preview features. They went through two preview rounds before stabilizing:

| JDK | JEP | Status |
|---|---|---|
| Java 22 | JEP 461 | First preview; must enable preview when compiling and running. |
| Java 23 | JEP 473 | Second preview. |
| Java 24 and later | JEP 485 | Official API; `--enable-preview` not required. |

If you need to run the example specifically on JDK 22, compile and run with the preview flag:

```bash
javac --enable-preview --release 22 OrderImport.java
java --enable-preview OrderImport
```

With JDK 24 and later, the code uses the standardized API:

```bash
javac OrderImport.java
java OrderImport
```

In new projects, prefer a JDK where Gatherers are final. Do not keep preview configuration just because code was originally written in Java 22; the preview flag is only needed when intentionally compiling/running a preview of that corresponding release.

## 11. Conclusion

`andThen` connects the output of one gatherer to the input of the next gatherer and returns a composite gatherer. It helps break a pipeline into steps with clear responsibilities that are easy to test and reuse. Each step retains its own state, integrator, combiner, and finisher according to its contract.

When designing, check type compatibility between steps, preserve short-circuit signals, understand data emitted by finishers, and only use parallelism when every gatherer has a valid combiner. Stream Gatherers have been official since Java 24, so `andThen` is a stable API you can continue using on modern JDKs.

## References

- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461)
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473)
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Java SE 22 API: `Gatherer`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 22 API: `Stream.gather`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 24 Guide: Stream Gatherers and Composing Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html)
- [Java SE 27 API: `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
