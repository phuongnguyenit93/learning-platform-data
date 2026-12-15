# Handling `null` Elements When Using `Stream.toList()`

`Stream.toList()` can retain `null` elements in the resulting list. The returned list is still *unmodifiable*: you can read `null` elements, but you cannot add, remove, or replace elements in the list. This is an important difference to remember when comparing with `List.of()`, `List.copyOf()`, and `Collectors.toUnmodifiableList()`, because those APIs reject `null`.

Therefore, there are two separate decisions when designing a pipeline: whether the program accepts `null` data, and whether the resulting list needs structural mutability. Do not infer the null policy from the unmodifiable nature of the list.

## 1. `Stream.toList()` retains `null` elements

The following example creates a stream with a `null` element in the middle:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> names = Stream.of("An", null, "Chi").toList();

System.out.println(names);       // [An, null, Chi]
System.out.println(names.size()); // 3
System.out.println(names.get(1) == null); // true

names.add("Dung"); // UnsupportedOperationException
```

`toList()` preserves the null element as an element of the result. The list still has size 3 and the null element occupies a position. The `add()` call fails because the list is unmodifiable, not because the list contains null.

If a stream has only one null element, write the element type explicitly to avoid ambiguity with the varargs array parameter of `Stream.of`:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> oneNull = Stream.of((String) null).toList();
System.out.println(oneNull); // [null]
```

The cast `(String) null` makes it clear that null is a single element of type `String`. In cases where you want to represent a possibly absent value as a stream of zero or one element, `Stream.ofNullable(value)` is a clearer choice.

## 2. Comparing null policies across List-creating APIs

The following APIs can all create unmodifiable lists, but differ in whether they accept null:

| API | Accepts `null` elements? | Structural mutability | Notes |
| --- | --- | --- | --- |
| `stream.toList()` | Yes | No | Collects stream elements; retains null if the pipeline emits null. |
| `List.of(...)` | No | No | Throws `NullPointerException` if an element argument is null. |
| `List.copyOf(collection)` | No | No | Throws `NullPointerException` if the input collection contains null. |
| `stream.collect(Collectors.toUnmodifiableList())` | No | No | Collector explicitly rejects null and throws `NullPointerException`. |
| `stream.collect(Collectors.toList())` | Contract does not specify null policy; current OpenJDK implementation accepts null | No guarantee of mutable or unmodifiable | Do not use it to express a specific null or mutability policy. |
| `stream.collect(Collectors.toCollection(ArrayList::new))` | Yes | Yes | Explicitly choose `ArrayList` when a mutable list that can contain null is needed. |

For example, `List.of()` rejects null immediately upon list creation:

```java
import java.util.List;

List<String> names = List.of("An", null, "Chi");
// Throws NullPointerException immediately at the List.of(...) call
```

`List.copyOf()` also checks elements of the input collection:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> values = Stream.of("An", null, "Chi").toList();
List<String> copy = List.copyOf(values);
// Throws NullPointerException because values contains a null element
```

The `toUnmodifiableList()` collector also rejects null by contract:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> values = Stream.of("An", null, "Chi")
    .collect(Collectors.toUnmodifiableList());
// Throws NullPointerException when the collector receives a null element
```

If you want a list that is both mutable and allows null, choose a specific collection:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> values = Stream.of("An", null, "Chi")
    .collect(Collectors.toCollection(ArrayList::new));

values.add(null); // Valid with ArrayList
values.set(1, "Bình"); // Valid
```

`Collectors.toList()` does not guarantee implementation type, mutability, serializability, or thread-safety. Some JDKs commonly return `ArrayList`, but if the specific requirement is a mutable list that accepts null, `toCollection(ArrayList::new)` expresses the required contract more clearly.

## 3. Distinguishing an empty stream from a stream with a single `null` element

The following two cases are different:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> empty = Stream.<String>empty().toList();
List<String> containingNull = Stream.of((String) null).toList();

System.out.println(empty);            // []
System.out.println(containingNull);  // [null]
System.out.println(empty.size());   // 0
System.out.println(containingNull.size()); // 1
```

An empty stream emits no elements. A stream with one null element still emits one element; it is simply that the element's value does not reference any object.

When the source is a nullable variable and business logic wants to treat null as no data, use `Stream.ofNullable()`:

```java
import java.util.List;
import java.util.stream.Stream;

String optionalName = null;

List<String> names = Stream.ofNullable(optionalName).toList();
System.out.println(names); // []
```

`Stream.ofNullable(value)` creates a single-element stream if `value` is non-null, and an empty stream if `value` is null. This method has been available since Java 9 and remains usable in modern Java.

With a stream containing multiple nullable values, you can use `flatMap(Stream::ofNullable)` to discard null values:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> names = Stream.of("An", null, "Bình", null, "Chi")
    .flatMap(Stream::ofNullable)
    .toList();

System.out.println(names); // [An, Bình, Chi]
```

## 4. Filter out null or keep null in the result?

This decision depends on the business meaning of null.

**Filter out null when absent elements are not useful for the result.** Use `Objects.nonNull` to keep non-null values:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

List<String> names = Stream.of("An", null, "Bình", null, "Chi")
    .filter(Objects::nonNull)
    .toList();

System.out.println(names); // [An, Bình, Chi]
```

**Keep null when positions or the meaning "no value yet" must be preserved.** For example, the resulting list is aligned with source data rows, and null indicates an unentered field:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> phoneNumbers = Stream.of(
    "0900000001",
    null,
    "0900000003"
).toList();

System.out.println(phoneNumbers);
// [0900000001, null, 0900000003]
```

If null were filtered out in this case, the positions of the records would no longer correspond to the source. Only filter when business requirements clearly establish that absent elements can be dropped.

**Convert null into an explicit representation value.** When generating display data, you can map null to a label:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> displayNames = Stream.of("An", null, "Chi")
    .map(name -> name == null ? "(not entered)" : name)
    .toList();

System.out.println(displayNames); // [An, (not entered), Chi]
```

## 5. Operations that can throw `NullPointerException`

`toList()` can retain null, but that does not mean every operation in the pipeline handles null. Errors commonly occur when code dereferences null, passes null into an API that forbids null, or requires comparing null using an unsupported comparator.

### Calling a method on a null element

```java
import java.util.List;
import java.util.stream.Stream;

List<String> normalized = Stream.of(" An ", null, " Chi ")
    .map(String::trim)
    .toList();
// Throws NullPointerException when map calls trim() on null
```

Because streams are lazy, the intermediate operation `map()` only describes the pipeline. The exception occurs when the terminal operation `toList()` triggers element traversal and the mapping function encounters null.

If null can appear, filter before dereferencing or map null to a fallback value:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

List<String> normalized = Stream.of(" An ", null, " Chi ")
    .filter(Objects::nonNull)
    .map(String::trim)
    .toList();
```

### Sorting with a comparator that does not accept null

Sorting by natural order does not define a position for null. If you want to keep null in the sorted result, use `Comparator.nullsFirst()` or `Comparator.nullsLast()`:

```java
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

List<String> sorted = Stream.of("Chi", null, "An", "Bình")
    .sorted(Comparator.nullsLast(Comparator.naturalOrder()))
    .toList();

System.out.println(sorted); // [An, Bình, Chi, null]
```

`nullsFirst()` places null before other values; `nullsLast()` places null after other values. If you do not want to keep null, filter them out before calling `sorted()`.

### Passing to an API that rejects null

A pipeline may run successfully up to `toList()` yet fail when the result is passed to another API:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> values = Stream.of("An", null, "Chi").toList();
List<String> safeValues = List.copyOf(values);
// Throws NullPointerException at List.copyOf(...)
```

If the destination requires no nulls, validate or sanitize the data before calling that API. Do not wait for an exception to surface at a later step in the processing flow.

## 6. Proactively validate when null is invalid data

There are two common approaches depending on requirements:

**Remove null elements:**

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

List<String> validNames = Stream.of("An", null, "Chi")
    .filter(Objects::nonNull)
    .toList();
```

**Fail the pipeline immediately upon encountering null:**

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

List<String> validatedNames = Stream.of("An", null, "Chi")
    .map(name -> Objects.requireNonNull(name, "Name must not be null"))
    .toList();
```

`filter(Objects::nonNull)` means ignoring null data. `Objects.requireNonNull(...)` means null violates the contract and must raise an error. Choose the approach matching business requirements; do not use filter to hide invalid input data if the program needs to detect errors.

If a field can legitimately be absent, consider representing absence explicitly with `Optional<T>` in an appropriate API, rather than making callers guess the meaning of null. `Optional` does not hold null inside; `Optional.empty()` represents the case of no value.

## 7. Checklist when using `Stream.toList()` with nullable data

- Remember that `Stream.toList()` retains null, yet the resulting list is unmodifiable.
- Do not confuse an empty stream `[]` with a list having one null element `[null]`.
- Use `Stream.ofNullable(value)` if null for a single source should become an empty stream.
- Use `filter(Objects::nonNull)` if business logic allows dropping null elements.
- Use `Objects.requireNonNull(...)` if null must be treated as a data error.
- Use `Comparator.nullsFirst()` or `nullsLast()` if sorting is needed while keeping null.
- Check downstream APIs receiving the result; `List.of`, `List.copyOf`, and `Collectors.toUnmodifiableList` reject null.
- If a mutable List allowing null is needed, explicitly choose `Collectors.toCollection(ArrayList::new)`.

`Stream.toList()` separates two properties: an unmodifiable list and elements that may be null. When designing a pipeline, determine what null means in the data, handle it at the appropriate place, and then choose the collection-creating API matching your requirements for null and mutability.

## References

- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors.toUnmodifiableList() and toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [List.of() and List.copyOf() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Stream.ofNullable() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#ofNullable(T))
- [Objects.requireNonNull() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String))
- [Hidden gems in Java 16 and Java 17 – Oracle Java Magazine](https://blogs.oracle.com/content/published/api/v1.1/assets/CONT037630B9803E46879C3D1AC9C12860E0/native?cb=_cache_ee5b&channelToken=4d6a6a00a153413e9a7a992032379dbf)
