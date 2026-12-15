# Emitting Data with consumer.accept and Dropping Elements by Not Emitting

In `Stream.mapMulti`, the mapper sends output data by calling `consumer.accept(value)` on the Consumer passed into it. Each call to `accept` produces one element for the resulting Stream. If the mapper does not call `accept`, the current source element produces no output elements.

This mechanism allows a single source element to produce zero, one, or many results. It is especially well suited when iterating over nested data, checking multiple conditions, or emitting results across multiple branches. This lesson focuses on how to emit and drop elements properly, while distinguishing when to use `mapMulti` versus `filter` or `flatMap`.

## 1. accept Is the Operation That Emits One Element

In the mapper of `mapMulti`, the second parameter is a Consumer. You can name this parameter `consumer`, `emit`, `output`, or a clearly descriptive name:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2);

List<Integer> result = numbers.stream()
    .<Integer>mapMulti((number, consumer) -> {
        consumer.accept(number);
    })
    .toList();
```

The statement `consumer.accept(number)` sends the value `number` downstream. The mapper does not need to create a result list and does not need to return a value. The Stream receives each emitted value and passes it to the next operation.

Each call to `accept` corresponds to one output element:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2);

List<Integer> result = numbers.stream()
    .<Integer>mapMulti((number, consumer) -> {
        consumer.accept(number);
        consumer.accept(number * 10);
    })
    .toList();
```

If the source is `[1, 2]`, the result is `[1, 10, 2, 20]`. The mapper called `accept` twice for each source element, so each element contributes two results.

## 2. Not Calling accept to Drop an Element

If the mapper finishes without calling the Consumer, the current source element produces no output element. This is how elements are dropped in `mapMulti`.

For example, emitting only positive numbers:

```java
import java.util.List;

List<Integer> numbers = List.of(-3, 0, 4, 8, -1);

List<Integer> positives = numbers.stream()
    .<Integer>mapMulti((number, consumer) -> {
        if (number > 0) {
            consumer.accept(number);
        }
    })
    .toList();
```

Result:

```text
[4, 8]
```

For `-3`, `0`, and `-1`, the condition is false so the mapper does not call `accept`. These elements do not appear in the resulting Stream.

However, if the requirement is simply to keep elements that satisfy a condition without transforming or emitting additional data, `filter` usually expresses the intent more clearly:

```java
List<Integer> positives = numbers.stream()
    .filter(number -> number > 0)
    .toList();
```

Use the `mapMulti` example to understand the mechanism of emitting nothing; in application code, prefer `filter` for simple filtering operations.

## 3. Using return to End the Current Processing

Inside the mapper lambda, you can use `return` to exit early from processing the current source element. Because the mapper has a `void` return type, `return` carries no value:

```java
import java.util.List;

record Product(String sku, int quantity, boolean discontinued) {}

List<Product> products = List.of(
    new Product("BOOK-01", 4, false),
    new Product("PEN-02", 0, false),
    new Product("BAG-03", 2, true),
    new Product("NOTE-04", 3, false)
);

List<String> availableSkus = products.stream()
    .<String>mapMulti((product, consumer) -> {
        if (product.discontinued()) {
            return;
        }

        if (product.quantity() <= 0) {
            return;
        }

        consumer.accept(product.sku());
    })
    .toList();
```

Result:

```text
[BOOK-01, NOTE-04]
```

The two `return` statements only end the mapper invocation for the current product. They do not stop the entire Stream. Subsequent products are still processed when the pipeline consumes data.

The same rule can be written with a combined condition:

```java
List<String> availableSkus = products.stream()
    .<String>mapMulti((product, consumer) -> {
        if (!product.discontinued() && product.quantity() > 0) {
            consumer.accept(product.sku());
        }
    })
    .toList();
```

Both approaches are valid. Use early `return` when it reduces nesting and makes the main processing section easier to read.

## 4. A Single Source Element Can Emit Multiple Results

A source element can contain multiple child values. The mapper iterates over those values and calls `accept` for each value that meets the condition.

For example, each article has multiple tags. We want to collect the non-blank tags from all articles:

```java
import java.util.List;

record Article(String title, List<String> tags) {}

List<Article> articles = List.of(
    new Article("Java Streams", List.of("java", "streams", "backend")),
    new Article("Records", List.of("java", "", "language")),
    new Article("Platform", List.of())
);

List<String> tags = articles.stream()
    .<String>mapMulti((article, consumer) -> {
        for (String tag : article.tags()) {
            if (tag != null && !tag.isBlank()) {
                consumer.accept(tag);
            }
        }
    })
    .toList();
```

Result:

```text
[java, streams, backend, java, language]
```

The first article emits three elements, the second article emits two elements, and the last article emits zero elements. Blank tags are also skipped because the mapper does not call `accept` for them.

This example clearly shows the benefit of `mapMulti`: iterating over the nested list and emitting each value is done directly inside the mapper, without needing to create a new Stream for each article.

## 5. Emitting Results Across Multiple Conditional Branches

A source element can produce different kinds of results depending on conditions. Each branch calls `accept` when it needs to emit a value:

```java
import java.util.List;

record Payment(String id, long amount, boolean refunded) {}

List<Payment> payments = List.of(
    new Payment("P-100", 250_000, false),
    new Payment("P-101", 80_000, true),
    new Payment("P-102", 1_500_000, false)
);

List<String> notices = payments.stream()
    .<String>mapMulti((payment, consumer) -> {
        if (payment.refunded()) {
            consumer.accept(payment.id() + ": refunded");
            return;
        }

        if (payment.amount() >= 1_000_000) {
            consumer.accept(payment.id() + ": high value");
            consumer.accept(payment.id() + ": review required");
        } else {
            consumer.accept(payment.id() + ": normal");
        }
    })
    .toList();
```

Result:

```text
[
  P-100: normal,
  P-101: refunded,
  P-102: high value,
  P-102: review required
]
```

A refunded payment emits one notice and then ends the current processing. A high-value payment emits two notices. A normal payment emits one notice.

When a branch needs to emit multiple values, simply call `accept` multiple times. There is no need to bundle the values into a collection before sending them downstream.

## 6. Not Emitting and Emitting null Are Two Different Things

Not calling `accept` means no output element is produced from that branch. Calling `accept(null)`, on the other hand, sends a null value downstream:

```java
consumer.accept(null); // Emits one element whose value is null.
return;                // Emits no more elements in this mapper invocation.
```

Do not use `null` as a signal in place of emitting no data. If a value is invalid or has no result, skip calling `accept`. A null value can cause downstream operations—such as calling a method on elements or sorting with a comparator that does not handle null—to fail.

Example checking before emitting:

```java
import java.util.Arrays;
import java.util.List;

List<String> sourceNames = Arrays.asList(" Ana ", "", null, "Binh ");

List<String> names = sourceNames.stream()
    .<String>mapMulti((name, consumer) -> {
        if (name != null && !name.isBlank()) {
            consumer.accept(name.trim());
        }
    })
    .toList();
```

Only valid names are emitted. Null values or blank strings produce no elements in the result.

## 7. Ordering and Duplicate Elements

In a Stream with an encounter order, calls to `accept` within a mapper emit results in the exact order they are invoked. The processing order of source elements is also maintained by an ordered pipeline in output operations that preserve encounter order.

Example:

```java
import java.util.List;

List<String> result = List.of("A", "B").stream()
    .<String>mapMulti((value, consumer) -> {
        consumer.accept(value + "1");
        consumer.accept(value + "2");
    })
    .toList();
```

The result is:

```text
[A1, A2, B1, B2]
```

`mapMulti` does not automatically remove duplicate elements. If multiple calls to `accept` send the same value, those emissions still produce separate elements:

```java
import java.util.List;

List<String> values = List.of("java", "java").stream()
    .<String>mapMulti((value, consumer) -> {
        consumer.accept(value);
        consumer.accept(value);
    })
    .toList();
```

The result is `[java, java, java, java]`. If you want to deduplicate, add `distinct()` to the pipeline:

```java
import java.util.List;

List<String> uniqueValues = List.of("java", "java").stream()
    .<String>mapMulti((value, consumer) -> {
        consumer.accept(value);
        consumer.accept(value);
    })
    .distinct()
    .toList();
```

## 8. Combining Data Emission with Downstream Operations

Elements emitted via `accept` continue through the pipeline like normal Stream elements. You can filter, transform, deduplicate, or collect them in subsequent steps:

```java
List<String> normalizedTags = articles.stream()
    .<String>mapMulti((article, consumer) -> {
        for (String tag : article.tags()) {
            if (tag != null && !tag.isBlank()) {
                consumer.accept(tag);
            }
        }
    })
    .map(String::toLowerCase)
    .distinct()
    .sorted()
    .toList();
```

The steps have distinct responsibilities:

1. `mapMulti` iterates over tags and emits valid tags.
2. `map` normalizes to lowercase.
3. `distinct` removes duplicates.
4. `sorted` sorts the results.
5. `toList` consumes the pipeline and creates the list.

Breaking processing into small operations keeps emission rules separate from normalization, deduplication, or sorting rules.

## 9. Comparing Not Emitting with filter and flatMap

The following operations can produce similar results in certain cases, but their expressions differ:

| Need | Suitable operation |
|---|---|
| Only keep or discard the current element | `filter` |
| Transform each element into exactly one value | `map` |
| Emit zero, one, or many values via a Consumer | `mapMulti` |
| Transform each element into a Stream and then flatten | `flatMap` |

Example filtering positive numbers:

```java
import java.util.List;

List<Integer> numbers = List.of(-3, 0, 4, 8, -1);

numbers.stream()
    .filter(number -> number > 0);
```

Example using `mapMulti` to emit positive numbers:

```java
import java.util.List;

List<Integer> numbers = List.of(-3, 0, 4, 8, -1);

numbers.stream()
    .<Integer>mapMulti((number, consumer) -> {
        if (number > 0) {
            consumer.accept(number);
        }
    });
```

Both pipelines produce equivalent results, but `filter` is shorter and expresses the filtering intent better. `mapMulti` adds value when each source element requires more complex emission logic, such as iterating over a nested list or having multiple emission branches.

When child data is naturally represented as a Stream, `flatMap` can express it cleanly:

```java
List<String> allTags = articles.stream()
    .flatMap(article -> article.tags().stream())
    .toList();
```

If you need to filter out null or blank tags during traversal, `mapMulti` can be used to check and emit directly. Choose the style that is easiest to read for the specific data structure and business rules.

## 10. Lazy Evaluation and Parallel Processing

`mapMulti` is an intermediate operation. The mapper runs only when a terminal operation consumes the pipeline, such as `toList()`, `count()`, or `findFirst()`. If the terminal operation can short-circuit, the pipeline may not process every source element.

In a parallel Stream, mappers for different source elements may run concurrently. Therefore, do not use a shared mutable collection to store results from the mapper. Emit results through the Consumer and let the pipeline perform the appropriate processing and collection steps.

Do not hold onto the Consumer to call after the mapper finishes or pass it to an asynchronous task. Call `accept` immediately within the corresponding mapper execution.

## 11. Common Mistakes

**Thinking not calling accept is an error.** Not calling the Consumer is the valid way for a source element to produce zero output elements.

**Calling accept with null to mean no result.** This is still an element emission. If you want to omit data, skip calling `accept`.

**Using return expecting it to stop the entire Stream.** `return` inside the mapper only ends processing for the current source element. The pipeline still continues with the remaining data if the terminal operation requires it.

**Forgetting that each accept call produces one element.** If `accept` is called inside a loop, the number of output elements depends on how many times the loop runs and the conditions inside it.

**Using mapMulti for a simple filter.** When you only need to keep or drop the current element, `filter` is easier to read and expresses intent better.

**Manually adding results to an external collection.** Use the Consumer to emit results and collectors or terminal operations to gather the data.

## 12. Key Takeaways

- Call `consumer.accept(value)` to emit an output element.
- Call `accept` multiple times to emit multiple elements.
- Do not call `accept` when a source element should produce no results.
- Use `return` to end the current mapper invocation early when needed.
- Do not use `accept(null)` in place of emitting no data.
- Prefer `filter` when only filtering is needed; choose `mapMulti` when emitting zero, one, or many values with direct processing logic.

Once you understand the relationship between the number of `accept` calls and the number of output elements, you can precisely control the data fed into subsequent steps of the Stream pipeline.
