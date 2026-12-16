# filter, map, and flatMap to Express Transformation Steps

In **Declarative Programming**, Java Streams allow describing a data processing pipeline using operations such as filtering elements, transforming values, and expanding or flattening results. The three foundational operations are **`filter`**, **`map`**, and **`flatMap`**. They help express which data to keep, what value each element becomes, and how sub-results are combined into a unified stream.

Imagine a list of orders. We want to keep only paid orders (`filter`), convert each order into a report entry containing customer ID and amount (`map`), and then extract all products inside each order (`flatMap`). Each operation clearly states what needs to be achieved at a step; the Stream API handles traversing the source and coordinating the pipeline when a terminal operation is present.

```mermaid
flowchart LR
    A[Input Stream] --> B[filter<br/>Keep elements matching condition]
    B --> C[map<br/>Transform each element into one value]
    C --> D[flatMap<br/>Turn each element into 0..n values and flatten]
    D --> E[Terminal operation<br/>collect, toList, count...]
    E --> F[Result]
```

All three operations are **intermediate operations**, returning a new Stream and generally evaluated lazily. They do not immediately create a result collection when called. A terminal operation such as `toList()`, `collect()`, `count()`, or `forEach()` triggers source traversal and pipeline execution.

## 1. Quick Overview of the Differences

| Operation | Input Function | Role | Result Type |
|---|---|---|---|
| `filter` | `Predicate<T>` | Decides whether to keep or drop each element | Still `Stream<T>` |
| `map` | `Function<T, R>` | Transforms each element into a single value | `Stream<R>` |
| `flatMap` | `Function<T, Stream<R>>` | Turns each element into a sub-Stream and concatenates sub-Streams into one stream | `Stream<R>` |

You can remember them with three questions:

- `filter`: **Which elements are kept?**
- `map`: **What value should each element become?**
- `flatMap`: **What sub-elements does each element produce, and how are they combined into one stream?**

## 2. filter: Selecting Elements That Satisfy a Condition

`filter` accepts a condition function (predicate). For each element, if the predicate returns `true`, the element is kept; if it returns `false`, the element is discarded.

```java
List<Order> paidOrders = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .toList();
```

In this example, the pipeline keeps only orders with status `PAID`. The element type does not change: the input is `Order`, and the output remains `Order`.

In terms of function signature, `filter` has the form:

```java
Stream<T> filter(Predicate<? super T> predicate)
```

`Predicate<T>` represents a condition taking `T` and returning `boolean`. A predicate can be named separately to clarify business rules:

```java
Predicate<Order> isPaid = order -> "PAID".equals(order.status());
Predicate<Order> isHighValue = order ->
    order.totalAmount().compareTo(new BigDecimal("1000000")) > 0;

List<Order> eligibleOrders = orders.stream()
    .filter(isPaid)
    .filter(isHighValue)
    .toList();
```

Two `filter` calls correspond to keeping orders that are both paid and valued over one million. When predicates are pure and independent, conditions can be combined using `and`, `or`, or `negate`:

```java
Predicate<Order> eligible = isPaid.and(isHighValue);
List<Order> eligibleOrders = orders.stream()
    .filter(eligible)
    .toList();
```

### filter Does Not Modify Elements

`filter` determines an element's presence in the result stream. It does not transform objects. If you need to convert `Order` to `OrderSummary`, use `map` after filtering.

### Filtering Early Can Reduce Downstream Work

If a filtering condition relies only on existing data and does not alter semantics, placing `filter` before an expensive transformation typically reduces the number of transformations performed:

```java
List<OrderSummary> summaries = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .map(this::buildSummary)
    .toList();
```

Here, `buildSummary` is only called for paid orders. Do not reorder mechanically: if the predicate needs values produced by `map`, or if functions have observable side effects or exceptions, the two orderings can have different meanings.

## 3. map: Transforming Each Element into a Value

`map` accepts a mapping function (mapper) and applies it to each element. Each input element produces exactly one output value per mapper invocation.

```java
List<String> customerNames = customers.stream()
    .map(Customer::name)
    .toList();
```

The input is `Customer`; the output is `String`. The Stream no longer carries customer objects, only their names.

`Stream.toList()` was added in Java 16 and returns an unmodifiable list. For projects on Java 8–15, you can substitute `.collect(Collectors.toList())`, though this collector makes no specific guarantees about list type or mutability. If you need a guaranteed mutable list, use `.collect(Collectors.toCollection(ArrayList::new))`.

The `record` declarations in the examples below also use syntax finalized in Java 16. On Java 8–15, replace them with regular classes having corresponding constructors, fields, and accessors.

In terms of function signature, `map` has the form:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
```

`Function<T, R>` accepts a value of type `T` and returns a value of type `R`. Therefore, `map` can change types, extract an attribute, normalize data, or construct a new object.

### Extracting an Attribute

```java
List<String> orderIds = orders.stream()
    .map(Order::id)
    .toList();
```

Each order is mapped to its order ID. This is a projection of a single property from an object.

### Creating a New Object

```java
record OrderSummary(String orderId, String customerId, BigDecimal amount) {}

List<OrderSummary> summaries = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .map(order -> new OrderSummary(
        order.id(),
        order.customerId(),
        order.totalAmount()
    ))
    .toList();
```

`map` creates a data model tailored for reporting. Subsequent steps can work with `OrderSummary` without depending on the full `Order` structure.

### Computing a New Value

```java
List<BigDecimal> netAmounts = orders.stream()
    .map(order -> order.unitPrice()
        .multiply(BigDecimal.valueOf(order.quantity()))
        .multiply(BigDecimal.ONE.subtract(order.discountRate())))
    .toList();
```

Each order is converted into the net amount after discount. For monetary data, choose `BigDecimal` along with appropriate scale and rounding rules. The expression above illustrates the calculation; in real applications, clearly define where rounding occurs and how missing `discountRate` is handled.

### map Does Not Automatically Remove null Values

If the mapper returns `null`, `map` does not automatically drop that element. If null values need to be removed, filter explicitly:

```java
List<String> names = customers.stream()
    .map(Customer::optionalDisplayName)
    .filter(Objects::nonNull)
    .toList();
```

However, if a missing value carries business meaning, consider representing it with `Optional` or an explicit result type instead of silently discarding it.

## 4. flatMap: Creating Sub-Streams and Flattening

`flatMap` is used when one input element can produce **zero elements, one element, or multiple elements**. The mapper returns a sub-Stream; `flatMap` concatenates the sub-Streams into a single Stream.

General signature:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper
)
```

The core difference lies in the mapper's return type:

- `map`: `T -> R`, producing one `R` value per `T`.
- `flatMap`: `T -> Stream<R>`, producing a sub-stream containing 0..n `R` values per `T`, then flattening the sub-streams.

### Example: Orders Containing Multiple Items

Suppose each `Order` has a list of `items`. We want to get all items from all orders:

```java
List<OrderItem> allItems = orders.stream()
    .flatMap(order -> order.items().stream())
    .toList();
```

With `map`, the result would be `Stream<List<OrderItem>>`: each order produces a list of items. With `flatMap`, the sub-lists are turned into sub-streams and merged into `Stream<OrderItem>`.

```mermaid
flowchart TD
    A[Order A] --> A1[Item A1]
    A --> A2[Item A2]
    B[Order B] --> B1[Item B1]
    C[Order C] --> C1[Item C1]
    C --> C2[Item C2]
    C --> C3[Item C3]
    A1 --> F[flatMap: a single shared Stream]
    A2 --> F
    B1 --> F
    C1 --> F
    C2 --> F
    C3 --> F
```

If an order has no items, its sub-Stream is empty and contributes no elements to the resulting stream.

`flatMap` closes each sub-Stream after transferring its elements into the result stream. If `items` can be `null`, `order.items().stream()` will throw a `NullPointerException`; normalize the model so collections are always non-null or handle the missing case explicitly, for example:

```java
List<OrderItem> allItems = orders.stream()
    .flatMap(order -> Stream.ofNullable(order.items())
        .flatMap(Collection::stream))
    .toList();
```

`Stream.ofNullable` was added in Java 9 and creates an empty Stream if the argument is `null`. The example above treats a missing item list as an empty list; only use this rule if it matches the intended business semantics.

### Filtering Then Flattening

```java
List<OrderItem> paidItems = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .flatMap(order -> order.items().stream())
    .toList();
```

The pipeline retrieves items only from paid orders. After `flatMap`, subsequent operations work directly with each `OrderItem` without having to deal with individual sub-lists.

### Flattening Nested Lists

```java
List<List<String>> teams = List.of(
    List.of("An", "Bình"),
    List.of("Chi"),
    List.of("Dũng", "Hà")
);

List<String> members = teams.stream()
    .flatMap(List::stream)
    .toList();
```

The result is a continuous list of names: `An`, `Bình`, `Chi`, `Dũng`, `Hà`. `flatMap(List::stream)` flattens exactly one level of nesting. If data is nested multiple levels deep, repeat the operation or use a recursive function suitable for the data structure.

## 5. Comparing map and flatMap Through Data Types

The difference is easiest to see by looking at the Stream type after each step:

```java
Stream<List<OrderItem>> groupedItems = orders.stream()
    .map(Order::items);

Stream<OrderItem> flattenedItems = orders.stream()
    .flatMap(order -> order.items().stream());
```

| Expression | Output Type | Meaning |
|---|---|---|
| `orders.stream()` | `Stream<Order>` | One element per order |
| `.map(Order::items)` | `Stream<List<OrderItem>>` | One list of items per order |
| `.flatMap(o -> o.items().stream())` | `Stream<OrderItem>` | A flat stream of individual items |

If downstream steps need to process individual items, use `flatMap`. If you need to preserve the boundary of each order and its list of items, use `map`.

A practical rule of thumb: when a mapper returns a collection/Stream and you want to process each element inside that collection as an element of the main pipeline, `flatMap` is usually the right choice.

## 6. flatMap with Optional: Representing Potentially Absent Results

`Optional` also has a `flatMap` method, though it differs from `Stream.flatMap` in data types: `Optional.flatMap` accepts a function returning `Optional<R>` and avoids creating a nested `Optional<Optional<R>>`.

```java
Optional<Customer> customer = findCustomer(order.customerId());
Optional<Address> address = customer.flatMap(Customer::primaryAddress);
```

Using `map` in the second step would yield `Optional<Optional<Address>>`. `flatMap` collapses the two layers representing potential absence into a single `Optional<Address>`.

With Streams, an Optional can be turned into a Stream of 0 or 1 elements via `Optional.stream()` (Java 9 and later):

```java
List<Address> addresses = customers.stream()
    .flatMap(customer -> customer.primaryAddress().stream())
    .toList();
```

Customers without a primary address contribute zero elements; customers with an address contribute exactly one address.

## 7. Combining filter, map, and flatMap in a Single Pipeline

The following example finds the names of products in paid orders, keeps only available products, and converts names to uppercase:

```java
List<String> availableProductNames = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .flatMap(order -> order.items().stream())
    .filter(OrderItem::isAvailable)
    .map(item -> item.productName().trim().toUpperCase(Locale.ROOT))
    .distinct()
    .sorted()
    .toList();
```

Reading the pipeline question by question:

1. The first `filter` keeps paid orders.
2. `flatMap` extracts each item from those orders and flattens the sub-lists.
3. The second `filter` keeps available items.
4. `map` normalizes product names to uppercase and trims leading/trailing whitespace.
5. `distinct` removes duplicate names according to string equality rules.
6. `sorted` sorts the names.
7. `toList` triggers the pipeline and produces the result list.

The order of steps expresses the business requirements. If preserving appearance order is required, consider `distinct` and `sorted`: `distinct` keeps the first occurrence in the encounter order of an ordered Stream; `sorted` replaces the order with sorted order.

## 8. Lazy Evaluation and Execution Timing

`filter`, `map`, and `flatMap` are all intermediate operations. Calling them typically only builds the pipeline:

```java
Stream<String> names = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::name);

// customers is not traversed yet just because the names variable was created.
List<String> result = names.toList(); // Terminal operation triggers the pipeline
```

Once a terminal operation is present, the Stream traverses the source and performs the required steps. The pipeline can fuse multiple transformations during traversal instead of creating an intermediate collection after each step.

Some terminal operations can stop early:

```java
boolean hasLargePaidOrder = orders.stream()
    .filter(order -> "PAID".equals(order.status()))
    .anyMatch(order -> order.totalAmount().compareTo(new BigDecimal("5000000")) > 0);
```

`anyMatch` stops once a matching element is found. Thus, downstream mappers or predicates might not be called for every source element. Do not place mandatory side effects in steps that can be skipped due to short-circuiting.

Streams are one-shot: once a terminal operation has executed or the Stream is closed, the same Stream object cannot be reused. If data needs to be processed again, create a new Stream from a re-traversable source, or materialize the result into a collection if appropriate.

## 9. Designing Functions for filter, map, and flatMap

Functions passed into a pipeline should be as predictable as possible. A pure function (pure function) always produces the same output for the same input and does not mutate external state. This keeps testing simple and reduces risks when a Stream executes in parallel or optimizes traversal.

Example of a pure transformation function:

```java
BigDecimal netAmount(Order order) {
    return order.unitPrice()
        .multiply(BigDecimal.valueOf(order.quantity()))
        .multiply(BigDecimal.ONE.subtract(order.discountRate()));
}

List<BigDecimal> amounts = orders.stream()
    .map(this::netAmount)
    .toList();
```

Functions with side effects must be considered carefully:

```java
// Do not use a mapper to execute mandatory business actions.
orders.stream()
    .map(order -> {
        auditService.write(order);
        return order.totalAmount();
    })
    .toList();
```

This pipeline mixes transformation with data writing. If you later change the terminal operation, add short-circuiting, or switch to parallel processing, the count and order of writes may change. Separate write actions into an intentional step, such as an explicit processing loop or an appropriate terminal operation.

### Do Not Assume Execution Order in Parallel Streams

`parallelStream()` can split work into multiple chunks. If a mapper or predicate updates shared variables, calls rate-limited services, or depends on ordering, results can become unpredictable. Use parallel-safe collectors and avoid unnecessary shared mutable state.

```java
Map<String, List<Order>> ordersByCustomer = orders.parallelStream()
    .filter(order -> "PAID".equals(order.status()))
    .collect(Collectors.groupingBy(Order::customerId));
```

`groupingBy` is a collector that builds a result map. If a concurrent collector is needed, consider `groupingByConcurrent` when semantics and ordering allow it. Do not assume parallel is always faster; the overhead of splitting work, combining results, and resource contention can slow down small pipelines.

## 10. Performance and Pipeline Organization

A few principles help keep pipelines understandable and reasonably performant:

- Place cheap and highly selective filters before expensive transformations, provided that reordering preserves meaning.
- Avoid creating intermediate collections just to iterate over them again in the next step; Stream pipelines can fuse intermediate operations.
- Only use `flatMap` when you truly need to flatten sub-results. If grouping needs to be preserved, use `map` and retain nested collections.
- For primitive integer or floating-point data, consider `mapToInt`, `mapToLong`, and `mapToDouble` to avoid unnecessary boxing.
- Do not add `distinct` or `sorted` unless required; they may need to hold state or buffer many elements.
- Measure performance on representative data rather than guessing from line counts.

Example using a primitive stream:

```java
long totalUnits = orderItems.stream()
    .filter(OrderItem::isAvailable)
    .mapToLong(OrderItem::quantity)
    .sum();
```

`mapToLong` converts to a `LongStream`, and then `sum()` computes the total without boxing each quantity into a `Long`.

Java Streams over in-memory collections do not automatically push `filter` or `map` down to a database. If the source is a database, a SQL query or a query DSL capable of translating expressions is usually more appropriate for filtering and projecting at the source before loading data into the application.

## 11. Common Mistakes When Using the Three Operations

| Mistake or Confusion | Accurate Understanding |
|---|---|
| Using `map` to filter elements by returning `null` | `map` does not remove null elements; use `filter` for keep/drop conditions. |
| Using `map` when you need individual elements inside sub-lists | `map` produces `Stream<List<T>>`; use `flatMap` to produce `Stream<T>`. |
| Using `flatMap` and forgetting it drops group boundaries | If you need to know which group an element belongs to, retain the group key in the result object or use a grouped structure. |
| Thinking the pipeline runs immediately upon calling `filter` or `map` | These operations are lazy; a terminal operation triggers evaluation. |
| Using side effects in a mapper to write data | Mapper calls may be deferred, skipped, or run in parallel; separate mandatory actions into an explicit step. |
| Reusing a Stream after a terminal operation | A Stream can only be consumed once; create a new Stream from the source or store the result. |
| Assuming swapping `filter` and `map` is always equivalent | Only swap when both the condition and mapper preserve results, exceptions, and side effects. |
| Assuming `parallelStream` is always faster | Efficiency depends on data size, per-step cost, source, and how results are combined. |

## 12. Pipeline Testing

Testing should verify both results and edge cases:

1. **Testing `filter`:** matching elements, non-matching elements, exact boundary values, null values, and empty sources.
2. **Testing `map`:** verifying output type and values, formulas, rounding, string normalization, and error handling.
3. **Testing `flatMap`:** an element producing 0, 1, or many elements; empty sub-lists; ordering of sub-elements.
4. **Testing composed pipelines:** confirming each step uses the right element type and the final result preserves ordering if required.
5. **Testing short-circuiting:** confirming `findFirst`, `anyMatch`, or `limit` can stop early without altering the required result.
6. **Testing side effects:** ensuring write operations or network calls are not executed unexpectedly or dependent on unguaranteed ordering.
7. **Benchmarking performance:** using representative data to compare early filtering, transformations, flattening, boxing, and parallel execution.

Example test for flattening results:

```java
List<List<Integer>> input = List.of(
    List.of(1, 2),
    List.of(),
    List.of(3)
);

List<Integer> flattened = input.stream()
    .flatMap(List::stream)
    .toList();

assertEquals(List.of(1, 2, 3), flattened);
```

This test confirms that an empty list produces no elements and remaining elements are concatenated into a flat stream in encounter order.

## 13. Self-Check Questions

Suppose you have a list `orders`, where each order has `status` and `items`, and each item has `productName`, `quantity`, and `available`. Write a pipeline to:

- Keep only paid orders.
- Extract all items from those orders.
- Keep only available items.
- Convert each item into a string containing product name and quantity.
- Remove duplicate strings and sort the result.

Then explain to yourself:

- Why does extracting `items` require `flatMap` instead of `map`?
- If an order has no items, what does it contribute to the result?
- If a mapper returns `null`, how does `map` handle it?
- Why do intermediate operations not execute until a terminal operation is present?
- If `map` calls an external service, what can happen when the pipeline runs in parallel or short-circuits?

By distinguishing `filter` for selecting elements, `map` for transforming each element, and `flatMap` for expanding and flattening sub-results, you can construct concise, readable Java Stream pipelines that preserve data semantics. This is a useful declarative way to express in-memory processing steps, while also helping you recognize when filtering and transformation belong closer to the data source.
