# Avoiding Shared State and Side Effects in Stream Pipelines

The Stream API helps describe data processing in steps such as filtering, transforming, and aggregating. A pipeline is easy to understand and reliable when each step primarily takes input data, computes a result, and passes that result onward. If a lambda modifies an external variable, mutates the data source, or depends on state that can change during execution, the pipeline becomes unpredictable. This risk increases sharply when switching from a sequential stream to a parallel stream.

The practical principle is to keep functions passed into a pipeline *stateless* and *non-interfering*, avoid using external mutable state to accumulate results, and let collectors manage data aggregation. When genuine side effects are needed, such as writing data to an external system, place them in an appropriate terminal step and control ordering, errors, and parallel execution.

## 1. How Does a Pipeline Execute?

A stream pipeline typically has three parts:

1. **Data source:** a collection, array, I/O source, or another element-generating source.
2. **Intermediate operations:** `filter`, `map`, `flatMap`, `distinct`, `sorted`, etc. These steps construct the next pipeline stage and are usually executed lazily.
3. **Terminal operation:** `toList`, `collect`, `reduce`, `count`, `forEach`, etc. This step triggers processing and produces the final result or effect.

Example:

```java
List<String> result = names.stream()
        .filter(name -> !name.isBlank())
        .map(String::strip)
        .toList();
```

`filter` decides which elements are kept; `map` transforms each element into a new value; `toList` collects the results. The first two lambdas do not need to modify the source collection or an external variable. As a result, the pipeline can be read left-to-right following the data flow.

Because intermediate operations are lazy, merely declaring a pipeline does not mean all lambdas have executed. The terminal operation drives traversal and pipeline execution; some terminal operations can stop early once sufficient results are obtained.

## 2. What Do Stateless and Non-Interfering Mean?

**Stateless:** the result of processing an element does not depend on external mutable state or on whether another element was processed beforehand. Given the same input, the lambda should produce the same result according to its logic.

Stateless example:

```java
Predicate<String> nonBlank = value -> !value.isBlank();
Function<String, String> normalized = String::strip;
```

Stateful example:

```java
Set<String> seen = new HashSet<>();
List<String> unique = names.stream()
        .filter(seen::add)
        .toList();
```

The predicate `seen::add` mutates an external `Set` and its outcome depends on previously encountered elements. In a sequential stream, this snippet may happen to produce the desired output in some cases, yet its behavior depends on state and is unsafe when switched to a parallel stream. Use `distinct()` to express the intent of removing duplicates:

```java
List<String> unique = names.stream()
        .distinct()
        .toList();
```

**Non-interfering:** the lambda does not modify the stream's source while the pipeline is processing that source. Do not add or remove elements from the source collection inside `filter`, `map`, `peek`, or `forEach` of the very pipeline traversing that collection.

Do not confuse a *stateful lambda* with a *stateful intermediate operation*. Operations like `distinct()` or `sorted()` may need to maintain internal state to fulfill the API contract. That state is managed by the Stream implementation. What must be avoided is lambdas mutating shared external state or modifying the data source.

## 3. Why Does Shared State Cause Bugs?

Consider a variable or collection declared outside the pipeline and updated concurrently by multiple lambdas. In a parallel stream, elements may be processed concurrently across multiple threads. If threads concurrently modify an `ArrayList`, `HashMap`, counter, or mutable object without proper synchronization, the program can suffer race conditions, lost updates, inconsistent results, or data structure corruption.

The following example is unsafe:

```java
List<String> customers = new ArrayList<>();
orders.parallelStream()
        .forEach(order -> customers.add(order.customer()));
```

`ArrayList` does not support concurrent element addition from multiple threads. Moreover, insertion order may vary across runs. Replacing `ArrayList` with a thread-safe collection also may not satisfy requirements for ordering, uniqueness, or aggregation; first choose the right way to express the result using a collector.

Another mistake is updating an external counter inside `map` or `filter`: the lambda is no longer an independent transformation, and updates can race across threads. If the goal is to count elements, use the terminal operation `count()` or an appropriate collector.

## 4. Use collect Instead of Shared Mutable Variables

`collect()` is designed to gather elements into a result. With standard collectors, the framework manages intermediate accumulation containers and combines them according to the collector's contract, even when the pipeline executes in parallel and the collector does not require a single container shared across threads.

For example, instead of updating an external `Map` inside `forEach`, use `groupingBy` and `summingInt`:

```java
Map<String, Integer> totals = orders.stream().collect(
        Collectors.groupingBy(
                Order::customer,
                LinkedHashMap::new,
                Collectors.summingInt(Order::amount)
        )
);
```

The collector creates the result map, groups orders by customer, and sums amounts within each group. There is no need to manually manage `containsKey`, `put`, or map state outside the lambda.

If a modifiable result collection is needed, specify the implementation with `toCollection`:

```java
List<Order> editable = orders.stream()
        .filter(order -> order.amount() >= 100)
        .collect(Collectors.toCollection(ArrayList::new));
```

This clearly states that the result must be a mutable `ArrayList`. `Stream.toList()` returns an unmodifiable list; `Collectors.toList()` makes no specific guarantee about implementation or mutability. When mutability is a requirement, `Collectors.toCollection(ArrayList::new)` is clearer.

## 5. Choosing reduce or collect

Use `reduce()` when combining values into a single result using an associative combining operation with an appropriate identity. For example, summing amounts:

```java
int total = orders.parallelStream()
        .mapToInt(Order::amount)
        .sum();
```

Integer addition has identity `0`, so the sum can be computed over chunks and then combined. `sum()`, `min()`, `max()`, or a contract-compliant `reduce` suit this form of value aggregation.

Do not use `reduce()` with a shared mutable accumulator or mutable identity. For example, using the same `StringBuilder` as an identity and mutating it inside the accumulator can cause parallel branches to share the same object or combine results incorrectly.

When accumulating into a mutable container like `ArrayList`, `StringBuilder`, or `Map`, use `collect()` with appropriate supplier, accumulator, and combiner, or a standard collector. `collect()` is specifically designed for mutable reduction; `reduce()` is designed for value combination.

## 6. Side Effects in Terminal Operations

Not all side effects are forbidden. Programs may need to send messages, write logs, write files, or update external systems. The important point is recognizing that side effects should not be hidden inside an intermediate operation meant for data transformation.

`forEach()` is a terminal operation intended for performing an action on elements. On a parallel stream, actions may execute concurrently without guaranteeing encounter order. Use it only when the action is independent across elements or the target has appropriate synchronization.

`forEachOrdered()` preserves encounter order for ordered streams, though it can reduce parallelizability. Use it when external action order is a business requirement; do not use it merely to paper over a design that relies on shared state.

Before performing I/O or external service calls inside a terminal action, consider partial failures, retries, idempotency, and rate limits. A parallel stream does not automatically create atomic transactions for external effects.

## 7. Do Not Use peek for Business Logic

`peek()` is primarily intended to help observe and debug element flow:

```java
List<String> normalized = names.stream()
        .peek(name -> System.out.println("Before: " + name))
        .map(String::strip)
        .toList();
```

Do not use `peek()` to update a database, increment a business counter, or write mandatory state. Pipelines are lazy and implementations may optimize processing; in some cases, the terminal operation result can be determined without traversing every element. For instance, `count()` on a sized source may skip certain intermediate operations that do not affect the outcome, so you must not rely on `peek()` to guarantee an action executes.

If an action is mandatory, place it in a terminal operation or in a processing step with an explicit execution contract.

## 8. Complete Example: Pipeline Without Shared State

The example below filters orders, converts them to labels, groups revenue by customer, and computes the total using a parallel stream. Transformations do not mutate the source; grouping is managed by collectors.

Create file `StreamPipelineSafety.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class StreamPipelineSafety {
    record Order(String customer, int amount) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("An", 120),
                new Order("Binh", 80),
                new Order("An", 50),
                new Order("Chi", 200)
        );

        List<String> qualified = orders.stream()
                .filter(order -> order.amount() >= 100)
                .map(order -> order.customer() + ":" + order.amount())
                .toList();
        System.out.println("Qualified: " + qualified);

        Map<String, Integer> totals = orders.stream().collect(
                Collectors.groupingBy(
                        Order::customer,
                        LinkedHashMap::new,
                        Collectors.summingInt(Order::amount)
                )
        );
        System.out.println("Totals: " + totals);

        int total = orders.parallelStream()
                .mapToInt(Order::amount)
                .sum();
        System.out.println("Total: " + total);

        List<Order> editable = orders.stream()
                .filter(order -> order.amount() >= 100)
                .collect(Collectors.toCollection(ArrayList::new));
        editable.add(new Order("An", 30));
        System.out.println("Editable result size: " + editable.size());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 StreamPipelineSafety.java
java StreamPipelineSafety
```

Stdout output:

```text
Qualified: [An:120, Chi:200]
Totals: {An=170, Binh=80, Chi=200}
Total: 450
Editable result size: 3
```

`LinkedHashMap` in the example preserves group order by first appearance in the sequential stream, keeping stdout deterministic. The sum uses a parallel stream without order dependence because addition is associative. The mutable list is created separately by a collector; the source collection remains untouched.

## 9. Pipeline Checklist

1. Keep `filter`, `map`, and other behavioral parameters independent of external mutable state.
2. Do not modify the source collection while the pipeline is traversing that collection.
3. Do not use a shared `ArrayList`, `HashMap`, or counter to accumulate results from `parallelStream().forEach(...)`.
4. Use `distinct`, `groupingBy`, `mapping`, `summingInt`, `count`, or an appropriate collector instead of managing state manually.
5. Use `reduce` for associative value combination with an identity; use `collect` for mutable reduction.
6. Use `forEach` only when an action at the terminal stage is genuinely needed; consider ordering and safety under parallel execution.
7. Use `peek` for debugging, not to execute mandatory business logic.
8. Switch to parallel streams only when the workload fits, processing is safe, and parallel overhead is worthwhile; parallel does not automatically make a pipeline faster.

A well-written pipeline describes data flowing through clear transformations. Avoiding shared state and side effects in intermediate operations makes programs easier to test, less dependent on execution order, and safer to parallelize when operations satisfy the Stream API requirements.
