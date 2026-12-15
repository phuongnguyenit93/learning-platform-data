# mapMulti and Transforming One Element into Zero, One, or Many Elements

Since Java 16, the Stream API provides the `mapMulti` method to transform each input element into **zero, one, or many output elements**. This method is useful when the transformation logic requires branching or iterating over a nested collection inside each element. Instead of having to create an intermediate Stream for each element as is commonly done with `flatMap`, you receive a Consumer and call `accept` whenever you want to emit a result.

`mapMulti` remains part of the Stream API in modern Java versions. The examples below use Java 16 and later syntax and focus on stable usage patterns.

## 1. Core Idea

For each source element processed by the pipeline, the mapper function is invoked once. The mapper receives:

1. The current input element.
2. A Consumer to send resulting elements downstream to the rest of the pipeline.

The number of times the Consumer is called determines how many elements are produced:

| Number of `accept` calls | Result for the input element |
|---|---|
| Not called | Produces no output elements, similar to filtering out the element |
| Called once | Produces one output element |
| Called multiple times | Produces multiple output elements |

For example, an order may have no valid items, one item, or multiple items. The mapper can iterate over the line items and emit only those that satisfy a condition.

An important point is that the Consumer is used immediately within the corresponding mapper invocation. Emit results inside the callback; do not store the Consumer to call later or pass its invocation to an asynchronous task.

## 2. Syntax and Related Methods

The general method on `Stream<T>` has the form:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

Where:

- `T` is the element type of the source Stream.
- `R` is the type of the emitted elements.
- The first parameter of the mapper is the current source element.
- The second parameter is a Consumer that accepts elements of type `R`.
- The mapper may call the Consumer zero times, once, or multiple times.

Skeleton example:

```java
Stream<String> result = source.<String>mapMulti((element, emit) -> {
    if (conditionA(element)) {
        emit.accept(convertA(element));
    }

    if (conditionB(element)) {
        emit.accept(convertB(element));
    }
});
```

The syntax `.<String>mapMulti` explicitly specifies the output type. The type witness can be omitted when the compiler can infer type `R` from context.

In addition to the version returning `Stream<R>`, the Stream API also provides specialized methods for primitive types:

- `mapMultiToInt` returns an `IntStream`.
- `mapMultiToLong` returns a `LongStream`.
- `mapMultiToDouble` returns a `DoubleStream`.

Example signature for the int version:

```java
IntStream mapMultiToInt(
    BiConsumer<? super T, ? super IntConsumer> mapper
)
```

These versions are useful when the results are primitive numbers and you want to continue using operations such as `sum`, `average`, or `summaryStatistics` without converting through `Stream<Integer>`, `Stream<Long>`, or `Stream<Double>`.

## 3. Example: One Element Producing Zero, One, or Many Results

Suppose each user may have a primary email address and a backup email address. We want to collect all valid addresses. Each user can contribute from zero to two addresses:

```java
import java.util.List;

record User(String email, String backupEmail) {}

List<User> users = List.of(
    new User("an@example.com", "an.backup@example.com"),
    new User("", "binh@example.com"),
    new User(null, null)
);

List<String> emails = users.stream()
    .<String>mapMulti((user, emit) -> {
        if (user.email() != null && !user.email().isBlank()) {
            emit.accept(user.email());
        }

        if (user.backupEmail() != null && !user.backupEmail().isBlank()) {
            emit.accept(user.backupEmail());
        }
    })
    .toList();
```

The result contains three addresses:

```text
[an@example.com, an.backup@example.com, binh@example.com]
```

The last user produces no results because both addresses are invalid. The first user produces two results because the mapper calls `emit.accept` twice.

This example also shows that `mapMulti` can execute multiple result-emitting branches within the same mapper. If you only need to filter and then transform a single element into exactly one result, combining `filter` and `map` is usually easier to read; there is no need to use `mapMulti` just to replace those simple operations.

## 4. Example: Flattening Nested Lists

A more natural use case is when each source element contains a list of child elements. We want to transform a list of orders into a list of product SKUs for line items with a positive quantity.

```java
import java.util.List;

record LineItem(String sku, int quantity) {}
record Order(List<LineItem> items) {}

List<Order> orders = List.of(
    new Order(List.of(
        new LineItem("BOOK-01", 2),
        new LineItem("PEN-02", 0)
    )),
    new Order(List.of(
        new LineItem("BAG-03", 1),
        new LineItem("NOTE-04", 3)
    ))
);

List<String> purchasedSkus = orders.stream()
    .<String>mapMulti((order, emit) -> {
        for (LineItem item : order.items()) {
            if (item.quantity() > 0) {
                emit.accept(item.sku());
            }
        }
    })
    .toList();
```

Result:

```text
[BOOK-01, BAG-03, NOTE-04]
```

Each order is processed once. During that processing, the loop emits the SKU of each valid line item. A line item with zero quantity produces no output element.

If filtering line items is not needed, the mapper can be shorter:

```java
List<LineItem> allItems = orders.stream()
    .<LineItem>mapMulti((order, emit) ->
        order.items().forEach(emit)
    )
    .toList();
```

Here, `forEach` invokes the Consumer for each line item, so the line-item lists across all orders are concatenated into a single Stream.

## 5. Example: Splitting Each Line of Text into Multiple Words

A line of text can contain multiple words. We can emit each word directly:

```java
import java.util.List;

List<String> lines = List.of(
    "Java Stream API",
    "mapMulti emits values",
    "Java 16"
);

List<String> words = lines.stream()
    .<String>mapMulti((line, emit) -> {
        for (String word : line.split("\\s+")) {
            if (!word.isBlank()) {
                emit.accept(word);
            }
        }
    })
    .toList();
```

Result:

```text
[Java, Stream, API, mapMulti, emits, values, Java, 16]
```

Each input line produces multiple words. If a line has no valid words, the mapper does not call the Consumer and that line contributes zero elements.

## 6. Using Primitive Specializations

When results are numeric, `mapMultiToInt` lets you emit `int` values directly into an `IntStream`. For example, calculating the total quantity across all line items:

```java
int totalQuantity = orders.stream()
    .mapMultiToInt((order, emit) -> {
        for (LineItem item : order.items()) {
            emit.accept(item.quantity());
        }
    })
    .sum();
```

Each line item contributes an int value. After the values are emitted, `sum()` computes the sum on the IntStream.

Similarly, use `mapMultiToLong` when the result is `long`, or `mapMultiToDouble` when the result is `double`. Choose the appropriate primitive type for the data to avoid unnecessary boxing in the pipeline.

## 7. Comparing mapMulti with map, filter, and flatMap

These operations serve different purposes:

| Operation | Number of results from one source element | Common purpose |
|---|---:|---|
| `map` | Exactly one | Convert one value into another value |
| `filter` | Zero or one | Keep or discard the current element |
| `flatMap` | Zero, one, or many | Convert each element into a Stream and then flatten |
| `mapMulti` | Zero, one, or many | Emit results directly via a Consumer |

### mapMulti and flatMap

Both methods can flatten results from one source element into multiple output elements.

With `flatMap`, the mapper must return a Stream for each element:

```java
List<LineItem> items = orders.stream()
    .flatMap(order -> order.items().stream())
    .toList();
```

With `mapMulti`, the mapper sends each child element through the Consumer:

```java
List<LineItem> items = orders.stream()
    .<LineItem>mapMulti((order, emit) ->
        order.items().forEach(emit)
    )
    .toList();
```

Consider `mapMulti` when the emission logic is naturally a loop, has multiple conditional branches, or each element produces only a small number of results. This method avoids having to write an expression that creates a child Stream for each source element.

Use `flatMap` when the transformation naturally returns a Stream, when you want to compose Stream operations on each child element, or when that style is clearer. Both are valid options; prioritize the expression that is easiest to understand for the logic being handled.

### Is mapMulti always faster than flatMap?

No. The API is designed to fit cases where each element produces a small number of results, possibly zero. Actual performance also depends on how the mapper is written, the number of results, the input data, the JDK version, and how the pipeline is executed. The default API implementation also makes no guarantee that intermediate Streams or buffers are avoided in every case.

Therefore, choose `mapMulti` primarily because the emission model fits and the code is readable. If performance is an important requirement, measure on data and an environment close to the real application instead of assuming one method is always faster than the other.

## 8. Execution Behavior in a Stream Pipeline

`mapMulti` is an intermediate operation. Calling it alone does not process all data immediately. The mapper is executed when a terminal operation such as `toList`, `collect`, `count`, or `sum` consumes the pipeline.

Several consequences to keep in mind:

- If the pipeline has no terminal operation, the mapper has not run yet.
- A short-circuiting terminal operation may request processing only part of the data.
- For an ordered Stream, values are emitted in the order `accept` is called within each mapper invocation; the encounter order of source elements is preserved by an ordered pipeline.
- `mapMulti` does not itself make a Stream parallel or sequential. The execution mode depends on the source Stream and `parallel()` or `sequential()` operations in the pipeline.
- In a parallel Stream, the mapper may execute concurrently for different source elements. Do not share mutable state across mapper invocations.

Behavioral functions passed to a Stream should not interfere with the data source and should not depend on external mutable state. Produce results using the Consumer rather than modifying the source list or updating a shared collection from inside the mapper.

## 9. Common Mistakes and How to Avoid Them

**Forgetting to call the Consumer when you want to keep a result.** If the mapper finishes without calling `accept`, that source element produces no output elements. Check conditional branches to make sure every case that should be kept emits a result.

**Calling the Consumer more times than expected.** Each call to `accept` produces an additional element. If a loop runs across three child elements, it can produce three results; check conditions and loop counts to avoid duplicate emissions.

**Leaving the compiler unable to infer the output type.** When the result type is not clear from context, specify it explicitly such as `.<String>mapMulti(...)` or declare the target type of the receiving variable.

**Holding onto the Consumer to use after the callback.** The Consumer represents the emission target for the current mapper invocation. Call it immediately inside the callback and do not store it for use on another thread or a task running later.

**Using mapMulti for a simple transformation.** If each element always produces exactly one value, use `map`. If you only need to discard some elements, use `filter`. Choosing the operation that accurately expresses intent makes the pipeline easier to read.

**Assuming mapMulti always improves performance.** A large number of results, complex mapper logic, or data characteristics can change measurement results. Benchmark if performance optimization is needed.

## 10. Notes on toList() Results

The examples use `Stream.toList()`, available since Java 16. The returned list does not support structural modification; operations such as `add`, `remove`, or `clear` will not be supported.

If you need a mutable list, collect with a collector that creates a new list:

```java
import java.util.ArrayList;
import java.util.stream.Collectors;

List<String> mutableWords = lines.stream()
    .<String>mapMulti((line, emit) -> {
        for (String word : line.split("\\s+")) {
            if (!word.isBlank()) {
                emit.accept(word);
            }
        }
    })
    .collect(Collectors.toCollection(ArrayList::new));
```

This is a choice based on the mutability requirement of the result; it does not change how `mapMulti` works.

## 11. When Should You Choose mapMulti?

Choose `mapMulti` when you need to turn each source element into zero, one, or a small number of output elements and emitting results is naturally expressed with loops or conditional branches. Typical scenarios include:

- Filtering and emitting child elements from a parent object.
- Splitting a record into several values for further processing.
- Emitting one or more values depending on conditions.
- Converting values to `IntStream`, `LongStream`, or `DoubleStream` using the specialized methods.

If each input always corresponds to one output, use `map`. If you only keep or discard elements, use `filter`. If the transformation already produces a Stream and that style is easy to understand, `flatMap` remains appropriate.

`mapMulti` adds a direct way to express one-to-many transformations in the Stream API. Understanding emission counts, the scope of the Consumer, and the lazy nature of pipelines will help apply this method accurately in modern Java applications.
