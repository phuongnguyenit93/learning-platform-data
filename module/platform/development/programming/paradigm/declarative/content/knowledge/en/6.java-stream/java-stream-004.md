# Aggregating with reduce or collect According to the Result Contract

Java Streams allow describing how data is transformed into an aggregated result. After filtering, mapping, or sorting elements, we often need to compute a sum, count items, find the maximum value, group elements, or build a new data structure. Two important operations for this work are `reduce()` and `collect()`.

Choosing between them is not merely picking a concise API. You need to determine **the result contract**: whether the result is a single aggregated value or a multi-element container; whether the combination operation is associative; whether encounter order is preserved; how duplicates are handled; and whether the result must be safe under parallel execution.

`reduce()` is appropriate when elements can be combined into a single value using an operation with suitable algebraic properties. `collect()` is appropriate when accumulating elements into a mutable container such as a `List`, `Set`, `Map`, or grouped structure. Clearly understanding the contract ensures the pipeline is both semantically sound and gives the runtime opportunities to split work and combine results.

## 1. Starting from the Result Contract

Suppose there is a list of paid orders. From the same source, the application may require several different results:

- Total revenue: a numeric value.
- Number of orders: a count value.
- Highest-value order: a single element or `Optional`.
- List of orders: a `List` preserving encounter order.
- Set of unique customer IDs: a `Set` eliminating duplicates.
- Map of total revenue per customer: a `Map` from key to aggregated value.

Example data source:

```java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
```

Subsequent aggregations can use the same filtering condition:

```java
long totalAmount = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .mapToLong(Order::amount)
    .sum();

List<Order> orderedOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
```

The first is a single aggregated value; the second is a multi-element container. These two result types lead to different API choices.

## 2. reduce: Combining Multiple Elements into One Value

`reduce()` takes stream elements and combines them using an operation. With addition, each step takes the current result and adds the next element:

\[
(((0 + x_1) + x_2) + x_3) + \cdots + x_n
\]

In Java:

```java
int total = values.stream()
    .reduce(0, Integer::sum);
```

Here, `0` is the identity for addition: adding 0 does not change the value. `Integer::sum` is the accumulator combining the running value with the next element.

### Three Forms of reduce

**Without an identity:**

```java
Optional<Integer> maximum = values.stream()
    .reduce(Integer::max);
```

If the stream is empty, there is no value to return, so the result is `Optional.empty()`. If elements exist, the `Optional` holds the maximum value.

**With an identity:**

```java
int total = values.stream()
    .reduce(0, Integer::sum);
```

The identity is returned when the stream is empty. Therefore, the identity value must truly be neutral for the operation.

**With an accumulator and combiner:**

```java
int total = values.parallelStream()
    .reduce(
        0,
        (subtotal, value) -> subtotal + value,
        Integer::sum
    );
```

The accumulator combines a partial result with a source element. The combiner merges two partial results. This form is useful when the stream can be split into multiple parts for parallel processing.

## 3. Identity and Associativity Are Crucial Requirements

For a reduction to work properly when the runtime changes how partitions are grouped, the operation must satisfy appropriate properties.

### Identity Must Be Neutral

For addition, the identity is 0:

\[
0 + x = x + 0 = x
\]

For multiplication, the identity is 1:

\[
1 \times x = x \times 1 = x
\]

Choosing the wrong identity can produce wrong results even when the stream does not run in parallel. For example, using 1 as the identity for addition inflates the sum by 1.

### The Operation Needs Associativity

Associativity means changing parenthesization does not change the result:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

This property lets the runtime split data into partitions, compute each partition, and combine them in a different order or tree structure.

Integer addition within non-overflow bounds is an intuitive example. Subtraction is not associative:

\[
(10 - 3) - 2 = 5
\]

but:

\[
10 - (3 - 2) = 9
\]

Therefore, do not use subtraction as an arbitrary combination operation in a parallel reduction.

Floating-point numbers also require care. Due to rounding errors, floating-point addition can yield slightly different results when association order changes. If exact reproducibility is required, consider integer types in smallest units, `BigDecimal` with explicit scale/rounding rules, or controlled summation algorithms.

### Accumulator and Combiner Must Be Compatible

For the three-argument form, the combiner must be compatible with the accumulator. Intuitively, processing all data sequentially must be equivalent to splitting the data into partitions, processing each partition, and combining those partial results.

Addition example:

```java
int total = values.parallelStream().reduce(
    0,
    Integer::sum,
    Integer::sum
);
```

The accumulator and combiner both use addition, so grouping does not alter the meaning (assuming no integer overflow and ignoring floating-point rounding).

If the combiner uses a different rule from the accumulator, the result can depend on how the runtime partitions the data. When writing custom reductions, verify identity, associativity, and compatibility instead of just testing a single sequential example.

## 4. reduce Is Not a Tool for Mutating a Shared Container

`reduce()` is designed for value-based reduction. Do not pass a mutable object as the identity and mutate it inside the accumulator:

```java
// Do not use this pattern to collect into a list
List<String> names = stream.reduce(
    new ArrayList<>(),
    (list, value) -> {
        list.add(value);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
```

The reduction identity is not designed as a separate container per branch. When running in parallel, reusing or mutating the same object can cause branches to interfere on shared state, leading to wrong results or concurrency errors.

If you need to accumulate into a mutable container, use `collect()`. This API provides a supplier to create new containers for processing partitions, an accumulator to add elements, and a combiner to merge partial containers.

## 5. collect: Accumulating into a Container

Example collecting customer names into a list:

```java
List<String> names = orders.stream()
    .map(Order::customerName)
    .collect(Collectors.toList());
```

`collect()` allows updating a container during stream traversal. With `Collector`, the process is described by these components:

1. **Supplier:** creates a new container.
2. **Accumulator:** adds a stream element to a container.
3. **Combiner:** merges two partial containers.
4. **Finisher:** converts the accumulated container into the final result if needed.
5. **Characteristics:** declares properties regarding how the collector may be executed.

This model allows the runtime to create multiple independent containers, accumulate across different data partitions, and combine them. This is why `collect()` fits mutable reduction and parallel streams.

### Three-Argument collect Form

Collecting into an `ArrayList` can be expressed directly:

```java
List<String> names = orders.stream()
    .map(Order::customerName)
    .collect(
        ArrayList::new,
        ArrayList::add,
        ArrayList::addAll
    );
```

The supplier `ArrayList::new` creates the container; the accumulator `ArrayList::add` adds elements; the combiner `ArrayList::addAll` appends the right container into the left container. For a stream with encounter order and a collector used according to contract, the result preserves encounter order as defined by pipeline semantics.

## 6. Choosing a Collector Based on Result Structure

The `Collectors` utility class provides many common collectors. Choose based on the structure required by downstream consumers.

### List and Set

```java
List<Order> orderList = orders.stream()
    .collect(Collectors.toList());

Set<String> customerIds = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toSet());
```

`toList()` from `Collectors` makes no guarantee on a specific List implementation or mutability. `Stream.toList()` (from Java 16) returns an unmodifiable list. `toSet()` makes no guarantee on Set type or iteration order. If a specific Set type is required, specify a supplier:

```java
Set<String> customerIdsInEncounterOrder = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toCollection(LinkedHashSet::new));
```

`LinkedHashSet` preserves the insertion order of the first unique occurrence. Use it when both uniqueness and encounter order belong to the contract.

### Map and Handling Duplicate Keys

`toMap()` turns each element into a key-value pair:

```java
Map<String, Order> orderById = orders.stream()
    .collect(Collectors.toMap(
        Order::id,
        Function.identity()
    ));
```

If two elements produce the same key, this overload throws `IllegalStateException`. That is how the API forces the author to specify what duplicate keys mean. If duplicate keys are valid, provide a merge function:

```java
Map<String, Long> amountByCustomer = orders.stream()
    .collect(Collectors.toMap(
        Order::customerId,
        Order::amount,
        Long::sum
    ));
```

The merge function `Long::sum` sums values sharing the same key. If you need to keep the newest order, use a comparator or an explicit selection rule rather than implicitly picking the first element.

To specify the Map type, use the overload with a map supplier:

```java
Map<String, Long> amountByCustomer = orders.stream()
    .collect(Collectors.toMap(
        Order::customerId,
        Order::amount,
        Long::sum,
        LinkedHashMap::new
    ));
```

If Map iteration order is part of the contract, choose a Map type with matching ordering rules and consider both the stream's encounter order and how the collector runs in parallel.

## 7. groupingBy and Nested Collectors

`groupingBy()` groups elements by a classification key. For example, grouping orders by customer:

```java
Map<String, List<Order>> ordersByCustomer = orders.stream()
    .collect(Collectors.groupingBy(Order::customerId));
```

Each key maps to the corresponding list of orders. By default, do not assume a specific Map type or key iteration order. If a specific Map type is needed, pass a map supplier:

```java
Map<String, List<Order>> ordersByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

### Aggregating Directly Within Each Group

You do not necessarily have to create a `List<Order>` for each group and iterate over it again. You can use a downstream collector:

```java
Map<String, Long> revenueByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.summingLong(Order::amount)
    ));
```

The result is the total amount per customer. Some useful downstream collectors:

- `counting()`: counts elements in the group.
- `summingInt()`, `summingLong()`, `summingDouble()`: computes sums.
- `averagingInt()`, `averagingLong()`, `averagingDouble()`: computes averages.
- `maxBy()` and `minBy()`: finds the maximum or minimum element using a comparator.
- `mapping()`: transforms elements before passing them to a downstream collector.
- `toSet()` or `toList()`: collects elements of each group.

For example, obtaining the set of product IDs per customer:

```java
Map<String, Set<String>> productsByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.mapping(
            Order::productId,
            Collectors.toSet()
        )
    ));
```

The result removes duplicate product IDs within each group. If you need to count how many times each product was purchased, use a structure preserving multiplicity, such as a `Map<String, Long>` inside each customer, instead of a `Set`.

### partitioningBy

When splitting into just two groups based on a boolean condition, `partitioningBy()` expresses this directly:

```java
Map<Boolean, List<Order>> paidPartition = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == Status.PAID
    ));
```

The resulting map has two keys `true` and `false`, corresponding to elements matching and not matching the condition. It can be combined with a downstream collector to count or sum within each partition:

```java
Map<Boolean, Long> countByPaidStatus = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == Status.PAID,
        Collectors.counting()
    ));
```

## 8. Collector Characteristics and Parallel Execution

A `Collector` can declare characteristics so the runtime knows how the accumulated result may be used.

| Characteristic | Meaning |
|---|---|
| `CONCURRENT` | The accumulator can be invoked concurrently on the same result container |
| `UNORDERED` | The collector does not require preserving encounter order |
| `IDENTITY_FINISH` | The accumulated container can be used directly as the final result, requiring no finisher conversion |

With a parallel stream, the runtime may create multiple containers and merge them using the combiner. If the collector has `CONCURRENT` and ordering constraints allow it, the runtime can accumulate concurrently into a single container. Do not declare `CONCURRENT` unless the container and accumulator are genuinely thread-safe when mutated by multiple threads simultaneously.

### Why Ordering Can Change Strategy

If the result requires encounter order, the runtime must preserve order according to the contract. This may require merging partial results according to initial positions. If the result does not care about ordering, a collector can declare `UNORDERED`, giving the runtime greater freedom.

For example, if you only need to count paid orders, the order of orders does not matter:

```java
long paidCount = orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .count();
```

Conversely, if a list in encounter order is needed, use a collector and pipeline that preserve encounter order. Do not drop ordering constraints solely for performance if callers actually depend on them.

## 9. Common Design Mistakes

### Using reduce on a Mutable Container

Passing an `ArrayList`, `HashMap`, or other mutable object as the identity of `reduce()` and mutating it directly breaks the reduction contract. Use `collect()` with a supplier, accumulator, and combiner instead.

### Using a Non-Neutral Identity

A wrong identity causes wrong results, especially noticeable when the stream is empty or runs in parallel. Test with empty sources and multiple data partitioning schemes.

### Using Non-Associative Operations

Subtraction, division, or string concatenation with separators that are not carefully designed can yield results depending on grouping. Verify algebraic properties before using parallel reduction.

### Forgetting to Handle Duplicate Keys in toMap

If duplicate keys can occur, the `toMap(keyMapper, valueMapper)` overload will throw an exception. Choose a merge function reflecting business rules: summing, taking min/max, merging sets, or failing intentionally.

### Assuming Collector Types and Ordering

`toSet()` does not guarantee iteration order; `toList()` does not guarantee a concrete implementation type; `groupingBy()` should not be assumed to return an ordered Map by default. If container type or order is required, specify it explicitly.

### Side Effects Outside the Pipeline

Do not update a shared `ArrayList` or `HashMap` from a lambda in `forEach()` or `map()` within a parallel stream. Let the collector manage containers or use a concurrent structure with an explicit contract. Ideally, intermediate transformations should be free of side effects so they are easy to test and reproduce.

## 10. Testing According to the Result Contract

Tests should not merely verify that one example runs successfully. Determine the result type and properties that must hold:

| Contract | What to Verify |
|---|---|
| Sum or count | Identity, empty-source value, overflow, and precision |
| Optional min/max | Empty source, single element, multiple equal elements |
| List | Element count, multiplicity, and encounter order if required |
| Set | Uniqueness, `equals()`/`hashCode()` rules, and order if the Set type guarantees it |
| Map | Duplicate keys, merge function, missing values, and Map type |
| Grouping | Grouping keys, per-group counts, and downstream collector |
| Parallel reduction | Equivalent results between sequential and parallel runs per contract |

Useful test cases:

- Empty stream.
- Single-element stream.
- Multiple elements with the same key or value.
- Duplicate keys in `toMap()`.
- Large numbers that could overflow integer types.
- Floating-point numbers with rounding error.
- Ordered sources and sources without encounter order.
- Running the same pipeline sequentially and in parallel.

For custom reductions, you can test properties by splitting the same data into various partitions, aggregating each partition, and combining them. Results should be equivalent under the chosen contract. With `BigDecimal`, test scale and rounding mode as well if they affect business outcomes.

## 11. Workflow for Choosing reduce vs. collect

Follow these steps:

1. **Determine the result type:** do you need a single value or a container?
2. **Determine the combination rule:** if a single value, does the operation have an identity and associativity?
3. **Determine multiplicity:** do duplicates need to be kept, removed, or counted?
4. **Determine ordering:** is encounter order part of the result contract?
5. **Determine parallelizability:** can the accumulator and combiner partition work safely?
6. **Choose the API:** use `reduce()` for value-based reductions; use `collect()` for mutable containers and built-in collectors.
7. **Test the contract:** verify results with empty data, duplicates, ties, and parallel execution.

Typical choices:

| Goal | Suitable API |
|---|---|
| Sum of ints or longs | `mapToInt().sum()`, `mapToLong().sum()`, or `reduce()` |
| Min/max | `min()`, `max()`, or `reduce()` with appropriate selection |
| Joining strings | `Collectors.joining()` |
| Collecting into List/Set | `collect()` with corresponding collector |
| Map from key to value | `toMap()` and merge function when needed |
| Grouping and aggregating | `groupingBy()` with downstream collector |
| Splitting into two groups by condition | `partitioningBy()` |

Prefer specialized collectors when the library already provides the exact aggregation operation. Standard collectors clearly express intent and allow the runtime to optimize better than an unnecessary custom reduction.

## Conclusion

`reduce()` combines elements into a single value and requires an identity, accumulator, and combiner adhering to appropriate properties, especially in parallel execution. `collect()` accumulates into a mutable container using a supplier, accumulator, combiner, and possibly a finisher. Choose the API based on result type, multiplicity, ordering, and concurrency requirements; explicitly handle duplicate keys, identity, and associativity. When the result contract is accurately described, Java Streams can perform aggregations that are readable, testable, and safely parallelizable.
