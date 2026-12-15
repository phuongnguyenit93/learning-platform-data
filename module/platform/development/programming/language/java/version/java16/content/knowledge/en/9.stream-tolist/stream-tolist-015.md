# Parallel Pipelines and Verifying Result Order of `toList()`

`Stream.toList()` preserves *encounter order* if the stream is ordered. This still holds when the pipeline runs in parallel: `parallelStream()` may process elements across multiple threads and in different execution orders, yet the resulting list is still ordered by the source's encounter order as long as the pipeline retains its ordering property.

It is essential to distinguish **processing order** from **result order**. A parallel stream does not guarantee that mappers or actions are invoked in source order. `toList()` can return a properly ordered list even though elements are processed concurrently; `forEach()` does not guarantee action order. If you need actions executed in encounter order, use `forEachOrdered()`.

## 1. What is encounter order?

Encounter order is the order in which a stream defines elements to be encountered. This order depends on the source and the pipeline operations.

| Source | Encounter order |
| --- | --- |
| `List` and arrays | Yes, following element order in the source. |
| `LinkedHashSet` | Yes, following insertion order. |
| `TreeSet` | Yes, following the set's sorted order. |
| `HashSet` | No guaranteed iteration order. |
| `Stream.generate()` | No guaranteed encounter order. |
| `Stream.iterate()` | Yes, following the order of generated values. |

For example, with a `List`, the stream has an encounter order matching the list's order:

```java
import java.util.List;

List<String> source = List.of("A", "B", "C", "D");
List<String> result = source.stream().toList();

System.out.println(result); // [A, B, C, D]
```

`toList()` does not automatically sort alphabetically, chronologically, or by a business property. It preserves the encounter order supplied by the pipeline.

## 2. Parallel streams still preserve result order for ordered sources

When calling `parallelStream()` on a `List`, the source still has an encounter order. If the pipeline does not remove the ordering requirement, `toList()` must return the result in that order:

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

List<Integer> sequential = source.stream()
    .map(number -> number * 10)
    .toList();

List<Integer> parallel = source.parallelStream()
    .map(number -> number * 10)
    .toList();

System.out.println(sequential); // [10, 20, 30, 40, 50, 60]
System.out.println(parallel);   // [10, 20, 30, 40, 50, 60]
```

Mapping operations in the parallel pipeline can execute concurrently, yet results are still assembled in encounter order. You do not need to manually number elements or re-sort just to restore the order of an ordered stream.

This is a guarantee about the pipeline's result, not a guarantee that lambdas are called sequentially in source order. If a mapper logs messages, updates shared variables, or calls an external system, the order of side effects can differ from the order of the resulting list.

## 3. Execution order is not encounter order

The following code may run actions on multiple threads and does not guarantee print order:

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

source.parallelStream()
    .forEach(System.out::println);
```

Console output may appear in different orders across runs. This is not a bug in `parallelStream()`: `forEach()` does not promise that actions are invoked in encounter order on a parallel stream.

If you want actions executed in source order, use `forEachOrdered()`:

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

source.parallelStream()
    .forEachOrdered(System.out::println);
```

Actions in `forEachOrdered()` execute in encounter order. They do not necessarily run on the same thread; what is guaranteed is the order of actions. Requiring order can reduce effective parallelism because actions must be coordinated sequentially.

| Terminal operation | On an ordered parallel stream |
| --- | --- |
| `toList()` | Returns a list in encounter order. |
| `forEach()` | Does not guarantee action execution order. |
| `forEachOrdered()` | Executes actions in encounter order. |
| `findFirst()` | Returns the first element in encounter order. |
| `findAny()` | May return any matching element; does not guarantee the first element. |

## 4. Use side-effect-free mappers for predictable results

A mapper should transform an element and return a value, without depending on execution order or shared state:

```java
import java.util.List;

List<String> names = List.of("an", "binh", "chi", "dung");

List<String> normalized = names.parallelStream()
    .map(String::toUpperCase)
    .toList();

System.out.println(normalized); // [AN, BINH, CHI, DUNG]
```

Each mapping is independent of other elements. The pipeline can perform work concurrently while still returning the list in encounter order.

Avoid using shared counters or mutable collections inside a mapper:

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

// Do not do this: multiple threads concurrently updating an unsynchronized mutable variable.
int[] counter = { 0 };
List<Integer> result = source.parallelStream()
    .map(value -> ++counter[0])
    .toList();
```

The increment order of `counter` depends on thread scheduling and can suffer from race conditions. If you need to number elements in source order, perform that step in an order-preserving way—such as using `IntStream.range()` on an indexed list or processing sequentially. Do not use side effects in lambdas to infer element position.

If you need to accumulate data, use a collector instead of manually adding to a shared `ArrayList` in `forEach()`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("an", "binh", "chi", "dung");

List<String> result = source.parallelStream()
    .map(String::toUpperCase)
    .collect(Collectors.toCollection(ArrayList::new));
```

The collector manages accumulation containers and combines them according to the reduction contract. For an ordered stream, a suitable collector preserves encounter order. The resulting `ArrayList` remains an ordinary collection and does not automatically become thread-safe after collection.

## 5. With unordered sources, `toList()` does not produce a stable order

With a source like `HashSet`, there is no guaranteed encounter order. `toList()` simply collects elements in whatever way the stream supplies them; you cannot assume the result always has a specific order:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<String> source = new HashSet<>(List.of("An", "Bình", "Chi", "Dung"));
List<String> result = source.parallelStream().toList();

System.out.println(result); // Order is not guaranteed by HashSet
```

Do not write tests requiring the result of this example to match one fixed order. If business logic requires a specific order, choose an ordered source or sort explicitly.

Example using `sorted()` to establish natural order:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<String> source = new HashSet<>(List.of("An", "Bình", "Chi", "Dung"));

List<String> sorted = source.stream()
    .sorted()
    .toList();

System.out.println(sorted); // [An, Bình, Chi, Dung]
```

Or specify a comparator:

```java
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<String> source = new HashSet<>(List.of("An", "Bình", "Chi", "Dung"));

Comparator<String> byLengthThenName = Comparator.comparingInt(String::length)
    .thenComparing(Comparator.naturalOrder());

List<String> byLength = source.stream()
    .sorted(byLengthThenName)
    .toList();
```

The second comparator breaks ties when two strings have the same length. If you only compare lengths without a tie-breaker, elements considered equal by the comparator may have no guaranteed relative order when the source has no encounter order.

## 6. `unordered()` removes ordering constraints; it is not a shuffle operation

`unordered()` returns a stream that makes no commitment to encounter order. This method does not mean shuffling elements via a random algorithm; it allows downstream operations not to preserve source order.

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

List<Integer> ordered = source.parallelStream().toList();
List<Integer> withoutOrderGuarantee = source.parallelStream()
    .unordered()
    .toList();
```

`ordered` preserves the source list's order. For `withoutOrderGuarantee`, you must not rely on a specific result order, even if one run happens to return the original order.

Call `unordered()` only when business logic does not care about encounter order. Some operations can execute more efficiently without coordinating order, especially in parallel pipelines. However, actual benefit depends on source, pipeline, and workload; measure rather than assuming adding `unordered()` is always faster.

## 7. `limit()` on parallel streams and taking an exact prefix

With an ordered stream, `limit(n)` must select the exact first `n` elements in encounter order. In a parallel pipeline, coordinating to determine this prefix can incur significant overhead:

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12);

List<Integer> firstTen = source.parallelStream()
    .limit(10)
    .toList();
```

If business logic only needs any 10 elements and does not require preserving order, you can drop the ordering constraint before `limit()`:

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12);

List<Integer> anyTen = source.parallelStream()
    .unordered()
    .limit(10)
    .toList();
```

The two snippets have different contracts. `firstTen` is a prefix in source order; `anyTen` can be any 10 elements. Do not switch to `unordered()` if users need the first page, ordered top-N, or a deterministic subset by encounter order.

## 8. Verifying order with deterministic tests

When the source is ordered and the pipeline preserves encounter order, tests should verify the exact resulting list using `equals()` or an equivalent assertion:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class ParallelToListTest {
    @Test
    void preservesEncounterOrderForParallelStream() {
        List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

        List<Integer> result = source.parallelStream()
            .map(number -> number * 10)
            .toList();

        assertEquals(List.of(10, 20, 30, 40, 50, 60), result);
    }
}
```

This test does not check which thread processed which element first. It checks the contract that matters to callers: the output list preserves the source's encounter order.

If the pipeline called `unordered()` or the source has no encounter order, test the true business property instead of asserting an unguaranteed order. If order does not matter yet duplicate elements still matter, compare value frequencies; converting to a `Set` loses occurrence count information.

Do not use `Thread.sleep()` to force a desired execution schedule and then assert order. Schedulers can differ across machines, load, and runs; tests must rely on API guarantees, not incidental execution timing.

## 9. Choosing an approach by ordering requirements

| Requirement | Approach |
| --- | --- |
| Preserve source order in the resulting list | Use an ordered stream and `toList()`, even when the pipeline is parallel. |
| Run actions in source order | Use `forEachOrdered()` or process sequentially if appropriate. |
| Order does not matter, want to relax pipeline constraints | Consider `unordered()` and benchmark performance. |
| Need a specific business order | Use `sorted(comparator)` before `toList()`. |
| Only need the first element in source order | Use `findFirst()`. |
| Accept any matching element | Use `findAny()`, especially when parallel. |
| Need to verify stable results | Assert contents and order only when the API guarantees encounter order. |

## 10. Key takeaways

- `toList()` preserves encounter order if the stream has an encounter order.
- A parallel stream may process elements in any order yet still return a list in encounter order.
- `forEach()` does not guarantee action order on a parallel stream; `forEachOrdered()` does.
- `unordered()` removes the ordering constraint; it is not a shuffle operation.
- `HashSet` does not guarantee iteration order; use `sorted()` or an ordered source when a stable result is needed.
- `unordered().limit(n)` may select a different subset than `limit(n)` on an ordered stream.
- Keep mappers/stateless operations side-effect-free to avoid race conditions and unpredictable results.
- Test the result contract, not thread scheduling.

Separate the two requirements: what order the final list must have, and what order actions during processing must run in. `toList()` handles result ordering according to encounter order; if you need to control the order of side effects, choose an appropriate terminal operation and avoid depending on thread scheduling.

## References

- [Stream.toList(), parallel streams, and encounter order – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [Stream – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [java.util.stream package – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Spliterator – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Spliterator.html)
- [Collection.stream() and Collection.parallelStream() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html)
