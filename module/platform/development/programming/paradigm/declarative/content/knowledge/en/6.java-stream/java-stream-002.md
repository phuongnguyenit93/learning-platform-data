# Data Sources, Intermediate Operations, and Terminal Operations

Java Streams represent data processing as a pipeline: taking data from a source, applying zero or more intermediate operations, and then using a terminal operation to produce a result or perform a required action. This organization aligns with declarative thinking because the author describes the sequence of transformations needed, while the Stream library coordinates traversal and operation composition.

A pipeline typically has the form:

```text
Data source
     |
     v
Intermediate operations
filter -> map -> distinct -> sorted -> ...
     |
     v
Terminal operation
collect / toList / reduce / count / findFirst / ...
     |
     v
Result or action
```

These three components play distinct roles. The source defines the input data and properties such as encounter order. Intermediate operations describe how to filter or transform data and typically return a new Stream. The terminal operation triggers the pipeline and determines how the result is consumed.

## 1. Data Sources: Where Does the Pipeline Start?

A data source (*source*) provides elements to a Stream. The source can be a Collection, an array, an element-generating function, an integer range, an I/O stream, or a custom source via `Spliterator`.

### 1.1. Creating a Stream from a Collection

This is the common approach when data is already in a list or set:

```java
List<String> names = List.of("An", "Bình", "Chi");

Stream<String> stream = names.stream();
```

`stream()` creates a sequential Stream from a Collection. If the Collection has an encounter order, such as a `List`, the Stream generally preserves that element order. For an unordered source like `HashSet`, you should not assume a specific traversal order.

A parallel Stream can be created from a Collection:

```java
Stream<String> parallel = names.parallelStream();
```

Choosing sequential or parallel is an execution property of the pipeline. It does not by itself change the business goal, but it can affect processing order, coordination overhead, and how tasks are partitioned.

### 1.2. Creating a Stream from Arrays and Existing Values

```java
String[] tags = {"java", "sql", "stream"};
Stream<String> tagStream = Arrays.stream(tags);

Stream<Integer> values = Stream.of(10, 20, 30);
```

Elements are provided upfront and the Stream feeds them sequentially into the pipeline. For arrays, the encounter order follows array indices.

### 1.3. Specialized Integer and Floating-Point Sources

Java provides specialized Stream types for primitive types:

```java
IntStream.range(1, 5);       // 1, 2, 3, 4
IntStream.rangeClosed(1, 5); // 1, 2, 3, 4, 5
LongStream.of(100L, 200L);
DoubleStream.of(1.5, 2.5);
```

`IntStream`, `LongStream`, and `DoubleStream` offer operations suited for primitives, such as `sum`, `average`, `min`, and `max`. They help avoid some boxing/unboxing overhead when processing large numbers of values.

### 1.4. On-Demand Generated Sources

A Stream can generate elements using a generator function:

```java
Stream<Integer> generated = Stream.generate(() -> 7);
Stream<Integer> sequence = Stream.iterate(0, n -> n + 1);
```

Both of these sources can produce infinite elements. They are only suitable for pipelines that have a way to bound or short-circuit when a finite result is required.

```java
List<Integer> firstFive = Stream.iterate(0, n -> n + 1)
    .limit(5)
    .toList();
```

`limit(5)` bounds the pipeline to the first five elements. `toList()` consumes the pipeline and produces the result list. `Stream.toList()` was introduced in Java 16; in earlier versions, you can use `collect(Collectors.toList())`.

### 1.5. I/O Sources and Resources Requiring Closing

Some APIs return a Stream tied to an external resource. For example, `Files.lines` reads file contents line by line:

```java
try (Stream<String> lines = Files.lines(Path.of("orders.txt"))) {
    long count = lines
        .filter(line -> !line.isBlank())
        .count();
}
```

A Stream from `Files.lines` must be closed to release file resources. Using `try-with-resources` ensures `close()` is called even if processing throws an exception. A terminal operation like `count()` does not automatically close every Stream; closing responsibility belongs to the API and the caller using resource-backed Streams.

### 1.6. Source Properties Affect Results

When choosing a source, pay attention to these properties:

- **Ordered or unordered:** does the source have a stable encounter order?
- **Finite or infinite:** can the pipeline consume the entire source?
- **Mutable or immutable:** can the data be modified while the Stream is processing?
- **Splittable or not:** does the source support efficient splitting for parallel processing?
- **Resource-managed or not:** does the Stream need to be closed after use?

These properties form part of the pipeline's context. The same sequence of operations can exhibit different observable behavior if the source changes or does not provide the same guarantees.

## 2. Intermediate Operations: Describing How Data Is Transformed

An intermediate operation (*intermediate operation*) takes a Stream and returns another Stream. It can filter elements, transform values, limit element count, deduplicate, or change ordering.

A key point is that intermediate operations are typically evaluated lazily (*lazy*). When calling `filter()` or `map()`, the program primarily constructs the pipeline; source traversal usually begins only when a terminal operation is invoked.

### 2.1. filter: Retaining Elements Matching a Condition

`filter` accepts a predicate, a function returning `true` or `false` for each element:

```java
List<Order> paidOrders = orders.stream()
    .filter(Order::isPaid)
    .toList();
```

The pipeline retains orders for which `isPaid()` returns `true`. The business condition is expressed directly via the predicate, while the library handles applying the predicate to elements of the source.

### 2.2. map: Transforming Each Element

`map` transforms an input element into an output value:

```java
List<String> customerNames = orders.stream()
    .map(Order::customerName)
    .toList();
```

Each `Order` is converted into the customer name. Element count is typically preserved across `map`, even though element values and types may change.

### 2.3. flatMap: Turning Each Element into Multiple Elements

When an object contains a sub-collection of elements, `flatMap` turns the sub-Streams into a single flat Stream:

```java
List<String> allItems = orders.stream()
    .flatMap(order -> order.items().stream())
    .map(Item::name)
    .toList();
```

Each order provides a Stream of items. `flatMap` concatenates the sub-Streams into a shared element stream, and then `map` extracts each item's name. This is how expanding one element into zero, one, or many elements is expressed.

### 2.4. distinct: Removing Duplicate Elements

```java
List<String> uniqueNames = orders.stream()
    .map(Order::customerName)
    .distinct()
    .toList();
```

`distinct()` retains distinct values according to the elements' `equals()` and `hashCode()` rules. For ordered Streams, the first occurrence in encounter order is kept. For custom objects, you must implement equality rules that match the business definition of "duplicate".

### 2.5. sorted: Ordering Elements

```java
List<Order> byAmount = orders.stream()
    .sorted(Comparator.comparing(Order::amount))
    .toList();
```

`sorted()` without arguments uses natural order if the element type implements `Comparable`. A `Comparator` can be passed to specify sorting criteria. For multiple criteria:

```java
List<Order> sortedOrders = orders.stream()
    .sorted(Comparator.comparing(Order::amount)
        .thenComparing(Order::createdAt))
    .toList();
```

`sorted` is a stateful (*stateful*) intermediate operation: it typically needs to collect enough input elements before emitting a complete ordering. Consequently, it can require significant memory and cannot complete on an unbounded infinite source.

### 2.6. limit and skip: Capping or Skipping the Prefix

```java
List<Order> page = orders.stream()
    .skip(20)
    .limit(10)
    .toList();
```

The pipeline skips the first 20 elements and takes at most the next 10 elements in encounter order. If the source is unordered, do not treat this as stable pagination.

### 2.7. peek: Observing Elements in the Pipeline

`peek` is commonly used to observe or log elements as they flow through the pipeline:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .peek(user -> logger.debug("Active user: {}", user.id()))
    .map(User::name)
    .toList();
```

Do not use `peek` to hold critical business logic or side effects that the program depends on. Stream optimizations may elide certain stages or behavioral parameter invocations if doing so does not affect the result under the contract. Use an appropriate terminal operation when intentional side effects are required.

## 3. Stateless and Stateful Intermediate Operations

Intermediate operations are commonly divided into two groups to understand their costs and processing characteristics.

### 3.1. Stateless Operations

Stateless operations process each element without needing to remember previous elements. Typical examples are `filter` and `map`.

```java
List<Integer> squared = values.stream()
    .filter(value -> value > 0)
    .map(value -> value * value)
    .toList();
```

Each value can be checked and transformed independently. This property is generally favorable for parallel processing and reduces the need to store intermediate state.

### 3.2. Stateful Operations

Stateful operations need to observe or remember data across elements. Examples include `distinct`, `sorted`, `skip`, and certain other operations depending on context.

`distinct` needs to know which values have already appeared; `sorted` needs to determine the relative order of elements. These operations may require additional memory and reduce the ability to emit each element immediately as it arrives.

When a pipeline contains multiple stateful operations, consider data size, memory usage, and whether the source is finite. A syntactically short pipeline may still need to process a large volume of data before producing a result.

## 4. Terminal Operations: Triggering the Pipeline and Consuming Results

A terminal operation (*terminal operation*) is the step that consumes the Stream. After a terminal operation has executed, the Stream is considered consumed; you must not continue reusing the same Stream object for another pipeline.

A terminal operation can return a value, a data structure, an `Optional`, or perform an action such as iterating over each element.

### 4.1. collect and toList: Gathering Results into a Data Structure

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .collect(Collectors.toList());
```

`collect` uses a `Collector` to accumulate elements into a result, such as a list, set, or map.

With Java 16 and later, you can write:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .toList();
```

The list returned by `Stream.toList()` is unmodifiable (*unmodifiable*). If you need a list where elements can be added or removed, you can use `collect(Collectors.toCollection(ArrayList::new))`.

### 4.2. count, min, max, and Aggregation Operations

```java
long paidCount = orders.stream()
    .filter(Order::isPaid)
    .count();

Optional<BigDecimal> highestAmount = orders.stream()
    .map(Order::amount)
    .max(BigDecimal::compareTo);
```

`count()` returns the number of elements. `min()` and `max()` return `Optional` because the Stream may be empty. Using `Optional` makes the possibility of an absent value explicit instead of assuming an element always exists.

For `IntStream`, `LongStream`, or `DoubleStream`, specialized aggregations such as `sum()` and `average()` are available:

```java
IntSummaryStatistics stats = values.stream()
    .mapToInt(Integer::intValue)
    .summaryStatistics();
```

### 4.3. reduce: Combining Elements into a Single Value

`reduce` combines multiple elements using an operation to produce an aggregated result:

```java
int total = values.stream()
    .reduce(0, Integer::sum);
```

The value `0` is the identity for addition: combining it with any number yields that same number. The combination operation should be associative (*associative*) so that results remain correct when the engine splits and combines data partitions, especially during parallel processing.

For mutable aggregations such as collecting elements into an `ArrayList`, use `collect` rather than using `reduce` to mutate a shared accumulator object. `collect` is designed for creating and combining result containers.

### 4.4. anyMatch, allMatch, and noneMatch

These operations check a predicate across elements and can terminate early once sufficient information is found:

```java
boolean hasOverdue = invoices.stream()
    .anyMatch(Invoice::isOverdue);

boolean allValid = invoices.stream()
    .allMatch(Invoice::isValid);

boolean noneBlocked = invoices.stream()
    .noneMatch(Invoice::isBlocked);
```

`anyMatch` returns `true` when a matching element is found; `allMatch` returns `false` when a non-matching element is found; `noneMatch` returns `false` when a matching element is found. These operations can stop before traversing the entire source.

On an empty Stream, `anyMatch` returns `false`, while `allMatch` and `noneMatch` return `true`. This is the logical semantics of quantifiers over an empty set and can be surprising if the author does not account for empty sources.

### 4.5. findFirst and findAny

```java
Optional<User> firstAdmin = users.stream()
    .filter(User::isAdmin)
    .findFirst();
```

`findFirst()` finds the first element in encounter order if the source is ordered. `findAny()` allows returning any matching element and is useful when order does not matter, especially in parallel processing.

Both operations return `Optional` because no matching element may exist. Do not call `get()` without checking the Optional's presence state.

### 4.6. forEach and forEachOrdered

```java
users.stream()
    .filter(User::isActive)
    .forEach(user -> sendReminder(user));
```

`forEach` performs an action for each element. In a parallel pipeline, the order of action invocations is not guaranteed to follow encounter order. If actions must execute in encounter order, you can use `forEachOrdered`, though preserving order can limit parallelism benefits.

These operations have explicit side effects. Ensure the action is safe if invoked concurrently or across retries, handle errors appropriately, and do not depend on ordering unless guaranteed by the API.

## 5. Laziness: When Does a Pipeline Actually Run?

Intermediate operations are typically lazy. They describe how to process data without yet consuming it. Only when a terminal operation is present does the pipeline execute.

```java
Stream<String> pipeline = names.stream()
    .filter(name -> {
        System.out.println("filter: " + name);
        return name.startsWith("A");
    })
    .map(name -> {
        System.out.println("map: " + name);
        return name.toUpperCase();
    });

System.out.println("Pipeline created");
List<String> result = pipeline.toList();
```

When calling `stream()`, `filter()`, and `map()`, the data is not necessarily traversed yet. The messages inside the lambdas appear when `toList()` triggers the pipeline.

Laziness has several consequences:

- A pipeline can be constructed first and executed only when the result is needed.
- The engine can fuse multiple operations into a single pass over the source.
- Short-circuiting terminal operations can stop processing early.
- Without a terminal operation, intermediate operations may not execute at all.
- Do not place critical side effects inside intermediate lambdas and assume they are guaranteed to execute a specific number of times.

## 6. Short-Circuiting: Stopping Early Once Enough Results Are Found

Some operations can complete without consuming the entire source. They are called short-circuiting operations (*short-circuiting operations*).

Common short-circuiting operations include:

- Intermediate: `limit` and `takeWhile` in supported Java versions.
- Terminal: `anyMatch`, `allMatch`, `noneMatch`, `findFirst`, and `findAny`.

Example with a potentially infinite source:

```java
Optional<Integer> firstEven = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .findFirst();
```

The pipeline finds the first even number after finitely many elements, so `findFirst()` can terminate even though the source is theoretically infinite.

Conversely:

```java
Optional<Integer> noNegative = Stream.generate(() -> 1)
    .filter(n -> n < 0)
    .findFirst();
```

The source continuously produces `1`, the predicate is never satisfied, so `findFirst()` cannot find a result and the pipeline keeps searching. A short-circuiting operation can only stop early when the stopping condition is actually reached.

Operations that need to consume the entire source, such as sorting or collecting all elements into a list, cannot complete on an unbounded infinite source.

## 7. A Complete Pipeline from Business Requirements

Suppose we need to retrieve unique customer names from paid orders, sorted alphabetically:

```java
List<String> customerNames = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .filter(Objects::nonNull)
    .distinct()
    .sorted()
    .toList();
```

The pipeline can be interpreted as follows:

| Component | Role | Meaning |
| --- | --- | --- |
| `orders.stream()` | Source | Pulls orders from the list. |
| `filter(Order::isPaid)` | Intermediate | Keeps only paid orders. |
| `map(Order::customerName)` | Intermediate | Converts each order to its customer name. |
| `filter(Objects::nonNull)` | Intermediate | Drops names without a value. |
| `distinct()` | Intermediate | Removes duplicate names according to `equals()`. |
| `sorted()` | Intermediate | Sorts names in natural order. |
| `toList()` | Terminal | Consumes the pipeline and creates a list. |

This pipeline clarifies the transformation rules step by step. However, string sorting order may depend on the type's natural comparison rule and may not match every natural-language rule. If locale-specific sorting is required, use `Collator` or a `Comparator` matching the requirement.

## 8. Important Rules When Building Pipelines

### 8.1. A Stream Can Only Be Used Once

After a terminal operation, do not reuse the old Stream:

```java
Stream<String> stream = names.stream();
long count = stream.count();

// Do not reuse stream for a second pipeline.
// stream.forEach(System.out::println);
```

If you need to perform two independent operations, create a new Stream from a source capable of supplying a new Stream, or save the intermediate result into an appropriate data structure.

### 8.2. Behavioral Parameters Should Be Stateless and Non-Interfering

Functions passed to `filter`, `map`, `reduce`, or `forEach` are called behavioral parameters. To keep pipelines easy to reason about, they should:

- Not modify the data source while the pipeline is running (*non-interference*).
- Avoid depending on state that mutates across invocations (*statelessness*).
- Not rely on invocation order when the pipeline does not guarantee ordering.

Example to avoid:

```java
List<Integer> results = new ArrayList<>();

values.parallelStream()
    .filter(value -> value > 0)
    .forEach(value -> results.add(value));
```

`ArrayList` is not safe for concurrent modification by multiple threads. Moreover, the insertion order is not guaranteed. Use an appropriate collection operation instead:

```java
List<Integer> results = values.parallelStream()
    .filter(value -> value > 0)
    .toList();
```

If a mutable list is needed:

```java
List<Integer> results = values.parallelStream()
    .filter(value -> value > 0)
    .collect(Collectors.toCollection(ArrayList::new));
```

### 8.3. Choosing reduce vs. collect Appropriately

`reduce` is suited for combining values via an associative operation, such as summing numbers or finding the maximum. `collect` is suited for accumulating elements into mutable data structures such as a List, Set, or Map.

Do not use `reduce` with a mutable `ArrayList` and mutate the list inside the accumulator. Splitting and combining work in parallel processing can make that usage semantically incorrect or unsafe.

### 8.4. Avoiding Long, Hard-to-Read Pipelines

A pipeline can be concise yet express many rules. Name predicates or mapping functions when they contain complex business logic:

```java
Predicate<Order> eligibleForSettlement = order ->
    order.isPaid() && !order.isRefunded() && order.amount().signum() > 0;

List<Order> eligibleOrders = orders.stream()
    .filter(eligibleForSettlement)
    .toList();
```

Meaningful names make the specification easier to read, test, and reuse.

## 9. Testing Sources and Pipelines

Stream tests should verify both the transformation semantics and source properties.

### 9.1. Testing Input Cases

- Empty source: do `count`, `findFirst`, `allMatch`, and `anyMatch` produce the expected results?
- Duplicate elements: does `distinct` use the right equality rules?
- `null` values: does the pipeline handle them explicitly or throw a `NullPointerException`?
- No matching elements: do `Optional` and match operations return the right results?
- Large sources: do `sorted`, `distinct`, or `collect` have acceptable cost?
- Infinite sources: is the pipeline bounded or can a short-circuiting terminal operation terminate?

### 9.2. Testing Ordering

If the output must follow source order, use an ordered source and verify that operations do not discard order. With parallel processing, distinguish processing order from the result order guaranteed by the API. `forEachOrdered` may be required for ordered side effects, whereas `findAny` is unsuitable if business logic requires the first element.

### 9.3. Testing Side Effects

Check whether lambdas mutate shared state, write files, send notifications, or call external services. If so, determine ordering, invocation count, error behavior, and parallelizability. Do not rely on side effects inside an intermediate operation to verify that the pipeline traversed all elements.

### 9.4. Measuring Performance with Realistic Data

A declarative pipeline is not automatically faster than a loop. Performance evaluation requires measuring on representative data, considering boxing overhead, stateful operations, object allocation, source splittability, and parallel coordination cost. Use parallel streams only when the workload is large enough, splits effectively, and operations are safe under parallel execution.

## 10. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| Calling `filter` or `map` runs the data immediately. | Intermediate operations generally only build the pipeline; the terminal operation triggers consumption. |
| Every Stream is ordered. | Encounter order depends on the source and pipeline operations. |
| `distinct` compares by an arbitrary business field. | It uses the elements' `equals()`/`hashCode()` rules. |
| `forEach` always preserves list order. | In parallel processing, action invocation order is not guaranteed; use `forEachOrdered` when needed. |
| A Stream can be reused after `count()` or `toList()`. | A Stream is a one-shot object; create a new pipeline for another processing pass. |
| A terminal operation automatically closes every Stream. | Resource-backed Streams such as `Files.lines` must be closed per their contract, typically with try-with-resources. |
| Using `parallelStream()` is always faster. | The overhead of splitting, combining, and synchronization may exceed the benefit of parallelism. |
| `peek` can be used to execute business logic. | Do not rely on side effects in intermediate operations; use an intentional terminal operation. |
| Infinite sources can never be processed. | They can be processed if the pipeline bounds the source or finds a result via a short-circuiting operation. |

## 11. Process for Reading a Java Stream Pipeline

When encountering a Stream expression, answer these questions in order:

1. **What is the source?** Collection, array, generator, I/O, or custom source?
2. **What properties does the source have?** Is it ordered, finite, stable, and splittable?
3. **What do the intermediate operations do?** Filter, map, expand, deduplicate, sort, or limit?
4. **Are there stateful operations?** Does the pipeline need to store elements or wait for all data?
5. **What is the terminal operation?** Collect, aggregate, search, check, or perform an action?
6. **Can it terminate early?** Is the short-circuit condition reachable on the source in use?
7. **How are ordering and side effects guaranteed?** Is there dependence on parallelism or shared state?
8. **Do resources need closing?** Is the source tied to a file, connection, or external resource?

## Conclusion

Java Streams organize processing into three parts: a source providing data, intermediate operations describing transformations, and a terminal operation triggering the pipeline to produce a result or perform an action. Laziness allows constructing the pipeline before consuming data, while short-circuiting operations allow stopping early once enough information is obtained.

To use Streams correctly, you need to understand source properties, encounter order, stateful operations, single-use rules, parallel execution, and resource management. When transformation functions have minimal side effects and the result specification is clearly expressed, pipelines become readable, testable, and aligned with declarative thinking.
