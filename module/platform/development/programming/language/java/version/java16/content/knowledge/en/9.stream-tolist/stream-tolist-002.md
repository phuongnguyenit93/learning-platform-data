# Encounter Order of the Resulting List with Ordered Sources

`Stream.toList()` collects the elements of a pipeline into a `List`. If the stream has an **encounter order**, the resulting list preserves that exact order. The method does not automatically sort elements by value, time, or any business criterion; it reflects the order defined by the pipeline.

This is especially useful when the result needs to preserve the original order of the data, such as a task list in its existing priority order, lines in a file, or records in their order of appearance. If you want a different order, define that order explicitly in the pipeline.

## 1. What is encounter order?

Encounter order is the order a stream defines when traversing elements. This order depends on the data source and the intermediate operations applied.

For example, a `List` has elements in the order `["B", "A", "C", "D"]`. When using `filter` to remove `C` and then `map` to convert letters to lowercase, the remaining elements still appear in their original relative order:

```java
import java.util.List;

List<String> result = List.of("B", "A", "C", "D").stream()
    .filter(value -> !value.equals("C"))
    .map(String::toLowerCase)
    .toList();

System.out.println(result);
// [b, a, d]
```

`toList()` preserves the order `b`, `a`, `d`. It does not automatically change it to `[a, b, d]`; to sort alphabetically, you need to call `sorted()`.

## 2. Which sources have an encounter order?

Not every stream has a guaranteed order. Check the type of collection or data source before relying on element positions in the result.

| Stream source | Encounter order | Meaning when calling `toList()` |
| --- | --- | --- |
| `List` or array | Yes | Preserves the order of elements in the list or array. |
| `LinkedHashSet` | Yes | Preserves iteration order, typically matching insertion order. |
| `TreeSet` | Yes | Preserves iteration order according to natural order or the set's comparator. |
| `HashSet` | Not guaranteed | Do not rely on a specific order of the resulting list. |
| `HashMap.entrySet()` or `Map.of(...).entrySet()` | Not guaranteed | Entry iteration order is not a contract to rely on. |
| `Stream.iterate(...)` | Yes | Preserves the generation order from the seed and the next-element function. |
| `Stream.generate(...)` | No | No defined encounter order. |

For example, with `LinkedHashSet`, iteration order is preserved when converting to a list:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

Set<String> steps = new LinkedHashSet<>();
steps.add("Receive request");
steps.add("Process data");
steps.add("Return result");

List<String> workflow = steps.stream().toList();
System.out.println(workflow);
// [Receive request, Process data, Return result]
```

Conversely, `HashSet` does not guarantee iteration order. One run may happen to produce a predictable order, but the program must not treat that order as a stable contract.

## 3. Operations that affect encounter order

Intermediate operations can preserve, impose, or remove encounter order. Common behaviors include:

| Operation | Effect on order |
| --- | --- |
| `filter(...)` | Preserves the relative order of elements that pass the condition. |
| `map(...)` | Preserves relative positions; transforms element values or types without sorting. |
| `flatMap(...)` | Preserves the order of the outer source elements; within each group, order depends on the sub-stream's encounter order if any. |
| `distinct()` | For an ordered stream, retains the first occurrence in each group of duplicate elements. |
| `sorted()` | Imposes order according to natural order or the provided comparator. For an ordered stream, the sort is stable. |
| `unordered()` | Removes the stream's encounter order constraint. |

### Sorting by business rules

If you need a list ordered by a specific criterion, express that criterion with a `Comparator`. The following example sorts tasks by descending priority, then by ascending task code to break ties for equal priorities:

```java
import java.util.Comparator;
import java.util.List;

record Task(String code, int priority) {}

List<Task> tasks = List.of(
    new Task("CV-03", 2),
    new Task("CV-02", 3),
    new Task("CV-01", 3),
    new Task("CV-04", 1)
);

List<Task> orderedTasks = tasks.stream()
    .sorted(Comparator.comparingInt(Task::priority)
        .reversed()
        .thenComparing(Task::code))
    .toList();

System.out.println(orderedTasks);
// [Task[code=CV-01, priority=3], Task[code=CV-02, priority=3],
//  Task[code=CV-03, priority=2], Task[code=CV-04, priority=1]]
```

`sorted()` is a stateful intermediate operation: it needs to inspect the elements to determine the order before emitting results. For an ordered stream, a stable sort means that if the comparator treats two elements as equal, their original relative order is preserved. In the example above, `thenComparing(Task::code)` adds an explicit tie-breaker, preventing the result from depending on source order when two tasks share the same priority.

## 4. Encounter order in parallel streams

Converting an ordered stream to a parallel stream does not automatically discard encounter order. As long as the pipeline retains an ordering constraint, `toList()` continues to build the list in that order, even though elements may be processed on different threads.

```java
import java.util.List;

List<Integer> doubled = List.of(1, 2, 3, 4, 5).parallelStream()
    .map(number -> number * 2)
    .toList();

System.out.println(doubled);
// [2, 4, 6, 8, 10]
```

Processing order and result order are two different concepts. One element may be processed before an element that precedes it in the source, yet `toList()` still assembles the result according to the guaranteed encounter order.

This does not mean every terminal operation preserves order. With a parallel stream, `forEach()` does not guarantee executing the action in encounter order. If you need to execute the action sequentially in source order, use `forEachOrdered()`:

```java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4, 5);

numbers.parallelStream().forEach(System.out::println);
// Print order of lines is not guaranteed.

numbers.parallelStream().forEachOrdered(System.out::println);
// Guaranteed to print in order 1, 2, 3, 4, 5.
```

`forEachOrdered()` can limit parallelism because the action must run in order. For operations that only collect results into a list, use `toList()` and let the pipeline preserve encounter order when business logic requires it.

## 5. When should you use `unordered()`?

`unordered()` returns a stream that no longer has an encounter order constraint. This method **does not shuffle data** and does not promise that the result order will change. It allows the implementation to choose a processing strategy that does not maintain order, which can be useful for certain parallel pipelines or stateful operations like `distinct()`.

```java
import java.util.List;

List<Integer> selected = List.of(8, 3, 6, 1, 4, 9).parallelStream()
    .unordered()
    .filter(number -> number % 2 == 0)
    .toList();

// Do not assume the result is always [8, 6, 4].
```

Call `unordered()` only when program logic does not depend on order. If the result must be presented in a deterministic order, preserve encounter order or impose an order with `sorted(...)` before `toList()`.

## 6. Creating an explicit order from an unordered source

When data comes from an unordered source but the UI or business logic needs a stable result, sort by a deterministic key. For example, `Map.of(...)` does not provide an iteration order to rely on; you can sort entries by key before collecting:

```java
import java.util.List;
import java.util.Map;

Map<String, Integer> scores = Map.of(
    "Chi", 9,
    "An", 8,
    "Bình", 10
);

List<String> names = scores.entrySet().stream()
    .sorted(Map.Entry.comparingByKey())
    .map(Map.Entry::getKey)
    .toList();

System.out.println(names);
// [An, Bình, Chi]
```

If multiple elements share the same sort key, add a secondary criterion with `thenComparing(...)` to define the order between them clearly. This is especially important when the result is used for display, exporting reports, comparing snapshots, or generating data that must repeat consistently.

## 7. Checklist when using `Stream.toList()`

- Determine whether the source has an encounter order before relying on element positions.
- Remember that `toList()` preserves encounter order if the stream is ordered; it does not sort automatically.
- Check whether the pipeline calls `unordered()` or any operation that alters order.
- For unordered sources, use `sorted(...)` if a deterministic result is needed.
- Do not confuse processing order in a parallel stream with element order in the resulting list.
- Do not use `forEach()` if the action must run in encounter order; consider `forEachOrdered()` when order is genuinely required for side effects.

`Stream.toList()` has been available since Java 16 and remains the standard API in modern Java. Once you understand encounter order, you can accurately predict result ordering, avoid depending on incidental collection behavior, and deliberately balance ordering requirements against parallel processing performance.

## References

- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Package java.util.stream – Ordering, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html#Ordering)
- [BaseStream.unordered() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html#unordered())
