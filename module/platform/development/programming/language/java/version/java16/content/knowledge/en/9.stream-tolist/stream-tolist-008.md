# Choosing `Collectors.toCollection()` When You Need a Specific Collection Type and Mutability

`Stream.toList()` is suitable when you need to collect results into an unmodifiable list. If the program needs a specific collection type or needs to modify the result after collecting, consider `Collectors.toCollection(...)`. This method lets you provide a `Supplier` that creates the target collection, such as `ArrayList`, `LinkedHashSet`, `TreeSet`, or `ArrayDeque`.

The key is choosing the collection to match data semantics: whether duplicate elements should be kept, whether insertion order or sorted order is needed, whether queue-like operations are needed, and whether data can contain `null`. `toCollection()` lets you specify the target type; the remaining characteristics depend on the collection you provide.

## 1. How does `Collectors.toCollection()` work?

General syntax:

```java
stream.collect(Collectors.toCollection(collectionFactory));
```

`collectionFactory` is a `Supplier<C>` that creates the target collection. The collector uses the created collection to accumulate stream elements and returns that collection.

`Collectors.toCollection()` has been available since Java 8 and remains a standard API in modern Java. It is especially useful when the program's contract requires a concrete implementation rather than just any `List` or `Set`.

`toCollection()` does not automatically make a collection mutable or thread-safe. Those properties depend on the class created by the supplier. Provide an empty collection that can accept elements and supports combining results; the examples in this guide use standard mutable implementations.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .collect(Collectors.toCollection(ArrayList::new));

names.add("Dung"); // Valid: result is a mutable ArrayList
```

In this example, `ArrayList::new` is the factory. Each time the supplier is invoked, it creates a new, empty `ArrayList`. The collector adds elements to the collection during collection.

With `ArrayList`, the program can rely on the known characteristics of this class: preserving element order, allowing duplicates, allowing `null`, supporting indexed access, and allowing structural modification. If you want different characteristics, provide a different collection type.

## 2. Choosing a collection by data requirements

| Target collection | Keeps duplicates? | Iteration order | Allows `null`? | When to choose |
| --- | --- | --- | --- | --- |
| `ArrayList` | Yes | Insertion order | Yes | Need a mutable `List`, keep all elements, and access by index. |
| `LinkedList` | Yes | Insertion order | Yes | Need a mutable `List` while also needing operations at both ends via `Deque`; choose after weighing actual performance characteristics. |
| `LinkedHashSet` | No | Insertion order of unique elements | Yes, at most one null | Need to deduplicate while preserving first-seen order. |
| `TreeSet` | No | Natural order or comparator order | Depends on comparator; natural ordering rejects null | Need a sorted set of unique elements. |
| `ArrayDeque` | Yes | Deque order | No | Need a mutable queue or stack structure operating at both ends. |

These are properties of each collection, not general guarantees added by `toCollection()` itself. For example, `toCollection(HashSet::new)` also creates a deduplicating `Set`, but does not guarantee a stable iteration order.

## 3. Using `ArrayList` when a mutable list is needed

`ArrayList` is a common choice when the result must keep all elements in encounter order and be editable after collecting:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of(" An ", "Bình ", "Chi");

List<String> editableNames = source.stream()
    .map(String::trim)
    .collect(Collectors.toCollection(ArrayList::new));

editableNames.add("Dung");
editableNames.set(0, "Anh");
editableNames.remove("Bình");

System.out.println(editableNames); // [Anh, Chi, Dung]
```

If you already collected results with `Stream.toList()` and only later need to edit them, you can copy into an `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> readOnlyResult = List.of("An", "Bình", "Chi").stream().toList();
List<String> workingCopy = new ArrayList<>(readOnlyResult);

workingCopy.add("Dung");
```

Both approaches produce a mutable `ArrayList`. Choose `toCollection(ArrayList::new)` when you want the pipeline to collect directly into the target collection type; choose the copy constructor when you already have a collection and want a separate working copy.

## 4. Using `LinkedHashSet` to deduplicate while preserving first-seen order

`LinkedHashSet` removes duplicates using `equals()`/`hashCode()` and preserves insertion order. When collecting from an ordered stream, unique elements are kept in the order of their first appearance:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.stream.Collectors;

Set<String> uniqueNames = java.util.stream.Stream.of(
        "An", "Bình", "An", "Chi", "Bình")
    .collect(Collectors.toCollection(LinkedHashSet::new));

System.out.println(uniqueNames); // [An, Bình, Chi]

uniqueNames.add("Dung"); // Valid
```

When an element appears multiple times, its first appearance determines its position in iteration order; subsequent occurrences do not add another element. This is useful when building a list of unique identifiers or labels that the UI still needs to display in source order.

`Set` uses `equals()` and `hashCode()` to identify duplicate elements. For custom objects, implement these two methods consistently if you want deduplication by business value.

## 5. Using `TreeSet` when a unique and sorted result is needed

`TreeSet` maintains elements in natural ordering or by a comparator. It is appropriate when the result needs both deduplication according to comparison order and traversal in sorted order:

```java
import java.util.NavigableSet;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.stream.Stream;

NavigableSet<Integer> sortedScores = Stream.of(80, 95, 70, 95, 85)
    .collect(Collectors.toCollection(TreeSet::new));

System.out.println(sortedScores); // [70, 80, 85, 95]
System.out.println(sortedScores.first()); // 70
System.out.println(sortedScores.last());  // 95

sortedScores.add(100); // Valid
```

If a custom order is needed, construct `TreeSet` with a comparator in the supplier:

```java
import java.util.Comparator;
import java.util.NavigableSet;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.stream.Stream;

NavigableSet<String> reverseNames = Stream.of("An", "Chi", "Bình")
    .collect(Collectors.toCollection(
        () -> new TreeSet<>(Comparator.reverseOrder())
    ));

System.out.println(reverseNames); // [Chi, Bình, An]
```

With `TreeSet`, the comparator does not only decide order; two elements for which the comparator returns `0` are treated as the same element in the set. Therefore, ensure the comparator aligns with your business element-identity rules.

Natural ordering of `TreeSet` does not accept `null`. A custom comparator can handle null only if explicitly designed to do so, such as `Comparator.nullsFirst(...)`:

```java
import java.util.Comparator;
import java.util.TreeSet;

TreeSet<String> names = new TreeSet<>(
    Comparator.nullsFirst(Comparator.naturalOrder())
);

names.add("Bình");
names.add(null);
names.add("An");

System.out.println(names); // [null, An, Bình]
```

## 6. Using `ArrayDeque` when results will be processed as a queue or stack

If collected data will be consumed from the front or back, `ArrayDeque` expresses that intent more clearly than a `List`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.stream.Collectors;
import java.util.stream.Stream;

Deque<String> tasks = Stream.of("Read file", "Process", "Write result")
    .collect(Collectors.toCollection(ArrayDeque::new));

tasks.addLast("Send notification");
String nextTask = tasks.removeFirst();

System.out.println(nextTask); // Read file
System.out.println(tasks); // [Process, Write result, Send notification]
```

`ArrayDeque` supports adding and removing elements at both ends, but does not support indexed access like `List`. This collection also forbids `null`. If the stream might emit null, validate or filter the data before collecting into `ArrayDeque`.

## 7. The supplier must create a new, empty collection

The supplier passed to `toCollection()` must create a new collection on every invocation. This is especially important when the stream is processed in parallel: the framework may create multiple intermediate collections and then combine them.

Correct:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> source = IntStream.range(0, 1_000).boxed().toList();

List<Integer> values = source.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
```

Do not return a shared collection from the supplier:

```java
// Do not do this:
// List<String> shared = new ArrayList<>();
// source.parallelStream()
//     .collect(Collectors.toCollection(() -> shared));
```

If the supplier always returns the same object, accumulation branches can write to the same collection, breaking the requirement for independent containers during reduction. With parallel streams, use a constructor reference or a supplier that creates a new instance each time.

The target collection must also support the operations the collector uses to accumulate and combine elements, including adding elements and merging collection contents. Avoid supplying an unmodifiable collection or a bounded collection unsuitable for the data volume.

## 8. A parallel stream does not make the resulting collection thread-safe

The collector may use separate intermediate collections during parallel execution and then combine them. That does not mean the resulting collection becomes thread-safe after collection.

For example, `ArrayList` remains an unsynchronized mutable collection. If the result is shared across multiple threads with concurrent writes, the application must provide its own synchronization or choose a collection suitable for concurrency requirements.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> values = IntStream.range(0, 1_000)
    .parallel()
    .boxed()
    .collect(Collectors.toCollection(ArrayList::new));

// Collection complete; values is an ordinary ArrayList.
// If values is shared and multiple threads modify it, proper synchronization is required.
```

Choose a concurrent collection only when the application genuinely needs multiple threads operating concurrently after collection. There is no need to use a concurrent collection solely because the input pipeline is a parallel stream.

## 9. Comparison with other collectors

| Collector | Target collection | When to use |
| --- | --- | --- |
| `Collectors.toList()` | A `List` with unspecified implementation class and mutability | When only the `List` contract is needed without relying on additional properties. |
| `Collectors.toSet()` | A `Set` with unspecified implementation class | When only deduplication is needed, without guaranteeing a specific set type. |
| `Collectors.toCollection(ArrayList::new)` | `ArrayList` | When a mutable list preserving duplicates and insertion order is needed. |
| `Collectors.toCollection(LinkedHashSet::new)` | `LinkedHashSet` | When uniqueness and insertion order are needed. |
| `Collectors.toCollection(TreeSet::new)` | `TreeSet` | When uniqueness and sorted order are needed. |
| `Collectors.toCollection(ArrayDeque::new)` | `ArrayDeque` | When queue/deque operations and no nulls are needed. |

`toCollection()` is useful when program requirements depend on properties of a specific implementation. If those properties are not needed, choosing a simpler collector keeps code intent easier to read.

## 10. Checklist before choosing a target collection

- Should duplicates be kept or removed?
- Is encounter order, insertion order, or sorted order required?
- Is indexed access, double-ended access, or key lookup required?
- Can elements be `null`? `ArrayDeque` and natural-ordering `TreeSet` do not accept null.
- Does the result need to be mutable after collecting?
- Does the supplier create a new, empty collection on every call?
- Does the collection support the collector's accumulation and combining operations?
- If the result is shared across threads, has collection thread-safety been addressed?

Use `Stream.toList()` when an unmodifiable list is needed. When you need control over the collection type and mutability behavior, use `Collectors.toCollection(...)` with an appropriate factory. Choosing collections by semantics avoids relying on unguaranteed implementation details and clarifies pipeline intent.

## References

- [Collectors.toCollection() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Collectors.html#toCollection(java.util.function.Supplier))
- [Collectors.toCollection() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toCollection(java.util.function.Supplier))
- [Supplier – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html)
- [Collection – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html)
- [ArrayList – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html)
- [LinkedHashSet – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LinkedHashSet.html)
- [TreeSet – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html)
- [ArrayDeque – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayDeque.html)
