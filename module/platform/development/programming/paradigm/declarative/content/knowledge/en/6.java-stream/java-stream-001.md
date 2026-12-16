# Stream API from the Perspective of Specifying Data Transformations

The Java Stream API provides a way to describe a sequence of transformations and aggregations over a data source. Instead of writing loops manually, creating intermediate lists at each step, and managing indices, the author composes operations such as filtering, mapping, sorting, grouping, and counting into a pipeline. The pipeline expresses what data needs to pass through and what result needs to be produced; the Stream library coordinates execution according to the contracts of those operations.

Streams are often considered an example of the declarative style in Java. This does not mean every detail is automatically inferred: the order of operations still matters, lambdas are still supplied by the author, and side effects can still make a program difficult to understand. To use Streams effectively, you need to understand what a pipeline describes, when it executes, what ordering the data source has, and which operations can change how execution occurs.

## 1. Starting from Data Requirements

Suppose a system has a list of orders and needs to produce a summary list containing paid orders with a total amount of one million VND or more. The result must be sorted by creation timestamp newest first, then by order ID ascending as a tie-breaker, and keep at most five orders.

We can represent the data using simple types:

```java
enum OrderStatus {
    PAID, PENDING, CANCELLED
}

record Order(
    String id,
    OrderStatus status,
    BigDecimal total,
    Instant createdAt
) {}

record OrderSummary(String id, BigDecimal total) {}
```

The `record` types in the example require Java 16 or later. The Stream API has been available since Java 8; examples using `Collectors` can be applied in Java 8 by replacing the illustrative data types with regular classes and adding the corresponding imports.

Assume `orders` is a `List<Order>`, and `total` and `createdAt` are non-null. The business requirements can be written as conditions:

1. Keep orders with `status == PAID`.
2. Keep orders with `total >= 1_000_000`.
3. Sort `createdAt` in descending order.
4. If timestamps are equal, sort `id` in ascending order.
5. Take at most five orders and return only `id` and `total`.

This is the contract of the result. We do not yet need to decide which temporary lists to create, how to iterate using indices, or how to manage loops.

## 2. A Pipeline Consists of a Source, Intermediate Operations, and a Terminal Operation

A Stream pipeline typically has three parts:

```text
Data source
    |
    v
Intermediate operations
filter -> sorted -> limit -> map
    |
    v
Terminal operation
collect -> List<OrderSummary>
```

- **Source:** the provider of elements, such as a `Collection`, an array, a stream-generating function, or an I/O source.
- **Intermediate operation:** describes the next transformation and returns a new Stream, such as `filter`, `map`, `sorted`, `distinct`.
- **Terminal operation:** requests the final result or final action, such as `collect`, `count`, `reduce`, `forEach`, `findFirst`.

Example for the requirement above:

```java
BigDecimal minimum = new BigDecimal("1000000");

List<OrderSummary> summaries = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .sorted(
        Comparator.comparing(Order::createdAt)
            .reversed()
            .thenComparing(Order::id)
    )
    .limit(5)
    .map(order -> new OrderSummary(order.id(), order.total()))
    .collect(Collectors.toList());
```

Reading from top to bottom, the pipeline clearly states the filtering conditions, result order, element count limit, and output data shape. The reader focuses on the transformation intent rather than how intermediate variables are managed.

A Stream is not a new collection for storing data. It is a view and processing mechanism over elements from a source. If you need to keep the result for reuse, end the pipeline with a collection operation such as `collect`.

## 3. Common Intermediate Operations

### Filtering and Mapping

`filter` retains elements that satisfy a condition. `map` transforms each element into another value, typically a one-to-one transformation.

```java
List<String> paidOrderIds = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .map(Order::id)
    .collect(Collectors.toList());
```

`flatMap` is used when each element can produce a sub-stream, and those sub-streams are concatenated into a single flat stream. For example, retrieving all products from a list of orders:

```java
List<Product> products = orders.stream()
    .flatMap(order -> order.items().stream())
    .collect(Collectors.toList());
```

The core difference: `map` can turn an order into a list of products, producing `Stream<List<Product>>`; `flatMap` turns those lists into a `Stream<Product>` consisting of individual products.

### Deduplicating, Sorting, and Limiting

- `distinct()` retains unique elements according to `equals()` and `hashCode()`.
- `sorted()` sorts according to natural order if the element type supports it; `sorted(comparator)` uses the supplied comparison rule.
- `limit(n)` retains at most the first `n` elements according to the current encounter order.
- `skip(n)` skips at most the first `n` elements according to the encounter order.

For example, `sorted(...).limit(5)` means sorting the element set by the comparator and then selecting the first five elements. Changing it to `limit(5).sorted(...)` means taking the first five elements in the source's encounter order and then sorting those five elements. The two pipelines are not equivalent.

### Inspecting and Observing

`peek()` allows observing elements passing through the pipeline, which is often useful for debugging:

```java
long paidCount = orders.stream()
    .peek(order -> logger.debug("Reading order {}", order.id()))
    .filter(order -> order.status() == OrderStatus.PAID)
    .count();
```

Do not use `peek()` to perform important business logic. The pipeline may terminate early or the runtime may optimize execution; therefore, you should not rely on side effects in `peek()` to guarantee an action is executed for every element. If you need an action with side effects, design it as an explicit step and choose a terminal operation with an appropriate contract.

## 4. Terminal Operations and Producing Results

Some common terminal operations:

| Operation | Meaning | Common Result Type |
|---|---|---|
| `collect(...)` | Collect or aggregate elements | Collection, Map, or summary object |
| `count()` | Count elements | `long` |
| `reduce(...)` | Combine elements into a single value | Value or `Optional` |
| `forEach(...)` | Perform an action for each element | `void` |
| `findFirst()` | Get the first element in encounter order if present | `Optional<T>` |
| `findAny()` | Get any element | `Optional<T>` |
| `anyMatch`, `allMatch`, `noneMatch` | Check a condition across elements | `boolean` |

Each Stream can only be used for one terminal operation. Once a terminal operation has been called, that same stream must not be reused; you need to create a new stream from the source to run another pipeline.

### collect: Collecting into a Collection

`collect` is commonly used when creating a list, set, or map:

```java
Set<String> customerIds = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toSet());
```

`Collectors.toSet()` does not guarantee a specific `Set` implementation or iteration order. If you need a specific collection type or ordering guarantee, choose an explicit collector such as `Collectors.toCollection(LinkedHashSet::new)`.

`Collectors.toList()` likewise makes no guarantees on the specific implementation type or mutability of the returned list. If you need a mutable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. In Java 16 and later, `Stream.toList()` returns an unmodifiable list; do not mistake it for a list that is always mutable.

### reduce: Combining into a Single Value

`reduce` is suited for associative combination operations, such as adding numbers:

```java
BigDecimal total = orders.stream()
    .map(Order::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

`BigDecimal.ZERO` is the identity for addition: adding it to a value does not change that value. With the `reduce` overload without an identity, the result is `Optional<T>` because the stream may be empty:

```java
Optional<BigDecimal> totalIfPresent = orders.stream()
    .map(Order::total)
    .reduce(BigDecimal::add);
```

The identity and combination operation must be valid. Do not choose an arbitrary identity value or use a non-associative combination operation when intending to process in parallel, because the runtime may split the data into multiple parts and combine sub-results in different ways.

### collect and reduce Solve Different Kinds of Tasks

`reduce` typically produces an immutable value via combination. `collect` is suited for accumulating into a mutable container, such as an `ArrayList`, `Map`, or custom collector. Do not use `reduce` with an accumulator that has the side effect of mutating a shared collection; use `collect` with an appropriate collector instead.

## 5. Grouping and Partitioning Data

`Collectors.groupingBy` groups elements by a key and can apply another collector to each group:

```java
Map<String, Long> paidCountByCustomer = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.counting()
    ));
```

The resulting map has one key for each customer appearing in the filtered data. Customers with no paid orders will not automatically appear with a value of 0. If a report requires all customers, combine this result with the customer catalog and define a clear default value.

`partitioningBy` splits elements into two groups based on a boolean predicate:

```java
Map<Boolean, List<Order>> paidAndOthers = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == OrderStatus.PAID
    ));
```

Unlike `groupingBy`, the partition keys are `true` and `false`; the partitioning collector creates both corresponding groups, even when one group has no elements. This is the right choice when the requirement is strictly to split into true/false sides.

Collectors can be nested to produce multiple metrics per group:

```java
Map<String, OrderStats> statsByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.collectingAndThen(
            Collectors.toList(),
            group -> new OrderStats(
                group.size(),
                group.stream()
                    .map(Order::total)
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
            )
        )
    ));
```

In production systems, you can use `counting`, `summing`, `averaging`, `mapping`, `reducing`, or custom collectors to avoid retaining the entire list of elements per group when only aggregate values are needed.

## 6. Lazy Evaluation: Pipelines Only Run When a Result Is Requested

Intermediate Stream operations generally do not process data immediately when called. They construct a pipeline describing the work. Only when a terminal operation runs is the pipeline evaluated.

```java
Stream<String> names = customers.stream()
    .filter(customer -> customer.active())
    .map(Customer::name);

// No terminal operation yet, so the pipeline has not been consumed.
long activeCount = names.count();
```

Lazy evaluation gives the library opportunities to fuse operations, process only when needed, and stop early with short-circuit operations. For example:

```java
boolean hasOverdue = invoices.stream()
    .filter(Invoice::isOverdue)
    .anyMatch(invoice -> invoice.amount().signum() > 0);
```

`anyMatch` can stop as soon as it finds an element matching the condition. The pipeline does not always need to traverse the entire source once the result is determined.

Some terminal operations are short-circuiting, such as `anyMatch`, `allMatch`, `noneMatch`, `findFirst`, and `findAny`. Some intermediate operations like `limit` also bound the number of elements to process. However, not every pipeline can stop early effectively: `sorted()` typically has to examine all the data before determining the first element in global order.

### Results on an Empty Stream

Some operations have notable results when the source has no elements:

| Operation | Result on Empty Stream |
|---|---|
| `count()` | `0` |
| `findFirst()`, `findAny()` | `Optional.empty()` |
| `anyMatch(predicate)` | `false` |
| `allMatch(predicate)` | `true` |
| `noneMatch(predicate)` | `true` |
| `reduce(accumulator)` without identity | `Optional.empty()` |
| `reduce(identity, accumulator)` | `identity` |

`allMatch` returns `true` on an empty Stream because there is no counterexample element making the predicate false; this is vacuous truth. If the source is a `Collection` and the business rule requires "at least one element and all are valid", you can write `!orders.isEmpty() && orders.stream().allMatch(...)`. You cannot consume the same Stream twice to both count and check; create a new stream from the source or collect the result once in an appropriate way.

## 7. Stateless and Stateful Operations

Some intermediate operations can process each element independently:

- `filter`: decides whether to keep or discard an element based on that element alone.
- `map`: transforms each element independently.
- `flatMap`: expands one element into other elements.

These operations are usually called stateless intermediate operations. They do not need to remember previously seen elements to process the current element.

Some operations require state or information from multiple elements:

- `sorted`: needs to determine relative order across the set of elements.
- `distinct`: needs to know whether an element has already been seen.
- Some forms of `limit` and `skip` need to track positions or counts of processed elements.

These are stateful intermediate operations. They may require buffering, synchronization, or coordination across processing partitions. Therefore, a pipeline with `sorted` can consume significantly more memory and work than a pipeline with only `filter` and `map`.

Distinguishing stateless/stateful helps estimate cost, but it is not a promise that every element is always processed exactly once or in a specific function-call order. Rely on the API contract, not on how many times a lambda is invoked in a single test run.

## 8. Encounter Order and Result Ordering

Encounter order is the element order defined by a Stream source if the source is ordered. A `List` has an order based on element position; a `HashSet` does not guarantee a stable iteration order. Operations such as `filter` and `map` on an ordered stream generally preserve encounter order. `sorted` establishes order according to a comparator. `unordered()` allows the pipeline to drop the requirement to maintain encounter order when that requirement is unnecessary.

If you need results in a deterministic order, specify the order explicitly with `sorted` or use an ordered source with an appropriate contract. If a comparator may treat two distinct elements as equal, add a secondary tie-breaker key when a reproducible order is desired. `distinct()` relies on `equals()` and on an ordered stream retains the first element appearing in encounter order.

`findFirst()` selects the first element in encounter order if present; `findAny()` allows selecting any element. When processing in parallel, `findAny()` generally gives the runtime more freedom. Choose the operation that matches the contract: if the application only needs any valid element, do not accidentally require first-element order.

## 9. Side Effects and the Principle of Non-Interference

Functions passed to `filter`, `map`, `flatMap`, `sorted`, or other operations should be stateless and must not interfere with the data source while the pipeline is running. Two concepts to keep in mind:

- **Non-interference:** do not modify the data source during Stream processing in a way that violates the source's contract.
- **Stateless behavior parameter:** the result of processing an element does not depend on mutable state changed by processing other elements.

Example to avoid:

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

List<Integer> doubled = values.stream()
    .map(value -> {
        values.add(value * 2); // Mutating the source while iterating
        return value * 2;
    })
    .collect(Collectors.toList());
```

This code interferes with the source being traversed and can lead to undefined behavior under the Stream contract. Create a new result via the pipeline instead of mutating the source collection.

Another example is using an external counter variable inside a lambda:

```java
int[] counter = {0};
long count = orders.parallelStream()
    .filter(order -> {
        counter[0]++;
        return order.status() == OrderStatus.PAID;
    })
    .count();
```

This is shared state that can cause a race condition during parallel processing. Even if replaced with a thread-safe counter, side effects inside a predicate still make the pipeline harder to optimize and harder to test. If you want to count orders, use `count()` on the filtered pipeline.

Not all side effects are forbidden in every situation, but they should be separated from pure data transformations. If you need to log, store audit records, or call a service, design that as a separate processing step with explicit error handling and ordering.

## 10. Parallel Streams: Same Contract, Different Execution

Parallel processing can be requested using `parallelStream()` or `stream().parallel()`:

```java
long paidCount = orders.parallelStream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .count();
```

The runtime may split the source into parts, process them across multiple threads, and combine the results. For this to be safe, processing functions should have no order-dependent side effects, and aggregation operations must have appropriate combination rules.

A parallel stream is not automatically faster than a sequential stream. The overhead of splitting work, coordinating threads, combining results, and accessing data can outweigh the benefit of parallelism. Small tasks, blocking I/O, poorly splittable sources, or stateful operations may be unsuitable. Measure on data and in an environment close to production.

With an ordered stream, `forEach` does not guarantee that the action is invoked in encounter order; `forEachOrdered` requires executing the action in that order. Requiring order preservation can reduce parallelism. If order is unnecessary, avoid imposing it.

Do not mutate a shared collection from a lambda inside a parallel stream. Use an appropriate collector so the library manages partial accumulation and result combination. With `reduce`, the identity must be valid and the accumulator/combiner must satisfy the associativity properties required by the contract.

## 11. Primitive Streams and Boxing Overhead

Java provides `IntStream`, `LongStream`, and `DoubleStream` for primitive numeric data. They avoid part of the boxing/unboxing overhead when working with `int`, `long`, and `double`:

```java
int totalQuantity = orders.stream()
    .flatMapToInt(order -> order.items().stream()
        .mapToInt(OrderItem::quantity))
    .sum();
```

Primitive streams provide specialized operations such as `sum`, `average`, `min`, `max`, and `summaryStatistics`. When converting back to an object stream, you can use `boxed()`; when converting from objects to primitives, use `mapToInt`, `mapToLong`, or `mapToDouble`.

## 12. I/O Sources and Resource Lifecycle

Some Stream sources are backed by external resources, such as `Files.lines(path)` opening a file to read. Streams of this kind must be closed after use:

```java
try (Stream<String> lines = Files.lines(path)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();
}
```

`try-with-resources` ensures the stream is closed even if an error occurs during processing. Not every Stream needs to be closed: streams backed by ordinary collections do not hold resources requiring release. Check the contract of the specific source.

## 13. Pipeline Testing Mindset

Testing a Stream should verify input-output semantics, edge cases, and ordering assumptions:

| Case | What to Verify |
|---|---|
| Empty source | Empty result list, count of 0, `Optional.empty()`, or correct identity per operation |
| No elements pass `filter` | Result has no elements and terminal operation handles empty case properly |
| Duplicate elements | `distinct()` uses `equals()` and `hashCode()` as expected |
| Equal sort keys | Whether secondary tie-breaker key produces stable order if required by business logic |
| `limit` and `skip` | Whether their placement matches the requirement |
| Source without encounter order | Does not rely on incidental iteration order |
| Parallel stream | No race conditions and results satisfy the same contract |
| Null data | Lambdas and collectors handle nulls according to defined assumptions or rules |

A useful testing approach is to create a small dataset whose results can be calculated by hand, run the pipeline, and compare the full output. For aggregations, check both element count and total value to distinguish "no data" from "total is 0". For pipelines with sorting, include duplicate keys to verify tie-breaking rules.

## 14. When Should You Use Streams?

Streams are well suited when the task primarily involves filtering, transforming, grouping, sorting, aggregating, or checking a dataset. Pipelines make these rules explicit and composable.

Imperative loops may be more appropriate when the workflow has complex branching control flow, needs to pause and resume based on state, requires manual resource management, or has order-dependent side effects. There is no need to force every piece of code into a Stream if a pipeline makes the intent harder to read.

Both styles can coexist: an imperative method coordinates transactions and error handling, while a Stream pipeline inside describes the data transformation. What matters is keeping lambdas clear, avoiding unnecessary side effects, and validating the exact contract of each operation.

## 15. How to Read a Pipeline as a Specification

When reading or designing a pipeline, follow these questions:

1. **What is the source?** A collection, array, generated data, or an I/O resource?
2. **Which elements are kept?** Can the conditions in `filter` be expressed clearly in business terms?
3. **How is the data transformed?** Is `map` one-to-one, or is `flatMap` needed to expand/flatten?
4. **Is there grouping or aggregation?** Is the collector right for sets, multisets, and empty cases?
5. **Does order matter?** Do we need `sorted`, a secondary key, `findFirst`, or `forEachOrdered`?
6. **How is the result consumed?** A list, a map, a count, an optional value, or a final action?
7. **Are there side effects or parallel execution?** Are the functions stateless, non-interfering, and safe for the chosen execution mode?

Java Streams help describe data transformations in a composable way. When treating a pipeline as a specification, the author clarifies the source, conditions, transformations, ordering, and result; the library takes responsibility for coordinating the steps according to the API contract. Mastering that boundary makes programs easier to read, easier to test, and able to leverage lazy evaluation or parallel processing when appropriate.
