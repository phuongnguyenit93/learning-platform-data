# `Stream.toList()` in Java 16 and Modern Java

`Stream.toList()` is a terminal operation added to the Stream API in Java 16. This method collects the elements of a stream into an unmodifiable `List<T>`. If the stream has an encounter order, the resulting list preserves that order.

This is a concise way to obtain results after `filter`, `map`, `sorted`, or `flatMap` steps. The key point to remember when using it is that the returned list does not allow modification; if your program needs to add, remove, or replace elements, explicitly create a mutable list.

## 1. Syntax and how it works

```java
List<T> result = stream.toList();
```

- `T` is the element type of the stream.
- `toList()` returns a `List<T>` containing the elements emitted by the stream.
- This is a **terminal operation**: when called, the pipeline is executed and the stream is consumed. You cannot reuse that same stream for another terminal operation.
- The method has been available since Java 16, so source code calling it must be compiled and run on Java 16 or later.

For example, using a `record` to represent an order and converting filtered results into a list of order codes:

```java
import java.util.List;

record Order(String code, long total) {}

List<Order> orders = List.of(
    new Order("DH-001", 1_500_000),
    new Order("DH-002", 450_000),
    new Order("DH-003", 2_200_000)
);

List<String> highValueOrderCodes = orders.stream()
    .filter(order -> order.total() >= 1_000_000)
    .map(Order::code)
    .toList();

System.out.println(highValueOrderCodes);
// [DH-001, DH-003]
```

The pipeline filters orders with a total of one million or more, maps each order to its order code, and then collects the results into a `List<String>`. Because the source is a `List` with an encounter order, the order of order codes in the result matches the order of the matching orders in the source.

## 2. The returned list is unmodifiable

The most important contract of `Stream.toList()` is that the returned list is **unmodifiable**. Operations that modify the list—such as `add`, `remove`, `set`, `clear`, or `sort`—throw `UnsupportedOperationException`.

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .filter(name -> name.length() <= 3)
    .toList();

// names.add("Dung");       // UnsupportedOperationException
// names.set(0, "Anh");     // UnsupportedOperationException
// names.sort(String::compareTo); // UnsupportedOperationException
```

Therefore, complete any filtering, mapping, and sorting inside the pipeline before calling `toList()`:

```java
import java.util.List;

List<String> namesSource = List.of("Chi", "An", "Bình", "Dung");

List<String> sortedNames = namesSource.stream()
    .filter(name -> !name.isBlank())
    .map(String::trim)
    .sorted()
    .toList();
```

The term *unmodifiable* describes the structure of the list; it does not guarantee that the objects inside it are also immutable. If an element is a mutable object, the program can still modify that object's state:

```java
import java.util.List;
import java.util.stream.Stream;

List<StringBuilder> values = Stream.of(new StringBuilder("A")).toList();
values.get(0).append("B"); // Valid: modifies the StringBuilder object
// values.add(new StringBuilder("C")); // Invalid: modifies the List structure
```

The list is unmodifiable, but that does not create a deep immutable copy of the entire object graph.

## 3. Preserving element order

If the stream has an encounter order, `toList()` places elements into the result in that order. For example, a stream from a `List`, after `filter` and `map` operations, still preserves the relative order of the remaining elements.

```java
import java.util.List;

List<Integer> oddNumbers = List.of(5, 2, 7, 4, 1).parallelStream()
    .filter(number -> number % 2 != 0)
    .toList();

System.out.println(oddNumbers);
// [5, 7, 1]
```

Using `parallelStream()` does not by itself discard encounter order. However, if the source has no encounter order or the pipeline calls `unordered()`, you should not rely on a specific order in the resulting list.

## 4. Choosing `toList()` or another collector?

`Stream.toList()` and `Collectors.toList()` have similar names, but their mutability contracts differ.

| Collection approach | Result contract | When to use |
| --- | --- | --- |
| `stream.toList()` | Returns an unmodifiable `List`; preserves encounter order if the stream is ordered. | When you only need to read or pass along the result as an unmodifiable list. |
| `stream.collect(Collectors.toList())` | No guarantees on the implementation type, mutability, serializability, or thread-safety of the `List`. | When you need to use the `toList` collector; do not rely on a particular JDK currently returning `ArrayList`. |
| `stream.collect(Collectors.toUnmodifiableList())` | Returns an unmodifiable list and rejects `null` elements with `NullPointerException`. | When you want to explicitly express a no-`null` policy in the collector. |
| `stream.collect(Collectors.toCollection(ArrayList::new))` | Creates the exact collection type specified by the factory; with `ArrayList::new`, the result is a mutable `ArrayList`. | When you need to add, remove, sort, or replace elements after collecting. |

Example of creating a modifiable list:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of(" An ", "Bình", "", "Chi ");

List<String> mutableNames = source.stream()
    .filter(name -> !name.isBlank())
    .map(String::trim)
    .collect(Collectors.toCollection(ArrayList::new));

mutableNames.add("Dung"); // Valid
```

If you already have a result from `toList()` and only want to create a mutable copy, you can use the `ArrayList` constructor:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = List.of("An", "Bình", "Chi");
List<String> readOnlyNames = source.stream().toList();
List<String> editableNames = new ArrayList<>(readOnlyNames);
editableNames.add("Dung");
```

`Collectors.toList()` does not guarantee that the result is always mutable, even though some JDK implementations commonly return `ArrayList`. If mutability is a requirement of your program, state the collection type explicitly using `toCollection(...)`.

## 5. What not to assume

**Do not assume the implementation type.** The declared return type is `List<T>`. Do not cast the result to `ArrayList` or depend on a specific implementation class:

```java
import java.util.List;

List<String> names = List.of("An", "Bình").stream().toList();
```

**Do not rely on list identity.** The API notes that the result may be value-based. Do not use `==`, `System.identityHashCode()`, or `synchronized` locks on this list to build logic. If you need to compare contents, use `equals()`.

**Do not treat this as a deep copy.** The new list holds the elements emitted by the stream; if the elements are mutable objects, the references in the list still point to those objects.

**Do not collect an unbounded stream without setting a limit.** `toList()` must collect all resulting elements before returning, so it requires memory proportional to the number of elements. For infinite or very large sources, limit the data before collecting or process it in a way that avoids holding the entire result in memory:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstHundred = Stream.iterate(1, number -> number + 1)
    .limit(100)
    .toList();
```

## 6. Usage in modern source code

Prefer `toList()` when a pipeline produces a list result that only needs to be read—such as a list of DTOs, identifiers, or filtered items returned from a method. This clearly expresses the intent that the recipient must not modify the resulting list.

If the method's contract requires callers to be able to modify the list, deliberately create a mutable collection with `Collectors.toCollection(...)` or copy the result into an `ArrayList`. Do not let your code's behavior depend on the implementation class that `Collectors.toList()` happens to return on a given JDK version.

`Stream.toList()` remains the standard API in modern Java versions. When reading or writing code, remember three points: it is a terminal operation introduced in Java 16, the resulting list is unmodifiable, and encounter order is preserved if the stream is ordered.

## References

- [Stream.toList() – Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors.toList(), toUnmodifiableList(), and toCollection() – Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
