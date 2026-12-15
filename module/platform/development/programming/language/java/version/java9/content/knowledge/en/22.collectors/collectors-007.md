# Checking Result Types and Parallel Collection Capability

When using the Stream API, a Collector determines how elements are accumulated and the final result type returned by `collect`. To choose the right collector, you need to understand the three generic type parameters of `Collector<T, A, R>`, the contract for combining partial results, and the three characteristics `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH`.

An important point: **a parallel stream does not require a concurrent collector**. An ordinary collector can still collect safely in parallel by using separate accumulation containers for each partition of data and then combining them. Concurrent reduction is a separate mechanism, used only when the collector and stream satisfy the corresponding conditions.

## 1. Reading the Generic Type Collector<T, A, R>

The `Collector<T, A, R>` interface describes three types:

- `T`: type of input elements from the Stream.
- `A`: type of the intermediate container used to accumulate results.
- `R`: result type returned after finishing the collector.

Example:

~~~java
List<String> names = Stream.of("An", "Binh", "Chi")
        .collect(Collectors.toList());
~~~

Here the input elements are `String`, and the result is declared as `List<String>`. The actual intermediate container type is decided by the collector and is not always the same as the result type.

A collector may use an intermediate type different from the result type. For example, a collector might accumulate into an `ArrayList` and then have its finisher create an unmodifiable `List` to return. Therefore, when reading a collector signature, distinguish `A` from `R` and do not infer the internal container solely from the variable type receiving the result.

## 2. Four Components of a Collector

A Collector is described by its primary functions:

| Component | Role |
|---|---|
| `supplier()` | Creates a new empty accumulation container |
| `accumulator()` | Adds a Stream element into a container |
| `combiner()` | Merges two independent accumulation containers |
| `finisher()` | Transforms the intermediate container into the final result |

Additionally, `characteristics()` declares the collector's characteristics so the Stream implementation can choose an appropriate collection strategy.

For example, a custom collector can use `ArrayList` as the intermediate container and return an unmodifiable copy:

~~~java
Collector<String, List<String>, List<String>> snapshotCollector =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                List::copyOf
        );
~~~

In this example:

- `T` is `String`.
- `A` is `List<String>` used for accumulation.
- `R` is also `List<String>`, but the result is produced via `List.copyOf`.
- `supplier` creates a new `ArrayList`.
- `accumulator` adds a `String`.
- `combiner` appends the right part into the left part.
- `finisher` returns an unmodifiable copy.

Even though `A` and `R` have the same declared type in this example, the finisher still performs a transformation step. The collector therefore does not declare `IDENTITY_FINISH`.

## 3. Three Collector.Characteristics

`Collector.Characteristics` is a set of flags describing how a collector may be executed.

**IDENTITY_FINISH**

The finisher can be skipped because the accumulation container `A` can be used directly as the result `R`. When this characteristic is present, the intermediate type and result type must be compatible under the identity-finish contract.

If the finisher needs to copy, wrap, convert types, or make the result unmodifiable, the collector must not declare this characteristic.

**UNORDERED**

The collection result does not guarantee preserving the Stream's encounter order. This gives the implementation more freedom when combining partial results.

Do not declare `UNORDERED` if the result must preserve input order. This flag does not mean every run is guaranteed to scramble order; it means the collector does not require preserving that order.

**CONCURRENT**

The collector's accumulator can be called concurrently on the same result container. Both the container and the accumulator logic must support this concurrent access.

This characteristic does not imply that every parallel stream collects using a single shared container. Whether concurrent reduction is actually used also depends on encounter order and the `UNORDERED` characteristic.

You can inspect a collector's characteristic set via:

~~~java
System.out.println(Collectors.toList().characteristics());
System.out.println(Collectors.toSet().characteristics());
System.out.println(Collectors.groupingByConcurrent(
        value -> value
).characteristics());
~~~

Standard collectors can have different sets of characteristics. Check the output or API documentation when deciding how to use them; do not add flags to a custom collector unless it fully satisfies the contract.

## 4. Parallel Streams Still Work with Non-Concurrent Collectors

A collector without `CONCURRENT` can still be used with a parallel stream.

With a regular collector, parallel collection typically proceeds as follows:

1. The Stream splits the data into partitions.
2. Each partition gets its own accumulation container created by the supplier.
3. Workers accumulate elements into their own containers.
4. The combiner merges intermediate containers into the combined result.
5. The finisher runs if the collector has a separate finishing step.

Because containers are isolated during accumulation, the accumulator does not need to synchronize itself just because the pipeline is running in parallel. The crucial requirements are that the supplier creates independent containers and the combiner merges those results properly.

Example:

~~~java
List<Integer> values = IntStream.rangeClosed(1, 1000)
        .parallel()
        .boxed()
        .collect(Collectors.toList());
~~~

`Collectors.toList()` is not a concurrent collector, yet it can still collect from a parallel stream. The Stream framework creates and combines the accumulation containers according to the collector's contract.

Do not replace this with mutating a shared `ArrayList` inside `forEach`:

~~~java
List<Integer> unsafe = new ArrayList<>();

IntStream.rangeClosed(1, 1000)
        .parallel()
        .forEach(unsafe::add); // Unsafe when multiple threads concurrently modify ArrayList
~~~

In the latter snippet, multiple threads call `add` concurrently on a non-thread-safe `ArrayList`. Use `collect` so the Stream manages accumulation and combining.

## 5. When Does Concurrent Reduction Occur?

Concurrent reduction lets multiple threads invoke the accumulator concurrently on the same result container instead of maintaining separate containers per partition and combining them.

The conditions under which a Stream may choose concurrent reduction are:

- The pipeline is parallel.
- The collector has the `CONCURRENT` characteristic.
- And either the stream is unordered (has no encounter order), or the collector also has the `UNORDERED` characteristic.

If a collector is concurrent but not unordered, concurrent reduction is only suitable when the stream does not require encounter order. This protects the ordering semantics of ordered pipelines.

Example of a concurrent collector suitable for unordered data:

~~~java
ConcurrentMap<String, Long> counts = words.parallelStream()
        .collect(Collectors.toConcurrentMap(
                word -> word,
                word -> 1L,
                Long::sum
        ));
~~~

`toConcurrentMap` produces a `ConcurrentMap` result and supports merging duplicate keys with the `Long::sum` merge function. The result is the occurrence count of each word.

Do not infer that merely calling `parallel()` causes every collector to share a single container. For collectors without `CONCURRENT`, the Stream may use independent containers and the combiner.

## 6. Choosing Between groupingBy and groupingByConcurrent

These two collectors have similar goals but different execution characteristics.

~~~java
Map<String, List<String>> grouped = words.parallelStream()
        .collect(Collectors.groupingBy(String::toLowerCase));

ConcurrentMap<String, List<String>> concurrentGrouped = words.parallelStream()
        .collect(Collectors.groupingByConcurrent(String::toLowerCase));
~~~

- `groupingBy` builds a Map by key. When used with a parallel stream, intermediate Maps may need to be combined; merging large Maps can be expensive.
- `groupingByConcurrent` returns a `ConcurrentMap` and is a concurrent, unordered collector. It can collect directly into a concurrent structure when the concurrent reduction conditions are met.

Choose `groupingByConcurrent` when encounter order is not required and the data is large enough for concurrent collection to pay off. If you need results ordered according to input order, use `groupingBy` or a structure with an appropriate ordering contract.

Do not assume the Lists inside the returned Map are thread-safe collections that the application can continue mutating concurrently after collection completes. The concurrent characteristic describes the collector's contract during accumulation, not a guarantee that all nested objects in the result are thread-safe for all subsequent operations.

## 7. Checking the Result Types of Common Collectors

The type `R` can be read from the signature and target type of `collect`.

| Collector | Common Result Type | Notes |
|---|---|---|
| `toList()` | `List<T>` | No guarantee on implementation, mutability, serializability, or thread-safety |
| `toSet()` | `Set<T>` | No guarantee on encounter order |
| `toCollection(factory)` | Collection type created by factory | Use when you need a specific collection type |
| `toMap(key, value)` | `Map<K,V>` | Duplicate keys may throw an exception |
| `toConcurrentMap(...)` | `ConcurrentMap<K,V>` | Has a merge overload to handle duplicate keys |
| `groupingBy(...)` | `Map<K,List<T>>` or downstream type | Groups elements by key |
| `groupingByConcurrent(...)` | `ConcurrentMap<K,List<T>>` or downstream type | Collects by group using a concurrent collector |
| `partitioningBy(...)` | `Map<Boolean,D>` | Splits into two groups, true/false |
| `counting()` | `Long` | Counts elements |
| `summingInt(...)` | `Integer` | Sums int values |
| `averagingInt(...)` | `Double` | Arithmetic mean |
| `summarizingInt(...)` | `IntSummaryStatistics` | Count, sum, min, max, average |
| `joining()` | `String` | Concatenates strings |
| `collectingAndThen(downstream, finisher)` | Return type of finisher | Finisher can change the result type |

The types above describe the API return types. Concrete implementations of List or Map may not be guaranteed. If you need a specific collection type, use `toCollection(ArrayList::new)`, `toCollection(TreeSet::new)`, or an appropriate `mapFactory` in the `groupingBy` overload.

Distinguish `Collectors.toList()` from `Stream.toList()`:

- `Collectors.toList()` is a collector; the API documentation makes no guarantees on implementation type, mutability, or thread-safety of the returned List.
- `Stream.toList()` was added in Java 16 and returns an unmodifiable List.
- `Collectors.toUnmodifiableList()` was added in Java 10 and creates an unmodifiable List.

If you need a mutable List, specify it explicitly:

~~~java
ArrayList<String> mutable = words.stream()
        .collect(Collectors.toCollection(ArrayList::new));
~~~

If you need an unmodifiable List on modern Java, you can use `Stream.toList()` or an appropriate unmodifiable collector. Choose based on the target Java version and the contract your application needs.

## 8. Handling Duplicate Keys in toMap

`Collectors.toMap(keyMapper, valueMapper)` returns a Map. If two elements produce the same key, the overload without a merge function throws `IllegalStateException`.

~~~java
Map<String, Integer> lengths = words.stream()
        .collect(Collectors.toMap(
                word -> word,
                String::length
        ));
~~~

If the source can produce duplicate keys, pass a merge function:

~~~java
Map<String, Integer> totalLengths = words.stream()
        .collect(Collectors.toMap(
                word -> word,
                String::length,
                Integer::sum
        ));
~~~

If you need a concrete Map type, use the overload with a map supplier:

~~~java
Map<String, Integer> sorted = words.stream()
        .collect(Collectors.toMap(
                word -> word,
                String::length,
                Integer::sum,
                TreeMap::new
        ));
~~~

For data that needs parallel collection into a concurrent Map, consider `toConcurrentMap` and supply a merge function when keys may collide. Only use a concurrent collector if the ordering and semantics of the result are appropriate.

## 9. Complete Example: Checking Types and Parallel Collection

Create file **CollectorTypesAndParallelDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class CollectorTypesAndParallelDemo {
    public static void main(String[] args) {
        List<String> words = List.of("red", "blue", "red", "green");

        List<String> collected = words.stream()
                .collect(Collectors.toList());

        Set<String> unique = words.stream()
                .collect(Collectors.toSet());

        Map<String, Long> counts = words.stream()
                .collect(Collectors.groupingBy(
                        word -> word,
                        Collectors.counting()
                ));

        ConcurrentMap<String, Long> parallelCounts = words.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        word -> word,
                        word -> 1L,
                        Long::sum
                ));

        List<Integer> numbers = IntStream.rangeClosed(1, 1000)
                .parallel()
                .boxed()
                .collect(Collectors.toList());

        Collector<String, List<String>, List<String>> snapshotCollector =
                Collector.of(
                        ArrayList::new,
                        List::add,
                        (left, right) -> {
                            left.addAll(right);
                            return left;
                        },
                        List::copyOf
                );

        List<String> snapshot = Stream.of("A", "B", "C", "D")
                .parallel()
                .collect(snapshotCollector);

        System.out.println("collected type: List, size=" + collected.size());
        System.out.println("unique size: " + unique.size());
        System.out.println("red count: " + counts.get("red"));
        System.out.println("parallel red count: " + parallelCounts.get("red"));
        System.out.println("parallel number count: " + numbers.size());
        System.out.println("snapshot: " + snapshot);

        try {
            snapshot.add("E");
        } catch (UnsupportedOperationException exception) {
            System.out.println("snapshot is unmodifiable");
        }
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac CollectorTypesAndParallelDemo.java
java CollectorTypesAndParallelDemo
~~~

Stdout output:

~~~text
collected type: List, size=4
unique size: 3
red count: 2
parallel red count: 2
parallel number count: 1000
snapshot: [A, B, C, D]
snapshot is unmodifiable
~~~

Explanation:

- `collected` has declared result type `List<String>`.
- `unique` has result type `Set<String>`; size is 3 because `"red"` is duplicated.
- `counts` is a Map from word to occurrence count.
- `parallelCounts` is a `ConcurrentMap` collected via `toConcurrentMap`.
- `numbers` uses a parallel stream with the ordinary `toList()` collector; parallel reduction does not require a concurrent collector.
- `snapshotCollector` accumulates using separate mutable Lists, combines partial results, and then uses the `List.copyOf` finisher to return an unmodifiable List.

## 10. Rules When Writing a Custom Collector

A custom collector must satisfy the identity and associativity contracts so results remain correct whether the Stream executes sequentially or splits into multiple partitions.

- The supplier must create an appropriate empty container; each invocation must return an independent container.
- The accumulator must update the container with a single input element.
- The combiner must merge two compatible containers and ensure the result is equivalent to accumulating all elements under the contract.
- The finisher must transform the accumulated state into the final result of type `R`.
- Only declare `IDENTITY_FINISH`, `UNORDERED`, or `CONCURRENT` when the implementation strictly fulfills the meaning of each flag.

For non-concurrent collectors, do not share accumulation containers across workers. For concurrent collectors, both the accumulator and the container must genuinely support concurrent updates. Do not mark a collector as concurrent merely because it is used with a parallel stream.

Predicates, mappers, and accumulators should also avoid unnecessary side effects on the source or shared state. Using associative functions that do not interfere with the data being processed helps keep results deterministic and reliable.

## 11. Checklist for Choosing a Collector and Collection Mode

- Identify the input element type `T` and desired result type `R`.
- Distinguish the accumulation container `A` from the final result `R`.
- Use `toCollection` or a `mapFactory` if you need a concrete implementation.
- Use a merge function when `toMap` keys may collide.
- Use a regular collector with a parallel stream when ordered results are needed or when the collector is not concurrent; the Stream will combine separate containers.
- Use a `CONCURRENT` collector when the accumulator and container support concurrency.
- Rely on concurrent reduction only when the pipeline is parallel and both `CONCURRENT` and encounter-order/`UNORDERED` rules are satisfied.
- Use `groupingByConcurrent` or `toConcurrentMap` when unordered semantics fit the business requirements.
- Do not share a mutable `ArrayList` or `HashMap` for multiple threads to update manually in `forEach`.
- Do not infer mutability, ordering, or thread-safety from the `List`/`Map` interface types.

Checking result types and collector characteristics helps you choose the right API, avoid depending on unguaranteed implementation details, and clearly understand when a Stream can collect in parallel or concurrently.